# SPDX-License-Identifier: GPL-3.0-or-later
"""Les mêmes modèles en FBX, la voie d'import déjà éprouvée dans l'éditeur du projet.

    python -m decors.fbx --lot DOSSIER          # un FBX à côté de chaque GLB du manifeste, dans DOSSIER/fbx

Le GLB reste la source : ce module le relit et recopie ses valeurs, sans rien recalculer. Unreal retourne le V des
FBX, on écrit donc 1 - v dans les deux jeux d'UV. Les masques des sommets sont écrits tels quels, sans courbe sRGB : le
témoin à 0,5 dit ensuite à la matière si l'import en a ajouté une. Réglages d'export : ceux de
tools/orea_01/editor/modeles_quai.py ; normales libres par coin : tools/personnages/fichier.py.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np

from . import sortie


def atelier(v):
    """Du repère de glTF à celui de l'atelier : l'inverse de `sortie.gltf`."""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def ecrit(noeuds: dict, chemin: Path) -> Path:
    """Écrit un FBX à partir des noeuds rendus par `sortie.lit` : le modèle, puis ses volumes UCX_."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 1.0
    for nom, prims in noeuds.items():
        me = bpy.data.meshes.new(nom)
        pos = atelier(np.concatenate([p["POSITION"] for p in prims]))
        debut = np.cumsum([0] + [len(p["POSITION"]) for p in prims])
        t = np.concatenate([p["indices"] + d for p, d in zip(prims, debut)])
        me.vertices.add(len(pos)); me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
        me.loops.add(3 * len(t)); me.loops.foreach_set("vertex_index", t.astype(np.int32).ravel())
        me.polygons.add(len(t)); me.polygons.foreach_set("loop_start", np.arange(0, 3 * len(t), 3, dtype=np.int32))
        plein = "NORMAL" in prims[0]
        if plein:
            for p in prims:
                me.materials.append(bpy.data.materials.get(p["matiere"]) or bpy.data.materials.new(p["matiere"]))
            me.polygons.foreach_set("material_index", np.repeat(np.arange(len(prims), dtype=np.int32), [len(p["indices"]) for p in prims]))
            me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
            for k, cle in enumerate(("TEXCOORD_0", "TEXCOORD_1")):
                uv = np.concatenate([p[cle] for p in prims]).astype(np.float64)
                c = me.uv_layers.new(name=f"UVMap{k}")
                c.data.foreach_set("uv", np.column_stack([uv[:, 0], 1.0 - uv[:, 1]])[t.ravel()].astype(np.float32).ravel())
            coul = np.concatenate([p["COLOR_0"] for p in prims])
            c = me.color_attributes.new("Masques", "FLOAT_COLOR", "CORNER")
            c.data.foreach_set("color", coul[t.ravel()].astype(np.float32).ravel())
            me.color_attributes.active_color = c
            # normales libres, une par coin : l'encodage habituel de Blender se perd dans les plis très fermés
            no = atelier(np.concatenate([p["NORMAL"] for p in prims]))
            a = me.attributes.new("custom_normal", "FLOAT_VECTOR", "CORNER")
            a.data.foreach_set("vector", no[t.ravel()].astype(np.float32).ravel())
        me.update(calc_edges=True)
        if len(me.polygons) != len(t):
            raise RuntimeError(f"{nom} : Blender a perdu des triangles")
        if plein:
            lu = np.zeros(9 * len(t), np.float32)
            me.corner_normals.foreach_get("vector", lu)
            if np.abs(lu.reshape(-1, 3) - no[t.ravel()]).max() > 2e-3:
                raise RuntimeError(f"{nom} : Blender n'a pas gardé les normales")
        o = bpy.data.objects.new(nom, me)
        if o.name != nom:
            raise RuntimeError(f"{nom} : nom déjà pris, {o.name}")
        sc.collection.objects.link(o)
        o.select_set(True)
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.stem + ".part.fbx")
    with contextlib.redirect_stdout(io.StringIO()):
        bpy.ops.export_scene.fbx(
            filepath=str(provisoire), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=False, apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Y", axis_up="Z", use_triangles=False, mesh_smooth_type="FACE",
            colors_type="LINEAR", prioritize_active_color=True, use_tspace=False, use_custom_props=False, bake_anim=False, path_mode="STRIP", embed_textures=False)
    provisoire.replace(chemin)
    return chemin


# ------------------------------------------------------------------------------------------------- relecture
def _enfants(e, nom):
    return [x for x in e.elems if x is not None and x.id == nom]


def _seul(e, nom):
    r = _enfants(e, nom)
    if len(r) != 1:
        raise ValueError(f"{len(r)} éléments {nom!r} dans {e.id!r}")
    return r[0]


def _couche(e, genre, valeurs, indices, par):
    """Une couche FBX dépliée par coin de triangle."""
    c = e
    v = np.asarray(_seul(c, valeurs).props[0], float).reshape(-1, par)
    i = _enfants(c, indices)
    if _seul(c, b"MappingInformationType").props[0] != b"ByPolygonVertex":
        raise ValueError(f"{genre} : rangement inattendu")
    return v[np.asarray(i[0].props[0])] if i else v


def relit(chemin) -> dict:
    """Ce que l'importateur d'Unreal trouvera : {noeud: points en centimètres dans son repère, triangles, UV, masques, normales, matières}.

    Lit le FBX binaire avec le lecteur de Blender, applique les matrices des noeuds, les axes et les unités, puis passe au
    repère gaucher de l'éditeur : Y change de signe. L'UV rendue a déjà son V retourné, comme à l'import."""
    import bpy  # noqa: F401  (rend le lecteur FBX de Blender visible)
    from io_scene_fbx import parse_fbx
    racine, version = parse_fbx.parse(str(chemin))
    reglages = {}
    for p in _seul(_seul(racine, b"GlobalSettings"), b"Properties70").elems:
        reglages[p.props[0].decode()] = p.props[4:]
    unite = reglages["UnitScaleFactor"][0]                     # centimètres par unité du fichier
    a = {k: int(reglages[k][0]) for k in ("UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign")}
    # la scène est tournée vers le repère d'import (Z en haut, -Y devant, droitier), puis l'éditeur retourne Y
    A = np.zeros((3, 3))
    A[0, a["CoordAxis"]], A[1, a["FrontAxis"]], A[2, a["UpAxis"]] = a["CoordAxisSign"], a["FrontAxisSign"], a["UpAxisSign"]
    objets = _seul(racine, b"Objects")
    geo = {e.props[0]: e for e in _enfants(objets, b"Geometry")}
    mod = {e.props[0]: e for e in _enfants(objets, b"Model")}
    mat = {e.props[0]: e.props[1].split(b"\0")[0].decode() for e in _enfants(objets, b"Material")}
    lien = [(c.props[1], c.props[2]) for c in _enfants(_seul(racine, b"Connections"), b"C")]
    r = {}
    for i, e in mod.items():
        nom = e.props[1].split(b"\0")[0].decode()
        g = [geo[a] for a, b in lien if b == i and a in geo]
        if len(g) != 1:
            continue
        g = g[0]
        P = {p.props[0].decode(): p.props[4:] for p in _seul(e, b"Properties70").elems}
        rot, ech, dep = (np.array(P.get(k, d), float) for k, d in (("Lcl Rotation", (0, 0, 0)), ("Lcl Scaling", (1, 1, 1)), ("Lcl Translation", (0, 0, 0))))
        M = _rotation(rot) @ np.diag(ech)
        v = np.asarray(_seul(g, b"Vertices").props[0], float).reshape(-1, 3) @ M.T + dep
        t = np.asarray(_seul(g, b"PolygonVertexIndex").props[0]).copy()
        t[t < 0] = -t[t < 0] - 1
        q = {"points": v @ A.T * unite, "triangles": t.reshape(-1, 3)}
        uv = sorted(_enfants(g, b"LayerElementUV"), key=lambda x: x.props[0])
        if uv:
            q["uv"] = [_couche(x, "UV", b"UV", b"UVIndex", 2) * (1, -1) + (0, 1) for x in uv]
            q["masques"] = _couche(_seul(g, b"LayerElementColor"), "couleurs", b"Colors", b"ColorIndex", 4)
            n = _couche(_seul(g, b"LayerElementNormal"), "normales", b"Normals", b"NormalsIndex", 3) @ np.linalg.inv(M) @ A.T
            q["normales"] = n / np.linalg.norm(n, axis=1, keepdims=True)
            q["matiere"] = np.asarray(_seul(_seul(g, b"LayerElementMaterial"), b"Materials").props[0])
            q["matieres"] = [mat[a] for a, b in lien if b == i and a in mat]
        r[nom] = q
    return {"version": version, "unite": unite, "noeuds": r}


def _rotation(xyz):
    a, b, c = (math.radians(x) for x in xyz)
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return rz @ ry @ rx


# ------------------------------------------------------------------------------------------------- le lot entier
def _un(q):
    source, cible = q
    try:
        ecrit(sortie.lit(Path(source).read_bytes()), Path(cible))
        return None
    except Exception as e:
        return f"{Path(source).name} : {type(e).__name__} : {e}"


def lot(dossier: Path, coeurs=None, dit=print) -> dict:
    """Un FBX par GLB du manifeste, et leurs empreintes ajoutées à ce manifeste."""
    from .livraison import empreinte
    t, chemin = time.time(), dossier / "manifeste.json"
    r = json.loads(chemin.read_text(encoding="utf-8"))
    paires = []
    for porteur in [r["mire"]] + [n for m in r["modeles"] for n in m["niveaux"]]:
        porteur["fbx"] = "fbx/" + Path(porteur["fichier"]).with_suffix(".fbx").name
        paires.append((str(dossier / porteur["fichier"]), str(dossier / porteur["fbx"])))
    with multiprocessing.get_context("spawn").Pool(min(coeurs or os.cpu_count() or 1, len(paires))) as pool:
        rates = [e for e in pool.imap_unordered(_un, paires, 4) if e]
    if rates:
        raise ValueError("FBX refusés :\n  " + "\n  ".join(rates))
    for _, c in paires:
        r["sha256"]["fbx/" + Path(c).name] = empreinte(Path(c))
    r["sha256"] = dict(sorted(r["sha256"].items()))
    sortie.ecrit(chemin, (json.dumps(r, ensure_ascii=False, indent=1) + "\n").encode())
    dit(f"{len(paires)} FBX, {sum(Path(c).stat().st_size for _, c in paires) / 1e6:.0f} Mo, {time.time() - t:.0f} s")
    return r


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--lot", type=Path, required=True)
    a.add_argument("--coeurs", type=int)
    q = a.parse_args(argv)
    try:
        lot(q.lot, q.coeurs, dit=lambda t: print(t, flush=True))
    except (ValueError, KeyError, OSError) as e:
        print(f"conversion refusée : {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
