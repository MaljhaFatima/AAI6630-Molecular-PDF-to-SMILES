# Sponsor deliverable 1 — Benchmark runbook

## A. Public BioVista OCSR benchmark (structure images)
1. Download authorized BioVista OCSR images/labels from the **official BioMiner** release: https://github.com/jiaxianyan/BioMiner. Keep license conditions and dataset version in the record.
2. Prepare a CSV `image_path,smiles,sample_id` with **real paths to public image crops** and ground-truth reference SMILES; see `examples/public_ocsr_manifest_TEMPLATE.csv` for its header shape only.
3. Run `python evaluate_public_ocsr.py --manifest /path/to/biovista_manifest.csv --output /path/to/biovista_scores --backend decimer` in a runtime with the selected model installed.
4. Report sample count, strict canonical stereo-aware exact match, stereo-stripped exact match, validity, and errors. Compare with official BioMiner evaluator only where preprocessing and splits match; cite differences.

## B. Internal six-PDF full pipeline
1. Put the six original PDFs in a local/Drive folder to which you have legal access. Do **not** commit private course PDFs or confidential ground truth to public GitHub.
2. Run one batch command, e.g. `python ocsr_pipeline.py --input /path/to/internal_pdfs --output /path/to/internal_run --backend decimer --recursive`.
3. Inspect `ALL_PDFS_predictions.csv` and `batch_errors.json` to identify silent failures. This file contains candidate detections, not necessarily verified molecules.
4. To measure full-PDF **precision, recall and F1**, use the *group's agreed whole-PDF scorer* on the canonical SMILES compared with paper-specific ground-truth reference molecules. If scorer matching rules or references are unavailable, report counts and validity only; do not call them accuracy or F1.
5. Reserve papers 2, 4 and 6 as held-out test cases according to the group plan. Do not use held-out scores to tune the pipeline. Papers 1, 16 and 19 are development cases.

## C. Detection benchmark
Use `python evaluate_detection.py --help` with your authorized PDF-page bounding-box annotations. For an IoU-based detection metric, both predictions and reference boxes must use the same coordinate frame. Reporting an IoU without ground-truth boxes is unsupported.

## Output integrity
For each benchmark log dataset version, checkpoint and library versions, batch command, reference count, failures, GPU type, and number of successful PDFs. Validity ≠ matching to ground-truth chemistry. Avoid mixing 233 detected crops with ~220 unique reference molecules in the whole-paper benchmark.
