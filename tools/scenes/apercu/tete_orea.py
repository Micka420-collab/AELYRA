# SPDX-License-Identifier: GPL-3.0-or-later
"""La tête d'Oréa pour l'aperçu : les sept pièces que le fil des Titans livre à Unreal, lues telles quelles.

    python tools/scenes/apercu/tete_orea.py <dossier oree-arrivee> <arrivee.npz>

Les modèles ne sont pas dans le dépôt. Chaque pièce donne quatre tableaux : Tete_v (mètres, repère du quai : x est, y nord, z haut), Tete_t, Tete_n,
et Tete_c : la couleur de l'image à chaque sommet (lumière, pas écran), puis les masques peints par le fil des Titans (exposition, mousse, lichen, corne).
"""
import sys
from pathlib import Path

import bpy
import numpy as np

PIECES = {"Tete": "Tete", "Cou": "Cou", "Yeux": "Oeil", "Paupiere": "Paupiere", "MousseMenton": "Mousse", "MousseNuque": "Mousse"}


def image(chemin):
    """Une image en lumière, lignes du bas vers le haut comme les coordonnées."""
    i = bpy.data.images.load(str(chemin))
    a = np.empty(len(i.pixels), np.float32)
    i.pixels.foreach_get(a)
    a = a.reshape(i.size[1], i.size[0], -1)[..., :3]
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def lire(chemin, photo):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(chemin))
    objet = next(o for o in bpy.data.objects if o.type == "MESH")
    m, M = objet.data, np.array(objet.matrix_world)
    lis = lambda a, nom, k, t=np.float32: (q := np.empty(len(a) * k, t), a.foreach_get(nom, q))[0].reshape(-1, k) if k > 1 else (q := np.empty(len(a), t), a.foreach_get(nom, q))[0]
    v = lis(m.vertices, "co", 3).astype(float) @ M[:3, :3].T + M[:3, 3]
    n = lis(m.vertices, "normal", 3).astype(float) @ np.linalg.inv(M[:3, :3])
    m.calc_loop_triangles()
    t = lis(m.loop_triangles, "vertices", 3, np.int32)
    ou = lis(m.loops, "vertex_index", 1, np.int32)
    uv = lis(m.uv_layers[0].data, "uv", 2)
    p = image(photo)
    x, y = (np.clip((uv[:, k] % 1 * p.shape[1 - k]).astype(int), 0, p.shape[1 - k] - 1) for k in (0, 1))
    nb = np.bincount(ou, minlength=len(v))[:, None].clip(1)
    c = np.zeros((len(v), 7))
    for k in range(3):
        c[:, k] = np.bincount(ou, p[y, x, k], len(v))
    c[:, :3] /= nb
    if len(m.color_attributes):
        a = m.color_attributes[0]
        q = lis(a.data, "color", 4)
        if a.domain == "CORNER":
            for k in range(4):
                c[:, 3 + k] = np.bincount(ou, q[:, k], len(v)) / nb[:, 0]
        else:
            c[:, 3:] = q
    return v, t, n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12), c


def main(dossier, sortie):
    tout, dossier = {}, Path(dossier)
    for nom, photo in PIECES.items():
        v, t, n, c = lire(dossier / f"SM_Oree_Arrivee_{nom}.fbx", dossier / f"T_Oree_Arrivee_{photo}_BC.png")
        print(f"{nom} : {len(t)} triangles, {v.min(0).round(1)} à {v.max(0).round(1)}, couleur moyenne {c[:, :3].mean(0).round(3)}, masques {c[:, 3:].mean(0).round(2)}")
        for cle, a in (("v", v.astype(np.float32)), ("t", t.astype(np.int64)), ("n", n.astype(np.float32)), ("c", c.astype(np.float32))):
            tout[f"{nom}_{cle}"] = a
    np.savez(sortie, **tout)


if __name__ == "__main__":
    main(*sys.argv[1:3])
