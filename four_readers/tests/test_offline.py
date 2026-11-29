"""Lightweight tests for interfaces and error handling. NOT evidence of real model accuracy."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from manifest import create_manifest
from worker import get_smiles, read_manifest, saved_rows
from merge import merge


class TestFourReaderBundle(unittest.TestCase):
    def test_prediction_formats(self):
        self.assertEqual(get_smiles({'predicted_smiles':'CCO'}),'CCO')
        self.assertEqual(get_smiles([{'smiles':'CCO'}]),'CCO')
        with self.assertRaises(ValueError):get_smiles([{'smiles':'CCO'},{'smiles':'C'}])

    def test_manifest_and_four_reader_join(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); docs=['1','19']
            base=root/'ALL_PDFS_predictions.csv'
            rows=[]
            for doc in docs:
                cropdir=root/f'{doc}_demo'/'crops'; cropdir.mkdir(parents=True)
                (cropdir/'page_0001_mol_0001.png').write_bytes(b'fake image content for ID mapping only')
                rows.append({'document':f'{doc}.pdf','page':'1','molecule_id':'page_0001_mol_0001',
                             'crop_path':'crops/page_0001_mol_0001.png','decimer_smiles':'CCO', 'decimer_error':''})
            with base.open('w',newline='') as f:
                w=csv.DictWriter(f, fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
            manifest=root/'manifest.csv'
            created=create_manifest(base,manifest,expect=2)
            self.assertEqual(len(created),2)
            self.assertTrue(Path(created[0]['crop_path']).is_file())
            preds={}
            for model in ('molscribe','molglyph','molnextr'):
                path=root/f'{model}.csv'
                with path.open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=['paper_id','page','region_id','predicted_smiles','status','error','unresolved_markush'])
                    w.writeheader()
                    for r in created:
                        w.writerow({**{k:r[k] for k in ('paper_id','page','region_id')},
                                    'predicted_smiles':'CCO','status':'ok','error':'','unresolved_markush':'False'})
                preds[model]=path
            summary=merge(manifest,base,preds,root/'out')
            self.assertEqual(summary['candidate_regions'],2)
            self.assertEqual(summary['read_records'],8)
            import pandas as pd
            result=pd.read_csv(root/'out/four_reader_predictions.csv')
            self.assertEqual(len(result),2)
            self.assertEqual(set(result.agreement_count),{4})
            self.assertTrue((root/'out/four_reader_reads.jsonl').exists())

    def test_missing_crop_prevents_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/'baseline.csv'
            path.write_text('document,page,molecule_id,crop_path\n1.pdf,1,a,missing.png\n')
            with self.assertRaises(ValueError):create_manifest(path,root/'manifest.csv')

    def test_duplicate_identifiers_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'manifest.csv'
            path.write_text('paper_id,page,region_id,crop_path\n1,1,a,/a.png\n1,1,a,/b.png\n')
            with self.assertRaises(ValueError):read_manifest(path)

    def test_incomplete_reader_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'1_demo/crops').mkdir(parents=True)
            (root/'1_demo/crops/a.png').write_bytes(b'')
            (root/'ALL_PDFS_predictions.csv').write_text('document,page,molecule_id,crop_path,decimer_smiles\n1.pdf,1,a,crops/a.png,CCO\n')
            m=root/'manifest.csv'; create_manifest(root/'ALL_PDFS_predictions.csv',m)
            p=root/'molscribe.csv';p.write_text('paper_id,page,region_id,predicted_smiles\n')
            with self.assertRaises(ValueError):merge(m,root/'ALL_PDFS_predictions.csv',{'molscribe':p},root/'out')

if __name__=='__main__':unittest.main()
