"""Combine four OCSR readers on identical MolScout crop keys; preserve uncertainty."""
from __future__ import annotations
import argparse,csv,json,re
from collections import Counter,defaultdict
from pathlib import Path
from typing import Any

MODELS=('decimer','molscribe','molglyph','molnextr')
KEYS=('paper_id','page','region_id')


def canonical(raw:Any)->dict:
    s=str(raw or '').strip()
    if s.lower() in ('none','nan'):s=''
    if not s:return dict(valid=False,canonical='',relaxed='',flags=['empty'])
    # MolGlyph group annotations require model-specific expansion; keep the full raw value.
    if '<sep>' in s:
        return dict(valid=False,canonical='',relaxed='',flags=['molglyph_annotation_requires_expansion'])
    try:
        from rdkit import Chem
        mol=Chem.MolFromSmiles(s)
        if mol is None:return dict(valid=False,canonical='',relaxed='',flags=['rdkit_parse_failed'])
        return dict(valid=True,canonical=Chem.MolToSmiles(mol,isomericSmiles=True),
                    relaxed=Chem.MolToSmiles(mol,isomericSmiles=False),
                    flags=[v for cond,v in (('*' in s,'wildcard'),('.' in s,'disconnected_components')) if cond])
    except ImportError:raise RuntimeError('RDKit is required to merge model outputs')
    except Exception as e:return dict(valid=False,canonical='',relaxed='',flags=[type(e).__name__])


def key(row:dict)->tuple[str,str,str]:
    return tuple(str(row[k]).strip() for k in KEYS)


def read_csv(path:Path)->list[dict]:
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def merge(manifest_path:Path, decimer_path:Path, predictions:dict[str,Path], output:Path)->dict:
    manifest=read_csv(manifest_path)
    bases=read_csv(decimer_path)
    if not bases or not manifest:raise ValueError('Empty source CSV')
    seen=set()
    for r in manifest:
        k=key(r)
        if k in seen:raise ValueError('Duplicate manifest key '+str(k))
        seen.add(k)
    def dec_key(r:dict):
        if all(r.get(x, '') for x in KEYS):
            return key(r)
        stem=Path(str(r.get('document',''))).stem
        return (stem,str(int(float(r['page']))),str(r['molecule_id']).strip())
    dec={}
    for r in bases:
        k=dec_key(r)
        if k in dec:raise ValueError('Duplicate DECIMER key '+str(k))
        dec[k]=r
    if set(dec)!=seen:
        raise ValueError(f'Manifest vs DECIMER mismatch: missing={len(seen-set(dec))}, extra={len(set(dec)-seen)}')
    other={}
    for model,path in predictions.items():
        if model not in MODELS[1:]:raise ValueError('Unsupported external model '+model)
        tmp={}
        for r in read_csv(path):
            k=key(r)
            if k in tmp:raise ValueError('Duplicate '+model+' key '+str(k))
            tmp[k]=r
        if set(tmp)!=seen:raise ValueError(f'{model} incomplete: {len(tmp)} of {len(seen)} keys; missing={len(seen-set(tmp))}; extra={len(set(tmp)-seen)}')
        other[model]=tmp
    output.mkdir(parents=True,exist_ok=True)
    wide=[];reads=[]; statuses=Counter(); validity=Counter()
    for base in manifest:
        k=key(base)
        d=dec[k]
        candidate={'decimer':{'raw':d.get('decimer_smiles') or d.get('predicted_smiles',''), 'error':d.get('decimer_error') or d.get('error',''), 'status':d.get('status','saved_baseline'), 'markush':False}}
        candidate.update({name:{'raw':data[k].get('predicted_smiles',''), 'error':data[k].get('error',''), 'status':data[k].get('status',''), 'markush':str(data[k].get('unresolved_markush','')).lower()=='true'} for name,data in other.items()})
        bycanon=defaultdict(list); cols={**{x:base[x] for x in KEYS},'crop_path':base.get('crop_path','')}
        for model,item in candidate.items():
            raw=item['raw'];chem=canonical(raw)
            if item.get('markush'):
                chem['flags'].append('molglyph_unresolved_markush')
            if item.get('status') == 'error':
                chem['flags'].append('inference_error')
            validity[model]+=int(chem['valid'])
            cols[f'{model}_raw']=raw
            cols[f'{model}_canonical']=chem['canonical']
            cols[f'{model}_valid']=chem['valid']
            cols[f'{model}_flags']=';'.join(chem['flags'])
            cols[f'{model}_error']=item['error']
            cols[f'{model}_status']=item['status']
            reads.append({**{x:base[x] for x in KEYS},'reader':model,'raw_smiles':raw,**chem,'error':item['error']})
            if chem['valid'] and not chem['flags']:
                bycanon[chem['canonical']].append(model)
        if bycanon:
            best=sorted(bycanon.items(),key=lambda pair:(-len(pair[1]),pair[0]))[0]
            cols['candidate_smiles']=best[0]
            cols['agreeing_models']=';'.join(best[1])
            cols['agreement_count']=len(best[1])
        else:
            cols['candidate_smiles']='';cols['agreeing_models']='';cols['agreement_count']=0
        complete=len(candidate)==4 and all(item.get('status') not in ('error','empty') for item in candidate.values())
        if not complete: status='incomplete_model_set'
        elif cols['agreement_count']>=3:status='consensus_candidate_unverified'
        else:status='review_or_abstain'
        cols['status']=status
        cols['ground_truth_verified']=False
        statuses[status]+=1
        wide.append(cols)
    outcsv=output/'four_reader_predictions.csv'
    with outcsv.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(wide[0]));w.writeheader();w.writerows(wide)
    with (output/'four_reader_reads.jsonl').open('w',encoding='utf-8') as f:
        for r in reads:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    summary={'candidate_regions':len(manifest),'model_set':['decimer',*sorted(other)],
             'read_records':len(reads),'valid_smiles_counts':dict(validity),'status_counts':dict(statuses),
             'note':'Agreement and RDKit validity do NOT measure ground-truth molecular accuracy.'}
    (output/'four_reader_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',required=True,type=Path)
    p.add_argument('--decimer-csv',required=True,type=Path)
    p.add_argument('--molscribe',type=Path)
    p.add_argument('--molglyph',type=Path)
    p.add_argument('--molnextr',type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    others={m:getattr(a,m) for m in MODELS[1:] if getattr(a,m)}
    if len(others) != 3:
        raise ValueError('Four-model merge requires --molscribe, --molglyph and --molnextr')
    print(json.dumps(merge(a.manifest,a.decimer_csv,others,a.output),indent=2))

if __name__=='__main__':main()
