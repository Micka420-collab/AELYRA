"""Le Crabe de quille, la carapace : une petite coque renversée, sa quille, ses virures à clin, ses tolets."""
from __future__ import annotations

import numpy as np

from personnages.bruits import cretes, fbm, lisse
from personnages.maillage import interpole, unitaire

from . import sculpture as S

GRAINE = 21000
PROUE, POUPE = 34.0, -30.0


def table(noeuds, n=1200):
    """Interpolation douce d'une table, préparée une fois : elle est lue des millions de fois."""
    t = np.asarray(noeuds, float)
    x = np.linspace(t[0, 0], t[-1, 0], n)
    y = interpole(x, t)
    return lambda q: np.interp(q, x, y)


# mesures de la coque, de la poupe (-32) à la proue (35), en centimètres
largeur = table([(-32, 20.0), (-25, 25.0), (-14, 29.0), (-2, 30.0), (8, 28.0), (17, 22.4), (24, 15.2), (30, 7.4), (35, 1.6)])
livet = table([(-32, 28.4), (-20, 26.4), (-4, 25.4), (10, 26.4), (20, 28.4), (28, 30.6), (35, 32.6)])         # hauteur du plat-bord
crete = table([(-32, 42.5), (-24, 47.0), (-12, 49.6), (0, 49.0), (12, 46.0), (22, 41.6), (30, 37.2), (35, 35.2)])     # dessous de la quille
rondeur = table([(-32, 2.45), (-10, 2.6), (6, 2.3), (18, 1.80), (28, 1.45), (35, 1.35)])

# les pattes sortent comme des avirons : une échancrure dans le plat-bord, un tolet de chaque côté
DAMES = ((20.2, 4.3, 5.2), (4.6, 4.6, 6.0), (-11.0, 4.6, 5.8))
_x = np.linspace(-32, 35, 1200)
_bord = livet(_x) + sum(h * np.exp(-np.abs((_x - x) / l) ** 3.2) for x, l, h in DAMES)
_pente = np.gradient(_bord, _x)
bord = lambda q: np.interp(q, _x, _bord)                                       # ligne du plat-bord, échancrures comprises

VIRURES = np.array([0.0, 0.165, 0.325, 0.485, 0.645, 0.815, 1.0])
_X = np.arange(-34, 37, 0.1)


def _accidents():
    """Pour chaque côté et chaque virure : morsures du bord (cm) et joints entre écailles, tirés une fois pour toutes."""
    rng = np.random.default_rng(GRAINE + 1)
    morsure = np.zeros((2, 6, len(_X)))
    joint = np.full((2, 6, len(_X)), 9.0)
    rang = np.zeros((2, 6, len(_X)))
    for c in range(2):
        for i in range(6):
            for _ in range(rng.integers(1, 4)):
                x0, l, h = rng.uniform(-28, 27), rng.uniform(0.9, 2.6), rng.uniform(0.45, 1.35)
                e = (_X - x0) / l
                morsure[c, i] = np.maximum(morsure[c, i], h * np.clip(1 - np.abs(e) ** 2.2, 0, 1) * (0.8 + 0.35 * np.sin(5 * e + x0)))
            x = -31.0 + rng.uniform(4, 13)
            n = 0
            while x < 31:
                joint[c, i] = np.where(np.abs(_X - x) < np.abs(joint[c, i]), _X - x, joint[c, i])
                rang[c, i] = np.where(_X > x, n + 1, rang[c, i])
                n += 1
                x += rng.uniform(11, 21)
    return morsure, joint, rang


MORSURE, JOINT, RANG = _accidents()


def situe(p):
    """Place d'un point sur la coque : (distance au bordé, montée 0 au plat-bord -> 1 à la quille, x borné)."""
    x = np.clip(p[:, 0], -32, 35)
    b, z0, k, n = largeur(x), livet(x), crete(x), rondeur(x)
    y, h = np.abs(p[:, 1]), np.maximum(p[:, 2] - z0, 0)
    un, wn = (y / b) ** n, (h / (k - z0)) ** n
    g = (un + wn) ** (1 / n)
    d = np.where(g > 1e-6, np.hypot(y, h) * (1 - 1 / np.maximum(g, 1e-6)), -np.minimum(b, k - z0))
    return d, np.arctan2(np.sqrt(wn), np.sqrt(un)) * 2 / np.pi, x


def virures(t, x, y, p):
    """Bordage à clin : (numéro de virure, part 0 en bas -> 1 en haut, distance au bord inférieur, écart au joint, écaille)."""
    long = 0.5 * np.pi * np.sqrt(0.5 * (largeur(x) ** 2 + (crete(x) - livet(x)) ** 2))     # développé d'un demi-tour
    c = (y < 0).astype(int)
    q = np.column_stack([x, 40.0 * c, 30 * t])
    tt = t + (0.50 * fbm(q, 13.0, 2, GRAINE) + 0.10 * fbm(q, 1.5, 3, GRAINE + 1)) / long
    ix = np.clip(((x + 34) * 10).astype(int), 0, len(_X) - 1)
    i = np.clip(np.searchsorted(VIRURES, tt, side="right") - 1, 0, 5)
    i = np.where((i > 0) & ((tt - VIRURES[i]) * long < MORSURE[c, i, ix]), i - 1, i)          # bord cassé : on voit la virure du dessous
    a, b = VIRURES[i], VIRURES[i + 1]
    bas = (tt - a) * long - np.where(i > 0, MORSURE[c, i, ix], 0)
    return i, np.clip((tt - a) / (b - a), 0, 1), bas, JOINT[c, i, ix] + 0.35 * np.sin(2.2 * bas), RANG[c, i, ix] + 7 * i + 50 * c


def clin(t, x, y, p):
    """Épaisseur du bordage : chaque virure recouvre celle du dessous, et chaque écaille a sa propre épaisseur."""
    i, f, bas, joint, ident = virures(t, x, y, p)
    e = 0.95 * lisse(np.abs(x - 1), 34, 22) + 0.30
    levre = np.where(i > 0, 0.25 + 0.75 * lisse(bas, -0.02, 0.30), 1.0)                       # chant arrondi
    h = e * (1 - 0.94 * f ** 0.75) * levre
    h = h + 0.16 * (np.sin(ident * 12.9898) * 0.5 + 0.5) - 0.16 * np.exp(-(joint / 0.22) ** 2)
    return h


AXE_BEC = S.Axe([(27.0, 0, 37.4), (32.5, 0, 36.3), (36.6, 0, 34.3), (38.9, 0, 31.2), (38.9, 0, 27.9), (37.2, 0, 25.0)], (0, 0, 1), 0.12)
_hbec = table([(0, 2.2), (0.30, 2.5), (0.55, 2.35), (0.75, 1.85), (0.90, 1.10), (1, 0.30)])
_ebec = table([(0, 1.7), (0.30, 1.9), (0.55, 1.45), (0.75, 1.0), (0.90, 0.55), (1, 0.18)])


def bec(p):
    """Étrave : la quille passe par-dessus la proue et finit en bec de corne, tranchant devant, pour gratter les racines."""
    a, cote, h, bout, _ = AXE_BEC.situe(p)
    e = _ebec(a) * (1 - 0.62 * np.clip(h / _hbec(a), 0, 1) ** 1.3 * lisse(a, 0.25, 0.6))        # la section se pince vers l'avant
    d = S.section(cote, h, np.maximum(e, 0.10), _hbec(a), 2.0)
    d = np.where(bout > 0, np.hypot(np.maximum(d, 0), bout) + np.minimum(d, 0), d)
    return d - 0.10 * np.sin(a * 42.0) * lisse(a, 0.15, 0.3) * lisse(a, 1.0, 0.85)


def quille(p):
    """Barre dorsale : bec d'étrave à l'avant, talon relevé et percé à la poupe."""
    x = np.clip(p[:, 0], -33.0, 33.0)
    k = crete(np.clip(x, -32, 35))
    talon = 5.4 * lisse(x, -9.0, -28.5) ** 1.5
    haut = 2.6 + talon - 0.9 * lisse(x, 24, 33)
    haut = haut - 0.7 * lisse(cretes(np.column_stack([x, 0 * x, 0 * x]), 6.0, 2, GRAINE + 5), 0.35, 0.85)
    dz = p[:, 2] - k
    demi = 1.75 - 0.55 * lisse(dz, 0.5, 4.0)
    arriere = -31.0 - p[:, 0] + 0.22 * np.maximum(dz, 0)
    q = np.column_stack([np.maximum(p[:, 0] - 31.5, arriere), np.abs(p[:, 1]) - demi, dz - haut]) + 0.55
    d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - 0.55
    d = S.coupe(d, -(dz + 4.2), 0.8)
    trou = np.hypot(p[:, 0] + 26.6, dz - 4.1) - 1.75
    d = S.retire(d, trou, 0.7)
    return S.fond(d, S.autour(p, (34.0, 0, 32.0), 13.0, bec), 1.6)


def etambot(p):
    """Montant de poupe et ses deux ferrures : le gouvernail manque, la queue du crabe a pris sa place."""
    x0 = POUPE + 0.14 * (p[:, 2] - 34)                                          # plan du tableau
    q = np.column_stack([p[:, 0] - x0 + 0.5, p[:, 1], p[:, 2] - 37.0])
    d = S.pave(q, (0, 0, 0), (1.5, 1.35, 10.0), 0.7)
    for z in (42.0, 33.0):
        y0 = np.column_stack([p[:, 0] - x0 + 2.6, p[:, 1], p[:, 2] - z])
        d = S.fond(d, S.tore(y0, (0, 0, 0), (0, 0, 1), 1.25, 0.55), 0.35)
        d = S.fond(d, S.pave(y0, (1.8, 0, 0), (0.45, 3.4, 0.85), 0.3), 0.25)
    return d


def tolets():
    """Épines du bord, plantées comme des tolets : (ligne, rayon au pied), jamais pareilles d'un bord à l'autre."""
    r = []
    rng = np.random.default_rng(GRAINE + 9)
    for s in (1, -1):
        for x, l in ((27.0, 3.0), (12.6, 6.0), (-3.2, 7.4), (-18.8, 6.8), (-26.0, 4.2)):
            x = x + rng.uniform(-0.6, 0.6)
            l = l * rng.uniform(0.85, 1.12)
            b, z = float(largeur(x)), float(livet(x))
            pente = float(largeur(x + 0.5)) - float(largeur(x - 0.5))
            dehors = unitaire(np.array([0.45 - 0.7 * pente, s, 0.10]))
            pied = np.array([x, s * (b - 1.2), z + 0.5])
            pts = [pied, pied + dehors * l * 0.5 + [0, 0, 0.1 * l], pied + dehors * l * 0.92 + [0.10 * l, 0, 0.36 * l]]
            r.append((S.Axe(pts, (0, 0, 1), 0.6), 1.50 + 0.07 * l, bool(s < 0 and abs(x - 12.6) < 2)))     # un seul est cassé net
    return r


TOLETS = tolets()


def plat_bord(p):
    """Bourrelet qui ferme la coque, là où une barque a son plat-bord. Usé à plat par endroits."""
    x = np.clip(p[:, 0], -29.5, 33.0)
    b, z = largeur(x), bord(x)
    pente = largeur(np.clip(x + 0.5, -32, 35)) - largeur(np.clip(x - 0.5, -32, 35))
    # l'échancrure rentre avec la coque, qui se referme vers le haut
    rentre = 0.075 * np.maximum(z - livet(x), 0) ** 1.6
    d = (np.abs(p[:, 1]) - b + 0.2 + rentre) / np.sqrt(1 + pente ** 2)
    r = 1.45 + 0.22 * fbm(np.column_stack([x, np.sign(p[:, 1]) * 9, 0 * x]), 7.0, 2, GRAINE + 11)
    dz = 0.82 * (p[:, 2] - z) / np.sqrt(1 + (0.82 * np.interp(x, _x, _pente)) ** 2)
    return np.sqrt((p[:, 0] - x) ** 2 + d ** 2 + dz ** 2) - r


# les yeux sortent par deux écubiers, comme la chaîne d'une ancre
ECUBIER = np.array([25.0, 12.6, 34.4])
REGARD = unitaire(np.array([0.72, 0.62, 0.30]))


def _miroir(a, s):
    return a * [1, s, 1]


# (abscisse, écart, hauteur) des hanches des quatre pattes de gauche
HANCHES = {"av": (11.0, 16.8, 17.0), "ma": (2.0, 18.0, 16.6), "mr": (-7.2, 17.8, 16.8), "ar": (-15.8, 15.0, 18.0)}
EPAULE = np.array([19.0, 13.0, 18.5])


# sutures du plastron : (x au milieu, x entre deux hanches)
SUTURES = np.array([(11.2, 15.4), (6.0, 6.5), (0.6, -2.6), (-4.9, -11.5), (-10.0, -19.5)])


def sternites(p):
    """(distance à la suture la plus proche, montée 0..1 dans la plaque vers l'arrière, numéro de plaque)."""
    l = np.clip(np.abs(p[:, 1]) / 16.0, 0, 1.15)
    x = SUTURES[:, 0][None] + (SUTURES[:, 1] - SUTURES[:, 0])[None] * (l ** 1.25)[:, None]
    e = p[:, :1] - x
    n = (e < 0).sum(1)                                                       # 0 devant toutes les sutures
    haut = np.where(n > 0, x[np.arange(len(p)), np.maximum(n - 1, 0)], 24.0)
    bas = np.where(n < len(SUTURES), x[np.arange(len(p)), np.minimum(n, len(SUTURES) - 1)], -28.0)
    f = np.clip((haut - p[:, 0]) / np.maximum(haut - bas, 0.5), 0, 1)
    return np.abs(e).min(1), f, n


def dessous(p):
    """Plastron : ventre bombé entre les pattes, un sillon au milieu, une emboîture par patte et par pince."""
    d = S.ellipsoide(p, (-2.0, 0, 25.0), (25.0, 19.5, 12.0))
    d = S.fond(d, S.ellipsoide(p, (13.5, 0, 24.5), (12.0, 13.5, 9.0)), 3.0)
    y = np.abs(p[:, 1])
    q = np.column_stack([p[:, 0], y, p[:, 2]])
    for (x, l, z), c in zip(HANCHES.values(), (0.72, 0.16, -0.30, -1.05)):
        dehors = unitaire(np.array([c, 1.0, 0.10]))
        o = np.array([x, l, z])
        d = S.fond(d, S.capsule(q, o - 9.0 * dehors + [0, 0, 2.0], o - 0.6 * dehors, 4.2, 3.7), 1.4)
        d = S.retire(d, S.boule(q, o + 1.5 * dehors, 3.1), 0.5)
    dehors = unitaire(np.array([0.8, 1.0, 0.15]))
    d = S.fond(d, S.capsule(q, EPAULE - 7 * dehors + [0, 0, 1.5], EPAULE - 0.4 * dehors, 5.0, 4.2), 1.4)
    d = S.retire(d, S.boule(q, EPAULE + 2.0 * dehors, 3.7), 0.5)
    # sternites : chaque plaque recouvre un peu la suivante ; devant, un bouclier en trapèze
    s, f, _ = sternites(p)
    bas = lisse(p[:, 2], 26.0, 21.5) * lisse(y, 16.5, 13.0)
    d = d + bas * (0.62 * np.exp(-(s / 0.42) ** 2) - 0.30 * f)
    a, b = np.array([27.0, 3.4]), np.array([11.2, 11.0])
    n = np.array([b[1] - a[1], a[0] - b[0]]) / np.hypot(*(b - a))
    v = (np.column_stack([p[:, 0], y]) - a) @ n                                   # négatif dans le bouclier
    d = d + lisse(p[:, 0], 10.6, 12.0) * lisse(p[:, 2], 27.0, 24.0) * (0.60 * np.exp(-(v / 0.40) ** 2) - 0.40 * lisse(v, 0.0, -0.7) * lisse(v, -9.0, -3.0))
    return d + bas * 0.75 * np.exp(-(y / 0.55) ** 2) * lisse(p[:, 0], 14, 8)


def coque(p):
    """Le bordé seul, plein jusqu'au plan du livet, avec ses virures et ses membrures."""
    d, t, x = situe(p)
    membrures = 0.30 * np.cos(2 * np.pi * (p[:, 0] - 3.0 * t) / 8.6) * lisse(t, 0.05, 0.2) * lisse(t, 1.0, 0.8)
    d = d - clin(t, x, p[:, 1], p) - membrures
    d = np.maximum(d, p[:, 0] - 34.5)
    # la poupe est coupée net : un cadre en relief, puis cinq bordages debout, séparés par des joints creux
    joint = np.abs((np.abs(p[:, 1]) + 3.1) % 6.2 - 3.1)
    creux = 0.8 * lisse(d, -1.6, -2.6) + 0.35 * lisse(d, -2.4, -3.2) * np.exp(-(joint / 0.30) ** 2)
    d = S.coupe(d, POUPE + 0.14 * (p[:, 2] - 34) + creux - p[:, 0], 1.3)
    return S.coupe(d, (bord(x) - 0.4 - p[:, 2]) / np.sqrt(1 + np.interp(x, _x, _pente) ** 2), 0.8)


def carapace(p):
    d = S.fond(coque(p), plat_bord(p), 0.9)
    d = S.fond(d, quille(p), 0.8)
    d = S.fond(d, S.autour(p, (-30.0, 0, 38.0), 15.0, etambot), 0.6)
    for a, r, cassee in TOLETS:
        d = S.fond(d, S.autour(p, a.point(0.45), 0.6 * a.long + r + 0.6, lambda q: _tolet(q, a, r, cassee)), 1.2)
    for s in (1, -1):
        o, n = _miroir(ECUBIER, s), _miroir(REGARD, s)
        d = S.fond(d, S.tore(p, o + 0.2 * n, n, 3.35, 0.95), 1.0)
        d = S.retire(d, S.capsule(p, o - 3.4 * n, o + 5 * n, 2.75, 2.95), 0.5)
    return d


def _tolet(p, a, r, cassee):
    s, _, _, _, e = a.situe(p)
    q = e - r * (1 - s) ** 0.72 * (1 + 0.5 * (1 - s) ** 6) - 0.12
    return np.maximum(q, (s - 0.42) * a.long + 0.35 * np.sin(p[:, 0] * 3.1)) if cassee else q


def corps(p):
    return S.fond(carapace(p), dessous(p), 1.2)


BOITE = (-39, -42, 9), (44, 42, 63)
