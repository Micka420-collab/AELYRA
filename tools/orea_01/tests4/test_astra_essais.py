"""Verdict des essais d'emplacements, à partir de phases inventées. Sans Unreal."""
import copy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'editor'))
import astra_essais as essais


def images(n=40, jambes=0., bras=0., clip='Idle', air=False, haut=False, corps=False, vitesse=0.):
    """Une phase filmée : pieds et main en va-et-vient, de l'amplitude demandée."""
    r = []
    for i in range(n):
        a = math.sin(2*math.pi*i/20)/2
        r.append(dict(foot_l=(a*jambes, 0., 8.), foot_r=(-a*jambes, 0., 8.), hand_r=(0., a*bras, 100.), head=(0., 0., 170.),
                      vitesse=vitesse, clip=clip, air=air, poids=0. if air or corps else 1., UpperBody=haut, DefaultSlot=corps))
    return r


JUSTE = {
    'repos': images(bras=4.), 'repos + haut': images(bras=90., haut=True),
    'course': images(jambes=110., bras=40., clip='Jog_Fwd', vitesse=436.),
    'course + haut': images(jambes=108., bras=95., clip='Jog_Fwd', haut=True, vitesse=436.),
    'virage': images(jambes=100., clip='Jog_Left', vitesse=430.),
    'virage + haut': images(jambes=95., bras=90., clip='Jog_Right', haut=True, vitesse=430.),
    'saut + haut': images(jambes=30., bras=80., clip='Jump_Start', air=True, haut=True),
    'repos + corps': images(jambes=60., bras=120., corps=True),
    'après': images(jambes=110., clip='Jog_Fwd', vitesse=436.),
}
juger = lambda **change: essais.juger({k: essais.bilan(v) for k, v in {**JUSTE, **change}.items()})


class TestsVerdict(unittest.TestCase):
    def test_bilan(self):
        b = essais.bilan(JUSTE['course + haut'])
        self.assertEqual((b['images'], b['vitesse'], b['UpperBody'], b['DefaultSlot'], b['clips']), (40, 436, 40, 0, ['Jog_Fwd']))
        self.assertAlmostEqual(b['foot_l'], 108., delta=1.)
        with self.assertRaises(ValueError):
            essais.bilan(JUSTE['course'][:5])

    def test_tout_juste(self):
        self.assertEqual(juger(), [])

    def test_chaque_defaut_se_voit(self):
        """Chaque panne imaginable d'un emplacement donne un motif, et un seul."""
        cas = {
            'les jambes ne courent pas': {'course': images(jambes=10., vitesse=436.), 'course + haut': images(jambes=10., haut=True)},
            'geste resté actif avant l’essai': {'course': images(jambes=110., haut=True)},
            'course + haut : geste non joué': {'course + haut': images(jambes=110.)},
            'course + haut : les jambes s’arrêtent': {'course + haut': images(jambes=20., haut=True)},
            'virage + haut : les jambes s’arrêtent': {'virage + haut': images(jambes=20., haut=True)},
            'repos + haut : les pieds glissent': {'repos + haut': images(jambes=60., bras=90., haut=True)},
            'repos + haut : le bras ne bouge pas': {'repos + haut': images(bras=4., haut=True)},
            'saut + haut : pas en même temps': {'saut + haut': images(clip='Jump_Start', haut=True)},
            'saut + haut : pas de pose de saut': {'saut + haut': images(clip='Jog_Fwd', air=True, haut=True)},
            'repos + corps : geste non joué': {'repos + corps': images(jambes=60.)},
            'la course ne reprend pas': {'après': images(jambes=110., corps=True)},
        }
        for motif, change in cas.items():
            with self.subTest(motif):
                self.assertEqual(juger(**change), [motif])

    def test_port_sans_ses_effets(self):
        """Un quai où les effets ne sont pas posés joue sans erreur : l'essai doit quand même le refuser."""
        plein = dict(sons=dict(absents=[]), effets=dict(absents=[]))
        self.assertEqual(essais.manquants(plein), [])
        self.assertEqual(essais.manquants({**plein, 'effets': dict(absents=['Brume', 'Pas_0'])}),
                         ['effets absents : Brume, Pas_0'])
        self.assertEqual(essais.manquants({**plein, 'sons': dict(absents=['Cloche'])}), ['sons absents : Cloche'])
        self.assertEqual(essais.manquants({'sons': dict(absents=[])}), ['effets arrêtés'])
        self.assertEqual(essais.manquants(None), ['sons arrêtés', 'effets arrêtés'])

    def test_import_sans_effet(self):
        """Lire le module ne lance rien, et il ne peut enregistrer ni carte ni asset."""
        source = Path(essais.__file__).read_text(encoding='utf-8')
        for mot in ('save_map', 'save_loaded_asset', 'save_current_level', 'save_directory', 'delete_asset'):
            self.assertNotIn(mot, source)


if __name__ == '__main__':
    unittest.main()
