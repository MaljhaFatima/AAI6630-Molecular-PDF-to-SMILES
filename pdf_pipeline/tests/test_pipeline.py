import json
import tempfile
import unittest
from pathlib import Path

from ocsr_pipeline import (
    normalized_bbox, validate_smiles, discover_pdfs, run_one_pdf, aggregate,
    review_flags, nearby_text, pdf_output_name, claude_decision,
)
from evaluate_detection import iou, score_detections
from evaluate_public_ocsr import score_structure, evaluate_manifest


class FakeTensor:
    def __init__(self, value): self.value = value
    def tolist(self): return self.value
    def item(self): return self.value
class FakeBox:
    def __init__(self, bbox, conf):
        self.xyxy = [FakeTensor(bbox)]
        self.conf = [FakeTensor(conf)]
class FakeResult:
    def __init__(self, boxes): self.boxes = boxes
class FakeDetector:
    def __init__(self): self.calls = 0
    def predict(self, *args, **kwargs):
        self.calls += 1
        return [FakeResult([
            FakeBox([45, 55, 235, 205], .92),
            FakeBox([250, 225, 440, 360], .65),
        ])]
class FakeModels:
    models = ["decimer", "molscribe"]
    def __init__(self): self.calls = 0
    def predict(self, path, model):
        self.calls += 1
        return "CCO" if model == "decimer" else "OCC"


class TestCore(unittest.TestCase):
    def test_bbox(self):
        self.assertEqual(normalized_bbox([-4, 0, 80, 100], 90, 90, 4), [0, 0, 84, 90])
        with self.assertRaises(ValueError): normalized_bbox([50, 50, 20, 20], 100, 100)
    def test_validity(self):
        self.assertEqual(validate_smiles("CCO")["canonical"], "CCO")
        self.assertFalse(validate_smiles("not_smiles")["valid"])
        self.assertIn("disconnected_fragments", validate_smiles("CC.O")["flags"])
        self.assertIn("wildcard_atom", validate_smiles("*CC")["flags"])
    def test_iou(self):
        self.assertAlmostEqual(iou([0, 0, 10, 10], [0, 0, 10, 10]), 1)
        self.assertEqual(iou([0, 0, 3, 3], [5, 5, 7, 7]), 0)
    def test_detection_metrics(self):
        g = [{"document": "d.pdf", "page": 1, "box": [0, 0, 10, 10]}]
        p = [{"document": "d.pdf", "page": 1, "box": [0, 0, 10, 10], "confidence": .92}]
        result = score_detections(g, p)
        self.assertEqual(result["TP"], 1)
        self.assertAlmostEqual(result["AP_at_IoU_0_50"], 1)
    def test_public_metrics(self):
        self.assertTrue(score_structure("OCC", "CCO")["exact_isomeric_canonical_match"])
        self.assertFalse(score_structure("CC", "CCO")["exact_isomeric_canonical_match"])
    def test_claude_agent_mock_json(self):
        from types import SimpleNamespace
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'crop.png'
            Image.new('RGB', (30, 30), 'white').save(path)
            def fake_api(**kwargs):
                self.assertEqual(kwargs['model'], 'fake-claude-model')
                self.assertEqual(kwargs['messages'][0]['content'][0]['type'], 'image')
                return SimpleNamespace(content=[SimpleNamespace(text='{"action":"retry_preprocessing","reason":"blurry"}')])
            result = claude_decision(path, {"review_reasons": ["invalid_smiles"]},
                                     'fake-claude-model', agent=fake_api)
            self.assertEqual(result['action'], 'retry_preprocessing')

    def test_review_flags(self):
        x={"detection_confidence":.91,"decimer_valid":True,"molscribe_valid":True,
           "decimer_canonical":"CCO", "molscribe_canonical":"COC"}
        self.assertIn("model_disagreement", review_flags(x,["decimer","molscribe"],.7))


class TestEndToEndSmoke(unittest.TestCase):
    @staticmethod
    def make_pdf(path, pages):
        from reportlab.pdfgen import canvas
        c=canvas.Canvas(str(path), pagesize=(450,550))
        for n in range(pages):
            c.setFont("Helvetica", 14)
            c.drawString(100,470, f"Synthetic figure on page {n+1}")
            c.rect(100,240,180,120)
            c.showPage()
        c.save()

    def test_all_documents_all_pages_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            pdf_dir=base/'pdfs'; pdf_dir.mkdir()
            self.make_pdf(pdf_dir/'paper_1.pdf', 2)
            self.make_pdf(pdf_dir/'paper_2.pdf', 1)
            detector = FakeDetector()
            models = FakeModels()
            cfg=dict(backend='both', dpi=180, conf=.5, padding=8,
                     min_confidence_for_auto_accept=.7, claude_model='', agent_all=False,
                     detector_weights='', detector_format='pt', overwrite=False, retry_errors=False)
            out=base/'out'
            paths=[]
            for pdf in discover_pdfs(pdf_dir, recursive=True):
                paths.append(run_one_pdf(pdf,out,detector,models,config=cfg,input_root=pdf_dir))
            self.assertEqual(models.calls,12) # 3 pages x 2 molecules x 2 models
            self.assertEqual(detector.calls,3)
            summary=aggregate(out)
            self.assertEqual(summary['detected_crops'],6)
            self.assertEqual(summary['decimer_valid_count'],6)
            self.assertEqual(summary['molscribe_valid_count'],6)
            self.assertTrue((out/'ALL_PDFS_predictions.csv').is_file())
            self.assertTrue((paths[0]/'annotated_pages'/'page_0002.png').is_file())
            self.assertTrue((paths[0]/'crops'/'page_0001_mol_0001.png').is_file())
            rows=json.loads((paths[0]/'predictions.json').read_text())
            self.assertEqual(len(rows),4)
            self.assertTrue(rows[0]['canonical_agreement'])
            self.assertEqual(rows[0]['selected_model'], 'consensus')
            self.assertEqual(rows[0]['selected_smiles'], 'CCO')
            self.assertEqual(rows[0]['bbox_xyxy_pdf_points'][0],14.8)
            self.assertEqual(rows[0]['document'], 'paper_1.pdf')
            # Cached page detections and predictions: no model calls on resume.
            run_one_pdf(pdf_dir/'paper_1.pdf',out,detector,models,config=cfg,input_root=pdf_dir)
            self.assertEqual(models.calls,12)
            self.assertEqual(detector.calls,3)

    def test_public_dataset_full_scoring(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            Image.new('RGB',(100,100),'white').save(root/'molecule.png')
            (root/'manifest.csv').write_text('image_path,smiles,sample_id\nmolecule.png,CCO,example_1\n')
            adapter=FakeModels()
            summary=evaluate_manifest(root/'manifest.csv', root/'results', 'both', predictor=adapter)
            self.assertEqual(summary['decimer']['exact_matches'],1)
            self.assertEqual(summary['molscribe']['exact_matches'],1)
            self.assertEqual(summary['n_manifest'],1)
            self.assertTrue((root/'results/public_benchmark_predictions.csv').exists())

if __name__=='__main__': unittest.main()
