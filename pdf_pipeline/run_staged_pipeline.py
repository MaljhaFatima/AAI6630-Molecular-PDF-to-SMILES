"""Run all PDFs in three independent processes to isolate native libraries.

Stage 0: PyMuPDF PDF-page renderer. Stage 1: PyTorch/Ultralytics molecule
Detector. Stage 2: TensorFlow/DECIMER molecule recognizer, RDKit, CSV/JSON.
Each stage is run to completion before the next starts. The user invokes ONE command.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import os
from pathlib import Path
import subprocess
import sys


def run_logged(command: list[str], output: Path, log_name: str, env: dict) -> int:
    log_path = output / log_name
    print(f'\nLog: {log_path}', flush=True)
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, env=env, cwd=str(Path(__file__).parent),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors='replace', bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            print(line, end='', flush=True)
            log.write(line)
            log.flush()
        return_code = process.wait()
    print(f'Exit code: {return_code}', flush=True)
    return return_code


def make_commands(args: argparse.Namespace, script_dir: Path, python: str) -> tuple[list[str], list[str], list[str]]:
    common = ['--input', str(Path(args.input).expanduser().resolve()),
              '--output', str(Path(args.output).expanduser().resolve())]
    if args.recursive:
        common.append('--recursive')
    render_cmd = [python, '-u', '-X', 'faulthandler',
                  str(script_dir / 'render_pdf_pages.py'), *common,
                  '--dpi', str(args.dpi)]
    detector_cmd = [python, '-u', '-X', 'faulthandler',
                    str(script_dir / 'prepare_detections.py'),
                    *common, '--dpi', str(args.dpi), '--conf', str(args.conf),
                    '--detector-format', args.detector_format]
    if args.detector_weights:
        detector_cmd.extend(['--detector-weights', args.detector_weights])
    read_cmd = [python, '-u', '-X', 'faulthandler',
                str(script_dir / 'ocsr_pipeline.py'),
                *common, '--backend', args.backend,
                '--precomputed-detections', '--dpi', str(args.dpi),
                '--conf', str(args.conf), '--padding', str(args.padding)]
    if args.detector_weights:
        read_cmd.extend(['--detector-weights', args.detector_weights])
    if args.detector_format:
        read_cmd.extend(['--detector-format', args.detector_format])
    if args.molscribe_checkpoint:
        read_cmd.extend(['--molscribe-checkpoint', args.molscribe_checkpoint])
    if args.claude_model:
        read_cmd.extend(['--claude-model', args.claude_model])
    if args.retry_errors:
        read_cmd.append('--retry-errors')
    return render_cmd, detector_cmd, read_cmd


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description='Three-process batch PDF -> SMILES, all pages')
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--recursive', action='store_true')
    p.add_argument('--backend', choices=['decimer', 'molscribe'], default='decimer',
                   help='Use one model per process. Both simultaneously is intentionally disabled.')
    p.add_argument('--dpi', type=int, default=180)
    p.add_argument('--conf', type=float, default=0.5)
    p.add_argument('--padding', type=int, default=9)
    p.add_argument('--detector-weights', default='')
    p.add_argument('--detector-format', choices=['pt','onnx'], default='pt')
    p.add_argument('--molscribe-checkpoint', default='')
    p.add_argument('--claude-model', default='')
    p.add_argument('--retry-errors', action='store_true')
    args = p.parse_args(argv)
    out = Path(args.output).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    script_dir = Path(__file__).parent.resolve()
    render_cmd, detector_cmd, read_cmd = make_commands(args, script_dir, sys.executable)

    env = os.environ.copy()
    env.update({
        'PYTHONUNBUFFERED':'1', 'PYTHONFAULTHANDLER':'1',
        'OMP_NUM_THREADS':'2', 'MKL_NUM_THREADS':'2',
        'OPENBLAS_NUM_THREADS':'2', 'NUMEXPR_MAX_THREADS':'2',
        'TF_NUM_INTRAOP_THREADS':'2', 'TF_NUM_INTEROP_THREADS':'1',
    })
    print('=== STAGE 0 / 2: Render ALL PDFs as page images (no ML frameworks) ===', flush=True)
    print('Python executable:', sys.executable, flush=True)
    for pkg in ('torch', 'torchvision', 'triton', 'tensorflow', 'decimer', 'ultralytics', 'pymupdf'):
        try:
            print(f'  {pkg}: {importlib.metadata.version(pkg)}', flush=True)
        except importlib.metadata.PackageNotFoundError:
            print(f'  {pkg}: not installed', flush=True)
    render_status = run_logged(render_cmd, out, 'STAGE0_render.log', env)
    if render_status:
        print('PDF rendering failed; inspect STAGE0_render.log. No model inference started.', flush=True)
        return render_status if render_status > 0 else 1

    print('\n=== STAGE 1 / 2: Detect molecular regions (PyTorch only) ===', flush=True)
    detector_status = run_logged(detector_cmd, out, 'STAGE1_detector.log', env)
    if detector_status:
        print('Detection failed. Recognition was NOT run on incomplete boxes.', flush=True)
        print('Inspect STAGE1_detector.log. A native PyTorch/Triton fault may need a corrected runtime.', flush=True)
        return detector_status if detector_status > 0 else 1

    # Rendering and detection processes have both terminated before DECIMER.
    print('\n=== STAGE 2 / 2: Recognize ALL saved crops and export results ===', flush=True)
    reader_status = run_logged(read_cmd, out, 'STAGE2_recognition.log', env)
    if reader_status:
        print('Recognition failed; inspect STAGE2_recognition.log.', flush=True)
        return reader_status if reader_status > 0 else 1

    print('\nCOMPLETE: all PDFs processed; results:', out / 'ALL_PDFS_predictions.csv', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
