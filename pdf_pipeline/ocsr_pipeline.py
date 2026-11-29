"""AAI6630 end-to-end scientific PDF -> molecular crop -> SMILES pipeline.

All PDFs/pages; MolDetv2-Doc detector; DECIMER and optional MolScribe; RDKit;
source-page text + bounding-box provenance; persistent/restartable outputs;
optional constrained Claude crop-triage agent. No ground truth is inferred.
"""
from __future__ import annotations

import argparse
import base64
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
from typing import Any, Callable

CSV_FIELDS = [
    "document", "document_sha256", "page", "molecule_id", "detector",
    "detection_confidence", "bbox_xyxy_pixels", "bbox_xyxy_pdf_points",
    "crop_path", "source_page_path", "nearby_pdf_text",
    "decimer_smiles", "decimer_canonical", "decimer_valid", "decimer_seconds", "decimer_error",
    "molscribe_smiles", "molscribe_canonical", "molscribe_valid", "molscribe_seconds", "molscribe_error",
    "canonical_agreement", "selected_smiles", "selected_model", "selected_valid",
    "review_required", "review_reasons", "agent_action", "agent_reason",
    "retry_smiles", "retry_valid", "status",
]
AGENT_ACTIONS = {"accept", "flag_review", "retry_preprocessing", "not_molecule"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_stem(path: Path) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", path.stem).strip("._-") or "document"


def atomic_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)


def atomic_csv(path: Path, rows: list[dict[str, Any]], columns: list[str] = CSV_FIELDS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for entry in rows:
            row = dict(entry)
            for key in ("bbox_xyxy_pixels", "bbox_xyxy_pdf_points", "review_reasons"):
                if isinstance(row.get(key), (list, dict)):
                    row[key] = json.dumps(row[key], ensure_ascii=False)
            w.writerow(row)
    os.replace(tmp, path)


def normalized_bbox(box: list[float], width: int, height: int, pad: int = 9) -> list[int]:
    if len(box) != 4 or any(not isinstance(v, (int, float)) for v in box):
        raise ValueError("Bounding box must contain four numeric values")
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        raise ValueError("Degenerate bounding box")
    out = [max(0, int(x0) - pad), max(0, int(y0) - pad),
           min(width, int(x1 + 0.9999) + pad), min(height, int(y1 + 0.9999) + pad)]
    if out[2] <= out[0] or out[3] <= out[1]:
        raise ValueError("Bounding box outside page")
    return out


def validate_smiles(smiles: str | None) -> dict[str, Any]:
    from rdkit import Chem
    s = smiles.strip() if isinstance(smiles, str) else ""
    flags = []
    if not s:
        return {"valid": False, "canonical": "", "flags": ["empty_smiles"]}
    try:
        mol = Chem.MolFromSmiles(s)
    except Exception:
        mol = None
    if mol is None:
        return {"valid": False, "canonical": "", "flags": ["rdkit_parse_failed"]}
    if "*" in s:
        flags.append("wildcard_atom")
    if len(Chem.GetMolFrags(mol)) > 1:
        flags.append("disconnected_fragments")
    if len(s) > 400:
        flags.append("unusually_long_smiles")
    # Uncommon elements are not necessarily wrong, but deserve human verification.
    common = {1, 5, 6, 7, 8, 9, 14, 15, 16, 17, 35, 53}
    if any(a.GetAtomicNum() not in common and a.GetAtomicNum() != 0 for a in mol.GetAtoms()):
        flags.append("uncommon_element")
    return {"valid": True,
            "canonical": Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True),
            "flags": flags}


def nearby_text(page: Any, bbox_px: list[int], scale: float, limit: int = 400) -> str:
    """Select nearest embedded PDF text blocks in PDF point coordinates, not inferred OCR."""
    x0, y0, x1, y1 = [v / scale for v in bbox_px]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ranked = []
    for b in page.get_text("blocks"):
        if len(b) < 5:
            continue
        text = " ".join(str(b[4]).split())
        if not text:
            continue
        bx0, by0, bx1, by1 = map(float, b[:4])
        dx = max(bx0-cx, 0, cx-bx1)
        dy = max(by0-cy, 0, cy-by1)
        distance = (dx**2 + dy**2)**0.5
        # Weight blocks overlapping a chemical drawing slightly lower (labels often included)
        ranked.append((distance, text))
    ranked.sort(key=lambda p: p[0])
    return " | ".join(t for _, t in ranked[:3])[:limit]


class ModelAdapter:
    """Loads requested OCSR backends once, and lazily downloads checkpoints if necessary."""
    def __init__(self, backend: str, molscribe_checkpoint: str = "", device: str = ""):
        self.backend = backend
        self.models = backend.split(",") if "," in backend else (["decimer", "molscribe"] if backend == "both" else [backend])
        if any(m not in {"decimer", "molscribe"} for m in self.models):
            raise ValueError(f"Unsupported backend: {backend}")
        self.decimer = None
        self.molscribe = None
        if "decimer" in self.models:
            try:
                from DECIMER import predict_SMILES
            except Exception as e:
                raise RuntimeError("DECIMER not available. Install requirements-decimer.txt") from e
            self.decimer = predict_SMILES
        if "molscribe" in self.models:
            try:
                import torch
                from molscribe import MolScribe
                from huggingface_hub import hf_hub_download
            except Exception as e:
                raise RuntimeError("MolScribe missing. Install requirements-molscribe.txt") from e
            ckpt = molscribe_checkpoint or hf_hub_download(
                repo_id="yujieq/MolScribe", filename="swin_base_char_aux_1m.pth")
            dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
            self.molscribe = MolScribe(str(ckpt), device=dev)

    def predict(self, crop_path: Path, model: str) -> str:
        if model == "decimer":
            response = self.decimer(str(crop_path))
        elif model == "molscribe":
            response = self.molscribe.predict_image_file(str(crop_path))
            response = response.get("smiles", "")
        else:
            raise ValueError(model)
        if isinstance(response, (tuple, list)) and response:
            response = response[0]
        return str(response or "")


def load_detector(weights: str, detector_format: str = "pt"):
    try:
        from huggingface_hub import hf_hub_download
        from ultralytics import YOLO
    except Exception as e:
        raise RuntimeError("Detector dependencies unavailable; install requirements-core.txt") from e
    if weights:
        target = Path(weights).expanduser()
        if not target.is_file():
            raise FileNotFoundError(f"Detector checkpoint does not exist: {target}")
    else:
        fname = f"moldet_v2_yolo11n_960_doc.{detector_format}"
        target = Path(hf_hub_download(repo_id="UniParser/MolDetv2", filename=fname))
    return YOLO(str(target), task="detect")


def detector_boxes(detector: Any, page_path: Path, confidence: float) -> list[tuple[list[float], float]]:
    results = detector.predict(str(page_path), imgsz=960, conf=confidence, verbose=False)
    boxes = []
    for result in results:
        for b in result.boxes:
            xyxy = b.xyxy[0].tolist()
            conf = float(b.conf[0].item())
            boxes.append(([float(v) for v in xyxy], conf))
    return sorted(boxes, key=lambda z: (z[0][1], z[0][0]))


def claude_decision(image_path: Path, record: dict[str, Any], model_id: str,
                    agent: Callable[..., Any] | None = None) -> dict[str, str]:
    """Bounded single-step agent. Does not generate or certify chemical ground truth."""
    if agent is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY not configured")
        from anthropic import Anthropic
        agent = Anthropic().messages.create
    payload = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = (
        "You are a conservative quality-control agent for optical chemical structure "
        "recognition. The image may contain multiple structures, labels, arrows, or tables. "
        "Do not produce, change, or certify a SMILES string. Choose one workflow action: "
        "accept, flag_review, retry_preprocessing, not_molecule. Treat unclear chemical "
        "depictions as flag_review. Return a JSON object with only action and reason. "
        f"Known automatic review reasons: {record.get('review_reasons', [])}. "
        f"DECIMER: {record.get('decimer_smiles', '')[:700]}. "
        f"MolScribe: {record.get('molscribe_smiles', '')[:700]}. "
        f"PDF text context: {record.get('nearby_pdf_text','')[:400]}."
    )
    response = agent(
        model=model_id, max_tokens=200,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": payload}},
            {"type": "text", "text": prompt}]}]
    )
    raw = "".join(getattr(b, "text", "") for b in response.content).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
    match = re.search(r"\{.*\}", raw, flags=re.S)
    parsed = json.loads(match.group(0) if match else raw)
    action = str(parsed.get("action", "flag_review"))
    if action not in AGENT_ACTIONS:
        action = "flag_review"
    return {"action": action, "reason": str(parsed.get("reason", ""))[:600]}


def review_flags(record: dict[str, Any], models: list[str], min_detection_confidence: float) -> list[str]:
    reasons = list(record.get("review_reasons", []))
    if record["detection_confidence"] < min_detection_confidence:
        reasons.append("low_detector_confidence")
    for model in models:
        if record.get(f"{model}_error"):
            reasons.append(f"{model}_inference_error")
        elif not record.get(f"{model}_valid"):
            reasons.append(f"{model}_invalid_smiles")
        else:
            reasons.extend(f"{model}_{reason}" for reason in record.get(f"_{model}_flags", []))
    if len(models) == 2 and all(record.get(f"{m}_valid") for m in models):
        if record.get("decimer_canonical") != record.get("molscribe_canonical"):
            reasons.append("model_disagreement")
    return sorted(set(reasons))


def export_document(outdir: Path, saved: dict[str, dict[str, Any]], extra: dict[str, Any] | None = None):
    records = sorted(saved.values(), key=lambda r: (r["page"], r["molecule_id"]))
    serializable = [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]
    atomic_json(outdir / "predictions.json", serializable)
    atomic_csv(outdir / "predictions.csv", serializable)
    summary = {
        "total_detected": len(records),
        "decimer_valid": sum(bool(r.get("decimer_valid")) for r in records),
        "molscribe_valid": sum(bool(r.get("molscribe_valid")) for r in records),
        "review_required": sum(bool(r.get("review_required")) for r in records),
        "records_with_error": sum(bool(r.get("decimer_error") or r.get("molscribe_error") or r.get("status") == "error") for r in records),
        "model_comparison_not_ground_truth": True,
        "note": "RDKit parse validity or model agreement does not establish chemical correctness.",
        "updated_at": utc_now(),
    }
    summary.update(extra or {})
    atomic_json(outdir / "summary.json", summary)


def pdf_output_name(pdf: Path, input_root: Path | None = None) -> str:
    # Unique across nested folders and same-named papers; fully deterministic.
    relative = pdf.relative_to(input_root) if input_root and input_root in pdf.parents else pdf
    token = hashlib.sha256(str(relative).encode()).hexdigest()[:8]
    return f"{safe_stem(pdf)}_{token}"


def run_one_pdf(pdf: Path, root: Path, detector: Any, recognizer: Any, *,
                config: dict[str, Any], input_root: Path | None = None,
                agent_fn: Callable | None = None) -> Path:
    from PIL import ImageDraw, ImageOps
    try:
        import pymupdf as fitz  # modern name for PyMuPDF
    except ImportError:
        import fitz

    pdf = pdf.resolve()
    pdf_sha = file_sha256(pdf)
    outdir = root / pdf_output_name(pdf, input_root)
    manifest_path = outdir / "manifest.json"
    run_config = {k: config.get(k, "") for k in (
        "backend", "dpi", "conf", "padding", "min_confidence_for_auto_accept",
        "claude_model", "agent_all", "detector_weights", "detector_format",
        "molscribe_checkpoint", "device")}
    config_hash = hashlib.sha256(json.dumps(run_config, sort_keys=True).encode()).hexdigest()
    if config.get("overwrite") and outdir.exists():
        shutil.rmtree(outdir)
    if manifest_path.exists():
        man = json.loads(manifest_path.read_text())
        if man.get("pdf_sha256") != pdf_sha or man.get("config_hash") != config_hash:
            raise ValueError(f"Resume configuration/input changed for {pdf.name}. "
                             "Use --overwrite to process it from scratch (old results will be deleted).")
    outdir.mkdir(parents=True, exist_ok=True)
    for name in ["pages", "crops", "annotated_pages", "page_detections", "page_text"]:
        (outdir / name).mkdir(exist_ok=True)
    atomic_json(manifest_path, {"source_pdf": str(pdf), "pdf_sha256": pdf_sha,
                                "config": run_config, "config_hash": config_hash,
                                "created_or_resumed_at": utc_now()})
    previous = outdir / "predictions.json"
    saved = {}
    if previous.exists():
        for r in json.loads(previous.read_text(encoding="utf-8")):
            saved[r["molecule_id"]] = r
    errors_path = outdir / "page_errors.json"
    page_errors = json.loads(errors_path.read_text(encoding="utf-8")) if errors_path.exists() else []
    models = recognizer.models
    document = fitz.open(str(pdf))
    scale = config["dpi"] / 72.0
    page_count = document.page_count
    try:
        for i in range(page_count):
            page_num = i + 1
            page = document[i]
            page_file = outdir / "pages" / f"page_{page_num:04d}.png"
            annotations_file = outdir / "annotated_pages" / f"page_{page_num:04d}.png"
            detection_file = outdir / "page_detections" / f"page_{page_num:04d}.json"
            try:
                if not page_file.exists():
                    bitmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    bitmap.save(str(page_file))
                from PIL import Image
                image = Image.open(page_file).convert("RGB")
                (outdir / "page_text" / f"page_{page_num:04d}.txt").write_text(
                    page.get_text("text"), encoding="utf-8")
                if detection_file.exists():
                    found = json.loads(detection_file.read_text(encoding="utf-8"))
                else:
                    if config.get("precomputed_detections"):
                        raise FileNotFoundError(
                            f"Missing detection file for {pdf.name} page {page_num}: "
                            f"{detection_file}. Detector stage must complete before recognition."
                        )
                    bboxes = detector_boxes(detector, page_file, config["conf"])
                    found = [{"bbox": box, "confidence": round(score, 6)} for box, score in bboxes]
                    atomic_json(detection_file, found)
                annotated = image.copy()
                drawing = ImageDraw.Draw(annotated)
                for j, item in enumerate(found, start=1):
                    molid = f"page_{page_num:04d}_mol_{j:04d}"
                    try:
                        bbox = normalized_bbox(item["bbox"], image.width,
                                               image.height, config["padding"])
                    except ValueError as bad_bbox:
                        page_errors.append({"page": page_num, "stage": "bbox",
                                            "molecule_id": molid, "error": str(bad_bbox)})
                        continue
                    score = float(item["confidence"])
                    drawing.rectangle(bbox, outline=(210, 25, 25), width=4)
                    drawing.text((bbox[0], max(0, bbox[1]-16)), f"{molid} {score:.2f}", fill=(190, 0, 0))
                    crop_path = outdir / "crops" / f"{molid}.png"
                    if not crop_path.exists():
                        image.crop(tuple(bbox)).save(crop_path)
                    old = saved.get(molid)
                    if old:
                        had_model_error = any(old.get(f"{m}_error") for m in models)
                        if not config.get("retry_errors") and old.get("status") in {"complete", "error"}:
                            continue
                        if config.get("retry_errors") and not had_model_error and old.get("status") == "complete":
                            continue
                    record: dict[str, Any] = {
                        "document": pdf.name, "document_sha256": pdf_sha, "page": page_num,
                        "molecule_id": molid, "detector": "MolDetv2-Doc",
                        "detection_confidence": score, "bbox_xyxy_pixels": bbox,
                        "bbox_xyxy_pdf_points": [round(v / scale, 2) for v in bbox],
                        "crop_path": str(crop_path.relative_to(outdir)),
                        "source_page_path": str(page_file.relative_to(outdir)),
                        "nearby_pdf_text": nearby_text(page, bbox, scale),
                        "decimer_smiles": "", "decimer_canonical": "", "decimer_valid": False,
                        "decimer_seconds": None, "decimer_error": "",
                        "molscribe_smiles": "", "molscribe_canonical": "", "molscribe_valid": False,
                        "molscribe_seconds": None, "molscribe_error": "",
                        "canonical_agreement": None, "selected_smiles": "", "selected_model": "",
                        "selected_valid": False, "review_required": False, "review_reasons": [],
                        "agent_action": "not_enabled", "agent_reason": "", "retry_smiles": "",
                        "retry_valid": None, "status": "processing"
                    }
                    for model in models:
                        started = time.perf_counter()
                        try:
                            prediction = recognizer.predict(crop_path, model)
                            validation = validate_smiles(prediction)
                            record[f"{model}_smiles"] = prediction
                            record[f"{model}_canonical"] = validation["canonical"]
                            record[f"{model}_valid"] = validation["valid"]
                            record[f"_{model}_flags"] = validation["flags"]
                        except Exception as error:
                            record[f"{model}_error"] = f"{type(error).__name__}: {error}"[:500]
                            record[f"_{model}_flags"] = []
                        record[f"{model}_seconds"] = round(time.perf_counter()-started, 3)
                    if len(models) == 2:
                        valid_both = all(record[f"{m}_valid"] for m in models)
                        record["canonical_agreement"] = (
                            record["decimer_canonical"] == record["molscribe_canonical"]
                            if valid_both else None)
                        # Consensus selects one canonical molecule only if both independently
                        # recognized the same valid structure. Disagreements remain unresolved.
                        if record["canonical_agreement"] is True:
                            record["selected_model"] = "consensus"
                            record["selected_smiles"] = record["decimer_canonical"]
                            record["selected_valid"] = True
                    else:
                        model = models[0]
                        record["selected_model"] = model
                        record["selected_smiles"] = record[f"{model}_smiles"]
                        record["selected_valid"] = record[f"{model}_valid"]
                    record["review_reasons"] = review_flags(
                        record, models, config["min_confidence_for_auto_accept"])
                    record["review_required"] = bool(record["review_reasons"])
                    if config["claude_model"] and (config["agent_all"] or record["review_required"]):
                        try:
                            decision = claude_decision(crop_path, record, config["claude_model"], agent_fn)
                            record["agent_action"] = decision["action"]
                            record["agent_reason"] = decision["reason"]
                            if decision["action"] == "retry_preprocessing":
                                source = image.crop(tuple(bbox)).convert("L")
                                retry_crop = outdir / "crops" / f"{molid}_enhanced.png"
                                ImageOps.autocontrast(source).convert("RGB").save(retry_crop)
                                primary = models[0]
                                new_smiles = recognizer.predict(retry_crop, primary)
                                record["retry_smiles"] = new_smiles
                                record["retry_valid"] = validate_smiles(new_smiles)["valid"]
                                record["review_reasons"].append("agent_requested_retry")
                                record["review_required"] = True
                            elif decision["action"] in {"flag_review", "not_molecule"}:
                                record["review_required"] = True
                                record["review_reasons"].append("agent_" + decision["action"])
                            elif decision["action"] == "accept":
                                # Claude cannot override syntax flags/recognition disagreement.
                                record["review_required"] = bool(record["review_reasons"])
                        except Exception as error:
                            record["agent_action"] = "agent_error"
                            record["agent_reason"] = f"{type(error).__name__}: {error}"[:500]
                            record["review_required"] = True
                            record["review_reasons"].append("agent_api_error")
                    record["status"] = "error" if all(record[f"{m}_error"] for m in models) else "complete"
                    saved[molid] = record
                    export_document(outdir, saved, {"pages_total": page_count, "pages_processed": page_num})
                    print(f"  {pdf.name} page={page_num}/{page_count} mol={j}/{len(found)} "
                          f"status={record['status']} review={record['review_required']}", flush=True)
                annotated.save(annotations_file)
                print(f"Page {page_num}/{page_count}: {len(found)} candidate regions", flush=True)
            except Exception as e:
                page_errors.append({"page": page_num, "stage": "page", "error": f"{type(e).__name__}: {e}"})
                atomic_json(errors_path, page_errors)
                print(f"WARNING: {pdf.name} page {page_num}: {e}", flush=True)
                # In staged mode missing detections must fail the document, never
                # be treated as a successful paper with zero molecules.
                if config.get("precomputed_detections"):
                    raise
                continue
    finally:
        document.close()
    atomic_json(errors_path, page_errors)
    export_document(outdir, saved, {"pages_total": page_count,
                                    "pages_with_errors": len(set(e["page"] for e in page_errors)),
                                    "source_pdf": str(pdf)})
    return outdir


def discover_pdfs(input_path: Path, recursive: bool) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() != ".pdf":
            raise ValueError("Input file must be a PDF")
        return [input_path.resolve()]
    if not input_path.is_dir():
        raise FileNotFoundError(f"Input PDF directory not found: {input_path}")
    found = input_path.rglob("*") if recursive else input_path.glob("*")
    return sorted(p.resolve() for p in found if p.is_file() and p.suffix.lower() == ".pdf")


def aggregate(root: Path) -> dict:
    records = []
    documents = []
    for summary_path in sorted(root.glob("*/summary.json")):
        docdir = summary_path.parent
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            documents.append({"output_folder": docdir.name, **summary})
            records.extend(json.loads((docdir / "predictions.json").read_text(encoding="utf-8")))
        except Exception as e:
            print(f"WARNING cannot aggregate {docdir}: {e}")
    atomic_csv(root / "ALL_PDFS_predictions.csv", records)
    atomic_json(root / "ALL_PDFS_predictions.json", records)
    total = len(records)
    result = {
        "pdfs_with_exports": len(documents), "detected_crops": total,
        "decimer_valid_count": sum(bool(r.get("decimer_valid")) for r in records),
        "molscribe_valid_count": sum(bool(r.get("molscribe_valid")) for r in records),
        "review_required_count": sum(bool(r.get("review_required")) for r in records),
        "notes": "Candidate crops may not be molecules. Valid SMILES is not accuracy.",
    }
    atomic_json(root / "ALL_PDFS_summary.json", result)
    atomic_json(root / "ALL_PDFS_document_summaries.json", documents)
    return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="End-to-end PDF-to-SMILES on ALL PDFs and ALL pages")
    p.add_argument("--input", required=True, help="PDF file or directory of PDFs")
    p.add_argument("--output", required=True, help="Output folder (keep outside input directory)")
    p.add_argument("--recursive", action="store_true", help="Find PDF files in subdirectories too")
    p.add_argument("--backend", default="decimer", choices=["decimer", "molscribe", "both"])
    p.add_argument("--molscribe-checkpoint", default="")
    p.add_argument("--device", default="", help="MolScribe torch device, e.g. cuda or cpu")
    p.add_argument("--detector-weights", default="", help="Local MolDetv2-Doc .pt/.onnx")
    p.add_argument("--detector-format", choices=["pt", "onnx"], default="pt")
    p.add_argument("--dpi", type=int, default=180)
    p.add_argument("--conf", type=float, default=0.5)
    p.add_argument("--padding", type=int, default=9)
    p.add_argument("--min-confidence-for-auto-accept", type=float, default=0.7)
    p.add_argument("--claude-model", default="", help="Optional Claude API model ID; incurs costs")
    p.add_argument("--agent-all", action="store_true", help="Ask agent to inspect every crop")
    p.add_argument("--overwrite", action="store_true", help="Delete prior exports for these PDFs")
    p.add_argument("--retry-errors", action="store_true", help="Rerun records with model failures")
    p.add_argument("--precomputed-detections", action="store_true",
                   help="Consume detection JSON written by prepare_detections.py; do not load PyTorch detector")
    args = p.parse_args(argv)
    if not 72 <= args.dpi <= 600 or not 0 < args.conf <= 1:
        p.error("--dpi must be 72..600 and --conf must be (0,1]")
    inp, out = Path(args.input).expanduser().resolve(), Path(args.output).expanduser().resolve()
    if args.recursive and inp.is_dir() and (out == inp or inp in out.parents):
        p.error("With --recursive, output must be OUTSIDE the input PDF directory")
    pdfs = discover_pdfs(inp, args.recursive)
    if not pdfs:
        p.error("No PDFs found in input folder")
    out.mkdir(parents=True, exist_ok=True)
    cfg = vars(args)
    try:
        print(f"Found {len(pdfs)} PDF(s). Loading detector + {args.backend} models...", flush=True)
        detector = None if args.precomputed_detections else load_detector(args.detector_weights, args.detector_format)
        if args.precomputed_detections:
            print("STAGE 2: Reading existing detection JSON, no detector loaded", flush=True)
        recognizer = ModelAdapter(args.backend, args.molscribe_checkpoint, args.device)
    except Exception as e:
        print(f"MODEL INITIALIZATION FAILED: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    failures = []
    for n, pdf in enumerate(pdfs, 1):
        print(f"\n[{n}/{len(pdfs)}] Processing all pages: {pdf}", flush=True)
        try:
            target = run_one_pdf(pdf, out, detector, recognizer, config=cfg,
                                 input_root=inp if inp.is_dir() else None)
            print(f"Complete: {target}", flush=True)
        except Exception as e:
            failures.append({"pdf": str(pdf), "error": f"{type(e).__name__}: {e}"})
            print(f"FAILED: {pdf.name}: {e}", flush=True)
    atomic_json(out / "batch_errors.json", failures)
    totals = aggregate(out)
    print(f"\nALL PDF RESULTS: {totals}", flush=True)
    print(f"Saved: {out / 'ALL_PDFS_predictions.csv'}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
