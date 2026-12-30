# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • icônes d'objets, lot 2 : logement, enclos, harnachement et meubles à construire.

Atelier paramétrique (menuiserie, tournage, étoffes, papiers, plumes, cloches, clés…)
puis une recette par objet. Rendu Blender (bpy 5, Cycles sur processeur), étalonnage en numpy.

    python icones_foyer.py --kit DOSSIER_DES_SOURCES_DU_KIT --essais DOSSIER --sortie DOSSIER
    options : --seules rib_chest,seed_lamp   --cote 640   --qualite 96   --brouillon   --planche   --verifier

Le kit (orfevre.py, traces.py, composer.py) peut aussi être donné par AELYRA_KIT.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import math
import os
import random
import sys
import time
from contextlib import contextmanager
from math import cos,pi,radians,sin
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

_kit=os.environ.get('AELYRA_KIT','')
if '--kit' in sys.argv:_kit=sys.argv[sys.argv.index('--kit')+1]
if _kit:sys.path.insert(0,_kit)
import bpy
import bmesh
from mathutils import Euler,Matrix,Vector
from composer import dilater,flou
from orfevre import Atelier,matiere
from traces import chemin,pinceau,profil,repartir

RECETTES={}


def objet(nom,az=-32.,el=20.,focale=95.,**reglages):
    """Inscrit une recette. `az` et `el` placent la caméra (face de l'objet vers -Y)."""
    def poser(f):
        RECETTES[nom]=dict(nom=nom,az=az,el=el,focale=focale,dessin=f,**reglages)
        return f
    return poser


# ================================================================ Peinture des étoffes et papiers
def hexa(c):
    if isinstance(c,str):
        c=c.lstrip('#')
        return tuple(int(c[i:i+2],16) for i in (0,2,4))
    return tuple(int(v) for v in c)


class Toile:
    """Image peinte par le calcul, en coordonnées 0-100 (y vers le bas), avec un masque de fil d'or."""
    def __init__(self,large,haut,fond,graine=3,sur=2):
        self.k=sur
        self.w,self.h=large*sur,haut*sur
        self.fin=(large,haut)
        self.im=Image.new('RGB',(self.w,self.h),hexa(fond))
        self.dor=Image.new('L',(self.w,self.h),0)
        self.alea=random.Random(graine)
        self.ech=min(self.w,self.h)/100.
        self.sx,self.sy=self.w/100.,self.h/100.

    def _p(self,q):
        return [(x*self.sx,y*self.sy) for x,y in q]

    def aplat(self,q,c,dore=0):
        if isinstance(q,str):q=chemin(q)
        ImageDraw.Draw(self.im).polygon(self._p(q),fill=hexa(c))
        ImageDraw.Draw(self.dor).polygon(self._p(q),fill=int(255*dore))

    def trait(self,q,l,c,dore=0):
        """Ligne d'épaisseur constante (en centièmes du petit côté)."""
        if isinstance(q,str):q=chemin(q)
        e=max(1,int(round(l*self.ech)))
        for im,v in ((self.im,hexa(c)),(self.dor,int(255*dore))):
            d=ImageDraw.Draw(im)
            p=self._p(q)
            d.line(p,fill=v,width=e,joint='curve')
            for x,y in (p[0],p[-1]):d.ellipse((x-e/2,y-e/2,x+e/2,y+e/2),fill=v)

    def coup(self,q,largeurs,c,dore=0):
        """Coup de pinceau d'épaisseur variable, non déformé par les proportions de la toile."""
        if isinstance(q,str):q=chemin(q)
        p=[(x/self.ech,y/self.ech) for x,y in self._p(q)]
        b=[(x*self.ech,y*self.ech) for x,y in pinceau(p,largeurs,.5)]
        ImageDraw.Draw(self.im).polygon(b,fill=hexa(c))
        ImageDraw.Draw(self.dor).polygon(b,fill=int(255*dore))

    def rond(self,cx,cy,r,c,dore=0,trait=0.):
        x,y,r=cx*self.sx,cy*self.sy,r*self.ech
        for im,v in ((self.im,hexa(c)),(self.dor,int(255*dore))):
            d=ImageDraw.Draw(im)
            if trait:d.ellipse((x-r,y-r,x+r,y+r),outline=v,width=max(1,int(trait*self.ech)))
            else:d.ellipse((x-r,y-r,x+r,y+r),fill=v)

    def cadre(self,marge,l,c,dore=0):
        """Filet parallèle au bord, à marge constante."""
        mx,my=marge*self.ech/self.sx,marge*self.ech/self.sy
        self.trait([(mx,my),(100-mx,my),(100-mx,100-my),(mx,100-my),(mx,my)],l,c,dore)

    def vague(self,cx,cy,k,c,ombre=None,dore=1.,sens=1):
        """Emblème d'Oréa : une crête enroulée, ses doigts d'écume et sa houle."""
        def p(d):return [(cx+sens*x*k*self.ech/self.sx,cy+y*k*self.ech/self.sy) for x,y in chemin(d)]
        traits=[('M-38 36 C -30 12 -26 -14 -4 -28 C 16 -40 42 -28 40 -6 C 38 12 16 14 13 0 C 11 -10 22 -14 26 -6',((0,.5),(.22,8*k),(.45,10.5*k),(.72,7*k),(1,1.5*k))),
                ('M-27 38 C -22 20 -18 0 -4 -12 C 2 -17 10 -19 16 -18',((0,.4),(.45,6*k),(1,.6))),
                ('M-14 39 C -10 24 -6 12 4 6',((0,.4),(.5,5*k),(1,.5))),
                ('M-1 39 C 2 30 6 23 14 20 C 24 16 32 20 40 12',((0,.4),(.45,5*k),(1,.5))),
                ('M12 39 C 17 32 26 32 42 25',((0,.4),(.5,4*k),(1,.4))),
                ('M-44 45 C -28 38 -14 50 4 44 C 20 39 30 45 44 41',((0,.4),(.5,5*k),(1,.4))),
                ('M-26 -14 C -32 -24 -26 -36 -14 -36',((0,.5),(.5,4*k),(1,.8))),
                ('M-8 -35 C -8 -44 2 -49 10 -45',((0,.5),(.5,3.6*k),(1,.8))),
                ('M22 -34 C 28 -40 36 -38 39 -31',((0,.5),(.5,3.*k),(1,.6)))]
        for d,w in traits:
            q=p(d)
            if ombre:self.coup([(x+1.2*k*self.ech/self.sx*sens,y+1.6*k*self.ech/self.sy) for x,y in q],w,ombre)
            self.coup(q,w,c,dore)

    def lignes(self,x0,y0,x1,y1,n,c='#6d5236',l=.9,trous=.12,mots=True):
        """Écriture illisible : des lignes de mots simulés par de petites ondes."""
        r=self.alea
        for i in range(n):
            y=y0+(y1-y0)*i/max(1,n-1)
            x=x0
            fin=x1 if i<n-1 else x0+(x1-x0)*r.uniform(.35,.7)
            while x<fin:
                w=min(fin-x,r.uniform(5,13)) if mots else fin-x
                if w<2:break
                q=[]
                m=max(4,int(w*1.6))
                for j in range(m+1):q.append((x+w*j/m,y+r.uniform(-.9,.9)*(100/self.h*self.ech)*l))
                self.trait(q,l,c)
                x+=w+r.uniform(2.2,3.6)

    def vieillir(self,c='#5a3a1c',force=.5,taches=5):
        """Bords roussis et taches claires d'un papier ancien."""
        a=np.asarray(self.im,np.float32)/255
        h,w=a.shape[:2]
        y,x=np.mgrid[0:h,0:w]
        d=np.minimum(np.minimum(x,w-1-x),np.minimum(y,h-1-y))/self.ech
        g=self.bruit(9)
        t=np.clip(np.exp(-d/(5.*(.5+g)))*force,0,1)
        for _ in range(taches):
            cx,cy,r=self.alea.uniform(0,w),self.alea.uniform(0,h),self.alea.uniform(4,13)*self.ech
            e=np.hypot(x-cx,y-cy)/r*(.8+.4*g)
            t=np.maximum(t,np.clip(1-e,0,1)**.6*.10+np.exp(-((e-1)/.07)**2)*.10)
        a=a+(np.array(hexa(c),np.float32)/255-a)*t[...,None]
        a*=(.90+.18*self.bruit(5))[...,None]
        self.im=Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8))

    def bruit(self,echelle):
        g=np.random.default_rng(self.alea.randrange(1<<30))
        t=np.zeros((self.h,self.w),np.float32)
        p=1.
        for o in range(4):
            n=max(2,int(100/echelle*2**o/3))
            im=Image.fromarray(g.random((max(2,int(n*self.h/self.ech/100)+2),max(2,int(n*self.w/self.ech/100)+2)),dtype=np.float32))
            t+=np.asarray(im.resize((self.w,self.h),Image.BICUBIC))*p
            p*=.55
        t-=t.min()
        return t/max(1e-6,t.max())

    def taches(self,c,liste,force=.55):
        a=np.asarray(self.im,np.float32)/255
        h,w=a.shape[:2]
        y,x=np.mgrid[0:h,0:w]
        g=self.bruit(12)
        for cx,cy,r in liste:
            e=np.hypot(x-cx*self.sx,y-cy*self.sy)/(r*self.ech)*(.75+.5*g)
            t=np.clip((1-e)*6,0,1)*force*.65+np.exp(-((e-1)/.10)**2)*force
            a=a+(np.array(hexa(c),np.float32)/255-a)*np.clip(t,0,1)[...,None]
        self.im=Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8))

    def finir(self):
        return self.im.resize(self.fin,Image.LANCZOS),self.dor.resize(self.fin,Image.LANCZOS)


# ================================================================ Nœuds
class Noeuds:
    """Écriture compacte des matières : n('ShaderNodeX',dict(prop=…),Entrée=valeur ou prise)."""
    def __init__(self,m):
        self.a=m.node_tree
        self.p=m.node_tree.nodes['Principled BSDF']

    def __call__(self,type_,regle=None,**entrees):
        x=self.a.nodes.new('ShaderNode'+type_)
        for k,v in (regle or {}).items():setattr(x,k,v)
        for k,v in entrees.items():self.mettre(x,k.replace('_',' '),v)
        return x

    def mettre(self,x,k,v):
        prise=x.inputs[int(k[1:])] if k[0]=='i' and k[1:].isdigit() else x.inputs[k]
        if isinstance(v,bpy.types.NodeSocket):self.a.links.new(v,prise)
        elif isinstance(v,bpy.types.Node):self.a.links.new(v.outputs[0],prise)
        else:prise.default_value=v

    def vers(self,**entrees):
        for k,v in entrees.items():self.mettre(self.p,k.replace('_',' '),v)

    def calcul(self,op,a,b=None,borne=False):
        x=self('Math',dict(operation=op,use_clamp=borne),i0=a)
        if b is not None:self.mettre(x,'i1',b)
        return x.outputs[0]

    def rampe(self,fac,cles,lisse='LINEAR'):
        r=self('ValToRGB',Fac=fac)
        r.color_ramp.interpolation=lisse
        e=r.color_ramp.elements
        e[0].position,e[0].color=cles[0][0],(*cles[0][1],1)
        e[1].position,e[1].color=cles[-1][0],(*cles[-1][1],1)
        for pos,c in cles[1:-1]:e.new(pos).color=(*c,1)
        return r.outputs[0]

    def melange(self,f,a,b,mode='MIX'):
        x=self.a.nodes.new('ShaderNodeMix')
        x.data_type='RGBA';x.blend_type=mode
        for nom,v in (('Factor',f),('A',a),('B',b)):
            prises=[s for s in x.inputs if s.name==nom and (s.type=='RGBA' if nom!='Factor' else s.type=='VALUE')]
            if isinstance(v,bpy.types.NodeSocket):self.a.links.new(v,prises[0])
            else:prises[0].default_value=(*v,1.) if isinstance(v,tuple) and len(v)==3 else v
        return [s for s in x.outputs if s.type=='RGBA'][0]

    def creux(self,distance,puissance=1.4,echant=5):
        ao=self('AmbientOcclusion',dict(samples=echant),Distance=distance)
        return self.calcul('POWER',ao.outputs['AO'],puissance)

    def arete(self,rayon=1.4,gain=7.):
        """1 sur les arêtes vives, 0 sur les plats."""
        b=self('Bevel',dict(samples=4),Radius=rayon)
        g=self('NewGeometry')
        d=self('VectorMath',dict(operation='DOT_PRODUCT'),i0=b.outputs[0],i1=g.outputs['Normal'])
        return self.calcul('MULTIPLY',self.calcul('SUBTRACT',1.,d.outputs['Value']),gain,True)

    def bosse(self,h,force,distance=.6):
        return self('Bump',Strength=force,Distance=distance,Height=h).outputs['Normal']


def lin(c):
    """Couleur « #rrggbb » vers linéaire."""
    return tuple((v/255/12.92) if v/255<=.04045 else ((v/255+.055)/1.055)**2.4 for v in hexa(c))


# ================================================================ Atelier
class Foyer(Atelier):
    """L'orfèvre du kit, augmenté d'un menuisier, d'un tisserand, d'un potier et d'un relieur."""
    def __init__(self,scene,graine=7):
        super().__init__(scene,graine)
        self.halos=[]
        self._cache={}
        self._groupes=[]

    # ------------------------------------------------ matières
    def _mat(self,cle,f):
        if cle not in self._cache:self._cache[cle]=f()
        return self._cache[cle]

    def bois(self,ton='chene',axe=2,vernis=.25):
        """Bois veiné selon l'axe local donné ; arêtes usées claires, creux sombres."""
        tons=dict(chene=('#3a1a0c','#7c4322','#b8763d','#f0b878'),noyer=('#22100a','#4d2816','#7e4a2a','#d59a63'),
                  miel=('#6b3a16','#b87434','#dfa55c','#ffe0a4'),pale=('#7d6242','#b99a6c','#dcc497','#fff0cc'),
                  gris=('#3c3a35','#6c675c','#9a9282','#ded5c0'),rouge=('#32100a','#6d2718','#a44a2c','#f0a070'),
                  nuit=('#0d1218','#1d2a33','#334550','#8fb0b4'))
        a,b,c,d=(lin(x) for x in tons[ton])
        def f():
            m,p=matiere('Bois')
            n=Noeuds(m)
            o=n('TexCoord').outputs['Object']
            info=n('ObjectInfo').outputs['Random']
            dec=n('VectorMath',dict(operation='ADD'),i0=o,i1=n('CombineXYZ',X=n.calcul('MULTIPLY',info,91.),Y=n.calcul('MULTIPLY',info,37.),Z=n.calcul('MULTIPLY',info,53.)).outputs[0]).outputs[0]
            e=[.42,.42,.42];e[axe]=.034
            v=n('Mapping',Vector=dec,Scale=tuple(e)).outputs[0]
            g=n('TexNoise',Vector=v,Scale=1.,Detail=6.,Roughness=.62,Distortion=.9).outputs[0]
            e2=[1.6,1.6,1.6];e2[axe]=.05
            fin=n('TexNoise',Vector=n('Mapping',Vector=dec,Scale=tuple(e2)).outputs[0],Scale=1.,Detail=3.,Roughness=.6).outputs[0]
            t=n.calcul('ADD',n.calcul('MULTIPLY',g,.72),n.calcul('MULTIPLY',fin,.28))
            col=n.rampe(t,((.30,a),(.47,b),(.62,c),(.80,c)))
            col=n.melange(1.,col,n.rampe(info,((0.,(.80,.78,.78)),(1.,(1.18,1.14,1.08)))),'MULTIPLY')
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.5,6.),n.calcul('ADD',fin,.15),True),col,d)
            cre=n.creux(9.,1.35)
            col=n.melange(cre,tuple(x*.35 for x in a),col)
            n.vers(Base_Color=col,Roughness=.46,Coat_Weight=vernis,Coat_Roughness=.28,Normal=n.bosse(t,.38,.9))
            return m
        return self._mat(('bois',ton,axe,vernis),f)

    def pierre(self,ton='ivoire',strates=0.,echelle=.14,mousse=0.):
        """Calcaire d'Oréa ; `strates` ajoute des lits asymétriques selon Z."""
        tons=dict(ivoire=('#6c5b48','#b3a081','#ded0ae','#fff6da'),ardoise=('#1f2830','#42525c','#6d8189','#c4d6d6'),
                  cendre=('#2c2523','#5b4c45','#8a786b','#e4cdb2'),brique=('#5a1c10','#a5452a','#cf7247','#ffc296'),
                  sable=('#7a4c28','#bb8751','#e0b67c','#fff0c8'),sel=('#4b4f55','#7f858a','#a9afb0','#f3f4ee'))
        a,b,c,d=(lin(x) for x in tons[ton])
        def f():
            m,p=matiere('Pierre')
            n=Noeuds(m)
            pos=n('NewGeometry').outputs['Position']
            g=n('TexNoise',Vector=pos,Scale=echelle,Detail=8.,Roughness=.62).outputs[0]
            col=n.rampe(g,((.32,a),(.46,b),(.64,c)))
            h=g
            if strates:
                z=n('SeparateXYZ',Vector=pos).outputs['Z']
                on=n.calcul('ADD',n.calcul('MULTIPLY',z,strates),n.calcul('MULTIPLY',n('TexNoise',Vector=pos,Scale=.045,Detail=2.).outputs[0],3.2))
                bande=n('TexNoise',dict(noise_dimensions='1D'),W=on,Scale=1.,Detail=3.,Roughness=.7).outputs[0]
                sr=n.rampe(bande,((.34,tuple(x*.6 for x in a)),(.42,b),(.49,lin('#6e7f63')),(.53,c),(.60,lin('#c98d44')),(.66,c)),'EASE')
                col=n.melange(.78,col,sr)
                h=n.calcul('ADD',n.calcul('MULTIPLY',g,.5),bande)
            if mousse:
                nz=n('SeparateXYZ',Vector=n('NewGeometry').outputs['Normal']).outputs['Z']
                k=n.calcul('MULTIPLY',n.calcul('SUBTRACT',n.calcul('ADD',nz,g),1.05),mousse*5,True)
                col=n.melange(k,col,lin('#5f8a3c'))
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.6,5.),.75),col,d)
            col=n.melange(n.creux(11.,1.5),tuple(x*.28 for x in a),col)
            n.vers(Base_Color=col,Roughness=.72,Normal=n.bosse(h,.55,1.4))
            return m
        return self._mat(('pierre',ton,strates,echelle,mousse),f)

    def metal(self,ton='fer',rug=.34,vert=0.):
        """Fer, cuivre, argent, cuivre patiné ; l'or et le bronze viennent du kit."""
        tons=dict(fer=((.40,.41,.43),(.045,.045,.05)),cuivre=((.90,.42,.22),(.16,.045,.02)),
                  argent=((.86,.88,.90),(.16,.18,.22)),noir=((.13,.135,.15),(.012,.013,.016)),
                  bleu=((.10,.26,.52),(.01,.03,.09)))
        cl,so=tons[ton]
        def f():
            m,p=matiere('Metal',Metallic=1.)
            n=Noeuds(m)
            pos=n('NewGeometry').outputs['Position']
            g=n('TexNoise',Vector=pos,Scale=.17,Detail=6.,Roughness=.65).outputs[0]
            cr=n.creux(6.,1.6)
            col=n.melange(cr,so,cl)
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.2,7.),.7),col,tuple(min(1.,x*1.5+.12) for x in cl))
            met,ru=1.,n.calcul('ADD',n.calcul('MULTIPLY',g,.3),rug-.12)
            if vert:
                k=n.calcul('MULTIPLY',n.calcul('SUBTRACT',n.calcul('ADD',g,n.calcul('MULTIPLY',n.calcul('SUBTRACT',1.,cr),.6)),.62-vert*.18),7.,True)
                col=n.melange(k,col,n.rampe(g,((.35,lin('#1f6f5e')),(.65,lin('#7cc9ac')))))
                met=n.calcul('SUBTRACT',1.,n.calcul('MULTIPLY',k,.9))
                ru=n.calcul('ADD',n.calcul('MULTIPLY',k,.4),rug)
            n.vers(Base_Color=col,Metallic=met,Roughness=ru,Normal=n.bosse(g,.16,.6))
            return m
        return self._mat(('metal',ton,rug,vert),f)

    def tissu(self,c,ombre=None,brillance=.35,rug=.72,grain=.5):
        """Laine ou lin uni : duvet de contre-jour et creux de plis profonds."""
        a=lin(c);s=lin(ombre) if ombre else tuple(x*.22 for x in a)
        def f():
            m,p=matiere('Tissu')
            n=Noeuds(m)
            pos=n('TexCoord').outputs['Object']
            g=n('TexNoise',Vector=pos,Scale=.55,Detail=4.,Roughness=.7).outputs[0]
            col=n.melange(n.creux(10.,1.5),s,n.melange(g,tuple(x*.72 for x in a),tuple(min(1,x*1.22) for x in a)))
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.6,4.),.45),col,tuple(min(1.,x*1.5+.08) for x in a))
            n.vers(Base_Color=col,Roughness=rug,Sheen_Weight=brillance,Sheen_Roughness=.45,
                   Sheen_Tint=(*tuple(min(1.,x*.6+.4) for x in a),1.),Normal=n.bosse(g,grain,.7))
            return m
        return self._mat(('tissu',c,ombre,brillance,rug,grain),f)

    def peint(self,toile,rug=.7,relief=.5,brillance=.25,creux=8.,lueur=0.,double=None,vernis=0.):
        """Étoffe brodée ou papier : l'image donne la teinte, son masque donne le fil d'or."""
        im,dor=toile.finir()
        m,p=matiere('Peint')
        n=Noeuds(m)
        a=np.dstack([np.asarray(im,np.float32)/255,np.asarray(dor,np.float32)/255])[::-1]
        b=bpy.data.images.new('Toile',im.size[0],im.size[1],alpha=True)
        b.alpha_mode='CHANNEL_PACKED'
        b.pixels.foreach_set(np.ascontiguousarray(a).ravel())
        b.update()
        t=n('TexImage',dict(image=b,extension='EXTEND'),Vector=n('UVMap').outputs[0])
        col,o=t.outputs['Color'],t.outputs['Alpha']
        g=n('TexNoise',Vector=n('TexCoord').outputs['Object'],Scale=.6,Detail=4.,Roughness=.7).outputs[0]
        if double:
            col=n.melange(n('NewGeometry').outputs['Backfacing'],col,lin(double))
        col=n.melange(n.creux(creux,1.35),n.melange(1.,col,(.16,.13,.14),'MULTIPLY'),col)
        h=n.calcul('ADD',n.calcul('MULTIPLY',o,1.),n.calcul('MULTIPLY',g,.35))
        n.vers(Base_Color=n.melange(o,col,n.melange(.35,col,(1.,.66,.30))),Metallic=n.calcul('MULTIPLY',o,.75),
               Roughness=n.calcul('SUBTRACT',rug,n.calcul('MULTIPLY',o,rug-.34)),Sheen_Weight=brillance,
               Sheen_Roughness=.45,Normal=n.bosse(h,relief,.8),Coat_Weight=vernis,Coat_Roughness=.15)
        if lueur:n.vers(Emission_Color=col,Emission_Strength=lueur)
        return m

    def cuir(self,ton='#7a4526',usure='#d79a62'):
        a,d=lin(ton),lin(usure)
        def f():
            m,p=matiere('Cuir')
            n=Noeuds(m)
            pos=n('TexCoord').outputs['Object']
            g=n('TexNoise',Vector=pos,Scale=.11,Detail=6.,Roughness=.6).outputs[0]
            v=n('TexVoronoi',Vector=pos,Scale=.62).outputs[0]
            col=n.melange(n.rampe(g,((.35,(0,0,0)),(.68,(1,1,1)))),tuple(x*.55 for x in a),tuple(min(1,x*1.25) for x in a))
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.8,5.),.8),col,d)
            col=n.melange(n.creux(8.,1.5),tuple(x*.14 for x in a),col)
            n.vers(Base_Color=col,Roughness=.44,Coat_Weight=.18,Coat_Roughness=.3,Normal=n.bosse(n.calcul('ADD',v,g),.22,.7))
            return m
        return self._mat(('cuir',ton,usure),f)

    def terre(self,ton='#8fc4b4',bas=None,rug=.16,craquele=True,peint=None):
        """Céramique émaillée, ou peinte si une toile est donnée."""
        a=lin(ton);b=lin(bas) if bas else tuple(x*.42 for x in a)
        m,p=matiere('Email')
        n=Noeuds(m)
        pos=n('NewGeometry').outputs['Position']
        g=n('TexNoise',Vector=pos,Scale=.09,Detail=5.).outputs[0]
        col=n.melange(n.rampe(g,((.35,(0,0,0)),(.65,(1,1,1)))),b,a)
        met=0.
        if peint:
            im,dor=peint.finir()
            q=np.dstack([np.asarray(im,np.float32)/255,np.asarray(dor,np.float32)/255])[::-1]
            i=bpy.data.images.new('Decor',im.size[0],im.size[1],alpha=True)
            i.alpha_mode='CHANNEL_PACKED'
            i.pixels.foreach_set(np.ascontiguousarray(q).ravel());i.update()
            t=n('TexImage',dict(image=i,extension='REPEAT'),Vector=n('UVMap').outputs[0])
            col=n.melange(.10,t.outputs['Color'],col)
            met=n.calcul('MULTIPLY',t.outputs['Alpha'],.85)
        col=n.melange(n.calcul('MULTIPLY',n.arete(1.2,5.),.5),col,(1.,.95,.82))
        col=n.melange(n.creux(7.,1.3),tuple(x*.3 for x in b),col)
        n.vers(Base_Color=col,Roughness=rug+.12,Metallic=met,Coat_Weight=1.,Coat_Roughness=.06,Subsurface_Weight=.08,
               Subsurface_Radius=(2.,1.5,1.),Normal=n.bosse(g,.1,.8))
        return m

    def uni(self,c,rug=.5,**plus):
        """Matière simple : cire, os, corail, feuille… avec creux et arêtes."""
        a=lin(c)
        cle=('uni',c,rug,tuple(sorted((k,str(v)) for k,v in plus.items())))
        def f():
            plus2=dict(plus)
            sss=plus2.pop('sss',0.);grain=plus2.pop('grain',.25);eg=plus2.pop('eg',.35);vernis=plus2.pop('vernis',0.)
            clair=plus2.pop('clair',None);bosse=plus2.pop('bosse',.8)
            m,p=matiere('Uni')
            n=Noeuds(m)
            pos=n('TexCoord').outputs['Object']
            g=n('TexNoise',Vector=pos,Scale=eg,Detail=5.,Roughness=.65).outputs[0]
            col=n.melange(n.rampe(g,((.3,(0,0,0)),(.7,(1,1,1)))),tuple(x*.68 for x in a),tuple(min(1.,x*1.2) for x in a))
            col=n.melange(n.calcul('MULTIPLY',n.arete(1.3,5.),.55),col,lin(clair) if clair else tuple(min(1.,x*1.3+.14) for x in a))
            col=n.melange(n.creux(8.,1.4),tuple(x*.2 for x in a),col)
            n.vers(Base_Color=col,Roughness=rug,Coat_Weight=vernis,Coat_Roughness=.1,Normal=n.bosse(g,grain,bosse))
            if sss:n.vers(Subsurface_Weight=sss,Subsurface_Radius=(3.,1.6,1.),Subsurface_Scale=1.2)
            return m
        return self._mat(cle,f)

    def lumiere(self,c,force=2.):
        """Corps lumineux uni."""
        def f():
            m,p=matiere('Lumiere',**{'Base Color':(0,0,0,1),'Roughness':1.})
            n=Noeuds(m)
            n.vers(Emission_Color=(*lin(c),1.),Emission_Strength=force)
            return m
        return self._mat(('lum',c,force),f)

    def verre_lampe(self,centre,rayon,coeur='#fff3c8',mi='#ffb347',bord='#a8470e',force=1.5,papier=None):
        """Papier ou albâtre éclairé de l'intérieur : cœur clair, bords ambrés, selon la distance au foyer."""
        m,p=matiere('Lampe')
        n=Noeuds(m)
        pos=n('NewGeometry').outputs['Position']
        d=n('VectorMath',dict(operation='DISTANCE'),i0=pos,i1=tuple(centre)).outputs['Value']
        g=n('TexNoise',Vector=pos,Scale=.10,Detail=4.,Distortion=.6).outputs[0]
        t=n.calcul('ADD',n.calcul('DIVIDE',d,rayon),n.calcul('MULTIPLY',n.calcul('SUBTRACT',g,.5),.55))
        col=n.rampe(t,((.18,lin(coeur)),(.55,lin(mi)),(1.,lin(bord))),'EASE')
        f=n.calcul('MULTIPLY',n.rampe(t,((.15,(1,1,1)),(1.,(.30,.30,.30))),'EASE'),force)
        if papier is not None:
            im,_=papier.finir()
            q=np.dstack([np.asarray(im,np.float32)/255,np.ones((im.size[1],im.size[0]),np.float32)])[::-1]
            i=bpy.data.images.new('Papier',im.size[0],im.size[1])
            i.pixels.foreach_set(np.ascontiguousarray(q).ravel());i.update()
            col=n.melange(1.,col,n('TexImage',dict(image=i,extension='EXTEND'),Vector=n('UVMap').outputs[0]).outputs['Color'],'MULTIPLY')
        n.vers(Base_Color=(0,0,0,1),Roughness=.35,Emission_Color=col,Emission_Strength=f,Coat_Weight=.4,Coat_Roughness=.12)
        return m

    def cristal_mat(self,c='#7fe6d2',profond='#0e6d66',lueur=.5,rug=.08):
        """Cristal d'écho, sel ou ambre : bords clairs, cœur coloré, sans vraie réfraction."""
        def f():
            m,p=matiere('Cristal')
            n=Noeuds(m)
            pos=n('NewGeometry').outputs['Position']
            g=n('TexNoise',Vector=pos,Scale=.09,Detail=5.,Distortion=1.5).outputs[0]
            fr=n('LayerWeight',Blend=.42).outputs['Facing']
            t=n.calcul('ADD',n.calcul('MULTIPLY',fr,.75),n.calcul('MULTIPLY',g,.55))
            col=n.rampe(t,((.30,lin(profond)),(.62,lin(c)),(.98,(.96,1.,.98))))
            col=n.melange(n.calcul('MULTIPLY',n.arete(.9,8.),.8),col,(1.,1.,1.))
            n.vers(Base_Color=col,Roughness=rug,Coat_Weight=1.,Coat_Roughness=.03,Subsurface_Weight=.25,
                   Subsurface_Radius=(2.,3.,3.),Emission_Color=col,Emission_Strength=lueur)
            return m
        return self._mat(('cristal',c,profond,lueur,rug),f)

    def voile_mat(self,c='#dff6f2',opacite=.5,force=.9,bords=False):
        """Vapeur ou verre mince : transparent, plus dense au centre (vapeur) ou aux bords (verre)."""
        def f():
            m,p=matiere('Voile')
            n=Noeuds(m)
            fr=n('LayerWeight',Blend=.5).outputs['Facing']
            t=n.calcul('POWER',fr,1.6) if bords else n.calcul('POWER',n.calcul('SUBTRACT',1.,fr),1.7)
            t=n.calcul('MULTIPLY',t,opacite,True)
            tr=n('BsdfTransparent')
            if bords:
                gl=n('BsdfGlossy',Color=(1,1,1,1),Roughness=.04)
                em=n('Emission',Color=(*lin(c),1),Strength=force)
                co=n('MixShader',Fac=.55,i1=gl.outputs[0],i2=em.outputs[0]).outputs[0]
            else:co=n('Emission',Color=(*lin(c),1),Strength=force).outputs[0]
            x=n('MixShader',Fac=t,i1=tr.outputs[0],i2=co)
            s=[q for q in m.node_tree.nodes if q.type=='OUTPUT_MATERIAL'][0]
            m.node_tree.links.new(x.outputs[0],s.inputs[0])
            return m
        return self._mat(('voile',c,opacite,force,bords),f)

    def nacre_vive(self):
        """Nacre plus claire que celle du kit, pour les pièces légendaires : irisée selon l'angle."""
        def f():
            m,p=matiere('NacreVive')
            n=Noeuds(m)
            pos=n('NewGeometry').outputs['Position']
            g=n('TexNoise',Vector=n('Mapping',Vector=pos,Scale=(1.,1.,2.2)).outputs[0],Scale=.05,Detail=3.,Distortion=2.4).outputs[0]
            fr=n('LayerWeight',Blend=.35).outputs['Facing']
            t=n.calcul('ADD',g,n.calcul('MULTIPLY',fr,.35))
            col=n.rampe(t,((.30,lin('#8fd8d0')),(.42,lin('#f7f1e4')),(.52,lin('#f3c9d6')),(.62,lin('#e9f3ff')),(.74,lin('#a9c6f2')),(.9,lin('#fff6e0'))),'B_SPLINE')
            col=n.melange(n.creux(7.,1.2),n.melange(1.,col,(.30,.32,.42),'MULTIPLY'),col)
            n.vers(Base_Color=col,Roughness=.2,Metallic=.18,Coat_Weight=1.,Coat_Roughness=.05,Normal=n.bosse(g,.25,2.),
                   Emission_Color=col,Emission_Strength=.06)
            return m
        return self._mat('nacre_vive',f)

    # ------------------------------------------------ assemblage
    @contextmanager
    def groupe(self,pos=(0,0,0),rot=(0,0,0),ech=1.):
        """Tout ce qui est créé dans le bloc est tourné, réduit et déplacé d'un seul tenant."""
        avant=set(o.name for o in self.s.collection.objects)
        yield
        M=Matrix.LocRotScale(Vector(pos),Euler([radians(v) for v in rot]),Vector((ech,)*3))
        for o in self.s.collection.objects:
            if o.name not in avant and o.type in ('MESH','CURVE'):o.matrix_basis=M@o.matrix_basis

    def _placer(self,o,pos=(0,0,0),rot=(0,0,0)):
        o.matrix_basis=Matrix.LocRotScale(Vector(pos),Euler([radians(v) for v in rot]),o.scale)
        return o

    def _chanfrein(self,o,b,seg=3,angle=32):
        if b>0:
            x=o.modifiers.new('Chanfrein','BEVEL')
            x.width=b;x.segments=seg;x.limit_method='ANGLE';x.angle_limit=radians(angle)
        return o

    def maille(self,som,faces,mat,pos=(0,0,0),rot=(0,0,0),lisse=True,uv=None,angle=40):
        me=bpy.data.meshes.new('Piece')
        me.from_pydata([tuple(v) for v in som],[],faces)
        me.validate()
        if uv is not None:
            c=me.uv_layers.new(name='UVMap')
            for l in me.loops:c.data[l.index].uv=uv[l.vertex_index]
        if lisse:
            me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
            me.set_sharp_from_angle(angle=radians(angle))
        return self._placer(self._objet('Piece',me,mat),pos,rot)

    def bloc(self,pos,dim,mat,b=1.1,rot=(0,0,0),fuseau=1.,cintre=None):
        """Pièce de bois ou de pierre : boîte chanfreinée centrée en `pos`, plus étroite en haut si fuseau<1."""
        x,y,z=(v/2 for v in dim)
        fx,fy=fuseau if isinstance(fuseau,tuple) else (fuseau,fuseau)
        som=[(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x*fx,-y*fy,z),(x*fx,-y*fy,z),(x*fx,y*fy,z),(-x*fx,y*fy,z)]
        F=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        uv=[(0,0),(1,0),(1,0),(0,0),(0,1),(1,1),(1,1),(0,1)]
        o=self.maille(som,F,mat,pos,rot,uv=uv,angle=30)
        return self._chanfrein(o,min(b,min(dim)*.42))

    def planche_bois(self,pos,dim,ton='chene',b=1.1,rot=(0,0,0),**k):
        """Bloc dont le fil du bois suit la plus grande longueur."""
        return self.bloc(pos,dim,self.bois(ton,max(range(3),key=lambda i:dim[i])),b,rot,**k)

    def tour(self,prof,mat,pos=(0,0,0),rot=(0,0,0),n=56,arc=360.,lisse=0,angle=38,onde=None,uv=(1.,1.)):
        """Tournage : profil ((rayon, hauteur), …). `lisse` arrondit le profil, `onde(a,t)` module le rayon."""
        q=[(max(1e-3,r),z) for r,z in prof]
        if lisse:q=self.courbe(q,lisse)
        ferme=arc>=359.9
        m=n if ferme else n+1
        som,co=[],[]
        s=[0.]
        for a,b in zip(q,q[1:]):s.append(s[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
        for j,(r,z) in enumerate(q):
            for i in range(n+1):
                a=radians(arc)*(i/n-.5)-pi/2
                k=r*(onde(a,s[j]/s[-1]) if onde else 1.)
                som.append((k*cos(a),k*sin(a),z))
                co.append((i/n*uv[0],s[j]/s[-1]*uv[1]))
        F=[]
        for j in range(len(q)-1):
            for i in range(n):
                a=j*(n+1)+i
                F.append((a,a+1,a+n+2,a+n+1))
        o=self.maille(som,F,mat,pos,rot,uv=co,angle=angle)
        bm=bmesh.new();bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        bm.to_mesh(o.data);bm.free()
        return o

    def courbe(self,p,n=6,ferme=False):
        """Catmull-Rom centripète simplifiée, en dimension quelconque."""
        p=[np.array(v,float) for v in p]
        m=len(p)
        sortie=[]
        for i in range(m if ferme else m-1):
            a=p[(i-1)%m] if ferme or i>0 else 2*p[0]-p[1]
            b,c=p[i%m],p[(i+1)%m]
            d=p[(i+2)%m] if ferme or i<m-2 else 2*p[-1]-p[-2]
            for k in range(n):
                t=k/n
                sortie.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)))
        if not ferme:sortie.append(tuple(p[-1]))
        return sortie

    def fil(self,pts,r,mat,ferme=False,lisse=6,plat=None,res=4):
        """Tige, câble ou branche en 3D. `r` : nombre ou profil ((position, rayon), …)."""
        return self.fils([pts],r,mat,ferme,lisse,plat,res)

    def fils(self,lignes,r,mat,ferme=False,lisse=0,plat=None,res=3):
        c=bpy.data.curves.new('Fil','CURVE')
        c.dimensions='3D';c.bevel_depth=1.;c.bevel_resolution=res;c.use_fill_caps=True;c.twist_mode='MINIMUM'
        for i,pts in enumerate(lignes):
            q=self.courbe(pts,lisse,ferme) if lisse and len(pts)>2 else [tuple(p) for p in pts]
            sp=c.splines.new('POLY')
            sp.points.add(len(q)-1)
            for j,v in enumerate(q):
                t=j/max(1,len(q)-1)
                sp.points[j].co=(*v,1.)
                rr=r[i] if isinstance(r,list) else r
                sp.points[j].radius=max(.02,profil(rr,t) if isinstance(rr,tuple) else rr)
            sp.use_cyclic_u=ferme;sp.use_smooth=True
        return self._objet('Fil',c,mat)

    def corde(self,pts,r,mat,pas=None,lisse=8,brins=3,ferme=False):
        """Cordage toronné autour d'un trajet."""
        q=self.courbe(pts,lisse,ferme)
        if ferme:q.append(q[0])
        s=[0.]
        for a,b in zip(q,q[1:]):s.append(s[-1]+math.dist(a,b))
        L=s[-1];pas=pas or r*5.2
        n=max(8,int(L/(r*.55)))
        lignes=[[] for _ in range(brins)]
        nrm=None;j=0
        for i in range(n+1):
            d=L*i/n
            while j<len(s)-2 and s[j+1]<d:j+=1
            t=(d-s[j])/max(1e-6,s[j+1]-s[j])
            a,b=Vector(q[j]),Vector(q[j+1])
            c=a.lerp(b,t);T=(b-a).normalized()
            if nrm is None:nrm=T.orthogonal().normalized()
            nrm=(nrm-T*nrm.dot(T)).normalized()
            B=T.cross(nrm)
            for k in range(brins):
                w=2*pi*(d/pas+k/brins)
                lignes[k].append(tuple(c+(nrm*cos(w)+B*sin(w))*r*.52))
        return self.fils(lignes,r*.60,mat)

    def chaine(self,pts,taille,mat,ep=None,lisse=8):
        """Maillons ovales alternés le long d'un trajet."""
        q=self.courbe(pts,lisse)
        s=[0.]
        for a,b in zip(q,q[1:]):s.append(s[-1]+math.dist(a,b))
        n=max(1,round(s[-1]/(taille*1.25)))
        ep=ep or taille*.17
        for i in range(n):
            d=s[-1]*(i+.5)/n
            j=max(k for k in range(len(s)) if s[k]<=d)
            j=min(j,len(q)-2)
            a,b=Vector(q[j]),Vector(q[j+1])
            c=a.lerp(b,(d-s[j])/max(1e-6,s[j+1]-s[j]))
            R=(b-a).to_track_quat('X','Z').to_matrix().to_4x4()@Matrix.Rotation(pi/2*(i%2)+.3,4,'X')
            o=self.anneau3(taille*.86,taille*.52,ep,mat)
            o.matrix_basis=Matrix.Translation(c)@R
        return n

    def anneau3(self,rx,ry,ep,mat,pos=(0,0,0),rot=(0,0,0),n=40,plat=1.):
        """Tore ovale dans le plan XY local."""
        som,F=[],[]
        m=14
        for i in range(n):
            a=2*pi*i/n
            for j in range(m):
                b=2*pi*j/m
                k=ep*cos(b)
                som.append(((rx+k)*cos(a),(ry+k)*sin(a),ep*plat*sin(b)))
                F.append((i*m+j,((i+1)%n)*m+j,((i+1)%n)*m+(j+1)%m,i*m+(j+1)%m))
        return self.maille(som,F,mat,pos,rot,angle=60)

    def plaque(self,contour,ep,mat,pos=(0,0,0),rot=(90,0,0),trous=(),b=.6,pas=1.6,res=2):
        """Découpe pleine. `contour` en (x, z), y vers le HAUT ; face vers -Y par défaut."""
        c=bpy.data.curves.new('Plaque','CURVE')
        c.dimensions='2D';c.fill_mode='BOTH'
        c.extrude=max(.01,ep/2-b);c.bevel_depth=b;c.bevel_resolution=res;c.offset=-b
        for q in (contour,*trous):
            q=repartir(list(q)+([q[0]] if math.dist(q[0],q[-1])>1e-3 else []),pas)[:-1]
            sp=c.splines.new('POLY')
            sp.points.add(len(q)-1)
            for i,(x,y) in enumerate(q):sp.points[i].co=(x,y,0.,1.)
            sp.use_cyclic_u=True
        tmp=bpy.data.objects.new('Tmp',c)
        self.s.collection.objects.link(tmp)
        bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        me=bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        xs=[p[0] for p in contour];ys=[p[1] for p in contour]
        x0,y0,l,h=min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)
        uv=me.uv_layers.new(name='UVMap') if not me.uv_layers else me.uv_layers[0]
        co=[v.co for v in me.vertices]
        for lp in me.loops:
            v=co[lp.vertex_index];uv.data[lp.index].uv=((v.x-x0)/l,(v.y-y0)/h)
        me.materials.clear()
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        me.set_sharp_from_angle(angle=radians(35))
        return self._placer(self._objet('Plaque',me,mat),pos,rot)

    def nappe(self,f,nu,nv,mat,ep=.6,pos=(0,0,0),rot=(0,0,0),lisse=1,masque=None,uvf=None):
        """Étoffe ou feuille : f(u,v) -> (x,y,z), u et v de 0 à 1 (v=1 en haut de l'image)."""
        som,uv=[],[]
        for j in range(nv+1):
            for i in range(nu+1):
                u,v=i/nu,j/nv
                som.append(f(u,v));uv.append(uvf(u,v) if uvf else (u,v))
        F=[]
        for j in range(nv):
            for i in range(nu):
                if masque and not masque((i+.5)/nu,(j+.5)/nv):continue
                a=j*(nu+1)+i
                F.append((a,a+1,a+nu+2,a+nu+1))
        o=self.maille(som,F,mat,pos,rot,uv=uv,angle=75)
        if ep:
            x=o.modifiers.new('Epaisseur','SOLIDIFY');x.thickness=ep;x.offset=0.
        if lisse:
            x=o.modifiers.new('Lisse','SUBSURF');x.levels=lisse;x.render_levels=lisse
        return o

    def perle(self,pos,r,mat,ech=(1,1,1),rot=(0,0,0),n=32):
        bm=bmesh.new()
        bmesh.ops.create_uvsphere(bm,u_segments=n,v_segments=max(8,n*2//3),radius=r)
        me=bpy.data.meshes.new('Perle')
        for f in bm.faces:f.smooth=True
        bm.to_mesh(me);bm.free()
        o=self._objet('Perle',me,mat)
        o.scale=ech
        return self._placer(o,pos,rot)

    def cristal(self,pos,direction,r,h,mat,n=6,pointe=.34,base=.75):
        """Prisme à pointe facettée, planté en `pos`."""
        som=[(0,0,-r*.3)]
        a0=self.alea.uniform(0,1)
        for z,k in ((0,base),(h*(1-pointe),1.)):
            for i in range(n):
                a=2*pi*(i+a0)/n
                g=r*k*(1+.12*sin(i*2.3+a0*9))
                som.append((g*cos(a),g*sin(a),z+(0 if z==0 else self.alea.uniform(-.06,.06)*h)))
        som.append((self.alea.uniform(-.15,.15)*r,self.alea.uniform(-.15,.15)*r,h))
        F=[(0,1+(i+1)%n,1+i) for i in range(n)]
        F+=[(1+i,1+(i+1)%n,1+n+(i+1)%n,1+n+i) for i in range(n)]
        F+=[(1+n+i,1+n+(i+1)%n,2*n+1) for i in range(n)]
        o=self.maille(som,F,mat,lisse=False)
        o.matrix_basis=Matrix.Translation(pos)@Vector(direction).to_track_quat('Z','Y').to_matrix().to_4x4()
        return self._chanfrein(o,min(.5,r*.08),1,12)

    def gemme3(self,pos,r,mat,n=8,etire=1.,rot=(0,0,0),serti=None):
        """Pierre taillée, table vers -Y, avec sertissure facultative."""
        som=[(0,0,.42*r)]
        for k,z,d in ((.55,.42,0),(1.,.08,.5),(1.,-.08,.5)):
            som+=[(r*k*cos(2*pi*(i+d)/n),r*k*sin(2*pi*(i+d)/n),z*r) for i in range(n)]
        som.append((0,0,-.8*r))
        F=[(0,1+i,1+(i+1)%n) for i in range(n)]
        for a in range(n):
            b=(a+1)%n
            F+=[(1+a,1+n+a,1+b),(1+b,1+n+a,1+n+b),(1+n+a,1+2*n+a,1+2*n+b,1+n+b),(1+2*n+a,3*n+1,1+2*n+b)]
        o=self.maille(som,F,mat,lisse=False)
        o.scale=(1,etire,1)
        self._placer(o,pos,(rot[0]+90,rot[1],rot[2]))
        if serti:
            t=self.anneau3(r*1.04,r*1.04*etire,r*.17,serti)
            self._placer(t,pos,(rot[0]+90,rot[1],rot[2]))
        return o

    def etoile3(self,pos,rayons,creux,mat,rot=(0,0,0),relief=None,tourne=0.):
        """Rose des vents à facettes, tournée vers -Y."""
        n=len(rayons);h=relief or creux*.55
        som=[(0,0,h)]
        for i,r in enumerate(rayons):
            a=radians(90+tourne-360*i/n);b=radians(90+tourne-360*(i+.5)/n)
            som+=[(r*cos(a),r*sin(a),0),(creux*cos(b),creux*sin(b),0)]
        k=len(som)
        som.append((0,0,-h*.6))
        F=[(0,1+(i+1)%(2*n),1+i) for i in range(2*n)]+[(k,1+i,1+(i+1)%(2*n)) for i in range(2*n)]
        return self.maille(som,F,mat,pos,(rot[0]+90,rot[1],rot[2]),lisse=False)

    def organique(self,capsules,mat,voxel=1.1,lissage=6,pos=(0,0,0),rot=(0,0,0),detail=None):
        """Sculpture : chaînes de boules (x,y,z,r[,ex,ey,ez]) fondues par remaillage puis lissées."""
        bm=bmesh.new()
        for c in capsules:
            pts=[np.array(p if len(p)==7 else (*p,1,1,1),float) for p in c]
            suite=[pts[0]]
            for a,b in zip(pts,pts[1:]):
                d=np.linalg.norm(b[:3]-a[:3]);k=max(1,int(d/(max(.6,min(a[3],b[3]))*.38)))
                suite+=[a+(b-a)*(i+1)/k for i in range(k)]
            for p in suite:
                M=Matrix.LocRotScale(Vector(p[:3]),None,Vector(p[4:7]))
                bmesh.ops.create_icosphere(bm,subdivisions=2,radius=float(p[3]),matrix=M)
        me=bpy.data.meshes.new('Corps')
        bm.to_mesh(me);bm.free()
        o=self._objet('Corps',me,mat)
        x=o.modifiers.new('Fondre','REMESH');x.mode='VOXEL';x.voxel_size=voxel;x.use_smooth_shade=True
        x=o.modifiers.new('Lisser','SMOOTH');x.iterations=lissage;x.factor=.5
        if detail:
            t=bpy.data.textures.new('Relief','CLOUDS');t.noise_scale=detail[0]
            x=o.modifiers.new('Relief','DISPLACE');x.texture=t;x.strength=detail[1];x.mid_level=.5
        return self._placer(o,pos,rot)

    def plume3(self,base,pointe,larg,mat,courbure=6.,nue=.22,tige=None,face=(0,-1,0),dents=5,nu=10,nv=44,graine=2,r=.9):
        """Plume : rachis courbe, barbes en nappe creusée, encoches irrégulières."""
        a,b=Vector(base),Vector(pointe)
        T=(b-a);L=T.length;T.normalize()
        F=Vector(face);S=T.cross(F).normalized();F=S.cross(T).normalized()
        al=random.Random(graine)
        coupes=[(al.uniform(.12,.95),al.choice((-1,1)),al.uniform(.25,.7)) for _ in range(dents)]
        def axe(t):return a+T*(L*t)+S*(courbure*sin(pi*t*.9))
        def f(u,v):
            t=nue+(1-nue)*v
            s=u*2-1
            w=larg/2*(sin(pi*min(1.,v*1.02+.015))**.55)*(1.-.30*v)*(1. if s>0 else .72)
            for c,k,p in coupes:
                if s*k>0:w*=1-p*math.exp(-((v-c)/.012)**2)*abs(s)
            q=axe(t+abs(s)*w/L*.75)
            return tuple(q+S*(s*w)+F*(w*.25*(1-s*s)+.4*sin(v*60+abs(s)*9)*abs(s)))
        self.nappe(f,nu,nv*2,mat,ep=.35,lisse=0)
        self.fil([tuple(axe(t)+F*(.9*larg*.125+.3)) for t in np.linspace(0,.97,16)],((0,r),(.3,r*.85),(1,r*.2)),tige or self.uni('#f3e6c4',.35),lisse=3)
        return axe

    def flamme(self,pos,h,r=None,mat=None,halo=True,penche=0.):
        """Flamme en goutte, cœur clair, avec son halo."""
        r=r or h*.24
        ext=mat or self.verre_lampe((pos[0],pos[1],pos[2]+h*.25),h*.62,'#fff6cf','#ffb52e','#f0500c',2.6)
        som=[(r*k*(1+0*penche),h*z) for k,z in ((.02,0),(.62,.07),(1.,.24),(.86,.42),(.5,.64),(.2,.85),(.01,1.))]
        o=self.tour(som,ext,pos,lisse=5,n=20)
        if penche:o.rotation_euler=(0,radians(penche),0)
        if halo:self.halo((pos[0],pos[1],pos[2]+h*.35),h*1.9,'#ff9a3c',.55)
        return o

    def halo(self,pos,r,c='#ffb454',force=.5):
        """Lueur ajoutée à l'étalonnage, autour d'un point de la scène."""
        self.halos.append((Vector(pos),r,lin(c),force,len(self.s.collection.objects)))

    # ------------------------------------------------ pièces composées
    def clous(self,pts,r,mat=None,vers=(0,-1,0)):
        for p in pts:self.perle(p,r,mat or self.or_,n=16)

    def gland(self,pos,h,l,mat,tete=None,brins=26):
        """Gland de soie : perle, ligature et fils."""
        x,y,z=pos;t=tete or self.or_;r=l/2
        self.perle((x,y,z-r*.5),r*.55,t,n=20)
        self.tour([(r*.2,0),(r*.62,-r*.25),(r*.5,-r*.9),(r*.66,-r*1.05),(r*.5,-r*1.2)],t,(x,y,z-r*.7),lisse=3,n=20)
        L=[]
        for i in range(brins):
            a=2*pi*i/brins*2.4;k=(i/brins)**.5
            c,s=cos(a)*k,sin(a)*k
            b=z-h+self.alea.uniform(0,h*.05)
            L.append([(x+c*r*.42,y+s*r*.42,z-r*1.7),(x+c*r*.95,y+s*r*.95,z-r*1.7-(h-r*1.7)*.35),(x+c*r*1.02,y+s*r*1.02,b)])
        self.fils(L,((0,r*.13),(.8,r*.17),(1,r*.08)),mat,lisse=4,res=1)

    def lierre(self,pts,r,mat,feuille,n=10,taille=6.,graine=4):
        """Tige garnie de feuilles."""
        al=random.Random(graine)
        q=self.courbe(pts,10)
        self.fil(pts,r,mat,lisse=8)
        for i in range(n):
            p=Vector(q[int((i+.6)/n*(len(q)-1))])
            self.feuille(p,(al.uniform(-1,1),al.uniform(-1,.3),al.uniform(-.2,.9)),taille*al.uniform(.75,1.2),feuille)

    def feuille(self,pos,vers,L,mat,larg=.42,creux=.18,face=None):
        T=Vector(vers).normalized();F=Vector(face or (0,-.8,.6))
        S=T.cross(F)
        if S.length<.05:S=T.orthogonal()
        S.normalize();F=S.cross(T)
        p=Vector(pos)
        def f(u,v):
            s=u*2-1;w=L*larg*sin(pi*min(1,v**.75))**.9
            return tuple(p+T*(L*v)+S*(s*w)+F*(abs(s)*w*creux*2-L*.22*v*v))
        return self.nappe(f,4,8,mat,ep=.35,lisse=1)

    def livre(self,L,H,E,couv,tranche=None,dos=3,or_=None,coins=True,pos=(0,0,0),rot=(0,0,0),fermoir=False,plat=None):
        """Livre fermé debout : plat vers -Y, dos à gauche (-X), centré."""
        or_=or_ or self.or_
        pages=tranche or self.papier_tranche()
        with self.groupe(pos,rot):
            c=max(1.2,E*.09)
            self.bloc((c*.6,0,0),(L-c*1.6,E-2*c,H-5),pages,.5)
            for s in (-1,1):
                o=self.bloc((0,s*(E/2-c/2),0),(L,c,H),plat if (plat and s<0) else couv,.7)
            self.tour([(E/2,-H/2),(E/2,H/2)],couv,(-L/2+.4,0,0),(0,0,-90),arc=180,n=20)
            self.tour([(E/2-c,-H/2),(E/2-c,H/2)],couv,(-L/2+.4,0,0),(0,0,-90),arc=180,n=20)
            for i in range(dos):
                z=-H/2+H*(i+1)/(dos+1)
                self.fil([(-L/2+.4,-E/2-.2,z),(-L/2-E*.36,-E*.36,z),(-L/2-E/2-.3,0,z),(-L/2-E*.36,E*.36,z),(-L/2+.4,E/2+.2,z)],1.,or_,lisse=5)
            if coins:
                k=min(L,H)*.17
                for sx,sz in ((1,1),(1,-1),(-1,1),(-1,-1)):
                    q=[(0,0),(-sx*k,0),(-sx*k*.42,-sz*k*.42),(0,-sz*k)]
                    if sx*sz<0:q=q[::-1]
                    self.plaque([(sx*L/2+sx*.5+a,sz*H/2+sz*.5+b) for a,b in q],1.5,or_,(0,-E/2-.25,0),b=.45,pas=2.)
            if fermoir:
                for z in ((-H*.24,H*.24) if fermoir==2 else (0,)):
                    self.fil([(L/2-L*.16,-E/2-.9,z),(L/2+.6,-E/2-.6,z),(L/2+1.4,0,z),(L/2+.6,E/2+.6,z)],1.7,or_,lisse=5)
                    self.perle((L/2-L*.16,-E/2-1.2,z),2.6,or_)

    def corail(self,racines,mat,niveaux=3,graine=12,voxel=.8):
        """Touffe de corail : `racines` = ((x,y,z),(dx,dy,dz),longueur,rayon), …"""
        al=random.Random(graine);C=[]
        def pousse(p,d,l,r,niv):
            e=tuple(p[k]+d[k]*l for k in range(3))
            m=tuple((p[k]+e[k])/2+al.uniform(-.08,.08)*l for k in range(3))
            C.append([(*p,r),(*m,r*.82),(*e,r*.80)])
            if not niv:C.append([(*e,r*1.08)]);return
            T=Vector(d);S=T.orthogonal().normalized();S.rotate(Matrix.Rotation(al.uniform(0,2*pi),3,T))
            for s in (-1,1):
                w=al.uniform(.40,.72)*s
                pousse(e,tuple((T*cos(w)+S*sin(w)).normalized()),l*al.uniform(.62,.84),r*.76,niv-1)
        for p,d,l,r in racines:pousse(p,tuple(Vector(d).normalized()),l,r,niveaux)
        return self.organique(C,mat,voxel,2)

    def papier_tranche(self):
        """Tranche de pages : fines lignes parallèles au plat."""
        def f():
            m,p=matiere('Tranche')
            n=Noeuds(m)
            o=n('TexCoord').outputs['Object']
            t=n('TexNoise',Vector=n('Mapping',Vector=o,Scale=(.03,3.2,.03)).outputs[0],Scale=1.,Detail=3.).outputs[0]
            col=n.rampe(t,((.35,lin('#8d6a42')),(.55,lin('#e3c999')),(.7,lin('#f7e8c6'))))
            col=n.melange(n.creux(5.,1.2),lin('#4a2f18'),col)
            n.vers(Base_Color=col,Roughness=.8,Normal=n.bosse(t,.5,.6))
            return m
        return self._mat('tranche',f)

    def parchemin(self,w=512,h=512,ton='#dcbd86',graine=5):
        t=Toile(w,h,ton,graine)
        return t


# ================================================================ Studio et étalonnage
def studio(cote,echantillons,fils):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    c=s.cycles
    c.device='CPU';c.samples=echantillons;c.use_adaptive_sampling=True;c.adaptive_threshold=.02
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.max_bounces=5;c.diffuse_bounces=2;c.glossy_bounces=3;c.transmission_bounces=2;c.filter_width=1.2
    c.caustics_reflective=False;c.caustics_refractive=False;c.sample_clamp_indirect=4.
    s.render.threads_mode='FIXED';s.render.threads=fils
    s.render.film_transparent=True
    s.render.resolution_x=s.render.resolution_y=cote
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='OPEN_EXR'
    s.render.image_settings.color_mode='RGBA'
    s.render.image_settings.color_depth='16'
    s.view_settings.view_transform='Standard'
    w=bpy.data.worlds.new('Studio');s.world=w
    w.use_nodes=True
    A=w.node_tree;A.nodes.clear()
    so,fo,ra,co,sp,bo=(A.nodes.new('ShaderNode'+x) for x in ('OutputWorld','Background','ValToRGB','TexCoord','SeparateXYZ','MapRange'))
    bo.inputs['From Min'].default_value=-1.
    for a,b in ((co.outputs['Generated'],sp.inputs[0]),(sp.outputs['Z'],bo.inputs['Value']),(bo.outputs['Result'],ra.inputs['Fac']),
                (ra.outputs['Color'],fo.inputs['Color']),(fo.outputs[0],so.inputs[0])):A.links.new(a,b)
    # Reflets : sol brun chaud, horizon sombre, ciel d'atelier doré.
    e=ra.color_ramp.elements
    e[0].position,e[0].color=0.,(.26,.15,.09,1)
    e[1].position,e[1].color=1.,(.50,.46,.42,1)
    for pos,c in ((.34,(.10,.055,.035,1)),(.47,(.03,.026,.03,1)),(.56,(.05,.05,.06,1)),(.70,(.32,.28,.24,1)),(.80,(.62,.54,.44,1)),(.90,(.30,.28,.27,1))):e.new(pos).color=c
    return s


def cadrer(s,az,el,focale,marge=1.12):
    """Caméra en perspective douce, ajustée aux sommets de toutes les pièces."""
    vl=bpy.context.view_layer;vl.update()
    dg=bpy.context.evaluated_depsgraph_get()
    P=[]
    for o in s.collection.objects:
        if o.type not in ('MESH','CURVE'):continue
        e=o.evaluated_get(dg);me=e.to_mesh()
        if me is None or not len(me.vertices):continue
        v=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',v)
        v=v.reshape(-1,3);M=np.array(e.matrix_world)
        P.append(v@M[:3,:3].T+M[:3,3]);e.to_mesh_clear()
    P=np.concatenate(P)
    centre=(P.max(0)+P.min(0))/2
    a,b=radians(az),radians(el)
    d=np.array((sin(a)*cos(b),-cos(a)*cos(b),sin(b)))
    droite=np.array((cos(a),sin(a),0.));haut=np.cross(d,droite)
    taille=np.linalg.norm(P.max(0)-P.min(0))
    D=taille*focale/36.
    cam=bpy.data.cameras.new('Vue');cam.sensor_width=36.
    o=bpy.data.objects.new('Vue',cam);s.collection.objects.link(o);s.camera=o
    for _ in range(4):
        q=P-centre
        x,y,z=q@droite,q@haut,D-q@d
        u,v=x/z,y/z
        centre=centre+droite*((u.max()+u.min())/2*D)+haut*((v.max()+v.min())/2*D)
    q=P-centre
    x,y,z=q@droite,q@haut,D-q@d
    etendue=max(np.ptp(x/z),np.ptp(y/z))
    cam.lens=36./(etendue*marge)
    cam.clip_end=D*4;cam.clip_start=D*.05
    M=Matrix((droite,haut,d)).transposed().to_4x4()
    M.translation=Vector(centre+d*D)
    o.matrix_world=M
    return Vector(centre),droite,haut,d,taille


def eclairer_studio(s,centre,droite,haut,d,force=1.,contre=1.,chaud=1.):
    """Clef chaude à gauche, contre-jours froids des deux côtés, rebond ambré."""
    def panneau(dir_,taille,en,c):
        l=bpy.data.lights.new('Panneau','AREA');l.shape='RECTANGLE'
        l.size,l.size_y=taille;l.energy=en*1e6;l.color=c
        o=bpy.data.objects.new('Panneau',l)
        v=Vector(droite*dir_[0]+haut*dir_[1]+d*dir_[2]).normalized()
        o.location=centre+v*1500
        o.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
        o.visible_camera=False
        s.collection.objects.link(o)
    panneau((-.85,1.15,.95),(700,560),29.*force*chaud,(1.,.90,.76))
    panneau((.55,.25,1.25),(1300,900),4.2*force,(1.,.86,.72))
    panneau((1.15,.55,-.75),(300,1300),26.*contre,(.52,.86,1.))
    panneau((-1.1,.45,-1.35),(260,1200),13.*contre,(.45,.95,.92))
    panneau((.1,1.5,-.65),(1300,300),12.*contre,(1.,.93,.84))
    panneau((-.1,-1.2,.55),(1400,300),3.2*force,(1.,.62,.36))


def charger(f):
    b=bpy.data.images.load(str(f),check_existing=False)
    w,h=b.size
    a=np.empty(w*h*4,np.float32);b.pixels.foreach_get(a)
    bpy.data.images.remove(b)
    return a.reshape(h,w,4)[::-1].copy()


def reduire(c,cote,cible,cadre):
    """Recadre et réduit en alpha prémultiplié ; `cadre` = (x0,y0,x1,y1) de l'objet dans l'image."""
    x0,y0,x1,y1=cadre
    e=max(x1-x0,y1-y0)/cible
    cx,cy=(x0+x1)/2,(y0+y1)/2
    r=e*cote/2
    boite=(cx-r,cy-r,cx+r,cy+r)
    m=int(math.ceil(max(0,-min(boite[0],boite[1]),max(boite[2]-c.shape[1],boite[3]-c.shape[0]))))+2
    plan=[]
    for i in range(4):
        im=Image.fromarray(np.pad(c[...,i],m).astype(np.float32))
        plan.append(np.asarray(im.resize((cote,cote),Image.LANCZOS,box=tuple(v+m for v in boite))))
    return np.dstack(plan)


def etalonner(exr,halos,cote=256,part=.86,expo=1.,ombre=.42):
    """Du rendu linéaire à l'icône : halos, courbe douce, micro-contraste, cadrage à 86 %."""
    c=exr.astype(np.float32)
    h,w=c.shape[:2]
    a=np.clip(c[...,3],0,1)
    lum=c[...,:3]*expo
    # Débordement naturel des parties très lumineuses.
    vif=np.maximum(lum-1.05,0)
    ech=w/512
    bloom=sum(np.dstack([flou(vif[...,i],r*ech) for i in range(3)])*k for r,k in ((3.,.30),(11.,.34),(30.,.30)))
    lum=lum+bloom
    alpha=np.maximum(a,np.clip(bloom.max(2)*1.1,0,1)*.9)
    y,x=np.mgrid[0:h,0:w].astype(np.float32)
    for (px,py),r,col,force in halos:
        d=np.hypot(x-px,y-py)/r
        g=(np.exp(-(d*2.1)**2)*.55+np.exp(-(d*1.05)**2)*.45)*np.clip(1.6-d,0,1)*force
        g=np.clip(g,0,1)
        dehors=1-a
        lum=lum+np.array(col,np.float32)*(g*(dehors*1.25+a*.22))[...,None]
        alpha=np.maximum(alpha,a+dehors*np.clip(g*.95,0,1))
    s=np.maximum(alpha,1e-5)[...,None]
    k=lum/s
    # Épaule : garde la teinte des hautes lumières au lieu de les écrêter.
    m=k.max(2,keepdims=True)
    cible=np.where(m<.62,m,.62+.38*(1-np.exp(-(m-.62)/.52)))
    teinte=k/np.maximum(m,1e-6)*cible
    blanc=np.clip((m-1.2)/3.2,0,1)*.55
    k=np.clip(teinte+(cible-teinte)*blanc,0,1)
    k=np.where(k<=.0031308,k*12.92,1.055*np.maximum(k,1e-6)**(1/2.4)-.055)
    ys,xs=np.where(a>.35)
    if not len(ys):raise ValueError('Image vide')
    cadre=(xs.min(),ys.min(),xs.max()+1,ys.max()+1)
    r=reduire(np.dstack([k*alpha[...,None],alpha]),cote,cote*part,cadre)
    obj=reduire(np.dstack([a]*4),cote,cote*part,cadre)[...,3]
    al=np.clip(r[...,3],0,1)
    k=np.clip(r[...,:3]/np.maximum(al,1e-4)[...,None],0,1)
    # Le halo meurt avant le bord du carré.
    i=np.arange(cote);b=np.clip(np.minimum(i,cote-1-i)/(cote*.085),0,1);b=b*b*(3-2*b)
    d=np.clip((np.hypot(i[:,None]-(cote-1)/2,i[None,:]-(cote-1)/2)/(cote/2)-.62)/.40,0,1);rond=1-d*d*(3-2*d)
    al=np.maximum(al*rond*b[:,None]*b[None,:],np.clip(obj,0,1)*np.minimum(al,1))
    # Micro-contraste, puis légère saturation.
    q=cote/256
    for sig,f in ((5.*q,.24),(.8*q,.55)):
        base=np.dstack([flou(k[...,i]*al,sig) for i in range(3)])/np.maximum(flou(al,sig),1e-3)[...,None]
        k=np.clip(k+(k-base)*f,0,1)
    g=(k@np.array((.3,.59,.11),np.float32))[...,None]
    k=np.clip(g+(k-g)*1.12,0,1)
    # Volume : le haut prend la lumière, le bas s'assombrit doucement.
    yy=(np.arange(cote)/cote-.5)[:,None,None]
    k=np.clip(k*(1.03-.16*yy),0,1)
    f=np.zeros((cote,cote,4),np.float32)
    o=np.roll(flou(np.clip(obj,0,1),3.*q),int(round(2.2*q)),0)*ombre*(1-al)
    af=al+o
    f[...,:3]=(k*al[...,None]+np.array((2,6,9),np.float32)/255*o[...,None])/np.maximum(af,1e-5)[...,None]
    f[...,3]=np.where(af<.012,0,af)
    dilater(f)
    return Image.fromarray((np.clip(f,0,1)*255+.5).astype(np.uint8),'RGBA')


def fabriquer(nom,dossier,cote,qualite,fils=2):
    r=RECETTES[nom]
    s=studio(cote,qualite,fils)
    a=Foyer(s,abs(hash_stable(nom))%9999)
    r['dessin'](a)
    c,dr,ha,d,taille=cadrer(s,r['az'],r['el'],r['focale'])
    eclairer_studio(s,c,dr,ha,d,r.get('force',1.),r.get('contre',1.),r.get('chaud',1.))
    f=Path(dossier)/'brut'/(nom+'.exr')
    f.parent.mkdir(parents=True,exist_ok=True)
    s.render.filepath=str(f)
    bpy.ops.render.render(write_still=True)
    from bpy_extras.object_utils import world_to_camera_view
    halos=[]
    for p,ray,col,force,_ in a.halos:
        q=world_to_camera_view(s,s.camera,p);q2=world_to_camera_view(s,s.camera,p+Vector(dr)*ray)
        halos.append(((q.x*cote,(1-q.y)*cote),abs(q2.x-q.x)*cote,col,force))
    np.save(f.with_suffix('.npy'),np.array(halos,dtype=object),allow_pickle=True)
    return finir_icone(nom,dossier)


def finir_icone(nom,dossier):
    r=RECETTES[nom]
    f=Path(dossier)/'brut'/(nom+'.exr')
    halos=np.load(f.with_suffix('.npy'),allow_pickle=True)
    return etalonner(charger(f),halos,expo=r.get('expo',1.),ombre=r.get('ombre',.42))


def hash_stable(t):
    v=7
    for c in t:v=(v*131+ord(c))%1000003
    return v


def planche_contact(noms,dossier,fichier,cote=150,petit=48,colonnes=10,etiquettes=True):
    """Contrôle sur laque #04121B : chaque icône en grand, puis à 48 px."""
    L=(len(noms)+colonnes-1)//colonnes
    pas_y=cote+petit+(26 if etiquettes else 12)
    im=Image.new('RGB',(colonnes*(cote+12)+12,L*pas_y+12),(4,18,27))
    d=ImageDraw.Draw(im)
    for i,n in enumerate(noms):
        x,y=12+(i%colonnes)*(cote+12),12+(i//colonnes)*pas_y
        f=Path(dossier)/(n+'.png')
        if not f.exists():continue
        g=Image.open(f).convert('RGBA')
        for t,dx,dy in ((cote,0,0),(petit,(cote-petit)//2,cote+2)):
            v=g.convert('RGBa').resize((t,t),Image.LANCZOS).convert('RGBA')
            im.paste(v,(x+dx,y+dy),v)
        if etiquettes:d.text((x,y+cote+petit+4),n[:24],fill=(120,150,155))
    im.save(fichier)


# ================================================================ Recettes : mobilier
def toile_vague(fond='#1d5a5c',bord='#e2b862',large=256,haut=512,cadre=6,k=.95,ombre='#123c40',graine=5):
    """Étoffe sarcelle brodée de la crête d'Oréa : la signature du mobilier."""
    t=Toile(large,haut,fond,graine)
    g=t.bruit(16)
    a=np.asarray(t.im,np.float32)*(.80+.38*g)[...,None]
    t.im=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
    if cadre:
        t.cadre(cadre,2.,bord,1);t.cadre(cadre+4.4,.8,bord,.9)
    t.vague(50,50,k,'#efd08a',ombre)
    return t


def pied_tourne(a,x,y,h,r,mat,z=0.):
    a.tour([(r*.7,0),(r*.95,h*.04),(r*.6,h*.10),(r*.72,h*.18),(r*1.1,h*.55),(r*.78,h*.72),(r*1.15,h*.78),(r*.8,h*.84),(r*1.1,h*.90),(r*1.1,h)],mat,(x,y,z),lisse=3,n=24)


@objet('rib_chest',az=-34,el=22)
def rib_chest(a):
    # Caisse de strates cerclée de trois côtes, comme une cage thoracique.
    st=a.pierre('sable',.16,.12)
    bo=a.bois('noyer',0)
    L,P,H=96,58,38
    a.bloc((0,0,H/2+5),(L-6,P-4,H-4),st,2.)
    for z in (8,H+3):
        a.bloc((0,-P/2+1,z),(L,5,7),bo,1.4);a.bloc((0,P/2-1,z),(L,5,7),bo,1.4)
        for s in (-1,1):a.bloc((s*(L/2-1),0,z),(5,P,7),a.bois('noyer',1),1.4)
    for sx in (-1,1):
        for sy in (-1,1):a.bloc((sx*(L/2-1),sy*(P/2-1),H/2+4),(8,8,H+6),a.bois('noyer',2),1.8)
    # Couvercle bombé en douelles.
    n=9;R=P/2
    for i in range(n):
        t=pi*(i+.5)/n
        a.bloc((0,-cos(t)*(R-1),H+8+sin(t)*23),(L-4,R*pi/n*.98,5.5),bo,1.1,(degres(math.atan2(cos(t)*23,sin(t)*R)) if False else (t-pi/2)*-1*180/pi*-1,0,0))
    a.tour([(.1,0),(R-3,0)],a.pierre('sable',.16,.12),(0,0,0),n=8)
    for s in (-1,1):
        q=[(-R+2,H+7)]+[(-cos(pi*i/16)*(R-2),H+7+sin(pi*i/16)*23) for i in range(17)]
        a.plaque([(-p[0],p[1]) for p in q[::-1]],3,st,(s*(L/2-4),0,0),(90,0,90))
    # Côtes en bronze vieilli.
    for x in (-L*.33,0,L*.33):
        q=[(x,-P/2-2.5,4),(x,-P/2-3.5,H*.55),(x,-P/2-3,H+6)]
        q+=[(x,-cos(pi*i/10)*(R+2.4),H+8+sin(pi*i/10)*26.5) for i in range(1,10)]
        q+=[(x,P/2+3,H+6),(x,P/2+3,8)]
        a.fil(q,((0,1.2),(.12,3.),(.5,2.5),(.9,3),(1,1.2)),a.bronze,lisse=4)
    a.clous([(x+dx,-P/2-3.4,z) for x in (-L*.33,L*.33) for dx,z in ((0,12),(0,30))],2.4,a.or_)
    # Moraillon.
    a.plaque([(-8,-9),(8,-9),(9,2),(5,11),(0,14),(-5,11),(-9,2)][::1],4,a.or_,(0,-P/2-5,H+3),b=1.)
    a.perle((0,-P/2-8,H+4),3.2,a.jade)
    a.anneau3(5,6.2,1.2,a.or_,(0,-P/2-8.5,H-9),(90,0,0))


def degres(x):return x*180/pi


@objet('table_coral',az=-33,el=24)
def table_coral(a):
    # Plateau d'ivoire bordé d'or sur quatre branches de corail.
    co=a.uni('#d8624f',.42,sss=.2,grain=.5,eg=.5,clair='#ffd3bf',vernis=.35)
    L,P,H=104,62,50
    t=Toile(768,460,'#e4d3ae',7);t.vieillir('#8a6237',.35,2)
    t.cadre(6,1.3,'#c79a4d',1);t.cadre(9,.5,'#c79a4d',1)
    for sx in (1,-1):t.vague(50+sx*31,50,.42,'#c4675a','#efe2c2',0,sx)
    t.rond(50,50,17,'#cfa25a',1,.9);t.rond(50,50,13,'#c4675a');t.rond(50,50,10.5,'#ead9b6')
    for i in range(8):
        w=pi*i/4;t.trait([(50+cos(w)*3*.6,50+sin(w)*3),(50+cos(w)*9*.6,50+sin(w)*9)],1.4,'#cfa25a',1)
    q=[(x*L/2,y*P/2) for x,y in ((-1,-.62),(-.86,-1),(.86,-1),(1,-.62),(1,.62),(.86,1),(-.86,1),(-1,.62))]
    a.plaque(q,5,a.peint(t,.42,.4,.0,vernis=.5),(0,0,H),(0,0,0),b=1.4)
    a.plaque([(x*1.02,y*1.03) for x,y in q],4.,a.bois('noyer',0),(0,0,H-4.2),(0,0,0),b=1.4)
    a.fil([(x*1.01,y*1.015,H-1.2) for x,y in q],.9,a.or_,True,0)
    al=random.Random(12)
    for sx in (-1,1):
        for sy in (-1,1):
            C=[]
            def branche(p,d,l,r,niv):
                e=tuple(p[k]+d[k]*l for k in range(3))
                m=tuple((p[k]+e[k])/2+al.uniform(-1.4,1.4) for k in range(3))
                C.append([(*p,r),(*m,r*.8),(*e,r*.8)])
                if not niv:C.append([(*e,r*1.05)]);return
                for s in (-1,1):
                    w=al.uniform(.45,.8)*s
                    dd=Vector((d[0]+cos(1.2*niv+sx)*sin(w)*1.1,d[1]+sin(1.2*niv+sy)*sin(w)*.8,d[2]*.9+.25)).normalized()
                    branche(e,dd,l*al.uniform(.62,.8),r*.74,niv-1)
            branche((sx*36,sy*19,0),Vector((sx*.10,sy*.05,1)).normalized(),17,3.2,3)
            branche((sx*36,sy*19,0),Vector((-sx*.75,-sy*.1,.72)).normalized(),13,2.5,2)
            branche((sx*36,sy*19,0),Vector((sx*.55,-sy*.5,.8)).normalized(),11,2.2,2)
            C.append([(sx*36,sy*19,0,4.2),(sx*37,sy*19.6,17,3.1),(sx*35,sy*19,34,2.9),(sx*37,sy*19,45,3.4)])
            C.append([(sx*36,sy*19,1,6.4,1,1,.45)])
            a.organique(C,co,.9,2)
    a.perle((30,-20,H+4.4),4.2,a.nacre_vive())
    a.tour([(.1,1),(6,1),(9.5,3.6),(10,4.4),(8.6,4),(5.4,2),(.1,2)],a.bronze,(30,-20,H+1.4),n=32)


def coussin(a,pos,dim,mat,rot=(0,0,0),gonfle=1.,passe=None):
    """Coussin rembourré aux coins pincés."""
    x,y,z=(v/2 for v in dim)
    def f(s):
        def g(u,v):
            p,q=u*2-1,v*2-1
            k=(max(0.,(1-abs(p)**3.2)*(1-abs(q)**3.2)))**.5*gonfle
            c=1-.05*(1-abs(p*q))
            return (p*x*c*(1-.05*(1-p*p)*0),q*y*c,s*z*k)
        return g
    with a.groupe(pos,rot):
        a.nappe(f(1),16,16,mat,ep=0)
        a.nappe(lambda u,v:f(-1)(1-u,v),16,16,mat,ep=0)
        q=[]
        for p0,p1 in (((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))):
            for i in range(8):
                p,r=p0[0]+(p1[0]-p0[0])*i/8,p0[1]+(p1[1]-p0[1])*i/8
                c=1-.05*(1-abs(p*r));q.append((p*x*c,r*y*c,0))
        a.fil(q,min(1.1,z*.2),passe or a.or_,True,2)


@objet('astral_chair',az=-36,el=17)
def astral_chair(a):
    # Dossier en disque céleste, accoudoirs en croissant, velours indigo.
    bo=a.bois('noyer',2);bx=a.bois('noyer',0);by=a.bois('noyer',1)
    ve=a.tissu('#34457f','#0c1230',.8,.6)
    R=27
    for sx in (-1,1):
        a.fil([(sx*24,-22,0),(sx*25,-23,14),(sx*23,-22,33)],((0,2.2),(.6,3.4),(1,3.)),bo,lisse=6)
        a.fil([(sx*23,24,0),(sx*21,22,16),(sx*20,20,40),(sx*16,22,58)],((0,2.4),(1,3.)),bo,lisse=6)
        a.perle((sx*24,-22,1.6),3.,a.or_)
    a.bloc((0,0,31),(52,48,6.5),bx,1.8)
    a.fil([(-26,-24.6,31),(26,-24.6,31)],.9,a.or_,lisse=0)
    coussin(a,(0,-1,37.5),(47,45,13),ve)
    # Disque du dossier : constellation brodée et couronne d'or.
    t=Toile(512,512,'#26356b',9)
    g=t.bruit(18);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.65+.7*g)[...,None],0,255).astype(np.uint8))
    pts=[(26,40),(38,28),(52,34),(66,24),(76,40),(68,56),(50,62),(32,70),(26,40)]
    t.trait(pts,.7,'#e7c678',1)
    for x,y in pts:t.rond(x,y,2.1,'#ffe9b0',1)
    al=random.Random(2)
    for _ in range(46):t.rond(al.uniform(8,92),al.uniform(8,92),al.uniform(.3,.8),'#c9d6ff')
    with a.groupe((0,23,72),(-9,0,0)):
        a.plaque([(R*cos(2*pi*i/60),R*sin(2*pi*i/60)) for i in range(60)],7,a.peint(t,.6,.5,.7),(0,0,0),b=2.6)
        a.anneau3(R+1.6,R+1.6,3.2,bo,(0,0,0),(90,0,0),n=64)
        a.anneau3(R-1.,R-1.,.9,a.or_,(0,-3.8,0),(90,0,0),n=64)
        for i in range(12):
            w=2*pi*i/12
            l=9 if i%3==0 else 5
            a.etoile3(((R+3.5)*cos(w),-.2,(R+3.5)*sin(w)),(l,2.,2.4,2.),1.9,a.or_,(0,0,0),tourne=degres(w)-90)
        a.etoile3((0,-4.4,2),(13,4,8,4,13,4,8,4),3.,a.or_pale)
        a.gemme3((0,-6.4,2),2.6,a.jade)
    for sx in (-1,1):
        a.fil([(sx*21,20,62),(sx*29,12,57),(sx*31,-6,54),(sx*30,-20,55),(sx*27.5,-26,51),(sx*27,-24,46)],((0,2.2),(.5,3.6),(.85,3.2),(1,1.6)),by,lisse=7)
        a.fil([(sx*28,-14,34),(sx*30,-12,44),(sx*30.5,-8,53)],2.2,bo,lisse=5)
        a.perle((sx*27.4,-25,48.4),2.8,a.or_)


@objet('salt_bookcase',az=-30,el=14)
def salt_bookcase(a):
    # Montants de sel cristallisé, livres clairs, cristaux qui ont poussé sur la corniche.
    bo=a.bois('pale',0);bz=a.bois('pale',2)
    sel=a.cristal_mat('#f7d9d3','#c98b8a',.16,.16)
    L,P,H=74,28,118
    a.bloc((0,P/2-2,H/2),(L-8,3,H-8),a.bois('noyer',2),.8)
    for z in (6,40,72,104):a.bloc((0,0,z),(L-6,P,4),bo,1.1)
    a.bloc((0,-1,2.4),(L+6,P+6,5),bo,1.5);a.bloc((0,-1,H-7),(L+7,P+7,5),bo,1.6)
    for sx in (-1,1):
        a.bloc((sx*(L/2-3),1,H/2),(5,P-3,H-12),bz,1.1)
        for i in range(7):
            z=6+i*14.5
            a.cristal((sx*(L/2-1.5),-P/2-.5,z),(sx*.05,-.04,1),5.2-.25*i+(i%2)*.8,19,sel,6,.25,.9)
    rangees(a,-L/2+9,L/2-9,-P/2+3,8,28,P-10,3,ton='clair')
    rangees(a,-L/2+9,L/2-9,-P/2+3,42,26,P-10,8,ton='clair',trou=.55)
    rangees(a,-L/2+9,L/2-9,-P/2+3,74,26,P-10,13,ton='clair')
    a.cristal((10,-4,42),(.1,-.1,1),4.4,17,a.cristal_mat('#8fe8dc','#1c7a76',.5),6)
    a.cristal((16,-5,42),(.5,-.1,1),2.8,10,a.cristal_mat('#8fe8dc','#1c7a76',.5),6)
    for x,h,r,dx in ((-24,20,5.5,-.35),(-16,30,7.,-.1),(-5,22,5.6,.05),(3,15,4.4,.2),(23,17,5.,.3),(29,25,6.2,.12),(-29,12,3.8,-.6),(16,10,3.4,-.1)):
        a.cristal((x,-2+(h%5)-2,H-6),(dx,-.12,1),r,h,sel,6)


def rangees(a,x0,x1,y,z,hmax,prof,graine,ton='riche',trou=0.,epais=(3.6,7.4)):
    """Une rangée de livres aux dos variés, avec nerfs dorés, dont un penché."""
    r=random.Random(graine)
    pal=dict(riche=('#7a2f24','#23565c','#8a5a2a','#2f3d63','#4e6a3f','#8f7440','#5a2a3d'),
             clair=('#c9a98a','#6fa39a','#d8c49a','#8a93b8','#b8746a','#e6dcc0','#7d8f74'))[ton]
    x=x0;fin=x1 if not trou else x0+(x1-x0)*trou
    while x<fin-3:
        e=min(r.uniform(*epais),fin-x);h=hmax*r.uniform(.70,.95);p=prof*r.uniform(.8,1.)
        m=a.cuir(r.choice(pal),'#e9c896')
        pen=0 if x+e<fin-9 or r.random()<.4 else -12
        with a.groupe((x+e/2+(3 if pen else 0),y+p/2,z+(1 if pen else 0)),(0,-pen,0)):
            a.bloc((0,0,h/2),(e*.95,p,h),m,min(1.4,e*.28))
            for k in (.18,.80):a.bloc((0,-p/2-.05,h*k),(e*.97,1.1,1.1),a.or_,.3)
            if e>5:a.bloc((0,-p/2-.1,h*.55),(e*.55,.9,h*.16),a.or_,.3)
        x+=e+.25+(5 if pen else 0)


@objet('sun_rug',az=-24,el=34)
def sun_rug(a):
    # Tapis à demi déroulé : le rouleau derrière, le soleil devant.
    t=Toile(620,620,'#b5542a',11)
    g=t.bruit(14);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.78+.42*g)[...,None],0,255).astype(np.uint8))
    t.cadre(4,5.,'#f0c566');t.cadre(4,1.,'#8d3a1c');t.cadre(10,1.2,'#f6dc9a');t.cadre(13,2.6,'#7a2a18')
    for i in range(16):
        w=2*pi*i/16;r2=38 if i%2==0 else 30
        n=w+pi/2
        t.aplat([(50+17*cos(w)+4.4*cos(n),50+17*sin(w)+4.4*sin(n)),(50+r2*cos(w+.10),50+r2*sin(w+.10)),(50+17*cos(w)-4.4*cos(n),50+17*sin(w)-4.4*sin(n))],'#f7c653' if i%2==0 else '#f9e3a2')
    t.rond(50,50,19,'#8d3a1c');t.rond(50,50,17.4,'#f9cf60');t.rond(50,50,12.5,'#d8792f');t.rond(50,50,10.4,'#fbe39c')
    t.vague(50,51,.22,'#a7431f',None,0)
    for x,y in ((19,19),(81,19),(19,81),(81,81)):t.rond(x,y,5,'#f3c65c');t.rond(x,y,2.6,'#7a2a18')
    m=a.peint(t,.85,.4,.5)
    W,L,R=92,118,10.5
    d=pi*2*R*1.55
    def f(u,v):
        x=(u-.5)*W;s=v*(L+d)
        if s<L-20:
            return (x,-L/2+s,1.+1.2*sin(u*7+s*.06)*max(0,1-s/70)+3.*max(0,1-s/12)**2*(u-.4))
        q=(s-(L-20))/R
        r=R*(1-.05*q)
        return (x+q*.25,L/2-20+r*sin(q),1+R-r*cos(q)+.0)
    a.nappe(f,36,110,m,ep=2.2)
    fr=a.tissu('#f3d999','#8a5a24',.5)
    L2=[]
    for i in range(46):
        x=(i/45-.5)*W;z=1+3*(i/45-.4)
        L2.append([(x,-L/2+.5,z+.3),(x+a.alea.uniform(-.8,.8),-L/2-5,max(.8,z*.5)),(x+a.alea.uniform(-1.6,1.6),-L/2-10,.8)])
    a.fils(L2,((0,1.),(1,.7)),fr,lisse=3,res=1)
    with a.groupe((0,L/2-20,0)):
        for sx in (-.27,.27):
            q=[(sx*W+0,(R+2.6)*sin(w),R+1+(R+2.6)*-cos(w)) for w in np.linspace(.2,2*pi-.6,22)]
            a.fil(q,1.5,a.cuir('#6b3a20'),lisse=2)


def coque_harpe(a,pts,r,mat):
    a.fil(pts,r,mat,lisse=8)


@objet('tide_harp',az=-22,el=10)
def tide_harp(a):
    # Une vague qui déferle tient les cordes d'écho ; écume de nacre, pied de rocher.
    na=a.nacre_vive();bo=a.bois('nuit',2)
    base=[(-22,0,8),(-30,0,34),(-29,0,62),(-16,0,90),(8,0,106),(31,0,103),(41,0,88),(35,0,76),(25,0,78),(24,0,86)]
    a.fil(base,((0,6.),(.35,7.2),(.6,6.4),(.85,4.),(1,1.2)),na,lisse=10)
    a.fil([(x-1.5,-4.6,z) for x,y,z in base[:8]],((0,.8),(.5,1.5),(1,.4)),a.or_,lisse=10)
    a.fil([(-33,0,30),(-38,0,56),(-27,0,86),(-8,0,103),(6,0,113)],((0,.4),(.5,3.),(1,.4)),a.or_,lisse=9)
    a.fil([(-36,0,44),(-42,0,64),(-34,0,88)],((0,.3),(.5,2.2),(1,.3)),a.jade,lisse=9)
    # Table d'harmonie.
    a.fil([(-22,0,9),(2,0,16),(24,0,30),(36,0,50),(37,0,70)],((0,5.),(.3,8.5),(.7,6.5),(1,3.)),bo,lisse=10)
    a.fil([(-14,-6.4,12),(4,-8.,18),(22,-7,30),(33,-5.4,48)],1.,a.or_,lisse=8)
    ec=a.lumiere('#9dfff0',2.4)
    for i in range(9):
        k=i/8
        x0=-12+k*44;z0=16+(k**1.7)*42
        x1=-13+k*46;z1=88+13*sin(pi*(k*.62+.22))-(k**4)*14
        a.fil([(x0,-1,z0),(x1,-1,z1)],.62,ec,lisse=0)
        a.perle((x0,-3.5,z0-.5),1.3,a.or_pale,n=12);a.perle((x1,-2.5,z1+.5),1.3,a.or_pale,n=12)
    a.halo((8,0,62),50,'#58e6d2',.42)
    # Pied : trois lames d'écume.
    a.bloc((0,0,3),(66,30,6),bo,2.4,fuseau=.92)
    a.fil([(-32,-14,6),(-10,-16,8),(14,-15,7),(33,-13,6)],1.1,a.or_,lisse=6)
    for x,r in ((-24,6.),(-10,5.),(6,4.4),(20,5.2)):a.perle((x,-9,8),r,na,(1,.8,.75))
    a.gemme3((-31,-7.5,48),4.6,a.cristal_mat(),serti=a.or_,etire=1.5)


@objet('hearth_oven',az=-32,el=17)
def hearth_oven(a):
    # Dôme de calcaire, gueule de braise, hotte et cheminée de cuivre.
    pi_=a.pierre('ivoire');cu=a.metal('cuivre',.3,.25)
    a.bloc((0,0,9),(98,76,18),a.pierre('cendre'),2.6)
    for i in range(6):a.bloc((-41+i*16.4,-38.5,9),(15,4,15),pi_,2.,(0,0,a.alea.uniform(-2,2)))
    a.bloc((0,-2,20.5),(104,84,6),pi_,2.)
    # Dôme en assises.
    R=40
    for j in range(6):
        z=j*7.6;r0=R*math.sqrt(max(0,1-(z/52)**2));n=16-j
        for i in range(n):
            w=2*pi*(i+.5*(j%2))/n
            if j<4 and abs(((w+pi/2+pi)%(2*pi))-pi)<.50-.05*j:continue
            a.bloc((r0*cos(w),r0*sin(w)+4,27+z),(2*pi*r0/n*.95,11,7.6),pi_,1.9,(-degres(math.atan(z*R/52/52*R/max(8,r0)))*.55*0,0,degres(w)+90),fuseau=(.93,.9))
    a.perle((0,4,24),R-5,a.pierre('cendre'),(1,1,1.15))
    a.tour([(20,0),(14,6),(12,8)],pi_,(0,4,68),n=24)
    # Arche et feu.
    arc=[(17*cos(pi*i/14),17*sin(pi*i/14)) for i in range(15)]
    a.plaque([(-15,0),(15,0)]+[(15*cos(pi*i/14),13+15*sin(pi*i/14)) for i in range(15)],2,a.verre_lampe((0,-34,32),30,'#fff0b0','#ff8a1e','#7a1602',1.9),(0,-35.6,24),b=.3)
    for i in range(9):
        w=pi*(i+.5)/9
        a.bloc((19*cos(w),-38,37+19*sin(w)),(8,10,6.4),a.pierre('brique'),1.4,(0,-degres(w),0))
    for sx in (-1,1):
        for k in range(2):a.bloc((sx*19,-38,26.8+k*6.6),(8,10,6),a.pierre('brique'),1.4)
    for x,h in ((-6,13),(1,18),(7,11)):a.flamme((x,-39,25),h,halo=False)
    for i in range(7):a.perle((-11+i*3.7,-40,24.5),2.4,a.lumiere('#ff6a1c',2.) if i%2 else a.uni('#2a1510',.9),n=10)
    a.halo((0,-42,33),48,'#ff8a30',.5)
    # Cheminée.
    a.tour([(13,0),(9,7),(8,9),(8,30),(9.4,31),(9.4,34),(8,35)],cu,(0,4,72),n=32)
    a.tour([(13,0),(12,2),(2,9),(.1,9.6)],cu,(0,4,111),n=32)
    for w in (0,1,2,3):a.fil([(8*cos(w*pi/2+.7),4+8*sin(w*pi/2+.7),106),(11*cos(w*pi/2+.7),4+11*sin(w*pi/2+.7),112)],.8,cu,lisse=0)
    # Fagot et pelle.
    a.fil([(43,-36,24),(38,-24,78)],1.5,a.bois('miel',2),lisse=0)
    a.plaque([(-8,-10),(8,-10),(9,4),(4,12),(-4,12),(-9,4)],1.6,a.metal('fer'),(37.4,-22.4,86),(76,12,0))


@objet('craft_bench',az=-34,el=23)
def craft_bench(a):
    # Établi : plateau épais, étau, scie, maillet, copeaux.
    L,P,H=112,50,58
    for i in range(3):a.planche_bois((0,-P/2+P/6+i*P/3,H),(L,P/3-.5,8),'miel',1.6)
    a.planche_bois((0,-P/2-1.2,H-1),(L+4,3,10),'chene',1.2)
    for sx in (-1,1):
        for sy in (-1,1):a.planche_bois((sx*(L/2-11),sy*(P/2-7),H/2-2),(9,9,H-6),'chene',1.6,(0,sx*-3,0))
        a.planche_bois((sx*(L/2-12),0,15),(6,P-14,6),'chene',1.2)
    a.planche_bois((0,-3,16),(L-26,P-20,3.5),'noyer',1.)
    a.planche_bois((0,-P/2+7,H-10),(L-24,3,12),'chene',1.)
    # Tiroir et outils rangés.
    a.planche_bois((20,-P/2-.5,H-11),(30,5,11),'miel',1.);a.perle((20,-P/2-4,H-11),2.2,a.or_)
    a.bloc((-24,-4,25),(24,18,14),a.bois('gris',0),1.4)
    for x in (-30,-24,-18):a.fil([(x,-6,30),(x+2,-7,44)],1.3,a.bois('miel',2),lisse=0)
    # Étau.
    fe=a.metal('fer')
    a.planche_bois((-L/2+15,-P/2-8,H-6),(22,7,20),'noyer',1.8)
    a.fil([(-L/2+15,-P/2-24,H-9),(-L/2+15,-P/2+4,H-9)],2.4,fe,lisse=0)
    a.fil([(-L/2+5,-P/2-22,H-14),(-L/2+25,-P/2-22,H-4)],1.3,fe,lisse=0)
    a.perle((-L/2+5,-P/2-22,H-14),2.2,fe);a.perle((-L/2+25,-P/2-22,H-4),2.2,fe)
    # Scie, maillet, rabot, copeaux.
    z=H+4
    with a.groupe((22,-2,z+1.4),(0,0,-18)):
        d=[(-26,-5)]
        for i in range(20):d+=[(-26+i*2.4,-6.6),(-24.8+i*2.4,-4.6)]
        a.plaque(d+[(23,-5),(23,5),(-26,-1)],1.1,a.metal('argent',.3),(0,0,0),(0,0,0),b=.2,pas=1.2)
        a.plaque([(21,-8),(33,-9),(38,-3),(38,5),(33,9),(21,7)],3.2,a.bois('rouge',0),(0,0,0),(0,0,0),b=1.2,trous=([(27,-3),(33,-3),(33,3),(27,3)][::-1],))
    with a.groupe((-14,8,z+6),(0,0,28)):
        a.fil([(0,0,0),(26,0,-3)],1.9,a.bois('miel',0),lisse=0)
        a.bloc((0,0,0),(10,20,11),a.bois('noyer',1),2.)
    with a.groupe((40,12,z+5),(0,0,60)):
        a.bloc((0,0,0),(24,8,8),a.bois('rouge',0),1.6);a.fil([(-7,0,3),(-9,0,10),(-5,0,13)],2.,a.bois('noyer',2),lisse=4)
        a.bloc((2,0,6),(1.4,6,10),a.metal('argent',.3),.3,(0,-30,0))
    cp=a.bois('pale',0)
    for x,y,s in ((-2,-14,1.),(6,-18,.8),(-34,-12,.9),(46,-10,.8),(-46,8,.7)):
        q=[(x+s*(4.2-.10*i)*cos(i*.55),y+i*.45*s,z+s*4.2+s*(4.2-.10*i)*sin(i*.55)) for i in range(17)]
        a.nappe(lambda u,v,q=q,s=s:tuple(np.array(q[int(u*16)])+np.array((0,v*4.5*s,0))),16,1,cp,ep=.5,lisse=0)


# ================================================================ Recettes : lampes et lanternes
@objet('seed_lamp',az=-24,el=12)
def seed_lamp(a):
    # Une graine des courants fendue : la sève ambrée brille entre deux cosses.
    co=a.bois('miel',2,.5)
    fe=a.uni('#7f9a4a',.5,clair='#dbe89a')
    a.tour([(.5,0),(8,4),(15,16),(17.5,30),(14,48),(6,62),(.6,70)],a.verre_lampe((-5,-15,52),36,'#fffbe0','#ffc04a','#d8680e',2.1),(0,0,22),lisse=6)
    for k,(w0,ouv) in enumerate(((-196,104),(6,104),(105,96))):
        def f(u,v,w0=w0,ouv=ouv):
            t=v;r=np.interp(t,(0,.12,.35,.6,.82,1),(3,13,20,19.5,11,1.5))
            e=.6*sin(pi*t)
            w=radians(w0+(u-.5)*ouv*(1-.35*t**3))
            return (r*cos(w)*(1+e*.06),r*sin(w)*(1+e*.06),20+t*78)
        a.nappe(f,12,26,co,ep=2.4)
        for s in (0,1):a.fil([f(s,v) for v in np.linspace(.02,.99,14)],((0,.8),(.5,1.5),(1,.5)),a.or_,lisse=3)
    a.fil([(0,0,96),(2,-1,106),(9,-3,113),(17,-5,111),(19,-5,104),(15,-5,101)],((0,2.6),(.6,1.8),(1,.7)),co,lisse=8)
    a.feuille((8,-3,112),(-.9,-.3,.55),19,fe);a.feuille((4,-2,109),(.9,-.5,.35),14,fe)
    # Racines-trépied.
    for w in (-95,25,145):
        c,s=cos(radians(w)),sin(radians(w))
        a.fil([(c*3,s*3,24),(c*13,s*13,20),(c*20,s*20,9),(c*24,s*24,1.6),(c*31,s*31,2.6)],((0,3.4),(.5,2.6),(1,.9)),co,lisse=7)
        a.fil([(c*3,s*3,22),(c*8+s*5,s*8-c*5,12),(c*14+s*9,s*14-c*9,1.4)],((0,2.),(1,.6)),co,lisse=6)
    a.anneau3(12.5,12.5,1.5,a.or_,(0,0,24.5))
    for z,x in ((38,-2),(52,-5),(66,-1)):a.perle((x,-14.6 if z<60 else -9.5,z),1.9,a.lumiere('#fff3c0',2.6),n=12)
    a.halo((-4,-10,52),60,'#ffa63c',.6)


def cape(a,mat,z,r,h,pos=(0,0,0)):
    """Chapeau de lanterne étagé, avec boucle."""
    a.tour([(r,0),(r*1.02,h*.08),(r*.86,h*.2),(r*.5,h*.45),(r*.34,h*.62),(r*.36,h*.70),(r*.16,h*.85),(.1,h)],mat,(pos[0],pos[1],z),lisse=3,n=40)


@objet('quay_lantern',az=-18,el=7)
def quay_lantern(a):
    # Lanterne de papier rouge corail de la fête des marées.
    R=36
    t=Toile(1024,512,'#e23c26',4)
    for i in range(4):
        t.vague(12.5+25*i+0,51,.74,'#ffe9b0','#a81f14',0)
        t.rond(25*i,30,3.2,'#ffe08a');t.rond(25*i,70,2.4,'#ffe08a')
    for y in (9,91):t.trait([(0,y),(100,y)],2.2,'#ffd98a')
    m=a.verre_lampe((-10,-34,52),58,'#fffdf0','#ffe2b8','#a86a4a',1.75,papier=t)
    prof=[(R*sin(pi*(.17+.66*i/36))**.9*(1+(.022 if i%3 else -.018)),46-cos(pi*(.17+.66*i/36))*36) for i in range(37)]
    a.tour(prof,m,(0,0,0),n=72)
    for i in range(1,12):
        t0=pi*(.17+.66*i/12);a.anneau3(R*sin(t0)**.9*1.0,R*sin(t0)**.9*1.0,.45,a.uni('#a02a1a',.6),(0,0,46-cos(t0)*36),n=56)
    bo=a.bois('noyer',2)
    a.tour([(17,0),(19,1.5),(19,6),(15,8.5),(8,10),(5,14),(.1,14.4)],bo,(0,0,74),n=40)
    a.anneau3(19,19,1.2,a.or_,(0,0,78))
    a.tour([(19,0),(19,-5.5),(14,-8.5),(.1,-9)],bo,(0,0,17.5),n=40)
    a.anneau3(19,19,1.2,a.or_,(0,0,14))
    a.anneau3(5,5,1.3,a.or_,(0,0,93),(90,0,20))
    a.gland((0,0,8),37,12,a.tissu('#e9b94e','#6b3a0c',.6,.5))
    a.halo((0,-10,46),62,'#ff6a35',.5)


@objet('name_lantern',az=-35,el=20)
def name_lantern(a):
    # Lanterne flottante : boîte de papier sur son radeau, un nom tracé au pinceau.
    bo=a.bois('miel',0);bz=a.bois('miel',2);by=a.bois('miel',1)
    W,H=46,64
    for i in range(4):a.planche_bois((0,-27+i*18,4),(84,15,6),'chene',1.8,(0,0,a.alea.uniform(-1.5,1.5)))
    for x in (-27,27):a.planche_bois((x,0,8.4),(7,72,4),'chene',1.4)
    def papier(gr):
        t=Toile(256,360,'#fff6e2',gr)
        if gr==1:
            for y,am in ((40,13),(64,9)):
                q=[(20+60*i/90+4.2*sin(i*.62+1),y-am*(sin(i*.31)+.45*sin(i*.55+2))*(.35+.65*sin(pi*i/90))) for i in range(91)]
                t.coup(q,((0,2.),(.3,5.),(.6,3.4),(.8,5.),(1,1.)),'#4a1608')
            t.coup('M18 84 C 38 76 58 90 84 80',((0,1),(.5,6),(1,1)),'#a8391c')
        else:
            t.vague(50,56,.72,'#d9814a',None,0)
        return t
    f=(0,0,40)
    for k,(rz,g) in enumerate(((0,1),(-90,2),(90,2),(180,2))):
        with a.groupe((0,0,0),(0,0,rz)):
            m=a.verre_lampe((-3,-22,40),50,'#fff8d8','#ffcf70','#d97a20',1.75,papier=papier(g))
            a.nappe(lambda u,v:((u-.5)*(W-4),-W/2+1.4-.8*sin(pi*u),13+v*(H-6)),6,6,m,ep=.4)
            a.bloc((0,-W/2,12.5),(W+3,3.6,4.4),bo,1.);a.bloc((0,-W/2,H+9),(W+3,3.6,4.4),bo,1.)
            a.bloc((-W/2,-W/2,42),(4.4,4.4,H+4),bz,1.2)
            for z in (26,55):a.bloc((0,-W/2-.4,z),(W-3,1.2,1.2),bo,.3)
    a.tour([(26,0),(19,0),(19,2.4),(26,2.4),(26,0)],a.bois('miel',0),(0,0,H+11),(0,0,45),n=4,angle=20)
    a.flamme((0,0,H+4),17,halo=False)
    # Étiquette nouée.
    a.fil([(W/2+1,-W/2-2.5,66),(W/2+6,-W/2-6,60),(W/2+9,-W/2-8,52)],.9,a.tissu('#b03a2c'),lisse=6)
    t=Toile(160,300,'#f3e2ba',6);t.vieillir('#8a5a2c',.4,1);t.rond(50,14,6,'#5a2a14');t.lignes(24,34,78,84,4,'#5a2a14',4.)
    a.plaque([(-7,0),(-7,-22),(7,-22),(7,0),(3.4,5),(-3.4,5)],1.,a.peint(t),(W/2+9.5,-W/2-9,49),(84,8,16),b=.3)
    a.halo((0,-8,42),62,'#ffa845',.5)


@objet('watch_lamp',az=-28,el=10)
def watch_lamp(a):
    # Lampe-tempête des veilleurs : tôle bleue, globe de verre, plaque de nom en laiton.
    bl=a.metal('bleu',.38);la=a.or_
    a.tour([(.1,0),(25,0),(26.5,1.5),(26.5,4),(24,6),(24,18),(22,22),(14,25),(12,28)],bl,(0,0,0),lisse=0,n=56)
    a.anneau3(26,26,1.4,la,(0,0,3));a.anneau3(24.3,24.3,1.1,la,(0,0,18.5))
    a.tour([(12,0),(16,2),(16,5),(13,7)],la,(0,0,27),n=40)
    a.tour([(12.5,0),(17,6),(19.5,16),(18,27),(13,36),(11,41)],a.verre_lampe((-4,-17,49),27,'#fffdf0','#ffd271','#d9781a',2.0),(0,0,33),lisse=6)
    for w in (-60,-20,20,60,120,180,240):
        c,s=sin(radians(w)),-cos(radians(w))
        a.fil([(c*15,s*15,33),(c*20.5,s*20.5,43),(c*21.2,s*21.2,52),(c*18,s*18,64),(c*13,s*13,73)],.8,la,lisse=5)
    a.anneau3(21.2,21.2,.9,la,(0,0,50))
    a.tour([(12,0),(19,1),(20,3),(17,6),(12,9),(11,14),(14,16),(14,19),(8,23),(5,25),(.1,26)],bl,(0,0,73),n=48)
    a.anneau3(19.8,19.8,1.1,la,(0,0,75.6))
    for i in range(8):a.perle((11.4*sin(i*pi/4),-11.4*cos(i*pi/4),85),1.6,a.lumiere('#ffb64a',2.),n=10)
    for s in (-1,1):
        a.fil([(s*24,0,12),(s*33,0,16),(s*35,0,44),(s*33,0,70),(s*21,0,79)],2.,bl,lisse=8)
        a.perle((s*34.8,0,46),3.,la)
    a.fil([(-34,0,60),(-35,-8,88),(-20,-14,112),(0,-16,118),(20,-14,112),(35,-8,88),(34,0,60)],1.2,a.metal('fer'),lisse=8)
    a.fil([(-9,-15.6,117),(9,-15.6,117)],3.2,a.bois('miel',0),lisse=0)
    a.perle((0,-24.5,11),2.2,la)
    t=Toile(256,120,'#e4b45a',3);t.cadre(9,4,'#7a4a14');t.coup('M16 58 C 26 34 34 78 44 50 C 52 34 60 72 68 52 C 76 40 80 62 86 48',((0,2),(.5,9),(1,2)),'#4a230a')
    a.plaque([(-13,-5.5),(13,-5.5),(15,0),(13,5.5),(-13,5.5),(-15,0)],1.6,a.peint(t,.35),(0,-25.4,11),b=.5)
    a.halo((0,-8,50),58,'#ffb04a',.52)


@objet('own_lantern',az=-20,el=14)
def own_lantern(a):
    # La quatorzième lanterne : un lotus de papier d'or et de jade, la plus belle de toutes.
    coeur=a.verre_lampe((0,-4,40),26,'#fffbe6','#ffd36a','#e08a2a',1.9)
    a.perle((0,0,42),15,coeur,(1,1,1.15))
    def petale(w,incl,L,l,mat,z0,r0):
        c,s=cos(w),sin(w)
        def f(u,v):
            q=u*2-1
            la=l*(sin(pi*min(1,.08+.92*v)))**.8*(1-.25*v)
            al=radians(incl)*(1-.0*v)+v*v*.55
            r=r0+L*(sin(al)*v);z=z0+L*cos(al)*v
            cr=.35*la*(q*q)
            x=q*la
            return ((r-cr)*c-x*s,(r-cr)*s+x*c,z+0*q)
        a.nappe(f,8,14,mat,ep=.8)
        a.fil([f(0.02 if 0 else 0.0,v) for v in np.linspace(.04,1,12)]+[f(1.,v) for v in np.linspace(1,.04,12)],.55,a.or_pale,lisse=2)
    pal=lambda c1,c2,c3,fo:a.verre_lampe((0,0,34),52,c1,c2,c3,fo)
    p1=pal('#fff3c4','#ffcb62','#e87a1c',1.35);p2=pal('#fff6cf','#7fe6bd','#12907a',1.0);p3=pal('#d8f7d0','#2fb396','#0b5a56',.72)
    for i in range(6):petale(2*pi*(i+.5)/6-pi/2,22,38,11.5,p1,26,9)
    for i in range(8):petale(2*pi*i/8-pi/2,50,44,13.5,p2,22,10)
    for i in range(8):petale(2*pi*(i+.5)/8-pi/2,76,42,13,p3,19,10)
    a.tour([(.1,0),(7,2),(14,7),(15,11),(12,13)],a.or_,(0,0,10),lisse=4)
    a.fil([(0,0,11),(0,0,4)],2.6,a.or_,lisse=0);a.perle((0,0,2),4,a.jade)
    a.gland((0,0,-2),30,10,a.soie_jade)
    # Anse et étiquette.
    a.fil([(-40,0,34),(-42,0,58),(-26,0,84),(0,0,93),(26,0,84),(42,0,58),(40,0,34)],((0,1.),(.5,1.9),(1,1.)),a.or_,lisse=9)
    a.anneau3(4.6,4.6,1.2,a.or_,(0,0,99),(90,0,0))
    a.fil([(0,0,92),(0,-1,82)],.7,a.or_pale,lisse=0)
    a.etoile3((0,-1,76),(9,2.4,6.5,2.4,9,2.4,6.5,2.4),2.2,a.or_)
    a.halo((0,-6,46),72,'#ffc45e',.62)


@objet('meuble_bougie',az=-22,el=12)
def meuble_bougie(a):
    # Bougeoir royal : trois branches en crête de vague, cire blonde.
    o=a.or_
    a.tour([(.1,0),(22,0),(23.5,2),(21,5),(12,8),(7,13),(5,17),(7.5,21),(5,25),(3.6,34),(4.8,46),(7.5,50),(4.6,54),(3.4,62)],o,(0,0,0),lisse=3)
    a.anneau3(18,18,1.,a.bronze,(0,0,6));a.gemme3((0,-7.8,21),3.4,a.jade,serti=a.or_pale)
    ci=a.uni('#f3e2b8',.45,sss=.35,clair='#fff8e0',grain=.12)
    def bougie(x,y,z,h):
        a.tour([(.1,-6),(2,-5),(3,-2),(9.5,0),(10.4,2),(9.4,2.6),(5.6,1.6),(5.6,5),(.1,5)],o,(x,y,z),n=36,lisse=0)
        a.tour([(.1,3),(5,3),(5,h),(4.4,h+1.4),(2.4,h-.4),(.1,h-.6)],ci,(x,y,z),n=28)
        for w,l in ((-1.9,h*.38),(-.9,h*.6),(-2.7,h*.25),(.4,h*.45)):
            a.fil([(x+4.9*cos(w),y+4.9*sin(w),z+h+.6),(x+5.2*cos(w),y+5.2*sin(w),z+h-l*.6),(x+5.3*cos(w),y+5.3*sin(w),z+h-l)],((0,.9),(.8,.9),(1,1.5)),ci,lisse=4)
        a.fil([(x,y,z+h-1),(x+.4,y,z+h+3)],.5,a.uni('#1c1210',.9),lisse=0)
        a.flamme((x,y,z+h+1.6),15,3.6)
    for s in (-1,1):
        a.fil([(0,0,40),(s*12,0,34),(s*25,0,38),(s*31,0,50),(s*29,0,58)],((0,2.6),(.5,2.2),(1,2.4)),o,lisse=9)
        a.fil([(s*22,0,37),(s*16,0,44),(s*9,0,46),(s*8,0,52),(s*13,0,53),(s*13.5,0,49)],((0,.8),(.5,1.7),(1,.6)),o,lisse=8)
        bougie(s*29,0,62,26)
    bougie(0,0,68,34)


@objet('meuble_lustre',az=0,el=-9)
def meuble_lustre(a):
    # Lustre royal : couronne d'or martelé, cinq lanternes et une rose des vents.
    o=a.or_
    a.fil([(0,0,56),(0,0,96)],2.2,o,lisse=0)
    a.tour([(.1,0),(4,3),(8,9),(5,15),(3,20),(6,25),(3,31),(2.4,34)],o,(0,0,40),lisse=4)
    a.chaine([(0,0,96),(0,0,124)],7,o)
    a.anneau3(6,6,1.5,o,(0,0,128),(90,0,0))
    R=44
    for z,e in ((44,1.8),(51,1.2)):a.anneau3(R,R,e,o,(0,0,z),n=72)
    a.tour([(R-.5,45),(R+.9,45),(R+.9,51),(R-.5,51),(R-.5,45)],a.metal('cuivre',.35),n=72)
    for i in range(24):
        w=2*pi*i/24;a.perle(((R+1.3)*cos(w),(R+1.3)*sin(w),48),1.3,a.or_pale,n=10)
    vl=None
    for i in range(5):
        w=2*pi*i/5-pi/2;c,s=cos(w),sin(w)
        a.fil([(c*3,s*3,72),(c*14,s*14,82),(c*30,s*30,72),(c*R,s*R,52)],((0,2.),(.5,1.7),(1,1.4)),o,lisse=8)
        a.fil([(c*3,s*3,56),(c*14,s*14,42),(c*28,s*28,40),(c*R,s*R,46)],((0,1.8),(.5,2.),(1,1.2)),o,lisse=8)
        a.fil([(c*18,s*18,41),(c*16,s*16,50),(c*22,s*22,54),(c*25,s*25,49),(c*21,s*21,47)],((0,.6),(.5,1.4),(1,.5)),o,lisse=7)
        x,y=c*(R+1),s*(R+1)
        a.fil([(x,y,44),(x,y,38)],1.1,o,lisse=0)
        a.tour([(.1,8),(3.5,6),(10.8,1),(11.8,0),(10.2,-.6)],o,(x,y,31),n=6,angle=20)
        a.tour([(9.4,0),(10.2,-10),(8.2,-23)],a.verre_lampe((x-1,y-10,20),15,'#fffbe4','#ffd070','#d07018',1.95),(x,y,31),n=6,angle=20)
        for k in range(6):
            q=2*pi*k/6-3*pi/2+0;a.fil([(x+9.7*cos(q),y+9.7*sin(q),31),(x+10.5*cos(q),y+10.5*sin(q),21),(x+8.5*cos(q),y+8.5*sin(q),8)],.8,o,lisse=0)
        a.tour([(9.,0),(7,-3),(1.8,-5),(1.4,-8),(.1,-9)],o,(x,y,8.4),n=6,angle=20)
        a.halo((x,y,21),19,'#ffb04a',.42)
    a.etoile3((0,-5,34),(15,4,10,4,15,4,10,4),3.6,a.or_pale)
    a.gemme3((0,-8,34),3.,a.jade)


@objet('pearl_lustre',az=-16,el=-6,expo=1.02)
def pearl_lustre(a):
    # Treize perles de la dernière marée, portées par des vagues de nacre autour d'une lune.
    na=a.nacre_vive();o=a.or_pale
    lune=a.verre_lampe((-4,-14,52),30,'#ffffff','#cdf6ee','#69c6cf',1.35)
    a.perle((0,0,52),18.5,lune)
    a.halo((0,-10,52),66,'#8cf0e4',.62)
    for w in range(4):
        q=[(19.6*cos(t)*cos(w*pi/4),19.6*cos(t)*sin(w*pi/4),52+19.6*sin(t)) for t in np.linspace(0,2*pi,40,endpoint=False)]
        a.fil(q,.75,o,True,0)
    a.anneau3(19.8,19.8,1.2,o,(0,0,52))
    a.tour([(.1,0),(5,2),(9,6),(5,10),(3,16),(5,20),(2.6,25)],o,(0,0,69),lisse=4)
    a.chaine([(0,0,94),(0,0,116)],6.4,o);a.etoile3((0,-3,96),(8,2.2,6,2.2,8,2.2,6,2.2),2.,o)
    a.anneau3(5.4,5.4,1.3,o,(0,0,120),(90,0,0))
    # Vagues rayonnantes de nacre.
    for i in range(7):
        w=2*pi*(i+.5)/7-pi/2;c,s=cos(w),sin(w)
        q=[(6,78),(18,90),(35,87),(49,70),(56,58),(65,58),(67,67),(60,71),(57,65)]
        a.fil([(c*r,s*r,z) for r,z in q],((0,2.),(.35,4.2),(.72,2.8),(1,.6)),na,lisse=9)
        a.fil([(c*r,s*r,z+3.6) for r,z in q[1:6]],((0,.4),(.5,1.1),(1,.4)),o,lisse=9)
        q=[(20,50),(32,40),(44,44),(52,58)]
        a.fil([(c*r,s*r,z) for r,z in q],((0,.8),(.5,2.),(1,.7)),o,lisse=9)
    a.anneau3(52,52,1.5,o,(0,0,59),n=80)
    pm=a.verre_lampe((0,0,0),1e5,'#ffffff','#e9fff8','#e9fff8',1.)
    for i in range(13):
        w=2*pi*i/13-pi/2;c,s=cos(w)*52,sin(w)*52
        l=14 if i%2==0 else 23
        a.fil([(c,s,58),(c,s,58-l)],.5,o,lisse=0)
        a.tour([(.1,0),(2.6,-1.6),(3.2,-3.2)],o,(c,s,58-l+2.6),n=20)
        a.perle((c,s,58-l-4),5.,na);a.halo((c,s,58-l-4),11,'#bff8ee',.35)
    a.tour([(.1,0),(2,-4),(4.6,-9),(2,-14),(.2,-18)],o,(0,0,33),lisse=5)
    a.perle((0,0,11),4.6,na)


# ================================================================ Recettes : bannières
def drap(a,mat,W,H,bas,plis=2.5,amp=3.2,phase=.6,haut=0.,ep=.7,y0=0.,bombe=0.,nu=40,nv=44):
    """Étoffe pendue sous z=haut ; `bas(u)` donne la longueur relative de chaque fil (1 = H)."""
    m=max(bas(i/60) for i in range(61))
    def f(u,v):
        L=H*bas(u);d=(1-v)*L
        k=(d/(H*m))**.7
        y=y0-amp*k*sin(2*pi*plis*u+phase+.9*k)-amp*.35*k*sin(2*pi*plis*2.3*u+1.3)-bombe*sin(pi*u)*k
        return ((u-.5)*W*(1-.03*k),y,haut-d)
    return a.nappe(f,nu,nv,mat,ep=ep,uvf=lambda u,v:(u,1-(1-v)*bas(u)/m)),f


def bord_or(a,f,mat,r=.9,bas=True):
    q=[f(0,v) for v in np.linspace(1,0,16)]+([f(u,0) for u in np.linspace(.03,.97,40)] if bas else [])+[f(1,v) for v in np.linspace(0,1,16)]
    a.fil(q,r,mat,lisse=0)


def hampe(a,L,z,r,mat,bout='boule',y=0.):
    a.fil([(-L/2,y,z),(L/2,y,z)],r,mat,lisse=0)
    for s in (-1,1):
        if bout=='boule':a.anneau3(r*1.25,r*1.25,r*.45,a.or_,(s*(L/2-1),y,z),(0,90,0),n=24);a.perle((s*(L/2+r*1.1),y,z),r*1.6,a.or_)
        elif bout=='pointe':
            a.anneau3(r*1.2,r*1.2,r*.5,a.or_,(s*(L/2-1),y,z),(0,90,0),n=24)
            a.tour([(.1,0),(r*1.5,r*.8),(r*1.1,r*1.7),(r*1.6,r*2.4),(.1,r*6)],a.or_,(s*L/2,y,z),(0,s*90,0),lisse=3,n=24)


def suspente(a,L,z,h,mat,r=.9):
    a.fil([(-L/2,0,z),(-L*.05,0,z+h),(0,0,z+h+1),(L*.05,0,z+h),(L/2,0,z)],r,mat,lisse=0)
    a.anneau3(3,3,.9,a.or_,(0,0,z+h+3),(90,0,0))


def fond_toile(w,h,c,g,k=(.78,.42)):
    t=Toile(w,h,c,g)
    b=t.bruit(15)
    t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(k[0]+k[1]*b)[...,None],0,255).astype(np.uint8))
    return t


@objet('meuble_banniere',az=-20,el=7)
def meuble_banniere(a):
    # Bannière royale de la demeure : sarcelle, liseré d'or, crête d'Oréa, pointe unique.
    W,H=58,118
    bas=lambda u:1-.20*abs(2*u-1)
    t=fond_toile(420,860,'#1f6a6b',5)
    for m_,l in ((5,3.2),(11,1.)):
        kx,ky=m_*t.ech/t.sx,m_*t.ech/t.sy
        t.trait([(kx,ky),(100-kx,ky),(100-kx,80-ky*.8),(50,100-ky*1.25),(kx,80-ky*.8),(kx,ky)],l,'#e9be66',1)
    t.vague(50,46,1.0,'#f2d48c','#0f3f43')
    t.aplat([(50,72),(56,77),(50,82),(44,77)],'#f2d48c',1);t.aplat([(50,74.4),(53,77),(50,79.6),(47,77)],'#1f6a6b')
    for x in (26,74):t.coup('M%d 18 C %d 14 %d 12 %d 10'%(x,x,50,50),((0,.5),(.5,3),(1,.5)),'#f2d48c',1)
    _,f=drap(a,a.peint(t,.75,.6,.5),W,H,bas,amp=3.4)
    bord_or(a,f,a.or_,1.1)
    hampe(a,74,1.5,2.5,a.bois('noyer',0),'pointe')
    for x in (-24,-8,8,24):a.anneau3(4.4,4.4,1.1,a.or_,(x,0,.6),(0,90,0),n=24)
    suspente(a,66,3,20,a.soie)
    for x in (-33,33):a.gland((x,-1,-1),30,7.5,a.soie)
    a.gland((0,-3,-H+1),20,8,a.soie)


@objet('banner_oath',az=-22,el=8)
def banner_oath(a):
    # Gardiens du Serment : indigo sévère, sept maillons d'or autour d'une ancre ; coupe à deux langues.
    W,H=66,104
    def bas(u):
        s=abs(2*u-1);return 1-.24*max(0,1-s*1.15)
    t=fond_toile(560,880,'#2d3a75',8)
    t.trait([(4,3),(4,97),(50,73),(96,97),(96,3),(4,3)],2.4,'#d6ae62',1)
    for i in range(7):
        w=2*pi*i/7-pi/2;x,y=50+30*cos(w),40+19*sin(w)
        t.rond(x,y,7,'#e6c077',1,2.6)
        w2=w+pi/7;t.trait([(50+30*cos(w2)-4*sin(w2)*-1*0,40+19*sin(w2))]*1+[(50+30.5*cos(w2+.09),40+19.4*sin(w2+.09))],3.4,'#a97c37',1)
    for q,l in (([(50,28),(50,52)],3.6),([(43,33),(57,33)],2.8)):t.trait(q,l,'#f2d694',1)
    t.coup('M36 44 C 37 53 45 56 50 56 C 55 56 63 53 64 44',((0,1.),(.5,5.5),(1,1.)),'#f2d694',1)
    t.rond(50,25.6,3,'#f2d694',1,1.4)
    _,f=drap(a,a.peint(t,.8,.6,.5),W,H,bas,plis=2.,amp=3.,phase=2.)
    bord_or(a,f,a.or_,1.)
    fe=a.metal('fer')
    a.bloc((0,0,2.5),(80,5.5,6.5),fe,1.4)
    for s in (-1,1):a.etoile3((s*42,-1,2.5),(8,2.6,5,2.6,8,2.6,5,2.6),2.6,a.or_)
    for x in (-26,0,26):a.bloc((x,0,1),(8,7.4,10),a.or_,1.2)
    a.chaine([(-34,0,6),(-17,0,19),(0,0,24)],7,fe);a.chaine([(34,0,6),(17,0,19),(0,0,24)],7,fe)
    a.anneau3(4,4,1.3,a.or_,(0,0,27),(90,0,0))


@objet('banner_abyss',az=-22,el=7)
def banner_abyss(a):
    # Héritiers des Abysses : une vague de tissu profond, spirale de coquille, bas ondulé garni de perles.
    W,H=60,112
    bas=lambda u:.86+.13*sin(2*pi*u*1.25+1.2)
    t=Toile(520,900,'#0b2f5c',6)
    a0=np.asarray(t.im,np.float32);yy=np.linspace(0,1,a0.shape[0])[:,None,None]
    g=t.bruit(14)[...,None]
    im=a0*(1.35-1.18*yy)*(.75+.5*g)+np.array((0,44,58))*np.clip(1-1.9*yy,0,1)
    t.im=Image.fromarray(np.clip(im,0,255).astype(np.uint8))
    q=[]
    for i in range(150):
        w=i/150*2*pi*3.1;r=2.6*math.exp(.134*w)
        q.append((48+r*cos(w)*1.05,42+r*sin(w)*t.sx/t.sy*1.05))
    t.coup(q,((0,1.6),(.6,6.),(.92,8.),(1,.8)),'#c6fff0',0)
    for i in range(16):
        w=pi*1.3+i*.30;r=2.6*math.exp(.134*(w+2*pi*1.02))
        t.trait([(48+r*.60*cos(w),42+r*.60*sin(w)*t.sx/t.sy),(48+r*.95*cos(w),42+r*.95*sin(w)*t.sx/t.sy)],1.7,'#63cfc4',0)
    for k in range(3):
        y=74+k*7
        t.coup([(4+92*i/40,y+2.0*sin(i*.62+k*1.4)) for i in range(41)],((0,1),(.5,3.4-.6*k),(1,1)),('#7fd9c6','#4ab3ab','#2f8f92')[k],.2)
    _,f=drap(a,a.peint(t,.55,.5,.5,lueur=.55),W,H,bas,plis=2.6,amp=4.2);a.halo((0,-8,-26),26,'#5fe6d2',.28)
    na=a.nacre_vive()
    bord_or(a,f,a.metal('argent',.3),.8)
    for i in range(13):
        p=f(.03+.94*i/12,0);a.perle((p[0],p[1]-.4,p[2]-2.2),2.3,na,n=16)
    co=a.uni('#d9705c',.45,sss=.2,clair='#ffd9c6',vernis=.3)
    a.organique([[(-37,0,3,2.2),(-20,0,4.4,2.6),(0,0,3.4,2.8),(20,0,4.6,2.6),(37,0,3,2.2)],[(-33,0,3,2),(-39,0,10,1.7),(-38,0,16,1.6)],[(-38,0,8,1.8),(-44,0,11,1.5)],
                 [(33,0,3,2),(39,0,11,1.7),(37,0,18,1.6)],[(38,0,9,1.8),(45,0,13,1.5)],[(-22,0,4,2),(-26,0,12,1.5)],[(24,0,4,2),(26,0,11,1.5)]],co,.8,2)
    a.corde([(-34,0,5),(-14,0,19),(0,0,24),(14,0,19),(34,0,5)],1.2,a.tissu('#cfe5d8'))


@objet('banner_unbound',az=-20,el=8)
def banner_unbound(a):
    # Affranchis : fanion orangé qui claque sur une hampe oblique, collier ouvert, bord effiloché.
    t=fond_toile(820,560,'#c65a20',10,(.74,.5))
    t.rond(40,50,25,'#ffe6b4',0,8.)
    t.aplat([(40,50),(92,24),(92,64)],'#c65a20')
    for w,c in ((-.42,1),(.42,1)):t.rond(40+25*cos(w)*t.ech/t.sx,50+25*sin(w)*t.ech/t.sy,6.4,'#ffe6b4')
    t.coup('M34 60 C 40 46 48 40 68 34',((0,1),(.5,6),(1,1)),'#7c2410');t.coup('M40 66 C 48 54 56 50 72 48',((0,1),(.5,4.4),(1,1)),'#7c2410')
    m=a.peint(t,.85,.4,.6)
    W,H=104,64
    al=random.Random(3);dents=[al.uniform(0,1) for _ in range(41)]
    def f(u,v):
        h=H*(1-.34*u);d=dents[int(v*40)]*.07
        uu=u*(1-(d if u>.94 else 0))
        y=-7*sin(uu*2*pi*1.15+.3+v*.8)*uu**.6
        return (uu*W*.95,y,-(1-v)*h-uu**1.6*16+5*sin(uu*pi*1.6+.4)*uu-(3*sin(v*31)+2*sin(v*17))*max(0,uu-.93)*1.2)
    with a.groupe((0,0,0),(0,-13,0)):
        a.nappe(f,56,40,m,ep=.8,lisse=1,masque=lambda u,v:not(u>.90 and (int(v*20)%3==0) and u>.90+.06*dents[int(v*40)]) and not ((u-.80)**2/.0016+(v-.24)**2/.004<1))
        bo=a.bois('miel',2,.1)
        a.fil([(-3,0,-92),(-2.4,.5,-50),(-3.4,0,-10),(-2.8,0,16)],((0,2.5),(1,2.1)),bo,lisse=6)
        for z in (-5,-30,-56):a.corde([(-3+4.4*cos(w),4.4*sin(w),z+w*.25) for w in np.linspace(0,4*pi,26)],.9,a.tissu('#e9d3a2'),lisse=1)
        a.plaque([(0,24),(-6,8),(-2.4,0),(2.4,0),(6,8)],2.4,a.metal('fer'),(-2.8,0,15),b=.9)
        # Collier de cuivre brisé, pendu à la hampe.
        cu=a.metal('cuivre',.3,.4)
        a.fil([(-3+9*cos(w)*1.0,-3.2,-70+9*sin(w)) for w in np.linspace(.9,2*pi+.2,26)],1.8,cu,lisse=2)
        a.fils([[(-3+(W*0)+x,-2,-58-abs(x)),(-3+x*2.2,-3,-78-abs(x)*3+x)] for x in (-2.4,-1,.8,2.2)],((0,.9),(1,.5)),a.tissu('#e9d3a2'))


@objet('banner_blank',az=-22,el=8)
def banner_blank(a):
    # Sans marque : lin écru rapiécé, ourlet à gros points, branche brute.
    W,H=70,92
    t=fond_toile(620,820,'#d9cba9',12,(.80,.34));t.vieillir('#a08050',.22,4)
    t.aplat([(58,60),(80,58),(82,75),(60,77)],'#c4b38d')
    for q in ([(58,60),(80,58),(82,75),(60,77),(58,60)],):
        for (x0,y0),(x1,y1) in zip(q,q[1:]):
            for i in range(6):
                x,y=x0+(x1-x0)*(i+.5)/6,y0+(y1-y0)*(i+.5)/6;t.trait([(x-1.2,y-1),(x+1.2,y+1)],.9,'#7a6a4a')
    for i in range(26):t.trait([(3+i*3.7,94.6),(5+i*3.7,94.6)],.9,'#8a7550')
    for i in range(30):
        for x in (4,96):t.trait([(x,3+i*3.1),(x,4.6+i*3.1)],.9,'#8a7550')
    _,f=drap(a,a.peint(t,.9,.5,.3),W,H,lambda u:.985+.015*sin(u*19),plis=3.,amp=3.6,phase=1.1)
    li=a.tissu('#e6dabb',None,.4)
    a.fils([[f(i/44,0),tuple(np.array(f(i/44,0))+np.array((a.alea.uniform(-1.4,1.4),0,-a.alea.uniform(3,7))))] for i in range(1,44)],((0,.42),(1,.25)),li)
    br=a.bois('gris',0,0.)
    a.fil([(-46,0,3),(-30,1,1),(-8,-1,3),(14,1,1.4),(34,0,3.4),(48,-1,2)],((0,2.),(.3,3.),(.7,2.6),(1,1.6)),br,lisse=7)
    a.fil([(30,0,3),(37,-1,9),(39,0,15)],((0,1.8),(1,.9)),br,lisse=5);a.fil([(-28,0,2),(-33,0,9)],((0,1.7),(1,.8)),br,lisse=0)
    for x in (-32,-16,0,16,32):
        a.corde([(x+cos(w)*1.0,3.9*sin(w),1.6+3.9*cos(w)) for w in np.linspace(0,2*pi,14)],.8,li,lisse=1)
        a.fil([(x,-3.4,.6),(x+2,-4.4,-4),(x+1,-4.2,-9)],((0,.8),(1,.4)),li,lisse=4)
    a.corde([(-38,0,4),(-16,0,16),(0,0,20),(16,0,16),(38,0,4)],.9,li)


@objet('pearl_standard',az=-20,el=8)
def pearl_standard(a):
    # Étendard de nacre : hampe haute, crête de nacre au sommet, soie irisée et treize perles.
    na=a.nacre_vive();o=a.or_pale
    W,H=62,72
    t=Toile(700,820,'#e8efe6',14)
    y,x=np.mgrid[0:t.h,0:t.w].astype(np.float32)
    u=x/t.w;v=y/t.h;g=t.bruit(20)
    ph=(u*1.2+v*1.5+g*1.4)*2*pi
    im=np.dstack([.74+.16*np.cos(ph),.86+.08*np.cos(ph+2.),.88+.12*np.cos(ph+3.7)])*(.86+.2*t.bruit(8))[...,None]
    t.im=Image.fromarray((np.clip(im,0,1)*255).astype(np.uint8))
    c='#c08a35'
    t.trait([(5,4),(5,74),(50,95),(95,74),(95,4),(5,4)],2.4,c,1);t.trait([(9,8),(9,71),(50,90),(91,71),(91,8),(9,8)],.8,c,1)
    t.vague(50,48,.98,'#1f7f80','#cfe8e0',.25)
    for i in range(13):
        w=2*pi*i/13-pi/2;t.rond(50+37*cos(w),44+37*sin(w)*t.sx/t.sy*.98,2.5,c,1)
    bas=lambda u:1-.24*abs(2*u-1)
    _,f=drap(a,a.peint(t,.38,.45,.5,vernis=.35),W,H,bas,amp=3.4,y0=-3.5)
    bord_or(a,f,o,1.)
    for i in range(13):
        p=f(.02+.96*i/12,0);a.perle((p[0],p[1]-.3,p[2]-2.8),2.7,na,n=18);a.perle((p[0],p[1]-.3,p[2]-6.2),1.2,o,n=10)
    hampe(a,70,1.4,2.2,o,'boule',-3.5)
    for x_ in (-22,0,22):a.anneau3(3.8,3.8,1.1,na,(x_,-3.5,.6),(0,90,0),n=24)
    a.fil([(0,1,-98),(0,1,18)],2.4,a.bois('nuit',2),lisse=0)
    for z in (-94,-80,8,16):a.anneau3(2.7,2.7,.9,o,(0,1,z),n=24)
    # Crête de nacre et perle-lune.
    for q,w in (([(-15,1,18),(-13,1,33),(0,1,43),(13,1,38),(15,1,27),(7,1,23),(4,1,30)],((0,.8),(.4,4.4),(.8,3.),(1,.8))),
                ([(4,1,17),(12,1,16),(19,1,20),(22,1,28)],((0,.6),(.5,2.6),(1,.4)))):a.fil(q,w,na,lisse=9)
    a.fil([(-18,1,20),(-17,1,36),(-1,1,48),(14,1,44)],((0,.4),(.5,1.5),(1,.3)),o,lisse=8)
    a.perle((2,-1,27),5.4,a.verre_lampe((0,-6,29),12,'#ffffff','#d6fff4','#69d0c8',1.4))
    a.halo((2,-1,28),34,'#9ff2e6',.6)
    a.tour([(.1,0),(17,0),(18,2),(15,5),(7,8),(4,14)],o,(0,1,-108),lisse=3)
    for s in (-1,1):a.gland((s*36.5,-3.5,-.6),24,6.4,a.soie_jade,o)


# ================================================================ Recettes : clés et ferronnerie
def cle(a,mat,L=74,r=3.4,dents=((0,14),(6,9),(12,14)),haut=5.,ep=4.4,pos=(0,0,0),bagues=True,orne=None,sens=1):
    """Tige et panneton dans le plan XZ, anneau à faire par la recette (tige de z=0 à z=-L)."""
    x,y,z=pos;orne=orne or mat
    a.fil([(x,y,z),(x,y,z-L)],r,mat,lisse=0)
    a.perle((x,y,z-L-.5),r*1.25,orne)
    if bagues:
        for k,q in ((.02,1.7),(.07,1.35),(.12,1.7),(.60,1.35)):
            a.anneau3(r*q*.86,r*q*.86,r*.42,orne,(x,y,z-L*k),n=28)
    for d,l in dents:
        a.bloc((x+sens*(r+l/2-1.2),y,z-L+4+d),(l,ep,haut),mat,.9)


@objet('oath_key',az=-14,el=12)
def oath_key(a):
    # Clé de fer du Serment : le panneton regarde l'anneau, la spirale tourne à rebours.
    fe=a.metal('fer',.3);o=a.or_
    with a.groupe((0,0,0),(0,38,0)):
        a.fil([(0,0,12),(0,0,-64)],4.2,fe,lisse=0)
        for z,q in ((8,6.6),(3,5.4),(-2,6.6),(-30,5.4)):a.anneau3(q,q,1.6,o,(0,0,z),n=32)
        a.tour([(.1,0),(4,1),(6.4,5),(4.6,9),(.1,13)],o,(0,0,-64),(180,0,0),lisse=3)
        # Panneton inversé : dents tournées vers le haut, comme un râteau à l'envers.
        a.plaque([(3,-60),(25,-60),(25,-28),(19.5,-28),(19.5,-42),(15.5,-42),(15.5,-34),(10,-34),(10,-46),(3,-46)],6,fe,(0,0,0),b=1.3,
                 trous=([(12,-56),(19,-56),(19,-50),(12,-50)][::-1],))
        # Anneau : maillon de chaîne et spirale contraire.
        a.anneau3(25,22,3.8,fe,(0,0,36),(90,0,0),n=64)
        a.anneau3(25,22,1.1,o,(0,-3.9,36),(90,0,0),n=64)
        q=[];
        for i in range(60):
            w=i/59*2*pi*2.1;r=17.5*math.exp(-.155*w);q.append((-r*cos(w),-1.5,36+r*sin(w)*.92))
        a.fil([(-22,0,36)]+q,((0,2.),(.5,1.9),(1,1.)),o,lisse=1)
        a.perle((q[-1][0],-1.5,q[-1][2]),2.8,a.jade)
        for i in range(7):
            w=2*pi*i/7+pi/2;a.perle((25*cos(w),-4,36+22*sin(w)),1.7,a.or_pale,n=12)


@objet('names_key',az=14,el=12)
def names_key(a):
    # Clé dorée dont l'anneau est une petite maison allumée.
    o=a.or_;bz=a.bronze
    with a.groupe((0,0,0),(0,-34,0)):
        cle(a,o,62,3.6,((0,17),(7,11),(14,17)),5.2,5.,(0,0,-4),sens=1,orne=a.or_pale)
        a.bloc((13,0,-49),(3,4,18),o,.8)
        # Maison : murs, toit de tuiles, fenêtres.
        a.plaque([(-17,2),(17,2),(17,30),(0,44),(-17,30)],9,bz,(0,0,0),b=1.2)
        for s in (-1,1):
            with a.groupe((s*11,0,38.5),(0,s*39.5,0)):
                a.bloc((0,0,0),(31,13,4),o,1.2)
                for i in range(6):a.bloc((-13+i*5.2,0,2.4),(1.6,13.6,1.8),a.or_pale,.5)
        a.fil([(0,-6.6,48.5),(0,6.6,48.5)],2.3,o,lisse=0);a.perle((0,-7,48.5),2.6,a.jade)
        a.bloc((0,0,3),(40,12.5,4),o,1.2)
        lu=a.verre_lampe((0,-6,20),17,'#fffbe0','#ffce62','#e0861f',2.1)
        por=[(-5,6),(5,6),(5,17)]+[(5*cos(w),17+5*sin(w)) for w in np.linspace(.2,pi-.2,8)]+[(-5,17)]
        a.plaque(por,1.6,lu,(0,-4.6,0),b=.2)
        for s in (-1,1):a.bloc((s*11,-4.6,17),(6,1.6,8),lu,.3)
        for s in (-1,1):
            a.bloc((s*11,-5.6,17),(1.1,1.4,9),o,.3);a.bloc((s*11,-5.6,17),(7,1.4,1.1),o,.3)
        a.fil([(p[0]*1.18,-5.4,p[1]*1.03+.0) for p in por],.95,o,True,0)
        a.anneau3(3.4,3.4,.9,a.or_pale,(0,-4.8,32),(90,0,0));a.halo((0,-6,20),30,'#ffc050',.5)
        a.anneau3(4,4,1.2,o,(0,0,53),(90,0,0))


@objet('seven_keys',az=-12,el=10)
def seven_keys(a):
    # Trousseau : sept clés différentes en éventail sur un grand anneau.
    o=a.or_
    a.anneau3(27,27,2.6,a.metal('fer'),(0,0,0),(90,0,0),n=80)
    a.perle((0,0,27),4.4,o);a.anneau3(4,4,1.3,o,(0,0,33.4),(90,0,0))
    mats=[a.or_,a.metal('cuivre',.3),a.metal('argent',.26),a.or_pale,a.metal('fer',.3),a.metal('cuivre',.35,.55),a.bronze]
    al=random.Random(6)
    for i,m in enumerate(mats):
        w=(i-3)*20.5
        rr=radians(w)
        L=(48,56,50,62,52,58,46)[i]
        with a.groupe((27*sin(rr),(i%2)*-3.4-(3 if i==3 else 0),-27*cos(rr)),(0,-w,(al.uniform(-14,14)))):
            f=i%7
            if f in (0,5):
                for x,z in ((-5,-3),(5,-3),(0,-9)):a.anneau3(4.6,4.6,1.5,m,(x,0,z-3),(90,0,0),n=26)
            elif f==1:a.plaque([(9*cos(q)*(1 if j%2 else .72),-8+9*sin(q)*(1 if j%2 else .72)) for j,q in enumerate(np.linspace(0,2*pi,17)[:-1])],3.6,m,b=.8,trous=([(3.2*cos(q),-6+3.2*sin(q)) for q in np.linspace(0,-2*pi,17)[:-1]],))
            elif f==2:a.anneau3(9,6.6,1.9,m,(0,0,-8),(90,0,0));a.perle((0,0,-8),2.6,a.jade)
            elif f==3:
                a.anneau3(10,10,2.2,m,(0,0,-10),(90,0,0));a.etoile3((0,-1.,-10),(8,2,8,2,8,2,8,2),2,m)
            elif f==4:a.plaque([(-8,0),(8,0),(8,-15),(-8,-15)],3.8,m,b=.9,trous=([(-4,-4),(-4,-11),(4,-11),(4,-4)],))
            else:a.anneau3(8,9.5,2.,m,(0,0,-9),(90,0,0));a.fil([(-7,0,-9),(7,0,-9)],1.3,m,lisse=0)
            n=2+(i%3)
            cle(a,m,L-16,2.5,tuple((k*(5.4 if n>2 else 7.),(11,7.5,12,8)[(k+i)%4]) for k in range(n)),3.9,3.6,(0,0,-17),bagues=True,sens=1 if i%2 else -1)


@objet('last_link',az=-26,el=20)
def last_link(a):
    # Demi-maillon colossal : rouille, cassure vive encore chaude, une mousse qui commence.
    n_=Noeuds
    m,p=matiere('Rouille');n=n_(m)
    pos=n('NewGeometry').outputs['Position']
    g=n('TexNoise',Vector=pos,Scale=.07,Detail=9.,Roughness=.68).outputs[0]
    col=n.rampe(g,((.30,lin('#2a1a16')),(.44,lin('#6e3a22')),(.52,lin('#4a4e55')),(.62,lin('#8a8f96')),(.72,lin('#a8582c'))))
    col=n.melange(n.calcul('MULTIPLY',n.arete(1.8,6.),.8),col,lin('#e2b48c'))
    col=n.melange(n.creux(12.,1.4),lin('#140c0a'),col)
    n.vers(Base_Color=col,Metallic=n.rampe(g,((.48,(0,0,0)),(.56,(.9,.9,.9)),(.66,(.9,.9,.9)),(.70,(0,0,0)))),Roughness=.5,Normal=n.bosse(g,.8,2.))
    # Corps en U, section presque carrée.
    q=[(-34,0,22),(-36,0,2),(-34,0,-14),(-24,0,-31),(-6,0,-38),(12,0,-37),(28,0,-27),(36,0,-10),(37,0,10),(36,0,38)]
    pts=[Vector(v) for v in a.courbe(q,8)]
    S=[(13*abs(cos(w))**.55*np.sign(cos(w)),12*abs(sin(w))**.55*np.sign(sin(w))) for w in np.linspace(0,2*pi,28,endpoint=False)]
    som,F=[],[]
    N=len(pts)
    for i,c in enumerate(pts):
        T=(pts[min(N-1,i+1)]-pts[max(0,i-1)]).normalized();B=Vector((0,1,0));U=T.cross(B)
        k=1+.05*sin(i*.7)+.03*sin(i*1.9)
        som+=[tuple(c+U*(x*k)+B*(y*k)) for x,y in S]
    K=len(S)
    F=[(i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j) for i in range(N-1) for j in range(K)]
    a.maille(som,F,m,angle=50)
    # Cassures cristallines incandescentes.
    ch=a.verre_lampe((0,0,0),1,'#fff2c0','#ff9a2c','#c93a08',1.)
    for (c,T) in ((pts[0],Vector((.05,0,1))),(pts[-1],Vector((-.02,0,1)))):
        v=a.verre_lampe(tuple(c+T*4),16,'#fff6d0','#ff9c34','#7a1f08',1.7)
        for i in range(17):
            w=i*2.4;r=10.5*math.sqrt(i/17)
            a.cristal(tuple(c+Vector((r*cos(w),r*sin(w),-3))),(cos(w)*.12,sin(w)*.12,1),3.7,8+a.alea.uniform(-2,6)*(1.2-r/14),v if i%3 else a.metal('argent',.3),5,.5,1.)
        a.halo(tuple(c+T*5),26,'#ff8a2e',.5)
    # Gravure et mousse.
    for w in (-.5,.0,.5):a.fil([(6+30*w-4,-12.6,-37+abs(w)*8),(6+30*w,-13.,-33+abs(w)*8),(6+30*w+4,-12.6,-37+abs(w)*8)],1.,a.or_,lisse=4)
    ve=a.uni('#6f9a3e',.8,clair='#cfe68a')
    for x,z,r in ((-31,-18,4.),(-27,-25,3.4),(-34,-10,3.),(-22,-27,3.)):a.perle((x+3,-9,z+8),r,ve,(1.2,.8,.8),n=12)
    for x,z,v in ((-28,-12,(-.3,-.6,.8)),(-23,-19,(.4,-.6,.9)),(-26,-14,(.1,-.7,1.))):a.feuille((x,-11,z),v,12,ve)


@objet('free_rivet',az=-28,el=22)
def free_rivet(a):
    # Le rivet arraché, posé sur son bout de collier de cuivre ouvert.
    cu=a.metal('cuivre',.42,1.6);fe=a.metal('cuivre',.24)
    R=44
    # Arc de collier.
    q=[(R*cos(w),R*sin(w)*.92+8) for w in np.linspace(-.35*pi,1.18*pi,40)]
    som,F,K=[],[],8
    prof=[(-2.4,0),(-3.2,2),(-3.2,20),(-2.4,22),(2.4,22),(3.2,20),(3.2,2),(2.4,0)]
    for i,(x,y) in enumerate(q):
        n=Vector((x,(y-8)/.92,0)).normalized()
        for d,z in prof:som.append((x+n.x*d,y+n.y*d,z))
    F=[(i*K+j,(i+1)*K+j,(i+1)*K+(j+1)%K,i*K+(j+1)%K) for i in range(len(q)-1) for j in range(K)]+[tuple(range(K)),tuple(range((len(q)-1)*K,len(q)*K))[::-1]]
    a.maille(som,F,cu,angle=40)
    for z in (2.6,19.4):a.fil([(x*1.075,(y-8)*1.075+8,z) for x,y in q],1.1,a.bronze,lisse=0)
    for w in np.linspace(.15*pi,1.05*pi,6):a.perle((R*1.07*cos(w),R*1.07*sin(w)*.92+8,11),3.2,a.bronze,(1,1,1),n=14)
    # Rivet géant, tête martelée, tige tordue.
    with a.groupe((-14,-24,40),(-14,-62,-12),1.22):
        a.tour([(.1,17),(7,16.4),(13.5,13.5),(18.5,8.5),(20.6,3),(20.,.4),(18,-.8),(.1,-1)],fe,(0,0,0),lisse=0,n=26,onde=lambda w,t:1+.022*sin(w*5+t*9)+.018*sin(w*9))
        a.anneau3(9.6,9.6,1.6,a.bronze,(0,0,-1.6))
        a.fil([(0,0,-1),(0,0,-16),(1.5,0,-28),(5.5,0,-38)],((0,7.4),(.55,7.2),(.8,6.4),(1,5.4)),fe,lisse=6)
        for z in (-9,-14,-19):a.anneau3(7.2,7.2,.8,a.bronze,(0,0,z))
        for i in range(6):a.cristal((5+2.6*cos(i),2.6*sin(i),-36),(.3+.2*cos(i),.2*sin(i),-1),2.2,7+i%3*2,a.or_pale,5,.6,1.)


@objet('turn_file',az=-20,el=26)
def turn_file(a):
    # Lime usée du mur des tours : acier strié, manche poli par les mains, encoches comptées.
    ac=a.metal('argent',.34);bo=a.bois('rouge',2)
    with a.groupe((0,0,0),(0,48,0)):
        L=78
        som=[]
        a.bloc((0,0,L/2+4),(15,5,L),ac,1.,fuseau=(.62,.7))
        for i in range(30):
            z=7+i*2.45;w=15*(1-.38*(z/L))-2.2
            for s in (-1,1):a.bloc((0,-2.65*(1-.3*z/L)-.0,z),(w*1.02,.9,.75),a.metal('noir',.4),.15,(0,s*24,0))
        a.fil([(0,0,6),(0,0,-6)],((0,5.6),(1,3.4)),ac,lisse=0)
        a.tour([(6.6,0),(7.4,-2),(6.8,-5),(7,-6)],a.or_,(0,0,1),lisse=2,n=32)
        a.tour([(6,0),(7.4,-6),(8.6,-18),(7.2,-30),(8.4,-40),(7.4,-46),(3,-49),(.1,-49.4)],bo,(0,0,-4),lisse=5,n=36)
        for i in range(5):
            a.bloc((-4+i*1.9,-8.1+abs(i-2)*.35,-22),(.8,1.6,7),a.uni('#2a120a',.8),.2,(0,0 if i<4 else 52,0))
        a.corde([(5.4*cos(w),5.4*sin(w),-50+w*.0) for w in np.linspace(0,.1,2)],.5,a.bronze) if False else None
        a.anneau3(4,4,1.,a.bronze,(0,0,-55),(90,0,0))
        a.corde([(0,0,-58),(5,-1,-64),(9,-1,-60),(4,-1,-57)],1.1,a.cuir('#6b3a20'))
    li=a.or_pale
    for i in range(26):
        x=a.alea.gauss(20,10);z=a.alea.gauss(-2,4);a.perle((x*.7+2,-8+a.alea.uniform(-6,6),z-17),a.alea.uniform(.7,1.4),li,n=8)


@objet('split_seal',az=-10,el=28)
def split_seal(a):
    # Sceau de cire noire fendu : chaîne gravée, cassure rouge, rubans.
    ci=a.uni('#14121b',.22,vernis=1.,clair='#7f7ca0',grain=.12,eg=.05,bosse=2.)
    sang=a.uni('#b3262a',.35,sss=.2,clair='#ff9a86',vernis=.4)
    al=random.Random(8)
    R=38
    bosse=[1+.05*sin(2*pi*i/72*5+.6)+.045*sin(2*pi*i/72*3+2)+.02*sin(2*pi*i/72*11) for i in range(72)]
    fente=[(1.5,46),(-4,33),(4,22),(-3,10),(5,-2),(-2,-14),(4,-26),(-1.5,-46)]
    fe2=[p for p in fente]
    def moitie(s):
        arc=[(R*bosse[i]*cos(2*pi*i/72),R*bosse[i]*sin(2*pi*i/72)) for i in range(72)]
        from_=[p for p in arc if (p[0]-np.interp(-p[1],[-q[1] for q in fente],[q[0] for q in fente]))*s>0]
        an=sorted(from_,key=lambda p:math.atan2(p[1],p[0]*s))
        f=[q for q in fente if abs(q[1])<R*.95]
        pts=an+(f if s>0 else f)
        c=pts if s>0 else [(x,y) for x,y in pts]
        return an,f
    for s,(dx,dz,rot) in ((-1,(-5,2,7)),(1,(5.5,-3,-9))):
        an,f=moitie(s)
        contour=an+f
        with a.groupe((dx,0,dz),(0,rot,0)):
            a.plaque(contour,11,ci,(0,0,0),b=3.8,pas=1.2,res=5)
            # Bourrelet et motif.
            def dans(x,z):return (x-np.interp(-z,[-q[1] for q in fente],[q[0] for q in fente]))*s>1.6
            q=[(29*cos(w),29*sin(w)) for w in np.linspace(0,2*pi,120)]
            seg=[p for p in sorted(q,key=lambda p:math.atan2(p[1],p[0]*s)) if dans(*p)]
            a.fil([(x,-4.6,z) for x,z in seg],1.7,ci,lisse=0)
            for i in range(10):
                w=2*pi*(i+.5)/10;x,z=20*cos(w),20*sin(w)
                if dans(x-3*s*0,z) and dans(x-4*s,z):a.anneau3(6.2,3.6,1.3,ci,(x,-4.8,z),(90,0,0) if i%2 else (90,-degres(w)-90,0),n=24)
            # Cassure rouge.
            a.fil([(x+s*.6,0,z) for x,z in f],3.5,sang,lisse=0)
            a.fil([(x+s*1.2,-3.6,z) for x,z in f],((0,.8),(.5,1.5),(1,.8)),a.uni('#ff6a52',.4,vernis=.3),lisse=0)
    with a.groupe((0,0,0)):
        a.gemme3((-10,-6.4,2),5,a.metal('noir',.3),n=6);a.gemme3((11,-6.4,-1),4.4,a.metal('noir',.3),n=6)
    ru=a.tissu('#8e1f2b','#2a0508',.8,.5)
    for s in (-1,1):
        a.nappe(lambda u,v,s=s:(s*(8+16*(1-v)+4*sin(3*(1-v)))+(u-.5)*14,6+3*sin(6*v+s),-28-(1-v)*26-abs(u-.5)*12*(1-v)**5),8,26,ru,ep=.8)


# ================================================================ Recettes : papiers et livres
def feuillet(a,mat,W,H,haut=0.,bas=0.,cote=0.,onde=1.2,r=5.,ep=.55,nu=26,nv=60,decoupe=None,pose=(0,0,0),rot=(0,0,0)):
    """Feuille dressée face à -Y ; `haut` et `bas` = longueur enroulée vers l'avant (en tours), `cote` = coin soulevé."""
    Lh,Lb=haut*2*pi*r,bas*2*pi*r
    T=H+Lh+Lb
    def f(u,v):
        s=v*T
        x=(u-.5)*W
        y=onde*sin(u*3.1+v*4)+onde*.6*sin(v*7+u*2)
        if s<Lb:
            q=(Lb-s)/r;rr=r*(1-.045*q)
            return (x,y*0-rr*(1-cos(q))-.0,-H/2-rr*sin(q)*.96)
        if s>T-Lh:
            q=(s-(T-Lh))/r;rr=r*(1-.045*q)
            return (x,-rr*(1-cos(q)),H/2+rr*sin(q)*.96)
        z=-H/2+(s-Lb)
        k=max(0,u-.45)*max(0,1-v*1.5)*cote
        m=min(1,(s-Lb)/14)*min(1,(T-Lh-s)/14) if (Lb or Lh) else 1
        return (x-k*k*.02,y*m-k*.9,z+k*.35)
    with a.groupe(pose,rot):
        o=a.nappe(f,nu,nv,mat,ep=ep,masque=decoupe,lisse=1)
    return o,f


def papier(w,h,g,ton='#e2c693',bord=.6,taches=4):
    t=Toile(w,h,ton,g);t.vieillir('#7a4c22',bord,taches);return t


def cachet(a,pos,r,mat,rot=(0,0,0),motif='rose'):
    """Cachet de cire à bourrelet irrégulier."""
    with a.groupe(pos,rot):
        q=[(r*(1+.05*sin(5*w+.7)+.04*sin(3*w+2))*cos(w),r*(1+.05*sin(5*w+.7)+.04*sin(3*w+2))*sin(w)) for w in np.linspace(0,2*pi,60)[:-1]]
        a.plaque(q,r*.34,mat,(0,0,0),b=r*.12,pas=1.,res=3)
        a.anneau3(r*.70,r*.70,r*.075,mat,(0,-r*.17,0),(90,0,0),n=40)
        if motif=='rose':a.etoile3((0,-r*.16,0),(r*.62,r*.2,r*.42,r*.2)*2,r*.16,mat,relief=r*.12)
        elif motif=='vague':
            a.fil([(x*r*.55,-r*.2,z*r*.55) for x,z in ((-.9,-.6),(-.5,.2),(.1,.75),(.75,.5),(.7,-.1),(.3,-.05),(.35,.25))],((0,r*.03),(.5,r*.12),(1,r*.04)),mat,lisse=6)


@objet('oath_copy',az=-20,el=10)
def oath_copy(a):
    # La copie intacte du serment : charte haute, enroulée aux deux bouts, grand sceau d'or pendu.
    t=papier(620,960,21,'#ecd6a4',.35,2)
    t.trait([(9,12),(91,12),(91,88),(9,88),(9,12)],1.,'#b98a3c',1);t.trait([(12,14),(88,14),(88,86),(12,86),(12,14)],.45,'#b98a3c',1)
    t.vague(50,24,.42,'#b8892f',None,1)
    t.coup('M22 24 C 28 20 32 28 36 24',((0,.4),(.5,1.8),(1,.4)),'#b8892f',1);t.coup('M64 24 C 68 20 72 28 78 24',((0,.4),(.5,1.8),(1,.4)),'#b8892f',1)
    t.lignes(20,37,80,66,8,'#4b2c18',1.35)
    for x in (24,42,60):t.coup('M%d 76 C %d 71 %d 81 %d 74'%(x,x+4,x+7,x+13),((0,.4),(.4,1.9),(1,.3)),'#4b2c18')
    m=a.peint(t,.82,.35,.05,double='#c9a467')
    feuillet(a,m,70,92,1.35,1.2,0,.9,5.2)
    for z in (46,-46):
        for s in (-1,1):a.tour([(.1,0),(3.4,0),(3.8,1.5),(2.2,3),(4.2,5.4),(3.6,8),(.1,9.4)],a.or_,(s*35.4,-5,z+(3.4 if z>0 else -3.4)),(0,s*90,0),lisse=3,n=24)
    ru=a.tissu('#1f6f73','#052326',.7,.5)
    for s,l in ((-1,30),(1,25)):
        a.nappe(lambda u,v,s=s,l=l:(18+s*(3+7*(1-v))+(u-.5)*7,-8.4-1.4*sin(4*v),-34-(1-v)*l-abs(u-.5)*7*(1-v)**5),5,16,ru,ep=.6)
    cachet(a,(18,-11,-34),12.5,a.or_,(0,0,0),'rose')


@objet('cut_page',az=-30,el=14)
def cut_page(a):
    # Le talon : dos de registre décousu, fils rouges et page tranchée net au premier tiers.
    cu=a.cuir('#5d2f1c','#c98d5a');H=112
    a.tour([(8,-H/2),(8,H/2)],cu,(0,0,0),(0,0,-90),arc=200,n=22)
    a.tour([(6.6,-H/2),(6.6,H/2)],cu,(0,0,0),(0,0,-90),arc=200,n=22)
    for z in (-H/2,H/2):a.fil([(8*cos(w)*1.,8*sin(w),z) for w in np.linspace(radians(80),radians(280),14)],1.,cu,lisse=0)
    a.bloc((4,7.4,0),(16,1.6,H),cu,.7);a.bloc((4,-7.4,0),(12,1.6,H),cu,.7)
    for z in (-38,-13,13,38):a.fil([(8.4*cos(w),8.4*sin(w),z) for w in np.linspace(radians(70),radians(290),14)],1.5,a.bronze,lisse=0)
    # Feuilles : une pile courte, puis le talon de la page coupée.
    r=random.Random(4)
    for i,(w,y) in enumerate(((15,4.6),(18,2.6),(16,.6))):
        t=papier(160,700,30+i,'#d9bc88',.4,1)
        a.nappe(lambda u,v,w=w,y=y:(1+u*w,y+.8*sin(v*5+u*3),(v-.5)*(H-6)),6,30,a.peint(t,.85,.3,0),ep=.5)
    t=papier(420,900,40,'#efd9ab',.25,2)
    for i in range(13):
        y=10+i*6.3;t.trait([(12,y),(100,y+.2)],1.1,'#4b2c18') if i in (0,) else None
        x=12
        while x<100:
            w=r.uniform(9,22);t.trait([(x+j*w/8,y+r.uniform(-.55,.55)) for j in range(9)],1.5,'#4b2c18');x+=w+5
    t.coup('M10 92 C 40 88 70 95 100 90',((0,1),(.5,2.6),(1,2.6)),'#a5261f')
    lar=lambda v:39+5*(v-.5)+1.4*sin(v*9)
    a.nappe(lambda u,v:(1+u*lar(v),-3.2-6*sin(u*1.5)**2+1.6*sin(v*4+1)*u,(v-.5)*(H-3)),16,50,a.peint(t,.82,.3,.05,double='#d5b67f'),ep=.6)
    # Fil de couture rouge.
    ro=a.tissu('#b52a24')
    for z in (-46,-30,-14,2,18,34):a.fil([(2,-5.6,z),(1,-6.6,z+5),(2,-5.6,z+11)],.75,ro,lisse=4)
    a.fil([(2,-6,45),(6,-9,52),(14,-10,49),(17,-10,40),(15,-10.5,33)],((0,.75),(1,.4)),ro,lisse=6)
    # Le grattoir qui a tranché.
    with a.groupe((47,-10,-26),(0,-16,0)):
        a.plaque([(-3.4,0),(3.4,0),(3.4,22),(-3.4,34)],1.2,a.metal('argent',.25),(0,0,0),b=.4)
        a.tour([(.1,-32),(3,-31),(4.2,-24),(3.2,-10),(4,-2),(3.8,0),(.1,0)],a.bois('noyer',2),lisse=4,n=20)
        a.tour([(4.1,-2),(4.3,0),(3.7,3),(.1,3)],a.or_,n=20)


def pont_ligne(a,p,q,mat,creux=5.,r=.8):
    m=((p[0]+q[0])/2,(p[1]+q[1])/2-1,(p[2]+q[2])/2-creux)
    a.fil([p,m,q],r,mat,lisse=8)


@objet('linked_chart',az=-14,el=12)
def linked_chart(a):
    # Trois morceaux de carte recousus par de petits ponts de cuivre ; les cités sont des clous de jade.
    bo=a.bois('noyer',2);cu=a.metal('cuivre',.28);r=random.Random(9)
    F=[]
    formes=[[(-62,30),(-27,37),(-23,20),(-28,4),(-22,-14),(-30,-34),(-60,-30),(-65,-4)],
            [(-17,38),(14,33),(19,14),(13,-3),(20,-22),(12,-39),(-15,-35),(-9,-16),(-16,2),(-10,19)],
            [(26,33),(58,39),(65,8),(60,-32),(27,-36),(32,-18),(25,0),(31,16)]]
    for i,(q,y,rot) in enumerate(zip(formes,(0,-3,1),(-3,2,-2))):
        t=papier(420,760,50+i,'#dcbf8b',.75,3)
        t.taches('#6fa39a',((r.uniform(25,75),r.uniform(20,80),r.uniform(20,32)) for _ in range(2)),.42)
        for k in range(5):
            y0=14+k*17;t.coup([(4+92*j/20,y0+3*sin(j*.7+k+i)) for j in range(21)],((0,.4),(.5,1.3),(1,.4)),'#8a6a42')
        for _ in range(5):
            x0,y0=r.uniform(15,85),r.uniform(12,88)
            t.trait([(x0-7,y0+3),(x0,y0-3.4),(x0+7,y0+3)],1.5,'#6b4626');t.trait([(x0+1,y0+3),(x0+6,y0-1.4),(x0+12,y0+3)],1.2,'#6b4626')
        q2=[(x+r.uniform(-1.1,1.1),z+r.uniform(-1.1,1.1)) for x,z in repartir(q+[q[0]],4.5)[:-1]]
        a.plaque(q2,1.6,a.peint(t,.85,.3,0),(0,y,0),(90,rot,0),b=.35,pas=1.6)
    jade=a.jade;o=a.or_
    P=[(-48,-3,16),(-33,-3,-16),(-6,-6,20),(4,-6,-8),(4,-6,-28),(38,-2.5,19),(48,-2.5,-6),(39,-2.5,-24)]
    for i,p in enumerate(P):
        a.tour([(.1,0),(5.2,0),(5.6,1.2),(4,2.6),(.1,3)],o,p,(90,0,0),n=24);a.perle((p[0],p[1]-3,p[2]),2.9,jade if i%3 else a.uni('#d8623f',.3,vernis=.8),n=20)
    # Ponts à tablier de lattes.
    for i,j in ((0,2),(1,3),(2,5),(3,6),(4,7)):
        p,q=Vector(P[i]),Vector(P[j]);p.y-=4;q.y-=4
        pts=[]
        for k in range(17):
            u=k/16;c=p.lerp(q,u);c.z-=5.5*sin(pi*u);c.y-=1.5*sin(pi*u);pts.append(c)
        d=(q-p).normalized();n=Vector((-d.z,0,d.x))
        for s in (-1,1):a.fil([tuple(c+n*(2.7*s)) for c in pts],.85,cu,lisse=0)
        for k in range(2,15):
            c=pts[k];a.fil([tuple(c-n*3.4),tuple(c+n*3.4)],.8,o if k%2 else cu,lisse=0)


def carte_dessin(t,r,cotes=True):
    """Littoral, relief, houle et chemins d'une carte ancienne, sans aucune lettre."""
    mer=np.asarray(t.im,np.float32)/255
    h,w=mer.shape[:2];y,x=np.mgrid[0:h,0:w]
    b=t.bruit(26)+.55*np.exp(-(((x/w-.45)/.30)**2+((y/h-.5)/.30)**2))
    terre=np.clip((b-.86)*22,0,1)
    trait=np.exp(-((b-.86)/.018)**2);tr2=np.exp(-((b-.80)/.010)**2)*.6
    bleu=np.array(hexa('#5fa39d'),np.float32)/255;vert=np.array(hexa('#efc97e'),np.float32)/255;enc=np.array(hexa('#5b3820'),np.float32)/255
    im=mer*.22+(bleu*(1-terre[...,None])+vert*terre[...,None])*.76*np.clip(mer.mean(2,keepdims=True)*1.35,0,1.15)
    im=im+(enc-im)*np.clip(trait+tr2,0,1)[...,None]*.85
    t.im=Image.fromarray((np.clip(im,0,1)*255).astype(np.uint8))
    for _ in range(9):
        x0,y0=r.uniform(25,68),r.uniform(25,75);t.trait([(x0-3,y0+2),(x0,y0-3),(x0+3,y0+2)],.9,'#5b3820')
    return t


@objet('pinned_map',az=-26,el=44)
def pinned_map(a):
    # La carte de Mahé : à plat, huit épingles de couleur, fil rouge, la huitième en pleine mer.
    r=random.Random(31)
    t=papier(900,660,31,'#dfc48f',.55,3);carte_dessin(t,r)
    t.vieillir('#6b3f1c',.5,1)
    t.trait([(50,1),(50,99)],.5,'#a98755');t.trait([(1,50),(99,50)],.5,'#a98755')
    m=a.peint(t,.82,.3,0.,double='#caa56a')
    W,H=112,80
    def f(u,v):
        x,y=(u-.5)*W,(v-.5)*H
        k=max(0,u+v-1.55);k2=max(0,.42-u-v)
        z=1.4+1.6*abs(sin((u-.5)*pi))*.9+1.3*abs(sin((v-.5)*pi))+34*k*k+38*k2*k2+.6*sin(u*9+v*5)
        return (x-9*k*k*3+22*k2*k2,y-9*k*k*3+22*k2*k2,z)
    a.nappe(f,40,30,m,ep=.7)
    U=[(.20,.30),(.33,.62),(.45,.36),(.55,.72),(.64,.48),(.52,.20),(.74,.76),(.86,.24)]
    C=['#d8432f','#e9a52c','#2f9d8a','#5a6fc4','#e07fa0','#8dbb4a','#f0e3c0','#1f2b3a']
    T=[]
    for i,((u,v),c) in enumerate(zip(U,C)):
        p=Vector(f(u,v));d=Vector((r.uniform(-.22,.22),r.uniform(-.16,.1),1)).normalized();L=20 if i<7 else 26
        a.fil([tuple(p-d),tuple(p+d*L)],.75,a.metal('argent',.22),lisse=0)
        a.perle(tuple(p+d*(L+2.6)),4.9 if i<7 else 6.,a.uni(c,.18,vernis=1.,grain=.02),n=28)
        if i==7:a.anneau3(6.3,6.3,.9,a.or_,tuple(p+d*(L+2.6)))
        T.append(p+d*(L*.42))
    ro=a.tissu('#c22f2a')
    q=[]
    for p,s in zip(T,T[1:]):
        for k in range(8):
            u=k/8;c=p.lerp(s,u);c.z-=3.2*sin(pi*u);q.append(tuple(c))
    q.append(tuple(T[-1]));a.fil(q,.62,ro,lisse=0)


@objet('debt_ledger',az=-24,el=26)
def debt_ledger(a):
    # Huit cents ans de loyer : le rouleau énorme et sa facture qui dégringole en accordéon.
    r=random.Random(8)
    t=papier(420,2000,60,'#e9d2a0',.3,3)
    for x in (62,80):t.trait([(x,1),(x,99)],.7,'#b34a34')
    for i in range(62):
        y=2.+i*1.56
        x=10
        while x<r.uniform(38,56):
            w=r.uniform(6,15);t.trait([(x+j*w/6,y+r.uniform(-.14,.14)) for j in range(7)],1.7,'#4b2c18');x+=w+4
        for x0,x1 in ((66,75),(84,r.uniform(90,94))):t.trait([(x0+(x1-x0)*j/5,y+r.uniform(-.12,.12)) for j in range(6)],1.8,'#4b2c18' if x0<80 else '#a02a1e')
        if i%8==7:t.trait([(8,y+.8),(94,y+.8)],.8,'#8a6237')
    m=a.peint(t,.84,.3,0.,double='#d3b47c')
    W,R=58,19
    # Trajectoire : tour du rouleau, chute, plis d'accordéon sur le sol.
    prof=[(R*sin(w)*-1,34+R*cos(w)) for w in np.linspace(-1.2,pi/2,18)]
    prof=[(-R*sin(w),34+R*cos(w)) for w in np.linspace(-1.2,pi/2+.1,20)]
    prof+=[(-R-1,24),(-R-3,14)]
    y,z=-R-6,8
    pl=[(-26,2.2),(-52,3.4),(-55,5.8),(-35,7.2),(-33,9.6),(-55,10.6)]
    chute=[(-R-2.5,16),(-R-5,8),(-R-10,3),(-R-18,1.2),(-R-29,1.4),(-R-34,3.6),(-R-30,6.4),(-R-18,6.6),(-R-15,9.0),(-R-19,11.4),(-R-31,10.6),(-R-41,8.6),(-R-46,3.4),(-R-52,1.),(-R-62,1.2),(-R-68,3.4)]
    q=a.courbe(prof[:-2]+chute,6)
    s=[0.]
    for p1,p2 in zip(q,q[1:]):s.append(s[-1]+math.dist(p1,p2))
    s=np.array(s)/s[-1]
    ys=np.array([p[0] for p in q]);zs=np.array([p[1] for p in q])
    a.nappe(lambda u,v:((u-.5)*W+1.6*sin((1-v)*5)*(1-v),float(np.interp(1-v,s,ys)),float(np.interp(1-v,s,zs))+.35*sin(u*6)),8,150,m,ep=.6)
    # Corps du rouleau : spirale visible aux extrémités.
    pap=a.papier_tranche()
    a.tour([(.1,-W/2+.6),(R-1.4,-W/2+.6),(R-.9,-W/2+1.2),(R-.9,W/2-1.2),(R-1.4,W/2-.6),(.1,W/2-.6)],a.uni('#dcc08a',.8),(0,0,34),(0,90,0),n=48)
    for sx in (-1,1):
        q2=[(sx*(W/2-.3),(4+w*.255*3.05)*cos(w),34+(4+w*.255*3.05)*sin(w)) for w in np.linspace(0,2*pi*2.9,90)]
        a.fil(q2,.75,a.uni('#8d6a40',.8),lisse=0)
        a.tour([(.1,0),(3.4,0),(4,2),(2.4,4),(5,7),(4.4,10),(.1,11.6)],a.bois('noyer',2),(sx*W/2,0,34),(0,sx*90,0),lisse=3,n=24)
        a.anneau3(4.2,4.2,1.,a.or_,(sx*(W/2+1),0,34),(0,90,0))
    # Berceau.
    for sx in (-1,1):
        a.plaque([(-18,0),(18,0),(15,8),(9,22),(5,27),(-5,27),(-9,22),(-15,8)],5,a.bois('chene',1),(sx*(W/2+7.),0,0),(90,0,90),b=1.2)
    a.planche_bois((0,8,4),(W+12,6,5),'chene')


@objet('erased_line',az=-26,el=16)
def erased_line(a):
    # Une page penchée, une seule ligne raturée d'un trait rouge épais qui a bavé.
    t=papier(640,820,70,'#ead3a2',.42,3)
    for y in (13,21,29,37,61,69,77,85):t.lignes(14,y,88,y+.01,2 if False else 1,'#5a3a20',1.25) if False else None
    r=random.Random(12)
    for i,y in enumerate((12,20,28,36,60,68,76,84)):
        x=14;fin=88 if i not in (3,7) else 56
        while x<fin:
            w=r.uniform(6,15);t.trait([(x+j*w/9,y+r.uniform(-.6,.6)) for j in range(10)],1.5,'#5a3a20');x+=w+3.4
    x=14
    while x<86:
        w=r.uniform(7,14);t.trait([(x+j*w/9,48+r.uniform(-.8,.8)) for j in range(10)],2.1,'#3a2010');x+=w+3.4
    t.coup('M8 49.6 C 24 46 40 51 60 47 C 74 44.6 84 49 94 46',((0,3.),(.2,7.5),(.6,6.),(.9,8.),(1,1.5)),'#b3211d')
    t.coup('M12 46.5 C 34 50 56 45 90 50',((0,1.),(.4,4.4),(1,1.)),'#8f1512')
    for x,y,k in ((95,43,1.6),(90,54,1.1),(70,53.4,1.3),(71,57.5,.8),(24,54,1.2),(40,42.5,.9)):t.rond(x,y,k,'#b3211d')
    t.trait([(70,48),(70.4,58)],1.4,'#b3211d')
    m=a.peint(t,.8,.35,.05,double='#c9a469')
    W,H=74,96
    def f(u,v):
        k=max(0,u*1.0+(1-v)-1.42)
        return ((u-.5)*W-k*k*40,-1.5*sin(u*3.2+v*2)-2.4*sin(v*pi)*.5-k*38,(v-.5)*H+k*k*70)
    with a.groupe((0,0,0),(-12,9,0)):
        a.nappe(f,30,40,m,ep=.7)
        for i in range(2):
            t2=papier(300,380,72+i,'#d8bb85',.45,1)
            a.nappe(lambda u,v,i=i:((u-.5)*W+3.5*(i+1),2.4*(i+1)-1.2*sin(u*3+v),(v-.5)*H-2.4*(i+1)),12,14,a.peint(t2,.85,.2,0),ep=.6,rot=(0,2.5*(i+1),0))
        a.gemme3((-W/2+7,-3.4,H/2-7),3.6,a.jade,serti=a.or_)


@objet('bridge_page',az=-24,el=20)
def bridge_page(a):
    # Le treizième jour : page pliée en quatre, le pont coupé dessiné à l'encre, bord brûlé, treize entailles.
    t=papier(960,620,80,'#e3cd9e',.35,3)
    enc='#3d2716';ble='#4f8d8c'
    t.taches('#8fb5a6',((18,82,26),(52,96,22),(84,84,28)),.5)
    for k in range(4):t.coup([(3+94*j/30,80+k*4.4+1.6*sin(j*.8+k)) for j in range(31)],((0,.5),(.5,1.6),(1,.5)),ble)
    # Deux falaises, tablier rompu.
    t.aplat('M4 40 L 26 38 C 29 48 25 58 28 74 L 4 78 Z','#a98a5c');t.aplat('M96 38 L 72 40 C 70 52 75 60 71 74 L 96 78 Z','#a98a5c')
    for d in ('M4 40 L 26 38 C 29 48 25 58 28 74','M96 38 L 72 40 C 70 52 75 60 71 74'):t.trait(d,1.6,enc)
    for x in (9,15,21):t.trait([(x,46),(x+2,70)],.7,'#6b4a2a')
    for x in (78,84,91):t.trait([(x,46),(x-2,70)],.7,'#6b4a2a')
    for q in ('M20 34 C 30 41 36 42 42 41 L 45 47','M20 38.5 C 30 46 36 47 41 46.4 L 43 52','M80 34 C 70 41 64 42 60 41 L 57 48','M80 38.5 C 70 46 64 47 60.6 46.4 L 58.6 54'):t.trait(q,1.5,enc)
    for i in range(8):
        x=22+i*2.7;t.trait([(x,35.4+i*.85),(x+.3,40+i*.85)],1.1,enc);x=78-i*2.4;t.trait([(x,35.4+i*.85),(x-.3,40+i*.85)],1.1,enc)
    for x in (20,80):t.trait([(x,22),(x,42)],2.2,enc);t.trait([(x-3,24),(x+3,24)],1.6,enc)
    t.coup('M50 36 L 47 44 L 53 48 L 49 58',((0,1.),(.5,3.),(1,.6)),'#b8291f')
    for i in range(13):
        x=26+i*4;t.trait([(x,12),(x+.6,19)],1.5,'#b8291f' if i==12 else enc)
    b=np.asarray(t.im,np.float32);h_,w_=b.shape[:2];yy,xx=np.mgrid[0:h_,0:w_]
    d=np.hypot((xx/w_-1.02)*1.3,yy/h_+.04)*(.9+.2*t.bruit(10))
    k=np.clip(1-(d-.29)/.17,0,1)[...,None]
    t.im=Image.fromarray(np.clip(b*(1-k**.8*.93)+np.array((70,30,8))*k*(1-k)*1.6,0,255).astype(np.uint8))
    m=a.peint(t,.82,.35,.0,double='#cfae74')
    W,H=112,74;al=random.Random(4);de=[al.uniform(0,1) for _ in range(80)]
    def f(u,v):
        z=(v-.5)*H;x=(u-.5)*W
        y=9*abs(u-.5)*-1.+5.0*abs(v-.5)*1.+.8*sin(u*8+v*3)
        return (x*.97,y,z)
    def garde(u,v):
        k=(1-u)*1.0+(1-v)*1.0
        d=math.hypot((u-1.02)*1.3,(v-1.04))
        w=math.atan2(v-1.04,u-1.02)
        return d>.27+.035*sin(w*9)+.02*sin(w*17+1)
    with a.groupe((0,0,0),(-14,-5,0)):
        a.nappe(f,96,64,m,ep=.7,masque=garde,lisse=0)
        br=a.uni('#1a100b',.95);bv=a.lumiere('#ff7a28',1.4)
        q=[]
        for w in np.linspace(pi*1.02,pi*1.52,34):
            d=.285+.035*sin(w*9)+.02*sin(w*17+1);u,v=1.02+d*cos(w)/1.3,1.04+d*sin(w)
            if u<=1 and v<=1:q.append(tuple(Vector(f(u,v))+Vector((0,-.5,0))))
        a.fil(q,1.1,br,lisse=0)
        for p in q[2::5]:a.perle(tuple(Vector(p)+Vector((.8,-1.2,.6))),.8,bv,n=8)


@objet('council_card',az=-32,el=18)
def council_card(a):
    # Carton de table plié en chevalet : filet d'or, petit siège vide et huit points.
    t=Toile(760,460,'#f1e6cc',90);t.vieillir('#b08a52',.22,1)
    t.cadre(6,2.2,'#c08f3c',1);t.cadre(10.5,.8,'#c08f3c',1)
    for x,y in ((9.5,15.5),(90.5,15.5),(9.5,84.5),(90.5,84.5)):t.rond(x,y,5.4,'#c08f3c',1);t.rond(x,y,2.6,'#f1e6cc')
    # Siège, de face, dossier haut.
    enc='#1f5a5c'
    def b(q):t.aplat(q,enc)
    b([(41,26),(59,26),(58,56),(42,56)]);t.aplat([(44.4,31),(55.6,31),(54.8,51),(45.2,51)],'#f1e6cc');t.vague(50,41,.17,enc,None,0)
    b([(38,55),(62,55),(63,62),(37,62)]);b([(38.4,62),(41.6,62),(41,79),(38,79)]);b([(58.4,62),(61.6,62),(62,79),(59,79)])
    for i in range(8):
        w=pi*1.0+pi*i/7;x,y=50+30*cos(w),62+42*sin(w)
        t.rond(x,y,3.6,'#c08f3c' if i!=7 else '#c4392a',1 if i!=7 else 0)
    m=a.peint(t,.6,.4,.05)
    W,H=98,60
    a.nappe(lambda u,v:((u-.5)*W,-15*(1-v)-.5+.5*sin(u*4),v*H),14,12,m,ep=1.2)
    t2=Toile(200,120,'#d9c6a0',3)
    a.nappe(lambda u,v:((.5-u)*W,15*(1-v)+.8,v*H),6,6,a.peint(t2,.8),ep=1.2)
    a.fil([(-W/2,.2,H+.2),(W/2,.2,H+.2)],1.,a.or_,lisse=0)
    # Pique d'argent et brin de lavande de mer.
    ru=a.tissu('#1f6f73','#052326',.7,.5)
    a.nappe(lambda u,v:((u-.5)*W*1.01,-15*(1-(.10+.10*v))-1.7,(.10+.09*v)*H),14,3,ru,ep=.6)
    cachet(a,(0,-15.8,8.6),8.4,a.uni('#a82a26',.3,vernis=.7,sss=.1),(-14,0,0),'vague')
    a.bloc((0,0,-2),(112,46,4),a.bois('noyer',0),1.6)


# ================================================================ Recettes : livres, plumes, curiosités
def toile_cuir(w,h,c,g):
    t=fond_toile(w,h,c,g,(.62,.62));return t


@objet('returned_book',az=-32,el=16)
def returned_book(a):
    # L'histoire vue d'en bas : reliure d'eau profonde, ville renversée, corail et coquillages incrustés.
    t=toile_cuir(520,760,'#17506a',5)
    t.cadre(7,2.4,'#e3bd6d',1);t.cadre(11,.7,'#e3bd6d',1)
    o='#ecc878'
    # Ville suspendue la tête en bas, reflet au-dessous.
    t.trait([(16,30),(84,30)],1.6,o,1)
    for x,w,h,p in ((20,9,17,1),(31,8,26,1),(41,12,34,2),(55,9,24,1),(66,8,30,1),(76,7,15,1)):
        t.aplat([(x,30),(x+w,30),(x+w,30+h),(x+w/2,30+h+7),(x,30+h)],o,1)
        t.aplat([(x+w*.35,35),(x+w*.65,35),(x+w*.65,40),(x+w*.35,40)],'#17506a')
        if h>22:t.aplat([(x+w*.35,45),(x+w*.65,45),(x+w*.65,50),(x+w*.35,50)],'#17506a')
    for k in range(3):t.coup([(16+68*j/24,79+k*4.3+1.3*sin(j*.9+k*2)) for j in range(25)],((0,.4),(.5,2.2-.4*k),(1,.4)),'#7fd6cc',.4)
    for x in (30,50,70):t.coup('M%d 24 C %d 20 %d 20 %d 24'%(x-5,x-2,x+2,x+5),((0,.4),(.5,1.6),(1,.4)),o,1)
    cu=a.cuir('#17506a','#8fd3d6')
    L,H,E=66,96,24
    a.livre(L,H,E,cu,dos=4,fermoir=2,plat=a.peint(t,.42,.5,.1,vernis=.3))
    co=a.uni('#e0705a',.42,sss=.2,clair='#ffd9c6',vernis=.3)
    a.corail((((26,-14,-47),(.15,-.12,1),13,2.7),((27,-14,-47),(.75,-.1,.8),10,2.2),((25,-14,-47),(-.75,-.12,.75),9,2.1)),co,3,21,.7)
    a.perle((26,-13,-47.5),5.5,co,(1.3,1,.6))
    na=a.nacre_vive()
    for x,z,r in ((-27,-43,4.4),(-19,-46,3.2),(-31,-35,2.8)):
        a.tour([(.1,r*1.1),(r*.45,r*.95),(r*.9,r*.2),(r,0),(r*.8,-.2)],na,(x,-12.6,z),(90,0,0),n=16,onde=lambda w,t:1+.10*cos(w*8))
    a.nappe(lambda u,v:(6+(u-.5)*7,-1.5+2*sin(v*5),-48-v*17+(abs(u-.5)*-7)*v**6),4,10,a.tissu('#c8413a',None,.8,.5),ep=.6)


def pages_ouvertes(a,W,H,E,mg,md,y0=0.,cou=None,debord=3.,ondul=.7,rouge=True):
    """Livre ouvert à plat (dans XY), pli selon Y ; mg et md sont les matières des pages visibles."""
    pt=a.papier_tranche()
    def prof(u):return E*(.30+.95*math.exp(-((u-.24)/.26)**2)-.62*math.exp(-(u/.055)**2))-u*E*.10
    for s,m in ((-1,mg),(1,md)):
        def f(u,v,s=s):
            q=u if s>0 else 1-u
            return (s*q*W,(v-.5)*H,2+prof(q)+.0)
        a.nappe(f,30,8,m,ep=.35,lisse=1)
        som,F=[],[];n=24
        for k in range(n+1):
            q=k/n
            for y in (-H/2+.3,H/2-.3):som+=[(s*q*W,y,1.6),(s*q*W,y,1.8+prof(q))]
        for k in range(n):
            i=k*4
            F+=[(i,i+4,i+5,i+1),(i+2,i+3,i+7,i+6)]
        F.append((n*4,n*4+2,n*4+3,n*4+1))
        a.maille(som,F,pt,lisse=False)
    if cou:
        for s in (-1,1):a.bloc((s*(W/2+debord*.4),0,.6),(W+debord,H+debord*2,2.4),cou,.9)
        a.bloc((0,0,0),(8,H+debord*2,2.6),cou,.9)
    if rouge:
        a.nappe(lambda u,v:(2+(u-.5)*5+2*sin(v*4),H/2-H*1.16*(1-v) if v>.0 else 0,2.6+E*.42+2.2*sin(v*pi)*0+(-(max(0,.14-v)/.14)**1.*(E*.5+2))),4,40,a.tissu('#b02f2c',None,.8,.5),ep=.5)


@objet('meuble_atlas',az=-28,el=36)
def meuble_atlas(a):
    # Atlas du quai ouvert sur la rade : carte en double page, coins d'or, marque-page rouge.
    r=random.Random(77)
    t=papier(1400,920,77,'#e6cb94',.35,3)
    y,x=np.mgrid[0:t.h,0:t.w]
    X,Y=x/t.w*100,y/t.h*100
    b=t.bruit(18)
    cote=46+13*np.sin(Y*.075+.6)+7*np.sin(Y*.17)+14*(b-.5)-22*np.exp(-((Y-56)/13)**2)*0
    mer=np.clip((X-cote)*.9,0,1)[...,None]
    im=np.asarray(t.im,np.float32)/255
    bl=np.array(hexa('#3f9694'),np.float32)/255
    im=im*(1-mer*.80)+bl*(.75+.4*b[...,None])*mer*.80
    t.im=Image.fromarray((np.clip(im,0,1)*255).astype(np.uint8))
    enc='#5b3820'
    xc=lambda yy:46+13*sin(yy*.075+.6)+7*sin(yy*.17)
    for d,l in ((0,1.1),(3,.55),(5.5,.35)):
        q=[]
        yi=np.arange(0,100,1.);
        for yy in yi:
            i=min(t.h-1,int(yy/100*t.h));k=np.argmax(X[i]>cote[i]);q.append((X[i][k]+d,yy))
        t.trait(q,l,enc if d==0 else '#d9efe2')
    for i in range(16):
        x0,y0=r.uniform(8,34),r.uniform(10,90)
        if r.random()<.5:t.trait([(x0-3,y0+3.4),(x0,y0-3.6),(x0+3,y0+3.4)],.9,enc)
        else:
            t.aplat([(x0-2,y0),(x0+2,y0),(x0+2,y0+4),(x0-2,y0+4)],'#b5553a');t.aplat([(x0-2.8,y0),(x0,y0-4),(x0+2.8,y0)],'#3f4f63')
    q=[(17,84),(24,70),(20,55),(30,44),(36,34)]
    for i in range(24):
        p=np.array(a.courbe(q,8));k=p[int(i/24*(len(p)-1))];t.rond(k[0],k[1],.75,'#c0392b')
    t.trait([(33,31),(39,37)],1.6,'#c0392b');t.trait([(39,31),(33,37)],1.6,'#c0392b')
    for i in range(16):
        w=2*pi*i/16;l=15 if i%4==0 else (10 if i%2==0 else 6)
        t.aplat([(78+l*cos(w)*t.sy/t.sx,28+l*sin(w)),(78+2.4*cos(w+1.2)*t.sy/t.sx,28+2.4*sin(w+1.2)),(78+2.4*cos(w-1.2)*t.sy/t.sx,28+2.4*sin(w-1.2))],'#e9c26a' if i%2==0 else '#8a5a22',1 if i%2==0 else 0)
    t.rond(78,28,11,'#e9c26a',1,.8)
    t.aplat('M66 70 C 72 74 82 74 88 69 C 87 76 84 79 82 79 L 71 79 C 68 78 67 74 66 70 Z','#6b3a20');t.aplat('M76 44 L 87 66 L 76 67 Z','#f3e4bf');t.aplat('M74 48 L 74 67 L 67 66 Z','#e4cf9d');t.trait([(75,42),(75,71)],.9,'#4a2814')
    for k in range(6):
        x0,y0=r.uniform(62,94),r.uniform(82,94);t.coup([(x0-4+8*j/10,y0+.9*sin(j*1.3)) for j in range(11)],((0,.3),(.5,1.),(1,.3)),'#d9efe2')
    im=t.im
    g,d=Toile(700,920,'#ffffff',1),Toile(700,920,'#ffffff',1)
    m=t.w//2
    for q,(x0,x1) in ((g,(0,m)),(d,(m,t.w))):q.im=t.im.crop((x0,0,x1,t.h));q.dor=t.dor.crop((x0,0,x1,t.h))
    cu=a.cuir('#5b2a1c','#d09a62')
    pages_ouvertes(a,56,76,12,a.peint(g,.8,.3,0),a.peint(d,.8,.3,0),cou=cu)
    for sx in (-1,1):
        for sy in (-1,1):a.bloc((sx*56,sy*38.4,.7),(7,7,3.4),a.or_,1.)


@objet('abyss_primer',az=-24,el=16)
def abyss_primer(a):
    # Abécédaire d'enfant : grand carton debout, ouvert en accordéon, une image par case.
    enc='#20424a'
    pal=['#e9774f','#2f9d92','#f0b63c','#5877c0','#d85f7a','#7fae48']
    def dessin(t,k,cx,cy,c):
        e=1.
        if k==0:  # coquille
            for i in range(7):
                w=pi+pi*(i+.5)/7;t.coup([(cx,cy+7),(cx+12*cos(w),cy+6+15*sin(w)*.95)],((0,1.),(1,5.4)),'#fff3d6')
            t.rond(cx,cy+7,2.6,'#fff3d6')
        elif k==1:  # poisson
            t.aplat([(cx-10,cy),(cx-2,cy-7),(cx+7,cy-3),(cx+13,cy-7),(cx+12,cy+7),(cx+7,cy+3),(cx-2,cy+7)],'#fff3d6');t.rond(cx-5,cy-1,1.6,enc)
        elif k==2:t.vague(cx,cy,.27,'#fff3d6',None,0)
        elif k==3:  # étoile
            t.aplat([(cx+(11 if i%2==0 else 4.6)*sin(pi*i/5),cy-(11 if i%2==0 else 4.6)*cos(pi*i/5)) for i in range(10)],'#fff3d6')
        elif k==4:  # goutte
            t.aplat([(cx+x,cy+y) for x,y in chemin('M0 -12 C 4 -4 9 0 9 5 C 9 10 5 13 0 13 C -5 13 -9 10 -9 5 C -9 0 -4 -4 0 -12 Z')],'#fff3d6')
        else:  # méduse
            t.aplat([(cx+x,cy+y) for x,y in chemin('M-11 1 C -11 -14 11 -14 11 1 Z')],'#fff3d6')
            for x in (-7,-2.4,2.4,7):t.coup([(cx+x+1.2*sin(j*1.1),cy+1+j*1.7) for j in range(8)],((0,1.8),(1,.8)),'#fff3d6')
    def feuille(ks,g):
        t=Toile(380,560,'#f2e3bd',g);t.vieillir('#a9743c',.3,2)
        for i,k in enumerate(ks):
            y=6+i*46.5
            t.aplat([(8,y),(92,y),(92,y+42),(8,y+42)],pal[k]);t.trait([(8,y),(92,y),(92,y+42),(8,y+42),(8,y)],1.6,enc)
            t2=Toile(380,560,pal[k],g)
            cx,cy=50,(y+19)*t.sy/t.sx if False else y+20
            # Dessin en repère carré.
            sx,sy=t.sx,t.sy;t.sx=t.sy=t.ech*1.55
            dessin(t,k,50*sx/t.sx,cy*sy/t.sy,pal[k]);t.sx,t.sy=sx,sy
        return a.peint(t,.55,.3,0,vernis=.25)
    W,H=38,92
    x,y=-57,-6
    for i,(ks,s) in enumerate((((0,1),1),((2,3),-1),((4,5),1))):
        w=radians(28*s);dx,dy=W*cos(w),-W*sin(w)
        a.nappe(lambda u,v,x=x,y=y,dx=dx,dy=dy:(x+dx*u,y+dy*u,v*H),4,8,feuille(ks,5+i),ep=.8,lisse=0)
        rz=degres(math.atan2(dy,dx));n=Vector((-dy,dx,0)).normalized()
        c=Vector((x+dx/2,y+dy/2,H/2))+n*1.7
        a.bloc(tuple(c),(W+1.6,2.6,H+4),a.cuir('#1f6b6e','#9fe0d2'),.8,(0,0,rz))
        for z in (1,H-1):a.fil([(x,y-.9,z),(x+dx,y+dy-.9,z)],.9,a.or_,lisse=0)
        if i<2:
            for z in (16,46,76):a.anneau3(2.4,2.4,.8,a.or_,(x+dx,y+dy,z),(0,0,0))
        x+=dx;y+=dy
    na=a.nacre_vive()
    a.tour([(.1,7),(3,6.4),(7.4,2.4),(8.4,0),(7,-.4)],na,(x-3,y-3,H-6),(90,0,20),n=28,onde=lambda w,t:1+.09*cos(w*9))
    a.fil([(x-3,y-4,H-14),(x-1,y-8,H-26),(x-4,y-8,H-40)],((0,.9),(1,.6)),a.tissu('#d8574a'),lisse=6)


@objet('play_script',az=-26,el=20)
def play_script(a):
    # Brochure de théâtre, reliée au fil, et son masque blanc qui sourit d'un seul côté.
    t=papier(480,660,91,'#e9d5a8',.35,2)
    t.trait([(10,8),(90,8),(90,92),(10,92),(10,8)],1.3,'#9a2f2a')
    for d in ('M30 14 C 40 10 44 18 50 14 C 56 18 60 10 70 14','M30 88 C 40 84 44 92 50 88 C 56 92 60 84 70 88'):t.coup(d,((0,.5),(.5,2.6),(1,.5)),'#9a2f2a')
    t.lignes(20,22,82,46,5,'#4b2c18',1.4);t.lignes(20,60,82,82,5,'#4b2c18',1.4)
    m=a.peint(t,.82,.3,.05)
    with a.groupe((8,10,0),(-14,8,0)):
        for i in range(5):
            a.bloc((.8*(i-2),2.2*i,.5*(i%2)),(66,1.5,92),a.uni('#dcc594',.8) if i else a.papier_tranche(),.4,(0,(i-2)*.9,0))
        a.nappe(lambda u,v:((u-.5)*66-1.6,-1.2-2.2*max(0,u-.6)**1.5*4,(v-.5)*92),12,12,m,ep=.6)
        for z in (-32,-11,11,32):a.fil([(-30,-2,z),(-35.5,0,z),(-35.5,9,z),(-30,10,z)],.9,a.tissu('#b52a24'),lisse=4)
    # Masque.
    iv=a.uni('#f3ead8',.26,vernis=.9,sss=.1,clair='#ffffff',grain=.0,eg=.02)
    W,H=27,36
    def larg(y):return (1-abs(y)**2.9)**.5*(1-.16*max(0,-y))
    def vis(u,v):
        x,y=u*2-1,v*2-1
        X=x*larg(y);prof=16*(1-(x*x)*.95)*(1-y*y*.35)
        nez=6.5*math.exp(-(X/.14)**2)*math.exp(-((y+.02)/.28)**2)*(1.0 if y<.12 else math.exp(-((y-.12)/.22)**2))
        joue=2.2*(math.exp(-((X-.46)**2+(y+.22)**2)/.07)+math.exp(-((X+.46)**2+(y+.22)**2)/.07))
        return (X*W,-prof-nez-joue,y*H)
    def sur(X,y,d=0.):
        p=vis((X/larg(y)+1)/2,(y+1)/2);return (p[0],p[1]-d,p[2])
    def oeil(s,w):return (s*.40+.225*cos(w),.14+(.05 if s>0 else 0)+.095*sin(w)-.10*(cos(w)**2)+.05)
    def bouche(w):
        X=.48*cos(w);k=X/.48
        return (X,-.52+(.17*k*k if X>0 else .02*k*k)+.085*sin(w)*(1.15 if X>0 else .75)-.0)
    def dedans(q,X,y):
        n=False
        for (x0,y0),(x1,y1) in zip(q,q[1:]+q[:1]):
            if (y0>y)!=(y1>y) and X<(x1-x0)*(y-y0)/(y1-y0)+x0:n=not n
        return n
    W_=np.linspace(0,2*pi,41)[:-1]
    trous=[[oeil(-1,w) for w in W_],[oeil(1,w) for w in W_],[bouche(w) for w in W_]]
    def plein(u,v):
        y=v*2-1;X=(u*2-1)*larg(y)
        return not any(dedans(q,X,y) for q in trous)
    with a.groupe((-20,-26,-15),(-8,-6,-10)):
        a.nappe(vis,120,150,iv,ep=1.2,masque=plein,lisse=0)
        noir=a.uni('#0b080c',.95)
        a.nappe(lambda u,v:((u*2-1)*W*.80,-6+3*(u*2-1)**2,(v*2-1)*H*.78),6,6,noir,ep=.4)
        for q in trous:a.fil([sur(X,y,.6) for X,y in q],.95,a.or_,True,1)
        a.fil([vis(1,(y+1)/2) for y in np.linspace(-.995,.995,40)]+[vis(0,(y+1)/2) for y in np.linspace(.995,-.995,40)],1.7,a.or_,True,0)
        ro=a.uni('#d2574a',.4,vernis=.4)
        a.perle(sur(.52,-.20,.2),3.4,ro,(1,.35,1));a.perle(sur(-.52,-.20,.2),3.4,ro,(1,.35,1))
        a.etoile3(sur(0,.62,1.4),(8,2.4,5.4,2.4,8,2.4,5.4,2.4),2.2,a.or_)
        a.fil([sur(-.40,-.02,1.2),sur(-.42,-.14,1.4),sur(-.41,-.24,1.4)],((0,.3),(.7,1.7),(1,.6)),a.cristal_mat('#6fe0f0','#1c6e9a',.4),lisse=5)
        for s in (-1,1):
            ru=a.tissu('#a82a30','#2a0508',.8,.5)
            a.nappe(lambda u,v,s=s:(s*(25+13*(1-v)+3*sin(5*v)),-1+4*sin(6*v)+(u-.5)*2,5-40*(1-v)+(u-.5)*7),4,16,ru,ep=.6)


@objet('soup_notebook',az=-28,el=30)
def soup_notebook(a):
    # Cahier de cuisine fermé, ronds de bol, cuillère de bois glissée dedans.
    t=fond_toile(560,740,'#c79a5c',22,(.78,.42));t.vieillir('#6b3f1c',.45,0)
    t.taches('#7a2f12',((60,40,33),),.95);t.taches('#a8481c',((30,72,17),(78,78,11),(84,60,5),(20,38,6),(44,86,5)),.9)
    t.aplat([(17,10),(63,10),(63,25),(17,25)],'#f0dfb6');t.trait([(17,10),(63,10),(63,25),(17,25),(17,10)],1.,'#7a4a24');t.lignes(22,15,58,20.5,2,'#4b2c18',1.4)
    cu=a.cuir('#8a4b28','#dca46c')
    L,H=70,94
    with a.groupe((0,0,0),(-90,0,0)):
        pass
    a.bloc((2,0,5.5),(L-3,H-4,8),a.papier_tranche(),.6)
    a.bloc((0,0,.8),(L+3,H,1.8),cu,.7)
    def f(u,v):return ((u-.5)*(L+3),(v-.5)*H,10.6+2.6*max(0,u-.55)**2*6+.5*sin(v*5+u*3))
    a.nappe(f,16,18,a.peint(t,.72,.4,.05),ep=1.8)
    a.fil([(-L/2-1.5,-H/2+.5,5.6),(-L/2-1.5,H/2-.5,5.6)],5.4,cu,lisse=0)
    for y in np.linspace(-H/2+8,H/2-8,7):a.fil([(-L/2+7,y,12),(-L/2-2,y,12.4),(-L/2-7.4,y,6),(-L/2-2,y,-.4)],1.1,a.tissu('#e8d5a6'),lisse=5)
    # Pages cornées.
    for y,z in ((-20,8),(14,7)):a.nappe(lambda u,v,y=y,z=z:(L/2-4+u*7,y+v*16-u*2,z+u*u*2.4),4,4,a.uni('#ecd9ab',.8),ep=.4)
    # Cuillère : creux et manche sortant vers le haut.
    bo=a.bois('miel',1)
    with a.groupe((10,-2,16),(0,-3,-24)):
        def cu_(u,v):
            x,y=u*2-1,v*2-1;l=(1-abs(y)**2.2)**.5
            return (x*l*11.5,-26+y*16,(x*x*l*l+y*y)*5.5-4.5+1.5)
        a.nappe(cu_,20,22,bo,ep=2.2)
        a.fil([(0,-12,2.2),(0,8,2.8),(0,34,3.4),(0,64,3.6)],((0,3.4),(.12,2.3),(.8,2.7),(1,3.3)),bo,lisse=6)
        a.nappe(lambda u,v:((u*2-1)*9*(1-(v*2-1)**2)**.5,-26+(v*2-1)*13,.0),12,12,a.uni('#c04a0c',.55,clair='#f08a3a'),ep=.4)
    for x,y,r in ((26,-34,2.6),(31,-28,1.6),(22,-40,1.3)):a.perle((x,y,13.),r,a.uni('#c04a0c',.55,clair='#f08a3a'),(1.3,1,.35),n=16)


# ================================================================ Recettes : souvenirs et curiosités
@objet('trophy_plinth',az=-34,el=17)
def trophy_plinth(a):
    # Socle de strates empilées, frise de chronique en spirale, plateau de bronze qui attend sa victoire.
    st=a.pierre('sable',.22,.12);iv=a.pierre('ivoire');o=a.or_
    a.bloc((0,0,5),(76,76,10),iv,2.2);a.bloc((0,0,13.5),(66,66,7),a.pierre('ardoise'),1.8)
    for i,(z,w,h) in enumerate(((23,52,12),(36,49,14),(51,50,16))):
        a.bloc((0,0,z),(w,w,h-.8),st if i!=1 else iv,2.,(0,0,(1.5,-2.,1.)[i]),fuseau=.97)
    a.bloc((0,0,62),(62,62,6),iv,2.);a.bloc((0,0,67.5),(68,68,5),a.pierre('ardoise'),1.6)
    a.tour([(.1,0),(27,0),(29,1.4),(29,3.4),(26,4.6),(.1,4.6)],a.bronze,(0,0,70),n=64)
    a.anneau3(26.5,26.5,1.2,o,(0,0,74.4),n=72)
    a.etoile3((0,0,75.4),(17,5,11,5,17,5,11,5),4.4,o,(-90,0,0))
    for rz in (0,90,180,270):
        with a.groupe((0,0,0),(0,0,rz)):
            # Plaque de bronze à lignes gravées.
            a.plaque([(-17,24),(17,24),(17,46),(13,50),(-13,50),(-17,46)],2.6,a.bronze,(0,-26.3,0),b=.8)
            a.fil([(x,-27.9,z) for x,z in ((-15,26),(15,26),(15,45.4),(12.4,48),(-12.4,48),(-15,45.4))],.65,o,True,0)
            for k in range(4):
                z=43-k*4.2;a.fil([(-11+j*22*(1 if k<3 else .6)/9,-27.8,z+.5*sin(j*2.1+k)) for j in range(10)],.55,o,lisse=2)
            for s in (-1,1):a.perle((s*13.4,-27.8,28),1.1,o,n=10)
            a.gemme3((0,-27.6,55.5),3.,a.jade,serti=o)
    for sx in (-1,1):
        for sy in (-1,1):
            a.fil([(sx*34,sy*34,10),(sx*33,sy*33,17),(sx*27,sy*27,23)],((0,3.),(1,1.2)),a.bronze,lisse=5)
            a.perle((sx*33.4,sy*33.4,71),2.4,o)


@objet('captain_cup',az=-24,el=24)
def captain_cup(a):
    # La seconde tasse : céladon réparé à l'or, crête peinte, thé fumant et sa soucoupe.
    t=Toile(1200,420,'#8fc7b8',7,1)
    g=t.bruit(20);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.78+.36*g)[...,None],0,255).astype(np.uint8))
    for y,l in ((9,3.4),(14.5,1.2),(90,2.6)):t.trait([(0,y),(100,y)],l,'#e4b85e',1)
    for x in (16.6,50,83.3):t.vague(x,55,.80,'#17535c','#cbe8dc',0)
    r=random.Random(3)
    for d in ('M60 0 C 58 18 64 30 61 46 C 59 60 65 74 62 100','M61 46 C 66 50 70 44 76 52 C 79 58 82 56 86 66','M61 60 C 54 66 52 78 46 84'):t.coup(d,((0,2.6),(.5,1.5),(1,1.)),'#f0c566',1)
    em=a.terre('#a9d8c8','#4f9486',peint=t)
    a.tour([(20,6),(27,14),(31.5,26),(33,40),(33.5,46)],em,lisse=7,n=72)
    ei=a.terre('#d5eee2','#7fb9aa')
    a.tour([(33.4,46),(33.1,47.6),(31.6,47.6),(30.8,45),(29.6,30),(24,14),(.1,8)],ei,lisse=5,n=64)
    a.anneau3(32.5,32.5,.75,a.or_,(0,0,47.4),n=80)
    a.tour([(20.4,6.4),(19,4),(19,1.6),(16,1.6),(16,5),(.1,5)],ei,n=56);a.anneau3(19.3,19.3,.7,a.or_,(0,0,2),n=64)
    a.tour([(.1,39),(30.1,39)],a.uni('#a8551c',.08,vernis=1.,grain=.02,clair='#ffcf7a'),n=48)
    a.anneau3(29.2,29.2,.8,a.uni('#e09a3e',.1,vernis=1.),(0,0,39.2),n=64)
    a.feuille((7,-13,39.8),(.9,.4,.02),12,a.uni('#6d8f3a',.4,clair='#d6ea8f'),face=(0,-.2,1))
    # Anse en crête de vague.
    a.fil([(30,0,38),(41,0,43),(50,0,37),(49,0,25),(40,0,17),(27,0,15)],((0,3.2),(.35,3.),(.8,2.6),(1,3.2)),ei,lisse=9)
    a.fil([(44,0,43),(51,0,47),(55,0,42),(51,0,40)],((0,1.8),(.6,1.6),(1,.7)),ei,lisse=7)
    # Soucoupe.
    a.tour([(.1,1),(20,1),(36,4),(47,8),(48,9.4),(46.6,9.6),(35,6),(20,3),(.1,3)],ei,(0,0,-4),lisse=3,n=80)
    a.anneau3(47.6,47.6,.85,a.or_,(0,0,5.2),n=88);a.anneau3(33,33,.5,a.or_,(0,0,1.6),n=72)
    a.fil([(-22,-41.5,4.6),(-20,-36,2.8),(-24,-31,1.8),(-20,-27,.9)],((0,1.),(1,.5)),a.or_,lisse=5)
    va=a.voile_mat('#e9fbf6',.55,.75)
    a.fil([(-6,0,46),(-13,0,58),(-2,0,70),(-9,0,83),(-1,0,96)],((0,1.),(.3,4.6),(.7,3.4),(1,.3)),va,lisse=12)
    a.fil([(9,2,46),(16,2,56),(7,2,66),(13,2,77)],((0,1.),(.4,3.6),(1,.3)),va,lisse=12)


@objet('wind_bell',az=-20,el=6)
def wind_bell(a):
    # Clochette de verre à vent : battant emmailloté, bande de papier qui ne bouge jamais.
    t=Toile(1200,460,'#2b8f8b',3,1)
    g=t.bruit(18);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.72+.6*g)[...,None],0,255).astype(np.uint8))
    for x in (12,45,78):
        for d,w in (('M-14 6 C -6 -10 12 -8 10 4 C 8 12 -2 8 1 2',4.),('M-18 16 C -4 8 8 22 20 12',3.),('M-8 26 C 2 20 10 30 18 24',2.4)):
            t.coup([(x+p[0]*.62,44+p[1]*1.15) for p in chemin(d)],((0,.6),(.5,w*1.2),(1,.6)),'#f3e2b0',.8)
    t.trait([(0,95),(100,95)],5,'#e4b85e',1)
    m=a.terre('#4fb9b0','#125a60',peint=t)
    a.tour([(31,0),(33,1),(33.6,10),(32,24),(26,36),(15,44),(5,47),(.1,47.5)][::-1],m,(0,0,60),lisse=6,n=72)
    a.tour([(31,0),(31.4,10),(29,24),(20,36),(.1,42)],a.uni('#0f3d42',.3),(0,0,60),lisse=5,n=48)
    a.anneau3(32.2,32.2,1.5,a.or_,(0,0,60.4),n=72)
    a.tour([(.1,0),(7,0),(8,2),(5,5),(6,8),(2,11)],a.or_,(0,0,106),lisse=3,n=32);a.anneau3(4.6,4.6,1.2,a.or_,(0,0,121),(90,0,0))
    ro=a.tissu('#b52a2c',None,.6,.5)
    a.corde([(0,0,125),(2.4,0,129),(0,0,133),(-2.4,0,129),(0,0,125)],1.,ro)
    # Battant enveloppé de linge.
    a.fil([(0,0,96),(0,0,24)],.7,ro,lisse=0)
    li=a.tissu('#e8dcc0','#6f5f42',.5)
    a.perle((0,-2,56),8.4,li,(1,1,1.05))
    for w in (0,50,110):a.anneau3(8.7,8.7,.9,li,(0,-2,56),(70 if w else 20,w,w),n=36)
    a.nappe(lambda u,v:(6+7*(1-v)+(u-.5)*5,-9-2*(1-v),53-8*(1-v)),4,6,li,ep=.5)
    a.perle((0,0,40),2.6,a.jade)
    # Bande de papier.
    p=papier(280,620,9,'#f0dfb2',.35,1)
    for d,w in (('M20 24 C 40 10 86 12 78 26 C 72 36 44 32 50 24',7.),('M12 34 C 40 26 60 44 90 36',5.),('M24 46 C 46 40 60 54 82 48',4.)):p.coup(d,((0,1.),(.5,w),(1,1.)),'#2b8f8b')
    p.trait([(22,64),(78,64)],2.4,'#b5302c');p.trait([(22,68),(78,68)],1.2,'#b5302c');p.rond(50,82,11,'#b5302c',0,2.6);p.rond(50,82,4,'#b5302c')
    a.nappe(lambda u,v:((u-.5)*19,-.6*sin(u*pi),-8+v*44),4,20,a.peint(p,.8,.3,.05),ep=.7)
    a.fil([(-9.6,-.4,36),(0,-.6,38.4),(9.6,-.4,36)],.9,a.or_,lisse=0)
    a.gland((0,0,-8),20,8,ro)


@objet('blue_helmet',az=-36,el=10)
def blue_helmet(a):
    # Casque de guetteur trop grand : émail bleu, crête en vague, large visière et jugulaire.
    bl=a.metal('bleu',.26);o=a.or_
    a.tour([(33,0),(34,2),(33.6,16),(30,30),(22,41),(11,47),(.1,49)],bl,(0,0,0),lisse=6,n=72)
    a.tour([(30.5,0),(31,14),(27,28),(18,39),(.1,45)],a.uni('#2a1a12',.8),lisse=5,n=40)
    # Bord évasé, plus long sur la nuque.
    def bord(u,v):
        w=2*pi*u;k=1+.34*max(0,sin(w))+.10*max(0,-sin(w))
        r=33+v*(13*k)
        return (r*cos(w),r*sin(w)*1.02,2-(v**1.2)*(9+5*max(0,sin(w))))
    a.nappe(bord,72,8,bl,ep=1.6)
    a.fil([bord(i/72,1.) for i in range(72)],1.6,o,True,0)
    a.anneau3(34.2,34.2,1.9,o,(0,0,2.4),n=80);a.anneau3(33.9,33.9,.8,a.or_pale,(0,0,9.5),n=80)
    for i in range(18):
        w=2*pi*i/18;a.perle((34.3*cos(w),34.3*sin(w),6),1.35,o,n=10)
    # Crête.
    for x in (-1,1):pass
    a.plaque([(-37,16),(-36,30),(-26,44),(-12,53),(4,57),(18,56),(27,50),(31,42),(26,44),(19,42),(22,37),(16,40),(8,46),(-8,46),(-22,38),(-31,25),(-34,14)],4.4,o,(0,0,0),(90,0,90),b=1.4)
    for w in (-55,55):
        a.fil([(33*cos(radians(q))*sin(radians(w)),-33*cos(radians(q))*cos(radians(w)),3+46*sin(radians(q))) for q in range(0,85,12)],((0,1.8),(1,.8)),o,lisse=3)
    # Insigne : rose des vents sur nacre.
    with a.groupe((0,-33.6,19),(-14,0,0)):
        a.tour([(.1,0),(11.5,0),(12.4,1),(12.4,2.4),(11,3.4),(.1,3.4)],a.nacre_vive(),(0,1.4,0),(90,0,0),n=48)
        a.anneau3(12.2,12.2,1.3,o,(0,-1.4,0),(90,0,0),n=56)
        a.etoile3((0,-2.2,0),(19,3.6,9.5,3.6,15,3.6,9.5,3.6),3.2,a.or_pale);a.gemme3((0,-4.4,0),2.8,a.jade)
    # Jugulaire et bosse de coup.
    cu=a.cuir('#6b3a20')
    a.fil([(-30,-14,-2),(-27,-20,-18),(-12,-25,-33),(4,-26,-35),(18,-24,-29),(29,-16,-14),(31,-13,-2)],1.9,cu,lisse=8)
    a.bloc((2,-27.5,-35),(8,2.4,7),o,.7,(0,6,0));a.bloc((2,-28.6,-35),(4,1.6,3.4),cu,.3,(0,6,0))


@objet('abyss_shell',az=-8,el=16)
def abyss_shell(a):
    # Conque aux treize tours : spire haute, lèvre de nacre d'où monte une lueur d'eau.
    t=Toile(900,900,'#d9b08a',11,1)
    y,x=np.mgrid[0:t.h,0:t.w].astype(np.float32);u,v=x/t.w,y/t.h
    g=t.bruit(12)
    b=.5+.5*np.sin(u*2*pi*3+g*5);c=np.clip((np.sin(v*2*pi*52+g*3)*.5+.5)*.6+b*.5,0,1)[...,None]
    im=np.array(hexa('#8a4a38'),np.float32)*(1-c)+np.array(hexa('#f5dfbc'),np.float32)*c
    t.im=Image.fromarray(np.clip(im*(.8+.35*g)[...,None],0,255).astype(np.uint8))
    m=a.peint(t,.34,.5,.0,vernis=.75,creux=7.)
    N,K=13*30,26
    som,F,uv=[],[],[]
    tours=13;k0=math.log(13.5)/(2*pi*tours)
    def section(w):
        s=math.exp(k0*w)
        R=1.95*s;r=1.22*s;z=-(s-1)*5.7
        return R,r,z,s
    for i in range(N+1):
        w=2*pi*tours*i/N
        R,r,z,s=section(w)
        ouv=max(0,(i/N-.955)/.045)
        for j in range(K):
            q=2*pi*j/K
            epine=1+.16*max(0,cos(q-.9))**8*max(0,cos(w*5))**3*(1 if w>2*pi*5 else .4)+.035*sin(q*14)
            rr=r*epine*(1+.20*ouv*(1+.4*cos(q)))
            som.append(((R+rr*cos(q))*cos(w),(R+rr*cos(q))*sin(w),z+rr*1.30*sin(q)-ouv*5*max(0,-sin(q))));uv.append((j/K,i/N))
    for i in range(N):
        for j in range(K):F.append((i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j))
    # Lèvre et intérieur nacré.
    na=a.nacre_vive()
    with a.groupe((0,0,0),(0,-40,0)):
        with a.groupe((0,0,0),(0,0,-104)):
            o=a.maille(som,F,m,uv=uv,angle=80)
            x_=o.modifiers.new('Ep','SOLIDIFY');x_.thickness=.7;x_.offset=-1
            levre=[Vector(p) for p in som[N*K:N*K+K]]
            a.fil([tuple(p) for p in levre],1.7,na,True,3)
            c=sum(levre,Vector())/K
            R,r,z,s=section(2*pi*tours*.93)
            fond=[Vector(p) for p in som[(N-22)*K:(N-22)*K+K]];cf=sum(fond,Vector())/K
            S2,F2=[],[]
            for q in range(9):
                f=q/8;i=N-int(22*f)
                an=[Vector(p) for p in som[i*K:i*K+K]];ce=sum(an,Vector())/K
                S2+=[tuple(ce+(p-ce)*.93) for p in an]
            F2=[(q*K+j,(q+1)*K+j,(q+1)*K+(j+1)%K,q*K+(j+1)%K) for q in range(8) for j in range(K)]
            a.maille(S2,F2,na,angle=80)
            S3=[tuple(cf+(p-cf)*.95) for p in fond]+[tuple(cf)]
            a.maille(S3,[(j,(j+1)%K,K) for j in range(K)],a.verre_lampe(tuple(cf),24,'#e9fffb','#58d8cf','#0f5f70',1.6))
            a.perle(tuple(c*.55+cf*.45),2.2,a.lumiere('#c9fff4',2.),n=14)
            a.fil([(0,0,1.4),(0,0,5)],((0,1.),(1,.2)),a.or_,lisse=0)
            hal=Matrix.Rotation(radians(-104),4,'Z')@c
        hal=Matrix.Rotation(radians(-40),4,'Y')@hal
    a.halo(tuple(hal),30,'#5fe6dc',.42)


@objet('pearl_case',az=-30,el=24)
def pearl_case(a):
    # Écrin de laque ouvert : velours, perle vivante, treize points de nacre qui comptent ses battements.
    la=a.uni('#0f3444',.16,vernis=1.,clair='#8fd8dc',grain=.03,eg=.05);o=a.or_;na=a.nacre_vive()
    ve=a.tissu('#7c2338','#1c040a',1.,.55)
    L,P,H=84,62,30
    # Caisse creuse.
    for y in (-P/2+2,P/2-2):a.bloc((0,y,H/2),(L,4,H),la,1.8)
    for x in (-L/2+2,L/2-2):a.bloc((x,0,H/2),(4,P,H),la,1.8)
    a.bloc((0,0,2),(L-2,P-2,4),la,1.)
    a.bloc((0,0,-1.2),(L+5,P+5,4),o,1.4)
    for sx in (-1,1):
        for sy in (-1,1):
            a.perle((sx*(L/2-3),sy*(P/2-3),-5),4,o)
            for z in (3,H-3.4):a.bloc((sx*(L/2-3.6),sy*(P/2-3.6),z),(9.4,9.4,6),o,1.3)
    a.fil([(x*(L/2),y*(P/2),H+.2) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))],1.3,o,True,0)
    # Vagues de nacre en façade.
    a.fil([(-26,-P/2-.8,8),(-20,-P/2-1.2,17),(-9,-P/2-1.4,20.6),(-3,-P/2-1.2,15),(-8,-P/2-1.1,12.6),(-10,-P/2-1.,15)],((0,.6),(.5,2.4),(1,.6)),na,lisse=9)
    a.fil([(26,-P/2-.8,8),(20,-P/2-1.2,17),(9,-P/2-1.4,20.6),(3,-P/2-1.2,15),(8,-P/2-1.1,12.6),(10,-P/2-1.,15)],((0,.6),(.5,2.4),(1,.6)),na,lisse=9)
    a.fil([(-27,-P/2-.8,6.4),(0,-P/2-1.2,8),(27,-P/2-.8,6.4)],((0,.4),(.5,1.),(1,.4)),o,lisse=8)
    a.fil([(-L/2-.8,-16,9),(-L/2-1.2,-6,19),(-L/2-1.2,5,17),(-L/2-1.,3,12)],((0,.6),(.5,2.2),(1,.6)),na,lisse=9)
    # Velours bombé et perle.
    a.nappe(lambda u,v:((u-.5)*(L-8),(v-.5)*(P-8),H-7+7*(1-abs(2*u-1)**4)*(1-abs(2*v-1)**4)-9*math.exp(-(((u-.5)*L/15)**2+((v-.5)*P/15)**2))),30,24,ve,ep=.6)
    a.perle((0,-1,H+7),14,a.verre_lampe((-5,-13,H+14),24,'#ffffff','#e4fcf4','#74cfd0',1.25))
    a.anneau3(12,12,1.6,o,(0,-1,H-.6),n=48)
    a.halo((0,-6,H+8),44,'#8ff0e2',.6)
    # Couvercle ouvert : treize points de nacre comptés sur le velours.
    with a.groupe((0,P/2-1,H+1),(-106,0,0)):
        for y in (-P+2,-2):a.bloc((0,y,6),(L,4,13),la,1.8)
        for x in (-L/2+2,L/2-2):a.bloc((x,-P/2,6),(4,P,13),la,1.8)
        a.bloc((0,-P/2,11),(L,P,4),la,1.8)
        a.nappe(lambda u,v:((.5-u)*(L-8),-P/2+(v-.5)*(P-8),8.2-2.*(1-abs(2*u-1)**4)*(1-abs(2*v-1)**4)),16,14,ve,ep=.5)
        a.fil([(x*(L/2-.4),-P/2+y*(P/2-.4),-.6) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))],1.2,o,True,0)
        for i in range(13):
            w=2*pi*i/13;c=(27*cos(w),-P/2+18.5*sin(w),4.4)
            a.anneau3(3.4,3.4,.8,o,c,n=20);a.perle((c[0],c[1],c[2]-.4),3.,a.lumiere('#d8fff4',1.5) if i<9 else na,n=16)
        a.etoile3((0,-P/2,4.6),(11,3.4,7.4,3.4,11,3.4,7.4,3.4),2.6,o,(90,0,0))
        for sx in (-1,1):
            for y in (-P+3.6,-3.6):a.bloc((sx*(L/2-3.6),y,10.6),(9.4,9.4,5.4),o,1.2)
    for s in (-1,1):a.fil([(s*22-5,P/2+.6,H+.8),(s*22+5,P/2+.6,H+.8)],2.,o,lisse=0)


@objet('parrot_perch',az=-28,el=13)
def parrot_perch(a):
    # Perchoir d'Anselme : pied tourné, barre rongée, gamelles, plumes perdues et petite porte qui pend.
    bo=a.bois('miel',2);bx=a.bois('miel',0);la=a.or_
    a.tour([(.1,0),(27,0),(28.5,2),(27,5),(17,7),(9,10),(5.4,16)],a.bois('noyer',2),lisse=3,n=56);a.anneau3(27.6,27.6,1.1,la,(0,0,3.6),n=64)
    a.tour([(4.6,14),(5.6,20),(4,25),(5.4,33),(4,42),(5.8,47),(4,52),(3.8,64),(5.6,67),(4.2,72)],bo,lisse=5,n=28)
    with a.groupe((0,0,-32)):
        a.fil([(-38,0,106),(-14,0,107),(12,0,106),(38,0,107)],((0,3.6),(.3,4.2),(.6,3.5),(1,3.9)),bx,lisse=7)
        for x in (-39,39):a.perle((x,0,106.6),4.6,la)
        for x in (-20,-15,15,22,27):a.anneau3(3.6,3.6,.8,a.uni('#5a3216',.9),(x,0,106.4),(0,82,0),n=20)
        # Gamelles de laiton.
        for x,c in ((-36,'#e0a23a'),(36,'#59b5c9')):
            a.anneau3(9.4,9.4,1.1,la,(x*1.03,-9,103),n=36);a.fil([(x,0,105),(x*1.03,-1,103)],1.4,la,lisse=0)
            a.tour([(9,0),(8.4,-6),(5,-10),(.1,-11)],a.terre('#d8e6d8','#6a9a90'),(x*1.03,-9,103),lisse=3,n=32)
            if x<0:
                for i in range(26):
                    w=i*2.4;r=7.4*math.sqrt(i/26);a.perle((x*1.03+r*cos(w),-9+r*sin(w),101+a.alea.uniform(0,2)),1.7,a.uni(('#e0a23a','#b8622a','#f2d58a')[i%3],.5),(1.2,.8,.8),n=10)
            else:a.tour([(.1,0),(8.7,0)],a.uni('#5fc0cf',.08,vernis=1.),(x*1.03,-9,101),n=30)
        # Arceau, clochette et balançoire-porte.
        a.fil([(-26,0,107),(-24,0,130),(0,0,145),(24,0,130),(26,0,107)],1.6,la,lisse=9)
        a.anneau3(4,4,1.1,la,(0,0,149),(90,0,0))
        a.fil([(0,0,144),(0,0,136)],.7,la,lisse=0)
        a.tour([(6.4,0),(6.6,.8),(4.6,5),(3.6,9),(1,11),(.1,11)],a.bronze,(0,0,125),lisse=4,n=32);a.perle((0,0,124.4),1.9,la)
        # Plumes rouges, bleues et or.
        def pl(c1,c2,c3,gr):
            t=Toile(200,600,c1,gr);y=np.linspace(0,1,t.h)[:,None,None]
            q=np.array(hexa(c3),np.float32)*(1-np.clip(y*2.4,0,1))+np.array(hexa(c2),np.float32)*np.clip(y*2.4,0,1)*(1-np.clip(y*2-.9,0,1))+np.array(hexa(c1),np.float32)*np.clip(y*2-.9,0,1)
            x=np.linspace(-1,1,t.w)[None,:,None];s=np.sin((y*70+np.abs(x)*9)*2*pi/2.)*.10+.95
            t.im=Image.fromarray(np.clip(np.broadcast_to(q*s,(t.h,t.w,3)),0,255).astype(np.uint8));return a.peint(t,.55,.2,.4)
        r=pl('#f2c53c','#d83a26','#2a63c4',1);b=pl('#d83a26','#f2b53c','#2f9d5a',2)
        a.plume3((7,-6,102),(27,-10,50),20,r,6,.12,face=(0,-1,.1),graine=3)
        a.plume3((2,-6,102),(-3,-9,44),19,b,-6,.14,face=(0,-1,.1),graine=5)
        a.plume3((-15,-24,39),(-52,-30,47),17,r,4,.16,face=(0,-.6,.8),graine=7)
        a.anneau3(6.4,6.4,1.8,a.tissu('#8a2a20'),(4,-2.6,103),(76,0,0),n=30)


@objet('ground_brick',az=-34,el=26)
def ground_brick(a):
    # La brique d'argile : empreinte de main, date en encoches, mortier frais et première pousse.
    br=a.pierre('brique',0,.10);mo=a.pierre('ivoire',0,.2)
    te=a.uni('#4a2c1a',.95,grain=.9,eg=.35,bosse=1.6,clair='#8a5a38')
    a.organique([[(-46,-20,0,8,1.6,1.3,.6),(0,-26,-1,10,2.,1.,.6),(44,-20,0,8,1.6,1.3,.6),(50,10,0,9,1.2,1.6,.6),(10,24,0,10,2.2,1.,.6),(-44,18,0,9,1.6,1.4,.6),(-46,-20,0,8,1.6,1.3,.6)]],te,1.8,3,detail=(6.,2.))
    a.bloc((0,0,2),(96,48,5),te,2.)
    a.bloc((0,0,8),(98,50,6),mo,2.6,(0,0,1.));
    for x,y,r in ((-46,-22,5),(-20,-25,4.),(18,-25,5.),(42,-23,4.),(48,4,4.4)):a.perle((x,y,8),r,mo,(1.6,1.,.6),n=16)
    o=a.bloc((0,0,27),(94,46,32),br,3.4)
    # Main en creux : silhouettes sombres bordées d'un bourrelet.
    cr=a.uni('#5a1d10',.9,clair='#a5452a');bo=a.uni('#d98055',.8,clair='#ffc9a0')
    with a.groupe((-14,-23.1,24.5),(90,0,-0),.80):
        L=[]
        for x,y,w,l,r in ((-8.6,4,16,11,2.7),(-3.2,7,5,14,2.9),(3,7,-4,14,2.9),(8.6,4.6,-14,11.5,2.6),(11.5,-7,-62,11,3.)):
            d=(-sin(radians(w)),cos(radians(w)))
            q=[(x,y),(x+d[0]*l,y+d[1]*l)]
            a.fil([(*q[0],.05),(*q[1],.05)],r,cr,lisse=0,plat=.3).scale=(1,1,.16)
            pr=pinceau(q,2*r+1.2,1.)
            ex=[(q[1][0]+(r+.6)*cos(k),q[1][1]+(r+.6)*sin(k)) for k in np.linspace(radians(w),radians(w)+pi,10)]
            a.fil([(q[0][0]+(r+.6)*cos(radians(w)),q[0][1]+(r+.6)*sin(radians(w)),.2)]+[(px,py,.2) for px,py in ex]+[(q[0][0]-(r+.6)*cos(radians(w)),q[0][1]-(r+.6)*sin(radians(w)),.2)],.85,bo,lisse=2)
        a.perle((0,-3,0),10.6,cr,(1,1.02,.045));a.fil([(10.9*cos(k),-3+11.2*sin(k),.2) for k in np.linspace(pi*.92,pi*2.02,24)],.9,bo,lisse=1)
    for i in range(5):a.bloc((17+i*4.6,-23.2,27),(1.7,1.4,13),cr,.4,(0,0 if i<4 else 0,0))
    a.bloc((26,-23.4,27),(25,1.2,1.7),cr,.4,(0,24,0))
    # Pousse.
    ve=a.uni('#7fae3f',.45,clair='#e6f7a0',sss=.15)
    a.fil([(38,-12,42),(39,-13,50),(37,-14,57)],((0,1.5),(1,.9)),ve,lisse=6)
    for d,l in (((-.9,-.25,.45),15),((.9,-.2,.55),14),((.1,-.3,1.),10)):a.feuille((37,-14,57 if l<14 else 54),d,l,ve,.46)
    a.bloc((38,-12,43),(9,7,1.4),te,.5)


@objet('halmyre_umbrella',az=-20,el=12)
def halmyre_umbrella(a):
    # Parapluie jamais ouvert : écailles de tôle vert-de-gris, ruban scellé, poignée en coquille.
    to=a.metal('cuivre',.34,1.1);ti=a.tissu('#1f6f78','#04161a',.7,.5);o=a.or_
    with a.groupe((0,0,0),(0,36,0)):
        # Voile replié : plis en étoile, resserrés par le ruban.
        def r_(t):return float(np.interp(t,(0,.06,.30,.46,.52,.75,.95,1.),(2.2,5.,10.5,9.2,8.6,13.,15.5,14.)))
        def f(u,v):
            w=2*pi*u;r=r_(1-v if False else v)*(1+.20*cos(8*w+v*2.4))
            return (r*cos(w),r*sin(w),-34+v*84)
        t=fond_toile(900,500,'#1f747c',4,(.62,.7))
        for k in range(9):
            for i in range(24):
                x=(i+.5*(k%2))/24*100;y=8+k*10.4
                t.trait([(x-2,y),(x-1.2,y+5),(x,y+7),(x+1.2,y+5),(x+2,y)],.9,'#7fd6c6',0)
        for y in (3,7):t.trait([(0,y),(100,y)],1.6,'#e4b85e',1)
        a.nappe(lambda u,v:f(u,1-v)[:2]+(f(u,1-v)[2],),96,40,a.peint(t,.5,.5,.5),ep=.8,lisse=0)
        for i in range(8):
            w=2*pi*i/8;q=[(1.21*r_(v)*cos(w-v*.3),1.21*r_(v)*sin(w-v*.3),-34+v*84) for v in np.linspace(0,1,14)]
            a.fil(q,.75,a.bronze,lisse=2);a.perle(q[-1],1.6,o,n=12)
        a.fil([(0,0,-34),(0,0,-47)],((0,2.4),(1,.8)),o,lisse=0);a.tour([(3.4,0),(4.4,1.4),(3,4),(4,6)],o,(0,0,-38),lisse=3,n=24)
        a.fil([(0,0,48),(0,0,68)],2.2,a.bois('noyer',2),lisse=0)
        a.tour([(3,0),(4,1),(4,4),(3,5)],o,(0,0,56),n=28)
        # Poignée : nautile de nacre.
        na=a.nacre_vive()
        q=[(0,0,64),(0,0,72)]
        for i in range(40):
            w=i/39*2*pi*1.35;r=11.5*math.exp(-.20*w);q.append((11.5-r*cos(w),0,76+r*sin(w)))
        a.fil(q,((0,2.6),(.3,4.2),(.7,3.2),(1,1.)),na,lisse=1)
        a.fil([(x,-3.4,z) for x,y,z in q[4:30]],((0,.5),(.4,.9),(1,.3)),o,lisse=1)
        # Ruban et cachet intacts.
        ru=a.tissu('#d9b56a','#5a3a10',.8,.45)
        for dz in (0,):a.tour([(9.8,-3),(10.8,-2.4),(10.8,2.4),(9.8,3)],ru,(0,0,9.6),n=40)
        for s,l in ((-1,20),(1,16)):a.nappe(lambda u,v,s=s,l=l:(s*(2+6*(1-v)+2*sin(5*v))+(u-.5)*4.4,-12.6-2*sin(3*v),8-(1-v)*l-abs(u-.5)*5*(1-v)**5),4,14,ru,ep=.5)
        cachet(a,(0,-13.6,9.6),6.6,a.uni('#a82a26',.28,vernis=.7,sss=.1),(0,0,0),'vague')


@objet('storm_rope',az=-30,el=24)
def storm_rope(a):
    # Bout de la corde de la grande cloche : lové, poignée de laine rayée, extrémité arrachée.
    ch=a.uni('#cfa869',.85,grain=.6,eg=.9,clair='#ffe9b8');R=30
    q=[]
    for i in range(64):
        w=i/63*2*pi*2.55-.9;k=i/63
        q.append(((R-2.5*k*2)*cos(w),(R-2.5*k*2)*sin(w)*.92,5.2+k*21))
    a.corde(q[:58],5.4,ch,lisse=2)
    # Bout arraché vers l'avant.
    p0=q[0];a.corde([p0,(26,-34,5.2),(40,-42,5.4)],5.4,ch,lisse=6)
    al=a.alea;L=[]
    for i in range(70):
        w=al.uniform(0,2*pi);r=al.uniform(0,4.6);d=Vector((al.uniform(.5,1.1),al.uniform(-.8,.15),al.uniform(-.25,.55))).normalized()
        s=Vector((39,-41.5,5.6))+Vector((0,r*cos(w),r*sin(w)));l=al.uniform(7,17)
        L.append([tuple(s),tuple(s+d*l*.5+Vector((0,0,1))),tuple(s+d*l+Vector((al.uniform(-2,2),al.uniform(-2,2),-l*.12)))])
    a.fils(L,((0,.75),(1,.35)),ch,lisse=4,res=1)
    # La poignée de laine monte du lovage.
    e=q[57]
    pts=[e,(-3,18,34),(-12,4,44),(-15,-2,62),(-10,0,84),(-1,0,100)]
    a.corde(pts,5.2,ch,lisse=8)
    ax=a.courbe([(-14.4,-1.,54),(-13.4,-1.4,66),(-10.4,-.4,82),(-5.4,0,93)],8)
    la=[a.tissu('#b8292b','#3a0608',1.,.9,1.),a.tissu('#f0e4c8','#7a6a4a',1.,.9,1.),a.tissu('#1f6f78','#04161a',1.,.9,1.)]
    n=len(ax)
    for b in range(9):
        i0,i1=int(b*(n-1)/9),int((b+1)*(n-1)/9)
        seg=ax[i0:i1+1];k=sin(pi*(b+.5)/9)**.35
        a.fil(seg,8.6*k+1.2,la[(0,1,0,1,2,1,0,1,0)[b]],lisse=2,res=6)
        T=(Vector(seg[-1])-Vector(seg[0])).normalized();S=T.orthogonal().normalized();B=T.cross(S);P=[]
        for j in range(110):
            w=al.uniform(0,2*pi);c=Vector(seg[0]).lerp(Vector(seg[-1]),al.random());d=(S*cos(w)+B*sin(w))
            P.append([tuple(c+d*(8.4*k)),tuple(c+d*(10.2*k+1.4)+T*al.uniform(-.8,.8)-Vector((0,0,.8)))])
        a.fils(P,((0,.6),(1,.3)),la[(0,1,0,1,2,1,0,1,0)[b]],res=1)
    a.fil([(-1,0,100),(6,0,110),(1,0,120),(-8,0,116),(-7,0,106),(-1,0,100)],3.4,ch,lisse=7)
    a.tour([(6,0),(7,1.5),(7,7),(6,8.5)],a.bronze,(-3.6,0,94),(0,28,0),n=28)
    a.anneau3(6.4,6.4,1.7,a.bronze,(-2,0,122),(90,0,20))


def toile_plume(c1,c2,c3,g,barres=.10,cernes=None):
    """Robe d'une plume, de la base (bas) à la pointe (haut)."""
    t=Toile(220,760,c1,g);y=np.linspace(1,0,t.h)[:,None,None];x=np.linspace(-1,1,t.w)[None,:,None]
    a_,b_,c_=(np.array(hexa(c),np.float32) for c in (c1,c2,c3))
    k1=np.clip(y*2.2-.3,0,1);k2=np.clip((y-.62)*3.4,0,1)
    q=(a_*(1-k1)+b_*k1)*(1-k2)+c_*k2
    s=np.sin((y*88-np.abs(x)*11)*pi)*barres+1-barres
    if cernes:q=q*(1-.0)+0;m=(np.sin(y*pi*cernes[1]-np.abs(x)*1.6)>.45);q=np.where(m,np.array(hexa(cernes[0]),np.float32),q)
    t.im=Image.fromarray(np.clip(np.broadcast_to(q*s,(t.h,t.w,3)),0,255).astype(np.uint8));return t


@objet('witness_quill',az=-24,el=17)
def witness_quill(a):
    # Trois encriers sur un plateau, une seule plume qui a trempé dans les trois.
    o=a.or_;bo=a.bois('noyer',0)
    a.plaque([(x*54,y*21) for x,y in ((-1,-.5),(-.86,-1),(.86,-1),(1,-.5),(1,.5),(.86,1),(-.86,1),(-1,.5))],7,bo,(0,0,4.5),(0,0,0),b=1.8)
    a.fil([(x*50,y*18,8.2) for x,y in ((-1,-.5),(-.86,-1),(.86,-1),(1,-.5),(1,.5),(.86,1),(-.86,1),(-1,.5))],.8,o,True,0)
    for sx in (-1,1):
        for sy in (-1,1):a.perle((sx*43,sy*16,1.2),3.4,o)
    for x,c,p in ((-31,'#c8322c','#4a0808'),(0,'#d9a02e','#5a3206'),(31,'#1f8f9a','#04282e')):
        v=a.uni(c,.10,vernis=1.,grain=.02,clair='#ffffff',sss=.2)
        a.tour([(.1,0),(11,0),(13.4,2.4),(13.6,9),(11.6,14),(6.6,17),(6,20),(7.4,21)],v,(x,0,8),lisse=5,n=48)
        a.tour([(7.6,0),(8.4,.8),(8.4,3),(7.2,3.8),(5.6,3.4),(5.6,0)],o,(x,0,28),n=40)
        a.tour([(.1,0),(5.8,0)],a.uni(p,.05,vernis=1.),(x,0,30),n=30)
        a.anneau3(13.7,13.7,.8,o,(x,0,16),n=48)
        for w in (-1.2,-.5):a.fil([(x+13.4*cos(w-pi/2+.4),13.4*sin(w-pi/2+.4),10.6),(x+13.8*cos(w-pi/2+.4),13.8*sin(w-pi/2+.4),17),(x+11*cos(w-pi/2+.4),11*sin(w-pi/2+.4),22)],.01,o)
    t=toile_plume('#f6eed8','#f2e6c8','#1f8f9a',4,.08)
    y=np.linspace(1,0,t.h)[:,None,None];im=np.asarray(t.im,np.float32)
    for lo,c in ((.46,'#c8322c'),(.64,'#e0a93a'),(.82,'#1f8f9a')):
        k=np.clip((y-lo)*16+np.sin(np.linspace(0,9,t.w))[None,:,None]*.35,0,1);im=im*(1-k)+np.array(hexa(c),np.float32)*(.86+.14*np.sin(y*260))*k
    t.im=Image.fromarray(np.clip(im,0,255).astype(np.uint8))
    a.plume3((0,-1,30),(20,2,122),27,a.peint(t,.6,.25,.5),-8,.20,face=(-.2,-1,0),dents=6,graine=4,r=1.3)


@objet('last_quill',az=0,el=6)
def last_quill(a):
    # Grande plume pourpre bordée d'or de la dernière page, posée sur son point final.
    t=toile_plume('#f2e2b8','#c8342c','#7a1420',6,.14,None)
    im=np.asarray(t.im,np.float32);y=np.linspace(1,0,t.h)[:,None,None];x=np.linspace(-1,1,t.w)[None,:,None]
    bordure=np.clip((np.abs(x)-.80)*9,0,1)*np.clip(y*5-.5,0,1);im=im*(1-bordure)+np.array(hexa('#e8b85a'),np.float32)*bordure
    t.im=Image.fromarray(np.clip(im,0,255).astype(np.uint8))
    d=np.asarray(t.dor,np.float32);t.dor=Image.fromarray((np.broadcast_to(bordure[...,0],d.shape)*210).astype(np.uint8))
    m=a.peint(t,.42,.3,.6,vernis=.2);o=a.or_
    a.plume3((-27,0,-34),(37,0,62),35,m,-13,.10,tige=a.or_pale,dents=7,graine=9,nu=14,nv=60,r=1.7)
    # Duvet, bague, bec.
    al=a.alea;L=[]
    for i in range(46):
        s=al.choice((-1,1));k=al.random();p=Vector((-27,0,-34)).lerp(Vector((-19,0,-23)),k)
        d=Vector((-.75*s+.35,al.uniform(-.4,.1),.55*s+.55)).normalized();l=al.uniform(5,11)
        L.append([tuple(p),tuple(p+d*l*.6),tuple(p+d*l+Vector((0,0,-1.6)))])
    a.fils(L,((0,.6),(1,.2)),a.uni('#f1e3c0',.8),lisse=4,res=1)
    with a.groupe((-29.5,0,-37.6),(0,33.7,0)):
        a.fil([(0,0,4),(0,0,-10)],1.9,a.uni('#f3e6c4',.35),lisse=0)
        a.tour([(2.4,0),(3.4,1),(3,3),(3.6,5),(2.4,6.4)],o,(0,0,-6),lisse=3,n=24);a.gemme3((0,-3.4,-3),1.9,a.jade)
        a.plaque([(-3,0),(3,0),(3.6,-7),(.7,-19),(0,-20.5),(-.7,-19),(-3.6,-7)],1.6,o,(0,0,-9),b=.5,trous=([(-.6,-7.6),(0,-6.6),(.6,-7.6),(.35,-16),(-.35,-16)],))
    en=a.uni('#0e1020',.06,vernis=1.,grain=0.,clair='#6f7fc0')
    a.perle((-48.6,-1,-66.4),8.6,en,(1.25,1.,.42));a.perle((-36,-2,-66.8),2.6,en,(1.2,1,.4));a.perle((-60,-2,-66.6),1.8,en,(1.2,1,.4))
    a.halo((-46,-1,-62),12,'#ffd27a',.35)


@objet('lauze_ribbon',az=-16,el=10)
def lauze_ribbon(a):
    # Ruban de mariage : grand nœud ivoire brodé, deux anneaux, une ardoise de la vallée en pendentif.
    t=Toile(1200,200,'#f1e6cf',3,1)
    g=t.bruit(20);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.84+.26*g)[...,None],0,255).astype(np.uint8))
    for y in (7,93):t.trait([(0,y),(100,y)],9,'#d9a441',1)
    for y in (20,80):t.trait([(0,y),(100,y)],3,'#2f8f86',0)
    for i in range(13):
        x=4+i*7.7;t.coup([(x-3+6*j/14,50+14*sin(j/14*2*pi)) for j in range(15)],((0,1.),(.5,8.),(1,1.)),'#2f8f86');t.rond(x+3.8,50,5.4,'#d9a441',1)
    m=a.peint(t,.45,.4,.9,vernis=.15,double='#d9c9a4')
    W=17
    def ruban(ax,nor,n=60,w0=W,pince=(1,1)):
        P=a.courbe(ax,10);s=np.array([0]+list(np.cumsum([math.dist(p,q) for p,q in zip(P,P[1:])])));s/=s[-1];P=np.array(P)
        def f(u,v):
            k=1-v if False else u
            p=np.array([np.interp(k,s,P[:,i]) for i in range(3)])
            b=np.array([np.interp(k,np.linspace(0,1,len(nor)),[q[i] for q in nor]) for i in range(3)]);b/=np.linalg.norm(b)
            w=w0*(pince[0]+(1-pince[0])*min(1,k*4))*(pince[1]+(1-pince[1])*min(1,(1-k)*4))
            return tuple(p+b*(v-.5)*w)
        a.nappe(f,n,8,m,ep=.7)
    for s in (-1,1):
        ruban([(s*3,-2,2),(s*22,-9,17),(s*44,-7,24),(s*53,0,14),(s*46,6,1),(s*24,6,-3),(s*3,2,0)],[(s*.0,.35,1),(s*-.25,.45,1),(s*-.5,.5,1),(s*-.1,.7,1),(s*.1,.45,1),(0,.3,1)],70,W,(.42,.42))
        ruban([(s*2,-1,-2),(s*12,-5,-20),(s*17,-2,-40),(s*27,-6,-58),(s*(30 if s>0 else 25),-3,-(80 if s>0 else 72))],[(1,.3*s,.1*s),(1,.5*s,.3*s),(1,-.4,.2*s),(1,.5,.3*s),(1,.2,.35*s)],60,W*.92,(.5,1))
    # Nœud.
    a.nappe(lambda u,v:(8.4*cos(2*pi*u)*(1+.10*cos(v*2*pi)),8*sin(2*pi*u)-1,(v-.5)*17),32,8,m,ep=.9)
    # Anneaux entrelacés et ardoise gravée.
    o=a.or_
    a.fil([(0,-9,-6),(0,-11,-22)],.9,o,lisse=0)
    a.anneau3(9.4,9.4,1.7,o,(-4.6,-11.4,-28),(82,0,-14),n=56);a.anneau3(9.4,9.4,1.7,a.metal('argent',.2),(5.2,-11.4,-31),(98,0,20),n=56)
    a.fil([(0,-11,-38),(0,-12,-46)],.9,o,lisse=0)
    ar=a.pierre('ardoise',0,.2)
    a.plaque([(-11,-46),(-4,-44),(5,-45),(12,-47),(12.5,-64),(8,-74),(0,-78),(-8,-74),(-12.5,-63)],4,ar,(0,-12,0),b=1.1)
    a.fil([(-7,-14.6,-66),(-3,-14.8,-57),(3,-14.8,-54),(6.4,-14.8,-59),(3,-14.8,-62.6),(1,-14.8,-59.6)],((0,.3),(.5,1.3),(1,.6)),o,lisse=8)
    a.fil([(-7,-14.6,-70),(0,-14.8,-68),(7,-14.6,-71)],((0,.3),(.5,1.),(1,.3)),o,lisse=6)
    a.gemme3((0,-9.6,0),4.2,a.jade,serti=o)
# ================================================================ Recettes : souvenirs des villes en marche
@objet('spare_cup',az=-24,el=26)
def spare_cup(a):
    # La tasse de trop d'Aumelin, cité des paires : deux anses pour deux mains, pleine à ras bord, sur son carré tissé.
    t=Toile(1300,420,'#f0e0bd',9,1)
    g=t.bruit(16);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.80+.30*g)[...,None],0,255).astype(np.uint8))
    r=random.Random(4)
    # Coulure d'émail corail, plus longue par endroits.
    q=[(0,0)]+[(x,26+(17+9*sin(x*.31+1))*(.5+.5*cos(2*pi*x/8.333))**.55) for x in np.linspace(0,100,400)]+[(100,0)]
    t.aplat(q,'#c9502f');t.trait(q[1:-1],2.6,'#7e2614');t.trait([(x,y-5) for x,y in q[2:-2]],1.1,'#f0936a')
    # Deux anneaux enlacés : l'emblème des paires.
    for x in (50,0,100):
        for d,c in ((-2.6,'#c58a2c'),(2.6,'#1f6f73')):t.rond(x+d,74,14,c,1 if d<0 else 0,3.6)
        t.trait([(x-2.6+4.5*cos(k),74+14*sin(k)) for k in np.linspace(-.9,.2,8)],3.6,'#c58a2c',1)
    for x in (25,75):
        for d in (-5,0,5):t.rond(x+d,76,2.4 if d else 3.4,'#1f6f73')
    em=a.terre('#efdcb4','#b98d5a',peint=t);ei=a.terre('#f4e4c2','#c79a68');co=a.terre('#d65a36','#8a2d18')
    a.tour([(20,3),(26,5),(31,13),(32,26),(30.6,40),(31.5,47)],em,lisse=7,n=72)
    a.tour([(31.5,46.6),(31.4,48.6),(29.4,48.8),(28.2,45),(28,30),(20,10),(.1,8)],co,lisse=5,n=64)
    a.tour([(20.6,3.6),(20,0),(17,0),(17,3),(.1,3)],ei,n=56)
    # Boisson dorée, à ras bord, avec sa lune de vapeur.
    a.tour([(.1,45.6),(28.6,45.6)],a.uni('#c0621a',.07,vernis=1.,grain=.03,clair='#ffd98a'),n=56);a.anneau3(27.9,27.9,.9,a.uni('#f0ab45',.1,vernis=1.),(0,0,45.8),n=64)
    for x,y,k in ((-9,-9,3.6),(-4,-14,2.2),(4,-10,1.7)):a.perle((x,y,45.8),k,a.uni('#ffd48a',.1,vernis=1.),(1,1,.3),n=16)
    # Deux anses en vis-à-vis.
    for s in (-1,1):
        a.fil([(s*28,0,40),(s*40,0,45),(s*50,0,38),(s*50,0,25),(s*41,0,14),(s*28,0,12)],((0,4.),(.35,3.4),(.75,3.2),(1,4.)),co,lisse=9)
        a.perle((s*43,-0,45.6),3.,a.or_,n=20)
    # Carré tissé à franges.
    m=fond_toile(700,700,'#1f6f73',6,(.70,.5))
    for k in (12,20,80,88):
        m.trait([(k,0),(k,100)],2.6 if k in(12,88) else 1.2,'#e6c274' if k in(12,88) else '#c9502f');m.trait([(0,k),(100,k)],2.6 if k in(12,88) else 1.2,'#e6c274' if k in(12,88) else '#c9502f')
    with a.groupe((0,0,0),(0,0,16)):
        a.nappe(lambda u,v:((u-.5)*92,(v-.5)*78,-1.4+1.1*sin(u*9)*sin(v*7)*max(abs(2*u-1),abs(2*v-1))),20,18,a.peint(m,.85,.5,.5),ep=1.8)
        fr=[]
        for i in range(24):
            y=-38+i*76/23
            for s in (-1,1):fr.append([(s*45.6,y,-1.2),(s*50,y+.6*sin(i*2.),-1.9),(s*54,y+1.4*sin(i*1.7),-2.4)])
        a.fils(fr,((0,1.1),(1,.6)),a.tissu('#e6c98a'),res=2)
    # Deux filets de vapeur qui se croisent.
    va=a.voile_mat('#fff6e4',.55,.8)
    for s in (-1,1):a.fil([(s*7,0,47),(s*10,0,57),(-s*6,s*1.5,68),(s*7,-s*1.5,80),(-s*2,0,93)],((0,1.),(.3,3.8),(.7,3.),(1,.3)),va,lisse=12)


@objet('blank_timetable',az=-22,el=9)
def blank_timetable(a):
    # Horaire d'Ostrelle : tableau à palettes, horloge à six heures douze, dernière ligne grattée à blanc.
    la=a.uni('#173a4a',.3,vernis=.9,clair='#6fb0bd');o=a.or_;no=a.uni('#0c161c',.35,vernis=.6,clair='#48606b')
    iv=a.uni('#f2dfb4',.45,clair='#fffbe6',grain=.2);bo=a.bois('noyer',0);cu=a.metal('laiton' if False else 'cuivre',.28)
    L,H=84,58
    a.bloc((0,3,0),(L+6,9,H+6),bo,2.2);a.bloc((0,-1,0),(L,6,H),la,1.6)
    a.fil([(-L/2+1,-4.4,-H/2+1),(L/2-1,-4.4,-H/2+1),(L/2-1,-4.4,H/2-1),(-L/2+1,-4.4,H/2-1)],1.25,o,True,0)
    r=random.Random(12);tons=('#f0b04a','#7fd3c4','#e8dcb8','#e0764a')
    for i in range(5):
        z=19.5-i*9.75;vide=i==4
        # Pastille de ligne, heure, destination : des palettes sans aucune lettre.
        a.tour([(.1,0),(3.4,0),(3.4,1.4),(.1,1.8)],a.uni(tons[i%4],.3,vernis=.8) if not vide else a.uni('#6b7a7c',.6),(-L/2+7,-4.,z),(90,0,0),n=24)
        for j,(x,w) in enumerate(((-L/2+17,10),(-L/2+30.5,14),(-L/2+46,14),(-L/2+61.5,14),(-L/2+74.5,9))):
            if vide and j>0:continue
            for s in (-1,1):a.bloc((x,-4.6,z+s*1.95),(w,1.6,3.7),no,.5)
            k=x-w/2+1.8
            while k<x+w/2-1.6:
                e=r.uniform(1.,2.6);a.bloc((k+e/2,-5.5,z+r.choice((0,.5,-.5))),(e,.5,r.choice((2.2,4.2,3.2))),iv if j else a.uni('#ffcf6a',.4,clair='#fff3c4'),.2);k+=e+.9
        if vide:
            # La ligne grattée : métal à nu, stries du grattoir.
            a.bloc((L/2-31,-4.5,z),(58,1.4,7.6),a.metal('argent',.30),.6)
            G=[]
            for _ in range(26):
                x=r.uniform(L/2-58,L/2-6);q=r.uniform(3,8);G.append([(x,-5.3,z-3+r.uniform(0,1.6)),(min(x+q,L/2-3.6),-5.3,z+3-r.uniform(0,2))])
            a.fils(G,.22,a.uni('#5d6a70',.6),res=1)
    # Horloge : six heures douze, sans chiffres.
    c=(0,-3,H/2+15)
    a.tour([(.1,-5),(17.4,-5),(19,-2),(19,3),(17,5),(15.4,5)],o,c,(90,0,0),lisse=0,n=64)
    a.tour([(.1,0),(15.6,0)],a.uni('#fbf0d2',.35,grain=.08,clair='#ffffff'),(c[0],c[1]-4.2,c[2]),(90,0,0),n=56)
    for k in range(12):
        w=2*pi*k/12;a.bloc((c[0]+12.8*sin(w),c[1]-4.8,c[2]+12.8*cos(w)),(1.5 if k%3 else 2.4,.9,3.2 if k%3 else 4.),a.uni('#22343c',.4),.3,(0,degres(w),0))
    for ang,l,e in ((180+6,8,2.),(72,12.4,1.35)):
        w=radians(ang);a.fil([(c[0]-2.4*sin(w),c[1]-5.8,c[2]-2.4*cos(w)),(c[0]+l*sin(w),c[1]-5.8,c[2]+l*cos(w))],((0,e),(.7,e*.85),(1,e*.3)),a.uni('#9c2f1c',.35,vernis=.6),lisse=0)
    a.perle((c[0],c[1]-6.2,c[2]),1.9,o,n=16)
    for s in (-1,1):
        a.fil([(s*18,0,H/2+6),(s*24,0,H/2+9),(s*30,0,H/2+5),(s*27,0,H/2+3)],((0,2.4),(.6,1.9),(1,1.)),o,lisse=8)
        a.chaine([(s*(L/2-6),1,H/2+3),(s*(L/2-6),1,H/2+40)],4.6,cu)
    a.fil([(-L/2+1,1,H/2+41),(L/2-1,1,H/2+41)],2.6,a.metal('fer',.36),lisse=0)
    for s in (-1,1):a.perle((s*(L/2),1,H/2+41),4.,o,n=24);a.anneau3(3.2,3.2,1.2,o,(s*(L/2-6),1,H/2+39),(0,90,0),n=24)
    # Lampe du quai, éteinte sauf un point.
    a.tour([(.1,0),(4,0),(5,-3),(3.6,-7),(.1,-8)],a.verre_lampe((0,-2,-H/2-9),5,'#fff0c0','#f0a23c','#8a3a10',1.2),(0,-1,-H/2-5),n=24);a.tour([(.1,2),(3,1.4),(5.4,-.6),(5.2,-1.6),(.1,-1.6)],o,(0,-1,-H/2-4),n=24)
    a.halo((0,-3,-H/2-9),13,'#ffb454',.35)


@objet('queue_ticket',az=-26,el=16)
def queue_ticket(a):
    # Le ticket quatre mille six : carton perforé, « 4 · 0 · 0 · 6 » en trous de pointage, dans son socle de forge tiède.
    def ticket(fond,taille,rng,neuf=True):
        t=Toile(980,560,fond,rng);t.vieillir('#6d2d12',.55 if neuf else .9,3 if neuf else 7)
        c='#a8361c' if neuf else '#7b4a2c'
        t.cadre(7,1.6,c);t.cadre(10.5,.7,c)
        t.trait([(23,12),(23,88)],1.,c);t.trait([(78,12),(78,88)],1.,c)
        for y in range(16,88,6):
            for x in (23,78):t.rond(x,y,1.1,'#3a1a0c')
        # Enclume et flammèche, l'emblème de Cindre.
        t.aplat([(27,83),(74,83),(74,80),(27,80)],c)
        t.lignes(28,18,73,24,2,'#6d3a20',1.3)
        for k,y in enumerate((30,42,54,66)):
            t.trait([(84,y),(94,y)],2.4,c)
        t.aplat('M15 80 C 8 80 6 70 8 60 C 9 54 13 50 12 36 C 17 42 18 48 17.4 54 C 19 52 19.4 50 19.4 47 C 22 56 23 80 15 80 Z',c)
        t.aplat('M14.6 77 C 11 77 10 70 12 64 C 13 61 14.6 60 14.4 54 C 17.6 60 19 77 14.6 77 Z','#f6b04a')
        # Quatre cases de pointage : quatre points, vide, vide, six points.
        for k,n in enumerate((4,0,0,6)):
            x0=29+k*11.4
            t.aplat([(x0,32),(x0+9.4,32),(x0+9.4,76),(x0,76)],'#f6e2b0' if neuf else '#d9bd88');t.trait([(x0,32),(x0+9.4,32),(x0+9.4,76),(x0,76),(x0,32)],.9,c)
            if n==0:t.trait([(x0+2.4,54),(x0+7,54)],1.6,c)
            for i in range(n):
                x=x0+2.5+(i%2)*4.4;y=(44 if n==4 else 40)+(i//2)*(20 if n==4 else 14)
                t.rond(x,y,2.9,'#1b0c07')
        return t
    def contour(W,H,g):
        r=random.Random(g);q=[];n=7
        def bord(x,s):
            p=[]
            for i in range(n):
                z0=-H/2+H*(i+.18)/n;z1=-H/2+H*(i+.82)/n
                p+=[(x,z0)]+[(x-s*2.3*sin(pi*k/6),z0+(z1-z0)*k/6) for k in range(1,6)]+[(x,z1)]
            return p
        return [(-W/2,-H/2),(W/2,-H/2)]+bord(W/2,1)+[(W/2,H/2),(-W/2,H/2)]+bord(-W/2,-1)[::-1]
    W,H=104,60
    fe=a.metal('fer',.40);o=a.or_;bra=a.lumiere('#ff7a2a',2.6)
    # Le ticket du grand-père, derrière, jauni.
    with a.groupe((5,7,46),(-6,7,3)):a.plaque(contour(W*.96,H*.96,3),1.5,a.peint(ticket('#c09a62',0,8,False),.85,.35,0),(0,0,0),b=.3)
    with a.groupe((-2,-1,42),(-6,-5,0)):
        a.plaque(contour(W,H,2),1.9,a.peint(ticket('#eebf72',0,5),.72,.35,.05,vernis=.12),(0,0,0),b=.35)
        cachet(a,(38,-2.4,-16),9.5,a.uni('#b3341e',.3,vernis=.7,clair='#ff9c7a'),(0,0,0),'rose')
    # Socle : deux mâchoires de fer forgé, braise dans la fente.
    for y,h in ((-9,20),(11,16)):
        a.bloc((0,y,h/2-1),(64,9,h),fe,2.4,fuseau=(.94,.8));a.clous([(x,y-4.8,h*.45) for x in (-24,24)],2.8,o) if y<0 else None
    a.bloc((0,1,-1),(76,34,7),a.pierre('cendre',0,.2),2.2)
    a.bloc((0,1,4.5),(60,10,3),bra,.8);a.halo((0,-8,8),30,'#ff7a2a',.45)
    a.etoile3((0,-14.2,9.6),(6.4,2.,4.,2.,6.4,2.,4.,2.),1.7,o)


@objet('painted_cat',az=-20,el=14)
def painted_cat(a):
    # Le chat peint de Rosalie : pan de mur en trompe-l'œil, fenêtre, rideau, chat qui dort, et une vraie soucoupe de lait.
    W,H=88,84
    t=Toile(900,860,'#eab98d',5,2)
    g=t.bruit(12);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.84+.26*g)[...,None],0,255).astype(np.uint8))
    # Fenêtre cintrée, nuit bleue, volet et rideau.
    arc=lambda x0,x1,y0,y1:[(x0,y1),(x0,y0)]+[((x0+x1)/2-(x1-x0)/2*cos(k),y0-(x1-x0)*.40*sin(k)) for k in np.linspace(0,pi,24)]+[(x1,y0),(x1,y1)]
    t.aplat(arc(13,87,36,80),'#c97f4f');t.aplat(arc(16,84,37,78),'#f7e3bd');t.aplat(arc(20,80,38,78),'#1d5a78')
    t.aplat(arc(20,80,50,78)[1:-1] if False else [(20,58),(80,58),(80,78),(20,78)],'#2b7690')
    t.rond(66,25,6.4,'#fbe9b4');t.rond(68.6,23.6,5.4,'#1d5a78')
    for x,y in ((40,20),(52,28),(31,33),(58,16),(74,40)):t.rond(x,y,.8,'#f7e3bd')
    t.trait([(50,14),(50,78)],2.2,'#f7e3bd')
    for d,c in (('M20 38 C 24 26 32 18 44 14 C 40 32 34 46 22 62 L 20 62 Z','#d8553a'),('M80 38 C 76 26 68 18 56 14 C 60 30 66 44 78 58 L 80 58 Z','#d8553a')):t.aplat(d,c)
    for d in ('M24 34 C 28 28 34 22 40 18','M23 46 C 29 38 34 28 40 18','M76 34 C 72 28 66 22 60 18','M77 44 C 71 36 66 28 60 18'):t.coup(d,((0,.6),(.5,2.2),(1,.6)),'#9c2f22')
    t.aplat([(9,77),(91,77),(91,85),(9,85)],'#f7e3bd');t.aplat([(9,83),(91,83),(91,85.4),(9,85.4)],'#c99f73')
    # Le chat, roulé en boule sur l'appui.
    e='#5e240f';ro='#e58a34';cl='#fbdca6'
    corps='M20 72 C 16 54 30 40 50 40 C 72 40 86 54 82 70 C 80 80 66 80 50 80 C 34 80 22 80 20 72 Z'
    q=chemin(corps);t.aplat(q,ro);t.trait(q+[q[0]],1.8,e)
    t.coup('M26 72 C 34 78 52 78 64 77',((0,1),(.5,5),(1,1)),'#b95f1d')
    for d in ('M44 41 C 42 47 44 52 47 56','M54 41 C 53 48 56 53 60 57','M64 43 C 64 49 68 54 73 56','M73 49 C 74 54 77 58 81 60'):t.coup(d,((0,3.6),(.5,3.4),(1,.6)),'#a84c18')
    # Queue qui ramène le tour.
    t.coup('M81 66 C 84 80 62 83 44 77 C 38 75 36 72 38 70',((0,6),(.4,10),(.85,8.5),(1,6)),e);t.coup('M81 66 C 83 78 62 81 45 75.6 C 40 74 38.6 72 39 71',((0,4),(.4,7.4),(.85,6),(1,4)),ro)
    t.coup('M48 76.4 C 43 75 40 73 39.6 71.4',((0,5.4),(.6,6.4),(1,4.4)),cl)
    # Tête endormie.
    t.aplat('M15 55 L 17 39 L 27 46 Z',e);t.aplat('M33 46 L 43 39 L 44 55 Z',e);t.aplat('M16.6 53 L 18.4 42 L 26 47 Z',ro);t.aplat('M34 47 L 41.6 42 L 42.4 54 Z',ro)
    t.aplat('M18.4 50 L 19.6 45 L 23.6 48 Z','#f2a48c');t.aplat('M37 48 L 40.4 45 L 40.8 51 Z','#f2a48c')
    te=chemin('M13 61 C 12 50 20 45 30 45 C 40 45 47 51 46 61 C 45 72 38 76 29 76 C 20 76 14 71 13 61 Z');t.aplat(te,ro);t.trait(te+[te[0]],1.8,e)
    t.aplat('M20 67 C 22 61 27 62 29 64 C 31 62 37 61 39 67 C 38 74 22 74 20 67 Z',cl)
    for d in ('M28 46 C 28 49 28 51 28.6 53','M23.6 47 C 23.6 49 24 51 25 52.6','M34 47 C 34 49 33.6 51 32.6 52.6'):t.coup(d,((0,2.4),(1,.6)),'#a84c18')
    for s in (-1,1):
        t.coup([(29.4+s*(4.+7*k),60.4+1.9*sin(pi*k)) for k in np.linspace(0,1,9)],((0,.8),(.5,1.9),(1,.8)),e)
        for y in (66,69):t.coup([(29.4+s*9,y),(29.4+s*20,y-1+(y-66)*.9)],((0,.8),(1,.3)),'#fff6dc')
    t.aplat('M27.4 63 L 31.4 63 L 29.4 65.6 Z','#b8402c');t.coup('M29.4 65 C 29.4 68.4 26.6 69 25.4 67.8',((0,.9),(1,.5)),e);t.coup('M29.4 65 C 29.4 68.4 32.2 69 33.4 67.8',((0,.9),(1,.5)),e)
    # Pan de mur éclaté, briques à nu sur la tranche.
    r=random.Random(8);N=[(-44,-40),(-30,-42),(0,-41),(30,-42),(44,-39),(43,-20),(46,-2),(41,18),(44,34),(33,38),(28,45),(8,42),(-8,46),(-26,41),(-38,43),(-42,30),(-46,14),(-41,-6),(-45,-22)]
    q=[(x+r.uniform(-.9,.9),z+r.uniform(-.9,.9)) for x,z in repartir(N+[N[0]],3.6)[:-1]]
    a.plaque(q,3.,a.peint(t,.72,.6,.05,vernis=.1),(0,-7,45),(90,0,0),b=.7,pas=1.6)
    pl=a.pierre('ivoire',0,.2);br=a.pierre('brique')
    a.plaque([(x*1.015,z*1.012) for x,z in q],3.6,pl,(0,-3.8,45),(90,0,0),b=.9)
    for j in range(8):
        z=8+j*10.6;dec=(j%2)*9
        xs=[x for x,zz in N if abs(zz+45-z)<13];g0,d0=min(xs)-1.5,max(xs)+2.5
        x=g0-dec*.5
        while x<d0:
            w=min(18,d0-x+r.uniform(-2,3))
            if w>5:a.bloc((x+w/2,4,z),(w-1.4,12,9.2),br,1.2,(0,r.uniform(-1.,1.),r.uniform(-1.5,1.5)))
            x+=18
        a.bloc((0,4,z+5.3),(d0-g0-6,10,1.8),pl,.5)
    # Vrai rebord et vraie soucoupe.
    a.bloc((0,-10,0),(104,46,7),a.bois('chene',0),1.8)
    a.tour([(.1,1),(9,1),(16,4),(20,7.4),(19,8.4),(14,5.4),(8,3.4),(.1,3)],a.terre('#7fc4c0','#23636a'),(22,-21,3.4),lisse=4,n=56);a.anneau3(19.5,19.5,.6,a.or_,(22,-21,11.4),n=56)
    a.tour([(.1,6.2),(16.2,6.2)],a.uni('#fffaf0',.12,vernis=1.,grain=.02,sss=.2),(22,-21,3.4),n=48)
    # Pinceau posé, encore humide.
    with a.groupe((-24,-24,5.6),(0,0,12)):
        a.fil([(-18,0,0),(6,0,0)],((0,.8),(.7,1.7),(1,1.5)),a.bois('noyer',0),lisse=0);a.fil([(6,0,0),(11,0,0)],1.9,a.or_,lisse=0);a.fil([(11,0,0),(16,0,-.2),(20,0,-.6)],((0,2.),(.5,2.5),(1,.3)),a.uni('#e58a34',.4,vernis=.6),lisse=4)


@objet('door_plate',az=-20,el=8)
def door_plate(a):
    # Plaque de porte à ton nom : émail bombé, paraphe d'or, une pastille par ville et la crête d'Oréa ; clochette dessous.
    W,H=100,58
    cart=[(-50,-12),(-46,-14),(-44,-24),(-36,-26),(-32,-29),(32,-29),(36,-26),(44,-24),(46,-14),(50,-12),(50,12),(46,14),(44,24),(36,26),(30,28),(18,30),(10,38),(0,41),(-10,38),(-18,30),(-30,28),(-36,26),(-44,24),(-46,14),(-50,12)]
    ve=a.bois('noyer',0)
    a.plaque([(x*1.10,z*1.12) for x,z in cart],7,a.uni('#1c5558',.4,vernis=.5,clair='#7fc4b8',grain=.6,eg=.12),(0,4,0),(90,0,0),b=1.8)
    a.plaque([(x*1.035,z*1.05) for x,z in cart],4.4,a.or_,(0,-1,0),(90,0,0),b=1.4)
    t=Toile(1200,840,'#f7ecd0',4,2);g=t.bruit(22)
    t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.90+.14*g)[...,None],0,255).astype(np.uint8))
    uv=lambda x,z:((x+50)/100*100,(41-z)/70*100)
    k=[uv(x*.90,z*.88) for x,z in cart];t.trait(k+[k[0]],3.2,'#1d4f8f');k=[uv(x*.83,z*.78) for x,z in cart];t.trait(k+[k[0]],1.,'#c58a2c',1)
    # Paraphe : une boucle de plume, illisible exprès.
    P=[(-30,-3),(-27,8),(-22,10),(-21,0),(-25,-8),(-18,-4),(-13,4),(-11,-4),(-7,3),(-4,-5),(1,3),(4,12),(6,3),(4,-6),(10,-3),(14,4),(16,-4),(21,3),(23,-4),(30,2)]
    q=[uv(x,z-1.5) for x,z in a.courbe(P,8)]
    t.coup(q,((0,1.),(.10,4.6),(.2,2.),(.34,3.8),(.5,2.),(.62,4.8),(.75,2.),(.9,3.4),(1,.8)),'#17396b')
    t.coup([uv(x,z) for x,z in a.courbe([(-28,-15),(-8,-12.4),(12,-15.6),(30,-11.6)],8)],((0,.6),(.4,3.4),(1,.5)),'#c58a2c',1)
    a.plaque(cart,4.6,a.terre('#f7ecd0','#c9ae7c',peint=t),(0,-4.4,0),(90,0,0),b=1.7,pas=1.2,res=3)
    # Crête d'Oréa au fronton.
    a.perle((0,-6.6,27.5),8.4,a.uni('#1f7a78',.15,vernis=1.,clair='#a9efe0'),(1,.42,1));a.anneau3(8.6,8.6,1.1,a.or_,(0,-7,27.5),(90,0,0),n=40)
    a.fil([(x*5.6,-10.8,27.5+z*5.6) for x,z in ((-.9,-.55),(-.5,.2),(.1,.75),(.75,.5),(.7,-.1),(.3,-.05),(.35,.25))],((0,.5),(.5,1.5),(1,.5)),a.or_,lisse=6)
    # Quatre pastilles vissées : la gare, la forge, le mur tenu, les deux anneaux.
    E=[((-40,18),'#2f6f9f'),((40,18),'#c8552a'),((-40,-18),'#d99a3a'),((40,-18),'#7a4f9a')]
    for i,((x,z),c) in enumerate(E):
        a.tour([(.1,0),(7.4,0),(7.4,1.6),(6.4,2.6),(.1,3.)],a.uni(c,.18,vernis=1.,clair='#fff0d0',grain=.08),(x,-6,z),(90,0,0),n=32);a.anneau3(7.5,7.5,1.05,a.or_,(x,-7,z),(90,0,0),n=36)
        y=-9.6;iv=a.uni('#fff3d2',.35)
        if i==0:
            a.anneau3(4.,4.,.6,iv,(x,y,z),(90,0,0),n=28);a.fil([(x,y,z),(x,y,z-2.8)],.6,iv,lisse=0);a.fil([(x,y,z),(x+2.8,y,z+.9)],.6,iv,lisse=0)
        elif i==1:a.fil([(x-1.6,y,z-3.4),(x-2.6,y,z),(x+.2,y,z+4.6),(x+.6,y,z+1.4),(x+2.6,y,z+.4),(x+1.6,y,z-3.4),(x-1.6,y,z-3.4)],.75,iv,lisse=5)
        elif i==2:
            for j in range(3):
                for s in (-1,1):a.bloc((x+s*(2.3 if j%2 else 1.5)+(0 if j%2 else .8),y,z-2.8+j*2.8),(3.9,.9,2.1),iv,.35)
        else:
            for s in (-1,1):a.anneau3(2.9,2.9,.65,iv,(x+s*1.7,y,z),(90,0,0),n=26)
    # Clochette de facteur, au bout d'une potence de bronze.
    a.fil([(-9,-4,-31),(-9,-6,-37),(0,-7,-39),(9,-6,-37),(9,-4,-31)],1.5,a.bronze,lisse=6)
    a.tour([(.1,0),(2.4,-.4),(4.8,-4),(5.8,-11),(9.4,-15.6),(9.8,-17),(8.4,-17),(5,-11),(.1,-6)],a.or_,(0,-7,-39.6),lisse=4,n=40);a.anneau3(2.,2.,.8,a.or_,(0,-7,-39),(90,0,0),n=20);a.perle((0,-7,-57),2.9,a.bronze,n=20)


# ================================================================ Recettes : meubles du mode construction
def chemin_table(a,mat,W,z,L,chute,ep=.8):
    """Chemin de table posé dans la largeur : retombe devant et derrière."""
    T=L+2*chute
    def f(u,v):
        s=(v-.5)*T;x=(u-.5)*W
        if abs(s)<L/2:return (x,s,z+.5)
        k=abs(s)-L/2;sg=1 if s>0 else -1
        return (x+.5*sin(k*.3+u*5),sg*(L/2+1.2+.9*sin(u*9)*min(1,k/12)),z+.5-k)
    return a.nappe(f,14,60,mat,ep=ep)


@objet('meuble_table',az=-33,el=22)
def meuble_table(a):
    # Version posée : chêne tourné, incrustations de corail, chemin brodé et branche de corail en coupe.
    L,P,H=106,58,50
    for i in range(4):a.planche_bois((0,-P/2+P/8+i*P/4,H),(L,P/4-.3,5),'chene',1.)
    a.planche_bois((0,-P/2-.6,H),(L+5,4.4,6.4),'noyer',1.5);a.planche_bois((0,P/2+.6,H),(L+5,4.4,6.4),'noyer',1.5)
    for s in (-1,1):a.planche_bois((s*(L/2+.8),0,H),(4.4,P+4,6.4),'noyer',1.5)
    co=a.uni('#d8624f',.42,sss=.15,clair='#ffd3bf',vernis=.35)
    a.planche_bois((0,-P/2+4,H-7.4),(L-16,3.4,9),'chene',1.);a.planche_bois((-L/2+6,0,H-7.4),(3.4,P-14,9),'chene',1.)
    for i in range(9):a.plaque([(0,-2.4),(3.6,0),(0,2.4),(-3.6,0)],1.4,co if i%2==0 else a.or_,(-40+i*10,-P/2+2,H-7.2),b=.4)
    for i in range(3):a.plaque([(0,-2.4),(3.6,0),(0,2.4),(-3.6,0)],1.4,co if i%2==0 else a.or_,(-L/2+4,-12+i*12,H-7.2),(90,0,-90),b=.4)
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*(L/2-6),sy*(P/2-5)
            a.bloc((x,y,H-8),(9.4,9.4,12),a.bois('noyer',2),1.6)
            pied_tourne(a,x,y,H-14,5.4,a.bois('noyer',2));a.anneau3(4.4,4.4,1.,a.or_,(x,y,6.4),n=28);a.perle((x,y,2.6),4.6,a.bois('noyer',2),(1,1,.7))
        a.planche_bois((sx*(L/2-6),0,15),(4,P-14,4.4),'noyer',1.)
    a.planche_bois((0,0,15),(L-14,4,4.4),'noyer',1.)
    t=toile_vague('#1f6a6b','#e9be66',420,1200,7,.85,'#0f3f43',7)
    t.im=t.im;ts=Toile(420,1200,'#1f6a6b',7);b=ts.bruit(14);ts.im=Image.fromarray(np.clip(np.asarray(ts.im,np.float32)*(.78+.42*b)[...,None],0,255).astype(np.uint8))
    ts.cadre(7,3.4,'#e9be66',1);ts.cadre(13,1.,'#e9be66',1);ts.vague(50,88.4,.78,'#f2d48c','#0f3f43');ts.vague(50,40,.78,'#f2d48c','#0f3f43')
    chemin_table(a,a.peint(ts,.75,.5,.5),34,H+3,P+5,26)
    a.fils([[(x,-P/2-3.7,H-23),(x+a.alea.uniform(-.5,.5),-P/2-4,H-29)] for x in np.linspace(-16.5,16.5,30)],((0,.6),(1,.4)),a.soie)
    # Coupe de céladon et corail.
    a.tour([(.1,0),(7,0),(6,2),(5,4),(10,8),(15,14),(14,14.4),(8,9),(.1,8)],a.terre('#a9d8c8','#4f9486'),(-26,6,H+3),lisse=3,n=40)
    a.corail((((-26,6,H+10),(0,-.1,1),12,2.4),((-28,6,H+10),(-.8,-.1,.9),10,2.),((-24,6,H+10),(.8,-.1,.9),10,2.)),co,3,31,.75)
    # Deux livres et une bougie.
    for i,(c,rz) in enumerate((('#2f3d63',8),('#7a2f24',-6))):
        a.bloc((31,3,H+5.6+i*5),(21-2*i,15-i,1.1),a.cuir(c),.4,(0,0,rz));a.bloc((31,3,H+3.8+i*5),(20-2*i,14-i,3.),a.papier_tranche(),.3,(0,0,rz));a.bloc((31,3,H+3.6+i*5-1.6),(21-2*i,15-i,1.),a.cuir(c),.4,(0,0,rz))


@objet('meuble_siege',az=-35,el=17)
def meuble_siege(a):
    # Fauteuil de chêne à oreilles : plaid à la crête, coussin de corail, croisillons, étoile au fronton.
    bz=a.bois('chene',2);bx=a.bois('chene',0);by=a.bois('chene',1);o=a.or_
    li=a.tissu('#c69a72','#4a2c18',.5,.7)
    for sx in (-1,1):
        a.bloc((sx*30,-26,24),(8,8,48),bz,1.6);a.bloc((sx*30,24,30),(8,8,60),bz,1.6)
        a.bloc((sx*30,-26,3),(9,9,6),o,1.4);a.bloc((sx*30,24,3),(9,9,6),o,1.4)
        # Accoudoir et volute.
        a.bloc((sx*30.5,-2,50),(11,58,6),by,2.4);a.perle((sx*30.5,-31.6,49.6),6.2,by,(.92,.62,.9));a.anneau3(3.2,3.2,.9,o,(sx*30.5,-35.4,49.6),(90,0,0),n=24)
        a.bloc((sx*30,0,16),(5,46,6),by,1.1)
        # Croisillons de côté.
        for k in range(4):
            for s in (-1,1):a.bloc((sx*30,-16+k*11,33),(2.6,2.6,31),bz,.6,(s*32,0,0))
        # Oreille du dossier.
        a.plaque([(12,44),(28,44),(30,66),(29,88),(24,96),(14,94),(17,78),(12,62)],6.5,bz,(sx*29,0,0),(90,0,90),b=2.)
        a.perle((sx*29,20,96),5.4,by,(.8,1.2,.9))
    a.bloc((0,-26,16),(54,6,12),bx,1.4);a.bloc((0,-29.4,16),(40,1.6,1.4),o,.4)
    a.plaque([(-8,-3),(0,-6.4),(8,-3),(8,3),(0,6.4),(-8,3)],2,o,(0,-29.6,16),b=.6);a.gemme3((0,-31.2,16),2.6,a.jade)
    a.bloc((0,2,24),(56,50,6),bx,1.4)
    # Dossier incliné.
    with a.groupe((0,24,62),(-10,0,0)):
        a.bloc((0,2,0),(54,5,66),bz,1.6)
        coussin(a,(0,-2.8,0),(50,60,11),li,(90,0,0),1.,a.tissu('#7a4a2a'))
        a.plaque([(-31,30),(31,30),(30,38),(18,42),(8,45),(0,49),(-8,45),(-18,42),(-30,38)],7,bx,(0,1,0),b=2.)
        a.etoile3((0,-3.6,38.6),(7,2,4.6,2,7,2,4.6,2),1.9,o)
    coussin(a,(0,-3,33),(53,54,17),li,(0,0,0),1.,a.tissu('#7a4a2a'))
    # Plaid brodé.
    t=fond_toile(420,980,'#1f6a6b',8);t.cadre(6,3.2,'#e9be66',1);t.cadre(11,1.,'#e9be66',1);t.vague(50,48,.98,'#f2d48c','#0f3f43')
    pr=[(-3.,33.,40.),(-3.6,14.8,42.),(-3.,11.8,56.),(-3.,14.8,74.),(-3.,19.,92.),(-3,22.4,103.),(-3,29.,107.),(-3,37.,102.),(-3,38.,84.)]
    P=np.array(a.courbe([(p[1],p[2]) for p in pr[1:]],8));s=np.array([0]+list(np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))));s/=s[-1]
    a.nappe(lambda u,v:(1.5+(u-.5)*31,float(np.interp(v,s,P[:,0]))-1.7+.8*sin(u*8+v*5),float(np.interp(v,s,P[:,1]))),14,60,a.peint(t,.75,.5,.6),ep=1.)
    a.fils([[(1.5+x,13.4,43),(1.5+x+a.alea.uniform(-.4,.4),10.6,38.6)] for x in np.linspace(-14.6,14.6,26)],((0,.6),(1,.4)),a.soie)
    # Coussin de corail.
    t=fond_toile(400,300,'#8f2f2c',9);t.cadre(8,2.2,'#e9be66',1);t.vague(50,50,.74,'#f0cf88',None)
    coussin(a,(-6,3.5,49),(30,21,11),a.peint(t,.7,.5,.7),(68,0,10),1.)


@objet('meuble_bahut',az=-31,el=18)
def meuble_bahut(a):
    # Bahut du phare : deux portes à claire-voie, un phare sculpté dont la lampe brûle, crête d'or.
    L,P,H=96,42,74
    bx=a.bois('noyer',0);bz=a.bois('noyer',2);o=a.or_;cz=a.bois('chene',2);cx=a.bois('chene',0)
    a.bloc((0,0,H/2+4),(L-6,P-6,H-10),bz,1.2)
    for sx in (-1,1):
        for sy in (-1,1):
            a.bloc((sx*(L/2-3),sy*(P/2-3),H/2),(7,7,H),cz,1.4);a.bloc((sx*(L/2-3),sy*(P/2-3),2),(8.4,8.4,4.4),o,1.2)
    a.bloc((0,0,H),(L+7,P+6,5.4),cx,1.8);a.bloc((0,0,H-4.4),(L+1,P+1,3.4),bx,1.);a.bloc((0,0,9),(L+1,P+1,5),cx,1.2)
    f=-P/2+2.2
    # Portes latérales.
    for sx in (-1,1):
        x=sx*30.5
        a.bloc((x,f,40),(25,2.6,53),a.uni('#1c0f09',.8),.4)
        for dx in (-11.4,11.4):a.bloc((x+dx,f-1.6,40),(3.6,3.,54),cz,.8)
        for z in (14.6,40,65.4):a.bloc((x,f-1.6,z),(26,3.,3.6),cx,.8)
        for z0 in (27.4,52.7):
            for k in range(-2,3):
                for s in (-1,1):
                    a.bloc((x+k*4.6,f-.9,z0),(1.3,1.6,24-abs(k)*4.6),cz,.3,(0,s*33,0))
            a.bloc((x,f-1.8,z0),(5.4,1.6,5.4),o,.5,(0,45,0))
        a.anneau3(2.8,2.8,.8,o,(x-sx*10.4,f-4.6,38.6),(80,0,0),n=24);a.perle((x-sx*10.4,f-3.6,41.4),1.8,o)
    # Niche centrale : phare en relief.
    t=fond_toile(420,860,'#123f4c',5)
    for i in range(12):
        w=pi*(i+.5)/12;t.aplat([(50,31),(50+90*cos(w-.05)*1.3,31-80*sin(w-.05)*.8),(50+90*cos(w+.05)*1.3,31-80*sin(w+.05)*.8)],'#c99a48',.6)
    for k in range(4):t.coup([(100*j/30,80+k*5+1.7*sin(j*.9+k*1.7)) for j in range(31)],((0,1.4),(.5,3.4),(1,1.4)),('#e8f1da','#7fcabd','#4aa39c','#2d7f80')[k],.2)
    a.nappe(lambda u,v:((u-.5)*30,f-.6,12+v*56),4,6,a.peint(t,.5,.4,0,vernis=.3),ep=1.)
    iv=a.pierre('ivoire',0,.22)
    a.tour([(8,0),(6.8,8),(5.6,19),(5.2,24)],iv,(0,f-2,19),n=32);a.tour([(7.3,0),(7.,3),(6.4,6.6)],a.uni('#c8432f',.5),(0,f-2.1,25),n=32)
    a.tour([(6.,0),(5.8,4)],a.uni('#c8432f',.5),(0,f-2.1,37),n=32)
    a.tour([(5.2,0),(7.6,.8),(7.6,2),(5.2,2.6)],o,(0,f-2,42.6),n=32);a.tour([(3.8,0),(3.8,6.6)],a.lumiere('#ffdf8a',2.6),(0,f-2,45),n=24)
    for w in range(6):a.fil([(4.5*cos(w*pi/3),f-2+4.5*sin(w*pi/3),45),(4.5*cos(w*pi/3),f-2+4.5*sin(w*pi/3),52)],.5,o,lisse=0)
    a.tour([(6.2,0),(4.4,2.6),(1,5),(.8,7),(.1,8)],o,(0,f-2,52),lisse=2,n=32);a.halo((0,f-6,48.6),20,'#ffcf6a',.62)
    a.fil([(-13,f-3,17),(-7,f-4,21),(0,f-3.4,17.6),(7,f-4,21),(13,f-3,17.4)],((0,.8),(.5,2.),(1,.8)),a.nacre_vive(),lisse=8)
    for s in (-1,1):a.bloc((s*15.6,f-1.8,40),(3.4,4,56),cz,1.);a.bloc((s*15.6,f-4,64),(4.4,2,5),o,.6)
    # Dessus : instrument, coquille, lampe.
    a.tour([(.1,0),(8,0),(7,2),(3,4),(2.4,8)],o,(-32,2,H+2.6),lisse=2,n=32)
    for r,rot in ((11,(90,0,0)),(10,(90,0,60)),(9,(20,30,0))):a.anneau3(r,r,.8,o,(-32,2,H+21),rot,n=48)
    a.perle((-32,2,H+21),3.6,a.jade)
    a.livre(20,14,5.5,a.cuir('#7a2f24'),dos=0,coins=False,pos=(20,2,H+5.6),rot=(-90,0,14));a.livre(18,13,5,a.cuir('#23565c'),dos=0,coins=False,pos=(21,2,H+11),rot=(-90,0,-8))
    a.tour([(.1,7),(3,6.2),(7,2.4),(8,0),(6,-.4)],a.nacre_vive(),(20,1,H+14.),(0,0,0),n=28,onde=lambda w,t:1+.09*cos(w*9))


@objet('meuble_livres',az=-31,el=13)
def meuble_livres(a):
    # Bibliothèque de chêne sombre à fronton, quatre rayons pleins, cristaux de sel entre les livres.
    L,P,H=78,30,132
    bx=a.bois('chene',0);bz=a.bois('chene',2);o=a.or_;n_=a.bois('noyer',2)
    a.bloc((0,P/2-2,H/2),(L-6,3,H-8),n_,.8)
    for sx in (-1,1):
        a.bloc((sx*(L/2-3),0,H/2),(6,P,H-6),bz,1.2);a.bloc((sx*(L/2-3),-P/2-.6,H/2-1),(4.4,2,H-30),n_,.7)
        for z in (20,H-18):a.bloc((sx*(L/2-3),-P/2-1.4,z),(6.6,2.6,5),o,.8)
        a.tour([(3.4,0),(4,2),(2,5),(3,8),(1.4,11),(.1,14)],o,(sx*(L/2-2),-2,H+3),lisse=3,n=24)
    a.bloc((0,-1,6),(L+7,P+5,12),bx,2.);a.bloc((0,-P/2-3,6),(L-12,2,5.4),n_,.7)
    a.bloc((0,-1,H-3),(L+6,P+5,6),bx,1.8);a.bloc((0,-1,H+1.4),(L+10,P+8,3.4),bx,1.2)
    a.plaque([(-26,0),(26,0),(22,5),(12,8),(5,14),(0,16),(-5,14),(-12,8),(-22,5)],5,bx,(0,-P/2+2,H+2.6),b=1.4)
    a.etoile3((0,-P/2-1.4,H+9.6),(6,1.8,4,1.8,6,1.8,4,1.8),1.7,o)
    for z in (13,41,69,97):a.bloc((0,0,z),(L-10,P-2,3.6),bx,.9);a.bloc((0,-P/2+.4,z),(L-12,1.4,1.2),o,.3)
    x0,x1,y=-L/2+7,L/2-7,-P/2+3
    rangees(a,x0,x1,y,15,24,P-9,21,trou=.62);rangees(a,x0,x1,y,43,24,P-9,22);rangees(a,x0+24,x1,y,71,24,P-9,23);rangees(a,x0,x1,y,99,23,P-9,27,trou=.55)
    sel=a.cristal_mat('#fbe3dc','#d79a94',.22,.14)
    for x,h,r,dx in ((14,15,4.4,-.15),(20,11,3.4,.3),(9,8,2.6,-.4)):a.cristal((x,-6,15),(dx,-.15,1),r,h,sel)
    # Lampe allumée, coquillage, coupe d'or.
    vl=a.verre_lampe((-25,-9,84),9,'#fffbe0','#ffcf6a','#d97a1c',1.9)
    a.bloc((-24,-3,72),(13,13,2),o,.6);a.bloc((-24,-3,81),(9.6,9.6,15),vl,.4)
    for sx in (-1,1):
        for sy in (-1,1):a.bloc((-24+sx*5,-3+sy*5,81),(1.4,1.4,16),o,.3)
    a.tour([(9.4,0),(2.4,4.4),(.1,6)],o,(-24,-3,89),(0,0,45),n=4,angle=20);a.halo((-24,-9,81),20,'#ffb84e',.5)
    a.tour([(.1,0),(5,0),(4,1.4),(1.4,3),(1.4,6),(6.4,10),(7,16),(6.4,16),(1,9)],o,(17,-3,99),lisse=2,n=28)
    for s in (-1,1):a.fil([(17+s*6.4,-3,113),(17+s*10.4,-3,112),(17+s*9.4,-3,107),(17+s*5,-3,106)],.8,o,lisse=6)


@objet('meuble_tapis',az=-30,el=33)
def meuble_tapis(a):
    # Tapis étalé : fond bordeaux, soleil levant sur la houle, bordure de crêtes, franges aux deux bouts.
    t=fond_toile(1100,760,'#7a2025',13,(.76,.46))
    o='#e0b264'
    t.cadre(3,3.2,'#d9bf8a');t.cadre(8.4,7.,'#2a3f52');t.cadre(13.4,1.6,o);t.cadre(16.4,.8,o)
    for i in range(22):
        x=10+i*3.8
        for y in (8.4,91.6):t.coup([(x-1.4,y+1.3),(x-.4,y-1.8),(x+1.2,y-.4)],((0,.6),(.5,1.9),(1,.4)),o)
    for i in range(12):
        y=16+i*6.2
        for x in (5.8,94.2):t.coup([(x-.8,y+2),(x-.6,y-2),(x+1.,y-.6)],((0,.6),(.5,1.9),(1,.4)),o)
    cx,cy=50,57;e=t.sy/t.sx
    for i in range(17):
        w=pi*(i+.5)/17;r2=36 if i%2==0 else 28
        t.aplat([(cx+17*cos(w+.07)*e,cy-17*sin(w+.07)),(cx+r2*cos(w)*e,cy-r2*sin(w)),(cx+17*cos(w-.07)*e,cy-17*sin(w-.07))],'#f0bf55' if i%2==0 else '#e08a3a')
    t.rond(cx,cy,15.6,'#f3c65c');t.rond(cx,cy,12.6,'#c9552a');t.rond(cx,cy,10.8,'#f6d98c')
    t.aplat([(18.5,60),(81.5,60),(81.5,81.4),(18.5,81.4)],'#5a161c')
    for k in range(4):
        c=('#f0dcae','#d9a653','#5fa39d','#d9a653')[k]
        t.coup([(19+62*j/60,61+k*5.4+1.7*sin(j*.52+k*1.6)) for j in range(61)],((0,1.),(.5,3.1),(1,1.)),c)
    t.vague(30,50,.40,'#f0dcae','#4a1014',0);t.vague(70,50,.40,'#f0dcae','#4a1014',0,-1)
    for x in (20.5,79.5):
        for y in (22,):t.rond(x,y,3.4,o);t.rond(x,y,1.7,'#2a3f52')
    m=a.peint(t,.88,.45,.6)
    W,H=128,86
    def f(u,v):
        k=max(0,u+(1-v)-1.72)
        return ((u-.5)*W-26*k,(v-.5)*H+22*k,1.6+.5*sin(u*11+v*3)*.8+60*k*k)
    a.nappe(f,48,32,m,ep=2.4)
    fr=a.tissu('#e6cf9a','#7a5a2a',.5)
    L=[]
    for s,u in ((-1,0.),(1,1.)):
        for i in range(44):
            p=Vector(f(u,(i+.5)/44));L.append([tuple(p),tuple(p+Vector((s*4.4,a.alea.uniform(-.5,.5),-.6 if p.z<4 else 0))),tuple(p+Vector((s*9,a.alea.uniform(-1.2,1.2),-1. if p.z<4 else -1)))])
    a.fils(L,((0,1.),(1,.65)),fr,lisse=3,res=1)


@objet('meuble_trophee',az=-38,el=8)
def meuble_trophee(a):
    # Le Cerf des cimes : buste de bronze doré, bois d'ivoire à pointes d'or, collier de jade, socle de noyer.
    br=a.metal('cuivre',.36,.18);o=a.or_;iv=a.uni('#efe0bd',.38,clair='#fffbe8',vernis=.3,sss=.1)
    a.tour([(.1,0),(25,0),(26,2.4),(24,5),(20,7),(18.6,12),(20,14),(20,16),(.1,16)],a.bois('noyer',2),lisse=0,n=56)
    a.anneau3(24.6,24.6,1.1,o,(0,0,3.6),n=56);a.anneau3(19.9,19.9,.9,o,(0,0,14.8),n=56)
    a.plaque([(-9,-2.6),(9,-2.6),(10,0),(9,2.6),(-9,2.6),(-10,0)],1.6,o,(0,-19.4,9.8),(84,0,0),b=.5)
    C=[[(0,5,17,15,1,.85,.6),(0,4,28,12.6,.95,.95,1),(0,1,40,9.6,.9,1,1),(0,-3,51,8.2,.88,1,1),(0,-7,58,8.0,.92,1,1)],
       [(0,-9,60,7.8,.96,1.1,.95),(0,-17,56.4,5.9,.92,1,.95),(0,-25,51.6,4.5,.95,1,.9),(0,-30.6,48.4,4.0,1.05,.9,.85)],
       [(0,-10,52,5.2),(0,-20,48.6,3.8),(0,-27.6,46.2,3.)]]
    for s in (-1,1):
        C+=[[(s*5.4,-3,63,3.),(s*11,1,65.6,3.2,.9,.5,1),(s*17,4,67,2.2,.9,.45,.9),(s*20.6,6,67.6,.9)],[(s*4.2,-13,60.6,2.7),(s*3.6,-18,58.4,1.8)],[(s*3.4,-4,65,2.6),(s*4.4,-3,69,2.)]]
    a.organique(C,br,.85,5)
    # Crinière en mèches.
    L=[]
    for i in range(34):
        w=(i/33-.5)*2.7;z=35-3*abs(w);r=11.
        L.append([(r*.92*sin(w),4-r*cos(w),z+a.alea.uniform(0,7)),(r*1.2*sin(w),3-r*1.24*cos(w),z-8),(r*1.12*sin(w)+a.alea.uniform(-1,1),4-r*1.3*cos(w),z-16-a.alea.uniform(0,4))])
    a.fils(L,((0,.5),(.4,1.7),(1,.3)),br,lisse=4)
    for s in (-1,1):
        a.perle((s*5.9,-14.4,59.2),1.75,a.jade,n=16);a.fil([(s*4.9,-17.4,60.6),(s*6.4,-14.6,61.7),(s*6.9,-11.4,60.6)],((0,.3),(.5,.9),(1,.3)),br,lisse=4)
        a.perle((s*1.9,-33.6,49.4),1.,a.uni('#120a08',.8),(1,.6,.7),n=10)
        # Bois : merrain et andouillers.
        q=[(s*4.4,-3,68),(s*9,2,76),(s*18,6,86),(s*24,6,98),(s*22,2,111),(s*17,-1,121)]
        a.fil(q,((0,2.9),(.4,2.4),(.8,1.7),(1,.4)),iv,lisse=9)
        a.anneau3(3.,3.,1.,iv,(s*4.8,-2.6,69),(0,s*20,0),n=20)
        for p,q1,e in (((s*6.4,-1,72),[(s*7,-9,77),(s*8.4,-15,84)],None),((s*13.6,4.4,81.6),[(s*13,-4,88),(s*12.6,-8,96)],None),((s*22.6,6,93.6),[(s*30,3,98),(s*34.6,0,106)],None),((s*24,5.,102),[(s*30,3,110),(s*31,1,118)],None),((s*21,1.6,113),[(s*14,2,113),(s*8.6,1,118)],None)):
            a.fil([p,*q1],((0,1.9),(.6,1.4),(1,.3)),iv,lisse=7);e=q1[-1]
            a.perle(e,1.2,o,n=12)
        a.perle(q[-1],1.3,o,n=12)
    # Collier.
    q=[(11.7*sin(w),1.6-10.6*cos(w),33.4-3.6*cos(w)) for w in np.linspace(-pi,pi,40,endpoint=False)]
    a.fil(q,1.3,o,True,0);a.gemme3((0,-11.6,27.6),3.6,a.jade,serti=o,rot=(-12,0,0))
    a.etoile3((0,-15.6,63.4),(4.4,1.4,3,1.4,4.4,1.4,3,1.4),1.2,o,(-38,0,0))


@objet('meuble_iris',az=-28,el=16)
def meuble_iris(a):
    # Jardinière d'iris des marais : bac de bois à la houle, lames de feuilles, cinq fleurs violettes.
    L,P,H=74,34,28
    bx=a.bois('noyer',0);bz=a.bois('noyer',2);o=a.or_
    for i in range(3):
        a.planche_bois((0,-P/2,6+i*8.6),(L-4,4,8.2),'chene',1.);a.planche_bois((0,P/2,6+i*8.6),(L-4,4,8.2),'chene',1.)
        for s in (-1,1):a.planche_bois((s*L/2,0,6+i*8.6),(4,P,8.2),'chene',1.)
    for sx in (-1,1):
        for sy in (-1,1):a.bloc((sx*L/2,sy*P/2,H/2),(7,7,H+4),bz,1.4);a.perle((sx*L/2,sy*P/2,H+4),3.2,o)
    a.bloc((0,0,H-4),(L-4,P-4,4),a.uni('#2d1a10',.95,grain=.9,eg=.4,bosse=1.6),.5)
    for i in range(3):
        x=-20+i*20;a.fil([(x-9,-P/2-2.8,10),(x-5,-P/2-3.2,18),(x+2,-P/2-3.2,20),(x+5,-P/2-3,15),(x+1,-P/2-3,13.6)],((0,.5),(.5,1.7),(1,.5)),o,lisse=7)
    a.fil([(-L/2+5,-P/2-2.8,7),(L/2-5,-P/2-2.8,7)],.8,o,lisse=0)
    ve=a.uni('#5c8f3a',.42,clair='#d9f09a',sss=.1);al=a.alea
    for i in range(30):
        x,y=al.uniform(-30,30),al.uniform(-11,11);h=al.uniform(34,66);dx,dy=al.uniform(-13,13)+x*.28,al.uniform(-9,6);w=al.uniform(-.6,.6)
        a.nappe(lambda u,v,x=x,y=y,h=h,dx=dx,dy=dy,w=w:(x+dx*v*v+(u-.5)*5.4*(1-v**3)*cos(w),y+dy*v*v+(u-.5)*5.4*(1-v**3)*sin(w)-1.4*(1-abs(2*u-1)),24+h*v-8*v**4),4,12,ve,ep=.4)
    v1,v2=[],[]
    def pet(c1,c2,c3,g):
        t=toile_plume(c1,c2,c3,g,.05);y=np.linspace(1,0,t.h)[:,None];x=np.linspace(-1,1,t.w)[None,:]
        im=np.asarray(t.im,np.float32);k=np.clip((np.sin(x*22)*.5+.5)*np.clip(1-y*1.5,0,1)*.7,0,1)[...,None]
        im=im*(1-k)+np.array((250,240,220))*k;t.im=Image.fromarray(np.clip(im,0,255).astype(np.uint8));return a.peint(t,.45,.15,.5)
    mv=pet('#4a2a8a','#7a4fd0','#b99af0',3);mh=pet('#6a40b8','#9a78e4','#d8c8fa',4);ja=a.uni('#ffc23a',.5,clair='#fff0a0')
    def petale(c,w,mat,L_,l,mode):
        dx,dy=cos(w),sin(w)
        def f(u,v):
            q=u*2-1;la=l*(v**.6)*(1-v**5)**.6+.4
            if mode:r=L_*(1.0*sin(v*2.0));z=L_*(.42*sin(v*2.7)-.62*v*v*v)+1
            else:r=L_*(.42*sin(v*2.6));z=L_*(1.05*v-.12*v*v)
            f_=1.3*sin(q*5+v*3)*v
            return (c[0]+dx*(r-(0 if mode else 2.4*(1-q*q)*v*-1))-dy*q*la,c[1]+dy*r+dx*q*la,c[2]+z+(-1 if mode else 0)*q*q*la*.28+f_*.5)
        a.nappe(f,10,14,mat,ep=.4)
    for x,y,z,dx,rz,k in ((-24,-5,78,-6,.2,1.),(-8,4,96,-3,.9,1.1),(9,-6,84,2,.5,1.08),(25,2,92,7,.1,1.),(20,-9,62,9,.7,.86)):
        a.fil([(x*.7,y*.6,24),(x*.85,y*.8,24+(z-24)*.6),(x+dx*.6,y,z)],((0,1.5),(1,1.1)),ve,lisse=7)
        c=(x+dx*.6,y,z);a.perle((c[0],c[1],c[2]-2),2.4,ve,(1,1,1.7),n=14)
        for j in range(3):
            petale(c,rz+j*2*pi/3-pi/2,mv,15*k,7.6*k,1);petale(c,rz+j*2*pi/3-pi/2+pi/3,mh,15*k,6.2*k,0)
            w=rz+j*2*pi/3-pi/2;a.fil([(c[0]+cos(w)*3,c[1]+sin(w)*3,c[2]+3.6),(c[0]+cos(w)*8*k,c[1]+sin(w)*8*k,c[2]+7*k),(c[0]+cos(w)*12*k,c[1]+sin(w)*12*k,c[2]+6.6*k)],((0,.7),(.6,1.3),(1,.3)),ja,lisse=5)


@objet('meuble_repas',az=-26,el=31)
def meuble_repas(a):
    # Souper du marin : plateau, soupe fumante aux moules, miche entamée, poisson grillé et citron.
    o=a.or_;bo=a.bois('noyer',0)
    a.plaque([(x*62,y*42) for x,y in ((-1,-.7),(-.84,-1),(.84,-1),(1,-.7),(1,.7),(.84,1),(-.84,1),(-1,.7))],3.4,a.bois('chene',0),(0,0,1.7),(0,0,0),b=1.)
    a.fil([(x*61,y*41,5) for x,y in ((-1,-.7),(-.84,-1),(.84,-1),(1,-.7),(1,.7),(.84,1),(-.84,1),(-1,.7))],2.9,bo,True,0)
    for s in (-1,1):a.fil([(s*62,-13,6),(s*70,-9,11),(s*70,9,11),(s*62,13,6)],2.,o,lisse=6)
    # Bol.
    t=Toile(1200,360,'#2f6f86',5,1);g=t.bruit(18);t.im=Image.fromarray(np.clip(np.asarray(t.im,np.float32)*(.7+.6*g)[...,None],0,255).astype(np.uint8))
    for i in range(6):t.vague(8.3+16.6*i,52,.7,'#e8f0dc',None,0)
    t.trait([(0,88),(100,88)],5,'#e4b85e',1)
    a.tour([(13,0),(14,3),(22,10),(27.5,20),(28.5,26)],a.terre('#4f98ae','#1a4658',peint=t),(-20,8,3.4),lisse=6,n=64)
    a.tour([(28.4,26),(28,27.4),(26.6,27.2),(25.8,22),(.1,19)],a.terre('#cfe3dc','#7fa9a4'),(-20,8,3.4),lisse=3,n=64);a.anneau3(27.6,27.6,.8,o,(-20,8,30.8),n=64)
    a.tour([(.1,0),(26.2,0)],a.uni('#d9862c',.16,vernis=.8,clair='#ffd48a',eg=.3,grain=.2),(-20,8,26.6),n=48)
    al=random.Random(5)
    for x,y,rz in ((-31,2,20),(-22,-4,-40),(-9,2,80),(-13,16,150),(-28,16,-100)):
        for s,c in ((1,'#1d2433'),(-1,'#1d2433')):
            with a.groupe((x,y,28.4),(0 if s>0 else 38,0,rz)):a.perle((0,0,0),6.,a.uni(c,.2,vernis=.9,clair='#8fa0c8'),(1.25,.62,.32),n=20)
        a.perle((x,y,29.6),3.2,a.uni('#ff9a4a',.4,clair='#ffd9a0'),(1.4,.7,.5),(0,0,rz),n=12)
    ve=a.uni('#6fa53a',.5,clair='#d9f09a')
    for _ in range(8):a.feuille((-20+al.uniform(-13,13),6+al.uniform(-10,12),28.),(al.uniform(-1,1),al.uniform(-1,1),.2),5,ve,face=(0,-.2,1))
    va=a.voile_mat('#fff4e2',.42,.7)
    a.fil([(-22,10,32),(-29,10,45),(-18,10,58),(-26,10,72)],((0,1.),(.4,5.),(1,.3)),va,lisse=12);a.fil([(-12,12,32),(-6,12,43),(-13,12,54)],((0,1.),(.4,3.6),(1,.3)),va,lisse=12)
    # Miche fendue et tranche.
    pa=a.uni('#b8692a',.62,grain=.5,eg=.22,clair='#f6d08a',bosse=1.4);mi=a.uni('#f6e3b4',.85,grain=.7,eg=.7,bosse=1.2)
    a.organique([[(24,20,11,11.5,1,1,.82),(34,19,12,13.,1,1,.82),(45,18,11,11.,1,1,.82)]],pa,1.1,5,detail=(9.,1.))
    for x in (27,34,41):a.fil([(x-3.4,9.4,18.4),(x,14,22.4),(x+3.4,20,22.6),(x+5,26,19.6)],((0,.5),(.5,2.),(1,.5)),mi,lisse=6)
    with a.groupe((17,-3,8.6),(58,14,-8)):a.plaque([(-9,-7),(9,-7),(11,1),(8,8),(0,10),(-8,8),(-11,1)],4.4,mi,(0,0,0),(0,0,0),b=1.);a.fil([(-9,-7,0),(9,-7,0),(11,1,0),(8,8,0),(0,10,0),(-8,8,0),(-11,1,0)],2.5,pa,True,4)
    # Poisson.
    a.tour([(.1,0),(16,0),(25,2.4),(25,3.6),(16,1.8),(.1,1.8)],a.terre('#e2eadb','#9fb9ac'),(32,-19,3.4),n=56).scale=(1.12,.80,1)
    ec=a.uni('#8fa6b4',.24,clair='#f4fbff',vernis=.7,eg=.5,grain=.25);gr=a.uni('#c8843a',.4,clair='#ffd48a',vernis=.4)
    with a.groupe((31,-19,8.6),(0,0,8)):
        a.organique([[(-19,0,0,2.6,1,.7,1),(-12,0,.4,5.6,1,.62,1.),(-2,0,.8,7.2,1,.58,1.),(8,0,.2,5.4,1,.55,1),(16,0,0,2.4,1,.5,1),(19,0,0,1.8)]],ec,.7,4,rot=(-62,0,0))
        with a.groupe((0,0,0),(-62,0,0)):
            a.plaque([(17,0),(27,8),(24.4,0),(27,-8)],1.6,ec,(0,0,0),b=.5);a.plaque([(-6,6),(0,11.4),(9,8),(8,4)],1.4,ec,(0,0,0),b=.4)
            a.perle((-15,-2.6,1.6),1.4,a.uni('#141018',.1,vernis=1.),n=12)
            for x in (-7,-2,3,8):a.fil([(x-1.6,-3.6,4),(x,-4.4,0),(x+1.6,-3.4,-4)],((0,.3),(.5,.85),(1,.3)),gr,lisse=4)
    ci=a.uni('#f5cf3a',.4,clair='#fff6b0',sss=.2);bl=a.uni('#fff6c8',.5)
    for x,y,rz in ((45,-31,20),(53,-24,-30)):
        with a.groupe((x,y,9),(66,0,rz)):
            a.tour([(.1,-1.2),(6,-1.2),(6.4,0),(6,1.2),(.1,1.2)],ci,n=28);a.tour([(.1,1.3),(5.,1.3)],bl,n=24)
            for i in range(7):a.fil([(1*cos(i*.9),1*sin(i*.9),1.4),(4.8*cos(i*.9),4.8*sin(i*.9),1.4)],.35,ci,lisse=0)
    # Cuillère.
    a.fil([(-50,-30,5.4),(-34,-30,6),(-20,-31,5.6)],((0,1.7),(.5,1.),(1,1.2)),a.metal('argent',.2),lisse=5);a.perle((-14,-31.4,5.4),5.,a.metal('argent',.2),(1.35,.85,.35),n=24)


@objet('meuble_harpe',az=-26,el=11)
def meuble_harpe(a):
    # Harpe de salon : colonne tournée, console en crête, cordes d'or, caisse de noyer peinte de houle.
    o=a.or_;bz=a.bois('rouge',2);bn=a.bois('noyer',2)
    a.plaque([(-34,0),(34,0),(30,8),(-30,8)],34,a.bois('noyer',0),b=2.);a.fil([(-32,-17.4,4),(32,-17.4,4)],1.,o,lisse=0)
    for sx in (-1,1):
        for y in (-13,13):a.perle((sx*30,y,-1),3.4,o)
    # Colonne.
    a.tour([(5,0),(6.4,2),(6.4,6),(4.4,8),(4.,12),(4.6,40),(3.8,74),(5,78),(6,80),(6,84),(4.4,87),(6.6,94),(5,100),(2,103)],o,(-26,0,8),lisse=3,n=36,onde=lambda w,t:1+(.07*cos(w*10) if .16<t<.70 else 0))
    # Caisse sonore, du pied de la colonne vers l'épaule.
    q=[(-15,0,9),(-4,0,27),(8,0,48),(20,0,70),(29,0,91)]
    P=[Vector(p) for p in a.courbe(q,8)];som,F=[],[];n=len(P);K=16
    D=(P[-1]-P[0]).normalized();N_=Vector((D.z,0,-D.x))
    for i,p in enumerate(P):
        t=i/(n-1);w=13.5*(1-t)+6*t;d=8.*(1-t)+4.6*t
        for j in range(K):
            k=2*pi*j/K;c=p+N_*(d*cos(k)*(1.25 if cos(k)>0 else .55));som.append((c.x,c.y+w*abs(sin(k))**.75*np.sign(sin(k)),c.z))
    F=[(i*K+j,i*K+(j+1)%K,(i+1)*K+(j+1)%K,(i+1)*K+j) for i in range(n-1) for j in range(K)]+[tuple(range(K))[::-1],tuple(range((n-1)*K,n*K))]
    a.maille(som,F,bz,angle=60)
    a.fil([tuple(p-N_*4.6+Vector((0,-6.+4*(i/(n-1)),0))) for i,p in enumerate(P)],.9,o,lisse=0)
    for i in range(4):
        p=P[5+i*7]+N_*2+Vector((0,-13.6+i*1.7,0));a.fil([tuple(p+Vector(v)) for v in ((-3,1,-4),(-1,-.4,2.6),(3.6,-.4,3.4),(4.6,0,-.4),(2,0,-1.6))],((0,.4),(.5,1.4),(1,.5)),o,lisse=6)
    # Console en vague.
    cons=[(31,0,90),(24,0,94),(12,0,92),(0,0,96),(-12,0,106),(-24,0,113),(-33,0,121),(-31,0,132),(-21,0,132),(-20,0,124),(-26,0,123)]
    a.fil(cons,((0,5.6),(.2,5.),(.55,5.6),(.8,4.),(1,1.)),bz,lisse=10)
    a.fil([(x,-5.2,z+.6) for x,y,z in cons[1:9]],((0,.7),(.5,1.4),(1,.4)),o,lisse=10)
    a.perle((31,0,91),6.6,bz,(1,1.1,1));a.anneau3(4,4,1.1,o,(33,-5.6,91),(90,0,20),n=28)
    cr=a.uni('#e0483a',.35);cc=np.array(a.courbe(cons[:6],10))
    pied=np.array([tuple(p-N_*4.2) for p in P])
    for i in range(12):
        x=-15+i*3.6
        k=int(np.argmin(np.abs(pied[:,0]-x)));zb=pied[k,2];zt=float(np.interp(x,cc[::-1,0],cc[::-1,2]))-3
        a.fil([(x,-1,zb),(x-1.2,-4.4,zt)],.62,(cr if i%4==0 else a.uni('#fff0c4',.3,clair='#ffffff')),lisse=0)
        a.perle((x-1.2,-5.4,zt+2),1.25,a.or_pale,n=10)
    a.etoile3((-26,-6.6,98),(8,2.4,5,2.4,8,2.4,5,2.4),2.2,a.or_pale);a.gemme3((-26,-8.4,98),1.9,a.jade)


# ================================================================ Recettes : enclos
@objet('lineage_pollen',az=-22,el=12)
def lineage_pollen(a):
    # Fiole de pollen des lignées : poussière d'or vivante, fleur-mère au goulot, deux fils noués qui se croisent.
    o=a.or_pale
    ve=a.voile_mat('#d8fff4',.62,.55,True)
    prof=[(.1,0),(17,0),(22,3),(27,13),(27.5,25),(22,38),(12,47),(8,52),(8,62),(10.5,64),(10.5,66)]
    # Pollen : lit lumineux et grains en suspension.
    lit=a.verre_lampe((-4,-20,14),32,'#fffbd8','#ffd04a','#e07d12',1.8)
    a.tour([(.1,2.4),(16,2.4),(20.6,5),(25,13.5),(24.4,18),(17,20.4),(8,22.6),(.1,23)],lit,lisse=3,n=48,onde=lambda w,t:1 if t<.55 else 1+.04*sin(w*7))
    al=random.Random(4);g1=a.lumiere('#ffe27a',2.4);g2=a.lumiere('#fff7cf',3.)
    for i in range(70):
        w=al.uniform(0,2*pi);z=24+al.random()**1.5*30;r=al.random()**.5*np.interp(z,(24,38,47,54),(23,17,8,5))
        a.perle((r*cos(w),r*sin(w),z),al.uniform(.5,1.5),g1 if i%3 else g2,n=8)
    for i in range(20):
        w=al.uniform(0,2*pi);r=al.uniform(4,20);a.perle((r*cos(w),r*sin(w)-2,al.uniform(62,97)),al.uniform(.4,1.1),g1,n=8)
    a.tour(prof,ve,lisse=4,n=64)
    a.anneau3(10.4,10.4,1.3,o,(0,0,65.6),n=40);a.anneau3(8.6,8.6,1.4,o,(0,0,53),n=40)
    a.tour([(.1,-7),(17,-7),(20,-5),(19,-2),(23,1.4),(21,3)],a.or_,lisse=2,n=56)
    for k in range(6):
        w=2*pi*k/6-pi/2;a.fil([(20*cos(w),20*sin(w),0),(27.6*cos(w+.2),27.6*sin(w+.2),11),(28.4*cos(w),28.4*sin(w),20)],((0,1.5),(.7,1.),(1,.3)),a.or_,lisse=6)
    # Deux lignées tressées autour du col.
    for c,ph in (('#d8533c',0),('#2f9d92',pi)):
        a.fil([(9.4*cos(w+ph)*1.0,9.4*sin(w+ph),57.5+2.6*sin(2*w+ph)) for w in np.linspace(0,2*pi,30,endpoint=False)],1.2,a.tissu(c,None,.6),True,0)
    a.fil([(3,-9.4,57),(7,-15,48),(4,-24,40),(8,-28.5,30)],1.1,a.tissu('#d8533c',None,.6),lisse=7);a.fil([(-1,-9.4,57),(-5,-16,47),(1,-25,38),(-3,-28.6,27)],1.1,a.tissu('#2f9d92',None,.6),lisse=7)
    a.perle((8,-28.8,28.6),2.5,o,n=16);a.perle((-3,-29,25.6),2.5,o,n=16)
    # Fleur au goulot.
    t=toile_plume('#fff3c4','#ffd2dc','#f08aa6',3,.05);m=a.peint(t,.45,.2,.5,lueur=.12)
    for k in range(8):
        w=2*pi*k/8+.2;L=22 if k%2 else 18
        a.nappe(lambda u,v,w=w,L=L:((L*sin(v*1.45))*cos(w)-(u-.5)*13*sin(pi*min(1,.10+v*.9))**.7*sin(w),(L*sin(v*1.45))*sin(w)+(u-.5)*13*sin(pi*min(1,.10+v*.9))**.7*cos(w),67+L*(.80*v-.30*v**3)+1.6*(2*u-1)**2),6,12,m,ep=.45)
    for k in range(11):
        w=2*pi*k/11;a.fil([(0,0,66),(3*cos(w),3*sin(w),76),(7.*cos(w),7.*sin(w),83)],((0,.6),(1,.4)),a.uni('#f3dc8a',.5),lisse=4);a.perle((7.*cos(w),7.*sin(w),83.6),1.7,g2,n=10)
    a.halo((0,-12,16),42,'#ffcf4a',.6);a.halo((0,-4,82),24,'#ffe38a',.4)


@objet('pen_trough',az=-30,el=26)
def pen_trough(a):
    # Mangeoire en nervure de titan : berceau de côtes, foin, racines et fruits d'ambre.
    bx=a.bois('chene',0);bn=a.bois('miel',2);L=100
    # Auge en douelles.
    for i in range(9):
        w=pi*(i+.5)/9;a.bloc((0,-24*cos(w),36-21*sin(w)),(L,8.6,3.4),bx,1.1,(degres(w)-90,0,0))
    for s in (-1,1):
        a.plaque([(-25*cos(pi*i/16),36-22*sin(pi*i/16)) for i in range(17)][::-1],4,a.bois('noyer',2),(s*(L/2-3),0,0),(90,0,90),b=1.)
    # Côtes qui portent l'auge, pointes recourbées.
    os_=a.uni('#e8d3a6',.5,grain=.4,eg=.3,clair='#fff6d6',vernis=.2)
    for x in (-39,-13,13,39):
        for s in (-1,1):
            a.fil([(x,0,8),(x,s*16,11),(x,s*28,24),(x,s*30.5,40),(x+ (2 if x>0 else -2),s*27,53)],((0,4.2),(.45,3.6),(.8,2.8),(1,.8)),os_,lisse=8)
        a.perle((x,0,8),5.4,os_,(.9,1.2,.8))
    a.planche_bois((0,0,4),(L-4,9,7),'noyer',1.6)
    for s in (-1,1):a.planche_bois((s*39,0,2),(9,50,5),'noyer',1.6)
    for s in (-1,1):a.fil([(-L/2,s*25.4,37.4),(L/2,s*25.4,37.4)],2.2,a.bois('miel',0),lisse=0)
    for x in (-39,39):
        for s in (-1,1):a.corde([(x+.5*cos(w)*7,s*27.6+3.2*sin(w)*s,38+4.6*cos(w)) for w in np.linspace(0,2*pi,16)],1.1,a.tissu('#d9c08a'),lisse=1)
    # Foin.
    al=random.Random(3);tons=[a.uni(c,.75) for c in ('#d9b04a','#b8892f','#ecd07a','#9aa04a')]
    a.perle((0,0,35),20,tons[1],(2.25,1.05,.52))
    G=[[],[],[],[]]
    for i in range(430):
        x,y=al.uniform(-46,46),al.uniform(-21,21);z=36+9.5*max(0,1-(x/50)**2-(y/25)**2)+al.uniform(-2,2)
        w=al.uniform(0,2*pi);l=al.uniform(6,14);e=al.uniform(-.15,.55)
        G[i%4].append([(x-l*cos(w)/2,y-l*sin(w)/2,z-e*3),(x,y,z+al.uniform(0,2.5)),(x+l*cos(w)/2,y+l*sin(w)/2,z+e*7)])
    for q,m in zip(G,tons):a.fils(q,((0,.75),(1,.4)),m,res=1)
    # Fruits d'ambre, navets, feuilles.
    am=a.uni('#f0952a',.14,vernis=1.,sss=.3,clair='#ffe09a',grain=.05);ro=a.uni('#c8465a',.35,vernis=.5,clair='#ffc0c8');fe=a.uni('#6fa53a',.5,clair='#d9f09a')
    for x,y,r in ((-26,-9,7.6),(-14,-13,6.),(-20,3,6.6),(27,-8,7.)):
        a.perle((x,y,46),r,am,(1,1,.95));a.fil([(x,y,46+r*.9),(x+1,y,46+r*1.4)],.8,bn,lisse=0);a.feuille((x+1,y,46+r*1.25),(.8,-.3,.5),7,fe)
    for x,y,rz in ((5,-11,20),(15,1,-30)):
        with a.groupe((x,y,46),(62,0,rz)):
            a.tour([(.1,-9),(1.2,-6),(6,-1),(7.6,4),(5.6,8),(2,9.4),(.1,9.4)],ro,lisse=5,n=28)
            for d in ((-.5,.2,1),(.5,.2,1),(0,-.3,1)):a.feuille((0,0,9),d,13,fe)


@objet('pen_shelter',az=-33,el=17)
def pen_shelter(a):
    # Abri de Mue : toit d'écailles tombées, arches de nervure, litière et veilleuse.
    os_=a.uni('#dcc597',.5,grain=.4,eg=.3,clair='#fff6d6',vernis=.15);bx=a.bois('chene',0)
    ec=[a.uni(c,.24,vernis=.8,clair='#d9ffe8',grain=.25,eg=.14,bosse=1.4) for c in ('#4f8f76','#3b7a72','#6aa584','#89a86a')]
    R,L=40,74
    a.bloc((0,0,2.5),(L+16,2*R+4,5),a.pierre('ivoire'),2.)
    # Mur du fond et litière.
    for i in range(8):
        y=-R+7+i*(2*R-14)/7;h=math.sqrt(max(0,1-(y/R)**2))*46+2
        a.bloc((L/2-7,y,5+h/2),(3,10.2,h),a.bois('noyer',2),.8)
    al=random.Random(6);G=[]
    for i in range(330):
        x,y=al.uniform(-L/2-4,L/2-10),al.uniform(-R+8,R-8);w=al.uniform(0,2*pi);l=al.uniform(6,13);z=6+4.5*max(0,1-(y/R)**2)
        G.append([(x-l*cos(w)/2,y-l*sin(w)/2,z),(x,y,z+al.uniform(1,3)),(x+l*cos(w)/2,y+l*sin(w)/2,z+al.uniform(-1,2))])
    a.fils(G[::2],((0,.8),(1,.5)),a.uni('#e0b850',.75),res=1);a.fils(G[1::2],((0,.8),(1,.5)),a.uni('#b98a34',.75),res=1)
    # Arches.
    for k,x in enumerate((-L/2-3,-L/6,L/6,L/2)):
        q=[(x,-(R+.5)*cos(w),5+50*sin(w)) for w in np.linspace(0,pi,19)]
        a.fil(q,((0,4.),(.5,2.8),(1,4.)) if k==0 else 2.4,os_,lisse=2)
    # Écailles du toit, posées en rangs sur une peau sombre.
    a.nappe(lambda u,v:((u-.5)*(L+4),-(R+1.2)*cos(pi*(.04+.92*v)),5+51.4*sin(pi*(.04+.92*v))),4,30,a.uni('#1f4038',.6),ep=1.)
    rangs=10
    for j in range(rangs):
        for s in (-1,1):
            w=pi*(.11+.385*j/(rangs-1))
            for i in range(8):
                x=-L/2+1+(i+.5*(j%2))*L/7.4
                if x>L/2+3:continue
                y,z=s*(R+3.4)*cos(w),5+(50+4.)*sin(w)
                incl=degres(math.atan2(50*cos(w),R*sin(w)))
                m=ec[(i*3+j*2+(s>0))%4]
                with a.groupe((x,y,z),(0,0,0 if s<0 else 180)):
                    with a.groupe((0,0,0),(incl,0,0)):
                        a.nappe(lambda u,v:((u-.5)*11.6*(min(1,(v*3.4+.16))**.5),-10+14*v,3.6*(1-v)+1.2*(1-(2*u-1)**2)-.4),8,8,m,ep=1.3)
    a.fil([(-L/2-5,0,60),(0,0,61),(L/2+4,0,60)],((0,2.2),(.5,3.),(1,2.2)),os_,lisse=6)
    for i in range(6):a.cristal((-L/2+4+i*13,0,60),(0,0,1),3.,9-abs(i-2.5),os_,4,.6,.9)
    # Façade : corne au faîte, lanterne, gamelle.
    a.fil([(-L/2-3,0,55),(-L/2-9,0,62),(-L/2-10,0,72)],((0,3.2),(1,.6)),os_,lisse=6)
    a.fil([(-L/2-4,0,54),(-L/2-5,0,47)],.7,a.or_,lisse=0)
    a.tour([(.1,5),(2,4),(6,0),(5.4,-1)],a.or_,(-L/2-5,0,42.6),n=6,angle=20);a.tour([(5,0),(5.6,-5),(4.4,-10),(.1,-10)],a.verre_lampe((-L/2-11,-3,37),9,'#fffbe0','#ffcf6a','#d97a1c',2.),(-L/2-5,0,42),n=6,angle=20)
    a.halo((-L/2-9,-3,37),30,'#ffb84e',.6)
    a.tour([(.1,2),(7,2),(9,7),(10,7),(9,0),(.1,0)],a.terre('#5f9fae','#1a4658'),(-L/2-1,-22,5),n=36)


@objet('pen_course',az=-32,el=26)
def pen_course(a):
    # Parcours des Strates : trois marches de pierre feuilletée, une barre, un cerceau d'écaille et des fanions.
    st=a.pierre('sable',.30,.12);iv=a.pierre('ivoire',.0,.14,.45);bx=a.bois('miel',1);bz=a.bois('chene',2)
    al=random.Random(5)
    a.plaque([(-60+4*sin(i),0) for i in ()]+[(66*cos(w)*(1+.05*sin(w*5)),36*sin(w)*(1+.05*sin(w*4+1))) for w in np.linspace(0,2*pi,60)[:-1]],5,a.uni('#6f8f42',.9,grain=.9,eg=.35,bosse=1.6,clair='#c8dc7a'),(0,0,0),(0,0,0),b=1.8)
    def pile(x,y,w,d,h,rz):
        z=2;i=0
        while z<h:
            e=min(al.uniform(4.6,7.),h-z+2);k=1-.05*i
            a.bloc((x+al.uniform(-1.4,1.4),y+al.uniform(-1.4,1.4),z+e/2),(w*k,d*k,e*.97),st if i%2 else iv,1.6,(0,0,rz+al.uniform(-7,7)));z+=e;i+=1
        return z
    pile(-46,-6,26,30,9,6);pile(-22,4,26,30,21,-8);h=pile(4,10,26,30,35,5)
    for x,y in ((-58,-20),(-34,-24),(22,-14)):a.perle((x,y,3),3.6,iv,(1.3,1,.6),n=12)
    # Obstacle : deux potelets et deux barres.
    for y in (-26,16):
        a.bloc((46,y,20),(5,5,38),bz,1.1);a.bloc((46,y,4),(12,12,4),bz,1.2);a.perle((46,y,41),3.6,a.or_)
        for z in (14,27):a.bloc((42.8,y,z),(4,6.4,3),a.bronze,.7)
    co,cr=a.uni('#c8432f',.5),a.uni('#f0e2c0',.5)
    for z in (17,30):
        for k in range(7):a.fil([(42.4,-29+k*48/7,z),(42.4,-29+(k+1)*48/7,z)],2.2,co if k%2==0 else cr,lisse=0)
    # Cerceau de mue, tenu par une fourche, prêt à être traversé.
    ec=a.uni('#4f9a82',.24,vernis=.8,clair='#d9ffe8',grain=.2)
    with a.groupe((4,10,h+21),(0,0,26)):
        a.anneau3(18.6,18.6,2.2,a.or_,(0,0,0),(90,0,90),n=64)
        for i in range(16):
            w=2*pi*i/16
            with a.groupe((0,0,0),(degres(w),0,0)):
                a.nappe(lambda u,v:((u-.5)*5.6,(u-.5)*0-1.8*(v-.5),0),1,1,ec,ep=.1) if False else None
                a.plaque([(-3.8,0),(3.8,0),(2.6,6),(0,9.4),(-2.6,6)],1.7,ec,(0,0,19.4),(90,0,90),b=.6)
        a.fil([(0,0,-20),(0,0,-26)],2.4,bz,lisse=0)
    # Fanions.
    for x,y,c,H in ((-60,8,'#e0a23a',34),(62,-6,'#2f9d92',38)):
        a.fil([(x,y,0),(x+1,y,H)],((0,1.4),(1,1.)),bz,lisse=0);a.perle((x+1,y,H+1),1.8,a.or_)
        a.nappe(lambda u,v,x=x,y=y,H=H:(x+1+u*17,y-2.4*sin(u*5),H-1-(1-v)*12*(1-u*.92)-u*5.5*1.-1.4*sin(u*4)),14,6,a.tissu(c,None,.6),ep=.6)


@objet('pen_chimes',az=-24,el=9)
def pen_chimes(a):
    # Carillon des lignées : sept cloches de bronze sur un arbre de famille, duvet au vent.
    bz=a.bois('miel',2);o=a.or_;br=a.bronze;fv=a.metal('cuivre',.32,.7)
    a.plaque([(30*cos(w),20*sin(w)) for w in np.linspace(0,2*pi,40)[:-1]],6,a.pierre('ivoire'),(0,0,3),(0,0,0),b=1.6)
    a.fil([(0,0,4),(-1.4,0,34),(1,0,62),(0,0,88)],((0,5.4),(.4,3.8),(1,3.)),bz,lisse=9)
    for w in (20,140,260):a.fil([(2*cos(radians(w)),2*sin(radians(w)),14),(11*cos(radians(w)),11*sin(radians(w)),8),(21*cos(radians(w)),14*sin(radians(w)),5)],((0,3.4),(1,1.2)),bz,lisse=6)
    # Branches en arcs, une génération par étage.
    a.fil([(-52,0,82),(-44,0,95),(-22,0,101),(0,0,92),(22,0,101),(44,0,95),(52,0,82)],((0,1.2),(.25,2.6),(.5,3.4),(.75,2.6),(1,1.2)),bz,lisse=9)
    a.fil([(-30,0,56),(-24,0,66),(-10,0,69),(0,0,62),(10,0,69),(24,0,66),(30,0,56)],((0,1.2),(.25,2.2),(.5,3.),(.75,2.2),(1,1.2)),bz,lisse=9)
    a.etoile3((0,-4,93),(9,2.6,6,2.6,9,2.6,6,2.6),2.4,o);a.gemme3((0,-6,93),2.3,a.jade)
    fe=a.uni('#7f9f4a',.5,clair='#dbe89a')
    for x,z,d in ((-46,93,(-.5,-.3,.9)),(-33,99,(.4,-.4,.9)),(36,98,(.4,-.3,.9)),(48,89,(.8,-.2,.6)),(-22,67,(-.3,-.4,.9)),(22,67,(.4,-.4,.9)),(-12,97,(-.2,-.3,.9))):a.feuille((x,0,z),d,11,fe)
    def cloche(x,z,r,m,l=8,rot=0):
        with a.groupe((x,0,z),(0,rot,0)):
            a.corde([(0,0,0),(0,0,-l)],.7,a.tissu('#c8432f'),lisse=2)
            a.anneau3(r*.22,r*.22,r*.08,m,(0,0,-l-r*.10),(90,0,0),n=20)
            a.tour([(r*1.04,-r*1.78),(r*1.,-r*1.60),(r*.80,-r*1.25),(r*.68,-r*.8),(r*.58,-r*.42),(r*.34,-r*.24),(.1,-r*.22)],m,(0,0,-l),lisse=5,n=44)
            a.tour([(r*.90,-r*1.76),(r*.7,-r*1.2),(r*.5,-r*.6),(.1,-r*.4)],a.metal('noir',.4),(0,0,-l),lisse=3,n=32)
            a.anneau3(r*1.03,r*1.03,r*.07,o,(0,0,-l-r*1.74),n=44);a.anneau3(r*.71,r*.71,r*.045,o,(0,0,-l-r*.86),n=40)
            a.perle((0,0,-l-r*1.82),r*.24,o,n=16)
    cloche(-51,82,11.5,br,7,3);cloche(-27,99,9.2,fv,9,-3);cloche(27,99,9.2,br,9,2);cloche(51,82,11.5,fv,7,-3)
    cloche(-29,56,8.,fv,5,2);cloche(29,56,8.,br,5,-2);cloche(-10,68,6.,a.or_,6,0);cloche(11,68,6.,a.metal('argent',.24),6,0)
    # Duvet de griffon.
    t=toile_plume('#ffffff','#f2ead6','#d9b46a',5,.06);m=a.peint(t,.6,.2,.6)
    for x,z,w in ((-51,54,-.2),(51,54,.25),(0,54,.05)):
        if x:a.fil([(x,0,58),(x,0,53)],.4,o,lisse=0);a.plume3((x,-1,54),(x+w*22,-3,32),8,m,2.,.14,dents=3,graine=int(abs(x)+w*10),r=.6)


# ================================================================ Recettes : harnachement
def assise(a,mat,L=74,hp=22,ht=17,creux=0.,l1=12.,l2=23.,chute=15.,ep=4.5,nu=36,nv=24,ang=1.25):
    """Siège de selle le long de X (pommeau à gauche) : ensellure entre pommeau et troussequin."""
    def zc(u):return hp*(1-min(1,u/.42))**2.0+ht*max(0,(u-.52)/.48)**2.0+creux
    def larg(u):return float(np.interp(u,(0,.12,.35,.72,.93,1),(l1*.75,l1,l1*1.25,l2,l2*.98,l2*.62)))
    def f(u,v):
        t=(v*2-1)*ang;w=larg(u)
        return ((u-.5)*L+ (2.5 if u>.9 else 0)*(1-(2*v-1)**2),w*sin(t),zc(u)-chute*(1-cos(t))*(1-.25*max(0,u-.6)))
    o=a.nappe(f,nu,nv,mat,ep=ep,lisse=1)
    return f


def quartier(a,mat,x,haut,l1,l2,h,cote,y0,ep=1.8,evase=8.,mat_bord=None,arr=1.):
    """Quartier de selle : panneau arrondi qui épouse le flanc."""
    def f(u,v):
        q=u*2-1;d=(1-v)
        w=(l1+(l2-l1)*d)*.5
        bas=1-.30*abs(q)**(2.6*arr)
        return (x+q*w,cote*(y0+evase*sin(d*1.35)),haut-d*h*bas)
    a.nappe(f,18,18,mat,ep=ep)
    if mat_bord:a.fil([f(0,v) for v in np.linspace(1,0,10)]+[f(u,0) for u in np.linspace(.04,.96,20)]+[f(1,v) for v in np.linspace(0,1,10)],1.1,mat_bord,lisse=2)
    return f


def etrier(a,x,cote,y,z0,h,cuir,met,forme='fer'):
    a.nappe(lambda u,v:(x+(u-.5)*4.6,cote*(y+1.2*sin(v*3)),z0-(1-v)*h),3,12,cuir,ep=1.2)
    a.bloc((x,cote*(y+1.2),z0-h*.45),(7,2.,5),met,.6)
    z=z0-h
    if forme=='fer':
        a.fil([(x-8,cote*y,z-17),(x-8.4,cote*y,z-9),(x-4,cote*y,z-1),(x,cote*y,z+1.4),(x+4,cote*y,z-1),(x+8.4,cote*y,z-9),(x+8,cote*y,z-17)],1.4,met,lisse=6);a.bloc((x,cote*y,z-17),(18.6,8,2.6),met,.9)
    elif forme=='bois':
        a.fil([(x-7,cote*y,z-14),(x-8.4,cote*y,z-7),(x,cote*y,z+1),(x+8.4,cote*y,z-7),(x+7,cote*y,z-14)],2.2,met,lisse=7);a.bloc((x,cote*y,z-14.4),(17,8.4,3.4),met,1.2)
    else:
        a.anneau3(8.4,8.8,1.5,met,(x,cote*y,z-8),(90,0,0),n=40);a.bloc((x,cote*y,z-15.4),(14,8,2.6),met,.9)


def toile_vannerie(w,h,c1,c2,g,nx=14,ny=14,lisere=None):
    """Vannerie : brins qui passent dessus dessous."""
    t=Toile(w,h,c2,g);yy,xx=np.mgrid[0:t.h,0:t.w].astype(np.float32)
    X,Y=xx/t.w*nx,yy/t.h*ny;i,j=np.floor(X).astype(int),np.floor(Y).astype(int);fx,fy=X-i,Y-j
    dessus=(i+j)%2==0
    bomb=np.where(dessus,np.sin(np.clip(fy,.04,.96)*pi)*(.62+.38*np.sin(fx*pi)),np.sin(np.clip(fx,.04,.96)*pi)*(.62+.38*np.sin(fy*pi)))
    strie=.88+.12*np.where(dessus,np.sin(fy*pi*7),np.sin(fx*pi*7))
    a_,b_=np.array(hexa(c1),np.float32),np.array(hexa(c2),np.float32)
    rng=np.random.default_rng(g).random((ny+1,nx+1))[np.clip(j,0,ny),np.clip(i,0,nx)]
    im=(b_*.35+(np.where(dessus[...,None],a_,b_)-b_*.35)*(bomb**.6)[...,None])*(strie*(.82+.34*rng))[...,None]
    t.im=Image.fromarray(np.clip(im,0,255).astype(np.uint8))
    if lisere:t.cadre(3,5,lisere)
    return t


@objet('saddle_woven',az=-30,el=22)
def saddle_woven(a):
    # Selle tressée : vannerie de fibre, natte à rayures, étriers de bois et corde ; rien que du simple.
    v1=a.peint(toile_vannerie(700,560,'#dfb764','#a9762f',3,16,12),.7,.9,.1);co=a.tissu('#e3cf9c','#6b5128',.3)
    t=toile_vannerie(640,560,'#8aa15a','#5d7a43',5,18,14)
    for y,c in ((10,'#d9b45c'),(16,'#a8502c'),(84,'#a8502c'),(90,'#d9b45c')):t.trait([(0,y),(100,y)],4,c)
    # Tapis de dessous.
    def tap(u,v):
        q=(v*2-1)*1.75;return ((u-.5)*88,31*sin(max(-pi/2,min(pi/2,q)))+2*np.sign(q)*max(0,abs(q)-pi/2)*8,-6+17*cos(max(-pi/2,min(pi/2,q)))-30*max(0,abs(q)-pi/2)*2.1)
    a.nappe(tap,16,40,a.peint(t,.85,.6,.4),ep=1.6)
    L=[]
    for s in (0,1):
        for i in range(34):
            p=tap((i+.5)/34,s);L.append([p,(p[0]+a.alea.uniform(-.6,.6),p[1],p[2]-7)])
    a.fils(L,((0,.9),(1,.6)),co)
    f=assise(a,v1,72,17,14,13,12,22,14,5.)
    a.fil([f(u,0) for u in np.linspace(0,1,16)]+[f(1,v) for v in np.linspace(.05,.95,12)]+[f(u,1) for u in np.linspace(1,0,16)]+[f(0,v) for v in np.linspace(.95,.05,8)],2.1,co,True,2)
    # Pommeau en boucle de corde et dosseret tressé.
    a.corde([(-33,-6,30),(-36,-4,40),(-37,0,45),(-36,4,40),(-33,6,30)],2.5,co)
    a.corde([(33,-18,24),(38,-10,31),(39,0,34),(38,10,31),(33,18,24)],2.6,co)
    for s in (-1,1):
        quartier(a,a.peint(toile_vannerie(360,400,'#dfb764','#a9762f',4,9,10),.7,.9,.1),-4,20,30,34,34,s,22,1.6,9,co)
        a.corde([(-6,s*31,2),(-6,s*33,-16)],1.5,co);a.fil([(-13,s*33,-33),(-14.4,s*33,-25),(-6,s*33,-16),(2.4,s*33,-25),(1,s*33,-33)],2.2,a.bois('miel',2),lisse=7);a.bloc((-6,s*33,-33.6),(17,8.4,3.6),a.bois('miel',0),1.2)
        a.corde([(22,s*29,6),(23,s*32,-8),(21,s*31,-24)],1.3,co);a.anneau3(3.4,3.4,1.,a.bois('noyer',2),(21,s*31,-27),(90,0,0),n=20)
    for i in range(5):a.perle((-10+i*0,-31.4,16-i*4.4),1.3,a.uni('#c8432f',.4),n=10)


@objet('saddle_keel',az=-30,el=19)
def saddle_keel(a):
    # Selle de quille : arçon de bordés comme une coque, étrave relevée en volute, cuir brun clouté.
    bx=a.bois('chene',0);bn=a.bois('noyer',0);cu=a.cuir('#8a4524','#e0a56a');o=a.or_
    # Coque sous le siège, bordés à clins.
    n=6
    for s in (-1,1):
        for k in range(n):
            def bord(u,v,k=k,s=s):
                x=(u-.5)*96;e=1-abs(2*u-1)**2.6*.62
                w=radians(18+k*15+v*16)
                rel=11*max(0,(.28-u)/.28)**2+6*max(0,(u-.80)/.2)**2
                return (x,s*(30*sin(w)*e+k*.25),16*cos(w)-8+rel+ (n-k)*.0)
            a.nappe(bord,28,3,bx if k%2 else bn,ep=2.,lisse=0)
        a.fil([((u-.5)*96,s*(30.8*sin(radians(110))*(1-abs(2*u-1)**2.6*.62)),16*cos(radians(108))-8+11*max(0,(.28-u)/.28)**2+6*max(0,(u-.80)/.2)**2) for u in np.linspace(0,1,24)],1.7,o,lisse=2)
    # Quille et étrave.
    a.fil([(48,0,8),(40,0,10),(20,0,12),(-20,0,12),(-42,0,19),(-54,0,34),(-55,0,48),(-47,0,54),(-41,0,48),(-45,0,43)],((0,2.4),(.3,3.4),(.7,4.4),(.9,3.),(1,1.4)),bn,lisse=9)
    a.fil([(-20,-3.6,14),(-42,-3.8,20),(-53.6,-3.8,34),(-54,-3.4,47)],((0,.4),(.5,1.3),(1,.6)),o,lisse=8);a.gemme3((-46.6,-3.4,48.6),2.8,a.jade,serti=o)
    f=assise(a,cu,66,15,17,20,13,23,13,5.5)
    a.fil([f(u,0) for u in np.linspace(.02,1,18)]+[f(1,v) for v in np.linspace(.05,.95,12)]+[f(u,1) for u in np.linspace(1,.02,18)],1.6,a.bronze,lisse=2)
    a.clous([tuple(np.array(f(u,.07))+np.array((0,-2.8,.6))) for u in np.linspace(.12,.94,11)],1.5,o)
    a.fil([tuple(np.array(f(.985,v))+np.array((2,0,1.5))) for v in np.linspace(.08,.92,14)],((0,1.),(.5,2.8),(1,1.)),bx,lisse=2)
    for s in (-1,1):
        quartier(a,cu,2,12,30,34,34,s,31,2.,3.5,a.bronze)
        etrier(a,-1,s,37.4,4,20,cu,a.bronze,'fer')
        a.fil([(26,s*31,-10),(27,s*32,-22),(26,s*31,-32)],((0,1.6),(1,1.6)),cu,lisse=5);a.bloc((26,s*31.6,-33),(7,2.4,6),a.bronze,.7)
    # Plaque de quille gravée d'une houle.
    a.fil([(-9,-39.4,-8),(-5,-40.4,0),(3,-40.6,2),(6,-40.4,-3),(2,-40.4,-5)],((0,.5),(.5,1.5),(1,.5)),o,lisse=7)


@objet('saddle_wind',az=-31,el=19)
def saddle_wind(a):
    # Selle des Grands Courants : cuir de nuit, ailes de plumes de griffon, éclats d'écho et filets d'or.
    cu=a.cuir('#1d4a60','#8fd6da');cl=a.cuir('#e6d8bd','#fffdf0');o=a.or_;op=a.or_pale
    ech=a.cristal_mat('#8ff5e6','#16877f',.75)
    t=fond_toile(700,560,'#e9dcc0',8,(.84,.26));t.cadre(4,4.4,'#dba94c',1);t.cadre(9,1.2,'#dba94c',1);t.vague(16,20,.3,'#2f8f8a',None,0);t.vague(16,80,.3,'#2f8f8a',None,0)
    def tap(u,v):
        q=(v*2-1)*1.72;k=max(-pi/2,min(pi/2,q));return ((u-.5)*84,32*sin(k),-5+17*cos(k)-50*max(0,abs(q)-pi/2))
    a.nappe(tap,16,40,a.peint(t,.7,.5,.5),ep=1.6)
    f=assise(a,cu,72,25,23,14,12,22,14,5.2)
    a.fil([f(u,0) for u in np.linspace(0,1,18)]+[f(1,v) for v in np.linspace(.05,.95,12)]+[f(u,1) for u in np.linspace(1,0,18)]+[f(0,v) for v in np.linspace(.95,.05,8)],1.7,o,True,2)
    # Pommeau en volute de vent.
    a.fil([(-32,0,34),(-37,0,42),(-36,0,53),(-27,0,57),(-21,0,51),(-25,0,45),(-29,0,48)],((0,4.4),(.4,3.8),(.8,2.4),(1,1.)),o,lisse=9)
    a.cristal((-40,0,47),(-.4,-.2,1),3.6,15,ech,6);a.halo((-40,0,54),20,'#62f0dc',.55)
    a.fil([tuple(np.array(f(.985,v))+np.array((2,0,2))) for v in np.linspace(.05,.95,14)],((0,1.),(.5,3.4),(1,1.)),o,lisse=2)
    # Ailes : trois rangs de plumes de chaque côté, balayées vers l'arrière et le haut.
    t1=toile_plume('#f6eeda','#ffffff','#7fd9cc',4,.07);t2=toile_plume('#d9b46a','#fff4dc','#f3e6c8',5,.07)
    m1=a.peint(t1,.5,.2,.6);m2=a.peint(t2,.5,.2,.6)
    for s in (-1,1):
        for i in range(8):
            w=radians(4+i*11.5);l=60-i*4.6
            a.plume3((8-i*1.6,s*(25+i*.35),8+i*1.7),(8-i*1.6+l*cos(w),s*(30+i*1.6+7*sin(w)),8+i*1.7+l*sin(w)),13.5,m1,s*4.,.05,face=(0,s*1.,.12) if s>0 else (0,-1,.12),dents=3,graine=i+3,r=.8)
        for i in range(6):
            w=radians(-4+i*14);l=34-i*2.4
            a.plume3((2-i*.8,s*(28+i*.3),6+i*1.9),(2-i*.8+l*cos(w),s*(33+i*.8),6+i*1.9+l*sin(w)),11,m2,s*3.,.05,face=(0,s,.12),dents=2,graine=i+20,r=.7)
        # Agrafe d'écho au départ de l'aile.
        a.anneau3(6.8,6.8,1.6,o,(-1,s*34,11),(90,0,0),n=36);a.gemme3((-1,-35 if s<0 else 33,11),6.,ech,n=8)
        quartier(a,cu,-10,17,24,28,36,s,25,2.,9,o)
        etrier(a,-12,s,34.6,-6,17,cu,o,'rond')
    a.halo((-1,-36,11),20,'#62f0dc',.6)
    for x,z in ((-15,-6),(-7,-12)):a.gemme3((x,-34.4,z),1.9,ech,serti=o)


def sac(a,x,y,z,l,h,e,mat,rabat,gonfle=1.):
    """Poche souple : corps bombé et rabat."""
    def corps(u,v):
        w=2*pi*u;p,q=cos(w),sin(w);k=(1-.30*v**3)*(1-(1-v)**6*.18)
        sx=np.sign(p)*abs(p)**.62;sy=np.sign(q)*abs(q)**.62
        return (x+l/2*sx*k*(1+.02*sin(v*9+w*3)),y+e/2*sy*k*(1+.28*sin(v*pi)*gonfle),z+(v-.5)*h-2.4*(1-v)**4*0)
    a.nappe(corps,48,16,mat,ep=1.2)
    a.bloc((x,y,z-h/2+.6),(l*.80,e*.76,2.4),mat,1.)
    def r(u,v):
        q=u*2-1;d=1-v
        yy=-e/2*(1.16)*sin(min(1,d*2.4)*pi/2)-1.2-1.3*max(0,d-.4)
        return (x+q*l*.53*(1-.10*d),y+e*.30*(1-min(1,d*2.4))+yy*1.02,z+h/2+2.8*cos(min(1,d*2.4)*pi/2)-max(0,d-.36)*h*.72*(1-.22*abs(q)**3))
    a.nappe(r,18,22,rabat,ep=1.7)
    return r


@objet('bags_fiber',az=-26,el=20)
def bags_fiber(a):
    # Sacoches de fibre : deux poches tressées sur une large sangle, taquets de bois.
    co=a.tissu('#e3cf9c','#6b5128',.3);bo=a.bois('noyer',0)
    for i,x in enumerate((-27,27)):
        v=a.peint(toile_vannerie(900,420,'#d9b264','#a87a34',3+i,28,11),.75,.9,.1);r=toile_vannerie(420,420,'#8aa15a','#64813f',6+i,10,10)
        r.trait([(0,86),(100,86)],7,'#c8602c');r.trait([(0,76),(100,76)],3,'#e6c878')
        f=sac(a,x,0,0,44,46,22,v,a.peint(r,.8,.8,.2),1.)
        a.fil([f(0,v_) for v_ in np.linspace(.62,0,10)]+[f(u,0) for u in np.linspace(.04,.96,16)]+[f(1,v_) for v_ in np.linspace(0,.62,10)],1.2,co,lisse=2)
        p=f(.5,.02)
        a.corde([(x,p[1]-1,p[2]+7),(x-3,p[1]-2.4,p[2]-1),(x,p[1]-2,p[2]-6),(x+3,p[1]-2.4,p[2]-1),(x,p[1]-1,p[2]+7)],1.,co)
        a.fil([(x-6,p[1]-3,p[2]-1),(x+6,p[1]-3,p[2]-1)],((0,1.4),(.5,2.5),(1,1.4)),bo,lisse=0)
        for s in (-1,1):a.gland((x+s*17,-15.4,-13),13,4.6,co,bo,14)
    # Sangle et anse.
    t=toile_vannerie(600,200,'#e3cf9c','#b08a4a',9,30,6)
    t.trait([(0,20),(100,20)],9,'#c8602c');t.trait([(0,80),(100,80)],9,'#c8602c')
    a.nappe(lambda u,v:((u-.5)*86,(v-.5)*17+2,25+13*sin(pi*u)**.8),36,6,a.peint(t,.8,.7,.2),ep=2.2)
    for s in (-1,1):a.corde([(s*41,-6,24),(s*43,-9,19),(s*43,-12,10)],1.2,co)


@objet('bags_caravan',az=-32,el=19)
def bags_caravan(a):
    # Bâts de caravane : croisillons de bois, caisses sanglées, couvertures roulées, marmite et lanterne.
    bz=a.bois('chene',2);bx=a.bois('chene',0);by=a.bois('chene',1);cu=a.cuir('#6b3a20','#d09a62');o=a.or_;co=a.tissu('#e3cf9c','#6b5128',.3);fe=a.metal('fer')
    for x in (-24,24):
        for s in (-1,1):a.bloc((x,s*2,34),(5,5,62),bz,1.1,(s*28,0,0))
        a.perle((x,-14.6,62.6),3.4,a.bronze);a.perle((x,14.6,62.6),3.4,a.bronze)
    a.planche_bois((0,-11,54),(60,3.4,4),'chene');a.planche_bois((0,11,54),(60,3.4,4),'chene')
    # Coussin de bât et caisses de chaque côté.
    for s in (-1,1):
        a.bloc((0,s*13,14),(66,9,34),a.tissu('#8a3b2c','#2a0b08',.6),3.4,(s*18,0,0))
        with a.groupe((0,s*33,18),(0,0,0)):
            for k in range(4):a.planche_bois((0,0,-14+k*9.4),(62,27,9),'miel',1.2)
            for x in (-29,29):
                a.bloc((x,-13.6,0),(6,2.4,38),bz,.8);a.bloc((x,13.6,0),(6,2.4,38),bz,.8);a.bloc((x*1.06,0,0),(2.2,27,5),by,.7);a.bloc((x*1.06,0,-13),(2.2,27,5),by,.7)
            for x in (-13,13):
                a.fil([(x,-15,-19),(x,-15.6,0),(x,-14.8,18.6),(x,0,20.4),(x,14.8,18.6),(x,15.6,0),(x,15,-19)],2.,cu,lisse=4);a.bloc((x,-16.4,5),(7.4,2.2,7),o,.7);a.bloc((x,-17,5),(3.6,1.6,3.4),cu,.3)
            a.plaque([(-6,-5),(6,-5),(6,4),(0,8),(-6,4)],1.6,a.bronze,(0,-14.8,1),b=.5);a.etoile3((0,-15.8,1),(4,1.2,2.8,1.2,4,1.2,2.8,1.2),1.1,o)
    # Rouleaux de couverture.
    for y,z,r,c1,c2 in ((-9,68,9.4,'#1f6a6b','#e9be66'),(9.6,68,9.,'#a8432c','#ecd9ab'),(0,81.4,8.4,'#c79a4c','#7a2a18')):
        t=fond_toile(700,360,c1,4)
        for x in (10,16,50,84,90):t.trait([(x,0),(x,100)],3.4 if x in(16,50,84) else 1.8,c2)
        a.tour([(.1,-33),(r-1.6,-33),(r,-31.4),(r*1.02,0),(r,31.4),(r-1.6,33),(.1,33)],a.peint(t,.85,.5,.5),(0,y,z),(0,90,0),n=36)
        for s in (-1,1):a.fil([(s*33.2,y+(.9+w*.38*r/9)*cos(w),z+(.9+w*.38*r/9)*sin(w)) for w in np.linspace(0,2*pi*3.1,60)],.7,a.tissu(c2),lisse=0)
    for x in (-17,17):a.corde([(x,-20,60),(x,-19,72),(x,-9,86),(x,0,91),(x,9,86),(x,19,72),(x,20,60)],1.5,co)
    # Marmite, lanterne, corde lovée.
    a.tour([(.1,0),(6,1),(9,6),(9,12),(8,13),(9.4,14)],fe,(-41,-31,1),lisse=3,n=32);a.fil([(-49.6,-31,14),(-46,-31,26),(-41,-31,28),(-36,-31,26),(-32.4,-31,14)],.9,fe,lisse=6);a.fil([(-41,-31,28),(-37,-29,38)],1.1,cu,lisse=0)
    a.corde([(20+8.4*cos(w),-50.4-.10*w,15+9.6*sin(w)) for w in np.linspace(0,2*pi*2.6,50)],1.5,co,lisse=1)
    a.tour([(.1,6),(2.4,5),(6,0),(5,-.8)],o,(41,-40,34),n=6,angle=20);a.tour([(4.8,0),(5.2,-6),(4.4,-12),(.1,-12)],a.verre_lampe((36,-47,27),9,'#fffbe0','#ffcf6a','#d97a1c',2.),(41,-40,34),n=6,angle=20);a.tour([(5.6,0),(4,-2),(.1,-2.4)],o,(41,-40,22),n=6,angle=20)
    a.fil([(41,-40,40),(38,-38,47),(30,-30,50)],1.,cu,lisse=5);a.halo((38,-46,28),22,'#ffb84e',.55)


@objet('bags_archive',az=-31,el=19)
def bags_archive(a):
    # Coffres de l'Archiviste : deux coffrets de laque à tiroirs, arche dorée, rouleaux et sceau d'écho.
    la=a.uni('#152a4a',.2,vernis=1.,clair='#8fb4e6',grain=.03,eg=.05);o=a.or_;op=a.or_pale;cu=a.cuir('#5b2a1c','#d09a62')
    ech=a.cristal_mat('#8ff5e6','#16877f',.8)
    for i,x in enumerate((-31,31)):
        a.bloc((x,0,20),(48,34,42),la,2.2);a.bloc((x,0,-1.6),(50,36,4),o,1.3)
        # Couvercle en berceau.
        a.nappe(lambda u,v,x=x:(x+(v-.5)*49,-17.6*cos(pi*u),41+13*sin(pi*u)),24,4,la,ep=2.,lisse=1)
        for s in (-1,1):a.plaque([(17.4*cos(pi*k/14),13*sin(pi*k/14)) for k in range(15)],2.,la,(x+s*23.6,0,41),(90,0,90),b=.5);a.fil([(x+s*24,-17.8*cos(pi*k/14),41+13.4*sin(pi*k/14)) for k in range(15)],1.5,o,lisse=2)
        a.fil([(x-24,-17.8,41),(x+24,-17.8,41)],1.3,o,lisse=0)
        for sx in (-1,1):
            for z in (3,37):a.bloc((x+sx*21.6,-14.8,z),(7,7,8),o,1.2)
        # Tiroirs et étiquettes.
        for k in range(3):
            z=9.4+k*11.2
            a.bloc((x,-17.6,z),(36,2.2,9.4),a.uni('#1f3d68',.2,vernis=1.,clair='#a9ccf2',grain=.03,eg=.05),.8);a.fil([(x-17,-18.9,z-4),(x+17,-18.9,z-4),(x+17,-18.9,z+4),(x-17,-18.9,z+4)],.5,o,True,0)
            a.bloc((x-7.4,-19.2,z),(12,1.,5),a.uni('#ecd9ab',.7),.3);a.fil([(x-12+j*1.4,-19.9,z+.4*sin(j*2.2)) for j in range(8)],.35,a.uni('#4b2c18',.8),lisse=0)
            a.anneau3(2.4,2.4,.7,o,(x+8,-20.2,z-.8),(78,0,0),n=22);a.perle((x+8,-19.4,z+1.6),1.2,o,n=12)
        # Rouleaux portés sur le couvercle.
        for j,(dy,dz) in enumerate(((-6.4,59),(6,59.6),(0,68.4))):
            a.fil([(x-22,dy,dz),(x+22,dy,dz)],5.,a.uni(('#ecd9ab','#dfc48f','#f3e4bf')[j],.75,grain=.2),lisse=0)
            for s in (-1,1):a.perle((x+s*23.4,dy,dz),2.6,o,n=14);a.fil([(x+s*22.2,dy+(1+.32*w)*cos(w),dz+(1+.32*w)*sin(w)) for w in np.linspace(0,2*pi*2,34)],.4,a.uni('#8d6a40',.8),lisse=0)
            a.anneau3(5.3,5.3,.9,a.tissu(('#b52a2c','#2f9d92','#b52a2c')[(i+j)%3]),(x-7+j*7,dy,dz),(0,90,0),n=28)
        for dx in (-16,16):a.fil([(x+dx,-17.6,46),(x+dx,-13,62),(x+dx,0,74.6),(x+dx,13,62),(x+dx,17.6,46)],1.4,cu,lisse=7)
    # Arche et sceau d'écho.
    a.fil([(-16,0,44),(-11,0,62),(0,0,70),(11,0,62),(16,0,44)],3.4,o,lisse=8);a.fil([(-9,0,36),(-7,0,50),(0,0,56),(7,0,50),(9,0,36)],2.,a.bronze,lisse=8)
    a.bloc((0,0,28),(16,14,30),cu,2.6);a.anneau3(9.4,9.4,1.9,o,(0,-8.6,31),(90,0,0),n=48);a.gemme3((0,-9.2,31),8.6,ech,n=8)
    a.cristal((0,0,69),(0,-.1,1),4.6,17,ech,6);a.cristal((-4.6,0,68),(-.5,-.1,1),2.8,10,ech,6);a.cristal((4.6,0,68),(.5,-.1,1),2.8,10,ech,6)
    a.halo((0,-10,31),26,'#62f0dc',.62);a.halo((0,-2,78),24,'#62f0dc',.6)


@objet('charm_calm',az=-20,el=11)
def charm_calm(a):
    # Grelot apaisant : une seule grosse bille de bronze fendue, lien tressé et brin de lavande.
    br=a.metal('cuivre',.30,.22);o=a.or_;co=a.tissu('#8a9fd0','#1c2748',.6);R=31
    def onde(w,t):return 1
    # Sphère en deux coques avec fente en croix.
    def f(u,v):
        th=pi*(.02+.96*v);w=2*pi*u-pi/2-pi
        return (R*sin(th)*cos(w),R*sin(th)*sin(w),-R*cos(th)*1.0)
    def garde(u,v):
        w=(2*pi*u-1.5*pi);x,y,z=f(u,v)
        if z>-5:return True
        a1=abs(y*cos(.5)+x*sin(.5));return not (a1<2.6 or math.hypot(x,y)<0)
    a.nappe(f,160,110,br,ep=2.2,masque=garde,lisse=0)
    for s in (-1,1):
        w=.5+(0 if s>0 else pi)
        d=Vector((cos(-.5) if s>0 else -cos(-.5),sin(-.5) if s>0 else -sin(-.5),0))
        a.perle(tuple(d*(R-.4)+Vector((0,0,-4))),4.6,a.uni('#120a08',.9),n=18);t=a.anneau3(4.8,4.8,1.2,o,(0,0,0),n=28)
        t.matrix_basis=Matrix.Translation(d*(R+.8)+Vector((0,0,-4)))@d.to_track_quat('Z','Y').to_matrix().to_4x4()
    a.perle((0,0,-12),12,a.uni('#1a0f0a',.9));a.perle((2,-15,-20),6.5,o)
    a.anneau3(R+.6,R+.6,1.9,o,(0,0,3),n=88);a.anneau3(R*.985,R*.985,.8,a.or_pale,(0,0,8.4),n=88)
    # Volutes de souffle.
    for k in range(4):
        w=k*pi/2-pi/2-.28
        def sph(da,z):
            r=math.sqrt(max(0,(R+1.2)**2-z*z));return (r*cos(w+da),r*sin(w+da),z)
        a.fil([sph(d,z) for d,z in ((-.42,13),(-.12,19),(.20,19.5),(.34,15.4),(.16,12.8),(.05,15.4))],((0,.5),(.5,1.5),(1,.6)),a.or_pale,lisse=7)
    # Bélière et tresse.
    a.tour([(9,0),(8,3),(4.6,5),(4,7),(.1,7)],o,(0,0,R-2),lisse=3,n=36);a.anneau3(6,6,1.7,o,(0,0,R+9),(90,0,14),n=36)
    a.corde([(0,0,R+7),(-11,-2,R+22),(-12,0,R+40),(0,2,R+49),(12,0,R+40),(11,-2,R+22),(0,0,R+7)],2.7,co)
    a.perle((0,0,R+16),4.6,a.bois('miel',2));a.anneau3(4.3,4.3,1.,o,(0,0,R+16),n=28)
    for s in (-1,1):a.gland((s*7.4,-4,R+13),27,7,co,o,20)
    li=a.uni('#a98ae0',.55,clair='#e6dcff');ve=a.uni('#6f9a5a',.6)
    for dx,x0 in ((.35,3),(.10,0)):
        p0=Vector((x0,-5,R+14));d=Vector((dx*1.6+.35,-.2,.9)).normalized();a.fil([tuple(p0),tuple(p0+d*34)],.7,ve,lisse=0)
        for i in range(11):
            c=p0+d*(16+i*2.);w=i*2.4;a.perle(tuple(c+Vector((cos(w)*1.7,sin(w)*1.7,0))),1.9,li,(1,1,1.3),n=10)


@objet('charm_storm',az=-24,el=12)
def charm_storm(a):
    # Paratonnerre de bride : flèche de bronze torsadée, bobine de cuivre, graine isolante, étincelles.
    br=a.bronze;o=a.or_;cu=a.metal('cuivre',.22);cr=a.cuir('#5b2f1c','#d09a62')
    # Patte de cuir et boucle.
    a.nappe(lambda u,v:((u-.5)*70,-1.5*sin(u*pi),-30+(v-.5)*(17-5*abs(2*u-1)**3)),30,6,cr,ep=3.4)
    for s in (-1,1):
        a.fil([(-33,-2.6,-30+s*5.6),(-16,-3.8,-30+s*7),(16,-3.8,-30+s*7),(33,-2.6,-30+s*5.6)],.5,a.tissu('#ecd9ab'),lisse=5)
        a.anneau3(7.4,10,1.9,br,(s*39.5,0,-30),(90,0,0),n=36);a.perle((s*26,-3.6,-30),2.1,o)
    a.tour([(.1,0),(13,0),(14,1.6),(12,3.6),(10,5),(10,7)],o,(0,-1,-30),(90,0,0),lisse=2,n=40)
    a.bloc((0,-5,-23),(14,8,16),br,1.8)
    # Mât.
    a.fil([(0,-5,-16),(0,-5,36)],2.6,br,lisse=0)
    a.tour([(8,0),(9,2),(6,4),(8,6),(9,8),(6,10)],a.terre('#e9e2cc','#a99f80'),(0,-5,-16),lisse=2,n=36)
    a.fil([(6.4*cos(w),-5+6.4*sin(w),-4+w*.66) for w in np.linspace(0,2*pi*5.2,120)],1.35,cu,lisse=0)
    a.tour([(8,0),(9,1.4),(7,3)],o,(0,-5,18.4),n=36)
    # Graine isolante d'ambre.
    a.tour([(.1,0),(6,2.4),(9.6,8),(9,14),(5,20),(.1,23)],a.verre_lampe((-3,-14,34),15,'#fff6c8','#ffb63a','#c4600f',1.5),(0,-5,21),lisse=5,n=36)
    for k in range(5):
        w=2*pi*k/5-pi/2+.3;a.fil([(4*cos(w),-5+4*sin(w),21),(10*cos(w),-5+10*sin(w),29),(9.6*cos(w),-5+9.6*sin(w),35),(3*cos(w),-5+3*sin(w),44)],((0,.8),(.5,1.2),(1,.6)),o,lisse=6)
    # Fer de lance ciselé en éclair.
    a.tour([(3,0),(5,1.4),(3.4,3.4)],o,(0,-5,43),n=28)
    a.plaque([(-2.2,0),(2.2,0),(7.4,9),(3.2,10.4),(6.6,20),(0,43),(-6.6,20),(-3.2,10.4),(-7.4,9)],3.6,a.or_pale,(0,-5,45),b=1.2,pas=1.)
    a.fil([(0,-7.2,49),(0,-7.4,80)],((0,1.1),(1,.3)),br,lisse=0)
    for s in (-1,1):
        a.fil([(s*3,-5,45),(s*13,-5,49),(s*17,-5,58),(s*12,-5,63),(s*9,-5,58)],((0,1.8),(.5,1.5),(1,.6)),br,lisse=8)
    # Arcs électriques.
    ec=a.lumiere('#bfeaff',4.2);al=random.Random(11)
    def arc(p,q,am,n=7,r=.75):
        P=[]
        for i in range(n+1):
            t=i/n;c=Vector(p).lerp(Vector(q),t)
            if 0<i<n:c+=Vector((al.uniform(-am,am),al.uniform(-am,am)*.4,al.uniform(-am,am)))
            P.append(tuple(c))
        a.fil(P,((0,r),(1,r*.35)),ec,lisse=0);return P
    P=arc((0,-6,86),(25,-8,56),4.4);arc(P[3],(33,-9,72),3.,4,.5);P=arc((0,-6,86),(-24,-8,60),4.2);arc(P[4],(-33,-8,48),3.,4,.5)
    arc((25,-8,56),(20,-8,32),3.4,5,.6);arc((-24,-8,60),(-21,-8,36),3.4,5,.6)
    a.halo((0,-7,84),32,'#7fd0ff',.7);a.halo((25,-8,55),20,'#7fd0ff',.45);a.halo((-24,-8,58),20,'#7fd0ff',.45);a.halo((0,-14,33),20,'#ffb63a',.35)


@objet('charm_lineage',az=-14,el=9)
def charm_lineage(a):
    # Médaillon des lignées : arbre d'or sur émail nuit, douze fruits de couleur, pierre d'écho au cœur.
    o=a.or_;op=a.or_pale;R=39
    ech=a.cristal_mat('#8ff5e6','#16877f',.8)
    t=fond_toile(640,640,'#173a6b',5,(.55,.95))
    for i in range(24):
        w=2*pi*i/24;t.trait([(50+16*cos(w),50+16*sin(w)),(50+47*cos(w),50+47*sin(w))],.5,'#6f9fd8')
    a.tour([(.1,0),(R-2,0),(R-2,5),(.1,5)],o,(0,3,0),(90,0,0),n=88)
    a.plaque([((R-4)*cos(w),(R-4)*sin(w)) for w in np.linspace(0,2*pi,90)[:-1]],1.6,a.peint(t,.2,.3,0,vernis=1.),(0,-2.4,0),b=.4)
    a.anneau3(R-1.6,R-1.6,3.,o,(0,-1,0),(90,0,0),n=110);a.anneau3(R-5.4,R-5.4,.9,op,(0,-3.4,0),(90,0,0),n=100)
    for i in range(36):
        w=2*pi*i/36;a.perle(((R-1.6)*cos(w),-4.,(R-1.6)*sin(w)),1.25,op,n=10)
    # Arbre : racines et branches symétriques.
    y=-4.2
    a.fil([(0,y,-18),(.6,y,-8),(0,y,4)],((0,3.6),(.5,2.7),(1,2.5)),o,lisse=6)
    F=[]
    for s in (-1,1):
        for q,r in (([(0,y,-15),(s*7,y,-20),(s*16,y,-21),(s*23,y,-17)],2.),([(0,y,-17),(s*4,y,-24),(s*11,y,-28)],1.6),
                    ([(0,y,-2),(s*8,y,2),(s*18,y,0),(s*26,y,5)],1.9),([(0,y,3),(s*7,y,11),(s*16,y,12),(s*23,y,18)],1.8),([(0,y,4),(s*3,y,14),(s*8,y,21),(s*12,y,28)],1.7),
                    ([(s*14,y,1),(s*20,y,-5),(s*28,y,-6)],1.2),([(s*12,y,11.6),(s*15,y,6.6),(s*19,y,7.)],1.)):
            a.fil(q,((0,r),(.6,r*.7),(1,r*.35)),o,lisse=8)
        F+=[(s*26,5),(s*23,18),(s*12,28),(s*28,-6),(s*19,7.4)]
    F+=[(0,29),(0,-29.5)]
    a.fil([(0,y,4),(0,y,18),(0,y,28)],((0,1.8),(1,.5)),o,lisse=4)
    C=['#e8503a','#f0b63c','#58b368','#4aa9d8','#a77be0','#f08aa6']
    for i,(x,z) in enumerate(F):
        a.perle((x,y-.8,z),3.1,a.uni(C[i%6],.12,vernis=1.,grain=.02,sss=.15),n=22);a.anneau3(3.3,3.3,.65,op,(x,y-.2,z),(90,0,0),n=26)
    a.gemme3((0,y-2.2,-3),8.,ech,n=8,serti=op);a.halo((0,-8,-3),26,'#62f0dc',.6)
    # Couronne, bélière et cordon.
    a.etoile3((0,-.6,R+4),(12,4,8,4,12,4,8,4),3.4,op);a.gemme3((0,-3.6,R+4),3.2,a.jade)
    a.anneau3(5.4,5.4,1.7,o,(0,0,R+17),(0,90,0),n=36)
    for s in (-1,1):
        a.chaine([(s*1.6,0,R+20),(s*10,1,R+31),(s*24,3,R+37),(s*37,6,R+31)],6.4,op)
        a.fil([(s*(R-3),-1,-14),(s*(R+4),-1,-21),(s*(R+1),-1,-30),(s*(R-6),-1,-28)],((0,2.),(.5,1.8),(1,.7)),o,lisse=7)
    a.gland((0,-1,-R-1),25,9,a.soie_jade,op)


@objet('middle_pawn',az=-24,el=17)
def middle_pawn(a):
    # Le pion gris de la Halte du Sel : ni à l'une ni à l'autre des deux villes. Pierre de sel polie, posée à cheval sur deux cases.
    sel=a.pierre('sel',0.,.2);o=a.or_;ar=a.metal('fer',.3)
    # Plateau brisé net : une case de nacre, une case de jade nuit, liserées de laiton.
    t=fond_toile(900,600,'#e9ddc3',5,(.80,.34))
    t.aplat([(50,0),(100,0),(100,100),(50,100)],'#17484b')
    t.trait([(50,0),(50,100)],1.6,'#d9ab52',1)
    for x0,c in ((4,'#b98f4a'),(54,'#d9ab52')):t.trait([(x0,7),(x0+42,7),(x0+42,93),(x0,93),(x0,7)],.9,c,1)
    a.bloc((0,0,-5.4),(96,62,9),a.bois('noyer',0),b=1.6);a.bloc((0,0,-.9),(93,59,2.4),a.peint(t,.34,.4,.4,vernis=.6),b=.7)
    for s in (-1,1):a.fil([(s*47,-29.6,-1.2),(s*47,29.6,-1.2)],.9,o,lisse=0)
    for s in (-1,1):a.fil([(-47,s*30,-1.2),(47,s*30,-1.2)],.9,o,lisse=0)
    # Le pion, tourné en trois gorges.
    p=[(.1,.3),(23,.3),(24.6,2.4),(24.4,6),(21.6,9),(20.6,11),(21.4,13),(19,16.4),(14.4,22),(11,31),(9.4,41),(9.2,47),(10.6,50),(15.2,52),(16,54.4),(14.6,56.8),(10.4,58.4),(9.6,60)]
    a.tour(p,sel,lisse=4,n=84)
    a.perle((0,0,71),14.2,sel,n=48)
    a.anneau3(21.2,21.2,.95,ar,(0,0,11.2),n=64);a.anneau3(10.2,10.2,1.,o,(0,0,59),n=48)
    # Grains de sel restés dans la gorge et sur le plateau : la Halte en laisse partout.
    q=a.cristal_mat('#f4f2ec','#b9b6ad',.10,.16)
    for i in range(16):
        w=a.alea.uniform(-2.9,.5);r=a.alea.uniform(27,40);x,y=r*cos(w),r*sin(w)*.74
        a.cristal((x,y,.2),(a.alea.uniform(-.5,.5),a.alea.uniform(-.5,.5),1),a.alea.uniform(.9,2.1),a.alea.uniform(1.8,4.4),q,n=4)
    for w,k in ((-2.2,3.4),(-1.9,2.4),(-1.55,3.),(-1.2,2.)):a.cristal((22.6*cos(w),22.6*sin(w),7),(cos(w)*.7,sin(w)*.7,1),k*.55,k*1.5,q,n=4)


# ================================================================ Commande
ORDRE=('rib_chest seed_lamp trophy_plinth table_coral astral_chair salt_bookcase sun_rug tide_harp hearth_oven craft_bench '
 'pearl_lustre pearl_standard quay_lantern captain_cup cut_page wind_bell linked_chart banner_oath banner_abyss banner_unbound '
 'banner_blank name_lantern blue_helmet oath_key abyss_shell free_rivet witness_quill lauze_ribbon pearl_case oath_copy '
 'parrot_perch split_seal debt_ledger ground_brick erased_line pinned_map turn_file halmyre_umbrella bridge_page watch_lamp '
 'play_script council_card seven_keys abyss_primer last_link last_quill names_key returned_book soup_notebook own_lantern storm_rope '
 'middle_pawn spare_cup blank_timetable queue_ticket painted_cat door_plate '
 'lineage_pollen pen_trough pen_shelter pen_course pen_chimes '
 'saddle_woven saddle_keel saddle_wind bags_fiber bags_caravan bags_archive charm_calm charm_storm charm_lineage '
 'meuble_table meuble_siege meuble_bahut meuble_livres meuble_tapis meuble_trophee meuble_iris meuble_bougie meuble_repas '
 'meuble_harpe meuble_atlas meuble_banniere meuble_lustre').split()


def verifier(sortie,attendus):
    """Présence, taille 256 × 256, transparence et remplissage de chaque icône."""
    fautes=[]
    for n in attendus:
        f=Path(sortie)/(n+'.png')
        if not f.exists():fautes.append(n+' : absente');continue
        im=Image.open(f)
        if im.size!=(256,256) or im.mode!='RGBA':fautes.append('%s : %s %s'%(n,im.size,im.mode));continue
        a=np.asarray(im)
        plein=(a[...,3]>128)
        ys,xs=np.where(plein)
        if plein.mean()<.03:fautes.append(n+' : presque vide');continue
        if max(np.ptp(xs),np.ptp(ys))<190:fautes.append('%s : objet trop petit (%d px)'%(n,max(np.ptp(xs),np.ptp(ys))))
        if max(a[0,:,3].max(),a[-1,:,3].max(),a[:,0,3].max(),a[:,-1,3].max())>24:fautes.append(n+' : touche le bord')
        if a[...,:3][plein].std()<12:fautes.append(n+' : trop uniforme')
    return fautes


def principal():
    q=argparse.ArgumentParser()
    q.add_argument('--kit',default='')
    q.add_argument('--essais',required=True,help='dossier de travail (EXR, planches)')
    q.add_argument('--sortie',default='',help='dossier des PNG ; par défaut celui des essais')
    q.add_argument('--seules',default='')
    q.add_argument('--cote',type=int,default=640)
    q.add_argument('--qualite',type=int,default=96)
    q.add_argument('--fils',type=int,default=2)
    q.add_argument('--brouillon',action='store_true')
    q.add_argument('--etalonner',action='store_true',help="refait l'étalonnage sans rendre")
    q.add_argument('--reprendre',action='store_true',help='saute les icônes déjà présentes')
    q.add_argument('--planche',default='')
    q.add_argument('--colonnes',type=int,default=10)
    q.add_argument('--verifier',action='store_true')
    o=q.parse_args()
    noms=[n for n in o.seules.split(',') if n] or [n for n in ORDRE if n in RECETTES]
    sortie=Path(o.sortie or o.essais);sortie.mkdir(parents=True,exist_ok=True)
    rate=[]
    if o.brouillon:o.cote,o.qualite=300,20
    if not (o.verifier or (o.planche and o.qualite==0)):
        for n in noms:
            if o.reprendre and (sortie/(n+'.png')).exists():continue
            t=time.time()
            try:im=finir_icone(n,o.essais) if o.etalonner else fabriquer(n,o.essais,o.cote,o.qualite,o.fils)
            except Exception as e:
                import traceback
                rate.append(n);print('ÉCHEC',n,repr(e),traceback.format_exc()[-420:],flush=True)
                continue
            im.save(sortie/(n+'.png'),optimize=True)
            print('%-18s %.1f s'%(n,time.time()-t),flush=True)
    if o.planche:planche_contact(noms,sortie,o.planche,colonnes=o.colonnes)
    if o.verifier:
        f=verifier(sortie,ORDRE)
        print(len(ORDRE),'icônes attendues,',len(f),'défaut(s)')
        for x in f:print('  ',x)
        sys.exit(bool(f))
    if rate:sys.exit('Icônes en échec : '+', '.join(rate))


if __name__=='__main__':principal()
