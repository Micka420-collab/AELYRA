"""Oréa • géométrie 2D des ornements de l'interface, sans dépendance.

Toutes les coordonnées sont en points de maquette (écran de 1536 × 864, y vers le bas).
Un point de maquette vaut 1,25 unité logique UMG. Le même tracé sert à l'orfèvrerie
Blender et aux fonds laqués, ce qui garantit leur alignement.
"""
import math
import re

_JETON=re.compile(r'[MLCSQZmlcsqz]|-?\d+(?:\.\d+)?')


def _cubique(a,b,c,d,n):
    for i in range(1,n+1):
        t=i/n
        k=1-t
        yield (k**3*a[0]+3*k*k*t*b[0]+3*k*t*t*c[0]+t**3*d[0],
               k**3*a[1]+3*k*k*t*b[1]+3*k*t*t*c[1]+t**3*d[1])


def chemin(d,n=20):
    """Lit un tracé absolu (M, L, C, S, Q, Z) et rend une ligne de points."""
    jetons=_JETON.findall(d)
    points=[]
    i=0
    ordre=None
    dernier=None
    while i<len(jetons):
        if jetons[i].isalpha():
            ordre=jetons[i].upper()
            i+=1
            if ordre=='Z':
                if points and points[0]!=points[-1]:points.append(points[0])
                continue
        taille={'M':2,'L':2,'Q':4,'S':4,'C':6}[ordre]
        v=[float(x) for x in jetons[i:i+taille]]
        if len(v)!=taille:raise ValueError('Tracé incomplet : '+d)
        i+=taille
        if ordre=='M':
            points.append((v[0],v[1]))
            ordre='L'
            dernier=None
        elif ordre=='L':
            points.append((v[0],v[1]))
            dernier=None
        else:
            a=points[-1]
            fin=(v[-2],v[-1])
            if ordre=='C':b,c=(v[0],v[1]),(v[2],v[3])
            elif ordre=='S':
                b=(2*a[0]-dernier[0],2*a[1]-dernier[1]) if dernier else a
                c=(v[0],v[1])
            else:
                q=(v[0],v[1])
                b=(a[0]+2*(q[0]-a[0])/3,a[1]+2*(q[1]-a[1])/3)
                c=(fin[0]+2*(q[0]-fin[0])/3,fin[1]+2*(q[1]-fin[1])/3)
            points.extend(_cubique(a,b,c,fin,n))
            dernier=c
    return points


def longueurs(points):
    s=[0.]
    for a,b in zip(points,points[1:]):s.append(s[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    return s


def repartir(points,pas):
    """Points à intervalle régulier : l'épaisseur varie alors sans à-coup."""
    s=longueurs(points)
    total=s[-1]
    if total<=0:return list(points)
    n=max(2,int(math.ceil(total/pas)))
    sortie=[]
    j=0
    for i in range(n+1):
        d=total*i/n
        while j<len(s)-2 and s[j+1]<d:j+=1
        ecart=s[j+1]-s[j]
        t=0. if ecart<=0 else (d-s[j])/ecart
        a,b=points[j],points[j+1]
        sortie.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
    return sortie


def profil(cles,t):
    """Interpolation douce d'un profil ((position, valeur), …) entre 0 et 1."""
    if t<=cles[0][0]:return cles[0][1]
    for (a,x),(b,y) in zip(cles,cles[1:]):
        if t<=b:
            q=(t-a)/(b-a) if b>a else 1.
            q=q*q*(3-2*q)
            return x+(y-x)*q
    return cles[-1][1]


def decaler(points,distance):
    """Ligne parallèle. Une distance positive part à gauche du sens du tracé (écran)."""
    sortie=[]
    for i,p in enumerate(points):
        a=points[max(0,i-1)]
        b=points[min(len(points)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        l=math.hypot(dx,dy) or 1.
        d=distance(i/(len(points)-1)) if callable(distance) else distance
        sortie.append((p[0]+dy/l*d,p[1]-dx/l*d))
    return sortie


def pinceau(points,largeurs,pas=1.2):
    """Contour fermé d'un coup de pinceau dont la largeur suit un profil."""
    q=repartir(points,pas)
    n=len(q)-1
    w=lambda t:profil(largeurs,t)/2 if isinstance(largeurs,(tuple,list)) else largeurs/2
    g=decaler(q,w)
    d=decaler(q,lambda t:-w(t))
    return g+d[::-1]+g[:1]


def miroir(points,axe):
    return [(2*axe-x,y) for x,y in points]


def cercle(cx,cy,r,n=96,depart=0.,arc=360.):
    return [(cx+r*math.cos(math.radians(depart+arc*i/n)),cy+r*math.sin(math.radians(depart+arc*i/n)))
            for i in range(n+1)]


def spirale(cx,cy,r0,r1,depart,tours,n=60):
    """Volute de rayon décroissant, pour les crêtes de vague et les nuages."""
    sortie=[]
    for i in range(n+1):
        t=i/n
        r=r0*(r1/r0)**t
        a=math.radians(depart+360*tours*t)
        sortie.append((cx+r*math.cos(a),cy+r*math.sin(a)))
    return sortie


def arrondi(x0,y0,x1,y1,r,n=10):
    """Rectangle aux coins arrondis, fermé."""
    points=[]
    for cx,cy,a in ((x1-r,y0+r,-90),(x1-r,y1-r,0),(x0+r,y1-r,90),(x0+r,y0+r,180)):
        for i in range(n+1):
            t=math.radians(a+90*i/n)
            points.append((cx+r*math.cos(t),cy+r*math.sin(t)))
    points.append(points[0])
    return points


def aire(points):
    return .5*sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))


def dedans(points,x,y):
    dans=False
    j=len(points)-1
    for i,(xi,yi) in enumerate(points):
        xj,yj=points[j]
        if (yi>y)!=(yj>y) and x<(xj-xi)*(y-yi)/(yj-yi)+xi:dans=not dans
        j=i
    return dans
