# SPDX-License-Identifier: GPL-3.0-or-later
"""Pièces, scène Blender, éclairage et images. Une unité Blender vaut un centimètre."""
from __future__ import annotations

import math
import os
import struct
from dataclasses import dataclass, field

import numpy as np

from . import formes as F
from .bruits import fbm


@dataclass
class Piece:
    nom: str
    m: F.Maillage
    matiere: tuple            # (nom, recette, paramètres)
    vif: float = 38.0         # angle au-delà duquel une arête reste vive
    clair: bool = False       # laisse passer la lumière : ne fait pas d'ombre de contact sur les autres
    dessin: np.ndarray | None = None   # UV « dessin » par sommet, pour une étiquette
    flotte: bool = False      # pièce qui bouge en jeu (liquide, plume, bulle)
    rayon_occ: float = 0.0    # portée de l'occlusion, en centimètres


@dataclass
class Objet:
    """Résultat d'une recette à un niveau donné."""
    id: str
    pieces: list = field(default_factory=list)
    vue: dict = field(default_factory=dict)

    def ajoute(s, nom, m, matiere, **k):
        if m is None or not len(m.v):
            return None
        p = Piece(nom, m, matiere, **k)
        s.pieces.append(p)
        return p

    def bornes(s):
        a = np.array([p.m.v.min(0) for p in s.pieces])
        b = np.array([p.m.v.max(0) for p in s.pieces])
        return a.min(0), b.max(0)

    @property
    def triangles(s):
        return sum(p.m.triangles for p in s.pieces)


# ---- mesures sur la version sculptée ----------------------------------------------------------------------------
def courbure(m, rayon):
    """0,5 à plat, plus sur une arête saillante, moins dans un pli. `rayon` : taille d'arête repérée, en cm."""
    n = m.normales()
    t = m.tri()
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    d = m.v[e[:, 1]] - m.v[e[:, 0]]
    l2 = np.maximum((d * d).sum(1), 1e-10)
    h = -(d * n[e[:, 0]]).sum(1) / l2 * 2
    c = np.bincount(e[:, 0], h, len(m.v)) / np.maximum(np.bincount(e[:, 0], minlength=len(m.v)), 1)
    for _ in range(3):
        c = 0.4 * c + 0.6 * np.bincount(e[:, 0], c[e[:, 1]], len(m.v)) / np.maximum(np.bincount(e[:, 0], minlength=len(m.v)), 1)
    return 0.5 + 0.5 * np.tanh(c * rayon)


def occlusion(pieces, portee, rayons=20, graine=1):
    """Part du ciel visible depuis chaque sommet, à courte portée. Les pièces transparentes n'assombrissent pas les autres."""
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    sc = EmbreeScene()
    g = np.random.default_rng(graine)
    masque = [p for p in pieces if not p.clair]
    gros = [TriangleMesh(sc, p.m.v.astype(np.float32), p.m.tri().astype(np.int32)) for p in masque if len(p.m.t) + len(p.m.q)]
    k = np.arange(rayons) + 0.5
    ph, r = k * 2.399963, np.sqrt(k / rayons)
    hemi = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - r * r)], 1)
    for p in pieces:
        m, port = p.m, p.rayon_occ or portee
        if not masque:
            m.att["occ"] = np.ones(len(m.v))
            continue
        n = m.normales()
        a = np.where(np.abs(n[:, 2:3]) < 0.9, [[0, 0, 1.0]], [[1.0, 0, 0]])
        x = np.cross(a, n)
        x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
        y = np.cross(n, x)
        tot = np.zeros(len(m.v))
        tourne = g.uniform(0, 2 * np.pi, len(m.v))
        c, s = np.cos(tourne)[:, None], np.sin(tourne)[:, None]
        x, y = x * c + y * s, y * c - x * s
        o = (m.v + n * port * 0.004).astype(np.float32)
        for d in hemi:
            di = (x * d[0] + y * d[1] + n * d[2]).astype(np.float32)
            h = sc.run(np.ascontiguousarray(o), np.ascontiguousarray(di), np.full(len(o), port, np.float32), query="DISTANCE")
            tot += np.where(h < port, 1 - np.clip(h / port, 0, 1) ** 0.7, 0)
        occ = 1 - tot / rayons
        t = m.tri()
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        nb = np.maximum(np.bincount(e[:, 0], minlength=len(occ)), 1)
        for _ in range(4):
            occ = 0.35 * occ + 0.65 * np.bincount(e[:, 0], occ[e[:, 1]], len(occ)) / nb
        m.att["occ"] = np.clip(occ, 0, 1)


def mesure(objet, portee=None):
    a, b = objet.bornes()
    t = float(np.linalg.norm(b - a))
    for p in objet.pieces:
        p.m.att["courb"] = courbure(p.m, 0.0075 * t)
    occlusion(objet.pieces, portee or 0.11 * t)


# ---- Blender ------------------------------------------------------------------------------------------------------
def neuf():
    import bpy
    from . import matieres
    bpy.ops.wm.read_factory_settings(use_empty=True)
    matieres.oublie()
    return bpy.context.scene


def maille(nom, m, vif=38.0, dessin=None, extra=None, valide=True):
    """Maillage Blender complet : UV en centimètres, attributs, arêtes vives."""
    import bpy
    me = bpy.data.meshes.new(nom)
    nq, nt = len(m.q), len(m.t)
    me.vertices.add(len(m.v))
    me.vertices.foreach_set("co", m.v.astype(np.float32).ravel())
    boucles = np.concatenate([m.q.ravel(), m.t.ravel()]).astype(np.int32)
    me.loops.add(len(boucles))
    me.loops.foreach_set("vertex_index", boucles)
    me.polygons.add(nq + nt)
    me.polygons.foreach_set("loop_start", np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(nq + nt, bool))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UV")
    uv.data.foreach_set("uv", np.concatenate([m.uq.reshape(-1, 2), m.ut.reshape(-1, 2)]).astype(np.float32).ravel())
    if dessin is not None:
        ud = me.uv_layers.new(name="dessin")
        ud.data.foreach_set("uv", np.asarray(dessin, np.float32)[boucles].ravel())
    a = me.attributes.new("pos", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", m.v.astype(np.float32).ravel())
    for k, x in {**m.att, **(extra or {})}.items():
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", np.asarray(x, np.float32))
    if valide:
        me.validate(clean_customdata=False)
    if vif < 179:
        me.set_sharp_from_angle(angle=math.radians(vif))
    return me


def orientation(vue):
    """Rotation de présentation : `pose` liste des tours (axe, degrés), appliqués dans l'ordre. L'objet garde son propre repère."""
    R = np.eye(3)
    for axe, deg in vue.get("pose", ()):
        R = F.rotation(axe, deg) @ R
    return R


def pose(objet, prefixe="", R=None):
    """Crée les objets Blender de toutes les pièces, avec leurs matières."""
    import bpy
    from mathutils import Matrix
    from .matieres import matiere
    r = []
    for p in objet.pieces:
        me = maille(prefixe + p.nom, p.m, p.vif, p.dessin)
        nom, rec, par = p.matiere
        me.materials.append(matiere(nom, rec, **par))
        o = bpy.data.objects.new(prefixe + p.nom, me)
        if R is not None:
            o.matrix_world = Matrix(np.asarray(R).tolist()).to_4x4()
        bpy.context.scene.collection.objects.link(o)
        r.append(o)
    return r


def monde(haut=(0.30, 0.37, 0.47), bas=(0.045, 0.040, 0.038), force=0.75, boites=True):
    """Ciel peint : dégradé, fenêtres douces et bande sombre, pour que le verre et le métal aient quelque chose à refléter."""
    import bpy
    from .noeuds import Graphe, V
    w = bpy.data.worlds.new("monde")
    bpy.context.scene.world = w
    w.use_nodes = True
    g = Graphe(w.node_tree)
    t = g.noeud("ShaderNodeTexCoord")
    d = V(g, t.outputs["Generated"], "v")
    c = g.mel(bas, haut, d.z.lisse(-0.35, 0.75))
    if boites:
        def fenetre(axe, larg, haut_, col, doux=0.10):
            ax = np.asarray(axe, float) / np.linalg.norm(axe)
            x = np.cross((0, 0, 1), ax); x /= np.linalg.norm(x)
            y = np.cross(ax, x)
            dz = d.dot(tuple(ax))
            u, v = d.dot(tuple(x)) / dz.max(0.05), d.dot(tuple(y)) / dz.max(0.05)
            f = u.abs().lisse(larg + doux, larg - doux * 0.2) * v.abs().lisse(haut_ + doux, haut_ - doux * 0.2) * dz.lisse(0.05, 0.2)
            return f * V(g, _coul(g, col), "v")
        c = c + fenetre((0.70, -0.85, 0.62), 0.42, 0.55, (5.2, 4.6, 3.9)) + fenetre((0.25, 1.0, 0.35), 0.20, 0.75, (1.8, 2.5, 3.4)) + fenetre((-1.0, -0.55, 0.45), 0.16, 0.9, (2.6, 2.1, 1.5)) + fenetre((-0.6, 0.9, 0.5), 0.28, 0.6, (1.4, 1.9, 2.6))
    b = g.noeud("ShaderNodeBackground")
    g.pose(b.inputs[0], c)
    b.inputs[1].default_value = force
    s = g.noeud("ShaderNodeOutputWorld")
    g.a.links.new(b.outputs[0], s.inputs[0])
    return w


def _coul(g, c):
    n = g.noeud("ShaderNodeCombineXYZ")
    for i in range(3):
        n.inputs[i].default_value = c[i]
    return n.outputs[0]


def lampe(nom, position, vise, taille, puissance, couleur=(1, 1, 1), camera=False, forme="RECTANGLE"):
    import bpy
    from mathutils import Vector
    l = bpy.data.lights.new(nom, "AREA")
    l.shape = forme
    l.size, l.size_y = (taille if hasattr(taille, "__len__") else (taille, taille))
    l.energy, l.color = puissance, couleur
    o = bpy.data.objects.new(nom, l)
    o.location = position
    o.rotation_euler = (Vector(vise) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = camera
    bpy.context.scene.collection.objects.link(o)
    return o


def eclaire(c, r, az=0.0, force=1.0):
    """Lumière d'icône : grande fenêtre chaude devant à gauche, deux liserés froids derrière, remplissage doux.

    `c` et `r` sont le centre et le rayon de l'objet, `az` l'angle de la caméra autour de Z.
    """
    k = r * r * force
    def P(a, e, d):
        a, e = math.radians(a + az), math.radians(e)
        return (c[0] + d * r * math.cos(e) * math.cos(a), c[1] + d * r * math.cos(e) * math.sin(a), c[2] + d * r * math.sin(e))
    lampe("cle", P(-42, 46, 4.2), c, (2.6 * r, 2.2 * r), 150 * k, (1.0, 0.92, 0.80))
    lampe("remplit", P(55, 12, 4.6), c, (3.4 * r, 3.4 * r), 26 * k, (0.72, 0.84, 1.0))
    lampe("contre_froid", P(142, 34, 3.8), c, (0.9 * r, 3.0 * r), 150 * k, (0.58, 0.80, 1.0))
    lampe("contre_chaud", P(-140, 22, 3.8), c, (0.8 * r, 2.6 * r), 95 * k, (1.0, 0.74, 0.46))
    lampe("dessous", P(10, -62, 4.0), c, (3.0 * r, 3.0 * r), 9 * k, (1.0, 0.80, 0.60))


def carte(c, r, az, el, force=0.42, haut=(1.0, 0.985, 0.95), bas=(0.62, 0.72, 0.82)):
    """Carton lumineux derrière l'objet, vu seulement à travers le verre : un liquide s'allume, un bord de verre se dessine en sombre."""
    import bpy
    from mathutils import Vector
    from .noeuds import Graphe
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    me = bpy.data.meshes.new("carte")
    t = 2.1 * r
    me.from_pydata([(-t, -t, 0), (t, -t, 0), (t, t, 0), (-t, t, 0)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("carte")
    m.use_nodes = True
    g = Graphe(m.node_tree)
    co = g.noeud("ShaderNodeTexCoord")
    from .noeuds import V
    p = V(g, co.outputs["Object"], "v") / (t, t, 1.0)
    f = (p * (1, 1, 0)).long().lisse(0.98, 0.22)
    b = g.noeud("ShaderNodeEmission")
    g.pose(b.inputs[0], g.mel(bas, haut, p.y.borne(-0.6, 0.5)))
    g.pose(b.inputs[1], f * force + 0.04)
    s = g.noeud("ShaderNodeOutputMaterial")
    g.a.links.new(b.outputs[0], s.inputs[0])
    me.materials.append(m)
    o = bpy.data.objects.new("carte", me)
    o.location = Vector(c) - d * (2.4 * r)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.visible_camera = o.visible_diffuse = o.visible_glossy = o.visible_volume_scatter = o.visible_shadow = False
    bpy.context.scene.collection.objects.link(o)
    return o


def cadre(objet, az, el, focale=95, part=0.93, R=None):
    """Point visé et rayon pour que l'objet, vu en perspective, remplisse `part` de l'image, bien centré."""
    v = np.concatenate([p.m.v[:: max(1, len(p.m.v) // 6000)] for p in objet.pieces])
    if R is not None:
        v = v @ np.asarray(R).T
    a, b = v.min(0), v.max(0)
    c = (a + b) / 2
    r = float(np.linalg.norm(v - c, axis=1).max())
    z = np.array([math.cos(math.radians(el)) * math.cos(math.radians(az)), math.cos(math.radians(el)) * math.sin(math.radians(az)), math.sin(math.radians(el))])
    x = np.cross((0, 0, 1), z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    demi = 18 / focale
    for _ in range(8):
        d = r / math.sin(math.atan(demi))
        w = v - c
        prof = d - w @ z
        px, py = (w @ x) / prof / demi, (w @ y) / prof / demi
        cx, cy = (px.max() + px.min()) / 2, (py.max() + py.min()) / 2
        c = c + (x * cx + y * cy) * d * demi
        r = r * max(np.ptp(px), np.ptp(py)) / 2 / part
    return c, r


def camera(c, r, az, el, focale=95, marge=1.0, vise=None, ouverture=None, cadre=None):
    import bpy
    from mathutils import Vector
    ca = bpy.data.cameras.new("camera")
    ca.lens, ca.sensor_width = focale, 36
    d = r * marge / math.sin(math.atan(18 / focale))
    a, e = math.radians(az), math.radians(el)
    v = Vector(vise if vise is not None else c)
    o = bpy.data.objects.new("camera", ca)
    o.location = (v.x + d * math.cos(e) * math.cos(a), v.y + d * math.cos(e) * math.sin(a), v.z + d * math.sin(e))
    o.rotation_euler = (v - o.location).to_track_quat("-Z", "Y").to_euler()
    ca.clip_start, ca.clip_end = d * 0.02, d * 40
    if ouverture:
        ca.dof.use_dof, ca.dof.aperture_fstop, ca.dof.focus_distance = True, ouverture, d
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def regle_cycles(echantillons=96, taille=(768, 768), transparent=True, rebonds=10, fils=0):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples = "CPU", echantillons
    c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = True, 0.02, 24
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.denoising_input_passes, c.denoising_prefilter = "RGB_ALBEDO_NORMAL", "ACCURATE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces, c.transparent_max_bounces = rebonds, 3, 4, rebonds, 1, 8
    c.sample_clamp_indirect, c.sample_clamp_direct = 6.0, 0.0
    c.caustics_reflective, c.caustics_refractive = False, True
    c.blur_glossy = 0.6
    c.film_transparent_glass = False
    sc.render.film_transparent = transparent
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = taille[0], taille[1], 100
    if fils:
        sc.render.threads_mode, sc.render.threads = "FIXED", fils
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.display_settings.display_device = "sRGB"
    return sc


def tire(chemin, exposition=0.0, profondeur="16", lueurs=None):
    """Rend l'image. `lueurs` : fichier .npy où ranger à part ce qui brille, pour poser le halo après coup."""
    import bpy
    sc = bpy.context.scene
    sc.view_settings.exposure = exposition
    s = sc.render.image_settings
    s.media_type = "IMAGE"
    s.file_format, s.color_mode, s.color_depth = "PNG", "RGBA", profondeur
    sc.render.filepath = str(chemin)
    os.makedirs(os.path.dirname(str(chemin)) or ".", exist_ok=True)
    sc.view_layers[0].use_pass_emit = bool(lueurs)
    bpy.ops.render.render(write_still=True)
    if lueurs:
        exr = str(chemin) + ".exr"
        s.media_type = "MULTI_LAYER_IMAGE"
        s.file_format, s.color_depth, s.exr_codec = "OPEN_EXR_MULTILAYER", "16", "NONE"
        try:
            bpy.data.images["Render Result"].save_render(exr, scene=sc)
            np.save(lueurs, passe_exr(exr, "Emission").astype(np.float16))
        finally:
            if os.path.exists(exr):
                os.remove(exr)
    return chemin


def passe_exr(chemin, nom):
    """Une passe d'un EXR multicouche non compressé, en flottants RVB. Lecteur volontairement réduit à ce que `tire` écrit."""
    with open(chemin, "rb") as f:
        b = f.read()
    if b[:4] != b"\x76\x2f\x31\x01":
        raise ValueError("Ce fichier n'est pas un EXR")
    plusieurs = bool(struct.unpack_from("<I", b, 4)[0] & 0x1000)
    i, parties = 8, []
    while True:                                 # une en-tête par partie, close par un octet nul
        e = {}
        while b[i]:
            j = b.index(b"\0", i)
            cle, i = b[i:j].decode(), j + 1
            j = b.index(b"\0", i)
            n = struct.unpack_from("<i", b, j + 1)[0]
            e[cle], i = b[j + 5:j + 5 + n], j + 5 + n
        i += 1
        parties.append(e)
        if not plusieurs or b[i] == 0:
            i += plusieurs
            break
    for e in parties:
        v, k, canaux = e["channels"], 0, []
        while v[k]:
            m = v.index(b"\0", k)
            canaux.append((v[k:m].decode(), struct.unpack_from("<i", v, m + 1)[0]))
            k = m + 17
        x0, y0, x1, y1 = struct.unpack("<4i", e["dataWindow"])
        l, h = x1 - x0 + 1, y1 - y0 + 1
        entier = e["name"].decode() + "." if "name" in e else ""
        voulu = [next((c for c, _ in canaux if nom in entier + c and c.endswith("." + x)), None) for x in "RGB"]
        if None in voulu:
            i += 8 * h
            continue
        if e["compression"][0] != 0:
            raise ValueError("Il faut un EXR sans compression")
        r = np.zeros((h, l, 3), np.float32)
        for k in range(h):
            o = struct.unpack_from("<Q", b, i + 8 * k)[0] + 4 * plusieurs
            y = struct.unpack_from("<i", b, o)[0] - y0
            o += 8
            for c, t in canaux:
                ty = np.dtype(("<u4", "<f2", "<f4")[t])
                if c in voulu:
                    r[y, :, voulu.index(c)] = np.frombuffer(b, ty, l, o)
                o += l * ty.itemsize
        return r
    raise ValueError(f"Passe {nom} absente")
