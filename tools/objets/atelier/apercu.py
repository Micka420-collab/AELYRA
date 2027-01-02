# SPDX-License-Identifier: GPL-3.0-or-later
"""Regarde un modèle livré comme le moteur le verra : le FBX relu par l'importateur de Blender, avec ses trois textures.

Rien n'est repris de la recette. Si le fichier, l'échelle, les emplacements ou le sens des normales sont faux, l'image le montre.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import scene as S


def _textures(nt, dossier, fiche):
    import bpy
    r = {}
    for k in ("BC", "ORM", "N"):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(Path(dossier) / fiche["textures"][k]), check_existing=True)
        n.image.alpha_mode = "CHANNEL_PACKED"
        if k != "BC":
            n.image.colorspace_settings.name = "Non-Color"
        r[k] = n
    return r


def _couture(nt, p, t, orm, eclat, fiche, dossier, n_, instant=None, fil=1.5, halo=0.35):
    """La couture au plus fort d'un battement : le métal s'assombrit sous le fil, le fil brille, un halo l'entoure.

    Le fil est tiré par couture.peint, qui fait le même calcul que la matière du moteur."""
    import bpy
    from PIL import Image
    from . import couture as Q
    n, l = nt.nodes, nt.links
    f = fiche["trempe"]
    a = np.asarray(Image.open(Path(dossier) / fiche["textures"]["Couture"]).convert("RGBA"))
    trait, autour, trou, couleur, clarte = Q.peint(a, n_, fiche["cote_px"], instant, abs(f["etendue_cm"][1] - f["etendue_cm"][0]))

    def image(nom, v):
        im = bpy.data.images.new(nom, v.shape[1], v.shape[0], alpha=True, float_buffer=True, is_data=True)
        x = np.ones((*v.shape[:2], 4), np.float32)
        x[..., :v.shape[2]] = v
        im.pixels.foreach_set(x[::-1].ravel())
        im.update()
        im.pack()
        y = n.new("ShaderNodeTexImage")
        y.image = im
        return y.outputs[0]
    lumiere = image("couture_lumiere", couleur * (clarte * (fil * trait + halo * autour))[..., None])
    part = n.new("ShaderNodeSeparateColor")
    l.new(image("couture_part", np.stack([trait, (1 - 0.6 * autour) * (1 - 0.93 * trou)], -1)), part.inputs[0])

    def fois(a, b):
        m = n.new("ShaderNodeVectorMath")
        m.operation = "SCALE"
        l.new(a, m.inputs[0]), l.new(b, m.inputs["Scale"])
        return m.outputs[0]

    def vers(entree, sortie, but):
        m = n.new("ShaderNodeMix")
        l.new(part.outputs[0], m.inputs["Factor"]), l.new(sortie, m.inputs["A"])
        m.inputs["B"].default_value = but
        l.new(m.outputs["Result"], p.inputs[entree])
    m = n.new("ShaderNodeMix")
    m.data_type = "RGBA"
    # le métal est roussi autour du fil et troué à chaque bout de point ; éteint, le fil reste un fil de soie teint
    l.new(part.outputs[0], m.inputs["Factor"]), l.new(fois(t["BC"].outputs[0], part.outputs[1]), m.inputs[6])
    l.new(image("couture_fil", 0.35 * couleur), m.inputs[7])
    l.new(m.outputs[2], p.inputs["Base Color"])
    vers("Roughness", orm.outputs[1], 0.75)
    vers("Metallic", orm.outputs[2], 0.0)
    s = n.new("ShaderNodeVectorMath")
    l.new(fois(t["BC"].outputs[0], eclat.outputs[0]), s.inputs[0]), l.new(lumiere, s.inputs[1])
    l.new(s.outputs[0], p.inputs["Emission Color"])
    for y in list(p.inputs["Emission Strength"].links):
        l.remove(y)
    p.inputs["Emission Strength"].default_value = 1.0


def matiere(emplacement, dossier, fiche, trempe=0, instant=None):
    """Équivalent Blender des trois matières maîtresses d'Unreal : Objet, Verre et Liquide. `trempe` allume la couture des armes."""
    import bpy
    m = bpy.data.materials.new(emplacement)
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    p = n["Principled BSDF"]
    t = _textures(nt, dossier, fiche)
    s = n.new("ShaderNodeSeparateColor")
    l.new(t["ORM"].outputs[0], s.inputs[0])
    v = n.new("ShaderNodeSeparateColor")
    l.new(t["N"].outputs[0], v.inputs[0])
    i = n.new("ShaderNodeMath")                      # vert DirectX remis dans le sens de Blender
    i.operation = "SUBTRACT"
    i.inputs[0].default_value = 1.0
    l.new(v.outputs[1], i.inputs[1])
    c = n.new("ShaderNodeCombineColor")
    l.new(v.outputs[0], c.inputs[0]), l.new(i.outputs[0], c.inputs[1]), l.new(v.outputs[2], c.inputs[2])
    nm = n.new("ShaderNodeNormalMap")
    l.new(c.outputs[0], nm.inputs["Color"])
    if emplacement == "Verre":
        g = n.new("ShaderNodeBsdfGlass")
        g.inputs["IOR"].default_value = 1.5
        l.new(t["BC"].outputs[0], g.inputs["Color"]), l.new(s.outputs[1], g.inputs["Roughness"]), l.new(nm.outputs[0], g.inputs["Normal"])
        l.new(g.outputs[0], n["Material Output"].inputs[0])
        return m
    l.new(t["BC"].outputs[0], p.inputs["Base Color"])
    l.new(s.outputs[1], p.inputs["Roughness"]), l.new(s.outputs[2], p.inputs["Metallic"])
    l.new(nm.outputs[0], p.inputs["Normal"])
    e, k = n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
    e.operation, k.operation = "POWER", "MULTIPLY"
    e.inputs[1].default_value, k.inputs[1].default_value = fiche["eclat"]["courbe"], fiche["eclat"]["maximum"]
    l.new(t["BC"].outputs[1], e.inputs[0]), l.new(e.outputs[0], k.inputs[0])
    l.new(t["BC"].outputs[0], p.inputs["Emission Color"]), l.new(k.outputs[0], p.inputs["Emission Strength"])
    if trempe and "trempe" in fiche:
        _couture(nt, p, t, s, k, fiche, dossier, trempe, instant)
    if emplacement == "Liquide":
        p.inputs["Subsurface Weight"].default_value, p.inputs["Subsurface Scale"].default_value = 0.6, 0.6
        p.inputs["Roughness"].default_value = 0.05
    return m


class _Forme:
    def __init__(s, v):
        s.m = type("m", (), dict(v=v))


class _Cadre:
    def __init__(s, v):
        s.pieces = [_Forme(v)]


def charge(dossier, R=None, trempe=0, instant=None):
    """Importe tous les maillages de la fiche. Renvoie (fiche, sommets dans la scène, objets)."""
    import addon_utils
    import bpy
    dossier = Path(dossier)
    fiche = json.loads((dossier / f"{dossier.name}.json").read_text("utf-8"))
    addon_utils.enable("io_scene_fbx")
    bpy.context.scene.unit_settings.system, bpy.context.scene.unit_settings.scale_length = "METRIC", 0.01
    R = np.eye(3) if R is None else np.asarray(R)
    from mathutils import Matrix
    mats, tout, objets = {}, [], []
    for x in fiche["maillages"]:
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(dossier / x["fichier"]), use_custom_normals=True)
        for o in [o for o in bpy.data.objects if o not in avant and o.type == "MESH"]:
            for f in o.material_slots:
                e = f.material.name.split(".")[0]
                if e not in mats:
                    mats[e] = matiere(e, dossier, fiche, trempe, instant)
                f.material = mats[e]
            c = np.array(x.get("mouvement", {}).get("centre", (0, 0, 0)), float)
            o.matrix_world = Matrix.LocRotScale(None, Matrix(R.tolist()), None) @ Matrix.Translation(c.tolist()) @ o.matrix_world
            bpy.context.view_layer.update()
            v = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", v)
            w = np.array(o.matrix_world)
            tout.append(v.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3])
            objets.append(o)
    return fiche, np.concatenate(tout), objets


def rend(dossier, sortie, taille=512, echantillons=24, az=-72, el=8, zoom=1.0, vise=None, fils=0, part=0.93, R=None, exposition=0.0, force=1.0, carte=0.42, lueurs=None, trempe=0, instant=None):
    """Image du modèle livré, sous la même lumière que les icônes."""
    S.neuf()
    fiche, v, _ = charge(dossier, R, trempe, instant)
    c, r = S.cadre(_Cadre(v), az, el, part=part)
    S.monde()
    S.eclaire(c, r, az, force)
    S.carte(c, r, az, el, carte)
    S.camera(c, r / zoom, az, el, vise=vise)
    S.regle_cycles(echantillons, (taille, taille), fils=fils)
    S.tire(sortie, exposition, lueurs=lueurs)
    return fiche, v.min(0), v.max(0)
