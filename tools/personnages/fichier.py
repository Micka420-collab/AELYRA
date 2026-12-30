# SPDX-License-Identifier: GPL-3.0-or-later
"""Écrit un personnage en FBX pour Unreal, puis relit le fichier octet par octet pour le contrôler.

Le fichier suit la convention qu'Unreal emploie lui-même à l'export : centimètres, Z en haut, face vers -Y.
À l'import, Unreal retourne l'axe Y : le personnage regarde alors vers +Y et chaque os retombe sur sa place.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .assemblage import Assemblage
from .squelette import MIROIR, Squelette


def _soude(a: Assemblage):
    """Un point par place, pièce et jeu de poids : les coutures d'UV, de normales et de couleur restent portées par les coins."""
    piece = np.zeros(len(a.v), np.int64)
    piece[a.t.ravel()] = np.repeat(a.piece, 3)
    cle = np.column_stack([piece, np.round(a.v / 0.001).astype(np.int64), a.os, np.round(a.w * 1000).astype(np.int64)])
    _, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    t = inv.reshape(-1)[a.t]
    # un triangle qui perdrait un coin garde ses sommets séparés
    if ((t[:, 0] == t[:, 1]) | (t[:, 1] == t[:, 2]) | (t[:, 0] == t[:, 2])).any():
        raise ValueError("triangle réduit à une arête par la soudure")
    return a.v[premier], t, a.os[premier], a.w[premier]


def _blender():
    """Active le module FBX de Blender. `addon_utils` n'existe qu'une fois `bpy` chargé : l'ordre compte."""
    import bpy
    import addon_utils
    addon_utils.enable("io_scene_fbx")
    return bpy


def ecrit_fbx(a: Assemblage, sq: Squelette, chemin: str | Path, nom: str, matieres: list[str]) -> Path:
    bpy = _blender()
    from mathutils import Matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _blender()                                  # la remise à neuf désactive les modules
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 0.01   # une unité = un centimètre
    # squelette : l'objet doit s'appeler « Armature », Unreal ne le prend alors pas pour un os de plus
    ad = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", ad)
    sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n in sq.noms:
        e = ad.edit_bones.new(n)
        e.head, e.tail = (0, 0, 0), (0, 5, 0)
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = sq.rotation(n), sq[n]
        e.matrix = Matrix(m.tolist())
        p = sq.os[n].parent
        if p is not None:
            e.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    # maillage
    v, t, os_, w = _soude(a)
    me = bpy.data.meshes.new(nom)
    me.from_pydata(v.tolist(), [], t.tolist())
    if len(me.polygons) != len(a.t) or not (np.array([p.vertices[:] for p in me.polygons]) == t).all():
        raise RuntimeError("Blender a modifié les triangles")
    # deux couches, dans cet ordre : Unreal les numérote 0 et 1, et la matière lit le micro-relief sur la 1
    for nom_uv, uv in (("UVMap", a.uv), ("UVDetail", a.uv2)):
        me.uv_layers.new(name=nom_uv, do_init=False).data.foreach_set("uv", uv[a.t.ravel()].astype(np.float32).ravel())
    c = me.color_attributes.new("Matiere", "FLOAT_COLOR", "CORNER")
    c.data.foreach_set("color", a.couleur[a.t.ravel()].astype(np.float32).ravel())
    utiles = np.unique(a.matiere)
    for k in utiles:
        me.materials.append(bpy.data.materials.new(matieres[k]))
    me.polygons.foreach_set("material_index", np.searchsorted(utiles, a.matiere).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    # normales libres, une par coin : l'encodage habituel de Blender se perd dans les plis très fermés
    n = me.attributes.new("custom_normal", "FLOAT_VECTOR", "CORNER")
    n.data.foreach_set("vector", a.n[a.t.ravel()].astype(np.float32).ravel())
    lu = np.zeros(len(t) * 9, np.float32)
    me.corner_normals.foreach_get("vector", lu)
    if np.abs(lu.reshape(-1, 3) - a.n[a.t.ravel()]).max() > 1e-3:
        raise RuntimeError("Blender n'a pas gardé les normales")
    o = bpy.data.objects.new(nom, me)
    sc.collection.objects.link(o)
    o.parent = arm
    o.modifiers.new("Armature", "ARMATURE").object = arm
    for i, n in enumerate(a.noms_os):
        s, k = np.nonzero((os_ == i) & (w > 0))
        if len(s):
            g = o.vertex_groups.new(name=n)
            for x in np.unique(w[s, k]):
                g.add(s[w[s, k] == x].tolist(), float(x), "REPLACE")
    chemin = Path(chemin)
    bpy.ops.export_scene.fbx(
        filepath=str(chemin), use_selection=False, object_types={"ARMATURE", "MESH"}, global_scale=1.0, apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE", axis_forward="Y", axis_up="Z", bake_space_transform=False, use_mesh_modifiers=False,
        mesh_smooth_type="FACE", use_tspace=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
        use_armature_deform_only=False, bake_anim=False, path_mode="STRIP", embed_textures=False, colors_type="LINEAR")
    return chemin


# ---- relecture ------------------------------------------------------------------------------------------------
def _enfants(e, nom):
    return [x for x in e.elems if x is not None and x.id == nom]


def _un(e, nom):
    r = _enfants(e, nom)
    if len(r) != 1:
        raise ValueError(f"{len(r)} éléments {nom!r} dans {e.id!r}")
    return r[0]


def _proprietes(e):
    r = {}
    for p in _enfants(e, b"Properties70"):
        for q in p.elems:
            r[q.props[0].decode()] = q.props[4:]
    return r


def _euler(xyz):
    """Rotation d'un noeud FBX : X, puis Y, puis Z."""
    a, b, c = (math.radians(x) for x in xyz)
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return rz @ ry @ rx


def lit_fbx(chemin: str | Path) -> dict:
    """Contenu utile d'un FBX binaire, lu sans passer par l'importateur de Blender."""
    _blender()
    from io_scene_fbx import parse_fbx
    racine, version = parse_fbx.parse(str(chemin))
    g = _proprietes(_un(racine, b"GlobalSettings"))
    objets = _un(racine, b"Objects")
    nom = lambda o: o.props[1].split(b"\x00")[0].decode()
    modeles = {o.props[0]: o for o in objets.elems if o.id == b"Model"}
    liens = [(c.props[1], c.props[2]) for c in _un(racine, b"Connections").elems if c.props[0] == b"OO"]
    parent = {a: b for a, b in liens if a in modeles and (b in modeles or b == 0)}
    monde = {}

    def globale(i):
        if i == 0:
            return np.eye(4)
        if i not in monde:
            p = _proprietes(modeles[i])
            m = np.eye(4)
            if any(abs(x) > 1e-9 for k in ("PreRotation", "PostRotation", "RotationPivot", "RotationOffset", "ScalingPivot", "ScalingOffset")
                   for x in p.get(k, (0, 0, 0))):
                raise ValueError(f"{nom(modeles[i])} : pivot ou rotation annexe inattendus")
            m[:3, :3] = _euler(p.get("Lcl Rotation", (0, 0, 0))) * np.asarray(p.get("Lcl Scaling", (1, 1, 1)), float)
            m[:3, 3] = p.get("Lcl Translation", (0, 0, 0))
            monde[i] = globale(parent[i]) @ m
        return monde[i]
    geo = [o for o in objets.elems if o.id == b"Geometry"]
    if len(geo) != 1:
        raise ValueError(f"{len(geo)} maillages dans le fichier")
    geo = geo[0]
    v = np.array(_un(geo, b"Vertices").props[0], float).reshape(-1, 3)
    idx = np.array(_un(geo, b"PolygonVertexIndex").props[0], np.int64)
    if len(idx) % 3 or not (idx[2::3] < 0).all() or (idx[0::3] < 0).any() or (idx[1::3] < 0).any():
        raise ValueError("le maillage n'est pas fait que de triangles")
    t = np.where(idx < 0, ~idx, idx).reshape(-1, 3)

    def couche(e, valeurs, indices, n):
        x = np.array(_un(e, valeurs).props[0], float).reshape(-1, n)
        i = _enfants(e, indices)
        return x[np.array(i[0].props[0])] if i else x
    normales = couche(_un(geo, b"LayerElementNormal"), b"Normals", b"NormalsIndex", 3)
    uv = {e.props[0]: couche(e, b"UV", b"UVIndex", 2).reshape(-1, 3, 2) for e in _enfants(geo, b"LayerElementUV")}
    couleur = {e.props[0]: couche(e, b"Colors", b"ColorIndex", 4).reshape(-1, 3, 4) for e in _enfants(geo, b"LayerElementColor")}
    mat = np.array(_un(_un(geo, b"LayerElementMaterial"), b"Materials").props[0])
    poids, lien = {}, {}
    for o in objets.elems:
        if o.id == b"Deformer" and o.props[2] == b"Cluster":
            os_ = [a for a, b in liens if b == o.props[0] and a in modeles][0]
            lien[nom(modeles[os_])] = np.array(_un(o, b"TransformLink").props[0]).reshape(4, 4).T
            if _enfants(o, b"Indexes"):
                poids[nom(modeles[os_])] = (np.array(_un(o, b"Indexes").props[0]), np.array(_un(o, b"Weights").props[0]))
    ordre = [a for a, _ in liens if any(o.id == b"Material" and o.props[0] == a for o in objets.elems)]
    noms_mat = {o.props[0]: nom(o) for o in objets.elems if o.id == b"Material"}
    return dict(
        version=version, reglages={k: x[-1] for k, x in g.items() if x},
        os={nom(o): (nom(modeles[parent[i]]) if parent[i] else None, globale(i)) for i, o in modeles.items() if o.props[2] in (b"LimbNode", b"Root")},
        noeuds={nom(o): (o.props[2].decode(), globale(i)) for i, o in modeles.items() if o.props[2] not in (b"LimbNode", b"Root")},
        v=v, t=t, n=normales.reshape(-1, 3, 3), uv=uv[0], uv2=uv.get(1), couleur=couleur.get(0), matiere=mat,
        matieres=[noms_mat[a] for a in ordre], poids=poids, lien=lien)


def controle(chemin: str | Path, a: Assemblage, sq: Squelette, matieres: list[str]) -> dict:
    """Compare le fichier au squelette du jeu et au modèle. Lève une erreur au premier écart qui compterait en jeu."""
    f = lit_fbx(chemin)
    faux = []

    def exige(ok, texte):
        if not ok:
            faux.append(texte)
    r = f["reglages"]
    axes = tuple(r[k] for k in ("UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign"))
    exige(axes == (2, 1, 1, -1, 0, 1), f"axes {axes}")
    exige(abs(r["UnitScaleFactor"] - 1) < 1e-9, f"unité {r['UnitScaleFactor']}")
    exige(set(f["os"]) == set(sq.noms), f"os différents : {sorted(set(f['os']) ^ set(sq.noms))[:6]}")
    ep, er, es = 0.0, 0.0, 0.0
    for n in sq.noms:
        parent, m = f["os"][n]
        attendu = sq.os[n].parent if sq.os[n].parent is not None else "Armature"
        exige(parent == attendu, f"parent de {n} : {parent} au lieu de {attendu}")
        # même calcul qu'Unreal à l'import : l'axe Y est retourné des deux côtés
        u, v = MIROIR @ m[:3, 3], MIROIR @ sq[n]
        e = np.linalg.norm(m[:3, :3], axis=0)
        ep, es = max(ep, float(np.abs(u - v).max())), max(es, float(np.abs(e - 1).max()))
        er = max(er, float(np.abs(m[:3, :3] / e - sq.rotation(n)).max()))
        if n in f["lien"]:
            ep = max(ep, float(np.abs(f["lien"][n][:3, 3] - sq[n]).max()))
    exige(ep < 0.005, f"os décalé de {ep:.4f} cm")
    exige(er < 5e-4, f"os tourné, écart {er:.5f}")
    exige(es < 1e-4, f"os mis à l'échelle, écart {es:.5f}")
    for n, (_, m) in f["noeuds"].items():
        exige(np.abs(m - np.eye(4)).max() < 1e-6, f"le noeud {n} n'est pas neutre")
    exige(len(f["t"]) == len(a.t), f"{len(f['t'])} triangles au lieu de {len(a.t)}")
    complet = f["uv2"] is not None and f["couleur"] is not None
    exige(complet, "micro-relief absent : il faut deux couches d'UV et des couleurs de sommet")
    if complet and len(f["t"]) == len(a.t):
        exige(np.abs(f["v"][f["t"]] - a.v[a.t]).max() < 1e-3, "des sommets ont bougé")
        exige(np.abs(f["uv"] - a.uv[a.t]).max() < 1e-4, "des UV ont changé")
        exige(np.abs(f["uv2"] - a.uv2[a.t]).max() < 1e-4, "des UV de micro-relief ont changé")
        exige(np.abs(f["couleur"] - a.couleur[a.t]).max() < 1e-3, "des couleurs de sommet ont changé")
        angle = np.degrees(np.arccos(np.clip((f["n"] * a.n[a.t]).sum(-1), -1, 1)))
        exige(np.percentile(angle, 99.9) < 1.0, f"normales déviées de {np.percentile(angle, 99.9):.2f} degrés")
        exige([f["matieres"][k] for k in f["matiere"][:1]] == [matieres[a.matiere[0]]] and
              all(f["matieres"][k] == matieres[j] for k, j in {(int(x), int(y)) for x, y in zip(f["matiere"], a.matiere)}), "matières mélangées")
    exige(f["uv"].min() >= 0 and f["uv"].max() <= 1, "UV hors de l'image")
    somme, nombre = np.zeros(len(f["v"])), np.zeros(len(f["v"]), int)
    for i, w in f["poids"].values():
        somme[i] += w
        nombre[i] += w > 0
    exige(np.abs(somme - 1).max() < 1e-3, f"somme des poids entre {somme.min():.4f} et {somme.max():.4f}")
    exige(nombre.max() <= 4 and nombre.min() >= 1, f"{nombre.min()} à {nombre.max()} os par sommet")
    if faux:
        raise ValueError(f"{Path(chemin).name} refusé : " + " ; ".join(faux))
    z = f["v"][:, 2]
    return dict(fichier=Path(chemin).name, octets=Path(chemin).stat().st_size, triangles=len(f["t"]), sommets=len(f["v"]), os=len(f["os"]),
                os_utiles=len(f["poids"]), ecart_position_cm=round(ep, 5), ecart_rotation=round(er, 6), os_par_sommet=int(nombre.max()),
                hauteur_cm=round(float(z.max() - min(z.min(), 0)), 1), matieres=[matieres[k] for k in np.unique(a.matiere)])
