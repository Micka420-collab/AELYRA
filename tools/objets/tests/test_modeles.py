"""Tous les modèles du jeu, sans image : forme saine, budget, échelle, repères des armes, morceaux qui tiennent."""
import unittest

import numpy as np

from tools.objets import images
from tools.objets.atelier import controle as K
from tools.objets.atelier.export import axe_unreal, parties
from tools.objets.recettes import RECETTES, fabrique

# Origine au centre de la prise, +Z vers la pointe, +X vers le tranchant ou la cible : design/vfx/squelette.json. En centimètres.
ARMES = {
    "epees": dict(bas=(-15, -8), haut=(111, 113), reperes={"lame_talon", "lame_pointe"}),
    "haches": dict(bas=(-58, -50), haut=(96, 114), reperes={"lame_talon", "lame_pointe", "main_gauche"}),
    "batons": dict(bas=(-78, -74), haut=(86, 118), reperes={"foyer", "pied_bas", "main_gauche"}),
    "cloches": dict(bas=(-12, -8), haut=(29, 40), reperes={"foyer", "lame_talon", "lame_pointe"}),
    "arcs": dict(bas=(-92, -78), haut=(78, 92), reperes={"corde_haut", "corde_bas", "corde_milieu", "fleche", "main_gauche"}),
}
COURTES = {"sap_dagger": dict(bas=(-9, -6), haut=(35, 40))}

# Un de leurs morceaux ne touche rien. Cette liste ne doit que raccourcir.
A_RECOLLER = set("""
amber_cider arrival_tea ash_salt beacon_wick beat_faint beat_great bell_bronze clock_biscuit current_grain
eleven_knot_cheese extra_plate faultline_axe finder_ink first_absent first_absent_house first_dead_beacon
first_low_sluices first_underways forge_skewers glider_harness grilled_sardines hearth_feast jade_shard keel_coat
keel_pie kelp_cake kelp_ribbon lauze_turnip lichen_bale memory_thread mountain_sleep oath_needle ore_fragment
quay_sardine quay_stew rib_bread rust_crust skyline_thread sluice_onion stone_egg thaw_drops thirteenth_tide_pearl
unpaid_watch vigil_feast
""".split())

# Une de leurs pièces passe à travers l'objet quand elle tourne. Cette liste ne doit que raccourcir.
TOURNE_A_TRAVERS = set("""
eight_centuries first_cut_bridge first_dead_beacon first_halmyre_gate first_low_sluices first_rusted_anchor
first_thousand_names first_underways mountain_sleep rebirth_seal thirteenth_tide_pearl
""".split())


def coupe(o, z):
    """Points où les pièces qui tiennent à l'arme traversent la hauteur `z`."""
    r = []
    for p in o.pieces:
        if not p.flotte:
            t = p.m.v[p.m.tri()]
            for a, b in ((t[:, 0], t[:, 1]), (t[:, 1], t[:, 2]), (t[:, 2], t[:, 0])):
                k = (a[:, 2] > z) != (b[:, 2] > z)
                w = (z - a[k, 2]) / (b[k, 2] - a[k, 2])
                r.append((a[k] + (b[k] - a[k]) * w[:, None])[:, :2])
    return np.concatenate(r)


class Modeles(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        images.charge()
        c.donnees = images._donnees()
        c.objets = {i: fabrique(i, "L0", 1.0) for i in sorted(RECETTES)}

    def chaque(s, essai):
        for i, o in s.objets.items():
            with s.subTest(i):
                essai(i, o)

    def test_maillages_sains(s):
        def essai(_, o):
            noms = [p.nom for p in o.pieces]
            s.assertEqual(sorted({n for n in noms if noms.count(n) > 1}), [], "deux pièces du même nom")
            for p in o.pieces:
                t = p.m.tri()
                s.assertTrue(np.isfinite(p.m.v).all(), p.nom)
                s.assertTrue(len(t) and t.min() >= 0 and t.max() < len(p.m.v), p.nom)
                s.assertTrue(p.matiere, p.nom)
                s.assertTrue(0.25 < K.deplie(p.m) < 6, f"{p.nom} : patron à plat {K.deplie(p.m):.2f} fois l'aire du modèle, sa texture serait illisible")
        s.chaque(essai)

    def test_budget_tenu_sans_changer_d_allure(s):
        """Le plus léger des modèles d'un objet tient toujours dans son budget : `au_budget` n'échoue donc pour aucun."""
        for i in s.objets:
            with s.subTest(i):
                n = RECETTES[i]["vue"].get("budget") or K.BUDGETS.get(s.donnees[i]["category"], 3000)
                s.assertLessEqual(fabrique(i, "L0", 8.0).triangles, n)

    def test_taille_annoncee(s):
        def essai(i, o):
            a, b = o.bornes()
            s.assertLess(abs(float((b - a).max()) / RECETTES[i]["taille"] - 1), 0.45, f"{float((b - a).max()):.1f} cm pour {RECETTES[i]['taille']}")
        s.chaque(essai)

    def test_armes_dans_la_main(s):
        """La prise entoure l'origine et se referme dans une main : c'est ce que le squelette et les effets attendent."""
        def essai(i, o):
            if s.donnees[i]["category"] != "weapon":
                return
            a, b = o.bornes()
            x = ARMES[RECETTES[i]["fn"].__module__.rsplit(".", 1)[-1]]
            for nom, z in (("bas", a[2]), ("haut", b[2])):
                mini, maxi = COURTES.get(i, x)[nom]
                s.assertTrue(mini <= z <= maxi, f"{nom} à {z:.1f} cm au lieu de {mini} à {maxi}")
            s.assertLessEqual(x["reperes"], set(o.reperes))
            for z in (-3.0, 0.0, 3.0):
                q = coupe(o, z)
                main = q[np.abs(q[:, 0]) < 2.2]                 # sans l'arceau d'un sabre, qui passe devant les doigts
                s.assertTrue(2.1 <= np.ptp(main[:, 1]) <= 3.4, f"prise épaisse de {np.ptp(main[:, 1]):.1f} cm à {z:+.0f}")
                s.assertLess(abs(main[:, 1].max() + main[:, 1].min()), 0.3, "prise décalée")
        s.chaque(essai)

    def test_ce_qui_pend_balance_sans_rien_traverser(s):
        """Ruban, battant ou graine au bout d'un fil : la fiche du modèle dit jusqu'où il va, des deux côtés. Un débattement nul
        veut dire que la pièce est déjà prise dans l'objet."""
        vus = 0
        def essai(i, o):
            nonlocal vus
            for nom, _, m in parties(o)[1:]:
                if m["genre"] == "balance":
                    vus += 1
                    a, b = m["angle_min"], m["angle_max"]
                    s.assertTrue(-30 <= a <= 0 <= b <= 30 and b - a >= 8, f"{nom} : de {a:.0f} à {b:.0f} degrés")
        s.chaque(essai)
        s.assertGreaterEqual(vus, 9)

    def test_ce_qui_tourne_ne_traverse_rien(s):
        """Un anneau qui fait le tour d'un objet ne doit pas y entrer en chemin."""
        def essai(i, o):
            tours = [(nom, K.debattement(o, g, m["centre"], m["axe"], 360.0, 3.0)[1]) for nom, g, m in parties(o)[1:] if m["genre"] == "tourne"]
            pris = [f"{nom} à {a:.0f} degrés" for nom, a in tours if a < 357]
            if i in TOURNE_A_TRAVERS:
                s.assertTrue(pris, "réparé : à retirer de TOURNE_A_TRAVERS")
            else:
                s.assertEqual(pris, [])
        s.chaque(essai)

    def test_le_meme_angle_dans_unreal(s):
        """Le repère d'Unreal est un miroir du nôtre : le même angle autour de l'axe de la fiche doit y faire le même geste."""
        g, miroir = np.random.default_rng(5), np.diag([1.0, -1.0, 1.0])
        for a in g.normal(size=(20, 3)):
            a, t = a / np.linalg.norm(a), float(g.uniform(-180, 180))
            np.testing.assert_allclose(miroir @ K.tourne(a, t) @ miroir, K.tourne(axe_unreal(a), t), atol=2e-3)

    def test_rien_ne_flotte(s):
        """Un morceau que rien ne tient se voit tout de suite. Ceux de la liste sont connus et restent à reprendre."""
        def essai(i, o):
            r = K.flottants(o, sol=s.donnees[i]["category"] not in ("weapon", "armor"))
            if i in A_RECOLLER:
                s.assertTrue(r, "recollé : à retirer de A_RECOLLER")
            else:
                s.assertEqual(r, [])
        s.chaque(essai)


if __name__ == "__main__":
    unittest.main()
