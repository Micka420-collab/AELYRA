"""Les gestes et les règles : ce que la bête montre est exactement ce que le serveur décide.

Une règle changée dans `design/data` sans son geste, ou l'inverse, fait échouer ces essais avec un message qui dit quoi
régler. Rien n'est recopié ici : les valeurs viennent des tables du jeu.
"""
import json
import math
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from creatures import betes as B  # noqa: E402
from creatures import mouvement as Mv  # noqa: E402
from creatures import prises as P  # noqa: E402
from creatures import regles as R  # noqa: E402

BETES = B.noms()
CAS = [(i, a) for i in BETES for a in B.bete(i).ages]


def _gestes(cas):
    return B.bete(cas[0]).gestes(cas[1])


@lru_cache(maxsize=1)
def tous_les_gestes() -> dict:
    """Chaque bête à chaque âge, calculés de front : la mort se simule, elle prend quelques secondes."""
    n = min(len(CAS), os.cpu_count() or 1, 4)
    if n < 2:
        return {c: _gestes(c) for c in CAS}
    with ProcessPoolExecutor(n, mp_context=mp.get_context("fork")) as ex:
        return dict(zip(CAS, ex.map(_gestes, CAS)))


def geste_simple(nom="coup", duree=1.0, cadence=60, **kw):
    """Une racine et un poing qui file de 0 à 1,8 m devant, au ras du sol."""
    n = round(duree * cadence) + (0 if kw.get("boucle") else 1)
    poses = [{"racine": np.eye(4), "poing": Mv.pose4(np.eye(3), (180.0 * k / max(n - 1, 1), 0, 2.0))} for k in range(n)]
    return Mv.Geste(nom, poses, cadence, **kw)


COUP = R.Attaque("coup", "Coup", "lève le poing", 0.5, 0.5, 2.0, 100.0, "cone", 60.0)
POING = {"poing": P.Prise("poing", "poing", (10.0, 0, 0))}


class Regles(unittest.TestCase):
    def test_les_tables_du_jeu_sont_lues_en_centimetres(self):
        c = R.lit("keel_crab")
        brut = {x["id"]: x for x in json.loads((R.DONNEES / "creature_combat.json").read_text(encoding="utf-8"))["records"]}["keel_crab"]
        self.assertEqual((c.vitesse, c.rayon), (brut["speed_mps"] * 100, brut["radius_m"] * 100))
        self.assertEqual({a["id"] for a in brut["attacks"]}, set(c.attaques))
        for a in brut["attacks"]:
            x = c.attaques[a["id"]]
            self.assertEqual((x.preparation, x.portee, x.forme), (a["cast_s"], a["range_m"] * 100, a["shape"]["type"]))
            self.assertAlmostEqual(x.duree, a["cast_s"] + a["recover_s"])

    def test_toutes_les_creatures_se_lisent(self):
        for i in R._table(R.DONNEES / "creatures.json"):
            c = R.lit(i)
            self.assertGreater(c.longueur, 0, i)
            for a in c.attaques.values():
                self.assertGreater(a.duree, 0, a.id)

    def test_une_creature_paisible_n_a_ni_attaque_ni_vitesse(self):
        combat = R._table(R.DONNEES / "creature_combat.json")
        paisible = next(i for i in R._table(R.DONNEES / "creatures.json") if i not in combat)
        c = R.lit(paisible)
        self.assertEqual((c.attaques, c.vitesse, c.rayon), ({}, 0.0, 0.0))

    def test_creature_inconnue(self):
        with self.assertRaisesRegex(KeyError, "kraken n'est pas dans creatures.json"):
            R.lit("kraken")

    def test_la_taille_change_les_longueurs_pas_les_durees(self):
        c, g = R.lit("keel_crab"), R.lit("keel_crab").a_taille(1.8)
        self.assertAlmostEqual(g.longueur, 1.8 * c.longueur)
        for i, a in c.attaques.items():
            self.assertAlmostEqual(g.attaques[i].portee, 1.8 * a.portee)
            self.assertAlmostEqual(g.attaques[i].rayon, 1.8 * a.rayon)
            self.assertEqual((g.attaques[i].preparation, g.attaques[i].retour, g.attaques[i].angle), (a.preparation, a.retour, a.angle))
        self.assertEqual(g.vitesse, c.vitesse)
        with self.assertRaises(ValueError):
            c.a_taille(0)


class Accord(unittest.TestCase):
    """Le contrôle lui-même : il accepte un geste juste et nomme chaque désaccord."""

    def juste(self, **kw):
        return geste_simple(**{**dict(contacts=(0.5,), frappe=("poing",), fenetre=(0.4, 0.6)), **kw})

    def refuse(self, g, a, motif):
        with self.assertRaisesRegex(ValueError, motif):
            R.accorde(g, a, P.frappes(g, POING))

    def test_un_geste_juste_passe(self):
        g = self.juste()
        r = R.accorde(g, COUP, P.frappes(g, POING))
        self.assertEqual((r["contact_s"], r["portee_cm"], r["onde_cm"]), (0.5, 100.0, 0.0))

    def test_une_regle_changee_est_refusee_avec_son_nom(self):
        g = self.juste()
        for change, motif in ((dict(preparation=0.6), r"touche à 0,5 s, la règle frappe à 0,6 s \(cast_s\)"), (dict(retour=0.7), r"dure 1 s, la règle compte 1,2 s"),
                              (dict(portee=200.0), r"il manque environ 100 cm d'élan \(Geste.bond\)"), (dict(portee=60.0), "traverserait des cibles"),
                              (dict(id="autre"), "le serveur attend autre")):
            self.refuse(g, replace(COUP, **change), motif)

    def test_l_elan_compte_dans_la_portee(self):
        loin = replace(COUP, portee=190.0)
        self.refuse(self.juste(), loin, "manque environ 90 cm")
        g = self.juste(bond=(0.3, 0.5, 90.0))
        R.accorde(g, loin, P.frappes(g, POING))
        self.refuse(self.juste(bond=(0.3, 0.6, 90.0)), loin, "l'élan arrive à 0,6 s, après le contact à 0,5 s")

    def test_hors_du_cone_ou_du_couloir(self):
        g = self.juste()
        cote = {"poing": np.array([70.0, 70.0, 0])}
        with self.assertRaisesRegex(ValueError, "à 45 degrés de l'axe, hors du cône de 60 degrés"):
            R.accorde(g, COUP, cote)
        with self.assertRaisesRegex(ValueError, "à 70 cm de l'axe, hors du couloir de 80 cm"):
            R.accorde(g, replace(COUP, forme="line", largeur=80.0), cote)

    def test_une_onde_part_du_sol(self):
        onde = replace(COUP, forme="around", rayon=300.0)
        g = self.juste()
        self.assertEqual(R.accorde(g, onde, P.frappes(g, POING))["onde_cm"], 300.0)
        with self.assertRaisesRegex(ValueError, "poing reste à 60 cm du sol, l'onde de 300 cm"):
            R.accorde(g, onde, {"poing": np.array([50.0, 0, 60.0])})

    def test_marques_illisibles(self):
        for kw, motif in ((dict(contacts=(0.505,)), "ne tombe pas sur une image"), (dict(contacts=(0.7, 0.5)), "ne se suivent pas"), (dict(frappe=()), "aucun point d'accroche ne frappe"),
                          (dict(fenetre=(0.6, 0.7)), "ne contient pas le dernier contact"), (dict(fenetre=(0.4, 1.4)), "sort du geste"),
                          (dict(contacts=(0.45, 0.5)), "avant le coup d'avertissement de 0,45 s"), (dict(bond=(0.5, 0.3, 10.0)), "l'élan"), (dict(lueur=((0.5, 2), (0.2, 1))), "lueur ne se suivent pas"),
                          (dict(lueur=((0.0, 1), (0.5, -1))), "négative")):
            with self.subTest(motif):
                self.assertRegex(" ; ".join(R.controle_marques(self.juste(**kw))), motif)

    def test_un_point_qui_n_existe_pas(self):
        with self.assertRaisesRegex(ValueError, "frappe avec corne, que la bête n'a pas"):
            P.frappes(self.juste(frappe=("corne",)), POING)

    def test_la_course_suit_la_regle(self):
        c = R.lit("keel_crab")
        R.accorde_course(geste_simple("course", boucle=True, vitesse=c.vitesse), c)
        with self.assertRaisesRegex(ValueError, r"ses pas vont avec 200 cm/s, la règle dit \d+ cm/s"):
            R.accorde_course(geste_simple("course", boucle=True, vitesse=200.0), c)
        with self.assertRaisesRegex(ValueError, "ne boucle pas"):
            R.accorde_course(geste_simple("course", vitesse=c.vitesse), c)

    def test_les_tables_ne_sont_pas_recopiees(self):
        """La même table, une valeur changée : le contrôle lit bien le fichier, pas un souvenir."""
        with tempfile.TemporaryDirectory() as d:
            for n in ("creatures.json", "creature_combat.json"):
                shutil.copy(R.DONNEES / n, d)
            f = Path(d) / "creature_combat.json"
            t = json.loads(f.read_text(encoding="utf-8"))
            next(x for x in t["records"] if x["id"] == "keel_crab")["speed_mps"] = 9.9
            f.write_text(json.dumps(t), encoding="utf-8")
            self.assertAlmostEqual(R.lit("keel_crab", Path(d)).vitesse, 990.0)
        self.assertNotAlmostEqual(R.lit("keel_crab").vitesse, 990.0)


class Prises(unittest.TestCase):
    def test_rotateur_et_son_inverse(self):
        alea = np.random.default_rng(3)
        for _ in range(200):
            q, _r = np.linalg.qr(alea.normal(size=(3, 3)))
            q *= np.sign(np.linalg.det(q))
            np.testing.assert_allclose(P.du_rotateur(*P.rotateur(q)), q, atol=1e-9)
        # à la verticale, le lacet n'a plus de sens : la rotation reste juste quand même
        for axe in ("haut", "bas"):
            q = P.retourne(Mv.pose4(P.AXES[axe], (0, 0, 0)))[:3, :3]
            np.testing.assert_allclose(P.du_rotateur(*P.rotateur(q)), q, atol=1e-9)

    def test_rotateur_connu(self):
        """Valeurs vérifiées à la main : lacet positif vers la droite (+Y), tangage positif vers le haut."""
        np.testing.assert_allclose(P.du_rotateur(0, 0, 90)[:, 0], [0, 1, 0], atol=1e-12)
        np.testing.assert_allclose(P.du_rotateur(0, 90, 0)[:, 0], [0, 0, 1], atol=1e-12)
        np.testing.assert_allclose(P.du_rotateur(90, 0, 0)[:, 1], [0, 0, -1], atol=1e-12)

    def test_retourner_deux_fois_ne_change_rien(self):
        m = Mv.pose4(Mv.assiette(20, -35, 70), (1, 2, 3))
        np.testing.assert_allclose(P.retourne(P.retourne(m)), m, atol=1e-12)
        np.testing.assert_allclose(P.retourne(m)[:3, 3], [1, -2, 3])
        self.assertAlmostEqual(np.linalg.det(P.retourne(m)[:3, :3]), 1.0)

    def test_retourner_un_enfant_ou_sa_chaine_revient_au_meme(self):
        """Unreal compose les places locales retournées : il doit retomber sur la place globale retournée."""
        a, b = Mv.pose4(Mv.assiette(10, 20, 30), (1, 2, 3)), Mv.pose4(Mv.assiette(-40, 5, 60), (-4, 5, 6))
        np.testing.assert_allclose(P.retourne(a) @ P.retourne(b), P.retourne(a @ b), atol=1e-12)

    def test_axes_refuses(self):
        for axes in (np.diag([1.0, 1, -1]), np.eye(3) * 2, np.eye(2)):
            with self.assertRaisesRegex(ValueError, "ses axes ne forment pas une rotation"):
                P.Prise("x", "corps", (0, 0, 0), axes)
        with self.assertRaisesRegex(ValueError, "place illisible"):
            P.Prise("x", "corps", (0, float("nan"), 0))

    def test_fiche_d_un_geste(self):
        g = geste_simple(contacts=(0.25, 0.5), frappe=("poing",), fenetre=(0.4, 0.6), bond=(0.3, 0.5, 90.0), lueur=((0.0, 1), (0.5, 3), (1.0, 1)))
        f = json.loads(json.dumps(P.fiche_geste(g, POING, replace(COUP, forme="around", rayon=300.0), "A_x.fbx")))
        self.assertEqual([c["porte"] for c in f["contacts"]], [False, True])
        self.assertEqual([c["onde_cm"] for c in f["contacts"]], [0.0, 300.0])           # le coup d'avertissement ne porte pas l'onde
        self.assertEqual([c["surface"] for c in f["contacts"]], [None, None])
        self.assertEqual(len(f["positions_cm"]["poing"]), len(g.poses))
        self.assertEqual(f["elan"], {"debut_s": 0.3, "fin_s": 0.5, "max_cm": 90.0})
        x = f["contacts"][1]["points"]["poing"]
        self.assertAlmostEqual(x["position_cm"][0], 100.0)
        self.assertAlmostEqual(x["arrivee_cm_s"][0], 180.0, places=1)
        self.assertEqual(x["sol_cm"][2], 0.0)

    def test_les_pas_d_une_boucle(self):
        pose = np.ones(60, bool)
        pose[10:20] = False
        pose[50:] = False
        g = geste_simple("marche", boucle=True, appuis={"poing": pose})
        self.assertEqual([x["instant_s"] for x in P.fiche_geste(g, POING)["pas"]], [0.0, round(20 / 60, 6)])


class Bestiaire(unittest.TestCase):
    """Toutes les bêtes du registre, à tous leurs âges."""

    def chaque(self, f):
        """Un essai par bête et par âge : une faute à un âge n'empêche pas de voir les autres."""
        for (i, age), gestes in tous_les_gestes().items():
            with self.subTest(bete=i, age=age):
                f(B.bete(i), age, gestes)

    def test_chaque_geste_tient_debout(self):
        def f(b, age, gestes):
            sq, k = b.ossature(age), b.ages[age].taille
            for n, g in gestes.items():
                self.assertEqual(n, g.nom)
                self.assertIn(g.cadence, (30, 60), n)
                self.assertEqual(R.controle_marques(g), [], n)
                r = Mv.controle_geste(g, sq, b.bouts(age), b.libres, glisse=0.15 * max(k, 1.0))
                self.assertAlmostEqual(r["duree"], g.duree, places=4)
        self.chaque(f)

    def test_les_gestes_attendus_sont_la(self):
        def f(b, age, gestes):
            attaques = set(b.regle(age).attaques)
            self.assertLessEqual({"attente", "marche", b.course, "touche", "mort"} | attaques, set(gestes))
            self.assertEqual({n for n in gestes if n.startswith("ca_")} - attaques, set(), "des gestes d'attaque sans règle")
            self.assertTrue(gestes["attente"].boucle and gestes["marche"].boucle and gestes[b.course].boucle)
            self.assertFalse(gestes["touche"].boucle or gestes["mort"].boucle)
        self.chaque(f)

    def test_chaque_attaque_suit_sa_regle(self):
        def f(b, age, gestes):
            for i, a in b.regle(age).attaques.items():
                with self.subTest(attaque=i):
                    self.assertEqual(R.ecarts(gestes[i], a, P.frappes(gestes[i], b.prises(age))), [])
        self.chaque(f)

    def test_la_course_suit_la_vitesse_du_serveur(self):
        def f(b, age, gestes):
            R.accorde_course(gestes[b.course], b.regle(age))
            self.assertLess(0, gestes["marche"].vitesse)
            self.assertLess(gestes["marche"].vitesse, gestes[b.course].vitesse)
        self.chaque(f)

    def test_la_lueur_annonce_le_coup(self):
        def f(b, age, gestes):
            for i, a in b.regle(age).attaques.items():
                with self.subTest(attaque=i):
                    l = gestes[i].lueur
                    self.assertTrue(l, "aucune lueur n'annonce le coup (Geste.lueur)")
                    t, f = np.array(l, float).T
                    self.assertEqual((f[0], f[-1]), (1.0, 1.0), "la lueur part du repos et y revient")
                    self.assertGreater(f.max(), 1.5)
                    monte, haut = t[np.nonzero(np.diff(f) > 0)[0][0]], t[f.argmax()]
                    self.assertLessEqual(haut, a.preparation + 1e-6, "l'éclat le plus fort vient après le coup")
                    self.assertGreaterEqual(a.preparation - monte, 0.2, "l'annonce est trop courte pour réagir")
        self.chaque(f)

    def test_la_lueur_s_eteint_a_la_mort(self):
        def f(b, age, gestes):
            l = gestes["mort"].lueur
            self.assertTrue(l and l[-1][1] == 0.0, "la lueur doit finir à zéro (Geste.lueur)")
        self.chaque(f)

    def test_un_geste_part_du_repos(self):
        """Sans cela, quelque chose saute à la première image. La fin compte aussi, sauf pour la mort, qui se tient."""
        def f(b, age, gestes):
            sq, k = b.ossature(age), b.ages[age].taille
            repos = {n: sq.matrice(n) for n in sq.noms}
            loin = lambda q, r: Mv.angle(q[:3, :3].T @ r[:3, :3]) + float(np.linalg.norm(q[:3, 3] - r[:3, 3])) / k
            for n, g in gestes.items():
                if not g.boucle:
                    for quoi, pose in (("départ", g.poses[0]),) + ((("arrivée", g.poses[-1]),) if n != "mort" else ()):
                        with self.subTest(geste=n, image=quoi):
                            pire, os_ = max((loin(pose[o], repos[o]), o) for o in sq.noms)
                            self.assertLess(pire, 3.0, f"{os_} n'est pas au repos (degrés + centimètres)")
        self.chaque(f)

    def test_points_d_accroche(self):
        def f(b, age, gestes):
            sq, prises, k = b.ossature(age), b.prises(age), b.ages[age].taille
            repos = {n: sq.matrice(n) for n in sq.noms}
            for n, p in prises.items():
                self.assertEqual(n, p.nom)
                self.assertIn(p.os, sq.noms, n)
                m = p.monde(repos)
                self.assertLess(np.linalg.norm(m[:3, 3]), 1.2 * b.regle(age).longueur, f"{n} flotte loin de la bête")
                self.assertGreater(m[2, 3], -0.5 * k, f"{n} est sous le sol")
                self.assertTrue(n.isascii() and n == n.lower())
            for g in gestes.values():
                self.assertLessEqual(set(g.frappe), set(prises), g.nom)
        self.chaque(f)

    def test_le_repere_convenu(self):
        """La racine au sol et neutre, la bête tournée vers +X, chaque os après son parent."""
        def f(b, age, _):
            sq, vus = b.ossature(age), set()
            np.testing.assert_allclose(sq.matrice("racine"), np.eye(4), atol=1e-12)
            for n in sq.noms:
                p = sq.os[n].parent
                self.assertTrue(p in vus or (p is None and n == "racine"), n)
                self.assertTrue(n.isascii() and n == n.lower(), n)
                vus.add(n)
            self.assertGreater(sq["tete"][0], sq["corps"][0])
        self.chaque(f)

    def test_un_seul_squelette_par_espece(self):
        for i in BETES:
            b = B.bete(i)
            formes = {a: tuple((n, b.ossature(a).os[n].parent) for n in b.ossature(a).noms) for a in b.ages}
            self.assertEqual(len(set(formes.values())), 1, "un âge a d'autres os que les autres")


class Registre(unittest.TestCase):
    def test_noms_de_fichiers(self):
        b = B.bete("keel_crab")
        self.assertEqual(b.maillage("adult"), "SK_CrabeDeQuille_Adult")
        self.assertEqual(b.texture("adult", "ORM"), "T_CrabeDeQuille_Adult_ORM")
        with self.assertRaisesRegex(KeyError, "n'a pas d'âge 'ancient'"):
            b.maillage("ancient")

    def test_budgets_et_tailles_des_regles(self):
        for i in BETES:
            b, c = B.bete(i), R.lit(i)
            principal = b.ages.get("adult") or next(iter(b.ages.values()))
            self.assertEqual(principal.triangles, c.triangles, "le budget du registre n'est plus celui de creatures.json")
            self.assertEqual(principal.taille, 1.0)
            for a in b.ages.values():
                if a.id:
                    self.assertEqual(a.taille, B.TAILLES[a.id])
            self.assertFalse(c.boss and len(b.ages) > 1, "un boss n'a pas d'âge")

    def test_une_espece_ne_s_inscrit_qu_une_fois(self):
        with self.assertRaisesRegex(ValueError, "déjà dans le registre"):
            B.inscrit(B.bete("keel_crab"))
        with self.assertRaisesRegex(KeyError, "bête inconnue : kraken ; connues : "):
            B.bete("kraken")

    def test_les_quatre_ages_convenus(self):
        self.assertEqual({k: a.taille for k, a in B.CRABE_AGES.items()}, {"young": 0.6, "adult": 1.0, "elder": 1.4, "doyen": 1.8})
        self.assertTrue(set(B.bete("keel_crab").ages) <= set(B.CRABE_AGES))
        self.assertLessEqual(max(a.triangles for a in B.CRABE_AGES.values()), 30000)
        self.assertTrue(all(math.isfinite(a.taille) for a in B.CRABE_AGES.values()))


if __name__ == "__main__":
    unittest.main()
