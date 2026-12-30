# Objets de collection de la librairie du port. Les origines sont centrées.
include('reliques')
def bow():
 m=Model('ArcNeris',weapons)
 cyl(m,0,.291,.025,'leather')
 for j in range(10):cyl(m,-.131+j*.029,.008,.026,'brass')
 for s in [-1,1]:
  P=[(x,0,z*s)for x,z in [(0,.128),(.031,.203),(.137,.331),(.162,.427),(.127,.532),(-.035,.689),(-.069,.778),(-.052,.81)]]
  silk(m,P,[.032,.044,.03,.027,.02,.014,.017,.002],'wood',6,10)
  for b in (-1,1):
   silk(m,[(x,b*.72*r,z)for (x,y,z),r in zip(P,[.032,.044,.03,.027,.02,.014,.017,.002])],[.011,.014,.012,.009,.006,.003,.006,.001],'gold',5)
   for i in range(4):
    x=.042+i*.033;z=s*(.22+i*.056)
    silk(m,[(x-.025,.01*b,z-.044*s),(x+.057,.016*b,z+.016*s),(x+.108,.011*b,z+.11*s)],[.01,.026,.001],'teal' if i%2 else 'gold')
   bezel(m,.061,b*.047,.239*s,.036,'ghost',b)
   bezel(m,.158,b*.025,.441*s,.021,'ice',b)
  for i in range(4):cyl(m,s*(.124+i*.021),.012,.042,'brass' if i%2 else 'gold',.008*i,0)
  m.gem((-.059,0,.777*s),(.023,.026,.054),'ice')
 m.beam((-.071,0,.777),(-.071,0,-.777),.0025,'ivory',n=8)
 done(m)
def book():
 m=Model('GrimoireOrven',weapons)
 for i in range(19):m.box((0,(i-9)*.006,0),(.365-.005*cos(i),.006,.489-.007*sin(i)),'ivory' if i%3 else 'sand')
 for b in [-1,1]:
  m.box((0,.068*b,0),(.405,.027,.54),'leather')
  m.box((0,.086*b,0),(.366,.011,.499),'wine')
  for i in [-1,1]:
   for j in [-1,1]:
    m.prism([(.2*i,.27*j),(.093*i,.27*j),(.2*i,.149*j)],.096*b,.011,'gold')
    m.gem((.176*i,.111*b,.241*j),(.009,.008,.014),'ice')
   m.beam((.166*i,.096*b,-.216),(.166*i,.096*b,.216),.005,'sun')
   m.beam((-.166,.096*b,.216*i),(.166,.096*b,.216*i),.005,'sun')
  circ(m,0,b*.095,0,.125,.161,.006,'brass')
  m.sun(0,b*.104,0,.132)
  bezel(m,0,b*.127,0,.052,'spell',b)
  for j in range(9):m.gem(((j-4)*.03,.095*b,.188),(.006,.007,.013),'sun')
 m.beam((-.20,0,-.257),(-.20,0,.257),.082,'bark',n=16)
 for i in [-2,-1,1,2]:cyl(m,.115*i,.023,.085,'gold',-.2,0)
 m.prism([(.029,-.202),(.029,-.326),(.061,-.301),(.082,-.326),(.082,-.204)],.019,.005,'red')
 done(m)
def aegis():
 m=Model('BouclierTitan',weapons)
 m.egg((0,0,0),(.433,.124,.508),'iron',36,10)
 for z,r,k in [(0,.455,'brass'),(-.029,.432,'gold'),(-.048,.394,'sea'),(-.071,.35,'gold')]:
  circ(m,0,z,0,r,r*1.168,.021,k,52)
 for i,a in enumerate(angles(18)):
  x=.411*cos(a);z=.482*sin(a)
  m.egg((x,-.06,z),(.016,.017,.019),'sun',8,5)
  if i%3==0:
   for b in [1,-1]:
    silk(m,[(r*cos(a+b*q),y,r*1.16*sin(a+b*q))for r,y,q in [(.161,-.117,0),(.227,-.108,.06),(.275,-.104,.284),(.349,-.078,.34)]],[.014,.016,.009,.006],'gold',5)
   m.gem((.282*cos(a),-.111,.326*sin(a)),(.04,.023,.049),'teal')
 circ(m,0,-.119,0,.151,.169,.018,'gold',36)
 m.sun(0,-.14,0,.122)
 bezel(m,0,-.166,0,.049,'ghost',-1)
 for s in (-1,1):
  silk(m,[(s*.128,.083,-.163),(s*.127,.216,-.136),(s*.109,.218,.14),(s*.12,.079,.173)],[.025,.028,.028,.025],'leather')
 done(m)
def ring():
 m=Model('BagueNyra',weapons)
 for x,k,t in [(-.006,'gold',.0036),(0,'copper',.004),(.006,'gold',.0036)]:
  m.tube([(.028*cos(a),x,.028*sin(a))for a in angles(40)+[tau]],[t]*41,k,9)
 for a in angles(20):
  m.gem((.028*cos(a),-.01,.028*sin(a)),(.0022,.0023,.002),'ice')
 for s in [-1,1]:
  silk(m,[(s*.028,0,0),(s*.022,-.007,.019),(s*.013,0,.032),(s*.008,.005,.046)],[.002,.005,.004,.001],'sun',6)
 cyl(m,.032,.006,.014,'gold')
 m.gem((0,0,.042),(.013,.012,.014),'amethyst',10)
 bezel(m,0,-.011,.039,.006,'spell',-1)
 done(m)
def staff():
 m=Model('BatonIdran',weapons)
 cyl(m,-.136,1.476,.023,'wood')
 for j in range(3):
  path=[(.022*cos(i*.15+j*tau/3),.022*sin(i*.15+j*tau/3),-.834+i*.013) for i in range(106)]
  m.tube(path,[.005]*len(path),'brass' if j else 'gold',5)
 for s in [-1,1]:
  for j in range(4):cyl(m,s*(.412+.037*j),.015,.035+j*.006,'gold' if j%2 else 'iron')
  silk(m,[(0,0,.518),(.139*s,.03,.584),(.178*s,0,.749),(.082*s,0,.896),(.104*s,-.024,.985)],[.051,.039,.019,.016,.002],'gold',7,11)
  for i in range(3):
   silk(m,[(s*.109,0,.542+i*.041),(s*.188,.02,.568+i*.056),(s*(.248-.015*i),0,.722+i*.07)],[.013,.028,.001],'sea' if i%2 else 'brass')
  bezel(m,.144*s,-.024,.621,.038,'teal',-1)
 for r,k in [(.141,'sun'),(.113,'teal')]:circ(m,0,0,.739,r,r*1.116,.008,k)
 m.gem((0,0,.742),(.069,.069,.154),'spell',7)
 for t in angles(10):m.gem((.116*cos(t),-.01,.742+.122*sin(t)),(.013,.011,.024),'gold')
 m.gem((0,0,-.852),(.046,.044,.112),'brass')
 done(m)
bow();book();aegis();ring();staff()
for i,n in enumerate(scene_assets):scene_assets[n][0].location=(i-.2,0,0)
save_blend('AtelierDesNoms')
