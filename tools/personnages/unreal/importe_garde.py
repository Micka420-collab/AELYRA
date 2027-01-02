"""Importe le garde de cendre dans Unreal 5.9 : textures, matières, maillages, niveaux de détail et sockets.

À lancer dans l'éditeur, hors jeu, avec le dossier produit par `personnages.produire` :

    py "C:/chemin/importe_garde.py" "C:/chemin/garde-de-cendre"

Tout est créé sous /Game/Orea/Personnages/Gardes, sauf quatre petites images de micro-relief, communes à tous les
personnages, qui vont dans /Game/Orea/Personnages/Commun. Aucun autre asset n'est modifié, enregistré ni supprimé : le
squelette du garde actuel est seulement relu, et les nouveaux maillages s'y attachent. Relancer le script met à jour
ses propres assets sans casser les références du niveau. Rien n'est enregistré si une vérification échoue. Le bilan
est écrit dans Saved/Personnages/import-garde.json.
"""
import hashlib
import json
import os
import struct
import sys

import unreal as u

DOSSIER = "/Game/Orea/Personnages/Gardes"
COMMUN = "/Game/Orea/Personnages/Commun"                        # le micro-relief sert à tous les personnages
ACTUEL = "/Game/Orea/Acteurs/SK_GardeCendre/SK_GardeCendre"     # donne le squelette et le corps physique
JEUX = ("Corps", "Armure", "Casque")
MICRO = ("Etoffe", "Cuir", "Metal", "Cendre")                   # rouge, vert, bleu de la couleur de sommet, puis rien
# part de l'écran où chaque niveau commence : environ 7, 14 et 36 mètres avec un champ de 90 degrés
ECRAN = (1.0, 0.30, 0.15, 0.06)
BRAISE = 14.0                              # intensité des braises, à régler sur l'exposition du niveau
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
HAUTEUR = (175.0, 205.0)                   # bornes acceptées pour le sommet du casque, en centimètres
CONSTRUCTION = dict(recompute_normals=False, compute_weighted_normals=False, recompute_tangents=True, use_mikk_t_space=True,
                    remove_degenerates=False)

bilan = {"termine": False, "erreurs": [], "avertissements": [], "etapes": [], "maillages": {}}


def note(texte):
    bilan["etapes"].append(texte)
    u.log("[garde] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[garde] " + texte)


def refuse(texte):
    bilan["erreurs"].append(texte)
    u.log_error("[garde] " + texte)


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


def lit_rapport(dossier):
    """Le rapport liste chaque fichier et son empreinte : un envoi tronqué est refusé avant l'import."""
    with open(os.path.join(dossier, "rapport.json"), encoding="utf-8") as f:
        r = json.load(f)
    for nom, attendu in r["sha256"].items():
        if os.path.basename(nom) != nom:
            raise ValueError(f"nom de fichier refusé : {nom}")
        if empreinte(os.path.join(dossier, nom)) != attendu:
            raise ValueError(f"{nom} est incomplet ou modifié")
    for k in MICRO:
        if f"T_Detail_{k}.png" not in r["sha256"] or k not in r.get("micro_relief", {}).get("classes", {}):
            raise ValueError(f"le rapport ne décrit pas le micro-relief {k} : relance personnages.produire")
    return r


def tache(fichier, nom, options=None, fabrique=None, dossier=DOSSIER):
    t = u.AssetImportTask()
    for k, v in dict(filename=fichier, destination_path=dossier, destination_name=nom, automated=True, replace_existing=True,
                     replace_existing_settings=True, save=False, options=options, factory=fabrique).items():
        if v is not None:
            t.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = u.load_asset(f"{dossier}/{nom}")
    if a is None:
        raise RuntimeError(f"{nom} n'a pas été importé")
    return a


def existant_ou(nom, classe, fabrique):
    """L'asset déjà créé par un essai précédent, ou un neuf : les références du niveau restent valables."""
    chemin = f"{DOSSIER}/{nom}"
    a = u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else None
    if a is None:
        return u.AssetToolsHelpers.get_asset_tools().create_asset(nom, DOSSIER, classe, fabrique)
    if not isinstance(a, classe):
        raise RuntimeError(f"{chemin} existe déjà et n'est pas du bon type")
    return a


# ---- textures -------------------------------------------------------------------------------------------------
def textures(dossier):
    C, G = u.TextureCompressionSettings, u.TextureGroup
    genres = {"BC": (True, C.TC_BC7, G.TEXTUREGROUP_CHARACTER), "N": (False, C.TC_NORMALMAP, G.TEXTUREGROUP_CHARACTER_NORMAL_MAP),
              "ORM": (False, C.TC_MASKS, G.TEXTUREGROUP_CHARACTER_SPECULAR)}
    r = {}
    for jeu in JEUX:
        for genre, (srgb, compression, groupe) in genres.items():
            nom = f"T_Garde_{jeu}_{genre}"
            t = tache(os.path.join(dossier, nom + ".png"), nom)
            t.set_editor_property("compression_settings", compression)
            t.set_editor_property("srgb", srgb)                          # après la compression, qui peut le changer
            t.set_editor_property("lod_group", groupe)
            if genre == "N":
                t.set_editor_property("flip_green_channel", False)        # déjà en convention DirectX
            r[jeu, genre] = t
    note(f"{len(r)} textures importées")
    return r


def micro_relief(dossier):
    """Quatre images carrelables : pente dans le rouge et le vert, creux et bosses dans le bleu. Ce ne sont pas des couleurs."""
    r = {}
    for k in MICRO:
        nom = f"T_Detail_{k}"
        t = tache(os.path.join(dossier, nom + ".png"), nom, dossier=COMMUN)
        # la compression des normales jetterait le bleu ; BC7 garde les trois canaux
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        t.set_editor_property("srgb", False)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
        t.set_editor_property("never_stream", True)           # un tiers de mégaoctet, toujours présent : pas de flou en approchant
        r[k] = t
    note(f"{len(r)} images de micro-relief dans {COMMUN}")
    return r


# ---- matières --------------------------------------------------------------------------------------------------
RAMPE = """float a = saturate(A);
float3 c = lerp(float3(0, 0, 0), float3(0.10, 0.004, 0.0), saturate(a / 0.10));
c = lerp(c, float3(0.85, 0.085, 0.006), saturate((a - 0.10) / 0.25));
c = lerp(c, float3(1.0, 0.30, 0.035), saturate((a - 0.35) / 0.35));
c = lerp(c, float3(1.0, 0.66, 0.22), saturate((a - 0.70) / 0.30));
float souffle = 1.0 - S * (0.5 + 0.5 * sin(T * 1.9 + 11.0 * a));
return c * a * B * souffle;"""
TEINTE = """float l = dot(C, float3(0.2126, 0.7152, 0.0722));
return lerp(C, K * (l * 1.8 + 0.55), saturate(A * F));"""


# une pièce n'a qu'un micro-relief : rouge étoffe, vert cuir, bleu métal, noir cendre. Blanc : maillage sans couleur de
# sommet, donc sans détail. Là où l'image peint du métal sur un cuir ou une étoffe, un rivet par exemple, c'est le grain du
# métal qui vaut. L'alpha dit de combien l'îlot a été tourné dans l'image du personnage : la pente tourne avec lui.
DETAIL = """float s = Sommet.r + Sommet.g + Sommet.b;
float4 w = lerp(float4(Sommet.rgb, 1.0 - s), float4(0, 0, 1, 0), Fer) * step(s, 1.5);
float3 k = ForceEtoffe.rgb * w.r + ForceCuir.rgb * w.g + ForceMetal.rgb * w.b + ForceCendre.rgb * w.a;
float3 d = (Etoffe.rgb * w.r + Cuir.rgb * w.g + Metal.rgb * w.b + Cendre.rgb * w.a) * 2.0 - 1.0;
float a = Tours * 6.2831853;
float2 pente = float2(cos(a) * d.x + sin(a) * d.y, cos(a) * d.y - sin(a) * d.x);
return float4(pente * k.x, 0.5 * d.z * k.y, 0.5 * d.z * k.z) * Force * saturate((Fin - Profondeur) / max(Fin - Debut, 1.0));"""


class Graphe:
    """Petit écrivain de matière : chaque noeud est créé puis relié, et un lien refusé arrête tout."""

    def __init__(self, nom):
        self.lib = u.MaterialEditingLibrary
        self.nom, self.y = nom, -600
        self.m = existant_ou(nom, u.Material, u.MaterialFactoryNew())
        self.lib.delete_all_material_expressions(self.m)
        self.m.set_editor_property("two_sided", True)          # tôles et étoffes n'ont qu'une face
        self.m.set_editor_property("used_with_skeletal_mesh", True)

    def noeud(self, classe, x=-700, **proprietes):
        n = self.lib.create_material_expression(self.m, classe, x, self.y)
        if n is None:
            raise RuntimeError(f"{self.nom} : noeud refusé, {classe}")
        self.y += 180
        for k, v in proprietes.items():
            n.set_editor_property(k, v)
        return n

    def lie(self, de, sortie, vers, entree):
        if not self.lib.connect_material_expressions(de, sortie, vers, entree):
            raise RuntimeError(f"{self.nom} : lien refusé, {sortie or 'sortie'} vers {entree}")

    def sort(self, de, sortie, propriete):
        if not self.lib.connect_material_property(de, sortie, propriete):
            raise RuntimeError(f"{self.nom} : sortie de matière refusée, {propriete}")

    def texture(self, nom, defaut, genre):
        return self.noeud(u.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name=nom, texture=defaut, sampler_type=genre)

    def scalaire(self, nom, valeur):
        return self.noeud(u.MaterialExpressionScalarParameter, -1100, parameter_name=nom, default_value=valeur)

    def code(self, texte, description, entrees, rend="CMOT_FLOAT3"):
        liste = []
        for nom in entrees:
            e = u.CustomInput()
            e.set_editor_property("input_name", nom)
            liste.append(e)
        n = self.noeud(u.MaterialExpressionCustom, -500, code=texte, description=description, inputs=liste,
                       output_type=getattr(u.CustomMaterialOutputType, rend))
        for nom, (de, sortie) in entrees.items():
            self.lie(de, sortie, n, nom)
        return n

    def detail(self, micro, reglages, orm):
        """Micro-relief : (pente x, pente y, écart de rugosité, écart de couleur), nul aux qualités basse et moyenne."""
        uv = self.noeud(u.MaterialExpressionTextureCoordinate, -1500, coordinate_index=1)
        sommet = self.noeud(u.MaterialExpressionVertexColor, -1100)
        entrees = {"Sommet": (sommet, ""), "Tours": (sommet, "A"), "Fer": (orm, "B"),
                   "Profondeur": (self.noeud(u.MaterialExpressionPixelDepth, -1100), ""),
                   "Force": (self.scalaire("DetailForce", 1.0), ""), "Debut": (self.scalaire("DetailDebut", reglages["distance_cm"][0]), ""),
                   "Fin": (self.scalaire("DetailFin", reglages["distance_cm"][1]), "")}
        for k in MICRO:
            t = self.texture(f"Detail{k}", micro[k], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            self.lie(uv, "", t, "")                              # première entrée : les coordonnées
            f = reglages["classes"][k]
            v = self.noeud(u.MaterialExpressionVectorParameter, -1100, parameter_name=f"Detail{k}Force",
                           default_value=u.LinearColor(f["normale"], f["rugosite"], f["couleur"], 1.0))
            entrees.update({k: (t, "RGB"), f"Force{k}": (v, "")})
        d = self.code(DETAIL, "Micro-relief", entrees, "CMOT_FLOAT4")
        # le moteur ne calcule que la branche de la qualité choisie : les machines modestes ne lisent aucune image de plus
        rien = self.code("return float4(0, 0, 0, 0);", "Sans micro-relief", {}, "CMOT_FLOAT4")
        q = self.noeud(u.MaterialExpressionQualitySwitch, -300)
        noms = [str(x) for x in self.lib.get_material_expression_input_names(q)]
        self.lie(d, "", q, "Default")
        for nom in ("Low", "Medium"):
            if nom in noms:
                self.lie(rien, "", q, nom)
            else:
                averti(f"{self.nom} : pas de qualité {nom}, le micro-relief y reste actif")
        return q

    def fini(self):
        rendu = self.lib.recompile_material(self.m)          # la liste des erreurs selon la version, sinon rien
        if rendu:
            raise RuntimeError(f"{self.nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
        return self.m


def maitres(tx, micro, reglages):
    S, P = u.MaterialSamplerType, u.MaterialProperty
    r = {}
    for nom, teintee in (("M_Garde_Braise", False), ("M_Garde_Teinte", True)):
        jeu = "Casque" if teintee else "Corps"
        g = Graphe(nom)
        bc = g.texture("BC", tx[jeu, "BC"], S.SAMPLERTYPE_COLOR)
        n = g.texture("N", tx[jeu, "N"], S.SAMPLERTYPE_NORMAL)
        orm = g.texture("ORM", tx[jeu, "ORM"], S.SAMPLERTYPE_MASKS)
        d = g.detail(micro, reglages, orm)
        # la pente du détail s'ajoute à celle de la texture : la forme reste, la matière devient nette
        g.sort(g.code("return normalize(float3(N.xy + D.xy, N.z));", "Normale", {"N": (n, "RGB"), "D": (d, "")}), "", P.MP_NORMAL)
        g.sort(orm, "R", P.MP_AMBIENT_OCCLUSION)
        if teintee:
            # l'alpha dit où la peinture du casque tient encore : la teinte s'arrête là où le fer est à nu
            k = g.noeud(u.MaterialExpressionVectorParameter, -1100, parameter_name="Teinte", default_value=u.LinearColor(0.045, 0.10, 0.24, 1.0))
            force = g.scalaire("Force", 0.0)
            couleur = g.code(TEINTE, "Teinte du casque", {"C": (bc, "RGB"), "A": (bc, "A"), "K": (k, ""), "F": (force, "")}), ""
            a = g.noeud(u.MaterialExpressionMultiply, -700)
            g.lie(bc, "A", a, "A")
            g.lie(force, "", a, "B")
            melange = {}
            for sortie, valeur in (("G", 0.52), ("B", 0.0)):
                l = melange[sortie] = g.noeud(u.MaterialExpressionLinearInterpolate, -400, const_b=valeur)
                g.lie(orm, sortie, l, "A")
                g.lie(a, "", l, "Alpha")
            rugosite, metal = (melange["G"], ""), (melange["B"], "")
        else:
            # l'alpha porte la température : charbon, rouge sombre, orange, jaune
            couleur, rugosite, metal = (bc, "RGB"), (orm, "G"), (orm, "B")
            temps = g.noeud(u.MaterialExpressionTime, -1100)
            e = g.code(RAMPE, "Braise", {"A": (bc, "A"), "B": (g.scalaire("Braise", BRAISE), ""), "S": (g.scalaire("Souffle", 0.25), ""),
                                         "T": (temps, "")})
            g.sort(e, "", P.MP_EMISSIVE_COLOR)
        g.sort(g.code("return C * (1.0 + D.w);", "Couleur", {"C": couleur, "D": (d, "")}), "", P.MP_BASE_COLOR)
        g.sort(g.code("return saturate(R + D.z);", "Rugosité", {"R": rugosite, "D": (d, "")}, "CMOT_FLOAT1"), "", P.MP_ROUGHNESS)
        g.sort(*metal, P.MP_METALLIC)
        r[nom] = g.fini()
    note("deux matières maîtresses écrites")
    return r


def instance(nom, maitre, tx, jeu, scalaires=(), teinte=None):
    lib = u.MaterialEditingLibrary
    mi = existant_ou(nom, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, maitre)
    for genre in ("BC", "N", "ORM"):
        lib.set_material_instance_texture_parameter_value(mi, genre, tx[jeu, genre])
    for k, v in dict(scalaires).items():
        lib.set_material_instance_scalar_parameter_value(mi, k, v)
    if teinte:
        lib.set_material_instance_vector_parameter_value(mi, "Teinte", u.LinearColor(*teinte, 1.0))
    lib.update_material_instance(mi)
    return mi


def instances(rapport, maitres_, tx):
    """Pour chaque tenue, la matière de chacun des trois jeux. Une matière commune à deux tenues n'est faite qu'une fois."""
    r, faites = {}, {}
    for tenue, t in rapport["tenues"].items():
        r[tenue] = {}
        for jeu in JEUX:
            casque, suffixe = jeu == "Casque", ""
            if casque and t["teinte"]:
                suffixe = tenue.replace("SK_GardeCendre", "")
            elif not casque and t["braise"] != 1.0:
                suffixe = "_Pale"
            nom = f"MI_Garde_{jeu}{suffixe}"
            if nom not in faites:
                if casque:
                    faites[nom] = instance(nom, maitres_["M_Garde_Teinte"], tx, jeu, {"Force": t["force"]}, t["teinte"])
                else:
                    faites[nom] = instance(nom, maitres_["M_Garde_Braise"], tx, jeu, {"Braise": BRAISE * t["braise"]})
            r[tenue][rapport["matieres"][jeu.lower()]] = faites[nom]
    note(f"{len(faites)} matières pour {len(r)} tenues")
    return r


# ---- maillages ----------------------------------------------------------------------------------------------------
def options_fbx(squelette):
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=True, mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH, skeleton=squelette,
                     import_materials=False, import_textures=False, import_animations=False, create_physics_asset=False,
                     automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("skeletal_mesh_import_data")
    for k, v in dict(normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,        # les textures sont cuites pour ces normales
                     normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE, convert_scene=True, force_front_x_axis=False,
                     convert_scene_unit=False, import_mesh_lods=False, use_t0_as_ref_pose=False, update_skeleton_reference_pose=False,
                     preserve_smoothing_groups=False, import_morph_targets=False,
                     vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():      # la couleur de sommet choisit le micro-relief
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


def habille(maillage, matieres):
    liste = list(maillage.get_editor_property("materials"))
    noms = [str(x.get_editor_property("material_slot_name")) for x in liste]
    if sorted(noms) != sorted(matieres):
        raise RuntimeError(f"{maillage.get_name()} : emplacements de matière inattendus, {noms}")
    for x, nom in zip(liste, noms):
        x.set_editor_property("material_interface", matieres[nom])
    maillage.set_editor_property("materials", liste)


def socket(maillage, nom):
    for i in range(maillage.num_sockets()):
        s = maillage.get_socket_by_index(i)
        if s is not None and str(s.get_editor_property("socket_name")) == nom:
            return s
    return None


def pose_sockets(sous, maillage, arme):
    """Deux points sur la lame, du talon à la pointe : la traînée d'attaque part de là."""
    for nom, p in (("lame_talon", arme["talon_cm"]), ("lame_pointe", arme["pointe_cm"])):
        s = socket(maillage, nom)
        if s is None:
            # le nom et l'os d'un socket sont en lecture seule en Python : on le crée, on l'attache, puis on le renomme
            s = u.new_object(u.SkeletalMeshSocket, outer=maillage, name=nom)
            s.set_socket_parent(maillage, arme["os"])
            maillage.add_socket(s, False)
            provisoire = str(s.get_editor_property("socket_name"))
            if provisoire != nom:
                sous.rename_socket(maillage, provisoire, nom)
            s = socket(maillage, nom)
        if s is None:
            averti(f"{maillage.get_name()} : socket {nom} à poser à la main sur {arme['os']}, position {p}")
        else:
            s.set_editor_property("relative_location", u.Vector(*p))


def regle_ecran(maillage):
    try:
        infos = list(maillage.get_editor_property("lod_info"))
        for x, taille in zip(infos, ECRAN):
            e = x.get_editor_property("screen_size")
            e.set_editor_property("default", taille)
            x.set_editor_property("screen_size", e)
        maillage.set_editor_property("lod_info", infos)
    except Exception as e:                 # propriété fermée selon la version : le réglage se fait alors dans l'éditeur
        averti(f"{maillage.get_name()} : tailles d'écran à régler à la main, {ECRAN} ({e})")


def maillages(dossier, rapport, squelette, corps_physique, tenues):
    """Quatre maillages complets. Trois ont la même forme : les réimporter évite de supprimer des copies déjà posées."""
    sous = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    r = {}
    for nom, matieres in tenues.items():
        source = "SK_GardeCendre_Capitaine" if rapport["tenues"][nom]["ruban"] else "SK_GardeCendre"
        m = tache(os.path.join(dossier, f"{source}_LOD0.fbx"), nom, options_fbx(squelette), u.FbxFactory())
        if not isinstance(m, u.SkeletalMesh):
            raise RuntimeError(f"{nom} n'est pas un maillage à squelette : {type(m).__name__}")
        if m.get_editor_property("skeleton") != squelette:
            raise RuntimeError(f"{nom} s'est attaché à un autre squelette")
        for i in range(1, len(ECRAN)):
            if sous.import_lod(m, i, os.path.join(dossier, f"{source}_LOD{i}.fbx")) != i:
                raise RuntimeError(f"{nom} : niveau de détail {i} refusé")
        for i in range(len(ECRAN)):
            garde_normales(sous, m, i)
        habille(m, matieres)
        regle_ecran(m)
        pose_sockets(sous, m, rapport["arme"])
        if corps_physique is None or not sous.assign_physics_asset(m, corps_physique):
            averti(f"{nom} : corps physique du garde actuel non repris")
        r[nom] = m
        note(f"{nom} : {sous.get_lod_count(m)} niveaux de détail")
    return r


def verifie(faits, rapport):
    """Ce que le jeu verra vraiment : taille, niveaux, matières et sockets, relus dans les assets."""
    sous = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    for nom, m in faits.items():
        b = m.get_imported_bounds()
        haut, bas = b.origin.z + b.box_extent.z, b.origin.z - b.box_extent.z
        if not HAUTEUR[0] < haut < HAUTEUR[1] or not -8 < bas < 8:
            refuse(f"{nom} : va de {bas:.1f} à {haut:.1f} cm, attendu de 0 à 187 environ")
        sommets = [sous.get_num_verts(m, i) for i in range(sous.get_lod_count(m))]
        if len(sommets) != len(ECRAN) or any(a <= b for a, b in zip(sommets, sommets[1:])):
            refuse(f"{nom} : niveaux de détail inattendus, sommets {sommets}")
        if not m.has_vertex_colors():
            averti(f"{nom} : couleurs de sommet perdues à l'import, le micro-relief ne s'affichera pas")
        for s in ("lame_talon", "lame_pointe"):
            x = socket(m, s)
            if x is not None and str(x.get_editor_property("bone_name")) != rapport["arme"]["os"]:
                refuse(f"{nom} : le socket {s} n'est pas sur {rapport['arme']['os']}")
        bilan["maillages"][nom] = {"chemin": f"{DOSSIER}/{nom}", "sommets": sommets, "hauteur_cm": round(haut, 1)}
    return not bilan["erreurs"]


def main(dossier):
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("une partie est en cours : arrête-la avant d'importer")
    rapport = lit_rapport(dossier)
    note(f"{len(rapport['sha256'])} fichiers intacts")
    actuel = u.load_asset(ACTUEL)
    if not isinstance(actuel, u.SkeletalMesh):
        raise RuntimeError(f"garde actuel introuvable : {ACTUEL}")
    squelette, corps_physique = actuel.get_editor_property("skeleton"), actuel.get_editor_property("physics_asset")
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    ancien = u.SystemLibrary.get_console_variable_int_value(INTERCHANGE)
    # Interchange recalcule les normales par défaut ; l'importateur FBX classique garde celles du fichier
    u.SystemLibrary.execute_console_command(monde, INTERCHANGE + " 0")
    try:
        tx, micro = textures(dossier), micro_relief(dossier)
        tenues = instances(rapport, maitres(tx, micro, rapport["micro_relief"]), tx)
        faits = maillages(dossier, rapport, squelette, corps_physique, tenues)
        if verifie(faits, rapport):
            u.EditorAssetLibrary.save_directory(DOSSIER, only_if_is_dirty=False, recursive=True)
            for k in MICRO:                               # une par une : d'autres personnages rangent aussi leurs assets ici
                u.EditorAssetLibrary.save_asset(f"{COMMUN}/T_Detail_{k}", only_if_is_dirty=False)
            bilan["termine"] = True
            note("tout est enregistré sous " + DOSSIER)
        else:
            u.log_error("[garde] rien n'est enregistré : corrige d'abord les erreurs ci-dessus")
    finally:
        u.SystemLibrary.execute_console_command(monde, f"{INTERCHANGE} {ancien}")


def lance(arguments):
    if len(arguments) != 1 or not os.path.isdir(arguments[0]):
        raise SystemExit('usage : py "…/importe_garde.py" "…/dossier du garde"')
    try:
        main(arguments[0])
    except Exception as e:
        refuse(f"{type(e).__name__} : {e}")
        raise
    finally:
        sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Personnages")
        os.makedirs(sortie, exist_ok=True)
        with open(os.path.join(sortie, "import-garde.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    lance(sys.argv[1:])
