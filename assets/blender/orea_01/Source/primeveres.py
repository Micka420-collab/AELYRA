m=Model('Parterres',plants)
patches=[]
for x,y,w,d in [(-144,4.8,4.5,1.9),(-134.56,4.82,4.3,1.906),(-150.61,4.36,2.57,1.51),(-157.71,5.9,2.53,1.4),(-161.959,4.42,2.526,1.78),(-150,-12.14,4.5,2.3),(-134,-11.25,4.4,2.5),(-121.823,3.7,3.4,1.99),(-117,-18.54,8.48,2.735),(-106.84,-7.925,9.43,2.12),(-118,13.43,5.81,2.37),(-94,-9.6,7.143,1.93),(-87,-24,8.9,2),(-74,-15,6.1,2.155),(-63,-34,6,2),(-51,-39,8,2.94),(-18,-31,5,2.21),(32,-30,8,3),(72,-40,6,2)]:
 for j,(k,b,h,z) in enumerate([('rock',.0,.22,.059),('limestone',.139,.49,.338),('gold',.09,.043,.517),('bone',-.04,.135,.611)]):
  m.box((x,y,78+z),(w-b,d-b,h),k)
 m.box((x,y,78.69),(w-.31,d-.314,.078),'bark')
 for dx in [-w*.5+.32,w*.5-.32]:
  for dy in [-d*.5+.312,d*.5-.312]:
   m.box((x+dx,y+dy,78.403),(.58,.58,.82),'limestone');m.box((x+dx,y+dy,78.845),(.634,.634,.132),'bone')
 for i in range(5):
  a=x+U(-w*.397,w*.397);b=y+U(-d*.33,d*.33);m.egg((a,b,78.731),(.266,.246,.076),'moss',8,4)
 patches.append((x,y,w-.49,d-.49,78.726))
done(m,.017)
m=Model('Voilure',architecture)
for x,y,h,e in [(-163,-6,32,1),(-179.5,8,24,-1)]:
 A=Vector((x,y,77+h));B=Vector((x-19,y+e*5,70+h));C=Vector((x-7,y+e*4,84))
 def sail(i,j):
  t,u=i/26,j/27
  return A.lerp(B,t).lerp(C,u)+Vector((.18,-e*2.8,-1.23))*sin(pi*t)*sin(pi*u)
 for j in range(27):
  for i in range(26):
   m.add([sail(i,j),sail(i+1,j),sail(i+1,j+1),sail(i,j+1)],[(0,1,2,3)],'flame',True)
done(m)

m=Model('FloreDuPort',plants)
# Ombelles, digitales bleues, roses trémières et retombées de feuillage.
for idx,(x,y,w,d,z) in enumerate(patches[:11]):
 for i in range(32):
  a=x+U(-w*.5,w*.5)
  b=y+U(-d*.5,d*.5)
  color=pick([['petal','lav','amethyst'],['rose','warm','red'],['flower','daisy','rope']][idx%3])
  h=U(.368,.921)
  stem=[Vector((a,b,z)),Vector((a+.044,b-.058,z+.478*h)),Vector((a-.084,b+.036,z+h))]
  m.tube(stem,[.011,.008,.003],'pine',4)
  for j in range(7):
   s=stem[0].lerp(stem[1],j/7)
   t=2.39*j
   m.leaf(s,s+Vector((.144*cos(t),.144*sin(t),.113)),.042,'fern' if i%2 else 'spring')
  for j in range(6):
   t=2.39*j;f=1.-.086*j
   mid=stem[1].lerp(stem[2],.4+.12*j)
   tip=mid+Vector((cos(t),sin(t),.26))*.079*f
   m.beam(mid,tip,.016*f,color,.047*f,7)
   m.egg(tip,(.026*f,.024*f,.029*f),'flower' if idx%3!=2 else 'warm',5,3)
 for i in range(int(w*4.4)):
  a=x+U(-w*.444,w*.444)
  path=[]
  for j in range(14):
   u=j/13
   q=Vector((a+.074*sin(u*4+i),y-d*.5-.16-.162*min(1,u*7),78.885-.516*u+.052*sin(5*u)))
   path.append(q)
   for sign in (-1,1):
    m.leaf(q,q+Vector((.128*sign,-.127,-.122)),.061,pick(['fern','moss','leaf','spring']))
  m.tube(path,[.015]*14,'pine',4)
done(m)
save_blend('Primeveres')
