"""Monte une scène cuite dans Unreal 5.9 : matières, maillages, gestes, sons, puis une séquence prête à jouer.

À lancer dans l'éditeur, hors partie, avec le dossier fait par tools/scenes/emballer.py :

    py "C:/chemin/construire_scene.py" "C:/chemin/paquet" sonde      deux minutes : ce que l'éditeur sait faire, et le sol sous chaque rôle
    py "C:/chemin/construire_scene.py" "C:/chemin/paquet" tout       la scène entière ; relancé, il ne refait que ce qui a changé

Tout va sous /Game/Aelyra/Scenes/<scène>. Aucune carte n'est modifiée ni enregistrée : acteurs, lampes et caméras naissent et
disparaissent avec la séquence. Rien d'autre n'est remplacé ni supprimé. Le bilan s'écrit dans Saved/Scenes/<scène>.json,
étape par étape ; une erreur y est notée telle quelle, et la suite qui en dépend n'est pas lancée.
"""
import array
import hashlib
import itertools
import json
import math
import os
import struct
import sys
import time
import traceback
import zlib

import unreal as u

RACINE = "/Game/Aelyra/Scenes"
MARQUE = "AelyraEmpreinte"
MAGIE = b"AELGST1\n"
VERSION = "3"
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
BILLE = 3.                         # cm, le rayon de ce que l'on laisse tomber pour trouver le sol
TOLERANCE = .5                     # cm, entre un os relu dans Unreal et la place que la cuisson lui donne

# Tout ce que ce script demande à l'éditeur. Vérifié avant de créer quoi que ce soit.
BESOINS = """AssetToolsHelpers.get_asset_tools EditorAssetLibrary.does_asset_exist EditorAssetLibrary.list_assets EditorAssetLibrary.save_loaded_asset
EditorAssetLibrary.set_metadata_tag EditorAssetLibrary.get_metadata_tag EditorAssetLibrary.make_directory AssetImportTask FbxImportUI FbxFactory FBXImportType.FBXIT_SKELETAL_MESH
FBXImportType.FBXIT_STATIC_MESH FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS VertexColorImportOption.REPLACE MaterialEditingLibrary.create_material_expression MaterialEditingLibrary.connect_material_property
MaterialEditingLibrary.connect_material_expressions MaterialEditingLibrary.recompile_material MaterialFactoryNew MaterialExpressionCustom MaterialExpressionVertexColor MaterialExpressionTextureSample
MaterialExpressionScalarParameter MaterialExpressionTextureCoordinate MaterialExpressionWorldPosition WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE MaterialExpressionTime MaterialExpressionDepthFade MaterialExpressionVertexNormalWS
MaterialProperty.MP_NORMAL MaterialProperty.MP_AMBIENT_OCCLUSION MaterialProperty.MP_WORLD_POSITION_OFFSET MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE TextureCompressionSettings.TC_NORMALMAP
TextureCompressionSettings.TC_MASKS TextureCompressionSettings.TC_GRAYSCALE MaterialSamplerType.SAMPLERTYPE_COLOR MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR MaterialSamplerType.SAMPLERTYPE_NORMAL MaterialSamplerType.SAMPLERTYPE_MASKS
BlendMode.BLEND_TRANSLUCENT TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL CustomInput CustomMaterialOutputType.CMOT_FLOAT1 CustomMaterialOutputType.CMOT_FLOAT3 AnimSequenceFactory AnimSequence SkeletalMesh StaticMesh SkeletalMeshActor StaticMeshActor
PointLight CineCameraActor LightUnits.CANDELAS CameraFocusMethod.MANUAL AnimPoseExtensions.get_bone_pose AnimPoseEvaluationOptions AnimPoseSpaces.WORLD AnimationLibrary.add_curve AnimationLibrary.add_float_curve_keys
RawCurveTrackTypes.RCT_FLOAT LevelSequence LevelSequenceFactoryNew LevelSequenceEditorSubsystem LevelSequenceEditorBlueprintLibrary.open_level_sequence LevelSequenceEditorBlueprintLibrary.close_level_sequence
MovieSceneSkeletalAnimationTrack MovieScene3DTransformTrack MovieSceneFloatTrack MovieSceneAudioTrack MovieSceneCameraCutTrack MovieSceneKeyInterpolation.LINEAR MovieSceneKeyInterpolation.CONSTANT
EditorActorSubsystem.get_all_level_actors EditorActorSubsystem UnrealEditorSubsystem LevelEditorSubsystem SystemLibrary.sphere_trace_single SystemLibrary.execute_console_command SystemLibrary.get_console_variable_int_value SoundWave FrameNumber FrameRate Quat""".split()

lib = u.EditorAssetLibrary
bilan = {"termine": False, "etapes": [], "erreurs": [], "avertissements": [], "mesures": {}}


def note(texte):
    bilan["etapes"].append(texte)
    u.log("[scene] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[scene] " + texte)


def regler(o, **valeurs):
    for k, v in valeurs.items():
        o.set_editor_property(k, v)
    return o


def manques():
    """Les noms de BESOINS que cet éditeur n'a pas."""
    r = []
    for nom in BESOINS:
        o = u
        for k in nom.split("."):
            o = getattr(o, k, None)
            if o is None:
                r.append(nom)
                break
    return r


# ---- les gestes
def lire_geste(chemin):
    """Le fichier .gst de cuire.py : (en-tête, fonction qui rend la suite suivante)."""
    with open(chemin, "rb") as f:
        b = f.read()
    if b[:8] != MAGIE:
        raise ValueError(os.path.basename(chemin) + " n'est pas un geste")
    l, = struct.unpack("<I", b[8:12])
    h = json.loads(b[12:12 + l].decode("utf-8"))
    d, n = zlib.decompress(b[12 + l:]), h["images"]
    attendu = n * (8 * len(h["os"]) + 12 * len(h["places"]) + 2 * len(h["echelles"]) + 6 * len(h.get("echelles_xyz", [])) + 2 * len(h["courbes"]))
    if len(d) != attendu:
        raise ValueError(os.path.basename(chemin) + " est incomplet")
    i = [0]

    def suite(code):
        a = array.array(code)
        t = a.itemsize * n
        a.frombytes(d[i[0]:i[0] + t])
        i[0] += t
        return list(itertools.accumulate(a))
    return h, suite


def _rythme(suites, faire):
    """Une valeur par image ; une image qui ne change rien reprend l'objet d'avant."""
    r, avant, o = [], None, None
    for v in zip(*suites):
        if v != avant:
            o, avant = faire(v), v
        r.append(o)
    return r


def _quat(v):
    k = 1. / math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2] + v[3] * v[3])
    return u.Quat(v[0] * k, v[1] * k, v[2] * k, v[3] * k)


def decoder(chemin, repos):
    """{os: (places, rotations, échelles)}, {courbe: valeurs}. repos : {os: place au repos depuis son parent, en cm}."""
    h, suite = lire_geste(chemin)
    n = h["images"]
    rot = {o: _rythme([suite("h") for _ in range(4)], _quat) for o in h["os"]}
    pla = {o: _rythme([suite("i") for _ in range(3)], lambda v: u.Vector(v[0] * .001, v[1] * .001, v[2] * .001)) for o in h["places"]}
    ech = {o: _rythme([suite("h")], lambda v: u.Vector(*[max(v[0] * .0001, .0001)] * 3)) for o in h["echelles"]}
    ech |= {o: _rythme([suite("h") for _ in range(3)], lambda v: u.Vector(*[max(c * .0001, .0001) for c in v])) for o in h.get("echelles_xyz", [])}
    un = u.Vector(1, 1, 1)
    courbes = {c: [v * .0001 for v in suite("h")] for c in h["courbes"]}
    return n, {o: (pla.get(o) or [u.Vector(*repos[o])] * n, rot[o], ech.get(o) or [un] * n) for o in h["os"]}, courbes


def alleger(valeurs, ips, seuil=.002):
    """Les seules clés utiles d'une courbe : là où elle cesse d'être droite."""
    k = [0]
    for i in range(1, len(valeurs) - 1):
        if abs(valeurs[i - 1] + valeurs[i + 1] - 2 * valeurs[i]) > seuil or abs(valeurs[i] - valeurs[k[-1]]) > seuil and abs(valeurs[i + 1] - valeurs[i]) <= seuil / 4:
            k.append(i)
    return [i / ips for i in k + [len(valeurs) - 1]], [valeurs[i] for i in k + [len(valeurs) - 1]]


# ---- le chantier
def echantillon(t):
    """Comment une matière doit lire cette image : Unreal refuse de compiler si les deux ne s'accordent pas."""
    c, k = t.get_editor_property("compression_settings"), u.TextureCompressionSettings
    genre = {k.TC_NORMALMAP: "NORMAL", k.TC_MASKS: "MASKS", k.TC_GRAYSCALE: "GRAYSCALE"}.get(c, "COLOR")
    if genre in ("GRAYSCALE", "COLOR") and not t.get_editor_property("srgb"):
        genre = "LINEAR_" + genre
    return getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + ("VIRTUAL_" if t.get_editor_property("virtual_texture_streaming") else "") + genre)


class Chantier:
    def __init__(self, dossier):
        self.d = os.path.abspath(dossier)
        with open(os.path.join(self.d, "scene.json"), encoding="utf-8") as f:
            self.s = json.load(f)
        if self.s["schema_version"] != 1:
            raise ValueError("ce paquet demande un autre script")
        self.nom = self.s["nom_asset"]
        self.base = f"{RACINE}/{self.nom}"
        self.outils = u.AssetToolsHelpers.get_asset_tools()
        self.matieres, self.corps = {}, {}

    # -- outils
    def fichier(self, f):
        """Chemin d'un fichier du paquet, après contrôle de son empreinte."""
        p = os.path.join(self.d, *f["fichier"].split("/"))
        h = hashlib.sha256()
        with open(p, "rb") as g:
            for b in iter(lambda: g.read(1 << 20), b""):
                h.update(b)
        if h.hexdigest() != f["sha256"]:
            raise ValueError(f["fichier"] + " a changé depuis la fabrication du paquet")
        return p

    def prete(self, chemin, empreinte):
        """L'asset s'il existe déjà avec cette empreinte."""
        if not lib.does_asset_exist(chemin):
            return None
        a = u.load_asset(chemin)
        return a if a and str(lib.get_metadata_tag(a, MARQUE)) == empreinte else None

    def enregistrer(self, a, empreinte):
        lib.set_metadata_tag(a, MARQUE, empreinte)
        if not lib.save_loaded_asset(a, False):
            raise RuntimeError("enregistrement refusé : " + a.get_path_name())

    def squelettes(self):
        """Écrire un geste marque aussi son squelette comme modifié : laissé tel quel, il empêche l'éditeur de se fermer."""
        for a in self.corps.values():
            if isinstance(a, u.SkeletalMesh) and not lib.save_loaded_asset(a.get_editor_property("skeleton"), True):
                averti(a.get_name() + " : squelette non enregistré")

    def nouveau(self, nom, dossier, classe, usine):
        """L'asset de ce nom : celui d'avant, ou un neuf. Un asset d'une autre classe n'est jamais remplacé."""
        chemin = f"{dossier}/{nom}"
        if lib.does_asset_exist(chemin):
            a = u.load_asset(chemin)
            if not isinstance(a, classe):
                raise RuntimeError(chemin + " existe déjà et n'est pas à cette scène")
            return a
        a = self.outils.create_asset(nom, dossier, classe, usine)
        if not a:
            raise RuntimeError("création refusée : " + chemin)
        return a

    def importer(self, chemin, dossier, nom, options=None, usine=None):
        t = regler(u.AssetImportTask(), filename=chemin, destination_path=dossier, destination_name=nom, automated=True, save=False, replace_existing=True, replace_existing_settings=True)
        if options:
            regler(t, options=options, factory=usine)
        self.outils.import_asset_tasks([t])
        a = u.load_asset(f"{dossier}/{nom}") if lib.does_asset_exist(f"{dossier}/{nom}") else None
        if not a:
            raise RuntimeError(f"{nom} : import sans résultat ; le dossier contient {[str(x) for x in lib.list_assets(dossier)][:8]}")
        return a

    # -- 1. images et matières
    def images(self):
        r = {}
        for f in self.s["images_source"]:
            nom = os.path.splitext(os.path.basename(f["fichier"]))[0]
            d = self.base + "/Matieres"
            e = f["sha256"][:16] + VERSION
            a = self.prete(f"{d}/{nom}", e)
            if not a:
                a = self.importer(self.fichier(f), d, nom)
                regler(a, srgb=bool(f.get("couleur", True)))
                self.enregistrer(a, e)
            r[nom] = a
        return r

    def faire_matieres(self):
        ed, mp = u.MaterialEditingLibrary, u.MaterialProperty
        images = self.images()
        for nom, m in self.s["matieres"].items():
            e = hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest()[:16] + VERSION
            d = self.base + "/Matieres"
            a = self.prete(f"{d}/M_Scene_{nom}", e)
            if a:
                self.matieres["S_" + nom] = a
                continue
            textures = {"Image": images[m["image"]]} if m.get("image") else {}
            for n, t in m.get("images", {}).items():     # les images d'un autre fil, déjà dans le projet
                textures[n] = lib.load_asset(t) if lib.does_asset_exist(t) else None
            if None in textures.values():
                averti(f"matière {nom} : il manque " + ", ".join(m["images"][n] for n, t in textures.items() if t is None))
                continue
            a = self.nouveau("M_Scene_" + nom, d, u.Material, u.MaterialFactoryNew())
            ed.delete_all_material_expressions(a)
            regler(a, two_sided=bool(m.get("deux_faces")))
            if m.get("melange"):                         # vapeur, fumée : on voit au travers, et la lumière du lieu les traverse
                regler(a, blend_mode=getattr(u.BlendMode, m["melange"]), translucency_lighting_mode=getattr(u.TranslucencyLightingMode, m["eclairage"]))
            for usage in ("MATUSAGE_NANITE",) if m.get("images") else ("MATUSAGE_SKELETAL_MESH", "MATUSAGE_MORPH_TARGETS"):
                if hasattr(u.MaterialUsage, usage):
                    ed.set_material_usage(a, getattr(u.MaterialUsage, usage))
            if m.get("modele"):
                regler(a, shading_model=getattr(u.MaterialShadingModel, m["modele"]))
            noeud = lambda t, x, y: ed.create_material_expression(a, t, x, y)
            entrees, sortie_de = {"Teinte": noeud(u.MaterialExpressionVertexColor, -900, -200)}, {"Longueur": "A"}
            for i, (n, t) in enumerate(textures.items()):
                entrees[n] = regler(noeud(u.MaterialExpressionTextureSample, -1200, 100 + 260 * i), texture=t, sampler_type=echantillon(t))
            codes = " ".join(m["sorties"].values())
            if "Longueur" in codes:                      # la quatrième couleur des sommets
                entrees["Longueur"] = entrees["Teinte"]
            if "Coin" in codes:
                entrees["Coin"] = noeud(u.MaterialExpressionTextureCoordinate, -900, 200)
            if "Place" in codes:                         # depuis la caméra : de petits nombres, que le nœud Custom accepte tels quels
                entrees["Place"] = regler(noeud(u.MaterialExpressionWorldPosition, -900, 250), world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
            if "Temps" in codes:
                entrees["Temps"] = noeud(u.MaterialExpressionTime, -900, 290)
            if "Normale" in codes:                       # celle du modèle, dans le monde : elle dit si un pli est debout ou couché
                entrees["Normale"] = noeud(u.MaterialExpressionVertexNormalWS, -900, 330)
            for i, (p, v) in enumerate(m.get("reglages", {}).items()):
                entrees[p] = regler(noeud(u.MaterialExpressionScalarParameter, -900, 380 + 90 * i), parameter_name=p, default_value=float(v))
            for i, (sortie, code) in enumerate(m["sorties"].items()):
                k = noeud(u.MaterialExpressionCustom, -420, -200 + 190 * i)
                utiles = [n for n in entrees if n in code]
                pins = [regler(u.CustomInput(), input_name=n) for n in utiles]
                trois = sortie in ("MP_BASE_COLOR", "MP_EMISSIVE_COLOR", "MP_SUBSURFACE_COLOR", "MP_NORMAL", "MP_WORLD_POSITION_OFFSET")
                regler(k, inputs=pins, code=code, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3 if trois else u.CustomMaterialOutputType.CMOT_FLOAT1)
                for n in utiles:
                    if not ed.connect_material_expressions(entrees[n], sortie_de.get(n, ""), k, n):
                        raise RuntimeError(f"{nom} : {n} ne se branche pas")
                if sortie == "MP_OPACITY" and m.get("fondu"):        # elle s'efface avant de toucher une planche ou un visage
                    f = regler(noeud(u.MaterialExpressionDepthFade, -160, -200 + 190 * i), fade_distance_default=float(m["fondu"]))
                    if not ed.connect_material_expressions(k, "", f, "Opacity"):
                        raise RuntimeError(f"{nom} : le fondu ne se branche pas")
                    k = f
                if not ed.connect_material_property(k, "", getattr(mp, sortie)):
                    raise RuntimeError(f"{nom} : {sortie} ne se branche pas")
            ed.recompile_material(a)
            self.enregistrer(a, e)
            self.matieres["S_" + nom] = a
        note(f"{len(self.matieres)} matières")

    # -- 2. maillages
    def options(self, squelette):
        genre = u.FBXImportType.FBXIT_SKELETAL_MESH if squelette else u.FBXImportType.FBXIT_STATIC_MESH
        o = regler(u.FbxImportUI(), import_mesh=True, import_as_skeletal=squelette, import_materials=False, import_textures=False, import_animations=False, create_physics_asset=False, automated_import_should_detect_type=False, mesh_type_to_import=genre, original_import_type=genre)
        d = o.get_editor_property("skeletal_mesh_import_data" if squelette else "static_mesh_import_data")
        regler(d, convert_scene=True, convert_scene_unit=True, normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, vertex_color_import_option=u.VertexColorImportOption.REPLACE)
        if squelette:
            regler(d, import_morph_targets=True, import_meshes_in_bone_hierarchy=True, update_skeleton_reference_pose=False)
        else:
            regler(d, combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, build_nanite=False, transform_vertex_to_absolute=True)
        return o

    def habiller(self, a, squelette):
        cle = "materials" if squelette else "static_materials"
        l = a.get_editor_property(cle)
        sans = []
        for i, m in enumerate(l):
            n = str(m.get_editor_property("material_slot_name"))
            if n not in self.matieres:
                sans.append(n)
            elif squelette:
                regler(m, material_interface=self.matieres[n])
            else:
                a.set_material(i, self.matieres[n])
        if squelette:
            regler(a, materials=l)
        if sans:
            averti(f"{a.get_name()} : matières inconnues {sans}")

    def faire_maillage(self, nom):
        m = self.s["maillages"][nom]
        squelette = bool(m.get("os"))
        prefixe = "SK_Scene_" if squelette else "SM_Scene_"
        d = f"{self.base}/Maillages/{nom}"
        e = hashlib.sha256("".join(f["sha256"] for f in m["fichiers"]).encode()).hexdigest()[:16] + VERSION
        a = self.prete(f"{d}/{prefixe}{nom}", e)
        if not a:
            a = self.importer(self.fichier(m["fichiers"][0]), d, prefixe + nom, self.options(squelette), u.FbxFactory())
            if not isinstance(a, u.SkeletalMesh if squelette else u.StaticMesh):
                raise RuntimeError(f"{nom} : Unreal en a fait {type(a).__name__}")
            if squelette and m.get("marge"):
                regler(a, positive_bounds_extension=u.Vector(*[m["marge"]] * 3), negative_bounds_extension=u.Vector(*[m["marge"]] * 3))
            if squelette and len(m["fichiers"]) > 1:
                self.loin(a, m, nom)
            self.habiller(a, squelette)
            self.enregistrer(a, e)
        self.corps[nom] = a
        return a

    def loin(self, a, m, nom):
        """La version de foule. Sans elle, la scène marche, mais coûte plus cher."""
        try:
            s = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
            for i, f in enumerate(m["fichiers"][1:], 1):
                if s.import_lod(a, i, self.fichier(f)) < 0:
                    raise RuntimeError("refusé")
        except Exception as x:
            averti(f"{nom} : version de loin absente ({x})")

    # -- 3. gestes
    def faire_geste(self, g):
        m = self.s["maillages"][g["maillage"]]
        sk = self.corps.get(g["maillage"]) or self.faire_maillage(g["maillage"])
        d, nom = self.base + "/Gestes", "A_Scene_" + g["id"]
        e = hashlib.sha256((g["sha256"] + m["fichiers"][0]["sha256"]).encode()).hexdigest()[:16] + VERSION
        a = self.prete(f"{d}/{nom}", e)
        if a:
            return a
        place = {o[0]: o[2] for o in m["os"]}
        repos = {o[0]: [x - y for x, y in zip(o[2], place[o[1]])] if o[1] else [0., 0., 0.] for o in m["os"]}
        n, pistes, courbes = decoder(self.fichier(g), repos)
        ips = self.s["ips"]
        f = regler(u.AnimSequenceFactory(), target_skeleton=sk.get_editor_property("skeleton"), preview_skeletal_mesh=sk)
        a = self.nouveau(nom, d, u.AnimSequence, f)
        c, modele = a.controller, a.data_model_interface
        c.open_bracket("Scène " + nom, False)
        try:
            c.set_frame_rate(u.FrameRate(numerator=ips, denominator=1), False)
            c.set_number_of_frames(u.FrameNumber(value=n - 1), False)
            for o, (p, q, s) in pistes.items():
                if not modele.is_valid_bone_track_name(o) and not c.add_bone_curve(o, False):
                    raise RuntimeError(f"{nom} : pas de piste pour {o}")
                if not c.set_bone_track_keys(o, p, q, s, False):
                    raise RuntimeError(f"{nom} : clés refusées pour {o}")
        finally:
            c.close_bracket(False)
        for k, v in courbes.items():
            try:
                if not u.AnimationLibrary.does_curve_exist(a, k, u.RawCurveTrackTypes.RCT_FLOAT):
                    u.AnimationLibrary.add_curve(a, k, u.RawCurveTrackTypes.RCT_FLOAT, False)
                u.AnimationLibrary.add_float_curve_keys(a, k, *alleger(v, ips))
            except Exception as x:
                averti(f"{nom} : expression {k} absente ({x})")
        if abs(a.get_play_length() - (n - 1) / ips) > .01:
            raise RuntimeError(f"{nom} dure {a.get_play_length()} s au lieu de {(n - 1) / ips}")
        self.enregistrer(a, e)
        return a

    def temoins(self, g, a):
        """Quelques os, relus dans Unreal, contre la place que la cuisson leur donne."""
        pire = 0.
        for t, o, x in g.get("temoins", []):
            p = u.AnimPoseExtensions.get_bone_pose(a.get_anim_pose_at_time(t, u.AnimPoseEvaluationOptions()), o, u.AnimPoseSpaces.WORLD).translation
            pire = max(pire, math.dist((p.x, p.y, p.z), x))
        if pire > TOLERANCE:
            raise RuntimeError(f"{g['id']} : un os est à {pire:.2f} cm de sa place")
        return pire

    # -- 4. sons
    def faire_sons(self):
        r = []
        for s in self.s["sons"]:
            nom = os.path.splitext(os.path.basename(s["fichier"]))[0]
            d, e = self.base + "/Sons", s["sha256"][:16] + VERSION
            a = self.prete(f"{d}/{nom}", e)
            if not a:
                a = self.importer(self.fichier(s), d, nom)
                if not isinstance(a, u.SoundWave):
                    raise RuntimeError(nom + " n'est pas devenu un son")
                x = s.get("submix")
                if x and lib.does_asset_exist(x):
                    regler(a, sound_submix_object=u.load_asset(x))
                elif x:
                    averti(f"{nom} : {x} absent, le son sort au mixage général")
                self.enregistrer(a, e)
            r.append((s, a))
        return r

    # -- 5. la séquence
    def faire_sequence(self, sons, gestes=None, cameras=None):
        s, n = self.s, self.s["images"]
        nom = "LS_" + self.nom
        q = self.nouveau(nom, self.base, u.LevelSequence, u.LevelSequenceFactoryNew())
        ed = u.LevelSequenceEditorBlueprintLibrary
        q.set_display_rate(u.FrameRate(numerator=s["ips"], denominator=1))
        q.set_playback_start(0)
        q.set_playback_end(n)
        if not ed.open_level_sequence(q):
            raise RuntimeError("la séquence ne s'ouvre pas")
        m = Monteur(q, s)
        try:
            vider(q)
            m.cacher(s.get("cacher", []), {p["maillage"] for p in s.get("titan", [])})
            for g, a in gestes or []:
                m.figurant(g, self.corps[g["maillage"]], a)
            for k, v in self.corps.items():
                if isinstance(v, u.StaticMesh):
                    m.decor(k, v)
            for l in s["lumieres"]:
                m.lampe(l)
            for p in s.get("titan", []):
                m.titan(p, self.matieres)
            m.plans(s["cameras"] if cameras is None else cameras)
            for x, a in sons:
                m.son(x, a)
            bilan["mesures"]["sequence"] = {"objets": len(q.get_bindings()), "attendus": len(m.siens), "liens_retires": m.retires, "cles": m.cles, "focale_animee": m.focale}
            if len(q.get_bindings()) != len(m.siens):
                raise RuntimeError(f"{len(q.get_bindings())} objets dans la séquence au lieu de {len(m.siens)}")
        finally:
            ed.close_level_sequence()
            m.rendre()
        self.enregistrer(q, s["empreinte"][:16] + VERSION)
        note(f"séquence {nom} : {bilan['mesures']['sequence']}")
        return q


def vider(q):
    """Relancé, le script refait la séquence à neuf : elle n'est qu'un montage."""
    for b in list(q.get_bindings()):
        b.remove()
    for t in list(q.get_tracks() if hasattr(q, "get_tracks") else q.get_master_tracks()):
        q.remove_track(t) if hasattr(q, "remove_track") else q.remove_master_track(t)


class Monteur:
    """Pose acteurs, lampes, caméras et sons sur une séquence ouverte."""

    def __init__(self, q, s):
        self.q, self.s, self.cles, self.focale, self.siens, self.retires, self.caches = q, s, 0, True, [], 0, []
        self.acteurs = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.sous = u.get_editor_subsystem(u.LevelSequenceEditorSubsystem)
        self.unite = getattr(u, "MovieSceneTimeUnit", None) or u.SequenceTimeUnit
        self.o = s["origine"]

    def naitre(self, classe, nom, preparer):
        """Un acteur qui n'existe que dans la séquence. Le modèle posé un instant dans la carte en est retiré aussitôt."""
        a = self.acteurs.spawn_actor_from_class(classe, u.Vector(*self.o), u.Rotator(roll=0, pitch=0, yaw=0))
        if not a:
            raise RuntimeError("naissance refusée : " + nom)
        try:
            a.set_actor_label(nom)
            comp = preparer(a)
            b = self.sous.add_spawnable_from_instance(self.q, a) if hasattr(self.sous, "add_spawnable_from_instance") else self.q.add_spawnable_from_instance(a)
            if isinstance(b, (list, tuple)):
                b = b[0]
            if not b:
                raise RuntimeError("la séquence refuse " + nom)
            b.set_display_name(nom)
            self.siens.append(b)
            c = None
            if comp:
                try:
                    c = self.q.add_possessable(comp)
                    c.set_parent(b)
                    self.siens.append(c)
                except Exception as x:
                    averti(f"{nom} : réglages non animés ({x})")
            self.egares()
            return b, c
        finally:
            self.acteurs.destroy_actor(a)

    def egares(self):
        """Lier un composant peut créer, en plus, un lien vers le modèle posé dans la carte : il n'y est plus, le lien s'en va aussi."""
        for b in list(self.q.get_bindings()):
            if b not in self.siens:
                b.remove()
                self.retires += 1

    def piste(self, b, classe, de, a):
        x = b.add_track(classe).add_section()
        x.set_range(de, a)
        return x

    def poser(self, canal, cles, pas=False):
        i = u.MovieSceneKeyInterpolation.CONSTANT if pas else u.MovieSceneKeyInterpolation.LINEAR
        avant = None
        for k, (f, v) in enumerate(cles):
            if 0 < k < len(cles) - 1 and v == avant == cles[k + 1][1]:
                continue
            canal.add_key(u.FrameNumber(int(f)), float(v), 0., self.unite.DISPLAY_RATE, i)
            self.cles += 1
            avant = v

    def place(self, b, de, a, cles=None):
        """Place et sens. cles : [[image, x, y, z(, tangage, lacet(, roulis))], …] en cm et degrés depuis l'origine de la scène ; rien : immobile à l'origine."""
        s = self.piste(b, u.MovieScene3DTransformTrack, de, a)
        c = {str(x.channel_name if hasattr(x, "channel_name") else x.get_name()): x for x in s.get_all_channels()}
        for i, axe in enumerate("XYZ"):
            l = c["Location." + axe]
            if cles:
                self.poser(l, [(k[0], k[1 + i] + self.o[i]) for k in cles])
            else:
                l.set_default(float(self.o[i]))
            c["Scale." + axe].set_default(1.)
            r = c["Rotation." + axe]
            q = 4 + (i - 1) % 3                               # X porte le roulis, Y le tangage, Z le lacet
            if cles and len(cles[0]) > q:
                self.poser(r, [(k[0], k[q]) for k in cles])
            else:
                r.set_default(0.)

    def reel(self, c, nom, chemin, de, a, cles):
        """Une propriété animée d'un composant."""
        if c is None:
            self.focale = False
            return
        t = c.add_track(u.MovieSceneFloatTrack)
        t.set_property_name_and_path(nom, chemin)
        s = t.add_section()
        s.set_range(de, a)
        self.poser(s.get_all_channels()[0], cles)

    def figurant(self, g, maillage, anim):
        def preparer(a):
            c = a.skeletal_mesh_component
            (c.set_skeletal_mesh_asset if hasattr(c, "set_skeletal_mesh_asset") else c.set_skinned_asset_and_update)(maillage)
            regler(c, bounds_scale=float(self.s["maillages"][g["maillage"]].get("bornes", 1.5)), cast_shadow=bool(g.get("ombre", True)))
            a.set_actor_enable_collision(False)
        b, _ = self.naitre(u.SkeletalMeshActor, g["id"], preparer)
        n = self.s["images"]
        s = self.piste(b, u.MovieSceneSkeletalAnimationTrack, 0, n)
        p = s.get_editor_property("params")
        regler(s, params=regler(p, animation=anim))
        self.place(b, 0, n)

    def decor(self, nom, maillage):
        def preparer(a):
            regler(a.static_mesh_component, mobility=u.ComponentMobility.MOVABLE)
            a.static_mesh_component.set_static_mesh(maillage)
            a.set_actor_enable_collision(False)
        b, _ = self.naitre(u.StaticMeshActor, nom, preparer)
        self.place(b, 0, self.s["images"])

    def titan(self, p, matieres):
        """Une pièce d'Oréa, livrée par un autre fil : absente, la scène se monte quand même, et le rapport le dit."""
        if not lib.does_asset_exist(p["maillage"]):
            return averti("Oréa : il manque " + p["maillage"])
        m = lib.load_asset(p["maillage"])

        def preparer(a):
            c = a.static_mesh_component
            regler(c, mobility=u.ComponentMobility.MOVABLE)
            c.set_static_mesh(m)
            if "S_" + p["matiere"] in matieres:
                c.set_material(0, matieres["S_" + p["matiere"]])
            a.set_actor_enable_collision(False)
        b, _ = self.naitre(u.StaticMeshActor, "OREA_" + p["nom"], preparer)
        self.place(b, 0, self.s["images"], p["cles"])

    def cacher(self, noms, pieces=()):
        """Ce que le niveau porte déjà et que la scène remplace s'efface le temps de la scène, puis revient. Les notices d'Epic ne disent pas
        si cette piste compte ce qui se voit ou ce qui se cache : chaque écriture est essayée, et l'on garde celle qui efface pour de bon."""
        def remplace(a):
            c = getattr(a, "static_mesh_component", None)
            m = c.get_editor_property("static_mesh") if c else None
            return a.get_actor_label().startswith(tuple(noms)) or bool(m) and m.get_path_name().split(".")[0] in pieces
        self.caches = [a for a in self.acteurs.get_all_level_actors() if (noms or pieces) and remplace(a) and not a.get_editor_property("hidden")]
        faits, ed = bilan["mesures"].setdefault("caches", {"acteurs": sorted(a.get_actor_label() for a in self.caches), "facon": None}), u.LevelSequenceEditorBlueprintLibrary
        for piste, valeur in (("MovieSceneVisibilityTrack", False), ("MovieSceneVisibilityTrack", True), ("MovieSceneBoolTrack", True)) if self.caches else ():
            liens = [self.effacer(a, getattr(u, piste), valeur) for a in self.caches]
            ed.set_current_time(self.s["images"] // 2)
            ed.force_update()
            if all(a.get_editor_property("hidden") for a in self.caches):
                faits["facon"] = [piste, valeur]
                return self.siens.extend(liens)
            for b in liens:
                b.remove()
        if self.caches:
            averti("la scène ne sait pas effacer : " + ", ".join(faits["acteurs"]))

    def effacer(self, a, classe, valeur):
        b = self.q.add_possessable(a)
        t = b.add_track(classe)
        t.set_property_name_and_path("bHidden", "bHidden")
        s = t.add_section()
        s.set_range(0, self.s["images"])
        s.get_all_channels()[0].set_default(valeur)
        return b

    def rendre(self):
        """La séquence fermée, chaque acteur du niveau doit se retrouver comme avant."""
        for a in self.caches:
            if a.get_editor_property("hidden"):
                a.set_actor_hidden_in_game(False)
                a.set_is_temporarily_hidden_in_editor(False)
                averti(a.get_actor_label() + " ne revenait pas : remis à la main")

    def lampe(self, l):
        def preparer(a):
            c = a.point_light_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            regler(c, intensity_units=u.LightUnits.CANDELAS, intensity=float(l["candelas"]), light_color=u.Color(r=int(255 * l["couleur"][0]), g=int(255 * l["couleur"][1]), b=int(255 * l["couleur"][2]), a=255),
                   attenuation_radius=float(l["portee"]), source_radius=float(l["source"]), cast_shadows=bool(l["ombres"]))
            return c if l.get("force") else None
        b, c = self.naitre(u.PointLight, "L_" + l["id"], preparer)
        n = self.s["images"]
        self.place(b, 0, n, l["cles"])
        if l.get("force"):
            self.reel(c, "Intensity", "Intensity", 0, n, [(k, v * l["candelas"]) for k, v in l["force"]])

    def plans(self, cameras):
        t = (self.q.add_track if hasattr(self.q, "add_track") else self.q.add_master_track)(u.MovieSceneCameraCutTrack)
        for p in cameras:
            k = p["cles"]                                   # [x, y, z, tangage, lacet, focale, mise au point]

            def preparer(a):
                c = a.get_cine_camera_component()
                f = c.get_editor_property("filmback")
                regler(c, filmback=regler(f, sensor_width=self.s["capteur"][0], sensor_height=self.s["capteur"][1]), current_focal_length=k[0][5], current_aperture=float(p["ouverture"]), constrain_aspect_ratio=True)
                f = c.get_editor_property("focus_settings")
                regler(c, focus_settings=regler(f, focus_method=u.CameraFocusMethod.MANUAL, manual_focus_distance=k[len(k) // 2][6]))
                return c
            b, c = self.naitre(u.CineCameraActor, "CAM_" + p["id"], preparer)
            de, a = p["de"], p["a"]
            self.place(b, de, a, [[de + i, *v[:5]] for i, v in enumerate(k)])
            if max(v[5] for v in k) - min(v[5] for v in k) > .05:
                self.reel(c, "CurrentFocalLength", "CurrentFocalLength", de, a, [(de + i, v[5]) for i, v in enumerate(k)])
            self.reel(c, "ManualFocusDistance", "FocusSettings.ManualFocusDistance", de, a, [(de + i, v[6]) for i, v in enumerate(k)])
            s = t.add_section()
            s.set_range(de, a)
            s.set_camera_binding_id(self.q.get_binding_id(b))

    def son(self, x, a):
        t = (self.q.add_track if hasattr(self.q, "add_track") else self.q.add_master_track)(u.MovieSceneAudioTrack)
        s = t.add_section()
        s.set_sound(a)
        s.set_range(0, self.s["images"])


# ---- ce que l'on peut demander
def sol(s):
    """Ce qu'il y a sous chaque rôle, dans la carte ouverte : hauteur du sol, et ce qui occupe déjà la place. Une bille de 3 cm passe
    sur les joints des pavés, où un rayon tomberait."""
    w = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    r, o = [], s["origine"]
    for nom, x, y in s["marques"]:
        a, b = u.Vector(x + o[0], y + o[1], o[2] + 190), u.Vector(x + o[0], y + o[1], o[2] - 300)
        h = u.SystemLibrary.sphere_trace_single(w, a, b, BILLE, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True)
        if not h:
            r.append([nom, None, None])
            continue
        t = h.to_tuple()
        p = next((v for v in t if isinstance(v, u.Vector)), None)
        q = next((v.get_actor_label() for v in t if isinstance(v, u.Actor)), None)
        r.append([nom, round(p.z - BILLE - o[2], 1) if p else None, q])
    bilan["mesures"]["sol"] = r
    hors = [q for q in r if q[1] is None or abs(q[1]) > 3]
    note(f"sol : {len(r) - len(hors)} marques au niveau des planches, {len(hors)} à revoir")


def construire(dossier, mode="tout"):
    debut = time.time()
    c = Chantier(dossier)
    s = c.s
    sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Scenes")
    os.makedirs(sortie, exist_ok=True)
    bilan.update(scene=s["scene"], mode=mode, empreinte=s["empreinte"], moteur=u.SystemLibrary.get_engine_version())

    def ecrire():
        bilan["duree_s"] = round(time.time() - debut, 1)
        with open(os.path.join(sortie, f"{s['scene']}-{mode}.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)
    avant = 0
    try:
        if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError("arrêter la partie d'abord")
        m = manques()
        if m:
            raise RuntimeError("cet éditeur n'a pas : " + ", ".join(m))
        avant = u.SystemLibrary.get_console_variable_int_value(INTERCHANGE)
        u.SystemLibrary.execute_console_command(None, INTERCHANGE + " 0")
        for d in ("", "/Matieres", "/Maillages", "/Gestes", "/Sons"):
            lib.make_directory(c.base + d)
        if s.get("marques"):
            sol(s)
        ecrire()
        c.faire_matieres()
        ecrire()
        gestes = [g for g in s["gestes"] if mode == "tout" or g["id"] in s["sonde"]]
        maillages = list(s["maillages"]) if mode == "tout" else list(dict.fromkeys(g["maillage"] for g in gestes))
        for i, nom in enumerate(maillages):
            c.faire_maillage(nom)
            if i % 8 == 7:
                ecrire()
        note(f"{len(maillages)} maillages")
        faits, pire = [], 0.
        for i, g in enumerate(gestes):
            a = c.faire_geste(g)
            pire = max(pire, c.temoins(g, a))
            faits.append((g, a))
            if i % 8 == 7:
                ecrire()
        bilan["mesures"]["os_cm"] = round(pire, 3)
        note(f"{len(faits)} gestes, os à moins de {pire:.2f} cm de leur place")
        ecrire()
        sons = c.faire_sons() if mode == "tout" else []
        c.faire_sequence(sons, faits, s["cameras"] if mode == "tout" else s["cameras"][:2])
        bilan["termine"] = True
    except Exception as x:
        bilan["erreurs"].append(f"{type(x).__name__} : {x}")
        bilan["trace"] = traceback.format_exc()
        u.log_error("[scene] " + bilan["trace"])
    finally:
        c.squelettes()
        if avant:                                           # l'éditeur retrouve le réglage d'import qu'il avait
            u.SystemLibrary.execute_console_command(None, f"{INTERCHANGE} {avant}")
    ecrire()
    return bilan


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("il manque le dossier du paquet")
    construire(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "sonde")
