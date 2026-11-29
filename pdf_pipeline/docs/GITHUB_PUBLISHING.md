# GitHub repository publication — Phase 2

This folder is ready for *your own* GitHub repository, or to be copied into the agreed group's shared MolScout repo. Course instructions say the group's shared repository is the primary submission; confirm the branch/permissions with teammates. No GitHub repository is created by downloading a ZIP.

## Simple website workflow (new repository)
1. Sign in at https://github.com/new.
2. Choose a name such as `AAI6630-PDF-to-SMILES`, provide a brief description, select visibility consistent with source-data rights, and create an **empty repository** (do not initialize with a second README).
3. Extract the ZIP locally, open that folder in VS Code Terminal, then run:

```bash
git init
git add .
git commit -m "Add sponsor-aligned PDF-to-SMILES extraction and benchmark pipeline"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/AAI6630-PDF-to-SMILES.git
git push -u origin main
```

4. Verify README, source, tests, GitHub Actions job, and `examples/` are visible. Submit the accessible repository URL on Canvas. GitHub authentication is required for the push; never place passwords, access tokens, PDFs or API keys in code.

## Shared MolScout repo (preferred by the rubric)
Do not replace teammate code. Clone the team's agreed branch, copy this module under a unique folder such as `modules/pdf_smiles_pipeline/`, run tests and open a pull request, letting teammates validate integration. Branch naming/ownership must be agreed by the team.

## Add actual demonstration evidence
Run the real pretrained pipeline on authorized PDF input in Colab, then commit only nonrestricted, sanitized snippets/figures to `examples/real_run/` (after reviewing paths and text for privacy). Document counts and failure cases in README; do not claim synthetic smoke-test outputs are pretrained-model results.
