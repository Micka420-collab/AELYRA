# Oréa | ornementation, mobilier, armoiries et luminaires du quai.
random.seed(229)
rows=[(-165.2,10.32,10.632,8.107,3.647,'blue'),(-153.7,11.87,9.077,7.535,3.324,'wine'),(-139.05,9.53,13.052,8.728,4.127,'deep'),(-125.72,10.6,9.648,7.628,3.702,'sea')]
def p(x,y,z): return Vector((X+x,Y+y,78.017+z))
def b(x,y,z,w,d,h,k,a=0):m.box(p(x,y,z),(w,d,h),k,a)
def rod(a,c,r,k,r2=None,n=9):m.beam(p(*a),p(*c),r,k,r2,n)
def disc(x,y,z,r,d,k):rod((x,y-d*.5,z),(x,y+d*.5,z),r,k,n=24)
def ring(x,y,z,r,thick,k,flat=False,n=38):
 pts=[p(x+r*cos(t),y+(r*sin(t) if flat else 0),z+(0 if flat else r*sin(t))) for t in angles(n)+[tau]]
 m.tube(pts,[thick]*len(pts),k,6)
def pot(x,y,z,r,k,tall):
 m.shape([(X+x,Y+y,78.017+z+v*r,a*r,a*r) for v,a in [(0,.641),(.088,.678),(.26,.65),(.88,.962),(1.02,.977),(1.16,.862),(1.28,.926)]],k,16)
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
m=Model('Mobilier',architecture)
for j,(X,Y,W,D,H,K) in enumerate(rows):
 rampe(0,3.57,2.833,.77 if j==2 else .578)
 # Dossiers et plinthes en chêne
 for sign in (-1,1):
  for z,d,h,k in [(.197,.145,.181,'wood'),(.695,.071,.902,'bark'),(1.134,.124,.082,'oak'),(1.205,.139,.032,'brass')]:
   b(sign*(W*.5-.224),D*.5,z,d,D-.46,h,k)
  for i in range(19):
   b(sign*(W*.5-.282),.381+i*(D-.762)/18,.694,.099,.063,.831,'wood')
  for z in [1.32,3.59]:
   b(sign*(W/2-.229),D*.5,z,.197,D-.45,.161,'oak')
  b(sign*(W/2-.326),D-.308,1.955,.268,.314,3.727,'wood')
  for z in (1.35,2.976):b(sign*(W/2-.326),D-.308,z,.326,.357,.162,'brass')
  for i in range(17):
   b(sign*1.619,1.665+i*.235,.133,.125,.125,.015,'gold' if i%2 else 'red',pi*.25)
  for i in range(46):
   rod((-1.761+.078*i,3.567+2.213*sign,.122),(-1.761+.078*i,3.567+(2.267+U(0,.067))*sign,.097),.011,'rope',n=4)
 ring(0,3.548,.155,.409,.013,'gold',True)
 for t in angles(12):
  rod((.166*cos(t),3.548+.166*sin(t),.158),(.339*cos(t),3.548+.339*sin(t),.158),.041,'sun',.004,5)
 # Cheminée habillée
 xx=-W*.194
 for sign in (-1,1):
  for l in range(7):
   b(xx+.844*sign,D-1.312,.24+l*.233,.384,.156,.211,pick(['pale','limestone','sand']))
  for z in (1.568,1.693,1.775):b(xx+.844*sign,D-1.297,z,.431,.223,.074,'brass' if z==1.693 else 'limestone')
  bougie(xx+.865*sign,D-1.233,1.998,.176)
 for i in range(7):
  b(xx-.89+i*.298,D-1.054,2.731,.233,.245,1.366,'rock' if i%3==0 else 'limestone')
 b(xx,D-1.021,3.49,2.13,.442,.15,'wood')
 disc(xx,D-1.249,2.677,.614,.134,'brass');disc(xx,D-1.341,2.677,.553,.052,K)
 m.sun(*p(xx,D-1.401,2.677),.447)
 for j2 in range(11):
  rod((xx-.662+.134*j2,D-1.55,.116),(xx-.662+.134*j2,D-1.55,.529),.019,'iron')
 rod((xx-.744,D-1.55,.419),(xx+.744,D-1.55,.419),.028,'iron')
 if j==2:
  for sign in (-1,1):
   x=4.923*sign
   b(x,D-.574,1.864,2.139,.767,3.521,'wood')
   for l in range(7):
    for i in range(3):
     a=x+(i-1)*.674;z=.396+l*.465
     b(a,D-.98,z,.645,.1,.414,'iron' if (i+l)%3 else 'steel')
     b(a,D-1.04,z,.53,.071,.311,'brass')
     b(a,D-1.086,z,.461,.052,.247,'bark')
     disc(a,D-1.129,z,.047,.061,'gold')
   b(x,D-.619,3.655,2.219,.932,.11,'oak')
   for i in range(4):book(sign*3.052,4.641,1.273+.09*i,pick(['red','deep','bark']),U(-.42,.51))
   for i in range(3):bougie(sign*(3.816+i*.135),4.87,1.225,U(.133,.407))
   pot(sign*4.519,4.738,1.225,.249,'wine',False)
   for i in range(4):
    a=sign*(.558+i*1.15)
    for z in [.217,1.015]:b(a,4.154,z,1.083,.062,.054,'brass')
    disc(a,4.133,.618,.243,.047,'deep')
    m.sun(*p(a,4.077,.618),.172)
  # Grande serrure avec huit pênes radiaux
  for t in angles(8):
   a=2.07+1.135*cos(t);z=1.884+1.135*sin(t)
   rod((a,D-.802,z),(a+.419*cos(t),D-.802,z+.419*sin(t)),.059,'gold',.105,9)
   disc(a,D-.822,z,.112,.206,'iron')
   disc(a,D-.925,z,.072,.062,'brass')
  for r in (1.094,1.587):ring(2.07,D-.736,1.884,r,.044,'brass')
 else:
  xx=-W*.286
  for i in range(4):book(xx-.414,3.24,1.16+i*.092,pick(['red','deep','bark']),U(-.4,.4))
  bougie(xx+.443,3.276,1.116,.362)
  b(xx+.055,2.832,1.12,.617,.426,.014,'ivory',-.092)
  rod((xx+.414,2.658,1.132),(xx+.54,3.034,1.148),.024,'bark',.005)
  for l in range(5):b(xx+.026,2.715+l*.044,1.13,.31+U(0,.18),.007,.003,'bark',-.092)
  b(W*.292,D-.452,1.207,2.311,.242,1.101,'oak')
  for sign in [-1,1]:
   b(W*.292+sign*.997,D-.552,1.111,.189,.208,1.391,'bark')
   m.gem(p(W*.292+sign*.997,D-.552,1.963),(.126,.126,.284),'gold')
  for i in range(8):
   b(W*.292-.886+i*.251,D-3.114,.966,.123,.123,.017,'gold',pi*.25)
  for xx in [0,W*.292]:
   if xx:b(xx,D-.328,2.633,.019,.019,.019,'wood')
   else:
    b(xx,D-.364,2.645,1.254,.127,1.851,'gold')
    b(xx,D-.449,2.645,1.086,.092,1.669,K)
    m.sun(*p(xx,D-.521,2.656),.469)
done(m,.003)
save_blend('Interieurs')
