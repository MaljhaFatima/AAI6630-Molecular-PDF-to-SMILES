"""Stage 0: render every page with PyMuPDF, without loading ML frameworks."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
from ocsr_pipeline import atomic_json, discover_pdfs, file_sha256, pdf_output_name


def render_all(pdfs: list[Path], input_path: Path, output: Path, *, dpi: int) -> dict:
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    if not 72 <= dpi <= 600:
        raise ValueError('DPI must be between 72 and 600')
    total_pages=0
    saved=0
    reused=0
    errors=[]
    for i,pdf in enumerate(pdfs,1):
        folder=output / pdf_output_name(pdf, input_path if input_path.is_dir() else None)
        pages=folder/'pages';pages.mkdir(parents=True,exist_ok=True)
        manifest=folder/'render_stage_manifest.json'
        print(f'[{i}/{len(pdfs)}] RENDER: {pdf.name}',flush=True)
        try:
            pdf_sha=file_sha256(pdf)
            if manifest.exists():
                old=__import__('json').loads(manifest.read_text())
                if old.get('dpi')!=dpi or old.get('pdf_sha256')!=pdf_sha:
                    raise ValueError('Render settings or PDF content changed. Use a NEW output folder.')
            with fitz.open(str(pdf)) as doc:
                for n in range(len(doc)):
                    total_pages+=1
                    page_path=pages/f'page_{n+1:04d}.png'
                    if page_path.is_file():
                        reused+=1
                        continue
                    pix=doc[n].get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),alpha=False)
                    pix.save(str(page_path))
                    saved+=1
                atomic_json(manifest,{'document':pdf.name,'pdf_sha256':pdf_sha,
                                      'dpi':dpi,'pages_total':len(doc)})
        except Exception as exc:
            errors.append({'pdf':str(pdf),'error':f'{type(exc).__name__}: {exc}'})
            print(f'  RENDER ERROR: {exc}',flush=True)
    result={'pdfs_requested':len(pdfs),'pages_seen':total_pages,
            'pages_rendered_now':saved,'pages_reused':reused,'failures':len(errors)}
    atomic_json(output/'render_stage_summary.json',result)
    atomic_json(output/'render_stage_errors.json',errors)
    print('RENDER STAGE SUMMARY:',result,flush=True)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description='Render ALL scientific PDF pages with no torch/tensorflow')
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--recursive',action='store_true');p.add_argument('--dpi',type=int,default=180)
    args=p.parse_args(argv)
    inp=Path(args.input).expanduser().resolve();out=Path(args.output).expanduser().resolve()
    pdfs=discover_pdfs(inp,args.recursive)
    if not pdfs: p.error('No PDFs found')
    if inp.is_dir() and (inp==out or inp in out.parents): p.error('Keep output outside input folder')
    out.mkdir(parents=True,exist_ok=True)
    r=render_all(pdfs,inp,out,dpi=args.dpi)
    return 1 if r['failures'] else 0

if __name__=='__main__': sys.exit(main())
