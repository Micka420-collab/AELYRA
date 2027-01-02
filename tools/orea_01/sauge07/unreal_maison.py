"""Oréa | Maison Sauge 07. L'entrée dans Unreal 5.9 : textures, matières, modèles, maison assemblée, carte d'essai, captures et cadence.

Dans l'éditeur de la copie de travail, hors jeu, avec le dossier produit par fabrique.py :

    py "C:/…/sauge07/unreal_maison.py" "C:/…/kit" [étape …]

Étapes, dans l'ordre : textures matieres modeles maison carte vues finitions jeu. Sans choix, tout sauf les trois dernières, qui prennent la main sur l'éditeur.
Tout est créé sous /Game/Orea/Maisons/Sauge07 ; rien d'autre n'est modifié, enregistré ni supprimé, et L_Quai n'est jamais ouverte.
Un fichier dont l'empreinte diffère de kit.json est refusé avant l'import. Le bilan est écrit dans Saved/Sauge07/bilan.json."""
import ast
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

ICI = Path(__file__).resolve().parent
if str(ICI) not in sys.path:
    sys.path.insert(0, str(ICI))

PROJET = "AelyraOrea-Claude"
DOSSIER = "/Game/Orea/Maisons/Sauge07"
MODELES, CARTE = DOSSIER + "/Modeles", DOSSIER + "/L_EssaiSauge07"
SOURCE = "Sauge07_Source"                                         # l'étiquette d'un modèle importé : l'empreinte du fichier dont il vient et des réglages qu'il a reçus
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
ETAPES = ("textures", "matieres", "modeles", "suite", "maison", "carte", "vues", "finitions", "jeu", "marche")
ACTEURS = {                                                       # blueprint -> groupes de pose
    "BP_MaisonSauge07": ("Bati", "Mezzanine", "Vie"),
    "BP_Sauge07_Jardin": ("Jardin", "Lierre"),
    "BP_Sauge07_Interieur": ("Exemple", "ExempleEtage"),
}
# Vues : œil et cible en mètres dans le repère de la maison, focale en millimètres, décalage d'exposition.
VUES = {
    "affiche": ((2.3, -11.6, 1.75), (-.55, 0, 2.3), 25.5, 0.),
    "cible": ((2.5, -10.3, 1.70), (-.35, 0, 1.92), 25.5, 0.), "face": ((0, -12.5, 1.35), (0, 0, 2.6), 35, 0.), "porte": ((-1.5, -3.9, 1.35), (.2, 0, 1.45), 35, 0.),
    "rosace": ((.9, -3.8, 3.3), (0, 0, 4.1), 45, 0.), "baie": ((3.9, -2.7, 1.5), (3.1, 0, 1.5), 38, 0.), "toit": ((7.5, -7.5, 7.5), (0, 2.5, 4.0), 35, 0.),
    "dos": ((7.5, 15, 2.2), (0, 7, 2.6), 32, 0.), "dedans": ((3.9, .55, 1.62), (-2.2, 5.4, 1.35), 20, 1.2), "foyer": ((-1.2, 4.4, 1.4), (-1.9, 7.2, 1.2), 28, 1.2),
    "etage": ((1.2, 7.1, 4.35), (-1.8, 1.5, 3.2), 20, 1.2), "poele": ((.7, 2.6, 1.62), (-3.3, 1.5, 1.35), 22, 1.2), "alcove": ((1.2, 2.9, 1.62), (3.6, 5.2, 1.3), 20, 1.2),
}
# Ce que l'image à viser montre autour de la maison : des modèles d'autres fils, déjà dans le projet, posés dans notre seule carte d'essai. Absent, un voisin est passé sous silence.
VOISINS = (                                                       # nom, ressource, place en mètres, lacet, échelle
    ("Erable", "/Game/Orea/Promenade/ErableVeilleur/ErableVeilleur", (6.2, -5.5, -.5), 200, 1.),
)
PRISE = (2880, 1620)
lib = u.EditorAssetLibrary
bilan = {"termine": False, "etapes": [], "erreurs": [], "avertissements": []}


def note(texte):
    bilan["etapes"].append(f"{time.strftime('%H:%M:%S')} {texte}")
    u.log("[sauge07] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[sauge07] " + texte)


def dossier_bilan():
    d = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Sauge07"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ecrit():
    (dossier_bilan() / "bilan.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), "utf-8")


def garde_fou():
    projet = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if projet.name != PROJET:
        raise RuntimeError(f"Mauvaise copie de travail : {projet.name}")
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("Partie en cours")


def lit_kit(chemin):
    """Le plan de pose, après contrôle de chaque fichier."""
    src = Path(chemin).resolve()
    kit = json.loads((src / "kit.json").read_text("utf-8"))
    attendus = {m["fbx"]: m["sha256"] for m in kit["modeles"].values()} | {"Textures/" + n: h for n, h in kit["textures"].items()}
    for nom, voulu in attendus.items():
        f = (src / nom).resolve()
        if src not in f.parents:
            raise ValueError("Chemin refusé : " + nom)
        if hashlib.sha256(f.read_bytes()).hexdigest() != voulu:
            raise ValueError("Fichier incomplet ou modifié : " + nom)
    return src, kit


def importe(taches):
    lot = []
    for fichier, dossier, nom, options in taches:
        t = u.AssetImportTask()
        for k, v in dict(filename=str(fichier), destination_path=dossier, destination_name=nom, automated=True, replace_existing=True,
                         replace_existing_settings=True, save=False, options=options).items():
            if v is not None:
                t.set_editor_property(k, v)
        lot.append(t)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(lot)
    manque = [n for _, d, n, _ in taches if not lib.does_asset_exist(f"{d}/{n}")]
    if manque:
        raise RuntimeError("Non importé : " + ", ".join(manque[:8]))


# -- textures ---------------------------------------------------------------------------------------------------------
def textures(src, kit, mat):
    C = u.TextureCompressionSettings
    genres = {"Couleur": (True, C.TC_BC7), "Normale": (False, C.TC_NORMALMAP), "ORM": (False, C.TC_MASKS), "Masque": (False, C.TC_MASKS), "Usure": (False, C.TC_BC7), "Menu": (False, C.TC_BC7)}
    noms = {}
    for f in kit["textures"]:
        tige = Path(f).stem
        jeu, carte = tige[len("T_Sauge07_"):].rsplit("_", 1)
        if carte not in genres:
            raise ValueError("Texture inconnue : " + f)
        noms[jeu, carte] = (f, tige)
    importe([(src / "Textures" / f, mat.TEXTURES, tige, None) for f, tige in noms.values()])
    for (jeu, carte), (_, tige) in noms.items():
        t = u.load_asset(f"{mat.TEXTURES}/{tige}")
        srgb, compression = genres[carte]
        t.set_editor_property("compression_settings", compression)
        t.set_editor_property("srgb", srgb)                          # après la compression, qui peut le changer
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if carte == "Normale" else u.TextureGroup.TEXTUREGROUP_WORLD)
        if carte == "Normale":
            t.set_editor_property("flip_green_channel", False)       # déjà en convention DirectX
        l, h = t.blueprint_get_size_x(), t.blueprint_get_size_y()
        if l & (l - 1) or h & (h - 1):                                # sans puissance de deux, pas de niveaux de détail
            t.set_editor_property("power_of_two_mode", u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        mat.enregistre(t)
    note(f"{len(noms)} textures")


def charge_textures(kit, mat):
    tx = {}
    for f in kit["textures"]:
        jeu, carte = Path(f).stem[len("T_Sauge07_"):].rsplit("_", 1)
        tx[jeu, carte] = u.load_asset(f"{mat.TEXTURES}/{Path(f).stem}")
        if tx[jeu, carte] is None:
            raise RuntimeError("Texture absente : " + f)
    return tx


# -- matières -----------------------------------------------------------------------------------------------------------
def matieres(kit, mat):
    table = json.loads((ICI / "matieres.json").read_text("utf-8"))
    tx = charge_textures(kit, mat)
    mat.enregistre(mat.collection(True))
    lib.save_asset(mat.MATIERES + "/MPC_Sauge07", False)
    maitres = mat.maitresses(tx)
    besoins = sorted({(m, lieu_de(table, m, fiche["lieu"])) for fiche in kit["modeles"].values() for m in fiche["matieres"]})
    for nom, lieu in besoins:
        mat.instance(table, nom, lieu, maitres, tx)
    # Les finitions n'habillent que ce qui appartient à la maison : les meubles du joueur gardent les leurs.
    corps = {(m, lieu_de(table, m, f["lieu"])) for p in kit["poses"] if p[5] in ACTEURS["BP_MaisonSauge07"] for f in [kit["modeles"].get(p[0])] if f for m in f["matieres"]}
    variantes = [(nom, lieu, fin) for fin, d in table["finitions"].items() for nom, lieu in sorted(corps) if nom in d]
    for nom, lieu, fin in variantes:
        mat.instance(table, nom, lieu, maitres, tx, fin)
    note(f"{len(maitres)} matières maîtresses, {len(besoins)} instances, {len(variantes)} variantes de finition")


def lieu_de(table, matiere, lieu):
    """Le feu, le verre, la cire et la fumée ne connaissent pas la pluie : une seule instance leur suffit."""
    genre = table["matieres"][matiere]["genre"]
    if genre in ("feu", "verre", "cire", "fumee"):
        return ""
    if lieu == "_Vent" and genre != "etoffe":
        return ""
    return lieu


# -- modèles ---------------------------------------------------------------------------------------------------------------
def options_fbx():
    o = u.FbxImportUI()
    for k, v in dict(import_as_skeletal=False, import_mesh=True, import_materials=False, import_textures=False, import_animations=False, automated_import_should_detect_type=False,
                     mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH).items():
        o.set_editor_property(k, v)
    s = o.get_editor_property("static_mesh_import_data")
    for k, v in dict(combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, one_convex_hull_per_ucx=True, remove_degenerates=False,
                     vertex_color_import_option=u.VertexColorImportOption.REPLACE, normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
                     build_nanite=False).items():
        s.set_editor_property(k, v)
    return o


def boite(maille):
    b = maille.get_bounding_box()
    return [[getattr(p, k) for k in "xyz"] for p in (b.min, b.max)]


def signes(kit):
    """Le sens des axes, lu sur les modèles eux-mêmes : chaque boîte doit retomber sur celle du kit."""
    for sx, sy in ((1, -1), (-1, 1), (1, 1), (-1, -1)):
        ecart = 0
        for nom, m in kit["modeles"].items():
            (ax, ay, az), (bx, by, bz) = m["bas_cm"], m["haut_cm"]
            voulu = [sorted((sx * ax, sx * bx)), sorted((sy * ay, sy * by)), [az, bz]]
            maille = u.load_asset(f"{MODELES}/SM_Sauge07_{nom}")
            if maille is None:
                raise RuntimeError("Modèle absent, l'étape modeles d'abord : " + nom)
            lu = list(zip(*boite(maille)))
            ecart = max(ecart, max(abs(a - b) for v, l in zip(voulu, lu) for a, b in zip(v, l)))
            if ecart > .6:
                break
        if ecart <= .6:
            if sx * sy != -1:
                raise RuntimeError("Le repère importé n'est pas celui d'Unreal")
            return sx, sy
    raise RuntimeError("Les boîtes importées ne correspondent pas au kit")


def importe_fbx(src, kit, noms):
    """Par l'ancien importateur : le nouveau (Interchange) lit autrement les couleurs de sommet."""
    avant = u.SystemLibrary.get_console_variable_bool_value(INTERCHANGE)
    u.SystemLibrary.execute_console_command(None, INTERCHANGE + " 0")
    try:
        importe([(src / kit["modeles"][nom]["fbx"], MODELES, "SM_Sauge07_" + nom, options_fbx()) for nom in noms])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{INTERCHANGE} {int(avant)}")


def fentes_de(maille):
    return [str(x.material_slot_name).removeprefix("M_Sauge07_") for x in maille.static_materials]


def facon():
    """Comment un modèle s'importe et se règle, lu dans le code lui-même, commentaires à part : y changer un nombre refait tous les modèles, sans que personne ait à y penser."""
    return "".join(ast.dump(f) for f in ast.parse((ICI / "unreal_maison.py").read_text("utf-8")).body if getattr(f, "name", "") in ("options_fbx", "modeles"))


def etiquette(m, table, code):
    plante = any(table["matieres"][x]["genre"] == "feuille" for x in m["matieres"])
    return hashlib.sha256(f"{m['sha256']}|{m['nanite']}|{plante}|{code}".encode()).hexdigest()


def pareil(nom, m, habits, marque):
    """Le modèle déjà dans le projet est-il celui du kit ? Même fichier, mêmes réglages, mêmes matières : il n'y a rien à refaire."""
    chemin = f"{MODELES}/SM_Sauge07_{nom}"
    if not lib.does_asset_exist(chemin):
        return False
    maille = u.load_asset(chemin)
    return (lib.get_metadata_tag(maille, SOURCE) == marque and fentes_de(maille) == m["matieres"]
            and [x.material_interface.get_name() if x.material_interface else "" for x in maille.static_materials] == habits)


def modeles(src, kit, mat, suite=False):
    """Importe puis règle chaque modèle. Ceux qui n'ont pas changé depuis le dernier import sont laissés : dix minutes de gagnées quand une seule pièce bouge.
    « suite » reprend un import interrompu dans le même éditeur : seuls les modèles pas encore enregistrés sont réglés.
    Rend les pièces effacées puis refaites : les blueprints déjà bâtis tenaient l'ancienne, et montrent maintenant un trou."""
    table = json.loads((ICI / "matieres.json").read_text("utf-8"))
    habits = {nom: [f"MI_Sauge07_{f}{lieu_de(table, f, m['lieu'])}" for f in m["matieres"]] for nom, m in kit["modeles"].items()}
    code = facon()
    marques = {nom: etiquette(m, table, code) for nom, m in kit["modeles"].items()}
    sales = {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    garde = set() if suite else {nom for nom, m in kit["modeles"].items() if pareil(nom, m, habits[nom], marques[nom])}
    if not suite:
        importe_fbx(src, kit, [nom for nom in kit["modeles"] if nom not in garde])
    sms = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    total, refaits = 0, []
    for nom, m in kit["modeles"].items():
        maille = u.load_asset(f"{MODELES}/SM_Sauge07_{nom}")
        if maille is None:
            raise RuntimeError(f"{nom} : modèle absent")
        if nom in garde:
            total += m["triangles"]
            continue
        if fentes_de(maille) != m["matieres"]:                           # un réimport garde les noms des anciennes matières : la pièce qui en change repart de zéro
            maille = None
            lib.delete_asset(f"{MODELES}/SM_Sauge07_{nom}")
            refaits.append(nom)
            importe_fbx(src, kit, [nom])
            maille, sales = u.load_asset(f"{MODELES}/SM_Sauge07_{nom}"), sales | {f"{MODELES}/SM_Sauge07_{nom}"}
        if suite and f"{MODELES}/SM_Sauge07_{nom}" not in sales:
            total += m["triangles"]
            continue
        tri = maille.get_num_triangles(0) if not maille.get_editor_property("nanite_settings").get_editor_property("enabled") else maille.get_num_nanite_triangles()
        if abs(tri - m["triangles"]) > max(4, m["triangles"] * .005):    # le kit est déjà sans face pincée (Toile.epure) ; Nanite fond aussi les feuillets plus minces qu'un centième de millimètre
            raise RuntimeError(f"{nom} : {tri} triangles au lieu de {m['triangles']}")
        total += tri
        fentes = fentes_de(maille)
        if sorted(fentes) != sorted(m["matieres"]):
            raise RuntimeError(f"{nom} : matières {fentes}")
        for i, f in enumerate(fentes):
            mi = u.load_asset(f"{mat.MATIERES}/{habits[nom][i] if fentes == m['matieres'] else f'MI_Sauge07_{f}' + lieu_de(table, f, m['lieu'])}")
            if mi is None:
                raise RuntimeError(f"{nom} : matière absente, {f}")
            maille.set_material(i, mi)
        if sms.get_convex_collision_count(maille) != m["collisions"]:
            raise RuntimeError(f"{nom} : {sms.get_convex_collision_count(maille)} collisions au lieu de {m['collisions']}")
        if m["nanite"]:                                                # Nanite d'abord, sans rebâtir : le réglage suivant rebâtit une seule fois pour les deux
            n = maille.get_editor_property("nanite_settings")
            n.set_editor_property("enabled", True)
            if any(table["matieres"][x]["genre"] == "feuille" for x in m["matieres"]):       # de loin, une plante simplifiée garde sa surface au lieu de maigrir
                n.set_editor_property("shape_preservation", u.NaniteShapePreservation.PRESERVE_AREA)
            sms.set_nanite_settings(maille, n, False)
        reglages = sms.get_lod_build_settings(maille, 0)
        for k, v in dict(recompute_normals=False, recompute_tangents=True, use_mikk_t_space=True, generate_lightmap_u_vs=False, use_full_precision_u_vs=True, remove_degenerates=False).items():
            reglages.set_editor_property(k, v)
        sms.set_lod_build_settings(maille, 0, reglages)
        lib.set_metadata_tag(maille, SOURCE, marques[nom])
        mat.enregistre(maille)
    sx, sy = signes(kit)
    bilan["signes"], bilan["triangles_source"] = [sx, sy], total
    note(f"{len(kit['modeles'])} modèles, dont {len(garde)} inchangés, {total} triangles de départ, axes {sx} {sy}")
    return refaits


# -- assemblage ----------------------------------------------------------------------------------------------------------------
def lieu_ue(p, s):
    return u.Vector(s[0] * p[0] * 100, s[1] * p[1] * 100, p[2] * 100)


class Assemblage:
    """Un blueprint d'acteur neuf, rempli composant par composant. Une version précédente est vidée puis reprise, ses références restent."""

    def __init__(self, nom):
        self.ss = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        self.fn = u.SubobjectDataBlueprintFunctionLibrary
        chemin = f"{DOSSIER}/{nom}"
        if lib.does_asset_exist(chemin):
            self.bp = u.load_asset(chemin)
            racine = self.racine()
            vieux = [h for h, o in self.composants() if isinstance(o, u.SceneComponent) and h != racine and "Sauge07" in [str(t) for t in o.get_editor_property("component_tags")]]
            if vieux:
                self.ss.delete_subobjects(racine, vieux, self.bp)
        else:
            f = u.BlueprintFactory()
            f.set_editor_property("parent_class", u.Actor)
            self.bp = u.AssetToolsHelpers.get_asset_tools().create_asset(nom, DOSSIER, u.Blueprint, f)
        self.parent, self.n = self.racine(), 0

    def composants(self):
        vus, out = set(), []
        for h in self.ss.k2_gather_subobject_data_for_blueprint(self.bp):
            o = self.fn.get_object_for_blueprint(self.fn.get_data(h), self.bp)
            if o and o.get_path_name() not in vus:
                vus.add(o.get_path_name())
                out.append((h, o))
        return out

    def racine(self):
        return next(h for h, o in self.composants() if isinstance(o, u.SceneComponent))

    def ajoute(self, classe, nom, place, lacet=0., etiquettes=()):
        h, souci = self.ss.add_new_subobject(u.AddNewSubobjectParams(parent_handle=self.parent, new_class=classe, blueprint_context=self.bp, skip_mark_blueprint_modified=True))
        o = self.fn.get_object_for_blueprint(self.fn.get_data(h), self.bp)
        if not isinstance(o, classe):
            raise RuntimeError(f"{nom} : {souci}")
        self.ss.rename_subobject(h, u.Text(f"{nom}_{self.n:03d}"))
        self.n += 1
        o.set_editor_property("component_tags", [u.Name(x) for x in ("Sauge07", *etiquettes)])
        o.set_editor_property("relative_location", place)
        o.set_editor_property("relative_rotation", u.Rotator(yaw=lacet))
        return o

    def fini(self):
        u.BlueprintEditorLibrary.compile_blueprint(self.bp)
        if not lib.save_loaded_asset(self.bp, False):
            raise RuntimeError("Blueprint non enregistré : " + self.bp.get_name())
        return self.bp


def entier(kit):
    """Un kit refait pour quelques pièces garde tout le plan de pose : sans ce contrôle, la maison perdrait ses murs sans une erreur."""
    manque = sorted({p[0] for p in kit["poses"] if p[0] not in kit["modeles"] and p[0] + "_Verre" not in kit["modeles"]})
    if manque:
        raise RuntimeError(f"Kit partiel, {len(manque)} pièces sans modèle : " + ", ".join(manque[:8]))
    sales = [str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()]
    sales = [n for n in sales if n.startswith((MODELES, DOSSIER + "/Matieres", DOSSIER + "/Textures"))]
    if sales:
        raise RuntimeError(f"Import inachevé, {len(sales)} ressources pas enregistrées (étape « suite ») : " + ", ".join(sales[:6]))


def eclat(l):
    """La force d'une flamme et sa façon de baisser avec la distance.

    En carré inverse, une bougie brûle au blanc tout ce qui la touche : cire, cuivre et vitre de la lanterne à huit centimètres, pierre de l'âtre.
    L'œil, lui, ne voit pas cela. La lumière suit donc une cloche qui passe par les deux mêmes points que le carré inverse, au quart et à la moitié
    de sa portée pour un feu, plus près pour une flamme seule, et reste sage en deçà. Le jour des croisées, large et froid, garde le carré inverse."""
    if l["nom"].startswith("Jour"):
        return dict(intensity_units=u.LightUnits.CANDELAS, intensity=l["candelas"], specular_scale=.35)
    if l["nom"].startswith("Reflet"):                                      # la traînée d'or des lanternes sur les planches mouillées
        return dict(intensity_units=u.LightUnits.CANDELAS, intensity=l["candelas"], diffuse_scale=0., specular_scale=1.)
    brille = .06 if l["ombre"] else .3                                     # un feu, large comme son âtre, blanchirait les vitrines
    x, portee = .25 if l["ombre"] else .18, l["portee_cm"] / 100
    n = math.log(.25) / math.log((1 - 4 * x * x) / (1 - x * x))
    return dict(use_inverse_squared_falloff=False, intensity_units=u.LightUnits.UNITLESS, light_falloff_exponent=n, intensity=l["candelas"] / (x * portee) ** 2 / (1 - x * x) ** n, specular_scale=brille)


def maison(kit, s):
    table = json.loads((ICI / "matieres.json").read_text("utf-8"))
    changent = {m for d in table["finitions"].values() for m in d}
    lumieres = 0
    for nom, groupes in ACTEURS.items():
        a = Assemblage(nom)
        for piece, x, y, z, lacet, groupe in kit["poses"]:
            if groupe not in groupes or piece == "Porte":              # la porte est un acteur à part : c'est elle que le jeu ouvre
                continue
            for suffixe in ("", "_Verre"):
                m = kit["modeles"].get(piece + suffixe)
                if m is None:
                    continue
                habits = [x for x in m["matieres"] if x in changent] if nom == "BP_MaisonSauge07" else []
                o = a.ajoute(u.StaticMeshComponent, piece + suffixe, lieu_ue((x, y, z), s), lacet * s[0] * s[1], (groupe, *(["Finitions=" + "+".join(habits)] if habits else [])))
                o.set_editor_property("static_mesh", u.load_asset(f"{MODELES}/SM_Sauge07_{piece}{suffixe}"))
                o.set_collision_profile_name("BlockAll" if m["collisions"] else "NoCollision")
                if suffixe:
                    o.set_editor_property("cast_shadow", False)
                if groupe in ("Jardin", "Lierre") or m["lieu"] == "_Vent":
                    o.set_editor_property("world_position_offset_disable_distance", 4500)
        for l in kit["lumieres"]:
            if l["groupe"] not in groupes:
                continue
            vers = l.get("vers")                                          # un demi-espace seulement : la bougie d'une croisée n'éclaire que la pièce
            o = a.ajoute(u.SpotLightComponent if vers else u.PointLightComponent, "Lumiere_" + l["nom"], lieu_ue(l["position_m"], s), math.degrees(math.atan2(vers[1] * s[1], vers[0] * s[0])) if vers else 0., ("Lumiere", l["groupe"], *(["Feu"] if l["nom"].startswith("Buches") else [])))
            for k, v in dict(mobility=u.ComponentMobility.MOVABLE, **eclat(l), source_radius=l["rayon_cm"], soft_source_radius=l["rayon_cm"] * 1.5,
                             attenuation_radius=l["portee_cm"], cast_shadows=l["ombre"], max_draw_distance=6000, max_distance_fade_range=900, volumetric_scattering_intensity=.6,
                             light_function_material=u.load_asset(DOSSIER + "/Matieres/M_Sauge07_Vacille")).items():
                o.set_editor_property(k, v)
            if vers:
                o.set_editor_property("outer_cone_angle", 80.), o.set_editor_property("inner_cone_angle", 52.)
            o.set_light_color(u.LinearColor(*l["teinte"], 1))
            lumieres += 1
        if nom == "BP_MaisonSauge07" and "Fumee" in kit["modeles"] or nom == "BP_MaisonSauge07" and "Fumee_Verre" in kit["modeles"]:
            f = "Fumee_Verre" if "Fumee_Verre" in kit["modeles"] else "Fumee"
            for k, p in sorted(kit["ancres"]["Cheminee"].items()):
                if not k.startswith("fumee_"):
                    continue
                o = a.ajoute(u.StaticMeshComponent, "F" + k[1:], lieu_ue(p[:3], s), 0., ("Fumee",))
                o.set_editor_property("static_mesh", u.load_asset(f"{MODELES}/SM_Sauge07_{f}"))
                o.set_collision_profile_name("NoCollision")
                o.set_editor_property("cast_shadow", False)
        a.fini()
        note(f"{nom} : {a.n} composants")
    bilan["lumieres"] = lumieres


# -- carte d'essai --------------------------------------------------------------------------------------------------------------------
def regle(o, **k):
    """Pose des réglages en signalant ceux que cette version d'Unreal ne connaît pas."""
    for n, v in k.items():
        try:
            o.set_editor_property(n, v)
        except Exception as e:                                                  # un réglage d'éclairage refusé n'arrête pas l'essai
            averti(f"{type(o).__name__}.{n} refusé : {str(e)[:120]}")


def regarde(oeil, cible, s):
    a, b = lieu_ue(oeil, s), lieu_ue(cible, s)
    return a, u.MathLibrary.find_look_at_rotation(a, b)


def carte(kit, s, mat):
    """Une carte à nous, vide de tout le reste : la maison sur son ponton mouillé, la mer, un soleil bas qui rase la façade."""
    niveaux, acteurs = u.get_editor_subsystem(u.LevelEditorSubsystem), u.get_editor_subsystem(u.EditorActorSubsystem)
    sales = [p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
    if [n for n in sales if n != CARTE]:
        raise RuntimeError("Une autre carte n'est pas enregistrée : " + ", ".join(sales))
    if lib.does_asset_exist(CARTE):
        niveaux.load_level(CARTE)
        for a in acteurs.get_all_level_actors():
            if "Sauge07_Essai" in [str(t) for t in a.tags]:
                acteurs.destroy_actor(a)
    elif not niveaux.new_level(CARTE):
        raise RuntimeError("Carte d'essai refusée")

    def pose(classe, nom, lieu=u.Vector(), rot=u.Rotator(), *tags):
        a = acteurs.spawn_actor_from_object(classe, lieu, rot) if isinstance(classe, u.Object) and not isinstance(classe, u.Class) else acteurs.spawn_actor_from_class(classe, lieu, rot)
        if a is None:
            raise RuntimeError("Acteur refusé : " + nom)
        a.set_actor_label(nom)
        a.set_editor_property("tags", [u.Name(x) for x in ("Sauge07_Essai", *tags)])
        return a

    for nom in ACTEURS:
        pose(u.load_asset(f"{DOSSIER}/{nom}"), nom)
    porte = next(p for p in kit["poses"] if p[0] == "Porte")
    a = pose(u.load_asset(f"{MODELES}/SM_Sauge07_Porte"), "Porte", lieu_ue(porte[1:4], s), u.Rotator(yaw=porte[4] * s[0] * s[1]), "Porte_EssaiSauge07", "Battant=96,0")
    a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    pose(u.load_asset(f"{MODELES}/SM_Sauge07_Ponton"), "Ponton")
    for nom, chemin, ou, lacet, grand in VOISINS:
        if lib.does_asset_exist(chemin):
            a = pose(u.load_asset(chemin), nom, lieu_ue(ou, s), u.Rotator(yaw=lacet * s[0] * s[1]), "Voisin")
            a.set_actor_scale3d(u.Vector(grand, grand, grand))
    # Le soleil se lève à gauche, un peu devant la rue, comme sur l'image à viser : il rase la façade, et le moindre coup de truelle prend son ombre.
    d = u.Vector(s[0] * .94, s[1] * .14, -.24)
    soleil = pose(u.DirectionalLight, "Soleil", u.Vector(0, 0, 900), u.MathLibrary.make_rot_from_x(d))
    c = soleil.light_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    regle(c, intensity=2.8, use_temperature=False, light_color=u.Color(r=255, g=232, b=206), light_source_angle=6., atmosphere_sun_light=True, volumetric_scattering_intensity=1.)   # la force relevée dans L_Quai, un disque élargi par la brume du matin
    air = pose(u.SkyAtmosphere, "Atmosphere")
    regle(air.get_component_by_class(u.SkyAtmosphereComponent), sky_luminance_factor=u.LinearColor(1.5, 1.4, 1.32, 1))
    ciel = pose(u.SkyLight, "Ciel", u.Vector(0, 0, 1200))
    ciel.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    regle(ciel.light_component, real_time_capture=True, intensity=3.2)
    pose(u.VolumetricCloud, "Nuages")
    brume = pose(u.ExponentialHeightFog, "Brume", u.Vector(0, 0, -80))
    regle(brume.component, fog_density=.016, fog_height_falloff=.08, fog_inscattering_luminance=u.LinearColor(.36, .42, .56, 1), directional_inscattering_luminance=u.LinearColor(2.4, 1.6, 1.05, 1),
          directional_inscattering_exponent=5., directional_inscattering_start_distance=1500.)
    mer = pose(u.load_asset("/Engine/BasicShapes/Plane"), "Mer", u.Vector(0, 0, -190))
    mer.set_actor_scale3d(u.Vector(4000, 4000, 1))
    mer.static_mesh_component.set_material(0, matiere_mer(mat))
    # Exposition : mesurée, mais bornée, pour que deux essais se comparent.
    pp = pose(u.PostProcessVolume, "Image")
    pp.set_editor_property("unbound", True)
    r = pp.get_editor_property("settings")
    regle(r, override_auto_exposure_min_brightness=True, auto_exposure_min_brightness=.6, override_auto_exposure_max_brightness=True, auto_exposure_max_brightness=3.2,
          override_auto_exposure_bias=True, auto_exposure_bias=1.3, override_bloom_intensity=True, bloom_intensity=.183, override_vignette_intensity=True, vignette_intensity=.218, override_local_exposure_highlight_contrast_scale=True,
          local_exposure_highlight_contrast_scale=.75, override_local_exposure_shadow_contrast_scale=True, local_exposure_shadow_contrast_scale=.8)
    pp.set_editor_property("settings", r)
    for nom, (oeil, cible, focale, ev) in VUES.items():
        ou, sens = regarde(oeil, cible, s)
        cam = pose(u.CameraActor, "Vue_" + nom, ou, sens, "Vue")
        regle(cam.camera_component, field_of_view=math.degrees(2 * math.atan(18 / focale)), constrain_aspect_ratio=True, aspect_ratio=16 / 9)
        if ev:
            q = cam.camera_component.get_editor_property("post_process_settings")
            regle(q, override_auto_exposure_bias=True, auto_exposure_bias=ev)
            cam.camera_component.set_editor_property("post_process_settings", q)
    depart = pose(u.PlayerStart, "Depart", lieu_ue((0, -5.5, .5), s), u.MathLibrary.make_rot_from_x(u.Vector(0, s[1], 0)))
    if not niveaux.save_current_level():
        raise RuntimeError("Carte d'essai non enregistrée")
    note("Carte d'essai enregistrée")
    return depart


def matiere_mer(mat):
    """Une eau calme, pour l'essai seulement : deux houles croisées sur un fond sombre."""
    g = mat.Graphe("M_Sauge07_MerEssai", shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    n = g.code("""float2 p = P.xy * .01; float2 d = 0;
for (int i = 0; i < 7; i++) { float a = i * 1.37 + .4, f = .22 * pow(1.72, i), k = .055 * pow(.80, i); float2 v = float2(cos(a), sin(a)); d += v * cos(dot(p, v) * f * 6.283 + T * (.5 + .35 * i)) * k; }
return normalize(float3(-d, 1));""", "Houle", P=g.place(), T=g.temps())
    g.sort(n, u.MaterialProperty.MP_NORMAL)
    g.sort(g.teinte("Teinte", (.018, .030, .036)), u.MaterialProperty.MP_BASE_COLOR), g.sort(g.scalaire("Rug0", .09), u.MaterialProperty.MP_ROUGHNESS)
    return g.fini()


# -- captures et cadence ---------------------------------------------------------------------------------------------------------------------
def averse(mat, valeur):
    """La pluie de la carte d'essai : la collection de la maison, telle que le jeu la règle."""
    c = mat.collection()
    liste = list(c.get_editor_property("scalar_parameters"))
    for p in liste:
        if str(p.get_editor_property("parameter_name")) == "Averse":
            p.set_editor_property("default_value", valeur)
    c.set_editor_property("scalar_parameters", liste)


class Serie:
    """Enchaîne des pas à chaque image de l'éditeur, sans jamais l'arrêter : attendre, capturer, jouer, mesurer, faire marcher le héros."""

    def __init__(self, pas, fin=None):
        self.pas, self.fin, self.i, self.jusque, self.mesure, self.route = list(pas), fin, 0, 0, None, None
        self.prise = u.register_slate_post_tick_callback(self.image)

    def image(self, dt):
        try:
            if self.mesure is not None:
                nom, durees, n = self.mesure
                durees.append(dt * 1000)
                if len(durees) < n:
                    return
                d = sorted(durees)
                bilan.setdefault("cadence", {})[nom] = {"images": n, "images_par_seconde": round(1000 * n / sum(d), 1), "moyenne_ms": round(sum(d) / n, 2),
                                                          "mediane_ms": round(d[n // 2], 2), "p95_ms": round(d[int(n * .95)], 2), "max_ms": round(d[-1], 2)}
                self.mesure = None
                ecrit()
            if self.route is not None:
                if not self.route.avance():
                    return
                self.route = None
                ecrit()
            if time.monotonic() < self.jusque:
                return
            if self.i >= len(self.pas):
                return self.arrete()
            geste, *k = self.pas[self.i]
            self.i += 1
            if geste == "attendre":
                self.jusque = time.monotonic() + k[0]
            elif geste == "mesure":
                self.mesure = (k[0], [], k[1])
            elif geste == "marche":
                self.route = Route(*k)
            else:
                geste(*k)
        except Exception as e:
            bilan["erreurs"].append(f"pas {self.i} : {e!r}")
            u.log_error(f"[sauge07] {e!r}")
            self.arrete()

    def arrete(self):
        u.unregister_slate_post_tick_callback(self.prise)
        ecrit()
        niveaux = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if niveaux.is_in_play_in_editor():                             # un pas a échoué pendant la partie : elle ne reste pas ouverte
            niveaux.editor_request_end_play()
        if self.fin:
            self.fin()
        note("Série terminée")
        bilan["termine"] = not bilan["erreurs"]
        ecrit()


class Route:
    """Pousse le héros de point en point, comme un joueur qui avance : rien ne le téléporte. `passe` dit si la maison doit le laisser arriver."""

    def __init__(self, nom, points, delai, s, passe=True):
        self.nom, self.points, self.delai, self.s, self.passe, self.k, self.t = nom, points, delai, s, passe, 0, time.monotonic()

    def avance(self):
        m = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        heros = u.GameplayStatics.get_player_pawn(m, 0)
        p, but = heros.get_actor_location(), self.points[self.k]
        x, y = but[0] * 100 * self.s[0] - p.x, but[1] * 100 * self.s[1] - p.y
        loin = math.hypot(x, y)
        if loin < 18:
            self.k += 1
            return self.k == len(self.points) and self.finie(True, p)
        if time.monotonic() - self.t > self.delai:
            return self.finie(False, p)
        heros.add_movement_input(u.Vector(x / loin, y / loin, 0), 1., True)
        u.GameplayStatics.get_player_controller(m, 0).set_control_rotation(u.Rotator(pitch=-8, yaw=math.degrees(math.atan2(y, x)), roll=0))
        return False

    def finie(self, arrive, p):
        ou = [round(p.x / 100 * self.s[0], 2), round(p.y / 100 * self.s[1], 2), round(p.z / 100 - .9, 2)]
        bilan.setdefault("marche", {})[self.nom] = {"arrive": arrive, "attendu": self.passe, "secondes": round(time.monotonic() - self.t, 1), "pieds_m": ou, "point": self.k}
        if arrive != self.passe:
            bilan["erreurs"].append(f"{self.nom} : le héros {'passe' if arrive else 'reste bloqué'} en {ou}")
        return True


def ouverte():
    """Les captures et la partie ne valent que dans la carte d'essai. Elle s'ouvre seule, sauf si une autre carte attend d'être enregistrée."""
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name().split(".")[0] == CARTE:
        return
    sales = [str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
    if sales:
        raise RuntimeError("Une autre carte n'est pas enregistrée : " + ", ".join(sales))
    if not u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(CARTE):
        raise RuntimeError("Carte d'essai introuvable : l'étape carte d'abord")


def eveille():
    """Par défaut, l'éditeur en arrière-plan ne dessine plus : aucune capture ne sort, et la cadence mesurée est fausse."""
    u.get_default_object(u.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")).set_editor_property("bThrottleCPUWhenNotForeground", False)


def camera(nom):
    return next(a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if a.get_actor_label() == "Vue_" + nom)


def vues(noms=None, suffixe=""):
    """Captures de l'éditeur depuis les caméras de la carte, plus grandes que l'écran : réduites ensuite, elles perdent leur grain et leurs escaliers.

    Après un saut de caméra, Nanite n'a pas encore lu ce qu'elle voit : plantes en miettes, planches absentes. La fenêtre va donc d'abord sur place,
    une première image est prise et jetée, et seule la suivante compte."""
    d = dossier_bilan() / "captures"
    d.mkdir(exist_ok=True)

    def va(n):
        c = camera(n)
        u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(c.get_actor_location(), c.get_actor_rotation())

    def prend(n, f):
        u.AutomationLibrary.take_high_res_screenshot(*PRISE, str(d / f), camera(n))

    pas = [("attendre", 4.)]
    for n in noms or VUES:
        pas += [(va, n), ("attendre", 3.), (prend, n, "jetee.png"), ("attendre", 4.), (prend, n, f"editeur-{n}{suffixe}.png"), ("attendre", 4.)]
    return pas


def finitions():
    """La même façade dans ses trois habits, posés par le code du jeu lui-même. La carte n'est pas enregistrée."""
    if str(ICI.parent / "runtime") not in sys.path:
        sys.path.append(str(ICI.parent / "runtime"))
    fin = importlib.reload(importlib.import_module("orea_finitions"))

    def habille(i, nom):
        acteur = next(a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if a.get_actor_label() == "BP_MaisonSauge07")
        note(f"{nom} : {fin.habille(acteur, i)} matières changées")

    pas = []
    for i, nom in ((1, "aurore"), (2, "crepuscule")):
        pas += [(habille, i, nom)] + vues(("cible",), "-" + nom)
    return pas + [(habille, 0, "origine")]


def joue():
    """La vraie partie : départ, captures du jeu et cadence, avec puis sans la maison."""
    niveaux = u.get_editor_subsystem(u.LevelEditorSubsystem)
    d = (dossier_bilan() / "captures").as_posix()

    def monde():
        return u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()

    def dis(commande):
        u.SystemLibrary.execute_console_command(monde(), commande)

    def vers(nom):
        m = monde()
        cam = next(a for a in u.GameplayStatics.get_all_actors_with_tag(m, "Vue") if a.get_actor_label() == "Vue_" + nom)
        u.GameplayStatics.get_player_controller(m, 0).set_view_target_with_blend(cam)

    def montre(vu):
        m = monde()
        for a in u.GameplayStatics.get_all_actors_with_tag(m, "Sauge07_Essai"):
            if a.get_actor_label() in (*ACTEURS, "Porte"):
                a.set_actor_hidden_in_game(not vu)
                for c in a.get_components_by_class(u.SceneComponent):
                    if isinstance(c, u.LightComponent):
                        c.set_visibility(vu)

    pas = [(niveaux.editor_request_begin_play,), ("attendre", 8.), (dis, "t.MaxFPS 0"), (dis, "r.VSync 0")]
    for n in ("cible", "dedans"):
        pas += [(vers, n), ("attendre", 5.), ("mesure", f"{n}-avec", 400)]
    pas += [(montre, False), (vers, "cible"), ("attendre", 4.), ("mesure", "cible-sans", 400), (montre, True), ("attendre", 2.)]
    for n in ("cible", "porte", "dedans"):
        pas += [(vers, n), ("attendre", 4.), (dis, f'HighResShot 1920x1080 filename="{d}/jeu-{n}.png"'), ("attendre", 4.)]
    return pas + [(niveaux.editor_request_end_play,), ("attendre", 3.)]


def marche(kit, s):
    """Le héros essaie la maison de ses propres pieds : porte close, porte ouverte, chaque coin utile, l'escalier et l'étage."""
    niveaux = u.get_editor_subsystem(u.LevelEditorSubsystem)
    d = (dossier_bilan() / "captures").as_posix()

    def porte(angle):
        m = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        u.GameplayStatics.get_all_actors_with_tag(m, "Porte_EssaiSauge07")[0].set_actor_rotation(u.Rotator(yaw=angle), False)

    def photo(nom):
        u.SystemLibrary.execute_console_command(u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), f'HighResShot 1920x1080 filename="{d}/marche-{nom}.png"')

    bilan["marche"] = {}
    pas = [(niveaux.editor_request_begin_play,), ("attendre", 8.), ("marche", "porte close", [(0, -2.2), (0, 1.3)], 4., s, False), (porte, 96 * s[0] * s[1] * -1)]
    for nom, points in kit["marche"]:                                   # le chemin de plan.py, tracé sur les volumes de collision
        long = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        pas += [("marche", nom, points, 4 + long, s), ("attendre", .4), (photo, nom), ("attendre", 1.6)]
    return pas + [(niveaux.editor_request_end_play,), ("attendre", 2.)]


def main(chemin, choix=()):
    garde_fou()
    mat = importlib.reload(importlib.import_module("unreal_matieres"))
    choix = choix or ("textures", "matieres", "modeles", "maison", "carte")
    inconnus = [e for e in choix if e not in ETAPES]
    if inconnus:
        raise ValueError("Étape inconnue : " + ", ".join(inconnus))
    vieux = dossier_bilan() / "bilan.json"
    if vieux.exists() and "textures" not in choix:
        bilan.update({k: v for k, v in json.loads(vieux.read_text("utf-8")).items() if k not in ("erreurs", "termine")}, erreurs=[])
    try:
        src, kit = lit_kit(chemin)
        if "textures" in choix:
            textures(src, kit, mat)
        if "matieres" in choix:
            matieres(kit, mat)
        if "modeles" in choix or "suite" in choix:
            refaits = modeles(src, kit, mat, "suite" in choix)
            if refaits and not {"maison", "carte"} <= set(choix):
                note("Pièces refaites à neuf, la maison et sa carte suivent : " + ", ".join(refaits))
                choix = (*choix, "maison", "carte")
        s = signes(kit) if {"modeles", "maison", "carte", "marche"} & set(choix) else None
        if "maison" in choix:
            entier(kit)
            maison(kit, s)
        if "carte" in choix:
            carte(kit, s, mat)
        suite = []
        if {"vues", "finitions", "jeu", "marche"} & set(choix):
            ouverte()
            eveille()
        if "vues" in choix:
            suite += [(averse, mat, .4)] + vues() + [(averse, mat, 0.)]       # il vient de pleuvoir : les murs sèchent, le ponton brille encore
        if "finitions" in choix:
            suite += finitions()
        if "jeu" in choix:
            suite += [(averse, mat, .4)] + joue() + [(averse, mat, 0.)]
        if "marche" in choix:
            suite += marche(kit, s)
        if suite:
            return Serie(suite, lambda: averse(mat, 0.))               # la pluie d'essai cesse, même après une erreur
        bilan["termine"] = True
    except Exception as e:
        bilan["erreurs"].append(str(e))
        raise
    finally:
        ecrit()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    SERIE = main(sys.argv[1], tuple(sys.argv[2:]))
