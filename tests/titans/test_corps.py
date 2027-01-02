"""Ce qui doit rester vrai du corps d'Ostrelle : la ville tient dessus, le quai accoste, les pieds sont à leur place, la peau plie.

    python -m unittest tests.titans.test_corps

Les maillages et les images sont fabriqués par `python -m tools.titans.corps.ostrelle` et ne sont pas suivis par git : sans eux,
tout est sauté. Les nombres sont écrits à la main, d'après la commande : le test ne demande pas au sculpteur ce qu'il doit trouver.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import unittest

try:
    import numpy as np
except ImportError as e:
    raise unittest.SkipTest(f"numpy est nécessaire : {e}")

SORTIE = Path(__file__).resolve().parents[2] / "build/titans/corps/ostrelle"
BUDGETS = {"dos": (220_000, 70_000, 20_000, 5_000), "corps": (130_000, 45_000, 14_000, 4_000), "plaques": (60_000, 20_000, 6_000, 1_500)}
PIEDS = {(x, y) for x in (432.7, 0.0, -432.7) for y in (170.0, -170.0)}
PRET = all((SORTIE / f"{n}_{k}.npz").exists() for n in BUDGETS for k in range(4))
CARAPACE, PEAU, CORNE, SEVE, OEIL = range(5)


@lru_cache(None)
def maille(nom, niveau=0):
    return dict(np.load(SORTIE / f"{nom}_{niveau}.npz"))


def bord_du_plateau(x, y):
    """Distance signée au bord de la superellipse de la ville, au premier ordre : négative dedans."""
    a, b = np.abs(x) / 208, np.abs(y) / 150
    f = np.maximum((a ** 4.5 + b ** 4.5) ** (1 / 4.5), 1e-6)
    return (f - 1) / np.hypot((a / f) ** 3.5 / 208, (b / f) ** 3.5 / 150)


def points(z, pas=1.0, zone=None):
    """Des points sur toute la surface, un tous les `pas` mètres au plus : un sommet seul laisserait passer une grande face."""
    q = z["P"][z["T"]].astype(float)
    if zone is not None:
        (x0, x1), (y0, y1) = zone
        lo, hi = q.min(1), q.max(1)
        q = q[(hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 1] > y0) & (lo[:, 1] < y1)]
    if not len(q):
        return np.zeros((0, 3))
    n = np.ceil(np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1) / pas).astype(int)
    out = []
    for k in np.unique(n):
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        s = i + j <= k
        u, v = i[s] / k, j[s] / k
        w = np.stack([1 - u - v, u, v], 1)
        out.append(np.einsum("sk,tkd->tsd", w, q[n == k]).reshape(-1, 3))
    p = np.concatenate(out)
    if zone is not None:
        p = p[(p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)]
    return p


def bords(T, n):
    a, b = np.r_[T[:, 0], T[:, 1], T[:, 2]], np.r_[T[:, 1], T[:, 2], T[:, 0]]
    u, c = np.unique(np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b), return_counts=True)
    b = u[c % 2 == 1]
    return np.unique(np.r_[b // n, b % n])


def aires(z):
    q = z["P"][z["T"]].astype(float)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    return np.linalg.norm(n, axis=1) / 2, n


@unittest.skipUnless(PRET, "lancer d'abord python -m tools.titans.corps.ostrelle")
class Maillages(unittest.TestCase):
    def test_budgets(self):
        for nom, b in BUDGETS.items():
            n = [len(maille(nom, k)["T"]) for k in range(4)]
            for k in range(4):
                self.assertLessEqual(n[k], b[k], (nom, k))
                self.assertGreater(n[k], 0.7 * b[k], (nom, k, "un budget laissé de côté"))

    def test_nombres_sains(self):
        for nom in BUDGETS:
            for k in range(4):
                z = maille(nom, k)
                for c in ("P", "N", "UV", "tangente"):
                    self.assertTrue(np.isfinite(z[c]).all(), (nom, k, c))
                self.assertEqual(z["N"].shape, (len(z["T"]), 3, 3))
                self.assertEqual(z["UV"].shape, (len(z["T"]), 3, 2))
                self.assertEqual(z["matiere"].shape, (len(z["T"]),))
                self.assertLessEqual(z["matiere"].max(), OEIL)
                self.assertTrue((z["T"].min() == 0) and (z["T"].max() == len(z["P"]) - 1), (nom, k, "sommets inutiles"))
                T = z["T"]
                self.assertTrue(((T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])).all())
                self.assertGreater(z["UV"].min(), -1e-4)
                self.assertLess(z["UV"].max(), 1.0001)
                self.assertLess(np.abs(np.linalg.norm(z["N"], axis=2) - 1).max(), 1e-2)

    def test_faces_vers_le_dehors(self):
        for nom in BUDGETS:
            for k in range(4):
                z = maille(nom, k)
                a, n = aires(z)
                s = (n * z["N"].sum(1)).sum(1) > 0
                self.assertGreater(a[s].sum() / a.sum(), 0.99 if k < 3 else 0.97, (nom, k))

    def test_bords_connus(self):
        """Les seuls trous sont là où une pièce s'enfonce dans une autre : personne ne les voit."""
        for nom in BUDGETS:
            z = maille(nom)
            b = bords(z["T"], len(z["P"]))
            vu = (z["vu"][b] > 2).mean()
            self.assertLess(vu, 0.035, (nom, len(b), "sommets de bord à découvert"))     # quelques-uns sous la lèvre des plaques du bord

    def test_silhouette_gardee(self):
        for nom in BUDGETS:
            p = maille(nom)["P"]
            for k in range(1, 4):
                q = maille(nom, k)["P"]
                e = max(np.abs(q.min(0) - p.min(0)).max(), np.abs(q.max(0) - p.max(0)).max())
                self.assertLess(e, (0, 3, 5, 14)[k], (nom, k))

    def test_dimensions(self):
        p = np.concatenate([maille(n)["P"] for n in BUDGETS])
        self.assertAlmostEqual(p[:, 0].min(), -778, delta=8)
        self.assertAlmostEqual(p[:, 0].max(), 815, delta=8)
        self.assertAlmostEqual(p[:, 2].min(), -10, delta=0.3)
        d = maille("dos")["P"]
        for x0, x1 in ((-300, -200), (-50, 50), (200, 300)):
            w = np.abs(d[(d[:, 0] > x0) & (d[:, 0] < x1), 1]).max()
            self.assertTrue(222 < w < 252, (x0, x1, w))                  # la carapace déborde en parasol, d'après l'image validée le 2 janvier
        ventre = maille("corps")["P"]
        ventre = ventre[(np.abs(ventre[:, 0]) < 300) & (np.abs(ventre[:, 1]) < 40)]
        self.assertAlmostEqual(np.median(ventre[ventre[:, 2] < 300, 2]), 179, delta=10)             # le ventre pend plus bas que les genoux


@unittest.skipUnless(PRET, "lancer d'abord python -m tools.titans.corps.ostrelle")
class Ville(unittest.TestCase):
    """La carapace ne gêne ni le pavé, ni la vue, ni la porte, ni les quais, à aucun niveau de détail."""

    def test_plateau(self):
        """Plat à 407,5 et 419,5 ; au bord, un triangle qui monte vers la carapace peut dépasser un peu, loin sous le pavé (410)."""
        for k, marge, bord in ((0, 0.12, 0.7), (1, 0.25, 0.7), (2, 1.2, 1.2)):
            p = np.concatenate([points(maille("dos", k), 2.0, ((-212, 212), (-152, 152))), points(maille("plaques", k), 2.0, ((-212, 212), (-152, 152)))])
            d = bord_du_plateau(p[:, 0], p[:, 1])
            p, d = p[(d < -1.5) & (p[:, 2] > 380)], d[(d < -1.5) & (p[:, 2] > 380)]
            haute = (p[:, 0] < -106) & (np.abs(p[:, 1]) < 110)
            basse = ~((p[:, 0] < -104) & (np.abs(p[:, 1]) < 112))
            self.assertLess(p[basse, 2].max(), 407.5 + bord, k)
            self.assertLess(p[basse & (d < -18) & ~((p[:, 0] < -98) & (np.abs(p[:, 1]) < 118)), 2].max(), 407.5 + marge, k)
            self.assertLess(p[haute, 2].max(), 419.5 + marge, k)
            # et le sol est bien là, partout
            for s, z in ((basse & (p[:, 2] > 406.9 - marge), 407.5), (haute & (p[:, 2] > 418.9 - marge), 419.5)):
                g = np.zeros((44, 32), bool)
                g[((p[s, 0] + 215) / 10).astype(int), ((p[s, 1] + 155) / 10).astype(int)] = True
                X, Y = np.meshgrid(np.arange(44) * 10 - 210, np.arange(32) * 10 - 150, indexing="ij")
                dans = bord_du_plateau(X, Y) < -9
                dans &= ((X < -112) & (np.abs(Y) < 104)) if z > 410 else ~((X < -98) & (np.abs(Y) < 118))
                self.assertTrue(g[dans].all(), (k, z, "un trou sous la ville"))

    def test_vue_degagee(self):
        """À huit mètres du bord, rien au-dessus de 409,6 ; derrière la terrasse (pavée à 422), un replat sous son pavé, et la crête seulement au-delà de -212."""
        for k, haut in ((0, 409.6), (1, 409.9), (2, 411.6)):                  # le découpage change un peu avec le nombre de fils : un demi-mètre de jeu
            p = points(maille("dos", k), 1.5, ((-212, 196), (-162, 162)))
            d = bord_du_plateau(p[:, 0], p[:, 1])
            pres, replat = (d > 0) & (d < 8), (p[:, 0] < -185) & (np.abs(p[:, 1]) < 110.5)
            self.assertLess(p[pres & ~replat, 2].max(), haut, k)
            self.assertLess(p[pres & replat, 2].max(), haut + 12, k)

    def test_collerette(self):
        z = maille("dos")
        p = points(z, 1.0, ((206, 245), (-120, 120)))
        axe = p[(np.abs(p[:, 0] - 222) < 14) & (np.abs(p[:, 1]) < 14), 2].max()
        self.assertTrue(448 <= axe <= 462, axe)
        for s in (-1, 1):
            cote = p[np.abs(p[:, 1] - s * 100) < 3, 2].max()
            self.assertTrue(400 < cote < 419, (s, cote))

    def test_porte_du_greffe(self):
        """Une paroi presque plane et verticale entre x = 208 et 210, haute de seize mètres au moins ; rien devant."""
        p = points(maille("dos"), 0.5, ((196, 214), (-9, 9)))
        p = p[(p[:, 2] > 410.3) & (p[:, 2] < 426.3)]
        mur = {}
        for x, y, z in p:
            c = (round(y), int(z))
            mur[c] = min(mur.get(c, 1e9), x)
        x = np.array([v for (y, z), v in mur.items()])
        self.assertGreater(len(x), 0.97 * 19 * 16)
        self.assertGreater(x.min(), 207.6)
        self.assertLess(x.max(), 210.4)
        self.assertLess(x.std(), 0.35)

    def test_ponton_et_barque(self):
        for zone in (((-14, 14), (-172, -150)), ((-38, -22), (150, 170))):
            for nom in ("dos", "plaques", "corps"):
                p = points(maille(nom), 1.0, zone)
                if len(p):
                    self.assertLess(p[:, 2].max(), 404.0, (nom, zone))

    def test_douze_heures(self):
        d, q = maille("dos"), maille("plaques")
        lames = set(np.unique(d["piece"][(d["piece"] > 3000) & (d["piece"] < 3100)])) | set(np.unique(q["piece"][(q["piece"] > 3000) & (q["piece"] < 3100)]))
        self.assertEqual(lames, set(range(3001, 3013)))


@unittest.skipUnless(PRET, "lancer d'abord python -m tools.titans.corps.ostrelle")
class Marche(unittest.TestCase):
    def test_semelles(self):
        """Un disque de 61 m, à plat à -10, sans rien dessous. Le centre est celui de la piste de ronde.json, dont le rayon (41 m) reste à élargir."""
        for x, y in PIEDS:
            p = points(maille("corps"), 2.0, ((x - 80, x + 80), (y - 80, y + 80)))
            s = p[p[:, 2] < -9.4]
            r = np.hypot(s[:, 0] - x, s[:, 1] - y)
            self.assertLess(r.max(), 64)
            self.assertGreater(r.max(), 58)
            g = np.zeros((40, 40), bool)
            g[((s[:, 0] - x + 80) / 4).astype(int), ((s[:, 1] - y + 80) / 4).astype(int)] = True
            X, Y = np.meshgrid(np.arange(40) * 4 - 78, np.arange(40) * 4 - 78, indexing="ij")
            self.assertGreater(g[np.hypot(X, Y) < 52].mean(), 0.98, (x, y))
        self.assertGreater(maille("corps")["P"][:, 2].min(), -10.1)

    def test_griffes(self):
        """Quatre griffes d'ivoire par pied, qui ne descendent pas sous la semelle."""
        z = maille("plaques")
        t = z["piece"] >= 8000
        self.assertEqual(len(np.unique(z["piece"][t])) * 2, 24)
        self.assertGreater(z["P"][z["T"][t]][..., 2].min(), -10.3)

    def test_poids(self):
        from tools.titans.corps.squelette import squelette
        os_ = {o.nom for o in squelette("ostrelle")}
        for k in range(4):
            z = maille("corps", k)
            w, o, noms = z["poids"], z["poids_os"], [str(n) for n in z["noms_os"]]
            self.assertLessEqual(set(noms), os_)
            self.assertEqual(w.shape, (len(z["P"]), 4))
            self.assertGreaterEqual(w.min(), 0)
            self.assertLess(np.abs(w.sum(1) - 1).max(), 1e-5)
            self.assertLess(o.max(), len(noms))
            p = z["P"]
            ventre = (np.abs(p[:, 0]) < 300) & (np.abs(p[:, 1]) < 60) & (p[:, 2] < 275)
            self.assertGreater(((o == noms.index("dos")) * w).sum(1)[ventre].min(), 0.8, "le ventre suit la carapace")
        z = maille("plaques")
        self.assertLessEqual({str(n) for n in z["noms_os"]}, os_)
        o = z["os"][z["T"]]
        self.assertTrue((o == o[:, :1]).all(), "un triangle n'a qu'un os")

    def test_la_peau_plie(self):
        """Une foulée : genoux à trente degrés, cou tourné. Aucun triangle ne se retourne en masse, aucun ne s'étire follement."""
        from tools.titans.corps import ostrelle as O
        pose = O.poser({"cuisse_avant_g": (18, 0, 0), "tibia_avant_g": (30, 0, 0), "cuisse_arriere_d": (-15, 0, 0), "tibia_arriere_d": (-25, 0, 0),
                        "cou_2": (0, 6, 0), "cou_3": (0, 6, 0), "cou_4": (4, 6, 0), "tete": (8, 8, 0), "queue_3": (0, -8, 0), "queue_5": (0, -10, 0)})
        z = maille("corps")
        a, n = aires(z)
        b, m = aires(O.deformer(z, pose))
        self.assertGreater(a[(n * m).sum(1) > 0].sum() / a.sum(), 0.985)
        r = b / np.maximum(a, 1e-3)
        self.assertLess((a * (r > 3)).sum() / a.sum(), 0.01)


@unittest.skipUnless(PRET and (SORTIE / "T_AEL_OST_Corps_M.png").exists(), "images absentes")
class Images(unittest.TestCase):
    @staticmethod
    def lire(nom):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        im = Image.open(SORTIE / f"T_AEL_OST_{nom}.png")
        im.load()                                                        # lue d'un coup, et le fichier se referme
        return im

    def test_tailles(self):
        for i in ("Dos", "Corps"):
            for c, canaux in (("BC", 3), ("N", 3), ("ORM", 3), ("M", 4)):
                im = self.lire(f"{i}_{c}")
                self.assertEqual(im.size, (4096, 4096), (i, c))
                self.assertEqual(len(im.getbands()), canaux, (i, c))

    def test_planches_sans_recouvrement(self):
        """Chaque texel n'appartient qu'à un endroit de la bête (à un pour cent près : les plis serrés)."""
        from PIL import Image, ImageDraw
        c = 4096
        for noms in (("dos",), ("corps", "plaques")):
            uv = np.concatenate([maille(n)["UV"] for n in noms]) * [c, -c] + [0, c]
            a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
            s = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
            self.assertGreater(np.abs(s[s < 0]).sum() / np.abs(s).sum(), 0.99, "des planches en miroir")
            im = Image.new("1", (c, c))
            d = ImageDraw.Draw(im)
            for q in uv:
                d.polygon([tuple(p) for p in q], fill=1)
            couvert = np.asarray(im).mean() * c * c
            self.assertGreater(couvert / (np.abs(s).sum() / 2), 0.985, noms)
            self.assertGreater(np.abs(s).sum() / 2 / c / c, 0.6, "une image à moitié vide")

    def test_relief(self):
        for i in ("Dos", "Corps"):
            n = np.asarray(self.lire(f"{i}_N").reduce(4)).astype(float) / 127.5 - 1
            self.assertLess(np.abs(n[..., :2].mean((0, 1))).max(), 0.03, i)
            self.assertGreater(n[..., 2].mean(), 0.75, i)
            v = np.asarray(self.lire(f"{i}_N"))[::8, ::8].astype(float) / 127.5 - 1
            self.assertLess(np.abs(np.linalg.norm(v, axis=2) - 1).mean(), 0.02, i)


if __name__ == "__main__":
    unittest.main()
