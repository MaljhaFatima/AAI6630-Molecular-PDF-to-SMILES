"""Ground-truth OCSR benchmark for a public image/SMILES manifest (e.g. BioVista OCSR).

Input manifest CSV with image_path,smiles (and optional sample_id). No scores made up.
Examples:
  python evaluate_public_ocsr.py --manifest biovista_ocsr_manifest.csv --backend decimer --output outputs/biovista
  python evaluate_public_ocsr.py --manifest biovista_ocsr_manifest.csv --backend both --output outputs/biovista

The user prepares the manifest from the official dataset. This is NOT an official
BioVista scoring script; consult the BioMiner repository for its full protocol.
"""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import time

from ocsr_pipeline import ModelAdapter, atomic_csv, atomic_json, validate_smiles


def score_structure(pred: str, reference: str) -> dict:
    """Compute exact canonical match and fingerprint similarity for reference-labeled images."""
    from rdkit import Chem, DataStructs
    from rdkit.Chem import rdFingerprintGenerator
    p = validate_smiles(pred)
    g = validate_smiles(reference)
    result = {"predicted_valid": p["valid"], "reference_valid": g["valid"],
              "exact_isomeric_canonical_match": False, "tanimoto_morgan": None}
    if p["valid"] and g["valid"]:
        result["exact_isomeric_canonical_match"] = p["canonical"] == g["canonical"]
        fpgen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
        pmol, gmol = Chem.MolFromSmiles(pred), Chem.MolFromSmiles(reference)
        result["tanimoto_morgan"] = round(float(DataStructs.TanimotoSimilarity(
            fpgen.GetFingerprint(pmol), fpgen.GetFingerprint(gmol))), 6)
    return result


def evaluate_manifest(manifest: Path, output: Path, backend: str,
                      molscribe_checkpoint: str = "", image_root: Path | None = None,
                      predictor=None) -> dict:
    if not manifest.is_file():
        raise FileNotFoundError(manifest)
    if output.exists() and output.is_file():
        raise ValueError("Output must be a directory")
    output.mkdir(parents=True, exist_ok=True)
    with manifest.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"image_path", "smiles"}.issubset(rows[0]):
        raise ValueError("Manifest must have columns image_path and smiles")
    models = ["decimer", "molscribe"] if backend == "both" else [backend]
    if predictor is None:
        predictor = ModelAdapter(backend, molscribe_checkpoint)
    scores_file = output / "public_benchmark_predictions.json"
    old_rows = json.loads(scores_file.read_text()) if scores_file.exists() else []
    scores = {r["sample_id"]: r for r in old_rows}
    for index, row in enumerate(rows):
        sample = str(row.get("sample_id") or row["image_path"])
        if sample in scores:
            continue
        src = Path(row["image_path"])
        image = src if src.is_absolute() else (image_root or manifest.parent) / src
        if not image.is_file():
            result = {"sample_id": sample, "image_path": str(image),
                      "reference_smiles": row["smiles"], "error": "missing_image"}
        else:
            result = {"sample_id": sample, "image_path": str(image),
                      "reference_smiles": row["smiles"], "error": ""}
            for m in models:
                t0 = time.perf_counter()
                try:
                    prediction = predictor.predict(image, m)
                    result[f"{m}_smiles"] = prediction
                    for key, val in score_structure(prediction, row["smiles"]).items():
                        result[f"{m}_{key}"] = val
                except Exception as e:
                    result[f"{m}_error"] = f"{type(e).__name__}: {e}"[:400]
                result[f"{m}_seconds"] = round(time.perf_counter()-t0, 3)
        scores[sample] = result
        atomic_json(scores_file, list(scores.values()))
        print(f"[{index+1}/{len(rows)}] {sample}", flush=True)
    all_rows = list(scores.values())
    # Avoid mixing old output records with different data. Caller should pick a new output folder
    atomic_csv(output / "public_benchmark_predictions.csv", all_rows, sorted({k for r in all_rows for k in r}))
    summary = {"n_manifest": len(rows), "n_prediction_rows": len(all_rows),
               "evaluation": "exact isomeric-canonical match + Morgan-radius-2 fingerprint Tanimoto",
               "official_biovista_protocol": False,
               "note": "Use official BioVista evaluator for headline benchmark numbers; this is a supplementary reproducible scorer."}
    for m in models:
        eligible = [r for r in all_rows if r.get(f"{m}_reference_valid")]
        n = len(eligible)
        summary[m] = {
            "n_valid_references": n,
            "n_predictions_parseable": sum(bool(r.get(f"{m}_predicted_valid")) for r in eligible),
            "exact_matches": sum(bool(r.get(f"{m}_exact_isomeric_canonical_match")) for r in eligible),
            "exact_match_accuracy": (
                sum(bool(r.get(f"{m}_exact_isomeric_canonical_match")) for r in eligible)/n if n else None),
            "mean_tanimoto_all": (sum(float(r.get(f"{m}_tanimoto_morgan") or 0) for r in eligible)/n if n else None)
        }
    atomic_json(output / "public_benchmark_summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description="Evaluate OCSR models on reference-labeled molecular images")
    parser.add_argument("--manifest", required=True, help="CSV with image_path,smiles[,sample_id]")
    parser.add_argument("--output", required=True)
    parser.add_argument("--image-root", default="")
    parser.add_argument("--backend", choices=["decimer", "molscribe", "both"], default="decimer")
    parser.add_argument("--molscribe-checkpoint", default="")
    args = parser.parse_args()
    summary = evaluate_manifest(Path(args.manifest), Path(args.output), args.backend,
        args.molscribe_checkpoint, Path(args.image_root) if args.image_root else None)
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
