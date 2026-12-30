"""La chaîne entière, sur une petite bête faite en quelques secondes : textures, maillages, gestes et rapport.

La cuisson, la réduction, l'écriture et la relecture sont les vraies. Seul le masque des livrées est ajouté par l'essai
tant que la cuisson des bêtes n'est pas là. Demande le module bpy.
"""
import json
import re
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

import goutte  # noqa: E402
from creatures import animations as An  # noqa: E402
from creatures import betes as B  # noqa: E402
from creatures import montage, reserve  # noqa: E402
from creatures import mouvement as Mv  # noqa: E402
from creatures import produire as U  # noqa: E402
from creatures import regles as R  # noqa: E402
from creatures import teinte as T  # noqa: E402
from creatures import trames as Tr  # noqa: E402
from personnages.empreintes import empreinte  # noqa: E402
from personnages.maillage import Maillage  # noqa: E402

MUET = lambda *_: None
VRAIE_CUISSON = U._cuit()


def cuit_avec_masque(jeu, scenes, taille, sur, **k):
    """La vraie cuisson, et un masque uni si elle n'en rend pas encore."""
    r = VRAIE_CUISSON(jeu, scenes, taille, sur, **k)
    r.setdefault("M", np.dstack([np.full((taille, taille), x, np.uint8) for x in (255, 0, 0, 128)]))
    return r


class Chaine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.d = Path(t.name)
        for p in (mock.patch.object(reserve, "DOSSIER", cls.d / "reserve"), mock.patch.object(U, "_cuit", lambda: cuit_avec_masque)):
            p.start()
            cls.addClassCleanup(p.stop)
        (cls.d / "reserve").mkdir()
        cls.b = goutte.bete()
        fait = lambda *e: json.loads(json.dumps(U.produit(cls.b, "adult", cls.d / "sortie", e, taille=256, sur=1, rayons=8, processus=1, dire=MUET)))
        cls.seuls, cls.presque, cls.r = fait("animer"), fait("peindre", "exporter"), fait("animer")
        cls.dossier = cls.d / "sortie" / "Goutte_Adult"

    def refuse(self, b, motif, *etapes, **k):
        with self.assertRaisesRegex(ValueError, motif):
            U.produit(b, "adult", self.d / "refus", etapes or U.ETAPES, **{**dict(taille=256, sur=1, rayons=8, processus=1, dire=MUET), **k})

    def test_les_etapes_se_completent(self):
        self.assertEqual(self.seuls["manque"], ["étape peindre", "étape exporter", "place occupée par les gestes (refaire « animer » après « exporter »)"])
        self.assertEqual(self.presque["manque"], ["place occupée par les gestes (refaire « animer » après « exporter »)"])
        self.assertFalse(self.presque["complet"])
        self.assertEqual((self.r["manque"], self.r["complet"]), ([], True))

    def test_le_rapport_decrit_les_fichiers_livres(self):
        livres = {f.name for f in self.dossier.iterdir()} - {"rapport.json", "assemblage.npz"}
        self.assertEqual(set(self.r["sha256"]), livres)
        for n, h in self.r["sha256"].items():
            self.assertEqual(h, empreinte(self.dossier / n), n)
        self.assertEqual(json.loads((self.dossier / "rapport.json").read_text(encoding="utf-8")), self.r)

    def test_les_sources_sont_datees_sans_chemin_prive(self):
        s = self.r["sources"]
        for f in ("tools/creatures/produire.py", "tools/creatures/animations.py", "tools/creatures/sculpture.py", "tools/personnages/cuisson.py", "design/data/creature_combat.json"):
            self.assertEqual(s[f], empreinte(U.OUTILS.parent / f))
        texte = (self.dossier / "rapport.json").read_text(encoding="utf-8") + (self.dossier / self.r["gestes"]).read_text(encoding="utf-8")
        self.assertNotIn(str(Path.home()), texte)
        self.assertNotIn(str(self.d), texte)

    def test_textures(self):
        import cv2
        self.assertEqual({k: x["srgb"] for k, x in self.r["textures"].items()}, {"BC": True, "N": False, "ORM": False, "M": False})
        for k, x in self.r["textures"].items():
            im = cv2.imread(str(self.dossier / x["fichier"]), cv2.IMREAD_UNCHANGED)
            self.assertEqual(im.shape, (256, 256, 4 if k in ("BC", "M") else 3), k)
        # la peau verte et la corne brune sont bien au rendez-vous : la goutte occupe plus de place que ses pieds
        bc = cv2.imread(str(self.dossier / "T_Goutte_Adult_BC.png"))
        self.assertGreater((bc[..., 1] > bc[..., 2]).mean(), 0.5)

    def test_niveaux_de_detail(self):
        m, e = self.r["maillages"], self.r["ecrans"]
        self.assertEqual([x["fichier"] for x in m], [f"SK_Goutte_Adult_LOD{i}.fbx" for i in range(4)])
        self.assertTrue(all(a["triangles"] > b["triangles"] for a, b in zip(m, m[1:])))
        self.assertTrue(all(a > b > 0 for a, b in zip(e, e[1:])) and e[0] == 1.0)
        rayon = 0.5 * np.linalg.norm(np.ptp(np.array(self.r["bornes_cm"]["repos"]), axis=0))
        for x, k in zip(m[1:], e[1:]):
            self.assertLessEqual(x["erreur_cm"] * k / (2 * rayon) * U.LIGNES, 1.02, "l'erreur dépasse un pixel à l'écran où ce niveau apparaît")
        self.assertEqual({tuple(x["matieres"]) for x in m}, {("M_Goutte",)})

    def test_gestes_du_jeu(self):
        f = json.loads((self.dossier / self.r["gestes"]).read_text(encoding="utf-8"))
        self.assertEqual((f["bete"], f["age"], f["taille"], f["surfaces"]), (goutte.ID, "adult", 1.0, ["eau", "pierre", "bois", "herbe"]))
        for n, a in self.b.regle("adult").attaques.items():
            g = f["gestes"][n]
            self.assertEqual((g["contacts"][-1]["instant_s"], g["contacts"][-1]["porte"], g["regle"]["id"]), (a.preparation, True, n))
            self.assertEqual(g["contacts"][-1]["onde_cm"], a.rayon if a.forme == "around" else 0)
            self.assertTrue((self.dossier / f"{g['fichier']}.fbx").exists())
            self.assertEqual(len(g["positions_cm"]["corne"]), g["images"])
        self.assertEqual(len(f["gestes"]["course"]["pas"]), 2)
        # un geste par ligne : un changement se lit d'un coup d'œil dans une comparaison
        lignes = (self.dossier / self.r["gestes"]).read_text(encoding="utf-8").splitlines()
        self.assertEqual(sum(l.startswith("  ") for l in lignes), len(f["gestes"]))

    def test_la_place_de_chaque_geste_est_connue(self):
        b = self.r["bornes_cm"]
        self.assertEqual(set(b["gestes"]), {x["geste"] for x in self.r["animations"]})
        slam = next(a.id for a in self.b.regle("adult").attaques.values() if a.forme == "around")
        self.assertLess(b["gestes"][slam][0][2], b["repos"][0][2] - 2, "le corps descend dans ce geste")

    def test_deux_modeles_melanges_se_voient(self):
        r = json.loads(json.dumps(self.r))
        r["etapes"]["peindre"]["modele"] = "autre"
        r["etapes"]["animer"]["squelette"] = "autre"
        self.assertEqual(U.ce_qui_manque(r), ["peindre et exporter n'ont pas été faits sur le même modèle", "exporter et animer n'ont pas été faits sur le même squelette"])
        del r["textures"]["M"]
        self.assertIn("masque des livrées (M)", U.ce_qui_manque(r))

    def test_une_matiere_sans_peintre_est_dite_avant_de_sculpter(self):
        jamais = mock.Mock(side_effect=AssertionError("rien ne doit être sculpté"))
        self.refuse(goutte.bete(peintres=lambda age: {"goutte_peau": None}, monte=jamais), r"matières sans peintre : goutte_corne \(pièce pied\)")

    def test_un_modele_trop_lourd(self):
        self.refuse(goutte.bete(ages={"adult": B.Age("adult", "Goutte", 1.0, 100)}), r"\d+ triangles, le budget est de 100", "exporter")

    def test_une_regle_sans_son_geste(self):
        id_ = next(iter(self.b.regle("adult").attaques))
        self.refuse(goutte.bete(gestes=lambda age: {k: g for k, g in goutte.gestes().items() if k != id_}), f"{id_} : aucune animation pour cette attaque", "animer")
        court = lambda age: {k: replace(g, bond=None) for k, g in goutte.gestes().items()}
        self.refuse(goutte.bete(gestes=court), "ne suivent pas les règles du serveur : .* cm d'élan", "animer")
        lent = lambda age: {k: replace(g, vitesse=100.0, appuis={}) if k == "course" else g for k, g in goutte.gestes().items()}
        self.refuse(goutte.bete(gestes=lent), "ses pas vont avec 100 cm/s", "animer")

    def test_reglages_impossibles(self):
        self.refuse(self.b, r"étapes inconnues : \['cuire'\]", "cuire")
        self.refuse(self.b, "puissance de deux", taille=1000)
        self.refuse(goutte.bete(prefixe="autre", peintres=lambda age: {"autre_peau": None, "autre_corne": None}), "le montage s'appelle goutte, le registre attend autre", "exporter")

    def test_un_dossier_ne_sert_qu_a_une_bete(self):
        d = self.d / "melange" / "Goutte_Adult"
        d.mkdir(parents=True)
        (d / "rapport.json").write_text(json.dumps(dict(version=1, bete=dict(id="autre"), age=dict(id="adult"))), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "décrit autre chose que keel_crab adult"):
            U.produit(self.b, "adult", self.d / "melange", ("animer",), dire=MUET)


class Animations(unittest.TestCase):
    """Le contrôle relit le fichier octet par octet : il doit voir le moindre écart."""

    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.sq, cls.g = goutte.ossature(), goutte.gestes()["course"]
        cls.f = An.ecrit_anim(cls.g, cls.sq, Path(t.name) / "A_Essai.fbx")

    def refuse(self, g, motif, sq=None):
        with self.assertRaisesRegex(ValueError, motif):
            An.controle_anim(self.f, g, sq or self.sq)

    def autre(self, i, os_, m):
        p = [dict(x) for x in self.g.poses]
        p[i][os_] = p[i][os_] @ m
        return replace(self.g, poses=p)

    def test_le_fichier_est_juste(self):
        r = An.controle_anim(self.f, self.g, self.sq)
        self.assertEqual((r["cles"], r["os"], r["boucle"]), (len(self.g.poses) + 1, 4, True))
        self.assertAlmostEqual(r["duree_s"], self.g.duree)
        f = An.lit_anim(self.f)
        self.assertEqual((f["nom"], f["matieres"]), ("course", 0))
        # la boucle se referme : la dernière image est la première
        for _, m in f["os"].values():
            np.testing.assert_allclose(m[0], m[-1], atol=1e-6)

    def test_un_os_deplace_ou_tourne_sur_une_seule_image(self):
        self.refuse(self.autre(7, "patte_g", Mv.pose4(np.eye(3), (0.05, 0, 0))), r"un os s'écarte de 0\.0\d+ cm")
        self.refuse(self.autre(7, "corps", Mv.pose4(Mv.tour((0, 0, 1), 0.5), (0, 0, 0))), "un os tourne à côté")

    def test_images_cadence_et_hierarchie(self):
        self.refuse(replace(self.g, poses=self.g.poses[:-1]), "images au lieu de|durée écrite")
        self.refuse(replace(self.g, cadence=30), "mode de temps 3 pour 30 images par seconde")
        autre = goutte.Ossature("essai").ajoute("racine", None, (0, 0, 0)).ajoute("corps", "racine", (0, 0, 15)).ajoute("patte_g", "corps", (0, 6, 6)).ajoute("patte_d", "racine", (0, -6, 21))
        self.refuse(self.g, "parent de patte_d : corps au lieu de racine", autre)
        with self.assertRaisesRegex(ValueError, "24 images par seconde, le jeu n'en lit que 30 ou 60"):
            An.ecrit_anim(replace(self.g, cadence=24), self.sq, self.f.with_name("x.fbx"))

    def test_un_os_qui_fait_le_tour_ne_tournoie_pas(self):
        """Un tonneau complet : les angles écrits passent par 180 degrés sans jamais revenir en arrière d'un coup."""
        n = 41
        poses = [{**self.g.poses[0], "corps": Mv.pose4(Mv.assiette(360 * k / (n - 1), 0, 0), (0, 0, 15))} for k in range(n)]
        for p in poses:
            for o in ("patte_g", "patte_d"):
                p[o] = p["corps"] @ self.sq.locale(o)
        g = Mv.Geste("tonneau", poses, 60)
        r = An.controle_anim(An.ecrit_anim(g, self.sq, self.f.with_name("tonneau.fbx")), g, self.sq)
        self.assertLess(r["saut_deg"], 20)

    def test_quaternions_sans_saut_de_signe(self):
        r = np.stack([Mv.assiette(k * 9, k * 4, -k * 7) for k in range(120)])
        q = An.quaternions(r)
        self.assertGreater((q[1:] * q[:-1]).sum(1).min(), 0.9)
        w, x, y, z = q.T
        np.testing.assert_allclose(np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], 1), r[:, 0], atol=1e-12)


class Registre(unittest.TestCase):
    """Toutes les bêtes du registre, à tous leurs âges, sans rien sculpter."""

    def cas(self):
        return [(B.bete(i), a) for i in B.noms() for a in B.bete(i).ages]

    def test_chaque_piece_a_son_peintre(self):
        for b, age in self.cas():
            with self.subTest(f"{b.id} {age}"):
                U.verifie_recettes(b, age)

    def test_budgets_annonces(self):
        """Montage à blanc : chaque pièce est un dé, mais elle est posée autant de fois que la vraie."""
        def a_blanc(m, processus=4):
            m.sources = {n: De(n) for n in m.recettes}
            return m
        for b, age in self.cas():
            with self.subTest(f"{b.id} {age}"), mock.patch.object(montage.Montage, "realise", a_blanc), mock.patch.object(montage, "Miroir", Reflet):
                m = b.monte(age, 1)
                n = sum(m.recettes[(q.source if isinstance(q, Reflet) else q).nom].triangles * len(q.poses) for q in m.poses)
                self.assertLessEqual(n, b.ages[age].triangles)
                self.assertGreater(n, 0.6 * b.ages[age].triangles, "le budget de cette bête n'est pas employé")


class De:
    """Une pièce que personne n'a sculptée : juste ce que le montage en lit pour la poser et l'ombrer."""

    def __init__(self, nom):
        self.nom = nom
        self.haute = Maillage(np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1.0)]), np.array([(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]))


class Reflet:
    def __init__(self, nom, source, point, normale):
        self.nom, self.source = nom, source


class Trames(unittest.TestCase):
    """Les petites images répétées : aucune couture, et rien qui tire la peau d'un côté."""

    def test_aucune_couture(self):
        for nom, f in Tr.FABRIQUES.items():
            x = f(256)
            for g in {"N", "BC", "ORM"} & set(x):
                for axe in (0, 1):
                    saut = np.abs(np.diff(np.concatenate([x[g], np.take(x[g], [0], axe)], axe), axis=axe)).mean(1 - axe).max(-1)
                    self.assertLess(saut[-1], 1.6 * np.percentile(saut, 95) + 1e-3, f"{nom} {g}, axe {axe}")

    def test_relief_droit_et_valeurs_lisibles(self):
        for nom, f in Tr.FABRIQUES.items():
            x = f(256)
            np.testing.assert_allclose(x["N"].mean((0, 1))[:2], 0, atol=0.02, err_msg=nom)
            self.assertGreater(x["N"][..., 2].min(), 0.1, nom)
            if "BC" in x:
                self.assertTrue(0.4 < x["BC"][..., 3].mean() < 0.6, "le seuil d'une surcouche compte sur un relief centré")
                self.assertTrue((x["BC"] >= 0).all() and (x["BC"] <= 1).all() and (x["ORM"] >= 0).all() and (x["ORM"] <= 1).all(), nom)

    def test_une_bosse_est_eclairee_par_le_haut(self):
        """Convention DirectX : la pente qui descend vers le bas de l'image est verte."""
        y, x = np.mgrid[0:64, 0:64] - 32
        n = Tr.normale(3.0 * np.exp(-(x ** 2 + y ** 2) / 60.0), 64.0)
        self.assertGreater(n[40, 32, 1], 0.1)
        self.assertLess(n[24, 32, 1], -0.1)
        self.assertGreater(n[32, 40, 0], 0.1)

    def test_livraison(self):
        with tempfile.TemporaryDirectory() as d:
            r = Tr.ecrit(Path(d) / "a", 128)
            self.assertEqual(r["sha256"], Tr.ecrit(Path(d) / "b", 128)["sha256"], "deux fabrications donnent les mêmes images")
            self.assertEqual({n: empreinte(Path(d) / "a" / n) for n in r["sha256"]}, r["sha256"])
            self.assertEqual(set(r["sha256"]), {"T_Trame_Grain_N.png", *(f"T_Trame_{t}_{g}.png" for t in ("Nacre", "Mousse") for g in ("BC", "N", "ORM"))})

    def test_chaque_apparence_rare_a_sa_trame_et_sa_regle(self):
        for i in B.noms():
            b, c = B.bete(i), R.lit(i)
            for k, s in b.surcouches.items():
                self.assertIn(s.trame, Tr.FABRIQUES)
                self.assertIn(k, c.variantes, f"{i} : l'apparence {k} n'est pas dans les règles")


class Teintes(unittest.TestCase):
    BASE = goutte.LIVREE
    AUTRE = T.Livree("Garance", ((0.10, 0.01, 0.01), (0.55, 0.08, 0.05)), ((0.20, 0.18, 0.15), (0.80, 0.75, 0.62)), ((0.02, 0.02, 0.03), (0.20, 0.20, 0.25)))

    def peau(self, n=4000):
        a = np.random.default_rng(4)
        return a.uniform(0, 1, (n, 3)) ** 2, a.dirichlet((1, 1, 1, 1), n)[:, :3]

    def test_la_livree_de_base_rend_la_peinture(self):
        bc, m = self.peau()
        np.testing.assert_array_equal(T.teinte(bc, m, self.BASE, self.BASE), bc)

    def test_les_couleurs_de_base_deviennent_celles_de_la_livree(self):
        for i, z in enumerate(T.ZONES):
            m = np.eye(3)[[i, i]]
            np.testing.assert_allclose(T.teinte(np.array(getattr(self.BASE, z)), m, self.BASE, self.AUTRE), getattr(self.AUTRE, z), atol=1e-12)

    def test_hors_du_masque_rien_ne_change(self):
        bc, m = self.peau()
        np.testing.assert_array_equal(T.teinte(bc, m * 0, self.BASE, self.AUTRE), bc)

    def test_l_usure_reste_a_sa_place(self):
        """Deux pixels du flanc, l'un éraflé jusqu'au bois clair : il reste le plus clair dans toute livrée."""
        b0, b1 = map(np.array, self.BASE.flanc)
        r = T.teinte(np.array([b0 + 0.3 * (b1 - b0), b1 + 0.2]), np.array([[1.0, 0, 0]] * 2), self.BASE, self.AUTRE) @ T.CLARTE
        self.assertGreater(r[1], r[0] + 0.1)

    def test_le_texte_d_unreal_calcule_la_meme_chose(self):
        bc, m = self.peau()
        v = dict(C=bc, M=m, float3=lambda *x: np.array(x, float), dot=lambda a, b: (a * b).sum(-1, keepdims=True), saturate=lambda x: np.clip(x, 0, 1),
                 lerp=lambda a, b, t: a + (b - a) * t, max=np.maximum)
        for z in T.ZONES:
            for k, x in zip(("B0", "B1", "T0", "T1"), (*getattr(self.BASE, z), *getattr(self.AUTRE, z))):
                v[f"{z.capitalize()}_{k}"] = np.array(x)
        self.assertEqual(set(T.ENTREES), {k for k in v if "_" in k})
        for l in T.hlsl().splitlines():
            l = re.sub(r"\bM\.([rgb])\b", lambda x: f"M[:, {'rgb'.index(x[1])}, None]", re.sub(r"^(float3?) (?=\w+ =)", "", l.rstrip(";")))
            exec(re.sub(r"^return ", "sortie = ", l), {"__builtins__": {}}, v)
        np.testing.assert_allclose(v["sortie"], T.teinte(bc, m, self.BASE, self.AUTRE), atol=1e-12)

    def rejoue(self, texte, **v):
        """Exécute un texte de matière, avec des tableaux à la place des pixels."""
        v = dict(v, float3=lambda *x: np.stack(np.broadcast_arrays(*x), -1).astype(float).squeeze() if np.ndim(x[0]) else np.array(x, float), dot=lambda a, b: (a * b).sum(-1, keepdims=True),
                 saturate=lambda x: np.clip(x, 0, 1), cos=np.cos, normalize=lambda x: x / np.linalg.norm(x, axis=-1, keepdims=True))
        for l in texte.splitlines():
            l = re.sub(r"\bt\.z\b", "t[..., 2:]", re.sub(r"^(float3?) (?=\w+ =)", "", l.rstrip(";")))
            exec(re.sub(r"^return ", "sortie = ", l), {"__builtins__": {}}, v)
        return v["sortie"]

    def test_les_apparences_rares_aussi(self):
        a = np.random.default_rng(6)
        n = 3000
        c, h, e, p = a.random((n, 3)), a.random((n, 1)), a.random((n, 1)), a.random((n, 1))
        np.testing.assert_allclose(self.rejoue(T.HLSL_POIDS, A=p, H=h, S=0.45, W=T.FONDU, F=0.9), T.poids_surcouche(p, h, 0.45, 0.9), atol=1e-12)
        np.testing.assert_allclose(self.rejoue(T.HLSL_IRISE, C=c, H=h, E=e, I=0.35), T.irise(c, h[:, 0], e[:, 0], 0.35), atol=1e-9)
        dirs = lambda: (lambda x: x / np.linalg.norm(x, axis=1, keepdims=True))(np.column_stack([a.normal(0, 0.4, (n, 2)), np.ones(n)]))
        m, d = dirs(), dirs()
        np.testing.assert_allclose(self.rejoue(T.HLSL_NORMALE, N=m, D=d, F=0.6), T.ajoute_normale(m, d, 0.6), atol=1e-12)

    def test_une_surcouche_couvre_ce_que_le_masque_permet(self):
        self.assertEqual(float(T.poids_surcouche(0.0, 1.0, 0.45)), 0.0)
        self.assertEqual(float(T.poids_surcouche(1.0, 0.0, 0.45)), 1.0)
        np.testing.assert_allclose(T.irise([0.5, 0.4, 0.3], 0.2, 0.7, 0.0), [0.5, 0.4, 0.3])

    def test_ajouter_un_relief_plat_ne_change_rien(self):
        n = np.array([[0.3, -0.2, 0.93]])
        n /= np.linalg.norm(n)
        np.testing.assert_allclose(T.ajoute_normale(n, [[0, 0, 1.0]]), n, atol=1e-12)
        np.testing.assert_allclose(T.ajoute_normale([[0, 0, 1.0]], n), n, atol=1e-12)
        np.testing.assert_allclose(T.ajoute_normale(n, [[0.4, 0.1, 0.9]], 0.0), n, atol=1e-12)

    def test_livree_illisible(self):
        ok = dict(nom="x", flanc=self.BASE.flanc, dessous=self.BASE.dessous, corne=self.BASE.corne)
        for faux, motif in ((dict(flanc=self.BASE.flanc[::-1]), "flanc doit aller du sombre au clair"), (dict(corne=((0, 0, 0), (1.2, 1, 1))), "corne doit donner deux couleurs"),
                            (dict(dessous=((0, 0), (1, 1))), "dessous doit donner deux couleurs")):
            with self.assertRaisesRegex(ValueError, motif):
                T.Livree(**{**ok, **faux})


if __name__ == "__main__":
    unittest.main()
