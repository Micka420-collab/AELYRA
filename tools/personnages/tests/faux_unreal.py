"""Faux module `unreal`, réduit aux noms publiés par Epic pour l'API Python (documentation 5.8, lue le 30/12/2026).

Il ne remplace pas un essai dans l'éditeur : il attrape les fautes de nom, les propriétés en lecture seule, les
écritures hors du dossier prévu et l'ordre des étapes. Un nom absent d'ici échoue comme il échouerait dans Unreal.
"""
from __future__ import annotations

import os
import types


class EnumFaux:
    def __init__(self, classe, noms):
        self._n = {n: f"{classe}.{n}" for n in noms.split()}

    def __getattr__(self, n):
        try:
            return self.__dict__["_n"][n]
        except KeyError:
            raise AttributeError(f"valeur inconnue : {n}") from None


class Objet:
    LIRE_ECRIRE: dict = {}
    LIRE: tuple = ()

    def __init__(self, outer=None, name="None"):
        self._nom, self._p, self.fige = name, {k: (v() if callable(v) else v) for k, v in self.LIRE_ECRIRE.items()}, False
        self._p.update({k: None for k in self.LIRE})

    def get_name(self):
        return self._nom

    def get_editor_property(self, k):
        if k not in self._p:
            raise Exception(f"{type(self).__name__} : propriété inconnue, {k}")
        return self._p[k]

    def set_editor_property(self, k, v):
        if k in self.LIRE:
            raise Exception(f"{type(self).__name__} : {k} est en lecture seule")
        if k not in self._p:
            raise Exception(f"{type(self).__name__} : propriété inconnue, {k}")
        if self.fige:
            raise AssertionError(f"le script modifie un asset qui n'est pas à lui : {self._nom}.{k}")
        self._p[k] = v


def _classe(nom, base=Objet, lire="", **ecrire):
    return type(nom, (base,), {"LIRE_ECRIRE": {**getattr(base, "LIRE_ECRIRE", {}), **ecrire}, "LIRE": tuple(lire.split())})


class Vecteur:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class LinearColor:
    def __init__(self, r=0, g=0, b=0, a=1):
        self.r, self.g, self.b, self.a = r, g, b, a


# valeurs volontairement fausses au départ : le script doit les corriger, comme après un import par défaut
SkeletalMeshBuildSettings = _classe("SkeletalMeshBuildSettings", recompute_normals=True, compute_weighted_normals=True, recompute_tangents=True,
                                    use_mikk_t_space=False, remove_degenerates=True, threshold_position=0.0)
PerPlatformFloat = _classe("PerPlatformFloat", default=1.0)
SkeletalMeshLODInfo = _classe("SkeletalMeshLODInfo", lire="source_import_filename", screen_size=PerPlatformFloat, lod_hysteresis=0.02)
SkeletalMaterial = _classe("SkeletalMaterial", lire="imported_material_slot_name uv_channel_data", material_interface=None, material_slot_name="",
                           overlay_material_interface=None)


class SkeletalMeshSocket(_classe("SkeletalMeshSocket", lire="bone_name socket_name", relative_location=Vecteur, relative_rotation=None, relative_scale=None,
                                 force_always_animated=False)):
    def set_socket_parent(self, maillage, os_):
        self._p["bone_name"] = os_


class Bornes:
    def __init__(self, bas, haut):
        self.origin, self.box_extent = Vecteur(0, 0, (bas + haut) / 2), Vecteur(60, 40, (haut - bas) / 2)


class SkeletalMesh(_classe("SkeletalMesh", lire="skeleton thumbnail_info", materials=list, lod_info=list, physics_asset=None, lod_settings=None)):
    def __init__(self, outer=None, name="None"):
        super().__init__(outer, name)
        self.sockets, self.niveaux, self.constructions, self.bornes = [], [], [], Bornes(0.0, 187.1)

    def num_sockets(self):
        return len(self.sockets)

    def get_socket_by_index(self, i):
        return self.sockets[i]

    def add_socket(self, s, add_to_skeleton=False):
        assert not add_to_skeleton, "le squelette partagé ne doit pas recevoir de socket"
        s._p["socket_name"] = f"Socket_{len(self.sockets)}"        # Unreal donne un nom provisoire
        self.sockets.append(s)

    def get_imported_bounds(self):
        return self.bornes


Skeleton, PhysicsAsset = _classe("Skeleton"), _classe("PhysicsAsset")
Texture2D = _classe("Texture2D", srgb=True, compression_settings=None, lod_group=None, flip_green_channel=True)
MaterialInterface = _classe("MaterialInterface")
Material = _classe("Material", MaterialInterface, two_sided=False, used_with_skeletal_mesh=False, blend_mode=None)
MaterialInstanceConstant = _classe("MaterialInstanceConstant", MaterialInterface)
AssetImportTask = _classe("AssetImportTask", async_=False, automated=False, destination_name="", destination_path="", factory=None, filename="",
                          imported_object_paths=list, options=None, replace_existing=False, replace_existing_settings=False, save=False)
FbxSkeletalMeshImportData = _classe(
    "FbxSkeletalMeshImportData", lire="source_data", compute_weighted_normals=True, convert_scene=True, convert_scene_unit=False,
    force_front_x_axis=False, import_mesh_lods=False, import_morph_targets=False, normal_generation_method=None, normal_import_method=None,
    preserve_smoothing_groups=False, threshold_position=0.0, update_skeleton_reference_pose=False, use_t0_as_ref_pose=False)
FbxImportUI = _classe(
    "FbxImportUI", lire="file_creator file_units", automated_import_should_detect_type=True, create_physics_asset=True, import_animations=True,
    import_as_skeletal=False, import_materials=True, import_mesh=True, import_textures=True, mesh_type_to_import=None, physics_asset=None,
    skeletal_mesh_import_data=FbxSkeletalMeshImportData, skeleton=None)
CustomInput = _classe("CustomInput", input_name="")
_NOEUD = _classe("MaterialExpression", desc="", material_expression_editor_x=0, material_expression_editor_y=0)
MaterialExpressionTextureSampleParameter2D = _classe("MaterialExpressionTextureSampleParameter2D", _NOEUD, parameter_name="", texture=None, sampler_type=None)
MaterialExpressionScalarParameter = _classe("MaterialExpressionScalarParameter", _NOEUD, parameter_name="", default_value=0.0)
MaterialExpressionVectorParameter = _classe("MaterialExpressionVectorParameter", _NOEUD, parameter_name="", default_value=None)
MaterialExpressionMultiply = _classe("MaterialExpressionMultiply", _NOEUD, const_a=0.0, const_b=1.0)
MaterialExpressionLinearInterpolate = _classe("MaterialExpressionLinearInterpolate", _NOEUD, const_a=0.0, const_b=1.0, const_alpha=0.5)
MaterialExpressionTime = _classe("MaterialExpressionTime", _NOEUD, ignore_pause=False)
MaterialExpressionCustom = _classe("MaterialExpressionCustom", _NOEUD, lire="show_code", code="", description="", inputs=list, output_type=None)

SORTIES = {"MaterialExpressionTextureSampleParameter2D": ("RGB", "R", "G", "B", "A", "RGBA"), "MaterialExpressionVectorParameter": ("", "R", "G", "B", "A")}
ENTREES = {"MaterialExpressionMultiply": ("A", "B"), "MaterialExpressionLinearInterpolate": ("A", "B", "Alpha")}


def module(squelette_pour="/Game/Orea/Acteurs/SK_GardeCendre/SK_GardeCendre", dossier_saved="."):
    """Un faux éditeur neuf : ses assets, son journal et ses pannes provoquées (`m.pannes`)."""
    m = types.ModuleType("unreal")
    m.assets, m.journal, m.pannes, m.liens = {}, [], {}, []
    cvars = {"Interchange.FeatureFlags.Import.FBX": 1}
    m.cvars = cvars
    for nom in ("SkeletalMeshSocket SkeletalMesh Skeleton PhysicsAsset Texture2D MaterialInterface Material MaterialInstanceConstant AssetImportTask FbxImportUI "
                "CustomInput LinearColor MaterialExpressionTextureSampleParameter2D MaterialExpressionScalarParameter MaterialExpressionVectorParameter "
                "MaterialExpressionMultiply MaterialExpressionLinearInterpolate MaterialExpressionTime MaterialExpressionCustom").split():
        setattr(m, nom, globals()[nom])
    m.Vector = Vecteur
    m.FbxFactory, m.MaterialFactoryNew, m.MaterialInstanceConstantFactoryNew = _classe("FbxFactory"), _classe("MaterialFactoryNew"), _classe("MaterialInstanceConstantFactoryNew")
    for nom, valeurs in dict(
            TextureCompressionSettings="TC_DEFAULT TC_NORMALMAP TC_MASKS TC_BC7", FBXNormalGenerationMethod="BUILT_IN MIKK_T_SPACE",
            TextureGroup="TEXTUREGROUP_CHARACTER TEXTUREGROUP_CHARACTER_NORMAL_MAP TEXTUREGROUP_CHARACTER_SPECULAR",
            FBXNormalImportMethod="FBXNIM_COMPUTE_NORMALS FBXNIM_IMPORT_NORMALS FBXNIM_IMPORT_NORMALS_AND_TANGENTS",
            FBXImportType="FBXIT_STATIC_MESH FBXIT_SKELETAL_MESH FBXIT_ANIMATION", CustomMaterialOutputType="CMOT_FLOAT1 CMOT_FLOAT2 CMOT_FLOAT3 CMOT_FLOAT4",
            MaterialSamplerType="SAMPLERTYPE_COLOR SAMPLERTYPE_NORMAL SAMPLERTYPE_MASKS SAMPLERTYPE_LINEAR_COLOR",
            MaterialProperty="MP_BASE_COLOR MP_METALLIC MP_ROUGHNESS MP_NORMAL MP_AMBIENT_OCCLUSION MP_EMISSIVE_COLOR").items():
        setattr(m, nom, EnumFaux(nom, valeurs))
    # ce que le projet contient déjà : lecture seule pour le script
    sk = Skeleton(name="SK_GardeCendre_Skeleton")
    ph = PhysicsAsset(name="SK_GardeCendre_PhysicsAsset")
    actuel = SkeletalMesh(name="SK_GardeCendre")
    actuel._p.update(skeleton=sk, physics_asset=ph)
    for o in (sk, ph, actuel):
        o.fige = True
    m.assets[squelette_pour] = actuel
    m.journaliser = lambda *a: m.journal.append(a)
    m.log = lambda t: m.journaliser("log", t)
    m.log_warning = lambda t: m.journaliser("averti", t)
    m.log_error = lambda t: m.journaliser("erreur", t)
    m.load_asset = lambda chemin: m.assets.get(chemin)
    m.new_object = lambda classe, outer=None, name="None": classe(outer, name)

    def importe(taches):
        for t in taches:
            p = t._p
            f, chemin = p["filename"], f"{p['destination_path']}/{p['destination_name']}"
            assert os.path.isfile(f), f
            assert p["automated"], "une boîte de dialogue bloquerait l'éditeur"
            m.journaliser("importe", os.path.basename(f), chemin)
            if m.pannes.get("import") == p["destination_name"]:
                continue
            if f.endswith(".png"):
                a = m.assets.get(chemin) or Texture2D(name=p["destination_name"])
            else:
                assert cvars["Interchange.FeatureFlags.Import.FBX"] == 0, "Interchange recalculerait les normales"
                o = p["options"]
                d = o._p["skeletal_mesh_import_data"]._p
                assert o._p["import_as_skeletal"] and not o._p["import_materials"] and not d["update_skeleton_reference_pose"]
                assert d["normal_import_method"].endswith("FBXNIM_IMPORT_NORMALS") and d["normal_generation_method"].endswith("MIKK_T_SPACE")
                a = m.assets.get(chemin) or SkeletalMesh(name=p["destination_name"])
                a._p["skeleton"] = o._p["skeleton"]
                noms = m.pannes.get("emplacements", ["M_Garde_Corps", "M_Garde_Armure", "M_Garde_Casque"])
                a._p["materials"] = []
                for n in noms:
                    x = SkeletalMaterial()
                    x._p["material_slot_name"] = n
                    a._p["materials"].append(x)
                a.niveaux, a.constructions, a._p["lod_info"] = [10024], [SkeletalMeshBuildSettings()], [SkeletalMeshLODInfo()]
                a.bornes = Bornes(*m.pannes.get("bornes", (0.0, 187.1)))
            m.assets[chemin] = a

    def cree(nom, dossier, classe, fabrique):
        chemin = f"{dossier}/{nom}"
        assert chemin not in m.assets, f"{chemin} existe déjà"
        m.assets[chemin] = classe(name=nom)
        m.journaliser("cree", chemin)
        return m.assets[chemin]
    outils = types.SimpleNamespace(import_asset_tasks=importe, create_asset=cree)
    m.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: outils)
    m.EditorAssetLibrary = types.SimpleNamespace(
        does_asset_exist=lambda c: c in m.assets,
        save_directory=lambda d, only_if_is_dirty=True, recursive=True: m.journaliser("enregistre", d) or True)

    def noeud(materiau, classe, x=0, y=0):
        n = classe()
        n.materiau = materiau
        m.journaliser("noeud", materiau.get_name(), classe.__name__)
        return n

    def entrees(n):
        if isinstance(n, MaterialExpressionCustom):
            return tuple(e._p["input_name"] for e in n._p["inputs"])
        return ENTREES.get(type(n).__name__, ())

    def relie(de, sortie, vers, entree):
        ok = sortie in SORTIES.get(type(de).__name__, ("",)) and entree in entrees(vers)
        m.liens.append((de.materiau.get_name(), type(de).__name__, sortie, type(vers).__name__, entree, ok))
        return ok

    def sort(de, sortie, propriete):
        ok = sortie in SORTIES.get(type(de).__name__, ("",))
        m.liens.append((de.materiau.get_name(), type(de).__name__, sortie, "sortie", propriete, ok))
        return ok

    def regle(genre):
        def f(mi, nom, valeur, association=None):
            mi.__dict__.setdefault("parametres", {})[nom] = (genre, valeur)
            return True
        return f
    m.MaterialEditingLibrary = types.SimpleNamespace(
        create_material_expression=noeud, connect_material_expressions=relie, connect_material_property=sort,
        delete_all_material_expressions=lambda x: None, recompile_material=lambda x: m.pannes.get("compilation", []),
        set_material_instance_parent=lambda mi, p: mi.__dict__.update(parent=p), update_material_instance=lambda mi: None,
        set_material_instance_texture_parameter_value=regle("texture"), set_material_instance_scalar_parameter_value=regle("scalaire"),
        set_material_instance_vector_parameter_value=regle("couleur"))

    class SkeletalMeshEditorSubsystem:
        @staticmethod
        def import_lod(maillage, i, fichier):
            assert os.path.isfile(fichier) and cvars["Interchange.FeatureFlags.Import.FBX"] == 0
            if m.pannes.get("lod") == i:
                return -1
            valeurs = [10024, 4691, 2072, 790]
            if i < len(maillage.niveaux):
                maillage.niveaux[i] = valeurs[i]
            else:
                maillage.niveaux.append(valeurs[i])
                maillage.constructions.append(SkeletalMeshBuildSettings())
                maillage._p["lod_info"].append(SkeletalMeshLODInfo())
            return i

        @staticmethod
        def get_lod_count(maillage):
            return len(maillage.niveaux)

        @staticmethod
        def get_num_verts(maillage, i):
            return maillage.niveaux[i]

        @staticmethod
        def get_lod_build_settings(maillage, i):
            return maillage.constructions[i]

        @staticmethod
        def set_lod_build_settings(maillage, i, b):
            maillage.constructions[i] = b

        @staticmethod
        def rename_socket(maillage, ancien, nouveau):
            if m.pannes.get("socket"):
                return False
            for s in maillage.sockets:
                if s._p["socket_name"] == ancien:
                    s._p["socket_name"] = nouveau
                    return True
            return False

        @staticmethod
        def assign_physics_asset(maillage, corps):
            maillage._p["physics_asset"] = corps
            return True
    m.SkeletalMeshEditorSubsystem = SkeletalMeshEditorSubsystem
    m.LevelEditorSubsystem = types.SimpleNamespace(is_in_play_in_editor=lambda: m.pannes.get("partie", False))
    m.UnrealEditorSubsystem = types.SimpleNamespace(get_editor_world=lambda: "monde")
    m.get_editor_subsystem = lambda classe: classe

    def console(monde, commande, joueur=None):
        assert monde is not None
        k, v = commande.rsplit(" ", 1)
        assert k in cvars, k
        cvars[k] = int(v)
        m.journaliser("console", commande)
    m.SystemLibrary = types.SimpleNamespace(get_console_variable_int_value=lambda k: cvars[k], execute_console_command=console)
    m.Paths = types.SimpleNamespace(project_saved_dir=lambda: str(dossier_saved), convert_relative_path_to_full=lambda p, base="": os.path.abspath(p))
    return m
