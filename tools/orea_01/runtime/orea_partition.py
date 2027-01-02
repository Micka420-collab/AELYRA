"""Oréa • la journée écrite des habitants. Se lit et s'éprouve sans Unreal.

tools/habitants/partition.py écrit le fichier, ce module le lit. À toute heure tout se calcule : où est chacun, vers où il est
tourné, quel geste il fait, qui il regarde, ce que dit son visage, ce qu'il tient. Rien ne dépend de l'image d'avant : la
journée peut être reprise à n'importe quelle seconde, et deux joueurs voient la même chose.
"""
import base64
import json
import math
import zlib
from bisect import bisect_right

JOUR=1440.                      # une journée du quai dure vingt-quatre minutes : une seconde vaut une minute du monde
MARCHE,RESTE=0,1


def proche(a):
    """Un angle ramené entre -180 et 180 degrés."""
    return (a+180.)%360.-180.


class Acte:
    """Une marche ou un séjour, avec ses pistes : gestes, regards, visage, objets. Les heures sont en secondes de la journée."""
    __slots__=('t0','t1','genre','points','pas','gestes','regards','mines','objets','debuts')

    def __init__(self,d,o):
        genre,t0,t1,g,pts,regards,mines,objets=d
        self.genre,self.t0,self.t1=genre,t0*.01,t1*.01
        K,q=[],[0,0,0,0]
        for k in range(0,len(pts),4):
            q=[a+b for a,b in zip(q,pts[k:k+4])]
            K.append((o[0]+q[0]*.01,o[1]+q[1]*.01,o[2]+q[2]*.01,q[3]*.1))
        self.points=K
        self.pas=(self.t1-self.t0)/max(len(K)-1,1)
        t=self.t0
        self.gestes=[(t+a*.01,b,c*.001,e*.01) for a,b,c,e in g]
        # Un regard va vers rien (None), vers quelqu'un (son rang) ou vers un point (x, y, z).
        self.regards=[(t+r[0]*.01,None if not r[1] else r[2] if r[1]==1 else tuple(b+c*.01 for b,c in zip(o,r[2:]))) for r in regards]
        self.mines=[(t+a*.01,b) for a,b in mines]
        self.objets=[(t+a*.01,b) for a,b in objets]
        self.debuts=[x[0] for x in self.gestes]

    def lieu(self,t):
        """x, y, z en mètres, cap en degrés, vitesse en mètres par seconde."""
        K=self.points
        n=len(K)-1
        if not n:return (*K[0],0.)
        u=min(max((t-self.t0)/self.pas,0.),n-1e-6)
        k=int(u)
        f=u-k
        a,b,c,d=K[k-1 if k else 0],K[k],K[k+1],K[k+2 if k+2<=n else n]
        f2,f3=f*f,f*f*f
        p,q,r,s=-.5*f3+f2-.5*f,1.5*f3-2.5*f2+1.,-1.5*f3+2.*f2+.5*f,.5*f3-.5*f2
        P,Q,R,S=-1.5*f2+2.*f-.5,4.5*f2-5.*f,-4.5*f2+4.*f+.5,1.5*f2-f
        x,y=(P*a[j]+Q*b[j]+R*c[j]+S*d[j] for j in (0,1))
        return (p*a[0]+q*b[0]+r*c[0]+s*d[0],p*a[1]+q*b[1]+r*c[1]+s*d[1],p*a[2]+q*b[2]+r*c[2]+s*d[2],
                p*a[3]+q*b[3]+r*c[3]+s*d[3],math.hypot(x,y)/self.pas)


def _courant(piste,t):
    """La dernière ligne commencée de la piste, ou rien."""
    for x in reversed(piste):
        if x[0]<=t:return x[1]
    return None


class Partition:
    def __init__(self,d):
        if d.get('version')!=1:raise ValueError('journée des habitants d’une autre version')
        self.debut=float(d['debut'])
        self.gestes,self.mines,self.objets=d['gestes'],d['mines'],d['objets']
        self.ids=[g['id'] for g in d['gens']]
        self.actes=[[Acte(a,d['origine']) for a in g['actes']] for g in d['gens']]
        self.debuts=[[a.t0 for a in L] for L in self.actes]
        self.rayons=[g['rayon']*.01 for g in d['gens']]
        self.caisses=[[(t*.01,int(qui),tuple(p)) for t,qui,p in c] for c in d['caisses']]
        s=d['sol']
        self.sol=(s['x'],s['y'],s['pas'],s['l'],s['h'],zlib.decompress(base64.b64decode(s['libre'])))
        if len(self.sol[5])!=s['l']*s['h']:raise ValueError('grille du quai incomplète')

    @classmethod
    def lit(cls,chemin):
        with open(chemin,encoding='utf-8') as f:return cls(json.load(f))

    def heure(self,t):
        """Une heure quelconque, ramenée dans la journée écrite, qui commence à quatre heures."""
        return self.debut+(t-self.debut)%JOUR

    def acte(self,i,t):
        """Ce que fait la personne à cette heure, ou rien si elle est chez elle."""
        k=bisect_right(self.debuts[i],t)-1
        if k<0:return None
        a=self.actes[i][k]
        return a if t<a.t1+.02 else None

    def place_libre(self,x,y):
        """Distance au plus proche obstacle du décor, en mètres ; zéro dans un mur ou hors du quai."""
        x0,y0,pas,l,h,g=self.sol
        i,j=int(round((x-x0)/pas)),int(round((y-y0)/pas))
        return g[j*l+i]*.05 if 0<=i<l and 0<=j<h else 0.


def geste(a,t):
    """Rang, nom (indice), allure et départ du geste en cours dans cet acte."""
    k=max(bisect_right(a.debuts,t)-1,0)
    return k,a.gestes[k]


def regard(a,t):
    return _courant(a.regards,t)


def mine(a,t):
    return _courant(a.mines,t)


def objet(a,t):
    return _courant(a.objets,t)
