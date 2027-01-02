"""Ce qui doit rester vrai de la rue et du sol d'Ostrelle, quoi qu'on y retouche : la hauteur du sol, les emprises, les faces qu'Unreal
ne dessinerait pas, le choix des actifs, le raccord des parapets.

    python -m unittest tests.titans.test_rue
    AELYRA_LENT=1 python -m unittest tests.titans.test_rue      juge aussi le niveau 0 du sol et de tout le mobilier : une demi-minute de plus

Trois quarts de minute. Tout se vérifie sur les maillages, contre le plan relu dans `villes.json` ; sans ce plan, les tests sont
sautés. Les budgets de chaque niveau et les silhouettes sont l'affaire de `python -m tools.titans.ville.rue` et de `... .sol`.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
import importlib.util
import math
import os
from pathlib import Path
import unittest

PRET = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "skimage", "bpy"))
PLAN = Path(os.environ.get("AELYRA_VILLES", "/mnt/project-files/carte/villes/villes.json"))
LENT = os.environ.get("AELYRA_LENT", "") not in ("", "0")
if PRET:
    import numpy as np

    from tools.titans.commun.forge import lineaire
    from tools.titans.commun.matieres import MATIERES
    from tools.titans.ville import quais as Q
    from tools.titans.ville import rue as R
    from tools.titans.ville import sol as S
    from tools.titans.ville import sol_plan, sol_titan

OST = "SM_AEL_OST_"
PANNEAUX = ("Courrier", "Reviens_Vite", "Banque", "Logement", "Guilde", "Marche", "Auberge", "Ecurie")
MES_GUICHETS = ("Banque", "Logements", "Guildes", "Marche", "Auberge", "Ecurie")

# Écrit à la main, d'après la commande : l'emprise au sol en mètres, et jusqu'à quelle hauteur il faut s'y tenir. Un panneau ne tient
# dans son poteau que jusqu'à la poitrine : au-dessus, il faut bien une planche.
EMPRISES = {**{n: (0.30, 0.30, 2.6) for n in ("Lampadaire", "Lampadaire_Double")}, **{n: (0.30, 0.30, 1.5) for n in ("Tableau", *("Panneau_" + p for p in PANNEAUX))},
            "Banc_A": (1.4, 0.6, 2.6), "Banc_B": (2.0, 0.6, 2.6), **{f"Etal_{l}": (3.0, 2.0, 2.6) for l in "ABCD"}, **{"Guichet_" + n: (3.6, 2.4, 2.6) for n in MES_GUICHETS}}
HAUTEURS = {"Lampadaire": (3.75, 3.85), "Lampadaire_Double": (3.75, 3.85), "Tableau": (2.55, 2.65), "Parapet": (1.08, 1.12), "Cloture": (1.15, 1.25),
            "Cote_Avenue": (11.0, 13.0), "Cote_Ruelle": (6.8, 7.2), "Guirlande": (5.9, 6.1), **{"Panneau_" + p: (2.35, 2.50) for p in PANNEAUX}}
BUDGETS = {"Lampadaire": 3000, "Lampadaire_Double": 3000, "Parapet": 1800, **{f"Etal_{l}": 9000 for l in "ABCD"}}
JEU = 0.03                                      # un brin de paille ou un clou peut dépasser


# ------------------------------------------------------------------------------------------------ les outils
@lru_cache(None)
def piece(nom, d=0):
    return R.CATALOGUE[OST + nom].construire(d)


@lru_cache(None)
def ville():
    return sol_plan.lire()


@lru_cache(None)
def poses():
    return R.poser(ville())


def triangles(f):
    return np.concatenate([np.stack([p[:, 0], p[:, k], p[:, k + 1]], 1) for p, *_ in f.lots for k in range(1, p.shape[1] - 1)])


def tranche(f, z0, z1):
    """Les points extrêmes de ce que l'objet occupe entre deux hauteurs : ses sommets, et l'endroit où ses arêtes passent z0 et z1."""
    a = triangles(f)
    b = np.roll(a, -1, 1)
    out = [a[(a[..., 2] >= z0) & (a[..., 2] <= z1)]]
    for z in (z0, z1):
        da, db = a[..., 2] - z, b[..., 2] - z
        s = da * db < 0
        out.append(a[s] + (b[s] - a[s]) * (da[s] / (da[s] - db[s]))[:, None])
    return np.concatenate(out)


def blender(p):
    """Du repère du plan, y vers tribord, à celui des maillages."""
    return np.array([p[0], -p[1]], float)


def axe(pose):
    """La direction de l'axe X d'un actif posé, dans le repère des maillages."""
    a = -math.radians(pose["yaw_deg"])
    return np.array([math.cos(a), math.sin(a)])


def bouts(pose, longueur):
    c, u = blender(pose["p"]), axe(pose) * longueur * pose["echelle"] / 2
    return c - u, c + u


@unittest.skipUnless(PRET and PLAN.exists(), "il faut numpy, scipy, skimage, bpy et le plan des villes")
class Cas(unittest.TestCase):
    pass


# ------------------------------------------------------------------------------------------------ le sol
class Sol(Cas):
    """Le sol reste à z = 0, douze mètres en haut, à six centimètres près, et sans trou."""

    @classmethod
    def setUpClass(cls):
        cls.plan = sol_plan.plan()
        cls.niveaux = (0, 1, 2) if LENT else (1, 2)

    def dessus(self, d):
        """Les faces qui regardent le ciel."""
        for p, n, _, _, _ in S.ville(d).f.lots:
            s = n[..., 2].mean(1) > 0.5
            if s.any():
                yield p[s]

    def sous_les_pieds(self, d, P):
        """Pour chaque point, la hauteur et la matière de la plus haute des faces qui regardent le ciel (-99 et rien s'il n'y en a pas)."""
        f = S.ville(d).f
        T, M = [], []
        for p, n, _, _, m in f.lots:
            p = p[n[..., 2].mean(1) > 0.5]
            for k in range(1, p.shape[1] - 1):
                T.append(np.stack([p[:, 0], p[:, k], p[:, k + 1]], 1)), M.append(np.full(len(p), m))
        T, M = np.concatenate(T), np.concatenate(M)
        lo, hi = T[..., :2].min(1), T[..., :2].max(1)
        haut, quoi = np.full(len(P), -99.0), np.full(len(P), -1)
        for i in range(-20, 20):                                                        # par bandes de dix mètres
            q, t = np.flatnonzero((P[:, 0] >= 10 * i) & (P[:, 0] < 10 * i + 10)), np.flatnonzero((lo[:, 0] < 10 * i + 10) & (hi[:, 0] >= 10 * i))
            for j in range(0, len(q), 60):
                k = q[j:j + 60]
                a, u, v = T[t][:, 0], T[t][:, 1] - T[t][:, 0], T[t][:, 2] - T[t][:, 0]
                e = P[k][:, None] - a[None, :, :2]
                det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
                det = np.where(np.abs(det) < 1e-9, 1e-9, det)
                r, s = (e[..., 0] * v[:, 1] - e[..., 1] * v[:, 0]) / det, (u[:, 0] * e[..., 1] - u[:, 1] * e[..., 0]) / det
                z = np.where((r > -1e-4) & (s > -1e-4) & (r + s < 1.0001), a[:, 2] + r * u[:, 2] + s * v[:, 2], -99.0)
                haut[k], quoi[k] = z.max(1), M[t][z.argmax(1)]
        return haut, np.where(haut > -90, np.array(f.noms + [""])[quoi], "")

    def test_a_six_centimetres_du_plan_de_marche(self):
        for d in self.niveaux:
            for p in self.dessus(d):
                e = p[..., 2] - self.plan.z(p[..., :2].mean(1))[:, None]
                self.assertLessEqual(float(np.abs(e).max()), 0.0601, f"niveau {d}")

    def test_aucun_trou(self):
        """Sous des points tirés dans toute la ville, il y a une face, et la plus haute est au plan de marche."""
        g = np.random.default_rng(5)
        P = np.stack([g.uniform(-198, 198, 5000), g.uniform(-148, 148, 5000)], 1)
        x1, y0, y1 = self.plan.terrasse[1:]
        bord = np.maximum(np.maximum(P[:, 0] - x1, y0 - P[:, 1]), P[:, 1] - y1)          # le mur de la terrasse a son épaisseur
        P = P[(self.plan.rive(P) > 0.3) & ~self.plan.dans_rampe(P, 0.3) & (np.abs(bord) > 0.3) & (np.hypot(*P.T) > S.CADRAN["tour"] + 0.2)]
        self.assertGreater(len(P), 3500)
        for d in self.niveaux:
            haut, _ = self.sous_les_pieds(d, P)
            e = haut - self.plan.z(P)
            self.assertLess(float(np.abs(e).max()), 0.0601, f"niveau {d} : trou ou bosse près de {P[np.abs(e).argmax()].round(1)}")

    def test_le_pave_passe_sous_les_facades(self):
        """Une arcade, un porche, une entrée en retrait : derrière chaque façade on marche sur du pavé, ni dans l'herbe ni dans la terre."""
        P = np.array([h.seuil - h.devant * r + h.droite * s * h.l for h in self.plan.maisons for r in (0.3, 1.8, 3.4) for s in (-0.4, 0.0, 0.4)])
        libre = self.plan.trottoir(P) > 0.1                                             # au coin d'une rue, on est encore sur le trottoir
        for d in self.niveaux[:-1]:                                                     # au dernier niveau, les maisons cachent tout
            _, quoi = self.sous_les_pieds(d, P)
            self.assertEqual([(round(float(x)), round(float(y)), m) for (x, y), m, l in zip(P, quoi, libre) if l and m in ("herbe", "terre", "")], [], f"niveau {d}")

    def test_le_titan_affleure_ou_il_faut(self):
        """De tout un peu, jamais deux de suite, le rang de pavés entre les caniveaux ; les roches des jardins hors des potagers et des sentiers."""
        E = sol_titan.emplacements()
        genres = Counter(e[0] for e in E)
        for g, n in (("plaque", 12), ("arete", 6), ("cerne", 6), ("roche", 12)):
            self.assertGreaterEqual(genres[g], n, g)
        jardin = S.releve()
        u = np.arange(24) / 24 * 2 * np.pi
        for i, (g, c, a, t) in enumerate(E[1:]):                                         # la première est celle de la Place, sertie dans le cadran
            l, w = {"arete": (t[0] + 0.45, 0.75), "roche": (t[0], t[0])}.get(g, (t[0] + 0.35, t[0] + 0.35))
            bord = np.stack([c[0] + l * np.cos(u) * np.cos(a) - w * np.sin(u) * np.sin(a), c[1] + l * np.cos(u) * np.sin(a) + w * np.sin(u) * np.cos(a)], 1)
            if g == "roche":
                self.assertGreater(float(jardin.en(jardin.carre, bord).min()), 0.2, f"{c} mord sur un potager")
                self.assertGreater(float(self.plan.trottoir(bord).min()), 0.2, f"{c} mord sur un trottoir")
            else:
                self.assertLess(float(self.plan.chaussee(bord).max()), 0.03, f"{g} {c} déborde de la rue")
            self.assertGreater(min(float(np.hypot(*(c - o[1]))) for o in E[:i + 1]), 17, f"{g} {c} touche son voisin")

    def test_escalier_et_rampes_laisses_vides(self):
        for d in self.niveaux:
            for p in self.dessus(d):
                self.assertFalse(self.plan.dans_rampe(p[..., :2].mean(1), -0.05).any(), f"niveau {d}")

    def test_collisions_planes_et_partout(self):
        """Le plan de marche : des plaques convexes dont le dessus est exactement à 0 ou à 12."""
        g = np.random.default_rng(6)
        P = np.stack([g.uniform(-198, 198, 3000), g.uniform(-148, 148, 3000)], 1)
        P = P[(self.plan.rive(P) > 0.2) & ~self.plan.dans_rampe(P, 0.05)]
        porte = np.full(len(P), np.nan)
        for nom in S.CATALOGUE:
            for v in S.collisions(*map(int, nom.split("_")[-2:])):
                q, z = v[: len(v) // 2, :2], set(v[: len(v) // 2, 2])
                self.assertEqual(len(z), 1)
                self.assertIn(z := z.pop(), (0.0, 12.0))
                a, b = q, np.roll(q, -1, 0)
                s = np.all([(d[0] * (P[:, 1] - o[1]) - d[1] * (P[:, 0] - o[0])) >= -1e-6 for o, d in zip(a, b - a)], 0) | \
                    np.all([(d[0] * (P[:, 1] - o[1]) - d[1] * (P[:, 0] - o[0])) <= 1e-6 for o, d in zip(a, b - a)], 0)
                porte[s] = z
        self.assertTrue(np.isfinite(porte).all(), "on tomberait à travers")
        self.assertTrue((porte == self.plan.z(P)).all())

    def test_les_dalles_font_toute_la_ville(self):
        for d in self.niveaux:
            morceaux = [S.CATALOGUE[n].construire(d) for n in S.CATALOGUE]
            self.assertEqual(sum(f.triangles() for f in morceaux), S.ville(d).f.triangles())
            for f in morceaux:
                a, b = f.boite_englobante()
                self.assertLess(float((b - a)[:2].max()), 84, f.nom)
        if LENT:
            self.assertLessEqual(S.ville(0).f.triangles(), 250000)

    def test_la_place_garde_son_cadran_de_loin(self):
        """L'étoile de laiton et les quatre arcs de la Ronde se lisent du ciel, chacun sous sa couleur, jusqu'au dernier niveau : la matière
        d'une face peut se fondre dans une autre quand on s'éloigne, pas sa couleur (moyenne de la texture × teinte)."""
        moyenne = lambda nom: lineaire(MATIERES[nom]["secours"])
        vues = {k: lineaire(c) * moyenne("tuile") for k, c in S.EMAUX.items()} | {"laiton": moyenne("laiton") * lineaire("#F6E3BE")}
        for d in self.niveaux:
            f = S.ville(d).f
            aire = Counter()
            for p, _, _, c, m in f.lots:
                s = np.hypot(*p[..., :2].mean(1).T) < 26
                u, v = p[s][:, 1:-1] - p[s][:, :1], p[s][:, 2:] - p[s][:, :1]
                a = np.abs(np.cross(u, v)[..., 2]).sum(1) / 2
                t = c[s][..., :3].mean(1) * moyenne(f.noms[m])
                for k, e in vues.items():
                    aire[k] += float(a[t @ e > 0.994 * np.linalg.norm(t, axis=1) * np.linalg.norm(e)].sum())
            self.assertGreater(aire["laiton"], 60, f"niveau {d}")
            for k in S.EMAUX:
                self.assertGreater(aire[k], 8, f"niveau {d} : l'arc d'émail {k}")


# ------------------------------------------------------------------------------------------------ les emprises
class Emprises(Cas):
    def test_chacun_dans_son_carre(self):
        for nom, (l, p, z) in EMPRISES.items():
            with self.subTest(nom):
                P = np.abs(tranche(piece(nom), -1, z))
                self.assertLessEqual(float(P[:, 0].max()), l / 2 + JEU)
                self.assertLessEqual(float(P[:, 1].max()), p / 2 + JEU)

    def test_hauteurs(self):
        for nom, (a, b) in HAUTEURS.items():
            h = float(piece(nom).boite_englobante()[1][2])
            self.assertTrue(a <= h <= b, f"{nom} : {h:.2f} m")

    def test_les_pieds_au_sol(self):
        """Rien ne flotte et rien ne s'enterre."""
        for nom in (*EMPRISES, "Parapet", "Parapet_Pilier", "Cloture", "Cloture_Angle", "Portail_Terrain", "Mangeoire"):
            z = float(piece(nom).boite_englobante()[0][2])
            self.assertTrue(-0.13 <= z <= 0.03, f"{nom} : {z:.3f}")

    def test_les_cotes_laissent_passer(self):
        """Les pieds dans leur créneau, et le gabarit des caravanes libre : celles des quais, sur les deux voies."""
        P = tranche(piece("Cote_Avenue"), -1, 2.6)
        self.assertGreaterEqual(float(np.abs(P[:, 0]).min()), 7.1)
        self.assertLessEqual(float(np.abs(P[:, 0]).max()), 8.005)
        self.assertLessEqual(float(np.abs(P[:, 1]).max()), 0.455)
        caravanes = [Q.CATALOGUE[OST + n].construire(2).boite_englobante() for n in ("Caravane_A", "Caravane_B")]
        large = max(float(max(-a[1], b[1])) for a, b in caravanes)
        haute = max(float(b[2]) for _, b in caravanes)
        libre = tranche(piece("Cote_Avenue"), 0, haute + 0.2)
        self.assertGreater(float(np.abs(libre[:, 0]).min()), max(sol_plan.VOIES) + large + 0.2)
        P = tranche(piece("Cote_Ruelle"), -1, 3.0)
        self.assertGreaterEqual(float(np.abs(P[:, 0]).min()), 4.1 - 0.30)

    def test_le_portail_ouvre_de_quatre_metres_quarante(self):
        """Rien dans l'ouverture jusqu'à 2,40 m ; plus haut, les deux côtes se penchent l'une vers l'autre et l'enseigne pend."""
        P = tranche(piece("Portail_Terrain"), 0.05, 2.4)
        self.assertGreaterEqual(float(np.abs(P[:, 0]).min()), 2.2 - 0.005)

    def test_budgets_matieres_et_hasard_fixe(self):
        for nom, n in BUDGETS.items():
            self.assertLessEqual(piece(nom).triangles(), n, nom)
        for nom in ("Lampadaire", "Parapet", "Etal_D", "Cote_Ruelle", "Banc_A"):
            for d in range(4):
                self.assertLessEqual(len(piece(nom, d).noms), 6 if d < 2 else 3, f"{nom}, niveau {d}")
        for nom in ("Etal_A", "Caisse_B", "Guirlande"):                                 # deux fabrications donnent les mêmes octets
            a, b = piece(nom), R.CATALOGUE[OST + nom].construire(0)
            self.assertEqual([x.tobytes() for l in a.lots for x in l[:4]], [x.tobytes() for l in b.lots for x in l[:4]], nom)

    def test_prises(self):
        for nom, prises in {"Lampadaire": ("Balancier", "Lumiere_00"), "Lampadaire_Double": ("Balancier", "Lumiere_00", "Lumiere_01"), "Tableau": ("Aiguilles_Avant", "Reglette_00"),
                            "Etal_D": ("Marchand", "Feu_00", "Fumee_00"), "Cote_Avenue": ("Cle", "Grande_Lumiere_00"), **{"Guichet_" + n: ("Marchand", "Lumiere_00") for n in MES_GUICHETS}}.items():
            for p in prises:
                self.assertIn(p, piece(nom).prises, nom)
        for prise, actif in R.ACCROCHES.items():
            self.assertIn(actif, R.CATALOGUE)


# ------------------------------------------------------------------------------------------------ les faces
def _trameur():
    """Un tampon de profondeur : toutes les faces d'un côté, celles qu'on voit de devant de l'autre."""
    import numba

    @numba.njit(cache=False)
    def trame(q, dos, n):
        toutes, devant, dessus = np.full((n, n), 1e9), np.full((n, n), 1e9), np.zeros((n, n), np.bool_)
        for t in range(len(q)):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = q[t]
            aire = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(aire) < 1e-9:
                continue
            for j in range(max(0, int(min(ay, by, cy))), min(n - 1, int(max(ay, by, cy)) + 1) + 1):
                for i in range(max(0, int(min(ax, bx, cx))), min(n - 1, int(max(ax, bx, cx)) + 1) + 1):
                    x, y = i + 0.5, j + 0.5
                    u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / aire
                    v = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / aire
                    if u < 0 or v < 0 or u + v > 1:
                        continue
                    z = az + u * (bz - az) + v * (cz - az)
                    if z < toutes[j, i]:
                        toutes[j, i], dessus[j, i] = z, dos[t]
                    if not dos[t] and z < devant[j, i]:
                        devant[j, i] = z
        return toutes, devant, dessus
    return trame


@unittest.skipUnless(importlib.util.find_spec("numba"), "il faut numba")
class Faces(Cas):
    """Unreal ne dessine pas le dos d'une face : une paroi oubliée ou retournée, que l'aperçu montre quand même, y serait un trou."""
    TOURNE = [(4, 30), (4, 210), (18, 120), (18, 300), (38, 75), (38, 255), (62, 165), (62, 345)]      # hauteur et azimut des regards
    FACE = [(4, 90), (4, 270), (38, 90), (38, 270)]                                # ceux-ci sont ouverts en bout, où un voisin les ferme
    BOUTS = ("Parapet", "Cloture", "Guirlande")

    def creux(self, trame, f, regards, n=150):
        """La part de l'objet à travers laquelle on voit : la face la plus proche tourne le dos, et la suivante est à plus de six centimètres."""
        q = triangles(f)
        double = np.concatenate([np.tile(np.full(len(p), bool(MATIERES[f.noms[m]].get("deux_faces"))), p.shape[1] - 2) for p, _, _, _, m in f.lots])
        g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        bas, haut = q.reshape(-1, 3).min(0), q.reshape(-1, 3).max(0)
        c, r = (bas + haut) / 2, float(np.linalg.norm(haut - bas)) / 2
        vus = perces = 0
        for h, a in regards:
            h, a = math.radians(h), math.radians(a)
            w = -np.array([math.cos(a) * math.cos(h), math.sin(a) * math.cos(h), math.sin(h)])
            u = np.array([-math.sin(a), math.cos(a), 0.0])
            v = np.cross(u, w)
            P = np.stack([((q - c) @ u / r + 1) * n / 2, ((q - c) @ v / r + 1) * n / 2, (q - c) @ w], -1)
            toutes, devant, dos = trame(P, (g @ w > 0) & ~double, n)
            vus += int((toutes < 1e8).sum())
            perces += int((dos & (devant - toutes > 0.06)).sum())
        return perces / vus

    def test_aucun_objet_n_est_creux(self):
        trame = _trameur()
        for nom, a in R.CATALOGUE.items():
            nom = nom[len(OST):]
            for d in a.lods if LENT or nom.startswith(("Etal", "Guichet")) else [d for d in a.lods if d]:
                with self.subTest(piece=nom, niveau=d):
                    self.assertLess(self.creux(trame, piece(nom, d), self.FACE if nom in self.BOUTS else self.TOURNE), 0.012)


# ------------------------------------------------------------------------------------------------ choisir
class Choix(Cas):
    @classmethod
    def setUpClass(cls):
        cls.pieces = [q for q in ville()["pieces"] if q["part"] in R.PARTS]
        cls.noms = [R.choisir(q, ville()) for q in cls.pieces]

    def de(self, part):
        return [(q, n[len(OST):]) for q, n in zip(self.pieces, self.noms) if q["part"] == part]

    def guichet(self, q):
        return min(ville()["spots"], key=lambda s: math.dist(s["p"][:2], q["p"][:2]))["id"]

    def test_tout_le_plan_a_son_actif(self):
        self.assertEqual(Counter(q["part"] for q in self.pieces), Counter(lamp=167, stall=20, crate=15, sign=12, bench=7))
        connus = {*R.CATALOGUE, *Q.CATALOGUE}
        for q, n in zip(self.pieces, self.noms):
            self.assertIn(n, connus, q)
        self.assertEqual({q["part"] for q in ville()["pieces"]} - {"house"}, set(R.PARTS), "une nouvelle sorte de pièce attend son actif")
        for part in ("house", "fontaine"):
            with self.assertRaises(ValueError):
                R.choisir({"part": part, "p": [0, 0, 0], "size_m": [1, 1, 1], "variant": 0}, ville())

    def test_rien_ne_deborde_de_sa_place(self):
        """Le serveur arrête les gens à la boîte de la pièce : ce qu'on y pose doit y tenir, à portée de main."""
        for q, n in zip(self.pieces, self.noms):
            if n not in R.CATALOGUE:                                                    # les deux kiosques des quais ont leurs propres tests
                continue
            l, p, _ = q["size_m"]
            nom = n[len(OST):]
            P = np.abs(tranche(piece(nom), -1, EMPRISES.get(nom, (0, 0, 2.6))[2]))
            self.assertLessEqual(float(P[:, 0].max()), l / 2 + JEU, f"{nom} pour {q['size_m']}")
            self.assertLessEqual(float(P[:, 1].max()), p / 2 + JEU, f"{nom} pour {q['size_m']}")

    def test_chaque_guichet_a_le_sien(self):
        attendu = {"courier": "Relais_Courriers", "ferry_office": "Bureau_Reviens_Vite", "bank": "Guichet_Banque", "housing": "Guichet_Logements", "guilds": "Guichet_Guildes",
                   "market": "Guichet_Marche", "inn": "Guichet_Auberge", "stable": "Guichet_Ecurie"}
        vus = {self.guichet(q): n for q, n in self.de("stall") if not n.startswith("Etal_")}
        self.assertEqual(vus, attendu)

    def test_chaque_enseigne_dit_vrai(self):
        attendu = dict(zip(("courier", "ferry_office", "bank", "housing", "guilds", "market", "inn", "stable"), PANNEAUX))
        signes = self.de("sign")
        self.assertEqual({self.guichet(q): n for q, n in signes if n != "Tableau"}, {k: "Panneau_" + v for k, v in attendu.items()})
        self.assertEqual(sum(n == "Tableau" for _, n in signes), 4)

    def test_deux_etals_voisins_ne_vendent_pas_la_meme_chose(self):
        tour = sorted((math.atan2(q["p"][1], q["p"][0]), n) for q, n in self.de("stall") if n.startswith("Etal_"))
        noms = [n for _, n in tour]
        self.assertEqual(Counter(noms), Counter({f"Etal_{l}": 3 for l in "ABCD"}))
        self.assertTrue(all(a != b for a, b in zip(noms, noms[1:] + noms[:1])))

    def test_les_lanternes_doubles_bordent_la_grande_ligne(self):
        for q, n in self.de("lamp"):
            x, y = blender(q["p"])
            self.assertEqual(n == "Lampadaire_Double", -91 < x < 193 and abs(y) < 8.5, (x, y))


# ------------------------------------------------------------------------------------------------ les parapets et ce qu'on ajoute au plan
class Bords(Cas):
    def section(self, d, x):
        P = np.concatenate([p.reshape(-1, 3) for p, *_ in piece("Parapet", d).lots])
        return {tuple(q) for q in np.round(P[np.abs(P[:, 0] - x) < 1e-6][:, 1:], 4)}

    def test_les_deux_bouts_ont_la_meme_section(self):
        for d in range(4):
            a, b = self.section(d, -1.5), self.section(d, 1.5)
            self.assertGreaterEqual(len(a), 8, f"niveau {d}")
            self.assertEqual({(y + 0.0, z) for y, z in a}, {(y + 0.0, z) for y, z in b}, f"niveau {d}")

    def chaines(self):
        out = []
        for m in (p for p in R.parapets(ville()) if p["actif"] == OST + "Parapet"):
            a, _ = bouts(m, 3.0)
            if out and np.hypot(*(bouts(out[-1][-1], 3.0)[1] - a)) < 0.05 and out[-1][-1]["p"][2] == m["p"][2]:
                out[-1].append(m)
            else:
                out.append([m])
        return out

    def test_les_modules_se_touchent(self):
        chaines, rives = self.chaines(), R.rives(ville())
        self.assertEqual(len(chaines), len(rives))
        for c, (q, z) in zip(chaines, rives):
            for a, b in zip(c, c[1:]):
                self.assertLess(float(np.hypot(*(bouts(a, 3.0)[1] - bouts(b, 3.0)[0]))), 0.005)
                tour = (a["yaw_deg"] - b["yaw_deg"] + 180) % 360 - 180
                self.assertLess(abs(tour), 6.0, "au-delà, la main courante s'ouvre")
            for m in c:
                self.assertTrue(0.9 <= m["echelle"] <= 1.1, m)
                self.assertEqual(m["p"][2], z)
            self.assertLess(np.hypot(*(bouts(c[0], 3.0)[0] - q[0])), 0.01)              # du premier au dernier point du bord
            self.assertLess(np.hypot(*(bouts(c[-1], 3.0)[1] - q[-1])), 0.01)

    def test_un_pilier_aux_bouts_et_tous_les_quinze_metres(self):
        piliers = np.array([blender(p["p"]) for p in R.parapets(ville()) if p["actif"].endswith("Parapet_Pilier")])
        for c in self.chaines():
            joints = np.array([bouts(c[0], 3.0)[0], *(bouts(m, 3.0)[1] for m in c)])
            tenu = [bool((np.hypot(*(piliers - j).T) < 0.01).any()) for j in joints]
            self.assertTrue(tenu[0] and tenu[-1])
            self.assertLessEqual(max(np.diff(np.flatnonzero(tenu))), 6)

    def test_le_parapet_est_au_bord_et_la_ville_du_bon_cote(self):
        plan = sol_plan.plan()
        for m in (p for p in R.parapets(ville()) if p["actif"] == OST + "Parapet"):
            c, u = blender(m["p"]), axe(m)
            devant = np.array([u[1], -u[0]])                                            # la face -Y de l'actif
            self.assertTrue(0.0 < float(plan.rive(c)) < 0.9, m)
            self.assertGreater(float(plan.rive(c + devant)), float(plan.rive(c)))

    def test_chaque_pose_a_un_actif_et_les_pieds_au_bon_etage(self):
        plan = sol_plan.plan()
        connus = {*R.CATALOGUE, *Q.CATALOGUE}
        for p in poses():
            self.assertIn(p["actif"], connus)
            self.assertTrue(all(map(math.isfinite, (*p["p"], p["yaw_deg"], p["echelle"]))))
            self.assertIn(p["p"][2], (0.0, 12.0), p)
            if not p["actif"].endswith(("Parapet", "Pilier")):
                self.assertEqual(p["p"][2], float(plan.z(blender(p["p"]))), p)

    def test_les_cotes_ne_bouchent_ni_porte_ni_lampe(self):
        plan = sol_plan.plan()
        portes = np.array([m.seuil for m in plan.maisons])
        avenue = []
        for p in poses():
            if "_Cote_" not in p["actif"]:
                continue
            ecart = 7.55 if p["actif"].endswith("Avenue") else 4.10
            demi = 0.45 if ecart > 5 else 0.28
            if ecart > 5:
                avenue.append(p["p"][0])
            for s in (-1, 1):
                pied = blender(p["p"]) + axe(p) * s * ecart
                self.assertGreater(min(float(m.distance(pied)) for m in plan.maisons), demi - 0.01, (p, "dans un mur"))
                self.assertGreater(float(np.hypot(*(portes - pied).T).min()), 1.0, (p, "devant une porte"))
                self.assertGreater(float(np.hypot(*(plan.lampes - pied).T).min()), demi + 0.15, (p, "sur une lampe"))
        x = sorted(avenue)
        self.assertEqual(len(x), 6)
        self.assertTrue(all(abs(b - a - 40) < 0.01 for a, b in zip(x, x[1:]) if a * b > 0), "tous les quarante mètres, de part et d'autre de la place")

    def test_les_terrains_sont_clos_et_s_ouvrent_sur_la_rue(self):
        plan = sol_plan.plan()
        T = R.terrains(ville())
        for t in plan.terrains:
            portail = [p for p in T if p["actif"].endswith("Portail_Terrain") and np.hypot(*(blender(p["p"]) - t.seuil)) < 0.01]
            self.assertEqual(len(portail), 1)
            tour = np.array([m for p in T if p["actif"].endswith("SM_AEL_OST_Cloture") and abs(float(t.distance(blender(p["p"])))) < 0.05 for m in bouts(p, 2.0)])
            autour = 2 * (t.l + t.p)
            self.assertAlmostEqual(len(tour), autour, delta=0.16 * autour + 6)              # deux bouts tous les deux mètres
            seul = [m for m in tour if (np.hypot(*(tour - m).T) < 0.02).sum() == 1]          # un bout qui ne touche aucun voisin : le bord du portail
            self.assertEqual(len(seul), 2)
            for m in seul:
                self.assertAlmostEqual(float(np.hypot(*(m - t.seuil))), 2.52, delta=0.02)

    def test_les_tentures_vont_d_une_facade_a_l_autre(self):
        plan = sol_plan.plan()
        n = 0
        for p in R.tentures(ville()):
            for b in bouts(p, 14.0 if p["actif"].endswith("Guirlande") else 8.0):
                self.assertLess(abs(min(float(m.distance(b)) for m in plan.maisons)), 0.10, p)
                n += 1
        self.assertGreater(n, 20)


if __name__ == "__main__":
    unittest.main()
