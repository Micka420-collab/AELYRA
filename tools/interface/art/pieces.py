# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • les pièces d'interface plates : boutons, cadres, onglets, liserés, icônes d'or.

À quoi il sert : déclare ses propres planches, au même format que `planches.py` du kit, et les
fabrique avec le moteur du kit (`composer.fabriquer`, matières de `orfevre.Atelier`). Les encres,
halos et laques lisses sont peints ici en numpy et passent par la même chaîne de composition.

    AELYRA_KIT=<dossier du kit> python pieces.py --sortie DOSSIER [--seules Choix,BoutonJade]
    python pieces.py --kit <dossier du kit> --sortie DOSSIER --echelle .5 --qualite 32   # essai
    python pieces.py --kit … --sortie DOSSIER --recomposer                # sans relancer Blender
    python pieces.py --kit … --sortie DOSSIER --livrer DESTINATION        # copie et manifeste

Dépendances de fabrication seulement : bpy 5.x, numpy, Pillow. Repère : 1 unité = 1 point de la
maquette de 1536 × 864, y vers le bas ; chaque pièce a son origine en haut à gauche de son cadre.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import json
import math
import os
import shutil
import sys
import types
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

_a=argparse.ArgumentParser(add_help=False)
_a.add_argument('--kit',default=os.environ.get('AELYRA_KIT',''))
KIT=Path(_a.parse_known_args()[0].kit or '.')
if not (KIT/'sources'/'composer.py').exists():
    sys.exit('Kit introuvable : donner --kit ou la variable AELYRA_KIT (dossier qui contient sources/).')
sys.path.insert(0,str(KIT/'sources'))
import composer  # noqa: E402
from traces import arrondi,cercle,chemin,miroir,pinceau,repartir  # noqa: E402

PIECES={}


def planche(nom,cadre,sortie,fonds=(),trous=(),ombre=.6,lueurs=(),tranches=None,texte=None,visible=None,
            apres=(),peinte=False,brut=None,marge=2.,transpose=None):
    """Même contrat que `planches.planche`, avec en plus :

    tranches  marges de découpe [gauche, haut, droite, bas], en fraction de l'image
    texte     rectangle libre pour le texte, en points ; visible : contour réel hors ombre et halo
    apres     retouches appliquées à l'image composée (halo, étalonnage)
    peinte    pièce sans orfèvrerie : Blender n'est pas lancé
    brut      nom de la pièce dont on reprend l'orfèvrerie (états d'un même bouton)
    marge     largeur, en points, du fondu qui mène l'alpha à zéro au bord de l'image
    transpose nom de la pièce horizontale dont celle-ci est la version verticale
    """
    def poser(f):
        PIECES[nom]=dict(nom=nom,cadre=cadre,sortie=sortie,fonds=fonds,trous=trous,ombre=ombre,lueurs=lueurs,
                         dessin=f,tranches=tranches,texte=texte,visible=visible,apres=apres,peinte=peinte,
                         brut=brut,marge=marge,transpose=transpose)
        return f
    return poser


# ================================================================ Peinture
class Toile:
    """Une couche RGBA flottante que l'on peint en points de maquette."""
    tranches=None  # celles de la pièce en cours : le grain s'éteint dans la zone étirée
    def __init__(self,couche,cadre,taille,graine=1,or_=None):
        self.c,self.cadre,self.t,self.g,self.or_=couche,cadre,taille,graine,or_
        self.e=taille[0]/cadre[2]
        self.x=((np.arange(taille[0])+.5)/self.e+cadre[0])[None,:].astype(np.float32)
        self.y=((np.arange(taille[1])+.5)/self.e+cadre[1])[:,None].astype(np.float32)

    def masque(self,contour):return composer.masque(contour,self.cadre,self.t)
    def trait(self,lignes,ep):return composer.filets(lignes,self.cadre,self.t,ep)
    def flou(self,champ,rayon):return composer.flou(champ,max(.05,rayon*self.e))
    def bruit(self,echelle,k=0):
        """Fumée sans trame visible : bruit blanc lissé, centré sur .5."""
        h,w=self.t[1],self.t[0]
        q=max(1,int(echelle*self.e/6))
        b=np.random.default_rng(self.g*31+k).random((h//q+8,w//q+8),np.float32)-.5
        b=composer.flou(b,echelle*self.e/q/2.2)[2:-2,2:-2]
        b=np.asarray(Image.fromarray(b/max(1e-6,float(np.abs(b).max()))).resize((w,h),Image.BICUBIC))
        return np.clip(.5+b*.62,0,1)

    def calme(self):
        """1 dans les tranches fixes, 0 dans la zone étirée, avec un long fondu."""
        if not self.tranches:return 1.
        g,h,d,b=self.tranches;x0,y0,l,ht=self.cadre
        k=1-lisse(self.x,x0+g*l*.25,x0+g*l*.92)*(1-lisse(self.x,x0+(1-d*.92)*l,x0+(1-d*.25)*l))
        return k

    def pinceaux(self,traits):
        m=np.zeros((self.t[1],self.t[0]),np.float32)
        for points,largeurs in traits:m=np.maximum(m,self.masque(pinceau(points,largeurs,.7)))
        return m

    def poser(self,teinte,alpha):
        c=np.asarray(teinte,np.float32)
        if c.ndim==1:c=np.broadcast_to(c/255,self.c[...,:3].shape)
        composer.poser(self.c,c,np.clip(alpha,0,1))

    def dessous(self,teinte,alpha):
        """Glisse une teinte derrière ce qui est déjà peint."""
        haut=self.c.copy()
        self.c[...]=0
        self.poser(teinte,alpha)
        composer.poser(self.c,haut[...,:3],haut[...,3])

    def eclairer(self,teinte,poids):
        """Ajoute de la lumière sans toucher à la transparence."""
        self.c[...,:3]=composer.eclairer(self.c[...,:3],teinte,poids)


def c3(*v):return np.array(v,np.float32)


def lisse(x,a,b):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


NUIT=dict(haut=(7,20,26),bas=(10,33,40),reflet=(56,122,126))
FINE=dict(haut=(5,15,21),bas=(6,20,27),reflet=(40,84,92))
JADE=dict(haut=(9,58,54),bas=(24,124,98),reflet=(150,248,210))
JADE_VIF=dict(haut=(12,98,82),bas=(34,178,136),reflet=(164,255,220))
CENDRE=dict(haut=(20,29,32),bas=(28,41,44),reflet=(88,106,108))
BRUNE=dict(haut=(33,27,24),bas=(47,38,32),reflet=(140,112,82))


def laque(contour,teintes=NUIT,alpha=.93,grain=.30,chant=.55,profondeur=4.,lustre=0.,foyer=None,decor=None):
    """Laque lisse : dégradé vertical, fumée discrète, lumière au bas du chant, ombre sous le bord.

    Sans houle dessinée, pour que la zone étirée d'une pièce en neuf tranches reste nette.
    """
    def peindre(t):
        m=t.masque(contour)
        ys=np.where(m.max(1)>.5)[0]
        a,b=(ys[0],ys[-1]) if len(ys) else (0,1)
        v=np.clip((np.arange(t.t[1])-a)/max(1,b-a),0,1)[:,None].astype(np.float32)
        haut,bas,reflet=(c3(*teintes[k])/255 for k in ('haut','bas','reflet'))
        fumee=.5+(t.bruit(46)*.65+t.bruit(15,1)*.35-.5)*t.calme()
        couleur=(haut+(bas-haut)*v[...,None])*(1-grain*.5+grain*fumee)[...,None]
        bord=np.clip(1-t.flou(m,profondeur),0,1)*m*2
        # Le bord haut plonge dans l'ombre du métal, le bord bas prend la lumière.
        couleur=couleur*(1-.55*np.clip(bord,0,1)*(1-v))[...,None]
        couleur=couleur+(reflet-couleur)*np.clip(bord*chant*(.12+.88*v**1.6),0,1)[...,None]
        if foyer:
            fx,fy,rx,ry,force=foyer
            lueur=np.exp(-(((t.x-fx)/rx)**2+((t.y-fy)/ry)**2))
            couleur=couleur+(reflet-couleur)*np.clip(lueur*force,0,1)[...,None]
        if lustre:
            eclat=lisse(v,.04,.13)*(1-lisse(v,.16,.52))
            couleur=couleur+(reflet-couleur)*np.clip(eclat*lustre,0,1)[...,None]
        # Tramage : les laques sombres banderaient en 8 bits.
        couleur=couleur+(np.random.default_rng(t.g).random(couleur.shape[:2],np.float32)-.5)[...,None]/255
        t.poser(np.clip(couleur,0,1),m*alpha)
        if decor:decor(t,m)
    return dict(peintre=peindre)


def _brique(couche,fond,cadre,taille,graine):
    if 'peintre' in fond:fond['peintre'](Toile(couche,cadre,taille,graine))
    else:_laquer(couche,fond,cadre,taille,graine)


_laquer=composer.laquer
composer.laquer=_brique


def ecume(crete,creux,n,teinte=(96,190,180),force=.6,largeur=1.5,graine=3):
    """Vague peinte à même la laque : des mèches couchées entre une crête et un creux."""
    def peindre(t,m):
        alea=np.random.default_rng(graine)
        a,b=(repartir(q,max(1.,_longueur(q)/70)) for q in (crete,creux))
        k=min(len(a),len(b))
        a,b=_reechantillonner(a,k),_reechantillonner(b,k)
        f=np.zeros_like(m)
        for i in range(n):
            u=i/max(1,n-1)
            w=u**1.25
            deb,fin=(0,k) if i==0 else (int(alea.uniform(0,.25)*k),int(alea.uniform(.72,1.)*k))
            q=[(p[0]+(r[0]-p[0])*w,p[1]+(r[1]-p[1])*w) for p,r in zip(a,b)][deb:fin]
            if len(q)<4:continue
            e=largeur*(1.5 if i==0 else alea.uniform(.45,1.))
            f=np.maximum(f,t.masque(pinceau(q,((0,.1),(.45,e),(.8,e*.7),(1.,.1)),.8))*(1. if i==0 else alea.uniform(.35,.8)))
        corps=t.masque(a+b[::-1])
        t.eclairer(teinte,t.flou(corps,2.5)*m*.16*force)
        t.eclairer(teinte,(t.flou(f,1.6)*.30+f*.62)*m*force)
    return peindre


def _longueur(q):return sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(q,q[1:]))


def _reechantillonner(q,k):
    q=repartir(q,_longueur(q)/(k*3))
    return [q[int(round(i*(len(q)-1)/(k-1)))] for i in range(k)]


# ================================================================ Retouches
_OR=((0.,(9,4,3)),(.10,(44,20,9)),(.28,(118,68,29)),(.48,(190,128,58)),(.66,(232,180,98)),(.83,(252,222,156)),(1.,(255,249,230)))


def dorer(force=.72,gain=1.,contraste=1.):
    """Étalonne le métal sur une rampe d'or patiné : creux bruns, lumières crème."""
    def f(t):
        rgb=t.c[...,:3]
        l=np.clip((rgb*c3(.30,.56,.14)).sum(-1)*gain,0,1)
        l=np.clip(.46+(l-.46)*contraste,0,1)
        rampe=np.stack([np.interp(l,[p for p,_ in _OR],[c[i]/255 for _,c in _OR]) for i in range(3)],-1)
        # Tout le métal, reflets neutres compris ; jade, eau et nacre tirent vers le vert et sont épargnés.
        chaud=1-lisse((rgb[...,1:].max(-1)-rgb[...,0])/np.maximum(rgb.max(-1),.02),-.03,.09)
        k=(chaud*force*(t.or_ if t.or_ is not None else 1.))[...,None]
        t.c[...,:3]=rgb+(rampe-rgb)*k
    return f


def galber(haut=1.14,bas=.74):
    """Grand dégradé vertical des icônes : les larges aplats gardent du volume."""
    def f(t):
        v=(t.y-t.cadre[1])/t.cadre[3]
        t.c[...,:3]*=(haut+(bas-haut)*lisse(v,.08,.95))[...,None]
    return f


def ternir(gris=.7,sombre=.62):
    """Éteint le métal seul : or désaturé et assombri."""
    def f(t):
        l=(t.c[...,:3]*c3(.30,.56,.14)).sum(-1,keepdims=True)
        terne=(t.c[...,:3]+(l*c3(1.02,1.,.94)-t.c[...,:3])*gris)*sombre
        t.c[...,:3]+=(terne-t.c[...,:3])*t.or_[...,None]
    return f


def cerner(largeur=.9,force=.75,teinte=(8,6,8)):
    """Cerne sombre et net : l'icône reste lisible sur la laque comme sur le parchemin."""
    def f(t):
        a=t.or_ if t.or_ is not None else t.c[...,3]
        t.dessous(teinte,np.clip(t.flou(a,largeur)*2.6,0,1)*force)
    return f


def halo(contour,teinte=(74,240,190),couches=((2.2,.75),(7.,.55)),plein=False,ep=2.):
    """Halo extérieur qui part d'une ligne de lumière (ou de la forme pleine)."""
    def f(t):
        s=t.masque(contour) if plein else t.trait([contour],ep)
        k=np.zeros_like(s)
        for r,p in couches:
            g=t.flou(s,r)
            k=k+g/max(1e-4,float(g.max()))*p
        t.dessous(teinte,np.clip(k,0,1))
    return f


def neon(contour,ep=1.7,teinte=(92,244,200),coeur=(226,255,245),dedans=.5,force=1.):
    """Ligne de lumière : cœur presque blanc, gaine de jade, lueur portée vers l'intérieur."""
    def f(t):
        ligne=t.trait([contour],ep)
        fin=t.trait([contour],ep*.52)
        m=t.masque(contour)
        lueur=t.flou(ligne,3.2);lueur=lueur/max(1e-4,float(lueur.max()))
        t.poser(teinte,np.clip(lueur*dedans*m,0,1)*force)
        t.poser(teinte,np.clip(t.flou(ligne,.28)*1.12,0,1)*force)
        t.poser(coeur,np.clip(t.flou(fin,.18)*1.1,0,1)*force)
    return f


def _uniforme(c,g,d,axe):
    """Rend la zone étirée constante le long de l'axe, avec un raccord fondu dans les tranches."""
    c=np.moveaxis(c,axe,0)
    n=c.shape[0]
    i,j=int(round(g*n)),int(round((1-d)*n))
    if j-i<4:return np.moveaxis(c,0,axe)
    pre=c.copy();pre[...,:3]*=pre[...,3:4]
    if axe==1:
        moyen=pre[i:j].mean(0);debut=fin=moyen
    else:
        k=max(2,(j-i)//6)
        debut,fin=pre[i:i+k].mean(0),pre[j-k:j].mean(0)
    u=np.linspace(0,1,j-i,dtype=np.float32).reshape((-1,)+(1,)*(c.ndim-1))
    pre[i:j]=debut+(fin-debut)*u
    f=max(2,int(min(i,n-j)*.16))
    for q in range(f):
        w=1-(q+1)/(f+1);w=w*w*(3-2*w)
        pre[i-1-q]=pre[i-1-q]*(1-w)+debut*w
        pre[j+q]=pre[j+q]*(1-w)+fin*w
    a=pre[...,3:4]
    pre[...,:3]=np.where(a>1e-4,pre[...,:3]/np.maximum(a,1e-4),c[...,:3])
    return np.moveaxis(pre,0,axe)


def _faux():
    """Remplace Blender pendant une recomposition : l'orfèvrerie déjà rendue est relue telle quelle."""
    rendu=types.SimpleNamespace(filepath='')
    scene=types.SimpleNamespace(render=rendu)
    bpy=types.ModuleType('bpy')
    bpy.ops=types.SimpleNamespace(render=types.SimpleNamespace(render=lambda **k:None))
    orfevre=types.ModuleType('orfevre')
    orfevre.preparer=lambda *a,**k:scene
    orfevre.Atelier=lambda *a,**k:None
    return mock.patch.dict(sys.modules,{'bpy':bpy,'orfevre':orfevre})


def fabriquer(nom,sortie,qualite=96,echelle=1.,recomposer=False,fils=2):
    p=dict(PIECES[nom])
    p['sortie']=tuple(int(round(v*echelle)) for v in p['sortie'])
    p.setdefault('estompe',(3.,3.,3.))  # le kit d'Oréa éteint l'ombre à cette distance du bord : sa propre valeur
    image=Path(sortie)/('T_UI_'+nom+'.png')
    if p['transpose']:
        # La clef vient du haut à gauche : une transposition garde la lumière cohérente.
        im=Image.open(Path(sortie)/('T_UI_'+p['transpose']+'.png')).transpose(Image.TRANSPOSE)
        im.save(image,optimize=True)
        return im
    brut=Path(sortie)/'brut';brut.mkdir(parents=True,exist_ok=True)
    fichier=brut/(nom+'.png')
    sans=recomposer or p['peinte'] or p['brut']
    if p['peinte']:Image.new('RGBA',p['sortie']).save(fichier)
    elif p['brut']:shutil.copyfile(brut/(p['brut']+'.png'),fichier)
    dessin=p['dessin']
    Toile.tranches=p['tranches']
    if sans:
        p['dessin']=lambda a:None
        with _faux():composer.fabriquer(p,sortie,qualite)
    else:
        def dessiner(a):
            s=a.s
            s.render.threads_mode,s.render.threads='FIXED',fils
            s.cycles.use_denoising=True
            s.cycles.denoiser='OPENIMAGEDENOISE'
            s.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
            _matieres(a)
            dessin(a)
        p['dessin']=dessiner
        composer.fabriquer(p,sortie,qualite)
    c=np.asarray(Image.open(image).convert('RGBA'),np.float32)/255
    metal=np.asarray(Image.open(fichier).convert('RGBA'),np.float32)[...,3]/255
    t=Toile(c.copy(),p['cadre'],p['sortie'],7,metal)
    for f in p['apres']:f(t)
    c=t.c
    if p['tranches']:
        g,h,d,b=p['tranches']
        if g+d<.86:c=_uniforme(c,g,d,1)
        if h+b<.86:c=_uniforme(c,h,b,0)
    # Rien ne touche le bord de l'image : pas de coupure nette d'une ombre ou d'un halo.
    if p['marge']:
        w,ht=p['sortie']
        px=np.minimum(np.arange(w),np.arange(w)[::-1])/t.e
        py=np.minimum(np.arange(ht),np.arange(ht)[::-1])/t.e
        c[...,3]*=lisse(px,0,p['marge'])[None,:]*lisse(py,0,p['marge'])[:,None]
    composer.dilater(c)
    im=Image.fromarray((np.clip(c,0,1)*255+.5).astype(np.uint8),'RGBA')
    im.save(image,optimize=True)
    return im


# ================================================================ Orfèvrerie
def _matieres(a):
    """Matières ajoutées à l'atelier du kit : mèches d'eau, métaux de rareté, ors d'icône."""
    from orfevre import matiere,_usure
    def eau(nom,c,rug=.24):
        return matiere(nom,**{'Base Color':(*c,1.),'Roughness':rug,'Coat Weight':.35,'Coat Roughness':.08,'Specular IOR Level':.35,
                              'Subsurface Weight':.25,'Subsurface Radius':(1.,2.6,2.2),'Subsurface Scale':1.2})[0]
    a.onde=[eau('Onde0',(.003,.030,.040)),eau('Onde1',(.006,.085,.090)),eau('Onde2',(.015,.23,.20)),eau('Onde3',(.08,.60,.46))]
    a.or_ombre,p=matiere('OrOmbre',Metallic=1.,Roughness=.38)
    _usure(a.or_ombre,p,(.52,.27,.095),(.10,.036,.012),4.,.2,.05)
    # Pans des étoiles : plus mats, pour que chaque branche garde un côté clair et un côté sombre.
    a.pan_clair,p=matiere('PanClair',Metallic=1.,Roughness=.50)
    _usure(a.pan_clair,p,(1.,.76,.42),(.46,.22,.08),4.,.2,.05)
    a.pan_sombre,p=matiere('PanSombre',Metallic=1.,Roughness=.50)
    _usure(a.pan_sombre,p,(.44,.215,.072),(.12,.045,.014),4.,.2,.05)
    a.jade_vif=eau('JadeVif',(.05,.70,.46),.16)
    a.jade_clair=eau('JadeClair',(.22,.80,.60),.2)
    a.or_icone,p=matiere('OrIcone',Metallic=1.,Roughness=.27)
    _usure(a.or_icone,p,(1.,.64,.28),(.10,.036,.012),3.6,.12,.03,bombe=.95)
    a.or_grave,p=matiere('OrGrave',Metallic=1.,Roughness=.42)
    _usure(a.or_grave,p,(.30,.145,.05),(.03,.012,.006),3.,.2,.05,bombe=.4)
    def metal(nom,clair,sombre,rug=.24):
        m,q=matiere(nom,Metallic=1.,Roughness=rug);_usure(m,q,clair,sombre,4.,.2,.05);return m
    a.metaux=dict(common=metal('Etain',(.62,.66,.68),(.08,.09,.10)),uncommon=metal('Vertdegris',(.20,.80,.30),(.015,.08,.03)),
                  rare=metal('Azur',(.16,.46,1.),(.01,.035,.12)),epic=metal('Amethyste',(.58,.22,1.),(.05,.012,.11)),
                  legendary=metal('Ambre',(1.,.50,.09),(.16,.04,.006)),mythic=metal('Grenat',(1.,.15,.16),(.13,.008,.012)))


def fil(a,d,r,mat=None,z=0.,**k):
    """Fil d'or le long d'un tracé SVG ou d'une ligne de points."""
    k.setdefault('pas',1.1)
    return a.tube(chemin(d) if isinstance(d,str) else d,r,mat,z=z,**k)


def lame(a,bord,arete,autre,haut=2.4,z=0.):
    """Lame à deux pans : du bord éclairé à l'arête, puis de l'arête au bord dans l'ombre."""
    import bpy
    k=48
    p,q,s=(_reechantillonner(chemin(d) if isinstance(d,str) else d,k) for d in (bord,arete,autre))
    h=[haut*math.sin(math.pi*min(1.,max(0.,.04+.92*i/(k-1))))**.6 for i in range(k)]
    for (u,v),m in (((p,q),a.pan_clair),((q,s),a.pan_sombre)):
        haut_u=[h[i] if u is q else 0. for i in range(k)];haut_v=[h[i] if v is q else 0. for i in range(k)]
        pts=[(x,-y,z+c) for (x,y),c in zip(u,haut_u)]+[(x,-y,z+c) for (x,y),c in zip(v,haut_v)]
        faces=[(i,i+1,k+i+1,k+i) for i in range(k-1)]
        me=bpy.data.meshes.new('Lame');me.from_pydata(pts,[],faces);me.update()
        if me.polygons[k//2].normal.z<0:me.flip_normals()
        for f in me.polygons:f.use_smooth=True
        a._objet('Lame',me,m)


def fuseau(r,bout=.12,ventre=.5):return ((0.,bout),(ventre,r),(1.,bout))


def plaque(a,contours,mat=None,z=0.,ep=1.6,biseau=.9,lisse_=2):
    """Pièce pleine à angles vifs, ajourée si plusieurs contours sont donnés (le premier est le bord)."""
    import bpy
    if isinstance(contours,str) or not isinstance(contours[0],(list,str)):contours=[contours]
    c=bpy.data.curves.new('Plaque','CURVE')
    c.dimensions='2D';c.fill_mode='BOTH'
    c.extrude=ep/2;c.bevel_depth=biseau;c.bevel_resolution=lisse_;c.offset=-biseau
    for q in contours:
        q=chemin(q,14) if isinstance(q,str) else list(q)
        r=[q[0]]
        for p in q[1:]:
            if math.hypot(p[0]-r[-1][0],p[1]-r[-1][1])>.05:r.append(p)
        if math.hypot(r[0][0]-r[-1][0],r[0][1]-r[-1][1])<.05:r=r[:-1]
        sp=c.splines.new('POLY');sp.points.add(len(r)-1)
        for i,(x,y) in enumerate(r):sp.points[i].co=(x,-y,0.,1.)
        sp.use_cyclic_u=True
    o=a._objet('Plaque',c,mat or a.or_icone)
    o.location.z=z
    return o


def nappe(a,crete,creux,n,z=0.,teintes=(0,1,1,2,1,2,3,1),bombe=1.6,largeur=1.08):
    """Vague en relief : des mèches de laque bleue et de jade peignées entre deux lignes."""
    p,q=(chemin(d) if isinstance(d,str) else d for d in (crete,creux))
    k=64
    p,q=_reechantillonner(p,k),_reechantillonner(q,k)
    for i in range(n):
        u=(i+.5)/n
        ligne=[(b[0]+(c[0]-b[0])*u,b[1]+(c[1]-b[1])*u) for b,c in zip(p,q)]
        cles=[]
        for j in range(9):
            m=int(round(j*(k-1)/8))
            bouts=min(1.,(j/8)/.22,(1-j/8)/.10)
            cles.append((j/8,max(.05,math.hypot(p[m][0]-q[m][0],p[m][1]-q[m][1])/n*.5*largeur*bouts)))
        a.tube(ligne,tuple(cles),a.onde[teintes[i%len(teintes)]],z=z+bombe*math.sin(math.pi*u),aplati=.7,pas=1.6)


def quatre(l,h):
    """Les quatre symétries d'un cadre l × h."""
    for sx in (1,-1):
        for sy in (1,-1):
            yield lambda q,sx=sx,sy=sy:[(x if sx>0 else l-x,y if sy>0 else h-y) for x,y in (chemin(q) if isinstance(q,str) else q)]


def deux_cotes(axe):
    yield lambda q:chemin(q) if isinstance(q,str) else q
    yield lambda q:miroir(chemin(q) if isinstance(q,str) else q,axe)


def astre(a,cx,cy,rayons,creux,z=0.,tourne=0.,pente=36.,clair=None,sombre=None):
    """Étoile héraldique : sur chaque branche, un pan clair et un pan d'ombre."""
    import bpy
    n=len(rayons)
    haut=creux*math.sin(math.pi/n)*math.tan(math.radians(pente))
    pts=[(cx,-cy,z+haut)]
    for i,r in enumerate(rayons):
        u=math.radians(90+tourne-360*i/n);v=math.radians(90+tourne-360*(i+.5)/n)
        pts+=[(cx+r*math.cos(u),-cy+r*math.sin(u),z),(cx+creux*math.cos(v),-cy+creux*math.sin(v),z)]
    faces=[(0,1+(i+1)%(2*n),1+i) for i in range(2*n)]
    me=bpy.data.meshes.new('Astre');me.from_pydata(pts,[],faces);me.update()
    o=a._objet('Astre',me,clair or a.pan_clair)
    me.materials.append(sombre or a.pan_sombre)
    for i,q in enumerate(me.polygons):
        q.material_index=0 if i%2 else 1
    return o


def rose(a,cx,cy,R,z=0.,est=.875):
    """Rose des vents : quatre grandes lames facettées, quatre courtes, éclats de bronze derrière."""
    astre(a,cx,cy,(R*.44,)*8,R*.13,z=z,tourne=22.5,pente=30,clair=a.or_,sombre=a.or_grave)
    astre(a,cx,cy,(R*.60,)*4,R*.155,z=z+1.2,tourne=45)
    astre(a,cx,cy,(R,R*est,R,R*est),R*.185,z=z+2.8)


# ================================================================ Journal de voyage
BANNIERE=('M92 46 C 112 36 142 33 190 32 L 372 32 C 404 32 428 40 450 54 L 540 56 C 560 72 576 84 594 92 '
          'C 556 104 520 112 482 113 C 440 114 400 103 350 101 C 300 99 230 102 160 108 C 130 110 110 109 94 103 Z')

@planche('JournalTitre',(0,0,600,150),(2048,512),
         fonds=(laque(chemin(BANNIERE),alpha=.96,grain=.55,chant=.60),
                laque(cercle(66,75,43),dict(haut=(8,40,44),bas=(8,30,36),reflet=(70,150,146)),alpha=.98,grain=.6,chant=.5)),
         ombre=.75,texte=(130,40,310,56),visible=(5,11,590,128),apres=(dorer(),))
def journal_titre(a):
    # Croissants qui enlacent l'anneau.
    fil(a,'M70 19 C 40 14 14 36 8 66 C 3 92 18 120 44 131',((0,.12),(.35,2.),(.7,2.4),(1.,.12)),z=-.6)
    fil(a,'M58 24 C 32 24 14 44 12 72 C 11 98 28 122 58 127',((0,.12),(.45,1.4),(1.,.12)),a.bronze,z=-1.4)
    fil(a,'M30 122 C 46 136 74 136 94 122 C 104 115 112 112 124 110',((0,.12),(.4,1.9),(1.,.12)),z=-.8)
    # Bannière : lisière haute, lisière basse, brins qui s'enroulent à la sortie de l'anneau.
    fil(a,'M88 40 C 100 46 116 38 142 34.5 C 160 32.4 176 32 190 32 L 372 32 C 408 32 432 42 456 58 C 466 64 474 66 484 66',((0,.3),(.06,2.4),(.16,1.7),(.7,1.6),(.86,2.),(1.,.12)),z=1.)
    fil(a,'M100 60 C 104 48 116 42 134 40',((0,.2),(.5,1.3),(1.,.12)),a.or_pale,z=.6)
    fil(a,'M90 110 C 104 102 120 112 142 110 C 176 107 230 102 290 100 C 360 98 400 104 440 111 C 466 115 494 113 520 109 C 552 104 576 98 596 91',((0,.3),(.05,2.3),(.14,1.8),(.6,1.6),(.85,2.1),(1.,.12)),z=1.)
    fil(a,'M100 92 C 106 104 120 105 140 104 C 160 103 176 101 196 98',((0,.2),(.35,1.3),(1.,.12)),a.or_pale,z=.6)
    fil(a,'M206 106 C 262 100 330 97 372 100 C 398 102 414 102 430 97',((0,.12),(.5,1.),(1.,.12)),a.bronze,z=.2)
    # Lames de fond : mèches d'eau peignées, crêtes serties d'or, déferlante qui s'enroule.
    f1,f2='M424 101 C 470 78 526 48 556 66 C 572 77 582 86 595 91','M424 101 C 470 112 552 106 595 91'
    c1='M362 102 C 412 99 432 76 456 56 C 478 38 504 27 526 34 C 546 41 551 60 538 68 C 528 74 516 67 521 58'
    c2='M376 102 C 430 104 456 92 474 78 C 487 67 498 56.4 510 54.4 C 517 53.4 521.4 54.6 521 58'
    c3_='M396 105 C 444 106 466 96 486 88 C 504 81 520 82 533 89 C 546 96 570 97 595 91'
    c4='M404 106 C 446 114 484 112 508 108 C 540 103 566 99 595 91'
    a.surface(chemin(f1)+chemin(f2)[::-1],a.onde[0],z=-2.6,epaisseur=.5,biseau=.3)
    nappe(a,f1,f2,11,z=-1.6,teintes=(2,1,1,0,1,0,0,1,0,0,0))
    fil(a,f1,((0,.12),(.5,1.7),(1.,.12)),z=.4)
    a.surface(chemin(c1)[:-16]+chemin(c2)[::-1],a.onde[0],z=-.8,epaisseur=.5,biseau=.3)
    nappe(a,c1,c2,8,z=.2,teintes=(3,2,2,1,2,1,1,0))
    nappe(a,c3_,c4,7,z=.9,teintes=(3,2,1,2,1,1,0))
    fil(a,c1,((0,.12),(.3,1.9),(.55,2.7),(.8,1.9),(1.,.5)),z=2.8)
    fil(a,'M400 92 C 432 80 446 60 472 43',fuseau(1.1),a.or_pale,z=2.6)
    fil(a,c2,((0,.12),(.45,1.5),(.75,1.5),(.93,1.1),(1.,.4)),z=4.2)
    fil(a,c3_,((0,.12),(.45,1.8),(.7,2.1),(1.,.12)),z=3.)
    fil(a,'M486 107 C 496 100 502 95 512 94 C 522 94 526 101 521 104.5 C 517 107 512 104 514 101',((0,.12),(.5,1.1),(1.,.4)),a.or_pale,z=4.4,pas=.6)
    fil(a,'M524 105 C 540 100 556 99 582 94',fuseau(.8),z=3.)
    fil(a,'M546 74 C 560 78 570 84 582 89',fuseau(.8),a.or_pale,z=1.4)
    # Anneau et rose des vents.
    a.anneau(66,75,44.,2.7,z=2.2)
    a.anneau(66,75,48.2,1.1,a.bronze,z=1.)
    a.anneau(66,75,40.3,.8,a.or_pale,z=2.4)
    a.anneau(66,75,30.,.38,a.bronze,z=.4)
    for k in range(32):
        t=math.radians(k*11.25)
        r0=33.6 if k%2 else 32.
        a.tube([(66+r0*math.cos(t),75+r0*math.sin(t)),(66+37*math.cos(t),75+37*math.sin(t))],.34 if k%2 else .5,a.bronze,z=.4)
    rose(a,66,75,64,z=3.4)
    a.gemme(66,75,3.,a.or_pale,z=14.5)


def accolade(x0,y0,x1,y1,b=16,p=7,i=0.):
    """Ligne choisie : longs bords droits et bouts en accolade. `i` rentre le contour."""
    x0,y0,x1,y1=x0+i,y0+i*.8,x1-i,y1-i*.8
    m=(y0+y1)/2;h=(y1-y0)/2
    g=(f'M{x0+b:.3f} {y0:.3f} C {x0+p+3:.3f} {y0:.3f} {x0+p+.6:.3f} {y0+h*.12:.3f} {x0+p:.3f} {y0+h*.40:.3f} '
       f'C {x0+p-.6:.3f} {y0+h*.72:.3f} {x0+p*.62:.3f} {y0+h*.90:.3f} {x0:.3f} {m:.3f} '
       f'C {x0+p*.62:.3f} {y1-h*.90:.3f} {x0+p-.6:.3f} {y1-h*.72:.3f} {x0+p:.3f} {y1-h*.40:.3f} '
       f'C {x0+p+.6:.3f} {y1-h*.12:.3f} {x0+p+3:.3f} {y1:.3f} {x0+b:.3f} {y1:.3f}')
    q=chemin(g)
    return q+miroir(q,(x0+x1)/2)[::-1]+q[:1]


CHOIX=accolade(19,17,301,63)

def _pointes(points,r,teinte,force):
    """Étincelles posées aux bouts d'une ligne lumineuse."""
    def f(t):
        k=np.zeros((t.t[1],t.t[0]),np.float32)
        for x,y in points:
            k=np.maximum(k,t.masque([(x-r,y),(x,y-r*.62),(x+r,y),(x,y+r*.62)]))
        t.poser(teinte,np.clip(t.flou(k,1.6)*1.3,0,1)*force)
        t.poser((238,255,249),np.clip(t.flou(k,.2),0,1)*force)
    return f

@planche('Choix',(0,0,320,80),(1024,256),peinte=True,ombre=.35,tranches=(.2,.46,.2,.46),texte=(64,22,212,36),visible=(19,17,282,46),
         fonds=(laque(CHOIX,dict(haut=(8,66,60),bas=(20,122,98),reflet=(140,250,214)),alpha=.95,grain=.12,chant=.75,profondeur=7.),),
         apres=(lambda t:t.poser((150,240,212),t.trait([accolade(19,17,301,63,i=4.4)],.7)*.42),
                neon(CHOIX,1.8,dedans=.62),_pointes([(19,40),(301,40)],4.6,(92,244,200),1.),
                halo(CHOIX,couches=((1.8,.85),(6.,.55)))))
def choix(a):pass

@planche('ChoixSurvol',(0,0,320,80),(1024,256),peinte=True,ombre=.12,tranches=(.2,.46,.2,.46),texte=(64,22,212,36),visible=(19,17,282,46),
         fonds=(laque(CHOIX,dict(haut=(10,58,56),bas=(16,86,78),reflet=(110,200,180)),alpha=.52,grain=.12,chant=.5,profondeur=6.),),
         apres=(lambda t:t.poser((124,204,184),t.trait([CHOIX],.95)*.72),_pointes([(19,40),(301,40)],3.2,(110,214,188),.6)))
def choix_survol(a):pass


# Boutons : un seul jeu d'orfèvrerie pour les trois états.
CHAMP_BOUTON=chemin('M192 19 L 72 19 C 56 21 47 34 46.5 48 C 47 62 56 75 72 77 L 192 77')
CHAMP_BOUTON=CHAMP_BOUTON+miroir(CHAMP_BOUTON,192)[::-1]
OGIVE=chemin('M192 18 L 68 18 C 52 18 46 23 42 31 C 38 40 32 45 23 48 C 32 51 38 56 42 65 C 46 73 52 78 68 78 L 192 78')
OGIVE=OGIVE+miroir(OGIVE,192)[::-1]
_BOUTON=dict(tranches=(.24,.46,.24,.46),texte=(74,24,236,48),visible=(22,15,340,66))

def bouton(a):
    for f in deux_cotes(192):
        # Ailes d'or gravées entre le champ de jade et la pointe.
        a.surface(f('M70 18 C 52 18 46 23 42 31 C 38 40 32 45 23 48 C 32 51 38 56 42 65 C 46 73 52 78 70 78 C 55 72 47.5 62 47.5 48 C 47.5 34 55 24 70 18 Z'),a.or_grave,z=-.6,epaisseur=.8,biseau=.4)
        fil(a,f('M192 18 L 68 18 C 51 18 46 23 42 31 C 38 40 32 45 21 48'),((0,1.7),(.70,1.7),(.84,2.7),(.94,1.9),(1.,.12)),z=1.)
        fil(a,f('M192 78 L 68 78 C 51 78 46 73 42 65 C 38 56 32 51 21 48'),((0,1.7),(.70,1.7),(.84,2.7),(.94,1.9),(1.,.12)),z=1.)
        fil(a,f('M86 19 C 62 20 48.5 32 48.5 48 C 48.5 64 62 76 86 77'),((0,.12),(.3,1.5),(.5,2.),(.7,1.5),(1.,.12)),z=1.2)
        fil(a,f('M66 21 C 52 28 47 38 35 48 C 47 58 52 68 66 75'),((0,.12),(.35,1.),(.5,1.5),(.65,1.),(1.,.12)),a.or_pale,z=1.6)
        fil(a,f('M192 22.6 L 82 22.6 C 66 23 54 34 53 46'),((0,.5),(.8,.55),(1.,.12)),a.or_pale,z=.2)
        fil(a,f('M192 73.4 L 82 73.4 C 66 73 54 62 53 50'),((0,.5),(.8,.55),(1.,.12)),a.or_pale,z=.2)
        x=f([(34.5,48)])[0][0]
        a.losange(x,48,3.6,4.6,a.or_pale,z=3.2,pente=30)

planche('BoutonJade',(0,0,384,96),(1024,256),ombre=.85,**_BOUTON,
        fonds=(laque(CHAMP_BOUTON,JADE,alpha=1.,grain=.18,chant=.72,profondeur=7.,lustre=.07),),apres=(dorer(),))(bouton)
planche('BoutonJadeVif',(0,0,384,96),(1024,256),ombre=.6,brut='BoutonJade',**_BOUTON,
        fonds=(laque(CHAMP_BOUTON,JADE_VIF,alpha=1.,grain=.10,chant=.85,profondeur=9.,lustre=.07),),
        apres=(dorer(gain=1.16),halo(OGIVE,(86,248,200),((2.2,.9),(5.8,.8)),plein=True)))(bouton)
planche('BoutonJadeEteint',(0,0,384,96),(1024,256),ombre=.6,brut='BoutonJade',**_BOUTON,
        fonds=(laque(CHAMP_BOUTON,CENDRE,alpha=.96,grain=.2,chant=.3,profondeur=6.),),apres=(dorer(.5),ternir(.62,.60)))(bouton)

# Éteint, mais sous la main : l'or reste gris, un liseré clair dit où l'on est.
planche('BoutonJadeEteintVif',(0,0,384,96),(1024,256),ombre=.6,brut='BoutonJade',**_BOUTON,
        fonds=(laque(CHAMP_BOUTON,dict(haut=(34,46,49),bas=(46,64,67),reflet=(150,178,176)),alpha=.97,grain=.18,chant=.5,profondeur=6.),),
        apres=(dorer(.5),ternir(.55,.92),halo(OGIVE,(206,232,224),((1.6,.85),(4.6,.5)),plein=True)))(bouton)


# ================================================================ Icônes d'or, cadre de 64 points
def icone(nom,apres=None,**k):
    """Icône de 256 px, cernée de sombre pour se lire dès 24 points."""
    return planche('ICO_'+nom,(0,0,64,64),(256,256),ombre=.42,marge=1.,
                   apres=apres or (galber(),dorer(.85,1.08,1.14),cerner(.85,.80)),**k)


def tige(a,x0,y0,x1,y1,r,mat=None,z=1.):return a.tube([(x0,y0),((x0+x1)/2,(y0+y1)/2),(x1,y1)],r,mat,z=z)


def pivot(points,cx,cy,angle):
    c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
    q=chemin(points,14) if isinstance(points,str) else points
    return [(cx+(x-cx)*c-(y-cy)*s,cy+(x-cx)*s+(y-cy)*c) for x,y in q]


@icone('Plume')
def ico_plume(a):
    plaque(a,'M15 50 C 9 38 13 25 26 17 C 38 10 50 8 59 6 C 57 14 56 20 53 26 L 47 27 L 50 31 C 47 36 44 40 39 43 L 33 41 L 35 46 C 29 50 22 52 15 50 Z',z=.4,ep=1.8,biseau=1.5)
    for d in ('M22 43 C 18 37 18 30 21 25','M28 37 C 25 31 26 24 30 18.5','M35 30 C 33 25 35 18 39 13.5','M42 23.5 C 41 19 43 14 47 11','M27 39 C 32 40 37 38 41 35','M34 31.5 C 39 32.5 43 30 47 27'):
        fil(a,d,fuseau(.75,.3),a.or_grave,z=2.5)
    fil(a,'M5 60 C 12 48 24 38 36 28 C 44 21 51 14 58 7',((0,1.7),(.3,1.5),(1.,.4)),a.or_pale,z=3.2)

@icone('Montagne')
def ico_montagne(a):
    plaque(a,'M3 54 L 24 13 L 32 28 L 39 19 L 61 54 Z',z=.4,ep=1.8,biseau=1.4)
    plaque(a,'M24.6 17 L 33 30 L 30 37 L 38 51.6 L 27 51.6 L 28.4 41 L 23.4 31 Z',a.or_ombre,z=2.9,ep=.4,biseau=.3)
    plaque(a,'M39.6 23 L 57 51.6 L 47 51.6 L 45.6 42 L 41 34 Z',a.or_ombre,z=2.9,ep=.4,biseau=.3)
    plaque(a,'M24 13 L 31 26.5 L 27 25 L 24.6 30 L 21 25.4 L 17.4 26.6 Z',a.or_pale,z=3.4,ep=1.,biseau=.7)
    plaque(a,'M39 19 L 47 32 L 42.6 30 L 40 33.5 L 37.4 29 L 34 27 Z',a.or_pale,z=3.4,ep=1.,biseau=.7)
    tige(a,2.5,55,61.5,55,1.5,z=1.6)

@icone('Etoile')
def ico_etoile(a):
    astre(a,32,32,(20.5,)*4,7.4,z=.8,tourne=45)
    astre(a,32,32,(30,26.5,30,26.5),8.6,z=3.)

@icone('Ancre')
def ico_ancre(a):
    a.anneau(32,11,5.2,1.9,z=1.)
    tige(a,32,17,32,56,((0,2.),(.8,2.5),(1.,1.2)),z=1.)
    tige(a,20,23,44,23,1.9,z=1.6)
    for x in (19.5,44.5):a.gemme(x,23,2.5,a.or_pale,z=1.6)
    for f in deux_cotes(32):
        fil(a,f('M32 57 C 20 56 12 48 11 38'),((0,2.9),(.6,2.5),(1.,1.4)),z=1.)
        plaque(a,f('M10.6 29 L 18.5 41 L 12.4 40.4 L 5.4 43.5 Z'),z=1.2,ep=1.6,biseau=1.)
    a.losange(32,56.5,3.,4.5,a.or_pale,z=3.4,pente=32)

@icone('Coche')
def ico_coche(a):
    a.anneau(32,32,22.5,1.6,z=.6)
    a.anneau(32,32,19.2,.55,a.bronze,z=.4)
    plaque(a,'M19 31.5 L 23.6 27.6 L 30 35 C 36 25 43 17 52.5 10.5 L 54.5 13 C 46 21 38 32 31.4 45.5 L 28.6 45.5 Z',a.or_pale,z=2.2,ep=1.8,biseau=1.1)

@icone('Cercle')
def ico_cercle(a):
    a.anneau(32,32,22.5,1.45,z=.6)
    a.anneau(32,32,19.4,.45,a.bronze,z=.4)

@icone('Chevron')
def ico_chevron(a):
    plaque(a,'M10 22 L 15 19.5 L 32 35.5 L 49 19.5 L 54 22 L 32 47 Z',z=.6,ep=2.,biseau=1.9)

@icone('Pause')
def ico_pause(a):
    for x in (21.5,42.5):
        plaque(a,[(x-6,14),(x-3.6,11),(x+3.6,11),(x+6,14),(x+6,50),(x+3.6,53),(x-3.6,53),(x-6,50)],z=.6,ep=2.4,biseau=1.7)
        fil(a,[(x-2.6,17),(x-2.6,32),(x-2.6,47)],fuseau(.6,.2),a.or_pale,z=3.)

def cadenas(a,anse):
    fil(a,anse,3.1,z=.8)
    plaque(a,'M12 31 C 12 28.5 13.5 27 16 27 L 48 27 C 50.5 27 52 28.5 52 31 L 52 48 C 52 54 44 58 32 60 C 20 58 12 54 12 48 Z',z=1.4,ep=2.4,biseau=1.6)
    fil(a,'M17 33 L 17 47 C 18 51.5 24 54 32 55.4 C 40 54 46 51.5 47 47 L 47 33 Z',.55,a.or_grave,z=4.2,ferme=True)
    a.surface(cercle(32,39.5,4.3,40),a.laque,z=4.,epaisseur=1.,biseau=.2)
    plaque(a,'M30 41 L 34 41 L 35.4 50 L 28.6 50 Z',a.laque,z=4.,ep=1.,biseau=.2)
    a.anneau(32,39.5,5.2,.8,a.or_pale,z=4.4)

@icone('Cadenas')
def ico_cadenas(a):
    cadenas(a,'M20 31 L 20 21 C 20 5 44 5 44 21 L 44 31')

@icone('CadenasOuvert')
def ico_cadenas_ouvert(a):
    cadenas(a,'M20 31 L 20 17.5 C 20 2.5 44 2.5 44 17 L 44 20.5')


def cristal(cx,cy,w,h,teintes,lueur=(92,244,200)):
    """Gemme taillée peinte : table claire, quatre pans, arêtes de lumière."""
    def f(t):
        P=[(cx,cy-h),(cx+w,cy),(cx,cy+h),(cx-w,cy)]
        k=.46
        T=[(cx+(x-cx)*k,cy+(y-cy)*k) for x,y in P]
        for i,c in enumerate(teintes[:4]):
            j=(i+1)%4
            m=t.masque([P[i],P[j],T[j],T[i]])
            t.poser(c,m)
        t.poser(teintes[4],t.masque([T[0],T[1],T[2]]))
        t.poser(teintes[5],t.masque([T[0],T[2],T[3]]))
        t.poser((214,255,242),t.trait([P+P[:1],T+T[:1]]+[[P[i],T[i]] for i in range(4)],w*.045)*.75)
    return f

JADES=((40,186,150),(16,112,96),(24,136,114),(112,236,202),(98,232,198),(206,255,240))

@icone('Losange',peinte=True,apres=(
    cristal(32,32,12.5,19.5,JADES),lambda t:t.poser((236,255,248),t.trait([[(32,12.5),(44.5,32),(32,51.5),(19.5,32),(32,12.5)]],1.1)*.95),
    halo([(32,10),(46,32),(32,54),(18,32),(32,10)],couches=((1.6,.8),(5.,.6)),plein=True)))
def ico_losange(a):pass

@icone('Fauteuil')
def ico_fauteuil(a):
    plaque(a,'M17 12 C 20 7 24 9 27 7 C 30 5.4 34 5.4 37 7 C 40 9 44 7 47 12 L 46 36 L 18 36 Z',z=.2,ep=1.8,biseau=1.3)
    plaque(a,'M22.5 14 L 41.5 14 L 41 32 L 23 32 Z',a.or_grave,z=1.6,ep=.6,biseau=.3)
    fil(a,'M25 28 C 29 28 31 25 31 22 C 31 18.5 36 17.5 37.5 20.5 C 38.4 22.6 36 24 34.6 22.6',fuseau(.9,.3),a.or_pale,z=2.6)
    plaque(a,'M17 35 L 47 35 L 47 44 C 40 45.4 24 45.4 17 44 Z',a.or_pale,z=1.8,ep=1.8,biseau=1.5)
    plaque(a,'M15 45 L 49 45 L 49 51 L 15 51 Z',z=1.4,ep=1.4,biseau=1.)
    for f in deux_cotes(32):
        plaque(a,f('M7 30 C 6 24 18 24 18 30 L 17.4 53 L 16.6 59 L 11.4 59 L 10 53 Z'),z=2.4,ep=1.8,biseau=1.4)
        fil(a,f([(14,33),(14,42),(14,51)]),.6,a.or_grave,z=5.4)

@icone('Vase')
def ico_vase(a):
    plaque(a,'M24 6 L 40 6 C 40.6 8 40 9.6 38 11 C 37 15 38 18 42 21 C 51 27 55 35 53 43 C 51 51 46 56 42 58.5 L 22 58.5 C 18 56 13 51 11 43 C 9 35 13 27 22 21 C 26 18 27 15 26 11 C 24 9.6 23.4 8 24 6 Z',z=.4,ep=2.2,biseau=1.9)
    tige(a,24.5,20,39.5,20,1.4,a.or_pale,z=2.8)
    tige(a,26,11.6,38,11.6,1.1,a.or_pale,z=2.8)
    a.surface(cercle(32,38.5,11.5,60),a.or_grave,z=2.6,epaisseur=.6,biseau=.2)
    fil(a,'M22.5 43 C 28 43.5 30 38 31 34.5 C 32.4 30 39 29 41 33 C 42.4 36.4 38.4 39 36.2 36.8',((0,.4),(.5,1.5),(1.,.7)),a.or_pale,z=4.)
    fil(a,'M26 47 C 31 47.4 35 45.6 40 42',fuseau(1.,.3),a.or_pale,z=3.8)
    tige(a,22,57.5,42,57.5,1.6,a.or_,z=2.4)

@icone('Coupe')
def ico_coupe(a):
    for f in deux_cotes(32):fil(a,f('M18 14 C 7 11 5 18 8 24 C 11 30 17 32 23 33'),((0,1.4),(.4,2.),(1.,1.2)),z=.6)
    plaque(a,'M15 8 L 49 8 C 49 25 45 36 36 40 L 35 46 L 29 46 L 28 40 C 19 36 15 25 15 8 Z',z=1.2,ep=2.2,biseau=1.8)
    tige(a,14,8.6,50,8.6,1.9,a.or_pale,z=3.4)
    plaque(a,'M22 47 L 42 47 L 45 53 L 49 55 L 49 59 L 15 59 L 15 55 L 19 53 Z',z=1.4,ep=2.,biseau=1.3)
    astre(a,32,22,(9.,3.4,7.,3.4,9.,3.4,7.,3.4),2.8,z=4.2)

@icone('Portique')
def ico_portique(a):
    plaque(a,'M3 27 C 14 23 24 16 32 5 C 40 16 50 23 61 27 L 56 31 L 8 31 Z',z=1.4,ep=2.,biseau=1.4)
    fil(a,'M14 27.4 C 22 23 28 17.6 32 12 C 36 17.6 42 23 50 27.4',fuseau(.9,.3),a.or_grave,z=4.2)
    plaque(a,'M11 33 L 53 33 L 53 37 L 11 37 Z',a.or_pale,z=.9,ep=1.4,biseau=.8)
    for x in (15,26.4,37.6,49):plaque(a,[(x-2.6,37),(x+2.6,37),(x+2.6,53),(x-2.6,53)],z=.6,ep=2.2,biseau=1.3)
    plaque(a,'M9 52 L 55 52 L 55 55.4 L 60 55.4 L 60 60 L 4 60 L 4 55.4 L 9 55.4 Z',z=1.2,ep=1.8,biseau=1.)
    a.gemme(32,5.4,2.4,a.or_pale,z=3.)

@icone('Titan')
def ico_titan(a):
    # Une cité sur le dos d'un Titan en marche.
    for x,y,h in ((21,13.5,12),(31,8,18),(41,14.5,11)):
        plaque(a,[(x-3.4,y+4.6),(x+3.4,y+4.6),(x+3.4,y+h),(x-3.4,y+h)],z=.4,ep=1.4,biseau=.8)
        plaque(a,[(x-5,y+5.4),(x,y-4.4),(x+5,y+5.4)],a.or_pale,z=1.4,ep=1.4,biseau=1.)
    for d in ('M12 40 L 21 42 L 20 58 L 11 58 C 10 53 13 47 12 40 Z','M36 42 L 46 40 C 45 47 48 53 47 58 L 38 58 Z'):plaque(a,d,z=.5,ep=2.,biseau=1.4)
    for d in ('M23 43 L 29.6 43 L 29 55 L 23 55 Z','M30.8 43 L 35 43 L 35.6 55 L 31.4 55 Z'):plaque(a,d,a.or_ombre,z=.1,ep=1.2,biseau=.7)
    plaque(a,'M44 38 C 48 30 55 27 60 31 C 63 34 62 39 58 41 C 53 43 48 44 44 45 Z',z=.8,ep=1.9,biseau=1.4)
    a.gemme(56,34.4,1.3,a.jade,z=3.6)
    plaque(a,'M4 41 C 5 29 16 22 28 22 C 40 22 50 29 51 41 C 46 46 38 47.6 28 47.6 C 17 47.6 9 46 4 41 Z',z=1.6,ep=2.2,biseau=1.8)
    fil(a,'M8 39.6 C 16 43.4 40 43.4 47.4 39.6',fuseau(1.1,.4),a.or_pale,z=4.6)
    for d in ('M20 25.4 C 17 30 16 35 16.6 40.6','M36 25.4 C 39 30 40 35 39.4 40.6','M28 24.4 L 28 41.4'):fil(a,d,fuseau(.7,.25),a.or_grave,z=4.4)

@icone('Donjon')
def ico_donjon(a):
    # Une porte de pierre, sa herse levée, et l'escalier qui descend.
    plaque(a,'M8 58 L 8 27 C 8 12 19 4 32 4 C 45 4 56 12 56 27 L 56 58 L 45 58 L 45 28 C 45 20 39 15 32 15 C 25 15 19 20 19 28 L 19 58 Z',z=1.,ep=2.4,biseau=1.7)
    a.surface(chemin('M19 58 L 19 28 C 19 20 25 15 32 15 C 39 15 45 20 45 28 L 45 58 Z'),a.laque,z=.1,epaisseur=.8,biseau=.1)
    for x in (24.4,32,39.6):
        fil(a,[(x,16.4 if x==32 else 19),(x,24),(x,30)],.95,a.or_grave,z=1.)
        a.losange(x,31.4,1.5,2.8,a.or_pale,z=1.4,pente=30)
    fil(a,[(19.6,24.4),(32,24.4),(44.4,24.4)],.8,a.or_grave,z=1.3)
    for y,w in ((42,8.),(48.4,10.4),(54.8,12.6)):plaque(a,[(32-w,y),(32+w,y),(32+w,y+3.6),(32-w,y+3.6)],a.or_pale,z=1.,ep=1.2,biseau=.7)
    plaque(a,'M27.4 3 L 36.6 3 L 35 15.6 L 29 15.6 Z',a.or_pale,z=3.8,ep=1.4,biseau=1.)
    for f in deux_cotes(32):
        for d in ('M8.6 38 L 18.4 38','M8.6 48 L 18.4 48','M10 24 L 20 26.6','M17.6 11.6 L 23.6 19'):fil(a,f(d),.5,a.or_grave,z=4.4)

@icone('Arche')
def ico_arche(a):
    # Arche-sœur : deux cornes d'or tournées l'une vers l'autre, et la lueur du passage.
    for f in deux_cotes(32):
        plaque(a,f('M18 58 C 6 48 3 32 9 20 C 13 11 20 6 28.6 4.4 C 21 11 17 19 17.4 29 C 17.6 38 21 46 26 52 L 24 58 Z'),z=1.,ep=2.2,biseau=1.8)
        fil(a,f('M20 54 C 12 45 9.4 33 13 22.6 C 15 16.4 18.6 12 23 9'),fuseau(1.,.3),a.or_pale,z=4.2)
        plaque(a,f('M12 57 L 27 57 L 27 61 L 9 61 Z'),a.or_pale,z=1.6,ep=1.8,biseau=1.)
        a.gemme(*f([(9.6,33)])[0],1.8,a.jade,z=4.)
    a.losange(32,31,6.2,12.5,a.jade,z=1.6,pente=26)
    fil(a,'M32 14.4 C 34 20 40.6 26 41.4 31 C 40.6 36 34 42 32 47.6 C 30 42 23.4 36 22.6 31 C 23.4 26 30 20 32 14.4 Z',.75,a.or_pale,z=1.8,ferme=True)

@icone('Ruine')
def ico_ruine(a):
    # Trois colonnes, une seule encore entière.
    plaque(a,'M4 54 L 60 54 L 60 60 L 4 60 Z',z=1.2,ep=1.8,biseau=1.)
    plaque(a,'M9 14 L 23 14 L 23 53.6 L 9 53.6 Z',z=.6,ep=2.2,biseau=1.5)
    plaque(a,'M5.6 6 L 26.4 6 L 24.6 13.6 L 7.4 13.6 Z',a.or_pale,z=1.4,ep=1.9,biseau=1.1)
    plaque(a,'M27.6 31 L 31.4 28.4 L 34 32.4 L 37.6 27.6 L 41 33 L 41 53.6 L 27.6 53.6 Z',z=.6,ep=2.2,biseau=1.4)
    plaque(a,'M45.6 43.4 L 49 45.6 L 52 41.4 L 57.4 45 L 57.4 53.6 L 45.6 53.6 Z',z=.6,ep=2.2,biseau=1.3)
    plaque(a,pivot([(41,33),(59,33),(59,38.6),(41,38.6)],50,35.8,38),a.or_pale,z=2.6,ep=1.8,biseau=1.1)
    for x,y in ((13.4,18),(18.6,18),(31.8,35),(36.8,35)):fil(a,[(x,y),(x,(y+50)/2),(x,50)],.62,a.or_grave,z=4.)

@icone('SacOrne')
def ico_sac_orne(a):
    fil(a,'M22 13 C 22 4 42 4 42 13',2.1,z=.2)
    plaque(a,'M10 22 C 10 15 14 11 20 11 L 44 11 C 50 11 54 15 54 22 L 57 50 C 57.4 55 55 58 50 58 L 14 58 C 9 58 6.6 55 7 50 Z',z=.4,ep=2.2,biseau=1.6)
    plaque(a,'M10 17 C 11 13 15 10.4 20 10.4 L 44 10.4 C 49 10.4 53 13 54 17 L 55 32 C 47 38 38 40.5 32 40.5 C 26 40.5 17 38 9 32 Z',a.or_pale,z=2.6,ep=1.6,biseau=1.2)
    fil(a,'M13.5 30 C 21 34.6 27 36.6 32 36.6 C 37 36.6 43 34.6 50.5 30',fuseau(.75,.3),a.or_grave,z=5.)
    fil(a,'M22 27 C 27 27 28.6 23.4 29.4 20.6 C 30.6 16.6 37 16.2 38.4 20 C 39.2 22.8 36 24.4 34.4 22.8',((0,.3),(.5,1.2),(1.,.6)),a.or_grave,z=5.)
    plaque(a,'M27 38 L 37 38 L 37 49 L 32 52 L 27 49 Z',z=4.4,ep=1.8,biseau=1.2)
    a.losange(32,44,2.6,3.6,a.jade,z=7.4,pente=30)

@icone('Epee')
def ico_epee(a):
    f=lambda d:pivot(d,32,32,45)
    plaque(a,f('M32 -9 L 36.2 -1 L 35.8 42 L 28.2 42 L 27.8 -1 Z'),a.or_pale,z=.8,ep=1.2,biseau=1.9)
    plaque(a,f('M32 -5 L 35 0 L 34.6 41 L 32 41 Z'),a.or_ombre,z=3.2,ep=.6,biseau=.3)
    fil(a,f('M17 40 C 22 43 26 42 32 42 C 38 42 42 43 47 40'),((0,1.2),(.2,2.4),(.5,2.8),(.8,2.4),(1.,1.2)),z=2.6)
    for x in (17,47):a.gemme(*f([(x,40)])[0],2.7,a.or_pale,z=2.6)
    fil(a,f([(32,44),(32,50),(32,56)]),2.4,a.bronze,z=1.6)
    for y in (47,50.4,53.8):fil(a,f([(29.6,y+.8),(32,y),(34.4,y-.8)]),.65,a.or_pale,z=3.8)
    a.gemme(*f([(32,60)])[0],3.8,z=2.);a.anneau(*f([(32,60)])[0],3.9,1.,a.or_,z=2.6)

@icone('Armure')
def ico_armure(a):
    plaque(a,'M19 12 C 23 17 41 17 45 12 L 51 20 C 52 30 50 37 46 41 L 47 55 C 38 60 26 60 17 55 L 18 41 C 14 37 12 30 13 20 Z',z=.6,ep=2.2,biseau=1.8)
    for f in deux_cotes(32):
        plaque(a,f('M20 9 C 11 9 4 15 3.4 26 C 7 29 12 29.6 16 28 C 15 21 17 14.6 22 12 Z'),a.or_pale,z=2.2,ep=1.6,biseau=1.4)
        fil(a,f('M7 23.6 C 8 17.6 12 13.6 17 12.2'),fuseau(.7,.3),a.or_grave,z=4.8)
        fil(a,f('M31 41 C 26 40 21.6 36.6 20 31'),fuseau(1.,.3),a.or_grave,z=3.6)
    fil(a,[(32,19),(32,38),(32,57)],((0,.4),(.3,.9),(1.,.8)),a.or_grave,z=3.6)
    for y in (45.4,50.4):fil(a,f'M19 {y} C 26 {y+3} 38 {y+3} 45 {y}',.75,a.or_grave,z=3.6)
    a.losange(32,27,4.,5.6,a.jade,z=4.2,pente=32);fil(a,'M32 20.4 L 36.8 27 L 32 33.6 L 27.2 27 Z',.8,a.or_pale,z=4.6,ferme=True)

@icone('Botte')
def ico_botte(a):
    plaque(a,'M19 8 L 41 6 C 41 16 40 24 41 32 C 46 38 56 39 59 47 L 59 53 L 17 53 C 17 44 21 38 21 30 C 21 22 19 14 19 8 Z',z=.6,ep=2.2,biseau=1.8)
    plaque(a,'M14.6 53 L 60 52 L 60 57.4 L 34 57.4 L 32 59 L 14.6 59 Z',a.or_ombre,z=1.4,ep=1.8,biseau=1.)
    plaque(a,'M17 5.6 L 43 3.6 L 43 11.6 L 17 13.6 Z',a.or_pale,z=2.4,ep=1.6,biseau=1.2)
    for y in (22,30,38):fil(a,f'M20.4 {y+.8} C 27 {y+2.6} 34 {y+2} 41 {y-.4+(1.6 if y>35 else 0)}',.9,a.or_grave,z=3.6)
    fil(a,'M45 40.4 C 44 45 40 48 36 48.6',fuseau(.8,.3),a.or_grave,z=3.6)
    plaque(a,'M24 27 L 31 27 L 31 34 L 24 34 Z',a.or_pale,z=4.,ep=1.,biseau=.7)

@icone('Fiole')
def ico_fiole(a):
    plaque(a,'M26 17 L 38 17 L 38 24 C 48 28 54 36 53 44 C 52 54 43 59 32 59 C 21 59 12 54 11 44 C 10 36 16 28 26 24 Z',z=.4,ep=1.8,biseau=1.5)
    a.surface(chemin('M16 40 C 22 37 27 42 32 40 C 38 37.6 43 41 48.6 39 C 50 48 43 54.6 32 54.6 C 21 54.6 14.6 49 16 40 Z'),a.jade,z=2.6,epaisseur=1.4,biseau=1.1)
    fil(a,'M27.4 26.4 C 19 29.6 14.6 36 15 43 C 16 51 23 55.4 32 55.4 C 41 55.4 48 51 49 43 C 49.4 36 45 29.6 36.6 26.4',.8,a.or_grave,z=2.6)
    tige(a,24,17,40,17,2.2,a.or_pale,z=2.2);tige(a,25.6,24,38.4,24,1.2,a.or_pale,z=2.4)
    plaque(a,'M27 5 L 37 5 L 36 15 L 28 15 Z',a.or_ombre,z=1.,ep=2.,biseau=1.2)
    for x,y,r in ((26,48,1.8),(37,45,1.4),(32,50.4,1.1)):a.gemme(x,y,r,a.or_pale,z=4.4)
    fil(a,'M19 37 C 20 33.6 22 31.4 25 29.8',fuseau(1.,.3),a.or_pale,z=3.4)

@icone('Minerai')
def ico_minerai(a):
    plaque(a,'M5 48 L 11 38 L 22 34 L 42 35 L 54 40 L 60 50 L 52 59 L 14 59 Z',a.or_icone,z=.4,ep=2.,biseau=1.7)
    plaque(a,'M12 50 L 20 41 L 28 47 L 24 55 Z',a.or_ombre,z=3.1,ep=.5,biseau=.3);plaque(a,'M36 45 L 47 42 L 54 50 L 42 55 Z',a.or_ombre,z=3.1,ep=.5,biseau=.3)
    for pans in ((('M30 4 L 38 13 L 36 43 L 30 45 Z',1),('M30 4 L 22 14 L 25 43 L 30 45 Z',0)),(('M47 17 L 53 24 L 47 43 L 42 44 Z',1),('M47 17 L 40 22 L 39 42 L 42 44 Z',0)),(('M13 20 L 19 24 L 24 42 L 19 43 Z',1),('M13 20 L 9.6 27 L 15 42 L 19 43 Z',0))):
        for d,s in pans:plaque(a,d,a.onde[2] if s else a.jade_clair,z=3.2,ep=1.6,biseau=.6)

@icone('Relique')
def ico_relique(a):
    for f in deux_cotes(32):fil(a,f('M30 13 C 22 13 14 9 9 3'),((0,1.2),(1.,1.)),a.or_,z=.2)
    a.anneau(32,12.6,3.6,1.5,a.or_pale,z=1.4)
    plaque(a,'M32 16 C 37 22 46 23 54 21 C 55 33 51 46 32 61 C 13 46 9 33 10 21 C 18 23 27 22 32 16 Z',z=.8,ep=2.2,biseau=1.8)
    fil(a,'M32 21.4 C 37 26 44 27 50 26 C 50 35 45 45 32 55.6 C 19 45 14 35 14 26 C 20 27 27 26 32 21.4 Z',.7,a.or_grave,z=4.2,ferme=True)
    astre(a,32,36,(14,4,11,4,16,4,11,4),6.2,z=4.)
    a.gemme(32,36,6.6,a.jade,z=5.4);a.anneau(32,36,6.9,1.2,a.or_pale,z=6.4)
    for x in (16.6,47.4):a.gemme(x,29.4,1.7,a.or_pale,z=4.4)

@icone('Selle')
def ico_selle(a):
    plaque(a,'M8 33 C 7 26 8 18 14 12 C 18 16 22 24 32 24 C 42 24 46 17 49 9 C 55 11 58 17 57 24 C 56 33 48 38 41 39 C 43 45 41 52 36 55 L 24 55 C 20 50 20 44 21 39 C 14 39 9 38 8 33 Z',z=.6,ep=2.2,biseau=1.9)
    fil(a,'M12 30 C 18 34 26 35 33 34 C 42 33 50 28 53 21',fuseau(.95,.3),a.or_grave,z=4.)
    fil(a,'M25 42 C 24 46 25 49 27 51.6 L 34 51.6 C 37 49 38 45 37 41',fuseau(.75,.3),a.or_grave,z=4.)
    fil(a,'M14 12 C 18 16 22 24 32 24 C 42 24 46 17 49 9',((0,2.),(.5,1.3),(1.,2.2)),a.or_pale,z=3.4)
    a.gemme(14,11,3.4,a.or_pale,z=2.6);a.gemme(49.6,8.6,3.6,a.or_pale,z=2.6)
    fil(a,[(47,36),(48,43),(48.6,48)],1.,a.or_ombre,z=.4)
    fil(a,'M48.6 47 C 43 52 43 60 43.6 60 L 54 60 C 54.4 60 54.4 52 48.6 47 Z',1.3,z=.8,ferme=True)

@icone('Patte')
def ico_patte(a):
    plaque(a,'M32 32 C 41 32 50 43 49 51 C 48 58 40 58.6 32 56 C 24 58.6 16 58 15 51 C 14 43 23 32 32 32 Z',z=.6,ep=2.4,biseau=2.2)
    for x,y,rx,ry,t in ((11.6,31.5,5.6,8.2,-24),(23.4,16.6,6.,9.2,-8),(40.6,16.6,6.,9.2,8),(52.4,31.5,5.6,8.2,24)):
        plaque(a,pivot([(x+rx*math.cos(k/24*math.pi),y+ry*math.sin(k/24*math.pi)) for k in range(49)],x,y,t),z=.6,ep=2.2,biseau=1.9)
    fil(a,'M23 49 C 26 42 30 39 32 39 C 34 39 38 42 41 49',fuseau(.9,.3),a.or_grave,z=4.2)

@icone('Oeuf')
def ico_oeuf(a):
    plaque(a,'M32 5 C 43 5 53 24 53 37 C 53 50 44 58.6 32 58.6 C 20 58.6 11 50 11 37 C 11 24 21 5 32 5 Z',z=.4,ep=2.4,biseau=2.4)
    fil(a,'M13 34 L 20 39 L 26 33 L 32 39 L 38 33 L 44 39 L 51 34',1.1,a.or_grave,z=4.2)
    fil(a,'M14 41.6 L 20 46.4 L 26 40.4 L 32 46.4 L 38 40.4 L 44 46.4 L 50 41.6',.8,a.or_pale,z=4.2)
    a.losange(32,22,4.4,6.4,a.jade,z=4.2,pente=32);fil(a,'M32 14.4 L 37.4 22 L 32 29.6 L 26.6 22 Z',.8,a.or_pale,z=4.8,ferme=True)
    for x,y in ((22.6,24),(41.4,24),(24.6,52),(39.4,52),(32,53.4)):a.gemme(x,y,1.35,a.or_pale,z=4.)

@icone('Balance')
def ico_balance(a):
    fil(a,[(32,12),(32,34),(32,55)],((0,1.4),(.6,2.1),(1.,2.6)),z=1.)
    fil(a,'M7 20 C 16 13 24 17 32 15 C 40 17 48 13 57 20',((0,1.1),(.5,2.5),(1.,1.1)),z=2.)
    a.gemme(32,9.4,3.6,z=2.);a.anneau(32,9.4,3.9,1.,a.or_,z=2.6)
    plaque(a,'M19 60 C 20 55 26 54 32 54 C 38 54 44 55 45 60 Z',z=1.4,ep=2.,biseau=1.2)
    for x in (12.5,51.5):
        for s in (-8.4,8.4):fil(a,[(x,18.6),(x+s*.5,29.5),(x+s,40)],.75,a.or_pale,z=.8)
        plaque(a,f'M{x-10.5} 39.6 L {x+10.5} 39.6 C {x+9} 47.6 {x+4} 50 {x} 50 C {x-4} 50 {x-9} 47.6 {x-10.5} 39.6 Z',z=1.4,ep=2.,biseau=1.5)

@icone('Banniere')
def ico_banniere(a):
    tige(a,8,9,56,9,2.,z=1.6)
    for x in (8,56):a.gemme(x,9,3.2,a.or_pale,z=1.6)
    plaque(a,'M14 11 L 50 11 L 50 48 L 32 60 L 14 48 Z',z=.4,ep=1.8,biseau=1.4)
    fil(a,'M18.6 15 L 45.4 15 L 45.4 45.6 L 32 54.6 L 18.6 45.6 Z',.7,a.or_grave,z=2.8,ferme=True)
    fil(a,'M21.6 39.6 C 28 40 30 34 31 30 C 32.6 24 41 23.4 42.4 29 C 43.2 33.4 38 35.4 36 32.4',((0,.5),(.5,2.),(1.,.9)),a.or_grave,z=3.4)
    fil(a,'M24 45 C 30 45.6 36 43 41 38.6',fuseau(1.4,.4),a.or_grave,z=3.4)
    for x in (19,45):tige(a,x,9,x,13,1.3,a.or_pale,z=3.)

@icone('Groupe')
def ico_groupe(a):
    for x in (14.5,49.5):
        plaque(a,f'M{x-11} 52 C {x-11} 41 {x-6} 36.6 {x} 36.6 C {x+6} 36.6 {x+11} 41 {x+11} 52 Z',a.or_ombre,z=.2,ep=1.8,biseau=1.3)
        a.surface(cercle(x,27,7.2,48),a.or_icone,z=.2,epaisseur=1.8,biseau=1.5)
    plaque(a,'M14 59 C 14 43 21 36.4 32 36.4 C 43 36.4 50 43 50 59 Z',z=2.6,ep=2.2,biseau=1.7)
    a.surface(cercle(32,20.5,11.,60),a.or_pale,z=2.6,epaisseur=2.2,biseau=2.2)
    a.losange(32,48.4,3.6,4.8,a.jade,z=5.6,pente=32)

@icone('Carte')
def ico_carte(a):
    plaque(a,'M5 14 L 22 8 L 22 50 L 5 56 Z',z=.4,ep=1.6,biseau=1.1)
    plaque(a,'M22 8 L 42 14 L 42 56 L 22 50 Z',a.or_ombre,z=.4,ep=1.6,biseau=1.1)
    plaque(a,'M42 14 L 59 8 L 59 50 L 42 56 Z',z=.4,ep=1.6,biseau=1.1)
    for x,y in ((11,45),(15.4,40.6),(20.6,38.4),(26.4,38),(32,36.6),(36.6,33)):a.gemme(x,y,1.5,a.or_pale,z=3.)
    fil(a,'M46 22 L 54 30',1.5,a.or_grave,z=2.8);fil(a,'M54 20.6 L 46 31.4',1.5,a.or_grave,z=2.8)
    fil(a,'M9 24 C 12 20.6 15 25 18.4 20.6',fuseau(.8,.4),a.or_grave,z=2.8);fil(a,'M26 20 C 30 24 34 20 38 25',fuseau(.8,.4),a.or_pale,z=2.8)

@icone('Engrenage')
def ico_engrenage(a):
    q=[]
    for k in range(8):
        for d,r in ((-15,20.5),(-10,27.5),(10,27.5),(15,20.5)):
            t=math.radians(45*k+d);q.append((32+r*math.cos(t),32+r*math.sin(t)))
        for d in (18,22.5,27):
            t=math.radians(45*k+d);q.append((32+20.3*math.cos(t),32+20.3*math.sin(t)))
    plaque(a,[q,cercle(32,32,9.6,60)],z=.6,ep=2.4,biseau=1.7)
    a.anneau(32,32,15.4,.8,a.or_grave,z=3.4)
    a.anneau(32,32,10.6,1.4,a.or_pale,z=2.6)

@icone('Oreille')
def ico_oreille(a):
    plaque(a,'M12 26 C 11 12 21 4 32 5 C 44 6 50 16 47 27 C 45 35 38 37 36 44 C 34 53 30 60 22 59 C 15 58 12 52 14 46 L 20 46 C 20 50 21 52 24 52 C 28 52 28 47 30 41 C 32 34 39 32 41 25 C 43 17 38 11.6 31 11.4 C 23 11 18 17 18.6 26 Z',z=.6,ep=2.2,biseau=1.5)
    fil(a,'M23.6 30 C 21 21 27 16 32 18 C 38 20.4 36.6 27 32 29 C 28 30.8 27.6 34 28.6 37.4',((0,.8),(.4,2.1),(1.,.8)),a.or_pale,z=1.2)
    fil(a,'M54 12 C 58.6 19 58.6 28 54 35',fuseau(1.8,.6),z=.8)

@icone('Ecran')
def ico_ecran(a):
    plaque(a,['M6 9 L 58 9 L 60 12 L 60 43 L 58 46 L 6 46 L 4 43 L 4 12 Z','M10 14.6 L 54 14.6 L 54 40.4 L 10 40.4 Z'],z=.8,ep=2.2,biseau=1.3)
    a.surface(chemin('M9 13.6 L 55 13.6 L 55 41.4 L 9 41.4 Z'),a.or_grave,z=-.4,epaisseur=.6,biseau=.1)
    fil(a,'M13 36.6 L 24 24 L 31 32 L 37 26 L 51 36.6',((0,1.),(1.,1.)),a.or_pale,z=1.2);a.gemme(44.6,20.4,2.6,a.or_pale,z=.8)
    plaque(a,'M27 46 L 37 46 L 39 54 L 25 54 Z',a.or_ombre,z=.4,ep=1.6,biseau=.9)
    plaque(a,'M17 54 L 47 54 L 50 59.4 L 14 59.4 Z',z=1.2,ep=1.8,biseau=1.2)

@icone('Manette')
def ico_manette(a):
    plaque(a,'M17 16 C 22 16 23 19 27 19 L 37 19 C 41 19 42 16 47 16 C 54 16 58 24 60 36 C 61.6 46 60 53 54.6 53 C 48 53 46 43 41 42 L 23 42 C 18 43 16 53 9.4 53 C 4 53 2.4 46 4 36 C 6 24 10 16 17 16 Z',z=.6,ep=2.4,biseau=2.)
    plaque(a,'M15.6 23 L 20.4 23 L 20.4 27 L 24.4 27 L 24.4 31.8 L 20.4 31.8 L 20.4 35.8 L 15.6 35.8 L 15.6 31.8 L 11.6 31.8 L 11.6 27 L 15.6 27 Z',a.or_grave,z=3.6,ep=.8,biseau=.4)
    for x,y in ((46,24),(51.4,29.4),(46,34.8),(40.6,29.4)):a.gemme(x,y,2.5,a.jade if (x,y)==(46,34.8) else a.or_pale,z=3.6)
    tige(a,29.6,28,34.4,28,1.1,a.or_grave,z=3.6)

@icone('Clavier')
def ico_clavier(a):
    plaque(a,'M5 16 L 59 16 L 61 19 L 61 47 L 59 50 L 5 50 L 3 47 L 3 19 Z',a.or_ombre,z=.4,ep=2.,biseau=1.4)
    for i,y in enumerate((24.,33.)):
        for k in range(5):
            x=10.6+k*10.7
            plaque(a,arrondi(x-4.1,y-3.4,x+4.1,y+3.4,1.4,4),a.or_pale if (i+k)%2 else a.or_icone,z=2.6,ep=1.6,biseau=1.)
    for x0,x1 in ((6.5,14.7),(17.2,46.8),(49.3,57.5)):plaque(a,arrondi(x0,38.6,x1,45.4,1.4,4),a.or_icone,z=2.6,ep=1.6,biseau=1.)

@icone('Micro')
def ico_micro(a):
    plaque(a,arrondi(22,4,42,38,10,12),z=1.,ep=2.4,biseau=2.2)
    for y in (13,19,25):fil(a,[(25,y),(32,y+.6),(39,y)],.95,a.or_grave,z=4.8)
    fil(a,'M14 26 C 14 40 21 46 32 46 C 43 46 50 40 50 26',((0,1.8),(.5,2.2),(1.,1.8)),z=.6)
    for x in (14,50):a.gemme(x,25.4,2.6,a.or_pale,z=.8)
    tige(a,32,46,32,56,2.2,z=.6);plaque(a,'M19 55.4 L 45 55.4 L 47 60 L 17 60 Z',z=1.,ep=1.8,biseau=1.2)

@icone('Main')
def ico_main(a):
    plaque(a,'M17 35 C 13 31 9 27 6.6 24 C 4.6 20.6 9 17.6 12 20 L 20 27.4 L 20 11 C 20 6.6 26.4 6.6 26.6 11 L 27.4 25 L 28.6 25 L 29.6 7 C 30 2.8 36 2.8 36.2 7 L 36.6 25 L 37.8 25 L 40 10 C 40.8 6 46.6 7 46.2 11 L 45.4 27 L 46.6 27.4 L 50.4 18 C 52 14.4 57 16.4 56 20.4 C 54 29 53 37 50 44 C 48 48 47 50 47 53 L 23 53 C 22.6 45 21 39 17 35 Z',z=.6,ep=2.2,biseau=1.9)
    plaque(a,'M21 53.4 L 49 53.4 L 49 60 L 21 60 Z',a.or_pale,z=1.8,ep=1.8,biseau=1.2)
    fil(a,'M25 38 C 31 36 38 36 45 39',fuseau(.95,.3),a.or_grave,z=4.);fil(a,'M27 46 C 29 41 34 38.6 38 38',fuseau(.8,.3),a.or_grave,z=4.)

@icone('Rotation')
def ico_rotation(a):
    for s in (0,180):
        fil(a,cercle(32,32,20,48,196+s,128),((0,.9),(.3,2.5),(1.,2.9)),z=.8)
        plaque(a,pivot('M52.6 38.6 L 43.4 25.4 L 61.2 25.6 Z',32,32,s-8),a.or_pale,z=1.6,ep=1.8,biseau=1.3)
    a.losange(32,32,4.6,6.4,a.or_,z=1.,pente=32)

@icone('Ranger')
def ico_ranger(a):
    plaque(a,'M9 34 L 32 41 L 32 61 L 9 53 Z',z=.6,ep=1.6,biseau=1.2);plaque(a,'M55 34 L 32 41 L 32 61 L 55 53 Z',a.or_ombre,z=.6,ep=1.6,biseau=1.2)
    plaque(a,'M9 33 L 32 26 L 55 33 L 32 40 Z',a.or_grave,z=.2,ep=.8,biseau=.3)
    plaque(a,'M9 33 L 32 40 L 26 47 L 3 39 Z',a.or_pale,z=2.2,ep=1.2,biseau=.9);plaque(a,'M55 33 L 32 40 L 38 47 L 61 39 Z',a.or_pale,z=2.2,ep=1.2,biseau=.9)
    plaque(a,'M28 4 L 36 4 L 36 18 L 43 18 L 32 32 L 21 18 L 28 18 Z',z=3.4,ep=2.,biseau=1.5)

@icone('Trident')
def ico_trident(a):
    f=lambda d:[(32+(x-32)*.84-1.5,32+(y-32)*.84+1.5) for x,y in pivot(d,32,32,45)]
    fil(a,f([(32,22),(32,46),(32,70)]),((0,2.),(.8,1.9),(1.,1.)),z=.8)
    for y in (46,50,54):fil(a,f([(29.6,y+.7),(32,y),(34.4,y-.7)]),.8,a.or_pale,z=2.8)
    plaque(a,f('M32 -9 L 36.6 1 L 34.2 2.6 L 34.2 22 L 29.8 22 L 29.8 2.6 L 27.4 1 Z'),a.or_pale,z=1.8,ep=1.6,biseau=1.2)
    for m in deux_cotes(32):
        plaque(a,f(m('M31 27 C 22 27 18.6 20 18.6 9 L 15.6 10.6 L 19.6 -3 L 25.6 8.6 L 22.6 8.4 C 22.8 16 25 21 31 21.4 Z')),z=1.4,ep=1.8,biseau=1.2)
    a.gemme(*f([(32,26)])[0],3.8,z=3.);a.anneau(*f([(32,26)])[0],4.1,1.1,a.or_pale,z=3.2)


# ================================================================ Sur le parchemin, à l'encre brune
ENCRE=(48,25,11)

def encrer(traits=(),pleins=(),teinte=ENCRE,force=.94,bave=.16):
    """Encre de plume : traits d'épaisseur variable, grain du papier et légère bavure."""
    def f(t,*_):
        m=t.pinceaux(traits) if traits else np.zeros((t.t[1],t.t[0]),np.float32)
        for q in pleins:m=np.maximum(m,t.masque(q))
        grain=.80+.40*(t.bruit(3.4,5)*.6+t.bruit(9,6)*.4) if not t.tranches else 1.
        t.poser(teinte,np.clip(t.flou(m,.75),0,1)*bave)
        t.poser(teinte,np.clip(m*force*grain,0,1))
    return f


def parchemin(contour,clair=(236,212,170),fonce=(212,178,128),brule=(138,92,50),bord=2.6,alpha=1.):
    def f(t,*_):
        m=t.masque(contour)
        k=.5+(t.bruit(26)*.6+t.bruit(7,1)*.4-.5)*t.calme()
        fibre=(t.bruit(1.3,2)-.5)*t.calme()
        c=c3(*fonce)/255+(c3(*clair)-c3(*fonce))/255*np.clip(k*1.25-.1,0,1)[...,None]
        c=c*(1+.10*fibre)[...,None]
        use=np.clip((1-t.flou(m,bord))*2,0,1)*(.55+.45*k)
        c=c+(c3(*brule)/255-c)*(use*.62)[...,None]
        t.poser(np.clip(c,0,1),m*alpha)
    return f


def rect_plume(x0,y0,x1,y1,e,r=1.6):
    """Quatre traits de plume qui dépassent à peine, comme une case tracée à la main."""
    return [([(x0-r,y0+.2),((x0+x1)/2,y0-.15),(x1+r*.6,y0+.1)],((0,e*.5),(.2,e),(1.,e*.8))),
            ([(x1,y0-r*.6),(x1+.15,(y0+y1)/2),(x1-.1,y1+r)],((0,e*.7),(.5,e*1.1),(1.,e*.6))),
            ([(x1+r*.7,y1),((x0+x1)/2,y1+.2),(x0-r*.8,y1-.1)],((0,e*.6),(.4,e*1.15),(1.,e*.7))),
            ([(x0,y1+r*.8),(x0-.15,(y0+y1)/2),(x0+.1,y0-r*.7)],((0,e*.7),(.6,e),(1.,e*.5)))]

_CASE=dict(cadre=(0,0,40,40),sortie=(256,256),visible=(8,8,24,24),marge=.6)

@planche('Case',peinte=True,ombre=0.,**_CASE,
         fonds=(dict(peintre=lambda t:t.poser((250,232,198),t.masque(arrondi(8,8,32,32,2))*.42)),
                dict(peintre=encrer(rect_plume(9,9,31,31,1.9)))))
def case(a):pass

@planche('CaseCochee',ombre=.25,**_CASE,
         fonds=(dict(peintre=lambda t:(t.poser((58,44,30),t.masque(arrondi(8,8,32,32,2))*.95),t.poser((20,74,62),t.flou(t.masque(arrondi(12,12,28,28,3)),2.4)*.75))),
                dict(peintre=encrer(rect_plume(9,9,31,31,1.9)))),
         apres=(cerner(.55,.85,(16,26,20)),))
def case_cochee(a):
    plaque(a,'M11.6 18.4 L 15.2 15.4 L 19.8 21.4 C 23.4 14.4 28.6 8.8 35.6 4.4 L 37.4 6.6 C 31.4 12.6 26.4 19.6 21.4 30 L 19.2 30 C 17.2 25.4 14.8 21.8 11.6 18.4 Z',a.jade_vif,z=1.,ep=1.2,biseau=1.2)


# Les mêmes cases sur la laque : le fond est de nuit et le trait d'or.
_CASE_NUIT=arrondi(8.6,8.6,31.4,31.4,3.4)

def _case_nuit(haut,bas,bord,force):
    def f(t):
        m=t.masque(_CASE_NUIT)
        v=np.clip((t.y-8.6)/22.8,0,1)[...,None]
        t.poser((2,8,12),np.clip(t.flou(t.trait([_CASE_NUIT],3.6),.7),0,1)*.7)
        t.poser((c3(*haut)*(1-v)+c3(*bas)*v)/255,m*.96)
        t.poser(bord,np.clip(t.flou(t.trait([_CASE_NUIT],1.7),.15)*1.1,0,1)*force)
        t.poser((255,240,206),np.clip(t.flou(t.trait([_CASE_NUIT],.6),.2)*1.1,0,1)*np.clip(1-v[...,0]*1.5,0,1)*force*.8)
    return dict(peintre=f)

@planche('CaseNuit',peinte=True,ombre=0.,**_CASE,fonds=(_case_nuit((4,16,22),(12,40,48),(196,146,82),.92),))
def case_nuit(a):pass

@planche('CaseNuitCochee',ombre=.25,brut='CaseCochee',**_CASE,
         fonds=(_case_nuit((7,52,48),(18,112,90),(232,190,118),1.),),apres=(cerner(.55,.85,(6,30,26)),))
def case_nuit_cochee(a):pass


@planche('FiletEncre',(0,0,320,20),(1024,64),peinte=True,ombre=0.,tranches=(.56,.46,.10,.46),visible=(6,3,306,14),marge=.5,
         fonds=(dict(peintre=encrer([([(6,10),(70,10),(148,10)],1.2),([(172,10),(240,10),(301,10)],1.2),
                                     ([(141,7.4),(146,10),(141,12.6)],((0,.3),(.5,.9),(1.,.3))),([(179,7.4),(174,10),(179,12.6)],((0,.3),(.5,.9),(1.,.3))),
                                     ([(160,3.4),(166.6,10),(160,16.6),(153.4,10),(160,3.4)],1.15),
                                     ([(300,6.2),(311,10),(300,13.8),(303,10),(300,6.2)],1.)],
                                    [[(160,7.3),(162.7,10),(160,12.7),(157.3,10)]],teinte=(104,66,34),force=.96)),),
         apres=(lambda t:t.c.__setitem__((...,3),t.c[...,3]*lisse(t.x,4,96)),))
def filet_encre(a):pass


def _cartouche(t):
    feuille=chemin('M20 13 C 70 12.4 186 12.4 236 13 L 236 51 C 186 51.6 70 51.6 20 51 Z')
    parchemin(feuille,bord=2.2)(t)
    m=t.masque(feuille)
    v=(t.y-13)/38
    t.poser((96,58,26),m*(lisse(v,.72,1.)*.26*np.ones_like(t.x)))
    t.poser((255,240,208),m*(lisse(v,.02,.12)*(1-lisse(v,.14,.42))*.30*np.ones_like(t.x)))
    # Rouleaux des bouts : un cylindre peint, son ombre sur la feuille, la spirale de la tranche.
    for x0,x1,s in ((11,24,1),(232,245,-1)):
        ombre=t.flou(t.masque(arrondi(x0+s*4,12,x1+s*4,52,3)),2.)
        t.poser((70,38,14),ombre*m*.55)
        r=arrondi(x0,9,x1,55,3.4)
        parchemin(r,bord=1.2)(t)
        u=(t.x-(x0+x1)/2)/((x1-x0)/2)
        mr=t.masque(r)
        t.poser((92,54,22),mr*np.clip(np.abs(u+.25)-.28,0,1)*.98)
        t.poser((255,244,216),mr*np.exp(-((u+.34)/.26)**2)*.55)
        encrer([(r,.95)])(t)
        encrer([([(x0+4.,12),(x0+4.2,32),(x0+4.,52)],((0,.1),(.5,.55),(1.,.1)))],force=.5)(t)
    encrer([([(24,13),(128,12.6),(232,13)],1.05),([(24,51),(128,51.4),(232,51)],1.15)])(t)
    encrer([([(30,21),(30,20),(33,17),(34,17),(222,17),(223,17),(226,20),(226,21)],.55),([(30,43),(30,44),(33,47),(34,47),(222,47),(223,47),(226,44),(226,43)],.55)],force=.62)(t)

@planche('Cartouche',(0,0,256,64),(1024,256),peinte=True,ombre=.55,tranches=(.17,.46,.17,.46),texte=(34,16,188,32),visible=(11,9,234,46),
         fonds=(dict(peintre=_cartouche),))
def cartouche(a):pass


def _cadre_carte(t):
    L=256
    dedans=chemin('M128 17 L 66 17 C 56 17 51 21 49 29 C 46 41 41 46 29 49 C 21 51 17 56 17 66 L 17 128')
    tour=[]
    for f,inv in ((lambda p:p,False),(lambda p:[(x,L-y) for x,y in p],True),(lambda p:[(L-x,L-y) for x,y in p],False),(lambda p:[(L-x,y) for x,y in p],True)):
        q=f(dedans);tour+=q[::-1] if inv else q
    dehors=arrondi(8,8,L-8,L-8,9)
    bande=np.clip(t.masque(dehors)-t.masque(tour),0,1)
    # Ombre du cadre sur la carte.
    t.poser((26,14,6),np.clip(t.flou(bande,3.2)*1.5,0,1)*t.masque(tour)*.55)
    couche=np.zeros_like(t.c)
    sous=Toile(couche,t.cadre,t.t,t.g)
    parchemin(dehors,(230,204,160),(206,170,120),bord=2.4)(sous)
    t.poser(couche[...,:3],bande)
    encrer([(dehors,1.7),(tour,1.5),(arrondi(11.4,11.4,L-11.4,L-11.4,6.5),.5)])(t)
    traits,pleins=[],[]
    for f in quatre(L,L):
        # Deux crosses dos à dos, un bourgeon vers le coin, une feuille qui file sur chaque côté.
        crosse='M68 15.6 C 54 13.4 38 15.6 33.4 23.4 C 30 30 35 35.4 40 33 C 44.4 30.4 42.6 24.8 38.4 25.6 C 35.6 26.4 35.8 29.8 38.4 29.6'
        feuille='M52 17.6 C 47 18 43.6 20 42 22.8 C 46.4 23.2 50 21.4 52 17.6 Z'
        for g in (lambda q:q,lambda q:[(y,x) for x,y in q]):
            traits.append((f(g(chemin(crosse))),((0,.2),(.4,1.7),(.8,1.4),(1.,.9))))
            pleins.append(f(g(chemin(feuille))))
        pleins.append(f('M15.6 15.6 C 22 17 26.6 20.6 28.4 28.4 C 20.6 26.6 17 22 15.6 15.6 Z'))
    encrer(traits,pleins,force=.9)(t)

@planche('CadreCarte',(0,0,256,256),(1024,1024),peinte=True,ombre=.30,tranches=(.34,.34,.34,.34),visible=(8,8,240,240),
         fonds=(dict(peintre=_cadre_carte),))
def cadre_carte(a):pass


def coins_coupes(x0,y0,x1,y1,c,creux=True):
    """Rectangle aux coins coupés, en quart de rond rentrant ou en pan droit."""
    q=[]
    for cx,cy,a0,a1 in ((x1,y0,180,90),(x1,y1,270,180),(x0,y1,360,270),(x0,y0,90,0)):
        n=12 if creux else 1
        q+=[(cx+c*math.cos(math.radians(a0+(a1-a0)*i/n)),cy+c*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]
    return q+q[:1]


VIGNETTE=coins_coupes(14,14,114,114,9)

@planche('Vignette',(0,0,128,128),(512,512),ombre=.62,tranches=(.27,.27,.27,.27),visible=(14,14,100,100),texte=(22,22,84,84),
         fonds=(laque(VIGNETTE,BRUNE,alpha=.98,grain=.5,chant=.5,profondeur=6.),),apres=(dorer(),))
def vignette(a):
    fil(a,VIGNETTE,1.45,z=.6,ferme=True,pas=1.)
    fil(a,coins_coupes(18.5,18.5,109.5,109.5,9.5),.42,a.or_,ferme=True,pas=1.)
    for f in quatre(128,128):
        fil(a,f('M14 40 C 13 32 14 26 15 22 C 18 22.6 22.6 18 22 15 C 26 14 32 13 40 14'),((0,.12),(.35,1.9),(.5,1.5),(.65,1.9),(1.,.12)),a.or_pale,z=1.4,pas=1.)
        a.gemme(*f([(17.6,17.6)])[0],1.7,a.or_pale,z=1.4)


def _repere(t):
    g=chemin('M48 12 C 51 26 59 38 71 46 C 59 54 51 66 48 80 C 45 66 37 54 25 46 C 37 38 45 26 48 12 Z')
    t.poser((8,70,62),t.masque(g)*.88)
    neon(g,1.9,dedans=.55)(t)
    cristal(48,46,11.5,21,((70,214,178),(18,128,110),(26,150,126),(140,248,218),(176,255,232),(240,255,251)))(t)
    t.poser((240,255,250),t.trait([[(48,25),(59.5,46),(48,67),(36.5,46),(48,25)]],.9)*.9)

REPERE=chemin('M48 12 C 51 26 59 38 71 46 C 59 54 51 66 48 80 C 45 66 37 54 25 46 C 37 38 45 26 48 12 Z')

@planche('Repere',(0,0,96,96),(512,512),peinte=True,ombre=0.,visible=(25,12,46,68),fonds=(dict(peintre=_repere),),
         apres=(halo(REPERE,couches=((2.,.8),(6.5,.6)),plein=True),lambda t:t.dessous((4,22,20),t.flou(t.masque(REPERE),2.6)*.55)))
def repere(a):pass


def _cap(t):
    g=[(32,7),(50,54),(32,45),(14,54)]
    t.poser((132,246,214),t.masque([(32,7),(32,45),(14,54)]))
    t.poser((30,158,130),t.masque([(32,7),(50,54),(32,45)]))
    t.poser((236,255,249),t.trait([g+g[:1]],1.5)*.95)
    t.poser((214,255,242),t.trait([[(32,9),(32,45)]],.8)*.8)

@planche('Cap',(0,0,64,64),(256,256),peinte=True,ombre=0.,marge=1.,visible=(14,7,36,47),fonds=(dict(peintre=_cap),),
         apres=(halo([(32,7),(50,54),(32,45),(14,54),(32,7)],couches=((1.5,.7),(4.,.5)),plein=True),
                lambda t:t.dessous((3,18,17),t.flou(t.masque([(32,5),(52,57),(32,47),(12,57)]),1.2)*.85)))
def cap(a):pass


@planche('Echelle',(0,0,192,24),(1024,128),peinte=True,ombre=0.,marge=.5,visible=(15,6,162,13),
         fonds=(dict(peintre=encrer([([(15,16.5),(96,16.6),(177,16.5)],1.5)]+[([(x,16.8),(x+.1,(16.8+y)/2),(x,y)],((0,e),(1.,e*.7))) for x,y,e in ((16,6.4,1.7),(96,6.4,1.7),(176,6.4,1.7),(56,10,1.3),(136,10,1.3))]
                                    +[([(x,16.4),(x,14.6),(x,13)],.8) for x in (26,36,46,66,76,86,106,116,126,146,156,166)],
                                    [[(16,16),(56,16),(56,18.6),(16,18.6)],[(96,16),(136,16),(136,18.6),(96,18.6)]])),))
def echelle(a):pass


# ================================================================ Fenêtres et panneaux
def _coin(a,f,vif=1.):
    """Coin de fenêtre : cinq brins qui se croisent autour du chant, comme des algues d'or."""
    fil(a,f('M15 114 C 15 88 11.4 68 11.4 49 C 11.4 25 25 11.4 49 11.4 C 68 11.4 88 15 114 15'),((0,1.45),(.25,2.),(.5,3.2),(.75,2.),(1.,1.45)),z=1.4)
    fil(a,f('M14.6 104 C 7 82 4.6 58 8.6 38 C 12.6 19 30 6.4 52 8 C 66 9 78 12.6 92 14.8'),((0,.12),(.35,1.8),(.55,2.4),(1.,.12)),z=.2)
    fil(a,f('M15 90 C 19 64 13 46 21 32 C 30 17.6 50 19 66 20.6 C 78 21.8 90 19.6 100 15'),((0,.12),(.4,1.7),(.6,1.9),(1.,.12)),z=2.4)
    fil(a,f('M12 74 C 14 58 9 44 14 30 C 19 17 33 12 46 14 C 58 16 66 13 76 11.6'),((0,.12),(.5,1.2),(1.,.12)),a.bronze,z=3.)
    fil(a,f('M21 84 C 24 66 20 50 27 38 C 34 27 48 26 60 27'),((0,.12),(.5,1.),(1.,.12)),a.or_pale,z=1.8)
    fil(a,f('M24.6 58 C 25 45 28.6 36 36.6 33.4 C 44 31.4 47 38 42.4 40.6 C 39 42 36 39 38 36.6'),((0,.12),(.5,1.),(1.,.4)),a.or_pale,z=1.2,pas=.6)


FENETRE=arrondi(15,15,305,305,24)
def _rade_fenetre(t,m):
    ecume(chemin('M305 226 C 286 220 270 230 260 246 C 249 264 236 290 211 302'),chemin('M305 292 C 288 288 268 292 250 298 C 238 302 224 303 211 303'),10,force=.50,largeur=1.7)(t,m)
    ecume(chemin('M305 262 C 292 256 282 262 275 272 C 268 282 258 296 240 303'),chemin('M305 300 C 288 299 262 303 240 304'),6,force=.62,largeur=1.5,graine=8)(t,m)
    ecume(chemin('M15 258 C 30 250 44 257 54 270 C 64 284 84 298 109 302'),chemin('M15 298 C 38 297 74 301 109 304'),8,force=.50,largeur=1.6,graine=5)(t,m)

@planche('Fenetre',(0,0,320,320),(1024,1024),ombre=.75,tranches=(.36,.36,.36,.36),visible=(7,7,306,306),texte=(34,34,252,252),
         fonds=(laque(FENETRE,alpha=.96,grain=.55,chant=.45,profondeur=8.,decor=_rade_fenetre),),apres=(dorer(),))
def fenetre(a):
    for f in quatre(320,320):
        fil(a,f([(15,108),(15,135),(15,160)]),1.45,z=1.4)
        fil(a,f([(108,15),(135,15),(160,15)]),1.45,z=1.4)
        fil(a,f('M160 22.4 L 92 22.4 C 80 22.4 74 26 64 27'),((0,.5),(.7,.55),(1.,.12)),a.or_pale,z=.4)
        fil(a,f('M22.4 160 L 22.4 104 C 22.4 96 21.4 90 21 84'),((0,.5),(.7,.55),(1.,.12)),a.or_pale,z=.4)
        _coin(a,f)


TITRE_F=('M12 80 C 30 66 42 60 56 59 C 74 57 80 50 94 42 C 108 33 126 30 142 35 C 158 40 172 46 200 46 L 400 46 C 426 45 440 50 452 56 C 464 62 480 60 500 77 '
         'C 482 75 464 74 452 79 C 440 85 426 90 400 89 L 200 89 C 172 89 158 95 142 100 C 126 105 108 102 94 92 C 78 82 66 75 50 76 C 36 77 24 78 12 80 Z')

@planche('FenetreTitre',(0,0,512,128),(2048,512),ombre=.8,tranches=(.40,.46,.27,.46),visible=(8,28,496,78),texte=(152,48,250,40),
         fonds=(laque(chemin(TITRE_F),alpha=.97,grain=.5,chant=.6,profondeur=7.),),apres=(dorer(),))
def fenetre_titre(a):
    # Lisières : bosse autour de l'icône à gauche, droites au centre.
    lame='M100 38 C 82 46 74 58 56 59 C 38 60 24 67 9 80'
    quille='M98 97 C 80 88 70 76 52 76 C 36 76 24 78 9 80'
    nappe(a,lame,'M100 46 C 86 60 74 70 54 70 C 38 70 24 75 9 80',5,z=-.6,teintes=(3,2,1,2,1),bombe=1.2)
    nappe(a,'M100 88 C 86 76 72 68 54 70 C 38 70 24 75 9 80',quille,4,z=-.8,teintes=(1,2,1,0),bombe=1.)
    fil(a,'M390 46 L 200 46 C 172 46 158 40 142 35 C 124 29.6 106 33 92 43 C 79 52 70 58 54 59 C 38 60 24 67 9 80',((0,1.6),(.42,1.6),(.62,2.6),(.84,3.2),(1.,.12)),z=1.)
    fil(a,'M390 89 L 200 89 C 172 89 158 95 142 100 C 124 105 106 102 92 92 C 78 82 66 75 50 76 C 36 77 24 78 9 80',((0,1.6),(.42,1.6),(.62,2.5),(.84,2.8),(1.,.12)),z=1.)
    fil(a,'M112 32.4 C 92 30 78 42 64 49 C 54 54 44 53 37 46',((0,.12),(.62,2.5),(1.,.12)),z=.4)
    fil(a,'M112 103.4 C 94 104 80 92 68 86 C 58 81 49 82 42 89',((0,.12),(.62,2.3),(1.,.12)),z=.4)
    fil(a,'M104 45 C 90 58 76 69 56 69.6 C 40 70 26 74 14 79',((0,.12),(.5,1.5),(1.,.12)),a.or_pale,z=2.4)
    fil(a,'M100 87 C 86 74 78 69 64 69.4',((0,.12),(.5,1.2),(1.,.12)),a.or_pale,z=2.2)
    fil(a,'M150 45 C 160 54 163 60 163 67.5 C 163 75 160 81 150 90',fuseau(.75,.12),a.or_pale,z=.4)
    fil(a,'M196 51 C 176 51 166 48 154 44',((0,.12),(.5,.7),(1.,.12)),a.or_pale,z=.4);fil(a,'M196 84 C 176 84 166 87 154 91',((0,.12),(.5,.7),(1.,.12)),a.or_pale,z=.4)
    # Bout droit : deux lames se rejoignent, une barbe de chaque côté.
    lame='M424 47 C 442 50 452 59 468 61 C 480 62.6 492 68 503 77';quille='M424 88 C 442 86 454 77 468 75 C 480 73.6 492 75 503 77'
    nappe(a,lame,'M424 50 C 440 58 452 68 468 68.6 C 480 69 492 73 503 77',5,z=-.6,teintes=(3,2,1,2,1),bombe=1.2)
    nappe(a,'M424 85 C 440 78 452 68.6 468 68.6 C 480 69 492 73 503 77',quille,4,z=-.8,teintes=(1,2,1,0),bombe=1.)
    fil(a,'M380 46 L 400 46 C 426 45 440 50 452 56 C 464 62 480 60 503 77',((0,1.6),(.3,1.8),(.70,3.1),(1.,.12)),z=1.)
    fil(a,'M380 89 L 400 89 C 426 90 440 85 452 79 C 464 74 482 75 503 77',((0,1.6),(.3,1.8),(.70,2.7),(1.,.12)),z=1.)
    fil(a,'M414 46.6 C 432 41 446 46 456 50 C 466 54 474 52 480 46',((0,.12),(.62,2.2),(1.,.12)),z=.4)
    fil(a,'M414 88.4 C 432 94 446 90 456 86 C 466 82 473 84 478 90',((0,.12),(.62,2.),(1.,.12)),z=.4)
    fil(a,'M418 52 C 436 54 446 65 462 67.6 C 476 69.6 486 72 497 76',((0,.12),(.5,1.4),(1.,.12)),a.or_pale,z=2.4)
    fil(a,'M418 83 C 432 81 440 74 450 69',((0,.12),(.5,1.1),(1.,.12)),a.or_pale,z=2.2)


PANNEAU_FIN=coins_coupes(10,10,118,118,8,False)

@planche('PanneauFin',(0,0,128,128),(512,512),ombre=.22,tranches=(.24,.24,.24,.24),visible=(10,10,108,108),texte=(20,20,88,88),
         fonds=(laque(PANNEAU_FIN,FINE,alpha=.66,grain=.25,chant=.35,profondeur=5.),),
         apres=(dorer(.7,.82),lambda t:t.poser((86,140,140),t.trait([coins_coupes(12.6,12.6,115.4,115.4,8,False)],.4)*.30)))
def panneau_fin(a):
    fil(a,PANNEAU_FIN,.55,a.or_ombre,ferme=True,pas=1.)
    for f in quatre(128,128):
        fil(a,f([(10,34),(10,18),(18,10),(34,10)]),((0,.12),(.4,.85),(.6,.85),(1.,.12)),a.or_,z=.6,pas=1.)
        a.losange(*f([(14,14)])[0],1.7,1.7,a.or_pale,z=1.2)


BARRE='M34 64 C 74 62 92 60 108 40 C 118 27 128 16 152 16 L 296 16 C 320 16 330 27 340 40 C 356 60 374 62 414 64 C 432 65 437 76 437 92 L 437 184 C 437 202 428 211 410 211 L 38 211 C 20 211 11 202 11 184 L 11 92 C 11 76 16 65 34 64 Z'
def _rade_barre(t,m):
    ecume(chemin('M437 146 C 420 140 406 148 397 162 C 386 180 370 204 340 210'),chemin('M437 206 C 412 202 372 208 340 211'),9,force=.42,largeur=1.7)(t,m)
    ecume(chemin('M11 168 C 28 160 42 168 52 182 C 62 195 80 207 106 210'),chemin('M11 205 C 38 204 76 208 106 211'),7,force=.42,largeur=1.6,graine=5)(t,m)

@planche('BarreBasse',(0,0,448,224),(2048,1024),ombre=.8,tranches=(.38,.46,.38,.46),visible=(5,13,438,202),texte=(56,74,336,128),
         fonds=(laque(chemin(BARRE),alpha=.96,grain=.55,chant=.45,profondeur=8.,decor=_rade_barre),),apres=(dorer(),))
def barre_basse(a):
    for f in deux_cotes(224):
        # Du bandeau des onglets jusqu'au pied : le brin maître et ceux qui l'accompagnent.
        a.surface(f('M108 38 C 90 58 66 53 42 58 C 18 63 9 82 9 108 C 9 126 14 140 13 160 C 17 140 22 126 21 108 C 20 88 26 74 44 69 C 66 64 90 66 108 38 Z'),a.or_grave,z=-1.2,epaisseur=.6,biseau=.3)
        nappe(a,f('M116 30 C 94 56 70 53 46 58 C 22 64 12 82 12 110 C 12 128 15 140 14 156'),f('M116 30 C 96 66 70 64 48 68 C 28 73 20 90 20 110 C 20 128 17 142 14 156'),4,z=-.6,teintes=(2,1,2,1),bombe=.8)
        fil(a,f('M224 16 L 152 16 C 128 16 119 27 108 41 C 94 59 74 58 50 61 C 24 65 14 80 13 106'),((0,1.5),(.30,1.6),(.52,3.),(.8,2.4),(1.,.12)),z=1.6)
        fil(a,f('M126 23 C 112 34 104 50 78 51 C 54 52 34 50 20 64 C 6 79 4 104 8 126 C 12 146 9 164 9 180 C 9 201 20 213 44 212 L 224 211'),((0,.12),(.10,2.),(.28,2.6),(.44,2.8),(.60,1.9),(.72,1.5),(1.,1.5)),z=.6)
        fil(a,f('M112 38 C 94 66 72 64 50 69 C 28 75 20 90 21 112 C 22 130 12 148 12 172'),((0,.12),(.4,1.9),(.7,1.7),(1.,.12)),z=2.2)
        fil(a,f('M102 52 C 86 70 66 70 50 77 C 34 84 28 98 28 114 C 28 130 18 142 16 162'),((0,.12),(.5,1.2),(1.,.12)),a.or_pale,z=1.6)
        fil(a,f('M58 74 C 42 80 34 92 38 103 C 42 112 55 109 54 100 C 53 93.6 45.6 94 46.2 99 C 46.6 101 49 101 49.4 99.4'),((0,.12),(.5,1.2),(1.,.35)),a.or_pale,z=1.8,pas=.6)
        fil(a,f('M42 88 C 34 104 38 122 30 136 C 26 143 22 148 20 156'),fuseau(.9),a.bronze,z=1.)
        fil(a,f('M11 148 C 13 176 12 200 38 206 C 58 210 78 208 104 211'),((0,.12),(.45,2.),(1.,.12)),z=1.8)
        fil(a,f('M18 164 C 18 186 26 199 50 201 C 68 202 82 206 96 210'),((0,.12),(.45,1.),(1.,.12)),a.or_pale,z=1.4)
        fil(a,f('M224 67 L 130 67 C 118 67 110 62 104 57'),((0,.6),(.75,.7),(1.,.12)),a.or_pale,z=.4)
        fil(a,f('M224 203.6 L 120 203.6 C 104 203.6 96 200 84 198'),((0,.42),(.7,.45),(1.,.12)),a.bronze,z=.2)


# ================================================================ Onglets et cases
ONGLET=chemin('M128 10 L 46 10 C 31 10 26 15 22.6 21 C 19.4 27 16 30 11 32 C 16 34 19.4 37 22.6 43 C 26 49 31 54 46 54 L 128 54')
ONGLET=ONGLET+miroir(ONGLET,128)[::-1]
_ONGLET=dict(tranches=(.27,.46,.27,.46),visible=(10,9,236,46),texte=(42,14,172,36))

def onglet(a):
    for f in deux_cotes(128):
        fil(a,f('M128 10 L 46 10 C 31 10 26 15 22.6 21 C 19.4 27 16 30 9 32'),((0,1.05),(.62,1.1),(.82,1.9),(1.,.12)),z=.8)
        fil(a,f('M128 54 L 46 54 C 31 54 26 49 22.6 43 C 19.4 37 16 34 9 32'),((0,1.05),(.62,1.1),(.82,1.9),(1.,.12)),z=.8)
        fil(a,f('M56 10.6 C 38 13 28 22 28 32 C 28 42 38 51 56 53.4'),((0,.12),(.35,1.1),(.5,1.35),(.65,1.1),(1.,.12)),z=1.2)
        fil(a,f('M44 12 C 32 17 28 25 18 32 C 28 39 32 47 44 52'),((0,.12),(.5,.9),(1.,.12)),a.or_pale,z=1.4)

planche('Onglet',(0,0,256,64),(1024,256),ombre=.55,**_ONGLET,
        fonds=(laque(ONGLET,dict(haut=(9,25,31),bas=(8,28,34),reflet=(48,104,108)),alpha=.93,grain=.4,chant=.45,profondeur=5.),),apres=(dorer(.72,.86),))(onglet)
planche('OngletActif',(0,0,256,64),(1024,256),ombre=.45,brut='Onglet',**_ONGLET,
        fonds=(laque(ONGLET,dict(haut=(10,76,66),bas=(26,150,116),reflet=(156,255,218)),alpha=.98,grain=.18,chant=.8,profondeur=6.),),
        apres=(dorer(gain=1.12),halo(ONGLET,couches=((1.8,.7),(4.6,.5)),plein=True)))(onglet)
# Sous la main, ouvert ou non : une ligne de lumière court sur le bord.
planche('OngletVif',(0,0,256,64),(1024,256),ombre=.5,brut='Onglet',**_ONGLET,
        fonds=(laque(ONGLET,dict(haut=(8,34,39),bas=(10,54,56),reflet=(92,204,178)),alpha=.96,grain=.3,chant=.6,profondeur=6.),),
        apres=(dorer(.72,1.),neon(ONGLET,1.7,dedans=.3),halo(ONGLET,couches=((1.8,.75),(4.4,.42)))))(onglet)
planche('OngletActifVif',(0,0,256,64),(1024,256),ombre=.45,brut='Onglet',**_ONGLET,
        fonds=(laque(ONGLET,dict(haut=(14,104,90),bas=(38,184,142),reflet=(186,255,228)),alpha=1.,grain=.12,chant=.9,profondeur=7.),),
        apres=(dorer(gain=1.2),neon(ONGLET,2.1,dedans=.5),halo(ONGLET,(92,250,204),couches=((2.2,.95),(5.4,.8)),plein=True)))(onglet)


ALVEOLE=coins_coupes(12.6,12.6,83.4,83.4,6,False)
_ALVEOLE=dict(tranches=(.27,.27,.27,.27),visible=(12,12,72,72),texte=(17,17,62,62))

def alveole(a):
    fil(a,ALVEOLE,.95,z=.5,ferme=True,pas=1.)
    fil(a,coins_coupes(15.8,15.8,80.2,80.2,6,False),.32,a.bronze,ferme=True,pas=1.)
    for f in quatre(96,96):fil(a,f([(12.6,30),(12.6,18.6),(18.6,12.6),(30,12.6)]),((0,.5),(.4,1.35),(.6,1.35),(1.,.5)),a.or_pale,z=.9,pas=1.)

planche('Alveole',(0,0,96,96),(512,512),ombre=.45,**_ALVEOLE,
        fonds=(laque(ALVEOLE,dict(haut=(8,24,30),bas=(12,42,48),reflet=(56,128,130)),alpha=.92,grain=.35,chant=.45,profondeur=6.),),apres=(dorer(),))(alveole)
planche('AlveoleChoisie',(0,0,96,96),(512,512),ombre=.35,brut='Alveole',**_ALVEOLE,
        fonds=(laque(ALVEOLE,dict(haut=(7,34,38),bas=(11,58,57),reflet=(110,232,198)),alpha=.94,grain=.3,chant=.55,profondeur=8.),),
        apres=(dorer(),neon(ALVEOLE,1.7,dedans=.55),halo(ALVEOLE,couches=((1.7,.8),(4.4,.5)))))(alveole)
# Choisie dans un groupe que l'on vient de quitter : le liseré reste, la lueur s'éteint.
planche('AlveoleLoin',(0,0,96,96),(512,512),ombre=.42,brut='Alveole',**_ALVEOLE,
        fonds=(laque(ALVEOLE,dict(haut=(8,28,33),bas=(12,48,51),reflet=(80,168,152)),alpha=.93,grain=.32,chant=.5,profondeur=7.),),
        apres=(dorer(),lambda t:t.poser((128,200,178),t.trait([ALVEOLE],1.9)*.9)))(alveole)


# Anneau de sélection, posé au-dessus de l'objet et de son liseré de rareté : on voit toujours où l'on est.
ANNEAU=coins_coupes(9.4,9.4,86.6,86.6,7.4,False)

def _coins(ep,teinte,force,long=34.):
    """Quatre équerres de lumière qui suivent la coupe des coins."""
    def f(t):
        q=[f([(9.4,long),(9.4,16.8),(16.8,9.4),(long,9.4)]) for f in quatre(96,96)]
        k=np.zeros((t.t[1],t.t[0]),np.float32)
        for p in q:k=np.maximum(k,t.masque(pinceau(repartir(p,1.),((0,.15),(.22,ep),(.78,ep),(1.,.15)))))
        t.poser(teinte,np.clip(t.flou(k,.3),0,1)*force)
    return f

planche('Anneau',(0,0,96,96),(512,512),peinte=True,ombre=0.,marge=1.,**_ALVEOLE,
        apres=(neon(ANNEAU,1.9,dedans=.14),_coins(3.1,(92,244,200),1.),_coins(1.9,(232,255,247),1.),
               halo(ANNEAU,couches=((1.6,.8),(3.6,.34))),lambda t:t.dessous((2,9,13),np.clip(t.flou(t.trait([ANNEAU],6.4),.8),0,1)*.72)))(lambda a:None)
planche('AnneauLoin',(0,0,96,96),(512,512),peinte=True,ombre=0.,marge=1.,**_ALVEOLE,
        apres=(lambda t:t.poser((150,214,194),np.clip(t.flou(t.trait([ANNEAU],1.3),.2)*1.1,0,1)*.62),_coins(2.1,(168,226,206),.86,28.),
               lambda t:t.dessous((2,9,13),np.clip(t.flou(t.trait([ANNEAU],4.6),.8),0,1)*.55)))(lambda a:None)


# Liserés de rareté : la couleur ET la silhouette du coin changent d'un rang à l'autre.
TEINTES=dict(common=(188,198,202),uncommon=(92,224,116),rare=(86,164,255),epic=(186,112,255),legendary=(255,170,62),mythic=(250,58,74))

def _rarete(rang):
    m=lambda a:a.metaux[rang]
    def simple(a,r=1.15):fil(a,ALVEOLE,r,m(a),z=1.2,ferme=True,pas=1.)
    def common(a):
        # Équerres seules : le bord reste ouvert.
        for f in quatre(96,96):
            fil(a,f([(12.6,33),(12.6,18.6),(18.6,12.6),(33,12.6)]),((0,.3),(.12,1.5),(.88,1.5),(1.,.3)),m(a),z=1.4,pas=1.)
    def uncommon(a):
        # Deux feuilles couchées sur le coin.
        simple(a)
        for f in quatre(96,96):
            plaque(a,f('M11 31 C 6.6 25 7.6 18 12.4 13.6 C 16.4 19 16 26 11 31 Z'),m(a),z=1.8,ep=1.,biseau=.9)
            plaque(a,f('M31 11 C 25 6.6 18 7.6 13.6 12.4 C 19 16.4 26 16 31 11 Z'),m(a),z=1.8,ep=1.,biseau=.9)
            fil(a,f('M11.2 30 C 10 24 10.6 19 12.4 14.6'),fuseau(.55,.2),a.or_grave,z=4.);fil(a,f('M30 11.2 C 24 10 19 10.6 14.6 12.4'),fuseau(.55,.2),a.or_grave,z=4.)
    def rare(a):
        # Un losange plein.
        simple(a)
        for f in quatre(96,96):
            x,y=f([(15.2,15.2)])[0]
            plaque(a,[(x,y-7.6),(x+7.6,y),(x,y+7.6),(x-7.6,y)],m(a),z=1.8,ep=1.,biseau=1.5)
            a.losange(x,y,3.6,3.6,m(a),z=4.2,pente=40)
    def epic(a):
        # Fers de lance tournés vers l'extérieur, doublés d'un chevron.
        simple(a,1.25)
        for f in quatre(96,96):
            plaque(a,f('M5.4 5.4 L 21 12 L 16.6 16.6 L 12 21 Z'),m(a),z=2.2,ep=1.,biseau=1.2)
            plaque(a,f('M20 20 L 30.6 14.8 L 25.4 18.8 L 18.8 25.4 L 14.8 30.6 Z'),m(a),z=2.,ep=.8,biseau=.6)
    def legendary(a):
        # Volutes et fleuron au milieu du haut et du bas.
        simple(a,1.35);fil(a,coins_coupes(16.4,16.4,79.6,79.6,6,False),.45,a.or_pale,z=1.,ferme=True,pas=1.)
        for f in quatre(96,96):
            fil(a,f('M12.4 40 C 11 30 5 24 6.6 15.6 C 8.4 7.4 19.4 7.6 19.6 15 C 19.6 19 16 20.6 13.4 19.4'),((0,.12),(.45,1.9),(.8,1.5),(1.,.8)),m(a),z=2.2,pas=.6)
            fil(a,f('M40 12.4 C 30 11 24 5 15.6 6.6 C 7.4 8.4 7.6 19.4 15 19.6 C 19 19.6 20.6 16 19.4 13.4'),((0,.12),(.45,1.9),(.8,1.5),(1.,.8)),m(a),z=2.2,pas=.6)
            a.gemme(*f([(13.4,13.4)])[0],3.2,a.or_pale,z=2.2)
        for y in (12.6,83.4):
            plaque(a,[(48-9,y),(48-3,y-2),(48,y-6),(48+3,y-2),(48+9,y),(48+3,y+2),(48,y+6),(48-3,y+2)],m(a),z=1.8,ep=1.,biseau=.9);a.gemme(48,y,1.7,a.or_pale,z=3.6)
    def mythic(a):
        # Étoiles à huit branches et flammes au milieu des quatre côtés.
        simple(a,1.45);fil(a,coins_coupes(16.6,16.6,79.4,79.4,6,False),.6,m(a),z=1.,ferme=True,pas=1.)
        for f in quatre(96,96):
            x,y=f([(15,15)])[0]
            astre(a,x,y,(6.6,)*4,2.6,z=2.6,tourne=45,clair=m(a),sombre=m(a));astre(a,x,y,(12.4,)*4,3.4,z=3.4,clair=a.pan_clair,sombre=m(a))
            a.gemme(x,y,1.7,m(a),z=5.6)
        for t in (0,90,180,270):
            x,y=pivot([(48,12.6)],48,48,t)[0]
            astre(a,x,y,(8.4,12.)*2 if t%180==0 else (12.,8.4)*2,2.8,z=2.8,clair=a.pan_clair,sombre=m(a));a.gemme(x,y,1.9,m(a),z=5.)
    return dict(common=common,uncommon=uncommon,rare=rare,epic=epic,legendary=legendary,mythic=mythic)[rang]

def _voile_rare(rang):
    """Lueur de couleur qui monte du bord vers le centre, sous l'objet."""
    force=dict(common=0.,uncommon=.30,rare=.36,epic=.42,legendary=.46,mythic=.52)[rang]
    def f(t):
        m=t.masque(ALVEOLE)
        k=np.clip(1-t.flou(m,7.),0,1)*2*m
        bas=.45+.55*lisse(t.y,30,84)
        t.poser(TEINTES[rang],np.clip(k*force*bas,0,1))
    return dict(peintre=f)

def _aviver(rang):
    """Le métal teinté garde ses creux, ses lumières tirent vers la couleur du rang."""
    def f(t):
        rgb=t.c[...,:3]
        l=np.clip((rgb*c3(.33,.45,.22)).sum(-1)*1.22,0,1)
        c=c3(*TEINTES[rang])/255
        rampe=np.stack([np.interp(l,(0,.22,.62,1.),(c[i]*.08,c[i]*.46,c[i]*.96,c[i]+(1-c[i])*.70)) for i in range(3)],-1)
        ecart=np.abs(rgb-rgb.mean(-1,keepdims=True)).sum(-1)
        dore=lisse(rgb[...,0]-rgb[...,2],.12,.3)*lisse(rgb[...,1],.35,.5) if rang not in ('legendary','mythic') else 0.
        k=(.80*t.or_*(1-.8*dore)*(1. if rang=='common' else lisse(ecart,.02,.10)))[...,None]
        t.c[...,:3]=rgb+(rampe-rgb)*k
    return f

for _r,_n in (('common',0),('uncommon',.35),('rare',.5),('epic',.65),('legendary',.8),('mythic',1.)):
    planche('Rarete_'+_r,(0,0,96,96),(512,512),ombre=.30,fonds=(_voile_rare(_r),),tranches=(.44,.44,.44,.44) if _r in ('common','uncommon','rare','epic') else None,
            visible=(12,12,72,72),marge=1.,
            apres=(_aviver(_r),)+((halo(ALVEOLE,TEINTES[_r],((1.6,.55*_n),(4.2,.42*_n))),) if _n else ()))(_rarete(_r))


# ================================================================ Saisie, défilement, réglettes
CHAMP=arrondi(11,12.5,245,51.5,11)

@planche('Champ',(0,0,256,64),(1024,256),ombre=.32,tranches=(.18,.46,.18,.46),visible=(10,12,236,40),texte=(28,17,200,30),
         fonds=(laque(CHAMP,dict(haut=(3,10,14),bas=(8,26,32),reflet=(60,124,126)),alpha=.92,grain=.25,chant=.4,profondeur=5.),),apres=(dorer(.75,.95),))
def champ(a):
    fil(a,CHAMP,.95,z=.6,ferme=True,pas=1.)
    fil(a,arrondi(14,15.5,242,48.5,8.4),.3,a.bronze,ferme=True,pas=1.)
    for f in deux_cotes(128):
        fil(a,f('M40 12.5 L 22 12.5 C 15.6 12.5 11 17 11 23.5 L 11 40.5 C 11 47 15.6 51.5 22 51.5 L 40 51.5'),((0,.4),(.3,1.6),(.7,1.6),(1.,.4)),z=.9,pas=1.)
        a.losange(*f([(11,32)])[0],2.7,4.6,a.or_pale,z=2.)

planche('ChampVif',(0,0,256,64),(1024,256),ombre=.32,brut='Champ',tranches=(.18,.46,.18,.46),visible=(10,12,236,40),texte=(28,17,200,30),
        fonds=(laque(CHAMP,dict(haut=(6,40,40),bas=(16,86,74),reflet=(150,250,214)),alpha=.95,grain=.15,chant=.7,profondeur=6.),),
        apres=(dorer(.85,1.12),halo(CHAMP,(96,244,200),((1.8,.75),(5.,.55)),plein=True)))(champ)


@planche('Rail',(0,0,256,16),(1024,64),ombre=.25,tranches=(.08,.46,.08,.46),visible=(6,4,244,8),marge=1.,
         fonds=(laque(arrondi(9,4.8,247,11.2,3.2,8),dict(haut=(2,8,11),bas=(9,28,33),reflet=(56,112,114)),alpha=.92,grain=.2,chant=.5,profondeur=1.6),),apres=(dorer(.72,.86),))
def rail(a):
    fil(a,arrondi(9,4.8,247,11.2,3.2,8),.55,a.or_,z=.3,ferme=True,pas=1.)
    for x in (8,248):a.losange(x,8,2.6,4.2,a.or_pale,z=1.4)

planche('RailV',(0,0,16,256),(64,1024),transpose='Rail',tranches=(.46,.08,.46,.08),visible=(4,6,8,244))(rail)


@planche('Curseur',(0,0,48,48),(256,256),ombre=.6,visible=(8,6,32,36),marge=1.,apres=(dorer(),halo([(24,10),(34,24),(24,38),(14,24),(24,10)],couches=((2.4,.42),),plein=True)))
def curseur(a):
    astre(a,24,24,(18.5,16.5,18.5,16.5),9.6,z=.6,pente=26)
    plaque(a,'M24 12.4 L 33 24 L 24 35.6 L 15 24 Z',a.or_ombre,z=2.4,ep=1.,biseau=.6)
    a.losange(24,24,8.,10.4,a.jade_vif,z=3.8,pente=34)
    fil(a,'M24 13.4 L 32.2 24 L 24 34.6 L 15.8 24 Z',.8,a.or_pale,z=4.4,ferme=True,pas=.8)


@planche('CurseurV',(0,0,16,64),(64,256),ombre=.4,tranches=(.46,.34,.46,.34),visible=(3.5,3,9,58),marge=1.,
         fonds=(laque(arrondi(4.4,8,11.6,56,3.4,8),JADE,alpha=1.,grain=.2,chant=.7,profondeur=2.),),apres=(dorer(),))
def curseur_v(a):
    fil(a,arrondi(4.4,7.6,11.6,56.4,3.4,8),.95,z=.5,ferme=True,pas=.8)
    for f in (lambda p:p,lambda p:[(x,64-y) for x,y in p]):
        a.losange(*f([(8,8)])[0],2.8,4.8,a.or_pale,z=1.6);fil(a,f(chemin('M4.4 20 C 5.6 16.4 7 15 8 13.6 C 9 15 10.4 16.4 11.6 20')),fuseau(.7,.3),z=1.6,pas=.8)


CAPSULE=arrondi(8.6,8,71.4,32,11.9,14)
def _bascule(actif):
    def f(a):
        fil(a,CAPSULE,1.25,z=.6,ferme=True,pas=1.)
        for g in deux_cotes(40):fil(a,g('M26 8 C 14 8 8.6 13 8.6 20 C 8.6 27 14 32 26 32'),((0,.6),(.5,2.),(1.,.6)),z=.9,pas=1.)
        x=59.4 if actif else 20.6
        a.surface(cercle(x,20,9.2,60),a.or_ if actif else a.or_ombre,z=1.6,epaisseur=2.,biseau=1.5)
        a.anneau(x,20,7.2,.7,a.or_pale if actif else a.bronze,z=4.)
        a.losange(x,20,3.6,4.8,a.jade_clair if actif else a.or_grave,z=4.2,pente=32)
    return f
_BASCULE=dict(cadre=(0,0,80,40),sortie=(256,128),ombre=.5,visible=(7,6,66,28),marge=1.)
planche('Bascule',**_BASCULE,fonds=(laque(CAPSULE,dict(haut=(3,10,14),bas=(12,32,38),reflet=(62,112,116)),alpha=.96,grain=.2,chant=.4,profondeur=3.),),apres=(dorer(.7,.78),))(_bascule(False))
planche('BasculeActive',**_BASCULE,fonds=(laque(CAPSULE,dict(haut=(12,96,80),bas=(38,186,144),reflet=(170,255,224)),alpha=1.,grain=.2,chant=.7,profondeur=3.),),
        apres=(dorer(),halo(CAPSULE,couches=((1.6,.5),(3.6,.42)),plein=True)))(_bascule(True))


FENTE_J=arrondi(14,11,242,21,5,10)

@planche('Jauge',(0,0,256,32),(1024,128),ombre=.5,tranches=(.15,.46,.15,.46),visible=(6,8,244,16),marge=1.5,
         fonds=(laque(FENTE_J,dict(haut=(2,8,11),bas=(9,27,33),reflet=(54,108,112)),alpha=.92,grain=.2,chant=.45,profondeur=2.4),),apres=(dorer(),))
def jauge(a):
    fil(a,FENTE_J,.95,z=.5,ferme=True,pas=1.)
    for f in deux_cotes(128):
        fil(a,f('M38 10.6 C 26 8 18 9 13 12.6 C 10.6 14.4 8.6 15.4 5 16'),((0,.12),(.5,1.5),(1.,.12)),z=1.2)
        fil(a,f('M38 21.4 C 26 24 18 23 13 19.4 C 10.6 17.6 8.6 16.6 5 16'),((0,.12),(.5,1.5),(1.,.12)),z=1.2)
        a.losange(*f([(11.4,16)])[0],2.2,3.2,a.or_pale,z=2.)


def _plein(t):
    q=arrondi(14.8,11.8,241.2,20.2,4.2,10)
    m=t.masque(q);v=(t.y-11.8)/8.4
    c=np.stack([np.interp(v[:,0],(0,.28,.55,1.),(k0/255,k1/255,k2/255,k3/255)) for k0,k1,k2,k3 in ((70,150,44,20),(210,250,190,128),(172,220,152,104))],-1)[:,None,:]
    t.poser(np.broadcast_to(c,t.c[...,:3].shape).astype(np.float32),m)
    t.poser((236,255,248),t.masque(arrondi(18,13,238,14.5,.7,4))*.62)

@planche('JaugePleine',(0,0,256,32),(1024,128),peinte=True,ombre=0.,tranches=(.08,.46,.08,.46),visible=(14.8,11.8,226.4,8.4),
         fonds=(dict(peintre=_plein),),apres=(halo(arrondi(14.8,11.8,241.2,20.2,4.2,10),couches=((1.6,.42),),plein=True),))
def jauge_pleine(a):pass


BULLE=coins_coupes(12,12,148,148,8)

@planche('Infobulle',(0,0,160,160),(512,512),ombre=.72,tranches=(.30,.30,.30,.30),visible=(12,12,136,136),texte=(24,24,112,112),
         fonds=(laque(BULLE,dict(haut=(8,23,29),bas=(7,24,30),reflet=(48,104,108)),alpha=.975,grain=.45,chant=.4,profondeur=6.),),apres=(dorer(),))
def infobulle(a):
    fil(a,BULLE,1.05,z=.5,ferme=True,pas=1.)
    fil(a,coins_coupes(15.6,15.6,144.4,144.4,8.6),.32,a.bronze,ferme=True,pas=1.)
    for f in quatre(160,160):
        fil(a,f('M12 46 C 10.6 34 11.6 26 13 20.4 C 18 20 20 18 20.4 13 C 26 11.6 34 10.6 46 12'),((0,.12),(.4,1.7),(.6,1.7),(1.,.12)),z=1.,pas=1.)
        fil(a,f('M19.4 40 C 19 30 22 21.6 30 20.4 C 35.6 19.8 37 25.6 33 27 C 30.4 27.6 29 25.4 30.4 24'),((0,.12),(.5,.9),(1.,.5)),a.or_pale,z=.9,pas=.6)
        a.losange(*f([(14.4,14.4)])[0],2.5,2.5,a.or_pale,z=1.8)


def _halo_blanc(t):
    r=np.sqrt((t.x-64)**2+(t.y-64)**2)/62
    t.c[...,:3]=1.
    t.c[...,3]=np.where(r<1,np.clip(np.cos(np.clip(r,0,1)*math.pi/2),0,1)**2.6,0)

@planche('Halo',(0,0,128,128),(256,256),peinte=True,ombre=0.,marge=0.,apres=(_halo_blanc,))
def halo_blanc(a):pass


def _chevron(f):
    def g(a):
        lame(a,f('M45 6 C 38 18 27 27 12 32'),f('M45 6 C 37 19 28 28 18 32'),f('M45 6 C 40 19 35 27 27 32'),2.6,z=1.)
        lame(a,f('M45 58 C 38 46 27 37 12 32'),f('M45 58 C 37 45 28 36 18 32'),f('M45 58 C 40 45 35 37 27 32'),2.6,z=1.)
        fil(a,f('M52 14 C 49 22 44 28 38 32 C 44 36 49 42 52 50'),((0,.12),(.5,1.5),(1.,.12)),a.or_pale,z=.6)
        a.losange(*f([(9.4,32)])[0],2.4,3.6,a.or_pale,z=1.4)
    return g
planche('Fleche_G',(0,0,64,64),(256,256),ombre=.6,marge=1.,visible=(7,7,46,50),apres=(dorer(.8,1.3),cerner(.7,.6)))(_chevron(lambda d:chemin(d) if isinstance(d,str) else d))
planche('Fleche_D',(0,0,64,64),(256,256),ombre=.6,marge=1.,visible=(11,7,46,50),apres=(dorer(.8,1.3),cerner(.7,.6)))(_chevron(lambda d:miroir(chemin(d) if isinstance(d,str) else d,32)))


# ================================================================ Livraison
def manifeste(noms,destination):
    """Écrit le manifeste au format du kit : cadre, pixels, utile, puis tranches, texte et visible.

    Une livraison partielle (--seules) complète le manifeste existant.
    """
    f=Path(destination)/'manifeste.json'
    m=json.loads(f.read_text(encoding='utf-8')) if f.exists() and len(noms)<len(PIECES) else {}
    for n in noms:
        p=PIECES[n];x,y,l,h=p['cadre']
        m[n]=dict(cadre=[x,y,l,h],pixels=list(p['sortie']),utile=[l,h])
        for k in ('tranches','texte','visible'):
            if p[k]:m[n][k]=[round(v,4) for v in p[k]]
    f.write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    return m


def principal():
    q=argparse.ArgumentParser(description=__doc__.split('\n')[0],parents=[_a])
    q.add_argument('--sortie',required=True)
    q.add_argument('--qualite',type=int,default=96)
    q.add_argument('--echelle',type=float,default=1.)
    q.add_argument('--fils',type=int,default=2)
    q.add_argument('--seules',default='')
    q.add_argument('--recomposer',action='store_true',help="reprend l'orfèvrerie déjà rendue dans brut/")
    q.add_argument('--livrer',default='',help='dossier de destination des images et du manifeste')
    o=q.parse_args()
    noms=[n for n in o.seules.split(',') if n] or list(PIECES)
    if o.livrer:
        Path(o.livrer).mkdir(parents=True,exist_ok=True)
        for n in noms:shutil.copyfile(Path(o.sortie)/('T_UI_'+n+'.png'),Path(o.livrer)/('T_UI_'+n+'.png'))
        print(len(manifeste(noms,o.livrer)),'pièces livrées')
        return
    for n in noms:
        im=fabriquer(n,o.sortie,o.qualite,o.echelle,o.recomposer,o.fils)
        print(n,im.size,flush=True)


if __name__=='__main__':principal()
