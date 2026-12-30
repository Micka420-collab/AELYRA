"""Oréa • parcours automatique de la carte ouverte. Lancer depuis Unreal Editor hors PIE."""
import json
from pathlib import Path
import time, traceback
import unreal as u
import orea_play as game

# Modèles provisoires sortis de la carte (personnages.py). Leurs rôles attendent un modèle terminé.
PROVISOIRES={'Veille_Phare','Veille_Sylve','Veille_Guet','Veille_Sondeur','Vie_Maelys','Vie_Sentinelle','Vie_Veilleur',
             'Intendante','Artisan_Herboriste','Artisan_Boulanger','Vie_Sylvarque','Vie_Renard','Vie_MecheCendres','Vie_Papillon'}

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
    def anime(c):
        """Le corps vit : boucle du lecteur de base, ou Blueprint de déplacement, que is_playing() ne voit pas."""
        i=c.get_anim_instance()
        return c.is_playing() or bool(i) and i.get_class().get_name().startswith('ABP_Astra_')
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
    ops=['selection','+Enter','-Enter','garde','+X','-X','soin','+K','-K','+Right','-Right',
         '+Enter','-Enter','vent','+X','-X','delai','+K','-K','+Three','-Three','+Enter','-Enter','confirm',(-144.23,2.18,180,0),'initial','+E','-E',(-159.12,2.63,84,-35),'tonneau','+E','-E','+E','-E','indice',
         (-165.85,3.8,180,-9),'+E','-E','sceau',(-167.70,2.9,180,-3),'+E','-E','phare',
         (-153.70,10.18,-90,0),'+E','-E','+E','-E',1.25,'maison',(-153.7,12.55,-90,0),
         '+M','-M','atelier','+M','-M',(-140.42,5.25,-90,0),'+E','-E','lame','+E','-E','+E','-E','rire',
         (-137.68,5.25,-90,0),'+E','-E','courant',(-139.05,11,0,0),'+E','-E','banque','+F','-F','sac','fin']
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
            elif op=='selection':
                require(s.galerie.opened and len(s.galerie.roles)==3,'Trois voies ouvertes')
                require(all(not a.get_editor_property('hidden') for a in s.galerie.roles.values()) and len(s.galerie.gardes)==2 and
                        all(a.get_editor_property('hidden') for a in s.galerie.gardes),'Trois héros en scène, gardes en coulisse')
                noms={a.get_actor_label() for a in u.GameplayStatics.get_all_actors_of_class(s.world,u.SkeletalMeshActor)}
                require(not noms&PROVISOIRES,'Aucun personnage provisoire sur la carte')
                decor={a.get_actor_label():a for a in u.GameplayStatics.get_all_actors_of_class(s.world,u.StaticMeshActor)}
                for nom in ('Table','Margelle','Brouette','Malle'):
                    a=decor['JardinRive_'+nom]
                    require(a.get_actor_enable_collision() and str(a.static_mesh_component.get_collision_profile_name())=='BlockAll','Collision • '+nom)
            elif op=='garde':
                require(s.galerie.active=='Kwang' and p.current_hp==p.max_hp and u.SystemLibrary.is_valid(s.arm),
                        'Toumandre conserve sa santé et sa caméra')
                state['speed']=s.base_speed
                p.apply_damage(4.,p,p.get_actor_location(),u.Vector(0,0,0))
            elif op=='soin':
                require(p.current_hp==9. and 'X' in s.galerie.actions,'Second souffle soigne 3 PV')
                state['recharge']=s.galerie.actions['X']
            elif op=='vent':
                require(s.galerie.active=='Yin' and p.current_hp==9. and abs(s.base_speed-state['speed']*1.15)<.01,
                        'Voltebrise conserve les PV et gagne 15 % de vitesse')
                require(anime(s.galerie.actor.skeletal_mesh_component) and not s.galerie.actor.get_editor_property('hidden'),
                        'Animation de Voltebrise à la sortie du menu')
            elif op=='delai':
                require(s.galerie.actions['X']==state['recharge'] and s.notice=='Technique en recharge',
                        'Changer de voie conserve le délai de X')
            elif op=='confirm':
                heros,epee=s.galerie.actor,s.galerie.lame
                require(p.current_hp==9. and abs(s.base_speed-state['speed']*1.05)<.01 and heros==s.objects['Avatar_Voyageur'] and
                        not heros.get_editor_property('hidden') and p.mesh.get_editor_property('hidden_in_game'),
                        'Arpemonde visible sans cumul de vitesse ni soin gratuit')
                require(s.galerie.active=='Voyageur' and not s.galerie.opened,'Entrée avec Arpemonde')
                require(epee and not epee.get_editor_property('hidden') and epee.get_attach_parent_actor()==heros and
                        epee.static_mesh_component.static_mesh.get_name()==s.collection.modele(data['arme']),'Arme équipée dans la main d’Arpemonde')
                require(all(not a.get_editor_property('hidden') for a in s.galerie.gardes),'Seuillan et Perluise de retour à leur poste')
            elif op=='initial':
                require(s.current==('loot','escale'),'Cœur du quai à portée')
                require(s.game.path is None and data['sac']['or']==35 and not data['prises'],'Session neuve en mémoire')
                require(s.ui and set(s.guet.pnj)=={'Lame','Courant','Phare'} and s.guet.voix=={'Phare'} and len(s.guet.rythmes)==6,
                        'Interface, deux gardes et la voix du phare')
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
                require(data['sac']['Sceau']==1 and data['sac']['or']==240 and s.guet.cible()[0]=='Lampyrelle','Sceau obtenu et renvoi au phare')
            elif op=='phare':
                require(s.guet.cible()[0]=='Gardes de cendre' and s.guet.dernier=='Phare','Lampyrelle reconnaît le sceau')
            elif op=='maison':
                require('MaisonBraise' in data['maisons'] and data['sac']['or']==105,'Achat à 135 pièces')
            elif op=='atelier':
                require(s.indoor=='MaisonBraise' and s.atelier.enabled and s.atelier.camera_active,'Aménagement et caméra')
            elif op in ('courant','lame'):
                role=op.capitalize()
                require(s.current==('parler',role) and s.guet.dernier==role and s.guet.parole,'Dialogue • '+role)
                a=s.guet.pnj[role][0]
                v=a.get_actor_location()
                h=u.SystemLibrary.line_trace_single_by_profile(s.world,u.Vector(v.x,v.y+130,v.z+85),
                    u.Vector(v.x,v.y,v.z+85),'Pawn',False,[p],u.DrawDebugTrace.NONE,True)
                require(h and h.to_tuple()[9].get_actor_label()=='Emprise_'+role,'Collision • '+role)
                c=a.skeletal_mesh_component
                require(anime(c) and c.get_num_lo_ds()>=4,'Animation et niveaux de détail • '+role)
            elif op=='rire':
                h=s.guet.habitants
                # Le rire passe par la boucle du lecteur de base, ou par un montage du Blueprint de déplacement.
                rit=s.guet.retour>s.now or bool(h and 'Lame' in h.corps and h.corps['Lame'].instance.is_slot_active('DefaultSlot'))
                require(rit and s.guet.rire is not None,'Geste et composant sonore du garde')
                require(data['sac']['or']==105,'Solde inchangé après les dialogues')
            elif op=='banque':
                require(not s.atelier.enabled and data['banque']['or']==105 and data['sac']['or']==0 and data['banque']['Sceau']==1,'Dépôt à la banque')
            elif op=='sac':
                require(data['banque']['or']==0 and data['sac']['or']==105 and data['sac']['Sceau']==1,'Retrait et conservation du solde')
            elif op=='fin':
                if s.guet.retour and s.now<s.guet.retour+1.:
                    state['step']-=1
                    return
                require(not s.guet.retour and anime(s.guet.pnj['Lame'][0].skeletal_mesh_component),'Retour à la garde')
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
