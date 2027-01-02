"""Terre, mousse et mottes : ce qui se dépose et ce qui pousse au pied des pierres, en vraie épaisseur.

La mousse suit l'eau : sous un couronnement qui goutte, dans un joint, au pied d'un mur à l'ombre. Elle n'est jamais un tapis.
"""
from __future__ import annotations

import math

import numpy as np

from .formes import AO, TEINTE, Maille, courbe, grille, joint, masques, nettoie, unit
from .usure import cotes, coupe


def bruit(x, y, pas, octaves=3, graine=0):
    """Bruit lisse du plan, de −1 à 1, sans période visible ; `pas` : taille en mètres de ses plus grosses bosses."""
    r = np.random.default_rng(graine)
    s, poids = 0.0, 0.0
    for k in range(octaves):
        t = r.uniform(-1, 1, (64, 64))
        f = 2.0 ** k / pas
        u, v = np.asarray(x) * f + r.uniform(0, 64), np.asarray(y) * f + r.uniform(0, 64)
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        a, b = u - i, v - j
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        q = lambda di, dj: t[(i + di) % 64, (j + dj) % 64]
        w = 0.5 ** k
        s = s + w * ((q(0, 0) * (1 - a) + q(1, 0) * a) * (1 - b) + (q(0, 1) * (1 - a) + q(1, 1) * a) * b)
        poids += w
    return 1.5 * s / poids


def normales(P):
    """Normales d'une grille de points (n, m, 3), du côté où tourne la grille."""
    return unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))


def surface(A, P, N, U, V, zone, garde=None, teinte=None, ao=None) -> Maille:
    """Maille d'une grille déjà calculée. `garde` : les points visibles ; un triangle dont aucun sommet ne l'est disparaît."""
    pl, z, mat = A.zone(zone)
    t = grille(*P.shape[:2])
    if garde is not None:
        t = t[garde.ravel()[t].any(1)]
    if not len(t):
        return Maille.vide()
    c = masques(P.shape[0] * P.shape[1], A.u() if teinte is None else teinte)
    if ao is not None:
        c[:, AO] = ao.ravel()
    m = nettoie(Maille(P.reshape(-1, 3).copy(), N.reshape(-1, 3).copy(), pl.uv(z.nom, U.ravel(), V.ravel()), c, t, np.full(len(t), mat), np.zeros(len(t), int)))
    return m.garde(np.arange(len(m.t)))


def _lisiere(m: Maille, h) -> Maille:
    """Ne garde que ce qui est au-dessus de zéro, coupé juste sur la ligne : la mousse finit en courbe, sans marche d'escalier."""
    i, j = cotes(m)
    k = (h[i] > 0) != (h[j] > 0)
    i, j = i[k], j[k]
    f = (h[i] / (h[i] - h[j]))[:, None]
    x = lambda c: c[i] + (c[j] - c[i]) * f
    uv, c, n = x(m.uv), x(m.c), len(m.v)
    m = coupe(m, i, j, x(m.v), unit(x(m.n)))
    m.uv[n:], m.c[n:] = uv, c
    h = np.concatenate([h, np.zeros(len(i))])
    return m.garde(np.flatnonzero(h[m.t].max(1) > 0))


def mousse_le_long(A, ligne, d1, n1, l1, d2, n2, l2, ep=0.014, dense=0.5, pas=0.010, haute=True, semis=(150, 150)) -> Maille:
    """Coussins de mousse dans un angle creux. Ils épousent les deux faces et s'arrêtent où ils veulent, en langues inégales.

    `ligne` : le fond de l'angle ; `d1`, `d2` : sur chaque face, la direction qui s'en éloigne ; `n1`, `n2` : leurs normales ;
    `l1`, `l2` : jusqu'où la mousse monte ; `dense` : −0.3 quelques taches, 0.5 par plaques, 1 partout ; `semis` : petits
    coussins isolés par mètre, sur chaque face.
    """
    d1, n1, d2, n2 = (np.asarray(x, float) for x in (d1, n1, d2, n2))
    z = A.zone("Jardin:mousse1")[1]
    if l1 + l2 > z.h:
        raise ValueError(f"mousse trop large pour sa bande : {l1 + l2:.3f} m")
    g = int(A.r.integers(1 << 30))
    q = courbe(np.asarray(ligne, float), pas)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    w = np.linspace(-l1, l2, max(3, round((l1 + l2) / pas) + 1))
    w[np.argmin(np.abs(w))] = 0.0                                                # un rang de points au fond de l'angle
    sens = unit(np.gradient(q, axis=0))
    S, W = np.meshgrid(s, w, indexing="ij")
    sur1 = W < 0
    d = np.abs(W)
    base = q[:, None] + np.where(sur1, d, 0)[..., None] * d1 + np.where(sur1, 0, d)[..., None] * d2
    m = np.clip(0.5 + W / 0.024, 0, 1)
    m = (m * m * (3 - 2 * m))[..., None]
    N = unit(n1 * (1 - m) + n2 * m)
    vie = dense + 0.95 * bruit(S, 0 * S, 0.34, 2, g) + 0.45 * bruit(S, 0 * S, 0.10, 2, g + 1)
    L = np.where(sur1, l1, l2) * np.clip(0.62 + 0.55 * bruit(S, 0 * S + np.where(sur1, 0.0, 9.0), 0.13, 3, g + 2), 0.12, 1.0)
    bout = np.clip(np.minimum(S, s[-1] - S) / 0.03, 0, 1)
    e = np.clip(d / np.maximum(L, 1e-4), 0, 2)
    h = vie * (1 - e ** 1.6) * bout + (0.50 * bruit(S, W, 0.040, 2, g + 3) + 0.34 * bruit(S, W, 0.017, 2, g + 4)) * (1 - 0.45 * np.clip(e, 0, 1)) - 0.9 * np.clip(e - 1, 0, 1)
    h[[0, -1]], h[:, [0, -1]] = np.minimum(h[[0, -1]], -0.02), np.minimum(h[:, [0, -1]], -0.02)      # jamais coupée au bord de sa grille
    lit = np.tanh(np.abs(h) ** 0.72 * np.sign(h) / 1.1) * 1.1                      # un coussin monte raide puis s'arrondit
    P = base + (ep * np.maximum(lit, 0) + 0.0002)[..., None] * N
    K = normales(P)
    K = np.where(np.einsum("ijk,ijk->ij", K, N)[..., None] < 0, -K, K)
    K = unit(K + 0.55 * np.exp(-np.clip(h, 0, 1) / 0.10)[..., None] * N)
    pl, _, mat = A.zone("Jardin:mousse1")
    t = grille(*S.shape)
    t = t[(h.ravel()[t] > 0).any(1)]
    r = []
    if len(t):
        c = masques(S.size, A.u(0.25, 0.9))
        c[:, AO] = np.clip(0.52 + 0.62 * h, 0.45, 1.0).ravel()
        r.append(_lisiere(Maille(P.reshape(-1, 3), K.reshape(-1, 3), pl.uv(z.nom, (A.u(0, z.l) + S).ravel(), (W + l1 + A.u(0, z.h - l1 - l2)).ravel()), c, t, np.full(len(t), mat), np.zeros(len(t), int)), h.ravel()))
    for face, nb in zip((sur1, ~sur1), semis):                                   # la lisière : de petits coussins par grappes, de plus en plus isolés
        bord = np.argwhere(face & (np.abs(h) < 0.30) & (d < 1.45 * L) & (bout > 0.5))
        if not len(bord):
            continue
        k = A.r.permutation(len(bord))[:max(1, int(nb * s[-1] * np.clip(0.35 + dense, 0.15, 1.1) / 4))].repeat(4)
        i, j = bord[k].T
        x = A.r.normal(0, 0.0065, (len(k), 2)) * ([1.5, 1.0])
        o = base[i, j] + x[:, :1] * sens[i] + np.where(face[i, j], np.maximum(x[:, 1], 0.002 - d[i, j]), 0)[:, None] * (d1 if face is sur1 else d2)
        r.append(coussins(A, o, N[i, j], 0.0026 + 0.0062 * A.r.random(len(k)) ** 1.8))
    if haute:                                                                    # les soies de la mousse : un fil roux d'un centimètre et sa capsule
        i, j = np.nonzero(h > 0.55)
        k = A.r.permutation(len(i))[:int(0.016 * len(i))]
        for a, b in zip(i[k], j[k]):
            o, n = P[a, b], unit(K[a, b] + A.r.normal(0, 0.35, 3) + [0, 0, 0.5])
            x = A.u(0.007, 0.015)
            penche = o + x * n + [0, 0, 0.0015]
            r.append(A.tube([o - 0.001 * n, o + 0.6 * x * n, penche, penche + 0.0016 * unit(n + [A.u(-1, 1), A.u(-1, 1), -0.2]), penche + 0.0030 * unit(n + [A.u(-1, 1), A.u(-1, 1), -0.6])],
                            np.array([0.00022, 0.00020, 0.00022, 0.00060, 0.00025]), "Jardin:tige1", 4, tour=0.05, teinte=0.9))
    return joint(r, False) if r else Maille.vide()


def coussins(A, O, N, R) -> Maille:
    """Petits dômes de mousse, un par point de `O`, tournés selon `N`."""
    if not len(O):
        return Maille.vide()
    v, f = _boule(1)
    f = f[v[f].mean(1)[:, 2] > -0.05]
    vu, f = np.unique(f, return_inverse=True)
    v, f = v[vu], f.reshape(-1, 3)
    pl, z, mat = A.zone("Jardin:mousse1")
    n, c = len(O), len(v)
    X = unit(np.cross(N, [0.31, 0.17, 0.94]))
    Y = np.cross(N, X)
    a = A.r.uniform(0, 2 * np.pi, n)
    X, Y = np.cos(a)[:, None] * X + np.sin(a)[:, None] * Y, np.cos(a)[:, None] * Y - np.sin(a)[:, None] * X
    k = R[:, None] * (1 + A.r.normal(0, 0.15, (n, c)))
    l, h = k * A.r.uniform(0.85, 1.35, (n, 1)), k * A.r.uniform(0.34, 0.62, (n, 1))
    P = O[:, None] + (l * v[:, 0])[..., None] * X[:, None] + (k * v[:, 1])[..., None] * Y[:, None] + (h * v[:, 2] - 0.0006)[..., None] * N[:, None]
    M = unit(v[:, 0][None, :, None] * X[:, None] + v[:, 1][None, :, None] * Y[:, None] + 1.5 * np.maximum(v[:, 2], 0.05)[None, :, None] * N[:, None])
    u, w = A.r.uniform(0, z.l, (n, 1)), A.r.uniform(0.02, z.h - 0.02, (n, 1))
    m = masques(n * c, 0.5)
    m[:, AO] = np.clip(0.50 + 0.55 * v[:, 2], 0.4, 1)[None].repeat(n, 0).ravel()
    m[:, TEINTE] = A.r.uniform(0.35, 1.0, n).repeat(c)
    t = (f[None] + (np.arange(n) * c)[:, None, None]).reshape(-1, 3)
    p = P.reshape(-1, 3)
    envers = np.einsum("ij,ij->i", np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), M.reshape(-1, 3)[t].mean(1)) < 0
    t[envers] = t[envers][:, ::-1]
    uv = pl.uv(z.nom, (u + l * v[:, 0]).ravel(), (w + k * v[:, 1]).ravel())
    return Maille(p, M.reshape(-1, 3), uv, m, t, np.full(len(t), mat), np.repeat(np.arange(n), len(f)))


def terre(A, lx, ly, bord, dome=0.07, creux=0.0, pas=0.022, zone="Jardin:humus1", rond=False) -> tuple:
    """Terre d'une plate-bande centrée : tassée contre la pierre, bombée au milieu, jamais lisse. Rend (maille, hauteur(x, y)).
    `rond` : un disque de diamètre `lx`, autour d'un arbre."""
    g = int(A.r.integers(1 << 30))
    z = A.zone(zone)[1]
    def haut(x, y):
        d = lx / 2 - np.hypot(x, y) if rond else np.minimum(lx / 2 - np.abs(x), ly / 2 - np.abs(y))
        return (bord + dome * (1 - np.exp(-np.clip(d, 0, None) / 0.20)) - creux * np.exp(-np.clip(d, 0, None) / 0.03)
                + 0.011 * bruit(x, y, 0.19, 2, g) + 0.0075 * bruit(x, y, 0.055, 3, g + 1))
    x = np.linspace(-lx / 2, lx / 2, round(lx / pas) + 1)
    r = []
    for k in range(math.ceil(ly / z.h - 1e-6)):
        y = np.linspace(-ly / 2 + k * z.h, min(ly / 2, -ly / 2 + (k + 1) * z.h), max(2, round(min(z.h, ly - k * z.h) / pas) + 1))
        X, Y = np.meshgrid(x, y, indexing="ij")
        P = np.stack([X, Y, haut(X, Y)], -1)
        e = 0.004
        N = unit(np.stack([-(haut(X + e, Y) - haut(X - e, Y)) / (2 * e), -(haut(X, Y + e) - haut(X, Y - e)) / (2 * e), np.ones_like(X)], -1))
        r.append(surface(A, P, N, X + lx, Y + ly / 2 - k * z.h, zone, np.hypot(X, Y) < lx / 2 if rond else None, teinte=0.45))
    return joint(r, False), haut


def _boule(niveau):
    v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    for _ in range(niveau):
        vu, g = {}, []
        def milieu(a, b):
            k = (min(a, b), max(a, b))
            if k not in vu:
                vu[k] = len(v)
                v.append(tuple(unit(np.add(v[a], v[b]))))
            return vu[k]
        for a, b, c in f:
            x, y, z = milieu(a, b), milieu(b, c), milieu(c, a)
            g += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        f = g
    return np.array(v, float), np.array(f)


def mottes(A, places, haut, tailles=(0.006, 0.019), zone="Jardin:humus1") -> Maille:
    """Mottes et miettes posées sur la terre, enfoncées d'un tiers : sans elles, un sol est un drap."""
    pl, z, mat = A.zone(zone)
    r = []
    for x, y in places:
        R = tailles[0] + (tailles[1] - tailles[0]) * A.u() ** 2.2
        v, f = _boule(2 if R > 0.011 else 1)
        ph = A.r.uniform(0, 6.28, 6)
        e = 1 + 0.20 * np.sin(3.1 * v[:, 0] + ph[0]) * np.sin(2.7 * v[:, 1] + ph[1]) + 0.14 * np.sin(6.3 * v[:, 2] + ph[2]) * np.sin(5.2 * v[:, 0] + ph[3]) + A.r.normal(0, 0.05, len(v))
        p = v * e[:, None] * R * [A.u(0.85, 1.25), A.u(0.85, 1.25), A.u(0.62, 0.9)]
        uv = pl.uv(z.nom, A.u(0, 1.2) + p[:, 0] + 0.5 * p[:, 2], np.clip(A.u(0.03, z.h - 0.06) + p[:, 1] + 0.4 * p[:, 2], 0.001, z.h - 0.001))
        m = Maille(p, unit(v / [1, 1, 0.8]), uv, masques(len(v), A.u(0.2, 0.9)), f, np.full(len(f), mat), np.zeros(len(f), int))
        g = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
        if np.einsum("ij,ij->", g, v[f].mean(1)) < 0:
            m.t[:] = m.t[:, ::-1]
        r.append(m.rz(A.u(0, 360)).deplace(x, y, float(haut(np.float64(x), np.float64(y))) + 0.22 * R))
    return joint(r) if r else Maille.vide()
