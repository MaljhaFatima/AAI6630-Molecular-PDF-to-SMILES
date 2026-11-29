# MolScout Stage 5 — Paper 19 Table 9 PDF-sourced scaffold (human-assisted)

This module adds **13 provisional structures** from Paper 19, Table 9, by applying source-table variables A, Ra, Rb, Rc and Rd to a **manually transcribed** source-PDF scaffold. The template was transcribed from PDF page 8, not from `ground_truth.csv`.

## Inputs

- `stage5_review/paper19_table9_normalized_draft.csv` (compound, A_clean, Ra_clean, Rb_clean, Rc_clean, Rd_clean)
- `stage5_review/source_scaffold/scaffold_source.json` (source PDF provenance created from the original PDF page 8)
- The original PDF image crop `stage5_review/source_scaffold/paper19_table9_scaffold.png` for human visual review

## Run

```bash
python paper19_table9_source_enumeration.py \
  --audit /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/paper19_table9_normalized_draft.csv \
  --source /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_scaffold/scaffold_source.json \
  --out /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_enumeration
```

Dependencies: Python 3.10+, RDKit. No API key, GPU, or ground-truth dataset is needed for generation.

## Outputs

- `paper19_table9_source_enumeration.csv`: 13 provisional SMILES, table variables, evidence fields, and validation status
- `source_scaffold_atom_mapping_review.svg`: human-readable source-template drawing with A/Ra/Rb/Rc/Rd labels
- `source_template_manifest.json`: template and source information, uncertainty, and validation counts

**This is human-assisted, not fully automated extraction**. The source graphic itself was obtained from the PDF automatically, but the scaffold SMILES in the module was manually transcribed from the displayed diagram. The user must visually compare `source_scaffold_atom_mapping_review.svg` with the original PDF crop before approving mapped sites. Atom labels are written as notes on their respective positions. There is **no source-graph approval mechanism** in this proof-of-concept; the output retains `source_graph_verified=False` and is not automatically merged into Stage 6.

## Scientific cautions

- RDKit validity checks valence and parsing, not correctness relative to the PDF.
- Similarity to known VMF or matching development references does not constitute an independent test result; Paper 19 was used for development.
- Table 9 is a single manually curated Markush family; general-purpose automated scaffold recognition remains an open task.
- Existing Stage 3 outputs and reference files are not overwritten.

## Group integration

Put the script in the team's pipeline under a Stage 5 module; translate rows to Stage 6 only after independent visual source signoff. Keep all source PDF fields and the human-assisted acquisition label in any final `molecules.csv` export. Evaluate on held-out papers separately.
