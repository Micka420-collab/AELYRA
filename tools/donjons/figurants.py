# SPDX-License-Identifier: GPL-3.0-or-later
"""Gardes de cendre pour donner l'échelle dans les images. Leurs FBX portent le squelette d'Epic : ils restent hors du dépôt
et se lisent ici depuis le dossier privé du projet, sans rien en copier."""
from __future__ import annotations

from pathlib import Path

import numpy as np

TENUES = {"": ("SK_GardeCendre", None, 0.0, 1.0), "estran": ("SK_GardeCendre", (0.42, 0.030, 0.020), 0.86, 1.0),
          "capitaine": ("SK_GardeCendre_Capitaine", (0.030, 0.060, 0.150), 0.80, 1.0), "pale": ("SK_GardeCendre", None, 0.0, 0.12)}


def garde(dossier, tenue="", animation=None, instant=0.25, detail=1, braise=7.0):
    """Maillage figé, en mètres, debout à l'origine, tourné vers -Y."""
    import bpy
    from personnages.rendu import materiau
    d = Path(dossier)
    base, teinte, force, vif = TENUES[tenue]
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(d / f"{base}_LOD{detail}.fbx"))
    neufs = [o for o in bpy.data.objects if o not in avant]
    arm = next(o for o in neufs if o.type == "ARMATURE")
    if animation:
        vus = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(animation))
        joue = [o for o in bpy.data.objects if o not in vus]
        source = next(o for o in joue if o.type == "ARMATURE")
        a, b = source.animation_data.action.frame_range
        bpy.context.scene.frame_set(int(a + instant * (b - a)))
        bpy.context.view_layer.update()
        poses = {o.name: o.matrix.copy() for o in source.pose.bones}
        for o in arm.pose.bones:                            # du parent vers l'enfant : la matrice posée est globale à l'armature
            if o.name in poses:
                o.matrix = poses[o.name]
                bpy.context.view_layer.update()
        neufs += joue
    g = bpy.context.evaluated_depsgraph_get()
    morceaux = []
    for o in neufs:
        if o.type != "MESH" or not any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(g), depsgraph=g)
        me.transform(o.matrix_world)
        for i, m in enumerate(me.materials):
            nom = next((k for k in ("casque", "armure", "corps") if k in (m.name if m else "").lower()), "corps")
            me.materials[i] = materiau(nom, d, teinte=teinte if nom == "casque" else None, force=force, braise=braise * vif)
        for u in me.uv_layers:
            u.name = "UV"
        morceaux.append(me)
    for o in neufs:
        bpy.data.objects.remove(o)
    return morceaux


def pose_garde(morceaux, m, echelle=1.0):
    import bpy
    from mathutils import Matrix
    r = []
    for me in morceaux:
        o = bpy.data.objects.new("garde", me)
        o.matrix_world = Matrix((np.asarray(m) @ np.diag([echelle] * 3 + [1])).tolist())
        bpy.context.scene.collection.objects.link(o)
        r.append(o)
    return r
