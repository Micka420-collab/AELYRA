"""Contrôles des repères 3D, des états des PNJ et de la météo du quai."""
from types import SimpleNamespace
import unittest
import math
from orea_veille import Guet, cap_joueur, repliques
from orea_vue import Poignet, Appuis
from orea_ciel import Ciel


class GardeTest(unittest.TestCase):
    def test_salut_et_priorite_attaque(self):
        for arme in ('aube','marees','phenix'):
            g=Poignet()
            for i in range(60):
                p=g.avancer(1/60.,i/60.,arme,0.,0.,repos=1.)
            self.assertLess(p.main[2],-35.)
            self.assertLess(p.axe[2],0.)
            for i in range(8):
                p=g.avancer(1/60.,1.+i/60.,arme,0.,0.,'AM_ComboAttack',i/60.,repos=1.)
            self.assertLess(g.salut,.01)
            self.assertGreater(p.axe[2],.4)

    def test_relachement_sans_double_validation(self):
        for touche in ('E','V','H','F','R'):
            a=Appuis()
            self.assertEqual(a.lire({touche},set()),{touche})
            self.assertEqual(a.lire({touche},set()),set())
            for _ in range(3):self.assertEqual(a.lire(set(),{touche}),set())
            self.assertEqual(a.lire(set(),set()),set())
            self.assertEqual(a.lire(set(),{touche}),{touche})
            self.assertEqual(a.lire({touche},{'SpaceBar'}),{'SpaceBar'})

    def test_positions_bornees(self):
        for arme in ('aube','marees','phenix'):
            for attaque in ('','AM_ComboAttack','AM_ChargedAttack'):
                g=Poignet()
                for j in range(145):
                    p=g.avancer(1/72,j/72,arme,680,400 if j<17 else 0,attaque,j/72)
                    self.assertGreater(p.main[0],28.)
                    self.assertGreater(p.taille,.3)
                    self.assertTrue(all(map(math.isfinite,p.main+p.axe+p.tranchant)))
                    self.assertGreater(math.hypot(*p.axe),.5)
                    a,b=p.axe,p.tranchant
                    self.assertGreater(math.hypot(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]),.24)

    def test_frappes_et_reprise(self):
        g=Poignet()
        p=g.avancer(.08,0,'phenix',0,0,'AM_ComboAttack',.29)
        self.assertLess(p.main[1],4.)
        q=g.avancer(.08,.2,'phenix',0,0,'AM_ChargedAttack',.21)
        self.assertGreater(q.main[1],p.main[1]+15.)
        for _ in range(60):q=g.avancer(1/60.,1.,'phenix',0,0)
        self.assertAlmostEqual(q.main[1],26.+.31*math.sin(1.94),places=4)
        self.assertLess(abs(g.coupe),1e-6)

    def test_variation_de_frequence(self):
        poses=[]
        for fps in (30,60,144):
            g=Poignet()
            for i in range(fps):
                p=g.avancer(1/fps,(i+1)/fps,'marees',400.,0.)
            poses.append(p.main)
        self.assertLess(math.dist(poses[0],poses[-1]),.001)


class GuetTest(unittest.TestCase):
    def test_sondeur_sylve_et_memoire(self):
        s=SimpleNamespace(objects={},ciel=SimpleNamespace(clock=SimpleNamespace(hour=10)),
             game=SimpleNamespace(data={'prises':[]}),now=0.,tell=lambda *args:None)
        g=Guet(s)
        g.pnj['Phare']=(None,-169.,3.,-90.)
        g.parle('Sylve')
        self.assertIn('feuilles',g.parole)
        s.ciel.clock.hour=20
        g.parle('Sylve')
        self.assertIn('racines',g.parole)
        g.suivre('Sondeur')
        self.assertIn('Parler',g.options('Sondeur')[1])
        g.parle('Sondeur')
        self.assertIn('sommeil',g.parole)
        s.game.data['prises'].append('brume')
        g.parle('Sondeur')
        self.assertIn('Treize',g.parole)
        self.assertEqual(len(g.memoire),3)
        self.assertEqual(g.cible()[0],'Lampyrelle')
        g.parle('Phare')
        g.parle('Sylve')
        self.assertEqual(g.cible()[0],'Gardes de cendre')
        self.assertIn('cuivre',g.parole)

    def test_caps_y_inverse(self):
        for yaw,cap in zip([0,90,180,-90,720],['Devant','À gauche','Derrière','À droite','Devant']):
            self.assertTrue(cap_joueur(-10.,10.,yaw,(0.,10.)).startswith(cap))
        self.assertEqual(cap_joueur(0.,0.,0.,(1.,1.)),'Ici')
        self.assertTrue(cap_joueur(0.,0.,90.,(0.,-5.)).startswith('Devant'))

    def test_dialogue_et_progression(self):
        s=SimpleNamespace(objects={},ciel=SimpleNamespace(clock=SimpleNamespace(hour=23)),
             game=SimpleNamespace(data={'prises':[]}),now=0.,tell=lambda *args:None)
        g=Guet(s)
        g.pnj['Phare']=(None,-169.,3.,-90.)
        g.parle('Guet')
        self.assertIn('treize',g.parole)
        g.parle('Guet')
        self.assertIn('sceau',g.parole)
        self.assertEqual(g.cible()[0],'Sceau du guet')
        s.game.data['prises'].append('brume')
        self.assertEqual(g.cible()[0],'Lampyrelle')
        g.parle('Phare')
        self.assertIn('mien',g.parole)
        self.assertIn('nuit',repliques('Phare',['brume'],22)[1])
        self.assertEqual(g.cible()[0],'Gardes de cendre')
        s.now=12.
        self.assertIn('Parler',g.options('Phare')[1])
        g.suivre('Phare')
        self.assertTrue(g.piste)
        g.suivre('Phare')
        self.assertFalse(g.piste)


class SonTest(unittest.TestCase):
    def test_abri_et_eclaircie(self):
        levels=[]
        obj=SimpleNamespace(sound=SimpleNamespace(set_volume_multiplier=levels.append),
            wet=1.,sound_gain=0.,sound_sent=-1.,errors=[])
        for covered,wet,cible in ((False,1.,.41),(True,1.,.064),(True,0.,0.),(False,1.,.41)):
            obj.wet=wet
            for _ in range(200):Ciel._ambience(obj,.01,covered)
            self.assertAlmostEqual(levels[-1],cible)
            n=len(levels)
            Ciel._ambience(obj,.01,covered)
            self.assertEqual(n,len(levels))
        self.assertLess(len(levels),210)
        self.assertEqual(obj.errors,[])


if __name__=='__main__':unittest.main()
