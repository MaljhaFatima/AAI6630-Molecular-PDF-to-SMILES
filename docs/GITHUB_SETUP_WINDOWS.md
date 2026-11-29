# GitHub setup: Windows + VS Code / Git Bash

All commands are run **on your Windows machine** in **Git Bash**, not in Colab. You need to be signed into GitHub and have Git installed. The ZIP files contain source code and instructions; they do not create repositories or PRs automatically.

## A. Publish the personal repository (one-time)

1. Download `AAI6630_Molecular_PDF_to_SMILES_GitHub_Ready.zip` and choose **Extract All**. Open the extracted `AAI6630-Molecular-PDF-to-SMILES` folder in VS Code.
2. On GitHub select the **+** menu → **New repository**, use `AAI6630-Molecular-PDF-to-SMILES`, choose public only if sponsor/team rules allow it. Leave *Add README*, *.gitignore*, and *License* unchecked (those choices could cause an avoidable merge conflict).
3. In the VS Code terminal set its profile to Git Bash and run these commands **inside the extracted folder**. Replace `YOUR_USERNAME` with your actual GitHub username.

```bash
git init -b main
git status --short
git add .
git diff --cached --stat
git commit -m "Initial AAI6630 OCSR pipeline, tests and documentation"
git remote add origin https://github.com/YOUR_USERNAME/AAI6630-Molecular-PDF-to-SMILES.git
git push -u origin main
```

If Git asks for identity, run `git config --global user.name "YOUR DISPLAY NAME"` and `git config --global user.email "YOUR GITHUB COMMIT EMAIL"`, then repeat the commit. Sign in using Git Credential Manager; **never paste an authentication token in a notebook or chat**.

## B. PR to Muhammad's MolScout (Stage 3 reader module)

1. On `https://github.com/as-obaid/MolScout`, click **Fork** → Create fork under your GitHub account. This preserves the team repo unchanged.
2. Extract `PR_for_MolScout_Maljha_Stage3.zip` somewhere locally. It contains `MolScout_Stage3_PR/contributions/maljha_stage3/`.
3. Clone *your fork* and create a branch from the current team `main`:

```bash
git clone https://github.com/YOUR_USERNAME/MolScout.git
cd MolScout
git remote add upstream https://github.com/as-obaid/MolScout.git
git fetch upstream
git switch -c maljha/stage3-reader upstream/main
```

4. Copy the extracted folder `contributions/maljha_stage3` into your fork at `MolScout/contributions/maljha_stage3`, preserving the internal `recognition_validation`, `tests`, and `pyproject.toml` files. In VS Code Explorer you can drag/drop the folder.
5. In Git Bash run:

```bash
python -m pip install -e "contributions/maljha_stage3[test]"
python -m pytest -q contributions/maljha_stage3/tests
git add contributions/maljha_stage3
git commit -m "feat(stage3): add auditable reader validation module"
git push -u origin maljha/stage3-reader
```

6. GitHub shows **Compare & pull request** in your fork. Choose `as-obaid/MolScout` base `main` and your fork's `maljha/stage3-reader` branch. Paste the content of `contributions/maljha_stage3/PR_DESCRIPTION.md` as the PR text and request Muhammad's review. Do not merge it before the maintainer approves the schema.

## C. Optional PR to Shivansh's MolCensus (crop bridge)

Do this only if Shivansh wants a shared manifest adapter; it is not necessary for your Stage 3 PR.

1. Fork `https://github.com/meshivanshsinghh/MolCensus`, extract `PR_for_MolCensus_Maljha_Crop_Bridge.zip`.
2. Clone *your fork* and branch from `upstream/main`:

```bash
git clone https://github.com/YOUR_USERNAME/MolCensus.git
cd MolCensus
git remote add upstream https://github.com/meshivanshsinghh/MolCensus.git
git fetch upstream
git switch -c maljha/crop-manifest-bridge upstream/main
```

3. Copy `MolCensus_Crop_Bridge_PR/contributions/maljha_crop_bridge/` to `MolCensus/contributions/maljha_crop_bridge/`.
4. Then:

```bash
cd contributions/maljha_crop_bridge
python -m unittest discover -v -p 'test_*.py'
cd ../..
git add contributions/maljha_crop_bridge
git commit -m "feat(integration): optional crop manifest bridge for MolScout"
git push -u origin maljha/crop-manifest-bridge
```

5. Use **Compare & pull request** from your fork to `meshivanshsinghh/MolCensus:main`, paste `contributions/maljha_crop_bridge/PR_DESCRIPTION.md`, and ask Shivansh to confirm real output CSV column names.

## D. Tests and accuracy claims

Your offline suite uses synthetic fixtures. Real MolDetV2 + DECIMER + MolGlyph/MolScribe/MolNexTR inference requires installed checkpoints and separate runtime environments. Re-run the final end-to-end integration on team-owned development inputs and report results using a common scorer. No private source PDFs, reference SMILES, model weights, or tokens should be pushed to public GitHub.
