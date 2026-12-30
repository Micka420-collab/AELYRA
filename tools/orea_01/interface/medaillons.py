"""Oréa • médaillons des trois voies, tirés de captures du jeu.

    python interface/medaillons.py DOSSIER_DES_CAPTURES SORTIE

Les captures viennent de editor/sources_interface.py (neuf portraits, fenêtre entière). Le script
cadre le visage, détache le personnage du décor et le pose sur un fond bleu nuit.
Les images obtenues montrent des personnages d'Epic : elles restent dans le projet Unreal et
n'entrent jamais dans le dépôt public.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

ZONE=(12,401,3053,1908)           # vue du jeu dans une capture de la fenêtre
TAILLE=256
# Capture, centre du cadre et côté en pixels de la vue du jeu.
CADRES={'Portrait_Kwang':('kwang+0',(1520,655),1290),
        'Portrait_Yin':('yin+0',(1500,745),1090),
        'Portrait_Voyageur':('voyageur+0',(1515,655),1290),
        'Buste_Yin':('yin-28',(1520,745),1090),
        'Buste_Voyageur':('voyageur-28',(1520,665),1290)}


def cadrer(img,centre,cote):
    (cx,cy),m=centre,cote//2
    img=cv2.copyMakeBorder(img,m,m,m,m,cv2.BORDER_REPLICATE)
    return img[cy:cy+2*m,cx:cx+2*m]


def detourer(img):
    """Personnage contre décor : graphe de couleurs amorcé par un buste schématique."""
    n=512
    p=cv2.resize(img,(n,n),interpolation=cv2.INTER_AREA)
    masque=np.full((n,n),cv2.GC_PR_BGD,np.uint8)
    cv2.ellipse(masque,(n//2,int(.45*n)),(int(.20*n),int(.40*n)),0,0,360,cv2.GC_PR_FGD,-1)
    cv2.ellipse(masque,(n//2,int(1.02*n)),(int(.46*n),int(.34*n)),0,0,360,cv2.GC_PR_FGD,-1)
    cv2.ellipse(masque,(n//2,int(.45*n)),(int(.11*n),int(.20*n)),0,0,360,cv2.GC_FGD,-1)
    cv2.ellipse(masque,(n//2,int(1.02*n)),(int(.20*n),int(.18*n)),0,0,360,cv2.GC_FGD,-1)
    masque[:int(.62*n),:int(.10*n)]=masque[:int(.62*n),int(.90*n):]=cv2.GC_BGD
    # Le lustre touche le chignon : tout ce qui dépasse à côté appartient au décor.
    masque[:int(.085*n),:int(.385*n)]=masque[:int(.085*n),int(.585*n):]=cv2.GC_BGD
    fond,devant=np.zeros((1,65)),np.zeros((1,65))
    cv2.grabCut(p,masque,None,fond,devant,9,cv2.GC_INIT_WITH_MASK)
    plein=np.isin(masque,(cv2.GC_FGD,cv2.GC_PR_FGD)).astype(np.uint8)
    # Seule la plus grande tache est le personnage ; ses trous sont comblés.
    k,etiquettes,stats,_=cv2.connectedComponentsWithStats(plein)
    plein=(etiquettes==1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))).astype(np.uint8)
    contours,_=cv2.findContours(plein,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(plein,contours,-1,1,-1)
    plein=cv2.morphologyEx(plein,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    alpha=cv2.GaussianBlur(plein.astype(np.float32),(0,0),1.6)
    return np.clip((alpha-.42)/.40,0,1)


def monter(img):
    alpha=cv2.resize(detourer(img),(TAILLE,TAILLE),interpolation=cv2.INTER_AREA)[...,None]
    p=cv2.resize(img,(TAILLE,TAILLE),interpolation=cv2.INTER_AREA).astype(np.float32)/255.
    # Étalonnage : peau moins lavée, ombres plus profondes, couleurs un peu plus franches.
    p=p**1.22
    gris=p.mean(-1,keepdims=True)
    p=np.clip(gris+(p-gris)*1.20,0,1)
    v,u=np.mgrid[0:TAILLE,0:TAILLE]/(TAILLE-1.)
    d=np.hypot(u-.5,v-.40)
    lueur=np.clip(1.-d/.72,0,1)[...,None]
    fond=np.array([.112,.086,.045],np.float32)*(1.-lueur)+np.array([.375,.345,.235],np.float32)*lueur   # BVR
    ombre=cv2.GaussianBlur(alpha[...,0],(0,0),9)[...,None]
    fond=fond*(1.-.38*ombre)
    return np.clip(fond*(1-alpha)+p*alpha,0,1)


if __name__=='__main__':
    source,sortie=Path(sys.argv[1]),Path(sys.argv[2])
    sortie.mkdir(parents=True,exist_ok=True)
    for nom,(capture,centre,cote) in CADRES.items():
        x0,y0,x1,y1=ZONE
        img=cv2.imread(str(source/f'portrait-{capture}.png'))[y0:y1,x0:x1]
        cv2.imwrite(str(sortie/f'T_UI_{nom}.png'),(monter(cadrer(img,centre,cote))*255).round().astype(np.uint8))
        print(nom)
