# SPDX-License-Identifier: GPL-3.0-or-later
"""Regarder une pièce comme Unreal la montre : une face vue de dos n'y existe pas."""
import bpy  # noqa: F401 (c'est lui qui apporte mathutils)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import controle


def perdus(toile, regards=24000, fond=.003, seuil=.002, graine=3):
    """Ce qu'Unreal ne dessinerait pas. Regarde la pièce de partout : {matière: (part des regards perdus, direction moyenne, numéros de morceaux)}.

    Blender montre les deux côtés d'une face, Unreal un seul, sauf pour l'étoffe, le verre et les feuilles. Un regard est perdu s'il tombe d'abord sur
    l'envers d'une face et qu'aucun endroit ne l'arrête dans les `fond` mètres d'épaisseur qui suivent."""
    P, F, _, M, _, _ = toile.tout()
    un_sens = {m for m, v in controle.TABLE["matieres"].items() if v["genre"] in ("opaque", "cire", "feu")}
    arbre = BVHTree.FromPolygons(P.tolist(), [[int(x) for x in f if x >= 0] for f in F])
    depart = np.cumsum([0] + [len(f) for f in toile.F])
    rnd = np.random.default_rng(graine)
    q = P[F[:, :3]]
    aire = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) + 1e-9
    # Une moitié des regards suit la surface, l'autre compte les faces : les petites pièces y ont leur part.
    vise = np.concatenate([rnd.choice(len(F), regards // 2, p=aire / aire.sum()), rnd.integers(0, len(F), regards - regards // 2)])
    d = rnd.normal(size=(regards, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    loin = np.linalg.norm(P.max(0) - P.min(0)) + .5
    vus, trous = 0, {}
    for c, d in zip(q[vise].mean(1), d):
        va = Vector(-d)
        ou, normale, face, _ = arbre.ray_cast(Vector(c + d * loin), va)
        if face is None:
            continue
        vus += 1
        if normale.dot(va) <= 1e-4 or M[face] not in un_sens:
            continue
        if any(n.dot(va) < 0 for _, n, _, _ in arbre.find_nearest_range(ou, 2e-5)):       # une feuille doublée : l'autre face est là
            continue
        p, reste, tenu = ou, fond / max(normale.dot(va), .02), False
        while reste > 0 and not tenu:
            p2, n, k, long = arbre.ray_cast(p + va * 1e-6, va, reste)
            if k is None:
                break
            p, reste, tenu = p2, reste - long - 1e-6, n.dot(va) < 0
        if not tenu:
            trous.setdefault(M[face], []).append((d, int(np.searchsorted(depart, face, "right")) - 1))
    return {m: (len(l) / vus, np.mean([x[0] for x in l], 0).round(2).tolist(), sorted({x[1] for x in l})) for m, l in trous.items() if len(l) > seuil * vus}
