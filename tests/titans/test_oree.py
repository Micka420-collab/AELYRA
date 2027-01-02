"""Ce qui doit rester vrai du Titan d'Oréa : des motifs sans couture, des planches sans chevauchement, des repères exacts, de la vie posée où l'on ne marche pas.

    python -m unittest tests.titans.test_oree

Ni Blender ni les volumes de la carte ne sont nécessaires : tout se vérifie sur de petites formes inventées ici.
"""
from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

if not all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "numba", "PIL", "skimage")):
    raise unittest.SkipTest("il faut numpy, scipy, numba, pillow et scikit-image, comme pour sculpter")

import numpy as np

from PIL import Image

from tools.titans.oree import ajuster, corps as CO, de_pres, habiller as H, leger, lieux, livrer, socle, sol, tete as T, vie


def volume(P, F):
    """Volume signé : positif quand les faces regardent dehors."""
    a, b, c = (P[F[:, k]] for k in range(3))
    return float((a * np.cross(b, c)).sum() / 6)


class DePres(unittest.TestCase):
    """Les quatre matières vues de tout près se répètent : une couture se verrait tous les quatre mètres."""

    def test_sans_couture_et_neutre(self):
        for nom in de_pres.TAILLES:
            with self.subTest(nom):
                D, N, relief = de_pres.image(nom, 256)
                D, n = D.astype(float), N / 127.5 - 1
                for axe in (0, 1):
                    saut = np.abs(np.take(D, 0, axe) - np.take(D, -1, axe)).mean()
                    dedans = np.abs(np.diff(D, axis=axe)).mean()
                    self.assertLess(saut, 1.35 * dedans + 1, f"couture sur l'axe {axe}")
                self.assertAlmostEqual(D[..., 0].mean(), 127.5, delta=3)           # la clarté moyenne ne change pas celle du Titan
                self.assertLess(np.abs(np.linalg.norm(n, axis=2) - 1).max(), .03)
                self.assertGreater(n[..., 2].min(), 0)
                self.assertTrue(.01 < relief < .12, relief)

    def test_le_vert_descend(self):
        """Convention DirectX : sur une pente qui monte vers le bas de l'image, le vert passe sous la moitié."""
        D, N, _ = de_pres.image("Corne", 256)
        h = D[..., 2].astype(float)
        pente = np.roll(h, -1, 0) - np.roll(h, 1, 0)
        q = np.abs(pente) > np.percentile(np.abs(pente), 90)
        self.assertLess(np.corrcoef(pente[q], N[..., 1][q].astype(float))[0, 1], -.5)


class Planches(unittest.TestCase):
    def test_ilots_ranges_sans_se_toucher(self):
        rng = np.random.default_rng(1)
        B = np.exp(rng.normal(2.2, .8, (60, 2)))
        ilot = np.repeat(np.arange(60), 2)
        UV = np.concatenate([[[[0, 0], [b[0], 0], [b[0], b[1]]], [[0, 0], [b[0], b[1]], [0, b[1]]]] for b in B]).astype(float)
        U, cote = H.ranger(UV, ilot, B)
        self.assertTrue((U >= 0).all() and (U <= 1).all())
        bas = np.array([U[ilot == i].min((0, 1)) for i in range(60)]) * cote
        haut = np.array([U[ilot == i].max((0, 1)) for i in range(60)]) * cote
        for i in range(60):                                              # deux îlots quelconques sont toujours séparés sur un axe
            s = np.maximum(bas - haut[i], bas[i] - haut).max(1)
            s[i] = 1
            self.assertGreater(s.min(), 0, i)
        aire = lambda X: ((X[:, 1, 0] - X[:, 0, 0]) * (X[:, 2, 1] - X[:, 0, 1]) - (X[:, 2, 0] - X[:, 0, 0]) * (X[:, 1, 1] - X[:, 0, 1]))
        np.testing.assert_allclose(aire(U) * cote ** 2, aire(UV), rtol=1e-9)                # un quart de tour, jamais un miroir
        self.assertGreater(B.prod(1).sum() / cote ** 2, .72)

    def test_rien_ne_deborde_quand_ca_ne_tient_pas(self):
        self.assertIsNone(H._poser(np.array([[3.0, 1.0], [3.0, 1.0]]), 2.0, 0.0))


class Reperes(unittest.TestCase):
    def test_aller_retour_de_la_carte(self):
        P = np.random.default_rng(2).normal(0, 60, (500, 3))
        np.testing.assert_allclose(T.vers_carte(T.depuis_carte(P)), P, atol=1e-9)
        np.testing.assert_allclose(T.vers_carte(T.CENTRE_TETE[None])[0], [1298.6, 289.1, 216.5], atol=.2)     # le centre convenu avec la carte

    def test_taille_reelle(self):
        a, b = T.vers_carte(np.array([[0, 0, 0], [1, 0, 0.0]]))
        self.assertAlmostEqual(np.linalg.norm(b - a), 4.9, places=6)

    def test_chaine_de_boules(self):
        pts = np.array([[0, 0, 0, 2], [10, 0, 0, 4]], float)
        d, s, axe = socle.chaine(np.array([[0, 5, 0], [10, 0, 7], [5, 0, 3], [5, 0, 0]], float), pts)
        np.testing.assert_allclose(d, [3, 3, 0, -3], atol=1e-9)
        np.testing.assert_allclose(s, [0, 1, .5, .5])
        np.testing.assert_allclose(axe[0], [1, 0, 0])

    def test_union_lisse(self):
        a, b = np.array([1.0, 5.0, 2.0]), np.array([4.0, 1.0, 2.0])
        s = socle.smin(a, b, 1.0)
        self.assertTrue((s <= np.minimum(a, b) + 1e-12).all() and (s >= np.minimum(a, b) - .25 - 1e-12).all())

    def test_sous_levre_loin_des_chutes(self):
        """La peau ajoutée sous le rebord reste derrière les trois cascades : 14 m libres de chaque côté."""
        th = np.linspace(.2, 1.2, 60)
        bord = np.column_stack([600 + 9 * np.arange(60), 440 - 4 * np.arange(60), np.linspace(180, 280, 60), th])
        c = socle.sous_levre(bord)
        d = np.linalg.norm(c[:, None, :2] - bord[None, :, :2], axis=2).min(1) - c[:, 3]
        self.assertGreater(d.min(), -6)                                  # elle s'arrête au plus 6 m devant la ligne du bord, sous la tranche
        self.assertTrue((c[:, 2] + c[:, 3] < np.interp(c[:, 0], bord[:, 0], bord[:, 2]) - 8).all())       # et jamais au-dessus du sol du rebord

    def test_miettes(self):
        F = np.array([[0, 1, 2], [1, 2, 3], [2, 3, 4], [10, 11, 12]])
        np.testing.assert_array_equal(CO.sans_miettes(F, 13, 2), F[:3])


def terrain(f, cote=160.0, n=161):
    """Un carré de peau, tourné vers le ciel, à la hauteur f(x, y)."""
    x = np.linspace(-cote / 2, cote / 2, n)
    X, Y = np.meshgrid(x, x, indexing="ij")
    i, j = np.mgrid[:n - 1, :n - 1]
    q = (i * n + j).ravel()
    F = np.concatenate([np.stack([q, q + n, q + n + 1], 1), np.stack([q, q + n + 1, q + 1], 1)]).astype(np.int32)
    return np.stack([X.ravel(), Y.ravel(), np.asarray(f(X, Y), float).ravel()], 1), F


def bande(f, large=6.0, cote=120.0):
    """Un sentier de la carte, le long de x, à la hauteur f(x)."""
    V, F = terrain(lambda x, y: f(x), cote, 61)
    V[:, 1] *= large / cote
    return V, F


class SousLesPas(unittest.TestCase):
    """La peau passe sous le sol de la carte, sans le crever ni l'avaler."""

    def test_hauteur_exacte(self):
        V, F = terrain(lambda x, y: .3 * x - .2 * y)
        rng = np.random.default_rng(6)
        S, h = rng.uniform(-60, 60, (400, 3)), rng.uniform(-3, 3, 400)
        S[:, 2] = .3 * S[:, 0] - .2 * S[:, 1] + h
        np.testing.assert_allclose(sol.sous_les_pas(S, V, F), h, atol=1e-6)
        self.assertTrue(np.isnan(sol.sous_les_pas(np.array([[300.0, 0, 0]]), V, F)).all())                 # rien dessous

    def test_deux_etages(self):
        """Un pont au-dessus d'une rue : chaque pas se mesure à son étage."""
        V, F = terrain(lambda x, y: 0 * x)
        V, F = np.concatenate([V, V + [0, 0, 8]]), np.concatenate([F, F + len(V)])
        e = sol.sous_les_pas(np.array([[3.2, 1.1, .5], [3.2, 1.1, 8.4]]), V, F)
        np.testing.assert_allclose(e, [.5, .4], atol=1e-9)

    def test_epouser(self):
        V, F = terrain(lambda x, y: 3 * np.sin(x / 9) + 2 * np.cos(y / 7))
        P, G = bande(lambda x: 1 + .02 * x)
        s = sol.Sol(P, G)
        avant = sol.sous_les_pas(P, V, F)
        self.assertGreater((avant < -.05).mean(), .2)                    # l'essai a un sens : la peau crevait bien le sentier
        M, part = s.epouser(V, F)
        e = sol.sous_les_pas(P, M, F)
        self.assertLess((e < -.02).mean(), .01)
        self.assertLess(np.percentile(e, 97), .6)                        # sans laisser le sentier en l'air
        loin = np.abs(V[:, 1]) > 30
        np.testing.assert_array_equal(M[loin], V[loin])                  # ce qui est loin des pas ne bouge pas
        self.assertGreater(part[np.abs(V[:, 1]) < 2].mean(), .7)
        np.testing.assert_array_equal(M[:, :2], V[:, :2])

    def test_degager_un_sentier_avale(self):
        V, F = terrain(lambda x, y: 12 * np.exp(-(x ** 2 + y ** 2) / 450))
        P, G = bande(lambda x: 0 * x + 2.5)
        s = sol.Sol(P, G)
        M, reste = s.degager(V, F)
        self.assertEqual(reste, 0)
        self.assertGreater(np.nanmin(sol.sous_les_pas(P + [0, 0, 1.7], M, F)), 0)                          # un héros debout a la tête dehors
        self.assertGreater(M[:, 2].min(), -9)                            # et la peau n'est pas percée pour autant

    def test_corniche(self):
        """Un sentier à flanc de peau garde sa vue : le pli du côté du vide s'abaisse, celui du côté du mur reste."""
        pli = lambda y: 11 * np.exp(-(y - 6) ** 2 / 4) + 11 * np.exp(-(y + 14) ** 2 / 4)
        V, F = terrain(lambda x, y: -y + pli(y))
        s = sol.Sol(*bande(lambda x: 0 * x))
        M = s.corniche(V, F)
        milieu = np.abs(V[:, 0]) < 40                                    # loin des deux bouts du sentier
        vide, mur = milieu & (np.abs(V[:, 1] - 6) < .6), milieu & (np.abs(V[:, 1] + 14) < .6)
        self.assertGreater(V[vide, 2].min(), 4)                          # l'essai a un sens : le pli dépassait bien les pas
        self.assertLess(M[vide, 2].max(), .8)                            # plus bas que le genou d'un héros : la vue passe
        np.testing.assert_allclose(M[mur], V[mur], atol=.05)
        np.testing.assert_array_equal(M[:, :2], V[:, :2])
        plat, G = terrain(lambda x, y: 2 * np.sin(x / 5))                # sur le plat, il n'y a pas de vide à montrer
        np.testing.assert_array_equal(s.corniche(plat, G), plat)

    def test_les_chutes_ont_leur_place(self):
        rng = np.random.default_rng(7)
        for (a, b), z0 in zip(socle.CHUTES, (191., 229., 253.)):
            M = np.column_stack([a + rng.uniform(-9, 9, 300), b + rng.uniform(-9, 9, 300), rng.uniform(z0 - 90, z0 - 42, 300)])
            N = ajuster.ecarter(M)
            self.assertGreater(np.hypot(N[:, 0] - a, N[:, 1] - b).min(), 14.0)
            np.testing.assert_array_equal(ajuster.ecarter(M + [0, 0, 120])[:, 2], M[:, 2] + 120)
            haut = np.column_stack([M[:, :2], np.full(300, z0 + 5)])
            if z0 == 253.:                                               # le rebord lui-même, d'où l'eau part, reste à sa place
                np.testing.assert_allclose(ajuster.ecarter(haut), haut, atol=1e-9)


class Legere(unittest.TestCase):
    """Oréa vue du quai : même sculpture, tournée, le cou dressé hors de la mer."""

    def test_pose(self):
        np.testing.assert_allclose(leger.pose(leger.CARTE_C[None])[0], leger.CENTRE, atol=1e-9)
        g, c = np.radians(leger.CARTE_CAP), np.radians(leger.CAP)
        nez = leger.pose(leger.CARTE_C[None] + 200 * np.array([[np.cos(g), np.sin(g), 0]]))[0] - leger.CENTRE
        np.testing.assert_allclose(nez, [200 * np.cos(c), 200 * np.sin(c), 0], atol=1e-6)                   # la tête tourne sans se déformer
        nuque = leger.pose(leger.CARTE_C[None] - 420 * np.array([[np.cos(g), np.sin(g), 0]]))[0]
        self.assertAlmostEqual(nuque[2], leger.CENTRE[2] - leger.PLONGE)

    def test_normales_de_la_pose(self):
        """La normale écrite est bien celle de la surface déformée."""
        rng = np.random.default_rng(8)
        P = leger.CARTE_C + rng.uniform(-1, 1, (200, 3)) * [380, 380, 100]
        N = T.normer(rng.normal(0, 1, (200, 3)))
        u = T.normer(np.cross(N, rng.normal(0, 1, (200, 3))))
        v = np.cross(N, u)
        M, n = leger.pose(P, N)
        h = 1e-3
        t, w = leger.pose(P + h * u) - M, leger.pose(P + h * v) - M
        vrai = T.normer(np.cross(t, w))
        self.assertGreater((vrai * n).sum(1).min(), .9999)

    def test_paupiere(self):
        P, F, c, axe, angle, _ = leger.paupiere()
        r = np.linalg.norm(P, axis=1)
        rayon = T.OEIL_R * T.ECHELLE
        self.assertGreater(r.min(), rayon + .34 * T.ECHELLE)             # elle glisse sur la cornée sans la traverser
        self.assertLess(r.max(), rayon + 1.1 * T.ECHELLE)
        self.assertLess(len(F), 4000)
        self.assertAlmostEqual(np.linalg.norm(axe), 1, places=6)
        self.assertLess(abs(axe[2]), .35)                                # l'axe suit la fente, presque à plat
        self.assertTrue(np.radians(20) < abs(angle) < np.radians(95), np.degrees(angle))


    def test_le_manifeste_connait_les_images(self):
        with tempfile.TemporaryDirectory() as d:
            for s in ("BC", "N", "ORM", "E"):
                Image.fromarray(np.zeros((8, 8, 3), np.uint8)).save(Path(d) / f"T_Oree_Arrivee_Tete_{s}.png")
            f = {x["fichier"].rsplit("_", 1)[1]: x for x in leger.images(Path(d))}
        self.assertEqual({k: (x["srvb"], x["normale"], x["cote"]) for k, x in f.items()},
                         {"BC.png": (True, False, 8), "N.png": (False, True, 8), "ORM.png": (False, False, 8), "E.png": (False, False, 8)})


class Vie(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(3)

    def test_balane_et_moule(self):
        for nom, (P, F, N, uv, c) in (("balane", vie.balane(self.rng)), ("moule", vie.moule())):
            with self.subTest(nom):
                self.assertLess(len(F), 300)
                self.assertGreater(volume(P, F), 0)
                self.assertTrue(np.isfinite(N).all() and (uv >= 0).all() and (uv <= 1).all() and (c > 0).all())
                col = uv[:, 0] * vie.N_CASES
                self.assertEqual({int(x) for x in col}, {vie.CASES[nom]})                   # aucune feuille n'emprunte la case de sa voisine

    def test_tube_regarde_dehors(self):
        pts = np.column_stack([np.zeros(6), .2 * np.arange(6) ** 1.5, np.arange(6)])
        P, F, N, uv, C = vie.tube(pts, np.full(6, .3), 8, "ecorce", .8)
        n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        q = np.linalg.norm(n, axis=1) > 1e-9
        self.assertGreater((n[q] * N[q].mean(1)).sum(1).min(), 0)

    def test_arbre_sort_de_la_pente_et_penche_au_vent(self):
        L = vie.Lot()
        vent = np.array([.6, 0, 0])
        vie.arbre(L, np.array([10.0, 20, 30]), np.array([0, .6, .8]), 8.0, "pin", vent, self.rng)
        r = L.rend()
        self.assertTrue(4.5 < np.ptp(r["P"][:, 2]) < 13)
        self.assertGreater(r["P"][:, 0].mean(), 10.8)
        self.assertLess(r["P"][:, 2].min(), 30)                          # le pied entre dans la mousse
        self.assertLess(len(r["T"]), 4500)
        np.testing.assert_allclose(np.linalg.norm(r["N"], axis=2), 1, atol=.02)
        self.assertTrue((r["C"] >= 0).all() and (r["C"] <= 1).all())

    def test_oiseau_a_sa_taille(self):
        L = vie.Lot()
        vie.oiseau(L, np.zeros(3), .7, 1.0, True, self.rng)
        r = L.rend()
        self.assertTrue(.75 < r["P"][:, 2].max() < .95 and abs(r["P"][:, 2].min()) < .05)
        self.assertLess(len(r["T"]), 320)

    def test_choisir_espace_et_respecte_le_poids(self):
        M = self.rng.uniform(0, 50, (4000, 3)) * [1, 1, 0]
        w = (M[:, 0] > 25).astype(float)
        j = vie.choisir(M, w, 30, 4.0, self.rng)
        self.assertGreater(len(j), 20)
        self.assertTrue((M[j, 0] > 25).all())
        d = np.linalg.norm(M[j][:, None] - M[j][None], axis=2) + 99 * np.eye(len(j))
        self.assertGreater(d.min(), 4.0)
        self.assertEqual(len(vie.choisir(M, 0 * w, 30, 4.0, self.rng)), 0)

    def test_planche_de_couleurs(self):
        BC, N, ORM = vie.planche(128)
        p = 128 // vie.N_CASES
        moy = {n: BC[:, i * p + 1:(i + 1) * p - 1].reshape(-1, 3).mean(0) for n, i in vie.CASES.items()}
        self.assertGreater(moy["pin"][1], moy["pin"][0] * 1.1)
        self.assertGreater(moy["erable"][0], 2 * moy["erable"][1])
        self.assertGreater(moy["blanc"].mean(), 200)
        self.assertLess(moy["moule"].mean(), 90)


class Livraison(unittest.TestCase):
    def test_arrondi_invisible(self):
        rng = np.random.default_rng(4)
        P, N, U = rng.uniform(-900, 1500, (1000, 3)), rng.normal(0, 1, (1000, 3, 3)), rng.random((1000, 3, 2))
        p, n, u = livrer.arrondir(P, N, U)
        self.assertLess(np.abs(p - P).max(), .004)
        self.assertLess(np.abs(n - N).max(), .002)
        self.assertLess(np.abs(u - U).max() * 4096, .13)                  # un huitième de pixel d'une planche 4K

    def test_coupe_equitable(self):
        rng = np.random.default_rng(5)
        P = rng.uniform(0, 100, (9000, 3))
        part = livrer.couper(P, np.arange(9000).reshape(-1, 3), 3)
        self.assertEqual(set(part), {0, 1, 2})
        self.assertLess(np.ptp(np.bincount(part)), 10)

    def test_un_bit_de_moins(self):
        a = np.arange(256, dtype=np.uint8)
        b = livrer.alleger(a)
        self.assertLessEqual(np.abs(b.astype(int) - a).max(), 1)
        self.assertEqual((b[128], b[255], len(set(b.tolist()))), (128, 255, 129))

    def test_sans_doubles(self):
        """Les importateurs jettent un triangle sur deux quand deux partagent leurs trois points : rien de tel ne doit partir."""
        T_ = np.array([[0, 1, 2], [1, 2, 0], [3, 4, 5], [3, 5, 4], [6, 7, 8], [8, 7, 9], [2, 0, 1]])
        g = livrer.sans_doubles(T_)
        self.assertEqual(g.tolist(), [True, False, False, False, True, True, False])                        # un double exact reste une fois, une lame sans épaisseur s'en va
        rng = np.random.default_rng(11)
        R = rng.integers(0, 40, (3000, 3))
        R = R[(R[:, 0] != R[:, 1]) & (R[:, 1] != R[:, 2]) & (R[:, 0] != R[:, 2])]
        reste = np.sort(R[livrer.sans_doubles(R)], 1)
        self.assertEqual(len(np.unique(reste, axis=0)), len(reste))
        self.assertGreater(len(reste), 1000)

    def test_image_sous_la_limite(self):
        rng = np.random.default_rng(9)
        n = T.normer(rng.normal(0, .25, (256 * 256, 3)) + [0, 0, 1.0])
        with tempfile.TemporaryDirectory() as d:
            Image.fromarray(((n * .5 + .5) * 255 + .5).astype(np.uint8).reshape(256, 256, 3)).save(Path(d) / "a.png")
            f = livrer.image(Path(d) / "a.png", Path(d) / "b.png", normale=True)
            self.assertEqual((f["cote"], f["octets"]), (256, (Path(d) / "b.png").stat().st_size))
            plein = np.array(Image.open(Path(d) / "b.png"))
            self.assertTrue((plein[..., 2] == 255).all())                # le bleu ne porte rien
            with mock.patch.object(livrer, "LIMITE", int(f["octets"] * .93)):
                g = livrer.image(Path(d) / "a.png", Path(d) / "c.png", normale=True)
            self.assertLess(g["octets"], f["octets"] * .93)
            self.assertLessEqual(np.abs(np.array(Image.open(Path(d) / "c.png")).astype(int) - plein).max(), 1)
            m = livrer.image(Path(d) / "a.png", Path(d) / "d.png", 128, normale=True)
            xy = np.array(Image.open(Path(d) / "d.png"))[..., :2] / 127.5 - 1
            self.assertEqual(m["cote"], 128)
            self.assertLess((xy ** 2).sum(2).max(), 1.02)                # encore une normale, pas une moyenne raccourcie

    def test_dossiers_reglables(self):
        ancien = os.environ.get("AELYRA_CARTE_TITAN")
        try:
            os.environ["AELYRA_CARTE_TITAN"] = "/ailleurs/titan/"
            self.assertEqual(lieux.carte(), "/ailleurs/titan/")
        finally:
            os.environ.pop("AELYRA_CARTE_TITAN") if ancien is None else os.environ.__setitem__("AELYRA_CARTE_TITAN", ancien)


if __name__ == "__main__":
    unittest.main()
