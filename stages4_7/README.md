# AAI6630 — Six-PDF MolScout Stages 4–7 extension

This is an **add-on to the already executed six-PDF four-reader extraction**, not a new OCSR implementation. It uses the real `four_reader_predictions.csv`, optional earlier `ALL_PDFS_predictions.csv` detector boxes, original PDFs, and `ground_truth.csv`. Nothing in this add-on loads MolGlyph, MolScribe, MolNexTR, DECIMER or a GPU.

## Sponsor Deliverable 2 — role in the custom PDF-to-SMILES system

The sponsor requested working Python extraction from scientific papers using an agentic AI / Claude + VS Code development workflow. The parent AAI6630 repository already handles PDF rendering, MolDetV2 detection, four-reader inference and RDKit validation. This add-on implements the *downstream* steps conservatively and provides a machine-readable GitHub-ready module, tests and sample I/O.

**What is implemented:**

| Stage | Runnable work | Explicit limitation |
| --- | --- | --- |
| 4 — Labels and tables | Uses PyMuPDF to extract embedded PDF text blocks with coordinates, tentative compound-label/R-group expressions, `find_tables()` cells where possible. Saves `pages.jsonl` / `context.jsonl`. | Not a full OCR/table-understanding system; scanned PDFs may have no text. Extracted strings do not establish which crop they belong to. |
| 5 — Link and enumerate | Checks a manually verified `verified_rules.csv` and deterministically replaces single-bond mapped dummy atoms with RDKit-validated fragments. Rejects missing evidence or ambiguous cases. | No automatic linking/scaffold enumeration from an arbitrary paper table; bivalent linkers, ring atom substitutions, Markush variants remain unresolved/review. Nothing is guessed. |
| 6 — Reconcile and export | Consumes Stage 3's **saved** four-reader CSV, implements MolScout's primary **three-reader agreement** (MolGlyph + MolScribe + MolNexTR), uses DECIMER as optional secondary evidence, and saves `reads.jsonl`, `regions.jsonl`, `molecules.csv`. Adds candidate label distances when original detection boxes are present. | Consensus = **unverified candidate**, NOT correct molecule. Spatial label matches are only candidates, not asserted identities. No automatic final table-to-molecule association. |
| 7 — Evaluation | Ground-truth **paper-level** canonical SMILES overlap per model, strict/connectivity variants, union of recovered reference molecules. If separately reviewed crop labels are provided, scores only that verified subset. | Without reference bounding boxes / verified crop-to-reference keys, cannot truthfully compute whole-document detection P/R/F1, image-level accuracy for 235 crops, or final end-to-end accuracy. |

## Colab: continue your six-PDF notebook

1. Download this ZIP and open `CONTINUE_6PDF_STAGES4_7_Colab.ipynb` in Colab (you can also add its cells to your existing `AAI6630_Final_Four_Model_Pipeline.ipynb`).
2. Mount Google Drive and upload this ZIP using the first two notebook cells.
3. Verify the six originals: `1.pdf, 2.pdf, 4.pdf, 6.pdf, 16.pdf, 19.pdf`. The notebook checks them before running.
4. Run the Stage 4–7 command. It reads your existing merged predictions and returns new outputs in `MyDrive/AAI6630_Custom_Pipeline_Results/stages4_7/`.
5. Optional: review specific R-group/scaffold rules and pass `--verified-rules` for deterministic enumeration. Optional Claude triage is **not** called unless you explicitly configure and run it.

### Run from terminal / VS Code (no hardcoded data paths in source)

```bash
python -m pip install -r requirements.txt
python run_stages4_7.py \
  --pdf-dir /path/to/six_original_pdfs \
  --predictions /path/to/four_reader_predictions.csv \
  --ground-truth /path/to/ground_truth.csv \
  --detector-csv /path/to/ALL_PDFS_predictions.csv \
  --out /path/to/output \
  --expect-papers 6
python -m pytest -q
```

Optional `--detector-csv` adds provenance boxes; if omitted, `bbox_xyxy_pdf_points` is empty. Optional `--ground-truth` enables reference-overlap reporting; the code never fills missing labels with inferred reference SMILES.

## Input/output contracts (MolScout)

Inputs:

- `four_reader_predictions.csv` — exactly one row per `paper_id,page,region_id` with each reader's `raw`, `canonical`, `valid`, `flags`, and `status` fields.
- Six original PDFs — names whose stems are the matching `paper_id` values.
- Optional `ALL_PDFS_predictions.csv` — existing detector run with `document,page,molecule_id,bbox_xyxy_pdf_points` for bounding boxes.
- Optional `ground_truth.csv` — `reference_id,paper_id,molecule_name,reference_smiles` (222 reference records in the previously reported six-PDF run).

Outputs:

| File | Meaning |
| --- | --- |
| `pages.jsonl` | PDF hashes, page metadata and whether embedded PDF text exists |
| `context.jsonl` | Text blocks, compound label and R-group candidates, detected table cells, source boxes |
| `regions.jsonl` | Detected crop keys and original bounding boxes if available |
| `reads.jsonl` | One model output per region; primary MolScout reader agreement is calculated separately |
| `molecules.csv` | Unverified molecular candidates, candidate labels and review flags; separately verified enumerations if provided |
| `stage5_enumerated.csv`, `stage5_rejected_rules.csv` | Deterministic reviewed-rule outputs and reasons for rejection |
| `stage7_paper_overlap.csv`, `stage7_overall.csv`, `stage7_any_model_paper_union.csv` | Genuine paper-level reference overlap, NOT image accuracy or end-to-end recall |
| `summary.json` | Counts and explicit metric caveats |

The output is designed as an integration proposal: the MolScout team may need to adjust the JSONL field names to the latest main-branch schema. The live main-branch interface was **not** verified in this offline package.

## Optional Stage 5: reviewed rules file

`examples/verified_rules_TEMPLATE.csv` provides the header only. Do not mark a rule `verified=true` unless you have actually checked the original PDF scaffold, substituent identity, attachment atom and compound label. For a scaffold with `[*:1]`, substitutions JSON is a map of atom-map number to a *fully specified* fragment SMILES, e.g. `{"1":"N"}`. Attachment is to the **first atom** of the fragment. The code supports single-bond substitutions only, not general Markush enumeration; unsupported chemistry is rejected.

## Optional Claude decision evidence (requires explicit opt-in)

```bash
pip install anthropic
# Set ANTHROPIC_API_KEY privately (never commit or paste a token).
python claude_triage.py \
  --molecules /path/to/output/molecules.csv \
  --context /path/to/output/context.jsonl \
  --out /private/output/claude_review.csv \
  --model YOUR_AVAILABLE_CLAUDE_MODEL \
  --limit 10
```

This sends excerpts from the original PDF to Anthropic. Use only if permitted by the project's data-sharing terms. Claude returns a **workflow action**, not a generated or approved molecular structure. Without that explicit execution, **do not claim that agentic AI was run**. Claude Code in VS Code may instead be used to develop/test the Python modules; code-generation assistance is not the same as a running agent inside the extraction pipeline.

## Test evidence and data integrity

Run `python -m pytest -q`. Tests use a generated **synthetic** PDF and toy molecules; they demonstrate module behavior, not chemical accuracy. The Stage 7 code was also cross-checked offline against the previously saved 235-region/222-reference project evidence and reproduced the earlier exact paper-level counts: MolScribe 37, MolNexTR 42, MolGlyph 61, DECIMER 27, and union 63. These are historical analysis results, not a claim that original PDFs were reprocessed in this environment.

**Protect the inputs:** the working ZIP does not contain copyrighted source PDFs, confidential chemistry references, private API tokens or pretrained weights. Keep internal result datasets private and do not commit them automatically. Original 6-PDF inference work remains intact.

### Group boundaries

Per the team's Assignment 1.4 plan, your official assigned module is Stage 3. Muhammad owns Stages 4–6 and all three share Stage 7. Treat this as an independently implementable extension for coordination, not proof of group integration or a replacement of Muhammad's contribution.
