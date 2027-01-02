"""Tous les modèles du jeu, sans image : forme saine, budget, échelle, repères des armes, morceaux qui tiennent, sculpture suivie."""
import contextlib
import io
import multiprocessing
import os
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

import numpy as np

from tools.objets import images
from tools.objets.atelier import controle as K
from tools.objets.atelier import formes as F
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

# Leur modèle léger s'écarte de la sculpture : `images.py modeles` refuse de les fabriquer, ou les accepte de justesse. Cette liste
# ne doit que raccourcir.
MODELE_A_REPRENDRE = set("""
amber_berry amber_mash amber_sap ash_salt beacon_wick beat_deep beat_faint beat_great bell_bronze calm_lure
caravan_hide_tuft cinder_core coral_staff current_grain dawn_blade extra_plate faultline_axe first_absent_house
first_dead_beacon first_halmyre_gate forge_skewers glider_down glider_harness grilled_sardines gull_bow heart_orea
hearth_feast hold_cord keel_axe keel_coat keel_plate last_glow lauze_roast lauze_turnip lichen_bale living_fiber
memory_thread molt_plate mountain_sleep ninth_hand noon_wax ore_fragment quay_stew rust_crust song_lure stone_egg
strata_axe struck_ink struck_sentence tight_ember twin_knot vigil_feast ward_frost ward_stone warm_broth wind_charm
""".split())
GUERI = 0.95            # part de la limite sous laquelle un objet quitte la liste ; plus près, deux versions de numpy trancheraient autrement

# Un détail du dessin est à reprendre : silhouettes trop proches, emblèmes en escalier, objets trop simples. Aucun essai ne sait le voir.
DESSIN_A_REPRENDRE = set("""
amber_cider clean_water clock_biscuit current_grain drowned_bell echo_shard eleven_knot_cheese empty_plate extra_plate
first_cut_bridge first_rusted_anchor furnace_glass keel_pie ore_fragment quay_stew registry_bell rib_flour
sluice_onion storm_tea tide_crepes two_slices ward_echo ward_fire ward_frost ward_sap ward_stone ward_storm
""".split())
FICHE = Path(__file__).resolve().parents[3] / "docs/production/OBJETS.md"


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


class Fidelite(unittest.TestCase):
    """Le modèle léger suit la sculpture : la même mesure que celle qui arrête la fabrication, sans la cuisson."""

    def test_le_modele_leger_suit_la_sculpture(s):
        """Refait chaque sculpture, réparties entre les cœurs : deux à trois minutes."""
        images.charge()
        donnees, ids = images._donnees(), sorted(RECETTES)
        s.assertEqual(sorted(MODELE_A_REPRENDRE - set(ids)), [], "sans recette")
        with ProcessPoolExecutor(os.cpu_count(), multiprocessing.get_context("spawn"), images.charge) as coeurs:
            mesures = coeurs.map(K.refus, ids, [donnees[i]["category"] for i in ids])
            for i, (part, raison) in zip(ids, mesures):
                with s.subTest(i):
                    if i in MODELE_A_REPRENDRE:
                        s.assertGreater(part, GUERI, "guéri : à retirer de MODELE_A_REPRENDRE")
                    else:
                        s.assertLessEqual(part, 1, raison)

    def test_la_mesure_voit_une_piece_deplacee_ou_oubliee(s):
        images.charge()
        haut, bas = fabrique("heal_draught", "sculpture"), fabrique("heal_draught", "L0", 1.0)
        s.assertEqual(K.pieces_infideles(haut, bas, K.TOLERANCE), [])
        verre = next(p for p in bas.pieces if p.nom == "verre")
        verre.m.bouge(0.6, 0, 0)
        s.assertEqual([nom for nom, *_ in K.pieces_infideles(haut, bas, K.TOLERANCE)], ["verre"])
        verre.m.bouge(-0.6, 0, 0)
        verre.m.taille((1, 1, 0.6))
        s.assertEqual([nom for nom, *_ in K.pieces_infideles(haut, bas, K.TOLERANCE)], ["verre"])

    def test_un_refus_n_arrete_pas_les_suivants(s):
        """La fabrication passe à l'objet suivant, liste les refus à la fin et le dit par son code de sortie."""
        def faux_modele(i, *_):
            if i == "heal_draught":
                raise RuntimeError(f"{i} : le modèle du jeu s'écarte de la sculpture")
            return i
        with tempfile.TemporaryDirectory() as d, mock.patch.object(images, "modele", faux_modele), contextlib.redirect_stdout(io.StringIO()) as dit:
            s.assertEqual(images.main(["modeles", "--ids", "heal_draught,sap_balm", "--sortie", d]), 1)
            s.assertEqual(images.main(["modeles", "--ids", "sap_balm", "--sortie", d]), 0)
        lignes = dit.getvalue().splitlines()
        s.assertEqual(lignes[1:4], ["sap_balm", "1 modèle(s) refusé(s), rien n'est écrit pour eux :", "heal_draught : le modèle du jeu s'écarte de la sculpture"])


class Mesures(unittest.TestCase):
    def test_le_fond_d_un_creux_est_sombre(s):
        """Crasse, rouille et usure suivent cette mesure dans toutes les matières : elle baisse au fond d'un pot et reste claire dehors."""
        from tools.objets.atelier.scene import Piece, occlusion
        pot = F.tour([(0, 0), (1.9, 0, "v"), (2.0, 6, "v"), (1.6, 6, "v"), (1.5, 0.5, "v"), (0, 0.5)])
        verre = F.boule(0.5, centre=(9, 0, 3))
        occlusion([Piece("pot", pot, ("terre", None, {})), Piece("verre", verre, ("verre", None, {}), clair=True)], 6.0)
        r, z, x = np.hypot(pot.v[:, 0], pot.v[:, 1]), pot.v[:, 2], pot.att["occ"]
        fond, dehors = x[(r < 1.45) & (np.abs(z - 0.5) < 1e-6)], x[(r > 1.9) & (z > 1) & (z < 5)]
        s.assertTrue(len(fond) and len(dehors))
        s.assertLess(fond.max(), 0.60)
        s.assertGreater(dehors.min(), 0.90)
        s.assertGreater(verre.att["occ"].min(), 0.90, "rien ne fait d'ombre au verre, pas même lui")


class Fiche(unittest.TestCase):
    def test_la_fiche_annonce_les_vrais_comptes(s):
        """La fiche dit combien d'objets ont un défaut connu : ces nombres sont ceux des listes, et chaque objet existe."""
        texte, recettes = FICHE.read_text("utf-8"), images.charge()
        listes = dict(A_RECOLLER=A_RECOLLER, TOURNE_A_TRAVERS=TOURNE_A_TRAVERS, MODELE_A_REPRENDRE=MODELE_A_REPRENDRE, DESSIN_A_REPRENDRE=DESSIN_A_REPRENDRE)
        for nom, liste in listes.items():
            s.assertEqual(sorted(liste - set(recettes)), [], f"{nom} : sans recette")
            s.assertRegex(texte, rf"\| {len(liste)} \| `{nom}`", nom)
        tous = len(set().union(*listes.values()))
        s.assertIn(f"{tous} objets sur {len(recettes)} ont un défaut connu", texte)
        s.assertIn(f"cela fait {tous} objets différents", texte)


if __name__ == "__main__":
    unittest.main()
