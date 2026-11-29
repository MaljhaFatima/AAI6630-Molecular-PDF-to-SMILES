# MolScout — Deliverable 2 evaluation supplement

This supplement **adds** a reproducible evaluation section to the six-PDF Colab notebook; it does **not** repeat inference, overwrite `molecules.csv`, or claim a human-assisted case is an automated result.

## Run

1. Open `ADD_EVALUATION_TO_AAI6630_Colab.ipynb` in Colab.
2. Run all cells. The notebook embeds the `.py` evaluator, checks the user's established Drive paths, and saves results under `.../AAI6630_Custom_Pipeline_Results/stages4_7/evaluation_v2`.
3. Inspect `micro_scores.csv`, `paper_level_scores.csv`, `reference_quality.csv`, `assisted_development_scenarios.csv`, `evaluation_manifest.json` and the two review queues.
4. Run tests from the separate standalone ZIP folder: `python -m unittest -v test_evaluate_molscout_paper_level.py`.

Command line alternative:

```
python evaluate_molscout_paper_level.py \
  --predictions four_reader_predictions.csv \
  --references ground_truth.csv \
  --source paper19_table9_source_enumeration.csv \
  --out evaluation_v2/
```

## The correct interpretation of these numbers

- **Strict** = RDKit canonical isomeric SMILES exact equality (canonical SMILES string equality after parsing).
- **Connectivity** = stereochemistry removed from *both* predicted and reference molecules.
- **Each reader** = distinct valid molecule structures per paper from that one model.
- **Three-reader unanimous** = only a molecule for which **MolScribe, MolNexTR and MolGlyph all agree in the same detected crop**. This is one conservative *automated selection policy*, but acceptance is pending provenance checks.
- **Four-reader oracle union** = an **optimistic diagnostic**, the distinct union of **all** four reader predictions; do not compare its F1 with an operational single-model system as if they were equivalent.
- **TP** = distinct predicted canonical structures that appear in the same paper's reference set.
- **FP (proxy)** = distinct emitted structures absent from the paper's reference set. If ground truth is incomplete, some apparent FPs can be real molecules.
- **FN (proxy)** = distinct reference structures absent from emitted predictions. Without page/crop links, errors cannot be attributed to detection/recognition.
- **P/R/F1** = paper-level exact structure reference-set matching metrics; **not crop-level accuracy, and not automatically equivalent to BioMiner's published F1**.
- **Assisted scenario** = 13 development-paper structures produced from a human-transcribed PDF scaffold, not automated extraction. This gets its **own file** with overlap counts; no assisted F1 is mixed into the automatic scorecard.
- **Dataset size** = the input data contains 222 reference rows; the other team report mentions 220 (or 219) after differing scoring decisions. We print reference duplicates and parseability. Before ranking models against BioMiner, harmonize reference set and scorer.
- **Split warning** = papers 2,4,6 were originally designated test but have now been examined. Label them `designated_test_previously_inspected` and disclose that they are not a fresh blind evaluation.

## Why this matters

Prior notebook cells 14–15 computed coverage and candidate matches, but not emitted-output precision/F1 for a fixed policy. The Stage 7 extension intentionally omitted claims of detection/crop-level recall because `ground_truth.csv` contains paper_id but not a verified crop-to-reference mapping. This supplement computes **valid, clearly scoped paper-level proxy P/R/F1** and exposes its limitations.

## Final sponsor checklist

1. Merge stage 1–2 detection with stage 3 reader agreement and stage 4–6 context, enumeration and reconciliation, using team JSONL contracts.
2. Demonstrate `PDF -> pages.jsonl -> regions.jsonl -> reads.jsonl + context.jsonl -> molecules.csv` with ONE invocation, dependencies and model versions pinned, GitHub CI, and example input/output.
3. Add verified crop annotations (including hard negatives) so crop-level recognition and detector performance can be measured separately.
4. Create an agent decision adapter that records available evidence, suggested next action, confidence/abstention, tool calls and human-review requirements. Agent use must be visible in actual execution traces. Do not treat running Claude Code during development as an agent runtime.
5. Expand stage 5 beyond the manual Paper 19 example: automatically locate scaffold boxes, obtain usable graph representations, link to the correct table and attachment sites, enumerate ring atom/linker variants, reject ambiguous cases, and retain each provenance field.
6. Establish a **same-scoring-protocol** baseline against BioMiner with identical papers, reference records, deduplication, stereochemistry, invalid-output handling and metric definitions.
7. Freeze the pipeline and evaluate a truly unseen paper set. The original designated test papers were previously inspected and should not be described as pristine held-out.
8. Maintain separated scorecards: **automatic-only** vs **human-assisted**, with intervention count/time and coverage.
9. Report precision, recall, F1, inference time per paper, error causes, failures and limitations; store machine-readable artifacts.
10. Open a reviewed pull request into MolScout for the user's Stage 3 reader modules and the optional Stage 5 evaluation extension; coordinate stages 4–6 with the teammate who owns them.
