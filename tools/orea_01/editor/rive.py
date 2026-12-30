"""Oréa • façades de la rue et garde du parvis. Exécuter hors jeu sur L_Quai."""
from pathlib import Path
import importlib.util
import unreal as u


def local(name):
    spec=importlib.util.spec_from_file_location('quai_'+name,Path(__file__).with_name(name+'.py'))
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


q=local('maree')
q.BASE='/Game/Orea/Facades'
q.MATS={'Moellon':'rustic_stone_wall_02','Chaux':'clay_plaster','Lattes':'weathered_brown_planks'}
ed,mp,put,part,tools,save,BASE,log=q.ed,q.mp,q.put,q.part,q.tools,q.save,q.BASE,q.log
GARDE={
 'Lame':('/Game/ParagonKwang/Characters/Heroes/Kwang/Meshes/Kwang_GDC',
         '/Game/ParagonKwang/Characters/Heroes/Kwang/Animations/Idle',-140.42,6.70,7805.4,-12.,1.95),
 # Yin porte la tenue de base à l'écran des voies : Perluise garde la tenue masquée, blanche et rouge.
 'Courant':('/Game/ParagonYin/Characters/Heroes/Yin/Skins/WindGauntlet/Meshes/Yin_WindGauntlet',
         '/Game/ParagonYin/Characters/Heroes/Yin/Animations/Idle_Combat',-137.68,6.70,7805.4,12.,1.83),
}
BUILDINGS=('MaisonBraise','MaisonBrume','MaisonSauge','BanqueDesMarees')
# Un seul passage de textures par pixel, échelle mondiale en cm.
def master(k):
    name='M_Rive_'+k
    m=part(name) or tools.create_asset(name,BASE,u.Material,u.MaterialFactoryNew())
    m.modify()
    ed.delete_all_material_expressions(m)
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
    scale={'Moellon':410,'Chaux':182,'Lattes':171,'Bois':91}[k]
    uv=hlsl('Projection en centimètres',{'P':xy},'''
       float3 normalGeo=abs(cross(ddx(P),ddy(P)));
       float2 p=normalGeo.z>max(normalGeo.x,normalGeo.y)?P.xy:float2(normalGeo.x>normalGeo.y?P.y:P.x,-P.z);
       return p/'''+str(scale)+'.;',-2190,-391,'FLOAT2')
    def sample(channel,mode,y):
        t=u.load_asset('/Game/Orea/Maree/T_Maree_Bois_'+channel) if k=='Bois' else part('T_Maree_'+k+'_'+channel)
        if not t:raise ValueError(channel)
        e=node(u.MaterialExpressionTextureSample,-1720,y,texture=t,sampler_type=mode)
        wire(uv,e,'UVs')
        return e
    T=u.MaterialSamplerType
    alb=sample('Albedo',T.SAMPLERTYPE_COLOR,-977)
    orm=sample('ORM',T.SAMPLERTYPE_MASKS,-319)
    norm=sample('Normal',T.SAMPLERTYPE_NORMAL,498)
    teinte=node(u.MaterialExpressionVectorParameter,-1370,-1240,parameter_name='Pigment',default_value=u.LinearColor(1.05,1.04,1.08,1.))
    output('Patine du bas des murs',dict(P=xy,A=alb,O=orm,Ton=teinte),'''
      float3 a=A.rgb;
      float gris=dot(a,float3(.26,.65,.09));
      float hum=(1.-smoothstep(7808.,7883.,P.z+13.*sin(.064*P.x+.04*P.y)+28.*(O.r-.72)));
      float v=.967+.033*sin(.012*P.x+.014*P.z+sin(.02*P.y));
      return saturate(lerp(gris.xxx,a,.47)*Ton.rgb*lerp(float3(v,v,v),float3(.58,.65,.56),hum));
    ''',-820,mp.MP_BASE_COLOR,'FLOAT3')
    output('Rugosité',dict(O=orm),'return clamp(O.g*.83+.065,.30,.96);',-395,mp.MP_ROUGHNESS)
    output('Détails',dict(Nrm=norm),'return normalize(float3(Nrm.xy*.76,max(.45,Nrm.z)));',433,mp.MP_NORMAL,'FLOAT3')
    output('Occlusion',dict(O=orm),'return lerp(.24,1.,O.r);',190,mp.MP_AMBIENT_OCCLUSION)
    ed.set_material_usage(m,u.MaterialUsage.MATUSAGE_NANITE)
    ed.recompile_material(m)
    save(m)
    return m

COLORS={'Braise':(1.34,1.08,.88),'Sauge':(1.02,1.15,.94),'Brume':(.93,1.05,1.16),'Marees':(1.16,1.12,1.0)}
def materials():
    q.ensure()
    parents={k:master(k) for k in (*q.MATS,'Bois')}
    for key,col in COLORS.items():
        for k,rgb in [('Moellon',(.94,.88,.79)),('Chaux',(2.72,2.50,2.09)),('Lattes',(1.13,.91,.74)),('Bois',(.64,.46,.39))]:
            n='MI_Rive_'+k+key
            mi=part(n) or tools.create_asset(n,BASE,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
            mi.modify()
            ed.set_material_instance_parent(mi,parents[k])
            color=u.LinearColor(*[x*y for x,y in zip(rgb,col)],1.)
            if not ed.set_material_instance_vector_parameter_value(mi,'Pigment',color):raise RuntimeError(n)
            ed.update_material_instance(mi)
            save(mi)

def apply():
    q.ensure()
    jobs=[]
    for label in BUILDINGS:
        key=next(k for k in COLORS if label.endswith(k))
        a=q.unique(label)
        c=a.static_mesh_component
        for i,s in enumerate(c.static_mesh.get_editor_property('static_materials')):
            slot=str(s.get_editor_property('material_slot_name')).removeprefix('M_')
            role={'limestone':'Moellon','ivory':'Chaux','wood':'Bois','oak':'Bois','bark':'Bois',
                  'plank':'Lattes','plank2':'Lattes'}.get(slot)
            if not role:continue
            m=part('MI_Rive_'+role+key)
            if not m:raise RuntimeError(label+' '+role)
            jobs.append((a,c,i,m))
    with u.ScopedEditorTransaction('Oréa • parements du parvis'):
        for a,c,i,m in jobs:
            a.modify()
            c.modify()
            c.set_material(i,m)
            if c.get_material(i)!=m:raise RuntimeError(a.get_actor_label())
    return len(jobs)


def gardes():
    q.ensure()
    g=local('guetteurs')
    g.GARDES.update(GARDE)
    r=g.affecter(GARDE)
    for k in GARDE:
        npc=q.unique('Veille_'+k)
        c=npc.skeletal_mesh_component
        c.set_editor_property('ld_max_draw_distance',3800.)
        c.set_editor_property('enable_update_rate_optimizations',True)
        loc=npc.get_actor_location()
        loc.z+=91
        label='Emprise_'+k
        a=q.unique(label) or q.act.spawn_actor_from_class(u.StaticMeshActor,loc,u.Rotator())
        a.modify()
        a.set_actor_label(label)
        obj=a.static_mesh_component
        obj.modify()
        obj.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cylinder'))
        a.set_actor_location(loc,False,True)
        a.set_actor_scale3d(u.Vector(.60,.60,1.82))
        obj.set_cast_shadow(False)
        a.set_actor_hidden_in_game(True)
        obj.set_visibility(False)
        obj.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        obj.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        obj.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN,u.CollisionResponseType.ECR_BLOCK)
    return r
