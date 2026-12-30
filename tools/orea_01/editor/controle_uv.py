# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • Réserver un atlas UV1 pour le contrôle des exports FBX.

Le canal UV0 conserve ses projections par matériau. UV1 est un atlas technique
par triangle, sans prétention de continuité ni de densité de texels uniforme.
"""
from array import array
from math import ceil, isfinite, isqrt, sqrt
import bmesh


def atlas(obj):
    """Trianguler sur place en conservant les sommets, puis remplir et relire UV1."""
    if obj.type != 'MESH' or obj.mode != 'OBJECT':
        raise ValueError('Maillage en mode Objet requis')
    mesh = obj.data
    layers = mesh.uv_layers
    if not mesh.polygons or not layers:
        raise ValueError('Un maillage doté de faces et d’un canal UV0 est requis')
    if (len(layers) > 1 and layers[1].name != 'Atlas') or layers[0].name == 'Atlas':
        raise ValueError('Le canal UV1 ou le nom Atlas est déjà réservé')
    if mesh.users > 1:
        raise ValueError('Isoler le maillage avant de lui affecter un atlas')
    n_verts = len(mesh.vertices)
    n = len(mesh.loops) - 2 * len(mesh.polygons)
    if n < 1:
        raise ValueError('Maillage sans triangle')
    if n != len(mesh.polygons):
        # La triangulation n’insère aucun sommet. BMesh transporte les attributs
        # de coin (UV0) et les poids d’armature avec les sommets d’origine.
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            faces = [f for f in bm.faces if len(f.verts) > 3]
            bmesh.ops.triangulate(bm, faces=faces, quad_method='FIXED', ngon_method='EAR_CLIP')
            if len(bm.faces) != n or len(bm.verts) != n_verts:
                raise ValueError('Triangulation incohérente')
            bm.to_mesh(mesh)
            mesh.update()
        finally:
            bm.free()
    if len(mesh.polygons) != n or len(mesh.loops) != 3*n:
        raise ValueError('Nombre inattendu de faces ou de coins')

    active = layers.active_index
    render = next((i for i, layer in enumerate(layers) if layer.active_render), 0)
    if len(layers) == 1:
        layers.new(name='Atlas', do_init=False)
    layers.active_index = active
    layers[render].active_render = True
    target = layers[1]
    if target.name != 'Atlas':
        raise RuntimeError('Création de UV1 impossible')

    cells = (n+1)//2
    side = isqrt(cells-1)+1
    rows = ceil(cells/side)
    # Deux triangles opposés par cellule. Les deux demi-plans sont séparés
    # par une bande vide, et chaque bord extérieur est en retrait de 1/16.
    a = 1/16
    corners = ((a,a), (1-3*a,a), (a,1-3*a))
    motifs = (corners, tuple((1-u,1-v) for u,v in corners))
    values = array('f', [0.0]) * (6*n)
    for t in range(n):
        y, x = divmod(t//2, side)
        for j, (u,v) in enumerate(motifs[t%2]):
            pos = 6*t+2*j
            values[pos] = (x+u)/side
            values[pos+1] = (y+v)/rows
    target.uv.foreach_set('vector', values)
    mesh.update()

    # Preuve sur les valeurs relues de Blender en float32. Tout triangle
    # appartient à l’intérieur strict de sa demi-cellule par convexité.
    actual = array('f', [0.0]) * (6*n)
    target.uv.foreach_get('vector', actual)
    area = 0.0
    edge = diag = smallest = 1.0
    for t in range(n):
        y, x = divmod(t//2, side)
        uv = actual[6*t:6*t+6]
        p,q,r,s,h,k = uv
        signed = ((r-p)*(k-q) - (s-q)*(h-p))*0.5
        if not isfinite(signed) or signed <= 0:
            raise ValueError(f'Triangle UV dégénéré ou inversé {t}')
        area += signed
        smallest = min(smallest, signed)
        for i in (0,2,4):
            u,v = uv[i]*side-x, uv[i+1]*rows-y
            border = min(u, v, 1-u, 1-v)
            diagonal = (u+v-1) if t%2 else (1-u-v)
            if border < a*0.99 or diagonal < 2*a*0.99:
                raise ValueError(f'Coin {i//2} du triangle {t} hors de sa demi-cellule UV')
            edge = min(edge, border)
            diag = min(diag, diagonal)
    return {
        'triangles': n,
        'vertices': n_verts,
        'uv_channels': [l.name for l in layers],
        'atlas_index': 1,
        'coverage_pct': round(area*100, 5),
        'min_area_uv': smallest,
        'grid': [side, rows],
        'proof': {
            'method': 'strict_half_cell_float32',
            'triangles_checked': n,
            'overlaps': 0,
            'min_cell_inset_uv': edge/max(side, rows),
            'min_pair_separation_uv': min(2*edge/max(side, rows), 2*diag/sqrt(side**2 + rows**2)),
        },
    }
