random.seed(727)
def tree(x,y,z,f,major=False):
 def q(X,Y,H):return Vector((x+X*f,y+Y*f,z+H*f))
 def br(v,r,k='bark'):m.tube(v,[f*a for a in r],k,9)
 def p(t,r,h):return q(cos(t)*r,sin(t)*r,h)
 for i,t in enumerate(angles(9)):
  br([p(t,.35,1.52),p(t+.13,1.3,.19),p(t-.084,U(1.7,2.4),.026)],[.32,.19,.021],'wood' if i%2 else 'bark')
 br([q(0,0,-.17),q(.17,0,.7),q(-.07,0,2.14),q(.164,.126,3.37),q(-.29,.34,4.87),q(.43,.271,6.476)],[.841,.672,.476,.547,.337,.13])
 for i,t in enumerate(angles(16 if major else 11)):
  a=U(1.56,3.94);l=U(2.84,4.835);h=U(4.29,6.05)
  if i%4==0:l*=.58;h+=1.94
  tip=p(t,l,h)
  br([q(.02,0,a),p(t,.978,a+.876),p(t+.234,l*.629,h-.935),p(t,l*.837,h-.826),tip],[.366,.247,.171,.124,.063],'wood' if i%3==0 else 'bark')
  for j in range(5 if major else 4):
   B=tip+Vector((U(-1.647,1.691),U(-1.571,1.528),U(-.342,1.067)))*f
   br([p(t,l*.852,h-.823),tip+Vector((.12,.12,-.628))*f,B],[.113,.069,.021])
   R=U(.803,1.632)*f
   # Buissons de feuilles lobées ancrées à leurs rameaux.
   for j2 in range(10 if major else 6):
    ang=U(0,tau);b=U(-1.06,1.3);cs=cos(b)
    v=Vector((cos(ang)*cs,sin(ang)*cs,sin(b)*.68))
    mid=B+v*R*U(.277,.749)
    m.beam(B,mid,.035*f,'wood',.007*f,5)
    k=pick(['spring','lichen','lime','leaf'] if b>.52 else ['fern','moss','leaf','spring'])
    for j3 in range(39 if major else 24):
     phi=U(0,tau)
     u=Vector((cos(phi),sin(phi),U(-.648,.729)))
     end=mid+u*R*U(.142,.756)
     right=Vector((-u.y,u.x,U(-.59,.589)))*R*.171
     size=U(.79,1.497)
     tip=end+u*R*.273*size
     side=end+u*R*.072
     lip=Vector((0,0,U(-.08,.25)*R))
     verts=[end-u*.121*R,side-right*.96,side+lip,side+right,tip]
     m.add(verts,[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],k if j3%3 else pick(['moss','spring','leaf','lichen','sage']))
 # Veines d'écorce et lierre
 for i,t in enumerate(angles(24)):
  path=[p(t,.794,.065),p(t+.085,.685,.879)+Vector((.11*f,0,0)),p(t+.149,.46,2.1),p(t-.312,.561,3.257)+Vector((.16,.061,0))*f]
  m.tube(path,[s*f for s in [.092,.082,.063,.029]],pick(['wood','bark','bark','leather']),5,False)
  if i%3==0:
   for j in range(14):
    u=j/14;v=p(t+u*2,.743-.139*u,.651+u*2.7)
    m.leaf(v,v+Vector((U(-.191,.191),U(-.241,.241),-.292))*f,.098*f,'fern')
m=Model('Canopee',plants)
tree(-44,-3,79.08,4.55,True)
done(m)
m=Model('Chenaie',plants)
for x,y,s in [(-173.3,8.48,.93),(-129.35,6.17,.73),(-160.26,6.399,.733),(-120.2,-4.65,.91),(-119,12.86,1.34),(-112.1,-19.67,1.27),(-97,-22.3,.88),(-91,-5.7,1.23),(-84,-29,1.04),(-71,-10,1.1),(-66,-36,1.15),(-48,-43,.939),(-17,-44,.912),(8,-13,1.33),(40,-29,.72),(64,-30,.89),(83,-26,1.04),(-88,22,1.21)]:tree(x,y,78.029,s)
done(m)
m=Model('Lierre',plants)
for x,y,w in [(-165.2,10.32,10.632),(-153.7,11.87,9.077),(-139.05,9.53,13.052),(-125.72,10.6,9.648)]:
 for s in (-1,1):
  for i in range(19):
   a=x+s*(w*.5-U(-.21,1.26));h=U(1.671,6.19)
   taps=[]
   for j in range(23):
    q=j/22;pos=Vector((a+.093*sin(q*10+i),y-.929+.092*cos(q*6),85.72-h*q))
    taps.append(pos)
    for k in (-1,1):
     v=Vector((U(.064,.229)*k,-U(.066,.221),-U(.071,.286)))
     m.leaf(pos,pos+v,U(.049,.106),pick(['leaf','spring','fern','moss','lichen']))
   m.tube(taps,[.02]*len(taps),'pine',4,False)
done(m)
save_blend('Chenaie')
