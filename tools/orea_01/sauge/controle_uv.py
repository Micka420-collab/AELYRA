# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrôle 2D des UV par axes séparateurs, avec tolérance de 1e-7 unité UV."""
import bpy
import math


def axes(tri):
    for (x, y), (a, b) in zip(tri, tri[1:] + tri[:1]):
        yield b-y, x-a


def intersection(first, second):
    for u, v in axes(first):
        low, high = sorted([u*x + v*y for x, y in first])[::2]
        p, q = sorted([u*x + v*y for x, y in second])[::2]
        if min(high, q) - max(low, p) <= 1e-7 * math.hypot(u, v):
            return False
    return True


def overlaps(mesh):
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers.active.data
    boxes = []
    for face in mesh.loop_triangles:
        tri = [tuple(uv[i].uv) for i in face.loops]
        x, y = zip(*tri)
        boxes.append((min(x), max(x), min(y), max(y), tri))
    active = []
    count = 0
    for x0, x1, y0, y1, tri in sorted(boxes):
        active = [old for old in active if old[0] > x0]
        for _, lo, hi, other in active:
            if lo < y1 and hi > y0 and intersection(tri, other) and intersection(other, tri):
                count += 1
        active.append((x1, y0, y1, tri))
    return count


meshes = [m for m in bpy.data.meshes if m.users and m.uv_layers]
assert len(meshes) == 67
import json
from pathlib import Path
for source in json.loads(Path('lumieres.json').read_text()):
    obj = bpy.data.objects[source['name']]
    assert obj.type == 'LIGHT' and obj.data.type == 'POINT'
    assert all(abs(a-b)<1e-5 for a,b in zip(obj.location,source['position_m']))
    assert abs(obj.data.energy-source['power_blender'])<1e-5
errors = {m.name: n for m in meshes if (n := overlaps(m))}
assert not errors, errors
print("OK - 67 modèles, aucun recouvrement UV détecté")
