"""Stage 6: conservatively reconcile saved Stage 3 predictions and Stage 4 context.

MolScout's three-reader policy is distinct from optional fourth reader DECIMER.
"""
from __future__ import annotations
from collections import Counter
import ast
import json
from pathlib import Path
from typing import Any

PRIMARY = ('molscribe', 'molnextr', 'molglyph')
READERS = ('molscribe', 'molnextr', 'molglyph', 'decimer')
KEYS = ('paper_id', 'page', 'region_id')


def truthy(x: Any) -> bool:
    return str(x).strip().lower() in ('true', '1', 'yes')


def norm_page(value: Any) -> str:
    return str(int(float(value)))


def norm_key(row: dict) -> tuple[str, str, str]:
    return (str(row['paper_id']).strip(), norm_page(row['page']), str(row['region_id']).strip())


def parse_bbox(value: Any) -> list[float] | None:
    if isinstance(value, list):
        raw = value
    else:
        s = str(value or '').strip()
        if not s or s.lower() == 'nan':
            return None
        try:
            raw = json.loads(s)
        except (ValueError, TypeError):
            try:
                raw = ast.literal_eval(s)
            except (ValueError, SyntaxError):
                return None
    if isinstance(raw, list) and len(raw) == 4:
        try:
            vals = [float(v) for v in raw]
            return vals if vals[2] > vals[0] and vals[3] > vals[1] else None
        except (ValueError, TypeError):
            return None
    return None


def detector_bbox_map(rows: list[dict]) -> dict[tuple, list[float]]:
    result = {}
    for row in rows:
        paper = row.get('paper_id') or Path(str(row.get('document', ''))).stem
        reg = row.get('region_id') or row.get('molecule_id')
        if not paper or not reg or not row.get('page'):
            continue
        key = (str(paper), norm_page(row['page']), str(reg))
        bbox = parse_bbox(row.get('bbox_xyxy_pdf_points'))
        if bbox is not None:
            if key in result and result[key] != bbox:
                raise ValueError('Inconsistent detector boxes for ' + str(key))
            result[key] = bbox
    return result


def near_labels(box: list[float] | None, context: dict | None, max_distance_pt: float = 70) -> list[dict]:
    if box is None or not context:
        return []
    cx, cy = (box[0]+box[2])/2, (box[1]+box[3])/2
    matches = []
    for item in context.get('label_candidates', []):
        x0, y0, x1, y1 = item['bbox_pdf_points']
        dx = max(x0-cx, 0, cx-x1)
        dy = max(y0-cy, 0, cy-y1)
        distance = (dx*dx + dy*dy)**0.5
        if distance <= max_distance_pt:
            matches.append({'label': item['label'], 'distance_pdf_points': round(distance, 1),
                            'note': 'Spatial candidate only; label-to-molecule identity unverified'})
    return sorted(matches, key=lambda x: x['distance_pdf_points'])[:5]


def reconcile(predictions: list[dict], context: list[dict],
              detector_rows: list[dict] | None = None,
              enumerated: list[dict] | None = None) -> tuple[list[dict], list[dict], dict]:
    seen = set()
    ctxmap = {(str(c['paper_id']), norm_page(c['page'])): c for c in context}
    boxmap = detector_bbox_map(detector_rows or [])
    molecules, reads = [], []
    counts = Counter()
    for row in predictions:
        key = norm_key(row)
        if key in seen:
            raise ValueError('Duplicate prediction key ' + str(key))
        seen.add(key)
        votes: dict[str, list[str]] = {}
        for reader in READERS:
            raw = str(row.get(f'{reader}_raw') or '')
            canonical = str(row.get(f'{reader}_canonical') or '').strip()
            valid = truthy(row.get(f'{reader}_valid'))
            flags = str(row.get(f'{reader}_flags') or '').strip()
            status = str(row.get(f'{reader}_status') or '').strip()
            # RDKit-valid but ambiguous (wildcards/Markush/disconnected) cannot vote.
            safe = valid and bool(canonical) and not flags and status not in ('error', 'invalid')
            # RDKit connectivity representation for the team JSONL contract.
            try:
                from rdkit import Chem
                molecule = Chem.MolFromSmiles(canonical) if canonical else None
                if molecule is not None:
                    Chem.RemoveStereochemistry(molecule)
                    no_stereo = Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=False)
                else:
                    no_stereo = ''
            except Exception:
                no_stereo = ''
            reads.append({'paper_id': key[0], 'page': int(key[1]), 'region_id': key[2],
                          'reader': reader, 'raw_smiles': raw, 'canonical_smiles': canonical,
                          'stereo_stripped_smiles': no_stereo,
                          'rdkit_valid': valid, 'flags': flags, 'status': status,
                          'eligible_for_agreement': safe, 'crop_path': str(row.get('crop_path') or '')})
            if reader in PRIMARY and safe:
                votes.setdefault(canonical, []).append(reader)
        ordered = sorted(votes.items(), key=lambda x: (-len(x[1]), x[0]))
        top_smiles, top_readers = ordered[0] if ordered else ('', [])
        n = len(top_readers)
        if n == 3:
            state = 'consensus_candidate_unverified'
        elif n == 2:
            state = 'needs_review_two_reader_agreement'
        else:
            state = 'abstain_or_review'
        counts[state] += 1
        bbox = boxmap.get(key)
        labels = near_labels(bbox, ctxmap.get(key[:2]))
        molecules.append({'paper_id': key[0], 'page': int(key[1]), 'region_id': key[2],
                          'source_type': 'detected_crop', 'crop_path': str(row.get('crop_path') or ''),
                          'bbox_xyxy_pdf_points': json.dumps(bbox) if bbox else '',
                          'smiles': top_smiles, 'compound_label': '', 'compound_label_verified': False,
                          'nearby_unverified_label_candidates': json.dumps(labels, ensure_ascii=False),
                          'confidence': '3_reader_agreement' if n == 3 else 'unverified',
                          'agreeing_models': ';'.join(top_readers),
                          'agreement_primary': n, 'status': state,
                          'ground_truth_verified': False, 'review_reason': 'No verified crop-to-reference mapping'})
    for item in enumerated or []:
        molecules.append({'paper_id': str(item['paper_id']), 'page': item['source_page'],
                          'region_id': '', 'source_type': 'reviewed_scaffold_and_table_rule',
                          'crop_path': '', 'bbox_xyxy_pdf_points': '',
                          'smiles': item['canonical_smiles'], 'compound_label': item.get('compound_label', ''),
                          'compound_label_verified': True, 'nearby_unverified_label_candidates': '[]',
                          'confidence': 'reviewed_rule_not_ground_truth', 'agreeing_models': '',
                          'agreement_primary': 0, 'status': 'enumerated_from_verified_rule',
                          'ground_truth_verified': False,
                          'review_reason': 'Human-reviewed rule is not equivalent to benchmark ground truth'})
        counts['enumerated_from_verified_rule'] += 1
    return molecules, reads, dict(counts)
