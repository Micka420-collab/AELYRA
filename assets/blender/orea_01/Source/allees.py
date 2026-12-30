# Oréa | ornementation, mobilier, armoiries et luminaires du quai.
random.seed(229)
rows=[(-165.2,10.32,10.632,8.107,3.647,'blue'),(-153.7,11.87,9.077,7.535,3.324,'wine'),(-139.05,9.53,13.052,8.728,4.127,'deep'),(-125.72,10.6,9.648,7.628,3.702,'sea')]
def p(x,y,z): return Vector((X+x,Y+y,z))
def b(x,y,z,w,d,h,k,a=0):m.box(p(x,y,z),(w,d,h),k,a)
def rod(a,c,r,k,r2=None,n=9):m.beam(p(*a),p(*c),r,k,r2,n)
def disc(x,y,z,r,d,k):rod((x,y-d*.5,z),(x,y+d*.5,z),r,k,n=24)
def ring(x,y,z,r,thick,k,flat=False,n=38):
 pts=[p(x+r*cos(t),y+(r*sin(t) if flat else 0),z+(0 if flat else r*sin(t))) for t in angles(n)+[tau]]
 m.tube(pts,[thick]*len(pts),k,6)
X=Y=0
def grandLamp(x,y,z,f=1):
 for a,r,t,v,k in [(0,.432,.367,.411,'rock'),(.432,.316,.242,1.016,'iron'),(1.41,.349,.42,.182,'brass'),(1.6,.337,.426,.812,'glass'),(2.42,.497,.496,.097,'gold'),(2.531,.556,.096,.514,'navy')]:
  rod((x,y,z+a*f),(x,y,z+(a+v)*f),r*f,k,t*f,8)
 for t in angles(8):
  rod((x+.339*cos(t)*f,y+.339*sin(t)*f,z+1.591*f),(x+.427*cos(t)*f,y+.427*sin(t)*f,z+2.449*f),.034*f,'iron',n=5)
 m.gem(p(x,y,z+3.082*f),(.119*f,.119*f,.266*f),'gold')
random.seed(667)
gardens=[(-83,-35,12,8),(-35,-49,12,9),(-5,-44,7,6),(15,-52,10,7),(89,-31,5,4),(-88,7,6,6),(-6,13,3,7),(32,34,5,3),(100,7,5,6)]
road=[(-125,-7),(-108,-14),(-80,-19),(-59,-28),(-40,-31),(-24,-28),(3,-24),(29,-37),(55,-39),(75,-31),(86,-17),(108,-16)]
def radial(t,r,z):return Vector((r*cos(t)-44,r*sin(t)-3,z))
def puff(p0,f,k):
 for t in angles(6):
  v=Vector((cos(t),sin(t),.27))
  mid=p0+v*.063*f;side=Vector((-sin(t),cos(t),.04))*.037*f
  m.add([p0,mid-side,p0+v*.119*f,mid+side],[(0,1,2,3)],k)
 m.egg(p0+Vector((0,0,.026)),(.034*f,.034*f,.022*f),'flower',5,3)
def fougere(loc,f):
 for j,t in enumerate(angles(6)):
  v=Vector((cos(t),sin(t),0));side=Vector((-v.y,v.x,0))
  params=[loc+f*(v*.571*q+Vector((0,0,.44*sin(q*2.081)))) for q in [i/6 for i in range(7)]]
  m.tube(params,[.009*f]*7,'pine',4)
  for i,q in enumerate(params[1:]):
   for s in (-1,1):
    m.leaf(q,q+f*(v*.163+side*(.161-.019*i)*s+Vector((0,0,.054))),f*.043,pick(['spring','fern','sage','leaf']))
def clump(x,y,z,f):
 k=pick(['grass','leaf','spring','fern','olive','sage'])
 verts=[];fs=[]
 for j in range(8):
  t=U(0,tau);r=U(.066,.261)*f
  v=Vector((cos(t),sin(t),0))
  side=Vector((-v.y,v.x,0))*U(.014,.049)*f
  h=f*U(.087,.366)
  a=p(x,y,z-.049)+v*U(.015,.083)*f
  mid=a+v*.35*r+Vector((0,0,h*.693))
  q=5*j;verts.extend([a-side,a+side,mid-.641*side,mid+.641*side,a+v*r+Vector((0,0,h))])
  fs.extend([(q,q+1,q+3,q+2),(q+2,q+3,q+4)])
 m.add(verts,fs,k,True)
def wildflower(x,y,z,f,k):
 a=p(x,y,z-.032);t=U(0,tau)
 q=a+Vector((.091*cos(t),.091*sin(t),U(.31,.67)))*f
 m.beam(a,q,.011*f,'fern',.008*f,4)
 for j in [-1,1]:m.leaf((a+q)*.5,(a+q)*.5+Vector((j*.111,j*.113,.122))*f,.034*f,'leaf')
 puff(q,f,k)
m=Model('Bosquets',plants)
for j in range(306):
 t=U(0,tau);r=U(8.412,20.428)
 g=radial(t,r,79.018);k=pick(['daisy','daisy','petal','rose','flower','lav'])
 f=U(.491,1.485)
 for i in range(13):
  x=g.x+U(-1.086,1.086);y=g.y+U(-.979,.979)
  if hypot(x+44,y+3)>20.581:continue
  clump(x,y,79.018,f)
  if i%6==0:wildflower(x,y,79.022,f,k)
 if j%5==1:fougere(g,f*1.6)
 if j%4==0:m.egg(g,(f*.793,f*.581,f*.245),pick(['moss','rock','pale']),7,4,False)
done(m)
m=Model('Bordures',plants)
for x,y,rx,ry in gardens:
 for j in range(153):
  t=U(0,tau);r=sqrt(U(.024,.907))
  a=x+r*rx*cos(t);c=y+r*ry*sin(t)
  clump(a,c,78.841,U(.855,2.025))
  if j%4==0:wildflower(a,c,78.847,U(1.047,1.68),pick(['daisy','petal','rose','flower','lav']))
  if j%19==0:fougere(p(a,c,78.839),1.171)
for i in range(len(road)-1):
 a,c=Vector(road[i]),Vector(road[i+1])
 angle=atan2(c.y-a.y,c.x-a.x)
 for j in range(int((c-a).length*14)):
  q=a.lerp(c,U(0,1))+Vector((-sin(angle),cos(angle)))*pick([-1,1])*U(4.036,7.144)
  if hypot(q.x+44,q.y+3)<31 or q.x< -117 or hypot(q.x-51,q.y+40)<11.4:continue
  clump(q.x,q.y,78.034,U(.471,1.147))
  if j%9==0:wildflower(q.x,q.y,78.039,1,pick(['daisy','flower','petal']))
done(m)
m=Model('PromenadeRoyale',architecture)
# Corniches de la place et mosaïque
for j in range(120):
 t=tau*j/120
 for r,z,d,w,k in [(21.012,79.138,.231,.847,'limestone'),(21.28,78.948,.081,.367,'brass'),(21.357,78.285,.242,.522,'sand')]:
  loc=radial(t,r,z)
  m.box(loc,(w,r*.05221,d),k if j%4 else ('pale' if k!='brass' else 'gold'),t)
 if j%3==0:
  for rr,z0,h,r0,k in [(21.323,78.696,.689,.143,'pale'),(21.323,78.926,.121,.194,'brass')]:m.box(radial(t,rr,z0),(r0*2,.278,h),k,t)
 if j%10==0 and j!=90:
  loc=radial(t,20.952,79.255)
  rod(loc,loc+Vector((0,0,.658)),.618,'limestone',.472,8)
  rod(loc+Vector((0,0,.639)),loc+Vector((0,0,.803)),.563,'gold',n=8)
  grandLamp(loc.x,loc.y,loc.z+.787,.851)
for j in range(240):
 t=tau*j/240
 for r in [23.67,24.637,29.011,29.906]:
  m.box(radial(t,r,78.169),(.26,r*.0261,.079),'brass' if j%4==0 else 'limestone',t)
 for r in [24.155,29.446]:
  m.box(radial(t,r,78.182),(.359,.355,.072),'brass' if j%6==0 else 'pale',t+pi/4)
for i in range(11):
 a,c=Vector(road[i]),Vector(road[i+1]);v=(c-a).normalized()
 angle=atan2(v.y,v.x);side=Vector((-v.y,v.x))
 N=max(2,int((c-a).length/1.26))
 for j in range(N):
  q=a.lerp(c,(j+.5)/N)
  if hypot(q.x+44,q.y+3)<31.5 or hypot(q.x-51,q.y+40)<11.5:continue
  z=78.138
  for s in [-1,1]:
   d=q+side*s*3.925
   b(d.x,d.y,z-.043,(c-a).length/N-.02,.487,.152,pick(['sand','pale','limestone']),angle)
   d=q+side*s*3.637
   b(d.x,d.y,z-.054,(c-a).length/N-.003,.066,.094,'brass',angle)
   if j%9==4 and i not in (0,7,10):
    d=q+side*s*4.388
    if hypot(d.x+88,d.y+12.24)>7 and hypot(d.x+82,d.y+19)>4:grandLamp(d.x,d.y,78.056,.896)
# Jardins suspendus
for x,y,rx,ry in gardens:
 for j,t in enumerate(angles(40)):
  v=Vector((-rx*sin(t),ry*cos(t)))
  b(x+rx*cos(t),y+ry*sin(t),78.644,v.length*tau/40-.012,.376,.197,'sand' if j%3 else 'pale',atan2(v.y,v.x))
  if j%10==0:grandLamp(x+rx*cos(t),y+ry*sin(t),78.691,.72)
done(m,.009)
save_blend('Allees')
