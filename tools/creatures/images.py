# SPDX-License-Identifier: GPL-3.0-or-later
"""Rendus Cycles d'une créature livrée : même matière que dans Unreal, textures finales, mention écrite dans l'image.

Ces images montrent le fichier livré, mais ce ne sont pas des captures du jeu.

La créature regarde vers +X dans l'atelier. Ici, elle est tournée pour regarder vers -Y, comme les personnages :
l'angle 0 est la face, 90 montre sa gauche, 180 son dos.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from personnages.images import MENTION, legende
from personnages.rendu import _image, _regle, ambiance, camera, lampe, maillage, neuf, tire

FACE = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])      # +X de la bête -> -Y de la scène
LUEUR = 5.0                                                               # force par défaut de l'ambre, comme M_Creature


def materiau(nom, dossier, prefixe="T_", lueur=LUEUR):
    """M_Creature : couleur, normale DirectX, ORM ; l'alpha de la couleur dit où la matière luit, dans sa propre teinte."""
    import bpy
    m = bpy.data.materials.new(f"M_{nom}")
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    N = lambda t, **k: _regle(g.nodes.new(t), **k)
    L = lambda a, b: g.links.new(a, b)
    sortie, bsdf = N("ShaderNodeOutputMaterial"), N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs[0], sortie.inputs[0])
    d = Path(dossier)
    bc, no, orm = (N("ShaderNodeTexImage", image=_image(d / f"{prefixe}{nom}_{k}.png", k == "BC")) for k in ("BC", "N", "ORM"))
    so, sn = N("ShaderNodeSeparateColor"), N("ShaderNodeSeparateColor")
    L(orm.outputs[0], so.inputs[0])
    L(no.outputs[0], sn.inputs[0])
    inv = N("ShaderNodeMath", operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    L(sn.outputs[1], inv.inputs[1])
    co = N("ShaderNodeCombineColor")
    L(sn.outputs[0], co.inputs[0]); L(inv.outputs[0], co.inputs[1]); L(sn.outputs[2], co.inputs[2])
    nm = N("ShaderNodeNormalMap", uv_map="UV")
    L(co.outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], bsdf.inputs["Normal"])
    ao = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    ao.inputs["Factor"].default_value = 0.35
    L(bc.outputs[0], ao.inputs[6]); L(so.outputs[0], ao.inputs[7])
    L(ao.outputs[2], bsdf.inputs["Base Color"])
    L(so.outputs[1], bsdf.inputs["Roughness"])
    L(so.outputs[2], bsdf.inputs["Metallic"])
    L(bc.outputs[0], bsdf.inputs["Emission Color"])
    f = N("ShaderNodeMath", operation="MULTIPLY")
    L(bc.outputs[1], f.inputs[0])
    f.inputs[1].default_value = lueur
    L(f.outputs[0], bsdf.inputs["Emission Strength"])
    return m


def pose(a, materiaux, angle=0.0, x=0.0, y=0.0, nom="bete"):
    """Place un assemblage dans la scène, en mètres, tourné de `angle` degrés autour de la verticale."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ FACE
    return maillage(nom, a.v @ r.T + [100 * x, 100 * y, 0], a.n @ r.T, a.uv, a.t, a.matiere, materiaux)


def studio(cible=0.3, ampleur=1.0, nom="studio"):
    """Ambiance de l'atelier des personnages, resserrée autour d'une bête basse : les lampes visent `cible` mètres de haut."""
    import bpy
    from mathutils import Vector
    sc = ambiance(nom)
    for o in list(sc.collection.objects):
        if o.type == "LIGHT" and o.data.type == "AREA":
            p = np.array(o.location) * [ampleur, ampleur, ampleur * 0.85]
            o.location = p
            o.rotation_euler = (Vector((0, 0, cible)) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
            o.data.energy *= ampleur ** 2
    bpy.context.view_layer.update()
    return sc


def vise(angle, hauteur, distance, cible=(0.0, 0.0, 0.28), focale=70, ouverture=None):
    """Caméra tournée de `angle` degrés autour de la bête (0 = de face) et levée de `hauteur` degrés."""
    a, h = math.radians(angle), math.radians(hauteur)
    c = np.asarray(cible, float)
    p = c + distance * np.array([math.sin(a) * math.cos(h), -math.cos(a) * math.cos(h), math.sin(h)])
    return camera(tuple(p), tuple(c), focale, ouverture)


__all__ = ["MENTION", "LUEUR", "legende", "materiau", "pose", "studio", "vise", "neuf", "tire", "lampe"]
