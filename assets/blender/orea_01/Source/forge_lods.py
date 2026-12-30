"""Oréa • Réduction des personnages articulés juste avant leur export FBX.

Chaque niveau part du maillage original. Les quatre objets indépendants sont
liés à la scène pour l'export. Le code appelant les libère après usage.
"""
from array import array
from math import isfinite

import bpy
import bmesh


BUDGETS = (49_800, 26_000, 9_000, 2_000)


def _bounds(mesh):
    """Enveloppe locale au repos, indépendante de la pose courante du rig."""
    coords = array('f', [0.0]) * (3 * len(mesh.vertices))
    mesh.vertices.foreach_get("co", coords)
    if not coords or not all(map(isfinite, coords)):
        raise ValueError("Géométrie vide ou coordonnées non finies")
    return [(min(coords[i::3]), max(coords[i::3])) for i in range(3)]


def _triangulate(mesh):
    if len(mesh.loops) == 3 * len(mesh.polygons):
        return
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        ngons = [f for f in bm.faces if len(f.verts) > 3]
        bmesh.ops.triangulate(bm, faces=ngons, quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()


def _bindings(obj):
    return (
        tuple(m.object for m in obj.modifiers if m.type == 'ARMATURE'),
        tuple(s.material for s in obj.material_slots),
        tuple(g.name for g in obj.vertex_groups),
        tuple(layer.name for layer in obj.data.uv_layers),
    )


def _check(source, obj, level, before):
    mesh = obj.data
    count = len(mesh.polygons)
    if not 0 < count <= BUDGETS[level] or len(mesh.loops) != 3 * count:
        raise ValueError(f"{obj.name} • nombre de triangles invalide ({count})")
    if any(f.area <= 0. for f in mesh.polygons):
        raise ValueError(f"{obj.name} • triangle plat")
    if obj.parent != source.parent or obj.matrix_basis != source.matrix_basis or (
            obj.matrix_parent_inverse != source.matrix_parent_inverse):
        raise ValueError(f"{obj.name} • parent ou transformation modifié")
    if _bindings(obj) != _bindings(source):
        raise ValueError(f"{obj.name} • armature, matériau, groupe ou canal UV perdu")
    groups = len(obj.vertex_groups)
    for vertex in mesh.vertices:
        weights = vertex.groups
        valid = all(g.group < groups and 0 <= g.weight <= 1.00001 for g in weights)
        if not valid or abs(sum(g.weight for g in weights) - 1.) > .001:
            raise ValueError(f"{obj.name} • poids invalides au sommet {vertex.index}")
    uv0 = array('f', [0.0]) * (len(mesh.loops) * 2)
    mesh.uv_layers[0].uv.foreach_get('vector', uv0)
    if not all(map(isfinite, uv0)):
        raise ValueError(f"{obj.name} • coordonnées UV non finies")
    after = _bounds(mesh)
    scale = max(high - low for low, high in before)
    # Contrôler chaque côté de la silhouette plutôt que la seule hauteur.
    delta = max(abs(a - b) for old, new in zip(before, after) for a, b in zip(old, new))
    if scale <= 0 or delta > scale * (.008, .015, .034, .065)[level]:
        raise ValueError(f"{obj.name} • variation de silhouette excessive ({delta:g} m)")


def _reduce(obj, limit):
    mesh = obj.data
    count = len(mesh.loops) - 2 * len(mesh.polygons)
    if count > limit:
        mod = obj.modifiers.new(name="Oréa • Géométrie au repos", type='DECIMATE')
        # Réduire avant déformation, sans appliquer l'armature ou sa pose.
        if len(obj.modifiers) > 1:
            obj.modifiers.move(len(obj.modifiers) - 1, 0)
        mod.decimate_type = 'COLLAPSE'
        mod.use_collapse_triangulate = True
        mod.ratio = (limit - 4) / count
        with bpy.context.temp_override(object=obj, active_object=obj):
            if 'FINISHED' not in bpy.ops.object.modifier_apply(modifier=mod.name):
                raise RuntimeError(f"Réduction impossible sur {obj.name}")
    _triangulate(obj.data)


def prepare(obj):
    """Retourner LOD0 à LOD3, sans changer l'original, la sélection ou la pose."""
    if obj.type != 'MESH' or obj.mode != 'OBJECT' or not obj.data.polygons:
        raise ValueError("Personnage attendu en mode Objet")
    if not obj.vertex_groups or not obj.data.uv_layers or obj.data.shape_keys:
        raise ValueError("Groupe de poids et UV0 requis, sans clés de forme")
    before = _bounds(obj.data)
    levels = []
    try:
        for index, budget in enumerate(BUDGETS):
            copy = obj.copy()
            levels.append(copy)
            copy.data = obj.data.copy()
            copy.name = f"{obj.name}_LOD{index}"
            copy.data.name = copy.name
            bpy.context.scene.collection.objects.link(copy)
            # Une décimation suffit généralement. La borne gère les arrondis
            # en cas d'arêtes difficiles sans jamais dépasser trois passes.
            for attempt in range(3):
                _reduce(copy, budget - 8 * attempt)
                if len(copy.data.polygons) <= budget:
                    break
            copy.select_set(False)
            _check(obj, copy, index, before)
        return levels
    except Exception:
        for copy in reversed(levels):
            mesh = copy.data
            bpy.data.objects.remove(copy, do_unlink=True)
            if mesh != obj.data and not mesh.users:
                bpy.data.meshes.remove(mesh)
        raise
