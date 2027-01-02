# SPDX-License-Identifier: GPL-3.0-or-later
"""Compose des rameaux avec de vraies feuilles, en cuit une planche 2K, puis construit rameaux et lianes en cartes.

    blender --background --factory-startup --python-exit-code 1 --python lot_feuillages_blender.py -- cuire|rameaux SPEC DOSSIER [Nom ...]

La planche a quatre cases : trois ou quatre brins, tige en bas au centre, et une bande d'écorce au bord droit de la dernière.
"""
import json
import math
from pathlib import Path
import random
import sys

import bpy  # avant bmesh, que le module bpy fournit
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lot_modeles_blender import apercu, exporter, triangles  # noqa: E402

BANDE = 0.06  # largeur de la bande d'écorce, en part de la planche


# --- Cuisson de la planche ---------------------------------------------------------------------------
class Tas:
    """Accumule des faces avec UV, puis en fait un objet."""
    def __init__(self):
        self.points, self.faces, self.uvs, self.normales = [], [], [], []

    def grille(self, place, uv, nx, ny, normale=None):
        depart = len(self.points)
        for j in range(ny + 1):
            for i in range(nx + 1):
                self.points.append(place(i / nx, j / ny))
        for j in range(ny):
            for i in range(nx):
                coins = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                k = [depart + y * (nx + 1) + x for x, y in coins]
                t = [uv(x / nx, y / ny) for x, y in coins]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    self.faces.append([k[n] for n in tri])
                    self.uvs += [t[n] for n in tri]
                    if normale:
                        self.normales += [normale(self.points[k[n]]) for n in tri]

    def tube(self, ligne, rayons, cotes, uv, normale=None):
        anneaux = []
        for n, p in enumerate(ligne):
            axe = (ligne[min(n + 1, len(ligne) - 1)] - ligne[max(n - 1, 0)]).normalized()
            u = axe.orthogonal().normalized() if not anneaux else (cote - axe * cote.dot(axe)).normalized()
            cote, w = u, axe.cross(u)
            anneaux.append([p + (u * math.cos(a) + w * math.sin(a)) * rayons[n]
                            for a in (2 * math.pi * c / cotes for c in range(cotes + 1))])
        self.grille(lambda x, y: anneaux[round(y * (len(ligne) - 1))][round(x * cotes)], uv, cotes, len(ligne) - 1, normale)

    def objet(self, nom, mat):
        mesh = bpy.data.meshes.new(nom)
        mesh.from_pydata(self.points, [], self.faces)
        couche = mesh.uv_layers.new(name='UVMap')
        for boucle, uv in zip(couche.data, self.uvs):
            boucle.uv = uv
        mesh.materials.append(mat)
        mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
        if self.normales:
            mesh.normals_split_custom_set(self.normales)
        mesh.update()
        obj = bpy.data.objects.new(nom, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def brin(r, feuilles, bois, h, origine, largeur, boites, cote_px):
    """Un brin de la planche, à plat dans le plan XY, la tige partant du bas."""
    c, liane = r['cellule_m'], r['forme'] == 'liane'
    haut = c * (0.99 if liane else 0.70)
    penche = h.uniform(-0.05, 0.05) * c

    def axe(t):
        return origine + Vector((penche * math.sin(t * math.pi) + (0 if liane else penche * t), haut * t, 0))
    rayon = 0.0021 if liane else 0.0028
    bois.tube([axe(t / 12) for t in range(13)], [rayon * (1 if liane else 1 - 0.65 * t / 12) for t in range(13)], 8, lambda x, y: (x, y))
    attaches = []  # position, angle, échelle
    pas = r['feuille_m'] * (0.30 if liane else 0.62 if r['opposees'] else 0.42)
    t, cote = 0.04 if liane else 0.16, 1
    while t < 0.99:
        for s in ((1, -1) if r['opposees'] else (cote,)):
            angle = s * h.uniform(0.85, 1.45) * (1 - 0.35 * t)
            queue = axe(t)
            if liane:  # le lierre porte ses feuilles au bout d'un pétiole, à distance de la tige
                queue = queue + Vector((math.sin(angle), math.cos(angle) * 0.5, 0)) * h.choice((0.012, 0.03, 0.055, 0.08))
                bois.tube([axe(t), axe(t).lerp(queue, 0.5) + Vector((0, 0.004, 0)), queue], [0.0011, 0.0009, 0.0007], 6, lambda x, y: (x, y))
                angle = s * h.uniform(0.3, 2.3)
            attaches.append((queue, angle, h.uniform(0.7, 1.05)))
            if not liane and t < 0.8:  # petit rameau latéral
                long = c * 0.26 * h.uniform(0.75, 1.05) * (1 - 0.35 * t)
                dirige = Vector((math.sin(angle * 0.8), math.cos(angle * 0.8), 0))
                bois.tube([axe(t) + dirige * long * k / 4 for k in range(5)], [0.0014 - 0.0002 * k for k in range(5)], 6, lambda x, y: (x, y))
                for k in (0.45, 0.75, 1.0):
                    d = 0 if k == 1.0 else h.choice((-1, 1)) * h.uniform(0.7, 1.2)
                    attaches.append((axe(t) + dirige * long * k, angle * 0.8 + d, h.uniform(0.7, 0.95)))
        cote = -cote
        t += pas / haut * h.uniform(0.85, 1.15)
    if not liane:
        attaches += [(axe(1), a, h.uniform(0.8, 1)) for a in (0.0, -0.75, 0.75)]
    h.shuffle(attaches)
    for n, (p, angle, echelle) in enumerate(attaches):
        x0, y0, x1, y1 = h.choice(boites)
        lu, lv = (y1 - y0, x1 - x0) if r['queue'] == 'gauche' else (x1 - x0, y1 - y0)
        long = r['feuille_m'] * echelle
        larg = long * lu / lv
        recul = 0.14 if r['queue'] == 'gauche' else 0  # le pétiole du lierre entre dans l'échancrure
        pli, bombe = h.uniform(0.05, 0.22), h.uniform(-0.12, 0.2)
        pose = (Matrix.Translation(p + Vector((0, 0, 0.004 + 0.0011 * n))) @ Matrix.Rotation(-angle, 4, 'Z')
                @ Matrix.Rotation(h.uniform(-0.45, 0.45), 4, 'Y') @ Matrix.Rotation(h.uniform(-0.35, 0.35), 4, 'X'))
        # Garder la feuille dans sa case : la rapprocher de la tige plutôt que la couper.
        coins = [pose @ Vector((x * larg, (y - recul) * long, 0)) for x in (-0.5, 0.5) for y in (0, 1)]
        xs, ys = [q.x - origine.x for q in coins], [q.y - origine.y for q in coins]
        bord = largeur / 2 - 0.004
        dx = max(0, -bord - min(xs)) - max(0, max(xs) - bord)
        dy = max(0, 0.004 - min(ys)) - max(0, max(ys) - (c - 0.004))
        pose = Matrix.Translation((dx, dy, 0)) @ pose

        def uv(u, v):
            if r['queue'] == 'gauche':
                x, y = x0 + v * (x1 - x0), y0 + u * (y1 - y0)
            else:
                x, y = x0 + u * (x1 - x0), y1 - v * (y1 - y0)
            return x / cote_px, 1 - y / cote_px
        feuilles.grille(lambda u, v: pose @ Vector(((u - 0.5) * larg, (v - recul) * long,
                                                    (abs(u - 0.5) * pli - (v - 0.5) ** 2 * bombe + bombe / 4) * long)), uv, 4, 5)


def noeuds(mat):
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()

    def noeud(genre, **valeurs):
        n = t.nodes.new('ShaderNode' + genre)
        for k, v in valeurs.items():
            setattr(n, k, v)
        return n
    return t, noeud, t.links.new


def matiere_cuisson(mat, passe, base, ecorce):
    """Émission directe des valeurs : ni lumière ni courbe de couleur ne modifient la planche."""
    t, noeud, lier = noeuds(mat)
    emission, sortie = noeud('Emission'), noeud('OutputMaterial')

    def image(nom):
        n = noeud('TexImage')
        n.image = bpy.data.images.load(str(base / nom), check_existing=True)
        n.image.colorspace_settings.name = 'Non-Color'
        return n
    feuille = ecorce is None
    if passe == 'couleur':
        if feuille:
            lier(image('feuilles_couleur.png').outputs['Color'], emission.inputs['Color'])
        else:
            coord, etire, bruit, degrade = noeud('TexCoord'), noeud('Mapping'), noeud('TexNoise'), noeud('ValToRGB')
            etire.inputs['Scale'].default_value = (900, 90, 900)
            lier(coord.outputs['Object'], etire.inputs['Vector'])
            lier(etire.outputs['Vector'], bruit.inputs['Vector'])
            lier(bruit.outputs[0], degrade.inputs['Fac'])
            for e, f, place in zip(degrade.color_ramp.elements, (0.45, 1.4), (0.36, 0.64)):
                e.position = place
                e.color = (*(min(1, x * f) for x in ecorce), 1)
            lier(degrade.outputs['Color'], emission.inputs['Color'])
    elif passe == 'normale':
        if feuille:
            relief = noeud('NormalMap')
            lier(image('feuilles_normale.png').outputs['Color'], relief.inputs['Color'])
            sortie_normale = relief.outputs['Normal']
        else:
            sortie_normale = noeud('NewGeometry').outputs['Normal']
        # Vue de dessus : les axes de la scène sont ceux de la planche.
        echelle, ajout = noeud('VectorMath', operation='MULTIPLY'), noeud('VectorMath', operation='ADD')
        echelle.inputs[1].default_value = ajout.inputs[1].default_value = (0.5, 0.5, 0.5)
        lier(sortie_normale, echelle.inputs[0])
        lier(echelle.outputs[0], ajout.inputs[0])
        lier(ajout.outputs[0], emission.inputs['Color'])
    else:
        ao, melange = noeud('AmbientOcclusion', samples=8), noeud('CombineColor')
        ao.inputs['Distance'].default_value = 0.03
        lier(ao.outputs['AO'], melange.inputs[0])
        if feuille:
            lier(image('feuilles_rugosite.png').outputs['Color'], melange.inputs[1])
        else:
            melange.inputs[1].default_value = 0.85
        melange.inputs[2].default_value = float(feuille)  # réserve la translucidité aux feuilles
        lier(melange.outputs[0], emission.inputs['Color'])
    if feuille:
        vide, choix = noeud('BsdfTransparent'), noeud('MixShader')
        lier(image('feuilles_couleur.png').outputs['Alpha'], choix.inputs['Fac'])
        lier(vide.outputs[0], choix.inputs[1])
        lier(emission.outputs[0], choix.inputs[2])
        lier(choix.outputs[0], sortie.inputs['Surface'])
    else:
        lier(emission.outputs[0], sortie.inputs['Surface'])


def cuire(nom, r, dossier, cote):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base = dossier / 'sources' / r['source']
    repere = json.loads((base / 'feuilles.json').read_text(encoding='utf-8'))
    h, c = random.Random(r['graine']), r['cellule_m']
    feuilles, bois = Tas(), Tas()
    for k in range(4):
        x, y = k % 2 * c, (1 - k // 2) * c
        largeur = c * (1 - 2 * BANDE - 0.02) if k == 3 else c
        brin(r, feuilles, bois, h, Vector((x + largeur / 2, y, 0)), largeur, repere['boites'], repere['cote'])
    bande = BANDE * 2 * c
    bois.grille(lambda u, v: Vector((2 * c - bande + u * bande, v * c, 0)), lambda u, v: (u, v), 1, 1)
    mats = {'feuille': bpy.data.materials.new('feuille'), 'bois': bpy.data.materials.new('bois')}
    feuilles.objet('feuilles', mats['feuille'])
    bois.objet('bois', mats['bois'])
    scene = bpy.context.scene
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.location, cam.data.type, cam.data.ortho_scale = (c, c, 2), 'ORTHO', 2 * c
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'CYCLES'
    scene.cycles.device, scene.cycles.use_denoising = 'CPU', False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.transparent_max_bounces = 48
    scene.render.threads_mode, scene.render.threads = 'FIXED', 6
    scene.render.resolution_x = scene.render.resolution_y = cote
    scene.render.film_transparent = True
    scene.render.dither_intensity = 0
    scene.view_settings.view_transform = 'Raw'
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
    for passe in ('couleur', 'normale', 'orm'):
        matiere_cuisson(mats['feuille'], passe, base, None)
        matiere_cuisson(mats['bois'], passe, base, r['ecorce'])
        scene.cycles.samples = 24
        scene.render.filepath = str(base / f'cuite_{passe}.png')
        bpy.ops.render.render(write_still=True)
    print(nom, 'planche cuite', flush=True)


# --- Rameaux et lianes en cartes ---------------------------------------------------------------------
def case_uv(k):
    x, y, l = k % 2 * 0.5, (1 - k // 2) * 0.5, 0.5
    if k == 3:
        l -= BANDE + 0.01
    return lambda u, v: (x + u * l, y + v * 0.5), l / 0.5


def ecorce_uv(x, y):
    return 1 - BANDE * (0.15 + 0.7 * x), 0.02 + 0.46 * (y % 1.0)


def carte(tas, pied, sens, face, taille, k, nx, ny, courbure, normale):
    """Une carte : pied au point d'attache, courbée comme une branche qui ploie."""
    uv, largeur = case_uv(k)
    sens = sens.normalized()
    cote = sens.cross(face).normalized()
    face = cote.cross(sens).normalized()
    tas.grille(lambda u, v: pied + cote * (u - 0.5) * taille * largeur + sens * v * taille
               - face * courbure * taille * (v * v + 0.6 * (2 * u - 1) ** 2 * 0.5), uv, nx, ny, normale)


def rameau(nom, longueur, r, graine, mat, niveau):
    """Rameau montant légèrement vers +X, pivot à la base de la tige, Z vers le haut."""
    h, tas = random.Random(graine), Tas()
    fleche = h.uniform(0.10, 0.18)

    def axe(t):
        return Vector((longueur * t, 0.04 * longueur * math.sin(3 * t), longueur * (0.28 * t - fleche * t * t)))
    centre = axe(0.55) - Vector((0, 0, 0.25 * longueur))

    def normale(p):  # éclairage d'ensemble : la masse réagit comme un volume, pas comme des cartes
        return ((p - centre).normalized() + Vector((0, 0, 0.6))).normalized()
    if niveau < 2:
        pas, cotes = ((5, 3), (3, 3))[niveau]
        rayon = 0.0045 + 0.004 * longueur
        tas.tube([axe(t / pas * 0.92) for t in range(pas + 1)], [rayon * (1 - 0.7 * t / pas) for t in range(pas + 1)], cotes,
                 lambda x, y: ecorce_uv(x, y * 0.98), normale)
    total = 13 + round(longueur * 9)
    garde = (1, 0.62, 0.4)[niveau]
    n = max(4, round(total * garde))
    taille0 = r['cellule_m'] * (1, 1.22, 1.55)[niveau]
    for i in range(n):
        t = 0.14 + 0.80 * i / max(1, n - 1)
        fin = i == n - 1
        avant = (axe(min(1, t + 0.05)) - axe(t - 0.05)).normalized()
        cote = (1 if i % 2 else -1)
        ecart = 0 if fin else cote * h.uniform(0.65, 1.15)
        sens = avant * math.cos(ecart) + Vector((0, 1, 0)) * math.sin(ecart) + Vector((0, 0, h.uniform(-0.12, 0.38)))
        face = Vector((h.uniform(-0.35, 0.35), h.uniform(-0.55, 0.55), 1))
        # La carte du bout est croisée : seule, elle se verrait par la tranche.
        for f in (face, Vector((0.1, 1, 0.35))) if fin else (face,):
            carte(tas, axe(t), sens, f, taille0 * h.uniform(0.72, 1.0) * (1.08 - 0.25 * t), h.randrange(4),
                  *((1, 3), (1, 1), (1, 1))[niveau], h.uniform(0.05, 0.22), normale)
    return tas.objet(nom, mat)


def liane(nom, longueur, r, graine, mat, niveau):
    """Liane pendante : pivot au point d'accroche, descend vers -Z."""
    h, tas = random.Random(graine), Tas()
    a, b = h.uniform(0, 6), h.uniform(0, 6)

    def axe(t):
        d = t * longueur
        return Vector((0.05 * math.sin(d * 1.3 + a) - 0.05 * math.sin(a), 0.04 * math.sin(d * 1.7 + b) - 0.04 * math.sin(b), -d))
    pas = r['cellule_m'] * (0.92, 1.3, 2.0)[niveau]
    n = max(2, math.ceil(longueur / pas))
    def dehors(p):
        return (Vector((p.x, p.y, 0)) * 2 + Vector((0, 0, 0.25))).normalized()
    if niveau == 0:
        s = min(18, max(4, round(longueur * 3)))
        tas.tube([axe(t / s) for t in range(s + 1)], [0.004 * (1 - 0.5 * t / s) for t in range(s + 1)], 3,
                 lambda x, y: ecorce_uv(x, y * 0.98), dehors)
    for i in range(n):
        haut, bas = axe(i / n), axe((i + 1) / n)
        bout = i == n - 1
        tour = h.uniform(0, math.pi)
        for croix in range(2 if niveau < 2 else 1 + (i % 2 == 0)):
            face = Vector((math.cos(tour + croix * math.pi / 2), math.sin(tour + croix * math.pi / 2), 0))
            taille = (haut - bas).length * (1.12 if niveau else 1.08) * (0.9 if bout else 1)
            uv, largeur = case_uv((i + croix * 2 + h.randrange(4)) % 4)
            cote = face.cross(Vector((0, 0, 1)))
            ampleur = r['cellule_m'] * largeur * h.uniform(0.85, 1.05) * (1, 1.05, 1.2)[niveau] * (0.75 if bout else 1)
            lignes = 1 if niveau or longueur > 5 else 2
            tas.grille(lambda u, v: haut + (bas - haut).normalized() * v * taille + cote * (u - 0.5) * ampleur
                       + face * 0.03 * math.sin(v * math.pi), lambda u, v, f=uv: f(u, 1 - v), 1, lignes,
                       lambda p: (Vector((p.x, p.y, 0)) * 2 + face * 0.6 + Vector((0, 0, 0.25))).normalized())
    return tas.objet(nom, mat)


def rameaux(nom, r, dossier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sortie = dossier / 'modeles'
    sortie.mkdir(exist_ok=True)
    for ancien in sortie.glob(f'SM_Quai_{nom}_*.glb'):
        ancien.unlink()
    mat = bpy.data.materials.new(f'M_Quai_{nom}')
    mat.use_backface_culling = False
    faire = liane if r['forme'] == 'liane' else rameau
    lignes = []
    for niveau in range(3):
        ligne = []
        for k, longueur in enumerate(r['longueurs_m']):
            variante = f'{longueur:g}m'.replace('.', '_') if faire is liane else chr(65 + k)
            o = faire(f'SM_Quai_{nom}_{variante}' + (f'_LOD{niveau}' if niveau else ''), longueur, r, r['graine'] * 100 + k, mat, niveau)
            exporter([o], sortie / f'{o.name}.glb')
            ligne.append(o)
        lignes.append(ligne)
    print(nom, [[triangles(o.data) for o in ligne] for ligne in lignes], flush=True)
    apercu([ligne[:1] for ligne in lignes] if faire is liane else lignes, dossier, nom)


if __name__ == '__main__':
    etape, chemin, dossier, *noms = sys.argv[sys.argv.index('--') + 1:]
    spec, dossier = json.loads(Path(chemin).read_text(encoding='utf-8')), Path(dossier).resolve()
    for cle in noms or spec['modeles']:
        if etape == 'cuire':
            cuire(cle, spec['modeles'][cle], dossier, spec['cote'])
        else:
            rameaux(cle, spec['modeles'][cle], dossier)
