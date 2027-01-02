"""Oréa • distribution du quai : qui reste, qui sort de la carte, et l'apparence de chacun.

Dans Unreal, L_Quai ouverte et hors jeu :
    import personnages
    personnages.portraits('personnages')   # une capture en pied de chacun, en jeu
    personnages.distribuer()               # réserve, retrait, voix de Lampyrelle, arme en main, apparences
    personnages.remettre()                 # repose dans la carte les acteurs mis en réserve

Les captures arrivent dans Saved/Screenshots/<série>/. Elles montrent des personnages Epic :
elles restent sur le poste et n'entrent pas dans le dépôt public. La réserve ne contient que
des réglages d'acteurs et des chemins d'assets, jamais un maillage ni une texture.
"""
import math
import re
from pathlib import Path
import mesure_quai

VOIES=('Avatar_Kwang','Avatar_Yin','Avatar_Voyageur')
POSTES=('Veille_Lame','Veille_Courant','Veille_Phare','Veille_Sylve','Veille_Guet','Veille_Sondeur')
RIVAUX=('Duel_01','Duel_02','Duel_03')
PASSANTS=('Vie_Maelys','Vie_Sentinelle','Vie_Sylvarque','Vie_MecheCendres','Vie_Veilleur',
          'Intendante','Artisan_Herboriste','Artisan_Boulanger')
ANIMAUX=('Vie_Renard','Vie_Goeland','Vie_Papillon')


def acteur(monde,u,nom):
    trouves=[a for a in u.GameplayStatics.get_all_actors_of_class(monde,u.Actor) if a.get_actor_label()==nom]
    return trouves[0] if len(trouves)==1 else None


def cadrer(nom,biais=0.,recul=400.,serre=1.):
    """Caméra face au personnage. La boîte du maillage fixe la hauteur et le champ."""
    def faire(s,u):
        a=acteur(s.world,u,nom)
        if not a:raise RuntimeError('Personnage absent • '+nom)
        c=a.mesh if isinstance(a,u.Character) else a.skeletal_mesh_component
        centre,boite,_=u.SystemLibrary.get_component_bounds(c)
        haut=max(boite.z,.55*max(boite.x,boite.y))*1.14*serre
        d=max(90.,min(recul,3.6*haut))
        # Un maillage regarde vers +Y ; le personnage qui le porte regarde vers +X.
        face=a.get_actor_rotation().yaw+(0. if isinstance(a,u.Character) else 90.)+biais
        r=math.radians(face)
        v=u.WidgetLayoutLibrary.get_viewport_size(s.world)
        cam=s.collection.camera
        cam.set_actor_location_and_rotation(
            u.Vector(centre.x+d*math.cos(r),centre.y+d*math.sin(r),centre.z+.12*boite.z),
            u.Rotator(yaw=face+180.,pitch=-math.degrees(math.atan2(.12*boite.z,d)),roll=0),False,True)
        champ=2*math.degrees(math.atan(haut/d*v.x/max(1.,v.y)))
        cam.get_component_by_class(u.CameraComponent).set_field_of_view(min(110.,champ))
        s.pc.set_view_target_with_blend(cam,0.)
    return faire


def portraits(serie='personnages',noms=POSTES+RIVAUX+PASSANTS+ANIMAUX,biais=0.,recul=400.,suite=None):
    pas=[('attendre',3.),('touche','Enter'),('attendre',1.),('touche','H'),('attendre',.4),('sans-heros',),
         ('temps',mesure_quai.MIDI,0.),('attendre',2.5)]
    for nom in noms:
        pas+=[('faire',cadrer(nom,biais,recul)),('attendre',1.7),('faire',cadrer(nom,biais,recul)),('attendre',.5),('capture',nom)]
    mesure_quai.lancer(serie,tuple(pas),suite)


KWANG='/Game/ParagonKwang/Characters/Heroes/Kwang/'
YIN='/Game/ParagonYin/Characters/Heroes/Yin/'
MODELES={
    'kwang-rosewood':(KWANG+'Meshes/KwangRosewood',KWANG+'Animations/Idle'),
    'kwang-gdc':(KWANG+'Meshes/Kwang_GDC',KWANG+'Animations/Idle'),
    'kwang-sunrise':(KWANG+'Meshes/KwangSunrise',KWANG+'Animations/Idle'),
    'kwang-albino':(KWANG+'Meshes/KwangAlbino',KWANG+'Animations/Idle'),
    'kwang-manbun':(KWANG+'Skins/Tier2/Kwang_Manban/Meshes/KwangManbun',KWANG+'Animations/Idle'),
    'kwang-frostwalker':(KWANG+'Skins/Tier2/Kwang_Manbun_Zombie/Meshes/KwangFrostwalker',KWANG+'Animations/Idle'),
    'yin':(YIN+'Meshes/Yin',YIN+'Animations/Idle_Combat'),
    'yin-windgauntlet':(YIN+'Skins/WindGauntlet/Meshes/Yin_WindGauntlet',YIN+'Animations/Idle_Combat'),
    'yin-cryptgoddess':(YIN+'Skins/CryptGoddess/Meshes/Yin_CryptGoddess',YIN+'Animations/Idle_Combat'),
}


def essayer(cle,nom='Avatar_Voyageur'):
    """Pose un modèle déjà importé sur la doublure, dans la partie en cours seulement."""
    def faire(s,u):
        maille,clip=(u.load_asset(p) for p in MODELES[cle])
        if not maille or not clip or maille.get_editor_property('skeleton')!=clip.get_editor_property('skeleton'):
            raise RuntimeError('Modèle ou animation incompatible • '+cle)
        for a in s.galerie.roles.values():a.set_actor_hidden_in_game(True)
        a=s.objects[nom]
        c=a.skeletal_mesh_component
        c.set_editor_property('override_materials',[])
        c.set_skeletal_mesh_asset(maille)
        c.play_animation(clip,True)
        c.set_play_rate(0.)
        c.set_position(.4,False)
        a.set_actor_location_and_rotation(u.Vector(-13905.,-560.,7806.),u.Rotator(),False,True)
        a.set_actor_hidden_in_game(False)
    return faire


def essayage(serie='modeles',cles=tuple(MODELES)):
    pas=[('attendre',3.),('touche','Enter'),('attendre',1.),('touche','H'),('attendre',.4),('sans-heros',),
         ('temps',mesure_quai.MIDI,0.),('attendre',2.5)]
    for cle in cles:
        pas+=[('faire',essayer(cle)),('attendre',.8),('faire',cadrer('Avatar_Voyageur',0.,330.,.92)),('attendre',1.6),('capture',cle)]
    mesure_quai.lancer(serie,tuple(pas))


# ---------------------------------------------------------------------------------------------
# Distribution. Un rôle de l'histoire peut rester sans que son modèle provisoire soit montré.
# ---------------------------------------------------------------------------------------------
RESERVE=Path(__file__).resolve().parent/'reserve'/'Quai-personnages.t3d'
RETIRES={
    'Veille_Phare':'Lampyrelle, gardienne du feu',
    'Veille_Sylve':'Racinore des Hauts-Fonds',
    'Veille_Guet':'Digueval, veilleur des écluses',
    'Veille_Sondeur':'Toisefond, sondeur de la rade',
    'Vie_Maelys':'Relisène',
    'Vie_Sentinelle':'Sentinelle',
    'Vie_Veilleur':'Veilleur',
    'Intendante':'Intendante de la banque',
    'Artisan_Herboriste':'Herboriste',
    'Artisan_Boulanger':'Boulanger',
    'Vie_Sylvarque':'Cerf vert',
    'Vie_Renard':'Renard',
    'Vie_MecheCendres':'Loup Mèche-Cendres',
    'Vie_Papillon':'Papillon',
}
# Volumes de collision et lumières qui n'existaient que pour les postes retirés.
ANNEXES=('Emprise_Guet','Emprise_Sylve','Emprise_Sondeur','Emprise_Phare',
         'Renvoi_Sylve','Renvoi_Guet','Renvoi_Sondeur')
VOIX='Veille_Phare'
ARME='Avatar_Arme'
TEINTES='/Game/Orea/Mat/Distribution'
# Seuillan partage le modèle du Voyageur. Soies grenat, acier bruni et cheveux gris : un garde plus âgé.
_ACIER=(.255,.158,.092)
_ACIER_SOMBRE=(.205,.126,.074)
_SOIES={'SilkA':(.335,.024,.016),'SilkB':(.165,.030,.021)}
KAEL={
    'M_Kwang_Torso_':{'SOFT_METAL_COLOR':_ACIER,'sdvgfzdfSOFT_METAL_COLOR':_ACIER_SOMBRE},
    'M_Kwang_LowerBody':{'SOFT_METAL_COLOR':_ACIER,'LowerCloth':(1.05,.66,.55)},
    'M_Kwang_WaistArms':{'SOFT_METAL_COLOR':_ACIER,'sadfasdfasfsds':_ACIER_SOMBRE,'ArmCloth':(1.05,.66,.55),
                         'GEMS':(.31,.085,.012),'GEMP':(1.,.30,.02)},
    'M_Kwang_Torso_Silk':_SOIES,'M_Kwang_LowerBody_Silk':_SOIES,'M_Kwang_WaistArms_Silk':_SOIES,
    'M_Kwang_Fur':{'RootColor':(.050,.038,.032),'TipColor':(.115,.066,.042)},
    'M_Kwang_Hair':{'RootColor':(.150,.150,.158),'TipColor':(.400,.400,.418)},
}


def _carte():
    """La carte du quai, hors jeu, et ses acteurs rangés par nom."""
    import unreal as u
    from rive import q
    monde=q.ensure()
    par_nom={}
    for a in q.act.get_all_level_actors():par_nom.setdefault(a.get_actor_label(),[]).append(a)
    return u,q,monde,par_nom


def _seul(par_nom,nom):
    trouves=par_nom.get(nom,[])
    if len(trouves)>1:raise RuntimeError('Nom en double sur la carte • '+nom)
    return trouves[0] if trouves else None


def etiquettes(chemin=RESERVE):
    """Noms des acteurs présents dans un fichier de réserve."""
    brut=Path(chemin).read_bytes()
    texte=brut.decode('utf-16' if brut[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig')
    return sorted(re.findall(r'^\s*ActorLabel="([^"]+)"',texte,re.M))


def reserver(chemin=RESERVE):
    """Copie les acteurs à retirer dans un fichier texte, et vérifie que chacun s'y trouve."""
    u,q,monde,par_nom=_carte()
    noms=(*RETIRES,*ANNEXES)
    acteurs=[_seul(par_nom,n) for n in noms]
    manquants=[n for n,a in zip(noms,acteurs) if a is None or isinstance(a,u.TargetPoint)]
    if manquants:raise RuntimeError('Réserve impossible, déjà absents • '+', '.join(manquants))
    chemin=Path(chemin)
    chemin.parent.mkdir(parents=True,exist_ok=True)
    avant=q.act.get_selected_level_actors()
    q.act.set_selected_level_actors(acteurs)
    try:
        tache=q.put(u.AssetExportTask(),object=monde,selected=True,filename=str(chemin),exporter=u.new_object(u.LevelExporterT3D),
                    automated=True,prompt=False,replace_identical=True)
        if not u.Exporter.run_asset_export_task(tache):raise RuntimeError('Export refusé • '+str(list(tache.errors)))
    finally:
        q.act.set_selected_level_actors(avant)
    # Unreal écrit en UTF-16 dès qu'un nom porte un accent ; en UTF-8, le dépôt montre les différences.
    chemin.write_text(chemin.read_bytes().decode('utf-16' if chemin.read_bytes()[:2]==b'\xff\xfe' else 'utf-8-sig').replace('\r\n','\n'),
                      encoding='utf-8-sig',newline='\n')
    if etiquettes(chemin)!=sorted(noms):raise RuntimeError('Réserve incomplète • '+str(etiquettes(chemin)))
    return len(noms)


def retirer(chemin=RESERVE):
    """Sort de la carte les acteurs déjà copiés dans la réserve. Les assets restent dans le projet."""
    u,q,monde,par_nom=_carte()
    noms=(*RETIRES,*ANNEXES)
    if etiquettes(chemin)!=sorted(noms):raise RuntimeError('Réserve absente ou incomplète')
    acteurs=[a for a in (_seul(par_nom,n) for n in noms) if a and not isinstance(a,u.TargetPoint)]
    with u.ScopedEditorTransaction('Oréa • Retirer les personnages provisoires'):
        for a in acteurs:
            if not q.act.destroy_actor(a):raise RuntimeError('Acteur retenu • '+a.get_actor_label())
    return len(acteurs)


def remettre(chemin=RESERVE):
    """Repose les acteurs de la réserve. La voix sans corps de Lampyrelle s'efface devant son personnage."""
    u,q,monde,par_nom=_carte()
    presents=[n for n in (*RETIRES,*ANNEXES) if (a:=_seul(par_nom,n)) and not isinstance(a,u.TargetPoint)]
    if presents:raise RuntimeError('Déjà sur la carte • '+', '.join(presents))
    voix=_seul(par_nom,VOIX)
    if voix:q.act.destroy_actor(voix)
    # Unreal 5.9 lit ce chemin sans guillemets : il les garde dans le nom et refuse alors le format.
    if ' ' in str(chemin):raise RuntimeError('Copier la réserve dans un dossier sans espace • '+str(chemin))
    u.SystemLibrary.execute_console_command(monde,'MAP IMPORTADD FILE='+str(chemin))
    u,q,monde,par_nom=_carte()
    absents=[n for n in (*RETIRES,*ANNEXES) if not _seul(par_nom,n)]
    if absents:raise RuntimeError('Remise en place incomplète • '+', '.join(absents))
    return len(RETIRES)+len(ANNEXES)


def voix():
    """Lampyrelle répond depuis la fenêtre du phare : un repère invisible garde son poste et sa quête."""
    u,q,monde,par_nom=_carte()
    a=_seul(par_nom,VOIX)
    if a and not isinstance(a,u.TargetPoint):raise RuntimeError('Le personnage est encore sur la carte')
    lieu=u.Vector(-16935.,-295.,7809.)
    a=a or q.act.spawn_actor_from_class(u.TargetPoint,lieu,u.Rotator(yaw=-82.,pitch=0.,roll=0.))
    a.modify()
    a.set_actor_label(VOIX)
    a.set_folder_path('Oréa/Voix')
    a.set_editor_property('tags',[u.Name(VOIX)])
    a.set_actor_enable_collision(False)
    a.set_actor_location_and_rotation(lieu,u.Rotator(yaw=-82.,pitch=0.,roll=0.),False,True)
    return VOIX


def arme():
    """Porte-arme du Voyageur, caché sur la carte. Le jeu l'attache à sa main droite."""
    u,q,monde,par_nom=_carte()
    lieu=u.Vector(-13905.,-560.,6400.)
    a=_seul(par_nom,ARME) or q.act.spawn_actor_from_class(u.StaticMeshActor,lieu,u.Rotator())
    a.modify()
    a.set_actor_label(ARME)
    a.set_folder_path('Oréa/Voies')
    a.set_editor_property('tags',[u.Name(ARME)])
    a.set_actor_hidden_in_game(True)
    c=a.static_mesh_component
    c.modify()
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(u.load_asset('/Game/Orea/Reliques/LameAube/LameAube'))
    c.set_collision_profile_name('NoCollision')
    c.set_cast_shadow(True)
    a.set_actor_enable_collision(False)
    a.set_actor_location_and_rotation(lieu,u.Rotator(),False,True)
    return ARME


def teindre():
    """Instances de matière de Seuillan : seules des couleurs changent, sans texture ni shader de plus."""
    import unreal as u
    from rive import q
    q.ensure()
    base='/Game/ParagonKwang/Characters/Heroes/Kwang/Materials/'
    faites={}
    for origine,couleurs in KAEL.items():
        mere=u.load_asset(base+origine)
        connus={str(p) for p in q.ed.get_vector_parameter_names(mere)}
        if not set(couleurs)<=connus:raise RuntimeError(origine+' • '+str(sorted(set(couleurs)-connus)))
        nom='MI_Kael_'+origine.removeprefix('M_Kwang_').strip('_')
        chemin=TEINTES+'/'+nom
        mi=u.load_asset(chemin) if q.lib.does_asset_exist(chemin) else None
        mi=mi or q.tools.create_asset(nom,TEINTES,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        mi.modify()
        q.ed.set_material_instance_parent(mi,mere)
        for p,v in couleurs.items():
            q.ed.set_material_instance_vector_parameter_value(mi,p,u.LinearColor(*v,1.))
        q.ed.update_material_instance(mi)
        q.save(mi)
        faites[origine]=mi
    return faites


def habiller():
    """Les trois voies prennent l'apparence de l'image de référence, Seuillan et Perluise une tenue à eux."""
    import avatars
    import rive
    voies=avatars.setup()
    rive.gardes()
    u,q,monde,par_nom=_carte()
    teintes=teindre()
    kael=_seul(par_nom,'Veille_Lame').skeletal_mesh_component
    kael.modify()
    poses=0
    cases=kael.skeletal_mesh_asset.get_editor_property('materials')
    for i,case in enumerate(cases):
        mi=teintes.get(case.get_editor_property('material_interface').get_name())
        if mi:
            kael.set_material(i,mi)
            poses+=1
    if poses<len(KAEL):raise RuntimeError('Teintes de Seuillan posées • '+str(poses))
    return [v[0] for v in voies],poses


def enregistrer():
    u,q,monde,par_nom=_carte()
    if not q.lev.save_current_level():raise RuntimeError('Carte non enregistrée')
    return monde.get_path_name()


def distribuer(sauver=True):
    """Tout le lot. Relancer la fonction laisse la carte dans le même état."""
    u,q,monde,par_nom=_carte()
    compte={}
    if any((a:=_seul(par_nom,n)) and not isinstance(a,u.TargetPoint) for n in RETIRES):
        compte['reserve']=reserver()
        compte['retires']=retirer()
    compte['voix']=voix()
    compte['arme']=arme()
    compte['tenues']=habiller()
    if sauver:compte['carte']=enregistrer()
    return compte
