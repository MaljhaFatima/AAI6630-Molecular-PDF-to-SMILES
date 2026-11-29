# MolScout: Paper 19, Table 9 — Stage 6/7 Review-Only Bridge

## Purpose

This extension **does not rerun any model** and does **not change existing Stage 6 or 7 outputs**. It merges the source-PDF-manually-transcribed Table 9 enumeration into a new review-only molecules CSV, preserving all original Stage 6 rows, and optionally compares the four-reader baseline and the provisional assisted scenario at **paper-level** against available references.

## Source inputs

- `/content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/molecules.csv`
- `/content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_enumeration/paper19_table9_source_enumeration.csv`
- Optional: `/content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/four_reader_integration/merged/four_reader_predictions.csv`
- Optional: `/content/drive/MyDrive/AAI6630_Molecular_Benchmark/six_pdf_runs/20261117_183450_965782/results/ground_truth.csv`

## Example command (from Colab or local Python environment with RDKit)

```bash
python bridge_stage6_stage7_paper19.py \
  --molecules /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/molecules.csv \
  --source /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_enumeration/paper19_table9_source_enumeration.csv \
  --predictions /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/four_reader_integration/merged/four_reader_predictions.csv \
  --references /content/drive/MyDrive/AAI6630_Molecular_Benchmark/six_pdf_runs/20261117_183450_965782/results/ground_truth.csv \
  --out /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/stage5_review/source_enumeration/stage6_7_review
```

## Outputs

| File | Content |
|---|---|
| `stage6_paper19_provisional_candidates.csv` | 13 candidate rows using the team's `molecules.csv` fields plus provenance |
| `stage6_molecules_with_provisional_paper19.csv` | All original Stage 6 rows **plus** 13 provisional entries; review only |
| `stage7_paper19_development_scenarios.csv` | Paper 19 baseline four-reader *optimistic union* and provisional assisted comparison |
| `integration_summary.json` | Counts, provenance, and limitations |
| `SOURCE_REVIEW_CHECKLIST.md` | Precise independent diagram-review tasks |

## Scientific guardrails

1. Stage 5 Table 9's **13/13** match was achieved after developing/transcribing the scaffold using the PDF and checking against **development references**. It is *not* independent blind accuracy.
2. RDKit-valid means chemical sanitization succeeded; it does not guarantee that a structure matches the original paper.
3. The scaffold was transcribed by a human from the original PDF. The workflow is **human-assisted**, not fully automated Markush recognition.
4. All 13 candidates keep the state `pending_independent_source_scaffold_review`. No candidate is promoted to verified exports by this script.
5. The optional Stage 7 output is **paper-level reference overlap**, not crop-level accuracy, system precision/recall/F1, or true held-out generalization. Its four-reader *oracle union* considers any canonical candidate returned by any reader and is therefore optimistic.
6. Only use independent held-out evaluations for claims about generalizable extraction performance; documents already used for scaffold/debug development are not held-out.
7. The script requires **13 distinct RDKit-valid source-derived molecules** for this case study and aborts on duplicate labels, bad variables, or any claimed ground-truth input use.

## Tests

`python -m unittest -v test_bridge_stage6_stage7_paper19.py`

The tests are synthetic and check non-destructive merge, counts, status flags, paper-level overlap and rejection of an invalid source provenance flag.
