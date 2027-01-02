# SPDX-License-Identifier: GPL-3.0-or-later
"""Le large, pour les images de l'entrée : ciel du soir, mer, brume d'éloignement, et les Titans des autres fils vus de loin.

Rien ici n'est livré au jeu : Unreal a son ciel, sa mer et ses Titans. Ce décor sert à juger l'entrée là où elle sera posée.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import rendu as B

SOLEIL = (-0.870, 0.462, 0.174)             # vers le soleil : bas, à gauche, un peu derrière l'arche ; il rase les marches et met le large en lumière
OR, BLEU = (1.22, 0.70, 0.40), (0.36, 0.38, 0.47)     # couleur de la brume du côté du soleil, et de l'autre
MER = -78.0                                # le quai est bâti haut sur la carapace
DU_QUAI = np.array([(0, 1, 0, -13.5), (-1, 0, 0, -193.5), (0, 0, 1, -78.0), (0, 0, 0, 1.0)])      # du repère de la carte à celui de l'entrée


def _unitaire(v):
    v = np.asarray(v, float)
    return tuple(v / np.linalg.norm(v))


def _brume_vers(N, direction, soleil):
    """Couleur de l'air au loin dans une direction."""
    p = N.n("VectorMath", direction, _unitaire((soleil[0], soleil[1], 0.02)), operation="DOT_PRODUCT", sortie=1)
    return N.mix(N.lisse(p, -0.65, 1.0), BLEU, OR)


def ciel(soleil=SOLEIL, force=1.0, nuages=0.54, graine=3.0):
    """Le vrai dégradé d'un soleil bas, et des nuages éclairés : deux lectures du même bruit, décalées vers le soleil, donnent leur côté doré et leur ventre bleu."""
    import bpy
    from mathutils import Vector
    s = np.array(_unitaire(soleil))
    w = bpy.data.worlds.new("ciel")
    bpy.context.scene.world = w
    w.use_nodes = True
    N = B.Noeuds.__new__(B.Noeuds)
    N.g, N.m = w.node_tree, w
    g = w.node_tree
    sk = g.nodes.new("ShaderNodeTexSky")
    sk.sky_type, sk.sun_disc = "MULTIPLE_SCATTERING", False
    sk.sun_elevation, sk.sun_rotation = float(np.arcsin(s[2])), float(np.arctan2(s[0], s[1]))
    sk.aerosol_density, sk.ozone_density = 1.6, 1.4
    tc = g.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    sx = g.nodes.new("ShaderNodeSeparateXYZ"); N.met(sx.inputs[0], tc)
    x, y, z = sx.outputs
    bas = N.n("VectorMath", tc, operation="NORMALIZE")
    fond = N.n("VectorMath", sk.outputs[0], None, operation="SCALE"); fond.node.inputs["Scale"].default_value = 0.10
    h = N.maxi(N.plus(z, 0.055), 0.012)
    px, py = N.calc("DIVIDE", x, h), N.calc("DIVIDE", y, h)
    def lu(dx, dy):
        c = g.nodes.new("ShaderNodeCombineXYZ")
        N.met(c.inputs[0], N.plus(px, dx)); N.met(c.inputs[1], N.plus(py, dy)); c.inputs[2].default_value = graine
        b = N.n("TexNoise", c.outputs[0]).node
        b.inputs["Scale"].default_value, b.inputs["Detail"].default_value, b.inputs["Roughness"].default_value, b.inputs["Distortion"].default_value = 0.42, 10.0, 0.60, 0.25
        return b.outputs[0]
    a, b = lu(0, 0), lu(0.20 * s[0], 0.20 * s[1])
    dens = N.lisse(a, 1.0 - nuages - 0.02, 1.0 - nuages + 0.17)
    jour = N.calc("MINIMUM", N.maxi(N.plus(0.42, N.fois(N.moins(a, b), 7.0)), 0.0), 1.0)
    p = N.n("VectorMath", bas, tuple(s), operation="DOT_PRODUCT", sortie=1)
    pres = N.lisse(p, 0.10, 1.0)
    clair = N.mix(pres, (0.92, 0.60, 0.48), (1.90, 1.12, 0.62))
    nuage = N.mix(jour, N.mix(pres, (0.30, 0.285, 0.36), (0.62, 0.42, 0.36)), clair)
    c = N.mix(N.fois(dens, N.lisse(z, -0.005, 0.10)), fond, nuage)
    air = _brume_vers(N, bas, s)
    c = N.mix(N.calc("POWER", N.lisse(z, 0.20, -0.01), 1.6), c, air)
    f = g.nodes["Background"]
    N.met(f.inputs[0], c); f.inputs[1].default_value = force
    l = bpy.data.lights.new("soleil", "SUN"); l.energy, l.color, l.angle = 5.2 * force, (1.0, 0.63, 0.36), 0.016
    o = bpy.data.objects.new("soleil", l); o.rotation_euler = Vector(tuple(s)).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return s


def au_loin(N, surface, portee, soleil=SOLEIL, brume=1.0):
    """L'air entre la caméra et l'objet : il se fond dans l'horizon, doré vers le soleil, bleu de l'autre côté."""
    c = N.g.nodes.new("ShaderNodeCameraData")
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    v = N.n("VectorMath", geo.outputs["Incoming"], (-1.0, -1.0, -1.0), operation="MULTIPLY")
    e = N.g.nodes.new("ShaderNodeEmission"); N.met(e.inputs[0], _brume_vers(N, v, soleil))
    m = N.g.nodes.new("ShaderNodeMixShader")
    N.met(m.inputs[0], N.fois(N.moins(1.0, N.calc("EXPONENT", N.calc("DIVIDE", c.outputs["View Distance"], -float(portee)))), brume))
    N.g.links.new(surface, m.inputs[1]); N.g.links.new(e.outputs[0], m.inputs[2])
    return m.outputs[0]


def mer(z=MER, soleil=SOLEIL, taille=9000.0, portee=2600.0):
    """Une houle courte à trois échelles, qui s'apaise vers l'horizon ; l'écume au pied du Titan vient avec lui."""
    import bpy
    me = bpy.data.meshes.new("mer")
    me.from_pydata([(-taille, -taille, z), (taille, -taille, z), (taille, taille, z), (-taille, taille, z)], [], [(0, 1, 2, 3)])
    N = B.Noeuds("M_Mer")
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    loin = N.g.nodes.new("ShaderNodeCameraData").outputs["View Distance"]
    prec = None
    for e, h, r in ((0.022, 1.5, 3000.0), (0.09, 0.42, 1100.0), (0.42, 0.11, 420.0)):
        n = N.n("TexNoise", N.n("VectorMath", geo.outputs["Position"], (1.0, 1.7, 1.0), operation="MULTIPLY")).node
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = e, 4.0, 0.5
        b = N.g.nodes.new("ShaderNodeBump"); b.inputs["Distance"].default_value = h
        N.met(b.inputs["Strength"], N.calc("EXPONENT", N.calc("DIVIDE", loin, -r))); N.met(b.inputs["Height"], n.outputs[0])
        if prec is not None:
            N.g.links.new(prec, b.inputs["Normal"])
        prec = b.outputs[0]
    p = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value, p.inputs["IOR"].default_value = (0.006, 0.030, 0.036, 1), 0.10, 1.333
    N.g.links.new(prec, p.inputs["Normal"])
    me.materials.append(N.fin(au_loin(N, p.outputs[0], portee, soleil)))
    o = bpy.data.objects.new("mer", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _emprunte(chemin, matrice):
    """Les objets d'un fichier Blender, posés d'un bloc."""
    import bpy
    from mathutils import Matrix
    with bpy.data.libraries.load(str(chemin), link=False) as (de, a):
        a.objects = list(de.objects)
    os_ = [o for o in a.objects if o is not None and o.type == "MESH"]
    for o in os_:
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = Matrix(np.asarray(matrice, float).tolist()) @ o.matrix_basis      # `matrix_world` n'est pas encore calculée à cet instant
    return os_


def tete_d_orea(chemin, portee=900.0, soleil=SOLEIL):
    """La tête géante du fil de la carte, à sa vraie place par rapport à l'entrée : peau, mousse, plaques turquoise et corne se lisent dans ses sommets."""
    N = B.Noeuds("M_Loin_Tete")
    a = N.g.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"
    c = N.separe(a.outputs[0])
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    n1 = N.n("TexNoise", geo.outputs["Position"]).node; n1.inputs["Scale"].default_value, n1.inputs["Detail"].default_value = 0.55, 8.0
    peau = N.mix(N.lisse(n1.outputs[0], 0.34, 0.66), (0.170, 0.125, 0.085), (0.430, 0.345, 0.245))
    peau = N.mix(a.outputs[3], peau, (0.46, 0.37, 0.26))
    peau = N.mix(c[2], peau, (0.085, 0.300, 0.265))
    mousse = N.mix(N.lisse(n1.outputs[0], 0.40, 0.62), (0.045, 0.055, 0.012), (0.200, 0.215, 0.040))
    f = N.plus(0.30, N.fois(c[0], 1.0))
    t = N.n("VectorMath", N.mix(c[1], peau, mousse), None, operation="SCALE"); N.met(t.node.inputs["Scale"], f)
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled"); N.met(b.inputs["Base Color"], t); b.inputs["Roughness"].default_value = 0.72
    m = N.fin(au_loin(N, b.outputs[0], portee, soleil))
    E = B.Noeuds("M_Loin_Oeil")
    be = E.g.nodes.new("ShaderNodeBsdfPrincipled")
    be.inputs["Base Color"].default_value, be.inputs["Roughness"].default_value = (0.50, 0.17, 0.02, 1), 0.08
    oeil = E.fin(au_loin(E, be.outputs[0], portee, soleil))
    for o in _emprunte(chemin, DU_QUAI):
        o.data.materials.clear(); o.data.materials.append(oeil if "Oeil" in o.name else m)


def titan_au_large(chemin, images, ou, cap, portee=5200.0, soleil=SOLEIL, fenetres=0.22, echelle=1.0):
    """Ostrelle et sa ville, avec leurs vraies images. `ou` : sous le milieu du corps, au ras de l'eau ; `cap` : où va la tête, en degrés."""
    d = Path(images)
    faits = {}

    def matiere(genre):
        if genre in faits:
            return faits[genre]
        N = B.Noeuds("M_Loin_" + genre)
        pref = {"Carapace": "T_AEL_OST_Loin_Dos", "Peau": "T_AEL_OST_Loin_Corps"}.get(genre, "T_AEL_Loin_Ville")
        uv = N.n("UVMap", uv_map="UVMap")
        tex = lambda k, co=False: N.n("TexImage", uv, image=B.image(d / f"{pref}_{k}.png", co))
        a = N.g.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Masques"
        v = N.separe(a.outputs[0])
        c = N.n("VectorMath", tex("BC", True), None, operation="SCALE")
        N.met(c.node.inputs["Scale"], N.plus(0.35, N.fois(v[0], 1.3)) if genre in ("Ville", "Fenetres") else N.plus(0.55, N.fois(v[0], 0.9)))
        b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
        N.met(b.inputs["Base Color"], c); N.met(b.inputs["Roughness"], N.separe(tex("ORM"))[1])
        if genre == "Fenetres":
            b.inputs["Emission Color"].default_value = (1.0, 0.50, 0.15, 1); N.met(b.inputs["Emission Strength"], N.fois(N.fois(a.outputs[3], N.separe(tex("eclat"))[0]), fenetres))
        faits[genre] = N.fin(au_loin(N, b.outputs[0], portee, soleil))
        return faits[genre]
    from .formes import pose
    for o in _emprunte(chemin, pose(*ou, lacet=cap, e=(echelle,) * 3)):
        noms = [m.name if m else "" for m in o.data.materials]
        for i, n in enumerate(noms):
            o.data.materials[i] = matiere(next(g for g in ("Carapace", "Peau", "Fenetres", "Ville") if g in n))
