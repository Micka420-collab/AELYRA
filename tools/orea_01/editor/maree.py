"""Oréa • préparation et pose de quatre sources Poly Haven CC0. Exécuter dans L_Quai hors PIE."""
import unreal as u
from pathlib import Path
import hashlib,json,math,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import astra_ambiance as ambiance
BASE='/Game/Orea/Maree'
MATS={'Bois':'rough_wood','Roche':'rock_01','Fut':'wine_barrel_01','Seau':'wooden_bucket_02'}
PROP=('Fut','Seau')
MAPS={'Albedo':u.TextureCompressionSettings.TC_DEFAULT,'ORM':u.TextureCompressionSettings.TC_MASKS,'Normal':u.TextureCompressionSettings.TC_NORMALMAP}
lib=u.EditorAssetLibrary
sub=u.get_editor_subsystem
act=sub(u.EditorActorSubsystem)
lev=sub(u.LevelEditorSubsystem)
sms=sub(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
mp=u.MaterialProperty
def log(*a):u.log('Oréa • '+' '.join(str(x) for x in a))
def ensure():
    w=sub(u.UnrealEditorSubsystem).get_editor_world()
    if lev.is_in_play_in_editor() or not w or w.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Carte attendue L_Quai hors PIE')
    return w
def put(o,**kwargs):
    for k,v in kwargs.items():o.set_editor_property(k,v)
    return o
def part(n):
    k=BASE+'/'+n
    return u.load_asset(k) if lib.does_asset_exist(k) else None
def folder(cache,k):
    return cache/('Housing & Furniture' if k in PROP else 'Textures & Materials')/MATS[k]
def save(asset):
    if not lib.save_loaded_asset(asset,False):raise RuntimeError('Écriture impossible '+asset.get_name())
def check(f,h):
    if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('Fichier modifié '+f.name)
def maps(cache):
    ensure()
    tasks=[]
    for k in MATS:
        base=folder(cache,k)
        src=json.loads((base/'source.json').read_bytes())
        if (src['id'],src['license'])!=(MATS[k],'CC0-1.0'):raise ValueError(k)
        hashes={f['name']:f['sha256']for f in src['files']}
        for ch in MAPS:
            path=base/('T_Maree_'+k+'_'+ch+'.jpg')
            check(path,hashes[path.name])
            if not part(path.stem):
                tasks.append(put(u.AssetImportTask(),filename=str(path),destination_path=BASE,automated=True,save=True,replace_existing=False))
    if tasks:tools.import_asset_tasks(tasks)
    for k in MATS:
        for ch,mode in MAPS.items():
            t=part('T_Maree_'+k+'_'+ch)
            if not isinstance(t,u.Texture2D) or (t.blueprint_get_size_x(),t.blueprint_get_size_y())!=(2048,2048):
                raise ValueError('Format de texture '+k+ch)
            t.modify()
            put(t,compression_settings=mode,srgb=ch=='Albedo',never_stream=False)
            if ch=='Normal':put(t,flip_green_channel=False)
            save(t)
            log('PBR',t.get_name(),t.get_editor_property('compression_settings'),t.get_editor_property('srgb'))
def fbx(path):
    cfg=put(u.FbxImportUI(),import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
            import_animations=False,automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
    put(cfg.get_editor_property('static_mesh_import_data'),combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False,
        build_nanite=False,transform_vertex_to_absolute=True,convert_scene=True,convert_scene_unit=True)
    t=put(u.AssetImportTask(),filename=str(path),destination_path=BASE,automated=True,save=True,replace_existing=False,options=cfg,factory=u.FbxFactory())
    tools.import_asset_tasks([t])
    return part(path.stem)
def shapes(cache):
    w=ensure()
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    try:
        u.SystemLibrary.execute_console_command(w,flag+' 0')
        for k in PROP:
            name='SM_Maree_'+k
            base=folder(cache,k)
            counts=[]
            for idx in range(4):
                path=base/(name+('_L'+str(idx) if idx else '')+'.fbx')
                record=json.loads(path.with_suffix('.json').read_bytes())
                check(path,record['sha256'])
                if record['lod']!=idx or record['uv1']['proof']['overlaps']!=0:raise ValueError(path.name)
                if idx==0:
                    m=part(name) or fbx(path)
                    if not isinstance(m,u.StaticMesh):raise ValueError('Maillage absent '+name)
                elif sms.get_lod_count(m)<=idx:
                    if sms.import_lod(m,idx,str(path))!=idx:raise ValueError('LOD absent '+path.name)
                counts.append(m.get_num_triangles(idx))
                log('niveau',name,idx,counts[-1],sms.get_number_verts(m,idx))
            if sms.get_lod_count(m)!=4 or counts!=sorted(set(counts),reverse=True) or not 0<counts[-1]<2000 or counts[0]>15000:
                raise ValueError(counts)
            if not sms.get_convex_collision_count(m):
                if sms.add_simple_collisions(m,u.ScriptingCollisionShapeType.NDOP26)<0:raise ValueError('Collision '+name)
            if sms.get_convex_collision_count(m)!=1:raise ValueError('Nombre de formes '+name)
            m.set_editor_property('allow_cpu_access',False)
            if not sms.set_lod_screen_sizes(m,[1.0,.22,.094,.035]):raise ValueError('Seuils '+k)
            save(m)
            log('forme',k,counts,sms.get_convex_collision_count(m),list(sms.get_lod_screen_sizes(m)),m.get_bounds().box_extent)
    finally:
        u.SystemLibrary.execute_console_command(w,flag+' '+str(old))

# Sur la chaussée sculptée, la roche doit traverser une dalle, sans recréer un second réseau de joints.
# Les deux accessoires utilisent leurs UV d'origine. Le bois des poutres suit le fil vertical.
def surface(k):
    ensure()
    name='M_Maree_'+k
    m=part(name) or tools.create_asset(name,BASE,u.Material,u.MaterialFactoryNew())
    m.modify()
    ed.delete_all_material_expressions(m)
    put(m,two_sided=k=='Seau')
    def node(t,x,y,**attrs):
        return put(ed.create_material_expression(m,t,x,y),**attrs)
    def wire(a,b,c):
        if not ed.connect_material_expressions(a,'',b,c):raise ValueError('Entrée '+c)
    def hlsl(desc,inputs,code,x,y,typ='FLOAT3'):
        pins=[put(u.CustomInput(),input_name=k) for k in inputs]
        f=node(u.MaterialExpressionCustom,x,y,inputs=pins,code=code,description=desc,
               output_type=getattr(u.CustomMaterialOutputType,'CMOT_'+typ))
        for pin,source in inputs.items():wire(source,f,pin)
        return f
    def output(label,sources,code,y,p,typ='FLOAT1'):
        f=hlsl(label,sources,code,-500,y,typ)
        if not ed.connect_material_property(f,'',p):raise ValueError('Sortie '+label)
    xy=node(u.MaterialExpressionWorldPosition,-2560,-370)
    if k=='Roche':
        uv=hlsl('Projection pierre à 150 cm',{'W':xy},'return W.xy/150.;',-2210,-402,'FLOAT2')
    elif k=='Bois':
        uv=hlsl('Fil du bois',{'W':xy},'''
          float3 N=abs(cross(ddx(W),ddy(W)));
          float2 p=(N.z>max(N.x,N.y)) ? W.xy : float2((N.x>N.y ? W.y : W.x),-W.z);
          return p/float2(58.,88.);
        ''',-2210,-402,'FLOAT2')
    else:uv=node(u.MaterialExpressionTextureCoordinate,-2210,-405)
    def sample(channel,mode,y):
        t=part('T_Maree_'+k+'_'+channel)
        if not t:raise ValueError(channel)
        e=node(u.MaterialExpressionTextureSample,-1720,y,texture=t,sampler_type=mode)
        wire(uv,e,'UVs')
        return e
    T=u.MaterialSamplerType
    alb=sample('Albedo',T.SAMPLERTYPE_COLOR,-977)
    orm=sample('ORM',T.SAMPLERTYPE_MASKS,-319)
    norm=sample('Normal',T.SAMPLERTYPE_NORMAL,498)
    teinte=node(u.MaterialExpressionVectorParameter,-1370,-1240,parameter_name='Pigment',default_value=u.LinearColor(1.05,1.04,1.08,1.))
    if k=='Roche':
        # « Averse » est la pluie qui tombe, « Mouille » l'eau restée au sol deux minutes de plus.
        eau=node(u.MaterialExpressionScalarParameter,-1810,195,parameter_name='Mouille',default_value=.19)
        pluie=node(u.MaterialExpressionScalarParameter,-1810,305,parameter_name='Averse',default_value=.19)
        timer=node(u.MaterialExpressionTime,-1480,1004)
        # Sous un toit, il ne tombe aucune goutte et le pavé garde peu d'eau. Sans relevé des toits, tout est dehors.
        releve=ambiance.VFX+'/T_Astra_Abri'
        if lib.does_asset_exist(releve):
            toits=node(u.MaterialExpressionTextureObject,-2210,640,texture=u.load_asset(releve),
                       sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            ouvert=hlsl('Ciel au-dessus du pavé',dict(W=xy,Abri=toits),ambiance.remplir(ambiance.A_DECOUVERT),-1810,640,'FLOAT1')
        else:
            ouvert=node(u.MaterialExpressionConstant,-1810,640,r=1.)
            log('Relevé des toits absent : lancer astra_ambiance.construire(), puis palette()')
        film=hlsl('Cuves au fil des dalles',dict(W=xy,Carte=orm,Mouille=eau,Ouvert=ouvert),'''
           float2 v=W.xy*.014;
           float r=sin(v.x+sin(2.53*v.y))*cos(v.y-.3*cos(v.x*1.13));
           float h=.16+.72*smoothstep(-.30,.42,r+.16*cos(v.x*3.+v.y*7.)+.32*(.5-Carte.g));
           return saturate((.19+(Mouille-.19)*lerp(.25,1.,Ouvert))*(h+.2*(1.-Carte.r)));
        ''',-1130,100,'FLOAT1')
        output('Pierre de la rade',dict(A=alb,Ton=teinte,Eau=film),'''
           float l=dot(A,float3(.26,.64,.10));
           return saturate(lerp(l.xxx,A,.29)*Ton.rgb*(1.-Eau*.43));
        ''',-931,mp.MP_BASE_COLOR,'FLOAT3')
        output('Mouillage',dict(O=orm,Eau=film),'return lerp(.28+.62*O.g,.061+.042*O.g, smoothstep(.03,.91,Eau));',-410,mp.MP_ROUGHNESS)
        output('Gouttes dans les creux',dict(W=xy,Nrm=norm,Eau=film,Averse=pluie,TimeS=timer,Ouvert=ouvert),'''
           float2 uv=W.xy*.030;
           float rnd=frac(sin(dot(floor(uv),float2(17.91,81.79)))*21757.18);
           float2 f=frac(uv)-.5+.23*sin(float2(rnd*48.,rnd*71.));
           float d=length(f),t=frac(TimeS*1.63+rnd*7.61);
           float ring=d-t*.337;
           float ripple=sin(ring*128.)*(1.-smoothstep(.0,.058,abs(ring)))*(1.-t)*saturate((Averse-.19)*1.25)*Ouvert;
           return normalize(float3((Nrm.xy+float2(.055,-.05))*(.63-.56*Eau)+.14*Eau*ripple*f/(d+.01),max(Nrm.z,.62)));
        ''',435,mp.MP_NORMAL,'FLOAT3')
    else:
        output('Chêne de cale',dict(A=alb,Ton=teinte,O=orm),'''
           float3 teinte=lerp(Ton.rgb,float3(.90,1.07,1.23),saturate(O.b));
           return saturate(A.rgb*teinte);
        ''',-899,mp.MP_BASE_COLOR,'FLOAT3')
        output('Grain',dict(O=orm),'return clamp(O.g*.83+.053-.11*O.b,.18,.91);',-395,mp.MP_ROUGHNESS)
        output('Fibres',dict(Nrm=norm),'return normalize(float3(Nrm.xy*'+('.55' if k=='Bois' else '.91')+',max(.55,Nrm.z)));',433,mp.MP_NORMAL,'FLOAT3')
    output('Métal nu',dict(O=orm),'return saturate(O.b);',-80,mp.MP_METALLIC)
    output('Creux',dict(O=orm),'return lerp(.26,1.,O.r);',190,mp.MP_AMBIENT_OCCLUSION)
    ed.recompile_material(m)
    save(m)
    log('matière',name)
    return m

PIGMENTS={
 'gneiss':('Roche',(1.22,1.42,1.80)),'gneissFer':('Roche',(.82,1.,1.24)),'gneissOr':('Roche',(1.54,1.46,1.29)),
 'limestone':('Roche',(2.42,2.25,1.99)),'sand':('Roche',(2.10,1.8,1.33)),'rock':('Roche',(1.32,1.28,1.28)),
 'pale':('Roche',(2.7,2.64,2.52)),'wood':('Bois',(1.09,.75,.59)),'oak':('Bois',(1.52,1.05,.68)),
 'bark':('Bois',(.64,.42,.31)),'plank':('Bois',(1.91,1.27,.87)),'plank2':('Bois',(1.66,1.04,.63))}
def label(key):
    return 'M_Quai_'+key+'_Maree' if key.startswith('gneiss') else 'MI_Maree_'+key
def palette(rebuild=True):
    ensure()
    masters={k:surface(k) if rebuild or not part('M_Maree_'+k) else part('M_Maree_'+k) for k in MATS}
    for key,(family,values) in PIGMENTS.items():
        name=label(key)
        mi=part(name) or tools.create_asset(name,BASE,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        ed.set_material_instance_parent(mi,masters[family])
        if not ed.set_material_instance_vector_parameter_value(mi,'Pigment',u.LinearColor(*values,1.)):
            raise ValueError(name)
        ed.update_material_instance(mi)
        save(mi)
    for k in PROP:
        m=part('SM_Maree_'+k)
        if len(m.get_editor_property('static_materials'))!=1:raise ValueError(k)
        m.modify()
        m.set_material(0,masters[k])
        save(m)
    log('palette',len(PIGMENTS))

def unique(label):
    found=[a for a in act.get_all_level_actors() if a.get_actor_label()==label]
    if len(found)>1:raise ValueError('Doublon '+label)
    return found[0] if found else None
def prop(actor,k,x,y,z,yaw,scale,tag=None):
    sm=part('SM_Maree_'+k)
    mat=part('M_Maree_'+k)
    if not sm or not mat:raise ValueError(k)
    a=unique(actor)
    if not a:
        if actor!='Maree_Seau':raise ValueError(actor)
        a=act.spawn_actor_from_class(u.StaticMeshActor,u.Vector(x,y,z),u.Rotator())
        a.set_actor_label(actor)
        a.set_folder_path('Oréa/Quai')
    a.modify()
    c=a.static_mesh_component
    c.modify()
    c.set_static_mesh(sm)
    c.set_editor_property('override_materials',[])
    c.set_material(0,mat)
    c.set_collision_profile_name('BlockAll')
    a.set_actor_enable_collision(True)
    a.set_actor_scale3d(u.Vector(scale,scale,scale))
    a.set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(yaw=yaw,roll=0,pitch=0),False,True)
    if tag and tag not in [str(t) for t in a.tags]:put(a,tags=list(a.tags)+[tag])
    log('pose',actor,a.get_actor_bounds(False),c.get_collision_profile_name())
    return a
def poser():
    ensure()
    if not all(part(label(i)) for i in PIGMENTS):raise ValueError('Préparer la palette')
    todo=[]
    for a in act.get_all_level_actors():
        if not isinstance(a,u.StaticMeshActor):continue
        n=a.get_actor_label()
        if not (n.startswith(('Passage_Arc','Vigie_Salines','Vigie_MaisonDuPhare','Marchandise_')) or
                n in ('Passage_Pierres','OR_Parvis','Vitrine_Oréa','Voiture_0')):continue
        c=a.static_mesh_component
        if not c.static_mesh or c.static_mesh.get_name() in ('SM_Maree_Fut','Tonneau'):continue
        for i in range(c.get_num_materials()):
            old=c.get_material(i)
            if not old:continue
            key=old.get_name().removeprefix('MI_Relief_').removeprefix('M_Quai_')
            if key not in PIGMENTS:continue
            if key in ('sand','limestone','pale') and n!='OR_Parvis':continue
            todo.append((a,c,i,part(label(key))))
    with u.ScopedEditorTransaction('Oréa • Le dernier fût'):
        for a,c,i,mat in todo:
            a.modify()
            c.modify()
            c.set_material(i,mat)
        log('surfaces affectées',len(todo))
        for n,yaw,s in [('Marchandise_0_2',17.,.87),('Marchandise_2_2',98.,.87),('Marchandise_5_2',-34.,.89)]:
            v=unique(n).get_actor_location()
            prop(n,'Fut',v.x,v.y,v.z,yaw,s)
        a=prop('Marchandise_5_1','Fut',-15922.,-132.4,7809.,42.,1.029,'Indice_Cerclage')
        v,e=a.get_actor_bounds(False)
        prop('Maree_Seau','Seau',v.x-3.,v.y+3.,v.z+e.z-1.6,4.,.71)
    log('carte modifiée, validation attendue')
def verifier():
    ensure()
    counts={}
    for k in PROP:
        m=part('SM_Maree_'+k)
        if sms.get_lod_count(m)!=4 or sms.get_convex_collision_count(m)!=1:raise ValueError(k+' LOD/collision')
        counts[k]=[m.get_num_triangles(i)for i in range(4)]
    for k in MATS:
        for ch,mode in MAPS.items():
            t=part('T_Maree_'+k+'_'+ch)
            if not t or t.get_editor_property('compression_settings')!=mode or t.get_editor_property('srgb')!=(ch=='Albedo') or t.get_editor_property('never_stream'):raise ValueError(k+' '+ch)
    meshes=[]
    for n in ('Marchandise_5_1','Maree_Seau','Marchandise_0_2','Marchandise_2_2','Marchandise_5_2'):
        a=unique(n)
        c=a.static_mesh_component
        k='Seau' if n=='Maree_Seau' else 'Fut'
        if c.static_mesh!=part('SM_Maree_'+k) or c.get_material(0)!=part('M_Maree_'+k):raise ValueError('Modèle '+n)
        if not a.get_actor_enable_collision() or c.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)!=u.CollisionResponseType.ECR_BLOCK:raise ValueError('Collision '+n)
        meshes.append(a)
    if 'Indice_Cerclage' not in [str(t) for t in meshes[0].tags]:raise ValueError('Indice absent')
    f,ef=meshes[0].get_actor_bounds(False)
    b,eb=meshes[1].get_actor_bounds(False)
    if abs(b.z-eb.z-f.z-ef.z)>2. or math.hypot(f.x-b.x,f.y-b.y)>7:raise ValueError('Seau instable')
    c=unique('Passage_Pierres').static_mesh_component
    sols=[c.get_material(i).get_name()for i in range(c.get_num_materials())]
    if sum(name.startswith('M_Quai_gneiss') and name.endswith('_Maree')for name in sols)!=3:raise ValueError('Pluie')
    actors=slots=0
    for a in act.get_all_level_actors():
        if not isinstance(a,u.StaticMeshActor):continue
        c=a.static_mesh_component
        updated=sum(bool(c.get_material(i) and c.get_material(i).get_path_name().startswith(BASE+'/'))for i in range(c.get_num_materials()))
        if updated:actors+=1
        slots+=updated
    log('Contrôle',counts,'acteurs',actors,'affectations',slots,'textures',len(MAPS)*len(MATS))

def bassin():
    name='M_Seau_Eau'
    m=part(name) or tools.create_asset(name,BASE,u.Material,u.MaterialFactoryNew())
    m.modify()
    ed.delete_all_material_expressions(m)
    put(m,two_sided=True)
    def node(t,x,y,**attrs):
        return put(ed.create_material_expression(m,t,x,y),**attrs)
    def plug(src,p):
        if not ed.connect_material_property(src,'',p):raise ValueError(p)
    plug(node(u.MaterialExpressionConstant3Vector,-470,-490,constant=u.LinearColor(.011,.058,.068,1.)),mp.MP_BASE_COLOR)
    plug(node(u.MaterialExpressionConstant,-390,-269,r=.088),mp.MP_ROUGHNESS)
    plug(node(u.MaterialExpressionConstant,-390,-122,r=.53),mp.MP_SPECULAR)
    params={'PosCm':node(u.MaterialExpressionWorldPosition,-1200,12),'Sec':node(u.MaterialExpressionTime,-1200,270),
            'Pluie':node(u.MaterialExpressionScalarParameter,-1240,524,parameter_name='Averse',default_value=.19)}
    ripple=node(u.MaterialExpressionCustom,-540,180,inputs=[put(u.CustomInput(),input_name=k)for k in params],code="""
    float2 uv=PosCm.xy*.081;
    float2 c=floor(uv);
    float r=frac(sin(dot(c,float2(173.1,13.3)))*14542.13);
    float t=frac(Sec*1.67+r*13.);
    float2 p=frac(uv)-.5+.18*sin(float2(r*11.,r*53.));
    float d=length(p);
    float a=d-.31*t;
    float force=.19*(1.-t)*sin(120.*a)*(1.-smoothstep(.0,.075,abs(a)))*saturate((Pluie-.19)*1.25);
    float2 wave=sin(uv.xy*9.+Sec*1.7)+sin(uv.yx*6.-Sec*1.3);
    return normalize(float3(wave*.012+force*p/(d+.001),1.));
    """,description='Les gouttes de la treizième marée')
    for pin,param in params.items():
        if not ed.connect_material_expressions(param,'',ripple,pin):raise ValueError(pin)
    plug(ripple,mp.MP_NORMAL)
    ed.recompile_material(m)
    save(m)
    return m

def fit_crates():
    # L'ancien volume englobait toute la cargaison et masquait le cerclage et le seau.
    for n,collider in [('Marchandise_5_0','Fret_5'),('Marchandise_5_3','Fret_5_Haut')]:
        box=unique(n)
        pos=box.get_actor_bounds(False)[0]
        rot=box.get_actor_rotation()
        size=box.get_actor_scale3d()
        e=box.static_mesh_component.static_mesh.get_bounds().box_extent
        a=unique(collider)
        if not a:
            a=act.spawn_actor_from_class(u.StaticMeshActor,pos,rot)
            a.set_actor_label(collider)
            a.set_folder_path('Oréa/Collisions')
            a.static_mesh_component.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
        a.modify()
        c=a.static_mesh_component
        c.modify()
        a.set_actor_hidden_in_game(True)
        a.set_actor_enable_collision(True)
        c.set_cast_shadow(False)
        c.set_collision_profile_name('BlockAll')
        c.set_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA,u.CollisionResponseType.ECR_IGNORE)
        a.set_actor_scale3d(u.Vector(*[max(.02,(abs(s)*b-1.0)*.02) for s,b in zip(size.to_tuple(),e.to_tuple())]))
        a.set_actor_location_and_rotation(pos,rot,False,True)
        log('caisse',collider,a.get_actor_bounds(False))

def cachet(cache):
    w=ensure()
    base=cache/'Housing & Furniture'/'aelyra_treize_feux'
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    try:
        u.SystemLibrary.execute_console_command(w,flag+' 0')
        for idx in range(4):
            path=base/('SM_TreizeFeux'+('_L'+str(idx) if idx else '')+'.fbx')
            record=json.loads(path.with_suffix('.json').read_bytes())
            check(path,record['sha256'])
            if idx==0:m=part('SM_TreizeFeux') or fbx(path)
            elif sms.get_lod_count(m)<=idx:
                if sms.import_lod(m,idx,str(path))!=idx:raise ValueError('LOD absent '+path.name)
            if m.get_num_triangles(idx)!=record['triangles']:raise ValueError('Topologie '+path.name)
    finally:
        u.SystemLibrary.execute_console_command(w,flag+' '+str(old))
    if not sms.set_lod_screen_sizes(m,[1.0,.13,.057,.024]):raise ValueError('LOD du cachet')
    m.modify()
    mats={'eau':part('M_Seau_Eau') or bassin()}
    for key in ('copper','sea','gold','bark','coeur'):
        mats[key]=u.load_asset('/Game/Orea/Mat/'+('MI_coeur' if key=='coeur' else 'MI_Relief_'+key))
    for i,slot in enumerate(m.get_editor_property('static_materials')):
        key=str(slot.get_editor_property('material_slot_name')).removeprefix('Cachet_')
        if not mats[key]:raise ValueError(key)
        m.set_material(i,mats[key])
    save(m)
    origin=m.get_bounds().origin
    angle=-77.-math.degrees(math.atan2(origin.y,origin.x))
    log('cachet',origin,angle,[m.get_num_triangles(i)for i in range(4)])
    with u.ScopedEditorTransaction('Oréa • Cachet des treize feux'):
        f=unique('Marchandise_5_1')
        p=f.get_actor_location()
        b=unique('Maree_Seau')
        b.modify()
        b.set_actor_location(u.Vector(p.x,p.y,b.get_actor_location().z),False,True)
        a=unique('Maree_TreizeFeux')
        r=u.Rotator(yaw=angle,pitch=0.,roll=0.)
        if not a:
            a=act.spawn_actor_from_class(u.StaticMeshActor,p,r)
            a.set_actor_label('Maree_TreizeFeux')
            a.set_folder_path('Oréa/Quai')
        a.modify()
        a.static_mesh_component.modify()
        a.static_mesh_component.set_static_mesh(m)
        a.set_actor_enable_collision(False)
        a.set_actor_location_and_rotation(p,r,False,True)
        if 'Averse_Coupe' not in [str(t)for t in a.tags]:put(a,tags=list(a.tags)+['Averse_Coupe'])
        fit_crates()
    log('emplacement',a.get_actor_bounds(False))
