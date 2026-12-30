# SPDX-License-Identifier: GPL-3.0-or-later
"""Géométrie d'un lot, dans Blender en arrière-plan : échelle, pivot, niveaux de détail, collisions, GLB et aperçus.

    blender --background --factory-startup --python-exit-code 1 --python lot_modeles_blender.py -- SPEC DOSSIER [Nom ...]
"""
from fnmatch import fnmatchcase
import json
import math
from pathlib import Path
import random
import sys

import bpy  # avant bmesh, que le module bpy fournit
import bmesh
from mathutils import Vector
from mathutils.kdtree import KDTree

NIVEAUX = {1: 0.45, 2: 0.16}
SURFACE_MIN = 0.65  # part de la surface de feuillage qu'un niveau de détail doit garder


def seul(obj):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def triangles(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def fusionner(objets, nom):
    """Un seul maillage, transformations appliquées, triangulé, pivot au centre de la base."""
    bpy.ops.object.select_all(action='DESELECT')
    copies = []
    for o in objets:
        c = o.copy()
        c.data = o.data.copy()
        c.parent = None
        c.matrix_world = o.matrix_world.copy()
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        copies.append(c)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    seul(obj)
    m = obj.modifiers.new('Tri', 'TRIANGULATE')
    m.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    while len(obj.data.uv_layers) > 1:
        obj.data.uv_layers.remove(obj.data.uv_layers[-1])
    renommer(obj, nom)
    return obj


def renommer(obj, nom):
    obj.name = obj.data.name = nom
    if obj.name != nom:
        raise ValueError('nom déjà pris ' + nom)


def poser(obj, feuillage):
    """Objet solide : posé sur son point bas. Plante : pivot au collet, pour que la base reste sous terre."""
    xs, ys, zs = zip(*(v.co for v in obj.data.vertices))
    bas = min(zs)
    if feuillage:
        pied = [v.co for v in obj.data.vertices if v.co.z <= bas + 0.08 * (max(zs) - bas)]
        centre = sum(pied, Vector()) / len(pied)
        base = Vector((centre.x, centre.y, bas))
    else:
        base = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, bas))
    for v in obj.data.vertices:
        v.co -= base
    obj.data.update()


def ilots(bm):
    vus, sortie = set(), []
    for depart in bm.faces:
        if depart in vus:
            continue
        vus.add(depart)
        pile, ilot = [depart], []
        while pile:
            f = pile.pop()
            ilot.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g not in vus:
                        vus.add(g)
                        pile.append(g)
        sortie.append(ilot)
    return sortie


def rattacher(groupes, departs):
    """Chaque îlot rejoint la plante dont une partie déjà rattachée est la plus proche, de proche en proche."""
    points = [[v.co for v in {v for f in g for v in f.verts}] for g in groupes]
    choix = {}
    meilleur = {i: (math.inf, None) for i in range(len(groupes))}
    for k, i in enumerate(departs):
        meilleur[i] = (-1.0, k)
    while meilleur:
        i = min(meilleur, key=lambda j: meilleur[j][0])
        choix[i] = k = meilleur.pop(i)[1]
        arbre = KDTree(len(points[i]))
        for n, c in enumerate(points[i]):
            arbre.insert(c, n)
        arbre.balance()
        for j, (distance, _) in list(meilleur.items()):
            if distance >= 0:
                d = min(arbre.find(c)[2] for c in points[j])
                if d < distance:
                    meilleur[j] = (d, k)
    return choix


def separer(obj, attendu):
    """Découpe un maillage qui contient plusieurs plantes côte à côte."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    groupes = ilots(bm)
    zs = [v.co.z for v in bm.verts]
    seuil = min(zs) + 0.25 * (max(zs) - min(zs))
    pieds = []
    for i, g in enumerate(groupes):
        sommets = [v.co for f in g for v in f.verts]
        base = min(sommets, key=lambda c: c.z)
        if base.z < seuil:
            pieds.append((max(c.z for c in sommets) - base.z, i, base.copy()))
    departs = []
    for _, i, base in sorted(pieds, key=lambda x: -x[0]):
        if len(departs) < attendu and all((base.xy - c.xy).length > 0.07 for _, c in departs):
            departs.append((i, base))
    if len(departs) != attendu:
        raise ValueError(f'{len(departs)} pieds trouvés, {attendu} attendus')
    departs.sort(key=lambda x: x[1].x)
    par_ilot = rattacher(groupes, [i for i, _ in departs])
    choix = {f.index: par_ilot[i] for i, g in enumerate(groupes) for f in g}
    bm.free()
    sorties = []
    for k in range(attendu):
        o = copie(obj, f'{obj.name}{chr(65 + k)}')
        b = bmesh.new()
        b.from_mesh(o.data)
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if choix[f.index] != k], context='FACES')
        b.to_mesh(o.data)
        b.free()
        sorties.append(o)
    bpy.data.objects.remove(obj, do_unlink=True)
    return sorties


def copie(source, nom):
    obj = source.copy()
    obj.data = source.data.copy()
    bpy.context.scene.collection.objects.link(obj)
    renommer(obj, nom)
    return obj


def surface(obj):
    return sum(p.area for p in obj.data.polygons)


def eclaircir(obj, but):
    """Herbe : retire des brins entiers et élargit les autres d'autant : même masse vue de loin."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    groupes = ilots(bm)
    random.Random(obj.name).shuffle(groupes)
    reste, retires = sum(map(len, groupes)), []
    while len(groupes) > 6 and reste > but:
        g = groupes.pop()
        reste -= len(g)
        retires += g
    facteur = min(4.0, (len(retires) + reste) / reste)
    for g in groupes:
        # Élargir seulement dans le plan du brin, en travers : ni la hauteur ni la courbure ne changent.
        sommets = {v for f in g for v in f.verts}
        pied, bout = min((v.co.copy() for v in sommets), key=lambda c: c.length), max((v.co.copy() for v in sommets), key=lambda c: c.length)
        normale = g[0].normal
        travers = max((sum((f.normal * (1 if f.normal.dot(normale) >= 0 else -1) * f.calc_area() for f in g), Vector())
                       .cross(bout - pied)), Vector((1e-9, 0, 0)), key=lambda v: v.length).normalized()
        milieu = sum((v.co for v in sommets), Vector()) / len(sommets)
        for v in sommets:
            v.co += travers * (v.co - milieu).dot(travers) * (facteur - 1)
    bmesh.ops.delete(bm, geom=retires, context='FACES')
    bm.to_mesh(obj.data)
    bm.free()


def reduire(obj, but):
    compte = triangles(obj.data)
    if compte > but:
        seul(obj)
        m = obj.modifiers.new('Moins', 'DECIMATE')
        m.ratio = but / compte
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)


def alleger(source, nom, but, brins=False):
    """Allège sans dégarnir : si la surface de feuillage tombe sous SURFACE_MIN, garde plus de triangles."""
    brins = brins and triangles(source.data) >= 600  # une herbe isolée a trop peu de brins pour en retirer
    total, plafond = surface(source), triangles(source.data) * 0.8
    while True:
        obj = copie(source, nom)
        if brins:
            eclaircir(obj, but)
        else:
            reduire(obj, but)
        part = surface(obj) / total
        if part >= SURFACE_MIN and obj.dimensions.z >= 0.8 * source.dimensions.z:
            return obj
        bpy.data.objects.remove(obj, do_unlink=True)
        but *= 1.25
        if but > plafond:
            raise ValueError(f'{nom} : impossible d’alléger sans dégarnir ({part:.2f})')


def enveloppe(obj):
    """Collision convexe simple, assez proche de la forme pour marcher et s'appuyer dessus."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    r = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    garder = {g for g in r['geom'] if isinstance(g, bmesh.types.BMFace)}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in garder], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    mesh = bpy.data.meshes.new('ucx')
    bm.to_mesh(mesh)
    bm.free()
    ucx = bpy.data.objects.new('ucx', mesh)
    bpy.context.scene.collection.objects.link(ucx)
    if triangles(mesh) > 60:
        seul(ucx)
        m = ucx.modifiers.new('Moins', 'DECIMATE')
        m.ratio = 60 / triangles(mesh)
        bpy.ops.object.modifier_apply(modifier=m.name)
        # La réduction peut creuser la forme : une seconde enveloppe garantit la convexité.
        bm = bmesh.new()
        bm.from_mesh(ucx.data)
        r = bmesh.ops.convex_hull(bm, input=bm.verts[:])
        garder = {g for g in r['geom'] if isinstance(g, bmesh.types.BMFace)}
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in garder], context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(ucx.data)
        bm.free()
    renommer(ucx, f'UCX_{obj.name}_00')
    return ucx


def exporter(objets, chemin):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    provisoire = chemin.with_name(chemin.stem + '.part.glb')
    bpy.ops.export_scene.gltf(filepath=str(provisoire), export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=False, export_animations=False, export_materials='EXPORT',
                              export_texcoords=True, export_normals=True, export_tangents=False)
    provisoire.replace(chemin)


def matiere_apercu(mat, dossier):
    """Couleur et découpe seulement : l'aperçu contrôle UV, matériaux et silhouette."""
    racine = dossier / 'textures-modeles' / ('T_' + mat.name.removeprefix('M_'))
    mat.use_nodes = True
    n = mat.node_tree.nodes
    principal = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    image = n.new('ShaderNodeTexImage')
    image.image = bpy.data.images.load(str(racine) + '_Couleur.png', check_existing=True)
    mat.node_tree.links.new(image.outputs['Color'], principal.inputs['Base Color'])
    if image.image.channels == 4:
        mat.node_tree.links.new(image.outputs['Alpha'], principal.inputs['Alpha'])
    principal.inputs['Roughness'].default_value = 0.75


def apercu(lignes, dossier, nom):
    """Rendu processeur : une rangée par niveau de détail."""
    scene = bpy.context.scene
    for o in list(scene.objects):
        o.hide_render = True
    x, largeur, hauteur, vus = 0.0, 0.0, 0.0, set()
    y = 0.0
    for ligne in lignes:
        x, fond = 0.0, 0.0
        for o in ligne:
            o.hide_render = False
            dx, dy, dz = o.dimensions
            bas = Vector(o.bound_box[0])
            o.location = (x - bas.x, y - bas.y, 0)
            x += dx * 1.12 + 0.02
            fond, hauteur = max(fond, dy), max(hauteur, dz)
            for m in o.data.materials:
                if m and m.name not in vus:
                    vus.add(m.name)
                    matiere_apercu(m, dossier)
        largeur = max(largeur, x)
        y -= fond * 1.1 + hauteur * 0.9
    centre = Vector((largeur / 2, y / 2, hauteur / 3))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    scene.collection.objects.link(cam)
    direction = Vector((0.0, -1.0, 0.62)).normalized()
    cam.location = centre + direction * 50
    cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO'
    bpy.context.view_layer.update()
    vers = cam.matrix_world.inverted()
    coins = [vers @ (o.matrix_world @ Vector(c)) for ligne in lignes for o in ligne for c in o.bound_box]
    xs, ys = [c.x for c in coins], [c.y for c in coins]
    cam.location += cam.matrix_world.to_3x3() @ Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0))
    cam.data.ortho_scale = max(max(xs) - min(xs), (max(ys) - min(ys)) * 1.5) * 1.06
    scene.camera = cam
    soleil = bpy.data.objects.new('soleil', bpy.data.lights.new('soleil', 'SUN'))
    soleil.data.energy, soleil.rotation_euler = 3.2, (0.8, 0.25, 0.5)
    scene.collection.objects.link(soleil)
    monde = bpy.data.worlds.new('monde')
    monde.use_nodes = True
    monde.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.47, 0.52, 1)
    scene.world = monde
    scene.render.engine = 'CYCLES'
    scene.cycles.device, scene.cycles.samples = 'CPU', 12
    scene.cycles.use_denoising = False
    scene.render.threads_mode, scene.render.threads = 'FIXED', 4
    scene.render.resolution_x, scene.render.resolution_y = 960, 640
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'JPEG'
    (dossier / 'apercus').mkdir(exist_ok=True)
    scene.render.filepath = str(dossier / 'apercus' / f'modele-{nom}.jpg')
    bpy.ops.render.render(write_still=True)


def modele(nom, r, dossier):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(dossier / 'sources' / r['source'] / 'geometrie.gltf'),
                              merge_vertices=r['genre'] == 'feuillage')
    bruts = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    court = {o: o.name.removeprefix(r['source']).strip('_') for o in bruts}
    feuillage = r['genre'] == 'feuillage'
    finis = []
    for variante, motifs in r['objets'].items():
        pris = [o for o in bruts if any(fnmatchcase(court[o], m) for m in motifs)]
        if not pris:
            raise ValueError(f'{nom}{variante} : aucun objet pour {motifs} parmi {sorted(court.values())}')
        if variante == 'Debris':  # pièces livrées une par une, à disperser librement
            finis += [fusionner([o], f'SM_Quai_{nom}_{variante}{k:02d}') for k, o in enumerate(sorted(pris, key=court.get), 1)]
            continue
        obj = fusionner(pris, f'SM_Quai_{nom}_{variante}')
        finis += separer(obj, r['separer']) if 'separer' in r else [obj]
    for o in bruts:
        bpy.data.objects.remove(o, do_unlink=True)
    sortie = dossier / 'modeles'
    sortie.mkdir(exist_ok=True)
    for ancien in sortie.glob(f'SM_Quai_{nom}_*.glb'):
        ancien.unlink()
    for k, o in enumerate(finis):
        if triangles(o.data) > r.get('triangles_max', math.inf):
            nom_final, brut = o.name, o
            renommer(brut, 'brut')
            finis[k] = alleger(brut, nom_final, r['triangles_max'])
            bpy.data.objects.remove(brut, do_unlink=True)
    lignes = [finis]
    for obj in finis:
        poser(obj, feuillage)
        if feuillage:
            exporter([obj], sortie / f'{obj.name}.glb')
        else:
            ucx = enveloppe(obj)
            exporter([obj, ucx], sortie / f'{obj.name}.glb')
            bpy.data.objects.remove(ucx, do_unlink=True)
    if feuillage:
        for niveau, part in NIVEAUX.items():
            ligne = [alleger(o, f'{o.name}_LOD{niveau}', triangles(o.data) * part, r.get('brins', False)) for o in finis]
            for o in ligne:
                exporter([o], sortie / f'{o.name}.glb')
            lignes.append(ligne)
    print(nom, [[triangles(o.data) for o in ligne] for ligne in lignes], flush=True)
    apercu(lignes, dossier, nom)


if __name__ == '__main__':
    arguments = sys.argv[sys.argv.index('--') + 1:]
    spec, dossier = json.loads(Path(arguments[0]).read_text(encoding='utf-8')), Path(arguments[1]).resolve()
    for cle in arguments[2:] or spec['modeles']:
        modele(cle, spec['modeles'][cle], dossier)
