"""Oréa. Installation ou remplacement d'un guetteur sur L_Quai depuis l'éditeur.
Les chemins désignent des assets déjà importés. Ne modifie pas les packs fournis.
La validation de tout le lot précède toute mutation. Sauvegarder après inspection.
"""
import unreal as u
import math

IDLE='/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'
# Ces quatre postes sont en réserve : leurs modèles provisoires ont quitté la carte (personnages.py).
# Remplacer d'abord le maillage par un modèle terminé, puis reposer le poste avec affecter().
GARDES={
    'Guet':('/Game/Orea/Acteurs/SK_Ressac/SK_Ressac','/Game/Orea/Gestes/A_GuetDuRessac',-157.89,1.14,7806.4,-121.,1.95),
    'Phare':('/Game/Orea/Acteurs/SK_RouteMarees/SK_RouteMarees',IDLE,-169.35,2.95,7809.,-82.,1.83),
    'Sylve':('/Game/Orea/Acteurs/SK_Nymphe/SK_Nymphe','/Game/Orea/Gestes/A_EcouteDuCalice',-151.66,1.60,7809.5,-117.,2.19),
    'Sondeur':('/Game/Orea/Acteurs/SK_Brisequille/SK_Brisequille','/Game/Orea/Gestes/A_PoidsDeSonde',-162.55,2.79,7809.4,-64.,2.25),
}

def prefab(chemin,animation):
    if not all(path.startswith('/Game/') and '..' not in path for path in (chemin,animation)):
        raise ValueError('Utiliser des chemins Unreal du projet')
    modele=u.load_asset(chemin)
    attente=u.load_asset(animation)
    if not isinstance(modele,u.SkeletalMesh) or not isinstance(attente,u.AnimSequence):
        raise ValueError('Maillage squelettique et animation de repos requis')
    squelette=modele.get_editor_property('skeleton')
    source=attente.get_editor_property('skeleton')
    if not squelette or not source:
        raise ValueError('Squelette absent')
    compatibles=squelette.get_editor_property('compatible_skeletons')
    # La compatibilité UE est orientée du modèle destinataire vers le clip.
    # La présence d'un nom de rig similaire ne suffit pas.
    if source!=squelette and not any(
        ref==source or str(ref)==source.get_path_name() or
        getattr(ref,'get_path_name',lambda:None)()==source.get_path_name()
        for ref in compatibles
    ):
        raise ValueError('Squelettes distincts. Réaliser et vérifier le retargeting du clip de repos.')
    if attente.get_play_length()<=0:raise ValueError('Clip vide')
    return modele,attente

def affecter(gardes):
    level=u.get_editor_subsystem(u.LevelEditorSubsystem)
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if level.is_in_play_in_editor() or monde.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Ouvrir la carte Oréa hors jeu')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    positions=[]
    for role,config in gardes.items():
        if role not in GARDES:raise ValueError(role)
        mesh,anim,x,y,z,yaw,height=config
        m,idle=prefab(mesh,anim)
        tag='Veille_'+role
        candidats=[a for a in actors.get_all_level_actors() if tag in map(str,a.get_editor_property('tags'))]
        if len(candidats)>1 or (candidats and not isinstance(candidats[0],u.SkeletalMeshActor)):
            raise ValueError('Tag de guetteur ambigu')
        ext=m.get_imported_bounds().box_extent
        # Les armes et les coiffes peuvent dépasser. Ne pas redimensionner une
        # silhouette déjà humanoïde pour faire coïncider la pointe de la lame.
        size=.02*float(ext.z)
        if not math.isfinite(size) or size<.3 or size>7:raise ValueError('Échelle non humaine')
        scale=1. if 1.56<=size<=2.46 and role!='Sondeur' else height/size
        pos=u.Vector(100*x,-100*y,z)
        rot=u.Rotator(yaw=yaw,pitch=0.,roll=0.)
        positions.append((tag,candidats[0] if candidats else None,pos,rot,m,idle,scale))
    with u.ScopedEditorTransaction('Oréa • Veilleurs de la rade'):
        for tag,a,pos,rot,m,idle,scale in positions:
            if not a:
                a=actors.spawn_actor_from_class(u.SkeletalMeshActor,pos,rot)
                a.set_actor_label(tag)
                a.set_editor_property('tags',[u.Name(tag)])
            a.modify()
            c=a.skeletal_mesh_component
            c.modify()
            c.set_mobility(u.ComponentMobility.MOVABLE)
            a.set_actor_location_and_rotation(pos,rot,False,True)
            a.set_actor_scale3d(u.Vector(scale,scale,scale))
            a.set_actor_enable_collision(False)
            if c.skeletal_mesh_asset!=m:c.set_editor_property('override_materials',[])
            c.set_skeletal_mesh_asset(m)
            c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
            clips=c.get_editor_property('animation_data')
            for k,v in (('anim_to_play',idle),('saved_looping',True),('saved_playing',True),('saved_play_rate',1.)):
                clips.set_editor_property(k,v)
            c.set_editor_property('animation_data',clips)
            c.set_editor_property('ld_max_draw_distance',6100.)
            c.set_editor_property('enable_update_rate_optimizations',True)
            c.set_cast_shadow(True)
            u.log(tag+' — '+m.get_name()+' / '+idle.get_name())
    return [(v[0],v[4].get_name(),v[5].get_name(),v[-1])for v in positions]


def relever_combattant(role,chemin):
    """Conserver les attaques et le contrôleur, vérifier le squelette avant le changement."""
    if role not in ('Duel_01','Duel_02','Duel_03'):raise ValueError('Poste de garde inconnu')
    level=u.get_editor_subsystem(u.LevelEditorSubsystem)
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if level.is_in_play_in_editor() or monde.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Ouvrir la carte Oréa hors jeu')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    garde,=[a for a in actors.get_all_level_actors() if a.get_actor_label()==role and isinstance(a,u.Character)]
    modele=u.load_asset(chemin)
    ancien=garde.mesh.skeletal_mesh_asset
    if not ancien or not isinstance(modele,u.SkeletalMesh) or not modele.get_editor_property('skeleton'):
        raise ValueError('Combattant sans squelette')
    if modele.get_editor_property('skeleton')!=ancien.get_editor_property('skeleton'):
        raise ValueError('Retargeting des montages de combat nécessaire')
    if not 1.54<=.02*modele.get_imported_bounds().box_extent.z<=2.52:
        raise ValueError('Vérifier la capsule, les pieds et la hauteur')
    with u.ScopedEditorTransaction('Oréa • Remplacer la tenue du garde'):
        garde.modify()
        garde.mesh.modify()
        if ancien!=modele:garde.mesh.set_editor_property('override_materials',[])
        garde.mesh.set_skeletal_mesh_asset(modele)
    return ancien.get_path_name(),modele.get_path_name()

def emprises():
    """Un volume simple par poste bloque la marche, tout en laissant passer la caméra."""
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or monde.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Ouvrir la carte Oréa hors jeu')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    ignore=u.CollisionResponseType.ECR_IGNORE
    block=u.CollisionResponseType.ECR_BLOCK
    pawn=u.CollisionChannel.ECC_PAWN
    cyl=u.load_asset('/Engine/BasicShapes/Cylinder')
    if not cyl:raise RuntimeError('Cylindre de collision indisponible')
    objs=actors.get_all_level_actors()
    result=[]
    with u.ScopedEditorTransaction('Oréa • Emprise des guetteurs'):
        for role,diametre,hauteur in [('Guet',.63,1.79),('Sylve',.51,1.76),('Sondeur',.92,2.12),('Phare',.55,1.72)]:
            pnj,=[v for v in objs if 'Veille_'+role in map(str,v.get_editor_property('tags'))]
            loc=pnj.get_actor_location()
            loc.z+=50.*hauteur
            nom='Emprise_'+role
            existants=[v for v in objs if v.get_actor_label()==nom]
            if len(existants)>1 or (existants and not isinstance(existants[0],u.StaticMeshActor)):
                raise ValueError(nom)
            a=existants[0] if existants else actors.spawn_actor_from_class(u.StaticMeshActor,loc,u.Rotator())
            a.modify()
            a.set_actor_label(nom)
            c=a.static_mesh_component
            c.modify()
            c.set_static_mesh(cyl)
            a.set_actor_location(loc,False,True)
            a.set_actor_scale3d(u.Vector(diametre,diametre,hauteur))
            c.set_cast_shadow(False)
            a.set_actor_hidden_in_game(True)
            c.set_visibility(False)
            c.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            c.set_collision_response_to_all_channels(ignore)
            c.set_collision_response_to_channel(pawn,block)
            result.append((nom,c.get_collision_response_to_channel(pawn)))
    return result

def reflets():
    """Rebond diffus des cristaux du chemin, limité aux trois postes au pied des arbres."""
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or monde.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise ValueError('Ouvrir la carte Oréa hors jeu')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    result=[]
    with u.ScopedEditorTransaction('Oréa • Reflets sous les branches'):
        for role,dx,dy,z,intensity,teinte in [
              ('Sylve',68.,28.,181.,.092,(.46,.88,1.)),
              ('Guet',81.,32.,182.,.115,(1.,.79,.52)),
              ('Sondeur',76.,-22.,217.,.103,(.55,.84,1.))]:
            cfg=GARDES[role]
            loc=u.Vector(cfg[2]*100+dx,-cfg[3]*100+dy,cfg[4]+z)
            nom='Renvoi_'+role
            existants=[v for v in actors.get_all_level_actors() if v.get_actor_label()==nom]
            if len(existants)>1 or (existants and not isinstance(existants[0],u.PointLight)):raise ValueError(nom)
            a=existants[0] if existants else actors.spawn_actor_from_class(u.PointLight,loc,u.Rotator())
            a.modify()
            a.set_actor_label(nom)
            c=a.get_component_by_class(u.PointLightComponent)
            c.modify()
            c.set_mobility(u.ComponentMobility.MOVABLE)
            a.set_actor_location(loc,False,True)
            c.set_intensity_units(u.LightUnits.CANDELAS)
            c.set_intensity(intensity)
            c.set_use_inverse_squared_falloff(True)
            c.set_light_color(u.LinearColor(*teinte,1.))
            c.set_source_radius(19.)
            c.set_soft_source_radius(32.)
            c.set_attenuation_radius(235.)
            c.set_cast_shadows(False)
            c.set_max_draw_distance(1630.)
            c.set_indirect_lighting_intensity(0.)
            c.set_specular_scale(.22)
            c.set_volumetric_scattering_intensity(.055)
            result.append(nom)
    return result
