"""Unreal 5.9. Fonctions d'édition à exécuter hors jeu, dans L_Quai."""
import unreal as u
lib=u.EditorAssetLibrary
sub=u.get_editor_subsystem
act=sub(u.EditorActorSubsystem)
lev=sub(u.LevelEditorSubsystem)
ed=u.MaterialEditingLibrary
V,R=u.Vector,u.Rotator
tools=u.AssetToolsHelpers.get_asset_tools()
def log(*args):
 u.log('Oréa • '+' '.join(str(v) for v in args))
def prop(o,k,v):
 o.set_editor_property(k,v)
def verifier_monde():
 if lev.is_in_play_in_editor() or sub(u.UnrealEditorSubsystem).get_editor_world().get_path_name()!='/Game/Orea/L_Quai.L_Quai':
  raise RuntimeError('Ouvrir L_Quai hors jeu')
def find(n):
 return next((a for a in act.get_all_level_actors() if a.get_actor_label()==n),None)
def spawn(cls,name,x,y,z,yaw=0):
 a=act.spawn_actor_from_class(cls,V(x,y,z),R(roll=0,pitch=0,yaw=yaw))
 if not a:raise RuntimeError('Création impossible '+name)
 a.set_actor_label(name)
 return a


def planter():
 verifier_monde()
 # Variétés de lavande entre les arqueboutants et sapins du parvis.
 # Leurs axes sont en centimètres Unreal dans le fichier, le plan est en mètres.
 import math
 lavande=[(-145.43,4.38,1.21),(-145.05,4.16,.83),(-145.88,4.11,1.03),
  (-149.59,.316,1.15),(-150.22,.55,1.37),(-150.83,.483,.87),(-151.34,.16,1.47),
  (-153.92,4.06,1.52),(-154.57,3.98,1.31),(-155.08,4.186,1.25),(-155.55,4.06,.78),
  (-156.49,.136,1.21),(-156.84,.517,1.34),(-157.48,.494,1.02),(-158.18,.25,1.59),
  (-161.55,3.96,1.18),(-162.25,4.1,1.39),(-162.8,4.23,1.43),(-163.91,.558,1.5),
  (-151.43,10.96,1.26),(-151.08,11.44,1.28),(-151.41,11.29,1.1),
  (-155.71,11.44,1.14),(-156.18,11.22,1.08),(-156.62,11.39,1.15),
  (-148.76,9.82,1.31),(-148.39,10.13,1.16),(-149.03,10.44,1.22)]
 sapins=[(-150.99,-1.23,1.36),(-155.13,5.88,1.56),(-165.67,4.96,1.16),(-169.66,-.91,1.82),
         (-170.71,6.45,1.45),(-158.47,10.136,1.26),(-148.94,10.896,1.17)]
 def fleur(tree):
  base='Tree_Nordmann_Fir' if tree else 'Plant_Lavender'
  group='Jardins_Sapin' if tree else 'Jardins_Lavande'
  series='AB' if tree else 'FDDFF'
  for i,(x,y,scale) in enumerate(sapins if tree else lavande):
   suffix=series[i%len(series)]
   m=models[base,suffix]
   key=group+str(i).zfill(2)
   a=find(key) or spawn(u.SkeletalMeshActor,key,100*x,-y*100,7802.)
   a.modify()
   a.set_actor_location_and_rotation(V(100*x,-100*y,7804. if not tree else 7799.),R(roll=0,pitch=0,yaw=(i*137.508)%360.),False,True)
   a.set_actor_scale3d(V(scale,scale,scale))
   a.set_actor_enable_collision(False)
   c=a.skeletal_mesh_component;c.modify()
   if c.skeletal_mesh_asset!=m:c.set_skeletal_mesh_asset(m)
   c.set_cast_shadow(tree)
   c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
   prop(c,'ld_max_draw_distance',6400. if tree else 2250.)
   prop(c,'enable_update_rate_optimizations',True)
   if i==0:log('Semis',a.get_actor_label(),c.skeletal_mesh_asset.get_name(),a.get_actor_bounds(False))
 models={}
 for n,suffixes in [('Tree_Nordmann_Fir','AB'),('Plant_Lavender','DF')]:
  for suff in suffixes:
   p='/Game/Megaplant_Library/'+n+'/'+n+'_01/'+n+'_01_'+suff
   models[n,suff]=u.load_asset(p)
 if all(models.values()):
  fleur(False);fleur(True)
  log('Jardin',len(lavande),len(sapins))
 else:log('Pack botanique incomplet')
 def budget_ombres():
  # Les écussons coplanaires, la petite quincaillerie et les vitrines n'ont pas
  # besoin d'une projection dynamique en plus des murs qui les reçoivent.
  n=0
  for a in act.get_all_level_actors():
   if not isinstance(a,u.StaticMeshActor):continue
   name=a.get_actor_label();c=a.static_mesh_component;mesh=c.static_mesh
   if not mesh or not mesh.get_path_name().startswith('/Game/Orea/'):continue
   if name.startswith(('Blason_','Vitrine_','Meuble_','Butin_','Reserve_','Collection_')) or mesh.get_name() in ('BatonEcho','EpeeGivre','EcuSolaire','HacheCendres','ArcSylvestre','Fleche','Potion','Sceau','Gourde'):
    if c.get_editor_property('cast_shadow'):
     n+=1;a.modify();c.modify();c.set_cast_shadow(False)
  log('Ombres accessoires',n)
 budget_ombres()

