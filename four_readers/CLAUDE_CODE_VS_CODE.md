# Claude Code + VS Code integration

The sponsor requested custom Python extraction code developed using an agentic AI workflow (Claude + VS Code). These scripts can be opened and maintained in VS Code using Claude Code. **This codebase does not claim that Claude has autonomously validated chemistry**; any optional Claude review should only triage uncertain predictions, not invent SMILES.

Suggested developer flow: open project in VS Code, ask Claude Code to inspect model interfaces and tests, run unit tests, launch a real Colab batch on actual crops, review errors, and propose patches. Record commits and a run manifest. A separate human-reviewed/ground-truth data source is required to score accuracy.

At present, the existing `pdf_pipeline/ocsr_pipeline.py` includes optional Claude-assisted handling. Set a supported API key through environment variables or your secret manager; never commit keys. For the four-reader consensus outputs, send only low-confidence or disagreement records for review and preserve original predictions unchanged.
