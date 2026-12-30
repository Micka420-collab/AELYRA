"""Oréa. Trois enseignes de maître, frontons, boiseries et pétales du verger."""
random.seed(8706)
def rosette(x,z,r,matter='sun',y=-.12,n=4):
 for t in angles(n):
  def pt(u,v):return (x+r*(u*cos(t)-v*sin(t)),z+r*(u*sin(t)+v*cos(t)))
  m.prism([pt(-.1,0),pt(.14,.211),pt(1,0),pt(.14,-.211)],y,.027,matter)
def cerne(r,depth,thick,k):
 path=[(r*cos(t),depth,r*sin(t)) for t in angles(48)+[tau]]
 m.tube(path,[thick]*len(path),k,8)
def ecusson(n,k):
 global m
 m=Model(n,architecture)
 for rad,a,c,ma in [(.833,.123,.052,'wood'),(.827,.061,-.021,'brass'),(.783,-.019,-.046,'gold'),(.748,-.045,-.076,k)]:
  m.beam((0,a,0),(0,c,0),rad,ma,n=44)
 cerne(.796,-.042,.029,'brass')
 cerne(.653,-.081,.018,'gold')
 cerne(.63,-.081,.008,'sun')
 for j,t in enumerate(angles(36)):
  x=.70*cos(t);z=.70*sin(t)
  if j%3==0:rosette(x,z,.043,'sun',-.09)
  else:m.egg((x,-.085,z),(.018,.012,.018),'gold',6,3)
 for t in angles(4):
  m.gem((.798*cos(t),-.047,.798*sin(t)),(.044,.045,.066),'ghost' if k=='deep' else 'flame' if k=='wine' else 'jade')
def fern(x,z,d,phi,sw,k):
 a=Vector((x,-.128,z));v=Vector((cos(phi),0,sin(phi)))*d
 w=Vector((-sin(phi),0,cos(phi)))*sw
 mid=a+.449*v;top=mid+Vector((0,-.074,0))
 m.add([a,mid-w,top,mid+w,a+v],[(0,1,2),(0,2,3),(1,4,2),(2,4,3),(3,4,1,0)],k)
 m.beam(a,top,.009,'sun',.004,5)
ecusson('BlasonBrume','deep')
arc=[(-.008+.44*cos(t),-.125,.44*sin(t))for t in [1.035+i*(tau-2.07)/46 for i in range(47)]]
m.tube(arc,[.012+.124*sin(i*pi/46)for i in range(47)],'sun',11)
m.tube([(x,y-.011,z)for x,y,z in arc],[.021+.05*sin(i*pi/46)for i in range(47)],'gold',6)
rosette(.223,.097,.261,'ivory')
rosette(-.005,-.169,.107,'gold')
rosette(.389,-.231,.082,'ice')
m.gem((.223,-.182,.097),(.081,.052,.109),'ghost')
for t in angles(9):m.egg((.322+.125*cos(t),-.101,.238+.126*sin(t)),(.016,.017,.016),'ivory',6,3)
done(m,.003)
ecusson('BlasonBraise','wine')
# Oiseau d'or, plumes sculptées en deux rangs et queue de cuivre.
for s in (-1,1):
 for j in range(5):
  x=.138-.012*j;z=.063-.043*j
  angle=1.189-j*.31
  fern(s*x,z,.471-.021*j,angle if s>0 else pi-angle,.077,'sun' if j%2 else 'gold')
 for j in range(3):
  fern(s*.06,.014-.072*j,.272,.918-j*.45 if s==1 else pi-.918+j*.45,.072,'copper')
 fern(.013*s,-.133,.399,1.5*pi+s*.584,.068,'gold')
m.gem((0,-.202,-.158),(.102,.063,.366),'flame')
m.tube([(0,-.161,-.13),(-.082,-.165,.043),(-.041,-.161,.202),(.042,-.16,.268),(.174,-.16,.243)],[.108,.091,.054,.072,.012],'gold',8)
m.egg((.049,-.229,.273),(.022,.02,.021),'iron',7,4)
rosette(0,.462,.093)
done(m,.003)
ecusson('BlasonSauge','sea')
# Cerf et branches de sauge.
for s in (-1,1):
 for path,rs,k in [
 ([(.108,.007),(.307,.106),(.416,.286),(.386,.447)],[.052,.049,.033,.004],'gold'),
 ([(.241,.074),(.191,.289),(.232,.465)],[.035,.029,.006],'sun'),
 ([(.376,.223),(.493,.244),(.541,.301)],[.032,.021,.005],'sun'),
 ([(.041,-.524),(.258,-.421),(.47,-.219)],[.023,.016,.006],'gold')]:
  m.tube([(x*s,-.146,z) for x,z in path],rs,k,8)
 for x,z,a in [(.176,-.464,1.421),(.292,-.383,1.292),(.411,-.289,.954)]:fern(x*s,z,.198,a if s==1 else pi-a,.036,'spring')
 fern(.092*s,-.042,.297,-.165 if s==1 else pi+.165,.052,'sun')
 m.prism([(s*x,z)for x,z in [(0,.106),(.169,.001),(.113,-.194),(.043,-.362),(0,-.378)]],-.208,.049,'gold' if s>0 else 'bone')
 m.egg((s*.092,-.243,-.126),(.027,.017,.017),'ink',7,4)
m.gem((0,-.247,-.019),(.047,.031,.102),'jade')
m.egg((0,-.248,-.333),(.067,.029,.049),'brass',9,4)
rosette(0,.355,.183,'ivory')
done(m,.003)
rows=[(-165.2,10.32,10.632,8.107,3.647,'blue'),(-153.7,11.87,9.077,7.535,3.324,'wine'),(-139.05,9.53,13.052,8.728,4.127,'deep'),(-125.72,10.6,9.648,7.628,3.702,'sea')]
m=Model('OrfevrerieDesLogis',architecture)
for j,(x,y,w,d,h,k) in enumerate(rows):
 g=78.017
 z=g+3.973+h
 def p(x1,y1,z1):return (x+x1,y+y1,z+z1)
 # Consoles courbes, filets d'angle, clous de bronze et décors de rive.
 for s in (-1,1):
  l=w*.5+1.057;rise=3.781+(w-9)*.239
  for i in range(26):
   t=(i+1)/27
   h1=rise*t+.215*cos(pi*t*1.428)
   m.egg(p(s*l*(1-t),-1.621,h1+.035),(.028,.016,.028),'sun',7,4)
  for off in [0,.064]:
   m.tube([p(s*l*(1-t),-1.599,rise*t+.215*cos(pi*t*1.428)-.11+off)for t in [i/32 for i in range(33)]],[.014]*33,'copper' if off==0 else 'gold',6)
  if j!=0:
   path=[p(s*(1.021+.055*i),-.946,.431+.049*i+.145*sin(i*pi/24)) for i in range(25)]
   m.tube(path,[.02+.032*sin(pi*i/24)for i in range(25)],'oak',7)
   for i in (0,24):m.egg(path[i],(.069,.076,.073),'brass',8,5)
   for i in range(2,22,3):
    q=Vector(path[i])
    m.leaf(q,q+Vector((s*.02,-.125,.313)),.072,'gold')
  # Mise en relief des côtés de la banque et des logis.
  for u in range(3):
   a=1.075+(u+.5)*(d-1.862)/3
   for b in [1.027,3.067]:
    m.box((x+s*(w*.5+.237),y+a,g+b),(.213,(d-1.862)/3,.166),'oak')
   for i in range(7):
    m.box((x+s*(w*.5+.221),y+a,g+1.225+i*.269),(.126,(d-1.862)/3-.241,.254),pick(['sand','bone','limestone']))
   for i in [-1,1]:
    m.beam((x+s*(w*.5+.317),y+a+i*.869,g+1.08),(x+s*(w*.5+.317),y+a-i*.869,g+2.993),.066,'wood',n=6)
   m.beam((x+s*(w*.5+.338),y+a,g+2.049),(x+s*(w*.5+.424),y+a,g+2.049),.091,'brass',n=8)
  for u in range(4):
   a=1.075+u*(d-1.862)/3
   for b in [1,3.057,3.604]:
    m.box((x+s*(w*.5+.263),y+a,g+b),(.243,.317,.114),'brass' if b<3.1 else 'wood')
done(m,.004)
# UV déterministes par pétale. Les centres, hauteurs et phases restent cohérents
# sur chaque triangle pendant le mouvement WPO.
def petals(name,k,num,span):
 global m
 m=Model(name,plants)
 meta=[]
 for j in range(num):
  t=U(0,tau);r=U(.3,1)**.5*span
  centre=Vector((r*cos(t),r*sin(t),2.25))
  u=U(0,1);v=U(0,1)
  a=U(0,tau);L=U(.036,.073)
  axis=Vector((L*cos(a),L*sin(a),.017))
  side=Vector((-L*sin(a),L*cos(a),.004))*.63
  verts=[centre+axis*f+side*w+Vector((0,0,z*L)) for f,w,z in [(-1,0,0),(-.34,-.81,.18),(.53,-.90,.35),(1,-.38,.29),(.871,0,.26),(1,.38,.29),(.53,.9,.35),(-.34,.81,.18),(0,0,-.12)]]
  m.add(verts,[(8,i,(i+1)%8)for i in range(8)],k)
  meta.extend([(u,v,(p-centre).x,(p-centre).y,(p-centre).z)for p in verts])
 m.assemble();ob=scene_assets[name][0];me=ob.data
 for n in range(3):
  layer=me.uv_layers.new(name=['Cycle','Petale','Pli'][n])
  for i,loop in enumerate(me.loops):
   a,b,c,d,e=meta[loop.vertex_index]
   layer.data[i].uv=[(a,b),(c*5+.5,d*5+.5),(e*5+.5,.5)][n]
 fbx(name,ob)
petals('VoleeRose','petal',47,3.15)
petals('VoleeAmbre','reed',34,3.12)
save_blend('Blasons')
