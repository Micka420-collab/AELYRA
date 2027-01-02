"""Un faux éditeur Unreal, strict : il refuse une propriété inconnue, un mauvais type ou un asset absent.

Il ne prouve pas que la scène marche dans Unreal. Il prouve que le script va jusqu'au bout, ne touche qu'à son dossier,
pose chaque os où la cuisson le demande, et s'arrête proprement quand quelque chose manque.
Les noms et les propriétés viennent de la documentation Python d'Unreal 5.9.
"""
import math
import sys
import types


class Erreur(Exception):
    pass


class Objet:
    PROPRIETES = {}

    def __init__(self, *_, **k):
        self.p = {n: (v() if callable(v) else v) for n, v in self._toutes().items()}
        for n, v in k.items():
            self.set_editor_property(n, v)

    @classmethod
    def _toutes(cls):
        d = {}
        for c in reversed(cls.__mro__):
            d.update(getattr(c, "PROPRIETES", {}))
        return d

    def set_editor_property(self, n, v):
        if n not in self.p:
            raise Erreur(f"{type(self).__name__} n'a pas de propriété {n}")
        self.p[n] = v

    def get_editor_property(self, n):
        if n not in self.p:
            raise Erreur(f"{type(self).__name__} n'a pas de propriété {n}")
        return self.p[n]


def classe(nom, parent=Objet, **p):
    return type(nom, (parent,), {"PROPRIETES": p})


def enumeration(nom, *valeurs):
    return type(nom, (), {v: f"{nom}.{v}" for v in valeurs})


class Vector:
    def __init__(self, x=0., y=0., z=0.):
        self.x, self.y, self.z = float(x), float(y), float(z)


class Rotator:
    def __init__(self, roll=0., pitch=0., yaw=0.):
        self.roll, self.pitch, self.yaw = roll, pitch, yaw


class Quat:
    def __init__(self, x=0., y=0., z=0., w=1.):
        if abs(math.sqrt(x * x + y * y + z * z + w * w) - 1) > 1e-3:
            raise Erreur("quaternion non normé")
        self.x, self.y, self.z, self.w = x, y, z, w

    def tourne(self, v):
        x, y, z, w = self.x, self.y, self.z, self.w
        t = (2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0]))
        return (v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0])

    def fois(self, b):
        return Quat(self.w * b.x + self.x * b.w + self.y * b.z - self.z * b.y, self.w * b.y - self.x * b.z + self.y * b.w + self.z * b.x, self.w * b.z + self.x * b.y - self.y * b.x + self.z * b.w, self.w * b.w - self.x * b.x - self.y * b.y - self.z * b.z)


class Color:
    def __init__(self, b=0, g=0, r=0, a=0):
        for v in (b, g, r, a):
            if not isinstance(v, int) or not 0 <= v <= 255:
                raise Erreur("couleur hors de 0–255")


class FrameNumber:
    def __init__(self, value=0):
        if not isinstance(value, int):
            raise Erreur("une image est un entier")
        self.value = value


class FrameRate:
    def __init__(self, numerator=60000, denominator=1):
        self.numerator, self.denominator = numerator, denominator


def monter(fbx, sans=()):
    """Installe le faux module. fbx : {nom de fichier: {"os", "matieres"}}. sans : noms retirés, pour essayer les refus."""
    u = types.ModuleType("unreal")
    u.assets, u.journal, u.touches, u.vivants, u.fautes = {}, [], [], [], []
    u.Vector, u.Rotator, u.Quat, u.Color, u.FrameNumber, u.FrameRate = Vector, Rotator, Quat, Color, FrameNumber, FrameRate
    u.log = u.log_warning = u.log_error = u.journal.append

    class Asset(Objet):
        PROPRIETES = {}
        chemin, sali = None, True

        def get_name(self):
            return self.chemin.rsplit("/", 1)[1]

        def get_path_name(self):
            return self.chemin + "." + self.get_name()
    u.Object = Asset
    emplacement = lambda nom: classe("SkeletalMaterial", material_slot_name=nom, material_interface=None)()
    u.Skeleton = classe("Skeleton", Asset)
    u.SkeletalMesh = classe("SkeletalMesh", Asset, materials=list, skeleton=None, positive_bounds_extension=None, negative_bounds_extension=None)
    u.Material = classe("Material", Asset, two_sided=False, shading_model="MSM_DEFAULT_LIT", blend_mode="BlendMode.BLEND_OPAQUE", translucency_lighting_mode="TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL")
    u.Texture2D = classe("Texture2D", Asset, srgb=True, compression_settings="TextureCompressionSettings.TC_DEFAULT", virtual_texture_streaming=False)
    u.TextureCompressionSettings = enumeration("TextureCompressionSettings", *("TC_" + n for n in "ALPHA BC7 DEFAULT DISPLACEMENTMAP DISTANCE_FIELD_FONT EDITOR_ICON GRAYSCALE HALF_FLOAT HDR HDR_COMPRESSED HDR_F32 MASKS NORMALMAP SINGLE_FLOAT VECTOR_DISPLACEMENTMAP".split()))
    u.SoundWave = classe("SoundWave", Asset, sound_submix_object=None)
    u.SoundSubmix = classe("SoundSubmix", Asset)

    class StaticMesh(Asset):
        PROPRIETES = {"static_materials": list}

        def set_material(self, i, m):
            self.p["static_materials"][i].set_editor_property("material_interface", m)
    u.StaticMesh = StaticMesh

    # ---- assets
    class Bibliotheque:
        @staticmethod
        def does_asset_exist(c):
            return c in u.assets

        @staticmethod
        def list_assets(d, recursive=True, include_folder=False):
            return [f"{c}.{c.rsplit('/', 1)[1]}" for c in u.assets if c.startswith(d + "/")]

        @staticmethod
        def save_loaded_asset(a, only_if_is_dirty=True):
            if not isinstance(a, Asset):
                raise Erreur("ce n'est pas un asset")
            if a.sali or not only_if_is_dirty:
                u.touches.append(a.chemin)
            a.sali = False
            return True

        @staticmethod
        def set_metadata_tag(a, k, v):
            a.__dict__.setdefault("marques", {})[k] = v

        @staticmethod
        def get_metadata_tag(a, k):
            return a.__dict__.get("marques", {}).get(k, "")

        @staticmethod
        def make_directory(d):
            return True
        @staticmethod
        def load_asset(c):
            return u.assets.get(c.split(".")[0])
    u.EditorAssetLibrary = Bibliotheque
    u.load_asset = Bibliotheque.load_asset

    def ranger(a, chemin):
        a.chemin = chemin
        u.assets[chemin] = a
        return a
    u.ranger = ranger
    u.FBXImportType = enumeration("FBXImportType", "FBXIT_SKELETAL_MESH", "FBXIT_STATIC_MESH", "FBXIT_ANIMATION")
    u.FBXNormalImportMethod = enumeration("FBXNormalImportMethod", "FBXNIM_COMPUTE_NORMALS", "FBXNIM_IMPORT_NORMALS", "FBXNIM_IMPORT_NORMALS_AND_TANGENTS")
    u.VertexColorImportOption = enumeration("VertexColorImportOption", "REPLACE", "IGNORE", "OVERRIDE")
    commun = dict(convert_scene=True, convert_scene_unit=False, force_front_x_axis=False, normal_import_method=None, vertex_color_import_option=None, import_uniform_scale=1.)
    Sq = classe("FbxSkeletalMeshImportData", **commun, import_morph_targets=False, import_meshes_in_bone_hierarchy=True, update_skeleton_reference_pose=False, use_t0_as_ref_pose=False, preserve_smoothing_groups=True)
    St = classe("FbxStaticMeshImportData", **commun, combine_meshes=False, auto_generate_collision=True, generate_lightmap_u_vs=True, build_nanite=False, transform_vertex_to_absolute=True)
    u.FbxImportUI = classe("FbxImportUI", import_mesh=True, import_as_skeletal=False, import_materials=True, import_textures=True, import_animations=True, create_physics_asset=True, automated_import_should_detect_type=True, mesh_type_to_import=None, original_import_type=None, skeleton=None, skeletal_mesh_import_data=Sq, static_mesh_import_data=St)
    u.FbxFactory = classe("FbxFactory")
    u.AssetImportTask = classe("AssetImportTask", filename="", destination_path="", destination_name="", automated=False, save=False, replace_existing=False, replace_existing_settings=False, options=None, factory=None, imported_object_paths=list)
    u.console = []

    class Outils:
        def create_asset(self, nom, dossier, cl, usine):
            if f"{dossier}/{nom}" in u.assets:
                return None
            a = ranger(cl(), f"{dossier}/{nom}")
            if isinstance(a, u.AnimSequence):
                a.squelette = usine.get_editor_property("target_skeleton")
                if not isinstance(a.squelette, u.Skeleton):
                    raise Erreur("geste sans squelette")
            return a

        def import_asset_tasks(self, taches):
            for t in taches:
                f, c = t.p["filename"], f"{t.p['destination_path']}/{t.p['destination_name']}"
                open(f, "rb").close()
                nom = f.replace("\\", "/").rsplit("/", 1)[1]
                if nom.endswith(".fbx"):
                    if u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX"):
                        raise Erreur("Interchange n'a pas été mis de côté")
                    o = t.p["options"]
                    d = fbx[nom]
                    sq = bool(o.p["import_as_skeletal"])
                    if sq != bool(d.get("os")) or (o.p["mesh_type_to_import"] == "FBXImportType.FBXIT_SKELETAL_MESH") != sq:
                        continue
                    a = u.assets.get(c) or ranger((u.SkeletalMesh if sq else u.StaticMesh)(), c)
                    a.sali = True
                    if sq:
                        a.p["skeleton"] = u.assets.get(c + "_Skeleton") or ranger(u.Skeleton(), c + "_Skeleton")
                        a.p["skeleton"].os = d["os"]
                    a.p["materials" if sq else "static_materials"] = [emplacement(m) for m in d["matieres"]]
                elif nom.endswith(".png"):
                    u.assets.get(c) or ranger(u.Texture2D(), c)
                elif nom.endswith(".wav"):
                    u.assets.get(c) or ranger(u.SoundWave(), c)
    u.AssetToolsHelpers = type("AssetToolsHelpers", (), {"get_asset_tools": staticmethod(Outils)})

    # ---- matières
    u.MaterialFactoryNew, u.LevelSequenceFactoryNew = classe("MaterialFactoryNew"), classe("LevelSequenceFactoryNew")
    u.MaterialProperty = enumeration("MaterialProperty", "MP_BASE_COLOR", "MP_EMISSIVE_COLOR", "MP_ROUGHNESS", "MP_SPECULAR", "MP_METALLIC", "MP_SUBSURFACE_COLOR", "MP_NORMAL", "MP_OPACITY", "MP_AMBIENT_OCCLUSION", "MP_WORLD_POSITION_OFFSET")
    u.MaterialUsage = enumeration("MaterialUsage", "MATUSAGE_SKELETAL_MESH", "MATUSAGE_MORPH_TARGETS", "MATUSAGE_NANITE")
    u.MaterialShadingModel = enumeration("MaterialShadingModel", "MSM_DEFAULT_LIT", "MSM_SUBSURFACE_PROFILE", "MSM_SUBSURFACE", "MSM_TWO_SIDED_FOLIAGE", "MSM_CLOTH")
    u.MaterialSamplerType = enumeration("MaterialSamplerType", *(f"SAMPLERTYPE_{v}{n}" for v in ("", "VIRTUAL_") for n in ("ALPHA", "COLOR", "GRAYSCALE", "LINEAR_COLOR", "LINEAR_GRAYSCALE", "MASKS", "NORMAL")))
    u.CustomMaterialOutputType = enumeration("CustomMaterialOutputType", "CMOT_FLOAT1", "CMOT_FLOAT2", "CMOT_FLOAT3", "CMOT_FLOAT4")
    u.CustomInput = classe("CustomInput", input_name="")
    u.MaterialExpressionVertexColor = classe("MaterialExpressionVertexColor")
    u.BlendMode = enumeration("BlendMode", "BLEND_OPAQUE", "BLEND_MASKED", "BLEND_TRANSLUCENT", "BLEND_ADDITIVE")
    u.TranslucencyLightingMode = enumeration("TranslucencyLightingMode", "TLM_SURFACE", "TLM_SURFACE_PER_PIXEL_LIGHTING", "TLM_VOLUMETRIC_DIRECTIONAL", "TLM_VOLUMETRIC_NON_DIRECTIONAL", "TLM_VOLUMETRIC_PER_VERTEX_DIRECTIONAL", "TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL")
    u.WorldPositionIncludedOffsets = enumeration("WorldPositionIncludedOffsets", "WPT_DEFAULT", "WPT_EXCLUDE_ALL_SHADER_OFFSETS", "WPT_CAMERA_RELATIVE", "WPT_CAMERA_RELATIVE_NO_OFFSETS")
    u.MaterialExpressionTextureCoordinate = classe("MaterialExpressionTextureCoordinate", coordinate_index=0, u_tiling=1., v_tiling=1.)
    u.MaterialExpressionWorldPosition = classe("MaterialExpressionWorldPosition", world_position_shader_offset="WorldPositionIncludedOffsets.WPT_DEFAULT")
    u.MaterialExpressionTime = classe("MaterialExpressionTime", ignore_pause=False, override_period=False, period=0.)
    u.MaterialExpressionVertexNormalWS = classe("MaterialExpressionVertexNormalWS")
    u.MaterialExpressionDepthFade = classe("MaterialExpressionDepthFade", fade_distance_default=100., opacity_default=1.)
    u.MaterialExpressionScalarParameter = classe("MaterialExpressionScalarParameter", parameter_name="", default_value=0.)
    u.MaterialExpressionTextureSample = classe("MaterialExpressionTextureSample", texture=None, sampler_type="MaterialSamplerType.SAMPLERTYPE_COLOR")
    u.MaterialExpressionCustom = classe("MaterialExpressionCustom", code="", inputs=list, output_type="", description="")

    class Matieres:
        @staticmethod
        def delete_all_material_expressions(m):
            m.noeuds, m.sorties = [], {}

        @staticmethod
        def set_material_usage(m, usage):
            m.__dict__.setdefault("usages", []).append(usage)
            return True

        @staticmethod
        def create_material_expression(m, t, x=0, y=0):
            n = t()
            m.noeuds.append(n)
            return n

        @staticmethod
        def connect_material_expressions(a, sortie, b, entree):
            if entree not in ([i.p["input_name"] for i in b.p["inputs"]] if isinstance(b, u.MaterialExpressionCustom) else ["Opacity", "FadeDistance"] if isinstance(b, u.MaterialExpressionDepthFade) else []):
                return False
            if sortie not in (("", "R", "G", "B", "A") if isinstance(a, (u.MaterialExpressionVertexColor, u.MaterialExpressionTextureSample)) else ("",)):
                return False
            b.__dict__.setdefault("liens", {})[entree] = a
            b.__dict__.setdefault("prises", {})[entree] = sortie
            return True

        @staticmethod
        def connect_material_property(a, sortie, p):
            for m in u.assets.values():
                if isinstance(m, u.Material) and a in getattr(m, "noeuds", []):
                    if p == "MaterialProperty.MP_OPACITY" and m.p["blend_mode"] != "BlendMode.BLEND_TRANSLUCENT":
                        raise Erreur("une matière opaque n'a pas d'opacité")
                    if isinstance(a, u.MaterialExpressionCustom) and (a.p["output_type"] == "CustomMaterialOutputType.CMOT_FLOAT3") != (p.rsplit("MP_", 1)[1] in ("BASE_COLOR", "EMISSIVE_COLOR", "SUBSURFACE_COLOR", "NORMAL", "WORLD_POSITION_OFFSET")):
                        raise Erreur("le nœud ne rend pas ce que " + p + " attend")
                    m.sorties[p] = a
                    return True
            return False

        @staticmethod
        def recompile_material(m):
            for n in m.noeuds:
                if isinstance(n, u.MaterialExpressionCustom) and {i.p["input_name"] for i in n.p["inputs"]} != set(getattr(n, "liens", {})):
                    raise Erreur("entrée non branchée")
                if isinstance(n, u.MaterialExpressionTextureSample):
                    t = n.p["texture"].p                     # la règle d'Unreal : compression et espace de couleur décident
                    voulu = {"TC_NORMALMAP": "NORMAL", "TC_MASKS": "MASKS"}.get(t["compression_settings"].split(".")[1], "COLOR" if t["srgb"] else "LINEAR_COLOR")
                    if n.p["sampler_type"] != f"MaterialSamplerType.SAMPLERTYPE_{'VIRTUAL_' if t['virtual_texture_streaming'] else ''}{voulu}":
                        raise Erreur("échantillonneur et image ne s'accordent pas")
    u.MaterialEditingLibrary = Matieres

    # ---- gestes
    class Controleur:
        def __init__(self, a):
            self.a, self.ouvert = a, 0

        def open_bracket(self, titre, annulable=True):
            self.ouvert += 1
            self.a.sali = self.a.squelette.sali = True      # comme le vrai : écrire un geste touche aussi son squelette

        def close_bracket(self, annulable=True):
            self.ouvert -= 1

        def set_frame_rate(self, r, annulable=True):
            self.a.ips = r.numerator / r.denominator

        def set_number_of_frames(self, n, annulable=True):
            self.a.n = n.value

        def add_bone_curve(self, o, annulable=True):
            if o not in [q[0] for q in self.a.squelette.os]:
                return False
            self.a.pistes[o] = None
            return True

        def set_bone_track_keys(self, o, p, q, s, annulable=True):
            if not self.ouvert or o not in self.a.pistes or not len(p) == len(q) == len(s) == self.a.n + 1:
                return False
            if not isinstance(p[0], Vector) or not isinstance(q[0], Quat) or not isinstance(s[0], Vector):
                raise TypeError("types des clés")
            self.a.pistes[o] = p, q, s
            return True

    class AnimSequence(Asset):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.pistes, self.n, self.ips, self.courbes, self.controller = {}, 0, 30., {}, Controleur(self)
            self.data_model_interface = types.SimpleNamespace(is_valid_bone_track_name=lambda o: o in self.pistes)

        def get_play_length(self):
            return self.n / self.ips

        def get_anim_pose_at_time(self, t, options):
            return self, int(round(t * self.ips))
    u.AnimSequence = AnimSequence
    u.AnimSequenceFactory = classe("AnimSequenceFactory", target_skeleton=None, preview_skeletal_mesh=None)
    u.AnimPoseEvaluationOptions = classe("AnimPoseEvaluationOptions")
    u.AnimPoseSpaces = enumeration("AnimPoseSpaces", "LOCAL", "WORLD")

    def os_monde(pose, o, espace):
        a, k = pose
        parent = {q[0]: q[1] for q in a.squelette.os}
        x, r, e = (0., 0., 0.), Quat(), 1.
        for b in reversed([o, *_ancetres(o, parent)]):
            p, q, s = (l[k] for l in a.pistes[b])
            d = r.tourne((p.x * e, p.y * e, p.z * e))
            x, r, e = tuple(i + j for i, j in zip(x, d)), r.fois(q), e * s.x
        return types.SimpleNamespace(translation=Vector(*x), rotation=r)

    def _ancetres(o, parent):
        while parent[o]:
            o = parent[o]
            yield o
    u.AnimPoseExtensions = type("AnimPoseExtensions", (), {"get_bone_pose": staticmethod(os_monde)})
    u.RawCurveTrackTypes = enumeration("RawCurveTrackTypes", "RCT_FLOAT", "RCT_VECTOR", "RCT_TRANSFORM")

    class Gestes:
        @staticmethod
        def does_curve_exist(a, n, t):
            return n in a.courbes

        @staticmethod
        def add_curve(a, n, t, meta=False):
            a.courbes[n] = []

        @staticmethod
        def add_float_curve_keys(a, n, t, v):
            if len(t) != len(v) or sorted(t) != list(t):
                raise Erreur("clés de courbe en désordre")
            a.courbes[n] = list(zip(t, v))
    u.AnimationLibrary = Gestes

    # ---- acteurs
    u.ComponentMobility = enumeration("ComponentMobility", "STATIC", "STATIONARY", "MOVABLE")
    u.LightUnits = enumeration("LightUnits", "CANDELAS", "LUMENS", "UNITLESS")
    u.CameraFocusMethod = enumeration("CameraFocusMethod", "MANUAL", "TRACKING", "DISABLE")
    Comp = classe("SceneComponent", mobility=None)
    u.Actor = type("Actor", (Objet,), {"PROPRIETES": dict(hidden=False), "set_actor_hidden_in_game": lambda s, v: s.p.update(hidden=v), "set_is_temporarily_hidden_in_editor": lambda s, v: None, "set_actor_label": lambda s, n: setattr(s, "nom", n), "get_actor_label": lambda s: s.nom, "set_actor_enable_collision": lambda s, v: None})
    Sk = type("SkeletalMeshComponent", (Comp,), {"PROPRIETES": dict(bounds_scale=1., cast_shadow=True), "set_skeletal_mesh_asset": lambda s, m: s.__dict__.update(maillage=m)})
    Sm = type("StaticMeshComponent", (Comp,), {"PROPRIETES": dict(cast_shadow=True, static_mesh=None), "set_static_mesh": lambda s, m: s.p.update(static_mesh=m), "set_material": lambda s, i, m: s.__dict__.setdefault("matieres", {}).update({i: m})})
    Lu = type("PointLightComponent", (Comp,), {"PROPRIETES": dict(intensity_units=None, intensity=0., light_color=None, attenuation_radius=0., source_radius=0., cast_shadows=True), "set_mobility": lambda s, m: None})
    Film = classe("CameraFilmbackSettings", sensor_width=36., sensor_height=24.)
    Mise = classe("CameraFocusSettings", focus_method=None, manual_focus_distance=0.)
    Ca = classe("CineCameraComponent", Comp, filmback=Film, focus_settings=Mise, current_focal_length=35., current_aperture=2.8, constrain_aspect_ratio=False)

    def acteur(nom, champ, comp):
        return type(nom, (u.Actor,), {"__init__": lambda s: (Objet.__init__(s), s.__dict__.update({champ: comp()}))[0]})
    u.SkeletalMeshActor, u.StaticMeshActor, u.PointLight = acteur("SkeletalMeshActor", "skeletal_mesh_component", Sk), acteur("StaticMeshActor", "static_mesh_component", Sm), acteur("PointLight", "point_light_component", Lu)
    u.CineCameraActor = acteur("CineCameraActor", "camera_component", Ca)
    u.CineCameraActor.get_cine_camera_component = lambda s: s.camera_component

    class Acteurs:
        def spawn_actor_from_class(self, cl, ou, sens):
            a = cl()
            u.vivants.append(a)
            return a

        def destroy_actor(self, a):
            u.vivants.remove(a)
            return True

        def get_all_level_actors(self):
            return [*u.carte, *u.vivants]
    u.EditorActorSubsystem, u.jeu, u.carte = Acteurs, False, []
    u.LevelEditorSubsystem = type("LevelEditorSubsystem", (), {"is_in_play_in_editor": lambda s: u.jeu})
    u.UnrealEditorSubsystem = type("UnrealEditorSubsystem", (), {"get_editor_world": lambda s: "monde"})
    u.SkeletalMeshEditorSubsystem = type("SkeletalMeshEditorSubsystem", (), {"import_lod": lambda s, m, i, f: i if open(f, "rb").close() is None else -1})

    # ---- séquence
    class Canal:
        def __init__(self, nom):
            self.channel_name, self.cles, self.defaut = nom, [], None

        def add_key(self, t, v, sous=0., unite=None, interpolation=None):
            if not isinstance(t, FrameNumber) or not isinstance(v, float) or v != v:
                raise TypeError("clé")
            if self.cles and t.value <= self.cles[-1][0]:
                raise Erreur("clés en désordre")
            self.cles.append((t.value, v, interpolation))

        def set_default(self, v):
            self.defaut = v

    class Section(Objet):
        PROPRIETES = {"params": classe("MovieSceneSkeletalAnimationParams", animation=None)}

        def __init__(self, genre):
            super().__init__()
            noms = [f"{g}.{a}" for g in ("Location", "Rotation", "Scale") for a in "XYZ"] + ["Weight"] if genre is u.MovieScene3DTransformTrack else ["Visible"] if genre in (u.MovieSceneVisibilityTrack, u.MovieSceneBoolTrack) else ["Float"]
            self.canaux, self.etendue = [Canal(n) for n in noms], None

        def set_range(self, a, b):
            if not isinstance(a, int) or not isinstance(b, int) or b <= a:
                raise Erreur("étendue")
            self.etendue = a, b

        def get_all_channels(self):
            return self.canaux

        def set_sound(self, s):
            if not isinstance(s, u.SoundWave):
                raise TypeError("son")
            self.son = s

        def set_camera_binding_id(self, i):
            self.camera = i

    class Piste:
        def __init__(self):
            self.sections = []

        def add_section(self):
            self.sections.append(Section(type(self)))
            return self.sections[-1]

        def set_property_name_and_path(self, n, c):
            if (n, c) not in (("CurrentFocalLength", "CurrentFocalLength"), ("ManualFocusDistance", "FocusSettings.ManualFocusDistance"), ("Intensity", "Intensity"), ("bHidden", "bHidden")):
                raise Erreur("propriété animée inconnue")
            self.propriete = c
    for n in ("MovieSceneSkeletalAnimationTrack", "MovieScene3DTransformTrack", "MovieSceneFloatTrack", "MovieSceneAudioTrack", "MovieSceneCameraCutTrack", "MovieSceneVisibilityTrack", "MovieSceneBoolTrack"):
        setattr(u, n, type(n, (Piste,), {}))

    class Lien:
        def __init__(self, q, o):
            self.q, self.objet, self.pistes, self.parent = q, o, [], None

        def set_display_name(self, n):
            self.nom = n

        def add_track(self, cl):
            self.pistes.append(cl())
            return self.pistes[-1]

        def set_parent(self, b):
            self.parent = b

        def remove(self):
            self.q.liens.remove(self)

    class LevelSequence(Asset):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.liens, self.pistes, self.ouverte = [], [], False

        def set_display_rate(self, r):
            self.ips = r.numerator

        def set_playback_start(self, n):
            self.de = n

        def set_playback_end(self, n):
            self.a = n

        def get_bindings(self):
            return self.liens

        def get_tracks(self):
            return self.pistes

        def remove_track(self, t):
            self.pistes.remove(t)

        def add_track(self, cl):
            self.pistes.append(cl())
            return self.pistes[-1]

        def add_possessable(self, o):
            if not self.ouverte:
                raise Erreur("la séquence doit être ouverte")
            if isinstance(o, Comp):                          # comme le vrai : lier un composant lie aussi son acteur
                self.liens.append(Lien(self, "acteur posé dans la carte"))
            self.liens.append(Lien(self, o))
            return self.liens[-1]

        def get_binding_id(self, b):
            return b
    u.LevelSequence = LevelSequence

    class Sous:
        def add_spawnable_from_instance(self, q, a):
            return q.add_possessable(a)
    u.LevelSequenceEditorSubsystem = Sous
    u.instant, u.verrou, u.rappels = None, False, {}

    class Editeur:
        @staticmethod
        def open_level_sequence(q):
            q.ouverte = True
            return True

        @staticmethod
        def close_level_sequence():
            for q in u.assets.values():
                if isinstance(q, LevelSequence):
                    q.ouverte = False
            if u.rend:                                       # fermée, la séquence rend à chaque acteur son état d'avant
                for a in u.carte:
                    a.p["hidden"] = False

        @staticmethod
        def set_lock_camera_cut_to_viewport(v):
            u.verrou = v

        @staticmethod
        def set_current_time(n):
            if not isinstance(n, int):
                raise TypeError("image")
            u.instant = n

        @staticmethod
        def force_update():
            for q in u.assets.values():
                for l in q.liens if isinstance(q, LevelSequence) and q.ouverte else []:
                    for t in l.pistes:
                        sens = u.sens_de_la_piste.get(type(t).__name__)
                        if sens is not None and l.objet in u.carte:
                            l.objet.p["hidden"] = t.sections[0].canaux[0].defaut == sens
    u.LevelSequenceEditorBlueprintLibrary = Editeur
    u.rend, u.sens_de_la_piste = True, {"MovieSceneVisibilityTrack": False, "MovieSceneBoolTrack": True}       # la valeur qui efface, piste par piste ; None : sans effet

    def inscrire(f):
        u.rappels[len(u.rappels) + 1] = f
        return len(u.rappels)
    u.register_slate_post_tick_callback, u.unregister_slate_post_tick_callback = inscrire, lambda i: u.rappels.pop(i)
    u.photos = []

    def photo(l, h, f):
        u.photos.append((u.instant, l, h, u.verrou))
        if u.ecrit:
            with open(f, "wb") as g:
                g.write(b"png")
        return True
    u.ecrit, u.AutomationLibrary = True, type("AutomationLibrary", (), {"take_high_res_screenshot": staticmethod(photo)})
    u.MovieSceneTimeUnit = enumeration("MovieSceneTimeUnit", "DISPLAY_RATE", "TICK_RESOLUTION")
    u.MovieSceneKeyInterpolation = enumeration("MovieSceneKeyInterpolation", "AUTO", "USER", "BREAK", "LINEAR", "CONSTANT")

    # ---- monde
    u.TraceTypeQuery, u.DrawDebugTrace = enumeration("TraceTypeQuery", "TRACE_TYPE_QUERY1"), enumeration("DrawDebugTrace", "NONE")
    u.sol = lambda x, y: 7800.

    class Systeme:
        @staticmethod
        def execute_console_command(w, c):
            u.console.append(c)

        @staticmethod
        def get_console_variable_int_value(n):
            return next((int(c.split()[1]) for c in reversed(u.console) if c.startswith(n + " ")), 1)

        @staticmethod
        def get_engine_version():
            return "5.9.0-faux"

        @staticmethod
        def sphere_trace_single(w, a, b, rayon, canal, complexe, ignores, dessin, soi):
            z = u.sol(a.x, a.y)
            if z is None:
                return None
            d = u.Actor()
            d.nom = "Passage_Pierres"
            return types.SimpleNamespace(to_tuple=lambda: (True, False, 0., 1., Vector(a.x, a.y, z + rayon), None, d))
    u.SystemLibrary = Systeme
    u.Paths = type("Paths", (), {"project_saved_dir": staticmethod(lambda: u.saved), "convert_relative_path_to_full": staticmethod(lambda p: p)})
    u.get_editor_subsystem = lambda c: c()
    for n in sans:
        o, _, k = n.rpartition(".")
        delattr(getattr(u, o) if o else u, k)
    sys.modules["unreal"] = u
    return u
