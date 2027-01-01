"""Importer uniquement dans la copie Astra, hors jeu. Ne crée ni niveau ni acteur."""
import hashlib
import json
from pathlib import Path
import unreal as ue

project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if project.name != 'AelyraOrea-Astra':
    raise RuntimeError("Copie de travail incorrecte")
root = project / "Saved" / "Sauge-05"
src = root / 'Kit'
out = root / 'verification.json'
lib = ue.EditorAssetLibrary
tools = ue.AssetToolsHelpers.get_asset_tools()
meshes = '/Game/Orea/Astra/Sauge05'
materials = '/Game/Orea/Astra/Mat/Sauge05'
inventory = json.loads((src/'inventaire.json').read_text(encoding="utf-8"))
assert len(inventory) == 70
images = {
    'Matieres': '2c1b2984dc732ae4c75761d7603094ba884fbdc310a579b05c827ae17a294a2d',
    'Botanique': '8af96e6542798793a4cde182b74b79588cd07e8186c08c62beadb6ec59ce04a1',
    'Rivage': '2926f2d779e653703dcc6834eb098fe4f686d473f86e222a3c845af0861a2508',
}
tasks = []
def add(path, digest, folder, model):
    assert path.is_relative_to(src) and hashlib.sha256(path.read_bytes()).hexdigest()==digest
    if lib.does_asset_exist(folder+'/'+path.stem):
        return
    task=ue.AssetImportTask()
    for k,v in dict(automated=True, replace_existing=False, filename=str(path), destination_path=folder, save=True).items():
        task.set_editor_property(k,v)
    if model:
        ui=ue.FbxImportUI()
        for k,v in dict(import_as_skeletal=False,import_mesh=True,import_materials=False,
                        import_textures=False,import_animations=False).items():
            ui.set_editor_property(k,v)
        settings=ui.get_editor_property('static_mesh_import_data')
        for k,v in dict(combine_meshes=True,generate_lightmap_u_vs=False,auto_generate_collision=False).items():
            settings.set_editor_property(k,v)
        task.set_editor_property('options',ui)
    tasks.append(task)

for key,digest in images.items():
    add(src/(key+'.png'),digest,materials,False)
for item in inventory:
    assert item['id'].startswith('SM_Sauge_') and item['id'].isidentifier()
    assert item['fbx']=='FBX/'+item['id']+'.fbx'
    add(src/item['fbx'],item['sha256'],meshes,True)
if tasks:
    tools.import_asset_tasks(tasks)
check = {'imports':len(tasks),'models':{},'missing':[], 'textures':[]}
def save():
    out.write_text(json.dumps(check,indent=2),encoding='utf-8')
save()
for key in images:
    tex=lib.load_asset(materials+'/'+key)
    if isinstance(tex,ue.Texture2D):
        check['textures'].append(key)
    else:
        check['missing'].append(key)

for item in inventory:
    name=item['id']
    asset=lib.load_asset(meshes+'/'+name)
    if not isinstance(asset,ue.StaticMesh):
        check['missing'].append(name)
        continue
    info={'slots':[str(x.material_slot_name) for x in asset.static_materials]}
    if hasattr(asset,'get_num_uv_channels'):
        info['uv']=asset.get_num_uv_channels(0)
    if name=='SM_Sauge_Dalle':
        check['inspect']=[n for n in dir(asset) if 'uv' in n or 'description' in n or 'build' in n]
    if hasattr(asset,'get_num_triangles'):
        info['triangles']=asset.get_num_triangles(0)
    if hasattr(asset,'get_bounding_box'):
        bounds=asset.get_bounding_box()
        info['dimensions_cm']=[round(getattr(bounds.max,k)-getattr(bounds.min,k),3) for k in ('x','y','z')]
    check['models'][name]=info
save()
ue.log('SAUGE05 %d modèles et %d textures' % (len(check['models']),len(check['textures'])))
assert not check['missing']
