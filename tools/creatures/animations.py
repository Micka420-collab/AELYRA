# SPDX-License-Identifier: GPL-3.0-or-later
"""Écrit chaque geste en FBX, squelette seul, puis relit le fichier octet par octet et compare chaque os à chaque image.

Mêmes axes et même unité que les maillages (`personnages.fichier`) : centimètres, Z en haut, retournés par Unreal à
l'import. Un geste par fichier. Une boucle y répète sa première image à la fin, parce qu'Unreal compte la durée entre la
première et la dernière clé ; tout le reste garde exactement ses images.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from personnages.fichier import _blender, _enfants, _euler, _proprietes, _un

TICKS = 46186158000                                      # un temps FBX (version 7), par seconde
MODES = {30: 6, 60: 3}                                   # numéro du mode de temps FBX pour chaque cadence permise
CANAUX = (b"Lcl Translation", b"Lcl Rotation", b"Lcl Scaling")
SAUT = 170.0                                             # degrés : au-delà, un angle a fait le tour, et l'os tournoierait entre deux images


def images(g) -> list[dict]:
    """Les poses à écrire : une boucle se referme sur sa première image."""
    return g.poses + [g.poses[0]] if g.boucle else list(g.poses)


def _inverse(m) -> np.ndarray:
    """Inverse de places 4x4 sans échelle, exact et bien plus rapide que la formule générale."""
    r = np.zeros_like(m)
    r[..., :3, :3] = np.swapaxes(m[..., :3, :3], -1, -2)
    r[..., :3, 3] = -np.einsum("...ij,...j->...i", r[..., :3, :3], m[..., :3, 3])
    r[..., 3, 3] = 1
    return r


def quaternions(r) -> np.ndarray:
    """(w, x, y, z) de rotations empilées, sans saut de signe d'une image à l'autre."""
    r = np.asarray(r, float)
    a, b, c = r[:, 0, 0], r[:, 1, 1], r[:, 2, 2]
    # quatre écritures possibles : on garde, image par image, celle dont le diviseur est le plus grand
    d = np.stack([1 + a + b + c, 1 + a - b - c, 1 - a + b - c, 1 - a - b + c], 1)
    k = d.argmax(1)
    x, y, z = r[:, 2, 1] - r[:, 1, 2], r[:, 0, 2] - r[:, 2, 0], r[:, 1, 0] - r[:, 0, 1]
    xy, xz, yz = r[:, 0, 1] + r[:, 1, 0], r[:, 0, 2] + r[:, 2, 0], r[:, 1, 2] + r[:, 2, 1]
    q = np.stack([np.stack([d[:, 0], x, y, z], 1), np.stack([x, d[:, 1], xy, xz], 1), np.stack([y, xy, d[:, 2], yz], 1), np.stack([z, xz, yz, d[:, 3]], 1)], 1)
    q = q[np.arange(len(r)), k]
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    s = np.where((q[1:] * q[:-1]).sum(1) < 0, -1.0, 1.0)
    q[1:] *= np.cumprod(s)[:, None]
    return q


def _armature(bpy, sq):
    from mathutils import Matrix
    ad = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n in sq.noms:
        e = ad.edit_bones.new(n)
        e.head, e.tail = (0, 0, 0), (0, 5, 0)
        e.matrix = Matrix(sq.matrice(n).tolist())
        if sq.os[n].parent is not None:
            e.parent = ad.edit_bones[sq.os[n].parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def ecrit_anim(g, sq, chemin: str | Path) -> Path:
    if g.cadence not in MODES:
        raise ValueError(f"{g.nom} : {g.cadence} images par seconde, le jeu n'en lit que {' ou '.join(map(str, MODES))}")
    bpy = _blender()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _blender()                                           # la remise à neuf désactive les modules
    sc = bpy.context.scene
    sc.name = g.nom                                      # le fichier porte le nom de la scène comme nom d'animation
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 0.01
    l = images(g)
    sc.render.fps, sc.render.fps_base, sc.frame_start, sc.frame_end = g.cadence, 1.0, 0, len(l) - 1
    arm = _armature(bpy, sq)
    # chaque os part de sa place au repos sur son parent : Blender ne veut que l'écart
    monde = {n: np.stack([np.asarray(p[n], float) for p in l]) for n in sq.noms}
    act = bpy.data.actions.new(g.nom)
    prise = act.slots.new(id_type="OBJECT", name="Armature")
    couche = act.layers.new("Geste").strips.new(type="KEYFRAME").channelbag(prise, ensure=True)
    co = np.zeros((len(l), 2), np.float32)
    co[:, 0] = np.arange(len(l))
    for n in sq.noms:
        p = sq.os[n].parent
        local = monde[n] if p is None else _inverse(monde[p]) @ monde[n]
        ecart = _inverse(sq.locale(n)) @ local
        for chemin_, valeurs in (("location", ecart[:, :3, 3]), ("rotation_quaternion", quaternions(ecart[:, :3, :3]))):
            for i, v in enumerate(valeurs.T):
                f = couche.fcurves.new(f'pose.bones["{n}"].{chemin_}', index=i)
                f.keyframe_points.add(len(l))
                co[:, 1] = v
                f.keyframe_points.foreach_set("co", co.ravel())
                f.update()
    arm.animation_data_create()
    arm.animation_data.action, arm.animation_data.action_slot = act, prise
    chemin = Path(chemin)
    bpy.ops.export_scene.fbx(
        filepath=str(chemin), use_selection=False, object_types={"ARMATURE"}, global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="Y", axis_up="Z", bake_space_transform=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
        use_armature_deform_only=False, path_mode="STRIP", bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0)
    return chemin


# ---- relecture ------------------------------------------------------------------------------------------------------------
def lit_anim(chemin: str | Path) -> dict:
    """Contenu d'un FBX d'animation, lu sans l'importateur de Blender : chaque os, chaque image, en place globale."""
    _blender()
    from io_scene_fbx import parse_fbx
    racine, version = parse_fbx.parse(str(chemin))
    objets = _un(racine, b"Objects")
    nom = lambda o: o.props[1].split(b"\x00")[0].decode()
    par = {}
    for o in objets.elems:
        par.setdefault(o.id, {})[o.props[0]] = o
    modeles, courbes, noeuds = (par.get(k, {}) for k in (b"Model", b"AnimationCurve", b"AnimationCurveNode"))
    if par.get(b"Geometry"):
        raise ValueError("ce fichier contient un maillage, pas seulement une animation")
    piles = list(par.get(b"AnimationStack", {}).values())
    if len(piles) != 1:
        raise ValueError(f"{len(piles)} animations dans le fichier")
    parent, canal, valeurs = {}, {}, {}
    for c in _un(racine, b"Connections").elems:
        genre, a, b = c.props[:3]
        if genre == b"OO" and a in modeles and (b in modeles or b == 0):
            parent[a] = b
        elif genre == b"OP" and a in noeuds and b in modeles:
            canal[b, c.props[3]] = a
        elif genre == b"OP" and a in courbes and b in noeuds:
            valeurs[b, c.props[3]] = courbes[a]
    temps = None
    for c in courbes.values():
        t = np.array(_un(c, b"KeyTime").props[0], np.int64)
        if temps is None:
            temps = t
        elif len(t) != len(temps) or (t != temps).any():
            raise ValueError("toutes les courbes n'ont pas les mêmes instants")
    if temps is None:
        raise ValueError("aucune courbe dans le fichier")
    monde, saut = {}, [0.0]

    def suite(i, propriete, defaut):
        """Valeurs X, Y, Z d'un canal, image par image ; une courbe absente garde la valeur écrite dans son noeud."""
        p = _proprietes(modeles[i]).get(propriete.decode(), defaut)
        r = np.tile(np.asarray(p, float), (len(temps), 1))
        k = canal.get((i, propriete))
        if k is not None:
            fixes = _proprietes(noeuds[k])
            for j, axe in enumerate((b"d|X", b"d|Y", b"d|Z")):
                c = valeurs.get((k, axe))
                r[:, j] = np.array(_un(c, b"KeyValueFloat").props[0], float) if c is not None else fixes[axe.decode()][0]
            if propriete == CANAUX[1] and len(r) > 1:
                saut[0] = max(saut[0], float(np.abs(np.diff(r, axis=0)).max()))
        return r

    def globale(i):
        if i == 0:
            return np.tile(np.eye(4), (len(temps), 1, 1))
        if i not in monde:
            p = _proprietes(modeles[i])
            if any(abs(x) > 1e-9 for k in ("PreRotation", "PostRotation", "RotationPivot", "RotationOffset", "ScalingPivot", "ScalingOffset") for x in p.get(k, (0, 0, 0))):
                raise ValueError(f"{nom(modeles[i])} : pivot ou rotation annexe inattendus")
            t, r, s = (suite(i, k, d) for k, d in zip(CANAUX, ((0, 0, 0), (0, 0, 0), (1, 1, 1))))
            m = np.tile(np.eye(4), (len(temps), 1, 1))
            m[:, :3, :3] = np.stack([_euler(x) for x in r]) * s[:, None, :]
            m[:, :3, 3] = t
            monde[i] = globale(parent[i]) @ m
        return monde[i]
    pile = _proprietes(piles[0])
    r = dict(
        version=version, reglages={k: x[-1] for k, x in _proprietes(_un(racine, b"GlobalSettings")).items() if x}, nom=nom(piles[0]), instants=temps / TICKS,
        debut=pile.get("LocalStart", (0,))[0] / TICKS, fin=pile["LocalStop"][0] / TICKS,
        os={nom(o): (nom(modeles[parent[i]]) if parent[i] else None, globale(i)) for i, o in modeles.items() if o.props[2] in (b"LimbNode", b"Root")},
        noeuds={nom(o): globale(i) for i, o in modeles.items() if o.props[2] not in (b"LimbNode", b"Root")}, courbes=len(courbes), matieres=len(_enfants(objets, b"Material")))
    return dict(r, saut_deg=saut[0])


def controle_anim(chemin: str | Path, g, sq) -> dict:
    """Compare le fichier au geste. Lève une erreur au premier écart qui se verrait dans le jeu."""
    f, l, faux = lit_anim(chemin), images(g), []

    def exige(ok, texte):
        if not ok:
            faux.append(texte)
    r = f["reglages"]
    axes = tuple(r[k] for k in ("UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign"))
    exige(axes == (2, 1, 1, -1, 0, 1), f"axes {axes}")
    exige(abs(r["UnitScaleFactor"] - 1) < 1e-9, f"unité {r['UnitScaleFactor']}")
    exige(r["TimeMode"] == MODES[g.cadence], f"mode de temps {r['TimeMode']} pour {g.cadence} images par seconde")
    exige(abs(f["debut"]) < 1e-9 and abs(f["fin"] - (len(l) - 1) / g.cadence) < 1e-6, f"durée écrite de {f['debut']:.4f} à {f['fin']:.4f} s")
    exige(set(f["os"]) == set(sq.noms), f"os différents : {sorted(set(f['os']) ^ set(sq.noms))[:6]}")
    for n, m in f["noeuds"].items():
        exige(np.abs(m - np.eye(4)).max() < 1e-6, f"le noeud {n} n'est pas neutre")
    ep = er = es = 0.0
    if len(f["instants"]) != len(l):
        faux.append(f"{len(f['instants'])} images au lieu de {len(l)}")
    elif not faux:
        exige(np.abs(f["instants"] * g.cadence - np.arange(len(l))).max() < 1e-4, "une image ne tombe pas à son instant")
        for n in sq.noms:
            parent, m = f["os"][n]
            attendu = sq.os[n].parent if sq.os[n].parent is not None else "Armature"
            exige(parent == attendu, f"parent de {n} : {parent} au lieu de {attendu}")
            v = np.stack([np.asarray(p[n], float) for p in l])
            e = np.linalg.norm(m[:, :3, :3], axis=1)
            ep, es = max(ep, float(np.abs(m[:, :3, 3] - v[:, :3, 3]).max())), max(es, float(np.abs(e - 1).max()))
            er = max(er, float(np.abs(m[:, :3, :3] / e[:, None, :] - v[:, :3, :3]).max()))
        exige(ep < 0.01, f"un os s'écarte de {ep:.4f} cm")
        exige(er < 1e-3, f"un os tourne à côté, écart {er:.5f}")
        exige(es < 1e-4, f"un os change d'échelle, écart {es:.5f}")
        exige(f["saut_deg"] < SAUT, f"un angle saute de {f['saut_deg']:.0f} degrés d'une image à l'autre")
    if faux:
        raise ValueError(f"{Path(chemin).name} refusé : " + " ; ".join(faux))
    return dict(fichier=Path(chemin).name, octets=Path(chemin).stat().st_size, geste=g.nom, boucle=g.boucle, cadence=g.cadence, cles=len(l),
                duree_s=round((len(l) - 1) / g.cadence, 6), os=len(f["os"]), ecart_position_cm=round(ep, 5), ecart_rotation=round(er, 6),
                saut_deg=round(f["saut_deg"], 1))
