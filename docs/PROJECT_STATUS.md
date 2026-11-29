# Scope and completion status

## Deliverable 1 (benchmark)
A 100-crop BioVista matched sample and internal six-PDF four-reader comparisons were run. The code for evaluating all 8,861 public crops is present in previous project work but its full successful run is **not verified here**. Whole-PDF results from teammates require the team's common scorer.

## Deliverable 2 (custom extraction)
Working code modules: PDF rendering, MolDetV2 detection, DECIMER recognition, strict crop manifest creation, MolGlyph/MolScribe/MolNexTR model runners, paper text/table extraction, verified-only basic enumeration, consensus/review, and paper-level evaluation. Actual six-PDF extraction was run in Colab. Tests are offline fixtures and do not verify all pretrained inference environments.

**Not yet complete:** automatically parsing arbitrary Markush scaffolds and linkers; integrated MolScout repository integration; a verified runtime Claude agent workflow; untouched held-out test demonstration; full BioMiner scorer-equivalent whole-PDF comparison. Paper 19 Table 9 uses a manually transcribed scaffold and remains provisional.

## Public repository safety
Do not commit raw internal PDFs, crop images from restricted papers, `ground_truth.csv`, predicted internal SMILES, API keys, Hugging Face tokens, virtual environments or model weights. The notebook outputs are cleared and contain source code only.

Credit external model developers and confirm model checkpoints and their licensing before redistribution. This repo contains original experiment orchestration and module code from project work; external model implementations should be installed from their upstream projects rather than vendored.
