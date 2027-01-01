# SPDX-License-Identifier: GPL-3.0-or-later
"""GLB texturé du kit, sans extension obligatoire. Exécuter sur le .blend produit."""
from pathlib import Path
import json
import struct
import bpy

root = Path.cwd()
target = root / 'Sauge-05.glb'
if target.exists():
    raise FileExistsError(target)
atlas = bpy.data.images.get('Matieres.png')
if not atlas or not atlas.packed_file:
    raise RuntimeError("Placer Matieres.png à côté de maison.py et régénérer le kit")
bin_data = bytearray()
views, accessors, materials, meshes, nodes = [], [], [], [], []


def block(data):
    while len(bin_data) % 4:
        bin_data.append(0)
    views.append(dict(buffer=0, byteOffset=len(bin_data), byteLength=len(data)))
    bin_data.extend(data)
    return len(views) - 1


def stream(values, kind, bounds=False):
    width = len(values[0])
    pack = struct.Struct('<' + 'f' * width).pack
    index = block(b''.join(pack(*row) for row in values))
    spec = dict(bufferView=index, componentType=5126, count=len(values), type=kind)
    if bounds:
        spec.update(min=list(map(min, zip(*values))), max=list(map(max, zip(*values))))
    accessors.append(spec)
    return len(accessors) - 1


# Teintes linéaires de la version de consultation. Relief et patine restent dans Blender.
tints = {
    'Charpente': [.54,.6,.7], 'Cedre': [1,.93,.9], 'Chene': [1,1,1],
    'Enduit': [.95,.92,.95], 'Calcaire': [.78,.76,.76], 'Ardoise': [.53,.6,.76],
    'Patine': [.32,.99,.87], 'Nuit': [.41,.48,.62], 'Canard': [.64,.77,.8],
    'Noyer': [.91,.98,1], 'Granit': [.56,.54,.56],
}
bot = bpy.data.images.get('Botanique.png')
if not bot or not bot.packed_file:
    raise RuntimeError("Placer Botanique.png à côté de maison.py et régénérer le kit")
extra = bpy.data.images.get('Rivage.png')
if not extra or not extra.packed_file:
    raise RuntimeError("Placer Rivage.png à côté de maison.py et régénérer le kit")
image_views = [block(im.packed_file.data) for im in (atlas, bot, extra)]
for mat in bpy.data.materials:
    name = mat.name
    pbr = dict(metallicFactor=.77 if name in ('Fer', 'Laiton') else 0,
               roughnessFactor=.37 if name in ('Fer', 'Laiton') else .68,
               baseColorFactor=list(mat.diffuse_color))
    entry = dict(name=name, doubleSided=True, pbrMetallicRoughness=pbr)
    if name in tints:
        pbr.update(baseColorTexture=dict(index=0, texCoord=1), baseColorFactor=tints[name]+[1])
    if name in ('Botanique','Rivage'):
        pbr.update(baseColorTexture=dict(index=1 if name=='Botanique' else 2, texCoord=1), baseColorFactor=[1,1,1,1])
        entry.update(alphaMode='MASK', alphaCutoff=.38)
    if name == 'Verre':
        pbr.update(baseColorFactor=[.1,.145,.16,.29], roughnessFactor=.19)
        entry['alphaMode'] = 'BLEND'
    if name == 'Feu':
        entry['emissiveFactor'] = [1,.53,.13]
    materials.append(entry)


def yup(p):
    return p.x, p.z, -p.y


objects = [o for o in bpy.context.scene.objects if o.type == 'MESH']
seen = {}
total = 0
for obj in objects:
    me = obj.data
    me.calc_loop_triangles()
    total += len(me.loop_triangles)
    if me.name not in seen:
        seen[me.name] = len(meshes)
        primitives = []
        groups = {}
        for face in me.loop_triangles:
            groups.setdefault(face.material_index, []).extend(face.loops)
        for slot, loops in groups.items():
            pos = [yup(me.vertices[me.loops[j].vertex_index].co) for j in loops]
            normals = [yup(me.corner_normals[j].vector) for j in loops]
            attrs = dict(POSITION=stream(pos, 'VEC3', True), NORMAL=stream(normals, 'VEC3'))
            for channel in (0,1):
                layer = me.uv_layers[channel].data
                uv = [(layer[j].uv.x, 1-layer[j].uv.y) for j in loops]
                attrs['TEXCOORD_'+str(channel)] = stream(uv, 'VEC2')
            primitives.append(dict(attributes=attrs, material=bpy.data.materials.find(me.materials[slot].name)))
        meshes.append(dict(name=me.name, primitives=primitives))
    node = dict(name=obj.name, mesh=seen[me.name], translation=yup(obj.location),
                extras=dict(zone=obj.get('zone','')))
    q = obj.rotation_euler.to_quaternion()
    node['rotation'] = [q.x,q.z,-q.y,q.w]
    nodes.append(node)
assert len(nodes)==150 and len(meshes)==70 and total<=100000
# Intensité artistique pour le GLB de consultation. Aucun étalonnage photométrique.
ext = 'KHR_lights_punctual'
lights = []
for obj in bpy.context.scene.objects:
    if obj.type != 'LIGHT' or obj.data.type != 'POINT':
        continue
    idx = len(lights)
    lights.append(dict(name=obj.name, type='point', color=list(obj.data.color),
                       intensity=obj.data.energy*1.35, range=4.5))
    nodes.append(dict(name=obj.name, translation=yup(obj.location),
                      extensions={ext: dict(light=idx)}))
assert len(lights)==10
doc = dict(extensionsUsed=[ext], extensions={ext: dict(lights=lights)}, asset=dict(version='2.0', generator='AELYRA Sauge 05'), scene=0,
           scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes,
           meshes=meshes, materials=materials, textures=[dict(source=i) for i in range(3)],
           images=[dict(bufferView=image_view, mimeType='image/png') for image_view in image_views],
           buffers=[dict(byteLength=len(bin_data))], bufferViews=views, accessors=accessors)
header = json.dumps(doc, separators=(',',':')).encode()
header += b' '*(-len(header)%4)
with target.open('xb') as f:
    f.write(struct.pack('<4sII', b'glTF', 2, 28+len(header)+len(bin_data)))
    for tag, data in [(b'JSON',header),(b'BIN\0',bin_data)]:
        f.write(struct.pack('<I4s',len(data),tag))
        f.write(data)
print('OK GLB',len(nodes)-len(lights),len(meshes),total,len(lights),'lights')
