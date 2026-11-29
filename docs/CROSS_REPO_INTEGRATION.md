# Pull request plan

## Main team repository
https://github.com/as-obaid/MolScout

Contribute only the tested Stage 3 module in a separate subfolder `contributions/maljha_stage3/`, including an explicit JSONL/CSV adapter, independent tests and source-evidence schema. The team can decide whether to move the module under `src/molscout/` after code review. Do not replace existing detection/evaluation modules by default.

## Detection teammate repository
https://github.com/meshivanshsinghh/MolCensus

Propose `contributions/maljha_crop_bridge/`, a dependency-light CSV→MolScout region-manifest bridge plus fixture tests. The bridge assumes only explicitly mapped CSV column names, not the team's undocumented internals. Agree on bounding-box coordinates, page indexing and file paths before merging.

## PRs
1. Fork target repository, clone your fork, branch from `upstream/main`.
2. Copy the relevant *contents* of the companion PR ZIP into your fork, keeping `contributions/` in its root.
3. Run tests; stage only `contributions/...` and commit. Push your branch.
4. Open a PR targeting the teammate's main branch and ask for review; do not merge it yourself.

These PR packages are separate from this personal full-history repo because a full-project PR would duplicate your teammates' code and create conflicts.
