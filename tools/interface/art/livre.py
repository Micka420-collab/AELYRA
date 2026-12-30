# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • le livre du journal de voyage et la table de taverne, en deux images superposables.

    python livre.py --kit DOSSIER_DU_KIT --travail DOSSIER --sortie DOSSIER \\
                    [--echelle 1] [--echantillons 160] [--etapes livre,ombre,avant,fond,composer]
                    [--fils 3] [--bandes 1] [--detail "x,y,l,h;…"] [--cible maquette.png]

Rend T_UI_Livre.png (4096 × 2048, ombre comprise dans l'alpha), T_UI_Table.png (3840 × 2160)
et leurs versions 2K. Les deux scènes partagent la même caméra, la même table et les mêmes
lumières. `--echelle .3 --echantillons 24` suffit pour un essai ; `--bandes 8` rend en bandes que
l'on peut reprendre, `--detail` ne rend que quelques cadres du livre, `--cible` compose les deux
images à côté de la maquette. Les images livrées ont été rendues avec 36 échantillons par pixel,
débruités, en 8 bandes. Le kit d'orfèvrerie
(`orfevre.py`, `traces.py`, `composer.py`) est lu dans `--kit` ou dans la variable AELYRA_KIT.

Dépendances de fabrication seulement (jamais dans le jeu) : bpy 5.3, numpy, Pillow.
Provenance : création originale, procédurale, sans ressource tierce. Parchemin, cuir, bois et
laque sont peints par ce fichier avec numpy ; le reste est modelé et rendu dans Blender.
"""
import argparse
import math
import os
import random
import sys
import time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

# ================================================================ Repère et caméra
# 1 unité = 1 point de maquette (1536 × 864, y vers le bas). Le livre est le plan z = 0.
D=4700.                    # recul de la caméra : longue focale, pages presque rectangulaires
PENTE=math.radians(21.)    # inclinaison du livre par rapport au plan de l'image
TANGAGE=math.radians(5.)   # la caméra plonge légèrement vers la table
CX,CY=814.,440.            # point de fuite de l'image
CP,SP=math.cos(PENTE),math.sin(PENTE)
CADRE_LIVRE=(64.,88.,1408.,704.)
CADRE_TABLE=(0.,0.,1536.,864.)
RAYON_BOKEH=9.                # flou de la taverne, en points de maquette
EXPO_TABLE=1.
ZONES={'sommaire':(232,186,520,640),'page':(562,176,960,752),'carte':(1000,176,1410,752),'vague':(196,640,524,752)}


def ecran(X,Y,z=0.):
    """Projette un point du livre (y vers le bas) sur la maquette."""
    X,Y,z=np.asarray(X,float),np.asarray(Y,float),np.asarray(z,float)
    s=CY-Y
    p=D+s*SP-z*CP
    return CX+D*(X-CX)/p,CY-D*(s*CP+z*SP)/p


def plan(x,y,z=0.):
    """Point du livre, à la hauteur z, qui se projette en (x, y) sur la maquette."""
    q=(CY-y)/D
    s=(q*(D-z*CP)-z*SP)/(CP-q*SP)
    p=D+s*SP-z*CP
    return CX+(x-CX)*p/D,CY-s


COUV_EP=15.                       # épaisseur du plat de couverture
X0=plan(89.,778.,-COUV_EP)[0]     # couverture
X1=plan(1469.,778.,-COUV_EP)[0]
Y0=plan(0.,129.,0.)[1]
Y1=plan(0.,779.,-COUV_EP)[1]
Z_PAGE=42.                        # hauteur du bloc de pages
G1=plan(541.,700.,10.)[0]         # pliure laque / centre
G2=plan(980.,460.,10.)[0]         # pliure centre / droite

# Repère de la salle : l'origine est la ligne où le livre touche la table.
_a=PENTE+TANGAGE
HAUT=np.array((0.,math.cos(_a),math.sin(_a)))
AVANT=np.array((0.,-math.sin(_a),math.cos(_a)))


def salle(x,avant,haut):
    """Coordonnées Blender d'un point de la salle (x de maquette, avancée vers l'œil, hauteur)."""
    return np.array((x,-Y1,-COUV_EP))+avant*AVANT+haut*HAUT


# ================================================================ Peinture (numpy)
def fbm(h,w,pente=1.8,graine=0,fmin=1.,fmax=None,etire=(1.,1.)):
    """Bruit fractal périodique par synthèse spectrale, ramené à 0..1 (moyenne .5)."""
    alea=np.random.default_rng(graine)
    fy=np.fft.fftfreq(h)[:,None]*h*etire[1]
    fx=np.fft.rfftfreq(w)[None,:]*w*etire[0]
    f=np.sqrt(fx*fx+fy*fy)
    a=np.where(f>=fmin,1./np.maximum(f,1e-6)**pente,0.)
    if fmax:a=a*np.exp(-(f/fmax)**2)
    s=a*np.exp(2j*math.pi*alea.random(f.shape))
    n=np.fft.irfft2(s,(h,w))
    n=(n-n.mean())/max(1e-9,n.std())
    return np.clip(.5+n/6.,0.,1.).astype(np.float32)


def lisse(x,a,b):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3-2*t)


def melange(a,b,t):
    return a+(b-a)*t


def rvb(*c):return np.array(c,np.float32)/255.


def cellules(n,taille,graine):
    """Bruit cellulaire périodique : distances au premier et au deuxième germe."""
    alea=np.random.default_rng(graine)
    g=alea.random((n,n,2)).astype(np.float32)
    v=np.arange(taille,dtype=np.float32)/taille*n
    y,x=np.meshgrid(v,v,indexing='ij')
    iy,ix=np.floor(y).astype(int),np.floor(x).astype(int)
    d1=np.full((taille,taille),9.,np.float32);d2=d1.copy()
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            cy,cx=(iy+dy)%n,(ix+dx)%n
            d=np.hypot(iy+dy+g[cy,cx,0]-y,ix+dx+g[cy,cx,1]-x)
            d2=np.where(d<d1,d1,np.minimum(d2,d))
            d1=np.minimum(d1,d)
    return d1,d2


def traits(lignes,taille,echelle,epaisseur,sur=2):
    """Lignes (en points) tracées dans un masque 0..1. `epaisseur` : nombre ou liste."""
    w,h=taille
    im=Image.new('L',(w*sur,h*sur),0)
    d=ImageDraw.Draw(im)
    for i,q in enumerate(lignes):
        e=epaisseur[i] if isinstance(epaisseur,(list,tuple)) else epaisseur
        d.line([(x*echelle*sur,y*echelle*sur) for x,y in q],fill=255,width=max(1,int(round(e*echelle*sur))),joint='curve')
    return np.asarray(im.resize((w,h),Image.LANCZOS),np.float32)/255.


def aplats(contours,taille,echelle,sur=2):
    w,h=taille
    im=Image.new('L',(w*sur,h*sur),0)
    d=ImageDraw.Draw(im)
    for q in contours:d.polygon([(x*echelle*sur,y*echelle*sur) for x,y in q],fill=255)
    return np.asarray(im.resize((w,h),Image.LANCZOS),np.float32)/255.


# ================================================================ Vagues : tracés communs
# Chaque vague est la nappe tendue entre son dos (O) et sa lèvre (I), de la base à la pointe.
VAGUES=dict(
    grande=('M200 744.6 C 225 738 240 717 256 692 C 273 665 297 642 327 643 C 357 645 376 666 381 694',
            'M362 747 C 328 744 303 728 301 705 C 300 684 315 667 335 667 C 355 667 371 679 381 694'),
    moyenne=('M330 747 C 360 744 376 726 393 712 C 409 700 428 695 441 703 C 452 710 455 722 449 731',
             'M436 747 C 422 743 417 732 423 723 C 429 715 443 717 449 731'),
    volute=('M398 747 C 430 744 444 714 466 699 C 487 685 509 690 513 709 C 516 723 506 733 497 731 C 491 729 490 722 495 720',
            'M496 748 C 478 746 471 733 476 720 C 481 709 496 707 502 715 C 505 722 500 726 495 720'),
)
RIDES=('M198 738 C 228 728 262 732 292 739 C 318 744 350 743 380 737 C 412 731 456 733 520.5 740',)


# ================================================================ Textures
def tex_parchemin(l,h,graine,e=4,vague=False):
    """Page ancienne : centre clair et calme, bords roussis, fibres, taches, fentes."""
    from composer import flou
    from traces import chemin,pinceau,decaler,repartir
    W,H=int(l*e),int(h*e)
    alea=np.random.default_rng(graine)
    y,x=np.mgrid[0:H,0:W].astype(np.float32)/e
    grand=fbm(H,W,2.0,graine,1.)
    moyen=fbm(H,W,1.5,graine+1,5.)
    fin=fbm(H,W,.7,graine+2,30.)
    d=np.minimum(np.minimum(x,l-x),np.minimum(y,h-y))
    # Distance au bord, rongée par le bruit : la patine n'a pas de contour droit.
    dn=d+(moyen-.5)*34+(grand-.5)*30
    dedans=lisse(dn,3.,84.)
    c=melange(rvb(219,189,150),rvb(238,217,186),np.clip(grand*1.5-.25,0,1)[...,None])
    c=melange(c,rvb(243,224,198),(dedans*.84)[...,None])
    c=c*(1+(moyen-.5)*.17*(1-.45*dedans)+(fin-.5)*.060)[...,None]
    # Nuages roussis, forts au bord et presque absents au centre.
    roux=lisse(fbm(H,W,1.7,graine+3,2.),.50,.82)*(1-.92*dedans)
    c=melange(c,rvb(188,142,100),(roux*.36)[...,None])
    # Fibres de la peau.
    fibres=[];ombres=[]
    for i in range(int(l*h/75)):
        px,py=alea.random()*l,alea.random()*h
        a=alea.normal(0,.5)+(0 if alea.random()<.65 else math.pi/2)
        lg=alea.uniform(4,20);cb=alea.normal(0,.05)
        q=[]
        for k in range(7):
            q.append((px,py));px+=math.cos(a)*lg/6;py+=math.sin(a)*lg/6;a+=cb
        (fibres if i%2 else ombres).append(q)
    f1=flou(traits(fibres,(W,H),e,.30),.7);f2=flou(traits(ombres,(W,H),e,.30),.7)
    c=c*(1+f1*.050-f2*.085)[...,None]
    # Taches de rousseur.
    points=np.zeros((H,W),np.float32)
    im=Image.new('L',(W,H),0);dr=ImageDraw.Draw(im)
    for i in range(int(l*h/520)):
        px,py=alea.random()*W,alea.random()*H
        r=alea.uniform(.6,2.6)*alea.random()**2*e*.55+.4
        dr.ellipse((px-r,py-r*.8,px+r,py+r*.8),fill=int(alea.uniform(40,200)))
    points=flou(np.asarray(im,np.float32)/255.,1.1)*(1-.72*dedans)
    c=melange(c,rvb(120,74,40),np.clip(points,0,1)[...,None]*.62)
    # Auréoles d'humidité près des bords.
    warp=(fbm(H,W,1.9,graine+8,2.)-.5)*60
    for i in range(4):
        cote=(i+graine)%4
        px=[0,l,alea.uniform(0,l),alea.uniform(0,l)][cote]+alea.normal(0,16)
        py=[alea.uniform(0,h),alea.uniform(0,h),0,h][cote]+alea.normal(0,16)
        r=alea.uniform(26,74)
        dd=np.hypot(x-px,y-py)+warp
        c=c*melange(np.ones(3,np.float32),rvb(240,226,206),lisse(r-dd,0,14)[...,None])
        c=c*melange(np.ones(3,np.float32),rvb(222,190,156),(np.exp(-((dd-r)/2.)**2)*(1-.8*dedans))[...,None])
    # Bord brûlé, puis arête presque noire.
    b1=np.exp(-np.maximum(dn,0)/19.);b2=np.exp(-np.maximum(d+(fin-.5)*9+(moyen-.5)*22,0)/5.0)
    c=c*melange(np.ones(3,np.float32),rvb(200,160,122),(b1*.85)[...,None])
    c=c*melange(np.ones(3,np.float32),rvb(120,76,44),(np.clip(b2,0,1)*.95)[...,None])
    # Fentes qui partent du bord.
    fentes=[];ep=[]
    for i in range(46):
        cote=alea.integers(4)
        px,py,a=[(0,alea.random()*h,0.),(l,alea.random()*h,math.pi),(alea.random()*l,0,math.pi/2),(alea.random()*l,h,-math.pi/2)][cote]
        a+=alea.normal(0,.5);q=[(px,py)]
        for k in range(int(alea.uniform(4,20))):
            a+=alea.normal(0,.34);px+=math.cos(a)*1.7;py+=math.sin(a)*1.7;q.append((px,py))
        fentes.append(q);ep.append(alea.uniform(.25,.8))
    fe=traits(fentes,(W,H),e,ep)
    c=melange(c,rvb(74,42,22),(flou(fe,.8)*.80)[...,None])
    relief=.5+(fin-.5)*.35+(moyen-.5)*.9+(f1-f2)*.16-flou(fe,1.2)*.6
    if vague:
        # Vague à l'encre très pâle, au pied de la page (coordonnées de la page).
        def vers(d):return [(px,py) for px,py in d]
        encre=np.zeros((H,W),np.float32);lavis=encre.copy()
        for (dos,levre) in vague:
            A=repartir(dos,1.2);B=repartir(levre,1.2)
            n=90
            A=[A[int(k*(len(A)-1)/n)] for k in range(n+1)];B=[B[int(k*(len(B)-1)/n)] for k in range(n+1)]
            m=aplats([A+B[::-1]],(W,H),e)
            encre=encre*(1-.85*m);lavis=np.maximum(lavis*(1-.6*m),m*.9)
            traces_=[]
            for s,larg in ((0.,1.9),(.22,.8),(.42,1.1),(.60,.7),(.78,.9),(1.,1.5)):
                q=[(melange(a[0],b[0],s),melange(a[1],b[1],s)) for a,b in zip(A,B)]
                debut=int((.02+.25*abs(math.sin(s*9)))*n) if 0<s<1 else 0
                traces_.append(pinceau(q[debut:],((0.,.15),(.35,larg),(.8,larg*.75),(1.,.2))))
            encre=np.maximum(encre,aplats(traces_,(W,H),e))
        pied=lisse(y,h*.80,h*.93)
        gr=.55+.9*np.clip(fbm(H,W,1.3,graine+20,4.)-.2,0,1)
        c=melange(c,rvb(126,138,124),(flou(lavis,2.)*.26*gr*pied)[...,None])
        c=melange(c,rvb(92,92,78),(flou(encre,.7)*.46*gr*pied)[...,None])
    return np.clip(c,0,1),np.clip(relief,0,1).astype(np.float32)


def tex_cuir(n=1536,graine=3):
    """Cuir grainé et craquelé, périodique : couleur, relief."""
    d1,d2=cellules(150,n,graine)
    a1,a2=cellules(37,n,graine+1)
    grain=lisse(d2-d1,.02,.42)
    plis=1-lisse(a2-a1,.0,.10)
    gros=fbm(n,n,1.9,graine+2,2.);moyen=fbm(n,n,1.4,graine+3,6.)
    plis=plis*lisse(gros,.42,.62)
    relief=np.clip(.25+grain*.42+(moyen-.5)*.7-plis*.30,0,1)
    c=melange(rvb(40,18,14),rvb(82,40,28),np.clip(moyen*1.7-.35,0,1)[...,None])
    c=melange(c,rvb(108,60,40),(lisse(gros,.55,.80)*.35)[...,None])
    c=c*(.74+.26*grain)[...,None]*(1-.45*plis)[...,None]
    # Éraflures claires.
    alea=np.random.default_rng(graine+4);q=[]
    for i in range(170):
        x,y=alea.random(2)*n;a=alea.random()*math.pi;l=alea.uniform(12,90)
        q.append([(x,y),(x+math.cos(a)*l*.5+alea.normal(0,2),y+math.sin(a)*l*.5),(x+math.cos(a)*l,y+math.sin(a)*l)])
    f=traits(q,(n,n),1.,1.,2)
    c=melange(c,rvb(168,104,66),(f*.45*lisse(moyen,.4,.7))[...,None])
    return np.clip(c,0,1),relief.astype(np.float32)


def tex_grave(l=96,h=24,e=10):
    """Rinceau de vagues gravé, périodique en longueur : relief pour les garnitures de métal."""
    from composer import flou
    from traces import spirale,chemin
    W,H=l*e,h*e
    lignes=[];ep=[]
    for dec in (-l,0,l):
        for k in range(2):
            s=1 if k==0 else -1
            ox=dec+k*l/2
            f=lambda px,py:(ox+px,h/2+s*(py-12))
            lignes.append([f(*p) for p in chemin('M0 19 C 8 19 14 15 18 9 C 22 3 32 2 37 7 C 41 12 37 18 31 17 C 26 16 26 10 31 10')]);ep.append(1.5)
            lignes.append([f(*p) for p in chemin('M20 15 C 24 20 34 23 48 19')]);ep.append(1.2)
            lignes.append([f(*p) for p in chemin('M6 12 C 9 9 10 6 9 3')]);ep.append(1.)
            lignes.append([f(*p) for p in chemin('M12 8 C 14 6 14 4 13 2')]);ep.append(.8)
    m=flou(traits(lignes,(W,H),e,ep),.28*e)
    m=np.roll(m,0,1)
    grain=fbm(H,W,1.6,4,6.,None,(1.,float(h)/l*4))
    return np.clip(.25+m*.62+(grain-.5)*.10,0,1).astype(np.float32)


def tex_frise(l=23.,h=8.,e=36):
    """Frise de flots courants, périodique en longueur, pour le cadre de la laque."""
    from composer import flou
    from traces import chemin,pinceau
    W,H=int(l*e),int(h*e)
    formes=[]
    for dec in (-l,0,l):
        f=lambda q:[(dec+x,y) for x,y in q]
        formes.append(pinceau(f(chemin('M-4 6.4 C 2 6.9 5 5.8 7.4 3.8 C 10 1.5 14.6 .9 16.6 3 C 18.2 4.8 16.6 6.7 14.7 6.2 C 13.2 5.7 13.4 4 14.8 4.1')),((0,.25),(.45,1.35),(.8,1.),(1.,.8))))
        formes.append(pinceau(f(chemin('M8.6 6.3 C 10.6 7.2 14 7.3 18.6 6.5')),((0,.15),(.5,.75),(1.,.15))))
        formes.append(pinceau(f(chemin('M1.4 3.6 C 3 3.2 4.4 2.3 5.2 1')),((0,.15),(.5,.7),(1.,.15))))
    m=aplats(formes,(W,H),e)
    m=.55*flou(m,.10*e)+.45*flou(m,.28*e)
    return np.clip(.20+m*.85,0,1).astype(np.float32)


def tex_ecume(graine=9,w=1024,h=256):
    """Chair d'une vague : filets d'eau qui courent de la base (gauche) à la pointe (droite)."""
    t,s=np.meshgrid(np.linspace(0,1,w,dtype=np.float32),np.linspace(0,1,h,dtype=np.float32))
    long=fbm(h,w,2.1,graine,1.,20.,(5.,.9))
    fins=fbm(h,w,1.9,graine+1,2.,40.,(9.,1.))
    c=melange(rvb(5,44,52),rvb(26,128,120),np.clip(.15+.75*t+(long-.5)*1.7,0,1)[...,None])
    clair=lisse(fins*.55+long*.55,.56,.74)*lisse(t,.02,.45)
    c=melange(c,rvb(103,216,196),(clair*.55)[...,None])
    c=melange(c,rvb(206,244,232),(lisse(fins,.66,.84)*lisse(t,.30,.85)*.50)[...,None])
    bord=np.exp(-s/.06)*.40+np.exp(-(1-s)/.07)*.55
    c=melange(c,rvb(150,232,214),(bord*lisse(t,.1,.9)*.8)[...,None])
    return np.clip(c,0,1),np.clip(.5+(long-.5)*1.3+(fins-.5)*.5,0,1).astype(np.float32)


def tex_laque(X0_,Y0_,l,h,e=4,graine=31):
    """Laque bleu nuit : profondeur, houle à peine visible, lueur jade au pied."""
    from composer import flou,houle
    W,H=int(l*e),int(h*e)
    y,x=np.mgrid[0:H,0:W].astype(np.float32)/e
    n=fbm(H,W,1.9,graine,1.5);m=fbm(H,W,1.2,graine+1,8.)
    c=melange(rvb(3,19,31),rvb(7,36,46),lisse(y,h*.1,h*1.02)[...,None])
    c=c*(.80+.42*n+(m-.5)*.16)[...,None]
    lignes=houle((0,0,l,h),graine)
    v=flou(traits(lignes,(W,H),e,.55),1.4)
    c=melange(c,rvb(40,92,98),(v*.26*(.25+.75*n))[...,None])
    d=np.minimum(np.minimum(x,l-x),np.minimum(y,h-y))
    c=melange(c,rvb(22,74,78),(np.exp(-d/13.)*.42)[...,None])
    # Lueur jade derrière la vague.
    lueur=np.exp(-((y-h*.93)/(h*.10))**2)*(.55+.45*np.sin(x/l*math.pi))
    c=melange(c,rvb(22,92,90),(lueur*.42*(.5+n))[...,None])
    return np.clip(c,0,1),np.clip(.5+(m-.5)*.4,0,1).astype(np.float32)


def tex_bois(l=2200,h=1700,e=2,graine=41):
    """Plateau de table : planches le long de x, fil du bois, nœuds, joints et rayures."""
    from composer import flou
    W,H=l*e,h*e
    alea=np.random.default_rng(graine)
    y,x=np.mgrid[0:H,0:W].astype(np.float32)/e
    c=np.zeros((H,W,3),np.float32);relief=np.zeros((H,W),np.float32)
    ondul=fbm(H,W,1.9,graine,1.,None,(1.,.5))
    fil=fbm(H,W,1.20,graine+1,2.,None,(5.5,1.4))
    fil2=fbm(H,W,.90,graine+2,8.,None,(7.,1.6))
    usure=fbm(H,W,1.7,graine+3,2.,None,(1.6,1.))
    y0=0.;i=0;bords=[]
    while y0<h:
        larg=alea.uniform(120,190)
        a,b=int(y0*e),min(H,int((y0+larg)*e))
        dec=int(alea.integers(W));dy=int(alea.integers(H))
        o=np.roll(ondul,(dy,dec),(0,1))[a:b];f1=np.roll(fil,(dy,dec),(0,1))[a:b];f2=np.roll(fil2,(dy,dec),(0,1))[a:b]
        yy=y[a:b]-y0;xx=x[a:b]
        # Cernes déformés par des nœuds.
        champ=yy*.62+(o-.5)*150
        for k in range(alea.integers(1,4)):
            kx,ky=alea.uniform(0,l),alea.uniform(.2,.8)*larg
            r=np.hypot((xx-kx)*.24,yy-ky)
            champ=champ+34*np.exp(-r/11.)
        cernes=.5+.5*np.sin(champ*.34+f1*6.)
        ton=alea.uniform(.80,1.16)
        t=np.clip(.12+.52*cernes**1.4+(f1-.5)*1.5+(f2-.5)*1.2,0,1)
        p=melange(rvb(17,8,7),rvb(128,66,41),(t**1.25)[...,None])*ton
        p=melange(p,rvb(140,86,58),(lisse(usure[a:b],.56,.80)*.40)[...,None])
        p=melange(p,rvb(22,11,8),(lisse(f2,.60,.78)*.55)[...,None])
        rel=.55+(f1-.5)*.5+(f2-.5)*.5-lisse(f2,.62,.8)*.25
        bd=np.minimum(yy,larg-yy)
        rel=rel-np.exp(-(bd/4.5)**2)*.9+.10*np.sin(np.pi*yy/larg);p=p*(1-.92*np.exp(-(bd/3.6)**2))[...,None]*(1-.25*np.exp(-bd/16.))[...,None]
        c[a:b]=p;relief[a:b]=rel
        bords.append(y0);y0+=larg;i+=1
    q=[];ep=[]
    for k in range(320):
        px,py=alea.random()*l,alea.random()*h;a=alea.normal(0,.5);lg=alea.uniform(20,160)
        q.append([(px,py),(px+math.cos(a)*lg*.5,py+math.sin(a)*lg*.5+alea.normal(0,3)),(px+math.cos(a)*lg,py+math.sin(a)*lg)]);ep.append(alea.uniform(.4,1.1))
    r=traits(q,(W,H),e,ep,1)
    c=melange(c,rvb(150,100,72),(r*.30)[...,None]);relief-=r*.25
    return np.clip(c,0,1),np.clip(relief,0,1).astype(np.float32),usure


# ================================================================ Blender : outils
def cache(travail,nom,f):
    """Garde une peinture sur le disque tant que le code qui la peint ne change pas."""
    import hashlib,inspect
    d=Path(travail)/'peintures';d.mkdir(parents=True,exist_ok=True)
    t=Path(__file__).read_text(encoding='utf-8');t=t[t.index('# '+'='*64+' Peinture'):t.index('# '+'='*64+' Blender : outils')]
    c=hashlib.sha1((t+inspect.getsource(f)+(inspect.getsource(matieres) if nom in ('page','carte','laque') else '')).encode()).hexdigest()[:10]
    p=d/(nom+'-'+c+'.npz')
    if p.exists():
        z=np.load(p);return [z[k] for k in z.files]
    for v in d.glob(nom+'-*.npz'):v.unlink()
    r=f();r=r if isinstance(r,tuple) else (r,)
    np.savez(p,*r);return list(r)


def image(nom,pixels,couleur=True):
    """Image Blender depuis un tableau (ligne 0 en haut)."""
    import bpy
    p=np.asarray(pixels,np.float32)
    if p.ndim==2:p=np.repeat(p[...,None],3,2)
    h,w=p.shape[:2]
    q=np.ones((h,w,4),np.float32);q[...,:3]=p[::-1]
    im=bpy.data.images.new(nom,w,h,alpha=False,float_buffer=not couleur)
    im.colorspace_settings.name='sRGB' if couleur else 'Non-Color'
    im.pixels.foreach_set(q.ravel());im.update();im.pack()
    return im


class Noeuds:
    """Petit assistant pour écrire les graphes de matière sans bruit."""
    def __init__(self,nom,**valeurs):
        import bpy
        self.m=bpy.data.materials.new(nom);self.m.use_nodes=True
        self.t=self.m.node_tree;self.p=self.t.nodes['Principled BSDF']
        for k,v in valeurs.items():self.p.inputs[k].default_value=v
    def n(self,genre,entrees=None,**props):
        x=self.t.nodes.new('ShaderNode'+genre)
        for k,v in props.items():setattr(x,k,v)
        for k,v in (entrees or {}).items():
            if hasattr(v,'links') or v.__class__.__name__.startswith('NodeSocket'):self.t.links.new(v,x.inputs[k])
            else:x.inputs[k].default_value=v
        return x
    def lie(self,sortie,entree):self.t.links.new(sortie,self.p.inputs[entree] if isinstance(entree,str) else entree)
    def tex(self,im,echelle=(1.,1.),rotation=0.,etendre='REPEAT'):
        uv=self.n('UVMap')
        mp=self.n('Mapping',{'Vector':uv.outputs[0],'Scale':(*echelle,1.),'Rotation':(0.,0.,rotation)})
        x=self.n('TexImage',{'Vector':mp.outputs[0]});x.image=im;x.interpolation='Cubic';x.extension=etendre
        return x.outputs['Color']
    def bosse(self,hauteur,distance,force=1.,normale=None):
        e={'Height':hauteur,'Distance':distance,'Strength':force}
        if normale is not None:e['Normal']=normale
        return self.n('Bump',e).outputs['Normal']
    def math(self,op,a,b=None,c=None):
        x=self.n('Math',operation=op)
        for i,v in enumerate((a,b,c)):
            if v is None:continue
            if isinstance(v,(int,float)):x.inputs[i].default_value=v
            else:self.t.links.new(v,x.inputs[i])
        return x.outputs[0]
    def mix(self,f,a,b,mode='MIX'):
        x=self.n('Mix',data_type='RGBA',blend_type=mode)
        for k,v in (('Factor',f),('A',a),('B',b)):
            s=[i for i in x.inputs if i.name==k and i.enabled][0]
            if isinstance(v,(int,float)):s.default_value=v
            elif isinstance(v,tuple):s.default_value=(*v,1.) if len(v)==3 else v
            else:self.t.links.new(v,s)
        return [o for o in x.outputs if o.enabled][0]
    def attribut(self,nom):return self.n('Attribute',attribute_name=nom).outputs['Fac']
    def borne(self,v,a,b,c=0.,d=1.):
        return self.n('MapRange',{'Value':v,'From Min':a,'From Max':b,'To Min':c,'To Max':d}).outputs[0]
    def bruit(self,echelle,detail=4.,rugosite=.55,vecteur=None):
        if vecteur is None:vecteur=self.n('NewGeometry').outputs['Position']
        return self.n('TexNoise',{'Vector':vecteur,'Scale':echelle,'Detail':detail,'Roughness':rugosite}).outputs[0]
    def ao(self,distance,echantillons=3):
        x=self.n('AmbientOcclusion',{'Distance':distance});x.samples=echantillons
        return x.outputs['AO']


def lin(*c):
    """Couleur sRVB 0..255 vers linéaire."""
    return tuple(((v/255.+.055)/1.055)**2.4 if v>10.3 else v/255./12.92 for v in c)


def maillage(nom,sommets,faces,mat,uv=None,attributs=None,lisse_=True,indices=None):
    """Objet depuis des tableaux : sommets (n,3), faces (m,4), uv par sommet."""
    import bpy
    sommets=np.asarray(sommets,np.float32);faces=np.asarray(faces,np.int32)
    me=bpy.data.meshes.new(nom)
    me.vertices.add(len(sommets));me.vertices.foreach_set('co',sommets.ravel())
    k=faces.shape[1]
    me.loops.add(faces.size);me.loops.foreach_set('vertex_index',faces.ravel())
    me.polygons.add(len(faces));me.polygons.foreach_set('loop_start',np.arange(0,faces.size,k,dtype=np.int32))
    me.update(calc_edges=True)
    if lisse_:me.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    if uv is not None:
        c=me.uv_layers.new(name='UVMap')
        c.data.foreach_set('uv',np.asarray(uv,np.float32)[faces.ravel()].ravel())
    for n,v in (attributs or {}).items():
        a=me.attributes.new(n,'FLOAT','POINT');a.data.foreach_set('value',np.asarray(v,np.float32).ravel())
    for m in (mat if isinstance(mat,(list,tuple)) else (mat,)):me.materials.append(m)
    if indices is not None:me.polygons.foreach_set('material_index',np.asarray(indices,np.int32))
    o=bpy.data.objects.new(nom,me)
    bpy.context.scene.collection.objects.link(o)
    return o


def quads(nl,nc,ferme_l=False,ferme_c=False,base=0):
    """Faces d'une nappe de nl lignes et nc colonnes."""
    i=np.arange(nl if ferme_l else nl-1)[:,None];j=np.arange(nc if ferme_c else nc-1)[None,:]
    a=i*nc+j;b=i*nc+(j+1)%nc;c=((i+1)%nl)*nc+(j+1)%nc;d=((i+1)%nl)*nc+j
    return base+np.stack([a,b,c,d],-1).reshape(-1,4)


def bruit1(x,graine,echelle,octaves=4):
    """Bruit à une dimension, lisse, centré sur zéro."""
    alea=np.random.default_rng(graine)
    x=np.asarray(x,np.float64);r=np.zeros_like(x);p=1.
    for o in range(octaves):
        for k in range(3):r+=p*np.sin(x/echelle*2**o*alea.uniform(.7,1.4)*2*math.pi+alea.uniform(0,6.3))/3
        p*=.55
    return r


def tour(nom,profil,mat,n=96,centre=(0,0,0),axe=None,echelle_uv=(1.,1.),arc=None):
    """Solide de révolution. `profil` : (rayon, hauteur)… ; `axe` : direction Blender de la hauteur."""
    from mathutils import Vector
    p=np.asarray(profil,float)
    a=np.linspace(0,2*math.pi,n,endpoint=False) if arc is None else np.radians(np.linspace(*arc,n))
    axe=Vector(axe if axe is not None else (0,1,0)).normalized()
    u=axe.orthogonal().normalized();v=axe.cross(u)
    U,V,A=(np.array(k) for k in (u,v,axe))
    s=(np.asarray(centre)[None,None]+p[:,None,1:2]*A+p[:,None,0:1]*(np.cos(a)[None,:,None]*U+np.sin(a)[None,:,None]*V))
    lg=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(p,axis=0).T))])
    uv=np.stack(np.broadcast_arrays(np.arange(n)[None,:]/n*echelle_uv[0],lg[:,None]*echelle_uv[1]),-1)
    f=quads(len(p),n,ferme_c=arc is None)
    return maillage(nom,s.reshape(-1,3),f,mat,uv.reshape(-1,2))


def adoucir(points,n=6):
    """Profil adouci par coins coupés (Chaikin), extrémités gardées."""
    p=np.asarray(points,float)
    for _ in range(n):
        q=np.empty((2*len(p)-2,p.shape[1]));q[0::2]=p[:-1]*.75+p[1:]*.25;q[1::2]=p[:-1]*.25+p[1:]*.75
        q[0]=p[0];q[-1]=p[-1];p=q
        if len(p)>160:break
    return p


# ================================================================ Caméra, monde, lumières
def scene_neuve(cadre,pixels,echantillons,transparent=True,fils=3):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    x,y,l,h=cadre
    s.render.engine='CYCLES'
    k=s.cycles
    k.samples=echantillons;k.use_adaptive_sampling=True;k.adaptive_threshold=.025;k.adaptive_min_samples=min(24,echantillons)
    k.use_denoising=True;k.denoiser='OPENIMAGEDENOISE';k.denoising_input_passes='RGB_ALBEDO_NORMAL';k.denoising_prefilter='ACCURATE'
    k.max_bounces=4;k.diffuse_bounces=2;k.glossy_bounces=2;k.transmission_bounces=0;k.transparent_max_bounces=2
    k.sample_clamp_indirect=6.;k.filter_width=1.25;k.caustics_reflective=False;k.caustics_refractive=False
    s.render.threads_mode='FIXED';s.render.threads=fils
    s.render.film_transparent=transparent
    s.render.image_settings.file_format='OPEN_EXR';s.render.image_settings.color_mode='RGBA';s.render.image_settings.color_depth='16'
    c=bpy.data.cameras.new('Vue');c.sensor_fit='HORIZONTAL';c.sensor_width=36.;c.clip_start=100.;c.clip_end=20000.
    o=bpy.data.objects.new('Vue',c)
    o.location=(CX,-CY-D*SP,D*CP);o.rotation_euler=(PENTE,0,0)
    s.collection.objects.link(o);s.camera=o
    cadrer(s,cadre,pixels)
    return s


def cadrer(s,cadre,pixels):
    """Cadre l'image sur un rectangle de la maquette sans déplacer la caméra."""
    x,y,l,h=cadre;c=s.camera.data
    c.lens=36.*D/l;c.shift_x=(x+l/2-CX)/l;c.shift_y=(CY-(y+h/2))/l
    s.render.resolution_x=pixels;s.render.resolution_y=int(round(pixels*h/l));s.render.resolution_percentage=100


def salle_x(xe,avant):
    """Abscisse de la salle qui se projette en xe sur la maquette, pour un pied avancé de `avant`."""
    return CX+(xe-CX)*(D-(Y1-CY)*SP+COUV_EP*CP-avant*math.cos(TANGAGE))/D


LANTERNE=(salle_x(38.,-10.),-10.)   # x et avancée du pied de la lanterne dans la salle


def eclairer(s,pour_livre=True):
    """Même éclairage pour les deux images : lanterne chaude à gauche, contre-jour froid."""
    import bpy
    from mathutils import Vector
    m=bpy.data.worlds.new('Studio');s.world=m;m.use_nodes=True
    t=m.node_tree;t.nodes.clear();n=t.nodes.new;L=t.links.new
    so=n('ShaderNodeOutputWorld');fo=n('ShaderNodeBackground');ra=n('ShaderNodeValToRGB');co=n('ShaderNodeTexCoord')
    se=n('ShaderNodeSeparateXYZ');bo=n('ShaderNodeMapRange');bo.inputs['From Min'].default_value=-1.
    # Le dégradé suit la verticale de la salle : plancher brun, horizon sombre, plafond chaud.
    pr=n('ShaderNodeVectorMath');pr.operation='DOT_PRODUCT';pr.inputs[1].default_value=(.0,.55,.835)
    L(co.outputs['Generated'],pr.inputs[0]);L(pr.outputs['Value'],bo.inputs['Value']);L(bo.outputs[0],ra.inputs[0]);L(ra.outputs[0],fo.inputs[0]);L(fo.outputs[0],so.inputs[0])
    e=ra.color_ramp.elements
    e[0].position,e[0].color=0.,(.10,.055,.035,1.)
    e[1].position,e[1].color=1.,(.80,.68,.55,1.)
    for p,c in ((.34,(.05,.028,.02,1.)),(.50,(.014,.013,.018,1.)),(.64,(.10,.085,.085,1.)),(.82,(.44,.37,.31,1.))):
        x=e.new(p);x.color=c
    fo.inputs['Strength'].default_value=1.
    def panneau(nom,ou,vers,taille,energie,couleur,etale=180.):
        l=bpy.data.lights.new(nom,'AREA');l.shape='RECTANGLE';l.size,l.size_y=taille;l.energy=energie*1e6;l.color=couleur
        l.spread=math.radians(etale)
        o=bpy.data.objects.new(nom,l);o.location=ou
        o.rotation_euler=(Vector(vers)-Vector(ou)).to_track_quat('-Z','Y').to_euler();o.visible_camera=False
        s.collection.objects.link(o);return o
    milieu=np.array((768.,-440.,0.))
    # Clef douce et chaude, haut gauche, côté lecteur : les pages restent égales et lisibles.
    panneau('Clef',milieu+np.array((-1500,1150,1450)),milieu,(1100,700),35.,(1.,.89,.755))
    panneau('Bas',salle(560,1500,230),salle(700,0,60),(1700,240),20.,(1.,.74,.50))
    # Lampe du plafond, étroite : elle fait courir un trait clair sur les métaux et le cuir.
    panneau('Trait',milieu+np.array((-300,1500,420)),milieu+np.array((0,200,0)),(1700,120),5.,(1.,.80,.55))
    # Contre-jour froid : derrière à droite, au ras du livre.
    panneau('Froid',milieu+np.array((1500,420,260)),milieu+np.array((300,0,0)),(260,1300),9. if pour_livre else 2.2,(.38,.60,1.))
    panneau('FroidHaut',milieu+np.array((500,1500,-420)),milieu+np.array((100,250,0)),(1500,200),5. if pour_livre else 1.6,(.42,.62,1.))
    # La lanterne posée à gauche.
    p=bpy.data.lights.new('Lanterne','POINT');p.energy=1.9e6 if pour_livre else 1.5e7;p.color=(1.,.56,.24) if pour_livre else (1.,.50,.19);p.shadow_soft_size=30.
    o=bpy.data.objects.new('Lanterne',p)
    o.location=salle(LANTERNE[0]-4,LANTERNE[1]+150,150) if pour_livre else salle(LANTERNE[0],LANTERNE[1],112)
    o.visible_camera=False;s.collection.objects.link(o)
    return s


def rendre(s,fichier):
    import bpy
    s.render.filepath=str(fichier);t=time.time()
    bpy.ops.render.render(write_still=True)
    print('rendu',Path(fichier).name,'%d s'%(time.time()-t),flush=True)


def rendre_bandes(s,cadre,pixels,fichier,bandes=1,marge=24):
    """Rend l'image en bandes horizontales qui se recouvrent, reprises là où elles s'étaient arrêtées."""
    fichier=Path(fichier);x,y,l,h=cadre;H=int(round(pixels*h/l));e=pixels/l
    if bandes<=1:cadrer(s,cadre,pixels);rendre(s,fichier);return
    T=np.zeros((H,pixels,4),np.float32);P=np.zeros((H,1,1),np.float32);morceaux=[]
    for i in range(bandes):
        a=max(0,H*i//bandes-marge);b=min(H,H*(i+1)//bandes+marge)
        f=fichier.with_name('%s_%d_%d.exr'%(fichier.stem,bandes,i));morceaux.append(f)
        if not f.exists():
            cadrer(s,(x,y+a/e,l,(b-a)/e),pixels);s.render.resolution_y=b-a;rendre(s,f.with_name('en_cours.exr'));f.with_name('en_cours.exr').rename(f)
        m=np.ones(b-a,np.float32)
        if a>0:m[:2*marge]=np.linspace(0,1,2*marge+2)[1:-1]
        if b<H:m[-2*marge:]=np.linspace(1,0,2*marge+2)[1:-1]
        T[a:b]+=lire(f)[...,:4]*m[:,None,None];P[a:b]+=m[:,None,None]
    ecrire(T/P,fichier)
    for f in morceaux:f.unlink()


def ecrire(a,fichier):
    """Enregistre un tableau linéaire en EXR."""
    import bpy
    h,w=a.shape[:2];im=bpy.data.images.new('sortie',w,h,alpha=True,float_buffer=True);im.colorspace_settings.name='Linear Rec.709'
    im.alpha_mode='PREMUL';im.pixels.foreach_set(np.ascontiguousarray(a[::-1],np.float32).ravel());im.update()
    im.filepath_raw=str(fichier);im.file_format='OPEN_EXR';im.save();bpy.data.images.remove(im)


def lire(fichier):
    import bpy
    im=bpy.data.images.load(str(fichier),check_existing=False)
    w,h=im.size;a=np.empty(w*h*im.channels,np.float32);im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h,w,-1)[::-1].copy()


# ================================================================ Matières
def matieres(travail):
    """Toutes les matières du livre, avec leurs peintures."""
    from traces import chemin
    M={}
    lB,hB=G2-G1+8,PAGE_BAS-PAGE_HAUT+8
    # Vagues d'encre de la page centrale, en points de la page.
    ox,oy=G1-4,PAGE_HAUT-4
    def page(d):
        q=[]
        for x,y in chemin(d):
            X,Y,_=(*plan(x,y,Z_PAGE),0);q.append((X-ox,Y-oy))
        return q
    encre=[(page('M716 764 C 758 758 790 734 814 714 C 840 692 874 682 900 692 C 920 700 928 718 922 734'),
            page('M890 766 C 858 764 842 746 846 728 C 851 710 874 702 892 708 C 908 714 912 728 922 734')),
           (page('M536 764 C 566 758 586 742 606 728 C 628 713 654 712 666 726 C 674 736 670 748 662 752'),
            page('M654 766 C 636 764 626 752 632 740 C 638 730 652 730 657 737 C 660 744 660 750 662 752'))]
    a,b=cache(travail,'page',lambda:tex_parchemin(lB,hB,5,4,encre));ia,ib=image('page',a),image('page_h',b,False)
    a,b=cache(travail,'carte',lambda:tex_parchemin(CARTE_X-G2+8,hB,23,4));ja,jb=image('carte',a),image('carte_h',b,False)
    def parchemin(nom,im,re):
        k=Noeuds(nom,Roughness=.78);k.p.inputs['Specular IOR Level'].default_value=.22
        k.lie(k.tex(im,etendre='EXTEND'),'Base Color')
        h=k.tex(re,etendre='EXTEND')
        k.lie(k.bosse(h,2.2,.55),'Normal')
        return k.m
    M['page']=parchemin('Page',ia,ib);M['carte']=parchemin('PageCarte',ja,jb)
    # Feuilles du dessous et tranche : même peau, plus brune, teintée feuille par feuille.
    k=Noeuds('Tranche',Roughness=.85);k.p.inputs['Specular IOR Level'].default_value=.15
    n1=k.bruit(.045,5.,.6);n2=k.bruit(.35,4.,.6)
    c=k.mix(k.borne(n1,.35,.68),lin(62,37,23),lin(104,68,43))
    c=k.mix(k.borne(n2,.45,.80,0.,.5),c,lin(60,32,18))
    te=k.attribut('teinte');bd=k.attribut('bord')
    c=k.mix(bd,c,k.mix(k.borne(n1,.35,.68),lin(178,136,92),lin(232,204,160)))
    c=k.mix(1.,c,k.n('CombineColor',{'Red':te,'Green':k.math('POWER',te,1.12),'Blue':k.math('POWER',te,1.3)}).outputs[0],'MULTIPLY')
    k.lie(c,'Base Color');k.lie(k.bosse(n2,1.2,.5),'Normal');M['tranche']=k.m
    # Cuir.
    a,b=cache(travail,'cuir',tex_cuir);ia,ib=image('cuir',a),image('cuir_h',b,False)
    k=Noeuds('Cuir');cu=k.tex(ia);he=k.tex(ib)
    us=k.attribut('usure');gr=k.bruit(.05,6.,.65)
    f=k.borne(k.math('ADD',us,k.math('MULTIPLY',k.math('SUBTRACT',gr,.5),1.5)),.42,.95)
    f=k.math('MULTIPLY',f,k.borne(he,.30,.62))
    c=k.mix(k.math('MULTIPLY',f,.80),cu,lin(176,112,70))
    ao=k.math('POWER',k.ao(9.),1.3);c=k.mix(ao,lin(12,5,4),c)
    k.lie(c,'Base Color')
    k.lie(k.borne(f,0.,1.,.50,.34),'Roughness');k.p.inputs['Specular IOR Level'].default_value=.55
    k.lie(k.bosse(he,1.1,.60),'Normal');M['cuir']=k.m
    # Métal doré patiné, lisse et gravé.
    g=image('grave',cache(travail,'grave',tex_grave)[0],False)
    def metal(nom,clair,sombre,grave=None,rug=(.20,.44)):
        k=Noeuds(nom,Metallic=1.)
        n=k.bruit(.09,6.,.62);fin=k.bruit(1.1,4.,.6)
        creux=k.math('POWER',k.ao(4.),1.25)
        if grave:
            h=k.tex(grave);creux=k.math('MULTIPLY',creux,k.borne(h,.20,.55,.26,1.))
        c=k.mix(k.borne(n,.36,.62),tuple(v*.62 for v in clair),clair)
        c=k.mix(creux,sombre,c);k.lie(c,'Base Color')
        k.lie(k.borne(k.math('ADD',n,k.math('MULTIPLY',k.math('SUBTRACT',fin,.5),.5)),.32,.70,rug[1],rug[0]),'Roughness')
        b1=k.bosse(fin,.35,.35)
        if grave:b1=k.bosse(h,2.2,.9,b1)
        k.lie(b1,'Normal');return k.m
    M['or']=metal('OrVieux',(1.,.69,.35),(.10,.044,.016))
    M['or_grave']=metal('OrGrave',(1.,.68,.34),(.075,.032,.012),g)
    M['or_frise']=metal('OrFrise',(1.,.70,.36),(.085,.036,.013),image('frise',cache(travail,'frise',tex_frise)[0],False),(.18,.36))
    M['or_fin']=metal('OrFin',(1.,.72,.38),(.16,.07,.025),rug=(.16,.32))
    M['acier']=metal('Argent',(.62,.60,.58),(.05,.04,.035),rug=(.22,.42))
    # Laque et chair des vagues.
    a,b=cache(travail,'laque',lambda:tex_laque(0,0,G1-LAQUE_X,hB));ia=image('laque',a)
    k=Noeuds('Laque',Roughness=.42);k.p.inputs['Specular IOR Level'].default_value=.05
    k.p.inputs['Coat Weight'].default_value=.05;k.p.inputs['Coat Roughness'].default_value=.14
    k.lie(k.tex(ia,etendre='EXTEND'),'Base Color');k.lie(k.bosse(k.bruit(.03,3.),3.,.25),'Normal');M['laque']=k.m
    a,b=cache(travail,'ecume',tex_ecume);ia,ib=image('ecume',a),image('ecume_h',b,False)
    k=Noeuds('Jade',Roughness=.36);k.p.inputs['Specular Tint'].default_value=(.30,.95,.82,1.);k.p.inputs['Specular IOR Level'].default_value=.30
    c=k.mix(k.math('POWER',k.ao(6.),1.2),lin(3,20,26),k.tex(ia,etendre='EXTEND'))
    k.lie(c,'Base Color');k.lie(k.bosse(k.tex(ib,etendre='EXTEND'),1.6,.6),'Normal');M['jade']=k.m
    # Soie rouge.
    k=Noeuds('Soie',Roughness=.46);k.p.inputs['Sheen Weight'].default_value=.6;k.p.inputs['Sheen Roughness'].default_value=.35
    k.p.inputs['Sheen Tint'].default_value=(1.,.45,.30,1.);k.p.inputs['Specular IOR Level'].default_value=.45
    c=k.mix(k.bruit(.12,4.),lin(100,9,10),lin(168,27,21));c=k.mix(k.math('POWER',k.ao(3.5),1.4),lin(34,2,3),c)
    k.lie(c,'Base Color');M['soie']=k.m
    k=Noeuds('FilCouture',Roughness=.7);k.p.inputs['Base Color'].default_value=(*lin(196,150,92),1.);M['fil']=k.m
    k=Noeuds('Nuit',Roughness=.4);k.p.inputs['Specular IOR Level'].default_value=.3;k.p.inputs['Coat Weight'].default_value=.25;k.p.inputs['Coat Roughness'].default_value=.08
    k.lie(k.mix(k.bruit(.10,6.),lin(8,48,52),lin(38,128,116)),'Base Color');M['email']=k.m
    return M


# ================================================================ Le livre
LAQUE_X=plan(212.,148.,Z_PAGE)[0]        # bord extérieur de la page laquée
PAGE_HAUT=plan(0.,146.,Z_PAGE)[1]
PAGE_BAS=plan(0.,755.5,Z_PAGE)[1]
CARTE_X=plan(1412.,176.,Z_PAGE-4)[0]     # bord extérieur de la page de droite


def quart(u,w,p=2.3):
    t=1-np.clip(u/w,0,1)
    return np.power(np.maximum(0.,1-np.power(t,p)),1/p)


def hauteur(bloc,X):
    """Hauteur du dessus du bloc de pages, à l'abscisse X."""
    X=np.asarray(X,float);b=5.
    if bloc=='A':return b+(Z_PAGE-b)*quart(G1-X,9.)
    if bloc=='B':return b+(Z_PAGE-b)*np.minimum(quart(X-G1,84.,2.),quart(G2-X,128.,1.95))+1.5*np.sin(np.clip((X-G1)/(G2-G1),0,1)*math.pi)
    u=X-G2;return b+(Z_PAGE-b)*quart(u,128.,1.95)-6.*lisse(u,100.,450.)


def feuille(nom,bloc,i,n,x0,x1,y0,y1,mat,mat_tranche,graine,uvf=None,nx=150,ny=190,dessus=False):
    """Une feuille : nappe galbée à bords irréguliers, plus sa tranche."""
    f=(i+1)/n
    alea=random.Random(graine)
    if dessus:nx,ny=int(nx*2.6),int(ny*2.6)
    # Colonnes serrées près des pliures et des bords.
    t=np.linspace(0,1,nx);u=t-.13*np.sin(2*math.pi*t);w=np.linspace(0,1,ny);v=w-.13*np.sin(2*math.pi*w)
    U,V=np.meshgrid(u,v)
    lg,ht=x1-x0,y1-y0
    libre_g=bloc=='A';libre_d=bloc=='C'
    amp=1.5 if dessus else 1.2
    def dechire(s,g,L):
        r=amp*bruit1(s*L,g,60.)*(.55 if dessus else .35)+amp*.40*bruit1(s*L,g+1,9.)
        return r
    bg=dechire(V,graine*7+1,ht)*(1 if libre_g else 0);bd=dechire(V,graine*7+2,ht)*(1 if libre_d else 0)
    bh=dechire(U,graine*7+3,lg);bb=dechire(U,graine*7+4,lg)
    # Coins légèrement arrondis.
    r=9.
    def coin(cg,ch):
        a=np.clip(1-(U*lg if cg else (1-U)*lg)/r,0,1);b=np.clip(1-(V*ht if ch else (1-V)*ht)/r,0,1)
        return a,b
    X=x0+U*lg+bg*(1-U)**8+bd*U**8;Y=y0+V*ht+bh*(1-V)**14+bb*V**14
    for cg in ((True,) if libre_g else ())+((False,) if libre_d else ()):
        for ch in (True,False):
            a,b=coin(cg,ch);m=(a>0)&(b>0)
            na,nb=a*np.sqrt(1-b*b/2),b*np.sqrt(1-a*a/2)
            X=np.where(m,X+(a-na)*r*(1 if cg else -1),X);Y=np.where(m,Y+(b-nb)*r*(1 if ch else -1),Y)
    Z=f*hauteur(bloc,X)
    # Ondulation des bords libres.
    pres=np.maximum(np.exp(-(1-V)*ht/60.),np.exp(-V*ht/60.))
    if libre_g:pres=np.maximum(pres,np.exp(-U*lg/45.))
    if libre_d:pres=np.maximum(pres,np.exp(-(1-U)*lg/45.))
    galbe=quart(np.minimum(X-G1 if bloc!='C' else X-G2,9e9) if bloc!='A' else G1-X,80.)
    Z=Z+pres*galbe*(f*(1.1*bruit1(X,900,190.)+1.1*bruit1(Y,950,210.))+(1.2 if dessus else .22*bruit1(X,graine+50,150.)+.22*bruit1(Y,graine+51,170.)))
    if dessus and bloc=='C':
        cx=np.exp(-((1-U)*lg/80)**2)*np.exp(-((1-V)*ht/70)**2);Z=Z+7.*cx
        cx=np.exp(-((1-U)*lg/60)**2)*np.exp(-(V*ht/60)**2);Z=Z+3.*cx
    if dessus and bloc=='B':Z=Z+1.1*galbe*np.exp(-((1-V)*ht/40)**2)*(1+bruit1(X,77,190.))
    P=np.stack([X,-Y,Z],-1).reshape(-1,3)
    F=quads(ny,nx)[:,::-1]
    bord=np.minimum(np.minimum((Y-y0),(y1-Y)),np.where(libre_g,X-x0,np.where(libre_d,x1-X,99.)) if (libre_g or libre_d) else 99.)
    b=np.exp(-(np.maximum(bord,0)/.85)**1.5).reshape(-1)
    # Tranche : contour redescendu de l'épaisseur de la feuille.
    k=np.concatenate([np.arange(nx),np.arange(1,ny)*nx+nx-1,(ny-1)*nx+np.arange(nx-2,-1,-1),np.arange(ny-2,0,-1)*nx])
    ep=Z_PAGE/n*.80
    A=P[k];B=A.copy();B[:,2]-=ep
    # Le chant rentre légèrement : un trait sombre sépare les feuilles.
    Q=np.concatenate([A,B]);m=len(k)
    j=np.arange(m);j2=(j+1)%m
    G=np.stack([j,j2,m+j2,m+j],-1)+len(P)
    uv=(np.stack(uvf(X,Y),-1).reshape(-1,2) if uvf else np.zeros((len(P),2)))
    ton=alea.uniform(.72,1.08)
    tein=np.concatenate([np.full(len(P),ton),np.full(m,ton*1.02),np.full(m,ton*.80)])
    bo=np.concatenate([b,np.full(m,.95),np.full(m,.35)])
    # La nappe des feuilles du dessous n'est utile que près des bords visibles.
    return maillage(nom,np.concatenate([P,Q]),np.concatenate([F,G[:,::-1]]),[mat,mat_tranche],np.concatenate([uv,np.zeros((2*m,2))]),
                    {'teinte':tein,'bord':bo},indices=np.concatenate([np.zeros(len(F),int),np.ones(m,int)]))


class Contour:
    """Tour de couverture : points réguliers, normales, repérage par la maquette."""
    def __init__(self,x0,y0,x1,y1,r,pas=1.5):
        from traces import arrondi,repartir
        q=np.array(repartir(arrondi(x0,y0,x1,y1,r,24),pas)[:-1]);self.p=q;self.n=len(q)
        d=np.roll(q,-1,0)-np.roll(q,1,0);d/=np.linalg.norm(d,axis=1)[:,None]
        self.t=d;self.nor=np.stack([d[:,1],-d[:,0]],-1)   # vers l'extérieur (y vers le bas, sens horaire)
        self.s=np.arange(self.n)*np.linalg.norm(q[1]-q[0]);self.total=self.n*np.linalg.norm(q[1]-q[0])
    def ou(self,X,Y):return int(np.argmin(np.hypot(self.p[:,0]-X,self.p[:,1]-Y)))
    def arc(self,a,b):
        i,j=self.ou(*a),self.ou(*b)
        return np.arange(i,(j if j>i else j+self.n)+1)


def ruban(nom,contour,indices,profil,mat,uv_echelle,ferme=False,decale=None,usure=None,bosses=None,v0=0.,vv=None):
    """Balaye un profil (écart vers l'extérieur, hauteur) le long du contour."""
    p=np.asarray(profil,float)
    tg=np.gradient(p,axis=0);tg/=np.maximum(np.linalg.norm(tg,axis=1),1e-6)[:,None]
    nr=np.stack([-tg[:,1],tg[:,0]],-1)
    if nr[len(nr)//3,1]<0:nr=-nr
    i=np.asarray(indices)%contour.n
    c,no=contour.p[i],contour.nor[i]
    d=np.zeros(len(i)) if decale is None else np.asarray(decale,float)
    q=p[None]+nr[None]*d[:,None,None]
    if bosses is not None:q=q+nr[None]*bosses(contour.s[i])[:,None,None]*np.clip(p[None,:,1:2]*0+1,0,1)
    X=c[:,None,0]+no[:,None,0]*q[...,0];Y=c[:,None,1]+no[:,None,1]*q[...,0]
    P=np.stack([X,-Y,q[...,1]],-1)
    lg=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))])
    s=np.arange(len(i))*(contour.total/contour.n)
    uv=np.stack(np.broadcast_arrays(s[:,None]*uv_echelle[0],((lg-v0)*uv_echelle[1] if vv is None else np.asarray(vv))[None]),-1)
    F=quads(len(i),len(p),ferme_l=ferme)
    us=np.zeros(P.shape[:2]) if usure is None else np.broadcast_to(np.asarray(usure)[None],P.shape[:2])
    return maillage(nom,P.reshape(-1,3),F,mat,uv.reshape(-1,2),{'usure':us})


def fils(nom,brins,mat,resolution=2):
    """Beaucoup de fils dans un seul objet : brins = [(points (n,3), rayons), …]."""
    import bpy
    c=bpy.data.curves.new(nom,'CURVE');c.dimensions='3D';c.bevel_depth=1.;c.bevel_resolution=resolution;c.use_fill_caps=True
    for q,r in brins:
        q=np.asarray(q,np.float32);r=np.broadcast_to(np.asarray(r,np.float32),(len(q),))
        sp=c.splines.new('POLY');sp.points.add(len(q)-1)
        co=np.ones((len(q),4),np.float32);co[:,:3]=q
        sp.points.foreach_set('co',co.ravel());sp.points.foreach_set('radius',np.maximum(r,.02));sp.use_smooth=True
    c.materials.append(mat)
    o=bpy.data.objects.new(nom,c);bpy.context.scene.collection.objects.link(o);return o


def repere(q):
    """Tangentes, normales et binormales régulières le long d'une ligne 3D."""
    t=np.gradient(q,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]
    z=np.array((0.,0.,1.));n=np.cross(z,t);n/=np.maximum(np.linalg.norm(n,axis=1),1e-6)[:,None]
    return t,n,np.cross(t,n)


def tresse(q,rayon,pas,mat,brins=3,fins=6):
    """Tresse de soie : trois brins croisés, chacun fait de fils torsadés."""
    t,n,b=repere(q)
    s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))])
    sortie=[]
    for k in range(brins):
        a=2*math.pi*(s/pas+k/brins)
        c=q+n*(np.sin(a)*rayon*.92)[:,None]+b*(np.sin(2*a)*rayon*.50)[:,None]
        tt,nn,bb=repere(c)
        e=rayon*.62
        for j in range(fins):
            g=2*math.pi*(j/fins+s/(pas*.62))
            sortie.append((c+nn*(np.cos(g)*e*.62)[:,None]+bb*(np.sin(g)*e*.62)[:,None],e*.46))
        sortie.append((c,e*.62))
    return fils('Tresse',sortie,mat,3)


def ligne3(points,z,pas=1.):
    """Ligne de la maquette [(x, y)…] posée à la hauteur z (nombre ou liste par point)."""
    from traces import repartir
    q=np.array(points,float)
    zz=np.broadcast_to(np.asarray(z,float),(len(q),))
    P=[(*plan(x,y,h),h) for (x,y),h in zip(q,zz)]
    P=np.array([(a,-b,c) for a,b,c in P])
    d=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))])
    s=np.linspace(0,d[-1],max(4,int(d[-1]/pas)))
    return np.stack([np.interp(s,d,P[:,i]) for i in range(3)],-1)


def nappe(dos,levre,z,bombe,mat,nt=140,ns=26,vers=None):
    """Chair d'une vague tendue entre deux courbes de la maquette, bombée."""
    from traces import repartir
    def reg(q):
        q=np.array(repartir(q,1.));i=np.linspace(0,len(q)-1,nt);k=np.minimum(i.astype(int),len(q)-2);f=(i-k)[:,None]
        return q[k]*(1-f)+q[k+1]*f
    A,B=reg(dos),reg(levre);t=np.linspace(0,1,nt)[:,None];s=np.linspace(0,1,ns)[None]
    x=A[:,None,0]*(1-s)+B[:,None,0]*s;y=A[:,None,1]*(1-s)+B[:,None,1]*s
    larg=np.hypot(*(A-B).T)[:,None]
    h=z+np.minimum(bombe,larg*.30)*np.sin(np.pi*s)**.75
    X,Y=(vers or plan)(x,y,h)
    uv=np.stack(np.broadcast_arrays(t,1-s),-1)
    o=maillage('Vague',np.stack([X,-Y,h+0*X],-1).reshape(-1,3),quads(nt,ns),mat,uv.reshape(-1,2))
    return A,B


def rainure(x,centre,larg):return np.exp(-((x-centre)/larg)**2)


def couverture(M):
    """Plats de cuir, bourrelet cousu, garnitures, coins et fermoirs."""
    C=Contour(X0,Y0,X1,Y1,24.)
    # Plat intérieur.
    nx,ny=60,60
    X,Y=np.meshgrid(np.linspace(X0+10,X1-10,nx),np.linspace(Y0+10,Y1-10,ny))
    maillage('Plat',np.stack([X,-Y,0*X-.4],-1).reshape(-1,3),quads(ny,nx),M['cuir'],np.stack([X/230,Y/230],-1).reshape(-1,2),{'usure':np.full(nx*ny,.05)})
    # Bourrelet : profil adouci, de l'intérieur vers le dos.
    prof=adoucir([(-19,-.6),(-15,-.5),(-13.5,-.9),(-12.6,1.2),(-11,4.6),(-7,6.6),(-2.6,5.2),(0,1.),(.4,-5),(0,-11),(-2,-COUV_EP),(-9,-COUV_EP)],4)
    us=np.clip(rainure(prof[:,1],6.4,1.5)*.42+rainure(prof[:,0],.3,.8)*.30*(prof[:,1]<3),0,1)
    creux=.35*bruit1(C.s/C.total*1200,5,170.)+.28*bruit1(C.s/C.total*1200,6,26.)
    # Nerfs aux pliures.
    for g in (G1,G2):
        for y in (Y0,Y1):
            i=C.ou(g,y);d=np.abs(C.s-C.s[i])
            creux=creux-2.0*np.exp(-((d-17)/3.)**2)+1.5*np.exp(-(d/11.)**4)
    ruban('Bourrelet',C,np.arange(C.n),prof,M['cuir'],(1/230.,1/230.),True,creux,us)
    # Couture : un point tous les 8 points de maquette, légèrement enfoncé.
    brins=[];alea=random.Random(4)
    larg=C.total/C.n;pas=int(round(8.4/larg));lon=int(round(5.6/larg))
    for i in range(0,C.n,pas):
        k=(np.arange(i,i+lon+1))%C.n
        r=-15.6+alea.uniform(-.25,.25)
        c=C.p[k]+C.nor[k]*r
        h=.1+1.05*np.sin(np.linspace(0,math.pi,len(k)))
        brins.append((np.stack([c[:,0],-c[:,1],h],-1),.80+alea.uniform(-.1,.08)))
    fils('Couture',brins,M['fil'],3)
    # Garnitures de métal : gaines qui épousent le bourrelet.
    def gaine(a,b,mat,dedans=-21.,nervures=True,ep=1.5,v0=None):
        i=C.arc(a,b);n=len(i);s=np.arange(n)*larg;L=s[-1]
        p=adoucir([(dedans,-.4),(dedans+.4,1.9),(-15,2.2),(-12.8,3.0),(-10.6,5.6),(-7,6.8),(-2.6,5.4),(.2,1.),(.6,-5),(.2,-11),(-2,-COUV_EP-.2),(-9,-COUV_EP-.2)],4)
        d=np.full(n,ep)
        if nervures:
            for c0 in (3.,L-3.):d=d+1.5*np.exp(-((s-c0)/1.5)**2)
            for c0 in (8.,L-8.):d=d+.7*np.exp(-((s-c0)/.9)**2)
        d=np.where((s<.8)|(s>L-.8),-1.2,d)
        lp=np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
        return ruban('Gaine',C,i,p,mat,(1/96.,1/24.),False,d,None,v0=2.)
    e=70.;b=58.
    gaine((X1-e,Y0),(X1,Y0+92),M['or_grave'])            # haut droit
    gaine((X1,Y1-84),(X1-e-12,Y1),M['or_grave'])         # bas droit
    gaine((X0+e,Y1),(X0,Y1-74),M['or_grave'])            # bas gauche
    gaine((X0,Y0+88),(X0+e-4,Y0),M['or_grave'])          # haut gauche
    for h,l in ((172,20),(438,44)):gaine((X1,Y0+h),(X1,Y0+h+l),M['or_grave'])
    for h,l in ((372,40),(470,22)):gaine((X0,Y0+h+l),(X0,Y0+h),M['or_grave'])
    gaine((G1+24,Y1),(G1-24,Y1),M['or_grave'])
    # Fermoir d'argent sur la tranche droite, entre deux charnières d'or.
    ya,yb=Y0+236,Y0+306
    gaine((X1,ya-13),(X1,ya),M['or_grave'],nervures=False,ep=2.2);gaine((X1,yb),(X1,yb+13),M['or_grave'],nervures=False,ep=2.2)
    fils('Broche',[(np.array([(X1-6.5,-y,9.4) for y in np.linspace(ya-10,yb+10,30)]),3.1)],M['acier'],5)
    fils('Bagues',[(np.array([(X1-6.5,-y,9.4) for y in np.linspace(y0,y0+4.5,8)]),np.array([2.6,4.3,4.5,4.5,4.5,4.5,4.3,2.6])) for y0 in (ya-12,ya-4,(ya+yb)/2-7,(ya+yb)/2+3,yb-1,yb+7)],M['or_fin'],5)
    # Clous et cabochons des coins.
    for x,y,r in ((X1-13,Y0+13,4.6),(X1-13,Y1-13,4.6),(X0+13,Y1-13,4.6),(X0+13,Y0+13,4.6)):
        tour('Sertissure',adoucir([(r*1.75,5.5),(r*1.7,8.6),(r*1.3,9.6),(r*1.02,9.),(r*.95,7.5)],3),M['or_fin'],48,(x,-y,0),(0,0,1))
        tour('Cabochon',[(r*math.cos(a),8.+r*.72*math.sin(a)) for a in np.linspace(0,math.pi/2,14)],M['email'],48,(x,-y,0),(0,0,1))
    for (x,y) in ((X1-62,Y0+8),(X1-8,Y0+82),(X1-8,Y1-74),(X1-72,Y1-8),(X0+8,Y1-64),(X0+8,Y0+78)):
        tour('Clou',[(2.6*math.cos(a),7.+2.3*math.sin(a)) for a in np.linspace(0,math.pi/2,9)],M['or_fin'],28,(x,-y,0),(0,0,1))
    # Filets dorés estampés dans le cuir, à gauche.
    for dx,r in ((20.5,.55),(23.,.32)):
        fils('Filet',[(np.array([(X0+dx,-y,-.25) for y in np.linspace(Y0+22,Y1-22,160)]),r)],M['or_fin'],2)
    return C


def blocs(M):
    """Les trois liasses : feuilles une à une, puis les pages du dessus."""
    n=22
    ox,oy=G1-4,PAGE_HAUT-4;lB,hB=G2-G1+8,PAGE_BAS-PAGE_HAUT+8;lC=CARTE_X-G2+8
    uvB=lambda X,Y:((X-ox)/lB,1-(Y-oy)/hB);uvC=lambda X,Y:((X-(G2-4))/lC,1-(Y-oy)/hB)
    alea=random.Random(12)
    for i in range(n):
        f=(i+1)/n;d=i==n-1;sortie=(1-f)
        bas=PAGE_BAS+sortie*1.6+(0 if d else alea.uniform(-1.1,1.5));haut=PAGE_HAUT-sortie*2+(0 if d else alea.uniform(-1.,1.))
        g=LAQUE_X-sortie*33+(0 if d else alea.uniform(-1.3,1.3)+1.5);dr=CARTE_X+sortie*18+(0 if d else alea.uniform(-1.,1.)+.5)
        if not d:feuille('A%d'%i,'A',i,n,g,G1-.5,haut,bas,M['tranche'],M['tranche'],100+i)
        feuille('B%d'%i,'B',i,n,G1+.5,G2-.5,haut,bas,M['page'] if d else M['tranche'],M['tranche'],200+i,uvB if d else None,dessus=d)
        feuille('C%d'%i,'C',i,n,G2+.5,dr,haut,bas,M['carte'] if d else M['tranche'],M['tranche'],300+i,uvC if d else None,dessus=d)


def page_laquee(M,a):
    """Plaque de laque sertie d'or : cadre gravé, coins ouvragés, vague de jade en relief."""
    from traces import arrondi,cercle,chemin,repartir
    x0,x1,y0,y1=LAQUE_X,G1-1.,PAGE_HAUT,PAGE_BAS
    z=Z_PAGE+1.6
    nx,ny=160,90
    # Les coins de gauche suivent l'arrondi du cadre : rangées serrées en haut et en bas.
    rc=12.;c=rc*(1-np.cos(np.linspace(0,math.pi/2,14)));rang=np.concatenate([c,np.linspace(rc,y1-y0-rc,ny)[1:-1],(y1-y0-c)[::-1]]);ny=len(rang)
    U,V=np.meshgrid(np.linspace(0,1,nx),rang)
    d=np.minimum(np.minimum(V,y1-y0-V),rc);g=x0+rc-np.sqrt(np.maximum(rc*rc-(rc-d)**2,0))
    X=g+(x1-g)*U;Y=y0+V;U=(X-x0)/(x1-x0)
    dh=lambda X:(Z_PAGE-5.)*(quart(G1-np.asarray(X,float),9.)-1.)
    Z=z+dh(X)+1.6*np.sin(np.clip(U*1.06,0,1)*math.pi)-1.6
    P=np.stack([X,-Y,Z],-1).reshape(-1,3)
    lh=PAGE_BAS-PAGE_HAUT+8
    maillage('Laque',P,quads(ny,nx),M['laque'],np.stack([(X-x0)/(G1-x0),1-(Y-y0+4)/lh],-1).reshape(-1,2))
    # Chant de la plaque.
    fr=x1-3.                                  # le cadre s'arrête avant la pliure
    K=Contour(x0,y0,fr,y1,11.,1.2)
    bande=adoucir([(1.2,-5.),(1.4,-1.),(.6,1.6),(-1.4,2.5),(-2.6,1.6),(-3.2,.9),(-8.6,.9),(-9.2,1.7),(-10.2,2.1),(-11.2,1.3),(-11.4,-.6)],3)+np.array((0,z))
    ruban('Cadre',K,np.arange(K.n),bande,M['or_frise'],(round(K.total/20.)/K.total,1.),True,.12*bruit1(K.s/K.total*900,8,50.),vv=np.clip((-bande[:,0]-2.4)/7.,.01,.99))
    # Filet intérieur, entaillé en haut par des quarts de vague ; en bas, la houle prend la place.
    m=15.5;r=20.
    ix0,iy0,ix1,iy1=x0+m,y0+m,fr-13.8,y1-12.
    q=[(ix1,iy1),(ix1,iy0+r)]
    q+=[(ix1+r*math.cos(math.radians(90+k*90/24)),iy0+r*math.sin(math.radians(90+k*90/24))) for k in range(25)]
    q+=[(ix0+r*math.cos(math.radians(k*90/24)),iy0+r*math.sin(math.radians(k*90/24))) for k in range(25)]
    q+=[(ix0,iy0+r),(ix0,iy1)]
    fils('FiletInterieur',[(np.array([(x,-y,z+.6) for x,y in repartir(q,1.2)]),.85)],M['or_fin'],4)
    for cx,sx in ((ix1,-1),(ix0,1)):
        cy=iy0
        for rr,e in ((14.6,.62),(10.,.55),(5.8,.5)):
            an=np.linspace(0,math.pi/2,24)
            fils('Ecaille',[(np.stack([cx+sx*rr*np.cos(an),-(cy+rr*np.sin(an)),0*an+z+.5],-1),e*np.sin(np.linspace(.25,math.pi-.25,24))**.4)],M['or_fin'],3)
        # Rinceau qui s'enroule autour du filet, sur les deux bords.
        for axe in (0,1):
            c=repartir(chemin('M%.1f 1.2 C 27 -3.4 36 -5 44 -2.6 C 50 -.6 50.5 5 46 5.4 C 42.8 5.6 42.2 2.2 44.6 1.6'%(r-1)),.8)
            pts=np.array([((cx+sx*u,-(cy+v)) if axe==0 else (cx+sx*v,-(cy+u))) for u,v in c]);t=np.linspace(0,1,len(pts))
            fils('Rinceau',[(np.column_stack([pts,np.full(len(pts),z+1.)]),1.15*np.sin(np.clip(t*.94+.06,0,1)*math.pi)**.6+.25)],M['or_fin'],4)
        tour('PerleCoin',[(2.7*math.cos(b),z+2.4*math.sin(b)) for b in np.linspace(0,math.pi/2,9)],M['or_fin'],28,(cx+sx*2.2,-(cy+2.2),0),(0,0,1))
    # La vague : trois lames bombées, serties d'or, sur deux rides basses.
    zz=z+.5
    ordre=(('volute',0.,5.),('moyenne',2.2,5.),('grande',4.4,7.5))
    for nom,dz,bb in ordre:
        dos,levre=(chemin(d,30) for d in VAGUES[nom])
        A,B=nappe(dos,levre,zz+dz,bb,M['jade'])
        t=np.linspace(0,1,len(A));k=1.3 if nom=='grande' else 1.
        for Q,e in ((A,1.45),(B,1.15)):
            L3=ligne3(Q,zz+dz+.9);u=np.linspace(0,1,len(L3))
            fils('Sertis',[(L3,k*e*(.35+.65*np.sin(np.clip(.12+u*.80,0,1)*math.pi)**.7))],M['or_fin'],5)
        # Nervures d'or le long des filets d'eau.
        larg=np.hypot(*(A-B).T)
        for s,d0,d1,e in ((.30,.16,.90,.62),(.56,.34,.97,.72),(.78,.22,.80,.50)):
            i=np.arange(int(d0*len(A)),int(d1*len(A)))
            Q=A[i]*(1-s)+B[i]*s;h=zz+dz+np.minimum(bb,larg[i]*.30)*np.sin(np.pi*s)**.75+.15
            L3=ligne3(Q,h);u=np.linspace(0,1,len(L3))
            fils('Nervure',[(L3,k*e*np.sin(np.clip(u,.02,.98)*math.pi)**.6)],M['or_fin'],4)
    for j,d in enumerate(RIDES):
        q=chemin(d,30);bas=[(x,747.) for x,_ in q]
        nappe(q,bas,zz+11.5,2.,M['jade'],160,10)
        L3=ligne3(q,zz+12.5);u=np.linspace(0,1,len(L3))
        fils('Sertis',[(L3,1.15*np.sin(np.clip(u,.03,.97)*math.pi)**.35)],M['or_fin'],5)
    # Gouttes d'écume.
    for x,y,rr in ((391,688,2.0),(397,699,1.3),(389,677,1.2),(403,686,.9)):
        X_,Y_=plan(x,y,zz+2);tour('Goutte',[(rr*math.cos(b),zz+1.5+rr*math.sin(b)) for b in np.linspace(-1.2,math.pi/2,12)],M['or_fin'],24,(X_,-Y_,0),(0,0,1))


def cordon(M,a):
    """Cordon tressé, anneau, médaillon de jade à la vague et pompon."""
    from traces import chemin,cercle
    # Ligne moyenne en points de maquette, puis hauteur : il vient de derrière et passe le bord.
    q=np.array(chemin('M240 150 C 238 134 232 119 216 119 C 194 120 181 146 176 178 C 171 206 172 226 168 250 C 164 276 160 300 156 328',30))
    t=np.linspace(0,1,len(q))
    h=np.interp(np.arange(len(q)),(0,10,20,28,38,52,len(q)-1),(-34,-30,-4,14,17,10.,11.))
    L3=ligne3(q,h,.7)
    k=np.ones(9)/9
    for i in (1,2):L3[4:-4,i]=np.convolve(L3[:,i],k,'valid')
    tresse(L3,5.4,25.,M['soie'])
    def le_long(y):
        i=int(np.argmin(np.abs(ecran(L3[:,0],-L3[:,1],L3[:,2])[1]-y)));d=L3[min(i+6,len(L3)-1)]-L3[max(i-6,0)]
        return L3[i],d/np.linalg.norm(d)
    def bague(y,r,l,mat):
        c,d=le_long(y)
        p=adoucir([(r*.80,-l/2),(r*1.05,-l/2),(r*1.12,-l*.36),(r*.98,-l*.27),(r*1.04,-l*.12),(r*1.10,0),(r*1.04,l*.12),(r*.98,l*.27),(r*1.12,l*.36),(r*1.05,l/2),(r*.80,l/2)],3)
        tour('Bague',p,mat,72,c,d,(6.,1/14.))
    bague(247,10.6,17.,M['or_grave']);bague(236.5,9.4,3.6,M['or_fin']);bague(257.5,9.4,3.6,M['or_fin'])
    bague(160,8.2,7.,M['or_fin'])
    # Médaillon.
    zc=9.;cx,cy=plan(151.,357.,zc)
    c=(cx,-cy,0);ax=(0,0,1);R=28.
    tour('MedaillonOr',adoucir([(R*.98,1.),(R,4.),(R*.985,zc+1.5),(R*.93,zc+3.4),(R*.87,zc+2.8),(R*.845,zc+1.2),(R*.825,zc+1.8),(R*.80,zc+1.6),(R*.785,zc-.5)],4),M['or'],120,c,ax)
    tour('MedaillonJade',[(R*.80*u,zc-.6+2.4*(1-u*u)) for u in np.linspace(1,0,16)],M['email'],96,c,ax)
    perles=[]
    for i in range(44):
        an=2*math.pi*i/44;perles.append((np.array([(cx+R*.905*math.cos(an)*k,-cy+R*.905*math.sin(an)*k,zc+3.1) for k in (.985,1.,1.015)]),(.75,1.,.75)))
    fils('Grenetis',perles,M['or_fin'],3)
    f=lambda x,y,h:(cx+x+0*h,cy+y+0*h)
    mz=zc+1.2
    for dos,levre,dz,bb in (('M-17 10 C -13 9 -11 2 -7 -4 C -3 -10 5 -13 11 -9 C 15 -6 16 -1 14 3','M9 15 C 2 14 -2 9 -2 3 C -2 -3 4 -6 8 -4 C 11 -3 13 0 14 3',0.,2.2),
                         ('M-14 14 C -6 8 2 9 8 11 C 12 12 16 11 19 7','M-8 19 C -2 15 4 17 9 17 C 14 16 17 12 19 7',1.2,1.6)):
        A,B=nappe(chemin(dos,20),chemin(levre,20),mz+dz,bb,M['jade'],70,14,f)
        for Q,e in ((A,1.05),(B,.85),(A*.55+B*.45,.5)):
            n=len(Q);u=np.linspace(0,1,n)
            fils('VagueMedaillon',[(np.column_stack([cx+Q[:,0],-(cy+Q[:,1]),np.full(n,mz+dz+(1.1 if e>.6 else 2.6))]),e*(.35+.65*np.sin(np.clip(.08+u*.86,0,1)*math.pi)**.6))],M['or_fin'],4)
    # Bélières.
    for y,s in ((326.5,1),(387.,-1)):
        X_,Y_=plan(154. if s>0 else 149.,y,zc+1)
        an=np.linspace(0,2*math.pi,40);fils('Beliere',[(np.column_stack([X_+4.6*np.cos(an),-Y_+5.2*np.sin(an),zc+1.5+0*an]),1.35)],M['or'],4)
    # Pompon : tête d'or, ligature, fils de soie qui tombent.
    alea=random.Random(21)
    tx,ty=plan(148.,398.,10.);bx,by=plan(141.,508.,8.)
    ax=np.array((bx-tx,-(by-ty),0.));L=np.linalg.norm(ax);ax/=L
    co=np.array((ax[1],-ax[0],0.));co=-co if co[0]<0 else co;zv=np.array((0,0,1.))
    o0=np.array((tx,-ty,11.))
    tour('PomponTete',adoucir([(1.5,-7),(5.,-6),(8.6,-1),(9.2,4),(7.6,8),(6.2,9.4),(7.6,10.4),(8.,12.4),(6.6,14.),(8.6,15.5),(9.4,19.),(8.8,20.5),(7.,20.8)],3),M['or_grave'],64,o0,ax,(4.,1/18.))
    brins=[]
    for i in range(760):
        an=alea.uniform(0,2*math.pi);r=math.sqrt(alea.random())
        u,w=r*math.cos(an),r*math.sin(an)
        lg=L-alea.uniform(0,7)-4*abs(u)**3
        ph=alea.uniform(0,6.3);am=alea.uniform(.2,1.5)
        v=np.linspace(0,1,16)
        ev=7.6+7.6*(1-np.exp(-v*3.2))+1.6*v
        lat=u*ev+am*np.sin(v*5+ph)*v+1.8*np.sin(v*2.2)*v
        prof=np.maximum(w*ev*.72,-8.6)
        p=o0+ax*(19.5+(lg-19.5)*v)[:,None]+co*lat[:,None]+zv*prof[:,None]
        brins.append((p,alea.uniform(.30,.50)*np.interp(v,(0,.85,1),(1,1.05,.55))))
    fils('PomponFils',brins,M['soie'],1)


def livre(travail,echantillons,pixels,cadre=CADRE_LIVRE):
    """Monte la scène du livre et la rend sans la table (elle n'éclaire que par rebond)."""
    s=scene_neuve(cadre,pixels,echantillons)
    eclairer(s,True)
    M=matieres(travail)
    couverture(M);blocs(M);page_laquee(M,None);cordon(M,None)
    return s,M


def sol(s,mat,x=(-1500,3200),y=(-1500,900)):
    c=[salle(x[0],y[0],0),salle(x[1],y[0],0),salle(x[1],y[1],0),salle(x[0],y[1],0)]
    return maillage('Sol',c,[(0,1,2,3)],mat,lisse_=False)


# ================================================================ La table, la lanterne et la tasse
def repere_salle(x,avant,tourne=0.):
    """Matrice d'un objet posé sur la table : z local vers le haut, y local vers le fond."""
    from mathutils import Matrix
    c,s=math.cos(tourne),math.sin(tourne)
    ex=np.array((1.,0,0));ey=-AVANT;o=salle(x,avant,0.)
    a=ex*c+ey*s;b=-ex*s+ey*c
    return Matrix([[a[i],b[i],HAUT[i],o[i]] for i in range(3)]+[[0,0,0,1]])


def pave(mx,centre,dims,mat,biseau=1.,segments=2,conique=None):
    """Bloc biseauté dans un repère local ; `conique` rétrécit le dessus."""
    import bpy,bmesh
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1.)
    for v in bm.verts:
        k=conique if (conique is not None and v.co.z>0) else 1.
        v.co=(centre[0]+v.co.x*dims[0]*k,centre[1]+v.co.y*dims[1]*k,centre[2]+v.co.z*dims[2])
    if biseau:bmesh.ops.bevel(bm,geom=list(bm.edges),offset=biseau,segments=segments,affect='EDGES',profile=.6)
    bm.normal_update();me=bpy.data.meshes.new('Pave');bm.to_mesh(me);bm.free();me.materials.append(mat)
    o=bpy.data.objects.new('Pave',me);o.matrix_world=mx;bpy.context.scene.collection.objects.link(o);return o


def tex_papier(w=256,h=384):
    """Papier huilé éclairé par la flamme : cœur clair, bords ambrés, fibres."""
    y,x=np.mgrid[0:h,0:w].astype(np.float32);u=(x/w-.5)*2;v=y/h
    f=np.exp(-((u/.90)**2+((v-.58)/.58)**2));coeur=np.exp(-((u/.24)**2+((v-.64)/.17)**2))
    n=fbm(h,w,1.5,3,2.);fi=fbm(h,w,.9,5,10.,None,(.5,3.))
    e=(.12+.95*f+3.2*coeur)*(.72+.56*n)*(.92+.16*fi)
    c=melange(np.array((1.,.30,.055),np.float32),np.array((1.,.58,.20),np.float32),np.clip(f*1.05,0,1)[...,None])
    return c*e[...,None]


def avant_plan(travail,echantillons,pixels):
    """Table, lanterne allumée, tasse et plateau, sur fond transparent, avec la mise au point sur le livre."""
    import bpy
    s=scene_neuve(CADRE_TABLE,pixels,echantillons)
    eclairer(s,False)
    k=s.camera.data;k.dof.use_dof=True;k.dof.focus_distance=D-290.;k.dof.aperture_fstop=k.lens*1e-3/(2*17.);k.dof.aperture_blades=8
    # Plateau de planches.
    a,b,u_=cache(travail,'bois',tex_bois);ia,ib=image('bois',a),image('bois_h',b,False)
    iu=image('bois_u',u_[::4,::4],False)
    k=Noeuds('Bois');co=k.tex(ia);he=k.tex(ib);us=k.tex(iu)
    k.lie(k.mix(k.math('POWER',k.ao(26.,6),1.1),lin(8,4,4),co),'Base Color')
    k.lie(k.borne(k.math('ADD',k.math('MULTIPLY',us,.7),k.math('MULTIPLY',he,.3)),.30,.72,.24,.50),'Roughness')
    k.p.inputs['Specular IOR Level'].default_value=.34
    k.lie(k.bosse(he,3.4,.75,k.bosse(k.bruit(.012,3.,.5),16.,.55)),'Normal');bois=k.m
    arriere,devant=-1080.,620.
    nx=(-420.,1780.);na=26
    # Arête arrière arrondie : quelques lignes de plus en profondeur.
    prof=[(devant,0.),(arriere+10,0.)]+[(arriere+10-10*math.sin(t),-10+10*math.cos(t)) for t in np.linspace(.15,math.pi/2,8)]+[(arriere,-60.)]
    P=[];U=[]
    for av,h in prof:
        for x in nx:P.append(salle(x,av,h));U.append(((x-nx[0])/2200.,(av-arriere+ -h*.6)/1700.))
    table=maillage('Table',P,quads(len(prof),2),bois,U)
    # La flamme éclaire la table et la tasse ; la cage, elle, se découpe sur le papier lumineux.
    eclaires=bpy.data.collections.new('Eclaires');eclaires.objects.link(table)
    bpy.data.objects['Lanterne'].light_linking.receiver_collection=eclaires
    M=dict()
    def cuivre(nom,clair,sombre,rug):
        k=Noeuds(nom,Metallic=1.);n=k.bruit(.05,6.,.62);f=k.bruit(.6,4.)
        c=k.mix(k.borne(n,.36,.64),tuple(v*.45 for v in clair),clair);c=k.mix(k.math('POWER',k.ao(8.),1.4),sombre,c)
        k.lie(c,'Base Color');k.lie(k.borne(k.math('ADD',n,k.math('MULTIPLY',k.math('SUBTRACT',f,.5),.6)),.3,.7,rug[1],rug[0]),'Roughness')
        k.lie(k.bosse(f,.6,.35),'Normal');return k.m
    M['cuivre']=cuivre('Cuivre',(.52,.25,.115),(.05,.018,.008),(.24,.50));M['sombre']=cuivre('Bronze',(.17,.080,.038),(.02,.008,.004),(.30,.55));M['laiton']=cuivre('Laiton',(1.,.68,.34),(.08,.035,.012),(.20,.42))
    # Lanterne.
    mx=repere_salle(LANTERNE[0],LANTERNE[1],math.radians(24.));B=lambda c,d,m='cuivre',e=1.2,co=None:pave(mx,c,d,M[m],e,2,co)
    B((0,0,4),(90,90,8));B((0,0,11),(80,80,7),'laiton');B((0,0,16),(74,74,5))
    for sx in (-1,1):
        for sy in (-1,1):
            B((sx*33,sy*33,84),(6.4,6.4,134),'sombre',1.4)
            for h in (24,144):B((sx*33,sy*33,h),(9,9,6),'laiton',1.6)
            p=mx@__import__('mathutils').Vector((sx*41,sy*41,-1.));tour('Pied',adoucir([(5,0),(6,2),(4,5),(5,8)],3),M['laiton'],24,p,HAUT)
    for sx,sy in ((1,0),(-1,0),(0,1),(0,-1)):
        L=lambda t,h,lt,lh,e=1.8,m='sombre':B((sx*32+(0 if sx else t),sy*32+(0 if sy else t),h),((e if sx else lt),(e if sy else lt),lh),m,.5)
        L(0,27,62,4.);L(0,141,62,4.);L(0,120,60,2.2);L(0,46,60,2.2)
        for t in (-16,16):L(t,84,2.2,114)
        for t in (-24,-8,8,24):L(t,130.5,2.,19,1.6)
    B((0,0,152),(84,84,7));B((0,0,157.5),(76,76,5),'laiton')
    # Toit galbé à quatre pans.
    n=16;R=[]
    for i in range(n):
        t=i/(n-1);R.append((46*(1-t)**1.0*(.72+.28*(1-t))+13*t+5*max(0,1-t*7),159+44*t**1.25))
    P=[];
    for r,h in R:
        for j in range(4):
            an=math.pi/4+j*math.pi/2;P.append(mx@__import__('mathutils').Vector((r*1.414*math.cos(an),r*1.414*math.sin(an),h)))
    maillage('Toit',np.array([tuple(p) for p in P]),quads(n,4,ferme_c=True),M['cuivre'],lisse_=False)
    for j in range(4):
        an=math.pi/4+j*math.pi/2
        fils('Arete',[(np.array([tuple(mx@__import__('mathutils').Vector((r*1.414*math.cos(an),r*1.414*math.sin(an),h+.4))) for r,h in R]),2.1)],M['laiton'],4)
    c=salle(*LANTERNE,0)
    tour('Cheminee',adoucir([(15,200),(17,203),(13,205),(12.5,214),(18,217),(18.5,220),(10,226),(4,229),(4,233),(0.1,234)],3),M['cuivre'],48,c,HAUT)
    an=np.linspace(0,2*math.pi,60);ce=salle(*LANTERNE,246)
    fils('Anse',[(ce+np.outer(np.cos(an)*13.5*.94,(1,0,0))+np.outer(np.cos(an)*13.5*.34,AVANT)+np.outer(np.sin(an)*13.5,HAUT),1.9)],M['laiton'],5)
    # Papier lumineux : quatre panneaux qui n'arrêtent pas la lumière de la flamme.
    pi=cache(travail,'papier',tex_papier)[0]
    im=image('papier',pi,False);k=Noeuds('Papier',Roughness=.8);k.p.inputs['Base Color'].default_value=(.10,.05,.02,1.)
    k.lie(k.tex(im,etendre='EXTEND'),'Emission Color');k.p.inputs['Emission Strength'].default_value=2.1
    for sx,sy in ((1,0),(-1,0),(0,1),(0,-1)):
        q=[(sx*30+(0 if sx else t),sy*30+(0 if sy else t),h) for h in (22,146) for t in (-31,31)]
        o=maillage('PanneauPapier',np.array([tuple(mx@__import__('mathutils').Vector(p)) for p in q]),[(0,1,3,2)],k.m,[(0,0),(1,0),(0,1),(1,1)],lisse_=False)
        o.visible_shadow=False
    # Plateau rond de bois laqué et tasse céladon.
    k=Noeuds('Plateau',Roughness=.30);n=k.bruit(.03,5.)
    k.lie(k.mix(n,lin(40,15,11),lin(92,42,28)),'Base Color');k.p.inputs['Coat Weight'].default_value=.5;k.lie(k.bosse(k.bruit(.4,4.),.5,.3),'Normal')
    cp=salle(salle_x(84.,440.),440.,0)
    pl=tour('PlateauRond',adoucir([(0.1,4),(100,4),(118,4.4),(124,6),(127,13),(130,15.5),(133.5,14),(134,8),(128,2),(122,0)],3),k.m,160,cp,HAUT)
    eclaires.objects.link(pl)
    pf=tour('PlateauFilet',[(130.2+1.5*math.cos(t),15.+1.4*math.sin(t)) for t in np.linspace(0,math.pi,8)],M['laiton'],160,cp,HAUT)
    eclaires.objects.link(pf)
    def ceramique():
        k=Noeuds('Celadon',Roughness=.16);k.p.inputs['Coat Weight'].default_value=.8;k.p.inputs['Coat Roughness'].default_value=.05
        g=k.n('NewGeometry').outputs['Position']
        n=k.bruit(.035,6.,.6);m_=k.bruit(.22,5.,.65)
        c=k.mix(k.borne(n,.34,.66),lin(26,76,80),lin(108,166,154));c=k.mix(k.borne(m_,.56,.74,0.,.65),c,lin(38,46,40))
        h=k.attribut('levre');c=k.mix(h,c,lin(112,72,42))
        v=k.n('TexVoronoi',{'Vector':g,'Scale':.13},feature='DISTANCE_TO_EDGE').outputs[0]
        c=k.mix(k.borne(v,0.,.035,.45,0.),c,lin(20,34,34))
        k.lie(c,'Base Color');k.lie(k.bosse(m_,1.2,.25),'Normal');return k.m
    cer=ceramique()
    def tasse(x,av,r,hz):
        c=salle(x,av,hz);q=r/36.
        p=adoucir([(17,0),(19.5,.5),(20,4.5),(23,7),(31,17),(35,31),(35.6,46),(36.4,53),(35.6,55),(33.6,54),(32.4,46),(31,30),(24,13),(10,8),(.1,7.5)],3)*q
        o=tour('Tasse',p,cer,120,c,HAUT);eclaires.objects.link(o)
        lv=np.repeat(np.exp(-((p[:,1]-54.*q)/(2.2*q))**2)*.95+np.exp(-((p[:,1])/(3.*q))**2)*.8*(p[:,0]>12*q),120)
        o.data.attributes.new('levre','FLOAT','POINT').data.foreach_set('value',lv.astype(np.float32))
        k=Noeuds('The',Roughness=.05);k.p.inputs['Base Color'].default_value=(*lin(74,38,12),1.)
        tour('The',[(.1,43*q),(32.3*q,43*q)],k.m,60,c,HAUT)
    tasse(salle_x(62.,452.),452.,36.,4.4)
    # Reflets de la taverne sur le bois : une carte lumineuse que seule la table voit.
    W,H=1024,256;y,x=np.mgrid[0:H,0:W].astype(np.float32);x/=W;y=1-y/H
    c=np.zeros((H,W,3),np.float32)+np.array((.030,.018,.014),np.float32)
    for px,py,sx,sy,co,f in ((.12,.45,.030,.30,(1.,.45,.14),2.6),(.27,.55,.020,.22,(1.,.5,.18),2.0),(.36,.50,.045,.30,(.35,.50,1.),.16),(.47,.60,.022,.25,(1.,.5,.2),1.5),(.60,.45,.020,.22,(1.,.48,.17),2.0),(.71,.50,.045,.30,(.35,.50,1.),.16),(.79,.60,.022,.22,(1.,.5,.18),2.2),(.90,.45,.026,.26,(1.,.46,.15),2.0),(.97,.5,.03,.3,(.4,.55,1.),.3)):
        c+=np.exp(-((x-px)/sx)**2-((y-py)/sy)**2)[...,None]*np.array(co,np.float32)*f
    k=Noeuds('Reflets');k.p.inputs['Base Color'].default_value=(0,0,0,1);k.p.inputs['Specular IOR Level'].default_value=0
    k.lie(k.tex(image('reflets',c,False),etendre='EXTEND'),'Emission Color');k.p.inputs['Emission Strength'].default_value=1.15
    o=maillage('Reflets',[salle(-500,-1500,0),salle(2000,-1500,0),salle(2000,-1500,520),salle(-500,-1500,520)],[(0,1,2,3)],k.m,[(0,0),(1,0),(1,1),(0,1)],lisse_=False)
    o.visible_camera=False;o.visible_diffuse=False;o.visible_shadow=False
    return s


# ================================================================ La taverne, au loin
def taverne(travail,echantillons,pixels):
    """Salle à charpente courbe, en mètres, vue de face : elle sera rendue très floue."""
    import bpy
    s=scene_neuve(CADRE_TABLE,pixels,echantillons,False)
    F=1250.;HZ=350.
    c=s.camera;c.location=(0,0,1.65);c.rotation_euler=(math.pi/2,0,0)
    c.data.lens=36.*F/1536.;c.data.shift_x=0;c.data.shift_y=(HZ-432.)/1536.*-1.*-1.;c.data.clip_start=.05
    c.data.shift_y=(HZ-432.)/1536.
    ici=lambda x,y,p:((x-768)*p/F,p,1.65-(y-HZ)*p/F)
    m=bpy.data.worlds.new('Nuit');s.world=m;m.use_nodes=True
    m.node_tree.nodes['Background'].inputs[0].default_value=(.042,.040,.062,1.);m.node_tree.nodes['Background'].inputs[1].default_value=1.
    def bois(nom,a,b,e=3.):
        k=Noeuds(nom,Roughness=.5);g=k.n('NewGeometry').outputs['Position']
        mp=k.n('Mapping',{'Vector':g,'Scale':(6.,6.,.8)});n=k.n('TexNoise',{'Vector':mp.outputs[0],'Scale':e,'Detail':5.}).outputs[0]
        k.lie(k.mix(n,lin(*a),lin(*b)),'Base Color');return k.m
    char=bois('Charpente',(44,22,15),(112,64,42));mur=bois('Mur',(40,24,20),(86,54,42),1.5);solm=bois('Plancher',(38,21,15),(96,58,40),1.2)
    from mathutils import Matrix
    I=Matrix.Identity(4)
    B=lambda c,d,m,e=.02:pave(I,c,d,m,e,1)
    B((0,9,-.05),(24,22,.1),solm,0);B((0,16.6,3),(24,.2,7),mur,0);B((0,9,6.1),(24,22,.1),mur,0)
    for sx in (-1,1):B((sx*11.6,9,3),(.2,22,7),mur,0)
    def emis(nom,c,f):
        k=Noeuds(nom);k.p.inputs['Base Color'].default_value=(0,0,0,1);k.p.inputs['Emission Color'].default_value=(*c,1.);k.p.inputs['Emission Strength'].default_value=f;return k.m
    # Crépuscule sur les toits d'Oréa, peint : indigo en haut, mauve à l'horizon, quelques lampes.
    W,H=512,512;y,x=np.mgrid[0:H,0:W].astype(np.float32);v=y/H
    cie=melange(np.array((.050,.095,.27),np.float32),np.array((.24,.25,.46),np.float32),lisse(v,.0,.62)[...,None])
    cie=melange(cie,np.array((.50,.33,.38),np.float32),(np.exp(-((v-.66)/.10)**2)*.7)[...,None])*(.75+.5*fbm(H,W,1.9,5,1.))[...,None]
    toits=[[(cx-l,512),(cx-l,512*h),(cx-l*1.45,512*h),(cx-l*.7,512*(h-.05)),(cx,512*(h-.11)),(cx+l*.7,512*(h-.05)),(cx+l*1.45,512*h),(cx+l,512*h),(cx+l,512)] for cx,l,h in ((60,46,.80),(168,60,.72),(290,44,.83),(392,70,.74),(500,40,.80))]
    cie=melange(cie,np.array((.022,.030,.075),np.float32),(aplats(toits,(W,H),1.)*.9)[...,None])
    k=Noeuds('Crepuscule');k.p.inputs['Base Color'].default_value=(0,0,0,1);k.lie(k.tex(image('crepuscule',cie,False),etendre='EXTEND'),'Emission Color');k.p.inputs['Emission Strength'].default_value=1.2;ciel=k.m
    for x,l in ((-8.7,1.9),(-4.7,1.9),(4.9,1.9),(9.1,1.9)):
        maillage('Fenetre',[(x-l/2,16.4,1.1),(x+l/2,16.4,1.1),(x+l/2,16.4,5.7),(x-l/2,16.4,5.7)],[(0,1,2,3)],ciel,[(0,0),(1,0),(1,1),(0,1)],lisse_=False)
        for i in range(5):B((x-l/2+l*i/4,16.3,3.4),(.07,.09,4.7),char)
        for h in (1.1,1.8,2.6,3.4,4.2,5.0,5.7):B((x,16.3,h),(l+.1,.09,.07),char)
        l_=bpy.data.lights.new('Froid','AREA');l_.size=1.8;l_.energy=70;l_.color=(.35,.52,1.);o=bpy.data.objects.new('Froid',l_);o.location=(x,16.1,2.8);o.rotation_euler=(math.radians(90),0,0);o.visible_camera=False;s.collection.objects.link(o)
    # Grande fenêtre ronde au centre.
    an=np.linspace(0,2*math.pi,73)[:-1];R_=2.0;P=np.stack([R_*np.cos(an),0*an+16.4,3.65+R_*np.sin(an)],-1)
    maillage('Lune',np.concatenate([P,[(0,16.4,3.65)]]),[(i,(i+1)%72,72) for i in range(72)],ciel,np.concatenate([np.stack([.5+.5*np.cos(an),.5+.5*np.sin(an)],-1),[(.5,.5)]]),lisse_=False)
    fils('LuneCadre',[(np.concatenate([P,P[:1]])-np.array((0,.12,0)),.12)],char,4)
    for d in (-1.2,-.6,0,.6,1.2):
        g=math.sqrt(R_**2-d*d);B((d,16.3,3.65),(.06,.07,2*g),char);B((0,16.3,3.65+d),(2*g,.07,.06),char)
    # Charpente : poteaux, arcs de coque de navire, pannes.
    def arc(p,q,fl,e):
        t=np.linspace(0,1,40);p,q=np.array(p),np.array(q)
        L=p+(q-p)*t[:,None]+np.array((0,0,1.))*(fl*np.sin(t*math.pi/2)**1.4*(1-t*0))[:,None]*0
        L[:,2]=p[2]+(q[2]-p[2])*np.sin(t*math.pi/2)**.8;L[:,0]=p[0]+(q[0]-p[0])*(1-np.cos(t*math.pi/2))**.9
        fils('Arc',[(L,e)],char,3)
    for prof,xs,z0,z1,e in ((5.6,(-2.50,2.62),2.0,4.6,.15),(9.,(-6.2,-2.1,2.3,6.3),2.3,4.5,.17),(13.,(-7.4,-3.3,3.4,7.6),2.5,5.2,.19)):
        for x in xs:
            B((x,prof,2.9),(e*2.1,e*2.1,5.8),char,.04)
            for h in (.5,z0-.15):B((x,prof,h),(e*2.7,e*2.7,.16),char,.04)
            for sx in (-1,1):arc((x,prof,z0),(x+sx*1.75,prof,z1),0,e*.72)
        B((0,prof,z1+.12),(22,e*1.7,e*2.2),char,.04)
    for x in (-8.4,-4.2,0,4.2,8.4):B((x,9,5.55),(.26,16,.3),char,.04)
    # Couples de navire : de grandes côtes courbes, d'un mur à l'autre.
    for prof,ap,e in ((10.8,4.9,.13),(12.2,5.15,.13),(14.6,5.5,.15)):
        an=np.linspace(0,math.pi,80);fils('Couple',[(np.stack([10.6*np.cos(an),0*an+prof,1.6+(ap-1.6)*np.sin(an)**.62],-1),e)],char,3)
    # Galerie à balustres au fond.
    for x0_,x1_ in ((-11.,-3.0),(3.2,11.)):
        B(((x0_+x1_)/2,14.6,2.95),(x1_-x0_,.5,.16),char);B(((x0_+x1_)/2,14.4,3.75),(x1_-x0_,.1,.1),char)
        for x in np.arange(x0_,x1_,.34):B((x,14.4,3.35),(.06,.06,.75),char,0)
    # Tonneaux, dossiers, plantes.
    for x,y in ((-6.3,10.),(-5.7,10.5),(6.6,9.6),(1.2,13.4),(-3.2,13.8)):
        tour('Tonneau',[(.26,0),(.33,.3),(.35,.5),(.33,.7),(.26,1.)],char,24,(x,y,0),(0,0,1))
    # Mobilier : tables, bancs, étagères de flacons.
    alea=random.Random(3)
    chaud=(1.,.50,.17)
    def flamme(p,r,f,en):
        fils('Flamme',[(np.array([(p[0],p[1],p[2]-r),(p[0],p[1],p[2]),(p[0],p[1],p[2]+r)]),(r*.8,r,r*.5))],emis('F%d'%alea.randrange(10**6),(1.,.56,.22),f*.6),3)
        l=bpy.data.lights.new('L','POINT');l.energy=en;l.color=chaud;l.shadow_soft_size=.08;o=bpy.data.objects.new('L',l);o.location=(p[0],p[1]-.12,p[2]);o.visible_camera=False;s.collection.objects.link(o)
    for x,y in ((-4.7,8.2),(4.9,8.4),(-7.6,11.6),(7.4,11.2),(-1.6,12.),(2.6,10.6)):
        B((x,y,.78),(1.7,.95,.08),char);B((x,y,.4),(.25,.25,.76),char)
        for sx in (-1,1):B((x+sx*1.2,y+.1,.45),(.42,.42,.07),char);B((x+sx*1.2,y+.1,.2),(.1,.1,.42),char)
        flamme((x+alea.uniform(-.4,.4),y-.1,1.0),.07,26.,14.)
        for k in range(3):tour('Pichet',[(.05,0),(.08,.1),(.05,.2),(.06,.24)],cer_simple(alea),16,(x+alea.uniform(-.7,.7),y+alea.uniform(-.3,.3),.82),(0,0,1))
    for x in (-10.2,7.4,3.6,-3.6):
        for h in (1.5,2.0,2.5,3.0):
            B((x if abs(x)>4 else x,16.1,h),(1.5,.35,.05),char)
            for k in range(8):tour('Flacon',[(.05,0),(.07,.12),(.03,.2),(.03,.27)],cer_simple(alea),12,(x-.65+k*.18,15.95,h+.02),(0,0,1))
    # Lanternes suspendues, placées par la maquette.
    papier=emis('PapierLoin',(1.,.43,.125),2.7)
    for x,y,p,t in ((60,196,6.0,1.),(1500,206,6.2,1.),(300,96,9.2,1.),(452,64,12.4,1.),(618,112,14.5,1.),(770,58,11.,1.),(906,96,13.2,1.),(1072,120,15.,1.),(1196,62,11.2,1.),(1330,108,9.4,1.),(196,250,14.,1.),(1404,262,14.4,1.),(556,300,15.,.9),(1000,310,15.,.9)):
        X,Y,Z=ici(x,y,p)
        B((X,Y,Z),(.24*t,.24*t,.34*t),papier,.03);B((X,Y,Z+.20*t),(.32*t,.32*t,.05),char);B((X,Y,Z-.19*t),(.30*t,.30*t,.04),char)
        for sx in (-1,1):
            for sy in (-1,1):B((X+sx*.125*t,Y+sy*.125*t,Z),(.025,.025,.36*t),char,0)
        B((X,Y,Z+1.6),(.015,.015,2.8),char,0)
        l=bpy.data.lights.new('L','POINT');l.energy=62;l.color=chaud;l.shadow_soft_size=.2;o=bpy.data.objects.new('L',l);o.location=(X,Y-.35,Z);o.visible_camera=False;s.collection.objects.link(o)
    # Érable rouge en pot, tache de couleur à droite, et tenture jade à gauche.
    feu=Noeuds('Erable',Roughness=.6);feu.p.inputs['Base Color'].default_value=(*lin(140,30,36),1.);feu.p.inputs['Emission Color'].default_value=(*lin(150,24,30),1.);feu.p.inputs['Emission Strength'].default_value=.07
    X,Y,Z=ici(1486,352,10.4);pts=[]
    for i in range(420):
        a,b,r=alea.uniform(0,6.28),alea.uniform(-1,1),alea.random()**.4
        pts.append((np.array([(X+r*.95*math.cos(a)*math.sqrt(1-b*b),Y+r*.7*math.sin(a),Z+r*.62*b+d) for d in (-.035,0,.035)]),(.02,.06,.02)))
    fils('Feuillage',pts,feu.m,1)
    # Lampes hors champ, qui dessinent les poteaux du premier plan.
    for x,y,z_,en in ((-1.2,3.4,2.6,55),(1.4,3.6,2.6,55),(-4.4,4.6,2.2,30),(4.6,4.8,2.2,30)):
        l=bpy.data.lights.new('L','POINT');l.energy=en;l.color=(1.,.56,.26);l.shadow_soft_size=.3;o=bpy.data.objects.new('L',l);o.location=(x,y,z_);o.visible_camera=False;s.collection.objects.link(o)
    tis=Noeuds('Tenture',Roughness=.7);tis.p.inputs['Base Color'].default_value=(*lin(16,78,110),1.)
    bord=Noeuds('Galon',Roughness=.4,Metallic=.8);bord.p.inputs['Base Color'].default_value=(*lin(214,160,84),1.)
    for x in (300,1262):
        X,Y,Z=ici(x,292,12.);B((X,Y,Z),(.84,.04,2.1),tis.m,0);B((X,Y+.03,Z),(.98,.03,2.24),bord.m,0)
    return s


def cer_simple(alea):
    k=Noeuds('Poterie',Roughness=.2);k.p.inputs['Base Color'].default_value=(*lin(*alea.choice(((60,110,110),(120,60,36),(150,120,80),(40,50,70),(110,34,28)))),1.);return k.m


def bokeh(im,rayon):
    """Flou de profondeur : disque à bord légèrement plus clair, calculé en lumière linéaire."""
    h,w=im.shape[:2];r=int(math.ceil(rayon))+2;y,x=np.mgrid[-r:r+1,-r:r+1]
    d=np.hypot(x,y);a=np.arctan2(y,x)
    pol=rayon*(.955+.045*np.cos(a*8))                       # diaphragme à huit lames, arrondi
    k=np.clip(pol-d+.5,0,1)*(1+.35*lisse(d/rayon,.6,1.));k/=k.sum()
    H,W=h+2*r,w+2*r
    p=np.pad(im,((r,r),(r,r),(0,0)),mode='reflect')
    K=np.zeros((H,W),np.float32);K[:2*r+1,:2*r+1]=k;K=np.fft.rfft2(np.roll(K,(-r,-r),(0,1)))
    s=np.stack([np.fft.irfft2(np.fft.rfft2(p[...,i])*K,(H,W)) for i in range(3)],-1)
    return np.maximum(s[r:r+h,r:r+w],0).astype(np.float32)


# ================================================================ Commande
def principal():
    q=argparse.ArgumentParser()
    q.add_argument('--kit',default=os.environ.get('AELYRA_KIT',''))
    q.add_argument('--travail',required=True)
    q.add_argument('--sortie',default='')
    q.add_argument('--echelle',type=float,default=1.)
    q.add_argument('--echantillons',type=int,default=160)
    q.add_argument('--etapes',default='livre,ombre,avant,fond,composer')
    q.add_argument('--fils',type=int,default=3)
    q.add_argument('--bandes',type=int,default=1,help='découpe les grands rendus en bandes, que l\'on peut reprendre')
    q.add_argument('--cible',default='',help='image de référence, pour la comparaison côte à côte')
    q.add_argument('--detail',default='',help='x,y,l,h;… : ne rend que ces cadres de la maquette, pour un essai')
    o=q.parse_args()
    for d in (o.kit,os.path.join(o.kit,'sources')):
        if o.kit and os.path.exists(os.path.join(d,'orfevre.py')):sys.path.insert(0,d)
    t=Path(o.travail);t.mkdir(parents=True,exist_ok=True)
    et=o.etapes.split(',')
    if 'livre' in et:
        s,M=livre(t,o.echantillons,int(round(4096*o.echelle)))
        s.render.threads=o.fils
        g=sol(s,Noeuds('SolRebond',Roughness=.6,**{'Base Color':(*lin(74,44,32),1.)}).m);g.visible_camera=False
        for i,d in enumerate(o.detail.split(';')):
            if d:
                c=tuple(float(v) for v in d.split(','));cadrer(s,c,int(round(4096*c[2]/CADRE_LIVRE[2]*o.echelle)))
                rendre(s,t/('detail%d.exr'%i))
            else:rendre_bandes(s,CADRE_LIVRE,int(round(4096*o.echelle)),t/'livre.exr',o.bandes)
            if d:enregistrer(developper(lire(t/('detail%d.exr'%i))),t/('detail%d.png'%i),(70,70,74))
    if 'ombre' in et:
        import bpy
        s,M=livre(t,max(32,o.echantillons//2),int(round(2048*o.echelle)));s.render.threads=o.fils
        for x in list(s.collection.objects):
            if x.type in ('MESH','CURVE'):x.is_holdout=True
        g=sol(s,Noeuds('SolOmbre',Roughness=.8,**{'Base Color':(.30,.22,.18,1.)}).m);g.is_shadow_catcher=True
        rendre(s,t/'ombre.exr')
    if 'fond' in et:
        s=taverne(t,max(32,o.echantillons//2),int(round(1536*min(1.,o.echelle*1.5))));s.render.threads=o.fils;rendre(s,t/'fond.exr')
    if 'avant' in et:
        s=avant_plan(t,o.echantillons,int(round(3840*o.echelle)));s.render.threads=o.fils;rendre_bandes(s,CADRE_TABLE,int(round(3840*o.echelle)),t/'avant.exr',o.bandes)
    if 'composer' in et:
        d=Path(o.sortie or t);d.mkdir(parents=True,exist_ok=True)
        if (t/'livre.exr').exists() and (t/'ombre.exr').exists():composer_livre(t,d)
        if (t/'fond.exr').exists() and (t/'avant.exr').exists():composer_table(t,d)
        if (d/'T_UI_Livre.png').exists() and (d/'T_UI_Table.png').exists():controle(t,d,o.cible)


def developper(a,expo=1.):
    """Linéaire prémultiplié vers sRVB droit, avec une épaule douce dans les hautes lumières."""
    al=np.clip(a[...,3:4],0,1);c=np.maximum(a[...,:3]/np.maximum(al,1e-4),0)*expo
    # Épaule : linéaire jusqu'à .55, puis compression vers 1.
    k=.55;c=np.where(c<k,c,k+(1-k)*(1-np.exp(-(c-k)/(1-k))))
    c=np.where(c<=.0031308,c*12.92,1.055*np.power(np.maximum(c,1e-8),1/2.4)-.055)
    return np.concatenate([np.clip(c,0,1),al],-1).astype(np.float32)


def taille(im,w,h,filtre=Image.LANCZOS):
    """Change la taille canal par canal, en virgule flottante."""
    if im.ndim==2:return np.asarray(Image.fromarray(im.astype(np.float32),'F').resize((w,h),filtre),np.float32)
    return np.stack([taille(im[...,i],w,h,filtre) for i in range(im.shape[2])],-1)


def reduire(im,w,h):
    """Réduction en alpha prémultiplié, sans liseré."""
    if im.shape[2]==3:return np.clip(taille(im,w,h),0,1)
    a=im[...,3:4];q=taille(np.concatenate([im[...,:3]*a,a],-1),w,h);b=np.clip(q[...,3:4],0,1)
    return np.concatenate([np.clip(q[...,:3]/np.maximum(b,1e-4),0,1),b],-1)


def relever(c,masque=None,rayon=26.,force=.16,net=.35):
    """Contraste local doux et légère netteté, sur une image sRVB."""
    from composer import flou
    l=c.mean(-1);m=np.ones_like(l) if masque is None else masque
    n=flou(m,rayon);b=flou(l*m,rayon)/np.maximum(n,1e-3)
    f=l+(l-b)*force
    n=flou(m,.9);b=flou(l*m,.9)/np.maximum(n,1e-3);f=f+(l-b)*net
    return np.clip(c*(np.maximum(f,0)/np.maximum(l,1e-3))[...,None],0,1)


def composer_livre(t,sortie,w=4096):
    """Livre développé, posé sur son ombre ; l'ombre s'éteint avant le bord de l'image."""
    from composer import flou,poser,dilater
    L=developper(lire(t/'livre.exr'));h,w0=L.shape[:2];e=w0/CADRE_LIVRE[2]
    L[...,:3]=relever(L[...,:3],L[...,3],9*e)
    O=np.clip(lire(t/'ombre.exr')[...,3],0,1)
    a=taille(L[...,3],O.shape[1],O.shape[0]);eo=O.shape[1]/CADRE_LIVRE[2]
    # L'ombre continue sous le livre : pas de fente claire le long du bord.
    v=(a<.01).astype(np.float32);S=O*v;P=v.copy()
    for r in (1.2,3.,9.,30.):
        k=flou(P,r*eo);q=flou(S,r*eo)/np.maximum(k,1e-4);m=(P<.5)&(k>1e-3);S=np.where(m,q,S);P=np.where(m,1.,P)
    S=np.clip(taille(flou(S,.5*eo),w0,h,Image.BICUBIC),0,1)
    y,x=np.mgrid[0:h,0:w0].astype(np.float32)/e
    S=1-(1-S)**1.25
    S=S*lisse(CADRE_LIVRE[3]-y,.3,9.)*lisse(y,.5,26.)*lisse(x,.5,22.)*lisse(CADRE_LIVRE[2]-x,.3,13.)
    f=np.zeros((h,w0,4),np.float32)
    poser(f,np.broadcast_to(np.array((7,4,5),np.float32)/255.,(h,w0,3)),np.clip(S,0,.93))
    poser(f,L[...,:3],L[...,3]);dilater(f)
    enregistrer(f,Path(sortie)/'T_UI_Livre.png');enregistrer(reduire(f,w0//2,h//2),Path(sortie)/'T_UI_Livre_2K.png')
    return f


def composer_table(t,sortie):
    """Taverne floue, table et lanterne au premier plan, halo de la flamme."""
    from composer import flou
    A=lire(t/'avant.exr');h,w=A.shape[:2];e=w/1536.
    # Le débruitage laisse trop de couleur là où l'objet couvre à peine le pixel : liseré orangé.
    # Sur ces bords, la couleur est celle de la matière pleine voisine, à hauteur de l'alpha.
    a=np.clip(A[...,3],0,1);plein=(a>.98).astype(np.float32);k=flou(plein,1.4)
    q=np.stack([flou(A[...,i]*plein,1.4) for i in range(3)],-1)/np.maximum(k,1e-4)[...,None]
    bord=((a<=.98)&(k>5e-4))[...,None];A[...,:3]=np.where(bord,np.minimum(q*a[...,None],A[...,:3]),A[...,:3])
    # L'arête arrière de la table fond dans le flou de la salle ; la lanterne reste nette et hors du calcul.
    y,x=np.mgrid[0:h,0:w].astype(np.float32)/e
    seule=((x>101.)|((y>621.5)&(x>90.))|((y>631.)&(x>84.2))).astype(np.float32);k=np.maximum(flou(seule,2.6*e),1e-3)
    q=np.stack([flou(A[...,i]*seule,2.6*e)/k for i in range(4)],-1)
    haut=np.where(x>101.,lisse(y,612.,628.),np.where(x>90.,lisse(y,621.5,628.),lisse(y,631.,633.)))
    m=(haut*(1-lisse(y,644.,690.))*lisse(x,84.2,85.5))[...,None];A=A*(1-m)+q*m
    F=lire(t/'fond.exr')[...,:3];ef=F.shape[1]/1536.
    F=bokeh(np.minimum(F,30.),RAYON_BOKEH*ef)*.72
    F=np.maximum(taille(F,w,h,Image.BICUBIC),0)
    a=np.clip(A[...,3:4],0,1);c=A[...,:3]+F*(1-a)
    # Halo : la lumière des papiers et des lanternes déborde dans l'air chaud.
    p=np.maximum(taille(c,w//4,h//4,Image.BOX)-.55,0);p=np.minimum(p,6.)
    halo=sum(np.stack([flou(p[...,i],r*e/4) for i in range(3)],-1)*k for r,k in ((7.,.10),(26.,.07),(80.,.05)))
    c=c+np.maximum(taille(halo,w,h,Image.BICUBIC),0)
    y,x=np.mgrid[0:h,0:w].astype(np.float32);x=x/w-.5;y=y/h-.5
    c=c*(1-.42*lisse(np.hypot(x*1.05,y*1.25),.38,.86))[...,None]
    c=c+np.array((.0030,.0024,.0052),np.float32)         # ombres légèrement violettes, comme un soir de port
    im=developper(np.concatenate([c,np.ones((h,w,1),np.float32)],-1),EXPO_TABLE)[...,:3]
    im=relever(im,None,10*e,.12,.25)
    # Grain d'une fraction de niveau : pas de bandes dans les dégradés sombres.
    im=im+(np.random.default_rng(1).random((h,w,1),dtype=np.float32)-.5)*1.6/255.
    enregistrer(im,Path(sortie)/'T_UI_Table.png');enregistrer(taille(im,int(w*2048/3840),int(h*2048/3840)),Path(sortie)/'T_UI_Table_2K.png')
    return im


def controle(t,sortie,cible):
    """Superpose les deux images à la taille de la maquette, trace les zones, compare à la cible."""
    T=np.asarray(Image.open(Path(sortie)/'T_UI_Table.png').convert('RGB').resize((1536,864),Image.LANCZOS),np.float32)/255.
    L=reduire(np.asarray(Image.open(Path(sortie)/'T_UI_Livre.png'),np.float32)/255.,1408,704)
    c=T.copy();v=c[88:792,64:1472];v[:]=v*(1-L[...,3:4])+L[...,:3]*L[...,3:4]
    im=Image.fromarray((np.clip(c,0,1)*255+.5).astype(np.uint8));im.save(t/'controle.png')
    z=im.copy();d=ImageDraw.Draw(z)
    for n,q in ZONES.items():d.rectangle(q,outline=(255,40,40) if n!='vague' else (60,255,200),width=2)
    z.save(t/'controle_zones.png')
    if cible:
        g=Image.open(cible).convert('RGB').resize((1536,int(864*1.0)),Image.LANCZOS)
        k=Image.new('RGB',(1536,1732));k.paste(im,(0,0));k.paste(g,(0,868));k.save(t/'controle_cible.png')


def enregistrer(im,fichier,fond=None):
    if fond is not None:
        f=np.array(fond,np.float32)/255.;im=im[...,:3]*im[...,3:4]+f*(1-im[...,3:4])
    Image.fromarray((np.clip(im,0,1)*255+.5).astype(np.uint8)).save(fichier)


if __name__=='__main__':principal()
