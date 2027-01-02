"""Faux module `unreal`, réduit aux noms publiés par Epic pour l'API Python (documentation 5.8, lue le 30/12/2026).

Il ne remplace pas un essai dans l'éditeur : il attrape les fautes de nom, les propriétés en lecture seule, les
écritures hors du dossier prévu et l'ordre des étapes. Un nom absent d'ici échoue comme il échouerait dans Unreal.
`evalue` calcule une matière en un point, noeud par noeud, pour vérifier que les branchements donnent le bon résultat.
"""
from __future__ import annotations

import math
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
        self.couleurs = False

    # …/python-api/class/SkeletalMesh?application_version=5.5 : « Return whether the mesh has vertex colors »
    def has_vertex_colors(self):
        return self.couleurs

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
# never_stream : …/python-api/class/Texture?application_version=5.7
Texture2D = _classe("Texture2D", srgb=True, compression_settings=None, lod_group=None, flip_green_channel=True, never_stream=False)
MaterialInterface = _classe("MaterialInterface")
Material = _classe("Material", MaterialInterface, two_sided=False, used_with_skeletal_mesh=False, blend_mode=None)
MaterialInstanceConstant = _classe("MaterialInstanceConstant", MaterialInterface)
AssetImportTask = _classe("AssetImportTask", async_=False, automated=False, destination_name="", destination_path="", factory=None, filename="",
                          imported_object_paths=list, options=None, replace_existing=False, replace_existing_settings=False, save=False)
# vertex_color_import_option, vertex_override_color : …/python-api/class/FbxSkeletalMeshImportData?application_version=5.3
FbxSkeletalMeshImportData = _classe(
    "FbxSkeletalMeshImportData", lire="source_data", compute_weighted_normals=True, convert_scene=True, convert_scene_unit=False,
    force_front_x_axis=False, import_mesh_lods=False, import_morph_targets=False, normal_generation_method=None, normal_import_method=None,
    preserve_smoothing_groups=False, threshold_position=0.0, update_skeleton_reference_pose=False, use_t0_as_ref_pose=False,
    vertex_color_import_option="VertexColorImportOption.IGNORE", vertex_override_color=None)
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
# docs.unrealengine.com/en-US/PythonAPI/class/MaterialExpressionTextureCoordinate.html
MaterialExpressionTextureCoordinate = _classe("MaterialExpressionTextureCoordinate", _NOEUD, coordinate_index=0, u_tiling=1.0, v_tiling=1.0, un_mirror_u=False,
                                              un_mirror_v=False)
# …/python-api/class/MaterialExpressionVertexColor?application_version=5.0 ; sorties RGB, R, G, B, A : page « Constant Material Expressions »
MaterialExpressionVertexColor = _classe("MaterialExpressionVertexColor", _NOEUD)
# …/python-api/class/MaterialExpressionPixelDepth?application_version=4.27 ; distance à la caméra : page « Depth Material Expressions »
MaterialExpressionPixelDepth = _classe("MaterialExpressionPixelDepth", _NOEUD)
# …/python-api/class/MaterialExpressionQualitySwitch?application_version=5.3 ; Default, Low, High : page « Utility Material Expressions »
MaterialExpressionQualitySwitch = _classe("MaterialExpressionQualitySwitch", _NOEUD)

CANAUX = ("", "R", "G", "B", "A")
SORTIES = {"MaterialExpressionTextureSampleParameter2D": ("RGB", "R", "G", "B", "A", "RGBA"), "MaterialExpressionVectorParameter": CANAUX,
           "MaterialExpressionVertexColor": CANAUX}
ENTREES = {"MaterialExpressionMultiply": ("A", "B"), "MaterialExpressionLinearInterpolate": ("A", "B", "Alpha"),
           "MaterialExpressionTextureSampleParameter2D": ("UVs",), "MaterialExpressionQualitySwitch": ("Default", "Low", "High", "Medium", "Epic")}


# ---- une matière calculée en un point ----------------------------------------------------------------------------
class V:
    """Vecteur HLSL : opérations terme à terme, canaux lus par leurs lettres. Un canal absent est une faute."""
    def __init__(self, *a):
        self._c = [float(y) for x in a for y in (x._c if isinstance(x, V) else [x])]

    def __getattr__(self, noms):
        try:
            r = [self._c[("rgba" if noms[0] in "rgba" else "xyzw").index(c)] for c in noms]
        except (IndexError, ValueError):
            raise AttributeError(f"canal absent : .{noms} sur {len(self._c)} canaux") from None
        return r[0] if len(r) == 1 else V(*r)

    def _avec(self, o, f):
        b = o._c if isinstance(o, V) else [o] * len(self._c)
        if len(b) != len(self._c):
            raise TypeError(f"{len(self._c)} canaux avec {len(b)}")
        return V(*map(f, self._c, b))

    def __add__(self, o): return self._avec(o, lambda x, y: x + y)
    def __sub__(self, o): return self._avec(o, lambda x, y: x - y)
    def __rsub__(self, o): return self._avec(o, lambda x, y: y - x)
    def __mul__(self, o): return self._avec(o, lambda x, y: x * y)
    def __truediv__(self, o): return self._avec(o, lambda x, y: x / y)
    __radd__, __rmul__ = __add__, __mul__


def _vecteur(n):
    def f(*a):
        v = V(*a)
        if len(v._c) != n:
            raise TypeError(f"float{n} reçoit {len(v._c)} canaux")
        return v
    return f


def _un_a_un(f):
    return lambda x: V(*map(f, x._c)) if isinstance(x, V) else f(x)


HLSL = dict(float2=_vecteur(2), float3=_vecteur(3), float4=_vecteur(4), max=max, sin=math.sin, cos=math.cos, step=lambda a, x: 1.0 if x >= a else 0.0,
            saturate=_un_a_un(lambda x: min(max(x, 0.0), 1.0)), lerp=lambda a, b, t: a + (b - a) * t, dot=lambda a, b: sum(x * y for x, y in zip(a._c, b._c)),
            normalize=lambda v: v * (1 / math.sqrt(sum(x * x for x in v._c))))


def hlsl(texte, entrees):
    """Exécute un noeud Custom : des déclarations, des affectations, puis `return`."""
    v = {**HLSL, **entrees}
    for ligne in texte.replace("\n", " ").split(";"):
        mots = ligne.split(None, 1)
        if not mots:
            continue
        if mots[0] == "return":
            return eval(mots[1].strip(), {"__builtins__": {}}, v)
        genre, reste = (mots[0], mots[1]) if mots[0] in ("float", "float2", "float3", "float4") else ("", ligne)
        nom, calcul = (x.strip() for x in reste.split("=", 1))
        v[nom] = eval(calcul, {"__builtins__": {}}, v)
        if genre and (len(v[nom]._c) if isinstance(v[nom], V) else 1) != int(genre[5:] or 1):
            raise TypeError(f"{genre} {nom} : mauvais nombre de canaux")
    raise ValueError("noeud Custom sans return")


def evalue(m, materiau, propriete, images, sommet=(1, 1, 1, 1), profondeur=100.0, qualite="High", temps=0.0):
    """Valeur d'une sortie de matière. `images[nom, couche d'UV]` : canaux lus de 0 à 1 ; une image absente est une faute."""
    vers = {}
    for de, sortie, noeud, entree in m.branches:
        vers[noeud if isinstance(noeud, tuple) else id(noeud), entree] = (de, sortie)

    def canal(v, sortie):
        v = V(*v)
        return {"": v.rgb, "RGB": v.rgb, "RGBA": v}.get(sortie) or getattr(v, sortie.lower())

    def suit(noeud, entree, defaut):
        x = vers.get((id(noeud), entree))
        return lit(*x) if x else defaut

    def lit(n, sortie):
        p, genre = n._p, type(n).__name__.removeprefix("MaterialExpression")
        if genre == "TextureSampleParameter2D":
            v = list(images[p["texture"].get_name(), int(suit(n, "UVs", 0))])
            if p["sampler_type"].endswith("SAMPLERTYPE_NORMAL"):          # deux canaux gardés, le troisième refait
                v[:2] = [2 * c - 1 for c in v[:2]]
                v[2] = math.sqrt(max(0.0, 1 - v[0] ** 2 - v[1] ** 2))
            return canal(v, sortie)
        if genre == "QualitySwitch":
            return suit(n, qualite, None) if (id(n), qualite) in vers else suit(n, "Default", None)
        if genre == "Custom":
            r = hlsl(p["code"], {e._p["input_name"]: suit(n, e._p["input_name"], None) for e in p["inputs"]})
            assert (len(r._c) if isinstance(r, V) else 1) == int(p["output_type"][-1]), f"{p['description']} : type de sortie"
            return r
        if genre == "Multiply":
            return suit(n, "A", p["const_a"]) * suit(n, "B", p["const_b"])
        if genre == "LinearInterpolate":
            return HLSL["lerp"](suit(n, "A", p["const_a"]), suit(n, "B", p["const_b"]), suit(n, "Alpha", p["const_alpha"]))
        d = p.get("default_value")
        return {"TextureCoordinate": lambda: p["coordinate_index"], "VertexColor": lambda: canal(sommet, sortie), "PixelDepth": lambda: profondeur,
                "Time": lambda: temps, "ScalarParameter": lambda: d, "VectorParameter": lambda: canal((d.r, d.g, d.b, d.a), sortie)}[genre]()
    return lit(*vers[(materiau, "sortie"), propriete])


def module(squelette_pour="/Game/Orea/Acteurs/SK_GardeCendre/SK_GardeCendre", dossier_saved="."):
    """Un faux éditeur neuf : ses assets, son journal et ses pannes provoquées (`m.pannes`)."""
    m = types.ModuleType("unreal")
    m.assets, m.journal, m.pannes, m.liens, m.branches = {}, [], {}, [], []
    cvars = {"Interchange.FeatureFlags.Import.FBX": 1}
    m.cvars = cvars
    for nom in ("SkeletalMeshSocket SkeletalMesh Skeleton PhysicsAsset Texture2D MaterialInterface Material MaterialInstanceConstant AssetImportTask FbxImportUI "
                "CustomInput LinearColor MaterialExpressionTextureSampleParameter2D MaterialExpressionScalarParameter MaterialExpressionVectorParameter "
                "MaterialExpressionMultiply MaterialExpressionLinearInterpolate MaterialExpressionTime MaterialExpressionCustom "
                "MaterialExpressionTextureCoordinate MaterialExpressionVertexColor MaterialExpressionPixelDepth MaterialExpressionQualitySwitch").split():
        setattr(m, nom, globals()[nom])
    m.Vector = Vecteur
    m.FbxFactory, m.MaterialFactoryNew, m.MaterialInstanceConstantFactoryNew = _classe("FbxFactory"), _classe("MaterialFactoryNew"), _classe("MaterialInstanceConstantFactoryNew")
    for nom, valeurs in dict(
            TextureCompressionSettings="TC_DEFAULT TC_NORMALMAP TC_MASKS TC_BC7", FBXNormalGenerationMethod="BUILT_IN MIKK_T_SPACE",
            TextureGroup="TEXTUREGROUP_CHARACTER TEXTUREGROUP_CHARACTER_NORMAL_MAP TEXTUREGROUP_CHARACTER_SPECULAR",
            FBXNormalImportMethod="FBXNIM_COMPUTE_NORMALS FBXNIM_IMPORT_NORMALS FBXNIM_IMPORT_NORMALS_AND_TANGENTS",
            FBXImportType="FBXIT_STATIC_MESH FBXIT_SKELETAL_MESH FBXIT_ANIMATION", CustomMaterialOutputType="CMOT_FLOAT1 CMOT_FLOAT2 CMOT_FLOAT3 CMOT_FLOAT4",
            VertexColorImportOption="IGNORE OVERRIDE REPLACE",            # …/python-api/class/VertexColorImportOption?application_version=5.3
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
                a.couleurs = d["vertex_color_import_option"].endswith("REPLACE") and not m.pannes.get("couleurs")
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
        save_directory=lambda d, only_if_is_dirty=True, recursive=True: m.journaliser("enregistre", d) or True,
        # …/python-api/class/EditorAssetLibrary?application_version=5.6
        save_asset=lambda c, only_if_is_dirty=True: c in m.assets and (m.journaliser("enregistre", c) or True))

    def noeud(materiau, classe, x=0, y=0):
        n = classe()
        n.materiau = materiau
        m.journaliser("noeud", materiau.get_name(), classe.__name__)
        return n

    def entrees(n):
        if isinstance(n, MaterialExpressionCustom):
            return tuple(e._p["input_name"] for e in n._p["inputs"])
        if isinstance(n, MaterialExpressionQualitySwitch):
            return m.pannes.get("qualites", ENTREES["MaterialExpressionQualitySwitch"])
        return ENTREES.get(type(n).__name__, ())

    def relie(de, sortie, vers, entree):
        # « Leave empty to use first input » : …/python-api/class/MaterialEditingLibrary?application_version=5.7
        entree = entree or next(iter(entrees(vers)), "")
        ok = sortie in SORTIES.get(type(de).__name__, ("",)) and entree in entrees(vers)
        m.liens.append((de.materiau.get_name(), type(de).__name__, sortie, type(vers).__name__, entree, ok))
        m.branches.append((de, sortie, vers, entree))
        return ok

    def sort(de, sortie, propriete):
        ok = sortie in SORTIES.get(type(de).__name__, ("",))
        m.liens.append((de.materiau.get_name(), type(de).__name__, sortie, "sortie", propriete, ok))
        m.branches.append((de, sortie, (de.materiau.get_name(), "sortie"), propriete.split(".")[1]))
        return ok

    def regle(genre):
        def f(mi, nom, valeur, association=None):
            mi.__dict__.setdefault("parametres", {})[nom] = (genre, valeur)
            return True
        return f
    m.MaterialEditingLibrary = types.SimpleNamespace(
        create_material_expression=noeud, connect_material_expressions=relie, connect_material_property=sort,
        get_material_expression_input_names=lambda n: list(entrees(n)),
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
