"""Contrôles de la distribution du quai : réserve complète, rôles gardés, voix sans corps."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import sys
import unittest

RACINE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(RACINE/'editor'))
import personnages
from orea_rythmes import Rythme
from orea_veille import NOMS,VOIX,Guet


def repere(x=-16935.,y=-295.,cap=-82.):
    """Un repère de la carte : une place et un cap, sans maillage."""
    return SimpleNamespace(get_actor_location=lambda:SimpleNamespace(x=x,y=y,z=7809.),
                           get_actor_rotation=lambda:SimpleNamespace(yaw=cap))


def session(objets,prises=(),heure=12.):
    horloge=SimpleNamespace(hour=heure,phase='Jour',mist=lambda:0.)
    return SimpleNamespace(objects=objets,now=0.,tell=lambda *a:None,ciel=SimpleNamespace(clock=horloge,wet=0.),
                           game=SimpleNamespace(data={'prises':list(prises)}))


class ReserveTest(unittest.TestCase):
    def test_reserve_complete_et_sans_doublon(self):
        attendus=sorted((*personnages.RETIRES,*personnages.ANNEXES))
        self.assertEqual(personnages.etiquettes(),attendus)
        self.assertEqual(len(set(attendus)),21)

    def test_reserve_sans_contenu_tiers(self):
        texte=personnages.RESERVE.read_text(encoding='utf-8-sig')
        self.assertNotIn('Paragon',texte)
        self.assertNotIn('/Fab/',texte)
        self.assertLess(personnages.RESERVE.stat().st_size,200_000)

    def test_les_personnages_choisis_restent(self):
        gardes={*personnages.VOIES,*personnages.RIVAUX,'Veille_Lame','Veille_Courant','Vie_Goeland'}
        self.assertFalse(gardes&set(personnages.RETIRES))

    def test_controle_en_jeu_accorde(self):
        arbre=ast.parse((RACINE/'editor'/'essai_maree.py').read_text(encoding='utf-8'))
        valeur,=[n.value for n in arbre.body if isinstance(n,ast.Assign) and n.targets[0].id=='PROVISOIRES']
        self.assertEqual(ast.literal_eval(valeur),set(personnages.RETIRES))


class VoixTest(unittest.TestCase):
    def test_alva_repond_sans_corps(self):
        g=Guet(session({'Veille_Phare':repere()}))
        self.assertEqual((set(g.pnj),g.voix),({'Phare'},{'Phare'}))
        self.assertEqual(g.pnj['Phare'][1:3],(-169.35,2.95))
        self.assertTrue(g.options('Phare')[0].startswith(VOIX['Phare'][1]))
        g.parle('Phare')
        self.assertTrue(g.options('Phare')[0].startswith(VOIX['Phare'][0]))
        self.assertIn('sceau',repr([g.parole]+[g.parle('Phare') or g.parole]).lower())

    def test_la_piste_passe_toujours_par_alva(self):
        s=session({'Veille_Phare':repere()},('brume',))
        g=Guet(s)
        self.assertEqual(g.cible(),('Lampyrelle',(-169.35,2.95)))
        g.parle('Phare')
        self.assertEqual(g.cible()[0],'Gardes de cendre')

    def test_approche_sans_maillage(self):
        g=Guet(session({'Veille_Phare':repere()}))
        faux=SimpleNamespace(SystemLibrary=SimpleNamespace(is_valid=lambda a:True))
        with mock.patch.dict(sys.modules,{'unreal':faux}):
            for _ in range(40):g.approche(-168.,3.,.05)
        self.assertEqual(g.rythmes['Phare'].service.tache,Rythme('Phare').service.tache)

    def test_un_modele_termine_reprend_la_place(self):
        corps=repere()
        corps.skeletal_mesh_component=object()
        g=Guet(session({'Veille_Phare':corps}))
        self.assertFalse(g.voix)
        self.assertTrue(g.options('Phare')[0].startswith(NOMS['Phare'].partition(',')[0]+'    ·'))


if __name__=='__main__':unittest.main()
