"""La marée du jour : poissons, coquilles et bacs de sel. Ce que l'on pose sur un comptoir du quai."""
from __future__ import annotations

import math

import numpy as np

from ..formes import AO, Maille, grille, joint, masques, nettoie, unit
from ..vivant import POISSON_CORPS, POISSON_OEIL


def poisson(A, L=0.36, creve=0.0, teinte=None) -> Maille:
    """Un maquereau de rade couché sur le flanc, la tête vers +X, le dos vers +Y. `creve` : cambrure du corps, en mètres.

    Le flanc peint couvre les deux côtés. L'œil, l'ouïe, les deux dorsales, les pinnules et la queue fourchue sont de la vraie forme.
    """
    from scipy.interpolate import PchipInterpolator
    q0 = np.array([0.0, 0.03, 0.09, 0.17, 0.27, 0.40, 0.54, 0.68, 0.80, 0.885, 0.935, 0.962])
    H = PchipInterpolator(q0, np.array([0.005, 0.030, 0.056, 0.080, 0.097, 0.104, 0.094, 0.066, 0.036, 0.018, 0.0135, 0.0150]) * L)      # demi-hauteur
    G = PchipInterpolator(q0, np.array([0.004, 0.022, 0.044, 0.057, 0.064, 0.064, 0.054, 0.036, 0.019, 0.0095, 0.0075, 0.0030]) * L)     # demi-épaisseur
    s = np.array([0.0, 0.012, 0.030, 0.055, 0.085, 0.120, 0.160, 0.198, 0.206, 0.214, 0.255, 0.320, 0.400, 0.480, 0.560, 0.640, 0.715, 0.785, 0.845, 0.895, 0.935, 0.962])
    bord = np.interp(s, [0, 0.10, 0.198, 0.206, 0.214, 0.27, 1], [1, 1, 1.035, 1.020, 0.965, 1, 1])                                   # l'opercule se soulève au bord de l'ouïe
    k = 20
    a = np.linspace(0, 2 * math.pi, k + 1)
    axe = lambda q: np.array([L * (0.46 - q), creve * (1 - (2 * q - 0.9) ** 2), 0.0])
    P = np.array([axe(q) + np.column_stack([0 * a, float(H(q)) * np.cos(a), float(G(q)) * f * np.sin(a)]) for q, f in zip(s, bord)])
    da = np.gradient(np.concatenate([P[:, -2:-1], P, P[:, 1:2]], 1), axis=1)[:, 1:-1]
    N = unit(np.cross(da, np.gradient(P, axis=0)))
    N = np.where((N * (P - np.array([axe(q) for q in s])[:, None])).sum(-1, keepdims=True) < 0, -N, N)
    N[0] = [1, 0, 0]
    pl, z, mat = A.zone("Terre:poisson1")
    corps, (ox, oy, or_) = POISSON_CORPS, POISSON_OEIL
    x = (1 - np.cos(a)) / 2                                                                          # du dos au ventre, puis retour par l'autre flanc
    uv = np.array([pl.uv(z.nom, (0.02 + 0.96 * x) * z.l, np.full(k + 1, (0.012 + 0.975 * q / s[-1]) * corps * z.h)) for q in s])
    t, te = grille(len(s), k + 1), A.u() if teinte is None else teinte
    c = masques(P[..., 0].size, te)
    c[:, AO] = np.repeat(np.interp(s, [0, 0.204, 0.212, 0.235, 1], [1, 1, 0.30, 1, 1]), k + 1)
    r = [nettoie(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), c, t, np.full(len(t), mat), np.zeros(len(t), int)))]

    def voile(pied, bout, ventre=0.0, z0=0.0, u=(0.03, 0.60)):
        """Nageoire à deux faces, du pied au bout, en fractions de L. `ventre` : bombé en mètres ; `z0` : hauteur, ou une par rang."""
        b, h = np.asarray(pied, float), np.asarray(bout, float)
        rangs = np.array([b, 0.5 * (b + h), h])
        m = len(b)
        zz = np.broadcast_to(np.asarray(z0, float).reshape(-1, 1), (3, m)) + ventre * np.array([0, 1.0, 0.6])[:, None] * np.sin(np.linspace(0.4, 2.7, m))
        q = np.stack([L * (0.46 - rangs[..., 0]), L * rangs[..., 1] + creve * (1 - (2 * rangs[..., 0] - 0.9) ** 2), zz], -1)
        n = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
        n = n * np.sign(n[..., 2:].sum() or 1.0)
        w = pl.uv(z.nom, np.broadcast_to(np.linspace(*u, m) * z.l, (3, m)), np.broadcast_to(np.array([0.985, 0.915, 0.845])[:, None] * z.h, (3, m))).reshape(-1, 2)
        for cote in (1, -1):
            tr = grille(3, m)
            r.append(nettoie(Maille((q + 0.00035 * cote * n).reshape(-1, 3), cote * n.reshape(-1, 3), w, masques(3 * m, te), tr, np.full(len(tr), mat), np.zeros(len(tr), int))))

    h = lambda q: float(H(q)) / L
    pli = A.u(-0.006, 0.006)
    for c_ in (1, -1):                                                                                # la queue : deux lobes en faux
        voile([(0.945, 0.0150 * c_), (0.953, 0.0115 * c_), (0.960, 0.0080 * c_), (0.965, 0.0045 * c_), (0.968, 0.0010 * c_)],
              [(1.085, 0.100 * c_), (1.058, 0.073 * c_), (1.030, 0.046 * c_), (1.006, 0.022 * c_), (0.990, 0.0010 * c_)], pli + 0.004 * c_, u=(0.03, 0.34))
    d = np.linspace(0, 1, 6)
    voile([(0.33 + 0.15 * e, h(0.33 + 0.15 * e) * 0.985) for e in d], [(0.352 + 0.145 * e, h(0.33 + 0.15 * e) + (0.060 - 0.058 * e ** 0.8) + 0.006 * (i % 2)) for i, e in enumerate(d)], 0.003)
    for c_ in (1, -1):                                                                                # seconde dorsale et anale, puis cinq pinnules de chaque côté
        voile([(0.60 + 0.085 * e, c_ * h(0.60 + 0.085 * e) * 0.985) for e in d[::2] * 1.0], [(0.622 + 0.085 * e, c_ * (h(0.60 + 0.085 * e) + 0.032 - 0.024 * e)) for e in d[::2] * 1.0], 0.002 * c_, u=(0.1, 0.4))
        for q in (0.715, 0.752, 0.789, 0.826, 0.863):
            voile([(q, c_ * h(q) * 0.97), (q + 0.018, c_ * h(q + 0.018) * 0.97)], [(q + 0.026, c_ * (h(q) + 0.0115)), (q + 0.031, c_ * (h(q + 0.018) + 0.006))], u=(0.2, 0.28))
    for c_ in (1, -1):                                                                                # pectorales et pelviennes, plaquées sur les flancs
        f = lambda q, y: c_ * (float(G(q)) * math.sqrt(max(1 - (y / h(q)) ** 2, 0.05)) + 0.0012)
        voile([(0.222, 0.020), (0.224, 0.010), (0.226, 0.000), (0.226, -0.008)], [(0.318, 0.002), (0.322, -0.014), (0.312, -0.030), (0.292, -0.042)], 0.0015 * c_, (f(0.224, 0.006), f(0.27, 0.0) + 0.001 * c_, f(0.31, -0.02) + 0.003 * c_), (0.1, 0.5))
        voile([(0.300, -0.086), (0.312, -0.090), (0.322, -0.092)], [(0.372, -0.098), (0.366, -0.107), (0.352, -0.110)], 0.0, 0.006 * c_, (0.1, 0.4))
        e = 0.088                                                                                      # l'œil, un dôme brillant
        y0 = 0.14 * h(e)
        o = axe(e) + [0, L * y0, c_ * float(G(e)) * math.sqrt(1 - 0.14 ** 2)]
        n = unit(np.array([0.34, 0.10, c_ * 1.0]))
        i = unit(np.cross([0, 1.0, 0], n)) * c_
        j = np.cross(n, i)
        R, m = 0.0215 * L, 14
        b = np.linspace(0, 2 * math.pi, m + 1)
        ray, mont = np.array([0.0, 0.45, 0.80, 1.0]), np.array([0.34, 0.27, 0.10, -0.16])
        q = o + R * (ray[:, None, None] * (np.cos(b)[None, :, None] * i + np.sin(b)[None, :, None] * j) + mont[:, None, None] * n)
        nn = unit(n + (0.9 * ray ** 1.5)[:, None, None] * (np.cos(b)[None, :, None] * i + np.sin(b)[None, :, None] * j))
        w = pl.uv(z.nom, ox * z.l + or_ * ray[:, None] * np.cos(b)[None], oy * z.h + or_ * ray[:, None] * np.sin(b)[None]).reshape(-1, 2)
        tr = grille(4, m + 1)
        r.append(nettoie(Maille(q.reshape(-1, 3), nn.reshape(-1, 3), w, masques(4 * (m + 1), te), tr, np.full(len(tr), mat), np.zeros(len(tr), int))))
    return joint(r)


def bac_de_poissons(A, L, P, n=5) -> Maille:
    """Un bac de maquereaux sur le sel : rangés en tuiles, chacun couché sur le voisin, et le sel remonté autour d'eux."""
    f, creux = [], []
    pas = (P - 0.13) / n
    for k in range(n):
        l = A.u(0.35, 0.41)
        y, x, cap = -P / 2 + 0.075 + pas * (k + 0.5) + A.u(-0.004, 0.004), A.u(-0.035, 0.035) + 0.03 * (k % 2), A.u(-4.5, 4.5)
        f.append(poisson(A, l, A.u(-0.012, 0.014), A.u(0.1, 0.9)).rx(8 + A.u(-3, 3)).rz(180 + cap).deplace(x, y, 0.064 + 0.0035 * (k > 0)))
        d = 0.40 * l * np.array([math.cos(math.radians(cap)), math.sin(math.radians(cap))])
        creux.append((x - d[0], y - d[1], x + d[0], y + d[1], 0.040))
    lit = lit_de_sel(A, L - 0.014, P - 0.014, 0.034, 0.012, creux)
    m = joint(f)
    i = np.flatnonzero(m.n[:, 2] > 0.80)                                                              # du sel resté sur les dos
    i = i[A.r.permutation(len(i))[:34]]
    O = np.column_stack([A.r.uniform(-0.47, 0.47, 90) * L, A.r.uniform(-0.46, 0.46, 90) * P])
    from scipy.spatial import cKDTree
    z = lit.v[cKDTree(lit.v[:, :2]).query(O)[1], 2]
    return joint([m, lit, cristaux(A, np.vstack([np.column_stack([O, z]), m.v[i] + 0.0003 * m.n[i]]), (0.0022, 0.0050))])


def coquille(A, R=0.040, dedans=False) -> Maille:
    """Valve de pétoncle posée le dos au ciel. `dedans` : retournée, on voit sa nacre. Les côtes sont dans la matière."""
    n = 23
    a = np.linspace(-math.pi + 0.55, math.pi - 0.55, n)
    q = np.array([0.0, 0.16, 0.36, 0.60, 0.82, 1.0])
    U = np.array([0.0, -0.95 * R])
    bord = R * (1 + 0.010 * np.cos(math.pi * np.arange(n)))[:, None] * np.column_stack([1.05 * np.sin(a), np.cos(a)])
    def haut(s):
        return np.where(s > 0.34, 1 - ((np.maximum(s, 0.34) - 0.34) / 0.66) ** 1.7, 1 - 0.62 * ((0.34 - np.minimum(s, 0.34)) / 0.34) ** 1.8)
    P = np.array([np.column_stack([U + s * (bord - U), np.full(n, 0.30 * R * haut(s))]) for s in q])
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N = np.where(N[..., 2:] < 0, -N, N)
    N[0] = [0, -0.45, 0.89]
    pl, z, mat = A.zone("Terre:coquille1")
    uv = np.array([pl.uv(z.nom, (0.02 + 0.96 * np.linspace(0, 1, n)) * z.l, np.full(n, (0.015 + 0.97 * s) * z.h)) for s in q]).reshape(-1, 2)
    v, t, te = P.reshape(-1, 3), grille(len(q), n), A.u()
    g = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    t = np.where((g[:, 2] < 0)[:, None], t[:, ::-1], t)
    e = np.array([(-0.36, -0.98), (0.36, -0.98), (0.27, -0.70), (-0.27, -0.70)]) * R                     # les oreilles, de part et d'autre du crochet
    ev = np.column_stack([e, np.array([0.05, 0.05, 0.16, 0.16]) * R])
    r = [nettoie(Maille(v, N.reshape(-1, 3), uv, masques(len(v), te), t, np.full(len(t), mat), np.zeros(len(t), int))),
         Maille(ev, np.tile([0, -0.35, 0.93], (4, 1)), pl.uv(z.nom, np.array([0.02, 0.10, 0.08, 0.04]), np.array([0.05, 0.05, 0.02, 0.02])), masques(4, te), np.array([[0, 1, 2], [0, 2, 3]]), np.full(2, mat), np.zeros(2, int))]
    if dedans:                                                                                        # la peau du dedans, lisse et claire, puis on retourne le tout
        r.append(nettoie(Maille(v - 0.030 * R * N.reshape(-1, 3), -N.reshape(-1, 3), pl.uv(z.nom, np.tile(np.linspace(0.02, 0.20, n), len(q)), np.repeat(0.004 + 0.030 * q, n)), masques(len(v), 1.0), t[:, ::-1], np.full(len(t), mat), np.zeros(len(t), int))))
        return joint(r).ry(180).deplace(z=0.31 * R)
    return joint(r)


def bulot(A, h=0.062) -> Maille:
    """Bulot couché : quatre tours qui s'ouvrent, l'opercule dans l'ombre."""
    n, k = 9, 15
    a = np.linspace(0, 2 * math.pi, n)
    def rayon(s):                                                                                     # de la pointe (0) au siphon (1)
        tours = 4.4 * np.clip(s, 0, None) ** 0.72
        corps = 0.33 * np.clip(s, 0, 1) ** 0.80 * (1 - 0.72 * (np.clip(s - 0.80, 0, None) / 0.20) ** 1.6)
        return corps * (0.86 + 0.20 * np.abs(np.sin(math.pi * tours)) ** 0.7)
    s = np.concatenate([[0.0], np.linspace(0.07, 1.0, k - 1)])
    S = np.clip(s[:, None] + 0.11 * (a / (2 * math.pi))[None] * np.clip(s[:, None] * 3, 0, 1) * (s[:, None] < 0.97), 0, 1)
    Rr = h * rayon(S)
    P = np.stack([Rr * np.cos(a), Rr * np.sin(a), h * (1 - S)], -1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    if np.einsum("ijk,ijk->", N[2:-2, :-1], P[2:-2, :-1] * [1, 1, 0]) < 0:
        N = -N
    N[:, 0] = N[:, -1] = unit(N[:, 0] + N[:, -1])
    N[0] = [0, 0, 1]
    pl, z, mat = A.zone("Terre:coquille1")
    uv = pl.uv(z.nom, np.broadcast_to((0.02 + 0.96 * a / (2 * math.pi)) * z.l, S.shape), (0.02 + 0.95 * S) * z.h).reshape(-1, 2)
    v, t = P.reshape(-1, 3), grille(k, n)
    g = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    t = np.where((np.einsum("ij,ij->i", g, N.reshape(-1, 3)[t].mean(1)) < 0)[:, None], t[:, ::-1], t)
    te = A.u(0.0, 0.75)
    c = masques(len(v), te)
    c[:, 0] = np.repeat(0.72 + 0.28 * np.abs(np.sin(math.pi * 4.4 * s ** 0.72)), n)
    r = [nettoie(Maille(v, N.reshape(-1, 3), uv, c, t, np.full(len(t), mat), np.zeros(len(t), int)))]
    # l'ouverture : une lèvre claire autour d'un creux noir
    b = np.linspace(0, 2 * math.pi, 9)[:-1]
    E = np.column_stack([0.120 * np.cos(b) * (1 + 0.25 * np.sin(b)), 0.205 * np.sin(b), 0 * b]) * h
    o, dx, dy = np.array([0.285 * h, 0.03 * h, 0.235 * h]), unit([0.10, 1.0, 0.0]), unit([-0.20, 0.0, 1.0])
    nn = np.cross(dx, dy)
    nn = nn if nn[0] > 0 else -nn
    for f, d, ao, tt in ((1.0, 0.030, 1.0, 1.0), (0.74, 0.034, 0.05, 0.0)):
        q = o + f * (E[:, :1] * dx + E[:, 1:2] * dy) + d * h * nn
        w = np.vstack([o + (d - (0.0 if f == 1.0 else 0.006)) * h * nn, q])
        tr = np.array([[0, i + 1, (i + 1) % 8 + 1] for i in range(8)])
        if np.dot(np.cross(w[1] - w[0], w[2] - w[0]), nn) < 0:
            tr = tr[:, ::-1]
        c = masques(9, tt)
        c[:, 0] = ao
        r.append(Maille(w, np.tile(nn, (9, 1)), pl.uv(z.nom, 0.02 + 0.010 * np.arange(9), np.full(9, 0.03)), c, tr, np.full(8, mat), np.zeros(8, int)))
    m = joint(r).ry(90).rx(A.u(-50, 50))
    return m.rz(A.u(0, 360)).deplace(z=-m.boite()[0][2] - 0.02 * h)


def lit_de_sel(A, L, P, z=0.0, bosse=0.020, dans=(), pas=0.018) -> Maille:
    """Du gros sel étalé jusqu'aux parois. `dans` : ce qui s'y enfonce, en segments (x0, y0, x1, y1, rayon) : le sel remonte autour.

    La texture se replie en miroir ; une ligne de la grille tombe sur chaque pli, sinon le triangle qui l'enjambe s'étire.
    """
    pl, zo, mat = A.zone("Terre:sel1")
    def axe(l, cote):
        n = math.ceil(l / cote)
        plis = np.arange(1, n) * cote
        g = np.concatenate([np.linspace(0, l, max(2, round(l / pas) + 1)), plis])
        g = np.array(sorted(x for x in g if x in plis or not len(plis) or np.abs(plis - x).min() > 0.35 * pas or x in (0.0, l)))
        return g, cote * np.abs((g / cote + 1) % 2 - 1)
    (gx, u), (gy, v) = axe(L, zo.l - 0.02), axe(P, zo.h - 0.02)
    X, Y = np.meshgrid(gx - L / 2, gy - P / 2, indexing="ij")
    ph = A.r.uniform(0, 6.28, 6)
    Z = bosse * (0.62 + 0.30 * np.sin(8 * X / L + ph[0]) * np.sin(6 * Y / P + ph[1]) + 0.18 * np.sin(31 * X + ph[2]) * np.sin(37 * Y + ph[3])) + 0.0016 * np.sin(83 * X + ph[4]) * np.sin(91 * Y + ph[5])
    paroi = np.minimum(L / 2 - np.abs(X), P / 2 - np.abs(Y))
    Z = Z + 0.0045 * np.exp(-paroi / 0.016)
    for x0, y0, x1, y1, R in dans:
        e = np.array([x1 - x0, y1 - y0])
        t = np.clip(((X - x0) * e[0] + (Y - y0) * e[1]) / (e @ e), 0, 1)
        d = np.hypot(X - x0 - t * e[0], Y - y0 - t * e[1])
        Z = Z - 0.010 * np.exp(-(d / (0.75 * R)) ** 2) + 0.0075 * np.exp(-((d - 1.10 * R) / (0.38 * R)) ** 2)
    Q = np.dstack([X, Y, z + Z])
    N = unit(np.cross(np.gradient(Q, axis=0), np.gradient(Q, axis=1)))
    uv = pl.uv(zo.nom, 0.01 + u[:, None] * np.ones(len(v)), 0.01 + np.ones(len(u))[:, None] * v)
    t = grille(len(gx), len(gy))
    c = masques(X.size, A.u(0.6, 0.9))
    return nettoie(Maille(Q.reshape(-1, 3), N.reshape(-1, 3), np.asarray(uv).reshape(-1, 2), c, t, np.full(len(t), mat), np.zeros(len(t), int)))


def cristaux(A, O, taille=(0.0022, 0.0050)) -> Maille:
    """Un cristal de gros sel à chaque point : trois faces de cube, le dessous ne se voit pas."""
    O = np.asarray(O, float).reshape(-1, 3)
    n = len(O)
    if not n:
        return Maille.vide()
    pl, zo, mat = A.zone("Terre:sel1")
    e, b, f = A.r.uniform(*taille, n), A.r.uniform(0, 2.1, n), A.r.uniform(0.55, 1.0, n)
    h = e * f
    a = b[:, None] + np.array([0, 2.094, 4.189])
    coin = np.stack([0.62 * e[:, None] * np.cos(a), 0.62 * e[:, None] * np.sin(a), 0.45 * h[:, None] * np.ones(3)], -1)
    pied = np.stack([0.62 * e[:, None] * np.cos(a + 1.047), 0.62 * e[:, None] * np.sin(a + 1.047), -0.25 * h[:, None] * np.ones(3)], -1)
    haut = np.stack([0 * h, 0 * h, h], -1)
    v = np.stack([np.stack([haut, coin[:, i], pied[:, i], coin[:, (i + 1) % 3]], 1) for i in range(3)], 1)           # (n, 3 faces, 4 coins, 3)
    m = unit(np.cross(v[:, :, 1] - v[:, :, 0], v[:, :, 2] - v[:, :, 0]))
    m = m * np.sign(m[..., 2:])
    u0 = np.stack([A.r.uniform(0.02, 0.25, n), A.r.uniform(0.02, 0.22, n)], -1)[:, None, None] + 0.006 * np.array([(0, 0), (1, 0), (1, 1), (0, 1)])
    u0 = np.broadcast_to(u0, (n, 3, 4, 2)).reshape(-1, 2)
    t = (np.arange(3 * n) * 4)[:, None, None] + np.array([(0, 1, 2), (0, 2, 3)])
    return nettoie(Maille((v + O[:, None, None]).reshape(-1, 3), np.repeat(m.reshape(-1, 3), 4, 0), pl.uv(zo.nom, u0[:, 0], u0[:, 1]), masques(12 * n, 1.0), t.reshape(-1, 3), np.full(6 * n, mat), np.repeat(np.arange(n), 6)), 1e-12)


def grains(A, n, R, z=0.0, taille=(0.0022, 0.0050), ovale=1.0) -> Maille:
    """Des cristaux éparpillés, de plus en plus rares vers le bord."""
    d, a = R * np.minimum(np.abs(A.r.normal(0, 0.50, n)), 1.30), A.r.uniform(0, 6.28, n)
    return cristaux(A, np.column_stack([d * np.cos(a), ovale * d * np.sin(a), np.full(n, z)]), taille)


def eparpille(A, R, h=0.010, n=110, k=60) -> Maille:
    """Du gros sel tombé : un petit tas mince au contour déchiqueté, et des cristaux tout autour."""
    a = np.linspace(0, 2 * math.pi, k + 1)
    ph = A.r.uniform(0, 6.28, 4)
    c = 0.60 * (1 + 0.24 * np.sin(2 * a + ph[0]) + 0.17 * np.sin(5 * a + ph[1]) + 0.11 * np.sin(11 * a + ph[2]) + 0.10 * np.sin(23 * a + ph[3]) + A.r.normal(0, 0.045, k + 1))
    c[-1] = c[0]
    q = np.array([0.02, 0.34, 0.64, 1.0])
    P = np.array([np.column_stack([s * R * c * np.cos(a), 0.72 * s * R * c * np.sin(a), (h * (1 - s ** 1.3) + 0.0018 * np.sin(17 * s + 7 * a + ph[3]) * (s < 0.95) - 0.0020 * (s == 1.0)) * np.ones(k + 1)]) for s in q])
    N = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
    N = np.where(N[..., 2:] < 0, -N, N)
    N[:, 0] = N[:, -1] = unit(N[:, 0] + N[:, -1])
    pl, zo, mat = A.zone("Terre:sel1")
    e = 0.86 * min(zo.l, zo.h) / (2.9 * R)
    uv = pl.uv(zo.nom, 0.5 * zo.l + P[..., 0] * e, 0.5 * zo.h + P[..., 1] * e).reshape(-1, 2)
    v, t = P.reshape(-1, 3), grille(len(q), k + 1)
    g = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    t = np.where((g[:, 2] < 0)[:, None], t[:, ::-1], t)
    m = nettoie(Maille(v, N.reshape(-1, 3), uv, masques(len(v), 0.75), t, np.full(len(t), mat), np.zeros(len(t), int)))
    return joint([m, grains(A, n, 1.15 * R, ovale=0.78)])


def caissette(A, L, P, h=0.075, sorte="brut") -> Maille:
    """Bac de bois à rebord, coins cloués."""
    q = [A.panneau(L, P, 0.014, sorte, 0.12, 0.002, 0.0, pas=0.5)]
    for a, b in (((-L / 2 - 0.0074, -P / 2), (L / 2 + 0.0074, -P / 2)), ((-L / 2 - 0.0074, P / 2), (L / 2 + 0.0074, P / 2)), ((-L / 2, -P / 2), (-L / 2, P / 2)), ((L / 2, -P / 2), (L / 2, P / 2))):
        q.append(A.poutre((*a, h / 2), (*b, h / 2), h, 0.015, sorte, 0.003, haut=(b[1] - a[1], -(b[0] - a[0]), 0), pas=0.4))
    for x in (-1, 1):
        for y in (-1, 1):
            q += [A.clou((x * (L / 2 - 0.012), y * (P / 2 + 0.0080), h * f), (0, y, 0), 0.0050, "f", segments=6) for f in (0.28, 0.72)]
    return joint(q)
