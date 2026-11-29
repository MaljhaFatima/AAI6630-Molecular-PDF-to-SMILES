# Technical methods and model rationale

## Pipeline design
1. PyMuPDF reads all PDFs and renders page bitmaps (configurable DPI, default 180). PDF native text blocks are stored alongside page images; scanned pages may require an additional OCR stage not implemented here.
2. MolDetV2-Doc loads `moldet_v2_yolo11n_960_doc.pt` from `UniParser/MolDetv2` and detects candidate molecular regions. YOLO output XYXY pixel boxes are cropped with configurable padding and converted into PDF-point coordinates for provenance. This pretrained detector is **non-commercial-use only**; verify licence before industrial use.
3. DECIMER 2.8.1 (default, pretrained transformer image-to-SMILES) or MolScribe 1.1.1 (alternative pretrained image-to-graph reader) recognizes the crops. Two-reader mode is available subject to dependency compatibility. User does not train or fine-tune models.
4. RDKit parses the predicted SMILES, creates canonical isomeric SMILES, records wildcard and disconnected-fragment flags, and flags unusual atoms or unusually long sequences. Canonical agreement (when using two readers) indicates *model agreement*, not necessarily correctness.
5. Optional Claude vision triage requests `accept`, `flag_review`, `retry_preprocessing`, or `not_molecule`. On retry, the crop is converted to grayscale, auto-contrasted and read once more; the prior prediction is retained. The agent never changes the accepted chemical structure directly.
6. The pipeline writes page images, crops, annotated pages, CSV/JSON records, and SHA-256 provenance; processing resumes if the run configuration and source PDFs are unchanged.

## Preprocessing
- Rasterization from PDF to RGB page PNG at DPI chosen by CLI.
- YOLO internal resizing to 960 pixels for detection.
- Candidate crop rectangle padding and RGB PNG conversion.
- DECIMER/MolScribe do their own pretrained-model input transforms; no additional normalization is specified by this wrapper.
- Optional grayscale/contrast enhancement is *only* performed as one bounded exception retry when Claude requests it.

## Data augmentation / training
**No training, transfer-learning fine-tuning, or training-time augmentation is implemented for Phase 2.** All detection and recognition weights are pretrained; therefore no random rotation, flipping, brightness jitter, or retraining of models is claimed. Those operations can change stereochemical wedges, textual labels and bond assignments, so avoid unvalidated augmentations.

## Computational and licensing caveats
- TensorFlow (DECIMER) and PyTorch (MolScribe) may require separate Colab runtimes or environments. Start with `--backend decimer`; use `--backend both` only after verifying compatible packages.
- The first DECIMER inference downloads model weights; downloading does not occur in the offline tests.
- MolDetV2 weights are non-commercial (see https://huggingface.co/UniParser/MolDetv2). Do not market this starter as cleared for pharmaceutical commercial deployment.
- Claude API requires explicit `ANTHROPIC_API_KEY` and may send image crops and nearby text to external processing. Only enable where source-data permissions allow it. Claude Code inside VS Code can be used as a coding assistant even if no API is configured in the pipeline.

## Limitations requiring further work
Whole-document success must be evaluated against ground truth. Crop detectors can miss structures, include irrelevant figures or table fragments, and lack the ability to enumerate R-group tables/Markush variants. This implementation flags suspicious crops but does not implement exhaustive scaffold–substituent enumeration, chemical coreference, or complete table association.
