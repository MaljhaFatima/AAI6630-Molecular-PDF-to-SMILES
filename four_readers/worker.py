"""Run one real pretrained molecular reader on a crop manifest.

No simulated responses in this production module. Every image result is appended to a
resumable CSV with source keys. MolGlyph annotation is retained and refactored using
BioMiner's own utility; unresolved Markush groups are not silently considered correct.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

KEYS = ("paper_id", "page", "region_id")
COLUMNS = [*KEYS, "crop_path", "model", "predicted_smiles", "raw_smiles", "valid_smiles", "has_annotation", "unresolved_markush", "error", "seconds", "status", "details"]


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("Crop manifest has zero rows")
    keys = set()
    for row in rows:
        if any(not row.get(k, "").strip() for k in (*KEYS, "crop_path")):
            raise ValueError(f"Manifest row missing paper_id/page/region_id/crop_path: {row}")
        k = tuple(row[x].strip() for x in KEYS)
        if k in keys:
            raise ValueError(f"Duplicate crop identifier: {k}")
        keys.add(k)
    return rows


def saved_rows(path: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    if not path.is_file():
        return {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    result = {}
    for row in rows:
        key = tuple(row[k].strip() for k in KEYS)
        if key in result:
            raise ValueError(f"Duplicated saved output row: {key}")
        result[key] = row
    return result


def persist(path: Path, record: dict[str, Any]):
    path.parent.mkdir(parents=True, exist_ok=True)
    create = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if create:
            writer.writeheader()
        writer.writerow(record)
        f.flush()
        os.fsync(f.fileno())


def get_smiles(response: Any) -> str:
    if isinstance(response, str):
        return response.strip()
    if isinstance(response, (tuple, list)):
        if len(response) != 1:
            raise ValueError(f"Expected one response for one image, got {len(response)}")
        return get_smiles(response[0])
    if isinstance(response, dict):
        for field in ("predicted_smiles", "smiles", "post_smiles", "SMILES"):
            if isinstance(response.get(field), str):
                return response[field].strip()
        raise ValueError(f"Model response has no SMILES field. Keys: {list(response)}")
    raise TypeError(f"Unknown model response: {type(response).__name__}")


def create_reader(model: str, device: str, checkpoint: str | None, biominer_root: Path | None):
    if model == "molscribe":
        import torch
        from molscribe import MolScribe
        if not checkpoint:
            from huggingface_hub import hf_hub_download
            checkpoint = hf_hub_download(repo_id="yujieq/MolScribe", filename="swin_base_char_aux_1m.pth")
        network = MolScribe(str(checkpoint), device=torch.device(device))
        return lambda p: network.predict_image_file(str(p), return_atoms_bonds=False, return_confidence=False)

    if model == "molnextr":
        os.environ["MPLBACKEND"] = "Agg"
        import MolNexTR
        # Published get_predictions lazily initializes the official checkpoint and
        # returns {'predicted_smiles': ..., 'device_info': ...}.
        return lambda p: MolNexTR.get_predictions(str(p), atoms_bonds=False, smiles=True, predicted_molfile=False)

    if model == "molglyph":
        if not biominer_root or not (biominer_root / "BioMiner").is_dir():
            raise FileNotFoundError("MolGlyph needs the official BioMiner source directory (--biominer-root)")
        sys.path.insert(0, str(biominer_root))
        import torch
        from BioMiner.MolScribe.molscribe import MolGlyph
        if not checkpoint:
            from huggingface_hub import hf_hub_download
            checkpoint = hf_hub_download(repo_id="jiaxianustc/MolGlyph", filename="molglyph_large.pt")
        model_path = Path(checkpoint)
        if not model_path.is_file():
            raise FileNotFoundError(f"MolGlyph checkpoint missing: {model_path}")
        network = MolGlyph(str(model_path), torch.device(device))
        return lambda p: network.predict_image_files([str(p)], return_atoms_bonds=False, return_confidence=False)

    if model == "decimer":
        from DECIMER import predict_SMILES
        return lambda p: predict_SMILES(str(p))
    raise ValueError(f"Unsupported reader: {model}")


def refactor_molglyph(raw: str, biominer_root: Path | None):
    if "<sep>" not in raw:
        return raw, False, False, ""
    if biominer_root:
        sys.path.insert(0, str(biominer_root))
    from BioMiner.commons.molglyph_utils import Translator
    result = Translator.refactor(raw)
    if result is None:
        return "", True, True, "MolGlyph annotation could not be resolved"
    # BioMiner's own translator expands known abbreviations and marks unresolved Markush groups.
    return str(result.smi), True, bool(result.markush), "" if not result.markush else "Markush annotation requires contextual enumeration"


def validate(smiles: str) -> bool:
    if not smiles:
        return False
    try:
        from rdkit import Chem
        return Chem.MolFromSmiles(smiles) is not None
    except Exception:
        return False


def pad_image(path: Path) -> Path:
    from PIL import Image
    with Image.open(path) as image:
        image = image.convert("RGB")
        side = max(image.size)
        canvas = Image.new("RGB", (side, side), "white")
        canvas.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        canvas.save(tmp_path)
        return tmp_path


def run(manifest: Path, output: Path, model: str, *, device="cpu", checkpoint=None, biominer_root=None, pad_square=False, retry_errors=False):
    manifest_rows = read_manifest(manifest)
    old = saved_rows(output)
    todo = []
    for r in manifest_rows:
        k = tuple(r[x].strip() for x in KEYS)
        if k not in old or (retry_errors and old[k].get("status") == "error"):
            todo.append(r)
    if retry_errors and old:
        # Create a compact file retaining only successful rows, before retrying errors.
        output.parent.mkdir(parents=True, exist_ok=True)
        keep = [r for r in old.values() if r.get("status") != "error"]
        tmp = output.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
            writer.writeheader(); writer.writerows(keep)
        tmp.replace(output)
    if not todo:
        print(f"{model}: all {len(manifest_rows)} regions already saved. No inference needed.", flush=True)
        return {"total": len(manifest_rows), "pending": 0, "new": 0, "errors": 0}

    print(f"[{model}] Loading REAL model once; {len(todo)} crop(s) pending...", flush=True)
    infer = create_reader(model, device, checkpoint, biominer_root)
    n_error = 0
    for idx, r in enumerate(todo, 1):
        target = Path(r["crop_path"])
        seconds = time.perf_counter()
        raw = normalized = issue = ""
        annotated = unresolved = valid = False
        status = "error"
        details = ""
        temporary = None
        try:
            if not target.is_file():
                raise FileNotFoundError(str(target))
            image = pad_image(target) if pad_square else target
            if pad_square:
                temporary = image
            try:
                response = infer(image)
            finally:
                if temporary:
                    temporary.unlink(missing_ok=True)
            raw = get_smiles(response)
            if model == "molglyph":
                normalized, annotated, unresolved, issue = refactor_molglyph(raw, biominer_root)
            else:
                normalized = raw
            valid = validate(normalized)
            status = "ok" if valid and not unresolved else ("review" if unresolved else "invalid")
            if isinstance(response, dict):
                details = json.dumps({k: v for k, v in response.items() if k in ("device_info", "prediction_time_seconds", "confidence")}, default=str)
        except Exception as exc:
            if temporary:
                temporary.unlink(missing_ok=True)
            issue = f"{type(exc).__name__}: {exc}"
            n_error += 1
        record = {**{k: r[k].strip() for k in KEYS}, "crop_path": str(target), "model": model,
                  "predicted_smiles": normalized, "raw_smiles": raw, "valid_smiles": valid,
                  "has_annotation": annotated, "unresolved_markush": unresolved,
                  "error": issue, "seconds": round(time.perf_counter() - seconds, 3),
                  "status": status, "details": details}
        persist(output, record)
        print(f"[{model} {idx}/{len(todo)}] {r['paper_id']} page {r['page']} {r['region_id']}: {status}", flush=True)
    summary = {"total": len(manifest_rows), "pending": len(todo), "new": len(todo), "errors": n_error}
    print(json.dumps(summary, indent=2), flush=True)
    if n_error == len(todo):
        raise RuntimeError(f"{model}: ALL pending predictions failed; check model logs and requirements")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", required=True, choices=["molscribe", "molglyph", "molnextr", "decimer"])
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--checkpoint")
    parser.add_argument("--biominer-root", type=Path)
    parser.add_argument("--pad-square", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")
    a = parser.parse_args()
    run(a.manifest, a.output, a.model, device=a.device, checkpoint=a.checkpoint,
        biominer_root=a.biominer_root, pad_square=a.pad_square, retry_errors=a.retry_errors)


if __name__ == "__main__":
    main()
