# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrôle d'un export local dans un processus Blender vide."""
import bpy as b,json,math
from pathlib import Path
plan=json.loads(Path('layout.json').read_text())
tri=json.loads(Path('triangles.json').read_text())
files=list(Path('FBX').glob('SM_Sauge_*.fbx'))
assert len(files)==len(tri)==len({r[0] for r in plan})
assert len(tri)==70 and len(plan)==150 and sum(tri[r[0]] for r in plan)<=100000
lights=json.loads(Path('lumieres.json').read_text())
assert len(lights)==len({l['name'] for l in lights})==10
assert all(len(l['position_m'])==3 and l['radius_m']>0 and l['power_blender']>0 for l in lights)
def row(n):return next(r for r in plan if r[0]==n)
assert row('Cheminee')[1:3]==row('Atre')[1:3]
assert all(math.isfinite(x) for r in plan for x in r[1:5])
b.ops.wm.read_factory_settings(use_empty=True)
for path in sorted(files):
 n=path.stem[9:]
 b.ops.import_scene.fbx(filepath=str(path.resolve()),use_image_search=False)
 a,=b.context.selected_objects
 me=a.data;me.calc_loop_triangles()
 assert len(me.uv_layers)==2,n
 assert all(-.0001<=c<=1.0001 for uv in me.uv_layers[1].data for c in uv.uv),n
 assert len(me.loop_triangles)==tri[n],n
 uv=me.uv_layers.active.data
 for face in me.loop_triangles:
  p,q,r=[uv[j].uv for j in face.loops]
  assert abs((q-p).cross(r-p))>1e-14,n
 assert me.uv_layers and len(me.materials)>0,n
 assert all(-.0001<=c<=1.0001 for uv in me.uv_layers.active.data for c in uv.uv),n
 assert all(math.isfinite(c) for v in me.vertices for c in v.co),n
 assert all(t.area>1e-12 for t in me.loop_triangles),n
 if n=='Porte':
  assert abs(a.dimensions.x-1.44)<.02 and abs(min(v.co.x for v in me.vertices))<.01
 if n=='Dalle':assert abs(a.dimensions.x-9.998)<.001
print('OK',len(files),'FBX',len(plan),'instances',sum(tri[r[0]] for r in plan),'triangles')
