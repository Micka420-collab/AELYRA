# SPDX-License-Identifier: GPL-3.0-or-later
"""Met un personnage en mouvement hors d'Unreal : animation lue dans un FBX, ou pose écrite à la main.

Sert à juger les poids de peau dans les vraies poses du jeu avant tout import.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from .assemblage import Assemblage
from .squelette import Squelette


def matrice(rotation, position) -> np.ndarray:
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = rotation, position
    return m


def repos(sq: Squelette) -> dict[str, np.ndarray]:
    """Matrices globales du squelette au repos, en centimètres, repère de l'atelier."""
    return {n: matrice(sq.rotation(n), sq[n]) for n in sq.noms}


def lit_animation(fbx: str | Path, instants, sur_place=True) -> list[dict[str, np.ndarray]]:
    """Matrices globales de chaque os aux instants demandés, donnés entre 0 et 1.

    `sur_place` retire le déplacement de la racine : marche et course avancent vraiment dans les fichiers.

    Unreal écrit ses FBX en centimètres, Z en haut : Blender les relit dans le repère de l'atelier, à
    l'échelle de l'objet près. L'os « root » devient l'objet lui-même.
    """
    from .fichier import _blender
    bpy = _blender()
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    neufs = [o for o in bpy.data.objects if o not in avant]
    arm = next(o for o in neufs if o.type == "ARMATURE")
    debut, fin = arm.animation_data.action.frame_range
    r = []
    for x in instants:
        i = debut + x * (fin - debut)
        bpy.context.scene.frame_set(int(i), subframe=i - int(i))
        bpy.context.view_layer.update()
        monde = np.array(arm.matrix_world)
        monde[:3, :3] /= np.linalg.norm(monde[:3, :3], axis=0)
        monde[:3, 3] *= 100
        if sur_place:
            monde = np.eye(4)
        g = {arm.name.split(".")[0]: monde}
        g.update({b.name: monde @ np.array(b.matrix) for b in arm.pose.bones})
        r.append(g)
    for o in neufs:
        bpy.data.objects.remove(o)
    return r


def tourne(sq: Squelette, globales: dict[str, np.ndarray], nom: str, axe, degres: float) -> dict[str, np.ndarray]:
    """Tourne un os et toute sa descendance autour d'un axe donné dans le repère de l'atelier."""
    a = np.asarray(axe, float) / np.linalg.norm(axe)
    t = np.radians(degres)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    rot = np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * k @ k
    o = globales[nom][:3, 3]
    m = matrice(rot, o - rot @ o)
    r = dict(globales)
    suit = {nom}
    for n in sq.noms:                      # les parents viennent toujours avant leurs enfants
        if n in suit or sq.os[n].parent in suit:
            suit.add(n)
            if n in r:
                r[n] = m @ r[n]
    return r


def deforme(a: Assemblage, sq: Squelette, globales: dict[str, np.ndarray]) -> Assemblage:
    """Peau linéaire à quatre influences, comme la carte graphique la calcule en jeu."""
    m0 = repos(sq)
    mats = np.stack([globales.get(n, m0[n]) @ np.linalg.inv(m0[n]) for n in a.noms_os])
    m = (mats[a.os] * a.w[..., None, None]).sum(1)
    v = (m[:, :3, :3] @ a.v[..., None])[..., 0] + m[:, :3, 3]
    n = (m[:, :3, :3] @ a.n[..., None])[..., 0]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return replace(a, v=v, n=n)


def etirement(a: Assemblage, b: Assemblage) -> np.ndarray:
    """Plus grand rapport de longueur d'arête entre deux poses, par triangle : 1 = rien ne s'étire."""
    def l(x):
        p = x.v[x.t]
        return np.linalg.norm(p - np.roll(p, 1, 1), axis=2)
    u, w = l(a), l(b)
    return (np.maximum(w, 1e-6) / np.maximum(u, 0.05)).max(1)
