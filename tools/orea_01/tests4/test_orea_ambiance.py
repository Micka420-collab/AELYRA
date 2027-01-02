"""Effets légers du port : formules des matériaux exécutées pour de vrai, maillages, pose et conduite en jeu.

Les formules HLSL sont relues dans le fichier de l'éditeur et calculées ici par un petit interprète. Un essai qui
passe parle donc du texte envoyé à Unreal, et non d'une copie en Python. Ce n'est pas une image du jeu.
"""
import json
import math
import random
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'editor'))
import astra_ambiance as ed
import orea_ambiance as jeu
from orea_ciel import PROFILES
from orea_rules import HOUSES
from orea_sons import Air


# Interprète HLSL -----------------------------------------------------------------------------------
class Vec:
    """Vecteur HLSL : opérations composante par composante et lectures comme .xy ou .rgb."""
    __slots__=('c',)
    rangs={}
    def __init__(self,*c):self.c=c
    def __getattr__(self,k):
        rangs=Vec.rangs.get(k)
        if rangs is None:
            rangs=Vec.rangs[k]=['xyzw'.find(q) if q in 'xyzw' else 'rgba'.find(q) for q in k]
        if min(rangs)<0 or max(rangs)>=len(self.c):raise AttributeError(k)
        pris=[self.c[i] for i in rangs]
        return pris[0] if len(pris)==1 else Vec(*pris)
    def _avec(self,o,f):
        if isinstance(o,Vec):
            if len(o.c)!=len(self.c):raise TypeError('tailles différentes')
            return Vec(*(f(a,b) for a,b in zip(self.c,o.c)))
        return Vec(*(f(a,o) for a in self.c))
    def __add__(s,o):return s._avec(o,lambda a,b:a+b)
    def __sub__(s,o):return s._avec(o,lambda a,b:a-b)
    def __mul__(s,o):return s._avec(o,lambda a,b:a*b)
    def __truediv__(s,o):return s._avec(o,lambda a,b:a/b)
    def __rsub__(s,o):return s._avec(o,lambda a,b:b-a)
    def __rtruediv__(s,o):return s._avec(o,lambda a,b:b/a)
    def __neg__(s):return Vec(*(-a for a in s.c))
    __radd__,__rmul__=__add__,__mul__


def partout(f):
    """Applique une fonction de nombres à des vecteurs, les nombres seuls étant répétés."""
    def g(*a):
        for v in a:
            if v.__class__ is Vec:break
        else:return f(*a)
        n=max(len(v.c) for v in a if isinstance(v,Vec))
        return Vec(*(f(*(v.c[i] if isinstance(v,Vec) else v for v in a)) for i in range(n)))
    return g


def constructeur(n):
    def f(*a):
        plat=[c for v in a for c in (v.c if isinstance(v,Vec) else (v,))]
        if len(plat)!=n:raise TypeError(f'float{n} reçoit {len(plat)} composantes')
        return Vec(*plat)
    return f


def racine(v):
    if v<0.:raise ValueError('racine d’un nombre négatif')
    return math.sqrt(v)


borne=lambda v:min(1.,max(0.,v))
scalaire=lambda a,b:sum(x*y for x,y in zip(a.c,b.c))
norme=lambda a:math.sqrt(scalaire(a,a))
def lisse(a,b,v):
    t=borne((v-a)/(b-a))
    return t*t*(3.-2.*t)


FONCTIONS=dict(float2=constructeur(2),float3=constructeur(3),float4=constructeur(4),
               sin=partout(math.sin),cos=partout(math.cos),exp=partout(math.exp),sqrt=partout(racine),
               abs=partout(abs),floor=partout(math.floor),frac=partout(lambda v:v-math.floor(v)),
               fmod=partout(math.fmod),clamp=partout(lambda v,a,b:min(b,max(a,v))),min=partout(min),max=partout(max),saturate=partout(borne),
               lerp=partout(lambda a,b,t:a+(b-a)*t),step=partout(lambda a,v:float(v>=a)),smoothstep=partout(lisse),
               Texture2DSampleLevel=lambda texture,lecteur,uv,niveau:texture(uv),
               dot=scalaire,length=norme,normalize=lambda a:a/norme(a),
               cross=lambda a,b:Vec(a.c[1]*b.c[2]-a.c[2]*b.c[1],a.c[2]*b.c[0]-a.c[0]*b.c[2],a.c[0]*b.c[1]-a.c[1]*b.c[0]))


def traduire(texte):
    """Du HLSL en ligne droite vers Python : déclarations, affectations et un seul retour."""
    lignes=[]
    for ligne in filter(None,(l.strip() for l in texte.replace('\n',' ').split(';'))):
        ligne=re.sub(r'^float[234]?\s+(?=\w+\s*=)','',ligne)
        if ligne.startswith('return '):ligne='_rendu='+ligne[7:]
        lignes.append(ligne)
    return compile('\n'.join(lignes),'formule','exec')


# Un quai d'essai relevé comme le vrai : pavé à SOL, étal de 90 cm, auvent à 2,6 m, et la mer sans rien à toucher.
# Leurs bords tombent entre deux points du relevé.
AUVENT=(-15700.,-15200.,175.,525.,ed.SOL+260.)
ETAL=(-16400.,-16100.,0.,162.5,ed.SOL+90.)
MER=1837.5


def hauteur(x,y):
    if y>MER:return None
    for x0,x1,y0,y1,z in (AUVENT,ETAL):
        if x0<x<x1 and y0<y<y1:return z
    return ed.SOL


class Relief:
    """Lit les octets que l'éditeur envoie à Unreal, comme la carte graphique : au plus proche, sans moyenne."""
    def __init__(self):
        (x0,y0,_),_=ed.ZONE
        self.large,self.haut=ed.trame()
        pas=ed.PAS_ABRI
        self.octets=ed.abri([hauteur(x0+(i+.5)*pas,y0+(j+.5)*pas) for j in range(self.haut) for i in range(self.large)])
    def __call__(self,uv):
        i,j=(min(n-1,max(0,math.floor(v*n))) for v,n in zip(uv.c,(self.large,self.haut)))
        k=4*(j*self.large+i)
        return Vec(*(o/255. for o in self.octets[k:k+4]))


RELIEF=Relief()
_codes={}


def calculer(nom,sortie,**valeurs):
    code=_codes.setdefault((nom,sortie),traduire(ed.formule(nom,sortie)))
    ici={k:valeurs[k] for k in ed.entrees(nom,sortie)}
    if 'Abri' in ici:ici['AbriSampler']=None
    exec(code,dict(FONCTIONS,__builtins__={}),ici)
    return ici['_rendu']


COINS=((0.,0.),(1.,0.),(1.,1.),(0.,1.))


class Carte:
    """Une carte d'un effet à un instant : ses quatre coins en cm et ce que le pixel reçoit."""
    def __init__(self,nom,ligne,pivot,camera,temps,**reglages):
        x,y,z,g,k=ligne
        self.nom,self.ancre=nom,Vec(*(a+b for a,b in zip(pivot,(x,y,z))))
        v=dict(ed.EFFETS[nom]['nombres'],**{c:Vec(*q,1.) for c,q in ed.EFFETS[nom]['couleurs'].items()})
        v.update(C=Vec(*camera),T=temps,G=Vec(g,k),Abri=RELIEF,**reglages)
        self.valeurs=v
        self.sommet(1)
        self.etat=calculer(nom,'etat',**v)
        self.alpha=self.etat.x
        self._coins=None
    def sommet(self,i):
        a,b=COINS[i]
        w=self.ancre+Vec((a*2.-1.)*ed.DEMI,0.,(1.-b*2.)*ed.DEMI)
        self.valeurs.update(UV=Vec(a,b),W=w)
        return w
    @property
    def coins(self):
        if self._coins is None:self._coins=[self.sommet(i)+calculer(self.nom,'mouvement',**self.valeurs) for i in range(4)]
        return self._coins
    @property
    def centre(self):return (self.coins[0]+self.coins[2])*.5
    @property
    def largeur(self):return norme(self.coins[1]-self.coins[0])
    @property
    def hauteur(self):return norme(self.coins[3]-self.coins[0])
    def pixel(self,u,v,fond=1e6,ici=100.):
        return calculer(self.nom,'alpha',**dict(self.valeurs,UV=Vec(u,v),E=self.etat,Fond=fond,Ici=ici))


def scene(nom,camera,temps,toits=None,un_sur=1,**reglages):
    pivot,lignes=ed.cartes(nom,toits)
    reglages={'Force':1.,**reglages}
    return [Carte(nom,l,pivot,camera,temps,**reglages) for l in lignes[::un_sur]]


# Points de vue : dans l'allée, au garde-corps, près d'un foyer, et loin au-dessus du port.
VUES={'Brume':((-15600.,-200.,7970.),(-18300.,1600.,7970.),(-15100.,400.,9500.)),
      'Embruns':((-15100.,1500.,7970.),(-18000.,1100.,7990.)),
      'Braises':((20.,320.,80.),(-160.,60.,40.)),
      'Poussiere':((-15600.,-200.,7970.),(-14200.,-60.,8100.)),
      'Gouttes':((-15600.,100.,7970.),(-14300.,1000.,7970.)),
      'Pluie':((-15900.,300.,7970.),(-18400.,1700.,8100.),(-11800.,-900.,7900.)),
      'Eclats':((-15900.,300.,7970.),(-18400.,1700.,8100.),(-11800.,-900.,7900.)),
      'Pas':((200.,250.,140.),(-60.,-90.,300.))}
INSTANTS=(3.37,58.23,401.7)
# Une carte sur sept suffit là où la même formule en anime des centaines.
PART={'Pluie':13,'Eclats':9}
CAS={'Pas':[dict(Age=age,Eau=eau,Force=f) for age in (0.,.06,.19,.41,.69) for eau in (0.,1.) for f in (.3,1.)]}


class Formules(unittest.TestCase):
    def test_rien_ne_sort_des_bornes(self):
        """Unreal cache un maillage d'après ses bornes de départ : l'effet doit y tenir en entier."""
        for nom in ed.EFFETS:
            bas,haut=ed.bornes(ed.sommets(nom)[0])
            pivot=ed.cartes(nom)[0]
            for camera in VUES[nom]:
                for temps in INSTANTS:
                    for r in CAS.get(nom,[dict(Vent=v) if nom in ('Embruns','Pluie') else {} for v in (0.,1.)]):
                        for c in scene(nom,camera,temps,un_sur=PART.get(nom,1),**r):
                            self.assertTrue(0.<=c.alpha<=1.,(nom,c.alpha))
                            if c.alpha<=.003:continue
                            for p in c.coins:
                                for i in range(3):
                                    self.assertTrue(bas[i]-1.<=p.c[i]-pivot[i]<=haut[i]+1.,
                                                    (nom,camera,temps,r,'xyz'[i],p.c[i]-pivot[i],bas[i],haut[i]))

    def test_force_nulle_ne_remplit_aucun_pixel(self):
        for nom in ed.EFFETS:
            for c in scene(nom,VUES[nom][0],5.,un_sur=PART.get(nom,1),Force=0.,**({'Age':.1} if nom=='Pas' else {})):
                self.assertEqual(c.alpha,0.)
                self.assertLess(c.largeur+c.hauteur,1e-6)
                self.assertLess(norme(c.centre-c.ancre),1e-6)

    def test_les_deux_cartes_bornes_restent_invisibles(self):
        for nom in ed.EFFETS:
            for temps in INSTANTS:
                for c in scene(nom,VUES[nom][0],temps,**({'Age':.1,'Eau':1.} if nom=='Pas' else {}))[-2:]:
                    self.assertEqual((c.alpha,round(c.largeur,6)),(0.,0.))

    def test_chaque_effet_se_voit(self):
        for nom in ed.EFFETS:
            vus=max(sum(c.alpha>.02 for c in scene(nom,VUES[nom][0],t,**(CAS['Pas'][5] if nom=='Pas' else {})))
                    for t in INSTANTS)
            self.assertGreaterEqual(vus,{'Brume':12,'Embruns':12,'Braises':6,'Poussiere':6,'Gouttes':20,'Pas':6,'Pluie':600,
                                         'Eclats':120}[nom],nom)

    def test_la_densite_retire_des_cartes(self):
        for nom in ('Brume','Embruns','Braises','Poussiere','Gouttes','Pluie','Eclats'):
            compte=lambda d:sum(c.alpha>.004 for t in INSTANTS
                                for c in scene(nom,VUES[nom][0],t,un_sur=PART.get(nom,1),Densite=d))
            plein,demi,rien=compte(1.),compte(.5),compte(0.)
            self.assertLess(demi,.8*plein,nom)
            self.assertGreater(demi,.2*plein,nom)
            self.assertLessEqual(rien,1,nom)

    def test_la_carte_fait_face_a_la_camera(self):
        camera=VUES['Brume'][0]
        for c in scene('Brume',camera,7.):
            if c.alpha<.01:continue
            a,b=c.coins[1]-c.coins[0],c.coins[3]-c.coins[0]
            vue=c.centre-Vec(*camera)
            vue=vue/norme(vue)
            self.assertLess(abs(scalaire(a,vue))/norme(a),.01)
            self.assertLess(abs(scalaire(b,vue))/norme(b),.01)
            self.assertGreater(c.coins[0].z,c.coins[3].z,'le haut de l’image reste en haut')

    def test_camera_a_la_verticale(self):
        for c in scene('Pas',(0.,0.,500.),0.,Age=.1,Eau=0.):
            self.assertTrue(all(math.isfinite(v) for p in c.coins for v in p.c))

    def test_brume_reste_basse_et_hors_des_maisons(self):
        for camera in VUES['Brume']:
            for t in INSTANTS:
                for c in scene('Brume',camera,t):
                    if c.alpha<=0.:continue
                    self.assertLess(c.centre.z-ed.SOL,100.)
                    self.assertTrue(-820.<=c.centre.y<=1730. and -18450.<=c.centre.x<=-11750.)

    def test_brume_s_efface_devant_la_camera(self):
        """Traverser un banc ne doit jamais remplir l'écran d'un coup."""
        proches=0
        for i in range(24):
            camera=(-15600.+33.*i,300.,7900.)
            for c in scene('Brume',camera,20.+.3*i):
                if c.alpha>0.:self.assertGreater(norme(c.centre-Vec(*camera)),169.)
                proches+=c.alpha==0.
        self.assertGreater(proches,0)

    def test_mouvement_continu(self):
        """D'une image à l'autre, une carte visible glisse. Elle ne saute que si elle est éteinte."""
        for nom,vite in (('Brume',12.),('Embruns',16.),('Braises',6.),('Poussiere',3.),('Gouttes',16.)):
            avant=None
            for i in range(100):
                ici=scene(nom,VUES[nom][0],30.+i/60.,un_sur=7)
                if avant:
                    for a,b in zip(avant,ici):
                        if min(a.alpha,b.alpha)>.05:self.assertLess(norme(a.centre-b.centre),vite,nom)
                avant=ici

    def test_les_embruns_montent_plus_haut_par_grand_vent(self):
        sommet=lambda v:max(c.centre.z for t in range(26) for c in scene('Embruns',VUES['Embruns'][0],t*.5,un_sur=2,Vent=v)
                            if c.alpha>.05)
        calme,tempete=sommet(.1),sommet(1.)
        self.assertGreater(tempete,calme+40.)
        # Ils passent la main courante, à 1,4 m du sol, sans jamais devenir un geyser.
        self.assertGreater(tempete,ed.SOL+110.)
        self.assertLess(tempete,ed.SOL+320.)

    def test_une_vague_court_le_long_du_quai(self):
        """Les pieux sont frappés l'un après l'autre, d'ouest en est, à la même vitesse. Rien ne jaillit partout."""
        _,lignes=ed.cartes('Embruns')
        pieux=[lignes[i:i+13] for i in range(0,len(lignes)-2,13)]
        self.assertEqual((len(pieux),{len({l[4] for l in p}) for p in pieux}),(15,{1}))
        def coup(p,debut):
            """Premier instant où la gerbe d'un pieu se voit."""
            x=ed.cartes('Embruns')[0][0]+p[0][0]
            for i in range(80):
                for l in p:
                    c=Carte('Embruns',l,ed.cartes('Embruns')[0],(x,1300.,7970.),debut+i*.1,Force=1.,Vent=1.)
                    if c.alpha>.1:return debut+i*.1
        a=coup(pieux[2],7.2*(2+pieux[2][0][4])-.2)
        b=coup(pieux[4],a-.3)
        self.assertAlmostEqual((b-a)%7.2,((pieux[4][0][4]-pieux[2][0][4])*7.2)%7.2,delta=.31)
        self.assertGreater((b-a)%7.2,1.5)

    def test_goutte_enfle_tombe_puis_fait_un_anneau(self):
        toits=[(-15600.,300.,8040.,2.25)]
        etapes=[]
        for i in range(600):
            c=scene('Gouttes',(-15600.,700.,7950.),i/60.,toits)[0]
            if c.alpha<.05:continue
            chute=8040.-c.centre.z
            self.assertLess(chute,225.1)
            if c.etat.y==1.:
                etapes.append('anneau')
                self.assertAlmostEqual(c.coins[0].z,c.coins[2].z,2)
                self.assertAlmostEqual(chute,224.2,1)
            else:etapes.append('bord' if chute<.1 else 'chute')
        suite=[e for e,p in zip(etapes,[None]+etapes) if e!=p]
        self.assertIn('bord,chute,anneau',','.join(suite))
        self.assertEqual({a+b for a,b in zip(suite,suite[1:])},{'bordchute','chuteanneau','anneaubord'})

    def test_braises_refroidissent_en_montant(self):
        for t in INSTANTS:
            for c in scene('Braises',VUES['Braises'][0],t):
                if c.alpha<=.01:continue
                self.assertLess(c.centre.z,125.)
                self.assertTrue(abs(c.centre.x)<55. and abs(c.centre.y)<40.)
        chaud=calculer('Braises','couleur',E=Vec(1.,1.,0.,0.))
        froid=calculer('Braises','couleur',E=Vec(1.,0.,0.,0.))
        self.assertGreater(chaud.x,3.*froid.x)
        self.assertGreater(chaud.y/chaud.x,3.*froid.y/froid.x)

    def test_poussiere_suit_les_rayons(self):
        """Les grains brillent dans des colonnes penchées comme le soleil, pas partout."""
        c=scene('Poussiere',VUES['Poussiere'][0],4.)
        self.assertTrue(any(q.alpha==0. for q in c[:-2]) and any(q.alpha>.05 for q in c))
        def eclaire(x,y,z,s):
            v=dict(C=Vec(x-90.,y,z),T=0.,G=Vec(.5,.5),UV=Vec(.5,.5),W=Vec(x,y,z),Force=1.,Densite=1.,Soleil=Vec(*s,1.))
            return calculer('Poussiere','etat',**v).x
        # Un même grain se rallume ailleurs quand le soleil change : la direction compte vraiment.
        change=sum(abs(eclaire(-15600.+40.*i,-225.,8050.,(.5,.4,-.77))-eclaire(-15600.+40.*i,-225.,8050.,(-.6,.1,-.79)))>.05
                   for i in range(-20,21))
        self.assertGreater(change,5)

    def test_soleil_rasant_ne_casse_pas_les_colonnes(self):
        for s in ((1.,0.,0.),(.7,.7,.1),(0.,0.,-1.)):
            for c in scene('Poussiere',VUES['Poussiere'][0],4.,Soleil=Vec(*s,1.)):
                self.assertTrue(all(math.isfinite(v) for v in c.etat.c))

    def test_pas_eau_ou_poussiere(self):
        vue=VUES['Pas'][0]
        eau=scene('Pas',vue,0.,Age=.12,Eau=1.)
        sec=scene('Pas',vue,0.,Age=.12,Eau=0.)
        self.assertGreater(eau[0].alpha,.1)
        self.assertEqual(sec[0].alpha,0.,'pas d’anneau d’eau sur un sol sec')
        taille=lambda l:sum(c.largeur for c in l[1:-2])/11.
        self.assertLess(taille(eau),2.)
        self.assertGreater(taille(sec),6.)
        self.assertGreater(max(c.centre.z for c in eau),max(c.centre.z for c in sec)-6.)
        tours=sorted(math.atan2(c.centre.y,c.centre.x) for c in sec[1:-2])
        ecarts=[b-a for a,b in zip(tours,tours[1:]+[tours[0]+2*math.pi])]
        self.assertLess(max(ecarts),1.1,'le nuage s’ouvre tout autour du pied')
        for e in (0.,1.):
            self.assertTrue(all(c.alpha<.02 for c in scene('Pas',vue,0.,Age=ed.DUREE,Eau=e)))
            self.assertTrue(all(c.alpha==0. for c in scene('Pas',vue,0.,Age=9.,Eau=e)))

    def test_la_pluie_s_arrete_sur_les_toits(self):
        """Sous l'auvent, pas un filet. Au-dessus et tout autour, il pleut. Sur la mer aussi."""
        x0,x1,y0,y1,z=AUVENT
        sous=dessus=mer=0
        for t,vent in zip(INSTANTS,(0.,1.,.5)):
            for camera in ((-15450.,350.,7950.),(-15450.,1900.,7950.)):
                for c in scene('Pluie',camera,t,un_sur=2,Vent=vent):
                    if c.alpha<=0.:continue
                    p,sol=c.centre,hauteur(c.centre.x,c.centre.y)
                    if sol:self.assertGreaterEqual(p.z,sol-.1)
                    couvert=x0<p.x<x1 and y0<p.y<y1
                    sous+=couvert and p.z<z-.1
                    dessus+=couvert and p.z>z
                    mer+=p.y>MER and p.z<ed.SOL
        self.assertEqual(sous,0)
        self.assertGreater(dessus,5)
        self.assertGreater(mer,5)

    def test_hors_du_releve_il_pleut_quand_meme(self):
        x1=ed.ZONE[1][0]
        dehors=[c for c in scene('Pluie',(x1+300.,0.,7970.),3.37) if c.alpha>.01 and c.centre.x>x1]
        self.assertGreater(len(dehors),100)

    def test_des_filets_d_un_pixel(self):
        """En 1920 de large et 90 degrés, un filet fait un à deux pixels. Plus loin il pâlit, il ne grossit pas."""
        camera=(-16900.,-300.,7970.)
        vus=[c for t in INSTANTS for c in scene('Pluie',camera,t,un_sur=4)
             if c.alpha>.004 and c.valeurs['G'].y==0. and norme(c.centre-Vec(*camera))>90.]
        self.assertGreater(len(vus),300)
        for c in vus:
            d=norme(c.centre-Vec(*camera))
            pixels=c.largeur*960./d
            self.assertTrue(1.1<pixels<2.9,(d,pixels))
            self.assertLess(c.alpha,.63)
        loin=[c.alpha for c in vus if norme(c.centre-Vec(*camera))>480.]
        self.assertGreater(len(loin),40)
        self.assertLess(max(loin),.56)
        nappes=[c for c in scene('Pluie',camera,3.37) if c.alpha>.004 and c.valeurs['G'].y==1.]
        for c in nappes:
            d=norme(c.centre-Vec(*camera))
            self.assertGreater(d,399.,'une nappe ne passe jamais devant la caméra')
            self.assertTrue(1.1<2.*c.etat.w*c.largeur/7.*960./d<1.3)
        # Une soixantaine de traits épais avant ; plusieurs milliers de fins maintenant.
        self.assertGreater(len(nappes)*14,5000)

    def test_la_pluie_penche_avec_le_vent(self):
        """Le filet s'étire dans le sens où il tombe, et le vent du large le pousse vers la ville, au nord."""
        for vent,bas,haut in ((0.,.03,.07),(1.,.25,.35)):
            for a,b in zip(*(scene('Pluie',VUES['Pluie'][0],9.+i/240.,un_sur=3,Vent=vent) for i in (0,1))):
                if min(a.alpha,b.alpha)<.02 or a.valeurs['G'].y:continue
                v=b.centre-a.centre
                self.assertTrue(7.<-v.z*2.4<10.01,'sept à dix mètres par seconde')
                self.assertTrue(bas<math.hypot(v.x,v.y)/-v.z<haut)
                self.assertLess(v.y,0.)
                fil=a.coins[3]-a.coins[0]
                cote=a.coins[1]-a.coins[0]
                self.assertLess(abs(scalaire(cote,v)),.02*norme(cote)*norme(v))
                self.assertGreater(scalaire(fil,v),.97*norme(fil)*norme(v))

    def test_la_pluie_ne_retombe_pas_au_meme_endroit(self):
        camera=VUES['Pluie'][0]
        _,lignes=ed.cartes('Pluie')
        lieux=set()
        for i in range(40):
            c=Carte('Pluie',lignes[0],ed.cartes('Pluie')[0],camera,5.+i*.9,Force=1.,Vent=.4)
            lieu=self.brut(c)
            lieux.add((round(lieu.x/40.),round(lieu.y/40.)))
        self.assertGreater(len(lieux),25)

    def brut(self,c):
        """Centre d'une carte avant que la transparence ne la replie."""
        ici=dict(c.valeurs,AbriSampler=None)
        exec(traduire(ed.TETE.replace('@DEMI',repr(ed.DEMI))+ed.formule(c.nom,'etat').split('float reel=step(G.x,1.5);')[1]),
             dict(FONCTIONS,__builtins__={}),ici)
        return ici['P']

    def test_les_eclats_naissent_ou_l_eau_touche(self):
        """Sur le pavé, l'étal et le dessus de l'auvent. Ni dans l'air, ni au bord d'un objet, ni sous un toit."""
        lieux=dict(pave=0,etal=0,auvent=0)
        for camera in ((-15450.,350.,7960.),(-16250.,300.,7990.)):
            for t in INSTANTS:
                for c in scene('Eclats',camera,t):
                    if c.alpha<=.003:continue
                    x,y=c.centre.x,c.centre.y
                    pose=hauteur(x,y)
                    self.assertIsNotNone(pose,'rien sur la mer, dont la hauteur change')
                    bas=min(p.z for p in c.coins)
                    self.assertTrue(-.1<=bas-pose<=1.3,(bas,pose))
                    for dx,dy in ((-6.2,0.),(6.2,0.),(0.,-6.2),(0.,6.2)):
                        self.assertLess(abs((hauteur(x+dx,y+dy) or 0.)-pose),ed.PLAT,'au bord de quelque chose')
                    lieux['pave' if pose==ed.SOL else 'etal' if pose==ETAL[4] else 'auvent']+=1
        self.assertGreater(lieux['pave'],300)
        self.assertGreater(min(lieux.values()),3,lieux)

    def test_un_eclat_reste_ou_il_est_ne(self):
        """La caméra avance : les gouttes déjà tombées ne la suivent pas."""
        a=scene('Eclats',(-16000.,300.,7990.),20.)
        b=scene('Eclats',(-15960.,310.,7990.),20.01)
        communs=[(p,q) for p,q in zip(a,b) if min(p.alpha,q.alpha)>.01 and p.etat.w<=q.etat.w]
        self.assertGreater(len(communs),100)
        for p,q in communs:
            self.assertLess(math.hypot(p.centre.x-q.centre.x,p.centre.y-q.centre.y),.01)

    def test_aucun_nom_declare_deux_fois(self):
        """Unreal refuse une seconde déclaration, ou pire, la lit comme une autre variable."""
        for nom in ed.EFFETS:
            for sortie in ('mouvement','etat','alpha','couleur'):
                noms=re.findall(r'\bfloat[234]?\s+(\w+)\s*=',ed.formule(nom,sortie))
                self.assertEqual(len(noms),len(set(noms)),(nom,sortie))
                self.assertFalse(set(noms)&{*ed.entrees(nom,sortie)},(nom,sortie,'masque une entrée'))

    def test_bord_des_cartes_transparent(self):
        for nom in ed.EFFETS:
            cartes=[c for t in INSTANTS for c in scene(nom,VUES[nom][0],t,**(dict(Age=.12) if nom=='Pas' else {}))
                    if c.alpha>.02]
            # Un filet de chaque sorte, puis assez d'anneaux et de gerbes à tous les âges.
            for c in cartes[:60 if nom in ('Pluie','Eclats') else 1]:
                for i in range(9):
                    for u,v in ((i/8.,0.),(i/8.,1.),(0.,i/8.),(1.,i/8.)):self.assertEqual(c.pixel(u,v),0.,nom)
            self.assertGreater(max(c.pixel(.1*i,.1*j) for c in cartes[:4] for i in range(11) for j in range(11)),0.,nom)

    def test_fondu_contre_le_decor(self):
        for nom,e in ed.EFFETS.items():
            if not e['profondeur']:continue
            c=next(c for t in INSTANTS for c in scene(nom,VUES[nom][0],t) if c.alpha>.05 and c.etat.y<1.)
            self.assertEqual(c.pixel(.5,.5,fond=100.,ici=100.),0.)
            self.assertLess(c.pixel(.5,.5,fond=110.,ici=100.),.5*c.pixel(.5,.5,fond=900.,ici=100.))

    def test_texte_accepte_par_unreal(self):
        """Pas d'accent ni de commentaire dans le HLSL, une seule sortie, et des entrées toutes déclarées."""
        for nom,e in ed.EFFETS.items():
            for sortie in ('mouvement','etat','alpha','couleur'):
                f=ed.formule(nom,sortie)
                self.assertTrue(f.isascii(),(nom,sortie))
                self.assertEqual((f.count('return '),f.count('//'),f.count('(')-f.count(')')),(1,0,0),(nom,sortie))
                self.assertTrue(ed.entrees(nom,sortie),(nom,sortie))
            self.assertEqual({k for s in ('mouvement','etat','alpha','couleur') for k in ed.entrees(nom,s)}
                             &{*e['nombres'],*e['couleurs']},{*e['nombres'],*e['couleurs']},nom)
            self.assertEqual('Fond' in ed.entrees(nom,'alpha'),e['profondeur'])


# Maillages -----------------------------------------------------------------------------------------
def lire_glb(octets):
    magie,version,total=struct.unpack_from('<III',octets)
    assert (magie,version,total)==(0x46546C67,2,len(octets))
    n,genre=struct.unpack_from('<II',octets,12)
    assert genre==0x4E4F534A and n%4==0
    doc=json.loads(octets[20:20+n])
    m,genre=struct.unpack_from('<II',octets,20+n)
    corps=octets[28+n:]
    assert genre==0x004E4942 and m==len(corps)==doc['buffers'][0]['byteLength']
    def acces(i):
        a=doc['accessors'][i]
        v=doc['bufferViews'][a['bufferView']]
        k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        l=struct.unpack_from('<%d%s'%(a['count']*k,{5126:'f',5123:'H'}[a['componentType']]),corps,v['byteOffset'])
        return [l[j:j+k] for j in range(0,len(l),k)]
    return doc,acces


def lire_png(octets):
    """Largeur, hauteur et octets d'une image sans perte, chaque bloc contrôlé."""
    assert octets[:8]==b'\x89PNG\r\n\x1a\n'
    k,blocs=8,{}
    while k<len(octets):
        n,nom=struct.unpack_from('>I4s',octets,k)
        corps=octets[k+8:k+8+n]
        assert zlib.crc32(nom+corps)==struct.unpack_from('>I',octets,k+8+n)[0]
        blocs[nom]=corps
        k+=12+n
    large,haut,profondeur,genre=struct.unpack_from('>2I2B',blocs[b'IHDR'])
    assert (profondeur,genre)==(8,6)
    brut=zlib.decompress(blocs[b'IDAT'])
    pas=4*large+1
    assert len(brut)==pas*haut and not any(brut[::pas])
    return large,haut,b''.join(brut[i*pas+1:(i+1)*pas] for i in range(haut))


class Releve(unittest.TestCase):
    """Ce que la pluie peut toucher, du tracé jusqu'à l'octet lu par la carte graphique."""
    def lu(self,x,y):
        (x0,y0,z0),(x1,y1,z1)=ed.ZONE
        t=RELIEF(Vec((x-x0)/(x1-x0),(y-y0)/(y1-y0)))
        return z0+(t.x*65280.+t.y*255.)*(z1-z0)/65535.,t.z

    def test_hauteur_au_millimetre(self):
        for x,y in ((-15450.,300.),(-16250.,80.),(-14000.,0.),(-15701.,300.),(-15699.,300.)):
            self.assertAlmostEqual(self.lu(x,y)[0],hauteur(x,y),delta=.05)
        self.assertEqual(self.lu(-15000.,2000.),(ed.ZONE[0][2],0.),'rien à toucher sur la mer')

    def test_plat_au_milieu_pas_au_bord(self):
        self.assertEqual([self.lu(x,300.)[1] for x in (-15450.,-15694.,-15706.,-15800.)],[1.,0.,0.,1.])
        # Une rampe douce est plate, un escalier ne l'est pas.
        with patch.object(ed,'ZONE',((0.,0.,0.),(50.,37.5,100.))):
            self.assertEqual(ed.trame(),(4,3))
            plat=lambda pente:ed.abri([pente*i for _ in range(3) for i in range(4)])[4*5+2]
            self.assertEqual((plat(2.),plat(17.)),(255,0))

    def test_hors_de_portee(self):
        """Un toit au-dessus du plafond, ou un fond sous le plancher, reste dans les octets."""
        with patch.object(ed,'ZONE',((0.,0.,0.),(25.,12.5,100.))):
            self.assertEqual(ed.abri([500.,-500.]),b'\xff\xff\0\xff\0\0\0\xff')

    def test_image_relue(self):
        octets=bytes(random.Random(4).randrange(256) for _ in range(4*7*5))
        self.assertEqual(lire_png(ed.png(7,5,octets)),(7,5,octets))

    def test_le_pave_reste_sec_sous_un_toit(self):
        """Ronds et flaques s'arrêtent au bord de l'auvent, en un fondu d'un carreau du relevé."""
        code=traduire(ed.remplir(ed.A_DECOUVERT))
        def ouvert(x,y,z=ed.SOL):
            ici=dict(W=Vec(x,y,z),Abri=RELIEF,AbriSampler=None)
            exec(code,dict(FONCTIONS,__builtins__={}),ici)
            return ici['_rendu']
        x0,x1,y0,y1,toit=AUVENT
        milieu=(y0+y1)/2.
        self.assertEqual([ouvert((x0+x1)/2.,milieu),ouvert(x0+20.,milieu),ouvert((x0+x1)/2.,y1-20.)],[0.]*3)
        for p in ((x0-20.,milieu),(x1+20.,milieu),((x0+x1)/2.,y1+20.),(-15600.,-222.),(-15000.,MER+50.),(-25000.,0.),(-15000.,9000.)):
            self.assertAlmostEqual(ouvert(*p),1.,msg=p)
        # Le dessus de l'auvent est sous le ciel, le dessous d'un étal ne l'est pas.
        self.assertAlmostEqual(ouvert((x0+x1)/2.,milieu,toit),1.)
        self.assertEqual(ouvert((ETAL[0]+ETAL[1])/2.,80.),0.)
        bord=[ouvert(x0-20.+i,milieu) for i in range(41)]
        self.assertEqual(bord,sorted(bord,reverse=True))
        entre=[v for v in bord if .001<v<.999]
        self.assertTrue(8<=len(entre)<=14,len(entre))
        self.assertTrue(all(abs(a-b)<.1 for a,b in zip(bord,bord[1:])),'pas de marche nette')


    def test_l_eau_reste_dans_les_joints(self):
        """Trempé ou sec, le pavé est celui d'avant ; entre les deux, le dessus sèche d'abord, les joints en dernier."""
        code=traduire(ed.PELLICULE)
        def eau(reste,x=-15000.,y=0.,nz=1.,r=1.,g=.5,ouvert=1.):
            ici=dict(W=Vec(x,y,ed.SOL),Carte=Vec(r,g,0.),N=Vec(0.,0.,nz),Mouille=.19+.81*reste,Ouvert=ouvert)
            exec(code,dict(FONCTIONS,__builtins__={}),ici)
            return ici['_rendu'].x,ici['_rendu'].y
        points=[(-15000.+37.*i,-400.+53.*j) for i in range(12) for j in range(12)]
        def avant(reste,x,y,ouvert):
            a,b=x*.014,y*.014
            t=math.sin(a+math.sin(2.53*b))*math.cos(b-.3*math.cos(a*1.13))+.16*math.cos(a*3.+b*7.)
            return min(1.,(.19+.81*reste*(.25+.75*ouvert))*(.16+.72*lisse(-.30,.42,t)))
        for x,y in points:
            for reste in (0.,1.):
                for ouvert in (0.,1.):
                    for v in eau(reste,x,y,ouvert=ouvert):self.assertAlmostEqual(v,avant(reste,x,y,ouvert),places=6)
        for x,y in points:
            suite=[eau(k/40.,x,y) for k in range(41)]
            self.assertEqual(suite,sorted(suite),'en séchant, rien ne remouille')
            self.assertTrue(all(f>=b for b,f in suite),'la pierre reste foncée après avoir cessé de briller')
            sec,mi,plein=(eau(k,x,y)[0] for k in (0.,.45,1.))
            bord=[eau(k,x,y,nz=.85)[0] for k in (0.,.45,1.)]
            part=lambda a,b,c:(b-a)/(c-a)
            self.assertGreaterEqual(part(*bord)+1e-9,part(sec,mi,plein))
            self.assertGreater(part(*bord),.95,'à mi-séchage, le bord du joint est encore plein')
            self.assertEqual(eau(.45,x,y,nz=0.),eau(.45,x,y),'un mur ne retient pas l’eau')
        secs=sum(part(*(eau(k,x,y)[0] for k in (0.,.45,1.)))<.1 for x,y in points)
        self.assertTrue(.15*len(points)<secs<.75*len(points),f'{secs} dessus de dalle secs sur {len(points)}')


class Maillages(unittest.TestCase):
    def test_fichier_relu(self):
        for nom in ed.EFFETS:
            pos,uv0,uv1=ed.sommets(nom)
            doc,acces=lire_glb(ed.glb('SM_'+nom,pos,uv0,uv1))
            p=doc['meshes'][0]['primitives'][0]
            lus=acces(p['attributes']['POSITION'])
            # Unreal remet les axes dans l'ordre est, sud, haut et repasse en centimètres.
            for a,(x,y,z) in zip(pos,lus):
                for v,w in zip(a,(x*100.,z*100.,y*100.)):self.assertAlmostEqual(v,w,2)
            self.assertEqual([tuple(v) for v in acces(p['attributes']['TEXCOORD_0'])],uv0)
            self.assertEqual([tuple(v) for v in acces(p['attributes']['TEXCOORD_1'])],uv1)
            a=doc['accessors'][p['attributes']['POSITION']]
            for i in range(3):
                self.assertEqual((a['min'][i],a['max'][i]),(min(v[i] for v in lus),max(v[i] for v in lus)))
            indices=[v[0] for v in acces(p['indices'])]
            self.assertEqual((len(indices),max(indices)),(len(pos)//4*6,len(pos)-1))
            self.assertTrue(all(v['byteOffset']%4==0 for v in doc['bufferViews']))

    def test_tirages_exacts_en_demi_precision(self):
        """Unreal range les UV sur 16 bits par défaut : un tirage arrondi bougerait les quatre coins autrement."""
        for nom in ed.EFFETS:
            for g,k in ed.sommets(nom)[2]:
                self.assertEqual(struct.unpack('<2e',struct.pack('<2e',g,k)),(g,k),nom)

    def test_construction_reproductible_et_legere(self):
        total=0
        for nom in ed.EFFETS:
            self.assertEqual(ed.sommets(nom),ed.sommets(nom))
            total+=len(ed.sommets(nom)[0])//2*{'Braises':3,'Pas':ed.RESERVE}.get(nom,1)
        # Dont 6 400 triangles de pluie, cachés par temps sec.
        self.assertLess(total,8500)
        self.assertLess(total-sum(len(ed.sommets(n)[0])//2 for n in ('Pluie','Eclats')),2000)

    def test_plan_de_pose(self):
        acteurs=ed.plan()
        noms=[a for a,*_ in acteurs]
        self.assertEqual((len(noms),len(set(noms))),(18,18))
        attendus={jeu.etiquette(n) for n in ('Brume','Embruns','Poussiere','Gouttes','Pluie','Eclats')}
        attendus|={jeu.etiquette('Braises_'+k) for k in jeu.FOYERS}|{jeu.etiquette('Pas',i) for i in range(jeu.RESERVE)}
        attendus|={jeu.etiquette('Nappe',i) for i in range(jeu.NAPPES)}
        self.assertEqual(set(noms),attendus)
        self.assertFalse(set(noms)&{'Ambiance_'+k for k in HOUSES},'les lampes gardent leurs étiquettes')
        self.assertEqual((set(ed.FOYERS),ed.DUREE,ed.RESERVE),(set(jeu.FOYERS),jeu.DUREE,jeu.RESERVE))
        self.assertEqual(ed.plan({'MaisonSauge':(1.,2.,3.)})[8][2],(1.,2.,3.))

    def test_gouttes_au_bord_des_toits(self):
        for x,y,z,h in ed.bords_de_repli():
            proche=min(math.hypot(x-a,y-b)-math.hypot(c,d) for a,b,_,c,d,*_ in ed.TOITS.values())
            self.assertLess(proche,1.)
            self.assertTrue(1.<h<4. and z-100.*h>7750.)


# Éditeur simulé ------------------------------------------------------------------------------------
class Bidon:
    """Objet Unreal minimal : propriétés écrites et relues, le reste échoue."""
    def __init__(self,**p):self.__dict__['p']=p
    def set_editor_property(self,k,v):self.p[k]=v
    def get_editor_property(self,k):return self.p[k]
    def modify(self):pass


class Brouillard(Bidon):
    def set_editor_property(self,k,v):
        if k not in ('radial_fog_extinction','height_fog_extinction','height_fog_falloff','height_fog_offset',
                     'fog_phase_g','fog_albedo'):raise Exception('Propriété inconnue '+k)
        super().set_editor_property(k,v)


class Editeur:
    """Ce que construire() et poser() demandent à Unreal, avec un importateur qui relit vraiment le .glb."""
    def __init__(self,dossier,carte='/Game/Orea/L_Quai'):
        self.dossier,self.carte,self.jeu=Path(dossier),carte,False
        self.assets,self.acteurs,self.sauves,self.avis=dict(),[],[],[]
        self.retourner=self.lumiere=False
        self.casse=self.range=''
        # Ce qui surplombe le quai : acteur, rectangle, niveau, collision. La vue de dessus voit tout, un tracé
        # seulement ce qui a une collision.
        self.objets,self.vues,self.aveugle=[],[],False
        e=self
        class Vector(N):
            def __init__(s,x=0.,y=0.,z=0.):super().__init__(x=x,y=y,z=z)
            def to_tuple(s):return s.x,s.y,s.z
        class StaticMesh(Bidon):
            def get_path_name(s):return s.chemin
            def get_name(s):return s.chemin.split('/')[-1]
            def get_num_triangles(s,_):return len(s.indices)//3
            def get_bounds(s):
                bas,haut=ed.bornes(s.pos)
                return N(origin=Vector(*((a+b)/2 for a,b in zip(bas,haut))),
                         box_extent=Vector(*((b-a)/2 for a,b in zip(bas,haut))))
            def get_static_mesh_description(s,_):
                i=lambda k:k.p['id_value']
                return N(get_vertex_instance_count=lambda:len(s.pos),get_vertex_instance_vertex=lambda k:k,
                         get_vertex_position=lambda k:Vector(*s.pos[i(k)]),
                         get_vertex_instance_uv=lambda k,n:N(x=s.uv[n][i(k)][0],y=s.uv[n][i(k)][1]))
            def set_material(s,i,m):s.p['materiau']=m
        class Texture2D(Bidon):
            def get_path_name(s):return s.chemin
            def get_name(s):return s.chemin.split('/')[-1]
            def blueprint_get_size_x(s):return s.image[0]
            def blueprint_get_size_y(s):return s.image[1]
        class Material(Bidon):
            def get_path_name(s):return s.chemin
            def get_name(s):return s.chemin.split('/')[-1]
        class Composant(Bidon):
            def set_mobility(s,v):s.p['mobilite']=v
            def set_static_mesh(s,m):s.p['maillage']=m
            def set_collision_profile_name(s,n):s.p['collision']=n
            def set_cast_shadow(s,v):s.p['ombre']=v
        class StaticMeshActor(Bidon):
            def __init__(s,lieu):
                super().__init__(tags=[])
                s.lieu,s.nom,s.static_mesh_component=lieu,'',Composant()
            @property
            def tags(s):return s.p['tags']
            def get_actor_label(s):return s.nom
            def set_actor_label(s,n):s.nom=n
            def set_folder_path(s,_):pass
            def set_actor_enable_collision(s,v):s.p['solide']=v
            def set_actor_location_and_rotation(s,l,r,*_):s.lieu,s.p['rotation']=l,r
            def set_actor_scale3d(s,v):s.p['echelle']=v
            def set_actor_hidden_in_game(s,v):s.p['cache']=v
            def get_editor_property(s,k):return s.p.get('cache',False) if k=='hidden' else s.p[k]
        class Pawn(StaticMeshActor):pass
        class LocalFogVolume(StaticMeshActor):
            """Un volume du moteur : les seuls réglages que la documentation de la 5.9 lui donne."""
            def __init__(s,lieu):
                super().__init__(lieu)
                s.brume=Brouillard()
            def get_component_by_class(s,c):return s.brume if c=='LocalFogVolumeComponent' else None
        class SceneCapture2D(StaticMeshActor):
            def __init__(s,lieu):
                super().__init__(lieu)
                s.capture_component2d=s.vue=Bidon(caches=[],prises=0)
                s.vue.__dict__.update(hide_actor_components=lambda a,_:s.vue.p['caches'].append(a),
                                      capture_scene=lambda:s.vue.p.update(prises=s.vue.p['prises']+1))
                e.vues.append(s)
        def dessus(x,y,haut,bas,ecartes,solide):
            """Le plus haut niveau rencontré en descendant, et l'acteur qui le porte."""
            trouves=[(z,a) for a,(x0,x1,y0,y1),z,dur in e.objets
                     if a not in ecartes and (dur or not solide) and x0<x<x1 and y0<y<y1 and bas<z<haut]
            if y<MER and bas<ed.SOL<haut:trouves.append((ed.SOL,None))
            return max(trouves,key=lambda t:t[0],default=None)
        def lire(_m,image,_x,_y,large,haut,_n):
            vue=e.vues[-1]
            c=vue.vue.p
            assert c['texture_target'] is image and c['prises'] and c['ortho_width']==large*ed.PAS_ABRI
            rendu=[]
            for k in range(large*haut):
                x=vue.lieu.x+(k%large+.5-large/2)*ed.PAS_ABRI
                y=vue.lieu.y+(k//large+.5-haut/2)*ed.PAS_ABRI
                t=None if e.aveugle else dessus(x,y,vue.lieu.z,-1e9,c['caches'],False)
                rendu.append(N(r=vue.lieu.z-t[0] if t else 65504.))
            return rendu
        class Acteurs:
            def get_all_level_actors(_):return list(e.acteurs)
            def spawn_actor_from_class(_,classe,lieu,_r):
                e.acteurs.append(classe(lieu))
                return e.acteurs[-1]
            def destroy_actor(_,a):e.acteurs.remove(a)
        class Maillage:
            def get_lod_build_settings(_,m,__):return m.p['reglages']
            def set_lod_build_settings(_,m,__,b):
                if b.p['generate_lightmap_u_vs']:m.uv[1]=[(0.,0.)]*len(m.pos)
            def get_nanite_settings(_,m):return m.p['nanite_settings']
            def set_nanite_settings(_,m,n,__):m.p['nanite_settings']=n
            def get_num_uv_channels(_,m,__):return len(m.uv)
        def importer(taches):
            for t in taches:
                if t.p['filename'].endswith('.png'):
                    m=Texture2D()
                    m.image=lire_png(Path(t.p['filename']).read_bytes())
                    m.chemin=t.p['destination_path']+'/'+e.range+t.p['destination_name']
                    t.p['imported_object_paths']=[m.chemin+'.'+t.p['destination_name']]
                    e.assets[m.chemin]=m
                    continue
                doc,acces=lire_glb(Path(t.p['filename']).read_bytes())
                p=doc['meshes'][0]['primitives'][0]
                m=StaticMesh(reglages=Bidon(generate_lightmap_u_vs=True),nanite_settings=Bidon(enabled=True))
                m.chemin=t.p['destination_path']+'/'+e.range+t.p['destination_name']
                t.p['imported_object_paths']=[m.chemin+'.'+t.p['destination_name']]
                m.pos=[(x*100.,z*100.,y*100.) for x,y,z in acces(p['attributes']['POSITION'])]
                m.uv=[acces(p['attributes']['TEXCOORD_0']),acces(p['attributes']['TEXCOORD_1'])]
                if e.retourner:m.uv[0]=[(a,1.-b) for a,b in m.uv[0]]
                m.indices=acces(p['indices'])
                e.assets[m.chemin]=m
        def creer(nom,chemin,_classe,_fabrique):
            m=Material()
            m.chemin=chemin+'/'+nom
            m.noeuds,m.sorties=[],{}
            e.assets[m.chemin]=m
            return m
        class Edition:
            def delete_all_material_expressions(_,m):m.noeuds,m.sorties=[],{}
            def create_material_expression(_,m,classe,x,y):
                m.noeuds.append(Bidon(classe=classe,liens={}))
                return m.noeuds[-1]
            def connect_material_expressions(_,a,sortie,b,entree):
                noms=[k.p['input_name'] for k in b.p.get('inputs',[])]
                if noms and entree not in noms:return False
                b.p['liens'][entree]=a
                return True
            def connect_material_property(_,f,_s,prop):
                f_materiau=next(m for m in e.assets.values() if f in getattr(m,'noeuds',()))
                f_materiau.sorties[prop]=f
                return True
            def recompile_material(_,m):pass
            def get_statistics(_,m):
                complet=all(set(f.p['liens'])=={k.p['input_name'] for k in f.p['inputs']} for f in m.noeuds if 'code' in f.p)
                bon=complet and e.casse not in (m.get_name(),)
                return Bidon(num_vertex_shader_instructions=90 if bon else 0,num_pixel_shader_instructions=60 if bon else 0)
        def renommer(avant,apres):
            if apres in e.assets:return False
            m=e.assets[apres]=e.assets.pop(avant)
            m.chemin=apres
            return True
        def sauver(a,_):
            e.sauves.append(a.get_path_name())
            return True
        class Enum:
            def __getattr__(s,k):return k
        class Ecran:
            def __init__(s,_):pass
            def __enter__(s):return s
            def __exit__(s,*_):return False
        classes=dict(UnrealEditorSubsystem=N(get_editor_world=lambda:N(get_path_name=lambda:e.carte+'.'+e.carte.split('/')[-1])),
                     LevelEditorSubsystem=N(is_in_play_in_editor=lambda:e.jeu),EditorActorSubsystem=Acteurs(),
                     StaticMeshEditorSubsystem=Maillage())
        def sol(_m,a,b,_c=None,_d=None,ecartes=(),*_):
            """Un quai plat et nu, la mer au sud, et ce que l'essai a posé dessus."""
            t=dessus(a.x,a.y,a.z,b.z,ecartes,True)
            if t:
                champs=[None]*18
                champs[5],champs[9]=Vector(a.x,a.y,t[0]),t[1]
                return N(to_tuple=lambda:champs)
        self.u=N(Vector=Vector,StaticMesh=StaticMesh,Material=Material,StaticMeshActor=StaticMeshActor,
                 Texture2D=Texture2D,Pawn=Pawn,SceneCapture2D=SceneCapture2D,
                 RenderingLibrary=N(create_render_target2d=lambda *_:Bidon(),read_render_target_raw_pixel_area=lire),
                 LocalFogVolume=LocalFogVolume,LocalFogVolumeComponent='LocalFogVolumeComponent',Volume=type('Volume',(StaticMeshActor,),{}),
                 Rotator=lambda **k:N(**k),LinearColor=lambda *c:c,CustomInput=Bidon,AssetImportTask=Bidon,
                 VertexInstanceID=Bidon,MaterialFactoryNew=lambda:None,ScopedEditorTransaction=Ecran,
                 Paths=N(project_dir=lambda:str(self.dossier),convert_relative_path_to_full=lambda p:p),
                 get_editor_subsystem=lambda k:classes[k],
                 EditorAssetLibrary=N(does_asset_exist=lambda c:c in e.assets,save_loaded_asset=sauver,rename_asset=renommer),
                 load_asset=lambda c:e.assets.get(c.partition('.')[0]),
                 AssetToolsHelpers=N(get_asset_tools=lambda:N(import_asset_tasks=importer,create_asset=creer)),
                 MaterialEditingLibrary=Edition(),
                 SystemLibrary=N(line_trace_single=sol),
                 log=lambda t:None,log_warning=self.avis.append,
                 **{k:k for k in classes},
                 **{k:Enum() for k in ('BlendMode','MaterialShadingModel','MaterialProperty','CustomMaterialOutputType',
                                       'ComponentMobility','TraceTypeQuery','DrawDebugTrace','TextureCompressionSettings',
                                       'TextureMipGenSettings','TextureFilter','TextureRenderTargetFormat','CameraProjectionMode',
                                       'SceneCaptureSource','TextureAddress','MaterialSamplerType')},
                 **{'MaterialExpression'+k:k for k in ('WorldPosition','TextureCoordinate','CameraPositionWS','Time',
                    'SceneDepth','PixelDepth','TextureObject','ScalarParameter','VectorParameter','Custom','VertexInterpolator')})


class Construction(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        projet=Path(t.name)/'projects'/'AelyraOrea-Claude'
        projet.mkdir(parents=True)
        (projet/'AelyraOrea.uproject').write_text('{}')
        self.maison=Path(t.name)
        self.e=Editeur(projet)
        # Un relevé tous les mètres suffit ici : la finesse du vrai est essayée à part.
        for p in (patch.dict(sys.modules,unreal=self.e.u),patch.object(ed.Path,'home',lambda:self.maison),
                  patch.object(ed,'PAS_ABRI',100.)):
            p.start()
            self.addCleanup(p.stop)

    def test_construire_puis_poser_deux_fois(self):
        r=ed.construire()
        self.assertEqual((set(r['effets']),r['manques']),(set(ed.EFFETS),[]))
        self.assertTrue(all(f['sommets_relus']>0 for f in r['effets'].values()))
        self.assertEqual((set(r['toits_estimes']),set(r['foyers_estimes'])),(set(ed.TOITS),set(ed.FOYERS)))
        poses=ed.poser()
        self.assertEqual((len(poses),len(self.e.acteurs)),(18,18))
        self.assertEqual(ed.poser(),poses)
        self.assertEqual(len(self.e.acteurs),18,'relancer ne double rien')
        for a in self.e.acteurs:
            c=a.static_mesh_component.p
            self.assertTrue(a.p['cache'])
            if isinstance(a,self.e.u.LocalFogVolume):
                # Aucun maillage, un rayon de 16 m, et rien à voir tant que le jeu ne l'a pas demandé.
                r=a.brume.p
                self.assertEqual((c,a.p['echelle'].to_tuple(),r['height_fog_extinction']),({},(3.2,)*3,0.))
                self.assertGreater(r['radial_fog_extinction'],3.)
                continue
            self.assertEqual((c['collision'],c['ombre'],c['mobilite'],a.p['echelle'].to_tuple()),
                             ('NoCollision',False,'MOVABLE',(1.,1.,1.)))
            self.assertFalse(c['maillage'].p['nanite_settings'].p['enabled'])
            self.assertFalse(c['maillage'].p['reglages'].p['generate_lightmap_u_vs'])
        self.assertTrue(self.e.sauves and all(s.startswith('/Game/Orea/Astra/') for s in self.e.sauves))
        self.assertEqual((ed.retirer(),self.e.acteurs,ed.retirer()),(18,[],0))

    def test_retirer_ne_touche_que_les_effets(self):
        lampe=self.e.u.StaticMeshActor(None)
        lampe.p['tags']=['Ambiance_MaisonSauge']
        self.e.acteurs.append(lampe)
        ed.construire()
        ed.poser()
        ed.retirer()
        self.assertEqual(self.e.acteurs,[lampe])

    def test_materiaux_complets(self):
        ed.construire()
        for nom,e in ed.EFFETS.items():
            m=self.e.assets[ed.MAT+'/M_Astra_'+nom]
            self.assertEqual(m.p['blend_mode'],'BLEND_'+e['mode'])
            self.assertEqual(m.p['shading_model'],'MSM_UNLIT')
            self.assertEqual(set(m.sorties),{'MP_WORLD_POSITION_OFFSET','MP_EMISSIVE_COLOR','MP_OPACITY'})
            self.assertEqual({n.p['parameter_name'] for n in m.noeuds if 'parameter_name' in n.p},
                             {*e['nombres'],*e['couleurs']})
            self.assertEqual([n.p['default_value'] for n in m.noeuds if n.p.get('parameter_name')=='Force'],[0.],
                             'sans le jeu, rien ne se voit')
            self.assertIs(self.e.assets[ed.VFX+'/SM_Astra_'+nom].p['materiau'],m)

    def test_import_range_dans_un_sous_dossier(self):
        self.e.range='StaticMeshes/'
        r=ed.construire()
        self.assertEqual(set(r['effets']),set(ed.EFFETS))
        self.assertFalse([k for k in self.e.assets if 'StaticMeshes' in k])
        self.assertEqual(len(ed.poser()),18)

    def test_releve_de_la_pluie(self):
        """Un auvent sans collision, et au-dessus un passant, un oiseau, un érable : seul l'auvent arrête la pluie."""
        u=self.e.u
        *coin,z=AUVENT
        auvent,passant,oiseau,cache,mur,erable=(c(None) for c in (
            u.StaticMeshActor,u.Pawn,u.StaticMeshActor,u.StaticMeshActor,u.Volume,u.StaticMeshActor))
        oiseau.p['tags']=['Vol_Goeland']
        cache.set_actor_hidden_in_game(True)
        erable.set_actor_label('Passage_Erable_02')
        self.e.acteurs+=[auvent,passant,oiseau,cache,mur,erable]
        partout=(-1e6,1e6,-1e6,1e6)
        self.e.objets=[(auvent,coin,z,False),
                       *((a,partout,ed.ZONE[1][2]-9.*(k+1),True) for k,a in enumerate((mur,oiseau,cache,passant,erable)))]
        r=ed.construire()
        vue,=self.e.vues
        self.assertEqual([a for a in self.e.acteurs if a is vue],[],'la caméra du relevé repart avec lui')
        self.assertEqual(set(map(id,vue.vue.p['caches'])),set(map(id,(passant,oiseau,cache,mur,erable))))
        t=self.e.assets[ed.VFX+'/T_Astra_Abri']
        large,haut,octets=t.image
        self.assertEqual((large,haut,r['pluie']['trame']),(74,45,[74,45]))
        hauteurs={int.from_bytes(octets[i:i+2],'big') for i in range(0,len(octets),4)}
        niveau=lambda z:round((z-ed.ZONE[0][2])/3000.*65535.)
        self.assertEqual(hauteurs,{0,niveau(ed.SOL),niveau(z)})
        self.assertEqual({k:t.p[k] for k in ('srgb','compression_settings','filter','mip_gen_settings','address_x')},
                         dict(srgb=False,compression_settings='TC_VECTOR_DISPLACEMENTMAP',filter='TF_NEAREST',
                              mip_gen_settings='TMGS_NO_MIPMAPS',address_x='TA_CLAMP'))
        self.assertIn(t.chemin,self.e.sauves)
        for nom in ('Pluie','Eclats'):
            noeuds=[n for n in self.e.assets[ed.MAT+'/M_Astra_'+nom].noeuds if n.p['classe']=='TextureObject']
            self.assertEqual([(n.p['texture'],n.p['sampler_type']) for n in noeuds],[(t,'SAMPLERTYPE_LINEAR_COLOR')])

    def test_releve_vide_refuse(self):
        """Une vue qui ne voit rien laisserait pleuvoir dans les maisons sans rien dire."""
        self.e.u.SystemLibrary.line_trace_single=lambda *_:None
        self.e.aveugle=True
        with self.assertRaisesRegex(RuntimeError,'presque vide'):ed.construire()
        with self.assertRaises(FileNotFoundError):ed.poser()

    def test_vue_de_dessus_fausse_refusee(self):
        """Une vue décalée ou vide, quand les tracés trouvent le quai, n'est pas crue."""
        self.e.aveugle=True
        with self.assertRaisesRegex(RuntimeError,'Vue de dessus fausse'):ed.construire()
        self.assertEqual(self.e.acteurs,[],'la caméra ne reste pas dans la carte')

    def test_axe_v_retourne_refuse(self):
        self.e.retourner=True
        with self.assertRaisesRegex(RuntimeError,'UV inattendus'):ed.construire()

    def test_materiau_en_panne_refuse(self):
        self.e.casse='M_Astra_Gouttes'
        with self.assertRaisesRegex(RuntimeError,'Gouttes.*compile'):ed.construire()
        with self.assertRaises(FileNotFoundError):ed.poser()

    def test_autre_projet_autre_carte_ou_partie_en_cours(self):
        self.e.carte='/Game/Orea/L_Autre'
        with self.assertRaisesRegex(RuntimeError,'quai'):ed.construire()
        self.e.carte='/Game/Orea/Astra/L_Astra_L_Quai'
        self.assertTrue(ed.garde(self.e.u))
        self.e.jeu=True
        with self.assertRaisesRegex(RuntimeError,'partie'):ed.poser()
        self.e.jeu=False
        self.maison=Path('/ailleurs')
        with self.assertRaisesRegex(RuntimeError,'Projet'):ed.retirer()

    def test_toits_mesures(self):
        """Un auvent plat à 80,4 m d'altitude, débordant d'un mètre, au-dessus d'un sol à 78 m."""
        u=self.e.u
        nom='Vigie_Salines2'
        x,y,z,dx,dy,h,cap=ed.TOITS[nom]
        toit,arbre=u.StaticMeshActor(None),u.StaticMeshActor(None)
        toit.nom=nom
        self.e.acteurs+=[toit,arbre]
        def tracer(_m,a,b,_c,_cx,ignores,*_):
            """Un arbre au-dessus de tout, puis le toit sur 150 cm de profondeur, puis le sol."""
            for objet,niveau,la in ((arbre,8300.,True),(toit,8040.,abs(a.y-y)<150.),(None,7806.,True)):
                if la and objet not in ignores and b.z<=niveau<=a.z:
                    champs=[None]*18
                    champs[5],champs[9]=u.Vector(a.x,a.y,niveau),objet
                    return N(to_tuple=lambda:champs)
        u.SystemLibrary.line_trace_single=tracer
        pts,estimes=ed.mesurer_toits(u,None)
        self.assertNotIn(nom,estimes)
        self.assertEqual(len(estimes),len(ed.TOITS)-1)
        mesures=[p for p in pts if abs(p[2]-8037.)<.01]
        self.assertGreaterEqual(len(mesures),8)
        for _,py,_,chute in mesures:
            self.assertTrue(146.<abs(py-y)<153.,py-y)
            self.assertAlmostEqual(chute,2.31,2)


# Jeu simulé ----------------------------------------------------------------------------------------
class Lieu:
    def __init__(self,x=0.,y=0.,z=0.):self.x,self.y,self.z=x,y,z


class Matiere:
    def __init__(self):self.nombres,self.couleurs,self.appels={}, {}, 0
    def set_scalar_parameter_value(self,k,v):
        self.nombres[k]=v
        self.appels+=1
    def set_vector_parameter_value(self,k,v):
        self.couleurs[k]=v
        self.appels+=1


class Acteur:
    def __init__(self,lieu,refuse=False):
        self.lieu,self.cache,self.bascules=Lieu(*lieu),True,0
        self.origine=object()
        a=self
        class C:
            materiau=self.origine
            def get_material(c,i):return c.materiau
            def create_dynamic_material_instance(c,i,source):
                assert source is a.origine
                c.materiau=None if refuse else Matiere()
                return c.materiau
            def set_material(c,i,m):c.materiau=m
        self.static_mesh_component=C()
        self.brume=None
        class Volume:
            def set_height_fog_extinction(c,v):a.brume=v
        self.volume=Volume()
    def get_component_by_class(self,c):return self.volume if c=='LocalFogVolumeComponent' else None
    def get_actor_location(self):return self.lieu
    def set_actor_location(self,l,balayer,teleporter):self.lieu=l
    def set_actor_hidden_in_game(self,v):
        self.bascules+=v!=self.cache
        self.cache=v
    @property
    def m(self):return self.static_mesh_component.materiau


def partie(sans=()):
    objets={t:Acteur(p) for t,_,p in ed.plan() if t not in sans}
    objets['Ciel_Soleil']=N(get_actor_rotation=lambda:N(roll=0.,pitch=-50.,yaw=40.))
    corps=N(lieu=Lieu(-15600.,-222.,7896.),capsule_component=N(get_scaled_capsule_half_height=lambda:88.))
    corps.get_actor_location=lambda:corps.lieu
    ciel=N(last=dict(jeu.MIDI),base=dict(sun=3.66),clock=N(hour=12.))
    return N(objects=objets,pawn=corps,ciel=ciel,indoor=None)


class Conduite(unittest.TestCase):
    def setUp(self):
        self.avis=[]
        faux=N(Vector=Lieu,LocalFogVolumeComponent='LocalFogVolumeComponent',LinearColor=lambda *c:c,log_warning=self.avis.append)
        p=patch.dict(sys.modules,unreal=faux)
        p.start()
        self.addCleanup(p.stop)
        self.s=partie()
        self.air=Air()

    def jouer(self,e,secondes,grade='Épique',**air):
        for k,v in air.items():setattr(self.air,k,v)
        for _ in range(round(secondes*60)):e.avancer(1/60,self.air,grade)

    def a(self,nom):return self.s.objects[jeu.PREFIXE+nom]

    def test_tout_est_cache_au_depart(self):
        e=jeu.Effets(self.s)
        self.assertEqual((e.bilan()['presents'],e.bilan()['visibles'],e.absents),(18,[],[]))
        self.assertTrue(all(a.cache for t,a in self.s.objects.items() if t.startswith(jeu.PREFIXE)))

    def test_le_jeu_ne_regle_que_des_parametres_connus(self):
        e=jeu.Effets(self.s)
        self.s.ciel.clock.hour=6.
        self.jouer(e,4.,vent=.9,mouille=.6,gouttiere=.8,pluie=.2,brume=.4)
        self.s.pawn.lieu=Lieu(-15546.,-1400.,7896.)
        self.s.indoor='MaisonBraise'
        self.jouer(e,2.)
        for i in range(6):e.pas(Lieu(0.,0.,7818.),'Terre',.9,i%2)
        self.s.pawn.lieu=Lieu(-15600.,-222.,7896.)
        self.s.indoor=None
        self.jouer(e,4.,mouille=0.,pluie=0.,brume=0.)
        for t,nom,_ in ed.plan():
            if nom=='Nappe':continue
            m=self.s.objects[t].m
            self.assertLessEqual(set(m.nombres),set(ed.EFFETS[nom]['nombres']),t)
            self.assertLessEqual(set(m.couleurs),set(ed.EFFETS[nom]['couleurs']),t)

    def test_nappe_de_brouillard(self):
        """Une vraie nappe au banc, un léger voile à midi, rien dans une maison ni sous le profil faible."""
        def force(grade='Épique',heure=12.,dedans=None,**air):
            s=self.s=partie()
            s.ciel.clock.hour,s.indoor,self.air=heure,dedans,Air()
            e=jeu.Effets(s)
            self.jouer(e,8.,grade,**{**dict(vent=.2,mouille=0.,pluie=0.,brume=0.),**air})
            v={(s.objects[jeu.etiquette('Nappe',i)].brume,s.objects[jeu.etiquette('Nappe',i)].cache) for i in range(jeu.NAPPES)}
            self.assertEqual(len(v),1)
            return v.pop()
        pleine,aube,midi=force(brume=1.),force(heure=6.4),force()
        self.assertEqual({c for _,c in (pleine,aube,midi)},{False})
        self.assertAlmostEqual(pleine[0],jeu.NAPPE_PLEINE,delta=.02*jeu.NAPPE_PLEINE)
        self.assertTrue(.3<aube[0]/pleine[0]<.7)
        self.assertTrue(.1<midi[0]/pleine[0]<.2)
        self.assertEqual(force(dedans='MaisonBraise',brume=1.)[1],True)
        self.assertEqual(force('Faible',brume=1.)[1],True)
        # Rien n'est écrit quand rien ne change, et un volume d'une autre sorte est laissé de côté.
        e=jeu.Effets(self.s)
        self.jouer(e,8.)
        avant=e.voiles['Nappe_0'].ecrits
        self.jouer(e,3.)
        self.assertEqual(e.voiles['Nappe_0'].ecrits,avant)
        self.assertLess(avant,30)
        e.fermer()
        self.assertTrue(self.s.objects[jeu.etiquette('Nappe',0)].cache)
        self.s=partie()
        self.s.objects[jeu.etiquette('Nappe',1)].volume=None
        self.assertEqual(jeu.Effets(self.s).absents,['Nappe_1'])

    def test_la_nappe_a_la_densite_de_l_image(self):
        """0,025 par mètre entre 12 et 30 m sous 1,5 m de haut, sans mur blanc ni trou le long de la rue."""
        vu=[]
        for x in range(-18300,-12000,700):
            for sens in (1,-1):
                if not -18450.<x+sens*3000.<-11750.:continue
                couches=[]
                for z in (10.,50.,100.,150.):
                    oeil=(x,200.,ed.SOL+z)
                    loin,pres=(ed.epaisseur(oeil,(x+sens*d,200.,ed.SOL+z),jeu.NAPPE_PLEINE) for d in (3000.,1200.))
                    couches.append((loin-pres)/18.)
                self.assertEqual(couches,sorted(couches,reverse=True),'plus dense au sol')
                vu.append(sum(couches)/4.)
        self.assertAlmostEqual(sum(vu)/len(vu),.025,delta=.002)
        self.assertTrue(.015<min(vu) and max(vu)<.035,(min(vu),max(vu)))
        # Le visage du héros, à quelques mètres, reste net ; un étage au-dessus, la nappe ne cache plus rien.
        self.assertEqual(ed.epaisseur((-15100.,200.,7962.),(-14500.,200.,7962.),jeu.NAPPE_PLEINE),0.)
        self.assertLess(ed.epaisseur((-16600.,200.,ed.SOL+500.),(-13600.,200.,ed.SOL+500.),jeu.NAPPE_PLEINE),.06)

    def test_les_nappes_couvrent_le_quai(self):
        """La rue, l'estacade et le départ du joueur sont à plus de quatre mètres du bord d'une nappe."""
        for x,y in ((-14660.,-35.),(-16800.,0.),(-14970.,750.),(-12500.,300.)):
            self.assertTrue(any(math.dist((x,y),n[:2])<n[2]-400. for n in ed.NAPPES),(x,y))

    def test_brume_a_l_aube_au_banc_et_apres_la_pluie(self):
        f=jeu.force_brume
        self.assertEqual(f(0.,12.,0.,0.,.4),0.)
        self.assertGreater(f(0.,6.4,0.,0.,.4),.4)
        self.assertGreater(f(1.,12.,0.,0.,.4),.9)
        self.assertTrue(.1<f(0.,12.,1.,0.,.4)<.2,'un souffle : le pavé mouillé reste sombre')
        self.assertEqual(f(0.,12.,1.,1.,.4),0.,'la pluie bat la vapeur au sol')
        self.assertLess(f(.6,12.,0.,0.,1.),f(.6,12.,0.,0.,0.))
        e=jeu.Effets(self.s)
        self.jouer(e,3.,brume=0.,mouille=0.)
        self.assertTrue(self.a('Brume').cache)
        self.jouer(e,6.,brume=1.)
        self.assertFalse(self.a('Brume').cache)
        self.assertGreater(self.a('Brume').m.nombres['Force'],.9)
        self.jouer(e,8.,brume=0.)
        self.assertTrue(self.a('Brume').cache)

    def test_embruns_au_bord_et_par_vent(self):
        e=jeu.Effets(self.s)
        self.jouer(e,4.,vent=.1)
        self.assertTrue(self.a('Embruns').cache)
        self.jouer(e,4.,vent=.8)
        self.assertFalse(self.a('Embruns').cache)
        self.s.pawn.lieu=Lieu(-15600.,-1500.,7896.)
        self.jouer(e,6.)
        self.assertTrue(self.a('Embruns').cache)

    def test_poussiere_en_plein_soleil_sur_sol_sec(self):
        e=jeu.Effets(self.s)
        self.jouer(e,4.)
        a=self.a('Poussiere')
        self.assertFalse(a.cache)
        self.assertAlmostEqual(sum(v*v for v in a.m.couleurs['Soleil'][:3]),1.,5)
        self.assertLess(a.m.couleurs['Soleil'][2],-.7)
        self.jouer(e,6.,mouille=.6)
        self.assertTrue(a.cache)
        self.jouer(e,4.,mouille=0.)
        self.assertFalse(a.cache)
        self.s.ciel.last=dict(jeu.MIDI,sun=.195*3.66)
        self.jouer(e,6.)
        self.assertTrue(a.cache,'pas de grain au soleil la nuit')

    def test_gouttes_tant_que_le_toit_ruisselle(self):
        e=jeu.Effets(self.s)
        self.jouer(e,4.,gouttiere=1.)
        m=self.a('Gouttes').m
        self.assertEqual(m.nombres['Densite'],1.)
        self.jouer(e,1.,gouttiere=.3)
        self.assertLess(m.nombres['Densite'],.45)
        self.assertGreater(m.nombres['Force'],.95,'elles se raréfient sans pâlir')
        self.jouer(e,6.,gouttiere=0.)
        self.assertTrue(self.a('Gouttes').cache)

    def test_une_seule_pluie_a_la_fois(self):
        """La pluie fine remplace les filets de la carte tant qu'elle marche, et les rend en partant."""
        e=jeu.Effets(self.s)
        self.assertFalse(self.s.ciel.filets)
        e.fermer()
        self.assertTrue(self.s.ciel.filets)
        self.s=partie(sans=('Ambiance_AstraPluie',))
        e=jeu.Effets(self.s)
        self.assertEqual(e.absents,['Pluie'])
        self.assertTrue(self.s.ciel.filets,'sans la pluie fine, celle de la carte continue')

    def test_pluie_et_eclats(self):
        e=jeu.Effets(self.s)
        self.jouer(e,3.)
        self.assertTrue(self.a('Pluie').cache and self.a('Eclats').cache)
        self.jouer(e,4.,pluie=1.,vent=.8)
        m,g=self.a('Pluie').m,self.a('Eclats').m
        self.assertFalse(self.a('Pluie').cache or self.a('Eclats').cache)
        self.assertEqual((m.nombres['Force'],m.nombres['Densite'],g.nombres['Densite']),(1.,1.,1.))
        self.assertAlmostEqual(m.nombres['Vent'],.8)
        self.assertGreater(jeu.clarte(m.couleurs['Teinte']),2.*jeu.clarte(e.teinte))
        self.jouer(e,.5,pluie=.4)
        self.assertTrue(.2<m.nombres['Densite']<.6)
        self.assertGreater(m.nombres['Force'],.95,'elle s’éclaircit sans pâlir')
        self.jouer(e,4.,'Faible',pluie=1.)
        self.assertTrue(self.a('Eclats').cache)
        self.assertEqual(m.nombres['Densite'],.35)
        # Dans une maison, à l'atelier ou devant la collection, il ne pleut pas.
        for lieu in ('indoor','atelier','collection'):
            self.s.indoor='MaisonBraise' if lieu=='indoor' else None
            self.s.atelier,self.s.collection=N(enabled=lieu=='atelier'),N(enabled=lieu=='collection')
            self.jouer(e,4.)
            self.assertTrue(self.a('Pluie').cache,lieu)
            self.s.indoor,self.s.atelier,self.s.collection=None,N(enabled=False),N(enabled=False)
            self.jouer(e,4.)
            self.assertFalse(self.a('Pluie').cache,lieu)
        self.jouer(e,4.,pluie=0.)
        self.assertTrue(self.a('Pluie').cache)

    def test_un_seul_foyer_a_la_fois(self):
        e=jeu.Effets(self.s)
        self.s.pawn.lieu=Lieu(-12759.,-1300.,7896.)
        self.s.indoor='MaisonSauge'
        self.jouer(e,4.)
        self.assertEqual(e.bilan()['visibles'],['Braises_MaisonSauge'])

    def test_profils(self):
        self.assertEqual(set(jeu.REGLAGES),set(PROFILES))
        for nom in ('Brume','Embruns','Braises','Poussiere','Gouttes','Pluie','Eclats','Pas'):
            suite=[jeu.REGLAGES[p][nom] for p in PROFILES]
            self.assertEqual(suite,sorted(suite),nom)
        self.assertLessEqual(max(r['Pas'] for r in jeu.REGLAGES.values()),jeu.RESERVE)
        e=jeu.Effets(self.s)
        self.jouer(e,5.,'Faible',vent=.9,brume=1.)
        self.assertTrue(self.a('Embruns').cache and self.a('Poussiere').cache)
        self.assertEqual(self.a('Brume').m.nombres['Densite'],.35)
        self.jouer(e,5.,'Origine')
        self.assertEqual(self.a('Brume').m.nombres['Densite'],1.,'sans profil choisi, tout est montré')

    def test_peu_d_ecritures_quand_rien_ne_change(self):
        e=jeu.Effets(self.s)
        self.jouer(e,12.,vent=.6,brume=.5)
        avant=e.bilan()['reglages']
        self.jouer(e,30.)
        self.assertEqual(e.bilan()['reglages'],avant)

    def test_teinte_suit_le_ciel(self):
        jour,nuit=jeu.voile({}),jeu.voile(dict(sun=.71,sky=.76,sun_color=(.24,.45,1.),sky_color=(.36,.55,1.),
                                               fog_color=(.067,.126,.305)))
        self.assertLess(jeu.clarte(nuit),.35*jeu.clarte(jour))
        self.assertGreater(nuit[2],3.*nuit[0])
        e=jeu.Effets(self.s)
        self.jouer(e,6.,brume=1.)
        self.assertAlmostEqual(self.a('Brume').m.couleurs['Teinte'][0],jour[0],1)
        self.s.ciel.last=dict(sun=.71,sky=.76,sun_color=(.24,.45,1.),sky_color=(.36,.55,1.),fog_color=(.067,.126,.305))
        self.jouer(e,1.)
        self.assertAlmostEqual(self.a('Brume').m.couleurs['Teinte'][2],nuit[2],1)

    def test_ce_que_laisse_un_pas(self):
        self.assertEqual(jeu.trace('Pierre',.5,.9)[0],'Eau')
        self.assertEqual(jeu.trace('Terre',.7,0.)[0],'Poussiere')
        self.assertIsNone(jeu.trace('Pierre',.6,0.))
        self.assertIsNone(jeu.trace('Bois',.8,0.))
        self.assertEqual(jeu.trace('Bois',1.,0.)[0],'Poussiere')
        for sol in ('Pierre','Bois','Terre'):
            for f in (0.,.3,.9,1.):
                for m in (0.,.1,.5,1.):
                    q=jeu.trace(sol,f,m)
                    self.assertTrue(q is None or 0.<=q[1]<=1.)

    def test_pas_pose_au_sol_puis_efface(self):
        e=jeu.Effets(self.s)
        self.jouer(e,.2)
        e.pas(Lieu(-15610.,-230.,7819.),'Pierre',.7,.8)
        a=self.a('Pas_0')
        self.assertFalse(a.cache)
        self.assertEqual((a.lieu.x,a.lieu.y,a.lieu.z),(-15610.,-230.,7809.))
        self.assertEqual((a.m.nombres['Eau'],a.m.nombres['Age']),(1.,0.))
        self.jouer(e,.3)
        self.assertAlmostEqual(a.m.nombres['Age'],.3,2)
        self.jouer(e,.5)
        self.assertTrue(a.cache)
        appels=a.m.appels
        self.jouer(e,1.)
        self.assertEqual(a.m.appels,appels,'une trace finie ne coûte plus rien')

    def test_pas_sur_une_marche(self):
        """Un pied loin du bas de la capsule garde sa propre hauteur."""
        e=jeu.Effets(self.s)
        e.pas(Lieu(0.,0.,7860.),'Pierre',.7,.8)
        self.assertEqual(self.a('Pas_0').lieu.z,7852.)

    def test_pas_suit_la_vraie_capsule(self):
        """Une autre voie peut avoir une capsule plus haute : la trace reste au sol."""
        self.s.pawn.capsule_component=N(get_scaled_capsule_half_height=lambda:96.)
        e=jeu.Effets(self.s)
        e.pas(Lieu(0.,0.,7812.),'Pierre',.7,.8)
        self.assertEqual(self.a('Pas_0').lieu.z,7801.)

    def test_reserve_tournante(self):
        e=jeu.Effets(self.s)
        self.jouer(e,.2,'Moyen')
        for i in range(9):e.pas(Lieu(i,0.,7819.),'Pierre',.7,.8)
        vus=[i for i in range(6) if not self.a(f'Pas_{i}').cache]
        self.assertEqual(vus,[0,1,2])
        self.assertEqual([self.a(f'Pas_{i}').lieu.x for i in vus],[6,7,8])
        self.assertEqual(e.bilan()['pas'],9)

    def test_acteurs_absents_ou_en_panne(self):
        self.s=partie(sans=[t for t,*_ in ed.plan()])
        e=jeu.Effets(self.s)
        self.jouer(e,2.,vent=1.,brume=1.,gouttiere=1.)
        e.pas(Lieu(),'Pierre',1.,1.)
        self.assertEqual((e.bilan()['presents'],e.bilan()['visibles']),(0,[]))
        e.fermer()
        self.assertEqual(self.avis,[])
        self.s=partie(sans=['Ambiance_AstraPas_0'])
        self.s.objects['Ambiance_AstraBrume']=Acteur((0.,0.,0.),refuse=True)
        e=jeu.Effets(self.s)
        self.assertEqual((sorted(e.absents),len(self.avis)),(['Brume','Pas_0'],1))
        self.jouer(e,2.,brume=1.)
        e.pas(Lieu(),'Pierre',1.,1.)
        self.assertFalse(self.a('Pas_1').cache)

    def test_fermer_rend_la_carte(self):
        depart={t:(a.lieu.x,a.lieu.y,a.lieu.z) for t,a in self.s.objects.items() if isinstance(a,Acteur)}
        e=jeu.Effets(self.s)
        self.jouer(e,4.,vent=1.,brume=1.,gouttiere=1.)
        e.pas(Lieu(5.,5.,7819.),'Terre',1.,1.)
        e.fermer()
        for t,p in depart.items():
            a=self.s.objects[t]
            self.assertTrue(a.cache,t)
            self.assertIs(a.static_mesh_component.materiau,a.origine)
            self.assertEqual((a.lieu.x,a.lieu.y,a.lieu.z),p)
        e.fermer()
        e.avancer(1.,self.air)
        e.pas(Lieu(),'Terre',1.,1.)
        self.assertTrue(all(self.s.objects[t].cache for t in depart))
        self.assertEqual(jeu.Effets(self.s).bilan()['presents'],18,'une nouvelle partie repart de zéro')

    def test_fermer_quand_le_monde_n_existe_plus(self):
        e=jeu.Effets(self.s)
        self.jouer(e,4.,brume=1.)
        a=self.a('Brume')
        bascules=a.bascules
        e.fermer(True)
        self.assertEqual((a.bascules,e.bilan()['presents']),(bascules,0))

    def test_une_panne_a_la_fermeture_n_arrete_pas_les_autres(self):
        e=jeu.Effets(self.s)
        def casse(*_):raise RuntimeError('acteur détruit')
        self.a('Brume').set_actor_location=casse
        self.jouer(e,4.,vent=1.,brume=1.)
        e.fermer()
        self.assertTrue(self.a('Embruns').cache)
        self.assertEqual(len(self.avis),1)


if __name__=='__main__':
    unittest.main()
