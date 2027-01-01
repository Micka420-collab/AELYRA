"""Construit ou contrôle la maison dans un Blueprint d'acteur, sans ouvrir de carte."""
from pathlib import Path
import json
import math
import unreal as ue

project=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if project.name!='AelyraOrea-Astra':
    raise RuntimeError("Copie de travail incorrecte")
root=project/'Saved'/'Sauge-05'
folder='/Game/Orea/Astra/Sauge05'
name='BP_MaisonSauge05'
lib=ue.EditorAssetLibrary
def read(n):
    return json.loads((root/'Kit'/(n+'.json')).read_text(encoding="utf-8"))
plan,lights,inv=map(read,('layout','lumieres','inventaire'))
assert len(plan)==150 and len(lights)==10 and len(inv)==70
models={}
for item in inv:
    key=item['id']
    assert key.startswith('SM_Sauge_') and key.isidentifier()
    mesh=lib.load_asset(folder+'/'+key)
    assert mesh and mesh.get_num_triangles(0)==item['triangles']
    models[key[9:]]=mesh

# Déduire le repère à partir de deux pièces dissymétriques de l'export.
def sign(key,axis,minimum):
    box=models[key].get_bounding_box()
    v=getattr(box.min,axis)+getattr(box.max,axis)
    assert abs(v)>minimum, (key,v)
    return 1 if v>0 else -1
sx=sign('Porte','x',130)
sy=sign('Dalle','y',700)
assert sx*sy==-1
def location(x,y,z):
    return ue.Vector(sx*x*100,sy*y*100,z*100)
def tag(index,label):
    return 'Sauge_%03d_%s' % (index,label)

ss=ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
if not ss:
    raise RuntimeError("Sous-système d'édition de composants indisponible")
fn=ue.SubobjectDataBlueprintFunctionLibrary
def components():
    return [(h,fn.get_object_for_blueprint(fn.get_data(h),bp))
            for h in ss.k2_gather_subobject_data_for_blueprint(bp)]
created=not lib.does_asset_exist(folder+'/'+name)
if created:
    factory=ue.BlueprintFactory()
    factory.set_editor_property('parent_class',ue.Actor)
    bp=ue.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,ue.Blueprint,factory)
    assert bp
    parent=next(h for h,o in components() if isinstance(o,ue.SceneComponent))
    def component(kind,ident,pos):
        params=ue.AddNewSubobjectParams(parent_handle=parent,new_class=kind,blueprint_context=bp,
                                      skip_mark_blueprint_modified=True)
        handle,msg=ss.add_new_subobject(params=params)
        obj=fn.get_object_for_blueprint(fn.get_data(handle),bp)
        if not isinstance(obj,kind):
            raise RuntimeError(str(msg))
        obj.set_editor_property('component_tags',[ue.Name(ident)])
        obj.set_editor_property('relative_location',pos)
        return obj
    for i,(label,x,y,z,t,group) in enumerate(plan):
        obj=component(ue.StaticMeshComponent,tag(i,label),location(x,y,z))
        obj.set_editor_property('static_mesh',models[label])
        obj.set_editor_property('relative_rotation',ue.Rotator(yaw=math.degrees(t)*sx*sy))
        obj.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    for i,source in enumerate(lights):
        obj=component(ue.PointLightComponent,tag(i,source['name']),location(*source['position_m']))
        obj.set_editor_property('mobility',ue.ComponentMobility.MOVABLE)
        obj.set_editor_property('cast_shadows',False)
        obj.set_editor_property('source_radius',100*source['radius_m'])
        obj.set_editor_property('attenuation_radius',min(372,125+source['power_blender']*4))
        obj.set_editor_property('intensity_units',ue.LightUnits.CANDELAS)
        obj.set_editor_property('intensity',1.35*source['power_blender'])
        obj.set_light_color(ue.LinearColor(*source['rgb_linear'],1))
    ue.BlueprintEditorLibrary.compile_blueprint(bp)
else:
    bp=lib.load_asset(folder+'/'+name)

lookup={}
for handle,obj in components():
    if isinstance(obj,ue.SceneComponent):
        tags=obj.get_editor_property('component_tags')
        if tags and str(tags[0]).startswith('Sauge_'):
            lookup[str(tags[0])]=obj
assert len(lookup)==160,len(lookup)
def verify(obj,wanted):
    actual=obj.get_editor_property('relative_location')
    assert all(abs(getattr(actual,axis)-getattr(wanted,axis))<.02 for axis in 'xyz')
for i,(label,x,y,z,t,group) in enumerate(plan):
    obj=lookup[tag(i,label)]
    assert obj.get_editor_property('static_mesh')==models[label]
    verify(obj,location(x,y,z))
    yaw=obj.get_editor_property('relative_rotation').yaw
    assert abs(math.remainder(yaw-math.degrees(t)*sx*sy,360))<.01
for i,src in enumerate(lights):
    obj=lookup[tag(i,src['name'])]
    assert isinstance(obj,ue.PointLightComponent)
    verify(obj,location(*src['position_m']))
    assert abs(obj.get_editor_property('intensity')-src['power_blender']*1.35)<.01
if created:
    assert lib.save_loaded_asset(bp,False)
report=dict(created=created,asset=bp.get_path_name(),sx=sx,sy=sy,meshes=len(plan),lights=len(lights))
(root/'assemblage.json').write_text(json.dumps(report),encoding='utf-8')
ue.log('SAUGE05 '+str(report))
