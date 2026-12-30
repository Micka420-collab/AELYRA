from math import cos,radians,sin
import unittest
from unittest.mock import patch
from orea_rules import Partie, initial
from orea_service import Autorite,dispatch
from orea_voies import choisir,technique,vise,VOIES

class ChoixTest(unittest.TestCase):
    def test_autorite(self):
        g=Autorite(None)
        try:
            self.assertFalse(g.technique('L')[0])
            self.assertFalse(g.voie('Administrateur')[0])
            self.assertTrue(g.voie('Kwang')[0])
            self.assertTrue(g.technique('X')[0])
            self.assertFalse(g.technique('X')[0])
            self.assertTrue(g.voie('Yin')[0])
            self.assertFalse(g.technique('X')[0])
            self.assertTrue(g.technique('L')[0])
            self.assertFalse(g.technique('L')[0])
            self.assertEqual(g.data,initial())
        finally:g.close()
    def test_delais(self):
        for key,v in VOIES.items():
            g=Partie(None)
            choisir(g,key)
            self.assertFalse(dispatch(g,['technique',['X',0]])[0])
            with patch('orea_voies.monotonic',side_effect=[10,10+v.delai-.1,10+v.delai]):
                self.assertTrue(technique(g,'X')[0])
                self.assertFalse(technique(g,'X')[0])
                self.assertTrue(technique(g,'X')[0])
    def test_delai_de_la_frappe(self):
        for key,v in VOIES.items():
            g=Partie(None)
            choisir(g,key)
            with patch('orea_voies.monotonic',side_effect=[10,10+v.recharge-.1,10+v.recharge]):
                self.assertEqual([technique(g,'L')[0] for _ in range(3)],[True,False,True])
    def test_bornes_de_la_visee(self):
        """Un cône d'environ 65 degrés de chaque côté, et 1,60 m de dénivelé."""
        for angle,vu in ((0,True),(60,True),(70,False),(90,False),(180,False)):
            a=radians(angle)
            self.assertEqual(vise('Yin',300*cos(a),300*sin(a),0,1,0),vu,angle)
        self.assertEqual([vise('Yin',300,0,z,1,0) for z in (-161,-160,160,161)],[False,True,True,False])
    def test_cible(self):
        self.assertTrue(vise('Yin',630,0,120,1,0))
        self.assertFalse(vise('Kwang',630,0,120,1,0))
        self.assertFalse(vise('Yin',-10,0,0,1,0))
        self.assertFalse(vise('Yin',100,0,500,1,0))
        self.assertTrue(vise('Voyageur',400,0,0,1,0))

class MenuTest(unittest.TestCase):
    def test_clic(self):
        from orea_voies import cible_menu
        for w,h in ((1920,1080),(1280,720),(2560,1080)):
            for i,k in enumerate(VOIES):
                self.assertEqual(cible_menu(88,h/2-82+i*91,w,h),k)
            self.assertEqual(cible_menu(w/2,h-80,w,h),'valider')
            self.assertIsNone(cible_menu(w/2,h-10,w,h))
            self.assertIsNone(cible_menu(12,h/2,w,h))
            self.assertIsNone(cible_menu(100,h/2-36,w,h))
