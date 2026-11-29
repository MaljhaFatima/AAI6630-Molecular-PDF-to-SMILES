"""MolScout / AAI6630: explicit CLI orchestration of EXISTING tested modules.

Commands do not infer successful model installation, and they do not count
human-assisted structures as automatic predictions. Never modifies the input
PDFs, the original saved prediction CSVs, or the reference labels.

Examples:
  python run_integrated.py --step manifest --base saved/ALL_PDFS_predictions.csv --out-root OUTPUT
  python run_integrated.py --step pdf --pdf-dir PDFS --out-root NEW_OUTPUT
  python run_integrated.py --step readers --base CSV --out-root OUTPUT --setup-readers
  python run_integrated.py --step stages4_7 --pdf-dir PDFS --predictions CSV --base BASE --out-root OUTPUT
  python run_integrated.py --step evaluate --predictions CSV --references GT --out-root OUTPUT

For new-pdf all-in-one: --step all --pdf-dir PDFS --out-root NEW_OUTPUT
  --setup-readers --references GT.csv (optional)

For existing successful runs: --step all --base SAVED_DECIMER_CSV
  --predictions SAVED_FOUR_READER_CSV --pdf-dir PDFS
  --out-root NEW_OUTPUT --references GT.csv

The 'all' option reuses supplied outputs and does NOT force inference.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as fh:
        for block in iter(lambda:fh.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def need(path:Path|None,description:str)->Path:
    if path is None or not path.is_file():
        raise FileNotFoundError(f"{description} not found: {path}")
    return path.resolve()

def cmd_run(args:list[str],log:Path)->None:
    log.parent.mkdir(parents=True,exist_ok=True)
    print('$ '+' '.join(map(str,args)),flush=True)
    print('log:',log,flush=True)
    with log.open('w',encoding='utf-8') as fh:
        with subprocess.Popen(list(map(str,args)),cwd=ROOT,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1) as process:
            for line in process.stdout:
                print(line,end='',flush=True);fh.write(line);fh.flush()
            rc=process.wait()
    if rc:
        raise RuntimeError(f'Command exited {rc}. Inspect full log: {log}')

def manifest(base:Path,out:Path,expected:int|None=None)->Path:
    base=need(base,'DECIMER output (input to manifest)')
    manifest_csv=out/'four_reader_integration'/'crops_manifest.csv'
    cli=[sys.executable,str(ROOT/'four_readers'/'manifest.py'),
         '--base',str(base),'--output',str(manifest_csv)]
    if expected is not None:cli+=['--expected',str(expected)]
    cmd_run(cli,out/'logs'/'manifest.log')
    import csv
    with manifest_csv.open(encoding='utf-8-sig',newline='') as fh:
        rows=list(csv.DictReader(fh))
    input_pdf_dir=out/'pdf_input'  # provenance is separate from actual PDFs
    info={
      'created_utc':datetime.now(timezone.utc).isoformat(),
      'manifest_count':len(rows),'baseline_source':str(base),'baseline_sha256':sha256(base),
      'manifest_sha256':sha256(manifest_csv),
      'generator':'four_readers/manifest.py',
      'manifest_generator_sha256':sha256(ROOT/'four_readers'/'manifest.py'),
      'source_crops_existing':all(Path(r['crop_path']).exists() for r in rows),
      'detection_origin':'pdf_pipeline/run_staged_pipeline.py if run fresh; otherwise existing saved DECIMER crops',
      'note':'Manifest is an index over cropped images, not a new detector run.'
    }
    (out/'provenance').mkdir(parents=True,exist_ok=True)
    (out/'provenance'/'crop_manifest_provenance.json').write_text(json.dumps(info,indent=2))
    return manifest_csv

def pdf_run(pdfdir:Path,out:Path,dpi:int,confidence:float)->Path:
    if not pdfdir.is_dir() or not list(pdfdir.glob('*.pdf')):
        raise FileNotFoundError(f'No PDFs found in {pdfdir}')
    pdfout=out/'decimer_pdf'
    base=pdfout/'ALL_PDFS_predictions.csv'
    if base.exists():
        print('REUSE existing baseline, no PDF model rerun:',base,flush=True)
        return base
    cmd_run([sys.executable,'-u',str(ROOT/'pdf_pipeline'/'run_staged_pipeline.py'),
             '--input',str(pdfdir),'--output',str(pdfout),
             '--backend','decimer','--dpi',str(dpi),'--conf',str(confidence)],
            out/'logs'/'pdf_to_decimer.log')
    return need(base,'Completed staged PDF->DECIMER CSV')

def readers_run(base:Path,out:Path,runtime:Path,setup:bool,device:str,expected:int|None)->Path:
    preds=out/'four_reader_integration'/'merged'/'four_reader_predictions.csv'
    if preds.exists():
        print('REUSE existing merged reader output:',preds)
        return preds
    cli=[sys.executable,'-u',str(ROOT/'four_readers'/'run.py'),
         '--base',str(need(base,'Saved DECIMER CSV')),
         '--out',str(out/'four_reader_integration'),
         '--runtime',str(runtime),'--device',device]
    if setup:cli.append('--setup')
    if expected is not None:cli+=['--expected',str(expected)]
    cmd_run(cli,out/'logs'/'four_reader_run.log')
    return need(preds,'four-reader merged CSV')

def stages_run(pdfdir:Path,predictions:Path,base:Path|None,out:Path,references:Path|None)->Path:
    if not pdfdir.is_dir():raise FileNotFoundError('Missing PDF directory '+str(pdfdir))
    need(predictions,'Four-reader merged CSV')
    cli=[sys.executable,'-u',str(ROOT/'stages4_7'/'run_stages4_7.py'),
         '--pdf-dir',str(pdfdir),'--predictions',str(predictions),
         '--out',str(out/'stages4_7')]
    if base:cli+=['--detector-csv',str(need(base,'Saved detection/DECIMER CSV'))]
    if references:cli+=['--ground-truth',str(need(references,'Ground truth CSV'))]
    cmd_run(cli,out/'logs'/'stages4_7.log')
    return need(out/'stages4_7'/'summary.json','Stage 4–7 summary')

def evaluate(predictions:Path,refs:Path,out:Path,assisted:Path|None=None)->Path:
    cli=[sys.executable,'-u',str(ROOT/'evaluation'/'evaluate_molscout_paper_level.py'),
         '--predictions',str(need(predictions,'Reader predictions CSV')),
         '--references',str(need(refs,'Reference SMILES CSV')),
         '--out',str(out/'evaluation')]
    if assisted:cli+=['--source',str(need(assisted,'Separately labeled assisted enumeration CSV'))]
    cmd_run(cli,out/'logs'/'evaluation.log')
    return need(out/'evaluation'/'micro_scores.csv','Evaluation scorecard')

def main(argv:list[str]|None=None)->int:
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--step',choices=['pdf','manifest','readers','stages4_7','evaluate','all'],required=True)
    p.add_argument('--pdf-dir',type=Path)
    p.add_argument('--base',type=Path,help='Existing ALL_PDFS_predictions.csv; skips detection when --step all')
    p.add_argument('--predictions',type=Path,help='Existing four_reader_predictions.csv; skips readers in --step all')
    p.add_argument('--references',type=Path)
    p.add_argument('--source-assisted',type=Path,help='Optional assisted (separately scored, never automated)')
    p.add_argument('--out-root',type=Path,required=True)
    p.add_argument('--runtime',type=Path,default=Path('/content/AAI6630_four_reader_runtime'))
    p.add_argument('--setup-readers',action='store_true')
    p.add_argument('--device',choices=['auto','cuda','cpu'],default='auto')
    p.add_argument('--expected-crops',type=int,default=None)
    p.add_argument('--dpi',type=int,default=180)
    p.add_argument('--confidence',type=float,default=.5)
    a=p.parse_args(argv)
    out=a.out_root.expanduser().resolve();out.mkdir(parents=True,exist_ok=True)
    pdfdir=a.pdf_dir.expanduser().resolve() if a.pdf_dir else None
    base=a.base.expanduser().resolve() if a.base else None
    pred=a.predictions.expanduser().resolve() if a.predictions else None
    refs=a.references.expanduser().resolve() if a.references else None
    if a.step in ('pdf','all') and base is None:
        if pdfdir is None:p.error('--pdf-dir required when PDF detection is not supplied')
        base=pdf_run(pdfdir,out,a.dpi,a.confidence)
    if a.step in ('manifest','readers','stages4_7','all') and base is None:
        candidate=out/'decimer_pdf'/'ALL_PDFS_predictions.csv'
        if candidate.is_file():base=candidate
    if a.step in ('manifest','all'):
        if base is None:p.error('Supply --base to build manifest, or select a fresh PDF run')
        manifest(base,out,a.expected_crops)
    if a.step in ('readers','all') and pred is None:
        if base is None:p.error('--base required to run readers')
        pred=readers_run(base,out,a.runtime,a.setup_readers,a.device,a.expected_crops)
    if a.step in ('stages4_7','all'):
        if pdfdir is None:p.error('--pdf-dir is required for text and table extraction')
        pred=pred or out/'four_reader_integration'/'merged'/'four_reader_predictions.csv'
        stages_run(pdfdir,pred,base,out,refs)
    if a.step in ('evaluate','all'):
        if refs is None:
            if a.step=='evaluate':p.error('--references required for evaluation')
            print('SKIP evaluation: no reference file supplied (cannot claim accuracy)')
        else:
            pred=pred or out/'four_reader_integration'/'merged'/'four_reader_predictions.csv'
            evaluate(pred,refs,out,a.source_assisted)
    print('Completed:',a.step,'Outputs:',out)
    return 0

if __name__=='__main__':sys.exit(main())
