"""One command to reuse validated PDF crops and run 4 OCSR readers.

Optionally create environments, process all crops with three new models, then
join them with saved DECIMER results. True failures are surfaced with log paths.
The base CSV is the REAL saved PDF->DECIMER output, not a synthetic data file.
"""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from manifest import create_manifest
from merge import merge

ROOT = Path(__file__).resolve().parent
MODELS=("molscribe","molnextr","molglyph")

def stream(command, logfile, env=None):
    logfile.parent.mkdir(parents=True,exist_ok=True)
    print("\n$",' '.join(map(str,command)),flush=True)
    print("log:",logfile,flush=True)
    with logfile.open('a',encoding='utf-8') as log:
        with subprocess.Popen(list(map(str,command)),cwd=ROOT,env=env,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,errors='replace',bufsize=1) as process:
            for line in process.stdout:
                print(line,end='',flush=True)
                log.write(line);log.flush()
            returncode=process.wait()
    if returncode:
        raise RuntimeError(f"Command exited {returncode}; see {logfile}")

def choose_device(choice):
    if choice!='auto':return choice
    try:
        p=subprocess.run(['nvidia-smi','-L'],capture_output=True,text=True)
        return 'cuda' if p.returncode==0 and p.stdout.strip() else 'cpu'
    except FileNotFoundError:return 'cpu'

def execute(base:Path,out:Path,runtime:Path,models,*,setup=False,device='auto',checkpoint=None,expected=None,retry_errors=False):
    if not base.is_file():raise FileNotFoundError(f"Missing saved DECIMER CSV: {base}")
    out.mkdir(parents=True,exist_ok=True)
    manifest=out/'crops_manifest.csv'
    rows=create_manifest(base,manifest,expect=expected)
    n=len(rows)
    errs=[]
    # Do not let one problematic installation block the two already-ready readers.
    if setup:
        for name in models:
            try:
                stream([sys.executable,'-u',ROOT/'bootstrap.py','--work',runtime,
                        '--models',name],out/f'INSTALL_{name}.log')
            except Exception as exc:
                errs.append(f'{name} setup: {exc}')
                print('SETUP FAILED:',errs[-1],flush=True)
    device=choose_device(device)
    print(f"\n{n} existing crops, execution device={device}. No PDF detection or DECIMER rerun.",flush=True)
    for name in models:
        py=runtime/'venvs'/name/'bin'/'python'
        if not py.is_file():
            errs.append(f"{name}: environment missing: {py}")
            continue
        output=out/f'{name}_{n}.csv'
        env=os.environ.copy()
        env.update(MPLBACKEND='Agg', MPLCONFIGDIR=f'/tmp/ocsr_mpl_{name}',
                   PYTHONUNBUFFERED='1',PYTHONFAULTHANDLER='1',
                   NUMEXPR_MAX_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
        cmd=[py,'-u',ROOT/'worker.py','--manifest',manifest,'--output',output,
             '--model',name,'--device',device]
        if name=='molnextr': cmd.append('--pad-square')
        if name=='molglyph':
            cmd.extend(['--biominer-root',runtime/'sources'/'BioMiner'])
            if checkpoint:cmd.extend(['--checkpoint',checkpoint])
        if retry_errors:cmd.append('--retry-errors')
        try:
            stream(cmd,out/f'{name}.log',env)
        except Exception as exc:
            errs.append(f'{name}: {exc}')
            print('FAILED:',errs[-1],flush=True)
    paths={name:out/f'{name}_{n}.csv' for name in MODELS}
    if errs:
        (out/'failures.json').write_text(json.dumps(errs,indent=2))
    if all(path.is_file() for path in paths.values()) and not errs:
        summary=merge(manifest,base,paths,out/'merged')
        print('\nMERGED:',out/'merged'/'four_reader_predictions.csv')
        print(json.dumps(summary,indent=2))
        return 0
    print('\nCannot claim completed four-reader results. Model errors:',errs,flush=True)
    print('Available partial prediction CSVs:',[str(p) for p in paths.values() if p.exists()],flush=True)
    return 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--out',type=Path)
    p.add_argument('--runtime',type=Path,default=Path('/content/AAI6630_four_reader_runtime'))
    p.add_argument('--setup',action='store_true')
    p.add_argument('--expected',type=int,default=None)
    p.add_argument('--device',choices=['auto','cpu','cuda'],default='auto')
    p.add_argument('--models',nargs='+',choices=MODELS,default=list(MODELS))
    p.add_argument('--molglyph-checkpoint',type=Path)
    p.add_argument('--retry-errors',action='store_true')
    a=p.parse_args()
    result=execute(a.base,a.out or a.base.parent/'four_reader_integration',a.runtime,
        a.models,setup=a.setup,device=a.device,checkpoint=a.molglyph_checkpoint,
        expected=a.expected,retry_errors=a.retry_errors)
    sys.exit(result)
if __name__=='__main__':main()
