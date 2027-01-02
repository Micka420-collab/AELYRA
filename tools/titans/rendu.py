# SPDX-License-Identifier: GPL-3.0-or-later
"""Un vrai rendu de contrôle, avec ombres portées, ciel physique, mer et brume : Cycles, dans Blender.

Ce n'est ni le jeu ni Unreal : l'image juge les formes, les matières et la silhouette, rien d'autre.

    lots = [{"nom", "P", "T", "N", "UV", "cartes": (BC, N, ORM) chemins, "eclat": chemin ou None, "allume": (n,) ou None, "matiere": ...}]
    c, lieu, oeil, vers = rendre(lots, "sortie", oeil, visee, focale, taille, soleil=(hauteur, azimut))
    Image.fromarray(developper(brumer(c, lieu, oeil, vers=vers))).save("sortie.png")
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np


def _noeuds(mat):
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    s, p = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled")
    l.new(p.outputs[0], s.inputs[0])
    return n, l, p


def _image(n, chemin, lineaire):
    t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(chemin), check_existing=True)
    t.image.colorspace_settings.name = "Non-Color" if lineaire else "sRGB"
    return t


def _de_pres(n, l, pres, droite, bas, couleur, rugosite, p):
    """Branche la matière de tout près ; rend les deux composantes du relief et la couleur, déjà reliée au shader."""
    def calcul(op, a, b):
        m = n.new("ShaderNodeMath")
        m.operation = op
        for k, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[k].default_value = v
            else:
                l.new(v, m.inputs[k])
        return m.outputs[0]
    uv, place = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    place.inputs["Scale"].default_value = (pres[2],) * 3
    l.new(uv.outputs["UV"], place.inputs[0])
    canaux = []
    for chemin in pres[:2]:
        im, sep = _image(n, chemin, True), n.new("ShaderNodeSeparateColor")
        l.new(place.outputs[0], im.inputs[0]), l.new(im.outputs[0], sep.inputs[0])
        canaux.append(sep.outputs)
    gris, fois = n.new("ShaderNodeCombineColor"), n.new("ShaderNodeMix")
    fois.data_type, fois.blend_type, fois.clamp_result = "RGBA", "MULTIPLY", False
    fois.inputs[0].default_value = 1.0
    for k in range(3):
        l.new(calcul("MULTIPLY", canaux[0][0], 2.0), gris.inputs[k])
    l.new(couleur, fois.inputs[6]), l.new(gris.outputs[0], fois.inputs[7]), l.new(fois.outputs[2], p.inputs["Base Color"])
    l.new(calcul("MULTIPLY", calcul("ADD", rugosite, canaux[0][1]), .5), p.inputs["Roughness"])
    return calcul("SUBTRACT", calcul("ADD", droite, canaux[1][0]), .5), calcul("SUBTRACT", calcul("ADD", bas, canaux[1][1]), .5), fois.outputs[2]


def matiere(nom, cartes, eclat=None, force=6.0, relief=1.0, teinte=None, translucide=0.0, clair=False, pres=None):
    """Couleur, normale DirectX, ombre/rugosité/métal ; `eclat` : image de ce qui brille, multipliée par l'attribut « allume ».
    `translucide` : part de lumière qui traverse (feuilles) ; `clair` : la couleur est multipliée par l'attribut « clair » des sommets.
    `pres` : (planche D, planche N, répétitions), la matière de tout près telle que la notice la décrit : clarté à multiplier (0,5 = neutre), rugosités
    moyennées, reliefs ajoutés."""
    m = bpy.data.materials.new(nom)
    n, l, p = _noeuds(m)
    bc, nm, orm = _image(n, cartes[0], False), _image(n, cartes[1], True), _image(n, cartes[2], True)
    ao = n.new("ShaderNodeSeparateColor")
    l.new(orm.outputs[0], ao.inputs[0])
    mul = n.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs[0].default_value = .8
    l.new(bc.outputs[0], mul.inputs[6]), l.new(ao.outputs[0], mul.inputs[7]), l.new(mul.outputs[2], p.inputs["Base Color"])
    l.new(ao.outputs[1], p.inputs["Roughness"]), l.new(ao.outputs[2], p.inputs["Metallic"])
    sep, inv, com, nor = n.new("ShaderNodeSeparateColor"), n.new("ShaderNodeMath"), n.new("ShaderNodeCombineColor"), n.new("ShaderNodeNormalMap")
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    nor.inputs[0].default_value = relief
    l.new(nm.outputs[0], sep.inputs[0])
    droite, bas, couleur = sep.outputs[0], sep.outputs[1], mul.outputs[2]
    if pres:
        droite, bas, couleur = _de_pres(n, l, pres, droite, bas, couleur, ao.outputs[1], p)
    l.new(bas, inv.inputs[1])
    l.new(droite, com.inputs[0]), l.new(inv.outputs[0], com.inputs[1]), l.new(sep.outputs[2], com.inputs[2])
    l.new(com.outputs[0], nor.inputs[1]), l.new(nor.outputs[0], p.inputs["Normal"])
    if eclat:
        e, a, f = _image(n, eclat, True), n.new("ShaderNodeAttribute"), n.new("ShaderNodeMath")
        a.attribute_name, f.operation = "allume", "MULTIPLY"
        g = n.new("ShaderNodeMath")
        g.operation, g.inputs[1].default_value = "MULTIPLY", force
        l.new(e.outputs[0], f.inputs[0]), l.new(a.outputs["Fac"], f.inputs[1]), l.new(f.outputs[0], g.inputs[0])
        l.new(bc.outputs[0], p.inputs["Emission Color"]), l.new(g.outputs[0], p.inputs["Emission Strength"])
    if clair:
        a, k = n.new("ShaderNodeAttribute"), n.new("ShaderNodeMix")
        a.attribute_name, k.data_type, k.blend_type = "clair", "RGBA", "MULTIPLY"
        k.inputs[0].default_value = 1.0
        l.new(couleur, k.inputs[6]), l.new(a.outputs["Color"], k.inputs[7]), l.new(k.outputs[2], p.inputs["Base Color"])
        couleur = k.outputs[2]
    if translucide:
        t, x = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
        x.inputs[0].default_value = translucide
        l.new(couleur, t.inputs[0]), l.new(p.outputs[0], x.inputs[1]), l.new(t.outputs[0], x.inputs[2])
        l.new(x.outputs[0], next(q for q in n if q.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
    return m


def objet(nom, lot, mat):
    P, T = np.asarray(lot["P"], np.float32), np.asarray(lot["T"], np.int32)
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(P)), me.loops.add(T.size), me.polygons.add(len(T))
    me.vertices.foreach_set("co", P.ravel())
    me.loops.foreach_set("vertex_index", T.ravel())
    me.polygons.foreach_set("loop_start", np.arange(0, T.size, 3, dtype=np.int32))
    uv = np.asarray(lot["UV"], np.float32)
    uv = uv.reshape(-1, 2) if len(uv) == len(T) and uv.ndim == 3 else uv[T].reshape(-1, 2)
    c = me.uv_layers.new(name="UVMap")
    c.data.foreach_set("uv", uv.ravel())
    if lot.get("clair") is not None:                                     # un gris par sommet, comme le canal rouge dans Unreal
        g = np.asarray(lot["clair"], np.float32)
        a = me.attributes.new("clair", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.column_stack([g, g, g, np.ones_like(g)]).ravel())
    if lot.get("allume") is not None:
        a = me.attributes.new("allume", "FLOAT", "FACE")
        a.data.foreach_set("value", np.asarray(lot["allume"], np.float32))
    me.update()
    N = lot.get("N")
    if N is not None:
        N = np.asarray(N, np.float32)
        N = N.reshape(-1, 3) if len(N) == len(T) and N.ndim == 3 else N[T].reshape(-1, 3)
        me.normals_split_custom_set(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9))
    me.materials.append(mat)
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def mer(z=0.0, cote=60000.0, couleur=(.012, .035, .042)):
    """L'eau : houle par le relief de matière, écume laissée à Unreal."""
    me = bpy.data.meshes.new("mer")
    me.from_pydata([(-cote, -cote, z), (cote, -cote, z), (cote, cote, z), (-cote, cote, z)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("mer")
    n, l, p = _noeuds(m)
    p.inputs["Base Color"].default_value = (*couleur, 1)
    p.inputs["Roughness"].default_value = .10
    p.inputs["IOR"].default_value = 1.333
    g = n.new("ShaderNodeNewGeometry")
    v = None
    for e, d, k in ((.010, 3, 3.2), (.045, 4, 1.0), (.22, 3, .30)):
        t, b, mp = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump"), n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value, mp.inputs["Rotation"].default_value = (1, 2.2, 1), (0, 0, .5)
        l.new(g.outputs["Position"], mp.inputs[0]), l.new(mp.outputs[0], t.inputs["Vector"])
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = e, d
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 1.0, k
        l.new(t.outputs[0], b.inputs["Height"])
        if v is not None:
            l.new(v, b.inputs["Normal"])
        v = b.outputs[0]
    l.new(v, p.inputs["Normal"])
    me.materials.append(m)
    o = bpy.data.objects.new("mer", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def ciel(hauteur, azimut, force=1.0, soleil=3.2, nuages=.45):
    """Ciel physique, quelques nuages hauts peints par du bruit, et un soleil aux ombres un peu douces."""
    w = bpy.data.worlds.new("ciel")
    bpy.context.scene.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    n.clear()
    s, f, t = n.new("ShaderNodeOutputWorld"), n.new("ShaderNodeBackground"), n.new("ShaderNodeTexSky")
    genres = [e.identifier for e in t.bl_rna.properties["sky_type"].enum_items]
    t.sky_type = next(g for g in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE") if g in genres)
    if hasattr(t, "sun_disc"):
        t.sun_disc = False
    t.sun_elevation, t.sun_rotation = math.radians(hauteur), math.radians(90 - azimut)
    for a, v in (("aerosol_density", 1.1), ("dust_density", 1.1), ("air_density", 1.0), ("ozone_density", 1.5)):
        if hasattr(t, a):
            setattr(t, a, v)
    co, mp, br, ra, mi = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeMix")
    mp.inputs["Scale"].default_value = (1.4, 1.4, 5.0)
    br.inputs["Scale"].default_value, br.inputs["Detail"].default_value, br.inputs["Roughness"].default_value = 1.7, 9, .58
    ra.color_ramp.elements[0].position, ra.color_ramp.elements[1].position = .47, .72
    l.new(co.outputs["Generated"], mp.inputs[0]), l.new(mp.outputs[0], br.inputs["Vector"]), l.new(br.outputs[0], ra.inputs[0])
    mi.data_type, mi.blend_type = "RGBA", "MIX"
    k = n.new("ShaderNodeMath")
    k.operation, k.inputs[1].default_value = "MULTIPLY", nuages
    l.new(ra.outputs[0], k.inputs[0]), l.new(k.outputs[0], mi.inputs[0]), l.new(t.outputs[0], mi.inputs[6])
    mi.inputs[7].default_value = (3.2, 3.0, 2.85, 1)
    l.new(mi.outputs[2], f.inputs[0])
    f.inputs[1].default_value = force
    l.new(f.outputs[0], s.inputs[0])
    d = bpy.data.lights.new("soleil", "SUN")
    d.energy, d.angle = soleil, math.radians(1.0)
    d.color = (1.0, .84, .66) if hauteur < 25 else (1.0, .95, .88)
    o = bpy.data.objects.new("soleil", d)
    a, e = math.radians(azimut), math.radians(hauteur)
    v = np.array((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    import mathutils
    o.rotation_euler = mathutils.Vector(v).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return v


def rendre(lots, sortie, oeil, visee, focale, taille=(1920, 1080), soleil=(17.0, 150.0), echantillons=48, force_ciel=1.0, force_soleil=3.2, fils=0, avec_mer=True, nuages=.45):
    """(couleur linéaire, position du monde, œil, direction du soleil), en réels ; `sortie` sert de nom aux fichiers de passage."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    mats = {}
    for lot in lots:
        cle = tuple(str(c) for c in lot["cartes"]) + (str(lot.get("eclat")), str(lot.get("pres")))
        if cle not in mats:
            mats[cle] = matiere(lot["nom"], lot["cartes"], lot.get("eclat"), lot.get("force", 6.0), lot.get("relief", 1.0), None, lot.get("translucide", 0.0), lot.get("clair") is not None, lot.get("pres"))
        objet(lot["nom"], lot, mats[cle])
    if avec_mer:
        mer()
    vers = ciel(*soleil, force=force_ciel, soleil=force_soleil, nuages=nuages)
    cam = bpy.data.cameras.new("vue")
    cam.lens, cam.sensor_width, cam.clip_start, cam.clip_end = focale, 36.0, 1.0, 120000.0
    import mathutils
    o = bpy.data.objects.new("vue", cam)
    o.location = oeil
    o.rotation_euler = (mathutils.Vector(visee) - mathutils.Vector(oeil)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    sc.camera = o
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, True, .03
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 4, 2, 2, 1
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *taille, 100
    if fils:
        sc.render.threads_mode, sc.render.threads = "FIXED", fils
    sc.view_settings.view_transform = "Raw"
    c.pixel_filter_type = "BLACKMAN_HARRIS"
    couleur = _exr(sc, Path(sortie).with_suffix(".couleur.exr"))
    # Un second passage d'un seul échantillon écrit la position du monde : la brume se pose après coup, sans bruit.
    m = bpy.data.materials.new("position")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    a, e, g = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeEmission"), n.new("ShaderNodeNewGeometry")
    l.new(g.outputs["Position"], e.inputs[0]), l.new(e.outputs[0], a.inputs[0])
    sc.view_layers[0].material_override = m
    sc.world.node_tree.nodes.clear()
    c.samples, c.use_denoising, c.use_adaptive_sampling, c.max_bounces, c.pixel_filter_type = 1, False, False, 0, "BOX"
    c.filter_width = .01
    lieu = _exr(sc, Path(sortie).with_suffix(".lieu.exr"))
    return couleur[..., :3], lieu[..., :3], np.asarray(oeil, float), vers


def _exr(sc, chemin):
    """Rend, écrit un EXR 32 bits et le relit : (h, l, 4), première ligne en haut."""
    try:
        sc.render.image_settings.media_type = "IMAGE"
    except (AttributeError, TypeError):
        pass
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth, sc.render.image_settings.color_mode = "OPEN_EXR", "32", "RGBA"
    sc.render.film_transparent = False
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(chemin), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    l, h = im.size
    t = np.empty(l * h * 4, np.float32)
    im.pixels.foreach_get(t)
    bpy.data.images.remove(im)
    Path(chemin).unlink()
    return t.reshape(h, l, 4)[::-1]


def rayons(oeil, visee, focale, forme):
    """La direction de chaque pixel, pour une image (h, l)."""
    h, l = forme
    f = np.asarray(visee, float) - np.asarray(oeil, float)
    f /= np.linalg.norm(f)
    d = np.cross(f, (0, 0, 1.0))
    d /= np.linalg.norm(d)
    u = np.cross(d, f)
    x, y = (np.arange(l) + .5 - l / 2) * 36.0 / focale / l, (h / 2 - np.arange(h) - .5) * 36.0 / focale / l
    r = f + x[None, :, None] * d + y[:, None, None] * u
    return r / np.linalg.norm(r, axis=-1, keepdims=True)


def brumer(couleur, lieu, oeil, teinte=None, pres=1 / 14000, sol=1 / 1400, epaisseur=48.0, vers=None, chaud=None, clair=.80, vue=None, horizon=1.6):
    """Brume exponentielle en hauteur, intégrée le long de chaque rayon, dorée du côté du soleil. Sans teinte, elle prend celle de l'horizon."""
    touche = np.abs(lieu).sum(-1) > 0
    if teinte is None:                                                   # le ciel juste au-dessus de la mer
        rang = np.arange(len(couleur))[:, None] * np.ones(couleur.shape[1])
        ras = ~touche & (rang > np.quantile(rang[~touche], .93)) if (~touche).any() else None
        teinte = tuple(np.median(couleur[ras], 0) * clair) if ras is not None and ras.any() else (.62, .70, .80)
    chaud = chaud or tuple(np.asarray(teinte) * (1.35, 1.0, .68))
    v = np.where(touche[..., None], lieu - oeil, 0)
    d = np.linalg.norm(v, axis=-1)
    dz, z0 = v[..., 2], oeil[2]
    x = dz / epaisseur
    moyen = np.exp(-max(z0, 0) / epaisseur) * np.where(np.abs(x) > 1e-4, (1 - np.exp(-np.clip(x, -20, 60))) / np.where(np.abs(x) > 1e-4, x, 1), 1)
    tau = d * (pres + sol * moyen)
    a = (1 - np.exp(-tau))[..., None]
    t = np.broadcast_to(np.asarray(teinte, np.float32), couleur.shape).copy()
    if vers is not None:
        c = np.clip((v / np.maximum(d, 1e-6)[..., None]) @ np.asarray(vers), 0, 1)[..., None] ** 4
        t = t * (1 - .75 * c) + np.asarray(chaud, np.float32) * 1.25 * .75 * c
    if vue is None:
        return np.where(touche[..., None], couleur * (1 - a) + t * a, couleur)
    r = rayons(oeil, *vue, couleur.shape[:2])                            # le ciel se fond dans la même brume au ras de l'horizon
    b = np.exp(-np.maximum(np.degrees(np.arcsin(r[..., 2])), 0) / horizon)[..., None]
    fond = np.asarray(teinte, np.float32) * np.ones_like(couleur)
    if vers is not None:
        c = np.clip(r @ np.asarray(vers), 0, 1)[..., None] ** 4
        fond = fond * (1 - .75 * c) + np.asarray(chaud, np.float32) * 1.25 * .75 * c
    return np.where(touche[..., None], couleur * (1 - a) + t * a, couleur * (1 - b) + fond * b)


def developper(couleur, exposition=0.0, chaleur=0.0, contraste=1.0):
    """Courbe filmique (approximation d'ACES de Narkowicz), puis sRGB en octets."""
    c = np.maximum(couleur, 0) * 2.0 ** exposition
    c = c * np.array((1 + chaleur, 1.0, 1 - chaleur))
    c = np.clip(c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14), 0, 1)
    c = np.clip(.18 * (c / .18) ** contraste, 0, 1)
    return (np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)
