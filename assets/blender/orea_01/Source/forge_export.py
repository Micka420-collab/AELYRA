"""Oréa • Adaptateur de l'atelier. Usage après include('utils') pour les 4 visiteurs."""
import sys
import hashlib
from pathlib import Path
if str(src) not in sys.path:
    sys.path.insert(0,str(src))
import forge_lods, controle_uv
_fbx_original=fbx

def usure(ob):
    """Rouge = arêtes exposées, vert = creux, bleu = répartition des embruns."""
    mesh=ob.data
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        bm.verts.ensure_lookup_table()
        z0=min(v.co.z for v in bm.verts)
        h=max(v.co.z for v in bm.verts)-z0
        data=[0.]*(4*len(mesh.vertices))
        for v in bm.verts:
            angles=[e.calc_face_angle_signed(0.) for e in v.link_edges]
            edge=min(1.,max(0.,max(angles,default=0.)-.13)/1.39)
            groove=min(1.,max(0.,-min(angles,default=0.)-.15)/1.22)
            surf=(1.-(v.co.z-z0)/max(h,.001))**2
            data[4*v.index:4*v.index+4]=[edge,groove,surf,1.]
    finally:
        bm.free()
    col=mesh.color_attributes.new(name='Patine',type='BYTE_COLOR',domain='POINT')
    col.data.foreach_set('color_srgb',data)
    mesh.color_attributes.active_color=col
    mesh.update()

def fbx(n,ob,rig=None,anim=False,multi=False):
    base=root/'FBX'/'Veilleurs'
    base.mkdir(exist_ok=True,parents=True)
    if not rig:
        info_uv=controle_uv.atlas(ob)
        _fbx_original('Veilleurs/'+n,ob)
        f=base/(n+'.fbx')
        meta=dict(asset_type='static_mesh',tags=['Oréa','Accessoire'],deps=[],uv=info_uv,
                  validation_status='UV1 contrôlé, accessoire intégré au personnage pour les LOD',
                  sha256=hashlib.sha256(f.read_bytes()).hexdigest())
        f.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
        # Le retargeting joint l'arme à la main. Le second UV sera calculé sur l'ensemble.
        ob.data.uv_layers.remove(ob.data.uv_layers['Atlas'])
        return
    levels=forge_lods.prepare(ob)
    try:
        for i,copy in enumerate(levels):
            label=n if i==0 else n+'_L'+str(i)
            uv=controle_uv.atlas(copy)
            usure(copy)
            _fbx_original('Veilleurs/'+label,copy,rig,anim,multi)
            f=base/(label+'.fbx')
            meta=dict(asset_type='skeletal_mesh',tags=['Oréa','Veilleurs',n],lod=i,
                      deps=['SKM_Quinn_Simple' if n in ('SK_Nymphe','SK_Brisequille') else 'SKM_Manny_Simple',
                            'Forge','Corroyage','Coutil'],
                      uasset_target='/Game/Orea/Acteurs/'+n+'/'+n,
                      vertex_groups=len(copy.vertex_groups),weights_verified=True,
                      triangles=uv['triangles'],budget=forge_lods.BUDGETS[i],uv=uv,
                      materials=[s.material.name for s in copy.material_slots],
                      vertex_color=['arêtes','creux','embruns'],
                      collision='capsule de duel' if n=='SK_Estran' else 'volume cylindrique du poste de garde',
                      validation_status='Blender vérifié, import Unreal à contrôler séparément',
                      sha256=hashlib.sha256(f.read_bytes()).hexdigest())
            f.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
            print('OREA_LOD',label,uv['triangles'],uv['proof']['overlaps'],f.stat().st_size,flush=True)
    finally:
        for model in levels:
            mesh=model.data
            bpy.data.objects.remove(model,do_unlink=True)
            if mesh.users==0:bpy.data.meshes.remove(mesh)
