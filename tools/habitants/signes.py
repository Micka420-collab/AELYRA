"""Signes de métier : ce qui dit d'un coup d'œil ce que quelqu'un fait de ses journées.

Le trousseau du garde, le crochet du docker, la plume derrière l'oreille, le collier de la fête. Chaque signe est une
fonction `f(e, **réglages)` qui modèle un petit objet en centimètres, lui trouve sa place sur ce que la personne porte
déjà, puis l'écarte juste assez pour qu'il ne traverse ni l'étoffe ni le corps. Une fiche les cite par leur nom :
`"signes": [{"signe": "cles"}, {"signe": "plume", "cote": "r"}]`.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial import cKDTree

from . import cheveux as poil
from . import facons, formes
from .facons import BRUN, ECRU, LIN, NOIR, fonce
from .garnitures import NEUTRE, Point
from .squelette import NOMS, RANG, unitaire
from .vestiaire import rayon_libre

Z = np.array([0, 0, 1.0])
VERT, PAILLE, ROUILLE = (0.20, 0.27, 0.10), (0.62, 0.47, 0.20), (0.42, 0.16, 0.07)


# ---- où accrocher --------------------------------------------------------------------------------------------------------
def _triangle(c, x):
    """Le triangle soudé d'une couche le plus proche d'un point."""
    return c.ts[cKDTree(c.x[c.ts].mean(1)).query(x)[1]]


def _rang(e, c) -> int:
    return next(i for i, k in enumerate(e.couches) if k is c)


def _couche(e, *noms):
    """La dernière pièce portée parmi ces noms."""
    return next((c for c in reversed(e.couches) if c.nom in noms), None)


def a_la_ceinture(e, angle, z=0.0) -> Point:
    """Devant la ceinture, la longe ou les liens du tablier, à `angle` degrés du nombril (positif vers sa gauche)."""
    c = _couche(e, "ceinturon", "longe") or _couche(e, "liens") or _couche(e, "tablier", "gilet", "tunique", "robe", "jupe", "chemise", "braies")
    a = np.radians(angle)
    d, lat = np.array([np.sin(a), -np.cos(a), 0.0]), -np.array([np.cos(a), np.sin(a), 0.0])
    zt = e.m.taille() + z
    if c.nom in ("ceinturon", "longe"):                          # là où elle passe vraiment, pas là où pendent ses bouts
        k = np.abs(c.x[:, 2] - zt) < 6
        zt = float(np.median(c.x[k, 2]))
    o = e.m.milieu(zt)
    q = c.x[c.ts].mean(1) - o
    k = (np.abs(q @ lat) < 1.6) & (q @ d > 0) & (np.abs(q[:, 2]) < 3.0)
    if not k.any():
        raise ValueError(f"rien à la taille, à {angle} degrés")
    i = np.flatnonzero(k)[np.argmax((q @ d)[k] - 0.3 * np.abs(q[k, 2]))]
    s = c.ts[i]
    w = c.os[s].mean(0)
    bas = e.peseur.pans((c.x[s].mean(0) - 12 * Z)[None], w[None].copy())[0]
    return Point(_rang(e, c), c.x[s].mean(0), np.column_stack([lat, d, Z]), 0.7 * w + 0.3 * bas, s)


def sur_la_tete(e, p, avant=(0, -1.0, 0), haut=(0, 0, 1.0)) -> Point:
    """Un point libre, tenu par la tête. Axes : sa gauche, l'avant, le haut."""
    h, a = np.asarray(haut, float), np.asarray(avant, float)
    a = unitaire(a - (a @ h) * h)
    w = np.zeros(len(NOMS))
    w[RANG["head"]] = 1.0
    return Point(-1, np.asarray(p, float), np.column_stack([np.cross(a, h), a, h]), w)


def _ecarte(e, pt: Point, objets, marge=0.10, pivot=0.8):
    """Un objet pendu se couche sur ce qu'il touche : il penche et s'avance juste assez pour ne plus entrer dans l'étoffe.

    Parmi toutes les pentes, on garde celle qui laisse l'objet le plus près du corps : rien ne pend dans le vide."""
    if marge < -9:                                              # déjà posé à la main : rien à écarter
        return objets
    for sens in (-1.0, 1.0):                                    # ce qui pend, puis ce qui dépasse au-dessus
        x = np.concatenate([q.x for q, *_ in objets])
        h = np.clip(sens * x[:, 2] - pivot, 0, None)
        dehors = h > 0.6                                        # plus près, c'est la ceinture elle-même qui le tient
        if not dehors.any():
            continue
        y, hd = x[dehors], h[dehors]
        mieux = (np.inf, 0.0, 0.0)
        for k in np.linspace(0.0, 1.1, 23):
            p = pt.p + (y + np.outer(k * hd, [0, 1.0, 0])) @ pt.R.T
            av = 0.0
            for _ in range(12):                                 # avance le long de la normale de la ceinture, jamais plus de 4 cm
                manque = marge - e.champ.lit(p + av * pt.R[:, 1]).min()
                if manque <= 0.01 or av > 4.0:
                    break
                av += max(manque, 0.05)
            cout = av + k * hd.mean() + 1e3 * max(manque, 0)
            if cout < mieux[0]:
                mieux = (cout, k, av)
        _, k, av = mieux
        for q, *_ in objets:
            hq = np.clip(sens * q.x[:, 2] - pivot, 0, None)
            q.x = q.x + np.outer(k * hq + av * np.clip(hq / 1.2, 0, 1), [0, 1.0, 0])
    return objets


def _accroche(e, pt: Point, objets, marge=0.10, pivot=0.8):
    """Écarte puis coud : `objets` = (coque, matière, teinte[, encore visible de loin])."""
    _ecarte(e, pt, objets, marge, pivot)

    def coudre(M):
        for q, nom, teinte, *gros in objets:
            M.coque(pt, q, nom, teinte, gros=gros[0] if gros else True)

    e.apres.append(coudre)


# ---- petites formes ------------------------------------------------------------------------------------------------------
def _rond(c, R, r, u=(1.0, 0, 0), v=(0, 0, 1.0), seg=16, tour=6, de=0.0, a=360.0):
    """Anneau, ou arc si `de` et `a` ne font pas un tour."""
    t = np.radians(np.linspace(de, a, seg + 1))
    ferme = abs(a - de) >= 359
    t = t[:-1] if ferme else t
    return formes.tube("anneau", np.asarray(c, float) + R * (np.cos(t)[:, None] * np.asarray(u, float) + np.sin(t)[:, None] * np.asarray(v, float)), r, tour, ferme=ferme)


def _tige(a, b, r, seg=6, n=2):
    t = np.linspace(0, 1, n)[:, None]
    return formes.tube("tige", np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t, r, seg)


def _plaque(contour, ep, nom="plaque"):
    """Une lame ou une plaque : contour (côté, haut) en boucle, épaisseur centrée, bords adoucis."""
    c = np.asarray(contour, float)
    m = c.mean(0)
    rangs = [(0.02, -0.5), (0.93, -0.5), (1.0, -0.22), (1.0, 0.22), (0.93, 0.5), (0.02, 0.5)]
    p = np.stack([np.column_stack([m[0] + (c[:, 0] - m[0]) * k, np.full(len(c), ep * h), m[1] + (c[:, 1] - m[1]) * k]) for k, h in rangs], 1)
    aire = (c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1]).sum()
    q = formes.nappe(nom, p, ferme_u=True, retourne=bool(aire < 0))
    q.uv = np.column_stack([q.x[:, 0], q.x[:, 2]])
    return q


def _tourne_vers(q, angle, pivot=(0, 0, 0)):
    """Incline un objet dans le plan (côté, haut), en degrés."""
    a = np.radians(angle)
    o = np.asarray(pivot, float)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    q.x = o + (q.x - o) @ R.T
    return q


# ---- à la ceinture ---------------------------------------------------------------------------------------------------------
def cles(e, angle=-36.0, nombre=3, matiere="fer"):
    """Un trousseau : l'anneau, sa bride de cuir, et des clés qui n'ont pas toutes la même serrure."""
    g = np.random.default_rng(int(abs(angle) * 10) + nombre)
    pt = a_la_ceinture(e, angle)
    bride = np.array([(0, -0.15, 2.3), (0, 0.45, 2.0), (0, 0.55, 0.4), (0, 0.50, -1.6), (0, 0.30, -2.3)])
    L = [(formes.tube("bride", bride + [s, 0, 0], 0.16, 5), "cuir", BRUN) for s in (-0.28, 0, 0.28)]
    c = np.array([0, 0.45, -3.9])
    L.append((_rond(c, 1.75, 0.15, seg=18), matiere, NEUTRE))
    for k in range(nombre):
        t = (k - (nombre - 1) / 2) * 0.46 + g.normal(0, 0.05)
        u, cote, prof = np.array([np.sin(t), 0, -np.cos(t)]), np.array([np.cos(t), 0, np.sin(t)]), np.array([0, 0.16 * (k - (nombre - 1) / 2), 0])
        a, m, l = c + 1.62 * u + prof, "laiton" if k == 1 else matiere, g.uniform(4.6, 6.4)
        L.append((_rond(a + 0.72 * u, 0.82, 0.15, cote, u, seg=12, tour=5), m, NEUTRE))
        b = a + 1.55 * u
        L.append((_tige(b, b + l * u, 0.20, 6), m, NEUTRE))
        L.append((formes.tube("collet", np.array([b + 0.35 * u, b + 0.65 * u]), 0.29, 6), m, NEUTRE, False))
        for j in range(2):                                       # le panneton et ses dents
            q = formes.boite("panneton", (0.48, 0.09, 0.20 + 0.10 * ((k + j) % 2)), 0.25, n=2)
            q.x = b + (l - 0.45 - 0.62 * j) * u + 0.50 * cote + q.x[:, :1] * cote + q.x[:, 1:2] * [0, 1.0, 0] + q.x[:, 2:] * u
            L.append((q, m, NEUTRE))
    _accroche(e, pt, L)


def crochet(e, angle=-118.0, penche=14.0):
    """Le crochet du docker, glissé dans la ceinture : poignée de bois poli, fer forgé, pointe claire."""
    pt = a_la_ceinture(e, angle)
    manche = formes.tourne("manche", np.array([(0.01, -5.2), (0.85, -5.0), (1.12, -3.4), (1.02, -1.2), (1.18, 0.6), (1.10, 3.4), (0.80, 5.0), (0.01, 5.2)]), seg=10)
    manche.x = manche.x[:, [2, 1, 0]] * [1, 1, -1] + [0, 0.35, 5.2]
    t = np.linspace(0, 1, 15)
    a = np.radians(np.interp(t, [0, 1], [0, 205]))
    courbe = np.concatenate([[(0, 0.35, 4.4), (0, -0.25, 2.2), (0, -0.45, 0.0), (0, -0.05, -3.2), (0, 0.25, -7.2)],
                             np.column_stack([3.0 - 3.0 * np.cos(a), np.full(15, 0.30), -7.6 - 3.0 * np.sin(a)])])
    fer = formes.tube("fer", courbe, np.r_[np.full(6, 0.42), np.linspace(0.42, 0.07, len(courbe) - 6)], 7)
    virole = formes.tube("virole", np.array([(0, 0.35, 4.5), (0, 0.33, 3.7)]), 0.62, 8)
    L = [(_tourne_vers(q, penche), m, c) for q, m, c in ((manche, "bois", NEUTRE), (fer, "fer", NEUTRE), (virole, "fer", fonce(NEUTRE, 0.7)))]
    _accroche(e, pt, L, pivot=2.0)


def couteau(e, angle=-82.0, penche=-10.0, manche="corne"):
    """Couteau de bord dans sa gaine cousue, un trou au bout du manche pour la dragonne."""
    pt = a_la_ceinture(e, angle)
    gaine = formes.tourne("gaine", np.array([(0.01, -13.2), (0.55, -13.0), (0.85, -11.0), (1.25, -6.0), (1.50, -1.6), (1.55, 0.4), (1.42, 0.6)]), seg=12)
    gaine.x = gaine.x * [1, 0.42, 1] + [0, 0.62, 0]
    poign = formes.tourne("poignee", np.array([(0.75, 0.5), (0.95, 1.2), (0.86, 3.2), (0.98, 5.6), (1.05, 7.6), (0.75, 8.4), (0.01, 8.6)]), seg=10)
    poign.x = poign.x * [1, 0.62, 1] + [0, 0.62, 0]
    passant = [formes.tube("passant", np.array([(s, 1.05, -2.8), (s, 1.35, -1.0), (s, 0.95, 1.2), (s, 0.15, 2.5), (s, -0.4, 2.2)]), 0.17, 5) for s in (-0.66, -0.33, 0, 0.33, 0.66)]
    L = [(gaine, "cuir", BRUN), (poign, manche, NEUTRE), (_rond((0, 0.62, 0.75), 0.92, 0.13, (1, 0, 0), (0, 0.62, 0), seg=12, tour=5), "laiton", NEUTRE)]
    L += [(q, "cuir", fonce(BRUN, 0.8)) for q in passant]
    L += [(formes.tube("dragonne", np.array([(0.2, 0.9, 7.6), (1.2, 1.1, 7.0), (1.7, 1.2, 5.2), (1.5, 1.2, 3.4)]), 0.10, 4), "cuir", NOIR, False)]
    _accroche(e, pt, [(_tourne_vers(q, penche), *r) for q, *r in L])


def ciseaux(e, angle=34.0, cordon=11.0):
    """De grands ciseaux de voilerie au bout d'un cordon."""
    pt = a_la_ceinture(e, angle)
    z = -cordon
    L = [(formes.tube("cordon", np.column_stack([0.25 * np.sin(np.linspace(0, 3, 9)), np.full(9, 0.25), np.linspace(0.4, z + 0.9, 9)]), 0.13, 5), "cuir", ROUILLE)]
    for s in (-1, 1):
        t = np.radians(np.linspace(0, 360, 17))[:-1]
        anse = np.column_stack([s * (1.15 + 0.95 * np.cos(t)), np.full(16, 0.25 + 0.06 * s), z - 0.3 + 1.35 * np.sin(t)])
        L.append((formes.tube("anse", anse, 0.20, 6, ferme=True), "fer", NEUTRE))
        L.append((_tige((s * 0.75, 0.25 + 0.06 * s, z - 1.55), (-s * 0.10, 0.25 + 0.06 * s, z - 3.6), 0.24, 6), "fer", NEUTRE))
        lame = [(-s * 0.10 - 0.42, z - 3.3), (-s * 0.10 + 0.42, z - 3.3), (-s * 0.28 + 0.36, z - 7.0), (-s * 0.34, z - 11.2), (-s * 0.28 - 0.36, z - 7.0)]
        q = _plaque(lame, 0.15)
        q.x[:, 1] += 0.25 + 0.085 * s
        L.append((q, "fer", NEUTRE))
    L.append((formes.tourne("rivet", np.array([(0.01, -0.28), (0.28, -0.22), (0.28, 0.22), (0.01, 0.28)]), seg=8), "laiton", NEUTRE, False))
    L[-1][0].x = L[-1][0].x[:, [0, 2, 1]] * [1, -1, 1] + [0, 0.25, z - 3.6]
    _accroche(e, pt, L)


def marteau(e, angle=112.0, penche=8.0):
    """Le marteau du charpentier passe dans la ceinture, la tête en haut."""
    pt = a_la_ceinture(e, angle)
    manche = formes.tourne("manche", np.array([(0.01, -17.0), (1.0, -16.7), (1.15, -13.0), (0.85, -6.0), (0.80, 2.0), (0.90, 7.4), (0.01, 7.8)]), seg=9)
    manche.x = manche.x * [1, 0.72, 1] + [0, -0.25, 0]
    tete = formes.tourne("tete", np.array([(0.01, -5.6), (1.10, -5.5), (1.25, -5.0), (0.95, -3.8), (1.05, -1.2), (1.05, 1.2), (0.90, 2.6), (0.42, 5.6), (0.01, 5.9)]), seg=10)
    tete.x = tete.x[:, [2, 1, 0]] * [1, 1, -1] + [0, -0.25, 6.6]
    _accroche(e, pt, [(_tourne_vers(manche, penche), "bois", NEUTRE), (_tourne_vers(tete, penche), "fer", NEUTRE)], pivot=2.0)


def cuillere(e, angle=-24.0, penche=7.0):
    """La cuillère de bois du métier, pendue par un lacet au lien du tablier."""
    pt = a_la_ceinture(e, angle)
    manche = formes.tourne("manche", np.array([(0.01, -18.2), (0.60, -17.6), (0.46, -15.0), (0.37, -9.0), (0.40, -4.4), (0.52, -3.0), (0.44, -2.3), (0.01, -2.1)]), seg=7)
    manche.x = manche.x * [1, 0.78, 1]
    bol = formes.tourne("bol", np.array([(0.01, -1.15), (0.60, -0.95), (0.95, -0.50), (1.06, -0.06), (0.98, 0.02), (0.84, -0.30), (0.48, -0.66), (0.01, -0.84)]), seg=14)
    bol.x = np.column_stack([bol.x[:, 0] * 2.05, bol.x[:, 2] * 0.95 + 0.55, -bol.x[:, 1] * 2.9 - 20.4])      # le creux vers le dehors
    lacet = formes.tube("lacet", np.array([(-0.22, 0.30, -2.9), (-0.30, 0.45, -1.4), (-0.12, 0.55, 0.9), (0.14, 0.52, 1.0), (0.30, 0.45, -1.3), (0.20, 0.32, -2.9)]), 0.11, 4)
    L = [(manche, "bois", (1.25, 1.15, 1.0)), (bol, "bois", (1.25, 1.15, 1.0)), (lacet, "cuir", ROUILLE)]
    for q in (manche, bol):
        q.x[:, 1] += 0.18
    _accroche(e, pt, [(_tourne_vers(q, penche), *r) for q, *r in L], pivot=0.6)


def navette(e, angle=-30.0, penche=-16.0):
    """L'aiguille à ramender, chargée de son fil."""
    pt = a_la_ceinture(e, angle)
    c = [(-1.05, -7.5), (-0.55, -7.9), (0.0, -7.2), (0.55, -7.9), (1.05, -7.5), (1.10, 4.5), (0.55, 8.0), (0.0, 9.4), (-0.55, 8.0), (-1.10, 4.5)]
    L = [(_plaque(c, 0.36), "bois", (1.3, 1.2, 1.0))]
    L += [(formes.boite("fil", (1.22, 0.36, 4.6), 0.5, n=3), "cuir", ECRU)]
    for q, *_ in L:
        q.x[:, 1] += 0.1
    _accroche(e, pt, [(_tourne_vers(q, penche), *r) for q, *r in L], pivot=2.0)


def compte(e, angle=40.0):
    """L'étiquette du jour : chaque caisse portée y laisse un trait au fer."""
    pt = a_la_ceinture(e, angle)
    P = np.stack(np.meshgrid(np.linspace(-1.5, 1.5, 4), np.linspace(-8.9, -4.5, 5), indexing="ij"), -1)
    X = np.stack([P[..., 0], 0.28 + 0.05 * P[..., 0] ** 2, P[..., 1]], -1)
    q = facons.nappe_vers("etiquette", X, np.broadcast_to([0, 1.0, 0], X.shape))
    q.uv = np.column_stack([P[..., 0].ravel(), P[..., 1].ravel()])
    lien = formes.tube("lien", np.array([(0, 0.1, 0.5), (0.25, 0.35, -1.4), (-0.15, 0.40, -3.4), (0, 0.34, -5.1)]), 0.10, 4)
    _accroche(e, pt, [(q, "etiquette", (0.55, 0.36, 0.20)), (lien, "cuir", NOIR, False)])


# ---- au cou ------------------------------------------------------------------------------------------------------------------
def _tour_de_cou(e, bas, ecart=0.30, n=150, champ=None):
    """Un collier qui repose sur la poitrine : points du tour, du plus bas devant à la nuque."""
    champ = e.champ if champ is None else champ
    yc = e.m.milieu(e.z("spine_03"))[1]
    ph = np.linspace(0, 2 * np.pi, n, endpoint=False)
    face = np.clip((np.cos(ph - np.pi) - 0.42) / 0.58, 0, 1)
    haut = e.z("neck_01", 1.5)
    c = np.column_stack([0 * ph, np.full(n, yc), haut - bas * face ** 1.25])
    d = np.column_stack([np.sin(ph), np.cos(ph), 0 * ph])
    r = rayon_libre(champ, c, d, ecart + 0.06, 30.0)
    r = gaussian_filter1d(maximum_filter1d(r, 9, mode="wrap"), 2.0, mode="wrap")
    return c + np.maximum(r, rayon_libre(champ, c, d, ecart, 30.0))[:, None] * d


def _boucle(champ, x, longueur, ecart, tours, poids=0.06):
    """Un rang fermé, de longueur donnée, lâché autour du cou : il glisse, se tend et se pose."""
    n, l = len(x), longueur / len(x)
    x = x.copy()
    for _ in range(tours):
        x[:, 2] -= poids
        for _ in range(4):
            for k in (0, 1):
                a = np.arange(k, n, 2)
                b = (a + 1) % n
                d = x[b] - x[a]
                c = 0.5 * d * (1 - l / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6))
                x[a] += c
                x[b] -= c
        x += 0.15 * (0.5 * (np.roll(x, 1, 0) + np.roll(x, -1, 0)) - x)
        m = champ.lit(x) < ecart
        if m.any():
            x[m] += np.clip(ecart - champ.lit(x[m]), 0, 0.6)[:, None] * champ.pente(x[m])
    return x


def _rang_pose(e, bas, ecart, n=112):
    """Le tour d'un collier qui pend de `bas` cm sous la base du cou : sa longueur se règle jusqu'à tomber juste."""
    haut = e.z("neck_01", 1.5)
    champ = e.champ_sans("echarpe") if any(k.nom == "echarpe" for k, _ in e.poses) else e.champ      # un collier se porte sous l'écharpe
    x = _tour_de_cou(e, bas, ecart + 0.25, champ=champ)
    x = np.column_stack([np.interp(np.linspace(0, 1, 49)[:-1], np.linspace(0, 1, len(x) + 1), np.append(x[:, k], x[0, k])) for k in range(3)])
    x[:, 2] += 1.0
    L = np.linalg.norm(np.diff(x, axis=0, append=x[:1]), axis=1).sum() * 0.94
    for _ in range(5):
        x = _boucle(champ, x, L, ecart, 90)
        manque = bas - (haut - x[:, 2].min())
        if abs(manque) < 0.4:
            break
        L = max(L + 1.5 * manque, 34.0 * e.m.os("neck_01")[2] / 145.0)
    x = _boucle(champ, x, L, ecart, 60)
    x = np.column_stack([np.interp(np.linspace(0, 1, n + 1)[:-1], np.linspace(0, 1, len(x) + 1), np.append(x[:, k], x[0, k])) for k in range(3)])
    return _boucle(champ, x, L, ecart, 40, 0.02)


def _au_cou(e, x, rayon, nom, teinte, seg=6):
    w = e.peseur.pese(x, "epaules", 20)
    w = gaussian_filter1d(w, 4.0, axis=0, mode="wrap")
    c = _couche(e, "chale", "pelerine", "manteau", "gilet", "tunique", "robe", "chemise")
    x2, w2 = np.concatenate([x, x[:1]]), np.concatenate([w, w[:1]])
    k = len(x2)

    def coudre(M):
        M.tube(_rang(e, c), x2, np.zeros((k, 3), int), np.full((k, 3), 1 / 3), rayon, teinte, nom, seg=seg, w=w2, base=np.zeros((k, 3)))
        M.brins[-1].libre = True

    e.apres.append(coudre)
    return w


def collier(e, bas=9.0, rayon=0.42, teinte=(0.62, 0.25, 0.04), pendant=None):
    """Un rang de perles ; `pendant` : la matière d'une goutte au milieu."""
    x = _rang_pose(e, bas, rayon + 0.05)
    w = _au_cou(e, x, rayon, "perles", teinte)
    if pendant:
        i = int(np.argmin(x[:, 2]))
        pt = Point(-1, x[i], np.column_stack([[-1.0, 0, 0], [0, -1.0, 0], Z]), w[i])
        q = formes.tourne("goutte", np.array([(0.01, -3.3), (0.62, -2.9), (0.78, -2.2), (0.45, -1.1), (0.16, -0.5), (0.01, -0.3)]), seg=9)
        q.x = q.x * [1, 0.7, 1]
        _accroche(e, pt, [(q, pendant, NEUTRE)], pivot=0.3)


def sifflet(e, bas=17.0):
    """Le sifflet de bord : un tube courbe, sa boule, son anneau."""
    x = _rang_pose(e, bas, 0.24)
    w = _au_cou(e, x, 0.15, "cordon", NOIR, seg=5)
    i = int(np.argmin(x[:, 2]))
    pt = Point(-1, x[i], np.column_stack([[-1.0, 0, 0], [0, -1.0, 0], Z]), w[i])
    t = np.linspace(0, 1, 8)
    corps = formes.tube("tuyau", np.column_stack([0.9 * np.sin(1.5 * t), np.full(8, 0.25), -0.7 - 6.2 * t]), np.linspace(0.42, 0.24, 8), 8)
    boule = formes.tourne("boule", np.column_stack([0.80 * np.cos(np.linspace(-1.55, 1.55, 7)), 0.80 * np.sin(np.linspace(-1.55, 1.55, 7))]), seg=10)
    boule.x = boule.x + [0.95, 0.25, -7.3]
    _accroche(e, pt, [(corps, "laiton", NEUTRE), (boule, "laiton", NEUTRE), (_rond((0, 0.2, -0.45), 0.42, 0.09, seg=10, tour=5), "laiton", NEUTRE, False)], pivot=0.3)


def boussole(e, bas=16.0, cap=-34.0, R=2.35):
    """La boussole d'Arpemonde : boîtier de laiton, lunette cannelée, cadran d'émail sous un verre fendu, aiguille de deux métaux."""
    x = _rang_pose(e, bas, 0.28)
    w = _au_cou(e, x, 0.17, "cordon", (0.13, 0.085, 0.05), seg=6)
    i = int(np.argmin(x[:, 2]))
    pt = Point(-1, x[i], np.column_stack([[-1.0, 0, 0], [0, -1.0, 0], Z]), w[i])
    o = np.array([0.0, 0.62, -R - 1.02])
    dos = np.array([(0.01, -0.60), (1.25, -0.58), (1.92, -0.47), (2.22, -0.28), (2.30, -0.10), (2.30, 0.10), (2.20, 0.15)]) * [R / 2.35, 1]
    lunette = np.array([(2.20, 0.13), (2.35, 0.17), (2.37, 0.24), (2.37, 0.36), (2.33, 0.43), (2.18, 0.47), (2.02, 0.43), (1.95, 0.30), (1.94, 0.20)]) * [R / 2.35, 1]
    boite, cercle = formes.tourne("boitier", dos, seg=28), formes.tourne("lunette", lunette, seg=56)
    a = np.arctan2(cercle.x[:, 1], cercle.x[:, 0])
    flanc = np.hypot(cercle.x[:, 0], cercle.x[:, 1]) > 2.30 * R / 2.35
    cercle.x[:, :2] *= (1 + 0.016 * np.where(np.round(a * 28 / np.pi).astype(int) % 2 == 0, 1, -1) * flanc)[:, None]        # cannelée : on la tourne du pouce
    for q in (boite, cercle):
        q.x = o + q.x[:, [0, 2, 1]] * [1, 1, -1]
    ph = np.linspace(0, 2 * np.pi, 33)[:-1]
    cadran = _plaque(np.column_stack([np.cos(ph), np.sin(ph)]) * 1.97 * R / 2.35, 0.05, "cadran")
    cadran.uv = cadran.uv * [-1, 1]                             # vu de face, sa gauche est à notre droite
    cadran.x = cadran.x + o + [0, 0.20, 0]
    pointe = lambda s: _tourne_vers(_plaque([(-0.20, 0.0), (0.0, s * 1.30), (0.20, 0.0)], 0.05, "aiguille"), cap)
    nord, sud = pointe(1.0), pointe(-1.0)
    for q in (nord, sud):
        q.x = q.x + o + [0, 0.31, 0]
    pivot = formes.tourne("pivot", [(0.01, 0.0), (0.15, 0.0), (0.13, 0.07), (0.01, 0.10)], seg=10)
    pivot.x = o + [0, 0.32, 0] + pivot.x[:, [0, 2, 1]] * [1, 1, -1]
    patte = _tige(o + [0, 0, R - 0.06], o + [0, 0, R + 0.40], 0.20, seg=8, n=3)
    anneau = _rond(o + [0, 0, R + 0.72], 0.40, 0.085, (0, 1.0, 0), (0, 0, 1.0), seg=14, tour=6)
    _accroche(e, pt, [(boite, "laiton", (0.86, 0.80, 0.70)), (cercle, "laiton", NEUTRE), (cadran, "cadran", NEUTRE), (nord, "fer", (0.20, 0.26, 0.42)), (sud, "laiton", NEUTRE),
                      (pivot, "laiton", NEUTRE, False), (patte, "laiton", NEUTRE), (anneau, "laiton", NEUTRE)], pivot=0.3)


def mesure(e, bouts=(33.0, 27.0), large=1.5):
    """Le ruban à mesurer des tailleurs, jeté autour du cou."""
    m, cou = e.m, e.m.os("neck_01")
    devant = lambda s, l: np.array([[s * 9.5, cou[1] - 16.0, cou[2] - l], [s * 9.0, cou[1] - 15.0, cou[2] - 0.5 * l], [s * 9.5, cou[1] - 8.0, cou[2] - 1.0], [s * 8.5, cou[1] + 1.5, cou[2] + 3.0]])
    a, b = devant(1, bouts[0]), devant(-1, bouts[1])
    o = lambda p: m.milieu(p[2]) * [1, 1, 0] + p * [0, 0, 1.0]
    pose = lambda p: (lambda d: o(p) + rayon_libre(e.champ, o(p)[None], d[None], 0.3, 32.0)[0] * d)(unitaire((p - o(p)) * [1, 1, 0]))
    x = facons.tendu(e.champ, pose(a[0]), pose(b[0]), np.concatenate([a[1:], [[0.0, cou[1] + 9.0, cou[2] + 2.5]], b[1:][::-1]]), ecart=0.28, n=110)
    w = gaussian_filter1d(e.peseur.pese(x, "epaules", 20), 3.0, axis=0, mode="nearest")
    n = unitaire(gaussian_filter1d(e.champ.pente(x), 2.5, axis=0, mode="nearest"))
    t = unitaire(np.gradient(x, axis=0))
    la = np.cross(unitaire(n - (n * t).sum(1, keepdims=True) * t), t)
    P = np.stack([x + la * k * large + n * 0.06 * (1 - (2 * k) ** 2) for k in (-0.5, 0.0, 0.5)], 1)
    q = facons.nappe_vers("mesure", P, np.repeat(n[:, None], 3, 1))

    def coudre(M):
        c = np.repeat(np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))]), 3)
        pt = Point(-1, np.zeros(3), np.eye(3), w[0])
        q.uv = np.column_stack([c, np.tile([0.0, 0.5, 1.0], len(x))])
        M.coque(pt, q, "cuir", (0.72, 0.60, 0.30), w=np.repeat(w, 3, 0))
        from .garnitures import PLAN, mercerie
        M.brins[-1].uv = PLAN["mesure"].uv(c / mercerie.LONG, 1 - q.uv[:, 1])

    e.apres.append(coudre)


# ---- à l'oreille et dans les cheveux -------------------------------------------------------------------------------------------
def _oreille(e, s):
    """(lobe, creux au-dessus de l'oreille) du côté s = 1 (sa gauche) ou −1."""
    t, oeil = e.tete, e.vis.oeil
    k = np.abs(t[:, 2] - (oeil[2] - 4.6)) < 0.9
    q = t[k & (t[:, 0] * s > 0.95 * (t[k, 0] * s).max())]
    lobe = np.array([q[:, 0].mean(), q[:, 1].mean(), q[:, 2].min()])
    k = np.abs(t[:, 2] - (oeil[2] - 0.8)) < 0.9
    q = t[k & (t[:, 0] * s > 0.95 * (t[k, 0] * s).max())]
    return lobe, np.array([s * 0.90 * np.abs(q[:, 0]).max(), q[:, 1].mean() - 1.0, oeil[2] + 1.0])


def _derriere_l_oreille(e, s, avant, arriere, pente, r, cheveux=0.30):
    """Deux bouts d'une tige prise dans le pli entre l'oreille et le crâne : portée par le haut de l'oreille, serrée contre la tempe."""
    t, oeil = e.tete, e.vis.oeil
    cote = t[t[:, 0] * s > 4.0] * [s, 1, 1]
    zs = np.arange(oeil[2] - 2.0, oeil[2] + 4.0, 0.25)
    large = np.array([cote[np.abs(cote[:, 2] - z) < 0.45][:, 0].max(initial=0.0) for z in zs])
    crane = large[-4:].mean()                                   # au-dessus, il n'y a plus que le crâne
    haut = zs[large > crane + 0.45 * (large.max() - crane)].max()
    bosse = cote[(np.abs(cote[:, 2] - haut) < 1.2) & (cote[:, 0] > crane + 0.3)]
    y0 = bosse[:, 1].mean()
    l = np.linspace(-arriere, avant, 25)
    mieux = (np.inf, None)
    for b in np.linspace(-0.45, 0.45, 31):                      # lacet de la tige : le meilleur est celui que l'oreille peut serrer
        u = unitaire(np.array([b * s, -1.0, pente]))
        p = np.array([0, y0, haut + r + 0.05]) + l[:, None] * u
        a = crane - 2.0
        for _ in range(40):
            manque = (r + cheveux) - e.champ_nu.lit(p + [s * a, 0, 0]).min()
            if manque <= 0.01:
                break
            a += max(manque, 0.05)
        if a < mieux[0]:
            mieux = (a, p[[-1, 0]] + [s * a, 0, 0])
    return mieux[1]


def _taille(a, b, large, haut, n=7, use=0.0, graine=3):
    """Barre à huit pans, du bout `a` au bout `b` : quatre grandes faces, quatre arêtes abattues. Une face par pan, aux normales franches."""
    t = unitaire(b - a)
    u = unitaire(np.cross(t, [0, 0, 1.0]))
    v = np.cross(u, t)
    x, y = large / 2, haut / 2
    c = 0.16 * haut
    P = np.array([[x, -y + c], [x, y - c], [x - c, y], [-x + c, y], [-x, y - c], [-x, -y + c], [-x + c, -y], [x - c, -y]])
    g = np.random.default_rng(graine)
    k = np.linspace(0, 1, n)[:, None]
    L = []
    for i in range(8):
        q = [(a + (b - a) * k) + u * P[j][0] + v * P[j][1] for j in (i, (i + 1) % 8)]
        if use:                                                 # des arêtes polies par la poche, jamais tout à fait droites
            q = [z - (u * P[j][0] + v * P[j][1]) * use * np.abs(np.interp(k[:, 0], np.linspace(0, 1, 9), np.random.default_rng(graine + j).normal(0, 1, 9)))[:, None] for z, j in zip(q, (i, (i + 1) % 8))]
        L.append(formes.nappe("pan", np.stack(q, 0), retourne=True))
    return L, (u, v, P, g)


def crayon(e, cote="r", peint=(0.26, 0.048, 0.032), long_=12.5, large=1.15, haut=0.62):
    """Le crayon plat du charpentier derrière l'oreille : bois peint aux arêtes usées, bout taillé au couteau. `peint` vide : bois nu."""
    s = 1 if cote == "l" else -1
    a, b = _derriere_l_oreille(e, s, 7.0, long_ - 7.0, 0.20, max(large, haut) * 0.52)
    pt = sur_la_tete(e, (0, 0, 0))
    t = unitaire(a - b)
    corps, (u, v, P, g) = _taille(b, a, large, haut, use=0.05)
    bout, pans = a + 2.1 * t, []
    for i in range(8):                                          # le couteau enlève des éclats inégaux : chaque pan de la pointe a sa longueur
        m = [P[i], P[(i + 1) % 8]]
        r0 = [a + u * q[0] + v * q[1] for q in m]
        r1 = [a + t * (1.25 + g.uniform(-0.18, 0.22)) + u * q[0] * 0.44 + v * q[1] * 0.46 for q in m]
        pans.append(formes.nappe("pan", np.stack([np.array([x, y]) for x, y in zip(r0, r1)], 0), retourne=True))
    c0 = a + 1.15 * t
    mine = [formes.nappe("pan", np.stack([np.array([c0 + u * q[0] * 0.40 + v * q[1] * 0.40, bout + u * q[0] * 0.10 + v * q[1] * 0.07]) for q in (P[i], P[(i + 1) % 8])], 0), retourne=True) for i in range(8)]
    dos = [formes.nappe("pan", np.stack([np.array([b + u * q[0] + v * q[1], b - t * 0.06 + u * q[0] * 0.02 + v * q[1] * 0.02]) for q in (P[i], P[(i + 1) % 8])], 0)) for i in range(8)]

    def piece(nom, *L):
        q = formes.reunit(nom, *L)
        q.x = q.x @ pt.R
        q.vif = True
        return q
    L = [(piece("bois", *pans, *dos), "bois", (1.25, 0.98, 0.66)), (piece("mine", *mine), "cuir", (0.05, 0.05, 0.055)),
         (piece("corps", *corps), "os" if len(peint) else "bois", peint or (1.05, 0.86, 0.62))]
    _accroche(e, pt, L, marge=-99)


def plume(e, cote="r", long_=23.0, teinte=(0.86, 0.84, 0.80)):
    """La plume du registre : le bec vers l'avant, la barbe au-dessus de l'épaule."""
    s = 1 if cote == "l" else -1
    a, b = _derriere_l_oreille(e, s, 6.5, long_ - 6.5, 0.05, 0.52)
    t = np.linspace(0, 1, 15)
    axe = a + (b - a) * t[:, None]
    axe[:, 2] += 1.5 * np.sin(np.pi * t) - 3.4 * np.clip(t - 0.35, 0, 1) ** 2      # une plume plie sous son poids
    axe[:, 0] += s * 1.2 * np.clip(t - 0.45, 0, 1) ** 2
    dos = unitaire(np.array([s * 0.35, 0, 1.0]))
    l = 3.5 * long_ / 22
    P = np.stack([axe + dos * l * (k - 0.48) + np.array([s * 0.35 * (abs(k - 0.48) * 2) ** 2, 0, 0]) * 1.2 for k in np.linspace(0, 1, 5)], 1)
    q = facons.nappe_vers("plume", P, np.broadcast_to([s, 0, 0.0], P.shape))
    q.uv = np.column_stack([np.repeat(t, 5), np.tile(np.linspace(0, 1, 5), 15)])
    pt = sur_la_tete(e, (0, 0, 0))
    q.x = q.x @ pt.R
    _accroche(e, pt, [(q, "plume", teinte)], marge=-99)


def boucles(e, R=0.95, matiere="laiton", cotes="lr"):
    """Anneaux aux oreilles."""
    for c in cotes:
        s = 1 if c == "l" else -1
        lobe, _ = _oreille(e, s)
        pt = sur_la_tete(e, lobe + [s * 0.05, 0, 0.35 - R])
        _accroche(e, pt, [(_rond((0, 0, 0), R, 0.085, (0, 1.0, 0), (0, 0, 1.0), seg=16, tour=5), matiere, NEUTRE)], marge=-99)


def _fleur(M, pt, c, n, r, teinte, nom="fleur", tour=0.0):
    """Un petit dessin découpé, tourné vers `n`."""
    n = unitaire(np.asarray(n, float))
    u = unitaire(np.cross([0.13, 0.31, 0.94], n))
    v = np.cross(n, u)
    u, v = np.cos(tour) * u + np.sin(tour) * v, np.cos(tour) * v - np.sin(tour) * u
    l, h = (1.0, 1.0) if nom == "fleur" else (1.6, 0.8) if nom == "feuille" else (3.0, 0.8)
    g = np.linspace(-1, 1, 3)
    P = np.stack([np.stack([c + r * (a * l * u + b * h * v) + n * 0.28 * r * (a * a + b * b) for b in g]) for a in g])
    q = facons.nappe_vers("fleur", P, np.broadcast_to(n, P.shape))
    q.uv = np.column_stack([np.repeat(g, 3), np.tile(g, 3)])
    M.coque(pt, q, nom, teinte)


def couronne(e, teintes=((0.62, 0.20, 0.05), (0.70, 0.52, 0.18), (0.55, 0.30, 0.42)), nombre=11, incline=20.0, ecart=1.5):
    """La couronne de la fête : immortelles, blé des serres et feuilles sèches sur un cordon tressé."""
    g = np.random.default_rng(len(e.r["id"]) * 7 + nombre)
    c, av, ga, ha = formes.crane(e.tete, incline)
    c = c + 3.4 * ha
    ph = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    d = np.cos(ph)[:, None] * av + np.sin(ph)[:, None] * ga
    r = gaussian_filter1d(rayon_libre(e.champ, np.repeat(c[None], 64, 0), d, ecart, 26.0), 2.0, mode="wrap")
    x = c + r[:, None] * d
    pt = sur_la_tete(e, (0, 0, 0))
    pt.R = np.eye(3)
    cordon = formes.corde("tresse", x, 0.42, seg=6, pas=3.0, ferme=True)

    def coudre(M):
        M.coque(pt, cordon, "cuir", (0.36, 0.28, 0.12))
        for k in range(nombre):
            i = int((k + 0.5 + g.normal(0, 0.16)) * 64 / nombre) % 64
            n = unitaire(d[i] + 0.35 * ha + 0.25 * g.normal(size=3))
            _fleur(M, pt, x[i] + 0.45 * n + 0.3 * g.normal() * ha, n, g.uniform(1.0, 1.45), teintes[k % len(teintes)], tour=g.uniform(0, 6))
            for s in (-1, 1):
                j = (i + s * 3) % 64
                n2 = unitaire(d[j] + 0.55 * ha * g.uniform(-0.6, 1.2) + 0.2 * g.normal(size=3))
                _fleur(M, pt, x[j] + 0.35 * n2, n2, g.uniform(1.0, 1.4), VERT if g.random() < 0.6 else PAILLE, "feuille" if g.random() < 0.7 else "epi", g.uniform(0, 6))

    e.apres.append(coudre)


def epingle(e, long_=15.0, sort=5.2, pente=14.0, teinte=(1.30, 0.98, 0.60)):
    """Le chignon tient par un vieux bout de flûte : buis tourné, bague de laiton, trois trous que les doigts ont polis."""
    c = e.r.get("cheveux") or {}
    if c.get("style") != "chignon":
        raise ValueError("pas de chignon où passer une épingle")
    h, ray = c.get("noeud", 2.5), c.get("rayon", 3.1)
    axe = unitaire(np.array([0, 0.8, 0.1 + 0.14 * h]))
    o = poil.nuque(e.vb, e.vis) + [0, 1.1, h] + axe * ray * 0.55
    a = np.radians(pente)
    u = np.array([-np.cos(a), 0.0, np.sin(a)])                  # dépasse en haut, à droite
    w = unitaire(axe - (axe @ u) * u)                            # les trous regardent vers l'arrière
    R = np.column_stack([np.cross(w, u), w, u])
    bas, haut = ray + sort - long_, ray + sort
    f = np.array([(0.02, bas), (0.20, bas + 0.10), (0.30, bas + 1.2), (0.42, bas + 4.0), (0.50, haut - 4.9), (0.52, haut - 1.62), (0.60, haut - 1.56), (0.63, haut - 1.44), (0.60, haut - 1.32),
                  (0.53, haut - 1.24), (0.53, haut - 0.86), (0.53, haut - 0.34), (0.62, haut - 0.26), (0.66, haut - 0.14), (0.63, haut - 0.02), (0.52, haut), (0.34, haut - 0.03), (0.32, haut - 0.5)])
    bois = formes.tourne("epingle", f, seg=14)
    bague = formes.tourne("bague", np.array([(0.53, haut - 0.90), (0.585, haut - 0.87), (0.60, haut - 0.72), (0.60, haut - 0.50), (0.585, haut - 0.35), (0.53, haut - 0.32)]), seg=14)
    ame = formes.tourne("ame", np.array([(0.33, haut - 0.45), (0.01, haut - 0.46)]), seg=10)
    L = [(bois, "bois", teinte), (bague, "laiton", NEUTRE), (ame, "cuir", (0.03, 0.022, 0.016))]
    for k in range(3):                                          # un trou : un fond noir, un bord adouci par l'usage
        z = haut - 2.35 - 1.05 * k
        q = formes.tourne("trou", np.array([(0.235, 0.004), (0.205, 0.016), (0.17, 0.010), (0.01, 0.006)]), seg=12)
        p = np.column_stack([q.x[:, 0], 0 * q.x[:, 0], q.x[:, 1]])
        p[:, 1] = np.sqrt(np.maximum(0.515 ** 2 - p[:, 0] ** 2, 0)) + q.x[:, 2]
        q.x = p + [0, 0, z]
        L.append((q, "cuir", (0.035, 0.026, 0.018)))
    pt = sur_la_tete(e, (0, 0, 0))
    for q, *_ in L:
        q.x = (q.x @ R.T + o) @ pt.R
    _accroche(e, pt, L, marge=-99)


def brin(e, sur="chapeau", angle=70.0, teintes=(VERT, PAILLE, ROUILLE)):
    """Trois tiges passées dans le ruban d'un chapeau, ou piquées au col."""
    c = _couche(e, sur)
    if c is None:
        raise ValueError(f"pas de {sur} où piquer un brin")
    a = np.radians(angle)
    d = np.array([np.sin(a), -np.cos(a), 0.0])
    o = e.tete.mean(0)
    z = e.vis.oeil[2] + 5.5
    x = c.x[c.ts].mean(1)
    q = (x - o) * [1, 1, 0]
    k = (np.abs(x[:, 2] - z) < 2.0) & (unitaire(q + 1e-9) @ d > 0.97)
    if not k.any():
        raise ValueError("rien où piquer le brin")
    p = x[np.flatnonzero(k)[np.argmin(np.linalg.norm(q[k], axis=1))]]
    pt = sur_la_tete(e, (0, 0, 0))
    pt.R = np.eye(3)
    lat = np.cross(Z, d)

    def coudre(M):
        g = np.random.default_rng(11)
        for i, t in enumerate(teintes):
            u = unitaire(np.array(Z) + 0.55 * d + (0.35 * (i - 1) + 0.25) * lat)
            l = 6.5 + 1.5 * i
            M.coque(pt, formes.tube("tige", np.array([p - 1.0 * u + 0.3 * d, p + 0.35 * l * u + 0.3 * d, p + l * u + 0.9 * d]), 0.07, 4), "cuir", t, gros=False)
            _fleur(M, pt, p + (l + 1.2) * u + 0.9 * d, d, 1.1, t, "epi" if i == 1 else "fleur" if i == 2 else "feuille", np.arctan2(u @ Z, u @ lat))
            for j in range(3):
                n = unitaire(d + 0.5 * g.normal(size=3))
                _fleur(M, pt, p + (0.3 + 0.2 * j) * l * u + 0.5 * d + 0.7 * (-1) ** j * lat, n, 0.9, t, "feuille", g.uniform(0, 6))

    e.apres.append(coudre)


# ---- sur l'étoffe ------------------------------------------------------------------------------------------------------------------
def _assise(e, *noms):
    """L'assise de la dernière pièce portée parmi ces noms (il faut qu'elle ait un patron)."""
    for c in reversed(e.couches):
        if c.nom in noms and id(c) in e._assises:
            return e._assises[id(c)]
    raise ValueError("aucune de ces pièces n'est portée : " + ", ".join(noms))


def _poitrine(e, cote, *noms):
    """(assise, pièce, point) du côté du cœur ou de l'autre, à hauteur de poitrine."""
    a = _assise(e, *noms)
    s = 1 if cote == "l" else -1
    piece = f"devant_{cote}" if f"devant_{cote}" in a.noms else "devant"
    return a, piece, np.array([s * 9.5, e.z("spine_03", 7.0)])


def insigne(e, cote="l", sur=("manteau", "gilet", "tunique", "chemise")):
    """L'arche de laiton de la garde du seuil, épinglée sur le cœur."""
    a, piece, uv = _poitrine(e, cote, *sur)
    t = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    rangs = [(0.01, 0.30), (0.6, 0.29), (1.2, 0.25), (1.75, 0.20), (2.02, 0.16), (2.05, 0.06), (1.95, 0.0)]
    P = np.stack([np.column_stack([r * np.cos(t), r * np.sin(t), np.full(28, h + 0.12)]) for r, h in rangs], 1)
    q = formes.nappe("insigne", P, ferme_u=True)
    q.uv = np.column_stack([q.x[:, 0], q.x[:, 1]])

    def coudre(M):
        p, n, u, v = a.repere(piece, uv, 14)
        s, _, _ = a.ancre(piece, uv)
        h = unitaire(Z - (Z @ n[0]) * n[0])
        pt = Point(a.rang, p[0], np.column_stack([np.cross(h, n[0]), h, n[0]]), a.c.os[s[0]].mean(0), s[0])
        M.coque(pt, q, "laiton", NEUTRE)
        from .garnitures import PLAN
        M.brins[-1].uv = PLAN["insigne"].uv(0.5 + q.x[:, 0] / 4.4, 0.5 - q.x[:, 1] / 4.4)
        M.brins[-1].d = M.brins[-1].d + p[0] - a.x[s[0]].mean(0)

    e.apres.append(coudre)


def aiguilles(e, cote="r", sur=("gilet", "robe", "tunique", "chemise"), fil=ROUILLE):
    """Trois aiguilles piquées dans le corsage, dont une encore enfilée."""
    a, piece, uv = _poitrine(e, cote, *sur)

    def coudre(M):
        for k in range(3):
            c = uv + [0.9 * (k - 1), 0.35 * (k % 2)]
            M.olive(a, piece, c, long_=4.2, r=0.05, matiere="fer", h=0.03, angle=82 + 7 * k, pointu=0.25, seg=4, n=5)
        facons.pendant(M, e, a, piece, uv + [0.0, 1.9], 9.0, 0.045, fil, cote=0.8)

    e.apres.append(coudre)


def eclabousses(e, dessin="ecailles", nombre=12, sur=("tablier",), zone=(13.0, 4.0, 40.0), graine=3, teinte=None, taille=None):
    """Écailles de poisson ou gouttes de cire restées sur l'étoffe. `zone` : demi-largeur, bas et haut sous la taille (cm)."""
    cire = dessin == "cire"
    teinte, taille = teinte or (NEUTRE if cire else (0.70, 0.72, 0.72)), taille or ((0.42, 1.0) if cire else (0.34, 0.72))
    a = _assise(e, *sur)
    g = np.random.default_rng(graine)
    L, b, h = zone
    z = e.m.taille()

    def coudre(M):
        noms = [n for n in a.noms if n.startswith(("devant", "tablier"))] or list(a.noms)
        for k in range(nombre):
            u = float(np.clip(g.normal(0, 0.5), -1, 1)) * L
            n = next((x for x in noms if x.endswith("_l" if u > 0 else "_r")), noms[0])
            M.case(a, n, np.array([u, z - b - (h - b) * g.beta(1.2, 2.0)]), f"{dessin}{k % 2}", teinte, angle=0.0 if cire else g.uniform(0, 360), taille=taille[0] + (taille[1] - taille[0]) * g.random() ** (2 if cire else 1), h=0.03)

    e.apres.append(coudre)


def rapieces(e, sur, points, teinte, fil=LIN, graine=0):
    """Pièces cousues sur l'usure : `points` = (morceau du patron, u, v, largeur, hauteur)."""
    from .habitant import teinte as lit_teinte
    a = _assise(e, *([sur] if isinstance(sur, str) else sur))
    st = dict(etoffe="lin", teinte=lit_teinte(teinte), teinte2=None, motif="")
    for k, (n, u, v, l, h) in enumerate(points):
        facons.rapiece(e, a, st, n, (u, v), l, h, fil, graine=graine + k)


SIGNES = {f.__name__: f for f in (cles, crochet, couteau, ciseaux, marteau, cuillere, navette, compte, collier, sifflet, boussole, mesure, crayon, plume, boucles, couronne, brin, epingle,
                                  insigne, aiguilles, eclabousses, rapieces)}


def pose(e, fiche):
    """Pose tous les signes d'une fiche."""
    for s in fiche:
        s = dict(s)
        nom = s.pop("signe")
        if nom not in SIGNES:
            raise KeyError(f"signe inconnu : {nom}")
        SIGNES[nom](e, **{k: tuple(v) if isinstance(v, list) and v and not isinstance(v[0], list) else v for k, v in s.items()})
