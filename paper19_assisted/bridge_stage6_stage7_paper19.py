#!/usr/bin/env python3
"""MolScout Paper 19 Table 9: non-destructive Stage 6 and Stage 7 bridge.

Inputs:
    (a) existing Stages 4-7 molecules.csv, no changes to it
    (b) human-transcribed, source-PDF Table 9 enumeration CSV
    (c) optionally original saved four-reader predictions and ground-truth CSV

Creates a REVIEW-ONLY combined export and a DEVELOPMENT overlap analysis.
Does not elevate any source-derived structure to a verified extraction.
Does not rerun OCSR or require ground truth for assembling molecules.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from rdkit import Chem

READERS = ("molscribe", "molnextr", "molglyph", "decimer")
VARIABLES = ("A", "Ra", "Rb", "Rc", "Rd")
PROVISIONAL_STATE = "pending_independent_source_scaffold_review"
EXTRA_COLUMNS = (
    "enumeration_id", "source_table", "source_pdf", "source_crop_bbox_pdf_points",
    "scaffold_acquisition", "source_graph_verified", "variables_json", "evidence_scope",
)


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError(f"CSV is empty or has no header: {path}")
        return list(reader.fieldnames), list(reader)


def write_csv(path: Path, rows: list[dict], fields: list[str]):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def truthy(value: Any) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes")


def falsey(value: Any) -> bool:
    return str(value).strip().lower() in ("false", "0", "no", "")


def canonical(value: Any) -> str:
    s = str(value or "").strip()
    if s.lower() in ("", "nan", "none", "null"):
        return ""
    m = Chem.MolFromSmiles(s)
    if not m:
        return ""
    return Chem.MolToSmiles(m, canonical=True, isomericSmiles=True)


def require_headers(fields: list[str], required: set[str], path: Path):
    missing = sorted(required - set(fields))
    if missing:
        raise ValueError(f"Missing {missing} in {path}")


def build_candidate_rows(stage5_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    if len(stage5_rows) != 13:
        raise ValueError(f"Expected 13 Paper 19/Table 9 records, got {len(stage5_rows)}")
    seen_names, seen_smiles = set(), set()
    result = []
    for row in stage5_rows:
        name = row["compound"].strip()
        if not name or name in seen_names:
            raise ValueError(f"Empty or repeated compound label: {name!r}")
        seen_names.add(name)
        if str(row["paper_id"]).strip() != "19" or str(row["source_page"]).strip() != "8" or str(row["source_table"]).strip() != "9":
            raise ValueError(f"Unexpected document provenance in compound {name!r}")
        if not truthy(row.get("rdkit_valid")):
            raise ValueError(f"Stage 5 indicates invalid molecule: {name}")
        if not falsey(row.get("ground_truth_input_used")):
            raise ValueError(f"Ground truth used to generate a candidate: {name}")
        smiles = canonical(row.get("generated_smiles"))
        if not smiles:
            raise ValueError(f"Unparseable SMILES for {name}")
        if smiles in seen_smiles:
            raise ValueError(f"Non-unique generated structure for {name}")
        seen_smiles.add(smiles)
        variables = {col: row[col].strip() for col in VARIABLES}
        if variables["A"] not in {"CH", "N"} or any(variables[col] not in {"F", "H"} for col in VARIABLES[1:]):
            raise ValueError(f"Malformed substitution table values for {name}")
        result.append({
            "paper_id": "19", "page": "8", "region_id": "",
            "source_type": "human_assisted_scaffold_table_enumeration",
            "crop_path": "", "bbox_xyxy_pdf_points": "",
            "smiles": smiles, "compound_label": name,
            "compound_label_verified": "False",
            "nearby_unverified_label_candidates": "[]",
            "confidence": "development_consistent_source_review_pending",
            "agreeing_models": "", "agreement_primary": "0", "status": PROVISIONAL_STATE,
            "ground_truth_verified": "False",
            "review_reason": "Human-transcribed PDF scaffold and five site mappings require source-image sign-off; development GT comparison is not independent extraction",
            "enumeration_id": f"paper19_t9_{name}",
            "source_table": "9",
            "source_pdf": row.get("source_pdf", ""),
            "source_crop_bbox_pdf_points": row.get("source_crop_bbox_pdf_points", ""),
            "scaffold_acquisition": "human_transcription_from_pdf_diagram",
            "source_graph_verified": "False",
            "variables_json": json.dumps(variables, sort_keys=True),
            "evidence_scope": "source_pdf_p8_table9_plus_manual_template;development_only",
        })
    return result


def region_prediction_counts(rows: list[dict[str, str]], paper: str) -> Counter:
    """Optimistic union of ALL valid reader candidates, once per unique region.

    This is not an automated model consensus or deployment prediction. Each
    reader's candidate may match a GT SMILES; duplicated votes in the same
    crop are not counted as separate molecules.
    """
    counts = Counter()
    seen_regions = set()
    for row in rows:
        if str(row["paper_id"]).strip() != paper:
            continue
        key = (str(row["paper_id"]).strip(), str(row["page"]).strip(), str(row["region_id"]).strip())
        if key in seen_regions:
            raise ValueError(f"Duplicate four-reader region {key}")
        seen_regions.add(key)
        for smiles in {canonical(row.get(f"{reader}_canonical")) for reader in READERS} - {""}:
            counts[smiles] += 1
    return counts


def overlap(reference: Counter, predicted: Counter) -> int:
    return sum(min(n, predicted.get(smiles, 0)) for smiles, n in reference.items())


def evaluation_report(candidates: list[dict], prediction_rows: list[dict], reference_rows: list[dict]) -> tuple[list[dict], dict]:
    paper = "19"
    gt_paper = [r for r in reference_rows if str(r["paper_id"]).strip() == paper]
    if not gt_paper:
        raise ValueError("Paper 19 has no references in supplied reference CSV")
    reference = Counter(s for r in gt_paper if (s := canonical(r.get("reference_smiles"))))
    if not reference:
        raise ValueError("All Paper 19 reference structures invalid or absent")
    before = region_prediction_counts(prediction_rows, paper)
    after = before.copy()
    for item in candidates:
        after[item["smiles"]] += 1
    baseline = overlap(reference, before)
    assisted = overlap(reference, after)
    rows = [
        {
            "scenario": "four_reader_oracle_union_saved_regions",
            "paper_id": paper,
            "reference_records": len(gt_paper),
            "parseable_reference_records": sum(reference.values()),
            "matched_reference_records": baseline,
            "paper_reference_overlap_pct": round(100 * baseline / sum(reference.values()), 2),
            "candidate_generated_count": 0,
            "interpretation": "Optimistic model union over 4 saved readers; not production accuracy or F1",
        },
        {
            "scenario": "four_reader_plus_13_human_assisted_provisional",
            "paper_id": paper,
            "reference_records": len(gt_paper),
            "parseable_reference_records": sum(reference.values()),
            "matched_reference_records": assisted,
            "paper_reference_overlap_pct": round(100 * assisted / sum(reference.values()), 2),
            "candidate_generated_count": len(candidates),
            "interpretation": "Development-only scenario; scaffold manually transcribed from PDF and source review not approved; not independent recovery/F1",
        }
    ]
    covered_source = sum(min(reference.get(smiles, 0), 1) for smiles in {c["smiles"] for c in candidates})
    stats = {
        "paper_id": paper,
        "paper19_reference_count": len(gt_paper),
        "paper19_parseable_reference_count": sum(reference.values()),
        "baseline_matched_reference_records": baseline,
        "assisted_provisional_matched_reference_records": assisted,
        "additional_development_reference_overlap": assisted - baseline,
        "source_derived_candidate_molecules": len(candidates),
        "source_candidate_reference_matches_in_development": covered_source,
        "metric_warning": "Paper-level reference overlap only. Not molecule-detection precision/recall/F1, not crop-level accuracy, and not independent model evaluation.",
    }
    return rows, stats


def run(molecules_file: Path, source_file: Path, out: Path,
        predictions_file: Path | None = None, references_file: Path | None = None) -> dict:
    mol_fields, molecules = load_csv(molecules_file)
    source_fields, source = load_csv(source_file)
    require_headers(mol_fields, {"paper_id", "page", "source_type", "smiles", "compound_label", "status"}, molecules_file)
    require_headers(source_fields, {"paper_id", "source_page", "source_table", "compound", "generated_smiles", "rdkit_valid", "ground_truth_input_used", *VARIABLES}, source_file)

    candidates = build_candidate_rows(source)
    if any(row.get("source_type") == "human_assisted_scaffold_table_enumeration" and row.get("enumeration_id", "").startswith("paper19_t9_") for row in molecules):
        raise ValueError("Original molecules.csv already appears to contain Paper 19 Table 9 bridge records. Abort to avoid duplicate entries")

    out.mkdir(parents=True, exist_ok=True)
    fields = mol_fields + [col for col in EXTRA_COLUMNS if col not in mol_fields]
    write_csv(out / "stage6_paper19_provisional_candidates.csv", candidates, fields)
    write_csv(out / "stage6_molecules_with_provisional_paper19.csv", molecules + candidates, fields)

    summary = {
        "original_molecules_csv": str(molecules_file),
        "original_stage6_rows": len(molecules),
        "added_review_only_rows": len(candidates),
        "combined_review_rows": len(molecules) + len(candidates),
        "source_scaffold_status": "human_transcribed_from_PDF_not_independently_approved",
        "promoted_to_verified_export": 0,
        "original_molecules_csv_modified": False,
        "new_candidate_output": str(out / "stage6_paper19_provisional_candidates.csv"),
        "new_review_export": str(out / "stage6_molecules_with_provisional_paper19.csv"),
        "reference_assisted_development_matches": "13/13 as previously observed; NOT a blind evaluation",
    }
    if bool(predictions_file) != bool(references_file):
        raise ValueError("Provide both --predictions and --references, or neither")
    if predictions_file and references_file:
        pfields, predictions = load_csv(predictions_file)
        rfields, references = load_csv(references_file)
        require_headers(pfields, {"paper_id", "page", "region_id", *(f"{r}_canonical" for r in READERS)}, predictions_file)
        require_headers(rfields, {"paper_id", "reference_smiles"}, references_file)
        evaluation_rows, evaluation_stats = evaluation_report(candidates, predictions, references)
        write_csv(out / "stage7_paper19_development_scenarios.csv", evaluation_rows, list(evaluation_rows[0]))
        summary["development_evaluation"] = evaluation_stats
    (out / "integration_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out / "SOURCE_REVIEW_CHECKLIST.md").write_text(
        "# Paper 19, Table 9: Source scaffold approval checklist\n\n"
        "This is **human-assisted** Markush enumeration, not fully automatic OCSR.\n\n"
        "Inspect `paper19_table9_scaffold.png` side by side with `source_scaffold_atom_mapping_review.svg`.\n\n"
        "- [ ] Verify the chlorophenyl/heterocycle connection and exact ring topology.\n"
        "- [ ] Verify the carbonyl and propylsulfonamide connections.\n"
        "- [ ] Verify A lies on the correct five-member-ring carbon (CH/N).\n"
        "- [ ] Verify Ra/Rb/Rc/Rd map in the intended clockwise order on the benzoyl phenyl ring.\n"
        "- [ ] Verify all 13 compound/table assignments against the source PDF, not only the reference CSV.\n"
        "- [ ] Identify reviewer, date, source PDF page, and commit hash before marking approved.\n\n"
        "**Until signed off, all 13 rows retain `pending_independent_source_scaffold_review`.**\n"
        "Do not report development-set 13/13 agreement or paper-level overlap as held-out accuracy, model-only recall, or F1.\n",
        encoding="utf-8"
    )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--molecules", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, default=None)
    parser.add_argument("--references", type=Path, default=None)
    args = parser.parse_args()
    summary = run(args.molecules, args.source, args.out, args.predictions, args.references)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
