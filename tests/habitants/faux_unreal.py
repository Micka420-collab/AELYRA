"""Faux éditeur Unreal 5.9, pour éprouver nos scripts d'import avant de prendre la place de quelqu'un sur le PC.

Tous les noms viennent de `api_unreal.json`, relevé dans la documentation d'Epic : une classe, une méthode, un
argument ou une valeur d'énumération qui n'y est pas échoue ici comme dans l'éditeur. Les propriétés ont leur type et
leur droit d'écriture. Ce que le moteur ferait est imité au plus court, avec ses pièges connus :

- une structure lue dans un asset est une copie ; la modifier sans la reposer ne change rien ;
- une variable de Blueprint naît privée et n'existe qu'après compilation ;
- une matière refuse une texture dont la compression ne va pas avec son échantillonneur ;
- un asset modifié reste à enregistrer : `m.a_enregistrer()` dit lesquels.

Ce n'est pas un essai dans Unreal : ni l'image, ni la vitesse, ni la mémoire ne sont vues ici.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import types
from pathlib import Path

API = json.loads((Path(__file__).parent / "api_unreal.json").read_text(encoding="utf-8"))
ENTIERS, REELS, TEXTES = {"int", "int32", "int64", "uint8", "uint16", "uint32"}, {"float", "double"}, {"str", "Name", "Text"}
FAIT: dict = {}                     # « Classe.méthode » : ce que notre faux sait imiter
DEFAUTS = {                         # volontairement mauvais, comme après un import par défaut : le script doit tout régler
    "SkeletalMeshBuildSettings": dict(recompute_normals=True, compute_weighted_normals=True, recompute_tangents=True, use_mikk_t_space=False, remove_degenerates=True),
    "Texture2D": dict(srgb=True, flip_green_channel=True), "AssetImportTask": dict(automated=False),
    "FbxImportUI": dict(import_materials=True, import_textures=True, create_physics_asset=True, automated_import_should_detect_type=True),
    "FbxSkeletalMeshImportData": dict(convert_scene=True, compute_weighted_normals=True), "FbxAnimSequenceImportData": dict(convert_scene=True, use_default_sample_rate=True),
    "PerPlatformFloat": dict(default=1.0), "Actor": {}}


class Refus(Exception):
    """Ce que l'éditeur refuserait."""


def fait(classe):
    def pose(f):
        nom = f.__name__.rstrip("_")
        trouve(classe, nom)
        FAIT[f"{classe}.{nom}"] = f
        return f
    return pose


def trouve(classe, methode):
    """La signature publiée, cherchée aussi chez les classes mères. Erreur si Epic ne publie pas ce nom."""
    c = classe
    while c in API:
        if methode in API[c].get("m", {}):
            s = API[c]["m"][methode]
            fixe = s.startswith("@")
            return c, fixe, [(a.rstrip("="), a.endswith("=")) for a in s.lstrip("@ ").split()]
        c = API[c].get("mere")
    raise AttributeError(f"Epic ne publie pas {classe}.{methode}")


def range_arguments(ou, signature, args, kw):
    noms = [a for a, _ in signature]
    if len(args) > len(noms):
        raise TypeError(f"{ou} : {len(args)} arguments pour {len(noms)}")
    d = dict(zip(noms, args))
    for k, v in kw.items():
        if k not in noms or k in d:
            raise TypeError(f"{ou} : argument inattendu, {k}")
        d[k] = v
    manque = [a for a, libre in signature if not libre and a not in d]
    if manque:
        raise TypeError(f"{ou} : il manque {manque}")
    return d


class Valeur:
    """Une valeur d'énumération."""

    def __init__(self, classe, nom):
        self.classe, self.name = classe, nom

    def __repr__(self):
        return f"{self.classe}.{self.name}"

    def __deepcopy__(self, _):
        return self


class Objet:
    """Un objet du moteur. Ses propriétés sont celles que publie Epic, avec leur type."""
    _classe, _m = "Object", None

    def __init__(self, outer=None, name="None"):
        d = self.__dict__
        d["_p"], d["_nom"], d["_chemin"], d["_sale"], d["_a_nous"] = {}, str(name), None, False, True

    @classmethod
    def _champs(cls):
        """Propriétés publiées : nom -> (type, modifiable). Les classes mères comptent."""
        if "_cache" not in cls.__dict__:
            r, c = {}, cls._classe
            while c in API:
                for k, droit in (("p", True), ("ro", False)):
                    for n, g in API[c].get(k, {}).items():
                        r.setdefault(n, (g, droit))
                c = API[c].get("mere")
            cls._cache = r
        return cls._cache

    def _genre(self, k):
        try:
            return self._champs()[k]
        except KeyError:
            raise Refus(f"{self._classe} : propriété inconnue, {k}") from None

    def _lit(self, k):
        genre, _ = self._genre(k)
        if k not in self._p:
            self._p[k] = self._defaut(k, genre)
        return self._p[k]

    def _defaut(self, k, genre):
        c = self._classe
        while c:
            if k in DEFAUTS.get(c, {}):
                return DEFAUTS[c][k]
            c = API.get(c, {}).get("mere")
        if genre == "bool":
            return False
        if genre in ENTIERS:
            return 0
        if genre in REELS:
            return 0.0
        if genre in TEXTES:
            return ""
        if genre.startswith("Array["):
            return []
        x = self._m.__dict__.get(genre)
        return x() if isinstance(x, type) and (issubclass(x, Structure) or self._classe == "FbxImportUI" and k.endswith("_import_data")) else None

    def get_editor_property(self, name):
        return copy.deepcopy(self._lit(name)) if not isinstance(self._lit(name), Objet) or isinstance(self._lit(name), Structure) else self._lit(name)

    def set_editor_property(self, name, value, notify_mode=None):
        genre, droit = self._genre(name)
        if not droit:
            raise Refus(f"{self._classe} : {name} est en lecture seule")
        if not self._a_nous:
            raise AssertionError(f"le script modifie un asset qui n'est pas à lui : {self._nom}.{name}")
        if not self._m.convient(genre, value):
            raise TypeError(f"{self._classe}.{name} attend {genre}, reçu {value!r}")
        self._p[name] = copy.deepcopy(value) if isinstance(value, (Structure, list, tuple)) else value
        self._touche()

    def _touche(self):
        self.__dict__["_sale"] = True

    def __deepcopy__(self, _):
        return self

    def __getattr__(self, k):
        if k.startswith("_"):
            raise AttributeError(k)
        trouve(self._classe, k)
        raise NotImplementedError(f"le faux Unreal n'imite pas encore {self._classe}.{k}")


class Structure(Objet):
    """Une structure : ses champs se lisent aussi comme des attributs, et elle se copie."""

    def __init__(self, *valeurs, **nommees):
        super().__init__()
        directs = API[self._classe].get("directes", [])
        ordre = {"Vector": "xyz", "Vector4": "xyzw", "LinearColor": "rgba", "Rotator": ("roll", "pitch", "yaw")}.get(self._classe, directs)
        for k, v in {**dict(zip(ordre, valeurs)), **nommees}.items():
            self._p[k] = float(v) if self._classe in ("Vector", "Vector4", "LinearColor", "Rotator") else v
        if self._classe in ("Vector", "Vector4", "LinearColor", "Rotator"):
            for k in ordre:
                self._p.setdefault(k, 1.0 if k == "a" else 0.0)

    @classmethod
    def static_struct(cls):
        return ("structure", cls._classe)

    def copy(self):
        return copy.deepcopy(self)

    def to_tuple(self):
        return self._p["tuple"] if "tuple" in self._p else tuple(self._p.values())

    def __deepcopy__(self, memo):
        n = type(self)()
        n.__dict__["_p"] = {k: copy.deepcopy(v, memo) for k, v in self._p.items()}
        return n

    def __eq__(self, autre):
        return type(self) is type(autre) and self._p == autre._p

    __hash__ = None

    def __getattr__(self, k):
        if k.startswith("_"):
            raise AttributeError(k)
        if k in API[self._classe].get("directes", []):
            return self._p[k] if k in self._p else self._lit(k)
        return super().__getattr__(k)

    def __setattr__(self, k, v):
        if k not in API[self._classe].get("directes", []):
            raise AttributeError(f"{self._classe}.{k}")
        self._p[k] = v


# ---- lire un FBX -----------------------------------------------------------------------------------------------------
def lit_fbx(chemin):
    """Ce qu'un importateur verrait dans un FBX : os, matières, formes, jeux de coordonnées, hauteur ou durée.

    Accepte aussi un fichier de texte JSON, qui décrit la même chose : les essais n'ont pas besoin de Blender.
    """
    b = Path(chemin).read_bytes()
    if not b.startswith(b"Kaydara FBX Binary"):
        return json.loads(b.decode("utf-8"))
    import zlib
    version = struct.unpack_from("<I", b, 23)[0]
    tete = struct.Struct("<QQQB" if version >= 7500 else "<IIIB")

    def noeud(i, garde):
        fin, n, _, l = tete.unpack_from(b, i)
        i += tete.size
        if fin == 0:
            return None, i
        nom = b[i:i + l].decode()
        i += l
        props = []
        for _ in range(n):
            t = chr(b[i])
            i += 1
            if t in "YCIFDL":
                f = {"Y": "<h", "C": "<?", "I": "<i", "F": "<f", "D": "<d", "L": "<q"}[t]
                props.append(struct.unpack_from(f, b, i)[0])
                i += struct.calcsize(f)
            elif t in "SR":
                k = struct.unpack_from("<I", b, i)[0]
                props.append(b[i + 4:i + 4 + k])
                i += 4 + k
            else:
                k, code, taille = struct.unpack_from("<III", b, i)
                i += 12
                if garde(nom):
                    x = zlib.decompress(b[i:i + taille]) if code else b[i:i + taille]
                    props.append(struct.unpack(f"<{k}{dict(f='f', d='d', l='q', i='i', b='b', c='b')[t]}", x))
                else:
                    props.append(k)
                i += taille
        enfants = []
        while i < fin:
            e, i = noeud(i, garde)
            if e is None:
                break
            enfants.append(e)
        return (nom, props, enfants), fin

    arbre, i = {}, 27
    while True:
        n, i = noeud(i, lambda nom: nom in ("Vertices", "KeyTime"))
        if n is None:
            break
        arbre.setdefault(n[0], []).append(n)
    fils = lambda n, nom: [e for e in n[2] if e[0] == nom]
    texte = lambda x: x.split(b"\x00\x01")[0].decode("utf-8")
    reglages = {p[1][0].decode(): p[1][4:] for e in fils(arbre["GlobalSettings"][0], "Properties70") for p in fils(e, "P")}
    objets = arbre["Objects"][0][2]
    formes = [texte(o[1][1]) for o in objets if o[0] == "Geometry" and o[1][2] == b"Shape"]
    mailles = [o for o in objets if o[0] == "Geometry" and o[1][2] == b"Mesh"]
    r = {"os": [texte(o[1][1]) for o in objets if o[0] == "Model" and o[1][2] == b"LimbNode"], "formes": sorted(set(formes)),
         "matieres": [texte(o[1][1]) for o in objets if o[0] == "Material"], "unite": reglages.get("UnitScaleFactor", [None])[0],
         "haut": reglages.get("UpAxis", [None])[0], "devant": reglages.get("FrontAxis", [None])[0]}
    if mailles:
        r["sommets"] = sum(len(fils(o, "Vertices")[0][1][0]) // 3 for o in mailles)
        r["jeux_uv"] = min(len(fils(o, "LayerElementUV")) for o in mailles)
        r["couleurs"] = all(fils(o, "LayerElementColor") for o in mailles)
        r["normales"] = all(fils(o, "LayerElementNormal") for o in mailles)
        # la hauteur est donnée dans le repère du fichier : l'axe « UpAxis », remis à l'échelle par l'objet et l'unité
        r["boites"] = [[min(c), max(c)] for o in mailles for c in [fils(o, "Vertices")[0][1][0][k::3] for k in range(3)]]
    cles = [fils(o, "KeyTime")[0][1][0] for o in objets if o[0] == "AnimationCurve"]
    if cles:
        r["duree"] = (max(k[-1] for k in cles) - min(k[0] for k in cles)) / 46186158000.0
        r["courbes"] = len(cles)
    return r


# ---- la langue de graphe des Blueprints d'animation --------------------------------------------------------------------------
def lit_graphe(texte):
    """Lit un graphe écrit en parenthèses. `nom` entre accents graves, "chaîne", nombre, mot ou :étiquette."""
    jetons = re.findall(r'"(?:[^"\\\n])*"|:`[^`]+`|`[^`]+`|[()\[\]]|[^\s()\[\]]+', texte)
    if "".join(jetons) != re.sub(r'\s+(?=(?:[^"]*"[^"]*")*[^"]*$)', "", texte):
        raise Refus("graphe : caractères perdus à la lecture")
    i = 0

    def liste(fin):
        nonlocal i
        r = []
        while True:
            if i >= len(jetons):
                raise Refus("graphe : parenthèse jamais fermée")
            j = jetons[i]
            i += 1
            if j == fin:
                return r
            if j in ")]":
                raise Refus("graphe : parenthèse en trop")
            r.append(liste(")") if j == "(" else ["[", *liste("]")] if j == "[" else j)

    r = []
    while i < len(jetons):
        j = jetons[i]
        i += 1
        if j != "(":
            raise Refus(f"graphe : « {j} » hors de toute parenthèse")
        r.append(liste(")"))
    return r


NOEUDS = {                          # les nœuds que nous employons, et leurs broches ; les deux « LookAt » restent à voir dans l'éditeur
    "SequencePlayer": {"Sequence", "bLoopAnimation", "PlayRate", "StartPosition"}, "BlendListByInt": {"ActiveChildIndex", "BlendTime", "ChildUpateMode", "BlendType"},
    "Slot": {"Source", "SlotName", "bAlwaysUpdateSourcePose"}, "LocalToComponentSpace": {"LocalPose"}, "ComponentToLocalSpace": {"ComponentPose"},
    "LookAt": {"ComponentPose", "BoneToModify", "LookAtLocation", "LookAt_Axis", "LookAtClamp", "Alpha", "LODThreshold"}, "Root": {"Result"}}


def verifie_graphe(m, blueprint, texte):
    """Chaque nom est lié avant d'être cité, chaque geste existe sur le bon squelette, chaque variable est compilée."""
    (racine,) = lit_graphe(texte)
    if racine[:2] != ["animgraph", "`AnimGraph`"]:
        raise Refus("graphe : en-tête inattendu")
    lies, lus = {}, []

    def valeur(v):
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0].startswith("`self."):
                nom = v[0][6:-1]
                if nom not in blueprint._variables or not blueprint._variables[nom]["compilee"]:
                    raise Refus(f"graphe : variable inconnue ou non compilée, {nom}")
                lus.append(nom)
            elif v and v[0] == "struct":
                for x in v[2::2]:
                    valeur(x)
            elif v and v[0] == "[":
                for x in v[1:]:
                    float(x)
            else:
                raise Refus(f"graphe : valeur incomprise, {v[:2]}")
        elif not (v in lies or v in ("true", "false") or v[0] == '"' or re.fullmatch(r"-?\d+(\.\d+)?", v) or v in ("ResetChildOnActivate", "HermiteCubic")):
            raise Refus(f"graphe : « {v} » n'est pas encore lié")
    for phrase in racine[2:]:
        mot, nom, noeud = phrase
        if mot != "bind" or nom in lies:
            raise Refus(f"graphe : phrase refusée, {mot} {nom}")
        genre, broches = noeud[0].strip("`"), dict(zip((x[2:-1] for x in noeud[1::2]), noeud[2::2]))
        if genre not in NOEUDS:
            raise Refus(f"graphe : nœud inconnu, {genre}")
        inconnues = {b for b in broches if b not in NOEUDS[genre] and not (genre == "BlendListByInt" and re.fullmatch(r"BlendPose_\d+", b))}
        if inconnues or len(noeud) % 2 == 0:
            raise Refus(f"graphe : broches inconnues sur {genre}, {inconnues}")
        for v in broches.values():
            valeur(v)
        if genre == "SequencePlayer":
            a = m.assets.get(broches["Sequence"].strip('"'))
            if a is None or a._classe != "AnimSequence" or a._p["skeleton"] is not blueprint._p["target_skeleton"]:
                raise Refus(f"graphe : geste introuvable ou d'un autre squelette, {broches['Sequence']}")
        if genre == "BlendListByInt":
            n = sum(b.startswith("BlendPose_") for b in broches)
            if {f"BlendPose_{k}" for k in range(n)} - set(broches) or len(broches["BlendTime"]) != n + 1:
                raise Refus("graphe : autant de poses que de temps de fondu, numérotées depuis zéro")
        lies[nom] = genre
    if lies.get("Output") != "Root":
        raise Refus("graphe : aucune sortie")
    return lies, lus


# ---- ce que fait le moteur ------------------------------------------------------------------------------------------------------
SORTIES = {"MaterialExpressionVertexColor": ("RGB", "R", "G", "B", "A"), "MaterialExpressionVectorParameter": ("RGB", "R", "G", "B", "A", "RGBA")}
LARGEUR = {"": None, "RGB": 3, "RGBA": 4, "R": 1, "G": 1, "B": 1, "A": 1}
NOTE = "interdit par le faux Unreal : "


def nom_d_asset(objet_ou_chemin):
    return objet_ou_chemin.split(".")[0]


@fait("EditorAssetLibrary")
def does_asset_exist(m, _, asset_path):
    return nom_d_asset(asset_path) in m.assets


@fait("EditorAssetLibrary")
def get_metadata_tag(m, _, object, tag):
    return object._etiquettes.get(tag, "") if hasattr(object, "_etiquettes") else ""


@fait("EditorAssetLibrary")
def set_metadata_tag(m, _, object, tag, value):
    assert isinstance(value, str)
    object.__dict__.setdefault("_etiquettes", {})[tag] = value
    object._touche()


@fait("EditorAssetLibrary")
def save_loaded_asset(m, _, asset_to_save, only_if_is_dirty=True):
    if m.pannes.get("enregistrement") == asset_to_save._nom:
        return False
    if not asset_to_save._a_nous:
        raise AssertionError(f"{NOTE}enregistrer {asset_to_save._chemin}")
    asset_to_save.__dict__["_sale"] = False
    m.note("enregistre", asset_to_save._chemin)
    return True


@fait("EditorAssetLibrary")
def rename_loaded_asset(m, _, source_asset, destination_asset_path):
    if destination_asset_path in m.assets:
        return False
    del m.assets[source_asset._chemin]
    m.range(source_asset, destination_asset_path)
    for a in m.assets.values():                                      # ceux qui le citent doivent être enregistrés à nouveau
        if source_asset in [v for v in a._p.values() if isinstance(v, Objet)]:
            a._touche()
    return True


@fait("AssetToolsHelpers")
def get_asset_tools(m, _):
    return m.AssetTools()


@fait("AssetTools")
def create_asset(m, _, asset_name, package_path, asset_class, factory, calling_context=None, overwrite_existing=False):
    chemin = f"{package_path}/{asset_name}"
    assert chemin not in m.assets, f"{chemin} existe déjà"
    attendu = {"Material": "MaterialFactoryNew", "MaterialInstanceConstant": "MaterialInstanceConstantFactoryNew", "Texture2DArray": "Texture2DArrayFactory",
               "AnimBlueprint": "AnimBlueprintFactory"}[asset_class._classe]
    if factory._classe != attendu:
        raise Refus(f"{asset_class._classe} ne se crée pas avec {factory._classe}")
    a = asset_class(name=asset_name)
    if attendu == "AnimBlueprintFactory":
        if factory._lit("target_skeleton") is None:
            raise Refus("un Blueprint d'animation demande un squelette")
        a._p["target_skeleton"] = factory._lit("target_skeleton")
        a.__dict__["_variables"] = {}
    m.range(a, chemin)
    a._touche()
    m.note("cree", chemin)
    return a


def _lit_png(chemin):
    b = Path(chemin).read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise Refus(f"{chemin} n'est pas un PNG")
    return struct.unpack(">II", b[16:24])


@fait("AssetTools")
def import_asset_tasks(m, _, import_tasks):
    for t in import_tasks:
        fichier, nom = t._lit("filename"), t._lit("destination_name")
        chemin = f"{t._lit('destination_path')}/{nom}"
        assert os.path.isfile(fichier), fichier
        assert t._lit("automated"), "une boîte de dialogue bloquerait l'éditeur"
        m.note("importe", os.path.basename(fichier), chemin)
        if m.pannes.get("import") == nom:
            continue
        ancien = m.assets.get(chemin)
        if ancien is not None and not t._lit("replace_existing"):
            raise Refus(f"{chemin} existe et ne serait pas remplacé")
        if fichier.endswith(".png"):
            a = ancien or m.Texture2D(name=nom)
            a.__dict__["_taille"] = _lit_png(fichier)
            if any(x & (x - 1) for x in a._taille):
                raise Refus(f"{nom} : {a._taille}, une texture sans puissance de deux n'a pas de versions réduites")
        else:
            a = m.importe_fbx(t, fichier, nom, ancien)
        m.range(a, chemin)
        a._touche()


@fait("SkeletalMesh")
def get_imported_bounds(m, moi):
    bas, haut = moi._bornes
    b = m.BoxSphereBounds()
    b._p.update(origin=m.Vector(0, 0, (bas + haut) / 2), box_extent=m.Vector(60, 40, (haut - bas) / 2), sphere_radius=haut)
    return b


@fait("SkeletalMesh")
def get_all_morph_target_names(m, moi):
    return list(moi._formes)


@fait("AnimationAsset")
def get_play_length(m, moi):
    return moi._duree


@fait("SkeletalMeshEditorSubsystem")
def import_lod(m, _, base_mesh, lod_index, source_filename):
    assert os.path.isfile(source_filename) and m.cvars[m.INTERCHANGE] == 0, "Interchange recalculerait les normales"
    if m.pannes.get("lod") == lod_index or lod_index > len(base_mesh._niveaux):
        return -1
    f = lit_fbx(source_filename)
    if set(f["os"]) - set(base_mesh._p["skeleton"]._os):
        raise Refus(f"niveau {lod_index} : os inconnus du squelette")
    if set(f["matieres"]) - {x._p["material_slot_name"] for x in base_mesh._lit("materials")}:
        raise Refus(f"niveau {lod_index} : matières inconnues du niveau 0, {f['matieres']}")
    base_mesh._niveaux[lod_index:] = [f["sommets"]]
    base_mesh._constructions[lod_index:] = [m.SkeletalMeshBuildSettings()]
    base_mesh._ecrans[lod_index:] = [1.0]
    base_mesh._touche()
    return lod_index


@fait("SkeletalMeshEditorSubsystem")
def get_lod_count(m, _, skeletal_mesh):
    return len(skeletal_mesh._niveaux)


@fait("SkeletalMeshEditorSubsystem")
def get_num_verts(m, _, skeletal_mesh, lod_index):
    return skeletal_mesh._niveaux[lod_index]


@fait("SkeletalMeshEditorSubsystem")
def get_lod_build_settings(m, _, skeletal_mesh, lod_index):
    return copy.deepcopy(skeletal_mesh._constructions[lod_index])


@fait("SkeletalMeshEditorSubsystem")
def set_lod_build_settings(m, _, skeletal_mesh, lod_index, build_options):
    skeletal_mesh._constructions[lod_index] = copy.deepcopy(build_options)
    skeletal_mesh._touche()


@fait("SkeletalMeshEditorSubsystem")
def get_lod_properties(m, _, skeletal_mesh, lod_index):
    return {"ScreenSize": f"(Default={skeletal_mesh._ecrans[lod_index]:.6f})", "LODHysteresis": "0.020000"}


@fait("SkeletalMeshEditorSubsystem")
def set_lod_properties(m, moi, skeletal_mesh, lod_index, properties):
    if set(properties) - set(get_lod_properties(m, moi, skeletal_mesh, lod_index)):
        raise Refus("réglage de niveau inconnu")
    if "ScreenSize" in properties:
        skeletal_mesh._ecrans[lod_index] = float(re.fullmatch(r"\(Default=([\d.]+)\)", properties["ScreenSize"])[1])
    skeletal_mesh._touche()


# matières
@fait("MaterialEditingLibrary")
def delete_all_material_expressions(m, _, material):
    material.__dict__["_noeuds"], material.__dict__["_liens"], material.__dict__["_sorties"] = [], {}, {}
    material._touche()


@fait("MaterialEditingLibrary")
def create_material_expression(m, _, material, expression_class, node_pos_x=0, node_pos_y=0):
    if not expression_class._classe.startswith("MaterialExpression") or expression_class._classe == "MaterialExpression":
        raise Refus("ce n'est pas un nœud de matière")
    n = expression_class()
    n.__dict__["_matiere"] = material
    material._noeuds.append(n)
    return n


def _entrees(n):
    if n._classe == "MaterialExpressionCustom":
        return [e._p["input_name"] for e in n._lit("inputs")]
    return ["UVs", "Tex", "MipValue"] if "TextureSample" in n._classe else []


def _sorties(n):
    if "TextureSample" in n._classe:
        return ("RGB", "R", "G", "B", "A", "RGBA")
    return SORTIES.get(n._classe, ("",))


@fait("MaterialEditingLibrary")
def connect_material_expressions(m, _, from_expression, from_output_name, to_expression, to_input_name):
    if from_output_name and from_output_name not in _sorties(from_expression) or to_input_name not in _entrees(to_expression):
        return False
    from_expression._matiere._liens[id(to_expression), to_input_name] = (from_expression, from_output_name or _sorties(from_expression)[0])
    return True


@fait("MaterialEditingLibrary")
def connect_material_property(m, _, from_expression, from_output_name, property_):
    if from_output_name and from_output_name not in _sorties(from_expression):
        return False
    from_expression._matiere._sorties[property_.name] = (from_expression, from_output_name or _sorties(from_expression)[0])
    return True


def _largeur(mat, n, sortie, vus=()):
    """Nombre de canaux qui sortent d'un nœud ; vérifie au passage tout ce qui l'alimente."""
    assert id(n) not in vus, "boucle dans la matière"
    c = n._classe
    if "TextureSample" in c:
        t, genre = n._lit("texture"), n._lit("sampler_type")
        if t is None or genre is None:
            raise Refus(f"{n._lit('parameter_name')} : texture ou échantillonneur absent")
        comp, srgb = t._lit("compression_settings"), t._lit("srgb")
        attendu = {"TC_NORMALMAP": "SAMPLERTYPE_NORMAL", "TC_MASKS": "SAMPLERTYPE_MASKS"}.get(comp.name if comp else "", "SAMPLERTYPE_COLOR" if srgb else "SAMPLERTYPE_LINEAR_COLOR")
        if genre.name != attendu:
            raise Refus(f"{n._lit('parameter_name')} : échantillonneur {genre.name}, il faut {attendu}")
        uv, pile = mat._liens.get((id(n), "UVs")), t._classe == "Texture2DArray"
        if pile != c.endswith("2DArray"):
            raise Refus(f"{n._lit('parameter_name')} : pile et nœud ne vont pas ensemble")
        if uv is None and pile or uv is not None and _largeur(mat, *uv, (*vus, id(n))) != (3 if pile else 2):
            raise Refus(f"{n._lit('parameter_name')} : coordonnées de mauvaise largeur")
        return LARGEUR[sortie]
    if c == "MaterialExpressionCustom":
        entrees = {}
        for e in _entrees(n):
            if (id(n), e) not in mat._liens:
                raise Refus(f"{n._lit('description')} : entrée {e} non reliée")
            entrees[e] = _largeur(mat, *mat._liens[id(n), e], (*vus, id(n)))
        m = n._m
        m.hlsl.append((n._lit("description"), n._lit("code"), entrees))
        return int(n._lit("output_type").name[-1])
    return {"MaterialExpressionTextureCoordinate": 2, "MaterialExpressionScalarParameter": 1, "MaterialExpressionConstant": 1, "MaterialExpressionTwoSidedSign": 1}.get(c) or LARGEUR[sortie]


@fait("MaterialEditingLibrary")
def recompile_material(m, _, material):
    if m.pannes.get("compilation"):
        return list(m.pannes["compilation"])
    attendu = {"MP_BASE_COLOR": 3, "MP_NORMAL": 3, "MP_ROUGHNESS": (1, 3), "MP_METALLIC": 1, "MP_SPECULAR": 1, "MP_AMBIENT_OCCLUSION": 1, "MP_OPACITY_MASK": (1, 3), "MP_CUSTOM_DATA0": 1}
    masque = material._lit("blend_mode")
    if ("MP_OPACITY_MASK" in material._sorties) != (masque is not None and masque.name == "BLEND_MASKED"):
        return ["masque d'opacité et mode de mélange ne vont pas ensemble"]
    erreurs = []
    for p, (n, s) in material._sorties.items():
        l = _largeur(material, n, s)
        if l not in (attendu[p] if isinstance(attendu[p], tuple) else (attendu[p],)):
            erreurs.append(f"{p} reçoit {l} canaux")
    noms = [n._lit("parameter_name") for n in material._noeuds if "parameter_name" in n._champs()]
    if len(noms) != len(set(noms)):
        erreurs.append("deux réglages du même nom")
    if not erreurs:
        erreurs = compile_hlsl(m.hlsl)
    m.hlsl.clear()
    material.__dict__["_reglages"] = noms
    return erreurs


def compile_hlsl(morceaux):
    """Passe les petits textes de matière dans un vrai compilateur, s'il est là (paquet Ubuntu glslang-tools)."""
    outil = shutil.which("glslangValidator")
    if outil is None or not morceaux:
        return []
    L = ["struct FMaterialPixelParameters { float4 SvPosition; }; static FMaterialPixelParameters Parameters;", "struct FView { uint StateFrameIndexMod8; }; static FView View;"]      # ce qu'Unreal met à portée d'un nœud Custom
    for k, (titre, code, entrees) in enumerate(morceaux):
        args = ", ".join(f"float{'' if n == 1 else n} {e}" for e, n in entrees.items())
        L.append(f"// {titre}\nfloat3 f{k}({args}) {{\n{code}\n}}")
    L.append("float4 main(float4 p : SV_Position, float4 q : TEXCOORD0) : SV_Target { float3 s = 0;")
    L += [f"s += f{k}({', '.join('q.x' if n == 1 else 'q.' + 'xyzw'[:n] for n in entrees.values())});" for k, (_, _, entrees) in enumerate(morceaux)]
    L.append("return float4(s, 1); }")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.frag"
        f.write_text("\n".join(L), encoding="utf-8")
        r = subprocess.run([outil, "-D", "-V", "-e", "main", "-S", "frag", "-o", str(Path(d) / "m.spv"), str(f)], capture_output=True, text=True, timeout=60)
    return [] if r.returncode == 0 else [x for x in r.stdout.splitlines() if "ERROR" in x or "error" in x] or [r.stdout + r.stderr]


@fait("MaterialEditingLibrary")
def set_material_instance_parent(m, _, instance, new_parent):
    instance._p["parent"] = new_parent
    instance._touche()


def _regle(instance, nom, genre, valeur):
    if nom not in instance._p["parent"]._reglages:
        raise Refus(f"{instance._nom} : la matière mère n'a pas de réglage {nom}")
    instance.__dict__.setdefault("_valeurs", {})[nom] = (genre, valeur)
    instance._touche()
    return True


@fait("MaterialEditingLibrary")
def set_material_instance_texture_parameter_value(m, _, instance, parameter_name, value, association=None):
    return _regle(instance, parameter_name, "texture", value)


@fait("MaterialEditingLibrary")
def set_material_instance_vector_parameter_value(m, _, instance, parameter_name, value, association=None):
    return _regle(instance, parameter_name, "couleur", value)


@fait("MaterialEditingLibrary")
def update_material_instance(m, _, instance):
    return None


# Blueprints
@fait("BlueprintEditorLibrary")
def get_basic_type_by_name(m, _, type_name):
    if type_name not in ("int", "int64", "byte", "bool", "real", "float", "double", "name", "string", "text"):
        raise Refus(f"{type_name} deviendrait un entier sans prévenir")
    return ("simple", type_name)


@fait("BlueprintEditorLibrary")
def get_struct_type(m, _, struct_type):
    assert struct_type[0] == "structure"
    return struct_type


@fait("BlueprintEditorLibrary")
def add_member_variable(m, _, blueprint, member_name, variable_type):
    if member_name in blueprint._variables:
        return False
    blueprint._variables[member_name] = {"genre": variable_type, "ouverte": False, "compilee": False}
    blueprint._touche()
    return True


@fait("BlueprintEditorLibrary")
def set_blueprint_variable_instance_editable(m, _, blueprint, variable_name, instance_editable):
    blueprint._variables[variable_name]["ouverte"] = instance_editable


@fait("BlueprintEditorLibrary")
def compile_blueprint(m, _, blueprint):
    if m.pannes.get("blueprint"):
        return False
    for v in blueprint._variables.values():
        v["compilee"] = True
    return True


def ecrit_graphe(m, chemin, texte, graphe):
    assert graphe == "AnimGraph"
    a = m.assets[nom_d_asset(chemin)]
    lies, lus = verifie_graphe(m, a, texte)
    a.__dict__["_graphe"], a.__dict__["_lies"], a.__dict__["_lus"] = texte, lies, lus
    a._touche()
    return types.SimpleNamespace(warnings=list(m.pannes.get("graphe", [])), revision="r1")


# éditeur
@fait("LevelEditorSubsystem")
def is_in_play_in_editor(m, _):
    return m.pannes.get("partie", False)


@fait("UnrealEditorSubsystem")
def get_editor_world(m, _):
    return "monde"


@fait("EditorActorSubsystem")
def get_all_level_actors(m, _):
    return list(m.acteurs)


@fait("SystemLibrary")
def get_console_variable_int_value(m, _, variable_name):
    return m.cvars[variable_name]


@fait("SystemLibrary")
def execute_console_command(m, _, world_context_object, command, specific_player=None):
    assert world_context_object == "monde"
    k, v = command.rsplit(" ", 1)
    m.cvars[k] = int(v) if k in m.cvars else m.cvars[k]
    m.note("console", command)


@fait("SystemLibrary")
def sphere_trace_single(m, _, world_context_object, start, end, radius, trace_channel, trace_complex, actors_to_ignore, draw_debug_type, ignore_self=True, **reste):
    return m.touche(start, end, radius, radius)


@fait("SystemLibrary")
def capsule_trace_single(m, _, world_context_object, start, end, radius, half_height, trace_channel, trace_complex, actors_to_ignore, draw_debug_type, ignore_self=True, **reste):
    assert half_height >= radius, "la demi-hauteur d'une capsule comprend ses deux boules"
    return m.touche(start, end, radius, half_height)


@fait("Actor")
def get_actor_label(m, moi, create_if_none=True):
    return moi._nom


@fait("Actor")
def get_actor_bounds(m, moi, only_colliding_components, include_from_child_actors=False, **reste):
    return m.Vector(*moi._centre), m.Vector(*moi._demi)


@fait("Actor")
def get_actor_location(m, moi):
    return m.Vector(moi._centre[0], moi._centre[1], moi._centre[2] - moi._demi[2])


@fait("Actor")
def get_actor_rotation(m, moi):
    return m.Rotator(0.0, 0.0, 0.0)


@fait("Paths")
def project_saved_dir(m, _):
    return m.saved


@fait("Paths")
def project_content_dir(m, _):
    return m.content


@fait("Paths")
def convert_relative_path_to_full(m, _, path, base_path=""):
    return os.path.abspath(path)


def module(saved, content):
    """Un éditeur neuf. `m.assets`, `m.journal`, `m.pannes` (pannes provoquées), `m.tourne()` pour faire passer des images."""
    m = types.ModuleType("unreal")
    m.assets, m.journal, m.pannes, m.hlsl, m.acteurs = {}, [], {}, [], []
    m.saved, m.content, m.INTERCHANGE = str(saved), str(content), "Interchange.FeatureFlags.Import.FBX"
    m.cvars = {m.INTERCHANGE: 1}
    m.note = lambda *a: m.journal.append(a)

    def methode(classe, nom):
        ou, fixe, signature = trouve(classe, nom)
        # une méthode annoncée « de classe » se refuse sur rien ; les autres demandent un objet
        f = FAIT.get(f"{classe}.{nom}") or FAIT.get(f"{ou}.{nom}")

        def appel(moi, *args, **kw):
            d = range_arguments(f"{classe}.{nom}", signature, args, kw)
            if f is None:
                raise NotImplementedError(f"le faux Unreal n'imite pas encore {classe}.{nom}")
            return f(m, moi, **d)
        return classmethod(appel) if fixe else appel

    faites = {}

    def classe(nom):
        if nom in faites:
            return faites[nom]
        d = API.get(nom)
        if d is None:
            return Structure if nom == "StructBase" else Objet
        if nom in ("Object", "StructBase"):
            faites[nom] = {"Object": Objet, "StructBase": Structure}[nom]
            return faites[nom]
        mere = classe(d.get("mere") or "Object")
        corps = {"_classe": nom, "_m": m}
        for n in d.get("m", {}):
            if not n.startswith("__") and n not in ("get_editor_property", "set_editor_property", "static_struct", "to_tuple", "copy"):
                corps[n] = methode(nom, n)
        faites[nom] = type(nom, (mere,), corps)
        return faites[nom]

    for nom, d in API.items():
        if nom in ("_", "unreal"):
            continue
        if d.get("mere") == "EnumBase":
            setattr(m, nom, type(nom, (), {v: Valeur(nom, v) for v in d.get("v", [])}))
        else:
            setattr(m, nom, classe(nom))
    m.Objet, m.Structure = Objet, Structure

    def convient(genre, v):
        if genre == "bool":
            return isinstance(v, bool)
        if genre in ENTIERS:
            return isinstance(v, int) and not isinstance(v, bool)
        if genre in REELS:
            return isinstance(v, (int, float)) and not isinstance(v, bool)
        if genre in TEXTES:
            return isinstance(v, str)
        if genre.startswith("Array["):
            return isinstance(v, (list, tuple)) and all(convient(genre[6:-1], x) for x in v)
        if API.get(genre, {}).get("mere") == "EnumBase":
            return isinstance(v, Valeur) and v.classe == genre
        x = m.__dict__.get(genre)
        return v is None or (isinstance(v, x) if isinstance(x, type) else True)
    m.convient = convient

    def range_(a, chemin):
        a.__dict__["_chemin"], a.__dict__["_nom"] = chemin, chemin.rsplit("/", 1)[1]
        m.assets[chemin] = a
    m.range = range_
    Objet.get_name = lambda moi: moi._nom
    Objet.get_path_name = lambda moi: f"{moi._chemin}.{moi._nom}"
    Objet.call_method = lambda moi, nom, args=(): ecrit_graphe(m, *args) if (moi._classe, nom) == ("AnimBlueprintDslToolset", "Write") else 1 / 0

    def importe_fbx(t, fichier, nom, ancien):
        """Un modèle ou un geste, avec les options que le script a données."""
        o, f = t._lit("options"), lit_fbx(fichier)
        if t._lit("factory") is None or t._lit("factory")._classe != "FbxFactory" or o is None:
            raise Refus("un FBX demande ses options et sa fabrique")
        assert m.cvars[m.INTERCHANGE] == 0, "Interchange recalculerait les normales"
        assert o._lit("import_as_skeletal") and not o._lit("import_materials") and not o._lit("import_textures") and not o._lit("automated_import_should_detect_type")
        sq, genre = o._lit("skeleton"), o._lit("mesh_type_to_import").name
        if genre == "FBXIT_ANIMATION":
            assert o._lit("import_animations") and not o._lit("import_mesh")
            if "duree" not in f:
                raise Refus(f"{nom} ne contient aucun geste")
            if sq is None or set(f["os"]) - set(sq._os):
                raise Refus(f"{nom} : os inconnus du squelette, {sorted(set(f['os']) - set(sq._os if sq else []))[:4]}")
            a = ancien or m.AnimSequence(name=nom)
            a._p["skeleton"] = sq
            a.__dict__["_duree"] = f["duree"]
            return a
        assert genre == "FBXIT_SKELETAL_MESH" and o._lit("import_mesh") and not o._lit("import_animations")
        d = o._lit("skeletal_mesh_import_data")
        assert d._lit("normal_import_method").name == "FBXNIM_IMPORT_NORMALS" and d._lit("import_morph_targets")
        assert d._lit("vertex_color_import_option").name == "REPLACE", "les couleurs de sommet portent le numéro de l'étoffe"
        if f["jeux_uv"] < 2 or not f["couleurs"] or not f["normales"]:
            raise Refus(f"{nom} : il manque des coordonnées, des couleurs ou des normales")
        if sq is None:
            sq = m.Skeleton(name=nom + "_Skeleton")
            sq.__dict__["_os"] = list(f["os"])
            m.range(sq, f"{t._lit('destination_path')}/{nom}_Skeleton")
            sq._touche()
        elif set(f["os"]) != set(sq._os):
            raise Refus(f"{nom} changerait le squelette commun")
        a = ancien or m.SkeletalMesh(name=nom)
        a._p["skeleton"], a._p["materials"] = sq, []
        for n in f["matieres"]:
            x = m.SkeletalMaterial()
            x._p.update(material_slot_name=n, imported_material_slot_name=n)
            a._p["materials"].append(x)
        a.__dict__.update(_niveaux=[f["sommets"]], _ecrans=[1.0], _constructions=[m.SkeletalMeshBuildSettings()], _formes=f["formes"], _bornes=m.pannes.get("bornes") or f["bornes"])
        return a
    m.importe_fbx = importe_fbx

    # un sol et des boîtes : (x, y, z) du centre et demi-dimensions, en centimètres
    m.sol = 7800.0

    def touche(a, b, rayon, demi):
        """Trace droite vers le bas ou sur place : le premier obstacle, comme un HitResult."""
        r = m.HitResult()
        meilleur = None
        haut, bas = max(a.z, b.z) + demi, min(a.z, b.z) - demi
        for z, x0, x1, y0, y1, dessous in [(m.sol, -1e9, 1e9, -1e9, 1e9, -1e9)] + [
                (o._centre[2] + o._demi[2], o._centre[0] - o._demi[0], o._centre[0] + o._demi[0], o._centre[1] - o._demi[1], o._centre[1] + o._demi[1], o._centre[2] - o._demi[2])
                for o in m.acteurs if o._solide]:
            if x0 - rayon < a.x < x1 + rayon and y0 - rayon < a.y < y1 + rayon and z > bas and dessous < haut and (meilleur is None or min(z, a.z) > meilleur):
                meilleur = min(z, a.z)                               # parti de l'intérieur d'un obstacle, le tracé s'arrête aussitôt
        if meilleur is None:
            return None
        r._p["tuple"] = (True, False, 0.0, 0.0, m.Vector(a.x, a.y, meilleur), m.Vector(a.x, a.y, meilleur), None, None, None, None)
        return r
    m.touche = touche

    def acteur(nom, centre, demi, solide=True):
        o = m.Actor(name=nom)
        o.__dict__.update(_nom=nom, _centre=centre, _demi=demi, _solide=solide, _a_nous=False)
        m.acteurs.append(o)
        return o
    m.acteur = acteur

    rappels = {}
    fonctions = dict(
        log=lambda arg: m.note("log", arg), log_warning=lambda arg: m.note("averti", arg), log_error=lambda arg: m.note("erreur", arg),
        load_asset=lambda name, type=None, follow_redirectors=True: m.assets.get(nom_d_asset(name)),
        get_editor_subsystem=lambda subsystem: subsystem(), get_default_object=lambda type: type(),
        register_slate_post_tick_callback=lambda callable: rappels.setdefault(len(rappels) + 1, callable) and len(rappels),
        unregister_slate_post_tick_callback=lambda handle: rappels.pop(handle))
    for nom, f in fonctions.items():
        assert nom in API["unreal"]["m"], nom
        setattr(m, nom, f)

    def tourne(images=1):
        """Fait passer des images de l'éditeur. Rend le nombre de rappels encore posés."""
        for _ in range(images):
            for f in list(rappels.values()):
                f(0.016)
        return len(rappels)
    m.tourne = tourne
    m.a_enregistrer = lambda: sorted(c for c, a in m.assets.items() if a._sale)
    return m
