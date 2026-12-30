"""Oréa • Trois boucles originales sur les squelettes du projet.

La première pose de repos existante fixe la hauteur des pieds et la prise.
Les courbes articulaires sont calculées en espace composant puis converties
dans les axes locaux des os. Aucune modification du clip source.
"""
import math
import unreal as u
from math import sin, cos, tau, pi

BASE='/Game/Orea/Gestes'
SOURCE='/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'
ROLES={'Guet':('Ressac','GuetDuRessac',234),'Sondeur':('Brisequille','PoidsDeSonde',198),
       'Sylve':('Nymphe','EcouteDuCalice',216)}
EX=u.AnimPoseExtensions
lib=u.EditorAssetLibrary
FPS=30
PISTES=['root','pelvis',*('spine_0'+str(i) for i in range(1,6)),'neck_01','neck_02','head']
PISTES+=[os+'_'+c for c in ('l','r') for os in ('clavicle','upperarm','lowerarm','hand','thigh','calf','foot','ball')]

def log(*a):u.log('Oréa • '+' '.join(str(v) for v in a))

def bosse(t,debut,sommet,tenue,fin):
    if not debut<t<fin:return 0.
    if sommet<=t<=tenue:return 1.
    x=(t-debut)/(sommet-debut) if t<sommet else (fin-t)/(fin-tenue)
    return x*x*x*(10.+x*(-15.+6.*x))

def courbes(role,t):
    # Degrés de lacet, inclinaison vers le sol et inclinaison latérale.
    p=tau*t
    souffle=sin(p*2.-.51)
    appui=sin(p)
    if role=='Guet':
        rue=bosse(t,.06,.18,.31,.46)
        eau=bosse(t,.53,.632,.728,.89)
        rondache=bosse(t,.12,.246,.285,.467)
        vue=15.*rue-12.*eau
        return {'head':(vue,1.9*eau-.65*souffle,.9*appui),
                'spine_04':(vue*.22,.91*souffle,.64*appui),
                'lowerarm_l':(0.,6.*rondache,1.4*appui),
                'hand_r':(1.7*appui,-1.7*souffle,-3.*eau),
                'upperarm_r':(-.9*appui,.9*souffle,1.45*rue)}
    if role=='Sylve':
        ecoute=bosse(t,.075,.29,.45,.69)
        calice=bosse(t,.019,.218,.476,.72)
        haut=bosse(t,.70,.85,.872,.994)
        return {'head':(-10.*ecoute+7.*haut,8.2*ecoute-5.8*haut,4.7*ecoute-2.*haut),
                'spine_04':(-2.2*calice,.96*souffle+1.6*ecoute,.84*appui),
                'upperarm_r':(0.,4.7*calice+.62*souffle,-2.5*calice),
                'lowerarm_r':(0.,12.*calice,2.4*calice),
                'hand_r':(6.*calice,-4.*calice,2.*sin(p*2)),
                'upperarm_l':(0.,-.7*souffle,2.9*haut)}
    if role!='Sondeur':raise KeyError(role)
    mesure=bosse(t,.115,.237,.375,.569)
    prise=bosse(t,.42,.523,.577,.789)
    effort=bosse(t,.46,.567,.65,.812)
    return {'head':(-7.3*mesure+4.*prise,6.*mesure-2.9*effort+.85*souffle,1.65*appui),
            'spine_04':(-3.*prise,1.38*souffle+1.7*mesure,2.1*effort),
            'upperarm_r':(-2.1*prise,2.8*prise,1.38*effort),
            'lowerarm_r':(0.,8.5*effort,2.6*effort),
            'hand_r':(-4.6*effort,2.7*effort,-2.8*prise),
            'upperarm_l':(0.,-1.6*appui,-2.1*effort)}

def construire(role):
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():raise RuntimeError('Quitter la simulation')
    avatar,nom,n=ROLES[role]
    mesh=u.load_asset('/Game/Orea/Acteurs/SK_'+avatar+'/SK_'+avatar)
    source=u.load_asset(SOURCE)
    if not source or not mesh:raise ValueError(avatar)
    squelette=mesh.get_editor_property('skeleton')
    origine=source.get_anim_pose_at_time(0.,u.AnimPoseEvaluationOptions())
    names=set(map(str,EX.get_bone_names(origine)))
    if not set(PISTES)<=names:raise ValueError(str(set(PISTES)-names))
    cle='A_'+nom
    chemin=BASE+'/'+cle
    if lib.does_asset_exist(chemin):
        seq=u.load_asset(chemin)
        if not isinstance(seq,u.AnimSequence) or seq.get_editor_property('skeleton')!=squelette:
            raise RuntimeError('Collision de nom '+cle)
    else:
        f=u.AnimSequenceFactory()
        f.set_editor_property('target_skeleton',squelette)
        f.set_editor_property('preview_skeletal_mesh',mesh)
        seq=u.AssetToolsHelpers.get_asset_tools().create_asset(cle,BASE,u.AnimSequence,f)
    if not seq:raise ValueError(cle)
    controle=seq.controller
    modele=seq.data_model_interface
    angles=[courbes(role,i/n) for i in range(n)]
    angles.append(angles[0])
    seq.modify()
    controle.open_bracket('Oréa • '+cle,False)
    try:
        controle.set_frame_rate(u.FrameRate(numerator=FPS,denominator=1),False)
        controle.set_number_of_frames(u.FrameNumber(value=n),False)
        if modele.get_number_of_keys()!=n+1:raise RuntimeError(str(modele.get_number_of_keys()))
        log('images',cle,modele.get_number_of_keys(),modele.get_frame_rate())
        for os in PISTES:
            local=EX.get_bone_pose(origine,os,u.AnimPoseSpaces.LOCAL)
            q=EX.get_bone_pose(origine,os,u.AnimPoseSpaces.WORLD).rotation
            changes=[]
            if os in angles[0]:
                for courbe in angles:
                    yaw,roll,pitch=courbe[os]
                    variation=u.Rotator(yaw=yaw,pitch=pitch,roll=roll).quaternion()
                    changes.append((local.rotation*q.inversed()*variation*q).normalized())
            else:changes=[local.rotation]*(n+1)
            if not modele.is_valid_bone_track_name(os):
                if not controle.add_bone_curve(os,False):raise ValueError('Piste '+os)
            if not controle.set_bone_track_keys(os,[local.translation]*(n+1),changes,[local.scale3d]*(n+1),False):
                raise ValueError('Clés '+os)
    finally:
        controle.close_bracket(False)
    if not lib.save_loaded_asset(seq,False):raise RuntimeError(cle)
    if abs(seq.get_play_length()-n/FPS)>.001:raise RuntimeError('Durée '+cle)
    log('animation',seq.get_name(),seq.get_play_length(),modele.get_num_bone_tracks())
    return seq

def controle_boucle(seq):
    def point(t,os):
        p=seq.get_anim_pose_at_time(seq.get_play_length()*t,u.AnimPoseEvaluationOptions())
        return EX.get_bone_pose(p,os,u.AnimPoseSpaces.WORLD)
    for os in ('foot_l','foot_r','head','hand_l','hand_r'):
        positions=[point(i/30.,os) for i in range(31)]
        a,b=positions[0],positions[-1]
        drift=(b.translation-a.translation).length()
        diff=(b.rotation*a.rotation.inversed()).rotator()
        ampleur=max((f.translation-a.translation).length() for f in positions)
        if drift>.02 or max(abs(x) for x in (diff.pitch,diff.roll,diff.yaw))>.05:raise ValueError('Raccord de boucle '+os)
        if os.startswith('foot') and ampleur>.02:raise ValueError('Glissement de pied '+os)
        log('mouvement',seq.get_name(),os,round(ampleur,2),'cm','jointure',round(drift,4))
