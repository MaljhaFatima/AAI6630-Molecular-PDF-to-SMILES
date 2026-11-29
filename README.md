# AAI6630 — Molecular Data Extraction from Scientific PDFs

[View my experimental results, benchmarks, and individual contributions](RESULTS_AND_CONTRIBUTIONS.md)

**Independent project repository and Stage 3 contribution to MolScout.** Implements PDF rendering → molecular drawing detection → DECIMER → crop manifest → MolGlyph/MolScribe/MolNexTR → text/table context → audited enumeration → reconciliation → paper-level evaluation.

This is a collection of reproducible Python components and the code used during the AAI6630 development experiments. **It is not yet a completely autonomous, validated general PDF-to-SMILES pipeline.** The trained reader models and MolDetV2 checkpoints are external dependencies. Stage 5 supports verified single-attachment rules and an explicitly **human-assisted** Paper 19 Table 9 case study.

## What's inside

| Directory | Code and evidence |
|---|---|
| `pdf_pipeline/` | Original PyMuPDF, MolDetV2 and DECIMER staged source, CLI and offline tests |
| `four_readers/` | Actual `manifest.py` and four-reader worker/bootstrap/merge modules |
| `modules/recognition_validation/` | Reviewable, detector-independent Stage 3 module with tests and synthetic fixture |
| `stages4_7/` | Context-table extraction, verified-only enumeration, review and paper-level evaluation |
| `paper19_assisted/` | Manually source-transcribed Table 9 scaffold and 13-compound generator/bridge |
| `evaluation/` | Paper-level TP, FP, FN, precision, recall and F1 proxy; separate assisted scenario |
| `notebooks/` | Colab notebooks with execution outputs cleared for safe version control |
| `docs/` | Project-status limitations and team-PR handoff instructions |
| `results/` | Aggregate results only; no sponsor PDFs or private ground truth |

## Reuse previously completed processing

```bash
python run_integrated.py --step manifest \
  --base /path/to/ALL_PDFS_predictions.csv \
  --out-root /path/to/new_outputs --expected-crops 235
```

## Fresh PDF run (GPU/dependency setup required)

```bash
python pdf_pipeline/run_staged_pipeline.py \
  --input /path/to/new_pdfs --output /path/to/new_outputs \
  --backend decimer
```

Then use `four_readers/run.py` to create and process the manifest; use `run_integrated.py` for stages and evaluation. See `notebooks/END_TO_END_Colab.ipynb`. A new PDF cannot pass through the manuscript-only Stage 5 automatically without first verifying Markush structure graph templates.

## Offline checks

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q pdf_pipeline/tests four_readers/tests stages4_7/tests evaluation/test_evaluate_molscout_paper_level.py paper19_assisted/test_paper19_table9_source_enumeration.py paper19_assisted/test_bridge_stage6_stage7_paper19.py
python -m pip install -e ./modules/recognition_validation
python -m pytest -q modules/recognition_validation/tests
```

Real trained model inference has additional, incompatible dependencies; use separate environments per reader as documented under `four_readers/`.

## Results, limitations and reproducibility

See [results/SUMMARY_ONLY.md](results/SUMMARY_ONLY.md) and [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md). The internal `ground_truth.csv` is used **for scoring only**; never to create independent model predictions. A prior 13-compound reference-assisted development experiment is retained strictly for validation; it is not used for independent accuracy claims.

## Collaborating with the team

The team project is [MolScout](https://github.com/as-obaid/MolScout). A separate [MolCensus](https://github.com/meshivanshsinghh/MolCensus) project covers detection/recognition studies. Do not copy this entire repository into either teammate's repo. See [docs/CROSS_REPO_INTEGRATION.md](docs/CROSS_REPO_INTEGRATION.md) and the companion PR-ready ZIPs.

See [Windows GitHub publishing and PR instructions](docs/GITHUB_SETUP_WINDOWS.md).


## Individual Contributions and Results

This repository documents my work on molecular structure
extraction from scientific PDFs for AAI6630.

### Implemented Work

- PDF rendering and molecular detection using MolDetV2
- DECIMER, MolGlyph, MolScribe and MolNexTR recognition
- Crop-manifest generation and model-output integration
- RDKit SMILES validation and reader agreement analysis
- Molecular table extraction and scaffold enumeration
- Paper-level evaluation and error analysis

### Experimental Results

| Experiment | Result |
|---|---|
| MolGlyph (100 BioVista crops) | 67% exact match |
| MolNexTR (same crops) | 53% exact match |
| MolScribe (same crops) | 48% exact match |
| Six-PDF processing | 235 candidate regions |
| Four-reader reference union | 63/222 paper-level matches |
| Paper 19 assisted enumeration | 13/13 development matches |
| Paper 19 reference overlap | 19.05% to 31.43% |

The four-reader union is an optimistic evaluation,
not a deployable system's F1 score.

Paper 19 enumeration used a manually transcribed
molecular scaffold. Its results are development
validation, not fully automatic extraction accuracy.

### GitHub Team Contributions

MolScout — Stage 3 recognition and validation:
https://github.com/as-obaid/MolScout/pull/1

MolCensus — Crop-manifest compatibility bridge:
https://github.com/meshivanshsinghh/MolCensus/pull/1

Both pull requests were submitted for team review
and integration testing.

