"""Oréa • Sentinelle du Ressac. PASS=sentinelle, via atelier2.py.
La ferronnerie est inspirée des nervures d'une coquille Saint-Jacques.
La ligne de flottaison du pavois reprend la découpe des ouvertures du ventail.
"""
import ast

include('reliques')
include('forge_export')

angles_courts=lambda n:[i/n for i in range(n+1)]

def filet(pts,r=.0025,metal='gold',n=5):
 m.tube(pts,[r]*len(pts),metal,n)

def rivet(p,r=.005):
 m.egg(p,(r,r,r),'gold',7,3)

def bande(x,y,z,w,d,h,k='brass',n=24):
 m.shape([(x,y,z,w-.003,d-.003),(x,y,z+.003,w,d),
          (x,y,z+h-.003,w,d),(x,y,z+h,w-.003,d-.003)],k,n)

def camail():
 # La calotte et le ventail ont deux courbures distinctes. Les oeillères et les
 # fentes d'aération sont de véritables ouvertures sur la doublure sombre.
 m.shape([(0,y,z,w,d) for z,y,w,d in [
   (1.486,.015,.077,.085),(1.524,.009,.124,.126),(1.595,.006,.136,.146),
   (1.656,0,.139,.149),(1.696,0,.135,.142),(1.734,-.004,.122,.128),
   (1.768,-.008,.097,.106),(1.792,-.012,.052,.061),(1.798,-.015,.019,.022)]],'iron',36)
 m.shape([(0,.012,z,w,d) for z,w,d in [(1.558,.133,.145),(1.634,.14,.15),(1.667,.143,.151)]],'ink',28)
 # Trois lames de nuquière imbriquées.
 for i in range(3):
  z=1.48+i*.041
  def nuque(a,t):
   return ((.155-.011*t)*cos(a),-(.177-.02*t)*sin(a),z+.069*t+.046*cos(a)**2)
  m.loft([[nuque(a*pi,t) for t in (0.,.51,1.)]+
          [tuple(Vector(nuque(a*pi,t))+Vector((-.006*cos(a*pi),.007*sin(a*pi),0))) for t in (1.,.51,0.)]
          for a in angles_courts(24)],'steel',True)
  filet([nuque(a*pi,.07) for a in angles_courts(24)],.004,'brass')
 for s in (-1,1):
  def masque(a,t):
   u=a*1.52
   r=.123+.019*t+.009*sin(t*pi)
   y=.021+(.126+.046*t)*cos(u)+.038*exp(-a*7)
   z=1.501+.072*a**2+t*(.1-.018*a**2+.023*sin(a*pi*.75))
   return (s*r*sin(u),y,z)
  def peau(a,t):
   x,y,z=masque(a,t)
   return (x*.965,y*.964,z)
  # Les bords de chaque volet d'aération se rejoignent derrière la visière.
  cuts=[(0,.15),(.19,.254),(.294,.358),(.398,.462),(.502,.572),(.612,1)]
  for lo,hi in cuts:
   m.loft([[masque(a,h) for h in (.18,.44,.74)]+[peau(a,h) for h in (.74,.44,.18)]
           for a in [lo+(hi-lo)*q for q in angles_courts(3 if hi<1 else 9)]],'steel',True)
  for lo,hi in [(0,.18),(.74,1)]:
   m.loft([[masque(q,lo),masque(q,hi),peau(q,hi),peau(q,lo)]for q in angles_courts(24)],'steel',True)
  for t,k in [(0,'brass'),(.994,'plate')]:
   filet([masque(q,t) for q in angles_courts(24)],.004,k)
  for a in [.145,.35,.55,.72,.86]:rivet(masque(a,.095),.0036)
  # Arcade décalée de 17 mm au-dessus des fentes de vue.
  def arche(q,h):
   u=q*pi*.51
   return (s*(.149-.008*h)*sin(u),(.186-.035*h)*cos(u)+.026*exp(-q*6),1.625+.029*sin(q*pi*.87)+h*(.059-.031*q))
  m.loft([[arche(q,0),arche(q,.36),arche(q,1),tuple(Vector(arche(q,1))+Vector((-.019*s,-.026,0))),tuple(Vector(arche(q,0))+Vector((-.018*s,-.029,0)))]for q in angles_courts(24)],'iron',True)
  for h,k in [(.05,'gold'),(.97,'brass')]:
   filet([arche(q,h)for q in angles_courts(24)],.004,k)
  silk(m,[(s*.014,.164,1.614),(s*.047,.159,1.627),(s*.089,.123,1.635)],[.001,.0025,.001],'ice')
  silk(m,[(s*.033,.159,1.66),(s*.031,.12,1.74),(s*.018,.047,1.793),(0,-.013,1.801)],[.004,.006,.004,.002],'gold')
  for x,r,w,k in [(.137,.042,.016,'brass'),(.151,.035,.01,'gold'),(.161,.029,.009,'iron'),(.17,.016,.005,'gold')]:
   m.beam((x*s,0,1.633),((x+w)*s,0,1.633),r,k,n=18,sm=True)
  for j in range(5):
   silk(m,[(s*.154,-.018,1.602+j*.009),(s*.164,-.058,1.616+j*.017),
           (s*.137,-.111,1.63+j*.023),(s*.111,-.164+.013*j,1.65+j*.031)],
           [.007,.014,.009,.0006],'plate' if j%2==0 else 'gold',4)
  for j in range(4):
   a=1.01+j*.57
   silk(m,[(s*w*sin(a),d*cos(a),z)for z,w,d in [(1.655,.143,.154),(1.718,.134,.142),(1.771,.095,.102),(1.801,.036,.035)]],[.003,.004,.003,.001],'plate')
 silk(m,[(0,.176,1.52),(0,.207,1.578),(0,.213,1.624),(0,.18,1.67),(0,.147,1.703)],[.002,.007,.008,.011,.003],'gold',5,9)
 bezel(m,0,.182,1.666,.016,'teal')
 for z,r,k in [(1.791,.045,'brass'),(1.803,.037,'gold'),(1.816,.031,'iron'),(1.834,.034,'gold')]:
  cyl(m,z,.018,r,k,0,-.012)
 # Plumet de sterne. Les barbes sont fendues au bord et bombées à la nervure.
 for j in range(11):
  side=(j%3-1)
  a=j/10
  def plume(t,f):
   w=.029*max(.0001,sin(pi*t))**.64*(1-.37*t)
   curve=pi*(.058+(.52+.28*a)*t)
   x=side*(.014+.052*t)+.012*sin(j+t*4)+w*f
   y=-.015-(.305+.067*sin(3*j))*(1-cos(t*1.532))-.034*t
   z=1.81+(.291-.11*a)*sin(curve)-(.235+.1*a)*t**3
   return x,y+.008*abs(f)*sin(pi*t),z-.013*f*f*sin(pi*t)
  tint=['ivory','navy','ivory','navy','teal','navy','steel','navy','steel','teal','navy'][j]
  rows=[]
  for i,q in enumerate(angles_courts(25)):
   row=[plume(q,.004)]
   row.extend([plume(max(0,q-(.035 if (i+j*3)%5==0 else .004)),.37 if (i+j*3)%5==0 else 1.)])
   row.append(tuple(Vector(plume(q,.002))+Vector((0,.001,-.003))))
   row.extend([plume(max(0,q-(.035 if (i+j)%6==0 else .004)),-.27 if (i+j)%6==0 else -1.)])
   rows.append(row)
  m.loft(rows,tint,True)
  filet([plume(t,0)for t in angles_courts(21)],.0016,'ivory' if j%3!=1 else 'plate',4)

def pavois():
 # Petit pavois de poignet, à coque bombée et planches à claire-voie.
 def shield(s,t,h=0):
  w=.181*(1-.93*t**3)
  return (-.452-.065*(1-s*s)*sin(.31+2.35*t)-h,.047+s*w-.102*t,1.188-.489*t+.039*s*s*(1-t))
 m.loft([[shield(s,t)for s in [-1+j/8 for j in range(17)]]+[shield(s,t,-.025) for s in [1-j/8 for j in range(17)]]for t in angles_courts(14)],'iron',True)
 for j in range(7):
  a=-.975+j*.28
  m.loft([[shield(x,t,h) for x,h in [(a,.001),(a+.264,.001),(a+.264,.007),(a,.007)]]
          for t in angles_courts(12)],'sea' if j%2 else 'teal',True)
 for s in (-1,1):
  for w,r,k in [(1.,.011,'brass'),(.927,.005,'gold'),(.72,.003,'ivory')]:
   filet([shield(s*w,q,.009) for q in angles_courts(15)],r,k)
  for i in range(9):rivet(shield(s*.833,.063+i*.098,.011),.007)
  for j in range(3):
   silk(m,[shield(s*a,t+.101*j,.016)for a,t in [(0,.38),(.197,.34),(.475,.311),(.697,.207)]],[.008,.017,.007,.001],'gold' if j!=1 else 'plate')
  m.beam((-.344,.056,1.006+s*.087),(-.473,.049,1.006+s*.087),.033,'leather')
 filet([shield(s/10,0,.009) for s in range(-10,11)],.014,'gold')
 x,y,z=shield(0,.346,.023)
 m.egg((x,y,z),(.032,.067,.067),'brass',16,6)
 m.egg((x-.017,y,z),(.023,.055,.055),'gold',16,6)
 m.egg((x-.035,y,z),(.028,.033,.036),'ice',9,4)

def vague(s):
 # Chaque pan du tabard suit la cuisse correspondante. Le pan reste souple par sa coupe.
 def robe(q,t,h=0):
  x=s*(.017+.109*q+.014*t+.01*q*t)
  return (x,.169+.018*t-.048*q*q+.011*sin(8*q+.64*t)+h,.843-.353*t+.075*t*(q-.23)**2)
 m.loft([[robe(i/10,t)for i in range(11)]+[robe(i/10,t,-.006)for i in range(10,-1,-1)]for t in angles_courts(10)],'teal',True)
 for q in (.04,.92):
  filet([robe(q,t,.002)for t in angles_courts(10)],.003,'gold')
 filet([robe(q,.945,.003)for q in angles_courts(18)],.009,'sea')
 for j in range(5):
  silk(m,[robe(q,t+.075*j,.004)for q,t in [(.1,.45),(.32,.44),(.48,.39),(.83,.375)]],[.002,.009,.006,.001],'ivory' if j%2 else 'sea',3,5)

def greves(s):
 x=.112*s;tag=str(s)
 m.bone('Cuisse'+tag,'Pelvis',(x,0,.87))
 m.shape([(x,.013,.418,.072,.089),(x,.022,.56,.079,.095),(x,0,.748,.097,.112),(x,0,.88,.094,.103)],'leather',18)
 for j in range(4):
  z=.561+.061*j
  m.shape([(x+s*.015,.005,z,.108,.13),(x+s*.015,.005,z+.018,.103,.124),(x+.008*s,0,z+.086,.102,.116)],'iron',20)
  bande(x+.015*s,.005,z,.11,.132,.011,'brass')
  for a in (.27,.8,1.34):rivet((x+s*(.015+.108*sin(a)),.007+.127*cos(a),z+.024))
 vague(s)
 m.bone('Tibia'+tag,'Cuisse'+tag,(x,.025,.46))
 m.shape([(x,0,.08,.063,.071),(x,-.011,.2,.06,.073),(x,-.024,.32,.083,.086),(x,.012,.444,.072,.076)],'steel',18)
 for h,w,d in [(.126,.071,.087),(.214,.073,.087),(.365,.087,.1),(.393,.088,.1)]:
  bande(x,-.009,h,w,d,.016,'brass' if h<.16 or h>.38 else 'leather')
 m.egg((x,.065,.467),(.097,.086,.093),'iron',18,8)
 m.gem((x,.134,.464),(.072,.037,.093),'plate',9)
 m.gem((x,.157,.469),(.038,.024,.064),'gold',7)
 m.gem((x,.174,.474),(.017,.011,.037),'teal')
 for h in (-1,1):
  silk(m,[(x,.076,.114),(x+h*.037,.075,.25),(x+.041*h,.092,.366),(x+.07*h,.108,.446)],[.002,.012,.014,.002],'plate')
  silk(m,[(x,.08,.13),(x+h*.013,.079,.252),(x+.029*h,.098,.36),(x+.068*h,.12,.43)],[.001,.003,.004,.002],'gold')
 m.bone('Pied'+tag,'Tibia'+tag,(x,0,.105))
 m.shape([(x,.06,.012,.082,.151),(x,.062,.047,.085,.157),(x,.07,.092,.084,.144),(x,0,.148,.071,.085)],'leather',18)
 bande(x,.058,.003,.088,.164,.035,'ink')
 for j in range(5):
  y=.044+j*.036;z=.117-.013*j
  m.egg((x,y,z),(.087-.002*j,.058,.047),'iron' if j%2 else 'steel',18,6)
  filet([(x+.086*cos(t),y+.025,z+.044*sin(t)) for t in [i*pi/12 for i in range(13)]],.004,'brass')

def spalliere(s):
 x=s*.267;k=str(s)
 m.bone('Bras'+k,'Torse',(x,0,1.339))
 m.beam((x,0,1.35),(x+s*.044,0,1.055),.079,'iron',.067,12,True)
 for i in range(4):
  z=1.153+i*.061;r=.108+i*.008;xc=x+s*(.04-.004*i)
  m.shape([(xc,0,z,r,.118+i*.011),(xc,0,z+.024,r+.002,.124+i*.011),(xc,0,z+.085,r*.84,.11+i*.011),(x,0,z+.122,r*.55,.08)],'steel' if i<2 else 'iron',22)
  bande(xc,0,z,r+.004,.127+i*.011,.012,'gold' if i==3 else 'brass')
  for t in angles(10):rivet((xc+cos(t)*(r+.001),sin(t)*(.124+i*.011),z+.025))
 if estran:bretteur(s)
 else:
  # Rémiges d'acier se relevant à l'arrière.
  for j in range(6):
   x0=s*(.206+.039*j)
   a=.024*abs(j-2.5)
   p=[(x0,.126,1.396-a),(x0,.058,1.466-a),(x0+s*.012,-.041,1.478-a),(x0+s*.017,-.119,1.487-a),(x0+s*.018,-.22+.012*j,1.533-a)]
   silk(m,p,[.005,.023,.024,.021,.001],'plate' if j%2 else 'steel',5,9)
   silk(m,[(xx,y,z+d)for (xx,y,z),d in zip(p,[.002,.018,.024,.019,.003])],[.002,.005,.006,.003,.001],'gold',5,5)
  for j in range(3):
   a=s*(.212+j*.05)
   silk(m,[(a,.139,1.402),(a,.161,1.361),(a+s*.025,.151,1.32),(a+s*.061,.139,1.3)],[.001,.009,.006,.001],'plate')
  bezel(m,s*.297,.163,1.38,.032,'teal')
 m.bone('Coude'+k,'Bras'+k,(x+s*.044,0,1.062))
 a=Vector((x+s*.044,0,1.061));b=Vector((x+s*.072,.093,.855))
 m.egg(a,(.087,.085,.084),'steel')
 m.beam(a,b,.082,'iron',.058,16,True)
 for j in range(4):
  p=a.lerp(b,.13+j*.21)
  m.beam(p,p+(b-a)*.231,.086-j*.005,'steel',.078-j*.005,16,True)
  m.beam(p,p+(b-a)*.049,.088-j*.005,'brass' if j%2 else 'gold',.087-j*.005,16,True)
 if s<0 and not estran:pavois()
 m.bone('Main'+k,'Coude'+k,b)
 x+=s*.073
 m.egg((x,.112,.808),(.062,.075,.08),'leather')
 for j in range(4):
  z=.772+j*.026
  m.egg((x,.15,z),(.058,.046,.017),'steel',12,5)
  m.egg((x+.036*s,.172,z),(.027,.025,.015),'plate',9,5)
  rivet((x+s*.05,.166,z),.004)
 m.egg((x-s*.048,.135,.823),(.033,.035,.046),'iron',10,5)
 m.bone('Prise'+k,'Main'+k,(x,.127,.802))

def cuirasse():
 m.bone('Torse','Pelvis',(0,0,.969))
 m.shape([(0,0,.94,.162,.126),(0,0,1.083,.174,.133),(0,0,1.264,.226,.145),
          (0,0,1.381,.236,.126),(0,0,1.442,.101,.1)],'navy',22)
 for i in range(4):
  z=.991+.056*i;r=.183+.012*i;d=.138+i*.006
  m.shape([(0,0,z,r,d),(0,0,z+.014,r+.008,d+.005),(0,0,z+.083,r+.013,d+.004)],'steel',24)
  bande(0,0,z,r+.008,d+.008,.011,'brass')
  for s in (-1,1):
   for j in range(2):
    a=s*(.476+.42*j)
    rivet(((r+.008)*sin(a),(d+.007)*cos(a),z+.025))
 # Le plastron descend en pointe. Le bourrelet centrale marque la ligne de forge.
 def plaque(a,q):
  return ((.214+.032*sin(pi*q))*sin(a),(.159+.025*sin(pi*q))*cos(a),1.136+.073*abs(sin(a))+.265*q)
 m.loft([[plaque(a,q)for a in angles(40)]for q in angles_courts(7)],'iron',True)
 for s in (-1,1):
  for j in range(2):
   filet([plaque(pi*s*t,.018+.03*j)for t in angles_courts(36)],.005 if j else .009,'brass' if j else 'gold')
  for i in range(6):
   q=i*.178
   path=[(.008*s,.169,1.149),(.03*s+.071*q*s,.188-.012*q,1.21),
         ((.073+.102*q)*s,.191-.055*q,1.294-.015*q),((.105+.116*q)*s,.151-.079*q,1.405-.081*q)]
   silk(m,path,[.004,.012,.017,.002],'steel' if i%2 else 'plate',5,9)
   silk(m,[(x,y+w,z)for (x,y,z),w in zip(path,[.005,.014,.017,.001])],[.001,.0035,.004,.001],'gold',5,5)
  for j in range(3):
   silk(m,[(s*.028,.199,1.235+j*.022),(s*.087,.197,1.24+j*.023),(s*.165,.151,1.278+j*.023),(s*.206,.125,1.325+j*.023)],[.004,.009,.006,.001],'brass' if j==1 else 'gold')
  silk(m,[(0,.216,1.292),(s*.076,.205,1.313),(s*.148,.175,1.382),(s*.207,.11,1.416)],[.013,.018,.012,.005],'teal')
  for j in range(7):
   x=.03+j*.021
   rivet((s*x,.231-.077*(x/.16)**1.47,1.301+.086*(x/.16)**1.77),.004)
  # Les courtes queues du mantelet sont lestées dans le dos.
  def dos(a,h):
   return (s*(.012+a*(.182+.071*h)),-.171-.096*h-.02*cos(a*9)-.014*cos(a*12+h*3),1.419-.683*h+.138*a*h)
  m.loft([[dos(a,h) for a in angles_courts(14)]+
          [tuple(Vector(dos(a,h))+Vector((0,.007,0))) for a in reversed(angles_courts(14))]for h in angles_courts(14)],'navy',True)
  for t in (0.,.9,1.):filet([dos(t,q)for q in angles_courts(15)],.007,'gold' if t!=.9 else 'teal')
  for t in (.93,1.):filet([dos(q,t) for q in angles_courts(20)],.005,'brass')
  for j in range(6):
   filet([dos(a,h+.086*j)for a,h in [(.071,.307),(.38,.206),(.71,.179)]],.006,'ivory' if j%2 else 'teal')
 bezel(m,0,.214,1.287,.048,'teal')
 m.gem((0,.246,1.293),(.017,.009,.035),'ice')
 silk(m,[(0,.175,1.147),(0,.221,1.219),(0,.238,1.244)],[.002,.01,.004],'gold')
 # Gorgerin de cuir bleu protégé par des lames intercalées sur la nuque.
 m.beam((0,0,1.364),(0,.014,1.555),.089,'ink',.082,24,True)
 for j in range(4):
  z=1.366+.034*j;w=.23-.037*j;d=.17-.014*j
  m.shape([(0,0,z,w,d),(0,0,z+.012,w+.002,d+.002),(0,-.013,z+.056,w-.036,d-.004)],'steel' if j%2 else 'sea',28)
  bande(0,0,z,w+.004,d+.006,.009,'gold')
  for a in (-.6,.6):rivet(((w+.003)*sin(a),(d+.001)*cos(a),z+.014))

def capeline():
 # Le grand bord de la capeline se relève à la nuque pour libérer les épaules.
 m.shape([(0,y,z,w,d)for z,y,w,d in [(1.478,.002,.081,.079),(1.524,.007,.123,.134),(1.595,.009,.132,.146),
   (1.656,.002,.137,.144),(1.701,0,.128,.139),(1.732,0,.081,.103)]],'ink',28)
 def bord(a,r,d=0):
  return ((.14+.093*r)*cos(a),(.155+.125*r)*sin(a),
          1.694-(.055-.028*cos(2*a)-.031*sin(a))*r+.014*r**4+d)
 m.loft([[bord(a,r,d)for r,d in [(0,0),(.73,0),(.966,.002),(1,.008),(1,.014),(.969,.016),(.73,.011),(0,.011)]]
         for a in angles(48)+[tau]],'steel',True,False)
 for r,d,k,w in [(.999,.008,'brass',.005),(.917,.014,'plate',.0025),(.11,.014,'gold',.003)]:
  filet([bord(a,r,d)for a in angles(48)+[tau]],w,k,6)
 for a in angles(24):
  rivet(bord(a,.24,.011),.005)
 m.shape([(0,0,z,w,d)for z,w,d in [(1.69,.147,.164),(1.716,.148,.165),(1.754,.131,.149),
            (1.793,.095,.105),(1.819,.033,.039),(1.824,.017,.021)]],'iron',30)
 for a in angles(8):
  silk(m,[(w*cos(a),d*sin(a),z)for z,w,d in [(1.703,.146,.164),(1.732,.143,.16),(1.78,.114,.128),(1.818,.039,.045)]],[.007,.006,.003,.004],'brass' if sin(a)>.83 else 'plate')
 bande(0,0,1.707,.152,.168,.026,'wine')
 bande(0,0,1.704,.155,.171,.008,'gold')
 bande(0,0,1.73,.149,.163,.008,'brass')
 cyl(m,1.825,.019,.027,'brass')
 m.gem((0,0,1.841),(.017,.017,.024),'gold')
 for s in (-1,1):
  # Jouées embouties et tour de cou matelassé.
  silk(m,[(.127*s,.004,1.69),(.141*s,.017,1.617),(.116*s,.076,1.564),(.079*s,.104,1.521)],
       [.016,.03,.021,.011],'steel',5,9)
  for j in range(3):
   silk(m,[(.151*s,.015,1.607+j*.02),(.139*s,.075,1.598+j*.02),(.11*s,.108,1.57+j*.02)],
        [.003,.004,.002],'gold' if j==1 else 'brass')
  silk(m,[(0,.176,1.648),(.052*s,.162,1.657),(.113*s,.116,1.674),(.136*s,.065,1.677)],
       [.008,.011,.014,.006],'brass')
  silk(m,[(.018*s,.158,1.621),(.049*s,.152,1.628),(.093*s,.123,1.637)],
       [.001,.0035,.0008],'ember',5)
  for j in range(5):
   z=1.475+.026*j;d=.148+.005*j
   silk(m,[(0,d,z),(.054*s,d-.01,z+.019),(.134*s,.068,z+.042),(.135*s,-.067,z+.031),(.064*s,-.13,z+.04),(0,-.134,z+.045)],
        [.019,.023,.022,.024,.021,.019],'wine' if j%2 else 'red',4,8)
   for i in range(4):
    x=.026+i*.023
    m.gem((x*s,d+.016-.036*(x/.1)**2,z+.034*(x/.1)),(.003,.004,.006),'brass')
 # Nasal de cuivre à quille centrale.
 m.shape([(0,y,z,w,d)for z,y,w,d in [(1.562,.194,.006,.006),(1.581,.19,.021,.013),(1.621,.177,.013,.012),
                   (1.671,.172,.022,.014),(1.699,.164,.035,.01)]],'brass',6,False)
 silk(m,[(0,.197,1.563),(0,.204,1.58),(0,.188,1.626),(0,.185,1.673)],[.001,.004,.003,.007],'gold')
 bezel(m,0,.171,1.726,.018,'ember')

def bretteur(s):
 # Courtes lames d'épaules emboîtées pour ne pas entraver les fentes.
 for j in range(3):
  xc=s*(.295-.005*j);z=1.296+j*.051;r=.131-.012*j
  m.shape([(xc,0,z,r,r+.013),(xc,0,z+.022,r+.004,r+.017),
           (xc,0,z+.062,r*.89,r*.935),(xc,0,z+.089,r*.201,r*.231)],'steel' if j!=1 else 'brass',24)
  bande(xc,0,z,r+.005,r+.017,.011,'brass')
  for a in angles(10):rivet((xc+cos(a)*(r+.004),sin(a)*(r+.016),z+.026))
 for j in range(6):
  a=j*.61
  silk(m,[(s*.272,.004,1.493),(s*(.274+.063*cos(a)),.067*sin(a),1.481),
   (s*(.274+.095*cos(a)),.094*sin(a),1.45),(s*(.283+.113*cos(a)),.122*sin(a),1.413)],
   [.003,.006,.005,.002],'gold')
 # Noeud de laine sous la coque.
 for i in range(2):
  x=s*.312
  m.egg((x,.114,1.216+.042*i),(.061,.047,.034),'wine')
  silk(m,[(x-.051,.14,1.224+.041*i),(x,.16,1.213+.041*i),(x+.051,.14,1.232+.041*i)],[.001,.005,.002],'gold')

def etoffe():
 # Écharpe diagonale de l'estran avec rebord de cuir et points de suture.
 def soie(q,t,h=0):
  x=-.177+.368*q+.043*(t-.5)
  z=1.062+.337*q-.097*(t-.5)
  y=.131+.098*sin(q*pi)-.051*cos(pi*q)**2+.006*cos(t*13+.8*q)+h
  return (x,y,z)
 m.loft([[soie(q,t)for t in angles_courts(8)]+
         [soie(q,t,-.013)for t in reversed(angles_courts(8))]for q in angles_courts(22)],'wine',True)
 for t in (0.,1.):
  filet([soie(q,t,.002)for q in angles_courts(20)],.005,'brass')
  for j in range(19):
   filet([soie((j+.72*r)/19,.085+t*.83,.003)for r in (0,1)],.0019,'gold',4)
 for j in range(5):
  x=-.131+j*.021
  m.egg((x,.156-.058*(x/.16)**2,.986),(.014,.013,.043),'leather',8,5)
  bande(x,.156-.058*(x/.16)**2,.998,.016,.015,.013,'brass',8)

for estran in (False,True):
 m=Model("Estran" if estran else "Ressac",people)
 m.bone('Root',None,(0,0,0))
 m.bone('Pelvis','Root',(0,0,.91))
 m.shape([(0,0,.765,.205,.135),(0,0,.85,.19,.148),(0,0,.974,.155,.115)],'leather',22)
 bande(0,0,.854,.201,.154,.123,'leather')
 bande(0,0,.872,.204,.156,.085,'sea')
 for h in (.854,.956):bande(0,0,h,.206,.158,.016,'gold')
 for s in (-1,1):
  for j in range(6):
   a=s*(.32+.364*j)
   m.box((.205*sin(a),.156*cos(a),.913),(.052,.026,.064),'brass',-a)
   rivet((.221*sin(a),.172*cos(a),.913),.008)
  m.box((s*.193,.05,.839),(.084,.121,.133),'leather',s*.14)
  m.box((s*.193,.062,.87),(.096,.126,.04),'brass',s*.14)
  rivet((s*.193,.128,.868),.009)
 bezel(m,0,.169,.912,.046,'plate')
 for s in (-1,1):greves(s)
 cuirasse()
 if estran:etoffe()
 m.bone('Tete','Torse',(0,.009,1.484))
 if estran:capeline()
 else:camail()
 for s in (-1,1):spalliere(s)
 if estran:
  recolorer={'teal':'copper','sea':'wine','ice':'ember','navy':'wine','ivory':'gold','iron':'iron','plate':'steel'}
  m.c=[recolorer.get(x,x) for x in m.c]
 m.assemble()
 body=scene_assets[m.name][0]
 unwrap(body)
 
# Sabre du Ressac. Tranchant déporté, court contre-tranchant, quillon en volute.
arme=Model('SabreRessac',weapons)
tang(arme,.108,.122,'teal','ice')
blade(arme,[(0,.1,.041,.018),(.002,.168,.044,.018),(.006,.273,.041,.015),
            (.015,.522,.035,.013),(.032,.758,.041,.014),(.055,.907,.045,.013),(.111,1.043,.001,.001)],'iron','steel')
for s in (-1,1):
 silk(arme,[(0,0,.118),(s*.071,0,.118),(s*.163,0,.068),(s*.19,0,.108),
            (s*.157,0,.129)],[.016,.025,.014,.011,.002],'gold',6)
 silk(arme,[(.004,.018*s,.147),(.018,.021*s,.252),(.015,.014*s,.488),
            (.033,.016*s,.77),(.078,.01*s,.963)],[.006,.005,.002,.003,.001],'gold',6)
 for j in range(4):
  arme.gem((-.012,.018*s,.21+j*.056),(.006,.003,.016),'teal')
 bezel(arme,0,.021*s,.118,.026,'ice',s)
 silk(arme,[(.091,0,.123),(.126,.027*s,.025),(.097,.024*s,-.104),(0,0,-.148)],[.01,.012,.008,.004],'brass',6)
arme.assemble()
sabre=scene_assets[arme.name][0]
unwrap(sabre)
# Le duelliste porte une lame de taille plus courte. Le crochet de garde
# protège ses doigts quand le fer glisse pendant une riposte.
duel=Model('CrochetEstran',weapons)
tang(duel,.125,.114,'wine','ember')
blade(duel,[(0,.115,.049,.021),(0,.206,.065,.022),(.006,.273,.058,.019),
    (.008,.513,.055,.017),(.016,.747,.063,.016),(.023,.858,.074,.014),(-.024,.966,.001,.001)],'steel','iron')
for s in (-1,1):
 silk(duel,[(0,0,.121),(.087*s,0,.114),(.141*s,0,.15),(.104*s,0,.234)],[.014,.028,.021,.004],'brass',5)
 for j in range(5):duel.gem((.008,.021*s,.252+j*.115),(.009,.004,.024),'copper')
 bezel(duel,0,.027*s,.144,.03,'ember',s)
duel.assemble()
crochet=scene_assets[duel.name][0]
unwrap(crochet)
corps=[scene_assets[n][0]for n in ('Ressac','Estran')]
for obj in (*corps,sabre,crochet):
 assert not obj.data.validate(),obj.name
 assert len(obj.data.uv_layers)==1
 assert all(isfinite(d) for v in obj.data.vertices for d in v.co)
assert all(len(v.groups)==1 for ob in corps for v in ob.data.vertices)
print('RESSAC',info,flush=True)
if not preview:
 # Réutiliser la correspondance des articulations de la garde sans exporter les
 # autres personnages. La source garde ses unités, le transfert utilise des cm.
 tree=ast.parse((src/'legendes.py').read_text(encoding='utf-8-sig'))
 f,=[i for i in tree.body if isinstance(i,ast.FunctionDef) and i.name=='retarget']
 exec(compile(ast.Module(body=[f],type_ignores=[]),'legendes.py','exec'),globals())
 for body,weapon in zip(corps,(sabre,crochet)):
  body.data.transform(Matrix.Scale(100,4))
  try:retarget(body.name,'SKM_Manny_Simple',weapon.name,'SK_'+body.name)
  finally:body.data.transform(Matrix.Scale(.01,4))
corps[0].location=(.674,0,0)
corps[1].location=(-.674,0,0)
sabre.location=(1.416,0,.3)
crochet.location=(-1.416,0,.3)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active
  sp.overlay.show_overlays=False
  sp.shading.color_type='MATERIAL'
  sp.shading.show_cavity=True
  sp.region_3d.view_location=(.12,0,1.04)
  sp.region_3d.view_distance=4.25
  sp.region_3d.view_rotation=Vector((.29,-1,-.114)).to_track_quat('-Z','Y')
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/'Ressac.blend'),compress=True)
