import unreal as u, pathlib, json, traceback
here=pathlib.Path(__file__).resolve().parent
art=here.parents[1]/'assets'/'blender'/'orea_01'
lib=u.EditorAssetLibrary
sub=u.get_editor_subsystem
act=sub(u.EditorActorSubsystem)
lev=sub(u.LevelEditorSubsystem)
sms=sub(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools()
V=u.Vector
R=u.Rotator
report=[]
def log(*s):
 msg=' '.join(map(str,s));u.log('OREA '+msg);report.append(msg)
 (here/'audit.log').write_text('\n'.join(report),encoding='utf8')
def prop(o,k,v):
 try:o.set_editor_property(k,v)
 except Exception as e:log(k,str(e)[:230])
def meshfile(path,target,combine=True):
 t=u.AssetImportTask()
 cfg=u.FbxImportUI()
 for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=True,import_textures=False,import_animations=False,automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH).items():prop(cfg,k,v)
 data=cfg.get_editor_property('static_mesh_import_data')
 for k,v in dict(combine_meshes=combine,auto_generate_collision=False,generate_lightmap_u_vs=False,transform_vertex_to_absolute=True,convert_scene=True,convert_scene_unit=True).items():prop(data,k,v)
 for k,v in dict(filename=str(path),destination_path=target,automated=True,save=True,replace_existing=True,options=cfg,factory=u.FbxFactory()).items():prop(t,k,v)
 tools.import_asset_tasks([t])
 assets=[u.load_asset(p)for p in t.get_editor_property('imported_object_paths')]
 meshes=[m for m in assets if isinstance(m,u.StaticMesh)]
 if not meshes:meshes=[a for a in map(u.load_asset,lib.list_assets(target)) if isinstance(a,u.StaticMesh)]
 log(path.name,'import',len(meshes))
 return meshes
def spawn(cls,name,x,y,z,yaw=0):
 a=act.spawn_actor_from_class(cls,V(x,y,z),R(roll=0,pitch=0,yaw=yaw))
 if not a:raise RuntimeError('Cannot spawn '+name)
 a.set_actor_label(name)
 return a
def place(m,name,x=0,y=0,z=0,yaw=0,coll=True):
 a=spawn(u.StaticMeshActor,name,x,y,z,yaw)
 c=a.static_mesh_component;c.set_static_mesh(m)
 if coll:
  body=m.get_editor_property('body_setup')
  prop(body,'collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
  c.set_collision_profile_name('BlockAll')
  lib.save_loaded_asset(m,False)
 else:a.set_actor_enable_collision(False)
 return a
lev.load_level('/Game/Orea/L_Quai')
for a in act.get_all_level_actors():
 log('entity',a.get_actor_label(),a.get_actor_location())
 if isinstance(a,u.StaticMeshActor):
  m=a.static_mesh_component.static_mesh
  log('collision',m.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))
  for idx,sm in enumerate(m.get_editor_property('static_materials')):
   log(idx,sm.get_editor_property('material_slot_name'),sm.get_editor_property('material_interface'))
log('assets',len(lib.list_assets('/Game/Orea')))
log('trace',u.SystemLibrary.line_trace_single(sub(u.UnrealEditorSubsystem).get_editor_world(),V(-15100,240,8400),V(-15100,240,7500),u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[],u.DrawDebugTrace.NONE,True))
log('done')
