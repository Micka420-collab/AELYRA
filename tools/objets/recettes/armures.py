"""Équipements portés au torse et le bouclier. Chaque vêtement est taillé sur le corps de mesure, ouvert comme sur un mannequin invisible."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse, mel
from .communs import TAU
from .tailleur import Gaine, Patron, bras, clous, cordon, cote, feutre, ligne, pan, plis_bras, points

G = M.agrandi
FEUTRE = ("feutre_indigo", feutre, dict(graine=4, bas=78.0))
TOLE = ("tole_coque", G, dict(recette=M.fer, echelle=3.4, graine=6, rouille=0.75, martele=0.6, use=0.95))
CUIVRE = ("cuivre_marin", G, dict(recette=M.cuivre, echelle=3.0, graine=3, oxy=0.75, use=0.95))
BOIS = ("bois_quille", G, dict(recette=M.bois, echelle=3.2, graine=5, sens="z", use=0.9))
CUIR = ("cuir_fort", G, dict(recette=M.cuir, echelle=2.8, graine=8, clair=(0.150, 0.072, 0.034), sombre=(0.045, 0.020, 0.011)))
CORDE = ("corde_marine", G, dict(recette=M.corde, echelle=2.2, graine=2))
FIL = ("fil_lin", G, dict(recette=M.corde, echelle=1.6, graine=5, clair=(0.52, 0.42, 0.27), sombre=(0.24, 0.17, 0.10)))

BUSTE = [(153.0, -1.4, 7.8, 7.8, 8.4), (150.2, -1.3, 9.4, 9.2, 11.4), (147.2, -1.1, 11.2, 10.4, 15.6), (143.0, -0.6, 12.9, 11.8, 19.2), (137.0, 0.0, 14.4, 12.8, 20.8), (129.0, 0.8, 15.2, 13.4, 20.2), (119.0, 1.4, 14.4, 13.0, 18.2),
         (109.0, 1.8, 13.2, 12.6, 17.0), (101.0, 1.8, 14.0, 14.0, 18.8), (93.0, 1.6, 15.2, 15.8, 21.0)]
VUE = dict(az=28, el=9, expo=0.15)


def moule(o, corps_, *rien):
    return o


def balanes(o, places, graine=0, nom="balanes"):
    """Coquilles de mer restées sur la tôle. `places` : (point, normale, rayon)."""
    l = []
    for k, (p, n, r) in enumerate(places):
        b = F.tour([(r * 1.10, -0.35 * r), (r * 0.98, 0.10 * r), (r * 0.68, 0.80 * r), (r * 0.54, 0.95 * r), (r * 0.42, 0.82 * r), (r * 0.30, 0.42 * r), (0, 0.34 * r)], n=None if F.fin() else 5, section=lambda a, k=k: 1 + 0.08 * np.sin(6 * a + k),
                   relief=lambda t, s, q, z, r=r: 0.05 * r * np.cos(16 * t) * (q > 0.45 * r))
        l.append(b.matrice(F.vers(n), p))
    o.ajoute(nom, F.reunit(l), ("balane", G, dict(recette=M.ivoire, echelle=2.0, clair=(0.62, 0.58, 0.48), sombre=(0.26, 0.22, 0.17), graine=graine)), vif=60)


def bordage(o, nom, forme, a0, a1, v0, v1, h0, h1, matiere, ep=0.60, leger=(6, 1), graine=0, bosse=0.35, mange=0.5, dense=None):
    """Bande de tôle posée à clin : le bord haut passe sous la bande du dessus, le bord bas déborde."""
    f_ = lambda b, a: b(a) if callable(b) else b
    A = lambda i: a0 + (a1 - a0) * i
    larg = abs(float(np.mean(f_(v1, np.radians(A(np.linspace(0, 1, 9)))) - f_(v0, np.radians(A(np.linspace(0, 1, 9))))))) * forme.long

    def f(i, j):
        if F.fin():                                      # bords rongés
            i = i + (2 * i - 1) * 0.006 * fbm(np.stack([i * 0 + graine, j * larg / 3.0, i * 9.0], -1), 1.0, 3, graine) * (np.abs(2 * i - 1) > 0.9)
            j = j + 0.35 / larg * mange * fbm(np.stack([i * 26.0, 0 * j + graine, (j > 0.5) * 5.0], -1), 1.0, 4, graine + 1) * np.abs(2 * j - 1) ** 10
        a = np.radians(A(i))
        b, c = f_(v0, a), f_(v1, a)
        return forme(a, b + (c - b) * j, h0 + (h1 - h0) * np.clip(j, 0, None) ** 1.15)
    nu, nv = dense or (260, 90)
    m = F.nappe(f, nu, nv) if F.fin() else F.nappe(f, cote(leger[0]) + 1, cote(leger[1]) + 1)
    if ((m.v - forme.centre(m.v)) * m.normales()).sum() < 0:
        m.retourne()
    if F.fin():
        m.gonfle(bosse * (0.30 * fbm(m.v, 5.0, 3, graine) + 0.16 * fbm(m.v, 1.6, 4, graine + 3)) - 0.16 * lisse(fbm(m.v, 3.0, 4, graine + 8), 0.16, 0.36) * mange)
    k = F.epaissit(m, ep)
    if F.fin():
        k = Q._arrondi(k, 1)
    o.ajoute(nom, k, matiere, vif=35)
    return lambda i, j: (f(np.asarray(i, float), np.asarray(j, float)))


@recette("keel_coat", 118.0, budget=9000, **VUE)
def keel_coat(o):
    """Manteau de Quille : peu commun. Une coque de barque portée sur la poitrine : tôles à clin rivetées, étrave de bois au milieu.

    Le feutre du dessous est l'indigo du guet. Une seule épaule est blindée ; les coquillages y sont restés."""
    B = Patron(BUSTE + [(80, 1.4, 17.4, 18.6, 23.6), (66, 1.2, 19.8, 21.6, 26.4), (52, 1.0, 22.0, 24.4, 29.0)])
    v = B.v
    n3 = lambda a, w, g, e: fbm(np.stack([np.cos(a) * 14, np.sin(a) * 14, w * B.long], -1), e, 3, g)
    # le corps du manteau, fermé sous les tôles
    o.ajoute("corps", pan(B, 0, 360, 0.0, v(95.0), (420, 260), (18, 7), ferme=True, epais=0.9, h=lambda a, w, i, j: 0.45 * n3(a, w, 3, 7.0) + (0.25 * n3(a, w, 5, 2.2) if F.fin() else 0)), FEUTRE, vif=70)
    # quatre pans fendus, qui s'ouvrent en marchant
    for k, (a0, a1, bas) in enumerate(((5, 80, 55.0), (88, 176, 53.0), (184, 272, 52.0), (280, 355, 56.5))):
        def h(a, w, i, j, k=k):
            t = np.clip((w - v(96)) / (1 - v(96)), 0, 1)
            pl = np.cos(a * 13 + 0.9 * np.sin(3 * a + k) + 1.4 * t)
            return t ** 1.2 * (1.7 * pl + 0.9 * n3(a, w, 7 + k, 9.0)) + 0.8 * t + (0.22 * n3(a, w, 9, 2.0) if F.fin() else 0) - 0.5 * (1 - t) + (0.5 * lisse(np.abs(2 * i - 1), 0.955, 0.99) if F.fin() else 0)
        o.ajoute(f"pan{k}", pan(B, a0, a1, v(99.0), lambda a, k=k, b=bas: v(b) + 0.010 * np.sin(3 * a + k), (240, 260), (7, 5), h=h, epais=0.85), FEUTRE, vif=70)
        p, n = ligne(B, np.linspace(a0 + 2.2, a1 - 2.2, 60), v(bas + 2.6), 1.6)
        if F.fin():
            t = np.linspace(0, 1, 60)
            for bord in (a0 + 2.0, a1 - 2.0):
                a = np.radians(bord)
                w = v(94) + (v(bas + 2.5) - v(94)) * t
                q = B(a, w, h(np.full(60, a), w, np.full(60, 0.5), t) + 0.50)
                o.ajoute(f"piqure{k}{bord:.0f}", points(q, B.normale(np.full(60, a), w), 2.6, 1.5, 0.40, 0.30, graine=k), FIL, vif=60)
    # col haut, ouvert devant, bordé de cuivre
    C = Patron([(163.0, -2.6, 11.6, 12.6, 12.6), (158.0, -2.0, 10.4, 11.0, 11.4), (153.5, -1.5, 9.6, 9.8, 11.0), (149.0, -1.2, 10.2, 9.8, 12.8)])
    haut = lambda a: 0.17 * np.cos(a) ** 2 * (np.cos(a) > 0) + 0.02 * np.cos(4 * a)
    o.ajoute("col", pan(C, 24, 336, haut, 1.0, (300, 90), (12, 3), epais=1.1, h=lambda a, w, i, j: 0.25 * n3(a, w, 11, 5.0)), FEUTRE, vif=60)
    a = np.linspace(24, 336, 160)
    p, n = ligne(C, a, haut(np.radians(a)), 0.05)
    o.ajoute("lisere", F.tube(p, 0.72, n=None if F.fin() else 4, aplati=0.75), CUIVRE, vif=50)
    # cinq virures à clin de chaque côté : elles remontent vers l'étrave comme sur une coque
    leve = lambda z: (lambda a: v(z + 4.6 * np.maximum(np.cos(a), 0) ** 3 + 1.4 * np.maximum(-np.cos(a), 0) ** 2))
    vir = ((99.5, 109.8, 7, 172), (107.2, 117.6, 7, 172), (115.0, 125.4, 7, 172), (122.8, 133.0, 7, 172), (130.6, 140.6, 7, 58))
    for s in (1, -1):
        for k, (zb, zh, a0, a1) in enumerate(vir):
            g = 10 * k + (s > 0)
            su = bordage(o, f"virure{s}{k}", B, s * a0, s * a1, leve(zh), leve(zb), 1.15, 2.75, TOLE, leger=(9 if k < 4 else 4, 1), graine=g)
            t = np.linspace(0.02, 0.98, 200)
            q = su(t, np.full(200, 0.86))
            o.ajoute(f"clous{s}{k}", clous(q + 0.30 * B.normale(np.radians(s * (a0 + (a1 - a0) * t)), leve(zb)(np.radians(s * (a0 + (a1 - a0) * t)))), B.normale(np.radians(s * (a0 + (a1 - a0) * t)), leve(zb)(np.radians(s * (a0 + (a1 - a0) * t)))), 6.4 if F.fin() else 12.8, 0.72, 0.50), CUIVRE, vif=60)
        su = bordage(o, f"dosseret{s}", B, s * 118, s * 172, leve(140.6), leve(130.6), 1.15, 2.75, TOLE, leger=(4, 1), graine=70 + s)
    # l'étrave : une pièce de bois taillée, ferrée sur l'arête, qui finit en crosse sous le menton
    z = np.linspace(94.0, 147.0, 30)
    x = B(0.0, v(z), 0.0)[:, 0]
    sail = 3.0 + 4.6 * np.sin(np.pi * np.clip((z - 90) / 74, 0, 1)) ** 1.3
    dehors = np.stack([x + sail, z], 1)
    e = dehors[-1]
    t = np.linspace(0, 1, 40)
    cr = np.stack([e[0] + 0.4 + 2.9 * np.sin(4.9 * t) * (1 - 0.62 * t) + 1.2 * t, e[1] + 0.3 + 3.3 * (1 - np.cos(4.9 * t)) * (1 - 0.50 * t)], 1)
    cr2 = np.stack([e[0] - 3.4 + 5.6 * np.sin(1.2 + 3.2 * t) * (1 - 0.5 * t) - 3.2 * (1 - t), e[1] + 0.2 + 6.0 * t ** 0.8], 1)
    dedans = np.stack([x - 0.8, z], 1)
    con = np.concatenate([dehors, cr[2:34], [[e[0] + 1.4, e[1] + 5.2], [e[0] - 1.8, e[1] + 6.4], [e[0] - 4.4, e[1] + 3.2]], dedans[::-1]])
    c = P.Contour(P.trace(con, 0.35 if F.fin() else 0.9))
    et = P.plaque(c, lambda d, x_, z_: 0.55 + 1.55 * np.clip(d / 3.2, 0, 1) ** 0.75, relief=lambda x_, z_, d, s_: 0.10 * fbm(np.stack([x_ * 1.4, z_ * 0.22, 0 * x_ + s_], -1), 1.6, 4, 7) - 0.12 * lisse(cretes(np.stack([x_, z_ * 0.12, 0 * x_], -1), 2.0, 3, 9), 0.72, 0.95), pas=0.34 if F.fin() else None)
    o.ajoute("etrave", et, BOIS, vif=45)
    fer = np.stack([dehors[2:-1, 0] + 0.10, 0 * z[2:-1], dehors[2:-1, 1]], 1)
    o.ajoute("ferrure", F.tube(F.courbe(fer, 120 if F.fin() else 9), 1.05, section=F.carre(4), aplati=0.36, haut=(1, 0, 0), n=None if F.fin() else 4), CUIVRE, vif=45)
    if F.fin():
        q = F.courbe(fer, 200)
        o.ajoute("clous_etrave", clous(q + [0.32, 0, 0], np.tile([1.0, 0, 0], (200, 1)), 5.2, 0.55, 0.40), CUIVRE, vif=60)
    # la ceinture : le cercle de cuivre des objets peu communs, amarré par un bout de corde
    ce = pan(B, 14, 346, v(103.6), v(98.6), (420, 40), (16, 1), epais=0.55, h=lambda a, w, i, j: 3.15 + 0.25 * np.sin(np.pi * j))
    if F.fin():
        ce.gonfle(0.10 * fbm(ce.v, 2.4, 4, 5))
    o.ajoute("ceinture", ce, CUIVRE, vif=45)
    for k, dz in enumerate((-1.3, 0.1, 1.5)):
        t = np.linspace(-1, 1, 30)
        q = B(np.radians(t * 17), v(101.1 + dz + 0.8 * t), 3.6 + 3.4 * np.exp(-(t * 3.0) ** 2))
        o.ajoute(f"amarre{k}", cordon(q, 0.72, poils=0.10), CORDE, vif=60)
    q = np.array([B(np.radians(4.0), v(101), 7.2), B(np.radians(8), v(97.5), 7.6), B(np.radians(10), v(91), 5.8), B(np.radians(12), v(84.5), 5.4)])
    o.ajoute("bout", cordon(F.courbe(q, 40), 0.70, poils=0.14), CORDE, vif=60)
    # les tassettes : trois tôles pendues de chaque côté
    for s in (1, -1):
        for k, (am, zb) in enumerate(((44, 74.5), (82, 72.0), (121, 74.0))):
            arr = lambda a, am=am, zb=zb, s=s: v(zb + 3.4 * ((np.degrees(a) * s - am) / 16.5) ** 2)
            bordage(o, f"tassette{s}{k}", B, s * (am - 16.5), s * (am + 16.5), v(97.2), arr, 1.9, 4.2, TOLE, leger=(3, 2), graine=31 + 5 * k + s, dense=(130, 170))
            for d in (-7, 7):
                t = np.linspace(0, 1, 14)
                q = B(np.radians(s * (am + d)), v(99.8 - 6.5 * t), 3.5 + 0.55 * np.sin(np.pi * t))
                o.ajoute(f"sangle{s}{k}{d}", F.tube(q, 1.05, section=F.carre(4), aplati=0.24, haut=tuple(B.normale(np.radians(s * (am + d)), v(97.0))), n=None if F.fin() else 4), CUIR, vif=45)
                if F.fin():
                    n = B.normale(np.radians(s * (am + d)), v(94.6))
                    o.ajoute(f"clou{s}{k}{d}", clous(np.stack([q[-3] + n * 0.3, q[-2] + n * 0.3]), np.stack([n, n]), 1.0, 0.62, 0.42), CUIVRE, vif=60)
    # manches de feutre, serrées de corde à l'avant-bras
    for s in (1, -1):
        g = bras(s, [(0, 8.6), (0.16, 8.5), (0.36, 7.7), (0.56, 7.0), (0.80, 6.0), (0.90, 5.7), (1.0, 6.5)])
        m = pan(g, 0, 360, 0.0, 1.0, (200, 360), (9, 9), ferme=True, epais=0.7, h=lambda a, t, i, j, s=s: 0.75 * plis_bras(t, a, 1.0, 3 + s) - 1.0 * np.exp(-((t - 0.885) / 0.022) ** 2))
        o.ajoute(f"manche{s}", m, FEUTRE, vif=70)
        for k in range(3):
            a = np.linspace(0, TAU, 60)
            o.ajoute(f"lien{s}{k}", cordon(g(a, 0.862 + 0.022 * k + 0.0035 * a / TAU * 6, -0.05), 0.62, poils=0.08), CORDE, vif=60)
    # une seule épaule blindée, quatre lames comme une barque retournée
    g = bras(1, [(0, 10.2), (0.18, 10.9), (0.36, 10.4), (0.5, 9.8), (1, 9.0)])
    for k in range(4):
        su = bordage(o, f"epaule{k}", g, -98 + 5 * k, 98 - 5 * k, 0.005 + 0.105 * k, 0.150 + 0.105 * k, 0.9 + 0.1 * k, 2.5 + 0.1 * k, TOLE, leger=(7, 1), graine=90 + k, dense=(260, 80))
        t = np.linspace(0.04, 0.96, 120)
        a = np.radians(-98 + 5 * k + (196 - 10 * k) * t)
        n = g.normale(a, np.full(120, 0.13 + 0.105 * k))
        o.ajoute(f"clous_epaule{k}", clous(su(t, np.full(120, 0.84)) + 0.3 * n, n, 5.6 if F.fin() else 11.0, 0.66, 0.46), CUIVRE, vif=60)
    pl = []
    for a, t, r in ((-20, 0.05, 1.35), (-34, 0.075, 1.0), (-8, 0.09, 0.95), (-26, 0.115, 0.75), (12, 0.20, 1.1), (24, 0.215, 0.8), (3, 0.225, 0.65), (-52, 0.19, 0.9)):
        a = math.radians(a)
        pl.append((g(a, t, 1.75 if t < 0.15 else 1.6), g.normale(a, t), r))
    balanes(o, pl, 3)
    # à droite, un simple bourrelet de corde
    g = bras(-1, [(0, 9.3), (1, 9.3)])
    for k in range(3):
        a = np.linspace(-2.3, 2.3, 50)
        o.ajoute(f"bourrelet{k}", cordon(g(a, 0.045 + 0.050 * k, 0.4 - 0.15 * k), 1.05, poils=0.12), CORDE, vif=60)
    o.reperes = dict(repere="corps", foyer=(16.0, 0.0, 125.0))
