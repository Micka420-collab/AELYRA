# Oréa | Variétés du quai, pivots au niveau du sol, tailles réelles en mètres.
# Tronc sinueux, collet, contreforts, racines, mousse, polypores et rameaux.
def point(t,r,z):return Vector((r*cos(t),r*sin(t),z))
def curve(values,q):
 a=q*(len(values)-1);i=min(int(a),len(values)-2);t=a-i
 v0,v1,v2,v3=[values[max(0,min(i+j,len(values)-1))]for j in (-1,0,1,2)]
 return (v1*2+(v2-v0)*t+(v0*2-v1*5+v2*4-v3)*t*t+(-v0+3*v1-3*v2+v3)*t*t*t)*.5
def limb(pts,radii,k='bark',cnt=9,sections=7):
 m.tube([curve(pts,i/sections)for i in range(sections+1)],[max(.001,curve(radii,i/sections))for i in range(sections+1)],k,cnt,True)
def leaflet(st,vec,side,w,k,vein=False):
 name='ramure_'+k
 if name not in mats:
  obj=mats[k].copy();obj.name=name;mats[name]=obj
 # Rameau courbe possédant ses propres coordonnées pour le masque nervuré.
 i=len(m.v);a=st-vec*.19;v=vec*1.41;offset=side*w*1.327
 for j,xy in enumerate([(0,.5),(.119,.012),(.119,.988),(.664,0),(.664,1),(1,.5),(.495,.5)]):coords[i+j]=xy
 m.add([a,a+.119*v-offset,a+.119*v+offset,a+.664*v-offset,a+.664*v+offset,a+v,a+v*.495+Vector((0,0,.043))],
       [(0,1,6),(0,6,2),(1,3,6),(2,6,4),(3,5,6),(4,6,5)],name,True)
def exportTree():
 m.assemble();o=scene_assets[m.name][0]
 unwrap(o);mesh=o.data;uv=mesh.uv_layers[0]
 for loop in mesh.loops:
  if loop.vertex_index in coords:uv.data[loop.index].uv=coords[loop.vertex_index]
 fbx(m.name,o)
 print(m.name,len(coords)//7,'rameaux',flush=True)
coords={}
def bloom(loc,f,col):
 for t in angles(5):
  m.egg(loc+point(t,.035*f,.01*f),(.031*f,.034*f,.022*f),col,5,3)
 m.egg(loc+Vector((0,0,.032*f)),(.027*f,.027*f,.021*f),'flower',6,3)
def trunk(big):
 iv=U(-.45,.31)
 core=[Vector(v) for v in [(0,0,-.076),(.128,.061,.49),(.062,.132,1.036),(-.172,.119,1.806),(-.216,.074,2.77),(.35,-.11,4.267),(.19,.178,5.62),(-.338,.312,6.18)]]
 radii=[.94,.732,.592,.519,.467,.341,.192,.023]
 def wood(q,t,extra=.0):
  a=t+q*.48+.148*sin(q*9+iv)
  return curve(core,q)+point(a,curve(radii,q)*(1.+.117*sin(t*9-q*3.51)+.058*sin(t*14.+q*14.64)) +extra,0)
 m.loft([[wood(j/31,t)for t in angles(46)]for j in range(32)],'bark',True)
 for j,t in enumerate(angles(33)):
  z=U(.372,.93)
  q=[z*i/19 for i in range(20)]
  m.tube([wood(u,t+.022*cos(17*u+t),.004)for u in q],[U(.021,.077)*max(0.,1.-u/z)**.54+.002 for u in q],pick(['wood','bark','leather','bark']),6,True)
  if j%3==0:
   limb([wood(.02,t,.03),wood(.156,t+.226,.048),wood(.313,t+.389,.054),wood(.501,t+.108,.034)],[.049,.057,.024,.002],'moss',6,13)
   for i in range(19):
    u=U(.07,.62)
    st=wood(u,t+U(-.09,.34),.074)
    m.leaf(st,st+point(t+U(-1.3,1.3),U(.125,.263),U(-.182,.035)),.063,pick(['leaf','spring','fern']))
 for i,t in enumerate(angles(10)):
  r=U(1.34,2.51)
  pts=[wood(.294,t,-.14),wood(.122,t,.067),point(t+.19,r*.71,.178),point(t+.07,r*.896,.063),point(t+.123,r,.028)]
  limb(pts,[.131,.264,.16,.058,.007],pick(['bark','wood']),9,13)
  limb([pts[1],pts[2],point(t-.13,r*.815,.054),point(t-.253,r*.874,.005)],[.143,.107,.041,.002],'bark')
  for l in range(4):
   q=U(.43,.88)
   pos=curve(pts,q)+Vector((0,0,.148*(1-q)))
   m.egg(pos,(.155,.124,.1),'moss',8,4)
 # Cicatrisation en relief et trou de pic
 for j,(t,u) in enumerate([(4.24,.302),(2.061,.511),(.36,.195)]):
  a=wood(u,t,.091);n=point(t+.27,1,0);r=point(t+.27+pi/2,1,0)
  for i in range(3):
   path=[a+r*(cos(phi)*(.146+.029*i))+n*(.079-.026*i+.014*sin(phi*4))+Vector((0,0,(.224+i*.043)*sin(phi))) for phi in angles(20)+[tau]]
   m.tube(path,[.024]*21,'oak' if i==1 else 'bark',6)
  m.beam(a-n*.086,a+n*.045,.162,'leather',.129,12)
 for j in range(9):
  t=4.657+.41*sin(j*.64)
  a=wood(.122+.019*j,t,.073)
  r=U(.088,.169)
  m.egg(a,(r,r*.843,.043),'bone',9,4)
  m.egg(a+Vector((0,0,.023)),(r*.97,r*.842,.044),'hide',9,4)
 return core
def undergrowth():
 # Petits massifs de fougères, champignons et primevères
 for j,t in enumerate(angles(13)):
  center=point(t,U(.862,1.468),.038)
  for i in range(14):
   a=U(0,tau)
   st=center+point(a,U(.033,.267),0)
   m.leaf(st,st+point(a,U(.188,.413),U(.104,.382)),U(.033,.073),pick(['sage','fern','leaf','olive']))
   if i%7==1:
    p=st+point(a,.124,U(.193,.477));m.beam(st,p,.012,'pine',n=5)
    bloom(p,U(.72,1.297),pick(['rose','daisy','petal','lav']))
  if j%3==1:
   for h in range(4):
    a=point(t+.161*h,U(1.23,1.63),.042)
    r=U(.07,.137)
    b=a+Vector((.03,.024,r*1.52))
    m.beam(a,b,r*.44,'ivory',.31*r)
    m.egg(b,(r,r,.465*r),'bone',9,4)
    m.egg(b+Vector((0,0,r*.244)),(r*1.073,r*1.073,.691*r),pick(['rose','red','hide']),10,5)
    for k in angles(6):m.egg(b+point(k,.72*r,.751*r),(.012,.012,.008),'ivory',5,3)
  if j%3==2:
   for l in range(6):
    a=t+U(-1.421,1.421)
    path=[center,center+point(a,.126,.346),center+point(a,.382,.447),center+point(a,.665,.287)]
    limb(path,[.014,.011,.007,.002],'fern',4)
    for i in range(7):
     fl=.267+.089*i;start=curve(path,fl)
     for s in (-1,1):
      m.leaf(start,start+point(a+s*.967,.219-.016*i,.044),.037,'leaf' if i<4 else 'spring')
def botanical(name,kind,seed):
 global m
 random.seed(seed)
 coords.clear();m=Model(name,plants)
 core=trunk(kind);undergrowth()
 variants=[
 (['fern','pine','moss','leaf'],['leaf','spring','lichen','olive'],['spring','lime','lichen','reed']),
 (['leaf','sage','fern','pine'],['sage','moss','spring','leaf'],['petal','rose','daisy','lav']),
 (['sage','fern','leaf','pine'],['leaf','fern','spring','sage'],['lime','spring','leaf','lichen']),
 (['moss','olive','leaf','hide'],['reed','flower','lichen','olive'],['reed','flower','sun','warm'])
 ][kind]
 for i,t in enumerate(angles(10 if kind!=3 else 14)):
  a=U(.33,.588);reach=U(2.84,4.42);h=U(4.34,6.118)
  if i%4==0:reach*=.586;h+=1.234
  c=curve(core,a)
  path=[c,c+point(t,.654,.422),point(t-.264,reach*.568,h-1.339),point(t-.095,reach*.843,h-1.089),point(t,reach,h)]
  limb(path,[.253,.205,.152,.096,.021],'bark',10,16)
  for r in [-.873,.186,1.013]:
   pts=[curve(path,q)+point(t+r*pi/2,.132*(1-q),.067*(sin(r)+.275))for q in [.11,.301,.463,.674,.841]]
   limb(pts,[.042,.046,.048,.024,.006],'wood',6,8)
  for j in range(5):
   b=path[-1]+point(t+1.236*j,U(.354,1.269),U(-.381,.757))
   branch=curve(path,.484+j*.087)
   link=b.lerp(branch,.374)+point(t,.042,-.205)
   limb([branch,link,b],[.102,.067,.013],'wood',6,6)
   # Petits volumes imbriqués. Le feuillage du dessous est plus froid.
   for k in range(7):
    phase=U(0,tau);cl=U(-.866,1.031)
    start=b+point(phase,U(.163,1.153),.726*cl)
    m.beam(b,start,.029,'bark',.006,5)
    f=U(.72,1.238)
    tone=variants[2 if cl>.45 else (1 if cl>-.25 else 0)]
    pigment=pick(tone)
    for l in range(23):
     ang=U(0,tau);axis=point(ang,1,U(-1.08,.835))
     base=start+axis*f*U(-.153,.519)
     side=point(ang+pi/2,1,U(-.741,.746))
     leaflet(base,axis*U(.284,.586)*f,side,U(.087,.187)*f,pigment if l%3 else pick(tone))
    if kind==1 and k==2:bloom(start+point(0,0,-.229),2.218,pick(['daisy','petal','rose']))
    if kind==2 and k==3:
     for step in range(3):
      fruit=start+point(U(0,tau),U(.15,.43),-.33)
      m.beam(start,fruit,.007,'oak',n=4)
      m.egg(fruit,(.091,.089,.111),'rose' if j%3 else 'warm',8,4)
   if (kind==2 and j%2==0) or j==2:
    a=b
    h1=U(.5,1.553) if kind!=2 else U(1.42,2.984)
    branch=[a,a+point(t,.201,-h1*.321),a+point(t-.45,.26,-h1*.62),a+point(t,.154,-h1)]
    limb(branch,[.022,.015,.013,.003],'pine',4)
    for v in range(16):
     loc=curve(branch,v/16)
     m.leaf(loc,loc+point(t+(-1)**v,.198,-.245),.078,pick(variants[1]))
 exportTree()
for row in [('CheneFeuille',0,741),('AmandierFleurs',1,351),('PommierFruits',2,45),('ArbreSolaire',3,801)]:botanical(*row)
save_blend('Ramures')

