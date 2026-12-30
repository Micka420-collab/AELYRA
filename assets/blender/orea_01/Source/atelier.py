"""Blender 4.3 | Oréa. Run from the package root. Articulated meshes face +Y, Z up.
All pivot coordinates are in metres in bind space. No external Python dependencies."""
import bpy, bmesh, json, os, sys, struct, random, math, gzip, time
from pathlib import Path
from mathutils import Vector, Matrix, Euler
from math import *
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
src=root/'Source'
preview=os.getenv("PREVIEW")=="1"
for folder in ('Blender','GLB','FBX'): (root/folder).mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Oréa | Atelier du Treizième Coup'
sc.unit_settings.system='METRIC'
sc.render.fps=30
bpy.context.preferences.filepaths.save_version=0
random.seed(1313)
U=random.uniform
pick=random.choice
def angles(n):return [tau*i/n for i in range(n)]
palette=dict(sky='77c7fa',steel='536379',iron='263247',plate='95afc0',edge='dceae8',gold='dda046',sun='ffda75',brass='966135',sable='141928',ink='11131c',wood='754630',oak='ae6e3d',bark='523026',leather='512b29',hide='874633',warm='cd7957',face='dc926c',ear='c06c51',blush='9f4935',cream='ffe2b7',ivory='fff1cf',mist='c8e8f4',white='faffff',deep='12204b',blue='19498f',azure='2670af',sea='135455',leaf='518633',jade='25a27d',pine='153f34',lichen='91af43',lime='c9d957',reed='d9b14f',rose='de5a50',red='a32336',wine='65152d',ember='ff6327',flame='ffb439',coal='352639',ash='675066',fur='9b5031',mane='53262b',sand='d2b17b',bone='f1d59d',fur2='c98144',copper='b7703a',raven='262337',snow='d6e0ea',ghost='58f2fa',ice='67c7ef',teal='2098aa',spell='ab7dfc',amethyst='6941ac',dusk='3b2453',lav='dfcaff',moss='587333',spring='91bc4c',old='404553',rock='787788',pale='b2b4a1',limestone='c8ac83',flower='ffd655',daisy='fff7dc',petal='d384ee',plank='b77a4f',plank2='965834',rope='dab378',roof='255287',navy='12386c',glass='ffd070',tide='228f9d',tin='667c83',shingle='4079a9',turf='608439',olive='818c2b',grass='739739',sage='509565',fern='327a43')
def color(k):return tuple(bytes.fromhex(palette[k]))
metal=set("gold sun brass steel iron plate edge copper tin".split())
light=set("ghost flame ember spell glass".split())
mats={}
for k in palette:
 m=bpy.data.materials.new(k);mats[k]=m
 rgb=[(v/255.)**2.2 for v in color(k)]+[1.]
 m.diffuse_color=rgb;m.metallic=.63 if k in metal else .0;m.roughness=.29 if k in metal else .73
 m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
 p.inputs['Base Color'].default_value=rgb;p.inputs['Metallic'].default_value=m.metallic;p.inputs['Roughness'].default_value=m.roughness
 if k in light:p.inputs['Emission Color'].default_value=rgb;p.inputs['Emission Strength'].default_value=1.6
def coll(n):
 c=bpy.data.collections.new(n);sc.collection.children.link(c);return c
people=coll('01 | Voyageurs');wild=coll('02 | Faune et adversaires');weapons=coll('03 | Équipement');props=coll('04 | Décor et butin');plants=coll('05 | Botanique');architecture=coll('06 | Architecture')
data=bytearray();catalog={};info=[];scene_assets={}
def matcode(k):
 if k in metal:return 1
 if k in light:return 2
 if k in ('leaf','lichen','lime','moss','spring','fern','sage','olive','daisy','flower','petal','reed','grass'):return 3
 if k in ('oak','bark','wood','plank','plank2'):return 4
 if k in ('limestone','old','pale','rock'):return 5
 if k in ('roof','shingle'):return 6
 return 0
class Model:
 def __init__(self,name,group):
  self.name=name;self.group=group;self.v=[];self.f=[];self.c=[];self.s=[];self.bones=[];self.weights=[];self.j=0;self.clips={}
 def bone(self,k,parent,p):
  i=-1 if not parent else next(i for i,b in enumerate(self.bones) if b[0]==parent)
  self.bones.append((k,i,list(p)));self.j=len(self.bones)-1
 def at(self,k):self.j=next(i for i,b in enumerate(self.bones) if b[0]==k)
 def add(self,v,f,k,smooth=False):
  o=len(self.v);self.v.extend(v);self.weights.extend([self.j]*len(v))
  for j,face in enumerate(f):
   self.f.append(tuple(o+t for t in face));self.c.append(k if isinstance(k,str) else k[j%len(k)]);self.s.append(smooth)
 def loft(self,r,k,sm=False,cap=True):
  n=len(r[0]);f=[]
  for j in range(len(r)-1):
   for i in range(n):
    a=j*n+i;b=j*n+(i+1)%n;f.append((a,b,b+n,a+n))
  if cap:f.extend([tuple(reversed(range(n))),tuple(range((len(r)-1)*n,len(r)*n))])
  self.add([p for layer in r for p in layer],f,k,sm)
 def shape(self,rows,k,n=12,sm=True):
  self.loft([[(x+rx*cos(a),y+ry*sin(a),z)for a in angles(n)]for x,y,z,rx,ry in rows],k,sm)
 def egg(self,p,r,k,n=10,l=6,sm=True):
  x,y,z=p;rx,ry,rz=r
  self.shape([(x,y,z+rz*sin(t),rx*cos(t),ry*cos(t)) for t in [pi*((i+.12)/(l+.24)-.5)for i in range(l+1)]],k,n,sm)
 def box(self,p,size,k,a=0):
  x,y,z=p;w,d,h=[s*.5 for s in size];c,s=cos(a),sin(a)
  self.loft([[(x+i*c-j*s,y+i*s+j*c,z+b)for i,j in [(-w,-d),(w,-d),(w,d),(-w,d)]]for b in [-h,h]],k)
 def beam(self,A,B,r,k,s=None,n=8,sm=False):
  a,b=Vector(A),Vector(B);l=(b-a).normalized();u=l.orthogonal().normalized();v=l.cross(u)
  self.loft([[p+rr*(cos(t)*u+sin(t)*v)for t in angles(n)]for p,rr in ((a,r),(b,r if s is None else s))],k,sm)
 def tube(self,pts,rs,k,n=8,sm=True):
  ps=list(map(Vector,pts));rings=[];u=None
  for i,(p,r) in enumerate(zip(ps,rs)):
   d=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]).normalized()
   if u is None:u=d.orthogonal().normalized()
   v=d.cross(u).normalized();u=v.cross(d).normalized()
   rings.append([p+r*(cos(t)*u+sin(t)*v)for t in angles(n)])
  self.loft(rings,k,sm)
 def gem(self,p,r,k,n=6):
  x,y,z=p;w,d,h=r
  self.shape([(x,y,z-h,w*.03,d*.03),(x,y,z-h*.15,w,d),(x,y,z+h*.38,w*.83,d*.83),(x,y,z+h,w*.015,d*.015)],k,n,False)
 def prism(self,pts,y,d,k):
  self.loft([[(x,y+j,z)for x,z in pts]for j in (-d/2,d/2)],k)
 def sun(self,x,y,z,r,side=-1):
  self.egg((x,y,z),(r*.39,.011*r/.15,r*.39),'gold',14,4)
  for t in angles(8):
   def pt(a,b):return(x+r*(cos(t)*a-sin(t)*b),z+r*(sin(t)*a+cos(t)*b))
   self.prism([pt(.45,0),pt(.53,.113),pt(1.05,0),pt(.53,-.113)],y,min(.013,r*.08),'sun')
 def leaf(self,a,b,w,k):
  a,b=Vector(a),Vector(b);d=b-a;u=d.cross(Vector((0,0,1))).normalized()*w
  c=a+d*.46
  self.add([a,c-u,c+Vector((0,0,w*.45)),c+u,b],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],k)
 def clip(self,key,length,frames,fn):
  seq=[]
  for frame in range(frames+1):
   pose=fn(frame/frames)
   seq.append([[round(v,5) for v in pose.get(k,[0,0,0])] for k,_,_ in self.bones])
  self.clips[key]=[length,seq]
 def assemble(self):
  name=self.name;mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.v,[],self.f)
  keys=list(dict.fromkeys(self.c))
  for k in keys:mesh.materials.append(mats[k])
  for f,k,s in zip(mesh.polygons,self.c,self.s):f.material_index=keys.index(k);f.use_smooth=s
  ob=bpy.data.objects.new(name,mesh);self.group.objects.link(ob)
  if self.bones:
   for j,(b,_,_) in enumerate(self.bones):
    vg=ob.vertex_groups.new(name=b);vs=[i for i,g in enumerate(self.weights) if g==j]
    if vs:vg.add(vs,1.,'REPLACE')
  bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free();mesh.update();mesh.validate()
  n=sum(len(f.vertices)-2 for f in mesh.polygons)
  info.append(dict(asset=name,collection=self.group.name,triangles=n,dimensions_m=[round(x,3)for x in ob.dimensions],bones=len(self.bones),clips=list(self.clips),materials=keys))
  scene_assets[name]=(ob,self)
  return self

def finish():
 (root/('Catalogue_'+os.getenv('PASS','Acteurs')+'.json')).write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
 (src/'couleurs.json').write_text(json.dumps(palette),encoding='utf8')
 print('ASSETS',len(info),'TRIS',sum(i['triangles'] for i in info),flush=True)
def include(name):
 exec((src/(name+'.py')).read_text(encoding='utf-8-sig'),globals())
include('utils')
if os.getenv('PASS')=='Quai':
 include('quai')
elif os.getenv('PASS')=='Bosquet':
 include('jardins')
else:
 include('voyageurs');include('bestiaire');include('inventaire')
 if not preview:include('exports')
finish()
