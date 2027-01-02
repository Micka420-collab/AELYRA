"""Le tissu : patrons bien maillés, coutures fermées, chute qui se répète et ne traverse rien."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[2]))

from heros.couture import TOILE, Obstacle, Vetement, controle, dans_polygone, maille  # noqa: E402
from heros.patrons import Partie, aplatit, coud, coupe, se_coupe  # noqa: E402


def boule(r=10.0, n=40):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), np.linspace(0, np.pi, n + 1)[1:-1])
    x = np.column_stack([(np.sin(v) * np.cos(u)).ravel(), (np.sin(v) * np.sin(u)).ravel(), np.cos(v).ravel()]) * r
    x = np.vstack([x, [0, 0, r], [0, 0, -r]])
    m, k = 2 * n, len(x)
    f = []
    for j in range(n - 2):
        for i in range(m):
            a, b, c, d = j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i
            f += [(a, d, c), (a, c, b)]
    f += [(k - 2, i, (i + 1) % m) for i in range(m)]
    f += [(k - 1, (n - 2) * m + (i + 1) % m, (n - 2) * m + i) for i in range(m)]
    return x, np.array(f)


def aretes(f):
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    return np.unique(e, axis=0, return_counts=True)


def cercle(r, n, c=(0, 0)):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)])


class Patrons(unittest.TestCase):
    def test_chaque_segment_du_bord_est_une_arete(self):
        # étoile rentrante et trou serré : une triangulation de Delaunay seule en saute
        a = np.linspace(0, 2 * np.pi, 90, endpoint=False)
        r = 12 + 5 * np.cos(5 * a)
        c = np.column_stack([r * np.cos(a), r * np.sin(a)])
        t = cercle(2.5, 14, (1.0, .5)) * [1.6, .7]
        P, f = maille(c, 1.1, [t])
        e, n = aretes(f)
        bord = {tuple(x) for x in e[n == 1].tolist()}
        k = 0
        for l in (c, t):
            for i in range(len(l)):
                p, q = k + i, k + (i + 1) % len(l)
                self.assertIn((min(p, q), max(p, q)), bord)
            k += len(l)
        self.assertEqual(len(bord), k, "aucun autre bord ouvert")
        self.assertEqual(int((n > 2).sum()), 0)
        d1, d2 = P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]
        s = .5 * (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
        self.assertGreater(s.min(), 0, "toutes les faces du même côté")

        def aire(q):
            return .5 * abs((q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)).sum())

        self.assertAlmostEqual(s.sum(), aire(c) - aire(t), delta=1e-6)

    def test_contour_croise_repere(self):
        self.assertEqual(se_coupe(cercle(3, 24)), 0)
        self.assertGreater(se_coupe(np.array([[0, 0], [2, 2], [2, 0], [0, 2.0]])), 0)

    def test_coupe_ouverte_refusee(self):
        x, f = boule()
        l = coupe(x, f, np.array([0, 0, 1.0]), np.array([0, 0, 1.0]))
        self.assertAlmostEqual(np.linalg.norm(l - np.roll(l, -1, 0), axis=1).sum(), 2 * np.pi * np.sqrt(99), delta=.3)
        ouvert = f[x[f].mean(1)[:, 0] < 4]
        with self.assertRaises(ValueError):
            coupe(x, ouvert, np.array([0, 0, 1.0]), np.array([0, 0, 1.0]))

    def test_couture_ferme_le_tube(self):
        h = 1.0
        n, m = 13, 9
        g, d = np.column_stack([np.zeros(m), np.arange(m)]), np.column_stack([np.full(m, 12.0), np.arange(m)])
        b, t = np.column_stack([np.linspace(0, 12, n), np.zeros(n)]), np.column_stack([np.linspace(0, 12, n), np.full(n, 8.0)])
        P, f = maille(np.vstack([b, d[1:], t[::-1][1:], g[::-1][1:-1]]), h)
        a = P[:, 0] / 12 * 2 * np.pi
        X = np.column_stack([np.cos(a), np.sin(a), P[:, 1]]) * [1.9, 1.9, 1]
        i_d = np.r_[n - 1, n + np.arange(m - 1)]
        i_g = np.r_[0, (i_d[-1] + n - 1 + 1 + np.arange(m - 2))[::-1], i_d[-1] + n - 1]
        e = np.tile([0, 0, 1.0], (len(f), 1))
        A = coud([Partie("tube", X, f, P, aplatit(X, f, e, 1, 1), {"g": i_g, "d": i_d})], [((0, "g"), (0, "d"))])
        u, c = aretes(A.f)
        self.assertEqual(int((c > 2).sum()), 0)
        bords = np.unique(u[c == 1])
        self.assertTrue(np.all((np.abs(A.x[bords, 2]) < 1e-9) | (np.abs(A.x[bords, 2] - 8) < 1e-9)), "ouvert seulement aux deux bouts")
        with self.assertRaises(ValueError):
            coud([Partie("tube", X, f, P, aplatit(X, f, e, 1, 1), {"g": i_g, "d": i_d[:-1]})], [((0, "g"), (0, "d"))])

    def test_a_plat_sans_deformer(self):
        x, f = boule(7, 12)
        c = aplatit(x, f, np.tile([0, 0, 1.0], (len(f), 1)), 1, 1)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            np.testing.assert_allclose(np.linalg.norm(c[:, i] - c[:, j], axis=1), np.linalg.norm(x[f[:, i]] - x[f[:, j]], axis=1), atol=1e-9)

    def test_points_dans_un_polygone(self):
        c = cercle(5, 60)
        self.assertEqual(dans_polygone(np.array([[0, 0], [4.9, 0], [5.2, 0], [0, -6.0]]), c).tolist(), [True, True, False, False])


class Chute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.champ = Obstacle([boule()], pas=.8, marge=5)

    def nappe(self):
        P, f = maille(cercle(17, 70), 1.5)
        x = np.column_stack([P, np.full(len(P), 11.5)])
        return Vetement(x, f, P, etoffe=TOILE)

    def test_distance_a_une_boule(self):
        p = np.random.default_rng(3).normal(size=(400, 3))
        p *= (np.random.default_rng(4).uniform(7, 14, 400) / np.linalg.norm(p, axis=1))[:, None]
        d, g = self.champ.lit(p)
        np.testing.assert_allclose(d, np.linalg.norm(p, axis=1) - 10, atol=.15)
        self.assertGreater((g * p / np.linalg.norm(p, axis=1)[:, None]).sum(1).min(), .98)

    def test_volume_epaissi_entre_deux_hauteurs(self):
        e = self.champ.enfle(1.0, 0, 20)
        p = np.array([[12.0, 0, 3.5], [12.0, 0, -3.5]])
        a, b = self.champ.lit(p)[0], e.lit(p)[0]
        self.assertAlmostEqual(a[0] - b[0], 1.0, delta=.02)
        self.assertAlmostEqual(a[1] - b[1], 0.0, delta=.02)

    def test_la_nappe_tombe_sans_traverser_ni_s_etirer(self):
        v = self.nappe().simule(self.champ, .7)
        self.assertFalse(np.isnan(v.x).any())
        self.assertGreater(np.linalg.norm(v.x, axis=1).min(), 10.1)
        moyen, p99, _ = controle(v.x, v.aretes, v.repos)
        self.assertLess(abs(moyen - 1), .03)
        self.assertLess(p99, 1.2)
        self.assertLess(v.x[:, 2].min(), 2.0, "elle est bien tombée")
        fin = v.affine().simule(self.champ, .2)
        self.assertEqual(len(fin.f), 4 * len(v.f))
        self.assertGreater(np.linalg.norm(fin.x, axis=1).min(), 10.05)

    def test_meme_entree_meme_chute(self):
        a, b = self.nappe().simule(self.champ, .25), self.nappe().simule(self.champ, .25)
        np.testing.assert_allclose(a.x, b.x, atol=1e-6)

    def test_un_point_cousu_ne_bouge_pas(self):
        v = self.nappe()
        v.attache([0, 1, 2])
        avant = v.x[:3].copy()
        v.simule(self.champ, .2)
        np.testing.assert_allclose(v.x[:3], avant, atol=1e-12)


if __name__ == "__main__":
    unittest.main()
