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
 (here/'textures.log').write_text('\n'.join(report),encoding='utf8')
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
# Matériaux procéduraux de surface et vent dans le repère du monde.
def custom(b,x,y,code,links):
 k=ed.create_material_expression(b,u.MaterialExpressionCustom,x,y)
 inputs=[]
 for nm in links:
  inp=u.CustomInput();inp.set_editor_property('input_name',nm);inputs.append(inp)
 k.set_editor_property('inputs',inputs)
 k.set_editor_property('code',code)
 for nm,a in links.items():
  if not ed.connect_material_expressions(a,'',k,nm):raise ValueError(nm)
 return k
noise="""
struct FieldOrea {
float hash21(float2 p){float3 s=frac(float3(p.xyx)*float3(.1031,.1030,.0973));s+=dot(s,s.yzx+33.33);return frac((s.x+s.y)*s.z);}
float sample2(float2 p){float2 a=floor(p);float2 f=frac(p);f=f*f*(3.-2.*f);return lerp(lerp(hash21(a),hash21(a+float2(1,0)),f.x),lerp(hash21(a+float2(0,1)),hash21(a+1.),f.x),f.y);}
};
FieldOrea n;
float2 uv=Coord.xy;
float grain=n.sample2(uv*244.);
float bas=n.sample2(uv*.74)*.45+n.sample2(uv*3.1)*.25+n.sample2(uv*11.)*.16+n.sample2(uv*33.)*.14;
float2 q=uv*float2(2.4,4.7);
float shade=.51+.72*bas+.2*grain;
"""
types={
 'Fibre':"""
 float w=uv.x*38.+n.sample2(uv*float2(6.7,1.3))*1.09+.5*n.sample2(uv*float2(25.,2.8));
 float stripe=n.sample2(float2(w*3.,uv.y*1.1));
 float fibre=n.sample2(float2(w*10.,uv.y*6.));
 float crack=pow(1.-n.sample2(float2(w*16.,uv.y*2.)),6.);
 float id=n.hash21(float2(floor((uv.x*2.+185.)/.468),floor(uv.y*.43)));
 shade*=.415+.39*stripe+.34*fibre+.285*id-.34*crack+.077*cos(w*5.);
 """,
 'Dalle':"""
 q=uv*float2(2.62,4.38);q.x+=.51*floor(q.y);q+=.048*(grain-.5)+.043*(bas-.5);
 float2 f=abs(frac(q)-.5);
 float edgeD=.5-max(f.x,f.y);
 float line=smoothstep(.002,.047,edgeD);
 float h=n.hash21(floor(q));
 shade*=lerp(.43,.75+.4*h,line)+.085*smoothstep(.06,.046,abs(edgeD));
 """,
 'Roche':"""
 shade*=.67+.76*n.sample2(uv*6.+bas*3.)+.24*(grain-.52);
 """,
 'Frondaison':"""
 shade*=.7+.66*n.sample2(uv*2.6+bas);
 """,
 'Etoffe':"""
 shade*=.974+.055*sin(uv.x*515.)*sin(uv.y*433.);
 """,
 'Onde':"""
 shade*=.71+.28*sin(uv.y*15.+T*3.4+bas*8.)+.31*bas;
 """,
 'Ardoise':"""
 shade*=.72+.35*n.sample2(uv*11.);
 """
}
wind={'Frondaison':(4.4,1.59),'Etoffe':(8.,1.43),'Onde':(1.5,2.4)}
def parent_for(style):
 key='M_OR_'+style
 dest='/Game/Orea/Mat'
 if lib.does_asset_exist(dest+'/'+key):return u.load_asset(dest+'/'+key)
 mat=tools.create_asset(key,dest,u.Material,u.MaterialFactoryNew())
 prop(mat,'two_sided',True)
 col=ed.create_material_expression(mat,u.MaterialExpressionVectorParameter,-1160,0)
 col.set_editor_property('parameter_name','Albedo')
 col.set_editor_property('default_value',u.LinearColor(.3,.4,.5,1.0))
 coord=ed.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-1160,232)
 tim=ed.create_material_expression(mat,u.MaterialExpressionTime,-1160,488)
 c=custom(mat,-645,23,noise+types[style]+'\nreturn Pigment.rgb*clamp(shade,.27,1.47);',{'Pigment':col,'Coord':coord,'T':tim})
 ed.connect_material_property(c,'',u.MaterialProperty.MP_BASE_COLOR)
 if style in wind:
  scale,freq=wind[style]
  wpos=ed.create_material_expression(mat,u.MaterialExpressionWorldPosition,-1160,790)
  offset=custom(mat,-645,595,"float3 p=Pos.xyz*.01;float phase=p.x*.91+p.y*.63+p.z*.89+T*"+str(freq)+";return float3(sin(phase)+.29*sin(phase*2.35),.53*cos(phase*1.37),.29*sin(phase*1.77))*"+str(scale)+";",{'Pos':wpos,'T':tim})
  ed.connect_material_property(offset,'',u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
 prop(mat,'dithered_lod_transition',True)
 ed.recompile_material(mat);lib.save_loaded_asset(mat,False)
 return mat
def swatch(k,style):
 inst='MI_Detail_'+k;dest='/Game/Orea/Mat'
 if lib.does_asset_exist(dest+'/'+inst):return
 b=parent_for(style)
 mi=tools.create_asset(inst,dest,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 ed.set_material_instance_parent(mi,b)
 ed.set_material_instance_vector_parameter_value(mi,'Albedo',u.LinearColor(*[(v/255.)**2.2 for v in bytes.fromhex(palette[k])],1.))
 ed.update_material_instance(mi);lib.save_loaded_asset(mi,False)
for k,group in [('Fibre','plank plank2 bark wood oak bois tronc'),('Dalle','pave pierre tour'),('Roche','limestone rock pale sand granite plaque roche'),('Frondaison','mousse herbe feuillage leaf lichen lime moss spring fern sage olive daisy flower petal reed grass chene feuille'),('Etoffe','flame voile'),('Onde','eau ecume'),('Ardoise','ardoise roof navy shingle')]:
 for wkey in group.split():
  if wkey in palette:swatch(wkey,k)
 log(k,'ok')
for actor in act.get_all_level_actors():
 if actor.get_actor_label().startswith('OR_') and isinstance(actor,u.StaticMeshActor):remat(actor.static_mesh_component)
log('save',lev.save_current_level())
view(-148.4,-5.1,79.91,7,5,'Shader')
