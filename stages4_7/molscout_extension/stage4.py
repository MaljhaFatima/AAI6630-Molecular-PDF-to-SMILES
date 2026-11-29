"""Stage 4: extract page text, compound labels, and table candidates from source PDFs.

No model inference and no semantic claims that a detected text label belongs to a crop.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import re

# Capitalization and word boundaries are deliberate to limit spurious matches.
COMPOUND = re.compile(r"(?i)\b(?:compound|cmpd\.?|intermediate)\s*[-:#]?\s*([0-9]{1,3}[a-z]{0,3})\b")
SCHEME = re.compile(r"(?i)\b(?:scheme|table|figure|fig\.)\s+([0-9]+[a-z]?)\b")
RGROUP = re.compile(r"\b(R\d{0,2}|X|Y|Z|A|B)\s*=\s*([A-Za-z0-9+()\-]+)")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def extract_document(pdf: Path) -> tuple[list[dict], list[dict]]:
    import fitz
    paper = pdf.stem
    pages, context = [], []
    with fitz.open(pdf) as doc:
        digest = sha256(pdf)
        for idx, pg in enumerate(doc):
            number = idx + 1
            blocks = []
            for b in pg.get_text('blocks', sort=True):
                if len(b) < 5 or not isinstance(b[4], str) or not b[4].strip():
                    continue
                blocks.append({'bbox_pdf_points': [round(float(x), 2) for x in b[:4]],
                               'text': b[4].strip(), 'extraction': 'embedded_pdf_text'})
            labels = []
            table_cues = []
            rgroup_candidates = []
            for block in blocks:
                for match in COMPOUND.finditer(block['text']):
                    labels.append({'label': match.group(0), 'compound_suffix': match.group(1),
                                   'bbox_pdf_points': block['bbox_pdf_points'],
                                   'source_text': block['text'][:300], 'verified': False})
                for match in SCHEME.finditer(block['text']):
                    table_cues.append({'kind': match.group(0).split()[0].lower(),
                                       'label': match.group(0), 'bbox_pdf_points': block['bbox_pdf_points']})
                for match in RGROUP.finditer(block['text']):
                    rgroup_candidates.append({'variable': match.group(1), 'value_text': match.group(2),
                                              'source_text': block['text'][:300],
                                              'bbox_pdf_points': block['bbox_pdf_points'],
                                              'verified_substitution': False})
            tables = []
            # PyMuPDF's find_tables availability and behavior vary by version.
            if hasattr(pg, 'find_tables'):
                try:
                    found = pg.find_tables()
                    for j, table in enumerate(getattr(found, 'tables', [])):
                        grid = table.extract() or []
                        tables.append({'table_index': j, 'bbox_pdf_points': list(map(float, table.bbox)),
                                       'cells': grid, 'source': 'pymupdf_table_detection',
                                       'molecule_substitutions_verified': False})
                except Exception as exc:
                    tables.append({'table_index': None, 'cells': [], 'error': type(exc).__name__,
                                   'source': 'table_detection_error'})
            pages.append({'paper_id': paper, 'page': number, 'pdf_path': str(pdf),
                          'document_sha256': digest, 'page_width_pt': pg.rect.width,
                          'page_height_pt': pg.rect.height,
                          'has_embedded_text': bool(blocks), 'text_block_count': len(blocks)})
            context.append({'paper_id': paper, 'page': number, 'text_blocks': blocks,
                            'label_candidates': labels, 'rgroup_candidates': rgroup_candidates,
                            'table_cues': table_cues, 'tables': tables,
                            'caution': 'Text/table candidates are NOT verified molecular mappings.'})
    return pages, context


def extract_directory(pdf_dir: Path) -> tuple[list[dict], list[dict]]:
    pdfs = sorted(p for p in pdf_dir.rglob('*.pdf') if p.is_file())
    if not pdfs:
        raise FileNotFoundError(f'No PDFs in {pdf_dir}')
    names = [p.stem for p in pdfs]
    if len(names) != len(set(names)):
        raise ValueError('PDF stems must be unique to form paper_id: ' + str(names))
    pages, ctx = [], []
    for p in pdfs:
        a, b = extract_document(p)
        pages += a
        ctx += b
    return pages, ctx
