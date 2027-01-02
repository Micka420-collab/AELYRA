# SPDX-License-Identifier: GPL-3.0-or-later
"""La tête d'Oréa, allégée pour l'aperçu de la vue de la mer (large.py).

    python tools/scenes/apercu/tete_orea.py <dossier des FBX du fil des Titans> <tete.npz>

Les deux modèles (SM_Primordial_Tete, SM_Primordial_Oeil_G) viennent de la mission des Titans et ne sont pas dans le dépôt.
Chaque tableau garde le nom de son modèle : _Tete_v, _Tete_t, _Tete_n, _Tete_c (creux, mousse, lichen, corne), _Oeil_G_v...
"""
import sys
from pathlib import Path

import bpy
import fast_simplification
import numpy as np
from scipy.spatial import cKDTree

MODELES = {"SM_Primordial_Tete": 260_000, "SM_Primordial_Oeil_G": None}


def lire(chemin):
    """Points, triangles et couleurs d'un FBX, dans son propre repère."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(chemin))          # le lecteur écrit en C++ : 100 Mo en moins de 3 s
    objet = next(o for o in bpy.data.objects if o.type == "MESH")
    m = objet.data
    M = np.array(objet.matrix_world)
    v = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3]
    m.calc_loop_triangles()
    t = np.empty(len(m.loop_triangles) * 3, np.int32)
    m.loop_triangles.foreach_get("vertices", t)
    c = np.zeros((len(v), 4), np.float32)
    if len(m.color_attributes):
        a = m.color_attributes[0]
        q = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color", q)
        ou = slice(None)
        if a.domain == "CORNER":
            ou = np.empty(len(m.loops), np.int32)
            m.loops.foreach_get("vertex_index", ou)
        c[ou] = q.reshape(-1, 4)
    return v, t.reshape(-1, 3), c


def normales(v, t):
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for j in range(3):
        np.add.at(n, t[:, j], f)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def main(dossier, sortie):
    tout = {}
    for nom, cible in MODELES.items():
        v, t, c = lire(Path(dossier) / f"{nom}.fbx")
        avant = len(t)
        if cible and avant > cible:
            p, f = fast_simplification.simplify(v.astype(np.float32), t, 1 - cible / avant)
            _, i = cKDTree(v).query(p)
            v, t, c = p.astype(float), f, c[i]
        n = normales(v, t)
        print(f"{nom} : {avant} triangles lus, {len(t)} gardés")
        for cle, a in (("v", v.astype(np.float32)), ("t", t.astype(np.int64)), ("n", n.astype(np.float32)), ("c", c)):
            tout[f"{nom.removeprefix('SM_Primordial')}_{cle}"] = a
    np.savez(sortie, **tout)


if __name__ == "__main__":
    main(*sys.argv[1:3])
