"""Importe les habitants d'Oréa dans Unreal 5.9 : textures, matières, modèles, gestes et Blueprint d'animation.

À lancer dans l'éditeur, hors jeu, avec le dossier produit par `habitants.export` :

    py "C:/chemin/importe_habitants.py" "C:/chemin/quai"                         tout, un fichier par image d'éditeur
    py "C:/chemin/importe_habitants.py" "C:/chemin/quai" ids=seuillan,perluise   quelques personnes seulement

Tout est créé sous /Game/Orea/Habitants. Aucun autre asset n'est modifié, enregistré ni supprimé. Relancer le script
reprend là où il s'était arrêté : ce qui est déjà importé avec la même empreinte n'est pas refait. Chaque étape est
enregistrée dès qu'elle est contrôlée. Le bilan est dans Saved/Habitants/import.json et la fiche que lit le jeu
dans Content/Orea/Habitants/Habitants.json.
"""
import hashlib
import json
import os
import re
import struct
import sys
import time

import unreal as u

DOSSIER = "/Game/Orea/Habitants"
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
CONSTRUCTION = dict(recompute_normals=False, compute_weighted_normals=False, recompute_tangents=True, use_mikk_t_space=True, remove_degenerates=False)
MATIERES = ("Etoffe", "Peau", "Poils", "Yeux", "Garnitures")
DEBORD = (35.0, 35.0, 30.0)                 # un bras levé ne doit pas sortir de la boîte qui décide si on dessine la personne
FONDU = 0.35                                # passage d'un geste à l'autre, en secondes
VARIABLES = {"Geste": "int", "Allure": "float", "Depart": "float", "Regard": "vector", "RegardPoids": "float", "RegardCou": "float"}
MARQUE = "HabitantsEmpreinte"

bilan = {"termine": False, "erreurs": [], "avertissements": [], "etapes": [], "maillages": {}, "secondes": {}}


def note(texte):
    bilan["etapes"].append(texte)
    u.log("[habitants] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[habitants] " + texte)


def refuse(texte):
    bilan["erreurs"].append(texte)
    u.log_error("[habitants] " + texte)


# ---- fichiers ---------------------------------------------------------------------------------------------------
def empreinte(chemin):
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image. Même calcul que export.empreinte."""
    with open(chemin, "rb") as f:
        b = f.read()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return hashlib.sha256(b).hexdigest()
    h, i, dernier = hashlib.sha256(), 8, b""
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            return "tronqué"
        if dernier in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest() if dernier == b"IEND" else "tronqué"


def source(dossier, rapport, nom):
    """Chemin d'un fichier livré, refusé s'il sort du dossier, manque ou a changé depuis le rapport."""
    if nom not in rapport["sha256"] or os.path.isabs(nom) or ".." in nom.split("/"):
        raise ValueError(f"fichier absent du rapport : {nom}")
    chemin = os.path.join(dossier, *nom.split("/"))
    if empreinte(chemin) != rapport["sha256"][nom]:
        raise ValueError(f"{nom} est incomplet ou modifié")
    return chemin


def existe(nom):
    return u.EditorAssetLibrary.does_asset_exist(f"{DOSSIER}/{nom}")


def charge(nom):
    return u.load_asset(f"{DOSSIER}/{nom}") if existe(nom) else None


def a_jour(asset, signe):
    return asset is not None and u.EditorAssetLibrary.get_metadata_tag(asset, MARQUE) == signe


def signe_et_enregistre(asset, signe):
    u.EditorAssetLibrary.set_metadata_tag(asset, MARQUE, signe)
    if not u.EditorAssetLibrary.save_loaded_asset(asset, False):
        raise RuntimeError(f"{asset.get_name()} n'a pas pu être enregistré")


def tache(fichier, nom, options=None, fabrique=None):
    t = u.AssetImportTask()
    sous, _, court = nom.rpartition("/")
    for k, v in dict(filename=fichier, destination_path=f"{DOSSIER}/{sous}" if sous else DOSSIER, destination_name=court, automated=True,
                     replace_existing=True, replace_existing_settings=True, save=False, options=options, factory=fabrique).items():
        if v is not None:
            t.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = charge(nom)
    if a is None:
        raise RuntimeError(f"{nom} n'a pas été importé")
    return a


def existant_ou(nom, classe, fabrique):
    a = charge(nom)
    if a is None:
        sous, _, court = nom.rpartition("/")
        a = u.AssetToolsHelpers.get_asset_tools().create_asset(court, f"{DOSSIER}/{sous}" if sous else DOSSIER, classe, fabrique)
        if a is None:
            raise RuntimeError(f"{nom} : création refusée")
    if not isinstance(a, classe):
        raise RuntimeError(f"{nom} existe déjà et n'est pas du bon type")
    return a


# ---- textures ----------------------------------------------------------------------------------------------------
def texture(fichier, signe, nom, genre):
    """genre : couleur, peau, normale, masque, poils, yeux ou ajoure (couleur à trous)."""
    t = charge(nom)
    if a_jour(t, signe):
        return t
    C, G = u.TextureCompressionSettings, u.TextureGroup
    srgb, compression, groupe = {
        "couleur": (True, C.TC_DEFAULT, G.TEXTUREGROUP_CHARACTER), "peau": (True, C.TC_BC7, G.TEXTUREGROUP_CHARACTER),
        "yeux": (True, C.TC_BC7, G.TEXTUREGROUP_CHARACTER), "ajoure": (True, C.TC_BC7, G.TEXTUREGROUP_CHARACTER), "normale": (False, C.TC_NORMALMAP, G.TEXTUREGROUP_CHARACTER_NORMAL_MAP),
        "masque": (False, C.TC_MASKS, G.TEXTUREGROUP_CHARACTER_SPECULAR), "poils": (False, C.TC_BC7, G.TEXTUREGROUP_CHARACTER)}[genre]
    t = tache(fichier, nom)
    t.set_editor_property("compression_settings", compression)
    t.set_editor_property("srgb", srgb)                              # après la compression, qui peut le changer
    t.set_editor_property("lod_group", groupe)
    if genre == "normale":
        t.set_editor_property("flip_green_channel", False)           # déjà en convention DirectX
    if genre in ("poils", "ajoure"):                                 # mèches et franges ne s'éclaircissent pas en s'éloignant
        try:
            t.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            t.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.33))
        except Exception as e:
            averti(f"{nom} : couverture des mips à régler à la main ({e})")
    signe_et_enregistre(t, signe)
    return t


def pile(nom, textures, signe):
    """Empile des carreaux d'étoffe de même taille en une texture à couches."""
    t = charge(nom)
    if a_jour(t, signe):
        return t
    t = existant_ou(nom, u.Texture2DArray, u.Texture2DArrayFactory())
    t.set_editor_property("source_textures", textures)
    for k in ("compression_settings", "srgb", "lod_group"):
        t.set_editor_property(k, textures[0].get_editor_property(k))
    vu = len(t.get_editor_property("source_textures"))
    if vu != len(textures):
        raise RuntimeError(f"{nom} : {vu} couches au lieu de {len(textures)}")
    signe_et_enregistre(t, signe)
    return t


def communs(dossier, rapport):
    """Ce que tous partagent : mèches, yeux, planche de mercerie, carreaux d'étoffe et grain de peau."""
    r = {}
    S = rapport["sha256"]
    for nom, genre in (("T_Hab_Poils", "poils"), ("T_Hab_Yeux", "yeux"), ("T_Hab_Mercerie_BC", "ajoure"), ("T_Hab_Mercerie_N", "normale"), ("T_Hab_Mercerie_ORM", "masque")):
        f = f"communs/{nom}.png"
        r[nom] = texture(source(dossier, rapport, f), S[f], "Communs/" + nom, genre)
    n = len(rapport["carreaux"])
    for lettre, genre in (("N", "normale"), ("D", "masque")):
        L = []
        for k in range(n):
            f = f"communs/T_Hab_Carreau{k}_{lettre}.png"
            L.append((texture(source(dossier, rapport, f), S[f], f"Communs/T_Hab_Carreau{k}_{lettre}", genre), S[f]))
        r["Tissu" + lettre] = pile(f"Communs/TA_Hab_Tissu_{lettre}", [t for t, _ in L[:8]], hashlib.sha256("".join(s for _, s in L[:8]).encode()).hexdigest())
        r["Pores" + lettre] = L[rapport["carreaux"]["peau"]["rang"]][0]
    note("textures communes prêtes")
    return r


# ---- matières ------------------------------------------------------------------------------------------------------
COUCHE = "return float3(UV, floor(C.r * 255.0 / 16.0 + 0.01));"
ETOFFE_C = """float tissu = 1.0 - O.b;
float3 c = B * (1.0 + 0.9 * (D.r - 0.5) * tissu) * (1.0 + 0.5 * (D.b - 1.0));
return c * lerp(1.0, 0.55, saturate(M) * tissu);"""
ETOFFE_R = """float r = O.g + 0.3 * (D.g - 0.5);
return saturate(lerp(r, r * 0.52, saturate(M))).xxx;"""
ETOFFE_N = "return normalize(float3(N.xy + T.xy * (1.0 - O.b), N.z));"
PEAU_C = "return B * (1.0 + 0.55 * (D.r - 0.5)) * (1.06 + 0.22 * (D.b - 1.0)) * lerp(1.0, 0.9, saturate(M));"
PEAU_R = "return saturate((O.g + 0.9 * (D.g - 0.5)) * lerp(1.0, 0.55, saturate(M))).xxx;"
PEAU_N = "return normalize(float3(N.xy + T.xy, N.z));"
# L'ombrage Hair d'Unreal diffuse la racine carrée de la couleur : on la lui donne au carré pour retrouver la teinte voulue.
POILS_C = """float k = (0.28 + 0.95 * A.r) * (0.62 + 0.55 * A.g) * (0.72 + 0.5 * C.r) * (0.62 + 0.75 * C.g);
float3 c = lerp(float3(0.020, 0.016, 0.013), K * k, saturate(C.b)) * lerp(1.0, 0.75, saturate(M) * saturate(C.b));
return min(7.0 * c * c, 0.92);"""
# Son entrée « Normal » attend le sens du cheveu, vers la racine : l'axe vert de la texture, qui descend, à l'envers.
POILS_T = """float3 t = float3((2.0 * A.b - 1.0) * 1.6 * saturate(C.b), -S, (A.g - 0.5) * 0.45 * saturate(C.b));
return normalize(t) * F;"""
# Entre deux mèches, le creux ne renvoie pas le soleil : sans cela, des cheveux noirs ont l'air découpés dans du papier.
POILS_S = "return (0.55 * lerp(0.10, 1.0, A.r * A.r) * lerp(0.30, 1.0, C.g * C.g)).xxx;"
POILS_R = "return ((0.34 + 0.16 * A.g) * lerp(1.0, 0.6, saturate(M))).xxx;"
# Bord tramé : l'anticrénelage temporel en fait un fondu. Les ombres gardent le bord net, sinon elles scintillent.
POILS_A = """#if SHADOW_DEPTH_SHADER
return A.xxx;
#else
float2 p = Parameters.SvPosition.xy + 5.588238 * float(View.StateFrameIndexMod8);
float n = frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715))));
return (A + (n - 0.5) * T).xxx;
#endif"""
GARNI_C = "return B * C * C * lerp(0.7, 1.0, J) * lerp(1.0, 0.75, saturate(M) * (1.0 - O.b));"
GARNI_R = "return (O.g * lerp(1.0, 0.6, saturate(M))).xxx;"
YEUX_C = "return B * C.g;"
YEUX_R = "return (0.06 + 0.28 * C.b).xxx;"


class Graphe:
    """Petit écrivain de matière : chaque nœud est créé puis relié, et un lien refusé arrête tout."""

    def __init__(self, nom, deux_faces=False, masque=False, ombrage=None):
        self.lib = u.MaterialEditingLibrary
        self.nom, self.y = nom, -900
        self.m = existant_ou(nom, u.Material, u.MaterialFactoryNew())
        self.lib.delete_all_material_expressions(self.m)
        for k, v in dict(two_sided=deux_faces, used_with_skeletal_mesh=True, used_with_morph_targets=True,
                         blend_mode=u.BlendMode.BLEND_MASKED if masque else u.BlendMode.BLEND_OPAQUE).items():
            self.m.set_editor_property(k, v)
        if masque:
            self.m.set_editor_property("opacity_mask_clip_value", 0.33)
        if ombrage is not None:
            self.m.set_editor_property("shading_model", ombrage)

    def noeud(self, classe, x=-700, **proprietes):
        n = self.lib.create_material_expression(self.m, classe, x, self.y)
        if n is None:
            raise RuntimeError(f"{self.nom} : nœud refusé, {classe}")
        self.y += 170
        for k, v in proprietes.items():
            n.set_editor_property(k, v)
        return n

    def lie(self, de, sortie, vers, *entrees):
        if not any(self.lib.connect_material_expressions(de, sortie, vers, e) for e in entrees):
            raise RuntimeError(f"{self.nom} : lien refusé, {sortie or 'sortie'} vers {entrees}")

    def sort(self, de, sortie, propriete):
        if not self.lib.connect_material_property(de, sortie, propriete):
            raise RuntimeError(f"{self.nom} : sortie de matière refusée, {propriete}")

    def texture(self, nom, defaut, genre, uv=None, pile_=False):
        classe = u.MaterialExpressionTextureSampleParameter2DArray if pile_ else u.MaterialExpressionTextureSampleParameter2D
        n = self.noeud(classe, -1100, parameter_name=nom, texture=defaut, sampler_type=genre)
        if uv is not None:
            self.lie(uv, "", n, "UVs", "Coordinates")
        return n

    def code(self, texte, description, entrees):
        liste = []
        for nom in entrees:
            e = u.CustomInput()
            e.set_editor_property("input_name", nom)
            liste.append(e)
        n = self.noeud(u.MaterialExpressionCustom, -500, code=texte, description=description, inputs=liste, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for nom, (de, sortie) in entrees.items():
            self.lie(de, sortie, n, nom)
        return n

    def pluie(self):
        return self.noeud(u.MaterialExpressionScalarParameter, -1100, parameter_name="Mouille", default_value=0.0)

    def fini(self, signe):
        rendu = self.lib.recompile_material(self.m)                  # la liste des erreurs selon la version, sinon rien
        if rendu:
            raise RuntimeError(f"{self.nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
        signe_et_enregistre(self.m, signe)
        return self.m


def matieres(tx, defaut):
    """Cinq matières maîtresses. `defaut` : textures d'une personne, pour que les nœuds aient une image valable."""
    S, P, M = u.MaterialSamplerType, u.MaterialProperty, u.MaterialShadingModel
    signe = empreinte(os.path.abspath(__file__))
    faites = {n: charge("Matieres/M_Habitant_" + n) for n in MATIERES}
    if all(a_jour(m, signe) for m in faites.values()):
        return faites
    uv1 = lambda g: g.noeud(u.MaterialExpressionTextureCoordinate, -1500, coordinate_index=1)
    coul = lambda g: g.noeud(u.MaterialExpressionVertexColor, -1500)
    r = {}
    for nom, piece, code_c, code_r, code_n, ombrage in (("Etoffe", "Etoffe", ETOFFE_C, ETOFFE_R, ETOFFE_N, None),
                                                        ("Peau", "Peau", PEAU_C, PEAU_R, PEAU_N, M.MSM_SUBSURFACE_PROFILE)):
        g = Graphe("Matieres/M_Habitant_" + nom, deux_faces=nom == "Etoffe", ombrage=ombrage)
        b = g.texture("BC", defaut[piece, "BC"], S.SAMPLERTYPE_COLOR)
        n = g.texture("N", defaut[piece, "N"], S.SAMPLERTYPE_NORMAL)
        o = g.texture("ORM", defaut[piece, "ORM"], S.SAMPLERTYPE_MASKS)
        m = g.pluie()
        if nom == "Etoffe":
            q = g.code(COUCHE, "Couche d'étoffe", {"UV": (uv1(g), ""), "C": (coul(g), "RGB")})
            t, d = (g.texture("Tissu" + k, tx["Tissu" + k], s, q, True) for k, s in (("N", S.SAMPLERTYPE_NORMAL), ("D", S.SAMPLERTYPE_MASKS)))
        else:
            q = uv1(g)
            t, d = (g.texture("Pores" + k, tx["Pores" + k], s, q) for k, s in (("N", S.SAMPLERTYPE_NORMAL), ("D", S.SAMPLERTYPE_MASKS)))
        B, N, O, T, D, E = (b, "RGB"), (n, "RGB"), (o, "RGB"), (t, "RGB"), (d, "RGB"), (m, "")
        g.sort(g.code(code_c, "Couleur", {"B": B, "O": O, "D": D, "M": E} if nom == "Etoffe" else {"B": B, "D": D, "M": E}), "", P.MP_BASE_COLOR)
        g.sort(g.code(code_r, "Rugosité", {"O": O, "D": D, "M": E}), "", P.MP_ROUGHNESS)
        g.sort(g.code(code_n, "Relief", {"N": N, "T": T, "O": O} if nom == "Etoffe" else {"N": N, "T": T}), "", P.MP_NORMAL)
        g.sort(o, "R", P.MP_AMBIENT_OCCLUSION)
        if nom == "Etoffe":
            g.sort(o, "B", P.MP_METALLIC)
        r[nom] = g.fini(signe)
    g = Graphe("Matieres/M_Habitant_Poils", deux_faces=True, masque=True, ombrage=M.MSM_HAIR)
    a = g.texture("Meches", tx["T_Hab_Poils"], S.SAMPLERTYPE_LINEAR_COLOR)
    k = g.noeud(u.MaterialExpressionVectorParameter, -1100, parameter_name="Teinte", default_value=u.LinearColor(0.135, 0.072, 0.036, 1.0))
    regle = lambda nom, v: (g.noeud(u.MaterialExpressionScalarParameter, -1100, parameter_name=nom, default_value=v), "")
    A, C, E = (a, "RGB"), (coul(g), "RGB"), (g.pluie(), "")
    g.sort(g.code(POILS_C, "Couleur des cheveux", {"A": A, "C": C, "K": (k, "RGB"), "M": E}), "", P.MP_BASE_COLOR)
    g.sort(g.code(POILS_R, "Lustre des cheveux", {"A": A, "M": E}), "", P.MP_ROUGHNESS)
    g.sort(g.code(POILS_S, "Éclat des cheveux", {"A": A, "C": C}), "", P.MP_SPECULAR)
    # au dos d'une mèche, Unreal retourne ce vecteur : le signe le remet du bon côté
    f = g.noeud(u.MaterialExpressionTwoSidedSign, -900)
    g.sort(g.code(POILS_T, "Sens du cheveu", {"A": A, "C": C, "S": regle("Sens", 1.0), "F": (f, "")}), "", P.MP_NORMAL)
    g.sort(*regle("Diffusion", 0.75), P.MP_METALLIC)                 # avec l'ombrage Hair, cette entrée est « Scatter » : à zéro, les cheveux sont noirs
    if not g.lib.connect_material_property(*regle("ContreJour", 0.5), P.MP_CUSTOM_DATA0):
        averti("matière des cheveux : entrée Backlit à régler à la main")
    g.sort(g.code(POILS_A, "Bord tramé", {"A": (a, "A"), "T": regle("Trame", 0.5)}), "", P.MP_OPACITY_MASK)
    r["Poils"] = g.fini(signe)
    g = Graphe("Matieres/M_Habitant_Yeux")
    b, c = g.texture("BC", tx["T_Hab_Yeux"], S.SAMPLERTYPE_COLOR), coul(g)
    g.sort(g.code(YEUX_C, "Œil dans l'ombre des paupières", {"B": (b, "RGB"), "C": (c, "RGB")}), "", P.MP_BASE_COLOR)
    g.sort(g.code(YEUX_R, "Cornée brillante, dents mates", {"C": (c, "RGB")}), "", P.MP_ROUGHNESS)
    g.sort(c, "G", P.MP_AMBIENT_OCCLUSION)
    r["Yeux"] = g.fini(signe)
    g = Graphe("Matieres/M_Habitant_Garnitures", deux_faces=True, masque=True)
    b, o, c, E = g.texture("BC", tx["T_Hab_Mercerie_BC"], S.SAMPLERTYPE_COLOR), g.texture("ORM", tx["T_Hab_Mercerie_ORM"], S.SAMPLERTYPE_MASKS), coul(g), (g.pluie(), "")
    g.sort(g.code(GARNI_C, "Couleur teinte par la pièce", {"B": (b, "RGB"), "C": (c, "RGB"), "J": (c, "A"), "O": (o, "RGB"), "M": E}), "", P.MP_BASE_COLOR)
    g.sort(g.code(GARNI_R, "Rugosité", {"O": (o, "RGB"), "M": E}), "", P.MP_ROUGHNESS)
    g.sort(g.texture("N", tx["T_Hab_Mercerie_N"], S.SAMPLERTYPE_NORMAL), "RGB", P.MP_NORMAL)
    g.sort(o, "R", P.MP_AMBIENT_OCCLUSION)
    g.sort(o, "B", P.MP_METALLIC)
    g.sort(b, "A", P.MP_OPACITY_MASK)
    r["Garnitures"] = g.fini(signe)
    note("cinq matières maîtresses écrites")
    return r


def instance(nom, maitre, textures=(), teinte=None):
    lib = u.MaterialEditingLibrary
    mi = existant_ou(nom, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, maitre)
    for k, t in dict(textures).items():
        lib.set_material_instance_texture_parameter_value(mi, k, t)
    if teinte:
        lib.set_material_instance_vector_parameter_value(mi, "Teinte", u.LinearColor(*teinte, 1.0))
    lib.update_material_instance(mi)
    u.EditorAssetLibrary.save_loaded_asset(mi, False)
    return mi


# ---- modèles ---------------------------------------------------------------------------------------------------------
def options_maillage(squelette):
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=True, mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH, skeleton=squelette, import_materials=False,
                     import_textures=False, import_animations=False, create_physics_asset=False, automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("skeletal_mesh_import_data")
    for k, v in dict(normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE,
                     vertex_color_import_option=u.VertexColorImportOption.REPLACE, convert_scene=True, force_front_x_axis=False, convert_scene_unit=False,
                     import_mesh_lods=False, use_t0_as_ref_pose=False, update_skeleton_reference_pose=False, preserve_smoothing_groups=False,
                     import_morph_targets=True).items():
        d.set_editor_property(k, v)
    return o


def options_geste(squelette):
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=False, import_as_skeletal=True, mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION, skeleton=squelette, import_materials=False,
                     import_textures=False, import_animations=True, create_physics_asset=False, automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("anim_sequence_import_data")
    for k, v in dict(animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME, convert_scene=True, force_front_x_axis=False, convert_scene_unit=False,
                     import_bone_tracks=True, remove_redundant_keys=False, use_default_sample_rate=False, custom_sample_rate=30).items():
        d.set_editor_property(k, v)
    return o


def squelette(carrure):
    return charge(f"Squelettes/SKEL_Hab_{carrure}")


def personne(dossier, rapport, fiche, maitres, tx):
    """Textures, matières et modèle à quatre niveaux d'un habitant."""
    i, S = fiche["id"], rapport["sha256"]
    nom = f"Personnes/{i}/SK_Hab_{i}"
    lods = [f"personnes/{i}/SK_Hab_{i}_LOD{k}.fbx" for k in range(len(rapport["ecrans"]))]
    signe = hashlib.sha256("".join(S[f] for f in lods).encode()).hexdigest()
    t = textures_de(dossier, rapport, i)
    mi = {"M_Habitant_Yeux": maitres["Yeux"], "M_Habitant_Garnitures": maitres["Garnitures"], "M_Habitant_Poils": instance(f"Personnes/{i}/MI_{i}_Poils", maitres["Poils"], teinte=fiche["poils"])}
    for p in ("Etoffe", "Peau"):
        mi["M_Habitant_" + p] = instance(f"Personnes/{i}/MI_{i}_{p}", maitres[p], {g: t[p, g] for g in ("BC", "N", "ORM")})
    m = charge(nom)
    if not a_jour(m, signe):
        sq = squelette(fiche["carrure"])
        m = tache(source(dossier, rapport, lods[0]), nom, options_maillage(sq), u.FbxFactory())
        if not isinstance(m, u.SkeletalMesh):
            raise RuntimeError(f"{i} n'est pas un modèle à squelette : {type(m).__name__}")
        if sq is None:                                               # la première personne d'une carrure donne le squelette des autres
            sq = m.get_editor_property("skeleton")
            if not u.EditorAssetLibrary.rename_loaded_asset(sq, f"{DOSSIER}/Squelettes/SKEL_Hab_{fiche['carrure']}"):
                raise RuntimeError("le squelette n'a pas pu être rangé")
            u.EditorAssetLibrary.save_loaded_asset(sq, False)
        elif m.get_editor_property("skeleton") != sq:
            raise RuntimeError(f"{i} s'est attaché à un autre squelette")
        sous = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        for k in range(1, len(lods)):
            if sous.import_lod(m, k, source(dossier, rapport, lods[k])) != k:
                raise RuntimeError(f"{i} : niveau de détail {k} refusé")
        for k in range(len(lods)):
            b = sous.get_lod_build_settings(m, k)
            if any(b.get_editor_property(a) != v for a, v in CONSTRUCTION.items()):
                for a, v in CONSTRUCTION.items():
                    b.set_editor_property(a, v)
                sous.set_lod_build_settings(m, k, b)
        regle_ecran(m, rapport["ecrans"])
        for k in ("positive_bounds_extension", "negative_bounds_extension"):
            m.set_editor_property(k, u.Vector(*DEBORD))
        neuf = True
    else:
        neuf = False
    habille(m, mi)
    verifie(m, fiche, rapport)
    if neuf:
        signe_et_enregistre(m, signe)
    else:
        u.EditorAssetLibrary.save_loaded_asset(m, True)
    note(f"{i} prêt")


def textures_de(dossier, rapport, i):
    r = {}
    for p in ("Etoffe", "Peau"):
        for g, genre in (("BC", "couleur" if p == "Etoffe" else "peau"), ("N", "normale"), ("ORM", "masque")):
            f = f"personnes/{i}/T_Hab_{i}_{p}_{g}.png"
            r[p, g] = texture(source(dossier, rapport, f), rapport["sha256"][f], f"Personnes/{i}/T_Hab_{i}_{p}_{g}", genre)
    return r


def habille(m, mi):
    liste = list(m.get_editor_property("materials"))
    for x in liste:
        nom = str(x.get_editor_property("material_slot_name"))
        if nom not in mi:
            raise RuntimeError(f"{m.get_name()} : emplacement de matière inattendu, {nom}")
        x.set_editor_property("material_interface", mi[nom])
    m.set_editor_property("materials", liste)


def regle_ecran(m, ecrans):
    """Taille à l'écran sous laquelle chaque niveau prend le relais. La 5.9 ne publie plus `lod_info` : elle rend les
    réglages d'un niveau en texte, du genre « (Default=0.450000) »."""
    sous = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lus = []
    try:
        for k, taille in enumerate(ecrans):
            p = {str(a): str(b) for a, b in sous.get_lod_properties(m, k).items()}
            cle = next(a for a in p if a.replace("_", "").lower() == "screensize")
            texte, n = re.subn(r"(?i)(\bdefault\s*=\s*)[-+.\de]+", lambda x: f"{x[1]}{taille:.6f}", p[cle])
            sous.set_lod_properties(m, k, {cle: texte if n else f"{taille:.6f}"})
            lus.append(float(re.search(r"\d+(?:\.\d+)?", str(sous.get_lod_properties(m, k)[cle]))[0]))
    except Exception as e:                                           # réglage fermé ou renommé selon la version
        averti(f"{m.get_name()} : tailles d'écran à régler à la main, {ecrans} ({type(e).__name__} : {e})")
        return
    if any(abs(a - b) > 1e-3 for a, b in zip(lus, ecrans)):
        averti(f"{m.get_name()} : tailles d'écran relues {lus} au lieu de {ecrans}")


def verifie(m, fiche, rapport):
    """Ce que le jeu verra vraiment : taille, niveaux, expressions, relus dans l'asset."""
    sous = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    b = m.get_imported_bounds()
    haut, bas = b.origin.z + b.box_extent.z, b.origin.z - b.box_extent.z
    if abs(haut - fiche["hauteur_cm"]) > 2.0 or abs(bas - fiche["bas_cm"]) > 2.0:
        raise RuntimeError(f"{fiche['id']} va de {bas:.1f} à {haut:.1f} cm au lieu de {fiche['bas_cm']} à {fiche['hauteur_cm']}")
    sommets = [sous.get_num_verts(m, k) for k in range(sous.get_lod_count(m))]
    if len(sommets) != len(rapport["ecrans"]) or any(a <= b_ for a, b_ in zip(sommets, sommets[1:])):
        raise RuntimeError(f"{fiche['id']} : niveaux de détail inattendus, sommets {sommets}")
    formes = {str(x) for x in m.get_all_morph_target_names()} if hasattr(m, "get_all_morph_target_names") else set(fiche["expressions"])
    if set(fiche["expressions"]) - formes:
        raise RuntimeError(f"{fiche['id']} : expressions absentes, {sorted(set(fiche['expressions']) - formes)}")
    bilan["maillages"][fiche["id"]] = {"sommets": sommets, "hauteur_cm": round(haut, 1)}


# ---- gestes -----------------------------------------------------------------------------------------------------------
def geste(dossier, rapport, carrure, nom):
    f = f"gestes/{carrure}/A_Hab_{carrure}_{nom}.fbx"
    chemin, signe = f"Gestes/{carrure}/A_Hab_{carrure}_{nom}", rapport["sha256"][f]
    a = charge(chemin)
    if a_jour(a, signe):
        return a
    sq = squelette(carrure)
    if sq is None:
        raise RuntimeError(f"aucun squelette pour la carrure {carrure} : importer d'abord une personne")
    a = tache(source(dossier, rapport, f), chemin, options_geste(sq), u.FbxFactory())
    if not isinstance(a, u.AnimSequence):
        raise RuntimeError(f"{nom} n'est pas un geste : {type(a).__name__}")
    x = rapport["gestes"][carrure][nom]
    if abs(a.get_play_length() - x["duree"]) > 0.05:
        raise RuntimeError(f"{nom} dure {a.get_play_length():.2f} s au lieu de {x['duree']:.2f} s")
    if x.get("additif"):                                             # un écart à ajouter à n'importe quel geste, mesuré depuis sa première image
        a.set_editor_property("additive_anim_type", u.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)
        a.set_editor_property("ref_pose_type", u.AdditiveBasePoseType.ABPT_LOCAL_ANIM_FRAME)
        a.set_editor_property("ref_frame_index", 0)
    signe_et_enregistre(a, signe)
    return a


def ordre(rapport, carrure):
    """L'indice d'un geste dans le Blueprint : l'ordre alphabétique, sans les écarts à ajouter."""
    return sorted(n for n, x in rapport["gestes"][carrure].items() if not x.get("additif"))


def graphe(rapport, carrure):
    """Un lecteur par geste, puis l'à-coup du pas d'Oréa, puis le regard. Écrit dans la langue de graphe de la 5.9."""
    L, poses = ["(animgraph `AnimGraph`"], []
    noms = ordre(rapport, carrure)
    for k, n in enumerate(noms):
        chemin = f"{DOSSIER}/Gestes/{carrure}/A_Hab_{carrure}_{n}"
        if any(c in chemin for c in '"\n\r'):
            raise ValueError("chemin de geste incorrect")
        boucle = str(bool(rapport["gestes"][carrure][n]["boucle"])).lower()
        L.append(f'  (bind Geste{k} (`SequencePlayer` :`Sequence` "{chemin}" :`bLoopAnimation` {boucle} :`PlayRate` (`self.Allure`) :`StartPosition` (`self.Depart`)))')
        poses.append(f":`BlendPose_{k}` Geste{k}")
    regard = lambda nom, entree, os_, poids, borne: (
        f"  (bind {nom} (`LookAt` :`ComponentPose` {entree} :`BoneToModify` (struct :`BoneName` \"{os_}\") :`LookAtLocation` (`self.Regard`) "
        f":`LookAt_Axis` (struct :`Axis` (struct :`X` 0 :`Y` 1 :`Z` 0) :`bInLocalSpace` true) :`LookAtClamp` {borne} :`Alpha` (`self.{poids}`) :`LODThreshold` 1))")
    L += ["  (bind Base (`BlendListByInt` :`ActiveChildIndex` (`self.Geste`) " + " ".join(poses) + " :`BlendTime` [" + " ".join([str(FONDU)] * len(noms)) + "] "
          ":`ChildUpateMode` ResetChildOnActivate :`BlendType` HermiteCubic))",
          '  (bind Corps (`Slot` :`Source` Base :`SlotName` "DefaultSlot" :`bAlwaysUpdateSourcePose` true))',
          "  (bind Composant (`LocalToComponentSpace` :`LocalPose` Corps))",
          regard("Cou", "Composant", "neck_01", "RegardCou", 35), regard("Tete", "Cou", "head", "RegardPoids", 60),
          "  (bind Local (`ComponentToLocalSpace` :`ComponentPose` Tete))", "  (bind Output (`Root` :`Result` Local)))"]
    return "\n".join(L)


def blueprint(rapport, carrure):
    """Le Blueprint d'animation d'une carrure, refait seulement si ses gestes ont changé."""
    nom, texte = f"Gestes/ABP_Hab_{carrure}", graphe(rapport, carrure)
    signe = hashlib.sha256(texte.encode()).hexdigest()
    a = charge(nom)
    if a_jour(a, signe):
        return a
    lib = u.BlueprintEditorLibrary
    if a is None:
        modele = next(charge(f"Personnes/{p['id']}/SK_Hab_{p['id']}") for p in rapport["personnes"] if p["carrure"] == carrure and existe(f"Personnes/{p['id']}/SK_Hab_{p['id']}"))
        f = u.AnimBlueprintFactory()
        f.set_editor_property("target_skeleton", squelette(carrure))
        f.set_editor_property("preview_skeletal_mesh", modele)
        a = existant_ou(nom, u.AnimBlueprint, f)
        for v, genre in VARIABLES.items():
            t = lib.get_struct_type(u.Vector.static_struct()) if genre == "vector" else lib.get_basic_type_by_name(genre)
            if not lib.add_member_variable(a, v, t):
                raise RuntimeError(f"{nom} : variable refusée, {v}")
            lib.set_blueprint_variable_instance_editable(a, v, True)     # née privée, le jeu ne pourrait pas l'écrire
        if not lib.compile_blueprint(a):
            raise RuntimeError(f"{nom} : variables non compilées")
    r = u.get_default_object(u.AnimBlueprintDslToolset).call_method("Write", (a.get_path_name(), texte, "AnimGraph"))
    if r.warnings or not r.revision or not lib.compile_blueprint(a):
        raise RuntimeError(f"{nom} : graphe refusé, {r.warnings}")
    signe_et_enregistre(a, signe)
    note(f"{nom} : {len(ordre(rapport, carrure))} gestes")
    return a


# ---- la fiche lue par le jeu ----------------------------------------------------------------------------------------------
def fiche_du_jeu(rapport):
    P = {p["id"]: {"carrure": p["carrure"], "taille": p["taille"], "oeil": p["oeil_cm"], "haut": p["hauteur_cm"], "maillage": f"{DOSSIER}/Personnes/{p['id']}/SK_Hab_{p['id']}"}
         for p in rapport["personnes"] if existe(f"Personnes/{p['id']}/SK_Hab_{p['id']}")}
    G = {}
    for c, x in rapport["gestes"].items():
        if existe(f"Gestes/ABP_Hab_{c}"):
            L = ordre(rapport, c)
            G[c] = {"blueprint": f"{DOSSIER}/Gestes/ABP_Hab_{c}", "gestes": {n: {"rang": k, **{a: x[n][a] for a in ("duree", "boucle", "vitesse", "marques")}} for k, n in enumerate(L)},
                    "ajouts": {n: {"chemin": f"{DOSSIER}/Gestes/{c}/A_Hab_{c}_{n}", "duree": x[n]["duree"]} for n in x if x[n].get("additif")}}
    chemin = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()), "Orea", "Habitants", "Habitants.json")
    with open(chemin + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"personnes": P, "carrures": G}, f, ensure_ascii=False, indent=1)
    os.replace(chemin + ".tmp", chemin)
    note(f"fiche du jeu : {len(P)} personnes, {sum(len(x['gestes']) for x in G.values())} gestes")


# ---- déroulé ----------------------------------------------------------------------------------------------------------------
def travaux(dossier, ids=None):
    """La suite des étapes, une par une : l'éditeur reste utilisable et un arrêt ne perd que l'étape en cours."""
    with open(os.path.join(dossier, "rapport.json"), encoding="utf-8") as f:
        rapport = json.load(f)
    gens = [p for p in rapport["personnes"] if ids is None or p["id"] in ids]
    if ids and set(ids) - {p["id"] for p in gens}:
        raise ValueError(f"personnes inconnues : {sorted(set(ids) - {p['id'] for p in gens})}")
    if not gens:
        raise ValueError("aucune personne à importer")
    tx = communs(dossier, rapport)
    yield "communs"
    maitres = matieres(tx, textures_de(dossier, rapport, gens[0]["id"]))
    yield "matières"
    for p in gens:
        personne(dossier, rapport, p, maitres, tx)
        yield p["id"]
    for c in sorted({p["carrure"] for p in gens}):
        for n in sorted(rapport["gestes"].get(c, {})):
            geste(dossier, rapport, c, n)
            yield f"{c} {n}"
        if rapport["gestes"].get(c):
            blueprint(rapport, c)
            yield f"Blueprint {c}"
    fiche_du_jeu(rapport)
    bilan["termine"] = not bilan["erreurs"]
    yield "fiche"


class Chantier:
    """Mène les travaux, sans Interchange, et rend toujours le réglage trouvé au départ."""

    def __init__(self, dossier, ids=None):
        if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError("une partie est en cours : arrête-la avant d'importer")
        self.monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        self.ancien = u.SystemLibrary.get_console_variable_int_value(INTERCHANGE)
        self.suite, self.poignee, self.debut = travaux(dossier, ids), None, time.time()
        # Interchange recalcule les normales par défaut ; l'importateur FBX classique garde celles du fichier
        u.SystemLibrary.execute_console_command(self.monde, INTERCHANGE + " 0")

    def pas(self):
        """Une étape. Rend False quand tout est fini ou arrêté."""
        t = time.time()
        try:
            etape = next(self.suite)
            bilan["secondes"][etape] = round(time.time() - t, 2)
            return True
        except StopIteration:
            note(f"import terminé en {time.time() - self.debut:.0f} s")
        except Exception as e:
            refuse(f"{type(e).__name__} : {e}")
        self.fin()
        return False

    def fin(self):
        if self.poignee is not None:
            u.unregister_slate_post_tick_callback(self.poignee)
            self.poignee = None
        u.SystemLibrary.execute_console_command(self.monde, f"{INTERCHANGE} {self.ancien}")
        sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Habitants")
        os.makedirs(sortie, exist_ok=True)
        with open(os.path.join(sortie, "import.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)

    def image_par_image(self):
        self.poignee = u.register_slate_post_tick_callback(lambda dt: self.pas())


def lance(arguments):
    options = dict(a.split("=", 1) for a in arguments[1:] if "=" in a)
    if not arguments or not os.path.isdir(arguments[0]) or len(arguments) != 1 + len(options) or set(options) - {"ids", "mode"}:
        raise SystemExit('usage : py "…/importe_habitants.py" "…/dossier" [ids=a,b] [mode=suite]')
    c = Chantier(arguments[0], options["ids"].split(",") if options.get("ids") else None)
    if options.get("mode") == "suite":                               # d'une traite, pour un éditeur lancé sans fenêtre
        while c.pas():
            pass
    else:
        c.image_par_image()
    return c


if __name__ == "__main__":
    lance(sys.argv[1:])
