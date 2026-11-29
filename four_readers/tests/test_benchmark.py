import csv
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from benchmark import evaluate


def make_csv(path, rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def test_benchmark_exact_smiles(tmp_path):
    gt=tmp_path/'references.csv'
    pred=tmp_path/'predictions.csv'
    output=tmp_path/'scores.json'
    make_csv(gt,[{'paper_id':'1','page':'2','region_id':'x','reference_smiles':'CCO'}])
    make_csv(pred,[{'paper_id':'1','page':'2','region_id':'x','decimer_raw':'CCO','molscribe_raw':'OCC','molglyph_raw':'C','molnextr_raw':''}])
    result=evaluate(pred,gt,output)
    assert result['reference_count']==1
    assert result['models']['molscribe']['exact_matches']==1
    assert result['models']['molglyph']['exact_matches']==0
    assert result['models']['molnextr']['valid_count']==0
    assert output.exists()


def test_benchmark_missing_ground_truth_refused(tmp_path):
    gt=tmp_path/'references.csv'
    pred=tmp_path/'predictions.csv'
    make_csv(gt,[{'paper_id':'1','page':'2','region_id':'x','reference_smiles':'CCO'}])
    make_csv(pred,[{'paper_id':'2','page':'2','region_id':'x','decimer_raw':'CCO','molscribe_raw':'CCO','molglyph_raw':'CCO','molnextr_raw':'CCO'}])
    import pytest
    with pytest.raises(ValueError,match='unmatched ground truth'):
        evaluate(pred,gt,tmp_path/'scores.json')


def test_runner_backend_environment(monkeypatch,tmp_path):
    import run
    called=[]
    def fake_stream(command,logfile,env=None):
        called.append((command,logfile,env))
    monkeypatch.setattr(run,'stream',fake_stream)
    monkeypatch.setattr(run,'choose_device',lambda choice:'cpu')
    repo=tmp_path/'runtime'
    for model in ['molscribe','molnextr','molglyph']:
        py=repo/'venvs'/model/'bin'/'python';py.parent.mkdir(parents=True);py.write_text('')
    (repo/'sources'/'BioMiner').mkdir(parents=True)
    base=tmp_path/'ALL_PDFS_predictions.csv'
    crop=tmp_path/'1_abc'/'crops'/'image.png';crop.parent.mkdir(parents=True);crop.write_bytes(b'not-a-real-image')
    make_csv(base,[{'document':'1.pdf','page':'1','molecule_id':'a','crop_path':'crops/image.png','decimer_smiles':'CCO'}])
    # test only the command-building path, never falsely produce outputs
    status=run.execute(base,tmp_path/'out',repo,['molscribe','molnextr','molglyph'],device='cpu',expected=1)
    assert status==1  # no worker outputs => no fake successful merge
    assert len(called)==3
    assert all(env['MPLBACKEND']=='Agg' for _,_,env in called)
