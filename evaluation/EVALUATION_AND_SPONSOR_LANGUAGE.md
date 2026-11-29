# Recommended report language

## Automated recognition (requires runtime values)
"On six medicinal-chemistry PDFs, we evaluated MolScribe, MolNexTR, MolGlyph, DECIMER, and an explicit three-primary-reader unanimous-consensus policy. For each PDF, RDKit-canonicalized valid outputs were deduplicated and matched to the reference molecules. We report paper-level precision, recall, and F1 under strict and stereo-stripped matching. These are reference-set matching metrics; the supplied ground truth lacks verified crop locations, preventing crop-level recognition accuracy and precise detection-versus-recognition error attribution."

## Assisted enumeration (results observed)
"For Paper 19 Table 9, a human transcribed the scaffold from the PDF while table-variable values were extracted with code. RDKit then generated 13 distinct valid structures. All 13 matched the development references. A provisional analysis increased Paper 19 paper-level reference matches from 20/105 to 33/105. These assisted results do not represent a fully automatic extraction or held-out benchmark improvement."

## BioMiner comparison
"The team's BioMiner whole-document benchmark reports 46.8% F1 on six internal papers using a different reference set and scoring implementation. Our paper-level results cannot be ranked directly against it until both methods are scored using the same references, molecule identity representation, output deduplication and invalid-output policy. In addition, our Table 9 enumeration involved manual scaffold transcription and is reported separately from the automatic benchmark."

## Avoid
- "Our MolScout model beats BioMiner, 31.43% versus 23%" (different metric, manual help and inconsistent denominator)
- "13/13 indicates 100% model extraction accuracy" (development structures seeded by manually supplied template)
- "Automatic end-to-end recall improved 12.38 percentage points" (the 13 structures were human-assisted)
- "The selected test split is untouched" (these files were previously examined)
