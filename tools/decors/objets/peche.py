"""La marée du jour : poissons, coquilles et bacs de sel. Ce que l'on pose sur un comptoir du quai."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, objet
from ..chute import Sol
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


def coquille(A, R=0.040, dedans=False, fine=False) -> Maille:
    """Valve de pétoncle posée le dos au ciel. `dedans` : retournée, on voit sa nacre. `fine` : les dix-neuf côtes sont en vraie
    forme, à leur place dans la peinture, et le bord est crénelé ; sinon elles ne sont que dans la matière."""
    n = 19 * 4 + 1 if fine else 23
    a = np.linspace(-math.pi + 0.55, math.pi - 0.55, n)
    q = np.array([0.0, 0.10, 0.22, 0.36, 0.50, 0.64, 0.77, 0.88, 0.96, 1.0] if fine else [0.0, 0.16, 0.36, 0.60, 0.82, 1.0])
    U = np.array([0.0, -0.95 * R])
    bord = R * (1 + 0.010 * np.cos(math.pi * np.arange(n)))[:, None] * np.column_stack([1.05 * np.sin(a), np.cos(a)])
    def haut(s):
        return np.where(s > 0.34, 1 - ((np.maximum(s, 0.34) - 0.34) / 0.66) ** 1.7, 1 - 0.62 * ((0.34 - np.minimum(s, 0.34)) / 0.34) ** 1.8)
    P = np.array([np.column_stack([U + s * (bord - U), np.full(n, 0.30 * R * haut(s))]) for s in q])
    if fine:
        cote = np.cos(2 * math.pi * 19 * (0.02 + 0.96 * np.linspace(0, 1, n)))
        pas = 0.010 * np.sin(2 * math.pi * (3.2 * q ** 1.4 + A.u())) * q                                  # les arrêts d'hiver font de légères marches
        P[..., 2] += R * (0.026 * cote * np.clip(q / 0.3, 0, 1)[:, None] + pas[:, None])
        P[..., :2] += (bord - U)[None] * (0.022 * cote * q[:, None] ** 3)[..., None]                       # le bord crénelé
        P[-1, :, 2] = np.maximum(P[-1, :, 2], 0.0) * 0.5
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
    if dedans and fine:                                                                               # le chant de la valve, pour qu'elle soit pleine
        g = np.concatenate([P[-1], P[-1] - 0.030 * R * N[-1]])
        k = np.arange(n - 1)
        d = unit(np.column_stack([np.sin(a), np.cos(a), np.zeros(n)]))
        r.append(Maille(g, np.concatenate([d, d]), pl.uv(z.nom, np.tile((0.02 + 0.96 * np.linspace(0, 1, n)) * z.l, 2), np.full(2 * n, 0.97 * z.h)), masques(2 * n, te), np.concatenate([np.column_stack([k, k + n, k + 1]), np.column_stack([k + 1, k + n, k + n + 1])]), np.full(2 * n - 2, mat), np.zeros(2 * n - 2, int)))
    if dedans:                                                                                        # la peau du dedans, lisse et claire, puis on retourne le tout
        r.append(nettoie(Maille(v - 0.030 * R * N.reshape(-1, 3), -N.reshape(-1, 3), pl.uv(z.nom, np.tile(np.linspace(0.02, 0.20, n), len(q)), np.repeat(0.004 + 0.030 * q, n)), masques(len(v), 1.0), t[:, ::-1], np.full(len(t), mat), np.zeros(len(t), int))))
        return joint(r).ry(180).deplace(z=0.31 * R)
    return joint(r)


def bulot(A, h=0.062, fine=False) -> Maille:
    """Bulot couché. Une même ouverture ovale grandit en tournant autour de l'axe : c'est ainsi que l'animal bâtit sa coquille, et
    c'est ce qui donne les tours, la suture, les plis en travers et le canal du siphon."""
    tours, pas, k = (5.4, 30, 25) if fine else (4.2, 13, 13)
    W = A.u(1.60, 1.70)                                                                               # chaque tour est 1,6 fois plus grand que le précédent
    n = int(tours * pas) + 1
    o = np.linspace(-2 * math.pi * tours, 0.0, n)                                                     # 0 : l'ouverture, aujourd'hui ; en arrière, la jeunesse
    e = W ** (o / (2 * math.pi))
    p = np.linspace(0, 2 * math.pi, k)                                                                # le tour de l'ouverture : 0 dehors, pi/2 vers la pointe, pi contre l'axe
    c, q = np.cos(p), np.sin(p)
    epaule = 1 + 0.10 * np.exp(-((p - 0.95) / 0.42) ** 2)
    R = 0.168 * c * epaule
    Z = 0.262 * np.where(q > 0, q, 1.06 * q) * (1 - 0.10 * np.maximum(c, 0))
    plis = np.maximum(0, np.cos(11 * o + A.u(0, 6)))[:, None] * np.exp(-((p - 0.85) / 0.62) ** 2)[None] * np.clip(-o / 2.2, 0, 1)[:, None]
    levre = np.exp(-((o + 0.02) / 0.16) ** 2)                                                         # le dernier bord s'évase et s'épaissit
    r = (0.128 + R[None] * (1 + 0.10 * levre[:, None])) * e[:, None]
    z = (-0.700 + Z[None] * (1 + 0.05 * levre[:, None]) - 0.034 * (levre[:, None] * np.exp(-((p - 1.5 * math.pi) / 0.55) ** 2)[None])) * e[:, None]
    P = np.stack([r * np.cos(o)[:, None], r * np.sin(o)[:, None], z], -1) * h
    bosse = A.r.normal(0, 0.004, (n, 1)) * e[:, None] * np.clip(-o / 1.0, 0.3, 1)[:, None]
    cote = 0.0045 * np.cos(2 * math.pi * 8 * p / math.pi)[None] * e[:, None] if fine else 0.0
    D = unit(np.stack([c[None] * np.cos(o)[:, None], c[None] * np.sin(o)[:, None], np.broadcast_to(q[None], r.shape)], -1))
    P = P + D * ((bosse + cote + 0.026 * plis * e[:, None]) * h)[..., None]
    N = unit(np.cross(np.gradient(np.concatenate([P[:, -2:-1], P, P[:, 1:2]], 1), axis=1)[:, 1:-1], np.gradient(P, axis=0)))
    N = np.where((N * D).sum(-1, keepdims=True) < 0, -N, N)
    pl, zo, mat = A.zone("Terre:coquille1")
    te = A.u(0.0, 0.75)
    f = np.abs(((0.18 + 0.62 * (o[-1] - o) / (2 * math.pi)) % 2.0) - 1.0)                             # la peinture se replie en miroir à chaque tour et demi
    uv = pl.uv(zo.nom, np.broadcast_to((0.02 + 0.96 * np.abs(1 - 2 * ((p / (2 * math.pi) + 0.25) % 1.0))) * zo.l, r.shape), np.broadcast_to((0.05 + 0.19 * f)[:, None] * zo.h, r.shape)).reshape(-1, 2)              # près du crochet : des cordons pâles, à peine cernés
    m = masques(n * k, te)
    creux = np.exp(-((np.minimum(np.abs(p - 1.62), 9) / 0.34) ** 2))[None] * np.clip(-o / 0.5, 0, 1)[:, None]                        # l'ombre et la vase restent dans la suture
    m[:, 0] = (1 - 0.55 * np.broadcast_to(creux, r.shape)).reshape(-1)
    t = grille(n, k)
    v = P.reshape(-1, 3)
    # ce que le tour suivant recouvre ne se voit jamais : on l'enlève
    suivant = o + 2 * math.pi
    i = np.clip(np.searchsorted(o, suivant), 0, n - 1)
    rr, zz = r - 0.128 * e[i][:, None], z + 0.700 * e[i][:, None]
    dedans = (((rr / (0.160 * e[i][:, None])) ** 2 + (zz / (0.250 * e[i][:, None])) ** 2) < 0.90) & (suivant <= 0)[:, None]
    dedans |= (r < 0.030 * e[:, None]) & (o < -0.8)[:, None] & (np.cos(p) < 0)[None]
    t = t[~dedans.reshape(-1)[t].all(1)]
    f = [nettoie(Maille(v, N.reshape(-1, 3), uv, m, t, np.full(len(t), mat), np.zeros(len(t), int)))]
    # l'ouverture : une lèvre crème, puis le dedans qui s'enfonce dans l'ombre en suivant le tour
    B, nb = P[-1], k
    cb = B[:-1].mean(0)
    axe = unit(np.array([0.0, 1.0, 0.0]))
    L, A_ = [], []
    for s, rec, ao in ((1.0, 0.0, 1.0), (0.93, -0.06, 1.0), (0.84, 0.05, 0.85), (0.76, 0.45, 0.42), (0.66, 1.05, 0.10), (0.02, 1.35, 0.0)):
        co, si = math.cos(rec), math.sin(rec)                                                         # on recule en tournant, comme le tube lui-même
        L.append((cb + s * (B - cb)) @ np.array([[co, -si, 0], [si, co, 0], [0, 0, 1]]) * W ** (-rec / (2 * math.pi)))
        A_.append(np.full(nb, ao))
    L = np.array(L)
    f0 = np.arctan2(L[..., 1], L[..., 0])                                                             # le bord intérieur se pose sur le tour d'avant, en une couche lisse
    e0 = W ** ((np.where(f0 > 0.6, f0 - 2 * math.pi, f0) - 2 * math.pi * (f0 <= 0.6)) / (2 * math.pi))
    X0, Z0 = np.hypot(L[..., 0], L[..., 1]) / h - 0.128 * e0, L[..., 2] / h + 0.700 * e0
    g = np.sqrt((X0 / (0.186 * e0)) ** 2 + (Z0 / (0.270 * e0)) ** 2)
    g = np.where(g < 1.02, 1.02 / np.maximum(g, 0.2), 1.0)
    rl = (0.128 * e0 + X0 * g) * h
    L = np.stack([rl * np.cos(f0), rl * np.sin(f0), (-0.700 * e0 + Z0 * g) * h], -1)
    M = unit(np.cross(np.gradient(np.concatenate([L[:, -2:-1], L, L[:, 1:2]], 1), axis=1)[:, 1:-1], np.gradient(L, axis=0)))
    M = np.where((M * (axe * 0.6 + np.array([0, 0, 0.4, 1, 1, 1])[:, None, None] * unit(cb - L + 1e-9))).sum(-1, keepdims=True) < 0, -M, M)
    cm = masques(L.shape[0] * nb, 1.0)
    cm[:, 0] = np.concatenate(A_)
    uvl = pl.uv(zo.nom, np.tile(np.linspace(0.100, 0.110, nb), len(L)), np.repeat(0.004 + 0.006 * np.arange(len(L)), nb))
    tl = grille(len(L), nb)
    f.append(nettoie(Maille(L.reshape(-1, 3), M.reshape(-1, 3), uvl, cm, tl, np.full(len(tl), mat), np.zeros(len(tl), int))))
    m = joint(f).ry(90 + 14).rx(A.u(-60, 60) + (0 if A.u() < 0.6 else 150))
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


@objet("coquilles", "Coquilles échouées", "vivant", "Dire la mer au pied d'un mur : le ressac les monte, le vent et les balais les poussent là.",
       ("pétoncles et bulots roulés, blanchis au soleil", "une valve retournée montre sa nacre et garde un peu de sable", "les petites se calent sur les grandes"),
       ("valves côtelées au bord crénelé, en vraie forme, gardées", "disques peints, plats dès qu'on s'accroupit"), ("tas", "trois", "semis"), 36000, 0.0)
def coquilles(A, v):
    nb, ex, ey, dessus = {"tas": (8, 0.17, 0.055, 3), "trois": (3, 0.09, 0.045, 0), "semis": (7, 0.34, 0.090, 0)}[v]
    pris, r, sol = [], [], Sol(1.0)
    for k in range(nb):                                                                               # le premier lit, posé sur le sol
        R = A.u(0.030, 0.050) if k < nb // 2 + 1 else A.u(0.017, 0.030)
        for _ in range(300):
            x, y = A.u(-ex, ex), A.u(-ey, ey)
            if all(math.hypot(x - a, y - b) > 0.97 * (R + c) for a, b, c in pris):
                pris.append((x, y, R))
                if k % 4 == 3:
                    m = bulot(A, 1.5 * R, True)
                    m = m.deplace(x - m.v[:, 0].mean(), y - m.v[:, 1].mean(), -m.v[:, 2].min() - 0.0008)
                else:
                    m = coquille(A, R, True, True)
                    m = (m if k == 1 else m.ry(180)).rz(A.u(0, 360))
                    m = m.deplace(x, y, -m.v[:, 2].min() - 0.0004)
                r.append(sol.garde(m))
                break
    for _ in range(dessus):                                                                           # quelques-unes par-dessus, calées entre les autres
        a, b, c = pris[int(A.r.integers(len(pris)))]
        m = coquille(A, A.u(0.020, 0.034), True, True).ry(180).rz(A.u(0, 360))
        r.append(sol.pose(A, m, a + A.u(-0.6, 0.6) * c, b + A.u(-0.6, 0.6) * c, 40, 32.0))
    return Produit(joint(r), [])
