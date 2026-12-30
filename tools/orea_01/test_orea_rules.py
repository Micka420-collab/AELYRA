import unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
from orea_rules import Partie, HOUSES, DROPS, check, initial

class Economie(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'voyage.json'
        self.jeu=Partie(self.path)
    def test_achat(self):
        s=self.jeu
        self.assertFalse(s.buy('MaisonBraise')[0])
        self.assertFalse(s.transfer('MaisonBraise',True)[0])
        self.assertTrue(s.loot('escale')[0])
        self.assertFalse(s.loot('escale')[0])
        self.assertTrue(s.buy('MaisonBraise')[0])
        self.assertFalse(s.buy('MaisonBraise')[0])
        self.assertEqual(s.data['sac']['or'],10)
        self.assertTrue(s.transfer('MaisonBraise',True)[0])
        self.assertFalse(s.transfer('banque',False)[0])
        s=Partie(self.path)
        self.assertTrue(s.transfer('MaisonBraise',False)[0])
        self.assertEqual(s.data['sac']['or'],10)
    def test_etapes(self):
        s=self.jeu
        for k in DROPS: self.assertTrue(s.loot(k)[0])
        s.transfer('banque',True,'objets')
        self.assertEqual(s.data['sac']['Cristal'],0)
        self.assertEqual(s.data['banque']['Cristal'],2)
        for k in HOUSES:self.assertTrue(s.buy(k)[0])
        s.transfer('banque',True)
        s=Partie(self.path)
        self.assertEqual(s.data['banque']['or'],40)
        s.transfer('banque',False,'or')
        self.assertEqual(s.data['banque']['Cristal'],2)
        self.assertEqual(s.data['sac']['or'],40)
        self.assertTrue(s.transfer('banque',False)[0])
        self.assertFalse(s.transfer('banque',False)[0])
    def test_erreur(self):
        s=self.jeu
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,s.loot,'escale')
            self.assertEqual(s.data,initial())
        self.path.write_text('{')
        self.assertRaises(ValueError,s.loot,'brume')
        self.assertEqual(self.path.read_text(),'{')
        self.assertRaises(ValueError,Partie,self.path)
    def test_modification(self):
        old=Partie(self.path)
        self.jeu.loot('coffre')
        self.assertRaises(ValueError,old.loot,'escale')
        self.assertEqual(Partie(self.path).data['prises'],['coffre'])
    def test_corruption(self):
        s=initial()
        s['banque']['or']=9000
        self.assertRaises(ValueError,check,s)
        s=initial()
        s['prises']=['escale','escale']
        self.assertRaises(ValueError,check,s)
    def test_blasons(self):
        s=self.jeu
        k='MaisonBraise'
        self.assertFalse(s.decorate(k)[0])
        self.assertFalse(self.path.exists())
        s.loot('escale')
        s.buy(k)
        s.transfer(k,True)
        before=s.data
        self.assertEqual(s.crest(k),'Braise')
        self.assertTrue(s.decorate(k)[0])
        after=Partie(self.path)
        self.assertEqual(after.crest(k),'Sauge')
        self.assertEqual(before['maisons'],after.data['maisons'])
        self.assertEqual(after.crest('MaisonBrume'),'Brume')
        self.assertTrue(after.decorate(k,-1)[0])
        self.assertEqual(after.crest(k),'Braise')
        self.assertRaises(ValueError,check,{**before,'blasons':{k:'error'}})
        self.assertRaises(ValueError,check,{**before,'blasons':{'MaisonSauge':'Brume'}})
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,after.decorate,k)
        self.assertEqual(after.crest(k),'Braise')
    def test_ancien_profil(self):
        s=self.jeu
        for k in DROPS:s.loot(k)
        for k in HOUSES:s.buy(k)
        s.transfer('banque',True,'or')
        s.transfer('MaisonSauge',True,'objets')
        old={**s.data,'version':1}
        del old['blasons']
        self.path.write_text(json.dumps(old))
        p=Partie(self.path)
        self.assertEqual(p.data,s.data)
        self.assertEqual(json.loads(self.path.read_text()),old)
        p.decorate('MaisonSauge')
        p=Partie(self.path)
        self.assertEqual(p.data['version'],2)
        self.assertEqual(p.crest('MaisonSauge'),'Brume')
        self.assertEqual(p.data['maisons'],s.data['maisons'])
        self.assertEqual(p.data['banque'],s.data['banque'])
if __name__=='__main__':unittest.main()

