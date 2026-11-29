"""Local tests for the review-only Stage 6/7 bridge."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from bridge_stage6_stage7_paper19 import run, load_csv, canonical
from paper19_table9_source_enumeration import construct


LABELS = [
    ("VMF", "CH", "F", "H", "H", "F"),
    ("20a", "CH", "H", "H", "H", "H"),
    ("20b", "CH", "F", "H", "H", "H"),
    ("20c", "CH", "H", "F", "H", "H"),
    ("20d", "CH", "H", "H", "F", "H"),
    ("20e", "CH", "H", "H", "H", "F"),
    ("20f", "CH", "F", "F", "H", "H"),
    ("20g", "CH", "F", "H", "F", "H"),
    ("21", "N", "F", "F", "H", "H"),
    ("22", "CH", "F", "F", "F", "H"),
    ("23", "CH", "F", "H", "F", "F"),
    ("24", "CH", "F", "F", "H", "F"),
    ("25", "N", "F", "F", "H", "F"),
]


def make_csv(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class BridgeTest(unittest.TestCase):
    def test_review_only_merge_and_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_molecules = root/'molecules.csv'
            source_file = root/'source.csv'
            predictions_file = root/'predictions.csv'
            references_file = root/'gt.csv'
            out = root/'derived'
            old = [{'paper_id':'19','page':'1','source_type':'detected_crop','region_id':'r1',
                    'smiles':'C','compound_label':'','status':'abstain_or_review'}]
            make_csv(old_molecules, old)
            old_bytes = old_molecules.read_bytes()
            generated = []
            for label, a, ra, rb, rc, rd in LABELS:
                sites = {'Ra':ra, 'Rb':rb, 'Rc':rc, 'Rd':rd}
                generated.append({'paper_id':'19','source_page':'8','source_table':'9','compound':label,
                                  'A':a,**sites,'generated_smiles':construct(a,sites),
                                  'rdkit_valid':'True','ground_truth_input_used':'False','source_pdf':'19.pdf',
                                  'source_crop_bbox_pdf_points':'[0,0,10,10]'})
            make_csv(source_file,generated)
            make_csv(predictions_file,[{'paper_id':'19','page':'1','region_id':'r1',
                                        'molscribe_canonical':'C','molnextr_canonical':'',
                                        'molglyph_canonical':'', 'decimer_canonical':''}])
            make_csv(references_file,[{'paper_id':'19','reference_smiles':r['generated_smiles']} for r in generated]+[{'paper_id':'19','reference_smiles':'C'}])
            summary = run(old_molecules,source_file,out,predictions_file,references_file)
            self.assertEqual(summary['original_stage6_rows'],1)
            self.assertEqual(summary['added_review_only_rows'],13)
            self.assertEqual(summary['promoted_to_verified_export'],0)
            self.assertEqual(old_molecules.read_bytes(),old_bytes)
            self.assertEqual(summary['development_evaluation']['baseline_matched_reference_records'],1)
            self.assertEqual(summary['development_evaluation']['assisted_provisional_matched_reference_records'],14)
            _,merged = load_csv(out/'stage6_molecules_with_provisional_paper19.csv')
            self.assertEqual(len(merged),14)
            self.assertTrue(all(r['status']=='pending_independent_source_scaffold_review' for r in merged[1:]))
            self.assertTrue(all(r['source_graph_verified']=='False' for r in merged[1:]))

    def test_gt_leak_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            make_csv(root/'old.csv',[{'paper_id':'19','page':'1','source_type':'detected_crop',
                                        'smiles':'C','compound_label':'','status':'review'}])
            rows=[]
            for label,a,ra,rb,rc,rd in LABELS:
                vals={'Ra':ra,'Rb':rb,'Rc':rc,'Rd':rd}
                rows.append({'paper_id':'19','source_page':'8','source_table':'9',
                            'compound':label,'A':a,**vals,'generated_smiles':construct(a,vals),
                            'rdkit_valid':'True','ground_truth_input_used':'True'})
            make_csv(root/'source.csv',rows)
            with self.assertRaisesRegex(ValueError,'Ground truth used'):
                run(root/'old.csv',root/'source.csv',root/'out')

if __name__ == '__main__':
    unittest.main()
