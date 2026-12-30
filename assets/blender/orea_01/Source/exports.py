(root/'FBX'/'Clips').mkdir(exist_ok=True)
import mathutils
def armature(m,obj):
 active(obj)
 arm=bpy.data.armatures.new('Squelette_'+m.name)
 rig=bpy.data.objects.new('Armature',arm);m.group.objects.link(rig)
 rig.show_in_front=True;arm.display_type='STICK'
 rig.animation_data_create()
 active(rig);bpy.ops.object.mode_set(mode='EDIT')
 bones=[]
 for k,j,p in m.bones:
  b=arm.edit_bones.new(k);b.head=Vector(p)*100;b.tail=b.head+Vector((0,8,0));bones.append(b)
  if j>=0:b.parent=bones[j]
 bpy.ops.object.mode_set(mode='OBJECT')
 obj.data.transform(Matrix.Scale(100,4));obj.parent=rig
 mod=obj.modifiers.new('Articulations','ARMATURE');mod.object=rig
 actions=[]
 for key,(seconds,seq) in m.clips.items():
  act=bpy.data.actions.new(m.name+'_'+key);act.use_fake_user=True
  rig.animation_data.action=act
  for i,sample in enumerate(seq):
   f=round(30*seconds*i/(len(seq)-1))
   for pb,vals in zip([rig.pose.bones[k]for k,j,p in m.bones],sample):
    pb.rotation_mode='XYZ';pb.rotation_euler=vals[:3]
    pb.location=Vector(vals[3:])*100 if len(vals)>3 else Vector((0,0,0))
    pb.keyframe_insert('rotation_euler',frame=f,group=pb.name)
    if len(vals)>3:pb.keyframe_insert('location',frame=f,group=pb.name)
  actions.append(act)
  rig.animation_data.action=None
 def choose(a):
  rig.animation_data.action=a
  if hasattr(a,'slots') and a.slots:rig.animation_data.action_slot=a.slots[0]
  sc.frame_start=0;sc.frame_end=int(a.frame_range[1]);sc.frame_set(0)
 for act in actions:
  choose(act);fbx('Clips/'+act.name,obj,rig,True)
 choose(actions[0]);fbx('SK_'+m.name,obj,rig,True)
 rig.name='RIG_'+m.name
 return rig
for i,(n,(obj,m)) in enumerate(scene_assets.items()):
 if not m.bones:continue
 sc.unit_settings.scale_length=.01
 unwrap(obj)
 rig=armature(m,obj)
 rig.scale=(.01,)*3;rig.location=((i%5)*2.65-4.5,(i//5)*3,0)
 sc.unit_settings.scale_length=1
for i,(n,(obj,m)) in enumerate(scene_assets.items()):
 if not m.bones:obj.location=((i%8)*1.61-5.64,6.1+(i//8)*2.03,1)
sc.frame_start=0;sc.frame_end=100;sc.frame_set(0)
save_blend('Acteurs')
print('BIBLIOTHEQUE OK',flush=True)
if (root/'Tests'/'SKM_Quinn_Simple.fbx').exists():include('liaison')
