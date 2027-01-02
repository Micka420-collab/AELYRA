# SPDX-License-Identifier: GPL-3.0-or-later
"""Doublures des images d'atelier : sol, eau, façade et ville au loin. Elles ne sont pas livrées au jeu.

Le terrain, l'architecture et la mer appartiennent à d'autres lots ; ici, elles servent seulement à montrer les objets à leur place.
"""
from __future__ import annotations

import math

import numpy as np

from .. import rendu as R
from ..catalogue import _PLANCHES  # noqa: F401  (les planches sont partagées avec le catalogue)
from ..formes import Maille, joint
from ..pieces import Artisan


def matiere(nom, couleur, rug=0.6, metal=0.0, lueur=0.0, grain=None):
    import bpy
    m = bpy.data.materials.get(nom)
    if m:
        return m
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = (*couleur, 1), rug, metal
    if lueur:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*couleur, 1), lueur
    if grain:
        g = m.node_tree
        n, r, c = g.nodes.new("ShaderNodeTexNoise"), g.nodes.new("ShaderNodeValToRGB"), g.nodes.new("ShaderNodeTexCoord")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = grain, 6
        g.links.new(c.outputs["Object"], n.inputs["Vector"]); g.links.new(n.outputs[0], r.inputs[0]); g.links.new(r.outputs[0], b.inputs["Base Color"])
        e = r.color_ramp.elements
        e[0].position, e[0].color, e[1].position, e[1].color = 0.3, (*(0.55 * q for q in couleur), 1), 0.72, (*(min(1, 1.35 * q) for q in couleur), 1)
    return m


def maille(nom, v, f, mat, lisse=True):
    import bpy
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(map(float, q)) for q in v], [], [tuple(map(int, q)) for q in f])
    me.polygons.foreach_set("use_smooth", [lisse] * len(me.polygons))
    me.materials.append(mat)
    me.update()
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def eau(z, taille=400, couleur=(0.010, 0.030, 0.034), force=1.0):
    """Mer calme : une surface sombre, des rides à trois échelles."""
    o = maille("eau", [(-taille, -taille, z), (taille, -taille, z), (taille, taille, z), (-taille, taille, z)], [(0, 1, 2, 3)], matiere("eau", couleur, 0.055))
    g = o.data.materials[0].node_tree
    b = g.nodes["Principled BSDF"]
    b.inputs["IOR"].default_value = 1.33
    c = g.nodes.new("ShaderNodeTexCoord")
    prec = None
    for ech, d in ((0.35, 0.060), (1.7, 0.022), (7.0, 0.0050)):
        k = g.nodes.new("ShaderNodeMapping")
        k.inputs["Scale"].default_value = (1.0, 1.9, 1.0)
        n, p = g.nodes.new("ShaderNodeTexNoise"), g.nodes.new("ShaderNodeBump")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = ech, 3, 0.6
        p.inputs["Distance"].default_value, p.inputs["Strength"].default_value = d * force, 1.0
        g.links.new(c.outputs["Object"], k.inputs["Vector"]); g.links.new(k.outputs[0], n.inputs["Vector"]); g.links.new(n.outputs[0], p.inputs["Height"])
        if prec:
            g.links.new(prec.outputs[0], p.inputs["Normal"])
        prec = p
    g.links.new(prec.outputs[0], b.inputs["Normal"])
    return o


def tonneau(A: Artisan, H=0.90, bout=0.252, ventre=0.306, creux=0.100) -> Maille:
    """Le tonneau du jardin de la Maison Sauge, à ses cotes : il ne sert qu'à porter le filet sur les images."""
    z = np.linspace(0, H, 15)
    R_ = bout + (ventre - bout) * (1 - (2 * z / H - 1) ** 2)
    f = lambda x: float(np.interp(x, z, R_))
    r = [A.tube(np.column_stack([0 * z, 0 * z, z]), R_, "Bois:fut1", 44, tour=1.0, teinte=0.4),
         A.tour([(bout - 0.024, H - creux), (bout - 0.024, H - 0.001), (bout - 0.002, H)][::-1], "Bois:chant1", 40, teinte=0.6),
         A.disque(bout - 0.022, "Bois:large1", 40, teinte=0.3).deplace(z=H - creux).masque(0, 0.6)]
    for h in (0.045, 0.235, H - 0.235, H - 0.045):
        r.append(A.tour([(f(h - 0.019) + 0.0005, h - 0.019), (f(h - 0.019) + 0.0035, h - 0.018), (f(h + 0.019) + 0.0035, h + 0.018), (f(h + 0.019) + 0.0005, h + 0.019)], "Metal:feuillard_f1", 44, v=(0.1, 0.9), teinte=A.u(0.1, 0.5)))
    return joint(r)


def tronc(A: Artisan, haut=3.2) -> Maille:
    """Le pied d'un érable aux rayons mesurés sur celui du fil d'Unreal, pour juger la bordure qui l'entoure."""
    z = np.linspace(-0.05, haut, 40)
    R_ = np.interp(z, [-0.05, 0.05, 0.11, 0.17, 0.23, 0.30, 0.42, 0.65, 1.0, haut], [0.70, 0.60, 0.50, 0.44, 0.40, 0.37, 0.34, 0.31, 0.29, 0.25])
    f = A.r.uniform(0, 6.28, 3)
    def cotes(v):                                               # les contreforts des racines, qui se fondent plus haut
        a, pied = np.arctan2(v[:, 1], v[:, 0]), np.exp(-np.clip(v[:, 2], 0, None) / 0.35)
        k = 1 + (0.05 + 0.16 * pied) * np.cos(5 * a + f[0]) + 0.05 * np.cos(9 * a + f[1]) + 0.012 * np.cos(31 * a + f[2] + 2 * np.sin(5 * v[:, 2]))
        return np.column_stack([v[:, :2] * k[:, None], v[:, 2]])
    return A.tube(np.column_stack([0 * z, 0 * z, z]), R_, "Terre:ecorce1", 96, tour=1.0, teinte=0.2).deforme(cotes)


DOUBLURES = {"tonneau": tonneau, "tronc": tronc}


def dallage(A: Artisan, mats, x0, x1, y0, y1, graine=3, z=0.0, l=0.92, p=0.58):
    """Dalles posées à joints décalés, chacune un peu de travers."""
    r = np.random.default_rng(graine)
    modeles = [A.bloc(l - 0.016, p - 0.016, 0.16, 0.012, teinte=t).masque(1, m) for t, m in zip(r.uniform(0, 1, 9), (0.0, 0.1, 0.0, 0.22, 0.05, 0.3, 0.0, 0.16, 0.0))]
    k = 0
    for j, y in enumerate(np.arange(y0, y1, p)):
        for x in np.arange(x0 - (j % 2) * l / 2, x1, l):
            i = int(r.integers(9))
            o = R.objet(f"dalle_{i}", modeles[i], mats, (x + l / 2, y + p / 2, z - 0.16 + r.normal(0, 0.0035)), 180 * int(r.integers(2)))
            o.rotation_euler[0], o.rotation_euler[1] = r.normal(0, 0.004), r.normal(0, 0.004)
            k += 1
    return k


def toit(x, y, z, demi, haut, relevee=0.35, mat=None, crete=0.12, n=10, creuse=0.55):
    """Toit à quatre pans creusé, aux coins relevés, comme une carapace pincée."""
    a, b = demi
    v, f = [], []
    m = 5
    for i in range(m + 1):
        t = i / m                                           # 0 au faîte, 1 à l'égout
        l, p = crete * a + (a - crete * a) * t, crete * b * 0.4 + (b - crete * b * 0.4) * t
        h = haut * (1 - t) ** (1 + creuse)
        for c in range(4):
            for s in np.linspace(-1, 1, n, endpoint=False):
                q = [(s * l, -p), (l, s * p), (-s * l, p), (-l, -s * p)][c]
                v.append((x + q[0], y + q[1], z + h + relevee * t ** 3 * abs(s) ** 3))
    k = 4 * n
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(m) for j in range(k)]
    f.append(tuple(range(k)))
    return maille("toit", v, f, mat or matiere("toit_loin", (0.020, 0.042, 0.085), 0.45))


def pave(x, y, z, l, p, h, mat):
    v = [(x + i * l / 2, y + j * p / 2, z + k * h) for k in (0, 1) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return maille("pave", v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, False)


def pagode(x, y, z, l, niveaux, graine=0, fenetres=True):
    """Silhouette de tour, au loin dans la brume, avec des fenêtres allumées."""
    r = np.random.default_rng(graine)
    mur, vit = matiere("mur_loin", (0.120, 0.075, 0.048), 0.8), matiere("vitre_loin", (1.0, 0.46, 0.13), 0.5, lueur=5.0)
    for k in range(niveaux):
        q = l * (1 - 0.17 * k)
        h = 0.62 * l * (1 - 0.10 * k)
        pave(x, y, z, 0.70 * q, 0.70 * q, h, mur)
        if fenetres:
            for s in np.linspace(-0.27, 0.27, 5):
                if r.random() < 0.75:
                    pave(x + s * q, y - 0.351 * q, z + 0.28 * h, 0.075 * q, 0.02, 0.38 * h, vit)
                if r.random() < 0.5:
                    pave(x + 0.351 * q, y + s * q, z + 0.28 * h, 0.02, 0.075 * q, 0.38 * h, vit)
        dernier = k == niveaux - 1
        toit(x, y, z + h, (0.62 * q, 0.62 * q), (0.62 if dernier else 0.30) * q, 0.13 * q, crete=0.02 if dernier else 0.62)
        z += h + (0.10 if not dernier else 0) * q


def facade(A: Artisan, mats, x, y, cap, L=6.4, H=3.05, fenetres=((-1.9, 1.05), (0.35, 1.05)), porte=2.15):
    """Devanture de bois, fenêtres de papier éclairées, avant-toit : tout juste de quoi accrocher enseignes et lanternes. Façade vers -Y."""
    r = []
    trous = [(f - w / 2, f + w / 2, 1.0, 2.2) for f, w in fenetres] + [(porte - 0.55, porte + 0.55, 0.0, 2.2)]
    xs = np.arange(-L / 2, L / 2 - 0.01, 0.20)
    for a in xs:                                            # lames verticales, coupées aux ouvertures
        c = a + 0.10
        t = [q for q in trous if q[0] < c < q[1]]
        for z0, z1 in ([(0, t[0][2]), (t[0][3], H)] if t else [(0, H)]):
            if z1 - z0 > 0.05:
                r.append(A.planche(z1 - z0, 0.196, 0.022, "brut", ondule=0.6, ebreche=0.3, pas=0.8).rx(90).ry(-90).deplace(c, 0.02, (z0 + z1) / 2))
    for a in (-L / 2, -0.78, 1.45, L / 2):
        r.append(A.poutre((a, -0.036, 0), (a, -0.036, H), 0.17, 0.17, "equarri", 0.012, haut=(0, -1, 0), pas=0.8))     # 6 mm devant les traverses
    for z in (0.10, 2.32, H - 0.05):
        r.append(A.poutre((-L / 2, -0.05, z), (L / 2, -0.05, z), 0.16 if z != 0.10 else 0.20, 0.13, "equarri", 0.010, haut=(0, -1, 0), pas=0.8))
    papier = matiere("papier", (1.0, 0.40, 0.115), 0.9, lueur=1.15, grain=1.4)
    for (a, b, z0, z1) in trous[:-1]:
        for q in ((a, z0, a, z1), (b, z0, b, z1), (a, z0, b, z0), (a, z1, b, z1), ((a + b) / 2, z0, (a + b) / 2, z1)):
            r.append(A.poutre((q[0], -0.015, q[1]), (q[2], -0.015, q[3]), 0.060, 0.050, "equarri", 0.004, haut=(0, -1, 0), pas=1.0))
        for u in np.linspace(a, b, 7)[1:-1]:
            r.append(A.poutre((u, 0.0, z0), (u, 0.0, z1), 0.020, 0.020, "brut", 0.002, haut=(0, -1, 0), pas=1.0))
        for u in np.linspace(z0, z1, 6)[1:-1]:
            r.append(A.poutre((a, 0.0, u), (b, 0.0, u), 0.020, 0.018, "brut", 0.002, haut=(0, -1, 0), pas=1.0))
    m = joint(r)
    R.objet("facade", m, mats, (x, y, 0), cap)
    c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    M = lambda p: (x + c * p[0] - s * p[1], y + s * p[0] + c * p[1], p[2])
    for (a, b, z0, z1) in trous:
        k = matiere("noir", (0.010, 0.008, 0.007), 0.9) if z0 == 0 else papier
        maille("ouverture", [M(q) for q in ((a, 0.012, z0), (b, 0.012, z0), (b, 0.012, z1), (a, 0.012, z1))], [(0, 1, 2, 3)], k, False)
    # avant-toit : tuiles rondes vernissées, une rangée creuse, une rangée bombée
    lignes = 26
    X = np.linspace(-L / 2 - 0.35, L / 2 + 0.35, 6 * int((L + 0.7) / 0.17) + 1)
    T = np.linspace(0, 1, lignes)
    v = []
    for t in T:
        yy = 0.10 - 1.30 * t
        zz = H + 0.62 * (1 - t) ** 1.45
        for a in X:
            onde = 0.036 * abs(math.sin(math.pi * a / 0.17)) ** 0.8
            marche = 0.022 * ((t * 6.0) % 1.0)
            v.append(M((a, yy, zz + onde + marche + 0.22 * t ** 2 * (abs(a) / (L / 2 + 0.35)) ** 6)))
    k = len(X)
    f = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(lignes - 1) for j in range(k - 1)]
    maille("tuiles", v, f, matiere("tuile", (0.030, 0.055, 0.105), 0.34, grain=5.0))
    dessous = joint([A.poutre((a, 0.05, H + 0.44), (a, -1.12, H + 0.02), 0.07, 0.09, "equarri", 0.005, pas=0.8) for a in np.linspace(-L / 2 - 0.2, L / 2 + 0.2, 13)] + [A.poutre((-L / 2 - 0.35, -1.13, H + 0.05), (L / 2 + 0.35, -1.13, H + 0.05), 0.07, 0.10, "equarri", 0.006, pas=0.8)])
    R.objet("sablieres", dessous, mats, (x, y, 0), cap)
    return M


def ciel_couchant(vers, chaud=(1.0, 0.44, 0.14), horizon=(0.80, 0.47, 0.33), milieu=(0.33, 0.37, 0.50), haut=(0.075, 0.145, 0.310), force=0.75, nuages=0.0, ombre=0.0):
    """Ciel du soir : l'or du côté du soleil, la brume bleue de l'autre. `vers` : direction du soleil ; `nuages` : de vrais cumulus, que le bois mouillé renvoie ;
    `ombre` : de combien le ciel s'assombrit à l'opposé du soleil, derrière le spectateur : c'est ce qui creuse les faces à contre-jour."""
    import bpy
    w = bpy.data.worlds.new("couchant")
    bpy.context.scene.world = w
    w.use_nodes = True
    g = w.node_tree
    N, L = g.nodes.new, g.links.new
    b = g.nodes["Background"]
    t, s, r = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB")
    L(t.outputs["Generated"], s.inputs[0]); L(s.outputs[2], r.inputs[0])
    e = r.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0.0, (*horizon, 1), 1.0, (*haut, 1)
    q = e.new(0.22); q.color = (*milieu, 1)
    d = N("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"
    v = np.asarray(vers, float); v = v / np.linalg.norm(v)
    d.inputs[1].default_value = tuple(v)
    L(t.outputs["Generated"], d.inputs[0])
    def pu(k, a):
        c, p, m = N("ShaderNodeClamp"), N("ShaderNodeMath"), N("ShaderNodeMath")
        p.operation, m.operation = "POWER", "MULTIPLY"
        L(d.outputs["Value"], c.inputs[0]); L(c.outputs[0], p.inputs[0]); p.inputs[1].default_value = k
        L(p.outputs[0], m.inputs[0]); m.inputs[1].default_value = a
        return m.outputs[0]
    x1 = N("ShaderNodeMix"); x1.data_type = "RGBA"
    L(pu(3.0, 0.85), x1.inputs[0]); L(r.outputs[0], x1.inputs[6]); x1.inputs[7].default_value = (*chaud, 1)
    x2 = N("ShaderNodeMix"); x2.data_type, x2.blend_type = "RGBA", "ADD"
    L(pu(60.0, 1.0), x2.inputs[0]); L(x1.outputs[2], x2.inputs[6]); x2.inputs[7].default_value = (2.6, 1.5, 0.65, 1)
    nu = N("ShaderNodeTexNoise"); nu.inputs["Scale"].default_value, nu.inputs["Detail"].default_value = 2.2, 7
    mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 5.5)
    L(t.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], nu.inputs["Vector"])
    rn = N("ShaderNodeValToRGB"); rn.color_ramp.elements[0].position, rn.color_ramp.elements[1].position = 0.50, 0.78
    L(nu.outputs[0], rn.inputs[0])
    x3 = N("ShaderNodeMix"); x3.data_type = "RGBA"
    k = N("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = 0.42
    L(rn.outputs[0], k.inputs[0]); L(k.outputs[0], x3.inputs[0]); L(x2.outputs[2], x3.inputs[6]); x3.inputs[7].default_value = (1.25, 0.62, 0.34, 1)
    ciel = x3.outputs[2]
    if nuages:                                             # un plafond plat, vu en perspective ; la face tournée vers le soleil s'éclaire
        M = lambda op, a, b=None, c=None: _calcul(g, op, a, b, c)
        z = M("MAXIMUM", s.outputs[2], 0.0)
        def epais(dx, dy):
            q, n = N("ShaderNodeCombineXYZ"), N("ShaderNodeTexNoise")
            L(M("ADD", M("DIVIDE", s.outputs[0], M("ADD", z, 0.16)), dx), q.inputs[0]); L(M("ADD", M("DIVIDE", s.outputs[1], M("ADD", z, 0.16)), dy), q.inputs[1])
            q.inputs[2].default_value = 3.7
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.15, 7.0, 0.56
            L(q.outputs[0], n.inputs["Vector"])
            return n.outputs[0]
        la, h = epais(0.0, 0.0), np.hypot(v[0], v[1]) + 1e-6
        clair = M("MULTIPLY_ADD", M("SUBTRACT", la, epais(0.16 * v[0] / h, 0.16 * v[1] / h)), 5.0, 0.42)
        couvre = M("MULTIPLY", M("SMOOTHSTEP", la, 0.47, 0.62), M("SMOOTHSTEP", z, 0.015, 0.20))
        x4, x5 = N("ShaderNodeMix"), N("ShaderNodeMix")
        x4.data_type = x5.data_type = "RGBA"
        x4.inputs[6].default_value, x4.inputs[7].default_value = (0.36, 0.35, 0.38, 1), (1.75, 1.42, 1.12, 1)
        L(M("SMOOTHSTEP", clair, 0.0, 1.0), x4.inputs[0])
        L(M("MULTIPLY", couvre, nuages), x5.inputs[0]); L(ciel, x5.inputs[6]); L(x4.outputs[2], x5.inputs[7])
        ciel = x5.outputs[2]
    L(ciel, b.inputs[0]); b.inputs[1].default_value = force
    if ombre:
        M = lambda op, a, b=None, c=None: _calcul(g, op, a, b, c)
        L(M("MULTIPLY_ADD", M("SMOOTHSTEP", M("MULTIPLY", d.outputs["Value"], -1.0), -0.45, 0.60), -force * ombre, force), b.inputs[1])


def _calcul(g, op, a, b=None, c=None):
    """Un nœud de calcul ; `SMOOTHSTEP` : montée douce de `b` à `c`."""
    if op == "SMOOTHSTEP":
        n = g.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        g.links.new(a, n.inputs["Value"])
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = b, c
        return n.outputs["Result"]
    n = g.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b, c)):
        if x is not None and isinstance(x, (int, float, np.floating)):
            n.inputs[i].default_value = float(x)
        elif x is not None:
            g.links.new(x, n.inputs[i])
    return n.outputs[0]


def distances(chemin, taille, loin=120.0):
    """Distance à la caméra, codée sur 16 bits : sert à poser la brume après coup."""
    import bpy
    sc = bpy.context.scene
    m = bpy.data.materials.new("distance")
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    c, d, e, o = g.nodes.new("ShaderNodeCameraData"), g.nodes.new("ShaderNodeMath"), g.nodes.new("ShaderNodeEmission"), g.nodes.new("ShaderNodeOutputMaterial")
    d.operation = "DIVIDE"; d.inputs[1].default_value = loin
    g.links.new(c.outputs["View Distance"], d.inputs[0]); g.links.new(d.outputs[0], e.inputs[0]); g.links.new(e.outputs[0], o.inputs[0])
    monde, sc.world = sc.world, bpy.data.worlds.new("blanc")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    vl = bpy.context.view_layer
    vl.material_override = m
    vue = sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "Raw", "None", 0
    sc.cycles.samples, sc.cycles.use_denoising = 6, False
    sc.render.resolution_x, sc.render.resolution_y = taille
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "16"
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)
    sc.render.image_settings.color_depth = "8"
    vl.material_override, sc.world = None, monde
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = vue
    return loin


def brume(image, profondeur, sortie, loin, densite=0.018, depart=6.0, chaud=(255, 198, 132), froid=(146, 170, 196), soleil_x=0.2, maxi=0.86):
    """Brume du soir : dorée du côté du soleil, bleue de l'autre, plus épaisse au loin."""
    import cv2
    im = cv2.imread(str(image)).astype(np.float32)
    d = cv2.imread(str(profondeur), cv2.IMREAD_UNCHANGED).astype(np.float32)
    d = (d[..., 0] if d.ndim == 3 else d) / 65535 * loin
    h, l = d.shape
    ciel = d > 0.985 * loin
    f = maxi * (1 - np.exp(-densite * np.maximum(d - depart, 0)))
    y = np.linspace(0, 1, h)[:, None]
    f = np.where(ciel, 0.50 * np.exp(-((y - 0.47) / 0.10) ** 2) * np.ones((1, l)), f)       # le ciel ne se voile qu'à l'horizon
    f = cv2.GaussianBlur(f.astype(np.float32), (0, 0), h / 900)
    x = np.linspace(0, 1, l)[None, :]
    k = np.clip(1 - np.abs(x - soleil_x) / 0.75, 0, 1)[..., None] ** 1.3
    c = np.array(froid[::-1], np.float32) * (1 - k) + np.array(chaud[::-1], np.float32) * k
    cv2.imwrite(str(sortie), np.clip(im * (1 - f[..., None]) + c * f[..., None], 0, 255).astype(np.uint8))
