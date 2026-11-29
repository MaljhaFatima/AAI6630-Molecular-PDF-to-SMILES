"""Continue the six-PDF MolScout workflow AFTER OCSR; never re-run image models.

Run with: python run_stages4_7.py --pdf-dir PDFs --predictions four_reader_predictions.csv
       --ground-truth ground_truth.csv --detector-csv ALL_PDFS_predictions.csv --out results
"""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
from collections import Counter
from molscout_extension.stage4 import extract_directory
from molscout_extension.stage5 import enumerate_verified_rules
from molscout_extension.stage6 import reconcile, norm_key, detector_bbox_map
from molscout_extension.stage7 import evaluate_paper_overlap, verified_crop_score, any_model_paper_union


def csv_load(path:Path)->list[dict]:
    with path.open(newline='',encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def csv_write(path:Path,rows:list[dict],fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        header=fields or (list(rows[0]) if rows else [])
        if not header:
            f.write('')
            return
        writer=csv.DictWriter(f,fieldnames=header,extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)


def jsonl_write(path:Path,rows:list[dict]):
    with path.open('w',encoding='utf-8') as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False,default=str)+'\n')


def run(pdf_dir:Path,predictions:Path,out:Path,ground_truth:Path|None=None,
        detector_csv:Path|None=None,verified_rules:Path|None=None,
        verified_crops:Path|None=None,expect_papers:int|None=None)->dict:
    if not predictions.exists():raise FileNotFoundError(predictions)
    preds=csv_load(predictions)
    required={'paper_id','page','region_id'}|{f'{m}_canonical' for m in ['molglyph','molscribe','molnextr','decimer']}
    missing=required-set(preds[0] if preds else {})
    if missing:raise ValueError('Prediction CSV missing columns '+str(sorted(missing)))
    pages,context=extract_directory(pdf_dir)
    papers={str(p['paper_id']) for p in pages}
    if expect_papers is not None and len(papers)!=expect_papers:
        raise ValueError(f'Expected {expect_papers} source PDFs; got {len(papers)}')
    unknown={str(p['paper_id']) for p in preds}-papers
    if unknown:raise ValueError('Predictions mention PDFs not in --pdf-dir: '+str(sorted(unknown)))
    if len({norm_key(p) for p in preds})!=len(preds):raise ValueError('Duplicate region predictions')
    detection=csv_load(detector_csv) if detector_csv else []
    enumerated,rejected=enumerate_verified_rules(verified_rules)
    molecules,reads,statuses=reconcile(preds,context,detection,enumerated)
    out.mkdir(parents=True,exist_ok=True)
    jsonl_write(out/'pages.jsonl',pages)
    jsonl_write(out/'context.jsonl',context)
    jsonl_write(out/'reads.jsonl',reads)
    bbox=detector_bbox_map(detection)
    region_rows=[{'paper_id':str(x['paper_id']),'page':int(float(x['page'])),
                  'region_id':x['region_id'],'crop_path':x.get('crop_path',''),
                  'bbox_xyxy_pdf_points':bbox.get(norm_key(x)),
                  'region_class':'unverified_candidate','detector_version':'from_prior_batch',
                  'gate_score':None} for x in preds]
    jsonl_write(out/'regions.jsonl',region_rows)
    csv_write(out/'molecules.csv',molecules)
    csv_write(out/'stage5_enumerated.csv',enumerated,[*['paper_id','source_page','compound_label','scaffold_smiles','evidence_note','verified_by','verified'], 'canonical_smiles','method','status','ground_truth_verified'])
    csv_write(out/'stage5_rejected_rules.csv',rejected,[*['paper_id','source_page','compound_label','scaffold_smiles','evidence_note','verified_by','verified'],'reason'])
    gt_rows=csv_load(ground_truth) if ground_truth else []
    if gt_rows:
        if not {'paper_id','reference_smiles'}.issubset(gt_rows[0]):
            raise ValueError('Ground truth must have paper_id,reference_smiles')
        per,overall=evaluate_paper_overlap(preds,gt_rows)
        csv_write(out/'stage7_paper_overlap.csv',per)
        csv_write(out/'stage7_overall.csv',overall)
        csv_write(out/'stage7_any_model_paper_union.csv',any_model_paper_union(preds,gt_rows))
    if verified_crops:
        rows=csv_load(verified_crops)
        cv=verified_crop_score(preds,rows)
        csv_write(out/'stage7_verified_crop_subset.csv',cv)
    summary={'source_pdfs':len(papers),'pages':len(pages),'candidate_regions':len(preds),
             'reader_records':len(reads),'text_blocks':sum(p['text_block_count'] for p in pages),
             'candidate_compound_labels':sum(len(c['label_candidates']) for c in context),
             'rgroup_text_candidates':sum(len(c['rgroup_candidates']) for c in context),
             'detected_tables':sum(len([x for x in c['tables'] if x.get('cells')]) for c in context),
             'reviewed_enumerations':len(enumerated),'rejected_rules':len(rejected),
             'primary_reader_agreement_status_counts':statuses,
             'paper_level_references_supplied':len(gt_rows),
             'crop_level_accuracy_measured':bool(verified_crops),
             'disclosure':'Stages 4 and 5 extract candidates; no automatic table-to-structure link is asserted. '
                          'Stage 6 statuses are unverified. Paper-level overlap is not end-to-end F1 or crop accuracy.'}
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pdf-dir',required=True,type=Path)
    p.add_argument('--predictions',required=True,type=Path)
    p.add_argument('--ground-truth',type=Path)
    p.add_argument('--detector-csv',type=Path)
    p.add_argument('--verified-rules',type=Path)
    p.add_argument('--verified-crops',type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--expect-papers',type=int)
    a=p.parse_args()
    print(json.dumps(run(a.pdf_dir,a.predictions,a.out,a.ground_truth,a.detector_csv,a.verified_rules,
                         a.verified_crops,a.expect_papers),indent=2))

if __name__=='__main__':main()
