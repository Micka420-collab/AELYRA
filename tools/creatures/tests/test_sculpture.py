# SPDX-License-Identifier: GPL-3.0-or-later
"""Sculpture et dépliage : les formes ont la bonne taille, la surface est fermée, les îlots ne se replient pas."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from creatures import sculpture as S  # noqa: E402
from personnages.maillage import Maillage  # noqa: E402


def volume(m: Maillage) -> float:
    p = m.v[m.t]
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def aretes(t):
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    return np.unique(e, axis=0, return_counts=True)[1]


def goutte(p):
    return S.fond(S.boule(p, (0, 0, 0), 10), S.capsule(p, (0, 0, 0), (18, 0, 6), 4, 1.5), 3)


BOITE = (-14, -14, -14), (24, 14, 14)


class Volumes(unittest.TestCase):
    def test_distances_connues(self):
        p = np.array([[0, 0, 0], [5, 0, 0], [0, 0, 7.0]])
        np.testing.assert_allclose(S.boule(p, (0, 0, 0), 3), [-3, 2, 4])
        np.testing.assert_allclose(S.capsule(p, (0, 0, 0), (10, 0, 0), 1, 3), [-1, -2, 6])
        np.testing.assert_allclose(S.pave(p, (0, 0, 0), (2, 2, 2)), [-2, 3, 5])
        np.testing.assert_allclose(S.tore(p, (0, 0, 0), (0, 0, 1), 5, 1), [4, -1, np.hypot(5, 7) - 1])
        np.testing.assert_allclose(S.demi_espace(p, (0, 0, 1), (0, 0, 3)), [-1, -1, 6])

    def test_ellipsoide_nul_sur_sa_surface(self):
        d = np.random.default_rng(1).normal(size=(500, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        r = np.array([9.0, 4.0, 2.0])
        self.assertLess(np.abs(S.ellipsoide(d * r, (0, 0, 0), r)).max(), 1e-9)
        self.assertTrue((S.ellipsoide(d * r * 0.9, (0, 0, 0), r) < 0).all())
        self.assertTrue((S.ellipsoide(d * r * 1.1, (0, 0, 0), r) > 0).all())

    def test_repere_tourne(self):
        m = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])           # l'axe long part vers +Y
        self.assertAlmostEqual(S.pave(np.array([[0, 6.0, 0]]), (0, 0, 0), (5, 1, 1), 0, m)[0], 1.0)

    def test_combinaisons(self):
        a, b = np.array([-1.0, 2.0, 9.0]), np.array([3.0, -2.0, 1.0])
        np.testing.assert_allclose(S.fond(a, b), [-1, -2, 1])
        np.testing.assert_allclose(S.coupe(a, b), [3, 2, 9])
        np.testing.assert_allclose(S.retire(a, b), [-1, 2, 9])
        # loin du raccord, le congé ne change rien ; au raccord, il ajoute k/4
        np.testing.assert_allclose(S.fond(a, b, 1.0), [-1, -2, 1])
        self.assertAlmostEqual(S.fond(np.zeros(1), np.zeros(1), 4.0)[0], -1.0)


class Ligne(unittest.TestCase):
    def test_repere_main_droite(self):
        a = S.Axe([(0, 0, 0), (20, 0, 0)], dos=(0, 0, 1))
        s, cote, dos, bout, r = a.situe(np.array([[5.0, 2.0, 0.0], [10.0, 0.0, 3.0], [23.0, 0.0, 0.0]]))
        np.testing.assert_allclose(s, [0.25, 0.5, 1.0], atol=1e-6)
        np.testing.assert_allclose(cote, [2, 0, 0], atol=1e-6)            # face à +X, la gauche est +Y
        np.testing.assert_allclose(dos, [0, 3, 0], atol=1e-6)
        np.testing.assert_allclose(bout, [0, 0, 3], atol=1e-6)
        np.testing.assert_allclose(r, [2, 3, 3], atol=1e-6)
        np.testing.assert_allclose(a.point(0.25, 2.0, 3.0), [5, 2, 3], atol=1e-6)

    def test_section_ovale(self):
        np.testing.assert_allclose(S.ovale(np.array([0, np.pi / 2, np.pi]), 4, 2, 2.6), [4, 2, 4])


class Extraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = S.extrait(goutte, *BOITE, 0.4)

    def test_surface_fermee_et_tournee_vers_le_dehors(self):
        self.assertEqual(set(aretes(self.m.t)), {2})
        self.assertGreater(volume(self.m), 0)

    def test_sommets_poses_sur_la_forme(self):
        self.assertLess(np.abs(goutte(self.m.v)).max(), 1e-3)

    def test_volume_d_une_boule(self):
        m = S.extrait(lambda p: S.boule(p, (1, 2, 3), 10), (-12, -12, -12), (16, 16, 16), 0.4)
        self.assertAlmostEqual(volume(m) / (4 / 3 * np.pi * 1000), 1.0, delta=0.002)

    def test_meme_resultat_a_chaque_fois(self):
        n = S.extrait(goutte, *BOITE, 0.4)
        self.assertTrue(np.array_equal(n.v, self.m.v) and np.array_equal(n.t, self.m.t))

    def test_refus(self):
        with self.assertRaisesRegex(ValueError, "touche le bord"):
            S.extrait(goutte, (-14, -14, -14), (12, 14, 14), 0.5)
        with self.assertRaisesRegex(ValueError, "aucune surface"):
            S.extrait(lambda p: S.boule(p, (0, 0, 0), 1) + 50, (-14, -14, -14), (14, 14, 14), 0.5)
        with self.assertRaisesRegex(ValueError, "trop fine"):
            S.extrait(goutte, *BOITE, 0.01)


class Depliage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import bpy
        from creatures import depliage
        bpy.ops.wm.read_factory_settings(use_empty=True)
        cls.D = depliage
        cls.haute = S.extrait(goutte, *BOITE, 0.4)
        cls.v, cls.t = depliage.allege(cls.haute, 600)

    def test_le_recalage_rend_le_volume(self):
        v, t = self.D.allege(self.haute, 600, recale=False)
        vrai = volume(self.haute)
        self.assertLessEqual(len(t), 600)
        self.assertLess(abs(volume(Maillage(self.v, self.t)) / vrai - 1), 0.2 * abs(volume(Maillage(v, t)) / vrai - 1))

    def test_deux_moities_sans_repli_a_la_bonne_echelle(self):
        r = self.D.regularise(self.t, (self.v[self.t].mean(1)[:, 1] > 0).astype(int))
        uv = self.D.deplie(self.v, self.t, r)
        grand, petit, signe = self.D.etirement_uv(self.v, self.t, uv)
        self.assertEqual(len(np.unique(signe)), 1)
        self.assertLess(np.percentile(grand, 95), 1.5)
        self.assertGreater(np.percentile(petit, 5), 0.6)

    def test_un_anneau_recoit_une_fente(self):
        r = self.D.regularise(self.t, np.digitize(self.v[self.t].mean(1)[:, 2], [-5, 5]))
        uv = self.D.deplie(self.v, self.t, r)
        grand, _, signe = self.D.etirement_uv(self.v, self.t, uv)
        self.assertEqual(len(np.unique(signe)), 1)
        self.assertLess(np.percentile(grand, 95), 1.6)

    def test_region_fermee_refusee(self):
        with self.assertRaisesRegex(ValueError, "fermée"):
            self.D.deplie(self.v, self.t, np.zeros(len(self.t), int))

    def test_piece_complete(self):
        p = self.D.sculpte("goutte", "cuir", self.haute, 400, lambda c, n: (c[:, 1] > 0).astype(int))
        l = p.leger()
        self.assertEqual(int(l.ilot.max()) + 1, 2)
        P, N, _ = p.projette(l.v, l.n)
        self.assertLess(np.abs(goutte(P)).max(), 0.05)
        self.assertGreater((N * l.n).sum(1).min(), 0.5)


if __name__ == "__main__":
    unittest.main()
