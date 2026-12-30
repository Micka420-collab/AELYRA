# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • assemble les planches de l'interface : laque, orfèvrerie, ombre portée.

    python composer.py --sortie DOSSIER [--qualite 256] [--seules Joueur,Avis]
    python sorts.py --sortie DOSSIER
    python composer.py --sortie DOSSIER --completer

Dépendances de fabrication seulement (jamais dans le jeu) : bpy 5.2, numpy, Pillow.
"""
import argparse
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from traces import arrondi,cercle,chemin,pinceau,repartir,spirale

SUR=3  # suréchantillonnage des fonds
LAQUES={ # haut, bas, reflet
    'nuit':((5,14,20),(9,27,34),(38,84,92)),
    'jade':((8,30,34),(10,44,47),(62,140,134)),
    'encre':((8,13,16),(13,20,23),(40,60,62)),
    'voile':((6,16,22),(6,16,22),(20,44,50)),
    'verte':((7,46,43),(17,92,72),(132,236,186)),
    'doree':((214,170,104),(243,208,142),(255,236,190)),
}


def flou(champ,sigma):
    """Flou gaussien en virgule flottante, séparable, bords à zéro."""
    r=max(1,int(math.ceil(sigma*3)))
    k=np.exp(-.5*(np.arange(-r,r+1)/max(1e-3,sigma))**2)
    k/=k.sum()
    c=np.asarray(champ,np.float64)
    for axe in (0,1):
        n=c.shape[axe]
        t=n+2*r
        spectre=np.fft.rfft(c,t,axis=axe)*(np.fft.rfft(k,t)[:,None] if axe==0 else np.fft.rfft(k,t)[None,:])
        c=np.fft.irfft(spectre,t,axis=axe)
        c=c[r:r+n] if axe==0 else c[:,r:r+n]
    return c.astype(np.float32)


def bruit(h,w,echelle,graine):
    """Bruit lisse périodique, sans dépendance."""
    alea=np.random.default_rng(graine)
    total=np.zeros((h,w),np.float32)
    poids=1.
    for o in range(4):
        n=max(2,int(max(h,w)/echelle*2**o))
        g=alea.random((max(2,n*h//max(h,w)+2),max(2,n*w//max(h,w)+2)),dtype=np.float32)
        im=Image.fromarray(g).resize((w,h),Image.BICUBIC)
        total+=np.asarray(im)*poids
        poids*=.5
    total-=total.min()
    return total/max(1e-6,total.max())


def masque(contour,cadre,taille):
    x0,y0,l,h=cadre
    e=taille[0]*SUR/l
    im=Image.new('L',(taille[0]*SUR,taille[1]*SUR),0)
    ImageDraw.Draw(im).polygon([((x-x0)*e,(y-y0)*e) for x,y in contour],fill=255)
    return np.asarray(im.resize(taille,Image.LANCZOS),np.float32)/255


def filets(lignes,cadre,taille,epaisseur):
    x0,y0,l,h=cadre
    e=taille[0]*SUR/l
    im=Image.new('L',(taille[0]*SUR,taille[1]*SUR),0)
    d=ImageDraw.Draw(im)
    for q in lignes:
        d.line([((x-x0)*e,(y-y0)*e) for x,y in q],fill=255,width=max(1,int(round(epaisseur*e))),joint='curve')
    return np.asarray(im.resize(taille,Image.LANCZOS),np.float32)/255


def houle(cadre,graine):
    """Lignes de houle et volutes de brume, à peine visibles dans la laque."""
    alea=np.random.default_rng(graine)
    x0,y0,l,h=cadre
    lignes=[]
    for i in range(max(3,int(h/9))):
        y=y0+h*(i+alea.random())/max(3,int(h/9))
        a,b=alea.uniform(2,6),alea.uniform(30,85)
        p=alea.uniform(0,6.28)
        depart=x0+alea.uniform(0,l*.5)
        longueur=alea.uniform(.3,.7)*l
        q=[]
        n=70
        for k in range(n+1):
            x=depart+longueur*k/n
            q.append((x,y+a*math.sin(x/b*2*math.pi+p)+a*.4*math.sin(x/b*4.3+p*2)))
        lignes.append(q)
    for i in range(max(2,int(l*h/9000))):
        cx,cy=x0+alea.random()*l,y0+alea.random()*h
        r=alea.uniform(6,16)
        lignes.append(spirale(cx,cy,r,r*.18,alea.uniform(0,360),alea.choice([-1.4,1.4])))
    return lignes


def laquer(couche,fond,cadre,taille,graine):
    h,w=taille[1],taille[0]
    m=masque(fond['contour'],cadre,taille)
    haut,bas,reflet=(np.array(c,np.float32)/255 for c in LAQUES[fond['laque']])
    ys=np.where(m.max(1)>.5)[0]
    a,b=(ys[0],ys[-1]) if len(ys) else (0,h)
    t=np.clip((np.arange(h)-a)/max(1,b-a),0,1)[:,None]
    grain=bruit(h,w,130,graine)
    couleur=haut+(bas-haut)*t[...,None]
    couleur=couleur*((.96+.08*grain) if fond['laque']=='doree' else (.82+.42*grain))[...,None]
    if fond['laque'] not in ('encre','voile'):
        l1=filets(houle(cadre,graine+3),cadre,taille,.55)
        l1=flou(l1,.6)
        couleur=couleur+(reflet-couleur)*(l1*.30*(.30+.70*grain))[...,None]
        # Lumière qui court le long du chant, plus vive vers le bas.
        e=taille[0]/cadre[2]
        chant=np.clip(1-flou(m,3.6*e),0,1)*m
        if fond['laque']=='doree':
            # Plaque d'or brossée : centre clair, bords patinés.
            couleur=couleur*(1-.55*np.clip(1-flou(m,9*e),0,1)*m)[...,None]
            couleur=couleur*(.94+.12*bruit(h,w,900,graine+9)[...,None])
        else:couleur=couleur+(reflet-couleur)*(chant*(.20+.42*t))[...,None]
    e=taille[0]/cadre[2]
    for cx,cy,k in fond.get('volutes',()):
        f=np.zeros_like(m)
        for q in nuage(cx,cy,k):f=np.maximum(f,masque(q,cadre,taille))
        couleur=eclairer(couleur,(70,170,162),flou(f,3.2*e)*.22)
        couleur=eclairer(couleur,(92,196,184),flou(f,.35*e)*.50)
    if fond.get('rade'):couleur=rade(couleur,cadre,taille)
    if fond.get('flou'):m=flou(m,fond['flou']*e)
    poser(couche,couleur,m*fond['alpha'])


def eclairer(couleur,teinte,poids):
    return couleur+(np.array(teinte,np.float32)/255-couleur)*np.clip(poids,0,1)[...,None]


def nuage(cx,cy,k):
    """Volute de vent au pinceau : une crête enroulée et deux traînes."""
    p=lambda pts:[(cx+x*k,cy+y*k) for x,y in pts]
    return [pinceau(p(chemin('M-50 28 C -36 12 -16 15 -4 12 C 12 9 24 3 42 -9')),((0,.1),(.45,3.*k),(1.,.1))),
            pinceau(p(chemin('M-30 21 C -18 8 0 10 10 1 C 18 -7 14 -19 2 -19 C -7 -19 -11 -11 -5 -6')),((0,.1),(.5,3.6*k),(.85,2.6*k),(1.,.6))),
            pinceau(p(chemin('M-9 -2 C -17 -4 -21 -15 -13 -23 C -2 -32 20 -27 22 -9 C 23 2 14 9 2 12')),((0,.1),(.5,2.2*k),(1.,.1)))]


def rade(couleur,cadre,taille):
    """Au bas du panneau : la rade d'Oréa, sa houle et une jonque à deux voiles."""
    x0,y0,l,h=cadre
    e=taille[0]/l
    alea=np.random.default_rng(5)
    ys=(np.arange(taille[1])/e+y0)[:,None]
    mer=np.clip((ys-566)/60,0,1)
    lignes=[]
    for i in range(26):
        y=572+i*2.7+alea.uniform(-1,1)
        a,b,ph=alea.uniform(.8,2.2),alea.uniform(16,34),alea.uniform(0,6.28)
        x,fin=1180+alea.uniform(0,150),1400+alea.uniform(0,100)
        lignes.append([(x+(fin-x)*k/80,y+a*math.sin((x+(fin-x)*k/80)/b*6.283+ph)) for k in range(81)])
    couleur=eclairer(couleur,(24,78,86),np.broadcast_to(mer*.55,couleur.shape[:2]))
    couleur=eclairer(couleur,(120,196,196),flou(filets(lignes,cadre,taille,.55),.5)*.55*np.clip(mer*1.3,0,1))
    coque=chemin('M1346 594 C 1362 600 1398 600 1428 590 C 1424 602 1418 609 1412 611 L 1364 611 C 1356 608 1350 602 1346 594 Z')
    voiles=[chemin('M1398 530 C 1412 538 1424 556 1427 584 L 1386 588 C 1390 566 1394 548 1398 530 Z'),
            chemin('M1372 554 C 1378 560 1382 570 1382 589 L 1358 591 C 1364 578 1368 566 1372 554 Z')]
    couleur=eclairer(couleur,(58,92,98),masque(coque,cadre,taille)*.85)
    for v in voiles:couleur=eclairer(couleur,(112,140,140),masque(v,cadre,taille)*.62)
    lattes=[[(1396,542),(1410,541)],[(1393,554),(1418,551)],[(1390,566),(1423,562)],[(1388,578),(1426,574)],
            [(1369,564),(1379,563)],[(1364,575),(1382,573)],[(1398,526),(1398,596)],[(1372,549),(1372,597)]]
    couleur=eclairer(couleur,(26,52,58),filets(lattes,cadre,taille,.7)*.8)
    reflet=[[(1356+d*3,613+d*2.6),(1420-d*5,613+d*2.6)] for d in range(6)]
    return eclairer(couleur,(70,112,116),flou(filets(reflet,cadre,taille,1.1),1.)*.4)


def poser(couche,couleur,alpha):
    """Composition « par-dessus » en alpha non prémultiplié."""
    a0=couche[...,3]
    a=alpha+a0*(1-alpha)
    s=np.maximum(a,1e-6)
    couche[...,:3]=(couleur*alpha[...,None]+couche[...,:3]*(a0*(1-alpha))[...,None])/s[...,None]
    couche[...,3]=a


def dilater(image):
    """Étale la couleur sous les bords transparents : pas de liseré au filtrage."""
    a=image[...,3]
    couleur=image[...,:3]*a[...,None]
    poids=a.copy()
    sortie=image[...,:3].copy()
    connu=a>.02
    for rayon in (1.5,4,12,40):
        n=[flou(c,rayon) for c in (couleur[...,0],couleur[...,1],couleur[...,2],poids)]
        p=n[3]
        ok=(~connu)&(p>1e-4)
        for i in range(3):sortie[...,i][ok]=(n[i]/np.maximum(p,1e-6))[ok]
        connu|=ok
    image[...,:3]=np.clip(sortie,0,1)
    return image




def fenetre(p,taille,e):
    """1 au centre, 0 au bord : une ombre ou un halo ne doit jamais s'arrêter net sur le cadre."""
    w,h=taille
    haut,cotes,bas=p['estompe']
    x=np.minimum(np.arange(w),np.arange(w)[::-1])/(cotes*e)
    y=np.minimum(np.arange(h)/(haut*e),np.arange(h)[::-1]/(bas*e))
    f=np.clip(np.minimum(x[None,:],y[:,None]),0,1)
    return (f*f*(3-2*f)).astype(np.float32)


def fabriquer(p,sortie,qualite,graine=11):
    """Rend l'orfèvrerie dans Blender, puis assemble la planche."""
    from orfevre import Atelier,preparer
    x0,y0,l,h=p['cadre']
    w,ht=p['sortie']
    if abs(ht/w-h/l)>.004:raise ValueError('Cadre et sortie incompatibles : '+p['nom'])
    brut=Path(sortie)/'brut'
    brut.mkdir(parents=True,exist_ok=True)
    fichier=brut/(p['nom']+'.png')
    s=preparer(l,h,w,qualite,(x0,y0))
    p['dessin'](Atelier(s,graine))
    s.render.filepath=str(fichier)
    import bpy
    bpy.ops.render.render(write_still=True)
    return assembler(p,sortie,graine)


def assembler(p,sortie,graine=11):
    """Laque, orfèvrerie, ombres et halos. Part du rendu déjà fait : Blender n'est plus nécessaire."""
    l=p['cadre'][2]
    w,ht=p['sortie']
    orfevrerie=np.asarray(Image.open(Path(sortie)/'brut'/(p['nom']+'.png')).convert('RGBA'),np.float32)/255
    couche=np.zeros((ht,w,4),np.float32)
    for i,f in enumerate(p['fonds']):laquer(couche,f,p['cadre'],(w,ht),graine+17*i+len(p['nom']))
    for t in p['trous']:couche[...,3]*=1-masque(t,p['cadre'],(w,ht))
    e=w/l
    bord=fenetre(p,(w,ht),e)
    if any(f.get('flou') for f in p['fonds']):couche[...,3]*=bord
    # L'orfèvrerie projette une ombre douce sur la laque.
    a=orfevrerie[...,3]
    contact=np.roll(flou(a,1.7*e),int(round(1.4*e)),0)*.62
    couche[...,:3]*=(1-contact*(1-a))[...,None]
    poser(couche,orfevrerie[...,:3],a)
    # Ombre portée générale, pour rester lisible sur un ciel clair.
    pleine=couche[...,3]
    dehors=np.roll(flou(pleine,3.2*e),int(round(1.6*e)),0)*p['ombre']*bord
    for t in p['trous']:dehors=dehors*(1-masque(t,p['cadre'],(w,ht)))
    finale=np.zeros_like(couche)
    poser(finale,np.broadcast_to(np.array((2,6,9),np.float32)/255,couche[...,:3].shape),np.clip(dehors,0,1))
    for rayon,force,teinte in p['lueurs']:
        halo=np.clip(flou(a,rayon*e)*force*2.1,0,1)*bord
        for t in p['trous']:halo=halo*(1-masque(t,p['cadre'],(w,ht)))
        poser(finale,np.broadcast_to(np.array(teinte,np.float32)/255,couche[...,:3].shape),halo)
    poser(finale,couche[...,:3],pleine)
    dilater(finale)
    im=Image.fromarray((np.clip(finale,0,1)*255+.5).astype(np.uint8),'RGBA')
    im.save(Path(sortie)/('T_UI_'+p['nom']+'.png'),optimize=True)
    return im


def deux(n):
    v=4
    while v<n:v*=2
    return v


def completer(dossier):
    """Complète chaque image à une puissance de deux (mipmaps) et écrit le manifeste.

    Le cadre du manifeste est exprimé en points de maquette, marges transparentes comprises.
    """
    import json
    from planches import PLANCHES
    manifeste={}
    for f in sorted(Path(dossier).glob('T_UI_*.png')):
        im=Image.open(f).convert('RGBA') if f.name.find('Sort_')<0 else Image.open(f)
        nom=f.stem[5:]
        w,h=im.size
        W,H=deux(w),deux(h)
        p=PLANCHES.get(nom)
        x,y,l,ht=p['cadre'] if p else (0,0,w/3.2,h/3.2)
        if p:w0,h0=p['sortie']
        else:w0,h0=w,h
        if (W,H)!=(w,h):
            c=np.zeros((H,W,4),np.uint8)
            c[:h,:w]=np.asarray(im)
            c[h:,:w,:3]=c[h-1:h,:w,:3]
            c[:,w:,:3]=c[:,w-1:w,:3]
            Image.fromarray(c,'RGBA').save(f,optimize=True)
        e=w0/l
        manifeste[nom]=dict(cadre=[round(x,3),round(y,3),round(W/e,3),round(H/e,3)],pixels=[W,H],
                            utile=[round(l,3),round(ht,3)])
    (Path(dossier)/'manifeste.json').write_text(json.dumps(manifeste,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    return manifeste


def principal():
    q=argparse.ArgumentParser()
    q.add_argument('--sortie',required=True)
    q.add_argument('--qualite',type=int,default=256)
    q.add_argument('--seules',default='')
    q.add_argument('--recomposer',action='store_true',help='repart des rendus de brut/, sans Blender')
    q.add_argument('--completer',action='store_true',help='marges en puissance de deux et manifeste')
    o=q.parse_args()
    if o.completer:
        print(len(completer(o.sortie)),'pièces au manifeste')
        return
    from planches import PLANCHES
    noms=[n for n in o.seules.split(',') if n] or list(PLANCHES)
    for n in noms:
        im=assembler(PLANCHES[n],o.sortie) if o.recomposer else fabriquer(PLANCHES[n],o.sortie,o.qualite)
        print(n,im.size)


if __name__=='__main__':principal()
