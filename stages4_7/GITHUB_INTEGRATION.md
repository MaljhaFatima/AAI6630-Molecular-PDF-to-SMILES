# Integration into MolScout / GitHub

This is a standalone, independently tested downstream extension to the six-PDF Stage 3 reader module. Do **not** publish the unredacted private PDF inputs or 222-row ground truth without group/sponsor permission.

1. Put `molscout_extension/`, `run_stages4_7.py`, `claude_triage.py`, `requirements.txt`, and the tests in a dedicated feature folder/branch, not directly on teammates' main branch.
2. Compare this `reads.jsonl` / `regions.jsonl` schema against the group's actual current interfaces. The original team plan used `pages.jsonl`, `regions.jsonl`, `reads.jsonl`, and `context.jsonl` keyed by `paper_id`.
3. Test with one development PDF first (paper 1, 16 or 19), then all available development PDFs. The test PDFs (2, 4 and 6) have already been exposed in exploratory analysis; disclose this before reporting final held-out scores.
4. Ask Muhammad whether his stages 4–6 have already solved compound-table mapping and ring-atom R-group enumeration. Integrate his authoritative module rather than overwriting it.
5. Keep the public BioVista 8,861-crop benchmark in a **separate** results folder and do not confuse it with this 6-PDF end-to-end integration.
6. Record one actual end-to-end run, input hashes, versions and final status; a code test alone does not prove full system completion.
