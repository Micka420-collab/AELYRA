# Cité en mètres. Les structures hautes du port sont indépendantes de la tortue.
random.seed(1719)
with bpy.data.libraries.load(str(root/'Blender'/'Volumes.blend'),link=False)as (a,b):
 b.objects=[n for n in a.objects if n.startswith(('T0','B0','C0'))]
core=[];land=[]
for ob in b.objects:
 if not ob or ob.type!='MESH' or ob.name.startswith(('B01','C')):continue
 architecture.objects.link(ob)
 p=ob.location.copy();ob.parent=None;ob.location=p;ob.hide_set(False);ob.hide_viewport=False
 bm=bmesh.new();bm.from_mesh(ob.data)
 def trim(v):
  co=v.co
  mats0={ob.data.materials[f.material_index].name for f in v.link_faces}
  if ob.name.startswith('B03'):
   return bool(mats0.intersection({'M_tronc','M_feuille','M_chene','M_mousse'}))
  if ob.name.startswith('B00_Socle'):
   return co.x< -124 and co.z>-.25 and abs(co.y)<12
  if ob.name.startswith('B00_Jardins'):
   return bool(mats0.intersection({'M_tronc','M_pin','M_petale','M_chene'}))
  if ob.name.startswith('B04'):
   # Siège de la guilde à l'ouest, conifères et ouvertures remplacés séparément
   x,y,z=co+p
   return ('M_pin' in mats0 or ('M_tronc' in mats0 and x<41 and 77.95<=z<=83.092) or ('M_tronc' in mats0 and x>61 and 77.95<=z<=83.092) or (x<23 and y< -22.86 and z<94.5) or ('M_nuit' in mats0 and z>100))
  if ob.name.startswith('B06'):
   return not bool(mats0.intersection({'M_terre','M_feuille','M_champ'}))
  return False
 old=[v for v in bm.verts if trim(v)]
 bmesh.ops.delete(bm,geom=old,context='VERTS')
 print(ob.name,len(old),len(bm.verts))
 bm.to_mesh(ob.data);bm.free();core.append(ob)
active(core[0])
for obj in core:obj.select_set(True)
bpy.ops.object.join();o=bpy.context.object
bpy.ops.object.transform_apply(location=True,rotation=False,scale=False);o.name='CiteHaute'
unwrap(o);fbx(o.name,o)
save_blend('IleRoyale')

