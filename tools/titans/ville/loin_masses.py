"""Les grandes masses d'une ville vue de très loin : galeries à toit bleu, murs à hautes arches, pans qui tombent par-dessus la carapace, dôme.

À seize cents mètres, un pixel du jeu couvre près de deux mètres : tout ce qui est plus petit qu'une porte cochère n'y fait que du
bruit. Ces pièces se tracent donc à demi-grandeur (une unité vaut deux mètres, voir loin_ostrelle.E) avec peu de traits, de vrais
pleins et de vrais vides. Même convention que loin_bati : façade vers −y, pied à z 0. Rien ici n'appelle Blender.
"""
from __future__ import annotations

import math

import numpy as np

from . import loin_bati as L
from .loin_bati import Bati, Face
from .loin_planche import CASE, SOLS


def allume(al, p):
    """La lumière d'une fenêtre : éteinte, ou chaude avec un peu d'écart."""
    return float(al.uniform(.55, 1)) if al.random() < p else 0.0


def nappe(b: Bati, pts, z, sol="pave", mousse=0.0):
    """Un sol plat de n'importe quelle forme convexe ; pts tourne dans le sens direct."""
    p = np.asarray(pts, float)
    bas, cote = p.min(0), max(1e-6, float(np.ptp(p, axis=0).max()))
    u = (p - bas) / cote * 13.5
    c = CASE * SOLS[sol] + 1
    for i in range(1, len(p) - 1):
        b.quad([(*p[k], z) for k in (0, i, i + 1)], [(c + u[k, 0], u[k, 1]) for k in (0, i, i + 1)], "sol", mousse=mousse)


# ================================================================ les murs
def habiter(f: Face, xa, xb, z0, z1, prof, al, mousse=.1):
    """Le fond d'une grande arche : un mur de pierre, des fenêtres hautes dont une sur trois veille, un plancher, une lanterne pendue."""
    w, h = xb - xa, z1 - z0
    f.pan(xa, xb, z0, z1, "muraille", d=-prof, zt=0, mousse=mousse)
    n, rangs = (3 if w > 13 else 2), (2 if h > 22 else 1)
    veille = int(al.integers(n * rangs))                                 # chaque arche garde au moins une fenêtre
    for e in range(rangs):
        z = z0 + 1.8 + e * (h * .46)
        if e:
            f.bloc(xa, xb, z - 1.5, z - .7, -prof, -prof + 1.5, "bois", 3, "fhb")
        for i in range(n):
            if h - (z - z0) > 6.5 + 3.5 * abs(2 * (i + .5) / n - 1):     # sous la voûte seulement
                x = xa + w * (i + .5) / n
                f.bloc(x - 1.5, x + 1.5, z - .5, z + 5.0, -prof, -prof + .25, "bois", 3, "f")
                f.lueur(x - 1.2, x + 1.2, z - .1, z + 4.6, -prof + .3, "haute", float(al.uniform(.7, 1)) if e * n + i == veille or al.random() < .22 else 0.0)
    if w > 9:
        x, z = xa + w * float(al.uniform(.42, .58)), z1 - h * .30
        f.bloc(x - .18, x + .18, z, z1 - .5, -2.3, -2.0, "bois", 3, "fgd")
        for d in (-1.3, -2.9):                                           # la lanterne : deux faces, une chape
            f.lueur(x - .95, x + .95, z - 2.3, z, d, "lanterne", 1.0)
        f.bloc(x - 1.2, x + 1.2, z, z + .5, -3.2, -1.0, "bois", 3, "fgdhb")


def mur(b: Bati, a, c, z1, bas, al, genre="plein", baie=13.0, mousse=.2, lum=.3, parapet=True):
    """Un pan de mur de a vers c (points du plan, le dehors à droite du trait), du sol `bas` (nombre ou fonction de x, y) à z1."""
    l = math.hypot(c[0] - a[0], c[1] - a[1])
    f = Face(b, (*a, 0.0), (c[0] - a[0], c[1] - a[1]))
    au = (lambda x: bas(*f.pt(x, 0)[:2])) if callable(bas) else (lambda x: bas)
    n = max(1, round(l / baie))
    for i in range(n):
        x0, x1 = l * i / n, l * (i + 1) / n
        m, z0 = x1 - x0, min(au(x0), au((x0 + x1) / 2), au(x1))
        h = z1 - z0
        if h < .8:
            continue
        if genre == "arcade" and h > 9 and m > 6:                        # une grande arche par travée, sombre, parfois habitée
            large = min(m * .64, h * .52)
            f.arc(x0, x1, z0, z1, large, max(z0 + 1, z1 - 2.6 - large * .62), 5.0, "muraille", fond="muraille", lum=allume(al, lum * 1.25) * .8, pointe=.10, n=7, mousse=mousse)
        elif genre == "niches" and h > 9 and m > 6:                      # trois hautes niches serrées
            for k in range(3):
                f.arc(x0 + m * k / 3, x0 + m * (k + 1) / 3, z0, z1, m / 3 - 1.5, z1 - 2.6 - (m / 3 - 1.5) * .7, 1.8, "muraille", fond="muraille", lum=allume(al, lum * .6), genre="haute", pointe=.25, n=4, mousse=mousse)
        else:
            f.pan(x0, x1, z0, z1, "muraille", xt=float(al.uniform(0, 100)), zt=0, mousse=mousse)
            if genre == "percee" and h > 8 and m > 5:
                for x in (.3, .7):
                    f.lueur(x0 + m * x - .8, x0 + m * x + .8, z1 - 6.4, z1 - 3.2, .05, "haute", allume(al, lum))
    f.bloc(-.3, l + .3, z1 - 1.5, z1 - .6, 0, .7, "pierre", 1, "fhb")
    if parapet:
        f.bloc(0, l, z1 - .6, z1 + 1.1, -.7, .25, "pierre", 1, "fhab")
        Face(b, f.pt(l, 0, -.7), (-f.u[0], -f.u[1])).pan(0, l, z1, z1 + 1.1, "pierre", 1, zt=1)


def massif(w, d, z1, bas, al, genre="plein", cotes="sew", mousse=.25, pilastres=False, **k) -> Bati:
    """Un bloc : façade large de w à y = 0, profond de d. `bas` : nombre, ou fonction des coordonnées locales."""
    b, e = Bati(), w / 2
    for c, (p, q) in {"s": ((-e, 0), (e, 0)), "e": ((e, 0), (e, d)), "n": ((e, d), (-e, d)), "w": ((-e, d), (-e, 0))}.items():
        if c in cotes:
            mur(b, p, q, z1, bas, al, genre if c == "s" else "plein", mousse=mousse, **k)
    L.dalle(b, -e, e, 0, d, z1, "sol", SOLS["pave"], mousse)
    if pilastres:                                                        # deux piles d'angle, larges : elles accrochent la lumière
        for x in (-e, e - 3.2):
            z0 = min(bas(x, 0), bas(x + 3.2, 0)) if callable(bas) else bas
            Face(b, (0, 0, 0), (1, 0)).bloc(x, x + 3.2, z0, z1 - 1.5, 0, 1.3, "muraille", 0, "fgdh")
    return b


def bastion(r, z1, bas, al, tour=(-100, 100), n=9, **k) -> Bati:
    """Une tour de flanquement ronde et basse, ouverte vers l'arrière ; centre à l'origine, le dehors vers −y."""
    b = Bati()
    a = [math.radians(-90 + t) for t in np.linspace(*tour, n + 1)]
    p = [(r * math.cos(t), r * math.sin(t)) for t in a]
    for q0, q1 in zip(p, p[1:]):
        mur(b, q0, q1, z1, bas, al, "plein", 30, **k)
    nappe(b, p, z1, mousse=.3)
    return b


def pan_tombant(w, d, z1, creux, al, arches=5, mousse=.35, recul=None) -> dict:
    """Un mur à grandes arches qui passe par-dessus le bord et pend dans le vide : piles en cul-de-lampe, dessous fermé, lianes.

    Façade à y = 0 vers −y, large de w ; le dessus à z1, les piles descendent vers `creux` au milieu, moins bas aux bouts ; d : vers
    l'intérieur. `recul(x)` : de combien la façade rentre à cette abscisse, pour suivre le bord de la carapace."""
    b = Bati()
    f = Face(b, (-w / 2, 0, 0.0), (1, 0))
    # Une grande arche, une petite : les travées ne se répètent pas.
    poids = np.array([1.0 if i % 2 == int(arches % 4 == 3) else .52 for i in range(arches)]) * al.uniform(.9, 1.1, arches)
    x = np.r_[0, np.cumsum(poids)] / poids.sum() * w
    bas = [creux + float(al.uniform(-4, 4)) + .42 * (z1 - creux) * abs(2 * (i + .5) / arches - 1) ** 2.2 for i in range(arches)]
    for i in range(arches):
        a, c, z0 = x[i], x[i + 1], bas[i]
        m = c - a
        large = m - 6.4 if m > 15 else m - 4.6
        seuil = z0 + (z1 - z0) * .24                                     # le bas de l'arche est un balcon plein
        f.pan(a, c, z0, seuil, "muraille", zt=0, mousse=mousse)
        cle = f.arc(a, c, seuil, z1, large, max(seuil + 2, z1 - 5.0 - large * .60), 6.0, "muraille", fond=None, pointe=.06, n=9, lum=0, mousse=mousse * .6)
        habiter(f, (a + c - large) / 2, (a + c + large) / 2, seuil, cle, 6.0, al)
        f.bloc(a + (m - large) / 2 - .4, c - (m - large) / 2 + .4, seuil - .6, seuil + 1.2, -1.0, .7, "pierre", 1, "fgdhb")
        b.quad([f.pt(a, z0, -d), f.pt(c, z0, -d), f.pt(c, z0, 0), f.pt(a, z0, 0)], [(1, 1), (12, 1), (12, 12), (1, 12)], "pierre", mousse=.6)
        Face(b, f.pt(c, 0, -d), (-1, 0)).pan(0, m, z0, z1, "muraille", zt=0, mousse=.5)
        if i:                                                            # le retour entre deux travées de profondeur inégale
            za, zc = min(bas[i - 1], z0), max(bas[i - 1], z0)
            s = 1 if bas[i - 1] > z0 else -1
            g = Face(b, f.pt(a, 0, -d if s > 0 else 0), (0, -1) if s > 0 else (0, 1))
            g.pan(0, d, za, zc, "muraille", zt=0, mousse=.5)
        for _ in range(2):
            b.poser(L.liane(int(al.integers(1e6)), float(al.uniform(6, 17)), float(al.uniform(2.5, 5))), float(al.uniform(a, c)) - w / 2, -.4, z0 + .5)
    for i, a in enumerate(x):                                            # les piles : larges et saillantes
        z0 = min(bas[max(0, i - 1)], bas[min(arches - 1, i)])
        e, s = 2.0, a if 0 < i < arches else (a + 2.0 if i == 0 else a - 2.0)
        f.bloc(s - e, s + e, z0, z1 - 1.5, 0, 1.9, "muraille", 0, "fgd", mousse * .5)
    for s, i in ((0, 0), (1, arches - 1)):                               # les deux flancs
        Face(b, f.pt(w * s, 0, 0 if s else -d), (0, 1) if s else (0, -1)).pan(0, d, bas[i], z1, "muraille", zt=0, mousse=mousse)
    f.bloc(-.4, w + .4, z1 - 1.7, z1 - .6, 0, 1.0, "pierre", 1, "fgdhb")
    f.bloc(0, w, z1 - .6, z1 + 1.2, -.8, .3, "pierre", 1, "fgdh")
    for i in range(max(2, round(w / 9))):                                # balustrade : un dé tous les dix-huit mètres
        q = w * i / max(1, round(w / 9) - 1)
        f.bloc(q - .7, q + .7, z1 - .6, z1 + 2.1, -.9, .5, "pierre", 1, "fgdh")
    L.dalle(b, -w / 2, w / 2, 0, d, z1, "sol", SOLS["pave"], .2)
    return courber(b.fige(), x - w / 2, recul) if recul else b.fige()


def courber(t: dict, noeuds, recul) -> dict:
    """La pièce recule de recul(x) vers +y, en ligne brisée aux `noeuds` : les pans restent plats et jointifs, les normales suivent."""
    v = np.array([float(recul(x)) for x in noeuds])
    P, N, R = t["P"].copy(), t["N"].copy(), t["R"].copy()
    pente = np.diff(v) / np.diff(noeuds)
    k = np.clip(np.searchsorted(noeuds, P[..., 0].mean(1), "right") - 1, 0, len(pente) - 1)
    P[..., 1] += np.interp(P[..., 0], noeuds, v)
    N[..., 0] -= pente[k][:, None] * N[..., 1]
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    R[:, 2] += np.interp(R[:, 1], noeuds, v)
    return {**t, "P": P, "N": N, "R": R}


# ================================================================ les logis
def galerie(graine, w=38.0, d=9.5, pied=3.2, etages=1, ht=10.0, bande="bois", lum=.34, avance=1.0, aile=None) -> dict:
    """Une longue galerie de bois en encorbellement sur un pied de pierre : peu de fenêtres, grandes, et un toit bleu aussi haut que le mur.

    aile : d'un côté (-1 ou 1), un corps en pignon s'avance et casse la ligne ; tiré au sort sinon."""
    al, b = np.random.default_rng(graine), Bati()
    c, ar, he = int(al.integers(8)), int(al.integers(8)), 4.9
    h = pied + he * etages
    aile = (float(al.choice([-1, 1])) if w > 20 and al.random() < .6 else 0) if aile is None else aile

    def etage(w, d, x, y, saut=()):
        """Un corps : pied de pierre à arches, étages de bois aux fenêtres espacées."""
        for k, (f, l) in enumerate(L._faces(b, w, d, x, y)):
            f.pan(0, l, -4, 0, "muraille", zt=0)
            n = max(1, round(l / 9.5))
            for i in range(n):
                if k == 2 or pied < 3:
                    f.pan(l * i / n, l * (i + 1) / n, 0, pied, "muraille", zt=2)
                else:
                    f.arc(l * i / n, l * (i + 1) / n, 0, pied, 4.4, pied * .36, 2.0, "muraille", lum=allume(al, lum), genre="verriere", fond="bois", pointe=.08, n=4)
        W, D = w + 2 * avance, d + 2 * avance
        for e in range(etages):
            z = pied + he * e
            for k, (f, l) in enumerate(L._faces(b, W, D, x, y)):
                f.pan(0, l, z, z + he, bande, c if bande != "bois" else c % 4, zt=6 if bande == "bois" else 3.0)
                f.bloc(-.15, l + .15, z - .4, z + .4, 0, .45, "bois", 3, "fhb")
                n = max(1, round(l / 5.9))
                for i in range(n if k not in saut else 0):
                    if al.random() < .84:
                        u, g = l * (i + .5) / n + float(al.uniform(-.35, .35)), 1.45
                        f.bloc(u - g, u + g, z + .8, z + 4.3, 0, .16, "bois", 3, "f")
                        f.lueur(u - g + .26, u + g - .26, z + 1.05, z + 4.05, .2, ("carreaux", "haute")[graine % 2], allume(al, lum))
        b.pave(x - W / 2, x + W / 2, y - D / 2, y + D / 2, pied - .4, h, "bois", 3, "b")
        return W, D
    W, D = etage(w, d, 0, 0, (2,))
    L.toit(b, W, D, h, ht, 1.9, "croupe", ar, ep=.6)
    if aile:                                                             # le corps en pignon, son faîte un peu plus bas
        wa, da, xa = min(9.5, w * .34), d + 3.4, aile * (w / 2 - min(9.5, w * .34) / 2 - .4)
        Wa, Da = etage(wa, da, xa, -1.9, (1, 2, 3))
        t = Bati()
        L.toit(t, Wa, Da, h, ht * .90, 1.5, "proue", ar, (bande, c if bande != "bois" else c % 4), ep=.6)
        b.poser(t, xa, -1.9)
        Face(b, (xa - Wa / 2, -1.9 - Da / 2, 0), (1, 0)).lueur(Wa / 2 - 1.1, Wa / 2 + 1.1, h + .6, h + 3.9, .12, "haute", allume(al, lum + .2))
    elif w > 26 and al.random() < .7:
        b.poser(lucarne(int(al.integers(1e6)), ar, lum), float(al.uniform(-.3, .3)) * w, -D / 2 + .6, h + 1.2)
    if al.random() < .75:
        L._cheminee(b, -(aile or 1) * w * .24, d * .14, h + 2, h + ht + 2.2, .95)
    return b.fige()


def lucarne(graine, case, lum) -> dict:
    """Une grande lucarne à pignon, une seule fenêtre."""
    al, b = np.random.default_rng(graine), Bati()
    for f, l in L._faces(b, 3.8, 4.2, 0, 2.1):
        f.pan(0, l, 0, 3.3, "bois", 2, zt=5)
    Face(b, (-1.9, 0, 0), (1, 0)).lueur(.75, 3.05, .5, 3.0, .08, "haute", allume(al, lum + .15))
    t = Bati()
    L.toit(t, 3.8, 4.2, 3.3, 2.4, .6, "proue", case, ("bois", 2), faitage=False, ep=.3)
    b.poser(t, 0, 2.1)
    return b.fige()


def pagode(graine, w=13.0, h=19.0, ht=8.5, lum=.4, bande="colombage") -> dict:
    """Une tour carrée : fût de pierre nu, étage de bois en surplomb, toit à larges bords."""
    al, b = np.random.default_rng(graine), Bati()
    c, ar = int(al.integers(8)), int(al.integers(8))
    for f, l in L._faces(b, w, w):
        f.pan(0, l, -12, h, "muraille", zt=0, mousse=.15)
        for z in (h * .30, h * .62):
            f.lueur(l / 2 - .9, l / 2 + .9, z, z + 3.6, .05, "haute", allume(al, lum))
        f.bloc(-.4, l + .4, h - .8, h, 0, .7, "pierre", 1, "fgdhb")
    W = w + 2.2
    for f, l in L._faces(b, W, W):
        f.pan(0, l, h, h + 5.2, bande, c, zt=3)
        for i in range(3):
            f.lueur(l * (i + .5) / 3 - 1.0, l * (i + .5) / 3 + 1.0, h + 1.0, h + 4.2, .12, "haute", allume(al, lum))
    b.pave(-W / 2, W / 2, -W / 2, W / 2, h, h + 5, "bois", 3, "b")
    L.toit(b, W, W, h + 5.2, ht * .42, 3.2, "croupe", ar, ep=.5, faitage=False)
    L.fleche(b, 4, W * .27, h + 5.2 + ht * .24, ht * .95, .6, ar)
    return b.fige()


def tour(graine, r=5.0, h=26.0, hf=14.0, lum=.35, crenele=False) -> dict:
    """Une grosse tour ronde : fût nu, deux ceintures, chemin de ronde, toit en cône."""
    al, b = np.random.default_rng(graine), Bati()
    L.tour_ronde(b, r, -14, h, 14, "muraille" if al.random() < .5 else "pierre", int(al.integers(3)), ceinture=((h * .55, .35, .8), (h - 3.2, .5, .8)))
    L.tour_ronde(b, r + .9, h, h + 1.6, 14, "pierre", 1)
    nappe(b, [((r + .9) * math.cos(math.tau * i / 14), (r + .9) * math.sin(math.tau * i / 14)) for i in range(14)], h + .1)
    for k in range(int(h // 8)):
        a = math.radians(-90 + (k % 3 - 1) * 26)
        f = Face(b, (r * math.cos(a) + .9 * math.sin(a), r * math.sin(a) - .9 * math.cos(a), 0), (-math.sin(a), math.cos(a)))
        f.lueur(0, 1.8, 3 + 7.5 * k, 6.6 + 7.5 * k, .12, "haute", allume(al, lum))
    if not crenele:
        L.fleche(b, 14, r * .86, h + .4, hf, .9, int(al.integers(8)))
    return b.fige()


def courtine(b: Bati, a, c, z1, bas, al, tours=(), creneau=True):
    """Un rempart crénelé à gros merlons, avec ses tours."""
    mur(b, a, c, z1, bas, al, "percee", 15, lum=.25, parapet=False)
    mur(b, c, a, z1, bas, al, "plein", 30, parapet=False)
    l = math.hypot(c[0] - a[0], c[1] - a[1])
    f = Face(b, (*a, 0.0), (c[0] - a[0], c[1] - a[1]))
    n = max(2, round(l / 5.2))
    f.bloc(0, l, z1 - .2, z1, -3.0, 0, "pierre", 1, "h")
    for i in range(n if creneau else 0):
        x = l * (i + .5) / n
        f.bloc(x - 1.35, x + 1.35, z1, z1 + 2.3, -1.2, .4, "pierre", 1, "fgdh")
    for t, piece in tours:
        b.poser(piece, a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, z1 - 4, math.degrees(math.atan2(f.u[1], f.u[0])))


# ================================================================ la carapace nue
def dome(graine, a, c, h, cotes=6, rangs=40, fin=17) -> dict:
    """Quelques grandes écailles nues qui percent la ville : des plaques bombées, presque lisses, séparées par de larges joints de mousse."""
    from scipy import ndimage
    m, al = cotes * fin, np.random.default_rng(graine)
    f, t = np.meshgrid(np.arange(m + 1) * math.tau / m, np.linspace(0, math.pi / 2, rangs + 1))

    def bruit(pas):
        g = ndimage.gaussian_filter(al.standard_normal((rangs + 1, m)), pas, mode=("nearest", "wrap"))
        g /= g.std()
        return np.concatenate([g, g[:, :1]], 1)
    large, menu = bruit(4.5), bruit(1.1)
    phase = (f * cotes / math.tau + .20 * np.sin(2 * f + 1) + .07 * np.sin(5 * t + 2 * f) + .035 * large) % 1
    creux = np.minimum(phase, 1 - phase)                                 # 0 au sillon, 0,5 au milieu de l'écaille
    franc = np.clip(creux * 6, 0, 1)
    anneau = ((t * 3.4 + 1.1 * creux + .10 * large) % 1) ** 2.2          # quatre anneaux de pousse, à peine marqués
    bombe = 1 + .24 * np.clip((creux - .035) * 2.15, 0, 1) ** .42 + .012 * anneau * franc + .022 * large + .004 * menu
    r = np.maximum(np.cos(t), 0) ** .78 * bombe
    P = np.stack([a * r * np.cos(f), c * r * np.sin(f), h * np.sin(t) ** 1.08 * (.93 + .07 * bombe) - 8 * (t < 1e-6)], -1)
    P[-1] = P[-1].mean(0)
    du = np.roll(P[:, :-1], -1, 1) - np.roll(P[:, :-1], 1, 1)
    du = np.concatenate([du, du[:, :1]], 1)
    N = np.cross(du, np.gradient(P, axis=0))
    N[-1] = (0, 0, 1)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    b, rang = Bati(), np.floor(f * cotes / math.tau + .20 * np.sin(2 * f + 1) + .07 * np.sin(5 * t + 2 * f) + .035 * large)
    for j in range(rangs):
        for i in range(m):
            q = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
            k = rang[q[0]]                                               # l'écaille de ce carreau ; au-delà du sillon, la case s'arrête à son bord de mousse
            us = [float(np.clip(phase[x] + (rang[x] - k if abs(rang[x] - k) < 2 else -np.sign(rang[x] - k)), 0, 1)) for x in q]
            us = us if k % 2 else [1 - u for u in us]                    # une écaille sur deux est retournée : deux voisines ne se répètent pas
            b.quad([tuple(P[x]) for x in q], [(CASE * SOLS["ecaille"] + .6 + 14.8 * u, 14 * x[0] / rangs) for u, x in zip(us, q)], "sol",
                   mousse=float(np.clip(.60 - 1.9 * np.mean([creux[x] for x in q]) + .9 * max(0, j / rangs - .75), .05, .7)), n=[tuple(N[x]) for x in q])
    return b.fige()
