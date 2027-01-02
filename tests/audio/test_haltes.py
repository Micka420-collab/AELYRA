"""Les cinq haltes du choix : elles bouclent avec la musique, répondent à chaque pas, et gardent leurs deux secrets."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from unittest import mock

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))
from audio import droits, scene  # noqa: E402
from audio.moteur.base import SR  # noqa: E402
from audio.moteur.mesure import crete_vraie, raccord  # noqa: E402
from audio.oeuvres import choix, haltes, matiere  # noqa: E402
from audio.theorie import SERMENT, accord, hauteur  # noqa: E402

JUSTES = (2, 4, 7, 9)                                    # ré, mi, sol, la


def note(hz: float) -> float:
    return 69 + 12 * float(np.log2(hz / 440.0))


class SonsDEssai:
    """Aucun vrai son dans le dépôt : chaque prise devient ici un petit choc de 620 Hz, et l'on retient son nom et sa vitesse."""

    def __init__(self):
        self.ouverts: set[str] = set()

    def son(self, nom: str) -> Path:
        return Path('sons') / nom

    def charger(self, nom, depuis=0.0, duree=None, vitesse=1.0) -> np.ndarray:
        nom = Path(nom).as_posix()
        self.ouverts.add(nom if nom.startswith('sons/') else f'prises/{nom}')
        long = 20.0 if any(k in nom for k in ('ressac', 'insectes', 'oiseaux', 'grillon', 'cimes')) else 1.5
        t = np.arange(int(long * SR)) / SR
        x = np.sin(2 * np.pi * 620.0 * vitesse * t) * (1.0 if long > 1 else np.exp(-t * 14))
        return np.stack([x, x], 1)

    def __enter__(self):
        self.pieces = [mock.patch.object(m, n, getattr(self, n)) for m, n in ((scene, 'charger'), (haltes, 'charger'), (matiere, 'charger'), (haltes, 'son'), (matiere, 'son'))]
        for p in self.pieces:
            p.start()
        haltes._partiel.cache_clear()
        return self

    def __exit__(self, *_):
        for p in self.pieces:
            p.stop()
        haltes._partiel.cache_clear()


class Horloge(unittest.TestCase):
    def test_un_lieu_par_heros_sur_une_vraie_halte_de_la_route(self):
        self.assertEqual(tuple(haltes.HALTES), choix.HEROS)
        carte = (RACINE / 'design/data/world/land.json').read_text('utf-8')
        for h in haltes.HALTES.values():
            self.assertIn(f'"{h.stop}"', carte)

    def test_la_meme_horloge_que_la_musique(self):
        m = choix.ecoles()
        self.assertAlmostEqual(haltes.DUREE, m.duree, places=9)
        pieds = [e.debut * 60 / m.tempo[0][1] for p in m.pupitres if p.nom == 'le pas' for e in p.evenements]
        self.assertEqual(list(haltes.PIEDS), [round(t, 6) for t in sorted(pieds)], 'le lieu répond au pied qu’on entend dans la musique')

    def test_un_fond_referme_sans_couture(self):
        t = np.arange(37 * SR) / SR
        houle = np.random.default_rng(1).standard_normal((len(t), 2)) * (0.1 * (1.2 + np.sin(t))[:, None])
        y = haltes.tapis(houle)
        self.assertEqual(len(y), 96 * SR)
        self.assertLess(raccord(y)['saut'], 2.0)        # un bruit blanc saute de lui-même d'environ 1
        fort_ = [float(np.sqrt(np.mean(y[i:i + SR] ** 2))) for i in range(0, len(y), SR)]
        self.assertLess(max(fort_) / min(fort_), 15)       # la houle respire ; un raccord raté laisserait un trou
        with self.assertRaises(ValueError):
            haltes.tapis(houle[:10 * SR])

    def test_une_resonance_passe_la_couture(self):
        x = np.zeros((108 * SR, 2))
        x[97 * SR] = 1.0
        y = haltes.refermer(x)
        self.assertEqual((len(y), float(y[SR, 0])), (96 * SR, 1.0))


class Lieux(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes, cls.ouverts = {}, set()
        with SonsDEssai() as s:
            for h in haltes.HALTES:
                cls.scenes[h] = haltes.halte(h)
            haltes.une_reponse('blade', 2)
            cls.ouverts = s.ouverts

    def test_chaque_pas_recoit_une_reponse(self):
        for h, s in self.scenes.items():
            with self.subTest(h):
                pas = [x['t'] for x in s.sources if x['bus'] == 'pas' and x['note'] == 'le pas d’Oréa']
                self.assertEqual(pas, list(haltes.PIEDS))
                for t in haltes.PIEDS:
                    ici = [x['t'] - t for x in s.sources if x['bus'] == 'reponse' and t <= x['t'] < t + 8]
                    self.assertTrue(ici and min(ici) > 0.0, 'la réponse vient après le pied, jamais avant')
                    self.assertLess(max(ici), 3.0)

    def test_toutes_les_pistes_durent_un_tour(self):
        for h, s in self.scenes.items():
            for k, x in s.bus.items():
                with self.subTest(f'{h}.{k}'):
                    self.assertEqual(x.shape, (96 * SR, 2))

    def test_chaque_son_a_sa_fiche_de_droits(self):
        self.assertGreater(len(self.ouverts), 60)
        self.assertTrue(droits.credits(self.ouverts))

    def test_le_deuxieme_verre_se_tait(self):
        """C'est la place de la note que le monde a oubliée : huit verres, sept notes, et rien pour dire pourquoi."""
        voulu = [None if v.id == 'halmyre' else hauteur(v.note) % 12 for v in SERMENT]
        self.assertEqual([None if hz is None else round(note(hz)) % 12 for hz in haltes.VERRES], voulu)
        self.assertIsNone(haltes.VERRES[haltes.MUET - 1])
        self.assertEqual(haltes.reperes()['haltes']['necromancer']['verre_muet'], haltes.MUET)

    def test_le_rire_ne_vient_qu_une_fois(self):
        rires = [x['t'] for x in self.scenes['staff'].sources if x['bus'] == 'rire']
        self.assertEqual(rires, [haltes.RIRE])
        self.assertGreater((haltes.RIRE - haltes.PIEDS[0]) % 8.0, 4.0, 'longtemps après le pas')
        self.assertFalse([h for h, s in self.scenes.items() if h != 'staff' and 'rire' in s.bus])


class Accord(unittest.TestCase):
    def test_un_petit_choc_tombe_sur_re_mi_sol_ou_la(self):
        with SonsDEssai():
            for v in (0.66, 0.83, 1.0, 1.21):
                x = haltes.accorde('interface/bois_pose_01.wav', v)[:, 0]
                s = np.abs(np.fft.rfft(x, 1 << 17))
                n = note(float(np.argmax(s)) * SR / (1 << 17))
                with self.subTest(v):
                    self.assertIn(round(n) % 12, JUSTES)
                    self.assertLess(abs(n - round(n)), 0.05)

    def test_feutrer_rabote_la_pointe_et_garde_le_corps(self):
        t = np.arange(SR) / SR
        x = np.stack([np.sin(2 * np.pi * 500 * t) * np.exp(-t * 200)] * 2, 1)
        y = haltes.feutrer(x)
        self.assertGreater(crete_vraie(x), scene.fort(x) + 18.0)
        self.assertLess(crete_vraie(y), scene.fort(x) + 17.01)
        self.assertGreater(np.abs(y[SR // 50:SR // 20]).max(), 0.5 * np.abs(x[SR // 50:SR // 20]).max())


class Entree(unittest.TestCase):
    def setUp(self):
        self.m = haltes.le_sifflet()

    def test_la_partition_est_juste(self):
        self.assertEqual((self.m.fautes(), self.m.frottements(0.9), self.m.hors_accord()), ([], [], []))
        self.assertNotIn(6, {e.hauteur % 12 for p in self.m.pupitres for e in p.evenements}, 'la note manquante ne se siffle pas')

    def test_il_repart_avec_le_pied_et_l_orchestre_avec_lui(self):
        siffle = sorted(e.debut for p in self.m.pupitres if p.couche == 'siffle' for e in p.evenements)
        orchestre = [e.debut for p in self.m.pupitres if p.couche == 'orchestre' for e in p.evenements]
        seconde = 3.0                                     # trois temps par seconde
        self.assertIn(8.0 * seconde, [round(d, 6) for d in siffle])
        self.assertEqual(round(min(orchestre), 6), 8.0 * seconde)
        depart = haltes.reperes()['entree']['la_musique_du_choix_part_a_s']
        self.assertLess(max(siffle + orchestre), depart * seconde)
        self.assertEqual(depart + haltes.PIEDS[0], 16.0, 'le premier pied de la musique est le troisième pas de la route')

    def test_la_route_finit_sur_l_accord_qui_ouvre_la_musique(self):
        self.assertEqual(set(accord('Asus4')[0]), set(accord(choix.GRILLE.split()[0])[0]))

    def test_les_reperes_ne_disent_pas_qui_siffle(self):
        texte = json.dumps(haltes.reperes(), ensure_ascii=False).lower()
        for mot in ('vadrille', 'treize', 'halmyre'):
            self.assertNotIn(mot, texte)


if __name__ == '__main__':
    unittest.main()
