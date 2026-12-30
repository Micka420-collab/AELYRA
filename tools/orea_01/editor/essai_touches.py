"""Oréa • essai en jeu des touches 1, 2 et 3, puis d'un service local arrêté. Lancer depuis Unreal Editor hors PIE.

Trois façons d'appuyer : les noms d'un clavier QWERTY, ceux d'un clavier français, puis les vrais messages
de Windows envoyés à la fenêtre d'Unreal, que le moteur traduit selon le clavier branché.
Rien n'est enregistré. Rapport : Saved/Automation/Quai-Touches.json.
"""
import ctypes
import json
import os
from pathlib import Path
import time
import traceback
import unreal as u
import orea_play as game

QWERTY=('One','Two','Three')
FRANCAIS=('Ampersand','E_AccentAigu','Quote')
RANGEE=(0x31,0x32,0x33)     # codes Windows des touches 1, 2 et 3, clavier français compris


def windows(code,enfonce):
    """Une touche du clavier, telle que Windows l'annonce à la fenêtre principale de cet éditeur."""
    w=ctypes.WinDLL('user32',use_last_error=True)
    poignee,entier=ctypes.c_void_p,ctypes.c_ssize_t
    w.GetWindowThreadProcessId.argtypes=(poignee,ctypes.POINTER(ctypes.c_ulong))
    w.GetClassNameW.argtypes=(poignee,ctypes.c_wchar_p,ctypes.c_int)
    w.IsWindowVisible.argtypes=(poignee,)
    w.GetWindowRect.argtypes=(poignee,ctypes.POINTER(ctypes.c_long*4))
    w.PostMessageW.argtypes=(poignee,ctypes.c_uint,ctypes.c_size_t,entier)
    trouvees=[]
    @ctypes.WINFUNCTYPE(ctypes.c_bool,poignee,entier)
    def voir(h,_):
        p,nom,r=ctypes.c_ulong(),ctypes.create_unicode_buffer(64),(ctypes.c_long*4)()
        w.GetWindowThreadProcessId(h,ctypes.byref(p))
        w.GetClassNameW(h,nom,64)
        if p.value==os.getpid() and nom.value=='UnrealWindow' and w.IsWindowVisible(h):
            w.GetWindowRect(h,ctypes.byref(r))
            trouvees.append(((r[2]-r[0])*(r[3]-r[1]),h))
        return True
    w.EnumWindows.argtypes=(type(voir),entier)
    w.EnumWindows(voir,0)
    if not trouvees:raise RuntimeError('Fenêtre d’Unreal introuvable')
    marque=1|w.MapVirtualKeyW(code,0)<<16|(0 if enfonce else 0xC0000000)
    if not w.PostMessageW(max(trouvees)[1],0x100 if enfonce else 0x101,code,marque):
        raise ctypes.WinError(ctypes.get_last_error())


def etapes():
    """(action, valeur, contrôle à faire ensuite). La galerie s'ouvre sur la voie 1."""
    for nom,jeu in (('QWERTY',QWERTY),('clavier français',FRANCAIS),('Windows',RANGEE)):
        for i in (1,2,0):yield jeu[i],('voie',i,f'Voie {i+1} choisie • {nom}')
    yield 'Enter',('entree',None,'Entrée sur le quai')
    for nom,jeu in (('QWERTY',QWERTY),('clavier français',FRANCAIS),('Windows',RANGEE)):
        for i in (1,2,0):yield jeu[i],('arme',i,f'Arme {i+1} demandée • {nom}')
    yield None,('arret',None,'Service local arrêté pendant la partie')
    yield 'E',('butin',None,'Butin pris après l’arrêt, avec un nouveau service')


def run():
    sub=u.get_editor_subsystem
    level=sub(u.LevelEditorSubsystem)
    if level.is_in_play_in_editor() or sub(u.UnrealEditorSubsystem).get_editor_world().get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise RuntimeError('Ouvrir L_Quai hors jeu')
    result={'statut':'En cours','contrôles':[],'écarts':[],'touches_windows':{},
            'interface':None}
    path=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'Automation'/'Quai-Touches.json'
    path.parent.mkdir(exist_ok=True,parents=True)
    def report():path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    def controle(ok,label,vu=''):
        # On continue après un écart : une touche muette ne doit pas cacher les autres.
        (result['contrôles'] if ok else result['écarts']).append(label if ok else f'{label} • vu : {vu}')
    perf=u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings'))
    option='bThrottleCPUWhenNotForeground'
    previous=perf.get_editor_property(option)
    suite=list(etapes())
    state={'debut':time.monotonic(),'apres':None,'rang':0,'phase':'appui','images':0,'pire':0.}
    def appui(touche,enfonce):
        if touche is None:return
        if isinstance(touche,int):windows(touche,enfonce)
        else:
            s=game._session
            u.SystemLibrary.execute_console_command(s.world,f"Input.{'+' if enfonce else '-'}key {touche}",s.pc)
    def juger(s,genre,i,label):
        if genre=='voie':controle(s.galerie.opened and s.galerie.index==i,label,s.galerie.index)
        elif genre=='entree':
            controle(not s.galerie.opened and s.galerie.active,label,s.galerie.opened)
            result['interface']=type(s.ui).__name__
            result['vitesse_depart']=game.vitesse_depart(s.pawn)
        elif genre=='arme':
            attendu='Déjà équipée' if i==0 else 'À découvrir'
            controle(s.notice.startswith(attendu),label,s.notice)
        elif genre=='arret':
            state['pid']=s.game.pid
            s.game._lien.proc.kill()
            s.pawn.character_movement.stop_movement_immediately()
            s.pawn.set_actor_rotation(u.Rotator(yaw=180,pitch=0,roll=0),False)
            s.pawn.set_actor_location(u.Vector(-14423,-218,7919),False,True)
            s.pc.set_control_rotation(u.Rotator(yaw=180,pitch=0,roll=0))
            state['pire']=0.
            controle(True,label)
        elif genre=='butin':
            controle(s.game.data['prises']==['escale'] and s.game.data['sac']['or']==145,label,s.game.data['sac'])
            controle(s.game.pid!=state['pid'],'Nouveau service lancé',(state['pid'],s.game.pid))
            result['plus_longue_image_apres_arret_s']=round(state['pire'],3)
    def end():
        u.unregister_slate_post_tick_callback(handle)
        if previous:perf.set_editor_property(option,True)
        try:
            if level.is_in_play_in_editor():level.editor_request_end_play()
        finally:
            report()
            u.log(f"Oréa • touches • {result['statut']} • {len(result['contrôles'])} contrôles, {len(result['écarts'])} écarts")
    def tick(dt):
        now=time.monotonic()
        try:
            if now-state['debut']>90:raise TimeoutError('Temps dépassé')
            if game._failed:raise RuntimeError(game._failed)
            s=game._session
            if not level.is_in_play_in_editor() or not s or not s.pawn:
                if state['rang']:raise RuntimeError('Partie interrompue')
                return
            if state['apres'] is None:
                u.WidgetLibrary.set_focus_to_game_viewport()
                state['apres']=now+1.6
                return
            state['images']+=1
            state['pire']=max(state['pire'],dt)
            if now<state['apres'] or state['images']<3:return
            state['images']=0
            touche,(genre,i,label)=suite[state['rang']]
            if state['phase']=='appui':
                if genre=='arme':s.notice=''
                appui(touche,True)
                state.update(phase='relache',apres=now+.2)
            elif state['phase']=='relache':
                if isinstance(touche,int):
                    vues=[k for k in (*QWERTY,*FRANCAIS) if s.pc.is_input_key_down(s.keys[k])]
                    result['touches_windows'][str(i+1)]=vues
                appui(touche,False)
                state.update(phase='juge',apres=now+.35)
            else:
                juger(s,genre,i,label)
                state.update(phase='appui',rang=state['rang']+1,apres=now+(1.3 if genre in ('entree','arret') else .1))
                if state['rang']==len(suite):
                    result['statut']='Écarts' if result['écarts'] else 'Réussi'
                    end()
        except Exception:
            result['statut']='Échec'
            result['étape']=state['rang']
            result['motif']=traceback.format_exc()
            u.log_error(result['motif'])
            end()
    report()
    game.install()
    handle=u.register_slate_post_tick_callback(tick)
    try:
        if previous:perf.set_editor_property(option,False)
        level.editor_request_begin_play()
    except Exception:
        end()
        raise


if __name__=='__main__':run()
