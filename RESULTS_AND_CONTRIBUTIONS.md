# AAI6630 — Results and Individual Contributions

**Project:** Molecular Structure Extraction from Scientific PDFs (PDF-to-SMILES)  
**Repository:** [AAI6630-Molecular-PDF-to-SMILES](https://github.com/MaljhaFatima/AAI6630-Molecular-PDF-to-SMILES)  
**Course:** AAI6630 Applied Computer Vision

## 1. Individual contributions

This repository documents my work on a modular molecular extraction workflow, including:

- **PDF processing and provenance:** PDF rendering, molecular-region detection workflow (MolDetV2), DECIMER recognition, and crop-manifest generation from saved detector outputs.
- **Stage 3 — Read and Agree:** comparison of MolGlyph, MolScribe, MolNexTR, and DECIMER; RDKit SMILES parsing/canonicalization; reader-agreement and review/abstention logic.
- **Stage 4 — Context:** preliminary PDF text and chemical table extraction, retaining document and page provenance.
- **Stage 5 — Enumerate:** rule-based scaffold substitutions, including a human-assisted Paper 19 Table 9 case study.
- **Stages 6–7 — Reconcile and evaluate:** provisional molecule export, non-destructive integration, paper-level reference comparisons, and evaluation scripts.
- **Software quality and collaboration:** automated tests, documentation, and pull requests to team repositories.

Some detector and source-processing methods overlap with teammate pipelines. The contribution claimed here is the implemented and tested code and experiments in this repository, not authorship of the underlying pretrained models.

## 2. Experimental results

### Molecular recognition on 100 BioVista image crops

| Model | Exact-match result |
|---|---:|
| MolGlyph | 67% |
| MolNexTR | 53% |
| MolScribe | 48% |

*These are crop-level exact matches on a fixed 100-image subset; they must not be compared directly with whole-PDF precision, recall, or F1.*

### Six internal scientific PDFs

| Measure | Recorded value |
|---|---:|
| Documents processed | 6 |
| Detected candidate regions | 235 |
| Four-reader predictions | 940 |
| Reference rows in this evaluation CSV | 222 |
| Reference rows matched by at least one reader, paper-level | 63 / 222 (28.38%) |

The four-reader **oracle union** is an upper-bound diagnostic: it counts a reference if any reader produced its SMILES. It is **not** the precision, recall, or F1 of a deployable automatic decision rule. References do not provide a complete verified crop-level mapping, so paper-level overlaps must not be described as crop-recognition accuracy.

### Paper 19, Table 9 — human-assisted scaffold enumeration

| Measure | Recorded result |
|---|---:|
| Table-variable records | 13 |
| Unique RDKit-valid generated structures | 13 / 13 |
| Exact development-reference matches | 13 / 13 |
| Prior four-reader paper-level overlap | 20 / 105 (19.05%) |
| Provisional overlap with 13 assisted additions | 33 / 105 (31.43%) |

The parent scaffold was **manually transcribed from the source PDF drawing**, then enumerated with RDKit using extracted table values. Ground-truth SMILES were excluded from the source-derived generation step but were used in development/verification. The 13 additions remain **provisional** pending independent source-graph review. This experiment demonstrates a feasible human-assisted recovery pathway; it does **not** demonstrate fully automatic end-to-end extraction or justify claiming higher performance than BioMiner.

## 3. Precision, recall, F1, and evaluation scope

The evaluation was completed using saved predictions from four molecular recognition models across six scientific PDFs. Precision, recall, and F1 were calculated using strict canonical SMILES matching against 220 distinct evaluable reference structures.

The following table presents the paper-level evaluation results for each model and the three-reader unanimous agreement policy. These exploratory results exclude human-assisted scaffold enumeration.

| System / policy | TP | FP | FN | Precision | Recall | F1 | Evaluation unit |
|---|---:|---:|---:|---:|---:|---:|---|
| MolGlyph | 61 | 100 | 159 | 37.89% | 27.73% | 32.02% | Paper-level exact SMILES |
| MolScribe | 37 | 133 | 183 | 21.76% | 16.82% | 18.97% | Paper-level exact SMILES |
| MolNexTR | 42 | 119 | 178 | 26.09% | 19.09% | 22.05% | Paper-level exact SMILES |
| DECIMER | 27 | 143 | 193 | 15.88% | 12.27% | 13.85% | Paper-level exact SMILES |
| Three-reader agreement policy | 32 | 13 | 188 | 71.11% | 14.55% | 24.15% | Paper-level exact SMILES |

**Evaluation protocol:** Strict canonical SMILES matching across six scientific PDFs, using 220 distinct evaluable reference structures.

**Important:** These results are exploratory paper-level reference-set scores, not crop-level accuracy or blind-test results. Human-assisted Paper 19 enumeration is excluded from this table.
**Definitions:** precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN), with explicit rules for duplicate molecules and incomplete references. The paper-level reference coverage figures above are not substitutes for these metrics. Compare with BioMiner only after matching the reference set, unit of scoring, preprocessing, normalization, and automatic-versus-assisted conditions.

**Detailed results location:** The experimental CSVs were saved in Google Drive under `AAI6630_Custom_Pipeline_Results/stages4_7/`. If `evaluation_v2/micro_scores.csv` and `evaluation_v2/paper_level_scores.csv` have been generated, verify them and add aggregate, non-sensitive score tables here. Do not upload private source PDFs, restricted datasets, credentials, or raw outputs without permission.

## 4. Reproducibility and source code

| Component | Repository folder |
|---|---|
| Initial PDF/DECIMER workflow | [`pdf_pipeline/`](pdf_pipeline/) |
| Four-reader workflow | [`four_readers/`](four_readers/) |
| Stage 3 validation | [`modules/recognition_validation/`](modules/recognition_validation/) |
| Stage 4–7 processing | [`stages4_7/`](stages4_7/) |
| Paper 19 case study | [`paper19_assisted/`](paper19_assisted/) |
| Evaluation | [`evaluation/`](evaluation/) |
| Notebooks | [`notebooks/`](notebooks/) |

Offline tests can be run from the repository root with a suitable Python environment and dependencies installed:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e ./modules/recognition_validation
python -m pytest -q pdf_pipeline/tests four_readers/tests stages4_7/tests evaluation/test_evaluate_molscout_paper_level.py paper19_assisted/test_paper19_table9_source_enumeration.py paper19_assisted/test_bridge_stage6_stage7_paper19.py modules/recognition_validation/tests
```

**Observed verification (November 28, 2026):** 45 local offline tests passed (1 non-failing PyMuPDF deprecation warning), and two GitHub Actions `offline-tests` runs showed success. These tests check software logic and fixtures; they do not substitute for a new-document GPU execution of the pretrained models.

## 5. Team collaboration and pull requests

- **MolScout, Stage 3 recognition and validation:** [as-obaid/MolScout PR #1](https://github.com/as-obaid/MolScout/pull/1), under `contributions/maljha_stage3/`.
- **MolCensus, crop-manifest compatibility bridge:** [meshivanshsinghh/MolCensus PR #1](https://github.com/meshivanshsinghh/MolCensus/pull/1), under `contributions/maljha_crop_bridge/`.

Both PRs were submitted for review. A submitted PR is not evidence of a merged or fully integrated pipeline.

## 6. Remaining limitations

1. Fully automatic acquisition of generic Markush scaffolds and attachment-site mappings is not yet demonstrated.
2. The Paper 19 workflow uses human transcription and should be reported separately from automatic extraction.
3. Runtime agentic decision-making with Claude has not been independently verified end to end.
4. A common team-level whole-PDF precision/recall/F1 benchmark using matched references and output policies is still needed.
5. A full pretrained-model run on new PDFs and actual cross-repository interface tests remain important integration work.

**Interpretation:** This repository shows implemented, documented, and offline-tested components plus experimental findings. It is not claimed to be a fully validated autonomous molecular extraction system.
