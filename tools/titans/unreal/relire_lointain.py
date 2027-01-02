# SPDX-License-Identifier: GPL-3.0-or-later
"""Relit dans Blender les FBX lointains déposés et les compare à leurs manifestes : tailles, triangles, matières, masques, normales.

    python -m tools.titans.unreal.relire_lointain DOSSIER [nom…]        -> sort en erreur au premier écart
"""
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def relire(dossier: Path, f: dict) -> str:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(dossier / f["fichier"]), use_custom_normals=True, colors_type="LINEAR")
    o = [x for x in bpy.data.objects if x.type == "MESH"]
    assert len(o) == 1, f"{len(o)} maillages"
    o, me = o[0], o[0].data
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", P)
    P = np.c_[P.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(o.matrix_world).T
    a, b = 100 * P[:, :3].min(0), 100 * P[:, :3].max(0)
    ecart = np.abs(np.r_[a[0], -b[1], a[2], b[0], -a[1], b[2]] - np.r_[f["min_cm"], f["max_cm"]]).max()
    assert ecart < 5, f"écart de {ecart:.1f} cm"
    assert len(me.polygons) == f["triangles"], f"{len(me.polygons)} triangles au lieu de {f['triangles']}"
    assert [m.name.split(".")[0] for m in me.materials] == f["matieres"], [m.name for m in me.materials]
    assert len(me.uv_layers) == 1
    c = me.color_attributes[0]
    C = np.empty(len(c.data) * 4, np.float32)
    c.data.foreach_get("color", C)
    C = C.reshape(-1, 4)
    assert C.min() >= 0 and C.max() <= 1
    N = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", N)
    l = np.linalg.norm(N.reshape(-1, 3), axis=1)
    assert abs(l - 1).max() < .01, f"normale de longueur {l.min():.3f} à {l.max():.3f}"
    return f"{f['fichier']} : {len(me.polygons)} triangles, bornes à {ecart:.2f} cm, masques moyens {C.mean(0).round(2).tolist()}"


if __name__ == "__main__":
    d = Path(sys.argv[1])
    fiches = [f for n in ("corps.json", "corps_pas.json", "ville.json", "pont-coupe.json", "arrivee.json") if (d / n).exists() for f in json.loads((d / n).read_text())["fichiers"] if f["fichier"].endswith(".fbx")]
    for f in fiches:
        if len(sys.argv) < 3 or any(n in f["fichier"] for n in sys.argv[2:]):
            print(relire(d, f))
