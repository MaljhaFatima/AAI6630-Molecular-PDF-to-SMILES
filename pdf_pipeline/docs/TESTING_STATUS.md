# What has been verified

- Local `python -m pytest -q`: nine passing tests using **synthetic PDF pages and simulated detector/recognizer responses**. These verify input handling, multi-document/multi-page orchestration, records, canonicalization, resume, basic agent response parsing, and benchmark scorers.
- CI workflow runs these offline tests without downloading model checkpoints or depending on private PDFs.
- Actual MolDetV2+DECIMER inference on the user's original six PDFs **has not been run from this generated repository**. The tests must not be represented as sponsor-level accuracy evidence.
- Prior independent Colab inference: 233 MolDetV2 crop records, 216/233 MolScribe RDKit-valid predictions and 201/233 DECIMER RDKit-valid predictions; those are separate earlier experiments, not an end-to-end test of this repo. No actual raw results are included because the user's Google Drive files are not available here.
- Before the Canvas submission, run `RUN_ALL_PDFS_Colab.ipynb` on the original authorized PDFs, inspect `batch_errors.json`, keep a sample sanitized output, and record the actual run details.
