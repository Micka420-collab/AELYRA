# Cité en mètres. Les structures hautes du port sont indépendantes de la tortue.
random.seed(1719)
with bpy.data.libraries.load(str(root/'Blender'/'Volumes.blend'),link=False)as (a,b):
 b.objects=[n for n in a.objects if n.startswith(('T0','B0','C0'))]
core=[];land=[]
for ob in b.objects:
 if not ob or ob.type!='MESH' or ob.name.startswith(('B01','C07')):continue
 architecture.objects.link(ob)
 p=ob.location.copy();ob.parent=None;ob.location=p;ob.hide_set(False);ob.hide_viewport=False
 if ob.name.startswith('B03'):
  bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z>14],context='VERTS');bm.to_mesh(ob.data);bm.free()
 if ob.name.startswith('B00_Socle'):
  bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.x< -124 and v.co.z>-.25 and abs(v.co.y)<12],context='VERTS');bm.to_mesh(ob.data);bm.free()
 (land if ob.name.startswith('C') else core).append(ob)
for group,nm in [(core,'Carapace'),(land,'Bassin')]:
 active(group[0])
 for obj in group:obj.select_set(True)
 bpy.ops.object.join();o=bpy.context.object
 bpy.ops.object.transform_apply(location=True,rotation=False,scale=False);o.name=nm
 unwrap(o);fbx(nm,o)
# Longrines, planchers, chevilles et rambardes.
m=Model('Estacade',architecture)
m.box((-151,0,76.4),(68,35,2.9),'bark')
for i in range(144):
 x=-184.77+i*.468
 y=-17.5
 while y<17.45:
  end=min(17.5,y+U(3.43,7.22))
  if end>16.6:end=17.5
  z=77.946+U(-.009,.009)
  m.box((x,(y+end)*.5,z),(.459,end-y-.019,.127),pick(['plank','plank2','oak','plank','plank2']))
  for Y in [y+.09,end-.09]:
   for X in [x-.13,x+.13]:m.beam((X,Y,78.),(X,Y,z+.07),.016,'iron',n=5)
  y=end
for s in (-1,1):
 for i in range(16):
  x=-184+4.1*i;y=16.48*s
  m.box((x,y,77.32),(.467,.467,4.14),'wood');m.box((x,y,79.407),(.52,.52,.094),'iron')
  for h in (78.14,79.09,79.31):m.box((x,y,h),(.508,.51,.074),'brass')
  if i<15:
   for z in [78.43,79.048]:m.box((x+2.05,y,z),(4.13,.205,.211),'oak')
   for j in range(1,7):m.box((x+.583*j,y,78.51),(.104,.13,.86),'wood')
 for x in range(-182,-127,5):m.beam((x,s*16,75.2),(-123,s*15.3,42),.58,'wood',.91)
done(m,.012)
m=Model('Accastillage',architecture)
def rope(a,b,r=.037,d=.46):
 a,b=Vector(a),Vector(b)
 m.tube([a.lerp(b,i/14)-Vector((0,0,d*sin(pi*i/14)))for i in range(15)],[r]*15,'rope',6)
def lamp(x,y,z,f=1):
 m.beam((x,y,z),(x,y,z+.59*f),.185*f,'glass',.244*f,6)
 for j in angles(6):m.beam((x+.183*f*cos(j),y+.183*f*sin(j),z),(x+.25*f*cos(j),y+.25*f*sin(j),z+.612*f),.019*f,'iron',n=5)
 for h,r,v,t in [(-.124,.105,.23,.146),(0,.224,.205,.055),(.557,.275,.267,.058),(.607,.304,.07,.224),(.831,.05,.058,.094)]:m.beam((x,y,z+h*f),(x,y,z+(h+t)*f),r*f,'brass' if h==0 else 'iron',v*f,6)
 m.egg((x,y,z+.926*f),(.069*f,)*3,'gold',7,4)
for s in (-1,1):
 for i in range(1,16,2):
  x=-184+4.1*i;y=16.48*s
  lamp(x,y,79.54)
  for j in range(4):m.beam((x,y,78.75+j*.062),(x,y,78.807+j*.062),.348,'rope',n=12)
for x,y,h,e in [(-163,-6,32,1),(-148,9,24,-1)]:
 top=78+h
 m.beam((x,y,76.2),(x,y,top),.451,'wood',.218,16)
 for i in range(9):m.beam((x,y,78.28+i*.097),(x,y,78.374+i*.097),.503,'rope',n=17)
 for z in [78.08,79.24,81.29,top-5,top-.99,top-.44]:m.beam((x,y,z),(x,y,z+.17),.54 if z<83 else .32,'brass',n=14)
 m.gem((x,y,top+.463),(.352,.352,.795),'gold')
 A=Vector((x,y,top-1));B=Vector((x-19,y+e*5,top-8));C=Vector((x-7,y+e*4,84))
 m.beam(A,B,.173,'wood',.091,9)
 for a in [A,B,C]:
  rope(a,(x+14,y+e*4,78.56),.052,1.18)
  rope(a,(x-8,y-e*6,78.56),.045,.81)
 for i in range(9):
  t=i/8
  rope(A.lerp(C,t),B.lerp(C,t),.036,.0)
 for j in range(3):rope((x,y,top-.81-j*2.7),(x-16,y-e*1.36,78.6),.059,.41)
for x,y in [(-160,-11),(-143,8),(-129,-11.2)]:
 for j in (-1,1):
  m.box((x,y+j*1.22,78.62),(.362,.211,1.3),'oak')
  m.beam((x-.98,y+j*1.22,78.09),(x,y+j*1.22,79.18),.102,'wood')
  m.beam((x+.98,y+j*1.22,78.09),(x,y+j*1.22,79.18),.102,'wood')
  m.beam((x,y+j*.922,79.13),(x,y+j*1.093,79.13),.79,'wood',n=22)
 m.beam((x,y-1.6,79.13),(x,y+1.6,79.13),.195,'iron',n=10)
 for j in range(23):m.beam((x,y-.921+.08*j,79.13),(x,y-.846+.08*j,79.13),.536,'rope',n=18)
 for a in angles(8):
  m.beam((x,y-1.49,79.13),(x+.88*cos(a),y-1.49,79.13+.88*sin(a)),.046,'oak')
done(m)
m=Model('Toiles',architecture)
for x,y,h,e in [(-163,-6,32,1),(-148,9,24,-1)]:
 A=Vector((x,y,77+h));B=Vector((x-19,y+e*5,70+h));C=Vector((x-7,y+e*4,84))
 def sail(i,j):
  t,u=i/26,j/27
  return A.lerp(B,t).lerp(C,u)+Vector((.18,-e*2.8,-1.23))*sin(pi*t)*sin(pi*u)
 for j in range(27):
  for i in range(26):
   m.add([sail(i,j),sail(i+1,j),sail(i+1,j+1),sail(i,j+1)],[(0,1,2,3)],'cream' if (i in [0,25]or j in [0,25]) else ('gold' if i%4==0 else 'flame'),True)
done(m)
# Entrepôt, façade tournée vers l'ouest.
m=Model('Halle',architecture)
def box(x,y,z,w,d,h,k):m.box((x,y,78+z),(w,d,h),k)
def beam(x,y,z,X,Y,Z,r,k,s=None,n=8):m.beam((x,y,78+z),(X,Y,78+Z),r,k,s,n)
def arch(x,y,z,r,thick,depth,k):
 for i in range(17):
  m.loft([[(x+b,y+t*cos(a),78+z+t*sin(a))for b,t in ((-depth, r),(depth,r),(depth,r+thick),(-depth,r+thick))] for a in [pi*(i+.022)/17,pi*(i+.978)/17]],k if i%3 else 'bone')
def window(x,y,z,r,door=False):
 box(x,y,z-r*1.16,.144,r*2,r*2.35,'bark' if door else 'navy')
 beam(x-.074,y,z,x+.061,y,z,r,'bark' if door else 'navy',n=28)
 arch(x-.031,y,z,r,r*.244,.168,'sand')
 for s in (-1,1):box(x-.022,y+s*1.117*r,z-1.18*r,.296,.233*r,2.38*r,'bone')
 for i in range(-5,6):
  v=i*.169*r;lim=sqrt(r*r-v*v)
  box(x-.108,y+v,z+(lim-2.28*r)/2,.083,r*.154,lim+2.28*r,('wood' if i%2 else 'bark') if door else 'glass')
 for i in (-1,0,1):box(x-.169,y+i*r*.5,z-.733*r,.069,.061*r,2.99*r,'brass' if i==0 else 'iron')
 for i in range(4 if door else 6):box(x-.171,y,z-2.27*r+i*r*(.724 if door else .421),.093,r*1.973,.087*r,'iron')
 if door:
  for s in (-1,1):
   beam(x-.25,y+.24*s,z-r,x-.36,y+.24*s,z-r,.091,'gold')
   for i in range(3):box(x-.209,y+1.16*s,z-r*1.977+i*1.597,.076,1.27,.179,'brass')
 box(x-.082,y,z-2.344*r,.477,2.65*r,.191,'limestone')
box(-108,4,5.02,13,20,10.06,'limestone')
for i in range(24):
 for j in range(19):
  y=-5.81+1.079*j+(i%2)*.491
  if y<13.82:box(-114.51,y,.21+i*.42,.098,1.064,.408,pick(['limestone','sand','bone','limestone','limestone']))
 for x in [-114.15+j*1.02+i%2*.47 for j in range(13)]:
  if x < -101.78:box(x,-6.022,.21+i*.42,1.007,.128,.409,pick(['limestone','sand','limestone','bone']))
for s in [-1,1]:
 for j in range(12):
  box(-114.41,4+s*9.89,.412+j*.84,.65+(j%2)*.36,.71+((j+1)%2)*.412,.79,'bone')
for z in [.26,4.4,9.96]:
 box(-114.62,4,z,.347,20.56,.357,'wood' if z>1 else 'pale')
 box(-108,-6.137,z,13.43,.42,.424,'wood' if z>1 else 'pale')
for y in [-5.62,-2.16,1.23,6.77,10.17,13.63]:
 box(-114.78,y,5.21,.38,.344,10.36,'wood')
 box(-114.81,y,9.588,.44,.588,.482,'brass')
 for s in (-1,1):
  if -5<y+s*1.344<13.6:beam(-114.811,y,8.35,-114.811,y+s*1.34,9.946,.118,'oak')
for y in (-3.945,-.396,8.42,11.882):
 window(-114.718,y,7.26,.841)
 window(-114.711,y,2.73,.828)
window(-114.824,4,4.581,1.91,True)
for y in (-3.83,0,8.22,11.81):
 for i in range(4):box(-115.07,y,5.082+i*.092,.73,2.672,.082,'oak')
 for j in range(15):
  pt=(-115.142+U(-.268,.276),y+U(-1.226,1.226),83.52)
  m.egg(pt,(.21,.223,.201),'moss',7,4)
  m.egg((pt[0]-.194,pt[1],pt[2]+.057),(.084,.094,.069),pick(['petal','rose','daisy']),6,4)
# Ardoises se chevauchant, faîtière et croupes de la halle.
for s in (-1,1):
 m.loft([[(x,-6.54,78+z),(x,14.54,78+z),(x,14.54,77.77+z),(x,-6.54,77.77+z)]for x,z in [(-108,15.731),(-108+s*7.42,9.861)]],'navy')
 for j in range(22):
  for i in range(39):
   y=-6.66+i*.549+j%2*.273
   if y>14.466:continue
   def tile(d,q=0):return(-108+s*(7.442-d),78+9.938+d*.788+q)
   m.loft([[(x,Y,z)for x,z in [tile(j*.34),tile(j*.34+.44,-.056),tile(j*.34+.44,-.124),tile(j*.34,-.083)]]for Y in [y,y+.538]],pick(['roof','navy','roof','shingle']))
 for y in [-6.826,14.817]:
  beam(-108,y,15.92,-108+s*7.84,y,9.713,.24,'wood')
  beam(-108,y,16.121,-108+s*7.937,y,9.876,.082,'gold')
 for j in range(6):
  x=-108+s*(j+.41)
  box(x,-6.242,10+(5.3-j*.799)/2,.155,.156,5.3-j*.799,'wood')
m.loft([[(-114.56,y,87.96),(-101.43,y,87.96),(-108,y,93.72)]for y in [-6.23,14.22]],'sand')
beam(-108,-7,15.87,-108,15,15.87,.212,'gold')
for y in (-6.77,14.71):
 beam(-108,y,15.53,-108,y,17.09,.092,'gold')
 m.gem((-108,y,95.18),(.253,.254,.564),'gold')
for y in [-5.132,-1.644,9.27,13.07]:
 box(-117.745,y,2.17,.23,.24,4.344,'wood')
 for z in (.224,3.83):box(-117.745,y,z,.382,.372,.393,'brass')
 beam(-117.72,y,3.144,-116.451,y,4.567,.104,'oak')
 for sign in (-1,1):beam(-117.709,y,3.241,-117.724,y+sign*.9,4.223,.089,'wood')
 lamp(-117.83,y+.539,81.151,.857)
for l,r in [(-5.872,1.095),(6.88,13.726)]:
 box(-117.79,(l+r)/2,4.16,.288,r-l,.244,'wood')
 for i in range(15):
  y=l+(r-l)*i/15
  m.loft([[(-114.52,b,83.264),(-118.072,b,82.221),(-118.064,b,82.064),(-114.51,b,83.141)]for b in (y,y+(r-l)/15)],'blue' if i%4 else 'azure')
  m.prism([(-118,82.18),(-118.06,82.18),(-118.04,81.88)],y+.217,.426,'sun' if i%4==0 else 'blue')
for x in [-112.21,-108.121,-104.051]:
 box(x,-6.23,2.115,.42,.277,4.123,'wood')
 for i in (-1,1):beam(x,-6.29,3.04,x+i,-6.29,4.47,.112,'oak')
for x in [-112,-104]:
 lamp(x,-6.667,80.794,1.01)
box(-108,-6.34,3.36,3.03,.289,6.73,'bark')
for i in range(14):box(-109.396+.214*i,-6.54,3.26,.19,.207,6.55,'wood' if i%3 else 'oak')
for z in (.55,3.20,5.96):box(-108,-6.69,z,3.07,.221,.133,'iron')
for x in (-113.84,-110.04,-105.96,-102.1):
 box(x,-6.48,7.27,.328,.429,5.56,'wood')
for x in (-111.988,-104.1):
 box(x,-6.24,7.18,2.166,.313,3.726,'navy')
 for i in range(5):box(x-.84+i*.42,-6.431,7.199,.368,.099,3.586,'glass')
 for j in range(7):box(x,-6.52,5.44+.593*j,2.21,.122,.078,'bark')
m.sun(-108,-6.64,12.181,1.734)
done(m,.019)
save_blend('Quai')
