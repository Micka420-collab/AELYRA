"""Outils de l'atelier, sans Blender : fichiers, contours, étoffe, poids, poses et niveaux de détail."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

from modeles import SQUELETTE, boule, ecrit_squelette, personnage  # noqa: E402
from personnages import drape as D  # noqa: E402
from personnages import maillage as M  # noqa: E402
from personnages import niveaux as V  # noqa: E402
from personnages import poids as W  # noqa: E402
from personnages import poses as P  # noqa: E402
from personnages import rangement as R  # noqa: E402
from personnages.assemblage import Assemblage  # noqa: E402
from personnages.bruits import fbm  # noqa: E402
from personnages.empreintes import empreinte  # noqa: E402
from personnages.squelette import Squelette  # noqa: E402
from test_import_unreal import png  # noqa: E402


class Fichiers(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.f = Path(d.name) / "image.png"

    def lu(self, octets):
        self.f.write_bytes(octets)
        return empreinte(self.f)

    def test_metadonnees_ignorees_mais_pas_les_pixels(self):
        self.assertEqual(self.lu(png(7)), self.lu(png(7, avec_manifeste=True)))
        self.assertNotEqual(self.lu(png(7)), self.lu(png(8)))

    def test_image_tronquee_refusee(self):
        entier = png(7)
        for n in range(9, len(entier) - 4, 5):
            with self.assertRaises(ValueError, msg=f"coupée à {n} octets"):
                self.lu(entier[:n])

    def test_autre_fichier_compte_en_entier(self):
        self.assertNotEqual(self.lu(b"Kaydara FBX"), self.lu(b"Kaydara FBX "))


class Contours(unittest.TestCase):
    def setUp(self):
        a = np.linspace(0, 2 * np.pi, 400, endpoint=False)
        rond = lambda r: np.column_stack([r * np.cos(a), r * np.sin(a)])
        self.c = M.Contour(rond(10.0), [rond(3.0)])

    def test_distance_d_une_couronne(self):
        u = np.array([0.0, 2.0, 5.0, 9.0, 12.0])
        d, _, _ = self.c.distance(u, np.zeros(5))
        np.testing.assert_allclose(d, [-3, -1, 2, 1, -2], atol=0.01)

    def test_calcul_rapide_identique_au_calcul_direct(self):
        p = np.random.default_rng(1).uniform(-11, 11, (25000, 2))
        rapide = self.c.distance(p[:, 0], p[:, 1])[0]             # au-delà de 20 000 points, une grille prépare le travail
        direct = M._distance_polygone(p, self.c._a, self.c._b, self.c._s0)[0]
        self.assertLess(np.abs(rapide - direct).max(), 0.02)

    def test_simplification_reste_dans_la_tolerance(self):
        ligne = np.column_stack([np.linspace(0, 40, 600), 2 * np.sin(np.linspace(0, 9, 600))])
        s = M.simplifie(ligne, 0.1, ferme=False)
        self.assertLess(len(s), 60)
        np.testing.assert_array_equal(s[[0, -1]], ligne[[0, -1]])
        self.assertLess(np.abs(np.interp(ligne[:, 0], s[:, 0], s[:, 1]) - ligne[:, 1]).max(), 0.15)


class Surfaces(unittest.TestCase):
    def test_une_surface_continue_au_dela_de_son_bord(self):
        """Le tabard avait des normales nulles au ras du bord : l'interpolation s'y arrêtait net."""
        u, v = np.meshgrid(np.arange(12.0), np.arange(9.0), indexing="ij")
        s = M.SurfaceGrille(np.stack([u, v, 0.5 * u], -1), 0.0, 0.0, 1.0, 1.0)
        for x, y in ((11.0, 4.0), (11.4, 4.0), (0.0, 0.0), (-0.3, 8.3)):
            _, _, _, n = s.repere(np.array([x]), np.array([y]))
            self.assertAlmostEqual(float(np.linalg.norm(n)), 1.0, places=6)
            np.testing.assert_allclose(n[0], M.unitaire([-0.5, 0, 1]), atol=1e-5)
        np.testing.assert_allclose(s.P(np.array([11.4]), np.array([4.0]))[0], [11.4, 4.0, 5.7], atol=0.12)       # elle s'aplatit un peu

    def test_anneau_ferme_sans_couture_tordue(self):
        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        v, t, uv = M.tube_uv(np.column_stack([5 * np.cos(a), 5 * np.sin(a), np.sin(3 * a)]), 0.6, 8, boucle=True)
        k = 9
        np.testing.assert_allclose(v[:k], v[-k:], atol=1e-6)
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        volume = (v[t[:, 0]] * n).sum() / 6
        self.assertAlmostEqual(volume, np.pi * 0.6 ** 2 * 33, delta=4)          # positif : les faces regardent dehors


class Bruits(unittest.TestCase):
    def test_meme_graine_meme_relief(self):
        p = np.random.default_rng(3).uniform(-50, 50, (4000, 3))
        a, b = fbm(p, 0.7, 4, 11), fbm(p, 0.7, 4, 11)
        np.testing.assert_array_equal(a, b)
        self.assertGreater(np.abs(a - fbm(p, 0.7, 4, 12)).mean(), 0.05)
        self.assertTrue(np.isfinite(a).all() and np.abs(a).max() < 3)


class Rangement(unittest.TestCase):
    def test_aucun_ilot_n_en_recouvre_un_autre(self):
        import cv2
        g = np.random.default_rng(8)
        ilots = []
        for _ in range(14):
            a = np.sort(g.uniform(0, 2 * np.pi, 9))
            r = g.uniform(2, 9) * g.uniform(0.6, 1.0, 9)
            p = np.vstack([[0, 0], np.column_stack([r * np.cos(a), r * np.sin(a)])])
            t = np.array([[0, i + 1, (i + 1) % 9 + 1] for i in range(9)])
            aire = M.croix2(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
            ilots.append((p, t[aire > 1e-6]))
        m, plein = R.range_carre(ilots, grille=256, processus=2)
        self.assertGreater(plein, 0.35)
        compte = np.zeros((1024, 1024), int)
        for (p, t), x in zip(ilots, m):
            q = p @ x[:, :2].T + x[:, 2]
            self.assertTrue((q >= 0).all() and (q <= 1).all())
            im = np.zeros((1024, 1024), np.uint8)
            for tri in t:
                cv2.fillConvexPoly(im, np.round(q[tri] * 1023).astype(np.int32), 1)
            compte += im
        self.assertEqual(compte.max(), 1)


class Poids(unittest.TestCase):
    OS = ["pelvis", "spine_03", "spine_04", "spine_05", "thigh_l", "thigh_r", "calf_l", "calf_r", "head"]

    def test_chaque_melange_fait_un_partout(self):
        p = np.random.default_rng(0).uniform([-40, -30, 20], [40, 30, 190], (3000, 3))
        for f in (W.pan, W.baudrier, W.ruban):
            w = f(p)
            np.testing.assert_allclose(sum(w.values()), 1.0, atol=1e-9, err_msg=f.__name__)
            self.assertTrue(all((x >= 0).all() for x in w.values()))
            i, q = W.limite(w, len(p), self.OS)
            np.testing.assert_allclose(q.sum(1), 1.0, atol=1e-9)
            self.assertEqual(i.shape, (3000, W.INFLUENCES))

    def test_tabard_symetrique(self):
        p = np.random.default_rng(1).uniform([-30, -20, 40], [30, 20, 105], (500, 3))
        a, b = W.pan(p), W.pan(p * [-1, 1, 1])
        np.testing.assert_allclose(a["thigh_l"], b["thigh_r"], atol=1e-9)

    def test_plus_de_quatre_os(self):
        w = {n: np.full(3, x) for n, x in zip(self.OS, (0.3, 0.25, 0.2, 0.15, 0.1))}
        i, q = W.limite(w, 3, self.OS)
        self.assertNotIn(self.OS.index("thigh_l"), i[0])
        np.testing.assert_allclose(q[0], np.array([0.3, 0.25, 0.2, 0.15]) / 0.9)

    def test_os_inconnu_et_sommet_oublie(self):
        with self.assertRaises(KeyError):
            W.limite({"tentacule_01": np.ones(2)}, 2, self.OS)
        with self.assertRaises(ValueError):
            W.limite({"head": np.array([1.0, 0.0])}, 2, self.OS)


class Etoffe(unittest.TestCase):
    def tombe(self):
        v, t = boule(8.0, 24)
        champ = D.Champ([-20, -20, -20], [20, 20, 20], 1.0).ajoute_maillage(v, t)
        x = np.linspace(-12, 12, 25)
        p = np.stack([*np.meshgrid(x, x, indexing="ij"), np.full((25, 25), 9.5)], -1)
        epingles = np.zeros((25, 25), bool)
        return D.drape(p, epingles, champ, 1.0, 1.0, images=40)

    def test_un_pan_se_pose_sur_une_boule(self):
        q = self.tombe()
        self.assertGreater(np.linalg.norm(q, axis=-1).min(), 7.6)                   # ne la traverse pas
        self.assertLess(q[0, 0, 2], 0)                                              # les coins retombent
        l = np.linalg.norm(np.diff(q, axis=0), axis=-1)
        self.assertLess(np.abs(l - 1).mean(), 0.05)                                 # et l'étoffe ne s'étire pas

    def test_toujours_le_meme_pli(self):
        np.testing.assert_array_equal(self.tombe(), self.tombe())


class Poses(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.sq = Squelette(ecrit_squelette(Path(d.name) / "sq.json"))
        self.a = personnage(self.sq)

    def test_repos_ne_change_rien(self):
        b = P.deforme(self.a, self.sq, P.repos(self.sq))
        np.testing.assert_allclose(b.v, self.a.v, atol=1e-9)
        np.testing.assert_allclose(P.etirement(self.a, b), 1.0, atol=1e-6)

    def test_seule_la_descendance_bouge(self):
        g0 = P.repos(self.sq)
        g = P.tourne(self.sq, g0, "bras", (0, 1, 0), 40)
        for n in SQUELETTE:
            egal = np.allclose(g[n], g0[n])
            self.assertEqual(egal, n not in ("bras", "main"), n)
        np.testing.assert_allclose(g["bras"][:3, 3], g0["bras"][:3, 3], atol=1e-9)

    def test_corps_rigide_garde_ses_longueurs(self):
        b = P.deforme(self.a, self.sq, P.tourne(self.sq, P.repos(self.sq), "racine", (1, 2, 3), 77))
        np.testing.assert_allclose(P.etirement(self.a, b), 1.0, atol=1e-6)
        self.assertGreater(np.abs(b.v - self.a.v).max(), 10)


class Niveaux(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dossier = Path(d.name)
        self.a = personnage(Squelette(ecrit_squelette(self.dossier / "sq.json")))

    def test_budget_tenu_avec_les_sommets_d_origine(self):
        origine = {tuple(np.round(x, 9)) for x in np.column_stack([self.a.v, self.a.n, self.a.uv, self.a.w])}
        avant = 0.0
        for budget in (1200, 500, 160):
            b, erreur = V.reduit(self.a, V.Niveau(budget))
            self.assertLessEqual(len(b.t), budget)
            self.assertGreater(len(b.t), 0.6 * budget)
            self.assertGreater(erreur, avant)
            avant = erreur
            self.assertTrue({tuple(np.round(x, 9)) for x in np.column_stack([b.v, b.n, b.uv, b.w])} <= origine)
            q = b.v[b.t]
            self.assertGreater(np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).min(), 1e-5)
            # la boule du buste ne rétrécit pas de plus que l'erreur annoncée
            r = np.linalg.norm(q[b.piece == 0].mean(1) - [0, 0, 100], axis=1)
            self.assertGreater(r.min(), 20 - 3 * erreur - 0.2)

    def test_petites_pieces_retirees_de_loin(self):
        b, _ = V.reduit(self.a, V.Niveau(500, sans=("boucle",)))
        self.assertNotIn(self.a.noms.index("boucle_1"), b.piece)

    def test_budget_impossible(self):
        with self.assertRaisesRegex(RuntimeError, "impossible à tenir"):
            V.reduit(self.a, V.Niveau(1))

    def test_enregistre_puis_rouvre(self):
        self.a.enregistre(self.dossier / "a.npz")
        b = Assemblage.ouvre(self.dossier / "a.npz")
        np.testing.assert_array_equal(b.t, self.a.t)
        np.testing.assert_array_equal(b.w, self.a.w)
        self.assertEqual((b.noms, b.jeux, b.noms_os), (self.a.noms, self.a.jeux, self.a.noms_os))


if __name__ == "__main__":
    unittest.main()
