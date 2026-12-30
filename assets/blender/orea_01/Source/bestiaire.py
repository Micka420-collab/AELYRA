def quad(name):
 stag=name=='Sylvarque';fox=name=='Renard';cat=not stag and not fox
 fur='moss' if stag else 'fur2' if fox else 'coal'
 accent='bone' if stag else 'cream' if fox else 'ember'
 dark='bark' if stag else 'mane' if fox else 'iron'
 h=1.16 if stag else .77 if cat else .57
 w=.294 if stag else .30 if cat else .18
 d=.59 if stag else .56 if cat else .385
 m=Model(name,wild)
 m.bone('Root',None,(0,0,0));m.bone('Dos','Root',(0,-d*.15,h))
 m.egg((0,0,h),(w,d*1.35,w*1.07),fur,15,8)
 m.egg((0,d*.64,h+.025),(w*1.11,d*.70,w*1.15),fur,12,7)
 m.egg((0,-d*.85,h),(w*.95,d*.51,w*.94),fur,12,7)
 for s in (-1,1):
  for j in range(6):
   y=d*(.87-.238*j)
   if stag:
    m.egg((s*w*.84,y,h+w*.35),(w*.22,w*.53,w*.38),'bark' if j%2 else 'wood',7,4,False)
    m.leaf((s*w*.77,y,h+w*.56),(s*w*1.15,y-.24,h+w*.28),.094,'spring')
   if cat:
    m.tube([(s*.048,y,h+.233),(s*.194,y-.087,h+.249),(s*.246,y-.134,h+.06)],[.035,.056,.011],'ash',6,False)
    m.beam((s*.139,y-.045,h+.248),(s*.252,y-.12,h+.153),.016,'ember',.006)
 for side in (-1,1):
  for front in (1,-1):
   k=('AV' if front==1 else 'AR')+str(side)
   x=side*w*.58;y=front*d*.79
   a=(x,y,h);b=(x,y-.091*front,h*.54);c=(x,y+.025*front,h*.148)
   m.bone('Haut'+k,'Dos',a)
   m.tube([a,(x*1.12,y-.021*front,h*.81),b],[w*.54,w*.57,w*.294],fur,9)
   m.egg((x*1.25,y,h-.05),(w*.52,w*.72,w*.85),fur)
   m.bone('Bas'+k,'Haut'+k,b)
   m.tube([b,(x,y-.122,h*.36),c],[w*.297,w*.216,w*.14],dark,8)
   m.egg((x,y-.122,h*.36),(w*.236,w*.224,w*.229),dark,8,4)
   m.bone('Patte'+k,'Bas'+k,c)
   m.beam(c,(x,y+.042,.076),w*.15,dark,w*.18)
   if stag:
    for s in (-1,1):m.beam((x+s*.031,y+.055,.009),(x+s*.029,y+.02,.13),.047,'iron',.033,7)
   else:
    m.egg((x,y+.053,.067),(w*.317,w*.436,.066),dark,8,5)
    for i in (-1,0,1):m.egg((x+i*w*.167,y+.13,.045),(w*.107,.056,.041),'old' if cat else 'mane',7,4)
 jh=h+(.64 if stag else .181)
 m.bone('Col','Dos',(0,d*.76,h+.057))
 m.tube([(0,d*.72,h),(0,d*1.114,(h+jh)/2),(0,d*1.27,jh)],[w*.88,w*.74,w*.47],fur,12)
 for s in (-1,1):
  for i in range(5):
   z=h+w*.23+i*(jh-h)/6
   if cat:
    m.tube([(s*.15,d,z),(s*(.22+i*.021),d-.074,z+.109),(s*(.28+i*.029),d-.298,z+.187+i*.025)],[.1,.078,.004],'ember' if i%2 else 'ash',6,False)
   elif stag:m.leaf((s*.072,d*1.35,z),(s*U(.21,.32),d*1.21,z-.33),.093,pick(['jade','spring','pine']))
   else:m.beam((s*.076,d,z),(s*.17,d*.877,z-.178),.087,'ivory',.004)
 y=d*1.42; r=w*.738
 m.bone('Tete','Col',(0,y-.078,jh))
 m.egg((0,y,jh),(r,r*1.21,r*1.09),fur,14,8)
 m.egg((0,y+r*.91,jh-r*.294),(r*.69,r*(.75 if cat else 1.14),r*.554),accent if fox else dark)
 m.egg((0,y+r*(1.55 if cat else 1.91),jh-r*.156),(r*.351,r*.271,r*.265),'ink')
 for s in (-1,1):
  m.egg((s*r*.632,y+r*.849,jh+.026),(r*.246,r*.17,r*.176),'sable')
  m.egg((s*r*.66,y+r*.925,jh+.032),(r*.165,r*.171,r*.108),'ghost' if stag else 'flame')
  m.beam((s*r*.423,y+r*.958,jh+.052),(s*r*.967,y+r*.41,jh+.113),.044,dark,.027)
  m.tube([(s*r*.53,y-r*.25,jh+r*.49),(s*r*.77,y-r*.24,jh+r*.97),(s*r*(1.8 if stag else 1.01),y-r*.428,jh+r*(1.27 if stag else 1.98))],[r*.415,r*.395,.004],fur,7,False)
  if stag:
   m.tube([(s*.096,y,jh+.146),(s*.142,y-.06,jh+.412),(s*.433,y-.109,jh+.508),(s*.539,y-.169,jh+.742),(s*.49,y-.241,jh+.99)],[.068,.059,.046,.023,.002],['gold','oak','wood'],7,False)
   for i in range(3):
    x=s*(.159+.172*i);z=jh+.409+.091*i
    m.tube([(x,y-.1,z),(x-s*.013,y+.037,z+.128),(x-s*.051,y+.024,z+.314)],[.038,.029,.003],'bone',7)
    m.leaf((x,y,z+.092),(x+s*.167,y+.07,z+.21),.056,'jade')
   m.gem((s*.113,y+.13,jh+.135),(.048,.042,.127),'ghost')
  if cat:
   m.beam((s*.087,y+.221,jh-.098),(s*.084,y+.274,jh-.232),.03,'cream',.004)
 if stag:m.gem((0,y+.224,jh+.101),(.063,.036,.122),'gold')
 m.bone('Queue','Dos',(0,-1.23*d,h))
 if stag:m.beam((0,-d*1.18,h+.054),(0,-d*1.52,h-.16),.073,'ivory',.032)
 if fox:
  m.tube([(0,-.43,h),(.084,-.636,h-.097),(.163,-.858,h-.235),(.25,-1.066,h-.147)],[.057,.122,.152,.093],'fur2',12)
  m.tube([(.25,-1.066,h-.147),(.309,-1.231,h+.047)],[.094,.005],'ivory',12)
 if cat:
  m.tube([(0,-.644,h),(.083,-.986,h-.227),(.234,-1.38,h-.394),(.462,-1.63,h-.25),(.563,-1.761,h+.071)],[.077,.059,.05,.043,.026],'coal',8)
  m.gem((.563,-1.76,h+.074),(.055,.059,.113),'ember')
 def pose(t,kind):
  a=t*tau;wave=sin(a);q=sin(pi*t);run=kind=='Course';speed=1 if run else .54 if kind=='Marche' else 0
  z=.009*wave+.038*speed*(-cos(2*a))
  p={'Dos':[.028*wave,0,.034*speed*wave],'Tete':[.064*cos(a),0,.19*sin(a)],'Queue':[.19*wave,0,.44*cos(a)]}
  for s in (-1,1):
   for j in (-1,1):
    k=('AV' if j==1 else 'AR')+str(s);f=s*j
    p['Haut'+k]=[speed*(f*.52*wave+.08),0,0]
    p['Bas'+k]=[-speed*.631*max(0,f*cos(a)),0,0]
    p['Patte'+k]=[-speed*f*.342*wave,0,0]
  if kind=='Broute':p['Col']=[-q*(1.64 if stag else .722),0,.085*wave];p['Tete']=[-.68*q,0,.116*wave]
  if kind=='Alerte':p['Col']=[.224*q,0,0];p['Tete']=[.17*q,.11*wave,.4*wave]
  if kind=='Bond':
   z=.31*q;p['Dos']=[.33*wave,0,0];p['Col']=[-.186*wave,0,0]
   for s in (-1,1):p['HautAV'+str(s)]=[1.23*q,0,0];p['HautAR'+str(s)]=[-.72*q,0,0]
  if kind=='Impact':p['Dos']=[.17*q,.34*q,0];p['Tete']=[.366*q,0,0]
  if kind=='Chute':p['Root']=[0,t*1.53,0,-h*.54*t,0,w*t]
  else:p['Root']=[0,0,0,0,0,z]
  return p
 for key,dur in [('Repos',3),('Marche',1),('Course',.56),('Broute',4.1),('Alerte',1.8),('Bond',.62),('Impact',.34),('Chute',.85)]:
  m.clip(key,dur,16,lambda t:pose(t,key))
 m.assemble()
for k in ['Sylvarque','MecheCendres','Renard']:quad(k)
def flight(bird):
 m=Model('Goeland' if bird else 'Papillon',wild)
 m.bone('Root',None,(0,0,0))
 if bird:
  m.egg((0,0,0),(.096,.311,.087),'ivory');m.egg((0,.241,.077),(.073,.094,.074),'white')
  m.beam((0,.319,.071),(0,.44,.066),.024,'gold',.005)
  for s in (-1,1):
   m.egg((s*.062,.27,.092),(.013,.014,.013),'ink',6,4)
   m.add([(0,0,0),(s*.078,-.23,0),(s*.156,-.483,.041),(0,-.43,.04)],[(0,1,2,3)],'ivory')
 else:
  m.egg((0,0,0),(.006,.039,.006),'iron',7,4)
 for s in (-1,1):
  m.bone('Aile'+str(s),'Root',(s*(.056 if bird else .004),0,0))
  if bird:
   m.loft([[(s*x,y+z*w,h+v)for z,v in ((-1,0),(.22,.024),(1,0),(.21,-.014))]for x,y,w,h in [(.046,0,.142,0),(.33,.112,.166,.11),(.56,-.01,.102,.136),(.76,-.117,.012,.046)]],['snow','white','mist','ivory'])
   for i in range(7):
    x=.17+.077*i
    m.beam((s*x,.024,.094),(s*(x+.126),-.17-.013*i,.074),.036,'steel' if i>3 else 'snow',.006,5)
  else:
   for j in range(2):
    u=.042 if j==0 else -.029
    m.egg((s*.039,u*.76,.003),(.047 if j==0 else .035,.037,.004),'deep',9,4)
    m.egg((s*.041,u*.76,.007),(.034 if j==0 else .026,.026,.003),'ghost' if j==0 else 'sky',9,4)
    m.egg((s*.054,u,.011),(.008,.009,.002),'ivory',6,3)
 m.clip('Vol',1.16 if bird else .24,12,lambda t:{'Aile'+str(s):[0,s*(.63 if bird else 1.09)*sin(tau*t)-.19*s,0] for s in [-1,1]})
 m.assemble()
flight(True);flight(False)
m=Model('Veilleur',wild);m.bone('Root',None,(0,0,0));m.bone('Buste','Root',(0,0,1.43))
m.shape([(0,0,.49,.172,.12),(0,0,1.217,.264,.17),(0,0,1.412,.212,.15),(0,0,1.87,.449,.25),(0,0,2.025,.271,.204)],'dusk',12,False)
for i,t in enumerate(angles(16)):
 def robe(z,r,q):return (r*cos(t+q),r*.74*sin(t+q),z)
 h=U(.12,.67)
 m.loft([[robe(z,r+j,a) for j,a in [(0,-.212),(.036,0),(0,.212),(-.012,0)]] for z,r in [(h,.501),(1.24,.249),(1.64,.335),(1.894,.431)]],'amethyst' if i%3==0 else 'raven')
 m.beam(robe(h,.535,0),robe(1.24,.286,0),.009,'gold',.021,5)
m.gem((0,.198,1.696),(.187,.085,.276),'gold')
m.gem((0,.256,1.696),(.125,.091,.224),'ghost')
for s in [-1,1]:
 m.bone('Griffe'+str(s),'Buste',(.43*s,0,1.86))
 m.gem((.441*s,0,1.862),(.234,.239,.278),'steel')
 m.gem((.533*s,0,1.98),(.131,.159,.219),'gold')
 m.tube([(.442*s,0,1.86),(.691*s,0,1.446),(.73*s,.376,1.387)],[.149,.082,.11],'raven',8)
 m.beam((.692*s,.106,1.44),(.73*s,.354,1.391),.129,'brass',.094,7)
 for i in range(-2,3):
  x=.733*s+.048*i
  m.tube([(x,.35,1.399),(x+.017*i,.514,1.337),(x+.023*i,.621,1.213)],[.031,.02,.004],'ghost',5,False)
m.bone('Masque','Buste',(0,0,2.026));m.egg((0,0,2.196),(.233,.22,.316),'sable')
m.gem((0,.167,2.196),(.198,.112,.306),'bone',8)
for s in (-1,1):
 m.beam((s*.014,.272,2.165),(s*.154,.224,2.247),.021,'dusk',.036)
 m.beam((s*.034,.289,2.177),(s*.118,.25,2.224),.014,'spell',.016)
 m.tube([(s*.164,.016,2.23),(s*.318,-.06,2.461),(s*.342,-.1,2.714),(s*.235,-.025,2.906)],[.094,.068,.036,.004],'gold',7,False)
m.bone('Fragments','Buste',(0,0,1.58))
for i,t in enumerate(angles(9)):m.gem((.973*cos(t),.669*sin(t),1.177+.56*cos(t*4)),(.047,.063,.161),'spell' if i%2 else 'gold')
def spirit(t,k):
 a=tau*t;q=sin(t*pi);v=1 if k=='Rituel' else .5 if k=='Rayon' else .1
 p={'Root':[0,0,0,0,0,.076*cos(a)],'Masque':[.12*sin(a),.04*cos(a),.35*sin(a)],'Fragments':[0,0,a],'Buste':[-v*.31*q,0,.072*cos(a)]}
 for s in (-1,1):p['Griffe'+str(s)]=[v*1.52*q,-s*(v*1.196*q+.134*cos(a)),0]
 if k=='Impact':p['Buste']=[.64*q,.162*q,0]
 if k=='Chute':p['Root']=[.55*t,0,0,0,0,-2.79*t]
 return p
for k,d in [('Repos',3.3),('Rituel',1.73),('Rayon',.97),('Impact',.46),('Chute',1.66)]:m.clip(k,d,20,lambda t:spirit(t,k))
m.assemble()
