# Garde de l’Aube | chevelure tressée, spallières filigranées et manteau brodé.
for k,v in {'galon':'gold','brocart':'deep','outremer':'blue'}.items():
 mm=mats[v].copy();mm.name=k;mats[k]=mm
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
 # Mèches rabattues et tresses. Les attaches suivent la tête.
 for i in range(25):
  t=pi*i/24
  x=.122*cos(t)
  v=[(x,.079,1.688+.048*sin(t)),(x*1.03,-.007,1.729+.09*sin(t)),(x*.942,-.102,1.708+.091*sin(t)),(x*.493,-.168,1.703+.057*sin(t))]
  m.tube(v,[.005,.014,.025,.01],pick(['bark','leather','bark','hide']),6)
 for i in range(21):
  t=tau*i/21
  v=[(.071*cos(t),-.152,1.734+.057*sin(t)),(.093*cos(t),-.199,1.754+.077*sin(t)),(.052*cos(t),-.239,1.738+.044*sin(t)),(.014*cos(t),-.247,1.729+.016*sin(t))]
  m.tube(v,[.012,.013,.012,.008],'hide' if i%4==0 else 'bark',6)
 for s in (-1,1):
  for j in range(3):
   path=[]
   for i in range(29):
    q=i/28;phi=tau/3*j+q*7.8*pi
    path.append((s*(.121-.074*q+.009*cos(phi)),.021-.239*q,1.663+.022*sin(q*3.1)+.012*sin(phi)))
   m.tube(path,[.01]*29,'leather' if j==2 else 'bark',5)
  m.gem((s*.106,-.119,1.693),(.016,.017,.041),'gold')
 for s in (-1,1):
  m.at('Bras'+str(s))
  for i in range(4):
   z=1.192+i*.063;x=s*(.306-.002*i);rr=.137+.009*i
   m.shape([(x,-.013,z,rr*.985,rr*1.097),(x,-.013,z+.022,rr,rr*1.111),(x,-.008,z+.052,rr*.962,rr*1.069),(x,-.007,z+.087,rr*.811,rr*.956)],'navy' if i%2 else 'steel',18)
   m.shape([(x,-.013,z-.003,rr*1.022,rr*1.133),(x,-.013,z+.013,rr*1.027,rr*1.144)],'gold',18)
   for t in angles(10):
    m.egg((x+cos(t)*rr,sin(t)*rr*1.124-.013,z+.027),(.009,.009,.009),'brass',6,3)
  m.gem((s*.459,-.011,1.37),(.042,.077,.092),'gold')
  m.gem((s*.486,-.011,1.37),(.029,.051,.063),'ice')
  for j in range(4):
   t=j*.021;xt=s*(.301+j*.036)
   m.tube([(xt,-.137,1.408-t),(xt,-.062,1.477-t),(xt+s*.024,.011,1.511-t),(xt+s*.034,.087,1.423-t)],[.019,.025,.021,.005],'gold' if j==1 else 'plate',7)
  m.at('Tibia'+str(s))
  for i in range(4):
   z=.185+i*.049
   m.beam((.112*s-.041,-.078,z),(.112*s+.041,-.079,z+.033),.009,'hide',n=5)
   m.beam((.112*s+.041,-.078,z),(.112*s-.041,-.079,z+.033),.009,'hide',n=5)
  m.at('Pied'+str(s))
  m.shape([(.112*s,.059,.037,.086,.164),(.112*s,.059,.049,.086,.164)],'brass',16)
 m.at('Torse')
 # Collet de brigandine et mailles de protection
 for i in range(12):
  t=pi*(i+.5)/12
  m.egg((.198*cos(t),-.136*sin(t),1.432+.015*sin(3*t)),(.052,.056,.054),'navy',10,5)
 m.bone('Cape','Torse',(0,-.139,1.414))
 def cloth(i,t):
  a=i/8
  return (a*(.21+.178*t),-.161-.218*t-.035*cos(3*a*pi+.5)*(.3+t)-.071*(1-a*a),1.421-1.026*t+.172*t*abs(a)**2+.025*sin(8*a)*t)
 for j in range(10):
  for i in range(-8,8):
   v=[cloth(i,j*.1),cloth(i+1,j*.1),cloth(i+1,(j+1)*.1),cloth(i,(j+1)*.1)]
   m.add(v,[(0,1,2,3)],'outremer' if (i in (-8,7) or j==9) else 'brocart')
   if i in (-8,7)or j==9:
    a,b=(v[0],v[3])if i==-8 else ((v[1],v[2]) if i==7 else (v[0],v[1]))
    m.beam(a,b,.006,'galon',n=5)
 m.sun(0,-.322,1.118,.16)
 for s in (-1,1):
  m.beam((s*.198,-.178,1.39),(s*.046,-.293,1.311),.014,'gold',.009)
  m.egg((s*.185,-.207,1.382),(.039,.032,.039),'gold')
  m.gem((s*.184,-.235,1.382),(.02,.012,.026),'teal')
 # Motifs cousus sur le pli du tissu.
 def st(i,t):return Vector(cloth(i,t))+Vector((0,-.013,0))
 for s in [-1,1]:
  for side in [6.41,6.97]:
   path=[st(s*side,q/25)for q in range(23)]
   m.tube(path,[.004]*len(path),'galon',5)
  for j in range(13):
   q=.094+.061*j
   pts=[st(6.39*s,q),st(5.71*s,q+.024),st(6.38*s,q+.042),st(6.78*s,q+.024),st(6.39*s,q)]
   m.tube(pts,[.0034]*5,'galon',4)
  for j in range(7):
   origin=st(s*(1.09+j*.419),.52+.036*j)
   tip=st(s*(2.5+j*.392),.455+.036*j)
   m.tube([origin,origin.lerp(tip,.42)-Vector((0,.027,0)),tip],[.002,.015,.001],'outremer',7)
 for t in [.874,.909]:
  path=[st(j/2,t)for j in range(-14,15)]
  m.tube(path,[.005]*len(path),'galon',5)
 for j in range(-6,7):
  pts=[st(j-.51,.899),st(j,.838),st(j+.51,.899)]
  m.tube(pts,[.004]*3,'galon',5)
  m.gem(st(j,.817),(.012,.008,.016),'galon')
 for a in angles(16):
  x=.181*cos(a);z=1.128+.187*sin(a)
  m.gem((x,-.353,z),(.011,.013,.024),'gold')
 path=[(.193*cos(t),-.356,1.122+.201*sin(t))for t in angles(32)+[tau]]
 m.tube(path,[.0065]*33,'galon',6)
 m.gem((0,-.358,1.119),(.041,.032,.066),'ghost')
 m.assemble()
traveler('Voyageur')
o,m=scene_assets['Voyageur']
unwrap(o)
o.data.transform(Matrix.Scale(100,4))
# Poignées centrées sur l'origine. Armes et accessoires sont indépendants.
def grip(m,h=.193):
 m.beam((0,0,-h),(0,0,h),.032,'leather',n=12)
 for j in range(10):m.beam((0,0,-h+j*h/5),(0,0,-h+.013+j*h/5),.034,'brass',n=12)
 m.gem((0,0,-h-.042),(.051,.049,.079),'gold')
m=Model('EpeeGivre',weapons);grip(m,.15)
m.loft([[(-w,0,z),(0,-d,z),(w,0,z),(0,d,z)]for z,w,d in [(.137,.063,.021),(.23,.095,.03),(.324,.06,.021),(.879,.042,.016),(1.142,.002,.001)]],['edge','plate','ice','steel'])
for s in (-1,1):
 m.tube([(0,0,.137),(s*.108,0,.13),(s*.174,0,.175),(s*.224,0,.265)],[.044,.036,.034,.003],'gold',8,False)
 m.gem((0,s*.029,.198),(.052,.026,.085),'ghost')
 for j in range(6):m.gem((0,s*(.025-j*.001),.354+j*.083),(.009,.007,.033),'ghost',4)
m.assemble();unwrap(scene_assets[m.name][0])
# Adaptation temporaire au squelette déjà présent dans le projet de test local.
def retarget(asset,source,weapon,output):
 old=set(bpy.data.objects)
 bpy.ops.import_scene.fbx(filepath=str(root/'Tests'/(source+'.fbx')),use_anim=False,ignore_leaf_bones=False)
 added=set(bpy.data.objects)-old
 rig=next(o for o in added if o.type=='ARMATURE')
 M=rig.matrix_world.copy()
 rig.parent=None;rig.matrix_world=M
 rig.name='root'
 for ob in added:
  if ob!=rig:bpy.data.objects.remove(ob,do_unlink=True)
 def B(k):return M@rig.data.bones[k].head_local
 def T(pt):return Vector((-pt[0],-pt[1],pt[2]))
 srcobj,m=scene_assets[asset]
 target=srcobj.copy();target.data=srcobj.data.copy();target.name=output
 sc.collection.objects.link(target);target.parent=None;target.matrix_world=Matrix.Identity(4)
 target.modifiers.clear()
 groups=[g.name for g in target.vertex_groups]
 names=[groups[v.groups[0].group]for v in target.data.vertices]
 piv={k:T(p) for k,j,p in m.bones}
 def bone(k):
  if k in ['Root','Pelvis']:return 'pelvis'
  if k in ['Torse','Cape']:return 'spine_04'
  if k=='Tete':return 'head'
  left=k.endswith('-1')
  return {'Cuisse':'thigh','Tibia':'calf','Pied':'foot','Bras':'upperarm','Coude':'lowerarm','Main':'hand','Prise':'hand'}[k.split('-')[0].rstrip('1')]+('_l' if left else '_r')
 target.vertex_groups.clear()
 def assign(v,name):
  g=target.vertex_groups.get(name) or target.vertex_groups.new(name=name);g.add([v.index],1.,'REPLACE')
 for v,k in zip(target.data.vertices,names):
  p=T(v.co/100); b=bone(k);side='-1' if k.endswith('-1') else '1'
  if k.startswith(('Bras','Coude','Main','Cuisse','Tibia')):
   other=next(j for l,j in [('Bras','Coude'),('Coude','Main'),('Main','Prise'),('Cuisse','Tibia'),('Tibia','Pied')]if k.startswith(l))+side
   dst=B(bone(other)) if not k.startswith('Main') else B('index_01_'+b[-1])
   src=piv[other]-piv[k];axis=dst-B(b)
   q=src.rotation_difference(axis)
   pt=p-piv[k];p=B(b)+q@pt+axis.normalized()*((axis.length-src.length)*min(1,max(0,pt.dot(src)/src.length_squared)))
  elif k.startswith('Pied'):
   p.x+=B(b).x-piv[k].x
  elif k=='Tete':p.z+=.048
  elif k=='Pelvis':p.z+=.058
  elif k in ('Torse','Cape'):p.z+=.057
  v.co=p;assign(v,b)
 mod=target.modifiers.new('Lien','ARMATURE');mod.object=rig
 o=scene_assets[weapon][0];wp=o.copy();wp.data=o.data.copy();sc.collection.objects.link(wp)
 wp.parent=None;wp.matrix_world=Matrix.Identity(4)
 grip=B('index_01_r')*.7+B('hand_r')*.3
 aim=Vector((-.20,-.94,.27)).normalized()
 rot=Vector((0,0,1)).rotation_difference(aim)
 for v in wp.data.vertices:v.co=grip+rot@v.co
 g=wp.vertex_groups.new(name='hand_r');g.add(list(range(len(wp.data.vertices))),1.,'REPLACE')
 active(target);wp.select_set(True);bpy.ops.object.join()
 target.parent=rig;target.matrix_parent_inverse=M.inverted()
 print('BODY',output,rig.name,list(target.dimensions),list(rig.scale),[b.name for b in rig.data.bones if not b.parent],flush=True)
 fbx(output,target,rig)
 bpy.data.objects.remove(target,do_unlink=True);bpy.data.objects.remove(rig,do_unlink=True)
retarget('Voyageur','SKM_Quinn_Simple','EpeeGivre','SK_ManteauDuQuai')

