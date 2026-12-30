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
def arc(x,y,z,r,thick,d,k,N=21):
 for i in range(N):
  m.loft([[(x+v*cos(t),y+w,z+v*sin(t)) for v,w in [(r,-d),(r,d),(r+thick,d),(r+thick,-d)]]for t in [pi*(i+.022)/N,pi*(i+.978)/N]],k if i%4 or k=='brass' else 'sand')
def wall(x,y,z,W,H,side=0):
 # assises avec joints et pierres d'angle
 cnt=round(H/.563)
 for j in range(cnt):
  i=x-W*.5
  while i<x+W*.5-.05:
   a=min(i+U(.866,1.773),x+W*.5)
   if x+W*.5-a<.317:a=x+W*.5
   b((i+a)*.5,y,z+(j+.5)*H/cnt,a-i-.026,U(.18,.358),H/cnt-.027,pick(['limestone','sand','pale','limestone','limestone','pale']))
   i=a
def merlon(x,y,z):
 for dz,w,h,k in [(0,1.67,.262,'sand'),(.272,1.483,1.286,'limestone'),(1.572,1.624,.133,'brass'),(1.742,1.84,.243,'pale')]:b(x,y,z+dz+h/2,w,1.717,h,k)
 b(x,y-.898,z+1,.18,.046,.836,'bark')
def grandLamp(x,y,z,f=1):
 for a,r,t,v,k in [(0,.432,.367,.411,'rock'),(.432,.316,.242,1.016,'iron'),(1.41,.349,.42,.182,'brass'),(1.6,.337,.426,.812,'glass'),(2.42,.497,.496,.097,'gold'),(2.531,.556,.096,.514,'navy')]:
  rod((x,y,z+a*f),(x,y,z+(a+v)*f),r*f,k,t*f,8)
 for t in angles(8):
  rod((x+.339*cos(t)*f,y+.339*sin(t)*f,z+1.591*f),(x+.427*cos(t)*f,y+.427*sin(t)*f,z+2.449*f),.034*f,'iron',n=5)
 m.gem(p(x,y,z+3.082*f),(.119*f,.119*f,.266*f),'gold')
def arcade(x,y,z,phi,r,h):
 def pt(a,d,t):return (x+a*cos(phi)-d*sin(phi),y+a*sin(phi)+d*cos(phi),z+t)
 for k,w,dis in [('brass',1.112,.036),('navy',1,.129)]:
  m.box(pt(0,-dis,h*.5),(r*w*2,.18,h),k,phi)
  rod(pt(0,-dis-.074,h),pt(0,-dis+.074,h),r*w,k,n=24)
 for i in range(5):
  a=(i-2)*r*.375
  top=h+sqrt(.91*r*r-a*a)
  m.box(pt(a,-.234,.29+(top-.37)*.5),(.287*r,.099,top-.37),'glass' if i%3==0 else 'teal',phi)
 for i in range(3):m.box(pt(0,-.254,h*(i+1)/3),(2*r,.159,.093),'brass',phi)
 m.box(pt(0,-.275,0),(2.786*r,.728,.302),'pale',phi)
 m.tube([pt(cos(t*pi/16)*r*1.04,-.328,h+r*1.04*sin(t*pi/16))for t in range(17)],[.104]*17,'gold',7)
 for s in [-1,1]:
  rod(pt(s*r*1.051,-.321,0),pt(s*r*1.051,-.321,h),.127,'limestone')
  m.box(pt(s*r*1.051,-.321,h),(.426,.411,.262),'brass',phi)
def ronde(x,y,r,z,h):
 for level,off,k,d in [(z+.63,.09,'rock',.745),(z+1.623,.105,'pale',.232),(z+h*.367,.024,'brass',.122),(z+h*.696,.166,'limestone',.476),(z+h*.71,.172,'brass',.233),(z+h-.993,.132,'rock',.37),(z+h-.656,.115,'pale',.343),(z+h+.067,.185,'gold',.166)]:
  rod((x,y,level),(x,y,level+d),r*(1.+off),k,n=8)
 for i,t in enumerate(angles(8)):
  arcade(x+cos(t)*(r*.925+.12),y+sin(t)*(r*.925+.12),z+h*.763,t+pi/2,r*.193,h*.117)
  a=t+pi/8
  rod((x+r*cos(a),y+r*sin(a),z+.312),(x+r*cos(a),y+r*sin(a),z+h-.813),.263,'limestone',.219,8)
  for j in range(8):
   if j%2==0:
    m.box((x+cos(a)*(r+.143),y+sin(a)*(r+.143),z+2.125+2.16*j),(.47,.67,1.211),'sand',a)
  if i%2==1:arcade(x+cos(t)*(r*.925+.074),y+sin(t)*(r*.925+.074),z+h*.467,t+pi/2,r*.146,h*.112)
  for b0 in [.071,.226,.389,.581,.713,.916]:
   a=t+b0*pi*.25
   rod((x+(r-.346)*cos(a),y+(r-.346)*sin(a),z+h-1.756),(x+r*1.163*cos(a),y+r*1.163*sin(a),z+h-.425),.12,'wood',.174,5)
 # ardoises chevauchantes, redents et flèche torsadée
 for j in range(17):
  q=j/17
  R=r*(1.304-.072*j)+.034
  pts=[[(x+(R+delta)*cos(t+pi/8),y+(R+delta)*sin(t+pi/8),z+h+1.65*r*q+dh)for t in angles(8)]for delta,dh in [(0,0),(-r*.086,r*.11)]]
  m.loft(pts,['roof','navy','roof','shingle'] if j%3 else ['navy','roof','shingle','roof'])
 for t in angles(8):
  a=t+pi/8
  rod((x+r*1.312*cos(a),y+r*1.312*sin(a),z+h),(x+.135*cos(a),y+.135*sin(a),z+h+r*1.698),.081,'copper')
 top=z+h+r*1.648
 rod((x,y,top-.536),(x,y,top+2.877),.167,'brass',.043)
 m.gem(p(x,y,top+.572),(.351,.351,.538),'gold',9)
 m.prism([(x,top+2.732),(x+3.023,top+2.323),(x+2.264,top+1.936),(x+2.631,top+1.56),(x,top+1.799)],y,.025,'red')
m=Model('ToursDuSoleil',architecture)
for x,y,h,r in [(17,-13,27,5),(21,26,34,6),(72,25,30,6),(79,-12,25,5),(35,4,36,5)]:ronde(x,y,r,83,h)
# Beffroi, cadrans et cloche
for i,t in enumerate(angles(4)):
 for a in [-4.06,4.06]:
  x=58+cos(t)*7.08+sin(t)*a;y=3+sin(t)*7.08-cos(t)*a
  for z in [97.356,106.891]:arcade(x,y,z,t+pi/2,1.083,4.187)
 for sign in (-1,1):
  x=58+cos(t)*6.871+sin(t)*6.712*sign;y=3+sin(t)*6.871-cos(t)*6.712*sign
  b(x,y,109.12,1.038,1.038,30.224,'pale')
  for z in [100,111,122.46,135.09]:b(x,y,z,1.411,1.41,.632,'brass')
  rod((x,y,137.4),(x,y,142.58),1.341,'roof',.038,8)
for z in [103.677,112.883,122.709,135.672,137.256]:
 b(58,3,z,14.934,14.94,.376,'sand')
 b(58,3,z+.282,15.137,15.139,.19,'brass')
for r,y,k in [(4.143,-4.259,'rock'),(3.887,-4.552,'gold'),(3.643,-4.8,'deep')]:disc(58,y,117.769,r,.376,k)
for t in angles(12):
 a=58+cos(t)*3.131;z=117.769+sin(t)*3.131
 rod((a,-5.074,z),(a-.412*cos(t),-5.074,z-.412*sin(t)),.117,'sun')
for a,z in [(56.61,119.182),(60.411,119.023)]:
 rod((58,-5.185,117.769),(a,-5.185,z),.173,'gold',.064)
disc(58,-5.23,117.769,.337,.271,'gold')
arc(58,-3.18,130.23,4.553,.833,.664,'limestone')
for z,r in [(125.343,3.064),(126.03,2.911),(129.8,1.877)]:
 rod((58,3,z),(58,3,z+.223),r,'gold',n=18)
m.egg((58,3,124.611),(.752,.752,1.144),'brass')
done(m)
m=Model('PorteAstrale',architecture)
# Porte double, plaques forgées, relief du tympan et piliers sculptés
for s in (-1,1):
 wall(51+s*8.288,-24.049,83.166,5.357,14.749)
 for i in range(15):
  x=(i+.5)*.242
  top=91+sqrt(max(0,3.741**2-x*x));h=top-83.166
  b(51+s*(x+.013),-24.395,83.166+h*.5,.229,.291,h,pick(['bark','wood','wood']))
 for j in range(4):
  z=84.15+j*2.186
  b(51+s*1.922,-24.598,z,3.596,.145,.318,'iron')
  for i in range(9):disc(51+s*(.263+.393*i),-24.695,z,.067,.088,'gold')
  for v in [-1,1]:rod((51+s*1.43,-24.739,z),(51+s*.784,-24.739,z+v*.419),.091,'brass',.035)
 for x in [.12,3.51]:b(51+s*x,-24.603,87.106,.151,.208,7.817,'brass')
 ring(51+s*.72,-24.976,86.456,.393,.061,'gold')
 disc(51+s*.72,-24.789,86.817,.286,.37,'brass')
 for i in range(16):
  b(51+s*4.83,-24.464,83.691+.754*i,1.71-i*.017,.842,.725,pick(['limestone','pale','sand']))
 for i in range(5):
  x=51+s*(3.816+i*.371)
  rod((x,-24.884,83.248),(x,-24.884,91.06),.157,'pale' if i%2 else 'sand',.142,10)
  for z in [83.46,84.012,90.68,91.01]:rod((x,-24.884,z),(x,-24.884,z+.194),.247,'brass' if z in [84.012,90.68] else 'rock')
 for x in [51+s*7.954]:
  for v in (-1,1):
   b(x+v*1.787,-24.639,92,.118,.123,10,'gold')
   rod((x+v*1.812,-24.637,87),(x,-24.637,85.52),.073,'gold')
  b(x,-24.641,96.722,3.736,.119,.201,'gold')
  for j in range(7):disc(x-1.53+.509*j,-24.727,96.695,.071,.075,'brass')
 for x in [51+s*10.486]:
  b(x,-24.44,90.728,1.057,1.028,15.218,'limestone')
  for z in [83.7,85.6,91.07,96.067,97.72]:b(x,-24.56,z,1.291,1.31,.45,'sand')
  grandLamp(x,-24.566,97.984,1.347)
 # Crénelage, balustrades, arcades de guet
 for j in range(4):
  x=51+s*(13.118+j*3.788)
  arcade(x,-18.151,86.221,0,1.079,3.021)
 for j in range(5):
  y=-34.123+j*2.382
  z=78.044+((y+35)/11)*5.15
  b(51+s*8.711,y,z+.666,.928,.928,1.379,'limestone')
  b(51+s*8.711,y,z+1.391,1.075,1.075,.211,'rock')
  if j%2==0:grandLamp(51+s*8.711,y,z+1.463,.734)
  if j<4:
   for h in [.213,1.22]:
    rod((51+s*8.711,y,z+h),(51+s*8.711,y+2.382,z+h+1.115),.174,'sand',n=8)
   for i in range(1,6):
    zz=z+i*.186
    rod((51+s*8.711,y+.397*i,zz+.229),(51+s*8.711,y+.397*i,zz+1.189),.067,'pale',.099,7)
 for j in range(2):grandLamp(51+s*(5.986+j*.754),-25.461,83.199,1.123-j*.188)
for r,th,y,k in [(3.713,.186,-24.812,'brass'),(3.931,.341,-24.733,'pale'),(4.281,.267,-24.78,'limestone'),(4.574,.242,-24.723,'sand'),(4.838,.462,-24.68,'pale'),(5.329,.135,-24.649,'gold')]:
 arc(51,y,91,r,th,.316,k,25)
for i in range(25):
 t=pi*(i+.5)/25
 disc(51+5.079*cos(t),-25.082,91+5.079*sin(t),.127,.146,'brass')
for i in range(7):
 t=i*pi/6
 rod((51,-24.599,91),(51+3.622*cos(t),-24.599,91+3.622*sin(t)),.076,'iron')
for r in [1.667,2.587,3.339]:arc(51,-24.633,91,r,.08,.063,'gold',17)
disc(51,-24.803,91,1.202,.202,'deep')
ring(51,-24.977,91,1.201,.066,'gold');m.sun(51,-24.998,91,1.077)
for z,w,h,k in [(97.301,21.936,.624,'sand'),(97.696,22.676,.186,'gold'),(97.99,23.12,.391,'pale')]:b(51,-24.486,z,w,1.247,h,k)
for j in range(7):merlon(51+(j-3)*2.89,-24.214,98.142)
for j in range(20):
 x=41.421+j*1.01
 rod((x,-24.469,96.561),(x,-25.234,97.609),.186,'limestone',.317,6)
done(m,.014)
save_blend('RoisDuSoleil')
