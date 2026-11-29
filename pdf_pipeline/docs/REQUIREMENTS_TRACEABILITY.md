# Sponsor and Phase 2 grading traceability

| Source requirement | Implementation location | Evidence and status |
|---|---|---|
| Benchmark existing tools with BioVista and internal scientific papers | `evaluate_public_ocsr.py`, `evaluate_detection.py`, `log_wandb.py`; see `docs/BENCHMARK_RUNBOOK.md` | Public scorer tested with synthetic manifest; **actual BioVista scores from this package not yet measured**. Prior student's 100-crop BioVista analysis is separate. |
| Process scientific PDFs to SMILES | `ocsr_pipeline.py` `main`, `run_one_pdf`, `aggregate` | Offline mocked multi-PDF, multi-page test passes; real weights not executed in this environment. |
| Computer vision molecule detection | `load_detector`, `detector_boxes`, `normalized_bbox` | MolDetV2-Doc via Ultralytics; non-commercial model weights; real inference needs user runtime. |
| Molecular structure recognition | `ModelAdapter` | DECIMER and optional MolScribe pretrained model calls; first model download requires internet. |
| Handle messy mixed real-paper content | detection confidence, RDKit parse, fragment, wildcard and rare-atom flags, optional Claude triage | Flags not guarantee correct separation from tables/figures; full Markush/R-group enumeration is **not** implemented. |
| Agentic AI (Claude + VS Code) | `claude_decision`, `CLAUDE_CODE_VS_CODE.md` | Optional bounded agent; does not invent chemical ground truth. API usage not yet real-tested. |
| Reproducible results and metadata | `run_one_pdf`, `aggregate`, `evaluate_*` | Per-image bounding boxes, PDF provenance, checksum, versioned config, CSV+JSON, resume. |
| Clean module code and README | Python functions/classes, `README.md`, `docs/TECHNICAL_METHODS.md` | Fully authored; uses configurable CLI arguments, no credentials embedded. |
| Basic testing evidence | `tests/test_pipeline.py`, `examples/`, GitHub Actions CI | 9 mocked/logic tests passed on 2026-11-18 locally; synthetic example includes no model weights. |
| Group repo submission | `docs/GITHUB_PUBLISHING.md` | **Not uploaded to GitHub by this local package.** Commit to agreed shared repo or make an approved standalone repo. |

## Explicit boundaries

- BioVista is a benchmark; BioMiner is an extraction system. An internal six-PDF MolScribe/DECIMER validity comparison is not the official BioVista score.
- RDKit-valid SMILES is not an exact chemical-structure match.
- The code can process all PDFs and all pages; it cannot recover table-only compounds without an additional tested enumeration module.
- No training or augmentation applied during pretrained-model inference. Optional grayscale contrast retry is an *inference-time repair*, not data augmentation used for training.
