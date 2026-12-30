from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[2]/'assets'/'blender'/'orea_01'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(root/'Tests'/'SKM_Quinn_Simple.fbx'),use_anim=False,ignore_leaf_bones=False)
for o in bpy.context.scene.objects:
 print(o.name,o.type,list(o.scale),list(o.dimensions))
 if o.type=='ARMATURE':
  for b in o.data.bones:
   if b.name.startswith(('root','pelvis','spine','neck','head','clavicle','upperarm','lowerarm','hand','thigh','calf','foot','ball','index_01')) and not ('twist' in b.name or 'corrective' in b.name):
    print(b.name,[(round(f,4)) for f in o.matrix_world@b.head_local],[(round(f,4)) for f in o.matrix_world@b.tail_local])
import numpy
print('numpy',numpy.__version__)
