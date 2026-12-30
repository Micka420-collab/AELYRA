import importlib.util
import math
from pathlib import Path
import unittest

from orea_mouvement import (AXES, Pilote, cadence, derive, direction,
                            mesurer_cycle, poids_ik, sequences)


def editeur(nom):
    chemin = Path(__file__).resolve().parents[1]/'editor'/(nom+'.py')
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestsPas(unittest.TestCase):
    def setUp(self):
        self.m = {k: {'duree': .64, 'distance': 256} for k in sequences('Kwang')}
        self.m['Jog_Right']['distance'] = 192
        self.p = Pilote('Kwang', self.m)

    def test_repere(self):
        for cap, (x, y) in AXES.items():
            self.assertEqual(direction(x, y, 0, None), cap)
            self.assertEqual(direction(-y, x, 90, None), cap)
        self.assertEqual(direction(95, 100, 0, 'Fwd'), 'Fwd')
        self.assertEqual(direction(95, 100, 0, 'Right'), 'Right')
        self.assertEqual(direction(50, 100, 0, 'Fwd'), 'Right')

    def test_cycle(self):
        p = [(160-4*i, 9.) for i in range(25)] + [(160-i, 19.) for i in range(25, 61)]
        self.assertAlmostEqual(mesurer_cycle(.6, [p, p]), 240.)
        for pts in ([], [p], [p[:5], p], [p, [(0, 0)]*50]):
            with self.assertRaises(ValueError):
                mesurer_cycle(.6, pts)

    def test_cadence(self):
        self.assertAlmostEqual(cadence(256, .64, 400), 1)
        self.assertAlmostEqual(cadence(192, .64, 400), 4/3)
        for valeur in (0, math.nan, -1):
            with self.assertRaises(ValueError):
                cadence(valeur, 1, 200)

    def test_petits_pas(self):
        for v in (0., 8., 20., 60., 250.):
            self.assertAlmostEqual(400*cadence(256, .64, v), v)

    def test_departs_arrets(self):
        for cap, (x, y) in AXES.items():
            p = Pilote('Yin', self.m)
            jouer = lambda vx, vy: p.avancer(.1, vx, vy, 0, 0, False)
            self.assertEqual(jouer(0, 0).nom, 'Idle_Combat')
            self.assertEqual(jouer(x*240, y*240).nom, 'Jog_'+cap+'_Start')
            for _ in range(4):
                pas = jouer(x*400, y*400)
            self.assertEqual(pas.nom, 'Jog_'+cap)
            self.assertTrue(pas.boucle)
            self.assertGreater(pas.fondu, 0)
            self.assertAlmostEqual(pas.vitesse, 4/3 if cap == 'Right' else 1)
            self.assertEqual(jouer(0, 0).nom, 'Jog_'+cap+'_Stop')
            for _ in range(5):
                pas = jouer(0, 0)
            self.assertEqual(pas.nom, 'Idle_Combat')

    def test_saut(self):
        def pas(vz, air):
            return self.p.avancer(.08, 0, 0, vz, 0, air).nom
        self.assertEqual(pas(400, True), 'Jump_Start')
        self.assertEqual(pas(-22, True), 'Jump_Apex')
        self.assertEqual(pas(0, False), 'Jump_Land')
        self.assertEqual(pas(0, False), 'Jump_Land')
        self.assertEqual(pas(0, False), 'Idle')

    def test_repos_des_heros_a_l_allure_du_clip(self):
        # Le graphe lit la cadence au repos aussi : elle doit y valoir 1, même juste après une course.
        for vitesse in (0, 250, 600, 0, 0, 900, 0):
            for _ in range(12):
                pas = self.p.avancer(.05, vitesse, 0, 0, 0, False)
                if pas.nom == 'Idle':
                    self.assertEqual(pas.vitesse, 1.)
        self.assertEqual(pas.nom, 'Idle')

    def test_interruption(self):
        self.assertEqual(self.p.avancer(.02, 20, 0, 0, 0, False, 'Attaque').nom, 'Attaque')
        self.assertEqual(self.p.avancer(.02, 0, 0, 0, 0, False).nom, 'Jog_Fwd_Stop')

    def test_appui(self):
        self.assertEqual(derive([(0, 1), (3, 5), (0, 1)]), 5.)
        with self.assertRaises(ValueError):
            derive([(0, 0)])
        self.assertEqual(poids_ik(0, True), 0)
        self.assertEqual(poids_ik(450, False), 1)
        self.assertEqual(poids_ik(1375, False), .5)
        self.assertEqual(poids_ik(2000, False), 0)

    def test_construction(self):
        clips = {k: {'asset': '/Game/'+k} for k in sequences('Kwang')}
        texte = editeur('astra_animation').graphe('Kwang', clips, [{'os': 'foot_l'}, {'os': 'foot_r'}])
        self.assertEqual(texte.count('SequencePlayer'), len(clips))
        # Les quatre courses et le repos suivent la cadence, jamais le saut ni les départs.
        self.assertEqual(texte.count('self.AstraCadence'), 5)
        cadences = {k: 'AstraCadence' in ligne for k, ligne in zip(sequences('Kwang'), texte.splitlines()[1:])}
        self.assertEqual({k for k, suit in cadences.items() if suit}, {'Idle', *('Jog_'+d for d in AXES)})
        self.assertEqual(texte.count('bAlwaysUpdateSourcePose'), 2)
        self.assertEqual(texte.count('UseCachedPose'), 2)
        self.assertIn('ResetChildOnActivate', texte)
        self.assertIn('spine_02', texte)
        self.assertIn('bMeshSpaceRotationBlend` true', texte)
        for i, nom in enumerate(sequences('Kwang')):
            self.assertIn(f'`BlendPose_{i}` Pas{i} ', texte)
            self.assertIn(f'Pas{i} (`SequencePlayer` :`Sequence` "/Game/{nom}"', texte)
        self.assertLess(texte.index('TwoBoneIK'), texte.index('UpperBody'))
        self.assertLess(texte.index('UpperBody'), texte.index('LayeredBoneBlend'))
        self.assertLess(texte.index('LayeredBoneBlend'), texte.index('DefaultSlot'))
        self.assertEqual(texte.count('TwoBoneIK'), 2)
        self.assertEqual(texte.count('('), texte.count(')'))
        self.assertIn('DefaultSlot', texte)
        self.assertIn('AstraPoids1', texte)

    def test_mesures(self):
        m = editeur('astra_mesures')
        self.assertEqual(m.bilan(range(1, 101))['p95'], 95)
        with self.assertRaises(ValueError):
            m.bilan([1]*59)
        def rapport(phase, pluie):
            return dict(phase=phase, statut='réussi', vues={
                k: dict(conditions=[pluie], lecteur=m.LECTEURS[phase], **m.bilan([15.]*100)) for k in m.VUES})
        avant = rapport('avant', True)
        self.assertEqual(m.comparer(avant, rapport('apres', True))['duel']['moyenne'], 0.)
        with self.assertRaises(ValueError):
            m.comparer(avant, rapport('apres', False))

    def test_interdit_original(self):
        from unittest.mock import Mock, patch
        script = editeur('astra_releve')
        u = Mock()
        u.Paths.convert_relative_path_to_full.return_value = str(Path.home()/'projects/AelyraOrea')
        with self.assertRaises(RuntimeError):
            script.garde(u, script.NIVEAU)
        u.get_editor_subsystem.assert_not_called()
        u.EditorLoadingAndSavingUtils.save_map.assert_not_called()
        u.Paths.convert_relative_path_to_full.return_value = str(Path.home()/'projects/AelyraOrea-Astra')
        with patch.object(Path, 'is_file', return_value=True):
            for commande in ('', '-ModelContextProtocolPort=8000', '-ModelContextProtocolPort=80010'):
                u.SystemLibrary.get_command_line.return_value = commande
                with self.assertRaises(RuntimeError):
                    script.garde(u, script.NIVEAU)
        u.get_editor_subsystem.assert_not_called()

    def test_temps_non_physiques(self):
        m = editeur('astra_mesures')
        for dernier in (float('nan'), -4., 0., math.inf):
            with self.assertRaises(ValueError):
                m.bilan([16.]*61+[dernier])
        self.assertEqual(m.bilan([12.]*100+[90.])['sup50'], 1)
