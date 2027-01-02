# SPDX-License-Identifier: GPL-3.0-or-later
"""Étoffes simulées avec le moteur de tissu de Blender : plis naturels, sans sculpture à la main."""
from __future__ import annotations

import numpy as np

from .organiques import oublie, vers_blender

M = 0.01  # cm -> m


def simule(v, f, epingles, obstacles, images=40, retrait=0.0, masse=0.35, tension=18.0, cisaille=6.0, pliage=0.6,
           epaisseur=0.35, qualite=6, gravite=1.0, air=1.0, propre=False, vent=None, graine_obstacle=0, frottement=8.0,
           pression=None, verifie=True):
    """Fait tomber une étoffe et renvoie ses sommets (cm).

    `epingles` : poids 0..1 (1 = point tenu). `obstacles` : liste de (v, f). `retrait` négatif = tissu trop grand,
    donc plus de plis. Toutes les longueurs d'entrée sont en centimètres.
    """
    import bpy
    sc = bpy.context.scene
    sc.gravity = (0, 0, -9.81 * gravite)
    sc.frame_start, sc.frame_end = 1, images
    objets = []
    for k, (ov, of) in enumerate(obstacles):
        o = vers_blender(f"obstacle_{k}", np.asarray(ov) * M, of)
        o.modifiers.new("c", "COLLISION")
        o.collision.thickness_outer = epaisseur * M
        o.collision.thickness_inner = 0.02
        o.collision.cloth_friction = frottement
        objets.append(o)
    o = vers_blender("etoffe", np.asarray(v) * M, f)
    g = o.vertex_groups.new(name="epingles")
    for i in np.nonzero(np.asarray(epingles) > 1e-4)[0]:
        g.add([int(i)], float(epingles[i]), "REPLACE")
    m = o.modifiers.new("tissu", "CLOTH")
    s = m.settings
    s.quality = qualite
    s.mass = masse
    s.air_damping = air
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness = cisaille
    s.bending_stiffness = pliage
    s.tension_damping = s.compression_damping = s.shear_damping = 6
    s.bending_damping = 0.6
    s.vertex_group_mass = "epingles"
    s.pin_stiffness = 1.0
    s.shrink_min = s.shrink_max = retrait
    if pression is not None:
        s.use_pressure = True
        s.uniform_pressure_force = pression
    c = m.collision_settings
    c.distance_min = epaisseur * M
    c.collision_quality = 3
    c.use_self_collision = propre
    c.self_distance_min = epaisseur * M * 0.8
    m.point_cache.frame_start, m.point_cache.frame_end = 1, images
    if vent is not None:
        bpy.ops.object.effector_add(type="WIND")
        w = bpy.context.object
        w.field.strength, w.field.flow = vent[0], 0.4
        w.field.noise = vent[2] if len(vent) > 2 else 0.0
        import mathutils
        w.rotation_euler = mathutils.Vector(vent[1]).to_track_quat("Z", "Y").to_euler()
    for i in range(1, images + 1):
        sc.frame_set(i)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    r = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", r)
    r = r.reshape(-1, 3).astype(float) / M
    ev.to_mesh_clear()
    oublie(o)
    for q in objets:
        oublie(q)
    if vent is not None:
        bpy.data.objects.remove(w, do_unlink=True)
    sc.frame_set(1)
    if verifie and (not np.isfinite(r).all() or np.abs(r - v).max() > 200):
        raise RuntimeError("la simulation du tissu a divergé")
    return r
