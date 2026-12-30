"""Vérification des postes fixes et des transitions dans le temps du jeu."""
import math
import unittest

from orea_ciel import Horloge, PHASES
from orea_rythmes import POSTES, Rythme
from orea_veille import NOMS, repliques


class RythmesTest(unittest.TestCase):
    def test_six_postes_et_services_complets(self):
        self.assertEqual(set(POSTES), set(NOMS))
        lignes = set()
        for role, services in POSTES.items():
            self.assertEqual(set(services), set(PHASES) | {'Pluie', 'Brume'})
            for service in services.values():
                self.assertLessEqual(len(service.phrase), 48)
                self.assertLessEqual(len(service.tache), 21)
                self.assertLessEqual(abs(service.angle), 16.)
                self.assertTrue(.84 <= service.allure <= 1.12)
                self.assertNotIn(service.phrase, repliques(role, [], 12))
                lignes.add(service.phrase)
        self.assertEqual(len(lignes), 36)

    def test_sentier_de_la_banque(self):
        self.assertIn('fût', repliques('Lame', [], 11)[0])
        self.assertIn('Lampyrelle', repliques('Lame', ['brume'], 3)[0])
        self.assertNotEqual(repliques('Courant', [], 2)[0], repliques('Courant', [], 12)[0])
        self.assertIn('temporaire',repliques('Courant', [], 12)[-1])

    def test_quarts_aux_frontieres_de_l_horloge(self):
        horloge = Horloge()
        for role in POSTES:
            r = Rythme(role)
            for heure, phase in [(0, 'Nuit'), (2.99, 'Nuit'), (3, 'Aube'), (9, 'Jour'),
                                 (15, 'Crépuscule'), (21, 'Nuit'), (23.99, 'Nuit')]:
                horloge.hour = heure
                r.avance(horloge.phase, 0., horloge.mist(), 20., False, .05)
                self.assertIs(r.service, POSTES[role][phase])
                self.assertEqual(r.etat, 'veille' if phase == 'Nuit' else 'poste')

    def test_front_du_large_sans_oscillation(self):
        r = Rythme('Sondeur')
        for pluie, brume, temps in ((.51, 0., ''), (.6, 0., 'Pluie'), (.4, 0., 'Pluie'),
                                    (1., .78, 'Brume'), (1., .52, 'Brume'),
                                    (1., .47, 'Pluie'), (.34, .1, '')):
            r.avance('Jour', pluie, brume, 7., False, .05)
            self.assertEqual(r.temps, temps)
            self.assertEqual(r.etat, 'veille' if temps else 'poste')
            self.assertIs(r.service, POSTES['Sondeur'][temps or 'Jour'])

    def test_priorite_du_dialogue_et_reprise(self):
        r = Rythme('Phare')
        for d, parle, etat in [(4.8, False, 'veille'), (4.5, False, 'accueil'),
                               (4.8, False, 'accueil'), (1., True, 'dialogue'),
                               (2., False, 'accueil'), (5.1, True, 'veille')]:
            r.avance('Nuit', 1., 0., d, parle, .05)
            self.assertEqual(r.etat, etat)
            self.assertEqual(r.service.tache, 'Veille des mèches')

    def test_cap_au_plus_court_et_stable(self):
        r = Rythme('Sylve')
        r.avance('Jour', 0., 0., 1., True, .05)
        self.assertIsNone(r.cap(0., 30., .1, .1, .05))
        self.assertIsNone(r.cap(0., -90., 1., 0., .05))
        # Le pas tient compte du passage de 180 à -180 degrés.
        self.assertAlmostEqual(r.cap(0., 179., 0., -1., .05), 180.)
        self.assertAlmostEqual(r.cap(0., 0., 1., 0., 1.), -13.3)
        r.avance('Jour', 0., 0., 8., False, .05)
        self.assertAlmostEqual(r.cap(-117., -117., 0., 8., .05), -115.6)
        self.assertIsNone(r.cap(-117., -112., 0., 8., .05))

    def test_rampe_et_silence_apres_stabilisation(self):
        for role in POSTES:
            for phase in PHASES:
                r = Rythme(role)
                for pluie, brume, d, parole in [(1., 0., 1., False), (0., 1., 2., True),
                                                (0., 0., 14., False)]:
                    for i in range(40):
                        avant = r.vitesse
                        signal = r.avance(phase, pluie, brume, d, parole, .05)
                        self.assertTrue(math.isfinite(r.vitesse))
                        self.assertTrue(.84 <= r.vitesse <= 1.12)
                        self.assertLessEqual(abs(r.vitesse - avant), .015001)
                        if signal is not None:
                            self.assertEqual(signal, r.vitesse)
                        if i >= 20:
                            self.assertIsNone(signal)

    def test_journee_acceleree_reproductible(self):
        def simuler():
            h = Horloge()
            h.accelerate()
            r = Rythme('Guet')
            changements = []
            for i in range(2400):
                h.tick(.05)
                if r.avance(h.phase, 0., h.mist(), 7., False, .05) is not None:
                    changements.append((i, r.etat, r.service.tache, r.vitesse))
            self.assertAlmostEqual(h.hour, 12.)
            self.assertEqual(len({tache for _, _, tache, _ in changements}), 5)
            self.assertLess(len(changements), 240)
            return changements
        self.assertEqual(simuler(), simuler())


if __name__ == '__main__':
    unittest.main()
