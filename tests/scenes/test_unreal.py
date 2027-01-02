"""Le script qui monte la scène dans Unreal, joué en entier contre un faux éditeur strict.

    python -m unittest tests.scenes.test_unreal
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "tools" / "scenes"), str(Path(__file__).resolve().parent)]
import emballer  # noqa: E402
import faux_unreal  # noqa: E402
import gst  # noqa: E402

BASE = "/Game/Aelyra/Scenes/Essai"
OS = [["root", None, [0, 0, 0]], ["pelvis", "root", [0, 0, 96.]], ["hand_r", "pelvis", [10., 20., 130.]], ["head", "pelvis", [0., 0., 165.]]]
ROIDE = [["root", None, [0, 0, 0]], ["tasse", "root", [0, 0, 100.]], ["louche", "root", [50., 0, 100.]]]
N, IPS = 91, 30


def tourne(n, graine):
    """Des rotations douces et quelconques."""
    g = np.random.default_rng(graine)
    axe, a = g.normal(size=3), np.linspace(0, 2.5, n) * g.uniform(.5, 1)
    axe /= np.linalg.norm(axe)
    return np.concatenate([axe * np.sin(a / 2)[:, None], np.cos(a / 2)[:, None]], 1)


def paquet(d):
    """Une petite scène complète : deux corps, des objets, un décor, deux plans, deux lampes, trois sons."""
    d = Path(d)
    for s in ("gestes", "maillages", "images", "sons"):
        (d / s).mkdir(parents=True)

    def deposer(nom, contenu):
        (d / nom).write_bytes(contenu)
        return {"fichier": nom, "sha256": hashlib.sha256(contenu).hexdigest()}
    mat = emballer.matieres(RACINE / "design" / "scenes" / "arrivee_matieres.json")
    maillages, gestes = {}, []
    for nom, os_, matieres in (("corps_a", OS, ["S_peau", "S_laine", "S_oeil"]), ("objets", ROIDE, ["S_faience", "S_flamme"]), ("decor_mat", None, ["S_bois"])):
        f = [deposer(f"maillages/{nom}_{i}.fbx", f"{nom} {i}".encode()) for i in range(2 if nom == "corps_a" else 1)]
        maillages[nom] = {"fichiers": [{**x, "matieres": matieres} for x in f], **({"os": os_, "marge": 700 if nom == "objets" else 0, "bornes": 1.6} if os_ else {})}
    for i, (nom, maillage) in enumerate((("hote", "corps_a"), ("invite", "corps_a"), ("objets", "objets"))):
        os_ = maillages[maillage]["os"]
        q = np.stack([tourne(N, 10 * i + k) for k in range(len(os_))], 1)
        t = np.linspace(0, 1, N)
        places = {"root": np.stack([t * 2, t * 0 + i, t * 0], 1)}
        ech = {"root": np.where(np.arange(N) < 60, 1., .0001)} if nom == "invite" else {}
        f = gst.ecrire(d / "gestes" / f"{nom}.gst", [o[0] for o in os_], q, places, ech, {"sourire": np.clip(t * 3 - 1, 0, 1)} if maillage == "corps_a" else {})
        gestes.append({"id": nom, "maillage": maillage, **f, "temoins": emballer.temoins(d / f["fichier"], os_, (0., 1., 2.5), ("hand_r", "head", "louche"))})
    cle = [[100. * i, 50., 160., -5., 90. + i, 35. + i * .1, 300.] for i in range(45)]
    s = {"schema_version": 1, "scene": "essai", "nom_asset": "Essai", "empreinte": "e" * 64, "ips": IPS, "images": N - 1, "origine": [0, 0, 7800.], "capteur": [24.89, 10.42], "sonde": ["hote"], "matieres": {k: mat[k] for k in ("peau", "laine", "oeil", "faience", "flamme", "bois", "voile", "vapeur")},
         "images_source": [{**deposer(f"images/{n}.png", n.encode()), "couleur": c} for n, c in (("T_Scene_Yeux", True), ("T_Scene_Voile", False))], "maillages": maillages, "gestes": gestes,
         "cameras": [{"id": "a", "de": 0, "a": 45, "ouverture": 4., "cles": cle}, {"id": "b", "de": 45, "a": 90, "ouverture": 2.8, "cles": [[*k[:5], 50., 400.] for k in cle]}],
         "lumieres": [{"id": "voile_0", "couleur": [1., .6, .27], "candelas": 100., "portee": 2600, "source": 150, "ombres": True, "cles": [[0, 0., 0., 300.], [90, 0., 0., 900.]]}, {"id": "graine", "couleur": [1., .6, .27], "candelas": 3.5, "portee": 350, "source": 4, "ombres": False, "cles": [[0, 0., 0., 100.], [90, 0., 0., 100.]], "force": [[0, 1.], [60, 0.], [90, 0.]]}],
         "sons": [{**deposer(f"sons/S_Scene_essai_{n}.wav", n.encode()), "submix": f"/Game/Aelyra/Musique/Reglages/{x}"} for n, x in (("musique", "SMX_Musique"), ("lieu", "SMX_Ambiance"), ("gestes", "SMX_Effets"))], "marques": [["hôte à 0 s", 0., 0.], ["invité à 0 s", 0., 100.]]}
    (d / "scene.json").write_text(json.dumps(s), "utf-8")
    return s


class Montage(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name) / "paquet"
        self.s = paquet(self.d)
        self.saved = t.name

    def editeur(self, sans=()):
        fbx = {Path(f["fichier"]).name: {"os": m.get("os"), "matieres": f["matieres"]} for m in self.s["maillages"].values() for f in m["fichiers"]}
        u = faux_unreal.monter(fbx, sans)
        u.saved = self.saved
        for n in ("Musique", "Ambiance", "Effets"):
            u.ranger(u.SoundSubmix(), "/Game/Aelyra/Musique/Reglages/SMX_" + n)
        u.avant = set(u.assets)
        return u

    def script(self, nom):
        sp = importlib.util.spec_from_file_location(nom, RACINE / "tools" / "scenes" / "unreal" / f"{nom}.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        return m

    def lancer(self, mode="tout"):
        b = self.script("construire_scene").construire(str(self.d), mode)
        self.assertEqual(json.loads((Path(self.saved) / "Scenes" / f"essai-{mode}.json").read_text("utf-8")), json.loads(json.dumps(b)))
        return b

    def test_la_scene_entiere(self):
        u = self.editeur()
        b = self.lancer()
        self.assertEqual((b["erreurs"], b["avertissements"], b["termine"]), ([], [], True), b.get("trace"))
        self.assertLess(b["mesures"]["os_cm"], .01)
        neufs = set(u.assets) - u.avant
        self.assertTrue(all(c.startswith(BASE + "/") for c in neufs | set(u.touches)), "un asset hors du dossier de la scène")
        self.assertEqual(u.vivants, [], "un acteur est resté dans la carte")
        self.assertEqual(u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX"), 1)
        q = u.assets[BASE + "/LS_Essai"]
        self.assertFalse(q.ouverte)
        self.assertEqual((q.ips, q.de, q.a), (30, 0, 90))
        # trois figurants, un décor, deux lampes, deux caméras, et les trois réglages animés
        self.assertEqual(len(q.liens), 3 + 1 + 2 + 2 + 3)
        coupes = [s.etendue for t in q.pistes if isinstance(t, u.MovieSceneCameraCutTrack) for s in t.sections]
        self.assertEqual(coupes, [(0, 45), (45, 90)])
        self.assertEqual(sum(isinstance(t, u.MovieSceneAudioTrack) for t in q.pistes), 3)
        for n, x in (("musique", "SMX_Musique"), ("gestes", "SMX_Effets")):
            self.assertEqual(u.assets[f"{BASE}/Sons/S_Scene_essai_{n}"].p["sound_submix_object"].get_name(), x)
        # la focale ne s'anime que là où elle bouge
        self.assertEqual(sorted(t.propriete for l in q.liens for t in l.pistes if isinstance(t, u.MovieSceneFloatTrack)), ["CurrentFocalLength", "FocusSettings.ManualFocusDistance", "FocusSettings.ManualFocusDistance", "Intensity"])
        cam = next(l for l in q.liens if getattr(l, "nom", "") == "CAM_a")
        canaux = {c.channel_name: c for c in cam.pistes[0].sections[0].canaux}
        self.assertEqual(canaux["Location.Z"].cles[0][:2], (0, 7960.))
        self.assertEqual([canaux[f"Rotation.{a}"].cles[0][1] if canaux[f"Rotation.{a}"].cles else canaux[f"Rotation.{a}"].defaut for a in "XYZ"], [0., -5., 90.])
        mats = u.assets[BASE + "/Maillages/corps_a/SK_Scene_corps_a"].p["materials"]
        self.assertEqual([m.p["material_interface"].get_name() for m in mats], ["M_Scene_peau", "M_Scene_laine", "M_Scene_oeil"])
        self.assertFalse(u.assets[BASE + "/Matieres/T_Scene_Voile"].p["srgb"])

    def sales(self, u):
        return [c for c, a in u.assets.items() if c.startswith(BASE) and a.sali]

    def test_rien_ne_reste_modifie_sans_etre_enregistre(self):
        """Dans le vrai éditeur, la sonde a laissé deux squelettes modifiés, et l'éditeur refusait de se fermer."""
        for mode in ("sonde", "tout"):
            u = self.editeur()
            self.lancer(mode)
            self.assertEqual(self.sales(u), [])
        for a in [a for c, a in u.assets.items() if "/Gestes/" in c]:
            u.assets.pop(a.chemin)
        m = self.script("construire_scene")
        m.Chantier.temoins = lambda *_: 1 / 0
        self.assertTrue(m.construire(str(self.d), "tout")["erreurs"])
        self.assertEqual([c for c in self.sales(u) if c.endswith("_Skeleton")], [], "même après un échec")

    def test_la_vapeur_se_traverse(self):
        u = self.editeur()
        self.lancer()
        m = u.assets[BASE + "/Matieres/M_Scene_vapeur"]
        self.assertEqual((m.p["blend_mode"], m.p["translucency_lighting_mode"], m.p["two_sided"]), ("BlendMode.BLEND_TRANSLUCENT", "TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL", True))
        f = m.sorties["MaterialProperty.MP_OPACITY"]
        self.assertIsInstance(f, u.MaterialExpressionDepthFade)
        k = f.liens["Opacity"]
        self.assertEqual(set(k.liens), {"Teinte", "Coin", "Place", "Temps", "Densite", "Voile"})
        self.assertEqual(k.liens["Place"].p["world_position_shader_offset"], "WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE")
        self.assertEqual(u.assets[BASE + "/Matieres/M_Scene_peau"].p["blend_mode"], "BlendMode.BLEND_OPAQUE")

    @unittest.skipUnless(shutil.which("glslangValidator"), "glslangValidator absent")
    def test_chaque_code_de_matiere_se_compile(self):
        """Le HLSL des nœuds Custom, passé au compilateur de Khronos : Unreal ne dirait l'erreur qu'une fois la carte ouverte."""
        l = []
        for nom, m in emballer.matieres(RACINE / "design" / "scenes" / "arrivee_matieres.json").items():
            for sortie, code in m["sorties"].items():
                t = "float3" if sortie in ("MP_BASE_COLOR", "MP_EMISSIVE_COLOR", "MP_SUBSURFACE_COLOR", "MP_NORMAL", "MP_WORLD_POSITION_OFFSET") else "float"
                entrees = ["float3 Teinte", "float3 Image", "float2 Coin", "float3 Place", "float3 Normale", "float Temps", "float Longueur", *(f"float {r}" for r in m.get("reglages", {})), *(f"float3 {i}" for i in m.get("images", {}))]
                l.append((f"{nom}_{sortie}", t, ", ".join(entrees), code, ", ".join(["c", "c", "a", "b", "b", "a.x", "a.y", *("a.y" for _ in m.get("reglages", {})), *("c" for _ in m.get("images", {}))])))
        texte = "".join(f"{t} {n}({e}) {{\n{code}\n}}\n" for n, t, e, code, _ in l)
        texte += "float4 main(float2 a : TEXCOORD0, float3 b : TEXCOORD1, float3 c : COLOR0) : SV_Target {\n  float3 s = 0;\n" + "".join(f"  s += {n}({x});\n" for n, _, _, _, x in l) + "  return float4(s, 1);\n}\n"
        f = self.d / "matieres.hlsl"
        f.write_text(texte, "utf-8")
        r = subprocess.run(["glslangValidator", "-D", "-S", "frag", "-e", "main", "-V", str(f), "-o", str(self.d / "matieres.spv")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])

    def test_une_echelle_par_axe(self):
        """La vapeur porte sa densité dans sa hauteur : les trois axes doivent revenir, dans les deux lecteurs."""
        k = np.linspace(0, 1, N)
        ech = {"louche": 1 + k, "bol": np.stack([1 + k, 1 - .5 * k, .0001 + 2 * k], 1)}
        os_ = [o[0] for o in ROIDE]
        f = gst.ecrire(self.d / "gestes" / "axes.gst", os_, np.tile([0., 0, 0, 1], (N, len(os_), 1)), {o: np.zeros((N, 3)) for o in os_}, {o: v for o, v in ech.items() if o in os_} | {os_[-1]: ech["bol"]}, {"sourire": k})
        h, _, _, e, c = gst.relire(self.d / f["fichier"])
        self.assertEqual(h["echelles_xyz"], [os_[-1]])
        np.testing.assert_allclose(e[os_[-1]], ech["bol"], atol=1e-4)
        np.testing.assert_allclose(c["sourire"], k, atol=1e-4)
        self.editeur()
        n, pistes, courbes = self.script("construire_scene").decoder(str(self.d / f["fichier"]), {o: [0., 0., 0.] for o in os_})
        np.testing.assert_allclose([[v.x, v.y, v.z] for v in pistes[os_[-1]][2]], ech["bol"], atol=1e-4)
        np.testing.assert_allclose(courbes["sourire"], k, atol=1e-4)

    def test_relance_sans_rien_refaire(self):
        u = self.editeur()
        self.lancer()
        a = dict(u.assets)
        u.touches.clear()
        b = self.lancer()
        self.assertEqual(b["erreurs"], [])
        self.assertEqual(u.touches, [BASE + "/LS_Essai"], "seule la séquence se remonte")
        self.assertEqual(a, u.assets)
        self.assertEqual(len(u.assets[BASE + "/LS_Essai"].liens), 11)

    def test_un_geste_change_lui_seul_est_refait(self):
        u = self.editeur()
        self.lancer()
        g = self.s["gestes"][0]
        f = gst.ecrire(self.d / "gestes" / "hote.gst", [o[0] for o in OS], np.stack([tourne(N, 90 + k) for k in range(4)], 1), {"root": np.zeros((N, 3))})
        g.update(f, temoins=emballer.temoins(self.d / f["fichier"], OS, (1.,), ("hand_r",)))
        (self.d / "scene.json").write_text(json.dumps(self.s), "utf-8")
        u.touches.clear()
        self.assertEqual(self.lancer()["erreurs"], [])
        self.assertEqual(u.touches, [BASE + "/Gestes/A_Scene_hote", BASE + "/LS_Essai", BASE + "/Maillages/corps_a/SK_Scene_corps_a_Skeleton"])

    def test_la_sonde_ne_monte_que_peu(self):
        u = self.editeur()
        u.sol = lambda x, y: None if y > 50 else 7800. - 125
        b = self.lancer("sonde")
        self.assertEqual(b["erreurs"], [])
        self.assertEqual(b["mesures"]["sol"], [["hôte à 0 s", -125., "Passage_Pierres"], ["invité à 0 s", None, None]])
        self.assertEqual([c for c in u.assets if "/Gestes/" in c], [BASE + "/Gestes/A_Scene_hote"])
        self.assertFalse([c for c in u.assets if "/Sons/" in c])

    def test_un_nom_absent_arrete_avant_tout(self):
        for nom in ("AnimPoseExtensions.get_bone_pose", "MovieSceneCameraCutTrack", "LightUnits.CANDELAS"):
            u = self.editeur((nom,))
            b = self.lancer()
            self.assertIn(nom, b["erreurs"][0])
            self.assertEqual((set(u.assets), u.touches, u.vivants), (u.avant, [], []))

    def test_un_fichier_change_est_refuse(self):
        u = self.editeur()
        (self.d / "maillages" / "corps_a_0.fbx").write_bytes(b"autre chose")
        b = self.lancer()
        self.assertIn("a changé depuis", b["erreurs"][0])
        self.assertFalse(b["termine"])
        self.assertNotIn(BASE + "/LS_Essai", u.assets)

    def test_l_asset_d_un_autre_reste_intact(self):
        u = self.editeur()
        a = u.ranger(u.SoundWave(), BASE + "/Matieres/M_Scene_peau")
        b = self.lancer()
        self.assertIn("n'est pas à cette scène", b["erreurs"][0])
        self.assertIs(u.assets[BASE + "/Matieres/M_Scene_peau"], a)
        self.assertNotIn(BASE + "/Matieres/M_Scene_peau", u.touches)

    def test_pas_pendant_une_partie(self):
        u = self.editeur()
        u.jeu = True
        self.assertIn("arrêter la partie", self.lancer()["erreurs"][0])
        self.assertEqual(set(u.assets), u.avant)

    def test_un_os_mal_pose_se_voit(self):
        """Si Unreal comprenait une rotation à l'envers, les témoins le diraient."""
        u = self.editeur()
        vrai = u.Quat
        u.Quat = lambda x, y, z, w: vrai(-x, -y, -z, w)
        self.assertRegex(self.lancer()["erreurs"][0], r"un os est à \d+\.\d+ cm de sa place")


    # ---- Oréa, et ce que le niveau porte déjà
    def avec_orea(self, u, livree=True):
        mat = emballer.matieres(RACINE / "design" / "scenes" / "arrivee_matieres.json")
        ou = "/Game/Titans/Oree/Arrivee/"
        self.s["titan"] = [{"nom": n, "maillage": ou + "SM_Oree_Arrivee_" + n, "matiere": m, "cles": [[0, 1., 2., 3., 4., 5., 6.], [90, 7., 8., 9., 10., 11., 12.]]} for n, m in (("Tete", "titan_tete"), ("Yeux", "titan_oeil"), ("MousseMenton", "titan_mousse"))]
        self.s["cacher"] = ["Veille_", "Primordial"]
        self.s["matieres"] |= {k: mat[k] for k in ("titan_tete", "titan_oeil", "titan_mousse")}
        (self.d / "scene.json").write_text(json.dumps(self.s), "utf-8")
        for k in ("titan_tete", "titan_oeil", "titan_mousse") if livree else ():
            for c in mat[k]["images"].values():                     # réglées comme le script d'import des Titans les règle
                genre = c.rsplit("_", 1)[1]
                u.ranger(u.Texture2D(srgb=genre == "BC", compression_settings="TextureCompressionSettings." + {"BC": "TC_BC7", "N": "TC_NORMALMAP"}.get(genre, "TC_MASKS")), c)
        for p in self.s["titan"] if livree else ():
            u.ranger(u.StaticMesh(), p["maillage"])

        def poser(nom, maillage=None):
            a = u.StaticMeshActor() if maillage else u.SkeletalMeshActor()
            a.set_actor_label(nom)
            if maillage:
                a.static_mesh_component.set_static_mesh(u.ranger(u.StaticMesh(), maillage) if maillage not in u.assets else u.assets[maillage])
            u.carte.append(a)
            return a
        u.avant = set(u.assets)
        return {n: poser(n, m) for n, m in (("Veille_Lame", None), ("Primordial_Tete", "/Game/Orea/SM_Vieille_Tete"), ("Etal_2", "/Game/Orea/SM_Etal"), *([("Tete posée par le quai", ou + "SM_Oree_Arrivee_Tete")] if livree else []))}

    def test_orea_entre_en_scene(self):
        u = self.editeur()
        self.avec_orea(u)
        b = self.lancer()
        self.assertEqual((b["erreurs"], b["avertissements"]), ([], []), b.get("trace"))
        q = u.assets[BASE + "/LS_Essai"]
        tete = next(l for l in q.liens if getattr(l, "nom", "") == "OREA_Tete")
        self.assertEqual(tete.objet.static_mesh_component.matieres[0].get_name(), "M_Scene_titan_tete")
        canaux = {c.channel_name: [k[1] for k in c.cles] for c in tete.pistes[0].sections[0].canaux}
        self.assertEqual([canaux["Location." + a] for a in "XYZ"], [[1., 7.], [2., 8.], [7803., 7809.]])
        self.assertEqual([canaux["Rotation." + a] for a in "XYZ"], [[6., 12.], [4., 10.], [5., 11.]], "roulis, tangage, lacet")
        m = u.assets[BASE + "/Matieres/M_Scene_titan_mousse"]
        self.assertEqual((m.p["shading_model"], m.p["two_sided"], m.usages), ("MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE", True, ["MaterialUsage.MATUSAGE_NANITE"]))
        vent = m.sorties["MaterialProperty.MP_WORLD_POSITION_OFFSET"]
        self.assertEqual((vent.prises["Longueur"], vent.prises["Teinte"]), ("A", ""))
        self.assertEqual(m.sorties["MaterialProperty.MP_NORMAL"].liens["Relief"].p["sampler_type"], "MaterialSamplerType.SAMPLERTYPE_NORMAL")

    def test_sans_orea_la_scene_se_monte(self):
        u = self.editeur()
        self.avec_orea(u, livree=False)
        b = self.lancer()
        self.assertEqual((b["erreurs"], b["termine"]), ([], True), b.get("trace"))
        self.assertEqual(sum("Oréa : il manque" in a for a in b["avertissements"]), 3)
        self.assertEqual(sum(a.startswith("matière titan_") for a in b["avertissements"]), 3)
        self.assertNotIn(BASE + "/Matieres/M_Scene_titan_tete", u.assets)

    def test_le_niveau_s_efface_puis_revient(self):
        """Les deux sens possibles de la piste d'Unreal, puis une piste sans effet : la scène garde ce qui efface, et le dit quand rien n'efface."""
        for sens, facon in (({"MovieSceneVisibilityTrack": False}, ["MovieSceneVisibilityTrack", False]), ({"MovieSceneVisibilityTrack": True}, ["MovieSceneVisibilityTrack", True]), ({"MovieSceneBoolTrack": True}, ["MovieSceneBoolTrack", True]), ({}, None)):
            u = self.editeur()
            u.sens_de_la_piste, u.rend = sens, facon != ["MovieSceneBoolTrack", True]
            a = self.avec_orea(u)
            b = self.lancer()
            self.assertEqual(b["erreurs"], [])
            self.assertEqual(b["mesures"]["caches"], {"acteurs": ["Primordial_Tete", "Tete posée par le quai", "Veille_Lame"], "facon": facon})
            self.assertFalse(any(x.p["hidden"] for x in a.values()), "chacun revient, même si la séquence ne le rend pas")
            vus = [l for l in u.assets[BASE + "/LS_Essai"].liens if l.objet in a.values()]
            self.assertEqual(len(vus), 3 if facon else 0)
            self.assertEqual(any("ne sait pas effacer" in x for x in b["avertissements"]), facon is None)
            self.assertEqual(sum("remis à la main" in x for x in b["avertissements"]), 0 if u.rend else 3)

    # ---- les captures
    def tourner(self, u, images=400):
        for _ in range(images):
            for f in list(u.rappels.values()):
                f(.02)

    def test_captures_aux_bons_instants(self):
        u = self.editeur()
        self.lancer()
        m = self.script("capturer_scene")
        m.capturer(str(self.d), [0, 1.5, 2.9], 960)
        self.assertTrue(u.assets[BASE + "/LS_Essai"].ouverte)
        self.tourner(u)
        b = json.loads((Path(self.saved) / "Scenes" / "essai-captures.json").read_text("utf-8"))
        self.assertEqual((b["erreurs"], b["termine"], b["nature"]), ([], True, "captures de l'éditeur"))
        self.assertEqual(u.photos, [(0, 960, 402, True), (45, 960, 402, True), (87, 960, 402, True)])
        self.assertEqual([p["ms_mediane"] for p in b["photos"]], [20.] * 3)
        self.assertEqual((u.rappels, u.verrou, u.assets[BASE + "/LS_Essai"].ouverte), ({}, False, False))

    def test_captures_sans_scene_ou_sans_image(self):
        u = self.editeur()
        m = self.script("capturer_scene")
        self.assertIn("n'est pas montée", m.capturer(str(self.d), [1]).bilan["erreurs"][0])
        self.assertEqual(u.rappels, {})
        self.assertRaises(ValueError, m.capturer, str(self.d), [3.])
        self.lancer()
        u.ecrit, m.PATIENCE = False, 0.
        p = m.capturer(str(self.d), [1])
        self.tourner(u)
        self.assertIn("rien d'écrit", p.bilan["erreurs"][0])
        self.assertEqual((u.rappels, u.assets[BASE + "/LS_Essai"].ouverte), ({}, False))


if __name__ == "__main__":
    unittest.main()
