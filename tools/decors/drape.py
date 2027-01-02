"""Étoffe qui tombe : un petit solveur à positions (XPBD) pour les vélums, les filets, les bâches et les sacs.

Une toile est une grille de points reliés par des fils. À chaque pas, la pesanteur tire, les fils se corrigent, puis
les volumes repoussent. Tout est calculé dans le même ordre à chaque fois : même graine, même pli.
"""
from __future__ import annotations

import numpy as np
from numba import njit

PLAN, BOITE, CAPSULE, TONNEAU = 0, 1, 2, 3


def plan(z=0.0):
    return [PLAN, 0, 0, z, 0, 0, 0, 0]


def boite(centre, demi, arrondi=0.01):
    return [BOITE, *centre, *demi, arrondi]


def capsule(a, b, r):
    return [CAPSULE, *a, *b, r]


def tonneau(pied, haut, rayon, ventre, creux):
    """Tonneau debout : `rayon` aux bouts, `ventre` au milieu ; le dessus est creusé de `creux` derrière une douve de 24 mm."""
    return [TONNEAU, *pied, haut, rayon, ventre, creux]


@njit(cache=True)
def _liens(nl, nc, ferme):
    r = []
    for i in range(nl):
        for j in range(nc):
            k = i * nc + j
            for di, dj, s in ((0, 1, 0), (1, 0, 0), (1, 1, 1), (1, -1, 1), (0, 2, 2), (2, 0, 2)):
                a, b = i + di, j + dj
                if ferme:
                    b %= nc
                if 0 <= a < nl and 0 <= b < nc:
                    r.append((k, a * nc + b, s))
    return r


@njit(cache=True)
def _repousse(p, q, col, epais, frott):
    """Sort un point des volumes et freine son glissement."""
    for c in col:
        if c[0] == PLAN:
            if p[2] < c[3] + epais:
                p[2] = c[3] + epais
                p[0] += frott * (q[0] - p[0])
                p[1] += frott * (q[1] - p[1])
        elif c[0] == BOITE:
            d0, d1, d2 = p[0] - c[1], p[1] - c[2], p[2] - c[3]
            r = c[7]
            h0, h1, h2 = c[4] - r, c[5] - r, c[6] - r
            n0, n1, n2 = min(max(d0, -h0), h0), min(max(d1, -h1), h1), min(max(d2, -h2), h2)
            e0, e1, e2 = d0 - n0, d1 - n1, d2 - n2
            l = (e0 * e0 + e1 * e1 + e2 * e2) ** 0.5
            R = r + epais
            if l < 1e-9:                               # au cœur du volume : on sort par la face la plus proche
                a0, a1, a2 = h0 - abs(d0), h1 - abs(d1), h2 - abs(d2)
                if a2 <= a0 and a2 <= a1:
                    p[2] = c[3] + (1.0 if d2 >= 0 else -1.0) * (h2 + R)
                elif a0 <= a1:
                    p[0] = c[1] + (1.0 if d0 >= 0 else -1.0) * (h0 + R)
                else:
                    p[1] = c[2] + (1.0 if d1 >= 0 else -1.0) * (h1 + R)
            elif l < R:
                f = R / l
                p[0], p[1], p[2] = c[1] + n0 + e0 * f, c[2] + n1 + e1 * f, c[3] + n2 + e2 * f
            else:
                continue
            for k in range(3):
                p[k] += frott * (q[k] - p[k])
            # le frottement ne doit pas faire rentrer le point
            d0, d1, d2 = p[0] - c[1], p[1] - c[2], p[2] - c[3]
            n0, n1, n2 = min(max(d0, -h0), h0), min(max(d1, -h1), h1), min(max(d2, -h2), h2)
            e0, e1, e2 = d0 - n0, d1 - n1, d2 - n2
            l = (e0 * e0 + e1 * e1 + e2 * e2) ** 0.5
            if 1e-9 < l < R:
                f = R / l
                p[0], p[1], p[2] = c[1] + n0 + e0 * f, c[2] + n1 + e1 * f, c[3] + n2 + e2 * f
        elif c[0] == TONNEAU:
            d0, d1, z, H = p[0] - c[1], p[1] - c[2], p[2] - c[3], c[4]
            l = max((d0 * d0 + d1 * d1) ** 0.5, 1e-9)
            u = min(max(2 * z / H - 1, -1.0), 1.0)
            dehors, dedans = c[5] + (c[6] - c[5]) * (1 - u * u) + epais, c[5] - 0.024 - epais
            fond = H - c[7] + epais
            if z >= H + epais or l >= dehors or (l <= dedans and z >= fond):
                continue
            par_cote, par_haut = dehors - l, (fond if l <= dedans else H + epais) - z
            par_bouche = l - dedans if l > dedans and z > fond else 1e9
            if par_haut <= par_cote and par_haut <= par_bouche:
                p[2] += par_haut
                p[0] += frott * (q[0] - p[0])
                p[1] += frott * (q[1] - p[1])
            else:
                f = (dehors if par_cote <= par_bouche else dedans) / l
                p[0], p[1] = c[1] + d0 * f, c[2] + d1 * f
                p[2] += frott * (q[2] - p[2])
        else:
            a0, a1, a2, b0, b1, b2 = c[1], c[2], c[3], c[4] - c[1], c[5] - c[2], c[6] - c[3]
            t = ((p[0] - a0) * b0 + (p[1] - a1) * b1 + (p[2] - a2) * b2) / max(b0 * b0 + b1 * b1 + b2 * b2, 1e-12)
            t = min(max(t, 0.0), 1.0)
            e0, e1, e2 = p[0] - a0 - t * b0, p[1] - a1 - t * b1, p[2] - a2 - t * b2
            l = (e0 * e0 + e1 * e1 + e2 * e2) ** 0.5
            R = c[7] + epais
            if l < R:
                f = R / max(l, 1e-9)
                for k, (o, b, e) in enumerate(((a0, b0, e0), (a1, b1, e1), (a2, b2, e2))):
                    p[k] = o + t * b + e * f


@njit(cache=True)
def _boucle(P, w, A, B, L, S, col, pas, dt, g, vent, amorti, epais, frott, soupl, gonfle, nl, nc, ferme):
    V = np.zeros_like(P)
    n = len(P)
    for it in range(pas):
        Q = P.copy()
        for k in range(n):
            if w[k] > 0:
                for d in range(3):
                    V[k, d] = (V[k, d] + dt * (vent[d] + (g if d == 2 else 0.0))) * amorti
                    P[k, d] += dt * V[k, d]
        if gonfle != 0.0:                             # le contenu pousse la toile vers dehors
            for i in range(nl - 1):
                for j in range(nc if ferme else nc - 1):
                    a, b, c, e = i * nc + j, i * nc + (j + 1) % nc, (i + 1) * nc + j, (i + 1) * nc + (j + 1) % nc
                    x, y = P[e] - P[a], P[c] - P[b]
                    m = np.array([x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]) * gonfle * dt * dt
                    for q in (a, b, c, e):
                        if w[q] > 0:
                            P[q] += m
        for _ in range(3):
            for m in range(len(A)):
                a, b = A[m], B[m]
                wa, wb = w[a], w[b]
                if wa + wb == 0:
                    continue
                x0, x1, x2 = P[b, 0] - P[a, 0], P[b, 1] - P[a, 1], P[b, 2] - P[a, 2]
                l = (x0 * x0 + x1 * x1 + x2 * x2) ** 0.5
                if S[m] == 2 and l > L[m] or S[m] == 3 and l < L[m]:      # un fil de courbure ne résiste qu'au pli, un fil lâche qu'à la traction
                    continue
                f = (l - L[m]) / max(l, 1e-9) / (wa + wb + soupl[S[m] % 3])
                P[a, 0] += wa * f * x0; P[a, 1] += wa * f * x1; P[a, 2] += wa * f * x2
                P[b, 0] -= wb * f * x0; P[b, 1] -= wb * f * x1; P[b, 2] -= wb * f * x2
        for k in range(n):
            if w[k] > 0:
                _repousse(P[k], Q[k], col, epais, frott)
        for k in range(n):
            for d in range(3):
                V[k, d] = (P[k, d] - Q[k, d]) / dt
    return P


def tombe(P, tenus=None, longueurs=None, volumes=(), pas=500, dt=0.008, vent=(0, 0, 0), amorti=0.985, epais=0.006, frott=0.35,
          soupl=(0.0, 0.6, 3.0), g=-9.81, ampleur=1.0, gonfle=0.0, ferme=False):
    """Laisse tomber la grille `P` (nl, nc, 3). `tenus` : points fixes ; `ampleur` : étoffe en trop (1.05 = 5 % de mou)."""
    P = np.asarray(P, float).copy()
    nl, nc = P.shape[:2]
    X = P.reshape(-1, 3).copy()
    l = np.array(_liens(nl, nc, ferme))
    A, B, S = l[:, 0], l[:, 1], l[:, 2]
    if longueurs is None:
        R = X
    else:                                              # positions de la toile à plat
        R = np.asarray(longueurs, float).reshape(-1, 3)
    d = R[B] - R[A]
    L = np.linalg.norm(d, axis=1) * ampleur
    w = np.ones(len(X))
    if tenus is not None:
        w[np.asarray(tenus).reshape(-1)] = 0.0
    col = np.array(list(volumes) or [plan(-1e6)], float)
    r = _boucle(X, w, A, B, L, S, col, pas, dt, g, np.asarray(vent, float), amorti, epais, frott, np.asarray(soupl, float), gonfle, nl, nc, ferme)
    if not np.isfinite(r).all():
        raise ArithmeticError("l'étoffe a divergé")
    return r.reshape(nl, nc, 3)


def maille(P, aretes, longueurs, tenus=None, volumes=(), pas=600, dt=0.008, vent=(0, 0, 0), amorti=0.985, epais=0.003, frott=0.5, g=-9.81, raideur=0.0, cordes=None, tenue=0.25, lache=False, masses=None):
    """Laisse tomber un réseau de fils quelconque, comme un filet de pêche : `P` (n, 3), `aretes` (k, 2).

    `cordes` : (paires, longueurs) de points d'un même cordage un peu écartés ; ils refusent de se rapprocher, donc la corde
    se courbe au lieu de se casser. Plus `tenue` est petit, plus la corde est raide. `lache` : ces fils (tous, ou un booléen par côté) peuvent se
    détendre, là où le filet est froncé. `masses` : ce que pèse chaque point, 1 pour un noeud ; un flotteur tend les mailles au-dessus de lui.
    """
    a = np.asarray(aretes, np.int64)
    w = np.ones(len(P)) if masses is None else 1.0 / np.asarray(masses, float)
    if tenus is not None:
        w[np.asarray(tenus).reshape(-1)] = 0.0
    L = np.broadcast_to(np.asarray(longueurs, float), len(a)).copy()
    S = np.where(np.broadcast_to(lache, len(a)), 3, 0)
    if cordes is not None:
        a, L, S = np.vstack([a, cordes[0]]), np.r_[L, np.broadcast_to(cordes[1], len(cordes[0]))], np.r_[S, np.full(len(cordes[0]), 2)]
    col = np.array(list(volumes) or [plan(-1e6)], float)
    r = _boucle(np.asarray(P, float).copy(), w, a[:, 0], a[:, 1], L, S, col, pas, dt, g, np.asarray(vent, float), amorti, epais, frott,
                np.array([raideur, 0.0, tenue]), 0.0, 1, len(P), False)
    if not np.isfinite(r).all():
        raise ArithmeticError("le filet a divergé")
    return r


def ecart(p, volumes):
    """Distance de chaque point au volume le plus proche (négative dedans), pour savoir ce qui pend dans le vide."""
    r = np.full(len(p), 1e9)
    for c in volumes:
        if c[0] == PLAN:
            d = p[:, 2] - c[3]
        elif c[0] == BOITE:
            q = np.abs(p - c[1:4]) - np.array(c[4:7])
            d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
        elif c[0] == TONNEAU:
            z = p[:, 2] - c[3]
            R = c[5] + (c[6] - c[5]) * (1 - np.clip(2 * z / c[4] - 1, -1, 1) ** 2)
            a, b = np.hypot(p[:, 0] - c[1], p[:, 1] - c[2]) - R, z - c[4]
            d = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0)
        else:
            a, b = np.array(c[1:4]), np.array(c[4:7]) - c[1:4]
            t = np.clip((p - a) @ b / (b @ b), 0, 1)
            d = np.linalg.norm(p - a - t[:, None] * b, axis=1) - c[7]
        r = np.minimum(r, d)
    return r


# ------------------------------------------------------------------------------------------------ sacs pleins

@njit(cache=True)
def _remplit(P, A, B, L, S, soupl, T, col, pas, dt, amorti, epais, frott, V0, c, zs0, g, collet, rc, nc, iters, maille, debout):
    V = np.zeros_like(P)
    n = len(P)
    zs = zs0
    for it in range(pas):
        Q = P.copy()
        F = np.zeros_like(P)
        vol = 0.0
        aire = 0.0
        for t in T:                                       # le grain pousse d'autant plus fort qu'il y a de grain au-dessus
            a, b, d = t
            x0, x1, x2 = P[b, 0] - P[a, 0], P[b, 1] - P[a, 1], P[b, 2] - P[a, 2]
            y0, y1, y2 = P[d, 0] - P[a, 0], P[d, 1] - P[a, 1], P[d, 2] - P[a, 2]
            m0, m1, m2 = 0.5 * (x1 * y2 - x2 * y1), 0.5 * (x2 * y0 - x0 * y2), 0.5 * (x0 * y1 - x1 * y0)
            h = zs - (P[a, 2] + P[b, 2] + P[d, 2]) / 3
            if h > 0:
                vol -= h * m2
                aire += abs(m2) * 0.5
                f = c * h / 3
                for q in (a, b, d):
                    F[q, 0] += f * m0; F[q, 1] += f * m1; F[q, 2] += f * m2
        zs += 0.15 * min(max((V0 - vol) / max(aire, 0.01), -0.02), 0.02)
        for k in range(n):
            for d in range(3):
                V[k, d] = (V[k, d] + dt * (F[k, d] / maille + (g if d == 2 else 0.0))) * amorti
            l = (V[k, 0] ** 2 + V[k, 1] ** 2 + V[k, 2] ** 2) ** 0.5
            f = min(1.0, 1.6 / max(l, 1e-9))
            for d in range(3):
                V[k, d] *= f
                P[k, d] += dt * V[k, d]
        for _ in range(iters):
            for m in range(len(A)):
                a, b = A[m], B[m]
                x0, x1, x2 = P[b, 0] - P[a, 0], P[b, 1] - P[a, 1], P[b, 2] - P[a, 2]
                l = (x0 * x0 + x1 * x1 + x2 * x2) ** 0.5
                if S[m] == 2 and l > L[m]:
                    continue
                f = (l - L[m]) / max(l, 1e-9) / (2.0 + soupl[S[m]])
                P[a, 0] += f * x0; P[a, 1] += f * x1; P[a, 2] += f * x2
                P[b, 0] -= f * x0; P[b, 1] -= f * x1; P[b, 2] -= f * x2
            for r in range(len(collet)):                  # la ficelle : l'anneau du col ne dépasse pas son rayon
                i = collet[r]
                m0 = m1 = m2 = 0.0
                for j in range(nc):
                    m0 += P[i * nc + j, 0] / nc; m1 += P[i * nc + j, 1] / nc; m2 += P[i * nc + j, 2] / nc
                for j in range(nc):
                    k = i * nc + j
                    e0, e1, e2 = P[k, 0] - m0, P[k, 1] - m1, P[k, 2] - m2
                    l = (e0 * e0 + e1 * e1 + e2 * e2) ** 0.5
                    if l > rc[r]:
                        f = rc[r] / l
                        P[k, 0], P[k, 1], P[k, 2] = m0 + e0 * f, m1 + e1 * f, m2 + e2 * f
        if debout:                                        # le grain se tasse et tient l'axe : un sac posé ne se couche pas
            for i in range(n // nc):
                m0 = m1 = 0.0
                for j in range(nc):
                    m0 += P[i * nc + j, 0] / nc; m1 += P[i * nc + j, 1] / nc
                for j in range(nc):
                    P[i * nc + j, 0] -= 0.5 * m0; P[i * nc + j, 1] -= 0.5 * m1
            for r in range(len(collet)):                  # le col lié repose sur le grain, il ne s'y enfonce pas
                for i in range(max(collet[r] - 3, 0), n // nc):
                    for j in range(nc):
                        if P[i * nc + j, 2] < zs + 0.012:
                            P[i * nc + j, 2] = zs + 0.012
        for k in range(n):
            _repousse(P[k], Q[k], col, epais, frott)
        for k in range(n):
            for d in range(3):
                V[k, d] = (P[k, d] - Q[k, d]) / dt
    return P, zs


def sac(largeur=0.46, hauteur=0.66, volume=0.034, nc=66, nl=32, couche=False, lie=True, rayon_col=0.032, volumes=(), pas=420, z0=0.0, graine=0, plis=11, jupe=0.10):
    """Un vrai sac : deux panneaux de toile cousus sur trois côtés, remplis de `volume` mètres cubes de grain, posés.

    Les coins du bas, cousus à plat, sortent tout seuls en oreilles ; la toile qui ne tient pas de grain se plisse d'elle-même.
    `hauteur` : du fond au lien (ou à l'ouverture si `lie` est faux) ; `couche` : posé sur le flanc, le col vers −Y ;
    `jupe` : longueur de toile froncée au-dessus du lien. Rend la grille (lignes, nc, 3), du fond à l'ouverture, la hauteur
    du grain et l'indice de la ligne du lien.
    """
    r = np.random.default_rng(graine)
    W, H = largeur, hauteur
    a = np.arange(nc) * 2 * np.pi / nc
    s = np.linspace(0, 1, nl)
    G = np.zeros((nl, nc, 3))
    ph = r.uniform(0, 6.28, 3)
    for i, x in enumerate(s):
        o = min(1.0, (x * H / (0.42 * W)) ** 0.6)                  # du trait de couture à la section ronde
        rx, ry = W / 2 * (1 - 0.36 * o), W / np.pi * o + 0.004
        if lie:
            k = min(1.0, (1 - x) * H / 0.15)
            f = rayon_col / (W / np.pi) + (1 - rayon_col / (W / np.pi)) * k * k * (3 - 2 * k)
            rx, ry = rx * f, ry * f
            m = 0.5 * (rx + ry)                                    # la toile en trop se range en plis réguliers sous la ficelle
            A_ = min(np.sqrt(max(0.0, (2 * W) ** 2 - (2 * np.pi * m) ** 2)) / (4 * plis), 0.55 * m) * (k < 1)
            pl = A_ * np.cos(plis * a + ph[0] + 0.35 * np.sin(2 * a + ph[1])) * (1 + 0.25 * np.sin(3 * a + ph[2]))
            rx, ry = rx + pl, ry + pl
        G[i] = np.column_stack([rx * np.cos(a), ry * np.sin(a), np.full(nc, x * H)])
    if couche:
        G = np.stack([G[..., 0], 0.5 * H - G[..., 2], G[..., 1] * 0.7 + 0.5 * W / np.pi + 0.03], -1)      # l'ouverture regarde −Y
    G[..., 2] += z0 + 0.012
    G += r.normal(0, 0.0010, G.shape)
    liens = np.array(_liens(nl, nc, True))
    A, B, S = liens[:, 0], liens[:, 1], liens[:, 2]
    dc, dl = 2 * W / nc, H / (nl - 1)
    ia, ja, ib, jb = A // nc, A % nc, B // nc, B % nc
    dj = np.minimum((jb - ja) % nc, (ja - jb) % nc)
    L = np.hypot(dj * dc, (ib - ia) * dl)
    fond = np.array([(j, nc - j) for j in range(1, nc // 2)])      # la couture du fond
    A, B, S, L = np.concatenate([A, fond[:, 0], fond[:, 0]]), np.concatenate([B, fond[:, 1], fond[:, 1]]), np.concatenate([S, np.zeros(2 * len(fond), int)]), np.concatenate([L, np.zeros(2 * len(fond))])
    i, j = np.meshgrid(np.arange(nl - 1), np.arange(nc), indexing="ij")
    q = np.stack([i * nc + j, i * nc + (j + 1) % nc, (i + 1) * nc + (j + 1) % nc, (i + 1) * nc + j], -1).reshape(-1, 4)
    T = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    P0 = G.reshape(-1, 3)
    v = lambda P: float(np.einsum("ij,ij->", P[T[:, 0]], np.cross(P[T[:, 1]], P[T[:, 2]]))) / 6
    if v(P0 - P0.mean(0)) < 0:
        T = T[:, ::-1].copy()
    collet = np.array([nl - 1] if lie else [], np.int64)
    rc = np.full(len(collet), rayon_col * 1.25)
    c = np.array(list(volumes) + [plan(z0 if not volumes else 0.0)], float)
    P, zs = _remplit(P0.copy(), A, B, L, S, np.array([0.0, 0.6, 0.9]), T, c, pas, 0.006, 0.93, 0.004, 0.75, volume, 420.0, z0 + 0.3 * H, -9.81, collet, rc, nc, 18, dc * dl, not couche)
    if not np.isfinite(P).all():
        raise ArithmeticError("le sac a divergé")
    P = P.reshape(nl, nc, 3)
    if lie and jupe:                                                # la toile froncée au-dessus du lien s'ouvre et retombe
        c0, c1 = P[-1].mean(0), P[-3].mean(0)
        axe = np.array([0.10 * np.sin(ph[0]), 0.10 * np.cos(ph[0]), 1.0]) if not couche else np.array([0.12 * np.sin(ph[0]), -1.0, 0.10])
        axe /= np.linalg.norm(axe)
        e = P[-1] - c0
        e -= (e @ axe)[:, None] * axe
        ray = np.linalg.norm(e, axis=1)
        e = e / np.maximum(ray, 1e-9)[:, None]
        dv = np.fft.irfft(np.fft.rfft(ray - ray.mean()) * (np.arange(nc // 2 + 1) < 16), nc)
        dv = dv / max(np.abs(dv).max(), 1e-9)
        rangs = []
        for t in np.linspace(0, 1, 8)[1:]:
            R = rayon_col * (1.02 + 1.55 * t ** 0.8) * (1 + 0.42 * t ** 0.6 * dv) * (1 + 0.10 * np.sin(2 * a + ph[1]) * t)
            q = c0 + jupe * (t - 0.22 * t * t) * axe + R[:, None] * e
            q[:, 2] -= 0.30 * jupe * t ** 2.2 * (1 + 0.6 * np.sin(a + ph[2])) + 0.010 * t * dv
            q[:, 2] = np.maximum(q[:, 2], z0 + 0.004)
            rangs.append(q)
        P = np.concatenate([P, np.array(rangs)])
    return P, zs, nl - 1
