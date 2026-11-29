"""Stage 7: distinct paper-level overlap and OPTIONAL verified crop-level accuracy.

Unmatched references are not necessarily detection FNs: some are only in tables.
"""
from __future__ import annotations
from collections import Counter
from typing import Any

READERS = ('molscribe','molnextr','molglyph','decimer')


def canon(smiles: Any, stereo: bool=True) -> str:
    from rdkit import Chem
    s = str(smiles or '').strip()
    if not s or s.lower() == 'nan':
        return ''
    m = Chem.MolFromSmiles(s)
    if m is None:
        return ''
    if not stereo:
        Chem.RemoveStereochemistry(m)
    return Chem.MolToSmiles(m, canonical=True, isomericSmiles=stereo)


def evaluate_paper_overlap(predictions: list[dict], references: list[dict]) -> tuple[list[dict], list[dict]]:
    papers = sorted({str(r['paper_id']) for r in references})
    summaries = []
    for paper in papers:
        ref = [r for r in references if str(r['paper_id']) == paper]
        region_rows = [r for r in predictions if str(r['paper_id']) == paper]
        for reader in READERS:
            for mode, stereo in [('strict', True), ('connectivity', False)]:
                truth = Counter(x for r in ref if (x:=canon(r.get('reference_smiles'),stereo)))
                predicted = Counter(x for r in region_rows if (x:=canon(r.get(reader+'_canonical'),stereo)))
                matches = sum((truth & predicted).values())
                summaries.append({'paper_id': paper, 'reader': reader, 'mode': mode,
                                  'reference_records': len(ref), 'parseable_reference_records': sum(truth.values()),
                                  'candidate_regions': len(region_rows), 'parseable_predictions': sum(predicted.values()),
                                  'paper_level_overlap': matches,
                                  'paper_reference_coverage_pct': round(matches / sum(truth.values()) * 100, 2) if truth else None,
                                  'metric_warning': 'NOT crop-level accuracy or end-to-end recall'})
    totals=[]
    for reader in READERS:
        for mode in ('strict','connectivity'):
            rows=[s for s in summaries if s['reader']==reader and s['mode']==mode]
            refs=sum(r['parseable_reference_records'] for r in rows)
            overlap=sum(r['paper_level_overlap'] for r in rows)
            totals.append({'reader':reader, 'mode':mode, 'reference_records':sum(r['reference_records'] for r in rows),
                           'parseable_reference_records':refs, 'paper_level_overlap':overlap,
                           'paper_reference_coverage_pct': round(overlap/refs*100,2) if refs else None,
                           'metric_warning':'NOT crop-level accuracy or end-to-end recall'})
    return summaries, totals


def any_model_paper_union(predictions: list[dict], references: list[dict]) -> list[dict]:
    """Reference structures recovered by >=1 model, per paper; duplicates capped."""
    out=[]
    for paper in sorted({str(r['paper_id']) for r in references}):
        refs=[r for r in references if str(r['paper_id'])==paper]
        pr=[r for r in predictions if str(r['paper_id'])==paper]
        ref_counts=Counter(x for r in refs if (x:=canon(r.get('reference_smiles'))))
        counts=[]
        for reader in READERS:
            counts.append(Counter(x for r in pr if (x:=canon(r.get(reader+'_canonical')))))
        recovered=sum(min(num,max([c.get(mol,0) for c in counts],default=0)) for mol,num in ref_counts.items())
        out.append({'paper_id':paper,'references':len(refs),'parseable_references':sum(ref_counts.values()),
                    'recovered_by_at_least_one_reader':recovered,
                    'reference_overlap_pct':round(100*recovered/sum(ref_counts.values()),2) if ref_counts else None,
                    'metric_warning':'Paper-level matching only; not crop-level ground truth'})
    return out


def verified_crop_score(predictions: list[dict], verified: list[dict]) -> list[dict]:
    """Optional score ONLY for rows explicitly reviewed against their source crop.

    verified rows must have paper_id,page,region_id,reference_smiles,reviewer_verified=true.
    """
    pred={(str(r['paper_id']),str(int(float(r['page']))),str(r['region_id'])):r for r in predictions}
    reviewed={}
    for r in verified:
        if str(r.get('reviewer_verified','')).lower() not in ('true','1','yes'):
            continue
        key=(str(r['paper_id']), str(int(float(r['page']))), str(r['region_id']))
        if key in reviewed: raise ValueError('Duplicate reviewed crop key ' + str(key))
        if key not in pred: raise ValueError('Review references unknown crop '+str(key))
        reviewed[key]=r
    out=[]
    for reader in READERS:
        for mode, stereo in [('strict',True), ('connectivity',False)]:
            correct=sum(bool(gt:=canon(r.get('reference_smiles'),stereo)) and canon(pred[k].get(reader+'_canonical'),stereo)==gt for k,r in reviewed.items())
            out.append({'reader':reader,'mode':mode,'verified_crop_count':len(reviewed),
                        'correct':correct,'accuracy_on_verified_subset_pct':round(100*correct/len(reviewed),2) if reviewed else None,
                        'sampling_note':'Accuracy applies ONLY to manually verified subset, not all 235 crops'})
    return out
