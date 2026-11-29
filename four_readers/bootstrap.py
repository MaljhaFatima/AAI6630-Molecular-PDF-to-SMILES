"""Create independent, resumable environments for the three pretrained readers.

MolGlyph dependencies intentionally mirror BioMiner's model stack. Old OpenNMT-py
pins an incompatible PyTorch requirement, so install it without modifying the
already configured PyTorch 2.6 stack. This is a compatibility attempt, NOT a
claim that all released checkpoint/OS combinations work without adjustment.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import subprocess
import sys

REPO = "https://github.com/jiaxianyan/BioMiner.git"
MODELS = ("molscribe", "molnextr", "molglyph")

def call(cmd, *, cwd=None):
    print("$", " ".join(map(str,cmd)), flush=True)
    subprocess.run(list(map(str,cmd)),cwd=cwd,check=True)

def install(work:Path, models:list[str]):
    work.mkdir(parents=True,exist_ok=True)
    # uv is used for independent Python 3.10 runtimes, not imported by model workers.
    try:
        import uv
    except ImportError:
        call([sys.executable,"-m","pip","install","uv"])
    uv = [sys.executable,"-m","uv"]
    call([*uv,"python","install","3.10"])
    for name in models:
        if name not in MODELS: raise ValueError(f"Unknown model: {name}")
        venv = work/"venvs"/name
        py=venv/"bin"/"python"
        if not py.exists(): call([*uv,"venv","--python","3.10",str(venv)])
        marker=venv/".installation_complete"
        if marker.exists():
            print(f"{name}: existing environment retained",flush=True)
            continue
        if name == "molscribe":
            call([*uv,"pip","install","--python",py,"MolScribe==1.1.1","rdkit","pandas","huggingface_hub<1","pillow"])
        elif name == "molnextr":
            call([*uv,"pip","install","--python",py,"git+https://github.com/CYF2000127/MolNexTR.git","rdkit","pandas","pillow"])
        else:
            # Do not install standalone MolScribe: it pins an incompatible timm.
            packages=["torch==2.6.0","torchvision==0.21.0","timm==1.0.13",
                      "numpy==1.26.4","pandas==2.2.3","pillow==10.4.0",
                      "SmilesPE==0.0.3","omegaconf==2.3.0","albumentations==2.0.5",
                      "opencv-python-headless","rdkit","huggingface_hub<1",
                      "sentencepiece","tensorboardX","pyonmttok==1.37.1", "configargparse"]
            call([*uv,"pip","install","--python",py,*packages])
            # Upstream BioMiner pins OpenNMT-py 2.2.0 with torch 2.6.0.
            # Resolving those pins together fails; preserve its working torch stack.
            call([*uv,"pip","install","--python",py,"--no-deps","OpenNMT-py==2.2.0"])
            repo=work/"sources"/"BioMiner"
            if not (repo/"BioMiner").is_dir():
                repo.parent.mkdir(parents=True,exist_ok=True)
                call(["git","clone","--depth","1",REPO,repo])
        marker.write_text('Installed packages. Real inference/weights not yet validated.\n')
        print(f"{name}: dependency installation done",flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--models',nargs='+',choices=MODELS,default=list(MODELS))
    a=p.parse_args()
    install(a.work,a.models)
if __name__ == '__main__': main()
