"""Oréa • galerie des voies et présentation du héros en PIE."""
import math,time
import unreal as u
try:
    from orea_mouvement import suivre as suivre_astra
except Exception as exc:
    suivre_astra = None
    u.log_warning('Astra • déplacement initial conservé • ' + str(exc))
from orea_voies import VOIES,vise,cible_menu
from orea_hud import zone_menu
from orea_vue import vivant

IVOIRE=(.99,.92,.75,1.)
OR=(1.,.71,.31,1.)
EAU=(.38,.93,.9,1.)
PALE=(.65,.78,.85,1.)
NUIT=(.005,.014,.032,.93)
FOND=(.012,.037,.060,.96)
ROLES=tuple(VOIES)
# Famille d'animations de chaque doublure. Le Voyageur porte l'armure d'acier et le bandeau
# violet de Kwang : il partage son squelette, et tient l'arme choisie dans son arsenal.
FAMILLE={'Kwang':'Kwang','Yin':'Yin','Voyageur':'Kwang'}
# Place du héros choisi, puis des deux autres, en retrait à la porte de la banque.
CENTRE=(-13905.,-560.,7806.)
FLANCS=((-14042.,-670.,7805.4,-12.),(-13768.,-670.,7805.4,12.))
RANGS=('Voyageur','Kwang','Yin')
CLIPS={
    'Kwang':('Idle','Jog_Fwd','Jump_Start','Jump_Apex','Jump_Land','PrimaryAttack_A_Slow','PrimaryAttack_B_Slow','Ability_RMB'),
    'Yin':('Idle_Combat','Jog_Fwd','Jump_Start','Jump_Apex','Jump_Land','Primary_Attack_A_Slow','Primary_Attack_B_Slow','E_Ability_Attack_A')}

class Galerie:
    def __init__(self,s):
        self.s=s
        self.vp=u.get_engine_subsystem(u.GameViewportSubsystem)
        self.widgets=[]
        self.rows={}
        self.opened=False
        self.first=True
        self.index=0
        self.active=None
        self.preview=None
        self.angle=0.
        self.distance=389.
        self.actions={}
        self.actor=None
        self.last=''
        self.special=0.
        self.swing=0.
        self.since=0.
        self.last_attack=0.
        self.anim={}
        self.roles={k:s.objects['Avatar_'+k] for k in ROLES if 'Avatar_'+k in s.objects}
        self.lame=s.objects.get('Avatar_Arme')
        self.main=None
        self.gardes=[a for a in (s.objects.get('Veille_Lame'),s.objects.get('Veille_Courant')) if a]
        self.ready=len(self.roles)==len(ROLES) and bool(s.collection.camera)
        self.last_damage=0.
        self.memo={}
        self.falling=False
        self.stance=None
        self.pret=False
        self.voie0=None
        self.hover=None
        self.click=None
        self.souris=False
        self.wash=None

    @property
    def menu(self):
        """Écran des voies en Widget Blueprint, ou None avec l'interface de secours."""
        return getattr(self.s.ui,'menu',None)

    def panel(self,name,ax,ay,x,y,w,h,sz=13,color=IVOIRE,bg=NUIT,center=False):
        pc=self.s.pc
        pane=u.new_object(u.Border,outer=pc)
        t=u.new_object(u.TextBlock,outer=pane)
        font=t.get_editor_property('font')
        font.set_editor_property('size',sz)
        t.set_font(font)
        t.set_text('')
        t.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*color)))
        t.set_editor_property('justification',u.TextJustify.CENTER if center else u.TextJustify.LEFT)
        pane.set_padding(u.Margin(left=0 if center else 20.,right=0 if center else 8.,top=0.,bottom=0.))
        pane.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        pane.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
        pane.set_brush_color(u.LinearColor(*bg))
        pane.set_content(t)
        pane.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        slot=u.GameViewportWidgetSlot()
        v=u.Vector2D(x=ax,y=ay)
        slot.set_editor_property('anchors',u.Anchors(minimum=v,maximum=v))
        slot.set_editor_property('alignment',v)
        slot.set_editor_property('offsets',u.Margin(left=x,top=y,right=w,bottom=h))
        slot.set_editor_property('z_order',72)
        slot.set_editor_property('auto_remove_on_world_removed',True)
        if not self.vp.add_widget(pane,slot):raise RuntimeError('Galerie UMG')
        self.rows[name]=(pane,t)
        self.widgets.append(pane)

    def label(self,key,txt):
        if self.menu:
            if key=='go':self.menu.annoncer(txt)
            return
        if self.memo.get(key)!=txt:
            self.rows[key][1].set_text(txt)
            self.memo[key]=txt

    def layout(self):
        if self.rows or self.menu:return
        self.panel('title',.5,0,0,22,423,58,18,OR,NUIT,True)
        self.panel('rule',.5,0,0,80,423,2,1,OR,(.66,.35,.08,.91))
        self.panel('left',0,.5,34,-149,305,46,12,PALE,FOND)
        for i,k in enumerate(ROLES):
            self.panel(k,0,.5,34,-82+91*i,305,85,15)
            self.panel(k+'bar',0,.5,34,-82+91*i,4,85,1,OR,(*VOIES[k].teinte,1.))
        self.panel('hint',0,.5,34,170,305,44,12,PALE,FOND)
        self.panel('top',1,.5,-34,-151,320,43,12,EAU,FOND)
        self.panel('name',1,.5,-34,-98,320,63,23,OR)
        self.panel('spec',1,.5,-34,-40,320,53,14,IVOIRE)
        self.panel('x',1,.5,-34,36,320,96,13,PALE,FOND)
        self.panel('l',1,.5,-34,137,320,96,13,PALE,FOND)
        self.panel('go',.5,1,0,-59,354,56,16,(.018,.048,.06,1.),(.95,.63,.21,1.),True)
        self.panel('help',.5,1,0,-19,534,34,12,IVOIRE,NUIT,True)
        self.label('title','A E L Y R A      /      Choix de la voie')
        self.label('hint','Clic   ou   ←   →      Choisir')
        self.label('help','Q et D    Tourner      •      Molette    Zoom      •      K    Voies sur le quai')

    def visible(self,on):
        for p in self.widgets:p.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE if on else u.SlateVisibility.COLLAPSED)

    def select(self,i):
        self.index=i%len(ROLES)
        key=ROLES[self.index]
        if self.menu:self.menu.choisir(key)
        else:self.lister(key)
        self.preview=self.roles[key]
        self.troupe(key)
        self.angle=0.
        self.pose()

    def lister(self,key):
        """Textes et couleurs de l'interface de secours."""
        v=VOIES[key]
        for j,k in enumerate(ROLES):
            b,t=self.rows[k]
            active=k==key
            b.set_brush_color(u.LinearColor(*((.036,.15,.176,.99) if active else NUIT)))
            t.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*(OR if active else IVOIRE))))
            self.label(k,f'0{j+1}     {VOIES[k].nom}'+('   ◆' if active else '')+'\n         '+VOIES[k].classe)
        self.label('left',f'V O I E S      /      0{self.index+1}   ·   03')
        self.label('name',v.nom)
        self.label('top','A R T S    D E    C O M B A T')
        self.label('spec',v.style)
        self.label('x',f'X    {v.technique}    ·    {v.delai} s\n\n{v.effet}')
        self.label('l',f'L    {v.frappe}    ·    {v.recharge} s\n\n{v.degats} dégâts   /   portée {v.portee} m')
        self.label('go','ENTRÉE     •     Entrer dans Oréa')

    def troupe(self,key):
        """Les trois héros attendent ensemble : le choisi au centre, les autres à leur place."""
        for j,k in enumerate(k for k in RANGS if k!=key):
            x,y,z,cap=FLANCS[j]
            self.roles[k].set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(yaw=cap,roll=0,pitch=0),False,True)
        for j,k in enumerate(RANGS):
            a=self.roles[k]
            c=a.skeletal_mesh_component
            if not self.pret or k==key:
                c.play_animation(c.get_editor_property('animation_data').get_editor_property('anim_to_play'),True)
                c.set_play_rate(1.)
                c.set_position(.55*j,False)
            a.set_actor_hidden_in_game(False)
        self.pret=True
        self.armer(True)

    def armer(self,visible):
        """L'arme équipée passe dans la main du Voyageur. L'épée sculptée avec son armure s'efface."""
        a=self.lame
        if not a:return
        k=self.s.collection.worn or self.s.game.data['arme']
        if visible and self.main!=k:
            nom=self.s.collection.modele(k)
            asset=u.load_asset('/Game/Orea/Reliques/'+nom+'/'+nom)
            corps=self.roles['Voyageur'].skeletal_mesh_component
            if not asset:return
            if self.main is None:
                snap=u.AttachmentRule.SNAP_TO_TARGET
                a.attach_to_component(corps,'weapon_r',snap,snap,u.AttachmentRule.KEEP_WORLD,False)
                a.set_actor_relative_rotation(u.MathLibrary.make_rot_from_zx(u.Vector(0.,-1.,0.),u.Vector(1.,0.,0.)),False,True)
                corps.hide_bone_by_name('weapon_r',u.PhysBodyOp.PBO_NONE)
            a.static_mesh_component.set_static_mesh(asset)
            self.main=k
        a.set_actor_hidden_in_game(not visible)

    def pose(self):
        cam=self.s.collection.camera
        pos=u.Vector(*CENTRE)
        self.preview.set_actor_location_and_rotation(pos,u.Rotator(yaw=self.angle,roll=0,pitch=0),False,True)
        cam.set_actor_location_and_rotation(u.Vector(pos.x,pos.y+self.distance,pos.z+114.),u.Rotator(yaw=-90.,roll=0,pitch=-3.),False,True)

    def open(self):
        s=self.s
        if getattr(self,'_astra',None):self._astra.detacher(self.actor)
        u.WidgetLibrary.set_focus_to_game_viewport()
        self.layout()
        self.click=None
        self.hover=None
        if self.menu:self.menu.survoler(None)
        self.cursor=s.pc.show_mouse_cursor
        self.souris=True
        s.pawn.disable_input(s.pc)
        u.WidgetLibrary.set_input_mode_game_and_ui_ex(s.pc,hide_cursor_during_capture=False)
        s.pc.show_mouse_cursor=True
        self.visible(True)
        s.pawn.character_movement.stop_movement_immediately()
        s.figer(True)
        self.opened=True
        self.first=False
        lentille=s.collection.camera.get_component_by_class(u.CameraComponent)
        self.fov=lentille.field_of_view
        self.wash=lentille
        self.wash.set_field_of_view(71.)
        s.collection.ranger()
        if s.ui:
            s.ui.badge(None)
            s.ui.render(())
        s.pawn.mesh.set_hidden_in_game(True,False)
        self.pret=False
        for a in self.gardes:a.set_actor_hidden_in_game(True)
        self.select(ROLES.index(self.active) if self.active else 0)
        s.regarder(s.collection.camera,0.)

    def commit(self):
        s=self.s
        k=ROLES[self.index]
        if k not in self.anim:
            nom=FAMILLE[k]
            root='/Game/Paragon'+nom+'/Characters/Heroes/'+nom+'/Animations/'
            clips=[u.load_asset(root+x) for x in CLIPS[nom]]
            sk=self.preview.skeletal_mesh_component.skeletal_mesh_asset.get_editor_property('skeleton')
            if not all(x and x.get_editor_property('skeleton')==sk for x in clips):
                self.label('go','Animation indisponible')
                return
            self.anim[k]=clips
        s.demander('voie',k,suite=lambda ok,msg:self.entrer(k) if ok else self.label('go',msg))

    def entrer(self,k):
        """La voie est confirmée : le menu se ferme et le héros prend la place du joueur."""
        s=self.s
        if not self.opened:return
        self.visible(False)
        for a in self.roles.values():a.set_actor_hidden_in_game(True)
        for a in self.gardes:a.set_actor_hidden_in_game(False)
        self.armer(False)
        self.wash.set_field_of_view(self.fov)
        self.wash=None
        self.active=k
        self._astra = None
        self._astra_actif = False
        self._astra_echec = False
        self.falling=False
        self.since=0.
        self.opened=False
        self.last=''
        self.actor=self.roles[k]
        self.special=self.swing=0.
        s.regarder(None,0.)
        for _,rendre in self.rendre_souris():rendre()
        self.souris=False
        s.figer(False)
        s.overview=s.first=s.intro=s.hidden=False
        s.zoom=344.
        s.refresh=0.
        self.bind()
        self.follow()
        s.tell(VOIES[k].nom+'    •    '+VOIES[k].classe,2.4)

    def rendre_souris(self):
        """Étapes séparées : pendant une panne, chacune est tentée même si la précédente échoue."""
        pc,p=self.s.pc,self.s.pawn
        return (('curseur',lambda:setattr(pc,'show_mouse_cursor',self.cursor)),
                ('mode de saisie',lambda:u.WidgetLibrary.set_input_mode_game_only(pc)),
                ('commandes du héros',lambda:p.enable_input(pc)))

    def bind(self):
        s=self.s
        p=s.pawn
        if self.voie0!=p:
            self.voie0=p
            self.walk=s.base_speed
        s.base_speed=self.walk*VOIES[self.active].vitesse
        s.running=False
        p.character_movement.max_walk_speed=s.base_speed
        p.mesh.set_hidden_in_game(bool(self.actor),False)
        # Le Blueprint coche déjà ALWAYS_TICK_POSE. Une édition de composant ici
        # relancerait sa construction et réinitialiserait les PV du personnage.

    def panel_tick(self,pressed,held,dt):
        s=self.s
        if not self.ready:return False
        if not self.opened and (self.first or 'K' in pressed):
            v=s.pawn.get_actor_location()
            if s.atelier.enabled or s.portrait or s.collection.enabled:return False
            if not self.first and (not -17400<v.x<-11950 or not -995<v.y<890 or s.pawn.character_movement.is_falling()):
                s.tell('Retourne sur le quai pour changer de voie.')
                return False
            self.open()
            return True
        if not self.opened:return False
        if not (self.menu or self.rows):
            # L'interface a lâché en plein menu : celle de secours prend la suite.
            self.layout()
            self.lister(ROLES[self.index])
        if s.game.occupe:
            # La voie envoyée reste celle à l'écran jusqu'à la réponse.
            self.pose()
            return True
        for j,k in enumerate(('One','Two','Three')):
            if k in pressed or 'NumPad'+k in pressed:self.select(j)
        if 'Left' in pressed or 'Up' in pressed:self.select(self.index-1)
        if 'Right' in pressed or 'Down' in pressed:self.select(self.index+1)
        self.angle+=(('D' in held)-('Q' in held))*dt*86.
        self.distance=max(197.,min(485.,self.distance+30*(('MouseScrollDown' in pressed)-('MouseScrollUp' in pressed))))
        self.pose()
        m=u.WidgetLayoutLibrary.get_mouse_position_on_viewport(s.world)
        size=u.WidgetLayoutLibrary.get_viewport_size(s.world)
        dpi=max(.01,u.WidgetLayoutLibrary.get_viewport_scale(s.world))
        point=(zone_menu if self.menu else cible_menu)(m.x,m.y,size.x/dpi,size.y/dpi)
        if point!=self.hover:
            self.hover=point
            if self.menu:self.menu.survoler(point)
            else:
                for key in ROLES:
                    self.rows[key][0].set_render_opacity(1. if point in (key,None,'valider') or key==ROLES[self.index] else .88)
                self.rows['go'][0].set_brush_color(u.LinearColor(*((1.,.84,.41,1.) if point=='valider' else (.95,.63,.21,1.))))
        if 'LeftMouseButton' in pressed:self.click=point
        if self.click and 'LeftMouseButton' not in held:
            clicked,self.click=self.click,None
            if point==clicked:
                if point=='valider':
                    self.commit()
                    return True
                self.select(ROLES.index(point))
        if 'Enter' in pressed:self.commit()
        return True

    def follow(self):
        if not self.actor or self.opened:return
        s=self.s
        p=s.pawn
        a=self.actor
        c=a.skeletal_mesh_component
        hidden=(s.first and not s.portrait) or s.collection.enabled or s.atelier.enabled
        if hidden!=self.stance or self.last=='':
            a.set_actor_hidden_in_game(hidden)
            self.stance=hidden
            if self.active=='Voyageur':self.armer(not hidden)
        elif self.active=='Voyageur' and not hidden and self.main!=s.collection.worn:self.armer(True)
        v=p.get_actor_location()
        # Le déplacement d'Unreal garde la capsule 2,15 cm au-dessus du sol : sans cela, les semelles flottent.
        v.z-=p.capsule_component.get_scaled_capsule_half_height()+2.15
        a.set_actor_location_and_rotation(v,u.Rotator(yaw=p.get_actor_rotation().yaw-90.,pitch=0,roll=0),False,True)
        if hidden:return
        vel=p.get_velocity()
        speed=math.hypot(vel.x,vel.y)
        airborne=p.character_movement.is_falling()
        inst=p.mesh.get_anim_instance()
        mont=inst.get_current_active_montage() if inst else None
        if self.falling and not airborne:self.since=s.now+.14
        self.falling=airborne
        if self.special>s.now:i=7
        elif mont:i=5+(int(inst.montage_get_position(mont)/.625)%2)
        elif airborne:i=2 if vel.z>185. else 3
        elif self.since>s.now:i=4
        elif speed>12:i=1
        else:i=0
        if suivre_astra and suivre_astra(self, i, vel, airborne):
            return
        if i!=self.last:
            c.play_animation(self.anim[self.active][i],i in (0,1,3))
            self.last=i
        rate=max(.58,min(1.65,speed/436.)) if i==1 else 1.
        c.set_play_rate(rate)

    def cast(self,slot):
        s=self.s
        key=self.active
        v=VOIES[key]
        p=s.pawn
        if not p.has_authority() or s.atelier.enabled or s.collection.enabled:return
        hp=float(p.get_editor_property('Current HP'))
        mx=float(p.get_editor_property('Max HP'))
        if hp<=0:return
        targets=[]
        if slot=='X':
            if key=='Kwang' and hp>=mx:return s.tell('Vitalité au maximum')
            if key!='Kwang' and p.character_movement.is_falling():return s.tell('Attends de toucher le sol.')
        else:
            origin=p.get_actor_location()
            f=p.get_actor_forward_vector()
            for a in u.GameplayStatics.get_all_actors_of_class(s.world,u.Character):
                if a==p or not a.get_actor_label().startswith('Duel_') or a.get_class().get_name()!='BP_Rival_C':continue
                d=a.get_actor_location()-origin
                if vise(key,d.x,d.y,d.z,f.x,f.y) and s.pc.line_of_sight_to(a) and a.get_editor_property('Current HP')>0:
                    targets.append((d.x*d.x+d.y*d.y,a))
            if not targets:return s.tell('Aucun garde de cendre en vue.')
        cible=min(targets,key=lambda t:t[0])[1] if targets else None
        s.demander('technique',slot,suite=lambda ok,msg:self.agir(slot,key,cible,msg) if ok else s.tell(msg,1.))

    def agir(self,slot,key,target,msg):
        """Le service a accepté la technique. Le héros a pu tomber et le garde disparaître entre-temps."""
        s=self.s
        v=VOIES[key]
        p=s.pawn
        self.actions[slot]=time.monotonic()+(v.delai if slot=='X' else v.recharge)
        hp=float(p.get_editor_property('Current HP'))
        mx=float(p.get_editor_property('Max HP'))
        if hp<=0:return
        if slot=='X':
            if key=='Kwang':
                # Le Blueprint d'Oréa applique une variation signée via son interface de combat.
                p.apply_damage(-min(mx-hp,mx*.30),p,p.get_actor_location(),u.Vector(0,0,0))
            elif key=='Yin':
                f=p.get_actor_forward_vector()
                p.launch_character(u.Vector(f.x*1130.,f.y*1130.,165.),True,True)
            else:p.launch_character(u.Vector(0,0,895.),False,True)
        else:
            if not vivant(target):return
            self.special=s.now+.71
            self.last=''
            before=target.current_hp
            target.apply_damage(float(v.degats),p,target.get_actor_location(),u.Vector(0,0,0))
            self.last_damage=before-max(0.,target.current_hp) if vivant(target) else before
        s.tell(msg,1.6)

    def barre(self):
        if not self.active:return 'K    Choisir sa voie'
        v=VOIES[self.active]
        def txt(t,n):
            left=math.ceil(self.actions.get(t,0.)-time.monotonic())
            return t+'  '+(str(left)+' s' if left>0 else n)
        return txt('X',v.technique)+'   •   '+txt('L',v.frappe)+'   •   K  Voies'

    def close(self):
        for w in self.widgets:
            if vivant(w) and self.vp.is_widget_added(w):self.vp.remove_widget(w)
        self.widgets.clear()
