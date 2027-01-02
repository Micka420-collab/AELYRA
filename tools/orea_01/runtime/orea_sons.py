"""Oréa • bruits de pas, sons placés du port et pas lointain du Primordial.

La pluie et son volume restent à orea_ciel.py, la musique et les ambiances des autres zones à leur propre
module. Ici, tout est placé dans l'espace : un son vient d'un endroit du quai, faiblit avec la distance et
s'étouffe derrière un mur. La logique se lit et s'éprouve sans Unreal ; seul « Haut-parleur » parle au moteur.
"""
import math
import random
from pathlib import Path
from orea_port import Air   # le vent et le sol mouillé, communs aux sons et aux effets
from orea_vue import vivant

RACINE='/Game/Orea/Astra/Audio/'
# Nombre de variantes de chaque son. La synthèse, l'import et les essais lisent cette même table.
BANQUE={
    'Pas_Pierre':12,'Pas_Bois':12,'Pas_Terre':10,'Pas_Mouille':10,'Pas_Armure':10,
    'Reception_Pierre':3,'Reception_Bois':3,'Reception_Terre':3,
    'Ressac_Ponton':1,'Ressac_Quai':1,'Foyer':1,'Greement':1,
    'Bois_Corde':10,'Amarre':8,'Lanterne':8,'Goutte':10,'Cloche':2,
    'Primordial_Pas':3,'Primordial_Arret':1,
}
BOUCLES=('Ressac_Ponton','Ressac_Quai','Foyer','Greement')
# Distance de disparition en mètres, puis occlusion par les murs.
PORTEES={'Pas':(24.,False),'Detail':(30.,True),'Lieu':(60.,True),'Horizon':(400.,False)}
FAMILLE={'Pas':'Pas','Reception':'Pas','Bois':'Detail','Amarre':'Lieu','Lanterne':'Detail','Goutte':'Detail',
         'Foyer':'Detail','Greement':'Lieu','Ressac':'Lieu','Cloche':'Horizon','Primordial':'Horizon'}


def asset(nom,i=0):
    """Nom de l'asset d'une variante. Un son sans variante ne porte pas de numéro."""
    return 'S_Astra_'+nom+('' if BANQUE[nom]==1 else f'_{i+1:02d}')


def attenuation(nom):
    return 'ATT_Astra_'+FAMILLE[nom.partition('_')[0]]


# Le sol ------------------------------------------------------------------------------------------
# Les matériaux du quai disent ce qu'ils sont. L'ordre compte : « Prairie_terre » avant tout le reste.
MATIERES=(
    ('Terre',('prairie','terre','herbe','moss','fern','leaf','spring','sage','lichen','grass','flower','daisy',
              'lav','petal','champ','chemin','feuille','reed','olive','safran','epine')),
    ('Bois',('plank','oak','wood','bark','bois','tronc','lattes')),
    ('Pierre',('gneiss','limestone','pale','sand','rock','roche','bone','stone','moellon','granite','pave',
               'pierre','ardoise','chaux','ivory','ivoire','old','tour','brass','iron','gold','copper')),
)
MAILLAGES=(('Estacade','Bois'),('PromenadeNord','Bois'),('Maison','Bois'),('Banque','Bois'),('Salines','Bois'),
           ('Prairie','Terre'),('CiteHaute','Terre'),('Bassin','Terre'))


def surface(materiau,maillage=''):
    """Ce que le pied touche : 'Pierre', 'Bois' ou 'Terre'. Le matériau prime, puis le modèle."""
    nom=(materiau or '').lower()
    for sol,mots in MATIERES:
        if any(m in nom for m in mots):return sol
    for debut,sol in MAILLAGES:
        if debut in (maillage or ''):return sol
    return 'Pierre'


# Part que l'eau prend sur chaque sol détrempé : le bois et la terre gardent davantage leur propre voix.
EAU={'Pierre':.85,'Bois':.5,'Terre':.55}


# Les pieds ---------------------------------------------------------------------------------------
class Appui:
    """Un pied. Son contact est annoncé une fois, quand il redescend après s'être vraiment levé.

    La hauteur au repos s'apprend toute seule, donc le même code sert à tous les squelettes et à tous les
    clips, attaques comprises. Le contact se devine un trentième de seconde d'avance, pour que le son tombe
    avec le pied. Sur une marche ou une pente, le pied s'arrête plus haut : c'est alors son arrêt qui compte.
    """
    LEVE=6.5      # cm au-dessus du repos pour qu'un pied soit en l'air
    POSE=2.2      # cm au-dessus du repos pour qu'il touche
    REPIT=.17     # s entre deux contacts du même pied
    AVANCE=.034   # s d'anticipation au plus
    ARRET=40.     # cm/s de haut en bas, sous lesquels un pied revenu de l'air est posé

    def __init__(self):
        self.oublier()

    def oublier(self):
        self.repos=self.z=self.h=None
        self.pic=0.
        self.leve=self.vol=self.fige=False
        self.age=1.

    def lire(self,dt,z,base,lent=True):
        """Rend la hauteur dont le pied retombe, en cm, ou None sans contact.

        « z » est la hauteur du pied dans le monde, « base » celle du sol sous le héros, et « lent » dit que
        le pied n'avance plus avec le corps.
        """
        self.age+=dt
        h=z-base
        if self.z is None or dt<=0.:
            self.z,self.h=z,h
            if self.repos is None:self.repos=h
            return None
        # Vitesse vue du monde et vue du héros. La capsule monte une marche d'un coup : l'une des deux ne bouge
        # alors pas, et ce saut ne passe pas pour une descente.
        monde,relatif=(z-self.z)/dt,(h-self.h)/dt
        descente=max(monde,relatif)
        self.fige=abs(relatif)<.02
        self.z,self.h=z,h
        # Le repos descend aussitôt et remonte lentement : une pente ne le trompe pas longtemps.
        self.repos=min(h,self.repos+2.*dt)
        ecart=h-self.repos
        if ecart>=self.LEVE:
            self.leve=True
            self.pic=max(self.pic,ecart)
        # Le talon se lève pendant que la pointe reste au sol. Seul un pied qui a filé vers l'avant a volé.
        self.vol=self.vol or self.leve and not lent
        if not self.leve or not lent or self.age<self.REPIT:return None
        proche=descente<-8. and ecart+descente*min(dt,self.AVANCE)<=self.POSE
        arrete=self.vol and ecart<34. and min(abs(monde),abs(relatif))<self.ARRET
        if not (proche or arrete):return None
        pic,self.pic,self.age=self.pic,0.,0.
        self.leve=self.vol=False
        if arrete:self.repos=h
        return pic


class Cadence:
    """Pas déduits de la seule vitesse, quand les pieds ne se lisent pas : vue subjective, corps figé, images rares."""
    def __init__(self):
        self.phase=.6

    def avancer(self,dt,vitesse):
        if vitesse<25.:
            self.phase=.6
            return False
        self.phase+=dt*(1.55+.0028*vitesse)
        if self.phase<1.:return False
        self.phase%=1.
        return True


class Tirage:
    """Variantes tirées sans remise : on les entend toutes, et jamais deux fois la même de suite."""
    def __init__(self,graine=0):
        self.hasard=random.Random(graine)
        self.sacs={}
        self.derniers={}

    def tirer(self,nom,n):
        sac=self.sacs.setdefault(nom,[])
        if not sac:
            sac+=range(n)
            self.hasard.shuffle(sac)
            if n>1 and sac[-1]==self.derniers.get(nom):sac[0],sac[-1]=sac[-1],sac[0]
        i=self.derniers[nom]=sac.pop()
        return i


# Poids du pas, hauteur du son, part d'armure. Une voie absente marche comme le Voyageur.
ALLURES={'Kwang':(1.,.94,.55),'Yin':(.60,1.09,0.),'Voyageur':(.82,1.,.38)}
OS=('foot_l','foot_r')


def force_du_pas(vitesse,pic,poids):
    """Volume d'un pas : la vitesse d'abord, puis la hauteur dont le pied retombe."""
    allure=min(1.,max(0.,vitesse/560.))
    return poids*(.40+.42*allure+.18*min(1.,max(0.,(pic-6.)/26.)))


def force_de_reception(vz,poids):
    """Volume d'une réception selon la vitesse de chute en cm/s, sans dépasser l'unité."""
    return min(1.,poids*(.42+.58*min(1.,max(0.,(abs(vz)-220.)/700.))))


# Le port -----------------------------------------------------------------------------------------
class Lit:
    """Boucle tenue à un endroit. Points en mètres, dans le repère des règles : est, nord, altitude."""
    def __init__(self,son,point,gain,loi):
        self.son,self.point,self.gain,self.loi=son,point,gain,loi


class Semis:
    """Bruits isolés, au hasard des endroits et du temps, plus serrés quand la loi monte."""
    def __init__(self,son,points,attente,gain,loi,portee):
        self.son,self.points,self.attente,self.gain,self.loi,self.portee=son,points,attente,gain,loi,portee


BORD=-18.2   # au ras du garde-corps nord de l'estacade, côté vide
LITS=(
    Lit('Ressac_Ponton',(-173.,BORD,75.6),.92,lambda a:.72+.28*a.vent),
    Lit('Ressac_Ponton',(-147.,BORD,75.6),1.,lambda a:.72+.28*a.vent),
    Lit('Ressac_Ponton',(-122.,BORD,75.6),.92,lambda a:.72+.28*a.vent),
    Lit('Ressac_Quai',(-186.4,1.,75.),.95,lambda a:.70+.30*a.vent),
    Lit('Greement',(-179.,1.,90.),.80,lambda a:max(0.,1.7*a.vent-.45)),
    Lit('Foyer',(-167.3,16.4,78.9),.85,lambda a:1.),
    Lit('Foyer',(-155.5,17.4,78.9),.85,lambda a:1.),
    Lit('Foyer',(-127.6,16.2,78.9),.85,lambda a:1.),
)
ARCS=tuple((x,y,80.7) for x in (-146.5,-152.6,-159.8,-166.9) for y in (.25,4.2))
SEMIS=(
    Semis('Bois_Corde',((-184.,-8.,78.4),(-171.,-16.8,78.5),(-151.,-17.,78.5),(-129.,-16.6,78.5),
                        (-179.,1.4,84.),(-152.6,2.2,82.4),(-166.9,2.2,82.4)),(5.,13.),.80,
          lambda a:.45+.95*a.vent,28.),
    Semis('Amarre',((-177.,BORD,76.4),(-161.,BORD,76.4),(-139.,BORD,76.4),(-120.,BORD,76.4)),(9.,21.),.85,
          lambda a:.40+.95*a.vent,48.),
    Semis('Lanterne',ARCS,(6.,15.),.60,lambda a:max(.12,1.5*a.vent-.3),13.),
    Semis('Goutte',((-147.6,-1.5,78.5),(-158.,-2.2,78.5),(-166.7,-2.1,78.4),(-175.1,-3.4,78.4),(-157.,7.6,78.4),
                    (-140.,-10.5,78.4),(-154.8,-11.1,78.4)),(.22,.85),.55,lambda a:a.gouttiere,11.),
)
CLOCHE=(-175.2,2.7,90.5)      # lanterne haute du phare
COUPS={'Aube':1,'Crépuscule':1}
ESPACE=2.7                    # s entre deux coups
PRIMORDIAL=(6.,-2.,42.)       # sous la cité, au centre de la carapace

# Part des bruits isolés, nombre de boucles et couche d'armure de chaque profil graphique.
ECOUTE={'Faible':(.45,3,False),'Moyen':(.7,5,False),'Élevé':(1.,7,True),'Épique':(1.,8,True),
        'Cinématique':(1.15,8,True)}


class Cloche:
    """Le port sonne l'ouverture et la fermeture. Dans la brume, deux coups pour entrer, trois pour repartir."""
    REPIT=9.
    def __init__(self):
        self.phase=None
        self.brume=False
        self.file=[]
        self.calme=0.

    def avancer(self,dt,phase,brume):
        """Nombre de coups à frapper maintenant, 0 ou 1."""
        self.calme+=dt
        coups=0
        if phase!=self.phase:coups=COUPS.get(phase,0)
        self.phase=phase
        if self.brume and brume<.20:self.brume,coups=False,3
        elif not self.brume and brume>.55:self.brume,coups=True,2
        # Ce répit couvre aussi l'ouverture de la partie et une suite de coups en cours.
        if coups and self.calme>=self.REPIT:self.file=[ESPACE*i for i in range(coups)]
        if not self.file:return 0
        self.file=[t-dt for t in self.file]
        if self.file[0]>0.:return 0
        self.file.pop(0)
        self.calme=0.
        return 1


def abrite(s,x,y,z):
    """Sous un toit ou dans un écran à part : mêmes limites que la pluie de orea_ciel.py."""
    return bool(s.indoor or s.atelier.enabled or s.collection.enabled or (9.5<y<19. and abs(x+139.05)<5.4)
                or z<76. or z>86.)


# Le moteur ---------------------------------------------------------------------------------------
class HautParleur:
    """Seul endroit qui parle au son d'Unreal. Retient tout son assez long pour devoir être coupé."""
    def __init__(self,monde):
        import unreal as u
        self.u,self.monde=u,monde
        self.sons,self.reglages={},{}
        self.tenus=[]
        self.absents=set()
        # L'existence se lit sur le disque : EditorAssetLibrary refuse de répondre pendant une partie, et
        # load_asset écrirait un avertissement par son manquant.
        self.dossier=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/RACINE.removeprefix('/Game/')
        self.attente=[(nom,i) for nom,n in BANQUE.items() for i in range(n)]
        for nom in BANQUE:self.reglage(nom)

    def preparer(self):
        """Charge un son par image dès l'ouverture : aucun pas n'attend le disque."""
        if not self.attente:return
        self.charger(*self.attente.pop(0))
        if not self.attente and self.absents:
            self.u.log_warning('Astra • sons absents • '+', '.join(sorted(self.absents)))

    def lieu(self,p):
        return self.u.Vector(p[0]*100.,-p[1]*100.,p[2]*100.)

    def lire(self,cle):
        return self.u.load_asset(RACINE+cle) if (self.dossier/(cle+'.uasset')).is_file() else None

    def charger(self,nom,i=0):
        cle=asset(nom,i)
        if cle not in self.sons:
            self.sons[cle]=self.lire(cle)
            if not self.sons[cle]:self.absents.add(nom)
        return self.sons[cle]

    def reglage(self,nom):
        cle=attenuation(nom)
        if cle not in self.reglages:
            self.reglages[cle]=self.lire(cle)
            if not self.reglages[cle]:self.absents.add(cle)
        return self.reglages[cle]

    def pret(self,nom,i):
        """Le son et son atténuation. Sans elle, le son serait entendu partout au même niveau : il se tait."""
        reglage=self.reglage(nom)
        return (self.charger(nom,i),reglage) if reglage else (None,None)

    def bref(self,nom,i,lieu,volume,hauteur):
        """Son de moins d'une seconde, qui finit seul."""
        son,reglage=self.pret(nom,i)
        if son:
            self.u.GameplayStatics.play_sound_at_location(self.monde,son,lieu,self.u.Rotator(),volume,hauteur,0.,reglage)
        return bool(son)

    def tenir(self,nom,i,lieu,volume,hauteur=1.,debut=0.,boucle=False):
        """Son à garder en main, pour le régler ou le couper en fin de partie. Coupé, son composant disparaît."""
        son,reglage=self.pret(nom,i)
        if not son:return None
        c=self.u.GameplayStatics.spawn_sound_at_location(self.monde,son,lieu,self.u.Rotator(),volume,hauteur,debut,
                                                         reglage,None,True)
        if c and not boucle:self.tenus.append(c)
        return c

    def vivant(self,c):
        return vivant(c)

    def trier(self):
        self.tenus=[c for c in self.tenus if self.vivant(c) and c.is_playing()]

    def arreter(self,c):
        """Coupe un son. Son composant a pu finir ou disparaître avant."""
        try:
            if self.vivant(c):c.stop()
        except Exception as exc:self.u.log_warning('Astra • son déjà fini • '+str(exc)[:80])

    def couper(self):
        for c in self.tenus:self.arreter(c)
        self.tenus=[]


class Pas:
    """Bruits de pas du héros : pierre, bois, terre, sol mouillé, armure, saut et réception."""
    RARE=.09      # s entre deux images, au-delà desquelles un pied ne se suit plus
    FIGE=.25      # s de course sans qu'aucun pied ne bouge : la pose n'est plus calculée
    ENSEMBLE=.05  # s sous lesquelles deux pieds posés ne font qu'un son

    def __init__(self,s,sortie,tirage):
        self.s,self.sortie,self.tirage=s,sortie,tirage
        self.u=sortie.u
        self.pieds=[Appui(),Appui()]
        self.lieux=[None,None]
        self.cadence=Cadence()
        self.pion=self.corps=None
        self.air=False
        self.chute=self.silence=self.fige=0.
        self.cote=1
        self.total=0
        self.memo={}
        self.echo=None      # appelé à chaque contact : lieu, surface, force, mouillé

    def heros(self):
        """Corps visible du joueur et nom de sa voie."""
        g=self.s.galerie
        if g and g.active and g.actor:return g.actor.skeletal_mesh_component,g.active
        return self.s.pawn.mesh,None

    def sol(self,lieu):
        """Matière sous le pied, par le triangle touché."""
        u=self.u
        haut,bas=u.Vector(lieu.x,lieu.y,lieu.z+30.),u.Vector(lieu.x,lieu.y,lieu.z-60.)
        g=self.s.galerie
        ignores=[self.s.pawn]+([g.actor] if g and g.actor else [])
        hit=u.SystemLibrary.line_trace_single(self.s.world,haut,bas,u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,ignores,
                                              u.DrawDebugTrace.NONE,True)
        if not hit:return 'Pierre'
        champs=hit.to_tuple()
        composant,face=champs[10],champs[15]
        if not composant:return 'Pierre'
        rendu=composant.get_material_from_collision_face_index(face) if face>=0 else None
        if isinstance(rendu,tuple):rendu=rendu[0]
        maille=getattr(composant,'static_mesh',None)
        cle=(rendu.get_name() if rendu else '',maille.get_name() if maille else '')
        if cle not in self.memo:self.memo[cle]=surface(*cle)
        return self.memo[cle]

    def poser(self,lieu,force,voie,reception=False,mouille=0.,armure=True):
        """Joue un contact : la matière, l'eau s'il y en a, puis l'armure."""
        _,hauteur,plaques=ALLURES.get(voie,ALLURES['Voyageur'])
        sol=self.sol(lieu)
        def jeu(nom,f):
            self.sortie.bref(nom,self.tirage.tirer(nom,BANQUE[nom]),lieu,f,hauteur*self.tirage.hasard.uniform(.96,1.04))
        # Un pas sur sol mouillé est un pas entier, enregistré dans l'eau : il prend peu à peu la place du pas
        # sec, à puissance égale. Joués ensemble à plein, les deux talons s'entendraient l'un après l'autre.
        eau=EAU[sol]*mouille*math.pi/2 if mouille>.05 else 0.
        jeu(('Reception_' if reception else 'Pas_')+sol,force*math.cos(eau))
        if eau:jeu('Pas_Mouille',force*math.sin(eau))
        if armure and plaques:jeu('Pas_Armure',force*plaques)
        self.total+=1
        if self.echo:self.echo(lieu,sol,force,mouille)

    def oublier(self):
        for pied in self.pieds:pied.oublier()
        self.lieux=[None,None]
        self.fige=0.

    def lire(self,dt,corps,base,vitesse):
        """Pieds qui viennent de se poser, et la hauteur dont ils retombent."""
        poses=[]
        for i,(os,pied) in enumerate(zip(OS,self.pieds)):
            point=corps.get_socket_location(os)
            avant,self.lieux[i]=self.lieux[i],point
            lent=avant is None or dt<=0. or math.hypot(point.x-avant.x,point.y-avant.y)/dt<max(70.,.6*vitesse)
            pic=pied.lire(dt,point.z,base,lent)
            if pic is not None:poses.append((point,pic))
        court=vitesse>60. and all(p.fige for p in self.pieds)
        self.fige=self.fige+dt if court else 0.
        return poses

    def avancer(self,dt,mouille=0.,armure=True):
        s,u=self.s,self.u
        p=s.pawn
        corps,voie=self.heros()
        if p!=self.pion or corps!=self.corps:
            # Autre voie ou retour en jeu : rien de l'ancien corps ne compte.
            self.pion,self.corps=p,corps
            self.air,self.chute,self.silence=False,0.,0.
            self.oublier()
        self.silence=max(0.,self.silence-dt)
        v=p.get_velocity()
        vole=bool(p.character_movement.is_falling())
        poids=ALLURES.get(voie,ALLURES['Voyageur'])[0]
        centre=p.get_actor_location()
        base=centre.z-p.capsule_component.get_scaled_capsule_half_height()
        lieu=u.Vector(centre.x,centre.y,base)
        if vole:
            if not self.air and v.z>120.:
                # L'appel du saut : un pas appuyé, sans réception.
                self.poser(lieu,.55*poids,voie,False,mouille,armure)
            self.chute=min(self.chute,v.z)
        elif self.air:
            if self.chute<-150.:
                self.poser(lieu,force_de_reception(self.chute,poids),voie,True,mouille,armure)
                self.oublier()
                self.silence=.16
            self.chute=0.
        self.air=vole
        # Après un petit ressaut, sans bruit de réception, le pied resté en l'air se pose et s'entend.
        if vole:return
        vitesse=math.hypot(v.x,v.y)
        # En vue subjective, la galerie ne mène plus l'animation : le corps caché court sur place ou reste figé.
        # Ses pieds s'oublient, sinon l'un d'eux, resté en l'air, se poserait au retour de la vue normale.
        cache=s.first and not s.portrait
        if cache:self.oublier()
        poses=[] if cache else self.lire(dt,corps,base,vitesse)
        aveugle=cache or dt>self.RARE or self.fige>self.FIGE
        if self.cadence.avancer(dt,vitesse) and aveugle:
            self.cote=-self.cote
            c=13.*self.cote/max(1.,vitesse)
            poses=[(u.Vector(centre.x-v.y*c,centre.y+v.x*c,base),16.)]
        elif aveugle:poses=[]
        for point,pic in poses:
            if self.silence:break
            self.silence=self.ENSEMBLE
            self.poser(point,force_du_pas(vitesse,pic,poids),voie,False,mouille,armure)


class Sons:
    """Tous les sons d'Astra pendant une partie."""
    def __init__(self,s,graine=8):
        self.s=s
        self.sortie=HautParleur(s.world)
        self.u=self.sortie.u
        self.tirage=Tirage(graine)
        self.pas=Pas(s,self.sortie,self.tirage)
        self.cloche=Cloche()
        self.boucles={}
        self.niveaux={}
        self.relances=[0.]*len(LITS)
        self.attentes=[self.tirage.hasard.uniform(*m.attente) for m in SEMIS]
        self.lieux=[None]*len(SEMIS)
        self.fond=1.          # part des sons du port, baissée quand le Primordial s'arrête
        self.reprise=0.
        self.tri=0.
        self.ferme=False

    # Boucles
    def tenir_lits(self,dt,air,x,y,z,abri,nombre):
        loins=[math.dist(lit.point,(x,y,z)) for lit in LITS]
        choisis=sorted(range(len(LITS)),key=loins.__getitem__)[:nombre]
        for i,lit in enumerate(LITS):
            portee=PORTEES[FAMILLE[lit.son.partition('_')[0]]][0]
            c=self.boucles.get(i)
            # Un son part à portée et ne s'arrête qu'un peu plus loin, pour ne pas hésiter à la limite.
            entendu=i in choisis and loins[i]<portee+(6. if c else 0.)
            # Les murs étouffent déjà par occlusion. Sous un toit, le dehors recule encore ; l'âtre reste entier.
            cible=lit.gain*lit.loi(air)*self.fond*(.6 if abri and lit.son!='Foyer' else 1.) if entendu else 0.
            if c is None:
                self.relances[i]-=dt
                if cible<=.004 or self.relances[i]>0.:continue
                # Si le moteur refuse ce son ou le reprend, il ne sera redemandé que dans deux secondes.
                self.relances[i]=2.
                # Chaque point commence ailleurs dans la boucle : deux ressacs ne battent jamais ensemble.
                c=self.sortie.tenir(lit.son,0,self.sortie.lieu(lit.point),.001,1.,(7.3*i)%19.,True)
                if c is None:continue
                self.boucles[i]=c
                self.niveaux[i]=(.001,.001)
            if not self.sortie.vivant(c):
                del self.boucles[i],self.niveaux[i]
                continue
            niveau,envoye=self.niveaux[i]
            niveau+=(cible-niveau)*min(1.,2.4*dt)
            if abs(niveau-cible)<.002:niveau=cible
            if niveau<=.002 and cible==0.:
                self.sortie.arreter(c)
                self.relances[i]=0.
                del self.boucles[i],self.niveaux[i]
                continue
            if abs(niveau-envoye)>.012 or niveau==cible!=envoye:
                c.set_volume_multiplier(max(.001,niveau))
                envoye=niveau
            self.niveaux[i]=(niveau,envoye)

    # Bruits isolés
    def semer(self,dt,air,x,y,z,part):
        h=self.tirage.hasard
        for i,m in enumerate(SEMIS):
            force=m.loi(air)*part*self.fond
            self.attentes[i]-=dt*min(2.,force)
            if self.attentes[i]>0.:continue
            self.attentes[i]=h.uniform(*m.attente)
            proches=[p for p in m.points if math.dist(p,(x,y,z))<m.portee]
            if len(proches)>1:proches=[p for p in proches if p!=self.lieux[i]]
            if not proches:continue
            point=self.lieux[i]=h.choice(proches)
            volume=m.gain*(.55+.45*min(1.,force))*h.uniform(.7,1.)
            self.sortie.tenir(m.son,self.tirage.tirer(m.son,BANQUE[m.son]),self.sortie.lieu(point),volume,
                              h.uniform(.94,1.06))

    def sonner(self,volume=1.):
        return self.sortie.tenir('Cloche',self.tirage.tirer('Cloche',BANQUE['Cloche']),self.sortie.lieu(CLOCHE),volume)

    def primordial(self,arret=False,force=1.):
        """Un pas du Primordial, très grave. « arret » joue celui après lequel il ne repart pas.

        Rien ne l'appelle ici : ce moment appartient à l'histoire. Après l'arrêt, le port se tait puis revient.
        """
        nom='Primordial_Arret' if arret else 'Primordial_Pas'
        c=self.sortie.tenir(nom,self.tirage.tirer(nom,BANQUE[nom]),self.sortie.lieu(PRIMORDIAL),force)
        if c and arret:self.fond,self.reprise=.12,14.
        return c

    def avancer(self,dt,air,grade='Épique'):
        if self.ferme:return
        s=self.s
        self.sortie.preparer()
        part,nombre,armure=ECOUTE.get(grade,ECOUTE['Épique'])
        pos=s.pawn.get_actor_location()
        x,y,z=pos.x*.01,-pos.y*.01,pos.z*.01
        abri=abrite(s,x,y,z)
        if self.reprise>0.:
            self.reprise-=dt
            if self.reprise<8.:self.fond=min(1.,self.fond+dt/8.)
        self.tenir_lits(dt,air,x,y,z,abri,nombre)
        self.semer(dt,air,x,y,z,part)
        if self.cloche.avancer(dt,s.ciel.clock.phase,air.brume):self.sonner(.9)
        # Au menu des voies, le héros est immobile et son corps caché.
        if s.galerie.opened:self.pas.oublier()
        else:self.pas.avancer(dt,0. if abri else air.mouille,armure)
        self.tri-=dt
        if self.tri<=0.:
            self.tri=1.
            self.sortie.trier()

    def bilan(self):
        return dict(pas=self.pas.total,boucles=len(self.boucles),tenus=len(self.sortie.tenus),
                    absents=sorted(self.sortie.absents))

    def fermer(self,monde_fini=False):
        """Coupe tout ce qui dure. Un monde déjà détruit a emporté ses composants."""
        if self.ferme:return
        self.ferme=True
        if not monde_fini:
            for c in self.boucles.values():self.sortie.arreter(c)
            self.sortie.couper()
        self.boucles.clear()
        self.niveaux.clear()
        self.sortie.tenus=[]
