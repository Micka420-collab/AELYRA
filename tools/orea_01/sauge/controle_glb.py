# SPDX-License-Identifier: GPL-3.0-or-later
"""Réimport d'un aperçu du kit avec l'importateur glTF fourni par Blender."""
from pathlib import Path
import bpy
import json
import struct
f=Path('Sauge-03.glb')
raw=f.read_bytes()
assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw))
length=struct.unpack_from('<I',raw,12)[0]
d=json.loads(raw[20:20+length])
assert all(0<=p['material']<len(d['materials']) for m in d['meshes'] for p in m['primitives'])
assert all(a['byteOffset']+a['byteLength']<=d['buffers'][0]['byteLength'] for a in d['bufferViews'])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(f.resolve()))
objs = [a for a in bpy.context.scene.objects if a.type=='MESH']
assert len(objs)==131 and len(set(a.data.name for a in objs))==57
assert all(len(o.data.uv_layers)==2 for o in objs)
assert sum(len(o.data.polygons) for o in objs)==95340
assert len(bpy.data.images)>0
print('OK reimport GLB',len(objs),list(bpy.data.images)[0].size[:])
