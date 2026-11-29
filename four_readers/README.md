# PDF-to-SMILES: four-model recognition + BioVista evaluation

This is a **single, executable, GitHub-ready project** for the AAI6630 sponsor goal. It includes the **full-PDF extraction** source under `pdf_pipeline/` and a reproducible **four-reader comparison** under `run.py`. It reuses the six-paper MolDetV2/DECIMER batch already completed, and can process other PDFs via `pdf_pipeline/run_staged_pipeline.py`.

## What has been proven so far

- Earlier *real* six-PDF run: 235 detected molecular candidates; 205 RDKit-valid DECIMER predictions (not accuracy).
- The four-reader module's local automated tests validate formats, resumability, and merges with *synthetic* predictions. They cannot substitute for GPU checkpoint tests.
- Actual MolScribe/MolNexTR/MolGlyph predictions must execute in Colab before claiming a four-reader benchmark.

## Quickest path in Google Colab — **reuse the existing real data**

1. Open `RUN_ALL_FOUR_COLAB.ipynb` and enable a GPU runtime if available.
2. Mount Google Drive; upload this ZIP once via Colab **Files sidebar**. Unzip to `/content` (the notebook does not call hidden `files.upload()`).
3. Run the setup-and-execute cell. All 235 crops are processed in batch, one reader per separate Python 3.10 environment, with per-crop CSV checkpoints and live logs. No PDF re-rendering, re-detection or DECIMER re-inference.

Equivalent CLI:

```bash
python -u run.py \
  --setup \
  --base /content/drive/MyDrive/AAI6630_Custom_Pipeline_Results/ALL_PDFS_predictions.csv \
  --runtime /content/AAI6630_four_reader_runtime \
  --expected 235 --device auto
```

`run.py` sets `MPLBACKEND=Agg` for subprocesses, avoiding the prior MolNexTR Matplotlib/Colab conflict. It no longer tries to resolve MolGlyph's conflicting old OpenNMT and new Torch package metadata in one pip operation; instead it follows the BioMiner model stack and installs `OpenNMT-py==2.2.0` using `--no-deps`. That may still require environment-specific fixes to import the upstream code; errors appear in `molglyph.log`, not as false successful predictions.

**Checkpoints:** Each reader writes `model_235.csv`; existing successful predictions are retained. To retry failed images, add `--retry-errors` (without redoing completed records). Inference outputs are keyed by `paper_id`, `page`, `region_id` for team integration. The final merge refuses missing/duplicate keys; agreement and SMILES validity **are not accuracy**.

## Fresh PDFs

The existing `pdf_pipeline/` contains a three-process PDF renderer (PyMuPDF), MolDetV2 molecule detection (PyTorch) and DECIMER recognition (TensorFlow) to isolate native runtimes. Run on a new PDF folder:

```bash
python -u pdf_pipeline/run_staged_pipeline.py --input /path/to/pdfs --output /path/to/new_results --recursive --backend decimer
```

Configure its separately documented core and DECIMER requirements; real model weights/downloads need access. Then pass the resulting `ALL_PDFS_predictions.csv` to `run.py` (you can omit `--expected 235` for new datasets).

## Benchmark evaluation

- `pdf_pipeline/evaluate_public_ocsr.py`: score model predictions against a public labeled manifest (no accuracy claims without references).
- `pdf_pipeline/evaluate_detection.py`: localization evaluation using IoU where annotated boxes are provided.
- `benchmark.py`: general keyed reference-SMILES exact-match and validity scorer for this repository's four-reader output.
- Do not publish private course PDFs, answer keys, model weights, or API credentials. See official upstream licenses.

## Model integrations

- MolScribe: `MolScribe.predict_image_file` with the released Swin checkpoint.
- MolNexTR: `MolNexTR.get_predictions`, square-pad, non-GUI `Agg` backend.
- MolGlyph: BioMiner `MolGlyph.predict_image_files`, released `molglyph_large.pt`, with `Translator.refactor` for annotations. Some model weights require Hugging Face authorization.
- DECIMER: reuse the real six-paper predictions by default; `pdf_pipeline/` includes standalone DECIMER PDF recognition.

## Outputs

```
four_reader_integration/
  crops_manifest.csv
  molscribe_235.csv
  molnextr_235.csv
  molglyph_235.csv
  molscribe.log / molnextr.log / molglyph.log
  merged/four_reader_predictions.csv
  merged/four_reader_reads.jsonl
  merged/four_reader_summary.json
```

`four_reader_predictions.csv` includes the four canonical SMILES, per-reader validity and flags, agreement count, and full source references. It makes no unsupported claim about Markush enumeration, compound label linking, or chemical accuracy.

## Tests

```bash
python -m pip install -r requirements-tools.txt
python -m pytest -q tests
```

## Official dependencies

- MolScribe: https://github.com/thomas0809/MolScribe
- MolNexTR: https://github.com/CYF2000127/MolNexTR
- BioMiner/MolGlyph: https://github.com/jiaxianyan/BioMiner
- MolGlyph model access: https://huggingface.co/jiaxianustc/MolGlyph
