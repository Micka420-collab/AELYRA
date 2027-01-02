"""Faux éditeur Unreal pour les maillages statiques, réduit aux noms publiés par Epic (API Python 5.8, lue le 02/01/2027).

Il reprend les classes de base de `personnages/tests/faux_unreal.py`. Il ne remplace pas un essai dans l'éditeur : il
attrape les fautes de nom, l'ordre des étapes, les écritures hors du dossier prévu et un retour en arrière incomplet.
Un faux FBX est un petit texte JSON : ce que l'éditeur tirerait du vrai fichier.
"""
from __future__ import annotations

import importlib.util
import json
import os
import types
from pathlib import Path

_p = Path(__file__).resolve().parents[2] / "personnages" / "tests" / "faux_unreal.py"
_s = importlib.util.spec_from_file_location("faux_unreal_base", _p)
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)
EnumFaux, Objet, _classe, Vecteur, LinearColor = base.EnumFaux, base.Objet, base._classe, base.Vecteur, base.LinearColor


class Rotator:
    def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
        self.roll, self.pitch, self.yaw = roll, pitch, yaw


# valeurs volontairement fausses au départ : le script doit les corriger, comme après un import par défaut
MeshBuildSettings = _classe(
    "MeshBuildSettings", recompute_normals=True, compute_weighted_normals=True, recompute_tangents=True, use_mikk_t_space=False, remove_degenerates=True,
    generate_lightmap_u_vs=True, use_full_precision_u_vs=False, use_high_precision_tangent_basis=False, build_scale3d=None)
MeshNaniteSettings = _classe(
    "MeshNaniteSettings", enabled=False, fallback_percent_triangles=1.0, fallback_relative_error=1.0, fallback_target="NaniteFallbackTarget.AUTO", shape_preservation="NaniteShapePreservation.NONE",
    generate_fallback=None, keep_percent_triangles=1.0, lerp_u_vs=True, position_precision=-2147483648, normal_precision=-1, trim_relative_error=0.0,
    max_edge_length_factor=0.0, explicit_tangents=False)
StaticMaterial = _classe("StaticMaterial", lire="imported_material_slot_name uv_channel_data", material_interface=None, material_slot_name="", overlay_material_interface=None)
KBoxElem = _classe("KBoxElem", center=Vecteur, rotation=Rotator, x=1.0, y=1.0, z=1.0, name="")
KAggregateGeom = _classe("KAggregateGeom", box_elems=list, convex_elems=list, sphere_elems=list, sphyl_elems=list)
BodySetup = _classe("BodySetup", agg_geom=KAggregateGeom, collision_trace_flag=None)
StaticMeshSocket = _classe("StaticMeshSocket", socket_name="", relative_location=Vecteur, relative_rotation=Rotator, relative_scale=None, tag="")
CollectionScalarParameter = _classe("CollectionScalarParameter", lire="id", parameter_name="", default_value=0.0)
CollectionVectorParameter = _classe("CollectionVectorParameter", lire="id", parameter_name="", default_value=None)
MaterialParameterCollection = _classe("MaterialParameterCollection", scalar_parameters=list, vector_parameters=list)
Material = _classe(
    "Material", base.MaterialInterface, two_sided=False, used_with_nanite=False, used_with_instanced_static_meshes=False, shading_model=None, blend_mode=None,
    opacity_mask_clip_value=0.3333, max_world_position_offset_displacement=0.0, tangent_space_normal=True, dithered_lod_transition=False)
FbxStaticMeshImportData = _classe(
    "FbxStaticMeshImportData", lire="source_data", auto_generate_collision=True, build_nanite=False, combine_meshes=False, convert_scene=True,
    convert_scene_unit=False, generate_lightmap_u_vs=True, normal_import_method=None, normal_generation_method=None, one_convex_hull_per_ucx=True,
    remove_degenerates=True, reorder_material_to_fbx_order=True, transform_vertex_to_absolute=True, vertex_color_import_option=None)
FbxImportUI = _classe("FbxImportUI", base.FbxImportUI, static_mesh_import_data=FbxStaticMeshImportData)

_N = base._NOEUD
_T = dict(texture=None, sampler_type=None)
NOEUDS = {c.__name__: c for c in (
    base.MaterialExpressionScalarParameter, base.MaterialExpressionMultiply, base.MaterialExpressionTime, base.MaterialExpressionCustom,
    _classe("MaterialExpressionTextureCoordinate", _N, coordinate_index=0, u_tiling=1.0, v_tiling=1.0),
    _classe("MaterialExpressionTextureSampleParameter2D", _N, parameter_name="", **_T), _classe("MaterialExpressionTextureSample", _N, **_T),
    _classe("MaterialExpressionTextureObject", _N, **_T), _classe("MaterialExpressionVertexColor", _N), _classe("MaterialExpressionPixelDepth", _N),
    _classe("MaterialExpressionVertexNormalWS", _N), _classe("MaterialExpressionCameraVectorWS", _N), _classe("MaterialExpressionWorldPosition", _N), _classe("MaterialExpressionObjectPositionWS", _N),
    _classe("MaterialExpressionLocalPosition", _N, included_offsets=None, local_origin=None), _classe("MaterialExpressionConstant", _N, r=0.0),
    _classe("MaterialExpressionConstant4Vector", _N, constant=None), _classe("MaterialExpressionCollectionParameter", _N, collection=None, parameter_name="", group=""))}
_RGBA = ("", "R", "G", "B", "A")
SORTIES = {"MaterialExpressionTextureSampleParameter2D": (*_RGBA, "RGB", "RGBA"), "MaterialExpressionTextureSample": (*_RGBA, "RGB", "RGBA"), "MaterialExpressionVertexColor": _RGBA}
ENTREES = {"MaterialExpressionMultiply": ("A", "B"), "MaterialExpressionTextureSampleParameter2D": ("UVs",), "MaterialExpressionTextureSample": ("UVs",)}
ENUMS = dict(
    TextureCompressionSettings="TC_ALPHA TC_BC7 TC_DEFAULT TC_DISPLACEMENTMAP TC_GRAYSCALE TC_HDR TC_MASKS TC_NORMALMAP TC_VECTOR_DISPLACEMENTMAP",
    TextureGroup="TEXTUREGROUP_WORLD TEXTUREGROUP_WORLD_NORMAL_MAP TEXTUREGROUP_WORLD_SPECULAR", FBXNormalGenerationMethod="BUILT_IN MIKK_T_SPACE",
    FBXNormalImportMethod="FBXNIM_COMPUTE_NORMALS FBXNIM_IMPORT_NORMALS FBXNIM_IMPORT_NORMALS_AND_TANGENTS", VertexColorImportOption="IGNORE OVERRIDE REPLACE",
    FBXImportType="FBXIT_STATIC_MESH FBXIT_SKELETAL_MESH FBXIT_ANIMATION", CustomMaterialOutputType="CMOT_FLOAT1 CMOT_FLOAT2 CMOT_FLOAT3 CMOT_FLOAT4",
    MaterialSamplerType="SAMPLERTYPE_COLOR SAMPLERTYPE_NORMAL SAMPLERTYPE_MASKS SAMPLERTYPE_LINEAR_COLOR", NaniteFallbackTarget="AUTO PERCENT_TRIANGLES RELATIVE_ERROR", NaniteShapePreservation="NONE PRESERVE_AREA VOXELIZE",
    MaterialShadingModel="MSM_UNLIT MSM_DEFAULT_LIT MSM_SUBSURFACE MSM_TWO_SIDED_FOLIAGE", BlendMode="BLEND_OPAQUE BLEND_MASKED BLEND_TRANSLUCENT",
    ComponentMobility="MOVABLE STATIC STATIONARY", CollisionEnabled="NO_COLLISION PHYSICS_ONLY QUERY_AND_PHYSICS QUERY_ONLY",
    PositionIncludedOffsets="EXCLUDE_OFFSETS INCLUDE_OFFSETS", LocalPositionOrigin="INSTANCE INSTANCE_PRE_SKINNING PRIMITIVE",
    MaterialProperty="MP_BASE_COLOR MP_METALLIC MP_ROUGHNESS MP_NORMAL MP_AMBIENT_OCCLUSION MP_EMISSIVE_COLOR MP_SPECULAR MP_SUBSURFACE_COLOR MP_OPACITY_MASK MP_WORLD_POSITION_OFFSET")


class StaticMesh(_classe("StaticMesh", lire="", static_materials=list, nanite_settings=MeshNaniteSettings, body_setup=BodySetup, allow_cpu_access=True, light_map_coordinate_index=0)):
    def __init__(self, outer=None, name="None"):
        super().__init__(outer, name)
        self.chemin, self.niveaux, self.constructions, self.ecrans, self.prises, self.uv1, self.boite = "", [], [], [], [], [], ((0, 0, 0), (0, 0, 0))

    def get_path_name(self):
        return f"{self.chemin}.{self._nom}"

    def get_bounds(self):
        (a, b), m = self.boite, lambda p, q, s: Vecteur(*((y + s * x) / 2 for x, y in zip(p, q)))
        return types.SimpleNamespace(origin=m(a, b, 1), box_extent=m(a, b, -1))

    def get_num_triangles(self, i):
        return min(self.niveaux[i], 15000) if self._p["nanite_settings"]._p["enabled"] else self.niveaux[i]

    def set_material(self, i, mat):
        self._p["static_materials"][i]._p["material_interface"] = mat

    def find_socket(self, nom):
        return next((s for s in self.prises if s._p["socket_name"] == nom), None)

    def add_socket(self, s):
        self.prises.append(s)

    def get_static_mesh_description(self, niveau):
        uv, v = self.uv1, VertexInstanceID
        return types.SimpleNamespace(
            get_vertex_instance_count=lambda: len(uv), is_vertex_instance_valid=lambda c: 0 <= c.i < len(uv),
            get_vertex_instance_vertex=lambda c: v(c.i), get_vertex_position=lambda c: Vecteur(uv[c.i][0], 0, 0),
            get_vertex_instance_uv=lambda c, uv_index=0: types.SimpleNamespace(x=uv[c.i][1], y=uv[c.i][2]) if uv_index == 1 else None)


class VertexInstanceID:
    def __init__(self, id_value=0):
        self.i = id_value


class StaticMeshComponent(_classe("StaticMeshComponent", override_materials=list)):
    def __init__(self, maillage):
        super().__init__(None, "StaticMeshComponent0")
        self._p["static_mesh"], self.collision = maillage, "CollisionEnabled.QUERY_AND_PHYSICS"

    def set_static_mesh(self, m):
        assert isinstance(m, StaticMesh)
        self._p["static_mesh"] = m
        return True

    def set_collision_enabled(self, v):
        assert v.startswith("CollisionEnabled.")
        self.collision = v


class Transform:
    def __init__(self, location=None, rotation=None, scale=None):
        assert isinstance(location, Vecteur) and isinstance(rotation, Rotator) and isinstance(scale, Vecteur)
        self.translation, self.rotation, self.scale3d = location, rotation, scale


class InstancedStaticMeshComponent(StaticMeshComponent):
    """Un composant d'instances. Unreal refuse une échelle négative et garde les places dans le repère du composant."""
    def __init__(self, nom="InstancedStaticMeshComponent0"):
        super().__init__(None)
        self._nom, self.places, self.mobilite, self.vent = nom, [], "ComponentMobility.MOVABLE", 0

    def add_instances(self, instance_transforms, should_return_indices, world_space=False):
        assert self._p["static_mesh"] is not None and not world_space
        assert all(isinstance(t, Transform) and min(t.scale3d.x, t.scale3d.y, t.scale3d.z) > 0 for t in instance_transforms)
        self.places += instance_transforms
        return []

    def set_mobility(self, v):
        assert not self.places, "la mobilité se règle avant les instances"
        self.mobilite = v

    def set_world_position_offset_disable_distance(self, v):
        assert isinstance(v, int)
        self.vent = v

    clear_instances = lambda self: self.places.clear()
    get_instance_count = lambda self: len(self.places)


class Actor(_classe("Actor", tags=list)):
    def __init__(self, nom="None", lieu=(0, 0, 0), cap=0.0, echelle=1.0):
        super().__init__(None, nom)
        self.composants = []
        self.label, self.lieu, self.tours, self.taille, self.dossier = nom, tuple(lieu), (0.0, cap, 0.0), (echelle,) * 3, ""

    get_actor_label = lambda self: self.label
    get_actor_location = lambda self: Vecteur(*self.lieu)
    get_actor_rotation = lambda self: Rotator(pitch=self.tours[0], yaw=self.tours[1], roll=self.tours[2])
    get_actor_scale3d = lambda self: Vecteur(*self.taille)
    modify = lambda self: True
    get_components_by_class = lambda self, classe: [c for c in self.composants if isinstance(c, classe)]

    def set_actor_label(self, n):
        self.label = n

    def set_folder_path(self, d):
        self.dossier = d

    def set_actor_scale3d(self, v):
        self.taille = (v.x, v.y, v.z)

    def set_actor_location_and_rotation(self, v, r, balaye, teleporte):
        self.lieu, self.tours = (v.x, v.y, v.z), (r.pitch, r.yaw, r.roll)
        return True


class StaticMeshActor(Actor):
    def __init__(self, nom, maillage, lieu=(0, 0, 0), cap=0.0, echelle=1.0, etiquettes=()):
        super().__init__(nom, lieu, cap, echelle)
        self.static_mesh_component = StaticMeshComponent(maillage)
        self.composants.append(self.static_mesh_component)
        self._p["tags"] = list(etiquettes)


def module(dossier_saved=".", carte="/Game/Orea/L_Quai.L_Quai"):
    """Un faux éditeur neuf : ses assets, ses acteurs, son journal et ses pannes provoquées (`m.pannes`)."""
    m = types.ModuleType("unreal")
    m.assets, m.acteurs, m.journal, m.pannes, m.liens, m.cvars = {}, [], [], {}, [], {"Interchange.FeatureFlags.Import.FBX": 1}
    m.lecteur = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))           # essai_envoi.py le remplace par la lecture du vrai FBX
    for c in (*NOEUDS.values(), MeshNaniteSettings, MeshBuildSettings, StaticMesh, StaticMeshSocket, StaticMeshActor, InstancedStaticMeshComponent, KBoxElem, VertexInstanceID, Rotator, Transform, LinearColor, Material,
              MaterialParameterCollection, CollectionScalarParameter, CollectionVectorParameter, FbxImportUI, base.Texture2D, base.MaterialInstanceConstant, base.AssetImportTask, base.CustomInput):
        setattr(m, c.__name__, c)
    m.Vector = Vecteur
    for n in ("FbxFactory", "MaterialFactoryNew", "MaterialInstanceConstantFactoryNew", "MaterialParameterCollectionFactoryNew"):
        setattr(m, n, _classe(n))
    for nom, valeurs in ENUMS.items():
        setattr(m, nom, EnumFaux(nom, valeurs))
    dit = lambda *a: m.journal.append(a)
    m.log, m.log_warning, m.log_error = (lambda t, g=g: dit(g, t) for g in ("log", "averti", "erreur"))
    m.load_asset = lambda chemin: m.assets.get(chemin.split(".")[0])
    m.new_object = lambda classe, outer=None, name="None": classe(outer, name)

    def lit(f):
        assert os.path.isfile(f), f
        assert m.cvars["Interchange.FeatureFlags.Import.FBX"] == 0, "Interchange recalculerait les normales"
        return m.lecteur(f)

    def importe(taches):
        for t in taches:
            p = t._p
            f, chemin = p["filename"], f"{p['destination_path']}/{p['destination_name']}"
            assert p["automated"] and p["replace_existing"], "une boîte de dialogue bloquerait l'éditeur"
            assert chemin.startswith("/Game/Orea/Decors/"), chemin
            dit("importe", os.path.basename(f), chemin)
            if m.pannes.get("import") == p["destination_name"]:
                continue
            if f.endswith(".png"):
                assert os.path.isfile(f), f
                m.assets[chemin] = m.assets.get(chemin) or base.Texture2D(name=p["destination_name"])
                continue
            o = p["options"]._p
            d = o["static_mesh_import_data"]._p
            assert o["import_mesh"] and not o["import_as_skeletal"] and not o["import_materials"] and not o["import_textures"] and not o["automated_import_should_detect_type"]
            assert d["normal_import_method"].endswith("FBXNIM_IMPORT_NORMALS") and d["vertex_color_import_option"].endswith("REPLACE") and not d["auto_generate_collision"] and d["combine_meshes"]
            q = lit(f) | m.pannes.get("fbx", {}).get(p["destination_name"], {})
            a = m.assets.get(chemin) or StaticMesh(name=p["destination_name"])
            a.chemin, a.niveaux, a.constructions, a.uv1, a.boite = chemin, [q["triangles"]], [MeshBuildSettings()], q.get("uv1", []), q["bornes"]
            a._p["static_materials"] = []
            for n in q["matieres"]:
                x = StaticMaterial()
                x._p["material_slot_name"] = n
                a._p["static_materials"].append(x)
            a._p["body_setup"] = BodySetup()
            a._p["body_setup"]._p["agg_geom"]._p["convex_elems"] = ["volume"] * q["ucx"]
            m.assets[chemin] = a

    def cree(nom, dossier, classe, fabrique):
        chemin = f"{dossier}/{nom}"
        assert chemin not in m.assets and chemin.startswith("/Game/Orea/Decors/"), chemin
        m.assets[chemin] = classe(name=nom)
        return m.assets[chemin]
    outils = types.SimpleNamespace(import_asset_tasks=importe, create_asset=cree)
    m.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: outils)
    m.EditorAssetLibrary = types.SimpleNamespace(does_asset_exist=lambda c: c in m.assets, save_directory=lambda d, only_if_is_dirty=True, recursive=True: dit("enregistre", d) or True)

    def noeud(materiau, classe, x=0, y=0):
        n = classe()
        n.materiau = materiau
        materiau.__dict__.setdefault("noeuds", []).append(n)
        return n

    def entrees(n):
        return tuple(e._p["input_name"] for e in n._p["inputs"]) if "inputs" in n._p else ENTREES.get(type(n).__name__, ())

    def relie(de, sortie, vers, entree):
        ok = de.materiau is vers.materiau and sortie in SORTIES.get(type(de).__name__, ("",)) and entree in entrees(vers) and m.pannes.get("lien") != entree
        if ok:
            vers.__dict__.setdefault("branche", {})[entree] = de
        return ok

    def sort(de, sortie, propriete):
        ok = sortie in SORTIES.get(type(de).__name__, ("",))
        de.materiau.__dict__.setdefault("sorties", {})[propriete] = (de, sortie)
        return ok

    def compile_(x):
        for n in x.noeuds:                                     # Unreal refuse une entrée de noeud Custom laissée vide
            assert set(entrees(n)) == set(n.__dict__.get("branche", {})) or type(n).__name__ in SORTIES, (x.get_name(), type(n).__name__, n._p.get("description"))
        return m.pannes.get("compilation", [])

    def regle(mi, nom, v, association=None):
        mi.__dict__.setdefault("parametres", {})[nom] = v
        return True
    m.MaterialEditingLibrary = types.SimpleNamespace(
        create_material_expression=noeud, connect_material_expressions=relie, connect_material_property=sort, recompile_material=compile_,
        delete_all_material_expressions=lambda x: x.__dict__.update(noeuds=[], sorties={}), set_material_instance_parent=lambda mi, p: mi.__dict__.update(parent=p),
        update_material_instance=lambda mi: None, set_material_instance_texture_parameter_value=regle, set_material_instance_scalar_parameter_value=regle)

    class StaticMeshEditorSubsystem:
        @staticmethod
        def import_lod(a, i, fichier):
            if m.pannes.get("lod") == i:
                return -1
            n = lit(fichier)["triangles"]
            a.niveaux[i:i + 1], a.constructions[i:i + 1] = [n], [MeshBuildSettings()]
            return i

        get_lod_count = staticmethod(lambda a: len(a.niveaux))
        get_num_uv_channels = staticmethod(lambda a, i: 2 if a.uv1 else 1)
        has_vertex_colors = staticmethod(lambda a: not m.pannes.get("couleurs"))
        get_lod_build_settings = staticmethod(lambda a, i: a.constructions[i])
        set_lod_build_settings = staticmethod(lambda a, i, b: a.constructions.__setitem__(i, b))
        set_lod_screen_sizes = staticmethod(lambda a, t: a.__dict__.update(ecrans=list(t)) or len(t) == len(a.niveaux))
        get_convex_collision_count = staticmethod(lambda a: len(a._p["body_setup"]._p["agg_geom"]._p["convex_elems"]))

        @staticmethod
        def set_nanite_settings(a, s, apply_changes=True):
            a._p["nanite_settings"] = s

        @staticmethod
        def remove_collisions(a):
            a._p["body_setup"]._p["agg_geom"] = KAggregateGeom()
            return True
    m.StaticMeshEditorSubsystem = StaticMeshEditorSubsystem
    m.LevelEditorSubsystem = types.SimpleNamespace(is_in_play_in_editor=lambda: m.pannes.get("partie", False))
    m.monde = types.SimpleNamespace(get_path_name=lambda: m.pannes.get("carte", carte))
    m.UnrealEditorSubsystem = types.SimpleNamespace(get_editor_world=lambda: m.monde)

    def ajoute(objet, lieu, tours=None, transient=False):
        a = StaticMeshActor("neuf", objet, (lieu.x, lieu.y, lieu.z), tours.yaw)
        m.acteurs.append(a)
        return a
    m.EditorActorSubsystem = types.SimpleNamespace(get_all_level_actors=lambda: list(m.acteurs), spawn_actor_from_object=ajoute, destroy_actor=lambda a: m.acteurs.remove(a) or True)
    m.get_editor_subsystem = m.get_engine_subsystem = lambda classe: classe
    m.AddNewSubobjectParams = lambda parent_handle, new_class: types.SimpleNamespace(parent=parent_handle, classe=new_class)

    def accroche(p):
        a = p.parent.acteur
        if m.pannes.get("composant"):
            return types.SimpleNamespace(acteur=None), "refusé"
        a.composants.append(p.classe(f"InstancedStaticMeshComponent{len(a.composants)}"))
        return types.SimpleNamespace(acteur=a), ""
    m.SubobjectDataSubsystem = types.SimpleNamespace(k2_gather_subobject_data_for_instance=lambda a: [types.SimpleNamespace(acteur=a)], add_new_subobject=accroche)

    def console(monde, commande, joueur=None):
        k, v = commande.rsplit(" ", 1)
        assert monde is not None and k in m.cvars, k
        m.cvars[k] = int(v)
    m.SystemLibrary = types.SimpleNamespace(get_console_variable_int_value=lambda k: m.cvars[k], execute_console_command=console)
    m.Paths = types.SimpleNamespace(project_saved_dir=lambda: str(dossier_saved), convert_relative_path_to_full=lambda p, base="": os.path.abspath(p))
    return m
