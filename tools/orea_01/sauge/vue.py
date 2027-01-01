# SPDX-License-Identifier: GPL-3.0-or-later
"""Run from the export directory with the generated blend file open in background."""
import bpy as b,math,random,sys,os
from mathutils import Vector
from math import pi,cos,sin
S=b.context.scene;S.render.engine='CYCLES';S.cycles.use_denoising=False
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
S.cycles.samples=int(args[0]) if args else 12;S.cycles.transparent_max_bounces=24;S.cycles.max_bounces=5;S.cycles.adaptive_threshold=.022;S.cycles.sample_clamp_indirect=3
S.render.resolution_x=int(args[1]) if len(args)>1 else 1200
S.render.resolution_y=round(S.render.resolution_x*.5625);S.render.resolution_percentage=100
S.view_settings.look='AgX - Medium High Contrast'
S.render.image_settings.file_format='PNG'
U=random.uniform;random.seed(54)
def light(typ,pos,power,color,size,target=None):
 b.ops.object.light_add(type=typ,location=pos);o=b.context.object
 o.data.energy=power;o.data.color=color
 if typ=='SUN':o.data.angle=size
 elif typ=='AREA':o.data.size=size
 else:o.data.shadow_soft_size=size
 if target:o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
 return o
def cube(pos,d,mat,bevel=.004):
 import bmesh
 mesh=b.data.meshes.new(mat);bm=bmesh.new();bmesh.ops.create_cube(bm,size=1);bm.to_mesh(mesh);bm.free()
 for v in mesh.vertices:v.co=Vector(tuple(x*y for x,y in zip(v.co,d)))
 o=b.data.objects.new(mat,mesh);S.collection.objects.link(o);o.location=pos
 o.data.materials.append(b.data.materials[mat])
 if mat in ('Quai','Noyer','Fer','Charpente') and b.data.images.get('Matieres.png'):
  uv=mesh.uv_layers.new(name='Matiere');shift=random.uniform(.092,.392)
  for face in mesh.polygons:
   for j in face.loop_indices:
    p=mesh.vertices[mesh.loops[j].vertex_index].co
    uv.data[j].uv=(shift+.157*p.y/max(.01,d[1]),.755+.46*p.x/d[0]) if d[0]>d[2] else (.244+.26*p.x/d[0],.754+.47*p.z/d[2])
 if bevel:
  mod=o.modifiers.new('Bords','BEVEL');mod.width=bevel;mod.segments=2
 return o
def sky():
 S.world=b.data.worlds.new('Soir');S.world.use_nodes=True;nt=S.world.node_tree
 t=nt.nodes.new('ShaderNodeTexCoord');sep=nt.nodes.new('ShaderNodeSeparateXYZ');nt.links.new(t.outputs['Normal'],sep.inputs[0])
 ab=nt.nodes.new('ShaderNodeMath');ab.operation='ABSOLUTE';nt.links.new(sep.outputs[2],ab.inputs[0])
 r=nt.nodes.new('ShaderNodeValToRGB');nt.links.new(ab.outputs[0],r.inputs[0])
 r.color_ramp.elements[0].color=(3.41,2.138,1.261,1);r.color_ramp.elements[1].color=(.102,.31,.752,1);r.color_ramp.elements[1].position=.39
 nt.links.new(r.outputs[0],nt.nodes['Background'].inputs[0]);nt.nodes['Background'].inputs[1].default_value=.369
 noise=nt.nodes.new('ShaderNodeTexNoise');nt.links.new(t.outputs['Normal'],noise.inputs[0]);noise.inputs['Scale'].default_value=7;noise.inputs['Detail'].default_value=7;noise.inputs['Roughness'].default_value=.69
 cloud=nt.nodes.new('ShaderNodeValToRGB');nt.links.new(noise.outputs[0],cloud.inputs[0])
 cloud.color_ramp.elements[0].position=.35;cloud.color_ramp.elements[0].color=(.59,.67,.85,1)
 cloud.color_ramp.elements[1].position=.65;cloud.color_ramp.elements[1].color=(1.74,1.49,1.34,1)
 mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.83
 nt.links.new(r.outputs[0],mix.inputs[1]);nt.links.new(cloud.outputs[0],mix.inputs[2])
 nt.links.new(mix.outputs[0],nt.nodes['Background'].inputs[0])
sky()
light('SUN',(-10,-4.9,2.87),5.06,(1,.723,.488),.069,(0,0,0))
for s in [-1,1]:
 light('AREA',(3.22*s,.49,1.72),120,(1,.63,.35),1.45,(3.22*s,3,1))
 light('AREA',(3.22*s,7.37,1.72),145,(1,.66,.41),1.45,(3.22*s,4,1))
light('AREA',(0,3.8,3.35),115,(1,.74,.53),4,(0,3,0))
mat=b.data.materials['Noyer'].copy();mat.name='Quai';bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Coat Weight'].default_value=.8;bs.inputs['Coat Roughness'].default_value=.068
nt=mat.node_tree
water=nt.nodes.new('ShaderNodeTexNoise');water.inputs['Scale'].default_value=1.86
water.inputs['Detail'].default_value=5;water.inputs['Distortion'].default_value=.54
tc=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(tc.outputs['Object'],water.inputs['Vector'])
ramp=nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position=.418;ramp.color_ramp.elements[1].position=.619
nt.links.new(water.outputs[0],ramp.inputs[0]);nt.links.new(ramp.outputs[0],bs.inputs['Coat Weight'])
for node in mat.node_tree.nodes:
 if node.type=='TEX_NOISE':node.inputs['Scale'].default_value*=.69
 if node.type=='BUMP':node.inputs['Distance'].default_value*=.27
# Contre-jour venant de la passe et gouttes sur les planches.
light('AREA',(-7,1.3,4.1),1360,(1,.685,.396),3.29,(0,-2.5,-.4))
light('AREA',(-7,-3,3.8),720,(1,.78,.56),4.8,(0,-5,-.4))
for j in range(43):
 for i in range(5):cube(((i-2)*4.46+.76*(j%4-2),-10+j*.307,-.556+U(-.004,.004)),(4.451,.297,.13),'Quai',.005)
cube((0,5,-.57),(15,10,.14),'Noyer')
for s in [-1,1]:
 for j in range(8):
  y=8-j*2.35;cube((s*6.86,y,.077),(.19,.19,1.16),'Charpente')
  cube((s*6.86,y,.67),(.23,.23,.06),'Fer')
 for z in [.18,.52]:cube((s*6.86,0,z),(.14,19,.13),'Noyer')
sea=b.data.materials['Ardoise'].copy();sea.name='Mer';bs=sea.node_tree.nodes.get('Principled BSDF');bs.inputs['Coat Weight'].default_value=.86
for node in sea.node_tree.nodes:
 if node.type=='TEX_NOISE':node.inputs['Scale'].default_value*=.23
 if node.type=='BUMP':node.inputs['Strength'].default_value=.59
cube((0,0,-1.34),(900,900,.12),'Mer',0)
# Set dressing for the render only
def coil(x,y):
 b.ops.mesh.primitive_cylinder_add(vertices=24,radius=.214,depth=1.15,location=(x,y,.04))
 post=b.context.object;post.data.materials.append(b.data.materials['Cedre'])
 deck=post.data;layer=deck.uv_layers.new(name='Matiere')
 for j,loop in enumerate(deck.loops):
  p=deck.vertices[loop.vertex_index].co
  layer.data[j].uv=(.25+.215*sin(4*math.atan2(p.y,p.x)),.75+.39*p.z)
 bevel=post.modifiers.new('Bord','BEVEL');bevel.width=.018;bevel.segments=3
 for z in [.48,-.41]:
  b.ops.mesh.primitive_cylinder_add(vertices=24,radius=.218,depth=.056,location=(x,y,z))
  b.context.object.data.materials.append(b.data.materials['Fer'])
 for j in range(3):
  rope=b.data.curves.new('Amarre','CURVE');rope.dimensions='3D';rope.bevel_depth=.016;rope.bevel_resolution=1
  spline=rope.splines.new('POLY');spline.points.add(959)
  for i,p in enumerate(spline.points):
   t=i*pi/120;f=t*22+2*pi*j/3;rad=.242+.015*cos(f)
   p.co=(x+rad*cos(t),y+rad*sin(t),.11+.0088*t+.015*sin(f),1)
  obj=b.data.objects.new('Amarre',rope);S.collection.objects.link(obj);rope.materials.append(b.data.materials['Miel'])
coil(-1.15,-7.76)
# The tree stands next to the boardwalk, off the right edge of the frame.
def branch(p,q,r):
 d=Vector(q)-Vector(p)
 b.ops.mesh.primitive_cone_add(vertices=9,radius1=r,radius2=r*.53,depth=d.length,location=(Vector(p)+Vector(q))/2)
 o=b.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(b.data.materials['Charpente'])
branch((9.81,-4,-1.7),(9.15,-4,6.17),.245)
vs=[];fs=[];colors=[]
def maple(p,size,tilt):
 from mathutils import Euler
 mat=Euler((tilt,U(-.32,.32),U(0,6.28))).to_matrix()
 offset=len(vs);vs.append(Vector(p))
 for j in range(10):
  a=j*pi/5;l=size*(1 if j%2==0 else .44)
  vs.append(Vector(p)+mat@Vector((l*cos(a),l*sin(a),.13*l)))
 color=random.randrange(3)
 for k in range(10):
  fs.append((offset,offset+1+k,offset+1+(k+1)%10));colors.append(color)
for i in range(6):
 p=(9.15,-4,4.5+.23*i);q=(U(5.41,7.42),U(-6,-2.36),U(4.42,5.82));branch(p,q,.043)
 for k in range(24):maple(Vector(p).lerp(Vector(q),U(.3,.96))+Vector((U(-.42,.42),U(-.49,.49),U(-.42,.45))),U(.071,.145),U(-1.5,1.5))
 for j in range(4):
  end=Vector(q)+Vector((U(-1.28,.43),U(-1,1),U(-.46,.85)))
  branch(q,end,.021)
  for k in range(19):maple(end+Vector((U(-.82,.82),U(-.8,.8),U(-.44,.44))),U(.055,.144),U(-1.66,1.66))
for j in range(88):maple((U(1,6.5),U(-7,-.9),-.481),U(.032,.086),.021)
me=b.data.meshes.new('Erable');me.from_pydata(vs,[],fs)
for rgb in [(.33,.031,.009,1),(.62,.094,.017,1),(.145,.012,.007,1)]:
 leaf=b.data.materials['Garance'].copy();bs=leaf.node_tree.nodes.get('Principled BSDF')
 leaf.node_tree.links.remove(bs.inputs['Base Color'].links[0]);bs.inputs['Base Color'].default_value=rgb
 bs.inputs['Emission Color'].default_value=rgb;bs.inputs['Emission Strength'].default_value=.21;me.materials.append(leaf)
for face,col in zip(me.polygons,colors):face.material_index=col
S.collection.objects.link(b.data.objects.new('Erable',me))
# Les rameaux masqués partagent la planche du petit érable.
if b.data.materials.get('Rivage'):
 tree=b.data.materials['Rivage']
 vs=[];fs=[];uvs=[]
 for j in range(119):
  origin=Vector((U(5.38,7.78),U(-5.4,-3.21),U(4.6,6.52)))
  d=Vector((U(-.9,-.17),U(-.35,.35),U(-.88,-.43)))
  side=Vector((U(.34,.693),U(-.47,.47),-.276))
  q=len(vs)
  vs.extend([origin-side,origin+side,origin+side+d,origin-side+d])
  fs.append((q,q+1,q+2,q+3));uvs.extend([(.004,.504),(.496,.504),(.496,.996),(.004,.996)])
 me=b.data.meshes.new('Rameaux');me.from_pydata(vs,[],fs);me.materials.append(tree)
 uv=me.uv_layers.new(name='Matiere')
 for j,u in enumerate(uvs):uv.data[j].uv=u
 S.collection.objects.link(b.data.objects.new('Rameaux',me))
for row in range(3):
 mat=b.data.materials.new('Falaise');mat.use_nodes=True;shader=mat.node_tree.nodes.get('Principled BSDF')
 shader.inputs['Base Color'].default_value=(.105,.145,.2,1);shader.inputs['Emission Color'].default_value=(.405,.444,.512,1);shader.inputs['Emission Strength'].default_value=.69-.109*row
 vs=[];fs=[]
 for i in range(2201):
  t=2*pi*i/2200;rad=150-35*row;z=rad*(.021+.012*(2-row)+.021*sin(t*9+row*2)+.014*cos(t*19+row)+.004*sin(47*t)+sum(.004*sin((73*2**n)*t+row)/(1.65**n) for n in range(6))+U(0,.002))
  for h in [-5,z]:vs.append((rad*cos(t),rad*sin(t),h))
  if i:fs.append((2*i-2,2*i,2*i+1,2*i-1))
 me=b.data.meshes.new('Falaises');me.from_pydata(vs,[],fs);me.materials.append(mat);S.collection.objects.link(b.data.objects.new('Falaises',me))
# Rivets de ponton et amarres.
verts=[];polys=[]
for j in range(32):
 for i in range(-2,3):
  x=i*4.46+.76*(j%4-2)
  for s in [-1,1]:
   for t in [-1,1]:
    a=len(verts)
    for k in range(8):
     verts.append((x+2.151*s+.014*cos(k*pi/4),-10+j*.307+.096*t+.014*sin(k*pi/4),-.487))
    polys.append(tuple(range(a,a+8)))
mesh=b.data.meshes.new('Clous');mesh.from_pydata(verts,[],polys);mesh.materials.append(b.data.materials['Fer'])
S.collection.objects.link(b.data.objects.new('Clous',mesh))
def skiff(x,y,t):
 # Sections successives entre étrave et étambot, deux voiles sous tension.
 def point(u,v,z):
  return x+cos(t)*u-sin(t)*v,y+sin(t)*u+cos(t)*v,z
 def surface(label,vs,fs,k):
  m=b.data.meshes.new(label);m.from_pydata(vs,[],fs)
  m.materials.append(b.data.materials[k]);S.collection.objects.link(b.data.objects.new(label,m))
 vs=[];fs=[]
 for j in range(13):
  u=(j-6)/6
  w=.012+.63*(1-u*u)
  h=-.873+.244*u*u
  for a,z in [(-w,h),(-w*.54,-1.34),(0,-1.46),(w*.54,-1.34),(w,h)]:
   vs.append(point(2.24*u,a,z))
  if j:
   for l in range(5):
    q=(l+1)%5;i=j*5;fs.append((i+l,i+q,i-5+q,i-5+l))
 surface('Carène',vs,fs,'Charpente')
 for sign,d,h in [(-1,1.34,2.1),(1,1.76,3.14)]:
  vs=[];fs=[]
  for j in range(11):
   f=j/10
   for k in range(9):
    u=k/8
    vs.append(point(sign*(.082+(.01+d*(1-f))*u),.35*sin(pi*u)*(1-f),h*f+(-.524+.155*u-.13*sin(pi*u))*(1-f)))
    if j and k:
     a=j*9+k;fs.append((a-10,a-9,a,a-1))
  surface('Voile',vs,fs,'Lin')
  branch(point(sign*(d+.135),0,-.705),point(0,0,h),.014)
 branch(point(0,0,-.89),point(0,0,3.4),.048)
 surface('Flamme', [point(0,0,3.18),point(0,0,3.41),point(.74,.08,3.25)],[(0,1,2)],'Garance')
skiff(-38,32,-.32)
b.ops.object.camera_add();c=b.context.object;S.camera=c
c.data.dof.use_dof=True;c.data.dof.aperture_fstop=3.5
light('AREA',(4.76,-4,4.2),339,(.56,.74,1),4.4,(2,-.25,1.4))
views={'Quai':((3.26,-5.08,.97),(5.118,-1.16,.232),39),'Jardin':((-1.86,-5.066,1.158),(-3.971,-.729,.606),44),'Facade':((6.01,-16.13,2.08),(-.32,.12,2.49),39),'Seuil':((1.77,-5.64,1.43),(0,-.2,1.36),35),'Salle':((.05,1.16,1.49),(-2.49,5.37,1.36),28)}
# Réduction du bruit en préservant les contours sur les vues de contrôle.
S.use_nodes=True
compo=S.node_tree
if 'CompositorNodeBilateralblur' in dir(b.types):
 filtre=compo.nodes.new('CompositorNodeBilateralblur')
 filtre.iterations=1;filtre.sigma_color=.075;filtre.sigma_space=1.6
 rendu=next(n for n in compo.nodes if n.type=='R_LAYERS')
 sortie=next(n for n in compo.nodes if n.type=='COMPOSITE')
 for socket in filtre.inputs[:2]:compo.links.new(rendu.outputs[0],socket)
 halo=compo.nodes.new('CompositorNodeGlare')
 halo.glare_type='FOG_GLOW';halo.quality='HIGH';halo.threshold=1.42;halo.size=7;halo.mix=-.68
 compo.links.new(filtre.outputs[0],halo.inputs[0]);compo.links.new(halo.outputs[0],sortie.inputs[0])
for n in args[2:] or views:
 pos,target,lens=views[n];c.location=pos;c.data.lens=lens;c.rotation_euler=(Vector(target)-c.location).to_track_quat('-Z','Y').to_euler()
 c.data.dof.focus_distance=(Vector(target)-c.location).length
 S.render.filepath=os.path.abspath('Sauge-'+n+'.png');b.ops.render.render(write_still=True)
