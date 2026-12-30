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
 (here/'integration.log').write_text('\n'.join(report),encoding='utf8')
def prop(o,k,v):
 try:o.set_editor_property(k,v)
 except Exception as e:log(k,str(e)[:230])

for path in ['/Game/Variant_Combat/Blueprints/BP_CombatCharacter','/Game/Variant_Combat/Blueprints/AI/BP_CombatEnemy','/Game/Variant_Combat/Blueprints/BP_CombatGameMode']:
 try:
  obj=u.get_default_object(lib.load_blueprint_class(path))
  log(path,obj)
  if hasattr(obj,'mesh'):
   log(obj.mesh.skeletal_mesh_asset,obj.mesh.get_editor_property('anim_class'),obj.mesh.get_editor_property('relative_location'),obj.mesh.get_editor_property('relative_rotation'))
  if hasattr(obj,'get_default_pawn_class_for_controller'):log(obj.get_editor_property('default_pawn_class'))
 except:log(traceback.format_exc())
for t in ['BlueprintEditorLibrary','SubobjectDataSubsystem','SkeletalMeshEditorSubsystem','SkeletalMesh','LevelEditorSubsystem','EditorUtilitySubsystem','AnimSequence','Blueprint','FbxAnimSequenceImportData','EditorActorSubsystem','StaticMeshEditorSubsystem']:
 log(t,[n for n in dir(getattr(u,t)) if any(k in n for k in ['compile','function','member','bone','graph','anim','socket','material','physics','lod','simulate','play','subobject','editor_asset','export','collision','build','reimport','component'])])
for t in ('SKM_Quinn_Simple','SKM_Manny_Simple'):
 task=u.AssetExportTask();task.object=u.load_asset('/Game/Characters/Mannequins/Meshes/'+t)
 task.filename=str(art/'Tests'/(t+'.fbx'));task.automated=True;task.prompt=False;task.replace_identical=True;task.exporter=u.SkeletalMeshExporterFBX()
 task.options=u.FbxExportOption();prop(task.options,'level_of_detail',False)
 log('bind source',t,u.Exporter.run_asset_export_task(task))
log('done')
u.AutomationLibrary.take_high_res_screenshot(1200,675,str(art/'Tests'/'Quai01.png'))