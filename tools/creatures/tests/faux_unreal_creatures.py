"""Le faux éditeur des bêtes : celui des personnages, plus les gestes, les courbes, les poses et le graphe des matières.

Les noms viennent de la documentation Python d'Epic (5.8, lue le 30/12/2026) ; un nom absent d'ici échoue comme il
échouerait dans Unreal. Il ne remplace pas un essai dans l'éditeur, mais il calcule vraiment ce que le script vérifie :
chaque fichier passe par un lecteur, un socket se compose avec son os comme dans Unreal, et une matière ne compile que si
chaque image est lue avec le bon type, chaque entrée reliée et chaque largeur juste.
"""
from __future__ import annotations

import math
import os
import re
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "personnages" / "tests"))

import faux_unreal as F  # noqa: E402

INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"


# ---- places : colonnes d'une rotation, puis position -------------------------------------------------------------------------
def tourne(q, v):
    """`FQuat::RotateVector`."""
    x, y, z, w = q
    croix = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    t = croix((x, y, z), v)
    s = croix((x, y, z), t)
    return tuple(v[k] + 2 * w * t[k] + 2 * s[k] for k in range(3))


class Rotator:
    def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
        self.roll, self.pitch, self.yaw = roll, pitch, yaw

    def colonnes(self):
        """`FRotator::Quaternion` : un autre chemin que celui de prises.py, pour que l'un contrôle l'autre."""
        (sr, cr), (sp, cp), (sy, cy) = ((math.sin(math.radians(a) / 2), math.cos(math.radians(a) / 2)) for a in (self.roll, self.pitch, self.yaw))
        q = cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy
        return [tourne(q, e) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]


class Transform:
    def __init__(self, colonnes, position):
        self._c, self.translation = colonnes, F.Vecteur(*position)

    def transform_direction(self, v):
        return F.Vecteur(*(sum(c[k] * x for c, x in zip(self._c, (v.x, v.y, v.z))) for k in range(3)))

    def compose(self, colonnes, position):
        """Place, dans le monde, de quelque chose qui est à (colonnes, position) dans ce repère."""
        d = lambda v: (lambda r: (r.x, r.y, r.z))(self.transform_direction(F.Vecteur(*v)))
        p, t = d(position), self.translation
        return Transform([d(c) for c in colonnes], (p[0] + t.x, p[1] + t.y, p[2] + t.z))


# ---- assets -------------------------------------------------------------------------------------------------------------------
class SkeletalMeshSocket(F._classe("SkeletalMeshSocket", lire="bone_name socket_name", relative_location=F.Vecteur, relative_rotation=Rotator, relative_scale=None,
                                   force_always_animated=False)):
    def set_socket_parent(self, maillage, os_):
        assert os_ in maillage.os, f"Unreal n'attache rien à un os absent : {os_}"
        self._p["bone_name"] = os_


class Skeleton(F.Skeleton):
    def __init__(self, outer=None, name="None", chemin=""):
        super().__init__(outer, name)
        self.chemin, self.courbes, self.apercu, self.os = chemin, {}, None, []

    def get_path_name(self):
        return self.chemin


class SkeletalMesh(F._classe("SkeletalMesh", F.SkeletalMesh, lire="skeleton thumbnail_info", positive_bounds_extension=F.Vecteur, negative_bounds_extension=F.Vecteur)):
    os: list = []


class AnimSequence(F._classe("AnimSequence", lire="number_of_sampled_frames number_of_sampled_keys sequence_length skeleton", loop=False, enable_root_motion=True,
                             force_root_lock=False, rate_scale=1.0)):
    def __init__(self, outer=None, name="None"):
        super().__init__(outer, name)
        self.courbes, self.pistes, self.marqueurs, self.source, self.a_jour = {}, set(), [], None, False

    def set_retarget_source_asset(self, m):
        self.source, self.a_jour = m, False

    def update_retarget_source_asset_data(self):
        self.a_jour = self.source is not None


Texture2D = F._classe("Texture2D", F.Texture2D, num_cinematic_mip_levels=0, virtual_texture_streaming=False, max_texture_size=0)
FbxAnimSequenceImportData = F._classe(
    "FbxAnimSequenceImportData", lire="source_data", animation_length=None, use_default_sample_rate=False, custom_sample_rate=0, snap_to_closest_frame_boundary=False,
    import_bone_tracks=True, import_custom_attribute=True, remove_redundant_keys=True, do_not_import_curve_with_zero=True, preserve_local_transform=False, convert_scene=True,
    convert_scene_unit=False, force_front_x_axis=False, delete_existing_custom_attribute_curves=False, delete_existing_morph_target_curves=False, import_uniform_scale=1.0)
FbxImportUI = F._classe("FbxImportUI", F.FbxImportUI, lire="file_creator file_units", anim_sequence_import_data=FbxAnimSequenceImportData, override_full_name=True)
AnimPoseEvaluationOptions = F._classe("AnimPoseEvaluationOptions", evaluation_type=None, should_retarget=True, optional_skeletal_mesh=None, extract_root_motion=False,
                                      incorporate_root_motion_into_pose=True, retrieve_additive_as_full_pose=True, evaluate_curves=True)
MaterialStatistics = F._classe("MaterialStatistics", num_interpolator_scalars=0, num_pixel_shader_instructions=0, num_pixel_texture_samples=0, num_samplers=0, num_uv_scalars=0,
                               num_vertex_shader_instructions=0, num_vertex_texture_samples=0, num_virtual_texture_samples=0)

# ---- noeuds de matière ---------------------------------------------------------------------------------------------------------
_REGLAGE = dict(parameter_name="", group="", sort_priority=32)
MaterialExpressionTextureSampleParameter2D = F._classe("MaterialExpressionTextureSampleParameter2D", F._NOEUD, texture=None, sampler_type=None, sampler_source=None, **_REGLAGE)
MaterialExpressionScalarParameter = F._classe("MaterialExpressionScalarParameter", F._NOEUD, default_value=0.0, slider_min=0.0, slider_max=0.0, **_REGLAGE)
MaterialExpressionVectorParameter = F._classe("MaterialExpressionVectorParameter", F._NOEUD, default_value=None, **_REGLAGE)
MaterialExpressionTextureCoordinate = F._classe("MaterialExpressionTextureCoordinate", F._NOEUD, coordinate_index=0, u_tiling=1.0, v_tiling=1.0)
MaterialExpressionFresnel = F._classe("MaterialExpressionFresnel", F._NOEUD, exponent=5.0, base_reflect_fraction=0.04)
MaterialExpressionConstant = F._classe("MaterialExpressionConstant", F._NOEUD, r=0.0)
MaterialExpressionQualitySwitch = F._classe("MaterialExpressionQualitySwitch", F._NOEUD)
ENTREES = {"MaterialExpressionTextureSampleParameter2D": ("UVs", "Tex", "Apply View MipBias"), "MaterialExpressionFresnel": ("ExponentIn", "BaseReflectFractionIn", "Normal"),
           "MaterialExpressionQualitySwitch": ("Default", "Low", "High", "Medium", "Epic"), **F.ENTREES}
LARGEURS = {"RGB": 3, "R": 1, "G": 1, "B": 1, "A": 1, "RGBA": 4}
SORTIES = {"MP_BASE_COLOR": 3, "MP_NORMAL": 3, "MP_EMISSIVE_COLOR": 3, "MP_ROUGHNESS": 1, "MP_METALLIC": 1, "MP_AMBIENT_OCCLUSION": 1}
HLSL = set("float float2 float3 float4 return dot lerp saturate max min cos sin normalize r g b x y z w".split())


def genre_de_lecture(t):
    """Le type qu'Unreal exige du noeud qui lit cette image (`GetSamplerTypeForTexture`)."""
    c, srgb = t._p["compression_settings"].split(".")[1], t._p["srgb"]
    return {"TC_NORMALMAP": "SAMPLERTYPE_NORMAL", "TC_MASKS": "SAMPLERTYPE_MASKS"}.get(c, "SAMPLERTYPE_COLOR" if srgb else "SAMPLERTYPE_LINEAR_COLOR")


class Compilateur:
    """Parcourt le graphe depuis ses sorties. Les mêmes fautes que l'éditeur, avec la même sévérité."""

    def __init__(self, materiau):
        self.m, self.vus, self.erreurs, self.encours = materiau, {}, [], set()

    def rend(self):
        for p, voulue in SORTIES.items():
            if p not in self.m.sorties:
                self.erreurs.append(f"{p} n'est pas reliée")
            elif self.largeur(*self.m.sorties[p]) != voulue:
                self.erreurs.append(f"{p} reçoit {self.largeur(*self.m.sorties[p])} valeurs au lieu de {voulue}")
        images = [n for n in self.vus if isinstance(n, MaterialExpressionTextureSampleParameter2D)]
        if len(images) > 16:
            self.erreurs.append(f"{len(images)} images, Unreal en lit 16")
        noms = [n._p["parameter_name"] for n in self.m.noeuds if "parameter_name" in n._p]
        if len(noms) != len(set(noms)):
            self.erreurs.append("deux réglages portent le même nom")
        return self.erreurs

    def commune(self, n, largeurs):
        l = {x for x in largeurs if x != 1}
        if len(l) > 1:
            self.erreurs.append(f"{type(n).__name__} mélange des valeurs de largeurs {sorted(l)}")
        return max(l, default=1)

    def largeur(self, n, sortie):
        if n in self.encours:
            self.erreurs.append("le graphe tourne en rond")
            return 1
        if n not in self.vus:
            self.encours.add(n)
            self.vus[n] = self._entrees(n)
            self.encours.discard(n)
        r = self.vus[n]
        return LARGEURS.get(sortie, r) if isinstance(n, (MaterialExpressionTextureSampleParameter2D, MaterialExpressionVectorParameter)) else r

    def _entrees(self, n):
        l = {k: self.largeur(*v) for k, v in n.liens.items()}
        if isinstance(n, MaterialExpressionTextureSampleParameter2D):
            t = n._p["texture"]
            if t is None:
                self.erreurs.append(f"{n._p['parameter_name']} n'a pas d'image")
            elif not n._p["sampler_type"].endswith("." + genre_de_lecture(t)):
                self.erreurs.append(f"{n._p['parameter_name']} est lue comme {n._p['sampler_type']}, son image est {genre_de_lecture(t)}")
            if l.get("UVs", 2) != 2:
                self.erreurs.append(f"{n._p['parameter_name']} reçoit {l['UVs']} coordonnées")
            return 3
        if isinstance(n, MaterialExpressionVectorParameter):
            return 3
        if isinstance(n, MaterialExpressionTextureCoordinate):
            return 2
        if isinstance(n, F.MaterialExpressionMultiply):
            return self.commune(n, l.values())
        if isinstance(n, F.MaterialExpressionLinearInterpolate):
            if l.get("Alpha", 1) != 1:
                self.erreurs.append("la part d'un mélange doit être un seul nombre")
            return self.commune(n, [l.get("A", 1), l.get("B", 1)])
        if isinstance(n, MaterialExpressionQualitySwitch):
            if "Default" not in l:
                self.erreurs.append("un choix de qualité n'a pas de cas normal")
            if len(set(l.values())) > 1:
                self.erreurs.append("un choix de qualité mélange deux largeurs")
            return l.get("Default", 1)
        if isinstance(n, F.MaterialExpressionCustom):
            noms = [e._p["input_name"] for e in n._p["inputs"]]
            absents = [x for x in noms if x not in l]
            if absents:
                self.erreurs.append(f"« {n._p['description']} » : entrées non reliées, {absents}")
            code = n._p["code"]
            locales = set(re.findall(r"\bfloat[234]?\s+([A-Za-z_]\w*)", code))
            inconnus = set(re.findall(r"(?<![\w.])[A-Za-z_]\w*", code)) - HLSL - locales - set(noms)
            if inconnus:
                self.erreurs.append(f"« {n._p['description']} » emploie des noms inconnus, {sorted(inconnus)}")
            inutiles = [x for x in noms if not re.search(rf"(?<![\w.]){x}\b", code)]
            if inutiles:
                self.erreurs.append(f"« {n._p['description']} » ne lit pas {inutiles}")
            return int(n._p["output_type"][-1])
        return 1


def matieres(m):
    """`MaterialEditingLibrary`, avec un vrai graphe derrière."""
    def noeud(materiau, classe, x=0, y=0):
        n = classe()
        n.liens, n.materiau = {}, materiau
        materiau.noeuds.append(n)
        return n

    def entrees(n):
        if isinstance(n, F.MaterialExpressionCustom):
            return tuple(e._p["input_name"] for e in n._p["inputs"])
        return ENTREES.get(type(n).__name__, ())

    def bonne_sortie(n, s):
        return s in F.SORTIES.get(type(n).__name__, ("",))

    def relie(de, sortie, vers, entree):
        noms = entrees(vers)
        entree = entree or (noms[0] if noms else "")
        if entree in m.pannes.get("entrees_inconnues", ()) or not bonne_sortie(de, sortie) or entree not in noms:
            return False
        vers.liens[entree] = (de, sortie)
        return True

    def sort(de, sortie, propriete):
        if not bonne_sortie(de, sortie):
            return False
        de.materiau.sorties[propriete.split(".")[1]] = (de, sortie)
        return True

    def vide(materiau):
        materiau.noeuds, materiau.sorties = [], {}

    def retire(materiau, n):
        materiau.noeuds.remove(n)

    def compile_(materiau):
        return m.pannes.get("compilation") or Compilateur(materiau).rend()

    def reglages(mi, classe):
        return {n._p["parameter_name"]: n for n in mi.parent.noeuds if isinstance(n, classe)}

    def regle(classe):
        def f(mi, nom, valeur, association=None):
            if nom not in reglages(mi, classe):
                return False                                 # Unreal n'en dit pas plus : au script de relire
            if classe is MaterialExpressionTextureSampleParameter2D:
                n = reglages(mi, classe)[nom]
                assert n._p["sampler_type"].endswith("." + genre_de_lecture(valeur)), f"{nom} : image d'un autre genre"
            mi.__dict__.setdefault("parametres", {})[nom] = valeur
            return True
        return f

    def lit(classe, defaut):
        def f(mi, nom, association=None):
            n = reglages(mi, classe).get(nom)
            return mi.__dict__.get("parametres", {}).get(nom, n._p[defaut] if n else (F.LinearColor() if classe is MaterialExpressionVectorParameter else None if defaut == "texture" else 0.0))
        return f

    def mesure(materiau):
        s = MaterialStatistics()
        n = sum(isinstance(x, MaterialExpressionTextureSampleParameter2D) for x in materiau.noeuds)
        s._p.update(num_pixel_shader_instructions=10 * len(materiau.noeuds), num_samplers=n, num_pixel_texture_samples=n)
        return s
    T, S, V = MaterialExpressionTextureSampleParameter2D, MaterialExpressionScalarParameter, MaterialExpressionVectorParameter
    return types.SimpleNamespace(
        create_material_expression=noeud, connect_material_expressions=relie, connect_material_property=sort, delete_all_material_expressions=vide,
        delete_material_expression=retire, recompile_material=compile_, get_statistics=mesure,
        set_material_instance_parent=lambda mi, p: mi.__dict__.update(parent=p), update_material_instance=lambda mi: None,
        clear_all_material_instance_parameters=lambda mi: mi.__dict__.update(parametres={}),
        set_material_instance_texture_parameter_value=regle(T), set_material_instance_scalar_parameter_value=regle(S), set_material_instance_vector_parameter_value=regle(V),
        get_material_instance_texture_parameter_value=lit(T, "texture"), get_material_instance_scalar_parameter_value=lit(S, "default_value"),
        get_material_instance_vector_parameter_value=lit(V, "default_value"))


def courbes(m):
    """`AnimationLibrary` : courbes, marqueurs et métadonnées du squelette."""
    def ajoute(s, nom, genre=None, meta=False):
        assert nom not in s.courbes, f"la courbe {nom} existe déjà"
        s.courbes[nom] = []

    def cles(s, nom, temps, valeurs):
        assert nom in s.courbes and len(temps) == len(valeurs) and list(temps) == sorted(set(temps))
        s.courbes[nom] = [] if m.pannes.get("courbe") else list(zip(temps, valeurs))

    def valeur(s, nom, t):
        c = s.courbes[nom]
        if not c:
            return 0.0
        for (a, x), (b, y) in zip(c, c[1:]):
            if a <= t <= b:
                return x + (y - x) * (t - a) / (b - a)
        return c[0][1] if t < c[0][0] else c[-1][1]

    def meta(sq, nom, transact=True):
        neuf = nom not in sq.courbes
        sq.courbes.setdefault(nom, False)
        return neuf

    def matiere(sq, nom, vrai):
        if nom in sq.courbes and not m.pannes.get("meta"):
            sq.courbes[nom] = vrai

    def marqueur(s, nom, t, piste):
        assert piste in s.pistes, f"piste inconnue : {piste}"
        assert 0 <= t <= s._p["sequence_length"], "marqueur hors du geste"
        s.marqueurs.append((nom, t, piste))
    return types.SimpleNamespace(
        add_curve=ajoute, add_float_curve_keys=cles, does_curve_exist=lambda s, nom, genre: nom in s.courbes, get_float_value_at_time=valeur,
        remove_curve=lambda s, nom, remove_name_from_skeleton=False: s.courbes.pop(nom), add_curve_meta_data=meta, set_curve_meta_data_material=matiere,
        get_curve_meta_data_material=lambda sq, nom: sq.courbes.get(nom, False), add_animation_sync_marker=marqueur,
        set_skeleton_preview_mesh=lambda sq, x, mark_as_dirty=True: setattr(sq, "apercu", x),
        is_valid_anim_notify_track_name=lambda s, nom: nom in s.pistes, add_animation_notify_track=lambda s, nom, track_color=None: s.pistes.add(nom),
        remove_animation_sync_markers_by_track=lambda s, piste: s.__dict__.update(marqueurs=[x for x in s.marqueurs if x[2] != piste]))


def poses(m):
    """`AnimPoseExtensions` : un os par sa clé, un socket par son os."""
    def prend(seq, t, options):
        i = t * seq.cadence
        assert abs(i - round(i)) < 1e-3, "le script doit demander des instants qui tombent sur une image"
        maillage = options._p["optional_skeletal_mesh"]
        return types.SimpleNamespace(os=seq.poses[min(round(i), len(seq.poses) - 1)], sockets={s._p["socket_name"]: s for s in (maillage.sockets if maillage else [])})

    def socket(pose, nom, space="AnimPoseSpaces.LOCAL"):
        assert space.endswith("WORLD"), "un point d'accroche se compare dans le monde"
        s = pose.sockets[nom]
        *c, t = pose.os[s._p["bone_name"]]
        r = Rotator() if m.pannes.get("rotation") else s._p["relative_rotation"]
        p = s._p["relative_location"]
        return Transform([tuple(x) for x in c], t).compose(r.colonnes(), (p.x, p.y, p.z))
    return types.SimpleNamespace(get_anim_pose_at_time=prend, get_socket_names=lambda pose: list(pose.sockets), get_socket_pose=socket)


def module(dossier_saved, lecteur):
    """Un éditeur neuf. `lecteur(chemin)` dit ce qu'Unreal trouverait dans un FBX, déjà dans son repère :

    un maillage : dict(bornes=(bas, haut), sommets=n, emplacements=[…], os=[…]) ;
    une animation : dict(cadence=n, poses=[{os: (axe X, axe Y, axe Z, position)}, …]).
    """
    m = F.module(squelette_pour="/Game/Aelyra/Autre/SK_Autre", dossier_saved=dossier_saved)
    for c in (SkeletalMeshSocket, Skeleton, SkeletalMesh, AnimSequence, Texture2D, FbxImportUI, AnimPoseEvaluationOptions, MaterialExpressionTextureSampleParameter2D,
              MaterialExpressionScalarParameter, MaterialExpressionVectorParameter, MaterialExpressionTextureCoordinate, MaterialExpressionFresnel,
              MaterialExpressionConstant, MaterialExpressionQualitySwitch, Rotator):
        setattr(m, c.__name__, c)
    for nom, valeurs in dict(FBXAnimationLengthImportType="FBXALIT_EXPORTED_TIME FBXALIT_ANIMATED_KEY FBXALIT_SET_RANGE", AnimPoseSpaces="LOCAL WORLD",
                             RawCurveTrackTypes="RCT_FLOAT RCT_VECTOR RCT_TRANSFORM").items():
        setattr(m, nom, F.EnumFaux(nom, valeurs))
    m.MaterialEditingLibrary, m.AnimationLibrary, m.AnimPoseExtensions = matieres(m), courbes(m), poses(m)

    def pose_maillage(a, f, o):
        d = o._p["skeletal_mesh_import_data"]._p
        assert o._p["import_as_skeletal"] and not o._p["import_materials"] and not d["update_skeleton_reference_pose"] and not d["convert_scene_unit"]
        assert d["normal_import_method"].endswith("FBXNIM_IMPORT_NORMALS") and d["normal_generation_method"].endswith("MIKK_T_SPACE")
        a.os, sk = f["os"], o._p["skeleton"]
        if sk is None:
            chemin = f"{a.chemin}_Skeleton"
            sk = m.assets[chemin] = Skeleton(name=chemin.rsplit("/", 1)[1], chemin=chemin)
            sk.os = list(f["os"])
        assert set(f["os"]) <= set(sk.os), "Unreal refuse un squelette qui n'a pas ces os"
        a._p["skeleton"], a._p["materials"] = sk, []
        for n in m.pannes.get("emplacements", f["emplacements"]):
            x = F.SkeletalMaterial()
            x._p["material_slot_name"] = n
            a._p["materials"].append(x)
        a.niveaux, a.constructions, a._p["lod_info"] = [f["sommets"]], [F.SkeletalMeshBuildSettings()], [F.SkeletalMeshLODInfo()]
        a.bornes = types.SimpleNamespace(origin=F.Vecteur(*((x + y) / 2 for x, y in zip(*f["bornes"]))), box_extent=F.Vecteur(*((y - x) / 2 for x, y in zip(*f["bornes"]))))

    def pose_animation(a, f, o):
        d = o._p["anim_sequence_import_data"]._p
        assert o._p["import_animations"] and not o._p["import_mesh"] and o._p["skeleton"] is not None
        assert d["animation_length"].endswith("FBXALIT_EXPORTED_TIME") and not d["remove_redundant_keys"] and d["custom_sample_rate"] == f["cadence"]
        n = len(f["poses"])
        a._p.update(skeleton=o._p["skeleton"], number_of_sampled_keys=n, number_of_sampled_frames=n - 1, sequence_length=(n - 1) / f["cadence"])
        a.cadence, a.poses = f["cadence"], f["poses"]

    def importe(taches):
        for t in taches:
            p = t._p
            chemin = f"{p['destination_path']}/{p['destination_name']}"
            assert os.path.isfile(p["filename"]), p["filename"]
            assert p["automated"], "une boîte de dialogue bloquerait l'éditeur"
            m.journaliser("importe", os.path.basename(p["filename"]), chemin)
            if m.pannes.get("import") == p["destination_name"]:
                continue
            if p["filename"].endswith(".png"):
                a = m.assets.get(chemin) or Texture2D(name=p["destination_name"])
            else:
                assert m.cvars[INTERCHANGE] == 0, "Interchange recalculerait les normales"
                f, genre = lecteur(p["filename"]), p["options"]._p["mesh_type_to_import"].rsplit("_", 1)[1]
                classe, remplit = (AnimSequence, pose_animation) if genre == "ANIMATION" else (SkeletalMesh, pose_maillage)
                assert ("poses" in f) == (genre == "ANIMATION"), "le script se trompe de sorte de fichier"
                a = m.assets.get(chemin) or classe(name=p["destination_name"])
                a.chemin = chemin
                remplit(a, f, p["options"])
            m.assets[chemin] = a
    outils = m.AssetToolsHelpers.get_asset_tools()
    outils.import_asset_tasks = importe
    cree = outils.create_asset

    def neuf(nom, dossier, classe, fabrique):
        a = cree(nom, dossier, classe, fabrique)
        if classe is m.Material:
            a.noeuds, a.sorties = [], {}
        return a
    outils.create_asset = neuf

    class SkeletalMeshEditorSubsystem(m.SkeletalMeshEditorSubsystem):
        @staticmethod
        def import_lod(maillage, i, fichier):
            assert m.cvars[INTERCHANGE] == 0
            f = lecteur(fichier)
            if m.pannes.get("lod") == i:
                return -1
            assert set(f["os"]) == set(maillage.os), "ce niveau n'a pas les mêmes os"
            if i < len(maillage.niveaux):
                maillage.niveaux[i] = f["sommets"]
            else:
                assert i == len(maillage.niveaux), "un niveau de détail est sauté"
                maillage.niveaux.append(f["sommets"])
                maillage.constructions.append(F.SkeletalMeshBuildSettings())
                maillage._p["lod_info"].append(F.SkeletalMeshLODInfo())
            return i

        @staticmethod
        def create_physics_asset(maillage, set_to_mesh=True, lod_index=0):
            if m.pannes.get("physique"):
                return None
            chemin = f"{maillage.chemin}_PhysicsAsset"
            a = m.assets[chemin] = F.PhysicsAsset(name=chemin.rsplit("/", 1)[1])
            if set_to_mesh:
                maillage._p["physics_asset"] = a
            return a
    m.SkeletalMeshEditorSubsystem = SkeletalMeshEditorSubsystem
    return m
