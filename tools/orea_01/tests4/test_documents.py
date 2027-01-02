"""Les documents d'Oréa ne gardent aucune marque à remplir, et leurs chemins de code existent."""
from pathlib import Path
import re
import unittest

DEPOT = Path(__file__).resolve().parents[3]


class DocumentsTest(unittest.TestCase):
    def test_aucune_marque_oubliee(self):
        documents = sorted((DEPOT/'docs').glob('OREA*.md'))
        self.assertGreater(len(documents), 2)
        for f in documents:
            for n, ligne in enumerate(f.read_text('utf8').splitlines(), 1):
                self.assertIsNone(re.search(r'@[A-ZÀ-Ý_]{2,}@|\bTODO\b|\bXXX\b', ligne), f'{f.name}:{n} {ligne[:80]}')

    def test_scripts_nommes(self):
        for f in (DEPOT/'docs').glob('OREA*.md'):
            for chemin in re.findall(r'`(tools/orea_01/[\w/]+\.py)`', f.read_text('utf8')):
                self.assertTrue((DEPOT/chemin).is_file(), f'{f.name} nomme {chemin}')


if __name__ == '__main__':
    unittest.main()
