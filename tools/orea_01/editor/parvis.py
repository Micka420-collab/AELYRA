"""Oréa • montage local de la placette. Les dépendances Fab restent dans le projet Unreal."""
import unreal as u
import json
from rive import q

ROOT='/Game/Fab/Village_House_with_Garden_and_Stone_Well/Detailed_Village_House_GLB/Materials/'
NOMS=('Margelle','Couverture','Treuil','Brouette','Chaudron','Roue')
MEGA={'Malle':'wldhebh_LOD0_TIER1_000','Couvercle':'wldhebh_LOD0_TIER1_001',
      'Panier':'SM_xedraj1_tier_1','Table':'SM_xiwiffymw_tier_1'}

def modules(cache):
    world=q.ensure()
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    root=cache/'Buildings & Architecture'/'ModulesJardin'
    try:
        u.SystemLibrary.execute_console_command(world,flag+' 0')
        for k in NOMS:
            name='SM_Rive_'+k
            counts=[]
            for lod in range(4):
                path=root/(name+('_L'+str(lod) if lod else '')+'.fbx')
                rec=json.loads(path.with_suffix('.json').read_bytes())
                q.check(path,rec['sha256'])
                if rec['lod']!=lod or rec['uv1']['proof']['overlaps']:raise ValueError(path.name)
                if not lod:
                    mat=u.load_asset(ROOT+rec['deps'][0])
                    if not mat:raise RuntimeError('Matériau absent '+str(rec['deps']))
                    m=q.part(name) or q.fbx(path)
                    if len(m.get_editor_property('static_materials'))!=1:raise ValueError(name)
                    m.modify()
                    m.set_material(0,mat)
                elif q.sms.get_lod_count(m)<=lod:
                    if q.sms.import_lod(m,lod,str(path))!=lod:raise RuntimeError(str(path))
                counts.append(m.get_num_triangles(lod))
            if q.sms.get_lod_count(m)!=4 or sorted(set(counts),reverse=True)!=counts or counts[-1]>2000:raise ValueError(counts)
            if k in ('Margelle','Brouette') and not q.sms.get_convex_collision_count(m):
                if q.sms.add_simple_collisions(m,u.ScriptingCollisionShapeType.NDOP26)<0:raise ValueError(name)
            if not q.sms.set_lod_screen_sizes(m,[1.,.34,.14,.045]):raise ValueError(k)
            q.save(m)
            q.log('Jardin',k,counts)
    finally:
        u.SystemLibrary.execute_console_command(world,flag+' '+str(old))

def meubles():
    assets=u.AssetRegistryHelpers.get_asset_registry().get_assets_by_path('/Game/Fab/Megascans/3D',True)
    result={}
    for k,name in MEGA.items():
        p,=[str(a.package_name) for a in assets if str(a.asset_name)==name and '/High/' in str(a.package_name)]
        dest=q.BASE+'/SM_Rive_'+k
        m=q.part('SM_Rive_'+k) or q.lib.duplicate_asset(p,dest)
        if not m or not m.get_material(0):raise RuntimeError(k)
        m.modify()
        if q.sms.get_lod_count(m)==1:
            levels=[q.put(u.StaticMeshReductionSettings(),percent_triangles=v,screen_size=s) for v,s in [(1.,1.),(.55,.29),(.26,.12),(.13,.04)]]
            opts=q.put(u.StaticMeshReductionOptions(),auto_compute_lod_screen_size=False,reduction_settings=levels)
            q.sms.set_lods(m,opts)
        if q.sms.get_lod_count(m)!=4:raise RuntimeError(k)
        if k in ('Malle','Table') and not q.sms.get_convex_collision_count(m):
            if q.sms.add_simple_collisions(m,u.ScriptingCollisionShapeType.NDOP26)<0:raise ValueError(k)
        q.save(m)
        result[k]=[m.get_num_triangles(i) for i in range(4)]
    return result

def poser(k,x,y,z,yaw,scale,pitch=0.,roll=0.):
    name='JardinRive_'+k
    sm=q.part('SM_Rive_'+k)
    if not sm:raise ValueError(name)
    rot=u.Rotator(yaw=yaw,pitch=pitch,roll=roll)
    pos=u.Vector(x,y,z)
    a=q.unique(name) or q.act.spawn_actor_from_class(u.StaticMeshActor,pos,rot)
    a.modify()
    a.set_actor_label(name)
    a.set_folder_path('Oréa/Placette')
    c=a.static_mesh_component
    c.modify()
    c.set_static_mesh(sm)
    visible=k in ('Margelle','Brouette','Table','Malle')
    c.set_collision_profile_name('BlockAll' if visible else 'NoCollision')
    a.set_actor_enable_collision(visible)
    a.set_actor_scale3d(u.Vector(*scale) if isinstance(scale,tuple) else u.Vector(scale,scale,scale))
    a.set_actor_location_and_rotation(pos,rot,False,True)
    c.set_editor_property('ld_max_draw_distance',4400. if k in ('Couverture','Margelle','Treuil') else 2600.)
    return a

def scene():
    q.ensure()
    with u.ScopedEditorTransaction('Oréa • la placette du puits'):
        poser('Margelle',-15702,-862,7801,4,.78)
        poser('Couverture',-15702,-862,7801,4,(1.13,.97,1.05))
        poser('Treuil',-15702,-862,7858,4,(1.03,.86,.78))
        poser('Brouette',-15866,-770,7803,11,1.08)
        poser('Table',-15538,-963,7801,13,1.30)
        poser('Panier',-15555,-967,7869.5,31,.84)
        poser('Chaudron',-15516,-953,7869.5,-25,.87)
        poser('Malle',-15605,-1051,7802,8,1.)
        poser('Couvercle',-15605,-1051,7802,8,1.)
        poser('Roue',-15842,-926,7843,62,.54,0.,76.)
    return audit()

def audit():
    out={}
    for k in (*NOMS,*MEGA):
        a=q.unique('JardinRive_'+k)
        c=a.static_mesh_component
        sm=c.static_mesh
        b,e=a.get_actor_bounds(False)
        tris=[sm.get_num_triangles(i) for i in range(q.sms.get_lod_count(sm))]
        if not c.get_material(0) or len(tris)!=4 or not 0<tris[-1]<=2000 or tris[0]>15000:raise ValueError(k)
        out[k]=dict(bounds=[round(v,1) for v in (b.x,b.y,b.z,e.x,e.y,e.z)],lod=tris)
    return out

def ambiance():
    q.ensure()
    with u.ScopedEditorTransaction('Oréa • bassin et lumières du guet'):
        v=u.Vector(-15702.,-862.,7834.)
        name='JardinRive_Aigue'
        a=q.unique(name) or q.act.spawn_actor_from_class(u.StaticMeshActor,v,u.Rotator())
        a.modify()
        a.set_actor_label(name)
        a.set_folder_path('Oréa/Placette')
        a.set_actor_location(v,False,True)
        a.set_actor_scale3d(u.Vector(1.58,1.58,.018))
        a.set_actor_enable_collision(False)
        c=a.static_mesh_component
        c.modify()
        c.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cylinder'))
        c.set_material(0,u.load_asset('/Game/Orea/Maree/M_Seau_Eau'))
        c.set_cast_shadow(False)
        c.set_editor_property('ld_max_draw_distance',2300.)
        for k,pos,flux,col,r in [
                ('Veilleuse',(-15683,-817,7966),.48,(1.,.61,.30),350.),
                ('Vasque',(-15702,-862,7857),.026,(.22,.84,1.),99.),
                ('Etal',(-15545,-879,7961),.29,(1.,.75,.48),285.),
                ('Parvis',(-13907,-487,8013),.52,(1.,.85,.68),436.)]:
            name='Renvoi_'+k
            loc=u.Vector(*pos)
            a=q.unique(name) or q.act.spawn_actor_from_class(u.PointLight,loc,u.Rotator())
            a.modify()
            a.set_actor_label(name)
            a.set_folder_path('Oréa/Lumières')
            c=a.get_component_by_class(u.PointLightComponent)
            c.modify()
            c.set_mobility(u.ComponentMobility.MOVABLE)
            a.set_actor_location(loc,False,True)
            c.set_intensity_units(u.LightUnits.CANDELAS)
            c.set_intensity(flux)
            c.set_use_inverse_squared_falloff(True)
            c.set_light_color(u.LinearColor(*col,1.))
            c.set_source_radius(19.)
            c.set_soft_source_radius(33.)
            c.set_attenuation_radius(r)
            c.set_cast_shadows(False)
            c.set_max_draw_distance(1670.)
            c.set_indirect_lighting_intensity(0.)
            c.set_specular_scale(.24)
            c.set_volumetric_scattering_intensity(.06)
