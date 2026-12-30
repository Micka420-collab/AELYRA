"""Importe le garde de cendre dans Unreal 5.9 : textures, matières, maillages, niveaux de détail et sockets.

À lancer dans l'éditeur, hors jeu, avec le dossier produit par `personnages.produire` :

    py "C:/chemin/importe_garde.py" "C:/chemin/garde-de-cendre"

Tout est créé sous /Game/Orea/Personnages/Gardes. Aucun autre asset n'est modifié, enregistré ni supprimé : le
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
ACTUEL = "/Game/Orea/Acteurs/SK_GardeCendre/SK_GardeCendre"     # donne le squelette et le corps physique
JEUX = ("Corps", "Armure", "Casque")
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
    return r


def tache(fichier, nom, options=None, fabrique=None):
    t = u.AssetImportTask()
    for k, v in dict(filename=fichier, destination_path=DOSSIER, destination_name=nom, automated=True, replace_existing=True,
                     replace_existing_settings=True, save=False, options=options, factory=fabrique).items():
        if v is not None:
            t.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = u.load_asset(f"{DOSSIER}/{nom}")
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

    def code(self, texte, description, entrees):
        liste = []
        for nom in entrees:
            e = u.CustomInput()
            e.set_editor_property("input_name", nom)
            liste.append(e)
        n = self.noeud(u.MaterialExpressionCustom, -500, code=texte, description=description, inputs=liste,
                       output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for nom, (de, sortie) in entrees.items():
            self.lie(de, sortie, n, nom)
        return n

    def fini(self):
        rendu = self.lib.recompile_material(self.m)          # la liste des erreurs selon la version, sinon rien
        if rendu:
            raise RuntimeError(f"{self.nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
        return self.m


def maitres(tx):
    S, P = u.MaterialSamplerType, u.MaterialProperty
    r = {}
    for nom, teintee in (("M_Garde_Braise", False), ("M_Garde_Teinte", True)):
        jeu = "Casque" if teintee else "Corps"
        g = Graphe(nom)
        bc = g.texture("BC", tx[jeu, "BC"], S.SAMPLERTYPE_COLOR)
        n = g.texture("N", tx[jeu, "N"], S.SAMPLERTYPE_NORMAL)
        orm = g.texture("ORM", tx[jeu, "ORM"], S.SAMPLERTYPE_MASKS)
        g.sort(n, "RGB", P.MP_NORMAL)
        g.sort(orm, "R", P.MP_AMBIENT_OCCLUSION)
        if teintee:
            # l'alpha dit où la peinture du casque tient encore : la teinte s'arrête là où le fer est à nu
            k = g.noeud(u.MaterialExpressionVectorParameter, -1100, parameter_name="Teinte", default_value=u.LinearColor(0.045, 0.10, 0.24, 1.0))
            force = g.scalaire("Force", 0.0)
            c = g.code(TEINTE, "Teinte du casque", {"C": (bc, "RGB"), "A": (bc, "A"), "K": (k, ""), "F": (force, "")})
            g.sort(c, "", P.MP_BASE_COLOR)
            a = g.noeud(u.MaterialExpressionMultiply, -700)
            g.lie(bc, "A", a, "A")
            g.lie(force, "", a, "B")
            for sortie, valeur, propriete in (("G", 0.52, P.MP_ROUGHNESS), ("B", 0.0, P.MP_METALLIC)):
                l = g.noeud(u.MaterialExpressionLinearInterpolate, -400, const_b=valeur)
                g.lie(orm, sortie, l, "A")
                g.lie(a, "", l, "Alpha")
                g.sort(l, "", propriete)
        else:
            # l'alpha porte la température : charbon, rouge sombre, orange, jaune
            g.sort(bc, "RGB", P.MP_BASE_COLOR)
            g.sort(orm, "G", P.MP_ROUGHNESS)
            g.sort(orm, "B", P.MP_METALLIC)
            temps = g.noeud(u.MaterialExpressionTime, -1100)
            e = g.code(RAMPE, "Braise", {"A": (bc, "A"), "B": (g.scalaire("Braise", BRAISE), ""), "S": (g.scalaire("Souffle", 0.25), ""),
                                         "T": (temps, "")})
            g.sort(e, "", P.MP_EMISSIVE_COLOR)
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
        tx = textures(dossier)
        tenues = instances(rapport, maitres(tx), tx)
        faits = maillages(dossier, rapport, squelette, corps_physique, tenues)
        if verifie(faits, rapport):
            u.EditorAssetLibrary.save_directory(DOSSIER, only_if_is_dirty=False, recursive=True)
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
