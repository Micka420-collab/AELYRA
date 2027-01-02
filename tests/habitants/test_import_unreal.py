"""L'import des habitants et le relevé du quai, joués sur un faux éditeur Unreal 5.9."""
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import faux_unreal  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SCRIPTS = RACINE / "tools/habitants/unreal"
OS = ["pelvis", "spine_03", "neck_01", "head", "hand_l", "hand_r", "prise_r", "etoffe_0_0"]
EXPRESSIONS = ["clignement", "joie"]


def png(chemin, n=8):
    bloc = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(chemin.name.encode() * 9)) + bloc(b"IEND", b""))


def charge_script(nom, u):
    sys.modules["unreal"] = u
    s = importlib.util.spec_from_file_location(nom, SCRIPTS / f"{nom}.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def livraison(d, gens=(("seuillan", "homme"), ("perluise", "femme"), ("toumandre", "homme")), gestes=("attend", "marche", "absorbe")):
    """Une petite livraison complète, de la même forme que celle d'`habitants.export`, avec des FBX décrits en texte."""
    ecrit = lambda f, x: (f.parent.mkdir(parents=True, exist_ok=True), f.write_text(json.dumps(x), encoding="utf-8"))
    for i, c in gens:
        for k, n in enumerate((27000, 9000, 3000, 800)):
            ecrit(d / f"personnes/{i}/SK_Hab_{i}_LOD{k}.fbx", {"os": OS, "formes": EXPRESSIONS if k < 2 else [], "sommets": n, "jeux_uv": 2, "couleurs": True, "normales": True,
                                                              "bornes": [0.0, 178.0], "matieres": ["M_Habitant_Etoffe", "M_Habitant_Peau", "M_Habitant_Poils", "M_Habitant_Yeux", "M_Habitant_Garnitures"][:5 if k < 3 else 2]})
        for p in ("Etoffe", "Peau"):
            for g in ("BC", "N", "ORM"):
                png(d / f"personnes/{i}/T_Hab_{i}_{p}_{g}.png")
        ecrit(d / f"personnes/{i}/fiche.json", {"id": i, "carrure": c, "taille": 1.02, "poils": [0.1, 0.05, 0.02], "hauteur_cm": 178.0, "bas_cm": 0.0, "oeil_cm": 166.0, "expressions": EXPRESSIONS})
    for c in sorted({c for _, c in gens}):
        r = {}
        for n in gestes:
            r[n] = {"duree": 2.0, "boucle": n != "absorbe", "vitesse": 130.0 if n == "marche" else 0.0, "marques": {}, **({"additif": True} if n == "absorbe" else {})}
            ecrit(d / f"gestes/{c}/A_Hab_{c}_{n}.fbx", {"os": OS, "duree": 2.0})
        ecrit(d / f"gestes/{c}/gestes.json", r)
    for n in ("T_Hab_Poils", "T_Hab_Yeux", "T_Hab_Mercerie_BC", "T_Hab_Mercerie_N", "T_Hab_Mercerie_ORM"):
        png(d / f"communs/{n}.png")
    for k in range(9):
        for lettre in "ND":
            png(d / f"communs/T_Hab_Carreau{k}_{lettre}.png")
    ecrit(d / "communs/carreaux.json", {n: {"rang": k} for k, n in enumerate("lin toile laine sergé tricot cuir corde paille peau".split())})
    signe(d)


def signe(d):
    """Le rapport tel que l'écrit l'atelier, sans ses dépendances de calcul."""
    h = charge_script("importe_habitants", faux_unreal.module(d, d)).empreinte
    lis = lambda f: json.loads(f.read_text(encoding="utf-8"))
    (d / "rapport.json").write_text(json.dumps({
        "ecrans": [1.0, 0.45, 0.2, 0.085], "personnes": [lis(f) for f in sorted(d.glob("personnes/*/fiche.json"))], "gestes": {f.parent.name: lis(f) for f in d.glob("gestes/*/gestes.json")},
        "carreaux": lis(d / "communs/carreaux.json"), "sha256": {f.relative_to(d).as_posix(): h(f) for f in sorted(d.rglob("*")) if f.suffix in (".fbx", ".png")}}), encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.livre, self.saved, self.content = (self.d / n for n in ("quai", "Saved", "Content"))
        (self.content / "Orea/Habitants").mkdir(parents=True)
        self.saved.mkdir()
        livraison(self.livre)
        self.u = faux_unreal.module(self.saved, self.content)
        self.addCleanup(sys.modules.pop, "unreal", None)

    def importe(self, *options):
        s = charge_script("importe_habitants", self.u)
        s.lance([str(self.livre), "mode=suite", *options])
        return s, json.loads((self.saved / "Habitants/import.json").read_text(encoding="utf-8"))

    def asset(self, nom):
        return self.u.assets[f"/Game/Orea/Habitants/{nom}"]


class Import(Base):
    def test_tout_arrive_regle_et_enregistre(self):
        s, b = self.importe()
        self.assertEqual((b["erreurs"], b["avertissements"], b["termine"]), ([], [], True))
        self.assertEqual(self.u.a_enregistrer(), [])                 # rien d'oublié sur le disque
        self.assertTrue(all(c.startswith("/Game/Orea/Habitants/") for c in self.u.assets))
        self.assertEqual(self.u.cvars[self.u.INTERCHANGE], 1)        # le réglage de l'éditeur est rendu
        hommes = [self.asset(f"Personnes/{i}/SK_Hab_{i}") for i in ("seuillan", "toumandre")]
        self.assertIs(hommes[0]._p["skeleton"], hommes[1]._p["skeleton"])      # un seul squelette par carrure : les gestes se partagent
        self.assertIsNot(hommes[0]._p["skeleton"], self.asset("Personnes/perluise/SK_Hab_perluise")._p["skeleton"])
        for m in hommes:
            self.assertEqual([b.get_editor_property(k) for b in m._constructions for k in ("recompute_normals", "compute_weighted_normals", "use_mikk_t_space")], [False, False, True] * 4)
            self.assertEqual(m._ecrans, [1.0, 0.45, 0.2, 0.085])
            self.assertEqual([x.get_editor_property("material_interface").get_name() for x in m.get_editor_property("materials")][1:3], [f"MI_{m.get_name()[7:]}_Peau", f"MI_{m.get_name()[7:]}_Poils"])

    def test_textures(self):
        self.importe()
        v = lambda nom: (self.asset(nom).get_editor_property("compression_settings").name, self.asset(nom).get_editor_property("srgb"))
        self.assertEqual(v("Personnes/perluise/T_Hab_perluise_Peau_BC"), ("TC_BC7", True))
        self.assertEqual(v("Personnes/perluise/T_Hab_perluise_Etoffe_N"), ("TC_NORMALMAP", False))
        self.assertEqual(v("Personnes/perluise/T_Hab_perluise_Etoffe_ORM"), ("TC_MASKS", False))
        self.assertFalse(self.asset("Personnes/perluise/T_Hab_perluise_Etoffe_N").get_editor_property("flip_green_channel"))
        self.assertEqual([t.get_name() for t in self.asset("Communs/TA_Hab_Tissu_N").get_editor_property("source_textures")], [f"T_Hab_Carreau{k}_N" for k in range(8)])

    def test_matiere_des_cheveux(self):
        """Avec l'ombrage Hair, « Normal » reçoit le sens du cheveu et « Metallic » la diffusion : sans elles, le vrai Unreal les montrait noirs."""
        self.importe()
        m = self.asset("Matieres/M_Habitant_Poils")
        self.assertEqual(m.get_editor_property("shading_model").name, "MSM_HAIR")
        self.assertEqual({"MP_NORMAL", "MP_METALLIC", "MP_CUSTOM_DATA0", "MP_OPACITY_MASK"} - set(m._sorties), set())
        self.assertIn("-S", m._sorties["MP_NORMAL"][0].get_editor_property("code"))
        self.assertEqual(m._sorties["MP_METALLIC"][0].get_editor_property("default_value"), 0.75)
        self.assertEqual({"Teinte", "Mouille", "Sens", "Diffusion", "ContreJour", "Trame"} - set(m._reglages), set())

    def test_garnitures(self):
        self.importe()
        m = self.asset("Matieres/M_Habitant_Garnitures")
        self.assertEqual((m.get_editor_property("two_sided"), m.get_editor_property("blend_mode").name), (True, "BLEND_MASKED"))
        t = self.asset("Communs/T_Hab_Mercerie_BC")
        self.assertEqual((t.get_editor_property("srgb"), t.get_editor_property("do_scale_mips_for_alpha_coverage")), (True, True))
        self.assertFalse(self.asset("Communs/T_Hab_Mercerie_N").get_editor_property("flip_green_channel"))

    def test_gestes_et_blueprint(self):
        s, b = self.importe()
        a = self.asset("Gestes/homme/A_Hab_homme_absorbe")
        self.assertEqual((a.get_editor_property("additive_anim_type").name, a.get_editor_property("ref_pose_type").name), ("AAT_LOCAL_SPACE_BASE", "ABPT_LOCAL_ANIM_FRAME"))
        bp = self.asset("Gestes/ABP_Hab_homme")
        self.assertTrue(all(v["ouverte"] and v["compilee"] for v in bp._variables.values()))
        self.assertEqual(set(bp._lus), set(s.VARIABLES))             # chaque réglage du jeu agit vraiment
        self.assertEqual(sum(g == "SequencePlayer" for g in bp._lies.values()), 2)     # « absorbe » s'ajoute, il ne se choisit pas
        fiche = json.loads((self.content / "Orea/Habitants/Habitants.json").read_text(encoding="utf-8"))
        self.assertEqual({n: x["rang"] for n, x in fiche["carrures"]["homme"]["gestes"].items()}, {"attend": 0, "marche": 1})
        self.assertEqual(list(fiche["carrures"]["femme"]["ajouts"]), ["absorbe"])
        self.assertEqual(fiche["personnes"]["toumandre"]["maillage"], "/Game/Orea/Habitants/Personnes/toumandre/SK_Hab_toumandre")

    def test_relancer_ne_refait_rien(self):
        self.importe()
        n = len([x for x in self.u.journal if x[0] == "importe"])
        _, b = self.importe()
        self.assertTrue(b["termine"])
        self.assertEqual(len([x for x in self.u.journal if x[0] == "importe"]), n)
        self.assertEqual(self.u.a_enregistrer(), [])

    def test_reprise_apres_une_panne(self):
        self.u.pannes["import"] = "A_Hab_femme_marche"
        _, b = self.importe()
        self.assertFalse(b["termine"])
        self.assertIn("A_Hab_femme_marche", b["erreurs"][0])
        self.assertEqual(self.u.cvars[self.u.INTERCHANGE], 1)
        self.u.pannes.clear()
        avant = len(self.u.journal)
        _, b = self.importe()
        self.assertTrue(b["termine"])
        refaits = [x[1] for x in self.u.journal[avant:] if x[0] == "importe"]
        self.assertEqual(refaits[0], "A_Hab_femme_marche.fbx")       # les personnes déjà là ne sont pas réimportées
        self.assertFalse([f for f in refaits if f.startswith("SK_")])

    def test_une_seule_personne_refaite_si_elle_change(self):
        self.importe()
        f = self.livre / "personnes/perluise/SK_Hab_perluise_LOD0.fbx"
        f.write_text(f.read_text().replace("27000", "27010"))
        signe(self.livre)
        avant = len(self.u.journal)
        _, b = self.importe()
        self.assertTrue(b["termine"])
        self.assertEqual([x[1] for x in self.u.journal[avant:] if x[0] == "importe"], ["SK_Hab_perluise_LOD0.fbx"])

    def test_refus(self):
        """Chaque défaut arrête l'import avec une phrase claire, et rien n'est annoncé comme terminé."""
        def hauteur(d): self.u.pannes["bornes"] = (0.0, 1.78)        # importé en mètres au lieu de centimètres
        def coupe(d): (d / "personnes/seuillan/SK_Hab_seuillan_LOD2.fbx").write_text("{}")
        def lod(d): self.u.pannes["lod"] = 2
        def matiere(d): self.u.pannes["compilation"] = ["erreur de matière"]
        def graphe(d): self.u.pannes["graphe"] = ["broche inconnue"]
        def enregistrement(d): self.u.pannes["enregistrement"] = "SK_Hab_seuillan"
        for faute, mot in ((hauteur, "au lieu de"), (coupe, "incomplet ou modifié"), (lod, "niveau de détail 2"), (matiere, "ne compile pas"), (graphe, "graphe refusé"), (enregistrement, "enregistré")):
            with self.subTest(faute.__name__):
                self.setUp()
                faute(self.livre)
                _, b = self.importe()
                self.assertFalse(b["termine"])
                self.assertIn(mot, b["erreurs"][0])

    def test_pas_pendant_une_partie(self):
        self.u.pannes["partie"] = True
        with self.assertRaisesRegex(RuntimeError, "partie"):
            self.importe()
        self.assertEqual(self.u.assets, {})

    def test_chemin_qui_sort_du_dossier(self):
        r = json.loads((self.livre / "rapport.json").read_text())
        s = charge_script("importe_habitants", self.u)
        with self.assertRaises(ValueError):
            s.source(str(self.livre), {**r, "sha256": {"../x.fbx": ""}}, "../x.fbx")

    def test_quelques_personnes(self):
        _, b = self.importe("ids=perluise")
        self.assertTrue(b["termine"])
        fiche = json.loads((self.content / "Orea/Habitants/Habitants.json").read_text(encoding="utf-8"))
        self.assertEqual((list(fiche["personnes"]), list(fiche["carrures"])), (["perluise"], ["femme"]))

    def test_une_etape_par_image(self):
        s = charge_script("importe_habitants", self.u)
        s.lance([str(self.livre)])
        self.assertEqual(self.u.tourne(2), 1)                        # encore au travail : l'éditeur reste utilisable
        self.assertEqual(self.u.tourne(40), 0)                       # fini : plus aucun rappel posé
        self.assertTrue(json.loads((self.saved / "Habitants/import.json").read_text())["termine"])


class Releve(Base):
    def test_sol_et_obstacles(self):
        self.u.acteur("MaisonBrume", (-16560.0, -900.0, 7800.0 + 300), (400.0, 300.0, 300.0))
        self.u.acteur("Hab_Seuillan", (-15000.0, 0.0, 7890.0), (30.0, 30.0, 90.0))
        r = charge_script("releve_quai", self.u)
        r.ZONE, r.PAS = (-172.0, 0.0, -158.0, 13.0), 0.5
        d = json.loads(Path(r.releve()).read_text(encoding="utf-8"))
        self.assertEqual(d["taille"], [29, 27])
        self.assertEqual((len(d["sol"]), len(d["sol"][0]), len(d["libre"][0])), (27, 29, 29))
        ici = lambda x, y: d["libre"][round((y - d["zone"][1]) / d["pas"])][round((x - d["zone"][0]) / d["pas"])]
        self.assertEqual((ici(-165.5, 9.0), ici(-160.0, 2.0)), ("0", "1"))      # dans la maison, puis dans la rue ; y est bien remis à l'endroit
        self.assertEqual([o["nom"] for o in d["objets"]], ["MaisonBrume"])      # nos habitants ne sont pas des obstacles fixes
        self.assertEqual(d["objets"][0]["centre"][:2], [-165.6, 9.0])
        self.assertEqual(self.u.assets, {})                          # il regarde, il ne touche à rien


class NomsPublies(unittest.TestCase):
    def test_tout_nom_employe_existe(self):
        """Chaque `u.Nom` des scripts Unreal des habitants figure dans la documentation d'Epic."""
        import re
        for f in sorted(SCRIPTS.glob("*.py")):
            for n in sorted(set(re.findall(r"\bu\.(\w+)", f.read_text(encoding="utf-8")))):
                with self.subTest(script=f.name, nom=n):
                    self.assertTrue(n in faux_unreal.API or n in faux_unreal.API["unreal"]["m"])


if __name__ == "__main__":
    unittest.main()
