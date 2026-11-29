#!/usr/bin/env python3
"""Report paper-level distinct-SMILES P/R/F1 for MolScout, without claiming crop-level accuracy.

No model inference and no modifications to input files.
Ground truth is used ONLY for scoring; all output policies are fixed independent of references.

Modes:
 - each reader's valid predictions, deduplicated per paper;
 - conservative MolScout three-primary-reader unanimous consensus;
 - four-reader oracle union (diagnostic upper-bound only; NOT deployable).

Paper-level P/R/F1 are reference-set matching proxies; not automatically comparable
with BioMiner's F1 (different reference counts/representation, scorer, and filtering).
"""
from __future__ import annotations
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from rdkit import Chem, RDLogger

RDLogger.DisableLog('rdApp.error')
READERS=('molscribe','molnextr','molglyph','decimer')
PRIMARY=READERS[:3]
PAPERS_DEV={'1','16','19'}
PAPERS_PREVIEWED={'2','4','6'}


def load_csv(path):
    with open(path, newline='', encoding='utf-8-sig') as fh:
        return list(csv.DictReader(fh))


def write_csv(path, data):
    if not data: return
    with open(path,'w',newline='',encoding='utf-8') as fh:
        w=csv.DictWriter(fh, fieldnames=list(data[0]));w.writeheader();w.writerows(data)


def canonical(value, mode='strict'):
    s=str(value or '').strip()
    if s.lower() in ('','nan','none','null'):return ''
    m=Chem.MolFromSmiles(s)
    if m is None:return ''
    if mode=='connectivity':Chem.RemoveStereochemistry(m)
    return Chem.MolToSmiles(m,canonical=True,isomericSmiles=(mode=='strict'))


def split(paper):
    if paper in PAPERS_DEV:return 'development'
    if paper in PAPERS_PREVIEWED:return 'designated_test_previously_inspected'
    return 'other'


def outputs(rows, mode='strict'):
    """Prediction policies applied without seeing a reference SMILES."""
    emitted={r:set() for r in (*READERS,'three_reader_unanimous','four_reader_oracle_union')}
    raw_counts={r:0 for r in READERS}
    bad_counts={r:0 for r in READERS}
    for row in rows:
        votes={}
        for r in READERS:
            v=str(row.get(f'{r}_canonical') or '').strip()
            if v.lower() not in ('','nan','none','null'):
                raw_counts[r]+=1
                c=canonical(v,mode)
                if c: emitted[r].add(c);votes[r]=c
                else:bad_counts[r]+=1
        emitted['four_reader_oracle_union'].update(votes.values())
        if all(r in votes for r in PRIMARY) and len({votes[r] for r in PRIMARY})==1:
            emitted['three_reader_unanimous'].add(votes[PRIMARY[0]])
    return emitted,raw_counts,bad_counts


def score(gt, predicted):
    tp=len(gt & predicted);fp=len(predicted-gt);fn=len(gt-predicted)
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {'tp':tp,'fp':fp,'fn':fn,'precision_pct':round(100*precision,2),
            'recall_pct':round(100*recall,2),'f1_pct':round(100*f1,2),
            'emitted_distinct':len(predicted),'reference_distinct':len(gt)}


def run(predictions,references,out,source=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    pred_rows=load_csv(predictions);ref_rows=load_csv(references)
    if not pred_rows or not ref_rows: raise ValueError('Empty prediction/reference file')
    required_pred={'paper_id','page','region_id',*(f'{r}_canonical' for r in READERS)}
    required_gt={'paper_id','reference_smiles'}
    for name,rows,required in [('prediction',pred_rows,required_pred),('reference',ref_rows,required_gt)]:
        absent=required-set(rows[0]);
        if absent:raise ValueError(f'Missing columns in {name}: {sorted(absent)}')
    seen=set()
    for row in pred_rows:
        key=(str(row['paper_id']),str(row['page']),str(row['region_id']))
        if key in seen:raise ValueError(f'Duplicate detected region: {key}')
        seen.add(key)
    grouped_pred=defaultdict(list);grouped_gt=defaultdict(list)
    for p in pred_rows:grouped_pred[str(p['paper_id'])].append(p)
    for g in ref_rows:grouped_gt[str(g['paper_id'])].append(g)
    if set(grouped_pred)-set(grouped_gt):
        raise ValueError('Unscorable predicted papers not present in ground truth: '+str(set(grouped_pred)-set(grouped_gt)))
    paper_rows=[];overall=[];quality=[]
    per_paper_sets={}
    for mode in ('strict','connectivity'):
        for paper in sorted(grouped_gt, key=lambda x:(not x.isdigit(),int(x) if x.isdigit() else x)):
            gt_list=[canonical(r.get('reference_smiles'),mode) for r in grouped_gt[paper]]
            gt_set=set(gt_list)-{''}
            pred_outputs,raw,bad=outputs(grouped_pred[paper],mode)
            per_paper_sets[(mode,paper)]=(gt_set,pred_outputs)
            for policy,smiles_set in pred_outputs.items():
                row={'mode':mode,'split':split(paper),'paper_id':paper,'policy':policy,
                     **score(gt_set,smiles_set),
                     'metric_type':'paper_level_distinct_structure_reference_matching_proxy',
                     'deployable':policy!='four_reader_oracle_union',
                     'automation':'automatic_only_no_human_scaffold'}
                paper_rows.append(row)
            if mode=='strict':
                quality.append({'paper_id':paper,'split':split(paper),'reference_rows':len(gt_list),
                  'reference_parseable':len([x for x in gt_list if x]),
                  'reference_distinct':len(gt_set),
                  'reference_duplicate_rows':len([x for x in gt_list if x])-len(gt_set),
                  'candidate_regions':len(grouped_pred[paper]),
                  **{f'{r}_raw_nonempty':raw[r] for r in READERS},
                  **{f'{r}_invalid_nonempty':bad[r] for r in READERS}})
    for mode in ('strict','connectivity'):
        for sample in ('all_six_exploratory','development_only','designated_test_PREVIOUSLY_EXAMINED'):
            for policy in (*READERS,'three_reader_unanimous','four_reader_oracle_union'):
                included=[r for r in paper_rows if r['mode']==mode and r['policy']==policy and (
                    sample=='all_six_exploratory' or
                    (sample=='development_only' and r['split']=='development') or
                    (sample=='designated_test_PREVIOUSLY_EXAMINED' and r['split']=='designated_test_previously_inspected'))]
                if not included:continue
                tp=sum(r['tp'] for r in included);fp=sum(r['fp'] for r in included);fn=sum(r['fn'] for r in included)
                p=tp/(tp+fp) if tp+fp else 0;r=tp/(tp+fn) if tp+fn else 0
                f=2*p*r/(p+r) if p+r else 0
                overall.append({'sample':sample,'mode':mode,'policy':policy,'papers':len(included),
                  'reference_distinct':sum(x['reference_distinct'] for x in included),
                  'emitted_distinct':sum(x['emitted_distinct'] for x in included),
                  'tp':tp,'fp':fp,'fn':fn,'precision_pct':round(100*p,2),
                  'recall_pct':round(100*r,2),'f1_pct':round(100*f,2),
                  'deployable':policy!='four_reader_oracle_union',
                  'metric_type':'micro_paper_level_reference_set_proxy_NOT_crop_level_or_comparable_F1'})
    write_csv(out/'paper_level_scores.csv',paper_rows)
    write_csv(out/'micro_scores.csv',overall)
    write_csv(out/'reference_quality.csv',quality)
    missing=[];extraneous=[]
    for paper in grouped_gt:
        truth,policies=per_paper_sets[('strict',paper)]
        predicted=policies['three_reader_unanimous']
        missing.extend({'paper_id':paper,'smiles':s,'error_category':'unmatched_reference_cause_unknown'} for s in sorted(truth-predicted))
        extraneous.extend({'paper_id':paper,'smiles':s,'error_category':'emitted_not_in_reference_verify_label_completeness'} for s in sorted(predicted-truth))
    write_csv(out/'unmatched_reference_review.csv',missing)
    write_csv(out/'unmatched_automated_prediction_review.csv',extraneous)
    assisted={}
    if source:
        source_rows=load_csv(source)
        expected={'paper_id','generated_smiles','scaffold_acquisition','ground_truth_input_used'}
        if not source_rows or expected-set(source_rows[0]):
            raise ValueError('Unexpected source-enumeration CSV schema')
        if any(str(r.get('ground_truth_input_used','')).lower() in ('true','1','yes') for r in source_rows):
            raise ValueError('Assisted file indicates GT used for generation')
        for paper in sorted({str(r['paper_id']) for r in source_rows}):
            ref,policies=per_paper_sets[('strict',paper)]
            manual={canonical(r.get('generated_smiles')) for r in source_rows if str(r['paper_id'])==paper}
            manual.discard('')
            baseline=policies['four_reader_oracle_union']
            assisted[paper]={'paper_id':paper,'reference_distinct':len(ref),
                'manual_candidate_count':len(manual),
                'baseline_oracle_reference_matches':len(ref & baseline),
                'assisted_oracle_reference_matches':len(ref & (baseline|manual)),
                'extra_reference_matches_development_only':len(ref & (baseline|manual))-len(ref & baseline),
                'method':'human_assisted_source_transcription',
                'warning':'DEVELOPMENT ONLY: no automated recall/F1 gain demonstrated; source graph pending signoff'}
        write_csv(out/'assisted_development_scenarios.csv',list(assisted.values()))
    manifest={'reference_records':len(ref_rows),'reference_papers':len(grouped_gt),'candidate_regions':len(pred_rows),
     'reference_distinct_strict':sum(x['reference_distinct'] for x in quality),
     'source_assisted_scenario':assisted,
     'limitations':[
       'Ground truth has only paper_id, not verified paper/page/region-to-reference mapping.',
       'Paper-level FP can include molecules absent from incomplete reference annotations.',
       'Oracle union is NOT a real prediction policy; do not compare its F1 to a single-model pipeline.',
       'Designated test papers were previously inspected; these are not untouched held-out results.',
       'Different reference counts (222, 220, 219) and matching policies prevent direct BioMiner rankings.',
       'Assisted scaffold enumeration is development-only and NOT automatic recovery.'
     ]}
    (out/'evaluation_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return {'manifest':manifest,'overall':overall}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--predictions',type=Path,required=True)
    p.add_argument('--references',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--source',type=Path)
    a=p.parse_args();res=run(a.predictions,a.references,a.out,a.source)
    print('Evaluation saved:',a.out)
    print('Rows:',len(res['overall']),'Reference rows:',res['manifest']['reference_records'],
          'Distinct reference structures:',res['manifest']['reference_distinct_strict'])
    for row in res['overall']:
        if row['sample']=='all_six_exploratory' and row['mode']=='strict':
            print(f"{row['policy']:<27} TP={row['tp']:3d} FP={row['fp']:3d} FN={row['fn']:3d} P={row['precision_pct']:6.2f}% R={row['recall_pct']:6.2f}% F1={row['f1_pct']:6.2f}%")

if __name__=='__main__':main()
