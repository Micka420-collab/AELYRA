# SPDX-License-Identifier: GPL-3.0-or-later
"""Réimport d'un aperçu du kit avec l'importateur glTF fourni par Blender."""
from pathlib import Path
import bpy
import json
import struct
f=Path('Sauge-05.glb')
raw=f.read_bytes()
assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw))
length=struct.unpack_from('<I',raw,12)[0]
d=json.loads(raw[20:20+length])
assert all(0<=p['material']<len(d['materials']) for m in d['meshes'] for p in m['primitives'])
assert all(a['byteOffset']+a['byteLength']<=d['buffers'][0]['byteLength'] for a in d['bufferViews'])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(f.resolve()))
ext='KHR_lights_punctual'
assert len(d['extensions'][ext]['lights'])==10
assert sorted(n['extensions'][ext]['light'] for n in d['nodes'] if 'extensions' in n)==list(range(10))
assert sum(o.type=='LIGHT' for o in bpy.context.scene.objects)==10
objs = [a for a in bpy.context.scene.objects if a.type=='MESH']
assert len(objs)==150 and len(set(a.data.name for a in objs))==70
assert all(len(o.data.uv_layers)==2 for o in objs)
assert sum(len(o.data.polygons) for o in objs)==99592
assert len(bpy.data.images)==len(d['images'])==3
foliage, = [m for m in d['materials'] if m['name']=='Botanique']
assert foliage['alphaMode']=='MASK' and foliage['alphaCutoff']==.38
assert foliage['pbrMetallicRoughness']['baseColorTexture']==dict(index=1, texCoord=1)
assert d['textures'][1]['source']==1
extra, = [m for m in d['materials'] if m['name']=='Rivage']
assert extra['alphaMode']=='MASK' and extra['alphaCutoff']==.38
assert extra['pbrMetallicRoughness']['baseColorTexture']==dict(index=2, texCoord=1)
assert d['textures'][2]['source']==2
assert all(tuple(im.size)==(1254,1254) for im in bpy.data.images)
print('OK reimport GLB',len(objs),list(bpy.data.images)[0].size[:])
