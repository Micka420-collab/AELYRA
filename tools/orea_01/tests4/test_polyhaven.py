"""Téléchargement Poly Haven sans réseau : seul un fichier déjà relu, noté dans le dépôt, est accepté."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'editor'))
import polyhaven_quai as ph

CANAUX={'Diffuse':'Albedo','nor_dx':'Normal','arm':'ORM'}


class Livraison(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.racine=Path(tmp.name)
        self.site={c:b'image '+c.encode() for c in CANAUX}
        self.recus=[dict(id='rock_01',files=[dict(name=f'T_Maree_Roche_{n}.jpg',bytes=len(self.site[c]),
                         sha256=hashlib.sha256(self.site[c]).hexdigest()) for c,n in CANAUX.items()])]
        pil=ModuleType('PIL')
        pil.Image=ModuleType('PIL.Image')
        image=MagicMock(size=(2048,2048),mode='RGB')
        image.__enter__.return_value=image
        pil.Image.open=lambda p:image
        for p in (patch.object(ph,'obtain',self.obtenir),patch.object(ph,'read',lambda p:self.recus),
                  patch('builtins.print'),patch.dict(sys.modules,{'PIL':pil,'PIL.Image':pil.Image})):
            p.start()
            self.addCleanup(p.stop)

    def obtenir(self,url,limite,api=False):
        """Le site et son API disent toujours la même chose, même quand le fichier a changé."""
        if api:
            return json.dumps({c:{'2k':{'jpg':dict(url='https://dl.polyhaven.org/'+c,size=len(b),
                    md5=hashlib.md5(b,usedforsecurity=False).hexdigest())}} for c,b in self.site.items()}).encode()
        return self.site[url.rpartition('/')[2]]

    def fichiers(self):return sorted(p.name for p in self.racine.rglob('*.jpg'))

    def test_fichiers_relus(self):
        recu=ph.prepare(self.racine,'rock_01')
        self.assertEqual([f['sha256'] for f in recu['files']],[f['sha256'] for f in self.recus[0]['files']])
        self.assertEqual(len(self.fichiers()),3)
        self.assertEqual(ph.prepare(self.racine,'rock_01'),recu)

    def test_fichier_change_sur_le_site(self):
        for autre in (b'IMAGE Diffuse',b'plus long que prevu'):
            self.site['Diffuse']=autre
            with self.assertRaisesRegex(ValueError,'reçu'):ph.prepare(self.racine,'rock_01')
            self.assertFalse(self.fichiers())
            for p in self.racine.rglob('polyhaven.json'):p.unlink()

    def test_fichier_change_sur_le_disque(self):
        ph.prepare(self.racine,'rock_01')
        for p in self.racine.rglob('*Albedo.jpg'):p.write_bytes(b'IMAGE Diffuse')
        with self.assertRaises(ValueError):ph.prepare(self.racine,'rock_01')

    def test_sans_recu(self):
        self.recus[0]['files'].pop()
        with self.assertRaisesRegex(ValueError,'absent du reçu'):ph.prepare(self.racine,'rock_01')
        self.recus.clear()
        with self.assertRaisesRegex(ValueError,'sans reçu'):ph.prepare(self.racine,'rock_01')


class Depot(unittest.TestCase):
    def test_chaque_source_a_son_recu(self):
        for cle,(nom,_) in ph.CHOIX.items():
            recu=ph.attendus(cle)
            self.assertLessEqual({f'T_Maree_{nom}_{c}.jpg' for c in ph.MAPS},set(recu))


if __name__=='__main__':unittest.main()
