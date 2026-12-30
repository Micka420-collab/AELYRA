# Adaptation temporaire au squelette déjà présent dans le projet de test local.
def retarget(asset,source,weapon,output):
 old=set(bpy.data.objects)
 bpy.ops.import_scene.fbx(filepath=str(root/'Tests'/(source+'.fbx')),use_anim=False,ignore_leaf_bones=False)
 added=set(bpy.data.objects)-old
 rig=next(o for o in added if o.type=='ARMATURE')
 M=rig.matrix_world.copy()
 rig.parent=None;rig.matrix_world=M
 rig.name='root'
 for ob in added:
  if ob!=rig:bpy.data.objects.remove(ob,do_unlink=True)
 def B(k):return M@rig.data.bones[k].head_local
 def T(pt):return Vector((-pt[0],-pt[1],pt[2]))
 srcobj,m=scene_assets[asset]
 target=srcobj.copy();target.data=srcobj.data.copy();target.name=output
 sc.collection.objects.link(target);target.parent=None;target.matrix_world=Matrix.Identity(4)
 target.modifiers.clear()
 groups=[g.name for g in target.vertex_groups]
 names=[groups[v.groups[0].group]for v in target.data.vertices]
 piv={k:T(p) for k,j,p in m.bones}
 def bone(k):
  if k in ['Root','Pelvis']:return 'pelvis'
  if k in ['Torse','Cape']:return 'spine_04'
  if k=='Tete':return 'head'
  left=k.endswith('-1')
  return {'Cuisse':'thigh','Tibia':'calf','Pied':'foot','Bras':'upperarm','Coude':'lowerarm','Main':'hand','Prise':'hand'}[k.split('-')[0].rstrip('1')]+('_l' if left else '_r')
 target.vertex_groups.clear()
 def assign(v,name):
  g=target.vertex_groups.get(name) or target.vertex_groups.new(name=name);g.add([v.index],1.,'REPLACE')
 for v,k in zip(target.data.vertices,names):
  p=T(v.co/100); b=bone(k);side='-1' if k.endswith('-1') else '1'
  if k.startswith(('Bras','Coude','Main','Cuisse','Tibia')):
   other=next(j for l,j in [('Bras','Coude'),('Coude','Main'),('Main','Prise'),('Cuisse','Tibia'),('Tibia','Pied')]if k.startswith(l))+side
   dst=B(bone(other)) if not k.startswith('Main') else B('index_01_'+b[-1])
   src=piv[other]-piv[k];axis=dst-B(b)
   q=src.rotation_difference(axis)
   pt=p-piv[k];p=B(b)+q@pt+axis.normalized()*((axis.length-src.length)*min(1,max(0,pt.dot(src)/src.length_squared)))
  elif k.startswith('Pied'):
   p.x+=B(b).x-piv[k].x
  elif k=='Tete':p.z+=.048
  elif k=='Pelvis':p.z+=.058
  elif k in ('Torse','Cape'):p.z+=.057
  v.co=p;assign(v,b)
 mod=target.modifiers.new('Lien','ARMATURE');mod.object=rig
 o=scene_assets[weapon][0];wp=o.copy();wp.data=o.data.copy();sc.collection.objects.link(wp)
 wp.parent=None;wp.matrix_world=Matrix.Identity(4)
 grip=B('index_01_r')*.7+B('hand_r')*.3
 aim=Vector((-.20,-.94,.27)).normalized()
 rot=Vector((0,0,1)).rotation_difference(aim)
 for v in wp.data.vertices:v.co=grip+rot@v.co
 g=wp.vertex_groups.new(name='hand_r');g.add(list(range(len(wp.data.vertices))),1.,'REPLACE')
 active(target);wp.select_set(True);bpy.ops.object.join()
 target.parent=rig;target.matrix_parent_inverse=M.inverted()
 print('BODY',output,rig.name,list(target.dimensions),list(rig.scale),[b.name for b in rig.data.bones if not b.parent],flush=True)
 fbx(output,target,rig)
 bpy.data.objects.remove(target,do_unlink=True);bpy.data.objects.remove(rig,do_unlink=True)
retarget('Voyageur','SKM_Quinn_Simple','EpeeGivre','SK_FactionAube')
retarget('Sentinelle','SKM_Manny_Simple','HacheCendres','SK_FactionNuit')
