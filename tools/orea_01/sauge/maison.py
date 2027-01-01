# SPDX-License-Identifier: GPL-3.0-or-later
import bpy as b,math as m,random,json,os,base64
from mathutils import Vector
from math import sin,cos,pi
from pathlib import Path
destination=Path.cwd()/'Sauge_export'
destination.mkdir(exist_ok=False)
os.chdir(destination)
random.seed(8)
b.ops.wm.read_factory_settings(use_empty=True)
S=b.context.scene
palette='402820 734028 94603c c4b398 827873 35424e 315654 292729 ad7840 f6a944 627232 733829 edd5b3 303946 384653 884730 384e26 643c28 b98c53 39271f 82853a 8266ae 988c7c 574335 9a5d40 48652a 758b34'.split()
M=[]
for i,h in enumerate(palette):
 a=b.data.materials.new(['Charpente','Cedre','Chene','Enduit','Calcaire','Ardoise','Patine','Fer','Laiton','Feu','Feuille','Garance','Lin','Nuit','Canard','Tuile','Sauge','Noyer','Miel','Terre','Herbe','Violette','Granit','Verre','TerreCuite','Botanique','Rivage'][i]); a.use_nodes=True
 a.diffuse_color=tuple((x/255)**2.2 for x in bytes.fromhex(h))+(1,)
 bs=a.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=a.diffuse_color;bs.inputs['Roughness'].default_value=.55;bs.inputs['Metallic'].default_value=.7 if i in (7,8) else 0
 if i==9:bs.inputs['Emission Color'].default_value=(1,.36,.065,1);bs.inputs['Emission Strength'].default_value=3
 M.append(a)
parts={};layout=[];group='Structure'
from mathutils import Euler
uv_bot={}
def part(n):
 uv_bot.clear()
 global name,verts,faces,ids
 name=n;verts=[];faces=[];ids=[]
def poly(v,f,k):
 a=len(verts);verts.extend(v)
 for face in f:
  faces.append(tuple(a+i for i in face));ids.append(k)
def box(x,y,z,w,d,h,k,r=(0,0,0),shape=0,top=1):
 n=shape or 4
 ring=[(cos(i*2*pi/n),sin(i*2*pi/n)) for i in range(n)] if shape else [(-1,-1),(1,-1),(1,1),(-1,1)]
 mat=Euler(r).to_matrix();p=Vector((x,y,z))
 v=[p+mat@Vector((i*w*s/2,j*d*s/2,t*h/2)) for t,s in [(-1,1),(1,top)] for i,j in ring]
 poly(v,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],k)
def rod(p,q,w,k,n=0):
 v=Vector(q)-Vector(p);box(*((Vector(p)+Vector(q))/2),w,w,v.length,k,v.to_track_quat('Z','Y').to_euler(),n)
def finish(edge=.006):
 me=b.data.meshes.new(name)
 me.from_pydata(verts,[],faces);me.update()
 mats=sorted(set(ids))
 for k in mats:me.materials.append(M[k])
 for f,i in zip(me.polygons,ids):f.material_index=mats.index(i)
 # UV0 = dépliage unique. UV1 = lecture de la planche, réutilisable par matériau.
 me.uv_layers.new(name='Surface')
 layer=me.uv_layers.new(name='Matiere')
 for f in me.polygons:
  k=mats[f.material_index]
  if k in (25,26):
   for li in f.loop_indices:layer.data[li].uv=uv_bot[me.loops[li].vertex_index]
   continue
  ox=.5 if k in (3,4,22) else 0
  oy=0 if k in (4,5,13,14,22) else .5
  idx=list(f.vertices)
  axis=max((me.vertices[v].co-me.vertices[idx[j-1]].co for j,v in enumerate(idx)),key=lambda a:a.length)
  axis.normalize();side=f.normal.cross(axis).normalized()
  q=[(side.dot(me.vertices[v].co),axis.dot(me.vertices[v].co)) for v in idx]
  mu,mv=map(min,zip(*q));u,v=map(max,zip(*q))
  su=min(.477/max(u-mu,.001),.47)
  sv=min(.477/max(v-mv,.001),.358)
  a=(.48-su*(u-mu))*(.5+.49*sin(f.center.x*17+f.center.y*41))
  c=(.48-sv*(v-mv))*(.5+.49*cos(f.center.z*23+f.center.x*47))
  for li,(x,y) in zip(f.loop_indices,q):layer.data[li].uv=(ox+.01+a+su*(x-mu),oy+.01+c+sv*(y-mv))
 me.uv_layers.active_index=0
 me.uv_layers[0].active_render=True
 a=b.data.objects.new('SM_Sauge_'+name,me);S.collection.objects.link(a)
 b.ops.object.select_all(action='DESELECT');a.select_set(True);b.context.view_layer.objects.active=a
 parts[name]=a
 if name in ('Caisse','Chenet','Toiture','Livre0','Livre1','Livre2','Livre3','Dalle','Porte','Baie','Lanterne','Pot','Flacon','Volet','Poignee','Solives','Rive'):edge=0
 if name=='Tapis':edge=.002
 if edge:
  be=a.modifiers.new('Chanfrein','BEVEL');be.width=edge;be.segments=1;be.limit_method='ANGLE';be.use_clamp_overlap=True
  b.ops.object.modifier_apply(modifier=be.name)
 b.ops.object.mode_set(mode='EDIT');b.ops.mesh.select_all(action='SELECT');b.ops.uv.smart_project(island_margin=.002);b.ops.object.mode_set(mode='OBJECT')
 a.select_set(False)
def put(n,x=0,y=0,z=0,t=0,g=None):
 layout.append([n,x,y,z,t,g or group])
def done(*args):finish();put(name,*args)
W=9.648;D=7.628;w=W/2
part('Dalle')
box(0,D/2,-.25,W+.35,D+.35,.36,4)
for i in range(32):
 for j in range(3):box((j-1)*W/3,(i+.5)*D/32,-.035,W/3-.004,D/32-.003,.07,random.choice([1,17,2]))
done()
part('Pan');box(0,0,1.7,W/3,.18,3.4,3);finish()
part('Baie')
for s in [-1,1]:
 box(s*1.14,0,1.7,.936,.18,3.4,3)
 box(s*.70,-.06,1.72,.11,.29,1.86,0)
for z,h in [(.42,.84),(3,.8)]:box(0,0,z,1.344,.18,h,3)
for z in [.84,2.6]:box(0,0,z,1.68,.44,.12,2)
box(0,0,1.72,1.31,.006,1.7,23)
for i in range(-2,3):
 for j in range(4):
  x=i*.28;z=1.03+j*.399
  if -2<i<2:rod((x-.14,-.098,z),(x,-.098,z+.197),.015,7);rod((x,-.098,z+.197),(x+.14,-.098,z),.015,7)
for i in range(-1,2):box(i*.32,-.05,1.72,.025,.13,1.73,7)
for z in [1.32,1.86,2.32]:box(0,-.05,z,1.34,.15,.027,7)
finish()
part('Volet')
for i in range(5):
 box((i-2)*.12,.003*sin(i*2),.006*cos(i*4),.115,.07,1.685+.022*sin(i),6)
 for z in (-.738,.738):box((i-2)*.12,-.037,z,.013,.013,.009,7,(pi/2,0,0),5)
for s in [-1,1]:
 box(0,-.05,.56*s,.6,.05,.089,7)
 for x in [-.226,.226]:box(x,-.084,.56*s,.032,.032,.025,8,(pi/2,0,0),6)
finish()
part('Portique')
for s in [-1,1]:box(s*1.21,0,1.7,.796,.2,3.4,3);box(s*.82,-.05,1.24,.17,.34,2.48,0)
box(0,0,2.94,1.66,.2,.92,3);box(0,-.06,2.46,2,.37,.18,0);finish()
part('Porte')
for i in range(9):box((i+.5)*.16,0,1.18,.158,.095,2.34,1)
for z in [.19,2.1]:box(.72,-.06,z,1.43,.05,.061,7)
box(.72,-.07,1.53,.59,.055,.59,8,(0,pi/4,0));box(.72,-.11,1.53,.545,.04,.545,6,(0,pi/4,0))
for i in range(8):
 t=i*pi/4;l=.349 if i%2==0 else .19
 box(.72+.5*l*cos(t),-.151,1.53+.5*l*sin(t),.11,.067,l,8,(0,pi/2-t,0),4,.047)
for x in [.07,.24,1.2,1.37]:
 for z in [.19,2.1]:box(x,-.097,z,.044,.044,.034,8,(pi/2,0,0),10)
for k in range(9):
 for z in [.41,1.941]:box(.08+.16*k,-.05,z,.032,.032,.021,7,(pi/2,0,0),7,.54)
for x in [.038,1.402]:box(x,-.073,1.17,.048,.045,2.32,0)
box(.72,-.175,1.53,.094,.094,.055,8,(pi/2,0,0),16)
finish(.002);put(name,-.72,0,0,0,'Entree')
part('Poignee')
box(0,0,0,.124,.124,.124,7,(pi/2,0,0),12)
for i in range(20):
 t=i*pi/10
 rod((.077*cos(t),-.063,.077*sin(t)-.089),(.077*cos(t+pi/10),-.063,.077*sin(t+pi/10)-.089),.019,7,6)
finish();put('Poignee',.56,-.1,1.04,0,'Entree')
for back in (False,True):
 for i in [-1,0,1]:
  x=i*W/3;y=D+.09 if back else -.09;t=pi if back else 0
  g='Facade '+str(len(layout))
  put('Pan' if back and i==0 else 'Portique' if i==0 else 'Baie',x,y,0,t,g)
  if i:
   for s in [-1,1]:put('Volet',x+s*1.13,y+(.16 if back else -.16),1.72,t,'Volets')
part('MurLateral')
box(0,D/2,1.7,.18,D,.3+3.1,3)
for i in range(4):box(0,(i+.5)*D/4,1.73,.26,.18,3.46,0)
finish()
for s in [-1,1]:put('MurLateral',s*(w+.09))
part('Ossature')
for y in [-.13,D+.13]:
 for i in range(4):box((i-1.5)*W/3,y,1.74,.22,.33,3.48,0)
 for z in [2.92,3.35]:box(0,y,z,W+.42,.29,.18,0)
 for i in [-1,0,1]:
  for s in [-1,1]:rod((i*W/3+s*1.48,y,2.15),(i*W/3+s*.84,y,2.9),.145,1)
for s in [-1,1]:
 for z in [.19,3.33]:box(s*(w+.12),D/2,z,.24,D,.24,0)
done()
group='Toit'
# Courbure du rampant, redressement vers les égouts.
def hauteur(x):
 x=abs(x)
 return 6.32-.676*x+.017*x*x+.16*max(0,x-4.11)**2
def ligne(x0,x1,y,z,w,k,s,n=15):
 for j in range(n):
  a=x0+(x1-x0)*j/n;b=x0+(x1-x0)*(j+1)/n
  rod((a*s,y,hauteur(a)+z),(b*s,y,hauteur(b)+z),w,k)
def anneau(x,y,z,r,w,k,N=48):
 # Couronne à section rectangulaire
 p=[];f=[]
 for j in range(N):
  a=2*pi*j/N
  for dy,dr in [(-1,-1),(-1,1),(1,1),(1,-1)]:
   p.append((x+(r+w*dr/2)*cos(a),y+w*dy/2,z+(r+w*dr/2)*sin(a)))
  for k0 in range(4):
   u=j*4;v=(j+1)%N*4;l=(k0+1)%4
   f.append((u+k0,u+l,v+l,v+k0))
 poly(p,f,k)
part('Pignon')
for s in [-1,1]:
 for j in range(18):
  x=(j+.5)*.268;h=max(.068,hauteur(x)-3.465)
  box(s*x,0,h/2,.268,.185,h,3)
 for x in [.88,1.94,3.54]:
  h=max(.04,hauteur(x)-3.55)
  box(x*s,-.133,h/2,.169,.193,h,0)
 rod((s*.94,-.157,.13),(s*1.86,-.157,1.52),.174,0)
 rod((s*2.08,-.157,.08),(s*2.89,-.157,.863),.154,0)
for d,k,y in [(1.624,0,-.224),(1.422,1,-.28),(1.301,9,-.34)]:box(0,y,1.16,d,d,.087,k,(pi/2,0,0),48)
for r,w,k in [(.764,.083,0),(.66,.043,8),(.527,.019,7),(.388,.025,8),(.286,.013,7)]:
 anneau(0,-.408,1.16,r,w,k)
for i in range(16):
 t=i*pi/8
 rod((0,-.433,1.16),(.666*cos(t),-.433,1.16+.666*sin(t)),.043 if i%4==0 else .016,7)
 if i%4==0:rod((0,-.459,1.16),(.73*cos(t),-.459,1.16+.73*sin(t)),.026,8)
box(0,-.46,1.16,.33,.33,.12,7,(pi/2,0,0),24)
box(0,-.544,1.16,.292,.292,.1,8,(pi/2,0,0),24,.55)
finish(0);put(name,0,-.09,3.4);put(name,0,D+.09,3.4,pi)
part('Toiture')
for s in [-1,1]:
 for j in range(19):
  x=(j+.5)*.3
  t=s*m.atan((hauteur(x-.15)-hauteur(x+.15))/.3)
  span=.3/cos(t)
  box(s*x,D/2,hauteur(x)-.122,span+.036,D+1.55,.175,0,(0,t,0))
  for i in range(22+j%2):
   depth=.418 if not j%2 or 0<i<22 else .209
   y=-.575+i*.418-.209*(j%2)+(.1045 if i==0 and j%2 else -.1045 if i==22 else 0)
   box(s*x,y,hauteur(x)+random.uniform(-.011,.011),span+.094,depth-.006,.049,random.choice([5,13,5,14]),(random.uniform(-.032,.032),t+s*.13,random.uniform(-.02,.02)))
 for y,dy in [(-.855,-1),(D+.855,1)]:
  ligne(0,5.75,y,-.101,.205,0,s,24)
  ligne(0,5.75,y+dy*.108,-.036,.061,17,s,24)
  ligne(0,5.75,y+dy*.108,-.176,.04,2,s,24)
for i in range(21):box(0,-.66+i*.447,6.34,.306,.287,.465,13,(pi/2,0,0),9)
done()
part('Cheminee')
rod((0,0,-1.06),(-2.28,-4.76,-1.15),.373,7,10)
for j in range(14):
 for k in range(2):
  box((k-.5)*.435,0,.101+j*.205,.428,.765,.202,random.choice([4,22,22]),(0,0,random.uniform(-.02,.02)))
for z in [2.56,2.91]:box(0,0,z,1.02,.949,.137,22)
box(0,0,3.074,.552,.552,.27,7,shape=16)
box(0,0,3.202,.613,.613,.092,0,shape=16)
for v in verts[20:]:
 v.x-=2.28;v.y-=4.76;v.z-=1.244
finish(.013);put(name,-1.86,7,4.995)
group='Jardin'
part('Lanterne')
for z,d,h,k in [(.02,.31,.05,7),(.07,.245,.04,8),(.29,.215,.41,23),(.51,.28,.05,7),(.55,.36,.04,8),(.72,.07,.12,8)]:
 box(0,0,z,d,d,h,k,shape=8)
box(0,0,.625,.405,.405,.14,7,shape=8,top=.2)
box(0,0,.247,.096,.096,.279,9,shape=10,top=.57)
for i in range(8):
 t=i*pi/4;box(.117*cos(t),.117*sin(t),.29,.019,.019,.43,7)
for z in [.14,.44]:box(0,0,z,.244,.244,.021,8,shape=8)
for j in range(10):
 t=pi*j/10;v=t+pi/10
 rod((.119*cos(t),0,.633+.206*sin(t)),(.119*cos(v),0,.633+.206*sin(v)),.013,7,4)
for x in [-.119,.119]:box(x,0,.645,.032,.032,.037,8,(pi/2,0,0),6)
finish(.002)
part('Console')
box(0,.208,.13,.14,.22,.54,0)
box(0,0,0,.31,.44,.07,0)
rod((0,.14,-.27),(0,-.17,-.015),.055,7)
finish()
part('Jardiniere')
for j in range(4):box(0,0,.066+.115*j,1.9,.56,.11,17)
for z in [.09,.41]:box(0,0,z,1.94,.59,.041,7)
for x in [-.84,-.43,0,.43,.84]:
 box(x,-.29,.24,.064,.045,.45,0)
 for z in [.09,.41]:box(x,-.32,z,.035,.035,.038,8,(pi/2,0,0),8)
box(0,0,.47,1.95,.59,.05,2)
box(0,0,.499,1.81,.48,.015,19)
finish(.002)
U=random.uniform
def leaf(p,q,w,k):
 p,q=Vector(p),Vector(q);v=q-p;side=v.cross(Vector((.17,-1,.27))).normalized()*w
 mid=p+.42*v;ridge=mid+Vector((0,-w*.167,w*.123))
 if name in ('Lierre','Jasmin','Rosier'):
  poly([p,p+.21*v+.75*side,p+.46*v+side,ridge,p+.21*v-.75*side,p+.46*v-side,q],
       [(0,1,3),(1,2,3),(0,3,4),(4,3,5),(2,6,3),(3,6,5)],k)
  return
 poly([p,mid+side,ridge,mid-side,q],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],k)
bot=Path(__file__).resolve().with_name('Botanique.png')
rivage=bot.with_name('Rivage.png')
def pousse(kind,p,d,width,angle):
 # Six facettes courbes, pli central et débordement naturel hors du bac.
 slot=25 if kind<4 else 26
 kind=kind%4
 if not (bot if slot==25 else rivage).is_file():
  leaf(p,Vector(p)+Vector(d),width*.23,16)
  return
 side=Vector((cos(angle),sin(angle),0))
 front=Vector((sin(angle),-cos(angle),0))
 offset=len(verts);v=[];f=[]
 flip=random.randrange(2)
 for j in range(4):
  t=j/3
  for i in range(3):
   a=i*.5
   u=1-a if flip else a
   uv_bot[offset+len(v)]=(.5*(kind%2)+.004+.492*u,.5*(1-kind//2)+.004+.492*(1-t if slot==26 and kind==2 else t))
   v.append(Vector(p)+Vector(d)*t+side*((a-.5)*width)+front*(width*(.145*sin(t*pi)+.067*(i==1)*t)))
   if i and j:
    k=j*3+i;f.append((k-4,k-3,k,k-1))
 poly(v,f,slot)
def touffe(x,y,z,r,h,flowers,count):
 for j in range(count):
  a=j*2.39996+U(-.26,.26);u,v=cos(a),sin(a)
  spread=r*(j/count)**.68
  length=h*(1-.39*j/count)*U(.86,1.15)
  p=(x+u*spread*.21,y+v*spread*.21,z)
  pousse(random.choice(flowers) if j<count*.76 else 3,p,(u*spread,v*spread,length),length*U(.63,1.08),a+pi*.5)
 for j in range(17):
  a=j*2.39996
  leaf((x,y,z),(x+cos(a)*r*1.23,y+sin(a)*r*1.23,z+h*U(.18,.61)),U(.009,.021),16)
for ident,arr in [('Sauge',[1,2,1,1,2]),('Eglantines',[2,1,1,2,3])]:
 part(ident)
 for j,k in enumerate(arr):
  x=(j-2)*.369
  touffe(x,U(-.086,.1),0,.227,U(.369,.54),[k,k,1,5],9)
  pousse(7,(x,.121,0),(.134*sin(6*x),.048,.538+.18*cos(j)),.36,j)
  pousse(0,(x,-.15,0),(U(-.14,.11),-.23,U(.11,.23)),.26,U(-.34,.34))
 finish(0)
part('Lierre')
for i in range(9):
 x=(i-4)*.123
 length=U(.21,.76)*(.9+.28*cos(i*2))
 for j in range(2):
  pousse(0,(x,-.038*j,.008),(U(-.157,.143),U(-.173,-.042),-length*(1-j*.4)),U(.21,.398),U(-.77,.77))
finish(0)
for s in [-1,1]:
 put('Console',s*1.17,-.42,1.41);put('Lanterne',s*1.17,-.42,1.445)
 put('Jardiniere',s*3.22,-.58,.22);put('Sauge' if s<0 else 'Eglantines',s*3.22,-.58,.72)
 put('Lierre',s*3.13,-.852,.761)
for s in [-1,1]:put('Lanterne',s*3.22,.125,.927,0,'Sejour')
part('Marche')
for i in range(3):
 h=.48-i*.16
 for j in range(3):box((j-1)*(.87+i*.09),-.36-i*.42,-.49+h/2,.864+i*.09,.43,h,4)
finish(.018);put(name)
part('Socle')
for i in range(4):
 for j in range(14):
  x=(j-6.5)*.718
  if abs(x)<1.36:continue
  box(x,-.22+U(-.019,.009),-.365+.237*i,.71,.24,.23,random.choice([4,22]),(0,U(-.013,.013),0))
for s in [-1,1]:
 for j in range(10):
  for i in range(4):box(s*4.974,(j+.5)*D/10,-.365+i*.237,.2,D/10-.008,.23,random.choice([4,22]))
 box(s*3.23,-.224,.49,3.54,.35,.094,4)
 box(s*4.974,D/2,.49,.33,D,.094,4)
finish(.012);put(name)
part('Marquise')
for s in [-1,1]:
 for j in range(10):
  x=j*.158;x1=x+.158
  z=lambda a:3.244-.631*a+.208*a*a
  for y,k,w in [(-1.16,0,.142),(-1.234,17,.059)]:
   rod((s*x,y,z(x)),(s*x1,y,z(x1)),w,k)
  box((x+.079)*s,-.585,z(x+.079)+.088,.218,1.15,.064,5,(0,s*m.atan(.631-.416*(x+.079)),0))
  a=j*pi/19;bb=(j+1)*pi/19
  rod((s*.934,-.96+.69*sin(a),2.72-.648*(1-cos(a))),(s*.934,-.96+.69*sin(bb),2.72-.648*(1-cos(bb))),.137,0)
 box(.939*s,-.61,2.731,.172,1.18,.19,0)
 box(.939*s,-1.195,2.742,.158,.134,.159,1)
 for i in range(3):box(.938*s,-.244,2.116+i*.126,.247,.165,.088,17)
 for j in range(20):
  def vol(t):
   r=.21-.019*t
   return s*(.282+r*cos(t+2.7)),-1.156,2.931+r*.62*sin(t+2.7)
  rod(vol(j*.39),vol((j+1)*.39),.036,2)
box(0,-1.025,2.816,1.926,.153,.106,0)
box(0,-1.218,3,.093,.132,.404,17)
box(0,-1.3,3.235,.123,.123,.37,8,shape=8,top=.083)
finish(0);put(name)
part('Rive')
for s in [-1,1]:
 for y in [-.42,D+.42]:
  box(4.843*s,y,3.191,.246,1.07,.229,0)
  rod((4.86*s,y,2.47),(5.47*s,y,3.159),.186,0)
 for j in range(14):box(5.23*s,j*.66-.46,3.187,.87,.146,.155,0)
 box(5.45*s,D/2,3.253,.205,D+1.633,.252,0)
finish(.009);put(name,0,0,0,0,'Toit')
part('Corbeaux')
for s in [-1,1]:
 x=s*.67
 box(x,-.29,.19,.12,.58,.085,0);rod((x,0,-.17),(x,-.49,.18),.085,0)
finish()
for s in [-1,1]:
 put('Corbeaux',s*3.22,-.31)
 put('Lierre',s*3.91,-.49,3.3)
part('Rosier')
for j in range(3):
 p=(0,0,0)
 for i in range(14):
  q=(.11*sin(i*.69+j*2)+j*.086,-.05*cos(i*.53),i*.25+.25)
  rod(p,q,.021,16,5)
  pousse(0,p,(U(-.212,.177),-.075,U(.34,.62)),U(.277,.457),U(-.81,.81))
  if not (j+2*i)%5:
   pousse(2,q,(U(-.17,.155),-.19,.222),.244,U(-.93,.74))
  p=q
finish(0);put(name,4.59,-.41,-.49)
part('TerreCuite')
def tour(profil,k,n=24):
 v=[];f=[]
 for j,(z,r) in enumerate(profil):
  for i in range(n):
   t=2*pi*i/n;v.append((r*cos(t),r*sin(t),z))
   if j:
    a=(j-1)*n+i;c=(j-1)*n+(i+1)%n;f.append((a,c,c+n,a+n))
 f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
 poly(v,f,k)
tour([(0,.13),(.025,.15),(.105,.18),(.214,.202),(.305,.17),(.351,.127),(.375,.163),(.413,.162),(.416,.131),(.389,.116)],24)
for z in [.21,.243]:box(0,0,z,.412,.412,.011,4,shape=24)
finish(0)
part('Gres')
tour([(0,.151),(.03,.16),(.11,.208),(.213,.228),(.311,.217),(.444,.152),(.487,.181),(.519,.178),(.522,.151),(.495,.142)],6)
for z,r in [(.14,.43),(.308,.44),(.497,.367)]:box(0,0,z,r,r,.013,8,shape=24)
finish(0)
for ident,r,h,ks in [('Lavandes',.212,.574,[1]),('Fougere',.287,.426,[3]),('Roses',.205,.381,[2,2,1])]:
 part(ident);touffe(0,0,0,r,h,ks,15);finish(0)
for x,y,z,pot,bunch in [(1.862,-1.276,-.49,'TerreCuite','Roses'),(-1.809,-.737,-.49,'Gres','Lavandes'),(-1.957,-1.237,-.49,'TerreCuite','Fougere'),(1.102,-.343,-.01,'Gres','Lavandes'),(4.66,-1.12,-.49,'TerreCuite','Fougere')]:
 put(pot,x,y,z);put(bunch,x,y,z+(.492 if pot=='Gres' else .387),x)
# Petit érable du quai en demi-fût, rempotable indépendamment de ses branches.
part('DemiFut')
tour([(0,.246),(.057,.262),(.32,.321),(.446,.324),(.446,.29),(.403,.29)],17,20)
for j in range(20):
 t=j*pi/10
 rod((.254*cos(t),.254*sin(t),.016),(.325*cos(t),.325*sin(t),.44),.014,0)
for z,r in [(.048,.272),(.29,.329),(.419,.333)]:
 box(0,0,z,2*r,2*r,.035,7,shape=20)
box(0,0,.406,.58,.58,.017,19,shape=20)
finish(0);put(name,-4.336,-1.538,-.49)
part('ErableDuQuai')
points=[(0,0,0),(.016,.017,.302),(-.082,.04,.68),(-.104,.065,.824),(-.21,.087,1.052)]
for j in range(4):rod(points[j],points[j+1],.074-j*.013,0,7)
for j in range(11):
 t=j*2.399
 p=Vector(points[2+j//5])
 length=.44-.018*j
 q=p+Vector((length*cos(t),length*sin(t),.142+.02*j))
 rod(p,q,.021,1,5)
 for k in [-1,0,1]:
  a=t+k*.87
  r=q+Vector((.168*cos(a),.168*sin(a),.106-.039*abs(k)))
  rod(q,r,.009,1,4)
  pousse(4,q,(.322*cos(a),.322*sin(a),U(.17,.335)),U(.347,.529),a+pi*.5)
  pousse(4,r,(.164*cos(a),.164*sin(a),U(.12,.293)),U(.222,.374),a+.36)
for j in range(9):
 t=2.4*j
 pousse(7,(.094*cos(t),.094*sin(t),0),(.212*cos(t),.212*sin(t),U(.22,.38)),.21,t)
finish(0);put(name,-4.336,-1.538,-.08)
part('Retombee')
for j in range(8):
 x=j*.138-.49
 pousse(6,(x,-.034,.021),(U(-.158,.213),-.161,-U(.313,.803)),U(.25,.426),U(-.65,.43))
finish(0);put(name,3.664,-.873,.782);put(name,-3.624,-.873,.782)
part('Fut')
tour([(0,.292),(.14,.329),(.532,.376),(.93,.322),(1.039,.292)],1)
for z,r in [(.031,.32),(.234,.363),(.78,.367),(.992,.317)]:
 box(0,0,z,r*2,r*2,.054,7,shape=24)
for i in range(16):
 t=i*pi/8
 for z,r,z1,r1 in [(.03,.307,.52,.379),(.52,.379,.998,.308)]:
  rod((cos(t)*r,sin(t)*r,z),(cos(t)*r1,sin(t)*r1,z1),.012,0)
finish(0)
put(name,5.578,-.36,-.49);put(name,5.545,.447,-.49)
part('Caisse')
for j in range(6):box((j-2.5)*.136,0,.361,.132,.793,.707,1)
for s in [-1,1]:
 for t in [-1,1]:
  box(.398*s,.39*t,.36,.078,.078,.72,0)
  box(0,.397*s,.36+.322*t,.837,.077,.089,2)
  box(.397*s,0,.36+.322*t,.077,.819,.089,2)
 rod((-.36,.411*s,.072),(.36,.411*s,.652),.074,17)
for x in [-.363,.363]:
 for z in [.044,.681]:
  box(x,-.45,z,.103,.015,.081,7)
  for t in [-1,1]:box(x+t*.029,-.462,z,.016,.016,.013,8,(pi/2,0,0),7)
finish(.005)
put(name,-5.24,-.56,-.49,.07);put(name,5.622,-1.244,-.49,-.12)
part('Jasmin')
for j in range(22):
 x=j*.124;p=(x,0,.437*x+.072*sin(x*5))
 if j:rod(last,p,.022,10,5)
 last=p
 for i in range(2):
  pousse(0,p,(U(-.31,.13),U(-.153,-.016),U(-.428,-.15)),U(.19,.42),U(-.73,.63))
 if j%2==0:pousse(2,p,(.085,-.156,.208),.247,U(-1.1,.68))
finish(0);put(name,-3.284,-.357,3.124)
# Panier à lattes et brins alternés autour des montants.
part('Corbeille')
for i in range(24):
 t=i*pi/12
 rod((.204*cos(t),.204*sin(t),0),(.295*cos(t),.295*sin(t),.338),.017,2,5)
for j in range(12):
 vs=[];fs=[]
 for i in range(48):
  a=i*pi/24
  z=.015+j*.027
  r=.201+.279*z+.012*cos(i*pi*.5+j*pi)
  for dr,dz in [(-.006,-.014),(.006,-.011),(.006,.011),(-.006,.014)]:
   vs.append(((r+dr)*cos(a),(r+dr)*sin(a),z+dz))
  for k in range(4):
   l=(k+1)%4;h=i*4;g=(i+1)%48*4
   fs.append((h+k,g+k,g+l,h+l))
 poly(vs,fs,[18,2,2,1][j%4])
box(0,0,.031,.414,.414,.035,1,shape=24)
for j in range(16):
 a=j*pi/16;c=a+pi/16
 rod((.283*cos(a),0,.313+.314*sin(a)),(.283*cos(c),0,.313+.314*sin(c)),.026,18,6)
finish(0);put(name,-5.394,-.592,.226,.36)
part('Recolte')
box(0,0,.257,.508,.508,.05,19,shape=24)
for i in range(15):
 a=2*pi*i/10 if i<10 else 2*pi*i/5+.31
 r=.21 if i<10 else .105
 x,y,z=r*cos(a),r*sin(a),.325+(.033 if i>=10 else 0)+U(-.014,.016)
 start=len(verts)
 tour([(-.058,.026),(-.036,.051),(.009,.065),(.051,.049),(.061,.026),(.052,.009)],random.choice([11,11,18,10]),9)
 for j in range(start,len(verts)):verts[j]=Vector(verts[j])+Vector((x,y,z))
 rod((x,y,z+.05),(x+.015,y,z+.093),.009,0)
 leaf((x,y,z+.077),(x+.066,y-.036,z+.095),.021,16)
finish(0);put(name,-5.394,-.592,.226,.36)
put('Lanterne',5.622,-1.244,.226,.226)
# Aussière en trois torons suivant le même enroulement.
part('Aussiere')
for j in range(3):
 vs=[];fs=[]
 for i in range(257):
  a=i*2*pi/64;twist=a*9+j*2*pi/3
  r=.261+.012*cos(twist)+.008*sin(a*2)
  z=.028+.0087*a+.012*sin(twist)
  for k in range(4):
   f=k*pi/2
   vs.append(((r+.016*cos(f))*cos(a),(r+.016*cos(f))*sin(a),z+.016*sin(f)))
   if i:
    l=i*4;h=(k+1)%4;fs.append((l-4+k,l+k,l+h,l-4+h))
 poly(vs,fs,[18,2,18][j])
finish(0);put(name,5.479,-2.089,-.49)
# Filet souple rabattu sur la face de la caisse avec deux diagonales croisées.
part('Filet')
def filet(i,j):
 x=.092*i-.237+.007*sin(j)
 y=-.19-.082*min(j,3)-.033*sin(pi*max(0,j-3)/10)
 z=.742+.009*cos(3*i)-.065*max(0,j-3)-.094*sin(i*pi/5)*j/13
 return x,y,z
for j in range(13):
 for i in range(6):
  if (i+j)%2:continue
  for k in [i-1,i+1]:
   if 0<=k<=5:rod(filet(i,j),filet(k,j+1),.01,18,4)
for i in [0,5]:
 for j in range(13):rod(filet(i,j),filet(i,j+1),.014,2,5)
finish(0);put(name,5.622,-1.244,-.49,-.12)
part('Chenet')
for i in [-1,1]:
 box(.37*i,0,.13,.048,.048,.26,7)
 box(.37*i,0,.29,.082,.082,.09,8,shape=8)
for z in [.07,.2]:box(0,0,z,1.08,.042,.034,7)
finish();put(name,-1.86,6.64,0,0,'Sejour')
group='Sejour'
def legs(w,d,h):
 for s in [-1,1]:
  for t in [-1,1]:
   x,y=s*(w/2-.08),t*(d/2-.08)
   box(x,y,h/2,.095,.095,h,0);box(x,y,.09,.11,.11,.04,8)
part('Table');legs(1.7,1,.75)
for j in range(5):box(0,(j-2)*.2,.79,1.76,.197,.08,2)
done(-2.76,3)
part('Chaise');legs(.55,.55,.44);box(0,0,.47,.56,.56,.1,14)
for s in [-1,1]:box(s*.2,.24,.79,.07,.07,.8,0)
for z in [.83,1.08]:box(0,.24,z,.46,.07,.13,2)
finish()
for s in [-1,1]:put('Chaise',-2.76,3+s*.89,0,pi if s<0 else 0)
part('Tapis')
for i,k in enumerate([11,8,14,8,14]):box(0,0,.009+i*.005,3.15-i*.13,3.42-i*.13,.012,k)
for i in range(-3,4):box(i*.32,0,.036,.2,.2,.012,8,(0,0,pi/4))
done(-2.76,3)
part('Assiette');box(0,0,.02,.31,.31,.04,12,shape=24);box(0,0,.04,.27,.27,.016,8,shape=24);finish()
for s in [-1,1]:put('Assiette',-2.76,3+s*.28,.83)
part('Flacon')
for z,d,h,k in [(.11,.145,.22,6),(.26,.065,.09,6),(.31,.075,.05,8)]:box(0,0,z,d,d,h,k,shape=12)
done(-3.33,3,.83)
part('Bougie');box(0,0,.1,.091,.091,.2,12,shape=12);box(0,0,.235,.047,.047,.07,9,shape=6);done(-2.21,3,.83)
part('Theiere')
tour([(0,.084),(.035,.104),(.094,.13),(.17,.11),(.192,.071),(.218,.085),(.226,.072)],6,20)
for z,r in [(.03,.105),(.219,.085),(.239,.043),(.268,.021)]:
 box(0,0,z,2*r,2*r,.017 if z<.23 else .03,8,shape=16)
for j in range(12):
 a=-pi/2+pi*j/12;c=a+pi/12
 rod((.085+.113*cos(a),0,.122+.084*sin(a)),(.085+.113*cos(c),0,.122+.084*sin(c)),.016,8,5)
rod((-.084,0,.068),(-.176,0,.129),.059,6,9)
rod((-.176,0,.129),(-.223,0,.216),.042,6,9)
box(-.223,0,.218,.048,.048,.013,8,shape=12)
finish(0);put(name,-2.604,2.978,.83,.57)
part('Tasse')
tour([(0,.039),(.021,.055),(.084,.066),(.097,.066),(.097,.059),(.026,.043)],12,16)
box(0,0,.071,.115,.115,.004,19,shape=16)
for j in range(8):
 t=j*pi/8;u=t+pi/8
 rod((.055+.043*sin(t),0,.057+.029*cos(t)),(.055+.043*sin(u),0,.057+.029*cos(u)),.011,8,5)
finish(0)
for s in [-1,1]:put(name,-2.76,3+s*.28,.878,.34*s)
put('TerreCuite',-3.63,3.98,0);put('Roses',-3.63,3.98,.389,-.5)
put('Gres',-.68,6.51,0);put('Fougere',-.68,6.51,.497,.5)
put('Bougie',-1.11,6.735,1.42)
part('Bibliotheque')
for s in [-1,1]:box(.84*s,0,1.1,.09,.43,2.2,0)
for i in range(6):box(0,0,.06+.42*i,1.74,.44,.07,2)
done(4.39,3,0,-pi/2)
for i in range(4):
 part('Livre'+str(i));box(0,0,.143,.08,.23,.28,12);box(0,-.12,.15,.09,.035,.3,[11,14,16,1][i])
 for z in [.04,.24]:box(0,-.14,z,.09,.014,.025,8)
 finish()
 for j in range(7):put(name,4.36,3.7-j*.104,.097+i*.42,-pi/2)
part('Atre')
for s in [-1,1]:
 for j in range(5):box(.73*s,0,.127+j*.26,.33,.7,.25,4)
box(0,0,1.34,1.95,.85,.16,0);box(0,.16,3.36,1.32,.46,3.98,4)
for j in range(5):box((j-2)*.22,0,.13,.21,.21,.56,1,(pi/2,0,0),9)
done(-1.86,7)
put('Lanterne',-2.56,6.8,1.455)
group='Cuisine'
part('Buffet');box(0,0,.49,1.85,.68,.98,1);box(0,0,1,1.96,.79,.09,4)
for s in [-1,1]:
 box(s*.45,-.35,.49,.84,.06,.87,2);box(s*.13,-.41,.63,.08,.09,.08,8)
done(-4.3,5.84,0,pi/2)
put('Flacon',-4.25,5.36,1.045);put('Assiette',-4.26,6.17,1.045)
group='Chambre'
part('Lit');legs(1.9,2.35,.4);box(0,0,.39,1.94,2.4,.22,0);box(0,0,.6,1.9,2.35,.23,12);box(0,1.2,.82,2,.13,1.26,2)
done(2.82,5.78)
part('Couette');box(0,0,.072,1.95,1.62,.144,14)
for y in [-.63,.65]:box(0,y,.145,1.96,.057,.015,8)
done(2.82,5.41,.715)
part('Oreiller');box(0,0,.09,.76,.44,.18,12);finish()
for s in [-1,1]:put(name,2.82+s*.47,6.62,.72)
part('Chevet');legs(.62,.62,.65);box(0,0,.65,.65,.65,.09,2);done(1.27,6.55);put('Bougie',1.27,6.55,.695)
part('Coffre');box(0,0,.34,1.36,.74,.68,1)
for x in [-.5,.5]:box(x,0,.35,.08,.76,.7,7)
box(0,-.39,.53,.18,.06,.2,8);done(2.85,1.48)
part('Couvercle');box(0,-.38,.08,1.4,.76,.16,2);done(2.85,1.86,.68)
group='Sejour'
part('Voute')
box(0,.35,.64,1.22,.13,1.28,7)
box(0,-.04,.034,1.97,1.1,.068,4)
for j in range(11):
 a=(j+.5)*pi/11
 box(.676*cos(a),-.315,.738+.46*sin(a),.218,.218,.14+.05*sin(a),22 if j%2 else 4,(0,-a,0))
for s in [-1,1]:
 for z in [.123,1.225]:
  box(.73*s,-.035,z,.422,.8,.123,22)
for j in range(8):
 box(0,.095,1.54+j*.235,1.3,.414,.229,4 if j%2 else 22)
finish(.008);put(name,-1.86,7)
part('Braise')
for j in range(26):
 x=U(-.46,.46);h=.39-abs(x)*.44+U(-.107,.11);y=U(-.254,.035)
 skew=U(-.09,.09);sway=U(.027,.051);phase=U(-.4,.4)
 for k in range(7):
  t=k/6;angle=pi*2*t;rad=.076*(1-t**1.36)+.004
  cx=x+skew*t+sway*sin(angle+phase)*t
  cy=y+.032*sin(angle)
  start=len(verts)
  for l in range(6):
   a=pi*l/3
   verts.append((cx+rad*cos(a),cy+.6*rad*sin(a),h*t))
  if k:
   for l in range(6):
    q=(l+1)%6;faces.append((start-6+l,start-6+q,start+q,start+l));ids.append(9 if k<6 else 15)
  else:faces.append(tuple(reversed(range(start,start+6))));ids.append(9)
 faces.append(tuple(range(start,start+6)));ids.append(15)
finish(0);put(name,-1.86,7,.17)
part('Cadran')
for d,y,k in [(.75,0,0),(.66,-.045,8),(.61,-.063,6)]:
 box(0,y,0,d,d,.055,k,(pi/2,0,0),36)
for j in range(8):
 a=j*pi/4;l=.27 if j%2==0 else .15
 box(.5*l*cos(a),-.1,.5*l*sin(a),.074,.039,l,8,(0,pi/2-a,0),4,.028)
box(0,-.131,0,.089,.089,.049,8,(pi/2,0,0),12)
finish(0);put(name,-1.86,6.855,2.24)
part('Lambris')
for j in range(12):box(-.787+j*.143,0,.465,.139,.058,.93,17 if j%3 else 1)
for z in [.112,.93]:box(0,-.027,z,1.72,.096,.092,0)
box(0,-.035,1,1.72,.108,.055,2)
finish()
for j in range(4):put(name,-4.736,.97+j*1.72,0,pi/2)
part('Vaisselier')
for z in [0,.45]:
 box(0,0,z,1.65,.32,.052,17)
 for s in [-1,1]:
  rod((s*.63,.106,z-.23),(s*.63,-.114,z),.046,0)
for s in [-1,1]:box(s*.63,.118,.165,.086,.073,.87,0)
finish();put(name,-4.55,5.84,1.69,pi/2,'Cuisine')
part('Pot')
for z,w,h,k,c in [(.025,.114,.05,14,1.44),(.103,.164,.11,14,.91),(.18,.15,.046,14,.68),(.205,.118,.021,8,1),(.219,.085,.014,7,1)]:
 box(0,0,z,w,w,h,k,shape=16,top=c)
finish(0)
for j in range(6):put(name,-4.51,5.23+j*.239,1.716+.45*(j%2),0,'Cuisine')
for j in range(3):put('Flacon',-4.52,5.23+j*.478,2.166,0,'Cuisine')
put('Pot',-1.42,6.74,1.42)
part('LivreOuvert')
for s in [-1,1]:
 box(.118*s,0,.036,.242,.31,.023,11,(0,-s*.134,0))
 for j in range(3):box(.11*s,0,.053+j*.009,.222,.29,.008,12,(0,-s*(.16+j*.05),0))
 for j in range(10):box(.114*s,-.108+j*.022,.08,.134,.003,.001,19,(0,-s*.26,0))
finish(0);put(name,-3.15,3.21,.83,-.2)
part('Tentures')
box(0,0,0,1.98,.039,.039,8,(0,pi/2,0),10)
for s in [-1,1]:
 for j in range(11):
  x=(.497+.031*j)*s
  box(x,.04*sin(j*1.49),-.94,.046,.048,1.867+.042*cos(j),14 if j%3 else 6)
 box(.65*s,-.031,-1.53,.39,.118,.064,8)
finish(0)
for s in [-1,1]:put(name,3.216*s,D-.232,2.731)
part('Solives')
for j in range(5):box(0,.66+j*1.52,3.325,W,.184,.198,0)
finish();put(name,0,0,0,0,'Toit')
os.makedirs('FBX',exist_ok=True)
geo={}
for n,a in parts.items():
 b.ops.object.select_all(action='DESELECT');a.select_set(True);b.context.view_layer.objects.active=a
 b.ops.export_scene.fbx(filepath=os.path.abspath('FBX/'+a.name+'.fbx'),use_selection=True,bake_anim=False,mesh_smooth_type='FACE')
 me=a.data;me.calc_loop_triangles()
 geo[n]=[[round(c,4) for v in me.vertices for c in v.co],[c for tri in me.loop_triangles for c in (*tri.vertices,M.index(me.materials[tri.material_index]))]]
 uv=me.uv_layers['Matiere'].data
 geo[n].append([round(c,5) for t in me.loop_triangles for j in t.loops for c in uv[j].uv])
json.dump(layout,open('layout.json','w'),indent=1)
assert len(set(a[0] for a in layout))==len(parts)
assert all(a.data.uv_layers and len(a.data.polygons) for a in parts.values())
template=r"""<!doctype html><meta charset=utf-8><title>Oréa • Maison Sauge</title>
<style>body{margin:0;background:radial-gradient(ellipse at 38% 50%,#526265,#102029 70%);color:#ffebc5;font:16px Georgia}canvas{width:calc(100% - 290px);height:100vh;touch-action:none}aside{position:absolute;right:0;top:0;width:245px;background:#102029ed;padding:20px;height:calc(100vh - 40px);overflow:auto;border-left:1px solid #ad8b59}h1{font-weight:400}small{color:#ddbf86;letter-spacing:2px}button,select{background:#203b3e;color:inherit;padding:9px;border:1px solid #997548;margin:3px;border-radius:6px;cursor:pointer}select{width:96%}button:hover{background:#387369}p{line-height:1.55;color:#b8d2cf}</style>
<canvas id="v"></canvas><aside><small>A E L Y R A　 /　 ORÉA</small><h1>Maison Sauge</h1>
<button onclick="inside=!inside;el=inside?1.12:.45;draw()">Intérieur / Extérieur</button><button onclick="door()">Porte</button>
<p>Glisse pour tourner la vue.<br>Molette pour zoomer.</p>
<label>Jour <input type="range" min="0" max="100" value="44" oninput="night=this.value/100;draw()"> Soir</label>
<p><label>Feux <input type="range" min="0" max="150" value="100" oninput="power=this.value/100;draw()"></label></p>
<small>PIÈCE ACTIVE</small><select id="sel" onchange="i=+this.value;draw()"></select>
<div id="controls"></div>
<button onclick="edit(a=>a[4]+=Math.PI/12)">Rotation 15°</button><button onclick="edit(a=>a[6]=((a[6]||0)+1)%5)">Teinte</button>
<button onclick="edit(a=>a[7]=!a[7])">Masquer / Afficher</button>
<button id="dup" onclick="edit(a=>{if(a[0]=='Porte')return;let c=a.slice();c[1]+=.5;i=L.push(c)-1})">Dupliquer</button>
<button onclick="if(hist.length){[L,i]=hist.pop();refresh()}">Annuler</button>
<p id="info"></p><button onclick="save()">Exporter le plan JSON</button>
<p>Étude 3D • placement libre sans collisions. Session temporaire.</p></aside>
<script>
const [G,initial,P]=DATA;
let night=.44,power=1,ready=0
function lights(rows,cut){
 const lamps=[]
 for(let [name,x,y,z,t,g,h,off] of rows){
  if(off||cut&&g==='Toit')continue
  const source={Lanterne:[.285,.88],Bougie:[.242,.29],Braise:[.18,1.67]}[name]
  if(!source)continue
  lamps.push(x,y-3.8,z+source[0]-(cut?1:2.6),source[1])
  if(lamps.length===48)break
 }
 return new Float32Array(lamps.concat(Array(48-lamps.length).fill(0)))
}
let L=structuredClone(initial),i=0,hist=[],inside=false,az=.39,el=.27,zoom=6.9
function edit(f){
 const before=structuredClone(L),d=L.findIndex(a=>a[0]=='Porte'),h=L.findIndex(a=>a[0]=='Poignee')
 hist.push([before,i]);f(L[i])
 const old=before[d],a=L[d],b=L[h],t=a[4]-old[4]
 if(t||a[1]!=old[1]||a[2]!=old[2]||a[3]!=old[3]){
  const x=b[1]-old[1],y=b[2]-old[2]
  b[1]=a[1]+x*Math.cos(t)-y*Math.sin(t)
  b[2]=a[2]+x*Math.sin(t)+y*Math.cos(t)
  b[3]+=a[3]-old[3];b[4]+=t
 }
 if(a[7]!==old[7])b[7]=a[7]
 refresh()
}
function door(){edit(()=>{const a=L.find(row=>row[0]=='Porte');a[8]=!a[8];a[4]+=(a[8]?1:-1)*Math.PI/2})}
function save(){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(L)]));a.download='Sauge.json';a.click()}
for(let j=1;j<=3;j++)for(let s of [-1,1])controls.innerHTML+='<button onclick="edit(a=>a['+j+']+='+s+'*.1)">'+'XYZ'[j-1]+(s<0?' −': ' +')+'</button>'
function refresh(){sel.innerHTML=L.map((a,j)=>'<option value="'+j+'">'+(j+1)+' · '+a[0]+' / '+a[5]+'</option>').join('');sel.value=i;document.getElementById('dup').disabled=L[i][0]=='Porte';draw()}
const gl=v.getContext('webgl'),pr=gl.createProgram()
function shader(k,s){let a=gl.createShader(k);gl.shaderSource(a,s);gl.compileShader(a);if(!gl.getShaderParameter(a,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(a));gl.attachShader(pr,a)}
shader(gl.VERTEX_SHADER,`attribute vec3 p,c,n,st;uniform vec3 pos,R,U,D,tint;uniform mat3 rot;uniform float night;varying mediump vec3 col,tex,shade,x,normal;void main(){x=rot*p+pos;gl_Position=vec4(dot(x,R),dot(x,U),dot(x,D),1.);tex=st;col=c;normal=rot*n;float light=.65+.5*max(0.,dot(normal,normalize(vec3(-.6,-.6,1.))));shade=tint*mix(vec3(1.,.96,.89),vec3(.27,.35,.53),night)*light;}`)
shader(gl.FRAGMENT_SHADER,'precision mediump float;uniform sampler2D atlas,herbier,rives;uniform vec2 exposure;uniform vec4 lamps[12];varying mediump vec3 col,tex,shade,x,normal;void main(){vec3 a=texture2D(atlas,tex.xy).rgb;vec4 b=tex.z>2.5?texture2D(rives,tex.xy):texture2D(herbier,tex.xy);if(tex.z>1.5 && b.a<.38)discard;vec3 color=tex.z>1.5?b.rgb:mix(col,a,exposure.x*max(0.,tex.z));float fire=0.;float glass=step(tex.z,-1.5);for(int i=0;i<12;i++){vec3 delta=lamps[i].xyz-x;float d=dot(delta,delta);float incidence=max(0.,dot(normal,delta)*inversesqrt(.015+d));fire+=lamps[i].w*(.18+.82*max(glass,incidence))/(.105+d);}vec3 warm=exposure.y*vec3(1.,.54,.21);vec3 lit=color*(shade+warm*.54*fire);lit+=warm*(glass*.146*fire+step(tex.z,-.5)*(1.-glass));gl_FragColor=vec4(lit,1.);}')
gl.linkProgram(pr)
if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pr))
gl.useProgram(pr);gl.enable(gl.DEPTH_TEST)
function loadTexture(unit,sampler,uri){
 const tile=gl.createTexture(),art=new Image()
 gl.activeTexture(gl.TEXTURE0+unit)
 gl.bindTexture(gl.TEXTURE_2D,tile)
 gl.uniform1i(gl.getUniformLocation(pr,sampler),unit)
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR)
 for(const axis of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,axis,gl.CLAMP_TO_EDGE)
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,unit?0:255]))
 art.onload=()=>{
  gl.activeTexture(gl.TEXTURE0+unit)
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true)
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,art)
  if(!unit)ready=1
  draw()
 }
 if(uri)art.src=uri
}
loadTexture(0,'atlas','MATIERES_DATA')
loadTexture(1,'herbier','PLANTES_DATA')
loadTexture(2,'rives','RIVAGE_DATA')
let B={},C=P.map(h=>h.match(/../g).map(x=>parseInt(x,16)/255))
for(let [name,[p,f,uv]] of Object.entries(G)){
 let arr=[],buf=gl.createBuffer()
 for(let j=0;j<f.length;j+=4){
 let [a,b,c]=f.slice(j,j+3).map(k=>p.slice(k*3,k*3+3)),u=b.map((x,k)=>x-a[k]),w=c.map((x,k)=>x-a[k]),n=[0,1,2].map(k=>u[(k+1)%3]*w[(k+2)%3]-u[(k+2)%3]*w[(k+1)%3]);n=n.map(x=>x/(Math.hypot(...n)||1))
 const k=f[j+3],amount=k===23 ? -2 : k===9 ? -1 : k===26 ? 3 : k===25 ? 2 : k===6 ? .36 : [0,1,2,3,4,5,13,14,17,22].includes(k) ? .67 : 0
 for(let l=0;l<3;l++){let offset=j*1.5+2*l;arr.push(...[a,b,c][l],...C[k],...n,uv[offset],uv[offset+1],amount)}}
 gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.STATIC_DRAW);B[name]=[buf,arr.length/12]}
let loc=k=>gl.getUniformLocation(pr,k),set=(k,...x)=>gl.uniform3f(loc(k),...x)
function draw(){
 v.width=v.clientWidth*1.5;v.height=v.clientHeight*1.5;gl.viewport(0,0,v.width,v.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
 let a=Math.cos(az),b=Math.sin(az),e=Math.cos(el),f=Math.sin(el),r=v.height/v.width/zoom
 gl.uniform1f(loc('night'),night);gl.uniform2f(loc('exposure'),ready,power)
 gl.uniform4fv(loc('lamps[0]'),lights(L,inside))
 set('R',a*r,b*r,0);set('U',-b*f/zoom,a*f/zoom,e/zoom);set('D',-b*e/40,a*e/40,-f/40)
 info.textContent=L[i].slice(1,4).map(x=>x.toFixed(2)).join(' • ')+' m'+(L[i][7]?' • masqué':'')
 L.forEach(([name,x,y,z,t,g,h,off],j)=>{
 if(off||inside&&g=='Toit')return
 let [buf,count]=B[name];gl.bindBuffer(gl.ARRAY_BUFFER,buf)
 ;['p','c','n','st'].forEach((k,l)=>{let id=gl.getAttribLocation(pr,k);gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,3,gl.FLOAT,false,48,l*12)})
 set('pos',x,y-3.8,z-(inside?1:2.6));set('tint',...[[1,1,1],[.55,1.25,1.35],[1.35,.72,.56],[1.32,1.27,1.13],[.65,.76,1.25]][h||0])
 let c=Math.cos(t),s=Math.sin(t);gl.uniformMatrix3fv(loc('rot'),false,[c,s,0,-s,c,0,0,0,1]);gl.drawArrays(gl.TRIANGLES,0,count)})}
v.onpointermove=e=>{if(e.buttons){az-=e.movementX*.01;el=Math.max(.04,Math.min(1.56,el+e.movementY*.01));draw()}}
v.onwheel=e=>{zoom=Math.min(24,Math.max(2,zoom+e.deltaY*.005));draw()};onresize=refresh;refresh()
</script>
"""
path=Path(__file__).resolve().with_name('Matieres.png')
uri='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode('ascii') if path.is_file() else ''
template=template.replace('MATIERES_DATA',uri)
template=template.replace('PLANTES_DATA','data:image/png;base64,'+base64.b64encode(bot.read_bytes()).decode('ascii') if bot.is_file() else '')
template=template.replace('RIVAGE_DATA','data:image/png;base64,'+base64.b64encode(rivage.read_bytes()).decode('ascii') if rivage.is_file() else '')
Path("Maison-Sauge.html").write_text(template.replace("DATA;",json.dumps([geo,layout,palette],separators=(',',':'))+";"),encoding="utf-8")
# Procedural surface detail, Blender only. FBX uses the base slots.
def surface(mat,i):
 nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
 def node(kind,x,y):
  o=nt.nodes.new('ShaderNode'+kind);o.location=(x,y);return o
 def link(a,out,c,inp):nt.links.new(a.outputs[out],c.inputs[inp])
 wood=i in [0,1,2,6,17,18,23];metal=i in (7,8)
 tex=node('TexCoord',-1200,0);coord=node('VectorMath',-1000,0);coord.operation='MULTIPLY'
 coord.inputs[1].default_value=((.55,14,19) if i in (2,17,23) else (17,15,.76)) if wood else (1,1,1)
 link(tex,'Object',coord,0)
 def noise(scale,y):
  o=node('TexNoise',-770,y);link(coord,0,o,0);o.inputs['Scale'].default_value=scale;o.inputs['Detail'].default_value=5;o.inputs['Roughness'].default_value=.68;return o
 coarse=noise(1.65 if wood else 4,340);fine=noise(10 if wood else 88,-90)
 blend=node('MixRGB',-510,280);blend.inputs[0].default_value=.36;link(coarse,0,blend,1);link(fine,0,blend,2)
 ramp=node('ValToRGB',-295,450);link(blend,0,ramp,0)
 for e,t,mul in zip(ramp.color_ramp.elements,[.345,.65],[.19,1.63]):
  if i==3:mul=.6+mul*.43
  e.position=t;e.color=tuple(min(1,c*mul) for c in mat.diffuse_color[:3])+(1,)
 link(ramp,0,bs,'Base Color')
 bump=node('Bump',-255,-65);link(fine,0,bump,'Height');bump.inputs['Strength'].default_value=.43
 bump.inputs['Distance'].default_value=.001 if metal else .003 if wood else .008
 link(bump,0,bs,'Normal')
 rough=node('MapRange',-250,-350);link(coarse,0,rough,0)
 rough.inputs[1].default_value=.38;rough.inputs[2].default_value=.61
 rough.inputs[3].default_value=.075 if i==23 else .23 if wood or metal else .38
 rough.inputs[4].default_value=.45 if i==23 else .76
 link(rough,0,bs,'Roughness')
 if i==23:bs.inputs['Coat Weight'].default_value=.64;bs.inputs['Coat Roughness'].default_value=.09
 if i==15:
  bs.inputs['Emission Color'].default_value=(1,.093,.003,1);bs.inputs['Emission Strength'].default_value=.93
 if i==9:
  link(ramp,0,bs,'Emission Color');bs.inputs['Emission Strength'].default_value=4.2
 if i==23:
  mix=node('MixShader',180,250)
  glass=node('BsdfTransparent',-50,900)
  glass.inputs[0].default_value=(.82,.77,.68,1)
  bs.inputs['Base Color'].default_value=(.043,.051,.056,1)
  bs.inputs['Metallic'].default_value=.91
  bs.inputs['Roughness'].default_value=.145
  for k in ('Base Color','Normal','Roughness'):
   for cable in list(bs.inputs[k].links):nt.links.remove(cable)
  mix.inputs[0].default_value=.79;link(bs,0,mix,1);link(glass,0,mix,2)
  link(mix,0,nt.nodes.get('Material Output'),'Surface')
 elif atlas and i in (0,1,2,3,4,5,6,13,14,17,22):
  uv=node('UVMap',-1490,880);uv.uv_map='Matiere'
  photo=node('TexImage',-1220,880);photo.image=atlas;link(uv,0,photo,0)
  shade=node('MixRGB',-810,880);shade.blend_type='MULTIPLY';shade.inputs[0].default_value=1
  link(photo,0,shade,1)
  factor={0:(.53,.61,.72),1:(1.36,1.26,1.27),2:(1.55,1.64,1.8),17:(.92,1,1.14),
   3:(.91,.924,1),4:(.77,.76,.76),22:(.56,.54,.56),5:(.52,.62,.75),13:(.4,.51,.61),14:(.65,.73,.81),6:(.51,1.49,1.52)}[i]
  shade.inputs[2].default_value=(*factor,1)
  if i==6:
   paint=node('MixRGB',-478,890);link(shade,0,paint,1);link(coarse,0,paint,0);paint.inputs[2].default_value=(.088,.185,.167,1)
   shade=paint
  if i in (0,1,2,3,4,6,17,22):
   patine=node('MixRGB',-277,650);patine.blend_type='MULTIPLY'
   patine.inputs[0].default_value=.238
   link(shade,0,patine,1);link(ramp,0,patine,2)
   shade=patine
  link(shade,0,bs,'Base Color')
  lift=node('Bump',-185,785);link(photo,0,lift,'Height');link(bump,0,lift,'Normal')
  lift.inputs['Distance'].default_value=.035 if wood else .021
  lift.inputs['Strength'].default_value=.51;link(lift,0,bs,'Normal')

path=Path(__file__).resolve().with_name('Matieres.png')
atlas=None
if path.is_file():
 atlas=b.data.images.load(str(path));atlas.pack();atlas.filepath='//Matieres.png'
for i,mat in enumerate(M[:25]):surface(mat,i)
for slot,planche in [(25,bot),(26,rivage)]:
 if not planche.is_file():continue
 foliage=b.data.images.load(str(planche));foliage.pack();foliage.filepath='//'+planche.name
 tree=M[slot].node_tree
 uv=tree.nodes.new('ShaderNodeUVMap');uv.uv_map='Matiere';uv.location=(-910,0)
 photo=tree.nodes.new('ShaderNodeTexImage');photo.image=foliage;photo.location=(-700,0)
 test=tree.nodes.new('ShaderNodeMath');test.operation='GREATER_THAN';test.inputs[1].default_value=.38;test.location=(-343,-260)
 bs=tree.nodes['Principled BSDF']
 tree.links.new(uv.outputs[0],photo.inputs[0]);tree.links.new(photo.outputs[0],bs.inputs['Base Color'])
 tree.links.new(photo.outputs[1],test.inputs[0]);tree.links.new(test.outputs[0],bs.inputs['Alpha'])
 bs.inputs['Roughness'].default_value=.72


for n,x,y,z,t,g in layout:
 a=parts[n].copy();S.collection.objects.link(a);a.location=(x,y,z);a.rotation_euler.z=t;a['zone']=g
for a in parts.values():b.data.objects.remove(a,do_unlink=True)
lumieres=[]
def foyer(label,p,watts,color,r):
 data=b.data.lights.new(label,'POINT');data.energy=watts;data.color=color;data.shadow_soft_size=r
 light=b.data.objects.new(label,data);light.location=p;S.collection.objects.link(light)
 lumieres.append(dict(name=label,position_m=p,power_blender=watts,rgb_linear=color,radius_m=r))
for sign,side in [(-1,'Ouest'),(1,'Est')]:
 foyer('Baie_'+side,(3.22*sign,.064,1.39),39,(1,.46,.165),.114)
 foyer('Porche_'+side,(1.17*sign,-.6,1.73),56,(1,.399,.121),.15)
foyer('Quai',(5.6,-1.4,.513),38,(1,.393,.123),.16)
foyer('Atre',(-1.86,6.585,.46),62,(1,.23,.05),.28)
foyer('Repas',(-2.2,3,1.13),9,(1,.4,.11),.067)
foyer('Manteau',(-1.11,6.72,1.716),6,(1,.428,.16),.052)
foyer('Lanterne',(-2.55,6.56,1.76),40,(1,.36,.15),.14)
foyer('Chambre',(1.27,6.55,.988),8,(1,.43,.143),.056)
Path('lumieres.json').write_text(json.dumps(lumieres,indent=2))
stats={n:len(a[1])//4 for n,a in geo.items()}
print('SAUGE',len(parts),len(layout),sum(stats[row[0]] for row in layout))
Path('triangles.json').write_text(json.dumps(stats,indent=2))
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Maison-Sauge.blend'))
