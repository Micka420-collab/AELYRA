def active(ob):
 bpy.ops.object.select_all(action='DESELECT')
 bpy.context.view_layer.objects.active=ob;ob.select_set(True)
def unwrap(ob):
 me=ob.data
 uv=me.uv_layers.new(name='Surface') if not me.uv_layers else me.uv_layers[0]
 for f in me.polygons:
  dim=max(range(3),key=lambda j:abs(f.normal[j]))
  a,b=[(1,2),(0,2),(0,1)][dim]
  for i in f.loop_indices:
   co=me.vertices[me.loops[i].vertex_index].co
   uv.data[i].uv=(co[a]*.5,co[b]*.5)
def fbx(n,ob,rig=None,anim=False,multi=False):
 active(ob)
 if rig:rig.select_set(True);bpy.context.view_layer.objects.active=rig
 bpy.ops.export_scene.fbx(filepath=str(root/'FBX'/(n+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},use_mesh_modifiers=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',use_triangles=True,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=anim,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=multi,bake_anim_simplify_factor=.06,bake_anim_force_startend_keying=True)
def done(m,bevel=.0):
 ob=m.assemble()
 obj=scene_assets[m.name][0]
 if bevel:
  active(obj)
  md=obj.modifiers.new('Chanfrein','BEVEL');md.width=bevel;md.segments=2;md.limit_method='ANGLE';md.angle_limit=.75;md.use_clamp_overlap=True;md.harden_normals=True
  bpy.ops.object.modifier_apply(modifier=md.name)
 unwrap(obj);fbx(m.name,obj)
 print(m.name,len(obj.data.polygons),flush=True)
 return obj
def save_blend(n):
 bpy.ops.object.select_all(action='DESELECT')
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.clip_end=4500;sp.overlay.show_overlays=False;sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True
   sp.region_3d.view_location=(-130,-3,81) if n!='Acteurs' else (0,0,1);sp.region_3d.view_distance=40 if n!='Acteurs' else 12
 bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/(n+'.blend')),compress=True)
