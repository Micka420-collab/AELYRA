"""Le script d'import, essayé sur un faux éditeur. Il reste à lancer dans Unreal : ces essais n'y remplacent rien."""
import contextlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

import faux_editeur  # noqa: E402

SCRIPT = ICI.parent / "unreal" / "importe_decors.py"
DESCRIPTION = json.loads((ICI / "matiere.json").read_text(encoding="utf-8"))       # écrite par test_atelier.py, comparée à matiere.py
RACINE = "/Game/Orea/Decors"
MARCHES = [[1.5 * i + 0.25, 0.1 * i] for i in range(9)]
LOT = {
    "SM_Decor_Treuil": dict(matieres=["Bois", "Metal", "Cordage"], au_vent=["Cordage"], triangles=(40000, 12000, 3000), ucx=3, prises=[{"nom": "Bout", "cm": [1, 2, 3]}]),
    "SM_Decor_Filet": dict(matieres=["Filet"], au_vent=["Filet"], triangles=(2000, 900, 200), ucx=0, prises=[]),
}


def png(valeur, origine=False):
    bloc = lambda nom, corps: struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + (bloc(b"caBX", b"origine") if origine else b"") + bloc(b"IDAT", zlib.compress(bytes([0, valeur, valeur, valeur]))) + bloc(b"IEND", b"")


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.envoi, self.saved = Path(d.name) / "envoi", Path(d.name) / "Saved"
        self.saved.mkdir()
        spec = importlib.util.spec_from_file_location("importe_decors", SCRIPT)
        self.u = faux_editeur.module(self.saved)
        avant, sys.modules["unreal"] = sys.modules.get("unreal"), self.u
        self.addCleanup(lambda: sys.modules.pop("unreal") if avant is None else sys.modules.update(unreal=avant))
        self.s = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.s)
        self.ecrit()

    def fichier(self, nom, octets):
        p = self.envoi / nom
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(octets)
        self.sha[nom] = self.s.empreinte(str(p))

    def ecrit(self):
        self.sha, tx = {}, {}
        for i, (sorte, compression, groupe) in enumerate((("Couleur", "TC_BC7", "TEXTUREGROUP_WORLD"), ("Normale", "TC_NORMALMAP", "TEXTUREGROUP_WORLD_NORMAL_MAP"), ("ORM", "TC_MASKS", "TEXTUREGROUP_WORLD_SPECULAR"))):
            for p in ("Bois", "Metal", "Etoffe", "Terre", "Vivant", "Jardin"):
                tx[f"T_Decor_{p}_{sorte}"] = dict(srgb=i == 0, compression=compression, groupe=groupe)
        tx |= {f"T_Decor_Grain_{n}": dict(srgb=False, compression="TC_BC7", groupe="TEXTUREGROUP_WORLD") for n in ("Fibre", "Fer", "Trame", "Chanvre", "Pierre")}
        tx["T_Decor_Bruit"] = dict(srgb=False, compression="TC_VECTOR_DISPLACEMENTMAP", groupe="TEXTUREGROUP_WORLD")
        for i, (n, q) in enumerate(tx.items()):
            q["fichier"] = f"textures/{n}.png"
            self.fichier(q["fichier"], png(i))
        fbx = lambda **q: json.dumps(q).encode()
        bornes = [[-50, -40, 0], [50, 40, 120]]
        self.fichier("fbx/SM_Decor_Mire.fbx", fbx(triangles=108, ucx=1, matieres=["M_Decor_Bois"], bornes=[[0, 0, 0], [89, 24, 9]], uv1=[[10 * i + x, *t] for i, t in enumerate(MARCHES) for x in (0, 9)]))
        modeles = []
        for nom, q in LOT.items():
            niveaux = []
            for i, t in enumerate(q["triangles"]):
                f = f"fbx/{nom}{f'_LOD{i}' if i else ''}.fbx"
                self.fichier(f, fbx(triangles=t, ucx=q["ucx"] if i == 0 else 0, matieres=[f"M_Decor_{x}" for x in q["matieres"]], bornes=bornes))
                niveaux.append(dict(fbx=f, ecran=(1.0, 0.3, 0.1)[i], triangles=t))
            modeles.append(dict(id=nom, objet=nom[9:].lower(), matieres=q["matieres"], au_vent=q["au_vent"], niveaux=niveaux, bornes_cm=bornes, collisions=q["ucx"],
                                boites_cm=[[[0, 0, 60], 12.0, [100, 80, 120]]] * q["ucx"], nanite=True, ajoure=nom == "SM_Decor_Filet", secours=0.375, prises=q["prises"]))
        r = dict(schema=2, lot="essai", sha256=self.sha, textures=tx, matiere=DESCRIPTION, mire=dict(fbx="fbx/SM_Decor_Mire.fbx", bornes_cm=[[0, 0, 0], [89, 24, 9]], collisions=1, uv1=MARCHES), modeles=modeles)
        (self.envoi / "manifeste.json").write_text(json.dumps(r), encoding="utf-8")
        plan = dict(carte="/Game/Orea/L_Quai.L_Quai", remplace=[dict(acteur="Caisse_1", modele="SM_Decor_Treuil", ancien="/Game/Orea/Decor/Caisse", cap=180.0, echelle=1.0, decale_cm=[0, 0, 5])],
                    ajoute=[dict(nom="Treuil", modele="SM_Decor_Treuil", cm=[-12750, 1060, 7800], cap=90.0, echelle=1.0, collision=False,
                                 garnit={"SM_Decor_Filet": [[10, 20, 0, 45.0, 1.1], [-10, 5, 0, 0.0, 0.9, 1.5]], "SM_Decor_Treuil": [[0, 300, 0, 180.0, 1.0]]}),
                            dict(nom="Ancien", modele="SM_Decor_Filet", cm=[0, 0, 7800], cap=0.0, echelle=1.0, apres="treuils")])
        (self.envoi / "plan.json").write_text(json.dumps(plan), encoding="utf-8")

    def lance(self, *arguments):
        self.s.bilan.update(termine=False, erreurs=[], avertissements=[], etapes=[], modeles={})
        self.s.lance([str(self.envoi), *arguments])
        return json.loads((self.saved / "Decors" / "import.json").read_text(encoding="utf-8"))

    def enregistre(self):
        return [q[1] for q in self.u.journal if q[0] == "enregistre"]


class Import(Base):
    def test_tout_passe(self):
        b = self.lance()
        self.assertTrue(b["termine"], b)
        self.assertEqual((b["erreurs"], b["avertissements"], self.enregistre()), ([], [], [RACINE]))
        self.assertEqual(self.u.cvars["Interchange.FeatureFlags.Import.FBX"], 1, "le réglage de l'éditeur doit revenir")
        m = self.u.assets[f"{RACINE}/Modeles/SM_Decor_Treuil"]
        self.assertEqual((m.niveaux, m.ecrans), ([40000, 12000, 3000], [1.0, 0.3, 0.1]))
        self.assertEqual([x._p["material_interface"].get_name() for x in m._p["static_materials"]], ["MI_Decor_Bois", "MI_Decor_Metal", "MI_Decor_Cordage_Vent"])
        for c in m.constructions:
            self.assertFalse(c._p["recompute_normals"] or c._p["remove_degenerates"] or c._p["generate_lightmap_u_vs"])
            self.assertTrue(c._p["use_full_precision_u_vs"] and c._p["use_mikk_t_space"])
        n = m._p["nanite_settings"]._p
        self.assertEqual((n["enabled"], n["fallback_target"], n["fallback_percent_triangles"]), (True, "NaniteFallbackTarget.PERCENT_TRIANGLES", 0.375))
        gardes = {nom: self.u.assets[f"{RACINE}/Modeles/{nom}"]._p["nanite_settings"]._p["shape_preservation"] for nom in ("SM_Decor_Treuil", "SM_Decor_Filet")}
        self.assertEqual(gardes, {"SM_Decor_Treuil": "NaniteShapePreservation.NONE", "SM_Decor_Filet": "NaniteShapePreservation.PRESERVE_AREA"})
        p = m.find_socket("Bout")._p["relative_location"]
        self.assertEqual((p.x, p.y, p.z), (1, 2, 3))

    def test_textures(self):
        self.lance()
        for nom, srgb, compression in (("T_Decor_Bois_Couleur", True, "TC_BC7"), ("T_Decor_Etoffe_Normale", False, "TC_NORMALMAP"), ("T_Decor_Metal_ORM", False, "TC_MASKS"), ("T_Decor_Bruit", False, "TC_VECTOR_DISPLACEMENTMAP")):
            t = self.u.assets[f"{RACINE}/Textures/{nom}"]._p
            self.assertEqual((t["srgb"], t["compression_settings"]), (srgb, f"TextureCompressionSettings.{compression}"), nom)
        self.assertFalse(self.u.assets[f"{RACINE}/Textures/T_Decor_Etoffe_Normale"]._p["flip_green_channel"])
        self.assertNotIn(f"{RACINE}/Textures/T_Decor_Terre_Couleur", self.u.assets, "une planche inutile ne doit pas remplir la mémoire")

    def test_matieres(self):
        self.lance()
        for nom, sorties in (("M_Decor_Plein", 7), ("M_Decor_Cordage_Vent", 5), ("M_Decor_Ajoure", 7)):
            m = self.u.assets[f"{RACINE}/Matieres/{nom}"]
            self.assertEqual(len(m.sorties), sorties, nom)
            self.assertEqual(len(m.noeuds), len(DESCRIPTION["maitres"][nom]["noeuds"]))
        mi = self.u.assets[f"{RACINE}/Matieres/MI_Decor_Bois"]
        self.assertEqual((mi.parent.get_name(), mi.parametres["Couleur"].get_name(), mi.parametres["Bois"]), ("M_Decor_Plein", "T_Decor_Bois_Couleur", 1.0))

    def test_chaque_matiere_se_construit(self):
        for q in DESCRIPTION["instances"].values():
            self.assertIn(q["parent"], DESCRIPTION["maitres"])
        tx = {f"T_Decor_{p}_{k}": None for p in ("Bois", "Metal", "Etoffe", "Terre", "Vivant", "Jardin") for k in ("Couleur", "Normale", "ORM")} | {"T_Decor_Bruit": None, "T_Decor_Grain_Fibre": None}
        for nom, d in DESCRIPTION["maitres"].items():
            m = self.s.maitre(nom, d, tx, self.s.collection(DESCRIPTION["collection"]))
            self.assertEqual(len(m.noeuds), len(d["noeuds"]))

    def test_reglages_gardes(self):
        self.lance()
        c = self.u.assets[f"{RACINE}/Matieres/MPC_Decor"]
        v = {p._p["parameter_name"]: p for p in c._p["scalar_parameters"]}
        v["Averse"]._p["default_value"] = 0.7
        self.lance()
        self.assertEqual(v["Averse"]._p["default_value"], 0.7, "une valeur réglée dans l'éditeur ne doit pas être écrasée")
        self.assertEqual(len(c._p["scalar_parameters"]), 4)

    def test_relance(self):
        self.lance()
        avant = dict(self.u.assets)
        b = self.lance()
        self.assertTrue(b["termine"])
        self.assertTrue(all(self.u.assets[k] is v for k, v in avant.items()), "les références de la carte seraient cassées")
        self.assertEqual(len(self.u.assets[f"{RACINE}/Modeles/SM_Decor_Treuil"].prises), 1)

    def test_un_seul_objet(self):
        self.lance("--objet", "filet")
        self.assertIn(f"{RACINE}/Modeles/SM_Decor_Filet", self.u.assets)
        self.assertNotIn(f"{RACINE}/Modeles/SM_Decor_Treuil", self.u.assets)
        with self.assertRaises(ValueError):
            self.lance("--objet", "inconnu")

    def test_volumes_perdus(self):
        self.u.pannes["fbx"] = {"SM_Decor_Treuil": {"ucx": 0}}
        b = self.lance()
        g = self.u.assets[f"{RACINE}/Modeles/SM_Decor_Treuil"]._p["body_setup"]._p["agg_geom"]._p
        self.assertEqual((b["termine"], len(g["box_elems"]), g["box_elems"][0]._p["z"], g["box_elems"][0]._p["rotation"].yaw), (True, 3, 120, 12.0))
        self.assertEqual(len(b["avertissements"]), 1)

    def test_prise_en_lecture_seule(self):
        self.u.StaticMeshSocket = faux_editeur._classe("StaticMeshSocket", lire="socket_name", relative_location=None)
        b = self.lance()
        self.assertTrue(b["termine"])
        self.assertIn("prises non posées", b["avertissements"][0])

    def test_pannes(self):
        faux = lambda **q: {"fbx": {"SM_Decor_Treuil": q}}
        for panne in ({"import": "SM_Decor_Treuil"}, {"lod": 2}, {"compilation": ["erreur HLSL"]}, {"lien": "S"}, {"couleurs": True}, {"partie": True}, faux(bornes=[[-50, -40, 0], [50, 40, 12]]),
                      faux(triangles=30000), faux(matieres=["M_Decor_Bois"]), {"fbx": {"SM_Decor_Mire": {"bornes": [[0, 0, 0], [24, 89, 9]]}}},
                      {"fbx": {"SM_Decor_Mire": {"uv1": [[10 * i, t[0], 1 - t[1]] for i, t in enumerate(MARCHES)]}}}):
            with self.subTest(panne=panne):
                self.u.pannes.clear()
                self.u.pannes.update(panne)
                with contextlib.suppress(RuntimeError, ValueError):
                    self.lance()
                b = json.loads((self.saved / "Decors" / "import.json").read_text(encoding="utf-8"))
                self.assertFalse(b["termine"])
                self.assertTrue(b["erreurs"])
                self.assertEqual(self.enregistre(), [], "rien ne doit être enregistré")
                self.assertEqual(self.u.cvars["Interchange.FeatureFlags.Import.FBX"], 1)

    def test_fichiers_abimes(self):
        f = self.envoi / "fbx/SM_Decor_Filet.fbx"
        f.write_bytes(f.read_bytes()[:-3])
        with self.assertRaisesRegex(ValueError, "incomplet"):
            self.lance()
        self.assertEqual(self.u.assets, {})
        f = self.envoi / "textures/T_Decor_Bruit.png"
        self.ecrit()
        f.write_bytes(png(23, origine=True))                                    # le partage de fichiers ajoute une origine : mêmes pixels
        self.assertTrue(self.lance()["termine"])
        r = json.loads((self.envoi / "manifeste.json").read_text(encoding="utf-8"))
        for mauvais in ("../dehors.fbx", "a/b/c.fbx", "C:/x.fbx"):
            (self.envoi / "manifeste.json").write_text(json.dumps(r | {"sha256": {mauvais: "0"}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "refusé"):
                self.lance()

    def test_arguments(self):
        for mauvais in ([], [str(self.envoi), "--poser", "--retirer"], [str(self.envoi), "--poser", "--objet", "x"], [str(self.envoi), "--avec", "x"], ["/nulle/part"]):
            with self.assertRaises(SystemExit):
                self.s.lance(mauvais)


class Pose(Base):
    def setUp(self):
        super().setUp()
        vieux = faux_editeur.StaticMesh(name="Caisse")
        vieux.chemin = "/Game/Orea/Decor/Caisse/Caisse"
        bois = faux_editeur.Material(name="M_Vieux")
        bois.get_path_name = lambda: "/Game/Orea/M_Vieux.M_Vieux"
        self.u.assets |= {vieux.chemin: vieux, "/Game/Orea/M_Vieux": bois}
        self.caisse = faux_editeur.StaticMeshActor("Caisse_1", vieux, (100, 200, 300), -12.0, 0.6)
        self.caisse.static_mesh_component._p["override_materials"] = [bois, None]
        self.autre = faux_editeur.StaticMeshActor("Banc", vieux, (1, 2, 3))
        self.u.acteurs += [self.caisse, self.autre]

    def photo(self):
        return [(a.label, a.lieu, a.tours, a.taille, a.static_mesh_component._p["static_mesh"].get_name(), tuple(a.static_mesh_component._p["override_materials"]), tuple(a._p["tags"])) for a in self.u.acteurs]

    def test_aller_retour(self):
        avant = self.photo()
        self.lance()
        for _ in range(2):                                                      # reposer ne doit rien doubler ni perdre l'état d'origine
            b = self.lance("--poser")
            self.assertEqual((b["termine"], b["avertissements"]), (True, []))
            self.assertEqual(len(self.u.acteurs), 3)
            self.assertEqual((self.caisse.lieu, self.caisse.tours[1], self.caisse.taille), ((100, 200, 305), 168.0, (1.0, 1.0, 1.0)))
            self.assertEqual(self.caisse.static_mesh_component._p["static_mesh"].get_name(), "SM_Decor_Treuil")
            self.assertEqual(self.caisse.static_mesh_component._p["override_materials"], [])
        neuf = self.u.acteurs[-1]
        self.assertEqual((neuf.label, neuf.lieu, neuf.tours[1], neuf.dossier), ("Decor_Treuil", (-12750, 1060, 7800), 90.0, "Decors"))
        self.assertTrue(self.lance("--retirer")["termine"])
        self.assertEqual(self.photo(), avant)
        self.assertEqual(self.enregistre(), [RACINE], "la carte ne doit jamais être enregistrée")
        with self.assertRaisesRegex(RuntimeError, "rien à retirer"):
            self.lance("--retirer")

    def test_garnit(self):
        self.lance()
        for _ in range(2):                                                      # rejoué : mêmes composants, mêmes instances
            b = self.lance("--poser")
            self.assertEqual(len([a for a in self.u.acteurs if a.label.startswith("Decor_")]), 1)
            a = self.u.acteurs[-1]
            filet, treuil = a.get_components_by_class(faux_editeur.InstancedStaticMeshComponent)
            self.assertEqual([c._p["static_mesh"].get_name() for c in (filet, treuil)], ["SM_Decor_Filet", "SM_Decor_Treuil"])
            self.assertEqual([(t.translation.x, t.translation.y, t.rotation.yaw, t.rotation.roll, t.scale3d.z) for t in filet.places], [(10, 20, 45.0, 0.0, 1.1), (-10, 5, 0.0, 1.5, 0.9)])
            self.assertEqual({c.mobilite for c in (filet, treuil)}, {"ComponentMobility.STATIC"})
            self.assertEqual({c.collision for c in a.composants}, {"CollisionEnabled.NO_COLLISION"})
            self.assertEqual((filet.vent, self.caisse.static_mesh_component.collision), (self.s.VENT_AU_PLUS, "CollisionEnabled.QUERY_AND_PHYSICS"))
        self.assertTrue(any("--avec treuils" in t for t in b["etapes"]), b["etapes"])

    def test_ce_qui_attend(self):
        self.lance()
        self.lance("--poser")
        self.assertNotIn("Decor_Ancien", [a.label for a in self.u.acteurs], "l'ancien treuil est encore là : les deux se traverseraient")
        self.lance("--poser", "--avec", "treuils")
        self.assertIn("Decor_Ancien", [a.label for a in self.u.acteurs])
        with self.assertRaisesRegex(ValueError, "rien n'attend"):
            self.lance("--poser", "--avec", "lanternes")
        self.lance("--retirer")
        self.assertEqual([a.label for a in self.u.acteurs], ["Caisse_1", "Banc"])

    def test_composant_refuse(self):
        self.lance()
        self.u.pannes["composant"] = True
        with self.assertRaisesRegex(RuntimeError, "composant d'instances refusé"):
            self.lance("--poser")

    def test_refus(self):
        avant = self.photo()
        with self.assertRaisesRegex(RuntimeError, "importe d'abord"):
            self.lance("--poser")
        self.lance()
        self.u.pannes["carte"] = "/Game/Autre.Autre"
        with self.assertRaisesRegex(RuntimeError, "ouvre d'abord la carte"):
            self.lance("--poser")
        self.assertEqual(self.photo(), avant)

    def test_acteur_reserve(self):
        self.caisse._p["tags"] = ["Indice_Cerclage"]
        avant = self.photo()[0]
        self.lance()
        b = self.lance("--poser")
        self.assertEqual(self.photo()[0], avant)
        self.assertIn("quête", b["avertissements"][0])

    def test_acteur_change(self):
        self.caisse.static_mesh_component._p["static_mesh"].chemin = "/Game/Autre/Chose"
        self.lance()
        b = self.lance("--poser")
        self.assertIn("laissé tel quel", b["avertissements"][0])
        self.u.acteurs.append(faux_editeur.StaticMeshActor("Caisse_1", self.caisse.static_mesh_component._p["static_mesh"]))
        self.assertIn("2 acteur(s)", self.lance("--poser")["avertissements"][0])


if __name__ == "__main__":
    unittest.main()
