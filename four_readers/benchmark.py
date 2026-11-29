"""Evaluate predicted SMILES against verified ground-truth CSV (no fake scores).

Reference requires paper_id,page,region_id,reference_smiles (one target per crop).
For Markush/multiple-target crops, exclude from single-target accuracy until split.
"""
from pathlib import Path
import argparse,csv,json
from collections import defaultdict

def chem(s):
    from rdkit import Chem
    if not isinstance(s,str) or not s.strip():return None,None
    m=Chem.MolFromSmiles(s)
    if m is None:return None,None
    return Chem.MolToSmiles(m,isomericSmiles=True),Chem.MolToSmiles(m,isomericSmiles=False)

def load(path):
    with open(path,newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def evaluate(predictions,refs,output):
    keyed={}
    for r in load(refs):
        k=tuple(str(r[c]).strip() for c in ['paper_id','page','region_id'])
        if k in keyed:raise ValueError('duplicate ground truth key '+str(k))
        keyed[k]=r['reference_smiles']
    if not keyed:raise ValueError('no ground-truth rows')
    rows=load(predictions)
    if not rows:raise ValueError('no predictions')
    models=['decimer','molscribe','molnextr','molglyph']
    correct=defaultdict(int);nonstereo=defaultdict(int);valid=defaultdict(int);matched=set()
    for r in rows:
        k=tuple(str(r[c]).strip() for c in ['paper_id','page','region_id'])
        if k not in keyed:continue
        if k in matched:raise ValueError('duplicate predictions '+str(k))
        matched.add(k)
        ref,ref_ns=chem(keyed[k])
        if ref is None:raise ValueError('invalid ground-truth SMILES '+str(k))
        for model in models:
            p,pns=chem(r.get(model+'_raw',''))
            valid[model]+=p is not None
            correct[model]+=p == ref
            nonstereo[model]+=pns == ref_ns
    if matched != set(keyed):raise ValueError(f'unmatched ground truth: {len(set(keyed)-matched)}')
    count=len(matched)
    result={'reference_count':count,'models':{m:{'valid_count':valid[m], 'validity_pct':100*valid[m]/count,'exact_matches':correct[m], 'exact_match_pct':100*correct[m]/count,'connectivity_matches':nonstereo[m]} for m in models}}
    Path(output).write_text(json.dumps(result,indent=2))
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--predictions',type=Path,required=True);p.add_argument('--ground-truth',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(evaluate(a.predictions,a.ground_truth,a.output),indent=2))
if __name__=='__main__':main()
