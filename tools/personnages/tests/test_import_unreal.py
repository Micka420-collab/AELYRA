"""Le script d'import, essayé sur un faux éditeur. Il reste à lancer dans Unreal : ces essais n'y remplacent rien."""
import importlib.util
import json
import math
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
COMMUN = "/Game/Orea/Personnages/Commun"
MICRO = ("Etoffe", "Cuir", "Metal", "Cendre")
# des forces toutes différentes : une classe prise pour une autre se verrait
RELIEF = dict(cote_cm=5.0, distance_cm=[250.0, 700.0], classes={k: dict(normale=0.2 + 0.1 * i, rugosite=-0.1 - 0.05 * i, couleur=0.3 + 0.07 * i)
                                                               for i, k in enumerate(MICRO)})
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
        for i, k in enumerate(MICRO):
            (self.dossier / f"T_Detail_{k}.png").write_bytes(png(100 + i))
        for nom in ("SK_GardeCendre", "SK_GardeCendre_Capitaine"):
            for i in range(4):
                (self.dossier / f"{nom}_LOD{i}.fbx").write_bytes(f"{nom} {i}".encode())
        rapport = dict(fichiers=[], tenues=TENUES, micro_relief=RELIEF, matieres=dict(corps="M_Garde_Corps", armure="M_Garde_Armure", casque="M_Garde_Casque"),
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

    def rapport(self, change):
        """Modifie le rapport de la livraison."""
        f = self.dossier / "rapport.json"
        r = json.loads(f.read_text(encoding="utf-8"))
        change(r)
        f.write_text(json.dumps(r), encoding="utf-8")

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
        self.assertEqual(self.enregistre(), [("enregistre", DOSSIER)] + [("enregistre", f"{COMMUN}/T_Detail_{k}") for k in MICRO])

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
        neufs = set(self.u.assets) - avant
        self.assertEqual({c for c in neufs if not c.startswith(DOSSIER + "/")}, {f"{COMMUN}/T_Detail_{k}" for k in MICRO})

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


class MicroRelief(Base):
    """Les deux matières maîtresses, calculées en un point par le faux éditeur."""
    PEAU = {"BC": (0.30, 0.20, 0.10, 0.0), "N": (0.60, 0.45, 1.0, 1.0), "ORM": (0.9, 0.5, 0.0, 1.0)}
    LU = {k: (0.55 + 0.05 * i, 0.30 + 0.04 * i, 0.70 - 0.03 * i, 1.0) for i, k in enumerate(MICRO)}

    def setUp(self):
        super().setUp()
        self.lance()

    def point(self, sommet, detail=True, metal=0.0, materiau="M_Garde_Braise", **k):
        """(normale, rugosité, couleur) ; `detail` : les images de micro-relief peuvent être lues, sur la couche d'UV 1 seulement."""
        jeu = "Casque" if materiau == "M_Garde_Teinte" else "Corps"
        images = {(f"T_Garde_{jeu}_{g}", 0): v for g, v in self.PEAU.items()}
        images[f"T_Garde_{jeu}_ORM", 0] = (0.9, 0.5, metal, 1.0)
        if detail:
            images.update({(f"T_Detail_{c}", 1): v for c, v in self.LU.items()})
        n, r, c = (faux_unreal.evalue(self.u, materiau, p, images, sommet, **k) for p in ("MP_NORMAL", "MP_ROUGHNESS", "MP_BASE_COLOR"))
        self.assertAlmostEqual(math.hypot(n.x, n.y, n.z), 1.0)
        return (n.x, n.y, n.z), r, (c.r, c.g, c.b)

    def attendu(self, classe, tours=0.0, part=1.0):
        """Le même calcul, écrit d'une autre façon : la pente du détail tourne avec l'îlot, puis s'ajoute."""
        f = RELIEF["classes"][classe]
        x, y, b = (2 * v - 1 for v in self.LU[classe][:3])
        z = complex(x, -y) * complex(math.cos(math.tau * tours), math.sin(math.tau * tours)) * f["normale"] * part
        nx, ny = 0.2 + z.real, -0.1 - z.imag
        nz = math.sqrt(1 - 0.2 ** 2 - 0.1 ** 2)
        long = math.sqrt(nx * nx + ny * ny + nz * nz)
        return (nx / long, ny / long, nz / long), 0.5 + b / 2 * f["rugosite"] * part, tuple(v * (1 + b / 2 * f["couleur"] * part) for v in (0.30, 0.20, 0.10))

    def proche(self, a, b):
        for x, y in zip((*a[0], a[1], *a[2]), (*b[0], b[1], *b[2])):
            self.assertAlmostEqual(x, y, places=6)

    def test_chaque_couleur_lit_son_image_et_ses_forces(self):
        for classe, rvb in zip(MICRO, ((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0))):
            for tours in (0.0, 0.25, 0.6875):
                self.proche(self.point((*rvb, tours)), self.attendu(classe, tours))

    def test_un_rivet_peint_sur_un_cuir_prend_le_grain_du_metal(self):
        self.proche(self.point((0, 1, 0, 0.25), metal=1.0), self.attendu("Metal", 0.25))

    def test_rien_sans_couleur_de_sommet(self):
        """Unreal donne du blanc à un maillage sans couleur de sommet : il garde ses seules textures."""
        self.proche(self.point((1, 1, 1, 1)), self.attendu("Etoffe", part=0.0))

    def test_le_detail_s_efface_avec_la_distance(self):
        for cm, part in ((60, 1.0), (250, 1.0), (475, 0.5), (700, 0.0), (5000, 0.0)):
            self.proche(self.point((0, 0, 1, 0), profondeur=cm), self.attendu("Metal", part=part))

    def test_qualites_basse_et_moyenne_ne_lisent_aucune_image_de_plus(self):
        for q in ("Low", "Medium"):
            self.proche(self.point((1, 0, 0, 0), detail=False, qualite=q), self.attendu("Etoffe", part=0.0))
        for q in ("High", "Epic"):
            with self.assertRaises(KeyError):
                self.point((1, 0, 0, 0), detail=False, qualite=q)

    def test_le_casque_teinte_a_le_meme_detail(self):
        self.proche(self.point((0, 0, 1, 0.25), materiau="M_Garde_Teinte"), self.attendu("Metal", 0.25))

    def test_reglages_des_quatre_images(self):
        for k in MICRO:
            p = self.u.assets[f"{COMMUN}/T_Detail_{k}"]._p
            self.assertEqual((p["srgb"], p["flip_green_channel"], p["never_stream"]), (False, False, True))
            self.assertTrue(p["compression_settings"].endswith("TC_BC7"))        # la compression des normales jetterait le bleu
        genres = {n._p["parameter_name"]: n._p["sampler_type"] for n, *_ in self.u.branches if "sampler_type" in n._p}
        self.assertEqual({genres[f"Detail{k}"] for k in MICRO}, {"MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR"})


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
        self.rapport(lambda r: r["sha256"].update({"../secret.png": "0" * 64}))
        self.refuse("nom de fichier refusé", ValueError)

    def test_livraison_sans_micro_relief(self):
        """Un dossier produit avant le micro-relief, ou à qui il manque une image, est refusé avant tout import."""
        for change in (lambda r: r.pop("micro_relief"), lambda r: r["micro_relief"]["classes"].pop("Cuir"), lambda r: r["sha256"].pop("T_Detail_Cuir.png")):
            avant = (self.dossier / "rapport.json").read_text(encoding="utf-8")
            self.rapport(change)
            self.refuse("ne décrit pas le micro-relief", ValueError)
            self.assertEqual(len(self.u.assets), 1)
            (self.dossier / "rapport.json").write_text(avant, encoding="utf-8")

    def test_image_de_micro_relief_modifiee(self):
        (self.dossier / "T_Detail_Metal.png").write_bytes(png(7))
        self.refuse("incomplet ou modifié", ValueError)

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

    def test_couleurs_de_sommet_perdues(self):
        self.u.pannes["couleurs"] = True
        self.lance()
        b = self.bilan()
        self.assertTrue(b["termine"])
        self.assertEqual(len([x for x in b["avertissements"] if "couleurs de sommet perdues" in x]), 4)

    def test_moteur_sans_qualite_moyenne(self):
        self.u.pannes["qualites"] = ("Default", "Low", "High")
        self.lance()
        b = self.bilan()
        self.assertTrue(b["termine"])
        self.assertEqual(b["avertissements"], [f"{m} : pas de qualité Medium, le micro-relief y reste actif" for m in ("M_Garde_Braise", "M_Garde_Teinte")])

    def test_dossier_absent(self):
        with self.assertRaises(SystemExit):
            self.lance([str(self.dossier / "nulle part")])


if __name__ == "__main__":
    unittest.main()
