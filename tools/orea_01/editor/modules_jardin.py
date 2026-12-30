# SPDX-License-Identifier: GPL-3.0-or-later
"""Extraction locale de modules de la maison Fab, sans images ni redistribution de contenus."""
from pathlib import Path
import struct,json,sys,hashlib
import bpy
sys.path.insert(0,str(Path(__file__).parent))
from controle_uv import atlas

SOURCE='https://www.fab.com/listings/2df04eeb-a6f1-4b3b-bc2d-e04a0d3a5023'
PIECES={51:('Margelle','Old_Stone_Well'),52:('Couverture','Wooden_Well_Roof'),53:('Treuil','Well_Crank'),
        54:('Chaudron','Metal_Pot'),162:('Brouette','Wheelbarrow'),160:('Roue','Wooden_Wheel')}
def extraire(src,out):
    out.mkdir(exist_ok=True,parents=True)
    with src.open('rb') as f:
        magic,version,length,n,tag=struct.unpack('<4sIIII',f.read(20))
        if magic!=b'glTF' or version!=2 or length!=src.stat().st_size or n>10000000:raise ValueError(src)
        d=json.loads(f.read(n))
        size,kind=struct.unpack('<I4s',f.read(8))
        if kind!=b'BIN\x00':raise ValueError(kind)
        start=f.tell()
        for i,(name,ref) in PIECES.items():
            raw=d['meshes'][i]
            if ref not in raw['name'] or len(raw['primitives'])!=1:raise ValueError(name)
            prim=raw['primitives'][0]
            mat=d['materials'][prim['material']]['name']
            model={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],
                   'nodes':[{'mesh':0,'name':name}],'accessors':[],'bufferViews':[]}
            buf=bytearray()
            def take(j):
                a=d['accessors'][j].copy()
                v=d['bufferViews'][a['bufferView']].copy()
                pos=v.get('byteOffset',0)
                if v['buffer']!=0 or pos<0 or v['byteLength']+pos>size:raise ValueError(v)
                f.seek(start+pos)
                buf.extend(bytes(-len(buf)%4))
                v['byteOffset']=len(buf)
                buf.extend(f.read(v['byteLength']))
                a['bufferView']=len(model['bufferViews'])
                model['bufferViews'].append(v)
                model['accessors'].append(a)
                return len(model['accessors'])-1
            q={'indices':take(prim['indices']),'attributes':{k:take(j) for k,j in prim['attributes'].items()}}
            model['meshes']=[{'primitives':[q]}]
            model['buffers']=[{'uri':name+'.bin','byteLength':len(buf)}]
            (out/(name+'.bin')).write_bytes(buf)
            path=out/(name+'.gltf')
            path.write_text(json.dumps(model))
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(path))
            srcobj,=[x for x in bpy.context.scene.objects if x.type=='MESH']
            total=len(srcobj.data.polygons)
            srcobj.data.materials.append(bpy.data.materials.new(mat))
            counts=[]
            for lod,factor in enumerate([1.,.51,.255,.115]):
                obj=srcobj.copy()
                obj.data=srcobj.data.copy()
                bpy.context.collection.objects.link(obj)
                bpy.ops.object.select_all(action='DESELECT')
                bpy.context.view_layer.objects.active=obj
                obj.select_set(True)
                obj.name='SM_Rive_'+name+('_L'+str(lod) if lod else '')
                if lod:
                    mod=obj.modifiers.new('Distance','DECIMATE')
                    mod.ratio=factor
                    mod.use_collapse_triangulate=True
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                proof=atlas(obj)
                tris=proof['triangles']
                if not 0<tris<=(15000,7600,3800,1999)[lod] or (counts and tris>=counts[-1]):raise ValueError((name,tris))
                counts.append(tris)
                dst=out/(obj.name+'.fbx')
                bpy.ops.export_scene.fbx(filepath=str(dst),use_selection=True,object_types={'MESH'},
                   use_mesh_modifiers=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
                   axis_forward='-Y',axis_up='Z',use_triangles=True,mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
                meta=dict(asset_type='static_mesh',source=SOURCE,tags=['Oréa',name],deps=[mat],lod=lod,
                    sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),triangles=tris,size_m=list(obj.dimensions),
                    uv1=proof,validation_status='Blender vérifié, contrôle UE séparé')
                dst.with_suffix('.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
                bpy.data.objects.remove(obj,do_unlink=True)
            print('MODULE',name,counts,flush=True)
if __name__=='__main__':extraire(Path(sys.argv[-2]),Path(sys.argv[-1]))
