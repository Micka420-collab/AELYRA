"""Relecture après fermeture du processus d'import, sans écriture sur les assets."""
import json
from pathlib import Path
import unreal as ue
project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if project.name != 'AelyraOrea-Astra':
    raise RuntimeError("Copie de travail incorrecte")
root=project/'Saved'/'Sauge-05'
inv=json.loads((root/'Kit'/'inventaire.json').read_text(encoding="utf-8"))
folder='/Game/Orea/Astra/Mat/Sauge05'
models='/Game/Orea/Astra/Sauge05'
lib=ue.EditorAssetLibrary
report={'meshes':0,'assignments':0,'triangles':0,'mats':[],'errors':[], 'bounds':{},'uv':{}}
for item in inv:
    name=item['id']
    assert name.isidentifier() and name.startswith('SM_Sauge_')
    mesh=lib.load_asset(models+'/'+name)
    if not mesh:
        report['errors'].append(name)
        continue
    report['meshes']+=1
    tris=mesh.get_num_triangles(0)
    report['triangles']+=tris*item['instances']
    if tris!=item['triangles']:
        report['errors'].append(name+' triangles')
    box=mesh.get_bounding_box()
    ext=[[round(getattr(c,k),4) for k in ('x','y','z')] for c in (box.min,box.max)]
    report['bounds'][name]=ext
    slots=[str(m.material_slot_name) for m in mesh.static_materials]
    if sorted(slots)!=sorted(item['slots']):
        report['errors'].append(name+' slots')
    for idx,slot in enumerate(slots):
        mat=mesh.get_material(idx)
        if not mat or mat.get_path_name()!=f'{folder}/M_Sauge05_{slot}.M_Sauge05_{slot}':
            report['errors'].append(name+' '+slot)
            continue
        report['assignments']+=1
        if slot not in report['mats']:
            report['mats'].append(slot)
            if slot in ('Botanique','Rivage'):
                if not mat.get_editor_property('two_sided') or mat.get_editor_property('blend_mode')!=ue.BlendMode.BLEND_MASKED:
                    report['errors'].append('Masque '+slot)
    try:
        desc=mesh.get_static_mesh_description(0)
        if desc:
            report['api']=[n for n in dir(desc) if 'uv' in n or 'instance_count' in n]
            if hasattr(desc,'get_num_uv_channels'):
                report['uv'][name]=desc.get_num_uv_channels()
    except Exception as exc:
        report['uv_error']=str(exc)
report['mats'].sort()
(root/'relecture.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
ue.log("SAUGE05 relecture "+str((report['meshes'],report['assignments'],report['triangles'],len(report['errors']))))
assert not report['errors'] and report['triangles']==99592 and report['meshes']==70

# Sur ces deux modèles, tous les sommets appartiennent à une seule case de planche.
# Une réécriture automatique du canal 1 ferait apparaître des carrés de feuillage.
tests={}
for label,low_v in [('Lierre',.0), ('Retombee',.5)]:
    desc=lib.load_asset(models+'/SM_Sauge_'+label).get_static_mesh_description(0)
    count=desc.get_vertex_instance_count()
    assert count>0
    points=set()
    for i in range(count):
        vertex=ue.VertexInstanceID()
        vertex.import_text('(IDValue=%d)' % i)
        uv=desc.get_vertex_instance_uv(vertex,1)
        points.add((round(uv.x,4),round(uv.y,4)))
    tests[label]=dict(count=count,coords=sorted(points))
(root/'canaux.json').write_text(json.dumps(tests),encoding='utf-8')
for label,base in [('Lierre',0), ('Retombee',.5)]:
    points=tests[label]['coords']
    assert len(points)==12 and all(.003<u<.497 and base+.003<v<base+.497 for u,v in points), (label,points[:12])
ue.log('SAUGE05 coordonnées du lierre et des retombées vérifiées')
