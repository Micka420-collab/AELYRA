# SPDX-License-Identifier: GPL-3.0-or-later
"""Relever les dimensions et le budget réels du kit local, sans enregistrer la scène."""
from pathlib import Path
from collections import Counter
import hashlib
import json

import bpy

plan = json.loads(Path("layout.json").read_text())
counts = Counter(line[0] for line in plan)
catalogue = []
for mesh in bpy.data.meshes:
    if mesh.name not in counts:
        continue
    asset = Path("FBX") / ("SM_Sauge_" + mesh.name + ".fbx")
    assert asset.is_file()
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers.active.data
    zero_area = 0
    for tri in mesh.loop_triangles:
        a, b, c = [uv[index].uv for index in tri.loops]
        if abs((b-a).cross(c-a)) < 1e-14:
            zero_area += 1
    assert zero_area == 0, (mesh.name, zero_area)
    bounds = [[round(op(vertex.co[i] for vertex in mesh.vertices), 5)
               for i in range(3)] for op in (min, max)]
    catalogue.append({
        "id": asset.stem, "fbx": asset.as_posix(), "type": "static_mesh",
        "sha256": hashlib.sha256(asset.read_bytes()).hexdigest(),
        "bytes": asset.stat().st_size, "instances": counts[mesh.name],
        "triangles": len(mesh.loop_triangles), "bounds_local_m": bounds,
        "slots": [mat.name for mat in mesh.materials],
        "zones": sorted({row[5] for row in plan if row[0] == mesh.name}),
        "ue_verified": False
    })
assert len(catalogue) == len(counts)
target = Path("inventaire.json")
target.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2), encoding="utf-8")
print("OK", len(catalogue), "modèles inventoriés")
