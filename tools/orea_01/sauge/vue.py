# SPDX-License-Identifier: GPL-3.0-or-later
"""Run from the export directory with the generated blend file open in background."""
import bpy as b,math,random,sys,os
from mathutils import Vector
from math import pi,cos,sin
S=b.context.scene;S.render.engine='CYCLES';S.cycles.use_denoising=False
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
S.cycles.samples=int(args[0]) if args else 12;S.cycles.max_bounces=4;S.cycles.adaptive_threshold=.033;S.cycles.sample_clamp_indirect=3
S.render.resolution_x=int(args[1]) if len(args)>1 else 1200
S.render.resolution_y=round(S.render.resolution_x*.6);S.render.resolution_percentage=100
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
 if bevel:
  mod=o.modifiers.new('Bords','BEVEL');mod.width=bevel;mod.segments=2
 return o
def sky():
 S.world=b.data.worlds.new('Soir');S.world.use_nodes=True;nt=S.world.node_tree
 t=nt.nodes.new('ShaderNodeTexCoord');sep=nt.nodes.new('ShaderNodeSeparateXYZ');nt.links.new(t.outputs['Normal'],sep.inputs[0])
 ab=nt.nodes.new('ShaderNodeMath');ab.operation='ABSOLUTE';nt.links.new(sep.outputs[2],ab.inputs[0])
 r=nt.nodes.new('ShaderNodeValToRGB');nt.links.new(ab.outputs[0],r.inputs[0])
 r.color_ramp.elements[0].color=(2.45,2.14,1.85,1);r.color_ramp.elements[1].color=(.14,.28,.53,1);r.color_ramp.elements[1].position=.45
 nt.links.new(r.outputs[0],nt.nodes['Background'].inputs[0]);nt.nodes['Background'].inputs[1].default_value=.59
sky()
light('SUN',(-8,-7,3),5.7,(1,.74,.5),.057,(0,0,0))
for s in [-1,1]:
 light('POINT',(1.17*s,-.69,1.73),38,(1,.37,.09),.16)
 light('AREA',(3.22*s,.36,1.72),120,(1,.63,.35),1.45,(3.22*s,3,1))
 light('AREA',(3.22*s,7.37,1.72),145,(1,.66,.41),1.45,(3.22*s,4,1))
light('POINT',(-1.86,6.6,.46),48,(1,.23,.05),.28)
light('POINT',(-2.2,3,1.13),17,(1,.4,.11),.067)
light('POINT',(-2.55,6.56,1.76),40,(1,.36,.15),.14)
light('AREA',(0,3.8,3.35),115,(1,.74,.53),4,(0,3,0))
mat=b.data.materials['Noyer'].copy();mat.name='Quai';bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Coat Weight'].default_value=.54;bs.inputs['Coat Roughness'].default_value=.12
for j in range(43):
 for i in range(3):cube(((i-1)*6.5+1.6*(j%3-1),-10+j*.307,-.556+U(-.004,.004)),(6.492,.296,.13),'Quai',.006)
cube((0,5,-.57),(15,10,.14),'Noyer')
for s in [-1,1]:
 for j in range(8):
  y=8-j*2.35;cube((s*6.86,y,.077),(.19,.19,1.16),'Charpente')
  cube((s*6.86,y,.67),(.23,.23,.06),'Fer')
 for z in [.18,.52]:cube((s*6.86,0,z),(.14,19,.13),'Noyer')
sea=b.data.materials['Ardoise'].copy();sea.name='Mer';bs=sea.node_tree.nodes.get('Principled BSDF');bs.inputs['Coat Weight'].default_value=.86
cube((0,0,-1.34),(900,900,.12),'Mer',0)
# Set dressing for the render only
def coil(x,y):
 b.ops.mesh.primitive_cylinder_add(vertices=24,radius=.175,depth=1.15,location=(x,y,.04))
 post=b.context.object;post.data.materials.append(b.data.materials['Cedre'])
 bevel=post.modifiers.new('Bord','BEVEL');bevel.width=.018;bevel.segments=3
 for z in [.48,-.41]:
  b.ops.mesh.primitive_cylinder_add(vertices=24,radius=.181,depth=.056,location=(x,y,z))
  b.context.object.data.materials.append(b.data.materials['Fer'])
 for j in range(3):
  rope=b.data.curves.new('Amarre','CURVE');rope.dimensions='3D';rope.bevel_depth=.016;rope.bevel_resolution=1
  spline=rope.splines.new('POLY');spline.points.add(959)
  for i,p in enumerate(spline.points):
   t=i*pi/120;f=t*22+2*pi*j/3;rad=.201+.015*cos(f)
   p.co=(x+rad*cos(t),y+rad*sin(t),.11+.0088*t+.015*sin(f),1)
  obj=b.data.objects.new('Amarre',rope);S.collection.objects.link(obj);rope.materials.append(b.data.materials['Miel'])
coil(-2.2,-6.3);coil(5.96,-3.18)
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
 p=(9.15,-4,4.5+.23*i);q=(U(4.01,6.42),U(-6,-2.36),U(4.42,5.82));branch(p,q,.043)
 for k in range(125):maple(Vector(p).lerp(Vector(q),U(.3,.96))+Vector((U(-.42,.42),U(-.49,.49),U(-.42,.45))),U(.071,.145),U(-1.5,1.5))
 for j in range(4):
  end=Vector(q)+Vector((U(-1.28,.43),U(-1,1),U(-.46,.85)))
  branch(q,end,.021)
  for k in range(134):maple(end+Vector((U(-.82,.82),U(-.8,.8),U(-.44,.44))),U(.055,.144),U(-1.66,1.66))
for j in range(88):maple((U(1,6.5),U(-7,-.9),-.481),U(.032,.086),.021)
me=b.data.meshes.new('Erable');me.from_pydata(vs,[],fs)
for rgb in [(.33,.031,.009,1),(.62,.094,.017,1),(.145,.012,.007,1)]:
 leaf=b.data.materials['Garance'].copy();bs=leaf.node_tree.nodes.get('Principled BSDF')
 leaf.node_tree.links.remove(bs.inputs['Base Color'].links[0]);bs.inputs['Base Color'].default_value=rgb
 bs.inputs['Emission Color'].default_value=rgb;bs.inputs['Emission Strength'].default_value=.21;me.materials.append(leaf)
for face,col in zip(me.polygons,colors):face.material_index=col
S.collection.objects.link(b.data.objects.new('Erable',me))
for row in range(3):
 mat=b.data.materials.new('Falaise');mat.use_nodes=True;shader=mat.node_tree.nodes.get('Principled BSDF')
 shader.inputs['Base Color'].default_value=(.105,.145,.2,1);shader.inputs['Emission Color'].default_value=(.34,.4,.51,1);shader.inputs['Emission Strength'].default_value=1.58-.41*row
 vs=[];fs=[]
 for i in range(321):
  t=2*pi*i/320;rad=150-35*row;z=rad*(.021+.025*(2-row)+.029*sin(t*9+row*2)+.014*cos(t*19+row)+.004*sin(47*t)+U(0,.006))
  for h in [-5,z]:vs.append((rad*cos(t),rad*sin(t),h))
  if i:fs.append((2*i-2,2*i,2*i+1,2*i-1))
 me=b.data.meshes.new('Falaises');me.from_pydata(vs,[],fs);me.materials.append(mat);S.collection.objects.link(b.data.objects.new('Falaises',me))
b.ops.object.camera_add();c=b.context.object;S.camera=c
views={'Facade':((7.6,-14.5,1.68),(0,1.4,2.46),33),'Seuil':((1.77,-5.64,1.43),(0,-.2,1.36),35),'Salle':((.05,1.16,1.49),(-2.49,5.37,1.36),28)}
for n in args[2:] or views:
 pos,target,lens=views[n];c.location=pos;c.data.lens=lens;c.rotation_euler=(Vector(target)-c.location).to_track_quat('-Z','Y').to_euler()
 S.render.filepath=os.path.abspath('Sauge-'+n+'.png');b.ops.render.render(write_still=True)
