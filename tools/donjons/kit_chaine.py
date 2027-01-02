"""La chaîne de garde : elle dort dans une rigole qui coupe la salle du gardien d'un bord à l'autre. Toutes les treize mesures, elle se tend et balaie.

Repère de la rigole : origine au centre de la salle, X le long de la chaîne, vers le gouffre ; Z = 0 est le plan de marche.
Au repos, rien ne dépasse du sol : on marche dessus. L'annonce la soulève, le coup fauche une bande de trois mètres.
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .ferrures import boulon, clou
from .formes import SOL, Maille, accorde, alea, balayage, bloc, boite, courbe, grille, plan, pose, rectangle, tournage
from .kit_portes import maillon

VIDE, MARGELLE = 0.190, 0.155                               # demi-largeur de la rigole, largeur de sa bordure de pierre
DEMI = VIDE + MARGELLE                                      # ce qu'on ôte au dallage, de part et d'autre de l'axe
FOND = -0.335
LIEN, FER = 0.56, 0.043                                     # un maillon : sa longueur, le rayon de son fer
PAS = LIEN - 2 * FER * 1.06
REPOS = -0.165                                              # axe de la chaîne au repos
TENDUE = 0.55                                               # et quand elle se tend
BOUT = 17.05                                                # la rigole s'arrête au pied du mur


def tranche(m, n, c):
    """Garde ce qui vérifie x·n <= c. Un triangle à cheval est recoupé ; ses attributs sont interpolés."""
    n, r = np.asarray(n, float), Maille()
    for p, no, uv, co, t, mat in m.lots:
        s = p @ n - c
        dedans = s[t] <= 0
        k = dedans.sum(1)
        if (k == 3).all():
            r.lots.append((p, no, uv, co, t, mat))
            continue
        A = np.column_stack([p, no, uv, co])
        T, plus = [t[k == 3]], [A]
        o = len(A)
        for seuls in (1, 2):
            i = np.flatnonzero(k == seuls)
            if not len(i):
                continue
            pivot = (dedans[i] if seuls == 1 else ~dedans[i]).argmax(1)            # le sommet tout seul de son côté
            a, b, d = (t[i, (pivot + j) % 3] for j in range(3))
            f = lambda u, v: A[u] + (A[v] - A[u]) * (s[u] / (s[u] - s[v]))[:, None]
            x, y = f(a, b), f(a, d)
            plus += [x, y]
            q = len(i)
            ix, iy = o + np.arange(q), o + q + np.arange(q)
            o += 2 * q
            T += [np.stack([a, ix, iy], 1)] if seuls == 1 else [np.stack([ix, b, d], 1), np.stack([ix, d, iy], 1)]
        A, T = np.concatenate(plus), np.concatenate(T)
        if not len(T):
            continue
        garde, T = np.unique(T, return_inverse=True)
        A, T = A[garde], T.reshape(-1, 3)
        g = np.linalg.norm(np.cross(A[T[:, 1], :3] - A[T[:, 0], :3], A[T[:, 2], :3] - A[T[:, 0], :3]), axis=1) > 1e-10
        no = A[:, 3:6] / np.linalg.norm(A[:, 3:6], axis=1, keepdims=True).clip(1e-9)
        r.lots.append((A[:, :3], no, A[:, 6:8], A[:, 8:], T[g], mat))
    return r


def ouvre(fabrique, *args, angle=0.0, d=0, **options):
    """Un morceau de sol, fendu par la rigole. `angle` : celui de la chaîne, en degrés, dans le repère du morceau."""
    m = fabrique(*args, d=d, **options)
    a = np.radians(angle)
    n = np.array([-np.sin(a), np.cos(a), 0.0])
    return tranche(m, n, -DEMI).joint(tranche(m, -n, -DEMI))


def caniveau(v=0, d=0, l=1.0):
    """Un mètre de rigole : deux bordures de dalle polies par la chaîne, des flancs de pierre, un fond de fer creusé en gouttière."""
    m, r = Maille(), alea("caniveau", v)
    for g in (-1, 1):
        coupe = r.uniform(0.38, 0.62) * l
        for x0, x1 in ((0, coupe), (coupe, l)):
            y0, y1 = sorted((g * VIDE, g * DEMI))
            bloc(m, rectangle(x0 - l / 2, y0, x1 - l / 2, y1), SOL, r.uniform(-0.007, 0.002), "Dalle", r, joint=0.006, biseau=0.014, fond=-0.12, d=d, penche=0.0008, ton=r.uniform(0.10, 0.45), tourne=0.0)
    if d < 3:
        x = np.linspace(-l / 2, l / 2, (11, 5, 2)[d])
        for g in (-1, 1):                                   # le flanc : la chaîne y a mordu
            c = plan((0, g * VIDE, 0), (1, 0, 0), (0, 0, 1), (0, -g, 0))
            z = np.linspace(FOND, -0.02, (7, 4, 2)[d])
            creuse = lambda q: -0.010 + 0.010 * volume(np.column_stack([q, np.full(len(q), 2.0 * g + v)]), 0.12, 2, 5) - 0.014 * np.exp(-((q[:, 1] + 0.17) / 0.05) ** 2)
            grille(m, c, x, z, "Calcaire", h=creuse, c=lambda q: np.column_stack([np.full(len(q), 0.25), np.clip(0.55 - 1.6 * (q[:, 1] + 0.02), 0.5, 1.0), 0.5 * np.exp(-((q[:, 1] + 0.17) / 0.05) ** 2), 0 * q[:, 0]]))
        y = np.linspace(-VIDE - 0.02, VIDE + 0.02, (9, 5, 3)[d])
        fond = lambda q: FOND + 0.05 * (q[:, 1] / VIDE) ** 2 + 0.006 * np.sin(q[:, 0] * 2 * np.pi / l * 2 + q[:, 1] * 9)
        grille(m, SOL, x, y, "Fer", h=fond, c=lambda q: np.column_stack([np.full(len(q), 0.3), 0.35 + 0.5 * (q[:, 1] / VIDE) ** 2, 0.75 * np.exp(-(q[:, 1] / 0.07) ** 2), 0 * q[:, 0]]))
        if d < 2:
            for x0 in (-l / 4, l / 4):
                for g in (-1, 1):
                    clou(m, (x0, g * 0.13, FOND + 0.045), (0, -0.4 * g, 1), 0.014, d, "Fer")
    return m


def _repos(x):
    """Hauteur de l'axe de la chaîne au repos : elle ne remonte qu'aux deux bouts, pour entrer dans ses écubiers."""
    return REPOS + 0.30 * lisse(np.abs(x), BOUT - 2.2, BOUT + 0.5)


def chaine_garde(d=0):
    """Toute la chaîne d'un seul tenant, longue de 35 m : le jeu la tend et la fouette en déplaçant ses sommets selon X. Un maillon sur deux est couché de l'autre côté."""
    m, r = Maille(), alea("chaine_garde")
    modele = [maillon(LIEN, FER, d, etai=False, large=0.58, ton=t) for t in (0.34, 0.50, 0.66)]
    n = int((2 * BOUT + 1.6) / PAS)
    for i in range(n):
        x = (i - (n - 1) / 2) * PAS
        z, e = _repos(x), 0.01
        pente = np.degrees(np.arctan2(_repos(x + e) - _repos(x - e), 2 * e))
        m.joint(modele[int(r.integers(3))], pose(x, 0, z) @ pose(0, 0, 0, tangage=90 - pente) @ pose(0, 0, 0, lacet=45 + 90 * (i % 2) + r.uniform(-4, 4)))
    for j, (p, no, uv, c, t, mat) in enumerate(m.lots):    # la chaîne a fauché le sol huit siècles durant : son dessous brille, son dessus rouille
        bas = np.clip(-(p[:, 2] - _repos(p[:, 0])) / 0.13, -1, 1)
        c = np.array(c)
        c[:, 2] = np.clip(0.30 + 0.55 * bas + 0.25 * volume(p, 0.15, 2, 3), 0, 1)
        c[:, 1] = np.clip(0.34 - 0.30 * bas + 0.25 * volume(p, 0.22, 2, 4), 0, 1)
        m.lots[j] = (p, no, uv, c, t, mat)
    return m


def _gueule(m, rayon, tube, d, y=0.0, matiere="Fer", aplat=0.72):
    """Une lèvre ronde, épaisse, usée en bas par la chaîne. Axe Y, l'ouverture regarde -Y."""
    n, k = (48, 28, 16, 10)[d], (14, 9, 6, 5)[d]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    use = 0.030 * np.exp(-((np.angle(np.exp(1j * (a + np.pi / 2)))) / 0.32) ** 2)
    q = np.column_stack([(rayon + use) * np.cos(a), np.full(n, y), (rayon + use) * np.sin(a)])
    lot = len(m.lots)
    balayage(m, q, np.column_stack([np.full(n, tube), np.full(n, tube * aplat)]), matiere, cotes=k, ferme=True, haut=(1, 0, 0))
    p, no, uv, c, t, mat = m.lots[lot]
    c = np.array(c)
    b = np.exp(-((np.angle(np.exp(1j * (np.arctan2(p[:, 2], p[:, 0]) + np.pi / 2)))) / 0.45) ** 2)
    dedans = np.clip((rayon - np.hypot(p[:, 0], p[:, 2])) / tube, 0, 1)
    c[:, 2] = np.clip(0.25 + 0.9 * b * dedans, 0, 1)
    c[:, 1] = np.clip(0.42 - 0.4 * b * dedans, 0, 1)
    m.lots[lot] = (p, no, uv, c, t, mat)


def ecubier(d=0):
    """Le trou du mur par où rentre la chaîne : une bouche de fer boulonnée sur la pierre, la rouille coule dessous. Origine au pied du mur, au droit de l'axe."""
    m, r = Maille(), alea("ecubier")
    z = 0.30
    q = Maille()
    a = np.linspace(0, 2 * np.pi, (37, 25, 13, 9)[d])
    plaque = 0.70 * (1 + 0.030 * np.cos(8 * a))             # la platine, à huit pans adoucis
    k = len(a)
    for y, e, s in ((-0.17, 1.0, 0), (-0.205, 0.965, 1)):
        q.lots.append((np.column_stack([e * plaque * np.cos(a), np.full(k, y), e * plaque * np.sin(a)]),))
    P = np.concatenate([np.column_stack([plaque * np.cos(a), np.full(k, 0.06), plaque * np.sin(a)]), *(x[0] for x in q.lots), np.column_stack([0.40 * np.cos(a), np.full(k, -0.205), 0.40 * np.sin(a)])])
    i = np.arange(k - 1)
    T = np.concatenate([np.concatenate([np.stack([o + i, o + i + 1, o + k + i + 1], 1), np.stack([o + i, o + k + i + 1, o + k + i], 1)]) for o in (0, k, 2 * k)])
    dehors = np.concatenate([np.column_stack([np.cos(a), 0 * a, np.sin(a)]), np.column_stack([0.7 * np.cos(a), 0 * a - 0.7, 0.7 * np.sin(a)]), np.column_stack([0.2 * np.cos(a), 0 * a - 1, 0.2 * np.sin(a)]), np.column_stack([0 * a, 0 * a - 1, 0 * a])])
    dehors /= np.linalg.norm(dehors, axis=1, keepdims=True)
    bruit = volume(P, 0.22, 2, 9)
    m.ajoute(P + np.column_stack([0 * bruit, -0.008 * bruit, 0 * bruit]), accorde(P, T, dehors), np.column_stack([P[:, 0], P[:, 2]]), "Fer", n=dehors, c=np.column_stack([np.full(len(P), 0.4), np.clip(0.45 + 0.5 * bruit - 0.5 * P[:, 2], 0.05, 1), np.repeat((0.0, 0.7, 0.5, 0.2), k), 0 * bruit]))
    _gueule(m, 0.415, 0.105, d, y=-0.245)
    tournage_ = Maille()                                    # le conduit, noir
    tournage(tournage_, [(0.415, 0.0), (0.395, 0.35), (0.36, 1.30), (0.0, 1.32)], "Fer", cotes=(30, 18, 12, 8)[d], c=(0.15, 0.95, 0.05, 0))
    conduit = tournage_.deplacee(pose(0, -0.25, 0, roulis=-90))
    for j, (p, no, uv, c, t, mat) in enumerate(conduit.lots):
        conduit.lots[j] = (p, -no, uv, c, t[:, ::-1], mat)
    m.joint(conduit)
    if d < 2:
        for t in np.radians(np.arange(8) * 45 + 22.5):
            boulon(m, (0.60 * np.cos(t), 0.02, 0.60 * np.sin(t)), (0.60 * np.cos(t), -0.212, 0.60 * np.sin(t)), 0.026, d)
    return m.deplacee(pose(0, 0, z))


def chaumard(d=0):
    """Au bord du gouffre, la chaîne passe entre deux rouleaux avant de tomber. Origine au pied du garde-corps, l'axe de la chaîne en Y."""
    m = Maille()
    for g in (-1, 1):
        boite(m, (0.16, 0.42, 1.16), "Fer", o=(g * 0.70, 0.05, 0.40), biseau=0.022, d=d, ton=0.35)
        tournage(m, [(0.085, -0.16), (0.120, -0.10), (0.104, 0.02), (0.088, 0.22), (0.090, 0.40), (0.106, 0.58), (0.120, 0.70), (0.088, 0.76)], "Cuivre", cotes=(28, 18, 10, 6)[d], o=(g * 0.455, 0.05, 0), c=(0.5, 0.15, 0.75, 0))
        balayage(m, [(g * 0.455, 0.05, -0.24), (g * 0.455, 0.05, 0.92)], 0.040, "Fer", cotes=(10, 8, 6, 4)[d], c=(0.4, 0.3, 0.5, 0))
        if d < 2:
            for z in (-0.02, 0.42, 0.80):
                boulon(m, (g * 0.70, 0.20, z), (g * 0.70, -0.165, z), 0.024, d)
    x = np.linspace(-0.82, 0.82, (15, 9, 5, 3)[d])
    balayage(m, np.column_stack([x, 0 * x + 0.05, 0.93 + 0.07 * np.cos(x / 0.82 * np.pi / 2)]), np.column_stack([np.full(len(x), 0.060), np.full(len(x), 0.155)]), "Fer", cotes=(10, 8, 6, 4)[d], haut=(0, 0, 1), c=(0.35, 0.25, 0.55, 0))
    x = np.linspace(-0.74, 0.74, (15, 9, 5, 3)[d])          # la barre du bas, creusée par le frottement
    balayage(m, np.column_stack([x, 0 * x + 0.05, -0.205 - 0.020 * np.exp(-(x / 0.16) ** 2)]), 0.095, "Fer", cotes=(14, 9, 6, 4)[d], haut=(0, 0, 1), c=lambda l, a: np.stack([np.full((len(l), len(a)), 0.4), np.broadcast_to(0.45 - 0.4 * np.exp(-((l[:, None] - 0.74) / 0.2) ** 2), (len(l), len(a))), np.broadcast_to(0.2 + 0.8 * np.exp(-((l[:, None] - 0.74) / 0.2) ** 2), (len(l), len(a))), np.zeros((len(l), len(a)))], -1))
    return m


def chaine_chute(d=0, n=26):
    """Ce qui pend dehors, du chaumard vers le fond du gouffre. Origine : où la chaîne quitte le chaumard, Y vers le vide."""
    m, r = Maille(), alea("chaine_chute")
    q = courbe([(0, -0.10, 0.0), (0, 0.30, 0.02), (0, 0.62, -0.28), (0, 0.72, -0.95), (0, 0.74, -3.0), (0, 0.74, -n * PAS)], 400)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    for i in range(n):
        a, b = (np.array([np.interp(t, s, q[:, k]) for k in range(3)]) for t in (i * PAS, (i + 1) * PAS))
        u = (b - a) / np.linalg.norm(b - a)
        m.joint(maillon(LIEN, FER, max(d, 1), large=0.58, ton=r.uniform(0.3, 0.7)), pose(*((a + b) / 2)) @ pose(0, 0, 0, roulis=-np.degrees(np.arctan2(u[1], u[2]))) @ pose(0, 0, 0, lacet=45 + 90 * (i % 2)))
    return m
