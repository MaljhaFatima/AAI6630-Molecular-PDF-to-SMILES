# Results snapshot (development; November 2026)

**Actual experiment results, not numbers computed by GitHub Actions.** Files in the private Google Drive run are not included here because internal papers and answer keys may be restricted.

| Study | Dataset | Reported outcome |
|---|---|---|
| Matched crop benchmark (MolGlyph) | 100 BioVista structure images | 67/100 exact match |
| Matched crop benchmark (MolNexTR) | Same 100 images | 53/100 exact match |
| Matched crop benchmark (MolScribe) | Same 100 images | 48/100 exact match |
| Four-reader six-PDF processing | 6 PDFs | 235 detected regions; 940 prediction rows |
| Paper-level reference union (optimistic/oracle) | 222 internal reference rows | 63/222 records matched in study |
| Paper 19 manual source-template enumeration | 13 Table 9 compounds | 13 distinct RDKit-valid variants; 13/13 matched development references |
| Paper 19 development reference overlap | 105 paper-19 reference rows | 20/105 baseline → 33/105 with 13 provisional assisted variants |

These metrics **are not directly comparable to BioMiner F1**, for different evaluation protocols and because Paper 19's variant scaffold was transcribed by a person. The reference list lacks crop-to-ground-truth linking. The designated test papers (2, 4, 6) were inspected previously and should not be described as pristine holdouts.

The operational criterion for release is to score **the final emitted output policy**, not a ground-truth-selected oracle, using the same paper-level deduplication and normalization as the team's scorer.
