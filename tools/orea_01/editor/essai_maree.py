"""Oréa • parcours automatique de la carte ouverte. Lancer depuis Unreal Editor hors PIE."""
import json
from pathlib import Path
import time, traceback
import unreal as u
import orea_play as game

def run():
    sub=u.get_editor_subsystem
    editor=sub(u.UnrealEditorSubsystem)
    level=sub(u.LevelEditorSubsystem)
    if level.is_in_play_in_editor() or editor.get_editor_world().get_path_name()!='/Game/Orea/L_Quai.L_Quai':
        raise RuntimeError('Ouvrir L_Quai hors jeu')
    result={'statut':'En cours','contrôles':[]}
    path=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'Automation'/'Quai-Maree.json'
    path.parent.mkdir(exist_ok=True,parents=True)
    def report():
        path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    def require(ok,label):
        if not ok:raise RuntimeError('Échec • '+label)
        result['contrôles'].append(label)
    state={'start':time.monotonic(),'next':None,'step':0}
    def end():
        u.unregister_slate_post_tick_callback(handle)
        if previous:perf.set_editor_property(option,True)
        try:
            if level.is_in_play_in_editor():level.editor_request_end_play()
        finally:
            report()
            u.log('Oréa • '+result['statut']+' • '+str(len(result['contrôles']))+' contrôles')
    perf=u.get_default_object(u.load_class(None,'/Script/UnrealEd.EditorPerformanceSettings'))
    option='bThrottleCPUWhenNotForeground'
    previous=perf.get_editor_property(option)
    ops=[(-144.23,2.18,180,0),'initial','+E','-E',(-159.12,2.63,84,-35),'tonneau','+E','-E','+E','-E','indice',
         (-165.85,3.8,180,-9),'+E','-E','sceau',(-167.70,2.9,180,-3),'+E','-E','phare',
         (-153.70,10.18,-90,0),'+E','-E','+E','-E',1.25,'maison',(-153.7,12.55,-90,0),
         '+M','-M','atelier','+M','-M',(-139.05,11,0,0),'+E','-E','banque','+F','-F','sac','fin']
    def tick(dt):
        now=time.monotonic()
        try:
            if now-state['start']>100:raise TimeoutError('Temps dépassé')
            if game._failed:raise RuntimeError(game._failed)
            s=game._session
            if not level.is_in_play_in_editor() or not s or not s.pawn:
                if state['step']:raise RuntimeError('Partie interrompue')
                return
            if state['next'] is None:
                state['next']=now+1.6
                return
            state['images']=state.get('images',0)+1
            if now<state['next'] or state['images']<3:return
            state['images']=0
            op=ops[state['step']]
            state['step']+=1
            state['next']=now+.31
            p,pc=s.pawn,s.pc
            data=s.game.data
            if isinstance(op,tuple):
                x,y,yaw,pitch=op
                p.character_movement.stop_movement_immediately()
                p.set_actor_rotation(u.Rotator(yaw=yaw,pitch=0,roll=0),False)
                p.set_actor_location(u.Vector(x*100,-y*100,7919),False,True)
                pc.set_control_rotation(u.Rotator(yaw=yaw,pitch=pitch,roll=0))
                state['next']=now+1.25
            elif isinstance(op,float):state['next']=now+op
            elif op[0] in ('+','-'):u.SystemLibrary.execute_console_command(s.world,'Input.'+op[0]+'key '+op[1:],pc)
            elif op=='initial':
                require(s.current==('loot','escale'),'Cœur du quai à portée')
                require(s.game.path is None and data['sac']['or']==35 and not data['prises'],'Session neuve en mémoire')
                require(s.ui and len(s.guet.pnj)==4 and len(s.guet.rythmes)==4,'Interface et quatre postes actifs')
                require(len(s.ciel.paving)==4,'Trois pierres et surface de l’eau')
                for key in ('MaisonBraise','MaisonSauge','MaisonBrume'):
                    comp=s.objects['Maison_'+key].static_mesh_component
                    slots=comp.static_mesh.get_editor_property('static_materials')
                    fire=[comp.get_material(i) for i,slot in enumerate(slots)
                          if str(slot.get_editor_property('material_slot_name')).removeprefix('M_') in ('flame','ember')]
                    require(fire and all(m and m.get_name()=='M_BraiseNanite' and
                            m.get_editor_property('blend_mode')==u.BlendMode.BLEND_MASKED for m in fire),
                            'Foyer masqué • '+key)
            elif op=='tonneau':
                require(s.current==('indice','Cerclage') and data['sac']['or']==145,'Indice prioritaire devant le fût')
                v=s.objects['Indice_Cerclage'].get_actor_location()
                for z,nom in [(38.,'Marchandise_5_1'),(101.,'Maree_Seau')]:
                    hit=u.SystemLibrary.line_trace_single_by_profile(s.world,u.Vector(v.x,v.y-180.,v.z+z),
                        u.Vector(v.x,v.y,v.z+z),'Pawn',False,[p],u.DrawDebugTrace.NONE,True)
                    require(hit and hit.to_tuple()[9].get_actor_label()==nom,'Contact '+nom)
            elif op=='indice':
                require(s.guet.piste and s.guet.cible()[0]=='Sceau du guet','Piste du sceau')
                require(data['prises']==['escale'] and data['sac']['or']==145,'Examen répété sans gain')
            elif op=='sceau':
                require(data['sac']['Sceau']==1 and data['sac']['or']==240 and s.guet.cible()[0]=='Alva','Sceau obtenu et renvoi au phare')
            elif op=='phare':
                require(s.guet.cible()[0]=='Gardes de cendre' and s.guet.dernier=='Phare','Alva reconnaît le sceau')
            elif op=='maison':
                require('MaisonBraise' in data['maisons'] and data['sac']['or']==105,'Achat à 135 pièces')
            elif op=='atelier':
                require(s.indoor=='MaisonBraise' and s.atelier.enabled and s.atelier.camera_active,'Aménagement et caméra')
            elif op=='banque':
                require(not s.atelier.enabled and data['banque']['or']==105 and data['sac']['or']==0 and data['banque']['Sceau']==1,'Dépôt à la banque')
            elif op=='sac':
                require(data['banque']['or']==0 and data['sac']['or']==105 and data['sac']['Sceau']==1,'Retrait et conservation du solde')
            elif op=='fin':
                result['statut']='Réussi'
                end()
        except Exception:
            result['statut']='Échec'
            result['étape']=state['step']
            if game._session:result['focus']=str(game._session.current)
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
