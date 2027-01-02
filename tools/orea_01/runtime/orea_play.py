"""Oréa | intégration de la rue des Marées à Play In Editor, limitée à L_Quai."""
from pathlib import Path
import math
import traceback
import unreal as u
from orea_rules import Partie, HOUSES, DROPS, CRESTS, DESKS, ARMES, summary, hinge, swing_door
from orea_service import Autorite
from orea_mobilier import ROOM
from orea_deco import Atelier, KEYS
from orea_collection import Collection, COURSE
from orea_ciel import Ciel
from orea_veille import Guet
from orea_vue import Appuis, AZERTY, touches, vivant
from orea_voies import VOIES
from orea_choix import Galerie
from orea_interface import Vue

_handle = _session = _profile = _failed = _vitesse = None
MODES=('tout','objets','or')
def key(name):
    k=u.Key()
    k.set_editor_property('key_name',name)
    return k
def rot(yaw):
    return u.Rotator(roll=0,pitch=0,yaw=yaw)
def vitesse_depart(p):
    """Vitesse du personnage avant toute voie, lue une seule fois : la relire cumulerait les bonus."""
    global _vitesse
    if _vitesse is None or _vitesse[0]!=p:
        _vitesse=(p,p.character_movement.max_walk_speed)
    return _vitesse[1]
def show(world,msg):
    u.SystemLibrary.print_string(world,msg,True,False,u.LinearColor(1,.79,.47,1),.6,'OreaAction')

def ouvrir_port(s):
    """Sons et effets du port. Absents ou en panne, ils laissent le quai s'ouvrir sans eux."""
    try:
        from orea_port import Port
        return Port(s)
    except Exception as exc:u.log_warning('OREA port silencieux '+str(exc))

class Interface:
    """Interface de secours, en cadres simples. Elle sert si les Widget Blueprints manquent."""
    def __init__(self,pc):
        self.rows=[]
        self.images={}
        self.emblem=None
        self.item=None
        self.pc=pc
        self.vp=u.get_engine_subsystem(u.GameViewportSubsystem)
        try:
            self.row(pc,1.,.0, -25,25,495,44,17,(1.,.784,.4,1.),False)
            self.row(pc,1.,.0, -25,69,495,39,14,(.77,.898,1.,1.),False)
            self.row(pc,1.,1., -25,-72,582,47,18,(1.,.80,.43,1.),True)
            self.row(pc,1.,1., -25,-29,582,43,15,(.895,.94,1.,1.),True)
            self.row(pc,.5,.0, 0,28,531,41,16,(.624,1.,.834,1.),True)
            self.row(pc,.0,.0, 25,25,341,42,16,(1.,.844,.621,1.),False)
            self.row(pc,.0,.0, 25,67,341,27,13,(.88,.18,.112,1.),False,True)
            self.row(pc,.0,.46,25,0,305,255,14,(1.,.865,.615,1.),False)
            self.row(pc,1.,.46,-25,0,305,255,14,(.657,.95,1.,1.),False)
            self.row(pc,.5,1.,0,-29,654,38,14,(.75,.95,1.,1.),True)
        except Exception:
            self.clear()
            raise
    def row(self,pc,ax,ay,dx,dy,w,h,sz,tint,center,health=False):
        frame=u.new_object(u.Border,outer=pc)
        panel=u.new_object(u.Border,outer=frame)
        t=u.new_object(u.TextBlock,outer=panel)
        t.set_text(' ')
        font=t.get_editor_property('font')
        font.set_editor_property('size',sz)
        t.set_font(font)
        t.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*tint)))
        t.set_editor_property("justification",u.TextJustify.CENTER if center else u.TextJustify.LEFT)
        if health:
            t=u.new_object(u.ProgressBar,outer=panel)
            t.set_fill_color_and_opacity(u.LinearColor(.74,.145,.098,1.))
            t.set_percent(1.0)
        frame.set_content(panel)
        frame.set_brush_color(u.LinearColor(.565,.327,.088,.965))
        frame.set_padding(u.Margin(left=3.0,top=0.,right=1.,bottom=0.))
        frame.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        panel.set_content(t)
        panel.set_padding(u.Margin(left=14.,top=1.,right=14.,bottom=9.) if health else u.Margin(left=16.,top=3.,right=13.,bottom=3.))
        panel.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_FILL if health else u.VerticalAlignment.V_ALIGN_CENTER)
        panel.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
        panel.set_brush_color(u.LinearColor(.007,.021,.047,.903))
        panel.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        slot=u.GameViewportWidgetSlot()
        vec=u.Vector2D(x=ax,y=ay)
        slot.set_editor_property('anchors',u.Anchors(minimum=vec,maximum=vec))
        slot.set_editor_property('alignment',vec)
        slot.set_editor_property('offsets',u.Margin(left=dx,top=dy,right=w,bottom=h))
        slot.set_editor_property('z_order',51)
        slot.set_editor_property('auto_remove_on_world_removed',True)
        if not self.vp.add_widget(frame,slot):
            raise RuntimeError('UMG indisponible')
        self.rows.append([frame,t,None])
    def badge(self,name,tint=(1.,.8,.42)):
        if self.item==name:return
        self.item=name
        if not name:
            if self.emblem:self.emblem.set_visibility(u.SlateVisibility.COLLAPSED)
            self.rows[0][1].set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1.,.784,.4,1.)))
            return
        try:
            if not self.emblem:
                self.emblem=u.new_object(u.Image,outer=self.pc)
                self.emblem.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
                slot=u.GameViewportWidgetSlot()
                v=u.Vector2D(x=1.,y=.46)
                slot.set_editor_property('anchors',u.Anchors(minimum=v,maximum=v))
                slot.set_editor_property('alignment',u.Vector2D(x=1.,y=1.))
                slot.set_editor_property('offsets',u.Margin(left=-128.,top=-18.,right=100.,bottom=100.))
                slot.set_editor_property('z_order',58)
                slot.set_editor_property('auto_remove_on_world_removed',True)
                self.vp.add_widget(self.emblem,slot)
            if name not in self.images:
                self.images[name]=u.load_asset('/Game/Orea/Icones/ICO_'+name)
            if self.images[name]:
                self.emblem.set_brush_from_texture(self.images[name],False)
                self.emblem.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
            else:self.emblem.set_visibility(u.SlateVisibility.COLLAPSED)
            self.rows[0][1].set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*tint,1.)))
        except Exception as exc:
            u.log_warning('OREA icône '+str(exc))
    def render(self,strings):
        strings=tuple(strings)+('',)*(len(self.rows)-len(strings))
        for row,txt in zip(self.rows,strings):
            if row[2]==txt:
                continue
            active=txt!=''
            row[0].set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE if active else u.SlateVisibility.COLLAPSED)
            if active:
                if isinstance(txt,float):
                    row[1].set_percent(txt)
                else:
                    row[1].set_text(txt)
            row[2]=txt
    def vivre(self,dt):
        pass
    def clear(self):
        if vivant(self.emblem) and self.vp.is_widget_added(self.emblem):
            self.vp.remove_widget(self.emblem)
        for panel,t,txt in self.rows:
            if vivant(panel) and self.vp.is_widget_added(panel):
                self.vp.remove_widget(panel)
        self.rows.clear()

class Session:
    def __init__(self,world,pc,path):
        self.world=world
        self.pc=pc
        self.atelier=self.collection=self.ciel=self.guet=self.galerie=self.ui=self.port=None
        # Ce que la partie emprunte au joueur, et que « fermer » lui rend quoi qu'il arrive.
        self.fige=set()
        self.detourne=False
        self.optique=None
        self.vies=[]
        self.pannes=0
        self.game=Autorite(path)
        self.pawn=None
        self.now=0
        self.refresh=0
        self.until=0
        self.notice=''
        self.confirm=None
        self.sale=None
        self.indoor=None
        self.deco_row=7
        self.mode=0
        self.previous=set()
        self.appuis=Appuis()
        self.keys={k:key(k) for k in ('E','F','Tab','SpaceBar','LeftShift','I','H',
                                        'MouseScrollUp','MouseScrollDown','V','One','Two','Three',
                                        'NumPadOne','NumPadTwo','NumPadThree','LeftMouseButton',*AZERTY,*KEYS)}
        self.arm=None
        self.zoom=197.
        self.shoulder=0.
        self.first=False
        self.lens=None
        self.rise=0.
        self.portrait=False
        self.intro=True
        self.overview=False
        self.hidden=False
        self.objects={}
        self.swing={}
        self.origins={}
        self.closing={}
        self.contexte=(None,'')
        self.current=None
        self.threshold=None
        self.last_text=None
        try:self.monter()
        except Exception:
            self.fermer()
            raise
    def monter(self):
        world=self.world
        self.hinges={}
        for a in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
            tags=[str(t) for t in a.get_editor_property('tags')]
            for tag in tags:
                if tag.startswith(('Porte_','Butin_','Reserve_','Etincelle_','Vol_','Blason_',
                                   'Meuble_','Ambiance_','Maison_','Exemple_','Ciel_','Collection_','Averse_','Veille_','Indice_','Avatar_')):
                    self.objects[tag]=a
                    self.origins[tag]=a.get_actor_location()
                    if tag.startswith('Porte_'):self.hinges[tag]=hinge(tags,a.get_actor_rotation().yaw)
        self.emblems={}
        for emblem in CRESTS:
            front=self.objects.get('Blason_Maison'+emblem+'_Pignon')
            if front:
                self.emblems[emblem]=front.static_mesh_component.static_mesh
        for k in self.game.data['maisons']:
            self.open_door(k,instant=True)
            self.apply_crest(k)
        for k in DROPS:
            self.draw_loot(k,False)
        try:
            self.ui=Vue(self)
            u.log('OREA UMG actif')
        except Exception:
            u.log_warning('OREA interface de secours '+traceback.format_exc())
            self.secourir()
        self.atelier=Atelier(self)
        self.collection=Collection(self)
        self.ciel=Ciel(self)
        self.guet=Guet(self)
        self.galerie=Galerie(self)
        self.port=ouvrir_port(self)
        self.tell('A E L Y R A     /     Allée des Nomades',3.)
        u.log('OREA session '+str(world.get_name())+' '+str(list(self.objects)))
    def demander(self,op,*args,suite):
        """Seul passage des commandes du jeu. La réponse arrive à une image suivante, dans « suite ».

        Une panne du service revient ici comme un refus : la partie continue avec l'état confirmé.
        """
        if not self.game.demander(op,*args,suite=suite):self.tell('Un instant, la réponse arrive.',1.)
    def relever(self):
        try:self.game.relever()
        except (ValueError,OSError) as exc:
            self.tell('Action refusée')
            u.log_warning('OREA réponse '+str(exc))
        if self.game.pannes!=self.pannes:
            self.pannes=self.game.pannes
            u.log_warning('OREA service relancé, panne '+str(self.pannes)+' : '+self.game.motif)
    def figer(self,oui):
        """Déplacement et regard. Unreal compte ces demandes : une seule est prise, une seule est rendue."""
        for quoi in ('move','look'):
            if oui!=(quoi in self.fige):
                getattr(self.pc,'set_ignore_'+quoi+'_input')(oui)
                (self.fige.add if oui else self.fige.discard)(quoi)
    def regarder(self,camera,fondu):
        """Caméra d'un écran, ou None pour revenir au personnage."""
        self.detourne=True
        self.pc.set_view_target_with_blend(self.pawn if camera is None else camera,fondu)
        self.detourne=camera is not None
    def fermer(self,world_ended=False):
        """Rend tout au joueur. Chaque étape est tentée, même si la précédente échoue."""
        etapes=[]
        try:etapes+=() if world_ended else self.restitution()
        except Exception as exc:u.log_error('OREA restitution '+str(exc))
        # Changer de carte détruit aussi ce monde : ses sons et ses effets sont déjà partis avec lui.
        fini=world_ended or not vivant(self.world)
        if self.port:etapes.append(('port',lambda:self.port.fermer(fini)))
        if self.guet:etapes.append(('habitants',lambda:self.guet.fermer(fini)))
        if self.ciel:
            etapes+=[('cadence',lambda:u.log('OREA cadence '+str(self.ciel.report()))),
                     ('ciel',lambda:self.ciel.close(world_ended=world_ended))]
        if self.galerie:etapes.append(('menu des voies',self.galerie.close))
        if self.ui:etapes.append(('interface',self.ui.clear))
        etapes.append(('service',self.game.close))
        for nom,etape in etapes:
            try:etape()
            except Exception as exc:u.log_warning('OREA fermeture, '+nom+' : '+str(exc))
    def lire_optique(self):
        """Réglages de la caméra du personnage avant la partie. Un réglage illisible n'arrête pas le jeu."""
        bras,lentille=self.arm,self.lens
        try:
            v=bras.socket_offset
            # Copie : Unreal rend ici une vue sur la valeur du composant, qui changera avec lui.
            return bras,bras.target_arm_length,u.Vector(v.x,v.y,v.z),lentille,lentille.field_of_view
        except AttributeError as exc:
            u.log_warning('OREA caméra '+str(exc))
            return None
    def restitution(self):
        p,pc,g,c=self.pawn,self.pc,self.galerie,self.collection
        etapes=[('déplacement',lambda:'move' in self.fige and pc.set_ignore_move_input(False)),
                ('regard',lambda:'look' in self.fige and pc.set_ignore_look_input(False))]
        if g and g.souris:etapes+=g.rendre_souris()
        if g and g.wash:etapes.append(('objectif du menu',lambda:g.wash.set_field_of_view(g.fov)))
        if vivant(p):
            if self.detourne:etapes.append(('caméra',lambda:pc.set_view_target_with_blend(p,0.)))
            if self.optique:
                bras,longueur,decalage,lentille,champ=self.optique
                etapes+=[('recul',lambda:setattr(bras,'target_arm_length',longueur)),
                         ('épaule',lambda:setattr(bras,'socket_offset',decalage)),
                         ('champ',lambda:lentille.set_field_of_view(champ))]
            etapes+=[('corps',lambda:p.mesh.set_hidden_in_game(False,False)),
                     ('silhouette',lambda:p.mesh.set_visibility(True,False)),
                     ('vitesse',lambda:setattr(p.character_movement,'max_walk_speed',vitesse_depart(p)))]
            etapes+=[('barre de vie',lambda w=w:(w.set_visibility(True),w.set_hidden_in_game(False))) for w in self.vies]
        # Les acteurs de la carte reprennent leur place : la partie suivante relit leur position.
        if not vivant(self.world):return etapes
        caches=[*(g.roles.values() if g else ()),g and g.lame,c and c.actor,c and c.back,self.objects.get('Meuble_Apercu')]
        etapes+=[('acteur caché',lambda a=a:a.set_actor_hidden_in_game(True)) for a in caches if a]
        etapes+=[('garde',lambda a=a:a.set_actor_hidden_in_game(False)) for a in (g.gardes if g else ())]
        if c and c.en_main is not None:etapes.append(('arme en main',c.ranger))
        etapes+=[('maison',lambda k=k:self.fermer_maison(k)) for k in self.game.data['maisons']]
        if self.atelier:etapes+=[('habit de la maison',lambda k=k:self.atelier.deshabille(k)) for k in list(self.atelier.dressed)]
        etapes+=[('objet animé',lambda a=self.objects[t],t=t:a.set_actor_location(self.origins[t],False,True))
                 for t in self.objects if t.startswith(('Butin_','Vol_'))]
        return etapes
    def secourir(self):
        self.ui=None
        try:self.ui=Interface(self.pc)
        except Exception:u.log_warning('OREA HUD simplifié '+traceback.format_exc())
    def vivre(self,dt):
        """Vie du port, puis mouvements de l'interface. Une panne de l'un ou de l'autre n'arrête jamais la partie."""
        try:
            if self.port:self.port.avancer(dt)
        except Exception as exc:
            # Il ne bouge plus, et « fermer » coupera ce qu'il tient encore.
            self.port.avancer=lambda dt:None
            u.log_warning('OREA port arrêté '+str(exc))
        if not self.ui:return
        try:self.ui.vivre(dt)
        except Exception:
            u.log_error('OREA interface '+traceback.format_exc())
            try:self.ui.clear()
            finally:self.secourir()
    def tell(self,s,d=2.7):
        self.notice=s
        self.until=self.now+d
    def open_door(self,k,instant=False):
        a=self.objects.get('Porte_'+k)
        if a:
            # La porte ouverte reste un obstacle pour la caméra uniquement.
            c=a.static_mesh_component
            c.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
            c.set_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA,u.CollisionResponseType.ECR_BLOCK)
            if instant:
                self.door_pose(k,1.)
            else:
                self.swing[k]=self.now
    def door_pose(self,k,q):
        tag='Porte_'+k
        v=self.origins[tag]
        dx,dy,yaw=swing_door(self.hinges[tag],q)
        self.objects[tag].set_actor_location_and_rotation(u.Vector(v.x+dx,v.y+dy,v.z),rot(yaw),False,True)
    def fermer_maison(self,k):
        """Porte close et blason d'origine, comme avant l'achat."""
        self.swing.pop(k,None)
        if 'Porte_'+k in self.objects:
            self.door_pose(k,0.)
            door=self.objects['Porte_'+k].static_mesh_component
            door.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_BLOCK)
        self.apply_crest(k,k.removeprefix('Maison'))
    def apply_crest(self,k,nom=None):
        mesh=self.emblems.get(nom or self.game.crest(k))
        if mesh:
            for loc in ('Pignon','Balcon','Cheminee','Bureau','Porte'):
                a=self.objects.get('Blason_'+k+'_'+loc)
                if a and a.static_mesh_component.static_mesh!=mesh:
                    a.static_mesh_component.set_static_mesh(mesh)
    def outside(self,x,y,z):
        if 77.3<z<81.1:
            for k in self.game.data['maisons']:
                _,a,b,*_=HOUSES[k]
                if abs(a-x)<1.86 and b-2.42<y<b-.32:return k
    def property_at(self,x,y,z):
        if 77.3<z<81.6:
            for k in self.game.data['maisons']:
                _,a,b,*_=HOUSES[k]
                w,d,*_=ROOM[k]
                if abs(a-x)<w/2-.16 and b+.05<y<b+d-.12:return k
    def resale(self,k):
        # Interface masquée, l'avertissement n'a pas été lu : le montrer et reprendre la confirmation.
        if self.sale!=k or self.hidden:
            self.hidden=False
            self.sale=k
            self.deadline=self.now+6.
            self.tell('Vente    •    Les trois plans seront effacés',5.)
            return
        self.sale=None
        def suite(ok,msg):
            self.tell(msg,4.)
            if ok:
                self.fermer_maison(k)
                self.atelier.refresh(k)
                self.threshold=None
        self.demander('sell',k,suite=suite)
    def draw_loot(self,k,animate):
        a=self.objects.get('Butin_'+k)
        if not a:
            return
        taken=k in self.game.data['prises']
        if k=='coffre':
            c=a.skeletal_mesh_component
            c.stop()
            c.set_position(1.145 if taken and not animate else 0.,False)
            if taken and animate:
                c.play(False)
        else:
            a.set_actor_hidden_in_game(taken)
        glow=self.objects.get('Etincelle_'+k)
        if glow:
            glow.set_actor_hidden_in_game(taken)
    def animate(self,x,y):
        for k,ts in list(self.swing.items()):
            q=min(1.,(self.now-ts)/1.07)
            self.door_pose(k,q)
            if q>=1:
                del self.swing[k]
        for k,ts in list(self.closing.items()):
            if self.now>=ts:
                c=self.objects['Reserve_'+k].skeletal_mesh_component
                c.set_play_rate(-1.)
                c.set_position(1.14,False)
                c.play(False)
                del self.closing[k]
        for k in DROPS:
            if k=='coffre' or k in self.game.data['prises']:
                continue
            name='Butin_'+k
            a=self.objects.get(name)
            if a:
                v=self.origins[name]
                if abs(x-v.x*.01)+abs(y+v.y*.01)<48:
                    a.set_actor_location_and_rotation(u.Vector(v.x,v.y,v.z+9*math.sin(2.6*self.now+v.x)),rot(54*self.now),False,True)
        for tag in ('Vol_Goeland','Vol_Papillon'):
            a=self.objects.get(tag)
            if not a:
                continue
            v=self.origins[tag]
            bird=tag=='Vol_Goeland'
            t=self.now*(.39 if bird else 1.15)
            rx,ry,h=(1050.,574.,98.) if bird else (154.,67.,29.)
            a.set_actor_location_and_rotation(u.Vector(v.x+rx*math.cos(t),v.y+ry*math.sin(t),v.z+h*math.sin(2.1*t)),rot(90+math.degrees(math.atan2(ry*math.cos(t),-rx*math.sin(t)))),False,True)
    def focus(self,x,y,z):
        if not 77.3<z<81.1:
            return None
        near=[]
        def consider(role,k,px,py,r):
            d=math.hypot(px-x,py-y)
            if d<=r:
                near.append((d,role,k))
        for k,(_,a,b,*_) in DROPS.items():
            if k not in self.game.data['prises']:
                consider('loot',k,a,b,2.68)
        for k,(_,a,b,_,cx,cy) in HOUSES.items():
            if k not in self.game.data['maisons']:
                if y<b+.22:
                    consider('buy',k,a,b-.48,2.35)
            elif y>b+.23 and abs(x-a)<4.03:
                consider('store',k,cx,cy,1.96)
                if len(self.emblems)==len(CRESTS):
                    consider('crest',k,*DESKS[k],1.87)
        if 9.55<y<14.1 and abs(x+139.05)<5.05:
            return ('store','banque')
        # Le butin au sol et les poignées de porte gardent la priorité.
        if not near:
            for k,(_,a,b,_) in self.guet.pnj.items():
                consider('parler',k,a,b,2.38)
            # Un garde proche du fût ne doit pas intercepter un examen à bout portant.
            if 'Indice_Cerclage' in self.origins:
                v=self.origins['Indice_Cerclage']
                consider('indice','Cerclage',v.x*.01,-v.y*.01,1.86)
        return min(near)[1:] if near else None
    def camera(self,dt,x,y,z,pressed):
        if not vivant(self.arm):
            self.arm=self.pawn.get_component_by_class(u.SpringArmComponent)
            self.lens=self.pawn.get_component_by_class(u.CameraComponent)
        if not self.arm:
            return
        if self.intro and (self.now>2.8 or pressed):
            self.intro=False
        if 'V' in pressed:
            if self.first:
                self.first=False
                self.zoom=410.
            elif self.zoom<320:self.first=True
            else:self.zoom=197.
        if 'MouseScrollDown' in pressed and self.first:
            self.first=False
            self.zoom=160.
        if 'MouseScrollUp' in pressed and self.zoom<=144.:self.first=True
        if self.first:
            if self.pawn.mesh.is_visible():self.pawn.mesh.set_visibility(False,False)
            self.arm.target_arm_length=0.
            self.arm.socket_offset=u.Vector(9.,-32.,-13.)
            if self.lens:self.lens.set_field_of_view(84.)
            self.collection.tenir(dt)
            return
        self.collection.ranger()
        if not self.pawn.mesh.is_visible():self.pawn.mesh.set_visibility(True,False)
        self.zoom=min(685.,max(143.,self.zoom+53.*(('MouseScrollDown' in pressed)-('MouseScrollUp' in pressed))))
        # À l'intérieur, rapprocher doucement la caméra, avec la visée sur l'épaule.
        indoor=77.<z<81.8 and any(abs(x-a)<4.4 and b+.05<y<b+8.2
                                   for _,a,b,*_ in HOUSES.values())
        goal=min(self.zoom,243.) if indoor else self.zoom
        t=1.-math.exp(-11.*dt)
        # Entrée basse sur la chaussée, passage à l'épaule. Toute entrée interrompt ce plan.
        progress=max(0.,min(1.,(self.now-.26)/2.35))
        easing=1.-progress*progress*(3.-2.*progress) if self.intro else 0.
        goal-=86.*easing
        distance=self.arm.target_arm_length
        self.arm.target_arm_length=goal if self.intro or distance<1 else distance+t*(goal-distance)
        near=max(0.,min(1.,(378.-goal)/148.))
        shift=(34.+11.*easing)*near
        self.shoulder=shift if self.intro else self.shoulder+(shift-self.shoulder)*t
        height=-47.*near-111.*easing
        self.rise=height if self.intro else self.rise+(height-self.rise)*t
        self.arm.socket_offset=u.Vector(0.,self.shoulder,self.rise)
        if self.lens:self.lens.set_field_of_view(86.-14.*near)
    def show_hero(self,dt,pressed,held):
        cam=self.collection.camera
        if not cam:return
        if not self.portrait:
            self.collection.ranger()
            self.portrait=True
            self.view_distance=231.
            self.azimuth=self.pawn.get_actor_rotation().yaw+12.
            self.ongoing=self.pawn.mesh.is_visible()
            self.pawn.mesh.set_visibility(True,False)
            self.pawn.character_movement.stop_movement_immediately()
            self.figer(True)
            self.regarder(cam,.22)
        elif 'C' in pressed or 'I' in pressed:
            self.portrait=False
            self.pawn.mesh.set_visibility(self.ongoing,False)
            self.regarder(None,.22)
            self.figer(False)
            self.refresh=0.
            return
        self.azimuth+=dt*72.*(('Right' in held)-('Left'in held))
        self.view_distance=max(110.,min(558.,self.view_distance+30.*(('MouseScrollDown'in pressed)-('MouseScrollUp'in pressed))))
        d=self.view_distance
        angle=math.radians(self.azimuth)
        v=self.pawn.get_actor_location()
        h=66.-min(61.,max(0.,d-138.)*.184)
        pos=u.Vector(v.x+math.cos(angle)*d,v.y+math.sin(angle)*d,v.z+h)
        cam.set_actor_location_and_rotation(pos,u.Rotator(yaw=self.azimuth+180.,roll=0,pitch=0),False,True)
        if 'H' in pressed:self.hidden=not self.hidden
        if self.ui:
            self.ui.render(('',)*9 if self.hidden else ('','','Flèches    Tourner     ·     Molette    Zoom','B    Tenue      C    Retour      H    Interface',ARMES[self.game.data['arme']]))
    def interact(self,target,pressed):
        if not target:
            return
        action,k=target
        if action=='indice':
            if 'E' in pressed:
                self.guet.examiner()
            elif 'F' in pressed:
                self.guet.suivre(k)
            return
        if action=='parler':
            if 'E' in pressed:self.guet.parle(k)
            elif 'F' in pressed:self.guet.suivre(k)
            return
        if action=='store' and 'Tab' in pressed:
            self.mode=(self.mode+1)%3
        if 'E' not in pressed and not ('F' in pressed and action in ('store','crest')):
            return
        if action=='loot':
            def suite(ok,s):
                self.tell(s)
                if ok:self.draw_loot(k,True)
            self.demander('loot',k,suite=suite)
        elif action=='buy':
            if self.confirm!=k or self.hidden:
                if self.game.data['sac']['or']<HOUSES[k][3]:
                    return self.tell(f"Il manque {HOUSES[k][3]-self.game.data['sac']['or']} or dans ton sac")
                self.hidden=False
                self.confirm=k
                self.deadline=self.now+5
                return
            self.confirm=None
            def suite(ok,s):
                if not ok:return self.tell(s)
                self.open_door(k)
                self.atelier.refresh(k)
                self.tell(s+'    ·    M pour aménager',4.5)
            self.demander('buy',k,suite=suite)
        elif action=='crest':
            def suite(ok,s):
                if ok:self.apply_crest(k)
                self.tell(s)
            self.demander('decorate',k,1 if 'E' in pressed else -1,suite=suite)
        else:
            def suite(ok,s):
                self.tell(s)
                if ok and k!='banque' and 'Reserve_'+k in self.objects:
                    c=self.objects['Reserve_'+k].skeletal_mesh_component
                    c.set_play_rate(1.)
                    c.set_position(0.,False)
                    c.play(False)
                    self.closing[k]=self.now+2.6
            self.demander('transfer',k,'E' in pressed,MODES[self.mode],suite=suite)

    def display(self,where,x,y):
        d=self.game.data
        lieu=''
        pocket=d['sac']
        count=len(d['maisons'])
        head=f"ORÉA    /    {pocket['or']} or    ·    {count} maison"+('s' if count>1 else '')
        sub=f"Banque    {d['banque']['or']} or       ·       Butins    {len(d['prises'])} / {len(DROPS)}"
        title,body='',''
        if where:
            action,k=where
            if action=='indice':
                title,body=self.guet.trace()
            elif action=='parler':
                title,body=self.guet.options(k)
            elif action=='loot':
                title='[E]    Ramasser    ·    '+DROPS[k][0]
                body=f"{DROPS[k][3]} or    +    {DROPS[k][4]}"
            elif action=='buy':
                name,_,_,price,*_=HOUSES[k]
                title=name+'     •     '+str(price)+' or'
                body='[E]   Confirmer l’achat    ·    Éloigne-toi pour annuler' if self.confirm==k else '[E]   Acheter la maison et son coffre privé'
            elif action=='crest':
                title='Blason    /    '+CRESTS[self.game.crest(k)]
                body='[F]    Précédent       [E]    Suivant       ·       Gratuit'
            else:
                bag=d['banque'] if k=='banque' else d['maisons'][k]
                title=('Banque' if k=='banque' else 'Coffre')+'    /    '+summary(bag)
                body='[E]   Déposer      [F]   Retirer      [Tab]   Filtre   ·   '+MODES[self.mode]
        elif self.overview:
            title='Sac    /    '+summary(pocket)
            body='Banque    /    '+summary(d['banque'])
        elif self.now<10:
            title='ZQSD   Marcher      Maj   Courir      Espace   Sauter'
            body='[E]   Interagir        [I]   Inventaire        [H]   Interface'
        elif len(d['prises'])<len(DROPS) and self.now<32:
            dist,k=min((math.hypot(x-v[1],y-v[2]),n) for n,v in DROPS.items() if n not in d['prises'])
            if dist<=30:
                title=f"{DROPS[k][0]}    ·    {dist:.0f} m"
                body='[I]   Inventaire        [H]   Interface'
        notice=self.notice if self.now<self.until else self.guet.ligne(x,y)
        hp=float(self.pawn.get_editor_property('Current HP'))
        maxhp=max(1.,float(self.pawn.get_editor_property('Max HP')))
        name=f"{VOIES[self.galerie.active].nom if self.galerie.actor else ARMES[d['arme']]}     {max(0,hp):g} / {maxhp:g} PV"
        health=max(0.,min(1.,hp/maxhp))
        if self.galerie.active and not self.overview:sub=self.galerie.barre()
        if self.threshold:
            lieu='seuil'
            namehome,_,_,cost,*_=HOUSES[self.threshold]
            title=f"{namehome}    /    {cost} or"
            body=('R   Confirmer la vente    ·    S’éloigner pour annuler' if self.sale
                  else 'M   Aménager    ·    R   Revendre    ·    Coffre rendu')
        elif self.indoor and not where:
            lieu='interieur'
            title=HOUSES[self.indoor][0]+'    /    Plan '+str(1+self.game.active(self.indoor))
            body='M    Aménager     ·     Blason au bureau'
        elif math.hypot(x+148.3,y-.58)<2.9 and not where:
            lieu='armurerie'
            title='Armurerie du quai    /    '+ARMES[d['arme']]
            body='O    Examiner      B    Changer d’arme      I    Inventaire'
        elif not title:
            title='Rue des Marées    /    '+self.ciel.clock.phase
            body='I   Inventaire      O   Galerie      T   Heure      H   Interface'
        if self.overview:
            title='B    Équiper      O    Galerie      I    Fermer'
            body='C   Portrait    V   Vue    P   Pluie    G   Nuages    T   Heure'
        panels=self.collection.inventory() if self.overview else ('','')
        rows=(head,sub,title,body,notice,name,health,*panels) if not self.hidden else ('',)*9
        # Le seuil, la maison et l'inventaire remplacent le texte de la cible.
        self.contexte=(None if lieu or self.overview else where,lieu)
        if self.ui:
            self.ui.render(rows)
        elif not self.hidden:
            show(self.world,'\n'.join(filter(None,rows[:6])))
        self.last_text=rows
    def update(self,p,dt):
        self.now+=dt
        if self.pawn!=p or not vivant(self.pawn):
            self.pawn=p
            self.arm=p.get_component_by_class(u.SpringArmComponent)
            self.lens=p.get_component_by_class(u.CameraComponent)
            self.shoulder=0.
            self.optique=self.lire_optique()
            self.vies=[]
            if self.ui:
                for widget in p.get_components_by_class(u.WidgetComponent):
                    if 'life' in widget.get_name().lower() or 'health' in widget.get_name().lower():
                        self.vies.append(widget)
                        widget.set_visibility(False)
                        widget.set_hidden_in_game(True)
            self.base_speed=vitesse_depart(p)
            self.running=False
            self.collection.equip(self.game.data['arme'],False)
        self.relever()
        held=touches(k for k,v in self.keys.items() if self.pc.is_input_key_down(v))
        impulsions=touches(k for k,v in self.keys.items() if self.pc.was_input_key_just_pressed(v))-held
        pressed=self.appuis.lire(held,impulsions)
        if self.galerie.panel_tick(pressed,held,dt):
            self.previous=held
            return
        if self.galerie.active:
            if self.galerie.voie0!=p:self.galerie.bind()
            self.galerie.follow()
            if not (self.atelier.enabled or self.collection.enabled or self.portrait):
                for slot in ('X','L'):
                    if slot in pressed:self.galerie.cast(slot)
        self.ciel.update(dt,set() if self.atelier.enabled or self.collection.enabled else pressed)
        if self.portrait or ('C' in pressed and not self.atelier.enabled and not self.collection.enabled):
            self.previous=held
            try:
                self.collection.controls(pressed)
                self.show_hero(dt,pressed,held)
            except (ValueError,OSError) as exc:self.tell(str(exc))
            return
        if self.atelier.enabled or self.collection.enabled:
            self.previous=held
            try:
                if self.atelier.enabled:self.atelier.update(dt,pressed,held)
                else:self.collection.update(dt,pressed,held)
            except (ValueError,OSError) as exc:
                u.log_warning('OREA galerie '+str(exc));self.tell('Action refusée')
            return
        if 'SpaceBar' in pressed:
            p.jump()
        if 'SpaceBar' in self.previous and 'SpaceBar' not in held:
            p.stop_jumping()
        if ('LeftShift' in held)!=self.running:
            self.running=not self.running
            p.character_movement.max_walk_speed=self.base_speed*(COURSE[self.game.data['arme']] if self.running else 1.)
        self.previous=held
        if 'I' in pressed:
            self.overview=not self.overview
            self.hidden=False
        if 'H' in pressed:
            self.hidden=not self.hidden
        pos=p.get_actor_location()
        x,y,z=pos.x*.01,-pos.y*.01,pos.z*.01
        self.camera(dt,x,y,z,pressed)
        self.animate(x,y)
        self.guet.approche(x,y,dt)
        where=self.focus(x,y,z)
        self.indoor=self.property_at(x,y,z)
        self.threshold=self.outside(x,y,z)
        if self.sale and (self.threshold!=self.sale or self.now>self.deadline):self.sale=None
        if self.confirm and (where!=('buy',self.confirm) or self.now>self.deadline):
            self.confirm=None
        if where!=self.current:
            self.mode=0
        self.current=where
        try:
            self.collection.controls(pressed)
            if 'O' in pressed:
                self.collection.open()
                return
            if 'M' in pressed:
                k=self.indoor or self.threshold
                if k and self.atelier.open(k):
                    self.collection.ranger()
                    return
                if not k:self.tell('Entre dans ta maison pour l’aménager')
            if self.threshold and 'R' in pressed:self.resale(self.threshold)
            elif not self.overview:self.interact(where,pressed)
        except (ValueError,OSError) as exc:
            self.tell('Sauvegarde impossible. Transaction annulée.',5.)
            u.log_warning('OREA '+str(exc))
        if self.now>=self.refresh or pressed:
            self.refresh=self.now+.144
            self.display(self.focus(x,y,z),x,y)
def release(world_ended=False):
    global _session
    s,_session=_session,None
    if s:
        s.fermer(world_ended)
def tick(dt):
    global _session,_failed,_vitesse
    level=u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level.is_in_play_in_editor():
        if _session:
            release(world_ended=True)
        _failed=_vitesse=None
        return
    try:
        w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
        if not w or not w.get_name().endswith('L_Quai') or '/Game/Orea/' not in w.get_path_name():
            # Le joueur a quitté le quai : la partie, son service et ses sons s'arrêtent avec lui.
            release()
            _failed=None
            return
        if _failed:
            return
        pc=u.GameplayStatics.get_player_controller(w,0)
        p=u.GameplayStatics.get_player_character(w,0)
        if not pc or not p or u.GameplayStatics.is_game_paused(w):
            return
        if not _session or _session.world!=w or _session.pc!=pc:
            release()
            _session=Session(w,pc,_profile)
        _session.update(p,min(.25,dt))
        _session.vivre(min(.25,dt))
    except Exception:
        _failed=traceback.format_exc()
        u.log_error('OREA session arrêtée '+_failed)
        release()
        if 'w' in locals() and w:
            u.SystemLibrary.print_string(w,'Oréa   •   Profil indisponible. Voir le journal.',True,False,u.LinearColor(1.,.52,.25,1.),12.,'OreaErreur')
def uninstall():
    global _handle,_failed
    if _handle is not None:
        u.unregister_slate_post_tick_callback(_handle)
        _handle=None
    _failed=None
    release()
def install(test_path=None):
    global _handle,_profile
    uninstall()
    _profile=Path(test_path) if test_path is not None else None
    _handle=u.register_slate_post_tick_callback(tick)
    u.log('OREA Rue des Marées prête pour Play In Editor')
