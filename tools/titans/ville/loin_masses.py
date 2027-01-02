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
            f.arc(x0, x1, z0, z1, large, max(z0 + 1, z1 - 2.6 - large * .62), 5.0, "muraille", fond="muraille", lum=allume(al, lum) * .8, pointe=.10, n=7, mousse=mousse)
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
        f.bloc(0, l, z1 - .6, z1 + 1.1, -.7, .25, "pierre", 1, "fh")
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


def pan_tombant(w, d, z1, creux, al, arches=5, mousse=.35) -> dict:
    """Un mur à grandes arches qui passe par-dessus le bord et pend dans le vide : piles en cul-de-lampe, dessous fermé, lianes.

    Façade à y = 0 vers −y, large de w ; le dessus à z1, les piles descendent vers `creux` (plus ou moins), d : vers l'intérieur."""
    b = Bati()
    f = Face(b, (-w / 2, 0, 0.0), (1, 0))
    # Une grande arche, une petite : les travées ne se répètent pas.
    poids = np.array([1.0 if i % 2 == int(arches % 4 == 3) else .52 for i in range(arches)]) * al.uniform(.9, 1.1, arches)
    x = np.r_[0, np.cumsum(poids)] / poids.sum() * w
    bas = [creux + float(al.uniform(-3, 5)) + 7 * abs(2 * (i + .5) / arches - 1) ** 2 for i in range(arches)]
    for i in range(arches):
        a, c, z0 = x[i], x[i + 1], bas[i]
        m = c - a
        large = m - 6.4 if m > 15 else m - 4.6
        seuil = z0 + (z1 - z0) * .24                                     # le bas de l'arche est un balcon plein
        f.pan(a, c, z0, seuil, "muraille", zt=0, mousse=mousse)
        f.arc(a, c, seuil, z1, large, max(seuil + 2, z1 - 5.0 - large * .60), 13.0, "muraille", fond="muraille", pointe=.06, n=9, lum=0, mousse=mousse * .6)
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
    for i, a in enumerate(x):                                            # les piles : larges, saillantes, finies en pointe sous le vide
        z0 = min(bas[max(0, i - 1)], bas[min(arches - 1, i)])
        e, s = 2.0, a if 0 < i < arches else (a + 2.0 if i == 0 else a - 2.0)
        f.bloc(s - e, s + e, z0, z1 - 1.5, 0, 1.9, "muraille", 0, "fgd", mousse * .5)
        prof = [(1.9, e, z0), (1.1, e * .68, z0 - 3.4), (.15, .25, z0 - 7.5)]
        for (d0, e0, za), (d1, e1, zb) in zip(prof, prof[1:]):
            f.poly([(s - e1, zb, d1), (s + e1, zb, d1), (s + e0, za, d0), (s - e0, za, d0)], "pierre", 1)
            b.quad([f.pt(s + e1, zb, d1), f.pt(s + e1, zb, 0), f.pt(s + e0, za, 0), f.pt(s + e0, za, d0)], [(17, 0), (19, 0), (19, 3), (17, 3)], "pierre")
            b.quad([f.pt(s - e1, zb, 0), f.pt(s - e1, zb, d1), f.pt(s - e0, za, d0), f.pt(s - e0, za, 0)], [(17, 0), (19, 0), (19, 3), (17, 3)], "pierre")
    for s, i in ((0, 0), (1, arches - 1)):                               # les deux flancs
        Face(b, f.pt(w * s, 0, 0 if s else -d), (0, 1) if s else (0, -1)).pan(0, d, bas[i], z1, "muraille", zt=0, mousse=mousse)
    f.bloc(-.4, w + .4, z1 - 1.7, z1 - .6, 0, 1.0, "pierre", 1, "fgdhb")
    f.bloc(0, w, z1 - .6, z1 + 1.2, -.8, .3, "pierre", 1, "fgdh")
    for i in range(max(2, round(w / 9))):                                # balustrade : un dé tous les dix-huit mètres
        q = w * i / max(1, round(w / 9) - 1)
        f.bloc(q - .7, q + .7, z1 - .6, z1 + 2.1, -.9, .5, "pierre", 1, "fgdh")
    L.dalle(b, -w / 2, w / 2, 0, d, z1, "sol", SOLS["pave"], .2)
    return b.fige()


# ================================================================ les logis
def galerie(graine, w=38.0, d=9.5, pied=4.8, etages=1, ht=8.0, bande="bois", lum=.34, avance=1.0) -> dict:
    """Une longue galerie de bois en encorbellement sur un pied de pierre : une rangée de hautes fenêtres, un grand toit bleu vu de côté."""
    al, b = np.random.default_rng(graine), Bati()
    c, ar, he = int(al.integers(8)), int(al.integers(8)), 4.9
    for k, (f, l) in enumerate(L._faces(b, w, d)):
        f.pan(0, l, -4, 0, "muraille", zt=0)
        n = max(1, round(l / 9.5))
        for i in range(n):
            if k == 2:
                f.pan(l * i / n, l * (i + 1) / n, 0, pied, "muraille", zt=2)
            else:
                f.arc(l * i / n, l * (i + 1) / n, 0, pied, 4.4, pied * .36, 2.0, "muraille", lum=allume(al, lum), genre="verriere", fond="bois", pointe=.08, n=4)
    W, D, h = w + 2 * avance, d + 2 * avance, pied + he * etages
    for e in range(etages):
        z = pied + he * e
        for k, (f, l) in enumerate(L._faces(b, W, D)):
            f.pan(0, l, z, z + he, bande, c if bande != "bois" else c % 4, zt=6 if bande == "bois" else 3.0)
            f.bloc(-.15, l + .15, z - .35, z + .35, 0, .4, "bois", 3, "fhb")
            if k != 2:
                n = max(2, round(l / 4.3))
                for i in range(n):
                    x = l * (i + .5) / n
                    f.bloc(x - 1.25, x + 1.25, z + .75, z + 4.15, 0, .12, "bois", 3, "f")
                    f.lueur(x - 1.02, x + 1.02, z + .95, z + 3.95, .16, ("carreaux", "haute")[graine % 2], allume(al, lum))
    b.pave(-W / 2, W / 2, -D / 2, D / 2, pied - .36, h, "bois", 3, "b")
    L.toit(b, W, D, h, ht, 1.9, "croupe", ar, ep=.5)
    for i in range(int(al.integers(0, 3)) if w > 26 else 0):
        b.poser(lucarne(int(al.integers(1e6)), ar, lum), (float(al.uniform(.12, .38)) + .5 * i - .5) * w, -D / 2 + .6, h + .9)
    if al.random() < .75:
        L._cheminee(b, float(al.choice([-1, 1])) * w * .24, d * .14, h + 2, h + ht + 2.2, .95)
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
            f.lueur(l * (i + .5) / 3 - 1.0, l * (i + .5) / 3 + 1.0, h + 1.0, h + 4.2, .12, "haute", allume(al, lum + .2))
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
def dome(graine, a, c, h, cotes=5, rangs=26, fin=14) -> dict:
    """De grandes écailles nues qui percent la ville : larges côtes lisses, creux moussus, anneaux de pousse. Normales douces."""
    m = cotes * fin
    f, t = np.meshgrid(np.arange(m + 1) * math.tau / m, np.linspace(0, math.pi / 2, rangs + 1))
    phase = (f * cotes / math.tau + .20 * np.sin(2 * f + 1) + .07 * np.sin(5 * t + 2 * f)) % 1
    creux = np.minimum(phase, 1 - phase)                                 # 0 au sillon, 0,5 au milieu de l'écaille
    onde = .5 + .5 * np.sin(f * 2 + graine) * np.cos(t * 2)
    bombe = 1 + .11 * np.sqrt(np.clip(creux * 2, 0, 1)) + .016 * np.sin(t * 30 + 9 * creux + 3 * onde) * np.clip(creux * 6, 0, 1) + .035 * np.sin(3 * f + 2 * t + graine)
    r = np.maximum(np.cos(t), 0) ** .78 * bombe
    P = np.stack([a * r * np.cos(f), c * r * np.sin(f), h * np.sin(t) ** 1.08 * (.94 + .06 * bombe) - 8 * (t < 1e-6)], -1)
    P[-1] = P[-1].mean(0)
    du = np.roll(P[:, :-1], -1, 1) - np.roll(P[:, :-1], 1, 1)
    du = np.concatenate([du, du[:, :1]], 1)
    dv = np.gradient(P, axis=0)
    N = np.cross(du, dv)
    N[-1] = (0, 0, 1)
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    b = Bati()
    for j in range(rangs):
        for i in range(m):
            q = ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))
            s, v = float(np.mean([creux[x] for x in q])), j / rangs
            vert = s < .035 + .09 * onde[j, i] + .28 * max(0, v - .78) + .03 * math.sin(j * 1.7 + i) or v > .94
            u0 = (CASE * SOLS["mousse"] if vert else CASE * 7) + 1 + (i % fin) * 1.5
            z0 = (j * 1.9) % 11
            b.quad([tuple(P[x]) for x in q], [(u0, z0), (u0 + 1.5, z0), (u0 + 1.5, z0 + 1.9), (u0, z0 + 1.9)], "sol" if vert else "pierre", mousse=1.0 if vert else float(np.clip(.55 - 2.2 * s + .3 * v, .05, .8)), n=[tuple(N[x]) for x in q])
    return b.fige()
