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
 (here/'import_ue.log').write_text('\n'.join(report),encoding='utf8')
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
def run():
 log('start',u.SystemLibrary.get_engine_version(),art)
 world=sub(u.UnrealEditorSubsystem).get_editor_world()
 u.SystemLibrary.execute_console_command(world,'Interchange.FeatureFlags.Import.FBX 0')
 target='/Game/Orea/L_Quai'
 if lib.does_asset_exist(target):raise RuntimeError('Existing level protected')
 if not lev.new_level(target):raise RuntimeError('New level failed')
 for key in ('Titan','Vallee'):
  mesh=meshfile(art/'Blender'/('AELYRA_'+key+'.fbx'),'/Game/Orea/'+key)
  for m in mesh:
   a=place(m,m.get_name())
   log('placed',m.get_name(),a.get_actor_bounds(False))
 sun=spawn(u.DirectionalLight,'Soleil',-15000,-7000,18300)
 sun.set_actor_rotation(R(pitch=-42,yaw=37,roll=0),False)
 lc=sun.get_component_by_class(u.DirectionalLightComponent)
 lc.set_mobility(u.ComponentMobility.MOVABLE)
 prop(lc,'intensity',6.5);prop(lc,'atmosphere_sun_light',True)
 sky=spawn(u.SkyLight,'Ciel',0,0,18800)
 sk=sky.get_component_by_class(u.SkyLightComponent)
 sk.set_mobility(u.ComponentMobility.MOVABLE);prop(sk,'real_time_capture',True)
 spawn(u.SkyAtmosphere,'Atmosphère',0,0,0)
 spawn(u.ExponentialHeightFog,'Brume',0,0,2900)
 spawn(u.PlayerStart,'Arrivée au quai',-15100,240,7930,8)
 cam=spawn(u.CameraActor,'Vue du quai',-15900,50,8060,7)
 cam.set_actor_rotation(R(roll=0,pitch=-4,yaw=7),False)
 sub(u.UnrealEditorSubsystem).set_level_viewport_camera_info(V(-15900,50,8060),R(roll=0,pitch=-4,yaw=7))
 mode=lib.load_blueprint_class('/Game/Variant_Combat/Blueprints/BP_CombatGameMode')
 log('mode',mode)
 if mode:prop(sub(u.UnrealEditorSubsystem).get_editor_world().get_world_settings(),'default_game_mode',mode)
 log('saved',lev.save_current_level(),target)
 log('loaded',lev.load_level(target),'count',len(act.get_all_level_actors()))
try:run()
except:log(traceback.format_exc());raise
