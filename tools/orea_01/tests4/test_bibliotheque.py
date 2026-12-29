import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'editor'))
import bibliotheque as b


class Bibliotheque(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src, self.dst = self.root/'src', self.root/'dst'
        self.dst.mkdir()
        self.file = self.src/'Bois'/'fut'/'orm.jpg'
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b'abc')
        url = 'https://example.org/fut'
        receipt = dict(id='fut', category='Bois', source=url, license='CC0-1.0')
        entry = dict(receipt, downloaded=True, commercial_use=True, author='A', status='QA',
                     download=url, license_url=url, bytes=3)
        receipt['files'] = [dict(name='orm.jpg', bytes=3, sha256=hashlib.sha256(b'abc').hexdigest())]
        self.receipt, self.entry = receipt, entry
        self.write()

    def write(self):
        for name, value in [('catalogue', self.entry), ('sources-quai', self.receipt)]:
            (self.root/(name+'.json')).write_text(json.dumps([value]), encoding='utf8')

    def test_catalogue(self):
        entries, files = b.inspect()
        self.assertEqual(len(entries),34)
        self.assertEqual(len(files),16)
        self.assertEqual(sum(f['bytes'] for f in files.values()),23093607)

    def test_publication_idempotente(self):
        path = b.publish(self.src, self.dst, self.root)
        self.assertEqual(path, b.publish(self.src, self.dst, self.root))
        self.assertEqual(len(list(self.dst.iterdir())),1)
        self.assertEqual((path/'Bois/fut/orm.jpg').read_bytes(),b'abc')

    def test_conflit(self):
        path = b.publish(self.src, self.dst, self.root)
        file = path/'Bois/fut/orm.jpg'
        file.write_bytes(b'xyz')
        with self.assertRaises(ValueError):b.publish(self.src, self.dst, self.root)
        self.assertEqual(file.read_bytes(),b'xyz')

    def test_fichier_altere(self):
        self.file.write_bytes(b'xyz')
        with self.assertRaises(ValueError):b.publish(self.src, self.dst, self.root)
        self.assertFalse(any(self.dst.iterdir()))

    def test_pas_de_droits(self):
        self.entry['commercial_use'] = None
        self.write()
        with self.assertRaises(ValueError):b.inspect(self.root)

    def test_separation(self):
        self.receipt['files'][0]['name']='../orm.jpg'
        self.write()
        with self.assertRaises(ValueError):b.inspect(self.root)
