"""Galerie du Treizième Coup. L'objet examiné est le maillage de l'étal."""
from typing import NamedTuple
from textwrap import fill
import math
import unreal as u
from orea_vue import Poignet
from orea_rules import ARMES, SOURCES, DROPS, summary

class Entree(NamedTuple):
    cle: str
    nom: str
    asset: str
    rang: str
    origine: str
    recit: str
    artisan: str

INDEX=(
    Entree('aube',ARMES['aube'],'LameAube','Rare','Arme de départ',
          'Les six éclats du fil retiennent le premier lever de soleil vu depuis la carapace.','Nordévie'),
    Entree('marees',ARMES['marees'],'HacheMarees','Épique','Cristal du quai',
          'Le contrepoids de nacre suit le roulis du Titan. Les marins y gravent le nom de leur port.','Guilde du flot'),
    Entree('phenix',ARMES['phenix'],'SabrePhenix','Légendaire','Coffre du passeur',
          'Chaque plume fut forgée avec une braise sauvée du dernier passage dans les Marches.','Nordévie'),
    Entree('escale','Astrolabe du quai','AstrolabeEscale','Épique','Tonneau du départ',
          'Son aiguille invisible cherche le pas suivant d’Oréa. Elle hésite depuis le treizième coup.','Relisène'),
    Entree('jardin','Fiole de rosée','RoseeLunaire','Inhabituel','Jardin des iris',
          'La rosée cueillie avant l’aube garde le parfum des fleurs de la veille.','Herboristes du quai'),
    Entree('marin','Boussole des marins','BoussoleMarin','Rare','Bord du ponton',
          'Le verre abrite un cristal de mémoire. À chaque halte il enregistre une étoile.','Relisène'),
    Entree('brume','Sceau du guet','MedailleGuet','Rare','Parvis de la Brume',
          'Porté par les gardes de la tour basse, ce sceau est frappé de la marque solaire.','Guet d’Oréa'),
    Entree('arc','Arc de Néris','ArcNeris','Épique','Collection du quai',
          'Les archers de la cité sans mémoire nouaient le fil en récitant chaque rue.','Néris-Vide'),
    Entree('livre','Registre de Scellérac','GrimoireOrven','Ancestral','Collection du quai',
          'Le gardien de l’Ancre a soustrait ces pages à l’oubli. Un nom réapparaît chaque nuit.','Scellérac'),
    Entree('ecu','Égide du Titan','BouclierTitan','Rare','Collection du quai',
          'Les cellules de sa face reprennent le tracé des grandes plaques de la carapace.','Guilde du flot'),
    Entree('bague','Anneau des seuils','BagueNyra','Épique','Collection du quai',
          'Nordévie dissimula la forme de sa première clé dans la monture de cet anneau.','Nordévie'),
    Entree('baton','Bâton des routes','BatonIdran','Légendaire','Collection du quai',
          'Sermendois en servait de repère aux caravanes qui suivaient les pas des Titans.','Sermendois'))
MODELES={'aube':'SK_RouteAube','marees':'SK_RouteMarees','phenix':'SK_RoutePhenix'}
COURSE={'aube':1.55,'marees':1.62,'phenix':1.7}
COULEUR={'Rare':(.38,.77,1.),'Épique':(.84,.51,1.),'Légendaire':(1.,.61,.14),'Inhabituel':(.37,.99,.67),'Ancestral':(1.,.46,.32)}

class Collection:
    def __init__(self,s):
        self.s=s
        self.enabled=False
        self.visible=None
        self.skin={}
        self.items={}
        self.pending=None
        self.actor=s.objects.get('Collection_Montre')
        self.camera=s.objects.get('Collection_Camera')
        self.back=s.objects.get('Collection_Fond')
        self.index=0
        self.timer=0.
        self.angle=18.
        self.zoom=1.
        self.spin=True
        self.clock=0.
        self.worn=''
        self.poignet=Poignet()
        self.en_main=None
        self.vue_erreur=None

    @staticmethod
    def modele(k):
        """Maillage de l'arme, le même au présentoir, en vue subjective et dans la main du Voyageur."""
        return INDEX[tuple(ARMES).index(k)].asset

    def ranger(self):
        if self.en_main is not None:
            self.actor.set_actor_hidden_in_game(True)
            self.actor.static_mesh_component.set_first_person_primitive_type(u.FirstPersonPrimitiveType.NONE)
            self.en_main=None

    def tenir(self,dt):
        # Le présentoir et la vue subjective sont exclusifs. Réutiliser le
        # maillage détaillé ne crée aucun acteur ou doublon dans la carte.
        if not self.actor or self.enabled or self.vue_erreur:return
        s=self.s
        k=self.worn
        if not k:return
        try:
            change=self.en_main!=k
            if change and not self.select(tuple(ARMES).index(k)):
                self.ranger()
                return
            v=s.pawn.get_velocity()
            inst=s.pawn.mesh.get_anim_instance()
            montage=inst.get_current_active_montage() if inst else None
            repos=0.
            if s.current and s.current[0]=='parler':
                role=s.current[1]
                repos=1. if s.guet.dernier==role and s.now<s.guet.fin else .42
            pose=self.poignet.avancer(dt,s.now,k,math.hypot(v.x,v.y),v.z,
                montage.get_name() if montage else '',inst.montage_get_position(montage) if montage else 0.,repos)
            camera=s.pc.player_camera_manager
            r=camera.get_camera_rotation()
            m=u.MathLibrary
            av,dr,haut=m.get_forward_vector(r),m.get_right_vector(r),m.get_up_vector(r)
            def monde(t):
                return av*t[0]+dr*t[1]+haut*t[2]
            # Réduire profondeur et taille dans la même proportion pour éviter
            # de traverser le chambranle lorsque le joueur longe un mur.
            profondeur=.49
            pos=camera.get_camera_location()+monde(pose.main)*profondeur
            rot=m.make_rot_from_zx(monde(pose.axe),monde(pose.tranchant))
            self.actor.set_actor_location_and_rotation(pos,rot,False,True)
            if change:
                self.en_main=k
                scale=pose.taille*profondeur
                self.actor.set_actor_scale3d(u.Vector(scale,scale,scale))
                self.actor.set_actor_enable_collision(False)
                self.actor.static_mesh_component.set_first_person_primitive_type(u.FirstPersonPrimitiveType.FIRST_PERSON)
                self.actor.set_actor_hidden_in_game(False)
        except Exception as exc:
            self.vue_erreur=str(exc)
            u.log_warning('OREA vue subjective '+str(exc))
            self.ranger()
    def equip(self,k,save=True):
        s=self.s
        if not s.game.unlocked(k):
            s.tell('À découvrir   ·   '+DROPS[SOURCES[k]][0]);return
        mesh=s.pawn.mesh
        if self.worn==k and mesh.skeletal_mesh_asset.get_name()==MODELES[k]:
            if save:s.tell('Déjà équipée    ·    '+ARMES[k])
            self.pending=None
            return
        inst=mesh.get_anim_instance()
        if save and inst and inst.get_current_active_montage():
            self.pending=k
            s.tell('Changement après la frappe')
            return
        name=MODELES[k]
        asset=self.skin.get(k)
        if not asset:
            asset=u.load_asset('/Game/Orea/Acteurs/'+name+'/'+name)
            self.skin[k]=asset
        if not asset or asset.get_editor_property('skeleton')!=mesh.skeletal_mesh_asset.get_editor_property('skeleton'):
            self.pending=None
            s.tell('Tenue indisponible')
            return
        self.pending=None
        if save and s.game.data['arme']!=k:
            def suite(ok,msg):
                s.tell(msg)
                if ok:self.porter(k,asset)
            s.demander('equip',k,suite=suite)
            return
        self.porter(k,asset)
    def porter(self,k,asset):
        """Tenue confirmée par le service. Une frappe commencée entre-temps se termine d'abord."""
        s=self.s
        mesh=s.pawn.mesh
        if mesh.skeletal_mesh_asset!=asset:
            inst=mesh.get_anim_instance()
            if inst and inst.get_current_active_montage():
                self.pending=k
                return
            mesh.set_skeletal_mesh_asset(asset)
        self.worn=k
        if s.running:s.pawn.character_movement.max_walk_speed=s.base_speed*COURSE[k]
    def inventory(self):
        s=self.s
        d=s.game.data
        lines=['A R S E N A L    /    '+str(sum(s.game.unlocked(k)for k in ARMES))+' sur 3','']
        for i,k in enumerate(ARMES):
            marker='   •' if d['arme']==k else ''
            lines.append(str(i+1)+'    '+ARMES[k]+marker)
            lines.append('      '+(INDEX[i].rang if s.game.unlocked(k) else INDEX[i].origine))
        lines+=['','B    Alterner     O    Examiner']
        goods=['S A C    /    '+str(d['sac']['or'])+' or','']
        for k,n in d['sac'].items():
            if k!='or':goods.append(f'{n:02d}      {k}')
        goods+=['','Banque    '+str(d['banque']['or'])+' or','I    Fermer']
        return ('\n'.join(lines),'\n'.join(goods))
    def controls(self,pressed):
        if self.pending:
            a=self.s.pawn.mesh.get_anim_instance()
            if a and not a.get_current_active_montage():
                self.equip(self.pending)
        keys=('One','Two','Three','NumPadOne','NumPadTwo','NumPadThree')
        for i,key in enumerate(keys):
            if key in pressed:self.equip(tuple(ARMES)[i%3]);return
        if 'B' in pressed:
            ks=[k for k in ARMES if self.s.game.unlocked(k)]
            self.equip(ks[(ks.index(self.s.game.data['arme'])+1)%len(ks)])
    def select(self,index):
        it=INDEX[index%len(INDEX)]
        asset=self.items.get(it.asset)
        if not asset:
            path='/Game/Orea/Reliques/'+it.asset+'/'+it.asset
            asset=u.load_asset(path)
            if not asset:return False
            self.items[it.asset]=asset
        self.index=index%len(INDEX)
        c=self.actor.static_mesh_component
        c.set_static_mesh(asset)
        self.zoom=1.
        self.spin=True
        self.angle=14.
        bounds=asset.get_bounds()
        self.origin=bounds.origin
        self.scale=68./max(1.,bounds.box_extent.z,bounds.box_extent.x,bounds.box_extent.y)
        return True
    def open(self):
        s=self.s
        self.ranger()
        if not self.actor or not self.camera or not self.select(tuple(ARMES).index(s.game.data['arme'])):
            s.tell('Galerie indisponible');return
        self.enabled=True
        self.camera.set_actor_location_and_rotation(u.Vector(-14780.,940.,8130.),u.Rotator(yaw=-90.,pitch=0.,roll=0.),False,True)
        s.pawn.character_movement.stop_movement_immediately()
        s.figer(True)
        self.actor.set_actor_hidden_in_game(False)
        if self.back:self.back.set_actor_hidden_in_game(False)
        s.regarder(self.camera,.2)
        s.overview=False;s.hidden=False;s.confirm=None
        self.timer=0.
        self.update(0,set(),set())
    def close(self):
        self.enabled=False
        s=self.s
        self.actor.set_actor_hidden_in_game(True)
        if self.back:self.back.set_actor_hidden_in_game(True)
        s.regarder(None,.18)
        s.figer(False)
        s.refresh=0.;s.last_text=None
        if s.ui:s.ui.badge(None)
    def update(self,dt,pressed,held):
        if 'O' in pressed or 'I' in pressed:
            self.close();return
        s=self.s
        if 'Tab' in pressed or 'Down' in pressed or 'Up' in pressed:
            self.select(self.index+(-1 if 'Up' in pressed or 'LeftShift' in held else 1))
        it=INDEX[self.index]
        if 'E' in pressed and it.cle in ARMES:
            self.equip(it.cle)
        if 'SpaceBar' in pressed:self.spin=not self.spin
        direction=('Right' in held)-('Left' in held)
        if direction:self.spin=False
        self.angle=(self.angle+dt*(21. if self.spin else 96.*direction))%360
        self.zoom=max(.6,min(2.4,self.zoom+.125*(('MouseScrollUp'in pressed)-('MouseScrollDown'in pressed))))
        r=math.radians(self.angle)
        f=self.scale*self.zoom
        a=self.actor
        # Le centre de la boîte du modèle reste fixe, même pour les armes asymétriques.
        o=self.origin
        pos=u.Vector(-14780.-f*(o.x*math.cos(r)-o.y*math.sin(r)),515.-f*(o.x*math.sin(r)+o.y*math.cos(r)),8130.-f*o.z)
        a.set_actor_scale3d(u.Vector(f,f,f))
        a.set_actor_location_and_rotation(pos,u.Rotator(yaw=self.angle,roll=0,pitch=0),False,True)
        self.timer-=dt
        if s.ui and (self.timer<=0. or pressed):
            self.timer=.18
            akey=s.game.data['arme']
            subtitle='Pièce exposée'
            info='Provenance\n'+it.origine
            if it.cle in ARMES:
                subtitle='Équipée' if akey==it.cle else 'E    Équiper' if s.game.unlocked(it.cle) else 'À débloquer'
                diff=(COURSE[it.cle]-COURSE[akey])*s.base_speed
                info+='\nCourse    %.2f m/s\nÉcart    %+.2f m/s'%(COURSE[it.cle]*s.base_speed/100,diff/100)
            elif it.cle in DROPS:
                subtitle='Trouvée' if it.cle in s.game.data['prises'] else 'À découvrir'
                info+='\nButin    '+str(DROPS[it.cle][3])+' or'
            rows=['']*len(s.ui.rows)
            rows[:6]=[it.nom,it.rang+'      /      '+subtitle,'Gauche et droite    Tourner     ·     Molette    Zoom','Tab   Suivant     Espace   Rotation auto     O   Fermer',
                'A E L Y R A     /     Galerie des reliques','P I È C E     %02d   /   %02d'%(self.index+1,len(INDEX))]
            rows[7]='Atelier de '+it.artisan+'\n\n'+fill(it.recit,25)+'\n\n'+it.rang
            rows[8]='\n\n\n\n'+info
            s.ui.render(rows);s.ui.badge(it.asset,COULEUR[it.rang])
            s.last_text=tuple(rows)

