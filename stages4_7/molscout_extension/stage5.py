"""Stage 5: deterministic RDKit replacement for *explicitly verified* scaffold rules.

A PDF table cell like 'R1 = Me' is not a SMILES fragment. No automatic guesses.
Supply a human-reviewed rule CSV with a mapped dummy atom in each scaffold.
"""
from __future__ import annotations
import csv
import json
from pathlib import Path
from typing import Any

FIELDS = ('paper_id', 'source_page', 'compound_label', 'scaffold_smiles',
          'substitutions_json', 'evidence_note', 'verified_by', 'verified')


def replace_mapped_dummy(scaffold: str, substitutions: dict[str, str]) -> str:
    from rdkit import Chem
    mol = Chem.MolFromSmiles(scaffold)
    if mol is None:
        raise ValueError('Unparseable scaffold SMILES')
    if not substitutions:
        raise ValueError('No substitutions supplied')
    # One dummy of each declared atom-map number, with a single bond to the scaffold.
    for label, fragment_smiles in sorted(substitutions.items()):
        if not str(label).isdigit() or not 1 <= int(label) <= 999:
            raise ValueError('Substitution keys must be mapped dummy atom numbers')
        idxs = [a.GetIdx() for a in mol.GetAtoms()
                if a.GetAtomicNum() == 0 and a.GetAtomMapNum() == int(label)]
        if len(idxs) != 1:
            raise ValueError(f'Expected exactly one [*:{label}] dummy')
        dummy_idx = idxs[0]
        dummy = mol.GetAtomWithIdx(dummy_idx)
        neighbors = list(dummy.GetNeighbors())
        if len(neighbors) != 1:
            raise ValueError('Dummy must have exactly one bond to the parent scaffold')
        parent_idx = neighbors[0].GetIdx()
        bond = mol.GetBondBetweenAtoms(parent_idx, dummy_idx)
        if bond.GetBondType() != Chem.BondType.SINGLE:
            raise ValueError('Only single-bond substitutions are supported')
        frag = Chem.MolFromSmiles(str(fragment_smiles))
        if frag is None or any(a.GetAtomicNum() == 0 for a in frag.GetAtoms()):
            raise ValueError('Replacement must be a valid fully specified SMILES, without dummy atoms')
        if len(Chem.GetMolFrags(frag)) != 1:
            raise ValueError('Replacement cannot consist of disconnected fragments')
        # The first atom is the attachment atom; require a single clear attachment site.
        combo = Chem.CombineMols(mol, frag)
        rw = Chem.RWMol(combo)
        attach_idx = mol.GetNumAtoms()
        rw.AddBond(parent_idx, attach_idx, Chem.BondType.SINGLE)
        rw.RemoveAtom(dummy_idx)
        mol = rw.GetMol()
        Chem.SanitizeMol(mol)
    if any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
        raise ValueError('Additional unresolved dummy atoms remain')
    return Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)


def enumerate_verified_rules(path: Path | None) -> tuple[list[dict], list[dict]]:
    if path is None:
        return [], []
    if not path.exists():
        raise FileNotFoundError(path)
    results, rejected = [], []
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for field in FIELDS:
            if field not in (reader.fieldnames or []):
                raise ValueError('Rules CSV missing column ' + field)
        for row in reader:
            provenance = {k: row.get(k, '') for k in FIELDS if k != 'substitutions_json'}
            if str(row.get('verified', '')).strip().lower() not in ('true', 'yes', '1') or not row.get('verified_by', '').strip() or not row.get('evidence_note', '').strip():
                rejected.append({**provenance, 'reason': 'Human verification and evidence are required'})
                continue
            try:
                subs: Any = json.loads(row['substitutions_json'])
                if not isinstance(subs, dict):
                    raise ValueError('substitutions_json must be an object of mapped atom IDs to SMILES fragments')
                smi = replace_mapped_dummy(row['scaffold_smiles'], subs)
                results.append({**provenance, 'canonical_smiles': smi, 'method': 'RDKit_mapped_dummy_replacement',
                                'status': 'chemically_valid_from_reviewed_rule', 'ground_truth_verified': False})
            except (ValueError, TypeError, KeyError) as exc:
                rejected.append({**provenance, 'reason': str(exc)})
    return results, rejected
