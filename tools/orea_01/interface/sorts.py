"""Oréa • icônes des six techniques, peintes par le calcul (aucune image tierce).

    python sorts.py --sortie DOSSIER
"""
import argparse
import math
from pathlib import Path
import numpy as np
from PIL import Image
from composer import eclairer,flou,masque,bruit
from traces import cercle,chemin,decaler,pinceau,repartir,spirale

COTE=512
CADRE=(0.,0.,100.,100.)
F=COTE/100.


def fond(haut,bas,halo,centre=(50,52)):
    y,x=np.mgrid[0:COTE,0:COTE]/F
    t=np.clip(y/100,0,1)[...,None]
    c=np.array(haut,np.float32)/255*(1-t)+np.array(bas,np.float32)/255*t
    d=np.hypot(x-centre[0],y-centre[1])
    c=eclairer(c,halo,np.exp(-(d/34)**2)*.62)
    c=c*(1-.55*np.clip((d-34)/30,0,1))[...,None]
    return c.astype(np.float32)*(.84+.32*bruit(COTE,COTE,150,4))[...,None]


def trait(d,largeurs):
    return masque(pinceau(chemin(d) if isinstance(d,str) else d,largeurs,.6),CADRE,(COTE,COTE))


def peindre(c,m,corps,lueur,coeur=None,force=1.):
    """Lueur large, corps coloré, arête claire du côté de la lumière."""
    c=eclairer(c,lueur,np.clip(flou(m,5.*F)*1.1*force,0,1))
    c=eclairer(c,lueur,np.clip(flou(m,1.7*F)*.8*force,0,1))
    c=eclairer(c,corps,m*.94)
    if coeur:
        haut=np.clip(m-np.roll(np.roll(flou(m,.8*F),int(1.3*F),0),int(.7*F),1),0,1)
        c=eclairer(c,coeur,np.clip(haut*1.9,0,1))
    return c


def etincelles(c,points,teinte,taille=1.):
    y,x=np.mgrid[0:COTE,0:COTE]/F
    for px,py,r in points:
        r*=taille
        dx,dy=np.abs(x-px),np.abs(y-py)
        croix=np.exp(-(dx/(r*1.5))**1.2-(dy/(r*.22))**1.5)+np.exp(-(dy/(r*1.5))**1.2-(dx/(r*.22))**1.5)
        c=eclairer(c,teinte,np.clip(croix+np.exp(-((dx**2+dy**2)/(r*.55)**2)),0,1))
    return c


def eclair(a,b,ecart,graine,n=9):
    alea=np.random.default_rng(graine)
    q=[]
    l=math.hypot(b[0]-a[0],b[1]-a[1])
    nx,ny=-(b[1]-a[1])/l,(b[0]-a[0])/l
    for i in range(n+1):
        t=i/n
        d=0 if i in (0,n) else alea.uniform(-1,1)*ecart*(1 if i%2 else -1)
        q.append((a[0]+(b[0]-a[0])*t+nx*d,a[1]+(b[1]-a[1])*t+ny*d))
    return q


def pas_du_vent():
    c=fond((10,62,66),(6,38,46),(34,132,128))
    for d in ('M14 60 C 30 40 60 34 86 40','M20 82 C 40 66 66 66 88 58','M12 30 C 26 16 48 10 66 14'):
        c=peindre(c,trait(d,((0,.1),(.5,1.),(1.,.1))),(116,206,196),(60,150,146),force=.5)
    for d,w in (('M26 31 C 30 16 58 9 74 21 C 84 31 68 41 50 45 C 40 47 33 49 28 53',((0,.4),(.35,8.),(.7,9.5),(1.,.3))),
                ('M83 32 C 88 47 66 55 42 59 C 28 61 20 67 23 73',((0,.3),(.45,11.),(1.,.6))),
                ('M80 53 C 76 67 58 69 47 75 C 40 79 42 87 52 91',((0,.3),(.45,8.5),(1.,.6)))):
        c=peindre(c,trait(d,w),(198,240,232),(70,190,180),(255,255,255))
    for d in ('M36 25 C 44 18 60 17 68 24','M75 41 C 68 49 52 53 40 55','M70 62 C 62 67 54 69 48 73'):
        c=eclairer(c,(34,132,130),trait(d,((0,.1),(.5,1.5),(1.,.1)))*.6)
    return etincelles(c,((22,22,2.4),(82,70,2.),(30,84,1.7)),(230,255,250))


def lame_de_vent():
    c=fond((9,60,66),(7,40,48),(40,140,136),(46,56))
    for i,(o,w) in enumerate(((-16,1.5),(-10,1.),(13,1.6),(20,1.1),(27,.8))):
        q=decaler(chemin('M10 78 C 36 66 66 46 92 12'),o)
        c=peindre(c,trait(q,((0,.1),(.6,w),(1.,.1))),(128,220,208),(56,150,146),force=.5)
    lame=chemin('M8 75 C 34 66 64 44 95 7 C 90 44 66 72 32 79 C 44 71 53 63 59 54 C 44 66 26 74 8 75 Z')
    m=masque(lame,CADRE,(COTE,COTE))
    c=peindre(c,m,(206,244,236),(74,200,188),(255,255,255),1.2)
    c=eclairer(c,(40,142,138),trait('M22 74 C 46 67 68 46 86 22',((0,.1),(.55,3.4),(1.,.1)))*.55)
    c=eclairer(c,(255,255,255),trait('M20 75 C 44 66 66 45 92 12',((0,.1),(.6,1.3),(1.,.1)))*.95)
    return etincelles(c,((93,10,4.2),(30,40,1.8),(74,78,2.)),(240,255,252))


def second_souffle():
    c=fond((8,34,74),(6,20,48),(40,120,190),(50,50))
    for d in ('M50 96 C 14 90 4 56 22 32','M50 4 C 86 10 96 44 78 68'):
        c=peindre(c,trait(d,((0,.2),(.5,6.4),(1.,.2))),(120,200,240),(40,130,210),(236,250,255))
    for d in ('M56 88 C 30 86 18 62 30 42','M44 12 C 70 14 82 38 70 58'):
        c=peindre(c,trait(d,((0,.1),(.5,2.2),(1.,.1))),(180,230,255),(60,150,220),force=.6)
    # Flamme de vie au centre
    m=masque(chemin('M50 20 C 56 34 68 42 67 58 C 66 72 58 79 50 79 C 42 79 34 72 33 58 C 32 42 44 34 50 20 Z'),CADRE,(COTE,COTE))
    c=peindre(c,m,(120,206,250),(56,156,236),(236,250,255),1.3)
    m=masque(chemin('M50 38 C 53 47 60 52 59 62 C 58 71 54 75 50 75 C 46 75 42 71 41 62 C 40 52 47 47 50 38 Z'),CADRE,(COTE,COTE))
    c=peindre(c,m,(255,255,255),(190,236,255),None,.8)
    return etincelles(c,((22,20,3.),(80,82,3.2),(84,24,2.),(16,74,2.2)),(230,248,255))


def tonnerre():
    c=fond((10,26,64),(8,22,50),(60,130,220),(50,78))
    for a,b,e,g,w in (((58,2),(50,76),7,3,3.6),((50,40),(18,60),4,8,1.7),((54,30),(86,52),4,5,1.7),((50,60),(26,80),3,9,1.3),((52,58),(78,76),3,12,1.3)):
        c=peindre(c,trait(eclair(a,b,e,g),((0,w),(.7,w*.8),(1.,.2))),(196,230,255),(70,140,250),(255,255,255),1.3)
    y,x=np.mgrid[0:COTE,0:COTE]/F
    impact=np.exp(-((x-50)/26)**2-((y-80)/7)**2)
    c=eclairer(c,(110,180,255),impact*.85)
    c=eclairer(c,(255,255,255),np.exp(-((x-50)/12)**2-((y-79)/4.6)**2))
    for t,r in ((-160,34),(-140,40),(-118,30),(-62,30),(-40,40),(-20,34)):
        a=math.radians(t)
        q=[(50+6*math.cos(a),78+4*math.sin(a)),(50+r*math.cos(a),78+r*.8*math.sin(a))]
        c=peindre(c,trait(q,((0,3.2),(1.,.1))),(214,238,255),(90,160,255),None,.7)
    return etincelles(c,((24,30,2.2),(80,26,2.6),(16,86,1.8),(86,88,2.)),(235,246,255))


def maree_haute():
    c=fond((10,44,86),(6,26,58),(48,130,180),(50,40))
    for d in ('M20 96 C 24 70 28 48 40 30','M80 96 C 76 70 72 48 60 30'):
        c=peindre(c,trait(d,((0,1.),(.5,3.),(1.,.2))),(110,190,220),(40,120,180),force=.6)
    m=masque(chemin('M30 98 C 36 74 38 54 34 40 C 31 30 22 28 19 35 C 17 41 23 44 27 40 C 26 48 15 47 13 37 C 11 24 26 14 38 22 C 44 26 48 30 50 14 C 52 30 56 26 62 22 C 74 14 89 24 87 37 C 85 47 74 48 73 40 C 77 44 83 41 81 35 C 78 28 69 30 66 40 C 62 54 64 74 70 98 Z'),CADRE,(COTE,COTE))
    c=peindre(c,m,(70,166,206),(50,140,200),(236,252,255),1.2)
    for d,w in (('M50 96 C 49 72 50 48 50 24',3.4),('M42 96 C 45 74 46 56 43 40',2.),('M58 96 C 55 74 54 56 57 40',2.)):
        c=eclairer(c,(226,248,255),trait(d,((0,.3),(.6,w),(1.,.1)))*.85)
    return etincelles(c,((50,9,3.6),(26,14,2.),(76,13,2.2),(12,60,1.6),(89,58,1.6)),(240,252,255))


def deferlante():
    c=fond((12,46,88),(6,24,54),(60,140,190),(40,44))
    corps=masque(chemin('M2 92 C 8 60 26 26 58 20 C 80 16 94 32 90 48 C 87 60 74 63 68 55 C 64 49 69 42 75 45 C 72 36 58 38 54 50 C 49 66 66 80 98 82 L 98 98 L 2 98 Z'),CADRE,(COTE,COTE))
    c=peindre(c,corps,(34,112,162),(50,140,190),(200,238,248),1.)
    for d,w in (('M6 90 C 14 60 32 34 58 28 C 72 25 82 32 82 42',4.2),('M16 92 C 22 68 36 44 54 38',3.),('M28 94 C 32 76 40 60 49 54',2.4),('M44 95 C 46 84 52 78 60 80',2.)):
        c=eclairer(c,(166,224,240),trait(d,((0,.2),(.55,w),(1.,.2)))*.8)
    ecume=np.zeros((COTE,COTE),np.float32)
    alea=np.random.default_rng(9)
    for x,y in repartir(chemin('M46 23 C 66 12 94 24 93 44 C 91 60 74 66 67 56'),4.2):
        r=alea.uniform(2.,4.2)
        ecume=np.maximum(ecume,masque(cercle(x+alea.uniform(-1.4,1.4),y+alea.uniform(-1.4,1.4),r,28),CADRE,(COTE,COTE)))
    c=peindre(c,ecume,(222,244,250),(150,220,240),(255,255,255),.8)
    for x,y,r in ((96,58,1.5),(84,68,1.8),(72,70,1.2),(97,30,1.4),(80,12,1.6),(60,9,1.2)):
        c=peindre(c,masque(cercle(x,y,r,20),CADRE,(COTE,COTE)),(236,250,255),(150,220,240),None,.5)
    return etincelles(c,((22,22,2.6),(10,44,1.7)),(235,250,255))


SORTS={'Kwang_X':second_souffle,'Kwang_L':tonnerre,'Yin_X':pas_du_vent,'Yin_L':lame_de_vent,'Voyageur_X':maree_haute,'Voyageur_L':deferlante}


def souffle():
    """Glyphe de vent turquoise des annonces, sur fond transparent."""
    formes=[pinceau(chemin(d),w,.4) for d,w in (
        ('M2 17 C 12 13 24 17 32 14 C 40 11 39 3 33 3 C 28.6 3 27.6 7.6 30.6 9',((0,.1),(.5,2.7),(1.,1.1))),
        ('M6 22 C 18 18 30 22 40 19.6 C 47 18 47.4 11 42.4 10.6 C 39 10.4 38 13.6 40 15',((0,.1),(.55,2.7),(1.,1.1))),
        ('M8 26.6 C 16 24 24 27 30 26.4 C 36 26 37 32.4 32.4 33 C 29.4 33.2 28.6 30.4 30.4 29.4',((0,.1),(.55,2.2),(1.,1.)))) ]
    cadre,taille=(0,-6.6,50,50),(256,256)
    m=np.zeros((taille[1],taille[0]),np.float32)
    for f in formes:m=np.maximum(m,masque(f,cadre,taille))
    halo=np.clip(flou(m,7)*.62,0,1)
    a=m+halo*(1-m)
    y=np.linspace(0,1,taille[1])[:,None]
    c=np.array((176,246,232),np.float32)/255*(1-y[...,None])+np.array((86,206,196),np.float32)/255*y[...,None]
    c=np.broadcast_to(c,(taille[1],taille[0],3))*(.55+.45*m)[...,None]
    return Image.fromarray((np.clip(np.dstack([c,a]),0,1)*255+.5).astype(np.uint8),'RGBA')


def fleche():
    """Flèche du joueur sur la mini-carte, pointe vers le haut."""
    cadre,t=(-20,-20,40,40),(128,128)
    corps=chemin('M0 -14.5 L 9.6 11.5 C 6 8.6 3 7.4 0 7.4 C -3 7.4 -6 8.6 -9.6 11.5 Z')
    m=masque(corps,cadre,t)
    g=masque(chemin('M0 -14.5 L 0 7.4 C -3 7.4 -6 8.6 -9.6 11.5 Z'),cadre,t)
    halo=np.clip(flou(m,9)*.75,0,1)
    a=np.clip(m+halo*(1-m),0,1)
    c=np.zeros((*m.shape,3),np.float32)+np.array((60,214,206),np.float32)/255
    c=eclairer(c,(112,240,228),m)
    c=eclairer(c,(214,255,250),g*.85)
    return Image.fromarray((np.clip(np.dstack([c,a]),0,1)*255+.5).astype(np.uint8),'RGBA')


def principal():
    q=argparse.ArgumentParser()
    q.add_argument('--sortie',required=True)
    o=q.parse_args()
    d=Path(o.sortie)
    d.mkdir(parents=True,exist_ok=True)
    for nom,f in SORTS.items():
        im=Image.fromarray((np.clip(f(),0,1)*255+.5).astype(np.uint8),'RGB').resize((256,256),Image.LANCZOS)
        im.save(d/('T_UI_Sort_'+nom+'.png'),optimize=True)
        print(nom,flush=True)
    souffle().save(d/'T_UI_ICO_Souffle.png',optimize=True)
    fleche().save(d/'T_UI_Fleche.png',optimize=True)


if __name__=='__main__':principal()
