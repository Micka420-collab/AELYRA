"""Oréa • brume basse, embruns, braises, poussière, pluie, éclaboussures, gouttes des toits et traces de pas.

Les acteurs sont déjà posés dans la carte par editor/astra_ambiance.py, cachés et à force nulle : sans ce
module, le quai reste tel quel. Le mouvement se calcule sur la carte graphique, donc ce code ne fait que
montrer, cacher et régler. Le temps qu'il fait appartient à orea_ciel.py : ce module en dessine la pluie.
"""
import math

PREFIXE='Ambiance_Astra'
FOYERS=('MaisonBrume','MaisonBraise','MaisonSauge')
NAPPES=3             # volumes de brouillard posés au ras du quai
# Force du brouillard d'une nappe au sol, à pleine brume. Le rayon d'une nappe compte pour 1 : avec 16 m, cela
# fait 0,025 par mètre, la valeur relevée sur l'image du quai. Elle voile un tiers du décor à 20 mètres.
NAPPE_PLEINE=.40
RESERVE=6            # traces de pas posées dans la carte
DUREE=.70            # s que dure une trace
CADENCE=1./12.       # s entre deux réglages du décor ; les traces de pas suivent chaque image

# Part des cartes dessinées par profil, puis traces de pas simultanées. « ultra » s'appelle Épique dans le jeu.
REGLAGES={
    'Faible':     dict(Brume=.35,Nappe=0., Embruns=0., Braises=.50,Poussiere=0., Gouttes=.35,Pluie=.35,Eclats=0., Pas=2),
    'Moyen':      dict(Brume=.55,Nappe=1., Embruns=.45,Braises=.75,Poussiere=.45,Gouttes=.60,Pluie=.55,Eclats=.45,Pas=3),
    'Élevé':      dict(Brume=.80,Nappe=1., Embruns=.75,Braises=1., Poussiere=.75,Gouttes=.85,Pluie=.80,Eclats=.75,Pas=5),
    'Épique':     dict(Brume=1.,Nappe=1., Embruns=1., Braises=1., Poussiere=1., Gouttes=1., Pluie=1., Eclats=1., Pas=6),
    'Cinématique':dict(Brume=1.,Nappe=1., Embruns=1., Braises=1., Poussiere=1., Gouttes=1., Pluie=1., Eclats=1., Pas=6),
}
# Couleur propre de ce que le pied soulève, avant la lumière du moment.
TERRE,PIERRE,BOIS=(.62,.46,.31),(.60,.60,.62),(.60,.50,.39)
MIDI=dict(sun=3.66,sky=2.,sun_color=(.8,.9,1.),sky_color=(1.,1.,1.),fog_color=(.285,.406,.566))


def etiquette(nom,i=None):
    return PREFIXE+nom+('' if i is None else '_'+str(i))


def borne(v):
    return min(1.,max(0.,v))


def doux(a,b,v):
    t=borne((v-a)/(b-a))
    return t*t*(3.-2.*t)


# Ce que montre le ciel -----------------------------------------------------------------------------
def voile(ciel):
    """Couleur d'un voile d'eau dans la lumière du moment.

    La brume du ciel en est déjà la réponse, de jour comme de nuit. Le soleil et le ciel l'éclairent un peu.
    """
    v={**MIDI,**ciel}
    return tuple(.90*f+.045*v['sun']*s+.030*v['sky']*c
                 for f,s,c in zip(v['fog_color'],v['sun_color'],v['sky_color']))


def rayon(ciel):
    """Couleur d'un grain de poussière en plein soleil."""
    v={**MIDI,**ciel}
    return tuple(.60*v['sun']*s+.03*v['sky']*c for s,c in zip(v['sun_color'],v['sky_color']))


def clarte(c):
    return .2126*c[0]+.7152*c[1]+.0722*c[2]


def axe(tangage,cap):
    """Direction d'un acteur Unreal d'après sa rotation en degrés."""
    t,c=math.radians(tangage),math.radians(cap)
    return math.cos(t)*math.cos(c),math.cos(t)*math.sin(c),math.sin(t)


# Forces, de 0 à 1 ----------------------------------------------------------------------------------
def force_brume(brume,heure,mouille,pluie,vent):
    """Le banc du large, l'aube, puis la vapeur d'un sol qui sèche. Le vent la disperse."""
    aube=doux(4.2,5.6,heure)*(1.-doux(7.2,9.,heure))
    # Un souffle au ras des pavés : plus fort, il blanchirait le sol mouillé, qui doit rester sombre.
    vapeur=.16*mouille*(1.-borne(pluie/.4))
    return borne(max(brume,.50*aube,vapeur)*(1.15-.45*vent)*(1.-.45*pluie))


def force_nappe(brume,heure,mouille,pluie,vent):
    """Un peu d'air entre les plans à toute heure, et la vraie nappe quand la brume monte."""
    return max(.15*(1.-.45*pluie),force_brume(brume,heure,mouille,pluie,vent))


def force_embruns(vent,pluie):
    return borne(1.45*(vent-.20))*(1.-.35*pluie)


def force_poussiere(jour,mouille,brume):
    """Des grains visibles seulement en plein soleil, sur un sol sec."""
    return doux(.18,.75,jour)*(1.-borne(2.*mouille))*(1.-.8*brume)


def trace(sol,force,mouille):
    """Ce que soulève un pas : ('Eau' ou 'Poussiere', force), ou None s'il ne laisse rien."""
    if mouille>.12:return 'Eau',borne(.25+.75*force)*borne(.30+.90*mouille)*(.75 if sol=='Terre' else 1.)
    seuil,part={'Terre':(.38,1.),'Bois':(.86,.55)}.get(sol,(.80,.75))
    if force<=seuil:return None
    return 'Poussiere',part*(.35+.65*borne((force-seuil)/(1.-seuil)))


# Le moteur -----------------------------------------------------------------------------------------
class Voile:
    """Un acteur posé et son matériau. N'écrit que ce qui change, et ne coûte rien une fois caché."""
    def __init__(self,u,acteur):
        self.u,self.acteur=u,acteur
        self.composant=acteur.static_mesh_component
        self.source=self.composant.get_material(0)
        self.matiere=self.composant.create_dynamic_material_instance(0,self.source)
        if not self.matiere:raise RuntimeError('Matériau absent')
        self.depart=acteur.get_actor_location()
        self.visible=None
        self.envoyes={}
        self.ecrits=0
        self.montrer(False)

    def montrer(self,oui):
        if oui!=self.visible:
            self.acteur.set_actor_hidden_in_game(not oui)
            self.visible=oui

    def nombre(self,nom,v,ecart=.012):
        avant=self.envoyes.get(nom)
        # Les deux bouts de l'échelle partent toujours, sinon un effet resterait à un centième près.
        if avant is not None and (v==avant or abs(v-avant)<ecart and v not in (0.,1.)):return
        self.matiere.set_scalar_parameter_value(nom,v)
        self.envoyes[nom]=v
        self.ecrits+=1

    def couleur(self,nom,c,ecart=.02):
        avant=self.envoyes.get(nom)
        if avant is not None and max(abs(a-b) for a,b in zip(c,avant))<=ecart*max(.05,*avant):return
        self.matiere.set_vector_parameter_value(nom,self.u.LinearColor(*c,1.))
        self.envoyes[nom]=c
        self.ecrits+=1

    def rendre(self):
        """Remet l'acteur comme la carte l'avait posé."""
        self.montrer(False)
        self.composant.set_material(0,self.source)
        self.acteur.set_actor_location(self.depart,False,True)


class Nappe:
    """Un volume de brouillard du moteur. Même usage qu'un voile : sa force suit l'air du quai.

    Des cartes de brume poussées à cette densité font des taches blanches. Le volume, lui, est calculé dans
    chaque pixel : il reste égal partout et s'épaissit avec la distance. Le moteur l'éclaire seul.
    """
    def __init__(self,u,acteur):
        self.acteur=acteur
        self.composant=acteur.get_component_by_class(u.LocalFogVolumeComponent)
        if not self.composant:raise RuntimeError('Volume de brouillard absent')
        self.depart=acteur.get_actor_location()
        self.visible,self.valeurs,self.envoye,self.ecrits=None,dict(Force=0.,Densite=1.),None,0
        self.montrer(False)

    montrer=Voile.montrer

    def nombre(self,nom,v,ecart=.012):
        self.valeurs[nom]=v
        voulu=NAPPE_PLEINE*self.valeurs['Force']*self.valeurs['Densite']
        if self.envoye is None or voulu!=self.envoye and (abs(voulu-self.envoye)>=ecart*NAPPE_PLEINE or not voulu):
            self.composant.set_height_fog_extinction(voulu)
            self.envoye=voulu
            self.ecrits+=1

    def couleur(self,*_):pass

    def rendre(self):
        self.montrer(False)


class Effets:
    """Tous les effets légers du port pendant une partie."""
    def __init__(self,s):
        import unreal as u
        self.u,self.s=u,s
        self.voiles={}
        self.forces={}
        self.absents=[]
        self.temps=0.
        self.ferme=False
        self.total=0
        self.suivant=0
        self.places=RESERVE
        self.teinte=voile({})
        self.ages={}
        noms=['Brume','Embruns','Poussiere','Gouttes','Pluie','Eclats',*('Braises_'+k for k in FOYERS),
              *('Nappe_'+str(i) for i in range(NAPPES)),*('Pas_'+str(i) for i in range(RESERVE))]
        for nom in noms:
            acteur=s.objects.get(PREFIXE+nom)
            if acteur is None:
                self.absents.append(nom)
                continue
            try:self.voiles[nom]=(Nappe if nom.startswith('Nappe') else Voile)(u,acteur)
            except Exception as exc:
                self.absents.append(nom)
                u.log_warning('Astra • effet '+nom+' laissé de côté • '+str(exc)[:80])
        # Une seule pluie à la fois : les filets posés dans la carte ne servent plus que si celle-ci manque.
        s.ciel.filets='Pluie' not in self.voiles
        soleil=s.objects.get('Ciel_Soleil')
        if soleil is not None and 'Poussiere' in self.voiles:
            r=soleil.get_actor_rotation()
            self.voiles['Poussiere'].couleur('Soleil',axe(r.pitch,r.yaw),0.)

    def _regler(self,nom,dt,cible,densite,vent=None,teinte=None):
        """Fait glisser un effet vers sa force, et le cache dès qu'il ne se voit plus."""
        v=self.voiles.get(nom)
        if v is None:return
        if densite<=0.:cible=0.
        avant=self.forces.get(nom,0.)
        force=avant+(cible-avant)*min(1.,1.6*dt)
        if abs(force-cible)<.006:force=cible
        self.forces[nom]=force
        v.montrer(force>.004)
        if not v.visible:return
        v.nombre('Force',force)
        v.nombre('Densite',densite)
        if vent is not None:v.nombre('Vent',vent,.03)
        if teinte is not None:v.couleur('Teinte',teinte)

    def avancer(self,dt,air,grade='Épique'):
        if self.ferme:return
        for nom in [n for n,age in self.ages.items() if age is not None]:
            age=self.ages[nom]+dt
            v=self.voiles[nom]
            if age>=DUREE:
                self.ages[nom]=None
                v.montrer(False)
            else:
                self.ages[nom]=age
                v.nombre('Age',age,0.)
        self.temps+=dt
        if self.temps<CADENCE:return
        dt,self.temps=self.temps,0.
        s,ciel=self.s,self.s.ciel
        r=REGLAGES.get(grade,REGLAGES['Épique'])
        self.places=r['Pas']
        pos=s.pawn.get_actor_location()
        x,y=pos.x*.01,-pos.y*.01
        dedans=bool(s.indoor)
        self.teinte=teinte=voile(ciel.last)
        midi=ciel.base.get('sun') or MIDI['sun']
        jour=ciel.last.get('sun',midi)/midi
        self._regler('Brume',dt,0. if dedans else force_brume(air.brume,ciel.clock.hour,air.mouille,air.pluie,air.vent),
                     r['Brume'],None,teinte)
        nappe=0. if dedans else force_nappe(air.brume,ciel.clock.hour,air.mouille,air.pluie,air.vent)
        for i in range(NAPPES):self._regler('Nappe_'+str(i),dt,nappe,r['Nappe'])
        # Le bord du quai est au nord de l'estacade : plus loin que vingt-cinq mètres, l'écume ne se voit plus.
        pres=not dedans and y<7. and -196.<x<-106.
        self._regler('Embruns',dt,force_embruns(air.vent,air.pluie) if pres else 0.,r['Embruns'],air.vent,
                     tuple(1.6*c for c in teinte))
        allee=not dedans and -178.<x<-134. and -4.<y<8.5
        self._regler('Poussiere',dt,force_poussiere(jour,air.mouille,air.brume) if allee else 0.,r['Poussiere'],None,
                     rayon(ciel.last))
        # La file de gouttes s'éclaircit pendant que le toit sèche, au lieu de pâlir d'un bloc.
        reste=0. if dedans else borne(air.gouttiere)
        self._regler('Gouttes',dt,1. if reste>.03 else 0.,r['Gouttes']*doux(0.,.8,reste),None,
                     tuple(1.9*c for c in teinte))
        # L'atelier et la collection ont leur propre scène, où il ne pleut pas.
        dehors=not dedans and not any(getattr(getattr(s,k,None),'enabled',False) for k in ('atelier','collection'))
        averse=doux(.05,.9,air.pluie) if dehors else 0.
        self._regler('Pluie',dt,1. if averse>0. else 0.,r['Pluie']*averse,air.vent,tuple(3.1*c for c in teinte))
        self._regler('Eclats',dt,1. if averse>0. else 0.,r['Eclats']*averse,None,tuple(3.5*c for c in teinte))
        for k in FOYERS:
            v=self.voiles.get('Braises_'+k)
            if v:
                ecart=math.hypot(v.depart.x*.01-x,-v.depart.y*.01-y)
                self._regler('Braises_'+k,dt,1. if ecart<15. else 0.,r['Braises'])

    def pas(self,lieu,sol,force,mouille):
        """Un contact de pied. « lieu » est en unités Unreal, à la cheville ou au sol."""
        if self.ferme:return
        self.total+=1
        quoi=trace(sol,force,mouille)
        if quoi is None:return
        libres=[n for n in ('Pas_'+str(i) for i in range(self.places)) if n in self.voiles]
        if not libres:return
        nom=libres[self.suivant%len(libres)]
        self.suivant+=1
        v=self.voiles[nom]
        # La cheville est à une dizaine de centimètres de la semelle : le bas de la capsule dit où est le sol.
        pion=self.s.pawn
        sous=pion.get_actor_location().z-pion.capsule_component.get_scaled_capsule_half_height()
        z=sous if abs(lieu.z-sous)<32. else lieu.z-9.
        v.acteur.set_actor_location(self.u.Vector(lieu.x,lieu.y,z+1.),False,True)
        eau=quoi[0]=='Eau'
        lum=1.7*clarte(self.teinte)
        propre={'Terre':TERRE,'Bois':BOIS}.get(sol,PIERRE)
        v.nombre('Eau',1. if eau else 0.)
        v.nombre('Force',quoi[1])
        v.couleur('Teinte',tuple(1.6*c for c in self.teinte) if eau else tuple(lum*c for c in propre))
        v.nombre('Age',0.,0.)
        self.ages[nom]=0.
        v.montrer(True)

    def bilan(self):
        return dict(presents=len(self.voiles),absents=list(self.absents),
                    visibles=sorted(n for n,v in self.voiles.items() if v.visible),
                    pas=self.total,reglages=sum(v.ecrits for v in self.voiles.values()))

    def fermer(self,monde_fini=False):
        """Rend chaque acteur comme la carte l'avait posé. Un monde détruit a déjà emporté les siens."""
        if self.ferme:return
        self.ferme=True
        self.s.ciel.filets=True
        if not monde_fini:
            for nom,v in self.voiles.items():
                try:v.rendre()
                except Exception as exc:self.u.log_warning('Astra • effet '+nom+' déjà fini • '+str(exc)[:80])
        self.voiles.clear()
        self.ages.clear()
