"""Mouvements de l'arme vue par le porteur, exprimés dans le repère de la caméra.

Le manche pivote autour de la main. Le montage du personnage garde le contrôle
des dégâts, de la fenêtre d'enchaînement et du déplacement de la capsule.
"""
import math
from typing import NamedTuple


# La rangée de chiffres d'un clavier français porte d'autres noms dans Unreal : &, é et ".
AZERTY={'Ampersand':'One','E_AccentAigu':'Two','Quote':'Three'}


def vivant(o):
    """Vrai si l'objet d'Unreal existe encore. Une fois sa mémoire reprise par le moteur,
    `is_valid` ne rend pas False : il lève TypeError."""
    import unreal
    try:return o is not None and unreal.SystemLibrary.is_valid(o)
    except TypeError:return False


def touches(noms):
    """Noms lus par le jeu, quel que soit le clavier."""
    return {AZERTY.get(n,n) for n in noms}


class Appuis:
    """Un front par pression, même si Slate relit le dernier événement UE."""
    def __init__(self):
        self.actifs=set()

    def lire(self,maintenues,impulsions):
        # Plusieurs post-ticks Slate peuvent voir just_pressed avant que
        # l'image suivante du jeu efface ce signal, même après le relâchement.
        actifs=maintenues | impulsions
        debut=actifs-self.actifs
        self.actifs=actifs
        return debut


class Garde(NamedTuple):
    main: tuple
    axe: tuple
    tranchant: tuple
    taille: float


def courbe(t,a,b):
    u=max(0.,min(1.,(t-a)/(b-a)))
    return u*u*(3.-2.*u)


class Poignet:
    def __init__(self):
        self.pas=0.
        self.marche=0.
        self.hauteur=0.
        self.coupe=0.
        self.charge=0.
        self.salut=0.

    def avancer(self,dt,temps,arme,vitesse,vz,attaque='',lecture=0.,repos=0.):
        dt=max(0.,min(dt,.1))
        sol=min(1.,vitesse/415.) if abs(vz)<25 else 0.
        self.marche+=(sol-self.marche)*(1.-math.exp(-dt*11.))
        self.hauteur+=(max(-1.,min(1.,vz/410.))-self.hauteur)*(1.-math.exp(-dt*8.))
        self.pas=(self.pas+dt*(6.4+.0105*vitesse))%math.tau
        # La frappe chargée marque une pause au sommet de l'armé.
        coupe=charge=0.
        t=max(0.,lecture)
        if attaque=='AM_ChargedAttack':
            charge=courbe(t,0.,.20)*(1.-courbe(t,.41,.62))
            coupe=courbe(t,.36,.57)*(1.-courbe(t,.63,1.08))
        elif attaque=='AM_ComboAttack':
            cycle=t%.625
            sens=1. if int(t/.625)%2==0 else -.76
            charge=courbe(cycle,0.,.086)*(1.-courbe(cycle,.095,.23))
            coupe=sens*courbe(cycle,.075,.29)*(1.-courbe(cycle,.32,.61))
        blend=1.-math.exp(-dt*31.)
        self.coupe+=(coupe-self.coupe)*blend
        self.charge+=(charge-self.charge)*blend
        # La pointe descend dès l'approche d'un interlocuteur et s'efface
        # pendant la conversation. La première frappe reprend le contrôle.
        repos=0. if attaque else max(0.,min(1.,repos))
        self.salut+=(repos-self.salut)*(1.-math.exp(-dt*(38. if attaque else 8.)))
        bas=self.salut
        c,h=self.coupe,self.charge
        roulis=math.sin(self.pas)*self.marche
        vertical=math.cos(2.*self.pas+.28)*self.marche
        souffle=math.sin(temps*1.94)
        lourd=arme=='marees'
        x=39.+1.06*vertical+10.*abs(c)-3.*h
        y=(27. if lourd else 26.)+1.57*roulis+.31*souffle-30.*c+3.1*h+3.5*bas
        z=-25.2+.49*souffle+1.11*vertical-2.7*self.hauteur+5.3*h+5.1*abs(c)-12.*bas
        # L'axe Z de l'export FBX est la lame. L'axe X en détermine le fil.
        axe=(.74+.68*abs(c)-.33*h+.24*bas,
             (.13 if lourd else .075)+.039*roulis-.017*souffle-1.11*c+.24*h,
             (.70 if lourd else .67)+.038*vertical-.57*abs(c)+.51*h-.96*bas)
        return Garde((x,y,z),axe,(.29-.77*c,1.,-.095+.48*c),.535 if lourd else .665)
