import csv
import tempfile
import unittest
from pathlib import Path
from evaluate_molscout_paper_level import canonical, score, outputs, run


def write(path, rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

class TestEvaluation(unittest.TestCase):
    def test_math(self):
        s=score({'CC','CCC'},{'CC','O'})
        self.assertEqual((s['tp'],s['fp'],s['fn']),(1,1,1))
        self.assertEqual((s['precision_pct'],s['recall_pct'],s['f1_pct']),(50.0,50.0,50.0))

    def test_unanimous_vs_oracle(self):
        rows=[{'molscribe_canonical':'CC','molnextr_canonical':'CC','molglyph_canonical':'CC','decimer_canonical':''},
              {'molscribe_canonical':'O','molnextr_canonical':'N','molglyph_canonical':'','decimer_canonical':''}]
        data,_,_=outputs(rows)
        self.assertEqual(data['three_reader_unanimous'],{'CC'})
        self.assertEqual(data['four_reader_oracle_union'],{'CC','O','N'})

    def test_end_to_end_and_assisted_separation(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            refs=[{'paper_id':'19','reference_id':'r1','reference_smiles':'CC'},
                  {'paper_id':'19','reference_id':'r2','reference_smiles':'CCC'}]
            preds=[{'paper_id':'19','page':8,'region_id':'a',
                    'molscribe_canonical':'CC','molnextr_canonical':'CC',
                    'molglyph_canonical':'CC','decimer_canonical':''}]
            assisted=[{'paper_id':'19','generated_smiles':'CCC','scaffold_acquisition':'human_transcription_from_pdf_diagram','ground_truth_input_used':'False'}]
            write(folder/'refs.csv',refs);write(folder/'pred.csv',preds);write(folder/'assisted.csv',assisted)
            result=run(folder/'pred.csv',folder/'refs.csv',folder/'result',folder/'assisted.csv')
            self.assertEqual(result['manifest']['reference_distinct_strict'],2)
            self.assertEqual(result['manifest']['source_assisted_scenario']['19']['extra_reference_matches_development_only'],1)
            data=[r for r in result['overall'] if r['sample']=='all_six_exploratory' and r['mode']=='strict' and r['policy']=='three_reader_unanimous']
            self.assertEqual((data[0]['tp'],data[0]['fp'],data[0]['fn']),(1,0,1))

    def test_invalid_assisted_leak_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            refs=[{'paper_id':'19','reference_smiles':'CC'}]
            preds=[{'paper_id':'19','page':8,'region_id':'a',
                    'molscribe_canonical':'CC','molnextr_canonical':'CC',
                    'molglyph_canonical':'CC','decimer_canonical':''}]
            assisted=[{'paper_id':'19','generated_smiles':'CC','scaffold_acquisition':'','ground_truth_input_used':'True'}]
            for name, rows in [('refs.csv',refs),('pred.csv',preds),('assisted.csv',assisted)]:write(folder/name,rows)
            with self.assertRaises(ValueError):run(folder/'pred.csv',folder/'refs.csv',folder/'result',folder/'assisted.csv')

if __name__=='__main__':unittest.main()
