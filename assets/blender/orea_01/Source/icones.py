"""Rendu d'icônes transparentes 512px à partir des modèles réellement importés."""
from mathutils import Vector
def shoot(assets):
 out=root/'Icones';out.mkdir(exist_ok=True)
 cam=bpy.data.cameras.new('Portrait');cam.type='ORTHO'
 eye=bpy.data.objects.new('Objectif',cam);sc.collection.objects.link(eye);sc.camera=eye
 for n,x,y,z,e,c in [('Givre',-2,-3,3,240,(.59,.77,1.)),('Or',2,-3,1,190,(1.,.72,.38)),('Rim',-.8,1.8,2.1,310,(.65,.91,1.))]:
  l=bpy.data.lights.new(n,'AREA');l.energy=e;l.color=c;l.shape='DISK';l.size=2.3
  lamp=bpy.data.objects.new(n,l);lamp.location=(x,y,z);lamp.rotation_euler=(-lamp.location).to_track_quat('-Z','Y').to_euler();sc.collection.objects.link(lamp)
 sc.world=bpy.data.worlds.new('Atelier');sc.world.color=(.28,.32,.4)
 sc.render.engine='CYCLES';sc.cycles.samples=6;sc.cycles.max_bounces=2;sc.cycles.use_denoising=True
 sc.render.resolution_x=sc.render.resolution_y=512;sc.render.resolution_percentage=100
 sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA';sc.render.film_transparent=True
 sc.view_settings.view_transform='AgX'
 for asset in assets:
  for ob in list(sc.objects):
   if ob.type=='MESH':bpy.data.objects.remove(ob,do_unlink=True)
  bpy.ops.import_scene.fbx(filepath=str(root/'FBX'/(asset+'.fbx')),use_anim=False)
  ob=next(o for o in sc.objects if o.type=='MESH')
  ob.matrix_world=Matrix.Identity(4)
  me=ob.data
  for i,s in enumerate(me.materials):
   k=s.name.split('.')[0]
   if k in mats:me.materials[i]=mats[k]
  v=[p.co.copy() for p in me.vertices]
  mid=Vector([(max(p[i] for p in v)+min(p[i]for p in v))*.5 for i in range(3)])
  a=.7 if asset in ['HacheMarees','LameAube','SabrePhenix','ArcNeris','BatonIdran'] else .21
  me.transform(Euler((-.12,a,.32),'XYZ').to_matrix().to_4x4()@Matrix.Translation(-mid))
  v=[p.co.copy() for p in me.vertices]
  mid=Vector([(max(p[i] for p in v)+min(p[i] for p in v))*.5 for i in range(3)])
  scale=1./max(max(p[i]for p in v)-min(p[i]for p in v)for i in [0,2])
  me.transform(Matrix.Scale(scale,4)@Matrix.Translation(-mid))
  cam.ortho_scale=1.097;eye.location=(0,-3,0);eye.rotation_euler=(pi*.5,0,0)
  sc.render.filepath=str(out/('ICO_'+asset+'.png'))
  bpy.ops.render.render(write_still=True)
  print('READY',asset,flush=True)
shoot(os.getenv('ITEMS','LameAube HacheMarees SabrePhenix AstrolabeEscale RoseeLunaire BoussoleMarin MedailleGuet').split())
