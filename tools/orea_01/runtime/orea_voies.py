"""Choix et délais des techniques. Aucun enregistrement de profil."""
from time import monotonic
from typing import NamedTuple
from math import hypot

class Voie(NamedTuple):
    nom:str
    classe:str
    style:str
    teinte:tuple
    vitesse:float
    technique:str
    effet:str
    delai:int
    frappe:str
    portee:int
    degats:int
    recharge:int

VOIES={
    'Kwang':Voie('Toumandre','Gardien de la foudre','Épée lourde   /   Défense',(.99,.69,.32),1.,
                 'Second souffle','Récupère 30 % des PV max.',14,'Tonnerre',4,3,7),
    'Yin':Voie('Voltebrise','Danseuse du vent','Fouet   /   Mobilité',(.29,.98,.89),1.15,
               'Pas du vent','Bond en avant. Vitesse +15 %.',6,'Lame de vent',8,2,4),
    'Voyageur':Voie('Arpemonde','Éclaireur des marées','Arsenal   /   Polyvalence',(.72,.76,1.),1.05,
                    'Marée haute','Bond vertical. Vitesse +5 %.',8,'Déferlante',5,2,5)
}

def choisir(game,key):
    if key not in VOIES:return False,'Voie inconnue'
    game.voie=key
    return True,key

def technique(game,slot):
    key=getattr(game,'voie',None)
    if not key or slot not in ('X','L'):return False,'Technique inconnue'
    v=VOIES[key]
    if not hasattr(game,'recharges'):game.recharges={}
    now=monotonic()
    if now<game.recharges.get(slot,0.):return False,'Technique en recharge'
    # Changer de voie ne remet pas les délais à zéro.
    game.recharges[slot]=now+(v.delai if slot=='X' else v.recharge)
    return True,v.technique if slot=='X' else v.frappe

def vise(key,dx,dy,dz,fx,fy):
    # Cône frontal avec une limite de dénivelé. Les distances sont en centimètres.
    distance=hypot(dx,dy)
    return abs(dz)<=160 and 0<distance<=100*VOIES[key].portee and dx*fx+dy*fy>=.42*distance

def cible_menu(x,y,largeur,hauteur):
    """Coordonnées logiques UMG, après correction de l'échelle de l'écran."""
    if 34 <= x < 339:
        for index,key in enumerate(VOIES):
            if abs(y-(hauteur/2-82+91*index))<=42.5:return key
    if abs(x-largeur/2)<=177 and hauteur-115<=y<=hauteur-59:return 'valider'
    return None
