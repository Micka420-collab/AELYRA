# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • icônes d'objets, lot 1 : armes, armures, reliques et outils (65 pièces).

Un petit atelier paramétrique (lames, plaques sculptées, tours, balayages, étoffes, bottes,
plumes, masques, chaînes…) puis une recette par objet. Chaque recette modèle l'objet en 3D,
Blender (module bpy, Cycles) le rend, et une finition numpy pose le contre-jour froid,
le contour, l'ombre des plis et le halo des matières lumineuses.

    python icones_armes.py --kit DOSSIER_SOURCES_DU_KIT --sortie DOSSIER [--essais DOSSIER]
                           [--seules iron_suture,tide_axe] [--pixels 512] [--qualite 96] [--refaire]
    python icones_armes.py --sortie DOSSIER --planche FICHIER      (planche contact)
    python icones_armes.py --sortie DOSSIER --verifier             (contrôle des 65 fichiers)

Le kit (`orfevre.py`, `composer.py`, `traces.py`) est cherché dans --kit ou dans la variable
AELYRA_KIT ; ses matières or, bronze, jade, nacre et soie sont réutilisées telles quelles.
Dépendances de fabrication seulement, jamais dans le jeu : bpy 5.x, numpy, Pillow.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import json
import math
import os
import random
import struct
import sys
import time
from pathlib import Path

import numpy as np

COTE=256          # taille livrée
REMPLISSAGE=.86   # part du carré occupée par l'objet
RACINE=Path(__file__).resolve().parents[3]
CATEGORIES=('weapon','armor','relic','tool')


def _kit():
    q=argparse.ArgumentParser(add_help=False)
    q.add_argument('--kit',default=os.environ.get('AELYRA_KIT',''))
    d=q.parse_known_args()[0].kit
    if d:sys.path.insert(0,str(Path(d)))


_kit()


def attendus():
    """Identifiants du lot, dans l'ordre du catalogue."""
    d=json.loads((RACINE/'design/data/items.json').read_text(encoding='utf-8'))
    return [(r['id'],r['name'],r['rarity'],r['category']) for r in d['records'] if r['category'] in CATEGORIES]


# ───────────────────────────── géométrie sans Blender ─────────────────────────────

def lin(h):
    """Couleur #RRGGBB vers linéaire."""
    h=h.lstrip('#')
    v=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in v)


def lisse(points,n=12,ferme=False):
    """Catmull-Rom centripète : une ligne souple qui passe par tous les points (2D ou 3D)."""
    p=np.asarray(points,float)
    if ferme:p=np.vstack([p[-1],p,p[0],p[1]])
    else:p=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]])
    sortie=[]
    for i in range(1,len(p)-2):
        a,b,c,d=p[i-1:i+3]
        t0=0.;t1=t0+max(1e-6,np.linalg.norm(b-a)**.5);t2=t1+max(1e-6,np.linalg.norm(c-b)**.5);t3=t2+max(1e-6,np.linalg.norm(d-c)**.5)
        for k in range(n):
            t=t1+(t2-t1)*k/n
            A1=(t1-t)/(t1-t0)*a+(t-t0)/(t1-t0)*b
            A2=(t2-t)/(t2-t1)*b+(t-t1)/(t2-t1)*c
            A3=(t3-t)/(t3-t2)*c+(t-t2)/(t3-t2)*d
            B1=(t2-t)/(t2-t0)*A1+(t-t0)/(t2-t0)*A2
            B2=(t3-t)/(t3-t1)*A2+(t-t1)/(t3-t1)*A3
            sortie.append((t2-t)/(t2-t1)*B1+(t-t1)/(t2-t1)*B2)
    if not ferme:sortie.append(p[-2])
    return np.array(sortie)


def etaler(points,n):
    """n points régulièrement espacés le long d'une ligne."""
    p=np.asarray(points,float)
    s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))])
    t=np.linspace(0,s[-1],n)
    return np.stack([np.interp(t,s,p[:,k]) for k in range(p.shape[1])],1)


def trois(points,z=0.):
    p=np.asarray(points,float)
    return p if p.shape[1]==3 else np.column_stack([p,np.full(len(p),z)])


def suivre(cles,n):
    """Profil ((t,v),…) ou nombre, échantillonné en douceur sur n stations."""
    if callable(cles):return np.array([cles(t) for t in np.linspace(0,1,n)])
    if np.isscalar(cles):return np.full(n,float(cles))
    cles=np.asarray(cles,float)
    if cles.ndim==1:return np.interp(np.linspace(0,1,n),np.linspace(0,1,len(cles)),cles)
    t=np.linspace(0,1,n)
    i=np.clip(np.searchsorted(cles[:,0],t,side='right')-1,0,len(cles)-2)
    a,b=cles[i],cles[i+1]
    q=np.clip((t-a[:,0])/np.maximum(1e-9,b[:,0]-a[:,0]),0,1)
    q=q*q*(3-2*q)
    return a[:,1]+(b[:,1]-a[:,1])*q


def distance(px,py,lignes):
    """Distance de points à un ensemble de lignes brisées."""
    P=np.stack([np.ravel(px),np.ravel(py)],1)
    d2=np.full(len(P),1e18)
    for l in lignes:
        l=np.asarray(l,float)[:,:2]
        a,b=l[:-1],l[1:]
        ab=b-a
        k=np.maximum((ab**2).sum(1),1e-12)
        for i in range(0,len(P),4000):
            q=P[i:i+4000,None]-a[None]
            t=np.clip((q*ab).sum(2)/k,0,1)[...,None]
            d2[i:i+4000]=np.minimum(d2[i:i+4000],((q-t*ab)**2).sum(2).min(1))
    return np.sqrt(d2).reshape(np.shape(px))


def dans(px,py,poly):
    p=np.asarray(poly,float)[:,:2]
    a,b=p,np.roll(p,-1,0)
    x,y=np.ravel(px),np.ravel(py)
    c=np.zeros(len(x),bool)
    for (x0,y0),(x1,y1) in zip(a,b):
        if y0==y1:continue
        m=((y0>y)!=(y1>y))&(x<(x1-x0)*(y-y0)/(y1-y0)+x0)
        c^=m
    return c.reshape(np.shape(px))


def miroirx(p):
    p=np.array(p,float);p[:,0]*=-1
    return p


def symetrique(droite):
    """Contour fermé à partir de son côté droit, donné de haut en bas."""
    d=np.asarray(droite,float)
    g=miroirx(d)[::-1]
    return np.vstack([d,g])


def ovale(rx,ry=None,n=64,cx=0.,cy=0.,a0=0.,a1=360.):
    ry=rx if ry is None else ry
    t=np.radians(np.linspace(a0,a1,n,endpoint=abs(a1-a0)<359.9))
    return np.stack([cx+rx*np.cos(t),cy+ry*np.sin(t)],1)


def volute(cx,cy,r0,r1,depart,tours,n=60):
    t=np.linspace(0,1,n)
    r=r0*(r1/r0)**t
    a=np.radians(depart+360*tours*t)
    return np.stack([cx+r*np.cos(a),cy+r*np.sin(a)],1)


def pseudo(x,y,z=0.,graine=0):
    """Bruit lisse bon marché (somme de sinus incommensurables), entre -1 et 1 environ."""
    r=np.random.default_rng(graine)
    s=0.
    for k in range(7):
        d=r.normal(size=3);d/=np.linalg.norm(d)
        f=1.6**(k*.6)
        s=s+np.sin((x*d[0]+y*d[1]+z*d[2])*f+r.uniform(0,6.28)+1.3*np.sin((x*d[1]-y*d[0])*f*.7+k))/f**.8
    return s/2.6


# ───────────────────────────────── atelier Blender ─────────────────────────────────

import bpy
from mathutils import Euler,Matrix,Vector
from mathutils.geometry import delaunay_2d_cdt
from orfevre import Atelier,matiere,preparer
from composer import dilater,flou,poser


def T(x=0.,y=0.,z=0.):return Matrix.Translation((x,y,z))
def Rx(a):return Matrix.Rotation(math.radians(a),4,'X')
def Ry(a):return Matrix.Rotation(math.radians(a),4,'Y')
def Rz(a):return Matrix.Rotation(math.radians(a),4,'Z')
def Ech(x,y=None,z=None):return Matrix.Diagonal((x,x if y is None else y,x if z is None else z,1.))


class Noeuds:
    """Écriture courte des matières : chaque méthode rend une prise de sortie."""
    def __init__(self,m,p):
        self.m,self.p=m,p
        self.n,self.l=m.node_tree.nodes,m.node_tree.links

    def _brancher(self,prise,v):
        if isinstance(v,bpy.types.NodeSocket):self.l.new(v,prise)
        elif v is not None:
            if hasattr(prise.default_value,'__len__') and not np.isscalar(v) and len(prise.default_value)==4 and len(v)==3:v=(*v,1.)
            prise.default_value=v

    def noeud(self,genre,entrees=None,**attributs):
        x=self.n.new(genre)
        for k,v in attributs.items():setattr(x,k,v)
        for k,v in (entrees or {}).items():self._brancher(x.inputs[k],v)
        return x

    def coord(self,etire=None,tourne=(0,0,0)):
        c=self.noeud('ShaderNodeTexCoord').outputs['Object']
        if etire is None:return c
        return self.noeud('ShaderNodeMapping',{'Vector':c,'Scale':etire,'Rotation':tuple(math.radians(a) for a in tourne)}).outputs[0]

    def bruit(self,v,echelle,detail=4.,rugosite=.55,tord=0.):
        return self.noeud('ShaderNodeTexNoise',{'Vector':v,'Scale':echelle,'Detail':detail,'Roughness':rugosite,'Distortion':tord}).outputs[0]

    def cellules(self,v,echelle,mode='F1',alea=1.):
        return self.noeud('ShaderNodeTexVoronoi',{'Vector':v,'Scale':echelle,'Randomness':alea},feature=mode).outputs['Distance']

    def ondes(self,v,echelle,tord=0.,detail=2.,axe='Y',profil='SIN',genre='BANDS',ed=1.):
        a={'wave_type':genre,'wave_profile':profil}
        if genre=='BANDS':a['bands_direction']=axe
        else:a['rings_direction']=axe
        return self.noeud('ShaderNodeTexWave',{'Vector':v,'Scale':echelle,'Distortion':tord,'Detail':detail,'Detail Scale':ed},**a).outputs['Fac']

    def calc(self,op,a,b=0.,c=0.,borne=False):
        x=self.n.new('ShaderNodeMath');x.operation=op;x.use_clamp=borne
        for i,v in enumerate((a,b,c)):self._brancher(x.inputs[i],v)
        return x.outputs[0]

    def rampe(self,f,cles,mode='LINEAR'):
        r=self.noeud('ShaderNodeValToRGB',{'Fac':f})
        r.color_ramp.interpolation=mode
        e=r.color_ramp.elements
        teinte=lambda c:(c,c,c,1.) if np.isscalar(c) else (*c,1.)
        e[0].position,e[0].color=cles[0][0],teinte(cles[0][1])
        e[1].position,e[1].color=cles[-1][0],teinte(cles[-1][1])
        for pos,c in cles[1:-1]:e.new(pos).color=teinte(c)
        return r.outputs['Color']

    def meler(self,f,a,b,mode='MIX'):
        x=self.n.new('ShaderNodeMix');x.data_type='RGBA';x.blend_type=mode;x.clamp_factor=True
        self._brancher(x.inputs['Factor'],f)
        pa=[q for q in x.inputs if q.name=='A' and q.type=='RGBA'][0]
        pb=[q for q in x.inputs if q.name=='B' and q.type=='RGBA'][0]
        self._brancher(pa,a);self._brancher(pb,b)
        return [q for q in x.outputs if q.type=='RGBA'][0]

    def bosse(self,h,force=.4,dist=1.,normale=None):
        return self.noeud('ShaderNodeBump',{'Height':h,'Strength':force,'Distance':dist,'Normal':normale}).outputs[0]

    def creux(self,dist=8.,puissance=1.4):
        return self.calc('POWER',self.noeud('ShaderNodeAmbientOcclusion',{'Distance':dist},samples=5).outputs['AO'],puissance)

    def arete(self,rayon=1.6,gain=5.):
        """1 sur les arêtes vives, 0 à plat."""
        b=self.noeud('ShaderNodeBevel',{'Radius':rayon},samples=5).outputs[0]
        g=self.noeud('ShaderNodeNewGeometry').outputs['True Normal']
        d=self.noeud('ShaderNodeVectorMath',{0:b,1:g},operation='DOT_PRODUCT').outputs['Value']
        return self.calc('MULTIPLY',self.calc('SUBTRACT',1.,d),gain,borne=True)

    def face(self):
        """1 quand la surface regarde la caméra, 0 au bord."""
        return self.calc('SUBTRACT',1.,self.noeud('ShaderNodeLayerWeight',{'Blend':.5}).outputs['Facing'])

    def pose(self,**prises):
        for k,v in prises.items():self._brancher(self.p.inputs[k.replace('_',' ')],v)


class Forge(Atelier):
    """L'Atelier du kit, plus les outils et les matières des objets."""
    def __init__(self,scene,graine=7):
        super().__init__(scene,graine)
        self.rng=np.random.default_rng(graine)
        self._mat={}
        self.pieces=[]

    # — matières —
    def neuve(self,nom,**valeurs):
        m,p=matiere(nom,**valeurs)
        return m,Noeuds(m,p)

    def _une(self,cle,faire):
        if cle not in self._mat:self._mat[cle]=faire()
        return self._mat[cle]

    def metal(self,nom,clair,moyen,sombre,rug=.32,grain=.10,brosse=0.,relief=.12,taches=None,arete=.75,metal=1.):
        def faire():
            m,n=self.neuve(nom,Metallic=metal,Roughness=rug)
            c=n.coord()
            gros=n.bruit(c,grain*.35,5.,.6)
            fin=n.bruit(c,grain*2.2,4.,.6)
            t=n.calc('ADD',n.calc('MULTIPLY',gros,.75),n.calc('MULTIPLY',fin,.25))
            base=n.rampe(t,((.34,tuple(a*.55+b*.45 for a,b in zip(moyen,sombre))),(.52,moyen),(.72,tuple(a*.55+b*.45 for a,b in zip(moyen,clair)))))
            if taches:
                q=n.rampe(n.bruit(c,grain*.55,6.,.68,.6),((.50,0.),(.60,1.)))
                base=n.meler(q,base,taches)
            base=n.meler(n.calc('MULTIPLY',n.arete(1.5,4.5),n.calc('ADD',fin,.25,borne=True)) if arete else 0.,base,clair)
            base=n.meler(n.creux(9.,1.5),sombre,base)
            if brosse:
                strie=n.bruit(n.coord((1.9,.035,1.)),brosse,3.,.6)
                h=n.calc('ADD',n.calc('MULTIPLY',strie,.6),n.calc('MULTIPLY',fin,.5))
                n.pose(Roughness=n.calc('ADD',rug-.10,n.calc('MULTIPLY',strie,.24)))
            else:
                h=fin
                n.pose(Roughness=n.calc('ADD',rug-.09,n.calc('MULTIPLY',gros,.20)))
            n.pose(Base_Color=base,Normal=n.bosse(h,relief,1.4))
            return m
        return self._une(nom,faire)

    def trempe(self,nom,bas,haut,sombre,y0,y1,**k):
        """Acier dont la teinte monte de la garde à la pointe."""
        def faire():
            m=self.metal(nom+'Base',haut,bas,sombre,**k)
            n=Noeuds(m,m.node_tree.nodes['Principled BSDF'])
            src=n.p.inputs['Base Color'].links[0].from_socket
            y=n.noeud('ShaderNodeSeparateXYZ',{0:n.noeud('ShaderNodeTexCoord').outputs['Object']}).outputs['Y']
            f=n.calc('ADD',n.calc('DIVIDE',n.calc('SUBTRACT',y,y0),y1-y0),n.calc('MULTIPLY',n.calc('SUBTRACT',n.bruit(n.coord(),.06),.5),.5),borne=True)
            n.pose(Base_Color=n.meler(f,src,n.meler(n.calc('MULTIPLY',f,.85),src,haut),'MIX'))
            return m
        return self._une(nom,faire)
    @property
    def acier(self):return self.metal('Acier',(.80,.86,.92),(.40,.46,.52),(.045,.06,.085),.27,.11,.9,.06)
    @property
    def fil(self):return self.metal('Fil',(.95,.98,1.),(.62,.70,.76),(.16,.20,.25),.24,.10,.8,.03)
    @property
    def fer(self):return self.metal('Fer',(.42,.45,.50),(.135,.15,.175),(.014,.017,.024),.42,.13,0.,.30)
    @property
    def acier_bleu(self):return self.metal('AcierBleu',(.55,.78,.95),(.13,.24,.36),(.012,.026,.05),.25,.11,.9,.06)
    @property
    def rouille(self):return self.metal('Rouille',(.70,.34,.13),(.30,.105,.035),(.045,.014,.008),.62,.16,0.,.55,(.10,.05,.035),metal=.55)
    @property
    def vert_de_gris(self):return self.metal('VertDeGris',(.72,.46,.22),(.30,.19,.09),(.02,.035,.03),.42,.12,0.,.35,(.10,.42,.34),metal=.85)
    @property
    def laiton(self):return self.metal('Laiton',(1.,.80,.42),(.62,.38,.12),(.085,.036,.010),.30,.13,0.,.14)
    @property
    def airain(self):return self.metal('Airain',(.98,.66,.36),(.47,.235,.095),(.05,.018,.008),.33,.12,0.,.16)
    @property
    def or_vif(self):return self.metal('OrVif',(1.,.86,.50),(.92,.57,.19),(.17,.058,.012),.22,.10,0.,.07)
    @property
    def argent(self):return self.metal('Argent',(.98,.97,.94),(.66,.68,.70),(.09,.10,.13),.22,.10,0.,.07)

    def bois(self,nom='Bois',clair=(.36,.165,.065),sombre=(.065,.024,.010),axe=(1.6,.07,1.6),rug=.48,relief=.5):
        def faire():
            m,n=self.neuve(nom,Roughness=rug,**{'Coat Weight':.18,'Coat Roughness':.3})
            c=n.coord(axe)
            v=n.bruit(c,.16,6.,.62,1.2)
            fin=n.bruit(c,.75,3.,.6)
            t=n.calc('ADD',n.calc('MULTIPLY',v,.72),n.calc('MULTIPLY',fin,.28))
            b=n.rampe(t,((.33,sombre),(.52,tuple((x+y)/2 for x,y in zip(clair,sombre))),(.70,clair)))
            b=n.meler(n.calc('MULTIPLY',n.arete(1.8,4.),.6),b,tuple(min(1.,x*2.1) for x in clair))
            b=n.meler(n.creux(9.,1.6),tuple(x*.30 for x in sombre),b)
            n.pose(Base_Color=b,Normal=n.bosse(t,relief,1.8))
            return m
        return self._une(nom,faire)

    @property
    def bois_noir(self):return self.bois('BoisNoir',(.085,.060,.055),(.010,.007,.008),rug=.34)
    @property
    def bois_pale(self):return self.bois('BoisPale',(.62,.42,.22),(.19,.095,.038))
    @property
    def bois_rouge(self):return self.bois('BoisRouge',(.40,.085,.040),(.070,.012,.009),rug=.38)

    def cuir(self,nom='Cuir',clair=(.33,.135,.050),sombre=(.060,.021,.009),rug=.52,grain=.55):
        def faire():
            m,n=self.neuve(nom,Roughness=rug,**{'Coat Weight':.10,'Coat Roughness':.35})
            c=n.coord()
            g=n.cellules(c,grain)
            t=n.bruit(c,.055,5.,.6)
            b=n.rampe(t,((.32,sombre),(.55,tuple(.55*x+.45*y for x,y in zip(clair,sombre))),(.74,clair)))
            b=n.meler(n.calc('MULTIPLY',n.arete(2.2,3.6),.75),b,tuple(min(1.,x*2.2+.02) for x in clair))
            b=n.meler(n.creux(10.,1.5),tuple(x*.28 for x in sombre),b)
            h=n.calc('ADD',n.calc('MULTIPLY',g,.5),n.bruit(c,.32,4.,.6))
            n.pose(Base_Color=b,Normal=n.bosse(h,.34,1.1))
            return m
        return self._une(nom,faire)

    @property
    def cuir_noir(self):return self.cuir('CuirNoir',(.085,.070,.070),(.012,.010,.013),.40)
    @property
    def cuir_rouge(self):return self.cuir('CuirRouge',(.42,.060,.035),(.075,.009,.010),.42)
    @property
    def cuir_bleu(self):return self.cuir('CuirBleu',(.060,.15,.20),(.009,.024,.040),.42)
    @property
    def cuir_vert(self):return self.cuir("CuirVert",(.10,.20,.085),(.014,.034,.018),.45)
    @property
    def cuir_pale(self):return self.cuir('CuirPale',(.66,.46,.27),(.20,.105,.050),.55)

    def toile(self,nom,clair,sombre,rug=.82,trame=1.5,lustre=.35,taches=.22,relief=.22,double=False):
        """Étoffe : trame fine, creux des plis profonds, crêtes éclaircies."""
        def faire():
            m,n=self.neuve(nom,Roughness=rug,**{'Sheen Weight':lustre,'Sheen Roughness':.4,'Sheen Tint':(*[min(1.,x*1.8+.15) for x in clair],1.)})
            c=n.coord()
            t=n.bruit(c,.028,5.,.6)
            moyen=tuple(.55*x+.45*y for x,y in zip(clair,sombre))
            b=n.rampe(t,((.34,tuple(.35*x+.65*y for x,y in zip(clair,sombre))),(.50,moyen),(.70,clair)))
            tr=n.calc('ADD',n.ondes(c,trame,.8,1.,'X'),n.ondes(c,trame,.8,1.,'Y'))
            b=n.meler(n.calc('MULTIPLY',n.arete(3.,2.6),.55),b,tuple(min(1.,x*1.7+.03) for x in clair))
            b=n.meler(n.creux(16.,1.7),tuple(x*.30 for x in sombre),b)
            n.pose(Base_Color=b,Normal=n.bosse(n.calc('ADD',n.calc('MULTIPLY',tr,.35),n.bruit(c,.35,3.,.6)),relief,.9))
            return m
        return self._une(nom,faire)

    @property
    def indigo(self):return self.toile('Indigo',(.085,.135,.255),(.014,.022,.055))
    @property
    def lin(self):return self.toile('Lin',(.72,.58,.40),(.26,.17,.095))
    @property
    def velours_rouge(self):return self.toile('VeloursRouge',(.42,.040,.040),(.055,.004,.009),lustre=.8)

    def pierre(self,nom='Pierre',clair=(.62,.55,.45),sombre=(.17,.135,.105),strates=None,rug=.8,relief=.8,axe='Y',pas=.055,tord=3.):
        def faire():
            m,n=self.neuve(nom,Roughness=rug)
            c=n.coord()
            g=n.bruit(c,.10,8.,.66)
            if strates:
                w=n.ondes(c,pas,tord,3.,axe,'SAW',ed=.9)
                b=n.rampe(w,strates,'B_SPLINE')
                b=n.meler(n.rampe(g,((.40,.0),(.68,.55))),b,sombre)
                h=n.calc('ADD',n.calc('MULTIPLY',w,.8),g)
            else:
                b=n.rampe(g,((.32,sombre),(.52,tuple((x+y)/2 for x,y in zip(clair,sombre))),(.70,clair)))
                h=n.calc('ADD',g,n.calc('MULTIPLY',n.cellules(c,.12),.5))
            b=n.meler(n.calc('MULTIPLY',n.arete(1.8,4.5),.8),b,tuple(min(1.,x*1.5+.05) for x in clair))
            b=n.meler(n.creux(10.,1.6),tuple(x*.30 for x in sombre),b)
            n.pose(Base_Color=b,Normal=n.bosse(h,relief,2.2))
            return m
        return self._une(nom,faire)

    @property
    def os(self):
        def faire():
            m,n=self.neuve('Os',Roughness=.42,**{'Subsurface Weight':.15,'Subsurface Radius':(3.,1.6,.8),'Subsurface Scale':1.2,'Coat Weight':.25,'Coat Roughness':.25})
            v=n.bruit(n.coord((1.3,.10,1.3)),.15,6.,.62,.8)
            b=n.rampe(v,((.32,(.36,.21,.095)),(.50,(.68,.51,.31)),(.70,(.90,.80,.60))))
            b=n.meler(n.calc('MULTIPLY',n.arete(2.,3.5),.7),b,(1.,.95,.80))
            b=n.meler(n.creux(9.,1.6),(.085,.038,.016),b)
            n.pose(Base_Color=b,Normal=n.bosse(v,.38,1.5))
            return m
        return self._une('Os',faire)

    @property
    def mue(self):
        """Plaque de mue : corne ambrée à cernes de croissance."""
        def faire():
            m,n=self.neuve('Mue',Roughness=.30,**{'Subsurface Weight':.22,'Subsurface Radius':(4.,1.8,.8),'Subsurface Scale':1.4,'Coat Weight':.7,'Coat Roughness':.14})
            c=n.coord()
            a=n.ondes(c,.058,5.,3.,'Z','SIN','RINGS',.35)
            g=n.bruit(c,.07,6.,.62,.8)
            t=n.calc('ADD',n.calc('MULTIPLY',a,.42),n.calc('MULTIPLY',g,.62))
            b=n.rampe(t,((.26,(.040,.030,.022)),(.44,(.17,.105,.045)),(.60,(.46,.27,.095)),(.80,(.74,.56,.28))))
            b=n.meler(n.calc('MULTIPLY',n.arete(2.,4.),.7),b,(.98,.84,.52))
            b=n.meler(n.creux(9.,1.5),(.022,.014,.010),b)
            n.pose(Base_Color=b,Normal=n.bosse(t,.30,1.6))
            return m
        return self._une('Mue',faire)

    @property
    def ambre(self):
        def faire():
            m,n=self.neuve('Ambre',Roughness=.09,**{'Subsurface Weight':.35,'Subsurface Radius':(6.,2.4,.6),'Subsurface Scale':1.6,'Coat Weight':1.,'Coat Roughness':.03,'Emission Strength':1.})
            c=n.coord()
            g=n.bruit(c,.11,5.,.6,1.4)
            f=n.face()
            b=n.rampe(g,((.34,(.36,.075,.006)),(.55,(.86,.30,.025)),(.72,(1.,.62,.13))))
            n.pose(Base_Color=b,Emission_Color=n.meler(n.calc('POWER',f,1.6),(.10,.012,.0),(.85,.30,.035)),Emission_Strength=.42)
            return m
        return self._une('Ambre',faire)

    def verre(self,nom,fond,clair,force=.35,rug=.07):
        """Verre ou gemme peinte : cœur lumineux, bords sombres, vernis franc."""
        def faire():
            m,n=self.neuve(nom,Roughness=rug,**{'Coat Weight':1.,'Coat Roughness':.03,'Specular IOR Level':.7})
            g=n.bruit(n.coord(),.085,4.,.55,1.2)
            f=n.calc('POWER',n.face(),1.3)
            t=n.calc('ADD',n.calc('MULTIPLY',f,.62),n.calc('MULTIPLY',g,.50))
            b=n.rampe(t,((.22,tuple(x*.25 for x in fond)),(.52,fond),(.86,clair)))
            n.pose(Base_Color=b,Emission_Color=b,Emission_Strength=force)
            return m
        return self._une(nom,faire)

    @property
    def cristal_jade(self):return self.verre('CristalJade',(.018,.34,.26),(.42,1.,.80),.75)
    @property
    def verre_four(self):return self.verre('VerreFour',(.40,.075,.008),(1.,.55,.10),.8)
    @property
    def rubis(self):return self.verre('Rubis',(.36,.006,.012),(1.,.22,.14),.45)
    @property
    def saphir(self):return self.verre('Saphir',(.012,.075,.36),(.30,.72,1.),.5)

    def lueur(self,couleur,force=6.,nom=None):
        nom=nom or 'Lueur%s_%.1f'%(str(tuple(round(c,3) for c in couleur)),force)
        def faire():
            m,n=self.neuve(nom,**{'Base Color':(*couleur,1.),'Roughness':.4,'Emission Color':(*couleur,1.),'Emission Strength':force})
            return m
        return self._une(nom,faire)

    def lisse_mat(self,nom,couleur,rug=.4,metal=0.,vernis=.4,**v):
        """Teinte simple, avec creux et arêtes peints."""
        def faire():
            m,n=self.neuve(nom,Roughness=rug,Metallic=metal,**{'Coat Weight':vernis,'Coat Roughness':.12,**v})
            g=n.bruit(n.coord(),.09,5.,.6)
            b=n.rampe(g,((.32,tuple(x*.62 for x in couleur)),(.68,tuple(min(1.,x*1.18) for x in couleur))))
            b=n.meler(n.calc('MULTIPLY',n.arete(1.8,4.),.6),b,tuple(min(1.,x*1.9+.06) for x in couleur))
            b=n.meler(n.creux(8.,1.5),tuple(x*.18 for x in couleur),b)
            n.pose(Base_Color=b,Normal=n.bosse(g,.10,1.2))
            return m
        return self._une(nom,faire)

    @property
    def laque_noire(self):return self.lisse_mat('LaqueNoire',(.018,.022,.030),.16,0.,1.)
    @property
    def laque_rouge(self):return self.lisse_mat('LaqueRouge',(.36,.022,.018),.18,0.,1.)
    @property
    def papier(self):return self.lisse_mat('Papier',(.82,.67,.43),.8,0.,0.)
    @property
    def cire(self):return self.lisse_mat('Cire',(.52,.030,.022),.32,0.,.6)
    @property
    def encre(self):return self.lisse_mat('Encre',(.008,.007,.014),.10,0.,1.)
    @property
    def ivoire_poli(self):return self.lisse_mat('IvoirePoli',(.86,.76,.58),.30,0.,.6)

    # — maillages —
    def maille(self,V,F,mats,M=None,angle=38.,indices=None,lisser=True):
        V=np.asarray(V,float)
        if M is not None:
            A=np.array(M)
            V=V@A[:3,:3].T+A[:3,3]
            if np.linalg.det(A[:3,:3])<0:F=[tuple(f)[::-1] for f in F]
        me=bpy.data.meshes.new('Piece')
        me.from_pydata(V.tolist(),[],[tuple(int(i) for i in f) for f in F])
        me.validate()
        o=bpy.data.objects.new('Piece',me)
        for m in (mats if isinstance(mats,(list,tuple)) else (mats,)):me.materials.append(m)
        if indices is not None and len(indices)==len(me.polygons):
            me.polygons.foreach_set('material_index',np.asarray(indices,np.int32))
        if lisser:
            me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
            me.set_sharp_from_angle(angle=math.radians(angle))
        me.update()
        self.s.collection.objects.link(o)
        self.pieces.append(o)
        return o

    def balayer(self,P,r,mat,ep=None,section=None,cote=14,torsion=0.,ref=(0,0,1),ferme=False,M=None,angle=38.,n=None,bouts=True):
        """Section promenée le long d'une ligne 3D ; r et ep suivent un profil."""
        P=trois(P)
        if n:P=etaler(P,n)
        k=len(P)
        if section is None:
            t=np.linspace(0,2*np.pi,cote,endpoint=False)
            section=np.stack([np.cos(t),np.sin(t)],1)
        S=np.asarray(section,float)
        m=len(S)
        R=suivre(r,k);E=R if ep is None else suivre(ep,k)
        tw=np.radians(suivre(torsion,k)) if not np.isscalar(torsion) else np.radians(np.linspace(0,torsion,k))
        if ferme:tan=np.roll(P,-1,0)-np.roll(P,1,0)
        else:tan=np.gradient(P,axis=0)
        tan/=np.maximum(1e-9,np.linalg.norm(tan,axis=1))[:,None]
        ref=np.asarray(ref,float)
        w=ref-tan[0]*ref.dot(tan[0])
        if np.linalg.norm(w)<1e-3:
            ref=np.array((1.,0.,0.));w=ref-tan[0]*ref.dot(tan[0])
        w/=np.linalg.norm(w)
        V=np.zeros((k,m,3))
        for i in range(k):
            w=w-tan[i]*w.dot(tan[i]);w/=max(1e-9,np.linalg.norm(w))
            u=np.cross(w,tan[i])
            c,s=math.cos(tw[i]),math.sin(tw[i])
            a,b=S[:,0]*R[i],S[:,1]*E[i]
            V[i]=P[i]+np.outer(a*c-b*s,u)+np.outer(a*s+b*c,w)
        F=[]
        L=k if ferme else k-1
        for i in range(L):
            j=(i+1)%k
            for q in range(m):
                p=(q+1)%m
                F.append((i*m+q,i*m+p,j*m+p,j*m+q))
        V=V.reshape(-1,3)
        if bouts and not ferme:
            F.append(tuple(range(m))[::-1])
            F.append(tuple((k-1)*m+q for q in range(m)))
        return self.maille(V,F,mat,M,angle)

    def tourner(self,prof,mat,n=72,mod=None,M=None,angle=34.,arc=None):
        """Pièce de révolution autour de y. prof : ((rayon,hauteur),…) ; mod(θ,t) module le rayon."""
        prof=np.asarray(prof,float)
        k=len(prof)
        t=np.linspace(0,2*np.pi,n,endpoint=False) if arc is None else np.radians(np.linspace(arc[0],arc[1],n))
        r=np.maximum(prof[:,0],.001)[:,None]*np.ones(n)
        if mod is not None:r=r*np.array([[mod(a,i/(k-1)) for a in t] for i in range(k)])
        V=np.stack([r*np.sin(t),prof[:,1][:,None]*np.ones(n),r*np.cos(t)],2).reshape(-1,3)
        F=[]
        lim=n if arc is None else n-1
        sens=1 if prof[-1,1]>prof[0,1] else -1
        for i in range(k-1):
            for q in range(lim):
                p=(q+1)%n
                f=(i*n+q,i*n+p,(i+1)*n+p,(i+1)*n+q)
                F.append(f)
        return self.maille(V,F,mat,M,angle)

    def lame(self,axe,largeur,epaisseur,mat,fil=None,section='losange',M=None,n=90,larg2=None,angle=22.):
        """Lame le long d'une ligne du plan xy. largeur : demi-largeur (droite), larg2 (gauche)."""
        sections={
            'losange':((-1,0),(-.66,.62),(0,1.),(.66,.62),(1,0)),
            'evidee':((-1,0),(-.68,.72),(-.30,1.),(-.20,.52),(0,.42),(.20,.52),(.30,1.),(.68,.72),(1,0)),
            'dos':((-1,.55),(-.86,1.),(-.10,1.),(.02,.72),(.46,.80),(.56,.70),(1,0)),
            'plate':((-1,.0),(-.80,1.),(.80,1.),(1,0)),
            'fine':((-1,0),(-.5,.8),(0,1.),(.5,.8),(1,0)),
        }
        s=np.array(sections[section] if isinstance(section,str) else section,float)
        P=etaler(np.asarray(axe,float)[:,:2],n)
        tan=np.gradient(P,axis=0);tan/=np.linalg.norm(tan,axis=1)[:,None]
        no=np.stack([tan[:,1],-tan[:,0]],1)
        D=suivre(largeur,n);G=D if larg2 is None else suivre(larg2,n);E=suivre(epaisseur,n)
        t=np.linspace(0,1,n)
        def ogive(W,cles):
            # la pointe se ferme en ogive franche, sans l'adoucissement du profil
            if not isinstance(cles,(tuple,list)) or np.isscalar(cles[0]) or cles[-1][1]>=1.:return W
            a=cles[-2][0];w=float(np.interp(a,t,W))
            return np.where(t>a,np.maximum(.12,w*np.clip((1-t)/(1-a),0,1)**.86),W)
        D=ogive(D,largeur);G=ogive(G,largeur if larg2 is None else larg2)
        m=len(s)
        devant=np.zeros((n,m,3));
        for i in range(n):
            u=np.where(s[:,0]<0,s[:,0]*G[i],s[:,0]*D[i])
            devant[i,:,:2]=P[i]+u[:,None]*no[i]
            devant[i,:,2]=s[:,1]*E[i]
        derriere=devant.copy();derriere[...,2]*=-1
        V=np.vstack([devant.reshape(-1,3),derriere.reshape(-1,3)])
        F,I=[],[]
        d=n*m
        for i in range(n-1):
            for q in range(m-1):
                a,b,c,e=i*m+q,i*m+q+1,(i+1)*m+q+1,(i+1)*m+q
                bord=1 if (abs(s[q,0])>=.999 and s[q,1]<.3) or (abs(s[q+1,0])>=.999 and s[q+1,1]<.3) else 0
                F.append((a,b,c,e));I.append(bord)
                F.append((d+a,d+e,d+c,d+b));I.append(bord)
            for q in (0,m-1):
                a,b=i*m+q,(i+1)*m+q
                f=(a,b,d+b,d+a) if q==0 else (a,d+a,d+b,b)
                if s[q,1]>1e-6:F.append(f);I.append(0)
        F.append(tuple(range(m))[::-1]+tuple(d+q for q in range(m)));I.append(0)
        x=(n-1)*m
        F.append(tuple(x+q for q in range(m))+tuple(d+x+q for q in range(m))[::-1]);I.append(0)
        o=self.maille(V,F,[mat,fil or mat],M,angle,I)
        return o

    def plaque(self,contour,h,mat,M=None,pas=3.,chant=.8,retraits=(),trous=(),angle=26.,dos=True,zone=None,plan=False):
        """Pièce découpée puis sculptée : h(d,x,y) donne la demi-épaisseur, d étant la distance au bord."""
        c=np.asarray(contour,float)[:,:2]
        if np.linalg.norm(c[0]-c[-1])<1e-6:c=c[:-1]
        c=etaler(np.vstack([c,c[:1]]),max(12,int(np.linalg.norm(np.diff(np.vstack([c,c[:1]]),axis=0),axis=1).sum()/pas)+1))[:-1] if pas and plan else c
        a=.5*np.sum(c[:,0]*np.roll(c[:,1],-1)-np.roll(c[:,0],-1)*c[:,1])
        if a<0:c=c[::-1]
        trous=[np.asarray(t,float)[:,:2] for t in trous]
        lignes=[np.vstack([q,q[:1]]) for q in [c]+trous]
        x0,y0=c.min(0);x1,y1=c.max(0)
        xs=np.arange(x0,x1+pas,pas);ys=np.arange(y0,y1+pas*.866,pas*.866)
        X,Y=np.meshgrid(xs,ys);X=X+(np.arange(len(ys))%2)[:,None]*pas*.5
        G=np.stack([X.ravel(),Y.ravel()],1)
        G=G[dans(G[:,0],G[:,1],c)]
        for t in trous:G=G[~dans(G[:,0],G[:,1],t)]
        dg=distance(G[:,0],G[:,1],lignes)
        G=G[dg>pas*.55]
        extra=[]
        for r in retraits:
            for q,s in [(lignes[0],1)]+[(l,None) for l in lignes[1:]]:
                q=etaler(q,max(16,int(np.linalg.norm(np.diff(q,axis=0),axis=1).sum()/pas)))
                t=np.gradient(q,axis=0);t/=np.maximum(1e-9,np.linalg.norm(t,axis=1))[:,None]
                for sens in ((1,-1) if s is None else (1,)):
                    p=q+np.stack([-t[:,1],t[:,0]],1)*r*sens
                    p=p[dans(p[:,0],p[:,1],c)]
                    for w in trous:p=p[~dans(p[:,0],p[:,1],w)]
                    if len(p):p=p[distance(p[:,0],p[:,1],lignes)>r*.985]
                    if len(p):extra.append(p)
        if extra:
            ex=np.vstack(extra)
            d2=np.min(np.stack([np.abs(distance(G[:,0],G[:,1],lignes)-r) for r in retraits]),0)
            G=np.vstack([G[d2>pas*.42],ex])
        coords=[Vector(p) for l in [c]+trous for p in l]+[Vector(p) for p in G]
        aretes=[];b=0
        for l in [c]+trous:
            aretes+=[(b+i,b+(i+1)%len(l)) for i in range(len(l))];b+=len(l)
        v,_,f,_,_,_=delaunay_2d_cdt(coords,aretes,[],0,1e-4)
        v=np.array([tuple(p) for p in v])
        f=np.array([t for t in f if len(t)==3])
        g=v[f].mean(1)
        ok=dans(g[:,0],g[:,1],c)
        for t in trous:ok&=~dans(g[:,0],g[:,1],t)
        f=f[ok]
        u=v[f]
        s=(u[:,1,0]-u[:,0,0])*(u[:,2,1]-u[:,0,1])-(u[:,2,0]-u[:,0,0])*(u[:,1,1]-u[:,0,1])
        f[s<0]=f[s<0][:,::-1]
        d=distance(v[:,0],v[:,1],lignes)
        d[d<2e-3]=0.
        z=np.maximum(0.,h(d,v[:,0],v[:,1]) if callable(h) else np.full(len(v),float(h)))
        N=len(v)
        zz=z+chant
        V=np.vstack([np.column_stack([v,zz]),np.column_stack([v,-(zz if dos else np.full(N,chant))])])
        F=[tuple(t) for t in f]+[tuple(t[::-1]+N) for t in f]
        I=[0]*len(F)
        if zone is not None:
            gx,gy=v[f].mean(1).T
            zi=[int(q) for q in zone(d[f].mean(1),gx,gy)]
            I=zi+zi
        # tranche : arêtes portées par un seul triangle
        compte={}
        for t in f:
            for i in range(3):
                e=(t[i],t[(i+1)%3]);k=(min(e),max(e))
                compte[k]=None if k in compte else e
        for e in compte.values():
            if e:F.append((e[1],e[0],e[0]+N,e[1]+N));I.append(0)
        return self.maille(V,F,mat,M,angle,I)

    def boule(self,x,y,z,r,mat,etire=(1,1,1),M=None,n=28):
        t=np.linspace(0,np.pi,n//2+1)
        A=T(x,y,z)@Ech(*etire)
        return self.tourner(np.stack([np.sin(t)*r,-np.cos(t)*r],1),mat,n,M=(M@A if M is not None else A),angle=80)

    def facettes(self,r,h1,h2,mat,n=6,M=None,table=.55,ceinture=.0,irr=0.):
        """Gemme taillée : couronne avec table au-dessus (h1), culasse dessous (h2), axe z."""
        t=np.linspace(0,2*np.pi,n,endpoint=False)
        k=1+irr*self.rng.uniform(-1,1,n)
        A=np.stack([r*k*np.cos(t),r*k*np.sin(t),0*t],1)
        t2=t+np.pi/n
        B=np.stack([r*table*np.cos(t2),r*table*np.sin(t2),0*t+h1],1)
        V=np.vstack([A,B,[[0,0,-h2]]])
        F=[]
        for i in range(n):
            j=(i+1)%n
            F+=[(i,j,n+i),(j,n+j,n+i),(j,i,2*n)]
        F.append(tuple(n+i for i in range(n)))
        return self.maille(V,F,mat,M,1.,lisser=False)

    def cristal(self,r,h,mat,n=6,M=None,pointe=.35,bas=.12,irr=.12):
        """Aiguille de cristal debout sur y, base à 0."""
        t=np.linspace(0,2*np.pi,n,endpoint=False)+self.rng.uniform(0,.6)
        k=1+irr*self.rng.uniform(-1,1,n)
        def rang(rr,y,j=0.):return np.stack([rr*k*np.cos(t),y+j*self.rng.uniform(-1,1,n),rr*k*np.sin(t)],1)
        V=np.vstack([rang(r*.62,0),rang(r,h*bas),rang(r*.88,h*(1-pointe),h*.05),[[r*.15*self.rng.uniform(-1,1),h,0]]])
        F=[tuple(range(n))]
        for a in (0,1):
            for i in range(n):
                j=(i+1)%n
                F.append((a*n+j,a*n+i,(a+1)*n+i,(a+1)*n+j))
        for i in range(n):F.append((2*n+(i+1)%n,2*n+i,3*n))
        return self.maille(V,F,mat,M,1.,lisser=False)

    def corde(self,P,r,mat,brins=3,pas=None,M=None,ferme=False):
        """Cordage : brins torsadés autour d'une ligne."""
        P=trois(P)
        L=np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
        n=max(24,int(L/(r*.55)))
        P=etaler(P,n)
        tan=np.gradient(P,axis=0);tan/=np.maximum(1e-9,np.linalg.norm(tan,axis=1))[:,None]
        w=np.array((0,0,1.))
        U=[];W=[]
        for i in range(n):
            w=w-tan[i]*w.dot(tan[i]);q=np.linalg.norm(w)
            w=w/q if q>1e-3 else np.array((1.,0,0))
            W.append(w);U.append(np.cross(w,tan[i]))
        U,W=np.array(U),np.array(W)
        a=np.linspace(0,L/(pas or r*5.)*2*np.pi,n)
        for b in range(brins):
            f=a+2*np.pi*b/brins
            self.balayer(P+(U*np.cos(f)[:,None]+W*np.sin(f)[:,None])*r*.52,r*.60,mat,cote=8,M=M)

    def ligature(self,y0,y1,r,mat,fil=None,tours=None,M=None,croise=False,rx=None):
        """Fil enroulé sur une poignée d'axe y."""
        fil=fil or 1.6
        tours=tours or abs(y1-y0)/(fil*1.75)
        n=int(tours*22)
        t=np.linspace(0,1,n)
        R=suivre(r,n)
        for s in ((1,-1) if croise else (1,)):
            a=s*t*tours*2*np.pi
            self.balayer(np.stack([np.sin(a)*R*(rx or 1.),y0+(y1-y0)*t,np.cos(a)*R],1),fil,mat,cote=8,M=M)

    def chaine(self,P,taille,mat,M=None,fil=None):
        P=trois(P)
        L=np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
        n=max(2,int(round(L/(taille*1.35))))
        Q=etaler(P,n+1)
        for i in range(n):
            a,b=Q[i],Q[i+1]
            d=b-a;l=np.linalg.norm(d)
            q=Vector(d).to_track_quat('Y','Z').to_matrix().to_4x4()
            A=T(*((a+b)/2))@q@Ry(90 if i%2 else 0)
            o=ovale(taille*.55,l*.78,28)
            self.balayer(trois(o),fil or taille*.20,mat,cote=8,ferme=True,M=(M@A if M is not None else A))

    def bague(self,x,y,z,R,r,mat,M=None,n=64,ep=None,axe='y'):
        """Tore ; axe normal à l'anneau."""
        t=np.linspace(0,2*np.pi,n,endpoint=False)
        c={'y':np.stack([np.cos(t)*R,0*t,np.sin(t)*R],1),'z':np.stack([np.cos(t)*R,np.sin(t)*R,0*t],1),'x':np.stack([0*t,np.cos(t)*R,np.sin(t)*R],1)}[axe]
        ref={'y':(0,1,0),'z':(0,0,1),'x':(1,0,0)}[axe]
        A=T(x,y,z)
        return self.balayer(c,r,mat,ep=ep,cote=12,ferme=True,ref=ref,M=(M@A if M is not None else A))

    def plume(self,L,l,mat,tige,M=None,courbe=.12,fentes=5,graine=1):
        """Plume : barbes fendues, rachis en relief."""
        r=np.random.default_rng(graine)
        t=np.linspace(0,1,46)
        w=l*np.sin(np.pi*np.clip(t,0,1)**.72)**.62*(1-.25*t)
        ax=np.stack([courbe*L*np.sin(t*np.pi*.5)**2,L*t],1)
        d=ax+np.stack([w,0*t],1);g=ax-np.stack([w*.72,0*t],1)
        for cote,s in ((d,1),(g,-1)):
            for f in r.choice(np.arange(8,42),fentes,replace=False):
                cote[f,0]-=s*w[f]*r.uniform(.35,.65);cote[f,1]-=L*.02
        c=np.vstack([d,g[::-1][1:-1]])
        e=l*.10
        self.plaque(c,lambda q,x,y:e*np.minimum(1,q/(l*.35))+e*.25*np.sin((y*1.0-np.abs(x-np.interp(y/L,t,ax[:,0]))*1.1)*2.6/(l*.10)/2.6),mat,M,pas=l*.16,chant=e*.25,angle=60)
        self.balayer(trois(ax*np.array((1,1.0))+np.array((0,0)),e*.9),((0,l*.11),(.7,l*.06),(1,l*.02)),tige,cote=8,M=M)

    def masque(self,l,h,mat,M=None,yeux='amande',bouche=True,creux=None,trait=None):
        """Visage de cérémonie : ovale bombé, arête du nez, yeux percés."""
        t=np.linspace(0,2*np.pi,72,endpoint=False)
        x=l*np.sin(t)*(1-.10*np.cos(t)-.16*(np.cos(t)<0)*np.cos(t)**2)
        y=h*np.cos(t)
        c=np.stack([x,y],1)
        def oeil(s):
            u=np.linspace(0,2*np.pi,20,endpoint=False)
            if yeux=='rond':ex,ey=l*.20*np.cos(u),l*.20*np.sin(u)
            elif yeux=='ferme':ex,ey=l*.27*np.cos(u),l*.045*np.sin(u)-l*.09*np.cos(u*1.)**2
            else:ex,ey=l*.27*np.cos(u),l*.125*np.sin(u)+l*.05*np.cos(u)
            return np.stack([s*(l*.42+ex),h*.10+ey],1)
        trous=[oeil(1),oeil(-1)]
        if bouche:
            u=np.linspace(0,2*np.pi,20,endpoint=False)
            trous.append(np.stack([l*.26*np.cos(u),-h*.48+h*.055*np.sin(u)],1))
        def z(d,x,y):
            r2=np.clip((x/l)**2+(y/h)**2,0,1)
            b=l*.62*np.sqrt(np.clip(1-r2*.92,0,1))
            nez=l*.30*np.exp(-(x/(l*.13))**2)*np.clip((h*.22-y)/(h*.42),0,1)*(y>-h*.24)
            arc=l*.10*np.exp(-((y-h*.24-.10*h*np.cos(x/l*3))/(h*.055))**2)*(np.abs(x)>l*.08)
            joue=-l*.10*np.exp(-(((np.abs(x)-l*.52)/(l*.22))**2+((y+h*.28)/(h*.2))**2))
            return b+nez+arc+joue
        self.plaque(c,z,mat,M,pas=l*.075,chant=l*.05,trous=trous,angle=50,dos=False)
        if creux is not None:
            self.plaque(c*.94,lambda d,x,y:l*.42*np.sqrt(np.clip(1-((x/l)**2+(y/h)**2),0,1)),creux,M,pas=l*.2,chant=.1,dos=False)

    def couture(self,P,mat,pas=7.,long=5.,r=.9,M=None,z=None,biais=0.,croix=False):
        """Points de suture en travers d'une ligne."""
        P=trois(P)
        L=np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
        n=max(2,int(L/pas))
        Q=etaler(P,n*2+1)
        tan=np.gradient(Q,axis=0);tan/=np.linalg.norm(tan,axis=1)[:,None]
        for i in range(1,2*n,2):
            no=np.array((-tan[i][1],tan[i][0],0.))
            for s in ((1,-1) if croix else (1,)):
                d=no*long+tan[i]*biais*s
                q=[Q[i]-d*1.,Q[i]-d*.55+np.array((0,0,r*1.5)),Q[i]+d*.55+np.array((0,0,r*1.5)),Q[i]+d]
                self.balayer(lisse(q,5),((0,r*.7),(.5,r),(1,r*.7)),mat,cote=8,M=M)

    def pampille(self,x,y,z,longueur,largeur,mat,tete=None):
        """Le pompon du kit, posé dans le repère de l'objet."""
        avant=set(bpy.data.objects)
        self.pompon(x,-y,longueur,largeur,mat,tete or self.or_vif,z=z,fils=34)
        nouveaux=[o for o in bpy.data.objects if o not in avant]
        self.pieces+=nouveaux
        return nouveaux


# ─────────────────────────────── prise de vue et finition ───────────────────────────────

def studio(pixels,qualite,fils=2):
    """Le studio du kit, une focale longue et un contre-jour froid."""
    s=preparer(COTE,COTE,pixels,qualite,(-COTE/2,-COTE/2))
    s.render.threads_mode='FIXED';s.render.threads=fils
    s.cycles.use_denoising=True
    s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
    s.cycles.adaptive_threshold=.02
    s.cycles.max_bounces=5
    s.cycles.sample_clamp_indirect=4.
    s.render.image_settings.media_type='MULTI_LAYER_IMAGE'
    s.render.image_settings.file_format='OPEN_EXR_MULTILAYER'
    s.render.image_settings.color_depth='32'
    s.render.image_settings.exr_codec='NONE'
    if hasattr(s.render.image_settings,'use_exr_interleave'):s.render.image_settings.use_exr_interleave=True
    v=s.view_layers[0]
    v.use_pass_normal=v.use_pass_emit=v.use_pass_z=True
    cam=s.camera.data
    cam.type='PERSP'
    s.camera.location=(0,0,900)
    def lampe(nom,direction,taille,energie,couleur):
        l=bpy.data.lights.new(nom,'AREA');l.shape='RECTANGLE';l.size,l.size_y=taille
        l.energy=energie*1e6;l.color=couleur
        o=bpy.data.objects.new(nom,l)
        d=Vector(direction).normalized()*900
        o.location=d;o.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler();o.visible_camera=False
        s.collection.objects.link(o)
    lampe('Contre-jour',(1.05,.75,-.55),(700,900),11.,(.46,.78,1.))
    lampe('Liseré bas',(-1.1,-.55,-.35),(500,800),3.2,(1.,.62,.34))
    return s


def cadrer(s,f,pose):
    """Oriente l'objet puis règle focale et décalage pour qu'il occupe 86 % du carré."""
    racine=bpy.data.objects.new('Racine',None)
    s.collection.objects.link(racine)
    for o in f.pieces:o.parent=racine
    racine.matrix_world=pose
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[]
    for o in f.pieces:
        e=o.evaluated_get(dg)
        me=e.to_mesh()
        n=len(me.vertices)
        if not n:continue
        v=np.empty(n*3,np.float32);me.vertices.foreach_get('co',v)
        A=np.array(e.matrix_world)
        pts.append(v.reshape(-1,3)@A[:3,:3].T+A[:3,3])
        e.to_mesh_clear()
    p=np.vstack(pts)
    m=(p.min(0)+p.max(0))/2
    racine.matrix_world=T(*(-m))@pose
    p=p-m
    H=900.
    q=p[:,:2]/(H-p[:,2:])
    a,b=q.min(0),q.max(0)
    cote=float((b-a).max())/REMPLISSAGE
    cam=s.camera.data
    cam.sensor_width=36.;cam.lens=36./cote
    cam.shift_x,cam.shift_y=[float(v) for v in (a+b)/2/cote]
    s.camera.location=(0,0,H)


def lire_exr(fichier):
    """Lecture minimale d'un EXR multicouche non compressé."""
    d=Path(fichier).read_bytes()
    if d[:4]!=b'\x76\x2f\x31\x01':raise ValueError('EXR attendu')
    i=8;att={}
    def mot(i):
        j=d.index(b'\0',i);return d[i:j].decode(),j+1
    while d[i]!=0:
        nom,i=mot(i);genre,i=mot(i);n=struct.unpack_from('<i',d,i)[0];i+=4
        att[nom]=(genre,d[i:i+n]);i+=n
    i+=1
    x0,y0,x1,y1=struct.unpack('<4i',att['dataWindow'][1])
    w,h=x1-x0+1,y1-y0+1
    if att['compression'][1][0]:raise ValueError('EXR compressé')
    canaux=[];c=att['channels'][1];j=0
    while c[j]!=0:
        k=c.index(b'\0',j);nom=c[j:k].decode();j=k+1
        canaux.append((nom,struct.unpack_from('<i',c,j)[0]));j+=16
    dec=struct.unpack_from('<%dQ'%h,d,i)
    genres={1:('<f2',2),2:('<f4',4),0:('<u4',4)}
    out={n:np.empty((h,w),np.float32) for n,_ in canaux}
    for o in dec:
        y,_=struct.unpack_from('<ii',d,o);o+=8
        for n,g in canaux:
            t,b=genres[g]
            out[n][y-y0]=np.frombuffer(d,t,w,o);o+=b*w
    return out


def passe(e,nom,cs):
    def cle(c):
        k=[q for q in e if q.endswith('.%s.%s'%(nom,c))]
        return e[k[0]]
    return np.stack([cle(c) for c in cs],-1)


def epaule(x,seuil=.62):
    """Hautes lumières comprimées en douceur, comme une pellicule."""
    k=1-seuil
    return np.where(x<=seuil,x,seuil+k*(1-np.exp(-(x-seuil)/k)))


def srgb(x):
    x=np.clip(x,0,1)
    return np.where(x<=.0031308,x*12.92,1.055*np.power(np.maximum(x,1e-9),1/2.4)-.055)


def reduire(im,cote):
    """Réduction de surface en alpha prémultiplié, puis un soupçon de netteté."""
    p=im.copy();p[...,:3]*=p[...,3:]
    k=im.shape[0]//cote
    from PIL import Image
    c=np.stack([np.asarray(Image.fromarray(p[...,i].astype(np.float32)).resize((cote,cote),Image.LANCZOS)) for i in range(4)],-1)
    c=np.clip(c,0,1)
    a=c[...,3:]
    c[...,:3]=np.clip(c[...,:3]/np.maximum(a,1e-4),0,1)
    return c


def finir(exr,halo=1.,expo=1.):
    """Du rendu linéaire à l'icône : tons, plis, contour, contre-jour, halo."""
    e=lire_exr(exr)
    rgba=passe(e,'Combined','RGBA')
    n=passe(e,'Normal','XYZ')
    z=[v for k,v in e.items() if k.endswith('Depth.Z') or k.endswith('Depth.V') or k.endswith('.Z') and 'Depth' in k][0]
    emis=passe(e,'Emission' if any('.Emission.' in k for k in e) else 'Emit','RGB')
    R=rgba.shape[0];u=R/COTE
    a=np.clip(rgba[...,3],0,1)
    m=np.maximum(a,1e-4)[...,None]
    c=np.maximum(rgba[...,:3]/m,0)*(a>.004)[...,None]*expo
    # Profondeur : une ombre fine derrière chaque pièce qui passe devant une autre.
    dedans=a>.5
    zz=np.where(dedans,z,0.);p=dedans.astype(np.float32)
    ombre=np.zeros_like(a)
    for r,f in ((1.1,.55),(3.2,.55)):
        moy=flou(zz,r*u)/np.maximum(flou(p,r*u),1e-3)
        ombre+=f*np.clip((np.where(dedans,z,moy)-moy)/(2.2*r),0,1)
    c*=(1-.72*np.clip(ombre,0,1))[...,None]
    # Contraste local, sur la luminance seulement.
    L=c@np.array((.2126,.7152,.0722),np.float32)
    lg=np.log2(L+.02)
    base=flou(lg*a,7*u)/np.maximum(flou(a,7*u),1e-3)
    fin=flou(lg*a,1.2*u)/np.maximum(flou(a,1.2*u),1e-3)
    gain=np.exp2(np.clip(.22*(lg-base)+.35*(lg-fin),-.9,.7))
    c*=gain[...,None]
    # Le haut de l'objet prend un peu plus de lumière que le bas, comme sur une peinture.
    y,x=np.mgrid[0:R,0:R]/(R-1)
    c*=(1.16-.34*np.clip(.72*y+.28*x,0,1))[...,None]
    # Contre-jour froid en haut à droite, rebond chaud en bas à gauche.
    bord=np.clip(1-flou(a,1.5*u),0,1)*a
    gy,gx=np.gradient(flou(a,2.2*u))
    g=np.sqrt(gx*gx+gy*gy)+1e-6
    ox,oy=-gx/g,gy/g
    rasant=np.clip(1-np.abs(n[...,2]),0,1)**2.2
    froid=np.clip(ox*.72+oy*.62,0,1)*np.clip(bord*2.1,0,1)+.30*rasant*np.clip(n[...,0]*.75+n[...,1]*.55,0,1)
    chaud=np.clip(-ox*.80-oy*.45,0,1)*np.clip(bord*1.8,0,1)
    c=c+froid[...,None]*np.array((.20,.46,.62),np.float32)*(.55+.9*np.clip(L,0,1))[...,None]
    c=c+chaud[...,None]*np.array((.42,.20,.075),np.float32)*(.35+.8*np.clip(L,0,1))[...,None]
    # Tons : épaule douce et saturation tenue.
    M=c.max(-1,keepdims=True)
    k=epaule(M)/np.maximum(M,1e-6)
    c=c*k
    c=c+(np.clip(M-1.2,0,3)*.045)
    g_=c@np.array((.2126,.7152,.0722),np.float32)
    c=np.clip(g_[...,None]+(c-g_[...,None])*1.20,0,1)
    c=srgb(c)
    im=np.zeros((R,R,4),np.float32)
    # Halo des matières lumineuses, sous l'objet.
    ee=np.minimum(emis,6.)*a[...,None]
    if halo and ee.max()>.05:
        h=sum(f*np.stack([flou(ee[...,i],r*u) for i in range(3)],-1) for r,f in ((3.,.55),(8.,.70),(18.,.75)))*halo
        t=h.max(-1)
        al=np.clip(1-np.exp(-1.15*t),0,.86)
        co=srgb(h/np.maximum(t,1e-5)[...,None]*.92)
        # le halo s'éteint avant le bord du carré
        y,x=np.mgrid[0:R,0:R]/(R-1)*2-1
        al*=np.clip((1-np.maximum(np.abs(x),np.abs(y)))/.10,0,1)
        poser(im,co,al)
        c=1-(1-c)*(1-np.clip(srgb(h)*.17,0,.4)*np.clip(1-ee.max(-1),0,1)[...,None])
    # Contour sombre d'un point, pour tenir sur un fond clair.
    cont=np.clip(flou(a,.95*u)*2.3,0,1)*.80
    poser(im,np.broadcast_to(np.array((3,8,13),np.float32)/255,c.shape),cont)
    poser(im,c,a)
    f=reduire(im,COTE)
    flouf=np.stack([flou(f[...,i]*f[...,3],.8) for i in range(3)],-1)/np.maximum(flou(f[...,3],.8),1e-3)[...,None]
    f[...,:3]=np.clip(f[...,:3]+.32*(f[...,:3]-flouf)*(f[...,3:]>.6),0,1)
    dilater(f)
    from PIL import Image
    return Image.fromarray((np.clip(f,0,1)*255+.5).astype(np.uint8),'RGBA')


# ───────────────────────────────── recettes ─────────────────────────────────

RECETTES={}


def recette(ident,**regl):
    def deco(f):
        RECETTES[ident]=(f,regl)
        return f
    return deco


def pose_arme(incline=42.,roulis=28.,tangage=-14.):
    """Arme debout, tournée sur son axe puis couchée en diagonale, pointe en haut à droite."""
    return Rz(-incline)@Rx(tangage)@Ry(roulis)


# — Épées, sabres, dague —

def fibre(f):return f.toile('Fibre',(.80,.55,.26),(.30,.15,.05),trame=2.5)
def soie_rouge(f):return f.toile('SoieRouge',(.62,.045,.035),(.13,.006,.010),rug=.42,lustre=.8,relief=.10)
def soie_jade(f):return f.toile('SoieVerte',(.10,.50,.38),(.012,.085,.075),rug=.42,lustre=.8,relief=.10)
def soie_or(f):return f.toile('SoieOr',(.92,.60,.20),(.30,.125,.025),rug=.42,lustre=.8,relief=.10)
def soie_blanche(f):return f.toile('SoieBlanche',(.88,.84,.74),(.34,.31,.30),rug=.5,lustre=.8,relief=.10)
def email_nuit(f):return f.lisse_mat('EmailNuit',(.016,.055,.115),.16,.15,1.)


def ruban(f,P,l,mat,M=None,ep=.7,torsion=0.,ref=(0,0,1)):
    """Bande d'étoffe plate le long d'une ligne."""
    return f.balayer(lisse(trois(P),12),l,mat,ep=ep,section=[(-1,0),(-.9,1),(.9,1),(1,0),(.9,-1),(-.9,-1)],torsion=torsion,ref=ref,M=M,angle=60)


@recette('iron_suture')
def _(f):
    """Deux demi-lames de fer recousues par une fibre ; garde en aiguille courbe."""
    f.lame([(0,-6),(0,120)],((0,14.5),(.70,14.5),(.80,13.6),(.90,8.5),(1,.3)),((0,4.4),(.8,3.8),(1,.4)),f.acier,f.fil,'losange')
    f.lame([(0,-4),(0,96)],((0,1.9),(.9,1.7),(1,.2)),4.75,f.fer,section='plate')
    f.couture([(0,4),(0,94)],fibre(f),pas=13,long=7.6,r=1.9,M=T(0,0,4.3),biais=2.4)
    g=lisse([(-37,4),(-26,-6),(0,-9.5),(24,-6.5),(41,7)],10)
    f.balayer(g,((0,.6),(.25,4.6),(.5,5.6),(.8,4.6),(.93,4.2),(1,3.)),f.fer,ep=((0,.6),(.3,5.),(.5,6.),(1,2.6)))
    f.bague(42,9.5,0,4.2,1.7,f.fer,axe='z')
    f.tourner([(4.8,-46),(5.6,-38),(5.4,-24),(5.8,-11)],f.cuir())
    f.ligature(-45,-13,5.7,fibre(f),1.7)
    f.tourner([(.1,-61),(5.5,-60),(8.4,-55.5),(8.2,-51),(5.6,-46.5),(5.,-44)],f.fer,8,angle=20)
    return pose_arme(44,30,-12)


@recette('dawn_blade')
def _(f):
    """Épée droite de garde du quai ; un soleil levant de laiton sort de la garde."""
    f.lame([(0,-4),(0,122)],((0,11.5),(.55,12.5),(.84,14.5),(.93,9.5),(1,.4)),((0,4.6),(.8,3.6),(1,.4)),f.acier,f.fil,'evidee')
    d=[]
    for i in range(9):
        a=math.radians(180*i/8);r=30 if i%2==0 else 23.5
        for da,q in ((-7.5,17.5),(0,r),(7.5,17.5)):
            b=np.clip(a+math.radians(da),-.05,math.pi+.05);d.append((q*math.cos(b),q*math.sin(b)))
    f.plaque(np.array(d+[(-18,-3),(18,-3)]),lambda q,x,y:np.minimum(q*.9,2.6)+2.6,f.laiton,M=T(0,-5,0),pas=1.8,chant=.5,angle=18)
    f.plaque(ovale(15,15,40,a0=0,a1=180),lambda q,x,y:4.6+np.sqrt(np.clip(225-x*x-y*y,0,None))*.30,f.or_vif,M=T(0,-5,0),pas=1.8,chant=.6)
    f.balayer([(-31,-8,0),(-20,-7.5,0),(0,-7,0),(20,-7.5,0),(31,-8,0)],((0,3.4),(.12,3.),(.5,4.4),(.88,3.),(1,3.4)),f.laiton,ep=((0,3.6),(.5,6.),(1,3.6)),n=30)
    for s in (1,-1):f.boule(s*32,-8,0,4.6,f.laiton)
    f.tourner([(5.,-44),(6.2,-34),(5.4,-22),(5.8,-11)],f.cuir_rouge)
    f.ligature(-43,-13,((0,5.3),(.33,6.3),(.7,5.7),(1,6.)),f.laiton,.75,tours=6.5)
    f.tourner([(.1,-60),(6,-59),(8.6,-54),(7.4,-49),(5.4,-46),(5,-43)],f.laiton,40)
    return pose_arme(43,-26,-12)


@recette('phoenix_saber')
def _(f):
    """Sabre courbe au dos plumé, garde en aile de laiton, braise de garde au pommeau."""
    ax=lisse([(-4,-6),(-8,30),(-2,66),(16,98),(38,118)],14)
    trempe=f.trempe('Recuit',(.50,.47,.50),(1.,.30,.055),(.07,.028,.030),10,120,rug=.24,grain=.12,brosse=.9,relief=.05)
    n=120
    f.lame(ax,((0,9),(.5,11),(.78,13.),(.92,8),(1,.3)),((0,4.2),(.8,3.2),(1,.4)),trempe,f.verre('FilBraise',(.80,.16,.02),(1.,.66,.22),1.3),'dos',n=n,
           larg2=lambda t:float(np.interp(t,(0,.4,.75,.95,1),(8,8,9.5,5,.3))+ (6.5*abs(math.sin((t-.38)*math.pi/.11))**.7*(1-t)**.35 if .38<t<.9 else 0)))
    aile=f.laiton
    for i,(L,a) in enumerate(((50,54),(44,76),(36,100))):
        f.plume(L,11,aile,f.or_vif,M=T(4,-10,3.2-i*1.6)@Rz(-a),courbe=-.16,fentes=3,graine=i+2)
    f.plume(30,9,aile,f.or_vif,M=T(-4,-10,2)@Rz(62),courbe=.2,fentes=2,graine=8)
    f.balayer(lisse([(6,-9,0),(24,-16,0),(27,-34,0),(16,-50,0),(3,-55,0)],10),((0,3.4),(.5,2.6),(1,2.8)),aile)
    f.tourner([(9,-13),(10,-10),(8.6,-6),(7,-3)],aile,48)
    f.tourner([(5,-48),(6.4,-36),(5.6,-24),(6.2,-12)],f.cuir_rouge)
    f.ligature(-47,-14,((0,5.3),(.33,6.5),(.7,5.8),(1,6.3)),f.or_vif,.8,tours=6)
    f.boule(0,-56,0,7.4,f.verre('Braise',(.62,.055,.008),(1.,.62,.16),1.5))
    f.bague(0,-51,0,6.4,1.6,aile);
    return pose_arme(40,22,-12)


@recette('seam_cleaver')
def _(f):
    """Un découd-vite géant : longue pointe, courte pointe à bille rouge, gorge tranchante."""
    c=np.vstack([lisse([(-15,-4),(-17,30),(-16,64),(-19,92),(-12,122)],8),lisse([(-12,122),(0,104),(3,88),(1,78)],8)[1:],
                 lisse([(1,78),(9,70),(17,82),(20,94)],8)[1:],lisse([(20,94),(27,90),(27,72),(24,44),(17,20),(15,-4)],8)[1:]])
    f.plaque(c,lambda d,x,y:np.minimum(d*.80,4.4),[f.metal('AcierPrune',(.70,.62,.86),(.16,.13,.25),(.018,.014,.040),.25,.11,.9,.06),f.fil],pas=2.,chant=.25,retraits=(5.5,),angle=17,zone=lambda d,x,y:(d<5.4)*1)
    f.boule(22.5,97,0,6.6,f.rubis);f.bague(23,91,0,4.6,1.5,f.or_vif)
    P=lisse([(-6,6,5.6),(-3,30,5.6),(1,52,5.6),(0,70,5.6)],10)
    f.couture(P,f.or_vif,pas=9.5,long=5.4,r=1.35,croix=True,biais=3.4)
    fil=soie_rouge(f)
    f.balayer(lisse([(0,72,5),(6,84,8),(2,100,10),(14,112,8),(6,122,6),(18,130,5)],12),((0,1.5),(1,.7)),fil,cote=8)
    f.masque(12,15,f.ivoire_poli,M=T(0,-9,7.2),creux=f.encre)
    f.masque(12,15,f.ivoire_poli,M=T(0,-9,-7.2)@Ry(180))
    for s in (1,-1):f.balayer(lisse([(s*8,-9,0),(s*21,-11,0),(s*31,-3,0),(s*30,8,0)],10),((0,5),(.6,3.8),(1,.6)),f.or_vif)
    f.tourner([(5.2,-52),(6.6,-42),(5.8,-30),(6.2,-18)],f.cuir_noir)
    f.ligature(-51,-24,((0,5.5),(.4,6.7),(1,6.2)),f.or_vif,.8,tours=5,croise=True)
    f.tourner([(.1,-68),(5,-67),(8.6,-61),(8.4,-56),(5.6,-52),(5,-50)],f.or_vif,6,angle=20)
    return pose_arme(42,24,-12)


@recette('oath_needle')
def _(f):
    """Une aiguille de deux coudées : le chas sert de garde, sept promesses y sont nouées."""
    f.tourner([(6.4,-4),(8.,10),(7.8,36),(6.2,72),(3.4,102),(.1,122)],f.argent,8,angle=18)
    q=np.linspace(0,1,110);rr=np.interp(q,(0,.4,1),(9.2,8.6,4.6))
    f.balayer(np.stack([rr*np.sin(q*17),6+q*86,rr*np.cos(q*17)],1),((0,2.2),(1,1.2)),soie_rouge(f),cote=8)
    # le chas : un grand anneau allongé
    o=ovale(19,27,60)
    f.balayer(trois(o),4.6,f.or_vif,ep=4.2,ferme=True,M=T(0,-28,0))
    f.balayer(trois(o*.80),1.2,f.jade,ferme=True,M=T(0,-28,1.5))
    f.tourner([(5.5,-6),(9.5,-4),(10,0),(8,3),(6.4,9)],f.or_vif,8,angle=20)
    f.facettes(5.6,4,3,f.cristal_jade,8,M=T(0,-1,8.4))
    # le nœud de soie et les sept sceaux
    fil=soie_rouge(f)
    for s in (1,-1):
        ruban(f,[(0,-22,4),(s*13,-13,8),(s*25,-19,6),(s*17,-29,7),(0,-25,6)],4.2,fil,torsion=50*s)
    f.boule(0,-24,6,5.8,fil,(1,.9,.8))
    cire=f.cire
    for i in range(7):
        a=(i-3)/3
        x,y=a*33,-66+abs(a)**1.6*17+(4 if i%2 else -6)
        f.balayer(lisse([(0,-26,5),(a*15,-38,7),(x,y+7,4)],8),1.1,fil,cote=8)
        b=ovale(6.3,6.3,26);b*=1+.05*np.sin(np.linspace(0,30,26))[:,None]
        f.plaque(b,lambda d,x,y:np.minimum(d,1.6)+.9*np.cos(np.hypot(x,y)*1.5),cire if i!=3 else f.or_vif,M=T(x,y,4)@Rx(8*(i%3-1))@Ry(a*25),pas=1.,chant=.7)
    f.tourner([(5.4,-66),(6.,-58),(5.4,-53)],f.or_vif,20,M=T(0,0,0))
    f.boule(0,-70,0,6.4,f.jade)
    return pose_arme(43,18,-10)


@recette('thirteenth_stitch',halo=1.1)
def _(f):
    """Lame fendue de part en part, tenue par treize points de lumière ; le treizième n'est pas serré."""
    nuit=f.metal('AcierNuit',(.34,.52,.86),(.030,.060,.155),(.004,.007,.024),.30,.11,.9,.05)
    lum=f.lueur((1.,.50,.10),3.2)
    zig=lambda y:1.8*np.sin(y*.21)
    ys=np.linspace(-6,128,60)
    for s in (1,-1):
        ext=np.array([(s*float(np.interp(y,(-6,20,70,100,118,128),(13,17,14,17,11,4 if s>0 else 2))),y) for y in ys])
        inn=np.array([(zig(y)+s*(2.1+.020*max(0,y)+(3.2*max(0,(y-96)/32)**1.4)),y) for y in ys])
        if s>0:ext[-1]=(8.5,130)
        else:ext[-1]=(-7.5,121)
        c=np.vstack([ext,inn[::-1]])
        f.plaque(c,lambda d,x,y:np.minimum(d*.75,3.9),[nuit,f.fil],pas=2.1,chant=.2,retraits=(3.2,),angle=16,zone=lambda d,x,y:((d<3.1)&(np.abs(x)>7))*1)
    f.balayer(np.stack([zig(ys[:-9]),ys[:-9],0*ys[:-9]],1),((0,2.2),(1,1.6)),f.lueur((1.,.50,.12),3.),cote=8)
    for i in range(12):
        y=3+i*8.6
        k=1 if i%2 else -1
        q=[(-9.4+zig(y),y-k*2.6,3.2),(-4,y-k*1.2,6.6),(4,y+k*1.2,6.6),(9.4+zig(y),y+k*2.6,3.2)]
        f.balayer(lisse(q,5),((0,1.),(.5,1.9),(1,1.)),lum,cote=8)
    f.balayer(lisse([(-8,108,4),(2,113,9),(15,112,9),(27,120,6),(24,134,4),(12,133,5),(16,121,8),(34,112,7),(47,118,4)],10),((0,1.3),(.4,1.8),(1,.4)),lum,cote=8)
    # garde : deux croissants d'or dos à dos, nacre et rubis
    for s in (1,-1):
        c=np.vstack([lisse([(s*5,2),(s*22,-4),(s*37,4),(s*46,24)],10),lisse([(s*46,24),(s*42,-4),(s*26,-19),(s*5,-16)],10)[1:]])
        f.plaque(c,lambda d,x,y:np.minimum(d*.9,4.2)+1.,f.or_vif,pas=1.8,chant=.6,angle=20)
        f.plaque(np.array([(s*(10+u*24),-6.6+q*(3.4*math.sin(math.pi*u)**.6)-1.*u+u*u*6) for u,q in [(k/12,1) for k in range(13)]+[(k/12,-1) for k in range(12,-1,-1)]]),lambda d,x,y:np.minimum(d,1.5)+5.4,f.nacre,pas=1.6,chant=.2)
        f.balayer(lisse([(s*12,-15,2),(s*20,-26,2),(s*12,-33,2),(s*9,-25,2)],8),((0,2.4),(1,.6)),f.or_vif)
    f.plaque([(0,16),(11,-2),(9,-16),(0,-24),(-9,-16),(-11,-2)],lambda d,x,y:np.minimum(d*.9,3.4)+3.8,f.or_vif,pas=1.8,chant=.6,angle=18)
    f.facettes(6.6,4,4,f.rubis,8,M=T(0,-4,7.8))
    f.tourner([(5.2,-58),(6.6,-46),(5.8,-34),(6.4,-20)],f.cuir_bleu)
    f.ligature(-57,-24,((0,5.5),(.35,6.8),(1,6.3)),f.or_vif,.9,tours=6,croise=True)
    f.tourner([(5,-58),(8,-60),(6,-63),(8.6,-67),(7,-73),(.1,-78)],f.or_vif,8,angle=20)
    f.balayer(lisse([(0,-68,8),(3,-78,12),(-2,-90,11)],8),1.1,lum,cote=8)
    return pose_arme(43,20,-10)


@recette('flue_saber')
def _(f):
    """Sabre de tôle rouillée ; le tranchant est du verre de fourneau, le dos porte trois évents."""
    ax=lisse([(0,-8),(-3,30),(2,68),(16,102),(30,120)],14)
    f.lame(ax,((0,3),(.8,4),(.95,3),(1,.4)),((0,4.4),(.8,3.6),(1,.5)),f.rouille,section='plate',larg2=((0,12),(.55,12.5),(.85,10),(1,.4)))
    q=etaler(ax,60);t=np.gradient(q,axis=0);t/=np.linalg.norm(t,axis=1)[:,None];no=np.stack([t[:,1],-t[:,0]],1)
    f.lame(q+no*6.5,((0,7.5),(.6,9.5),(.9,7),(1,.3)),((0,3.4),(.7,3.),(1,.4)),f.verre_four,section='fine',larg2=((0,3),(1,.3)))
    f.balayer(trois(q[2:-4]+no[2:-4]*3.4,3.6),((0,1.6),(1,.8)),f.fer,cote=8)
    for k in (12,25,38):
        p=q[k]-no[k]*9;d=-no[k]*.85+t[k]*.55;d/=np.linalg.norm(d)
        a=np.array([*p,0]);b=np.array([*(p+d*17),0])
        f.balayer([a,a+(b-a)*.72],5.,f.fer,n=6);f.balayer([a+(b-a)*.66,b],6.4,f.fer,n=4)
        f.balayer([b-(b-a)*.05,b+(b-a)*.012],4.6,f.lueur((1.,.32,.05),4.),n=2)
        f.boule(*(q[k]-no[k]*4),4.2,2.,f.laiton)
    # garde à barreaux, boulonnée
    f.plaque(ovale(17,11,40),lambda d,x,y:np.minimum(d,2.2)+2.4,f.fer,M=T(0,-12,0)@Rx(90),pas=2.4,chant=.8)
    for z in (-6,0,6):f.balayer(lisse([(12,-12,z),(27,-20,z*1.6),(27,-42,z*1.5),(6,-60,z*.5)],10),((0,2.6),(1,2.2)),f.fer)
    f.balayer(lisse([(26.6,-30,-11),(29,-30,0),(26.6,-30,11)],8),1.9,f.rouille)
    f.tourner([(5.2,-56),(6.6,-44),(5.8,-30),(6.2,-15)],f.cuir_noir);f.ligature(-54,-18,((0,5.6),(.35,6.8),(1,6.2)),f.cuir(),1.9)
    f.tourner([(.1,-70),(6,-69),(8.5,-64),(8.5,-59),(5.6,-55)],f.fer,6,angle=20)
    return pose_arme(42,22,-12)


@recette('idem_blade')
def _(f):
    """Deux fois la même lame : la première est d'acier, la seconde n'est que sa copie, à l'encre."""
    encre=f.metal('Copie',(.52,.42,.92),(.055,.040,.12),(.005,.004,.014),.18,.10,.9,.04)
    profil_=((0,6.5),(.14,9),(.25,6.8),(.72,8.4),(.88,6.4),(1,.3))
    f.lame([(13,-2),(13,116)],profil_,((0,3.8),(.85,3.),(1,.4)),f.acier,f.fil,'evidee')
    f.lame([(-13,-2),(-13,116)],profil_,((0,3.8),(.85,3.),(1,.4)),encre,f.lueur((.42,.24,1.),2.2),'evidee')
    # signes de répétition, incrustés
    for y in (18,31,44,57,70,83):
        for d in (-1.9,1.9):
            f.balayer([(13+d+.8,y+3,3.2),(13+d-.8,y-3,3.2)],((0,1.15),(1,.5)),f.encre,n=6,cote=8)
            f.balayer([(-13+d+.8,y+3,3.2),(-13+d-.8,y-3,3.2)],((0,1.15),(1,.5)),f.lueur((.62,.48,1.),4.),n=6,cote=8)
    # garde : un registre ouvert
    for s in (1,-1):
        page=np.array([(0,0),(s*12,3.5),(s*27,2.5),(s*33,-1),(s*33,-15),(s*26,-12.5),(s*12,-11.5),(0,-15)],float)
        f.plaque(page,lambda d,x,y:3.6+.8*np.sin(np.abs(x)*.19),f.papier,M=T(0,2,0),pas=2.2,chant=1.2)
        f.plaque(page*np.array((1.06,1.12))+np.array((0,.6)),lambda d,x,y:2.2+0*x,f.cuir_rouge,M=T(0,2,0),pas=2.6,chant=.8)
        f.plaque([(s*28,4),(s*36,4),(s*36,-4)],lambda d,x,y:np.minimum(d,1)+4.6,f.or_vif,M=T(0,1,0),pas=1.6,chant=.5)
        for k in range(4):f.balayer([(s*7,-1.2-k*2.7,5.),(s*24,-.6-k*2.7,5.)],.62,f.encre if s>0 else f.lueur((.45,.28,1.),1.5),n=8,cote=6)
    f.balayer([(0,6,0),(0,-17,0)],5.6,f.or_vif,n=10)
    f.tourner([(5.2,-50),(6.4,-40),(5.6,-28),(6.2,-15)],f.cuir_noir);f.ligature(-49,-17,((0,5.5),(.35,6.6),(1,6.2)),f.argent,.8,tours=7,croise=True)
    for s in (1,-1):f.boule(s*5.2,-57,0,6.2,f.or_vif if s>0 else encre)
    return pose_arme(43,18,-10)


@recette('last_turn',halo=1.1)
def _(f):
    """La lame fait elle-même son dernier tour, autour d'un axe de lumière ; garde en rouage arrêté."""
    n=170;t=np.linspace(0,1,n)
    lum=f.lueur((1.,.16,.07),4.)
    for d in (0,180):
        a=np.radians(d+t*500);R=np.interp(t,(0,.1,.72,1),(10,18,16,.2))
        y=-2+t*112
        P=np.stack([R*np.sin(a)*.62,y,R*np.cos(a)*.62],1)
        # ruban d'acier : bord extérieur tranchant
        V=[];F=[];I=[]
        for i in range(n):
            u=np.array((math.sin(a[i]),0,math.cos(a[i])))
            e=np.interp(t[i],(0,.9,1),(3.6,2.4,.2))
            c=np.array((0,y[i],0))
            V+=[c+u*(R[i]*.22)+np.array((0,e,0)),c+u*(R[i]*.75)+np.array((0,e*1.1,0)),c+u*R[i]*1.12,c+u*(R[i]*.75)-np.array((0,e*1.1,0)),c+u*(R[i]*.22)-np.array((0,e,0))]
        for i in range(n-1):
            for q in range(5):
                p=(q+1)%5;F.append((i*5+q,(i+1)*5+q,(i+1)*5+p,i*5+p));I.append(1 if q in (1,2) else 0)
        f.maille(V,F,[f.metal('AcierGrenat',(1.,.72,.66),(.38,.10,.10),(.040,.006,.012),.22,.11,.9,.05) if d else f.acier,f.fil],None,24,I)
    f.balayer([(0,-6,0),(0,60,0),(0,110,0)],((0,3.2),(.8,2.4),(1,.3)),lum,cote=10,n=30)
    f.tourner([(.1,124),(2.2,114),(4.2,108),(.6,100)],f.or_vif,8,angle=20)
    # rouage
    c=[]
    for i in range(12):
        for da,r in ((-9,22),(-7,28.5),(5,28.5),(7,22)):
            x=math.radians(i*30+da);c.append((r*math.cos(x),r*math.sin(x)))
    M=T(0,-15,0)
    trous=[np.array([(q*math.cos(math.radians(x)),q*math.sin(math.radians(x))) for q,x in [(17,b+6),(17,b+30),(17,b+54),(9,b+48),(9,b+12)]]) for b in range(0,360,60)]
    f.plaque(c,lambda d,x,y:np.minimum(d,1.8)+2.4,f.or_vif,M,pas=1.7,chant=.7,trous=trous,angle=20)
    f.bague(0,-15,0,20,1.5,f.or_vif,axe='z',ep=5.4)
    f.plaque(ovale(8.4,8.4,36),lambda d,x,y:np.minimum(d*.8,2.4)+4.6,f.or_vif,M,pas=1.7,chant=.6)
    f.facettes(5.6,3.4,4,f.rubis,8,M=T(0,-15,8.2))
    for a,L in ((58,21),(-28,15)):f.lame([(0,0),(0,L)],((0,1.8),(.7,2.4),(1,.2)),1.2,lum,M=M@T(0,0,7)@Rz(-a),n=20)
    f.tourner([(5.2,-76),(6.6,-64),(5.8,-54),(6.4,-43)],f.cuir_rouge);f.ligature(-75,-45,((0,5.5),(.35,6.8),(1,6.4)),f.or_vif,.9,tours=6)
    # l'anneau de clé, au pommeau
    f.bague(0,-86,0,7.2,2.4,f.or_vif,axe='z');f.tourner([(5,-80),(7.6,-78),(5.4,-74)],f.or_vif,24)
    f.pampille(0,-93,0,26,9,soie_rouge(f))
    return pose_arme(43,16,-10)


@recette('sap_dagger')
def _(f):
    """Lame de sève figée, dans une griffe de fer ; une goutte perle à la pointe."""
    ax=lisse([(0,-2),(4,30),(-3,58),(6,90)],16)
    f.lame(ax,((0,14),(.18,19),(.5,15),(.8,9.5),(1,.4)),((0,6),(.4,6.4),(1,.6)),f.ambre,None,'fine',larg2=((0,14),(.2,16),(.5,17),(.8,8),(1,.4)),angle=16)
    f.lame(ax,((0,3.6),(.7,2.4),(.93,.3),(1,.1)),((0,7.8),(.6,6.8),(1,.5)),f.fer,section='losange')
    for s in (1,-1):
        f.balayer(lisse([(s*7,-10,0),(s*20,-4,0),(s*25,12,1),(s*17,27,3)],10),((0,5),(.5,4),(1,.4)),f.fer)
        f.balayer(lisse([(s*4,-8,5),(s*9,6,7.5),(s*4,20,8)],10),((0,2.8),(1,.3)),f.fer)
    f.tourner([(5,-14),(11,-12),(12.5,-7),(9,-3),(6,-1)],f.laiton,10,angle=20)
    f.tourner([(5.4,-46),(7,-34),(6.2,-22),(6.6,-13)],f.cuir_vert)
    f.ligature(-45,-15,((0,5.7),(.35,7.2),(.7,6.5),(1,6.8)),fibre(f),1.5,tours=6)
    f.boule(0,-56,0,9.5,f.ambre)
    for a in range(4):f.balayer(lisse([(0,-45,6.2),(0,-52,10),(0,-61,8.2),(0,-66,1.5)],8),((0,2.1),(1,.7)),f.laiton,M=Ry(45+90*a))
    f.boule(6.5,96,0,2.8,f.ambre,(1,1.5,1))
    return pose_arme(40,24,-12)

# — Haches —

STRATES=((0.,(.16,.045,.028)),(.14,(.62,.19,.065)),(.28,(.95,.74,.46)),(.40,(.93,.62,.28)),(.52,(.36,.13,.07)),(.64,(.07,.24,.26)),(.76,(.16,.42,.42)),(.88,(.80,.50,.24)),(1.,(.16,.045,.028)))


def manche(f,bois,y0=-96,y1=56,r=5.2,cintre=3.,serre=None,lien=None,ferrure=None,y_lien=(-80,-46),pommeau=True):
    P=lisse([(cintre*.8,y0),(0,(y0+y1)*.5-14),(-cintre*.6,(y0+y1)*.5+22),(0,y1)],14)
    f.balayer(P,((0,r*1.02),(.45,r*.92),(.9,r*1.1),(1,r)),bois,ep=((0,r*1.15),(1,r*1.2)))
    if lien:f.ligature(*y_lien,r*1.12,lien,2.,M=T(cintre*.55,0,0))
    if ferrure and pommeau:f.tourner([(.1,y0-11),(r,y0-9),(r*1.65,y0-3),(r*1.55,y0+3),(r*1.15,y0+7)],ferrure,8,angle=20,M=T(cintre*.8,0,0))
    return P


@recette('tide_axe')
def _(f):
    """Fer en vague qui déferle ; tôle de quille au talon, manche encordé."""
    c=np.vstack([lisse([(4,46),(22,50),(42,64),(66,66),(80,48),(78,30),(68,22),(60,28),(63,37),(57,41)],10),
                 lisse([(57,41),(48,33),(50,18),(58,2),(62,-20),(54,-38)],10)[1:],lisse([(54,-38),(42,-16),(24,2),(4,8)],10)[1:]])
    fond=f.metal('AcierMarin',(.62,.82,.88),(.13,.26,.32),(.012,.034,.052),.32,.11,.7,.08)
    creux_=[lisse(p,10) for p in ([(12,38),(34,46),(54,55),(70,46)],[(14,29),(34,33),(46,43)],[(14,20),(32,18),(46,4),(54,-14)])]
    def h(d,x,y):
        g=distance(x,y,creux_)
        return np.minimum(d*.62,5.2)-1.7*np.exp(-(g/1.7)**2)*(d>4)
    f.plaque(c,h,[fond,f.fil],pas=1.5,chant=.25,retraits=(5.,),angle=20,zone=lambda d,x,y:((d<4.8)&(x>44))*1)
    talon=np.array([(-9,48),(9,51),(17,40),(17,14),(9,4),(-9,7),(-17,18),(-17,37)],float)
    f.plaque(talon,lambda d,x,y:np.minimum(d*1.1,2.6)+5.6-1.6*np.exp(-((d-5.5)/1.)**2),f.airain,pas=1.7,chant=.8,angle=20)
    for q in (volute(-1,28,9,2.2,200,-1.35),):f.balayer(trois(q,8.6),((0,.6),(.4,1.8),(1,1.)),f.laiton,cote=8)
    for x,y in ((-10,17),(-10,38),(11,16),(11,40)):f.boule(x,y,8.6,2.3,f.laiton,(1,1,.7))
    manche(f,f.bois(),r=5.4)
    f.ligature(-4,4,6.2,fibre(f),2.);f.ligature(-84,-40,6.,fibre(f),2.1,M=T(1.6,0,0))
    f.boule(2.4,-99,0,7.4,f.bois())
    return pose_arme(38,-20,-12)


@recette('keel_axe')
def _(f):
    """Une étrave miniature : bordé de bois, quille de cuivre rivetée, tranchant long et barbu."""
    dos=lisse([(-16,30),(2,42),(30,48),(58,58)],10);bas=lisse([(70,-52),(54,-30),(34,-6),(16,4),(-16,8)],10)
    tr=lisse([(58,58),(74,28),(78,-10),(70,-52)],12)
    c=np.vstack([dos,tr[1:],bas[1:]])
    lignes=[lisse([(-10,32-k*6),(24,34-k*11),(66,30-k*20)],10) for k in range(5)]
    bord=f.bois('Borde',(.46,.21,.075),(.085,.030,.012),axe=(.09,1.4,1.4))
    def h(d,x,y):
        g=distance(x,y,lignes)
        return np.minimum(d*.8,6.6)-1.6*np.exp(-(g/1.1)**2)
    f.plaque(c*np.array((.93,.95)),h,bord,pas=1.6,chant=.6,angle=24)
    # quille de cuivre : le tranchant
    ext=np.vstack([tr+np.array((5,0)),(tr*np.array((.80,.92))+np.array((1,0)))[::-1]])
    f.plaque(ext,lambda d,x,y:np.where(x>0,np.minimum(d*.75,7.6),0)*1.,[f.vert_de_gris,f.metal('CuivreVif',(1.,.70,.45),(.72,.30,.12),(.11,.026,.010),.24,.12,.6,.06)],pas=1.9,chant=.5,retraits=(4.5,),angle=22,zone=lambda d,x,y:((d<4.4)&(x>69-np.abs(y-8)*.16))*1)
    q=etaler(tr*np.array((.86,.94))+np.array((2.5,0)),9)
    for x,y in q:f.boule(x,y,8.,2.2,f.laiton,(1,1,.7));f.boule(x,y,-8.,2.2,f.laiton,(1,1,.7))
    f.balayer(trois(dos*np.array((.96,1.)),0),((0,3.6),(1,3.)),f.vert_de_gris,ep=5.2)
    f.balayer(trois(bas*np.array((.94,.97)),0),((0,3.),(1,3.6)),f.vert_de_gris,ep=5.2)
    manche(f,f.bois_noir,r=5.6,cintre=7,y1=50,lien=f.cuir_bleu,ferrure=f.vert_de_gris)
    f.tourner([(7.4,-2),(9.4,0),(9.4,7),(7.4,9)],f.vert_de_gris,8,angle=20);f.tourner([(7.4,32),(9.4,34),(9.4,44),(5,50),(.1,52)],f.vert_de_gris,8,angle=20)
    return pose_arme(36,-22,-12)


@recette('strata_axe')
def _(f):
    """Tranche de roche feuilletée, sertie de plaques de mue ; un éclat d'écho au cœur."""
    roche=f.pierre('Strates',(.80,.62,.40),(.12,.060,.045),STRATES,axe='X',pas=.0135,tord=2.2,relief=.9)
    c=np.vstack([lisse([(6,44),(26,49),(48,66),(63,84)],8),lisse([(63,84),(78,52),(80,20),(71,-12),(55,-34)],10)[1:],lisse([(55,-34),(38,-6),(22,6),(6,10)],8)[1:-1],[(6,10)]])
    r=np.random.default_rng(4)
    c[1:-1]+=r.normal(0,.5,(len(c)-2,2))
    def h(d,x,y):
        g=np.floor((x+3.5*np.sin(y*.07)+(y-20)**2*.0016)/9.)
        marche=2.3*np.sin(g*2.4)+1.4*np.sin(g*5.1)
        return np.clip((8.5+marche)*np.minimum(1,d/3.),0,None)*np.clip(1.25-(x-10)/88,.12,1.2)
    f.plaque(c,h,roche,pas=1.7,chant=.3,angle=24,retraits=(3,))
    c2=np.array([(-6,42),(-22,49),(-37,38),(-33,25),(-40,13),(-20,9),(-6,12)],float)
    f.plaque(c2,lambda d,x,y:np.minimum(d*1.2,8.)+.8*np.sin(x*.7),roche,pas=2.,chant=.6,angle=22)
    manche(f,f.bois_noir,r=5.4,lien=f.cuir_rouge,ferrure=f.or_vif,y1=52)
    for y in (6,48):f.tourner([(8.6,y-4.6),(10.4,y-3.4),(10.4,y+3.4),(8.6,y+4.6)],f.or_vif,8,angle=20,M=Ech(1,1,1.25))
    f.plaque([(-10,8),(10,8),(14,27),(10,46),(0,56),(-10,46),(-14,27)],lambda d,x,y:np.minimum(d*.9,3.6)+9,f.lisse_mat('MueSombre',(.10,.055,.028),.3,0.,.8),pas=2.4,chant=.5)
    f.facettes(9.4,5,5,f.cristal_jade,8,M=T(0,27,12.6))
    f.bague(0,27,12.6,10,1.8,f.or_vif,axe='z')
    for x,y in ((0,45),(0,11)):f.boule(x,y,12.6,2.,f.or_vif)
    f.tourner([(5.8,54),(7.4,58),(6.,64),(2.,72),(.1,76)],f.or_vif,8,angle=20)
    return pose_arme(38,-24,-12)


@recette('faultline_axe',halo=1.05)
def _(f):
    """Double fer de basalte que la faille a fait glisser : les deux moitiés ne sont plus en face."""
    bas=f.pierre('Basalte',(.21,.20,.27),(.020,.018,.030),rug=.55,relief=.9)
    lum=f.lueur((.62,.20,1.),5.);vif=f.lueur((.92,.62,1.),7.)
    def moitie(s,dy):
        c=np.vstack([lisse([(s*5,40),(s*24,46),(s*44,64),(s*54,72)],8),lisse([(s*54,72),(s*68,44),(s*68,8),(s*52,-24)],10)[1:],lisse([(s*52,-24),(s*36,-4),(s*20,8),(s*5,12)],8)[1:]])+np.array((0,dy))
        fiss=[np.array(p)*np.array((s,1))+np.array((0,dy)) for p in ([(6,26),(18,33),(24,26),(38,36),(46,30),(66,40)],[(24,26),(34,12),(44,14),(58,-6)],[(38,36),(44,52),(54,58)])]
        f.plaque(c,lambda d,x,y:np.minimum(d*.55,7.6)+.5*np.abs(pseudo(x*.16,y*.16,0,3))-2.6*np.exp(-(distance(x,y,fiss)/1.5)**2),
                 [bas,f.metal('Obsidienne',(.86,.80,1.),(.30,.26,.42),(.03,.024,.05),.16,.12,0.,.05)],pas=1.7,chant=.3,retraits=(6.5,),angle=20,zone=lambda d,x,y:((d<6.3)&(np.abs(x)>46))*1)
        for p in fiss:
            for z in (1,-1):f.balayer(trois(etaler(p,26),z*5.9),((0,2.),(.5,1.5),(1,.4)),lum,cote=8)
    moitie(1,-9);moitie(-1,11)
    # la faille : zigzag de lumière entre les deux
    z=[(0,-18,0),(3,-6,0),(-4,6,0),(4,20,0),(-3,34,0),(4,48,0),(-1,62,0),(1,78,0)]
    f.balayer(np.array(z,float),((0,1.),(.4,4.4),(.8,3.),(1,.3)),vif,ep=((0,1.),(.4,9.),(.8,5.),(1,.3)),n=60)
    for x,y,k in ((13,70,5),(-9,86,3.4),(8,90,2.4),(-16,-22,3)):
        f.cristal(k*.8,k*3,bas,5,M=T(x,y,3)@Rz(x*3))
    for s,dy in ((1,-9),(-1,11)):
        for y in (14,38):f.balayer(lisse([(s*2,y+dy,11),(s*12,y+dy,11.5),(s*21,y+dy*1.02,8)],6),((0,2.8),(.8,2.4),(1,.6)),f.argent)
    manche(f,f.bois_noir,r=5.4,y1=6,lien=f.toile('SoieViolette',(.26,.12,.46),(.035,.012,.075),rug=.42,lustre=.8),ferrure=f.argent)
    f.tourner([(6,-24),(9.6,-21),(9.,-12),(11,-5),(8,2)],f.argent,8,angle=20)
    f.facettes(6,4,4,f.verre('Amethyste',(.16,.03,.40),(.80,.50,1.),.8),8,M=T(2.4,-100,8.6))
    return pose_arme(37,-20,-12)


@recette('mountain_sleep',halo=.9)
def _(f):
    """Un massif endormi monté sur un tronc : cimes enneigées, yeux clos, souffle d'or dans les veines."""
    cr=[(-74,-18),(-70,14),(-60,34),(-52,26),(-40,52),(-31,44),(-14,78),(-3,66),(6,84),(20,56),(29,62),(42,38),(52,46),(66,16),(74,-14)]
    b=lisse([(74,-14),(60,-26),(36,-22),(14,-30),(-14,-30),(-38,-22),(-60,-28),(-74,-18)],6)
    c=np.vstack([np.array(cr,float),b[1:-1]])
    cimes=[np.array(p,float) for p in ([(6,84),(2,54),(-8,30)],[(-14,78),(-19,50),(-30,26)],[(-40,52),(-46,24)],[(-60,34),(-62,8)],[(29,62),(28,36),(36,14)],[(52,46),(56,18)],[(20,56),(16,36)])]
    veines=[lisse(p,8) for p in ([(-66,-10),(-50,-4),(-38,-12),(-42,-14)],[(66,-8),(56,-2),(48,-12),(43,-12)],[(-60,14),(-50,6),(-43,10)],[(62,10),(52,4),(43,8)])]
    def h(d,x,y):
        g=distance(x,y,cimes)
        roc=np.minimum(d*.9,17-8*np.clip(y/80,0,1))+5.*np.clip(1-g/11,0,1)-1.8*np.abs(pseudo(x*.11,y*.11,0,5))
        visage=5.*np.exp(-((x/23)**2+((y-4)/31)**2)**2)
        nez=8.*np.exp(-(x/4.4)**2)*np.clip((22-y)/27,0,1)*(y>-8)
        ax=np.abs(np.abs(x)-12.5)
        oeil=-3.*np.exp(-((ax/9)**4+((y-8)/6.)**4))+3.6*np.exp(-((ax/7.5)**2+((y-7)/4.)**2))-3.4*np.exp(-((ax/8.5)**4+((y-4+.034*ax**2)/1.4)**2))
        arc=5.5*np.exp(-((ax/11)**4+((y-17+.030*ax**2)/3.)**2))
        bou=-3.8*np.exp(-((x/10)**4+((y+15+.012*x*x)/1.5)**2))+2.4*np.exp(-((x/8)**4+((y+19.5)/2.4)**2))
        return np.maximum(0,(roc+visage+nez+oeil+arc+bou-2.2*np.exp(-(distance(x,y,veines)/1.5)**2)))
    roche=f.pierre('Granit',(.36,.38,.44),(.036,.042,.066),relief=1.)
    neige=f.lisse_mat('Neige',(.80,.88,.97),.6,0.,.1)
    f.plaque(c,h,[roche,neige],pas=1.55,chant=1.2,angle=30,zone=lambda d,x,y:(y>40-.17*np.abs(x)+5*np.sin(x*.42)+3*np.sin(x*.93)-.05*np.abs(x))*1)
    lum=f.lueur((1.,.58,.16),4.)
    for v in veines:
        zz=h(np.full(len(v),20.),v[:,0],v[:,1])
        f.balayer(np.column_stack([v,zz+.9]),((0,.6),(.5,1.5),(1,.5)),lum,cote=8)
    for s in (1,-1):
        u=np.linspace(-8.5,8.5,18);P=np.column_stack([s*12.5+u,4-.034*u*u,0*u])
        P[:,2]=h(np.full(18,20.),P[:,0],P[:,1])+1.
        f.balayer(P,((0,.5),(.5,1.7),(1,.5)),lum,cote=8)
    # sangles d'or et tronc
    for s in (1,-1):
        P=lisse([(s*38,-24,3),(s*37,-14,17),(s*36,4,19),(s*34,20,17),(s*31,33,13)],8)
        f.balayer(P,3.4,f.or_vif,ep=1.6,ref=(0,.3,1));
        for k in (.22,.5,.78):
            q=P[int(k*(len(P)-1))];f.boule(*(q+np.array((0,0,2.))),2.3,f.jade,(1,1,.7))
    manche(f,f.bois('Tronc',(.33,.17,.075),(.050,.022,.012),relief=.8),y0=-112,r=6.8,y1=-12,lien=f.cuir_bleu,ferrure=f.or_vif,y_lien=(-96,-62))
    f.tourner([(8,-46),(11.4,-43),(10,-36),(13,-29),(9,-22)],f.or_vif,8,angle=20)
    mousse=f.toile('Mousse',(.20,.36,.075),(.025,.060,.014),trame=.9,relief=1.2)
    for x,y,k in ((-62,-20,6),(-52,-25,4.6),(47,-23,5),(57,-23,6.4),(66,-16,4)):f.boule(x,y,6,k,mousse,(1.5,.6,1.3))
    return pose_arme(30,-16,-10)


@recette('slag_axe')
def _(f):
    """Un bloc de scorie à peine refroidi, serré dans une bride de fer ; le tranchant coule encore."""
    r=np.random.default_rng(8)
    c=np.vstack([lisse([(2,46),(16,56),(30,50),(44,62),(60,60)],7),lisse([(60,60),(74,34),(74,6),(60,-26)],9)[1:],lisse([(60,-26),(48,-14),(40,-20),(26,-2),(2,6)],7)[1:]])
    c[1:-1]+=r.normal(0,.9,(len(c)-2,2))
    sc=f.pierre('Scorie',(.20,.16,.155),(.022,.016,.018),rug=.6,relief=1.6)
    puits=[(18,40,5),(33,30,7),(24,16,5),(44,46,5),(47,10,6),(36,0,4),(54,-10,4)]
    def h(d,x,y):
        z=np.minimum(d*.8,11)+2.6*pseudo(x*.15,y*.15,0,2)
        for a,b,k in puits:z=z-4.2*np.exp(-(((x-a)**2+(y-b)**2)/(k*k*.55)))
        return z*np.clip(1.5-x/62,.15,1)
    f.plaque(c,h,sc,pas=1.8,chant=.8,angle=30)
    for a,b,k in puits:
        for s in (1,-1):f.boule(a,b,s*(float(h(np.array([12.]),np.array([a]),np.array([b]))[0])-.6),k*.62,f.verre_four,(1,1,.45))
    tr=lisse([(56,62),(75,35),(76,6),(60,-29)],10)
    ext=np.vstack([tr+np.array((4,0)),np.array([(50,-14),(60,8),(59,34),(48,54)])])
    f.plaque(ext,lambda d,x,y:np.minimum(d*.62,4.2)+.4*np.sin(y*.5),f.verre_four,pas=1.8,chant=.2,angle=30)
    for x,y,L in ((66,-28,9),(57,-32,6),(72,-14,7)):f.tourner([(.1,-L),(2.,-L+2),(1.2,-L*.4),(2.2,2)],f.verre_four,16,M=T(x,y,0)@Rz(38),angle=60)
    f.plaque([(-14,0),(-4,-6),(18,0),(20,12),(20,40),(18,52),(-4,58),(-14,52)],lambda d,x,y:np.minimum(d,2.)+9.4,f.rouille,pas=2.4,chant=1.,trous=[np.array([(2,12),(12,14),(12,38),(2,40)])],angle=20)
    for x,y in ((-8,6),(-8,46),(14,5),(14,47)):f.tourner([(.1,3),(3,2.4),(3.4,0)],f.fer,6,M=T(x,y,12)@Rx(90),angle=20)
    P=[(0,-98,0),(0,60,0)]
    f.balayer(P,5.2,f.fer,n=24);f.tourner([(5.4,58),(7.4,60),(7.4,66),(4,69),(.1,69)],f.fer,6,angle=20)
    f.ligature(-86,-42,5.6,f.cuir_noir,2.6);f.bague(0,-40,0,6.4,2.2,f.rouille);f.bague(0,-88,0,6.4,2.2,f.rouille)
    f.bague(0,-106,0,7.6,2.4,f.rouille,axe='z')
    return pose_arme(38,-20,-12)


@recette('anchor_tooth',halo=.9)
def _(f):
    """La patte arrachée d'une Ancre : bec énorme, dents d'ivoire, et les souvenirs qui suintent."""
    anc=f.metal('Ancre',(.40,.55,.56),(.085,.125,.135),(.010,.018,.024),.40,.12,0.,.5,(.17,.060,.022),metal=.85)
    lum=f.lueur((.20,1.,.78),4.)
    c=np.vstack([lisse([(-2,-26),(20,-30),(44,-22),(62,-2),(72,26),(74,58)],10),lisse([(74,58),(64,42),(50,34),(36,36)],8)[1:],lisse([(36,36),(46,22),(40,4),(24,-6),(-2,-4)],9)[1:]])
    f.plaque(c,lambda d,x,y:np.minimum(d*.75,7.2)+.5*pseudo(x*.12,y*.12,0,4),[anc,f.fil],pas=1.9,chant=.4,retraits=(5,),angle=22,zone=lambda d,x,y:((d<4.8)&(x*.6-y*.75>34)|(d<4.8)&(x>58))*1)
    # dents plantées dans la gorge
    for a,b,g,L in ((22,-6,8,15),(33,0,-16,16),(41,10,-40,15),(44,22,-66,12)):
        f.tourner(lisse([(4.2,-3),(4.,3),(2.6,L*.62),(.1,L)],6),f.os,20,M=T(a,b,0)@Rz(g+18),angle=60)
    c2=np.vstack([lisse([(2,-24),(-18,-26),(-36,-12),(-44,8)],8),lisse([(-44,8),(-40,20),(-34,10),(-22,-2),(2,-6)],8)[1:]])
    f.plaque(c2,lambda d,x,y:np.minimum(d*.8,6.),anc,pas=2.,chant=.5,angle=22)
    # verge, jas et organeau
    f.balayer([(0,-104,0),(0,-14,0),(0,74,0)],((0,4.8),(.6,6.4),(1,5.)),anc,ep=((0,5.4),(.6,8),(1,5.6)),section=[(math.cos(math.radians(22.5+45*k))*1.08,math.sin(math.radians(22.5+45*k))*1.08) for k in range(8)],n=20,angle=20)
    f.balayer([(-21,62,0),(0,62,0),(21,62,0)],((0,2.8),(.5,4.4),(1,2.8)),f.or_vif,n=20)
    for s in (1,-1):f.boule(s*23,62,0,4.6,f.or_vif)
    f.bague(0,86,0,11.5,3.4,anc,axe='z')
    P=lisse([(8,94,3),(22,98,8),(34,88,12),(36,72,10),(30,58,12)],10)
    f.chaine(P,8.2,f.or_vif)
    # fentes de lumière
    for p in ([(4,-15),(18,-18),(30,-14),(44,-6),(54,8),(62,28)],[(30,-14),(36,-24)],[(54,8),(64,10)],[(-4,-15),(-18,-16),(-30,-6)]):
        for z in (1,-1):f.balayer(trois(etaler(lisse(p,6),40),z*7.4),((0,.5),(.5,1.7),(1,.4)),lum,cote=8)
    f.plaque([(-10,-30),(10,-30),(13,-15),(10,0),(-10,0),(-13,-15)],lambda d,x,y:np.minimum(d*.9,3)+7.6,f.or_vif,pas=2.,chant=.6,angle=20)
    f.facettes(7.4,4.4,4,f.cristal_jade,8,M=T(0,-15,11.4));f.bague(0,-15,11.2,7.9,1.3,f.or_vif,axe='z')
    f.ligature(-90,-48,5.8,f.cuir_noir,2.2);f.bague(0,-46,0,6.6,2.,f.or_vif)
    f.tourner([(.1,-114),(5,-112),(9,-105),(8,-98),(5.6,-94)],f.or_vif,8,angle=20)
    return pose_arme(34,-20,-10)


@recette('unpaid_watch',halo=1.)
def _(f):
    """Bardiche en croissant de lune ; huit logements pour la solde, une seule pièce, et la lanterne de garde."""
    arg=f.metal('ArgentFroid',(.86,.94,1.),(.30,.38,.47),(.030,.045,.070),.28,.11,.8,.06)
    ex=ovale(62,66,70,cx=0,cy=18,a0=-74,a1=74);inn=ovale(47,50,60,cx=-9,cy=18,a0=62,a1=-62)
    c=np.vstack([ex,inn])
    f.plaque(c,lambda d,x,y:np.minimum(d*.55,4.4),[arg,f.fil],pas=1.9,chant=.25,retraits=(5.6,),angle=18,zone=lambda d,x,y:((d<5.4)&((x/62)**2+((y-18)/66)**2>.80))*1)
    # logements : un anneau vide, un seul plein
    for k in range(8):
        a=math.radians(-49+14*k);x,y=49.5*math.cos(a)-1,18+53*math.sin(a)
        for z in (1,-1):
            f.bague(x,y,z*4.5,4.7,1.15,f.or_vif,axe='z',n=30)
            f.plaque(ovale(4,4,22),lambda d,x,y:np.zeros_like(x),f.encre,M=T(x,y,z*4.3),pas=2,chant=.3)
        if k==5:
            f.tourner([(.1,2.4),(2.6,2.2),(4.4,2.4),(4.6,0),(.1,0)],f.or_vif,30,M=T(x,y,4.4)@Rx(90),angle=20)
            f.boule(x,y,6.4,1.6,f.lueur((1.,.66,.2),3.))
    # attaches et hampe
    for y,s in ((70,1),(-34,-1)):
        f.balayer(lisse([(20,y+4*s,0),(10,y+1*s,0),(0,y-3*s,0)],8),((0,3.4),(1,4.6)),f.or_vif)
        f.tourner([(6.6,-5),(9,-3.4),(9,3.4),(6.6,5)],f.or_vif,8,M=T(0,y-3*s,0),angle=20)
    f.balayer([(0,-104,0),(0,84,0)],5.4,f.laque_rouge,n=30)
    f.tourner([(5.4,82),(8.4,85),(6.4,90),(3.2,104),(.1,112)],f.or_vif,8,angle=20)
    # la lanterne de garde, pendue dans le croissant
    f.chaine([(6,56,3),(15,50,4),(20,40,4)],5.4,f.or_vif)
    M=T(20,18,4)
    f.tourner([(.1,24),(2.4,22),(5,19),(12.5,14),(11,12.6)],f.or_vif,6,M=M,angle=20)
    f.tourner([(8.6,12.6),(9.4,0),(8.6,-12)],f.verre('Veilleuse',(.62,.20,.03),(1.,.90,.62),3.),6,M=M,angle=20)
    f.tourner([(10.8,-11),(12,-13),(8,-17),(3,-19),(.1,-23)],f.or_vif,6,M=M,angle=20)
    for k in range(6):
        a=math.radians(60*k);f.balayer([(10.4*math.sin(a),13,10.4*math.cos(a)),(10.4*math.sin(a),-12,10.4*math.cos(a))],1.1,f.or_vif,M=M,n=6,cote=8)
    # flamme de tissu
    ruban(f,[(0,76,5),(-15,70,8),(-26,56,4),(-36,48,8),(-47,32,3)],((0,3),(.4,7.5),(.8,6.5),(1,.8)),soie_rouge(f),torsion=60)
    f.ligature(-90,-52,5.8,f.cuir_noir,2.);f.bague(0,-49,0,6.8,2.,f.or_vif)
    f.tourner([(.1,-118),(4,-114),(8.6,-107),(7.4,-101),(5.6,-97)],f.or_vif,8,angle=20)
    return pose_arme(35,-18,-10)

# — Bâtons —

def hampe(f,mat,y0,y1,r=5.,noeuds=(),tors=0.,ref=None):
    """Hampe légèrement noueuse, d'axe y."""
    y=np.linspace(y0,y1,40)
    e=np.zeros_like(y)
    for a,k in noeuds:e+=k*np.exp(-((y-a)/5.)**2)
    P=np.stack([tors*np.sin((y-y0)*.055),y,tors*.6*np.cos((y-y0)*.047)],1)
    return f.balayer(P,r+e,mat,cote=16)


def virole(f,y,r,h,mat,n=8,M=None):
    f.tourner([(r*.80,y-h*.5),(r,y-h*.34),(r,y+h*.34),(r*.80,y+h*.5)],mat,n,angle=20,M=M)


def pose_baton(incline=40,roulis=16,tangage=-12):return pose_arme(incline,roulis,tangage)


@recette('echo_staff')
def _(f):
    """Bois de nervure recourbé ; sous la crosse, une goutte de sève fait vibrer deux cercles."""
    b=f.bois('Nervure',(.50,.27,.105),(.105,.042,.016),relief=.8)
    P=np.vstack([lisse([(3,-104),(-2,-70),(2,-30),(0,2),(-7,26),(-8,48)],12),volute(20,50,28,11,180,-.86,50)[1:]])
    f.balayer(P,((0,4.6),(.15,5.6),(.5,6.4),(.75,5.),(1,1.6)),b,ep=((0,5.2),(.5,7.4),(.75,5.4),(1,1.6)))
    f.balayer(lisse([(2,-34,5),(-9,-12,8),(4,10,8),(-9,30,6),(-15,46,2)],12),((0,.6),(.4,2.6),(1,.6)),b)
    c=(20,48)
    f.bague(*c,0,16.5,1.7,f.airain,axe='z',M=None);f.bague(*c,1,10.8,1.3,f.laiton,axe='z')
    f.tourner(lisse([(.1,9),(2.4,5),(5.6,-1),(4.6,-6),(.1,-8)],8),f.ambre,28,M=T(c[0],c[1],2),angle=80)
    for a in (90,210,330):
        x,y=c[0]+16.5*math.cos(math.radians(a)),c[1]+16.5*math.sin(math.radians(a))
        x2,y2=c[0]+8*math.cos(math.radians(a)),c[1]+7*math.sin(math.radians(a))
        f.balayer([(x,y,0),(x2,y2,1.5)],.8,fibre(f),n=4,cote=6)
    f.balayer([(20,76,0),(20,64,0)],1.,fibre(f),n=4,cote=6)
    f.ligature(-62,-34,6.2,fibre(f),1.8,M=T(0,0,0));f.ligature(12,20,7.4,fibre(f),1.8,M=T(-4,0,0))
    f.tourner([(.1,-112),(3.4,-109),(6,-102),(5.6,-96)],f.airain,24,M=T(3,0,0))
    # deux jeunes feuilles
    for M in (T(-9,34,4)@Rz(58),T(3,8,6)@Rz(-52)):f.plume(17,5,f.lisse_mat('Feuille',(.16,.34,.10),.45,0.,.3),b,M=M,fentes=0,courbe=.15)
    return pose_baton(38,14)


@recette('coral_staff')
def _(f):
    """Branche de corail dressée ; un bâillon de toile étouffe la gorge du bâton."""
    co=f.lisse_mat('Corail',(.80,.115,.075),.42,0.,.35,**{'Subsurface Weight':.25,'Subsurface Radius':(3.,.8,.5),'Subsurface Scale':1.2})
    r=np.random.default_rng(12)
    bouts=[]
    def branche(p,d,L,e,niv):
        q=[np.array(p,float)]
        d=np.array(d,float)
        for k in range(4):
            d=d+r.normal(0,.16,3)*np.array((1,.6,.7))+np.array((0,.10,0));d/=np.linalg.norm(d)
            q.append(q[-1]+d*L/4)
        f.balayer(lisse(q,6),((0,e),(.6,e*.80),(1,e*.66)),co,cote=12);f.boule(*q[-1],e*.80,co)
        bouts.append((q[-1],e))
        if niv<2:
            for k in range(2 if niv else 3):
                s=(-1,1,-1)[k];i=(2,3,1)[k]
                branche(q[i],(d[0]*.4+s*r.uniform(.75,1.05),.75,r.uniform(-.5,.5)),L*r.uniform(.52,.66),e*.68,niv+1)
    branche((0,8,0),(0,1,0),62,7.4,0)
    for s in (1,-1):branche((s*3,12,0),(s*.95,.62,.1),42,5.4,1)
    pol=f.lisse_mat('Polype',(1.,.74,.60),.4,0.,.3)
    for p,e in bouts:f.boule(*p,e*.42,pol,M=T(0,e*.62,e*.2))
    os_=f.bois('BoisFlotte',(.52,.42,.32),(.13,.092,.070))
    hampe(f,os_,-106,6,5.4,((-70,1.),(-28,1.2)),1.2)
    # bâillon : étoffe nouée
    t=f.lin
    for k,y in enumerate((-2,4.5,11,17)):
        P=ovale(9.6-abs(k-1.5)*.8,9.6-abs(k-1.5)*.8,40);f.balayer(np.stack([P[:,0],y+1.6*np.sin(np.linspace(0,6.28,40)+k),P[:,1]],1),3.7,t,ep=2.4,ferme=True,ref=(0,1,0))
    ruban(f,[(5,8,9),(17,2,12),(22,-14,10),(18,-28,12)],((0,2.4),(.5,5.4),(1,4.6)),t,torsion=70)
    ruban(f,[(5,7,9),(10,-6,13),(6,-20,13),(9,-38,11)],((0,2.4),(.5,5.),(1,4.)),t,torsion=-60)
    f.boule(6,8,10,4.6,t,(1,.85,.8))
    pl=f.airain;virole(f,-32,7.4,9,pl);virole(f,-78,7.2,7,pl)
    f.tourner([(.1,-116),(4,-112),(7.6,-104),(6,-97)],pl,8,angle=20)
    return pose_baton(38,8)


@recette('choir_staff')
def _(f):
    """Cinq tuyaux de laiton rangés comme un chœur ; au centre, un masque chante."""
    haut=(34,46,59,74,59,46,34)
    for k,h in enumerate(haut):
        x=(k-3)*9.7;r=4.75
        M=T(x,8+abs(k-3)*1.6,-abs(k-3)*1.2)
        f.tourner([(1.6,-8),(r,2),(r,h),(r*1.16,h+1),(r*1.16,h+4),(r*.84,h+4),(r*.78,h-6),(.1,h-6)],f.or_vif if k%2 else f.laiton,28,M=M,angle=30)
        f.plaque([(-2.6,0),(2.6,0),(2.,5.5),(0,7.5),(-2.,5.5)],lambda d,x,y:0*x,f.encre,M=M@T(0,h*.52,r+.1),pas=1.5,chant=.25)
        f.boule(0,h+3.4,0,2.8,f.lueur((.22,1.,.74),1.6),(1.2,.5,1.2),M=M)
    for y,k in ((22,1.),(37,.94)):
        b=lisse([(-36*k,y+3,1),(-34*k,y,4.6),(0,y-2,6.6),(34*k,y,4.6),(36*k,y+3,1)],10)
        f.balayer(b,((0,2.2),(.5,2.8),(1,2.2)),f.or_vif,ep=1.6)
    f.masque(11.5,15,f.ivoire_poli,M=T(0,9,10),creux=f.encre)
    f.balayer(trois(ovale(11.8,15.4,50),0),1.5,f.or_vif,ferme=True,M=T(0,9,10.4))
    f.facettes(3.6,2.4,2,f.cristal_jade,6,M=T(0,27,10))
    f.tourner([(5.4,-18),(8,-14),(10.6,-6),(9.6,4),(6,10)],f.or_vif,8,angle=20)
    hampe(f,f.bois_noir,-106,-10,5.2,((-60,.9),))
    virole(f,-34,7.2,8,f.or_vif);virole(f,-78,7.2,7,f.or_vif);f.ligature(-73,-39,5.6,soie_jade(f),1.8)
    f.tourner([(.1,-118),(3,-114),(8,-106),(6,-98)],f.or_vif,8,angle=20)
    return pose_baton(36,14)


@recette('tidal_memory',halo=1.)
def _(f):
    """Deux lames d'eau de nacre et de jade s'enroulent sans se toucher autour d'une perle."""
    eau=f.verre('EauVive',(.010,.20,.26),(.36,.92,.90),.5)
    def vague(M,k,s,ecume):
        # dos de la vague, crête qui se casse en griffes d'écume, creux
        dos=lisse([(-6,-10),(-24,2),(-37,24),(-38,48),(-25,70),(-2,80),(20,75),(35,60),(38,45)],10)
        griffes=[(38,45),(31,51),(30,42),(24,53),(21,45),(16,57),(11,50),(8,61)]
        creux_=lisse([(8,61),(-6,60),(-18,48),(-20,30),(-13,14),(4,2)],10)
        c=np.vstack([dos,np.array(griffes[1:-1],float),creux_])*np.array((s*k,k))
        l=[lisse(np.array(p,float)*np.array((s*k,k)),8) for p in ([(-10,-2),(-27,18),(-31,42),(-21,60),(0,70),(20,65)],[(-4,2),(-20,20),(-25,42),(-14,57),(2,64)])]
        f.plaque(c,lambda d,x,y:np.minimum(d*.9,5.)-1.4*np.exp(-(distance(x,y,l)/1.2)**2),[eau,f.nacre],M,pas=1.4,chant=.3,angle=34,zone=lambda d,x,y:(distance(x,y,[l[0]])<4.6)*1)
        f.balayer(trois(dos*np.array((s*k,k)),0),((0,2.2),(.6,2.),(1,.9)),f.or_vif,ep=((0,4.4),(.6,3.6),(1,1.2)),M=M,cote=10)
        for a,b,r in ecume:f.boule(s*a*k,b*k,3,r*k,f.lueur((.50,.95,1.),1.3),M=M)
    vague(T(2,10,0)@Ry(-10),1.,1,((44,38,2.6),(38,33,1.8),(48,50,1.6)))
    vague(T(6,4,3)@Ry(16)@Rz(-12),.62,-1,((44,40,2.4),(36,34,1.8)))
    perle,n=f.neuve('Perle',Roughness=.12,**{'Coat Weight':1.,'Coat Roughness':.04})
    k=n.rampe(n.calc('POWER',n.face(),1.),((.15,(.10,.30,.50)),(.45,(.52,.60,.86)),(.70,(.95,.78,.80)),(1.,(1.,.98,.92))))
    n.pose(Base_Color=k,Emission_Color=k,Emission_Strength=.75)
    f.boule(5,44,4,13.5,perle,n=48)
    f.balayer(trois(ovale(16.5,16.5,60)),1.2,f.or_vif,ferme=True,M=T(5,44,4)@Rx(68)@Ry(14))
    f.tourner([(5.4,-16),(9,-11),(12.6,0),(10,8),(6,13)],f.or_vif,10,angle=20)
    for a in range(5):f.balayer(lisse([(0,-10,9),(0,2,13.5),(0,12,11),(0,17,14)],8),((0,2.4),(1,.6)),f.or_vif,M=Ry(72*a+10))
    hampe(f,f.laque_noire,-104,-10,5.4)
    q=np.linspace(0,1,120);f.balayer(np.stack([6.2*np.sin(q*16),-94+q*76,6.2*np.cos(q*16)],1),1.3,f.or_vif,cote=8)
    virole(f,-18,8,8,f.or_vif);virole(f,-96,7.4,7,f.or_vif)
    f.tourner([(.1,-120),(2.6,-114),(6.4,-107),(5.4,-100)],f.jade,24)
    f.pampille(9,-16,8,34,9.5,f.soie_jade)
    f.balayer(lisse([(5,-11,8),(9,-11,9),(9,-16,8)],6),.9,f.or_vif,cote=8)
    return pose_baton(37,10)


@recette('eight_centuries',halo=1.05)
def _(f):
    """Une flèche de huit anneaux, un par siècle de veille ; huit lampes froides, un cœur d'horloge."""
    lum=f.lueur((.24,.66,1.),4.2);email=email_nuit(f)
    f.balayer([(0,-14,0),(0,96,0)],((0,4.2),(1,2.)),f.or_vif,n=20)
    for i in range(8):
        y=4+i*11.2;R=30-i*3.05
        f.tourner([(R*.80,y+2.),(R,y+.6),(R*1.03,y-1.),(R*.98,y-2.4),(R*.78,y-1.4),(R*.80,y+2.)],f.or_vif,64,angle=30)
        f.tourner([(R*.83,y+2.25),(R*.96,y+1.2)],email,64,angle=60)
        for a in range(4):
            x=math.radians(a*90+i*22.5+20);f.balayer([(3*math.sin(x),y,3*math.cos(x)),(R*.82,0,0) if False else (R*.82*math.sin(x),y,R*.82*math.cos(x))],1.2,f.or_vif,n=5,cote=8)
        x=math.radians(-32+i*24);p=(R*1.03*math.sin(x),y-1,R*1.03*math.cos(x))
        f.boule(*p,3.7-i*.17,lum,(1,1.25,1));f.bague(p[0],p[1]+3.4,p[2],2.,.8,f.or_vif)
        f.tourner([(3,y-4.4),(4.6,y-2.6),(3.,y-1)],f.or_vif,16)
    f.tourner([(2.4,92),(4.6,96),(2.4,100),(6,107),(4,114),(.1,126)],f.or_vif,8,angle=20)
    f.facettes(4.6,3,3,f.saphir,8,M=T(0,107,5.4))
    # base : un cadran sans aiguilles
    f.tourner([(5,-44),(8,-40),(13,-30),(17,-20),(15,-14),(8,-10)],f.or_vif,12,angle=20)
    f.plaque(ovale(11,11,40),lambda d,x,y:np.minimum(d,1.6)+.4,f.or_vif,M=T(0,-27,14)@Rx(-14),pas=1.8,chant=1.2)
    f.plaque(ovale(8.6,8.6,36),lambda d,x,y:.4+0*x,email,M=T(0,-27,15.8)@Rx(-14),pas=1.8,chant=.6)
    for k in range(8):f.boule(6.4*math.sin(k*math.pi/4),6.4*math.cos(k*math.pi/4),1.4,1.05,lum,M=T(0,-27,15.8)@Rx(-14))
    hampe(f,email,-112,-40,5.4)
    q=np.linspace(0,1,90)
    for d in (0,math.pi):f.balayer(np.stack([6.*np.sin(q*9+d),-104+q*60,6.*np.cos(q*9+d)],1),1.2,f.or_vif,cote=8)
    f.tourner([(.1,-128),(3,-122),(7.6,-113),(6,-105)],f.or_vif,8,angle=20)
    return pose_baton(36,0,-26)


@recette('lamp_staff')
def _(f):
    """Crosse de fer rouillé où pendent trois lampes en verre de fourneau, chacune à sa hauteur."""
    P=np.vstack([lisse([(0,-108),(0,-40),(0,20),(3,52),(16,76)],12),volute(31,64,20,7,140,-.92,40)[1:]])
    f.balayer(P,((0,5.),(.6,5.4),(.8,4.4),(1,1.6)),f.fer,section=[(math.cos(math.radians(22.5+45*k))*1.06,math.sin(math.radians(22.5+45*k))*1.06) for k in range(8)],angle=20)
    f.balayer(lisse([(1,30),(-14,40),(-27,36),(-31,24),(-24,18)],10),((0,3.6),(1,1.2)),f.rouille)
    f.balayer(lisse([(1,2),(-8,10),(-12,22),(-13,37)],8),((0,2.4),(1,1.6)),f.rouille)
    def lampe(x,y,k,L):
        f.chaine([(x,y+14*k+L,0),(x,y+14*k,0)],4.,f.fer,fil=.95)
        M=T(x,y,0)@Ech(k)
        f.tourner([(.1,16),(2,14.5),(3.4,12),(11,7.4),(10,6)],f.rouille,8,M=M,angle=20)
        f.tourner(lisse([(7.4,6.4),(10.4,1),(10.6,-5),(8,-11)],6),f.verre_four,8,M=M,angle=10)
        f.tourner([(9.4,-10),(10.4,-12),(7,-14.6),(2,-16),(.1,-19)],f.rouille,8,M=M,angle=20)
        for a in range(8):
            q=math.radians(22.5+45*a) if False else math.radians(45*a)
            f.balayer(lisse([(8.*math.sin(q),6.6,8.*math.cos(q)),(11.2*math.sin(q),0,11.2*math.cos(q)),(11.2*math.sin(q),-5,11.2*math.cos(q)),(8.8*math.sin(q),-11.4,8.8*math.cos(q))],5),.85,f.fer,cote=6,M=M)
    lampe(32,24,1.22,14);lampe(-24,-16,1.02,14);lampe(13,-22,.86,14)
    f.balayer(lisse([(1,0),(8,8),(15,6),(13,-1)],8),((0,2.4),(1,1.2)),f.fer)
    for y in (0,32,-30):virole(f,y,7.4,8,f.rouille,6)
    f.ligature(-78,-38,5.6,f.cuir_noir,2.3)
    f.tourner([(.1,-120),(3,-114),(7,-107),(6,-100)],f.rouille,6,angle=20)
    return pose_arme(26,-14,-6)


@recette('struck_sentence')
def _(f):
    """Une phrase déroulée sur sa hampe de laque, barrée d'un trait qui ne sèche pas."""
    hampe(f,f.laque_noire,-108,84,4.6)
    for y in (78,-34):
        f.balayer([(-6,y,0),(50,y-(0 if y>0 else 2),0)],3.4,f.laque_rouge,n=10);f.boule(51,y-(0 if y>0 else 2),0,5.,f.or_vif);f.boule(-7,y,0,4.4,f.or_vif)
        virole(f,y,7,8,f.or_vif)
    # le rouleau : une surface qui ondule
    nx,ny=36,70
    X,Y=np.meshgrid(np.linspace(6,47,nx),np.linspace(76,-34,ny))
    onde=lambda x,y:5.2*np.sin((y-20)*.052+x*.035)+2.*np.sin(y*.11)
    Z=onde(X,Y)+2
    V=np.vstack([np.column_stack([X.ravel(),Y.ravel(),Z.ravel()]),np.column_stack([X.ravel(),Y.ravel(),Z.ravel()-1.2])])
    N=nx*ny;F=[]
    for i in range(ny-1):
        for j in range(nx-1):
            a=i*nx+j;F+=[(a,a+nx,a+nx+1,a+1),(N+a,N+a+1,N+a+nx+1,N+a+nx)]
        a=i*nx;F+=[(a,N+a,N+a+nx,a+nx),(a+nx-1,a+2*nx-1,N+a+2*nx-1,N+a+nx-1)]
    f.maille(V,F,f.papier,None,60)
    sur=lambda P,e=.9:np.column_stack([np.asarray(P)[:,0],np.asarray(P)[:,1],onde(np.asarray(P)[:,0],np.asarray(P)[:,1])+2+e])
    for x in (9.5,43.5):f.balayer(sur(np.stack([np.full(40,float(x)),np.linspace(75,-33,40)],1)),1.,f.or_vif,cote=8)
    # colonnes de signes inventés
    r=np.random.default_rng(3)
    for c,x in enumerate((38,29.5,21,13.5)):
        y=68.
        while y>-20-(c==3)*-24:
            for _ in range(3):
                a=r.uniform(-3,3,2);b=a+r.uniform(-4.5,4.5,2)
                f.balayer(sur(etaler([(x+a[0],y+a[1]),(x+(a[0]+b[0])/2+r.uniform(-1,1),y+(a[1]+b[1])/2),(x+b[0],y+b[1])],7),.6),((0,1.),(.5,1.25),(1,.4)),f.encre,ep=.45,cote=8)
            y-=10.5
    # la rature
    tr=lisse([(-2,50),(12,40),(26,26),(40,10),(58,-6)],14)
    f.balayer(sur(tr,3.2),((0,.8),(.15,4.6),(.6,3.6),(1,.4)),f.lueur((1.,.05,.035),3.4),ep=1.1,cote=10)
    for x,y,k in ((60,-14,2.4),(55,-19,1.5),(-8,56,1.8),(63,-3,1.4)):f.boule(x,y,6,k,f.lueur((1.,.05,.035),3.),(1,1.3,1))
    f.tourner([(4.6,84),(7,87),(6,92),(8.6,97),(6,108),(1.6,122),(.1,130)],f.bois_noir if False else f.lisse_mat('Poil',(.045,.030,.040),.5,0.,.2),24,angle=50)
    f.tourner([(6.4,84),(8,87),(8,92),(6.6,95)],f.or_vif,8,angle=20)
    f.ligature(-84,-50,5.,soie_rouge(f),1.8);virole(f,-46,6.8,6,f.or_vif);virole(f,-88,6.8,6,f.or_vif)
    f.tourner([(.1,-118),(3,-114),(6.6,-108),(5.2,-101)],f.or_vif,8,angle=20)
    return pose_arme(24,-16,-6)


@recette('ninth_hand',halo=1.1)
def _(f):
    """Huit plumes noires, une par cité ; la neuvième, trop courte et de travers, écrit de la lumière."""
    noir=f.lisse_mat('PlumeNoire',(.035,.040,.075),.38,.1,.5)
    lum=f.lueur((1.,.80,.36),2.6);blanc=f.lisse_mat('PlumeClaire',(1.,.90,.66),.4,0.,.2,**{'Emission Color':(1.,.66,.22,1.),'Emission Strength':.9})
    for k in range(8):
        s=1 if k%2 else -1;i=k//2
        f.plume(76-i*13,10.5-i*.8,noir,f.or_vif,M=T(s*2,-22-i*5,-i*2.4-(1 if s>0 else 0))@Rz(-s*(15+i*22)),courbe=-.13*s,fentes=4,graine=k+3)
    f.plume(47,8.5,blanc,lum,M=T(5,-16,9)@Rz(-9),courbe=.30,fentes=3,graine=21)
    # le bec, d'or, fendu, pointe en haut de la diagonale
    f.tourner([(5.2,-46),(9.4,-42),(11,-32),(10,-22),(6.6,-14)],f.or_vif,10,angle=20)
    f.facettes(5.6,3.4,3,f.verre('AmbreClair',(.70,.26,.02),(1.,.86,.40),1.4),8,M=T(0,-32,11))
    hampe(f,f.laque_noire,-100,-42,5.2)
    q=np.linspace(0,1,70);f.balayer(np.stack([5.8*np.sin(q*11),-92+q*46,5.8*np.cos(q*11)],1),1.3,f.or_vif,cote=8)
    c=np.vstack([lisse([(0,-140),(4.6,-124),(8,-112),(6.4,-98)],8),lisse([(-6.4,-98),(-8,-112),(-4.6,-124),(0,-140)],8)])
    f.plaque(c,lambda d,x,y:np.minimum(d*.8,3)+1.6-2.4*np.exp(-(x/.7)**2)*(y<-112),f.or_vif,pas=1.3,chant=.4,trous=[ovale(1.9,1.9,16,0,-111)],angle=30)
    virole(f,-97,8,7,f.or_vif)
    f.boule(0,-143,0,2.8,lum,(1,1.4,1))
    # l'écriture d'enfant
    f.balayer(lisse([(0,-146,0),(-8,-150,2),(-14,-143,3),(-7,-137,3),(-13,-129,3),(-22,-134,2),(-24,-124,2),(-17,-118,2),(-25,-110,1),(-33,-116,0)],10),((0,2.),(.6,1.5),(1,.3)),lum,cote=8)
    return pose_arme(40,14,-10)

# — Cloches du nécromancien —

def cuve(r,h,ep=3.2,levre=1.16,epaule=.42,n=10,taille=.66):
    """Profil d'une cloche ouverte : dehors de haut en bas, lèvre, puis dedans."""
    d=lisse([(r*.10,h),(r*epaule,h*.985),(r*(taille-.06),h*.86),(r*taille,h*.55),(r*(taille*.5+.45),h*.22),(r*levre*.97,0)],n)
    b=lisse([(r*levre*.97,0),(r*levre,-h*.035),(r*levre*.95,-h*.07),(r*levre*.86,-h*.055)],5)
    i=lisse([(r*levre*.86,-h*.05),(r*(taille*.5+.45)-ep,h*.20),(r*taille-ep,h*.55),(r*(taille-.10)-ep,h*.82),(.2,h*.90)],n)
    return np.vstack([d,b[1:],i[1:]])


def rayon_cuve(prof,y):
    """Rayon extérieur de la cloche à la hauteur y."""
    d=prof[:len(prof)//2];o=np.argsort(d[:,1])
    return float(np.interp(y,d[o,1],d[o,0]))


@recette('name_bell')
def _(f):
    """Cloche à main de bronze ; trois noms écrits pendent à sa poignée de bois."""
    f.tourner(cuve(40,72),f.airain,96)
    for y,r in ((66,24.5),(24,30.6),(6,37)):f.bague(0,y,0,r,1.5 if y>10 else 2.2,f.airain)
    f.tourner([(4.8,70),(8.4,72),(9,77),(6,80),(7.4,84),(5,87)],f.airain,48)
    f.tourner(lisse([(5,86),(7.6,95),(6.4,108),(8.6,121),(7.2,132),(.1,136)],10),f.bois(),40)
    f.balayer([(0,64,0),(0,-6,0)],1.4,f.fer);f.boule(0,-9,0,8,f.fer)
    fil=fibre(f)
    f.ligature(88,93,6.8,fil,1.5,tours=3)
    for x,y,z,a,l in ((-31,62,24,14,1.),(-10,47,34,-6,1.15),(32,64,22,-15,.95)):
        f.balayer(lisse([(np.sign(x)*5,90,5),(x*.6,84,z*.8),(x,y+17,z)],8),.9,fil,cote=8)
        M=T(x,y,z)@Rz(a)@Ry(x*.5)@Ech(1.1)
        f.plaque([(-7*l,14),(-4,18),(4,18),(7*l,14),(7*l,-16*l),(-7*l,-16*l)],lambda d,x,y:.5+.6*np.sin(y*.16),f.papier,M,pas=2.4,chant=.35)
        for k in range(4):f.balayer(lisse([(-3.8,9.4-6*k,1.4),(-1.6,10.6-6*k,1.5),(.4,8.6-6*k,1.5),(3.8-1.8*(k%2),9.8-6*k,1.4)],5),((0,.6),(.4,1.15),(1,.5)),f.encre,cote=6,M=M)
    return Rx(16)@Rz(-15)@Ry(20)


@recette('drowned_bell')
def _(f):
    """Remontée du fond : bronze verdi, lèvre ébréchée, balanes et algue, encore pleine d'eau."""
    p=cuve(50,58,4.,1.12,.55,taille=.72)
    r=np.random.default_rng(5)
    def eb(a,t):
        k=np.exp(-((((a-5.7+np.pi)%(2*np.pi))-np.pi)/.20)**2)*np.clip(1-abs(t-.5)/.12,0,1)
        return 1-.10*k+.012*math.sin(a*5+1)
    f.tourner(p,f.vert_de_gris,120,mod=eb)
    for y,e in ((49,1.6),(43,1.2),(16,1.8)):f.bague(0,y,0,rayon_cuve(p,y),e,f.vert_de_gris)
    # deux cornes de bronze et leur anneau, à la place du manche
    for s in (1,-1):f.balayer(lisse([(s*4,54,0),(s*15,64,0),(s*15,78,0),(s*3,86,0)],10),((0,5.),(.5,4.),(1,4.6)),f.vert_de_gris)
    f.bague(0,96,0,11.5,3.1,f.fer,axe='z')
    # balanes
    os_=f.pierre('Balane',(.86,.80,.70),(.34,.27,.22),rug=.7,relief=.7)
    for a,y,k in ((-38,20,6.4),(-24,12,5.),(-30,31,4.6),(-15,22,3.6),(30,36,5.4),(41,28,4.),(24,28,3.4),(-48,11,4.2),(8,45,3.6)):
        q=math.radians(a);R=rayon_cuve(p,y)
        M=T(R*math.sin(q),y,R*math.cos(q))@Ry(a)@Rx(74)
        f.tourner([(k,-1.5),(k*.86,k*.5),(k*.50,k*.95),(k*.36,k*.92),(k*.3,k*.3),(.1,k*.25)],os_,9,M=M,angle=20)
    # algue en travers
    al=f.lisse_mat('Algue',(.075,.20,.045),.22,0.,.8)
    for a0,y0,L,g in ((52,52,64,1),(62,50,46,2),(44,50,36,3)):
        pts=[]
        for u in np.linspace(0,1,7):
            q=math.radians(a0-10*math.sin(u*4+g)-6*u);y=y0-L*u;R=max(rayon_cuve(p,max(y,1)),10)+2.2
            pts.append((R*math.sin(q),y,R*math.cos(q)))
        f.balayer(lisse(pts,10),((0,1.6),(.2,4.6),(.45,3.),(.65,4.8),(.9,3.),(1,.4)),al,ep=1.,ref=(1,0,.4),torsion=50)
    # l'eau qui déborde
    e=f.verre('EauNoyee',(.012,.17,.24),(.50,.95,1.),.55)
    f.plaque(ovale(49,49,60),lambda d,x,y:.5+.6*np.sin(np.hypot(x,y)*.4),e,M=T(0,0,0)@Rx(90),pas=4,chant=.6)
    for x,z,L in ((-30,40,24),(-22,45,13),(12,48,17),(34,36,10)):
        f.tourner(lisse([(.1,-L-3),(3.6,-L+1),(2.6,-L+7),(1.3,-L*.4),(2.6,2)],6),e,20,M=T(x,-3,z),angle=80)
    f.boule(-26,-37,42,2.6,e,(1,1.4,1))
    return Rx(14)@Rz(15)@Ry(-6)


@recette('registry_bell')
def _(f):
    """Cloche carrée habillée comme un registre : cuir, coins d'or, fermoir, sceau de cire."""
    def carre(k,y,n=4.5):
        t=np.linspace(0,2*np.pi,64,endpoint=False)
        c,s=np.cos(t),np.sin(t);r=k/(np.abs(c)**n+np.abs(s)**n)**(1/n)
        return np.stack([r*s,np.full(64,y),r*c],1)
    dehors=[(9,78),(21,76),(24,70),(25,48),(28,22),(35,4),(37,0),(35,-3)];dedans_=[(33,-2),(26,20),(22,46),(20,70),(1,72)]
    def coque(pr,mat,an=30,M=None):
        V=np.vstack([carre(max(k,.1),y) for k,y in pr]);F=[(i*64+(q+1)%64,i*64+q,(i+1)*64+q,(i+1)*64+(q+1)%64) for i in range(len(pr)-1) for q in range(64)]
        return f.maille(V,[g[::-1] for g in F],mat,M,an)
    cuir=f.cuir('Reliure',(.23,.050,.034),(.034,.007,.007),.36)
    lp=lisse(dehors[:7],6);coque(np.vstack([lp,[dehors[7]]]+[np.array(dedans_)]),[cuir])
    for y,k in ((2,36.8),(66,25.4),(24,29.)):
        P=carre(k,y);f.balayer(P,2.2 if y<10 else 1.5,f.or_vif,ferme=True,ref=(0,1,0),cote=10)
    # feuillets visibles sous le cuir : la lèvre est une tranche de papier
    for y,k in ((-3.6,34.6),(-5.8,33.6),(-8,32.6)):f.balayer(carre(k,y),1.5,f.papier,ferme=True,ref=(0,1,0),cote=8,ep=1.1)
    # coins et cartouche
    for a in (0,90,180,270):
        for y,k in ((9,33.4),(58,26)):
            f.plaque([(-9,0),(0,9),(9,0),(7,-3),(-7,-3)],lambda d,x,y:np.minimum(d,1.2)+.6,f.or_vif,M=Ry(a+45)@T(0,y,k*1.13)@(Rx(-12) if y<20 else Rx(0)),pas=1.7,chant=.6,angle=20)
    M=T(0,44,27.2)@Rx(-3)
    f.plaque([(-14,16),(14,16),(17,0),(14,-14),(-14,-14),(-17,0)],lambda d,x,y:np.minimum(d,1.4)+.5,f.or_vif,M=M,pas=1.8,chant=.5,angle=20)
    f.plaque([(-11.5,13),(11.5,13),(14,0),(11.5,-11),(-11.5,-11),(-14,0)],lambda d,x,y:.3+0*x,f.papier,M=M@T(0,0,1.7),pas=2.4,chant=.5)
    for k in range(4):f.balayer([(-8,8-k*5,2.7),(8-3*(k==3),8-k*5,2.7)],.75,f.encre,n=8,M=M,cote=6)
    # ruban et sceau
    ruban(f,[(15,64,24),(17,46,28.5),(20,22,32),(24,-6,38),(21,-26,40)],((0,3.2),(1,4.)),soie_rouge(f),ref=(0,.2,1))
    b=ovale(10.5,10.5,30);b*=1+.05*np.sin(np.linspace(0,31,30))[:,None]
    MM=T(20,22,34.4)@Rx(-14)@Ry(14)
    f.plaque(b,lambda d,x,y:np.minimum(d,2.2)+1.2*np.cos(np.clip(np.hypot(x,y),0,7.5)*1.25),f.cire,M=MM,pas=1.1,chant=1.2)
    f.masque(4.6,6,f.cire,M=MM@T(0,0,3.6),bouche=False)
    # poignée : un tampon tourné
    f.tourner([(9,76),(12,78),(12,83),(6,86),(4.6,92),(6.4,99),(10.6,106),(10.4,113),(6,118),(.1,120)],f.bois_noir,40,angle=30)
    f.bague(0,86,0,6,1.5,f.or_vif);f.bague(0,99,0,6.6,1.3,f.or_vif)
    f.facettes(5,3,2,f.cristal_jade,8,M=T(0,119,0)@Rx(-90))
    f.boule(0,-9,4,8,f.or_vif)
    return Rx(16)@Rz(10)@Ry(-28)


@recette('hollow_toll',halo=1.)
def _(f):
    """Il ne reste que les nervures : une cage de bronze noir où sonne une flamme froide."""
    noir=f.metal('BronzeNoir',(.66,.58,.62),(.13,.10,.125),(.012,.008,.016),.32,.12,0.,.2)
    p=cuve(44,82,3.);d=p[:len(p)//2-6]
    d=d[d[:,1]>1]
    for k in range(9):
        a=2*math.pi*k/9+.18
        P=np.stack([d[:,0]*math.sin(a),d[:,1],d[:,0]*math.cos(a)],1)
        f.balayer(P,((0,2.4),(.5,2.9),(1,3.8)),noir,ep=((0,2.6),(1,3.4)),ref=(math.cos(a),0,-math.sin(a)))
        a2=a+math.pi/9;R=rayon_cuve(p,30)
        f.balayer(lisse([(rayon_cuve(p,6)*math.sin(a),10,rayon_cuve(p,6)*math.cos(a)),(R*1.03*math.sin(a2),34,R*1.03*math.cos(a2)),(rayon_cuve(p,6)*math.sin(a+2*math.pi/9),10,rayon_cuve(p,6)*math.cos(a+2*math.pi/9))],10),1.5,f.or_vif,cote=8)
    f.tourner([(44*1.0,8),(50.6,2),(52,-3),(49,-7),(43,-5),(42,2),(44*1.0,8)],noir,96,angle=30)
    f.bague(0,3.6,0,49.5,1.3,f.or_vif);f.bague(0,57,0,rayon_cuve(p,57)+.4,2.3,noir)
    f.tourner([(17,78),(21,81),(17,86),(8,89),(5,92)],noir,48,angle=30)
    # anneau cornu
    for s in (1,-1):f.balayer(lisse([(s*3,89,0),(s*16,97,0),(s*21,112,0),(s*13,126,0),(s*17,138,0)],12),((0,5.),(.5,3.8),(1,.4)),noir)
    f.bague(0,108,0,9.5,1.8,f.or_vif,axe='z')
    # la flamme : trois nappes emboîtées
    for (r,h,c,e) in ((21,66,(.10,.50,.34),1.1),(14,50,(.24,.95,.62),1.8),(7.5,32,(.74,1.,.86),3.)):
        pr=lisse([(.2,4),(r*.75,8),(r,18),(r*.72,h*.52),(r*.30,h*.80),(.1,h)],8)
        t0=r
        f.tourner(pr,f.lueur(c,e),40,mod=lambda a,t:1+.14*math.sin(a*3+t*5+t0)*t,angle=80) if r<21 else f.tourner(pr,f.verre('FlammeFroide',(.02,.20,.16),(.20,.95,.66),1.1),40,mod=lambda a,t:1+.14*math.sin(a*3+t*5)*t,angle=80)
    for x,y,z,k in ((-15,58,14,2.2),(13,66,12,1.7),(3,74,10,1.5)):f.boule(x,y,z,k,f.lueur((.24,1.,.66),3.),(1,1.5,1))
    return Rx(13)@Rz(-9)@Ry(8)


@recette('last_name',halo=1.05)
def _(f):
    """Grande cloche d'émail nuit dans son portique d'or ; une seule tablette pend encore, allumée."""
    em=email_nuit(f)
    p=cuve(43,68,3.6)
    M=T(0,0,0)
    f.tourner(p,em,96,M=M)
    for y,e in ((62,1.6),(50,1.2),(21,1.3),(2,2.6),(-3.6,1.6)):f.bague(0,y,0,rayon_cuve(p,max(y,.5))+.3,e,f.or_vif)
    # flots d'or incrustés
    for k in range(8):
        a=k*math.pi/4
        P=[]
        for u in np.linspace(0,1,26):
            th=a+.62*(u-.5)+.16*math.sin(u*9);y=8+11*u+3*math.sin(u*7);R=rayon_cuve(p,y)+.5
            P.append((R*math.sin(th),y,R*math.cos(th)))
        f.balayer(P,((0,.4),(.5,1.5),(1,.5)),f.or_vif,cote=8)
        th=a+.2;y=36;R=rayon_cuve(p,y)+.6
        f.facettes(4.2,2.4,1.5,f.saphir if k%2 else f.rubis,6,M=Ry(math.degrees(th))@T(0,y,R));f.bague(0,0,0,4.6,.9,f.or_vif,axe='z',M=Ry(math.degrees(th))@T(0,y,R+.2))
    # portique
    for s in (1,-1):
        f.tourner([(6.4,-34),(9,-32),(9,-27),(5.4,-24),(4.2,-18),(3.8,60),(5,66),(4.4,78),(5.6,82)],f.or_vif,24,M=T(s*62,0,0),angle=24)
        f.boule(s*62,24,0,5.6,f.jade);f.bague(s*62,30,0,4.8,1.2,f.or_vif);f.bague(s*62,18,0,4.8,1.2,f.or_vif)
        f.pampille(s*78,82,0,44,10,soie_rouge(f))
        f.balayer(lisse([(s*76,97,0),(s*78,90,0),(s*78,82,0)],6),1.,f.or_vif,cote=8)
    f.balayer(lisse([(-86,104,0),(-66,95,0),(-34,96,0),(0,99,0),(34,96,0),(66,95,0),(86,104,0)],10),((0,1.),(.10,5.6),(.5,6.8),(.9,5.6),(1,1.)),f.or_vif,ep=((0,1.),(.1,6.),(.5,8.),(.9,6.),(1,1.)))
    f.balayer([(-62,78,0),(0,79,0),(62,78,0)],3.4,em,n=16)
    f.plaque([(0,118),(11,108),(13,96),(0,86),(-13,96),(-11,108)],lambda d,x,y:np.minimum(d*.9,3)+7.,f.or_vif,pas=2.,chant=.6,angle=20)
    f.facettes(7,4,3,f.cristal_jade,8,M=T(0,101,10.4))
    f.tourner([(4,66),(7,68),(7,73),(3,76),(3,84)],f.or_vif,24,angle=24)
    # la tablette du dernier nom
    f.balayer([(0,-2,0),(0,-20,0)],1.3,f.or_vif,n=5,cote=8)
    Q=T(0,-38,4)
    f.plaque([(-11,14),(-7,19),(7,19),(11,14),(11,-20),(-11,-20)],lambda d,x,y:np.minimum(d,1.2)+1.,f.or_vif,M=Q,pas=1.8,chant=.8,angle=20)
    f.plaque([(-8.4,13),(8.4,13),(8.4,-17),(-8.4,-17)],lambda d,x,y:.2+0*x,f.encre,M=Q@T(0,0,1.8),pas=2.5,chant=.5)
    lum=f.lueur((1.,.60,.16),4.5)
    f.balayer(trois(np.vstack([volute(0,1,5.6,1.2,-90,1.6,40)[::-1],lisse([(0,-4.6),(3,-9),(-2.4,-13)],6)[1:]]),3.),((0,.7),(.5,1.7),(1,.6)),lum,M=Q,cote=8)
    f.boule(0,9.6,3,1.4,lum,M=Q)
    return Rx(9)@Ry(-24)


@recette('soot_bell')
def _(f):
    """Un poêle de fonte qu'on aurait appris à sonner : grille rouge, tuyau coudé, suie."""
    fonte=f.metal('Fonte',(.40,.38,.40),(.075,.070,.076),(.008,.007,.009),.50,.15,0.,.6,(.16,.055,.022),metal=.85)
    p=np.vstack([[(12,74),(19,73),(24,68)],lisse([(24,68),(31,54),(34,34),(36,16)],8)[1:],[(40,13),(44,8),(48,1),(48,-4),(41,-4),(34,10),(30,40),(20,64),(1,66)]])
    f.tourner(p,fonte,72,angle=24)
    for y,r,e in ((66,24.4,2.),(14.5,37.,2.4),(48,31.8,1.4)):f.bague(0,y,0,r,e,f.rouille)
    lum=f.lueur((1.,.30,.04),4.)
    # fentes de la grille
    for a in (-34,-17,0,17,34,62,-62):
        f.plaque([(-2.6,-9),(2.6,-9),(2.6,8),(0,11),(-2.6,8)],lambda d,x,y:.2+0*x,lum,M=Ry(a)@T(0,31,34.2)@Rx(-5),pas=2.,chant=.5)
        f.balayer(trois(np.array([(-3.4,-10),(3.4,-10),(3.4,8.4),(0,12.6),(-3.4,8.4)],float),.8),1.2,fonte,ferme=True,M=Ry(a)@T(0,31,34.4)@Rx(-5),cote=8)
    for a in range(0,360,30):f.boule(0,0,0,2.1,f.fer,(1,1,.7),M=Ry(a+7)@T(0,8,44)@Rx(-40))
    f.boule(0,-9,6,9,f.verre_four);f.balayer([(0,20,4),(0,-4,6)],1.6,f.fer,n=5)
    # tuyau
    P=lisse([(0,72,0),(0,92,0),(5,104,0),(18,110,0),(30,110,0)],10)
    f.balayer(P,7.6,fonte,cote=24)
    for q,e in ((0,2.4),(12,1.8),(27,1.8)):f.bague(0,0,0,8.4,e,f.rouille,M=T(*P[q])@Rz(-math.degrees(math.atan2(*(P[min(q+1,len(P)-1)]-P[max(q-1,0)])[:2]))))
    f.bague(30,110,0,8.4,2.4,f.rouille,axe='x');f.tourner([(.1,0),(6.6,0)],lum,24,M=T(30.4,110,0)@Rz(-90))
    # poignée de fil et suie
    f.balayer(lisse([(-18,72,0),(-30,88,0),(-16,102,0),(2,100,0)],10),2.6,f.fer)
    f.ligature(-7,7,3.4,f.cuir(),1.6,M=T(-24,94,0)@Rz(-42))
    r=np.random.default_rng(2)
    fum=f.lisse_mat('Fumee',(.13,.115,.125),.9,0.,0.)
    for x,y,k in ((42,114,5.4),(49,121,7.),(46,131,5.6),(56,130,4.6),(53,140,3.6)):f.boule(x,y,-2,k,fum,(1.1,.9,1))
    return Rx(14)@Rz(9)@Ry(-14)


@recette('thousand_toll')
def _(f):
    """Un sceptre de grelots, étage sur étage ; chacun porte un visage, aucun le même son."""
    f.tourner([(.1,-62),(4,-60),(7.4,-54),(5,-48),(4.4,-40),(5.2,-26),(4.6,-14),(8,-10),(9,-4),(5,0),(3.4,4),(3.,88),(5,92),(2.4,97),(5,104),(.1,116)],f.or_vif,32,angle=26)
    f.ligature(-46,-16,5.2,f.toile('SoieViolette',(.26,.12,.46),(.035,.012,.075),rug=.42,lustre=.8),1.7)
    f.facettes(4.6,3,3,f.verre('Amethyste',(.16,.03,.40),(.80,.50,1.),.8),8,M=T(0,104,4.4))
    def grelot(M,k,mat):
        f.tourner(lisse([(1.2,7.4),(4.6,6.4),(6.6,2),(7,-2),(5,-6),(.1,-7.4)],6),mat,24,M=M@Ech(k),angle=60)
        f.bague(0,-.6,0,7.1,.9,f.or_vif,M=M@Ech(k),n=28);f.bague(0,9,0,2.2,.8,f.or_vif,axe='x',M=M@Ech(k),n=16)
        f.balayer([(-3.6,-4.6,4.4),(3.6,-4.6,4.4)],1.,f.encre,n=4,M=M@Ech(k),cote=6)
    ivoire=f.ivoire_poli
    for e,(y,R,n,k) in enumerate(((8,33,11,1.32),(36,25,9,1.18),(62,16.5,6,1.04))):
        f.bague(0,y+14,0,R*.80,1.7,f.or_vif)
        for i in range(n):
            a=360*i/n+e*17
            f.balayer(lisse([(0,y+22,2),(0,y+20,R*.5),(0,y+13,R*.82)],6),1.,f.or_vif,M=Ry(a),cote=8)
            M=Ry(a)@T(0,y,R)@Rx(-10)
            grelot(M,k,f.argent if (i+e)%2 else f.or_vif)
            if (i+e)%2:f.masque(4.7*k,5.8*k,ivoire,M=M@T(0,.6*k,4.6*k),bouche=False,creux=f.encre)
    for i,(m,x) in enumerate(((soie_rouge(f),-10),(soie_or(f),-3.5),(soie_jade(f),3.5),(f.toile('SoieViolette',(.26,.12,.46),(.035,.012,.075),rug=.42,lustre=.8),10))):
        ruban(f,[(x*.3,-54,6),(x*1.6,-66,9),(x*2.4+3*(-1)**i,-82,7),(x*3.2,-100+4*(i%2),9)],((0,1.6),(.4,3.4),(1,2.8)),m,torsion=30*(-1)**i)
    return Rz(-24)@Rx(15)@Ry(12)


@recette('first_absent',halo=1.15)
def _(f):
    """Cloche blanche ; quelqu'un manque dans la matière, et la lumière passe par sa place."""
    b,n=f.neuve('Albatre',Roughness=.26,**{'Subsurface Weight':.4,'Subsurface Radius':(5.,3.4,2.),'Subsurface Scale':1.6,'Coat Weight':.8,'Coat Roughness':.08})
    v=n.bruit(n.coord((1,.55,1)),.045,6.,.6,1.8)
    k=n.rampe(v,((.34,(.66,.62,.58)),(.48,(.46,.47,.52)),(.58,(.72,.68,.62)),(.75,(.86,.81,.73))))
    k=n.meler(n.creux(10.,1.3),(.30,.20,.16),k);n.pose(Base_Color=k,Normal=n.bosse(v,.06,1.))
    p=cuve(43,84,4.4,1.14)
    # silhouette d'enfant, découpée
    sil=np.vstack([ovale(7.6,8.4,26,0,34,-62,242),lisse([(-4,26),(-11,21),(-15,8),(-17,-10),(-12,-11),(-10,0),(-10,-12),(-12,-34)],6),[(-12,-34),(-2,-34),(0,-16),(2,-34),(12,-34)],lisse([(12,-34),(10,-12),(10,0),(12,-11),(17,-10),(15,8),(11,21),(4,26)],6)[1:]])
    # cloche en maille fine, dont on retire les faces tombant dans la silhouette (le liseré cache la coupe)
    q=np.vstack([etaler(p[:len(p)//2],120),etaler(p[len(p)//2:],120)[1:]]);n_=420;k_=len(q)
    t=np.linspace(0,2*np.pi,n_,endpoint=False);R=np.maximum(q[:,0],.001)[:,None]
    V=np.stack([R*np.sin(t),q[:,1][:,None]*np.ones(n_),R*np.cos(t)],2)
    i,j=np.meshgrid(np.arange(k_-1),np.arange(n_),indexing='ij');j2=(j+1)%n_
    F=np.stack([i*n_+j,(i+1)*n_+j,(i+1)*n_+j2,i*n_+j2],-1).reshape(-1,4)
    g=V.reshape(-1,3)[F].mean(1)
    F=F[~((g[:,2]>0)&dans(g[:,0],g[:,1]-40,sil))]
    f.maille(V.reshape(-1,3),F,b,None,40)
    # liseré d'or posé sur la cloche
    P=[]
    for x,y in etaler(np.vstack([sil,sil[:1]])*1.0,150)[:-1]:
        R=rayon_cuve(p,y+40);P.append((x,y+40,math.sqrt(max(1,R*R-x*x))-.6))
    f.balayer(P,1.9,f.or_vif,ferme=True,cote=8)
    # la lumière du dedans
    f.tourner(lisse([(.2,2),(24,6),(25,34),(20,58),(8,70),(.1,74)],8),f.lueur((1.,.55,.13),3.2),40)
    for y,e in ((78,1.8),(3,2.6),(-3.4,1.6)):f.bague(0,y,0,rayon_cuve(p,max(y,.5))+.3,e,f.or_vif)
    # pas de battant ; au-dessus, un cercle ouvert et sa huppe
    f.tourner([(5,82),(9,84),(9,89),(5,92),(4,98)],f.or_vif,24,angle=24)
    f.balayer(trois(ovale(17,17,60,0,115,-70,250)),((0,.8),(.5,3.8),(1,.8)),f.or_vif)
    f.balayer(trois(ovale(11,11,40,0,115,-50,230)),((0,.4),(.5,1.5),(1,.4)),f.lueur((1.,.66,.22),3.),cote=8)
    for a in (30,60,90,120,150):f.lame([(0,17),(0,27 if a==90 else 23)],((0,2.6),(1,.1)),1.6,f.or_vif,M=T(0,115,0)@Rz(a-90),n=8)
    return Rx(10)@Rz(8)@Ry(-12)

# — Manteaux, mantes et robes —

def pan(f,mat,doublure=None,h=150,cou=15,epaules=44,ourlet=62,prof=.62,ouvert=(10,34),plis=9,creux=6.,chute=.12,vague=4.,graine=1,
        n=(150,86),balance=0.,tombe=None,ep=1.6,liseres=None,r_lis=1.7,col=0.,angles=None,M=None):
    """Étoffe portée par un mannequin absent : du col (y=0) à l'ourlet (y=-h), ouverte devant."""
    r=np.random.default_rng(graine)
    nt,ns=n
    s=np.linspace(0,1,ns)
    ov=np.radians(np.interp(s,(0,.25,1),(ouvert[0],ouvert[0]*.8+ouvert[1]*.2,ouvert[1])))
    larg=np.interp(s**.9,(0,.06,.14,.30,1),(cou,cou*1.25,epaules*.86,epaules,ourlet))
    larg=np.convolve(np.pad(larg,6,'edge'),np.ones(13)/13,'valid')
    ph=r.uniform(0,6.28,5)
    g=np.linspace(0,1,nt)
    V=np.zeros((ns,nt,3))
    for i,t in enumerate(s):
        th=ov[i]+(2*np.pi-2*ov[i])*g
        if angles:th=np.radians(angles[0])+(np.radians(angles[1]-angles[0]))*g
        amp=creux*np.clip((t-.06)/.60,0,1)**.9
        # plis de drap : dos ronds, creux étroits, largeurs inégales
        u=plis*.5*th+ph[0]+.75*np.sin(2*th+ph[1])+.35*np.sin(5*th+ph[2])+t*.35
        d=1-2.1*(1-np.abs(np.cos(u)))**1.6
        d2=1-2*(1-np.abs(np.cos(u*2.13+ph[3])))**1.6
        R=1+(amp*(.80*d+.30*d2*np.clip(t*1.6,0,1)))/max(1.,larg[i])
        c=np.abs(np.cos(th))**.92*np.sign(np.cos(th));q=np.abs(np.sin(th))**.92*np.sign(np.sin(th))
        x=larg[i]*R*q
        z=larg[i]*prof*R*c*(1+.12*t)
        y=-h*t*np.ones(nt)
        y+=(-h*chute*np.abs(np.sin(th))**2)*np.clip(t/.16,0,1)*np.clip(1-t,0,1)**1.2
        y+=vague*t**3*np.sin(plis*.5*th+ph[3])
        if tombe is not None:y=y*(tombe(np.degrees(th)))
        x=x+balance*t**1.6
        V[i]=np.stack([x,y,z],1)
    if col:
        V[0,:,1]+=col*(.4+.6*np.abs(np.cos(np.linspace(0,np.pi*2,nt)*.5)))
    du=np.gradient(V,axis=1);dv=np.gradient(V,axis=0)
    no=np.cross(dv,du);no/=np.maximum(1e-6,np.linalg.norm(no,axis=2))[...,None]
    if (no[ns//2,:,0]*V[ns//2,:,0]).sum()<0:no=-no
    D=V-no*ep
    A=np.vstack([V.reshape(-1,3),D.reshape(-1,3)]);N=ns*nt
    F=[];I=[]
    for i in range(ns-1):
        for q in range(nt-1):
            a,b,c,e=i*nt+q,i*nt+q+1,(i+1)*nt+q+1,(i+1)*nt+q
            F.append((a,e,c,b));I.append(0)
            F.append((N+a,N+b,N+c,N+e));I.append(1)
    f.maille(A,F,[mat,doublure or mat],M,70,I)
    bords={'ourlet':V[-1],'gauche':V[:,0],'droite':V[:,-1],'col':V[0]}
    if liseres:
        for k,m in liseres.items():
            P=bords[k]-0
            f.balayer(etaler(P,110),r_lis,m,cote=10,M=M)
    return V


def capuche(f,mat,dedans,l=21,h=34,prof=30,y=0.,z=4.,pointe=8.,lisere=None,M=None,pli=1.4,graine=3):
    """Capuche relevée et vide, ouverture vers l'avant."""
    r=np.random.default_rng(graine)
    nt,ns=64,30
    a=np.linspace(-1,1,nt)
    V=np.zeros((ns,nt,3))
    for i,t in enumerate(np.linspace(0,1,ns)):
        k=math.sqrt(max(0.,1-(t*.985)**2.4))
        th=a*np.radians(128)
        x=l*(.30+.70*k)*np.sin(th)*(1+.05*np.cos(th))
        yy=h*(.25+.75*k)*(np.cos(th)*.62+.38)
        yy=yy+pointe*np.exp(-(th/.42)**2)*(1-t*.6)
        zz=z+prof*.42-prof*t+2.5*np.cos(th*1.)*(1-t)
        w=pli*np.sin(t*15+2.2*np.abs(th))*np.clip(t*3,0,1)
        V[i]=np.stack([x*(1+w/l),y+yy+w*.6,zz],1)
    du=np.gradient(V,axis=1);dv=np.gradient(V,axis=0)
    no=np.cross(dv,du);no/=np.maximum(1e-6,np.linalg.norm(no,axis=2))[...,None]
    c=np.array((0,y+h*.45,z-prof*.1))
    if ((V-c)*no).sum()<0:no=-no
    D=V-no*1.6
    N=ns*nt
    F=[];I=[]
    for i in range(ns-1):
        for q in range(nt-1):
            a_,b,c_,e=i*nt+q,i*nt+q+1,(i+1)*nt+q+1,(i+1)*nt+q
            F.append((a_,e,c_,b));I.append(0)
            F.append((N+a_,N+b,N+c_,N+e));I.append(1)
    f.maille(np.vstack([V.reshape(-1,3),D.reshape(-1,3)]),F,[mat,dedans],M,70,I)
    if lisere:f.balayer(etaler(V[0],70),1.9,lisere,cote=10,M=M)
    return V


def sur(V,s,g,dehors=0.):
    """Point, repère local (x le long du pli, y vers le col, z dehors) sur une étoffe de `pan`."""
    ns,nt=V.shape[:2]
    i=int(np.clip(s,0,1)*(ns-1));j=int(np.clip(g,0,1)*(nt-1))
    p=V[i,j]
    du=V[i,min(nt-1,j+2)]-V[i,max(0,j-2)];dv=V[max(0,i-2),j]-V[min(ns-1,i+2),j]
    y=dv/np.linalg.norm(dv);x=-du-y*np.dot(-du,y);x/=np.linalg.norm(x)
    z=np.cross(x,y)
    if np.dot(z,p*np.array((1,0,1)))<0:x=-x;z=-z
    q=p+z*dehors
    return Matrix(((x[0],y[0],z[0],q[0]),(x[1],y[1],z[1],q[1]),(x[2],y[2],z[2],q[2]),(0,0,0,1)))


def manche_vide(f,mat,dbl,P,r,ep=None,plis=3,creux=1.6,poignet=None,r_p=2.,graine=1,n=60,M=None):
    """Manche creuse : tube plissé, bouche ouverte et doublée."""
    P=etaler(lisse(trois(P),10),n);R=suivre(r,n);E=R if ep is None else suivre(ep,n)
    g=np.random.default_rng(graine);ph=g.uniform(0,6.28,3)
    m=44;a=np.linspace(0,2*np.pi,m,endpoint=False)
    tan=np.gradient(P,axis=0);tan/=np.linalg.norm(tan,axis=1)[:,None]
    w=np.array((0,0,1.));V=np.zeros((n,m,3));t=np.linspace(0,1,n)
    for i in range(n):
        w=w-tan[i]*w.dot(tan[i]);w/=np.linalg.norm(w);u=np.cross(w,tan[i])
        k=1+creux/max(3,R[i])*(np.sin(plis*a+ph[0]+t[i]*2)*.6*t[i]+.55*np.sin(t[i]*24+2.*np.cos(a+ph[1])+ph[2])*np.sin(np.pi*min(1,t[i]*1.3)))
        V[i]=P[i]+np.outer(np.cos(a)*R[i]*k,u)+np.outer(np.sin(a)*E[i]*k,w)
    c=P[:,None]
    D=c+(V-c)*(1-1.6/np.maximum(3,R))[:,None,None]
    N=n*m;F=[];I=[]
    for i in range(n-1):
        for q in range(m):
            p=(q+1)%m
            F.append((i*m+q,i*m+p,(i+1)*m+p,(i+1)*m+q));I.append(0)
            if i>n*.45:F.append((N+i*m+q,N+(i+1)*m+q,N+(i+1)*m+p,N+i*m+p));I.append(1)
    f.maille(np.vstack([V.reshape(-1,3),D.reshape(-1,3)]),F,[mat,dbl],M,70,I)
    if poignet:f.balayer(V[-1],r_p,poignet,ferme=True,cote=10,ref=tan[-1],M=M)
    return V


def ceinture(f,V,s,mat,r=3.4,ep=1.6,M=None,dehors=1.4):
    """Bande qui suit l'étoffe à la hauteur s."""
    ns=len(V);L=V[int(s*(ns-1))]
    c=L.mean(0);d=(L-c);d/=np.maximum(1e-6,np.linalg.norm(d,axis=1))[:,None]
    P=etaler(L+d*dehors,120)
    # la ceinture serre : on lisse les plis
    k=np.ones(15)/15;Q=np.stack([np.convolve(np.pad(P[:,i],7,'edge'),k,'valid') for i in range(3)],1)
    f.balayer(Q,r,mat,ep=ep,section=[(-1,-.8),(-1,.8),(-.8,1),(.8,1),(1,.8),(1,-.8),(.8,-1),(-.8,-1)],ref=tuple(d[0]),angle=40,M=M)
    return Q


@recette('travel_cloak')
def _(f):
    """Cape de route en laine, capuche relevée, bord de cuir et broche de bois."""
    laine=f.toile('Laine',(.36,.25,.125),(.070,.042,.018),trame=1.1,relief=.5)
    dbl=f.toile('LaineDoublure',(.15,.23,.24),(.018,.034,.042))
    pan(f,laine,dbl,h=138,cou=17,epaules=43,ourlet=62,ouvert=(13,30),plis=11,creux=8.5,balance=6,liseres={'ourlet':f.cuir(),'gauche':f.cuir(),'droite':f.cuir()},graine=5)
    pan(f,laine,dbl,h=50,cou=17.6,epaules=46,ourlet=55,ouvert=(12,20),plis=10,creux=5.5,vague=3,chute=.30,graine=9,liseres={'ourlet':f.cuir(),'gauche':f.cuir(),'droite':f.cuir()},M=T(0,1.2,1.2))
    capuche(f,laine,dbl,22,38,34,-3,6,8,f.cuir())
    f.boule(0,-9,19,5.6,f.bois(),(1.25,1,.6))
    f.balayer([(-13,-8,18),(13,-11,19)],((0,1.),(.5,1.9),(1,.5)),f.os)
    return Rx(10)@Ry(-24)


@recette('keel_coat')
def _(f):
    """Caban de marin : cuir bleu, rangs d'écailles en tôle de quille, ceinture de cordage."""
    cu=f.cuir('CuirCaban',(.050,.17,.215),(.007,.026,.040),.45);dbl=f.toile('DoublureRouille',(.44,.17,.055),(.085,.024,.010))
    V=pan(f,cu,dbl,h=132,cou=15,epaules=33,ourlet=50,prof=.66,ouvert=(3,20),plis=9,creux=6,graine=3,liseres={'ourlet':f.airain,'gauche':f.airain,'droite':f.airain},r_lis=1.5)
    for s in (1,-1):manche_vide(f,cu,dbl,[(s*24,-13,0),(s*40,-30,1),(s*50,-58,4),(s*53,-84,9)],((0,14),(.3,13),(1,12)),creux=1.6,poignet=f.airain,graine=4+s)
    ec=f.vert_de_gris;ri=f.laiton
    def ecaille(M,k):
        c=np.vstack([[(-6,5),(6,5)],lisse([(6,5),(6.4,-3),(4,-8),(0,-10.5),(-4,-8),(-6.4,-3),(-6,5)],6)[1:-1]])*k
        f.plaque(c,lambda d,x,y:np.minimum(d,1.4)+1.-(y/k-5)*.11,ec,M=M,pas=1.9*k,chant=.5,angle=24);f.boule(0,2.4*k,2.6,1.2*k,ri,(1,1,.7),M=M,n=14)
    for j,(s,n,k) in enumerate(((.10,11,1.05),(.185,13,1.15),(.275,14,1.2))):
        for i in range(n):
            g=(i+.5+(j%2)*.5)/(n+.5)
            if .30<g<.70:continue
            ecaille(sur(V,s,g,1.4),k)
    for s in (1,-1):
        for i in range(3):ecaille(T(s*(31+i*6),-15-i*11,13-i*1.)@Ry(s*28)@Rz(s*24),1.25)
    Q=ceinture(f,V,.47,f.cuir(),1.,.5,dehors=3)
    f.corde(Q,2.7,fibre(f));f.corde(Q+np.array((0,-5.6,0)),2.7,fibre(f))
    for x,L in ((-3,30),(5,24)):f.corde(lisse([(x*.4,-65,37),(x,-74,39),(x*1.4,-66-L,38)],8),2.2,fibre(f));f.boule(x*1.4,-66-L,38,3.4,fibre(f),(1,1.4,1))
    f.boule(0,-64,38,5.6,fibre(f),(1.3,.9,.9))
    for s,g in ((.35,.022),(.62,.022),(.35,.978),(.62,.978)):f.tourner([(.1,1.8),(2.6,1.4),(3.2,0)],ri,18,M=sur(V,s,g,1.)@Rx(90))
    # col montant
    for k,(r,e) in enumerate(((16.5,5.4),(18,4.6))):
        a=np.radians(np.linspace(28,332,60));P=np.stack([r*np.sin(a),2+k*6+3*np.cos(a)*-1,r*.78*np.cos(a)],1)
        f.balayer(P,e,cu,ep=2.,ref=(np.sin(a[0]),0,np.cos(a[0])),cote=14)
    return Rx(8)@Ry(-22)


@recette('gallery_mantle')
def _(f):
    """Mante de biais, gorge enroulée ; à l'épaule, un masque ; à l'ourlet, des murmures de papier."""
    gris=f.toile('LaineBrume',(.42,.36,.50),(.065,.050,.095),trame=1.3,relief=.35);dbl=f.toile('LaineSombre',(.10,.085,.14),(.014,.011,.022))
    biais=lambda a:1+.46*np.sin(np.radians(a-18))
    V=pan(f,gris,dbl,h=84,cou=16,epaules=43,ourlet=66,prof=.70,ouvert=(.1,.1),plis=12,creux=7.5,chute=.18,vague=3,graine=8,tombe=biais,liseres={'ourlet':f.or_vif},r_lis=1.5)
    # col enroulé
    for k,(y,r,e) in enumerate(((-5,20.5,6.4),(3,18.5,6.),(10,16,5.))):
        a=np.linspace(0,2*np.pi,70,endpoint=False)
        P=np.stack([r*np.sin(a),y+2.4*np.sin(a+k*1.9)+1.4*np.cos(2*a+k)-3*np.cos(a),r*.80*np.cos(a)],1)
        f.balayer(P,e*1.02,gris,ep=e*.72,ferme=True,ref=(0,1,0),cote=16)
    r=np.random.default_rng(4)
    pa=f.papier;so=soie_blanche(f)
    for i in range(34):
        g=(i+.5)/34;M=sur(V,1.,g,.6);p=np.array(M.translation);L=r.uniform(17,30)
        d=np.array(M)[:3,0];o=np.array(M)[:3,2]
        P=[p,p+np.array((0,-L*.4,0))+o*r.uniform(.5,3),p+np.array((0,-L,0))+d*r.uniform(-4,4)+o*r.uniform(0,4)]
        ruban(f,P,((0,2.6),(.7,3.),(1,2.8)),pa if i%3 else so,ref=tuple(o),torsion=r.uniform(-25,25),ep=.5)
        if i%3 and np.array(M)[2,2]>.2:
            for k in (.45,.62,.79):
                q=p+(np.array(P[2])-p)*k+o*1.6;f.balayer([q-d*1.5,q+d*1.5],.5,f.encre,n=3,cote=6)
    MM=sur(V,.16,.845,4.)
    f.masque(15,20,f.ivoire_poli,M=MM@Rx(-22)@Rz(8),creux=f.encre)
    f.balayer(trois(ovale(15.2,20.4,50)),1.5,f.or_vif,ferme=True,M=MM@Rx(-22)@Rz(8))
    f.facettes(3.4,2,2,f.verre('Amethyste',(.16,.03,.40),(.80,.50,1.),.8),6,M=MM@Rx(-22)@Rz(8)@T(0,14,8))
    P=[np.array(sur(V,.10+.05*math.sin(math.pi*u),.86+.13*u if u<1 else .99,3.).translation) for u in np.linspace(0,1,14)]
    f.chaine(P,5.,f.or_vif)
    f.balayer([np.array(sur(V,s,.93,1.6).translation) for s in np.linspace(.22,.96,24)],1.1,f.or_vif,cote=8)
    return Rx(12)@Ry(-14)


@recette('watcher_mantle',halo=1.05)
def _(f):
    """Haute capuche sans tête : un masque aux yeux ouverts veille dedans ; épaules de plumes, bas en lambeaux."""
    nuit=f.toile('DrapVeille',(.075,.115,.135),(.008,.014,.020),trame=1.2);dbl=f.toile('DrapFond',(.030,.11,.11),(.004,.012,.014))
    lum=f.lueur((.16,1.,.80),4.);arg=f.argent
    r=np.random.default_rng(11);dents=r.uniform(.74,1.08,24)
    def tombe(a):
        k=(np.asarray(a)%360)/15.;i=np.floor(k).astype(int)%24;u=k-np.floor(k)
        return dents[i]*(1-.30*np.abs(u*2-1)**1.4)+.12
    V=pan(f,nuit,dbl,h=140,cou=17,epaules=45,ourlet=56,ouvert=(9,17),plis=12,creux=8,graine=6,tombe=lambda a:tombe(a),liseres={'gauche':arg,'droite':arg},r_lis=1.3,n=(230,86))
    # deux rangs de plumes sombres
    pl=f.lisse_mat('PlumeVeille',(.045,.075,.095),.32,.3,.6)
    for j,(s,n,L,l) in enumerate(((.17,17,34,8.),(.085,15,30,7.4))):
        for i in range(n):
            g=(i+.5)/n
            if .36<g<.64:continue
            f.plume(L*r.uniform(.9,1.1),l,pl,arg,M=sur(V,s,g,2.4+j*1.6)@Rz(180+r.uniform(-6,6))@Rx(8),fentes=3,graine=i+j*30,courbe=.08*r.uniform(-1,1))
    capuche(f,nuit,dbl,24,46,36,-6,7,19,arg)
    M=T(0,10,13)@Rx(4)
    f.masque(12.5,18,f.ivoire_poli,M=M)
    f.plaque(ovale(11.5,16.5,40),lambda d,x,y:0*x,f.encre,M=M@T(0,0,-1),pas=4,chant=.3)
    for s in (1,-1):f.boule(s*5.2,1.8,4.4,2.6,lum,(1.15,.62,.5),M=M)
    f.balayer(np.array([(0,17.6,2.6),(0,10,8.2),(0,5,9.6)]),((0,.6),(.6,1.4),(1,.4)),f.or_vif,M=M,cote=8)
    # fermoir : un œil-lanterne
    f.bague(0,-19,27,9.4,2.,arg,axe='z');f.boule(0,-19,25.5,7.2,f.verre('OeilVeille',(.02,.34,.28),(.60,1.,.90),1.7),(1,1,.6))
    f.plaque([(-1.7,0),(0,6.4),(1.7,0),(0,-6.4)],lambda d,x,y:.6+0*x,f.encre,M=T(0,-19,30),pas=1.4,chant=.3)
    for s in (1,-1):f.balayer(lisse([(s*10,-18,27),(s*19,-14,25),(s*28,-17,20)],8),((0,2.4),(1,.8)),arg)
    for g in (.045,.955):
        P=[np.array(sur(V,s,g,1.4).translation) for s in np.linspace(.30,.86,30)]
        f.balayer(P,((0,.4),(.5,1.2),(1,.4)),lum,cote=8)
    return Rx(9)@Ry(-20)


@recette('still_night',halo=.95)
def _(f):
    """Une cape taillée dans une nuit qui n'avance plus ; doublure d'étoiles, col en croissant de lune."""
    def ciel(nom,fond,neb,force):
        m,n=f.neuve(nom,Roughness=.42,**{'Sheen Weight':.6,'Sheen Tint':(.4,.5,1.,1.)})
        c=n.coord();v=n.bruit(c,.020,5.,.62,1.2)
        b=n.rampe(v,((.34,tuple(x*.30 for x in fond)),(.50,fond),(.66,neb)))
        b=n.meler(n.creux(16.,1.6),tuple(x*.20 for x in fond),b)
        e1=n.rampe(n.cellules(c,.135),((.0,1.),(.075,.9),(.12,0.)));e2=n.rampe(n.cellules(c,.31),((.0,.8),(.10,.6),(.16,0.)))
        gate=n.rampe(n.bruit(c,.045,2.),((.46,0.),(.58,1.)))
        e=n.calc('ADD',e1,n.calc('MULTIPLY',e2,gate))
        col=n.meler(n.calc('MULTIPLY',e,1.,borne=True),n.meler(.55,(0,0,0),neb),(1.,.93,.78))
        n.pose(Base_Color=b,Emission_Color=col,Emission_Strength=n.calc('ADD',.10*force,n.calc('MULTIPLY',e,2.2*force)));return m
    dehors=ciel('NuitDehors',(.018,.030,.115),(.075,.075,.30),.75);dedans_=ciel('NuitDedans',(.035,.045,.22),(.24,.13,.52),1.25)
    orr=f.or_vif
    V=pan(f,dehors,dedans_,h=126,cou=17,epaules=44,ourlet=92,prof=.58,ouvert=(26,47),plis=13,creux=9.,vague=5,graine=14,liseres={'ourlet':orr,'gauche':orr,'droite':orr},r_lis=1.7,n=(220,90))
    # col : grand croissant d'or debout derrière la nuque
    ex=ovale(43,43,80,0,4,-34,214);inn=ovale(32,33,70,0,11,204,-24)
    c=np.vstack([ex,inn]);C=T(0,3,-10)@Rx(-10)
    f.plaque(c,lambda d,x,y:np.minimum(d*.9,2.4)+1.2,orr,M=C,pas=1.9,chant=.7,angle=22)
    f.balayer(trois(ovale(32.5,33.5,60,0,10.6,200,-20)),1.,f.nacre,M=C@T(0,0,2),cote=8)
    lum=f.lueur((.74,.86,1.),3.6)
    for k,a in enumerate((10,37,63.5,90,116.5,143,170)):
        x,y=38.5*math.cos(math.radians(a)),5+39*math.sin(math.radians(a));R=(4.6 if a==90 else 3.2)
        f.facettes(R,2,1,lum if k%2 else f.saphir,4 if k%2 else 8,M=C@T(x,y,4)@Rz(45*(k%2)))
    # agrafe : lune pleine, chaînes
    f.boule(0,-12,24,7.4,f.lueur((.78,.86,1.),1.5),(1,1,.5));f.bague(0,-12,24,8.6,1.9,orr,axe='z')
    for s in (1,-1):
        f.balayer(lisse([(s*9,-12,24),(s*17,-9,22),(s*23,-12,19)],8),((0,2.2),(1,1.2)),orr)
        f.boule(s*24,-12,18.6,3.6,f.saphir);f.bague(s*24,-12,18.6,3.8,1.1,orr,axe='z')
        f.pampille(s*24,-17,20,30,8,f.toile('SoieNuit',(.20,.30,.72),(.03,.05,.16),rug=.42,lustre=.8,relief=.1))
    f.chaine(lisse([(-22,-14,20),(0,-28,27),(22,-14,20)],12),4.2,orr)
    return Rx(9)@Ry(-13)


@recette('foundry_coat')
def _(f):
    """Veste de fondeur : cuir brûlé, épaulières boulonnées, tablier à bavette, coutures encore chaudes."""
    cu=f.cuir('CuirBrule',(.44,.165,.045),(.070,.021,.008),.55);so=f.cuir('CuirSuie',(.115,.080,.065),(.014,.010,.010),.55)
    lum=f.lueur((1.,.36,.05),3.6)
    V=pan(f,cu,f.toile('DoublureBraise',(.55,.10,.025),(.10,.012,.005)),h=84,cou=15.5,epaules=37,ourlet=43,prof=.66,ouvert=(3,9),plis=8,creux=3.6,graine=2,vague=1.5,liseres={'ourlet':so,'gauche':so,'droite':so},r_lis=2.2)
    for s in (1,-1):
        manche_vide(f,cu,so,[(s*27,-14,0),(s*45,-28,2),(s*55,-50,7),(s*52,-70,16)],((0,16),(.3,16.5),(.8,15),(1,14)),creux=2.2,poignet=so,r_p=5.,graine=7+s)
        # épaulière boulonnée
        E=T(s*33,-12,1)@Rz(-s*38)
        t=np.linspace(0,1,14)
        f.tourner(np.stack([20*np.sin(t*1.45),17*np.cos(t*1.45)-8],1),f.fer,40,M=E@Ech(1.,1.,1.06),angle=40)
        f.bague(0,-6,0,20,2.2,f.rouille,M=E@Ech(1,1,1.06))
        for a in range(0,360,45):f.boule(0,0,0,2.2,f.laiton,(1,1,.7),M=E@Ry(a+12)@T(0,0,19.2)@Rx(-20),n=16)
        f.balayer([np.array(((E@Ry(k)@T(0,3.6,17.4)).translation)) for k in np.linspace(-60,60,20)],1.1,lum,cote=8)
    # tablier
    A=np.vstack([[(-15,-20),(15,-20)],lisse([(15,-20),(17,-38),(28,-50),(31,-82),(29,-112)],8)[1:],lisse([(29,-112),(0,-117),(-29,-112)],6)[1:],lisse([(-29,-112),(-31,-82),(-28,-50),(-17,-38),(-15,-20)],8)[1:-1]])
    f.plaque(A,lambda d,x,y:1.+1.4*np.sin(x*.19+1)*np.clip((-55-y)/50,0,1)-.0*d,so,M=T(0,0,31)@Rx(0),pas=2.4,chant=1.,angle=50)
    b=np.vstack([A,A[:1]])*np.array((.90,.965))+np.array((0,-2.4))
    for i,p in enumerate(etaler(b,54)):
        f.balayer([(p[0]-1.4,p[1]-.6,33.6),(p[0]+1.4,p[1]+.6,33.6)],.85,lum if p[1]<-86 else fibre(f),n=3,cote=6)
    for s in (1,-1):
        f.balayer(lisse([(s*13,-22,33),(s*15,-6,24),(s*13,5,6),(s*8,7,-6)],10),3.2,so,ep=1.2,ref=(0,.3,1))
        f.plaque([(-4.4,-4.4),(4.4,-4.4),(4.4,4.4),(-4.4,4.4)],lambda d,x,y:np.minimum(d,1)+.6,f.laiton,M=T(s*12.4,-23,33.4),pas=1.4,chant=.5,trous=[np.array([(-2.2,-2.2),(2.2,-2.2),(2.2,2.2),(-2.2,2.2)])],angle=20)
    f.balayer(lisse([(-39,-62,14),(-22,-61,32),(0,-61,35.4),(22,-61,32),(39,-62,14)],10),3.6,cu,ep=1.2,ref=(0,0,1))
    f.plaque([(-7,-6),(7,-6),(7,6),(-7,6)],lambda d,x,y:np.minimum(d,1.4)+1.,f.laiton,M=T(0,-61,36.4),pas=1.6,chant=.6,trous=[np.array([(-3.8,-3),(3.8,-3),(3.8,3),(-3.8,3)])],angle=20)
    # poche et pinces
    f.plaque([(-11,8),(11,8),(9,-10),(-9,-10)],lambda d,x,y:np.minimum(d,1.6)+1.4,cu,M=T(-13,-84,33),pas=2.,chant=.8,angle=30)
    for k,x in enumerate((-17,-10)):f.balayer(lisse([(x,-80,36),(x-1+k*3,-68,37),(x+2-k*3,-60,38)],8),((0,2.),(1,1.2)),f.acier)
    # col rabattu
    for s in (1,-1):f.plaque([(0,0),(s*15,6),(s*21,-4),(s*13,-17),(s*3,-9)],lambda d,x,y:np.minimum(d,1.6)+.8,so,M=T(s*2,1,20)@Rx(-14)@Ry(s*16),pas=2.,chant=.8,angle=30)
    a=np.radians(np.linspace(40,320,50));f.balayer(np.stack([16.5*np.sin(a),3-2*np.cos(a),12.5*np.cos(a)],1),6.,so,ep=2.2,ref=(np.sin(a[0]),0,np.cos(a[0])))
    return Rx(8)@Ry(-20)


@recette('clerk_robe')
def _(f):
    """Robe du Greffe, manches carrées ouvertes ; l'encre monte depuis l'ourlet, la ceinture est un sceau."""
    m,n=f.neuve('SoieEncree',Roughness=.5,**{'Sheen Weight':.6,'Sheen Tint':(1.,.95,.85,1.)})
    c=n.coord();y=n.noeud('ShaderNodeSeparateXYZ',{0:c}).outputs['Y']
    g=n.calc('ADD',n.calc('MULTIPLY_ADD',y,-.0125,-.80),n.calc('MULTIPLY',n.bruit(c,.045,6.,.62,1.4),1.05))
    b=n.rampe(n.bruit(c,.03,4.),((.3,(.70,.62,.48)),(.7,(.90,.84,.70))))
    b=n.meler(n.calc('MULTIPLY',n.arete(3.,2.4),.5),b,(1.,.97,.88))
    b=n.meler(n.creux(15.,1.6),(.20,.115,.075),b)
    b=n.meler(n.rampe(g,((.36,0.),(.42,.85),(.55,1.))),b,(.020,.020,.045))
    n.pose(Base_Color=b,Normal=n.bosse(n.bruit(c,.35,3.),.12,.8))
    noir=f.toile('SoieNoire',(.050,.048,.075),(.007,.007,.014),rug=.4,lustre=.8,relief=.12);rouge=soie_rouge(f);orr=f.or_vif
    V=pan(f,m,rouge,h=140,cou=13,epaules=29,ourlet=43,prof=.62,ouvert=(.2,5),plis=9,creux=5.,graine=5,vague=2.,liseres={'ourlet':orr},r_lis=1.5)
    # manches : grands panneaux tombant d'un bras tendu
    for s in (1,-1):
        nx,ny=46,40
        for face in (1,-1):
            X=np.linspace(20,82,nx);U=np.linspace(0,1,ny);VV=np.zeros((ny,nx,3))
            for i,u in enumerate(U):
                bas=16+48*np.clip((X-34)/26,0,1)**.7
                VV[i,:,0]=s*(X+3.*u*np.clip((X-30)/50,0,1));VV[i,:,1]=-9-(X-20)*.11-bas*u-3*u*np.sin(X*.10)
                VV[i,:,2]=face*(7.5*np.sqrt(np.clip(1-(1-min(1,u*4))**2,0,1))+2.5*u+2.4*np.sin(X*.27+face)*u**.7+1.4*np.sin(X*.55+1)*u)
            q=np.concatenate([VV.reshape(-1,3),(VV-np.array((0,0,face*1.)) ).reshape(-1,3)]);N=nx*ny;F=[];I=[]
            for i in range(ny-1):
                for j in range(nx-1):
                    a=i*nx+j;F+=[(a,a+1,a+nx+1,a+nx),(N+a,N+a+nx,N+a+nx+1,N+a+1)];I+=[0,1]
            f.maille(q,F,[m,rouge],None,70,I)
            f.balayer(VV[:,-1],3.2,noir,ep=1.6,ref=(0,0,1),cote=12);f.balayer(VV[:,-1]+np.array((s*3.4,0,0)),1.1,orr,cote=8)
            f.balayer(VV[-1],1.1,orr,cote=8)
    # croisé du col
    for s,z in ((-1,20),(1,22)):
        f.balayer(lisse([(s*12,6,-6),(s*13,2,8),(s*7,-16,z-1),(-s*6,-38,z+2),(-s*12,-52,z+1)],12),5.2,noir,ep=1.5,ref=(s*.2,0,1))
        f.balayer(lisse([(s*16,4,-4),(s*17,0,9),(s*11.4,-16,z+.6),(-s*1,-39,z+3),(-s*7,-52,z+2)],12),1.,orr,cote=8)
    Q=ceinture(f,V,.40,rouge,9.,1.8,dehors=2.6)
    for d in (8.2,-8.2):f.balayer(Q+np.array((0,d,0)),1.1,orr,cote=8)
    M=T(0,-56,24.6)
    f.plaque([(-10,-10),(10,-10),(10,10),(-10,10)],lambda d,x,y:np.minimum(d,1.8)+1.4,orr,M=M,pas=1.6,chant=1.,angle=20)
    f.plaque([(-7.4,-7.4),(7.4,-7.4),(7.4,7.4),(-7.4,7.4)],lambda d,x,y:.4+0*x,f.jade,M=M@T(0,0,2.8),pas=1.6,chant=.6)
    f.balayer(trois(volute(0,0,5,1.,0,1.5),4.2),((0,.6),(.5,1.1),(1,.5)),orr,M=M,cote=8)
    f.pampille(-12,-66,27,40,8.5,rouge);f.pampille(12,-66,27,34,8.5,soie_or(f))
    return Rx(7)@Ry(-15)


@recette('thousand_mantle',halo=.9)
def _(f):
    """Mante de cérémonie faite de visages : quatre rangs de masques, et derrière chaque œil, quelqu'un."""
    po=f.toile('Pourpre',(.38,.035,.10),(.050,.004,.018),lustre=.8);dbl=f.toile('PourpreFond',(.55,.26,.06),(.10,.035,.010))
    orr=f.or_vif;lum=f.lueur((1.,.62,.18),3.4)
    V=pan(f,po,dbl,h=130,cou=16,epaules=45,ourlet=66,ouvert=(9,20),plis=12,creux=8,graine=12,liseres={'ourlet':orr,'gauche':orr,'droite':orr},r_lis=1.8)
    mats=[f.ivoire_poli,orr,f.lisse_mat('MasqueRouge',(.50,.045,.030),.28,0.,.8),f.ivoire_poli,f.lisse_mat('MasqueJade',(.10,.44,.32),.28,0.,.8),f.ivoire_poli,f.lisse_mat('MasqueNoir',(.045,.040,.055),.22,.2,1.)]
    r=np.random.default_rng(7)
    for j,(s,n,k) in enumerate(((.60,11,1.26),(.45,12,1.24),(.30,12,1.18),(.165,11,1.06))):
        for i in range(n):
            g=(i+.55)/(n+.1)
            if .33<g<.67:continue
            M=sur(V,s,g,4.+j*.7)@Rz(r.uniform(-7,7))@Rx(-7)@Ech(k)
            f.masque(8.2,10.8,mats[int(r.integers(0,len(mats)))],M=M,bouche=(i+j)%3!=0,yeux=('amande','rond','amande')[(i*2+j)%3])
            for q in (1,-1):f.boule(q*3.5,1.1,1.8,1.7,lum,(1.25,.7,.3),M=M,n=12)
    # collerette d'or en rayons
    C=T(0,2,-9)@Rx(-12)
    for a in np.linspace(-78,78,11):f.lame([(0,17),(0,40-abs(a)*.08)],((0,3.),(.55,4.6),(1,.3)),((0,1.6),(1,.3)),orr,M=C@Rz(a),n=16)
    f.balayer(trois(ovale(19,19,50,0,0,-6,186)),3.,orr,M=C);
    for a in np.linspace(-65,65,6):f.boule(0,31,1.6,2.2,f.rubis,M=C@Rz(a),n=16)
    M=T(0,-14,25)
    f.masque(13,17,orr,M=M,creux=f.encre)
    for q in (1,-1):f.boule(q*5.5,1.8,2.6,2.6,lum,(1.25,.62,.3),M=M)
    f.facettes(3.6,2,2,f.rubis,8,M=M@T(0,11,7.6))
    f.pampille(-7,-33,26,34,8,soie_rouge(f));f.pampille(7,-33,26,34,8,soie_or(f))
    return Rx(10)@Ry(-20)

# — Arcs. Debout, ventre à gauche, corde à droite. —

def branche(points,s,n=12):
    """Demi-arc donné vers le haut ; s=-1 le retourne vers le bas."""
    return lisse(np.array(points,float)*np.array((1,s)+(1,)*(len(points[0])-2)),n)


def corde_arc(f,h,b,mat,r=1.1,x=None):
    f.balayer([(*h,0),((h[0]+b[0])/2+(x or 0),(h[1]+b[1])/2,0),(*b,0)] if x else [(*h,0),(*b,0)],r,mat,cote=8,n=30)


def pose_arc(incline=40,roulis=-16,tangage=-10):return Rz(-incline)@Rx(tangage)@Ry(roulis)


@recette('rib_bow')
def _(f):
    """Deux côtes de Titan ligaturées dos à dos ; la sève colle la poignée."""
    for s in (1,-1):
        P=branche([(-34,-14),(-34,12),(-29,44),(-14,74),(8,93),(17,100)],s)
        f.balayer(P,((0,6.6),(.3,8.8),(.7,6.6),(.94,3.4),(1,2.6)),f.os,ep=((0,6.),(.3,6.6),(1,2.4)),section=[(math.cos(a)*(1.1 if math.cos(a)>0 else .9),math.sin(a)) for a in np.linspace(0,6.283,16,endpoint=False)])
        f.balayer(lisse([(17,s*100,0),(22,s*103,0),(25,s*99,0)],6),((0,2.6),(1,1.)),f.os)
        for t in (.42,.68):
            q=P[int(t*(len(P)-1))]
            f.ligature(-5,5,8.2-2.6*t,fibre(f),1.7,M=T(q[0],q[1],0)@Rz(-s*math.degrees(math.atan2(q[0]+34,abs(q[1])))*1.1))
        f.boule(-41,s*20,0,4.6,f.ambre,(1,1.4,1));f.boule(-39.6,s*29,1,2.8,f.ambre,(1,1.3,1))
    f.ligature(-15,15,9.4,f.cuir(),2.6,M=T(-34,0,0));f.ligature(-19,-14,9.8,fibre(f),1.8,M=T(-34,0,0));f.ligature(14,19,9.8,fibre(f),1.8,M=T(-34,0,0))
    corde_arc(f,(20,101),(20,-101),fibre(f),1.6)
    return pose_arc(40)


@recette('gull_bow')
def _(f):
    """Les branches sont deux ailes de goéland en plané ; les rémiges ont le bout noir."""
    b=f.bois_pale
    blanc=f.lisse_mat('PlumeBlanche',(.84,.88,.92),.5,0.,.15);gris=f.lisse_mat('PlumeGrise',(.30,.38,.46),.5,0.,.15);noir=f.lisse_mat('PlumeBout',(.030,.034,.050),.45,0.,.3)
    for s in (1,-1):
        P=branche([(-22,0),(-27,14),(-44,34),(-46,54),(-28,78),(0,94),(16,98)],s,14)
        f.balayer(P,((0,5.6),(.3,5.8),(.7,4.),(1,1.8)),b,ep=((0,6.),(1,2.)))
        for i in range(9):
            t=.24+i*.078;q=P[int(t*(len(P)-1))];L=17+13*math.sin(math.pi*(i+1.5)/10)+i*1.4
            ang=(118-i*9.5)
            m=blanc if i<4 else (gris if i<6 else noir)
            f.plume(L,5.4,m,f.lisse_mat('Rachis',(.75,.70,.60),.4),M=T(q[0]-1,q[1],1.4-i*.35)@(Ech(1,s,1))@Rz(ang),courbe=-.18,fentes=1,graine=i)
        f.boule(P[-1][0],P[-1][1],0,3.,f.laiton)
        q=P[int(.21*(len(P)-1))];virole(f,0,7.4,7,f.laiton,M=T(q[0],q[1],0)@Rz(s*38))
    f.ligature(-11,11,7.,f.cuir_bleu,2.2,M=T(-23.4,0,0))
    corde_arc(f,(16,97),(16,-97),fibre(f),1.2)
    f.boule(-31,0,0,4.6,f.laiton,(.7,1.2,1))
    return pose_arc(42,-12)


@recette('current_bow')
def _(f):
    """Trois filets d'eau tressés figés en arc ; chaque pointe se referme en vague."""
    eau=f.verre('JadeVif',(.014,.26,.24),(.30,.94,.80),.45)
    for s in (1,-1):
        P=branche([(-32,0),(-37,16),(-36,42),(-22,68),(0,82),(14,95)],s,14)
        n=len(P);t=np.linspace(0,1,n);tan=np.gradient(P,axis=0);tan/=np.linalg.norm(tan,axis=1)[:,None];no=np.stack([tan[:,1],-tan[:,0]],1)
        for k,m in enumerate((eau,f.or_vif,f.jade)):
            a=t*8.5+k*2*np.pi/3;e=np.interp(t,(0,.2,.8,1),(3.2,5.4,3.6,.6))
            Q=np.column_stack([P+no*(np.cos(a)*e)[:,None],np.sin(a)*e])
            f.balayer(Q,((0,3.8),(.3,4.6 if k!=1 else 2.4),(.8,3.2 if k!=1 else 1.6),(1,1.6)),m,cote=12)
        q=P[-1]
        v=volute(q[0]-9.5,q[1]+1,10,2.,0,.92,40);v=np.stack([v[:,0],(v[:,1]-q[1])*s*s+q[1]],1)
        if s<0:v[:,1]=2*q[1]-v[:,1]
        f.balayer(trois(v),((0,3.4),(.5,2.8),(1,1.)),eau);f.balayer(trois(v,2.6),((0,1.2),(1,.5)),f.or_vif,cote=8)
        for x,y,r in ((-17,17,2.),(-23,11,1.4)):f.boule(q[0]+x+4,q[1]+s*(y-6),1,r,f.lueur((.40,1.,.86),1.4))
        virole(f,0,9.6,6,f.or_vif,M=T(-34,s*15,0)@Rz(s*8))
        f.plaque([(0,0),(7,7),(9,18),(4,30),(1,18),(-4,8)],lambda d,x,y:np.minimum(d,1.6)+.4,f.nacre,M=T(-41,s*17,5)@Ech(1,s,1)@Rz(10),pas=1.6,chant=.6)
    f.ligature(-13,13,7.8,f.cuir_bleu,2.2,M=T(-32.6,0,0))
    f.facettes(6,4,3,f.cristal_jade,8,M=T(-41,0,2)@Ry(-60));f.bague(0,0,0,6.4,1.2,f.or_vif,axe='z',M=T(-41,0,2)@Ry(-60))
    corde_arc(f,(14,94),(14,-94),soie_blanche(f),1.1)
    return pose_arc(41,-14)


@recette('squall_bow',halo=1.05)
def _(f):
    """Arc d'acier brisé par le vent ; la corde est un éclair qui n'en finit pas de tomber."""
    ac=f.metal('AcierOrage',(.62,.72,.98),(.10,.135,.25),(.008,.012,.034),.26,.12,.6,.10)
    lum=f.lueur((.36,.74,1.),5.)
    for s,c in ((1,[(-26,-4),(-36,10),(-28,30),(-44,42),(-30,64),(-34,78),(-6,92),(16,106)]),(-1,[(-26,-4),(-38,12),(-30,26),(-46,46),(-26,60),(-28,78),(-8,86),(16,98)])):
        P=np.array(c,float)*np.array((1,s))
        w=[6,7,6.4,7.4,6,5.4,4.4,.6]
        g=[];d=[]
        T_=np.gradient(P,axis=0);T_/=np.linalg.norm(T_,axis=1)[:,None];N_=np.stack([T_[:,1],-T_[:,0]],1)
        cont=np.vstack([P+N_*np.array(w)[:,None],(P-N_*np.array(w)[:,None])[::-1]])
        f.plaque(cont,lambda q,x,y:np.minimum(q*1.05,5.4),[ac,f.argent],pas=1.8,chant=.5,angle=18,retraits=(3.,),zone=lambda q,x,y:(q<2.6)*1)
        f.balayer(trois(P[1:-1]*np.array((1,1)),5.),((0,.6),(.5,1.5),(1,.5)),lum,n=60,cote=8)
        # éclats de vent sur le dos
        for i,(L,a) in enumerate(((22,60),(18,40),(14,22))):
            q=P[(3,4,6)[i]]
            f.lame([(0,0),(-2,L)],((0,4.),(.3,3.6),(1,.2)),2.4,ac,f.argent,M=T(q[0]-3,q[1],0)@Ech(1,s,1)@Rz(a+20),n=20)
        f.balayer(trois(volute(P[3][0]-4,P[3][1]+s*2,13,2.4,90*s,s*1.1),7),((0,.5),(.5,2.),(1,.8)),f.argent)
    # l'éclair-corde
    r=np.random.default_rng(6)
    y=np.linspace(105,-97,17);x=16+np.where(np.arange(17)%2,5.,-5.)*r.uniform(.5,1.2,17);x[0]=x[-1]=16
    f.balayer(np.stack([x,y,0*y],1),((0,1.),(.5,2.3),(1,1.)),lum,n=170,cote=8)
    for i,d in ((4,1),(8,-1),(12,1)):
        f.balayer(np.array([(x[i],y[i],0),(x[i]+9*d,y[i]-7,2),(x[i]+6*d,y[i]-13,2),(x[i]+17*d,y[i]-22,3)]),((0,1.6),(1,.3)),lum,n=36,cote=8)
    f.ligature(-14,14,7.4,f.cuir_noir,2.3,M=T(-27.5,0,0));
    for s in (1,-1):virole(f,s*16,8.8,5,f.argent,M=T(-28,0,0))
    f.facettes(6.6,4,3,f.saphir,8,M=T(-35,0,4)@Ry(-50))
    return pose_arc(40,-10)


@recette('skyline_thread',halo=1.15)
def _(f):
    """Un demi-cercle d'or, le ciel d'un côté, et pour corde la ligne d'horizon où le soleil affleure."""
    nuit=f.trempe('EmailAube',(.012,.040,.13),(.85,.26,.13),(.006,.012,.045),-60,96,rug=.18,grain=.1,relief=.03,metal=.25)
    lum=f.lueur((1.,.66,.26),4.5)
    ex=ovale(94,94,110,6,0,97,263);inn=ovale(78,82,90,9,0,262,98)
    c=np.vstack([ex,inn])
    f.plaque(c,lambda d,x,y:np.minimum(d*.9,3.2)+1.,nuit,pas=2.,chant=.6,angle=30)
    f.balayer(trois(ex),((0,1.4),(.5,3.6),(1,1.4)),f.or_vif,ep=((0,2.),(.5,5.),(1,2.)));f.balayer(trois(inn),((0,1.2),(.5,2.4),(1,1.2)),f.or_vif,ep=((0,2.),(.5,4.6),(1,2.)))
    # étoiles incrustées, reliées
    r=np.random.default_rng(9);pr=None
    for i,a in enumerate((112,124,139,150,165,196,209,222,236,248)):
        R=86.5+r.uniform(-3,3);x,y=7+R*math.cos(math.radians(a)),R*math.sin(math.radians(a))
        f.facettes(2.7+(i%3==0)*1.5,1.4,1,f.lueur((1.,.90,.66),2.4),4,M=T(x,y,4.6))
        if pr and a!=196:f.balayer([pr,(x,y,4.5)],.5,f.or_vif,n=6,cote=6)
        pr=(x,y,4.5)
    for s in (1,-1):
        f.balayer(lisse([(-3,s*93,0),(9,s*97,0),(17,s*92,0),(13,s*85,0)],10),((0,4.6),(.6,3.),(1,1.)),f.or_vif)
        f.lame([(0,0),(0,20)],((0,4.4),(1,.2)),2.4,f.or_vif,M=T(-6,s*92,0)@Rz(0 if s>0 else 180)@Rz(18*s),n=14)
    # l'horizon
    f.balayer([(9,95,0),(9,0,0),(9,-95,0)],((0,.7),(.5,2.),(1,.7)),lum,n=60,cote=10)
    so=ovale(20,20,40,9,0,90,270)
    f.plaque(so,lambda d,x,y:np.minimum(d,2)+1.4,f.verre('Soleil',(1.,.30,.03),(1.,.74,.26),1.5),pas=2.2,chant=.6)
    for k,a in enumerate((104,126,148,180,212,234,256)):
        q=math.radians(a);f.balayer([(9+24*math.cos(q),24*math.sin(q),0),(9+(36 if k%2 else 32)*math.cos(q),(36 if k%2 else 32)*math.sin(q),0)],((0,1.8),(1,.4)),lum,n=8,cote=8)
    # poignée
    f.balayer(trois(ovale(88,88,30,6,0,169,191)),((0,6.4),(.5,7.4),(1,6.4)),f.cuir_bleu,ep=8.4)
    f.balayer(np.array([(6+(88+8.2*math.cos(u*36))*math.cos(math.radians(170+20*u)),(88+8.2*math.cos(u*36))*math.sin(math.radians(170+20*u)),9.2*math.sin(u*36)) for u in np.linspace(0,1,170)]),1.1,f.or_vif,cote=8)
    for a in (167,193):f.bague(0,0,0,8.4,2.6,f.or_vif,M=T(6+88*math.cos(math.radians(a)),88*math.sin(math.radians(a)),0)@Rz(a-180))
    return pose_arc(38,-10,-8)


@recette('flue_bow')
def _(f):
    """Des tuyaux de poêle coudés et rivetés ; le tirage siffle dans la poignée de verre."""
    for s in (1,-1):
        pts=[(-26,s*12),(-30,s*36),(-22,s*62),(2,s*84),(14,s*100)]
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            a,b=np.array((*a,0.)),np.array((*b,0.));r=7.6-i*1.15
            f.balayer([a,b],((0,r),(1,r-.9)),(f.fer,f.rouille)[i%2],n=6,cote=20)
            d=(b-a)/np.linalg.norm(b-a);ang=math.degrees(math.atan2(d[1],d[0]))-90
            f.tourner([(r*.9,-3.6),(r+1.8,-2.8),(r+1.8,2.8),(r*.9,3.6)],(f.rouille,f.fer)[i%2],20,M=T(*a)@Rz(ang),angle=20)
            for q in range(5):f.boule(0,0,r+2.,1.25,f.laiton,M=T(*a)@Rz(ang)@Ry(q*72+20),n=12)
        e=np.array((*pts[-1],0.));f.tourner([(3.4,-2),(5.4,0),(5.8,6),(4.2,6.4),(3.,2)],f.rouille,20,M=T(*e)@Rz(-(0 if s>0 else 180)-s*36 if s>0 else 180+36),angle=20)
        f.tourner([(.1,4),(3.8,4)],f.lueur((1.,.34,.05),4.),20,M=T(*e)@Rz(-36 if s>0 else 216))
        # petites cheminées sur le dos
        for (x,y),a in (((-31,30),66),((-27,54),40)):
            M=T(x,s*y,0)@Ech(1,s,1)@Rz(a);f.tourner([(2.9,0),(2.9,10),(4.4,10),(4.4,13),(2.6,13.4),(2.2,8)],f.fer,16,M=M,angle=20)
    # poignée : ampoule de verre sous deux brides
    f.tourner(lisse([(5.4,-13),(8.6,-7),(9.4,0),(8.6,7),(5.4,13)],8),f.verre_four,28,M=T(-25.5,0,0),angle=60)
    for a in range(6):f.balayer(lisse([(6.4,-13,0),(10.4,-6,0),(11,0,0),(10.4,6,0),(6.4,13,0)],6),1.2,f.fer,M=T(-25.5,0,0)@Ry(a*60),cote=8)
    corde_arc(f,(16,101),(16,-101),f.fer,1.3)
    return pose_arc(41,-14)


@recette('beacon_bow',halo=.8)
def _(f):
    """La lanterne d'un phare éteint pour poignée, ses pylônes pour branches ; la lentille est fendue."""
    noir=f.metal('FerPhare',(.52,.60,.68),(.075,.095,.125),(.006,.010,.018),.36,.13,0.,.2)
    blanc=f.lisse_mat('Chaux',(.74,.76,.76),.6,0.,.1)
    for s in (1,-1):
        A=branche([(-40,18),(-42,40),(-30,68),(-4,90),(15,101)],s,14);B=branche([(-24,18),(-27,38),(-18,60),(2,82),(15,101)],s,14)
        n=len(A)
        for z in (3.4,-3.4):
            f.balayer(np.column_stack([A,np.linspace(z,z*.1,n)]),((0,2.5),(1,1.4)),noir,cote=8);f.balayer(np.column_stack([B,np.linspace(z,z*.1,n)]),((0,2.),(1,1.2)),noir,cote=8)
            for i in range(9):
                a=int((n-6)*i/9.5);b=int((n-6)*(i+1)/9.5)
                f.balayer([(*A[a],z*(1-a/n)),(*B[b],z*(1-b/n))] if i%2 else [(*B[a],z*(1-a/n)),(*A[b],z*(1-b/n))],1.15,f.or_vif,n=4,cote=6)
        f.boule(15,s*101,0,3.4,f.or_vif)
        f.tourner([(13,0),(14.6,1.4),(14.6,4),(12,5)],noir,28,M=T(-32,s*15,0)@(Rz(180) if s<0 else Rz(0)),angle=20)
    # lanterne
    C=T(-32,0,0)
    f.tourner([(12.4,-15),(12.8,0),(12.4,15)],f.verre('LentilleMorte',(.030,.060,.085),(.34,.52,.60),.12,.05),24,M=C,angle=60)
    for y in (-9,-4.5,4.5,9):f.bague(0,y,0,12.9,.9,f.verre('LentilleMorte',(.030,.060,.085),(.34,.52,.60),.12,.05),M=C)
    for a in range(8):f.balayer([(0,-16,13.6),(0,16,13.6)],1.2,f.or_vif,M=C@Ry(a*45+10),n=4,cote=8)
    for y in (-15,15):f.bague(0,y,0,14,1.8,f.or_vif,M=C)
    # fêlure, un reste de veille
    f.balayer(np.array([(-3,12,13.2),(1,6,13.4),(-3,1,13.6),(3,-4,13.4),(-1,-11,13.2)]),((0,.4),(.5,1.5),(1,.4)),f.lueur((.42,.86,1.),3.),M=C@Ry(-12),n=30,cote=8)
    f.boule(0,0,0,5.6,f.lueur((.30,.62,.82),.9),M=C)
    # galerie et girouette
    f.balayer([(-46,0,0),(-58,0,0)],((0,3.),(1,1.4)),f.or_vif,n=5);f.lame([(0,0),(0,17)],((0,5.6),(.35,5),(1,.2)),1.8,f.or_vif,M=T(-56,0,0)@Rz(90),n=12)
    corde_arc(f,(15,100),(15,-100),f.argent,1.1)
    return pose_arc(41,-16)


@recette('last_glow',halo=1.15)
def _(f):
    """Bois brûlé jusqu'à la braise ; les pointes finissent en flamme et la poignée garde une mèche."""
    br,n=f.neuve('Braises',Roughness=.7)
    c=n.coord()
    fis=n.noeud('ShaderNodeTexVoronoi',{'Vector':n.coord((1,.42,1)),'Scale':.17,'Randomness':1.},feature='DISTANCE_TO_EDGE').outputs['Distance']
    y=n.calc('ABSOLUTE',n.noeud('ShaderNodeSeparateXYZ',{0:c}).outputs['Y'])
    chaud=n.calc('MULTIPLY_ADD',y,.0080,-.02,borne=True)
    fe=n.calc('MULTIPLY',n.calc('SUBTRACT',1.,n.calc('MULTIPLY',fis,n.calc('SUBTRACT',14.,n.calc('MULTIPLY',chaud,7.5))),borne=True),n.calc('ADD',chaud,.25))
    n.pose(Base_Color=n.rampe(n.bruit(c,.12,6.,.65),((.35,(.008,.006,.007)),(.65,(.070,.045,.036)))),Emission_Color=n.rampe(fe,((.15,(.45,.02,.0)),(.55,(1.,.20,.02)),(.95,(1.,.66,.20)))),Emission_Strength=n.calc('MULTIPLY',n.calc('POWER',fe,1.6),6.),Normal=n.bosse(fis,1.,3.))
    fl=lambda e,c=(1.,.36,.05):f.lueur(c,e)
    for s in (1,-1):
        P=branche([(-34,2),(-38,22),(-34,48),(-18,72),(2,84),(12,92)],s,14)
        f.balayer(P,((0,6.4),(.3,8.2),(.7,6.4),(1,3.4)),br,ep=((0,6.),(.4,6.4),(1,3.)),section=[(math.cos(a)*(1+.16*math.sin(a*3)),math.sin(a)*(1+.12*math.cos(a*4))) for a in np.linspace(0,6.283,18,endpoint=False)],angle=50)
        # flammes des pointes
        for (dx,dy,a,L,w,e,cc) in ((0,0,-8,34,8.,2.2,(1.,.24,.03)),(-7,-7,22,25,6.,1.8,(1.,.20,.02)),(1,0,-6,22,4.6,3.6,(1.,.68,.22)),(-20,-16,38,17,4.6,1.8,(1.,.24,.03))):
            ax=lisse([(0,0),(w*.45,L*.35),(-w*.35,L*.7),(w*.25,L)],8)
            f.lame(ax,((0,w*.5),(.28,w),(1,.1)),((0,w*.5),(1,.2)),f.verre('Flamme%d'%int(L),(.85,.10,.006),(1.,.62,.14),e*.8),M=T(12+dx,s*(90+dy),1.5)@Ech(1,s,1)@Rz(a),section='fine',n=30,angle=60)
        for x,y,r in ((2,132,1.8),(20,122,1.4),(-14,118,1.5)):f.boule(x,s*(y-8),2,r,fl(4.,(1.,.50,.12)),(1,1.4,1))
        for q in (18,):
            f.tourner([(8,-3),(10.4,-2),(10.4,2),(8,3)],f.or_vif,10,M=T(-37,s*q,0),angle=20)
    # lanterne-mèche dans la poignée
    C=T(-37,0,0)
    f.tourner(lisse([(.1,-6),(3.6,-4),(4.2,1),(2.2,7),(.1,13)],8),fl(4.4,(1.,.70,.26)),24,M=C,angle=80)
    for a in range(6):f.balayer(lisse([(0,-16,7),(0,-9,11.6),(0,0,12.6),(0,9,11.6),(0,16,7)],6),((0,2.2),(.5,1.5),(1,2.2)),f.or_vif,M=C@Ry(a*60+12),cote=8)
    f.bague(0,0,0,12.6,1.1,f.or_vif,M=C)
    f.balayer([(13,92,0),(11,0,0),(13,-92,0)],((0,1.7),(.5,1.),(1,1.7)),fl(3.,(1.,.42,.08)),n=40,cote=8)
    return pose_arc(41,-14)


# ───────────────────────────────── commandes ─────────────────────────────────

def fabriquer(ident,o):
    fait,regl=RECETTES[ident]
    s=studio(o.pixels,regl.get('qualite',1.)*o.qualite if not isinstance(o.qualite,int) else int(o.qualite*regl.get('qualite',1.)),o.fils)
    f=Forge(s,graine=sum(map(ord,ident)))
    pose=fait(f)
    cadrer(s,f,pose or pose_arme())
    essais=Path(o.essais);essais.mkdir(parents=True,exist_ok=True)
    exr=essais/(ident+'.exr')
    s.render.filepath=str(exr)
    bpy.ops.render.render(write_still=True)
    im=finir(exr,regl.get('halo',1.),regl.get('expo',1.))
    if not o.garder:exr.unlink()
    Path(o.sortie).mkdir(parents=True,exist_ok=True)
    im.save(Path(o.sortie)/(ident+'.png'),optimize=True)
    return im


def planche(sortie,fichier,noms,cote=160,colonnes=9,fond=(4,18,27),legende=True):
    from PIL import Image,ImageDraw,ImageFont
    noms=[n for n in noms if (Path(sortie)/(n+'.png')).exists()]
    pas=cote+12;h=pas+(14 if legende else 0)
    L=(len(noms)+colonnes-1)//colonnes
    im=Image.new('RGBA',(colonnes*pas+12,L*h+12),(*fond,255))
    d=ImageDraw.Draw(im)
    for i,n in enumerate(noms):
        x,y=12+(i%colonnes)*pas,12+(i//colonnes)*h
        v=Image.open(Path(sortie)/(n+'.png')).convert('RGBA')
        p=np.asarray(v,np.float32)/255
        if cote!=COTE:
            q=reduire(p.copy(),cote) if cote<COTE else p
            v=Image.fromarray((q*255+.5).astype(np.uint8),'RGBA')
        im.alpha_composite(v,(x,y))
        if legende:d.text((x+2,y+cote),n,fill=(150,170,175,255))
    im.convert('RGB').save(fichier)
    print('planche',fichier,len(noms))


def verifier(sortie):
    from PIL import Image
    defauts=[];empreintes={}
    noms=[i for i,*_ in attendus()]
    for n in noms:
        p=Path(sortie)/(n+'.png')
        if not p.exists():defauts.append(n+' : absent');continue
        im=Image.open(p)
        if im.size!=(COTE,COTE) or im.mode!='RGBA':defauts.append('%s : %s %s'%(n,im.size,im.mode));continue
        a=np.asarray(im)
        plein=(a[...,3]>128)
        if plein.mean()<.03:defauts.append(n+' : presque vide')
        if a[...,3][plein].size and a[...,:3][plein].std()<6:defauts.append(n+' : sans relief')
        ys,xs=np.where(plein)
        if len(xs):
            r=max(np.ptp(xs),np.ptp(ys))+1
            if not .78<=r/COTE<=.92:defauts.append('%s : occupe %.0f %%'%(n,100*r/COTE))
        if a[0,:,3].max() or a[-1,:,3].max() or a[:,0,3].max() or a[:,-1,3].max():defauts.append(n+' : touche le bord')
        empreintes[n]=np.asarray(im.resize((48,48),Image.LANCZOS),np.float32)
    # Paires qui se ressemblent trop à 48 px (forme et couleur).
    k=list(empreintes);proches=[]
    for i,x in enumerate(k):
        for y in k[i+1:]:
            A,B=empreintes[x],empreintes[y]
            a,b=A[...,3]/255,B[...,3]/255
            forme=np.minimum(a,b).sum()/np.maximum(a,b).sum()
            ton=np.abs(A[...,:3]*a[...,None]-B[...,:3]*b[...,None]).sum()/(255*3*np.maximum(a,b).sum())
            proches.append((ton/max(.05,forme),x,y,forme,ton))
    proches.sort()
    print(len(noms),'attendus,',len(noms)-sum('absent' in d for d in defauts),'présents')
    print('défauts :',defauts or 'aucun')
    print('paires les plus proches :',*['%s/%s forme %.2f écart %.2f'%(x,y,f,t) for _,x,y,f,t in proches[:12]],sep='\n  ')
    return not defauts


def principal():
    q=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument('--kit',default='')
    q.add_argument('--sortie',required=True)
    q.add_argument('--essais',default='/tmp/icones_armes')
    q.add_argument('--seules',default='')
    q.add_argument('--pixels',type=int,default=512)
    q.add_argument('--qualite',type=int,default=96)
    q.add_argument('--fils',type=int,default=2)
    q.add_argument('--garder',action='store_true')
    q.add_argument('--refaire',action='store_true',help='refait aussi les icônes déjà présentes')
    q.add_argument('--planche',default='')
    q.add_argument('--cote',type=int,default=160)
    q.add_argument('--colonnes',type=int,default=9)
    q.add_argument('--verifier',action='store_true')
    o=q.parse_args()
    noms=[n for n in o.seules.split(',') if n] or [i for i,*_ in attendus()]
    if o.verifier:sys.exit(0 if verifier(o.sortie) else 1)
    if o.planche:planche(o.sortie,o.planche,noms,o.cote,o.colonnes);return
    for n in noms:
        if n not in RECETTES:print(n,'sans recette');continue
        if not (o.refaire or o.seules) and (Path(o.sortie)/(n+'.png')).exists():continue
        t=time.time()
        fabriquer(n,o)
        print('%s %.1f s'%(n,time.time()-t),flush=True)


if __name__=='__main__':principal()
