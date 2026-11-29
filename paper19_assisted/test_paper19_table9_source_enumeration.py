import unittest
from rdkit import Chem
from paper19_table9_source_enumeration import construct

ROWS = [
    ('VMF','CH','F','H','H','F'), ('20a','CH','H','H','H','H'), ('20b','CH','F','H','H','H'),
    ('20c','CH','H','F','H','H'), ('20d','CH','H','H','F','H'), ('20e','CH','H','H','H','F'),
    ('20f','CH','F','F','H','H'), ('20g','CH','F','H','F','H'), ('21','N','F','F','H','H'),
    ('22','CH','F','F','F','H'), ('23','CH','F','H','F','F'), ('24','CH','F','F','H','F'),
    ('25','N','F','F','H','F'),
]

class SourceEnumerationTests(unittest.TestCase):
    def test_13_valid_unique(self):
        outputs = []
        for _, a, ra, rb, rc, rd in ROWS:
            smi = construct(a, dict(Ra=ra, Rb=rb, Rc=rc, Rd=rd))
            self.assertIsNotNone(Chem.MolFromSmiles(smi))
            outputs.append(smi)
        self.assertEqual(len(set(outputs)), 13)

    def test_invalid_site_rejected(self):
        with self.assertRaises(ValueError):
            construct("CH", dict(Ra="Cl", Rb="H", Rc="H", Rd="F"))

if __name__ == "__main__":
    unittest.main()
