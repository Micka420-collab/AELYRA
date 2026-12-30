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
def point(t,r,z):return Vector((r*cos(t),r*sin(t),z))
def tile_arc(a,b,t,h,scale):return (a+cos(t)*scale,b,h+sin(t)*scale)
def arch(x,y,h,r,mat):
 m.tube([p(*tile_arc(x,y,t*pi/20,h,r))for t in range(21)],[.066]*21,mat,7)
 for s in [-1,1]:rod((x+s*r,y,h),(x+s*r,y,h-1.534),.057,mat)
def symbole(kind,x,y,z,r):
 # croissant, brasier ou branche de sauge
 if kind==0:
  for i in range(23):
   t=1.054+i*.183
   a=sin(pi*i/23)
   rod((x+cos(t)*r*.646,y,z+sin(t)*r*.646),(x+cos(t+.183)*r*.646,y,z+sin(t+.183)*r*.646),r*(.043+.209*a),'sun',r*(.04+.219*sin(pi*(i+1)/23)))
  m.gem(p(x+r*.34,y,z+r*.034),(r*.134,.081,r*.29),'ghost')
 elif kind==1:
  m.prism([(X+x+r*u,78.017+z+r*v) for u,v in [(-.633,.277),(-.324,.152),(-.194,.84),(.17,.398),(.288,.082),(.534,.434),(.622,-.224),(.271,-.614),(-.16,-.681),(-.537,-.394)]],Y+y,.075,'warm')
  m.gem(p(x,y-.05,z-.21*r),(.312*r,.059,.418*r),'sun')
 elif kind==2:
  m.sun(*p(x,y,z),r*.78)
 else:
  rod((x-r*.411,y,z-r*.725),(x+.37*r,y,z+.661*r),r*.061,'gold',r*.024)
  for sign in (-1,1):
   for j in range(3):
    off=.31*j-.48
    c=p(x+r*off*.55,y,z+r*off)
    m.tube([c,c+point(0,sign*.285*r,.182*r),c+point(0,sign*.49*r,.36*r)],[.013,.115*r,.004],'spring' if sign==1 else 'jade',8)
def arm(j,x,y,z):
 r=.507 if j!=2 else .61
 b(x,y+.011,z+.871,1.52,.118,.123,'iron')
 b(x-.619,y+.381,z+.567,.126,.783,.159,'wood')
 b(x-.615,y+.22,z+.87,.134,.512,.127,'brass')
 rod((x-.617,y,z+.54),(x-.03,y,z+.855),.041,'iron')
 m.gem(p(x+.755,y,z+.871),(.146,.093,.091),'gold')
 for s in (-1,1):
  for i in range(4):
   phi=pi*i/2
   a=x+s*.245
   ring(a,y,z+.796-i*.086,.056,.014,'brass',False,9)
 disc(x,y,z,r,.123,'oak')
 disc(x,y-.074,z,r-.039,.062,'deep' if j!=1 else 'wine')
 ring(x,y-.104,z,r-.022,.04,'brass')
 ring(x,y-.119,z,r-.099,.009,'gold')
 for t in angles(12):m.egg(p(x+(r-.064)*cos(t),y-.122,z+(r-.064)*sin(t)),(.019,.011,.019),'gold',6,3)
 symbole(j,x,y-.146,z,r*.864)
def auvent(x,y,z,w,k):
 n=11
 for i in range(n):
  a=x-w/2+w*i/n
  def plo(Y,g):return [p(a+v,Y,z+g+h) for v,h in [(0,0),(w/n,.0),(w/n,-.037),(.0,-.037)]]
  col='ivory' if i%2 else k
  m.loft([plo(y,0),plo(y-.585,-.317),plo(y-1.225,-.478),plo(y-1.632,-.463)],col)
  xx=a+w/n*.5
  outline=[(X+xx+w/(n*2)*cos(q*pi/10),78.017+z-.578-.152*sin(q*pi/10))for q in range(11)]
  m.prism(outline+[(X+a,78.017+z-.442),(X+a+w/n,78.017+z-.442)],Y+y-1.637,.043,col)
  m.gem(p(xx,y-1.667,z-.727),(.029,.032,.073),'brass')
 for s in (-1,1):
  a=x+s*w*.5
  rod((a,y,z-1.418),(a,y-1.593,z-.47),.049,'oak')
  rod((a,y,z-1.024),(a,y-.728,z-.926),.033,'iron')
 rod((x-w*.5-.093,y-1.626,z-.474),(x+w*.5+.093,y-1.626,z-.474),.039,'gold')
def fan_window(x,y,h,k):
 disc(x,y,h,.486,.057,'bark')
 b(x,y,h-.764,1,.081,1.528,'bark')
 for j in range(5):
  a=(j-2)*.173;z=h+sqrt(.469**2-a*a)
  b(x+a,y-.068,(z+h-1.449)*.5,.148,.053,z-h+1.449,'glass' if j==2 else 'sand' if j%2 else k)
 arch(x,y-.124,h,.528,'wood')
 for a in range(4):b(x,y-.132,h-a*.39,1.04,.061,.043,'brass')
 b(x,y-.136,h-1.522,1.37,.357,.113,'oak')
def banc(x,y):
 for i in range(6):b(x,y-.286+.114*i,.542,2.184,.102,.056,'oak' if i%2 else 'wood')
 for s in (-1,1):
  for t in (-1,1):b(x+s*.88,y+t*.22,.287,.122,.128,.541,'bark')
  b(x+.941*s,y+.246,.704,.097,.097,1.376,'bark')
  for h in (.766,1.003,1.24):
   b(x,y+.24,h,2.089,.082,.206,'wood')
   disc(x+s*.929,y+.187,h,.031,.029,'gold')
  b(x+.974*s,y,.83,.143,.689,.077,'oak')
  rod((x+.976*s,y+.122,.527),(x+.977*s,y-.263,.821),.045,'brass')
m=Model('Annexes',architecture)
for j,(X,Y,W,D,H,K) in enumerate(rows):
 # Partis pris de façades, perrons et motifs des quatre métiers
 r=1.36 if j==2 else 1.14
 half=W*.5
 e=half+1.057;rise=3.781+(W-9)*.239
 arch(0,-.593,2.576,r+.132,'brass')
 for i in range(19):
  a=pi*(i+.5)/19
  v=(r+.159)*cos(a);h=2.576+(r+.159)*sin(a)
  disc(v,-.606,h,.058,.068,'gold' if i%3 else 'iron')
 for sign in (-1,1):
  x=sign*(r+half)/2
  for h in (.221,.393,3.664,3.817):
   b(x,-.332,h,half-r-.12,.155,.091 if h>.35 else .223,'rock' if h<.35 else 'wood')
  for h in [1.046,2.284]:
   b(sign*(r+.167),-.549,h,.389,.137,.134,'pale')
   b(sign*(r+.167),-.592,h+.081,.427,.105,.035,'brass')
  for i in range(7):
   v=sign*(r+.361+(half-r-.736)*i/6)
   b(v,-.503,3.561,.152,.39,.163,'wood')
   disc(v,-.71,3.561,.038,.03,'brass')
  for i in range(6):
   q=(i+1)/8
   v=sign*(1-q)*e
   h=3.973+H+rise*q+.215*cos(pi*q*1.428)
   disc(v,-1.587,h,.069,.094,'brass')
  # Doucine, sculptée sur chaque extrémité des poutres
  for h in [4.354,3.973+H-.342]:
   x=sign*(half+.173)
   for i in range(3):b(x,-.79,h+.077*i,.331-i*.044,.236,.065,'brass' if i==1 else 'wood')
  # Descentes d'eaux pluviales, colliers, coude en cuivre
  x=(half+.277)*sign
  m.tube([p(x+sign*.566,-.431,4+H),p(x+sign*.518,-.431,3.654+H),p(x,-.434,3.447+H),p(x,-.434,.525),p(x,-.751,.282)],[.144,.105,.093,.093,.128],'copper',10)
  for h in (.889,2.571,4.168,6.072):rod((x,-.431,h),(x,-.431,h+.129),.12,'iron',n=10)
  if j==1 or (j==3 and sign>0):auvent(sign*(r+half)/2,-.75,3.588,2.874,K)
  if j==2:
   pot(sign*2.881,-.991,.036,.389,'sea',True)
   ring(sign*2.57,-1.04,3.038,.293,.051,'gold')
  if j==0:
   pot(sign*2.306,-1.082,.04,.47,'navy',True)
   for i in range(3):
    # Petite fenêtre en ogive sur le pignon
    if i==0:fan_window(sign*1.719,-.829,H+5.834,'navy')
  if j==3:
   pot(sign*1.859,-1.069,.029,.297,'hide',False)
   pot(sign*2.333,-.941,.044,.367,'teal',False)
  if j==1:pot(sign*1.84,-1.024,.027,.337,'hide',False)
  if j!=2:
   for i in range(7):
    a=pi*(i+1)/8
    b(sign*(half-.293),-.549,1.285+i*.259,.334,.291,.208,'bark')
  # Flanquer les murs latéraux de poteaux et de demi-fermes
  for i in range(4):
   y=1.075+i*(D-1.862)/3
   b(sign*(half+.216),y,1.936,.222,.227,3.791,'oak')
   b(sign*(half+.397),y,4+H*.5,.221,.245,H,'bark')
   rod((sign*(half+.369),y-.065,4.149),(sign*(half+.369),y-1.465,5.67),.081,'wood')
 for h in [3.846,4.381,3.973+H-.273]:
  for s in [-1,1]:
   b(s*half*.657,-.831,h,half*.725,.151,.093,'bark')
 for x in [-1.731,1.731]:
  m.tube([p(x,-.611,3.102),p(x,-.941,3.423),p(x,-1.5,3.458),p(x,-1.738,3.716),p(x,-1.52,3.837)],[.056]*5,'brass',8)
 arm(j,-half+1.331,-1.076,2.696)
 # Couvertine et envol d'une girouette
 z=3.973+H+rise+.689
 rod((0,-1.566,z),(0,-1.566,z+1.148),.041,'iron',n=7)
 rod((-.633,-1.566,z+.723),(.684,-1.566,z+.723),.036,'gold')
 m.prism([(X+.52,78.017+z+.542),(X+.923,78.017+z+.73),(X+.52,78.017+z+.921)],Y-1.566,.051,'brass')
 for a in (-.611,-.458,-.305):
  for h in (-.152,.152):rod((a,-1.566,z+.723),(a-.16,-1.566,z+.723+h),.033,'brass')
 if j==1:banc(3.043,-1.566)
 if j==3:banc(-3.39,-1.668)
done(m,.004)
save_blend('Facades')
