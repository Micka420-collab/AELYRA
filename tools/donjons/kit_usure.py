"""Ce que le temps, le feu et les pas laissent sur la pierre, et que tous les lieux se partagent.

    - `enfume` : la suie monte d'une flamme, s'élargit et s'efface ;
    - `pied_de_mur` : la poussière et les éclats que personne ne balaie, là où le sol touche le mur ;
    - `niche` : une vraie niche de maçon, taillée en bernique, pour qu'une lampe y pende.

Rien ici ne se voit au même endroit deux fois sans raison : chaque trace répond à « qui, ou quoi, l'a faite ? ».
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .formes import Maille, _unite, accorde, bloc, courbe, balayage, plan

PIERREUSES = ("Calcaire", "Dalle", "Strate", "Ardoise", "Os", "Ecaille", "Cuivre", "Bois")


def enfume(m, o, force=0.8, large=0.16, monte=0.9, graine=0, ouvre=0.42, sauf=()):
    """Dépose la suie d'une flamme placée en `o` dans la couleur de sommet A. Elle part étroite, s'ouvre en montant, et se perd à `monte` mètres ; elle ne tache que ce qui est debout ou au-dessus."""
    o = np.asarray(o, float)
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
        if mat not in PIERREUSES or mat in sauf or n is None:
            continue
        d = p - o
        proche = (d[:, 2] > -0.10) & (d[:, 2] < 3.2 * monte) & (np.abs(d[:, :2]).max(1) < 2.4 * (large + ouvre * monte))
        if not proche.any():
            continue
        d, z = d[proche], d[proche][:, 2]
        derive = 0.10 * np.sin(2.3 * z + graine) * np.clip(z, 0, None)
        w = large + ouvre * np.clip(z, 0, None) ** 0.9
        r = np.hypot(d[:, 0] - derive, d[:, 1] * 0.8)
        v = volume(p[proche] + graine, 0.17, 3, 21) + 0.5 * volume(p[proche] + graine, 0.045, 2, 22)
        k = force * np.exp(-(r / w) ** 2) * lisse(z, -0.06, 0.16) * np.exp(-np.clip(z, 0, None) / monte) * np.clip(0.95 + 1.5 * v, 0.15, 1.5) * (n[proche][:, 2] < 0.45)
        c = np.array(c, float)
        c[proche, 3] = np.clip(np.maximum(c[proche, 3], k), 0, 1)
        m.lots[i] = (p, n, uv, c, t, mat)
    return m


def _eclats(m, r, points, taille, matiere="Calcaire", d=0):
    """De petits éclats de pierre, chacun un caillou à facettes, à demi pris dans la poussière."""
    s = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
    f = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])
    k = len(points)
    if not k:
        return
    t = r.uniform(*taille, k)[:, None] * (1, 1, 1) * r.uniform(0.55, 1.15, (k, 3)) * (1, 1, 0.62)
    a = r.uniform(0, 2 * np.pi, k)
    q = s[None] * r.uniform(0.75, 1.25, (k, 6, 1)) * t[:, None] + r.normal(0, 0.12, (k, 6, 3)) * t[:, None]
    q = np.stack([q[..., 0] * np.cos(a)[:, None] - q[..., 1] * np.sin(a)[:, None], q[..., 0] * np.sin(a)[:, None] + q[..., 1] * np.cos(a)[:, None], q[..., 2]], -1) + np.asarray(points)[:, None]
    p = q[:, f].reshape(-1, 3)                              # facettes franches : trois sommets par face
    tri = np.arange(len(p)).reshape(-1, 3)
    nn = np.repeat(_unite(np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])), 3, 0)
    m.ajoute(p, tri, p[:, :2] / 0.5 + p[:, 2:] / 0.5, matiere, n=nn, c=np.column_stack([np.repeat(r.uniform(0.35, 0.95, k), 24), np.full(len(p), 0.15), np.full(len(p), 0.35), np.zeros(len(p))]))


def pied_de_mur(m, r, d, x0, x1, y=-0.125, force=1.0, graine=None):
    """La poussière tassée au pied d'un mur, de `x0` à `x1`, la pièce vers -Y : elle monte un peu contre la pierre et meurt sur le sol. Rien au-delà de 18 cm : les pas l'emportent."""
    if d > 1:
        return m
    g = r.uniform(0, 90) if graine is None else graine
    n, k = ((max(4, int((x1 - x0) / 0.045)), 7), (max(3, int((x1 - x0) / 0.30)), 3))[d]
    x = np.linspace(x0, x1, n)
    b = volume(np.column_stack([x + g, 0 * x, 0 * x]), 0.55, 3, 31) + 0.45 * volume(np.column_stack([x + g, 0 * x, 0 * x + 3]), 0.12, 2, 32)
    large, haut = 0.030 + 0.150 * np.clip(0.42 + 1.7 * b, 0.05, 1) * force, 0.004 + 0.034 * np.clip(0.34 + 1.6 * b, 0.05, 1) * force
    fin = np.minimum(lisse(x - x0, 0.0, 0.22), lisse(x1 - x, 0.0, 0.22))      # deux murs voisins se rejoignent à la même largeur
    large, haut = 0.060 + (large - 0.060) * fin, 0.010 + (haut - 0.010) * fin
    s = np.linspace(0, 1, k)
    X, S = np.meshgrid(x, s, indexing="ij")
    Y = y + 0.035 - (large[:, None] + 0.035) * S
    Z = -0.006 + (haut[:, None] + 0.008) * (1 - S) ** 2.1 + (0.0022 * volume(np.column_stack([X.ravel() + g, Y.ravel(), 0 * X.ravel()]), 0.030, 2, 33).reshape(X.shape) * (S < 0.99) if d == 0 else 0)
    P = np.stack([X, Y, Z], -1)
    gx, gy = np.gradient(P, axis=(0, 1))
    nn = _unite(np.cross(gx, gy).reshape(-1, 3))
    nn *= np.where(nn[:, 2:] < 0, -1, 1)
    i = (np.arange(n - 1)[:, None] * k + np.arange(k - 1)).ravel()
    t = np.concatenate([np.stack([i, i + k, i + k + 1], 1), np.stack([i, i + k + 1, i + 1], 1)])
    P = P.reshape(-1, 3)
    c = np.column_stack([np.full(n * k, 0.42) + 0.10 * np.sin(7 * X.ravel() + g), np.full(n * k, 0.20), np.zeros(n * k), np.clip(0.95 - 0.25 * S.ravel(), 0, 1)])
    m.ajoute(P, accorde(P, t, nn), np.column_stack([X.ravel(), Y.ravel()]) / 0.9 + g, "Calcaire", n=nn, c=c)
    if d == 0:                                              # les éclats tombés du mur s'y prennent
        q = int((x1 - x0) * 7 * force)
        xe = r.uniform(x0 + 0.03, x1 - 0.03, q)
        le = np.interp(xe, x, large)
        ye = r.uniform(0.15, 0.98, q) ** 0.8
        _eclats(m, r, np.column_stack([xe, y - le * ye, np.interp(xe, x, haut) * (1 - ye) ** 2.1 + 0.001]), (0.004, 0.015))
    return m


def niche(m, r, d, demi=0.58, prof=0.44, z0=0.97, zn=2.16, fleche=0.74, avant=-0.135, lampe=(0.0, 0.05, 2.60), force=0.85, tirage=0):
    """Une niche de maçon dans un mur dont la pièce est vers -Y : trois lits de pierres creuses, une conque taillée en bernique, des piédroits et des claveaux,
    une tablette usée par les mains, un piton où pend la lampe. Le mur doit être ouvert sur `demi` mètres de part et d'autre. Rend le point où accrocher la lampe."""
    th = np.linspace(0, np.pi, 181)
    bx, by = demi * np.cos(th), prof * np.sin(th)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(bx), np.diff(by)))])
    L_ = s[-1]

    def carte(q):
        a = np.interp(q[:, 0], s, th)
        n = _unite(np.column_stack([-np.cos(a) / demi, -np.sin(a) / prof, 0 * a]))
        return np.column_stack([demi * np.cos(a), prof * np.sin(a), q[:, 1]]) + n * q[:, 2:3]
    # le fond : trois lits de pierres creuses, joints croisés
    zs = z0 - 0.01 + (zn - z0 + 0.02) * np.array([0, r.uniform(0.33, 0.38), r.uniform(0.66, 0.71), 1.0])
    for j, (a, b) in enumerate(zip(zs[:-1], zs[1:])):
        x = np.array([0, 0.36, 0.70, 1.0]) if j % 2 else np.array([0, 0.19, 0.52, 0.84, 1.0])
        x = L_ * (x + np.concatenate([[0], r.uniform(-0.03, 0.03, len(x) - 2), [0]]))
        for u, v in zip(x[:-1], x[1:]):
            n = max(2, int((v - u) / (0.10, 0.10, 0.22, 0.5)[d]))
            e = np.linspace(u, v, n)
            bloc(m, np.vstack([np.column_stack([e, np.full(n, a)]), np.column_stack([e[::-1], np.full(n, b)])]), carte, 0.006 + 0.008 * r.uniform(), "Calcaire", r, d=d, fond=-0.05, joint=0.006, biseau=0.010, ton=r.uniform(0.30, 0.55))
    # derrière les joints, du mortier : on ne voit jamais le vide
    n = (19, 11, 7, 4)[d]
    a = np.linspace(0, np.pi, n)
    P = np.vstack([np.column_stack([(demi + 0.03) * np.cos(a), (prof + 0.03) * np.sin(a), np.full(n, z)]) for z in (z0 - 0.04, zn + 0.05)])
    i = np.arange(n - 1)
    nn = np.tile(np.column_stack([-np.cos(a), -np.sin(a), 0 * a]), (2, 1))
    t = np.concatenate([np.stack([i, i + 1, i + n + 1], 1), np.stack([i, i + n + 1, i + n], 1)])
    m.ajoute(P, accorde(P, t, nn), P[:, [0, 2]] / 1.1, "Calcaire", n=nn, c=np.tile((0.30, 0.85, 0, 0), (2 * n, 1)))
    # la conque : une seule pierre, taillée comme l'intérieur d'une bernique, côtes et rides de croissance
    k, l, cotes = ((91, 30), (37, 10), (19, 5), (9, 3))[d] + (11,)
    A, F = np.meshgrid(np.linspace(0, np.pi, k), np.linspace(0.05 if d < 3 else 0.0, np.pi / 2, l) ** 1.0, indexing="ij")
    u = np.stack([np.cos(A) * np.sin(F), np.cos(F), np.sin(A) * np.sin(F)], -1)
    creuse = np.zeros(A.shape)
    if d < 2:
        v = volume(np.column_stack([3 * np.cos(A).ravel(), 3 * np.sin(A).ravel(), 3 * F.ravel() + tirage]), 0.9, 3, 41).reshape(A.shape)
        creuse = np.sin(F) ** 0.8 * (0.044 * np.abs(np.sin(cotes * A / 2)) ** 0.70 - 0.022) + 0.0035 * np.sin(26 * F + 2.5 * v) * np.sin(F) + 0.006 * v
        creuse *= 1 - lisse(F, 1.48, np.pi / 2)
    ray = 1 + creuse / 0.55
    P = np.stack([demi * u[..., 0] * ray, prof * u[..., 1] * ray, zn + fleche * u[..., 2] * ray], -1)
    ga, gf = np.gradient(P, axis=(0, 1))
    nn = _unite(np.cross(ga, gf).reshape(-1, 3))
    dedans = (np.array([0, 0, zn + 0.1]) - P.reshape(-1, 3))
    nn *= np.where((nn * dedans).sum(1, keepdims=True) < 0, -1, 1)
    i = (np.arange(k - 1)[:, None] * l + np.arange(l - 1)).ravel()
    t = np.concatenate([np.stack([i, i + l, i + l + 1], 1), np.stack([i, i + l + 1, i + 1], 1)])
    sillon = np.exp(-(np.abs(np.sin(cotes * A / 2)) / 0.22) ** 2) * np.sin(F)
    c = np.stack([0.48 + 0.10 * np.cos(2 * A), 0.12 + 0.60 * sillon + 0.30 * np.cos(F), 0.10 + 0.45 * np.abs(np.sin(cotes * A / 2)) ** 6 * np.sin(F), 0 * A], -1).reshape(-1, 4)
    m.ajoute(P.reshape(-1, 3), accorde(P.reshape(-1, 3), t, nn), np.column_stack([(A * 0.55 * np.sin(F)).ravel(), (F * 0.55).ravel()]) / 2.0 + 0.13 * tirage, "Calcaire", n=nn, c=np.clip(c, 0, 1))
    # le tour : deux piédroits de trois pierres, neuf claveaux, la clef un peu plus haute ; ils couvrent la coupe du mur
    face = plan((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    h = -avant
    for cote in (-1, 1):
        z = np.array([z0 - 0.02, z0 + (zn - z0) * r.uniform(0.30, 0.38), z0 + (zn - z0) * r.uniform(0.62, 0.72), zn])
        for a, b in zip(z[:-1], z[1:]):
            g = 0.19 + r.uniform(-0.02, 0.03)
            bloc(m, [(cote * (demi - 0.012), a), (cote * (demi + g), a), (cote * (demi + g), b), (cote * (demi - 0.012), b)][::cote], face, h + r.uniform(-0.006, 0.010), "Calcaire", r, d=d, fond=-0.06, joint=0.005, biseau=0.014,
                 ton=r.uniform(0.35, 0.65))
    for j in range(9):
        a, b = np.pi * j / 9, np.pi * (j + 1) / 9
        q = (5, 5, 3, 2)[d]
        e = np.linspace(a, b, q)
        g = 0.19 + (0.055 if j == 4 else r.uniform(-0.012, 0.018))
        dans = np.column_stack([(demi - 0.012) * np.cos(e), zn + (fleche - 0.012) * np.sin(e)])
        hors = np.column_stack([(demi + g) * np.cos(e), zn + (fleche + g) * np.sin(e)])[::-1]
        bloc(m, np.vstack([hors[::-1], dans[::-1]]), face, h + (0.022 if j == 4 else r.uniform(-0.006, 0.010)), "Calcaire", r, d=d, fond=-0.06, joint=0.005, biseau=0.014, ton=r.uniform(0.35, 0.65))
    # derrière ce tour, une gangue de mortier : aucun joint ne donne sur le vide
    q = (19, 11, 7, 5)[d]
    e = np.linspace(0, np.pi, q)
    dans = np.vstack([[(demi + 0.01, z0 - 0.10)], np.column_stack([(demi + 0.01) * np.cos(e), zn + (fleche + 0.01) * np.sin(e)]), [(-demi - 0.01, z0 - 0.10)]])
    hors = np.vstack([[(demi + 0.34, z0 - 0.16)], np.column_stack([(demi + 0.34) * np.cos(e), zn + (fleche + 0.36) * np.sin(e)]), [(-demi - 0.34, z0 - 0.16)]])
    n = len(dans)
    P = np.vstack([np.column_stack([x[:, 0], np.full(n, 0.045), x[:, 1]]) for x in (dans, hors)])
    i = np.arange(n - 1)
    t = np.concatenate([np.stack([i, i + 1, i + n + 1], 1), np.stack([i, i + n + 1, i + n], 1)])
    nn = np.tile((0.0, -1.0, 0.0), (2 * n, 1))
    m.ajoute(P, accorde(P, t, nn), P[:, [0, 2]] / 1.1 + 0.2, "Calcaire", n=nn, c=np.tile((0.30, 0.85, 0, 0), (2 * n, 1)))
    # la tablette : une dalle qui dépasse, l'arête mangée au milieu par quarante ans de mains
    lit = lambda p: np.column_stack([p[:, 0], 0.16 - p[:, 1], z0 + 0.012 + p[:, 2]])
    creux_ = (0.022 + 0.010 * r.uniform()) * (d == 0)       # de loin la dalle est droite : son contour reste convexe
    xa = np.linspace(-demi - 0.10, demi + 0.10, (25, 9, 5, 2)[d])
    bord_ = 0.16 - avant + 0.055 - creux_ * np.exp(-(xa / 0.26) ** 2)
    contour = np.vstack([np.column_stack([xa, bord_]), [(demi + 0.10, -0.01)], [(demi - 0.02, -0.01)], np.column_stack([np.linspace(demi * 0.95, -demi * 0.95, (13, 7, 5, 3)[d]), -0.01 - (prof - 0.16) * np.sqrt(np.clip(1 - np.linspace(0.95, -0.95, (13, 7, 5, 3)[d]) ** 2, 0, 1))]), [(-demi - 0.10, -0.01)]])
    bloc(m, contour, lit, 0.0, "Dalle", r, d=d, fond=-0.14, joint=0.002, biseau=0.016, ton=0.60)
    from .formes import grille
    grille(m, plan((0, 0, z0 - 0.125), (1, 0, 0), (0, 1, 0), (0, 0, -1)), [-demi - 0.09, demi + 0.09], [avant - 0.03, 0.15], "Dalle", c=(0.4, 0.6, 0, 0))
    # ce qui s'est déposé
    if d < 2:
        for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
            if mat == "Dalle" and n is not None:
                ici = (np.abs(p[:, 0]) < demi + 0.11) & (np.abs(p[:, 2] - z0) < 0.03) & (n[:, 2] > 0.6)
                if ici.any():
                    c = np.array(c, float)
                    v = volume(p[ici], 0.10, 3, 43)
                    main = np.exp(-(p[ici][:, 0] / 0.30) ** 2) * lisse(p[ici][:, 1], 0.10, -0.06)
                    c[ici, 3] = np.clip(0.55 + 0.25 * lisse(p[ici][:, 1], 0.0, 0.3) + 0.6 * v - 1.1 * main, 0, 0.9)
                    c[ici, 2] = np.clip(c[ici, 2] + 0.6 * main, 0, 1)
                    m.lots[i] = (p, n, uv, c, t, mat)
    # le piton et sa chaîne courte
    o = np.array(lampe, float)
    sinf = np.sqrt(max(0.0, 1 - (o[1] / prof) ** 2))
    haut = np.array([o[0], o[1], zn + fleche * sinf * 0.985])
    if d < 3:
        from .ferrures import anneau, chainette, tournage
        tournage(m, [(0.030, 0.006), (0.027, -0.004), (0.013, -0.012), (0.011, -0.045), (0.0, -0.050)][::-1], "Fer", cotes=(14, 8, 6)[d], o=tuple(haut), c=(0.4, 0.4, 0.5, 0))
        anneau(m, haut - (0, 0, 0.066), (0, 1, 0), 0.020, 0.0052, d, "Fer", (0.45, 0.35, 0.6, 0))
        if haut[2] - 0.085 - o[2] > 0.05:
            chainette(m, haut - (0, 0, 0.082), o, d, 0.0055, 0.046, "Fer")
    if d < 2:
        enfume(m, o + (0, 0, -0.06), force, 0.20, 0.62, 3 + tirage, ouvre=0.50, sauf=("Cuivre", "Bois"))
    return o
