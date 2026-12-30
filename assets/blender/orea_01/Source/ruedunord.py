# Oréa, rue des Marées | les modules ont l'origine sur le seuil.
random.seed(317)
def bx(x,y,z,w,d,h,k,a=0):m.box((x,y,z),(w,d,h),k,a)
def rod(a,b,r,k,s=None,n=8):m.beam(a,b,r,k,s,n)
def arch(x,y,h,r,d,b,k):
 for i in range(15):
  m.loft([[(x+rr*cos(t),y+v,h+rr*sin(t)) for rr,v in [(r,-d),(r,d),(r+b,d),(r+b,-d)]]for t in [pi*(i+.017)/15,pi*(i+.983)/15]],k if i%4 else 'limestone')
def disc(x,y,z,r,d,k,n=24):rod((x,y-d/2,z),(x,y+d/2,z),r,k,n=n)
def lantern(x,y,z,s=1):
 for h,r,t,v,k in [(-.39,.06,.19,.139,'iron'),(-.26,.2,.24,.046,'brass'),(-.218,.169,.209,.391,'glass'),(.18,.245,.238,.059,'gold'),(.237,.276,.061,.17,'iron')]:
  rod((x,y,z+h*s),(x,y,z+(h+v)*s),s*r,k,s*t,6)
 for a in angles(6):
  rod((x+.167*s*cos(a),y+.167*s*sin(a),z-.212*s),(x+.212*s*cos(a),y+.216*s*sin(a),z+.21*s),.015*s,'iron',n=5)
 rod((x,y,z+.407*s),(x,y,z+.672*s),.023*s,'iron')
 rod((x,y-.089,z+.657*s),(x,y+.641*s,z+.657*s),.049*s,'iron')
 rod((x,y+.423*s,z+.476*s),(x,y+.1*s,z+.65*s),.029*s,'brass')
def flowerbox(x,y,z,w):
 for i in range(3):bx(x,y,z+.085*i,w,.399,.075,'wood' if i!=1 else 'oak')
 for s in (-1,1):
  bx(x+s*w*.401,y,z+.069,.082,.438,.31,'iron')
  rod((x+s*w*.38,y+.369,z-.318),(x+s*w*.38,y-.081,z-.05),.038,'brass')
 for i in range(int(13*w)):
  X=x+U(-w*.479,w*.479);Y=y+U(-.175,.161);Z=z+.182
  for j in range(6):
   a=U(0,tau);r=U(.12,.25)
   m.leaf((X,Y,Z),(X+r*cos(a),Y+r*sin(a),Z+U(-.16,.33)),U(.033,.087),pick(['sage','moss','leaf','spring']))
  if i%2==0:
   a=U(.117,.357);k=pick(['rose','daisy','petal','flower','lav'])
   for t in angles(5):m.egg((X+.054*cos(t),Y+.054*sin(t),Z+a),(.044,.045,.043),k,5,3)
   m.egg((X,Y,Z+a+.021),(.034,.034,.038),'flower',6,3)
def window(x,y,z,r,h,shutters=True,flowers=True):
 # Panneaux en losanges et arc de décharge.
 bx(x,y,z+h/2,r*2,.124,h,'bark')
 disc(x,y,z+h,r,.127,'bark')
 for j in range(7):
  u=(j-3)*r*.261;up=h+sqrt((r*.957)**2-u*u)
  bx(x+u,y-.079,z+up/2,r*.233,.061,up-.05,pick(['rope','sand','glass','glass'])if j%2 else 'sand')
 for j in range(5):bx(x,y-.139,z+.05+(h-.093)*j/4,r*2,.076,.039,'iron')
 for s in [-1,1]:
  bx(x+r*s,y-.11,z+h*.5,.135,.211,h+.079,'wood')
  bx(x+r*.485*s,y-.167,z+h*.5,.053,.079,h,'bark')
  if shutters:
   xx=x+r*1.52*s
   for j in range(4):bx(xx+(j-1.5)*.212*r,y-.037,z+h*.51,.20*r,.139,h+.054,accent)
   for j in [.15,.88]:
    bx(xx,y-.124,z+h*j,r*.948,.063,.078,'bark')
    disc(xx+.161*s,y-.169,z+h*j,.029,.035,'gold',8)
   rod((xx-.4*r,y-.132,z+.17*h),(xx+.4*r,y-.132,z+h*.86),.045,'brass',n=4)
 for t in angles(12)[:7]:rod((x,y-.157,z+h),(x+r*.984*cos(t),y-.157,z+h+r*.984*sin(t)),.026,'iron',n=5)
 bx(x,y-.177,z+h*.52,.094,.096,1.083*h,'wood')
 arch(x,y-.094,z+h,r,.159,.119,'bone')
 bx(x,y-.095,z-.087,2.4*r,.497,.176,'limestone')
 if flowers:flowerbox(x,y-.336,z-.003,2.56*r)
def roof(x,y,z,w,d,h,k,over=.72):
 e=w*.5+over;front=y-over;back=y+d+over
 m.loft([[(x-e,b,z),(x+e,b,z),(x,b,z+h)]for b in (y,y+d)],'ivory')
 for sign in (-1,1):
  def pt(u,b,wob=0):return (x+sign*e*(1-u),b,z+u*h+.215*cos(pi*u*1.428)+wob)
  m.loft([[pt(u,front),pt(u,back),pt(u,back,-.214),pt(u,front,-.214)]for u in [j/12 for j in range(13)]],'bark')
  N=int((e*e+h*h)**.5/.39)+1
  for j in range(N):
   a=j/N;c=min(1.,a+1.23/N)
   b=front
   while b<back-.01:
    length=U(.317,.569)*(.75 if b==front and j%2 else 1);last=min(back,b+length)
    h0=U(.034,.081)
    if last-b>.054:m.loft([[pt(a,Y,h0),pt(c,Y,.036),pt(c,Y,-.048),pt(a,Y,h0-.09)]for Y in (b,last-.012)],pick(k))
    b=last
  for Y in [front-.022,back+.034]:
   m.tube([pt(j/12,Y) for j in range(13)],[.18]*13,'wood',8,False)
   m.tube([pt(j/12,Y-.132,.122) for j in range(13)],[.043]*13,'gold',6)
  rod(pt(0,front,-.071),pt(0,back,-.071),.185,'bark',n=8)
  for b in [front,back]:
   m.gem(pt(0,b,.197),(.196,.204,.381),'brass')
  for j in range(1,6):
   u=j/6;Z=(h*u)*.94
   bx(x+sign*(1-u)*e,y-.096,z+Z/2,.116,.226,Z,'wood')
  rod((x+sign*(e-.32),y-.204,z),(x,y-.204,z+h-.31),.132,'bark',n=6)
  rod((x+sign*e*.49,y-.23,z),(x,y-.23,z+h*.522),.107,'wood',n=6)
  rod((x+sign*e*.657,front,z-.228),(x+sign*e*.463,front,z+.929),.105,'oak',n=6)
 bx(x,y-.227,z+.079,w+1,.32,.294,'wood')
 rod((x,front-.32,z+h+.047),(x,back+.319,z+h+.047),.136,'copper')
 for b in [front-.17,back+.16]:
  rod((x,b,z+h-.22),(x,b,z+h+.77),.065,'gold')
  m.gem((x,b,z+h+.778),(.129,.128,.362),'gold')
 disc(x,y-.31,z+h*.353,min(.851,h*.228),.23,'brass')
 disc(x,y-.443,z+h*.353,min(.722,h*.20),.073,'deep')
 m.sun(x,y-.504,z+h*.353,min(.581,h*.152))
def fireplace(x,y):
 bx(x,y,1.459,1.907,.748,2.918,'rock')
 bx(x,y-.405,.925,1.425,.129,1.573,'ink')
 for j in range(4):
  rod((x-.633,y-.7,.164+j*.093),(x+.63,y-.789,.213+j*.096),.082,'bark')
 for j in range(11):m.gem((x+U(-.514,.514),y-.738,.546),(.12,.163,U(.178,.444)),pick(['ember','flame']))
 for i in [-1,1]:bx(x+.83*i,y-.507,.94,.33,.31,1.881,'limestone')
 bx(x,y-.477,1.871,2.178,.664,.247,'oak')
def furniture(w,d,bank):
 bx(0,3.567,.11,3.678,4.413,.022,'wine' if bank else accent)
 for s in [-1,1]:
  bx(1.727*s,3.567,.13,.041,4.339,.013,'gold')
  bx(0,3.567+s*2.087,.13,3.494,.041,.013,'sun')
 bx(0,3.546,.122,1.162,1.162,.014,'brass',pi/4);bx(0,3.546,.143,.934,.934,.023,'blue',pi/4)
 fireplace(-w*.194,d-.633)
 if bank:
  for i in range(5):bx(.0,4.816,.214+i*.196,w*.732,1.08,.187,'wood' if i%2 else 'oak')
  bx(0,4.791,1.139,w*.763,1.235,.162,'bark')
  for i in range(15):bx(-4.121+i*.589,4.22,.603,.092,.079,1.039,'gold')
  for j in range(47):
   x=U(-2.486,2.49);y=U(4.291,5.22)
   rod((x,y,1.22),(x,y,U(1.235,1.455)),U(.054,.091),'gold',n=12)
  disc(2.07,d-.38,1.884,1.671,.312,'iron')
  disc(2.07,d-.556,1.884,1.549,.094,'brass')
  disc(2.07,d-.618,1.884,1.214,.093,'steel')
  for a in angles(12):disc(2.07+1.39*cos(a),d-.64,1.884+1.39*sin(a),.092,.1,'sun',8)
  m.sun(2.07,d-.704,1.884,.931)
 else:
  bx(w*.292,d-1.98,.379,2.063,2.617,.56,'wood')
  bx(w*.292,d-1.98,.713,2.021,2.567,.275,'bone')
  bx(w*.292,d-2.329,.869,2.08,1.873,.186,accent)
  for i in [-1,1]:
   m.egg((w*.292+i*.516,d-1.119,.947),(.44,.286,.123),'ivory',10,5)
   for j in [-1,1]:
    bx(w*.292+1.06*i,d-1.98+1.319*j,.631,.13,.125,1.076,'oak')
    m.egg((w*.292+1.06*i,d-1.98+1.319*j,1.203),(.105,)*3,'brass')
  cx=-w*.286
  bx(cx,3,1.02,1.7,1.093,.172,'oak')
  for s in [-1,1]:
   for t in [-1,1]:bx(cx+s*.69,3+t*.425,.583,.139,.129,.967,'wood')
  for i in range(5):
   rod((cx+U(-.65,.65),3+U(-.39,.39),1.121),(cx,3,1.244),.064,'gold',.073)
  bx(w*.412,2.687,.709,.55,2.328,1.378,'bark')
  for i in range(3):
   for j in range(14):bx(w*.412-.27,1.726+j*.144,.333+i*.394,.26,.13,U(.22,.351),pick(['red','blue','oak','jade','brass']))
def build(n,w,d,z,k,paint,bank=False,tower=False):
 global m,accent
 accent=paint;m=Model(n,architecture)
 half=w/2;r=1.36 if bank else 1.14;h=2.576
 for i in range(22):bx(0,(i+.5)*d/22,.021,w,d/22-.009,.138,pick(['plank','plank2','wood']))
 for s in (-1,1):
  bx(s*half,d/2,1.958,.4,d,3.916,'limestone')
  bx(s*(r+half)/2,0,1.958,half-r,.394,3.916,'limestone')
  for j in range(10):
   start=r
   while start<half-.06:
    lim=min(half,start+U(.58,1.144))
    bx(s*(lim+start)/2,-.186,.205+j*.383,max(.031,lim-start-.022),U(.146,.241),.359,pick(['limestone','sand','limestone','bone']))
    start=lim
  for i in range(9):bx(s*half,0,.225+i*.432,.693 if i%2 else .461,.466 if i%2 else .699,.406,'pale' if i<2 else 'bone')
  for i in range(6):bx(s*(r+.166),-.232,.222+i*.431,.332,.544,.409,'bone')
  window(s*(r+half)/2,-.303,1.063,.598,1.363,True,True)
  lantern(s*(r+.603),-.924,2.429,.906)
  for b in [.62,d-.46]:
   bx(s*half,b,1.965,.324,.34,3.93,'bark')
  for x in [r+.317,half-.177]:
   rod((s*x,-.23,2.889),(s*x,-.979,3.978),.126,'wood',n=6)
 bx(0,d,1.953,w,.403,3.925,'limestone')
 bx(0,d/2,3.998,w+.874,d+1.235,.286,'bark')
 for i in range(-4,5):bx(w*i/9,d/2,3.75,.181,d+.486,.247,'wood')
 for j in range(10):
  x=-half+.25+j*(w-.5)/9;bx(x,-.488,3.870,.216,1.17,.239,'oak')
  disc(x,-1.082,3.87,.047,.021,'gold',7)
 arch(0,-.253,h,r,.272,.319,'bone')
 for i in range(17):
  x=r*(2*(i+.5)/17-1);t=h+sqrt(max(0,r*r-x*x))
  if t<3.96:bx(x,0,(3.97+t)/2,r*2/17,.327,3.97-t,'wood')
 bx(0,-.52,.032,2*r+.71,1,.141,'limestone')
 bx(0,-.971,.012,2*r+.93,.254,.111,'pale')
 t=3.973;z0=t+z
 bx(0,d/2,t+z/2,w+.556,d+1.18,z,'ivory' if not bank else 'bone')
 for s in [-1,1]:
  for x in [.235*w,half+.24]:bx(s*x,-.689,t+z/2,.215,.242,z,'bark')
  for Y in [-.51,d+.51]:bx(s*(half+.314),Y,t+z/2,.235,.252,z+.13,'wood')
  for i in [0,1]:
   rod((s*(half+.386),-.546,t+.286+i*(z-.5)),(s*(half+.386),d+.546,t+z-.214-i*(z-.5)),.137,'wood',n=5)
  for h1 in [.241,z-.184]:bx(s*(half+.36),d/2,t+h1,.248,d+1.85,.194,'wood')
  rod((s*half,-.709,t+.269),(s*(half-1.226),-.709,t+z-1.076),.123,'oak',n=5)
  window(s*w*.329,-.739,t+.781,.607,1.41,False,True)
 for zz in [t+.138,t+z-.126]:bx(0,-.713,zz,w+1.04,.291,.252,'wood')
 window(0,-.746,t+.553,.948,1.742,True,False)
 # Balcon à consoles.
 bx(0,-1.318,t+.115,4.238,1.548,.232,'wood')
 for j in (-1,1):
  bx(1.99*j,-1.412,t+.98,.144,1.533,.139,'oak')
  for x in [1.961,1.268]:
   rod((j*x,-.283,t-.862),(j*x,-2.015,t+.058),.107,'wood',n=6)
 for j in range(15):
  x=-1.978+.282*j
  rod((x,-2.027,t+.173),(x,-2.027,t+1.047),.055,'wood',.049,7)
  m.egg((x,-2.027,t+.53),(.078,.08,.139),'brass',7,4)
 bx(0,-2.027,t+1.102,4.227,.203,.151,'oak')
 for s in [-1,1]:
  m.gem((s*1.971,-2.036,t+1.234),(.094,.094,.211),'gold')
  flowerbox(s*1.15,-2.212,t+.782,1.33)
 m.prism([(-.51,t+1.08),(.51,t+1.08),(.51,t-.143),(0,t-.624),(-.51,t-.143)],-2.177,.043,accent)
 m.sun(0,-2.212,t+.516,.424)
 roof(0,-.523,z0,w+.34,d+1.07,3.781+(w-9)*.239,k,.887)
 X=w*.295
 bx(X,d*.64,z0+1.645,.91,1.181,6.607,'limestone')
 for i in range(8):bx(X,d*.64,z0+3.033+i*.267,.968,1.242,.253,'plank2' if i%2 else 'rock')
 for i in [0,1]:bx(X,d*.64,z0+5.057+i*.28,1.263,1.443,.167,'bone')
 if tower:
  X=-half+.62;Y=d*.501;Z=z0+2.113
  for h1,r1,h2,material in [(3.07,1.922,Z-3.07,'bone'),(Z-.38,2.09,.35,'wood'),(Z-.648,2.004,.137,'brass')]:
   rod((X,Y,h1),(X,Y,h1+h2),r1,material,n=12)
  for i in range(12):
   t1=Z+i*.368;r1=2.36*(1-i/12)**1.331
   rod((X,Y,t1),(X,Y,t1+.453),r1,k[i%len(k)],max(.051,r1-.319),12)
  rod((X,Y,Z+4.028),(X,Y,Z+5.683),.065,'gold')
  m.gem((X,Y,Z+5.07),(.198,.19,.383),'gold')
  for a in angles(12):
   bx(X+1.867*cos(a),Y+1.867*sin(a),Z-1.792,.144,.492,1.405,'glass' if bank else 'navy',a)
 if bank:
  bx(0,-2.338,3.356,3.227,.14,.586,'deep')
  for q in (-1,1):bx(0,-2.386,3.356+.281*q,3.371,.17,.061,'gold')
 for s in [-1,1]:lantern(s*(half-.528),d-.572,2.397,.874)
 furniture(w,d,bank)
 done(m,.009)
for row in [('MaisonBrume',10.632,8.107,3.647,['navy','roof','roof','shingle'],'blue',False,True),('MaisonBraise',9.077,7.535,3.324,['hide','copper','hide','fur'],'wine',False,False),('BanqueDesMarees',13.052,8.728,4.127,['sea','pine','sea','teal'],'deep',True,True),('MaisonSauge',9.648,7.628,3.702,['roof','navy','roof','navy'],'sea',False,False)]:
 build(*row)
m=Model('PorteDesMarees',architecture)
for i in range(12):
 x=(i+.5)*2.247/12;h=2.421+sqrt(max(0,1.119**2-(x-1.12)**2))
 bx(x,0,.12+h/2,.18,.174,h,'wood' if i%2 else 'plank2')
for z in [.41,1.825,2.48]:
 bx(1.122,-.106,z,2.26,.063,.118,'iron')
 for i in range(9):disc(.089+i*.25,-.153,z,.027,.039,'gold',7)
disc(1.924,-.157,1.224,.134,.078,'brass')
disc(1.924,-.238,1.224,.066,.136,'gold')
disc(1.128,-.127,2.88,.401,.067,'deep');m.sun(1.128,-.177,2.88,.357)
done(m,.012)
save_blend('RueDesMarees')
