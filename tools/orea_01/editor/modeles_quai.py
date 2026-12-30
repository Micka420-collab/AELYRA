# SPDX-License-Identifier: GPL-3.0-or-later
"""Normalisation géométrique des deux accessoires de Poly Haven, pour Blender en arrière-plan."""
from pathlib import Path
import json, sys, hashlib, math
import bpy,bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from controle_uv import atlas

def active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
def asset(root,key,nom):
    base=root/'Housing & Furniture'/key
    origin=json.loads((base/'source.json').read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(base/(nom+'_geo.gltf')),import_pack_images=False)
    obs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    if not obs:raise ValueError(nom)
    active(obs[0])
    for ob in obs:
        mat=ob.matrix_world.copy()
        ob.parent=None
        ob.matrix_world=mat
        ob.select_set(True)
    if len(obs)>1:bpy.ops.object.join()
    src=obs[0]
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    xs,ys,zs=zip(*(v.co for v in src.data.vertices))
    mid=Vector(((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,min(zs)))
    for v in src.data.vertices:v.co-=mid
    src.data.update()
    print('dimensions source',nom,tuple(src.dimensions),len(src.data.polygons),flush=True)
    if min(src.dimensions)<.1 or max(src.dimensions)>2:raise ValueError('Échelle inattendue')
    mesh=src.data
    mesh.materials.clear()
    mesh.materials.append(bpy.data.materials.new('M_Maree_'+nom))
    if not mesh.uv_layers:raise ValueError('UV manquants')
    while len(mesh.uv_layers)>1:mesh.uv_layers.remove(mesh.uv_layers[-1])
    mesh.uv_layers[0].name='UVMap'
    source_count=len(mesh.polygons)
    counts=[]
    for level,goal in enumerate([source_count,int(source_count*.53),int(source_count*.24),min(1200,int(source_count*.105))]):
        obj=src.copy()
        obj.data=src.data.copy()
        bpy.context.collection.objects.link(obj)
        active(obj)
        obj.name='SM_Maree_'+nom+('_L'+str(level) if level else '')
        if level:
            bm=bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000002)
            bm.to_mesh(obj.data)
            bm.free()
            md=obj.modifiers.new('Distance','DECIMATE')
            md.ratio=(goal-4)/source_count
            md.use_collapse_triangulate=True
            bpy.ops.object.modifier_apply(modifier=md.name)
        info=atlas(obj)
        count=info['triangles']
        if count>goal or count<=96:raise ValueError((obj.name,count,goal))
        if any(not math.isfinite(q) for v in obj.data.uv_layers[0].data for q in v.uv):raise ValueError('UV0')
        box=list(obj.dimensions)
        if max(abs(x-y)for x,y in zip(box,src.dimensions))>.07:raise ValueError(('Silhouette',box))
        out=base/(obj.name+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},
            use_mesh_modifiers=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
            axis_forward='-Y',axis_up='Z',use_triangles=True,mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
        report=dict(asset_type='static_mesh',tags=['Oréa','quai',nom],license=origin['license'],source=origin['source'],
             deps=['T_Maree_'+nom+'_'+k for k in ('Albedo','Normal','ORM')],sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
             lod=level,triangles=count,size_m=box,uv1=info,validation_status='Blender vérifié, contrôle Unreal séparé')
        out.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        counts.append(count)
        bpy.data.objects.remove(obj,do_unlink=True)
    print('LOD',nom,counts,flush=True)
if __name__=='__main__':
    root=Path(sys.argv[-1])
    asset(root,'wooden_bucket_02','Seau')
    asset(root,'wine_barrel_01','Fut')
