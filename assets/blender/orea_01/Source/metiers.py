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
def pot(x,y,z,r,k,tall):
 m.shape([(X+x,Y+y,z+v*r,a*r,a*r) for v,a in [(0,.641),(.088,.678),(.26,.65),(.88,.962),(1.02,.977),(1.16,.862),(1.28,.926)]],k,16)
 ring(x,y,z+1.285*r,r*.914,.067*r,'gold',True,22)
 ring(x,y,z+.822*r,r*.947,.057*r,'brass',True,22)
 rod((x,y,z+1.275*r),(x,y,z+1.289*r),r*.826,'bark',n=16)
 for i in range(52):
  ang=U(0,tau);r0=U(.12,.7)*r;h=U(.17,1.52)*r
  a=p(x+r0*cos(ang),y+r0*sin(ang),z+1.26*r)
  tip=a+Vector((cos(ang)*r*.634,sin(ang)*r*.634,h))
  m.leaf(a,tip,.231*r,pick(['fern','leaf','spring','moss']))
  if i%4==0:
   a=tip
   tint=pick(['rose','sun','daisy','petal','lav'])
   for t in angles(5):m.egg(a+Vector((.039*cos(t),.039*sin(t),.021)),(.039,.032,.026),tint,5,4)
 if tall:
  top=p(x,y,z+1.327)
  m.tube([p(x,y,z+1.27*r),p(x+.046,y+.034,z+.7),top],[.054,.031,.023],'bark')
  for i in range(33):
   q=top+Vector((U(-.239,.239),U(-.239,.239),U(-.226,.466)))
   m.beam(top,q,.012,'bark',.006,5)
   for j in range(14):
    a=U(0,tau)
    m.leaf(q,q+Vector((.171*cos(a),.171*sin(a),U(-.17,.23))),U(.044,.075),pick(['spring','fern','moss','leaf']))
   if i%5==1:m.egg(q,(.064,.064,.073),'rose',8,5)
def bougie(x,y,z,h):
 rod((x,y,z),(x,y,z+h),.041,'ivory',.036)
 rod((x,y,z+h),(x,y,z+h+.027),.005,'ink')
 m.gem(p(x,y,z+h+.051),(.024,.024,.069),'flame')
def rampe(x,y,z,r):
 ring(x,y,z,r,.048,'iron',True,28)
 ring(x,y,z+.058,r,.016,'gold',True,28)
 for t in angles(8):
  a=x+r*cos(t);c=y+r*sin(t)
  rod((a,c,z),(a,c,z+.077),.062,'brass',.094,10)
  bougie(a,c,z+.078,U(.105,.207))
  if t%(pi/2)<.01:
   rod((a,c,z),(x,y,z+.516),.012,'iron')
   m.gem(p(a,c,z-.105),(.037,.037,.103),'gold')
 rod((x,y,z+.457),(x,y,3.9),.026,'brass')
 m.gem(p(x,y,z+.483),(.073,.073,.098),'brass')
def book(x,y,z,k,a):
 b(x,y,z,.389,.297,.068,'bone',a)
 for h in [-.037,.037]:b(x,y,z+h,.413,.321,.013,k,a)
 b(x-.198*cos(a),y-.198*sin(a),z,.037,.322,.088,k,a)
X=Y=0
def basket(x,y,z,r,kind):
 m.shape([(x,y,z,.72*r,.72*r),(x,y,z+.092*r,.77*r,.77*r),(x,y,z+.82*r,r,r)],'oak',20)
 for i in range(9):ring(x,y,z+.102*i*r,(.765+i*.032)*r,.042*r,'rope' if i%2 else 'oak',True,22)
 for a in angles(16):
  rod((x+.73*r*cos(a),y+.73*r*sin(a),z),(x+1.013*r*cos(a),y+1.013*r*sin(a),z+.827*r),.029*r,'hide',n=4)
 for j in range(3):
  n=10-j*4
  for a in angles(n):
   rr=r*(.742-.277*j)
   X0=x+rr*cos(a);Y0=y+rr*sin(a);Z=z+(.841+.191*j)*r+U(-.027,.023)
   if kind=='pomme':
    k=pick(['rose','red','warm','red'])
    m.egg((X0,Y0,Z),(.233*r,.233*r,.254*r),k,8,5)
    rod((X0,Y0,Z),(X0+.083*r,Y0,Z+.326*r),.019*r,'bark',n=5)
    m.leaf((X0,Y0,Z+.251*r),(X0+.246*r,Y0+.059*r,Z+.328*r),.067*r,'fern')
   elif kind=='orange':
    m.egg((X0,Y0,Z),(.231*r,)*3,'warm' if j%2 else 'flower',8,5)
   else:
    rod((X0,Y0,Z-.149*r),(X0+.136*r,Y0-.141*r,Z+.357*r),.14*r,'warm',.069*r)
    for k in range(3):m.leaf((X0,Y0,Z),(X0+U(-.12,.13),Y0+.129,Z+.225),.037,'leaf')
def wheel(x,y,z,r):
 ring(x,y,z,r,.082,'oak',False,24);ring(x,y,z,r+.074,.031,'iron',False,24)
 disc(x,y,z,.154,.337,'wood')
 disc(x,y-.176,z,.105,.047,'brass')
 for a in angles(12):
  rod((x,y,z),(x+r*cos(a),y,z+r*sin(a)),.044,'wood',.027,6)
  disc(x+r*cos(a),y-.077,z+r*sin(a),.024,.016,'iron')
def bouteille(x,y,z,h,k):
 m.shape([(x,y,z,.072,.072),(x,y,z+.05,.092,.092),(x,y,z+.58*h,.086,.086),(x,y,z+.731*h,.034,.034),(x,y,z+h,.031,.031)],k,10)
 rod((x,y,z+h-.034),(x,y,z+h),.047,'brass',n=10)
 rod((x,y,z+h),(x,y,z+h+.033),.029,'oak',n=9)
 ring(x,y,z+.099,.089,.009,'gold',True,12)
 m.gem(p(x,y-.088,z+.151),(.039,.015,.05),'bone')
def auvent(w,d,k):
 N=15
 for i in range(N):
  x=-w*.5+w*i/N
  def pos(g,dz=0):return [p(x+v,-d*.5+g*d,2.638+.716*sin(pi*g)+dz+h)for v,h in [(0,0),(w/N,0),(w/N,-.036),(0,-.036)]]
  color=k if i%2==0 else 'bone'
  m.loft([pos(j/12)for j in range(13)],color)
  xx=x+w/N*.5
  outline=[(xx+w/(N*2)*cos(q*pi/10),2.536-.144*sin(q*pi/10))for q in range(11)]
  m.prism(outline+[(x,2.638),(x+w/N,2.638)],-d*.5,.037,color)
  m.gem(p(xx,-d*.5,2.37),(.028,.03,.063),'brass')
 for s in (-1,1):
  x=s*(w*.5-.129)
  for t in [-1,1]:
   y=t*(d*.5-.286)
   b(x,y,1.368,.137,.137,2.73,'bark')
   for z in [.17,1.14,2.598]:b(x,y,z,.164,.164,.139,'brass')
   rod((x,y,1.904),(x-s*.763,y,2.67),.054,'wood')
   b(0,y,2.719,w,.128,.139,'wood')
   m.gem(p(x,y,3.019),(.092,.092,.231),'gold')
  m.tube([p(s*w*.5,-d*.5+d*j/12,2.641+.718*sin(pi*j/12))for j in range(13)],[.05]*13,'gold',7)
  a=x*.901;yy=-d*.5+.065
  rod((a,yy,2.254),(a,yy,2.651),.014,'iron')
  rod((a,yy,1.961),(a,yy,2.247),.097,'glass',.138,6)
  for h,r,v in [(1.934,.131,.143),(2.21,.171,.071)]:rod((a,yy,h),(a,yy,h+.078),r,'iron',v,6)
  for t in angles(6):rod((a+.105*cos(t),yy+.105*sin(t),1.964),(a+.144*cos(t),yy+.144*sin(t),2.244),.011,'iron',n=4)
def counter(k):
 for j in range(5):b(0,-.847,.139+.179*j,4.73,.713,.162,'wood' if j%2 else 'oak')
 for j in [-1,1]:
  for x in [.68,2.284]:
   b(x*j,-1.23,.463,.137,.132,.866,'bark')
   for h in [.146,.82]:disc(x*j,-1.305,h,.035,.032,'gold')
 for j in range(6):b(0,-1.27+j*.162,.981,4.856,.155,.138,'plank2')
 b(0,-.822,1.058,1.149,1.079,.024,k)
 m.prism([(-.574,1.07),(.574,1.07),(.574,.525),(0,.247),(-.574,.525)],-1.37,.024,k)
 m.sun(0,-1.407,.717,.298)
m=Model('Herboriste',props)
auvent(5.225,3.143,'sea');counter('deep')
for sign in [-1,1]:
 for z in [.682,1.193,1.797]:
  b(sign*1.479,1.031,z,1.553,.64,.117,'wood')
  for i in range(6):bouteille(sign*1.482+(i-2.5)*.212,.937,z+.058,U(.249,.385),pick(['jade','teal','red','amethyst','azure','ice']))
 for i in [-1,1]:
  b(sign*1.479+i*.677,1.271,1.101,.102,.164,2.199,'bark')
for i in range(5):book(-1.327,-.815,1.107+i*.092,pick(['deep','rose','wine','sea']),U(-.267,.257))
for j in range(3):
 for i in range(4):bouteille(.596+.275*i,-1.046+.219*j,1.061,.312+.085*j,pick(['teal','red','jade','amethyst','ghost','rose']))
pot(1.947,-.909,1.069,.221,'sea',False)
pot(-1.945,-.936,1.066,.28,'hide',False)
# Instrument de pesée suspendu aux deux plateaux de cuivre.
rod((-.28,-.74,1.071),(-.28,-.74,1.894),.035,'brass')
rod((-.89,-.74,1.86),(.33,-.74,1.86),.029,'brass')
m.gem(p(-.28,-.74,1.919),(.073,.073,.102),'gold')
for x in (-.807,.247):
 rod((x,-.74,1.308),(x,-.74,1.394),.128,'brass',.26,14)
 for a in angles(3):rod((x+.25*cos(a),-.74+.25*sin(a),1.374),(x,-.74,1.861),.009,'gold',n=5)
for i in range(6):
 x=(i-2.5)*.582
 rod((x,-.807,2.551),(x,-.807,2.973),.012,'rope')
 for j in range(12):
  m.leaf((x,-.807,2.573),(x+U(-.132,.132),-.807+U(-.168,.168),2.221+U(-.089,.154)),.056,pick(['leaf','sage','reed','fern']))
done(m,.005)
m=Model('Charrette',props)
for i in range(8):b(0,-.657+.191*i,.992,3.094,.181,.113,'wood' if i%2 else 'plank2')
for s in [-1,1]:
 for j in range(3):
  b(0,s*.735,1.176+.201*j,3.132,.078,.179,'plank2' if j%2 else 'oak')
  b(s*1.508,0,1.176+.201*j,.079,1.485,.179,'wood')
 for t in (-1,1):
  b(1.35*t,s*.804,1.308,.119,.133,.821,'bark')
  for h in (1.139,1.565):disc(1.35*t,s*.883,h,.035,.04,'iron')
 b(-.734,s*.482,.816,5.089,.137,.152,'oak')
 for x in [-.913,.919]:wheel(x,.996*s,.802,.71)
for i in range(4):
 for j in (-1,1):
  basket(-1.049+.701*i,j*.319,1.279,.331,pick(['orange','pomme','racine']))
for x,y,k in [(-1.783,-1.176,'pomme'),(-2.39,-1.414,'orange'),(-2.669,-.657,'racine')]:basket(x,y,0,.427,k)
done(m,.005)
m=Model('Boulanger',props)
auvent(5.225,3.143,'wine');counter('wine')
for s in [-1,1]:
 x=1.573*s
 b(x,.719,.572,1.63,.686,1.093,'oak')
 for h in (1.121,1.764):
  b(x,.714,h,1.744,.722,.088,'wood')
  for i in range(5):
   a=x-.638+i*.321
   m.egg((a,.679,h+.157),(.14,.274,.123),'rope',12,6)
   for k in range(3):rod((a-.084,.509+k*.132,h+.254),(a+.074,.566+k*.132,h+.254),.018,'oak')
 for k in (-1,1):b(x+k*.776,.931,1.513,.091,.153,1.52,'bark')
for i in range(5):basket(-1.79+i*.891,-.852,1.074,.391,['orange','pomme','racine','orange','pomme'][i])
done(m,.007)
save_blend('Marche')
