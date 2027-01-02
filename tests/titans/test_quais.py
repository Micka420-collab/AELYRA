# SPDX-License-Identifier: GPL-3.0-or-later
"""Ce qui doit rester vrai des quais d'Ostrelle, quoi qu'on y retouche : les raccords, les passages libres, la main articulée, les prises.

    python -m unittest tests.titans.test_quais

Une demi-minute : tout se vérifie sur les maillages, sans moteur et sans image. Les budgets de tous les niveaux et les silhouettes sont
l'affaire de `python -m tools.titans.ville.quais`.
"""
from __future__ import annotations

from functools import lru_cache
import importlib.util
import math
import unittest
from unittest import mock

PRET = all(importlib.util.find_spec(m) for m in ("numpy", "bpy"))
if PRET:
    import numpy as np

    from tools.titans.commun.forge import Forge, rotation
    from tools.titans.commun.matieres import MATIERES
    from tools.titans.ville import quais as Q
    from tools.titans.ville import quais_barque as B
    from tools.titans.ville import quais_nacelle as N
    from tools.titans.ville import quais_passerelle as M
    from tools.titans.ville import quais_ponton as P
    from tools.titans.ville.quais_outils import COUPES, DEBATTEMENT, LARGEUR, LIBRE, LONGUEUR, MAT_OS, NACELLE_X, NACELLE_Y, OUVERTURE, SEGMENT


# ------------------------------------------------------------------------------------------------ les outils
RETOURNES = []          # les profils tournés qui descendent, notés pendant que les pièces se construisent


@lru_cache(None)
def piece(nom, d=0):
    """La pièce, construite une seule fois. On note au passage tout profil tourné qui descend : sa surface regarderait vers son axe."""
    vrai = Forge.tour

    def tour(self, profil, *a, **k):
        p = np.asarray(profil, float)
        if float(np.sum((p[1:, 0] + p[:-1, 0]) * np.diff(p[:, 1]))) < 0:
            RETOURNES.append((nom, d, [tuple(q) for q in profil]))
        return vrai(self, profil, *a, **k)

    with mock.patch.object(Forge, "tour", tour):
        return Q.CATALOGUE["SM_AEL_OST_" + nom].construire(d)


def triangles(f, matieres=None):
    r = [np.stack([p[:, 0], p[:, k], p[:, k + 1]], 1) for p, _, _, _, m in f.lots if matieres is None or f.noms[m] in matieres for k in range(1, p.shape[1] - 1)]
    return np.concatenate(r)


def sommets(f, matieres=None):
    return triangles(f, matieres).reshape(-1, 3)


def dedans(t, lo, hi):
    """Ce que les triangles laissent dans une boîte. Chacun est rogné par les six plans : rien ne passe entre les mailles."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    out = []
    for q in t[(t.max(1) > lo).all(1) & (t.min(1) < hi).all(1)]:
        q = list(q)
        for axe in range(3):
            for borne, sens in ((lo[axe], 1), (hi[axe], -1)):
                r = []
                for a, b in zip(q, q[1:] + q[:1]):
                    da, db = sens * (a[axe] - borne), sens * (b[axe] - borne)
                    if da >= 0:
                        r.append(a)
                    if da * db < 0:
                        r.append(a + (b - a) * da / (da - db))
                q = r
                if not q:
                    break
            if not q:
                break
        if q:
            out.append(np.mean(q, 0))
    return np.array(out).reshape(-1, 3)


def envers(f, hauteurs=(-35, 5, 40), pas=60, n=13):
    """La part des rayons qui frappent d'abord une face par derrière, tout autour de la pièce, aux hauteurs (degrés) demandées."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    t = triangles(f)
    double = np.concatenate([np.full(len(p) * (p.shape[1] - 2), bool(MATIERES[f.noms[m]].get("deux_faces"))) for p, _, _, _, m in f.lots])
    trame = (np.arange(n) + 0.5) / n
    arbre = BVHTree.FromPolygons(t.reshape(-1, 3).tolist(), np.arange(3 * len(t)).reshape(-1, 3).tolist())
    s = t.reshape(-1, 3)
    loin, vus, dos = 2 * float(np.linalg.norm(np.ptp(s, 0))), 0, 0
    for h in np.radians(hauteurs):
        for a in np.radians(np.arange(10, 370, pas)):
            v = -np.array([math.cos(a) * math.cos(h), math.sin(a) * math.cos(h), math.sin(h)])
            u = np.array([-math.sin(a), math.cos(a), 0.0])
            w, sens = np.cross(u, v), Vector(v)
            fond = v * (float((s @ v).min()) - loin)
            for i in np.quantile(s @ u, (0, 1)) @ np.array([1 - trame, trame]):
                for j in np.quantile(s @ w, (0, 1)) @ np.array([1 - trame, trame]):
                    _, normale, k, _ = arbre.ray_cast(Vector(fond + u * i + w * j), sens)
                    if k is not None:
                        vus += 1
                        dos += not double[k] and normale.dot(sens) > 1e-6
    return dos / max(vus, 1)


def flottants(f, jeu=0.02, sol=None):
    """Les morceaux qui ne tiennent à rien. On soude les sommets confondus, on réunit ce qui se traverse et ce qui est à moins de `jeu`, et l'on
    rend l'encombrement de tout ce qui n'est pas du plus gros morceau. `sol` : une tranche de hauteurs où tout se tient d'office, les planchers."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    t = triangles(f)
    points, coin = np.unique(np.round(t.reshape(-1, 3), 3), axis=0, return_inverse=True)
    coin = coin.reshape(-1, 3)
    chef = list(range(len(points)))                    # chaque sommet a un chef ; deux morceaux qui se touchent ont le même

    def tete(a):
        while chef[a] != a:
            chef[a] = chef[chef[a]]
            a = chef[a]
        return a

    def unir(a, b):
        chef[tete(int(a))] = tete(int(b))
    for a, b, c in coin:
        unir(a, b), unir(a, c)
    if sol:
        plat = coin[((t[:, :, 2] > sol[0]) & (t[:, :, 2] < sol[1])).all(1)][:, 0]
        for a in plat[1:]:
            unir(a, plat[0])
    arbre = BVHTree.FromPolygons(points.tolist(), coin.tolist())
    for a, b in arbre.overlap(arbre):
        unir(coin[a, 0], coin[b, 0])
    for a, p in enumerate(points):
        for _, _, k, _ in arbre.find_nearest_range(Vector(p), jeu):
            unir(a, coin[k, 0])
    a_qui = np.array([tete(a) for a in range(len(points))])
    noms, combien = np.unique(a_qui, return_counts=True)
    return [(points[a_qui == n].min(0).round(2).tolist(), points[a_qui == n].max(0).round(2).tolist()) for n in noms if n != noms[np.argmax(combien)]]


def lumiere(f):
    """Ce que rayonnent les verres d'une pièce : leur aire, pesée par leur teinte."""
    total = 0.0
    for p, _, _, c, m in f.lots:
        if f.noms[m] == "verre_chaud":
            aires = sum(np.linalg.norm(np.cross(p[:, k] - p[:, 0], p[:, k + 1] - p[:, 0]), axis=1) / 2 for k in range(1, p.shape[1] - 1))
            total += float((aires * c[..., :3].max(-1).mean(1)).sum())
    return total


def percees(a, b):
    """Où une arête d'un triangle de `a` traverse un triangle de `b`."""
    p = np.concatenate([a[:, 0], a[:, 1], a[:, 2]])
    q = np.concatenate([a[:, 1], a[:, 2], a[:, 0]])
    i, j = np.nonzero((np.minimum(p, q)[:, None] < b.max(1)[None]).all(-1) & (np.maximum(p, q)[:, None] > b.min(1)[None]).all(-1))
    o, d, e1, e2 = p[i], (q - p)[i], (b[:, 1] - b[:, 0])[j], (b[:, 2] - b[:, 0])[j]
    h = np.cross(d, e2)
    det = np.sum(e1 * h, 1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    w = o - b[j, 0]
    r = np.cross(w, e1)
    u, v, t = np.sum(w * h, 1) * inv, np.sum(d * r, 1) * inv, np.sum(e2 * r, 1) * inv
    k = ok & (u > 1e-4) & (v > 1e-4) & (u + v < 1 - 1e-4) & (t > 1e-4) & (t < 1 - 1e-4)
    return o[k] + d[k] * t[k, None]


def confondues(f, eps=0.003):
    """L'aire (m²) où deux faces tournées vers le ciel se recouvrent à moins de `eps` de hauteur. À l'écran, ces endroits scintillent."""
    t = triangles(f)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    t = t[n[:, 2] > 0.9995 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)]
    t = t[np.argsort(t[:, :, 0].min(1))]
    lo, hi, total = t.min(1), t.max(1), 0.0
    for i, a in enumerate(t):
        fin = np.searchsorted(lo[:, 0], hi[i, 0] - 1e-4)
        q = np.arange(i + 1, fin)
        q = q[(lo[q, 1] < hi[i, 1] - 1e-4) & (hi[q, 1] > lo[i, 1] + 1e-4) & (np.abs(lo[q, 2] - lo[i, 2]) < eps)]
        for b in t[q]:
            r = [tuple(p) for p in b[:, :2]]
            for p, s in zip(a, np.roll(a, -1, axis=0)):          # le second triangle, rogné par les trois bords du premier
                cote = [(s[0] - p[0]) * (y - p[1]) - (s[1] - p[1]) * (x - p[0]) for x, y in r]
                c = []
                for k, (u, v) in enumerate(zip(cote, cote[1:] + cote[:1])):
                    g, h = r[k], r[(k + 1) % len(r)]
                    if u >= 0:
                        c.append(g)
                    if u * v < 0:
                        c.append((g[0] + (h[0] - g[0]) * u / (u - v), g[1] + (h[1] - g[1]) * u / (u - v)))
                r = c
                if len(r) < 3:
                    break
            if len(r) >= 3:
                total += abs(sum(g[0] * h[1] - h[0] * g[1] for g, h in zip(r, r[1:] + r[:1]))) / 2
    return total


@unittest.skipUnless(PRET, "il faut numpy et bpy, comme pour modeler")
class Quais(unittest.TestCase):
    def rien(self, points, message):
        self.assertEqual(len(points), 0, f"{message} : {np.unique(np.round(points, 1), axis=0)[:6].tolist()}")

    # -------------------------------------------------------------------------------------------- le ponton
    def test_dimensions_du_ponton(self):
        s = np.concatenate([sommets(piece("Ponton_" + n)) for n in ("Racine", "Travee", "Tete")])
        sol = s[np.abs(s[:, 2]) < 0.012]
        self.assertAlmostEqual(sol[:, 1].min(), -LONGUEUR, delta=0.02)
        self.assertAlmostEqual(abs(s[(np.abs(s[:, 2] + 0.26) < 0.4) & (np.abs(s[:, 0]) < 12.04)][:, 0]).max(), LARGEUR / 2, delta=0.05)
        self.assertLess(s[:, 2].min(), -47.0)                            # les grands os vont chercher la carapace
        self.assertLessEqual(sum(piece("Ponton_" + n).triangles() for n in ("Racine", "Travee", "Tete")) + 2 * piece("Ponton_Garde_Bout").triangles(), 60000)

    def test_les_trois_morceaux_se_raccordent(self):
        for haut, bas, y in (("Racine", "Travee", COUPES[1]), ("Travee", "Tete", COUPES[2])):
            a, b = sommets(piece("Ponton_" + haut)), sommets(piece("Ponton_" + bas))
            sol = lambda s: s[(np.abs(s[:, 2]) < 0.012) & (np.abs(s[:, 0]) < 11.6)]
            self.assertAlmostEqual(sol(a)[:, 1].min(), y, delta=0.01)
            self.assertAlmostEqual(sol(b)[:, 1].max(), y, delta=0.01)
            # Les os coupés : même anneau, sommet pour sommet, des deux côtés.
            vus = 0
            for o in (*P._avant_bras(), *P._porteurs()):
                if o.q[-1, 1] > y - 0.5:
                    continue
                t = o.a(1, y)
                c, axe, r = o.en(t), o.vers(t), float(o.rayon(t))
                anneau = lambda s: np.unique(np.round(s[(np.abs((s - c) @ axe) < 2e-3) & (np.linalg.norm(s - c, axis=1) < 1.25 * r)], 3), axis=0)
                A, C = anneau(sommets(piece("Ponton_" + haut), (MAT_OS,))), anneau(sommets(piece("Ponton_" + bas), (MAT_OS,)))
                self.assertGreaterEqual(len(A), 8)
                ecart = np.linalg.norm(A[:, None] - C[None], axis=2)
                self.assertLess(max(ecart.min(0).max(), ecart.min(1).max()), 3e-3, f"os mal raccordé en y = {y}")
                vus += 1
            self.assertGreaterEqual(vus, 2)

    def test_quatorze_metres_libres(self):
        for n in ("Racine", "Travee", "Tete"):
            self.rien(dedans(triangles(piece("Ponton_" + n)), (-LIBRE / 2, -LONGUEUR + 0.4, 0.03), (LIBRE / 2, 0, 4.5)), f"{n} : le passage est encombré")
        for nom, p, b, e in Q.IMPLANTATION[5:] + Q._barrieres(0) + Q.nacelle_en_place(1, 0, 90) + Q.nacelle_en_place(-1, 0, 90):
            s = sommets(piece(nom[11:])) * e @ b.T + p
            self.assertGreaterEqual(np.abs(s[:, 0]).min(), LIBRE / 2, f"{nom} entre dans le passage")

    def test_ouvertures_des_nacelles(self):
        t = triangles(piece("Ponton_Tete"))
        m = OUVERTURE / 2
        for s in (-1, 1):
            x = sorted((s * LIBRE / 2, s * 12.6))
            self.rien(dedans(t, (x[0], NACELLE_Y - m, 0.03), (x[1], NACELLE_Y + m, 4.5)), "l'ouverture de dix mètres est encombrée")
        # Barrières levées et portes ouvertes, on va du ponton au milieu de la cabine.
        for cote in (1, -1):
            pieces = [Q._place("Portique_Nacelle", (cote * LARGEUR / 2, NACELLE_Y, 0), 0 if cote > 0 else 180), *Q._barrieres(82), *Q.nacelle_en_place(cote, 0, 85)]
            t = np.concatenate([(triangles(piece(n[11:])).reshape(-1, 3) * e @ b.T + p).reshape(-1, 3, 3) for n, p, b, e in pieces])
            for a, b, y in ((LIBRE / 2, 12 + N.PALIER, 2.8), (12 + N.PALIER, NACELLE_X, 1.05)):
                x = sorted((cote * a, cote * b))
                self.rien(dedans(t, (x[0], NACELLE_Y - y, 0.05), (x[1], NACELLE_Y + y, 2.2)), "le chemin de la nacelle est encombré")

    def test_la_nacelle_accoste(self):
        s = sommets(piece("Nacelle"))
        lo, hi = piece("Nacelle").boite_englobante()
        self.assertTrue((np.abs(np.array(hi - lo)[:2] - 7.5) < 0.12).all())
        seuil = s[(np.abs(s[:, 1]) < 1.6) & (np.abs(s[:, 2]) < 0.05)][:, 0].min()                 # le bord du plancher, dans la porte
        jour = NACELLE_X + seuil - (LARGEUR / 2 + N.PALIER)
        self.assertGreater(jour, 0.0)                                  # elle descend sans frotter
        self.assertLess(jour, 0.15)                                    # et l'on ne tombe pas entre les deux
        self.assertAlmostEqual(s[(np.abs(s[:, :2]) < 2.0).all(1) & (s[:, 2] < 0.5)][:, 2].max(), 0.0, delta=0.03)

    def test_le_cable_fait_un_metre(self):
        for d in range(4):
            s = sommets(piece("Cable", d))
            self.assertAlmostEqual(s[:, 2].min(), 0, delta=0.02)
            self.assertAlmostEqual(s[:, 2].max(), 1, delta=0.02)

    # -------------------------------------------------------------------------------------------- la passerelle
    def test_la_chaine_se_suit(self):
        suite = np.array(piece("Passerelle_Segment").prises["Suite"])
        d = DEBATTEMENT
        for angles in ((0,) * 5, (d,) * 5, (-d,) * 5, (d, -d, d, -d, d), M.POSES["repliee"], M.pose_denivele(22), M.pose_denivele(-12)):
            angles, etire = angles if len(angles) == 2 else (angles, 1.0)
            for tour in (0, 180):
                c = M.chaine(angles, tour=tour, etire=etire)
                self.assertEqual([n[11:] for n, *_ in c], ["Passerelle_Segment"] * 4 + ["Passerelle_Paume"])
                for (_, p, b), (_, q, _) in zip(c[:-1], c[1:]):
                    np.testing.assert_allclose(p + b @ (suite * (1, etire, 1)), q, atol=1e-6)
                    np.testing.assert_allclose(b @ b.T, np.eye(3), atol=1e-9)

    def test_plancher_sans_trou_ni_croisement(self):
        """À -16, 0 et +16 degrés, entre deux segments, puis entre un segment et la paume."""
        bois = ("bois_clair", "bois_sombre")
        t = triangles(piece("Passerelle_Segment"))
        lattes = lambda f: (lambda s: s[(np.abs(s[:, 2]) < 0.004) & (np.abs(s[:, 0]) < 2.32)])(sommets(f, bois))
        avant = t[(t[:, :, 1].min(1) < -SEGMENT + 0.7) & (t[:, :, 2].min(1) < 0.12) & (np.abs(t[:, :, 0]).min(1) < 2.40)]
        for nom in ("Passerelle_Segment", "Passerelle_Paume"):
            t = triangles(piece(nom))
            apres = t[(t[:, :, 1].max(1) > -0.7) & (t[:, :, 2].min(1) < 0.12) & (np.abs(t[:, :, 0]).min(1) < 2.40)]
            for angle in (-DEBATTEMENT, 0, DEBATTEMENT):
                r = rotation("x", -math.radians(angle))
                suivant = (apres.reshape(-1, 3) @ r.T + (0, -SEGMENT, 0)).reshape(-1, 3, 3)
                p = np.concatenate([percees(avant, suivant), percees(suivant, avant)])
                p = p[p[:, 2] > -0.17]                                 # plus bas, l'axe de la charnière entre dans ses joues : c'est son métier
                self.rien(p, f"{nom}, {angle} degrés : les planchers se croisent")
                a, b = lattes(piece("Passerelle_Segment")), lattes(piece(nom)) @ r.T + (0, -SEGMENT, 0)
                a, b = a[a[:, 1] < -SEGMENT + 0.05], b[b[:, 1] > -SEGMENT - 0.05]
                self.assertLess(np.abs(a[:, 1].min() - b[:, 1].max()), 0.03, "un jour s'ouvre entre les planchers")
                self.assertLess(np.abs(a[:, 2].mean() - b[:, 2].mean()), 0.01, "une marche se forme entre les planchers")

    def test_la_portee_et_le_denivele(self):
        """Jusqu'à vingt-deux mètres de dénivelé, dans les deux sens, les deux mains se rejoignent au milieu des quatre-vingt-dix mètres, paume contre paume."""
        self.assertAlmostEqual(5 * SEGMENT, 45.0)
        for h in (0, 6, 12, 22, -22):
            (ici, k), (la, q) = M.pose_denivele(h), M.pose_denivele(-h)
            self.assertLessEqual(max(np.abs(ici)), DEBATTEMENT)
            self.assertTrue(1 - 1e-9 <= k <= 1.04, f"à {h} m, les pièces s'étirent de {100 * k - 100:.1f} %")
            _, p, b = M.chaine(ici, (0, 0, 0), etire=k)[-1]
            _, o, c = M.chaine(la, (0, -90, h), 180, q)[-1]
            np.testing.assert_allclose(p + b @ (0, -SEGMENT * k, 0), (0, -45, h / 2), atol=1e-6)
            np.testing.assert_allclose(o + c @ (0, -SEGMENT * q, 0), (0, -45, h / 2), atol=1e-6)
            np.testing.assert_allclose(b[:, 1], -c[:, 1], atol=1e-6)                    # la même pente
            np.testing.assert_allclose(b[:, 2], c[:, 2], atol=1e-6)                     # et le même plancher

    def test_les_mains_se_prennent(self):
        """Doigts fermés, chaque ongle passe derrière la barre d'en face, à moins de quarante centimètres."""
        self.assertEqual(len(M.DOIGTS), 4)
        ongle, prises = np.array(piece("Passerelle_Doigt").prises["Ongle"]), piece("Passerelle_Paume").prises
        ici, la = M.chaine((0,) * 5, (0, 0, 0))[-1], M.chaine((0,) * 5, (0, -90, 0), 180)[-1]
        barre = la[1] + la[2] @ np.array(prises["Barre"])
        for k, (n, p, b) in enumerate(M.doigts(*ici[1:])):
            np.testing.assert_allclose(ici[1] + ici[2] @ np.array(prises[f"Doigt_{k + 1}"]), p, atol=1e-6)
            bout = p + b @ ongle
            self.assertLess(bout[1], barre[1])
            self.assertLess(abs(bout[1] - barre[1]), 0.4)
        ouverts = [p + b @ ongle for _, p, b in M.doigts(*ici[1:], 50)]
        self.assertTrue(all(o[1] > barre[1] or abs(o[0]) > 3.2 or o[2] < -1.2 for o in ouverts), "ouverts, les doigts doivent lâcher la barre")

    # -------------------------------------------------------------------------------------------- les prises et la mise en place
    def test_prises(self):
        attendu = {"Ponton_Racine": ("Tableau", "Aiguilles", "Lumiere_Mat_00", "Lumiere_Mat_01"), "Ponton_Travee": ("Grue", "Lumiere_Mat_03"),
                   "Ponton_Tete": ("Passerelle", "Cloche", "Grue", "Treuil_Passerelle", "Hauban_G", "Hauban_D", "Lumiere_Mat_03"), "Cloche_Quai": ("Corde",), "Barriere": ("Charniere",),
                   "Passerelle_Segment": ("Suite", "Hauban_G", "Hauban_D"), "Passerelle_Paume": ("Suite", "Barre", "Doigt_1", "Doigt_2", "Doigt_3", "Doigt_4"), "Passerelle_Doigt": ("Phalange", "Ongle"),
                   "Portique_Nacelle": ("Poulie", "Cable", "Cabine", "Tambour", "Barriere_G", "Barriere_D"), "Nacelle": ("Crochet", "Battant_G", "Battant_D", "Levier"), "Cable": ("Suite",),
                   "Embarcadere": ("Phare_G", "Phare_D", "Planche", "Amarre_G", "Amarre_D"), "Embarcadere_Planche": ("Bord",),
                   "Reviens_Vite": ("Barre", "Coupee_Babord", "Coupee_Tribord", "Passeur", "Assise_1"), "Caravane_A": ("Marchepied", "Attelage_Avant", "Attelage_Arriere", "Fumee"),
                   "Caravane_B": ("Marchepied", "Attelage_Avant", "Attelage_Arriere", "Fumee"), "Draisine": ("Balancier", "Attelage_Avant"), "Butoir": ("Choc",),
                   "Relais_Courriers": ("Service", "Commis", "Voliere"), "Bureau_Reviens_Vite": ("Service", "Commis")}
        self.assertEqual(set(attendu) | {"Ponton_Garde_Bout", "Nacelle_Battant"}, {n[11:] for n in Q.CATALOGUE})
        for n, noms in attendu.items():
            self.assertLessEqual(set(noms), set(piece(n).prises), n)
        for n in set(attendu) - {"Cloche_Quai", "Passerelle_Doigt", "Cable", "Embarcadere_Planche"}:
            self.assertTrue(any(k.startswith("Lumiere") for k in piece(n).prises), f"{n} : aucune lumière")

    def test_la_mise_en_place_suit_les_prises(self):
        tete, portique, cabine = piece("Ponton_Tete").prises, piece("Portique_Nacelle").prises, piece("Nacelle").prises
        place = {n[11:]: (p, b) for n, p, b, _ in Q.IMPLANTATION}
        np.testing.assert_allclose(place["Cloche_Quai"][0], tete["Cloche"], atol=0.01)
        np.testing.assert_allclose(M.chaine((0,) * 5)[0][1], tete["Passerelle"], atol=1e-6)
        for cote in (1, -1):
            b = rotation("z", 0 if cote > 0 else math.pi)
            o = np.array([cote * LARGEUR / 2, NACELLE_Y, 0])
            au_monde = lambda q: o + b @ np.array(q)
            np.testing.assert_allclose(au_monde(portique["Cabine"]), (cote * NACELLE_X, NACELLE_Y, 0), atol=1e-6)
            nac, g, dr, cable = Q.nacelle_en_place(cote, 410)
            for q, nom in ((g, "Battant_G"), (dr, "Battant_D")):
                np.testing.assert_allclose(q[1], nac[1] + b @ np.array(cabine[nom]), atol=0.01)
            np.testing.assert_allclose(cable[1], nac[1] + np.array(cabine["Crochet"]), atol=0.01)
            np.testing.assert_allclose(cable[1] + cable[2] @ (0, 0, cable[3][2]), au_monde(portique["Poulie"]), atol=0.01)
            for q, nom in zip(Q._barrieres()[:2] if cote > 0 else Q._barrieres()[2:], ("Barriere_G", "Barriere_D")):
                np.testing.assert_allclose(q[1], au_monde(portique[nom]), atol=0.01)
        haubans = [x for x in Q.main_tendue((0,) * 5) if x[0].endswith("Cable")]
        self.assertEqual(len(haubans), 4)
        for _, p, b, e in haubans:
            self.assertLess(min(np.linalg.norm(p + b @ (0, 0, e[2]) - np.array(tete[k])) for k in ("Hauban_G", "Hauban_D")), 0.02)

    # -------------------------------------------------------------------------------------------- la barque, les voitures, les kiosques
    def test_la_barque_a_quai(self):
        quai, barque, planche = sommets(piece("Embarcadere")), piece("Reviens_Vite"), piece("Embarcadere_Planche")
        sol = quai[np.abs(quai[:, 2]) < 0.025]
        self.assertAlmostEqual(np.ptp(sol[:, 0]), 12.0, delta=0.1)
        self.assertAlmostEqual(np.ptp(sol[:, 1]), 20.0, delta=0.1)
        lo, hi = barque.boite_englobante()
        self.assertTrue(13.0 <= (hi - lo)[0] <= 15.0)
        coque = sommets(barque)
        coque = coque[(np.abs(coque[:, 2]) < 0.6) & (np.abs(coque[:, 0]) < 0.9)]                 # au maître-bau, entre les ailerons
        self.assertAlmostEqual(np.ptp(coque[:, 1]), 4.5, delta=0.45)
        _, (_, p, _, _), (_, o, _, _) = Q.ESCALE
        np.testing.assert_allclose(p, piece("Embarcadere").prises["Planche"], atol=0.01)
        self.assertLess(np.linalg.norm(p + np.array(planche.prises["Bord"]) - (o + np.array(barque.prises["Coupee_Babord"]))), 0.35)
        self.rien(dedans(triangles(piece("Embarcadere")), (-2.4, -B.QUAI_P - 0.3, 0.03), (2.4, -B.QUAI_P + 0.6, 2.4)), "le bout du quai doit rester ouvert")

    def test_les_voitures_roulent_sur_la_voie(self):
        for n in ("Caravane_A", "Caravane_B", "Draisine"):
            s = sommets(piece(n))
            roue = s[s[:, 2] < 0.03]
            self.assertTrue(((np.abs(np.abs(roue[:, 1]) - 0.55) < 0.12) | (roue[:, 1] < -1.2)).all(), n)       # les roues, ou le marchepied
            self.assertGreater(s[:, 2].min(), -0.06)
        for n in ("Caravane_A", "Caravane_B"):
            lo, hi = piece(n).boite_englobante()
            self.assertTrue(6.0 <= (hi - lo)[0] <= 7.7, n)

    def test_emprise_des_kiosques(self):
        for n in ("Relais_Courriers", "Bureau_Reviens_Vite"):
            s = sommets(piece(n))
            bas = s[s[:, 2] < 2.6]
            self.assertLessEqual(np.abs(bas[:, 0]).max(), 1.80 + 0.01, n)
            self.assertLessEqual(np.abs(bas[:, 1]).max(), 1.20 + 0.01, n)
            self.assertGreaterEqual(s[:, 2].min(), -0.01)
            # On s'accoude au comptoir : rien entre 1,1 m et 2 m devant le commis.
            self.assertLessEqual(piece(n).triangles(), 12000)

    # -------------------------------------------------------------------------------------------- toutes les pièces
    def test_collisions(self):
        for n in Q.CATALOGUE:
            f = piece(n[11:])
            self.assertTrue(f.volumes, n)
            lo, hi = f.boite_englobante()
            for v in f.volumes:
                v = np.asarray(v)
                self.assertGreater(np.ptp(v, axis=0).min(), 0.05, n)
                self.assertTrue((v.min(0) > lo - 1.0).all() and (v.max(0) < hi + 1.0).all(), f"{n} : une collision sort de la pièce")

    def test_les_collisions_laissent_passer(self):
        """Sur chaque chemin de joueur : rien à hauteur de jambe, de poitrine et de tête, et un plancher sous les pieds."""
        from scipy.spatial import ConvexHull
        chemins = {"Ponton_Racine": (np.arange(-6.8, 6.9, 0.85), np.arange(-0.4, COUPES[1], -1.0)), "Ponton_Travee": (np.arange(-6.8, 6.9, 0.85), np.arange(COUPES[1] - 0.1, COUPES[2], -1.0)),
                   "Ponton_Tete": (np.arange(-6.8, 6.9, 0.85), np.arange(COUPES[2] - 0.1, -LONGUEUR + 0.4, -1.0)), "Passerelle_Segment": (np.arange(-2.2, 2.3, 0.4), np.arange(-0.05, -9, -0.5)),
                   "Passerelle_Paume": (np.arange(-2.2, 2.3, 0.4), np.arange(-0.05, -9, -0.5)), "Nacelle": (np.arange(-3.4, 2.1, 0.45), np.arange(-0.9, 1.0, 0.45)),
                   "Portique_Nacelle": (np.arange(0.1, N.PALIER, 0.25), np.arange(-2.8, 2.9, 0.4)), "Embarcadere": (np.arange(-2.0, 2.1, 0.5), np.arange(-0.3, -B.QUAI_P, -0.7)),
                   "Embarcadere_Planche": (np.arange(-0.7, 0.8, 0.35), np.arange(-0.2, -B.PLANCHE, -0.5)), "Reviens_Vite": (np.arange(-0.7, 0.8, 0.35), np.arange(-1.7, 1.8, 0.35))}
        for n, (xs, ys) in chemins.items():
            pleins = [ConvexHull(np.asarray(v)).equations for v in piece(n).volumes]
            for z, attendu in ((0.35, False), (1.0, False), (1.75, False), (-0.05, True)):
                q = np.array([(x, y, z + (0.18 * math.sin(math.pi * -y / B.PLANCHE) if n == "Embarcadere_Planche" else 0)) for x in xs for y in ys])
                dans = np.zeros(len(q), bool)
                for e in pleins:
                    dans |= (q @ e[:, :3].T + e[:, 3] < (1e-6 if attendu else -1e-6)).all(1)          # deux planchers se touchent, un mur s'enfonce
                self.rien(q[dans != attendu], f"{n}, z = {z} : " + ("il manque un plancher" if attendu else "une collision barre le chemin"))
        # L'ouverture de la nacelle, dans le ponton lui-même.
        for e in (ConvexHull(np.asarray(v)).equations for v in piece("Ponton_Tete").volumes):
            q = np.array([(s * x, y, z) for s in (-1, 1) for x in np.arange(LIBRE / 2, 12.3, 0.4) for y in np.arange(NACELLE_Y - 4.9, NACELLE_Y + 5, 0.7) for z in (0.35, 1.0, 1.75)])
            self.rien(q[(q @ e[:, :3].T + e[:, 3] < 0).all(1)], "une collision barre l'ouverture")

    def test_aucune_face_ecrasee(self):
        """Une face dont deux sommets se confondent fait tomber Blender à l'export, sans message ; de deux faces confondues, il en perd une."""
        for n in Q.CATALOGUE:
            _, tailles, index, *_ = piece(n[11:]).tableaux()
            fin = np.cumsum(tailles)
            suivant = np.arange(1, len(index) + 1)
            suivant[fin - 1] = fin - tailles
            self.assertFalse((index == index[suivant]).any(), n)
            faces = [frozenset(x.tolist()) for x in np.split(index, fin[:-1])]
            self.assertEqual(len(set(faces)), len(faces), f"{n} : deux faces sur les mêmes sommets")

    def test_aucun_plancher_ne_scintille(self):
        """Les bandes, les seuils et les étoiles passent au-dessus des lames, jamais au même niveau qu'elles."""
        temoin = Q.Forge("temoin", 0, 1)
        temoin.matiere("laiton")
        temoin.polygone([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])
        temoin.polygone([(0.5, 0, 0.002), (1.5, 0, 0.002), (1.5, 1, 0.002), (0.5, 1, 0.002)])
        self.assertAlmostEqual(confondues(temoin), 0.5, places=6)                          # la mesure voit bien ce qu'elle doit voir
        for n in Q.CATALOGUE:
            for d in (0, 1):
                self.assertLess(confondues(piece(n[11:], d)), 0.01, f"{n}, niveau {d} : des faces confondues, en m²")

    def test_on_ne_voit_aucun_envers(self):
        """Le moteur ne dessine pas une face vue de dos : un oubli y fait un trou, et nos images, qui dessinent les deux côtés, le cachent.
        On tire des rayons tout autour de chaque pièce : un sur cent au plus, de près, frappe d'abord une face par derrière ; deux sur cent, de loin."""
        temoin = Forge("temoin")
        temoin.matiere("laiton")
        temoin.boite((0, 0, 0), (1, 1, 1), 0, sans=("+x",))
        self.assertGreater(envers(temoin), 0.05, "le contrôle doit voir une boîte à qui il manque une face")
        poses = ("Relais", "Bureau", "Draisine", "Butoir", "Portique", "Ponton_Garde", "Barriere")          # elles posent sur un sol : on ne les voit pas d'en bas
        for nom in Q.CATALOGUE:
            n = nom[len("SM_AEL_OST_"):]
            if n == "Cable" or n in ("Ponton_Racine", "Ponton_Travee", "Ponton_Tete"):                     # leurs bouts se touchent : voir le ponton entier
                continue
            for d, seuil in enumerate((0.010, 0.010, 0.020, 0.020)):
                with self.subTest(n, niveau=d):
                    self.assertLess(envers(piece(n, d), (5, 40) if n.startswith(poses) else (-35, 5, 40)), seuil)
        for d, seuil in enumerate((0.010, 0.010, 0.020, 0.020)):
            entier = Forge("ponton")
            for n in ("Racine", "Travee", "Tete"):
                entier.ajouter(piece("Ponton_" + n, d))
            with self.subTest("Ponton entier", niveau=d):
                self.assertLess(envers(entier), seuil)

    def test_rien_ne_flotte(self):
        """Une lanterne pend à quelque chose, un tonneau a ses cercles, un oiseau son perchoir."""
        temoin = Forge("temoin")
        temoin.matiere("laiton")
        for x in (0, 1.05):
            temoin.boite((x, 0, 0), (1, 1, 1), 0)
        self.assertEqual(len(flottants(temoin)), 1, "le contrôle doit voir deux boîtes à cinq centimètres l'une de l'autre")
        for nom in Q.CATALOGUE:
            n = nom[len("SM_AEL_OST_"):]
            if n not in ("Ponton_Racine", "Ponton_Travee", "Ponton_Tete", "Portique_Nacelle"):          # ceux-là se tiennent entre eux
                with self.subTest(n):
                    self.assertEqual(flottants(piece(n), sol=(-0.07, 0.045) if n == "Embarcadere" else None), [])
        entier = Forge("ponton")
        for n in ("Racine", "Travee", "Tete"):
            entier.ajouter(piece("Ponton_" + n))
        entier.ajouter(Q.assembler([p for p in Q.IMPLANTATION if "Portique" in p[0]]))
        self.assertEqual(flottants(entier, sol=(-0.07, 0.045)), [])

    def test_la_lumiere_tient_de_loin(self):
        """La nuit, on reconnaît le port à ses lanternes : simplifiées, elles doivent rayonner autant, à un tiers près."""
        def verre(cote):
            f = Forge("temoin")
            f.matiere("verre_chaud")
            f.boite((0, 0, 0), (cote,) * 3, 0)
            return lumiere(f)
        self.assertAlmostEqual(verre(0.5) / verre(1.0), 0.25, places=6)                    # une lanterne deux fois plus petite serait vue
        vues = 0
        for nom in Q.CATALOGUE:
            n = nom[len("SM_AEL_OST_"):]
            pres = lumiere(piece(n))
            for d in (1, 2, 3):
                with self.subTest(n, niveau=d):
                    if pres:
                        self.assertTrue(0.66 < lumiere(piece(n, d)) / pres < 1.34, f"{lumiere(piece(n, d)):.2f} pour {pres:.2f}")
                    else:
                        self.assertEqual(lumiere(piece(n, d)), 0.0)
            vues += pres > 0
        self.assertGreaterEqual(vues, 15)

    def test_les_petites_pieces_suivent_la_grande(self):
        """Une porte change de niveau à la même distance que sa cabine : sinon, l'une est un aplat quand l'autre a encore ses barreaux."""
        taille = lambda n: float(np.linalg.norm(np.subtract(*piece(n).boite_englobante()[::-1])))
        for petite, grande in (("Nacelle_Battant", "Nacelle"), ("Passerelle_Doigt", "Passerelle_Paume"), ("Cloche_Quai", "Portique_Nacelle"), ("Ponton_Garde_Bout", "Ponton_Tete"),
                               ("Barriere", "Portique_Nacelle"), ("Embarcadere_Planche", "Embarcadere"), ("Draisine", "Caravane_A"), ("Butoir", "Caravane_A")):
            a, b = (Q.CATALOGUE["SM_AEL_OST_" + n].ecrans for n in (petite, grande))
            self.assertEqual(a[0], 1.0)
            for x, y in zip(a[1:], b[1:]):
                rapport = (taille(petite) / x) / (taille(grande) / y)                      # deux distances de bascule
                self.assertTrue(0.8 < rapport < 1.25, f"{petite} bascule à {rapport:.2f} fois la distance de {grande}")

    def test_aucun_profil_retourne(self):
        for nom in Q.CATALOGUE:
            for d in range(4):
                piece(nom[len("SM_AEL_OST_"):], d)
        self.assertEqual(RETOURNES, [])

    def test_memes_octets_a_chaque_fois(self):
        for n in ("Butoir", "Passerelle_Doigt", "Relais_Courriers"):
            a, b = (Q.CATALOGUE["SM_AEL_OST_" + n].construire(0) for _ in range(2))
            self.assertEqual([x.tobytes() for lot in a.lots for x in lot[:4]], [x.tobytes() for lot in b.lots for x in lot[:4]], n)


if __name__ == "__main__":
    unittest.main()
