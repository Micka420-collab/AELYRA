"""Le choix du héros : cinq couches qui s'ouvrent à n'importe quel moment, et un départ calé sur le pas du Titan."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))
from audio.oeuvres import choix  # noqa: E402
from audio.partition import Morceau  # noqa: E402
from audio.theorie import hauteur  # noqa: E402

PAS = 8.0                                                # secondes entre deux pas du Titan, comme dans la scène de l'arrivée


def attaques(m: Morceau, debut: float, fin: float) -> list[tuple[str, float]]:
    """Qui commence une note strictement entre ces deux temps."""
    return [(p.nom, e.debut) for p in m.pupitres for e in p.evenements if debut + 1e-6 < e.debut < fin - 1e-6]


class Boucle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = choix.ecoles()

    def test_une_couche_par_heros_du_jeu(self):
        classes = json.loads((RACINE / 'design/data/classes.json').read_text('utf-8'))['records']
        self.assertEqual(set(choix.HEROS), {c['id'] for c in classes})
        self.assertEqual(set(self.m.couches()), {'fond', *choix.HEROS, 'tierce'})

    def test_elle_marche_au_pas_du_titan(self):
        self.assertEqual(self.m.tempo[0][1], 60)
        self.assertAlmostEqual(self.m.duree / PAS, round(self.m.duree / PAS), places=9)

    def test_le_blanc_reste_vide(self):
        """Une note, un blanc, six notes. Dans le blanc il n'y a que le pied du Titan, juste au début."""
        for a, b in choix.BLANCS:
            self.assertEqual(attaques(self.m, a, b), [])
            self.assertEqual({p.nom for p in self.m.pupitres for e in p.evenements if abs(e.debut - a) < 1e-6}, {'le pas'})

    def test_chaque_heros_dit_le_serment(self):
        """On doit reconnaître l'air chez chacun : le ré, puis sol et mi, au moins une fois, dans sa voix principale."""
        for h in choix.HEROS:
            with self.subTest(h):
                chant = next(p for p in self.m.pupitres if p.couche == h and p.role == 'chant')
                self.assertEqual([e.hauteur % 12 for e in chant.evenements][:3], [2, 7, 4 if h != 'blade' else 9])

    def test_aucun_heros_ne_se_tait_longtemps(self):
        """Le joueur peut s'arrêter sur lui à tout moment : sa couche ne laisse jamais trois secondes de vide."""
        for h in choix.HEROS:
            with self.subTest(h):
                sons = sorted((e.debut, e.debut + e.duree) for p in self.m.pupitres if p.couche == h for e in p.evenements)
                fin, vide = sons[0][0], 0.0
                for d, f in sons + [(sons[0][0] + 96.0, 0.0)]:
                    vide, fin = max(vide, d - fin), max(fin, f)
                self.assertLess(vide, 3.0)


class Gestes(unittest.TestCase):
    def test_un_salut_tombe_juste_sur_tous_les_accords(self):
        """Il sonne par-dessus la boucle, n'importe quand : ré, mi, sol et la seulement."""
        for h in choix.HEROS:
            with self.subTest(h):
                m = choix._geste(h)
                permis = {2, 4, 7, 9}
                self.assertLessEqual({e.hauteur % 12 for p in m.pupitres for e in p.evenements}, permis)
                self.assertEqual(min(e.debut for p in m.pupitres for e in p.evenements), 0.0, 'il répond tout de suite')

    def test_le_depart_partage_l_air_entre_les_cinq(self):
        serment = [(0, 'D4'), (2, 'G4'), (3, 'E4'), (4, 'A4'), (5, 'C5'), (6, 'B4'), (7, 'D5')]
        for h in choix.HEROS:
            with self.subTest(h):
                m = choix._depart(h)
                dites = {}
                for p in m.pupitres:
                    if p.couche in ('appel', 'chant'):
                        for e in p.evenements:
                            dites.setdefault((e.debut, e.hauteur % 12), set()).add(p.nom.split(',')[0])
                for t, n in serment:
                    qui = dites[(t, hauteur(n) % 12)]
                    self.assertEqual(qui, set(choix.HEROS) if t == 7 else {h} if t in (0, 6) else qui - {h})
                    self.assertTrue(qui)
                self.assertEqual({q for t, n in serment[1:5] for q in dites[(t, hauteur(n) % 12)]}, set(choix.HEROS) - {h})
                self.assertEqual(attaques(m, 0.0, 2.0), [], 'dans le blanc, seul le Titan pose le pied')
                # Le jeu joue l'appel au clic et la suite avec le Titan : rien de la suite ne peut sonner avant le pied.
                couches = {p.couche: min(e.debut for e in p.evenements) for p in reversed(m.pupitres)}
                self.assertEqual({k for k, d in couches.items() if d < choix.PIED}, {'appel'})
                self.assertEqual({f'musique.{k}' for k in couches} | {'pied'}, {b for g in choix.DEUX_TEMPS.values() for b in g})

    def test_les_reperes_disent_la_meme_chose_que_la_partition(self):
        r = choix.reperes()
        self.assertAlmostEqual(r['horloge']['boucle_s'], choix.ecoles().duree, places=6)
        self.assertEqual(r['horloge']['boucle_s'] % r['horloge']['pas_s'], 0)
        m = choix._depart('blade')
        notes = {round(e.debut - choix.PIED, 6): e.hauteur % 12 for p in m.pupitres if p.couche == 'chant' for e in p.evenements}
        self.assertEqual({t: hauteur(n) % 12 for n, t in r['depart_suite']['notes_s'].items()}, notes)
        pas = sorted(round(e.debut, 6) for p in choix.ecoles().pupitres if p.nom == 'le pas' for e in p.evenements)
        self.assertEqual(pas, [choix.PIED + PAS * k for k in range(len(pas))])


if __name__ == '__main__':
    unittest.main()
