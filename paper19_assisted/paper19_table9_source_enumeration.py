#!/usr/bin/env python3
"""Paper 19 Table 9: supervised PDF-sourced Markush scaffold enumeration.

Important evaluation boundary:
  - SOURCE_TEMPLATE was transcribed by a human from the *visible source PDF*
    page-8 scaffold drawing, not learned automatically and not read from GT.
  - This is HUMAN-ASSISTED, NOT FULLY AUTOMATED EXTRACTION.
  - Source/atom mapping requires visual sign-off. The RDKit-valid output is
    provisional and is NEVER silently merged with final MolScout molecules.csv.
  - The optional evaluation uses ground truth only after generation (in another
    script; this module does not accept a ground-truth path).

Usage:
 python paper19_table9_source_enumeration.py \
   --audit /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/paper19_table9_normalized_draft.csv \
   --source /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_scaffold/scaffold_source.json \
   --out /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_enumeration
"""
from __future__ import annotations
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Draw
from rdkit.Chem.Draw import rdMolDraw2D

# Independently transcribed from the Paper 19 PDF page 8 scaffold drawing.
# The scaffold is instantiated at A=CH, Ra=F, Rb=H, Rc=H, Rd=F (VMF control).
# Atom-map annotations mark the *five* variable positions, not the source atom indices.
# Important: aromatic CH sites MUST use [cH] when an explicit atom map is used.
SOURCE_TEMPLATE = (
    "CCCS(=O)(=O)Nc1[c:101](F)"
    "c(C(=O)c2[cH:105][nH]c3ncc(-c4ccc(Cl)cc4)cc23)"
    "[c:104](F)[cH:103][cH:102]1"
)
SITES = {"Ra": 101, "Rb": 102, "Rc": 103, "Rd": 104}
A_SITE = 105
VARIABLES = ("Ra", "Rb", "Rc", "Rd")


def by_map(rw, label):
    matched = [atom for atom in rw.GetAtoms() if atom.GetAtomMapNum() == label]
    if len(matched) != 1:
        raise ValueError(f"Expected exactly one atom with map {label}, got {len(matched)}")
    return matched[0]


def clean_mol(mol):
    for atom in mol.GetAtoms():
        atom.SetAtomMapNum(0)
    Chem.SanitizeMol(mol)
    return mol


def canonical(mol):
    return Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)


def source_template_mol():
    mol = Chem.MolFromSmiles(SOURCE_TEMPLATE)
    if mol is None:
        raise ValueError("The manually transcribed source scaffold cannot be parsed")
    for label in (*SITES.values(), A_SITE):
        by_map(Chem.RWMol(mol), label)
    return mol


def construct(a_value, values):
    if a_value not in ("CH", "N"):
        raise ValueError(f"A must be CH or N; got {a_value!r}")
    if set(values) != set(VARIABLES) or any(v not in ("H", "F") for v in values.values()):
        raise ValueError(f"Expected four H/F sites, got {values!r}")
    rw = Chem.RWMol(source_template_mol())
    # Remove all source-template F atoms at variable positions. Original site
    # identities survive as atom-map numbers even as indices change.
    remove = set()
    for label in SITES.values():
        atom = by_map(rw, label)
        if not atom.GetIsAromatic() or atom.GetAtomicNum() != 6:
            raise ValueError(f"Mapped variable site {label} is not aromatic carbon")
        for neighbor in atom.GetNeighbors():
            if neighbor.GetAtomicNum() == 9:
                remove.add(neighbor.GetIdx())
    for idx in sorted(remove, reverse=True):
        rw.RemoveAtom(idx)

    # Five-member ring atom variable A (C-H -> aromatic N).
    a_atom = by_map(rw, A_SITE)
    if a_value == "N":
        a_atom.SetAtomicNum(7)
        a_atom.SetNumExplicitHs(0)
        a_atom.SetNoImplicit(True)
    else:
        a_atom.SetAtomicNum(6)
        a_atom.SetNumExplicitHs(1)
        a_atom.SetNoImplicit(True)

    # Aromatic substituent sites. [cH] (H) and [c]-F (F) valences are
    # explicitly maintained to avoid creating radical carbons.
    for site, map_num in SITES.items():
        atom = by_map(rw, map_num)
        value = values[site]
        atom.SetNumExplicitHs(1 if value == "H" else 0)
        atom.SetNoImplicit(True)
        if value == "F":
            f_idx = rw.AddAtom(Chem.Atom("F"))
            rw.AddBond(atom.GetIdx(), f_idx, Chem.BondType.SINGLE)

    final = clean_mol(rw.GetMol())
    return canonical(final)


def render_map_template(out):
    mol = source_template_mol()
    visual = Chem.Mol(mol)
    for atom in visual.GetAtoms():
        label = atom.GetAtomMapNum()
        if label == A_SITE:
            atom.SetProp("atomNote", "A")
        for site, mapped in SITES.items():
            if label == mapped:
                atom.SetProp("atomNote", site)
        atom.SetAtomMapNum(0)
    Chem.rdDepictor.Compute2DCoords(visual)
    drawer = rdMolDraw2D.MolDraw2DSVG(1250, 750)
    drawer.DrawMolecule(visual)
    drawer.FinishDrawing()
    path = out / "source_scaffold_atom_mapping_review.svg"
    path.write_text(drawer.GetDrawingText(), encoding="utf-8")
    return path


def enumerate_csv(audit_path, source_metadata_path, out):
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads(source_metadata_path.read_text(encoding="utf-8"))
    if str(meta.get("paper_id")) != "19" or int(meta.get("source_page", -1)) != 8:
        raise ValueError("Source metadata must identify Paper 19, PDF page 8")
    if meta.get("ground_truth_used") is True:
        raise ValueError("This step accepts only a scaffold sourced without reference SMILES")
    with audit_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"Empty normalized table: {audit_path}")
    if any(str(row.get("compound", "")).strip() == "" for row in rows):
        raise ValueError("Compound labels are missing")

    output_rows = []
    for row in rows:
        name = row["compound"].strip()
        a = row["A_clean"].strip().upper()
        values = {v: row[f"{v}_clean"].strip().upper() for v in VARIABLES}
        try:
            smi = construct(a, values)
            ok, error = True, ""
        except Exception as exc:
            smi, ok, error = "", False, str(exc)
        output_rows.append({
            "paper_id": "19", "source_page": "8", "source_table": "9",
            "compound": name, "A": a, **values,
            "generated_smiles": smi, "rdkit_valid": ok,
            "source_pdf": meta.get("source_pdf", ""),
            "source_crop_bbox_pdf_points": json.dumps(meta.get("crop_bbox_pdf_points", [])),
            "scaffold_acquisition": "human_transcription_from_pdf_diagram",
            "ground_truth_input_used": False,
            "source_graph_verified": False,
            "status": "provisional_source_transcription_requires_visual_signoff",
            "error": error,
        })

    if len([r for r in output_rows if r["compound"].upper() == "VMF"]) != 1:
        raise ValueError("Expected one VMF control entry")
    control = next(r for r in output_rows if r["compound"].upper() == "VMF")
    # Source-image baseline control, NOT a GT comparison.
    if (control["A"], *(control[v] for v in VARIABLES)) != ("CH", "F", "H", "H", "F"):
        raise ValueError("VMF text-row control does not match the PDF scaffold image")
    reference_baseline = clean_mol(Chem.Mol(source_template_mol()))
    if control["generated_smiles"] != canonical(reference_baseline):
        raise ValueError("VMF generated SMILES differs from source-transcribed baseline")

    csv_path = out / "paper19_table9_source_enumeration.csv"
    fieldnames = list(output_rows[0])
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)
    svg_path = render_map_template(out)
    manifest = {
        "source_pdf": meta.get("source_pdf", ""),
        "source_pdf_page": 8,
        "source_table": 9,
        "source_crop": meta.get("crop_bbox_pdf_points", []),
        "source_template_mapped_smiles": SOURCE_TEMPLATE,
        "source_acquisition_method": "manually encoded after visual review of the source-PDF crop",
        "ground_truth_used_for_generation": False,
        "source_graph_verified": False,
        "next_required_step": "Compare labeled SVG against page-8 PDF crop, approve all five atom sites",
        "candidate_count": len(output_rows),
        "rdkit_valid_count": sum(r["rdkit_valid"] for r in output_rows),
        "output_csv": str(csv_path),
        "review_svg": str(svg_path),
        "status": "provisional_not_merged_into_stage6",
    }
    manpath = out / "source_template_manifest.json"
    manpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit", type=Path, required=True, help="Normalized Table 9 CSV")
    ap.add_argument("--source", type=Path, required=True, help="Source scaffold_source.json")
    ap.add_argument("--out", type=Path, required=True, help="Separate output folder")
    args = ap.parse_args()
    result = enumerate_csv(args.audit, args.source, args.out)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
