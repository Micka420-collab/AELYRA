# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • carte illustrée du port, page droite du journal de voyage.

Un diorama modelé aux positions réelles du niveau (Positions-quai.json) est rendu en vue
plongeante parallèle par Blender, puis repeint : aplats de gouache, joints et tuiles au pinceau,
contours à l'encre d'épaisseur variable, eau dessinée, grain de papier.

    python carte_orea.py --positions Positions-quai.json --travail DOSSIER --sortie DOSSIER
    python carte_orea.py ... --echelle .4 --echantillons 12      essai rapide
    python carte_orea.py ... --etapes peindre                    repeint sans refaire le rendu
    python carte_orea.py ... --etapes mesurer                    refait seulement le JSON
    python carte_orea.py ... --vue diagonale                     variante de biais, plus proche de la maquette
    python carte_orea.py ... --vue plan                          T_UI_Plan_orea_quay.png, 102,4 m de côté, pour la mini-carte

Produit Carte_orea_quay_master.png (1896 × 2048), T_UI_Carte_orea_quay.png (1024 × 1024, partie
utile de 948 × 1024 à gauche) et T_UI_Carte_orea_quay.json (passage des mètres du jeu aux pixels).
Dépendances de fabrication seulement : bpy 5, numpy, Pillow, et la fonction « dilater » du kit de
l'interface (--kit, ou variable AELYRA_KIT, vers le dossier kit/sources).
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

UTILE=(948,1024)      # partie utile de la texture du jeu
MAITRE=(1896,2048)    # original
SOL=78.               # altitude du quai dans le niveau, en mètres
EAU=-3.4              # surface de l'eau dans le diorama, sous le quai
# azimut : rotation de la caméra (0 : nord exactement en haut ; -32 : l'est monte vers la droite)
# plongee : angle avec l'horizon ; centre : point du sol au milieu de l'image ; metres : largeur de l'image
# etire : allongement du sol selon la profondeur ; 1/sin(plongee) rend le plan à l'échelle dans les deux sens,
#         tandis que chaque objet garde ses proportions naturelles (vue « au sol vrai » des cartes de jeu)
# bateaux : (x, y, cap à l'écran en degrés vers le bas, longueur) ; rochers : (x, y, rayon) ; ilot : pins
VUES={
    'nord':dict(azimut=0.,plongee=45.,etire=1/math.sin(math.radians(45)),centre=(-142.9,-7.6),metres=89.5,
        bateaux=[(-160.,-45.5,5,22.),(-147.4,-26.8,-3,13.),(-176.,33.5,8,12.5)],
        rochers=[(-122.6,-23.6,1.7),(-120.4,-27.8,2.4),(-116.8,-29.6,1.5),(-184.5,-30,1.6),(-182.6,-30.9,1.),(-131,33.5,1.7),(-128.8,34.1,1.1),(-187.2,24.5,1.6)],
        ilot=(-116.,33.5)),
    'diagonale':dict(azimut=-32.,plongee=44.,etire=1.,centre=(-142.4,4.2),metres=89.,
        bateaux=[(-192.8,-3.5,48,16.5),(-152.,-37.5,-4,15.),(-124.5,-37.5,176,11.5),(-157.5,43.5,-8,12.5)],
        rochers=[(-122.5,-23.5,1.7),(-120.4,-27.8,2.4),(-116.8,-29.6,1.5),(-176,31,1.7),(-178.6,32.4,1.1),(-128.5,33.5,1.8),(-126,34.8,1.2),(-187,-29,1.5),(-185,-30.6,.9)],
        ilot=(-140,50))}
VUES['plan']=dict(VUES['nord'],centre=(-143.,0.),metres=102.4)   # vue carrée du quai, pour la mini-carte du jeu
FLANC=-1              # façade latérale visible : -1 à l'ouest, 1 à l'est
LATERAL='ouest' if FLANC<0 else 'est'

MATIERES=['rien','eau','herbe','dalle','galet','planche','pierre','muret','roche','crepi','colombage',
          'bois','boissombre','tuile','rive','faitage','fenetre','porte','or','rayure','banniere','feuille',
          'tronc','fleur','voile','coque','corde','lanterne','jade','metal','toile','osier','terre']
M={n:i for i,n in enumerate(MATIERES)}


def srgb(h):
    """Couleur « #RRGGBB » en linéaire."""
    c=np.array([int(h[i:i+2],16) for i in (1,3,5)])/255.
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


# ------------------------------------------------------------------ géométrie

def rotz(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[c,-s,0],[s,c,0],[0,0,1.]])


class Monde:
    """Accumule des facettes indépendantes, chacune avec ses coordonnées de peinture et son identité."""
    def __init__(self,graine=5,etire=1.):
        self.sy=etire
        self.lots={3:[],4:[]}
        self.R=np.eye(3);self.T=np.zeros(3);self.e=1.;self.pile=[]
        self.objet=0;self.alea=np.random.default_rng(graine)
        self.lumieres=[];self.registre={}

    def neuf(self):
        self.objet+=1
        return self.objet

    def entrer(self,x=0.,y=0.,z=0.,cap=0.,e=1.):
        """Repère local ; « cap » est l'angle Unreal, positif vers le sud."""
        if not self.pile:y=y*self.sy
        self.pile.append((self.R,self.T,self.e))
        self.T=self.T+self.R@np.array([x,y,z],float)*self.e
        self.R=self.R@rotz(-math.radians(cap))
        self.e=self.e*e

    def sortir(self):
        self.R,self.T,self.e=self.pile.pop()

    def point(self,p):
        """Point local → mètres du jeu."""
        return (self.R@np.asarray(p,float)*self.e+self.T)/np.array([1.,self.sy,1.])

    def faces(self,P,mat,couleur,UV=None,N=None,var=None,objet=None,sous=0.):
        P=np.asarray(P,float)
        if not self.pile:P=P*np.array([1.,self.sy,1.])   # tracé direct dans le monde : on suit le sol
        n,k=P.shape[:2]
        if N is None:
            f=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]) if k==3 else np.cross(P[:,2]-P[:,0],P[:,3]-P[:,1])
            f/=np.maximum(np.linalg.norm(f,axis=1,keepdims=True),1e-9)
            N=np.repeat(f[:,None],k,1)
        if UV is None:UV=np.zeros((n,k,2))
        c=np.asarray(srgb(couleur) if isinstance(couleur,str) else couleur,float)
        c=np.broadcast_to(c if c.ndim==1 else c[:,None],(n,k,3))
        v=self.alea.random(n) if var is None else np.broadcast_to(np.asarray(var,float),(n,))
        o=np.broadcast_to(np.asarray(self.objet if objet is None else objet,float),(n,))
        s=np.broadcast_to(np.asarray(sous,float),(n,))
        ident=np.repeat(np.stack([o,v,s],1)[:,None],k,1)
        uvm=np.concatenate([np.asarray(UV,float),np.full((n,k,1),float(M[mat]))],2)
        self.lots[k].append((P@self.R.T*self.e+self.T,np.asarray(N,float)@self.R.T,uvm,ident,c))

    def nappe(self,G,mat,couleur,UV=None,ferme=False,lisse=True,var=None,sous=0.,inverse=False,objet=None):
        """Grille H × L de points ; normales continues."""
        G=np.asarray(G,float)
        if inverse:
            G=G[:,::-1]
            if UV is not None:UV=np.asarray(UV)[:,::-1]
        h,l=G.shape[:2]
        if UV is None:
            du=np.concatenate([np.zeros((h,1)),np.cumsum(np.linalg.norm(np.diff(G,axis=1),axis=2),1)],1)
            dv=np.concatenate([np.zeros((1,l)),np.cumsum(np.linalg.norm(np.diff(G,axis=0),axis=2),0)],0)
            UV=np.stack([du,dv],2)
        def coins(A):return np.stack([A[:-1,:-1],A[:-1,1:],A[1:,1:],A[1:,:-1]],2).reshape(-1,4,A.shape[2])
        N=None
        if lisse:
            gu=np.gradient(G,axis=1);gv=np.gradient(G,axis=0)
            if ferme:
                gu[:,0]=gu[:,-1]=(G[:,1]-G[:,-2])/2
            n=np.cross(gu,gv);n/=np.maximum(np.linalg.norm(n,axis=2,keepdims=True),1e-9)
            N=coins(n)
        self.faces(coins(G),mat,couleur,coins(np.asarray(UV,float)),N,var=var,sous=sous,objet=objet)

    def boite(self,c,d,mat,couleur,cap=0.,var=None,sans=()):
        """Pavé de centre c et de côtés d. Les coordonnées de peinture sont en mètres."""
        x,y,z=np.array(d,float)/2
        f=[('dessus',[(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],d[0],d[1]),
           ('sud',[(-x,-y,-z),(x,-y,-z),(x,-y,z),(-x,-y,z)],d[0],d[2]),
           ('est',[(x,-y,-z),(x,y,-z),(x,y,z),(x,-y,z)],d[1],d[2]),
           ('nord',[(x,y,-z),(-x,y,-z),(-x,y,z),(x,y,z)],d[0],d[2]),
           ('ouest',[(-x,y,-z),(-x,-y,-z),(-x,-y,z),(-x,y,z)],d[1],d[2])]
        f=[q for q in f if q[0] not in sans]
        self.entrer(*c,cap)
        v=self.alea.random() if var is None else var
        self.faces([q[1] for q in f],mat,couleur,[[(0,0),(q[2],0),(q[2],q[3]),(0,q[3])] for q in f],var=v)
        self.sortir()

    def tube(self,chemin,rayon,mat,couleur,cotes=6,var=None,sous=0.):
        """Tube le long d'une ligne ; le rayon peut varier d'un point à l'autre."""
        P=np.asarray(chemin,float);n=len(P)
        r=np.broadcast_to(np.asarray(rayon,float),(n,))
        t=np.gradient(P,axis=0);t/=np.maximum(np.linalg.norm(t,axis=1,keepdims=True),1e-9)
        haut=np.where(np.abs(t[:,2:3])>.95,np.array([[1.,0,0]]),np.array([[0,0,1.]]))
        a=np.cross(haut,t);a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9)
        b=np.cross(t,a)
        w=np.linspace(0,2*math.pi,cotes+1)
        G=P[:,None]+(a[:,None]*np.cos(w)[None,:,None]+b[:,None]*np.sin(w)[None,:,None])*r[:,None,None]
        self.nappe(G,mat,couleur,ferme=True,var=self.alea.random() if var is None else var,sous=sous)

    def poutre(self,p,q,l,h,mat,couleur,var=None):
        """Poutre rectangulaire entre deux points."""
        p,q=np.asarray(p,float),np.asarray(q,float)
        t=q-p;L=np.linalg.norm(t);t/=max(L,1e-9)
        haut=np.array([0,0,1.]) if abs(t[2])<.95 else np.array([0,1.,0])
        a=np.cross(t,haut);a/=np.linalg.norm(a);b=np.cross(a,t)
        a=a*l/2;b=b*h/2
        A=[p-a-b,p+a-b,p+a+b,p-a+b];B=[v+t*L for v in A]
        F=[[A[1],B[1],B[2],A[2]],[A[2],B[2],B[3],A[3]],[A[3],B[3],B[0],A[0]],[A[0],B[0],B[1],A[1]],[A[3],A[0],A[1],A[2]],[B[1],B[0],B[3],B[2]]]
        self.faces(F,mat,couleur,[[(0,0),(L,0),(L,h),(0,h)]]*4+[[(0,0),(h,0),(h,l),(0,l)]]*2,var=self.alea.random() if var is None else var)

    def tour(self,profil,mat,couleur,n=16,phase=0.,lisse=True,var=None,bas=0.):
        """Solide de révolution, profil [(rayon, z)] de bas en haut."""
        w=np.linspace(0,2*math.pi,n+1)+phase
        R=np.array([p[0] for p in profil]);Z=np.array([p[1] for p in profil])+bas
        G=np.stack([R[:,None]*np.cos(w),R[:,None]*np.sin(w),np.repeat(Z[:,None],n+1,1)],2)
        U=np.stack([np.repeat((w*max(R))[None],len(R),0),np.repeat(np.concatenate([[0],np.cumsum(np.hypot(np.diff(R),np.diff(Z)))])[:,None],n+1,1)],2)
        self.nappe(G,mat,couleur,U,ferme=True,lisse=lisse,var=self.alea.random() if var is None else var)

    def boule(self,c,r,mat,couleur,n=10,aplati=1.,var=None):
        a=np.linspace(-math.pi/2,math.pi/2,max(4,n//2+1))
        self.entrer(*c)
        self.tour([(r*math.cos(t),r*aplati*math.sin(t)) for t in a],mat,couleur,n,var=var)
        self.sortir()


# ------------------------------------------------------------------ palette

BOIS='#5B4232';BOISCLAIR='#8C6A4A';SOMBRE='#3B2B24';CREPI='#D8C6A4';PIERRE='#978B7A';MURET='#A79A86'
OR='#D9A94E';IVOIRE='#EFE3C8';JADE='#4FC3AE';NUIT='#22385E'
TUILES={'ardoise':'#34455F','marine':'#2B3C63','sarcelle':'#2F5668','brume':'#3D4E68','phare':'#2A4468'}


# ------------------------------------------------------------------ architecture

def toit(m,W,D,H,z0,L=None,releve=.9,teinte='ardoise',pignon=False,ep=.38,faitage='#8E8B84',epis=True,mur=CREPI):
    """Toit de tuiles à pente creuse et coins relevés. W et D : demi-côtés à l'égout, faîtage selon x."""
    c=TUILES.get(teinte,teinte)
    ns,nt=30,12
    s=np.linspace(-1,1,ns+1);t=np.linspace(0,1,nt+1)
    S,Te=np.meshgrid(s,t)
    if L is None:L=W*.98 if pignon else max(.05,W-D*.72)
    f=lambda q:.52*q+.48*q*q
    m.neuf()
    v=m.alea.random()
    def pan(sens,cote):
        if cote:   # croupes est et ouest
            y=S*D*(1-Te);x=W+(L-W)*Te
            z=H*f(Te)+releve*np.abs(S)**5*(1-Te)**2.2
            G=np.stack([x*sens,y*sens,z+z0],2);u=y
        else:
            x=S*(W+(L-W)*Te);y=-D*(1-Te)
            z=H*f(Te)+(releve*np.abs(S)**5*(1-Te)**2.2 if not pignon else releve*np.abs(S)**6*(.35+.65*(1-Te)**1.5))
            G=np.stack([-x*sens if sens<0 else x,y*sens,z+z0],2);u=x
        dv=np.concatenate([np.zeros((1,ns+1)),np.cumsum(np.linalg.norm(np.diff(G,axis=0),axis=2),0)],0)
        m.nappe(G,'tuile',c,np.stack([u,dv],2),var=v)
        # chant de l'égout
        bord=G[0]
        m.neuf()
        m.nappe(np.stack([bord-[0,0,ep],bord]),'rive','#7E746A',np.stack([np.stack([u[0],0*u[0]],1),np.stack([u[0],0*u[0]+ep],1)]),var=v,lisse=False)
        m.neuf()
        return G
    G=[pan(1,0),pan(-1,0)]
    if not pignon:G+=[pan(1,1),pan(-1,1)]
    # faîtage et arêtiers
    zf=z0+H
    m.neuf()
    x=np.linspace(-L,L,13)
    fz=zf+.12+(.34*np.abs(x/L)**6 if not pignon else releve*.35*np.abs(x/L)**6+.12)
    m.tube(np.stack([x,0*x,fz],1),.26,'faitage',faitage,6)
    if epis:
        for k in (-1,1):
            e=np.linspace(0,1,6)
            m.tube(np.stack([k*(L-.1+e*.55),0*e,fz[0]+.1+e**1.6*.85],1),.27*(1-e*.75),'faitage',faitage,6)
    if not pignon:
        for a in (-1,1):
            for b in (-1,1):
                q=np.linspace(0,1.035,12)
                z=np.where(q<=1,H*f(1-q)+releve*np.clip(q,0,1)**2.2,releve)+z0+.14+np.clip(q-.86,0,1)*1.9
                m.tube(np.stack([a*(L+(W-L)*q),b*D*q,z],1),np.linspace(.17,.2,12),'faitage',faitage,6)
    else:
        for a in (-1,1):   # pignons : mur, rampants
            P=G[0][:,-1 if a>0 else 0];Q=G[1][:,-1 if a>0 else 0]
            xi=a*(abs(P[0][0])-.7)
            m.neuf()
            m.faces([[(xi,-D*.86,z0),(xi,D*.86,z0),(xi,0,zf-.35)][::a]],'colombage',mur,[[(0,0),(2*D,0),(D,H)][::a]],var=v)
            m.neuf()
            m.tube(P+[0,0,.05],.17,'faitage',faitage,5);m.tube(Q+[0,0,.05],.17,'faitage',faitage,5)
            m.neuf()
            for R in (P,Q):
                k=np.arange(0,len(R)-1)
                m.faces([[R[i]-[0,0,.45],R[i+1]-[0,0,.45],R[i+1],R[i]] for i in k],'bois',BOIS,var=v)
    m.neuf()


def fenetre(m,c,l,h,face,volets=None):
    """Baie claire à croisillons, posée en saillie sur une façade."""
    m.entrer(*c,{'sud':0,'est':-90,'ouest':90,'nord':180}[face])
    m.neuf()
    m.boite((0,-.03,0),(l+.34,.16,h+.34),'boissombre',SOMBRE)
    m.neuf()
    m.faces([[(-l/2,-.13,-h/2),(l/2,-.13,-h/2),(l/2,-.13,h/2),(-l/2,-.13,h/2)]],'fenetre','#F2B765',[[(0,0),(l,0),(l,h),(0,h)]])
    if volets:
        for k in (-1,1):
            m.neuf();m.boite((k*(l/2+.48),-.08,0),(.62,.12,h+.1),'planche',volets)
    m.sortir()


def lanterne(m,x,y,z,r=.36,lum=True):
    m.neuf()
    m.entrer(x,y,z)
    m.tour([(r*.86,r*.86),(r*.5,r*1.08),(0,r*1.3)],'bois','#6B4E33',8)
    m.neuf();m.boule((0,0,r*1.36),r*.2,'or',OR,6)
    m.neuf();m.tour([(r*.6,-r*1.1),(r*1.02,-r*.35),(r*1.02,r*.35),(r*.74,r*.9)],'lanterne','#FFC36A',8)
    m.neuf();m.tour([(0,-r*1.45),(r*.55,-r*1.3),(r*.66,-r*1.05),(0,-r*1.)],'boissombre',SOMBRE,8)
    if lum:m.lumieres.append(tuple(m.point((0,0,0))))
    m.sortir()


def lampadaire(m,x,y,h=3.1,z=0.):
    m.neuf()
    m.boite((x,y,z+.3),(.62,.62,.6),'pierre',PIERRE)
    m.neuf();m.boite((x,y,z+h/2),(.26,.26,h),'boissombre','#4A382D')
    lanterne(m,x,y,z+h+.55,.66)


def auvent(m,l,p,z0,z1,c1,c2,arrondi=.35,pas=.62):
    """Auvent rayé, du mur (y=0) vers le sud, avec un lambrequin festonné."""
    m.neuf()
    s=np.linspace(-l/2,l/2,25);t=np.linspace(0,1,7)
    S,Te=np.meshgrid(s,t)
    z=z0+(z1-z0)*Te+arrondi*np.sin(Te*math.pi)
    G=np.stack([S,-p*Te,z],2)
    m.nappe(G,'rayure',c1,np.stack([S/pas,Te*p],2),sous=float(c2),inverse=True,var=.5)
    n=int(l/pas*4);s=np.linspace(-l/2,l/2,n+1)
    b=z1-.34-.18*np.abs(np.sin((s/pas)*math.pi))
    m.neuf()
    m.nappe(np.stack([np.stack([s,0*s-p-.02,b],1),np.stack([s,0*s-p-.02,0*s+z1],1)]),'rayure',c1,
            np.stack([np.stack([s/pas,0*s],1),np.stack([s/pas,0*s+.4],1)]),sous=float(c2),var=.35,lisse=False)


def murs(m,w,d,z0,z1,mat,couleur):
    m.neuf()
    m.boite((0,0,(z0+z1)/2),(w,d,z1-z0),mat,couleur,sans=('dessus',))


def etage(m,w,d,z0,z1,couleur=CREPI,travees=4,bois=BOIS):
    """Étage de crépi à pans de bois saillants."""
    murs(m,w,d,z0,z1,'crepi',couleur)
    m.neuf()
    e=.3
    for x in np.linspace(-w/2,w/2,travees+1):
        m.boite((x,-d/2,(z0+z1)/2),(e,.24,z1-z0),'boissombre',bois)
    for y in np.linspace(-d/2,d/2,max(2,travees-1)+1):
        m.boite((FLANC*w/2,y,(z0+z1)/2),(.24,e,z1-z0),'boissombre',bois)
    for z in (z0+.12,z1-.15):
        m.boite((0,-d/2,z),(w+.3,.28,e),'boissombre',bois);m.boite((FLANC*w/2,0,z),(.28,d+.3,e),'boissombre',bois)


def cheminee(m,x,y,z,h=1.9):
    m.neuf();m.boite((x,y,z),(1.,1.,h),'pierre','#8D7F70')
    m.neuf();m.boite((x,y,z+h/2+.1),(1.3,1.3,.26),'muret',MURET)


def blason(m,x,y,z,r,couleur):
    """Écu rond de la maison, face au sud."""
    m.neuf()
    w=np.linspace(0,2*math.pi,17)
    for k,(rr,c,mt) in enumerate(((r,OR,'or'),(r*.76,couleur,'banniere'),(r*.34,OR,'or'))):
        P=np.stack([x+rr*np.cos(w),0*w+y-.03*k,z+rr*np.sin(w)],1)
        m.faces([[(x,y-.03*k,z),P[i],P[i+1]] for i in range(16)],mt,c,var=.5)
        m.neuf()


def maison(m,w,d,style):
    """Maison du port. Origine au centre de l'emprise, façade au sud."""
    s=dict(teinte='ardoise',mur=CREPI,volets='#47607F',auvent=None,croupe=True,h1=4.2,h2=4.1,H=4.3,lucarne=True,signe='#35507C',or_=False,cheminee=True)
    s.update(style)
    h1,h2,H=s['h1'],s['h2'],s['H']
    bw,bd=w-2.,d-2.2
    m.neuf();m.boite((0,-.1,.2),(bw+1.5,bd+1.7,.4),'muret',MURET)
    m.neuf();m.boite((0,-bd/2-1.35,.13),(2.8,1.,.26),'muret',MURET)
    murs(m,bw,bd,.4,h1,'pierre',PIERRE)
    m.neuf()
    for x in (-bw/2,bw/2):
        for y in (-bd/2,bd/2):m.boite((x,y,h1/2+.2),(.55,.55,h1),'muret',MURET)
    etage(m,bw+.3,bd+.3,h1,h1+h2,s['mur'],5 if w>13 else 4)
    # porte et baies
    m.neuf();m.boite((0,-bd/2-.05,1.8),(2.6,.3,3.2),'boissombre',SOMBRE)
    m.neuf();m.boite((0,-bd/2-.14,1.65),(2.,.3,2.7),'porte',s.get('porte','#7A5636'))
    for k in (-1,1):
        fenetre(m,(k*bw*.31,-bd/2,2.1),1.7,1.8,'sud')
        lanterne(m,k*1.75,-bd/2-.6,2.75,.34)
    for x in np.linspace(-bw*.34,bw*.34,3 if w<15 else 4):
        fenetre(m,(x,-bd/2-.15,h1+h2*.42),1.25,1.65,'sud',s['volets'])
    for y in (-bd*.25,bd*.25):
        fenetre(m,(FLANC*bw/2,y,1.95),1.2,1.4,LATERAL);fenetre(m,(FLANC*(bw/2+.15),y,h1+h2*.5),1.05,1.25,LATERAL,s['volets'])
    # avant-toit du rez-de-chaussée
    toit(m,bw/2+1.05,bd/2+1.05,1.05,h1-.4,L=bw/2+.1,releve=.55,teinte=s['teinte'],ep=.26,epis=False) if s.get('jupe',True) else None
    if s['auvent']:
        m.entrer(0,-bd/2-(.9 if s.get('jupe',True) else .1),0);auvent(m,bw*.92,2.3,h1-.1,h1-1.25,s['auvent'][0],s['auvent'][1]);m.sortir()
        for k in (-1,1):
            m.neuf();m.boite((k*bw*.43,-bd/2-(3.1 if s.get('jupe',True) else 2.3),(h1-1.3)/2),(.2,.2,h1-1.2),'boissombre',BOIS)
    zt=h1+h2-.25
    toit(m,w/2+.15,d/2+.15,H,zt,L=(None if s['croupe'] else w/2*.95),releve=1.05,teinte=s['teinte'],pignon=not s['croupe'],
         faitage=OR if s['or_'] else '#97938A',mur=s['mur'])
    if s['lucarne']:   # fronton portant l'écu
        m.entrer(0,-d/2+1.5,zt+1.35)
        m.neuf();m.faces([[(-1.75,-.35,-.75),(1.75,-.35,-.75),(1.75,-.35,.3),(-1.75,-.35,.3)]],'crepi',s['mur'],[[(0,0),(3.5,0),(3.5,1),(0,1)]])
        m.faces([[(-1.75,-.35,.3),(1.75,-.35,.3),(0,-.35,2.05)]],'crepi',s['mur'],[[(0,1),(3.5,1),(1.7,2.7)]])
        blason(m,0,-.5,.52,.86,s['signe'])
        m.entrer(0,1.1,0,90)
        toit(m,1.75,2.35,2.05,.12,L=1.75,releve=.35,teinte=s['teinte'],pignon=True,ep=.24,epis=False,faitage=OR if s['or_'] else '#97938A',mur=s['mur'])
        m.sortir();m.sortir()
    if s['cheminee']:cheminee(m,w*.25,d*.2,zt+H*.78)
    return h1+h2+H


def banque(m,w,d):
    maison(m,w,d,dict(teinte='marine',or_=True,h1=4.5,h2=4.7,H=4.9,signe='#2C4E9E',volets='#2C4E9E',mur='#E2D3B2',porte='#5A3E2A'))
    bd=d-2.2
    m.neuf();m.boite((0,-bd/2-1.3,3.9),(6.2,.24,1.),'banniere','#24407F')
    m.neuf()
    for k in (-1,1):m.boite((0,-bd/2-1.35,3.9+k*.55),(6.5,.3,.16),'or',OR)
    for k in (-1,1):oriflamme(m,k*(w/2-1.6),-bd/2-1.5,6.2,0)


def oriflamme(m,x,y,h,cap=0,couleur='#2B4FA0'):
    """Mât et bannière bleue au soleil d'or."""
    m.entrer(x,y,0,cap)
    m.neuf();m.tube([(0,0,0),(0,0,h)],.12,'boissombre',BOIS,6);m.boule((0,0,h+.15),.26,'or',OR,8)
    m.neuf();m.tube([(-.1,0,h-.35),(1.75,0,h-.35)],.08,'or',OR,5)
    t=np.linspace(0,1,9);s=np.linspace(0,1,7)
    S,Te=np.meshgrid(s,t)
    G=np.stack([.2+S*1.45,-.12+.22*np.sin(Te*5+S*2.2),h-.42-Te*(h*.5+.55*np.abs(S-.5)*-1.5)],2)
    m.neuf();m.nappe(G,'banniere',couleur,np.stack([S*1.45,Te*h*.5],2),inverse=True,var=.5,sous=1.)
    m.sortir()


def halle(m,w,d):
    """Grande halle d'Oréa : deux toits étagés et lanternon d'azur."""
    m.neuf();m.boite((0,0,.25),(w-1.,d-1.,.5),'muret','#B4A78F')
    m.neuf();m.boite((0,-d/2+.1,.14),(6.4,1.6,.28),'muret','#B4A78F')
    bw,bd=w-4.4,d-4.6
    murs(m,bw,bd,.5,4.9,'pierre','#A89A84')
    for x in np.linspace(-bw/2,bw/2,6):
        m.neuf();m.boite((x,-bd/2-1.15,2.6),(.5,.5,4.4),'bois','#7A5238')
    for y in np.linspace(-bd/2,bd/2,6):
        m.neuf();m.boite((FLANC*(bw/2+1.15),y,2.6),(.5,.5,4.4),'bois','#7A5238')
    m.neuf();m.boite((0,-bd/2-.05,2.2),(3.8,.4,3.4),'boissombre',SOMBRE)
    m.neuf();m.boite((0,-bd/2-.16,2.05),(3.1,.4,3.),'porte','#8A5C34')
    for x in (-bw*.35,-bw*.21,bw*.21,bw*.35):fenetre(m,(x,-bd/2,2.4),1.4,2.1,'sud')
    for y in np.linspace(-bd*.38,bd*.38,4):fenetre(m,(FLANC*bw/2,y,2.4),1.5,2.1,LATERAL)
    toit(m,w/2,d/2,2.5,4.95,L=w/2-3.6,releve=1.1,teinte='sarcelle',faitage=OR,epis=False)
    m.entrer(0,1.2,.75)
    a,b=w*.54,d*.5
    m.neuf();m.boite((0,0,7.),(a+1.1,b+1.1,.4),'boissombre',BOIS)
    etage(m,a,b,6.2,10.,'#E4D6B6',5)
    for x in np.linspace(-a*.36,a*.36,4):fenetre(m,(x,-b/2-.1,8.5),1.4,1.6,'sud')
    for y in np.linspace(-b*.36,b*.36,4):fenetre(m,(FLANC*(a/2+.1),y,8.5),1.4,1.6,LATERAL)
    toit(m,a/2+1.5,b/2+1.5,3.4,9.7,L=a*.2,releve=1.15,teinte='sarcelle',faitage=OR)
    m.neuf();m.tour([(1.35,0),(1.35,1.6)],'fenetre','#F2B765',8,bas=12.7)
    m.neuf();m.tour([(2.05,0),(1.5,.6),(.6,1.6),(.14,2.8),(0,2.9)],'tuile',TUILES['sarcelle'],8,bas=14.1)
    m.neuf();m.boule((0,0,17.3),.55,'or',OR,10)
    m.sortir()
    m.entrer(0,-d/2+2.2,5.75)   # fronton d'entrée au soleil d'or
    m.neuf();m.faces([[(-2.4,-.4,-.6),(2.4,-.4,-.6),(0,-.4,2.2)]],'crepi','#E4D6B6',[[(0,1),(3.5,1),(1.7,2.7)]])
    blason(m,0,-.62,.4,1.05,'#2C4E9E')
    m.entrer(0,1.9,0,90);toit(m,2.4,3.1,2.8,-.75,L=2.4,releve=.4,teinte='sarcelle',pignon=True,ep=.26,epis=False,faitage=OR);m.sortir();m.sortir()


def phare(m):
    """Maison du phare : tour à huit pans, galerie et feu."""
    p=math.pi/8
    m.neuf();m.tour([(5.3,0),(5.3,.45),(0,.45)],'muret',MURET,8,p,lisse=False)
    m.neuf();m.tour([(4.,.4),(3.75,3.6)],'pierre','#A2947F',8,p,lisse=False)
    for a in (-90,-135,180):
        w=math.radians(a);r=3.66
        m.entrer(r*math.cos(w),r*math.sin(w),0,-a-90)
        if a==-90:
            m.neuf();m.boite((0,-.02,1.6),(1.9,.3,2.5),'boissombre',SOMBRE)
            m.neuf();m.boite((0,-.12,1.5),(1.4,.3,2.1),'porte','#7A5636')
        else:fenetre(m,(0,0,2.),1.1,1.5,'sud')
        m.sortir()
    def cone(r,z,h,n=8,rl=.5):
        """Toit à huit pans, creux, égout relevé aux angles."""
        w=np.linspace(0,2*math.pi,8*6+1)+p;t=np.linspace(0,1,10)
        Wa,Te=np.meshgrid(w,t)
        a=((Wa-p)%(math.pi/4))/(math.pi/4)*2-1
        poly=math.cos(p)/np.cos(a*p)
        R=(r+(.35-r)*Te)*(poly*(1-Te)+Te)
        Z=z+h*(.5*Te+.5*Te**2)+rl*np.abs(a)**5*(1-Te)**2
        G=np.stack([R*np.cos(Wa),R*np.sin(Wa),Z],2)
        m.neuf();m.nappe(G,'tuile',TUILES['phare'],np.stack([Wa*r*.8,Te*math.hypot(r,h)],2),ferme=False)
        m.neuf();m.nappe(np.stack([G[0]-[0,0,.32],G[0]]),'rive','#7E746A',lisse=False)
        m.neuf()
        for k in range(8):
            j=k*6;m.tube(G[:,j]+[0,0,.1],.15,'faitage',OR,5)
    cone(5.2,3.3,1.7)
    m.neuf();m.tour([(2.75,4.6),(2.35,10.3)],'crepi','#D6C6A8',8,p,lisse=False)
    for a in (-90,180):
        w=math.radians(a);r=2.42
        m.entrer(r*math.cos(w),r*math.sin(w),0,-a-90);fenetre(m,(0,0,6.3),.9,1.3,'sud');fenetre(m,(0,.12,8.8),.8,1.1,'sud');m.sortir()
    h=10.2
    m.neuf();m.tour([(2.3,h-.1),(3.3,h+.35),(3.3,h+.65),(0,h+.65)],'bois','#8A5E40',8,p,lisse=False)
    for k in range(8):
        w=p+k*math.pi/4;v=w+math.pi/4
        A,B=(3.15*math.cos(w),3.15*math.sin(w)),(3.15*math.cos(v),3.15*math.sin(v))
        m.neuf();m.poutre((*A,h+.65),(*A,h+1.55),.17,.17,'boissombre',SOMBRE);m.poutre((*A,h+1.5),(*B,h+1.5),.15,.15,'boissombre',SOMBRE)
    m.neuf();m.tour([(1.75,h+.65),(1.75,h+3.3)],'lanterne','#FFC96F',8,p,lisse=False)
    m.neuf()
    for k in range(8):
        w=p+k*math.pi/4;m.poutre((1.8*math.cos(w),1.8*math.sin(w),h+.65),(1.8*math.cos(w),1.8*math.sin(w),h+3.3),.17,.17,'boissombre',SOMBRE)
    cone(2.55,h+3.2,2.5,rl=.45)
    m.neuf();m.boule((0,0,h+5.95),.4,'or',OR,10);m.tube([(0,0,h+6),(0,0,h+7.4)],[.1,.03],'or',OR,5)
    m.lumieres.append(tuple(m.point((0,0,h+2.2))))


def etal(m,l,p,c1,c2,marchandises,fond=True):
    """Échoppe : comptoir au nord ou au sud, quatre poteaux, toile rayée en arceau."""
    m.neuf()
    for x in (-l/2,l/2):
        for y in (-p/2,p/2):m.boite((x,y,1.4),(.24,.24,2.8),'boissombre',BOIS)
    m.neuf();m.boite((0,-p*.3,.55),(l*.92,.95,1.1),'planche',BOISCLAIR)
    if fond:m.neuf();m.boite((0,p*.42,1.),(l*.96,.2,2.),'planche','#6E513A')
    m.neuf()
    for i,x in enumerate(np.linspace(-l*.36,l*.36,5)):
        m.neuf();c=marchandises[i%len(marchandises)]
        m.entrer(x,-p*.3,1.1);m.tour([(.3,0),(.4,.26),(0,.26)],'osier','#B28C58',8);m.neuf();m.boule((0,0,.3),.33,'fleur',c,8,.7);m.sortir()
    m.neuf()
    s=np.linspace(-l/2-.35,l/2+.35,33);t=np.linspace(-1,1,13)
    S,Te=np.meshgrid(s,t)
    G=np.stack([S,Te*(p/2+.5),2.55+1.05*(1-Te**2)],2)
    m.nappe(G,'rayure',c1,np.stack([S/.62,Te*p/2],2),sous=float(c2),var=.5)
    for k in (-1,1):
        n=61;s2=np.linspace(-l/2-.35,l/2+.35,n);y=k*(p/2+.52)
        b=2.24-.16*np.abs(np.sin(s2/.62*math.pi))
        m.neuf();m.nappe(np.stack([np.stack([s2,0*s2+y,b],1),np.stack([s2,0*s2+y,0*s2+2.56],1)]),'rayure',c1,
            np.stack([np.stack([s2/.62,0*s2],1),np.stack([s2/.62,0*s2+.3],1)]),sous=float(c2),var=.35,lisse=False,inverse=k>0)
    for k in (-1,1):   # arceaux de rive
        m.neuf();m.tube(np.stack([0*t+k*(l/2+.38),t*(p/2+.5),2.6+1.05*(1-t**2)],1),.12,'or','#C99A48',5)
    lanterne(m,l/2+.1,-p/2-.35,1.95,.3)


# ------------------------------------------------------------------ mobilier

def caisse(m,x,y,z,c,cap):
    m.neuf();m.boite((x,y,z+c/2),(c,c,c),'planche','#96714C',cap)
    m.entrer(x,y,z+c/2,cap);m.neuf()
    for a in (-1,1):
        for b in (-1,1):m.boite((a*c*.46,b*c*.46,0),(.16*c,.16*c,c*1.04),'boissombre','#6B4C33')
    m.sortir()


def tonneau(m,x,y,z,h):
    m.neuf();m.entrer(x,y,z)
    m.tour([(.34*h,0),(.44*h,.3*h),(.44*h,.68*h),(.35*h,h),(.3*h,h),(.3*h,h-.05),(0,h-.05)],'planche','#87603F',10)
    m.neuf()
    for q in (.2,.8):m.tour([(.43*h,q*h-.05*h),(.445*h,q*h),(.43*h,q*h+.05*h)],'metal','#3E4A5C',10)
    m.sortir()


def charrette(m,x,y,cap,e=1.):
    m.entrer(x,y,0,cap,e)
    m.neuf();m.boite((0,0,1.),(3.4,1.9,.2),'planche','#8A6040')
    for k in (-1,1):
        m.neuf();m.boite((0,k*.95,1.4),(3.4,.12,.65),'planche','#9A6C46')
        w=np.linspace(0,2*math.pi,15)
        m.neuf();m.tube(np.stack([.1+.85*np.cos(w),0*w+k*1.15,.85+.85*np.sin(w)],1),.11,'boissombre',SOMBRE,5)
        m.neuf()
        for a in range(4):
            q=a*math.pi/4;m.poutre((.1-.8*math.cos(q),k*1.15,.85-.8*math.sin(q)),(.1+.8*math.cos(q),k*1.15,.85+.8*math.sin(q)),.09,.09,'bois',BOIS)
        m.neuf();m.poutre((-1.7,k*.6,1.),(-3.4,k*.5,.35),.12,.12,'bois',BOIS)
    for i in range(6):
        m.neuf();m.boule((-1.2+i*.5,m.alea.uniform(-.5,.5),1.35),.42,'fleur',('#C8503A','#D9973F','#B9B04A')[i%3],8,.8)
    m.sortir()


def bac(m,x,y,l,p,fleurs,cap=0):
    """Jardinière de pierre fleurie."""
    m.entrer(x,y,0,cap)
    m.neuf();m.boite((0,0,.4),(l,p,.8),'muret','#AFA38E')
    m.neuf();m.boite((0,0,.82),(l-.5,p-.5,.06),'terre','#4E3B2A')
    for k in (-1,1):m.neuf();m.boite((k*(l/2-.25),0,.5),(.6,p+.15,1.),'muret','#B9AD97')
    touffes(m,np.stack([m.alea.uniform(-l/2+.6,l/2-.6,int(l*p*2.2)),m.alea.uniform(-p/2+.3,p/2-.3,int(l*p*2.2)),np.full(int(l*p*2.2),1.05)],1),.42,'#6E9148',fleurs)
    m.sortir()


def touffes(m,centres,r,vert,fleurs,dens=16):
    """Petites touffes : feuilles pointues et têtes fleuries."""
    centres=np.asarray(centres,float)
    if not len(centres):return
    a=m.alea
    for part,c,nb,dz in (('feuille',vert,dens,0.),('fleur',None,int(dens*.8),.16)):
        n=len(centres)*nb
        w=a.uniform(0,2*math.pi,n);rr=r*np.sqrt(a.random(n))*.95
        P=np.repeat(centres,nb,0)+np.stack([rr*np.cos(w),rr*np.sin(w),a.uniform(-.1,.5,n)*r+dz],1)
        N=np.stack([np.cos(w)*.5,np.sin(w)*.5,np.ones(n)],1)+a.normal(0,.35,(n,3))
        t=r*a.uniform(.24,.4,n)
        if part=='feuille':col=np.repeat(srgb(vert)[None],n,0)*a.uniform(.7,1.25,(n,1))
        else:
            f=np.array([srgb(q) for q in fleurs]);col=f[a.integers(0,len(f),n)];t=t*.95
        m.neuf();o0=m.objet
        o=o0+np.repeat(np.arange(len(centres)),nb);m.objet=o0+len(centres)
        feuilles(m,P,N,t,part,col,o,np.repeat(np.array([[0,0,1.]]),n,0)*.8+N*.2)


def feuilles(m,P,N,t,mat,couleur,objet,Nl,sous=0.):
    """Losanges orientés par N, éclairés par la normale douce Nl."""
    n=len(P)
    N=N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
    al=m.alea.normal(0,1,(n,3))
    a=np.cross(N,al);a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9)
    b=np.cross(N,a)
    t=np.asarray(t)[:,None]
    Q=np.stack([P-a*t*1.25,P-b*t*.72,P+a*t*1.25,P+b*t*.72],1)
    Nl=Nl/np.maximum(np.linalg.norm(Nl,axis=1,keepdims=True),1e-9)
    m.faces(Q,mat,couleur,np.broadcast_to(np.array([[-1,0],[0,-1],[1,0],[0,1.]]),(n,4,2)),np.repeat(Nl[:,None],4,1),objet=objet,sous=sous)


ESSENCES={ # teintes (lumière, coeur, ombre), rayon des feuilles, fruits
    'chene':(('#8FAE55','#6B8F45','#46683C'),.44,None),
    'pommier':(('#A9BE5E','#7FA04A','#54783F'),.42,'#C8412F'),
    'amandier':(('#F6CBD2','#E79BAC','#B96A85'),.40,None),
    'erable':(('#E8563F','#C8323A','#8E2136'),.42,None),
    'solaire':(('#F2C552','#DB9A38','#A8662C'),.44,None),
    'sapin':(('#6E9468','#4A7456','#2F5349'),.40,None),
    'buisson':(('#86A654','#5F8745','#3F653C'),.34,None)}


def massif(m,c,R,essence,part=1.,dens=1.):
    """Une grappe de feuillage : cœur sombre et coque de feuilles, une identité pour l'encre."""
    (cl,mi,om),rf,fruit=ESSENCES[essence]
    a=m.alea
    o=m.neuf()
    m.boule(tuple(c),R*.86,'feuille',om,10,.86,var=.0)
    n=int(4*math.pi*R*R/(rf*rf)*1.5*dens)
    v=a.normal(0,1,(n,3));v[:,2]=np.abs(v[:,2])*1.05-.42;v/=np.linalg.norm(v,axis=1,keepdims=True)
    P=np.asarray(c)+v*np.array([1,1,.88])*R*a.uniform(.9,1.1,(n,1))
    q=np.clip(v[:,2]*.75+.28+a.normal(0,.16,n)+(a.random(n)<.12)*.35,0,1)[:,None]
    A,B,C=srgb(cl),srgb(mi),srgb(om)
    col=np.where(q>.5,B+(A-B)*(q-.5)*2,C+(B-C)*q*2)*a.uniform(.88,1.12,(n,1))
    ob=np.full(n,o)
    feuilles(m,P,v+a.normal(0,.42,(n,3)),rf*a.uniform(.75,1.25,n),'feuille',col,ob,v+[0,0,.25],sous=np.where(a.random(n)<.1,a.integers(1,60,n),0))
    if fruit:
        k=max(3,int(R*R*3));w=a.normal(0,1,(k,3));w[:,2]=np.abs(w[:,2])*.8;w/=np.linalg.norm(w,axis=1,keepdims=True)
        for u in w:m.neuf();m.boule(tuple(np.asarray(c)+u*R*1.04),.2,'fleur',fruit,6)


def arbre(m,x,y,essence,R,h=None,z=0.):
    """Arbre à grappes. R : rayon de la couronne ; h : hauteur du cœur de la couronne."""
    a=m.alea
    h=h or R*1.25+1.2
    m.entrer(x,y,z)
    tc={'erable':'#5C4038','amandier':'#6A4C42','solaire':'#6B4B33'}.get(essence,'#5F4836')
    m.neuf()
    t=np.linspace(0,1,8);w=a.uniform(0,6.28);dx,dy=.35*math.cos(w),.35*math.sin(w)
    m.tube(np.stack([dx*np.sin(t*3),dy*np.sin(t*3),t*h],1),np.interp(t,[0,.12,.6,1],[.16*R+.12,.1*R+.12,.09*R+.06,.05*R]),'tronc',tc,8)
    for k in range(5):   # racines
        q=k*1.257+w;m.tube([(0,0,.5),(.22*R*math.cos(q),.22*R*math.sin(q),.16),(.38*R*math.cos(q),.38*R*math.sin(q),.0)],[.1*R,.07*R,.02],'tronc',tc,5)
    n=max(5,int(4+R*1.5))
    C=[]
    for i in range(n):   # couronne extérieure, puis dôme
        q=i*2*math.pi/n+a.uniform(-.25,.25);r=R*a.uniform(.56,.7)
        C.append((r*math.cos(q),r*math.sin(q),h+a.uniform(-.24,.05)*R,R*a.uniform(.42,.54)))
    for i in range(max(3,n//2)):
        q=i*2*math.pi/max(3,n//2)+w;r=R*a.uniform(.24,.36)
        C.append((r*math.cos(q),r*math.sin(q),h+a.uniform(.22,.4)*R,R*a.uniform(.44,.55)))
    C.append((0,0,h+.55*R,R*.42))
    for c in C:
        m.neuf();m.tube([(0,0,h*.62),(c[0]*.5,c[1]*.5,h*.62+(c[2]-h*.62)*.6),(c[0]*.8,c[1]*.8,c[2])],[.07*R,.05*R,.03*R],'tronc',tc,5)
    for c in C:massif(m,c[:3],c[3],essence)
    m.sortir()


def sapin(m,x,y,R,h,z=0.):
    m.entrer(x,y,z);a=m.alea
    m.neuf();m.tube([(0,0,0),(0,0,h*.9)],[.24,.08],'tronc','#5A4334',6)
    (cl,mi,om),rf,_=ESSENCES['sapin']
    for i in range(5):
        q=i/5;r=R*(1-q*.78);z0=h*(.13+q*.17*5/5*4.4/4);o=m.neuf()
        m.tour([(r*.86,z0),(r*.5,z0+h*.15),(.05,z0+h*.3)],'feuille',om,12,var=0.)
        n=int(150*r*r/2.2)+40
        w=a.uniform(0,6.283,n);f=np.sqrt(a.random(n))
        rr=r*(.12+.94*f);zz=z0+h*.28*(1-f)-.12*(f>.85)
        P=np.stack([rr*np.cos(w),rr*np.sin(w),zz],1)
        N=np.stack([np.cos(w)*.75,np.sin(w)*.75,np.full(n,.75)],1)
        k=np.clip(.35+(1-f)*.3+a.normal(0,.2,n)+q*.25,0,1)[:,None]
        A,B,C=srgb(cl),srgb(mi),srgb(om)
        col=np.where(k>.5,B+(A-B)*(k-.5)*2,C+(B-C)*k*2)
        feuilles(m,P,N+a.normal(0,.25,(n,3)),.34*a.uniform(.7,1.2,n),'feuille',col,np.full(n,o),N)
    m.sortir()


def rocher(m,x,y,z,r,couleur='#8B857B',graine=None,aplati=.75):
    """Bloc taillé à facettes."""
    a=np.random.default_rng(graine if graine is not None else m.alea.integers(1<<30))
    n=9;th=np.linspace(-1.2,1.57,6);w=np.linspace(0,2*math.pi,n+1)
    k=a.uniform(.78,1.18,(6,n));k=np.concatenate([k,k[:,:1]],1);k[-1]=k[-1].mean()
    e=a.uniform(.85,1.25,2)
    R=r*k
    G=np.stack([R*np.cos(th)[:,None]**.6*np.cos(w)*e[0],R*np.cos(th)[:,None]**.6*np.sin(w)*e[1],R*aplati*np.sin(th)[:,None]],2)
    m.neuf();m.entrer(x,y,z);m.nappe(G,'roche',couleur,lisse=False,var=a.random(5*n));m.sortir()


def garde_corps(m,A,B,pas=1.9,h=1.05,lampes=0):
    """Garde-corps de bois entre deux points, avec potelets et lanternes régulières."""
    A,B=np.asarray(A,float),np.asarray(B,float);L=np.linalg.norm(B-A);n=max(1,int(round(L/pas)))
    for z in (h*.52,h):
        m.neuf();m.poutre((*A,z),(*B,z),.17,.17,'boissombre','#64483A')
    for i in range(n+1):
        p=A+(B-A)*i/n
        gros=lampes and i%lampes==0
        m.neuf();m.boite((*p,(h+.12)/2 if not gros else .75),(.24,.24,h+.12) if not gros else (.48,.48,1.5),'boissombre','#58402F')
        if gros:lanterne(m,*p,1.5+.6,.52)


def jonque(m,x,y,cap,Lh=13.,mats=2,z=EAU,teinte='#7A4C30',voile=IVOIRE,plie=False):
    """Jonque à voiles lattées. La proue regarde vers +x."""
    m.entrer(x,y,z,cap)
    n,k=26,13
    t=np.linspace(-1,1,n);s=np.linspace(-1,1,k)
    larg=Lh*.155*(1-np.abs(t)**2.8*np.where(t>0,.93,.38))
    haut=1.35+1.5*np.clip(t,0,1)**2.4+1.9*np.clip(-t,0,1)**2.2
    fond=-.9+1.*np.abs(t)**3
    T,Sg=np.meshgrid(t,s,indexing='ij')
    X=T*Lh/2*(1+.06*np.abs(Sg)*np.sign(T))
    Y=larg[:,None]*np.sign(Sg)*np.abs(Sg)**.62
    Z=fond[:,None]+(haut-fond)[:,None]*np.abs(Sg)**1.7
    G=np.stack([X,Y,Z],2)
    V=np.concatenate([np.zeros((n,1)),np.cumsum(np.linalg.norm(np.diff(G,axis=1),axis=2),1)],1)
    m.neuf();m.nappe(G,'coque',teinte,np.stack([X+7,V],2),var=.5,inverse=True)
    dk=haut*.0+.95;l2=larg*.93
    P=np.stack([np.stack([t*Lh/2,-l2,dk+.35*np.abs(t)**3],1),np.stack([t*Lh/2,l2,dk+.35*np.abs(t)**3],1)])
    m.neuf();m.nappe(P,'planche','#A57A50',np.stack([np.stack([t*Lh/2,-l2],1),np.stack([t*Lh/2,l2],1)]),var=.4)
    for q in (-1,1):   # plats-bords
        m.neuf();m.tube(np.stack([G[:,0 if q<0 else -1,0],G[:,0 if q<0 else -1,1],haut+.05],1),.16,'boissombre','#4B3024',5)
    # château arrière
    m.neuf();m.boite((-Lh*.33,0,1.75),(Lh*.2,larg.max()*1.45,1.7),'planche','#8A5C3A')
    fenetre(m,(-Lh*.33+0,-larg.max()*.73,1.95),.9,.6,'sud')
    m.entrer(-Lh*.33,0,0);toit(m,Lh*.13,larg.max()*.95,.95,2.55,L=Lh*.1,releve=.3,teinte='#6B4A35',ep=.16,epis=False,faitage='#A9824E');m.sortir()
    for i in range(3):caisse(m,Lh*(.02+.09*i),(-.5,.45,-.1)[i],.98,.75,(8,-14,22)[i])
    for i,(px,hm,lv) in enumerate(((Lh*.03,Lh*.72,Lh*.38),(Lh*.31,Lh*.54,Lh*.27),(-Lh*.36,Lh*.46,Lh*.2))[:mats]):
        m.neuf();m.tube([(px,0,.6),(px-.12,0,hm)],[.19,.1],'boissombre','#5B3E2C',6)
        m.neuf();m.faces([[(px-.12,0,hm+.1),(px-1.7,.25,hm-.05),(px-.12,.02,hm-.5)]],'banniere','#B23A34',var=.5)
        if plie:
            m.neuf();m.tube([(px-lv*.55,.2,1.9),(px+lv*.35,-.1,2.)],[.3,.36],'voile',voile,7);continue
        tt=np.linspace(0,1,11);ss=np.linspace(0,1,9)
        Te,Ss=np.meshgrid(tt,ss,indexing='ij')
        ang=math.radians(24+6*i)
        la=lv*(1-.42*Te**1.6);av=.26+.0*Te
        u=(Ss-av)*la+(.16*lv*Te)
        bombe=.13*lv*np.sin(Ss*math.pi)*(.55+.45*np.sin(Te*math.pi))
        zv=2.3+Te*(hm-2.9)+(Ss-.3)*-lv*.22*Te-.06*np.sin(Te*math.pi*7)**2*(Ss>.9)
        cu=np.stack([px-(u*math.cos(ang))-bombe*math.sin(ang)*.0,-(u*math.sin(ang))-bombe,zv],2)
        m.neuf();m.nappe(cu,'voile',voile,np.stack([Ss*la,Te*7],2),var=.5,inverse=True)
        for r in range(8):
            j=np.clip(r/7,0,1);l=np.stack([np.interp(j,tt,cu[:,q,c]) for q in range(9) for c in range(3)]).reshape(9,3)
            m.neuf();m.tube(l,.06 if 0<r<7 else .12,'boissombre','#6B4B34',4)
        m.neuf();m.tube([(px-.1,0,hm-.3),(-Lh*.46,0,3.1)],.045,'corde','#4A3A2E',3)
    m.neuf();m.tube([(Lh*.46,0,2.6),(Lh*.6,0,3.3)],[.13,.07],'boissombre','#5B3E2C',5)
    m.neuf();m.tube([(Lh*.03,0,Lh*.69),(Lh*.59,0,3.3)],.045,'corde','#4A3A2E',3)
    lanterne(m,-Lh*.5,0,3.6,.32)
    m.sortir()


def barque(m,x,y,cap,L=4.6):
    m.entrer(x,y,EAU,cap)
    n,k=14,9;t=np.linspace(-1,1,n);s=np.linspace(-1,1,k)
    b=.85*(1-np.abs(t)**2.6*.86);h=.55+.45*np.abs(t)**2.5
    T,S=np.meshgrid(t,s,indexing='ij')
    G=np.stack([T*L/2,b[:,None]*np.sign(S)*np.abs(S)**.6,-.25+(h[:,None]+.25)*np.abs(S)**1.6],2)
    m.neuf();m.nappe(G,'coque','#86583A',inverse=True,var=.4)
    P=np.stack([np.stack([t*L/2,-b*.82,0*t+.22],1),np.stack([t*L/2,b*.82,0*t+.22],1)])
    m.neuf();m.nappe(P,'planche','#9C7450',var=.6)
    for q in (0,-1):m.neuf();m.tube(np.stack([G[:,q,0],G[:,q,1],h+.03],1),.08,'boissombre','#4B3024',5)
    for q in (-.35,.25):m.neuf();m.boite((q*L/2,0,.42),(.34,1.45,.1),'planche','#B08657')
    m.neuf();m.poutre((-.9,-1.2,.62),(1.,.9,.7),.09,.07,'bois',BOISCLAIR)
    m.sortir()


# ------------------------------------------------------------------ le lieu

RIVE=np.array([   # trait de côte du flanc d'Oréa à l'est du quai, du nord au sud, en mètres
    (-113,24.6),(-109,27.5),(-104,31),(-101,37),(-96,42),(-90,50),(-80,60),(-40,75),(40,60),(60,0),(20,-60),(-40,-62),
    (-66,-49),(-76,-43),(-84,-40.5),(-91,-35.5),(-97,-33.5),(-102,-29),(-108,-27.5),(-113.5,-24.5),(-117.5,-20.5),(-118.5,-15)],float)
CHEMINS=[   # allées de pierre du flanc : points et demi-largeur
    ([(-117,3),(-112,-9.5),(-105,-11.5),(-98,-14.5),(-90,-17.5),(-80,-21),(-66,-24)],2.3),
    ([(-98,-14.5),(-97,-4),(-96.5,8),(-94,20),(-86,29),(-74,36)],1.7)]


def cote(points,pas=1.1,graine=3):
    """Rivage rééchantillonné et irrégulier."""
    a=np.random.default_rng(graine)
    P=np.concatenate([points,points[:1]]);d=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))])
    s=np.arange(0,d[-1],pas);Q=np.stack([np.interp(s,d,P[:,0]),np.interp(s,d,P[:,1])],1)
    n=len(Q);b=np.zeros((n,2))
    for f,am in ((9,.9),(4,.6),(2,.35)):
        g=a.normal(0,1,(n//f+2,2));x=np.arange(n)/f
        for c in (0,1):b[:,c]+=am*np.interp(x,np.arange(len(g)),g[:,c])
    return Q+b


def paysage(m):
    """Eau, quai de pierre, estacade de bois et flanc d'Oréa."""
    m.neuf();m.faces([[(-420,-300,EAU),(160,-300,EAU),(160,320,EAU),(-420,320,EAU)]],'eau','#1B4A5E',var=.5)
    m.neuf()
    Q=cote(RIVE);c=np.array([-60.,5.])
    n=len(Q);S=np.roll(Q,-1,0)
    m.faces(np.stack([np.concatenate([np.repeat(c[None],n,0),np.full((n,1),-.03)],1),np.concatenate([S,np.full((n,1),-.03)],1),np.concatenate([Q,np.full((n,1),-.03)],1)],1),
            'herbe','#7E9A50',var=.5)
    # falaise de roche
    a=np.random.default_rng(8)
    d=np.roll(Q,-1,0)-np.roll(Q,1,0);nx=np.stack([-d[:,1],d[:,0]],1);nx/=np.linalg.norm(nx,axis=1,keepdims=True)
    if ((Q+nx-c)**2).sum()<((Q-c)**2).sum():nx=-nx
    rangs=[]
    for i,(z,o,j) in enumerate(((-.02,0,.0),(.1,.35,.25),(-1.,.8,.55),(-2.2,1.2,.65),(EAU-.4,2.1,.7))):
        q=Q+nx*(o+a.normal(0,j,(n,1)));rangs.append(np.concatenate([q,np.full((n,1),z)+a.normal(0,j*.28,(n,1))*(i>0)],1))
    G=np.stack(rangs)
    sous=(Q[:,0]<-110.)&(Q[:,1]>-14.5)&(Q[:,1]<24.9);G[1:,sous,:2]=Q[sous];G[1:,sous,2]=-4.5   # raccord caché sous le quai
    G=np.concatenate([G,G[:,:1]],1)
    m.neuf()
    m.nappe(G[1:],'roche','#8C8377',lisse=False,var=a.random((3*n,)))
    m.neuf();m.nappe(G[:2],'herbe','#7E9A50',var=.5)
    for i in range(0,n,3):
        if -122<Q[i,0]<-74 and a.random()<.8:
            p=Q[i]+nx[i]*a.uniform(1.8,3.4);rocher(m,*p,EAU+a.uniform(-.1,.5),a.uniform(.8,1.9))
    # quai de pierre au nord de l'allée
    m.neuf()
    z=0.
    m.faces([[(-173,.4,z),(-112.5,.4,z),(-112.5,25.1,z),(-173,25.1,z)]],'dalle','#B3A48C',var=.5)
    m.faces([[(-119.5,-15.5,-.005),(-112,-15.5,-.005),(-112,.45,-.005),(-119.5,.45,-.005)]],'herbe','#7E9A50',var=.5)
    # estacade
    m.neuf()
    m.faces([[(-185,-17.5,.0),(-117,-17.5,.0),(-117,.4,.0),(-185,.4,.0)],[(-185,.4,.0),(-173,.4,.0),(-173,17.5,.0),(-185,17.5,.0)]],'planche','#A58A6C',
            [[(-17.5,-185),(-17.5,-117),(.4,-117),(.4,-185)],[(.4,-185),(.4,-173),(17.5,-173),(17.5,-185)]],var=.5)
    m.neuf();m.boite((-151,-17.55,-.35),(68.2,.3,.75),'bois','#6E4E37')
    m.neuf();m.poutre((-117,-17.5,-.35),(-117,.4,-.35),.3,.75,'bois','#6E4E37')
    m.neuf();m.boite((-151,-17.1,-1.15),(68,.35,.5),'boissombre','#523A2B')
    for x in np.arange(-184.4,-116.8,3.4):
        for y in (-17.2,-13.6,-10):
            m.neuf();m.tube([(x,y,EAU-1),(x,y,-.3)],.34,'boissombre','#5A4232',7)
        m.neuf();m.poutre((x,-17.3,-2.7),(x+3.4,-17.3,-.8),.18,.18,'boissombre','#523A2B')
    m.neuf();m.faces([[(-184.5,-9.5,EAU-1),(-117.2,-9.5,EAU-1),(-117.2,-9.5,0),(-184.5,-9.5,0)]],'boissombre','#2C211C')
    # mur de quai est et nord, muret bas
    for A,B in (((-173.2,17.5),(-173.2,25.1)),((-173.2,25.1),(-112.5,25.1))):
        A,B=np.array(A),np.array(B);hz=abs(B[0]-A[0])>1;L=np.linalg.norm(B-A)*(1 if hz else m.sy);q=(A+B)/2
        m.neuf();m.boite((*q,.35),(L+.5,.6,.9) if hz else (.6,L+.5,.9),'pierre',MURET)
        m.neuf();m.boite((*q,.86),(L+.7,.8,.16) if hz else (.8,L+.7,.16),'muret','#BDB19B')
        for i in range(int(L//10)+1):
            p=A+(B-A)*(i+.5)/(int(L//10)+1);m.neuf();m.boite((*p,.75),(.95,.95,1.5),'muret','#B4A893');lanterne(m,*p,2.1,.55)
    # bordure entre dalles et planches
    m.neuf();m.boite((-151.,.45,.03),(68,.5,.14),'muret','#BDB19B')
    garde_corps(m,(-184.8,-17.2),(-166.6,-17.2),lampes=5);garde_corps(m,(-162.4,-17.2),(-133.2,-17.2),lampes=5);garde_corps(m,(-129,-17.2),(-117.3,-17.2),lampes=5)
    garde_corps(m,(-184.8,17.2),(-184.8,-1.5),lampes=5);garde_corps(m,(-184.8,-6.5),(-184.8,-17.2),lampes=5);garde_corps(m,(-184.8,17.2),(-173.4,17.2),lampes=5)
    # deux descentes et leurs pontons flottants
    for x,l in ((-164.5,3.6),(-131.1,3.6)):
        for i in range(9):
            m.neuf();m.boite((x,-17.9-i*.55,-.25-i*.3),(l,.62*m.sy,.2),'planche','#A27A54')
        for k in (-1,1):m.neuf();m.poutre((x+k*l/2,-17.6,.75),(x+k*l/2,-22.4,-1.9),.14,.14,'boissombre','#58402F')
        m.neuf();m.boite((x,-26.,EAU+.45),(5.2,9.8,.3),'planche','#A47C55')
        m.neuf();m.boite((x,-26.,EAU+.15),(4.9,9.5,.4),'boissombre','#4A3528')
        for a1 in (-1,1):
            for b1 in (-3.2,3.2):
                m.neuf();m.tube([(x+a1*2.7,-26+b1,EAU-.6),(x+a1*2.7,-26+b1,EAU+1.6)],.2,'boissombre','#5A4232',7)
        lampadaire(m,x-2.1,-29.2,1.6,EAU+.6)


def peupler(m,acteurs,reglage):
    """Place chaque objet du niveau à sa position ; les couronnes sont réduites pour laisser voir le sol."""
    A={a['nom']:a for a in acteurs}
    def pos(n):return A[n]['position'][:2]
    styles={'MaisonBrume':dict(teinte='brume',signe='#5E86B4',volets='#5B7FA6',h2=4.8,H=4.8,auvent=None,porte='#5B6E86'),
            'MaisonBraise':dict(teinte='ardoise',signe='#B8402F',volets='#A2392F',auvent=('#C4423A',1),jupe=False,croupe=False,porte='#8C3E2C',H=4.2),
            'MaisonSauge':dict(teinte='sarcelle',signe='#5E8E5A',volets='#5C875B',auvent=('#4E8A72',1),jupe=False,porte='#4F6E4B',H=4.2)}
    dernier=None
    for n,a in A.items():
        if dernier:m.registre[dernier]=(o0,m.objet)
        dernier,o0=n,m.objet
        maille=a['mailles'][0].get('maillage','').split('/')[-1]
        genre=n if n in styles else maille if n.startswith('LogisArtisan') and maille in styles else None
        if genre:
            e=a['echelle'][0];c=a['centre'];d=a['dimensions']
            p=min(d[1]/e,10.6)*e/m.sy;m.entrer(c[0],c[1]-(d[1]-p)/2,0,a['cap'],e);maison(m,min(d[0]/e,12.4),10.6,styles[genre] if n in styles else dict(styles[genre],auvent=None,lucarne=False));m.sortir()
        elif n=='BanqueDesMarees':
            c,d=a['centre'],a['dimensions'];m.entrer(c[0],c[1]-(d[1]-11.2/m.sy)/2,0);banque(m,14.8,11.2);m.sortir()
        elif maille=='Halle':
            c,d=a['centre'],a['dimensions'];m.entrer(c[0],c[1]-(d[1]-d[1]/m.sy)/2,0);halle(m,a['dimensions'][0],a['dimensions'][1]);m.sortir()
        elif maille=='MaisonDuPhare':
            m.entrer(*pos(n),0,a['cap']);phare(m);m.sortir()
        elif maille=='Salines':
            m.entrer(*a['centre'][:2],0,a['cap']+180,a['echelle'][0]*1.16);etal(m,5.8,3.3,'#3F6E94',1,('#D8C24E','#B9C95A','#C8503A'));m.sortir()
        elif maille in ('Herboriste','Boulanger'):
            m.entrer(*a['centre'][:2],0,a['cap'],1.28)
            etal(m,5.4,3.,*(('#3E8069',1,('#8A6BB8','#C8503A','#7FB07A')) if maille=='Herboriste' else ('#C23F3A',1,('#D9A05A','#C8503A','#E0B96E'))));m.sortir()
        elif maille=='Charrette':charrette(m,*pos(n),a['cap'],1.15)
        elif maille=='Oriflamme':oriflamme(m,*pos(n),7.,a['cap'])
        elif maille in ('Caisse','Tonneau','SM_Maree_Fut') and 'Socle' not in n:
            x,y,z=a['position'];g=n.rsplit('_',1)[0];ox,oy=pos(g+'_0');k=1.45
            x,y,z=ox+(x-ox)*k,oy+(y-oy)*k,(z-SOL)*k if z-SOL>.5 else 0.
            if maille=='Caisse':caisse(m,x,y,z,(a['dimensions'][2])*k,a['cap'])
            else:tonneau(m,x,y,z,a['dimensions'][2]*k)
        elif maille=='ArcDuLevant':
            m.entrer(*pos(n));t=np.linspace(0,math.pi,17)
            for k in (-1,1):m.neuf();m.boite((0,k*2.3,.3),(1.1,.9,.6),'muret',MURET);m.neuf();m.tube([(0,k*2.3,.3),(0,k*2.25,3.)],.27,'bois','#8A5636',7)
            m.neuf();m.tube(np.stack([0*t,2.35*np.cos(t),2.9+1.7*np.sin(t)],1),.32,'bois','#A5673C',7)
            for q in (.55,1.05,2.1,2.6):   # fanions
                m.neuf();y,z=2.35*math.cos(q),2.9+1.7*math.sin(q);m.faces([[(-.5,y,z-.1),(.5,y,z-.1),(0,y,z-1.05)]],'banniere',('#8E2F3C','#2B4FA0')[int(q*10)%2],var=.5)
            m.neuf();m.tour([(0,-.75),(.48,0),(0,.75)],'jade','#7CE0CC',6,bas=5.15)
            m.sortir()
        elif maille.startswith('Borne'):
            m.entrer(*pos(n));m.neuf();m.boite((0,0,.4),(.9,.9,.8),'muret',MURET);m.neuf();m.tube([(0,0,.5),(0,0,4.2)],.18,'boissombre',BOIS,6)
            m.neuf();m.boite((-.95,-.1,3.4),(2.1,.2,.75),'banniere','#8E2F3C');m.neuf();m.boite((.85,-.1,2.6),(1.9,.2,.7),'banniere','#2C4A86');m.neuf();m.boule((0,0,4.35),.3,'or',OR,8);m.sortir()
        elif maille=='EtabliDesMarees':
            m.entrer(*pos(n));m.neuf();m.boite((0,0,.5),(2.4,.9,1.),'planche','#7E5A3C');m.neuf();m.boite((0,.42,1.4),(2.4,.12,1.2),'boissombre',BOIS)
            m.neuf();m.boite((-.6,.3,1.6),(.16,.1,1.1),'metal','#B9C7D2');m.neuf();m.boite((.2,.3,1.6),(.16,.1,1.1),'metal','#B9C7D2');m.sortir()
    m.registre[dernier]=(o0,m.objet)
    # verger, sapins et érables : R d'illustration
    R={'PommierFruits':('pommier',.215),'AmandierFleurs':('amandier',.2),'CheneFeuille':('chene',.185),'ArbreSolaire':('solaire',.175),'ErableVeilleur':('erable',.235)}
    for n,a in A.items():
        maille=a['mailles'][0].get('maillage','').split('/')[-1]
        x,y=a['position'][:2]
        if not(-205<x<-62 and -60<y<70):continue
        if maille in R:
            es,k=R[maille];arbre(m,x,y,es,min(a['dimensions'][0]*k,{'Sylve_04':3.1,'Sylve_03':2.9}.get(n,4.)))
        elif maille.startswith('Tree_'):sapin(m,x,y,a['dimensions'][0]*.42,a['dimensions'][2]*.86)
    lav=[a for n,a in A.items() if n.startswith('Jardins_Lavande')]
    touffes(m,[(*a['position'][:2],.25) for a in lav],.55,'#6F8F5C',('#8A6CC4','#A98BDA','#6F55A8'))
    # puits du jardin
    x,y=pos('JardinRive_Margelle')
    m.entrer(x,y,0,4)
    m.neuf();m.tour([(1.15,0),(1.15,.85),(.8,.85),(.8,.5),(0,.5)],'pierre','#A39885',14)
    for k in (-1,1):m.neuf();m.boite((k*1.25,0,1.3),(.2,.2,2.6),'boissombre',BOIS)
    toit(m,1.55,1.,.75,2.35,L=1.55,releve=.12,teinte='#7A5B41',pignon=True,ep=.14,epis=False,faitage='#A9824E');m.sortir()
    # jardinières du quai et de la banque
    for x,y,l in ((-147.4,-14.,6.2),(-132.7,-14.4,6.4),(-161.8,-14.2,5.2),(-125.4,-14.6,4.4)):
        bac(m,x,y,l,2.2,('#8D70CC','#E6CF5A','#C9A8E8'))
    for x in (-145.3,-132.9):bac(m,x,5.2,3.8,1.9,('#D8564A','#E8A04A','#F2D8C0'))
    # touret de cordage
    m.entrer(-168.6,-13.2,0,20);m.neuf();m.entrer(0,0,1.2)
    for k in (-1,1):
        w=np.linspace(0,2*math.pi,17);r=1.2
        m.neuf();m.tube([(k*1.2,0,0),(k*1.35,0,0)],[r,r],'planche','#5B4130',14)
        P=np.stack([0*w+k*1.36,r*np.cos(w),r*np.sin(w)],1);m.faces([[(k*1.36,0,0),P[i],P[i+1]][::k] for i in range(16)],'planche','#6B4C38',var=.3)
    m.neuf();m.tube([(-1.2,0,0),(1.2,0,0)],.82,'corde','#CDB98A',14);m.sortir();m.sortir()
    # lampadaires des allées
    for x,y in ((-173.6,-8.),(-161.5,-8.5),(-134.,-3.2),(-127.4,-8.8),(-136.2,3.4),(-142.,3.6),(-121.5,3.4),(-114.,-6.),(-102.,-14.8),(-95.,-14.),(-179.5,-13.),(-178.5,10.5)):
        lampadaire(m,x,y)
    # bosquets du flanc, rive nord et buissons
    a=np.random.default_rng(21)
    for x,y,e,r in ((-105.5,-19.5,'chene',3.2),(-101.5,-24.,'pommier',2.6),(-93.5,-27.5,'chene',3.4),(-86.5,-31,'amandier',2.8),(-80,-35,'chene',3.6),(-98,20.5,'chene',3.),(-106.4,19.6,'chene',2.8),(-102.4,23.,'pommier',2.5),(-95.5,27,'pommier',3.),(-104,22.5,'solaire',2.8),(-101,29.5,'chene',3.2),(-96.5,34.5,'amandier',2.6),(-78,18,'chene',3.8),(-79,5,'chene',3.8),(-80,-10,'pommier',3.2),(-72,28,'chene',3.8),(-76,42,'solaire',3.4),(-70,0,'chene',4),(-74,-30,'solaire',3.2)):
        arbre(m,x,y,e,r)
    for i in range(70):
        x,y=a.uniform(-118,-74),a.uniform(-33,38)
        if ((Qi:=RIVE)[:,0].min()>x) or not dans(x,y,RIVE,2.5) or distance_chemins(x,y)<3.2 or (-120<x<-97.5 and -9.5<y<17):continue
        m.entrer(x,y,0);massif(m,(0,0,.35),a.uniform(.5,1.),'buisson');m.sortir()
    for x,y,l in ((-171.5,20.8,1.),(-169,22.6,.8),(-158.8,21.6,1.1),(-147.6,21.5,1.1),(-131.8,21.6,1.),(-117.5,21.5,1.2),(-115,18.5,.9),(-160.,18.,.8),(-131.6,17.5,.8)):
        m.entrer(x,y,0);massif(m,(0,0,.6),l,'buisson');m.sortir()
    arbre(m,-147.9,18.6,'chene',2.6);arbre(m,-131.9,19.2,'pommier',2.4);arbre(m,-159.6,20.6,'chene',2.5);arbre(m,-116.3,21.6,'chene',2.8)
    # bateaux : la grande jonque du ponton ouest, deux jonques et des barques
    for x,y,c,L in reglage['bateaux']:jonque(m,x,y,c-reglage['azimut'],L,3 if L>19 else 2)
    barque(m,-168.9,-25.5,82);barque(m,-126.9,-27.,96);barque(m,-159.8,-26.6,74)
    for x,y,q in reglage['rochers']:rocher(m,x,y,EAU+.2,q,aplati=.95)
    x,y=reglage['ilot']
    for a,b,q in ((0,0,3.2),(3.5,-1.5,2.1),(-3.4,2.6,2.2),(1.5,3.5,2.6),(-6.,-.8,1.2)):rocher(m,x+a,y+b/m.sy,EAU+.2,q,aplati=.95)
    sapin(m,x+.2,y+.4,1.9,5.6,-1.);sapin(m,x+1.8,y+3.2/m.sy,1.6,4.8,-1.)
    for x in np.arange(-182,-118,7.1):   # bittes d'amarrage
        m.neuf();m.entrer(x,-16.2,0);m.tour([(.24,0),(.22,.6),(.38,.68),(.38,.9),(0,.95)],'metal','#4A5564',8);m.sortir()


def dans(x,y,P,marge=0.):
    q=np.roll(P,-1,0);c=((P[:,1]>y)!=(q[:,1]>y))&(x<(q[:,0]-P[:,0])*(y-P[:,1])/(q[:,1]-P[:,1]+1e-9)+P[:,0])
    if not c.sum()%2:return False
    t=np.clip(((x-P[:,0])*(q-P)[:,0]+(y-P[:,1])*(q-P)[:,1])/((q-P)**2).sum(1),0,1)
    return np.hypot(P[:,0]+t*(q-P)[:,0]-x,P[:,1]+t*(q-P)[:,1]-y).min()>marge


def distance_segments(X,Y,points):
    d=np.full(np.shape(X),1e9,np.float32)
    for (ax,ay),(bx,by) in zip(points[:-1],points[1:]):
        vx,vy=bx-ax,by-ay;t=np.clip(((X-ax)*vx+(Y-ay)*vy)/(vx*vx+vy*vy),0,1)
        d=np.minimum(d,np.hypot(ax+t*vx-X,ay+t*vy-Y))
    return d


def distance_chemins(x,y):
    return float(min(distance_segments(np.float64(x),np.float64(y),p)-l+1.5 for p,l in CHEMINS))


# ------------------------------------------------------------------ prise de vue

class Vue:
    """Projection parallèle : droite d, haut h (vecteurs du monde), k pixels par mètre."""
    def __init__(self,largeur,reglage):
        azimut,plongee,centre,metres=(reglage[k] for k in ('azimut','plongee','centre','metres'));self.reglage=reglage;self.sy=reglage['etire']
        t,e=math.radians(azimut),math.radians(plongee)
        self.l=largeur;self.ht=int(round(largeur*UTILE[1]/UTILE[0]))
        self.d=np.array([math.cos(t),math.sin(t),0.])
        self.h=np.array([-math.sin(t)*math.sin(e),math.cos(t)*math.sin(e),math.cos(e)])
        self.b=np.cross(self.d,self.h)
        self.c=np.array([*centre,0.]);self.metres=metres;self.k=largeur/metres

    def pixel(self,p):
        """(x, y, z) en mètres, z compté depuis le quai → (u, v) en pixels, origine en haut à gauche."""
        q=(np.asarray(p,float)-self.c)*np.array([1.,self.sy,1.])
        return self.l/2+q@self.d*self.k,self.ht/2-q@self.h*self.k

    def affine(self):
        a,b=self.k*self.d[:2]*[1,self.sy];d,e=-self.k*self.h[:2]*[1,self.sy]
        return dict(a=a,b=b,c=self.l/2-a*self.c[0]-b*self.c[1],d=d,e=e,f=self.ht/2-d*self.c[0]-e*self.c[1])


def maillage(nom,lots,matiere,scene):
    import bpy
    for k,parts in lots.items():
        if not parts:continue
        P,N,U,I,C=(np.concatenate([p[i] for p in parts]).reshape(-1,3).astype(np.float32) for i in range(5))
        n=len(P);me=bpy.data.meshes.new(f'{nom}{k}')
        me.vertices.add(n);me.vertices.foreach_set('co',P.ravel())
        me.loops.add(n);me.loops.foreach_set('vertex_index',np.arange(n,dtype=np.int32))
        me.polygons.add(n//k);me.polygons.foreach_set('loop_start',np.arange(0,n,k,dtype=np.int32))
        for a,v in (('nor',N),('uvm',U),('ident',I),('teinte',C)):
            me.attributes.new(a,'FLOAT_VECTOR','POINT').data.foreach_set('vector',v.ravel())
        me.materials.append(matiere);me.update(calc_edges=True)
        o=bpy.data.objects.new(me.name,me);scene.collection.objects.link(o)


def toile(nom,eau=False):
    """Matière mate qui livre aussi ses coordonnées de peinture."""
    import bpy
    m=bpy.data.materials.new(nom);m.use_nodes=True
    n=m.node_tree.nodes;L=m.node_tree.links;n.clear()
    s=n.new('ShaderNodeOutputMaterial');d=n.new('ShaderNodeBsdfDiffuse')
    att={}
    for a in ('nor','uvm','ident','teinte'):
        q=n.new('ShaderNodeAttribute');q.attribute_name=a;att[a]=q
        if a!='teinte':
            o=n.new('ShaderNodeOutputAOV');o.aov_name=a;L.new(q.outputs['Vector'],o.inputs['Color'])
    L.new(att['teinte'].outputs['Vector'],d.inputs['Color'])
    if eau:
        g=n.new('ShaderNodeBsdfAnisotropic');g.inputs['Roughness'].default_value=.06;g.inputs['Color'].default_value=(1,1,1,1)
        b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.12;t=n.new('ShaderNodeTexNoise');t.inputs['Scale'].default_value=.8;t.inputs['Detail'].default_value=2.
        geo=n.new('ShaderNodeNewGeometry');L.new(geo.outputs['Position'],t.inputs['Vector']);L.new(t.outputs['Fac'],b.inputs['Height']);L.new(b.outputs['Normal'],g.inputs['Normal'])
        x=n.new('ShaderNodeMixShader');x.inputs[0].default_value=.5
        L.new(d.outputs[0],x.inputs[1]);L.new(g.outputs[0],x.inputs[2]);L.new(x.outputs[0],s.inputs[0])
    else:
        L.new(att['nor'].outputs['Vector'],d.inputs['Normal']);L.new(d.outputs[0],s.inputs[0])
    return m


def rendre(acteurs,vue,sur,echantillons,threads,dossier):
    """Deux rendus : la lumière (débruitée), puis les couches de dessin sans lissage à « sur » fois la taille."""
    import bpy
    from mathutils import Matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    m=Monde(etire=vue.sy);paysage(m);peupler(m,acteurs,vue.reglage)
    iE=M['eau'];fines=[M[n] for n in ('voile','banniere','rayure')]
    eau={3:[],4:[]};sec={3:[],4:[]}
    for k in (3,4):
        for p in m.lots[k]:(eau if p[2][0,0,2]==iE else sec)[k].append(p)
    for k in (3,4):
        for q in sec[k]:
            if q[2][0,0,2] in fines:q[1][(q[1]@vue.b)<0]*=-1
    maillage('Decor',sec,toile('Gouache'),s);maillage('Eau',eau,toile('Eau',True),s)
    print('facettes',sum(len(p[0]) for k in (3,4) for p in m.lots[k]),'objets',m.objet,flush=True)
    r=s.render;r.engine='CYCLES';r.threads_mode='FIXED';r.threads=threads
    r.resolution_percentage=100;r.use_persistent_data=True;r.film_transparent=False
    cam=bpy.data.cameras.new('Vue');cam.type='ORTHO';cam.ortho_scale=vue.metres*vue.ht/vue.l;cam.clip_end=900;cam.clip_start=.1
    o=bpy.data.objects.new('Vue',cam);s.collection.objects.link(o);s.camera=o
    pos=vue.c*[1,vue.sy,1]+vue.b*300
    o.matrix_world=Matrix([[*(vue.d[i],vue.h[i],vue.b[i],pos[i])] for i in range(3)]+[[0,0,0,1]])
    # soleil bas du soir, venu de l'ouest-sud-ouest, et ciel froid
    from mathutils import Vector
    so=bpy.data.lights.new('Soleil','SUN');so.energy=3.5;so.angle=math.radians(4);so.color=(1.,.86,.68)
    ob=bpy.data.objects.new('Soleil',so);s.collection.objects.link(ob)
    az,el=math.radians(214),math.radians(41)
    ob.rotation_euler=Vector((math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el))).to_track_quat('Z','Y').to_euler()
    w=bpy.data.worlds.new('Ciel');s.world=w;w.use_nodes=True
    w.node_tree.nodes['Background'].inputs[0].default_value=(.62,.74,1.,1.);w.node_tree.nodes['Background'].inputs[1].default_value=.72
    for i,p in enumerate(m.lumieres):
        l=bpy.data.lights.new(f'Feu{i}','POINT');l.energy=26.;l.color=(1.,.56,.2);l.shadow_soft_size=.3
        q=bpy.data.objects.new(l.name,l);q.location=(p[0],p[1]*vue.sy,p[2]-.1);s.collection.objects.link(q)
    vl=s.view_layers[0];vl.use_pass_combined=True;vl.use_pass_position=True;vl.use_pass_diffuse_color=True;vl.use_pass_glossy_direct=True;vl.use_pass_glossy_indirect=True
    for a in ('nor','uvm','ident'):
        q=vl.aovs.add();q.name=a;q.type='COLOR'
    i=r.image_settings;i.media_type='MULTI_LAYER_IMAGE';i.file_format='OPEN_EXR_MULTILAYER';i.color_depth='32';i.exr_codec='ZIP';i.use_exr_interleave=True
    c=s.cycles;c.max_bounces=3;c.diffuse_bounces=3;c.glossy_bounces=2;c.use_adaptive_sampling=False;c.sample_clamp_indirect=4.
    r.resolution_x,r.resolution_y=vue.l,vue.ht
    c.samples=echantillons;c.use_denoising=True;c.pixel_filter_type='BLACKMAN_HARRIS';c.filter_width=1.5
    try:c.denoiser='OPENIMAGEDENOISE'
    except TypeError:print('débruiteur indisponible')
    r.filepath=str(dossier/'lumiere.exr');bpy.ops.render.render(write_still=True)
    r.resolution_x,r.resolution_y=vue.l*sur,vue.ht*sur
    c.samples=1;c.use_denoising=False;c.pixel_filter_type='BOX';c.filter_width=.01;c.max_bounces=0;c.diffuse_bounces=0
    for q in list(s.objects):
        if q.type=='LIGHT':bpy.data.objects.remove(q)
    r.filepath=str(dossier/'couches.exr');bpy.ops.render.render(write_still=True)
    (dossier/'vue.json').write_text(json.dumps(dict(lumieres=[list(map(float,p)) for p in m.lumieres],largeur=vue.l,sur=sur,registre={k:v for k,v in m.registre.items() if v[1]>v[0]})))


def lire_exr(chemin,passes):
    """Lecteur minimal d'EXR à lignes (sans compression, ZIPS ou ZIP), réduit aux passes demandées : {canal: tableau}."""
    b=Path(chemin).read_bytes();assert b[:4]==b'\x76\x2f\x31\x01'
    p=8;att={}
    def mot(p):
        q=b.index(b'\0',p);return b[p:q].decode(),q+1
    while b[p]:
        nom,p=mot(p);typ,p=mot(p);n,=struct.unpack_from('<i',b,p);att[nom]=b[p+4:p+4+n];p+=4+n
    p+=1
    canaux=[];q=0;c=att['channels']
    while c[q]:
        z=c.index(b'\0',q);canaux.append((c[q:z].decode(),struct.unpack_from('<i',c,z+1)[0]));q=z+17
    x0,y0,x1,y1=struct.unpack('<4i',att['dataWindow']);l,h=x1-x0+1,y1-y0+1
    comp=att['compression'][0];bloc={0:1,2:1,3:16}[comp];nb=(h+bloc-1)//bloc
    dec=struct.unpack_from(f'<{nb}Q',b,p)
    oct_={0:4,1:2,2:4};typ={0:np.uint32,1:np.float16,2:np.float32};ligne=sum(oct_[t] for _,t in canaux)*l
    voulu={p.lower() for p in passes};out={n:np.empty((h,l),np.float32) for n,_ in canaux if n.split('.')[-2:-1] and n.split('.')[-2].lower() in voulu}
    for o in dec:
        y,n=struct.unpack_from('<ii',b,o);d=b[o+8:o+8+n];nl=min(bloc,h-(y-y0));brut=nl*ligne
        if comp and n<brut:
            a=np.frombuffer(zlib.decompress(d),np.uint8).astype(np.int64)
            a[1:]-=128;a=np.cumsum(a).astype(np.uint8)
            e=np.empty(brut,np.uint8);m2=(brut+1)//2;e[0::2]=a[:m2];e[1::2]=a[m2:];d=e.tobytes()
        k=0
        for r in range(nl):
            for nom,t in canaux:
                if nom in out:out[nom][y-y0+r]=np.frombuffer(d,typ[t],l,k)
                k+=oct_[t]*l
    return out


def couche(exr,nom,comps='RGB'):
    """Prélève les trois composantes d'une passe, quel que soit le suffixe employé par Blender ; la mémoire de la passe est rendue."""
    cl={}
    for k in exr:
        t=k.split('.')
        if len(t)>=2 and nom.lower()==t[-2].lower():cl[t[-1]]=k
    for jeu in (comps,'XYZ','RGB'):
        if all(c in cl for c in jeu):return np.stack([exr.pop(cl[c]) for c in jeu],2)
    raise KeyError(f'{nom} : {sorted(exr)}')


# ------------------------------------------------------------------ peinture

def flou(c,s):
    """Flou gaussien séparable, bords prolongés."""
    if s<=.05:return c.astype(np.float32)
    if s>9:   # grand rayon : on travaille en réduction
        r=int(s//4);h,w=c.shape
        p=np.asarray(Image.fromarray(c.astype(np.float32)).resize((max(1,w//r),max(1,h//r)),Image.BOX))
        return np.asarray(Image.fromarray(flou(p,s/r)).resize((w,h),Image.BICUBIC))
    r=int(math.ceil(s*2.8));k=np.exp(-.5*(np.arange(-r,r+1)/s)**2);k=(k/k.sum()).astype(np.float32)
    c=c.astype(np.float32)
    for axe in (0,1):
        p=np.pad(c,((r,r),(0,0)) if axe==0 else ((0,0),(r,r)),'edge');n=c.shape[axe];o=np.zeros_like(c)
        for i,q in enumerate(k):o+=q*(p[i:i+n] if axe==0 else p[:,i:i+n])
        c=o
    return c


def hacher(i,j,g=0):
    """Tirage stable dans [0, 1) pour une case (i, j)."""
    a=(np.asarray(i).astype(np.int64)*374761393+np.asarray(j).astype(np.int64)*668265263+g*2147483647)&0xffffffff
    a=((a^(a>>13))*1274126177)&0xffffffff;a=((a^(a>>16))*2246822519)&0xffffffff
    return ((a^(a>>15))&0xffffff).astype(np.float32)/16777216.


def bruit(x,y,g=0,octaves=1):
    """Bruit de valeur lisse, moyenne .5 ; une grande image se calcule par bandes, pour ménager la mémoire."""
    if np.ndim(x)==2 and np.shape(x)==np.shape(y) and x.shape[0]>256:
        return np.concatenate([bruit(x[k:k+256],y[k:k+256],g,octaves) for k in range(0,x.shape[0],256)])
    s=0.;p=1.;t=0.
    for o in range(octaves):
        X,Y=x*2**o,y*2**o;i,j=np.floor(X),np.floor(Y);a,b=X-i,Y-j;a=a*a*(3-2*a);b=b*b*(3-2*b)
        h=lambda u,v:hacher(i+u,j+v,g+o*17)
        s=s+p*((h(0,0)*(1-a)+h(1,0)*a)*(1-b)+(h(0,1)*(1-a)+h(1,1)*a)*b);t+=p;p*=.5
    return (s/t).astype(np.float32)


def lisse(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)


def teinte(h):return np.array([int(h[i:i+2],16) for i in (1,3,5)],np.float32)/255


def vers_srgb(c):
    c=np.maximum(c,0);return np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,1e-7)**(1/2.4)-.055).astype(np.float32)


def kuwahara(I,r):
    """Lissage en touches : chaque point prend la moyenne du quadrant voisin le plus calme."""
    h,w,_=I.shape
    def somme(a):
        p=np.pad(a,((r+1,r),(r+1,r)),'edge').astype(np.float64).cumsum(0).cumsum(1);return p
    lum=I.mean(2);meil=np.full((h,w),1e9,np.float32);out=np.zeros_like(I);n=(r+1)**2
    S=[somme(I[...,c]) for c in range(3)];Sl=somme(lum);S2=somme(lum*lum)
    for dy in (0,r):
        for dx in (0,r):
            def q(p):return (p[dy+r+1:dy+r+1+h,dx+r+1:dx+r+1+w]-p[dy:dy+h,dx+r+1:dx+r+1+w]-p[dy+r+1:dy+r+1+h,dx:dx+w]+p[dy:dy+h,dx:dx+w])/n
            v=(q(S2)-q(Sl)**2).astype(np.float32);k=v<meil;meil=np.where(k,v,meil)
            for c in range(3):out[...,c]=np.where(k,q(S[c]),out[...,c])
    return out


def agrandir(a,h,w):
    if a.ndim==2:return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w,h),Image.BICUBIC))
    return np.stack([agrandir(a[...,i],h,w) for i in range(a.shape[2])],2)


def textures(mat,U,V,P,var,sous,base):
    """Peint chaque matière : renvoie couleur sRGB, encre fine (0 à 1). Toutes les longueurs sont en mètres."""
    H,W=mat.shape;C=base.copy();T=np.zeros((H,W),np.float32)
    def trait(d,l):return 1-lisse(l*.55,l*1.45,np.abs(d))      # trait de demi-largeur l (mètres)
    def bandes(x,pas):q=x/pas;i=np.floor(q);return i,(q-i-.5)*pas
    def sur(nom,fait):
        k=mat==M[nom]
        if not k.any():return
        r=fait(U[k],V[k],P[k],var[k],sous[k],C[k])
        C[k]=np.clip(r[0],0,1.2);T[k]=np.maximum(T[k],r[1])
    ivoire=teinte('#EFE0C2');or_=teinte('#C89245');nuit=teinte('#2B4270')

    def tuile(u,v,P,q,s,c):
        i,d=bandes(u+.05*np.sin(v*1.7),.66);j,e=bandes(v+hacher(i,0,3)*.12,.62)
        t=1+.17*np.cos((d/.66+.12)*2*math.pi)+(hacher(i,j,5)-.5)*.16+(bruit(u*.35,v*.5,2)-.5)*.3
        t+=.10*lisse(1.5,4.5,v)-.10*(1-lisse(0,1.1,v))
        c=c*t[:,None];r=hacher(i,j,9);c=np.where((r>.965)[:,None],c*1.0+teinte('#46586E')*.18,c)
        fort=.55+.75*bruit(i*3.7,v*.55,4)
        l=trait(.33-np.abs(d),.055*fort)*np.clip(fort,0,1)*.9
        l2=trait(.31-np.abs(e),.04)*(bruit(i*5.1,j*3.3,8)>.52)*(np.abs(d)<.28)*.55
        return c,np.maximum(l,l2)

    def dalles(x,y,c,hr=1.5,lo=2.1,g=0,jeu=.05,tons=('#C2B196','#B09F87','#A3957F','#B8AB97')):
        x=x+.10*(bruit(x*.8,y*.8,g+1)-.5);y=y+.10*(bruit(x*.8,y*.8,g+2)-.5)
        j,e=bandes(y,hr);k=hacher(j,3,g);i,d=bandes(x+k*lo*3,lo*(.8+.4*hacher(j,7,g)));L=lo*(.8+.4*hacher(j,7,g))
        h=hacher(i,j,g+5);to=np.stack([teinte(a) for a in tons]);n=len(tons)
        c=to[(h*n).astype(int)%n]*(1+(hacher(i,j,g+6)-.5)*.12)[:,None]
        c=c*(1+(bruit(x*1.3,y*1.3,g+9,2)-.5)*.22)[:,None]
        fort=.5+.9*bruit(x*.45,y*.45,g+11)
        l=np.maximum(trait(hr/2-np.abs(e),jeu*fort),trait(L/2-np.abs(d),jeu*fort))*np.clip(fort,.2,.85)
        return c,l

    def promenade(u,v,P,q,s,c):
        x,y=P[:,0],P[:,1];c,l=dalles(x,y,c)
        # allée du Passage : pavés bleutés bordés de laiton
        k=(x>-170.3)&(x<-141.8)&(np.abs(y-2.2)<1.85)
        if k.any():
            a,b=dalles(x[k],y[k],c[k],.74,.95,31,.06,('#8C9BAC','#7888A0','#96A0A6','#6E7F97'));c[k]=a;l[k]=b*.95
        b=(x>-170.6)&(x<-141.5)&(np.abs(np.abs(y-2.2)-1.98)<.13);c[b]=or_*.92;l[b]=0
        # soleil de la banque, marqueté dans le dallage
        dx,dy=x+139.1,y-3.75;r=np.hypot(dx,dy);k=r<3.03
        if k.any():
            r,a=r[k],np.arctan2(dy[k],dx[k]);z=np.abs(((a/(2*math.pi)*8)%1)-.5)*2;z2=np.abs(((a/(2*math.pi)*8+.5)%1)-.5)*2
            col=np.repeat(teinte('#CDBC9C')[None],len(r),0)
            ray=r<(.95+1.7*np.clip(1-(1-z)*1.6,0,1));ra2=r<(.95+1.05*np.clip(1-(1-z2)*1.6,0,1))
            col[ra2]=teinte('#8E6A3A');col[ray]=teinte('#D6A14A')
            col[r<.95]=teinte('#2F4C86');col[r<.55]=teinte('#E2B557')
            an=(r>2.72)&(r<3.);col[an]=teinte('#7A5A3C')
            li=np.maximum(trait(r-2.72,.04),trait(r-3.02,.05));li=np.maximum(li,trait(r-.95,.05))
            c[k]=col*(1+(bruit(dx[k]*2,dy[k]*2,3)-.5)*.16)[:,None];l[k]=li*.8
        return c,l

    def planches(u,v,P,q,s,c,pas=None,force=1.):
        quai=(np.abs(P[:,2])<.06)&(P[:,0]<-116.9)
        pas=np.where(quai,.92,.46)
        i,d=bandes(v+.03*np.sin(u*1.3),pas);h=hacher(i,(q*97).astype(int),4)
        j,e=bandes(u+h*7,5.2);h2=hacher(i,j,6)
        t=1+(h2-.5)*.24+(bruit(u*.55,v*5,5,2)-.5)*.26+(bruit(u*.12,v*.12,15)-.5)*.2*quai
        c=c*t[:,None];g=np.where(quai,.55,1.)
        c=np.where(quai[:,None],c*.80+teinte('#A39A8C')*.22*g[:,None],c)
        fort=.4+.95*bruit(u*.35+i*3.1,i*1.7,7)
        l=trait(pas/2-np.abs(d),np.where(quai,.045,.035)*fort)*np.clip(fort,.15,1.)*np.where(quai,.62,.5)
        l=np.maximum(l,trait(2.6-np.abs(e),.05)*.7*quai)
        vein=(bruit(u*.5,v*9+i*3,12)>.74)*.16*quai
        return c,np.maximum(l,vein)*force

    def macon(u,v,P,q,s,c,hr=.62,lo=1.15):
        c0=c;c,l=dalles(u,v,c,hr,lo,(3),.035,('#FFFFFF','#EDEDED','#DDDDDD','#F6F2EA'))
        return c0*c,l*.55

    def rayure(u,v,P,q,s,c):
        i=np.floor(u);k=(i%2)==0;c=np.where(k[:,None],c,ivoire)
        c=c*(1+(bruit(u*1.2,v*.7,3)-.5)*.2)[:,None];return c,trait(.5-np.abs(u-i-.5),.045)*.45

    def crepi(u,v,P,q,s,c):
        c=c*(1+(bruit(u*.7,v*.9,3,2)-.5)*.28)[:,None];return c,0*u

    def colombage(u,v,P,q,s,c):
        c,_=crepi(u,v,P,q,s,c);d=np.abs(((u/1.25)%1)-.5)*1.25;b=(d<.13)|(np.abs(v-.2)<.18)|(np.abs(v-1.9)<.13)
        c[b]=teinte('#5A4032');return c,np.maximum(trait(d-.13,.04),trait(np.abs(v-1.9)-.13,.04))*.6

    def fenetre(u,v,P,q,s,c):
        g=lisse(-.2,1.6,v);c=np.stack([.99+0*g,.80-.16*g,.46-.2*g],1)*(1+(bruit(u*2,v*2,3)-.5)*.2)[:,None]
        d=np.minimum(np.abs(((u/.5)%1)-.5),1)*.5;e=np.abs(((v/.6)%1)-.5)*.6
        return c,np.maximum(trait(d,.045),trait(e,.045))*.9

    def banniere(u,v,P,q,s,c):
        c=c*(1+(bruit(u*1.5,v*.8,3)-.5)*.24)[:,None];k=s>.5
        if k.any():
            r=np.hypot(u-.72,v-1.55);a=np.arctan2(v-1.55,u-.72);z=np.abs(((a/(2*math.pi)*10)%1)-.5)*2
            m2=k&(((r<.34+.26*z)&(r>.0))|(u<.12)|(u>1.33));c[m2]=teinte('#E2B254')
        return c,0*u

    def voile(u,v,P,q,s,c):
        i=np.floor(v);c=c*(1+(hacher(i,(q*9).astype(int),2)-.5)*.10+(bruit(u*.7,v*.8,3,2)-.5)*.2)[:,None]
        d=((u/1.35)%1-.5)*1.35;return c,trait(d,.03)*.3*(bruit(u*2,v*2,5)>.35)

    def herbe(u,v,P,q,s,c):
        x,y=P[:,0],P[:,1]
        n=bruit(x*.16,y*.16,3,2);n2=bruit(x*.9,y*1.3,4,2);A,B,D=teinte('#93A95A'),teinte('#76924E'),teinte('#587A48')
        t=np.clip(n*1.5-.25+(n2-.5)*.75,0,1)[:,None]
        c=np.where(t>.5,B+(A-B)*(t-.5)*2,D+(B-D)*t*2)
        # touffes à l'encre : petits traits en v
        i,d=bandes(x+hacher(np.floor(y/1.3),1,2)*1.6,1.6);j,e=bandes(y,1.3);h=hacher(i,j,3)
        a=np.abs(d+(h-.5)*.6);l=trait(a-(e+.3)*.42,.045)*((e+.3)>0)*((e+.3)<.5)*(h>.62)*.6
        a,b=np.floor(x/.55),np.floor(y/.55);f=hacher(a,b,8)
        fl=(f>.968)&(n2>.42)&(np.hypot(x/.55-a-.5,y/.55-b-.5)<.36)
        c[fl]=np.where(hacher(a,b,9)[fl][:,None]>.5,teinte('#F1E6C2'),teinte('#E8B7C4'))
        # allées de pierre du flanc et parvis de la Halle
        for pts,la in CHEMINS:
            ds=distance_segments(x,y,pts)+(bruit(x*.6,y*.6,6)-.5)*1.3
            k=ds<la
            if k.any():a1,b1=dalles(x[k],y[k],c[k],1.25,1.6,50);c[k]=a1;l[k]=b1
            b=np.abs(ds-la)<.08;l[b]=.7;b=(ds>=la)&(ds<la+.35);c[b]=c[b]*.74
        d=np.minimum(np.minimum(x+121.5,-96.6-x),np.minimum(y+11.6,17.2-y))+(bruit(x*.55,y*.55,7,2)-.5)*1.5
        k=d>0
        if k.any():a1,b1=dalles(x[k],y[k],c[k]);c[k]=a1;l[k]=b1
        b=np.abs(d)<.09;l[b]=.75;b=(d<0)&(d>-.4);c[b]*=.74
        return c,l

    def roche(u,v,P,q,s,c):
        c=c*(.84+.34*q+(bruit(P[:,0]*.9+P[:,2],P[:,1]*.9,3,2)-.5)*.3)[:,None]
        a=lisse(.52,.7,bruit(P[:,0]*.6,P[:,1]*.6,6,2))*(P[:,2]>EAU+1.2);c=c*(1-a[:,None]*.6)+teinte('#7C9152')*a[:,None]*.6
        h=lisse(EAU+.65,EAU+.1,P[:,2])[:,None];c=c*(1-h*.45)
        return c,(bruit(P[:,0]*3+P[:,2]*2,P[:,1]*.8+P[:,2]*3,9)>.8)*.35

    def tronc(u,v,P,q,s,c):
        c=c*(1+(bruit(u*4,v*1.,3)-.5)*.5)[:,None];return c,(bruit(u*6,v*1.2,4)>.7)*.4

    def feuille(u,v,P,q,s,c):
        return c*(1+(bruit(P[:,0]*.9,P[:,1]*.9+P[:,2],3)-.5)*.22)[:,None],0*u

    def lanterne_(u,v,P,q,s,c):return np.repeat(teinte('#FFD27A')[None],len(u),0),trait(((u/.6)%1-.5)*.6,.04)*.5

    sur('tuile',tuile);sur('dalle',promenade);sur('planche',planches);sur('coque',lambda *a:planches(*a,force=1.))
    sur('bois',lambda *a:planches(*a,force=.6));sur('boissombre',lambda *a:(a[5]*(1+(bruit(a[0]*1.5,a[1]*4,3)-.5)*.25)[:,None],0*a[0]))
    sur('pierre',macon);sur('muret',lambda *a:(macon(*a)[0],macon(*a)[1]*.6));sur('rayure',rayure);sur('crepi',crepi);sur('colombage',colombage)
    sur('fenetre',fenetre);sur('banniere',banniere);sur('voile',voile);sur('herbe',herbe);sur('roche',roche);sur('tronc',tronc);sur('feuille',feuille)
    sur('lanterne',lanterne_)
    sur('rive',lambda u,v,P,q,s,c:(c*(1+.25*np.cos(u/.66*2*math.pi))[:,None],trait(((u/.66)%1-.5)*.66,.05)*.8))
    sur('corde',lambda u,v,P,q,s,c:(c,trait(((v/.3+u*.3)%1-.5)*.3,.04)*.5))
    sur('osier',lambda u,v,P,q,s,c:(c,trait(((u/.25)%1-.5)*.25,.03)*.4))
    return C,T


def encrer(oid,mat,prof,N,fin,f,bg):
    """Contours : silhouettes épaisses, limites d'objets moyennes, arêtes fines. Largeur portée par un bruit lent."""
    H,W=oid.shape
    S=np.zeros((H,W),np.float32);O=S.copy();A=S.copy()
    eau=mat==M['eau'];menu=np.isin(mat,[M['fleur'],M['terre'],M['osier']]);fe=mat==M['feuille']
    for ax in (0,1):
        a=(slice(None,-1),slice(None)) if ax==0 else (slice(None),slice(None,-1))
        b=(slice(1,None),slice(None)) if ax==0 else (slice(None),slice(1,None))
        dp=np.abs(prof[a]-prof[b]);do=(oid[a]!=oid[b])&~((mat[a]==M['herbe'])&(mat[b]==M['herbe'])&(dp<1.))
        petit=(menu[a]|menu[b]);fo=fe[a]&fe[b]
        s=np.where(do,lisse(1.0,4.,dp),0)*np.where(petit,.2,1.)*np.where(fo,.3,1.)
        o=do*np.where(petit,.2,np.where(fo,.42,.9))
        n=(~do)&((N[a]*N[b]).sum(2)<.72)&~fe[a]&~eau[a]
        n|=(~do)&(fin[a]!=fin[b])
        for dest,src in ((S,s),(O,o),(A,n*np.where(fo,.55,.8))):
            dest[a]=np.maximum(dest[a],src);dest[b]=np.maximum(dest[b],src)
    encre=np.zeros((H,W),np.float32)
    for E,sg,g,fo in ((S,.80,1.,1.),(O,.46,2.,.9),(A,.32,3.,.5)):
        s=sg*f;G=flou(E,s)*(s*math.sqrt(2*math.pi)/2)
        t=.62-.42*bg(26,int(g)*7)
        encre=np.maximum(encre,lisse(t-.13,t+.16,G)*fo)
    return encre,np.clip(flou(np.maximum(S,O*.7),3.4*f)*9*f**.5*.8,0,1)


def peindre(dossier,vue,sur):
    brut=lire_exr(dossier/'couches.exr',('Position','nor','uvm','ident','Diffuse Color'))
    pos,nor,uvm,ide=(couche(brut,n) for n in ('Position','nor','uvm','ident'))
    base=vers_srgb(couche(brut,'Diffuse Color'));del brut
    H,W=pos.shape[:2];f=W/UTILE[0]
    Y,X=np.repeat(np.arange(H,dtype=np.float32)[:,None],W,1),np.repeat(np.arange(W,dtype=np.float32)[None],H,0)
    def bg(taille,g,oct_=2):return bruit(X/(taille*f),Y/(taille*f),g,oct_)
    # tremblé de la main : tout le dessin suit un léger déplacement
    dx=(bg(9,101)-.5)*2.1*f+(bg(60,103)-.5)*2.*f;dy=(bg(9,102)-.5)*2.1*f+(bg(60,104)-.5)*2.*f
    ix=np.clip(np.rint(X+dx),0,W-1).astype(np.int32);iy=np.clip(np.rint(Y+dy),0,H-1).astype(np.int32)
    del dx,dy
    pos=pos[iy,ix];nor=nor[iy,ix];uvm=uvm[iy,ix];ide=ide[iy,ix];base=base[iy,ix]
    mat=np.rint(uvm[...,2]).astype(np.int16);oid=np.rint(ide[...,0]).astype(np.int32);fin=np.rint(ide[...,2]).astype(np.int16)
    prof=pos@vue.b.astype(np.float32);pos[...,1]/=vue.sy;eau=mat==M['eau'];fin[mat==M['rayure']]=0
    encre,bord=encrer(oid,mat,prof,nor,fin,f,bg);vol=mat==M['feuille'];nor=nor[vol];del oid,fin,prof
    coul,trait=textures(mat,uvm[...,0],uvm[...,1],pos,ide[...,1],ide[...,2],base)
    alt=pos[...,2].copy();del base,uvm,ide,pos
    # lumière débruitée, séparée de la couleur, puis simplifiée en touches
    lum=lire_exr(dossier/'lumiere.exr',('Combined','Diffuse Color','Glossy Direct','Glossy Indirect','uvm'))
    C=couche(lum,'Combined');D=np.maximum(couche(lum,'Diffuse Color'),.004)
    G=couche(lum,'Glossy Direct')+couche(lum,'Glossy Indirect');e1=np.rint(couche(lum,'uvm')[...,2])==M['eau']
    L=np.where(e1[...,None],np.clip(C-G*.5,0,None),C)/D;del C,D,lum
    r=max(2,int(round(1.5*W/sur/UTILE[0])))
    L=kuwahara(np.clip(L,0,4.),r);L=agrandir(L,H,W)[iy,ix]
    val=np.clip(L.mean(2),0,None);chaud=np.clip(L/np.maximum(val,1e-3)[...,None],.5,1.7);del L
    t=lisse(.02,1.12,val**.8)
    paliers=np.floor(t*4+(bg(7,210)-.5)*.55)/4;t=np.clip(t*.62+np.clip(paliers+.12,0,1)*.38,0,1)[...,None]
    ombre,clair=np.array([.45,.465,.56],np.float32),np.array([1.24,1.175,1.06],np.float32)
    ton=ombre+(clair-ombre)*t
    feu=np.clip((chaud[...,0]-chaud[...,2]-.42)*1.2,0,1)*np.clip(val*1.6,0,1)      # nappes chaudes des lanternes
    ton[vol]*=(.80+.30*np.clip(nor@np.array([-.55,-.35,.76],np.float32),-.4,1))[:,None]
    vo=mat==M['voile'];ton[vo]=ton[vo]*.5+np.array([.58,.55,.50],np.float32)   # la toile laisse passer le jour
    fl=mat==M['fleur'];ton[fl]=ton[fl]*.6+np.array([.52,.50,.47],np.float32)
    ton=ton+feu[...,None]*np.array([.42,.20,.02],np.float32)
    img=coul*ton;del ton,chaud,val,paliers
    lampe=np.isin(mat,[M['lanterne'],M['fenetre']])
    img[lampe]=coul[lampe]*np.array([1.04,.98,.9],np.float32);del coul
    # reprises de pinceau et pigment accumulé près des contours
    img*=(1+(bg(5,220)-.5)*.10+(bruit((X*.8+Y*.6)/(3*f),(Y*.8-X*.6)/(22*f),221)-.5)*.10)[...,None]
    img*=(1-.20*bord*~eau)[...,None]
    img*=1+(bg(38,222)-.5)[...,None]*np.array([.16,.05,-.10],np.float32)
    if eau.any():img=onde(img,eau,mat,alt,t[...,0],feu,agrandir(np.stack([flou(q,W/sur/UTILE[0]*2.) for q in np.moveaxis(kuwahara(np.clip(G,0,2),r+1),2,0)],2),H,W)[iy,ix],X,Y,f,bg)
    # encre : brune, plus claire sur les feuillages, jamais noire
    teinte_encre=np.array([.105,.075,.066],np.float32)
    ve=np.isin(mat,[M['feuille'],M['fleur'],M['herbe']])
    ce=np.where(ve[...,None],img*.30+teinte_encre*.45,img*.10+teinte_encre*.85)
    k=np.clip(trait*np.where(ve,.7,.74),0,1)[...,None];img=img*(1-k)+(img*.36+teinte_encre*.35)*k
    encre=encre*(.86+.14*bg(6,230))
    img=img*(1-encre[...,None]*.93)+ce*encre[...,None]*.93
    # halos des lanternes
    h=np.zeros((H,W),np.float32);h2=h.copy()
    for q in json.loads((dossier/'vue.json').read_text())['lumieres']:
        u,v=vue.pixel(q);u*=W/vue.l;v*=W/vue.l;R=int(30*f);a,b=int(round(u)),int(round(v))
        x0,x1,y0,y1=max(0,a-R),min(W,a+R),max(0,b-R),min(H,b+R)
        if x1<=x0 or y1<=y0:continue
        d=np.hypot(X[y0:y1,x0:x1]-u,Y[y0:y1,x0:x1]-v)/f
        # seules les lanternes visibles rayonnent
        vis=lampe[max(0,b-int(3*f)):b+int(5*f)+1,max(0,a-int(4*f)):a+int(4*f)+1].mean() if 0<=a<W and 0<=b<H else 0
        if vis<.07:continue
        h[y0:y1,x0:x1]+=np.exp(-(d/10.)**2)*.5;h2[y0:y1,x0:x1]+=np.exp(-(d/3.6)**2)*.8
    h=np.clip(h,0,.62);h2=np.clip(h2,0,.9)
    img=1-(1-np.clip(img,0,1))*(1-h[...,None]*np.array([.80,.42,.10],np.float32)*.62)*(1-h2[...,None]*np.array([.9,.62,.22],np.float32)*.6)
    # papier et accord final
    grain=(np.random.default_rng(4).random((H//2+1,W//2+1)).astype(np.float32)-.5)
    grain=agrandir(flou(grain,.7*max(1,f/2)*.6),H,W);grain=grain/max(1e-6,grain.std())
    img*=(1+.018*grain+(bg(2.4,240)-.5)*.05)[...,None]
    g=img.mean(2,keepdims=True);img=g+(img-g)*.86
    img=img*.955+np.array([.96,.86,.66],np.float32)*.045      # unité du parchemin
    vx,vy=np.abs(X/W*2-1),np.abs(Y/H*2-1);vg=lisse(.72,1.28,(vx**5+vy**5)**.2)
    img=img*(1-.18*vg[...,None])
    img=img*np.array([1.02,1.,.965],np.float32)+np.array([.014,.010,.006],np.float32)
    return np.clip(img,0,1)


def onde(img,eau,mat,alt,t,feu,reflet,X,Y,f,bg):
    """Eau peinte : profondeur, reflets, rides au pinceau et écume contre ce qui touche l'eau."""
    H,W=eau.shape
    proche=np.clip(flou((~eau).astype(np.float32),26*f)*1.6,0,1)
    touche=((~eau)&(alt<EAU+.95)&(alt>EAU-1.2)).astype(np.float32)
    pres=np.clip(flou(touche,9*f)*3,0,1)
    A,B,D=teinte('#1A394A'),teinte('#2D6070'),teinte('#549492')
    # larges touches horizontales
    n=bruit(X/(120*f)+bg(60,301)*.8,Y/(34*f),302,2);n2=bruit(X/(26*f)+bg(20,303),Y/(5.5*f),304,2)
    q=np.clip(.14+proche*.46+(n-.5)*1.1+(n2-.5)*.32,0,1)[...,None]
    c=A+(B-A)*q;c=c+(D-c)*(pres*(.30+.35*n))[...,None]
    c=c*(.52+.56*t[...,None])
    # reflets : ce que la surface renvoie, hors ciel, cassé par les rides
    ciel=np.array([.62,.74,1.],np.float32)*.72
    ph=Y/(2.7*f)+bg(46,360)*11
    ond=np.rint(np.sin(ph)*2.3*f*(.4+bg(30,361))).astype(np.int32)
    reflet=reflet[Y.astype(np.int32),np.clip(X.astype(np.int32)+ond,0,W-1)]
    ec=np.clip(np.abs(reflet-ciel).sum(2)*1.5,0,1)*(.62+.38*lisse(-.5,.7,np.sin(ph*.5+bg(60,362)*8)+(bg(24,363)-.5)))
    r=vers_srgb(np.clip(reflet*.62,0,1))*np.array([.72,.88,.95],np.float32)
    c=c+(r-c)*(ec*.42)[...,None]
    # rides claires et sombres
    calme=bruit(X/(170*f),Y/(80*f),312,2)
    y=Y/f+ (bg(38,310)-.5)*26+(bg(11,311)-.5)*5
    for pas,l,g,co,fo,seuil in ((17.,.6,320,'#93C6C2',.46,.63),(9.5,.42,330,'#5C9DA3',.40,.67),(12.5,.75,340,'#0B2A3B',.50,.60)):
        i=np.floor(y/pas);d=np.abs(y/pas-i-.5)*pas
        m=bruit(X/(30*f)+hacher(i,0,g)*50,i*1.0,g+1);m=lisse(seuil-pres*.12,seuil+.12-pres*.12,m)*np.clip(lisse(.38,.62,calme)+pres,.10,1)
        k=(1-lisse(l*.5,l*1.6,d/np.maximum(.35,m)))*m*fo
        c=c+(teinte(co)-c)*k[...,None]
    # écume brisée le long des coques, pilotis et rochers
    e=flou(touche,1.7*f);e2=flou(touche,4.6*f);br=bg(7,350)
    k=np.maximum(lisse(.10,.2,e)*(1-lisse(.62,.8,e))*lisse(.32,.5,br),lisse(.10,.135,e2)*(1-lisse(.16,.20,e2))*lisse(.5,.62,bg(12,351))*.7)
    c=c+(teinte('#CFE6DF')-c)*(k*.72*(.45+.55*t))[...,None]
    c=c+feu[...,None]*np.array([.30,.15,.02],np.float32)*(.4+n2[...,None])
    return np.where(eau[...,None],c,img)


# ------------------------------------------------------------------ livraison

LIEUX=[   # nom, objet du niveau (ou position), licence éventuelle
    ('Maison Brume','MaisonBrume_Entree'),('Maison Braise','MaisonBraise_Entree'),('Maison Sauge','MaisonSauge_Entree'),
    ('Banque des Marées','BanqueDesMarees'),('Place de la banque',(-139.1,3.75)),('Halle d’Oréa',(-108.7,-8.2)),
    ('Maison du phare','Vigie_MaisonDuPhare0'),('Échoppe de l’herboriste','Boutique_Herboriste'),('Échoppe du boulanger','Boutique_Boulanger'),
    ('Salines, premier étal','Vigie_Salines0'),('Salines, deuxième étal','Vigie_Salines1'),('Salines, troisième étal','Vigie_Salines2'),('Salines, quatrième étal','Vigie_Salines3'),
    ('Passage des érables',(-156.,2.2)),('Puits du jardin','JardinRive_Margelle'),('Établi des marées','Vitrine_Oréa'),
    ('Borne du port','BorneDuPort'),('Borne des ateliers','BorneDesAteliers')]
TEMOINS=['Vigie_MaisonDuPhare0','Vigie_Salines0','Vigie_Salines1','Vigie_Salines2','Vigie_Salines3','Boutique_Herboriste','Boutique_Boulanger',
         'BorneDuPort','Pavois0','Pavois1','Pavois2','Pavois3','Voiture_0','Voiture_1','Vitrine_Oréa','Passage_Arc0','Passage_Arc3','Marchandise_2_0','Marchandise_4_0']


def verifier(dossier,vue,sur,A):
    """Mesure, sur le rendu, l'écart entre l'affine et la place réelle de chaque objet témoin (pixels de la partie utile)."""
    e=lire_exr(dossier/'couches.exr',('Position','ident'));P=couche(e,'Position');P[...,1]/=vue.sy;o=np.rint(couche(e,'ident')[...,0]);reg=json.loads((dossier/'vue.json').read_text())['registre']
    q=vue.affine();f=UTILE[0]/vue.l;out=[]
    for n in TEMOINS:
        if n not in reg:continue
        k=(o>reg[n][0])&(o<=reg[n][1])
        if k.sum()<30:continue
        Y,X=np.nonzero(k);p=P[k];u=(X+.5)/sur;v=(Y+.5)/sur
        # chaque point visible de l'objet, ramené au sol par l'affine et la hauteur
        ru=q['a']*p[:,0]+q['b']*p[:,1]+q['c'];rv=q['d']*p[:,0]+q['e']*p[:,1]+q['f']-vue.k*vue.h[2]*p[:,2]
        c=A[n]['centre'];x=(p[:,0].min()+p[:,0].max())/2
        out.append(dict(objet=n,x=c[0],y=c[1],u=round(float((q['a']*c[0]+q['b']*c[1]+q['c'])*f),1),v=round(float((q['d']*c[0]+q['e']*c[1]+q['f'])*f),1),
                        ecart_max_px=round(float(np.hypot(ru-u,rv-v).max()*f),3),ecart_centre_m=round(float(abs(x-c[0])),2)))
    return out


def livrer(image,vue,dossier,sur,acteurs,sortie,suffixe,kit):
    A={a['nom']:a for a in acteurs}
    if image is not None:
        maitre=Image.fromarray((image*255+.5).astype(np.uint8)).resize(MAITRE,Image.LANCZOS)
        maitre.save(sortie/f'Carte_orea_quay{suffixe}_master.png')
        sys.path.insert(0,str(kit))
        from composer import dilater
        t=np.zeros((1024,1024,4),np.float32);t[:,:UTILE[0],:3]=np.asarray(maitre.resize(UTILE,Image.LANCZOS),np.float32)/255;t[:,:UTILE[0],3]=1
        t=dilater(t);t[:,UTILE[0]:,3]=0
        Image.fromarray((np.clip(t,0,1)*255+.5).astype(np.uint8),'RGBA').save(sortie/f'T_UI_Carte_orea_quay{suffixe}.png')
    v=Vue(UTILE[0],vue.reglage);q=v.affine();arr=lambda d,n=6:{k:round(float(x),n)+0. for k,x in d.items()}
    det=q['a']*q['e']-q['b']*q['d']
    inv=dict(a=q['e']/det,b=-q['b']/det,c=(q['b']*q['f']-q['e']*q['c'])/det,d=-q['d']/det,e=q['a']/det,f=(q['d']*q['c']-q['a']*q['f'])/det)
    nord=np.array([q['b'],q['e']]);est=np.array([q['a'],q['d']])
    def lieu(n,o):
        x,y=o if isinstance(o,tuple) else (A[o]['position'][:2] if not o.endswith('_Entree') else A[o]['centre'][:2])
        if isinstance(o,str) and o.startswith(('Boutique','Vigie_Salines')):x,y=A[o]['centre'][:2]
        u,w=v.pixel((x,y,0));return dict(nom=n,objet=o if isinstance(o,str) else None,x=round(x,2),y=round(y,2),u=round(float(u),1),v=round(float(w),1),visible=bool(0<=u<UTILE[0] and 0<=w<UTILE[1]))
    d=dict(image=f'T_UI_Carte_orea_quay{suffixe}.png',taille=[1024,1024],partie_utile=dict(x=0,y=0,largeur=UTILE[0],hauteur=UTILE[1]),
        master=dict(image=f'Carte_orea_quay{suffixe}_master.png',taille=list(MAITRE),facteur=2),
        repere='x et y en mètres du jeu, x vers l’est, y vers le nord (y Unreal inversé, 1 m = 100 unités) ; u vers la droite et v vers le bas, en pixels de la partie utile, origine en haut à gauche',
        metres_vers_pixels=dict(formule='u = a·x + b·y + c ; v = d·x + e·y + f',**arr(q)),
        unreal_vers_pixels=dict(formule='u = a·X + b·Y + c ; v = d·X + e·Y + f, X et Y Unreal en centimètres',**arr(dict(a=q['a']/100,b=-q['b']/100,c=q['c'],d=q['d']/100,e=-q['e']/100,f=q['f']),8)),
        pixels_vers_metres=dict(formule='x = a·u + b·v + c ; y = d·u + e·v + f',**arr(inv,8)),
        hauteur=dict(pixels_par_metre=round(float(v.k*v.h[2]),4),note='un point situé z mètres au-dessus du quai se dessine z × cette valeur plus haut'),
        nord=dict(vecteur=[round(float(x),4) for x in nord/np.linalg.norm(nord)],degres_sens_horaire_depuis_le_haut=round(math.degrees(math.atan2(nord[0],-nord[1]))+0.,2),pixels_par_metre=round(float(np.linalg.norm(nord)),4)),
        est=dict(vecteur=[round(float(x),4) for x in est/np.linalg.norm(est)],pixels_par_metre=round(float(np.linalg.norm(est)),4)),
        cinquante_metres_selon_x_px=round(float(np.linalg.norm(est)*50),2),
        vue={k:vue.reglage[k] for k in ('azimut','plongee','etire','centre','metres')},
        lieux=[lieu(n,o) for n,o in LIEUX],
        note_verification='ecart_max_px : plus grand écart, sur les points visibles de l’objet, entre le rendu et la formule. ecart_centre_m : écart entre le milieu visible du dessin et le centre de l’objet dans le niveau, gonflé quand un arbre en cache une partie. Le tremblé de la main ajoute environ 1 pixel.',
        verification=verifier(dossier,vue,sur,A))
    (sortie/f'T_UI_Carte_orea_quay{suffixe}.json').write_text(json.dumps(d,ensure_ascii=False,indent=1))
    return d


def plan(o,acteurs,travail,sortie):
    """Vue carrée de la mini-carte : 1024 points pour 102,4 m, soit 10 pixels par mètre, centre (-143 ; 0), nord en haut."""
    global UTILE
    UTILE=(1024,1024);vue=Vue(int(round(1536*o.echelle/4))*4,VUES['plan'])
    if 'rendre' in o.etapes:rendre(acteurs,vue,o.sur,o.echantillons,o.threads,travail)
    if 'peindre' in o.etapes:
        im=Image.fromarray((np.clip(peindre(travail,vue,o.sur),0,1)*255+.5).astype(np.uint8))
        im.resize(UTILE,Image.LANCZOS).save(sortie/'T_UI_Plan_orea_quay.png')
    print(json.dumps({k:round(float(x),4) for k,x in Vue(UTILE[0],VUES['plan']).affine().items()}))


def principal():
    a=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument('--positions',required=True);a.add_argument('--travail',required=True);a.add_argument('--sortie',required=True)
    a.add_argument('--kit',default=os.environ.get('AELYRA_KIT','.'),help='dossier kit/sources de l’interface')
    a.add_argument('--vue',choices=sorted(VUES),default='nord');a.add_argument('--etapes',default='rendre,peindre')
    a.add_argument('--echelle',type=float,default=1.,help='fraction de l’original (1896 px de large)')
    a.add_argument('--echantillons',type=int,default=96);a.add_argument('--threads',type=int,default=2);a.add_argument('--sur',type=int,default=2)
    o=a.parse_args()
    travail=Path(o.travail)/o.vue;travail.mkdir(parents=True,exist_ok=True);sortie=Path(o.sortie);sortie.mkdir(parents=True,exist_ok=True)
    acteurs=json.loads(Path(o.positions).read_text(encoding='utf-8'))['acteurs']
    if o.vue=='plan':return plan(o,acteurs,travail,sortie)
    vue=Vue(int(round(MAITRE[0]*o.echelle/4))*4,VUES[o.vue])
    if 'rendre' in o.etapes:
        if o.etapes!='rendre':   # rendu dans un processus à part : la mémoire de Blender est rendue avant la peinture
            import subprocess
            subprocess.run([sys.executable,*sys.argv,'--etapes','rendre'],check=True)
        else:rendre(acteurs,vue,o.sur,o.echantillons,o.threads,travail)
    if 'peindre' in o.etapes or 'mesurer' in o.etapes:
        d=livrer(peindre(travail,vue,o.sur) if 'peindre' in o.etapes else None,vue,travail,o.sur,acteurs,sortie,'' if o.vue=='nord' else '_'+o.vue,Path(o.kit))
        print(json.dumps(d['metres_vers_pixels'],ensure_ascii=False),'écart maximal',max(q['ecart_max_px'] for q in d['verification']),'px sur',len(d['verification']),'objets')


if __name__=='__main__':
    principal()
