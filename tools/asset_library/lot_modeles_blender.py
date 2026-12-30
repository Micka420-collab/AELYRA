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

NIVEAUX = {1: 0.45, 2: 0.16}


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


def separer(obj, attendu):
    """Découpe un maillage qui contient plusieurs plantes côte à côte. Chaque îlot rejoint le pied le plus proche."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    groupes = ilots(bm)
    bas = min(v.co.z for v in bm.verts)
    haut = max(v.co.z for v in bm.verts)
    centres = [sum((v.co for f in g for v in f.verts), Vector()) / sum(len(f.verts) for f in g) for g in groupes]
    etendue = [(min(v.co.z for f in g for v in f.verts), max(v.co.z for f in g for v in f.verts), len(g)) for g in groupes]
    # Une tige part du sol et porte beaucoup de faces.
    tiges = sorted((i for i, e in enumerate(etendue) if e[0] < bas + 0.25 * (haut - bas)), key=lambda i: -(etendue[i][1] - etendue[i][0]))
    pieds = []
    for i in tiges:
        base = min((v.co for f in groupes[i] for v in f.verts), key=lambda c: c.z)
        if all((base.xy - p.xy).length > 0.07 for p in pieds):
            pieds.append(base.copy())
        if len(pieds) == attendu:
            break
    if len(pieds) != attendu:
        raise ValueError(f'{len(pieds)} pieds trouvés, {attendu} attendus')
    pieds.sort(key=lambda p: p.x)
    choix = {}
    for g, c in zip(groupes, centres):
        proche = min(range(attendu), key=lambda k: (c.xy - pieds[k].xy).length)
        for f in g:
            choix[f.index] = proche
    bm.free()
    sorties = []
    for k in range(attendu):
        o = obj.copy()
        o.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(o)
        b = bmesh.new()
        b.from_mesh(o.data)
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if choix[f.index] != k], context='FACES')
        b.to_mesh(o.data)
        b.free()
        renommer(o, f'{obj.name}{chr(65 + k)}')
        sorties.append(o)
    bpy.data.objects.remove(obj, do_unlink=True)
    return sorties


def alleger(source, nom, part):
    """Retire des feuilles entières et agrandit les autres : la masse de la plante reste la même de loin."""
    obj = source.copy()
    obj.data = source.data.copy()
    bpy.context.scene.collection.objects.link(obj)
    renommer(obj, nom)
    but = max(24, int(triangles(source.data) * part))
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    groupes = ilots(bm)
    if len(groupes) >= 12:
        hasard = random.Random(nom)
        petits = [g for g in groupes if len(g) <= but * 0.15]
        hasard.shuffle(petits)
        reste, retires = sum(map(len, groupes)), []
        while petits and reste > but:
            g = petits.pop()
            reste -= len(g)
            retires += g
        if retires:
            facteur = min(1.6, math.sqrt(1 / max(part, 0.05)) ** 0.7)
            for g in petits:
                sommets = {v for f in g for v in f.verts}
                pied = min((v.co for v in sommets), key=lambda c: c.length).copy()
                for v in sommets:
                    v.co = pied + (v.co - pied) * facteur
            bmesh.ops.delete(bm, geom=retires, context='FACES')
    bm.to_mesh(obj.data)
    bm.free()
    compte = triangles(obj.data)
    if compte > but * 1.1:
        seul(obj)
        m = obj.modifiers.new('Moins', 'DECIMATE')
        m.ratio = but / compte
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)
    return obj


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
    cam.data.ortho_scale = max(largeur, (abs(y) + hauteur) * 1.5) * 1.08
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
    bpy.ops.import_scene.gltf(filepath=str(dossier / 'sources' / r['source'] / 'geometrie.gltf'))
    bruts = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    court = {o: o.name.removeprefix(r['source']).strip('_') for o in bruts}
    feuillage = r['genre'] == 'feuillage'
    finis = []
    for variante, motifs in r['objets'].items():
        pris = [o for o in bruts if any(fnmatchcase(court[o], m) for m in motifs)]
        if not pris:
            raise ValueError(f'{nom}{variante} : aucun objet pour {motifs} parmi {sorted(court.values())}')
        obj = fusionner(pris, f'SM_Quai_{nom}_{variante}')
        finis += separer(obj, r['separer']) if 'separer' in r else [obj]
    for o in bruts:
        bpy.data.objects.remove(o, do_unlink=True)
    sortie = dossier / 'modeles'
    sortie.mkdir(exist_ok=True)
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
            ligne = [alleger(o, f'{o.name}_LOD{niveau}', part) for o in finis]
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
