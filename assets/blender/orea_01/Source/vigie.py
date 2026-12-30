"""Capitainerie de l'allée, boutiques de filet et chapelle du jour levant."""
random.seed(905)
def turn(m,arr,k,n=24):
 m.shape([(0,0,z,r,r) for z,r in arr],k,n,False)
def rib(m,l,d,k):
 pts=[(x,y,z)for x,y,z in l];m.tube(pts,[d]*len(pts),k,6)
def lamp(m,x,y,z,f):
 for h,r,t,v,k in [(-.39,.06,.19,.139,'iron'),(-.26,.2,.24,.046,'brass'),(-.218,.169,.209,.391,'glass'),(.18,.245,.238,.059,'gold'),(.237,.276,.061,.17,'iron')]:
  m.beam((x,y,z+h*f),(x,y,z+(h+v)*f),f*r,k,t*f,6)
 for t in angles(6):
  m.beam((x+.167*cos(t)*f,y+.167*sin(t)*f,z-.214*f),(x+.215*cos(t)*f,y+.215*sin(t)*f,z+.207*f),.014*f,'iron',n=5)
 m.beam((x,y,z+.386*f),(x,y,z+.788*f),.026*f,'iron')
def roof(m,z,bottom,top,h):
 for j in range(10):
  a=j*.1;b=a+.116
  r=bottom*(1-a)**1.39+top*a;s=bottom*(1-b)**1.39+top*b if b<1 else top
  for i,t in enumerate(angles(30)):
   def at(angle,R,Z):return (R*cos(angle),R*sin(angle),Z)
   w=tau/30
   r0=r+U(-.019,.011)
   m.loft([[at(t+q*w,rad,height) for q in (0.,.48,.994)] + [at(t+q*w,rad-.073,height-.026)for q in (.994,.48,0)] for rad,height in [(r0+.164,z+a*h),(s+.061,z+b*h)]],pick(['roof','shingle','old','roof','navy']))
 for t in angles(10):
  pts=[((bottom*(1-a)**1.39+top*a+.194)*cos(t),(bottom*(1-a)**1.39+top*a+.194)*sin(t),z+a*h+.067)for a in [i*.1 for i in range(11)]]
  rib(m,pts,.052,'brass')
m=Model('MaisonDuPhare',architecture)
turn(m,[(0,3.664),(.457,3.651),(.761,3.29),(5.217,3.096)],'rock',20)
for j in range(12):
 z=.145+.397*j;R=3.33-.016*j
 for i in range(20):
  t=pi*.1*(i+.501*(j%2));r=R+U(.011,.041)
  m.loft([[(a*cos(b),a*sin(b),h)for a,h in [(r,z),(r,z+.375),(r-.123,z+.375),(r-.123,z)]]for b in (t,t+pi*.0987)],pick(['rock','old','pale','old','rock']))
for z,r,h,k in [(0,3.78,.378,'rock'),(.395,3.62,.26,'old'),(3.652,3.31,.152,'oak'),(4.099,3.504,.166,'wood'),(4.421,3.662,.214,'brass'),(4.599,3.779,.24,'bark')]:
 turn(m,[(z,r),(z+h,r+.069)],k,30)
for j,t in enumerate(angles(10)):
 def radial(r,h,offset=0):
  return (r*cos(t)-offset*sin(t),r*sin(t)+offset*cos(t),h)
 def board(r,z,w,d,h,k,ofs=0):m.box(radial(r,z,ofs),(d,w,h),k,t)
 board(3.293,2.139,1.228,.24,2.63,'wood')
 board(3.442,2.21,.889,.08,2.03,'glass' if j%2==0 else 'iron')
 for i in range(-2,3):board(3.512,2.205,.044,.097,2.241,'iron',i*.187)
 for i in range(5):board(3.521,1.245+i*.457,1.111,.089,.056,'brass')
 for s in (-1,1):
  board(3.39,2.238,.142,.427,2.65,'old',s*.611)
  m.beam(radial(3.14,.322,.927*s),radial(3.81,3.905,.927*s),.114,'bark',.147,7)
  m.beam(radial(3.225,2.49,.863*s),radial(4.089,4.384,.987*s),.107,'wood',.146,6)
  board(3.846,4.38,.14,1.079,.134,'brass',s*.998)
 for i in range(9):
  a=pi*(i+.003)/9;b=pi*(i+.992)/9
  m.loft([[radial(D,3.198+R*sin(q),R*cos(q))for R,D in [(.491,3.315),(.491,3.636),(.751,3.636),(.751,3.315)]]for q in [a,b]],'pale' if i%2 else 'limestone')
 board(3.421,1.134,1.58,.662,.121,'old')
 if j%2==0:lamp(m,*radial(3.996,3.432),.79)
roof(m,4.832,4.267,1.945,2.233)
turn(m,[(6.553,2.018),(7.025,2.031),(7.266,2.343)],'brass')
turn(m,[(7.21,1.964),(9.591,1.964)],'glass',20)
for t in angles(20):
 x=2*cos(t);y=2*sin(t)
 m.beam((x,y,7.19),(x,y,9.786),.086,'iron',.118,7)
 for z in [7.28,8.48,9.47]:m.beam((x,y,z),(x,y,z+.144),.133,'gold')
for z in [7.589,8.031,8.854,9.419,9.671]:
 turn(m,[(z,2.076),(z+.091,2.076)],'wood')
roof(m,9.734,2.981,.158,3.666)
turn(m,[(13.233,.212),(13.567,.332),(13.882,.134),(15.575,.035)],'gold')
m.gem((0,0,14.373),(.247,.247,.58),'ice')
for j in range(12):
 a,b=j/12,(j+1)/12
 m.loft([[(t*2.88,sin(t*8)*.274+y,14.76+.18*sin(t*4.29)+h)for y,h in [(0,.453*(1-t)),(.025,.453*(1-t)),(.025,-.36*(1-t)),(0,-.36*(1-t))]]for t in [a,b]],'wine' if j%3 else 'gold')
done(m)
m=Model('Salines',architecture)
# Ossature de la guilde des pêcheurs. Les casiers rayonnent depuis la devanture.
for x in [-2.64,-1.69,1.69,2.64]:
 for y in [0,-2.27]:
  m.box((x,y,1.694),(.173,.186,3.38),'bark')
  for z in [.194,.361,2.41,3.06]:
   m.box((x,y,z),(.202,.208,.105),'brass')
  s=(1 if x<0 else -1)
  m.beam((x,y,2.18),(x+.659*s,y,3.25),.082,'oak',n=6)
for i in range(31):
 for z in [.461,2.811]:m.box((-.172*15+i*.172,.018,z),(.166,.079,.871),'wood' if i%2 else 'oak')
 m.box((-.172*15+i*.172,-2.27,1.481),(.166,.1,3.134),'bark')
for z in [.062,.845,2.429,3.189]:
 m.box((0,.091,z),(5.734,.139,.124),'bark')
for y in [0,-2.266]:
 m.box((0,y,3.339),(5.738,.217,.227),'wood')
 for s in [-1,1]:
  m.beam((2.808*s,y,3.302),(0,y,4.407),.155,'bark',n=5)
 for j in range(13):
  z=3.38+j*.079;w=5.414-j*.42;m.box((0,y,z),(w,.12,.074),'wood')
for x in [-2.653,2.653]:
 for j in range(16):
  m.box((x,-.15*j,1.61),(.121,.143,3.092),'wood' if j%3 else 'bark')
for b in [-1,1]:
 for j in range(11):
  for i in range(14):
   x0=j*.268*b;x1=x0+.339*b;y=-2.785+i*.263
   m.loft([[(x,y+w,4.474-.413*abs(x)+z)for z,w in [(.0,.0),(.0,.259),(.062,.259),(.073,0)]] for x in [x0,x1]],pick(['old','navy','roof']))
for j in range(19):
 x=(j-9)*.281;h=2.792+.174*sin(j*.313)
 m.loft([[(x+dx,y,z+w)for dx,w in [(-.139,0),(.139,0),(.139,.033),(-.139,.033)]]for y,z in [(.132,h+.292),(.742,h+.019),(1.043,h-.13),(1.072,h-.527)]],'sea' if j%4 else 'sand')
m.box((0,.125,.957),(5.656,.736,.153),'oak')
for x in [-1.77,0,1.77]:lamp(m,x,.592,1.961,.813)
for i in range(9):
 x=U(-2.226,2.214)
 m.box((x,-1.49,U(.3,.913)),(.738,.651,1.),pick(['bark','plank','wood']))
for x in [-1.22,1.27]:
 for t in angles(10):
  m.beam((x+.335*cos(t),.086+.254*sin(t),1.035),(x+.341*cos(t),.086+.237*sin(t),1.349),.028,'brass',n=5)
 for j in range(5):
  h=1.054+j*.064;path=[(x+.331*cos(t),.086+.248*sin(t),h) for t in angles(20)+[tau]]
  rib(m,path,.024,'rope')
 for i in range(9):
  m.egg((x+U(-.233,.233),U(-.101,.284),U(1.235,1.391)),(.11,.069,.061),pick(['leaf','red','flame']),7,4)
done(m)
save_blend('VigieDeLaRade')

