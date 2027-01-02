# SPDX-License-Identifier: GPL-3.0-or-later
"""Relève une fois pour toutes le décor d'un film : une image par lumière, les flaques, la sonde de reflets, les couleurs.

Le décor ne bouge pas : Cycles le calcule une seule fois, sans la bête. `film.py` pose ensuite la bête dedans, image par
image, avec les mêmes lumières et la même caméra. Garder une image par lampe permet d'enlever du sol exactement la lumière
que la bête lui cache.
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np

from personnages.rendu import neuf

FACES = {"x": ((0, -1, 0), (0, 0, 1)), "-x": ((0, 1, 0), (0, 0, 1)), "y": ((1, 0, 0), (0, 0, 1)), "-y": ((-1, 0, 0), (0, 0, 1)),
         "z": ((1, 0, 0), (0, -1, 0)), "-z": ((1, 0, 0), (0, 1, 0))}                              # droite et haut de chaque face
NOEUDS = 49                                              # finesse de la table des couleurs
ECART = (-12.0, 6.0)                                     # lumière la plus faible et la plus forte de la table, en puissances de deux


def _reglages(taille, echantillons):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, True, True, 0.03
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 4, 2, 3
    c.sample_clamp_indirect = 4.0
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = taille[0], taille[1], 100
    im = sc.render.image_settings
    im.file_format, im.color_mode, im.color_depth, im.exr_codec = "OPEN_EXR", "RGB", "32", "ZIP"
    return sc


def _tire(sc, dossier) -> np.ndarray:
    """Rend la scène et rend l'image en lumière brute, première ligne en haut."""
    import bpy
    chemin = str(Path(dossier) / "plaque.exr")
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(chemin, check_existing=False)
    l, h = i.size
    p = np.empty(l * h * i.channels, np.float32)
    i.pixels.foreach_get(p)
    r = p.reshape(h, l, i.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(i)
    return r


def couleurs(exposition=0.0) -> np.ndarray:
    """Table lumière -> écran, la même que celle des images fixes (AgX), lue dans Blender au lieu d'être recopiée."""
    import bpy
    sc = bpy.context.scene
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.view_settings.exposure = exposition
    n = NOEUDS
    x = 2.0 ** np.linspace(*ECART, n)
    x[0] = 0
    r, v, b = np.meshgrid(x, x, x, indexing="ij")
    p = np.stack([r, v, b, np.ones_like(r)], -1).reshape(n * n, n, 4).astype(np.float32)
    i = bpy.data.images.new("table", n, n * n, float_buffer=True, alpha=False)
    i.colorspace_settings.name = "Linear Rec.709"
    i.pixels.foreach_set(p.ravel())
    with tempfile.TemporaryDirectory() as d:
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode, sc.render.image_settings.color_depth = "PNG", "RGB", "16"
        i.save_render(f"{d}/t.png", scene=sc)
        import cv2
        t = cv2.imread(f"{d}/t.png", cv2.IMREAD_UNCHANGED)[::-1, :, ::-1].astype(np.float32) / 65535
    bpy.data.images.remove(i)
    return t.reshape(n, n, n, 3)


def releve(chemin, taille=(1280, 720), centre=(0.0, 0.0, 0.4), echantillons=48, exposition=0.0, sol="sol") -> dict:
    """Tout ce qu'il faut à `film.py`, dans un fichier .npz. La scène en cours a son décor, ses lampes et sa caméra, sans bête."""
    import bpy
    from mathutils import Matrix, Vector
    r = {"table": couleurs(exposition), "taille": np.array(taille)}
    sc = _reglages(taille, echantillons)
    bpy.context.view_layer.update()                      # sans cela, une caméra tout juste posée est encore à l'origine
    cam = sc.camera
    m = np.array(cam.matrix_world)
    r["cam_base"] = np.stack([m[:3, 0], m[:3, 1], -m[:3, 2]])
    r["cam_oeil"] = m[:3, 3] * 100
    r["cam_focale"] = np.array(cam.data.lens / cam.data.sensor_width * max(taille))
    lampes = [o for o in sc.objects if o.type == "LIGHT"]
    l_ = {k: [] for k in ("genre", "ou", "vers", "eclat", "large")}
    for o in lampes:
        d, w = o.data, np.array(o.matrix_world)
        soleil = d.type == "SUN"
        l_["genre"].append(0 if soleil else 1)
        l_["ou"].append(w[:3, 3] * 100)
        l_["vers"].append(-w[:3, 2] / np.linalg.norm(w[:3, 2]))
        # éclairement : le soleil en W/m² ; une surface de puissance P donne P/(pi d²) dans son axe, avec d en centimètres ici
        l_["eclat"].append(np.array(d.color) * d.energy * (1.0 if soleil else 1e4 / math.pi))
        l_["large"].append(math.degrees(d.angle) if soleil else 100 * d.size)
        o.visible_camera = False
    r.update({f"lampe_{k}": np.array(v, float) for k, v in l_.items()})
    fond = sc.world.node_tree.nodes["Background"]
    force = fond.inputs[1].default_value
    with tempfile.TemporaryDirectory() as d:
        plaques = []
        lueurs = [(n.inputs["Emission Strength"], n.inputs["Emission Strength"].default_value)
                  for ma in bpy.data.materials if ma.use_nodes for n in ma.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
        for k in range(-1, len(lampes)):
            for i, x in lueurs:                          # ce qui luit tout seul ne compte qu'une fois
                i.default_value = x if k < 0 else 0.0
            for j, o in enumerate(lampes):
                o.hide_render = j != k
            fond.inputs[1].default_value = force if k < 0 else 0.0
            plaques.append(_tire(sc, d))
        r["plaques"] = np.stack(plaques).astype(np.float16)
        for i, x in lueurs:
            i.default_value = x
        # la sonde : ce que la bête voit autour d'elle, sans les lampes, déjà comptées une par une
        for o in lampes:
            o.hide_render, o.visible_glossy = False, False
        fond.inputs[1].default_value = force
        c = bpy.data.cameras.new("sonde")
        c.sensor_width, c.lens = 32, 16
        so = bpy.data.objects.new("sonde", c)
        sc.collection.objects.link(so)
        sc.camera = so
        sc.render.resolution_x = sc.render.resolution_y = 48
        sonde = []
        for dr, ht in FACES.values():
            x, y = Vector(dr), Vector(ht)
            so.matrix_world = Matrix.Translation(centre) @ Matrix((x, y, x.cross(y))).transposed().to_4x4()
            sonde.append(_tire(sc, d))
        r["sonde"] = np.stack(sonde)
        # où est le sol, et combien il est lisse : rugosité dans le rouge, présence dans le vert
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = taille
        sc.cycles.samples, sc.cycles.use_denoising = 12, False
        fond.inputs[1].default_value = 0.0
        for o in lampes:
            o.hide_render = True
        msol = bpy.data.objects[sol].data.materials[0]
        for ma in bpy.data.materials:
            if not ma.use_nodes:
                continue
            g = ma.node_tree
            s = next((n for n in g.nodes if n.type == "OUTPUT_MATERIAL"), None)
            e = g.nodes.new("ShaderNodeEmission")
            if ma == msol:
                b = next(n for n in g.nodes if n.type == "BSDF_PRINCIPLED")
                k = g.nodes.new("ShaderNodeCombineColor")
                src = b.inputs["Roughness"]
                if src.is_linked:
                    g.links.new(src.links[0].from_socket, k.inputs[0])
                else:
                    k.inputs[0].default_value = src.default_value
                k.inputs[1].default_value, k.inputs[2].default_value = 1.0, 0.0
                g.links.new(k.outputs[0], e.inputs[0])
            else:
                e.inputs[0].default_value = (0, 0, 0, 1)
            g.links.new(e.outputs[0], s.inputs[0])
        r["sol"] = _tire(sc, d)[..., :2].astype(np.float16)
    np.savez(chemin, **r)
    return r


__all__ = ["releve", "couleurs", "neuf", "FACES", "NOEUDS", "ECART"]
