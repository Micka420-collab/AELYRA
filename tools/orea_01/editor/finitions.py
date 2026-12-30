"""Oréa • Finis des Veilleurs. UE 5.9, édition hors partie, import local sans toucher au reste du monde."""
from pathlib import Path
import unreal as u
import json
import hashlib

lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
BASE='/Game/Orea/Patines'
MP=u.MaterialProperty
def log(*a): u.log('Oréa • '+' '.join(str(v)for v in a))
def ensure():
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise ValueError('Terminer la partie de test')
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Ouvrir L_Quai')
def put(o,**values):
    for k,v in values.items():o.set_editor_property(k,v)
    return o
def part(name):
    key=BASE+'/'+name
    return u.load_asset(key) if lib.does_asset_exist(key) else None
def mesh(name):
    key='/Game/Orea/Acteurs/SK_'+name+'/SK_'+name
    if not lib.does_asset_exist(key):raise FileNotFoundError(key)
    return u.load_asset(key)
def import_maps(folder):
    ensure()
    files=[folder/('T_'+kind+'_'+channel+'.png') for kind in ('Forge','Corroyage','Coutil') for channel in ('Albedo','Normal','ORM')]
    if not all(p.is_file() for p in files):raise FileNotFoundError('Cartes 2K incomplètes')
    batch=[]
    for f in files:
        if part(f.stem):continue
        task=put(u.AssetImportTask(),filename=str(f),destination_path=BASE,automated=True,save=True,replace_existing=False)
        batch.append(task)
    if batch:tools.import_asset_tasks(batch)
    modes={'Albedo':u.TextureCompressionSettings.TC_DEFAULT,'ORM':u.TextureCompressionSettings.TC_MASKS,'Normal':u.TextureCompressionSettings.TC_NORMALMAP}
    for f in files:
        image=part(f.stem)
        if not isinstance(image,u.Texture2D):raise RuntimeError('Texture absente '+f.name)
        mode=f.stem.split('_')[-1]
        image.modify()
        put(image,compression_settings=modes[mode],srgb=mode=='Albedo',never_stream=False)
        if mode=='Normal':put(image,flip_green_channel=False)
        lib.save_loaded_asset(image,False)
        log('carte',image.get_name(),image.blueprint_get_size_x(),image.blueprint_get_size_y(),image.get_editor_property('srgb'),image.get_editor_property('compression_settings'))

def params():
    # Valeurs linéaires. L'albédo est modulé par la teinte, les saillies par la couleur du métal sous la patine.
    return {
     'ecaille':('Corroyage',(.028,.181,.172),(.118,.299,.248),-.092,1.22,.68,0.),
     'menton':('Corroyage',(.061,.208,.151),(.133,.284,.169),-.038,1.18,.54,0.),
     'lichen':('Corroyage',(.044,.216,.104),(.154,.401,.162),.024,1.24,.62,0.),
     'feuille':('Corroyage',(.105,.229,.035),(.224,.404,.087),-.013,1.33,.68,0.),
     'ecorce':('Corroyage',(.024,.105,.068),(.125,.24,.093),.015,1.16,.83,0.),
     'iron':('Forge',(.148,.187,.242),(.403,.437,.486),.065,1.3,1.45,0.),
     'steel':('Forge',(.29,.371,.449),(.582,.619,.668),.018,1.29,1.29,0.),
     'plate':('Forge',(.51,.575,.62),(.776,.811,.844),-.027,1.26,.94,0.),
     'edge':('Forge',(.738,.77,.799),(.87,.899,.918),-.105,1.19,.66,0.),
     'brass':('Forge',(.492,.248,.084),(.86,.548,.209),.078,1.22,1.46,1.),
     'copper':('Forge',(.702,.332,.164),(.973,.552,.221),.041,1.26,1.53,1.),
     'gold':('Forge',(.904,.529,.19),(.99,.738,.364),-.038,1.13,.97,.45),
     'sun':('Forge',(.967,.662,.272),(.999,.842,.537),-.086,1.19,.84,.21),
     'leather':('Corroyage',(.169,.071,.036),(.348,.179,.079),.006,1.16,1.26,0.),
     'ink':('Corroyage',(.027,.031,.042),(.085,.071,.059),.036,1.,1.,0.),
     'navy':('Coutil',(.021,.071,.143),(.054,.177,.196),-.06,1.02,1.1,0.),
     'sea':('Coutil',(.014,.198,.196),(.084,.341,.301),-.035,1.,1.22,0.),
     'wine':('Coutil',(.217,.018,.024),(.337,.048,.045),-.044,1.,1.2,0.),
     'red':('Coutil',(.343,.031,.036),(.477,.072,.062),-.072,1.,1.18,0.),
     'ivory':('Coutil',(.733,.587,.398),(.836,.737,.572),.013,1.,.86,0.)
    }

SILHOUETTES=('Ressac','Estran','Nymphe','Brisequille')
def base_material(kind):
    name='M_Rade_'+kind
    m=part(name) or tools.create_asset(name,BASE,u.Material,u.MaterialFactoryNew())
    m.modify()
    ed.delete_all_material_expressions(m)
    put(m,two_sided=True)
    ed.set_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    def node(t,x,y,**kwargs):
        return put(ed.create_material_expression(m,t,x,y),**kwargs)
    def wire(src,dst,key):
        if not ed.connect_material_expressions(src,'',dst,key):
            raise RuntimeError('Entrée de matériau introuvable '+key)
    def expr(label,y,connections,code,output):
        pins=[put(u.CustomInput(),input_name=k) for k in connections]
        item=node(u.MaterialExpressionCustom,-440,y,inputs=pins,code=code,description=label)
        if output not in (MP.MP_NORMAL,MP.MP_BASE_COLOR):
            put(item,output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
        for k,src in connections.items():wire(src,item,k)
        if not ed.connect_material_property(item,'',output):raise ValueError(label)
    uv=node(u.MaterialExpressionTextureCoordinate,-1820,-280,u_tiling=6.25,v_tiling=6.25)
    def sample(k,typ,y):
        tex=part('T_'+kind+'_'+k)
        if not tex:raise ValueError(kind+k)
        s=node(u.MaterialExpressionTextureSample,-1470,y,texture=tex,sampler_type=typ)
        wire(uv,s,'UVs')
        return s
    T=u.MaterialSamplerType
    color=sample('Albedo',T.SAMPLERTYPE_COLOR,-1080)
    orm=sample('ORM',T.SAMPLERTYPE_MASKS,-245)
    normal=sample('Normal',T.SAMPLERTYPE_NORMAL,630)
    brut=node(u.MaterialExpressionVertexColor,-1570,136)
    # Sur les objets dépourvus de masque Unreal fournit un blanc uniforme.
    vtx=node(u.MaterialExpressionCustom,-1090,-250,inputs=[put(u.CustomInput(),input_name='VMask')],
             code='return VMask.rgb * (1.-step(2.998, VMask.r+VMask.g+VMask.b));',
             description='Réserver la patine aux sommets peints')
    wire(brut,vtx,'VMask')
    def param(name,y,v):
        return node(u.MaterialExpressionVectorParameter,-1090,y,parameter_name=name,default_value=u.LinearColor(*v,1.))
    tint=param('Pigment',-1010,(.5,.5,.5))
    edge=param('Poli',-690,(.72,.72,.72))
    tune=param('Reglages',210,(0.,1.,0.))
    expr('Patine du sel',-1010,dict(Alb=color,VarC=vtx,Carte=orm,Teinte=tint,Poli=edge,Acc=tune),"""
float brillant = saturate(VarC.r * (.18 + .38 * smoothstep(.78,.93,Alb.r)));
float3 c = lerp(Teinte.rgb,Poli.rgb,brillant) * Alb.rgb;
float ox = saturate((VarC.g * .67 + VarC.b * .24 + smoothstep(.42,.64,Carte.g)*.62) * Acc.z);
return lerp(c,float3(.042,.174,.144),ox*.8)*(1.-VarC.g*.29);
""",MP.MP_BASE_COLOR)
    expr('Frottements',-555,dict(Carte=orm,VarC=vtx,Acc=tune),
         'return clamp(Carte.g+Acc.x+VarC.g*.16-.057*VarC.r,.205,.96);',MP.MP_ROUGHNESS)
    expr('Oxyde',-260,dict(Carte=orm,VarC=vtx,Acc=tune),
         'return saturate(Carte.b*(1.-Acc.z*(VarC.g*.59+VarC.b*.20)));',MP.MP_METALLIC)
    expr('Creux',50,dict(Carte=orm,VarC=vtx),
         'return saturate(Carte.r*(1.-VarC.g*.31));',MP.MP_AMBIENT_OCCLUSION)
    expr('Microrelief',460,dict(Relief=normal,Acc=tune),
         'return normalize(float3(Relief.xy*Acc.y,Relief.z));',MP.MP_NORMAL)
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m,False):raise RuntimeError(name)
    log('matiere',name)
    return m

def construct(refresh=True):
    ensure()
    bases={key:((None if refresh else part('M_Rade_'+key)) or base_material(key)) for key in ('Forge','Corroyage','Coutil')}
    for k,(kind,rgb,highlight,bias,gain,depth,salt) in params().items():
        name='MI_Rade_'+k
        if not refresh and part(name):continue
        mi=part(name) or tools.create_asset(name,BASE,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi,bases[kind])
        for p,value in [('Pigment',[x*gain for x in rgb]),('Poli',highlight),('Reglages',(bias,depth*(.51 if kind=='Forge' else 1.),salt))]:
            if not ed.set_material_instance_vector_parameter_value(mi,p,u.LinearColor(*value,1.)):
                raise RuntimeError(name+' '+p)
        ed.update_material_instance(mi)
        if not lib.save_loaded_asset(mi,False):raise RuntimeError(name)
        log('finition',name,kind)

def teinte(name,key):
    if (name,key)==('Brisequille','sea'):key='ecaille'
    if (name,key)==('Nymphe','pine'):key='ecorce'
    # Les feuilles portées suivent les os. Le vent des arbres ne doit jamais
    # déformer la mâchoire, les oreilles ou les ornements du visage.
    if key=='sage':key='menton' if name=='Brisequille' else 'lichen'
    if key=='leaf':key='feuille'
    if key in params() and not (key=='ivory' and name in ('Brisequille','Nymphe')):
        return part('MI_Rade_'+key)
    for prefix in ('MI_Detail_','MI_'):
        path='/Game/Orea/Mat/'+prefix+key
        if lib.does_asset_exist(path):return u.load_asset(path)
    return None

def habiller():
    ensure()
    lot=[]
    for n in SILHOUETTES:
        m=mesh(n)
        if sk.get_lod_count(m)!=4 or not m.has_vertex_colors():raise ValueError(n+' sans couleurs ou LOD')
        slots=m.get_editor_property('materials')
        for i in range(len(slots)):
            s=slots[i]
            key=str(s.get_editor_property('material_slot_name')).removeprefix('M_')
            mat=teinte(n,key)
            if not mat:raise RuntimeError('Finition absente '+n+' '+key)
            if ed.get_material_property_input_node(mat.get_base_material(),MP.MP_WORLD_POSITION_OFFSET):
                raise ValueError(n+' • déplacement de sommet inattendu sur '+key)
            put(s,material_interface=mat)
            slots[i]=s
        lot.append((m,slots))
    for m,slots in lot:
        m.modify()
        put(m,materials=slots)
        for t,q in enumerate((.145,.052,.014),1):
            ratio='(Default=%.6f)'%q
            if sk.get_lod_properties(m,t)['ScreenSize']!=ratio:
                sk.set_lod_properties(m,t,{'ScreenSize':ratio})
        if not lib.save_loaded_asset(m,False):raise RuntimeError(m.get_name())
        log('habille',m.get_name(),len(slots),[sk.get_lod_properties(m,t)['ScreenSize'] for t in range(4)])

def actor_mesh(n,folder):
    name='SK_'+n
    folderUE='/Game/Orea/Acteurs/'+name
    path=folderUE+'/'+name
    reference=mesh('RouteAube' if n in ('Nymphe','Brisequille') else 'GardeCendre')
    ref=reference.get_editor_property('skeleton')
    levels=[]
    for num in range(4):
     f=folder/(name+('_L'+str(num) if num else '')+'.fbx')
     data=json.loads(f.with_suffix('.json').read_text(encoding='utf-8-sig'))
     if data['lod']!=num or data['triangles']>data['budget'] or data['uv']['proof']['overlaps']:raise ValueError(f.name+' • UV ou budget')
     if hashlib.sha256(f.read_bytes()).hexdigest()!=data['sha256']:raise ValueError(f.name+' • contenu modifié')
     levels.append(f)
    if not lib.does_asset_exist(path):
     t=u.AssetImportTask();cfg=u.FbxImportUI()
     for k,v in dict(import_mesh=True,import_as_skeletal=True,import_materials=False,import_textures=False,create_physics_asset=False,import_animations=False,automated_import_should_detect_type=False,skeleton=ref,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,original_import_type=u.FBXImportType.FBXIT_SKELETAL_MESH).items():cfg.set_editor_property(k,v)
     data=cfg.get_editor_property('skeletal_mesh_import_data')
     for k,v in dict(import_morph_targets=False,convert_scene=True,convert_scene_unit=True,import_meshes_in_bone_hierarchy=True,update_skeleton_reference_pose=False,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():data.set_editor_property(k,v)
     for k,v in dict(filename=str(levels[0]),destination_path=folderUE,automated=True,save=True,replace_existing=False,options=cfg,factory=u.FbxFactory()).items():t.set_editor_property(k,v)
     tools.import_asset_tasks([t])
    m=u.load_asset(path)
    if not m or m.get_editor_property('skeleton')!=ref:raise ValueError(name+' squelette')
    slots=m.get_editor_property('materials')
    log('importe',name,ref.get_name(),sk.get_lod_count(m),m.has_vertex_colors(),[str(s.get_editor_property('material_slot_name'))for s in slots])
    for i,p in enumerate(levels[1:],1):
     if sk.get_lod_count(m)>i:continue
     result=sk.import_lod(m,i,str(p))
     log('detail',i,result,sk.get_lod_count(m))
     if sk.get_lod_count(m)<=i:raise RuntimeError('LOD manquant '+str(p))
    lib.save_loaded_asset(m,False)
    log('dimensions',n,m.get_imported_bounds())
    log('reglages',n,str(sk.get_lod_properties(m,0))[:320])
    return m

def importer(art=None):
    """Importer localement les FBX manquants du dépôt. Ne remplace jamais les rigs."""
    ensure()
    art=Path(art) if art else Path(__file__).resolve().parents[3]/'assets'/'blender'/'orea_01'
    w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    try:
        u.SystemLibrary.execute_console_command(w,flag+' 0')
        for n in SILHOUETTES:actor_mesh(n,art/'FBX'/'Veilleurs')
    finally:
        u.SystemLibrary.execute_console_command(w,flag+' '+str(old))
    import_maps(art/'Finitions'/'Cartes')
    construct()
    habiller()

VITRINE=('ArcNeris','AstrolabeEscale','BagueNyra','BatonIdran','BouclierTitan',
         'BoussoleMarin','GrimoireOrven','HacheMarees','LameAube','MedailleGuet','RoseeLunaire','SabrePhenix')
def collection():
    """Conserver émaux, pierres lumineuses et bois. Polir les métaux et le cuir."""
    ensure()
    actifs={k:part('MI_Rade_'+k) for k,v in params().items() if v[0]=='Forge' or k=='leather'}
    if not all(actifs.values()):raise ValueError('Matériaux manquants')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    for name in VITRINE:
        m=u.load_asset('/Game/Orea/Reliques/'+name+'/'+name)
        if not isinstance(m,u.StaticMesh):raise ValueError(name)
        m.modify()
        indices={}
        for i,slot in enumerate(m.get_editor_property('static_materials')):
            cle=str(slot.get_editor_property('material_slot_name')).removeprefix('M_')
            if cle in actifs:
                indices[i]=actifs[cle]
                m.set_material(i,actifs[cle])
        if not lib.save_loaded_asset(m,False):raise RuntimeError(name)
        for a in actors:
            if a.get_actor_label()!='Vitrine_'+name or not isinstance(a,u.StaticMeshActor):continue
            c=a.static_mesh_component
            if c.static_mesh!=m:continue
            c.modify()
            for i,mat in indices.items():c.set_material(i,mat)
        log('collection',name,len(indices))
    for nom in ('RouteAube','RouteMarees','RoutePhenix','GardeCendre'):
        m=mesh(nom)
        slots=m.get_editor_property('materials')
        m.modify()
        n=0
        for i in range(len(slots)):
            s=slots[i]
            key=str(s.get_editor_property('material_slot_name')).removeprefix('M_')
            if key not in actifs:continue
            put(s,material_interface=actifs[key])
            slots[i]=s
            n+=1
        put(m,materials=slots)
        if not lib.save_loaded_asset(m,False):raise RuntimeError(nom)
        log('tenue',nom,n)

def refaire(art=None):
    importer(art)
    collection()
