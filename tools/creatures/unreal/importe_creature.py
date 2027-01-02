"""Importe des bêtes dans Unreal 5.9 : textures, matières, maillages, squelette commun, gestes et points d'accroche.

À lancer dans l'éditeur, hors jeu, avec le dossier produit par `creatures.produire`, ou celui d'un seul âge :

    py "C:/chemin/importe_creature.py" "C:/chemin/livraison"

Chaque espèce va sous /Game/Aelyra/Creatures/<Bête>, ce que toutes partagent sous /Game/Aelyra/Creatures/Commun. Aucun
autre asset n'est modifié, enregistré ni supprimé. Tous les âges d'une espèce s'attachent au squelette créé avec l'adulte.
Relancer le script met à jour ses propres assets sans casser les références du niveau.

Rien n'est enregistré si une vérification échoue : taille et sens de la bête, niveaux de détail, durée des gestes, et la
place de chaque point d'accroche quand le coup porte, comparée à celle que les règles du serveur ont validée. Le bilan est
écrit dans Saved/Creatures/import-creature.json.
"""
import hashlib
import json
import os
import re
import struct
import sys

import unreal as u

RACINE = "/Game/Aelyra/Creatures"
COMMUN = RACINE + "/Commun"
COMMUNS = "Communs"                        # nom de leur dossier dans la livraison
GENRES = ("BC", "N", "ORM", "M")
RARES = ("BC", "N", "ORM")                 # images d'une apparence rare
LUEUR = "Lueur"                            # paramètre de la matière, et courbe du même nom dans chaque geste
REPERE = "pas"                             # marqueur qui accorde la marche et la course quand le jeu passe de l'une à l'autre
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
CONSTRUCTION = dict(recompute_normals=False, compute_weighted_normals=False, recompute_tangents=True, use_mikk_t_space=True,
                    remove_degenerates=False)
PLACE, SENS = 0.5, 0.999                   # écarts permis à un point d'accroche : centimètres, cosinus de l'angle

bilan = {"termine": False, "erreurs": [], "avertissements": [], "etapes": [], "matieres": {}, "betes": {}}


def note(texte):
    bilan["etapes"].append(texte)
    u.log("[creature] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[creature] " + texte)


def refuse(texte):
    bilan["erreurs"].append(texte)
    u.log_error("[creature] " + texte)


# ---- fichiers -----------------------------------------------------------------------------------------------
def empreinte(chemin):
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image : le partage de fichiers ajoute aux PNG un
    manifeste d'origine qui change l'empreinte du fichier sans toucher aux pixels. Même calcul que empreintes.py."""
    with open(chemin, "rb") as f:
        b = f.read()
    h, i, dernier = hashlib.sha256(), 8, b""
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        h.update(b)
        return h.hexdigest()
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            return "tronqué"
        if dernier in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest() if dernier == b"IEND" else "tronqué"


def propre(nom):
    """Un nom d'asset ou de dossier ne vient jamais du rapport sans passer ici : lettres sans accent, chiffres, tirets bas."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", nom):
        raise ValueError(f"nom refusé : {nom!r}")
    return nom


def lit_rapport(dossier):
    """Le rapport liste chaque fichier et son empreinte : une livraison tronquée ou inachevée est refusée avant l'import."""
    chemin = os.path.join(dossier, "rapport.json")
    if not os.path.isfile(chemin):
        raise ValueError(f"pas de rapport dans {dossier}")
    with open(chemin, encoding="utf-8") as f:
        r = json.load(f)
    if r.get("version") != 1:
        raise ValueError(f"{chemin} : version de rapport inconnue")
    if r.get("manque"):
        raise ValueError(f"{os.path.basename(dossier)} n'est pas fini, il manque : {', '.join(r['manque'])}")
    for nom, attendu in r["sha256"].items():
        propre(os.path.splitext(nom)[0])
        if not os.path.isfile(os.path.join(dossier, nom)) or empreinte(os.path.join(dossier, nom)) != attendu:
            raise ValueError(f"{nom} est absent, incomplet ou modifié")
    return r


def reference(rapport):
    """Le maillage qui donne son squelette à l'espèce : l'adulte, ou le seul modèle d'une bête sans âge."""
    return next((n for n in rapport["ages"] if n.endswith("_Adult")), rapport["ages"][0])


def livraison(dossier):
    """(dossier des trames, leur rapport, [(dossier, rapport)] de chaque âge) : l'âge qui donne le squelette passe d'abord."""
    dossier = os.path.abspath(dossier)
    if os.path.isfile(os.path.join(dossier, "rapport.json")):
        parent, ages = os.path.dirname(dossier), [dossier]
    else:
        parent = dossier
        ages = [os.path.join(dossier, n) for n in sorted(os.listdir(dossier)) if n != COMMUNS and os.path.isfile(os.path.join(dossier, n, "rapport.json"))]
    if not ages:
        raise ValueError(f"aucune bête dans {dossier}")
    communs = os.path.join(parent, COMMUNS)
    l = [(d, lit_rapport(d)) for d in ages]
    l.sort(key=lambda x: (x[1]["bete"]["fichier"], x[1]["maillage"] != reference(x[1]), x[1]["ages"].index(x[1]["maillage"])))
    return communs, lit_rapport(communs), l


def tache(dossier, fichier, nom, options=None, fabrique=None):
    t = u.AssetImportTask()
    for k, v in dict(filename=fichier, destination_path=dossier, destination_name=propre(nom), automated=True, replace_existing=True,
                     replace_existing_settings=True, save=False, options=options, factory=fabrique).items():
        if v is not None:
            t.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = u.load_asset(f"{dossier}/{nom}")
    if a is None:
        raise RuntimeError(f"{nom} n'a pas été importé")
    return a


def charge(chemin):
    return u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else None


def existant_ou(dossier, nom, classe, fabrique):
    """L'asset déjà créé par un essai précédent, ou un neuf : les références du niveau restent valables."""
    a = charge(f"{dossier}/{propre(nom)}")
    if a is None:
        return u.AssetToolsHelpers.get_asset_tools().create_asset(nom, dossier, classe, fabrique)
    if not isinstance(a, classe):
        raise RuntimeError(f"{dossier}/{nom} existe déjà et n'est pas du bon type")
    return a


# ---- textures -------------------------------------------------------------------------------------------------
def texture(dossier, source, fiche, genre, en_jeu):
    """`en_jeu` : côté permis par le budget. Ce qui le dépasse ne sert qu'aux cinématiques, le jeu ne le charge pas."""
    C, G = u.TextureCompressionSettings, u.TextureGroup
    compression, groupe = {
        "BC": (C.TC_BC7, G.TEXTUREGROUP_CHARACTER), "N": (C.TC_NORMALMAP, G.TEXTUREGROUP_CHARACTER_NORMAL_MAP),
        "ORM": (C.TC_MASKS, G.TEXTUREGROUP_CHARACTER_SPECULAR),
        # quatre valeurs sans rapport entre elles : l'autre format de masque les mélangerait
        "M": (C.TC_BC7, G.TEXTUREGROUP_CHARACTER_SPECULAR)}[genre]
    t = tache(dossier, os.path.join(source, fiche["fichier"]), os.path.splitext(fiche["fichier"])[0])
    t.set_editor_property("compression_settings", compression)
    t.set_editor_property("srgb", genre == "BC")               # après la compression, qui peut le changer
    t.set_editor_property("lod_group", groupe)
    if genre == "N":
        t.set_editor_property("flip_green_channel", False)     # déjà en convention DirectX
    cinema = 0
    while fiche["pixels"] >> cinema > en_jeu:
        cinema += 1
    t.set_editor_property("num_cinematic_mip_levels", cinema)
    return t


def textures_communes(source, rapport):
    r = {(n, g): texture(COMMUN, source, f, g, f["pixels"]) for n, t in rapport["trames"].items() for g, f in t["textures"].items()}
    r["Vide", "M"] = texture(COMMUN, source, rapport["vide"], "M", rapport["vide"]["pixels"])
    note(f"{len(r)} textures communes")
    return r


# ---- matières --------------------------------------------------------------------------------------------------
# Ces formules sont écrites et essayées dans creatures/teinte.py ; un essai compare les deux textes, mot pour mot.
ZONES = ("Flanc", "Dessous", "Corne")
LIVREE = "\n".join(
    ["float3 Y = float3(0.2126, 0.7152, 0.0722);", "float3 r = C;", "float l = dot(C, Y);", "float a = 0;", "float v = 0;"]
    + [x.format(z=z, k=k) for z, k in zip(ZONES, "rgb") for x in (
        "a = dot({z}_B0, Y);", "v = saturate((l - a) / max(dot({z}_B1, Y) - a, 0.0001));",
        "r = r + M.{k} * (lerp({z}_T0, {z}_T1, v) - lerp({z}_B0, {z}_B1, v));")]
    + ["return max(r, 0);"])
ECLAT = "return C * saturate((A - 0.01) / 0.99) * E * L;"
POIDS = "return F * saturate((A + 0.5 * (H - 0.5) - S) / W);"
IRISE = "float3 c = 1 + cos(6.283185307 * (1.15 * E + 0.35 * H + float3(0.0, 0.33, 0.67)));\nreturn C * (1 + (c - 1) * I);"
RELIEF = "return lerp(G * float3(F, F, 1), R, W);"
NORMALE = "float3 t = N + float3(0, 0, 1);\nfloat3 u = D * float3(-F, -F, 1);\nreturn normalize(t * dot(t, u) - u * t.z);"
SANS_LIVREE = dict(flanc=[[0, 0, 0], [1, 1, 1]], dessous=[[0, 0, 0], [1, 1, 1]], corne=[[0, 0, 0], [1, 1, 1]])


class Graphe:
    """Petit écrivain de matière : chaque noeud est créé puis relié, et un lien refusé arrête tout."""

    def __init__(self, nom):
        self.lib = u.MaterialEditingLibrary
        self.nom, self.y, self.rang = nom, -900, 0
        self.m = existant_ou(COMMUN, nom, u.Material, u.MaterialFactoryNew())
        self.lib.delete_all_material_expressions(self.m)
        self.m.set_editor_property("two_sided", False)          # ces bêtes sont fermées de toutes parts
        self.m.set_editor_property("used_with_skeletal_mesh", True)

    def noeud(self, classe, x=-700, **proprietes):
        n = self.lib.create_material_expression(self.m, classe, x, self.y)
        if n is None:
            raise RuntimeError(f"{self.nom} : noeud refusé, {classe}")
        self.y += 160
        for k, v in proprietes.items():
            n.set_editor_property(k, v)
        return n

    def lie(self, de, sortie, vers, *entrees):
        """Une entrée change parfois de nom selon la version : les noms possibles sont essayés dans l'ordre."""
        if not any(self.lib.connect_material_expressions(de, sortie, vers, e) for e in entrees):
            raise RuntimeError(f"{self.nom} : lien refusé, {sortie or 'sortie'} vers {entrees[0]}")

    def sort(self, de, sortie, propriete):
        if not self.lib.connect_material_property(de, sortie, propriete):
            raise RuntimeError(f"{self.nom} : sortie de matière refusée, {propriete}")

    def reglage(self, classe, groupe, nom, **proprietes):
        self.rang += 1
        return self.noeud(classe, -1300, parameter_name=nom, group=groupe, sort_priority=self.rang, **proprietes)

    def texture(self, groupe, nom, defaut, genre, uv=None):
        n = self.reglage(u.MaterialExpressionTextureSampleParameter2D, groupe, nom, texture=defaut, sampler_type=genre)
        if uv is not None:
            self.lie(uv, "", n, "UVs", "Coordinates", "")
        return n

    def scalaire(self, groupe, nom, valeur):
        return self.reglage(u.MaterialExpressionScalarParameter, groupe, nom, default_value=valeur)

    def couleur(self, groupe, nom, valeur):
        return self.reglage(u.MaterialExpressionVectorParameter, groupe, nom, default_value=u.LinearColor(*valeur, 1.0))

    def repete(self, groupe, nom, valeur):
        """Coordonnées d'une petite image répétée : `valeur` fois sur toute la largeur de la peau."""
        n = self.noeud(u.MaterialExpressionMultiply, -1500)
        self.lie(self.noeud(u.MaterialExpressionTextureCoordinate, -1700, coordinate_index=0), "", n, "A")
        self.lie(self.scalaire(groupe, nom, valeur), "", n, "B")
        return n

    def code(self, texte, description, entrees, sortie="CMOT_FLOAT3"):
        liste = []
        for nom in entrees:
            e = u.CustomInput()
            e.set_editor_property("input_name", nom)
            liste.append(e)
        n = self.noeud(u.MaterialExpressionCustom, -500, code=texte, description=description, inputs=liste,
                       output_type=getattr(u.CustomMaterialOutputType, sortie))
        for nom, (de, s) in entrees.items():
            self.lie(de, s, n, nom)
        return n

    def melange(self, a, b, part, **fixes):
        """a quand `part` vaut 0, b quand elle vaut 1. Un côté absent garde sa valeur fixe."""
        n = self.noeud(u.MaterialExpressionLinearInterpolate, -300, **fixes)
        for entree, x in (("A", a), ("B", b), ("Alpha", part)):
            if x is not None:
                self.lie(*x, n, entree)
        return n

    def en_basse_qualite(self, normal, simple):
        """Au réglage le plus bas, la branche simple remplace l'autre : ses images ne sont plus lues du tout."""
        n = self.noeud(u.MaterialExpressionQualitySwitch, -300)
        try:
            self.lie(*normal, n, "Default", "")
            self.lie(*simple, n, "Low")
            return n, ""
        except RuntimeError as e:
            self.lib.delete_material_expression(self.m, n)
            averti(f"{self.nom} : le grain reste calculé au réglage le plus bas ({e})")
            return normal

    def fini(self):
        rendu = self.lib.recompile_material(self.m)          # la liste des erreurs selon la version, sinon rien
        if rendu:
            raise RuntimeError(f"{self.nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
        try:
            s = self.lib.get_statistics(self.m)
            bilan["matieres"][self.nom] = {k: s.get_editor_property(k) for k in ("num_pixel_shader_instructions", "num_samplers", "num_pixel_texture_samples")}
        except Exception as e:                 # simple mesure : elle ne décide de rien
            averti(f"{self.nom} : coût non mesuré ({e})")
        return self.m


def maitre(nom, tx, rare):
    """La matière de toutes les bêtes. La même, avec une surcouche, sert aux apparences rares."""
    S, P = u.MaterialSamplerType, u.MaterialProperty
    PEAU, TEINTE, GRAIN, SUR = "1 Peau", "2 Livrée", "3 Grain", "4 Apparence rare"
    g = Graphe(nom)
    bc = g.texture(PEAU, "BC", tx["Mousse", "BC"], S.SAMPLERTYPE_COLOR)
    n = g.texture(PEAU, "N", tx["Grain", "N"], S.SAMPLERTYPE_NORMAL)
    orm = g.texture(PEAU, "ORM", tx["Mousse", "ORM"], S.SAMPLERTYPE_MASKS)
    m = g.texture(PEAU, "M", tx["Vide", "M"], S.SAMPLERTYPE_LINEAR_COLOR)
    # la livrée déplace les couleurs peintes sans toucher à l'usure, à la rouille ni aux coulures
    paires = {f"{z}_{k}": (g.couleur(TEINTE, f"{z}_{k}", c), "") for z in ZONES for k, c in (("B0", (0, 0, 0)), ("B1", (1, 1, 1)), ("T0", (0, 0, 0)), ("T1", (1, 1, 1)))}
    couleur = g.code(LIVREE, "Livrée", {"C": (bc, "RGB"), "M": (m, "RGB"), **paires}), ""
    occlusion, rugosite, metal = (orm, "R"), (orm, "G"), (orm, "B")
    # le grain rend aux grandes bêtes la finesse que leurs images étirées perdent de près
    grain = g.texture(GRAIN, "Grain_N", tx["Grain", "N"], S.SAMPLERTYPE_NORMAL, g.repete(GRAIN, "Grain_Repetition", 20.0)), "RGB"
    force = g.scalaire(GRAIN, "Grain_Force", 0.6), ""
    if rare:
        uv = g.repete(SUR, "Sur_Repetition", 8.0)
        sbc, sn, sorm = (g.texture(SUR, f"Sur_{k}", tx["Mousse", k], s, uv) for k, s in zip(RARES, (S.SAMPLERTYPE_COLOR, S.SAMPLERTYPE_NORMAL, S.SAMPLERTYPE_MASKS)))
        poids = g.code(POIDS, "Place de la surcouche", {
            "A": (m, "A"), "H": (sbc, "A"), "S": (g.scalaire(SUR, "Sur_Seuil", 0.5), ""), "W": (g.scalaire(SUR, "Sur_Fondu", 0.12), ""),
            "F": (g.scalaire(SUR, "Sur_Force", 1.0), "")}, "CMOT_FLOAT1"), ""
        bord = g.noeud(u.MaterialExpressionFresnel, -900, exponent=1.0, base_reflect_fraction=0.0), ""
        reflet = g.code(IRISE, "Reflets de nacre", {"C": (sbc, "RGB"), "H": (sbc, "A"), "E": bord, "I": (g.scalaire(SUR, "Sur_Irise", 0.0), "")}), ""
        couleur = g.melange(couleur, reflet, poids), ""
        rugosite, metal = (g.melange(rugosite, (sorm, "G"), poids), ""), (g.melange(metal, (sorm, "B"), poids), "")
        creux = g.noeud(u.MaterialExpressionMultiply, -200)
        g.lie(orm, "R", creux, "A")
        g.lie(g.melange(None, (sorm, "R"), poids, const_a=1.0), "", creux, "B")
        occlusion = creux, ""
        relief = g.code(RELIEF, "Du grain à la surcouche", {"G": grain, "F": force, "R": (sn, "RGB"), "W": poids}), ""
        normale = g.code(NORMALE, "Relief posé sur la peau", {"N": (n, "RGB"), "D": relief, "F": (g.noeud(u.MaterialExpressionConstant, -900, r=1.0), "")}), ""
    else:
        normale = g.en_basse_qualite((g.code(NORMALE, "Grain posé sur la peau", {"N": (n, "RGB"), "D": grain, "F": force}), ""), (n, "RGB"))
    lumiere = g.code(ECLAT, "Lueur de la Sève", {"C": (bc, "RGB"), "A": (bc, "A"), "E": (g.scalaire(PEAU, "Eclat", 5.0), ""), "L": (g.scalaire(PEAU, LUEUR, 1.0), "")}), ""
    for (de, sortie), propriete in ((couleur, P.MP_BASE_COLOR), (normale, P.MP_NORMAL), (occlusion, P.MP_AMBIENT_OCCLUSION), (rugosite, P.MP_ROUGHNESS),
                                    (metal, P.MP_METALLIC), (lumiere, P.MP_EMISSIVE_COLOR)):
        g.sort(de, sortie, propriete)
    return g.fini()


def maitres(tx):
    r = {n: maitre(n, tx, rare) for n, rare in (("M_Creature", False), ("M_Creature_Rare", True))}
    note("deux matières maîtresses écrites")
    return r


def instance(dossier, nom, parent, images, scalaires, couleurs):
    """Une instance réglée, puis relue : un paramètre mal nommé serait ignoré sans un mot."""
    lib = u.MaterialEditingLibrary
    mi = existant_ou(dossier, nom, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, parent)
    lib.clear_all_material_instance_parameters(mi)           # un réglage qui n'existe plus ne doit pas survivre
    for k, v in images.items():
        lib.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in scalaires.items():
        lib.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in couleurs.items():
        lib.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v, 1.0))
    lib.update_material_instance(mi)
    faux = [k for k, v in images.items() if lib.get_material_instance_texture_parameter_value(mi, k) != v]
    faux += [k for k, v in scalaires.items() if abs(lib.get_material_instance_scalar_parameter_value(mi, k) - v) > 1e-4 * max(1.0, abs(v))]
    for k, v in couleurs.items():
        c = lib.get_material_instance_vector_parameter_value(mi, k)
        if max(abs(x - y) for x, y in zip((c.r, c.g, c.b), v)) > 1e-4:
            faux.append(k)
    if faux:
        raise RuntimeError(f"{nom} n'a pas gardé ces réglages : {', '.join(faux)}")
    return mi


def peaux(dossier, rapport, maitres_, tx, communes, trames):
    """Une matière par livrée et par apparence rare. « base » est la peau telle qu'elle est peinte."""
    livrees = dict(rapport["livrees"]) or {"base": SANS_LIVREE}
    if set(livrees) & set(rapport["surcouches"]):
        raise ValueError("une livrée et une apparence rare portent le même nom")
    base, nom = livrees.pop("base"), "MI_" + rapport["maillage"][3:]
    fois = lambda trame: 1.0 / (rapport["texels_par_cm"] * trames["trames"][trame]["echelle_cm"])
    commun = {"Eclat": rapport["lueur"], "Grain_Force": rapport["grain"], "Grain_Repetition": fois("Grain")}
    paires = lambda l: {f"{z}_{k}": c for z in ZONES for k, c in zip(("B0", "B1", "T0", "T1"), list(base[z.lower()]) + list(l[z.lower()]))}
    r = {"base": instance(dossier, nom, maitres_["M_Creature"], tx, commun, paires(base))}
    for i, l in livrees.items():
        r[i] = instance(dossier, f"{nom}_{i.capitalize()}", maitres_["M_Creature"], tx, commun, paires(l))
    for i, s in rapport["surcouches"].items():
        images = dict(tx, **{f"Sur_{g}": communes[s["trame"], g] for g in RARES})
        reglages = dict(commun, Sur_Repetition=fois(s["trame"]), Sur_Seuil=s["seuil"], Sur_Fondu=s["fondu"], Sur_Force=s["force"], Sur_Irise=s["irise"])
        r[i] = instance(dossier, f"{nom}_{i.capitalize()}", maitres_["M_Creature_Rare"], images, reglages, paires(base))
    note(f"{rapport['maillage']} : {len(r)} peaux, {', '.join(r)}")
    return r


# ---- maillages ----------------------------------------------------------------------------------------------------
def options_maillage(squelette):
    """Sans squelette, l'import en crée un : c'est celui que toute l'espèce partagera."""
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=True, mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH, skeleton=squelette,
                     import_materials=False, import_textures=False, import_animations=False, create_physics_asset=False,
                     automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("skeletal_mesh_import_data")
    for k, v in dict(normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,        # les textures sont cuites pour ces normales
                     normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE, convert_scene=True, force_front_x_axis=False,
                     convert_scene_unit=False, import_mesh_lods=False, use_t0_as_ref_pose=False, update_skeleton_reference_pose=False,
                     preserve_smoothing_groups=False, import_morph_targets=False).items():
        d.set_editor_property(k, v)
    return o


def garde_normales(sous, maillage, niveau):
    """Quel que soit l'importateur, le niveau est construit avec les normales du fichier et des tangentes MikkTSpace."""
    b = sous.get_lod_build_settings(maillage, niveau)
    ecarts = [k for k, v in CONSTRUCTION.items() if b.get_editor_property(k) != v]
    for k in ecarts:
        b.set_editor_property(k, CONSTRUCTION[k])
    if ecarts:
        sous.set_lod_build_settings(maillage, niveau, b)


def habille(maillage, emplacement, matiere):
    liste = list(maillage.get_editor_property("materials"))
    noms = [str(x.get_editor_property("material_slot_name")) for x in liste]
    if noms != [emplacement]:
        raise RuntimeError(f"{maillage.get_name()} : emplacements de matière inattendus, {noms}")
    liste[0].set_editor_property("material_interface", matiere)
    maillage.set_editor_property("materials", liste)


def socket(maillage, nom):
    for i in range(maillage.num_sockets()):
        s = maillage.get_socket_by_index(i)
        if s is not None and str(s.get_editor_property("socket_name")) == nom:
            return s
    return None


def pose_sockets(sous, maillage, prises):
    """Les points d'où partent les coups, les effets et le butin. Le X de chacun va vers l'extérieur."""
    for p in prises:
        s = socket(maillage, p["nom"])
        if s is None:
            # le nom d'un socket est en lecture seule en Python : on le crée, on l'attache, puis on le renomme
            s = u.new_object(u.SkeletalMeshSocket, outer=maillage, name=p["nom"])
            s.set_socket_parent(maillage, p["os"])
            maillage.add_socket(s, False)
            provisoire = str(s.get_editor_property("socket_name"))
            if provisoire != p["nom"]:
                sous.rename_socket(maillage, provisoire, p["nom"])
            s = socket(maillage, p["nom"])
        if s is None:
            raise RuntimeError(f"{maillage.get_name()} : le point d'accroche {p['nom']} n'a pas pu être posé")
        r = p["rotation_deg"]
        s.set_socket_parent(maillage, p["os"])
        s.set_editor_property("relative_location", u.Vector(*p["position_cm"]))
        s.set_editor_property("relative_rotation", u.Rotator(roll=r["roulis"], pitch=r["tangage"], yaw=r["lacet"]))


def regle_ecrans(maillage, ecrans):
    try:
        infos = list(maillage.get_editor_property("lod_info"))
        for x, taille in zip(infos, ecrans):
            e = x.get_editor_property("screen_size")
            e.set_editor_property("default", taille)
            x.set_editor_property("screen_size", e)
        maillage.set_editor_property("lod_info", infos)
    except Exception as e:                 # propriété fermée selon la version : le réglage se fait alors dans l'éditeur
        averti(f"{maillage.get_name()} : tailles d'écran des niveaux à régler à la main, {ecrans} ({e})")


def dans_le_jeu(boite):
    """Une boîte de l'atelier, qui compte Y vers la gauche, vue par Unreal qui le compte vers la droite."""
    (ax, ay, az), (bx, by, bz) = boite
    return (ax, -by, az), (bx, -ay, bz)


def etend(maillage, bornes):
    """Un geste sort de la boîte du repos : sans cette marge, la bête disparaît au bord de l'écran en plein bond."""
    bas, haut = dans_le_jeu(bornes["repos"])
    gestes = [dans_le_jeu(b) for b in bornes["gestes"].values()]
    plus = [max([0.0] + [g[1][k] - haut[k] for g in gestes]) for k in range(3)]
    moins = [max([0.0] + [bas[k] - g[0][k] for g in gestes]) for k in range(3)]
    try:
        maillage.set_editor_property("positive_bounds_extension", u.Vector(*plus))
        maillage.set_editor_property("negative_bounds_extension", u.Vector(*moins))
    except Exception as e:
        averti(f"{maillage.get_name()} : marges à régler à la main, {plus} et {moins} ({e})")


def importe_maillage(dossier, source, rapport, squelette, peau):
    sous, nom = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem), rapport["maillage"]
    fichiers = [os.path.join(source, x["fichier"]) for x in rapport["maillages"]]
    m = tache(dossier, fichiers[0], nom, options_maillage(squelette), u.FbxFactory())
    if not isinstance(m, u.SkeletalMesh):
        raise RuntimeError(f"{nom} n'est pas un maillage à squelette : {type(m).__name__}")
    s = m.get_editor_property("skeleton")
    if s is None or (squelette is not None and s != squelette):
        raise RuntimeError(f"{nom} ne s'est pas attaché au squelette de son espèce")
    if not s.get_path_name().startswith(dossier + "/"):
        raise RuntimeError(f"{nom} s'est attaché au squelette d'une autre bête : {s.get_path_name()}")
    for i in range(1, len(fichiers)):
        if sous.import_lod(m, i, fichiers[i]) != i:
            raise RuntimeError(f"{nom} : niveau de détail {i} refusé")
    for i in range(len(fichiers)):
        garde_normales(sous, m, i)
    habille(m, rapport["matiere"], peau)
    regle_ecrans(m, rapport["ecrans"])
    etend(m, rapport["bornes_cm"])
    pose_sockets(sous, m, rapport["prises"])
    if m.get_editor_property("physics_asset") is None and sous.create_physics_asset(m, True, 0) is None:
        averti(f"{nom} : corps physique à créer à la main")
    note(f"{nom} : {sous.get_lod_count(m)} niveaux de détail, {len(rapport['prises'])} points d'accroche")
    return m, s


# ---- gestes -------------------------------------------------------------------------------------------------------
def options_animation(squelette, cadence):
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=False, import_as_skeletal=True, import_animations=True, mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION, skeleton=squelette,
                     import_materials=False, import_textures=False, create_physics_asset=False, automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("anim_sequence_import_data")
    for k, v in dict(animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME, use_default_sample_rate=False, custom_sample_rate=cadence,
                     import_bone_tracks=True, import_custom_attribute=False, remove_redundant_keys=False, do_not_import_curve_with_zero=True,
                     preserve_local_transform=False, convert_scene=True, convert_scene_unit=False, force_front_x_axis=False).items():
        d.set_editor_property(k, v)
    return o


def pied_de_reference(gestes):
    """Un pied qui se pose une seule fois par tour dans chaque allure : son appui les accorde entre elles."""
    allures = [g for g in gestes.values() if g["boucle"] and g["pas"]]
    seuls = [{p["os"] for p in g["pas"] if sum(q["os"] == p["os"] for q in g["pas"]) == 1} for g in allures]
    return min(set.intersection(*seuls), default=None) if len(seuls) > 1 else None


def ecrit_lueur(seq, geste):
    """La lumière de la Sève pendant le geste. Chaque geste porte la courbe, même au repos : un fondu entre deux gestes reste juste."""
    A, genre = u.AnimationLibrary, u.RawCurveTrackTypes.RCT_FLOAT
    if A.does_curve_exist(seq, LUEUR, genre):
        A.remove_curve(seq, LUEUR)
    cles = geste["lueur"] or [[0.0, 1.0], [geste["duree_s"], 1.0]]
    A.add_curve(seq, LUEUR, genre, False)
    A.add_float_curve_keys(seq, LUEUR, [float(t) for t, _ in cles], [float(v) for _, v in cles])
    for t, v in cles:
        if abs(A.get_float_value_at_time(seq, LUEUR, float(t)) - v) > 1e-3:
            raise RuntimeError(f"{seq.get_name()} : la lueur n'a pas été gardée à {t:.2f} s")


def importe_gestes(dossier, source, rapport, squelette, maillage):
    A = u.AnimationLibrary
    with open(os.path.join(source, rapport["gestes"]), encoding="utf-8") as f:
        fiches = json.load(f)["gestes"]
    if set(fiches) != {x["geste"] for x in rapport["animations"]}:
        raise ValueError(f"{rapport['gestes']} ne décrit pas les gestes livrés")
    # la courbe pilote le paramètre du même nom dans la matière, sans une ligne de code dans le jeu
    A.add_curve_meta_data(squelette, LUEUR)
    A.set_curve_meta_data_material(squelette, LUEUR, True)
    if not A.get_curve_meta_data_material(squelette, LUEUR):
        averti(f"{squelette.get_name()} : cocher « Material » sur la courbe {LUEUR}")
    pied, r = pied_de_reference(fiches), {}
    for x in rapport["animations"]:
        nom, g = os.path.splitext(x["fichier"])[0], fiches[x["geste"]]
        s = tache(dossier, os.path.join(source, x["fichier"]), nom, options_animation(squelette, x["cadence"]), u.FbxFactory())
        if not isinstance(s, u.AnimSequence) or s.get_editor_property("skeleton") != squelette:
            raise RuntimeError(f"{nom} n'est pas une animation de ce squelette")
        s.set_editor_property("loop", x["boucle"])
        s.set_editor_property("enable_root_motion", False)       # la racine reste à l'origine : le jeu place la bête
        s.set_retarget_source_asset(maillage)                    # chaque âge a ses proportions, ses gestes sont faits pour elles
        s.update_retarget_source_asset_data()
        ecrit_lueur(s, g)
        appui = next((p["instant_s"] for p in g["pas"] if p["os"] == pied), None) if x["boucle"] else None
        if appui is not None:
            if not A.is_valid_anim_notify_track_name(s, REPERE):
                A.add_animation_notify_track(s, REPERE)
            A.remove_animation_sync_markers_by_track(s, REPERE)
            A.add_animation_sync_marker(s, REPERE, appui, REPERE)
        r[x["geste"]] = s
    note(f"{rapport['maillage']} : {len(r)} gestes" + (f", marche et course accordées sur {pied}" if pied else ""))
    return r, fiches


# ---- vérifications --------------------------------------------------------------------------------------------------
def ecart_des_prises(seq, maillage, geste):
    """Compare chaque point d'accroche à sa place prévue, au départ, à chaque contact et à la fin. Renvoie le plus grand écart."""
    pire, W, P = 0.0, u.AnimPoseSpaces.WORLD, u.AnimPoseExtensions
    fin = (geste["images"] - 1) / geste["cadence"]
    for t in sorted({0.0, fin, *(c["instant_s"] for c in geste["contacts"])}):
        o = u.AnimPoseEvaluationOptions()
        o.set_editor_property("optional_skeletal_mesh", maillage)
        pose, i = P.get_anim_pose_at_time(seq, t, o), round(t * geste["cadence"])
        presents = {str(n) for n in P.get_socket_names(pose)}
        for nom, places in geste["positions_cm"].items():
            if nom not in presents:
                refuse(f"{seq.get_name()} : point d'accroche {nom} absent de la pose")
                continue
            x, a = P.get_socket_pose(pose, nom, W), places[i]
            v = x.translation
            d = ((v.x - a[0]) ** 2 + (v.y - a[1]) ** 2 + (v.z - a[2]) ** 2) ** 0.5
            pire = max(pire, d)
            if d > PLACE:
                refuse(f"{seq.get_name()} à {t:.2f} s : {nom} en ({v.x:.1f}, {v.y:.1f}, {v.z:.1f}), attendu en ({a[0]:.1f}, {a[1]:.1f}, {a[2]:.1f})")
            if nom in geste["sens"]:
                s, b = x.transform_direction(u.Vector(1.0, 0.0, 0.0)), geste["sens"][nom][i]
                if s.x * b[0] + s.y * b[1] + s.z * b[2] < SENS:
                    refuse(f"{seq.get_name()} à {t:.2f} s : {nom} regarde vers ({s.x:.2f}, {s.y:.2f}, {s.z:.2f}), attendu vers {b}")
    return pire


def verifie(rapport, maillage, gestes, fiches, dossier):
    """Ce que le jeu verra vraiment, relu dans les assets."""
    sous, nom = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem), rapport["maillage"]
    b, attendu = maillage.get_imported_bounds(), dans_le_jeu(rapport["bornes_cm"]["repos"])
    o, e = b.origin, b.box_extent
    boite = (o.x - e.x, o.y - e.y, o.z - e.z), (o.x + e.x, o.y + e.y, o.z + e.z)
    marge = 0.5 + 0.02 * max(h - b_ for h, b_ in zip(attendu[1], attendu[0]))
    if max(abs(x - y) for p, q in zip(boite, attendu) for x, y in zip(p, q)) > marge:
        texte = lambda c: " à ".join("(" + ", ".join(f"{x:.1f}" for x in p) + ")" for p in c)
        refuse(f"{nom} va de {texte(boite)}, attendu de {texte(attendu)} : échelle ou sens faux")
    sommets = [sous.get_num_verts(maillage, i) for i in range(sous.get_lod_count(maillage))]
    if len(sommets) != len(rapport["maillages"]) or any(a <= b for a, b in zip(sommets, sommets[1:])):
        refuse(f"{nom} : niveaux de détail inattendus, sommets {sommets}")
    for p in rapport["prises"]:
        s = socket(maillage, p["nom"])
        if s is None or str(s.get_editor_property("bone_name")) != p["os"]:
            refuse(f"{nom} : le point d'accroche {p['nom']} n'est pas sur {p['os']}")
    pire, durees = 0.0, {}
    for x in rapport["animations"]:
        s = gestes[x["geste"]]
        duree, cles = s.get_editor_property("sequence_length"), s.get_editor_property("number_of_sampled_keys")
        durees[x["geste"]] = round(duree, 4)
        if abs(duree - x["duree_s"]) > 1e-3 or cles != x["cles"]:
            refuse(f"{s.get_name()} : {duree:.3f} s et {cles} images, attendu {x['duree_s']:.3f} s et {x['cles']}")
        elif fiches[x["geste"]].get("positions_cm"):
            pire = max(pire, ecart_des_prises(s, maillage, fiches[x["geste"]]))
    bilan["betes"][nom] = {"chemin": f"{dossier}/{nom}", "sommets": sommets, "boite_cm": [[round(v, 1) for v in p] for p in boite], "durees_s": durees,
                           "ecart_prises_cm": round(pire, 3)}


# ---- tout ensemble --------------------------------------------------------------------------------------------------
def importe_age(source, rapport, maitres_, communes, trames):
    dossier, nom, ref = f"{RACINE}/{propre(rapport['bete']['fichier'])}", propre(rapport["maillage"]), propre(reference(rapport))
    if dossier == COMMUN:
        raise ValueError(f"une bête ne peut pas s'appeler {rapport['bete']['fichier']}")
    modele = charge(f"{dossier}/{ref}")
    if modele is None and nom != ref:
        raise RuntimeError(f"{nom} : importe d'abord {ref}, qui donne son squelette à l'espèce")
    squelette = None if modele is None else modele.get_editor_property("skeleton")
    tx = {g: texture(dossier, source, rapport["textures"][g], g, rapport["regles"]["texture_jeu_px"]) for g in GENRES}
    p = peaux(dossier, rapport, maitres_, tx, communes, trames)
    m, squelette = importe_maillage(dossier, source, rapport, squelette, p["base"])
    if nom == ref:
        u.AnimationLibrary.set_skeleton_preview_mesh(squelette, m)
    gestes, fiches = importe_gestes(dossier, source, rapport, squelette, m)
    verifie(rapport, m, gestes, fiches, dossier)
    bilan["betes"][nom].update(peaux=list(p), squelette=squelette.get_path_name())
    return dossier


def main(dossier):
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("une partie est en cours : arrête-la avant d'importer")
    source, trames, ages = livraison(dossier)
    note(f"{len(ages)} bêtes intactes : {', '.join(r['maillage'] for _, r in ages)}")
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    ancien = u.SystemLibrary.get_console_variable_int_value(INTERCHANGE)
    # Interchange recalcule les normales par défaut ; l'importateur FBX classique garde celles du fichier
    u.SystemLibrary.execute_console_command(monde, INTERCHANGE + " 0")
    try:
        communes = textures_communes(source, trames)
        maitres_ = maitres(communes)
        dossiers = {importe_age(d, r, maitres_, communes, trames) for d, r in ages}
        if not bilan["erreurs"]:
            for d in [COMMUN] + sorted(dossiers):
                u.EditorAssetLibrary.save_directory(d, only_if_is_dirty=False, recursive=True)
            bilan["termine"] = True
            note("tout est enregistré sous " + RACINE)
        else:
            u.log_error("[creature] rien n'est enregistré : corrige d'abord les erreurs ci-dessus")
    finally:
        u.SystemLibrary.execute_console_command(monde, f"{INTERCHANGE} {ancien}")


def lance(arguments):
    if len(arguments) != 1 or not os.path.isdir(arguments[0]):
        raise SystemExit('usage : py "…/importe_creature.py" "…/dossier produit par creatures.produire"')
    try:
        main(arguments[0])
    except Exception as e:
        refuse(f"{type(e).__name__} : {e}")
        raise
    finally:
        sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Creatures")
        os.makedirs(sortie, exist_ok=True)
        with open(os.path.join(sortie, "import-creature.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    lance(sys.argv[1:])
