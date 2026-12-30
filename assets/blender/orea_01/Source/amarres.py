m=Model('Amarres',architecture)
def rope(a,b,r=.037,d=.46):
 a,b=Vector(a),Vector(b)
 m.tube([a.lerp(b,i/14)-Vector((0,0,d*sin(pi*i/14)))for i in range(15)],[r]*15,'rope',6)
def lamp(x,y,z,f=1):
 m.beam((x,y,z),(x,y,z+.59*f),.185*f,'glass',.244*f,6)
 for j in angles(6):m.beam((x+.183*f*cos(j),y+.183*f*sin(j),z),(x+.25*f*cos(j),y+.25*f*sin(j),z+.612*f),.019*f,'iron',n=5)
 for h,r,v,t in [(-.124,.105,.23,.146),(0,.224,.205,.055),(.557,.275,.267,.058),(.607,.304,.07,.224),(.831,.05,.058,.094)]:m.beam((x,y,z+h*f),(x,y,z+(h+t)*f),r*f,'brass' if h==0 else 'iron',v*f,6)
 m.egg((x,y,z+.926*f),(.069*f,)*3,'gold',7,4)
for s in [-1]:
 for i in range(1,16,2):
  x=-184+4.1*i;y=16.48*s
  lamp(x,y,79.54)
  for j in range(4):m.beam((x,y,78.75+j*.062),(x,y,78.807+j*.062),.348,'rope',n=12)
for x,y,h,e in [(-163,-6,32,1),(-179.5,8,24,-1)]:
 top=78+h
 m.beam((x,y,76.2),(x,y,top),.451,'wood',.218,16)
 for i in range(9):m.beam((x,y,78.28+i*.097),(x,y,78.374+i*.097),.503,'rope',n=17)
 for z in [78.08,79.24,81.29,top-5,top-.99,top-.44]:m.beam((x,y,z),(x,y,z+.17),.54 if z<83 else .32,'brass',n=14)
 m.gem((x,y,top+.463),(.352,.352,.795),'gold')
 A=Vector((x,y,top-1));B=Vector((x-19,y+e*5,top-8));C=Vector((x-7,y+e*4,84))
 m.beam(A,B,.173,'wood',.091,9)
 for a in [A,B,C]:
  rope(a,(x+6,y-e*5,78.56),.052,1.18)
  rope(a,(x-8,y-e*6,78.56),.045,.81)
 for i in range(9):
  t=i/8
  rope(A.lerp(C,t),B.lerp(C,t),.036,.0)
 for j in range(3):rope((x,y,top-.81-j*2.7),(x-16,y-e*1.36,78.6),.059,.41)
for x,y in [(-160,-11),(-173.53,4.35),(-129,-11.2)]:
 for j in (-1,1):
  m.box((x,y+j*1.22,78.62),(.362,.211,1.3),'oak')
  m.beam((x-.98,y+j*1.22,78.09),(x,y+j*1.22,79.18),.102,'wood')
  m.beam((x+.98,y+j*1.22,78.09),(x,y+j*1.22,79.18),.102,'wood')
  m.beam((x,y+j*.922,79.13),(x,y+j*1.093,79.13),.79,'wood',n=22)
 m.beam((x,y-1.6,79.13),(x,y+1.6,79.13),.195,'iron',n=10)
 for j in range(23):m.beam((x,y-.921+.08*j,79.13),(x,y-.846+.08*j,79.13),.536,'rope',n=18)
 for a in angles(8):
  m.beam((x,y-1.49,79.13),(x+.88*cos(a),y-1.49,79.13+.88*sin(a)),.046,'oak')
done(m)
save_blend('Amarres')
