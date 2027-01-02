"""Oréa • fabrique les pas, les sons du port et les pas du Primordial. S'exécute hors d'Unreal.

    python3 astra_synthese.py --moteur tools/audio --sortie DOSSIER [--recus DOSSIER] [--seul Pas_Pierre]
                              [--fiches assets/library/orea/astra/sources.json] [--montage]

Tout est calculé : un pas est un choc qui fait sonner une matière, pas un bruit découpé. Le moteur sonore (eau, feu,
frottements, cloche, mesures) est celui de la musique, lu là où il se trouve. Un enregistrement reçu avec une licence
claire passe avant le calcul. Les WAV restent hors du dépôt ; seules leurs empreintes y vont.

Même code, même moteur, mêmes bibliothèques : mêmes sons, à la valeur près.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import wave

try:
    from orea_sons import BANQUE, BOUCLES, asset
except ImportError:      # lancé depuis le dépôt ; dans Unreal, Content/Python est déjà connu et reste prioritaire
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'runtime'))
    from orea_sons import BANQUE, BOUCLES, asset

try:
    import numpy as np
    from scipy.signal import sosfilt
except ImportError:      # la table et les contrôles de fichiers se lisent sans calcul
    np=sosfilt=None

SR=48_000
FONDU=4.                 # secondes de recouvrement au point de boucle
CRETE=-1.                # dBTP
# Sonie du fichier seul. Sons brefs : passage le plus fort sur 400 ms. Boucles : sonie intégrée.
# Les écarts entre matières sont voulus : la terre est plus sourde que la pierre, à pas égal.
CIBLES={'Pas_Pierre':-30.,'Pas_Bois':-29.5,'Pas_Terre':-31.5,'Pas_Mouille':-30.5,'Pas_Armure':-32.,
        'Reception_Pierre':-25.,'Reception_Bois':-24.5,'Reception_Terre':-26.,
        'Ressac_Ponton':-30.,'Ressac_Quai':-30.,'Foyer':-31.,'Greement':-33.,
        'Bois_Corde':-30.,'Amarre':-29.,'Lanterne':-33.,'Goutte':-33.,'Cloche':-24.,
        'Primordial_Pas':-26.,'Primordial_Arret':-25.}
DUREES={'Ressac_Ponton':47.,'Ressac_Quai':53.,'Foyer':37.,'Greement':41.}
METHODES={
    'Pas':'choc du talon puis de la pointe dans un banc de résonances propre à la matière, grains et frottement',
    'Reception':'deux appuis rapprochés, plus lourds, dans les mêmes matières',
    'Ressac':'houle, bulles de Minnaert et chocs sous le tablier, bouclés',
    'Foyer':'craquements semés, souffle grave et sifflement de sève, bouclés',
    'Greement':'vent et cordages accordés, drisses qui battent, bouclés',
    'Bois':'frottement par à-coups dans des résonances de bois ou de corde, puis le bois qui lâche',
    'Amarre':'corde qui se tend, coque qui touche, poulie',
    'Lanterne':'charnière sèche qui chante et petit choc de cage',
    'Goutte':'choc, puis bulle qui chante',
    'Cloche':'modes de bronze doublés, sans tierce',
    'Primordial':'onde de sol très grave et harmoniques, air déplacé, objets qui tremblent',
}
# Noms demandés au fil des enregistrements. Une famille reçue remplace le calcul si elle est assez fournie.
RECUS={'Pas_Pierre':'pas_pierre','Pas_Bois':'pas_bois','Pas_Mouille':'pas_mouille','Ressac_Ponton':'ressac_ponton',
       'Ressac_Quai':'ressac_quai','Bois_Corde':'bois_corde','Amarre':'amarre','Cloche':'cloche_port',
       'Foyer':'foyer_port','Lanterne':'lanterne'}
LICENCES=('CC0-1.0','PDM-1.0','CC-BY-3.0','CC-BY-4.0')

N=B=S=Q=None     # nature, base, synthese, mesure : le moteur de la musique


def brancher(chemin):
    """Lit le moteur sonore dans son dossier, sans le recopier."""
    global N,B,S,Q
    racine=Path(chemin).resolve()
    if not (racine/'moteur'/'nature.py').is_file():
        raise SystemExit('Moteur sonore absent : '+str(racine))
    if str(racine) not in sys.path:sys.path.insert(0,str(racine))
    from moteur import base,mesure,nature,synthese
    N,B,S,Q=nature,base,synthese,mesure


def plan(seul=None):
    """Tous les fichiers à produire : nom de la banque, numéro, nom du fichier."""
    return [(nom,i,asset(nom,i)+'.wav') for nom,k in BANQUE.items() if not seul or nom in seul for i in range(k)]


# Briques -----------------------------------------------------------------------------------------
def mono(x):
    return x.mean(1) if x.ndim==2 else x


def vide(s):
    return np.zeros(int(s*SR))


def poser(piste,x,t,gain=1.):
    a=int(round(t*SR))
    b=min(len(piste),a+len(x))
    if b>a>=0:piste[a:b]+=gain*x[:b-a]


def plage(rng,bas,haut):
    """Tirage à parts égales d'octave, comme l'oreille."""
    return float(np.exp(rng.uniform(math.log(bas),math.log(haut))))


def bande(x,bas=None,haut=None,ordre=1):
    c=([B.filtre('haut',bas)] if bas else [])+([B.filtre('bas',haut)] if haut else [])
    return sosfilt(np.vstack(c*ordre),x)


def choc(rng,duree,rugueux=.3):
    """Force d'un contact : une bosse brève, plus ou moins granuleuse. Plus elle dure, plus le choc est mou."""
    n=max(8,int(duree*SR))
    e=np.sin(np.pi*(np.arange(n)+.5)/n)**2
    x=e*(1.+rugueux*rng.standard_normal(n)*2.)
    return x/(np.abs(x).sum()+1e-9)*48.


def resonner(force,modes,s):
    """La matière répond : une somme de résonances (fréquence, niveau, extinction en secondes)."""
    x=vide(s)
    x[:min(len(x),len(force))]=force[:len(x)]
    y=np.zeros(len(x))
    for f,a,t in modes:
        if 25.<f<17000.:
            # Gain au pic ramené à la durée du mode : un mode long ne masque pas les autres.
            y+=a*sosfilt(B.filtre('bande',f,max(.55,math.pi*f*t)),x)*(1.+math.pi*f*t)**.5
    return y


def sourd(rng,f,t,s=.35):
    """Le poids du corps : une onde grave qui descend et s'éteint."""
    n=int(s*SR)
    k=np.arange(n)/SR
    ph=2*np.pi*np.cumsum(f*(1.+.55*np.exp(-k/.012)))/SR
    y=np.sin(ph)*np.exp(-k/t)*np.minimum(1.,k/.003)
    return y


def souffle(rng,bas,haut,enveloppe,ordre=1):
    return bande(rng.standard_normal(len(enveloppe)),bas,haut,ordre)*enveloppe


def cloche_de_temps(s,debut,monte,descend):
    """Enveloppe d'un frottement : monte, puis s'éteint."""
    t=np.arange(int(s*SR))/SR-debut
    return np.where(t<0.,0.,np.minimum(1.,t/monte)*np.exp(-np.maximum(t-monte,0.)/descend))


def grains(rng,e,densite,bas,haut,duree,contraste=.55):
    """Sable, herbe ou éclats, semés sous une enveloppe : plus rares et plus faibles à mesure qu'elle retombe."""
    x=mono(N.semer(len(e),rng,densite*e,N._noyaux_froissement(rng,bas,haut,duree,24),contraste=contraste))
    return x*np.sqrt(e/(e.max()+1e-9))


def lacher(rng,cadence,irregulier=.6):
    """Frottement par à-coups : ça colle, ça lâche. Rend les secousses, et le souffle bref qui suit chacune."""
    c=N._collage(cadence,rng.uniform(-irregulier,irregulier,997))
    q=math.exp(-1./(.0016*SR))
    trainee=sosfilt(np.array([[1.,0.,0.,1.,-q,0.]]),c)
    return c,trainee*rng.standard_normal(len(c))


def craquer(rng,s,cadence,modes,fibre=.10,mou=.0004,irregulier=.6):
    """Bois ou corde sous l'effort : des secousses de plus en plus serrées, puis le relâchement.

    Une corde lâche fibre après fibre : secousses molles, très inégales, et beaucoup de souffle.
    """
    n=int(s*SR)
    u=np.arange(n)/n
    pic=rng.uniform(.35,.75)
    geste=np.where(u<pic,(u/pic)**.8,np.maximum(0.,(1.-u)/(1.-pic))**1.3)
    geste*=np.clip(1.+.45*B.bruit_lent(n,s/5.,rng),.05,None)
    lent,vite=cadence
    c,air=lacher(rng,(lent+(vite-lent)*geste)*np.clip(1.+.25*B.bruit_lent(n,.12,rng),.4,None),irregulier)
    w=np.hanning(max(3,int(mou*SR)))
    c=np.convolve(c,w/w.sum(),'same')*max(3,int(mou*SR))**.5
    force=(c*6.+fibre*air)*(.12+geste)*np.minimum(1.,np.arange(n)/480.)
    y=resonner(force,modes,s+.25)
    return y/(np.abs(y).max()+1e-9)


def grincer(rng,s,f):
    """Charnière sèche : le frottement va si vite qu'il devient une note, instable et un peu rauque."""
    n=int(s*SR)
    u=np.arange(n)/n
    geste=np.sin(np.pi*u)**.6
    h=f*(1.+.16*geste*rng.choice([-1.,1.])+.030*B.bruit_lent(n,.030,rng)+.05*B.bruit_lent(n,.11,rng))
    ph=2*np.pi*np.cumsum(h)/SR
    y=sum(np.sin(k*ph+rng.uniform(0.,6.28))/k**.75 for k in range(1,12) if f*k*1.25<15000.)
    y*=geste**1.5*np.clip(.72+.55*B.bruit_lent(n,.018,rng),0.,None)
    corps=[(rng.uniform(1150.,1500.),1.,.006),(rng.uniform(2300.,2900.),.9,.005),(rng.uniform(3900.,5000.),.5,.004)]
    y=resonner(y+.25*geste*rng.standard_normal(n),corps,s+.08)
    return y/(np.abs(y).max()+1e-9)


def adoucir(x,seuil):
    """Arrondit les pointes au-delà de tant de fois la valeur efficace, sans toucher au reste."""
    h=seuil*np.sqrt((x**2).mean())
    return h*np.tanh(x/h)


def niveau(x):
    """Sonie du passage le plus fort sur 400 ms."""
    y=np.concatenate([np.zeros(SR//4),x,np.zeros(SR//2)])
    return float(Q.sonie_courte(y,bloc=.4,pas=.01).max())


# Les pas -----------------------------------------------------------------------------------------
# Chaque variante a son caractère : appui du talon, de la pointe, à plat, ou qui racle.
CARACTERES=((1.,.55,.056,.5),(.8,.75,.040,.8),(.45,1.,.050,1.2),(1.,.40,.074,.6),(.7,.9,.024,.4),(.9,.6,.062,1.7))


def caractere(rng,i):
    talon,pointe,ecart,racle=CARACTERES[i%len(CARACTERES)]
    v=lambda x,d:x*float(np.exp(rng.normal(0.,d)))
    return v(talon,.18),v(pointe,.20),v(ecart,.20),v(racle,.35)


def sol_pierre(rng):
    """Dalle : elle ne sonne presque pas. Ce qu'on entend est le talon de cuir ferré, sec et bref."""
    k=float(np.exp(rng.normal(0.,.15)))
    y=[(rng.uniform(150.,205.),.55,.012),(k*415.,.85,.0075),(k*790.,1.,.0056),(k*1440.,.80,.0042),(k*2540.,.55,.0030),
       (k*4500.,.30,.0021),(k*7300.,.12,.0014)]
    return [(f*rng.uniform(.90,1.10),a*rng.uniform(.55,1.35),t) for f,a,t in y]


def sol_bois(rng,f):
    """Planche sur solives : elle fléchit, et le vide dessous répond."""
    y=[(rng.uniform(165.,215.),.60,.030)]
    for r,a in ((1.,.80),(1.58,.80),(2.24,.75),(3.05,.72),(4.2,.62),(5.9,.52),(8.3,.40),(12.1,.28),(18.5,.17)):
        y.append((f*r*rng.uniform(.95,1.05),a*rng.uniform(.45,1.4),.046*r**-.55*rng.uniform(.75,1.3)))
    return y


def pas_pierre(rng,i,lourd=0.):
    talon,pointe,ecart,racle=caractere(rng,i)
    s=.42+.25*lourd
    y=vide(s)
    t0=.004
    for quand,force,mou in ((t0,talon,1.),(t0+ecart,pointe*.8,1.9)):
        dur=(.0011+.0007*rng.random())*mou*(1.+.7*lourd)
        poser(y,resonner(choc(rng,dur,.5),sol_pierre(rng),.12),quand,force)
        poser(y,sourd(rng,rng.uniform(88.,118.)*(1.-.2*lourd),.018+.016*lourd,.22),quand,force*(.16+.16*lourd))
    e=cloche_de_temps(s,t0+.003,.010,.022+.03*lourd)+.8*racle*cloche_de_temps(s,t0+ecart,.012,.030+.05*lourd)
    # Sable pris sous la semelle, puis cuir qui racle la dalle.
    y+=grains(rng,e,1500.,1700.,6800.,(.0004,.0016))*.060*(.5+.7*racle)
    y+=souffle(rng,900.,4200.,e)*.035*racle
    return bande(y,None,9500.)


def pas_bois(rng,i,lourd=0.):
    talon,pointe,ecart,racle=caractere(rng,i)
    s=.55+.35*lourd
    y=vide(s)
    t0=.004
    f=plage(rng,80.,155.)*(1.-.12*lourd)
    modes=sol_bois(rng,f)
    for quand,force,mou in ((t0,talon,1.),(t0+ecart,pointe*.85,1.6)):
        # Talon et pointe ne touchent pas au même endroit : ils n'éveillent pas les mêmes modes.
        ici=[(g,a*rng.uniform(.45,1.2),t*(1.+.35*lourd)) for g,a,t in modes]
        poser(y,resonner(choc(rng,(.0011+.0009*rng.random())*mou*(1.+.5*lourd),.35),ici,s-.1),quand,force)
        clic=[(rng.uniform(1500.,2100.),.55,.0028),(rng.uniform(2700.,3700.),.30,.0019)]
        poser(y,resonner(choc(rng,.0010*mou,.6),clic,.06),quand,force*rng.uniform(.55,1.05))
    e=cloche_de_temps(s,t0+.004,.012,.030)+racle*cloche_de_temps(s,t0+ecart,.014,.040+.05*lourd)
    y+=souffle(rng,500.,3000.,e)*.030*racle
    y+=grains(rng,e,420.,1200.,5200.,(.0005,.0022))*.045*racle
    if i%5==3 or lourd:
        # La planche se plaint sous le poids.
        g=craquer(rng,rng.uniform(.10,.20),(45.,150.),[(f*r,a,.006) for r,a in ((3.2,1.),(5.9,.8),(10.4,.6),(17.,.3))])
        poser(y,g,t0+ecart*.7,.07+.07*lourd)
    return y


def pas_terre(rng,i,lourd=0.):
    talon,pointe,ecart,racle=caractere(rng,i)
    s=.46+.25*lourd
    y=vide(s)
    t0=.005
    for quand,force in ((t0,talon),(t0+ecart*1.15,pointe)):
        modes=[(rng.uniform(78.,112.),1.,.020+.012*lourd),(rng.uniform(165.,250.),.70,.011),
               (rng.uniform(330.,480.),.42,.006),(rng.uniform(700.,1000.),.16,.0032)]
        poser(y,resonner(choc(rng,(.0068+.004*rng.random())*(1.+.4*lourd),.8),modes,.2),quand,force)
    e=talon*cloche_de_temps(s,t0,.016,.028+.02*lourd)+(.7+.5*racle)*cloche_de_temps(s,t0+ecart*1.15,.020,.045+.04*lourd)
    # Terre qui se tasse, puis herbe froissée.
    y+=grains(rng,e,900.,380.,1900.,(.0010,.0060))*.080
    y+=grains(rng,e,1500.,2000.,6500.,(.0010,.0050))*.020*(.4+.9*racle)
    y+=souffle(rng,160.,800.,e)*.085
    return bande(y,None,7500.)


def pas_mouille(rng,i):
    """Eau seulement : cette couche s'ajoute au pas de la matière."""
    talon,pointe,ecart,racle=caractere(rng,i)
    s=.52
    y=vide(s)
    n=len(y)
    t0=.004
    vif=rng.uniform(.6,1.4)
    e=talon*cloche_de_temps(s,t0,.004,.016*vif)+pointe*cloche_de_temps(s,t0+ecart,.006,.026*vif)
    y+=souffle(rng,1300.,7800.,e)*.60
    y+=souffle(rng,260.,1100.,e)*.42
    # Gerbe qui retombe, bulles prises sous la semelle.
    y+=grains(rng,e+.45*cloche_de_temps(s,t0+.03,.03,.060*vif),2600.,2400.,9000.,(.0004,.0018),.7)*.085
    grave=plage(rng,520.,1250.)
    b=mono(N.bulles(n,rng,rng.uniform(220.,420.),grave,grave*4.5))
    y+=b/(np.abs(b).max()+1e-9)*cloche_de_temps(s,t0+.012,.016,.055*vif)*rng.uniform(.22,.45)
    if i%3!=1:
        # La semelle se décolle.
        t=t0+ecart+rng.uniform(.10,.15)
        f=np.linspace(rng.uniform(480.,640.),rng.uniform(1100.,1700.),n)
        y+=N._resonateur(rng.standard_normal(n),f,3.)*cloche_de_temps(s,t,.030,.020)*rng.uniform(.16,.34)
    return y


def pas_armure(rng,i):
    """Plaques et boucles tenues par du cuir : des chocs courts, étouffés, jamais une clochette."""
    s=.48
    y=vide(s)
    t=.004
    coups=int(rng.integers(3,6))
    for k in range(coups):
        f=plage(rng,1150.,2300.)
        modes=[(f*r*rng.uniform(.97,1.03),a*rng.uniform(.5,1.2),d*rng.uniform(.6,1.3))
               for r,a,d in ((1.,1.,.012),(1.47,.8,.010),(2.09,.75,.009),(2.83,.55,.007),(3.9,.40,.005),(5.3,.22,.0035))]
        poser(y,resonner(choc(rng,rng.uniform(.0005,.0012),.4),modes,.16),t,rng.uniform(.45,1.)*.82**k)
        t+=rng.uniform(.014,.060)*(1.+.25*k)
    e=cloche_de_temps(s,.004,.012,.055)
    # Mailles fines, puis sangle de cuir.
    y+=mono(N.semer(len(y),rng,300.*e,[N._petit_choc(rng,plage(rng,3000.,6800.),rng.uniform(.0012,.0035)) for _ in range(14)],
                    contraste=.5))*np.sqrt(e/e.max())*.8
    y+=souffle(rng,240.,900.,e)*.10
    g=craquer(rng,rng.uniform(.10,.18),(60.,170.),[(rng.uniform(420.,620.),1.,.003),(rng.uniform(900.,1300.),.8,.002),(2300.,.4,.0012)])
    poser(y,g,rng.uniform(.02,.06),.05)
    return bande(y,180.,8000.)


def reception(rng,i,sol):
    """Les deux pieds, presque ensemble, puis le corps qui s'amortit."""
    pas={'Pierre':pas_pierre,'Bois':pas_bois,'Terre':pas_terre}[sol]
    y=vide(.95)
    poser(y,pas(rng,4,1.),0.)
    poser(y,pas(rng,1+i,1.),(.014,.031,.022)[i%3]*rng.uniform(.9,1.1),.8)
    poser(y,sourd(rng,{'Pierre':74.,'Bois':66.,'Terre':58.}[sol]*rng.uniform(.93,1.07),.050,.5),.004,.26)
    if sol=='Bois':
        for k in range(3):poser(y,resonner(choc(rng,.002,.4),sol_bois(rng,plage(rng,120.,190.)),.3),.09+.055*k*rng.uniform(.8,1.3),.16*.6**k)
    e=cloche_de_temps(.95,.05,.03,.11)
    bas,haut={'Pierre':(1600.,7600.),'Bois':(1100.,4800.),'Terre':(420.,3000.)}[sol]
    y+=grains(rng,e,650.,bas,haut,(.0006,.0034))*.085
    return y


# Le port -----------------------------------------------------------------------------------------
def sous_tablier(x,rng):
    """Premières réflexions entre l'eau et les planches."""
    y=x.copy()
    for r,g in ((.0087,.42),(.0141,-.34),(.0203,.27),(.0312,-.19),(.0447,.13)):
        k=int(r*rng.uniform(.94,1.06)*SR)
        y[k:]+=g*bande(x,120.,2600.)[:-k]
    return y


def ressac_ponton(n,rng):
    """Petite houle entre des pieux : elle monte, claque dans l'ombre, puis s'égoutte."""
    y=np.zeros(n)
    monte=np.zeros(n)
    t=np.arange(n)/SR
    t0=-2.
    while t0<n/SR+2.:
        a=rng.uniform(.45,1.)
        large=rng.uniform(.75,1.25)
        monte+=a*np.exp(-((t-t0)/large)**2)
        for _ in range(int(rng.integers(1,5))):
            q=t0+rng.normal(.25,.55)
            if not 0.<q<n/SR-.9:continue
            # Une langue d'eau ferme une poche d'air contre le bois.
            f=plage(rng,150.,420.)
            m=int(.7*SR)
            k=np.arange(m)/SR
            c=souffle(rng,130.,1500.,np.minimum(1.,k/.006)*np.exp(-k/rng.uniform(.030,.075)))*.9
            c+=np.sin(2*np.pi*np.cumsum(f*(1.+rng.uniform(.25,.9)*np.minimum(k,.2)/.2))/SR)*np.exp(-k/rng.uniform(.028,.060))*np.minimum(1.,k/.005)*.55
            bl=mono(N.bulles(m,rng,rng.uniform(60.,190.),380.,2600.))
            c+=bl/(np.abs(bl).max()+1e-9)*np.exp(-k/.16)*np.minimum(1.,k/.03)*.45
            poser(y,c,q,a*rng.uniform(.25,1.)*.42)
        t0+=rng.uniform(1.7,3.6)
    y+=.34*N._bande(rng.standard_normal((n,1)),55.,240.)[:,0]*(.25+monte)
    clapot=mono(N.ruisseau(n,rng,debit=.12,profond=.7))
    y+=clapot/(clapot.std()+1e-9)*.052*(.45+.8*monte)
    return sous_tablier(y,rng)


def ressac_quai(n,rng):
    """Vagues courtes contre un mur : le choc sourd, la gerbe, l'eau qui redescend entre les pierres."""
    y=mono(N.ressac(n,rng,periode=6.4,loin=.35))
    y=y/y.std()*.085
    # Entre deux vagues, l'eau clapote encore au pied du mur.
    fond=mono(N.ruisseau(n,rng,debit=.30,profond=.6))
    y+=fond/fond.std()*.030*(1.+.4*B.bruit_lent(n,1.3,rng))
    y+=.9*souffle(rng,55.,260.,.05+.03*B.bruit_lent(n,2.1,rng))
    t0=rng.uniform(.5,2.)
    while t0<n/SR-1.5:
        a=rng.uniform(.4,1.)
        m=int(1.4*SR)
        k=np.arange(m)/SR
        c=souffle(rng,48.,190.,np.minimum(1.,k/.018)*np.exp(-k/.13))*3.2
        c+=souffle(rng,420.,5200.,np.minimum(1.,k/.05)*np.exp(-k/.24))*.42
        r=mono(N.ruisseau(m,rng,debit=.5,profond=.2))
        c+=r/(r.std()+1e-9)*np.minimum(1.,k/.35)*np.exp(-np.maximum(k-.35,0.)/.34)*.13
        poser(y,c*np.minimum(1.,(m-np.arange(m))/4800.),t0,a*.24)
        t0+=rng.uniform(2.6,5.6)
    return bande(y,38.,9500.)


def foyer(n,rng):
    return adoucir(mono(N.feu(n,rng,vif=.42)),7.)


def greement(n,rng):
    """Vent dans les haubans. Les tons suivent les notes du monde : ré et la."""
    force=.25+.75*N.rafales(n,rng,6.,1.1)
    y=.60*mono(N.vent(n,rng,force=force,grave=.55,aigu=1.5))
    y+=.26*mono(N.sifflement(n,rng,(69,74,81),force=force,qualite=22.))
    t0=rng.uniform(.5,2.)
    while t0<n/SR-.6:
        # Une drisse bat contre le mât, par petites séries, quand le vent force.
        f=plage(rng,520.,980.)
        e=float(force[int(t0*SR)])
        for k in range(int(rng.integers(2,7))):
            c=resonner(choc(rng,.0016,.4),[(f*r*rng.uniform(.99,1.01),a,d) for r,a,d in ((1.,1.,.020),(2.6,.6,.011),(5.1,.3,.006))],.16)
            poser(y,c,t0,.34*e**2*rng.uniform(.35,1.))
            t0+=rng.uniform(.13,.42)
        t0+=rng.uniform(1.2,5.)
    return y


def cordage(rng):
    """Chanvre tendu : large, mat, fibreux."""
    f=plage(rng,300.,520.)
    return [(f,1.,.0028),(f*2.1,.9,.0016),(f*3.7,.7,.0011),(f*6.9,.45,.0007)]


def bois_corde(rng,i):
    s=(.9,1.4,.6,1.9,1.1)[i%5]*rng.uniform(.9,1.15)
    if i%2:x=craquer(rng,s,(16.,plage(rng,60.,130.)),cordage(rng),.75,.0019,1.)
    else:
        f=plage(rng,150.,290.)
        x=craquer(rng,s,(11.,plage(rng,46.,95.)),[(f,1.,.012),(f*2.7,1.,.0065),(f*4.9,.85,.0042),(f*8.3,.6,.0028),(f*13.,.32,.0018)],.10)
    y=vide(s+.7)
    poser(y,x,.0)
    # Le bois lâche d'un coup, en fin d'effort.
    if i%3!=1:poser(y,resonner(choc(rng,.0032,.5),sol_bois(rng,plage(rng,95.,170.)),.45),s*rng.uniform(.55,.95),rng.uniform(.35,.8))
    return bande(y,70.,6000.)


def amarre(rng,i):
    y=vide(2.9)
    poser(y,craquer(rng,rng.uniform(.8,1.5),(14.,plage(rng,50.,110.)),cordage(rng),.75,.0021,1.),.0,.55)
    t=rng.uniform(.75,1.25)
    for k in range(1+(i%3!=0)):
        f=plage(rng,62.,98.)
        coque=[(f*r*rng.uniform(.97,1.03),a,d) for r,a,d in ((1.,1.,.115),(1.71,.8,.075),(2.6,.7,.050),(3.9,.55,.032),(6.4,.38,.018),(10.3,.20,.010))]
        poser(y,resonner(choc(rng,.0052,.5),coque,.8),t,1.5*.62**k)
        t+=rng.uniform(.32,.75)
    if i%4 in (1,2):
        # Poulie : un cliquetis de bois et de fer.
        t=rng.uniform(.1,.6)
        for k in range(int(rng.integers(3,7))):
            f=plage(rng,900.,1700.)
            poser(y,resonner(choc(rng,.0011,.4),[(f,1.,.014),(f*2.4,.6,.008),(f*4.7,.3,.004)],.12),t,.30*rng.uniform(.4,1.))
            t+=rng.uniform(.05,.12)
    # L'eau que la coque repousse.
    b=mono(N.ruisseau(len(y),rng,debit=.15,profond=.7))
    k=np.arange(len(y))/SR
    y+=b/(b.std()+1e-9)*np.exp(-((k-1.5)/.5)**2)*.035
    y[-9600:]*=B.fondu(9600)[::-1]
    return bande(y,42.,7000.)


def lanterne(rng,i):
    y=vide(1.5)
    t=.004
    f=(410.,560.,350.,640.,480.,720.,380.,520.)[i%8]*rng.uniform(.95,1.05)
    for k in range(1+i%3):
        # Aller, puis retour : la charnière ne chante pas pareil dans les deux sens.
        d=rng.uniform(.13,.32)
        poser(y,grincer(rng,d,f*(1.,.84,.93)[k]),t,.30*.72**k)
        t+=d+rng.uniform(.10,.24)
    if i%2:
        g=plage(rng,1700.,2900.)
        poser(y,resonner(choc(rng,.0009,.3),[(g,1.,.030),(g*1.83,.6,.020),(g*2.91,.35,.012),(g*4.3,.18,.007)],.4),rng.uniform(.12,.5),.45)
    y[-7200:]*=B.fondu(7200)[::-1]
    return bande(y,250.,8000.)


def goutte(rng,i):
    """Du bord du toit : dans la flaque, deux fois sur trois ; sinon sur la pierre nue."""
    f=540.*2.**(((i*7)%10)*.24)*rng.uniform(.97,1.03)
    x=vide(.40)
    poser(x,mono(N.goutte(rng,f*.94,f*1.06)),0.,1. if i%3!=2 else .22)
    if i%3==2:poser(x,resonner(choc(rng,.0006,.8),[(plage(rng,900.,2900.),1.,.0034),(plage(rng,3000.,4800.),.7,.0020)],.05),.004,.55)
    # Les éclats retombent autour.
    for _ in range(int(rng.integers(1,4))):
        poser(x,mono(N.goutte(rng,f*1.7,f*3.2)),rng.uniform(.05,.16),rng.uniform(.06,.20))
    return x


def cloche(rng,i):
    """Bronze du phare, en ré. Le port ne connaît pas encore la tierce."""
    nuance=(.90,.97,.84)[i%3]
    x=mono(S.cloche(62.,10.,nuance,rng,tierce=False,tenue=13.))
    # Éclat du bronze sous le battant : des modes hauts et brefs, choisis loin de toute tierce.
    haut=[(293.66*r*(1.+rng.normal(0.,.002)),a,t) for r,a,t in ((6.7,1.,.30),(8.1,.9,.24),(9.1,.7,.19),(11.9,.6,.14),(13.4,.42,.10),(16.3,.28,.07))]
    e=resonner(choc(rng,.0008,.2),haut,1.6)
    poser(x,e/(np.abs(e).max()+1e-9),0.,.30*nuance**3*np.abs(x).max())
    # Le battant touche un peu plus haut ou plus bas : le timbre change, la note reste.
    return B.filtrer(x[:,None],B.filtre('plateau_haut',900.,.7,(4.,6.,2.)[i%3]),B.filtre('haut',90.))[:,0]


# Le Primordial -----------------------------------------------------------------------------------
def harmoniques(x,force=2.6):
    """Rend un grave audible sur de petites enceintes : l'oreille reconstruit la note depuis ses harmoniques."""
    c=x/(np.abs(x).max()+1e-9)
    y=np.tanh(force*c+.45)-math.tanh(.45)
    return bande(y,72.,340.,2)


def au_loin(x):
    """L'air mange l'aigu, et le pas arrive sans bord net."""
    y=bande(x,22.,620.)
    y[:3600]*=B.fondu(3600)
    return y


def tremblement(rng,s,debut,tenue):
    """Vitres, lanternes et vaisselle, très loin."""
    e=cloche_de_temps(s,debut,.35,tenue)
    k=np.arange(len(e))/SR
    e=e*(.5+.5*np.sin(2*np.pi*rng.uniform(8.,11.)*k))**2
    return mono(N.semer(len(e),rng,60.*e,[N._petit_choc(rng,plage(rng,1100.,3400.),rng.uniform(.004,.012)) for _ in range(12)],contraste=.9))


def primordial_pas(rng,i):
    x=mono(N.pas_de_titan(rng,lourd=(1.,1.25,.85)[i%3],loin=.75))
    s=len(x)/SR
    x=x/(np.abs(x).max()+1e-9)
    y=.9*x+harmoniques(x)
    # La carapace répond après le sol.
    y+=.30*np.concatenate([np.zeros(int(.42*SR)),harmoniques(x,1.6)[:-int(.42*SR)]])
    y=au_loin(y)+.030*tremblement(rng,s,.5,.9)
    y[-int(1.2*SR):]*=B.fondu(int(1.2*SR))[::-1]
    return y


def primordial_arret(rng,i):
    """Le dernier pas, plus lourd. La masse s'affaisse en râlant, les choses se calment, et rien ne suit."""
    s=13.
    y=vide(s)
    k=np.arange(len(y))/SR
    x=mono(N.pas_de_titan(rng,lourd=1.45,loin=.70))
    x=x/(np.abs(x).max()+1e-9)
    poser(y,au_loin(x+.75*harmoniques(x)),0.)
    # Affaissement : une note qui descend d'une quinte et ralentit, sans jamais retomber sur un pas.
    f=26.+20.*np.exp(-np.maximum(k-1.1,0.)/2.6)
    ph=2*np.pi*np.cumsum(f)/SR
    e=np.where(k<1.1,0.,np.minimum(1.,(k-1.1)/1.3)*np.exp(-np.maximum(k-2.4,0.)/2.1))
    vie=1.+.35*B.bruit_lent(len(y),.55,rng)
    note=(np.sin(ph)+.55*np.sin(2*ph+.4)+.42*np.sin(3*ph+1.1)+.26*np.sin(4*ph)+.16*np.sin(5*ph+.7)+.09*np.sin(7*ph))*e*vie
    y+=.34*note
    y+=.70*souffle(rng,42.,210.,e*vie)
    y+=.040*tremblement(rng,s,.6,1.6)
    # Poussière de pierre, puis le silence.
    y+=.05*grains(rng,cloche_de_temps(s,2.2,.8,1.5),130.,700.,3600.,(.0012,.0060))
    y*=np.where(k<8.,1.,np.maximum(0.,1.-(k-8.)/4.)**2)
    return bande(y,20.,None)


FABRIQUE={
    'Pas_Pierre':pas_pierre,'Pas_Bois':pas_bois,'Pas_Terre':pas_terre,'Pas_Mouille':pas_mouille,'Pas_Armure':pas_armure,
    'Reception_Pierre':lambda r,i:reception(r,i,'Pierre'),'Reception_Bois':lambda r,i:reception(r,i,'Bois'),
    'Reception_Terre':lambda r,i:reception(r,i,'Terre'),
    'Ressac_Ponton':ressac_ponton,'Ressac_Quai':ressac_quai,'Foyer':foyer,'Greement':greement,
    'Bois_Corde':bois_corde,'Amarre':amarre,'Lanterne':lanterne,'Goutte':goutte,'Cloche':cloche,
    'Primordial_Pas':primordial_pas,'Primordial_Arret':primordial_arret,
}


# Enregistrements reçus ---------------------------------------------------------------------------
def fiches_recues(dossier):
    """Fiches du dossier reçu, par nom de fichier. Sans licence reconnue, un son n'entre pas.

    Un son fait de plusieurs prises superposées demande une licence reconnue pour chacune.
    """
    catalogue=Path(dossier)/'catalogue.json'
    if not catalogue.is_file():return {}
    sons=json.loads(catalogue.read_text(encoding='utf-8'))['sons']
    return {f['fichier']:f for f in sons if not f.get('ia_generative')
            and all(p.get('licence') in LICENCES for p in (f,*f.get('couches',())))}


def choisir_recus(nom,dossier,fiches):
    """Fichiers reçus pour ce son, ou liste vide s'il en manque trop pour faire toutes les variantes."""
    k,debut=BANQUE[nom],RECUS.get(nom)
    series=[[asset(nom,i)+'.wav' for i in range(k)]]
    if debut:series.append([debut+'.wav'] if k==1 else [f'{debut}_{i+1:02d}.wav' for i in range(k)])
    for noms in series:
        bons=[n for n in noms if n in fiches and (Path(dossier)/n).is_file()
              and empreinte(Path(dossier)/n)==fiches[n].get('sha256_son')]
        if len(bons)>=math.ceil(k/2):return bons
    return []


def recu(nom,i,dossier,bons):
    """Un enregistrement mis en mono et en 48 kHz. Une variante manquante vient d'une autre, lue un peu plus vite."""
    import soundfile
    x,sr=soundfile.read(str(Path(dossier)/bons[i%len(bons)]),dtype='float64',always_2d=True)
    x=B.reechantillonner(x.mean(1),sr*(1. if i<len(bons) else 1.07))
    return bande(x,32.,None)


# Finition ----------------------------------------------------------------------------------------
def finir(nom,x):
    """Retire le continu, ferme les bords, met au niveau convenu sans dépasser la crête."""
    x=x-x.mean() if nom in BOUCLES else x.copy()
    if nom not in BOUCLES:
        x[:48]*=B.fondu(48)
        # La fin est coupée là où plus rien ne s'entend, puis fondue.
        fort=np.flatnonzero(np.abs(x)>np.abs(x).max()*10**(-66/20))
        x=x[:min(len(x),int(fort[-1])+int(.03*SR))]
        w=min(len(x)//3,int(.030*SR))
        x[-w:]*=B.fondu(w)[::-1]
    sonie=Q.sonie(x) if nom in BOUCLES else niveau(x)
    x=x*10.**((CIBLES[nom]-sonie)/20.)
    trop=Q.crete_vraie(x)-CRETE
    return x*10.**(-trop/20.) if trop>0. else x


def rendre(nom,i,recus=None,fiches=None):
    """Un son fini, et ce dont il est fait."""
    bons=choisir_recus(nom,recus,fiches) if recus else []
    if bons:x=recu(nom,i,recus,bons)
    else:
        # Une clé par son : ajouter ou retirer une variante ne change pas les autres.
        rng=B.hasard('orea','astra',nom,i)
        x=FABRIQUE[nom](int((DUREES[nom]+FONDU)*SR),rng) if nom in BOUCLES else FABRIQUE[nom](rng,i)
    if nom in BOUCLES:x=N.boucler(np.stack([x,x],1),FONDU)[:,0]
    return finir(nom,x),bons


def ecrire(chemin,x,cle):
    """WAV mono 16 bits, avec un bruit de quantification triangulaire tiré de la clé."""
    rng=B.hasard('orea','bruit',cle)
    d=rng.random(len(x))-rng.random(len(x))
    q=np.clip(np.round(x*32767.+d),-32768,32767).astype('<i2')
    with wave.open(str(chemin),'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(q.tobytes())


def controler(chemin):
    """Format réel d'un fichier : canaux, octets par valeur, cadence et durée."""
    with wave.open(str(chemin),'rb') as w:
        return w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()/w.getframerate()


def empreinte(chemin):
    """Empreinte du son seul, sans l'enveloppe du fichier.

    Un dossier partagé peut ajouter au WAV un certificat d'origine (C2PA) : le fichier change, pas le son.
    """
    with wave.open(str(chemin),'rb') as w:return hashlib.sha256(w.readframes(-1)).hexdigest()


# Fiches ------------------------------------------------------------------------------------------
def fiche(nom,i,chemin,date,original=None):
    """Ligne de sources.json, au même format que les séquences déjà inscrites. L'empreinte est celle du son."""
    base={'id':asset(nom,i),'author':'AELYRA','url':'tools/orea_01/editor/astra_synthese.py',
          'license':'Tous droits réservés, projet AELYRA. Aucun enregistrement ni contenu tiers.','date':date,
          'usage':'son du jeu, '+('boucle' if nom in BOUCLES else 'coup isolé'),
          'method':METHODES[nom.partition('_')[0]]+'. Calcul seul, sans modèle génératif.'}
    if original:
        base.update(author=original['auteur'],url=original['page'],license=original['licence'],
                    method='enregistrement reçu, mis en mono, au niveau'+(' et en boucle' if nom in BOUCLES else ''),
                    original_sha256=original.get('sha256_original') or original.get('sha256'))
        # Les autres enregistrements superposés au premier ont aussi un auteur.
        autres={p['page']:dict(author=p['auteur'],url=p['page'],license=p['licence'],original_sha256=p['sha256_original'])
                for p in original.get('couches',()) if p['page']!=original['page']}
        if autres:base['layers']=list(autres.values())
    return {**base,'duration_s':round(controler(chemin)[3],3),'sha256_son':empreinte(chemin)}


def inscrire(chemin,fiches):
    """Remplace les lignes des sons dans sources.json et garde toutes les autres."""
    chemin=Path(chemin)
    donnees=json.loads(chemin.read_text(encoding='utf-8'))
    ids={f['id'] for f in fiches}
    connus={asset(n,i) for n,k in BANQUE.items() for i in range(k)}
    garde=[s for s in donnees['sources'] if s['id'] not in ids and not (s['id'].startswith('S_Astra_') and s['id'] not in connus)]
    donnees['sources']=garde+fiches
    chemin.write_text(json.dumps(donnees,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


# Montage d'écoute --------------------------------------------------------------------------------
def montage(dossier):
    """Une courte scène qui essaie tous les sons, avec les volumes du jeu. Rend le son et le déroulé."""
    from orea_sons import ALLURES,force_de_reception,force_du_pas
    lire=lambda n:np.frombuffer(wave.open(str(Path(dossier)/n),'rb').readframes(-1),'<i2')/32768.
    y=np.zeros((80*SR,2))
    rng=B.hasard('orea','montage')
    deroule=[]
    t=.6
    def jouer(nom,i,quand,g,p=0.):
        x=lire(asset(nom,i)+'.wav')
        a=(p+1.)*np.pi/4
        for c,k in ((0,np.cos(a)),(1,np.sin(a))):
            piste=y[:,c]
            poser(piste,x,quand,g*k*2**.5)
    def marche(titre,sol,voie,pas,vitesse=430.,mouille=0.):
        nonlocal t
        deroule.append((t,titre))
        poids,_,plaques=ALLURES[voie]
        tirage=rng.permutation(BANQUE[sol])
        eau,fer=rng.permutation(BANQUE['Pas_Mouille']),rng.permutation(BANQUE['Pas_Armure'])
        for k in range(pas):
            f=force_du_pas(vitesse,20.+rng.uniform(-4.,4.),poids)
            p=.12*(-1)**k
            jouer(sol,int(tirage[k%len(tirage)]),t,f,p)
            if mouille:jouer('Pas_Mouille',int(eau[k%len(eau)]),t,f*mouille,p)
            if plaques:jouer('Pas_Armure',int(fer[k%len(fer)]),t,f*plaques,p)
            t+=.335+rng.uniform(-.012,.012)
        t+=.45
    marche('Pierre, héros sans armure','Pas_Pierre','Yin',10)
    marche('Pierre, héros en armure','Pas_Pierre','Kwang',9)
    marche('Bois','Pas_Bois','Kwang',10)
    marche('Terre et herbe','Pas_Terre','Yin',10)
    marche('Pierre mouillée','Pas_Pierre','Yin',10,mouille=.9)
    deroule.append((t,'Réceptions de saut : pierre, bois, terre'))
    for nom in ('Reception_Pierre','Reception_Bois','Reception_Terre'):
        jouer(nom,0,t,force_de_reception(700.,1.))
        t+=1.15
    port=t
    deroule.append((t,'Le port : ressac, foyer, gréement, bois, amarres, lanternes, gouttes'))
    for nom,g,p in (('Ressac_Ponton',.9,-.4),('Ressac_Quai',.45,.6),('Foyer',.55,.35),('Greement',.6,-.7)):
        x=lire(asset(nom)+'.wav')[:int(23*SR)].copy()
        x[:SR]*=B.fondu(SR)
        x[-2*SR:]*=B.fondu(2*SR)[::-1]
        a=(p+1.)*np.pi/4
        poser(y[:,0],x,t,g*np.cos(a)*2**.5)
        poser(y[:,1],x,t,g*np.sin(a)*2**.5)
    for quand,nom,i,g,p in ((2.,'Bois_Corde',0,.7,-.6),(4.2,'Lanterne',1,.6,.5),(6.,'Amarre',1,.8,-.3),(8.3,'Bois_Corde',1,.7,.7),
                            (10.2,'Goutte',0,.7,.2),(10.9,'Goutte',1,.6,.4),(11.5,'Goutte',2,.7,.1),(12.6,'Lanterne',2,.6,-.5),
                            (13.8,'Amarre',2,.8,.4),(16.,'Bois_Corde',4,.7,-.2)):jouer(nom,i,port+quand,g,p)
    deroule.append((port+17.,'Cloche, deux coups : la brume arrive'))
    jouer('Cloche',0,port+17.,.7,.3)
    jouer('Cloche',1,port+19.7,.7,.3)
    t=port+25.
    deroule.append((t,'Le Primordial marche, puis s’arrête'))
    jouer('Primordial_Pas',0,t,.7)
    jouer('Primordial_Pas',1,t+4.,.7)
    jouer('Primordial_Arret',0,t+8.,.7)
    y=y[:int((t+20.)*SR)] if (t+20.)*SR<len(y) else y
    y*=10.**(7./20.)      # écoute au casque : sept décibels de plus que dans le jeu
    trop=Q.crete_vraie(y)+1.
    return (y*10.**(-trop/20.) if trop>0. else y),deroule


def main(args=None):
    p=argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--moteur',required=True,help='dossier qui contient moteur/')
    p.add_argument('--sortie',required=True)
    p.add_argument('--recus',help='dossier des enregistrements reçus, avec son catalogue.json')
    p.add_argument('--seul',nargs='*',choices=BANQUE)
    p.add_argument('--fiches',help='sources.json à mettre à jour')
    p.add_argument('--date',default='2026-12-30')
    p.add_argument('--montage',action='store_true')
    a=p.parse_args(args)
    if np is None:raise SystemExit('numpy et scipy sont nécessaires')
    brancher(a.moteur)
    sortie=Path(a.sortie)
    sortie.mkdir(parents=True,exist_ok=True)
    recus=a.recus if a.recus and Path(a.recus).is_dir() else None
    connues=fiches_recues(recus) if recus else {}
    fiches=[]
    for nom,i,fichier in plan(a.seul):
        x,bons=rendre(nom,i,recus,connues)
        ecrire(sortie/fichier,x,fichier)
        fiches.append(fiche(nom,i,sortie/fichier,a.date,connues[bons[i%len(bons)]] if bons else None))
        print(f'{fichier:32s} {len(x)/SR:6.2f} s  {"reçu" if bons else "calculé"}',flush=True)
    if not a.seul:
        # Lu par l'import : il refuse un son dont l'empreinte a changé.
        (sortie/'Sons.json').write_text(json.dumps({f['id']:f['sha256_son'] for f in fiches},indent=1)+'\n',encoding='utf-8')
    if a.fiches:inscrire(a.fiches,fiches)
    if a.montage:
        import subprocess
        y,deroule=montage(sortie)
        q=(np.clip(y,-1,1)*32767.).astype('<i2')
        subprocess.run(['ffmpeg','-y','-loglevel','error','-f','s16le','-ar',str(SR),'-ac','2','-i','-','-b:a','192k',
                        str(sortie/'Ecoute-pas-et-port.mp3')],input=q.tobytes(),check=True)
        (sortie/'Ecoute-pas-et-port.txt').write_text(''.join(f'{int(t)//60}:{int(t)%60:02d}  {n}\n' for t,n in deroule),encoding='utf-8')


if __name__=='__main__':main()
