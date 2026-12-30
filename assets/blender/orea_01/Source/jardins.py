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
   m.egg(B,(R,R*.91,R*.59),pick(['leaf','moss','leaf','spring']),8,5,True)
   for u in range(48 if major else 19):
    ang=U(0,tau);b=U(-1.2,1.34);cs=cos(b)
    v=Vector((cos(ang)*cs,sin(ang)*cs,sin(b)*.64))
    A=B+v*R*U(.76,1.085)
    d=f*U(.234,.568)
    k=pick(['spring','lichen','lime','leaf'] if b>-.12 else ['fern','moss','leaf','spring'])
    m.leaf(A,A+Vector((cos(ang),sin(ang),U(-.861,.589)))*d,d*.372,k)
    m.leaf(A,A+Vector((cos(ang+.77),sin(ang+.77),U(-.47,.968)))*d,d*.32,k)
m=Model('CheneSolaire',plants)
tree(-44,-3,79.08,4.55,True)
done(m)
m=Model('Vergers',plants)
for x,y,s in [(-120.2,-4.65,.91),(-119,12.86,1.34),(-112.1,-19.67,1.27),(-97,-22.3,.88),(-91,-5.7,1.23),(-84,-29,1.04),(-71,-10,1.1),(-66,-36,1.15),(-48,-43,.939),(-17,-44,.912),(8,-13,1.33),(40,-29,.72),(64,-30,.89),(83,-26,1.04),(-88,22,1.21)]:tree(x,y,78.029,s)
done(m)
m=Model('Jardinieres',plants)
patches=[]
for x,y,w,d in [(-138,4.5,6,2.5),(-150,-12.14,4.5,2.3),(-134,-11.25,4.4,2.5),(-124.08,3.7,4.7,2.53),(-117,-18.54,8.48,2.735),(-106.84,-7.925,9.43,2.12),(-118,13.43,5.81,2.37),(-94,-9.6,7.143,1.93),(-87,-24,8.9,2),(-74,-15,6.1,2.155),(-63,-34,6,2),(-51,-39,8,2.94),(-18,-31,5,2.21),(32,-30,8,3),(72,-40,6,2)]:
 for j,(k,b,h,z) in enumerate([('rock',.0,.22,.059),('limestone',.139,.49,.338),('gold',.09,.043,.517),('bone',-.04,.135,.611)]):
  m.box((x,y,78+z),(w-b,d-b,h),k)
 m.box((x,y,78.69),(w-.31,d-.314,.078),'moss')
 for dx in [-w*.5+.32,w*.5-.32]:
  for dy in [-d*.5+.312,d*.5-.312]:
   m.box((x+dx,y+dy,78.403),(.58,.58,.82),'limestone');m.box((x+dx,y+dy,78.845),(.634,.634,.132),'bone')
 for i in range(8):
  a=x+U(-w*.397,w*.397);b=y+U(-d*.33,d*.33);m.egg((a,b,78.89),(.48,.44,.324),'moss',8,5)
 patches.append((x,y,w-.49,d-.49,78.726))
done(m,.017)
m=Model('FleursEtHerbes',plants)
for x,y,w,d,z in patches:
 for j in range(int(w*d*14)):
  a=x+U(-w/2,w/2);b=y+U(-d/2,d/2)
  for i in range(6):
   t=U(0,tau);r=U(.167,.536);h=U(.184,.719)
   m.leaf((a,b,z),(a+r*cos(t),b+r*sin(t),z+h),U(.032,.102),pick(['fern','leaf','sage','spring','lichen']))
  if j%3==0:
   h=U(.452,.946)
   m.beam((a,b,z),(a,b,z+h),.012,'pine',n=4)
   k=pick(['petal','rose','flower','daisy','daisy','lav'])
   for t in angles(6):
    v=Vector((cos(t),sin(t),.27));m.leaf((a,b,z+h),Vector((a,b,z+h))+v*.126,.048,k)
   m.egg((a,b,z+h+.023),(.042,.042,.035),'flower',6,3)
for i in range(2900):
 x,y=pick([(-107,-8.2),(-105,-20.4),(-88,-12),(-76,-26),(-60,-32),(-100,8),(-34,-37),(-14,-14),(26,-31),(77,-18)])
 a=x+U(-5,5);b=y+U(-1.87,1.87)
 for j in range(6):
  t=U(0,tau);r=U(.031,.158)
  m.add([(a-.017,b,78.019),(a+.017,b+.016,78.019),(a+r*cos(t),b+r*sin(t),78+U(.16,.47))],[(0,1,2)],pick(['olive','leaf','spring','grass','reed']))
done(m)
# Massifs discontinus, arêtes longitudinales et bandes de neige.
m=Model('Massifs',architecture)
for l in range(2):
 for i,t in enumerate(angles(37 if l==0 else 31)):
  R=U(580,661) if l==0 else U(825,967)
  x=R*cos(t+.05*l);y=R*sin(t+.05*l)*.83
  r=U(85,184);h=U(142,289)if l==0 else U(253,462)
  dx=U(-.52,.62)*r;dy=U(-.5,.57)*r
  rays=[U(.53,1.32)for a in angles(30)]
  levels=[]
  for j in range(12):
   q=j/11;row=[]
   for n,a in enumerate(angles(30)):
    u=r*(1.021-q)**1.17*rays[n]*U(.79,1.19);z=h*q+U(-.072,.072)*h*(1.18-q)
    row.append((x+dx*q+u*cos(a),y+dy*q+u*sin(a),z-14))
   levels.append(row)
  for j in range(11):
   for k in range(30):
    n=(k+1)%30;v=[levels[j][k],levels[j][n],levels[j+1][n],levels[j+1][k]]
    col='snow' if v[0][-1]>U(151,236) else ('pine' if j<3 else pick(['old','rock','rock','tin']))
    m.add(v,[(0,1,2),(0,2,3)],col)
done(m)
save_blend('Bosquet')
