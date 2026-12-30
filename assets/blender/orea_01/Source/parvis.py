m=Model('BacsFleuris',plants)
patches=[]
for x,y,w,d in [(-144,4.8,4.5,1.9),(-134.56,4.82,4.3,1.906),(-150.61,4.36,2.57,1.51),(-157.71,5.9,2.53,1.4),(-161.959,4.42,2.526,1.78),(-150,-12.14,4.5,2.3),(-134,-11.25,4.4,2.5),(-121.823,3.7,3.4,1.99),(-117,-18.54,8.48,2.735),(-106.84,-7.925,9.43,2.12),(-118,13.43,5.81,2.37),(-94,-9.6,7.143,1.93),(-87,-24,8.9,2),(-74,-15,6.1,2.155),(-63,-34,6,2),(-51,-39,8,2.94),(-18,-31,5,2.21),(32,-30,8,3),(72,-40,6,2)]:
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
m=Model('Prairie',plants)
for x,y,w,d,z in patches:
 for j in range(int(w*d*19)):
  a=x+U(-w/2,w/2);b=y+U(-d/2,d/2)
  for i in range(6):
   t=U(0,tau);r=U(.167,.536);h=U(.113,.512)
   m.leaf((a,b,z),(a+r*cos(t),b+r*sin(t),z+h),U(.016,.054),pick(['fern','leaf','sage','spring','lichen']))
  if j%3==0:
   h=U(.466,.856)
   m.beam((a,b,z),(a,b,z+h),.012,'pine',n=4)
   k=pick(['petal','rose','flower','daisy','daisy','lav'])
   for t in angles(6):
    v=Vector((cos(t),sin(t),.27));m.leaf((a,b,z+h),Vector((a,b,z+h))+v*.089,.035,k)
   m.egg((a,b,z+h+.023),(.042,.042,.035),'flower',6,3)
for i in range(2900):
 x,y=pick([(-107,-8.2),(-105,-20.4),(-88,-12),(-76,-26),(-60,-32),(-100,8),(-34,-37),(-14,-14),(26,-31),(77,-18)])
 a=x+U(-5,5);b=y+U(-1.87,1.87)
 for j in range(6):
  t=U(0,tau);r=U(.031,.158)
  m.add([(a-.017,b,78.019),(a+.017,b+.016,78.019),(a+r*cos(t),b+r*sin(t),78+U(.16,.47))],[(0,1,2)],pick(['olive','leaf','spring','grass','reed']))
done(m)

m=Model('Parvis',architecture)
random.seed(24)
for i in range(16):
 y=.69+.485*i;x=-172.3
 while x< -117.05:
  b=min(-117,x+U(.582,1.16))
  if -117-b<.32:b=-117.
  h=78.047+U(-.008,.007)
  m.box(((x+b)/2,y,h-.074),(max(.001,b-x-.015),.471,.148),pick(['limestone','pale','sand','limestone','limestone','pale']),U(-.012,.012))
  x=b
for y in (.63,7.969):
 for i in range(55):m.box((-171.8+i,y,78.044),(.992,.272,.058),'rock' if i%4 else 'brass')
 for s in (-1,1):m.box((-144.8,y+.144*s,78.048),(55,.032,.051),'gold')
x=-139.05;y=4.31
for i in range(3):
 r=2.455+i*.162
 for j in range(64):
  pts=[]
  for t in ((j+.013)*tau/64,(j+.987)*tau/64):
   pts.append([(x+(r+v)*cos(t),y+(r+v)*sin(t),78.062+z)for v,z in [(-.075,-.014),(-.075,.012),(.075,.012),(.075,-.014)]])
  m.loft(pts,'brass' if i!=1 else 'rock' if j%2 else 'limestone')
for i,t in enumerate(angles(16)):
 def p(a,b,z):return (x+a*cos(t)-b*sin(t),y+a*sin(t)+b*cos(t),z)
 for sign in (-1,1):
  m.loft([[p(.31,0,z),p(.766,.245*sign,z),p(2.31 if i%2==0 else 1.53,0,z)]for z in [78.057,78.073]],'brass' if sign==-1 else 'gold')
m.beam((x,y,78.044),(x,y,78.079),.625,'brass',n=32)
m.beam((x,y,78.044),(x,y,78.085),.49,'deep',n=32)
for t in angles(10):
 m.beam((x+.548*cos(t),y+.548*sin(t),78.042),(x+.548*cos(t),y+.548*sin(t),78.093),.028,'sun')
m.beam((x,y,78.044),(x,y,78.09),.332,'gold',n=32)
done(m,.009)
save_blend('ParvisDesMarees')
