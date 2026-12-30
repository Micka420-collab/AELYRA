# Chaîne continue en deux plans | Crêtes d'Oréa
from mathutils import noise as ns
random.seed(913)
def gradient(x,y,z):
 return ns.noise(Vector((x,y,z)))
def relief(x,y,d,t):
 # Arêtes enveloppées, éperons obliques et couche de pierriers.
 u=x*.00415;v=y*.00415
 k=gradient(u*.944,v*.974,4.274)
 u+=.26*k+.084*gradient(u*3.1,v*3.34,2.1)
 v+=.19*gradient(u*1.2,v,1.441)+.077*gradient(u*2.9,v*2.766,1.41)
 cells=0.;last=1.;ampl=.63;freq=1.417
 for i in range(7):
  ridge=(1.-abs(gradient(u*freq,v*freq,1.42+.5*i)))**2
  cells+=ampl*ridge*last
  last=min(1.,ridge*1.463)
  freq*=2.071;ampl*=.531
 ridge1=.47+.049*cos(9*t)+.06*k
 shape=.293*exp(-((d-.247-.041*sin(13*t))/.093)**2)+.697*exp(-((d-ridge1)/.132)**2)+1.08*exp(-((d-.718+.092*sin(8*t))/.158)**2)
 elev=max(0.,shape)*(.616+.292*k+.169*cos(t*5)+.182*cos(t*11)+.145*cos(t*21))
 hills=15*gradient(x*.022,y*.021,.956)
 height= (.243+cells*.941)*304*elev+hills + (.09+.126*abs(k))*d*138
 return height-36 + 37*min(1,d*6)
m=Model('Aiguilles',architecture)
N=1056;M=124
vs=[];faces=[];ks=[]
for j in range(M+1):
 f=j/M
 for i in range(N):
  t=(i+U(-.238,.238))*tau/N;d=f+U(-.3,.3)/M
  r=452+d*826
  x=r*cos(t);y=r*.784*sin(t)
  h=relief(x,y,d,t)
  vs.append(Vector((x,y,h)))
for j in range(M):
 for i in range(N):
  a=i+j*N;bb=(i+1)%N+j*N;c=a+N;e=bb+N
  for face in [(a,c,e),(a,e,bb)] if abs(vs[e].z-vs[a].z)<abs(vs[bb].z-vs[c].z) else [(a,c,bb),(bb,c,e)]:
   v1,v2,v3=[vs[q] for q in face]
   center=(v1+v2+v3)/3
   norm=(v2-v1).cross(v3-v1).normalized()
   snow=155+29*gradient(center.x/46.,center.y/46.,.8)+norm.y*19.+33*cos(center.x*.007)
   if center.z>snow and norm.z>max(.24,.663-.00169*(center.z-snow)):
    k='snow'
   elif norm.z<.361:k='old'
   elif center.z<53 and norm.z>.64:k='pine'
   elif center.z<98 and norm.z>.39:k='sage'
   elif norm.z<.595:k='rock'
   else:k='tin'
   faces.append(face);ks.append(k)
m.add(vs,faces,ks,True)
done(m)
m=Model('Versants',plants)
for j in range(214):
 t=U(0,tau);r=U(504,739);cx=r*cos(t);cy=.784*r*sin(t)
 for q in range(random.randint(8,21)):
  x=cx+U(-12,12);y=cy+U(-9,9)
  a=atan2(y/.784,x);d=(hypot(x,y/.784)-452)/826
  h=relief(x,y,d,a)
  if h<3 or h>97:continue
  t=U(5,16);r=U(.123,.193)*t
  m.shape([(x,y,h-4,r*.61,r*.59),(x,y,h+.09*t,r,r),(x,y,h+.444*t,r*.48,r*.46),(x,y,h+.411*t,r*.726,r*.717),(x+.07,y,h+t,.02,.02)],pick(['pine','pine','fern','sage']),5,False)
done(m)
save_blend('Cretes')
