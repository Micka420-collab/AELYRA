import bpy as b,math as m,random,json,os
from mathutils import Vector
from math import sin,cos,pi
from pathlib import Path
destination=Path.cwd()/'Sauge_export'
destination.mkdir(exist_ok=False)
os.chdir(destination)
random.seed(8)
b.ops.wm.read_factory_settings(use_empty=True)
S=b.context.scene
palette='48271e 84452a b37746 e5c595 98816e 284656 447176 202427 d6a452 f6a944 506835 913f30 edd5b3 314958 416578 b95544 536655 795238 b58a61 705347'.split()
M=[]
for i,h in enumerate(palette):
 a=b.data.materials.new(['Charpente','Cedre','Chene','Enduit','Calcaire','Ardoise','Patine','Fer','Laiton','Feu','Feuille','Garance','Lin','Nuit','Canard','Tuile','Sauge','Noyer','Miel','Terre'][i]); a.use_nodes=True
 a.diffuse_color=tuple((x/255)**2.2 for x in bytes.fromhex(h))+(1,)
 bs=a.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=a.diffuse_color;bs.inputs['Roughness'].default_value=.55;bs.inputs['Metallic'].default_value=.7 if i in (7,8) else 0
 if i==9:bs.inputs['Emission Color'].default_value=(1,.36,.065,1);bs.inputs['Emission Strength'].default_value=3
 M.append(a)
parts={};layout=[];group='Structure'
def part(n):
 global name,objs
 name=n;objs=[]
def box(x,y,z,w,d,h,k,r=(0,0,0),shape=0):
 if shape:b.ops.mesh.primitive_cylinder_add(vertices=shape,radius=1,depth=2)
 else:b.ops.mesh.primitive_cube_add()
 a=b.context.object;a.location=(x,y,z);a.scale=(w/2,d/2,h/2);a.rotation_euler=r;a.data.materials.append(M[k]);objs.append(a);a.select_set(False)
def rod(p,q,w,k,n=0):
 v=Vector(q)-Vector(p);box(*((Vector(p)+Vector(q))/2),w,w,v.length,k,v.to_track_quat('Z','Y').to_euler(),n)
def finish():
 b.ops.object.select_all(action='DESELECT')
 for o in objs:o.select_set(True)
 a=objs[0];b.context.view_layer.objects.active=a
 if len(objs)>1:b.ops.object.join()
 b.ops.object.transform_apply(location=True,rotation=True,scale=True)
 a.name='SM_Sauge_'+name;parts[name]=a
 be=a.modifiers.new('Chanfrein','BEVEL');be.width=.009;be.segments=1;be.limit_method='ANGLE';be.use_clamp_overlap=False
 b.ops.object.modifier_apply(modifier=be.name)
 b.ops.object.mode_set(mode='EDIT');b.ops.mesh.select_all(action='SELECT');b.ops.uv.smart_project(island_margin=.003);b.ops.object.mode_set(mode='OBJECT')
 a.select_set(False)
def put(n,x=0,y=0,z=0,t=0,g=None):
 layout.append([n,x,y,z,t,g or group])
def done(*args):finish();put(name,*args)
W=9.648;D=7.628;w=W/2
part('Dalle')
box(0,D/2,-.25,W+.35,D+.35,.36,4)
for i in range(32):box(0,(i+.5)*D/32,-.035,W,D/32-.003,.07,random.choice([1,17,2]))
done()
part('Pan');box(0,0,1.7,W/3,.18,3.4,3);finish()
part('Baie')
for s in [-1,1]:
 box(s*1.14,0,1.7,.936,.18,3.4,3)
 box(s*.70,-.06,1.72,.11,.29,1.86,0)
for z,h in [(.42,.84),(3,.8)]:box(0,0,z,1.36,.18,h,3)
for z in [.84,2.6]:box(0,0,z,1.68,.44,.12,2)
box(0,0,1.72,1.31,.03,1.7,9)
for i in range(-1,2):box(i*.32,-.05,1.72,.045,.15,1.73,7)
for z in [1.32,1.86,2.32]:box(0,-.05,z,1.34,.15,.05,7)
finish()
part('Volet')
for i in range(5):box((i-2)*.12,0,0,.117,.07,1.7,6)
for s in [-1,1]:box(0,-.05,.56*s,.6,.05,.083,0)
rod((-.25,-.055,-.5),(.25,-.055,.5),.075,0);finish()
part('Portique')
for s in [-1,1]:box(s*1.21,0,1.7,.796,.2,3.4,3);box(s*.82,-.05,1.24,.17,.34,2.48,0)
box(0,0,2.94,1.66,.2,.92,3);box(0,-.06,2.46,2,.37,.18,0);finish()
part('Porte')
for i in range(9):box((i+.5)*.16,0,1.18,.158,.095,2.34,1)
for z in [.23,1.98]:box(.72,-.06,z,1.43,.05,.1,7)
box(.72,-.07,1.53,.5,.055,.5,8,(0,pi/4,0));box(.72,-.11,1.53,.39,.04,.39,6,(0,pi/4,0))
for i in range(8):
 t=i*pi/4;rod((.72,-.14,1.53),(.72+.23*cos(t),-.14,1.53+.23*sin(t)),.03,8)
done(-.72,0,0,0,'Entree')
part('Poignee');box(0,0,0,.11,.11,.18,8,(pi/2,0,0),12);finish();put('Poignee',.56,-.1,1.04,0,'Entree')
for back in (False,True):
 for i in [-1,0,1]:
  x=i*W/3;y=D+.09 if back else -.09;t=pi if back else 0
  g='Facade '+str(len(layout))
  put('Pan' if back and i==0 else 'Portique' if i==0 else 'Baie',x,y,0,t,g)
  if i:
   for s in [-1,1]:put('Volet',x+s*1.13,y+(.16 if back else -.16),1.72,t,'Volets')
part('MurLateral')
box(0,D/2,1.7,.18,D,.3+3.1,3)
for i in range(4):box(0,(i+.5)*D/4,1.73,.26,.18,3.46,0)
finish()
for s in [-1,1]:put('MurLateral',s*(w+.09))
part('Ossature')
for y in [-.13,D+.13]:
 for i in range(4):box((i-1.5)*W/3,y,1.74,.22,.33,3.48,0)
 for z in [2.91,3.35]:box(0,y,z,W+.42,.29,.18,0)
 for i in [-1,0,1]:
  for s in [-1,1]:rod((i*W/3+s*1.48,y,2.15),(i*W/3+s*.84,y,2.9),.145,1)
for s in [-1,1]:
 for z in [.19,3.33]:box(s*(w+.12),D/2,z,.24,D,.24,0)
done()
group='Toit'
part('Pignon')
for i in range(35):
 x=(i-17)*.276;h=2.74-abs(x)*.54;box(x,0,h/2,.276,.17,h,3)
for i in [-3,-2,-1,0,1,2,3]:
 x=i*1.24;h=2.72-abs(x)*.54;box(x,-.1,h/2,.15,.16,h,0)
for d,k,y in [(1.26,0,-.21),(1.08,8,-.25),(.97,9,-.3)]:box(0,y,1.16,d,d,.1,k,(pi/2,0,0),32)
for i in range(12):
 t=i*pi/6;rod((0,-.38,1.16),(.5*cos(t),-.38,1.16+.5*sin(t)),.04,7)
finish();put('Pignon',0,-.09,3.4);put('Pignon',0,D+.09,3.4,pi)
part('Toiture')
for s in [-1,1]:
 t=s*m.atan(.54)
 box(s*2.7,D/2,4.71,6.17,D+1.25,.17,0,(0,t,0))
 for j in range(17):
  x=(j+.52)*.32
  for i in range(21):box(s*x,-.5+i*.43,6.32-x*.54,.42,.424,.083,random.choice([5,13,5,14]),(0,t+s*.105,0))
 for y in [-.81,D+.81]:
  rod((0,y,6.33),(s*5.54,y,3.34),.22,1);rod((0,y-.1,6.35),(s*5.54,y-.1,3.36),.055,8)
box(0,D/2,6.43,.29,.29,D+1.8,6,(pi/2,0,0),10)
done()
part('Cheminee')
for i in range(10): box(0,0,.11+i*.22,.77,.73,.219,random.choice([3,4]))
for z in [1.85,2.23]:box(0,0,z,1,.95,.16,0)
done(-2.9,6.6,4.46)
group='Jardin'
part('Lanterne')
box(0,0,.25,.25,.25,.42,9)
for s in [-1,1]:
 for v in [-1,1]:box(.13*s,.13*v,.25,.033,.033,.46,7)
for z in [0,.48]:box(0,0,z,.35,.35,.07,7)
for i in range(5):box(0,0,.52+i*.04,.4-i*.078,.4-i*.078,.05,8 if i==4 else 6)
finish()
part('Jardiniere')
box(0,0,.22,1.92,.58,.44,1)
for z in [.08,.39]:box(0,0,z,1.96,.6,.06,7)
for i in range(48):
 x=random.uniform(-.88,.88);y=random.uniform(-.2,.2);z=random.uniform(.52,.92);rod((x,0,.4),(x,y,z),.031,10,5);box(x,y,z,.125,.1,.25,10,(random.random(),.45,0),6)
 if i%2:box(x,y,z+.13,.118,.118,.11,random.choice([11,12,15]),shape=7)
finish()
for s in [-1,1]:put('Lanterne',s*1.18,-.34,1.38);put('Jardiniere',s*3.22,-.53,0)
part('Marche')
for i in range(3):box(0,-.24-i*.43,-.11-i*.14,2.7+i*.17,.46,.2,4)
done()
group='Sejour'
def legs(w,d,h):
 for s in [-1,1]:
  for t in [-1,1]:
   x,y=s*(w/2-.08),t*(d/2-.08)
   box(x,y,h/2,.095,.095,h,0);box(x,y,.09,.11,.11,.04,8)
part('Table');legs(1.7,1,.75)
for j in range(5):box(0,(j-2)*.2,.79,1.76,.197,.08,2)
done(-2.76,3)
part('Chaise');legs(.55,.55,.44);box(0,0,.47,.56,.56,.1,14)
for s in [-1,1]:box(s*.2,.24,.79,.07,.07,.8,0)
for z in [.83,1.08]:box(0,.24,z,.46,.07,.13,2)
finish()
for s in [-1,1]:put('Chaise',-2.76,3+s*.89,0,pi if s<0 else 0)
part('Tapis')
for i,k in enumerate([11,8,14,8,14]):box(0,0,.009+i*.005,3.15-i*.13,3.42-i*.13,.012,k)
for i in range(-3,4):box(i*.32,0,.036,.2,.2,.012,8,(0,0,pi/4))
done(-2.76,3)
part('Assiette');box(0,0,.02,.31,.31,.04,12,shape=24);box(0,0,.04,.27,.27,.016,8,shape=24);finish()
for s in [-1,1]:put('Assiette',-2.76,3+s*.28,.83)
part('Flacon')
for z,d,h,k in [(.11,.145,.22,6),(.26,.065,.09,6),(.31,.075,.05,8)]:box(0,0,z,d,d,h,k,shape=12)
done(-3.33,3,.83)
part('Bougie');box(0,0,.1,.091,.091,.2,12,shape=12);box(0,0,.235,.047,.047,.07,9,shape=6);done(-2.21,3,.83)
part('Bibliotheque')
for s in [-1,1]:box(.84*s,0,1.1,.09,.43,2.2,0)
for i in range(6):box(0,0,.06+.42*i,1.74,.44,.07,2)
done(4.39,3,0,-pi/2)
for i in range(4):
 part('Livre'+str(i));box(0,0,.143,.08,.23,.28,12);box(0,-.12,.15,.09,.035,.3,[11,14,16,1][i])
 for z in [.04,.24]:box(0,-.14,z,.09,.014,.025,8)
 finish()
 for j in range(7):put(name,4.36,3.7-j*.104,.097+i*.42,-pi/2)
part('Atre')
for s in [-1,1]:
 for j in range(5):box(.73*s,0,.127+j*.26,.33,.7,.25,4)
box(0,0,1.34,1.95,.85,.16,0);box(0,.16,2.39,1.32,.46,1.95,4)
for j in range(5):box((j-2)*.22,0,.13,.21,.21,.56,1,(pi/2,0,0),9)
done(-1.86,7)
put('Lanterne',-1.86,6.83,1.42)
group='Cuisine'
part('Buffet');box(0,0,.49,1.85,.68,.98,1);box(0,0,1,1.96,.79,.09,4)
for s in [-1,1]:
 box(s*.45,-.35,.49,.84,.06,.87,2);box(s*.13,-.41,.63,.08,.09,.08,8)
done(-4.3,5.84,0,pi/2)
put('Flacon',-4.25,5.36,1.045);put('Assiette',-4.26,6.17,1.045)
group='Chambre'
part('Lit');legs(1.9,2.35,.4);box(0,0,.39,1.94,2.4,.22,0);box(0,0,.6,1.9,2.35,.23,12);box(0,1.2,.82,2,.13,1.26,2)
done(2.82,5.78)
part('Couette');box(0,0,.072,1.95,1.62,.144,14)
for y in [-.63,.65]:box(0,y,.145,1.96,.057,.015,8)
done(2.82,5.41,.715)
part('Oreiller');box(0,0,.09,.76,.44,.18,12);finish()
for s in [-1,1]:put(name,2.82+s*.47,6.62,.72)
part('Chevet');legs(.62,.62,.65);box(0,0,.65,.65,.65,.09,2);done(1.27,6.55);put('Bougie',1.27,6.55,.695)
part('Coffre');box(0,0,.34,1.36,.74,.68,1)
for x in [-.5,.5]:box(x,0,.35,.08,.76,.7,7)
box(0,-.39,.53,.18,.06,.2,8);done(2.85,1.48)
part('Couvercle');box(0,-.38,.08,1.4,.76,.16,2);done(2.85,1.86,.68)
os.makedirs('FBX',exist_ok=True)
geo={}
for n,a in parts.items():
 b.ops.object.select_all(action='DESELECT');a.select_set(True);b.context.view_layer.objects.active=a
 b.ops.export_scene.fbx(filepath=os.path.abspath('FBX/'+a.name+'.fbx'),use_selection=True,bake_anim=False)
 me=a.data;me.calc_loop_triangles()
 geo[n]=[[round(c,4) for v in me.vertices for c in v.co],[c for tri in me.loop_triangles for c in (*tri.vertices,M.index(me.materials[tri.material_index]))]]
json.dump(layout,open('layout.json','w'),indent=1)
assert len(parts)==34 and len(layout)==79
assert all(a.data.uv_layers and len(a.data.polygons) for a in parts.values())
template=r"""<!doctype html><meta charset=utf-8><title>Oréa • Maison Sauge</title>
<style>body{margin:0;background:radial-gradient(ellipse at 38% 50%,#526265,#102029 70%);color:#ffebc5;font:16px Georgia}canvas{width:calc(100% - 290px);height:100vh;touch-action:none}aside{position:absolute;right:0;top:0;width:245px;background:#102029ed;padding:20px;height:calc(100vh - 40px);overflow:auto;border-left:1px solid #ad8b59}h1{font-weight:400}small{color:#ddbf86;letter-spacing:2px}button,select{background:#203b3e;color:inherit;padding:9px;border:1px solid #997548;margin:3px;border-radius:6px;cursor:pointer}select{width:96%}button:hover{background:#387369}p{line-height:1.55;color:#b8d2cf}</style>
<canvas id="v"></canvas><aside><small>A E L Y R A　 /　 ORÉA</small><h1>Maison Sauge</h1>
<button onclick="inside=!inside;el=inside?1.12:.45;draw()">Intérieur / Extérieur</button><button onclick="door()">Porte</button>
<p>Glisse pour tourner la vue.<br>Molette pour zoomer.</p>
<small>PIÈCE ACTIVE</small><select id="sel" onchange="i=+this.value;draw()"></select>
<div id="controls"></div>
<button onclick="edit(a=>a[4]+=Math.PI/12)">Rotation 15°</button><button onclick="edit(a=>a[6]=((a[6]||0)+1)%5)">Teinte</button>
<button onclick="edit(a=>a[7]=!a[7])">Masquer / Afficher</button>
<button onclick="edit(a=>{let c=a.slice();c[1]+=.5;i=L.push(c)-1})">Dupliquer</button>
<button onclick="if(hist.length){[L,i]=hist.pop();refresh()}">Annuler</button>
<p id="info"></p><button onclick="save()">Exporter le plan JSON</button>
<p>Étude 3D • placement libre sans collisions. Session temporaire.</p></aside>
<script>
const [G,initial,P]=DATA;
let L=structuredClone(initial),i=0,hist=[],inside=false,az=.53,el=.45,zoom=8.5
function edit(f){hist.push([structuredClone(L),i]);f(L[i]);refresh()}
function door(){edit(()=>{let a=L.find(x=>x[0]=='Porte'),h=L.find(x=>x[0]=='Poignee');let t=a[4]>.1?-Math.PI/2:Math.PI/2,x=h[1]-a[1],y=h[2]-a[2];h[1]=a[1]+x*Math.cos(t)-y*Math.sin(t);h[2]=a[2]+x*Math.sin(t)+y*Math.cos(t);a[4]+=t;h[4]+=t})}
function save(){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(L)]));a.download='Sauge.json';a.click()}
for(let j=1;j<=3;j++)for(let s of [-1,1])controls.innerHTML+='<button onclick="edit(a=>a['+j+']+='+s+'*.1)">'+'XYZ'[j-1]+(s<0?' −': ' +')+'</button>'
function refresh(){sel.innerHTML=L.map((a,j)=>'<option value="'+j+'">'+(j+1)+' · '+a[0]+' / '+a[5]+'</option>').join('');sel.value=i;draw()}
const gl=v.getContext('webgl'),pr=gl.createProgram()
function shader(k,s){let a=gl.createShader(k);gl.shaderSource(a,s);gl.compileShader(a);if(!gl.getShaderParameter(a,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(a));gl.attachShader(pr,a)}
shader(gl.VERTEX_SHADER,`attribute vec3 p,c,n; uniform vec3 pos,R,U,D,tint;uniform mat3 rot;varying vec3 col;void main(){vec3 x=rot*p+pos;gl_Position=vec4(dot(x,R),dot(x,U),dot(x,D),1.);col=c*tint*(.58+.6*max(0.,dot(rot*n,normalize(vec3(-.6,-.6,1.)))));}`)
shader(gl.FRAGMENT_SHADER,'precision mediump float;varying vec3 col;void main(){gl_FragColor=vec4(col,1.);}')
gl.linkProgram(pr);gl.useProgram(pr);gl.enable(gl.DEPTH_TEST)
let B={},C=P.map(h=>h.match(/../g).map(x=>parseInt(x,16)/255))
for(let [name,[p,f]] of Object.entries(G)){
 let arr=[],buf=gl.createBuffer()
 for(let j=0;j<f.length;j+=4){
 let [a,b,c]=f.slice(j,j+3).map(k=>p.slice(k*3,k*3+3)),u=b.map((x,k)=>x-a[k]),w=c.map((x,k)=>x-a[k]),n=[0,1,2].map(k=>u[(k+1)%3]*w[(k+2)%3]-u[(k+2)%3]*w[(k+1)%3]);n=n.map(x=>x/(Math.hypot(...n)||1))
 for(let q of [a,b,c])arr.push(...q,...C[f[j+3]],...n)}
 gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.STATIC_DRAW);B[name]=[buf,arr.length/9]}
let loc=k=>gl.getUniformLocation(pr,k),set=(k,...x)=>gl.uniform3f(loc(k),...x)
function draw(){
 v.width=v.clientWidth*1.5;v.height=v.clientHeight*1.5;gl.viewport(0,0,v.width,v.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
 let a=Math.cos(az),b=Math.sin(az),e=Math.cos(el),f=Math.sin(el),r=v.height/v.width/zoom
 set('R',a*r,b*r,0);set('U',-b*f/zoom,a*f/zoom,e/zoom);set('D',-b*e/40,a*e/40,-f/40)
 info.textContent=L[i].slice(1,4).map(x=>x.toFixed(2)).join(' • ')+' m'+(L[i][7]?' • masqué':'')
 L.forEach(([name,x,y,z,t,g,h,off],j)=>{
 if(off||inside&&g=='Toit')return
 let [buf,count]=B[name];gl.bindBuffer(gl.ARRAY_BUFFER,buf)
 ;['p','c','n'].forEach((k,l)=>{let id=gl.getAttribLocation(pr,k);gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,3,gl.FLOAT,false,36,l*12)})
 set('pos',x,y-3.8,z-(inside?1:2.6));set('tint',...[[1,1,1],[.55,1.25,1.35],[1.35,.72,.56],[1.32,1.27,1.13],[.65,.76,1.25]][h||0])
 let c=Math.cos(t),s=Math.sin(t);gl.uniformMatrix3fv(loc('rot'),false,[c,s,0,-s,c,0,0,0,1]);gl.drawArrays(gl.TRIANGLES,0,count)})}
v.onpointermove=e=>{if(e.buttons){az-=e.movementX*.01;el=Math.max(.04,Math.min(1.56,el+e.movementY*.01));draw()}}
v.onwheel=e=>{zoom=Math.min(24,Math.max(2,zoom+e.deltaY*.005));draw()};onresize=refresh;refresh()
</script>
"""
Path("Maison-Sauge.html").write_text(template.replace("DATA;",json.dumps([geo,layout,palette],separators=(',',':'))+";"),encoding="utf-8")
for n,x,y,z,t,g in layout:
 a=parts[n].copy();S.collection.objects.link(a);a.location=(x,y,z);a.rotation_euler.z=t;a['zone']=g
for a in parts.values():b.data.objects.remove(a,do_unlink=True)
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Maison-Sauge.blend'))
