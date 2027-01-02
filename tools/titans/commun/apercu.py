# SPDX-License-Identifier: GPL-3.0-or-later
"""Aperçus : un objet, un sol, un soleil, et quelqu'un d'un mètre soixante-quinze pour l'échelle.

Deux juges. `vite` rend une forge en une seconde sans Blender (native/titans/voir.cpp) : c'est l'outil de tous les jours.
`rendre` passe par Cycles, beaucoup plus lent, pour juger la lumière et les matières avant de livrer.

    from tools.titans.commun import apercu
    apercu.vite(ma_forge, "/tmp/vue.png", azimut=-65, hauteur=14)

    apercu.neuve()
    apercu.rendre([ma_forge.objet()], "/tmp/vue_cycles.png", azimut=-65, hauteur=14)
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np

RACINE = Path(__file__).resolve().parents[3]
FILS = int(os.environ.get("AELYRA_FILS", "2"))          # fils de calcul : la machine est partagée


def _voir() -> Path:
    """Compile au besoin l'afficheur rapide."""
    source, outil = RACINE / "native/titans/voir.cpp", RACINE / "build/titans/voir"
    if not outil.exists() or outil.stat().st_mtime < source.stat().st_mtime:
        outil.parent.mkdir(parents=True, exist_ok=True)
        tmp = outil.with_suffix(f".{os.getpid()}")
        subprocess.run(["g++", "-std=c++20", "-O3", "-march=native", "-ffast-math", "-fno-finite-math-only", "-pthread", str(source), "-o", str(tmp)], check=True)
        tmp.replace(outil)
    return outil


_TEX: dict[tuple, np.ndarray] = {}


def _texture(nom, cote):
    """La couleur d'une matière en RGBA, réduite. Sans image, la couleur de secours."""
    from .matieres import MATIERES, fichier
    f = fichier(nom, "BC")
    cle = (nom, cote, f.stat().st_mtime if f.exists() else 0)
    if cle not in _TEX:
        if f.exists():
            from PIL import Image
            im = Image.open(f).convert("RGBA")        # l'alpha à part : sinon Pillow noircit la couleur étalée sous la découpe
            _TEX[cle] = np.dstack([np.asarray(x.resize((cote, cote), Image.LANCZOS)) for x in (im.convert("RGB"), im.getchannel("A"))])
        else:
            c = MATIERES[nom]["secours"].lstrip("#")
            _TEX[cle] = np.broadcast_to(np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)] + [255], np.uint8), (cote, cote, 4)).copy()
    return _TEX[cle]


def _triangles(forge):
    """Une forge en triangles libres : P, N, C, UV, matière."""
    P, N, C, U, M = [], [], [], [], []
    for p, n, uv, c, m in forge.lots:
        k = p.shape[1]
        i = np.array([(0, j, j + 1) for j in range(1, k - 1)]).ravel()
        P.append(p[:, i].reshape(-1, 3, 3)), N.append(n[:, i].reshape(-1, 3, 3)), C.append(c[:, i, :3].reshape(-1, 3, 3)), U.append(uv[:, i].reshape(-1, 3, 2))
        M.append(np.full(len(P[-1]), m, np.int32))
    return tuple(np.concatenate(x) for x in (P, N, C, U, M))


def vite(forges, chemin, azimut=-65.0, hauteur=14.0, taille=(960, 640), nuit=False, focale=45.0, sol=True, echelle=True, marge=1.05,
         visee=None, boite=None, oeil=None, soleil=(38.0, -115.0), surechantillon=2, cote=512):
    """Rend une ou plusieurs forges sans Blender. Mêmes angles que `rendre`. `oeil` et `visee` posent la caméra à la main :
    `oeil=(x, y, 1.7), visee=(x, y, z)` donne ce que voit un joueur. `cote` : taille des textures lues."""
    from .forge import Forge
    from .matieres import MATIERES
    forges = [forges] if isinstance(forges, Forge) else list(forges)
    bornes = [f.boite_englobante() for f in forges]
    mini, maxi = np.min([b[0] for b in bornes], 0), np.max([b[1] for b in bornes], 0)
    if boite is not None:
        mini, maxi = np.asarray(boite[0], float), np.asarray(boite[1], float)
    a, e = math.radians(azimut), math.radians(hauteur)
    vers = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    centre = np.asarray(visee, float) if visee is not None else (mini + maxi) / 2
    tx = 18.0 / focale
    ty = tx * taille[1] / taille[0]
    if oeil is not None:
        vers = np.asarray(oeil, float) - centre
        vers = vers / np.linalg.norm(vers)
    droite = np.cross((0, 0, 1.0), vers)
    droite /= max(1e-9, np.linalg.norm(droite))
    haut = np.cross(vers, droite)
    if oeil is not None:
        position = np.asarray(oeil, float)
    else:
        coins = np.array([(x, y, z) for x in (mini[0], maxi[0]) for y in (mini[1], maxi[1]) for z in (mini[2], maxi[2])]) - centre
        position = centre + vers * marge * np.max(np.maximum(np.abs(coins @ droite) / tx, np.abs(coins @ haut) / ty) + coins @ vers)
    decor, plan = [], []
    if sol:
        g = Forge("Sol")
        g.matiere("calcaire_lisse", "#A9A294")
        r = float(np.linalg.norm(maxi - mini)) * 4
        c = (mini + maxi) / 2
        t = np.linspace(-r, r, 9)
        for x0, x1 in zip(t[:-1], t[1:]):
            for y0, y1 in zip(t[:-1], t[1:]):
                g.polygone([(c[0] + x0, c[1] + y0, mini[2] - 0.01), (c[0] + x1, c[1] + y0, mini[2] - 0.01), (c[0] + x1, c[1] + y1, mini[2] - 0.01), (c[0] + x0, c[1] + y1, mini[2] - 0.01)])
        plan.append(g)
    if echelle:
        devant = np.array([math.cos(a), math.sin(a)])
        cote2 = np.array([-devant[1], devant[0]])
        demi = (maxi - mini) / 2
        k = min(demi[i] / max(1e-6, abs(devant[i])) for i in (0, 1))
        p = ((mini + maxi) / 2)[:2] + devant * (k + 0.8) + cote2 * min(demi[:2]) * 0.55
        decor.append(_passant((p[0], p[1], mini[2])))
    noms, lots = [], []
    for f in forges + decor + plan:        # le sol en dernier : il reçoit l'ombre sans en porter
        P, N, C, U, M = _triangles(f)
        for n in f.noms:
            if n not in noms:
                noms.append(n)
        lots.append((P, N, C, U, np.array([noms.index(n) for n in f.noms], np.int32)[M]))
    P, N, C, U, M = (np.concatenate([l[i] for l in lots]) for i in range(5))
    es, az = math.radians(soleil[0]), math.radians(soleil[1])
    vers_soleil = (math.cos(es) * math.cos(az), math.cos(es) * math.sin(az), math.sin(es))
    bas, zenith = ((0.030, 0.042, 0.075), (0.020, 0.036, 0.090)) if nuit else ((0.62, 0.64, 0.62), (0.26, 0.42, 0.72))
    with tempfile.TemporaryDirectory() as d:
        scene, image = Path(d) / "s.bin", Path(d) / "i.ppm"
        with open(scene, "wb") as o:
            o.write(struct.pack("<9i", taille[0], taille[1], surechantillon, len(P), len(noms), cote, int(nuit), FILS, len(P) - (128 if sol else 0)))
            for v in (droite, haut, vers, position, (tx, ty), vers_soleil, bas, zenith):
                o.write(np.asarray(v, np.float32).tobytes())
            for v in (P, N, C, U):
                o.write(v.astype(np.float32).tobytes())
            o.write(M.astype(np.int32).tobytes())
            for n in noms:
                m = MATIERES[n]
                o.write(np.array([1, 1, 1, m.get("emission", 0.0), m.get("metal", 0.0), m["rugosite"], 0.4 if m.get("decoupe") else 0.0], np.float32).tobytes())
            for n in noms:
                o.write(_texture(n, cote).tobytes())
        subprocess.run([str(_voir()), str(scene), str(image)], check=True)
        from PIL import Image
        Image.open(image).save(chemin)
    return chemin


def neuve():
    """Une scène vide, en mètres."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1.0
    return s


def ciel(soleil=(38.0, -50.0), force=1.0, nuit=False, couleur=None, physique=False):
    """`soleil` : hauteur et azimut en degrés. `nuit` : heure bleue, pour juger les lanternes. `physique` : vrai ciel, deux fois plus lent."""
    import bpy
    s = bpy.context.scene
    w = bpy.data.worlds.new("Ciel")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out, fond = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    nt.links.new(fond.outputs[0], out.inputs[0])
    if nuit or not physique:
        fond.inputs[0].default_value = (0.030, 0.055, 0.115, 1) if nuit else (0.40, 0.55, 0.80, 1)
        fond.inputs[1].default_value = 1.0 if nuit else 0.75 * force
    else:
        t = nt.nodes.new("ShaderNodeTexSky")
        t.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in [e.identifier for e in t.bl_rna.properties["sky_type"].enum_items] else "NISHITA"
        t.sun_disc = False
        t.sun_elevation, t.sun_rotation = math.radians(soleil[0]), math.radians(soleil[1])
        nt.links.new(t.outputs[0], fond.inputs[0])
        fond.inputs[1].default_value = 0.11 * force
    l = bpy.data.lights.new("Soleil", "SUN")
    l.angle = math.radians(0.9)
    l.energy = (0.35 if nuit else 3.6) * force
    l.color = (0.55, 0.68, 1.0) if nuit else (couleur or (1.0, 0.90, 0.76))
    o = bpy.data.objects.new("Soleil", l)
    e, a = math.radians(soleil[0]), math.radians(soleil[1])
    from mathutils import Vector
    o.rotation_euler = Vector((-math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), -math.sin(e))).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)
    return o


def passant(position=(0, 0, 0), taille=1.75, tour=0.0):
    """Une silhouette simple, pour l'échelle. N'entre jamais dans un export."""
    return _passant(position, taille, tour).objet()


def _passant(position=(0, 0, 0), taille=1.75, tour=0.0):
    from .forge import Forge
    f = Forge("ECHELLE_Passant")
    f.matiere("toile", "#6B3F33")
    k = taille / 1.75
    with f.repere(position, tour, k):
        f.tour([(0.0, 0.0), (0.19, 0.0), (0.21, 0.35), (0.16, 0.92), (0.21, 1.32), (0.12, 1.47), (0.0, 1.5)], 12)
        f.matiere("bois_clair")
        f.tour([(0.0, 1.46), (0.07, 1.5), (0.105, 1.62), (0.07, 1.73), (0.0, 1.75)], 12)
    return f


def cadrer(cam, mini, maxi, azimut, hauteur, marge=1.08, visee=None):
    """Place la caméra pour que la boîte tienne dans l'image."""
    import bpy
    from mathutils import Vector
    s = bpy.context.scene
    c = Vector(visee) if visee is not None else (Vector(mini) + Vector(maxi)) / 2
    a, e = math.radians(azimut), math.radians(hauteur)
    vers = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    q = (-vers).to_track_quat("-Z", "Y")
    droite, haut = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0))
    fx = math.tan(cam.data.angle_x / 2)
    fy = fx * s.render.resolution_y / s.render.resolution_x
    d = 0.0
    for sx in (0, 1):
        for sy in (0, 1):
            for sz in (0, 1):
                p = Vector((maxi[0] if sx else mini[0], maxi[1] if sy else mini[1], maxi[2] if sz else mini[2])) - c
                d = max(d, abs(p.dot(droite)) / fx + p.dot(vers), abs(p.dot(haut)) / fy + p.dot(vers))
    cam.location = c + vers * d * marge
    cam.rotation_euler = q.to_euler()
    cam.data.clip_end = max(1000, d * 20)


def reglages(taille=(900, 600), echantillons=16, exposition=0.0):
    import bpy
    s = bpy.context.scene
    r = s.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = taille[0], taille[1], 100
    c = s.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, True, 0.03
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 5, 3, 3, 16
    c.sample_clamp_indirect = 6
    s.view_settings.view_transform = "AgX"
    looks = [e.identifier for e in s.view_settings.bl_rna.properties["look"].enum_items]
    for l in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"):
        try:
            s.view_settings.look = l
            break
        except TypeError:
            continue
    s.view_settings.exposure = exposition
    r.image_settings.file_format = "PNG"
    r.use_persistent_data = True
    r.threads_mode, r.threads = "FIXED", FILS


def rendre(objets, chemin, azimut=-40.0, hauteur=16.0, taille=(900, 600), echantillons=16, nuit=False, focale=45.0,
           sol=True, echelle=True, marge=1.08, visee=None, boite=None, soleil=(38.0, -50.0), fil=False):
    """Cadre les objets et enregistre une image. `azimut` : d'où regarde la caméra, 0 = depuis +x, -90 = depuis -y."""
    import bpy
    s = bpy.context.scene
    bpy.context.view_layer.update()
    pts = np.concatenate([np.array([o.matrix_world @ __import__("mathutils").Vector(c) for c in o.bound_box]) for o in objets])
    mini, maxi = (pts.min(0), pts.max(0)) if boite is None else (np.asarray(boite[0], float), np.asarray(boite[1], float))
    if "Soleil" not in bpy.data.objects:
        ciel(soleil, nuit=nuit)
    if sol and "Sol" not in bpy.data.objects:
        from .forge import Forge
        g = Forge("Sol")
        g.matiere("calcaire_lisse", "#8C877C")
        r = float(np.linalg.norm(maxi - mini)) * 6
        g.polygone([(-r, -r, mini[2] - 0.01), (r, -r, mini[2] - 0.01), (r, r, mini[2] - 0.01), (-r, r, mini[2] - 0.01)])
        g.objet()
    if echelle and "ECHELLE_Passant" not in bpy.data.objects:
        a = math.radians(azimut)
        c = (mini + maxi) / 2
        demi = (maxi - mini) / 2
        devant = np.array([math.cos(a), math.sin(a)])
        cote = np.array([-devant[1], devant[0]])
        k = min(1e9, *(demi[i] / max(1e-6, abs(devant[i])) for i in (0, 1)))
        p = c[:2] + devant * (k + 0.8) + cote * min(demi[:2]) * 0.55
        passant((p[0], p[1], mini[2]))
    cam = bpy.data.objects.get("Camera")
    if cam is None:
        cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        s.collection.objects.link(cam)
    cam.data.lens = focale
    s.camera = cam
    reglages(taille, echantillons)
    cadrer(cam, mini, maxi, azimut, hauteur, marge, visee)
    if fil:
        for o in objets:
            m = o.modifiers.new("Fil", "WIREFRAME")
            m.thickness, m.use_replace = 0.02, False
    s.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)
    if fil:
        for o in objets:
            o.modifiers.remove(o.modifiers["Fil"])
    return chemin


def planche(images, chemin, colonnes=2, legendes=None):
    """Assemble plusieurs images en une planche, avec une légende sous chacune."""
    from PIL import Image, ImageDraw, ImageFont
    ims = [Image.open(i).convert("RGB") for i in images]
    w, h = ims[0].size
    lignes = math.ceil(len(ims) / colonnes)
    bande = 34 if legendes else 0
    out = Image.new("RGB", (colonnes * w, lignes * (h + bande)), (22, 26, 32))
    d = ImageDraw.Draw(out)
    try:
        police = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
    except OSError:
        police = ImageFont.load_default()
    for k, im in enumerate(ims):
        x, y = (k % colonnes) * w, (k // colonnes) * (h + bande)
        out.paste(im.resize((w, h)), (x, y))
        if legendes:
            d.text((x + 10, y + h + 6), legendes[k], fill=(226, 216, 190), font=police)
    out.save(chemin)
    return chemin
