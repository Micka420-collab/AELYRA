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
 (here/'heros.log').write_text('\n'.join(report),encoding='utf8')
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

palette.update(json.loads((art/'Source'/'couleurs.json').read_text(encoding='utf8')))
palette.update({'pierre':'d6bc8e','pave':'dfc698','tour':'b69571','ardoise':'275387','bleu':'144293','bronze':'d89331','chene':'40722a','feuille':'86b545','tronc':'58362a','bois':'a2633f','voile':'ffad29','nuit':'142036','eau':'2493a5','ecume':'76dbe2','herbe':'719741','prairie':'7c994f','neige':'e9eff4','roche':'737a83','champ':'709042','pin':'244e3c','chemin':'cda576'})
def surface(k):
 k=str(k).removeprefix('M_')
 if k not in palette:log('unknown',k);return None
 if lib.does_asset_exist('/Game/Orea/Mat/MI_Detail_'+k):return u.load_asset('/Game/Orea/Mat/MI_Detail_'+k)
 return material(k,palette[k],k in 'gold sun brass steel iron plate edge copper tin bronze cuivre dore'.split(),k in 'ghost flame ember spell glass'.split())
def remat(c):
 for j,mat in enumerate(c.static_mesh.get_editor_property('static_materials')):
  mm=surface(mat.get_editor_property('material_slot_name'))
  if mm:c.set_material(j,mm)
def find(n):
 return next((a for a in act.get_all_level_actors()if a.get_actor_label()==n),None)
def getstatic(n,folder='Decor'):
 dest='/Game/Orea/'+folder+'/'+n
 if lib.does_asset_exist(dest+'/'+n):return u.load_asset(dest+'/'+n)
 f=art/'FBX'/(n+'.fbx')
 if not f.exists():raise ValueError(n+' file missing')
 return meshfile(f,dest)[0]
def scenery(n,coll=True):
 a=find('OR_'+n)
 if not a:
  m=getstatic(n)
  a=place(m,'OR_'+n,coll=coll)
  a.set_folder_path('Oréa/Décor')
 c=a.static_mesh_component;remat(c)
 log(n,c.get_num_materials(),a.get_actor_bounds(False))
 return a
def remove_orig(name):
 a=find('AELYRA_'+name)
 if a and a.static_mesh_component.static_mesh.get_name()=='AELYRA_'+name:
  log('replace',name,act.destroy_actor(a))

def base(n):return u.load_asset('/Game/Orea/Acteurs/SK_'+n+'/SK_'+n)
def authored(key,par):
 path='/Game/Orea/Jeu/'+key
 if lib.does_asset_exist(path):return u.load_asset(path)
 factory=u.BlueprintFactory();factory.set_editor_property('parent_class',lib.load_blueprint_class(par))
 return tools.create_asset(key,'/Game/Orea/Jeu',u.Blueprint,factory)
def bindpose(key,src,n):
 bp=authored(key,src)
 cls=bp.generated_class()
 ob=u.get_default_object(cls)
 m=base(n)
 ref=u.load_asset('/Game/Characters/Mannequins/Meshes/SK_Mannequin')
 sk=m.get_editor_property('skeleton')
 if ref and ref!=sk:
  try:
   m.set_editor_property('skeleton',ref);lib.save_loaded_asset(m,False)
  except Exception as e:
   log('set',e)
   sk.add_compatible_skeleton(ref);lib.save_loaded_asset(sk,False)
   if not sk in ref.get_editor_property('compatible_skeletons'):
    ref.add_compatible_skeleton(sk);lib.save_loaded_asset(ref,False)
 log('mesh skeleton',m.skeleton.get_name())
 bp.modify();ob.modify();ob.mesh.modify()
 ob.mesh.set_skeletal_mesh_asset(m)
 for idx,sm in enumerate(m.get_editor_property('materials')):
  ob.mesh.set_material(idx,sm.get_editor_property('material_interface'))
 ob.mesh.set_anim_instance_class(lib.load_blueprint_class('/Game/Variant_Combat/Anims/ABP_Manny_Combat'))
 log('before',ob.mesh.skeletal_mesh_asset,ob.mesh.get_editor_property('anim_class'))
 u.BlueprintEditorLibrary.compile_blueprint(bp)
 ob=u.get_default_object(bp.generated_class())
 log('after',ob.mesh.skeletal_mesh_asset,ob.mesh.get_editor_property('anim_class'))
 lib.save_loaded_asset(bp,False)
 return bp
def bindgame():
 hero=bindpose('BP_Voyageur','/Game/Variant_Combat/Blueprints/BP_CombatCharacter','FactionAube')
 enemy=bindpose('BP_Rival','/Game/Variant_Combat/Blueprints/AI/BP_CombatEnemy','FactionNuit')
 gm=authored('BP_Gardes','/Game/Variant_Combat/Blueprints/BP_CombatGameMode')
 gm.modify();ob=u.get_default_object(gm.generated_class());ob.modify()
 ob.set_editor_property('default_pawn_class',hero.generated_class())
 u.BlueprintEditorLibrary.compile_blueprint(gm);lib.save_loaded_asset(gm,False)
 log('pawn',u.get_default_object(gm.generated_class()).get_editor_property('default_pawn_class'))
 ws=w.get_world_settings()
 ws.modify();ws.set_editor_property('default_game_mode',gm.generated_class())
 log('mode',ws.get_editor_property('default_game_mode'))
 return enemy


for path in ('/Game/Input/IMC_Default','/Game/Variant_Combat/Input/IMC_Combat'):
 im=u.load_asset(path)
 ks=im.get_editor_property('default_key_mappings')
 log('input',path,str(ks)[:1350])
 log('keys',[d for d in dir(ks) if not d.startswith('_')][:45])
try:
 enemy=bindgame()
 log('bound')
except Exception:log(traceback.format_exc())
log('save',lev.save_current_level())
log('PIE',[i for i in dir(u.UnrealEditorSubsystem) if 'world' in i], [i for i in dir(u.EditorLevelLibrary)if 'world' in i])
log('montage',u.EnhancedInputLocalPlayerSubsystem.inject_input_vector_for_action.__doc__)
log('local', [i for i in dir(u)if 'local_player_subsystem' in i])
log('geo',[i for i in dir(u) if i in ('BrushBuilder','CubeBuilder','Brush','BrushEditingLibrary','NavigationSystemV1','AddBoxVolumeTool')])
log('clock',u.SystemLibrary.get_frame_count())
