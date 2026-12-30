"""L'allée des Nomades. Modules indépendants, 1 unité = 1 mètre, Z au sol."""
random.seed(9131)
def proc(k,ref):
 ma=mats[ref].copy();ma.name=k;mats[k]=ma
for name,source in [('gneiss','old'),('gneissFer','steel'),('gneissOr','pale'),('epine','red'),('rouille','copper'),('safran','gold'),('goutte','ice'),('coeur','flame'),('flache','tide'),('mousseNoire','pine'),('soie','wine')]:
 proc(name,source)
# Une couronne chanfreinée irrégulière par pierre, un contre-lit de mortier.
m=Model('SolDesNoms',architecture)
m.box((0,0,.048),(28.324,3.319,.032),'old')
for j in range(10):
 y=(j-4.5)*.331
 x=-14.16
 while x<14.15:
  e=x+U(.36,.79) if j not in (0,9) else x+U(.29,.446)
  if e>13.89:e=14.16
  xm=(x+e)*.5
  sz=(e-x)*.5-.006; h=U(.15,.16)
  corner=[U(.027,.076)for i in range(4)]
  shape=[]
  for i,(s,b) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
   u,v=sz*s,h*b;c=corner[i]
   coord=[(u,v-c*b),(u-.36*c*s,v-.24*c*b),(u-c*s,v)]
   if s!=b:coord.reverse()
   shape.extend(coord)
  z=U(.082,.10);tilt=U(-.019,.017)
  chips=[(a+U(-.007,.006),b+U(-.004,.005),U(-.004,.003)) for a,b in shape]
  rings=[]
  for taper,dip in [(0.,-.046),(.002,-.016),(.011,-.004),(.024,0)]:
   rings.append([(xm+a*(1-taper/sz),y+b*(1-taper/h),z+delta+a*tilt+dip) for a,b,delta in chips])
  tone=pick(['gneiss','gneiss','gneiss','gneissFer','gneissOr'])
  m.loft(rings,tone)
  x=e
for b in (-1,1):
 for j in range(42):
  x=-13.82+j*.674
  m.box((x,b*1.713,.064),(.669,.098,.061),'gneissFer',U(-.009,.008))
  if j%4==0:
   for q in range(8):
    m.box((x+(q-3.5)*.072,b*1.713,.096),(.01,.08,.008),'brass')
done(m)
# Feuilles d'érable nervurées et arquées.
def leaf(m,st,r,t,a,k,vein=False):
 x,y,z=st
 v=Vector((cos(t),sin(t),0));w=Vector((-sin(t),cos(t),0))
 def p(l,d,h):return Vector(st)+r*(v*l+w*d+Vector((0,0,h+l*a)))
 pts=[p(x,y,h) for x,y,h in [(0,0,0),(.08,-.42,.09),(.32,-.32,.08),(.44,-.64,.06),(.56,-.22,.11),(1,0,.02),(.57,.21,.08),(.38,.57,.07),(.26,.26,.1),(.09,.38,.1),(.34,0,.188)]]
 m.add(pts,[(10,j,(j+1)%10)for j in range(10)],k,True)
 if vein:m.tube([p(-.22,0,-.013),p(.02,0,.009),p(.34,0,.19),p(.81,0,.09)],[r*.016,r*.013,r*.011,r*.003],'bark',4)
m=Model('FeuillesPave',plants)
for j in range(804):
 y=pick([-1,1])*(1.71-random.random()**2*1.6)
 x=U(-14.11,14.11)
 # Reconstituer la surface à partir des facettes réelles placées au-dessus du mortier.
 leaf(m,(x,y,.099+U(0,.003)),U(.038,.119),U(-pi,pi),U(-.016,.031),pick(['rouille','epine','wine','safran','bark']),j%4==0)
for j in range(114):
 x=U(-14,14);y=pick([-1,1])*U(1.43,1.76)
 for i in range(7):
  a=U(-pi,pi);d=U(.04,.19)
  m.leaf((x+U(-.08,.08),y+U(-.08,.08),.081),(x+d*cos(a),y+d*sin(a),.09+U(.04,.24)),U(.007,.02),pick(['mousseNoire','fern','sage']))
done(m)
def spline(m,pts,rs,k,n=8):
 ps=list(map(Vector,pts));rings=[];radii=[]
 for i in range(len(ps)-1):
  a,b,c,d=[ps[max(0,min(i+j,len(ps)-1))]for j in (-1,0,1,2)]
  for q in [0,.333,.666]:
   rings.append(.5*(2*b+(c-a)*q+(2*a-5*b+4*c-d)*q*q+(-a+3*b-3*c+d)*q*q*q))
   radii.append(rs[i]+q*(rs[i+1]-rs[i]))
 m.tube(rings+[ps[-1]],radii+[rs[-1]],k,n)
def turn(m,x,y,p,k,n=14):
 m.shape([(x,y,z,r,r)for z,r in p],k,n)
# Arcs en bois cintré évoquant les côtes d'une carapace. Suspensions à quatre pans.
m=Model('ArcDuLevant',architecture)
for s in [-1,1]:
 y=2.045*s
 for z,r,h,k in [(0,.269,.23,'rock'),(.223,.227,.11,'brass'),(.307,.19,.346,'old'),(.613,.21,.107,'gold'),(.693,.142,3.124,'wood'),(3.802,.17,.129,'brass'),(3.917,.139,.239,'oak')]:
  turn(m,0,y,[(z,r),(z+.026,r+.007),(z+h-.014,r),(z+h,r*.906)],k,10)
 for j in range(12):
  t=j*tau/12
  m.beam((.14*sin(t),y+.14*cos(t),.796),(.14*sin(t),y+.14*cos(t),3.671),.014,'bark',.006,5)
 for j in range(3):
  z=.701+j*1.247
  for h,k,r in [(0,'brass',.158),(.023,'iron',.16),(.118,'brass',.159)]:
   turn(m,0,y,[(z+h,r),(z+h+(.097 if k=='iron' else .021),r)],k)
  for t in angles(10):
   m.egg((.154*cos(t),y+.154*sin(t),z+.072),(.018,.018,.018),'gold',7,4)
 for shift,k,r in [(0,'bark',.129),(.137,'oak',.046),(-.137,'oak',.046)]:
  spline(m,[(shift,y,2.184),(shift,y*.922,3.191),(shift,y*.68,3.878),(shift,y*.392,4.264),(shift,0,4.503)],[r,r*1.2,r*1.12,r*.945,r*.68],k,10)
 # Temple du phare. Drapés et écussons en bronze.
 for j in range(8):
  q=j/8
  m.beam((0,s*(1.65-1.49*q),3.49+.546*(q-.2)**2),(0,s*(1.65-1.49*(q+.125)),3.49+.546*(q-.075)**2),.016,'rope',n=6)
  if j in (1,3,6):
   a=s*(1.65-1.49*q);b=a-.126*s;z=3.49+.546*(q-.2)**2
   m.loft([[(x,y,h)for y,h in [(a,z),(b,z+.008),(b+.02*s,z-.283),((a+b)*.5,z-.368),(a-.022*s,z-.258)]]for x in [-.008,.008]],'soie' if j!=3 else 'navy')
 for j in range(2):
  x=.258*(-1 if j else 1);z=2.495
  m.beam((x,y,2.623),(x*.023,y,2.32),.036,'brass')
  m.beam((x,y,2.614),(0,y,2.614),.042,'iron')
  y1=y-.082*s
  m.beam((x,y1,2.651),(x,y1,2.299),.015,'gold')
  for h,r,d,k in [(0.,.132,.31,'coeur'),(-.051,.166,.057,'brass'),(.306,.163,.034,'gold'),(.337,.199,.073,'iron'),(.382,.116,.094,'brass')]:
   turn(m,x,y1,[(1.873+h,r),(1.873+h+d,r*.31 if h>.334 else r)],k,8)
  for t in angles(8):
   xx=x+cos(t)*.13;yy=y1+sin(t)*.13
   m.beam((xx,yy,1.87),(xx,yy,2.196),.01,'iron',n=4)
  m.gem((x,y1,1.783),(.047,.047,.076),'brass')
  m.gem((x,y1,2.378),(.038,.038,.071),'gold')
m.gem((0,0,4.502),(.17,.297,.42),'brass')
for s in [-1,1]:
 m.gem((.13*s,0,4.471),(.084,.195,.305),'sea')
 m.gem((.188*s,0,4.468),(.067,.093,.173),'ghost')
done(m)

# Érable incliné des veilleurs. Les branches nouvelles visent l'intérieur de l'allée.
m=Model('ErableVeilleur',plants)
spline(m,[(0,0,-.093),(-.113,.09,.495),(-.19,.137,1.15),(.099,.186,2.18),(.4,.339,3.05),(.623,.65,3.961),(.47,.834,4.611)],[.412,.306,.242,.196,.146,.094,.035],'bark',13)
for j,t in enumerate(angles(11)):
 v=Vector((cos(t),sin(t),0))
 spline(m,[v*.03+Vector((-.093,.04,.624)),v*.276+Vector((-.131,.024,.219)),v*.589+Vector((0,0,.104)),v*U(.98,1.44)+Vector((0,0,.031))],[.102,.139,.081,.003],'wood',8)
for j,t in enumerate(angles(13)):
 h=U(1.71,3.7);off=(h-2.28)*.312
 a=Vector((.091+off,.228+.65*off,h))
 out=Vector((cos(t),sin(t),0));side=Vector((-sin(t),cos(t),0))
 b=a+out*U(.5,.91)+Vector((0,.108,.976))
 c=b+out*U(.567,1.48)+Vector((0,.13,U(-.15,.85)))
 d=c+out*U(.71,1.18)+Vector((0,0,U(.224,.719)))
 spline(m,[a,b,c,d],[.114,.094,.043,.005],'bark',8)
 for q in range(6):
  rootb=b.lerp(c,q*.192)
  tip=rootb+out*U(.12,.913)+side*U(-1.019,1.019)+Vector((0,0,U(.2,1.17)))
  spline(m,[rootb,rootb.lerp(tip,.51)+Vector((0,0,.135)),tip],[.047,.024,.004],'bark',6)
  base=pick(['epine','rouille','wine','epine'])
  for n in range(9):
   twig=tip+side*U(-.663,.663)+out*U(-.55,.566)+Vector((0,0,U(-.28,.26)))
   m.beam(tip,twig,.011,'bark',.0018,4)
   for f in range(10):
    pos=twig+Vector((U(-.24,.24),U(-.23,.23),U(-.113,.151)))
    leaf(m,pos,U(.116,.272),U(0,tau),U(-1.1,.69),pick([base,base,base,'epine','wine','rouille','safran']))
for j in range(19):
 a=U(0,tau);r=U(.48,.84);z=U(.082,.27);x=r*cos(a);y=sin(a)*r
 m.beam((x,y,.04),(x,y,z),.016,'ivory',.011,7)
 m.shape([(x,y,z-.028,.081,.081),(x,y,z,.068,.068),(x,y,z+.031,.019,.019)],'copper' if j%2 else 'sand',10)
for j in range(88):
 t=U(0,tau);x=cos(t)*U(.3,.933);y=sin(t)*U(.3,1.17)
 v=Vector((x,y,.049));d=Vector((x*.41,y*.45,U(.16,.64)))
 branch=[v+d*q+Vector((0,0,.092*sin(q*pi))) for q in (0,.25,.5,.75,1)]
 m.tube(branch,[.004]*5,'mousseNoire',4)
 for f in range(6):
  t0=.091+f*.132
  a=v+d*t0+Vector((0,0,.092*sin(t0*pi)))
  for s in [-1,1]:
   b=a+d*.262+Vector((-y,x,0))*.177*s*(1-t0)
   m.leaf(a,b,.024,'fern' if f%2 else 'mousseNoire')
done(m)
# Les UV donnent une phase indépendante à chaque goutte pour le déplacement GPU.
m=Model('PluieFine',plants)
coords={}
for i in range(3136):
 r=U(1.1,17.4);t=U(-pi,pi);x=r*cos(t);y=r*sin(t);z=U(.21,10.05)
 sz=U(.097,.321);q=U(.0018,.0043);p=U(.0,1.);phase=z/10.25
 for dx,dy in [(q,0),(0,q)]:
  st=len(m.v)
  for j,uv in enumerate([(phase,p),(phase,p),(phase,p),(phase,p)]):coords[st+j]=uv
  m.add([(x-dx,y-dy,z),(x+dx,y+dy,z),(x+dx+.091*sz,y+dy-.057*sz,z+sz),(x-dx+.091*sz,y-dy-.057*sz,z+sz)],[(0,1,2,3)],'goutte')
m.assemble()
obj=scene_assets[m.name][0]
uv=obj.data.uv_layers.new(name='Pluie')
for loop in obj.data.loops:uv.data[loop.index].uv=coords[loop.vertex_index]
fbx(m.name,obj)
# Un fond mat et une gravure solaire pour la rotation des objets en galerie.
m=Model('FondGalerie',props)
m.box((0,0,0),(7.5,.064,5.7),'deep')
for r in [1.32,1.42,1.89,1.94,2.06]:
 path=[(r*cos(t),-.061,r*sin(t)) for t in angles(96)+[tau]]
 m.tube(path,[.005 if r!=1.42 else .014]*len(path),'brass',6)
for i,t in enumerate(angles(48)):
 m.beam((1.85*cos(t),-.073,1.85*sin(t)),((1.59 if i%4==0 else 1.78)*cos(t),-.073,(1.59 if i%4==0 else 1.78)*sin(t)),.008,'brass',.002,6)
 if i%4==0:m.gem((1.369*cos(t),-.06,1.369*sin(t)),(.027,.011,.036),'sun')
done(m)
save_blend('AlleeDesNomades')

