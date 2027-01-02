# SPDX-License-Identifier: GPL-3.0-or-later
"""Habitants et gestes en FBX pour Unreal : centimètres, Z en haut, face vers -Y, os sans rotation de repos."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .gestes import IPS, Clip, quaternion
from .habitant import Habitant
from .maille import Morceau, _composantes
from .squelette import ETOFFE, NOMS, PARENTS, RANG, quatre

MATIERES = {"etoffe": "M_Habitant_Etoffe", "peau": "M_Habitant_Peau", "poils": "M_Habitant_Poils", "yeux": "M_Habitant_Yeux",
            "garnitures": "M_Habitant_Garnitures"}


def _scene():
    import bpy
    import addon_utils
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("io_scene_fbx")
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 0.01
    sc.render.fps, sc.render.fps_base = IPS, 1.0
    return bpy, sc


def _armature(bpy, sc, repos):
    from mathutils import Matrix
    ad = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", ad)                 # Unreal n'en fait pas un os de plus
    sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for i, n in enumerate(NOMS):
        e = ad.edit_bones.new(n)
        e.head, e.tail = (0, 0, 0), (0, 3, 0)
        m = np.eye(4)
        m[:3, 3] = repos[i]
        e.matrix = Matrix(m.tolist())
        if PARENTS[i] >= 0:
            e.parent = ad.edit_bones[NOMS[PARENTS[i]]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def _exporte(bpy, chemin, **k):
    o = dict(filepath=str(chemin), use_selection=False, object_types={"ARMATURE", "MESH"}, global_scale=1.0, apply_unit_scale=True,
             apply_scale_options="FBX_SCALE_NONE", axis_forward="Y", axis_up="Z", bake_space_transform=False, use_mesh_modifiers=False,
             mesh_smooth_type="FACE", use_tspace=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
             use_armature_deform_only=False, bake_anim=False, path_mode="STRIP", embed_textures=False, colors_type="LINEAR")
    o.update(k)
    bpy.ops.export_scene.fbx(**o)
    return Path(chemin)


def _ramene(uv, t):
    """Le carreau d'étoffe se répète : chaque pièce est ramenée près de zéro, où les coordonnées à seize bits du jeu sont fines."""
    il = _composantes(len(uv), t)
    n = np.maximum(np.bincount(il), 1)
    return uv - np.round(np.column_stack([np.bincount(il, uv[:, k]) / n for k in (0, 1)]))[il]


def ecrit_personne(h: Habitant, chemin, nom=None, morceaux=None, formes=True) -> Path:
    """Maillage, peau, expressions et quatre matières."""
    bpy, sc = _scene()
    arm = _armature(bpy, sc, h.carrure.repos)
    ms = morceaux or h.morceaux
    ordre = [k for k in MATIERES if k in ms and len(ms[k].t)]
    M: Morceau = ms[ordre[0]]
    matiere = np.zeros(len(M.t), np.int32)
    for j, k in enumerate(ordre[1:], 1):
        matiere = np.concatenate([matiere, np.full(len(ms[k].t), j, np.int32)])
        M = M + ms[k]
    nom = nom or f"SK_{h.id}"
    me = bpy.data.meshes.new(nom)
    me.from_pydata(M.v.tolist(), [], M.t.tolist())
    if len(me.polygons) != len(M.t):
        raise RuntimeError("Blender a modifié les triangles")
    coins = M.t.ravel()
    for c, uv in (("UVMap", M.uv), ("UVTissu", _ramene(M.uv1, M.t))):
        me.uv_layers.new(name=c).data.foreach_set("uv", uv[coins].astype(np.float32).ravel())
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", M.c[coins].astype(np.float32).ravel())
    for k in ordre:
        me.materials.append(bpy.data.materials.new(MATIERES[k]))
    me.polygons.foreach_set("material_index", matiere)
    me.polygons.foreach_set("use_smooth", np.ones(len(M.t), bool))
    n = M.n / np.maximum(np.linalg.norm(M.n, axis=1, keepdims=True), 1e-9)
    me.attributes.new("custom_normal", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", n[coins].astype(np.float32).ravel())
    o = bpy.data.objects.new(nom, me)
    sc.collection.objects.link(o)
    o.parent = arm
    o.modifiers.new("Armature", "ARMATURE").object = arm
    i, w = quatre(M.w)
    q = np.round(w * 255).astype(int)
    q[:, 0] += 255 - q.sum(1)                                   # Unreal garde huit bits par poids
    for b in np.unique(i[q > 0]):
        s, k = np.nonzero((i == b) & (q > 0))
        g = o.vertex_groups.new(name=NOMS[b])
        val = q[s, k]
        for x in np.unique(val):
            g.add(s[val == x].tolist(), float(x) / 255.0, "REPLACE")
    if formes and M.forme:
        o.shape_key_add(name="Basis", from_mix=False)
        for f, d in M.forme.items():
            if np.abs(d).max() < 0.01:
                continue
            sk = o.shape_key_add(name=f, from_mix=False)
            sk.data.foreach_set("co", (M.v + d).astype(np.float32).ravel())
    return _exporte(bpy, chemin)


def ecrit_gestes(car, clips: list[Clip], dossier, prefixe: str) -> list[Path]:
    """Un fichier par geste : squelette seul, toutes les images posées."""
    sortie = []
    repos = car.repos
    for c in clips:
        bpy, sc = _scene()
        arm = _armature(bpy, sc, repos)
        R = np.concatenate([c.rot, c.rot[:1]]) if c.boucle else c.rot       # la dernière image d'une boucle est la première
        b = np.concatenate([c.bassin, c.bassin[:1]]) if c.boucle else c.bassin
        F = len(R)
        sc.frame_start, sc.frame_end = 0, F - 1
        arm.animation_data_create()
        act = bpy.data.actions.new(c.nom)
        arm.animation_data.action = act
        im = np.arange(F, dtype=float)

        def courbe(chemin_, k, val):
            fc = act.fcurve_ensure_for_datablock(arm, chemin_, index=k)
            fc.keyframe_points.add(F)
            fc.keyframe_points.foreach_set("co", np.column_stack([im, val]).astype(np.float32).ravel())
            fc.keyframe_points.foreach_set("interpolation", np.ones(F, np.int32))           # linéaire
            fc.update()

        for i, n in enumerate(NOMS):
            arm.pose.bones[n].rotation_mode = "QUATERNION"
            p = PARENTS[i]
            l = R[:, i] if p < 0 else np.einsum("fji,fjk->fik", R[:, p], R[:, i])
            q = quaternion(l)
            s = np.cumprod(np.concatenate([[1.0], np.where((q[1:] * q[:-1]).sum(1) < 0, -1.0, 1.0)]))
            q = q * s[:, None]
            for k, j in ((0, 3), (1, 0), (2, 1), (3, 2)):
                courbe(f'pose.bones["{n}"].rotation_quaternion', k, q[:, j])
        for k in range(3):
            courbe('pose.bones["pelvis"].location', k, b[:, k] - repos[RANG["pelvis"], k])
        if c.etoffe is not None:                                # l'étoffe glisse : ses os ont aussi une place, mesurée depuis leur parent
            E = np.concatenate([c.etoffe, c.etoffe[:1]]) if c.boucle else c.etoffe
            place = {RANG["pelvis"]: b, **{i: E[:, j] for j, i in enumerate(ETOFFE)}}
            for i in ETOFFE:
                p = PARENTS[i]
                l = np.einsum("fji,fj->fi", R[:, p], place[i] - place[p]) - (repos[i] - repos[p])
                for k in range(3):
                    courbe(f'pose.bones["{NOMS[i]}"].location', k, l[:, k])
        sortie.append(_exporte(bpy, Path(dossier) / f"{prefixe}{c.nom}.fbx", object_types={"ARMATURE"}, bake_anim=True, bake_anim_use_all_bones=True,
                               bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0,
                               bake_anim_simplify_factor=0.0))
    return sortie
