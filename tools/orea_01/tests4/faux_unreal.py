"""Doublure du module unreal : juste assez pour faire vivre l'interface et compter ses écritures."""
import sys
import types
from types import SimpleNamespace as N


class Element:
    """Élément d'interface. Chaque appel est noté, et sa dernière valeur reste lisible."""
    def __init__(self,nom,journal):
        self.nom,self.journal,self.vu=nom,journal,{}

    def __getattr__(self,methode):
        if methode.startswith('__'):raise AttributeError(methode)
        def appel(*a):
            if methode=='get_dynamic_material':return self.vu.setdefault(methode,Element(self.nom+'/matière',self.journal))
            self.journal.append((self.nom,methode,a))
            self.vu[methode if len(a)<2 else (methode,a[0])]=a[-1]
        return appel


class Planche:
    """Instance d'un Widget Blueprint : seules ses variables se laissent lire."""
    def __init__(self,variables,journal):
        self.elements={n:Element(n,journal) for n in variables}
        self.visibilite=None

    def get_editor_property(self,nom):
        if nom not in self.elements:raise Exception('propriété absente : '+nom)
        return self.elements[nom]

    def set_visibility(self,v):self.visibilite=v


class Vue:
    def __init__(self):self.poses=[]
    def add_widget(self,w,fente):
        self.poses.append(w)
        return True
    def is_widget_added(self,w):return w in self.poses
    def remove_widget(self,w):self.poses.remove(w)


class Fente(dict):
    def set_editor_property(self,k,v):self[k]=v


def installer(planches,taille=(3040.,1507.),echelle=1507./1080.):
    """Pose la doublure dans sys.modules. « planches » donne les variables de chaque Widget Blueprint."""
    u=types.ModuleType('unreal')
    u.journal=[]
    u.avis=[]
    u.vue=Vue()
    u.acteurs=[]
    u.taille,u.echelle=taille,echelle
    u.SlateVisibility=N(HIT_TEST_INVISIBLE='visible',COLLAPSED='repli',HIDDEN='caché')
    u.Vector2D=lambda x=0.,y=0.:(x,y)
    u.LinearColor=lambda *c:tuple(c)
    u.SlateColor=lambda specified_color:specified_color
    u.Margin=lambda **k:k
    u.Anchors=lambda **k:k
    u.GameViewportWidgetSlot=Fente
    u.GameViewportSubsystem=u.Character=u.WidgetComponent=object
    u.get_engine_subsystem=lambda c:u.vue
    u.load_class=lambda o,chemin:chemin.rpartition('.')[2].removesuffix('_C') if chemin.rpartition('.')[2].removesuffix('_C') in planches else None
    u.new_object=lambda classe,outer=None:Planche(planches[classe],u.journal)
    u.load_asset=lambda chemin:None if 'Absent' in chemin else 'image '+chemin
    u.log=u.log_warning=u.log_error=u.avis.append
    u.SystemLibrary=N(is_valid=lambda x:x is not None)
    u.WidgetLayoutLibrary=N(get_viewport_size=lambda w:N(x=u.taille[0],y=u.taille[1]),get_viewport_scale=lambda w:u.echelle)
    u.GameplayStatics=N(get_all_actors_of_class=lambda w,c:u.acteurs)
    sys.modules['unreal']=u
    return u


def lieu(x,y,z=0.):return N(x=x*100.,y=-y*100.,z=z*100.)


class Garde:
    def __init__(self,nom,x,y):
        self.nom,self.p,self.mur,self.barre=nom,lieu(x,y),False,None
    def get_actor_label(self):return self.nom
    def get_actor_location(self):return self.p
    def get_components_by_class(self,c):return [N(set_visibility=lambda v:setattr(self,'barre',v))]


def session(**k):
    """Une partie en cours sur le quai, réduite à ce que lit l'interface."""
    s=N(world='monde',galerie=N(opened=False,active='Yin',actions={}),atelier=N(enabled=False),collection=N(enabled=False),
        portrait=False,hidden=False,overview=False,contexte=(None,''),until=0.,
        guet=N(piste=False,cible=lambda:('Sceau',(-143.,20.))),
        pawn=N(get_actor_location=lambda:lieu(-143.,0.),get_actor_rotation=lambda:N(yaw=-90.)),
        pc=N(get_control_rotation=lambda:N(yaw=-90.),line_of_sight_to=lambda a:not a.mur))
    for c,v in k.items():setattr(s,c,v)
    return s
