import unreal as u
import traceback, pathlib, time
def detail_session():
 folder=pathlib.Path(__file__).resolve().parent
 tick_start=time.monotonic()
 last=[0]
 def note(message):
  with (folder/'direct.log').open('a',encoding='utf8') as f:f.write(time.strftime('%H:%M:%S ')+message+'\n')
  u.log('Oréa : '+message)
 todo=['textures','monde','animaux','pnj','import_perso','equip','combats','verification','tirage','visite','jeu','retouche1','retouche2','retouche3','retouche4','retouche5','retouche6','retouche7','retouche8']
 def update(dt):
  now=time.monotonic()
  if now-last[0]<1.5:return
  last[0]=now
  if now-tick_start>3400 or (folder/'termine.ok').exists():
   u.unregister_slate_post_tick_callback(handle);note('Session terminée');return
  if now-tick_start<5:return
  if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
  if not world or world.get_name()!='L_Quai':return
  for stage in todo[:]:
   script=folder/(stage+'.py')
   if not script.exists() or not (folder/(stage+'.ok')).exists():continue
   todo.remove(stage)
   note('Début '+stage)
   try:
    code=script.read_text(encoding='utf-8-sig')
    exec(compile(code,str(script),'exec'),{'__file__':str(script),'__name__':'__main__'})
    note('Fin '+stage)
   except Exception:note(traceback.format_exc())
   break
 handle=u.register_slate_post_tick_callback(update)
 note('Vue de travail prête')
detail_session()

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
 (here/'quai.log').write_text('\n'.join(report),encoding='utf8')
def prop(o,k,v):
 try:o.set_editor_property(k,v)
 except Exception as e:log(k,str(e)[:230])
def meshfile(path,target,combine=True):
 t=u.AssetImportTask()
 cfg=u.FbxImportUI()
 for k,v in dict(import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,import_animations=False,automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH).items():prop(cfg,k,v)
 data=cfg.get_editor_property('static_mesh_import_data')
 for k,v in dict(combine_meshes=combine,auto_generate_collision=False,generate_lightmap_u_vs=False,build_nanite=False,transform_vertex_to_absolute=True,convert_scene=True,convert_scene_unit=True).items():prop(data,k,v)
 for k,v in dict(filename=str(path),destination_path=target,automated=True,save=True,replace_existing=False,options=cfg,factory=u.FbxFactory()).items():prop(t,k,v)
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

palette={'granite':'686c70','plaque':'82878a','ombre':'3c4248','ventre':'9a9181','mousse':'748744','herbe':'859954','prairie':'8caa6f','pierre':'d3be96','pave':'e1ceaa','ardoise':'365779','bleu':'1b5099','bronze':'d59534','cuivre':'348880','voile':'f3a448','chene':'68863d','feuille':'9cab50','pin':'326357','tronc':'654131','bois':'96613f','terre':'774e36','eau':'378d9c','ecume':'80d6d7','ivoire':'f5ddb1','nuit':'1b2435','toit':'ae5a35','chemin':'d3ad79','dore':'d3ac50','champ':'8a994c','roche':'818487','neige':'e1e9ed','tour':'b9aa89','petale':'927ba5'}
ed=u.MaterialEditingLibrary
def material(k,c,met=False,glow=False):
 path='/Game/Orea/Mat'
 key='MI_'+k
 if lib.does_asset_exist(path+'/'+key):return u.load_asset(path+'/'+key)
 base='M_Or' if met else 'M_Lueur' if glow else 'M_Monde'
 if not lib.does_asset_exist(path+'/'+base):
  b=tools.create_asset(base,path,u.Material,u.MaterialFactoryNew())
  prop(b,'two_sided',True)
  ed.set_material_usage(b,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
  e=ed.create_material_expression(b,u.MaterialExpressionVectorParameter,-500,-120)
  prop(e,'parameter_name','Albedo')
  prop(e,'default_value',u.LinearColor(0.5,0.5,0.5,1.0))
  ed.connect_material_property(e,'',u.MaterialProperty.MP_BASE_COLOR)
  if glow:ed.connect_material_property(e,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
  for i,(p,v)in enumerate([(u.MaterialProperty.MP_METALLIC,.55 if met else .0),(u.MaterialProperty.MP_ROUGHNESS,.29 if met else .73)]):
   f=ed.create_material_expression(b,u.MaterialExpressionConstant,-320,105*i+80);prop(f,'r',v)
   ed.connect_material_property(f,'',p)
  ed.recompile_material(b)
  lib.save_loaded_asset(b,False)
 else:b=u.load_asset(path+'/'+base)
 mi=tools.create_asset(key,path,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 ed.set_material_instance_parent(mi,b)
 ed.set_material_instance_vector_parameter_value(mi,'Albedo',u.LinearColor(*[(v/255.)**2.2 for v in bytes.fromhex(c)],1.))
 ed.update_material_instance(mi);lib.save_loaded_asset(mi,False)
 return mi
def colorize(m):
 for idx,sm in enumerate(m.get_editor_property('static_materials')):
  k=str(sm.get_editor_property('material_slot_name')).removeprefix('M_')
  if k not in palette:log('unknown',k);continue
  mat=material(k,palette[k],k in 'gold sun brass steel iron plate edge copper tin bronze cuivre dore'.split(),k in 'ghost flame ember spell glass'.split())
  m.set_material(idx,mat)
 lib.save_loaded_asset(m,False)
def trace(x,y,z=78):
 w=sub(u.UnrealEditorSubsystem).get_editor_world()
 for ch in [u.TraceTypeQuery.TRACE_TYPE_QUERY1,u.TraceTypeQuery.TRACE_TYPE_QUERY2]:
  tr=u.SystemLibrary.line_trace_single(w,V(x*100,-y*100,(z+2)*100),V(x*100,-y*100,(z-3)*100),ch,True,[],u.DrawDebugTrace.NONE,True)
  if tr:
   log('hit',x,y,str(tr)[:255]);return True
 log('no hit',x,y)
 return False

def view(x,y,z,yaw,pitch,shot=''):
 sub(u.UnrealEditorSubsystem).set_level_viewport_camera_info(V(x*100,-y*100,z*100),R(roll=0,pitch=pitch,yaw=yaw))
 act.set_selected_level_actors([])
 if shot:u.AutomationLibrary.take_high_res_screenshot(1200,675,str(art/'Tests'/(shot+'.png')))
def snap(name):
 u.AutomationLibrary.take_high_res_screenshot(1200,675,str(art/'Tests'/(name+'.png')))
w=sub(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(w,'Interchange.FeatureFlags.Import.FBX 0')

for x,y in [(-151,-2),(-135,0),(-115,-11),(-84,-18),(-45,-28),(50,-40)]:trace(x,y)
for a in act.get_all_level_actors():
 if isinstance(a,u.DirectionalLight):
  a.set_actor_rotation(R(pitch=-33,yaw=-38,roll=0),False)
  c=a.get_component_by_class(u.DirectionalLightComponent)
  prop(c,'intensity',5.2);prop(c,'light_color',u.Color(255,235,201,255))
 if isinstance(a,u.ExponentialHeightFog):
  c=a.get_component_by_class(u.ExponentialHeightFogComponent)
  prop(c,'fog_density',.037);prop(c,'fog_height_falloff',.17);prop(c,'start_distance',1800.)
  prop(c,'fog_inscattering_luminance',u.LinearColor(.285,.406,.566,1.))
 if isinstance(a,u.SkyLight):
  c=a.get_component_by_class(u.SkyLightComponent)
  prop(c,'intensity',1.33)
view(-154,-4,80.14,9,2,'Quai02')
log('save',lev.save_current_level())
log('nodes', [n for n in dir(u.BlueprintEditorLibrary)if 'node' in n or 'pin' in n])
log('commands', [n for n in dir(u)if 'blueprint' in n.lower() and 'librar' in n.lower()])
