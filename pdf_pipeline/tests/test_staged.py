"""Test two-stage contract without importing large pretrained models."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest

from ocsr_pipeline import pdf_output_name, run_one_pdf
from prepare_detections import render_and_detect
from render_pdf_pages import render_all
from run_staged_pipeline import make_commands, run_logged


class FakeTensor:
    def __init__(self, v): self.v=v
    def tolist(self): return self.v
    def item(self): return self.v

class FakeBox:
    def __init__(self):
        self.xyxy=[FakeTensor([10., 10., 130., 100.])]
        self.conf=[FakeTensor(.9)]

class FakeResult:
    boxes=[FakeBox()]

class FakeDetector:
    def predict(self, *args, **kwargs): return [FakeResult()]

class FakeRecognizer:
    models=['decimer']
    def predict(self, image, model): return 'CCO'

class TestStaged(unittest.TestCase):
    @staticmethod
    def create_pdf(pdf: Path, pages: int):
        from reportlab.pdfgen import canvas
        c = canvas.Canvas(str(pdf), pagesize=(250,200))
        for i in range(pages):
            c.drawString(20, 100, f'Example {i + 1}')
            c.showPage()
        c.save()

    def test_split_stage_processes_every_pdf_and_page(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            inp=root/'pdfs';inp.mkdir()
            self.create_pdf(inp/'one.pdf',2)
            self.create_pdf(inp/'two.pdf',1)
            out=root/'results'
            pdfs=sorted(inp.glob('*.pdf'))
            render_summary=render_all(pdfs,inp,out,dpi=90)
            self.assertEqual(render_summary['pages_rendered_now'],3)
            summary=render_and_detect(pdfs,inp,out,detector=FakeDetector(),dpi=90,confidence=.5)
            self.assertEqual(summary['pages_detected_now'],3)
            self.assertEqual(summary['failures'],0)
            cfg=dict(backend='decimer',dpi=90,conf=.5,padding=2,
                     min_confidence_for_auto_accept=.7,claude_model='',agent_all=False,
                     detector_weights='',detector_format='pt',overwrite=False,
                     retry_errors=False,precomputed_detections=True)
            for pdf in pdfs:
                run_one_pdf(pdf,out,None,FakeRecognizer(),config=cfg,input_root=inp)
            for pdf in pdfs:
                folder=out/pdf_output_name(pdf,inp)
                rows=json.loads((folder/'predictions.json').read_text())
                self.assertEqual(len(rows),2 if pdf.stem=='one' else 1)
                self.assertTrue(all(r['decimer_valid'] for r in rows))
            summary2=render_and_detect(pdfs,inp,out,detector=FakeDetector(),dpi=90,confidence=.5)
            self.assertEqual(summary2['pages_reused'],3)
            self.assertEqual(summary2['pages_detected_now'],0)

    def test_missing_detections_fail_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            pdf=root/'sample.pdf'; self.create_pdf(pdf, 1)
            cfg=dict(backend='decimer',dpi=90,conf=.5,padding=2,
                     min_confidence_for_auto_accept=.7,claude_model='',agent_all=False,
                     detector_weights='',detector_format='pt',overwrite=False,
                     retry_errors=False,precomputed_detections=True)
            with self.assertRaises(FileNotFoundError):
                run_one_pdf(pdf,root/'output',None,FakeRecognizer(),config=cfg,input_root=None)

    def test_orchestrator_does_not_load_two_models_in_one_process(self):
        args=argparse.Namespace(input='/data/pdfs',output='/data/out',recursive=True,
            backend='decimer',dpi=180,conf=.5,padding=9,
            detector_format='pt',detector_weights='',molscribe_checkpoint='',
            claude_model='',retry_errors=False)
        render,detector,recognizer=make_commands(args,Path('/project'),'/usr/bin/python3')
        self.assertIn('render_pdf_pages.py',render[4])
        self.assertIn('prepare_detections.py',detector[4])
        self.assertIn('ocsr_pipeline.py',recognizer[4])
        self.assertIn('--precomputed-detections',recognizer)
        self.assertNotIn('--precomputed-detections',detector)
        self.assertIn('--backend',recognizer)
        self.assertNotIn('--backend',detector)


if __name__ == '__main__': unittest.main()
