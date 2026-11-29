"""Stage 1: detect candidate molecules on already-rendered PNGs (PyTorch only).

Never imports PyMuPDF or TensorFlow. Rendered page PNGs come from
render_pdf_pages.py. Detection JSONs are consumed by ocsr_pipeline.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ocsr_pipeline import (atomic_json, detector_boxes, discover_pdfs,
                           load_detector, pdf_output_name)


def render_and_detect(
    pdfs: list[Path], input_path: Path, output: Path, *,
    detector: Any, dpi: int, confidence: float,
) -> dict:
    if not 72 <= dpi <= 600:
        raise ValueError("dpi must be between 72 and 600")
    if not 0 < confidence <= 1:
        raise ValueError("confidence must be in (0,1]")

    failures: list[dict] = []
    written = 0
    reused = 0
    total_pages = 0
    for number, pdf in enumerate(pdfs, 1):
        folder = output / pdf_output_name(pdf, input_path if input_path.is_dir() else None)
        pages = folder / 'pages'
        detections = folder / 'page_detections'
        pages.mkdir(parents=True, exist_ok=True)
        detections.mkdir(parents=True, exist_ok=True)
        print(f"[{number}/{len(pdfs)}] DETECT all pages in {pdf.name}", flush=True)
        try:
            render_manifest = folder / 'render_stage_manifest.json'
            if not render_manifest.exists():
                raise FileNotFoundError(
                    f"Missing {render_manifest}; render stage must succeed first")
            metadata = json.loads(render_manifest.read_text())
            if metadata['dpi'] != dpi:
                raise ValueError('Detector DPI differs from rendered-page DPI')
            pages_total = int(metadata['pages_total'])
            for page_idx in range(pages_total):
                    total_pages += 1
                    page_num = page_idx + 1
                    out_json = detections / f'page_{page_num:04d}.json'
                    out_png = pages / f'page_{page_num:04d}.png'
                    if out_json.is_file() and out_png.is_file():
                        try:
                            existing = json.loads(out_json.read_text(encoding='utf-8'))
                            if isinstance(existing, list):
                                reused += 1
                                continue
                        except (OSError, ValueError):
                            pass
                    try:
                        if not out_png.is_file():
                            raise FileNotFoundError(
                                f'Missing rendered page {out_png}; stage 0 must finish')
                        print(f'    Detector inference: page {page_num}/{pages_total}', flush=True)
                        found = detector_boxes(detector, out_png, confidence)
                        atomic_json(out_json, [
                            {'bbox': bbox, 'confidence': round(float(score), 6)}
                            for bbox, score in found
                        ])
                        written += 1
                        print(f'    Saved {len(found)} candidate boxes', flush=True)
                    except Exception as exc:
                        failures.append({'pdf': str(pdf), 'page': page_num,
                                         'error': f'{type(exc).__name__}: {exc}'})
                        print(f'    ERROR: {exc}', flush=True)
        except Exception as exc:
            failures.append({'pdf': str(pdf), 'page': None,
                             'error': f'{type(exc).__name__}: {exc}'})
            print(f'    PDF ERROR: {exc}', flush=True)

    summary = {'pdfs_requested': len(pdfs), 'pages_seen': total_pages,
               'pages_detected_now': written, 'pages_reused': reused,
               'failures': len(failures)}
    atomic_json(output / 'detection_stage_summary.json', summary)
    atomic_json(output / 'detection_stage_errors.json', failures)
    print(f'DETECTION STAGE SUMMARY: {summary}', flush=True)
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description='Stage 1: all-PDF molecule detection, no TensorFlow')
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--recursive', action='store_true')
    p.add_argument('--dpi', type=int, default=180)
    p.add_argument('--conf', type=float, default=0.5)
    p.add_argument('--detector-weights', default='')
    p.add_argument('--detector-format', choices=['pt','onnx'], default='pt')
    args = p.parse_args(argv)
    inp = Path(args.input).expanduser().resolve()
    root = Path(args.output).expanduser().resolve()
    files = discover_pdfs(inp, args.recursive)
    if not files:
        p.error('No PDFs found in input directory')
    if inp.is_dir() and (root == inp or inp in root.parents):
        p.error('Output directory must not be nested inside input directory')
    root.mkdir(parents=True, exist_ok=True)
    print('STAGE 1: Import and initialize PyTorch detector (no PyMuPDF or TensorFlow)', flush=True)
    detector = load_detector(args.detector_weights, args.detector_format)
    print('STAGE 1: Detector initialized', flush=True)
    summary = render_and_detect(files, inp, root, detector=detector,
                                dpi=args.dpi, confidence=args.conf)
    return 1 if summary['failures'] else 0


if __name__ == '__main__':
    sys.exit(main())
