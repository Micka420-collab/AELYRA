# SPDX-License-Identifier: GPL-3.0-or-later
"""Monte en Blender tout ou partie d'un donjon assemblé : mêmes maillages, mêmes matières, mêmes lumières que la livraison."""
from __future__ import annotations

import numpy as np

from . import rendu as B
from .ambiances import ambiance

PLAFONDS = ("voute_", "nervure_", "clef", "arc_couloir", "suspension", "_fuseau_", "_oculus", "tympan", "voute_percee", "puits_echelle", "paroi_haute", "chaines_pendantes", "jour_", "roche_")
PROFILS = {"faible": 0, "moyen": 1, "eleve": 2, "ultra": 3}


def voisins(D, lieu, pas=1):
    """Le lieu et ceux qu'une ouverture relie à lui, jusqu'à `pas` ouvertures."""
    liens = {}
    for l in D.plan.liens:
        if l.chemin:
            c = f"c{l.id}"
            for p in (l.a, l.b):
                liens.setdefault(c, set()).add(f"p{p}")
                liens.setdefault(f"p{p}", set()).add(c)
    vus, bord = {lieu}, {lieu}
    for _ in range(pas):
        bord = {v for b in bord for v in liens.get(b, ())} - vus
        vus |= bord
    return vus


def niveau(d, taille=1.0):
    """Niveau de détail d'un module vu à `d` mètres, pour les images : près = tout."""
    return 0 if d < 16 else 1 if d < 34 else 2 if d < 70 else 3


def pose_lieux(D, lieux, dossier, oeil=None, sauf=(), profil="ultra", detail=None, lumieres=True, roles=None, coupe=None, sans_ombre=False):
    """Pose les instances des lieux demandés. `roles` : {rôle: matrice} pour montrer une porte ouverte ou un levier baissé."""
    import bpy
    cache, n = {}, 0
    B.LIGNE_EAU = D.ligne_eau
    absents = {x.id for x in D.mobiles if x.course.get("avant") is False} - set(roles or ())      # ce que le jeu ne montre qu'après
    for q in D.poses:
        if q.lieu not in lieux or any(s in q.module for s in sauf) or q.role in absents:
            continue
        m = q.m
        if roles and q.role in roles:
            if roles[q.role] is None:
                continue
            m = m @ roles[q.role]
        d = detail if detail is not None else niveau(np.linalg.norm(m[:3, 3] - oeil)) if oeil is not None else 1
        cle = (q.module, d)
        if cle not in cache:
            ma = D.modules[q.module].maille(d)
            if coupe:
                ma = coupe(q.module, ma)
            cache[cle] = B.en_blender(f"{q.module}_{d}", ma, dossier) if ma is not None and ma.triangles else None
        if cache[cle] is None:
            continue
        o = B.objet(q.module, cache[cle], m, *q.vie[:3], seve_=q.vie[3])
        if q.module.startswith("jour_"):                     # le ciel éclaire la vue, pas la pièce : son projecteur passe au travers
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        n += 1
    k = 0
    if lumieres:
        for l in D.lumieres:
            if l.lieu in lieux and l.priorite <= PROFILS[profil]:
                o = B.lampe(l.genre, l.p, l.watts, l.couleur, l.rayon, l.vers, l.angle, l.fondu, l.appoint, l.reflet)
                k += 1
    tris = sum(len(o.data.polygons) for o in bpy.context.scene.objects if o.type == "MESH")
    return dict(instances=n, lumieres=k, triangles=tris, modules=len(cache))


def atmosphere(D, centre, taille, densite=None, fond=None):
    a = ambiance(D.plan.theme)
    B.ciel(a.fond if fond is None else fond, 1.0)
    if densite != 0:
        B.brume(centre, taille, a.densite if densite is None else densite, a.brume)


def crepuscule(soleil=(-0.93, 0.30, 0.235), force=1.0):
    """Le ciel de l'image d'Oréa : or et rose à l'horizon, bleu-vert en haut, des nuages longs, un soleil bas derrière la brume."""
    import bpy
    from mathutils import Vector
    w = bpy.data.worlds.new("crepuscule")
    bpy.context.scene.world = w
    w.use_nodes = True
    g = w.node_tree
    N, L = lambda t: g.nodes.new("ShaderNode" + t), g.links.new

    def rampe(entree, points):
        x = N("ValToRGB"); L(entree, x.inputs[0])
        e = x.color_ramp.elements
        e[0].position, e[0].color = points[0][0], (*points[0][1], 1)
        e[1].position, e[1].color = points[-1][0], (*points[-1][1], 1)
        for p, c in points[1:-1]:
            e.new(p).color = (*c, 1)
        return x.outputs[0]

    def calc(op, a, b):
        x = N("Math"); x.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                L(v, x.inputs[i])
        return x.outputs[0]

    def mele(t, a, b, mode="MIX"):
        x = N("Mix"); x.data_type, x.blend_type, x.clamp_factor = "RGBA", mode, True
        L(t, x.inputs["Factor"])
        for i, v in ((6, a), (7, b)):
            if isinstance(v, tuple):
                x.inputs[i].default_value = (*v, 1)
            else:
                L(v, x.inputs[i])
        return x.outputs[2]
    tc, sep = N("TexCoord"), N("SeparateXYZ")
    L(tc.outputs["Generated"], sep.inputs[0])
    z = sep.outputs[2]
    ciel = rampe(calc("ADD", calc("MULTIPLY", z, 1.0), 0.05), [(0.0, (0.16, 0.095, 0.085)), (0.05, (0.92, 0.40, 0.19)), (0.13, (0.80, 0.33, 0.235)), (0.27, (0.36, 0.235, 0.27)), (0.48, (0.105, 0.150, 0.200)), (1.0, (0.022, 0.060, 0.095))])
    # nuages : le bruit lu sur un plafond plat, étiré le long de l'horizon
    div = calc("MAXIMUM", calc("ADD", z, 0.09), 0.02)
    cc = N("CombineXYZ"); L(calc("DIVIDE", sep.outputs[0], div), cc.inputs[0]); L(calc("MULTIPLY", calc("DIVIDE", sep.outputs[1], div), 2.6), cc.inputs[1])
    no = N("TexNoise"); L(cc.outputs[0], no.inputs["Vector"])
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value, no.inputs["Roughness"].default_value = 0.55, 9.0, 0.58
    d = np.asarray(soleil, float) / np.linalg.norm(soleil)
    dot = N("VectorMath"); dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = tuple(d)
    L(tc.outputs["Generated"], dot.inputs[0])
    pres = rampe(dot.outputs["Value"], [(0.0, (0, 0, 0)), (0.55, (0.06,) * 3), (0.90, (0.38,) * 3), (1.0, (1.0,) * 3)])
    voile = rampe(no.outputs[0], [(0.0, (0, 0, 0)), (0.50, (0, 0, 0)), (0.66, (0.85,) * 3), (1.0, (1.0,) * 3)])
    haut = rampe(z, [(0.0, (1, 1, 1)), (0.55, (0.55,) * 3), (1.0, (0.3,) * 3)])
    nuage = mele(pres, (0.40, 0.19, 0.185), (1.55, 0.66, 0.27))
    c = mele(calc("MULTIPLY", voile, haut), ciel, nuage)
    c = mele(pres, c, mele(pres, c, (1.60, 0.78, 0.34), "ADD"))
    fond = g.nodes["Background"]
    L(c, fond.inputs[0])
    fond.inputs[1].default_value = force
    l = bpy.data.lights.new("soleil", "SUN"); l.energy, l.color, l.angle, l.specular_factor = 7.5 * force, (1.0, 0.60, 0.33), 0.03, 0.35
    o = bpy.data.objects.new("soleil", l); o.rotation_euler = Vector(tuple(d)).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def souffle(couleur, bas, haut, r0, r1, densite=0.5):
    """La brume qui monte d'un puits : un cône de volume, dense en bas, vide en haut. Dans Unreal : un volume de brouillard local."""
    import bpy
    me = bpy.data.meshes.new("souffle")
    a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    p = np.concatenate([np.column_stack([r * np.cos(a), r * np.sin(a), np.full(32, z)]) for r, z in ((r0, bas), (r1, haut))])
    j, k = np.arange(32), np.roll(np.arange(32), -1)
    me.from_pydata(p.tolist(), [], [(int(x), int(y), int(y) + 32, int(x) + 32) for x, y in zip(j, k)] + [tuple(range(31, -1, -1)), tuple(range(32, 64))])
    N = B.Noeuds("M_Souffle")
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    s = N.g.nodes.new("ShaderNodeSeparateXYZ"); N.met(s.inputs[0], geo.outputs["Position"])
    t = N.calc("DIVIDE", N.moins(s.outputs[2], bas), haut - bas)
    ra = N.calc("SQRT", N.plus(N.fois(s.outputs[0], s.outputs[0]), N.fois(s.outputs[1], s.outputs[1])))
    bord = N.lisse(N.calc("DIVIDE", ra, N.mixf(t, r0, r1)), 1.0, 0.25)
    no = N.n("TexNoise", geo.outputs["Position"]); no.node.inputs["Scale"].default_value = 0.9
    dens = N.fois(N.fois(N.fois(bord, N.lisse(t, 1.0, 0.0)), N.lisse(no, 0.30, 0.70)), densite)
    v = N.g.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value, v.inputs["Emission Color"].default_value = (*couleur, 1), (*couleur, 1)
    N.met(v.inputs["Density"], dens); N.met(v.inputs["Emission Strength"], N.fois(dens, 0.55))
    s2 = N.g.nodes.new("ShaderNodeOutputMaterial"); N.g.links.new(v.outputs[0], s2.inputs["Volume"])
    me.materials.append(N.m)
    o = bpy.data.objects.new("souffle", me)
    bpy.context.scene.collection.objects.link(o)


def quai(dossier, rayon=26.0):
    """Un bout de quai et de mer pour poser l'entrée : décor d'image, rien de tout cela n'est livré."""
    from .formes import SOL, Maille, alea, appareil, balayage, bloc, boite, pose
    m, r = Maille(), alea("quai_image")
    for p in appareil(2 * rayon, 22.0, 5, assises=(1.05, 1.75), longueurs=(1.6, 3.4)):
        q = p + (0, -12.0)
        if np.linalg.norm(q.mean(0)) > 4.2:
            bloc(m, q, SOL, r.uniform(-0.012, 0.004), "Calcaire", r, d=0 if np.linalg.norm(q.mean(0)) < 14 else 1, joint=0.010, biseau=0.030, fond=-0.10, penche=0.002, ton=r.uniform(0.50, 0.95))
    boite(m, (2 * rayon, 0.9, 1.6), "Calcaire", o=(0, 10.3, -0.55), biseau=0.05, d=0, r=r)
    B.objet("quai", B.en_blender("quai", m, dossier), pose(), 0.10, 0.34, 0.0, 1.0)
    fond = Maille()
    fond.ajoute([(-rayon, -14, -0.10), (rayon, -14, -0.10), (rayon, 10.6, -0.10), (-rayon, 10.6, -0.10)], [(0, 1, 2), (0, 2, 3)], [(0, 0), (9, 0), (9, 9), (0, 9)], "Strate", n=np.tile((0, 0, 1.0), (4, 1)), c=np.tile((0.1, 1.0, 0, 0), (4, 1)))
    B.objet("quai_fond", B.en_blender("quai_fond", fond, dossier), pose(), 0.2, 0.2, 0.0, 1.0)
    mer = Maille()
    mer.ajoute([(-900, 10, -2.4), (900, 10, -2.4), (900, 1800, -2.4), (-900, 1800, -2.4)], [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], "Eau", n=np.tile((0, 0, 1.0), (4, 1)), c=np.zeros((4, 4)))
    B.objet("mer", B.en_blender("mer", mer, dossier), pose(), 0, 0, 0, 0.25)
