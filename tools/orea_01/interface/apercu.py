"""Oréa • aperçu de l'interface sans Unreal.

    PYTHONPATH=runtime python interface/apercu.py TEXTURES SORTIE.png [fond.png] [ecran]

Reproduit la mise en page d'UMG (canevas, rangs, piles, boîtes, mise à l'échelle, découpe en neuf)
à partir de orea_maquette.py et des mêmes règles que le jeu. L'aperçu sert à comparer aux images
de référence et à contrôler que chaque texte tient dans sa place. Il ne remplace pas une capture.
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw,ImageFont

import orea_hud as hud
import orea_maquette as mq

POLICES=Path(__file__).resolve().parent/'polices'
FICHIERS={'corps':'Alegreya-Medium.ttf','gras':'Alegreya-Bold.ttf','italique':'Alegreya-Italic.ttf','titre':'Cinzel-SemiBold.ttf'}


@lru_cache(None)
def police(nom,taille):
    return ImageFont.truetype(str(POLICES/FICHIERS[nom]),max(1,taille))


def mesure(texte,nom,corps):
    """Largeur et hauteur d'une ligne, en points. Mesuré en grand pour éviter les arrondis."""
    f=police(nom,200)
    a,d=f.getmetrics()
    return f.getlength(texte)*corps/200.,(a+d)*corps/200.


def couper(texte,nom,corps,largeur):
    lignes=['']
    for mot in texte.split():
        essai=(lignes[-1]+' '+mot).strip()
        if lignes[-1] and mesure(essai,nom,corps)[0]>largeur:lignes.append(mot)
        else:lignes[-1]=essai
    return lignes


class Apercu:
    def __init__(self,textures,pixels=(1536,864),fond=None,portraits=None,carte=None):
        self.dossier=Path(textures)
        self.portraits=Path(portraits) if portraits else None
        self.carte=carte
        self.s=pixels[1]/mq.HAUTEUR
        self.largeur=pixels[0]/self.s
        self.toile=(fond.convert('RGBA').resize(pixels,Image.LANCZOS) if fond else Image.new('RGBA',pixels,(38,48,56,255)))
        self.valeurs=hud.Etat()
        self.vivant={}
        self.echelle=1.
        self.debords=[]
        self.places={}
        self.memo={}

    # Textures ---------------------------------------------------------------------------------
    def texture(self,nom):
        if nom not in self.memo:
            chemin=self.dossier/f'T_UI_{nom}.png'
            if not chemin.exists() and self.portraits:chemin=self.portraits/f'T_UI_{nom}.png'
            self.memo[nom]=Image.open(chemin).convert('RGBA') if chemin.exists() else Image.new('RGBA',(64,64),(90,60,70,255))
        return self.memo[nom]

    def coller(self,img,x,y,opacite=1.):
        if opacite<1.:img.putalpha(img.getchannel('A').point(lambda v:int(v*opacite)))
        self.toile.alpha_composite(img,(max(0,round(x)),max(0,round(y))),(max(0,-round(x)),max(0,-round(y)))) if (
            x<self.toile.width and y<self.toile.height and x+img.width>0 and y+img.height>0) else None

    def pixels(self,rect):
        x,y,l,h=(v*self.s for v in rect)
        return x,y,max(1,round(l)),max(1,round(h))

    # Mesure -----------------------------------------------------------------------------------
    def val(self,n,cle,defaut=None):
        return self.valeurs.get((n['nom'],cle),defaut)

    def visible(self,n):
        return self.val(n,'visible',True)

    def desir(self,n):
        """Taille voulue par un élément, en points, sans son retrait."""
        if not self.visible(n):return 0.,0.
        g=n['type']
        enfants=[e for e in n.get('enfants',()) if self.visible(e)]
        if g=='TextBlock':
            t=self.val(n,'texte',n['contenu'])
            if n.get('largeur'):
                lignes=couper(t,n['police'],n['corps'],n['largeur'])
                l=max(mesure(x,n['police'],n['corps'])[0] for x in lignes)
                return min(l,n['largeur']),mesure('X',n['police'],n['corps'])[1]*len(lignes)
            return mesure(t,n['police'],n['corps'])
        if g=='Image':return n.get('l') or 0.,n.get('h') or 0.
        tailles=[self.avec_retrait(e) for e in enfants]
        if g=='HorizontalBox':l,h=sum(t[0] for t in tailles),max((t[1] for t in tailles),default=0.)
        elif g=='VerticalBox':l,h=max((t[0] for t in tailles),default=0.),sum(t[1] for t in tailles)
        elif g=='CanvasPanel':l,h=n.get('l') or 0.,n.get('h') or 0.
        else:l,h=max((t[0] for t in tailles),default=0.),max((t[1] for t in tailles),default=0.)
        m=n.get('marge',(0.,0.,0.,0.))
        l,h=l+m[0]+m[2],h+m[1]+m[3]
        if n.get('mini'):l,h=max(l,n['mini'][0]),max(h,n['mini'][1])
        return n.get('large') or l,n.get('haut') or h

    def avec_retrait(self,n):
        l,h=self.desir(n)
        r=n.get('retrait',(0.,0.,0.,0.))
        return (l+r[0]+r[2],h+r[1]+r[3]) if self.visible(n) else (0.,0.)

    @staticmethod
    def caler(n,rect,taille):
        """Place d'un enfant dans l'espace offert, selon ses alignements."""
        x,y,l,h=rect
        r=n.get('retrait',(0.,0.,0.,0.))
        x,y,l,h=x+r[0],y+r[1],l-r[0]-r[2],h-r[1]-r[3]
        ha,va=n.get('halign'),n.get('valign')
        if ha:x,l=x+{'gauche':0.,'centre':(l-taille[0])/2.,'droite':l-taille[0]}[ha],taille[0]
        if va:y,h=y+{'haut':0.,'centre':(h-taille[1])/2.,'bas':h-taille[1]}[va],taille[1]
        return x,y,l,h

    # Dessin -----------------------------------------------------------------------------------
    def dessiner(self,n,rect,opacite=1.):
        if self.visible(n) in (False,'place'):return
        opacite*=self.vivant.get((n['nom'],'opacite'),1.)
        if opacite<=.003:return
        self.places[n['nom']]=rect
        g=n['type']
        x,y,l,h=rect
        enfants=[e for e in n.get('enfants',()) if self.visible(e)]
        if g=='TextBlock':return self.ecrire(n,rect,opacite)
        if g=='Image':return self.imager(n,rect,opacite)
        if g=='CanvasPanel':
            for e in enfants:
                px,py=mq.place(e,n)
                k=mq.echelle(self.largeur) if 'ancre' in e else 1.
                if k<1.:
                    # Écran étroit : le groupe rétrécit autour de son ancre.
                    avant=(self.s,self.echelle)
                    self.s*=k
                    self.echelle*=k
                    (ax,ay),t=e['ancre'],self.desir(e) if e.get('auto') else (e['l'],e['h'])
                    pv=e.get('pivot',(0.,0.))
                    self.dessiner(e,((x+ax*l)/k+px-pv[0]*t[0],(y+ay*h)/k+py-pv[1]*t[1],*t),opacite)
                    self.s,self.echelle=avant
                    continue
                ax,ay=e.get('ancre',(0.,0.))
                t=self.desir(e) if e.get('auto') else (e.get('l',l),e.get('h',h))
                pv=e.get('pivot',(0.,0.))
                self.dessiner(e,(x+ax*l+px-pv[0]*t[0],y+ay*h+py-pv[1]*t[1],*t),opacite)
            return
        if g=='HorizontalBox':
            fixes=sum(self.avec_retrait(e)[0] for e in enfants if not e.get('remplir'))
            parts=sum(e.get('remplir',0.) for e in enfants)
            for e in enfants:
                dl=(l-fixes)*e['remplir']/parts if e.get('remplir') else self.avec_retrait(e)[0]
                self.dessiner(e,self.caler(e,(x,y,dl,h),self.desir(e)),opacite)
                x+=dl
            return
        if g=='VerticalBox':
            for e in enfants:
                dh=self.avec_retrait(e)[1]
                self.dessiner(e,self.caler(e,(x,y,l,dh),self.desir(e)),opacite)
                y+=dh
            return
        if g=='ScaleBox':
            if not enfants:return
            e=enfants[0]
            t=self.desir(e)
            k=min(1.,l/max(t[0],.01),h/max(t[1],.01))
            if k<.70:self.debords.append((n['nom'],round(k,2),self.val(e,'texte','')))
            tl,th=t[0]*k,t[1]*k
            dx={'gauche':0.,'droite':l-tl}.get(e.get('halign'),(l-tl)/2.)
            dy={'haut':0.,'bas':h-th}.get(e.get('valign'),(h-th)/2.)
            if k>=1.:return self.dessiner(e,(x+dx,y+dy,tl,th),opacite)
            # Un contenu rétréci se dessine à part : UMG applique la même transformation.
            avant=(self.s,self.echelle)
            self.s*=k
            self.echelle*=k
            self.dessiner(e,((x+dx)/k,(y+dy)/k,*t),opacite)
            self.s,self.echelle=avant
            return
        if g=='Border':
            if n.get('texture'):self.neuf(n,rect,opacite)
            elif n.get('teinte'):
                px,py,pl,ph=self.pixels(rect)
                r,v,b,a=n['teinte']
                self.coller(Image.new('RGBA',(pl,ph),tuple(round(255*c**(1/2.2)) for c in (r,v,b))+(round(255*a),)),px,py,opacite)
        m=n.get('marge',(0.,0.,0.,0.))
        for e in enfants:
            self.dessiner(e,self.caler(e,(x+m[0],y+m[1],l-m[0]-m[2],h-m[1]-m[3]),self.desir(e)),opacite)

    def neuf(self,n,rect,opacite):
        """Découpe en neuf : les coins gardent leur taille, le reste s'étire."""
        src=self.texture(n['texture'])
        x,y,l,h=self.pixels(rect)
        g,ht,d,b=n['decoupe']
        tl,th=n['taille'][0]*self.s,n['taille'][1]*self.s
        kx,ky=min(1.,l/max(1.,(g+d)*tl)),min(1.,h/max(1.,(ht+b)*th))
        xs=[0,round(g*tl*kx),l-round(d*tl*kx),l]
        ys=[0,round(ht*th*ky),h-round(b*th*ky),h]
        us=[0,g*src.width,(1-d)*src.width,src.width]
        vs=[0,ht*src.height,(1-b)*src.height,src.height]
        sortie=Image.new('RGBA',(l,h))
        for i in range(3):
            for j in range(3):
                w,k=xs[i+1]-xs[i],ys[j+1]-ys[j]
                if w>0 and k>0 and us[i+1]-us[i]>.5 and vs[j+1]-vs[j]>.5:
                    sortie.paste(src.resize((w,k),Image.LANCZOS,(us[i],vs[j],us[i+1],vs[j+1])),(xs[i],ys[j]))
        self.coller(sortie,x,y,opacite)

    def imager(self,n,rect,opacite):
        x,y,l,h=self.pixels(rect)
        if n.get('materiau'):img=getattr(self,'_'+n['materiau'].lower())(n,l,h)
        else:
            img=self.texture(self.val(n,'image',n['texture'])).resize((l,h),Image.LANCZOS)
            if n.get('miroir'):img=img.transpose(Image.FLIP_LEFT_RIGHT)
        teinte=self.val(n,'teinte',n.get('teinte'))
        if teinte:
            r,v,b,a=img.split()
            c=[k.point(lambda p,t=t:int(p*min(1.,t)**(1/2.2))) for k,t in zip((r,v,b),teinte)]
            img=Image.merge('RGBA',(*c,a.point(lambda p:int(p*(teinte[3] if len(teinte)>3 else 1.)))))
        self.coller(img,x,y,opacite)

    def ecrire(self,n,rect,opacite):
        t=self.val(n,'texte',n['contenu'])
        if not t.strip():return
        x,y,l,h=rect
        lignes=couper(t,n['police'],n['corps'],n['largeur']) if n.get('largeur') else [t]
        f=police(n['police'],max(1,round(n['corps']*self.s)))
        haut=mesure('X',n['police'],n['corps'])[1]
        couleur=self.val(n,'couleur',n['couleur'])
        rgb=tuple(int(couleur[i:i+2],16) for i in (0,2,4))
        calque=Image.new('RGBA',self.toile.size)
        d=ImageDraw.Draw(calque)
        for i,m in enumerate(lignes):
            w=mesure(m,n['police'],n['corps'])[0]
            dx={'centre':(l-w)/2.,'droite':l-w}.get(n.get('aligne'),0.)
            if w>l+.6 and self.echelle>=1.:self.debords.append((n['nom'],round(l/w,2),m))
            px,py=(x+dx)*self.s,(y+i*haut)*self.s
            if n.get('ombre',True):
                ox,oy,oa=mq.OMBRE
                d.text((px+ox*self.s,py+oy*self.s),m,font=f,fill=(0,0,0,int(255*oa)))
            d.text((px,py),m,font=f,fill=(*rgb,255))
        if opacite<1.:calque.putalpha(calque.getchannel('A').point(lambda v:int(v*opacite)))
        self.toile.alpha_composite(calque)

    # Matières, en équivalent des nœuds écrits pour Unreal -------------------------------------
    @staticmethod
    def _grille(l,h):
        v,u=np.mgrid[0:h,0:l]
        return (u+.5)/l,(v+.5)/h

    def _vie(self,n,l,h):
        u,v=self._grille(l,h)
        r=l/h
        px,py=u*r,v
        d=np.hypot(np.clip(np.maximum(.5-px,px-(r-.5)),0,None),py-.5)
        masque=np.clip((.5-d)*h/1.2,0,1)
        vie,traine=self.vivant.get(('JoueurVie','vie'),1.),self.vivant.get(('JoueurVie','traine'),1.)
        bord=px/r
        plein=np.clip((vie-bord)*l/1.2+.5,0,1)
        reste=np.clip((traine-bord)*l/1.2+.5,0,1)*(1-plein)
        galbe=.62+.55*np.exp(-((v-.30)/.20)**2)-.30*v
        rouge=np.stack([.80*galbe+.10,.17*galbe+.02,.14*galbe+.02],-1)
        perte=np.stack([.98*galbe+.05,.72*galbe,.45*galbe],-1)
        fond=np.stack([np.full_like(u,.05),np.full_like(u,.03),np.full_like(u,.045)],-1)
        c=fond*(1-plein-reste)[...,None]+rouge*plein[...,None]+perte*reste[...,None]
        return Image.fromarray((np.clip(np.concatenate([c,masque[...,None]],-1),0,1)*255).astype('uint8'),'RGBA')

    def _medaillon(self,n,l,h):
        u,v=self._grille(l,h)
        img=self.texture(self.val(n,'image',n.get('image') or 'Portrait_Yin')).resize((l,h),Image.LANCZOS)
        c=np.asarray(img).astype(float)/255.
        d=np.hypot(u-.5,v-.5)*2.
        masque=np.clip((1.-d)*l/2.4,0,1)
        reste=self.vivant.get((n['nom'],'recharge'),0.)
        angle=(np.degrees(np.arctan2(u-.5,.5-v))%360.)/360.
        voile=np.clip((angle-(1.-reste))*300.,0,1) if reste>0. else 0.
        c[...,:3]*=(1.-.68*voile)[...,None] if reste>0. else 1.
        c[...,:3]*=(1.-.35*np.clip((d-.72)/.28,0,1)**2)[...,None]
        c[...,3]=masque
        return Image.fromarray((np.clip(c,0,1)*255).astype('uint8'),'RGBA')

    def _carte(self,n,l,h):
        u,v=self._grille(l,h)
        a,b=(u-.5)*2.,(v-.5)*2.
        d=np.hypot(a,b)
        x,y=self.vivant.get(('BoussoleCarte','place'),(-143.8,.5))
        if self.carte:
            cu,cv=hud.plan_uv(x,y)
            k=hud.PORTEE/hud.PLAN[2]
            src=self.carte
            c=np.asarray(src.transform((l,h),Image.AFFINE,(2*k*src.width/l,0,(cu-k)*src.width,0,2*k*src.height/h,(cv-k)*src.height),Image.BICUBIC).convert('RGBA')).astype(float)/255.
        else:c=np.stack([np.full_like(u,.13),np.full_like(u,.19),np.full_like(u,.21),np.ones_like(u)],-1)
        c[...,:3]*=(1.-.55*np.clip((d-.62)/.38,0,1)**2)[...,None]
        c[...,3]=np.clip((1.-d)*l/2.4,0,1)
        img=Image.fromarray((np.clip(c,0,1)*255).astype('uint8'),'RGBA')
        t=max(4,round(l*.205))
        f=self.texture('Fleche').resize((t,t),Image.LANCZOS).rotate(-self.vivant.get(('BoussoleCarte','cap'),0.),Image.BICUBIC)
        img.alpha_composite(f,((l-t)//2,(h-t)//2))
        return img

    def rendre(self,arbre):
        self.dessiner(arbre,(0.,0.,self.largeur,mq.HAUTEUR))
        return self.toile


if __name__=='__main__':
    import sys
    a=Apercu(sys.argv[1],(1536,864),Image.open(sys.argv[3]) if len(sys.argv)>3 else None)
    if len(sys.argv)>4 and sys.argv[4]=='voies':
        a.valeurs=hud.etat_voies('Kwang')
        for i in range(3):a.vivant[f'Carte{i}Choisie','opacite']=float(i==0)
        a.rendre(mq.VOIES)
    else:
        a.valeurs=hud.etat(hud.composer('exploration',('ORÉA    /    35 or    ·    0 maison','X  6 s   •   L  Lame de vent   •   K  Voies',
            'Armurerie du quai    /    Lame de l’Aube','O    Examiner      B    Changer d’arme      I    Inventaire','Pas du vent','Voltebrise     10 / 10 PV',1.,'',''),None,'armurerie'))
        a.vivant['TechXIcone','recharge']=.0
        a.rendre(mq.EXPLORATION)
    a.toile.convert('RGB').save(sys.argv[2])
    print(sys.argv[2],a.toile.size,'textes à l’étroit :',a.debords)
