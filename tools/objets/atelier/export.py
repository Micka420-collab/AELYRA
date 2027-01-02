# SPDX-License-Identifier: GPL-3.0-or-later
"""Écrit un objet cuit : FBX pour Unreal, textures et fiche JSON, puis relit le FBX pour le contrôler.

Même convention que les personnages : centimètres, Z en haut, avant vers +X. À l'import, Unreal retourne l'axe Y ; les
points de la fiche sont donc donnés deux fois, dans le repère du modèle et dans celui d'Unreal.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from .controle import debattement

EMPLACEMENTS = {"opaque": "Objet", "verre": "Verre", "liquide": "Liquide"}
POINTS = ("lame_talon", "lame_pointe", "main_gauche", "foyer", "pied_bas", "corde_haut", "corde_bas", "corde_milieu", "fleche")


def empreinte(chemin):
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image : le partage de fichiers ajoute aux PNG un manifeste
    d'origine sans toucher aux pixels. Même calcul que tools/personnages/empreintes.py."""
    b = Path(chemin).read_bytes()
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


def parties(o):
    """Sépare le corps de l'objet et ses pièces qui bougent. Renvoie [(suffixe, noms de pièces, mouvement)]."""
    noms = [p.nom for p in o.pieces]
    r, pris = [], set()
    a = (getattr(o, "reperes", None) or {}).get("axe_flottant")
    libres = {p.nom for p in o.pieces if p.flotte}
    for x in ([] if not a else [e if isinstance(e, dict) else dict(a, piece=e) for e in a["pieces"]] if "pieces" in a else [a]):
        groupe = [n for n in [x["piece"], *x.get("avec", [])] if n in noms]
        if not groupe or not set(groupe) <= libres:
            continue                                    # une pièce qui porte le reste ne se détache pas
        mouvement = dict(centre=[float(v) for v in x["centre"]], axe=[float(v) for v in x["axe"]], genre=x.get("genre", "tourne"), tour_s=x.get("tour_s", 8.0))
        if mouvement["genre"] == "balance":              # une pièce pendue s'arrête avant de traverser l'objet
            mouvement["angle_min"], mouvement["angle_max"] = debattement(o, groupe, x["centre"], x["axe"], x.get("angle_max", 30.0))
        r.append((x["piece"], groupe, mouvement))
        pris |= set(groupe)
    if "corde" in noms and any(k.startswith("corde_") for k in getattr(o, "reperes", {})):
        g = [n for n in ("corde", "fourreau") if n in noms]
        r.append(("corde", g, dict(centre=[0.0, 0.0, 0.0], axe=[1.0, 0.0, 0.0], genre="corde")))
        pris |= set(g)
    return [("", [n for n in noms if n not in pris], None)] + r


def _soude(v, t_piece):
    """Un point par place et par pièce : les coutures restent portées par les coins."""
    n = len(v)
    cle = np.column_stack([np.repeat(t_piece, 3), np.round(v.reshape(-1, 3) / 1e-4).astype(np.int64)])
    _, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    t = inv.reshape(n, 3)
    if ((t[:, 0] == t[:, 1]) | (t[:, 1] == t[:, 2]) | (t[:, 0] == t[:, 2])).any():
        raise ValueError("Triangle réduit à une arête par la soudure")
    return v.reshape(-1, 3)[premier], t


def _blender():
    import bpy
    import addon_utils
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("io_scene_fbx")
    return bpy


def _objet(bpy, nom, b, choix, centre):
    v, t = _soude(b.v[choix] - np.asarray(centre, float), b.piece[choix])
    me = bpy.data.meshes.new(nom)
    me.from_pydata(v.tolist(), [], t.tolist())
    if len(me.polygons) != len(t):
        raise RuntimeError("Blender a modifié les triangles")
    c = me.uv_layers.new(name="UVMap")
    c.data.foreach_set("uv", b.uv[choix].astype(np.float32).ravel())
    genres = [b.genre[p] for p in b.piece[choix]]
    utiles = [g for g in EMPLACEMENTS if g in genres]
    for g in utiles:
        m = bpy.data.materials.get(EMPLACEMENTS[g]) or bpy.data.materials.new(EMPLACEMENTS[g])
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.array([utiles.index(g) for g in genres], np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    n = me.attributes.new("custom_normal", "FLOAT_VECTOR", "CORNER")
    n.data.foreach_set("vector", b.n[choix].astype(np.float32).ravel())
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o, [EMPLACEMENTS[g] for g in utiles], len(v)


def ecrit_fbx(b, choix, chemin, nom, centre=(0, 0, 0)):
    bpy = _blender()
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 0.01
    _, places, sommets = _objet(bpy, nom, b, choix, centre)
    bpy.ops.export_scene.fbx(
        filepath=str(chemin), use_selection=False, object_types={"MESH"}, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE", axis_forward="Y", axis_up="Z", bake_space_transform=False, use_mesh_modifiers=False,
        mesh_smooth_type="FACE", use_tspace=False, bake_anim=False, path_mode="STRIP", embed_textures=False)
    return places, sommets


def lit_fbx(chemin):
    """Ce que le moteur lira : sommets en centimètres, triangles, normales, UV et emplacements, relus sans l'importateur de Blender."""
    _blender()
    from io_scene_fbx import parse_fbx
    racine, _ = parse_fbx.parse(str(chemin))
    un = lambda e, n: next(x for x in e.elems if x is not None and x.id == n)
    objets = un(racine, b"Objects")
    g = next(x for x in objets.elems if x.id == b"Geometry")
    v = np.array(un(g, b"Vertices").props[0], float).reshape(-1, 3)
    i = np.array(un(g, b"PolygonVertexIndex").props[0])
    i = np.where(i < 0, -i - 1, i).reshape(-1, 3)
    e = un(g, b"LayerElementNormal")
    n = np.array(un(e, b"Normals").props[0], float).reshape(-1, 3)
    j = next((x for x in e.elems if x is not None and x.id == b"NormalsIndex"), None)
    n = (n if j is None else n[np.array(j.props[0])]).reshape(-1, 3, 3)
    e = un(g, b"LayerElementUV")
    uv = np.array(un(e, b"UV").props[0], float).reshape(-1, 2)[np.array(un(e, b"UVIndex").props[0])].reshape(-1, 3, 2)
    m = next(x for x in objets.elems if x.id == b"Model")
    p = {q.props[0].decode(): q.props[4:] for x in m.elems if x.id == b"Properties70" for q in x.elems}
    gs = {q.props[0].decode(): q.props[4:] for x in un(racine, b"GlobalSettings").elems if x.id == b"Properties70" for q in x.elems}
    k = np.array(p.get("Lcl Scaling", (1, 1, 1)), float) * float(gs.get("UnitScaleFactor", (1.0,))[0])
    return dict(v=v * k, t=i, n=n, uv=uv, rotation=[round(float(x), 3) for x in p.get("Lcl Rotation", (0, 0, 0))],
                matieres=[x.props[1].split(b"\x00")[0].decode() for x in objets.elems if x.id == b"Material"], nom=m.props[1].split(b"\x00")[0].decode())


def vers_unreal(p):
    return [round(float(x), 3) + 0.0 for x in (p[0], -p[1], p[2])]


def axe_unreal(a):
    """Le même axe pour Unreal, tourné de sorte que le même angle y fasse le même mouvement. Le repère d'Unreal est un miroir
    du nôtre : sans ce changement de sens, une pièce qui doit s'écarter de l'objet y entrerait."""
    return [round(float(x), 4) + 0.0 for x in (-a[0], a[1], -a[2])]


def ecrit(id, donnees, b, tex, o, infos, dossier):
    """Range tout dans `dossier/id`. `donnees` : nom, catégorie et rareté lus dans les données du jeu."""
    from PIL import Image
    d = Path(dossier) / id
    d.mkdir(parents=True, exist_ok=True)
    fichiers, maillages = [], []
    noms = np.array(b.noms)
    for suffixe, groupe, mouvement in parties(o):
        choix = np.isin(noms[b.piece], groupe)
        if not choix.any():
            continue
        nom = f"SM_Objet_{id}" + (f"_{suffixe.replace('-', 'm')}" if suffixe else "")
        centre = mouvement["centre"] if mouvement else [0.0, 0.0, 0.0]
        places, sommets = ecrit_fbx(b, choix, d / f"{nom}.fbx", nom, centre)
        relu = lit_fbx(d / f"{nom}.fbx")
        attendu = b.v[choix] - np.asarray(centre)
        ecart = float(np.abs(relu["v"][relu["t"]] - attendu).max())
        if ecart > 2e-3 or relu["matieres"] != places or np.abs(relu["n"] - b.n[choix]).max() > 2e-3:
            raise RuntimeError(f"{nom} : le fichier relu ne correspond pas, écart {ecart:.4f} cm, matières {relu['matieres']}")
        q = attendu.reshape(-1, 3)
        x = dict(nom=nom, fichier=f"{nom}.fbx", triangles=int(choix.sum()), sommets=sommets, matieres=places,
                 bornes_cm=[[round(float(v), 2) for v in q.min(0)], [round(float(v), 2) for v in q.max(0)]])
        if mouvement:
            x["mouvement"] = dict(mouvement, centre_unreal=vers_unreal(centre), axe_unreal=axe_unreal(mouvement["axe"]))
        maillages.append(x)
        fichiers.append(x["fichier"])
    for k, a in tex.items():
        f = f"T_Objet_{id}_{k}.png"
        Image.fromarray(a).save(d / f, optimize=False, compress_level=7)
        fichiers.append(f)
    q = b.v.reshape(-1, 3)
    bas, haut = q.min(0), q.max(0)
    rep = getattr(o, "reperes", None) or {}
    fiche = dict(id=id, nom=donnees.get("name", id), categorie=donnees.get("category", ""), rarete=donnees.get("rarity", "common"),
                 plus_grande_dimension_cm=round(float((haut - bas).max()), 1), dimensions_cm=[round(float(x), 1) for x in haut - bas],
                 centre_cm=[round(float(x), 2) for x in (bas + haut) / 2], centre_unreal=vers_unreal((bas + haut) / 2), triangles=int(len(b.v)),
                 maillages=maillages, textures={k: f"T_Objet_{id}_{k}.png" for k in tex}, cote_px=int(b.taille[0]), pixels_par_cm=round(float(b.ech), 1),
                 eclat=dict(maximum=2.0, courbe=2.0, note="émission = couleur × alpha² × maximum"),
                 reperes={k: rep[k] for k in POINTS if k in rep}, reperes_unreal={k: vers_unreal(rep[k]) for k in POINTS if k in rep},
                 lueur=rep.get("lueur"), **({"trempe": infos["trempe"]} if infos.get("trempe") else {}),
                 cuisson={k: v for k, v in infos.items() if k not in ("secondes", "trempe")},
                 empreintes={f: empreinte(d / f) for f in fichiers})
    (d / f"{id}.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return fiche
