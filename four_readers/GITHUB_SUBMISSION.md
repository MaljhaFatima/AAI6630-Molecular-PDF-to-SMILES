# GitHub submission checklist

**Before you publish:** Keep internal scientific PDFs, source crops, benchmark answer keys, model weights, secrets and sensitive student data out of a public repository.

1. Extract the ZIP in your VS Code workspace.
2. Run `python -m pytest -q tests` and inspect `README.md`.
3. Run the batch on existing `ALL_PDFS_predictions.csv` in Colab to generate real model outputs. Record the model/version/weights and hardware; keep output outside the repo if not cleared for public release.
4. If the assignment requires the **group shared repository**, copy this module into the agreed folder and open a PR instead of creating a competing repo.
5. If you need an individual repo, create a blank GitHub repo and run:

```bash
git init
git add .
git commit -m "Add PDF-to-SMILES four-reader pipeline and evaluation"
git branch -M main
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

6. Provide the GitHub URL to the instructor. Document actual test evidence; do not call synthetic accuracy real.
