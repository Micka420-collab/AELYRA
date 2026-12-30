"""Oréa • doublures animées compatibles avec le contrôleur de combat du projet."""
import unreal as u
from rive import q,local

ASSETS={
    'Kwang':('/Game/ParagonKwang/Characters/Heroes/Kwang/Meshes/KwangRosewood',
             '/Game/ParagonKwang/Characters/Heroes/Kwang/Animations/Idle'),
    # Apparences de l'écran de référence : tenue turquoise pour Yin, bandeau violet pour le Voyageur.
    'Yin':('/Game/ParagonYin/Characters/Heroes/Yin/Meshes/Yin',
           '/Game/ParagonYin/Characters/Heroes/Yin/Animations/Idle_Combat'),
    'Voyageur':('/Game/ParagonKwang/Characters/Heroes/Kwang/Meshes/Kwang_GDC',
                '/Game/ParagonKwang/Characters/Heroes/Kwang/Animations/Idle')}

def setup():
    q.ensure()
    g=local('guetteurs')
    sources={k:g.prefab(*v) for k,v in ASSETS.items()}
    result=[]
    with u.ScopedEditorTransaction('Oréa • choix de la voie'):
        for i,(name,(mesh,clip)) in enumerate(sources.items()):
            v=u.Vector(-13905,-560,6900.-i*250)
            label='Avatar_'+name
            a=q.unique(label) or q.act.spawn_actor_from_class(u.SkeletalMeshActor,v,u.Rotator())
            a.modify()
            a.set_actor_label(label)
            a.set_folder_path('Oréa/Voies')
            a.set_editor_property('tags',[u.Name(label)])
            a.set_actor_enable_collision(False)
            a.set_actor_hidden_in_game(True)
            c=a.skeletal_mesh_component
            c.modify()
            c.set_mobility(u.ComponentMobility.MOVABLE)
            if c.skeletal_mesh_asset!=mesh:c.set_editor_property('override_materials',[])
            c.set_skeletal_mesh_asset(mesh)
            c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
            clips=c.get_editor_property('animation_data')
            q.put(clips,anim_to_play=clip,saved_looping=True,saved_playing=True,saved_play_rate=1.)
            c.set_editor_property('animation_data',clips)
            c.set_cast_shadow(True)
            result.append((name,c.get_num_lo_ds(),clip.get_play_length()))
    return result
