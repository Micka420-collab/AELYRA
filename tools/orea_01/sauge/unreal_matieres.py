"""Créer les matériaux de la copie Astra et les affecter par nom de slot."""
import json
from pathlib import Path
import unreal as ue

project=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if project.name != 'AelyraOrea-Astra':
    raise RuntimeError("Copie de travail incorrecte")
root=project/'Saved'/'Sauge-05'
inv=json.loads((root/'Kit'/'inventaire.json').read_text(encoding="utf-8"))
folder='/Game/Orea/Astra/Mat/Sauge05'
models='/Game/Orea/Astra/Sauge05'
lib=ue.EditorAssetLibrary
tools=ue.AssetToolsHelpers.get_asset_tools()
mel=ue.MaterialEditingLibrary
mp=ue.MaterialProperty
shades={'Charpente':(.52,.61,.72),'Cedre':(1.16,1.14,1.16),'Chene':(1.42,1.4,1.43),
        'Noyer':(.91,.97,1.07),'Patine':(.47,1.47,1.38),'Enduit':(.94,.93,1),
        'Calcaire':(.82,.79,.78),'Granit':(.61,.58,.59),'Ardoise':(.52,.62,.75),
        'Nuit':(.4,.51,.61),'Canard':(.65,.73,.81)}
colors={'Fer':'292729','Laiton':'ad7840','Feu':'ffb253','Feuille':'627232','Garance':'733829',
        'Lin':'edd5b3','Tuile':'884730','Sauge':'384e26','Miel':'b98c53','Terre':'39271f',
        'Herbe':'82853a','Violette':'8266ae','Verre':'95b2bd','TerreCuite':'9a5d40'}
def material(key):
    ident="M_Sauge05_"+key
    dest=folder+'/'+ident
    if lib.does_asset_exist(dest):
        return lib.load_asset(dest)
    mat=tools.create_asset(ident,folder,ue.Material,ue.MaterialFactoryNew())
    def node(cls,x,y):
        return mel.create_material_expression(mat,cls,x,y)
    def wire(src,output,target,port):
        assert mel.connect_material_expressions(src,output,target,port)
    def prop(expr,port,out=''):
        assert mel.connect_material_property(expr,out,port)
    def value(x,y,port):
        expr=node(ue.MaterialExpressionConstant,-320,y)
        expr.set_editor_property('r',x)
        prop(expr,port)
    def color(rgb,y):
        vec=node(ue.MaterialExpressionConstant3Vector,-575,y)
        vec.set_editor_property('constant',ue.LinearColor(*rgb,1))
        return vec
    foliage=key in ('Botanique','Rivage')
    if foliage or key in shades:
        uv=node(ue.MaterialExpressionTextureCoordinate,-1030,0)
        uv.set_editor_property('coordinate_index',1)
        tex=node(ue.MaterialExpressionTextureSample,-795,0)
        tex.set_editor_property('texture',lib.load_asset(folder+'/'+(key if foliage else 'Matieres')))
        wire(uv,'',tex,'UVs')
        if foliage:
            mat.set_editor_property('two_sided',True)
            mat.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
            mat.set_editor_property('opacity_mask_clip_value',.38)
            prop(tex,mp.MP_OPACITY_MASK,'A')
            prop(tex,mp.MP_BASE_COLOR,'RGB')
        else:
            product=node(ue.MaterialExpressionMultiply,-324,0)
            wire(tex,'RGB',product,'A')
            wire(color(shades[key],274),'',product,'B')
            prop(product,mp.MP_BASE_COLOR)
    else:
        rgb=[(x/255)**2.2 for x in bytes.fromhex(colors[key])]
        prop(color(rgb,0),mp.MP_BASE_COLOR)
        if key in ('Feu','Tuile'):
            prop(color((4.2,1.36,.213) if key=='Feu' else (1,.093,.003),238),mp.MP_EMISSIVE_COLOR)
        if key=='Verre':
            mat.set_editor_property('blend_mode',ue.BlendMode.BLEND_TRANSLUCENT)
            mat.set_editor_property('two_sided',True)
            value(.19,340,mp.MP_OPACITY)
    if key!='Verre':
        metal=key in ('Fer','Laiton')
        value(.32 if metal else .66,419,mp.MP_ROUGHNESS)
        if metal:value(.79,525,mp.MP_METALLIC)
    mel.recompile_material(mat)
    assert lib.save_loaded_asset(mat,False)
    return mat

wanted=sorted({key for row in inv for key in row['slots']})
assert set(wanted)<=set(shades)|set(colors)|{'Botanique','Rivage'}
links={}
for row in inv:
    mesh=lib.load_asset(models+'/'+row['id'])
    assert mesh and row['id'].startswith('SM_Sauge_')
    slots=[str(m.material_slot_name) for m in mesh.static_materials]
    assert set(slots)==set(row['slots']), (row['id'],slots,row['slots'])
    links[row['id']]=(mesh,slots)
mats={key:material(key) for key in wanted}
count=0
for name,(mesh,slots) in links.items():
    changed=False
    for i,slot in enumerate(slots):
        if mesh.get_material(i)!=mats[slot]:
            mesh.set_material(i,mats[slot])
            changed=True
        assert mesh.get_material(i)==mats[slot]
        count+=1
    if changed:assert lib.save_loaded_asset(mesh,False)
report={'materials':len(mats),'models':len(links),'assigned':count}
(root/'matieres.json').write_text(json.dumps(report),encoding='utf-8')
ue.log('SAUGE05 '+str(report))
