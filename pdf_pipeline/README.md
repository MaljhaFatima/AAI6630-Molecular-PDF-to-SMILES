# AAI6630 — Scientific PDF-to-SMILES Extraction and Benchmark Pipeline

**Sponsor deliverable 1:** benchmark BioMiner/BioVista and relevant pretrained OCSR tools on public and internal scientific papers.  
**Sponsor deliverable 2:** Python-based, reproducible custom extraction of molecular structures from scientific PDFs to SMILES, using Claude/VS Code for the agent-assisted workflow.

> **Verification status:** The native-library segregation patch has **12 passing offline tests** using synthetic PDFs and simulated model outputs. The actual pretrained-model pipeline on the course's six original PDFs **has not yet been verified**. Do not present synthetic output as model accuracy. A prior single-process Colab run encountered a PyTorch/Triton segmentation fault; the staged architecture below addresses the avoidable process mixing but cannot guarantee that the underlying PyTorch installation is healthy.


## Important: staged Colab runner for real PDFs (native crash workaround)

**Use `RUN_ALL_PDFS_STAGED_Colab.ipynb`, not the old Section D command.**

The original single-process runner imported PyMuPDF, a PyTorch/Ultralytics detector, and TensorFlow/DECIMER into one process, triggering a native crash during `torchvision`/Triton imports on the user's Colab environment. The new `run_staged_pipeline.py` runs **every PDF and page in three separate subprocesses**, in sequence:

1. `render_pdf_pages.py`: **PyMuPDF only** — render all pages to PNG.
2. `prepare_detections.py`: **PyTorch only** — load MolDetV2 once and detect regions in saved PNG pages.
3. `ocsr_pipeline.py --precomputed-detections`: **DECIMER/TensorFlow + RDKit** — read saved region boxes, crop, recognize, validate, and export CSV/JSON.

Run once from the project root:

```bash
python run_staged_pipeline.py \
  --input /path/to/scientific_pdfs \
  --output /path/to/results \
  --recursive --backend decimer
```

Output is checkpointed. The log files `STAGE0_render.log`, `STAGE1_detector.log`, and `STAGE2_recognition.log` identify the failing stage if something crashes. **If STAGE1 still crashes with `torchvision`/Triton, this points to a broken PyTorch/Triton environment even without TensorFlow and requires fixing the compatible runtime installation; no chemistry accuracy can be claimed until real inference passes.**

The older single-process CLI is retained for backward compatibility and offline tests. The staged runner intentionally limits one recognition backend per process; use DECIMER first. The 233-crop baseline metrics are separate prior work.

## Complete workflow

```text
Folder of scientific PDFs (all PDFs, all pages)
    ↓  PyMuPDF PDF render + source text
MolDetV2-Doc: candidate molecule region boxes
    ↓  RGB crops + annotated source pages
DECIMER pretrained recognition (or MolScribe, or both)
    ↓  Candidate SMILES + timing/errors
RDKit parse + canonical isomeric SMILES + uncertainty flags
    ↓  Optional Claude vision agent for bounded exception triage
Combined CSV/JSON, per-paper records, regions, crops and provenance
    ↓
BioVista OCSR exact-match evaluator + detection IoU evaluator
    ↓
Internal whole-PDF evaluation with group-agreed reference scorer
```

**Intended users:** course researchers extracting chemical structures from complex scientific documents. The core pipeline is designed for automatic batch processing, not manual one-image testing.

## Repository map

| Path | Purpose |
|---|---|
| `ocsr_pipeline.py` | Full PDF processing, crop extraction, OCSR, RDKit validation, Claude triage and resumable CSV/JSON export; accepts precomputed detections |
| `run_staged_pipeline.py` | Recommended single command: three-process pipeline and persistent crash logs |
| `render_pdf_pages.py` | Stage 0: PyMuPDF-only rendering of every PDF page |
| `prepare_detections.py` | Stage 1: PyTorch-only MolDetV2 detection of rendered pages |
| `evaluate_public_ocsr.py` | Ground-truth crop recognition accuracy against a user-provided image/SMILES manifest |
| `evaluate_detection.py` | Detection precision/recall, bounding-box IoU and AP50 against manually annotated boxes |
| `log_wandb.py` | Optional W&B experiment upload |
| `RUN_ALL_PDFS_STAGED_Colab.ipynb` | **Recommended** all-PDF Colab notebook (three-stage process-isolated runner) |
| `RUN_ALL_PDFS_Colab.ipynb` | Legacy notebook (uses single-process runner; avoid on environment with native crashes) |
| `CLAUDE_CODE_VS_CODE.md` | How to work on and refine the implementation with Claude Code in VS Code |
| `docs/TECHNICAL_METHODS.md` | Pretrained model choices, resizing, preprocessing, augmentation and licensing |
| `docs/BENCHMARK_RUNBOOK.md` | BioVista and six-paper benchmark protocol |
| `docs/REQUIREMENTS_TRACEABILITY.md` | Sponsor and Phase 2 grading checklist |
| `docs/GITHUB_PUBLISHING.md` | New repository + group integration Git steps |
| `tests/` and `.github/workflows/` | Automated offline unit/integration tests and CI |
| `examples/` | Synthetic fixture/output (no real private papers or checkpoint weights) |

## Inputs, outputs and integration contract

**Input:** `--input` path to a PDF or a directory. Use `--recursive` for nested directories. No file or page count limit. CLI arguments control resolution, detection threshold, backend, model checkpoints and destination. No account credentials are embedded in code.

**Per-crop output:** input filename and SHA256, page number, `molecule_id`, detector name/confidence, bounding box in page pixels and PDF points, crop filename, nearby embedded PDF text, predicted SMILES, RDKit validity, canonical SMILES, timing, model disagreement and review reasons.

**Per-document output:** page PNGs, annotated PNGs, crop PNGs, detector result JSON, prediction CSV/JSON, metadata and error log.  
**Full-batch output:** `ALL_PDFS_predictions.csv`, `ALL_PDFS_predictions.json`, `ALL_PDFS_summary.json`, `ALL_PDFS_document_summaries.json`, `batch_errors.json`.

**Integrating with teammates:** each output record contains the PDF provenance and molecule region ID. The per-image records can be adapted to the group's `paper_id/page_id/region_id` JSON Lines convention; the package does not claim to implement table-based Markush enumeration.

## Running ALL PDFs in Google Colab

1. Download and upload `AAI6630_Sponsor_Phase2_Repo.zip`, then open `RUN_ALL_PDFS_Colab.ipynb` in Colab. Start a **fresh runtime**, preferably GPU, to avoid conflicting TensorFlow installations from previous notebooks.
2. Mount Google Drive. Put all **original** PDFs in one folder.
3. In the notebook, set the generic configurable `PDF_INPUT` path to that folder and set `OUTPUT` separately.
4. Run the **staged notebook's** all-PDF batch cell. Its single command performs all three stages for every page/crop; it does **not** limit to one molecule or paper.
5. Inspect `batch_errors.json`, `ALL_PDFS_predictions.csv`, annotated pages and `ALL_PDFS_summary.json`.

Manual equivalent (after installing dependencies):

```bash
python -m pip install -r requirements-core.txt
python -m pip install -r requirements-decimer.txt
python run_staged_pipeline.py --input /path/to/scientific_pdfs --output /path/to/ocsr_results --recursive --backend decimer
```

To use optional two-reader mode, install MolScribe in a compatible environment and run `--backend both` (TensorFlow/PyTorch version conflicts are possible). **Do not treat valid predictions or model agreement as ground-truth correctness.**

To use an optional Claude decision stage, install `requirements-agent.txt`, securely set `ANTHROPIC_API_KEY` as an environment variable and supply `--claude-model MODEL_ID`. Claude images are sent to the provider; use only when permitted. Claude Code in VS Code is a separate development workflow and does not necessarily supply an API key for this Python runtime.

## Saved example input and output — **synthetic only**

`examples/synthetic_example.pdf` contains an RDKit-rendered ethanol drawing (no sponsor data). `examples/generate_synthetic_evidence.py` processes the PDF using **mocked molecule detection and mocked `CCO` recognition**, while the PDF rendering, region cropping, RDKit validation, output serialization, annotations and provenance are real software. The saved example is intentionally **not** evidence of pretrained-model accuracy. Run it with:

```bash
python examples/generate_synthetic_evidence.py
```

![Synthetic PDF annotated crop, with mock detector box](examples/demo_output/synthetic_example_938a5a33/annotated_pages/page_0001.png)

Sample output: 1 synthetic PDF, 1 candidate region, synthetic recognized SMILES `CCO`, RDKit parse-valid. Full example CSV is in `examples/demo_output/ALL_PDFS_predictions.csv`.

**Real model demonstration requirement:** run the Colab notebook on the six original PDFs and capture a separate real batch output for Phase 2 evaluation. Do not claim that the synthetic example constitutes that requirement.

## Sponsor benchmark instructions

Read `docs/BENCHMARK_RUNBOOK.md`. BioVista is a **benchmark dataset**; BioMiner is a published extraction system. `evaluate_public_ocsr.py` takes `image_path,smiles,sample_id` from the **actual** BioVista OCSR data and writes validity, strict stereo-aware accuracy and relaxed stereo-stripped accuracy. For whole-PDF precision/recall/F1 use the group's shared reference scorer; those metrics cannot be inferred from SMILES validity.

Previous course measurements (separate Colab notebook, not results of this repository) included 233 internal PDF-derived crops and a MolScribe-vs-DECIMER validity comparison. Don't present these as validated full-PDF extraction performance.

## Test and submission evidence

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

Twelve offline tests validate utility functions, PDF pages, synthetic multiple documents, error flags, correct outputs, and resume. The tests **mock pretrained inference**, to avoid secret credentials and multi-hundred-MB checkpoints in CI. See `docs/TESTING_STATUS.md` for the testing boundary and `docs/GITHUB_PUBLISHING.md` for creating a repository or contributing to the group repo.

## Model selection / limits

- **MolDetV2-Doc** uses pretrained YOLO11 region detection, non-commercial model weights: https://huggingface.co/UniParser/MolDetv2.
- **DECIMER 2.8.1** uses pretrained printed molecular image-to-SMILES recognition. `predict_SMILES` is loaded once; weights download on first prediction: https://pypi.org/project/decimer/2.8.1/.
- **MolScribe** is an optional second recognizer for cross-model agreement.
- **RDKit** chemically parses and canonicalizes predictions, but cannot prove the structure matches the paper.
- **No models were fine-tuned, and no training-time augmentations were used.** Optional grayscale/contrast is an inference-time repair, not augmentation for training.
- This is **not** a complete Markush/table enumeration engine. Fully table-defined compounds require another integrated module or explicit unresolved-case handling, which should be described as a limitation until demonstrated.
