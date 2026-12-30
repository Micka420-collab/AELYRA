# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • icônes d'objets, lot 3 : ressources, vivres, matières, quêtes, nourriture,
évolutions et apparences de monture, plus la bourse d'or (`or.png`).

Un petit atelier paramétrique (tournage, fils, roches, cristaux, étoffes, papiers,
repoussé) puis une recette par objet. Chaque icône est modelée et rendue avec Blender
(Cycles), étalonnée en virgule flottante, puis recadrée à 86 % d'un carré transparent.

    export AELYRA_KIT=/chemin/du/kit/sources
    python icones_matieres.py --sortie DOSSIER [--kit DOSSIER] [--seules jade_shard,or]
                              [--taille 256] [--rendu 512] [--echantillons 64] [--refaire]
    python icones_matieres.py --sortie DOSSIER --planche planche.png     (planche contact)
    python icones_matieres.py --sortie DOSSIER --verifier                (identifiants, tailles)

Dépendances de fabrication seulement : bpy, numpy, Pillow et le kit d'orfèvrerie.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import json
import math
import os
import random
import sys
from pathlib import Path

import numpy as np

pi=math.pi
CATEGORIES=('resource','consumable','material','quest','feed','mount_evolution','mount_skin')
DEPOT=Path(__file__).resolve().parents[3]
RECETTES={}


def options():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sortie',required=True)
    p.add_argument('--kit',default=os.environ.get('AELYRA_KIT'))
    p.add_argument('--seules',default='')
    p.add_argument('--taille',type=int,default=256)
    p.add_argument('--rendu',type=int,default=512)
    p.add_argument('--echantillons',type=int,default=64)
    p.add_argument('--fils',type=int,default=2)
    p.add_argument('--refaire',action='store_true')
    p.add_argument('--planche')
    p.add_argument('--verifier',action='store_true')
    return p.parse_args()


# ================================================================ Géométrie pure
def courbe(points,n=10,ferme=False):
    """Catmull-Rom centripète simplifié : passe par tous les points, en 2D ou en 3D."""
    p=np.asarray(points,float)
    k=len(p)
    sortie=[]
    tours=k if ferme else k-1
    for i in range(tours):
        if ferme:a,b,c,d=p[(i-1)%k],p[i],p[(i+1)%k],p[(i+2)%k]
        else:
            b,c=p[i],p[i+1]
            a=p[i-1] if i else 2*b-c
            d=p[i+2] if i+2<k else 2*c-b
        for j in range(n):
            t=j/n
            sortie.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    if not ferme:sortie.append(p[-1])
    return np.array(sortie)


def suivre(cles,t):
    """Profil adouci ((position, valeur), …), nombre ou fonction."""
    if callable(cles):return cles(t)
    if not isinstance(cles,(tuple,list)):return cles
    if t<=cles[0][0]:return cles[0][1]
    for (a,x),(b,y) in zip(cles,cles[1:]):
        if t<=b:
            q=(t-a)/(b-a) if b>a else 1.
            q=q*q*(3-2*q)
            return x+(y-x)*q
    return cles[-1][1]


def rvb(h,gain=1.):
    """'#rrggbb' sRGB vers linéaire."""
    if not isinstance(h,str):return tuple(h)
    if len(h)==4:h='#'+''.join(c*2 for c in h[1:])
    v=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(gain*(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in v)


def meler(a,b,t):
    a,b=rvb(a),rvb(b)
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def cercle2(r,n=64,depart=0.,rx=None):
    return [((rx or r)*math.cos(depart+2*pi*i/n),r*math.sin(depart+2*pi*i/n)) for i in range(n)]


# ================================================================ Établi : matières et formes
class Etabli:
    """Formes et matières d'une icône. Repère de l'objet : x à droite, y au fond, z en haut."""

    def __init__(self,scene,atelier,graine=1):
        import bpy
        self.bpy=bpy
        self.s=scene
        self.k=atelier
        self.alea=random.Random(graine)
        self.cache={}
        self.lueur_exterieure=None
        self.pose(28,-28)

    # ------------------------------------------------ cadrage
    def pose(self,plongee=28.,lacet=-28.,roulis=0.):
        """Trois quarts : plongée de l'œil, rotation sur pied et penché dans l'image (degrés)."""
        self.vue=(plongee,lacet,roulis)

    def halo(self,couleur,rayon=9.,force=.5):
        self.lueur_exterieure=(rvb(couleur),rayon,force)

    def groupe(self):
        return Groupe(self)

    # ------------------------------------------------ matières
    def _m(self,cle,faire):
        if cle not in self.cache:self.cache[cle]=faire()
        return self.cache[cle]

    def peint(self,sombre,clair,milieu=None,arete=None,metal=0.,rugo=.5,grain=.12,relief=.12,ao=7.,creux=None,
              vernis=0.,lueur=None,force=0.,ssr=0.,velours=0.,degrade=.35,usure=1.7,detail=6.,etire=None,distorsion=.25,
              facettes=0.,seuils=(.30,.52,.74)):
        """Matière peinte : trois tons mêlés au bruit, creux assombris, arêtes éclaircies, dégradé vertical."""
        cle=('peint',str((sombre,clair,milieu,arete,metal,rugo,grain,relief,ao,creux,vernis,lueur,force,ssr,velours,
             degrade,usure,detail,etire,distorsion,facettes,seuils)))
        return self._m(cle,lambda:self._peint(rvb(sombre),rvb(clair),rvb(milieu) if milieu else None,
            rvb(arete) if arete else None,metal,rugo,grain,relief,ao,rvb(creux) if creux else None,vernis,lueur,force,ssr,
            velours,degrade,usure,detail,etire,distorsion,facettes,seuils))

    def _peint(self,sombre,clair,milieu,arete,metal,rugo,grain,relief,ao,creux,vernis,lueur,force,ssr,velours,degrade,
               usure,detail,etire,distorsion,facettes,seuils):
        m=self.bpy.data.materials.new('Peint')
        m.use_nodes=True
        n=m.node_tree.nodes;L=m.node_tree.links
        p=n['Principled BSDF']
        E=lambda q,k,v:setattr(q.inputs[k],'default_value',v)
        E(p,'Metallic',metal);E(p,'Roughness',rugo);E(p,'Coat Weight',vernis);E(p,'Coat Roughness',.12)
        if ssr:
            E(p,'Subsurface Weight',ssr);E(p,'Subsurface Radius',(1.,.55,.35));E(p,'Subsurface Scale',3.)
        if velours:E(p,'Sheen Weight',velours);E(p,'Sheen Roughness',.4)
        milieu=milieu or tuple((a*.45+b*.55) for a,b in zip(sombre,clair))
        geo=n.new('ShaderNodeNewGeometry')
        source=geo.outputs['Position']
        if etire:
            mp=n.new('ShaderNodeMapping');E(mp,'Scale',etire)
            L.new(source,mp.inputs['Vector']);source=mp.outputs['Vector']
        b=n.new('ShaderNodeTexNoise')
        E(b,'Scale',grain);E(b,'Detail',detail);E(b,'Roughness',.58);E(b,'Distortion',distorsion)
        L.new(source,b.inputs['Vector'])
        r=n.new('ShaderNodeValToRGB');e=r.color_ramp.elements
        e[0].position,e[0].color=seuils[0],(*sombre,1.)
        e[1].position,e[1].color=seuils[2],(*clair,1.)
        x=e.new(seuils[1]);x.color=(*milieu,1.)
        L.new(b.outputs['Fac'],r.inputs['Fac'])
        couleur=r.outputs['Color']
        def mix(fac,a,bb,mode='MIX',clamp=True):
            q=n.new('ShaderNodeMix');q.data_type='RGBA';q.blend_type=mode;q.clamp_factor=clamp
            for sock,v in (('Factor',fac),('A',a),('B',bb)):
                if isinstance(v,tuple):q.inputs[sock].default_value=(*v,1.)
                elif isinstance(v,float):q.inputs[sock].default_value=v
                else:L.new(v,q.inputs[sock])
            return q.outputs['Result']
        def calc(op,a,bb=None,borne=False):
            q=n.new('ShaderNodeMath');q.operation=op;q.use_clamp=borne
            for i,v in enumerate((a,bb)):
                if v is None:continue
                if isinstance(v,(int,float)):q.inputs[i].default_value=v
                else:L.new(v,q.inputs[i])
            return q.outputs[0]
        if facettes:
            at=n.new('ShaderNodeAttribute');at.attribute_name='teinte'
            v=calc('ADD',calc('MULTIPLY',at.outputs['Fac'],facettes),1.-facettes*.5)
            cb=n.new('ShaderNodeCombineColor')
            for i in range(3):L.new(v,cb.inputs[i])
            couleur=mix(1.,couleur,cb.outputs[0],'MULTIPLY')
        if ao:
            o=n.new('ShaderNodeAmbientOcclusion');o.samples=6;E(o,'Distance',ao)
            f=calc('POWER',o.outputs['AO'],1.5)
            couleur=mix(f,mix(1.,couleur,creux or (.16,.13,.17),'MULTIPLY'),couleur)
        if arete and usure:
            bv=n.new('ShaderNodeBevel');bv.samples=6;E(bv,'Radius',usure)
            dt=n.new('ShaderNodeVectorMath');dt.operation='DOT_PRODUCT'
            L.new(bv.outputs[0],dt.inputs[0]);L.new(geo.outputs['Normal'],dt.inputs[1])
            f=calc('MULTIPLY',calc('SUBTRACT',1.,dt.outputs['Value']),7.,True)
            f=calc('MULTIPLY',f,calc('SUBTRACT',calc('MULTIPLY',b.outputs['Fac'],3.2),.95),True)
            couleur=mix(f,couleur,arete)
        if degrade:
            sp=n.new('ShaderNodeSeparateXYZ');L.new(geo.outputs['Position'],sp.inputs[0])
            g=n.new('ShaderNodeMapRange')
            E(g,'From Min',-44.);E(g,'From Max',44.);E(g,'To Min',1.-degrade);E(g,'To Max',1.+degrade*.45)
            L.new(sp.outputs['Y'],g.inputs['Value'])
            cb=n.new('ShaderNodeCombineColor')
            for i,q in enumerate((1.12,1.,.78)):
                L.new(calc('POWER',g.outputs['Result'],q),cb.inputs[i])
            couleur=mix(1.,couleur,cb.outputs[0],'MULTIPLY')
        L.new(couleur,p.inputs['Base Color'])
        if relief:
            bs=n.new('ShaderNodeBump');E(bs,'Strength',min(1.,relief*2));E(bs,'Distance',1.2)
            L.new(b.outputs['Fac'],bs.inputs['Height']);L.new(bs.outputs['Normal'],p.inputs['Normal'])
        if lueur:
            E(p,'Emission Color',(*rvb(lueur),1.));E(p,'Emission Strength',force)
        return m

    def gemme(self,sombre,clair,coeur,force=.5,rugo=.10,facettes=.9,grain=.05,metal=0.,vernis=1.,bord=None):
        """Pierre taillée : teinte par facette, cœur lumineux, bord sombre et reflets vifs."""
        def faire():
            m=self.bpy.data.materials.new('Gemme');m.use_nodes=True
            n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
            E=lambda q,k,v:setattr(q.inputs[k],'default_value',v)
            E(p,'Roughness',rugo);E(p,'Coat Weight',vernis);E(p,'Coat Roughness',.04);E(p,'Metallic',metal)
            geo=n.new('ShaderNodeNewGeometry')
            b=n.new('ShaderNodeTexNoise');E(b,'Scale',grain);E(b,'Detail',4.);E(b,'Distortion',1.8)
            L.new(geo.outputs['Position'],b.inputs['Vector'])
            at=n.new('ShaderNodeAttribute');at.attribute_name='teinte'
            def calc(op,a,bb,borne=False):
                q=n.new('ShaderNodeMath');q.operation=op;q.use_clamp=borne
                for i,v in enumerate((a,bb)):
                    if isinstance(v,(int,float)):q.inputs[i].default_value=v
                    else:L.new(v,q.inputs[i])
                return q.outputs[0]
            t=calc('ADD',calc('MULTIPLY',at.outputs['Fac'],facettes*.62),calc('MULTIPLY',b.outputs['Fac'],.62+.30*(1-facettes)),True)
            r=n.new('ShaderNodeValToRGB');e=r.color_ramp.elements
            e[0].position,e[0].color=.24,(*rvb(sombre),1.)
            e[1].position,e[1].color=.97,(*rvb(coeur),1.)
            x=e.new(.60);x.color=(*rvb(clair),1.)
            L.new(t,r.inputs['Fac']);L.new(r.outputs['Color'],p.inputs['Base Color'])
            w=n.new('ShaderNodeLayerWeight');E(w,'Blend',.42)
            f=calc('MULTIPLY',calc('POWER',calc('SUBTRACT',1.,w.outputs['Facing']),1.7),calc('MULTIPLY',calc('POWER',t,2.6),force*2.2))
            L.new(r.outputs['Color'],p.inputs['Emission Color']);L.new(f,p.inputs['Emission Strength'])
            return m
        return self._m(('gemme',str((sombre,clair,coeur,force,rugo,facettes,grain,metal,vernis))),faire)

    def verre(self,teinte='#cfe8ee',epais=.10,bord=.75,rugo=.05):
        """Verre soufflé pour icône : transparent de face, dense et brillant sur la tranche."""
        def faire():
            m=self.bpy.data.materials.new('Verre');m.use_nodes=True
            n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
            E=lambda q,k,v:setattr(q.inputs[k],'default_value',v)
            E(p,'Base Color',(*[.22*c for c in rvb(teinte)],1.));E(p,'Roughness',rugo);E(p,'Coat Weight',1.);E(p,'Coat Roughness',.03)
            t=n.new('ShaderNodeBsdfTransparent');E(t,'Color',(*[.55+.45*c for c in rvb(teinte)],1.))
            w=n.new('ShaderNodeLayerWeight');E(w,'Blend',.28)
            r=n.new('ShaderNodeMapRange');E(r,'From Min',.0);E(r,'From Max',.92);E(r,'To Min',epais);E(r,'To Max',bord)
            L.new(w.outputs['Facing'],r.inputs['Value'])
            q=n.new('ShaderNodeMixShader')
            L.new(r.outputs['Result'],q.inputs['Fac'] if 'Fac' in q.inputs else q.inputs[0])
            L.new(t.outputs[0],q.inputs[1]);L.new(p.outputs[0],q.inputs[2])
            g=n.new('ShaderNodeBsdfGlossy');E(g,'Roughness',.03);E(g,'Color',(.55,.55,.55,1.))
            gm=n.new('ShaderNodeMixShader');fr=n.new('ShaderNodeFresnel');E(fr,'IOR',1.45)
            L.new(fr.outputs[0],gm.inputs[0]);L.new(q.outputs[0],gm.inputs[1]);L.new(g.outputs[0],gm.inputs[2])
            L.new(gm.outputs[0],n['Material Output'].inputs['Surface'])
            return m
        return self._m(('verre',teinte,epais,bord,rugo),faire)

    def feu(self,coeur='#fff2b8',milieu='#ff9a2e',bord='#d8330c',force=3.,opacite=1.,doux=.55):
        """Matière lumineuse : claire de face, colorée puis transparente sur la tranche."""
        def faire():
            m=self.bpy.data.materials.new('Feu');m.use_nodes=True
            n=m.node_tree.nodes;L=m.node_tree.links
            E=lambda q,k,v:setattr(q.inputs[k],'default_value',v)
            n.remove(n['Principled BSDF'])
            w=n.new('ShaderNodeLayerWeight');E(w,'Blend',.5)
            r=n.new('ShaderNodeValToRGB');e=r.color_ramp.elements
            e[0].position,e[0].color=.06,(*rvb(coeur),1.)
            e[1].position,e[1].color=.85,(*rvb(bord),1.)
            x=e.new(.42);x.color=(*rvb(milieu),1.)
            L.new(w.outputs['Facing'],r.inputs['Fac'])
            em=n.new('ShaderNodeEmission');E(em,'Strength',force);L.new(r.outputs['Color'],em.inputs['Color'])
            t=n.new('ShaderNodeBsdfTransparent')
            g=n.new('ShaderNodeMapRange');E(g,'From Min',doux);E(g,'From Max',1.);E(g,'To Min',opacite);E(g,'To Max',0.)
            L.new(w.outputs['Facing'],g.inputs['Value'])
            q=n.new('ShaderNodeMixShader')
            L.new(g.outputs['Result'],q.inputs[0]);L.new(t.outputs[0],q.inputs[1]);L.new(em.outputs[0],q.inputs[2])
            L.new(q.outputs[0],n['Material Output'].inputs['Surface'])
            return m
        return self._m(('feu',coeur,milieu,bord,force,opacite,doux),faire)

    def image(self,nom,pixels,donnee=False):
        """Tableau numpy (h, l, 3 ou 4), sRGB 0–1, ligne 0 en haut, vers une image Blender."""
        a=np.asarray(pixels,np.float32)
        if a.ndim==2:a=np.repeat(a[...,None],3,2)
        if a.shape[2]==3:a=np.concatenate([a,np.ones((*a.shape[:2],1),np.float32)],2)
        i=self.bpy.data.images.new(nom,a.shape[1],a.shape[0],alpha=True,float_buffer=bool(donnee))
        if donnee:i.colorspace_settings.name='Non-Color'
        i.pixels.foreach_set(a[::-1].ravel())
        i.pack() if not donnee else None
        return i

    def imprime(self,base,metal=None,lueur=None,hauteur=None,rugo=.62,force=2.,relief=.6,velours=.4,trame=0.,or_=.28,ao=6.,
                ssr=0.,vernis=0.):
        """Matière portée par des images : couleur, fils métalliques, lueur et relief brodé."""
        m=self.bpy.data.materials.new('Imprime');m.use_nodes=True
        n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
        E=lambda q,k,v:setattr(q.inputs[k],'default_value',v)
        def tex(px,donnee):
            t=n.new('ShaderNodeTexImage');t.image=self.image('Motif',px,donnee);t.extension='EXTEND';return t
        c=tex(base,False).outputs['Color']
        o=n.new('ShaderNodeAmbientOcclusion');o.samples=6;E(o,'Distance',ao)
        pw=n.new('ShaderNodeMath');pw.operation='POWER';pw.inputs[1].default_value=1.4;L.new(o.outputs['AO'],pw.inputs[0])
        cr=n.new('ShaderNodeMix');cr.data_type='RGBA';cr.blend_type='MULTIPLY';cr.inputs['Factor'].default_value=1.
        L.new(c,cr.inputs['A']);cr.inputs['B'].default_value=(.20,.17,.22,1.)
        mx=n.new('ShaderNodeMix');mx.data_type='RGBA';L.new(pw.outputs[0],mx.inputs['Factor'])
        L.new(cr.outputs['Result'],mx.inputs['A']);L.new(c,mx.inputs['B'])
        L.new(mx.outputs['Result'],p.inputs['Base Color'])
        E(p,'Sheen Weight',velours);E(p,'Coat Weight',vernis);E(p,'Coat Roughness',.1)
        if ssr:E(p,'Subsurface Weight',ssr);E(p,'Subsurface Scale',2.)
        if metal is not None:
            t=tex(metal,True)
            L.new(t.outputs['Color'],p.inputs['Metallic'])
            g=n.new('ShaderNodeMapRange');E(g,'To Min',rugo);E(g,'To Max',or_)
            L.new(t.outputs['Color'],g.inputs['Value']);L.new(g.outputs['Result'],p.inputs['Roughness'])
        else:E(p,'Roughness',rugo)
        if lueur is not None:
            t=tex(lueur,False);L.new(t.outputs['Color'],p.inputs['Emission Color']);E(p,'Emission Strength',force)
        if hauteur is not None:
            t=tex(hauteur,True);b=n.new('ShaderNodeBump');E(b,'Strength',relief);E(b,'Distance',1.6)
            L.new(t.outputs['Color'],b.inputs['Height']);L.new(b.outputs['Normal'],p.inputs['Normal'])
        return m

    # ------------------------------------------------ formes
    def _lie(self,nom,donnees,mat):
        o=self.bpy.data.objects.new(nom,donnees)
        if mat is not None:donnees.materials.append(mat)
        self.s.collection.objects.link(o)
        return o

    def maille(self,sommets,faces,mat,lisse=True,uv=None,teintes=None,nom='Piece'):
        me=self.bpy.data.meshes.new(nom)
        me.from_pydata([tuple(map(float,v)) for v in sommets],[],[tuple(int(i) for i in f) for f in faces])
        if lisse is True:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        elif lisse:me.shade_smooth_by_angle(angle=lisse) if hasattr(me,'shade_smooth_by_angle') else None
        if uv is not None:
            u=me.uv_layers.new(name='UV')
            idx=np.empty(len(me.loops),np.int64);me.loops.foreach_get('vertex_index',idx)
            u.data.foreach_set('uv',np.asarray(uv,np.float32)[idx].ravel())
        if teintes is not None:
            a=me.attributes.new('teinte','FLOAT','FACE');a.data.foreach_set('value',np.asarray(teintes,np.float32))
        me.update()
        return self._lie(nom,me,mat)

    def grille(self,f,nu,nv,mat,ep=0.,ferme_u=False,uv=True,lisse=True,garde=None,uvf=None):
        """Nappe paramétrique f(u, v) -> (x, y, z), avec épaisseur facultative."""
        U=nu if ferme_u else nu+1
        som=[];uvs=[]
        for j in range(nv+1):
            for i in range(U):
                u,v=i/nu,j/nv
                som.append(f(u,v));uvs.append(uvf(u,v) if uvf else (u,v))
        fa=[]
        for j in range(nv):
            for i in range(nu):
                if garde and not garde((i+.5)/nu,(j+.5)/nv):continue
                a=j*U+i;b=j*U+(i+1)%U
                fa.append((a,b,b+U,a+U))
        if garde:                                   # Sommets orphelins retirés.
            vus=sorted({i for f_ in fa for i in f_});ren={a:b for b,a in enumerate(vus)}
            som=[som[i] for i in vus];uvs=[uvs[i] for i in vus];fa=[tuple(ren[i] for i in f_) for f_ in fa]
        o=self.maille(som,fa,mat,lisse,uvs if uv else None)
        if ep:
            s=o.modifiers.new('Ep','SOLIDIFY');s.thickness=ep;s.offset=0.;s.use_rim=True
        return o

    def tourne(self,profil,mat,n=72,forme=None,uv=False,lisse=.7):
        """Objet tourné autour de z. `profil` : [(rayon, hauteur)], `forme(angle, h)` module le rayon."""
        som=[];k=len(profil);uvs=[]
        zs=[z for _,z in profil];z0,z1=min(zs),max(zs)
        for j,(r,z) in enumerate(profil):
            for i in range(n):
                a=2*pi*i/n
                q=r*(forme(a,(z-z0)/((z1-z0) or 1)) if forme else 1.)
                som.append((q*math.cos(a),q*math.sin(a),z));uvs.append((i/n,j/(k-1)))
        fa=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(k-1) for i in range(n)]
        o=self.maille(som,fa,mat,lisse,uvs if uv else None)
        self.normales(o)
        return o

    def normales(self,o):
        import bmesh
        bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free()
        return o

    def fil(self,points,rayon,mat,ferme=False,aplati=None,resolution=5,lisser=0):
        return self.fils([points],rayon,mat,ferme,aplati,resolution,lisser)

    def fils(self,lignes,rayon,mat,ferme=False,aplati=None,resolution=5,lisser=0):
        """Un ou plusieurs fils 3D dans un seul objet. `rayon` : nombre, profil ou fonction de t."""
        c=self.bpy.data.curves.new('Fil','CURVE')
        c.dimensions='3D';c.bevel_depth=1.;c.bevel_resolution=resolution;c.use_fill_caps=True;c.twist_mode='MINIMUM'
        for q in lignes:
            if lisser:q=courbe(q,lisser,ferme)
            sp=c.splines.new('POLY');sp.points.add(len(q)-1);n=len(q)
            for i,p in enumerate(q):
                x,y,z=(*p,0.)[:3]
                sp.points[i].co=(x,y,z,1.)
                sp.points[i].radius=max(.02,suivre(rayon,i/max(1,n-1)))
            sp.use_cyclic_u=ferme;sp.use_smooth=True
        o=self._lie('Fil',c,mat)
        if aplati:o.scale=aplati
        return o

    def dalle(self,contour,ep,biseau,mat,trous=()):
        """Plaque découpée dans le plan xy, chant biseauté (z de -ep/2 à +ep/2)."""
        c=self.bpy.data.curves.new('Dalle','CURVE')
        c.dimensions='2D';c.fill_mode='BOTH';c.extrude=max(0.,ep/2-biseau);c.bevel_depth=biseau;c.bevel_resolution=3;c.offset=-biseau
        for q in (contour,*trous):
            q=[tuple(p[:2]) for p in q]
            if math.dist(q[0],q[-1])<1e-4:q=q[:-1]
            sp=c.splines.new('POLY');sp.points.add(len(q)-1)
            for i,(x,y) in enumerate(q):sp.points[i].co=(x,y,0.,1.)
            sp.use_cyclic_u=True
        return self._lie('Dalle',c,mat)

    def boule(self,r,mat,pos=(0,0,0),ech=(1,1,1),bosses=0.,maille=.09,graine=0,n=40):
        """Sphère, bosselée au besoin."""
        from mathutils import noise,Vector
        som=[];g=Vector((graine*7.3,graine*3.1,graine*5.7))
        for j in range(n//2+1):
            for i in range(n):
                a,b=2*pi*i/n,pi*j/(n//2)
                v=Vector((math.sin(b)*math.cos(a)*ech[0],math.sin(b)*math.sin(a)*ech[1],math.cos(b)*ech[2]))*r
                if bosses:v*=1+bosses*noise.fractal(v*maille+g,1.,2.,4)
                som.append(v)
        fa=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(n//2) for i in range(n)]
        o=self.maille(som,fa,mat);self.normales(o);o.location=pos
        return o

    def bosseler(self,o,force,maille=.1,graine=0,octaves=4,axe=None):
        """Déplace les sommets d'un maillage par un bruit fractal."""
        from mathutils import noise,Vector
        g=Vector((graine*7.3+1.1,graine*3.1+.7,graine*5.7+2.3));me=o.data
        nor=[v.normal.copy() for v in me.vertices]
        for v,q in zip(me.vertices,nor):
            d=noise.fractal(v.co*maille+g,1.,2.,octaves)*force
            v.co+=(Vector(axe) if axe else q)*d
        me.update();return o

    def roche(self,dims,mat,graine=1,coupes=16,biseau=1.1,serre=.80,lisse=False):
        """Bloc taillé : un pavé retaillé par des plans, puis chanfreiné."""
        import bmesh
        from mathutils import Vector
        al=random.Random(graine)
        bm=bmesh.new();bmesh.ops.create_cube(bm,size=2.)
        for _ in range(coupes):
            v=Vector((al.gauss(0,1),al.gauss(0,1),al.gauss(0,1))).normalized()
            d=al.uniform(serre,serre+.32)*(1.0+.35*max(abs(v.x),abs(v.y),abs(v.z))-.12)
            geo=bm.verts[:]+bm.edges[:]+bm.faces[:]
            r=bmesh.ops.bisect_plane(bm,geom=geo,plane_co=v*d,plane_no=v,clear_outer=True)
            bords=[e for e in r['geom_cut'] if isinstance(e,bmesh.types.BMEdge)]
            if bords:bmesh.ops.contextual_create(bm,geom=bords)
        for v in bm.verts:v.co=Vector((v.co.x*dims[0]/2,v.co.y*dims[1]/2,v.co.z*dims[2]/2))
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        me=self.bpy.data.meshes.new('Roche');bm.to_mesh(me);bm.free()
        a=me.attributes.new('teinte','FLOAT','FACE');a.data.foreach_set('value',[al.random() for _ in me.polygons])
        o=self._lie('Roche',me,mat)
        if biseau:self.chanfrein(o,biseau)
        return o

    def chanfrein(self,o,largeur=1.,segments=2,angle=.5):
        b=o.modifiers.new('Chanfrein','BEVEL');b.width=largeur;b.segments=segments;b.limit_method='ANGLE';b.angle_limit=angle
        b.harden_normals=False
        return o

    def cristal(self,h,r,mat,n=6,epaules=(.24,.70),graine=0,aplati=.8,biseau=.35,decale=.18,bas=0.):
        """Aiguille à deux pointes : prisme irrégulier, épaules inégales, facettes teintées."""
        al=random.Random(graine)
        rays=[r*al.uniform(.82,1.12) for _ in range(n)]
        ang=[2*pi*(i+al.uniform(-.18,.18))/n for i in range(n)]
        som=[(r*al.uniform(-decale,decale),r*al.uniform(-decale,decale)*aplati,0.)]
        if bas:som[0]=(0,0,0)
        for k,e in enumerate(epaules):
            for a,q in zip(ang,rays):
                q2=q*(1. if k else .86)
                som.append((q2*math.cos(a),q2*math.sin(a)*aplati,h*(e+al.uniform(-.075,.075))))
        som.append((r*al.uniform(-decale,decale)*1.6,r*al.uniform(-decale,decale),h))
        fa=[];t=len(som)-1
        for i in range(n):
            j=(i+1)%n
            fa.append((0,1+j,1+i))
            fa.append((1+i,1+j,1+n+j,1+n+i))
            fa.append((1+n+i,1+n+j,t))
        tein=[al.random() for _ in fa]
        o=self.maille(som,fa,mat,False,teintes=tein)
        if biseau:self.chanfrein(o,biseau,2,.12)
        return o

    def goutte(self,h,r,mat,n=48,pointe=1.7):
        """Larme : ronde en bas, effilée en haut."""
        p=[]
        for i in range(37):
            t=i/36
            a=pi*t
            p.append((r*math.sin(a)*(1-t**pointe*.9)**.9,h*(1-math.cos(a))/2))
        return self.tourne(p,mat,n,lisse=True)

    def flamme(self,h,r,mat,penche=.18,graine=0,torsion=1.2,n=36,m=30):
        """Langue de feu : profil en larme, tordue vers le haut."""
        al=random.Random(graine);ph=al.uniform(0,6)
        def f(u,v):
            a=2*pi*u
            q=r*(math.sin(pi*min(1.,v*1.02)**.62)**.9)*(1-.25*v)
            q=max(q,.02)
            q*=1+.10*math.sin(3*a+torsion*4*v+ph)
            return (q*math.cos(a)+penche*h*v*v*math.sin(v*4.2+ph),q*math.sin(a)*.75,h*v)
        return self.grille(f,n,m,mat,ferme_u=True,uv=False)

    def feuille(self,lon,lar,mat,courbe_=.25,pli=.22,nerf=None,dent=0.,pointe=.62):
        """Feuille couchée le long de x, nervure centrale pliée, bout pointu."""
        def f(u,v):
            w=lar/2*math.sin(pi*u**pointe)**.85*(1+dent*math.sin(u*38))
            s=(v-.5)*2
            return (lon*u,s*w,courbe_*lon*math.sin(pi*u*.9)-lon*courbe_*.6*u*u+abs(s)**1.3*w*pli)
        o=self.grille(f,30,10,mat,ep=.5)
        if nerf:
            q=[(lon*u,0,courbe_*lon*math.sin(pi*u*.9)-lon*courbe_*.6*u*u+.25) for u in np.linspace(-.12,.95,20)]
            self.fil(q,((0,lar*.045),(1,lar*.012)),nerf).parent=o
        return o

    def poils(self,racines,pointes,rayon,mat,ondule=0.,graine=0,n=9,gonfle=0.):
        """Mèches : une courbe effilée par couple racine → pointe."""
        al=random.Random(graine);L=[]
        for a,b in zip(racines,pointes):
            a,b=np.array(a,float),np.array(b,float)
            d=b-a;l=np.linalg.norm(d) or 1
            c=np.array([al.gauss(0,1),al.gauss(0,1),al.gauss(0,1)]);c-=d*np.dot(c,d)/l/l;c/=np.linalg.norm(c) or 1
            ph=al.uniform(0,6)
            L.append([a+d*t+c*l*(ondule*math.sin(t*5+ph)*t+gonfle*math.sin(pi*t)) for t in np.linspace(0,1,n)])
        return self.fils(L,rayon,mat,resolution=2)

    def repousse(self,couches,taille,hauteur,mat,res=150,doux=.05,bosse=None):
        """Relief d'orfèvre : des silhouettes dessinées (listes de polygones) gonflées en médaille.

        `couches` : [(polygones, force)] dans un carré -1..1, y vers le haut."""
        from PIL import Image,ImageDraw
        N=res*3;H=np.zeros((res,res),np.float32);M=np.zeros((res,res),np.float32)
        for polys,force in couches:
            im=Image.new('L',(N,N),0);d=ImageDraw.Draw(im)
            for q in polys:d.polygon([((x*.96+1)/2*N,(1-y*.96)/2*N) for x,y in q],fill=255 if force>=0 else 255)
            a=np.asarray(im.resize((res,res),Image.LANCZOS),np.float32)/255
            g=np.zeros_like(a)
            for s,w in ((res*doux*.35,.45),(res*doux,.35),(res*doux*2.2,.20)):g+=w*np.clip((flou(a,s)-.5)*2,0,1)**.6
            if force>=0:H=np.maximum(H,0)+g*force;M=np.maximum(M,a)
            else:H=H+force*g
        H=flou(H,.8)
        idx=-np.ones((res,res),int);som=[];fa=[]
        ok=M>.5
        ok2=ok.copy()
        ok2[:-1]|=ok[1:];ok2[1:]|=ok[:-1];ok2[:,:-1]|=ok[:,1:];ok2[:,1:]|=ok[:,:-1]
        for j,i in zip(*np.nonzero(ok2)):
            idx[j,i]=len(som)
            som.append(((i/(res-1)*2-1)*taille/2,(1-j/(res-1)*2)*taille/2,(H[j,i]*hauteur+.6) if ok[j,i] else -.8))
        for j in range(res-1):
            for i in range(res-1):
                q=(idx[j,i],idx[j+1,i],idx[j+1,i+1],idx[j,i+1])
                if min(q)>=0:fa.append(q)
        return self.maille(som,fa,mat)


class Groupe:
    """Tout ce qui est créé dans le bloc `with` peut être déplacé d'un seul geste."""
    def __init__(self,e):self.e=e
    def __enter__(self):
        self.avant=set(self.e.bpy.data.objects)
        self.vide=self.e.bpy.data.objects.new('Groupe',None);self.e.s.collection.objects.link(self.vide)
        return self
    def __exit__(self,*_):
        for o in self.e.bpy.data.objects:
            if o not in self.avant and o is not self.vide and o.parent is None and o.type not in('LIGHT','CAMERA'):o.parent=self.vide
    def a(self,x=0,y=0,z=0,rx=0,ry=0,rz=0,e=1.):
        self.vide.location=(x,y,z);self.vide.rotation_euler=(math.radians(rx),math.radians(ry),math.radians(rz))
        self.vide.scale=(e,e,e) if isinstance(e,(int,float)) else e
        return self


def tourner(o,rx=0,ry=0,rz=0,pos=None,e=None):
    o.rotation_euler=(math.radians(rx),math.radians(ry),math.radians(rz))
    if pos is not None:o.location=pos
    if e is not None:o.scale=(e,e,e) if isinstance(e,(int,float)) else e
    return o


def flou(champ,sigma):
    from composer import flou as f
    return f(champ,max(.05,sigma))


# ================================================================ Rendu et étalonnage
def eclairer(s,taille):
    """Ajoute au studio du kit un contre-jour froid et une caméra à faible perspective."""
    import bpy
    from mathutils import Vector
    cam=s.camera;cam.data.type='PERSP';cam.data.sensor_width=36;cam.location=(0,0,460);cam.data.lens=36*460/104.
    cam.data.clip_end=6000
    def panneau(nom,direction,dims,energie,couleur):
        l=bpy.data.lights.new(nom,'AREA');l.shape='RECTANGLE';l.size,l.size_y=dims;l.energy=energie*1e6;l.color=couleur
        o=bpy.data.objects.new(nom,l);o.location=Vector(direction).normalized()*1500
        o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler();o.visible_camera=False;s.collection.objects.link(o)
    panneau('LisiereG',(-1.,.55,-.62),(500,1500),15.,(.42,.74,1.))
    panneau('LisiereD',(1.,.75,-.70),(500,1500),19.,(.50,.82,1.))
    panneau('Face',(.25,.25,1.),(900,900),3.2,(1.,.95,.88))
    for nom in ('Face','Bas'):                              # Pas de reflet en sourire sur les objets brillants.
        bpy.data.objects[nom].visible_glossy=False
    for nom,k in (('Clef',1.12),('Bas',.55),('Contre',.8)):
        o=bpy.data.objects.get(nom)
        if o:o.data.energy*=k


def cadrer(s,e,marge=86.):
    """Oriente l'objet, puis l'agrandit pour qu'il remplisse le cadre vu par la caméra."""
    import bpy
    from mathutils import Matrix,Vector
    p,l,r=(math.radians(v) for v in e.vue)
    rac=bpy.data.objects.new('Racine',None);s.collection.objects.link(rac)
    for o in s.objects:
        if o.parent is None and o is not rac and o.type not in('LIGHT','CAMERA'):o.parent=rac
    base=Matrix.Rotation(r,4,'Z')@Matrix.Rotation(-pi/2+p,4,'X')@Matrix.Rotation(l,4,'Z')
    ech=1.;pos=Vector((0,0,0));D=460.
    rac.matrix_world=base
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    nuage=[]
    for o in s.objects:
        if o.type not in('MESH','CURVE','FONT') or o.get('hors_cadre'):continue
        ev=o.evaluated_get(dg)
        try:me=ev.to_mesh()
        except RuntimeError:continue
        if me and len(me.vertices):
            a=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',a)
            M=np.array(ev.matrix_world);a=a.reshape(-1,3)@M[:3,:3].T+M[:3,3];nuage.append(a)
        ev.to_mesh_clear()
    V=np.concatenate(nuage)
    V0=V-(V.max(0)+V.min(0))/2
    c0=(V.max(0)+V.min(0))/2
    dep=np.zeros(3)
    for _ in range(6):
        W=V0*ech+dep
        f=D/(D-W[:,2]);X=W[:,0]*f;Y=W[:,1]*f
        dep[0]-=(X.max()+X.min())/2;dep[1]-=(Y.max()+Y.min())/2
        ech*=marge/max(X.max()-X.min(),Y.max()-Y.min())
    rac.matrix_world=Matrix.Translation(dep)@Matrix.Scale(ech,4)@Matrix.Translation(-Vector(c0))@base
    bpy.context.view_layer.update()


def lire_exr(chemin):
    import bpy
    i=bpy.data.images.load(str(chemin),check_existing=False);i.colorspace_settings.name='Non-Color'
    a=np.empty(i.size[0]*i.size[1]*4,np.float32);i.pixels.foreach_get(a)
    a=a.reshape(i.size[1],i.size[0],4)[::-1].copy();bpy.data.images.remove(i)
    return a


def peindre(c,rayon=2):
    """Filtre de Kuwahara : aplats de pinceau, arêtes nettes, sans bruit de rendu."""
    h,w=c.shape[:2]
    lum=c@np.array([.25,.6,.15],np.float32)
    n=(rayon+1)**2
    def boite(x,sx,sy):
        q=np.pad(x,((rayon,rayon),(rayon,rayon))+((0,0),)*(x.ndim-2),mode='edge').astype(np.float64).cumsum(0).cumsum(1)
        q=np.pad(q,((1,0),(1,0))+((0,0),)*(x.ndim-2))
        y=np.arange(h)[:,None]+rayon+sy;x0=np.arange(w)[None,:]+rayon+sx;k=rayon+1
        return (q[y+k,x0+k]-q[y,x0+k]-q[y+k,x0]+q[y,x0])/n
    N=P=0.
    for sx in (-rayon,0):
        for sy in (-rayon,0):
            v=np.maximum(boite(lum**2,sx,sy)-boite(lum,sx,sy)**2,0)
            p=(1/(1e-5+v)**2)[...,None]
            N=N+boite(c,sx,sy)*p;P=P+p
    return (N/P).astype(np.float32)


def etalonner(img,e,taille):
    """HDR → icône : halo, courbe filmique, ombres bleutées, recadrage à 86 %, netteté."""
    from PIL import Image
    from composer import dilater
    c,a=img[...,:3].copy(),np.clip(img[...,3],0,1)
    H=a.shape[0];u=H/512
    ex=getattr(e,'exposition',1.)*1.05
    c*=ex
    c=np.minimum(c,12.)
    # Halo des parties lumineuses.
    vif=np.maximum(c-1.05,0)
    g=sum(w*np.stack([flou(vif[...,i],s*u) for i in range(3)],-1) for s,w in ((3,.30),(9,.30),(24,.34)))
    g*=getattr(e,'eclat',1.)
    # Teinte peinte : on dé-multiplie, on lisse, on courbe.
    d=c/np.maximum(a,1e-3)[...,None]
    d=np.where(a[...,None]>.004,d,0)
    ld=np.log1p(np.maximum(d,0))
    pt=np.expm1(peindre(ld,max(1,int(round(2*u)))))
    d=.35*d+.65*pt
    l=(d@np.array([.2126,.7152,.0722],np.float32))[...,None]
    d=l+(d-l)*getattr(e,'saturation',1.12)
    d=np.maximum(d,0)
    borne=lambda x:np.where(x<.55,x,.55+.45*(1-np.exp(-(x-.55)/.45)))
    haut=np.maximum(d.max(-1,keepdims=True),1e-4)
    d=.68*d*borne(haut)/haut+.32*borne(d)                  # Garde la teinte des parties vives.
    d=d+np.array([.006,.011,.017])*(1-d)
    s=np.where(d<=.0031308,12.92*d,1.055*np.power(np.maximum(d,1e-9),1/2.4)-.055)
    s=s+.10*(s*s*(3-2*s)-s)*1.6
    pre=np.concatenate([np.clip(s,0,1)*a[...,None],a[...,None]],-1)
    gs=np.clip(np.where(g<=.0031308,12.92*g,1.055*np.power(np.maximum(g,1e-9),1/2.4)-.055),0,1)
    k=gs.max(-1,keepdims=True)*.92
    out=np.empty_like(pre)
    out[...,:3]=np.clip(pre[...,:3]+gs*(1-pre[...,:3]*.75)*.8,0,1)
    out[...,3:]=1-(1-pre[...,3:])*(1-k)
    if e.lueur_exterieure:
        coul,ray,force=e.lueur_exterieure
        t=np.clip(flou(a,ray*u*1.6),0,1)*.6+np.clip(flou(a,ray*u*3.4),0,1)*.5
        t=np.clip(t*force,0,.85)[...,None]
        cs=np.array([1.055*max(1e-6,x)**(1/2.4)-.055 for x in coul]).clip(0,1)
        out[...,:3]+=cs*t*(1-out[...,3:]);out[...,3:]+=t*(1-out[...,3:])
    out=np.clip(out,0,1)
    # Recadrage sur la matière, halo exclu.
    ys,xs=np.nonzero(a>.35)
    x0,x1,y0,y1=xs.min(),xs.max()+1,ys.min(),ys.max()+1
    cote=max(x1-x0,y1-y0)/.86
    cx,cy=(x0+x1)/2,(y0+y1)/2
    boite=(cx-cote/2,cy-cote/2,cx+cote/2,cy+cote/2)
    m=int(H*.25)
    grand=np.pad(out,((m,m),(m,m),(0,0)))
    can=[np.asarray(Image.fromarray(grand[...,i].astype(np.float32)).resize((taille,taille),Image.LANCZOS,
         box=tuple(v+m for v in boite))) for i in range(4)]
    im=np.clip(np.stack(can,-1),0,1)
    # Fondu de sécurité du halo sur le bord du carré.
    b=np.minimum(np.arange(taille),np.arange(taille)[::-1])/ (taille*.045)
    b=np.clip(np.minimum(b[:,None],b[None,:]),0,1)
    im*=(b*b*(3-2*b))[...,None]
    for i in range(3):im[...,i]=np.clip(im[...,i]+.55*(im[...,i]-flou(im[...,i],.9*taille/256)),0,1)
    im[...,:3]=np.minimum(im[...,:3],im[...,3:])
    al=im[...,3]
    rgb=np.where(al[...,None]>1e-3,im[...,:3]/np.maximum(al,1e-3)[...,None],0)
    q=dilater(np.concatenate([rgb,al[...,None]],-1))
    q=(q*255+.5).astype(np.uint8)
    return Image.fromarray(q,'RGBA')


def fabriquer(nom,o):
    """Modèle, rend et étalonne une icône."""
    import bpy
    from orfevre import Atelier,preparer
    recette=RECETTES[nom]
    s=preparer(100,100,o.rendu,o.echantillons,origine=(-50,-50))
    s.render.threads_mode='FIXED';s.render.threads=o.fils
    s.cycles.adaptive_threshold=.03;s.cycles.max_bounces=5;s.cycles.transparent_max_bounces=16
    s.cycles.sample_clamp_indirect=3.;s.cycles.use_denoising=False
    try:
        s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_prefilter='FAST'
    except TypeError:s.cycles.use_denoising=False
    s.render.image_settings.file_format='OPEN_EXR';s.render.image_settings.color_mode='RGBA'
    s.render.image_settings.color_depth='16'
    eclairer(s,o.rendu)
    e=Etabli(s,Atelier(s),sum(map(ord,nom)))
    recette(e)
    if getattr(e,'reflet_bas',False):bpy.data.objects['Bas'].visible_glossy=True
    cadrer(s,e)
    brut=Path(o.brut)/f'{nom}.exr'
    s.render.filepath=str(brut)
    bpy.ops.render.render(write_still=True)
    im=etalonner(lire_exr(brut),e,o.taille)
    brut.unlink(missing_ok=True)
    return im


def icone(*noms):
    def f(g):
        for n in noms:RECETTES[n]=(lambda e,g=g,n=n:g(e,n)) if len(noms)>1 else g
        return g
    return f


# ================================================================ Toiles peintes (étoffes, papiers, faïences)
def bruit2(n,echelle,graine):
    from composer import bruit
    return bruit(n,n,n*echelle,graine)


class Toile:
    """Dessin vectoriel suréchantillonné en quatre couches : couleur, métal, lueur, relief.

    Coordonnées 0..1, origine en bas à gauche (comme les UV)."""
    def __init__(self,fond,n=768,grain=.16,echelle=.5,graine=3,trame=0.):
        from PIL import Image,ImageDraw
        self.I,self.D=Image,ImageDraw
        self.n=n;self.N=n*2
        g=bruit2(n,echelle,graine)[...,None]
        c=np.array([int(fond[i:i+2],16)/255 for i in (1,3,5)],np.float32)
        a=np.clip(c*(1-grain+2*grain*g),0,1)*np.ones((n,n,3),np.float32)
        self.coul=Image.fromarray((a*255).astype(np.uint8)).resize((self.N,self.N),Image.BICUBIC)
        self.metal=Image.new('L',(self.N,self.N),0);self.lum=Image.new('RGB',(self.N,self.N),0)
        self.haut=Image.new('L',(self.N,self.N),110)
        self.trame=trame

    def _p(self,q):return [(x*self.N,(1-y)*self.N) for x,y in q]
    @staticmethod
    def _c(h):return h if not isinstance(h,str) else tuple(int(h[i:i+2],16) for i in (1,3,5))

    def forme(self,q,coul=None,metal=None,lueur=None,haut=None):
        q=self._p(q)
        for im,v in ((self.coul,self._c(coul) if coul else None),(self.metal,None if metal is None else int(metal*255)),
                     (self.lum,self._c(lueur) if lueur else None),(self.haut,None if haut is None else int(haut*255))):
            if v is not None:self.D.Draw(im).polygon(q,fill=v)

    def trait(self,q,w,coul=None,metal=None,lueur=None,haut=None,effile=False,ferme=False):
        """Trait d'épaisseur w (fraction du côté), effilé aux deux bouts si demandé."""
        if ferme:q=list(q)+[q[0]]
        if effile:
            q=np.asarray(q,float);t=np.gradient(q,axis=0);l=np.hypot(t[:,0],t[:,1])+1e-9
            nx,ny=-t[:,1]/l,t[:,0]/l;k=np.sin(np.linspace(.03,pi-.03,len(q)))**.6*w/2
            g=np.c_[q[:,0]+nx*k,q[:,1]+ny*k];d=np.c_[q[:,0]-nx*k,q[:,1]-ny*k][::-1]
            return self.forme([*map(tuple,g),*map(tuple,d)],coul,metal,lueur,haut)
        p=self._p(q);W=max(1,int(round(w*self.N)))
        for im,v in ((self.coul,self._c(coul) if coul else None),(self.metal,None if metal is None else int(metal*255)),
                     (self.lum,self._c(lueur) if lueur else None),(self.haut,None if haut is None else int(haut*255))):
            if v is None:continue
            d=self.D.Draw(im);d.line(p,fill=v,width=W,joint='curve')
            if W>3:
                for x,y in (p[0],p[-1]):d.ellipse((x-W/2,y-W/2,x+W/2,y+W/2),fill=v)

    def rond(self,x,y,r,coul=None,metal=None,lueur=None,haut=None,n=40,ry=None):
        self.forme([(x+r*math.cos(2*pi*i/n),y+(ry or r)*math.sin(2*pi*i/n)) for i in range(n)],coul,metal,lueur,haut)

    def anneau(self,x,y,r,w,coul=None,metal=None,lueur=None,haut=None,a0=0.,a1=360.,ry=None,n=72):
        self.trait([(x+r*math.cos(math.radians(a0+(a1-a0)*i/n)),y+(ry or r)*math.sin(math.radians(a0+(a1-a0)*i/n)))
                    for i in range(n+1)],w,coul,metal,lueur,haut)

    def tacher(self,f):
        """f(tableau couleur 0..1 de côté n, X, Y) -> tableau : lavis, bords brunis, taches."""
        a=np.asarray(self.coul.resize((self.n,self.n),self.I.LANCZOS),np.float32)/255
        Y,X=np.mgrid[0:self.n,0:self.n]/(self.n-1.);a=np.clip(f(a,X,1-Y),0,1)
        self.coul=self.I.fromarray((a*255).astype(np.uint8)).resize((self.N,self.N),self.I.BICUBIC)

    def couches(self,doux=1.2):
        r=lambda im:np.asarray(im.resize((self.n,self.n),self.I.LANCZOS),np.float32)/255
        c=r(self.coul);h=flou(r(self.haut),doux)
        if self.trame:
            Y,X=np.mgrid[0:self.n,0:self.n]
            t=(np.sin(X*2*pi/self.trame)*.5+np.sin(Y*2*pi/self.trame)*.5)
            h=h+t*.035;c=np.clip(c*(1+.05*t[...,None]),0,1)
        return c,r(self.metal),r(self.lum),h


def ligne(x0,y0,x1,y1,n=12):
    return [(x0+(x1-x0)*i/n,y0+(y1-y0)*i/n) for i in range(n+1)]


def rose(t,x,y,r,coul,metal=None,sombre=None):
    """Rose des vents dessinée à huit pointes."""
    for k,(R,w) in enumerate(((r*.62,.20),(r,.17))):
        for i in range(4):
            a=pi/2*i+(pi/4 if k==0 else 0)
            for s in (-1,1):
                b=a+s*pi/4
                t.forme([(x,y),(x+R*math.cos(a),y+R*math.sin(a)),(x+R*w*1.5*math.cos(b),y+R*w*1.5*math.sin(b))],
                        coul if s>0 or not sombre else sombre,metal)
    t.anneau(x,y,r*.72,r*.035,coul,metal);t.anneau(x,y,r*.60,r*.02,coul,metal)


# ================================================================ Pièces communes
def cuir(e,ton='#6b3d22',clair='#a86a3c'):
    return e.peint('#2c150b',clair,ton,arete='#e2a870',rugo=.52,grain=.16,relief=.25,velours=.15,degrade=.4)


def bois(e,clair='#a9713c',sombre='#4a2712',sens=(.35,.35,2.6)):
    return e.peint(sombre,clair,arete='#e8b67c',rugo=.55,grain=.10,relief=.22,etire=sens,distorsion=1.4,degrade=.4)


def ficelle(e,clair='#d9bd86',sombre='#7a5a30'):
    return e.peint(sombre,clair,rugo=.8,grain=.5,relief=.4,ao=3.)


def toron(e,points,r,mat,brins=2,pas=5.,serre=.62):
    """Corde tressée : plusieurs brins enroulés autour d'une ligne."""
    p=np.asarray(points,float);l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    n=max(8,int(l[-1]/max(.35,r*.55)));u=np.linspace(0,l[-1],n);q=np.stack([np.interp(u,l,p[:,i]) for i in range(3)],1)
    t=np.gradient(q,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]+1e-9
    a=np.array([0,0,1.]) if abs(t[0][2])<.9 else np.array([1.,0,0])
    N=[];v=a-t[0]*a.dot(t[0]);v/=np.linalg.norm(v)
    for k in t:
        v=v-k*v.dot(k);v/=np.linalg.norm(v)+1e-9;N.append(v.copy())
    N=np.array(N);B=np.cross(t,N);L=[]
    for b in range(brins):
        f=u/pas*2*pi/1.+2*pi*b/brins
        L.append(q+(N*np.cos(f)[:,None]+B*np.sin(f)[:,None])*r*serre)
    return e.fils(L,r*.62,mat,resolution=3)


def boucle(cx,cy,cz,r,n=48,plan='xy',ry=None):
    ry=ry or r;s=[]
    for i in range(n+1):
        a=2*pi*i/n;x,y=r*math.cos(a),ry*math.sin(a)
        s.append((cx+x,cy+y,cz) if plan=='xy' else (cx+x,cy,cz+y))
    return s


def bouchon(e,r,h,z):
    return e.tourne([(0,z),(r*.86,z),(r,z+h*.35),(r*1.05,z+h*.9),(r*.92,z+h),(0,z+h)],
                    e.peint('#6b4526','#c99a62',arete='#f0d2a0',rugo=.8,grain=.35,relief=.5),n=28)


def piece_or(e,r=13.,ep=3.2,motif='etoile'):
    """Pièce d'Oréa : listel, champ bombé, rose des vents en relief."""
    k=e.k
    e.tourne([(0,-ep/2),(r*.94,-ep/2),(r,-ep*.32),(r,ep*.32),(r*.95,ep/2),(r*.84,ep/2),(r*.78,ep*.26),(r*.40,ep*.34),(0,ep*.36)],
             k.or_,n=56,lisse=.5)
    k.etoile(0,0,[r*.66,r*.40]*4,r*.20,k.or_pale,z=ep*.30,pente=24)
    e.fil(boucle(0,0,ep*.36,r*.56,40),r*.035,k.or_pale,ferme=False)


# ================================================================ Recettes : ressources
@icone('or')
def bourse(e):
    """Bourse de cuir gonflée, lien rouge, pièces d'Oréa répandues devant."""
    e.pose(24,-14)
    peau=cuir(e)
    def pli(a,h):return 1+.10*math.sin(9*a+1)*max(0,(h-.42)/.58)**.8+.035*math.sin(3*a)*(1-h)
    p=courbe([(0,0),(17,.5),(25,7),(27,17),(23,29),(13,38),(8.2,42),(10.5,47),(15,53),(13.6,53.4),(9,47),(6.5,42),(5,38)],5)
    o=e.tourne([tuple(q) for q in p],peau,n=108,forme=pli,lisse=True);e.bosseler(o,.9,.09,3)
    toron(e,[(9.4*math.cos(a),9.4*math.sin(a),42+.6*math.sin(a)) for a in np.linspace(0,2*pi,40)],1.9,
          e.peint('#5e0f16','#d8483f',rugo=.5,grain=.5,velours=.5,ao=3))
    with e.groupe() as g:
        e.k.gemme(0,0,3.8,e.k.jade);e.tourne([(4.6,-1.2),(5.4,0),(4.6,1.2),(4.,0),(4.6,-1.2)],e.k.or_,n=32)
    g.a(1.5,-10.6,41,rx=78)
    al=random.Random(4)
    for x,y,z,rx,ry,rz in ((-22,-20,2,6,-4,10),(-19.5,-19,5.4,3,8,40),(-22.5,-21,8.7,-5,3,70),(3,-28,2,-4,5,30),(5,-27,5.4,8,-6,0),
                           (24,-19,2.2,3,3,15),(27,-15,13,62,8,38),(-6,-36,2,2,2,55),(16,-34,2.4,-5,6,8)):
        with e.groupe() as g:piece_or(e,10.8,3.1)
        g.a(x,y,z,rx,ry,rz)


@icone('jade_shard')
def eclat_jade(e):
    """Aiguille de jade à deux pointes, taillée à grands plans, et son petit jumeau."""
    e.pose(12,-20,-24)
    m=e.gemme('#032b24','#1c9a7f','#c9fff2',force=.42,facettes=1.,rugo=.10)
    e.cristal(94,20,m,n=6,epaules=(.27,.68),graine=11,aplati=.82,biseau=.8)
    tourner(e.cristal(46,9.5,m,n=5,epaules=(.26,.70),graine=5,biseau=.6),ry=27,pos=(5,-12,6))
    tourner(e.cristal(32,8,m,n=5,epaules=(.3,.66),graine=8,biseau=.5),ry=-30,pos=(-5,-12,10))
    e.halo('#2fe0b4',8,.34)


@icone('bell_bronze')
def bronze_cloche(e):
    """Pan de cloche brisée : lèvre épaisse, filets, cartouche et vert-de-gris."""
    e.pose(14,16,10)
    m=e.peint('#2a1409','#d08c48','#8a5024',arete='#ffd59a',metal=.92,rugo=.34,grain=.09,relief=.22,ao=6,degrade=.4)
    vert=e.peint('#1c4a42','#7fc4a6','#3d8a74',rugo=.8,grain=.2,relief=.5)
    from mathutils import noise,Vector
    prof=courbe([(39,0),(41,3),(38,9),(33,17),(29.5,30),(27.5,45),(25,58),(18,68)],8)
    zs=np.linspace(0,1,len(prof))
    def bord(v,s):return .055*noise.noise(Vector((s*9.1,v*5.5,1.7)))*2+.05*noise.noise(Vector((s*3.1,v*13,4.2)))
    a0,a1=-2.85,-.25
    def limite(u):
        return .80+.13*math.sin(u*7+.6)+.16*noise.noise(Vector((u*8,.3,8.)))+.05*noise.noise(Vector((u*31,.3,2.)))
    def garde(u,t):
        g0=.03+.10*noise.noise(Vector((t*6,1.,4.)))+.22*t*t;g1=.97+.10*noise.noise(Vector((t*7,2.,9.)))-.36*max(0,t-.2)**1.2
        return g0<u<g1 and t<limite(u)
    def f(u,t):
        a=a0+(a1-a0)*u;r=np.interp(t,zs,prof[:,0]);z=np.interp(t,zs,prof[:,1])
        for c,l,q in ((.27,.014,1.6),(.33,.012,1.1),(.70,.014,1.5),(.76,.012,1.)):r+=q*math.exp(-((t-c)/l)**2)
        return (r*math.cos(a),r*math.sin(a),z)
    o=e.grille(f,190,150,m,ep=5.4,garde=garde)
    for i in range(7):                      # Cartouche : perles et losanges, pas d'écriture.
        a=-2.25+i*.27;r=29.4;z=36
        q=e.boule(1.,m,(r*math.cos(a),r*math.sin(a),z),n=20) if i%2 else None
        if q:q.scale=(2.3,2.3,2.3)
        else:
            q=e.cristal(8.5,2.6,m,n=4,graine=i,biseau=.3);tourner(q,rz=math.degrees(a),pos=(r*math.cos(a),r*math.sin(a),z-4))
    al=random.Random(2)
    for i in range(26):
        a=al.uniform(-2.5,-.9);t=al.choice([.24,.30,.36,.67,.73,.05,.1]);r=np.interp(t,zs,prof[:,0])+2.4;z=np.interp(t,zs,prof[:,1])
        o=e.boule(al.uniform(.8,2.2),vert,(r*math.cos(a),r*math.sin(a),z),(1,1,.55),bosses=.5,maille=.8,graine=i,n=16)


@icone('ore_fragment')
def fragment_strate(e):
    """Bloc de falaise vivante : lits de roche décalés, filon de cuivre."""
    e.pose(24,-32,-6)
    tons=[('#2b2a33','#6d6a78'),('#5b3b28','#b98656'),('#343743','#8b8f9e'),('#6b4a2a','#d8b07a'),('#26303a','#617684'),('#4a2e26','#96664c')]
    z=0;al=random.Random(8)
    for i,(h,l) in enumerate(((13,62),(7,58),(12,63),(6,52),(13,50),(8,34))):
        a,b=tons[i]
        m=e.peint(a,b,arete='#ffe9c8',rugo=.72,grain=.10,relief=.35,etire=(1,2.2,1),ao=8,usure=1.4,facettes=.35)
        o=e.roche((l*al.uniform(.95,1.05),l*.72*al.uniform(.9,1.05),h*1.16),m,graine=30+i,coupes=13,biseau=1.2,serre=.90)
        tourner(o,rz=al.uniform(-9,9),rx=al.uniform(-2,2),pos=(al.uniform(-3,3)+(4 if i>3 else 0),al.uniform(-2,2),z+h/2));z+=h
    cu=e.gemme('#5a1f08','#e07a32','#ffe0a0',force=.6,facettes=1.,metal=.5)
    for x,y,zz,s,g,rx,ry in ((-9,-24,30,20,1,12,60),(4,-23.5,26,17,2,20,96),(-22,-20,36,13,3,-10,40),(16,-21,18,14,4,8,120),(-2,-22,40,11,6,0,20)):
        o=e.cristal(s,4.2,cu,n=5,graine=g,biseau=.3);tourner(o,rx=rx,ry=ry,pos=(x,y,zz))


@icone('memory_thread')
def fil_memoire(e):
    """Bobine de bois cerclée d'or ; le fil luit et s'échappe en boucle vers le haut."""
    e.pose(20,-24,-14)
    b=bois(e,'#8a5a3a','#3a1f16');fl=e.peint('#3f56a8','#dfe6ff','#8ea4ea',rugo=.3,grain=.4,relief=0,ao=2.4,creux=(.12,.12,.34),lueur='#5f86f0',force=.28,degrade=.3)
    for z,s in ((0,1),(56,-1)):
        p=[(0,z),(21,z),(23,z+2*s),(23,z+5.5*s),(20,z+8*s),(12,z+9*s),(0,z+9*s)]
        e.tourne(p,b,n=64);e.tourne([(22.6,z+2*s),(24.6,z+3.7*s),(22.6,z+5.4*s),(21.5,z+3.7*s),(22.6,z+2*s)],e.k.or_,n=64)
        e.tourne([(0,z-.4*s),(7,z-.4*s),(7.4,z-1.8*s),(5,z-2.6*s),(0,z-2.6*s)],e.k.or_,n=40)
        if s<0:e.k.gemme(0,0,4.,e.k.jade).location=(0,0,z+1)
    e.tourne([(12,8),(12,48)],b,n=40)
    L=[]
    for c,(r,pas,ph) in enumerate(((17.5,1.9,0),(18.6,2.7,2.))):
        n=int(40/pas);q=[]
        for i in range(n*26+1):
            t=i/(n*26);a=2*pi*n*t+ph;h=9+38*t+(1.2*math.sin(a*.37) if c else 0)
            rr=r+2.6*math.sin(pi*t)+.35*math.sin(a*1.7);q.append((rr*math.cos(a),rr*math.sin(a),h))
        L.append(q)
    e.fils(L,1.05,fl,resolution=3)
    vif=e.feu('#e6edff','#8fb0ff','#4a6cf0',force=1.35,doux=.95)
    q=courbe([(17,-12,38),(27,-14,44),(38,-10,58),(36,0,74),(22,4,80),(13,2,70),(20,-4,59),(36,-6,66),(46,-4,84),(41,0,99),(30,2,107)],14)
    e.fil(q,((0,1.15),(.7,.95),(1,.2)),vif)
    for t,r in ((.42,2.1),(.66,1.5),(.88,1.9)):
        p=q[int(t*len(q))];e.boule(r,e.feu('#fff3c8','#ffd98a','#e89a30',force=1.7,doux=.95),p,n=20)
    e.halo('#7f9dff',7,.30)


@icone('living_fiber')
def fibre_nervure(e):
    """Tresse de fibres végétales, liée d'or, bouts effilochés."""
    e.pose(20,-20,-40)
    ms=[e.peint(a,b,rugo=.5,grain=.12,relief=.1,ao=3.5,etire=(1,1,.2),velours=.3,creux=(.10,.16,.08)) for a,b in
        (('#557a2a','#c4e47a'),('#8a9a42','#f0f4ac'),('#b8ae64','#fffad4'))]
    al=random.Random(3);L=[[],[],[]]
    def brin(k,z):
        a=z/44*2*pi+2*pi*k/3
        return np.array([12.5*math.sin(a),7.6*math.sin(2*a),z])
    for k in range(3):
        for i in range(38):
            a=al.uniform(0,2*pi);r=8.6*math.sqrt(al.random());w=al.uniform(-.5,.5);q=[]
            hb,ht=al.uniform(-22,-6),al.uniform(90,106)
            for z in np.linspace(hb,ht,46):
                ev=max(0,(10-z)/22)+max(0,(z-74)/22)
                c=brin(k,min(74,max(10,z)));c[2]=z
                s=1+1.5*ev**1.25;c[:2]*=(1-.35*min(1,ev))
                f=a+z*.045+w
                q.append((c[0]*s+r*s*math.cos(f),c[1]*s+r*s*math.sin(f),z-ev*ev*4*abs(math.sin(a))))
            L[(k+(i%7==0))%3].append(q)
    for m,q in zip(ms,L):e.fils(q,((0,.12),(.12,.95),(.88,.95),(1,.12)),m,resolution=2)
    for z in (9,75):
        for d in (-2.6,0,2.6):e.tourne([(16.,z+d-1.7),(17.8,z+d),(16.,z+d+1.7),(14,z+d),(16.,z+d-1.7)],e.k.or_ if d==0 else ficelle(e,'#c9854a','#6b3a1c'),n=40).scale=(1,.8,1)
    lum=e.feu('#fbffe0','#d6ff8a','#8ad04a',force=1.1,doux=.95)
    e.fils(L[2][:4],((0,.1),(.2,.7),(.8,.7),(1,.1)),lum,resolution=2).scale=(1.13,1.13,1)


@icone('amber_sap')
def seve_ambree(e):
    """Goutte d'ambre énorme qui perle d'une écorce moussue."""
    e.pose(8,-22,0)
    am=e.gemme('#7a2000','#e87808','#ffd060',force=.85,facettes=0.,grain=.022,rugo=.04)
    ec=e.peint('#24150f','#7d5a40','#4a3023',arete='#cfa57c',rugo=.8,grain=.13,relief=.6,etire=(.4,2.,2.),ao=7)
    o=e.boule(1.,ec,(0,3,84),(43,16,13),bosses=.30,maille=.11,graine=4,n=90)
    for i,(x,z,r,l) in enumerate(((-30,86,38,30),(24,92,-52,26))):
        q=e.fil([(0,0,0),(0,0,l*.6),(2,0,l)],((0,6.5),(.7,4.2),(1,3.4)),ec,lisser=8);tourner(q,ry=r,pos=(x,2,z))
    mo=e.peint('#2c4a1c','#9cc256',rugo=.9,grain=.6,relief=.8,velours=.6,ao=3)
    al=random.Random(6)
    for i in range(16):
        x=al.uniform(-36,34);e.boule(al.uniform(2.4,5.),mo,(x,al.uniform(-10,2),93+al.uniform(-3,3)-abs(x)*.12),(1.3,1,.6),bosses=.5,maille=.7,graine=i,n=18)
    e.goutte(74,28,am,pointe=1.5).location=(0,-6,0)
    e.fil([(-1,-5,80),(0,-6,66),(0,-6,54)],((0,8),(.5,6.5),(1,10)),am,lisser=8)
    e.goutte(26,7.5,am).location=(-24,-9,52);e.fil([(-24,-8,82),(-24,-9,70)],((0,4.4),(1,1.6)),am)
    e.goutte(17,5.2,am).location=(22,-9,64)
    with e.groupe() as g:
        fe=e.peint('#3b5a1e','#b7cf5c',arete='#eef6b0',rugo=.45,grain=.2,relief=.2)
        e.feuille(30,15,fe,nerf=fe)
    g.a(26,-3,97,ry=-28,rz=18)
    e.halo('#ff9d2a',8,.30)


@icone('molt_plate')
def plaque_mue(e):
    """Écaille de mue : bouclier de corne à cernes de croissance."""
    e.pose(14,-24,8)
    m=e.peint('#173638','#a4d2bf','#417f78',arete='#fff2c4',rugo=.32,grain=.055,relief=.16,ao=5,vernis=.5,usure=2.2)
    from mathutils import noise,Vector
    def contour(a):
        h=1/max(abs(math.cos((a+pi/6)%(pi/3)-pi/6)),.5)
        return (.86+.14*h)*(1+.05*noise.noise(Vector((math.cos(a)*2.4,math.sin(a)*2.4,3))))*(1.+.18*max(0,-math.sin(a))**6)
    def f(u,v):
        a=2*pi*u;r=v*contour(a);k=v*6.2
        d=26*(1-v**2.1)+2.0*(abs((k%1)-.5)*2)**.6*(v>.10)*(1-.25*v)+1.6*noise.noise(Vector((math.cos(a)*v*5,math.sin(a)*v*5,1)))
        d+=2.6*max(0,math.cos(3*a+pi/2))**14*v*(1-v)*4
        return (36*r*math.cos(a),-d,42*r*math.sin(a))
    def garde(u,v):
        a=2*pi*u;b=1-.055*max(0,noise.noise(Vector((math.cos(a)*2.6,math.sin(a)*2.6,7))))*3-.40*max(0,1-abs(u-.14)/.028)**.8-.16*max(0,1-abs(u-.62)/.03)
        return v<b
    e.grille(f,260,150,m,ep=2.6,ferme_u=True,garde=garde,uv=False)
    s=e.gemme('#0c5a4a','#4fe0bf','#e8fff6',force=.7,facettes=0.,rugo=.12)
    for x,z,r in ((0,0,5.),):e.boule(r,s,(x,-26.5+abs(x)*.16,z),(1,.5,1),n=28)


@icone('echo_shard')
def eclat_echo(e):
    """Lame de cristal courbe, prise dans trois ondes sonores."""
    e.pose(16,-26,12)
    m=e.gemme('#17104a','#6c62e6','#e9e2ff',force=.42,facettes=1.,rugo=.08)
    al=random.Random(5);n=5;H=88;som=[(-6,0,0)];ni=7
    for j in range(ni):
        t=(j+.6)/ni;w=17*math.sin(pi*min(1,t*.93+.05))**.75;cx=-16*math.sin(pi*t*.9)+10*t*t+4;z=H*t
        for i in range(n):
            a=2*pi*i/n+.35+.25*t;som.append((cx+w*math.cos(a)*(1+al.uniform(-.09,.09)),w*.55*math.sin(a),z+al.uniform(-2,2)))
    som.append((11,0,H+7));fa=[];T=len(som)-1
    for i in range(n):
        j=(i+1)%n;fa.append((0,1+j,1+i));fa.append((1+(ni-1)*n+i,1+(ni-1)*n+j,T))
        for k in range(ni-1):
            a,b,c,d=1+k*n+i,1+k*n+j,1+(k+1)*n+j,1+(k+1)*n+i
            fa+=[(a,b,c),(a,c,d)] if (i+k)%2 else [(a,b,d),(b,c,d)]
    e.chanfrein(e.maille(som,fa,m,False,teintes=[al.random() for _ in fa]),.6,2,.1)
    on=e.feu('#ece8ff','#a79dff','#6a5cf0',force=1.15,doux=.95)
    for z,r,w in ((22,25,1.5),(45,37,1.25),(68,27,.95)):
        e.fil([(r*math.cos(a)-5+z*.05,r*math.sin(a),z) for a in np.linspace(-pi*.98,pi*.62,120)],((0,.1),(.25,w),(.7,w),(1,.1)),on)
    for x,y,z,s in ((26,-14,84,10),(-30,-8,14,9),(30,6,8,7)):
        o=e.cristal(s,2.4,m,n=4,graine=s,biseau=.2);tourner(o,ry=20,pos=(x,y,z))
    e.halo('#8a80ff',8,.36)


@icone('ash_salt')
def sel_cendres(e):
    """Tas de cendre encore tiède d'où sortent des cubes de sel."""
    e.pose(28,-30)
    c=e.peint('#1d1a20','#8b858c','#4d484f',arete='#d6ccc8',rugo=.95,grain=.22,relief=.6,ao=8,velours=.2)
    from mathutils import noise,Vector
    def f(u,v):
        a=2*pi*u;r=46*v*(1+.10*noise.noise(Vector((math.cos(a)*2,math.sin(a)*2,0)))*2)
        z=32*(math.cos(pi*v)*.5+.5)**.9+5*noise.fractal(Vector((r*math.cos(a),r*math.sin(a),0))*.10,1,2,4)*(1-v**4)
        return (r*math.cos(a),r*math.sin(a)*.86,max(z,0))
    e.grille(f,90,44,c,ferme_u=True,uv=False)
    s=e.gemme('#57507a','#b9b0dc','#f1ecff',force=.30,facettes=1.05,rugo=.10,grain=.05)
    al=random.Random(12)
    for x,y,z,t,rx,ry,rz in ((-2,-8,34,27,14,-10,30),(20,-14,22,19,-18,16,62),(-24,-12,18,20,10,24,12),(8,8,44,17,32,20,20),(-12,4,40,13,40,12,70),
                             (3,-31,12,14,8,-22,40),(-36,-10,7,10,20,10,10),(36,-6,8,11,10,30,50),(-18,-30,7,9,30,5,25),(24,-30,6,8,12,30,80),(-9,-24,24,8,40,30,10)):
        o=e.roche((t,t*al.uniform(.9,1.06),t*al.uniform(.86,1.1)),s,graine=int(t*7+x),coupes=2,biseau=t*.05,serre=1.02);tourner(o,rx,ry,rz,(x,y,z))
    br=e.feu('#fff0a8','#ff8a2a','#c8300c',force=2.6,doux=.6)
    for i in range(15):
        a=al.uniform(pi,2*pi);r=al.uniform(18,42);o=e.boule(al.uniform(.8,1.9),br,(r*math.cos(a),r*.86*math.sin(a),max(1.5,25*(1-r/46))+1),n=12)


@icone('wind_seed')
def graine_courants(e):
    """Graine d'or et de jade portée par son aigrette, un courant s'enroule autour."""
    e.pose(14,-20,-16)
    c=e.gemme('#5a3a0c','#d99a3a','#ffeaae',force=.35,facettes=0.,rugo=.2,grain=.09)
    e.tourne([tuple(q) for q in courbe([(0,-6),(3.6,-2),(11,7),(13,16),(10,26),(4,34),(1.6,40),(0,41)],6)],c,n=48,forme=lambda a,h:1+.09*math.cos(6*a),lisse=True)
    for i in range(6):
        a=2*pi*i/6+.26;q=[(np.interp(z,[-6,7,16,26,34],[0,11.8,13.8,10.8,4.4])*math.cos(a+z*.012),np.interp(z,[-6,7,16,26,34],[0,11.8,13.8,10.8,4.4])*math.sin(a+z*.012),z) for z in np.linspace(-5,33,24)]
        e.fil(q,((0,.3),(.5,1.),(1,.4)),e.k.or_)
    e.fil([(0,0,36),(.6,0,50),(0,0,62)],((0,1.8),(1,1.)),e.peint('#6b5a2c','#d8d08a'))
    al=random.Random(3);R=[];P=[];q=e.peint('#8fc9c0','#ffffff','#d8f4ee',rugo=.5,grain=.2,relief=0,ao=3,creux=(.2,.45,.45),lueur='#9ff2df',force=.35)
    H=[]
    for i in range(44):
        a=2.399*i;b=.18+1.25*((i+.5)/44)**.62;l=al.uniform(38,43);t=np.linspace(0,1,12)
        L=[(l*x*math.sin(b*(.72+.28*x))*math.cos(a),l*x*math.sin(b*(.72+.28*x))*math.sin(a),62+l*x*math.cos(b*(.72+.42*x))) for x in t];R.append(L)
        fin=np.array(L[-1]);d=fin-np.array(L[-3]);d/=np.linalg.norm(d)
        for k in range(9):
            v=np.array([al.gauss(0,1) for _ in range(3)]);v/=np.linalg.norm(v);H.append([fin,fin+(d*.55+v*.8)*3.4,fin+(d*.7+v*1.15)*6.4])
    e.fils(R,((0,1.15),(1,.6)),q,resolution=2);e.fils(H,((0,.85),(1,.2)),q,resolution=2)
    e.boule(3.,e.k.or_,(0,0,62),n=24)
    v=e.feu('#eafffb','#7ff0d8','#2fb8a2',force=1.05,doux=.95)
    for r0,z0,z1,ph,w in ((25,2,44,2.6,2.),(21,-3,34,5.6,1.3)):
        e.fil([((r0-9*t)*math.cos(ph+t*7.2),(r0-9*t)*math.sin(ph+t*7.2),z0+(z1-z0)*t) for t in np.linspace(0,1,80)],((0,.1),(.4,w),(1,.1)),v)
    e.halo('#6fe8d0',7,.22)


@icone('keel_plate')
def plaque_quille(e):
    """Tôle de quille cintrée, rivetée, mangée de balanes et de rouille."""
    e.pose(20,-14,-13)
    m=e.peint('#1d3a44','#8fb4b4','#4a7480',arete='#e6d8bd',metal=.75,rugo=.42,grain=.075,relief=.3,ao=6)
    b=e.peint('#4a2410','#d3854a','#8a4a22',arete='#ffcf98',metal=.8,rugo=.4,grain=.2,relief=.25,ao=4)
    ro=e.peint('#5a230c','#d9702c','#a5481a',rugo=.9,grain=.3,relief=.8,ao=3)
    from mathutils import noise,Vector
    A=lambda u:-.86+1.72*u
    def f(u,v,d=0.):
        a=A(u);r=50+d;return (r*math.sin(a),-r*math.cos(a)+40-9*max(0,1-abs(a)/.16),(v-.5)*66)
    def garde(u,v):
        return v<1-.30*max(0,u-.50)*2+.05*noise.noise(Vector((u*9,2,5)))-.04 and not (u>.86 and v>.60)
    e.grille(f,130,130,m,ep=4.6,garde=garde,uv=False)
    for v0,v1 in ((.03,.15),(.60,.71)):
        e.grille(lambda u,v:f(.012+.976*u if v0<.5 else .012+.86*u,v0+(v1-v0)*v,-0+4.2),80,6,b,ep=1.6,uv=False)
        for i in range(8):
            u=.07+i*.123
            if v0>.5 and u>.83:continue
            x,y,z=f(u,(v0+v1)/2,5.6);e.boule(3.1,b,(x,y,z),n=22)
    for i in range(5):
        u=.10+i*.2;x,y,z=f(u,.38,2.6);e.boule(2.2,m,(x,y,z),n=18)
    ba=e.peint('#7d7264','#f3ead6','#c9bca4',arete='#ffffff',rugo=.8,grain=.4,relief=.4,ao=2.4);al=random.Random(4)
    for u,v,t in ((.20,.30,6.4),(.29,.24,4.6),(.13,.22,4.2),(.24,.40,3.8),(.35,.33,3.1),(.16,.46,2.8),(.62,.86,4.4),(.70,.82,3.)):
        a=A(u)
        with e.groupe() as g:
            e.tourne([(t*1.05,0),(t*.86,t*.5),(t*.52,t*1.05),(t*.36,t*.98),(t*.28,t*.3),(0,t*.2)],ba,n=30,forme=lambda q,h:1+.10*math.cos(6*q)*(1-h*.5))
        x,y,z=f(u,v,1.8);g.a(x,y,z,rx=90,rz=math.degrees(a))
    for i in range(30):
        u=al.choice([.02,.985,al.random()]);v=al.uniform(.02,.9) if u in(.02,.985) else al.choice([.01,.17,.58,.73])
        if u>.84 and v>.55:continue
        x,y,z=f(u,v,2.2);e.boule(al.uniform(1.,2.8),ro,(x,y,z),(1.3,.6,1),bosses=.5,maille=.8,graine=i,n=14)


@icone('cinder_core')
def braise_garde(e):
    """Coeur de braise serré dans une coque de scories fendue."""
    e.pose(18,-20)
    import bmesh
    from mathutils import Vector
    r=e.peint('#17110f','#6b5a54','#352a28',arete='#ffb070',rugo=.85,grain=.14,relief=.6,ao=7,facettes=.4)
    e.boule(28,e.feu('#ffdf7a','#ff8a1e','#e03a08',force=1.5,doux=.98),bosses=.10,maille=.12,n=48)
    bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=1,radius=1.)
    bmesh.ops.dissolve_limit(bm,angle_limit=.02,verts=bm.verts,edges=bm.edges)
    al=random.Random(9);cel=[]
    pts=[Vector((al.gauss(0,1),al.gauss(0,1),al.gauss(0,1))).normalized() for _ in range(15)]
    for _ in range(40):                             # Répartit les plaques sur la sphère.
        for i,p in enumerate(pts):
            f=sum((((p-q)/max(.02,(p-q).length_squared**1.2)) for j,q in enumerate(pts) if j!=i),Vector());pts[i]=(p+f*.02).normalized()
    bm.free()
    for i,p in enumerate(pts):                      # Plaque = cellule de Voronoï extrudée.
        if i==max(range(15),key=lambda k:pts[k].dot(Vector((.25,-.9,.25)))):continue
        b=bmesh.new();bmesh.ops.create_cube(b,size=90.)
        def coupe(co,no):
            g=bmesh.ops.bisect_plane(b,geom=b.verts[:]+b.edges[:]+b.faces[:],plane_co=co,plane_no=no,clear_outer=True)
            q=[x for x in g['geom_cut'] if isinstance(x,bmesh.types.BMEdge)]
            if q:bmesh.ops.contextual_create(b,geom=q)
        for j,q in enumerate(pts):
            if i!=j:
                n=(q-p).normalized();coupe(n*-1.9,n)
        coupe(p*(37+al.uniform(-1.5,3.5)),(p+Vector([al.uniform(-.22,.22) for _ in range(3)])).normalized())
        coupe(p*23,-p)
        for _ in range(9):
            t=Vector([al.gauss(0,1) for _ in range(3)]);t=(t-p*t.dot(p)).normalized();coupe(p*37.5+t*al.uniform(5.,9.),(p*1.05+t*.62).normalized());coupe(t*al.uniform(17,21)+p*30,(t+p*.75).normalized())
        bmesh.ops.recalc_face_normals(b,faces=b.faces)
        me=e.bpy.data.meshes.new('Scorie');b.to_mesh(me);b.free()
        a=me.attributes.new('teinte','FLOAT','FACE');a.data.foreach_set('value',[al.random() for _ in me.polygons])
        e.chanfrein(e._lie('Scorie',me,r),1.1)
    f=e.feu('#ffe9a0','#ff9a2e','#e0440c',force=1.7,doux=.6)
    for i in range(9):
        a=al.uniform(-.9,.9);e.boule(al.uniform(.7,1.6),f,(30*math.sin(a)+al.uniform(-6,6),-26,40+al.uniform(-4,16)),n=12)
    e.halo('#ff7a1e',8,.42)


@icone('mask_fragment')
def eclat_masque(e):
    """Moitié de masque de porcelaine, oeil vide, brisure dorée."""
    e.pose(8,-12,-8)
    from mathutils import noise,Vector
    t=Toile('#efe3d0',grain=.07,graine=5)
    X=lambda x:(x+1)/2
    ox,oy=.62,.575
    for r,w,c in ((.225,.030,'#4a2f7a'),(.265,.010,'#c79a46')):
        t.anneau(X(.42),oy,r*.72,w,c,metal=1. if c=='#c79a46' else 0,ry=r*.42,haut=.55)
    t.trait(courbe([(X(.22),.70),(X(.45),.755),(X(.78),.72),(X(.92),.64)],10),.034,'#3a2466',effile=True,haut=.6)
    t.trait(courbe([(X(.45),.47),(X(.47),.36),(X(.43),.25),(X(.50),.16)],10),.026,'#4a2f7a',effile=True)
    t.rond(X(.47),.135,.016,'#c79a46',metal=1.)
    for k in range(5):t.trait(courbe([(X(.70+.03*k),.50-.05*k),(X(.86),.46-.055*k),(X(.96),.47-.05*k)],8),.009,'#c79a46',metal=1.,haut=.6)
    t.forme([(X(-.02),.262),(X(.12),.285),(X(.27),.255),(X(.12),.215),(X(-.02),.215)],'#a8323c')
    t.rond(X(.0),.86,.045,'#4a2f7a');t.rond(X(.0),.86,.026,'#c79a46',metal=1.,haut=.7)
    t.tacher(lambda a,x,y:a*(1-.22*np.clip((.35-y)*2,0,1)[...,None]*np.array([.4,.8,1.])))
    c,m,l,h=t.couches()
    por=e.imprime(c,m,None,h,rugo=.28,relief=.3,velours=0,vernis=.8,ssr=.12,ao=8)
    H,W=52,36
    def z(x,y):
        d=max(0,1-(x*x*.92+y*y*.86));k=30*d**.52
        g=lambda a,b,s,q:math.exp(-((x-a)/s)**2-((y-b)/q)**2)
        k+=9*math.exp(-(x/.13)**2)*max(0,min(1,(.36-y)*2.2))*max(0,min(1,(y+.36)*7));k+=4*g(0,-.22,.20,.10)
        k+=4*g(.42,.40,.34,.09)+4*g(-.42,.40,.34,.09)-6*g(.42,.16,.24,.15)-6*g(-.42,.16,.24,.15)
        k+=3.4*g(.10,-.47,.20,.05)+3.*g(.08,-.58,.18,.05)-2*g(0,-.525,.24,.018)+3*g(.5,-.12,.22,.22)+3*g(0,-.86,.2,.14)
        return k
    fis=lambda y:-.40+.15*y+.13*math.sin(y*5.1)+.16*noise.noise(Vector((y*4,.5,2)))+.05*noise.noise(Vector((y*19,.5,7)))
    def f(u,v):
        x,y=2*u-1,2*v-1;return (x*W,-z(x,y),y*H)
    def garde(u,v):
        x,y=2*u-1,2*v-1
        if x*x+y*y>.985-.02*(y<-.2):return False
        if x<fis(y):return False
        if ((x-.42)/.235)**2+((y-.15-.10*(x-.42))/.115)**2<1:return False
        return not(y>.55 and x>.45+.4*(1-y)+.08*math.sin(y*40))
    e.grille(f,200,260,por,ep=2.8,garde=garde)
    dor=[(fis(y)*W+.4,-z(fis(y),y)-1.2,y*H) for y in np.linspace(-.97,.97,120)]
    e.fil(dor,.95,e.k.or_pale)
    e.boule(9.5,e.feu('#a88aff','#5a34d8','#1c0c60',force=1.,doux=.2),(15,-10,8),(1.2,.35,.6),n=30)
    for x,zz,s,r in ((-27,26,9,20),(-31,-4,6.5,70),(-26,-36,8,120)):
        o=e.roche((s,2.6,s*1.2),e.peint('#b8a58c','#f3e8d6',arete='#fff',rugo=.3,vernis=.6,grain=.1,relief=0),graine=int(zz)+60,coupes=5,biseau=.4);tourner(o,ry=r,rz=10,pos=(x,-20,zz))
    e.halo('#8a5cff',7,.26)


@icone('struck_ink')
def encre_rayee(e):
    """Encrier carré ; l'étiquette porte trois lignes et une rature qui luit encore."""
    e.pose(20,-32,-7)
    enc=e.gemme('#0b0826','#2c2378','#7f6cf0',force=.42,facettes=.25,rugo=.06,grain=.035)
    ve=e.verre('#a9b4d8',.16,.9)
    b=e.roche((64,64,50),enc,graine=1,coupes=0,biseau=7);b.location=(0,0,25)
    for sx in (-1,1):
        for sy in (-1,1):e.fil([(sx*30.4,sy*30.4,1),(sx*30.6,sy*30.6,46),(sx*21,sy*21,51)],((0,3.2),(.2,1.7),(.8,1.7),(1,.8)),e.k.or_,lisser=8);e.boule(3.6,e.k.or_,(sx*30,sy*30,-1),n=22)
    e.tourne([(21,49),(23,50.4),(21,52),(17,51.6)],e.k.or_,n=56)
    e.tourne([(17,50),(15,53),(15,60),(18,62),(19.5,64.5),(18,67),(13,67)],e.verre('#b4bee0',.35,.95),n=48)
    e.tourne([(12.5,50),(12.5,63)],enc,n=32)
    cire=e.peint('#4a0c18','#c8323e',rugo=.28,grain=.1,relief=.1,vernis=.7,degrade=.4)
    e.tourne([tuple(q) for q in courbe([(0,79),(8,79),(12,77),(13.5,72),(15,68),(19,67),(20.5,64),(18.5,60)],4)],cire,n=60,forme=lambda a,h:1+.10*max(0,.55-h)*2*math.sin(5*a)+.03*math.sin(11*a),lisse=True)
    for a,l in ((-2.1,13),(-1.1,8),(-.4,15),(-2.9,7)):
        x,y=19.4*math.cos(a),19.4*math.sin(a);e.fil([(x,y,63),(x*1.02,y*1.02,63-l*.6),(x*1.02,y*1.02,63-l)],((0,2.2),(.6,1.7),(1,2.7)),cire,lisser=6)
    e.k.etoile(0,0,[7,4.4]*4,2.4,e.k.or_pale,z=79.4)
    t=Toile('#ead9b4',n=512,grain=.12,graine=8);al=random.Random(3)
    for k in range(3):
        y=.74-.22*k;x=.12
        while x<.86:
            w=al.uniform(.05,.12);t.trait([(x+w*i/9,y+.028*math.sin(i*2.3+k)*al.uniform(.4,1.2)) for i in range(10)],.017,'#2a2038',effile=False);x+=w+.045
    t.trait(courbe([(.05,.20),(.3,.36),(.62,.62),(.96,.86)],12),.085,'#241a52',lueur='#8a78ff',effile=True)
    t.tacher(lambda a,x,y:a*(1-.45*np.clip(np.maximum(abs(x-.5),abs(y-.5))*2-.72,0,1)*2.2)[...,None])
    c,_,l,h=t.couches()
    p=e.imprime(c,None,l,h,rugo=.85,force=1.3,velours=0,relief=.2)
    for rz,ox,oy in ((0,0,-33.2),):
        o=e.grille(lambda u,v:((u-.5)*46,-1.2*math.sin(pi*u)*math.sin(pi*v),(v-.5)*32),24,20,p,ep=.6);tourner(o,rx=0,ry=-4,pos=(0,-32.6,24))
    e.fil([(-34,-26,0),(-26,-36,0),(-10,-41,0),(8,-43,0),(24,-40,0)],((0,2.),(.3,6.4),(.6,5.),(1,.6)),enc,aplati=(1,1,.35),lisser=8)
    for x,y,r in ((31,-39,2.2),(37,-35,1.3),(-41,-22,1.8)):e.boule(r,enc,(x,y,.6),(1,1,.5),n=18)
    e.halo('#6a58e8',7,.22)


def coquille(e,mat,R,cotes=11,creux=10.,ouv=2.55,ep=2.2,onde=.05,charniere=.12):
    """Valve de peigne : éventail côtelé dans le plan xz, creux vers -y."""
    def f(u,v):
        a=pi/2+(u-.5)*ouv;r=R*(charniere+(1-charniere)*v)*(1+onde*math.cos((u-.5)*2*pi*cotes)*v**2)*(1-.13*abs(2*u-1)**3)
        y=creux*(math.sin(pi*min(1,v*.86+.10))**.8)*(1-.55*abs(2*u-1)**2.4)+1.7*v*math.cos((u-.5)*2*pi*cotes)
        return (r*math.cos(a),y,r*math.sin(a))
    return e.grille(f,cotes*14,46,mat,ep=ep,uv=False)


@icone('thirteenth_tide_pearl')
def nacre_treizieme(e):
    """Perle de marée dans sa coquille de nacre, treize perles d'or sur le bord."""
    e.pose(22,-16,0)
    na=e._m('nacre_claire',lambda:nacre(e))
    dos=e.peint('#34506a','#c9d3e6','#8fa4c0',arete='#ffffff',rugo=.35,grain=.1,relief=.2,vernis=.6)
    with e.groupe() as g:
        coquille(e,na,58,creux=13)
        o=coquille(e,dos,59.5,creux=14.5,ep=1.4);o.location=(0,2.6,-.6)
        for i in range(13):
            a=pi/2+(i/12-.5)*2.42;r=59.5*(1-.13*abs(i/6-1)**3)
            e.boule(2.5 if i!=6 else 3.6,e.k.or_ if i!=6 else e.k.jade,(r*math.cos(a),-1.4,r*math.sin(a)),n=22)
        e.fil([(59*(1-.13*abs(2*u-1)**3)*math.cos(pi/2+(u-.5)*2.5),0,59*(1-.13*abs(2*u-1)**3)*math.sin(pi/2+(u-.5)*2.5)) for u in np.linspace(0,1,80)],1.1,e.k.or_)
    g.a(0,14,5,rx=-16)
    with e.groupe() as g:coquille(e,na,50,creux=11);o=coquille(e,dos,51,creux=12.4,ep=1.4);o.location=(0,2.4,-.6)
    g.a(0,8,3,rx=-78,rz=180)
    pe=e._m('perle',lambda:perle(e))
    e.boule(16.5,pe,(0,-10,20),n=64)
    for s in (-1,1):
        q=courbe([(0,-46,-4),(s*20,-43,-4),(s*40,-30,-1),(s*52,-14,8),(s*52,-10,20),(s*44,-10,22),(s*42,-11,15),(s*47,-11,13)],10);e.fil(q,((0,3.4),(.6,2.4),(1,.6)),e.k.or_)
        q=courbe([(s*5,-47,-2),(s*17,-46,3),(s*30,-41,6),(s*33,-39,13),(s*26,-40,14),(s*25,-40.5,9)],10);e.fil(q,((0,.6),(.4,1.9),(1,.4)),e.k.or_pale)
    e.k.gemme(0,0,4.2,e.k.jade).location=(0,-50,0);tourner(e.tourne([(5,-1.4),(6,0),(5,1.4),(4.3,0),(5,-1.4)],e.k.or_,n=32),rx=80,pos=(0,-50,0))
    on=e.feu('#fff4e0','#ffe2b0','#d8b8ff',force=1.,doux=.95)
    for r,w in ((23,.7),(29,.5)):e.fil([(r*math.cos(a),-14,20+r*math.sin(a)) for a in np.linspace(.35,pi-.35,60)],((0,.05),(.5,w),(1,.05)),on)
    e.halo('#ffe3c2',9,.42)


def nacre(e,k=1.):
    """Nacre du kit, éclaircie et allumée de l'intérieur pour l'icône."""
    m=e.k.nacre;n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
    r=next(x for x in n if x.bl_idname=='ShaderNodeValToRGB')
    for q in r.color_ramp.elements:q.color=tuple(min(1.,c*.78+.30*k) for c in q.color[:3])+(1.,)
    b=next(x for x in n if x.bl_idname=='ShaderNodeTexNoise');b.inputs['Scale'].default_value=.062
    p.inputs['Metallic'].default_value=.12;p.inputs['Emission Strength'].default_value=.16;L.new(r.outputs['Color'],p.inputs['Emission Color'])
    return m


def perle(e):
    m,p=None,None
    m=e.bpy.data.materials.new('Perle');m.use_nodes=True;n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
    w=n.new('ShaderNodeLayerWeight');w.inputs['Blend'].default_value=.45
    r=n.new('ShaderNodeValToRGB');q=r.color_ramp.elements
    q[0].position,q[0].color=.0,(1.,.93,.84,1);q[1].position,q[1].color=1.,(.42,.50,.80,1)
    for a,c in ((.35,(.96,.80,.80,1)),(.62,(.62,.70,.86,1)),(.80,(.80,.62,.82,1))):q.new(a).color=c
    L.new(w.outputs['Facing'],r.inputs[0]);L.new(r.outputs[0],p.inputs['Base Color']);L.new(r.outputs[0],p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value=.10;p.inputs['Roughness'].default_value=.16;p.inputs['Coat Weight'].default_value=1.;p.inputs['Coat Roughness'].default_value=.05
    return m


@icone('lisane_pearl')
def nacre_lisane(e):
    """Ormeau de nacre noué d'un ruban ; une petite lampe attend au creux."""
    e.pose(10,-16,12)
    from mathutils import noise,Vector
    na=nacre(e,.55);na.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.05
    dos=e.peint('#3b2b2a','#c49c8c','#7a5650',arete='#fff0e0',rugo=.45,grain=.10,relief=.35,vernis=.4)
    ct=lambda a:(1+.17*math.cos(a-2.6)+.08*math.cos(2*a+.9)+.05*math.cos(3*a-1.))*(1+.012*math.sin(a*23))
    def f(u,v,d=0.,k=1.):
        a=2*pi*u;r=v*ct(a)*k;p=24*(1-v**2.4)*(1+.25*math.cos(a-pi*1.4)*v)
        p+=.8*math.sin(v*24+2*math.sin(a))*v*(1-v)*2+.9*noise.noise(Vector((math.cos(a)*v*4,math.sin(a)*v*4,2)))
        return (36*r*math.cos(a),p+d,47*r*math.sin(a))
    T=[(1.62+.27*i,.80,.050+.006*i) for i in range(7)]
    def garde(u,v):return not any((((2*pi*u-a)*v*.9)/t)**2+((v-b)/t)**2<1 for a,b,t in T)
    e.grille(f,300,90,na,ep=1.4,ferme_u=True,garde=garde,uv=False)
    e.grille(lambda u,v:f(u,v,2.4,1.03),300,90,dos,ep=1.6,ferme_u=True,garde=garde,uv=False)
    e.fil([f(u,1.012,.2) for u in np.linspace(0,1,200)],1.5,e.k.or_)
    for a,b,t in T:x,y,z=f(a/2/pi,b,-.4);tourner(e.tourne([(t*41,-.7),(t*41+1.3,0),(t*41,.7),(t*41-.9,0),(t*41,-.7)],e.k.or_pale,n=26),rx=78,ry=-14,pos=(x,y,z))
    sp=[f(.095+.0*t,.80,0) for t in (0,)][0]                # Volute de la coquille.
    e.fil([(sp[0]+(11*(1-t)**1.2)*math.cos(9.5*t+2.6),sp[1]-3-3*t,sp[2]+(13*(1-t)**1.2)*math.sin(9.5*t+2.6)) for t in np.linspace(0,1,90)],((0,.8),(.35,2.6),(1,1.3)),na)
    pe=perle(e)
    for x,z,r in ((9,-20,7.2),(-5,-27,4.6),(15,-31,3.8)):e.boule(r,pe,(x,8-r*.5,z),n=40)
    o=e.k.or_                                               # Petite lampe.
    e.tourne([tuple(q) for q in courbe([(0,-9),(5,-9),(8.4,-5),(9,0),(6.4,3),(3.4,3.6)],6)],o,n=48,lisse=True).location=(-2,1,-3)
    e.fil([(4,1,-4),(12,-1,-3),(14.5,-2,2)],((0,3.2),(1,1.9)),o,lisser=8);e.fil(courbe([(-10,1,-1),(-16,1,1),(-16,1,-7),(-10,1,-7)],8),1.1,o)
    e.flamme(20,4.4,e.feu('#fff6d0','#ffc650','#ff7a1a',force=1.8,doux=.5),graine=3).location=(-2,-3,-1)
    ru=e.peint('#5c0f20','#e0485a','#a82438',arete='#ffc0b8',rugo=.42,grain=.15,relief=.12,velours=.6)
    def ruban(q,l0):
        q=courbe(q,14);t=np.gradient(q,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]
        def g(u,v):
            i=min(len(q)-1,int(round(u*(len(q)-1))));d=np.cross(t[i],[0,-1,.25]);d/=np.linalg.norm(d)+1e-9
            return tuple(q[i]+d*(v-.5)*l0+np.array([0,-1,0])*1.2*math.sin(pi*v))
        return e.grille(g,len(q)-1,6,ru,ep=.7,uv=False)
    x0,z0=-26,-36
    for s,h in ((-1,1.),(1,.92)):
        ruban([(x0,-6,z0),(x0+s*8*h,-12,z0+8),(x0+s*17*h,-10,z0+4),(x0+s*10*h,-9,z0-4),(x0,-7,z0)],6.4)
    ruban([(x0,-7,z0),(x0-5,-10,z0-9),(x0-11,-8,z0-15),(x0-10,-8,z0-24)],6.4);ruban([(x0,-7,z0),(x0+4,-10,z0-10),(x0+1,-9,z0-18),(x0+7,-8,z0-26)],6.4)
    e.boule(4.,ru,(x0,-10,z0),(1.1,.8,1),n=26)
    e.halo('#ffb760',9,.34)

@icone('rust_crust')
def croute_rouille(e):
    """Lamelles de rouille retroussées : la croûte a fleuri."""
    e.pose(50,-24,0)
    from mathutils import noise,Vector
    tons=(('#2a0f08','#8a3a18','#5a2410'),('#4a1c0b','#c25a20','#8a3a14'),('#5a2a10','#e58a3c','#b55a20'),('#7a3c16','#ffc06a','#d98438'))
    al=random.Random(2);z=0
    for i,(R,h) in enumerate(((44,9),(36,14),(27,16),(16,15))):
        a_,b_,c_=tons[i];m=e.peint(a_,b_,c_,arete='#ffd9a0',rugo=.92,grain=.22,relief=.8,ao=6,usure=1.2)
        g=Vector((i*5.1,i*2.3,1.));n=5+i%2;ph=al.uniform(0,6)
        def f(u,v,R=R,h=h,g=g,n=n,ph=ph,z=z):
            a=2*pi*u;lob=.80+.20*abs(math.cos(n*a/2+ph))**.6+.10*noise.noise(Vector((math.cos(a)*3,math.sin(a)*3,0))+g)
            r=R*v*lob;k=max(0,(v-.45)/.55)
            return (r*math.cos(a)*(1-.18*k**2),r*math.sin(a)*.92*(1-.18*k**2),z+h*k**1.7*(.55+.45*math.cos(n*a+ph*2))+1.3*noise.fractal(Vector((r*math.cos(a),r*math.sin(a),0))*.14+g,1,2,4))
        e.grille(f,150,40,m,ep=2.6-.25*i,ferme_u=True,uv=False);z+=5.2
    m=e.peint('#4a1c0b','#e08a3a',rugo=.95,grain=.4,relief=.9,ao=3)
    for i in range(26):
        a=al.uniform(0,2*pi);r=al.uniform(4,36);e.boule(al.uniform(1.1,3.),m,(r*math.cos(a),r*.9*math.sin(a),6+max(0,24-r)*.75+al.uniform(-1,2)),bosses=.5,maille=.7,graine=i,n=14)
    v=e.peint('#1c5a50','#7ad0b4',rugo=.8,grain=.4,relief=.6)
    for i in range(6):a=i*1.05+.4;e.boule(1.7,v,(5*math.cos(a),5*math.sin(a),24.5),bosses=.4,maille=.8,graine=i,n=14)


@icone('furnace_glass')
def verre_fourneau(e):
    """Larme de fonderie : une tête de verre encore rouge, une queue qui vrille."""
    e.pose(12,-14,0)
    q=courbe([(-16,0,-20),(-15,-1,-8),(-8,-2,8),(6,-2,24),(24,-1,36),(38,0,52),(33,2,70),(16,3,72),(9,2,60),(17,0,50),(29,-2,55),(27,-3,64),(21,-3,63)],16)
    R=((0,1.),(.035,12.),(.09,18.5),(.15,20.),(.21,17.5),(.28,12.),(.38,7.2),(.55,4.3),(.75,2.7),(.92,1.5),(1,.4))
    m=e.bpy.data.materials.new('VerreChaud');m.use_nodes=True;n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF']
    p.inputs['Roughness'].default_value=.04;p.inputs['Coat Weight'].default_value=1.
    g=n.new('ShaderNodeNewGeometry');s=n.new('ShaderNodeSeparateXYZ');L.new(g.outputs['Position'],s.inputs[0])
    b=n.new('ShaderNodeTexNoise');b.inputs['Scale'].default_value=.05;b.inputs['Distortion'].default_value=1.4;L.new(g.outputs['Position'],b.inputs['Vector'])
    k=n.new('ShaderNodeMath');k.operation='MULTIPLY_ADD';k.inputs[1].default_value=.0125;L.new(s.outputs['Y'],k.inputs[0])
    k2=n.new('ShaderNodeMath');k2.operation='MULTIPLY_ADD';k2.inputs[1].default_value=.34;k2.inputs[2].default_value=.36;L.new(b.outputs['Fac'],k2.inputs[0]);L.new(k2.outputs[0],k.inputs[2])
    r=n.new('ShaderNodeValToRGB');E=r.color_ramp.elements
    E[0].position,E[0].color=.12,(1.,.42,.06,1);E[1].position,E[1].color=1.,(.10,.42,.26,1)
    for a,c in ((.30,(.92,.16,.02,1)),(.46,(.34,.07,.02,1)),(.60,(.05,.10,.06,1)),(.80,(.03,.26,.16,1))):E.new(a).color=c
    L.new(k.outputs[0],r.inputs[0]);L.new(r.outputs[0],p.inputs['Base Color']);L.new(r.outputs[0],p.inputs['Emission Color'])
    w=n.new('ShaderNodeLayerWeight');w.inputs['Blend'].default_value=.4;f=n.new('ShaderNodeMapRange');f.inputs['To Min'].default_value=1.25;f.inputs['To Max'].default_value=.12
    L.new(w.outputs['Facing'],f.inputs['Value']);L.new(f.outputs[0],p.inputs['Emission Strength'])
    e.fil(q,R,m,resolution=12)
    q2=courbe([(26,-10,-22),(27,-10,-14),(31,-10,-5),(29,-10,6),(24,-10,12)],12);e.fil(q2,((0,.6),(.12,6.),(.3,7.),(.55,3.4),(1,.3)),m,resolution=8)
    bl=e.feu('#fff3d0','#ffd08a','#ff9a4a',force=.9,doux=.5,opacite=.8)
    for x,z,r_ in ((-9,-6,2.),(-20,-16,1.3),(-4,3,1.2),(-13,-22,1.6),(1,14,1.)):e.boule(r_,bl,(x,-21,z),n=16)
    sc=e.peint('#17110f','#5a4a44','#2c2320',arete='#c9a184',rugo=.9,grain=.2,relief=.6)
    for i,(x,z,t) in enumerate(((-34,-34,13),(-20,-38,16),(-2,-39,14),(14,-36,15),(30,-35,11))):
        o=e.roche((t*1.3,t,t*.8),sc,graine=i+3,coupes=9,biseau=.6);tourner(o,rz=i*31,pos=(x,2,z))
    e.halo('#ff7a2a',8,.28)


@icone('beacon_wick')
def meche_phare(e):
    """Grosse mèche tressée, lovée, serrée d'une bague de laiton ; flamme bleue et or."""
    e.pose(22,-18,0)
    c=e.peint('#6a5a44','#f4e6c4','#c9b48c',arete='#fff6dc',rugo=.85,grain=.3,relief=.4,ao=4)
    br=e.peint('#1a1210','#7a5a40',rugo=.9,grain=.3,relief=.4,lueur='#ff7a20',force=.25)
    q=[]
    for i in range(130):
        t=i/129;a=t*2*pi*2.15+.6;r=40-21*t;q.append((r*math.cos(a),r*.92*math.sin(a),5+15*t))
    x,y,z=q[-1]
    q+=[tuple(p) for p in courbe([(x,y,z),(x*.35,y*.1,z+7),(0,0,z+17),(0,0,z+36)],14)[1:]]
    toron(e,q,6.6,c,brins=3,pas=16,serre=.60)
    zt=z+36
    toron(e,[(0,0,zt-2),(0,0,zt+4),(1,0,zt+10)],6.,br,brins=3,pas=16,serre=.55)
    e.tourne([(8,zt-21),(11,zt-20),(12,zt-18),(10.4,zt-16),(10.4,zt-9),(12.4,zt-7),(11.4,zt-4.5),(8.5,zt-4)],e.k.or_,n=56)
    for k in range(4):
        a=k*pi/2-pi/4;e.k.gemme(0,0,2.4,e.k.jade).location=(10.8*math.cos(a),10.8*math.sin(a),zt-12.5)
    e.fil([(q[0][0],q[0][1],q[0][2]),(q[0][0]*1.02,q[0][1]*.9-5,4)],((0,6),(1,3)),c)
    a=e.flamme(52,15.5,e.feu('#7fb4ff','#3d78ff','#1a3ad8',force=1.15,opacite=.8,doux=.25),graine=1,penche=.10);a.location=(0,0,zt-1)
    a=e.flamme(43,10.5,e.feu('#fff0b0','#ffbe4a','#ff7a18',force=1.6,doux=.45),graine=1,penche=.12);a.location=(0,-5,zt+1)
    a=e.flamme(25,6.,e.feu('#ffffff','#fff2c0','#ffd070',force=1.9,doux=.5),graine=1,penche=.12);a.location=(0,-11,zt+2)
    et=e.feu('#fff0c0','#ffc860','#ff9030',force=1.6,doux=.95)
    for x,z_,r in ((-15,30,1.4),(13,38,1.1),(17,20,1.5),(-11,48,1.)):e.boule(r,et,(x,-6,zt+z_),n=12)
    e.halo('#6f9cff',10,.36)


@icone('empty_plate')
def assiette_vide(e):
    """Assiette de faïence bleue, ébréchée et vide, avec sa fourchette."""
    e.pose(58,-18,-8);e.exposition=.74
    n=1024
    t=Toile('#eef0ea',n=n,grain=.05,graine=2)               # Peinte en polaire : x = angle, y = du centre au bord.
    al=random.Random(6)
    for y,w in ((.965,.028),(.72,.012),(.695,.006),(.56,.010)):t.trait(ligne(0,y,1,y),w,'#2c4f9a')
    for i in range(24):
        x=(i+.5)/24;t.trait(courbe([(x-.018,.74),(x,.84),(x+.018,.74)],8),.007,'#2c4f9a');t.rond(x,.885,.0065,'#2c4f9a',ry=.02);t.rond(x+.0208,.80,.004,'#c79a46',ry=.012)
    for i in range(8):
        x=i/8;t.trait(courbe([(x,.10),(x+.02,.30),(x-.012,.42),(x+.006,.52)],8),.006,'#6f8ec8')
    for x,l in ((.60,.0),(.617,.5)):
        t.trait([(x+.010*math.sin(k*1.7)+.03*l*(k/9),1-(.55-.25*l)*k/9) for k in range(10)],.0042,'#5b4632',haut=.15)
    t.tacher(lambda a,x,y:a*(1-.10*np.clip(1-abs(y-.62)*9,0,1)[...,None]))
    c,_,_,h=t.couches(.8)
    m=e.imprime(c,None,None,h,rugo=.30,relief=.35,velours=0,vernis=.45,ao=9)
    p=courbe([(0.01,0),(14,0),(25,.4),(29,2.2),(33,5.6),(40,7.6),(46,9.4),(47.6,10.6)],8)
    def garde(u,v):return not(abs(u-.605)<.020*max(0,(v-.90)/.10) or abs(u-.22)<.011*max(0,(v-.95)/.05))
    def f(u,v):
        i=v*(len(p)-1);k=min(int(i),len(p)-2);r,z=p[k]+(p[k+1]-p[k])*(i-k);a=2*pi*u;return (r*math.cos(a),r*math.sin(a),z)
    e.grille(f,260,80,m,ep=2.6,ferme_u=False,garde=garde)
    e.tourne([(20,-3),(22,-3.4),(23,-1),(20,-.6),(20,-3)],m,n=60)
    ar=e.peint('#2c3038','#c8ccd2','#868c96',arete='#ffffff',metal=.95,rugo=.25,grain=.1,relief=.08,ao=3)
    with e.groupe() as g:
        e.fil([(0,-50,1),(0,-30,2.2),(0,-8,3),(0,4,2.4),(0,12,1.)],((0,2.9),(.25,2.2),(.6,1.4),(1,2.4)),ar,aplati=(1,1,.7),lisser=8)
        for x in (-4.5,-1.5,1.5,4.5):e.fil([(x*.35,11,1),(x,16,.6),(x,26,2.),(x,34,4.4)],((0,1.5),(.5,1.05),(1,.45)),ar,lisser=8)
    g.a(27,-19,13.5,rx=6,rz=33)
    for x,y,r in ((-29,-43,3.6),(-22,-47,2.2)):
        o=e.roche((r*2,r*1.5,2.),e.peint('#b8c0c4','#ffffff',arete='#2c4f9a',rugo=.2,vernis=.8,grain=.1,relief=0),graine=int(r*9),coupes=6,biseau=.3);tourner(o,rz=30,pos=(x,y,1))


# ---------------------------------------------------------------- Matières
@icone('caravan_hide_tuft')
def touffe_caravane(e):
    """Mèche de toison : boucles épaisses sur un lambeau de cuir, cordon rouge et perle d'os."""
    e.pose(12,-18,-14)
    ms=[e.peint(a,b,rugo=.9,grain=.09,relief=.10,ao=6,velours=.9,creux=(.34,.20,.14)) for a,b in (('#6b4526','#b8875a'),('#9a6f44','#e4c39a'),('#c09a70','#fff0d8'))]
    al=random.Random(7);S=[[],[],[]]
    M=[(a,b) for b in (0,1,2) for a in np.linspace(-1,1,7-b)]
    for i,(a,b) in enumerate(M):                              # Mèches ondulées, enroulées au bout.
        a+=al.uniform(-.08,.08);l=(66-7*abs(a)*2-8*b)*al.uniform(.92,1.06);y=-6*b+4;ph=al.uniform(0,6);s=-1 if a<0 else 1
        def axe(t):
            x=a*(11+21*t**.7)+3.2*math.sin(t*9+ph)*t;z=-l*t
            if t>.80:k=(t-.80)/.20*4.6;R=5.4;x+=s*R*(1-math.cos(k))*.8;z=-l*.80-R*math.sin(k)*1.1
            return np.array([x,y-5*math.sin(pi*t)-3*b*t,z])
        T=np.linspace(0,1,46);R=np.interp(T,[0,.18,.62,1],[2.2,4.6,4.1,.9])
        for q in range(13):
            f=2*pi*q/13+ph;r0=.55+.45*(q%3)/2;S[(i*2+q//4)%3].append([tuple(axe(t)+np.array([math.cos(f+t*5.5),math.sin(f+t*5.5)*.9,0])*r*r0) for t,r in zip(T,R)])
    for m,L in zip(ms,S):e.fils(L,((0,1.1),(.25,1.55),(.8,1.35),(1,.3)),m,resolution=2)
    cu=cuir(e,'#7a4526','#c88a54')
    o=e.tourne([tuple(q) for q in courbe([(0,12),(9,11.4),(12.4,8),(13.4,1),(14.4,-7),(15.6,-9),(14.4,-9.6),(12,-7)],6)],cu,n=80,forme=lambda a,h:1+.02*math.sin(5*a),lisse=True);o.scale=(1,.72,1);e.bosseler(o,.7,.16,3)
    for z in (6.4,-5.6):
        for i in range(17):
            a=pi+pi*(i+.5)/17;R=np.interp(z,[-7,1,8],[14.6,13.6,12.6])+.5;b=a+.09;e.fil([(R*math.cos(a),.72*R*math.sin(a),z-.8),((R+.8)*math.cos((a+b)/2),.72*(R+.8)*math.sin((a+b)/2),z),(R*math.cos(b),.72*R*math.sin(b),z+.8)],.62,ficelle(e,'#f4deb0','#a07a48'))
    ro=e.peint('#5a0e14','#dc4636',rugo=.55,grain=.4,relief=.2,velours=.6,ao=3)
    toron(e,courbe([(-5,0,8),(-8.6,0,21),(0,0,30),(8.6,0,21),(5,0,8)],12),2.3,ro,pas=5)
    tourner(e.tourne([(4.4,-1.6),(6,0),(4.4,1.6),(3,0),(4.4,-1.6)],e.k.or_,n=30),rx=90,pos=(0,-9.9,1));e.k.gemme(0,0,3.4,e.k.jade).location=(0,-9.6,1)
    q=courbe([(5,-9,2),(13,-15,-6),(18,-19,-18),(16,-20,-31)],10);toron(e,q,1.9,ro,pas=4)
    e.tourne([tuple(q) for q in courbe([(1.4,-6),(5.2,-4),(6.4,0),(5.2,4),(1.4,6)],5)],e.k.ivoire,n=40).location=(16,-20,-36)
    e.fil(boucle(16,-20,-36,6.2,40),.8,e.k.or_);e.k.gemme(0,0,2.6,e.k.jade).location=(16,-20,-44)


def plume(e,L,l,mat,tige,graine=0,arc=.16,duvet=.3,barbes=74,clair=None):
    """Plume le long de z : tige arquée, barbes fines, duvet à la base."""
    al=random.Random(graine);A=lambda t:np.array([arc*L*math.sin(t*pi*.55)*t,-.05*L*t*t,L*t])
    e.fil([A(t) for t in np.linspace(-.10,.99,40)],((0,1.5),(.4,1.),(1,.18)),tige)
    B=[];D=[]
    for s in (-1,1):
        for i in range(barbes):
            t=.05+.94*(i/(barbes-1))+al.uniform(-.004,.004);w=l*(math.sin(pi*min(1,.10+t*.90)**.72)**.75)*(.95+.1*al.random())
            if s<0:w*=.86
            p=A(t);d=np.array([s*.80,0,.62])
            du=t<duvet
            q=[p+d*w*k+np.array([0,-1.8*math.sin(pi*k)-(3*al.random()-1.5)*k*du,(.16*w*k*k)-(w*.75*k*k if du else 0)]) for k in np.linspace(0,1,8)]
            if du:q=[a+np.array([al.uniform(-1,1),al.uniform(-1.6,1.6),al.uniform(-1,1)])*1.2*k for a,k in zip(q,np.linspace(0,1,8))]
            (D if du else B).append(q)
    e.fils(B,((0,.75),(.7,.72),(1,.16)),mat,resolution=2)
    if D:e.fils(D,((0,.7),(.6,.6),(1,.12)),clair or mat,resolution=2)


@icone('glider_down')
def duvet_griffon(e):
    """Trois plumes duveteuses, bout bleu orage, liées d'un fil d'or."""
    e.pose(6,-10,0)
    bl=e.peint('#8fa3b4','#ffffff','#dfe8ee',rugo=.7,grain=.2,relief=0,ao=3.,creux=(.30,.40,.52),velours=.5)
    or_=e.peint('#8a5a22','#f2cf86',rugo=.5,grain=.2,relief=0)
    def nuance(b0,b1,z0,z1):
        m=e.peint('#7f93a6','#f6fbff','#c9d8e4',rugo=.6,grain=.2,relief=0,ao=3,creux=(.25,.36,.5),detail=5.5+len(b0)*0+z0*.001).copy()
        n=m.node_tree.nodes;L=m.node_tree.links;p=n['Principled BSDF'];s=p.inputs['Base Color'].links[0].from_socket
        c=n.new('ShaderNodeTexCoord');x=n.new('ShaderNodeSeparateXYZ');L.new(c.outputs['Object'],x.inputs[0])
        r=n.new('ShaderNodeMapRange');r.inputs['From Min'].default_value=z0;r.inputs['From Max'].default_value=z1;L.new(x.outputs['Z'],r.inputs['Value'])
        q=n.new('ShaderNodeMix');q.data_type='RGBA';L.new(r.outputs[0],q.inputs['Factor']);L.new(s,q.inputs['A']);q.inputs['B'].default_value=(*rvb(b0),1);L.new(q.outputs['Result'],p.inputs['Base Color'])
        return m
    for (x,y,rz,ry,L,l,g,arc) in ((-3,3,0,-33,82,15,1,-.18),(3,2,0,31,80,15,2,.18),(0,-5,0,-2,98,18,3,.07)):
        with e.groupe() as gr:plume(e,L,l,nuance('#3f78a8','',L*.55,L*1.0),or_,graine=g,arc=arc,duvet=.36,clair=bl,barbes=84)
        gr.a(x,y,0,ry=ry)
    D=[];al=random.Random(4)
    for i in range(150):
        a=al.uniform(0,2*pi);b=al.uniform(-.2,1.2);r=al.uniform(10,20);d=np.array([math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b)])
        D.append([np.array([0,-3,6]),np.array([0,-3,6])+d*r*.5+np.array([0,0,1]),np.array([0,-3,6])+d*r+np.array([al.uniform(-3,3),0,al.uniform(-3,3)])])
    e.fils(D,((0,.7),(.6,.6),(1,.1)),bl,resolution=2,lisser=4)
    for z in (-3.4,-.6,2.2):e.tourne([(4.4,z-1.5),(6,z),(4.4,z+1.5),(3.4,z),(4.4,z-1.5)],e.k.or_,n=40)
    e.k.gemme(0,0,3.,e.k.jade).location=(0,-6.4,-.6)


# ================================================================ Recettes : vivres
def vapeur(e,x,y,z,h,w=3.2,ton='#dff3ee',sens=1,force=.55,opacite=.45):
    """Volute de vapeur : ruban de fumée qui s'enroule en haut."""
    q=courbe([(x,y,z),(x+sens*h*.13,y-1,z+h*.20),(x+sens*h*.02,y-1,z+h*.42),(x-sens*h*.10,y-1,z+h*.62),(x+sens*h*.01,y-1,z+h*.82),(x+sens*h*.12,y-1,z+h)],14)
    return e.fil(q,((0,.1),(.25,w),(.62,w*1.15),(.85,w*.6),(1,.1)),e.feu('#ffffff',ton,ton,force=force,opacite=opacite,doux=.05),aplati=None)


def flacon(e,profil,verre,liquide,niveau,retrait=2.2,n=64,forme=None):
    """Flacon soufflé et son liquide ; `profil` est extérieur, du fond vers le col."""
    p=courbe(profil,6);e.tourne([tuple(q) for q in p],verre,n=n,lisse=True,forme=forme)
    q=[(max(0,r-retrait),z+(retrait if i<3 else 0)) for i,(r,z) in enumerate(map(tuple,p)) if z<niveau]
    q.append((max(0,np.interp(niveau,[z for _,z in p],[r for r,_ in p])-retrait),niveau));q.append((0,niveau+.2))
    if q[0][0]>0:q.insert(0,(0,q[0][1]))
    e.tourne(q,liquide,n=n,lisse=.9,forme=forme)


@icone('heal_draught')
def infusion_seve(e):
    """Fiole ronde de sève ambrée, une feuille infuse dedans."""
    e.pose(14,-20,-9)
    li=e.gemme('#7a1c00','#f0731a','#ffe08a',force=.75,facettes=0.,grain=.03,rugo=.12)
    v=e.verre('#ffe6c4',.10,.80)
    flacon(e,[(0,0),(13,.6),(25,8),(30,23),(26,38),(15,48),(9.5,54),(9,66),(12,69),(12.4,72),(9.4,73)],v,li,40)
    fe=e.peint('#2c4a12','#a8cc4a',arete='#f2ffb8',rugo=.4,grain=.2,relief=.2)
    with e.groupe() as g:e.feuille(26,13,fe,nerf=fe)
    g.a(-9,-24,14,rx=78,ry=-38,rz=0)
    bouchon(e,8.4,14,66)
    toron(e,[(10.4*math.cos(a),10.4*math.sin(a),56+.5*math.sin(3*a)) for a in np.linspace(0,2*pi,40)],1.7,ficelle(e))
    toron(e,[(10.4*math.cos(a),10.4*math.sin(a),59.4+.5*math.cos(2*a)) for a in np.linspace(0,2*pi,40)],1.6,ficelle(e))
    with e.groupe() as g:e.feuille(24,11,fe,nerf=fe);tourner(e.feuille(19,9,fe,nerf=fe),rz=48)
    g.a(8,-8,58,ry=20,rz=-30)
    b=e.feu('#fff2c0','#ffd27a','#ffb040',force=1.1,doux=.7,opacite=.8)
    for x,y,z,r in ((10,-24,30,1.8),(3,-27,24,1.2),(14,-21,20,1.4),(-2,-26,36,1.1),(8,-25,13,1.)):e.boule(r,b,(x,y,z),n=16)
    tourner(e.boule(1.,e.feu('#ffffff','#fff2e0','#ffe0b0',force=.9,doux=.3,opacite=.7),(-16,-25,33),(2.4,1.,8.),n=24),ry=24)
    e.halo('#ff9a3a',7,.26)


@icone('ash_antidote')
def antidote_cendres(e):
    """Fiole conique à long col : un liquide vert pâle où retombe la cendre."""
    e.pose(12,-24,8)
    li=e.gemme('#2a3a34','#8fd0a4','#f2ffe6',force=.55,facettes=0.,grain=.045,rugo=.12)
    v=e.verre('#d6ece4',.12,.85)
    f=lambda a,h:1+.05*math.cos(6*a)*max(0,1-h*1.6)
    flacon(e,[(0,0),(29,.4),(32,4),(28,14),(17,34),(8.5,50),(7,60),(7,76),(10,79),(10,82),(7.4,83)],v,li,33,forme=f)
    c=e.peint('#2a272c','#9c9698','#5e5a5e',arete='#e8e0dc',rugo=.9,grain=.3,relief=.6,ao=4)
    e.tourne([(0,2.4),(26,2.4),(24.4,8),(12,9.6),(0,8.4)],c,n=60,forme=f)
    al=random.Random(4);p=e.peint('#5a5658','#d6d0cc',rugo=.9,grain=.4)
    for i in range(24):
        z=al.uniform(9,31);r=np.interp(z,[4,14,34],[29,25,14])*al.uniform(.55,.93);a=al.uniform(-2.7,-.45);e.boule(al.uniform(.5,1.4),p,(r*math.cos(a),r*math.sin(a),z),bosses=.4,maille=1.,graine=i,n=10)
    ci=e.peint('#2c2a34','#8d8a9c',rugo=.3,grain=.12,relief=.1,vernis=.7)
    e.tourne([tuple(q) for q in courbe([(0,93),(6,93),(9,91),(10.5,85),(12,81),(11.4,77),(9,75)],4)],ci,n=50,forme=lambda a,h:1+.09*max(0,.6-h)*2*math.sin(5*a),lisse=True)
    e.k.etoile(0,0,[5,3]*4,1.7,e.k.or_pale,z=93.3)
    for z in (44,47.4):e.tourne([(11.4 if z<46 else 10.,z-1.4),(13.2 if z<46 else 11.6,z),(11.4 if z<46 else 10.,z+1.4),(9,z),(11.4 if z<46 else 10.,z-1.4)],e.k.bronze,n=44)
    s=e.gemme('#5d5878','#d2cce4','#ffffff',force=.35,facettes=1.,rugo=.1)
    toron(e,courbe([(9,-9,46),(17,-16,40),(20,-19,33)],8),1.1,ficelle(e,'#cfc4b0','#6a5e50'),pas=3)
    tourner(e.roche((9,9,9),s,graine=4,coupes=2,biseau=.6,serre=1.02),30,24,14,(20,-20,27))
    e.halo('#a8f0b8',7,.20)


@icone('clean_water')
def eau_source(e):
    """Seau de bois cerclé, plein d'une eau claire ; une goutte y retombe en couronne."""
    e.pose(33,-24,0)
    b=[bois(e,'#b07a46','#54301a'),bois(e,'#9a6838','#452512'),bois(e,'#c08c54','#5e3820')]
    n=16
    for i in range(n):
        a0=2*pi*i/n+.012;a1=2*pi*(i+1)/n-.012
        def f(u,v,a0=a0,a1=a1):
            a=a0+(a1-a0)*u;r=25+9*v+.9*math.sin(pi*u);return (r*math.cos(a),r*math.sin(a),48*v+(1.4 if i%3==0 else 0)*v)
        e.chanfrein(e.grille(f,8,6,b[i%3],ep=4.4,uv=False),.6)
    e.tourne([(0,1),(24,1),(24,4),(0,4)],b[1],n=48)
    fe=e.peint('#1c2126','#7d8a90','#454f56',arete='#dfe8ea',metal=.9,rugo=.4,grain=.15,relief=.2,ao=4)
    for z in (9,37):
        r=25+9*z/48+2.6;e.tourne([(r,z-3.4),(r+1.6,z-3),(r+2.1,z+3),(r+.6,z+3.4),(r-1,z)],fe,n=72)
        for i in range(8):a=i*pi/4+.2;e.boule(1.3,fe,((r+2.)*math.cos(a),(r+2.)*math.sin(a),z),n=12)
    ea=e.gemme('#06364e','#2f9cc4','#d8fbff',force=.62,facettes=0.,grain=.04,rugo=.04)
    e.grille(lambda u,v:(30.6*v*math.cos(2*pi*u),30.6*v*math.sin(2*pi*u),41+1.5*math.cos(v*17)*(1-v*.8)),64,40,ea,ferme_u=True,uv=False)
    def cour(u,v):
        a=2*pi*u;d=max(0,math.cos(a*7/1))**2.2;h=10*v*(.35+.95*d);r=7+3.6*v**1.4+d*v*2.2;return (r*math.cos(a),r*math.sin(a),40.5+h)
    e.grille(cour,140,14,ea,ep=1.4,ferme_u=True,uv=False)
    e.goutte(14,4.6,ea).location=(0,0,58)
    for k in range(7):a=2*pi*k/7;e.boule(1.35 if k%2 else 1.9,ea,(12.6*math.cos(a),12.6*math.sin(a),56+2*(k%3)),n=16)
    for s in (-1,1):e.chanfrein(tourner(e.roche((7,5,16),b[0],graine=2,coupes=0,biseau=1.),pos=(s*35.4,0,50)),.4)
    toron(e,courbe([(-35.6,-2,54),(-38,-11,43),(-28,-31,24),(0,-41,15),(28,-32,24),(38,-11,43),(35.6,-2,54)],16),1.9,ficelle(e),pas=5)


@icone('rib_bread')
def pain_nervure(e):
    """Miche en feuille, entaillée comme une nervure, farinée."""
    e.pose(36,-34,0)
    m=e.peint('#7a3a10','#e0a04a','#bd7426',arete='#ffe2a4',rugo=.55,grain=.09,relief=.22,ao=6,ssr=.08,degrade=.35,creux=(.35,.16,.06))
    mie=e.peint('#d8b078','#fff0cc',rugo=.85,grain=.5,relief=.6,ao=2.5,creux=(.6,.4,.2))
    L,W,H=50,25,23
    larg=lambda x:W*max(0,1-abs(x)**2.3)**.62*(1+.10*x)
    F=[(-.70,1),(-.42,1),(-.12,1),(.18,1),(.46,1)]
    def entaille(x,s):                                     # Profondeur d'entaille en (x, s).
        d=0
        for x0,_ in F:
            c=x-(x0+.30*abs(s)**.9);d=max(d,math.exp(-(c/.040)**2)*min(1,max(0,(abs(s)-.10)*9))*max(0,1-abs(s)**6))
        return max(d,math.exp(-(s/.055)**2)*max(0,1-abs(x/.84)**10))
    from mathutils import noise,Vector
    def f(u,v,d=0.):
        x=2*u-1;b=pi*v*1.0;s=math.cos(b);w=larg(x);h=H*max(0,1-abs(x)**2.6)**.6
        z=h*math.sin(b)**.85;k=entaille(x,s) if .06<v<.94 else 0
        z+=(1.5*noise.fractal(Vector((x*5,s*3,1)),1,2,3)-5.2*k+1.8*max(0,math.sin(pi*min(1,2.4*(k)))-.2))*min(1,z/6)
        return (L*x,-w*s*1.02,z+d)
    e.grille(f,190,130,m,uv=False)
    e.grille(lambda u,v:(L*(2*u-1),(v-.5)*2*larg(2*u-1),.3),60,8,m,uv=False)
    for x0,_ in F:
        for sg in (-1,1):
            q=[]
            for t in np.linspace(.13,.88,22):
                x=x0+.30*t**.9;v=math.acos(-sg*-t)/pi if False else math.acos(max(-1,min(1,sg*t)))/pi;p=f((x+1)/2,v);q.append((p[0],p[1],p[2]+.7))
            e.fil(q,((0,.4),(.5,2.7),(1,.3)),mie,aplati=None)
    q=[f((x+1)/2,.5,.6) for x in np.linspace(-.80,.80,60)];e.fil(q,((0,.3),(.3,2.2),(.7,2.2),(1,.3)),mie)
    fa=e.peint('#e8dcc4','#ffffff',rugo=1.,grain=.6,relief=0);al=random.Random(3)
    for i in range(120):
        x=al.uniform(-.8,.8);v=al.uniform(.2,.8);p=f((x+1)/2,v,.3);e.boule(al.uniform(.25,.6),fa,p,n=6)


def bol(e,R,H,mat,filet=None,pied=True,ep=2.6,n=80):
    p=courbe([(0,2),(R*.42,2),(R*.72,H*.22),(R*.93,H*.60),(R,H)],8)
    q=[(r-ep,z+ep*.7) for r,z in p[::-1]];q[-1]=(0,q[-1][1])
    e.tourne([tuple(a) for a in p]+[(R-ep*.5,H+ep*.45)]+[(max(0,r),z) for r,z in q],mat,n=n,lisse=.9)
    if pied:e.tourne([(R*.46,3),(R*.44,-2.4),(R*.38,-2.4),(R*.38,2)],mat,n=n)
    if filet:e.tourne([(R-ep*1.05,H+.2),(R-ep*.5,H+ep*.62),(R+.55,H+.1),(R+.2,H-1.8),(R-.6,H-1.)],filet,n=n)


@icone('warm_broth')
def bouillon_ambre(e):
    """Bol de céladon, bouillon doré, pastilles de sève et deux volutes de vapeur."""
    e.pose(34,-20,0)
    ce=e.peint('#0d3a3c','#4f9f98','#236a68',arete='#d8f5e8',rugo=.22,grain=.06,relief=.05,ao=7,vernis=.9)
    bol(e,38,31,ce,e.k.or_)
    for i in range(12):                                     # Vagues d'or sur la panse.
        a=2*pi*i/12;q=[]
        for t in np.linspace(0,1,24):
            b=a+(t-.5)*.50;z=15+4.6*math.sin(t*pi)+(3.*math.sin(t*2*pi) if t>.5 else 0);r=np.interp(z,[2,8.8,20.6,31],[16,28.4,35.8,38])+.35;q.append((r*math.cos(b),r*math.sin(b),z))
        e.fil(q,((0,.15),(.5,.95),(1,.2)),e.k.or_pale,resolution=3)
    bo=e.gemme('#a84a04','#f5a828','#ffeaa0',force=.45,facettes=0.,grain=.055,rugo=.06)
    e.grille(lambda u,v:(35.5*v*math.cos(2*pi*u),35.5*v*math.sin(2*pi*u),25.6+.5*math.sin(u*9+v*12)),64,24,bo,ferme_u=True,uv=False)
    al=random.Random(5);g=e.feu('#fff0b0','#ffd060','#ffb030',force=.8,doux=.4,opacite=.55)
    for i in range(18):a=al.uniform(0,6.3);r=al.uniform(4,30);o=e.boule(al.uniform(1.,3.4),g,(r*math.cos(a),r*math.sin(a),26.4),(1,1,.18),n=20)
    v=e.peint('#2f5a1c','#a8d060',arete='#f0ffc0',rugo=.5,grain=.3)
    for x,y,r in ((-12,-8,20),(3,-17,80),(13,6,150),(-6,10,-40),(20,-9,10)):
        with e.groupe() as q:e.fil(boucle(0,0,0,3.4,24),1.05,v)
        q.a(x,y,27.4,rx=al.uniform(-12,12),rz=r)
    for x,y,r in ((-19,3,20),(7,-4,-50),(-3,-21,100)):
        with e.groupe() as q:e.feuille(9,5,v,nerf=v)
        q.a(x,y,27.2,rz=r)
    ro=e.peint('#8a3a12','#f0a04a',arete='#ffe0a8',rugo=.5,grain=.3)
    for x,y,s in ((14,-20,5),(-22,-9,5.5),(24,4,4.6)):tourner(e.tourne([(0,-1.2),(s,-1.),(s,1.),(0,1.2)],ro,n=24),rx=16,ry=10,pos=(x,y,27.4))
    b=bois(e,'#c08a50','#5a3318')
    with e.groupe() as q:
        e.fil([(0,0,0),(0,0,30),(1.5,0,58)],((0,2.4),(.6,2.1),(.9,2.9),(1,1.8)),b,lisser=10)
        e.boule(8.4,b,(0,0,-6),(1,.46,1.25),n=30)
    q.a(17,10,30,rx=-14,ry=38,rz=0)
    vapeur(e,-10,4,29,46,3.4);vapeur(e,3,0,29,56,3.8,sens=-1);vapeur(e,14,-4,29,36,2.8)
    e.halo('#ffb040',7,.16)


@icone('field_ration')
def ration_veilleurs(e):
    """Paquet de toile cirée noué, biscuits de garde et poisson séché dessous."""
    e.pose(30,-34,0)
    bi=e.peint('#8a5424','#ecc07a','#c08a46',arete='#fff0c4',rugo=.85,grain=.35,relief=.6,ao=4)
    for k,(z,r,dx) in enumerate(((3.4,-3,-3),(10.4,5,2))):
        with e.groupe() as g:
            e.chanfrein(e.roche((74,56,6.2),bi,graine=9+k,coupes=0,biseau=0),1.8,3)
            tr=e.peint('#3a1f0c','#7a4a22',rugo=1.)
            for i in range(9):
                for j in (-1,1):e.boule(1.2,tr,(-32+i*8,j*28,0),(1,.4,1),n=10)
            for j in range(7):e.boule(1.2,tr,(37,-24+j*8,0),(.4,1,1),n=10);e.boule(1.2,tr,(-37,-24+j*8,0),(.4,1,1),n=10)
        g.a(dx,0,z,rz=r)
    t=e.peint('#152a34','#4f7d86','#28505c',arete='#bfe0dc',rugo=.5,grain=.07,relief=.15,ao=8,velours=.25,vernis=.15)
    from mathutils import noise,Vector
    def f(u,v):                                             # Ballot : pavé souple, pincé vers le noeud.
        a=2*pi*u;b=pi*(v-.5);c,s=math.cos(a),math.sin(a);p=lambda q,k:math.copysign(abs(q)**k,q)
        x=30*p(c,.42)*max(0,math.cos(b))**.36;y=22*p(s,.42)*max(0,math.cos(b))**.36;z=13*p(math.sin(b),.62)
        r=math.hypot(x/30,y/22);pl=(1.3*math.sin(9*a)*max(0,math.sin(b))*(r))+1.*noise.noise(Vector((x*.12,y*.12,z*.12)))
        if b>0:z+=7*max(0,1-r)**1.4
        return (x*(1+.02*pl),y*(1+.02*pl),z+pl+27)
    e.grille(f,130,60,t,ferme_u=True,uv=False)
    co=ficelle(e,'#e8c88a','#8a6230')
    toron(e,courbe([(0,-23.4,17),(0,-24.4,28),(0,-21,39),(0,-9,43),(0,0,46),(0,9,43),(0,21,39),(0,24.4,28),(0,23.4,17)],10),1.9,co)
    toron(e,courbe([(-31.6,0,17),(-32.4,0,28),(-28,0,39),(-12,0,43),(0,0,46),(12,0,43),(28,0,39),(32.4,0,28),(31.6,0,17)],10),1.9,co)
    for s,r in ((1,24),(-1,-30)):                           # Oreilles du noeud.
        def g(u,v,s=s):
            w=(6.5*math.sin(pi*min(1,u*.8+.12))+1.5);return (s*26*u,(v-.5)*2*w,46+13*math.sin(pi*u*.72)+2.2*math.cos((v-.5)*2*pi)*u+1.2*math.sin(v*9)*u)
        tourner(e.grille(g,26,14,t,ep=1.6,uv=False),rz=r)
    e.boule(5.4,t,(0,0,47),(1.1,1,.85),bosses=.2,maille=.3,n=28)
    ci=e.peint('#5a0f16','#cf3f3a',rugo=.32,grain=.1,relief=.1,vernis=.6)
    with e.groupe() as g:
        e.tourne([tuple(q) for q in courbe([(0,2.4),(4,2.3),(5.4,2.9),(7.6,2.2),(8,0),(0,-.4)],4)],ci,n=44,forme=lambda a,h:1+.06*math.sin(5*a)+.04*math.sin(8*a+1),lisse=True)
        e.k.etoile(0,0,[4.6,2.8]*4,1.5,e.k.or_pale,z=2.5)
    g.a(11,-24.6,28,rx=84,rz=4)
    po=e.peint('#3a4048','#c9b48e','#8a7c66',arete='#fff4d4',metal=.25,rugo=.4,grain=.25,relief=.4,ao=3)
    with e.groupe() as g:
        e.grille(lambda u,v:(46*u-8,(v-.5)*2*(8.6*math.sin(pi*min(1,u*.92+.08))**.8+.7),2.4*math.sin(pi*v)*math.sin(pi*min(1,u+.06))),40,14,po,ep=1.4,uv=False)
        for s in (-1,1):e.grille(lambda u,v,s=s:(36+13*u,s*(9*u*v+1.),1.),10,6,po,ep=1.,uv=False)
        e.boule(1.1,e.peint('#050508','#1a1a20',rugo=.1),(-2,-2.6,2.4),n=12)
        for i in range(5):e.fil([(6+i*5,-5+abs(i-2)*.8,2.),(7.6+i*5,0,3.3),(6+i*5,5-abs(i-2)*.8,2.)],.45,e.peint('#4a3a28','#7a664a'))
    g.a(2,-33,14.4,rx=12,ry=0,rz=-9)


@icone('calm_lure')
def appat_tranquille(e):
    """Trois boules de miel et de graines, couchées dans une feuille pliée."""
    e.pose(30,-26,-4)
    fe=e.peint('#1f3f16','#86b04a','#4c7a2a',arete='#e6f5a8',rugo=.42,grain=.07,relief=.15,ao=8,etire=(1,3,1))
    ne=e.peint('#8aa84c','#e6f2a4',rugo=.5)
    def f(u,v):
        x=(u-.5)*104;s=(v-.5)*2;w=33*math.sin(pi*min(1,max(0,u*1.0)))**.62
        z=abs(s)**1.55*24*math.sin(pi*u)**.4+15*abs(2*u-1)**2.6+1.1*math.sin(u*60+abs(s)*5)*abs(s)
        return (x,s*w*(1-.12*abs(s)),z)
    e.grille(f,120,40,fe,ep=1.4,uv=False)
    e.fil([(f(u,.5)[0],f(u,.5)[1],f(u,.5)[2]+.8) for u in np.linspace(0,1,50)],((0,2.6),(.6,1.4),(1,.3)),ne)
    for i in range(9):
        for s in (-1,1):e.fil([(lambda p:(p[0],p[1]-0,p[2]+.6))(f(.12+.085*i+.05*t,.5+s*.47*t)) for t in np.linspace(0,1,12)],((0,.8),(1,.2)),ne,resolution=3)
    m=e.gemme('#6a2604','#d9801c','#ffd680',force=.35,facettes=0.,grain=.09,rugo=.22)
    al=random.Random(8);gr=[e.peint('#d9b46a','#fff2c8',rugo=.6),e.peint('#3a2414','#8a5a30',rugo=.5),e.peint('#4a7a3a','#b0d878',rugo=.5)]
    for k,(x,y,z,r) in enumerate(((-20,0,14,14.5),(12,3,14,15),(-3,-6,33,14))):
        e.boule(r,m,(x,y,z),bosses=.10,maille=.12,graine=k,n=40)
        for i in range(34):
            a=al.uniform(0,2*pi);b=math.acos(al.uniform(-.4,1));v=np.array([math.sin(b)*math.cos(a),math.sin(b)*math.sin(a),math.cos(b)]);o=e.boule(1.35,gr[i%3],tuple(np.array([x,y,z])+v*r*1.0),(1,.62,1.7),n=10);o.rotation_euler=(al.uniform(0,3),al.uniform(0,3),0)
    pe=e.peint('#c0c8f0','#ffffff',arete='#fff',rugo=.6,grain=.2)
    with e.groupe() as g:
        for i in range(5):
            with e.groupe() as q:e.grille(lambda u,v:(10*u,(v-.5)*2*4.6*math.sin(pi*min(1,u*.86+.05))**.7,3.4*u*u+.9*abs(v-.5)),12,8,pe,ep=.5,uv=False)
            q.a(rz=72*i)
        e.boule(2.1,e.peint('#c07a10','#ffd85a',rugo=.6),(0,0,1.2),n=16)
    g.a(31,-10,17,rx=38,ry=22)


@icone('song_lure')
def appat_chantant(e):
    """Leurre suspendu : crochet d'or, boule d'ambre, éclat d'écho et plumes ; il tinte."""
    e.pose(8,-16,0)
    q=courbe([(0,0,96),(8,0,99),(12,0,91),(6,0,84),(0,0,80),(0,0,72)],12);e.fil(q,((0,.7),(.2,1.7),(1,1.9)),e.k.or_)
    e.tourne([tuple(p) for p in courbe([(0,75),(3.4,74),(5,70),(12,67),(15.6,60),(15.2,57),(0,57)],6)],e.k.or_,n=60,lisse=True)
    m=e.gemme('#7a2600','#ee8f1c','#fff0b4',force=.7,facettes=0.,grain=.035,rugo=.05)
    e.boule(16,m,(0,0,49),n=60)
    for i in range(6):
        a=2*pi*i/6+.2;e.fil([(15.4*math.cos(a),15.4*math.sin(a),59),(17.2*math.cos(a+.25),17.2*math.sin(a+.25),50),(12.6*math.cos(a+.5),12.6*math.sin(a+.5),38),(6*math.cos(a+.6),6*math.sin(a+.6),33)],((0,1.2),(.6,.9),(1,.8)),e.k.or_,lisser=8)
    e.tourne([(0,36),(6.6,35),(7.4,32.6),(6,30),(0,29)],e.k.or_,n=44)
    c=e.gemme('#17104a','#7a70ee','#efe9ff',force=.55,facettes=1.,rugo=.08)
    tourner(e.cristal(52,11,c,n=6,epaules=(.46,.88),graine=4,biseau=.6),pos=(0,-3,-21))
    ti=e.peint('#8a5a22','#f2cf86',rugo=.5,grain=.2,relief=0)
    for s,ry,g,(a_,b_) in ((-1,-138,3,('#0f4a4a','#62d2be')),(1,138,5,('#7a2016','#f07a4a'))):
        with e.groupe() as q:plume(e,44,8.4,e.peint(a_,b_,arete='#fff',rugo=.5,grain=.2,relief=0,ao=2.5),ti,graine=g,arc=.20*s,duvet=.22,barbes=56,clair=e.peint('#b8c8cc','#ffffff',rugo=.7,grain=.2,relief=0,ao=2))
        q.a(s*7,-2,33,ry=ry)
    for s in (-1,1):                                        # Grelots.
        e.fil([(s*13,-7,56),(s*21,-8,50),(s*23,-8,43)],.7,e.k.or_,lisser=8)
        with e.groupe() as g:
            e.boule(5.4,e.k.or_,n=36);e.tourne([(5.2,-.8),(6.2,0),(5.2,.8),(4.6,0),(5.2,-.8)],e.k.or_pale,n=36)
            e.fil([(-3.6,-3.6,-1.8),(0,-5.3,-2.2),(3.6,-3.6,-1.8)],.75,e.peint('#0a0504','#2a1408',rugo=.9),lisser=6)
        g.a(s*23,-8,37)
    on=e.feu('#f0ebff','#b0a4ff','#6a5cf0',force=1.,doux=.95)
    for r,w in ((25,1.0),(33,1.2),(41,.9)):
        for a0,a1 in ((-.62,.42),(pi-.42,pi+.62)):e.fil([(r*math.cos(a),-3,14+r*.92*math.sin(a)) for a in np.linspace(a0,a1,40)],((0,.05),(.5,w),(1,.05)),on)
    e.halo('#a08cff',8,.28)


@icone('quay_stew')
def ragout_quai(e):
    """Marmite de fonte à trois pieds, ragoût de poisson, louche de bois."""
    e.pose(30,-24,0)
    fo=e.peint('#0b0d10','#4c545c','#22282e',arete='#b9c6cc',metal=.55,rugo=.48,grain=.12,relief=.3,ao=7,degrade=.45)
    p=[tuple(q) for q in courbe([(0,2),(18,3),(33,13),(38,28),(35,42),(32,46)],8)]
    e.tourne(p+[(35.6,47.4),(36.4,50),(33.6,51),(31,49),(31,44),(34,30),(0,12)],fo,n=84,lisse=.8)
    for a in (.6,2.7,4.7):e.fil([(26*math.cos(a),26*math.sin(a),8),(31*math.cos(a),31*math.sin(a),-1),(32*math.cos(a),32*math.sin(a),-8)],((0,5),(.6,3.),(1,3.8)),fo,lisser=6)
    for z in (30,):e.tourne([(37.6,z-1.4),(39.4,z),(37.4,z+1.4),(36,z),(37.6,z-1.4)],fo,n=84)
    for s in (-1,1):e.tourne([(3.4,-2),(5.4,0),(3.4,2),(1.8,0),(3.4,-2)],fo,n=30).location=(s*36,0,47);
    e.fil(courbe([(-36.5,0,47),(-40,2,58),(-30,6,76),(0,8,88),(30,6,76),(40,2,58),(36.5,0,47)],14),1.9,fo)
    e.fil([(-9,8.2,86.6),(0,8.4,88.2),(9,8.2,86.6)],((0,2.),(.5,3.4),(1,2.)),bois(e),lisser=8)
    so=e.gemme('#5a1a04','#c8621c','#ffc070',force=.30,facettes=0.,grain=.08,rugo=.1)
    e.grille(lambda u,v:(32*v*math.cos(2*pi*u),32*v*math.sin(2*pi*u),46+.7*math.sin(u*13+v*11)),64,20,so,ferme_u=True,uv=False)
    ca=e.peint('#b8420c','#ffa23a',arete='#ffe0a0',rugo=.45,grain=.2);po=e.peint('#c8a25a','#fff0b8',arete='#fff',rugo=.7,grain=.2,ssr=.1);v=e.peint('#2f5a1c','#a8d060',rugo=.5,grain=.3)
    for x,y,s,rx,ry in ((-14,-16,7,25,10),(9,-23,6.4,-15,20),(21,-10,6,30,-15),(-23,-2,6,10,-20)):tourner(e.tourne([(0,-2),(s*.9,-2),(s,0),(s*.9,2),(0,2)],ca,n=26),rx,ry,0,(x,y,48))
    for x,y,s,g in ((-2,-14,12,2),(16,3,11,5),(-16,10,12,8),(-25,-13,8,3)):tourner(e.roche((s,s*.9,s*.8),po,graine=g,coupes=7,biseau=1.4),12,20,40,(x,y,48))
    ec=e.peint('#2c4a58','#cfe0e2','#7a9aa4',arete='#fff',metal=.3,rugo=.28,grain=.2,relief=.2)
    with e.groupe() as g:                                   # Queue de poisson dressée.
        e.fil([(0,0,0),(0,0,12),(1,0,22)],((0,6.4),(.6,3.6),(1,2.2)),ec,aplati=(1,.55,1),lisser=8)
        for s in (-1,1):e.grille(lambda u,v,s=s:(1+s*(3+15*u)*(.25+.75*v)*.72,1.*math.sin(v*14),20+17*u*(1-.22*v)-3*v),14,14,ec,ep=1.1,uv=False)
    g.a(2,2,46,ry=14,rz=-8)
    for x,y,r in ((7,-10,30),(-9,-24,100),(24,-18,200)):
        with e.groupe() as g:e.feuille(10,6,v,nerf=v)
        g.a(x,y,48.4,rz=r)
    b=bois(e,'#b8824a','#54301a')
    e.fil([(-20,4,48),(-33,8,66),(-44,12,84)],((0,3.),(.5,2.4),(.92,3.2),(1,2.)),b,lisser=10)


@icone('keel_pie')
def tourte_quille(e):
    """Tourte crantée, une part en moins, un poisson-quille en pâte sur le dessus."""
    e.pose(40,-38,0)
    c=e.peint('#7a3a10','#eab25c','#c47e2c',arete='#fff0bc',rugo=.5,grain=.09,relief=.2,ao=5,ssr=.06,creux=(.38,.17,.06))
    fa=e.peint('#4a1c08','#c8692a','#8a3c14',rugo=.6,grain=.22,relief=.7,ao=3)
    A0,A1=-.62,2*pi-1.60
    prof=[(30,0),(34,2),(39,13),(41.6,15),(43.6,18.4),(41.4,21),(37.4,20.4),(34,22),(20,26.4),(0,28)]
    p=courbe(prof,5);nb=22
    def f(u,v):
        a=A0+(A1-A0)*u;i=v*(len(p)-1);k=min(int(i),len(p)-2);r,z=p[k]+(p[k+1]-p[k])*(i-k)
        d=math.exp(-((r-42)/3.4)**2)*max(0,1-abs(z-18)/6);r+=1.7*d*math.sin(a*nb);z+=1.5*d*math.cos(a*nb)
        if z>21:z+=.5*math.sin(a*7+r*.3)
        return (r*math.cos(a),r*math.sin(a),z)
    e.grille(f,330,50,c,uv=False)
    for a in (A0,A1):                                       # Tranches : pâte et garniture.
        s=[(r*math.cos(a),r*math.sin(a),z) for r,z in p]+[(0,0,0)];e.maille(s,[tuple(range(len(s)))],c,False)
        q=[(r*math.cos(a)*.955,r*math.sin(a)*.955,2.6+(z-2.6)*.90) for r,z in p if r<36.5];q=[(q[0][0],q[0][1],2.6)]+q[1:]+[(0,0,2.6)]
        n=np.array([math.sin(a),-math.cos(a),0])*(.5 if a==A0 else -.5);e.maille([tuple(np.array(x)+n) for x in q],[tuple(range(len(q)))],fa,False)
    al=random.Random(3);mo=[e.peint('#b84a14','#ffae4a',rugo=.5,grain=.3),e.peint('#4a7a2a','#b4e070',rugo=.5,grain=.3),e.peint('#e0c08a','#fff6dc',rugo=.6,grain=.3),e.peint('#5a240c','#c07038',rugo=.5,grain=.3)]
    for i in range(46):
        a=al.choice([A0,A1]);r=al.uniform(4,34);z=al.uniform(4,20);e.boule(al.uniform(1.5,3.2),mo[i%4],(r*math.cos(a),r*math.sin(a),z),bosses=.3,maille=.5,graine=i,n=12)
    for i in range(9):r=al.uniform(4,26);a=al.uniform(A1+.15,A0+2*pi-.2);e.boule(al.uniform(1.4,2.8),mo[i%4],(r*math.cos(a),r*math.sin(a),1.6),bosses=.3,maille=.5,graine=i,n=12)
    p2=e.peint('#9a5218','#f8cf82','#dc9a42',arete='#fff6d0',rugo=.42,grain=.12,relief=.12,ao=3,creux=(.38,.17,.06),vernis=.25)
    with e.groupe() as g:
        L=[(-24,2)]+[(-24+48*t,10.2*math.sin(pi*min(1,t*1.02))**.7+1.2) for t in np.linspace(.04,.86,16)]+[(26,7.4),(24.6,0)]
        q=[(x,y) for x,y in L]+[(x,-y) for x,y in L[::-1]];e.dalle(q,3.,1.1,p2)
        e.fil([(-20,0,1.8),(20,0,1.8)],((0,.6),(.5,1.5),(1,1.)),c)
        for i in range(6):
            x=-10+i*5;h=8.6*math.sin(pi*min(1,(x+24)/48))**.7
            for s in (-1,1):e.fil([(x,0,1.8),(x+2.4,s*h*.55,1.8),(x+3.,s*h*.9,1.5)],((0,1.1),(1,.35)),c,lisser=6)
        e.boule(1.5,fa,(-17.4,2.6,1.6),n=14)
    g.a(-9,7,27.6,rx=-5,ry=-2,rz=16)
    for a in (2.75,3.6,1.7):e.fil([(17*math.cos(a),17*math.sin(a),26.4),(27*math.cos(a+.08),27*math.sin(a+.08),24.4)],((0,.2),(.5,1.9),(1,.2)),fa,aplati=None,lisser=6)
    pl=e.peint('#1d3a5a','#7aa0c4','#d8e4ea',arete='#fff',rugo=.2,grain=.1,vernis=.8)
    e.tourne([tuple(q) for q in courbe([(0,-3.4),(24,-3.4),(38,-1.6),(49,2.4),(50.4,3.8),(47,3.6),(36,.2),(0,-.6)],4)],e.peint('#8a98a6','#f4f6f4','#d8e0e4',arete='#ffffff',rugo=.2,grain=.05,relief=.03,vernis=.8),n=90)
    e.tourne([(47.2,2.6),(49,3.9),(50.9,3.9),(49.6,2.2)],e.peint('#16305e','#3f66ae',rugo=.2,vernis=.8),n=90)


@icone('storm_tea')
def the_orage(e):
    """Théière d'encre bleue ; la vapeur monte en nuée et l'éclair y reste pris."""
    e.pose(20,-6,0)
    t=e.peint('#0e1c3a','#4a74b0','#1f3f74',arete='#cfe6ff',rugo=.2,grain=.045,relief=.04,ao=7,vernis=.9)
    e.tourne([tuple(q) for q in courbe([(0,0),(17,0),(27,6),(32,18),(29,31),(19,39),(13,41)],8)],t,n=84,lisse=True)
    e.tourne([(16,-3),(18.6,-3),(18,1.4),(16,1.4)],e.k.or_,n=60)
    e.tourne([tuple(q) for q in courbe([(14.6,41.4),(15,43),(12,46),(5,49),(0,50)],6)],t,n=60,lisse=True)
    e.tourne([(12.8,40),(16,40.4),(16.6,42),(14.6,43.2)],e.k.or_,n=60);e.k.gemme(0,0,4.,e.k.jade).location=(0,0,53.6);e.tourne([(2.4,49),(3.8,50),(2.4,51)],e.k.or_,n=30)
    e.fil([(-27,0,14),(-38,0,17),(-43,0,29),(-50,0,36)],((0,7.),(.45,4.2),(.9,2.9),(1,3.4)),t,lisser=12)
    e.fil([(-48.4,0,34.6),(-50.6,0,37.)],((0,3.6),(1,3.8)),e.k.or_)
    e.fil([(22,0,35),(27,0,49),(16,0,63),(0,0,68),(-16,0,63),(-25,0,48),(-20,0,36)],((0,2.4),(.5,1.7),(1,2.4)),e.k.bronze,lisser=12)
    e.fil([(11,0,66.8),(0,0,68.4),(-11,0,66.8)],((0,1.8),(.5,3.),(1,1.8)),bois(e,'#c08a50','#5a3318'),lisser=8)
    for k in range(3):                                      # Nuée gravée d'or.
        x0=-13+k*12;z0=17+3*(k%2);q=courbe([(x0-9,0,z0-4),(x0-2,0,z0-6),(x0+5,0,z0-2),(x0+4,0,z0+5),(x0-2,0,z0+5),(x0-2,0,z0),(x0+1,0,z0+1)],8)
        L=[]
        for x,_,z in q:
            r=np.interp(z,[0,6,18,31,39],[17,27,32,29,19])+.3;L.append((x,-math.sqrt(max(1,r*r-x*x)),z))
        e.fil(L,((0,.2),(.4,1.),(1,.4)),e.k.or_pale,resolution=3)
    nu=e.feu('#c8d8f0','#7c90b8','#4a5c88',force=.60,opacite=.92,doux=.55)
    for x,y,z,r in ((-55,0,48,6),(-51,2,57,9),(-60,1,58,7.5),(-43,1,64,10),(-55,1,67,10),(-34,2,70,8),(-64,2,67,6),(-46,2,74,8)):e.boule(r,nu,(x,y,z),bosses=.10,maille=.2,graine=int(z),n=30)
    ec=e.feu('#fffbe0','#ffe27a','#ffb52a',force=1.7,doux=.95)
    def eclair(P,w):
        q=[np.array(p,float) for p in P];return e.fil([tuple(p) for a,b in zip(q,q[1:]) for p in (a,a+(b-a)*.98)]+[P[-1]],((0,w),(.7,w*.8),(1,.1)),ec,resolution=2)
    eclair([(-45,-11,72),(-52,-12,62),(-46,-12,60),(-55,-12,46)],1.7);eclair([(-36,-9,71),(-39,-10,63),(-35,-10,61),(-40,-10,52)],1.2)
    ta=e.peint('#d8d2c0','#ffffff',arete='#fff',rugo=.2,grain=.1,vernis=.8)
    with e.groupe() as g:
        bol(e,12.5,12,t,e.k.or_,ep=1.5);th=e.gemme('#0a3a4a','#3aa0c0','#e0ffff',force=.7,facettes=0.,grain=.1,rugo=.05)
        e.grille(lambda u,v:(11.2*v*math.cos(2*pi*u),11.2*v*math.sin(2*pi*u),9.6),40,6,th,ferme_u=True,uv=False)
    g.a(26,-30,-2)
    e.halo('#6fa0ff',7,.20)


@icone('vigil_feast')
def banquet_veille(e):
    """Plateau de fête : volaille rôtie, cierges, gobelet d'or, raisins et pain."""
    e.pose(27,-20,0)
    e.tourne([tuple(q) for q in courbe([(0,-4),(30,-4),(44,-2),(54,3),(56,5),(52,5),(43,1),(0,0)],5)],e.k.or_,n=96,forme=lambda a,h:1+.012*math.cos(16*a),lisse=True)
    v=e.peint('#1f4a1c','#8fc250',arete='#e6ffa8',rugo=.5,grain=.2);al=random.Random(2)
    for i in range(20):
        a=2*pi*i/20;L=al.uniform(17,23)
        with e.groupe() as g:e.feuille(L,10,v,nerf=v,dent=.10)
        g.a(29*math.cos(a),27*math.sin(a),2,rz=math.degrees(a)+al.uniform(-15,15),ry=-8)
    r=e.peint('#5a2008','#e8953a','#b85a18',arete='#ffe6a0',rugo=.28,grain=.08,relief=.16,ao=8,vernis=.6,ssr=.05,creux=(.30,.11,.04))
    from mathutils import noise,Vector
    def corps(u,w):
        a=2*pi*u;b=pi*w;x=-math.cos(b)*29;R=21*math.sin(b)**.72*(1.10-.24*(x/29));y=R*math.cos(a);z=R*.88*math.sin(a)
        z+=2.4*math.exp(-(y/2.6)**2)*(z>0)*-.5+.6*noise.noise(Vector((x*.2,y*.2,z*.2)));return (x,y,z+20)
    e.grille(corps,80,50,r,ferme_u=True,uv=False)
    os_=e.peint('#cdb48a','#fff8e4',arete='#fff',rugo=.5,grain=.2)
    for s in (-1,1):
        e.fil([(-2,s*17,20),(14,s*22,21),(27,s*19,28)],((0,10.),(.45,9.),(1,3.4)),r,lisser=10)
        e.fil([(26,s*19,27.6),(35,s*17.6,33)],((0,2.4),(1,2.)),os_);
        for d in (-1.5,1.5):e.boule(2.7,os_,(36.6,s*17.4+d,34.4),n=16)
        e.fil([(-14,s*18,24),(-5,s*24,17),(-19,s*22,14)],((0,5.6),(.5,4.8),(1,2.2)),r,lisser=8)
    pa=e.peint('#8a1f1a','#ff7a5a',arete='#ffd0c0',rugo=.3,grain=.1,vernis=.7);ra=e.gemme('#1c0a34','#6a3a9a','#e0c0ff',force=.18,facettes=0.,grain=.2,rugo=.15)
    for i in range(20):
        a=al.uniform(0,6.3);q=al.uniform(0,7.5);e.boule(3.5,ra,(-37+q*math.cos(a),-22+q*.8*math.sin(a),5+2.6*(7.5-q)*.55+al.uniform(0,1.5)),n=20)
    for x,y,z,R in ((-19,-33,7,6.8),(-6,-37,6.6,6.4)):
        e.tourne([tuple(q) for q in courbe([(0,-5.4),(3,-6),(6.6,-1),(6,4),(2.6,5.6),(0,4.2)],6)],pa,n=36,lisse=True).location=(x,y,z);e.fil([(x,y,z+4),(x+1,y,z+8.5)],.6,bois(e))
    ci=e.peint('#d8b880','#fff6dc',arete='#fff',rugo=.5,grain=.1,relief=.05,ssr=.35,degrade=.15)
    fl=e.feu('#fff6c8','#ffc850','#ff7a1a',force=1.8,doux=.55);fb=e.feu('#ffd080','#ff9a30','#ff6010',force=.7,opacite=.45,doux=.0)
    for x,y,h,R in ((-22,27,48,4.8),(2,32,60,5.2),(26,25,42,4.6)):
        e.tourne([(R*1.7,3),(R*1.9,5),(R*1.1,7),(R*1.1,10),(0,10)],e.k.or_,n=36);o=list(e.bpy.data.objects)[-1];o.location=(x,y,0)
        e.tourne([(0,8),(R,8),(R,h-2),(R*.8,h),(0,h-1.4)],ci,n=30).location=(x,y,0)
        for k in range(4):a=k*1.7+x;e.fil([(x+R*math.cos(a),y+R*math.sin(a),h-1),(x+R*1.06*math.cos(a),y+R*1.06*math.sin(a),h-6-3*k)],((0,1.),(1,1.7)),ci)
        e.flamme(17,3.6,fl,graine=int(x)+30).location=(x,y,h);e.flamme(23,5.6,fb,graine=int(x)+30).location=(x,y+2,h-2)
    with e.groupe() as g:                                   # Gobelet.
        e.tourne([tuple(q) for q in courbe([(0,0),(9,0),(9.6,1.6),(3,4),(2.6,11),(4.4,13),(10,17),(12,25),(12.4,32),(11,32),(10.6,25),(0,18)],5)],e.k.or_,n=56,lisse=.8)
        e.grille(lambda u,v:(11*v*math.cos(2*pi*u),11*v*math.sin(2*pi*u),29),40,4,e.gemme('#30040c','#a01830','#ff8a8a',force=.3,facettes=0.,rugo=.05),ferme_u=True,uv=False)
        for i in range(6):a=i*pi/3;e.k.gemme(0,0,1.9,e.k.jade).location=(12.2*math.cos(a),12.2*math.sin(a),24)
    g.a(33,-25,3)
    e.halo('#ffb050',8,.24)


# ================================================================ Recettes : quêtes et nourriture d'étable
def papier(e,t,f,nu=90,nv=110,bord=None,ep=.5,rugo=.85,lueur=False,uvf=None,**k):
    """Feuille peinte : `f(u, v)` donne la courbure, `bord(u, v)` les déchirures."""
    c,m,l,h=t.couches()
    return e.grille(f,nu,nv,e.imprime(c,m,l if lueur else None,h,rugo=rugo,relief=.25,velours=.1,force=1.2,**k),ep=ep,garde=bord,uvf=uvf)


def vieillir(t,force=.5,tache=()):
    g=bruit2(t.n,.22,9);g2=bruit2(t.n,.05,4)
    def f(a,x,y):
        d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y));k=np.clip(1-d*9-.35*g,0,1)**1.3*force
        a=a*(1-k[...,None]*np.array([.45,.62,.80]));a=a*(1-.10*np.clip(g2-.55,0,1)[...,None]*2)
        for cx,cy,r,p in tache:
            q=np.hypot(x-cx,y-cy)+.03*g;a=a*(1-p*np.exp(-((q-r)/.012)**2)[...,None]*np.array([.4,.6,.8]))*(1-.35*p*(q<r)[...,None]*np.array([.3,.45,.6]))
        return a
    t.tacher(f)


@icone('quay_map')
def plan_quai(e):
    """Parchemin déroulé : la rade, les jetées, les trappes de Soren et la rose des vents."""
    e.pose(20,14,-9)
    t=Toile('#e6cb94',n=1024,grain=.14,graine=7,echelle=.35)
    en,ro,bl='#4a2a12','#a8301f','#5f8f8c'
    mer=courbe([(.0,.36),(.14,.40),(.24,.30),(.36,.33),(.46,.24),(.60,.29),(.72,.20),(.86,.25),(1.,.16)],8)
    t.forme([tuple(p) for p in mer]+[(1,0),(0,0)],bl)
    for k in range(4):t.trait([(x,y-.030*(k+1)) for x,y in mer],.0035,'#3f6f70')
    t.trait(mer,.011,en)
    for x0,y0,x1,y1 in ((.30,.33,.24,.11),(.53,.28,.56,.07),(.80,.23,.86,.05)):t.trait([(x0,y0),(x1,y1)],.026,en);t.trait([(x0,y0),(x1,y1)],.013,'#c79a58')
    al=random.Random(5)
    for i in range(6):                                      # Toits du port.
        for j in range(2):
            x,y=.12+.15*i+al.uniform(-.015,.015),.47+.105*j+al.uniform(-.012,.012)
            if (i,j) in((2,1),(3,1),(4,1),(5,1),(3,0),(4,0)):continue
            t.forme([(x-.05,y),(x+.05,y),(x+.036,y+.034),(x-.036,y+.034)],'#9c5a34');t.trait([(x-.05,y),(x+.05,y),(x+.036,y+.034),(x-.036,y+.034),(x-.05,y)],.006,en)
            t.trait([(x-.036,y),(x-.036,y-.03),(x+.036,y-.03),(x+.036,y)],.005,en)
    q=courbe([(.17,.80),(.28,.72),(.34,.62),(.36,.52),(.44,.43),(.56,.40),(.66,.37),(.74,.30)],10)
    for i in range(0,len(q)-3,6):t.trait(q[i:i+4],.012,ro)
    for x,y in ((.74,.30),(.17,.80),(.90,.42)):
        for s in (-1,1):t.trait([(x-.032,y-.032*s),(x+.032,y+.032*s)],.016,ro)
    rose(t,.62,.70,.235,en,sombre='#a8743a');t.rond(.62,.70,.030,ro)
    for w,d in ((.010,.035),(.004,.052)):t.trait([(d,d),(1-d,d),(1-d,1-d),(d,1-d)],w,en,ferme=True)
    vieillir(t,.62,((.20,.18,.075,.5),))
    from mathutils import noise,Vector
    H,W=136,72
    def f(u,v):
        s=(v-.5)*H;z=s;y=0.
        for sg in (1,-1):                                   # Rouleaux du haut et du bas.
            d=sg*s-38
            if d>0:a=d/5.4;R=5.6-.22*a;y=-(R*(1-math.cos(a)));z=sg*(38+R*math.sin(a))
        x=(u-.5)*W
        return (x*(1+.02*math.sin(v*9)),y-2.6*math.cos(u*pi*2.)*(1-abs(2*v-1))+1.2*noise.noise(Vector((u*4,v*5,1))),z)
    def bord(u,v):
        d=.010+.014*max(0,noise.noise(Vector((v*17,1 if u<.5 else 5,2))))*2
        if abs(v-.62)<.016 and u>.94-.0:return False
        if abs(v-.34)<.012 and u<.05:return False
        return d<u<1-d
    papier(e,t,f,170,300,bord,ep=.7,uvf=lambda u,v:(u,max(.004,min(.996,((v-.5)*H+41)/82))))
    ru=e.peint('#5e0f16','#d8483f','#a02420',arete='#ffb0a0',rugo=.5,grain=.3,velours=.5,ao=3)
    toron(e,[(30+0*a,-5.6-7.6*math.cos(a),42+7.6*math.sin(a)) for a in np.linspace(0,2*pi,40)],1.6,ru)
    toron(e,courbe([(30,-13,40),(34,-14,30),(33,-13,20)],10),1.5,ru);toron(e,courbe([(30,-13,40),(28,-15,33),(27,-14,28)],10),1.5,ru)
    for x,z in ((33,20),(27,28)):
        e.boule(2.4,e.k.or_,(x,-12.5,z-1),n=20);e.fils([[(x+al.uniform(-.8,.8),-12.5,z-2),(x+al.uniform(-2.4,2.4),-13+al.uniform(-1.6,1.6),z-10+al.uniform(-1,1))] for _ in range(26)],((0,.6),(1,.3)),ru,resolution=2)


@icone('tide_drawing')
def dessin_mirel(e):
    """Dessin d'enfant encore mouillé : sept bêtes en ronde, une huitième couchée, la ville sous l'eau."""
    e.pose(34,-14,8)
    t=Toile('#f1ead8',n=1024,grain=.06,graine=3)
    al=random.Random(9)
    def craie(q,w,c,jeu=.004):                             # Trait de craie grasse, repassé trois fois.
        for _ in range(3):t.trait([(x+al.uniform(-jeu,jeu),y+al.uniform(-jeu,jeu)) for x,y in q],w*al.uniform(.5,.9),c)
    for k in range(4):craie(courbe([(.02+i*.12,.47-.045*k+.018*(-1)**i) for i in range(9)],6),.013,('#2f6fae','#3f8fc0','#2a5a94','#4aa0b8')[k])
    for x,w,h in ((.22,.10,.13),(.42,.13,.20),(.64,.11,.15),(.82,.08,.10)):   # Coupoles sous la mer.
        craie([(x-w/2,.05),(x-w/2,.05+h*.5),(x+w/2,.05+h*.5),(x+w/2,.05),(x-w/2,.05)],.011,'#3a3230')
        craie([(x+w/2*math.cos(a),.05+h*.5+w*.55*math.sin(a)) for a in np.linspace(0,pi,14)],.012,'#c04030')
        for s in (-1,1):t.rond(x+s*w*.2,.05+h*.27,.013,'#f0b830');craie([(x+s*w*.2,.05+h*.18),(x+s*w*.2,.05+h*.10)],.006,'#3a3230')
    for i in range(7):                                      # La ronde.
        a=pi/2+2*pi*i/7;x,y=.5+.36*math.cos(a),.725+.185*math.sin(a);c=('#5a8f3a','#8a5a30','#3f7fa8','#c06a28','#7a4a8f','#4a9080','#a83a3a')[i]
        q=[(x+.062*math.cos(b),y+.036*math.sin(b)) for b in np.linspace(0,2*pi,18)];t.forme(q,c);craie(q,.009,'#33291f')
        for d in (-.036,-.012,.014,.036):craie([(x+d,y-.026),(x+d*1.1,y-.062)],.009,'#33291f')
        s=1 if math.sin(a)>0 else -1;craie(courbe([(x+s*.05,y+.012),(x+s*.085,y+.045),(x+s*.10,y+.030)],5),.013,c);t.rond(x+s*.092,y+.036,.005,'#101010')
    q=[(.5+.085*math.cos(b),.725+.032*math.sin(b)) for b in np.linspace(0,2*pi,20)];t.forme(q,'#2c3a5a');craie(q,.010,'#101828')
    craie(courbe([(.575,.73),(.62,.715),(.635,.70)],5),.016,'#2c3a5a')
    craie(ligne(.5,.69,.42,.26),.006,'#1a1a1a')
    g=bruit2(t.n,.3,11)
    def eau(a,x,y):
        d=np.clip((1-(x*.9+(1-y)*0)-y*.0),0,1);q=np.hypot(x-1.02,y-.02)+.10*g;m=np.clip((.50-q)*14,0,1);b=np.exp(-((q-.50)/.012)**2)
        a=a*(1-m[...,None]*np.array([.30,.17,.10]));return a*(1-b[...,None]*np.array([.30,.34,.36]))
    t.tacher(eau);vieillir(t,.30)
    from mathutils import noise,Vector
    def f(u,v):
        x,y=(u-.5)*88,(v-.5)*88;z=2.2*noise.fractal(Vector((u*3.2,v*3.2,2)),1,2,3)*1.4
        z+=1.8*max(0,1-abs(u-.5+.01*math.sin(v*20))/.05)*-1+1.5*max(0,1-abs(v-.52)/.05)
        z+=17*max(0,(u+v)-1.55)**1.4*2+15*max(0,(1-u)+(1-v)-1.68)**1.3*2+3*(u-.5)**2*8
        return (x,y,z)
    papier(e,t,f,150,150,lambda u,v:.006+.007*noise.noise(Vector((v*30,1,1)))<u<.994+.006*noise.noise(Vector((v*30,7,1))) and .006<v<.994+.006*noise.noise(Vector((u*30,3,1))),ep=.6)
    for i,(c,x,y,r,L) in enumerate((('#c8402e',24,-42,24,25),('#2f74b8',40,-27,62,20))):   # Craies grasses.
        m=e.peint(meler(c,'#000000',.55),c,arete='#ffffff',rugo=.55,grain=.2,relief=.2);pa=e.peint('#8a7a5a','#f4ecd4',rugo=.8,grain=.3)
        with e.groupe() as q:
            e.tourne([(0,0),(3.6,0),(3.6,L),(1.4,L+5),(.6,L+5.4),(0,L+5.4)],m,n=28,lisse=.6);e.tourne([(3.8,2),(4.05,2.4),(4.05,L-6),(3.8,L-5.6)],pa,n=28)
        q.a(x,y,8+i*1.,rx=90,rz=r)
    ea=e.gemme('#2f86a8','#8fd4ea','#ffffff',force=.4,facettes=0.,rugo=.04)
    for x,y,r in ((33,-10,2.8),(20,-18,1.9),(38,4,1.7),(10,-34,2.2)):e.boule(r,ea,(x,y,3.4),(1,1,.5),n=20)


@icone('anchor_rubbing')
def releve_ancre(e):
    """Frottis au fusain : l'Ancre d'Oréa ressort en clair, le bâton est encore là."""
    e.pose(14,-20,7)
    t=Toile('#26262b',n=1024,grain=.30,graine=12,echelle=.12)
    al=random.Random(3)
    for i in range(420):                                    # Hachures obliques du fusain.
        x,y=al.random(),al.random();l=al.uniform(.05,.16);t.trait([(x,y),(x+l*.8,y+l)],al.uniform(.002,.007),al.choice(['#38383f','#17171b','#494951','#101013']))
    cl,ci='#e9e2cf','#b9b09a'
    def fer(q,w,ferme=False):t.trait(q,w,cl,haut=.75,ferme=ferme);t.trait(q,w*.42,ci,haut=.62,ferme=ferme)
    t.anneau(.5,.865,.062,.030,cl,haut=.75)
    fer([(.5,.80),(.5,.17)],.070);fer([(.31,.715),(.69,.715)],.052)
    for s in (-1,1):
        t.rond(.5+s*.20,.715,.036,cl,haut=.75)
        fer(courbe([(.5,.150),(.5+s*.16,.185),(.5+s*.285,.29),(.5+s*.325,.42)],10),.066)
        a=np.array([.5+s*.33,.50]);t.forme([(a[0]+s*.012,a[1]+.055),(a[0]+s*.075,a[1]-.105),(a[0]+s*.004,a[1]-.055),(a[0]-s*.095,a[1]-.075)],cl,haut=.75)
    t.forme([(.5,.055),(.56,.155),(.44,.155)],cl,haut=.75)
    for i in range(9):                                      # Maillons gravés : la chaîne et ses crans.
        a=i/8;x=.5+.23*math.sin(a*9.2)*(1-.35*a);y=.90-.72*a
        if i%2==0 and abs(x-.5)>.05:t.anneau(x,y,.026,.010,cl,ry=.036,haut=.6)
    for i in range(1,7):y=.20+.085*i;t.trait([(.475,y),(.525,y)],.010,'#26262b')
    for i in range(130):
        x,y=al.random(),al.random();l=al.uniform(.03,.09);t.trait([(x,y),(x+l*.8,y+l)],al.uniform(.0015,.004),al.choice(['#2b2b31','#1d1d22']))
    def usure(a,x,y):
        d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y));k=np.clip((.075+.05*bruit2(t.n,.12,6)-d)*30,0,1)[...,None]
        return a*(1-k)+np.array([.86,.79,.63])*k*(.85+.2*bruit2(t.n,.05,8)[...,None])
    t.tacher(usure)
    from mathutils import noise,Vector
    W,H=66,92
    def f(u,v):
        s=(v-.5)*H;z=s;y=0.
        d=-s-35
        if d>0:a=min(d/5.4,4.);y=-(5.4*(1-math.cos(a)));z=-(35+5.4*math.sin(a))
        c=max(0,(u+v)-1.72);y-=26*c**1.3*3.
        return ((u-.5)*W,y-3.4*math.cos((u-.5)*pi)+1.6*noise.noise(Vector((u*4,v*5,3))),z)
    papier(e,t,f,150,200,lambda u,v:.012+.022*abs(noise.noise(Vector((v*14,1,1))))<u<.988-.022*abs(noise.noise(Vector((v*14,7,1)))) and v<.985-.03*abs(noise.noise(Vector((u*13,3,1)))),ep=.7)
    fu=e.peint('#08080a','#4a4a52','#1c1c20',arete='#a8a8b4',rugo=.75,grain=.3,relief=.5,ao=3)
    with e.groupe() as g:o=e.roche((9,9,46),fu,graine=4,coupes=12,biseau=1.,serre=.86);pa=e.peint('#6b4a2c','#e0b880',rugo=.8,grain=.3);e.tourne([(5.4,-14),(5.8,-13.4),(5.8,8),(5.4,8.6)],pa,n=30)
    g.a(20,-17,-26,ry=52,rx=8)
    for i in range(12):o=e.roche((2.4,2.,1.8),fu,graine=i,coupes=5,biseau=.2);tourner(o,i*30,i*50,0,(-6+i*4.2+al.uniform(-2,2),-15,-45+al.uniform(-2,3)))


@icone('memory_lantern')
def lanterne_souvenirs(e):
    """Lune de verre dans un croissant d'or : un fil de mémoire tourne autour de la flamme."""
    e.pose(12,-18,0)
    o=e.k.or_
    with e.groupe() as g:                                   # Croissant porteur.
        q=[(39*math.cos(a),0,39*math.sin(a)) for a in np.linspace(math.radians(-218),math.radians(62),110)]
        e.fil(q,((0,.6),(.18,2.6),(.55,4.6),(.82,3.),(1,.5)),o)
        q=[(44.6*math.cos(a),0,44.6*math.sin(a)) for a in np.linspace(math.radians(-196),math.radians(20),90)];e.fil(q,((0,.2),(.5,1.5),(1,.2)),e.k.or_pale)
        x,y=39*math.cos(math.radians(62)),39*math.sin(math.radians(62));e.fil(courbe([(x,0,y),(x-6,0,y+7),(x-13,0,y+6),(x-14,0,y),(x-10,0,y-1)],10),((0,2.),(1,.6)),o)
        for a in range(-190,20,30):e.boule(1.9,e.k.jade if (a//30)%2 else o,(41.8*math.cos(math.radians(a)),-2.2,41.8*math.sin(math.radians(a))),n=18)
    g.a(0,0,0)
    v=e.verre('#cfe0ff',.10,.70);e.boule(27.5,v,n=64)
    for i in range(4):                                      # Nervures du globe et calottes.
        a=pi*i/4+.35;e.fil([(28.2*math.cos(a)*math.cos(b),28.2*math.sin(a)*math.cos(b),28.2*math.sin(b)) for b in np.linspace(0,2*pi,90)],.85,o)
    for s in (1,-1):
        with e.groupe() as g:e.tourne([tuple(p) for p in courbe([(17,22.4),(16,24.6),(10,28),(8,31),(4,33),(3,37),(0,38)],5)],o,n=56,forme=lambda a,h:1+.03*math.cos(12*a),lisse=True)
        g.a(rx=0 if s>0 else 180)
    na=nacre(e)
    for i in range(8):                                      # Pétales de nacre au pied.
        with e.groupe() as g:e.grille(lambda u,w:((w-.5)*2*6.4*math.sin(pi*min(1,u*.84+.14))**.8,-(17+7*math.sin(u*2.1)),-22+17*u),14,8,na,ep=1.,uv=False)
        g.a(rz=45*i+10)
    e.fil([(0,0,37),(0,0,44)],1.2,o);e.fil(boucle(0,0,47.4,4.4,30,'xz'),1.3,o)
    f=e.flamme(33,8.6,e.feu('#b8d0ff','#6a94ff','#3a50e0',force=1.2,opacite=.9,doux=.35),graine=5,penche=.08);f.location=(0,0,-15)
    f=e.flamme(22,5.,e.feu('#ffffff','#e6eeff','#a8c0ff',force=1.9,doux=.55),graine=5,penche=.08);f.location=(0,-3,-13)
    e.tourne([(0,-22),(7,-22),(8,-17),(5,-14),(0,-14)],o,n=36)
    fl=e.feu('#ffffff','#dfe6ff','#a0b4ff',force=1.15,doux=.95)
    e.fil([((10+11*math.sin(pi*t))*math.cos(5.4*pi*t),(10+11*math.sin(pi*t))*math.sin(5.4*pi*t),-17+36*t) for t in np.linspace(0,1,150)],((0,.1),(.3,.8),(.8,.7),(1,.1)),fl)
    e.k.gemme(0,0,3.4,e.k.jade).location=(0,0,-42)
    so=e.peint('#1c2f7a','#8fa8ff','#4a63c4',rugo=.5,grain=.4,relief=.1,velours=.7,ao=3);al=random.Random(4)
    e.tourne([(0,-45),(2.6,-45),(3.4,-48),(2.8,-50),(0,-50)],o,n=30)
    e.fils([[(1.6*math.cos(a),1.6*math.sin(a),-49),(3.4*math.cos(a),3.4*math.sin(a),-56),(r*math.cos(a),r*math.sin(a),-72+al.uniform(-1.4,1.4))] for a,r in ((al.uniform(0,6.3),al.uniform(1,5)) for _ in range(70))],((0,.55),(1,.42)),so,resolution=2,lisser=5)
    e.halo('#86a4ff',10,.38)


# ---------------------------------------------------------------- Nourriture d'étable
@icone('amber_mash')
def patee_ambre(e):
    """Auge taillée dans une bûche, pâtée dorée et pelle de bois."""
    e.pose(33,-32,0)
    b=bois(e,'#a87444','#4a2814',(2.6,.35,.35));bo=bois(e,'#e0b078','#8a5a30',(.5,.5,.5))
    from mathutils import noise,Vector
    def f(u,v):                                             # Demi-bûche creusée.
        a=pi+pi*u;r=26+1.*noise.noise(Vector((u*9,v*4,1)))+.6*math.sin(u*40+math.sin(v*6));return ((v-.5)*92,r*math.cos(a),r*math.sin(a)*.92+26)
    e.grille(f,70,40,b,uv=False)
    def g(u,v):a=pi+pi*u;return ((v-.5)*76,20.5*math.cos(a),20.5*math.sin(a)*.80+26)
    e.grille(g,40,12,b,uv=False)
    for s in (-1,1):                                        # Joues de la bûche, avec cernes.
        o=e.dalle([(26*math.cos(a),26*.92*math.sin(a)) for a in np.linspace(pi,2*pi,40)],8,1.,bo);tourner(o,rx=90,rz=90,pos=(s*42,0,26))
        for r in (8,14,20):e.fil([(s*46.2,r*math.cos(a),26+r*.92*math.sin(a)) for a in np.linspace(pi+.05,2*pi-.05,40)],.55,b)
    for y in (-1,1):e.fil([(-46,y*23.4,26.4),(46,y*23.4,26.4)],2.9,b,lisser=3)
    e.fil([(-30,-24,2),(-26,0,-1),(-30,24,2)],3.6,b,lisser=8);e.fil([(30,-24,2),(26,0,-1),(30,24,2)],3.6,b,lisser=8)
    p=e.peint('#8a4a08','#ffcf5a','#dc9320',arete='#fff0b0',rugo=.42,grain=.16,relief=.8,ao=5,vernis=.35,ssr=.12,creux=(.42,.20,.05))
    def h(u,v):
        x,y=(u-.5)*76,(v-.5)*41;z=25+11*(1-(2*u-1)**4)*(1-(2*v-1)**2)+4.2*noise.fractal(Vector((x*.09,y*.09,2)),1,2,4)*(1-(2*v-1)**6);return (x,y,z)
    e.grille(h,110,60,p,uv=False)
    al=random.Random(6);am=e.gemme('#7a2600','#f08a1a','#fff0b0',force=.5,facettes=.3,rugo=.06);fi=e.peint('#5a7a2a','#d0e08a',rugo=.6)
    for i in range(16):
        u,v=al.uniform(.08,.92),al.uniform(.15,.85);x,y,z=h(u,v);e.boule(al.uniform(1.6,3.8),am,(x,y,z+.6),bosses=.2,maille=.4,graine=i,n=18)
    for i in range(30):
        u,v=al.uniform(.06,.94),al.uniform(.1,.9);x,y,z=h(u,v);a=al.uniform(0,6);e.fil([(x,y,z),(x+3*math.cos(a),y+3*math.sin(a),z+1.8),(x+6*math.cos(a),y+6*math.sin(a),z+.6)],((0,.5),(1,.2)),fi,lisser=4)
    with e.groupe() as q:
        e.fil([(0,0,14),(0,0,42),(0,0,62)],((0,2.6),(.8,2.3),(1,3.)),bo,lisser=6);e.grille(lambda u,v:((v-.5)*2*(9-3*(u>.8)*(u-.8)*5),-3.*math.sin(pi*v)*(1-u*.3),-10+26*u),20,16,bo,ep=1.8,uv=False)
    q.a(12,4,34,rx=-20,ry=34)


@icone('lichen_bale')
def botte_lichen(e):
    """Botte de lichen gris-vert, roulée et sanglée de deux cordes."""
    e.pose(24,-36,0)
    al=random.Random(12);ms=[e.peint(a,b,rugo=.9,grain=.2,relief=.2,ao=4,creux=(.12,.18,.14),velours=.4) for a,b in (('#3a5a48','#9cc4a0'),('#5a7a60','#c9e4c0'),('#7f9a80','#eefadf'))]
    R,L=29,33
    e.tourne([(0,-L),(R-3,-L),(R,-L+4),(R,L-4),(R-3,L),(0,L)],ms[0],n=48)
    S=[[],[],[]]
    for i in range(1500):                                   # Rameaux de lichen, couchés autour du rouleau.
        z=al.uniform(-L,L);a=al.uniform(0,2*pi);d=al.uniform(.12,.34);r=R+al.uniform(-1.,2.8);p=1-.16*max(abs(abs(z)-13)<3.,0)
        q=[(r*p*math.cos(a+d*t)+0,r*p*math.sin(a+d*t),z+al.uniform(-1.2,1.2)*t*3) for t in (0,.5,1)];q[1]=tuple(np.array(q[1])*[1.045,1.045,1]);S[i%3].append(q)
    for i in range(420):                                    # Bouts : spirale de la botte.
        s=al.choice([-1,1]);r=al.uniform(1,R);a=r*.55+al.uniform(-.3,.3)+ (0 if i%2 else pi);d=.5+5/max(4,r);S[(int(r/2.4))%3].append([(r*math.cos(a+d*t),r*math.sin(a+d*t),s*(L+1.+al.uniform(0,2.4)*math.sin(pi*t))) for t in (0,.5,1)])
    with e.groupe() as g:
        for k,o in enumerate(list(e.bpy.data.objects)):pass
        for m,q in zip(ms,S):e.fils(q,((0,.7),(.5,1.15),(1,.25)),m,resolution=1,lisser=3)
        R2=R+.4
        co=ficelle(e,'#d8a868','#7a4a22')
        for z in (-13,13):
            for d in (-1.8,1.8):toron(e,[(R2*math.cos(a),R2*math.sin(a),z+d) for a in np.linspace(0,2*pi,90)],2.1,co,pas=5)
        B=[]
        for i in range(60):a=al.uniform(0,6.3);z=al.uniform(-L,L);r=R+2;v=al.uniform(4,8);B.append([(r*math.cos(a),r*math.sin(a),z),((r+v*.6)*math.cos(a+.05),(r+v*.6)*math.sin(a+.05),z+al.uniform(-2,2)),((r+v)*math.cos(a+.2),(r+v)*math.sin(a+.2),z+al.uniform(-3,3))])
        e.fils(B,((0,.8),(1,.2)),ms[2],resolution=1,lisser=3)
        co2=[(R2+3)*math.cos(-.35),(R2+3)*math.sin(-.35)]
    for o in e.s.objects:                                   # Couche le rouleau.
        if o.parent is None and o.type in('MESH','CURVE'):o.parent=g.vide
    g.a(0,0,R,rx=0,ry=90,rz=0)
    r=e.gemme('#7a2a20','#e8705a','#ffd0c0',force=.25,facettes=0.,rugo=.3)
    for x,a,s in ((-6,-1.1,2.6),(5,-1.5,2.2),(-24,-1.3,2.4),(25,-.95,2.),(0,-.8,2.)):            # Fructifications rouges.
        y,z=(R+3.2)*math.sin(a+pi/2)*0-(R+3)*math.cos(a+pi/2-pi/2+0.) if False else -(R+2.6)*math.cos(a+1.1),R+(R+2.6)*math.sin(a+1.1);e.boule(s,r,(x,y,z),(1,1,1),n=18)


@icone('current_grain')
def grain_courants(e):
    """Sac de lin ouvert, grain nacré de vert, écope et remous qui s'en échappe."""
    e.pose(28,-20,0)
    li=e.peint('#5a4a30','#d8c290','#a08a5c',arete='#fff0c8',rugo=.9,grain=.12,relief=.35,ao=7,velours=.3)
    def pli(a,h):return 1+.05*math.sin(7*a+1)*h+.03*math.sin(3*a)+.02*math.sin(16*a)*h
    p=courbe([(0,0),(22,.4),(31,7),(33,20),(30,34),(27,44),(29,48),(33.5,49),(35.6,46),(34,42.4)],8)
    o=e.tourne([tuple(q) for q in p]+[(33,43.5),(32,46.4),(28,46),(26,42),(0,38)],li,n=120,forme=pli,lisse=True);e.bosseler(o,.9,.10,5)
    t=e.peint('#0f4a4a','#4fbcae',rugo=.7,grain=.2,relief=.1)
    for q,w in ((courbe([(-15,0,14),(-6,0,10),(5,0,12),(11,0,20),(6,0,28),(-3,0,27),(-6,0,20),(-1,0,17),(2,0,20)],10),2.4),(courbe([(-17,0,21),(-12,0,26),(-10,0,32)],8),1.4),(courbe([(2,0,6.5),(12,0,9),(18,0,16)],8),1.4)):
        L=[]
        for x,_,z in q:r=np.interp(z,[0,7,20,34,44],[22,31.6,33.4,30.6,27])+.7;L.append((x,-math.sqrt(max(1,r*r-x*x)),z))
        e.fil(L,((0,.3),(.4,w*.8),(1,.5)),t,resolution=3)
    al=random.Random(5);gs=[e.gemme('#5a4a10','#d8b048','#fff4b8',force=.25,facettes=0.,rugo=.2,grain=.15),e.gemme('#0c5a4e','#48c8ac','#e0fff4',force=.45,facettes=0.,rugo=.15,grain=.15),e.gemme('#7a6418','#f0d880','#fffbe0',force=.25,facettes=0.,rugo=.2,grain=.15)]
    def grain(x,y,z,k):
        o=e.boule(2.5,gs[k%3],(x,y,z),(.62,.62,1.25),n=12);o.rotation_euler=(al.uniform(0,3),al.uniform(0,3),al.uniform(0,3))
    for i in range(330):
        a=al.uniform(0,2*pi);r=27*math.sqrt(al.random());grain(r*math.cos(a),r*math.sin(a),45+13*(1-(r/27)**2)+al.uniform(-1,1),i)
    for i in range(34):
        a=al.uniform(-2.7,-.2);r=al.uniform(33,46);grain(r*math.cos(a),r*math.sin(a),1.6,i)
    b=bois(e,'#a8703e','#4a2812')
    with e.groupe() as g:
        e.grille(lambda u,v:(13*math.cos(pi+pi*u)*(1-.18*v),13*math.sin(pi+pi*u)*(1-.18*v)+3,-15+30*v),30,14,b,ep=2.2,uv=False)
        e.tourne([(0,14),(11,14),(11,16),(0,16)],b,n=30).location=(0,1,0);e.fil([(0,-1,15),(0,-1,27),(0,-1,37)],((0,2.4),(.7,2.2),(1,3.2)),b,lisser=6);e.boule(3.8,e.k.or_,(0,-1,39),n=22)
    g.a(15,-6,62,rx=-52,ry=30,rz=-20)
    v=e.feu('#e6fff8','#7ff0d8','#2fb8a2',force=1.,doux=.95)
    for q,w in ((courbe([(-20,-14,54),(-36,-10,60),(-40,-2,74),(-28,2,84),(-17,0,78),(-20,0,69),(-27,0,71)],12),1.7),(courbe([(-9,-18,58),(-20,-14,66),(-18,-10,77)],12),1.)):e.fil(q,((0,.1),(.45,w),(1,.3)),v)
    for x,y,z in ((-37,-9,66),(-30,1,84),(-21,-13,64)):grain(x,y,z,1)
    e.halo('#6fe8d0',7,.14)


@icone('hearth_feast')
def festin_etable(e):
    """Corbeille d'osier enrubannée : pommes, carottes, rayon de miel, foin doré et grelot."""
    e.pose(26,-24,0)
    os_=[e.peint('#5a3418','#d0965a',arete='#ffe0b0',rugo=.6,grain=.2,relief=.3,ao=3.5),e.peint('#6b4420','#e6b478',arete='#fff0d0',rugo=.6,grain=.2,relief=.3,ao=3.5)]
    rg=lambda z:27+10*(z/30)**.8
    for k in range(9):                                      # Vannerie : rangs ondulés alternés.
        z=2+k*3.5;e.fil([((rg(z)+1.5*math.sin(11*a+pi*k))*math.cos(a),(rg(z)+1.5*math.sin(11*a+pi*k))*math.sin(a),z) for a in np.linspace(0,2*pi,220)],2.05,os_[k%2],ferme=False,resolution=3)
    for i in range(22):a=2*pi*(i+.5)/22;e.fil([(rg(z)*math.cos(a),rg(z)*math.sin(a),z) for z in (0,15,33)],1.5,os_[0],lisser=4)
    toron(e,[(39*math.cos(a),39*math.sin(a),34) for a in np.linspace(0,2*pi,110)],3.4,os_[1],pas=9)
    toron(e,[(28*math.cos(a),28*math.sin(a),0) for a in np.linspace(0,2*pi,90)],2.6,os_[0],pas=8)
    al=random.Random(4);F=[];fo=e.peint('#9a7424','#f8dc84',rugo=.7,grain=.3,relief=0,ao=4,creux=(.35,.22,.08))
    for i in range(420):
        a=al.uniform(0,2*pi);r=al.uniform(4,36);z=33+al.uniform(-1,3);l=al.uniform(12,24);b=a+al.uniform(-.7,.7);F.append([(r*math.cos(a),r*math.sin(a),z),((r+l*.5)*math.cos(b),(r+l*.5)*math.sin(b),z+5*al.random()),((r+l)*math.cos(b),(r+l)*math.sin(b),z+al.uniform(-7,3)-l*.1)])
    e.fils(F,((0,.55),(1,.25)),fo,resolution=1,lisser=4)
    e.boule(1.,fo,(0,0,30),(33,33,9),n=30)
    po=[e.peint('#7a1410','#ee5038','#c0281c',arete='#ffc0a0',rugo=.22,grain=.07,relief=.03,vernis=.8,ssr=.08),e.peint('#8a7a14','#e8e060','#b8c03a',arete='#ffffd0',rugo=.22,grain=.07,relief=.03,vernis=.8)]
    v=e.peint('#2c5a1a','#a4d45a',arete='#eeffb0',rugo=.5,grain=.2)
    for x,y,z,R,k in ((-19,-14,42,11.5,0),(-2,-22,42,11,0),(-25,6,43,10.5,1),(-9,-4,53,11.5,0)):
        with e.groupe() as g:
            e.tourne([tuple(q) for q in courbe([(0,.62*R),(.20*R,.80*R),(.62*R,.92*R),(1.*R,.30*R),(.86*R,-.52*R),(.36*R,-.90*R),(0,-.74*R)],7)],po[k],n=48,forme=lambda a,h:1+.03*math.cos(5*a)*(1-h),lisse=True)
            e.fil([(0,0,R*.6),(1,0,R*1.1),(3,0,R*1.35)],((0,.7),(1,1.)),bois(e),lisser=5)
            if k==0:
                with e.groupe() as q:e.feuille(9,5,v,nerf=v)
                q.a(1,0,R*1.05,ry=-15,rz=al.uniform(-60,30))
        g.a(x,y,z,rx=al.uniform(-14,10),ry=al.uniform(-14,14))
    ca=e.peint('#b8420c','#ffa040','#ec7018',arete='#ffe0a0',rugo=.42,grain=.14,relief=.2,vernis=.25)
    for x,y,z,ry,rx,L in ((17,-15,41,34,20,40),(27,-4,41,50,2,38),(14,4,46,20,-10,42)):
        with e.groupe() as g:
            e.tourne([tuple(q) for q in courbe([(0,-2),(4.6,-1.6),(6.,3),(4.9,L*.45),(2.4,L*.82),(.4,L),(0,L)],6)],ca,n=30,forme=lambda a,h:1+.03*math.sin(h*70),lisse=True)
            for q in range(9):a=q*.7;e.fil([(0,0,-1),(2.*math.cos(a),2.*math.sin(a),-7),(5.*math.cos(a),5*math.sin(a),-14)],((0,.9),(.6,.8),(1,.3)),v,lisser=5)
        g.a(x,y,z+L*.55,rx=rx+180,ry=ry)
    ci=e.gemme('#8a4a04','#f4b02a','#fff0a8',force=.5,facettes=0.,grain=.1,rugo=.12)
    with e.groupe() as g:                                   # Rayon de miel.
        for i in range(5):
            for j in range(4):
                x=(i-2)*6.2;z=(j-1.5)*7.1+(3.55 if i%2 else 0);h=[(3.95*math.cos(pi/3*q),3.95*math.sin(pi/3*q)) for q in range(6)];o=e.dalle(h,6,.4,ci,trous=([(3.*math.cos(-pi/3*q),3.*math.sin(-pi/3*q)) for q in range(6)],));tourner(o,rx=90,pos=(x,0,z))
        e.grille(lambda u,w:((u-.5)*28,1.6,(w-.5)*26),2,2,e.gemme('#a85a04','#ffb42a','#ffe890',force=.6,facettes=0.,rugo=.08),ep=1.)
    g.a(6,14,58,rx=-12,ry=8,rz=-10)
    ru=e.peint('#0c4a44','#4fc4ae','#1f8a7a',arete='#d8fff0',rugo=.4,grain=.15,relief=.1,velours=.6)
    def ruban(q,l,ro):
        q=courbe(q,12);t=np.gradient(q,axis=0);t/=np.linalg.norm(t,axis=1)[:,None]
        def f(u,w):i=min(len(q)-1,int(round(u*(len(q)-1))));d=np.cross(t[i],ro);d/=np.linalg.norm(d)+1e-9;return tuple(q[i]+d*(w-.5)*l)
        return e.grille(f,len(q)-1,5,ru,ep=.8,uv=False)
    with e.groupe() as g:
        for s in (-1,1):ruban([(0,0,0),(s*9,-4,8),(s*18,-3,5),(s*14,-2,-4),(0,0,0)],7,(0,-1,.2));ruban([(0,0,0),(s*5,-3,-9),(s*10,-2,-18),(s*8,-2,-27)],7,(0,-1,.2))
        e.boule(4.4,e.k.or_,(0,-3.4,-1),n=30);e.fil([(-2.8,-6.2,-2.6),(0,-7.6,-3),(2.8,-6.2,-2.6)],.6,e.peint('#0a0504','#2a1408'),lisser=5);e.tourne([(4.3,-.7),(5.2,0),(4.3,.7),(3.6,0),(4.3,-.7)],e.k.or_pale,n=30).location=(0,-3.4,-1)
    g.a(-9,-38,24,rz=-13)


# ================================================================ Lignes de commande
def attendus():
    d=json.loads((DEPOT/'design/data/items.json').read_text(encoding='utf-8'))['records']
    return [(r['id'],r['category'],r['rarity']) for r in d if r['category'] in CATEGORIES]


def verifier(dossier,taille):
    from PIL import Image
    fautes=[];n=0
    for nom in [i for i,_,_ in attendus()]+['or']:
        f=Path(dossier)/f'{nom}.png'
        if not f.exists():fautes.append(f'{nom} : absent');continue
        im=Image.open(f);n+=1
        if im.size!=(taille,taille) or im.mode!='RGBA':fautes.append(f'{nom} : {im.size} {im.mode}')
        a=np.asarray(im.convert('RGBA'))[...,3]
        plein=(a>128).mean();ys,xs=np.nonzero(a>90)
        if plein<.08:fautes.append(f'{nom} : presque vide ({plein:.2f})');continue
        cote=max(np.ptp(xs),np.ptp(ys))+1
        if not .80<=cote/taille<=.92:fautes.append(f'{nom} : occupe {cote/taille:.2f} du carré')
        if a[[0,-1]].max()>0 or a[:,[0,-1]].max()>0:fautes.append(f'{nom} : touche le bord')
    print(f'{n} icônes lues, {len(fautes)} faute(s)')
    for f in fautes:print(' -',f)
    return not fautes


def planche(dossier,fichier,noms=None,colonnes=9,cote=180):
    """Planche contact sur laque : grand format, puis la même en 48 px."""
    from PIL import Image,ImageDraw
    noms=noms or [i for i,_,_ in attendus()]+['or']
    noms=[n for n in noms if (Path(dossier)/f'{n}.png').exists()]
    lig=math.ceil(len(noms)/colonnes);pas=cote+12
    petits=max(1,(colonnes*pas)//60);lp=math.ceil(len(noms)/petits)
    im=Image.new('RGBA',(colonnes*pas+12,lig*(pas+14)+lp*60+24),(4,18,27,255));d=ImageDraw.Draw(im)
    for i,n in enumerate(noms):
        t=Image.open(Path(dossier)/f'{n}.png').convert('RGBA')
        x,y=12+(i%colonnes)*pas,8+(i//colonnes)*(pas+14)
        im.alpha_composite(t.resize((cote,cote),Image.LANCZOS),(x,y));d.text((x+2,y+cote+2),n,fill=(150,170,176,255))
        im.alpha_composite(t.resize((48,48),Image.LANCZOS),(12+(i%petits)*60,lig*(pas+14)+16+(i//petits)*60))
    im.convert('RGB').save(fichier)


def principal():
    o=options()
    if o.kit:sys.path.insert(0,o.kit)
    if o.verifier:sys.exit(0 if verifier(o.sortie,o.taille) else 1)
    noms=[n for n in o.seules.split(',') if n]
    if o.planche:planche(o.sortie,o.planche,noms);return
    if not o.kit:sys.exit('Indiquer le kit : --kit DOSSIER ou AELYRA_KIT.')
    noms=noms or [n for n in RECETTES]
    Path(o.sortie).mkdir(parents=True,exist_ok=True)
    import tempfile,time
    rates=[]
    with tempfile.TemporaryDirectory() as o.brut:
        for n in noms:
            f=Path(o.sortie)/f'{n}.png'
            if f.exists() and not o.refaire:continue
            t=time.time()
            try:fabriquer(n,o).save(f)
            except Exception as x:
                import traceback
                rates.append(n);print(f'ECHEC {n} : {x!r}',traceback.format_exc().splitlines()[-4:],flush=True);continue
            print(f'ICONE {n} {time.time()-t:.1f}s',flush=True)
    if rates:sys.exit('Icônes en échec : '+', '.join(rates))


if __name__=='__main__':principal()
