"""Oréa • captures réelles et cadence du quai, toujours au même endroit et sous la même lumière.

Dans Unreal, L_Quai ouverte et hors jeu :
    import mesure_quai;mesure_quai.lancer('avant')
Le parcours joue seul, puis écrit Saved/Automation/Mesure-<nom>.json, les captures dans
Saved/Screenshots/<nom>/ et les relevés du moteur dans Saved/Profiling/CSV/<nom>-*.csv.

Hors d'Unreal, comparer deux séries de relevés :
    python mesure_quai.py DOSSIER_CSV avant apres
"""
import csv
import gzip
import json
import math
from pathlib import Path
import sys
import time

IMAGES=600
# Place, regard et temps identiques d'un relevé à l'autre.
RUE=(-146.6,.35,180,-7)
MIDI,NUIT=12.,0.
PARCOURS=(
    ('attendre',4.),('capture','01-voie-kwang'),('mesure','voie'),
    ('touche','Right'),('attendre',1.2),('capture','02-voie-yin'),
    ('touche','Right'),('attendre',1.2),('capture','03-voie-voyageur'),
    ('touche','Left'),('attendre',.4),('touche','Enter'),('attendre',1.),
    ('placer',*RUE),('temps',MIDI,0.),('attendre',4.),
    ('capture','04-rue-jour'),('mesure','rue-jour'),
    ('temps',MIDI,1.),('attendre',4.),('capture','05-rue-pluie'),('mesure','rue-pluie'),
    ('touche','H'),('attendre',1.),('capture','06-rue-sans-interface'),('mesure','rue-sans-interface'),
    ('touche','H'),('attendre',.5),
    ('touche','X'),('attendre',.35),('capture','07-technique-x'),('attendre',2.),
    ('placer',-140.42,5.25,-90,0),('attendre',1.2),('capture','08-garde'),
    ('touche','E'),('attendre',.6),('capture','09-dialogue'),
    ('touche','F'),('attendre',2.),('placer',*RUE),('attendre',1.6),('capture','10-piste'),
    ('placer',-144.23,2.18,180,0),('attendre',1.2),('capture','11-butin'),
    ('touche','E'),('attendre',.5),('capture','12-butin-pris'),
    ('placer',-139.05,11,0,0),('attendre',1.2),('capture','13-banque'),
    ('placer',-153.70,10.18,-90,0),('attendre',1.2),('capture','14-maison'),
    ('placer',*RUE),('attendre',1.2),
    ('touche','I'),('attendre',.6),('capture','15-inventaire'),('touche','I'),('attendre',.5),
    ('touche','C'),('attendre',1.),('capture','16-portrait'),('touche','C'),('attendre',.8),
    ('touche','O'),('attendre',1.4),('capture','17-reliques'),('touche','O'),('attendre',.8),
    ('temps',NUIT,0.),('attendre',4.),('capture','18-rue-nuit'),('mesure','rue-nuit'),
)

# Décor seul, sans interface ni personnage : x et y en mètres, hauteur en centimètres,
# cap, regard et champ en degrés. Mêmes cadres avant et après chaque embellissement.
VUES=(
    ('d01-allee-depuis-l-est',-121.5,.3,7990,180,-3,82),
    ('d02-allee-milieu',-150.,.3,7990,180,-3,82),
    ('d03-allee-depuis-l-ouest',-171.,.3,7990,0,-3,82),
    ('d04-place-de-la-banque',-139.05,-1.5,8080,-90,-7,82),
    ('d05-bord-du-quai',-139.,-3.,8020,90,-6,82),
    ('d06-ponton',-149.7,-7.5,8000,90,-12,82),
    ('d07-maison-braise',-153.7,4.6,7990,-90,4,82),
    ('d08-maison-brume',-165.2,3.6,7990,-90,4,82),
    ('d09-survol-de-l-allee',-117.,-2.,8560,180,-21,75),
    ('d10-survol-du-port',-143.,16.,9150,90,-30,75),
    ('d11-paves',-147.,.2,7960,180,-40,60),
    ('d12-feuillage',-150.,1.2,7970,195,34,70),
    ('d13-phare',-163.,-1.,8020,200,6,82),
    ('d14-etals',-145.2,-.4,8000,128,-10,75),
    ('d15-large',-126.,-8.,8020,120,-2,90),
    ('d16-jardin',-126.5,-1.5,8000,60,-8,82),
)


def decor(vues=VUES,meteo=((MIDI,0.),)):
    """Parcours photographique du quai pour les heures et les pluies demandées."""
    pas=[('attendre',3.),('touche','Enter'),('attendre',1.),('touche','H'),('attendre',.4),('sans-heros',)]
    for heure,pluie in meteo:
        pas+=[('temps',heure,pluie),('attendre',3.)]
        suffixe='' if len(meteo)==1 else f'-{heure:.0f}h'+('-pluie' if pluie else '')
        for nom,*v in vues:
            pas+=[('vue',*v),('attendre',1.7),('capture',nom+suffixe)]
    return tuple(pas)


def resume(durees):
    """Cadence d'une liste de durées d'image en millisecondes."""
    d=sorted(durees)
    n=len(d)
    if not n:return dict(images=0)
    rang=lambda q:round(d[min(n-1,max(0,math.ceil(n*q)-1))],2)
    moyenne=sum(d)/n
    return dict(images=n,images_par_seconde=round(1000./moyenne,2),moyenne_ms=round(moyenne,2),
                mediane_ms=rang(.5),p95_ms=rang(.95),p99_ms=rang(.99),max_ms=round(d[-1],2),
                plus_de_33_ms=sum(x>1000/30 for x in d))


def lire_csv(chemin):
    """Colonnes utiles d'un relevé du CSV Profiler d'Unreal, sans dépendance."""
    ouvrir=gzip.open if str(chemin).endswith('.gz') else open
    with ouvrir(chemin,'rt',encoding='utf-8',errors='replace',newline='') as f:
        lignes=list(csv.reader(f))
    if not lignes:return {}
    entete=lignes[0]
    colonnes={}
    for i,nom in enumerate(entete):
        if not nom or nom=='EVENTS':continue
        valeurs=[]
        for ligne in lignes[1:]:
            if i>=len(ligne) or ligne[0].startswith('['):continue
            try:valeurs.append(float(ligne[i]))
            except ValueError:pass
        if valeurs:colonnes[nom]=valeurs
    return colonnes


UTILES=('FrameTime','GameThreadTime','RenderThreadTime','RHIThreadTime','GPUTime')


def comparer(dossier,*series):
    dossier=Path(dossier)
    noms=sorted({f.name.split('.')[0][len(s)+1:] for s in series for f in dossier.glob(s+'-*.csv*')})
    for nom in noms:
        print('\n'+nom)
        for s in series:
            f=next(iter(sorted(dossier.glob(f'{s}-{nom}.csv*'))),None)
            if not f:continue
            c=lire_csv(f)
            print(f'  {s:<10}'+'   '.join(f"{k} {resume(c[k])['moyenne_ms']:6.2f} ms (p95 {resume(c[k])['p95_ms']:6.2f})"
                                          for k in UTILES if k in c))


def lancer(nom,parcours=PARCOURS,suite=None):
    import unreal as u
    import orea_play as jeu
    niveau=u.get_editor_subsystem(u.LevelEditorSubsystem)
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if niveau.is_in_play_in_editor() or monde.get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise RuntimeError('Ouvrir L_Quai hors jeu')
    if not nom or not nom.replace('-','').isalnum():raise ValueError('Nom de série invalide')
    saved=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
    captures=saved/'Screenshots'/nom
    captures.mkdir(parents=True,exist_ok=True)
    rapport=saved/'Automation'/('Mesure-'+nom+'.json')
    rapport.parent.mkdir(parents=True,exist_ok=True)
    r=dict(statut='En cours',serie=nom,captures=[],mesures={})
    ecrire=lambda:rapport.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    perf=u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings'))
    frein='bThrottleCPUWhenNotForeground'
    avant=perf.get_editor_property(frein)
    e=dict(debut=time.monotonic(),pas=0,suite=None,mesure=None,dernier=None,relache=None)

    def console(s,commande):
        u.SystemLibrary.execute_console_command(s.world,commande,s.pc)

    def finir(statut):
        u.unregister_slate_post_tick_callback(poignee)
        r['statut']=statut
        r['duree_s']=round(time.monotonic()-e['debut'],1)
        try:
            if avant:perf.set_editor_property(frein,True)
            if niveau.is_in_play_in_editor():niveau.editor_request_end_play()
        finally:
            ecrire()
            u.log('Oréa • mesure '+nom+' • '+statut)
        if suite:suite()

    def pas(dt):
        t=time.monotonic()
        try:
            if t-e['debut']>420:raise TimeoutError('Temps dépassé')
            if jeu._failed:raise RuntimeError(jeu._failed)
            s=jeu._session
            if not niveau.is_in_play_in_editor() or not s or not s.pawn:
                if e['pas']:raise RuntimeError('Partie interrompue')
                return
            m=e['mesure']
            if m is not None:
                h=time.perf_counter()
                if e['dernier'] is not None:m['d'].append((h-e['dernier'])*1000.)
                e['dernier']=h
                if len(m['d'])<IMAGES:return
                r['mesures'][m['nom']]=resume(m['d'])
                e['mesure']=e['dernier']=None
                e['suite']=t+1.2
                ecrire()
                return
            if e['relache']:
                console(s,'Input.-key '+e['relache'])
                e['relache']=None
                e['suite']=max(e['suite'],t+.12)
                return
            if e['suite'] is not None and t<e['suite']:return
            if e['pas']>=len(parcours):
                v=u.WidgetLayoutLibrary.get_viewport_size(s.world)
                r['vue']=[round(v.x),round(v.y)]
                r['echelle_umg']=round(u.WidgetLayoutLibrary.get_viewport_scale(s.world),3)
                return finir('Terminé')
            op,*a=parcours[e['pas']]
            e['pas']+=1
            e['suite']=t+.08
            if op=='attendre':e['suite']=t+a[0]
            elif op=='touche':
                console(s,'Input.+key '+a[0])
                e['relache']=a[0]
                e['suite']=t+.1
            elif op=='placer':
                x,y,cap,regard=a
                p=s.pawn
                p.character_movement.stop_movement_immediately()
                p.set_actor_rotation(u.Rotator(yaw=cap,pitch=0,roll=0),False)
                p.set_actor_location(u.Vector(x*100,-y*100,7919),False,True)
                s.pc.set_control_rotation(u.Rotator(yaw=cap,pitch=regard,roll=0))
            elif op=='vue':
                x,y,z,cap,regard,champ=a
                cam=s.collection.camera
                cam.set_actor_location_and_rotation(u.Vector(x*100,-y*100,z),u.Rotator(yaw=cap,pitch=regard,roll=0),False,True)
                cam.get_component_by_class(u.CameraComponent).set_field_of_view(champ)
                s.pc.set_view_target_with_blend(cam,0.)
            elif op=='faire':a[0](s,u)
            elif op=='sans-heros':
                for acteur in (s.pawn,s.galerie.actor):
                    if acteur:acteur.set_actor_hidden_in_game(True)
            elif op=='temps':
                c=s.ciel
                c.clock.transition=None
                c.clock.hour,c.clock.weather,c.clock.hold,c.clock.fast=a[0],0.,900.,False
                c.target,c.front=a[1],0.
            elif op=='capture':
                f=captures/(a[0]+'.png')
                f.unlink(missing_ok=True)
                console(s,'Shot showui filename="'+f.as_posix()+'" -nosuffix')
                r['captures'].append(f.name)
                e['suite']=t+.6
            elif op=='mesure':
                console(s,'csvprofile startfile='+nom+'-'+a[0]+'.csv')
                console(s,'csvprofile frames='+str(IMAGES))
                e['mesure']=dict(nom=a[0],d=[])
            else:raise ValueError(op)
        except Exception:
            import traceback
            r['motif']=traceback.format_exc()
            u.log_error(r['motif'])
            finir('Échec')

    ecrire()
    jeu.install()
    poignee=u.register_slate_post_tick_callback(pas)
    try:
        if avant:perf.set_editor_property(frein,False)
        niveau.editor_request_begin_play()
    except Exception:
        finir('Échec')
        raise


if __name__=='__main__':
    comparer(*sys.argv[1:])
