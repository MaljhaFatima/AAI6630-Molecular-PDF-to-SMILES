"""Extract candidate compound/variable table rows from MolScout Stage 4 context.

No SMILES is generated: variable strings such as 'CH2' or '-N=' are not
molecule-ready fragments without a verified source scaffold/atom mapping.

Example:
 python stage5_table_candidates.py --context stages4_7/context.jsonl --out stages4_7/stage5_review
"""
from __future__ import annotations
import argparse
import csv
import json
import re
from pathlib import Path

IDENTIFIER = re.compile(r"(?:compound|cmpd\.?|entry)", re.I)
VARIABLE = re.compile(r"(?:R\d*|A|B|X\d*|Y\d*)", re.I)

def normalize(value) -> str:
    return re.sub(r"\s+", "", str(value or "")).strip()

def parse_compound_table(page: dict, table: dict) -> tuple[list[dict], list[dict]]:
    raw_rows = table.get("cells", [])
    if not isinstance(raw_rows, list):
        return [], []
    headers = []
    for header_index, raw in enumerate(raw_rows):
        cells = list(raw) if isinstance(raw, (list, tuple)) else []
        id_cols = [i for i, value in enumerate(cells)
                   if IDENTIFIER.fullmatch(normalize(value))]
        groups = []
        for offset, start in enumerate(id_cols):
            stop = id_cols[offset + 1] if offset + 1 < len(id_cols) else len(cells)
            variable_cols = {i: normalize(v).upper()
                             for i, v in enumerate(cells[start + 1:stop], start + 1)
                             if VARIABLE.fullmatch(normalize(v))}
            if variable_cols:
                groups.append((start, variable_cols))
        if groups:
            headers.append((header_index, groups, cells))
    candidates = []
    audit = []
    for section, (header_index, groups, header_cells) in enumerate(headers):
        last_row = headers[section + 1][0] if section + 1 < len(headers) else len(raw_rows)
        audit.append({
            "paper_id": page["paper_id"], "page": page["page"],
            "table_index": table.get("table_index"),
            "header_row_index": header_index,
            "header_cells_json": json.dumps(header_cells, ensure_ascii=False),
            "compound_groups": len(groups), "source_type": table.get("source", ""),
            "verified": False,
        })
        for row_index in range(header_index + 1, last_row):
            raw = raw_rows[row_index]
            cells = list(raw) if isinstance(raw, (list, tuple)) else []
            for compound_col, variable_cols in groups:
                compound = normalize(cells[compound_col]) if compound_col < len(cells) else ""
                if not compound or len(compound) > 35 or compound.lower() in {"compound", "entry", "na", "n/a"}:
                    continue
                variable_values = {
                    variable: str(cells[i] or "").replace("\n", " ").strip()
                    for i, variable in variable_cols.items()
                    if i < len(cells) and str(cells[i] or "").strip()
                }
                if not variable_values:
                    continue
                candidates.append({
                    "paper_id": page["paper_id"], "page": page["page"],
                    "table_index": table.get("table_index"),
                    "header_row_index": header_index, "row_index": row_index,
                    "compound_label_raw": compound,
                    "variable_values_json": json.dumps(variable_values, ensure_ascii=False),
                    "row_cells_json": json.dumps(cells, ensure_ascii=False),
                    "table_bbox_pdf_points_json": json.dumps(table.get("bbox_pdf_points")),
                    "scaffold_region_id": "", "attachment_atom_mapping": "",
                    "compound_label_verified": False, "structure_link_verified": False,
                    "ready_for_rdkit_enumeration": False,
                    "status": "candidate_only_requires_source_graph_review",
                })
    return candidates, audit

def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

def extract(context_path: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    candidates, audit, ring = [], [], []
    seen = set()
    with context_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            page = json.loads(line)
            for table in page.get("tables", []):
                c, a = parse_compound_table(page, table)
                candidates.extend(c)
                audit.extend(a)
            for r in page.get("rgroup_candidates", []):
                variable = normalize(r.get("variable", "")).upper()
                value = normalize(r.get("value_text", "")).upper().rstrip(")")
                source = str(r.get("source_text", ""))
                # Stage 4 textual cue only, NOT an established atom-map instruction.
                if variable == "A" and value in {"CH", "N"} and "azaindol" in source.lower():
                    key = (str(page["paper_id"]), int(page["page"]), variable, value)
                    if key in seen:
                        continue
                    seen.add(key)
                    ring.append({"paper_id": page["paper_id"], "page": page["page"],
                                 "variable": variable, "candidate_value": value,
                                 "source_text": source, "target_scaffold_atom_map": "",
                                 "linked_compound_label": "", "verified": False,
                                 "status": "ring_atom_mapping_required"})

    candidate_cols = ["paper_id", "page", "table_index", "header_row_index", "row_index",
                      "compound_label_raw", "variable_values_json", "row_cells_json",
                      "table_bbox_pdf_points_json", "scaffold_region_id", "attachment_atom_mapping",
                      "compound_label_verified", "structure_link_verified",
                      "ready_for_rdkit_enumeration", "status"]
    audit_cols = ["paper_id", "page", "table_index", "header_row_index",
                  "header_cells_json", "compound_groups", "source_type", "verified"]
    ring_cols = ["paper_id", "page", "variable", "candidate_value", "source_text",
                 "target_scaffold_atom_map", "linked_compound_label", "verified", "status"]
    write_csv(out / "compound_table_candidates.csv", candidates, candidate_cols)
    write_csv(out / "chemical_table_header_audit.csv", audit, audit_cols)
    write_csv(out / "ring_atom_variant_candidates.csv", ring, ring_cols)
    summary = {"candidate_compound_rows": len(candidates),
               "chemical_table_header_sections": len(audit),
               "ring_atom_variant_candidates": len(ring),
               "verified_structure_links": 0, "verified_enumerations": 0,
               "note": "These are extracted table candidates, not verified structures or SMILES."}
    (out / "compound_table_screening_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(extract(args.context, args.out), indent=2))

if __name__ == "__main__":
    main()
