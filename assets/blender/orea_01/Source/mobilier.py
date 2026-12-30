"""Mobilier du quartier des Marées | PASS=mobilier avec atelier2.py.
Objets isolés dédiés à l'aménagement. Face +Y, axe Z, origine centrée sur la
base. Largeur, profondeur et hauteur en mètres, communes à la grille de jeu.
Les matières sea et teal sont réservées aux accents de la propriété.
"""
random.seed(147)
dims = {
 'TableCorail':(1.04,.62,.56), 'FauteuilAstre':(.70,.69,1.08),
 'BahutPhare':(.93,.43,.84), 'BibliothequeSel':(1.04,.40,1.87),
 'TapisSoleil':(1.55,1.10,.026), 'TropheeCerf':(.49,.32,.71),
 'JardiniereIris':(.62,.38,.72), 'BougeoirRoy':(.24,.21,.38),
 'SouperMarin':(.35,.31,.21), 'HarpeMarees':(.59,.38,1.22),
 'AtlasOuvert':(.40,.28,.09), 'BanniereRoyale':(.80,.10,1.40),
 'LustreRoy':(.50,.50,.60)}
sg=(-1,1)
def start(n):
 global m
 m=Model(n,props)
def pack():
 # Les objets s'alignent EXACTEMENT sur le plan d'appui, même après l'export.
 size=dims[m.name]
 xyz=list(zip(*m.v))
 lo=list(map(min,xyz)); hi=list(map(max,xyz))
 coef=[size[j]/(hi[j]-lo[j]) for j in range(3)]
 assert all(.63<c<1.53 for c in coef),(m.name,coef)
 m.v=[tuple((v[j]-lo[j])*coef[j]-(size[j]*.5 if j<2 else 0.) for j in range(3)) for v in m.v]
 assert set(m.c)<=set(palette)
 assert 'sea' in m.c and 'teal' in m.c, m.name
 ob=done(m)
 ob['modele']=m.name
 ob['dimensions_placement_m']=list(size)
 ob['accents']='sea, teal'
 assert all(abs(info[-1]['dimensions_m'][j]-size[j])<.001 for j in range(3))
 print('Orea',m.name,info[-1]['triangles'],'triangles',len(set(m.c)),'matières',flush=True)
def box(x,y,z,w,d,h,k='wood',a=0):m.box((x,y,z),(w,d,h),k,a)
def rod(a,b,r,k='gold',r2=None,n=7):m.beam(a,b,r,k,r2,n)
def band(p,r,k='gold',n=6):
 m.tube(p,[r]*len(p) if isinstance(r,(int,float)) else r,k,n)
def circ(x,y,z,r,d,k='gold',front=False,N=20):
 band([(x+r*cos(a),y if front else y+r*sin(a),z+r*sin(a) if front else z)for a in angles(N)+[tau]],d,k,5)
def turn(x,y,z,profile,k,n=12):
 m.shape([(x,y,z+dz,r,r)for dz,r in profile],k,n)
def rect(w,d,r,steps=2):
 # coins arrondis des moulures, panneaux et coussins
 r=min(w*.499,d*.499,r)
 return [(s*(w*.5-r)+r*cos((j+i/steps)*pi*.5), t*(d*.5-r)+r*sin((j+i/steps)*pi*.5))
         for j,(s,t)in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))for i in range(steps+1)]
def piece(x,y,z,w,d,h,r,k,face=False,b=.004,steps=2):
 # pièce massive moulurée, sur plan du sol ou en façade
 b=min(b,h*.425,r*.75,w*.26,d*.26)
 def path(l,v):
  return [(x+u,y+v,z+j) if face else (x+u,y+j,z+v) for u,j in rect(w-2*l,d-2*l,r-l,steps)]
 m.loft([path(l,v) for l,v in [(b,-h/2),(0,-h/2+b),(0,h/2-b),(b,h/2)]],k)
def stud(x,y,z,r=.012,k='gold'):m.egg((x,y,z),(r,.56*r,r),k,7,3)
def raye(x,y,z,r,axis=0.,face=False):
 # Rose des vents à quatre pointes effilées bicolores.
 def pt(a,L,b=0,h=0):
  u=L*cos(a)-b*sin(a); v=L*sin(a)+b*cos(a)
  return (x+u,y+h,z+v) if face else (x+u,y+v,z+h)
 for i,a in enumerate(angles(8)):
  a+=axis
  e=pt(a,r*(.63 if i%2 else 1))
  left=pt(a,.19*r,-.16*r);right=pt(a,.19*r,.16*r)
  m.add([pt(a,.21*r,0,.026*r),left,e,right,pt(a,.07*r)],[(0,1,2),(0,2,3),(0,3,4,1),(4,3,2,1)],['gold','sun','brass','gold'])
 if face:stud(x,y+.002,z,.154*r,'teal')
 else:m.egg((x,y,z+.001),(.155*r,.155*r,.039*r),'teal',10,4)
def fourfeet(w,d,h):
 for s in sg:
  for t in sg:
   xx,yy=w*s,d*t
   m.shape([(xx+s*dx,yy+t*dx,z*h,r,r)for z,r,dx in [
     (0,.029,.017),(.11,.040,.016),(.24,.028,.002),(.52,.026,-.013),(.78,.046,-.003),(.9,.06,0),(1,.049,0)]],'wood',9)
   turn(xx+s*.016,yy+t*.016,0,[(0,.033),(.09*h,.042),(.14*h,.041)],'brass',9)
   turn(xx,yy,.8*h,[(0,.052),(.085*h,.062),(.12*h,.057)],'gold',9)

# Table corail. Le plateau et les baguettes d'incrustation affleurent ensemble.
start('TableCorail')
fourfeet(.418,.209,.435)
for s in sg:
 box(s*.414,0,.433,.064,.47,.108)
 p=[(-.429,.378),(-.429,.482),(.429,.482),(.429,.378),(.275,.423),(.13,.41),(0,.357),(-.13,.41),(-.275,.423)]
 m.prism(p,.222*s,.065,'wood')
 band([(u,.256*s,v+.012)for u,v in p[3:]],.006,'brass')
 for u in (-.406,0,.406):
  m.gem((u,.256*s,.426),(.033,.016,.045),'gold')
  m.gem((u,.269*s,.426),(.017,.011,.029),'teal')
 for j in sg:
  band([(j*.42,.26*s,.411),(j*.374,.26*s,.392),(j*.306,.26*s,.353),(j*.263,.26*s,.351),(j*.24,.26*s,.376),(j*.261,.26*s,.386)], [.018,.017,.013,.012,.008,.003],'oak')
piece(0,0,.481,.984,.578,.045,.086,'wood')
piece(0,0,.503,1.021,.602,.015,.089,'gold')
piece(0,0,.528,1.04,.62,.045,.094,'oak',b=.008)
piece(0,0,.551,.981,.563,.009,.08,'brass')
piece(0,0,.555,.94,.523,.006,.062,'sea',b=.0015)
for s in sg:
 for t in sg:
  p=[(s*x,t*y,.558)for x,y in [(.044,.231),(.333,.231),(.418,.193),(.421,.142),(.395,.11),(.362,.109),(.349,.133),(.368,.152)]]
  band(p,.0024,'gold',5)
  for j in range(3):
   u=.20+.038*j;v=.075-.019*j
   m.leaf((s*u,t*v,.558),(s*(u+.10),t*(v+.07-.03*j),.558),.01,'teal')
m.shape([(0,0,.556,.181,.181),(0,0,.5585,.181,.181)],'wood',32)
circ(0,0,.559,.183,.002,'gold',N=36)
raye(0,0,.559,.215)
pack()

# Siège coquille. Dossier à cinq cannelures, feuillage de laurier et accoudoirs sculptés.
start('FauteuilAstre')
fourfeet(.251,.22,.337)
piece(0,0,.342,.622,.59,.071,.089,'wood')
piece(0,0,.366,.63,.604,.019,.083,'gold')
def cushion(x,y,z,w,d,h,r,k,face=False):
 layers=[]
 for l,v in [(.045,-h*.5),(.013,-h*.37),(0,-h*.11),(0,h*.12),(.018,h*.39),(.061,h*.5)]:
  layers.append([(x+u,y+v,z+j) if face else (x+u,y+j,z+v) for u,j in rect(w-l*2,d-l*2,max(.013,r-l),3)])
 m.loft(layers,k,True)
 path=[(x+u,y,z+j)if face else (x+u,y+j,z)for u,j in rect(w,d,r,4)]
 band(path+[path[0]],.005,'teal',5)
cushion(0,.026,.419,.567,.576,.117,.127,'sea')
piece(0,-.268,.702,.597,.61,.094,.116,'wood',True,.009)
cushion(0,-.191,.714,.524,.536,.119,.1,'sea',True)
for s in sg:
 band([(s*.27,-.264,.63),(s*.302,-.275,.891),(s*.246,-.275,.981),(s*.136,-.251,.994),(0,-.24,1.05)],[.045,.04,.034,.033,.031],'oak',9)
 m.tube([(s*.277,-.239,.339),(s*.292,-.235,.658),(s*.266,-.224,.865),(s*.226,-.229,.964),(0,-.21,1.035)],[.014,.016,.015,.011,.006],'gold',7)
 for t in sg:
  turn(s*.281,t*.23,.37,[(0,.042),(.037,.045),(.10,.027),(.134,.025),(.182,.043),(.225,.036)],'oak',10)
  turn(s*.281,t*.23,.421,[(0,.042),(.014,.042)],'brass')
 band([(s*.27,-.22,.683),(s*.29,-.084,.61),(s*.30,.054,.602),(s*.295,.209,.635),(s*.292,.263,.601),(s*.293,.245,.556),(s*.292,.2,.565)], [.038,.042,.044,.052,.045,.029,.009],'wood',10)
 band([(s*.26,-.193,.71),(s*.295,-.084,.64),(s*.309,.054,.636),(s*.303,.206,.677),(s*.311,.276,.631)],.008,'gold')
 for j in range(3):
  u=.105*j
  if j or s<0:band([(s*u*.42,-.128,.534),(s*u*.76,-.126,.70),(s*u*.94,-.132,.842),(s*u,-.147,.942-.022*j)],[.002,.004,.004,.002],'teal')
  for i in range(3):
   if j or s<0:stud(s*u*(.63+.136*i),-.126,.627+.105*i-.034*(j%2),.011)
 for i in range(5):stud(s*.28,.298,.36-.022*i,.006)
m.gem((0,-.208,1.025),(.052,.031,.055),'gold')
m.gem((0,-.179,1.025),(.028,.017,.037),'teal')
for j in range(11):stud((j-5)*.045,.308,.342,.008,'brass')
pack()

# Buffet du phare. Poignées mobiles suggérées par leurs gonds, tiroir et vantaux peints.
start('BahutPhare')
def pull(x,y,z,r):
 for s in sg:
  stud(x+s*.6*r,y,z,.29*r,'brass')
 band([(x+r*xx,y+u*r,z+v*r)for xx,u,v in [(-.60,0,0),(-.83,.20,-.26),(-.71,.31,-.62),(-.33,.44,-.91),(0,.44,-.92),(.33,.44,-.91),(.71,.31,-.62),(.83,.20,-.26),(.60,0,0)]],r*.132,'gold',7)
for s in sg:
 for t in sg:
  turn(s*.36,t*.137,0,[(0,.043),(.022,.048),(.052,.031),(.082,.045),(.10,.038)],'wood',9)
  turn(s*.36,t*.137,.012,[(0,.05),(.01,.05)],'brass',9)
piece(0,0,.108,.904,.405,.071,.036,'oak',b=.008)
piece(0,0,.147,.875,.398,.018,.028,'brass')
piece(0,-.013,.475,.837,.336,.643,.021,'wood')
for side in sg:
 x=.399*side
 piece(x,.171,.46,.069,.616,.049,.022,'oak',True)
 for j in sg:
  box(x+.015*j,.197,.47,.008,.008,.562,'gold')
 for z in [.176,.706,.762]:
  piece(x,.176,z,.088,.034,.064,.008,'brass',True)
 box(.423*side,-.012,.476,.017,.24,.53,'oak')
 box(.435*side,-.012,.476,.009,.217,.492,'sea')
 for b in sg:
  band([(.443*side,-.102,.297+.364*(b==1)),(.443*side,.08,.297+.364*(b!=1))],.006,'brass')
 # Cadre des deux portes
 x=.178*side
 piece(x,.166,.386,.34,.418,.042,.024,'oak',True)
 piece(x,.19,.386,.296,.374,.013,.028,'brass',True)
 piece(x,.199,.386,.273,.352,.012,.022,'sea',True)
 for b in sg:
  verts=[(x+.11*b,.207,.536),(x+b*.035,.208,.559),(x,.209,.512),(x+.07*b,.209,.476),(x+.096*b,.207,.465)]
  band(verts,.0045,'gold',5)
  for j in range(3):
   a=x+b*.108
   m.prism([(a,.246+.06*j),(x+.062*b,.268+.06*j),(x,.251+.06*j),(x+.059*b,.248+.06*j)],.207,.005,'teal')
 for z in [.232,.518]:
  piece(side*.327,.208,z,.099,.037,.018,.012,'brass',True)
  for off in sg:stud(side*.327+off*.035,.218,z,.006)
 stud(x,.213,.393,.059,'teal')
 raye(x,.247,.393,.075,face=True)
 stud(.074*side,.219,.505,.016,'gold')
 # Tiroirs à double anse
 piece(x,.171,.682,.345,.133,.037,.02,'oak',True)
 piece(x,.192,.682,.31,.095,.013,.02,'wood',True)
 pull(x,.206,.704,.053)
 for j in sg:m.gem((x+j*.119,.199,.681),(.013,.01,.022),'gold')
piece(0,0,.775,.881,.391,.028,.034,'wood')
piece(0,0,.791,.908,.415,.012,.034,'gold')
piece(0,0,.817,.93,.43,.045,.04,'oak',b=.008)
pack()

# Rayonnages de l'arpenteur. Dos reliés à nerfs, rouleaux, pierres de lecture et astrolabe.
start('BibliothequeSel')
piece(0,0,.058,1.017,.394,.116,.052,'wood')
piece(0,0,.116,1.029,.4,.03,.042,'brass')
for j in range(8):
 box((j-3.5)*.11,-.151,.887,.106,.028,1.556,'wood' if j%3 else 'oak')
for side in sg:
 x=.458*side
 piece(x,0,.923,.092,.339,1.61,.026,'wood')
 piece(x,.157,.92,.07,1.576,.063,.029,'oak',True)
 for u in sg:box(x+u*.018,.19,.923,.006,.005,1.495,'brass')
 for z in [.178,.88,1.634]:
  piece(x,.151,z,.091,.053,.08,.01,'gold',True)
  stud(x,.192,z,.015,'teal')
for i in range(5):
 z=.164+i*.36
 box(0,.01,z,.846,.31,.054,'wood')
 box(0,.17,z,.848,.023,.04,'oak')
 box(0,.184,z-.011,.84,.005,.006,'brass')
# Ne pas dépasser le volume utile, même lorsque les recueils sont décalés.
def spine(x,y,z,w,h,k):
 box(x,y-.103,z+h*.5,w-.012,.191,h-.015,'bone')
 for s in sg:box(x+s*(w/2-.0035),y-.10,z+h*.5,.007,.21,h,k)
 box(x,y,z+h*.5,w,.019,h,k)
 for dy in [.032,h-.032]:
  box(x,y+.012,z+dy,w,.006,.009,'brass')
 if h>.211:
  box(x,y+.012,z+h*.69,w*.73,.006,.048,'wood')
  box(x,y+.016,z+h*.696,w*.54,.003,.006,'gold')
  box(x,y+.016,z+h*.638,w*.44,.003,.005,'gold')
 else:
  m.prism([(x-.014,z+.083),(x,z+.105),(x+.014,z+.083),(x,z+.061)],y+.012,.004,'gold')
def stack(x,y,z,w,d,a,k):
 box(x,y,z+.024,w-.013,d-.01,.036,'bone',a)
 for b in [.003,.046]:box(x,y,z+b,w,d,.007,k,a)
 box(x-.49*d*sin(a),y+.49*d*cos(a),z+.025,w,.019,.05,k,a)
for i in range(4):
 z=.191+i*.36
 u=-.394 if i!=1 else -.046
 end=.057 if i==2 else (.148 if i==0 else .397)
 j=0
 while u+.053<end:
  width=min(end-u,U(.057,.092))
  spine(u+.5*width,U(.078,.149),z,width,U(.176,.279),['sea','wine','oak','navy','teal','wood'][(2*i+j)%6])
  j+=1;u+=width+.005
# Rouleaux de cabotage, liens et sceaux
for j,(x,z) in enumerate([(.227,.241),(.325,.241),(.277,.324)]):
 rod((x,-.087,z),(x,.121,z),.049,'bone',n=11)
 for r in [.031,.016]:circ(x,.122,z,r,.002,'oak',True,11)
 rod((x,.065,z),(x,.083,z),.051,'wine',n=11)
 m.gem((x,.13,z),(.011,.005,.014),'wine')
for j in range(3):stack(-.23,.017,.551+j*.051,.249,.18,[.088,-.109,.035][j],['wine','sea','navy'][j])
m.gem((-.23,.009,.747),(.057,.043,.074),'teal')
# Sphère armillaire de la Guilde
x=.232;z=1.061
turn(x,0,.911,[(0,.105),(.021,.11),(.035,.042),(.065,.031)],'brass',12)
m.egg((x,0,z),(.081,.081,.081),'sea',12,6)
for a in (pi*.5,.36,-.46):
 band([(x+.124*cos(t),.124*sin(t)*cos(a),z+.124*sin(t)*sin(a))for t in angles(24)+[tau]],.005,'gold',5)
for s in sg:rod((x+s*.119,0,z),(x+s*.057,0,z-.12),.009,'brass')
piece(0,0,1.688,1.04,.398,.084,.034,'oak')
piece(0,0,1.723,1.028,.393,.021,.022,'brass')
arch=[(s*x,z)for s in sg for x,z in ([(.455,1.722),(.296,1.745),(.138,1.81),(0,1.865)] if s<0 else [(.138,1.81),(.296,1.745),(.455,1.722)])]
m.prism(arch,.026,.26,'wood')
band([(x,.154,z)for x,z in arch],.009,'gold')
m.gem((0,.166,1.779),(.056,.026,.074),'teal')
for s in sg:
 for j in range(3):
  u=.077*j+.082
  stud(s*u,.161,1.78-.016*j,.014,'gold')
pack()

# Tissage de la maison solaire, galon polychrome et floches à la main.
start('TapisSoleil')
piece(0,0,.008,1.413,1.10,.016,.026,'sea',b=.003)
for inset,w,k in [(.016,.006,'teal'),(.038,.005,'sun'),(.107,.009,'teal'),(.129,.003,'sun')]:
 p=[(x,y,.017)for x,y in rect(1.41-inset*2,1.1-inset*2,.011,1)]
 band(p+[p[0]],w,k,4)
def patch(points,z,k,h=.0017):
 m.loft([[(x,y,j)for x,y in points]for j in (z-h,z)],k)
def angular(x,y,dx,dy,k,z=.019):
 patch([(x-dx,y),(x,y-dy),(x+dx,y),(x,y+dy)],z,k)
for s in sg:
 for j in range(29):
  y=(j-14)*.036
  a=(s*.69,y,.009)
  band([a,(s*.715,y-.004,.013),(s*U(.738,.772),y+U(-.009,.007),.004)],[.006,.010,.004],'rope' if j%3 else 'sun',5)
 for j in range(13):
  angular(s*.632,(j-6)*.076,.023,.031,'bone' if j%2 else 'gold')
 for j in range(15):
  angular((j-7)*.077,s*.477,.03,.021,'gold' if j%2 else 'bone')
 for t in sg:
  patch([(s*x,t*y)for x,y in [(.536,.39),(.175,.39),(.303,.32),(.381,.32),(.38,.244),(.489,.133)]],.018,'teal')
  raye(s*.456,t*.312,.02,.068)
  for j in range(3):angular(s*(.19+j*.095),t*(.311-.055*j),.046,.029,'gold')
for w,h,k,z in [(.531,.391,'gold',.018),(.517,.377,'teal',.019),(.448,.329,'sea',.02)]:angular(0,0,w,h,k,z)
for i,t in enumerate(angles(16)):
 x=.286*cos(t);y=.214*sin(t)
 angular(x,y,.017,.016,'sun' if i%2 else 'teal',.022)
circ(0,0,.022,.171,.002,'sun',N=32)
raye(0,0,.022,.247)
pack()

# Trophée du premier cerf de la Crête. Bronze, ramure de jade, sabots sculptés.
start('TropheeCerf')
def plinth(layers,k,x=0,y=0):
 m.shape([(x,y,z,rx,ry)for z,rx,ry in layers],k,16)
plinth([(0,.216,.145),(.019,.229,.157),(.047,.221,.145)],'wood')
plinth([(.047,.223,.149),(.059,.217,.141)],'gold')
plinth([(.059,.206,.136),(.103,.187,.117),(.117,.158,.103)],'sea')
plinth([(.115,.159,.103),(.126,.159,.103)],'brass')
plinth([(.124,.135,.091),(.167,.11,.092),(.213,.095,.089),(.298,.071,.075),(.371,.069,.079)],'brass',0,-.021)
m.shape([(0,y,z,rx,ry)for y,z,rx,ry in [(.102,.235,.039,.037),(.102,.261,.049,.048),(.086,.308,.064,.08),(.041,.359,.105,.093),(.011,.397,.106,.102),(-.012,.448,.091,.077),(-.017,.467,.044,.045)]],'gold',12,False)
for s in sg:
 def antler(path,widths,k='teal'):
  band([(x*s,y,z)for x,y,z in path],widths,k,8)
 antler([(.056,-.006,.4),(.081,-.034,.456),(.111,-.051,.487),(.173,-.091,.521),(.218,-.053,.581),(.243,-.026,.662)],[.028,.026,.021,.017,.013,.002])
 antler([(.105,-.051,.482),(.102,-.019,.564),(.126,.026,.638),(.12,.059,.703)],[.018,.016,.009,.001])
 antler([(.171,-.08,.522),(.201,-.033,.587),(.187,.021,.648)],[.013,.011,.002])
 antler([(.208,-.057,.573),(.222,-.095,.612),(.226,-.117,.681)],[.012,.008,.001],'gold')
 antler([(.105,-.019,.564),(.058,.002,.593),(.037,.017,.643)],[.012,.008,.001])
 antler([(.06,-.019,.433),(.079,-.034,.46)],[.029,.025],'sun')
 # Pavillon de l'oreille
 m.prism([(s*.063,.383),(s*.147,.414),(s*.192,.471),(s*.117,.459),(s*.063,.421)],.003,.028,'brass')
 m.prism([(s*.075,.399),(s*.14,.423),(s*.167,.454),(s*.109,.44)],.023,.014,'gold')
 m.egg((s*.071,.112,.359),(.018,.012,.014),'ink',8,4)
 stud(s*.068,.123,.36,.005,'sun')
 antler([(.045,.126,.391),(.077,.102,.382),(.102,.063,.366)],[.009,.007,.002],'sun')
 for j in range(5):
  xo=.024*j
  antler([(.058+.003*j,-.028,.371-j*.026),(.079+.005*j,.015,.305-j*.029),(.099+.008*j,-.031,.252-j*.024)],[.014,.021,.003],'sun' if j%2 else 'gold')
 m.prism([(s*.043,.152),(s*.105,.213),(s*.073,.181),(s*.043,.181)],.082,.014,'gold')
m.egg((0,.149,.259),(.041,.023,.024),'ink',10,5)
m.gem((0,.122,.412),(.019,.017,.034),'teal')
piece(0,.141,.066,.148,.053,.017,.009,'brass',True)
for j in range(5):stud((j-2)*.025,.151,.066,.007,'teal' if j==2 else 'gold')
pack()

# Vasque des iris. Fleurs en éventail, grandes feuilles retombantes et frise d'émail.
start('JardiniereIris')
plinth([(0,.213,.126),(.024,.225,.135),(.048,.211,.119),(.063,.174,.095)],'wood')
plinth([(.063,.176,.097),(.081,.194,.101),(.17,.254,.146),(.251,.284,.168)],'sea')
for z,rx,ry,h,k in [(.064,.188,.107,.017,'gold'),(.217,.28,.164,.015,'teal'),(.242,.295,.178,.035,'brass'),(.277,.3,.179,.01,'gold')]:
 plinth([(z,rx,ry),(z+h,rx,ry)],k)
plinth([(.27,.277,.157),(.29,.277,.157)],'bark')
for i,a in enumerate(angles(18)):
 p=[(rx*cos(a),ry*sin(a),z)for z,rx,ry in [(.079,.189,.098),(.15,.239,.14),(.225,.278,.165)]]
 band(p,[.011,.005,.009],'teal' if i%2 else 'gold',6)
 m.gem((.293*cos(a),.18*sin(a),.254),(.011,.011,.016),'teal')
# Feuilles ruban à nervure médiane
def iris_leaf(points,w,k):
 ps=[Vector(p)for p in points]
 u=(ps[-1]-ps[0]).cross(Vector((0,0,1))).normalized()
 rings=[]
 for p,r in zip(ps,[.13,.77,1,.54,.035]):
  rings.append([p+w*r*u,p+Vector((0,0,w*r*.22+.0006)),p-w*r*u,p-Vector((0,0,.001))])
 m.loft(rings,k,True)
for i,a in enumerate(angles(36)):
 h=U(.066,.24);x=.138*cos(a);y=.083*sin(a)
 r=U(.67,1.)
 iris_leaf([(x*q*r,y*q*r,z)for q,z in [(.62,.27),(.84,.298+h*.36),(1.24,.302+h*.88),(1.79,.27+h),(2.28,.29+h*(1 if i%3==0 else .19))]],U(.016,.03),['fern','leaf','spring','fern'][i%4])
for j,(x,y,z) in enumerate([(-.219,.02,.51),(-.146,-.107,.604),(-.09,.07,.558),(-.047,-.01,.677),(.064,-.09,.589),(.11,.087,.48),(.192,.027,.581),(.238,-.008,.435)]):
 band([(.72*x,.53*y,.27),(.81*x,.9*y,z*.79),(x,y,z)],[.008,.006,.003],'fern')
 for i,a in enumerate(angles(6)):
  k=['lav','petal','ivory'][j%3] if i%2 else ['amethyst','lav','petal'][j%3]
  v=Vector((cos(a),sin(a),0))
  iris_leaf([Vector((x,y,z+w))+v*f for w,f in [(-.016,0),(.003,.013),(.021,.028),(.014,.046),(-.011,.057)]],.018,k)
 for i,a in enumerate(angles(3)):
  p=(x+.013*cos(a),y+.013*sin(a),z+.035)
  rod((x,y,z),p,.002,'gold',n=5)
  m.egg(p,(.006,.006,.009),'sun',5,3)
pack()

# Bougeoir de voyage. Flamme bicolore, cire fondue et hanse en volute.
start('BougeoirRoy')
def candle(x,y,z,r,h,detail=True):
 # Le bourrelet supérieur dépasse la mèche d'un côté.
 m.shape([(x,y,z+q*h,w*r,w*r)for q,w in [(0,1),(.8,.96),(.994,.99),(1,.73),(.925,.58)]],'ivory',12 if detail else 8)
 if detail:
  for i,t in enumerate(angles(10)):
   u=x+.96*r*cos(t);v=y+.96*r*sin(t);h0=z+h*(.93-.54*U(.15,1)**2)
   rod((u,v,z+h*.97),(u,v,h0),.14*r,'ivory',r*.098,n=6)
   m.egg((u,v,h0),(.138*r,.14*r,.184*r),'ivory',6,3)
 rod((x,y,z+.92*h),(x-.057*r,y,z+h+.33*r),r*.075,'ink',n=6)
 m.shape([(x+a*r,y,z+h+r*q,r*w,r*w)for a,q,w in [(-.04,.21,.08),(.057,.42,.36),(.061,.78,.39),(-.12,1.14,.25),(-.17,1.39,.14),(.09,1.89,.013)]],'flame',8)
 if detail:
  m.gem((x,y+r*.32,z+h+r*.59),(.19*r,.129*r,.392*r),'sun')
x=-.017
turn(x,0,0,[(0,.077),(.009,.1),(.021,.103),(.034,.091),(.047,.053),(.064,.037)],'brass',20)
circ(x,0,.024,.098,.004,'gold')
turn(x,0,.046,[(0,.046),(.032,.036),(.044,.045),(.073,.03),(.097,.024),(.115,.048)],'sea',16)
for z,r in [(.051,.044),(.082,.045),(.16,.049)]:circ(x,0,z,r,.004,'gold',N=16)
for a in angles(8):
 m.gem((x+.036*cos(a),.036*sin(a),.092),(.01,.01,.024),'teal')
band([(x+.036,0,.055),(.062,0,.053),(.095,0,.079),(.105,0,.119),(.088,0,.154),(.056,0,.152),(.051,0,.135),(.068,0,.127)],[.012,.011,.012,.009,.008,.006,.004,.002],'gold',7)
turn(x,0,.158,[(0,.046),(.018,.074),(.029,.092),(.04,.088),(.041,.078),(.032,.066)],'brass',20)
circ(x,0,.198,.087,.004,'gold')
candle(x,0,.184,.04,.12)
pack()

# Le souper du marin. Assiette ourlée d'or, poisson au citron vert,
# tranche de pain incisée, pichet à anse et couverts d'étain.
start('SouperMarin')
x=-.038;y=.027
turn(x,y,0,[(0,.068),(.007,.079),(.015,.102),(.035,.129),(.041,.127),(.039,.108),(.019,.091),(.015,.07)],'ivory',28)
circ(x,y,.041,.126,.0026,'gold',N=28)
circ(x,y,.038,.108,.002,'teal',N=28)
for t in angles(16):m.egg((x+.116*cos(t),y+.116*sin(t),.042),(.004,.004,.002),'sea',6,3)
z=.041
m.egg((x-.006,y+.007,z),(.079,.033,.024),'teal',13,6)
m.egg((x-.066,y+.007,z),(.027,.031,.023),'sea',10,5)
m.egg((x-.074,y+.019,z+.019),(.007,.007,.004),'ivory',8,3)
m.egg((x-.075,y+.019,z+.022),(.004,.004,.002),'ink',7,3)
for s in sg:
 patch([(x+.049,y+.006),(x+.093,y+s*.028+.006),(x+.082,y+.006)],z+.008,'teal',.012)
for i in range(5):
 a=x-.035+.017*i
 band([(a-.008,y-.019,.053),(a+.004,y-.006,.064),(a+.009,y+.011,.066),(a+.002,y+.024,.06)],.0024,'sun',4)
for j in range(3):
 x1=x-.047+j*.039;y1=y+.047-.005*j;z1=.038+j*.006
 turn(x1,y1,z1,[(0,.023),(.006,.023)],'leaf',12)
 turn(x1,y1,z1,[(.006,.02),(.008,.02)],'lime',12)
 for a in angles(6):
  rod((x1,y1,z1+.009),(x1+.017*cos(a),y1+.017*sin(a),z1+.009),.0011,'ivory',n=4)
m.egg((x+.018,y-.054,.041),(.052,.026,.027),'oak',11,6)
for i in range(3):
 x1=x-.009+i*.023
 band([(x1-.006,y-.063,.062),(x1+.004,y-.053,.067),(x1+.011,y-.043,.062)],.003,'sun')
# Pichet et anneau de préhension
x=.109;y=-.091
turn(x,y,0,[(0,.034),(.01,.038),(.062,.054),(.088,.055),(.107,.048),(.127,.024),(.164,.019),(.177,.024),(.19,.023)],'sea',14)
for level,r in [(.015,.041),(.067,.055),(.104,.048),(.175,.024)]:
 circ(x,y,level,r,.003,'gold',N=16)
turn(x,y,.182,[(0,.017),(.027,.019)],'oak',10)
for t in angles(8):
 m.gem((x+.053*cos(t),y+.053*sin(t),.084),(.009,.009,.017),'teal')
band([(x-.043,y,.07),(x-.073,y,.089),(x-.078,y,.131),(x-.062,y,.157),(x-.021,y,.154)],[.01,.009,.008,.009,.011],'gold')
for k in range(2):
 x=.116+k*.035
 piece(x,.097,.005,.015,.101,.01,.006,'wood',b=.002)
 rod((x,.051,.005),(x,.005,.008),.004,'tin')
 if k:
  patch([(x-.006,.025),(x+.009,.025),(x+.01,-.029),(x-.006,-.047)],.008,'tin',.005)
 else:
  piece(x,.005,.008,.022,.024,.004,.004,'tin')
  for j in [-1,0,1]:
   rod((x+j*.008,.002,.008),(x+j*.008,-.029,.013),.0025,'tin',.0013,n=5)
 stud(x,.137,.008,.004)
pack()

# Harpe portative, volute d'écume à la clef et douze cordes métalliques.
start('HarpeMarees')
piece(0,0,.026,.59,.38,.052,.084,'wood',b=.009)
piece(0,0,.056,.575,.359,.015,.082,'gold')
piece(0,0,.077,.542,.312,.034,.072,'sea',b=.008)
board_start=len(m.v)
for s in sg:
 # Caisse de résonance en goutte, table de jeu, filets d'angle
 p=[(-.254,.088),(-.231,.095),(-.162,.26),(-.043,.522),(.033,.681),(.073,.796)]
 if s==1:m.prism([(-.281,.094),(-.114,.094),(-.04,.245),(.124,.765),(.087,.835),(.038,.762),(-.06,.567),(-.192,.264)],0,.159,'oak')
 band([(u,s*.087,z)for u,z in p],[.024,.019,.016,.014,.011,.009],'gold')
 band([(u,s*.081,z)for u,z in [(-.126,.101),(-.045,.285),(.064,.63),(.092,.781)]],[.014,.011,.008,.005],'wood')
 for j in range(3):
  u=-.167+.047*j;z=.201+.113*j;r=.034-.006*j
  circ(u,s*.084,z,r,.004,'brass',True,16)
  rod((u,s*.078,z),(u,s*.085,z),r*.80,'ink',n=13)
  m.gem((u,s*.089,z),(.009,.004,.017),'teal')
m.v[board_start:]=[(-x-.041,y,z)for x,y,z in m.v[board_start:]]
# Colonne torsadée
x=.215
turn(x,0,.092,[(0,.068),(.053,.072),(.118,.049),(.169,.052),(.21,.036),(.77,.034),(.816,.053),(.884,.05),(.955,.078)],'wood',12)
for h,r in [(.139,.074),(.219,.052),(.271,.051),(.883,.052),(.937,.055),(.984,.066)]:
 turn(x,0,h,[(0,r),(.014,r)],'gold',12)
for j in range(3):
 p=[]
 for i in range(32):
  a=tau*(j/3+1.6*i/31)
  p.append((x+.038*cos(a),.038*sin(a),.278+.587*i/31))
 band(p,.0055,'teal' if j==1 else 'brass',5)
# Cheviller en forme de vague
neck=[(-.135,.865),(-.093,.801),(-.021,.792),(.032,.838),(.088,.949),(.13,1.027),(.216,1.071),(.261,1.104),(.249,1.166),(.207,1.187),(.172,1.168),(.184,1.145)]
band([(u,0,z)for u,z in neck],[.032,.053,.056,.055,.06,.063,.071,.047,.044,.032,.024,.008],'sea',10)
for s in sg:
 band([(u,s*.049,z+.008)for u,z in neck[:-3]],[.004,.008,.009,.01,.009,.01,.013,.008,.005],'gold',6)
 raye(.212,s*.071,1.074,.061,face=True)
for j in range(12):
 u=-.097+.0241*j
 z=.794+.273*(.5+.5*sin(-1.49+3.03*j/11))
 base=.475-u*2.35
 rod((u,0,base),(u,0,z),.0031,'sun' if j%3 else 'gold',n=5)
 rod((u,-.071,z),(u,.071,z),.007,'brass',n=6)
 stud(u,.073,z,.008)
 # Les cordes aigües retombent sur la traverse qui rejoint la colonne.
band([(.161,0,.097),(.067,0,.319),(-.033,0,.565),(-.13,0,.784),(-.13,0,.849)],[.017,.02,.02,.022,.026],'gold',7)
for j in range(4):stud(-.055+.038*j,.16,.075,.009)
pack()

# Atlas du Navigateur. Couverture estampée, cahiers bombés et tracé de route en relief.
start('AtlasOuvert')
piece(0,0,.007,.4,.28,.014,.015,'sea',b=.003)
piece(0,0,.014,.39,.272,.008,.008,'gold',b=.0018)
rod((0,-.139,.021),(0,.14,.021),.019,'wood',n=12)
for v in [-.12,-.092,.092,.12]:
 rod((0,v-.004,.021),(0,v+.004,.021),.021,'gold',n=12)
def wave(u):
 return .043+.032*sin(abs(u)*pi/.214)+.007*abs(u)/.19
def paper(u,v,h=0):return (u,v,wave(u)+h)
def marks(path,r,k='wood',h=.003):
 band([paper(u,v,h)for u,v in path],r,k,4)
for s in sg:
 for j,k in enumerate(['sand','bone','sand','bone','ivory']):
  q=.19-.001*j;w=.128-.0007*j
  rings=[]
  for i in range(16):
   v=q*i/15*s
   z=.017+(j+1)*.2*(wave(v)-.017)
   b=.017+j*.2*(wave(v)-.017)
   rings.append([(v,-w,b),(v,-w,z),(v,w,z),(v,w,b)])
  m.loft(rings,k)
 for t in sg:
  marks([(s*(.014+i*.012),t*.113)for i in range(14)],.0011,'gold')
 for u in [.014,.17]:marks([(s*u,-.113),(s*u,.113)],.0011,'gold')
 # Trois feuilles cornées au niveau du pli.
 marks([(s*.005,-.121),(s*.005,.121)],.001,'sand')
# Tracé cartographique de l'archipel et amers
islands=[[(-.048,-.074),(-.066,-.028),(-.12,-.001),(-.117,.021),(-.133,.054),(-.091,.082),(-.044,.05),(-.033,.013),(-.052,-.014),(-.03,-.05)],[(-.145,-.079),(-.152,-.041),(-.119,-.024),(-.095,-.055),(-.116,-.099)]]
for island in islands:
 marks(island+[island[0]],.0019,'teal',.005)
for a,b in [(-.082,.041),(-.067,.023),(-.091,.022),(-.053,-.038),(-.117,-.048)]:
 marks([(a-.009,b+.007),(a,b-.012),(a+.009,b+.007)],.0013)
for j in range(10):
 x=-.09+.057*sin(j*.39);y=-.085+.015*j
 m.egg(paper(x,y,.007),(.0024,.0024,.0012),'wine',5,3)
for j in range(11):
 y=-.034+.011*j
 for x in range(3):
  t=.034+x*.044
  marks([(t,y),(t+.011,y),(t+U(.018,.034),y)],.0011,'wood')
for a in angles(8):
 marks([(.071,-.075),(.071+.029*cos(a),-.075+.029*sin(a))],.0012,'gold')
marks([(.071+.021*cos(a),-.075+.021*sin(a))for a in angles(20)+[tau]],.0015,'sea')
for j in range(3):marks([(.052+i*.011,.095-j*.006)for i in range(9)],.0013,'wine')
# Ruban
marks([(.015,-.11),(.019,-.048),(.024,.04),(.037,.12),(.04,.137)],.0036,'wine',.005)
pack()

# Bannière du dos-monde. L'animal et les tours sont tissés dans les plis du drap.
start('BanniereRoyale')
rod((-.37,-.005,1.235),(.37,-.005,1.235),.022,'wood',n=12)
for s in sg:
 rod((s*.344,-.005,1.235),(s*.365,-.005,1.235),.031,'brass',n=12)
 m.gem((s*.37,-.005,1.235),(.033,.03,.046),'gold')
 band([(0,-.013,1.367),(s*.083,-.013,1.353),(s*.306,-.008,1.235)],.007,'rope',6)
 for j in range(3):
  x=s*(.057+.104*j)
  piece(x,0,1.217,.063,.099,.063,.012,'sea',True)
  stud(x,.033,1.219,.011,'gold')
circ(0,-.009,1.367,.026,.008,'gold',True,14)
stud(0,-.004,1.367,.013,'teal')
def float_y(x,z):return .014*sin(x*38+z*.35)+.007*cos(x*18+z*2.7)
def fold(x,z,y=0):return (x,float_y(x,z)+y,z)
def hem(x):return .115+.225*abs(x)/.306
def stitch(path,r,k='gold',h=.016):
 pts=[]
 for a,b in zip(path,path[1:]):
  dx=b[0]-a[0];dz=b[1]-a[1]
  n=max(1,int(abs(dx)*46))
  pts.extend(fold(a[0]+dx*i/n,a[1]+dz*i/n,h)for i in range(n))
 pts.append(fold(*path[-1],h))
 band(pts,r,k,5)
# Drap doublé d'une contre-étoffe, suffisamment épais pour projeter son ombre.
rings=[]
for i in range(33):
 x=(i/16-1)*.306
 rings.append([fold(x,hem(x),-.006),fold(x,hem(x),.006),fold(x,1.2,.006),fold(x,1.2,-.006)])
m.loft(rings,'sea',True)
for s in sg:
 for off,r,k in [(.012,.008,'gold'),(.032,.004,'teal')]:
  stitch([(s*(.306-off),1.195),(s*(.306-off),.34),(0,.115+off)],r,k)
 for j in range(5):
  x=s*(.045+.048*j)
  if j%2==0:
   stitch([(x-.013,.356),(x,.392),(x+.013,.356),(x,.323),(x-.013,.356)],.004,'gold')
 for j in range(3):
  x=s*(.047+.1*j);z=hem(x)
  m.gem(fold(x,z-.029),(.013,.014,.052),'gold')
 for z in [1.124,1.147]:
  stitch([(0,z),(s*.289,z)],.004,'teal')
 for j in range(3):
  p=[(s*(.013+.018*i),.46+.031*j+.017*sin(i*.66))for i in range(14)]
  stitch(p,.005,'teal' if j!=1 else 'gold')
stitch([(.235*cos(a),.807+.24*sin(a))for a in angles(40)+[tau]],.005,'teal')
# Carapace et membres du colosse, horizon de la cité.
stitch([(-.172,.699),(-.138,.751),(-.07,.783),(0,.792),(.07,.782),(.144,.744),(.182,.699),(.095,.671),(-.067,.675),(-.172,.699)],.011,'sun',.023)
for s in sg:
 stitch([(s*.038,.785),(s*.063,.735),(s*.107,.68)],.006,'gold')
 stitch([(s*.075,.674),(s*.137,.601),(s*.097,.617),(s*.034,.675)],.009,'gold')
 stitch([(s*.071,.781),(s*.071,.872),(s*.099,.919),(s*.124,.872),(s*.124,.757)],.008,'sun')
 stitch([(s*.111,.862),(s*.168,.832),(s*.168,.74)],.006,'gold')
stitch([(-.036,.791),(-.036,.929),(0,1.008),(.036,.929),(.036,.791)],.009,'gold')
stitch([(.145,.714),(.192,.747),(.226,.745),(.248,.718),(.237,.693),(.178,.693)],.009,'sun')
stud(*fold(.216,.723,.026),.008,'ink')
stitch([(-.171,.705),(-.229,.73),(-.185,.681),(-.137,.681)],.007,'gold')
m.gem(fold(0,.728,.024),(.025,.01,.042),'teal')
for s in sg:
 stitch([(0,.114),(s*.01,.07),(s*.02,.021)],.009,'gold')
m.gem((0,.009,.054),(.016,.017,.054),'teal')
pack()

# Lustre de l'Escala. Volutes de bronze, coupe émaillée, larmes et bougies.
start('LustreRoy')
turn(0,0,.54,[(0,.022),(.021,.033),(.04,.068),(.06,.069)],'brass',16)
circ(0,0,.578,.067,.005,'gold')
for i in range(4):
 t=i*pi/2
 p=[(.019*cos(t)*cos(a),.019*sin(t)*cos(a),.535-.038*i+.027*sin(a))for a in angles(12)+[tau]]
 band(p,.004,'gold',5)
turn(0,0,.354,[(0,.031),(.027,.043),(.049,.031),(.068,.025)],'sea')
circ(0,0,.387,.043,.005,'gold')
turn(0,0,.086,[(0,.022),(.021,.061),(.03,.095),(.079,.134),(.117,.139),(.129,.13)],'sea',20)
for r,z,w,k in [(.065,.106,.007,'gold'),(.126,.157,.01,'brass'),(.138,.18,.011,'gold'),(.138,.21,.007,'brass')]:
 circ(0,0,z,r,w,k,N=24)
m.gem((0,0,.054),(.039,.039,.056),'teal',8)
for i,a in enumerate(angles(6)):
 def pol(r,z):return (r*cos(a),r*sin(a),z)
 if i%2==0:
  band([pol(.025,.392),pol(.067,.325),pol(.118,.243),pol(.133,.193)],.006,'gold')
 band([pol(.117,.155),pol(.149,.135),pol(.181,.133),pol(.206,.159),pol(.208,.19)],[.01,.012,.013,.012,.009],'brass')
 m.gem(pol(.167,.112),(.015,.015,.04),'teal')
 x,y,z=pol(.207,.18)
 turn(x,y,z,[(0,.016),(.018,.04),(.028,.044),(.036,.037)],'gold',10)
 candle(x,y,z+.029,.017,.068+(.008 if i%2 else 0),False)
pack()

# Galerie éditable. Le placement intervient après les exports centrés.
locations={
 'TableCorail':(0,.36,0),'FauteuilAstre':(-.99,.23,0),'BahutPhare':(1.02,-.35,0),
 'BibliothequeSel':(-1.04,-.66,0),'TapisSoleil':(.05,1.34,0),'TropheeCerf':(1.16,-.35,.84),
 'JardiniereIris':(1.78,-.31,0),'BougeoirRoy':(.39,.21,.56),
 'SouperMarin':(.076,.478,.56),'HarpeMarees':(1.08,.47,0),
 'AtlasOuvert':(-.266,.295,.56),'BanniereRoyale':(0,-.7,.45),
 'LustreRoy':(.573,-.134,1.49)}
assert set(locations)==set(dims)==set(scene_assets)
for n,p in locations.items():scene_assets[n][0].location=p
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active
  sp.overlay.show_overlays=False;sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True
  view=sp.region_3d
  view.view_location=(.14,.12,.87);view.view_distance=5.
  view.view_rotation=Vector((.37,-1,-.28)).to_track_quat('-Z','Y')
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/'MobilierDesMarees.blend'),compress=True)
