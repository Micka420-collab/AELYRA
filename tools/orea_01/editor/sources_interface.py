"""Oréa • images sources de l'interface, prises dans le jeu : portraits des voies et vue de dessus.

Dans Unreal, L_Quai ouverte et hors jeu :
    import sources_interface;sources_interface.lancer()
Les captures arrivent dans Saved/Screenshots/portraits/. Elles montrent des personnages Epic :
elles restent sur le poste et n'entrent pas dans le dépôt public.
"""
import mesure_quai

SCENE=(-13905.,-560.,7806.)
VOIES=('Kwang','Yin','Voyageur')
# Carré cartographié, en mètres du jeu : centre et côté.
PLAN=(-143.,0.,102.4)
# Un diaphragme plus fermé que le jeu garde la matière des peaux claires.
EXPOSITION=-.9


def _camera(s,u,x,y,z,cap,regard,champ):
    cam=s.collection.camera
    cam.set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(yaw=cap,pitch=regard,roll=0),False,True)
    c=cam.get_component_by_class(u.CameraComponent)
    c.set_projection_mode(u.CameraProjectionMode.PERSPECTIVE)
    c.set_field_of_view(champ)
    s.pc.set_view_target_with_blend(cam,0.)


def _libre(s,u):
    """Chaque héros est rangé, le personnage joué aussi. Sans pluie ni brume devant l'objectif."""
    u.SystemLibrary.execute_console_command(s.world,'DisableAllScreenMessages')
    s.pawn.set_actor_hidden_in_game(True)
    s.galerie.actor=None
    for nom,a in s.objects.items():
        if nom.startswith('Averse_'):a.set_actor_hidden_in_game(True)
    brume=s.objects.get('Ciel_Brume')
    if brume:brume.get_component_by_class(u.ExponentialHeightFogComponent).set_visibility(False)
    for a in s.galerie.roles.values():a.set_actor_hidden_in_game(True)


def portrait(voie,angle):
    def faire(s,u):
        _libre(s,u)
        a=s.galerie.roles[voie]
        a.set_actor_location_and_rotation(u.Vector(*SCENE),u.Rotator(yaw=angle,pitch=0,roll=0),False,True)
        a.set_actor_hidden_in_game(False)
        c=a.skeletal_mesh_component
        c.play_animation(c.get_editor_property('animation_data').get_editor_property('anim_to_play'),True)
        c.set_play_rate(0.)
        c.set_position(.4,False)
        # Le hall sombre de la banque sert de fond, et ses lanternes éclairent le visage.
        t=c.get_socket_location('head')
        _camera(s,u,t.x,t.y+175.,t.z+1.,-90.,0.,26.)
        c=s.collection.camera.get_component_by_class(u.CameraComponent)
        reglage=c.get_editor_property('post_process_settings')
        reglage.set_editor_property('override_auto_exposure_bias',True)
        reglage.set_editor_property('auto_exposure_bias',EXPOSITION)
        c.set_editor_property('post_process_settings',reglage)
        c.set_editor_property('post_process_blend_weight',1.)
    return faire


def plan(hauteur,arbres):
    def faire(s,u):
        _libre(s,u)
        x,y,cote=PLAN
        for a in u.GameplayStatics.get_all_actors_of_class(s.world,u.Actor):
            if isinstance(a,(u.SkeletalMeshActor,u.Character)):a.set_actor_hidden_in_game(True)
        _camera(s,u,x*100,-y*100,hauteur,-90.,-90.,60.)
        c=s.collection.camera.get_component_by_class(u.CameraComponent)
        v=u.WidgetLayoutLibrary.get_viewport_size(s.world)
        c.set_projection_mode(u.CameraProjectionMode.ORTHOGRAPHIC)
        c.set_ortho_width(cote*100.*v.x/v.y)
    return faire


def parcours(plans=False):
    # La lumière est celle de l'écran des voies, à l'ouverture de la partie.
    pas=[('attendre',3.),('touche','Enter'),('attendre',1.),('touche','H'),('attendre',1.)]
    for voie in VOIES:
        for angle in (0,-28,28):
            pas+=[('faire',portrait(voie,angle)),('attendre',1.),('faire',portrait(voie,angle)),('attendre',.9),
                  ('capture',f'portrait-{voie.lower()}{angle:+d}')]
    for nom,h in (('plan-haut',12500.),('plan-bas',8260.)) if plans else ():
        pas+=[('faire',plan(h,True)),('attendre',2.5),('capture',nom)]
    return tuple(pas)


def lancer(plans=False):
    mesure_quai.lancer('portraits',parcours(plans))
