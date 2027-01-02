"""La première arrivée à Oréa : ce que l'image attend de la musique, lu dans la partition.

Les heures viennent de la mise en scène : la voile à 32 s, douze coups dès 56 s, le treizième à 80 s, puis plus rien.
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from audio.oeuvres import arrivee  # noqa: E402

COUP = 80.0


def joue(m, *instruments: str) -> list[tuple[float, float, int]]:
    """(début, fin, hauteur) de chaque note, en secondes."""
    return sorted((m.seconde(e.debut), m.seconde(e.debut + e.duree), e.hauteur) for p in m.pupitres if p.jeu.instrument in instruments for e in p.evenements)


class Voile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.r = arrivee.la_voile(), arrivee.reperes()

    def test_le_violon_et_le_luth_s_arretent_au_treizieme(self):
        for instrument, marge in (('viele', 0.01), ('luth', 0.25)):
            self.assertLessEqual(max(f for _, f, _ in joue(self.m, instrument)), COUP + marge, instrument)

    def test_seuls_la_flute_et_deux_coups_de_trop_depassent_le_treizieme(self):
        apres = {(p.jeu.instrument, round(self.m.seconde(e.debut), 2)) for p in self.m.pupitres for e in p.evenements if self.m.seconde(e.debut) >= COUP - 0.02}
        self.assertEqual({i for i, _ in apres} - {'flute_vive', 'cadre_grave', 'cadre_clair'}, set())
        self.assertEqual(sorted(t for i, t in apres if i.startswith('cadre')), [80.33, 80.67])
        self.assertAlmostEqual(max(f for _, f, _ in joue(self.m, 'flute_vive')), 82.5, delta=1.01)

    def test_le_treizieme_rencontre_la_quinte_que_la_flute_tient(self):
        """Ré à la flûte, fa dièse frappé d'en dessous : le seul accord majeur du jeu, une seconde."""
        tenue = [h for a, b, h in joue(self.m, 'flute_vive') if a <= COUP <= b - 0.5]
        self.assertEqual({h % 12 for h in tenue}, {2})

    def test_le_violon_est_seul_pour_son_portrait(self):
        """De 58 à 60 s, on regarde le violoniste : aucun autre air ne passe devant le sien."""
        self.assertTrue([1 for a, _, _ in joue(self.m, 'viele') if 58.0 <= a < 60.0])
        self.assertFalse([1 for a, _, _ in joue(self.m, 'flute_vive') if 58.05 <= a < 59.9])

    def test_le_titan_marche_toutes_les_huit_secondes_et_manque_un_pas(self):
        self.assertEqual(self.r['scene']['pas'], list(range(0, 80, 8)))
        self.assertEqual(self.r['scene']['pas_absent'], COUP)
        self.assertEqual(self.r['scene']['coups'], [56.0 + 2 * k for k in range(12)] + [COUP])

    def test_le_silence_est_entier(self):
        """Rien entre le souffle de la flûte qui tombe et la flûte seule : le silence est une note de la partition."""
        a, b = self.r['scene']['silence']
        seule = arrivee.la_flute_seule()
        self.assertEqual((a, b), (81.5, 104.3))
        self.assertGreaterEqual(self.r['scene']['flute_seule'][0], b)
        self.assertEqual({p.jeu.instrument for p in seule.pupitres if p.evenements}, {'flute_vive'})
        self.assertEqual(seule.fautes(), [])

    def test_les_gestes_sont_ceux_de_la_partition(self):
        g = self.r['scene']['gestes']
        self.assertEqual([t for t, *_ in g['violon']['notes']], [round(a, 3) for a, _, _ in joue(self.m, 'viele')])
        self.assertTrue(all(0 <= t <= 81 for t, _ in g['grosse_caisse']['coups']))


class Fete(unittest.TestCase):
    def test_la_boucle_retombe_sur_le_pas(self):
        """Douze pas d'Oréa exactement : la musique ne se décale jamais de sa marche."""
        self.assertEqual(round(arrivee.fete().duree * 48000), 12 * 8 * 48000)

    def test_le_trou_de_halmyre_tombe_sur_un_pas(self):
        """Toutes les seize secondes, sur un pas, la mélodie se tait : c'est la place de la note absente."""
        m = arrivee.fete()
        airs = [n for i in ('flute_vive', 'viele') for n in joue(m, i)]
        for t in arrivee.reperes()['fete']['trous']:
            with self.subTest(t):
                self.assertFalse([a for a, _, _ in airs if t + 0.02 < a < t + 0.60])


if __name__ == '__main__':
    unittest.main()
