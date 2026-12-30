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


def _rivage(N, cible):
    """Le port derrière le quai : eau, pieux cordés, toits au loin dans la brume, soleil bas."""
    import bpy
    sc = bpy.context.scene

    def matiere(nom):
        m = bpy.data.materials.new(nom)
        m.use_nodes = True
        return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]

    def noeud(g, t, **k):
        return _regle(g.nodes.new(t), **k)
    eau = bpy.data.meshes.new("eau")
    eau.from_pydata([(-300, 3.0, -0.75), (300, 3.0, -0.75), (300, 600, -0.75), (-300, 600, -0.75)], [], [(0, 1, 2, 3)])
    m, g, b = matiere("eau")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.012, 0.030, 0.034, 1), 0.06
    p, k = noeud(g, "ShaderNodeNewGeometry"), noeud(g, "ShaderNodeMapping")
    k.inputs["Scale"].default_value = (0.55, 1.5, 1)
    g.links.new(p.outputs[0], k.inputs[0])
    n, bo = noeud(g, "ShaderNodeTexNoise"), noeud(g, "ShaderNodeBump")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.6, 5
    bo.inputs["Distance"].default_value, bo.inputs["Strength"].default_value = 0.10, 0.55
    g.links.new(k.outputs[0], n.inputs["Vector"])
    g.links.new(n.outputs[0], bo.inputs["Height"])
    g.links.new(bo.outputs[0], b.inputs["Normal"])
    eau.materials.append(m)
    sc.collection.objects.link(bpy.data.objects.new("eau", eau))

    bois, g, b = matiere("pieux")
    p, k, z = noeud(g, "ShaderNodeNewGeometry"), noeud(g, "ShaderNodeMapping"), noeud(g, "ShaderNodeSeparateXYZ")
    k.inputs["Scale"].default_value = (9, 9, 0.7)
    g.links.new(p.outputs[0], k.inputs[0])
    g.links.new(p.outputs[0], z.inputs[0])
    n = noeud(g, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 2.0, 9, 0.68
    g.links.new(k.outputs[0], n.inputs["Vector"])
    r = noeud(g, "ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = 0.34, (0.012, 0.009, 0.007, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = 0.68, (0.150, 0.112, 0.078, 1)
    g.links.new(n.outputs[0], r.inputs[0])
    h, mx = noeud(g, "ShaderNodeMapRange"), noeud(g, "ShaderNodeMix", data_type="RGBA")
    h.inputs["From Min"].default_value, h.inputs["From Max"].default_value = 0.55, -0.35       # marque des marées
    g.links.new(z.outputs[2], h.inputs[0])
    g.links.new(h.outputs[0], mx.inputs["Factor"])
    g.links.new(r.outputs[0], mx.inputs[6])
    mx.inputs[7].default_value = (0.018, 0.026, 0.014, 1)
    g.links.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.72
    bo = noeud(g, "ShaderNodeBump")
    bo.inputs["Distance"].default_value = 0.03
    g.links.new(n.outputs[0], bo.inputs["Height"])
    g.links.new(bo.outputs[0], b.inputs["Normal"])
    corde, g, b = matiere("corde")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.16, 0.125, 0.080, 1), 0.9
    for x, y, r_, l in ((-3.0, 3.6, 0.17, 1.35), (-1.35, 4.9, 0.15, 0.95), (1.75, 4.2, 0.18, 1.45), (3.6, 5.6, 0.16, 1.05),
                        (0.2, 7.2, 0.17, 1.25), (-5.4, 6.4, 0.19, 1.65), (5.8, 4.4, 0.18, 1.2), (-8.0, 9.0, 0.2, 1.8), (8.6, 8.0, 0.2, 1.6)):
        bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=r_ * 1.08, radius2=r_ * 0.94, depth=l + 2.0, location=(x, y, (l - 2.0) / 2),
                                        rotation=(0.012 * y, 0.014 * x, x))
        bpy.context.object.data.materials.append(bois)
        for i in range(4):
            bpy.ops.mesh.primitive_torus_add(major_radius=r_ * 1.03, minor_radius=0.019, major_segments=48, minor_segments=10,
                                             location=(x, y, l - 0.36 + 0.036 * i), rotation=(0.05, 0.03, 0))
            bpy.context.object.data.materials.append(corde)
    loin, g, b = matiere("loin")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.10, 0.085, 0.085, 1), 1.0
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (0.30, 0.21, 0.17, 1), 0.55      # brume
    hasard = np.random.default_rng(12)
    for i in range(34):
        x, y, w, h_ = -62 + i * 3.8 + hasard.uniform(-1, 1), 62 + hasard.uniform(-8, 14), hasard.uniform(2.2, 4.2), hasard.uniform(3.0, 7.5)
        h_ *= 1.0 + 1.5 * math.exp(-((x + 22) / 13) ** 2)                 # la butte de la carapace, à gauche
        t = h_ + w * hasard.uniform(0.45, 0.8)
        maison = bpy.data.meshes.new("maison")
        maison.from_pydata([(x - w, y, -2), (x + w, y, -2), (x + w, y, h_), (x, y, t), (x - w, y, h_), (x + w * 1.12, y - .1, h_ - .15), (x - w * 1.12, y - .1, h_ - .15)],
                           [], [(0, 1, 2, 3, 4), (6, 5, 3)])
        maison.materials.append(loin)
        sc.collection.objects.link(bpy.data.objects.new("maison", maison))
    l = bpy.data.lights.new("soleil", "SUN")
    l.energy, l.angle, l.color = 5.0, math.radians(2.0), (1.0, 0.72, 0.46)
    s = bpy.data.objects.new("soleil", l)
    s.rotation_euler = (math.radians(60), 0, math.radians(-28))
    sc.collection.objects.link(s)
    lampe("ciel", (3.0, -2.6, 2.2), (0, 0, cible), 3.0, 110, (0.62, 0.78, 1.0))
    lampe("contre", (-1.2, 3.6, 2.4), (0, 0, cible), 1.2, 120, (1.0, 0.74, 0.50))


def quai(cible=0.3, heure="soir"):
    """Un quai mouillé pour présenter une bête : dalles, flaques, pieux flous au loin. Décor de rendu, pas celui du jeu."""
    import bpy
    sc = bpy.context.scene
    w = bpy.data.worlds.new("ciel")
    sc.world = w
    w.use_nodes = True
    g = w.node_tree
    N = lambda t, **k: _regle(g.nodes.new(t), **k)
    co, se, ra = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB")
    g.links.new(co.outputs["Generated"], se.inputs[0])
    g.links.new(se.outputs[2], ra.inputs[0])
    teintes = {"soir": ((0.0, (0.30, 0.20, 0.15)), (0.06, (0.62, 0.40, 0.26)), (0.22, (0.24, 0.30, 0.38)), (0.75, (0.060, 0.095, 0.150))),
               "donjon": ((0.0, (0.010, 0.012, 0.016)), (0.10, (0.030, 0.036, 0.046)), (0.45, (0.016, 0.022, 0.032)), (0.9, (0.004, 0.006, 0.010)))}[heure]
    cr = ra.color_ramp
    cr.elements[0].position, cr.elements[0].color = teintes[0][0], (*teintes[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = teintes[-1][0], (*teintes[-1][1], 1)
    for p, c in teintes[1:-1]:
        cr.elements.new(p).color = (*c, 1)
    g.links.new(ra.outputs[0], g.nodes["Background"].inputs[0])
    g.nodes["Background"].inputs[1].default_value = 1.0
    # dalles : brique large, joints creux, flaques lisses par grandes taches
    sol = bpy.data.meshes.new("sol")
    fin_ = 3.0 if heure == "soir" else 40
    sol.from_pydata([(-40, -40, 0), (40, -40, 0), (40, fin_, 0), (-40, fin_, 0), (-40, fin_ + 0.05, -0.06), (40, fin_ + 0.05, -0.06),
                     (-40, fin_ + 0.05, -3), (40, fin_ + 0.05, -3)], [], [(0, 1, 2, 3), (3, 2, 5, 4), (4, 5, 7, 6)])
    o = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(o)
    m = bpy.data.materials.new("dalles")
    m.use_nodes = True
    sol.materials.append(m)
    g = m.node_tree
    b = g.nodes["Principled BSDF"]
    pos = N("ShaderNodeNewGeometry")
    tourne = N("ShaderNodeMapping")
    tourne.inputs["Rotation"].default_value = (0, 0, math.radians(17))
    g.links.new(pos.outputs[0], tourne.inputs[0])
    br = N("ShaderNodeTexBrick", offset=0.43, squash=1.0)
    for k, v in {"Scale": 1.0, "Mortar Size": 0.011, "Mortar Smooth": 0.35, "Bias": 0.0, "Brick Width": 0.92, "Row Height": 0.48}.items():
        br.inputs[k].default_value = v
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (0.070, 0.068, 0.062, 1), (0.128, 0.120, 0.104, 1)
    br.inputs["Mortar"].default_value = (0.016, 0.017, 0.013, 1)
    g.links.new(tourne.outputs[0], br.inputs["Vector"])

    def bruit(echelle, detail, rug=0.6):
        n = N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = echelle, detail, rug
        g.links.new(tourne.outputs[0], n.inputs["Vector"])
        return n
    gros, fin, eau = bruit(3.2, 8), bruit(34, 6, 0.7), bruit(0.85, 5, 0.5)
    mx = N("ShaderNodeMix", data_type="RGBA", blend_type="OVERLAY")
    mx.inputs["Factor"].default_value = 0.65
    g.links.new(br.outputs[0], mx.inputs[6])
    g.links.new(gros.outputs[0], mx.inputs[7])
    flaque = N("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    flaque.inputs["From Min"].default_value, flaque.inputs["From Max"].default_value = 0.50, 0.60
    g.links.new(eau.outputs[0], flaque.inputs[0])
    mouille = N("ShaderNodeMix", data_type="RGBA")
    g.links.new(flaque.outputs[0], mouille.inputs["Factor"])
    g.links.new(mx.outputs[2], mouille.inputs[6])
    sombre = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    sombre.inputs["Factor"].default_value = 1.0
    sombre.inputs[7].default_value = (0.45, 0.46, 0.48, 1)
    g.links.new(mx.outputs[2], sombre.inputs[6])
    g.links.new(sombre.outputs[2], mouille.inputs[7])
    g.links.new(mouille.outputs[2], b.inputs["Base Color"])
    ru = N("ShaderNodeMapRange")
    ru.inputs["To Min"].default_value, ru.inputs["To Max"].default_value = 0.62, 0.07
    g.links.new(flaque.outputs[0], ru.inputs[0])
    g.links.new(ru.outputs[0], b.inputs["Roughness"])
    h = N("ShaderNodeMath", operation="MULTIPLY_ADD")                    # joints creusés, grain de la pierre
    h.inputs[1].default_value = -1.0
    g.links.new(br.outputs["Fac"], h.inputs[0])
    h2 = N("ShaderNodeMath", operation="MULTIPLY_ADD")
    h2.inputs[1].default_value = 0.35
    g.links.new(fin.outputs[0], h2.inputs[0])
    g.links.new(gros.outputs[0], h2.inputs[2])
    g.links.new(h2.outputs[0], h.inputs[2])
    bo = N("ShaderNodeBump")
    bo.inputs["Distance"].default_value = 0.012
    sec = N("ShaderNodeMapRange")                                         # l'eau lisse ce qu'elle couvre
    sec.inputs["To Min"].default_value, sec.inputs["To Max"].default_value = 0.8, 0.06
    g.links.new(flaque.outputs[0], sec.inputs[0])
    g.links.new(sec.outputs[0], bo.inputs["Strength"])
    g.links.new(h.outputs[0], bo.inputs["Height"])
    g.links.new(bo.outputs[0], b.inputs["Normal"])
    if heure == "soir":
        _rivage(N, cible)
    bpy.context.view_layer.update()
    return sc


def vise(angle, hauteur, distance, cible=(0.0, 0.0, 0.28), focale=70, ouverture=None):
    """Caméra tournée de `angle` degrés autour de la bête (0 = de face) et levée de `hauteur` degrés."""
    a, h = math.radians(angle), math.radians(hauteur)
    c = np.asarray(cible, float)
    p = c + distance * np.array([math.sin(a) * math.cos(h), -math.cos(a) * math.cos(h), math.sin(h)])
    return camera(tuple(p), tuple(c), focale, ouverture)


__all__ = ["MENTION", "LUEUR", "legende", "materiau", "pose", "studio", "quai", "vise", "neuf", "tire", "lampe"]
