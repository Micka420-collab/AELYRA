"""L'armurerie d'Oréa. Objets grandeur nature, prise des armes à l'origine.
Le profil de la lame est un volume fermé à dix pans. Sa gorge et ses
tranchants conservent leurs reflets quand on change l'angle de la caméra.
"""
def curve(values,q):
 a=q*(len(values)-1);i=min(int(a),len(values)-2);t=a-i
 v0,v1,v2,v3=[values[max(0,min(i+j,len(values)-1))]for j in (-1,0,1,2)]
 return (v1*2+(v2-v0)*t+(v0*2-v1*5+v2*4-v3)*t*t+(-v0+3*v1-3*v2+v3)*t*t*t)*.5
def silk(m,pts,r,k,res=3,n=7):
 p=list(map(Vector,pts));N=(len(p)-1)*res
 if not isinstance(r,(tuple,list)):r=[r]*len(p)
 m.tube([curve(p,i/N) for i in range(N+1)],[max(.00045,curve(r,i/N)) for i in range(N+1)],k,n,True)
def circ(m,x,y,z,rx,rz,r,k,num=32):
 pts=[(x+rx*cos(t),y,z+rz*sin(t)) for t in angles(num)+[tau]]
 m.tube(pts,[r]*len(pts),k,8)
def cyl(m,z,h,r,k,x=0,y=0):
 m.beam((x,y,z-h*.5),(x,y,z+h*.5),r,k,n=16,sm=True)
def bezel(m,x,y,z,r,stone='ghost',sgn=1,metal='gold'):
 circ(m,x,y,z,r,r*1.17,r*.18,metal,18)
 m.gem((x,y+.004*sgn,z),(.91*r,.61*r,1.12*r),stone,10)
 for a in angles(4):
  m.egg((x+r*cos(a),y+.009*sgn,z+r*1.17*sin(a)),(.185*r,.19*r,.195*r),'sun',7,4)
def tang(m,top,bottom,thread,core):
 cyl(m,(top-bottom)*.5,top+bottom,.027,'leather')
 for j in range(2):
  p=[]
  for i in range(77):
   q=i/76;t=pi*j+q*tau*5
   p.append((.027*cos(t),.027*sin(t),-bottom+q*(bottom+top)))
  m.tube(p,[.0052]*len(p),thread if j else 'brass',5)
 for z in [top,bottom*-.99]:
  for d,w,k in [(0,.039,'gold'),(.014,.036,'iron'),(.023,.037,'sun')]:
   cyl(m,z+d*(-1 if z>0 else 1),.012,w,k)
 m.gem((0,0,-bottom-.058),(.046,.038,.071),'gold',9)
 for s in (-1,1):
  bezel(m,0,s*.029,-bottom-.057,.023,core,s)
def blade(m,rows,gorge='navy',fil='steel'):
 rings=[]
 for x,z,w,d in rows:
  rings.append([(x+w*a,f*d,z)for a,f in [(-1,0),(-.67,-.64),(-.298,-1),(.298,-1),(.67,-.64),(1,0),(.67,.64),(.298,1),(-.298,1),(-.67,.64)]])
 m.loft(rings,['edge',fil,gorge,'plate','edge','edge',fil,gorge,'plate','edge'])
def dawn():
 m=Model('LameAube',weapons)
 tang(m,.14,.164,'blue','ghost')
 blade(m,[(0,.14,.061,.024),(0,.211,.119,.039),(0,.316,.073,.03),(0,.41,.068,.025),(0,.858,.055,.02),(0,.976,.06,.021),(0,1.198,.001,.001)])
 for s in [-1,1]:
  for h in [-1,1]:
   silk(m,[(0,h*.014,.18),(s*.11,h*.015,.141),(s*.164,h*.011,.147),(s*.232,0,.235)],[.032,.024,.021,.001],'gold',5)
   silk(m,[(0,h*.039,.188),(.057*s,h*.04,.207),(.111*s,h*.024,.264),(.132*s,0,.337)],[.018,.016,.013,.001],'sun',4)
   silk(m,[(.012*s,h*.04,.224),(.022*s,h*.031,.324),(.016*s,h*.024,.516),(.009*s,h*.021,.786)],[.009,.006,.003,.001],'gold')
   for j in range(3):
    x=.101+j*.034;z=.153+j*.012
    m.prism([(s*(x-.033),z),(s*x,z+.045),(s*(x+.068-j*.01),z+.083+j*.021),(s*(x+.027),z+.008)],.019*h,.012,'plate' if j==1 else 'gold')
  m.prism([(0,.114),(-.073,.176),(-.062,.236),(0,.346),(.062,.236),(.073,.176)],s*.039,.019,'brass')
  bezel(m,0,s*.055,.205,.048,'ghost',s)
  m.gem((0,s*.051,.279),(.014,.009,.037),'sun')
  for j in range(6):
   z=.373+j*.107;d=(.028-.00145*j)*s
   m.gem((0,d,z),(.012-j*.0006,.004,.031),'ghost',4)
   for b in (-1,1):m.beam((0,d,z+.034),(.014*b,d,z+.053),.0032,'gold',.0018,5)
  m.egg((s*.19,0,.187),(.019,.028,.021),'ice')
 return m
def tide():
 m=Model('HacheMarees',weapons)
 tang(m,.192,.189,'sea','ghost')
 m.shape([(0,0,z,r,r) for z,r in [(.174,.031),(.224,.055),(.32,.038),(.59,.032),(.655,.061),(.887,.043),(.971,.018)]],'iron',16)
 for i in range(6):
  p=[]
  for j in range(19):
   q=j/18;a=i*pi/3+q*2.7;r=.036+.012*abs(q-.6)
   p.append((r*cos(a),r*sin(a),.265+.373*q))
  m.tube(p,[.0065]*len(p),'gold' if i%2 else 'teal',6)
 for z,r in [(.224,.063),(.275,.049),(.589,.047),(.635,.068),(.868,.068),(.92,.051)]:cyl(m,z,.019,r,'gold')
 m.gem((0,0,.97),(.049,.04,.123),'plate',8)
 for s in (-1,1):
  # Hache à deux croissants. Bord d'acier poli, dos évidé, contre-fils dorés.
  rings=[]
  for i in range(25):
   t=i/24;a=2*t-1
   z=.448+.594*t
   outer=.339-.185*(a*a)+.027*a
   inner=outer-(.011+.162*(sin(pi*t)**.86))
   mid=outer-.36*(outer-inner)
   dep=.003+.043*sin(pi*t)
   rings.append([(s*x,y,z)for x,y in [(inner,-dep*.45),(mid,-dep),(.5*(outer+mid),-dep*.72),(outer,0),(.5*(outer+mid),dep*.72),(mid,dep),(inner,dep*.45)]])
  m.loft(rings,['sea','plate','edge','edge','plate','sea','brass'],True)
  for b in (-1,1):
   silk(m,[(0,b*.016,.737),(.112*s,b*.017,.716),(.183*s,b*.016,.647),(.194*s,0,.534)],[.041,.033,.027,.003],'gold',5,9)
   silk(m,[(0,0,.818),(.112*s,b*.015,.819),(.204*s,b*.012,.88),(.207*s,0,.958)],[.04,.031,.023,.002],'gold',5,8)
   silk(m,[(.081*s,b*.034,.786),(.146*s,b*.022,.809),(.192*s,b*.026,.766),(.142*s,b*.035,.742),(.133*s,b*.034,.776)],[.018,.016,.013,.008,.001],'plate')
   for j in range(7):
    a=j/6*1.24-.62
    x=.224-.148*a*a+.027*a
    z=.745+.293*a
    m.gem((s*x,b*(.043-.024*a*a),z),(.015,.006,.026),'ghost' if j%2==1 else 'gold',4)
  m.gem((0,.042*s,.763),(.105,.029,.16),'steel',8)
  bezel(m,0,.074*s,.764,.068,'ghost',s)
  for j in [-1,1]:
   silk(m,[(0,.076*s,.663),(.074*j,.075*s,.738),(.081*j,.064*s,.819),(.048*j,.044*s,.904)],[.009,.012,.008,.001],'gold',4)
 return m
def phoenix():
 m=Model('SabrePhenix',weapons)
 tang(m,.133,.151,'wine','ember')
 def X(z):return .41*(z-.46)**2+.075*max(z-.94,0)*5
 rows=[(X(z),z,w,d)for z,w,d in [(.121,.055,.018),(.208,.083,.032),(.331,.059,.023),(.508,.062,.025),(.704,.078,.026),(.823,.093,.027),(.949,.098,.029),(1.047,.062,.018),(1.113,.001,.001)]]
 blade(m,rows,'wine','copper')
 for b in (-1,1):
  silk(m,[(x-.24*w,b*(d+.001),z)for x,z,w,d in rows[1:]], [.009,.007,.006,.009,.008,.007,.004,.001],'gold',4)
  silk(m,[(x+.12*w,b*(d+.001),z)for x,z,w,d in rows[1:]], [.007,.006,.004,.01,.01,.009,.006,.001],'ember',4)
  for i in range(5):
   z=.482+i*.094;x=X(z)
   silk(m,[(x-.017,.026*b,z-.023),(x-.035,.025*b,z+.035),(x+.003,.029*b,z+.087)],[.002,.009,.001],'sun',4)
  for s in (-1,1):
   for j in range(5):
    x=(.033+j*.025)*s;z=.128+.012*j
    m.prism([(x,z),(x-.032*s,z+.051),(x+(.019+j*.015)*s,z+.13+.019*j),(x+.018*s,z+.067),(x+.027*s,z+.034)],b*(.037-.004*j),.014,'gold' if j%2==0 else 'red')
    silk(m,[(x,z*0+b*.051,z+.019),(x+.014*s,b*.044,z+.059),(x+(.017+j*.013)*s,b*.023,z+.117+.018*j)],[.003,.008,.0009],'flame' if j==2 else 'sun',3)
  bezel(m,.009,b*.054,.18,.05,'ember',b)
  silk(m,[(0,.025*b,.165),(-.113,.015*b,.136),(-.158,.006*b,.061),(-.119,0,-.093),(-.018,0,-.167)],[.021,.018,.016,.013,.007],'gold',4)
 for j in range(5):
  z=.717+j*.062;x=X(z)+.055
  m.prism([(x-.024,z-.027),(x+.036,z+.041),(x+.115,z+.155),(x+.016,z+.063)],0,.015,'gold' if j%2==0 else 'red')
 return m

def heart():
 m=Model('AstrolabeEscale',props)
 m.gem((0,0,0),(.108,.105,.197),['ghost','ice','teal','ghost'],7)
 for j in range(2):
  t0=pi*.5*j
  for s in (-1,1):
   silk(m,[(cos(t0)*x*s,sin(t0)*x*s,z)for x,z in [(0,-.235),(.095,-.162),(.158,.001),(.129,.106),(.069,.183),(0,.212)]],[.017,.012,.008,.01,.004,.001],'gold')
 for s in (-1,1):
  cyl(m,.184*s,.026,.045,'brass')
  m.gem((0,0,.224*s),(.033,.033,.059),'gold',9)
 for j in range(2):
  def pt(t):return (.193*cos(t),.197*sin(t),(.074*sin(t)+.031*cos(t))*(-1 if j else 1))
  m.tube([pt(t)for t in angles(40)+[tau]],[.0075]*41,'sun' if j else 'gold')
  for t in angles(8):
   if j and abs(sin(t))<.4:continue
   m.gem(pt(t),(.021,.017,.041),'ice' if j else 'gold')
 return m
def vial():
 m=Model('RoseeLunaire',props)
 m.shape([(0,0,z,r,r)for z,r in [(-.189,.071),(-.172,.092),(-.124,.126),(-.057,.144),(.022,.115),(.066,.049),(.155,.043)]],['jade','jade','sea','teal']*4,16)
 m.shape([(0,0,z,r,r)for z,r in [(-.122,.13),(-.078,.143),(-.052,.147),(-.028,.138)]],'teal',20)
 for z,r,h,k in [(-.188,.084,.026,'brass'),(-.172,.095,.013,'sun'),(.077,.061,.024,'gold'),(.126,.059,.02,'gold'),(.185,.043,.114,'oak'),(.156,.065,.028,'brass'),(.215,.054,.021,'gold')]:cyl(m,z,h,r,k)
 m.gem((0,0,.241),(.042,.04,.05),'ghost',9)
 for t in angles(8):
  silk(m,[(cos(t)*r,sin(t)*r,z)for r,z in [(.082,-.18),(.132,-.118),(.149,-.048),(.124,.021),(.056,.077)]],[.013,.009,.005,.009,.014],'gold')
  m.gem((.144*cos(t),.144*sin(t),-.054),(.016,.016,.034),'ghost' if sin(t)**2>.4 else 'sun')
 for j in range(2):
  a=j*pi
  for i in range(6):
   t=a+i*.19
   m.gem((.061*sin(t),.061*cos(t),.082-i*.004),(.015,.016,.049),'leaf' if i%2 else 'jade')
 return m
def watch(dial):
 m=Model('BoussoleMarin' if dial else 'MedailleGuet',props)
 for y,r,t,k in [(0,.179,.061,'brass'),(0,.164,.079,'gold'),(0,.147,.088,'navy' if dial else 'wine')]:
  m.beam((0,-t*.5,0),(0,t*.5,0),r,k,n=40)
 for b in (-1,1):
  for r in [.132,.156,.177]:circ(m,0,b*.043,0,r,r,.006,'sun' if r==.156 else 'gold')
  for i,t in enumerate(angles(36)):
   x=cos(t);z=sin(t)
   if i%3==0:m.gem((x*.166,b*.047,z*.166),(.011,.013,.012),'ice' if dial else 'sun')
   m.beam((.126*x,b*.047,.126*z),((.105 if i%3==0 else .116)*x,b*.047,(.105 if i%3==0 else .116)*z),.0027,'sun',n=5)
  if dial:
   m.sun(0,b*.052,0,.101)
   for s in [-1,1]:
    m.prism([(s*.036,-s*.014),(-s*.036,s*.014),(s*.047,s*.146)],b*.068,.012,'red' if s>0 else 'ice')
   bezel(m,0,b*.073,0,.022,'ghost',b)
  else:
   m.prism([(-.085,.057),(0,.109),(.085,.057),(.078,-.043),(0,-.117),(-.078,-.043)],.057*b,.019,'gold')
   m.prism([(-.068,.048),(0,.089),(.068,.048),(.058,-.04),(0,-.09),(-.058,-.04)],.071*b,.011,'iron')
   m.sun(0,.085*b,.004,.057)
   bezel(m,0,.094*b,.002,.023,'ember',b)
 circ(m,0,0,.223,.048,.051,.011,'gold')
 cyl(m,.18,.032,.042,'brass')
 if not dial:
  for s in [-1,1]:
   m.prism([(.116*s,-.106),(.037*s,-.149),(.071*s,-.264),(.103*s,-.222),(.167*s,-.235)],0,.032,'red')
   m.beam((.056*s,-.017,-.163),(.077*s,-.017,-.233),.005,'sun')
 return m
def stand():
 m=Model('EtabliDesMarees',props)
 for s in [-1,1]:
  x=.986*s
  m.box((x,0,.084),(.203,.792,.161),'oak')
  for y in [-.323,.323]:m.box((x,y,.088),(.211,.075,.174),'brass')
  m.box((x,0,1.016),(.133,.161,1.953),'wood')
  for y in [-.3,.3]:m.beam((x,y,.102),(x,0,.702),.076,'oak',n=7)
  for z in [.181,.536,1.252,1.828,1.991]:m.box((x,0,z),(.165,.184,.078),'brass')
  m.gem((x,0,2.098),(.081,.081,.121),'gold')
 for z in [.479,1.263,1.915]:
  m.box((0,0,z),(2.245,.122,.133),'oak')
  for s in [-1,1]:
   m.box((0,s*.064,z),(2.248,.01,.021),'brass')
   for j in range(-5,6):m.egg((j*.199,s*.07,z),(.015,.01,.015),'gold',7,4)
 for j,k in enumerate(['navy','sea','wine']):
  x=(j-1)*.605
  m.prism([(x-.265,1.863),(x+.265,1.863),(x+.265,.359),(x,.16),(x-.265,.359)],0,.046,k)
  for s in [-1,1]:
   p=[(x+s*.239,.045,1.879),(x+s*.239,.045,.367),(x,.045,.201)]
   m.tube(p,[.009]*3,'gold')
   m.beam((x+s*.055,.045,.554),(x+s*.061,.262,.554),.027,'brass')
   m.beam((x+s*.061,.262,.554),(x+s*.061,.262,.611),.026,'gold')
   m.beam((x+s*.084,.047,1.241),(x+s*.081,.245,1.241),.018,'brass')
  m.sun(x,.084,.342,.063)
  for t in range(5):m.gem((x+(t-2)*.094,.082,1.913),(.024,.012,.042),'sun' if t!=2 else 'ghost')
 return m
arsenal=[dawn(),tide(),phoenix()]
if os.getenv('PASS')=='reliques':
 lots=[heart(),vial(),watch(True),watch(False),stand()]
 for m in arsenal+lots:done(m)
 for i,m in enumerate(arsenal):scene_assets[m.name][0].location=((i-1)*.605,.172,.606)
 for i,m in enumerate(lots[:4]):scene_assets[m.name][0].location=((i-1.5)*.49,.761,.32)
 save_blend('Reliquaire')

