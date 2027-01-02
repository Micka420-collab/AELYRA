"""Du papier au son, avec des instruments calculés et de fausses notes enregistrées : aucune banque n'est nécessaire.

    pip install numpy scipy soundfile
    python -m unittest discover -s tests/audio
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from audio import produire  # noqa: E402
from audio.moteur.base import SR, en_db, frequence  # noqa: E402
from audio.moteur.jeu import Jeu, Note  # noqa: E402
from audio.moteur.mesure import correlation, crete_vraie, sonie  # noqa: E402
from audio.partition import Morceau  # noqa: E402
from audio.rendu import AVANT, _voix, additionner, ecrire, melanger, pistes  # noqa: E402

BANQUES = ('AELYRA_BANQUES', 'AELYRA_RESERVE', 'AELYRA_SONS', 'AELYRA_PRISES')


def petite_boucle() -> Morceau:
    """Deux mesures, trois instruments calculés, et une note tenue par-dessus la fin."""
    m = Morceau('essai', 'Essai', 120, 2, boucle=True)
    m.pupitre('verre', 'verre', 'fond', (-2.0, 6.0)).tient(1, 8, ['D5', 'A5'], 0.4)
    m.pupitre('peau', 'grande_peau', 'vie', (0.0, 5.0)).tient(1, 1, ['D2'], 0.7).tient(2, 1, ['D2'], 0.6)
    m.pupitre('filament', 'filament', 'chant', (1.5, 4.0)).tient(2.5, 4, ['G4'], 0.6)
    return m


class Boucle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.avant = {k: os.environ.pop(k, None) for k in BANQUES}
        cls.m = petite_boucle()
        cls.b = produire.boucler(cls.m, 'exploration', 1)

    @classmethod
    def tearDownClass(cls):
        os.environ.update({k: v for k, v in cls.avant.items() if v is not None})

    def test_duree_a_l_echantillon(self):
        self.assertEqual({len(v) for v in self.b.couches.values()}, {4 * SR})

    def test_les_couches_font_le_melange(self):
        """Le jeu ouvre et ferme des couches : toutes ouvertes, il doit rendre exactement le mélange réglé."""
        somme = sum(np.asarray(v, np.float64) for v in self.b.couches.values())
        self.assertLess(float(np.abs(somme - self.b.tout()).max()), 1e-6)
        self.assertAlmostEqual(sonie(self.b.tout()), produire.NIVEAUX['exploration'], delta=0.05)
        self.assertLessEqual(crete_vraie(self.b.tout()), produire.CRETE)

    def test_la_boucle_se_referme_sans_claquer(self):
        for nom, r in self.b.mesures['raccord_saut'].items():
            self.assertLess(r, 2.0, nom)

    def test_ce_qui_deborde_revient_au_debut(self):
        """La traîne d'une boucle s'ajoute à son début, même si elle dure plus d'un tour ; l'élan d'avant le premier temps va à la fin."""
        n, a = 4 * SR, int(AVANT * SR)
        brut = np.zeros((a + n + 5 * SR, 2))
        brut[a - 10] = 0.25                  # dix échantillons avant le premier temps
        brut[a + n + 7] = 0.5                # sept échantillons après la fin
        brut[a + 2 * n + 9] = 1.0            # un tour plus loin encore
        z = _voix(self.m, brut)
        self.assertEqual(len(z), n)
        self.assertEqual({int(i): float(z[i, 0]) for i in np.flatnonzero(z[:, 0])}, {7: 0.5, 9: 1.0, n - 10: 0.25})

    def test_deux_rendus_sont_identiques(self):
        """La même partition donne les mêmes octets, sur un ou deux processus : une livraison se vérifie en la refaisant."""
        a, b = (pistes(petite_boucle(), n) for n in (1, 2))
        for k in a:
            np.testing.assert_array_equal(a[k], b[k], k)

    def test_une_piece_calculee_n_a_de_credit_pour_personne(self):
        self.assertEqual(self.b.credits, [])

    def test_le_son_s_ecrit_et_se_relit(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            f = produire.poser(self.b, Path(d))
            self.assertEqual(set(f['fichiers']), set(self.b.couches))
            for k, nom in f['fichiers'].items():
                y, sr = sf.read(str(Path(d) / nom), always_2d=True)
                self.assertEqual((sr, len(y)), (SR, 4 * SR))
                self.assertLess(float(np.abs(y - self.b.couches[k]).max()), 2 ** -22)
            self.assertEqual(json.loads((Path(d) / 'essai/essai.json').read_text('utf-8'))['couches_lufs'].keys(), self.b.couches.keys())

    def test_les_places_ouvrent_l_espace(self):
        c = correlation(melanger(additionner(self.m, pistes(self.m, 1))))
        self.assertTrue(0.0 < c < 0.98, c)


class Articule(unittest.TestCase):
    """Le moteur des lignes dansantes, sur des notes dont on connaît la hauteur exacte."""

    @classmethod
    def setUpClass(cls):
        from audio.moteur import articule, ligne
        from audio.moteur.manieres import MANIERES
        cls.avant = {k: os.environ.pop(k, None) for k in BANQUES}
        cls.dossier = tempfile.TemporaryDirectory()
        os.environ['AELYRA_BANQUES'] = cls.dossier.name
        ligne.interpretes.cache_clear()
        cls.articuler = staticmethod(articule.articuler)
        t = np.arange(4 * SR) / SR
        for instrument in ('flute_vive', 'viele', 'bec_vif'):
            m, fiches = MANIERES[instrument], []
            d = Path(cls.dossier.name) / m.famille
            d.mkdir()
            for qui in m.qui:
                for couleur in m.couleurs:
                    for h in (62.13, 69.0, 75.9):         # aucune n'est juste : c'est le moteur qui accorde
                        f = float(frequence(h))
                        x = sum(np.sin(2 * np.pi * f * k * t + k) / k for k in range(1, 9)) * 0.1
                        nom = f'{qui}_{couleur}_{round(h)}.wav'
                        ecrire(d / nom, np.stack([x, x], 1), 24)
                        fiches.append({'fichier': nom, 'qui': qui, 'couleur': couleur, 'midi': h, 'coeur': [0.4, 0.4]})
            (d / 'tenues.json').write_text(json.dumps(fiches), 'utf-8')

    @classmethod
    def tearDownClass(cls):
        from audio.moteur import ligne
        ligne.interpretes.cache_clear()
        os.environ.pop('AELYRA_BANQUES', None)
        os.environ.update({k: v for k, v in cls.avant.items() if v is not None})
        cls.dossier.cleanup()

    DROIT = {'vibrato': (0.0, 5.0, 0.3), 'justesse': 0.0}

    def jouer(self, instrument: str, notes: list[Note], duree: float) -> np.ndarray:
        return self.articuler(notes, Jeu(instrument, placement=0.0, options=dict(self.DROIT)), duree, 'essai/essai').mean(1)

    def hauteur(self, x: np.ndarray, attendue: float) -> float:
        """Écart en centièmes de demi-ton, lu sur la fondamentale."""
        n = 1 << 18
        s = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))
        f0 = float(frequence(attendue))
        bande = np.flatnonzero(np.abs(np.arange(len(s)) * SR / n / f0 - 1) < 0.06)
        k = int(bande[np.argmax(s[bande])])
        a, b, c = np.log(s[k - 1:k + 2] + 1e-12)
        return 1200 * float(np.log2((k + 0.5 * (a - c) / (a - 2 * b + c)) * SR / n / f0))

    def test_chaque_note_est_juste(self):
        for instrument in ('flute_vive', 'viele', 'bec_vif'):
            for h in (64, 69, 74, 79):
                with self.subTest(instrument=instrument, note=h):
                    x = self.jouer(instrument, [Note(0.5, 1.2, h, 0.6)], 2.5)
                    self.assertLess(abs(self.hauteur(x[int(0.9 * SR):int(1.5 * SR)], h)), 10.0)

    def test_chaque_note_part_a_l_heure(self):
        """L'oreille sent quinze millisecondes de retard dans une danse."""
        for instrument in ('flute_vive', 'viele', 'bec_vif'):
            with self.subTest(instrument):
                x = self.jouer(instrument, [Note(0.5, 0.4, 69, 0.7), Note(1.5, 0.4, 71, 0.7)], 2.5)
                for t in (0.5, 1.5):
                    z = np.abs(x[int((t - 0.3) * SR):int((t + 0.35) * SR)])
                    depart = np.flatnonzero(z > 0.1 * z.max())[0] / SR - 0.3
                    self.assertLess(abs(depart), 0.015, f'{t} s')

    def test_les_notes_detachees_respirent_et_les_liees_non(self):
        creux = {}
        for liee in (False, True):
            x = self.jouer('flute_vive', [Note(0.5, 0.5, 69, 0.7), Note(1.0, 0.5, 71, 0.7, liee=liee)], 2.0)
            n = int(0.008 * SR)
            v = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, 'same'))
            creux[liee] = float(en_db(v[int(0.95 * SR):int(1.05 * SR)].min()) - en_db(v[int(0.75 * SR):int(0.9 * SR)].mean()))
        self.assertLess(creux[False], -9.0)
        self.assertGreater(creux[True], -6.0)


if __name__ == '__main__':
    unittest.main()
