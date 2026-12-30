import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from orea_rules import Partie,initial
from orea_service import Autorite
from orea_veille import Guet

class Escale(unittest.TestCase):
    def test_sans_disque(self):
        with patch.object(Partie,'_read',side_effect=AssertionError), patch.object(Partie,'_write',side_effect=AssertionError):
            partie=Partie(None)
            self.assertTrue(partie.loot('escale')[0])
            self.assertFalse(partie.loot('escale')[0])
            self.assertTrue(partie.buy('MaisonBraise')[0])
            self.assertTrue(partie.transfer('MaisonBraise',True)[0])
            self.assertEqual(Partie(None).data,initial())
    def test_processus(self):
        a=Autorite(None)
        try:
            self.assertIsNone(a.path)
            self.assertTrue(a.loot('escale')[0])
            self.assertFalse(a.loot('escale')[0])
            self.assertEqual(a.data['sac']['or'],145)
        finally:a.close()
        b=Autorite(None)
        try:self.assertEqual(b.data,initial())
        finally:b.close()
    def test_indice(self):
        s=SimpleNamespace(objects={},now=1.,game=Partie(None))
        g=Guet(s)
        g.pnj['Phare']=(None,2.,4.,0.)
        before=copy.deepcopy(s.game.data)
        g.examiner()
        self.assertIn('dernière arche',g.trace()[1])
        self.assertTrue(g.piste)
        self.assertEqual(s.game.data,before)
        self.assertEqual(g.cible()[0],'Sceau du guet')
        s.game.loot('brume')
        self.assertIn('phare',g.trace()[1])
        self.assertEqual(g.cible()[0],'Lampyrelle')
        g.alva_remerciee=True
        self.assertIn('gardes',g.trace()[1])
        self.assertEqual(g.cible()[0],'Gardes de cendre')
        s.now=8.
        self.assertIn('Examiner',g.trace()[1])

if __name__=='__main__':unittest.main()
