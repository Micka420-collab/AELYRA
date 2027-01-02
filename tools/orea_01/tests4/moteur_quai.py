"""Doublure du moteur pour jouer une partie entière hors d'Unreal.

Ce n'est pas Unreal : elle ne reproduit que les contrats dont dépend le code du quai. Tout ce qui n'est pas
écrit ici lève une erreur, pour qu'un appel nouveau soit regardé au lieu de passer inaperçu.
  - set_ignore_move_input et set_ignore_look_input sont des compteurs ;
  - la caméra, le curseur et le mode de saisie gardent leur dernière valeur ;
  - une propriété de type structure rend une vue sur la valeur du composant, pas une copie.
"""
import math
import tempfile
from types import SimpleNamespace as N

import faux_unreal

journal=[]


def log(m):journal.append(('info',str(m)))
def log_warning(m):journal.append(('avis',str(m)))
def log_error(m):journal.append(('erreur',str(m)))


# Valeurs ----------------------------------------------------------------------------------------
class Vector:
    def __init__(self,x=0.,y=0.,z=0.):self.x,self.y,self.z=float(x),float(y),float(z)
    def __add__(a,b):return Vector(a.x+b.x,a.y+b.y,a.z+b.z)
    def __sub__(a,b):return Vector(a.x-b.x,a.y-b.y,a.z-b.z)
    def __mul__(a,k):return Vector(a.x*k,a.y*k,a.z*k)
    def __iter__(self):return iter((self.x,self.y,self.z))
    def __repr__(self):return f'V({self.x:.1f},{self.y:.1f},{self.z:.1f})'


class Rotator:
    def __init__(self,roll=0.,pitch=0.,yaw=0.):self.roll,self.pitch,self.yaw=roll,pitch,yaw


class Vector2D:
    def __init__(self,x=0.,y=0.):self.x,self.y=x,y


class Vector4:
    def __init__(self,x=0.,y=0.,z=0.,w=0.):self.x,self.y,self.z,self.w=x,y,z,w


class LinearColor:
    def __init__(self,r=0.,g=0.,b=0.,a=1.):self.r,self.g,self.b,self.a=r,g,b,a


class Objet:
    def __init__(self,**p):self.p=p
    def set_editor_property(self,k,v):self.p[k]=v
    def get_editor_property(self,k):return self.p[k]


class Margin(Objet):pass
class Anchors(Objet):pass
class SlateColor(Objet):pass
class GameViewportWidgetSlot(Objet):pass
class Key(Objet):pass


class Enumeration:
    def __init__(self,nom):self.nom=nom
    def __getattr__(self,k):
        if k.startswith('_'):raise AttributeError(k)
        return self.nom+'.'+k


for _nom in ('TextJustify','SlateVisibility','VerticalAlignment','HorizontalAlignment','CollisionResponseType',
             'CollisionChannel','CollisionEnabled','FirstPersonPrimitiveType','AttachmentRule','PhysBodyOp',
             'TraceTypeQuery','DrawDebugTrace'):
    globals()[_nom]=Enumeration(_nom)


# Interface --------------------------------------------------------------------------------------
class Widget(Objet):
    def __init__(self):
        super().__init__(font=Objet())
        self.texte=self.visibilite=self.contenu=self.part=None
    def set_text(self,t):self.texte=t
    def set_visibility(self,v):self.visibilite=v
    def set_content(self,w):self.contenu=w
    def set_percent(self,p):self.part=p
    def _reglage(self,*a):pass
    set_font=set_color_and_opacity=set_padding=set_brush_color=set_fill_color_and_opacity=_reglage
    set_vertical_alignment=set_horizontal_alignment=set_render_opacity=set_brush_from_texture=_reglage


class Border(Widget):pass
class TextBlock(Widget):pass
class ProgressBar(Widget):pass
class Image(Widget):pass


class GameViewportSubsystem:
    def __init__(self):self.poses=[]
    def add_widget(self,w,fente):
        self.poses.append(w)
        return True
    def is_widget_added(self,w):return w in self.poses
    def remove_widget(self,w):self.poses.remove(w)


VUE=GameViewportSubsystem()
PLANCHES={}


def get_engine_subsystem(classe):return VUE
def load_class(parent,chemin):
    nom=chemin.rpartition('.')[2].removesuffix('_C')
    return nom if nom in PLANCHES else None
def new_object(classe,outer=None):
    return faux_unreal.Planche(PLANCHES[classe],[]) if isinstance(classe,str) else classe()


# Ressources, composants et acteurs ----------------------------------------------------------------
class Asset(Objet):
    def __init__(self,chemin):
        super().__init__(skeleton='squelette',static_materials=[])
        self.chemin=chemin
    def get_name(self):return self.chemin.split('/')[-1]
    def get_play_length(self):return 2.
    def get_bounds(self):return N(origin=Vector(0,0,10),box_extent=Vector(10,10,30))


ABSENTS=set()
_assets={}


def load_asset(chemin):
    return None if chemin in ABSENTS else _assets.setdefault(chemin,Asset(chemin))


# Dossier Content du projet. Vide par défaut : les sons d'Astra n'y sont pas, et le quai s'ouvre sans eux.
CONTENU=tempfile.gettempdir()+'/orea-sans-contenu'


class Paths:
    project_content_dir=staticmethod(lambda:CONTENU)
    convert_relative_path_to_full=staticmethod(lambda chemin:chemin)


class EditorAssetLibrary:
    """Pendant une partie, l'éditeur refuse de répondre : « The Editor is currently in a play mode »."""
    @staticmethod
    def does_asset_exist(chemin):
        log_error('EditorAssetLibrary appelée pendant une partie')
        return False


class Component(Objet):
    def __init__(self,**p):
        super().__init__(**p)
        self.visible,self.cache,self.montage=True,False,None
        self.static_mesh,self.skeletal_mesh_asset=Asset('vide'),Asset('SK_Origine')
        self.anime=self.blocage=None
        self.rythme=1.
        self.os={}
    def is_visible(self):return self.visible
    def set_visibility(self,v,enfants=False):self.visible=v
    def set_hidden_in_game(self,v,enfants=False):self.cache=v
    def set_static_mesh(self,m):
        self.static_mesh=m
        return True
    def set_skeletal_mesh_asset(self,m):self.skeletal_mesh_asset=m
    def get_anim_instance(self):return self
    def get_current_active_montage(self):return self.montage
    def montage_get_position(self,m):return .1
    def play_animation(self,a,boucle):self.anime=(a.get_name() if a else None,boucle)
    def set_play_rate(self,v):self.rythme=v
    def get_num_materials(self):return 0
    def get_socket_location(self,os):return Vector(*self.os.get(os,Vector()))
    def set_collision_response_to_all_channels(self,r):self.blocage=r
    def _reglage(self,*a):pass
    set_collision_response_to_channel=set_collision_enabled=set_position=play=stop=_reglage
    hide_bone_by_name=set_first_person_primitive_type=_reglage


class SpringArmComponent(Component):
    def __init__(self):
        super().__init__()
        self.target_arm_length=400.
        self._decalage=Vector(0.,12.,30.)
    @property
    def socket_offset(self):return self._decalage
    @socket_offset.setter
    def socket_offset(self,v):self._decalage.x,self._decalage.y,self._decalage.z=v


class CameraComponent(Component):
    field_of_view=90.
    def set_field_of_view(self,v):self.field_of_view=v


class Lampe(Component):
    def __getattr__(self,k):
        if not k.startswith('set_'):raise AttributeError(k)
        nom=k[4:].replace('fog_inscattering_color','fog_inscattering_luminance')
        if nom not in self.p:raise AttributeError(k)
        return lambda v,*a:self.p.__setitem__(nom,v)


class PointLightComponent(Lampe):pass
class DirectionalLightComponent(Lampe):pass
class SkyLightComponent(Lampe):pass
class ExponentialHeightFogComponent(Lampe):pass
class VolumetricCloudComponent(Lampe):pass
class WidgetComponent(Component):
    def get_name(self):return 'LifeBar'


class Actor(Objet):
    def __init__(self,tag='',x=0.,y=0.,z=0.):
        super().__init__(tags=[tag])
        self.tag=tag
        self.lieu,self.cap=Vector(x,y,z),Rotator()
        self.cache,self.solide,self.valide=False,True,True
        self.static_mesh_component=Component()
        self.skeletal_mesh_component=Component(animation_data=Objet(anim_to_play=Asset('Repos')))
        self.composants={}
    def get_actor_location(self):return Vector(*self.lieu)
    def get_actor_rotation(self):return self.cap
    def set_actor_location(self,p,*a):self.lieu=p
    def set_actor_rotation(self,r,*a):self.cap=r
    def set_actor_location_and_rotation(self,p,r,*a):self.lieu,self.cap=p,r
    def set_actor_scale3d(self,v):self.echelle=v
    def set_actor_hidden_in_game(self,v):self.cache=v
    def set_actor_enable_collision(self,v):self.solide=v
    def get_actor_label(self):return self.tag
    def get_path_name(self):return MONDE.chemin+':PersistentLevel.'+self.tag
    def get_component_by_class(self,c):return self.composants.get(c) or self.composants.setdefault(c,c())
    def get_components_by_class(self,c):return [w for k,w in self.composants.items() if k is c]
    def attach_to_component(self,*a):pass
    def set_actor_relative_rotation(self,*a):pass


class Character(Actor):
    def __init__(self,tag,x=0.,y=0.,z=0.,classe='BP_Joueur_C',vie=10.):
        super().__init__(tag,x,y,z)
        self.p.update({'Current HP':vie,'Max HP':10.})
        self.mesh=Component()
        self.character_movement=N(max_walk_speed=436.,stop_movement_immediately=lambda:None,is_falling=lambda:False)
        self.capsule_component=N(get_scaled_capsule_half_height=lambda:96.)
        self.classe,self.saisie,self.elans,self.vitesse=classe,True,[],Vector()
        self.barre=self.composants[WidgetComponent]=WidgetComponent()
    @property
    def current_hp(self):return self.p['Current HP']
    def apply_damage(self,d,*a):self.p['Current HP']=max(0.,min(10.,self.current_hp-d))
    def get_class(self):return N(get_name=lambda:self.classe)
    def get_velocity(self):return Vector(*self.vitesse)
    def has_authority(self):return True
    def get_actor_forward_vector(self):
        a=math.radians(self.cap.yaw)
        return Vector(math.cos(a),math.sin(a),0.)
    def disable_input(self,pc):self.saisie=False
    def enable_input(self,pc):self.saisie=True
    def launch_character(self,v,*a):self.elans.append(v)
    def jump(self):pass
    def stop_jumping(self):pass


class Joueur:
    """Contrôleur. Le compteur descend jusqu'à zéro, comme dans APlayerController."""
    def __init__(self):
        self.deplacement=self.regard=0
        self.camera=None
        self.show_mouse_cursor=False
        self.mode='jeu'
        self.tenues,self.frappees=set(),set()
        self.player_camera_manager=N(get_camera_rotation=Rotator,get_camera_location=Vector)
    def set_ignore_move_input(self,v):self.deplacement=max(0,self.deplacement+(1 if v else -1))
    def set_ignore_look_input(self,v):self.regard=max(0,self.regard+(1 if v else -1))
    def set_view_target_with_blend(self,a,fondu=0.):self.camera=a
    def is_input_key_down(self,k):return k.p['key_name'] in self.tenues
    def was_input_key_just_pressed(self,k):return k.p['key_name'] in self.frappees
    def line_of_sight_to(self,a):return True
    def get_control_rotation(self):return Rotator()


class World:
    def __init__(self,chemin='/Game/Orea/UEDPIE_0_L_Quai.L_Quai'):
        self.chemin,self.acteurs=chemin,[]
    def get_path_name(self):return self.chemin
    def get_name(self):return self.chemin.split('.')[-1]


MONDE=PC=HEROS=None
EN_JEU=True
SOURIS=Vector2D(5.,5.)


class LevelEditorSubsystem:
    def is_in_play_in_editor(self):return EN_JEU
class UnrealEditorSubsystem:
    def get_game_world(self):return MONDE
def get_editor_subsystem(classe):return classe()


class Son:
    """Composant audio. Un son qui se détruit seul n'est plus utilisable une fois coupé."""
    def __init__(self,nom='',lieu=None,volume=None,hauteur=1.,debut=0.,reglage=None,seul=True):
        self.nom,self.lieu,self.volume,self.hauteur,self.debut=nom,lieu,volume,hauteur,debut
        self.reglage,self.seul,self.arrete,self.valide=reglage,seul,False,True
    def _vif(self):
        if not self.valide:raise RuntimeError('composant détruit : '+self.nom)
    def set_volume_multiplier(self,v):
        self._vif()
        self.volume=v
    def is_playing(self):
        self._vif()
        return not self.arrete
    def stop(self):
        self._vif()
        self.arrete=True
    def finir(self):
        """Le moteur arrive au bout du son, ou le reprend."""
        self.arrete=True
        self.valide=not self.seul


SONS=[]      # ce qui se garde en main
BREFS=[]     # ce qui part et finit seul


class GameplayStatics:
    @staticmethod
    def get_all_actors_of_class(w,c):return [a for a in w.acteurs if isinstance(a,c)]
    @staticmethod
    def get_player_controller(w,i):return PC
    @staticmethod
    def get_player_character(w,i):return HEROS
    @staticmethod
    def is_game_paused(w):return False
    @staticmethod
    def spawn_sound2d(monde,son,volume_multiplier=1.):
        SONS.append(Son(son.get_name(),None,volume_multiplier))
        return SONS[-1]
    @staticmethod
    def spawn_sound_at_location(monde,son,lieu,rotation=None,volume_multiplier=1.,hauteur=1.,debut=0.,
                                reglage=None,concurrence=None,seul=True):
        SONS.append(Son(son.get_name(),Vector(*lieu),volume_multiplier,hauteur,debut,reglage,seul))
        return SONS[-1]
    @staticmethod
    def play_sound_at_location(monde,son,lieu,rotation,volume=1.,hauteur=1.,debut=0.,reglage=None):
        BREFS.append(Son(son.get_name(),Vector(*lieu),volume,hauteur,debut,reglage))


AFFICHES=[]


class HitResult:
    """Résultat d'un tracé. Le rang des champs suit BreakHitResult, lu dans les en-têtes de la 5.9."""
    def __init__(self,z,maillage,materiau,face=0):
        self.z,self.face=z,face
        self.composant=N(static_mesh=Asset(maillage),
                         get_material_from_collision_face_index=lambda i:(Asset(materiau) if materiau else None,0))
    def to_tuple(self):
        lieu=Vector(0,0,self.z)
        return (True,False,.5,30.,lieu,lieu,Vector(0,0,1),Vector(0,0,1),None,None,self.composant,'','',0,0,self.face,
                lieu,lieu)


SOL=None     # f(x, y, haut, bas) rend un HitResult, ou None si rien n'est touché
TRACES=[]


class SystemLibrary:
    @staticmethod
    def line_trace_single(monde,haut,bas,canal,complexe,ignores,dessin,soi):
        TRACES.append((haut,bas,canal,complexe,tuple(ignores)))
        return SOL(haut.x,haut.y,haut.z,bas.z) if SOL else None
    @staticmethod
    def is_valid(o):
        """« valide » : True, False une fois détruit, None quand le moteur a repris sa mémoire. Relevé dans Unreal 5.9."""
        v=getattr(o,'valide',True)
        if v is None:raise TypeError("SystemLibrary: Failed to convert parameter 'object'")
        return o is not None and v
    @staticmethod
    def print_string(w,texte,*a):AFFICHES.append(texte)


class WidgetLibrary:
    @staticmethod
    def set_focus_to_game_viewport():pass
    @staticmethod
    def set_input_mode_game_and_ui_ex(pc,**k):pc.mode='menu'
    @staticmethod
    def set_input_mode_game_only(pc):pc.mode='jeu'


class WidgetLayoutLibrary:
    get_mouse_position_on_viewport=staticmethod(lambda w:SOURIS)
    get_viewport_size=staticmethod(lambda w:Vector2D(1920.,1080.))
    get_viewport_scale=staticmethod(lambda w:1.)


class MathLibrary:
    get_forward_vector=staticmethod(lambda r:Vector(1,0,0))
    get_right_vector=staticmethod(lambda r:Vector(0,1,0))
    get_up_vector=staticmethod(lambda r:Vector(0,0,1))
    make_rot_from_zx=staticmethod(lambda a,b:Rotator())


RAPPELS={}


def register_slate_post_tick_callback(f):
    poignee=object()
    RAPPELS[poignee]=f
    return poignee


def unregister_slate_post_tick_callback(poignee):del RAPPELS[poignee]
