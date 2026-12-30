"""Le script d'import, essayé sur un faux éditeur. Il reste à lancer dans Unreal : ces essais n'y remplacent rien."""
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

import faux_unreal  # noqa: E402
from personnages.empreintes import empreinte  # noqa: E402

SCRIPT = ICI.parent / "unreal" / "importe_garde.py"
DOSSIER = "/Game/Orea/Personnages/Gardes"
TENUES = {"SK_GardeCendre": dict(ruban=False, teinte=None, force=0.0, braise=1.0),
          "SK_GardeCendre_Estran": dict(ruban=False, teinte=[0.42, 0.028, 0.016], force=0.96, braise=1.0),
          "SK_GardeCendre_Pale": dict(ruban=False, teinte=None, force=0.0, braise=0.16),
          "SK_GardeCendre_Capitaine": dict(ruban=True, teinte=[0.045, 0.10, 0.24], force=0.55, braise=1.0)}


def morceau(nom, corps):
    return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))


def png(valeur, avec_manifeste=False):
    """Une image d'un pixel, avec ou sans le morceau que le partage de fichiers ajoute."""
    b = b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    if avec_manifeste:
        b += morceau(b"caBX", b"manifeste " * 40)
    return b + morceau(b"IDAT", zlib.compress(bytes([0, valeur, valeur, valeur]))) + morceau(b"IEND", b"")


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dossier, self.saved = Path(d.name) / "livraison", Path(d.name) / "Saved"
        self.dossier.mkdir()
        self.saved.mkdir()
        for i, jeu in enumerate(("Corps", "Armure", "Casque")):
            for j, genre in enumerate(("BC", "N", "ORM")):
                (self.dossier / f"T_Garde_{jeu}_{genre}.png").write_bytes(png(10 * i + j))
        for nom in ("SK_GardeCendre", "SK_GardeCendre_Capitaine"):
            for i in range(4):
                (self.dossier / f"{nom}_LOD{i}.fbx").write_bytes(f"{nom} {i}".encode())
        rapport = dict(fichiers=[], tenues=TENUES, matieres=dict(corps="M_Garde_Corps", armure="M_Garde_Armure", casque="M_Garde_Casque"),
                       arme=dict(os="hand_r", talon_cm=[-14.55, 1.05, 8.64], pointe_cm=[-63.80, -10.03, 80.06]),
                       sha256={f.name: empreinte(f) for f in sorted(self.dossier.iterdir())})
        (self.dossier / "rapport.json").write_text(json.dumps(rapport), encoding="utf-8")
        self.u = faux_unreal.module(dossier_saved=self.saved)

    def lance(self, arguments=None):
        avant = sys.modules.get("unreal")
        sys.modules["unreal"] = self.u
        try:
            spec = importlib.util.spec_from_file_location("importe_garde", SCRIPT)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            m.lance([str(self.dossier)] if arguments is None else arguments)
        finally:
            if avant is None:
                del sys.modules["unreal"]
            else:
                sys.modules["unreal"] = avant
        return m

    def bilan(self):
        return json.loads((self.saved / "Personnages" / "import-garde.json").read_text(encoding="utf-8"))

    def enregistre(self):
        return [x for x in self.u.journal if x[0] == "enregistre"]


class ImportComplet(Base):
    def test_quatre_tenues_completes(self):
        self.lance()
        b = self.bilan()
        self.assertEqual((b["termine"], b["erreurs"], b["avertissements"]), (True, [], []))
        self.assertEqual(sorted(b["maillages"]), sorted(TENUES))
        for nom in TENUES:
            m = self.u.assets[f"{DOSSIER}/{nom}"]
            self.assertEqual(m.niveaux, [10024, 4691, 2072, 790])
            self.assertEqual([x._p["screen_size"]._p["default"] for x in m._p["lod_info"]], [1.0, 0.30, 0.15, 0.06])
            self.assertEqual(m._p["physics_asset"].get_name(), "SK_GardeCendre_PhysicsAsset")
            self.assertEqual({s._p["socket_name"]: s._p["bone_name"] for s in m.sockets}, {"lame_talon": "hand_r", "lame_pointe": "hand_r"})
            p = m.sockets[1]._p["relative_location"]
            self.assertEqual((p.x, p.y, p.z), (-63.80, -10.03, 80.06))
        self.assertEqual(self.enregistre(), [("enregistre", DOSSIER)])

    def test_normales_du_fichier_gardees_partout(self):
        self.lance()
        for nom in TENUES:
            for c in self.u.assets[f"{DOSSIER}/{nom}"].constructions:
                self.assertFalse(c._p["recompute_normals"] or c._p["compute_weighted_normals"] or c._p["remove_degenerates"])
                self.assertTrue(c._p["use_mikk_t_space"])

    def test_chaque_tenue_a_ses_matieres(self):
        self.lance()
        vues = {}
        for nom in TENUES:
            vues[nom] = {x._p["material_slot_name"]: x._p["material_interface"] for x in self.u.assets[f"{DOSSIER}/{nom}"]._p["materials"]}
            self.assertNotIn(None, vues[nom].values())
        garde, estran, pale, capitaine = (vues[n] for n in TENUES)
        self.assertIs(garde["M_Garde_Corps"], estran["M_Garde_Corps"])
        self.assertIsNot(garde["M_Garde_Casque"], estran["M_Garde_Casque"])
        self.assertIsNot(estran["M_Garde_Casque"], capitaine["M_Garde_Casque"])
        self.assertLess(pale["M_Garde_Armure"].parametres["Braise"][1], 0.2 * garde["M_Garde_Armure"].parametres["Braise"][1])
        self.assertIs(pale["M_Garde_Casque"], garde["M_Garde_Casque"])
        rouge = estran["M_Garde_Casque"].parametres["Teinte"][1]
        self.assertGreater(rouge.r, 5 * rouge.b)

    def test_textures_reglees_selon_leur_genre(self):
        self.lance()
        for jeu in ("Corps", "Armure", "Casque"):
            bc, n, orm = (self.u.assets[f"{DOSSIER}/T_Garde_{jeu}_{g}"]._p for g in ("BC", "N", "ORM"))
            self.assertEqual((bc["srgb"], n["srgb"], orm["srgb"]), (True, False, False))
            self.assertFalse(n["flip_green_channel"])
            self.assertTrue(n["compression_settings"].endswith("TC_NORMALMAP") and orm["compression_settings"].endswith("TC_MASKS"))

    def test_matieres_entierement_reliees(self):
        self.lance()
        self.assertTrue(all(x[-1] for x in self.u.liens))
        sorties = {}
        for materiau, _, _, vers, propriete, _ in self.u.liens:
            if vers == "sortie":
                sorties.setdefault(materiau, set()).add(propriete.split(".")[1])
        communes = {"MP_BASE_COLOR", "MP_NORMAL", "MP_ROUGHNESS", "MP_METALLIC", "MP_AMBIENT_OCCLUSION"}
        self.assertEqual(sorties, {"M_Garde_Braise": communes | {"MP_EMISSIVE_COLOR"}, "M_Garde_Teinte": communes})

    def test_tout_reste_dans_son_dossier(self):
        avant = set(self.u.assets)
        self.lance()
        self.assertTrue(all(c.startswith(DOSSIER + "/") for c in set(self.u.assets) - avant))

    def test_relancer_garde_les_memes_objets(self):
        self.lance()
        avant = {k: id(v) for k, v in self.u.assets.items()}
        self.lance()
        self.assertEqual({k: id(v) for k, v in self.u.assets.items()}, avant)
        for nom in TENUES:
            self.assertEqual(self.u.assets[f"{DOSSIER}/{nom}"].num_sockets(), 2)

    def test_interchange_retrouve_son_reglage(self):
        for valeur in (1, 0):
            self.u.cvars["Interchange.FeatureFlags.Import.FBX"] = valeur
            self.lance()
            self.assertEqual(self.u.cvars["Interchange.FeatureFlags.Import.FBX"], valeur)


class Refus(Base):
    def refuse(self, motif, erreur=Exception):
        with self.assertRaisesRegex(erreur, motif):
            self.lance()
        self.assertEqual(self.enregistre(), [])
        self.assertEqual(self.u.cvars["Interchange.FeatureFlags.Import.FBX"], 1)
        b = self.bilan()
        self.assertFalse(b["termine"])
        self.assertTrue(b["erreurs"])

    def test_fichier_tronque(self):
        f = self.dossier / "SK_GardeCendre_LOD0.fbx"
        f.write_bytes(f.read_bytes()[:-1])
        self.refuse("incomplet ou modifié", ValueError)
        self.assertEqual(len(self.u.assets), 1)

    def test_image_modifiee(self):
        (self.dossier / "T_Garde_Corps_BC.png").write_bytes(png(200))
        self.refuse("incomplet ou modifié", ValueError)

    def test_image_coupee(self):
        f = self.dossier / "T_Garde_Corps_BC.png"
        for coupe in (4, 12, 20):
            entier = png(0)
            f.write_bytes(entier[:-coupe])
            self.refuse("incomplet ou modifié", ValueError)

    def test_metadonnees_ajoutees_par_le_partage(self):
        (self.dossier / "T_Garde_Corps_BC.png").write_bytes(png(0, avec_manifeste=True))
        self.lance()
        self.assertTrue(self.bilan()["termine"])

    def test_chemin_qui_sort_du_dossier(self):
        f = self.dossier / "rapport.json"
        r = json.loads(f.read_text())
        r["sha256"]["../secret.png"] = "0" * 64
        f.write_text(json.dumps(r))
        self.refuse("nom de fichier refusé", ValueError)

    def test_partie_en_cours(self):
        self.u.pannes["partie"] = True
        self.refuse("partie est en cours")

    def test_import_silencieusement_rate(self):
        self.u.pannes["import"] = "T_Garde_Armure_N"
        self.refuse("n'a pas été importé")

    def test_niveau_de_detail_refuse(self):
        self.u.pannes["lod"] = 2
        self.refuse("niveau de détail 2 refusé")

    def test_matiere_qui_ne_compile_pas(self):
        self.u.pannes["compilation"] = ["erreur HLSL"]
        self.refuse("ne compile pas")

    def test_emplacement_de_matiere_inconnu(self):
        self.u.pannes["emplacements"] = ["M_Garde_Corps", "M_Garde_Armure", "lambert1"]
        self.refuse("emplacements de matière inattendus")

    def test_garde_actuel_absent(self):
        self.u.assets.clear()
        self.refuse("garde actuel introuvable")


class Verifications(Base):
    def test_mauvaise_echelle_rien_enregistre(self):
        self.u.pannes["bornes"] = (0.0, 1.871)
        self.lance()
        self.assertEqual(self.enregistre(), [])
        self.assertEqual(len(self.bilan()["erreurs"]), 4)

    def test_personnage_couche(self):
        self.u.pannes["bornes"] = (-60.0, 60.0)
        self.lance()
        self.assertFalse(self.bilan()["termine"])

    def test_socket_impossible_est_signale(self):
        self.u.pannes["socket"] = True
        self.lance()
        b = self.bilan()
        self.assertTrue(b["termine"])
        self.assertEqual(len([x for x in b["avertissements"] if "à la main" in x]), 8)

    def test_dossier_absent(self):
        with self.assertRaises(SystemExit):
            self.lance([str(self.dossier / "nulle part")])


if __name__ == "__main__":
    unittest.main()
