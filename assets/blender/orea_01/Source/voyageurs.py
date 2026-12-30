def traveler(name,elf=False,helm=False):
 m=Model(name,people)
 coat,trim,hair,shade=('pine','jade','snow','plate') if elf else (('wine','red','raven','iron') if helm else ('deep','blue','bark','leather'))
 width=.91 if elf else 1.
 m.bone('Root',None,(0,0,0))
 m.bone('Pelvis','Root',(0,0,.91))
 m.shape([(0,0,.765,.205,.135),(0,0,.85,.19,.148),(0,0,.974,.155,.115)],'leather')
 for s in (-1,1):
  x=s*.112
  m.bone('Cuisse'+str(s),'Pelvis',(x,0,.87))
  m.shape([(x,.015,.44,.071,.074),(x,.028,.54,.078,.09),(x,.009,.72,.096,.112),(x,0,.86,.093,.092)],'iron')
  for i in range(3):
   m.shape([(x+s*.031,.0,.63+i*.066,.104,.125),(x+s*.028,.0,.654+i*.066,.109,.13),(x+s*.013,0,.726+i*.066,.099,.111)],'steel' if i!=2 else 'leather',10,False)
   m.shape([(x+s*.03,0,.63+i*.066,.106,.128),(x+s*.031,0,.645+i*.066,.11,.13)],'brass')
  m.bone('Tibia'+str(s),'Cuisse'+str(s),(x,.025,.46))
  m.egg((x,.071,.468),(.086,.082,.099),'steel')
  m.gem((x,.147,.46),(.055,.016,.083),'gold')
  m.shape([(x,0,.078,.066,.085),(x,-.017,.2,.06,.073),(x,-.022,.33,.079,.087),(x,.01,.43,.076,.085)],'leather')
  for z,r in [(.15,.077),(.21,.068),(.345,.088),(.393,.088)]:
   m.shape([(x,-.01,z,r,r*1.14),(x,-.01,z+.022,r+.005,r*1.14+.005)],'brass' if z in (.21,.393)else 'hide')
  m.gem((x,.069,.29),(.064,.037,.164),'steel')
  m.bone('Pied'+str(s),'Tibia'+str(s),(x,0,.105))
  m.shape([(x,.06,.012,.082,.151),(x,.062,.047,.085,.157),(x,.07,.092,.084,.144),(x,0,.143,.071,.085)],'leather')
  m.shape([(x,.06,.003,.085,.153),(x,.063,.029,.087,.16)],'sable')
  m.egg((x,.146,.069),(.084,.083,.051),'steel',10,4)
 m.at('Pelvis')
 m.shape([(0,0,.89,.192,.147),(0,0,.98,.18,.141)],'hide')
 for z in [.884,.969]:m.shape([(0,0,z,.195,.149),(0,0,z+.014,.194,.149)],'gold')
 m.box((0,.149,.932),(.116,.032,.088),'gold');m.gem((0,.173,.934),(.034,.012,.038),'teal')
 for s in (-1,1):
  m.box((s*.19,.052,.864),(.09,.124,.136),'leather',s*.13);m.box((s*.19,.064,.896),(.099,.126,.038),'oak')
  m.egg((s*.19,.126,.887),(.013,.008,.013),'sun',7,4)
 m.bone('Torse','Pelvis',(0,0,.969))
 m.shape([(0,0,.936,.159,.119),(0,0,1.083,.174,.133),(0,0,1.264,.226*width,.145),(0,0,1.381,.236*width,.126),(0,0,1.442,.101,.1)],coat,16)
 for i in range(3):
  z=1.008+.06*i;r=.183+.015*i
  m.shape([(0,0,z,r,.138+i*.006),(0,0,z+.014,r+.008,.143+i*.006),(0,0,z+.083,r+.013,.142+i*.006)],'iron' if i%2==0 else 'steel')
 m.shape([(0,0,1.175,.213*width,.151),(0,.008,1.248,.242*width,.163),(0,.003,1.347,.25*width,.145),(0,0,1.4,.155,.115)],'steel',14,False)
 for s in (-1,1):
  m.tube([(s*.2,.087,1.384),(s*.12,.147,1.306),(0,.18,1.24)],[.018,.017,.029],'gold')
 m.gem((0,.183,1.266),(.049,.022,.072),'ghost')
 m.beam((0,0,1.364),(0,.014,1.555),.082,'face',.073)
 for s in (-1,1):
  x=s*.267*width;k=str(s)
  m.bone('Bras'+k,'Torse',(x,0,1.339))
  m.beam((x,0,1.35),(x+s*.044,0,1.055),.079,'iron',.067,10,True)
  for i in range(3):
   z=1.21+i*.057;r=(.104+i*.014)*width
   m.shape([(x+s*.032,0,z,r,.121+i*.013),(x+s*.032,0,z+.025,r+.004,.124+i*.013),(x+s*.017,0,z+.086,r*.84,.11+i*.012),(x,0,z+.122,r*.55,.08)],'steel' if i<2 else 'plate',10,False)
   m.shape([(x+s*.032,0,z,r+.003,.124+i*.013),(x+s*.032,0,z+.018,r+.005,.128+i*.013)],'gold')
  m.gem((x+s*.157,0,1.354),(.018,.049,.063),'gold')
  m.bone('Coude'+k,'Bras'+k,(x+s*.044,0,1.062))
  a=(x+s*.044,0,1.061);b=(x+s*.072,.093,.855)
  m.egg(a,(.073,.078,.084),'hide')
  m.beam(a,b,.081,'steel',.054,9)
  for t,r in [(.1,.088),(.3,.082),(.89,.065)]:
   p=Vector(a).lerp(Vector(b),t);m.beam(p,p+Vector((0,.009,-.022)),r,'gold' if t!=.3 else 'leather',r*.97,10)
  m.bone('Main'+k,'Coude'+k,b)
  x+=s*.073
  m.egg((x,.108,.808),(.062,.075,.08),'leather')
  for j in range(4):m.egg((x,.155,.774+j*.026),(.057,.043,.019),'hide',7,4)
  m.egg((x-s*.048,.135,.82),(.032,.032,.046),'leather',7,4)
  m.bone('Prise'+k,'Main'+k,(x,.127,.802))
 m.at('Torse')
 for j in range(3):
  m.shape([(0,0,1.346+j*.036,.213-.021*j,.159),(0,.001,1.389+j*.036,.219-.021*j,.168),(0,.008,1.427+j*.036,.162-.018*j,.139)],trim if j==1 else coat,14)
 m.bone('Tete','Torse',(0,.009,1.484))
 m.shape([(0,.066,1.486,.046,.054),(0,.047,1.51,.091,.092),(0,.025,1.59,.121,.121),(0,.016,1.665,.124,.122),(0,.011,1.733,.103,.106),(0,0,1.765,.066,.055)],'face',16)
 m.egg((0,.144,1.569),(.023,.026,.031),'warm',9,5)
 m.beam((-.033,.143,1.531),(.033,.143,1.531),.005,'blush')
 for s in (-1,1):
  m.egg((s*.049,.133,1.61),(.032,.012,.015),'ivory',10,5);m.egg((s*.046,.144,1.61),(.012,.006,.014),'sea',9,5)
  m.egg((s*.047,.15,1.61),(.006,.004,.008),'ink',8,4)
  m.beam((s*.021,.147,1.632),(s*.084,.118,1.644),.0085,shade,.006)
  m.egg((s*.12,0,1.59),(.025,.027,.046),'ear',9,5)
  if elf:m.beam((s*.119,0,1.589),(s*.198,-.026,1.68),.032,'face',.002)
  m.gem((s*.13,.011,1.539),(.011,.009,.031),'sun')
 m.egg((0,-.013,1.692),(.138,.155,.112),hair,15,8)
 m.egg((0,-.077,1.626),(.132,.093,.131),hair,13,7)
 for s in (-1,1):
  for i in range(5):
   m.tube([(s*.025,.026,1.78),(s*(.093+i*.009),.103-i*.038,1.706),(s*(.115+i*.001),.069-i*.042,1.589-i*.014)],[.041,.033,.007],hair if i%2 else shade,7)
 if helm:
  m.shape([(0,.008,1.62,.147,.163),(0,0,1.736,.149,.164),(0,0,1.814,.094,.116),(0,.019,1.843,.026,.033)],'steel')
  m.shape([(0,.008,1.627,.155,.172),(0,.008,1.659,.156,.172)],'gold')
  m.gem((0,.169,1.628),(.031,.025,.094),'gold')
  m.tube([(0,0,1.82),(0,-.074,1.975),(0,-.236,1.927),(0,-.337,1.656)],[.036,.068,.064,.006],'red')
 else:
  m.egg((0,-.155,1.741),(.093,.093,.097),hair,14,7)
  m.beam((0,-.125,1.717),(0,-.154,1.723),.081,'gold')
  if elf:
   for s in (-1,1):m.tube([(s*.109,-.067,1.681),(s*.14,-.018,1.501),(s*.138,.108,1.38),(s*.167,.16,1.16)],[.034,.04,.031,.003],'snow')
  else:
   m.shape([(0,.049,1.463,.043,.041),(0,.066,1.496,.085,.089),(0,.045,1.527,.098,.101)],'bark')
 m.bone('Cape','Torse',(0,-.139,1.414))
 def cloth(i,t):
  a=i/8
  return (a*(.21+.178*t),-.161-.218*t-.035*cos(3*a*pi+.5)*(.3+t)-.071*(1-a*a),1.421-.986*t+.104*t*abs(a)**2+.025*sin(8*a)*t)
 for j in range(10):
  for i in range(-8,8):
   v=[cloth(i,j*.1),cloth(i+1,j*.1),cloth(i+1,(j+1)*.1),cloth(i,(j+1)*.1)]
   m.add(v,[(0,1,2,3)],trim if (i in (-8,7) or j==9) else coat)
   if i in (-8,7)or j==9:
    a,b=(v[0],v[3])if i==-8 else ((v[1],v[2]) if i==7 else (v[0],v[1]))
    m.beam(a,b,.006,'gold',n=5)
 m.sun(0,-.322,1.118,.16)
 for s in (-1,1):
  m.beam((s*.198,-.178,1.39),(s*.046,-.293,1.311),.014,'gold',.009)
  m.egg((s*.185,-.207,1.382),(.039,.032,.039),'gold')
  m.gem((s*.184,-.235,1.382),(.02,.012,.026),'teal')
 def pose(t,kind):
  a=t*tau;wave=sin(a);run=kind=='Course';walk=kind=='Marche'
  speed=1 if run else .59 if walk else 0
  breath=.014*cos(a);z=(-.042+.043*cos(2*a))*speed+.005*wave
  p={'Torse':[.016+breath-.24*speed,0,.147*wave*speed],'Tete':[.126*speed,.026*wave,.075*wave],'Cape':[-.085-.346*speed+.063*cos(a+.2),.044*wave,.023*wave]}
  for s in (-1,1):
   k=str(s);swing=-s*speed*wave
   p['Cuisse'+k]=[swing*.82+.236*speed,0,0]
   p['Tibia'+k]=[-.064-speed*(.214+.95*max(0,s*cos(a))),0,0]
   p['Pied'+k]=[.044-speed*.24*max(0,s*cos(a)),0,0]
   p['Bras'+k]=[-.142-.25*speed-.62*swing,-s*(.061+breath),0]
   p['Coude'+k]=[.214+.59*speed+breath,0,0]
  q=sin(pi*t);slash=sin(pi*min(1,max(0,(t-.24)*2.12)))
  if kind in ('Taille','Frappe','Nova'):
   heavy=kind=='Frappe';f=2 if heavy else 1
   p['Torse']=[-.31*slash,.08*q,-.83*q+1.66*slash];p['Bras1']=[(.86+f*.42)*q+.65*slash,-1.23*q+.95*slash,.51*slash]
   p['Coude1']=[.27+.54*q-.6*slash,0,0];p['Main1']=[.4*q-.73*slash,.2*q,.74*slash]
   p['Bras-1']=[-.52*q,.58*q,0];p['Cuisse-1']=[.47*slash,0,0];p['Tibia-1']=[-.47*slash,0,0]
   p['Cape']=[-.49*q,.18*slash,.16*q];z=-.067*slash
   if kind=='Nova':
    p['Torse']=[.09*q,0,0];p['Bras1']=[1.43*q,-1.22*q,0];p['Bras-1']=[1.43*q,1.22*q,0];z=.18*q
  if kind in ('Tir','Canal','Garde','Salut'):
   f=sin(pi*t)**.52
   p['Bras-1']=[1.34*f,.074,.21*f];p['Coude-1']=[.26*f,0,-.1]
   p['Bras1']=[.98*f,-.34*f,.24*f];p['Coude1']=[1.46*f,0,.61*f]
   if kind=='Garde':p['Bras-1']=[.62*f,0,-1.1*f];p['Coude-1']=[1.28*f,0,-.36*f]
   if kind=='Canal':p['Bras1']=[1.64*f,-.052,0];p['Coude1']=[.15,0,0];z=.053*f
   if kind=='Salut':p['Bras1']=[.25,-1.6*f,0];p['Coude1']=[.43,-1.19*f+.27*sin(a*3),0];p['Bras-1']=[0,.09,0];p['Coude-1']=[.19,0,0]
  if kind=='Saut':
   z=-.05*q;p['Cuisse1']=[1.02*q,0,0];p['Tibia1']=[-1.11*q,0,0];p['Tibia-1']=[-.8*q,0,0];p['Bras-1']=[-.34,.94*q,0];p['Bras1']=[.61*q,-.98*q,0];p['Cape']=[-.74*q,0,0]
  if kind=='Esquive':
   p['Torse']=[-.76*q,.25*q,0];p['Cuisse1']=[.96*q,0,0];p['Tibia1']=[-1.25*q,0,0];p['Cuisse-1']=[-.5*q,0,0];p['Cape']=[-.68*q,0,0];z=-.17*q
  if kind=='Impact':p['Torse']=[.45*q,-.24*q,.13*q];p['Tete']=[.21*q,0,0]
  if kind=='Chute':
   q=t*t*(3-2*t);p['Root']=[1.53*q,0,0,0,0,.145*q]
  else:p['Root']=[0,0,0,0,0,z]
  return p
 for key,d in [('Repos',3.3),('Marche',.88),('Course',.57),('Taille',.51),('Frappe',.86),('Tir',.72),('Canal',.75),('Nova',1),('Garde',1.2),('Saut',.8),('Esquive',.39),('Impact',.3),('Chute',.9),('Salut',2.2)]:
  m.clip(key,d,16,lambda t:pose(t,key))
 m.assemble()
traveler('Voyageur')
traveler('Maelys',True)
traveler('Sentinelle',False,True)
