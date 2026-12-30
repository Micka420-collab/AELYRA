# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • Cachet des treize feux, pièce de cuivre originale. Unité de dessin en cm."""
from pathlib import Path
import math,sys,hashlib,json
import bpy,bmesh
from math import sin,cos,tau,pi,sqrt
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from controle_uv import atlas

def build(root,lod):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name='SM_TreizeFeux'+('_L'+str(lod) if lod else '')
    out=root/(name+'.fbx')
    points,faces,slots=[],[],[]
    colors=['copper','sea','gold','coeur','bark','eau']
    count=[40,28,18,14][lod]
    def pt(x,y,z):
        points.append((x*.01,y*.01,z*.01))
        return len(points)-1
    def add(seq,c):
        faces.append(list(seq))
        slots.append(colors.index(c))
    def ring(x,z,r,n,off=0,h=None):
        return [pt(x,r*cos(off+i*tau/n),z+(r if h is None else h)*sin(off+i*tau/n))for i in range(n)]
    def ziprings(a,b,c):
        for i in range(len(a)):
            j=(i+1)%len(a)
            add((a[i],a[j],b[j],b[i]),c)
    def medal(profile,c,z=51.5,n=count):
        prev=None
        for x,r in profile:
            row=ring(x,z,r,n)
            if prev is None:add(row[::-1],c)
            else:ziprings(prev,row,c)
            prev=row
        add(prev,c)
    def band(x,z,r,w,c,n=count):
        rows=[ring(x,z,r+w,n),ring(x+w,z,r,n),ring(x,z,r-w,n),ring(x-w,z,r,n)]
        for a,b in zip(rows,rows[1:]+[rows[0]]):ziprings(a,b,c)
    def plaque(shape,c,x=40.9,d=.4):
        front=[pt(x+d,y,51.5+z) for y,z in shape]
        back=[pt(x,y,51.5+z) for y,z in shape]
        add(front,c);add(back[::-1],c)
        ziprings(back,front,c)
    def thread(centers,r,c,n):
        vs=[Vector(p)for p in centers]
        prev=None
        for i,v in enumerate(vs):
            tang=(vs[min(len(vs)-1,i+1)]-vs[max(i-1,0)]).normalized()
            a=tang.cross(Vector((1,0,0))).normalized()
            b=tang.cross(a)
            nxt=[pt(*(v+r*(a*cos(tau*j/n)+b*sin(tau*j/n)))) for j in range(n)]
            if prev:ziprings(prev,nxt,c)
            else:add(nxt[::-1],c)
            prev=nxt
        add(prev,c)
    # Fond d'émail marin, rebord usé, poinçons sur l'orle et phare à deux assises.
    medal([(36.,9.85),(39.2,10.5),(40.1,10.25),(40.6,9.95)],'copper')
    medal([(40.53,7.99),(40.92,7.63)],'sea')
    band(40.63,51.5,9.85,.29,'gold')
    if lod<3:band(40.93,51.5,7.6,.24,'gold')
    for j in range(13):
        t=tau*j/13+pi*.5
        a,b=8.78*cos(t),8.78*sin(t)
        n=[7,5,4,3][lod]
        row=[pt(40.52,a+.54*cos(tau*i/n),51.5+b+.54*sin(tau*i/n))for i in range(n)]
        add(row[::-1],'gold')
        top=pt(41.45,a,51.5+b)
        for i in range(n):add((row[i-1],row[i],top),'gold')
    plaque([(-2.9,-2.7),(2.9,-2.7),(1.4,1.9),(-1.4,1.9)],'gold')
    plaque([(-2.85,2.1),(2.85,2.1),(2.,2.8),(-2.,2.8)],'copper')
    plaque([(-2.54,4.52),(2.54,4.52),(0,6.6)],'gold')
    plaque([(-1.35,2.85),(1.35,2.85),(1.35,4.35),(-1.35,4.35)],'coeur',40.94,.76)
    plaque([(-.73,-2.74),(.73,-2.74),(.6,-.65),(0,.03),(-.6,-.65)],'bark',41.29,.22)
    for s in (-1,1):
        plaque([(s*2,3.55),(s*5.52,4.07),(s*6.37,2.)],'gold')
    for j in range(2 if lod<2 else 1):
        thread([(41.14,(t-5)*(.95-.28*j),47.9-1.6*j+.63*sin(t*.73+j*.37))for t in range(11)],.39,'gold',5 if lod==0 else 3)
    # Lacets pris sous le cercle en fer.
    for sign in (-1,1):
        steps=[14,9,5,3][lod]
        for strand in range(2 if lod<2 else 1):
            rope=[]
            for j in range(steps+1):
                f=j/steps
                a=f*5*pi+pi*strand
                rope.append((38.1-f*4.3+.33*sin(a),sign*(3+f*7+.32*cos(a)),60.+14.8*f))
            thread(rope,.48 if lod<2 else .65,'bark' if strand else 'gold',5 if lod==0 else 3)
    # Eau dans le seau. Calage solidaire du cachet, origine au pied de la futaille.
    rim=[pt(19.2*cos(i*tau/count),19.2*sin(i*tau/count),105.14)for i in range(count)]
    add(rim,'eau')
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],faces)
    for c in colors:mesh.materials.append(bpy.data.materials.new('Cachet_'+c))
    for f,idx in zip(mesh.polygons,slots):f.material_index=idx
    if mesh.validate():raise ValueError('Maillage à réparer')
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:
        if f.material_index==5 and f.normal.z<0:f.normal_flip()
    bm.to_mesh(mesh);bm.free()
    uv=mesh.uv_layers.new(name='UVMap')
    for f in mesh.polygons:
        axes=sorted(range(3),key=lambda j:abs(f.normal[j]))[:2]
        for i in f.loop_indices:
            p=mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv=tuple(p[a]*.7+.17 for a in axes)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    info=atlas(obj)
    if any(f.area<=0 for f in mesh.polygons):raise ValueError('Triangle dégénéré')
    bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},use_mesh_modifiers=True,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
        use_triangles=True,mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
    result={'asset_type':'static_mesh','tags':['AELYRA','Oréa','treize feux'],'source':'AELYRA','deps':colors,
            'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'uv1':info,'lod':lod,'triangles':info['triangles'],
            'collision':'Formes convexes du fût et du seau','validation_status':'Blender vérifié, contrôle Unreal séparé'}
    out.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(name,info['triangles'],flush=True)
if __name__=='__main__':
    dest=Path(sys.argv[-1])/'Housing & Furniture'/'aelyra_treize_feux'
    dest.mkdir(exist_ok=True,parents=True)
    for i in range(4):build(dest,i)
