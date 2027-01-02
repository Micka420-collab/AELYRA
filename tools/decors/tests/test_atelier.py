# SPDX-License-Identifier: GPL-3.0-or-later
"""L'atelier tient ses promesses : ce que la matière dit à Unreal, ce que les formes montrent de près, ce que le plan pose.

    cd tools && python -m unittest decors.tests.test_atelier

Chaque essai garde un défaut déjà vu de près : une corde en pâte à modeler, un bloc percé à l'angle, des poils sous le
plancher, une table HLSL qui porte le nom d'une entrée. Rien ici n'ouvre Unreal : ni la compilation des matières par le
moteur ni Nanite ne sont vérifiés.
"""
import json
import re
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

from decors import catalogue, controle, fbx, matiere, sortie, usure, volume
from decors.chute import Sol
from decors.formes import TEINTE, nettoie, unit
from decors.matieres import peint, planches
from decors.ornements import Orneur
from decors.scenes import poses

ICI = Path(__file__).resolve().parent


def _version(q):
    """Bâtit une version sans cuire ses ombres et rend ce qui cloche. Une fonction du module : elle part dans un autre processus."""
    cle, v = q
    try:
        p, f = catalogue.fabrique(cle, v, cuit=False), catalogue.charge()[cle]
        m, e = nettoie(p.m), []
        m = m.garde(np.ones(len(m.t), bool))                                             # comme à la livraison : sans les sommets devenus inutiles
        if len(m.t) > f.budget:
            e.append(f"{len(m.t)} triangles pour un budget de {f.budget}")
        sortie.glb(f.modele(v), m, p.corps)
        return cle, v, e + controle.sain(m) + eaux_melees(m)
    except Exception as x:
        return cle, v, [f"{type(x).__name__} : {x}"]


def eaux_melees(m) -> list:
    """La matière sépare les flaques de deux pièces voisines par leur teinte. Une teinte qui change le long d'une lame y découpait
    des polygones sombres, autour de chaque clou."""
    bois = np.isin(usure.classes(m), (usure.BOIS, usure.PEINT))
    n = int((np.ptp(m.c[m.t[bois], TEINTE], axis=1) > 1 / 64).sum())
    return [f"{n} triangles de bois changent de teinte en chemin"] if n else []


class Matiere(unittest.TestCase):
    def setUp(self):
        self.d = matiere.description()

    def noeuds(self):
        for m, q in self.d["maitres"].items():
            for k in q["noeuds"]:
                if k["classe"] == "MaterialExpressionCustom":
                    yield f"{m}.{k['nom']}", k["p"]["code"], k["p"]["inputs"]

    def test_la_description_livree_est_a_jour(self):
        """Les essais d'import lisent ce fichier sans numpy ni bpy : il doit dire la même chose que `matiere.py`."""
        lu = (ICI / "matiere.json").read_text(encoding="utf-8")
        self.assertEqual(lu, json.dumps(self.d, ensure_ascii=False, indent=1) + "\n")

    def test_aucune_table_ne_porte_le_nom_d_une_entree(self):
        """Dans un nœud Custom, les entrées sont des paramètres de fonction : une variable du même nom ne compile pas."""
        n = 0
        for nom, code, entrees in self.noeuds():
            ici = set(re.findall(r"\b(?:float[234]?|int|bool)\s+(\w+)\s*(?:\[[^\]]*\]\s*)?=", code))
            self.assertFalse(ici & set(entrees), nom)
            n += 1
        self.assertGreater(n, 30)

    def test_chaque_entree_sert(self):
        """Une entrée branchée pour rien coûte une lecture de texture."""
        for nom, code, entrees in self.noeuds():
            for e in entrees:
                self.assertRegex(code, rf"\b{e}\b", nom)

    def test_la_pluie_remplit_les_creux_du_pont(self):
        """La hauteur de l'eau sur les lames livrées, hors du grain : sec sans pluie, quelques flaques un jour ordinaire, un tiers du pont sous l'orage."""
        r, dessus = np.random.default_rng(0), []
        for v in catalogue.charge()["lame_pont"].variantes:
            m = catalogue.fabrique("lame_pont", v, cuit=False).m
            dessus.append(np.median(m.c[m.t[usure.classes(m) == usure.BOIS], TEINTE]))
        q = np.floor((sortie.MARGE + (1 - 2 * sortie.MARGE) * r.choice(dessus, 200000)) * 32 + 0.5) / 32
        x, y = r.uniform(-30, 30, (2, len(q))) + np.outer((7.31, 3.77), q) % 1 * 20
        h = sum(w * np.sin(a * x + b * y + f) for a, b, f, w in usure.ONDES) / usure.ecart_ondes() + usure.CUVETTE[0] * ((q * 5.13 + 0.37) % 1 - 0.5)
        couvert = lambda a: (h + usure.NIVEAU[0] * np.sqrt(a) - usure.NIVEAU[1] > 4.0 * max(0.0, 1.0 - 20.0 * a)).mean()
        self.assertEqual(couvert(0.0), 0.0)
        self.assertTrue(0.04 < couvert(0.19) < 0.14, couvert(0.19))
        self.assertTrue(0.25 < couvert(1.0) < 0.45, couvert(1.0))

    def test_une_flaque_est_longue_et_lisse(self):
        """Les ondes courtes ne font que plisser la rive : sans cela, une flaque se brise en confettis."""
        longues = [w for a, b, _, w in usure.ONDES if np.hypot(a, b) < 2.5]
        courtes = [w for a, b, _, w in usure.ONDES if np.hypot(a, b) > 6.0]
        self.assertGreater(min(longues), 5 * max(courtes))


class Formes(unittest.TestCase):
    def setUp(self):
        self.A = Orneur(planches(), 5)

    def test_la_peau_d_une_boule_est_ronde_et_fermee(self):
        v, n, t = volume.peau(lambda p: np.linalg.norm(p, axis=1) - 0.10, [-0.13] * 3, [0.13] * 3, 0.008)
        self.assertLess(np.abs(np.linalg.norm(v, axis=1) - 0.10).max(), 0.0006)
        a = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
        self.assertEqual(set(np.unique(a, axis=0, return_counts=True)[1]), {2})
        g = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        self.assertTrue((np.einsum("ij,ij->i", g, v[t].mean(1)) > 0).all())

    def test_les_fils_d_une_corde_suivent_son_axe(self):
        """Commis à l'envers de leur toron, les fils d'un vrai cordage se voient couchés le long de la corde. Suivre le toron donnait de la pâte à modeler."""
        r = 0.030
        m = self.A.cable([(x, 0, 0.5) for x in np.linspace(0, 0.8, 9)], r, bouts=(None, None), poils=0)
        pl = planches()["Etoffe"]
        _, _, bc, *_ = peint("Etoffe", "toron1", 2048)
        g = bc[..., :3].astype(float).mean(-1)
        m_ = round(0.5 * (len(g) - round(pl.zones["toron1"].h * 2048 / pl.cote)))       # la zone sans sa marge : elle se referme sur sa hauteur
        g = g[m_:len(g) - m_]
        g = g - cv2.GaussianBlur(g, (0, 0), 8)                                           # sans l'ombre du toron : il ne reste que les fils
        x, y = np.arange(g.shape[1]), np.arange(len(g))[:, None]
        pentes = np.linspace(-2, 2, 161)                                                 # moyenner le long des fils garde leur dessin ; en travers, il s'efface
        pente = pentes[np.argmax([g[(y + np.round(s * x).astype(int)) % len(g), x].mean(1).std() for s in pentes])]
        fil = np.array([1.0, pente]) / np.hypot(1, pente)
        q, w = m.v[m.t], m.uv[m.t] * pl.cote * [1, -1]
        E1, E2, d1, d2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], w[:, 1] - w[:, 0], w[:, 2] - w[:, 0]
        det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        k = np.abs(det) > 1e-12
        s, t_ = (fil[0] * d2[:, 1] - fil[1] * d2[:, 0])[k] / det[k], (fil[1] * d1[:, 0] - fil[0] * d1[:, 1])[k] / det[k]
        f = unit(s[:, None] * E1[k] + t_[:, None] * E2[k])
        c = q.mean(1)[k] - [0, 0, 0.5]
        R = np.hypot(c[:, 1], c[:, 2])
        dehors = R > 0.95 * r                                                           # ce qu'on voit : le dos des torons
        travers = (f[:, 2] * c[:, 1] - f[:, 1] * c[:, 2]) / R                           # autour de la corde
        self.assertGreater(dehors.sum(), 200)
        self.assertLess(np.degrees(np.arctan2(np.abs(travers), np.abs(f[:, 0])))[dehors].mean(), 6.0)

    def test_un_bloc_ebreche_reste_ferme(self):
        """Une arête cassée sans couture laissait voir le vide à l'angle des pierres. À 50 cm, un pixel fait 0,33 mm : rien ne doit s'ouvrir davantage."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        from scipy.spatial import cKDTree
        for i in range(4):
            m = Orneur(planches(), i).bloc(0.60, 0.30, 0.20, 0.014, eclats=3, dessous=True)
            r = np.array(cKDTree(m.v).query_ball_point(m.v, 2e-5, return_sorted=True), dtype=object)
            lieu = np.array([q[0] for q in r])
            a = lieu[m.t]
            a = a[(a[:, 0] != a[:, 1]) & (a[:, 1] != a[:, 2]) & (a[:, 2] != a[:, 0])]
            sens = np.concatenate([a[:, [0, 1]], a[:, [1, 2]], a[:, [2, 0]]])
            solde = {}
            for x, y in sens:
                solde[(min(x, y), max(x, y))] = solde.get((min(x, y), max(x, y)), 0) + (1 if x < y else -1)
            bord = np.array([k for k, n in solde.items() if n]).reshape(-1, 2)
            _, groupe = connected_components(coo_matrix((np.ones(len(bord)), bord.T), shape=(len(m.v),) * 2), directed=False)
            for q in np.unique(groupe[bord]):                                          # chaque vide : sa largeur, mesurée en travers de sa longueur
                P = m.v[np.unique(bord[groupe[bord[:, 0]] == q])]
                self.assertLess(2 * np.linalg.svd(P - P.mean(0), compute_uv=False)[1], 0.0006, f"bloc {i} ouvert en {P.mean(0).round(3)}")

    def test_ce_qui_repose_au_sol_ne_le_traverse_pas(self):
        for cle, v in (("glene", "plate"), ("glene", "tas"), ("glene", "goudronnee"), ("coquilles", None), ("feuilles_erable", None)):
            m = catalogue.fabrique(cle, v, cuit=False).m
            self.assertGreater(m.v[:, 2].min(), -0.004, f"{cle}:{v}")
            self.assertLess(m.v[:, 2].min(), 0.02, f"{cle}:{v} flotte")

    def test_une_feuille_tombe_sur_la_precedente(self):
        sol = Sol(0.30, 0.002)
        a = self.A.plaque([(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)], 0.004, "Bois:large1")
        m1 = sol.pose(self.A, a, 0, 0, essais=1)
        m2 = sol.pose(self.A, a, 0.02, 0, essais=1)
        self.assertGreaterEqual(m2.v[:, 2].min(), m1.v[:, 2].max() - 0.0015)


class Catalogue(unittest.TestCase):
    def test_toutes_les_versions_se_batissent(self):
        q = [(c, v) for c, f in catalogue.charge().items() for v in f.variantes]
        with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as ex:
            r = list(ex.map(_version, q, chunksize=2))
        self.assertEqual([x for x in r if x[2]], [])
        self.assertGreater(len(r), 100)

    def test_meme_cle_meme_forme(self):
        a, b = (catalogue.fabrique("coquilles", cuit=False).m for _ in range(2))
        self.assertTrue(np.array_equal(a.v, b.v) and np.array_equal(a.t, b.t) and np.array_equal(a.c, b.c))

    def test_le_vent_ne_separe_pas_ce_qui_est_attache(self):
        for cle, v in (("garde_corps_chene", "filet"), ("filet_jete", None)):
            self.assertEqual(controle.decroches(catalogue.fabrique(cle, v, cuit=False).m), [], cle)


class Fichiers(unittest.TestCase):
    def test_le_fbx_rend_ce_que_l_atelier_a_bati(self):
        """Points, axes, unités, seconde UV, masques et volumes de collision, relus comme l'importateur d'Unreal les lira."""
        p = catalogue.fabrique("bitte_bois", "nue" if "nue" in catalogue.charge()["bitte_bois"].variantes else None, rayons=8)
        octets = sortie.glb("SM_Essai", p.m, p.corps)
        with tempfile.TemporaryDirectory() as d:
            f = fbx.ecrit(sortie.lit(octets), Path(d) / "essai.fbx")
            n = fbx.relit(f)["noeuds"]
        ucx = [k for k in n if k.startswith("UCX_")]
        self.assertEqual(len(ucx), len(p.corps))
        q = n["SM_Essai"]
        self.assertEqual(len(q["triangles"]), len(p.m.t))
        ue = lambda v: np.array([[v[:, 0].min(), -v[:, 1].max(), v[:, 2].min()], [v[:, 0].max(), -v[:, 1].min(), v[:, 2].max()]]) * 100
        self.assertLess(np.abs(np.array([q["points"].min(0), q["points"].max(0)]) - ue(p.m.v)).max(), 0.01)
        self.assertEqual(len(q["uv"]), 2)
        self.assertLess(np.abs(np.sort(q["masques"][:, 2]) - 0.5).max(), 0.003)       # le témoin : aucune courbe sRGB en route


class Plan(unittest.TestCase):
    def setUp(self):
        self.plan = poses.developpe(json.loads((ICI.parent / "envois" / "quai_3.json").read_text(encoding="utf-8"))["plan"])

    def test_tout_ce_qui_est_pose_existe(self):
        connus = {f.modele(v) for f in catalogue.charge().values() for v in f.variantes}
        self.assertEqual(poses.modeles(self.plan) - connus, set())

    def test_les_lames_couvrent_le_pont_sans_se_chevaucher(self):
        q, = (a for a in self.plan["ajoute"] if a["modele"].startswith("SM_Decor_LamePont"))
        long = {f"SM_Decor_LamePont_{v.title().replace('_', '')}": n * poses.SOLIVE for v, n in [*((f"longue_{c}", 6) for c in "abcde"), ("moyenne_a", 4), ("moyenne_b", 4), ("courte", 2)]}
        rangs = {}
        for k, l in [(q["modele"], [[0, 0, 0, 0]])] + list(q["garnit"].items()):
            for x, y, *_ in l:
                rangs.setdefault(round(y / 100 / poses.LAME * 4), []).append((x / 100 - long[k] / 2, x / 100 + long[k] / 2))
        self.assertGreater(len(rangs), 5)
        for r in rangs.values():
            r.sort()
            self.assertTrue(all(abs(b0 - a1) < 0.02 for (_, a1), (b0, _) in zip(r, r[1:])), "un trou ou un chevauchement dans un rang de lames")

    def test_aucune_echelle_negative(self):
        """Une instance retournée par une échelle négative serait noire : Unreal ne sait pas la dessiner."""
        for a in self.plan["ajoute"]:
            self.assertGreater(a["echelle"], 0)
            for l in a.get("garnit", {}).values():
                self.assertTrue(all(i[4] > 0 for i in l))


if __name__ == "__main__":
    unittest.main()
