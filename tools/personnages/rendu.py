# SPDX-License-Identifier: GPL-3.0-or-later
"""Rendus Cycles du modèle léger avec ses textures finales, éclairé comme dans un studio ou dans une cave.

Ces images montrent le fichier livré, mais ce ne sont pas des captures du jeu.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import details


def neuf():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def _image(chemin, couleur):
    import bpy
    i = bpy.data.images.load(str(chemin), check_existing=True)
    i.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    return i


def materiau(nom, dossier, prefixe="T_Garde_", teinte=None, force=0.0, braise=7.0, micro=None, force_micro=1.0, distance=details.DISTANCE_CM):
    """Même calcul que la matière maîtresse d'Unreal : couleur, normale DirectX, ORM, braise dans l'alpha.

    `micro` : dossier des images de micro-relief ; sans lui, ou à force nulle, le rendu est celui des seules textures.
    """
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
    bc, no, orm = (N("ShaderNodeTexImage", image=_image(d / f"{prefixe}{nom.capitalize()}_{k}.png", k == "BC")) for k in ("BC", "N", "ORM"))
    so, sn = N("ShaderNodeSeparateColor"), N("ShaderNodeSeparateColor")
    L(orm.outputs[0], so.inputs[0])
    L(no.outputs[0], sn.inputs[0])
    inv = N("ShaderNodeMath", operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    L(sn.outputs[1], inv.inputs[1])
    co = N("ShaderNodeCombineColor")
    detail = _micro_relief(N, L, Path(micro), so.outputs[2], force_micro, distance) if micro is not None and force_micro else None
    for k, x in enumerate((sn.outputs[0], inv.outputs[0], sn.outputs[2])):
        if detail and k < 2:                     # la pente du détail s'ajoute à celle de la texture, codée de 0 à 1
            a = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(detail[k], a.inputs[0]); a.inputs[1].default_value = 0.5 - k; L(x, a.inputs[2])
            x = a.outputs[0]
        L(x, co.inputs[k])
    nm = N("ShaderNodeNormalMap", uv_map="UV")
    L(co.outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], bsdf.inputs["Normal"])
    couleur, rug, met = bc.outputs[0], so.outputs[1], so.outputs[2]
    if nom == "casque":
        a = N("ShaderNodeMath", operation="MULTIPLY")
        L(bc.outputs[1], a.inputs[0]); a.inputs[1].default_value = force if teinte else 0.0
        bw = N("ShaderNodeRGBToBW"); L(bc.outputs[0], bw.inputs[0])
        lum = N("ShaderNodeMath", operation="MULTIPLY_ADD"); L(bw.outputs[0], lum.inputs[0]); lum.inputs[1].default_value = 1.8; lum.inputs[2].default_value = 0.55
        t = N("ShaderNodeVectorMath", operation="SCALE"); t.inputs[0].default_value = teinte or (0, 0, 0); L(lum.outputs[0], t.inputs["Scale"])
        mx = N("ShaderNodeMix", data_type="RGBA"); L(a.outputs[0], mx.inputs["Factor"]); L(couleur, mx.inputs[6]); L(t.outputs[0], mx.inputs[7])
        couleur = mx.outputs[2]
        r2 = N("ShaderNodeMix"); L(a.outputs[0], r2.inputs[0]); L(rug, r2.inputs[2]); r2.inputs[3].default_value = 0.52
        m2 = N("ShaderNodeMix"); L(a.outputs[0], m2.inputs[0]); L(met, m2.inputs[2]); m2.inputs[3].default_value = 0.0
        rug, met = r2.outputs[0], m2.outputs[0]
    else:
        ra = N("ShaderNodeValToRGB")
        cr = ra.color_ramp
        arrets = [(0.0, (0, 0, 0)), (0.10, (0.10, 0.004, 0.0)), (0.35, (0.85, 0.085, 0.006)), (0.70, (1.0, 0.30, 0.035)), (1.0, (1.0, 0.66, 0.22))]
        cr.elements[0].position, cr.elements[0].color = 0.0, (0, 0, 0, 1)
        cr.elements[1].position, cr.elements[1].color = 1.0, (*arrets[-1][1], 1)
        for p, c in arrets[1:-1]:
            e = cr.elements.new(p)
            e.color = (*c, 1)
        L(bc.outputs[1], ra.inputs[0])
        L(ra.outputs[0], bsdf.inputs["Emission Color"])
        f = N("ShaderNodeMath", operation="MULTIPLY"); L(bc.outputs[1], f.inputs[0]); f.inputs[1].default_value = braise
        L(f.outputs[0], bsdf.inputs["Emission Strength"])
    if detail:
        r3 = N("ShaderNodeMath", operation="ADD", use_clamp=True); L(rug, r3.inputs[0]); L(detail[2], r3.inputs[1])
        c3 = N("ShaderNodeMath", operation="ADD"); L(detail[3], c3.inputs[0]); c3.inputs[1].default_value = 1.0
        t3 = N("ShaderNodeVectorMath", operation="SCALE"); L(couleur, t3.inputs[0]); L(c3.outputs[0], t3.inputs["Scale"])
        rug, couleur = r3.outputs[0], t3.outputs[0]
    ao = N("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    ao.inputs["Factor"].default_value = 0.35
    L(couleur, ao.inputs[6]); L(so.outputs[0], ao.inputs[7])
    L(ao.outputs[2], bsdf.inputs["Base Color"])
    L(rug, bsdf.inputs["Roughness"])
    L(met, bsdf.inputs["Metallic"])
    return m


def _micro_relief(N, L, dossier, fer, force, distance):
    """Détail lu sur la seconde couche d'UV : (pente à droite, pente vers le bas, écart de rugosité, écart de couleur).

    Les mêmes opérations, dans le même ordre, que le code DETAIL de `unreal/importe_garde.py`.
    """
    def calcule(genre, a, b=None, c=None, **k):
        n = N("ShaderNodeMath", operation=genre, **k)
        for i, x in enumerate((a, b, c)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif x is not None:
                L(x, n.inputs[i])
        return n.outputs[0]

    def vecteur(genre, a, b=None, c=None, echelle=None):
        n = N("ShaderNodeVectorMath", operation=genre)
        for i, x in enumerate((a, b, c)):
            if isinstance(x, tuple):
                n.inputs[i].default_value = x
            elif x is not None:
                L(x, n.inputs[i])
        if echelle is not None:
            L(echelle, n.inputs["Scale"])
        return n.outputs[0]
    sommet = N("ShaderNodeAttribute", attribute_name="Matiere")
    canaux = N("ShaderNodeSeparateColor"); L(sommet.outputs["Color"], canaux.inputs[0])
    somme = calcule("ADD", calcule("ADD", canaux.outputs[0], canaux.outputs[1]), canaux.outputs[2])
    connu = calcule("LESS_THAN", somme, 1.5)                                  # blanc : maillage sans couleur de sommet
    reste = calcule("MULTIPLY", connu, calcule("SUBTRACT", 1.0, fer))
    poids = [calcule("MULTIPLY", p, reste) for p in (*canaux.outputs[:3], calcule("SUBTRACT", 1.0, somme))]
    poids[2] = calcule("MULTIPLY_ADD", connu, fer, poids[2])                  # rivet peint sur un cuir : le grain du métal, pas celui du cuir
    uv = N("ShaderNodeUVMap", uv_map="UV2")
    lu, k = None, None
    for nom, p in zip(details.CLASSES, poids):
        i = N("ShaderNodeTexImage", image=_image(dossier / details.nom_image(nom), False)); L(uv.outputs[0], i.inputs[0])
        f = details.FORCES[nom]
        a, b = vecteur("SCALE", i.outputs[0], echelle=p), vecteur("SCALE", (f.normale, f.rugosite, f.couleur), echelle=p)
        lu, k = (a, b) if lu is None else (vecteur("ADD", lu, a), vecteur("ADD", k, b))
    d, k = N("ShaderNodeSeparateXYZ"), _relie(L, N("ShaderNodeSeparateXYZ"), k)
    L(vecteur("MULTIPLY_ADD", lu, (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0)), d.inputs[0])
    # fondu avec la distance : la caméra de Blender la donne en mètres
    z = calcule("MULTIPLY", N("ShaderNodeCameraData").outputs["View Z Depth"], 100.0)
    f = calcule("MULTIPLY", calcule("DIVIDE", calcule("SUBTRACT", distance[1], z), max(distance[1] - distance[0], 1.0), use_clamp=True), force)
    # l'îlot a pu être tourné dans l'image du personnage : la pente tourne avec lui
    angle = calcule("MULTIPLY", sommet.outputs["Alpha"], 2 * math.pi)
    c, s = calcule("COSINE", angle), calcule("SINE", angle)
    pente = calcule("MULTIPLY", k.outputs[0], f)
    demi = calcule("MULTIPLY", calcule("MULTIPLY", d.outputs[2], 0.5), f)
    return (calcule("MULTIPLY", calcule("MULTIPLY_ADD", c, d.outputs[0], calcule("MULTIPLY", s, d.outputs[1])), pente),
            calcule("MULTIPLY", calcule("SUBTRACT", calcule("MULTIPLY", c, d.outputs[1]), calcule("MULTIPLY", s, d.outputs[0])), pente),
            calcule("MULTIPLY", demi, k.outputs[1]), calcule("MULTIPLY", demi, k.outputs[2]))


def _relie(L, noeud, entree):
    L(entree, noeud.inputs[0])
    return noeud


def _regle(n, **k):
    for a, b in k.items():
        setattr(n, a, b)
    return n


def maillage(nom, v, n, uv, t, matiere, materiaux, echelle=0.01, uv2=None, couleur=None):
    """Objet Blender en mètres, avec les normales livrées et, s'il est donné, son micro-relief."""
    import bpy
    me = bpy.data.meshes.new(nom)
    me.from_pydata((np.asarray(v) * echelle).tolist(), [], np.asarray(t).tolist())
    c = me.uv_layers.new(name="UV")
    c.data.foreach_set("uv", np.asarray(uv, np.float32)[np.asarray(t).ravel()].ravel())
    if uv2 is not None and couleur is not None:
        me.uv_layers.new(name="UV2", do_init=False).data.foreach_set("uv", np.asarray(uv2, np.float32)[np.asarray(t).ravel()].ravel())
        me.color_attributes.new("Matiere", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.asarray(couleur, np.float32).ravel())
    for m in materiaux:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.asarray(matiere, np.int32))
    me.normals_split_custom_set_from_vertices(np.asarray(n, float).tolist())
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def lampe(nom, position, vers, taille, puissance, couleur=(1, 1, 1)):
    import bpy
    from mathutils import Vector
    l = bpy.data.lights.new(nom, "AREA")
    l.size, l.energy, l.color = taille, puissance, couleur
    o = bpy.data.objects.new(nom, l)
    o.location = position
    o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(position, vers, focale=70, ouverture=None):
    import bpy
    from mathutils import Vector
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width = focale, 36
    if ouverture:
        c.dof.use_dof, c.dof.aperture_fstop = True, ouverture
        c.dof.focus_distance = (Vector(vers) - Vector(position)).length
    o = bpy.data.objects.new("cam", c)
    o.location = position
    o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def ambiance(nom="studio"):
    """Studio gris neutre pour juger, plein jour pour comparer au quai, ou sous-sol d'Oréa pour l'atmosphère."""
    import bpy
    sc = bpy.context.scene
    w = bpy.data.worlds.new("monde")
    sc.world = w
    w.use_nodes = True
    fond = w.node_tree.nodes["Background"]
    sol = bpy.data.meshes.new("sol")
    sol.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    os_ = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(os_)
    m = bpy.data.materials.new("sol")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    sol.materials.append(m)
    if nom == "studio":
        fond.inputs[0].default_value, fond.inputs[1].default_value = (0.36, 0.40, 0.46, 1), 0.55
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.16, 0.165, 0.175, 1), 0.75
        lampe("cle", (-2.6, -3.4, 3.6), (0, 0, 1.1), 1.6, 330, (1.0, 0.95, 0.88))
        lampe("face", (3.0, -2.8, 1.8), (0, 0, 1.0), 2.4, 90, (0.80, 0.88, 1.0))
        lampe("contre", (1.6, 3.4, 3.0), (0, 0, 1.3), 1.2, 340, (0.80, 0.90, 1.0))
        lampe("contre2", (-2.6, 2.6, 2.2), (0, 0, 1.0), 1.0, 170, (1.0, 0.85, 0.70))
    elif nom == "jour":
        fond.inputs[0].default_value, fond.inputs[1].default_value = (0.42, 0.56, 0.78, 1), 0.75
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.34, 0.33, 0.29, 1), 0.85
        l = bpy.data.lights.new("soleil", "SUN")
        l.energy, l.angle, l.color = 4.2, math.radians(1.2), (1.0, 0.93, 0.80)
        o = bpy.data.objects.new("soleil", l)
        o.rotation_euler = (math.radians(48), math.radians(12), math.radians(-38))
        sc.collection.objects.link(o)
    else:
        fond.inputs[0].default_value, fond.inputs[1].default_value = (0.030, 0.042, 0.060, 1), 0.6
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.030, 0.032, 0.036, 1), 0.32
        lampe("cle", (-1.8, -2.6, 3.4), (0, 0, 1.3), 0.9, 120, (0.70, 0.84, 1.0))
        lampe("contre", (1.8, 2.8, 2.8), (0, 0, 1.3), 0.8, 300, (0.62, 0.80, 1.0))
        lampe("braise", (-2.4, 1.6, 0.5), (0, 0, 0.9), 0.7, 90, (1.0, 0.42, 0.14))
    return sc


def tire(chemin, taille=(900, 1200), echantillons=48, halo=0.0, exposition=0.0):
    """Lance Cycles sur processeur, puis ajoute un halo léger autour des braises si demandé."""
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, True, True, 0.03
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 5, 2, 3
    c.sample_clamp_indirect = 4.0
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = taille[0], taille[1], 100
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = exposition
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)
    if halo > 0:
        import cv2
        im = cv2.imread(str(chemin)).astype(np.float32) / 255
        chaud = np.clip(im[..., 2] - 0.55 * im[..., 0] - 0.45, 0, 1)[..., None] * im
        f = sum(cv2.GaussianBlur(chaud, (0, 0), s * taille[1] / 1200) * p for s, p in ((5, 0.8), (16, 0.7), (45, 0.6)))
        cv2.imwrite(str(chemin), (np.clip(1 - (1 - im) * (1 - np.clip(halo * f, 0, 1)), 0, 1) * 255 + 0.5).astype(np.uint8))


def tourne(position, centre, angle):
    """Place une caméra autour du modèle : angle 0 = de face (le modèle regarde vers -Y)."""
    a = math.radians(angle)
    d, h = position
    return (centre[0] + d * math.sin(a), centre[1] - d * math.cos(a), h)
