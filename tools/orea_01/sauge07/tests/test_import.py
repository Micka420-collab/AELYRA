"""L'entrée dans Unreal, rejouée sur un moteur feint : chaque étape court jusqu'au bout, et rien ne se règle dans le vide. Sans Blender ni Unreal."""
import hashlib
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ICI), str(ICI / "tests")]
import moteur_feint as u
import unreal_maison as m
import unreal_matieres as mat

TABLE = json.loads((ICI / "matieres.json").read_text("utf-8"))
LIEUX = ("_Bati", "_Dehors", "_Pendu", "_Vent", "")
# Les entrées à trois ou deux nombres des nuances ; les autres n'en portent qu'un.
TROIS = set("G Logis Grain V T O N L P Teinte Use Sale Inverse M Nu U W Np Nt Patine Temps Maille C Passe D".split())
SEULES = {("Vent", "T"), ("Danse", "T"), ("Dérive", "T"), ("Flamme", "T"), ("Le feu vacille", "T"), ("Volutes", "T")}


def kit(dossier):
    """Un petit kit : chaque matière portée en chaque lieu, une porte, un ponton, une plante et sa vitre."""
    src = Path(dossier) / "kit"
    (src / "FBX").mkdir(parents=True), (src / "Textures").mkdir()

    def fichier(nom):
        (src / nom).write_bytes(nom.encode())
        return hashlib.sha256(nom.encode()).hexdigest()

    genres = {n: f["genre"] for n, f in TABLE["matieres"].items()}
    pleines = [n for n, g in genres.items() if g not in ("verre", "fumee")]
    lots = {"Porte": ["Porte", "Fer"], "Ponton": ["Ponton"], "Vitres_Verre": [n for n, g in genres.items() if g == "verre"], "Fumee_Verre": ["Fumee"], **{"Lot" + l: pleines for l in LIEUX}}
    modeles = {}
    for n, l in lots.items():
        f = f"FBX/SM_Sauge07_{n}.fbx"
        modeles[n] = {"fbx": f, "sha256": fichier(f), "triangles": 1200, "matieres": l, "collisions": 1, "nanite": not n.endswith("_Verre"), "lieu": n[3:] if n.startswith("Lot") else "", "bas_cm": [-10, -20, 0], "haut_cm": [30, 40, 50]}
    textures = [f"T_Sauge07_{j}_{c}.jpg" for j in (*TABLE["jeux"], *TABLE["peints"]) for c in ("Couleur", "Normale", "ORM", "Masque")]
    textures += [f"T_Sauge07_{n}_Menu.png" for n in TABLE["menus"]] + ["T_Sauge07_patine_Usure.png"]
    k = {"modeles": modeles, "textures": {n: fichier("Textures/" + n) for n in textures}, "ancres": {"Cheminee": {"fumee_0": [0, 0, 5, 0]}},
         "poses": [["Porte", 0, 0, 0, 0, "Bati"], ["Vitres", 0, 0, 0, 0, "Bati"]] + [["Lot" + l, i, 0, 0, 0, g] for i, (l, g) in enumerate(zip(LIEUX, ("Bati", "Vie", "Jardin", "Lierre", "Exemple")))],
         "lumieres": [{"nom": "Buches_0", "groupe": "Bati", "position_m": [0, 1, 1], "candelas": 30, "portee_cm": 620, "rayon_cm": 16, "ombre": True, "teinte": [1, .5, .2]},
                      {"nom": "Bougeoir_1", "groupe": "Exemple", "position_m": [1, 1, 1], "candelas": 1.7, "portee_cm": 240, "rayon_cm": 4, "ombre": False, "teinte": [1, .6, .3], "vers": [0, 1, 0]},
                      {"nom": "Jour_2", "groupe": "Bati", "position_m": [1, 0, 1], "candelas": 2.4, "portee_cm": 430, "rayon_cm": 42, "ombre": False, "teinte": [.5, .7, 1], "vers": [0, 1, 0]}]}
    (src / "kit.json").write_text(json.dumps(k), "utf-8")
    return src, k


class Entree(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.src, self.kit = kit(d.name)
        u.table_rase(self.kit, d.name)
        u.AVERTIS.clear()
        m.bilan.update(termine=False, etapes=[], erreurs=[], avertissements=[])

    def ecrit(self):
        (self.src / "kit.json").write_text(json.dumps(self.kit), "utf-8")
        u.KIT.update(self.kit)

    def test_tout_court_jusqu_au_bout(self):
        m.main(str(self.src))
        self.assertTrue(m.bilan["termine"], m.bilan)
        self.assertEqual(m.bilan["erreurs"] + u.AVERTIS, [])
        lampes = [c for a in m.ACTEURS for c in u.ACTIFS[f"{m.DOSSIER}/{a}"].composants if isinstance(c, u.LightComponent)]
        self.assertEqual(len(lampes), len(self.kit["lumieres"]))

    def test_aucun_reglage_dans_le_vide(self):
        """Unreal accepte sans un mot un réglage que la matière maîtresse ne lit pas : la faute ne se verrait qu'à l'image."""
        m.main(str(self.src), ("textures", "matieres"))
        habits = [o for o in u.ACTIFS.values() if isinstance(o, u.MaterialInstanceConstant)]
        self.assertGreater(len(habits), 60)
        for o in habits:
            lus = {n._p.get("parameter_name") for n in o.mere.noeuds}
            self.assertEqual(set(o.reglages) - lus, set(), f"{o} règle ce que {o.mere} ne lit pas")

    def test_seul_ce_qui_change_est_reimporte(self):
        m.main(str(self.src), ("textures", "matieres", "modeles"))
        u.IMPORTS.clear()
        m.main(str(self.src), ("modeles",))
        self.assertEqual(u.IMPORTS, [], "rien n'a changé")
        f = self.src / self.kit["modeles"]["Ponton"]["fbx"]
        f.write_bytes(b"refait")
        self.kit["modeles"]["Ponton"]["sha256"] = hashlib.sha256(b"refait").hexdigest()
        self.ecrit()
        m.main(str(self.src), ("modeles",))
        self.assertEqual(u.IMPORTS, ["SM_Sauge07_Ponton"])

    def test_un_modele_qui_change_de_matieres_repart_de_zero(self):
        m.main(str(self.src), ("textures", "matieres", "modeles"))
        self.kit["modeles"]["Porte"]["matieres"] = ["Fer", "Porte"]
        self.ecrit()
        m.main(str(self.src), ("modeles",))
        self.assertIn("SM_Sauge07_Porte", u.EFFACES)
        porte = u.ACTIFS[m.MODELES + "/SM_Sauge07_Porte"]
        self.assertEqual([str(x.material_interface) for x in porte.static_materials], ["MI_Sauge07_Fer", "MI_Sauge07_Porte"])

    def test_la_maison_suit_une_piece_refaite(self):
        """Une pièce effacée puis refaite laisse un trou dans les blueprints déjà bâtis : l'étape « modeles » seule doit les rebâtir."""
        m.main(str(self.src))
        l = self.kit["modeles"]["Lot_Bati"]["matieres"]
        l[0], l[1] = l[1], l[0]
        self.ecrit()
        m.main(str(self.src), ("modeles",))
        vivants = {id(o) for o in u.ACTIFS.values()}
        mailles = [c._p["static_mesh"] for a in m.ACTEURS for c in u.ACTIFS[f"{m.DOSSIER}/{a}"].composants if "static_mesh" in c._p]
        self.assertGreater(len(mailles), 5)
        self.assertEqual([str(x) for x in mailles if id(x) not in vivants], [])
        self.assertTrue(m.bilan["termine"], m.bilan)

    def test_un_reglage_change_refait_tous_les_modeles(self):
        m.main(str(self.src), ("textures", "matieres", "modeles"))
        u.IMPORTS.clear()
        with mock.patch.object(m, "facon", lambda vraie=m.facon: vraie().replace("recompute_tangents", "autre_reglage")):
            m.main(str(self.src), ("modeles",))
        self.assertEqual(len(u.IMPORTS), len(self.kit["modeles"]))
        self.assertIn("one_convex_hull_per_ucx", m.facon())

    def test_un_fichier_abime_est_refuse(self):
        (self.src / self.kit["modeles"]["Porte"]["fbx"]).write_bytes(b"tronqu")
        with self.assertRaisesRegex(ValueError, "incomplet"):
            m.main(str(self.src))
        self.assertEqual(u.IMPORTS, [])

    def test_une_autre_copie_de_travail_est_refusee(self):
        u.KIT["racine"] += "/ailleurs"
        vrai = u.Paths.project_dir
        self.addCleanup(setattr, u.Paths, "project_dir", staticmethod(vrai))
        u.Paths.project_dir = staticmethod(lambda: u.KIT["racine"] + "/AelyraOrea")
        with self.assertRaisesRegex(RuntimeError, "Mauvaise copie"):
            m.main(str(self.src))

    def test_une_vue_attend_nanite(self):
        """Chaque vue gardée suit une image jetée, prise du même endroit."""
        prises = [p for p in m.vues(("cible", "dos")) if p[0] != "attendre" and len(p) == 3]
        self.assertEqual([p[2] for p in prises], ["jetee.png", "editeur-cible.png", "jetee.png", "editeur-dos.png"])
        self.assertEqual([p[1] for p in prises], ["cible", "cible", "dos", "dos"])


class Flammes(unittest.TestCase):
    def test_une_flamme_eclaire_sans_bruler(self):
        for cd, portee, ombre, x in ((30, 620, True, .25), (4.2, 330, False, .18), (1.7, 240, False, .18)):
            e = m.eclat({"nom": "Feu", "candelas": cd, "portee_cm": portee, "ombre": ombre})
            R = portee / 100
            recu = lambda d: e["intensity"] * (1 - (d / R) ** 2) ** e["light_falloff_exponent"]
            for d in (x * R, 2 * x * R):                                     # les deux points d'accord avec le carré inverse
                self.assertAlmostEqual(recu(d), cd / d ** 2, delta=1e-6 * cd / d ** 2)
            self.assertLess(recu(.08), cd / .08 ** 2 / 8)
            self.assertGreater(recu(.3), recu(.9))

    def test_le_reflet_des_lanternes_n_eclaire_rien(self):
        """Il ne fait que briller sur le bois mouillé : sinon le ponton recevrait deux fois la même lanterne."""
        e = m.eclat({"nom": "Reflet_4", "candelas": 5, "portee_cm": 1800, "ombre": False})
        self.assertEqual((e["diffuse_scale"], e["specular_scale"]), (0., 1.))

    def test_le_jour_garde_ses_candelas(self):
        self.assertEqual(m.eclat({"nom": "Jour_3", "candelas": 2.4, "portee_cm": 430, "ombre": False})["intensity"], 2.4)


@unittest.skipUnless(shutil.which("glslangValidator"), "glslangValidator absent")
class Nuances(unittest.TestCase):
    def test_chaque_nuance_se_compile(self):
        vieux, vues, refus = mat.Graphe.code, [], []

        def code(g, texte, titre, *sortie, **e):
            def sorte(k):
                if titre == "Volutes" and k == "V":
                    return "float3"
                return "float2" if k in ("UV", "Fil") else "float3" if k in TROIS and (titre, k) not in SEULES else "float"
            source = f"float{sortie[0][-1] if sortie else 3} f(" + ", ".join(f"{sorte(k)} {k}" for k in e) + ") {\n" + texte + "\n}\nfloat4 main(float4 p : SV_Position) : SV_Target { return 0; }\n"
            f = Path(d) / "n.frag.hlsl"
            f.write_text(source, "utf-8")
            r = subprocess.run(["glslangValidator", "-D", "-V", "-S", "frag", "-e", "main", "-o", str(Path(d) / "n.spv"), str(f)], capture_output=True, text=True)
            vues.append(titre)
            if r.returncode:
                refus.append(f"{g.nom}, {titre} : {r.stdout[:600]}")
            return vieux(g, texte, titre, *sortie, **e)

        with tempfile.TemporaryDirectory() as d:
            src, k = kit(d)
            u.table_rase(k, d)
            # `main` relit le module des matières : sans ce frein, il reviendrait au vrai `code` et rien ne serait compilé.
            with mock.patch.object(mat.Graphe, "code", code), mock.patch.object(importlib, "reload", lambda module: module):
                m.main(str(src), ("textures", "matieres"))
        self.assertEqual(refus, [])
        self.assertGreater(len(vues), 25)


class Heros(u.Objet):
    """Un héros feint : il avance de 20 cm par image dans le sens qu'on lui donne, sauf si un mur l'arrête."""

    def __init__(self, mur=None):
        super().__init__()
        self.__dict__.update(x=0., y=-220., mur=mur)

    def get_actor_location(self):
        return u.Vector(self.x, self.y, 90.)

    def add_movement_input(self, sens, force, tout_de_suite):
        y = self.y + 20 * sens.y
        if self.mur is None or y < self.mur:
            self.__dict__.update(x=self.x + 20 * sens.x, y=y)


class Marche(unittest.TestCase):
    """Les pas du héros dans la maison : ce que le bilan en dit doit être vrai, dans les deux sens."""

    def joue(self, mur, passe, points=((0, -2.2), (0, 1.3))):
        m.bilan.update(erreurs=[], marche={})
        heures = iter(range(10 ** 6))                                       # une image par dixième de seconde
        with mock.patch.object(u.GameplayStatics, "get_player_pawn", lambda m, i, h=Heros(mur): h, create=True), \
             mock.patch.object(m.time, "monotonic", lambda: next(heures) / 10):
            route = m.Route("essai", list(points), 8., (1, 1), passe)
            images = 0
            while not route.avance():
                images += 1
                self.assertLess(images, 200, "la marche ne finit jamais")
        return m.bilan["marche"]["essai"]

    def test_il_arrive_quand_rien_ne_l_arrete(self):
        r = self.joue(None, True)
        self.assertTrue(r["arrive"])
        self.assertAlmostEqual(r["pieds_m"][1], 1.3, delta=.2)
        self.assertEqual(m.bilan["erreurs"], [])

    def test_un_mur_sur_son_chemin_est_une_erreur(self):
        r = self.joue(0., True)
        self.assertFalse(r["arrive"])
        self.assertEqual(r["point"], 1)
        self.assertRegex(m.bilan["erreurs"][0], "essai : le héros reste bloqué")

    def test_la_porte_close_doit_l_arreter(self):
        self.assertFalse(self.joue(0., False)["arrive"])
        self.assertEqual(m.bilan["erreurs"], [])

    def test_une_porte_close_qui_le_laisse_passer_est_une_erreur(self):
        self.joue(None, False)
        self.assertRegex(m.bilan["erreurs"][0], "essai : le héros passe")


if __name__ == "__main__":
    unittest.main()
