from pathlib import Path
import csv, json, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from molscout_extension.stage4 import extract_document
from molscout_extension.stage5 import replace_mapped_dummy,enumerate_verified_rules
from molscout_extension.stage6 import reconcile,parse_bbox,detector_bbox_map
from molscout_extension.stage7 import evaluate_paper_overlap,verified_crop_score
from run_stages4_7 import run


def make_pdf(path):
    import fitz
    doc=fitz.open();page=doc.new_page()
    page.insert_text((80,80),'Compound 12a and R1 = Me')
    page.insert_text((80,110),'Table 1: Compound 12a')
    doc.save(path);doc.close()


def test_extract(tmp_path):
    pdf=tmp_path/'1.pdf';make_pdf(pdf)
    pages,context=extract_document(pdf)
    assert pages[0]['paper_id']=='1'
    assert any(x['compound_suffix']=='12a' for x in context[0]['label_candidates'])
    assert any(x['variable']=='R1' for x in context[0]['rgroup_candidates'])
    assert context[0]['rgroup_candidates'][0]['verified_substitution'] is False


def test_enumeration_valid_and_strict(tmp_path):
    assert replace_mapped_dummy('c1cc([*:1])ccc1',{'1':'N'})=='Nc1ccccc1'
    import pytest
    with pytest.raises(ValueError): replace_mapped_dummy('c1cc([*:1])ccc1',{'1':'invalid!!'})
    with pytest.raises(ValueError): replace_mapped_dummy('c1cc([*:1])ccc1',{'2':'N'})
    csvpath=tmp_path/'rules.csv'
    with csvpath.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['paper_id','source_page','compound_label','scaffold_smiles','substitutions_json','evidence_note','verified_by','verified']);w.writeheader()
        w.writerow(dict(paper_id='1',source_page=1,compound_label='12a',scaffold_smiles='c1cc([*:1])ccc1',substitutions_json='{"1":"N"}',evidence_note='Verified against page',verified_by='Reviewer',verified='false'))
        w.writerow(dict(paper_id='1',source_page=1,compound_label='12b',scaffold_smiles='c1cc([*:1])ccc1',substitutions_json='{"1":"N"}',evidence_note='Verified against page',verified_by='Reviewer',verified='true'))
    results,rejected=enumerate_verified_rules(csvpath)
    assert len(results)==1 and len(rejected)==1


def sample_pred():
    p={'paper_id':'1','page':'1','region_id':'mol_1','crop_path':'crop.png'}
    for name,val in [('molscribe','CCO'),('molnextr','CCO'),('molglyph','CCO'),('decimer','CCN')]:
        p.update({name+'_canonical':val,name+'_raw':val,name+'_valid':'True',name+'_flags':'',name+'_status':'ok'})
    return p


def test_reconcile_primary_and_uncertainty():
    p=sample_pred();mol,reads,counts=reconcile([p],[],[])
    assert mol[0]['agreement_primary']==3 and mol[0]['status']=='consensus_candidate_unverified'
    assert mol[0]['compound_label']=='' and mol[0]['ground_truth_verified'] is False
    assert len(reads)==4
    p['molglyph_flags']='wildcard'
    mol,reads,counts=reconcile([p],[],[])
    assert mol[0]['agreement_primary']==2 and mol[0]['status']=='needs_review_two_reader_agreement'


def test_paper_level_and_crop_not_fabricated():
    p=sample_pred(); ref=[dict(paper_id='1',reference_smiles='CCO'),dict(paper_id='1',reference_smiles='CCN')]
    _,overall=evaluate_paper_overlap([p],ref)
    assert next(r for r in overall if r['reader']=='molscribe' and r['mode']=='strict')['paper_level_overlap']==1
    assert not any('accuracy' in x for x in overall[0])
    assert verified_crop_score([p],[dict(paper_id='1',page=1,region_id='mol_1',reference_smiles='CCO',reviewer_verified='false')])[0]['verified_crop_count']==0


def test_bbox_parsing():
    assert parse_bbox('[1,2,3,4]')==[1.,2.,3.,4.]
    assert parse_bbox('') is None
    rows=[{'document':'1.pdf','page':'1','molecule_id':'mol_1','bbox_xyxy_pdf_points':'[1,2,3,4]'}]
    assert detector_bbox_map(rows)[('1','1','mol_1')]==[1.,2.,3.,4.]


def test_e2e_synthetic(tmp_path):
    pdfdir=tmp_path/'pdfs';pdfdir.mkdir();make_pdf(pdfdir/'1.pdf')
    path=tmp_path/'pred.csv';pred=sample_pred()
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=pred);w.writeheader();w.writerow(pred)
    gt=tmp_path/'gt.csv'
    with gt.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['paper_id','reference_smiles']);w.writeheader();w.writerow({'paper_id':1,'reference_smiles':'CCO'})
    out=tmp_path/'out';summary=run(pdfdir,path,out,gt,expect_papers=1)
    assert summary['source_pdfs']==1 and summary['reader_records']==4
    assert len((out/'reads.jsonl').read_text().splitlines())==4
    assert (out/'context.jsonl').exists() and (out/'stage7_overall.csv').exists()


def test_claude_triage_injectable():
    from claude_triage import triage
    m={'paper_id':'1','page':'1','region_id':'r1','status':'abstain_or_review',
       'agreement_primary':0,'smiles':'', 'nearby_unverified_label_candidates':'[]'}
    def fake(prompt):
        assert 'Do not generate' in prompt
        return '{"action":"request_context","reason":"Text table needs a human review"}'
    result=triage([m],[],fake,limit=2)
    assert result[0]['agent_action']=='request_context' and not result[0]['human_verified']
