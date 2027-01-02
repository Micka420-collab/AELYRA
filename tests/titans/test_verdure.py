# SPDX-License-Identifier: GPL-3.0-or-later
"""Ce qui doit rester vrai de la verdure d'Ostrelle : l'atlas, les budgets, le hasard à graine fixe, et un semis qui ne gêne personne.

    python -m unittest tests.titans.test_verdure

Le semis est jugé sur le plan lu ici, dans `villes.json`, pas sur les champs que le semis se calcule. Sans le plan ou sans l'atlas
fabriqué, les tests qui en dépendent sont sautés. Une bonne minute sur une machine partagée : dix secondes pour redessiner les motifs de
l'atlas, dix pour relever les jardins du sol pavé, le reste pour semer deux fois et tout reprendre une plante après l'autre.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import unittest

PRET = all(importlib.util.find_spec(m) for m in ("numpy", "scipy", "PIL", "bpy", "numba", "skimage"))
if PRET:
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    from scipy.spatial import cKDTree

    from tools.titans.commun import kit
    from tools.titans.commun.actif import controler
    from tools.titans.commun.matieres import fichier
    from tools.titans.textures import feuillage as A
    from tools.titans.ville import verdure as V
    from tools.titans.ville import verdure_semis as S

PLAN = Path(os.environ.get("AELYRA_VILLES", "/mnt/project-files/carte/villes/villes.json"))

# Écrit à la main, d'après la commande : triangles permis à chaque niveau.
ERABLE, VENT = (9000, 2500, 650, 40), (3500, 930, 190, 24)
PLANTES = {**{f"Erable_{l}": ERABLE for l in "ABCD"}, **{f"Vent_{l}": VENT for l in "ABC"},
           **{n: None for n in ("Buisson_A", "Buisson_B", "Fougere", "Herbe_Touffe", "Massif_Fleurs", "Haie", "Potager", "Lierre_Mur", "Rideau_Lianes", "Mousse_Coussin", "Cascade")}}
CASES = ("erable_a", "erable_b", "erable_vert", "feuille_a", "feuille_b", "liane_a", "liane_b", "mousse_pend", "herbe_a", "herbe_b", "fleur_blanche", "fleur_jaune", "fleur_violette", "lavande", "fougere", "lierre")
RAMEAUX = CASES[:5]
SANS_CHOC = {"Fougere", "Herbe_Touffe", "Massif_Fleurs", "Lierre_Mur", "Rideau_Lianes", "Mousse_Coussin", "Cascade"}


@lru_cache(None)
def plante(nom, d=0):
    return V.CATALOGUE["SM_AEL_" + nom].construire(d)


def lots(f, matiere):
    """Sommets, normales, UV et couleurs des faces d'une matière, à plat."""
    q = [(p, n, u, c) for p, n, u, c, m in f.lots if f.noms[m] == matiere]
    return tuple(np.concatenate([x[k].reshape(-1, x[k].shape[-1]) for x in q]) for k in range(4))


# ------------------------------------------------------------------------------------------------ l'atlas
@unittest.skipUnless(PRET, "numpy, scipy, Pillow, numba, scikit-image et bpy sont nécessaires")
class Atlas(unittest.TestCase):
    def test_ordre_des_cases(self):
        self.assertEqual(tuple(kit.FEUILLAGE), CASES)
        self.assertEqual(len(CASES), 16)

    def test_une_case_se_repeint_a_l_identique(self):
        a, b = A.peindre("feuille_b", 128, 2), A.peindre("feuille_b", 128, 2)
        for x, y in zip(a, b):
            self.assertEqual(x.tobytes(), y.tobytes())
        self.assertTrue(all(np.isfinite(x).all() for x in a))
        self.assertGreater(float((a[0][..., 3] >= A.SEUIL).mean()), 0.45)

    def test_l_atlas_livre(self):
        chemins = [fichier("feuillage", i) for i in ("BC", "N", "ORM")]
        if not all(p.exists() for p in chemins):
            self.skipTest("atlas non fabriqué : python -m tools.titans.textures.feuillage")
        images = [Image.open(p) for p in chemins]
        self.assertEqual([(i.mode, i.size) for i in images], [("RGBA", (2048, 2048)), ("RGB", (2048, 2048)), ("RGB", (2048, 2048))])
        bc, n, orm = (np.asarray(i) for i in images)
        self.assertEqual(int(orm[..., 2].max()), 0, "une feuille n'est pas en métal")
        for k, nom in enumerate(CASES):
            y, x = k // 4 * 512, k % 4 * 512
            c, plein = bc[y:y + 512, x:x + 512, :3].astype(float).mean(-1), bc[y:y + 512, x:x + 512, 3] >= 0.4 * 255
            with self.subTest(case=nom):
                self.assertGreaterEqual(plein.mean(), 0.55 if nom in RAMEAUX else 0.32, "trop de vide : la carte coûterait des pixels pour rien")
                self.assertGreater(float(n[y:y + 512, x:x + 512, 2][plein].mean()), 150, "le relief regarde à l'envers")
                # La couleur continue sous la découpe : sans elle, le filtrage tirerait un liseré sombre autour des feuilles.
                loin, (i, j) = ndimage.distance_transform_edt(~plein, return_indices=True)
                lisiere = (loin > 1.5) & (loin < 8)
                self.assertGreater(float(np.median(c[lisiere] / np.maximum(c[i, j][lisiere], 8))), 0.80, "liseré sombre")


# ------------------------------------------------------------------------------------------------ les plantes
@unittest.skipUnless(PRET, "numpy, scipy, Pillow, numba, scikit-image et bpy sont nécessaires")
class Plantes(unittest.TestCase):
    def test_tout_est_la_et_tient_son_budget(self):
        self.assertEqual({n.removeprefix("SM_AEL_") for n in V.CATALOGUE}, set(PLANTES))
        for nom, actif in V.CATALOGUE.items():
            with self.subTest(plante=nom):
                fiche = controler(nom, actif)
                t = [k["triangles"] for k in fiche["niveaux"]]
                for mien, permis in zip(t, PLANTES[nom.removeprefix("SM_AEL_")] or ()):
                    self.assertLessEqual(mien, permis)
                self.assertLessEqual(max(k["matieres"] for k in fiche["niveaux"]), 4)
                self.assertGreater(len(actif.note), 40, "la note doit dire comment le vent bouge la plante")

    def test_deux_constructions_donnent_le_meme_octet(self):
        for nom in ("Erable_B", "Vent_A", "Potager", "Rideau_Lianes"):
            for d in (0, 2):
                a, b = (V.CATALOGUE["SM_AEL_" + nom].construire(d).tableaux() for _ in range(2))
                with self.subTest(plante=nom, niveau=d):
                    self.assertEqual([x.tobytes() for x in a], [x.tobytes() for x in b])

    def test_un_arbre_a_la_taille_d_un_arbre(self):
        for nom in ("Erable_A", "Erable_B", "Erable_C", "Erable_D", "Vent_A", "Vent_B", "Vent_C"):
            f = plante(nom)
            bas, haut = (7.0, 10.0) if nom.startswith("Erable") else (9.0, 14.0)
            with self.subTest(arbre=nom):
                self.assertTrue(bas <= f.boite_englobante()[1][2] <= haut, f.boite_englobante()[1])
                p = lots(f, "ecorce")[0]
                q = p[(p[:, 2] > 0.35) & (p[:, 2] < 0.60)]
                r = np.hypot(*(q[:, :2] - (q[:, :2].min(0) + q[:, :2].max(0)) / 2).T)
                if nom.startswith("Erable"):
                    self.assertLessEqual(float(r.max()), 0.42, "le tronc dépasse 0,4 m de rayon")

    def test_le_bois_ne_change_pas_de_place_quand_on_s_eloigne(self):
        """Un niveau plus simple perd des branches, il n'en déplace pas : ni racine ni bois mort ne saute au changement."""
        for nom in PLANTES:
            if nom.startswith(("Erable", "Vent")):
                bois = [[p for p, _, _, _, m in plante(nom, d).lots if plante(nom, d).noms[m] == "ecorce"] for d in range(3)]
                pres = cKDTree(np.concatenate([np.concatenate([p, (p + np.roll(p, 1, 1)) / 2, p.mean(1, keepdims=True)], 1).reshape(-1, 3) for p in bois[0]]))
                for d in (1, 2):
                    with self.subTest(arbre=nom, niveau=d):
                        self.assertLess(float(pres.query(np.concatenate([p.reshape(-1, 3) for p in bois[d]]))[0].max()), 0.30)

    def test_les_taches_de_fleurs_ne_sautent_pas(self):
        """D'un niveau à l'autre, chaque espèce de fleur reste là, et au même endroit."""
        def foyers(f):
            q = [(p, u.mean(1)) for p, _, u, _, m in f.lots if f.noms[m] == "feuillage"]
            r = {}
            for k in CASES[10:14]:
                u0, v0, u1, v1 = kit.case(k)
                p = np.concatenate([p[(u0 < c[:, 0]) & (c[:, 0] < u1) & (v0 < c[:, 1]) & (c[:, 1] < v1)].reshape(-1, 3) for p, c in q])
                if len(p):
                    r[k] = p.mean(0)[:2]
            return r
        for nom in ("Buisson_B", "Massif_Fleurs"):
            avant = foyers(plante(nom))
            for d in (1, 2, 3):
                ici = foyers(plante(nom, d))
                with self.subTest(plante=nom, niveau=d):
                    self.assertEqual(set(ici), set(avant), "une couleur s'éteint")
                    self.assertLess(max(float(np.linalg.norm(ici[k] - avant[k])) for k in avant), 0.50, {k: (ici[k] - avant[k]).round(2).tolist() for k in avant})

    def test_on_ne_se_cogne_qu_au_tronc(self):
        for nom, actif in V.CATALOGUE.items():
            court = nom.removeprefix("SM_AEL_")
            with self.subTest(plante=court):
                self.assertEqual(actif.collision, "aucune" if court in SANS_CHOC else "ucx")
                if court.startswith(("Erable", "Vent")):
                    for v in plante(court).volumes:
                        etendue = np.ptp(np.asarray(v).reshape(-1, 3), axis=0)
                        self.assertLess(float(max(etendue[:2])), 3.0)
                        self.assertGreaterEqual(float(etendue[2]), 2.0)

    def test_les_feuilles_prennent_la_lumiere_comme_un_volume(self):
        """Normales sphériques : elles visent hors du houppier, au lieu de suivre chaque carte."""
        for nom in ("Erable_A", "Erable_C", "Vent_A", "Buisson_A"):
            p, n, _, c = lots(plante(nom), "feuillage")
            dehors = p - (p.min(0) + p.max(0)) / 2
            dehors /= np.linalg.norm(dehors, axis=1, keepdims=True) + 1e-9
            with self.subTest(plante=nom):
                self.assertGreater(float((np.sum(dehors * n, 1) > 0).mean()), 0.80)
                self.assertGreater(float(np.ptp(c[:, 3])), 0.5, "le quatrième canal porte le vent : il doit varier du bois à la pointe")
                self.assertGreater(float(np.ptp(c[:, :3].mean(1))), 0.05, "tous les bouquets ont la même teinte")

    def test_la_cascade_se_laisse_animer(self):
        f = plante("Cascade")
        p, _, u, _ = lots(f, "eau")
        self.assertAlmostEqual(float(p[:, 2].min()), -40.0, delta=0.5)
        self.assertGreater(abs(float(np.corrcoef(p[:, 2], u[:, 1])[0, 1])), 0.95, "V doit suivre la chute")
        self.assertGreaterEqual(sum(k.startswith("Embrun") for k in f.prises), 3)


# ------------------------------------------------------------------------------------------------ le semis
EPINES = ((-400, -60), (280, 130))


def carapace(x, y):
    """`champ` tel que la commande le décrit : des nombres entrent, (z, normale) sort, rien au-delà du bord. Une carapace de poche :
    des dômes et des coutures, une marche de seize mètres en x = 330, un talus trop raide pour un arbre entre y = 60 et 74, et deux
    épines : des lames de quarante mètres de long, hautes de vingt-deux, larges de sept."""
    if abs(x) > 480 or abs(y) > 178:
        return None
    onde, talus = 2.5 * math.cos(x / 13 + y / 17), x < -230 and y > 60
    z = 7.0 * math.sin(x / 31) * math.sin(y / 27) + 2.5 * math.sin(x / 13 + y / 17) - (16.0 if x > 330 else 0.0) + (2.4 * min(y - 60, 14) if talus else 0.0)
    z += 22.0 if any(abs(x - a) < 20 and abs(y - b) < 3.5 for a, b in EPINES) else 0.0
    a = 7.0 / 31 * math.cos(x / 31) * math.sin(y / 27) + onde / 13
    b = 7.0 / 27 * math.sin(x / 31) * math.cos(y / 27) + onde / 17 + (2.4 if talus and y < 74 else 0.0)
    k = 1 / math.sqrt(1 + a * a + b * b)
    return z, (-a * k, -b * k, k)


def carapace_en_tableaux(x, y):
    """La même, pour un champ qui sait lire des tableaux d'un coup et rend NaN dans le vide."""
    r = [carapace(float(a), float(b)) for a, b in zip(np.ravel(x), np.ravel(y))]
    return np.array([math.nan if q is None else q[0] for q in r]), np.array([(math.nan,) * 3 if q is None else q[1] for q in r])


def rectangle(P, centre, l, p, angle):
    """Distance signée de points à un rectangle tourné de `angle` radians."""
    d = np.asarray(P, float) - centre
    x, y = np.abs(d[..., 0] * math.cos(angle) + d[..., 1] * math.sin(angle)) - l / 2, np.abs(-d[..., 0] * math.sin(angle) + d[..., 1] * math.cos(angle)) - p / 2
    return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0)


def boite(piece, l, p):
    """Un objet du plan dans le repère de Blender : (centre, longueur, profondeur, angle, vers la façade)."""
    a = -math.radians(piece["yaw_deg"])
    return np.array([piece["p"][0], -piece["p"][1]], float), float(l), float(p), a, np.array([math.sin(a), -math.cos(a)])


EMPRISES = {"Haie": (2.0, 0.6), "Potager": (3.0, 2.0), "Massif_Fleurs": (2.0, 1.3), "Buisson_A": (1.3, 1.3), "Buisson_B": (1.3, 1.3), "Herbe_Touffe": (0.3, 0.3)}      # un buisson est rond : ses coins sont sur sa couronne


@unittest.skipUnless(PRET, "numpy, scipy, Pillow, numba, scikit-image et bpy sont nécessaires")
@unittest.skipUnless(PLAN.exists(), f"plan des villes absent : {PLAN}")
class Semis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = next(v for v in json.loads(PLAN.read_text("utf-8")) if v["id"] == "city_ostrelle")
        cls.tout = V.semer(carapace, cls.plan)
        a, b = cls.plan["half_m"]
        n = cls.plan["power"]
        en_ville = lambda o: (abs(o[1][0]) / a) ** n + (abs(o[1][1]) / b) ** n < 1
        cls.ville, cls.flancs = [o for o in cls.tout if en_ville(o)], [o for o in cls.tout if not en_ville(o)]
        cls.maisons = [boite(p, *p["size_m"][:2]) for p in cls.plan["pieces"] if p["part"] == "house"]
        # La porte de service, côté jardin (voir `arriere` dans maisons_outils.py) : à droite vue du jardin sur deux niveaux, à gauche sur trois.
        cote = [1.9 if p["size_m"][2] < 7.5 else -1.9 for p in cls.plan["pieces"] if p["part"] == "house"]
        cls.services = [c - v * (p / 2 + 0.75) - np.array([math.cos(a), math.sin(a)]) * x * l / 9 for (c, l, p, a, v), x in zip(cls.maisons, cote)]

    def pourtours(self):
        """(nom, points du contour de l'emprise) de chaque plante de la ville posée au sol, hors érables, lierre et lianes."""
        out = []
        for nom, (x, y, _), lacet, e, _ in self.ville:
            court = nom.removeprefix("SM_AEL_")
            if court.startswith(("Erable", "Lierre", "Rideau")):
                continue
            l, p = EMPRISES.get(court, (0.5, 0.5))
            a, s = math.radians(lacet), np.array([(i, j) for i in (-0.5, 0, 0.5) for j in (-0.5, 0, 0.5)]) * (l * e, p * e)
            out.append((court, (x, y) + s @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])))
        return out

    def test_le_meme_semis_deux_fois(self):
        """Deux appels donnent la même liste, que `champ` lise des nombres ou des tableaux."""
        self.assertEqual(self.tout, V.semer(carapace_en_tableaux, self.plan))

    def test_forme_de_la_liste(self):
        self.assertIs(type(self.tout), list)
        teinte = re.compile(r"#[0-9A-F]{6}")
        for nom, (x, y, z), lacet, e, t in self.tout:
            self.assertIn(nom, V.CATALOGUE)
            self.assertTrue(all(type(k) is float and math.isfinite(k) for k in (x, y, z, lacet, e)))
            self.assertTrue(-180 <= lacet <= 180 and 0.1 < e < 2.5 and teinte.fullmatch(t))
        self.assertEqual({o[0] for o in self.tout}, set(V.CATALOGUE), "une plante ne sert nulle part")

    def test_les_erables_du_plan(self):
        mes = [o for o in self.tout if "Erable" in o[0]]
        self.assertEqual([(o[1], round(o[2], 1), o[3]) for o in mes],
                         [((float(t["p"][0]), -float(t["p"][1]), float(t["p"][2])), round((-t["yaw_deg"] + 180) % 360 - 180, 1), round(t["scale"], 3)) for t in self.plan["trees"]])
        ports = Counter(o[0][-1] for o in mes)
        self.assertEqual(set(ports), set("ABCD"))
        self.assertLess(max(ports.values()), 0.45 * len(mes), "un seul port domine")

    def test_rien_sur_une_rue_ni_dans_une_maison(self):
        noms, P = zip(*self.pourtours())
        P = np.array(P)
        self.assertGreater(len(P), 10000)
        for r in self.plan["streets"]:
            q = np.array(r["points"], float)[:, :2] * (1, -1)
            for a, b in zip(q[:-1], q[1:]):
                t = np.clip(((P - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
                d = np.linalg.norm(P - a - t[..., None] * (b - a), axis=-1) - r["width_m"] / 2
                self.assertGreater(float(d.min()), 0.8, f"{noms[int(d.min(1).argmin())]} sur {r['id']}")
        for s in self.plan["squares"]:
            d = np.hypot(P[..., 0] - s["p"][0], P[..., 1] + s["p"][1]) - s["r_m"]
            self.assertGreater(float(d.min()), 0.5, f"{noms[int(d.min(1).argmin())]} sur {s['id']}")
        for c, l, p, a, _ in self.maisons:
            pres = np.hypot(*(P[:, 4] - c).T) < 14
            if pres.any():
                d = rectangle(P[pres], c, l, p, a).min(1)
                self.assertGreater(float(d.min()), 0.0, f"{np.array(noms)[pres][int(d.argmin())]} dans la maison en {c}")

    def test_portes_terrains_et_guichets_sont_libres(self):
        noms, P = zip(*self.pourtours())
        P = np.array(P)
        arbre = cKDTree(P.reshape(-1, 2))
        for c, _, p, _, vers in self.maisons:
            d, i = arbre.query(c + vers * (p / 2 + 1.3))
            self.assertGreater(d, 0.95, f"{noms[i // 9]} devant la porte de la maison en {c}")
        for q in self.services:
            d, i = arbre.query(q)
            self.assertGreater(d, 0.75, f"{noms[i // 9]} devant la porte de service en {q}")
        for t in self.plan["plots"]:
            c, l, p, a, vers = boite(t, t["width_m"], t["depth_m"])
            self.assertGreater(float(rectangle(P, c, l, p, a).min()), 0.7, t["id"])
            self.assertGreater(float(rectangle(P, c + vers * (p / 2 + 1.6), 4.4, 3.0, a).min()), 0.4, f"portail de {t['id']}")
        for g in self.plan["spots"]:
            c, _, _, a, vers = boite(g, 1, 1)
            self.assertGreater(float(rectangle(P, c + vers * 1.4, 7.0, 5.6, a).min()), 0.3, "un guichet encombré")

    def test_ce_qui_grimpe_tient_a_un_mur(self):
        """Le lierre est sur un mur de maison, tourné vers dehors ; les lianes de la ville pendent devant la corniche de la terrasse, pas sur les rampes."""
        lierres, lianes = ([o for o in self.ville if k in o[0]] for k in ("Lierre", "Rideau"))
        x0, x1, y0, y1 = self.plan["upper"]["rect_m"]
        self.assertGreater(len(lierres), 60)
        self.assertGreater(len(lianes), 20)
        for _, (x, y, z), lacet, e, _ in lierres:
            c, l, p, a, _ = min(self.maisons, key=lambda m: abs(m[0][0] - x) + abs(m[0][1] - y))
            d = np.array([x, y]) - c
            self.assertTrue(-1.10 < float(rectangle(np.array([x, y]), c, l, p, a)) < 0.22, f"lierre en {x, y} loin de tout mur")      # le vrai mur est jugé plus bas
            n = np.array([math.sin(math.radians(lacet)), -math.cos(math.radians(lacet))])
            self.assertGreater(float(n @ d), 2.5, f"le lierre en {x, y} tourne le dos au jardin")
            sol = 12.0 if x < x1 and abs(y) < y1 else 0.0
            self.assertTrue(sol - 0.65 < z <= sol, f"le lierre en {x, y, z} ne part pas du sol")
        for _, (x, y, z), _, e, _ in lianes:
            self.assertTrue(0.5 < max(x - x1, abs(y) - y1) < 0.9 and 12.0 <= z < 12.1, f"lianes en {x, y, z} hors de la corniche")
            for q in self.plan["ramps"]:
                self.assertFalse(x > x1 and abs(y + q["a"][1]) < q["width_m"] / 2 + 3 * e, "des lianes sur une rampe")

    def test_le_lierre_colle_aux_vraies_maisons(self):
        """Contre la géométrie du modeleur des maisons, à l'échelle que donne `maisons.choisir`, façade sur la rue : des rayons lancés à
        travers chaque panneau trouvent le mur juste derrière lui, et rien devant."""
        try:
            from mathutils.bvhtree import BVHTree                                          # vient avec bpy
            from tools.titans.ville import maisons as M
        except ImportError as e:
            self.skipTest(f"les maisons ne se chargent pas : {e}")
        pieces, arbres, loin = [p for p in self.plan["pieces"] if p["part"] == "house"], {}, []
        for _, (x, y, z), lacet, e, _ in (o for o in self.ville if "Lierre" in o[0]):
            i = min(range(len(pieces)), key=lambda k: abs(self.maisons[k][0][0] - x) + abs(self.maisons[k][0][1] - y))
            c, l, p, a, devant = self.maisons[i]
            nom, kx, ky = M.choisir(pieces[i])
            if nom not in arbres:
                T = np.concatenate([q[:, [0, j, j + 1]] for q, *_ in M.CATALOGUE[nom].construire(1).lots for j in range(1, q.shape[1] - 1)])
                arbres[nom] = BVHTree.FromPolygons(T.reshape(-1, 3).tolist(), np.arange(3 * len(T)).reshape(-1, 3).tolist(), all_triangles=True)
            c = c + devant * (p - 7.75 * ky) / 2
            defaire = np.array([[math.cos(a) / kx, math.sin(a) / kx], [-math.sin(a) / ky, math.cos(a) / ky]])
            t = math.radians(lacet)
            n, u = np.array([math.sin(t), -math.cos(t)]), np.array([math.cos(t), math.sin(t)])
            for s in (-1.0, 0.0, 1.0):
                for h in (0.9, 1.7, 2.6):
                    haut = z % 12 - 12 * (z % 12 > 6) + h * e                                   # au-dessus du sol de la maison ; le pied du panneau s'enterre
                    if haut < 0.1:
                        continue
                    o, v = defaire @ ((x, y) + u * s * e + n * 1.5 - c), defaire @ (-n * 3.0)
                    r = arbres[nom].ray_cast((*o, haut), (*v, 0.0), float(np.hypot(*v)))
                    d = 9.0 if r[0] is None else 3.0 * r[3] / float(np.hypot(*v)) - 1.5         # du dos du panneau au mur, en mètres
                    if not -0.36 < d < 0.10:
                        loin.append((nom, round(x, 1), round(y, 1), s, h, round(d, 2)))
        self.assertGreater(len(arbres), 10)
        self.assertEqual(loin, [], "du lierre dans le vide, ou un mur devant lui")

    def test_on_circule_comme_avant(self):
        """Un corps de 0,45 m de rayon part de la grand-place : il doit atteindre les mêmes portes avec et sans le semis."""
        pas, (hx, hy) = 0.25, self.plan["half_m"]
        X, Y = np.meshgrid(np.arange(-hx, hx, pas), np.arange(-hy, hy, pas), indexing="ij")
        G = np.stack([X, Y], -1)

        def solides(liste, D):
            for c, l, p, a in liste:
                r = math.hypot(l, p) / 2 + 1
                i0, j0 = np.maximum(((c - r + (hx, hy)) / pas).astype(int), 0)
                i1, j1 = ((c + r + (hx, hy)) / pas).astype(int) + 2
                D[i0:i1, j0:j1] = np.minimum(D[i0:i1, j0:j1], rectangle(G[i0:i1, j0:j1], c, l, p, a))
            return D
        fixes = solides([m[:4] for m in self.maisons] + [boite(p, *p["size_m"][:2])[:4] for p in self.plan["pieces"] if p["part"] != "house"], np.full(X.shape, 9.0))
        miens = []
        for nom, (x, y, _), lacet, e, _ in self.ville:
            for v in plante(nom.removeprefix("SM_AEL_")).volumes:
                v = np.asarray(v).reshape(-1, 3)
                m, l, a = (v.min(0) + v.max(0))[:2] / 2 * e, np.ptp(v, axis=0)[:2] * e, math.radians(lacet)
                miens.append((np.array([x + m[0] * math.cos(a) - m[1] * math.sin(a), y + m[0] * math.sin(a) + m[1] * math.cos(a)]), *l, a))
        self.assertGreater(len(miens), 1000)
        x0, x1, y0, y1 = self.plan["upper"]["rect_m"]
        mur = (np.abs(X - x1) < 0.5) & (np.abs(Y) < y1) | (np.abs(np.abs(Y) - y1) < 0.5) & (X < x1)
        for r in self.plan["ramps"]:
            mur &= ~((np.abs(Y + r["a"][1]) < r["width_m"] / 2) & (X > r["b"][0] - 1) & (X < r["a"][0] + 1))
        bord = (np.abs(X) / hx) ** self.plan["power"] + (np.abs(Y) / hy) ** self.plan["power"] < 0.985

        def atteints(D):
            zones, _ = ndimage.label((D > 0.45) & bord & ~mur)
            ici = zones == zones[int((0 + hx) / pas), int((20 + hy) / pas)]
            buts = [c + v * (p / 2 + 1.3) for c, _, p, _, v in self.maisons]
            buts += [c + v * (p / 2 + 1.6) for c, _, p, _, v in (boite(t, t["width_m"], t["depth_m"]) for t in self.plan["plots"])]
            buts += [c + v * 2.4 for c, _, _, _, v in (boite(g, 1, 1) for g in self.plan["spots"])] + self.services
            i = np.round((np.array(buts) + (hx, hy)) / pas).astype(int)
            return [bool(ici[a - 2:a + 3, b - 2:b + 3].any()) for a, b in i], float(ici.sum()) * pas ** 2
        sans, surface = atteints(fixes.copy())
        avec, reste = atteints(solides(miens, fixes.copy()))
        self.assertGreater(sum(sans), 0.98 * len(sans), "le témoin lui-même ne circule pas : le test est faux")
        self.assertEqual(sans, avec)
        self.assertGreater(reste, 0.88 * surface, "les jardins sont devenus un labyrinthe")

    def test_les_flancs(self):
        arbres = [o for o in self.flancs if "Vent" in o[0]]
        self.assertGreater(len(arbres), 1500, "la forêt suspendue manque d'arbres")
        self.assertFalse([o for o in self.ville if "Vent" in o[0] or "Cascade" in o[0]], "la forêt entre en ville")
        P = np.array([o[1] for o in arbres])
        self.assertGreater(float(cKDTree(P[:, :2]).query(P[:, :2], k=2)[0][:, 1].min()), 3.6, "deux troncs se touchent")
        self.assertLess(max(abs(o[2]) for o in arbres), 15.0, "un arbre de dos tourne le dos au vent de la marche")
        for nom, (x, y, z), _, e, _ in self.flancs:
            if "Rideau" in nom or "Cascade" in nom:
                continue
            r = carapace(x, y)
            self.assertIsNotNone(r, f"{nom} dans le vide")
            self.assertTrue(-0.02 < r[0] - z < 1.25 * e, f"{nom} en {x, y} : à {z - r[0]:.2f} m du sol")
            self.assertGreater(r[1][2], math.cos(math.radians(44)), f"{nom} sur une pente raide")
        self.assertFalse([o for o in arbres if o[1][0] < -231 and 61 < o[1][1] < 73], "des arbres sur le talus")
        q = self.plan["pier"]
        self.assertFalse([o for o in self.flancs if abs(o[1][0]) < q["width_m"] / 2 + 2 and o[1][1] < -q["root_m"]], "une plante sur le ponton")

    def test_rien_ne_montre_son_dessous(self):
        """Sur une pente ou près d'une lèvre, le sol monte jusqu'à la matière tout autour du pied. (rayon, jour permis) à l'échelle 1."""
        pieds = {"Vent": ((0.75, 0.42),), "Buisson": ((0.55, 0.2), (0.85, 0.25)), "Fougere": ((0.25, 0.2),), "Herbe": ((0.25, 0.25),), "Mousse": ((0.8, 0.2), (1.25, 0.25))}
        for nom, (x, y, z), _, e, _ in self.flancs:
            for r, permis in next((v for k, v in pieds.items() if k in nom), ()):
                for t in np.arange(8) / 8 * 2 * math.pi:
                    q = carapace(x + r * e * math.cos(t), y + r * e * math.sin(t))
                    self.assertTrue(q is not None and z - q[0] < permis * e, f"{nom} en {x, y} montre son dessous")

    def test_les_racines_finissent_en_terre(self):
        """Le bout de chaque racine d'un arbre de dos, lu sur son maillage, est sous le sol, quelle que soit la pente."""
        bouts = {}
        for l in "ABC":
            p = lots(plante("Vent_" + l), "ecorce")[0]
            q = bouts[l] = np.unique(p[(p[:, 2] < -0.45) & (np.hypot(p[:, 0], p[:, 1]) > 1.0)].round(3), axis=0)
            self.assertGreater(len(q), 25)
            q[:, :2] *= 1 - 0.08 / np.hypot(q[:, 0], q[:, 1])[:, None]                        # de la peau de la racine à son axe : un flanc qui frôle une lèvre n'est pas une racine en l'air
        for nom, (x, y, z), lacet, e, _ in self.flancs:
            if "Vent" in nom:
                q, c, s = bouts[nom[-1]], math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
                sol = carapace_en_tableaux(x + e * (c * q[:, 0] - s * q[:, 1]), y + e * (s * q[:, 0] + c * q[:, 1]))[0]
                self.assertTrue(np.isfinite(sol).all() and float((z + e * q[:, 2] - sol).max()) < 0.15 * e, f"{nom} en {x, y} a une racine en l'air")

    def test_les_bosquets_ont_des_clairieres(self):
        """Ni pelouse ni plantation : la densité varie du simple au vide, même là où le sol est plat."""
        P = np.array([o[1][:2] for o in self.flancs if "Vent" in o[0]])
        h, _, _ = np.histogram2d(P[:, 0], P[:, 1], bins=(np.arange(-480, 481, 30), np.arange(-170, 171, 30)))
        dehors = h[(np.abs(np.arange(-465, 480, 30)) > 230)]
        self.assertGreater(float((dehors == 0).mean()), 0.08)
        self.assertGreater(float(dehors.max()), 14)

    def test_ce_qui_pend_a_du_vide_dessous(self):
        rideaux = [o for o in self.flancs if "Rideau" in o[0]]
        cascades = [o for o in self.flancs if "Cascade" in o[0]]
        self.assertGreater(len(rideaux), 25)
        self.assertTrue(2 <= len(cascades) <= 10)
        for nom, (x, y, z), lacet, e, _ in rideaux + cascades:
            a = math.radians(lacet)
            for avance in (1.2, 1.8):                                                    # devant, vers -Y
                r = carapace(x + math.sin(a) * avance, y - math.cos(a) * avance)
                self.assertTrue(r is None or r[0] < z - (40 if "Cascade" in nom else 13.2) * e + 1.2, f"{nom} en {x, y} : quelque chose sous la lèvre")
            r = carapace(x, y)
            self.assertTrue(r is not None and abs(r[0] - z) < 0.4, f"{nom} en {x, y} n'est pas accroché")
            self.assertFalse(any(abs(x - u) < 21 and abs(y - w) < 4.5 for u, w in EPINES), f"{nom} en {x, y} pend à une épine")

    def test_sans_carapace_la_ville_reste_garnie(self):
        f, out = S.Flanc(lambda x, y: None, self.plan), S.Recolte()
        S._tapis(f, out, S._foret(f, out))
        S._levres(f, out)
        self.assertEqual(len(out), 0)


if __name__ == "__main__":
    unittest.main()
