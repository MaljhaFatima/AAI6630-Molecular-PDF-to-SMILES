"""Offline example: real PDF rendering/cropping/export, MOCK detection/recognition.

This is a SOFTWARE pipeline smoke test, NOT a real pretrained accuracy evaluation.
The source PDF is generated with RDKit's 2D drawing of ethanol.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from PIL import Image
from rdkit import Chem
from rdkit.Chem import Draw
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from ocsr_pipeline import run_one_pdf, aggregate


class _Tensor:
    def __init__(self, value):
        self.value = value
    def tolist(self):
        return self.value
    def item(self):
        return self.value


class _Box:
    def __init__(self, box):
        self.xyxy = [_Tensor(box)]
        self.conf = [_Tensor(0.99)]


class _Detection:
    def __init__(self, box):
        self.boxes = [_Box(box)]


class MockDetector:
    def predict(self, *_args, **_kwargs):
        # Image region is 180..380 x 330..470 PDF points, at 180 dpi.
        return [_Detection([450, 525, 950, 875])]


class MockRecognizer:
    models = ["decimer"]
    def predict(self, crop_path, model):
        assert Path(crop_path).exists()
        assert model == "decimer"
        return "CCO"  # Known synthetic fixture, NOT inferred by model


def main():
    pdf = HERE / 'synthetic_example.pdf'
    out = HERE / 'demo_output'
    mol = Chem.MolFromSmiles('CCO')
    image = Draw.MolToImage(mol, size=(400, 280))
    molecule_png = HERE / 'synthetic_ethanol.png'
    image.save(molecule_png)

    c = canvas.Canvas(str(pdf), pagesize=(550, 680))
    c.setFont('Helvetica-Bold', 16)
    c.drawString(85, 590, 'Synthetic PDF - ethanol molecule example')
    c.drawImage(ImageReader(image), 180, 330, width=200, height=140)
    c.setFont('Helvetica', 11)
    c.drawString(85, 275, 'Synthetic data only. Detector and recognizer are mocked.')
    c.save()

    cfg = {
        'backend': 'decimer', 'dpi': 180, 'conf': .5, 'padding': 6,
        'min_confidence_for_auto_accept': .7, 'claude_model': '',
        'agent_all': False, 'detector_weights': '', 'detector_format': 'pt',
        'molscribe_checkpoint': '', 'device': '', 'overwrite': True,
        'retry_errors': False,
    }
    run_one_pdf(pdf, out, MockDetector(), MockRecognizer(), config=cfg, input_root=HERE)
    summary = aggregate(out)
    print('Synthetic pipeline demo:', summary)
    print('Sample predictions:', out / 'ALL_PDFS_predictions.csv')


if __name__ == '__main__':
    main()
