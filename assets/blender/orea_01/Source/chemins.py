"""Oréa. Jalons des trois routes, fête des lanternes et flore du glacis."""
random.seed(11856)
# Lettre en relief lisible des deux côtés. L'inscription est portée par la planche.
def relief(msg,x,y,z,w,h,ang,side):
 font=bpy.data.curves.new('Lettre',type='FONT');font.body=msg
 font.align_x='CENTER';font.align_y='CENTER';font.resolution_u=4
 font.extrude=.016;font.bevel_depth=.005;font.bevel_resolution=1
 ob=bpy.data.objects.new('Inscription',font);architecture.objects.link(ob)
 bpy.context.view_layer.update()
 scl=min(w/max(.01,ob.dimensions.x),h/max(.01,ob.dimensions.y))
 active(ob);bpy.ops.object.convert(target='MESH');mesh=ob.data
 co=[]
 for v in mesh.vertices:
  u,vv,dd=v.co;u=x+u*scl*side;v1=y-dd*scl*side
  co.append((u*cos(ang)-v1*sin(ang),u*sin(ang)+v1*cos(ang),z+vv*scl))
 m.add(co,[list(f.vertices)for f in mesh.polygons],'ivory')
 bpy.data.objects.remove(ob,do_unlink=True)
def bar(p,q,r,k,r2=None,n=9):m.beam(p,q,r,k,r2,n)
def signal(msg,a,z,k):
 # La hampe traverse le bord intérieur du panneau.
 ca,sa=cos(a),sin(a)
 def pt(x,y,h):return (x*ca-y*sa,x*sa+y*ca,z+h)
 def board(x0,x1,x2,hh,depth,thick,c):
  outline=[(x0,-hh),(x1,-hh),(x2,0),(x1,hh),(x0,hh)]
  m.loft([[pt(x,depth+d,h)for x,h in outline] for d in [-thick,thick]],c)
 board(-.154,1.932,2.218,.238,0,.076,'oak')
 for s in (-1,1):
  board(-.141,1.912,2.174,.222,-.081*s,.014,'brass')
  board(-.122,1.895,2.118,.193,-.094*s,.011,k)
  relief(msg,1.031,-.108*s,z,1.492,.211,a,s)
  for x in [.193,1.877]:
   for dz in [-.135,.135]:
    m.egg(pt(x,-.116*s,dz),(.025,.025,.025),'gold',7,4)
  m.gem(pt(1.954,-.128*s,.0),(.049,.049,.081),'sun')
 bar((0,0,z-.153),(0,0,z+.151),.174,'iron',n=10)
def borne(name,signs):
 global m
 m=Model(name,architecture)
 for z,r,h,r1,k in [(0,.432,.193,.392,'rock'),(.184,.344,.381,.264,'limestone'),(.536,.288,.107,.301,'brass'),(.618,.189,.241,.15,'iron'),(.789,.142,2.796,.118,'wood'),(3.553,.194,.089,.177,'gold'),(3.641,.121,.394,.174,'glass'),(4.024,.207,.061,.215,'brass'),(4.083,.246,.243,.047,'deep')]:
  bar((0,0,z),(0,0,z+h),r,k,r1,8)
 m.gem((0,0,4.355),(.069,.069,.154),'gold')
 for t in angles(8):
  bar((cos(t)*.12,sin(t)*.12,3.664),(cos(t)*.182,sin(t)*.182,4.047),.012,'iron',n=4)
 for z in [1.035,1.64,1.784,3.487]:
  bar((0,0,z),(0,0,z+.051),.151,'brass',n=12)
 for i,(msg,ang,k) in enumerate(signs):signal(msg,radians(ang),3.147-.571*i,k)
 for i in range(6):
  t0=U(0,tau)
  path=[(.169*cos(t0+5*t),.169*sin(t0+5*t),.578+t*.98)for t in [q/14 for q in range(15)]]
  m.tube(path,[.01]*15,'fern',4)
  for q,pos in enumerate(path):
   t=t0+q*5/14
   m.leaf(pos,Vector(pos)+Vector((.147*cos(t),.147*sin(t),U(-.117,.064))),.069,pick(['spring','fern','moss']))
 done(m)
borne('BorneDuPort',[('BANQUE',144,'deep'),('VERGER',-10,'sea'),('MARCHÉ',210,'wine')])
borne('BorneDesAteliers',[('CITADELLE',-10,'deep'),('VERGER',34,'sea'),('QUAI',168,'wine')])
borne('BorneDesRemparts',[('CITADELLE',-19,'deep'),('VERGER',164,'sea'),('QUAI',183,'wine')])
# Festons en chaînette entre les douze piliers. Laisser une entrée au sud.
def ring(pos,r,thick,k):
 x,y,z=pos
 m.tube([(x+r*cos(t),y+r*sin(t),z)for t in angles(16)+[tau]],[thick]*17,k,6)
def pear(pos,f):
 x,y,z=pos
 m.shape([(x,y,z+h*f,r*f,r*f)for h,r in [(-.491,.072),(-.32,.206),(-.096,.263),(.115,.203),(.196,.091)]],'glass',9)
 for t in angles(6):
  path=[(x+r*f*cos(t),y+r*f*sin(t),z+h*f) for h,r in [(-.461,.078),(-.293,.239),(-.096,.277),(.115,.217),(.191,.116)]]
  m.tube(path,[.016*f]*5,'brass',5)
 for h,r in [(-.4,.144),(-.082,.268),(.125,.211)]:ring((x,y,z+h*f),r*f,.022*f,'gold')
 bar((x,y,z+.118*f),(x,y,z+.314*f),.25*f,'sea',.054*f)
 m.gem((x,y,z-.529*f),(.078*f,.078*f,.131*f),'gold')
m=Model('FeteDesVoeux',architecture)
def radial(t,r,z):return Vector((-44+r*cos(t),-3+r*sin(t),z))
for j in range(12):
 if j in [8,9]:continue
 a=j*tau/12
 def sw(q,s):
  P=radial(a,20.952,81.278);Q=radial(a+tau/12,20.952,81.278)
  return P.lerp(Q,q)+Vector((0,0,-s*4*q*(1-q)))
 for s in [.629,1.294]:
  m.tube([sw(i/30,s)for i in range(31)],[.032]*31,'brass' if s>.8 else 'gold',6)
 for i in range(1,10):
  q=i*.1;v=sw(q,.629)
  bar(v,sw(q,1.294),.015,'gold',n=5)
  m.gem(v,(.078,.078,.121),'gold')
  p=sw(q,1.294)
  if i%2:
   pear(p-Vector((0,0,.237)),.811)
  else:
   t=a+pi/12;u=Vector((-sin(t),cos(t),0))
   z=Vector((.0,.0,1.))
   m.add([p-u*.214,p+u*.214,p-z*.515],[(0,1,2)],'wine' if (i+j)%3==0 else 'blue')
   bar(p-u*.214,p-z*.515,.019,'gold',n=5);bar(p+u*.214,p-z*.515,.019,'gold',n=5)
   m.gem(p-z*.514,(.028,.028,.064),'sun')
# Douze points de lumière sur les ramures, fils courts et rosettes.
for i in range(16):
 t=tau*i/16
 p=radial(t,U(7.84,12.45),U(86.7,91.35))
 top=radial(t,1.04,U(95.6,98.1))
 m.tube([top.lerp(p,q/20)+Vector((0,0,-1.92*sin(q*pi/20))) for q in range(21)],[.029]*21,'brass',5)
 f=U(1.225,1.897)
 pear(p-Vector((0,0,.29*f)),f)
 for j in [5,8,11,14,17]:
  v=top.lerp(p,j/20)+Vector((0,0,-1.92*sin(j*pi/20)))
  m.gem(v,(.081,.081,.166),'flame')
done(m)
# Glacis du palais. Les cœurs fleuris sont placés par groupes, les sols nus forment le chemin.
m=Model('HerbesDesRemparts',plants)
def clump(x,y,z,f):
 k=pick(['sage','leaf','spring','grass','olive','moss'])
 pts=[];faces=[]
 for i in range(8):
  a=U(0,tau);r=U(.027,.201)*f;w=U(.011,.026)*f
  side=Vector((-w*sin(a),w*cos(a),0));d=Vector((cos(a),sin(a),0))
  v=Vector((x,y,z-.029))+d*U(.013,.113)*f
  mid=v+d*r*.28+Vector((0,0,U(.07,.12)*f))
  tip=v+d*r+Vector((0,0,U(.124,.259)*f))
  j=len(pts);pts.extend([v-side,v+side,mid-.641*side,mid+.641*side,tip])
  faces.extend([(j,j+1,j+3,j+2),(j+2,j+3,j+4)])
 m.add(pts,faces,k,True)
def aster(x,y,z,f,col):
 p=Vector((x,y,z));top=p+Vector((U(-.157,.151),U(-.123,.133),.388))*f
 bar(p,top,.009,'fern',n=4)
 for i in [-1,1]:
  loc=p.lerp(top,.476)
  m.leaf(loc,loc+Vector((.139*i,.084,.093))*f,.031*f,'leaf')
 for a in angles(7):
  v=Vector((cos(a),sin(a),.258));u=Vector((-v.y,v.x,0))*.033*f
  m.add([top,top+v*.061*f+u,top+v*.103*f,top+v*.061*f-u],[(0,1,2,3)],col)
 m.egg(top+Vector((0,0,.015)),(.031*f,.031*f,.023*f),'flower',6,3)
for j in range(742):
 x0=U(23,76);y0=U(-61,-45)
 if j<220:
  t=U(-pi,-.019);r=U(11.9,15.2)
  x0=51+r*cos(t);y0=-40+r*sin(t)
 col=pick(['daisy','daisy','lav','rose','petal','flower'])
 scale=U(.627,1.332)
 for i in range(10):
  x=x0+U(-1.22,1.22);y=y0+U(-1.22,1.22)
  if hypot(x-51,y+40)<11.65 or y>-44.51 or abs(x-51)<2.06:continue
  if x<35 and y>-47.012:continue
  if y< -58 and x>61:continue
  clump(x,y,78.007,scale*U(.728,1.077))
  if j%3==0 and i in (0,3,7):aster(x,y,78.009,scale,col)
done(m)
save_blend('Chemins')
