"""Les réglages communs du son pour Unreal, essayés sur un faux éditeur strict (faux_unreal.py), pas sur le vrai moteur."""
import importlib.util
from pathlib import Path
import sys
import unittest

ICI = Path(__file__).resolve()
sys.path.insert(0, str(ICI.parent))

from faux_unreal import fabriquer  # noqa: E402

SCRIPT = ICI.parents[2] / 'tools' / 'audio' / 'unreal' / 'reglages.py'


def lancer(u):
    sys.modules['unreal'] = u
    try:
        plan = importlib.util.spec_from_file_location('reglages_son', SCRIPT)
        module = importlib.util.module_from_spec(plan)
        plan.loader.exec_module(module)
        return module, {k: list(v) for k, v in module.main().items()}
    finally:
        del sys.modules['unreal']


class Reglages(unittest.TestCase):
    def test_tout_se_pose(self):
        u = fabriquer()
        m, j = lancer(u)
        attendus = {m.PARAMETRE, *m.BUS, *m.SORTIES, *m.MELANGES, *m.DISTANCES}
        self.assertEqual(set(j['posé']), attendus)
        self.assertEqual((j['refusé'], j['différent']), ([], []))
        self.assertEqual({c.rsplit('/', 1)[1] for c in u.disque}, attendus)
        self.assertEqual(set(u.enregistres), attendus)
        self.assertIn('TOUT Y EST', u.sorti[-1][1])

    def test_ce_que_l_autre_fil_attend(self):
        """L'import des sons du port cherche ces quatre noms, dans ce dossier."""
        u = fabriquer()
        lancer(u)
        for nom in ('SMX_Effets', 'SMX_Ambiance', 'ATT_Lieu', 'ATT_Horizon'):
            self.assertIn(f'/Game/Aelyra/Musique/Reglages/{nom}', u.disque)

    def test_relance_sans_rien_ecraser(self):
        u = fabriquer()
        m, _ = lancer(u)
        a = u.disque[f'{m.DOSSIER}/ATT_Lieu']
        r = a.get_editor_property('attenuation')
        r.set_editor_property('falloff_distance', 1234.0)
        a.set_editor_property('attenuation', r)
        u.enregistres.clear()
        _, j = lancer(u)
        self.assertEqual(j['posé'], [])
        self.assertEqual(a.get_editor_property('attenuation').get_editor_property('falloff_distance'), 1234.0)
        self.assertEqual([x.split(' :')[0] for x in j['différent']], ['ATT_Lieu.falloff_distance'])
        self.assertEqual(u.enregistres, [])

    def test_editeur_relance(self):
        """Un éditeur neuf retrouve ce que le précédent a posé, même si son registre n'a pas encore lu le disque."""
        for registre in ('lent', 'aveugle'):
            with self.subTest(registre=registre):
                u = fabriquer()
                m, _ = lancer(u)
                avant = dict(u.disque)
                v = fabriquer(disque=u.disque, registre=registre)
                for nom in ('SoundSubmix', 'SoundAttenuation', 'SoundControlBus', 'SoundControlBusMix', 'SoundModulationParameterVolume'):
                    setattr(v, nom, getattr(u, nom))                  # le même moteur, donc les mêmes classes
                _, j = lancer(v)
                self.assertEqual(j['posé'], [])
                self.assertEqual(len(j['déjà là']), len(avant))
                self.assertTrue(all(u.disque[c] is o for c, o in avant.items()))
                self.assertEqual(v.enregistres, [])

    def test_extension_eteinte_puis_allumee(self):
        u = fabriquer(extension=False)
        m, j = lancer(u)
        self.assertEqual(set(j['posé']), {*m.SORTIES, *m.DISTANCES})
        self.assertIn('INCOMPLET', u.sorti[-1][1])
        self.assertTrue(any('Audio Modulation' in t for g, t in u.sorti if g == 'avis'))
        v = fabriquer()
        for chemin, o in u.disque.items():                                    # le même disque, l'extension en plus
            neuf = getattr(v, type(o).__name__)()
            neuf._nom = o._nom
            v.disque[chemin] = neuf
        _, j = lancer(v)
        self.assertEqual(j['refusé'], [])
        for nom, du in m.SORTIES.items():
            r = v.disque[f'{m.DOSSIER}/{nom}'].get_editor_property('output_volume_modulation')
            self.assertEqual({b.get_name() for b in r.get_editor_property('modulators')}, {'CB_Maitre', du})
            self.assertTrue(r.get_editor_property('enable_modulation'))

    def test_nom_deja_pris(self):
        u = fabriquer()
        intrus = u.SoundAttenuation()
        intrus._nom = 'CB_Musique'
        u.disque['/Game/Aelyra/Musique/Reglages/CB_Musique'] = intrus
        m, j = lancer(u)
        self.assertIs(u.disque[f'{m.DOSSIER}/CB_Musique'], intrus)
        self.assertTrue(any(x.startswith('CB_Musique : le nom est pris') for x in j['refusé']))
        self.assertTrue(any(x.startswith('CBM_Parole : il lui manque un bus') for x in j['refusé']))
        self.assertIn('CBM_Combat', j['posé'])

    def test_fabriques_muettes(self):
        m, j = lancer(fabriquer(fabriques=False))
        self.assertEqual((len(j['posé']), j['refusé']), (1 + len(m.BUS) + len(m.SORTIES) + len(m.MELANGES) + len(m.DISTANCES), []))

    def test_niveaux(self):
        u = fabriquer()
        m, _ = lancer(u)
        for nom, (niveaux, attaque, retour, duree) in m.MELANGES.items():
            mix = u.disque[f'{m.DOSSIER}/{nom}']
            self.assertEqual(mix.get_editor_property('duration'), duree)
            lu = {e.get_editor_property('bus').get_name(): e.get_editor_property('value').get_editor_property('target_value') for e in mix.get_editor_property('mix_stages')}
            self.assertEqual(set(lu), set(niveaux))
            for b, db in niveaux.items():
                self.assertAlmostEqual(lu[b], 10 ** (db / 20))
                self.assertLess(db, 0)
        self.assertNotIn('CB_Effets', m.MELANGES['CBM_Combat'][0], 'en combat, les pas du héros servent à se repérer')

    def test_distances_sensees(self):
        m, _ = lancer(fabriquer())
        portees = {n: t['attenuation_shape_extents'][0] + t['falloff_distance'] for n, t in m.DISTANCES.items()}
        self.assertEqual(portees, {'ATT_Proche': 1500.0, 'ATT_Lieu': 6000.0, 'ATT_Horizon': 40000.0})
        for t in m.DISTANCES.values():
            self.assertLess(t['lpf_frequency_at_max'], t['lpf_frequency_at_min'])
            self.assertLess(t['non_spatialized_radius_end'], t['non_spatialized_radius_start'])
            self.assertFalse(t['enable_occlusion'])


if __name__ == '__main__':
    unittest.main()
