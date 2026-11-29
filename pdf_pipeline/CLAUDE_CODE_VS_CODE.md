# Building and documenting the custom code with Claude Code + VS Code

The sponsor explicitly asks for **custom extraction code written using agentic AI (Claude + VS Code)**. The Python pipeline is provided in this package. Claude Code is the assistant used to inspect, adapt, debug, test, and document the actual program. Its VS Code session is distinct from a runtime Claude API integration.

1. Unzip this project and open the folder in VS Code.
2. Install the Claude Code VS Code extension or use the Claude Code terminal, and explicitly grant access to this project folder.
3. Give Claude this task (you can paste verbatim):

> Inspect `ocsr_pipeline.py`, `evaluate_public_ocsr.py`, `evaluate_detection.py`, and `tests/`. My AAI6630 sponsor needs a reusable pipeline that accepts a folder of scientific PDFs, scans all pages, detects molecular structures, converts each crop to SMILES, validates and exports CSV/JSON with page provenance. Do not downgrade it to one-image or one-page demos. Run tests, investigate environment errors, and report which features have been verified with real models versus mocked tests. Never fabricate SMILES, benchmark accuracy, or model success. Make only justified code changes. Help run it on my six papers in a clean environment, and document every dependency issue and fix. Then evaluate the official BioVista OCSR dataset with proper ground-truth comparison, without claiming our custom metric equals official scores.

4. Ask Claude to run the tests, install dependencies in an isolated Python environment, help locate your six PDFs, execute the **whole batch command**, and inspect the `batch_errors.json` file.
5. Retain evidence for the final submission: VS Code file tree, Claude Code actions/changes, run configuration, actual program output, results CSV, annotated pages, and evaluation summary.

## Optional runtime Claude triage

`--claude-model REAL_MODEL_ID` enables a separate **Anthropic API** call on ambiguous crops. This requires `ANTHROPIC_API_KEY` with billing; Claude Code access alone does not imply API access. The stage only selects `accept`, `flag_review`, `retry_preprocessing`, `not_molecule`. It may trigger one enhanced-image retry but cannot overwrite a prediction or certify molecular correctness.

Do not expose your API key in a notebook, PDF, Git repository, or screenshot.
