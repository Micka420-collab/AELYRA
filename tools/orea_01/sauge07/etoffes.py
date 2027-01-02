"""Oréa | Maison Sauge 07. Les étoffes et les lumières : lit, coussins, rideaux, tapis, tenture, lanternes, lustre et bougies.

Le tissu est d'abord simulé sur une maille large (`tombe`, ou `gonfle` pour ce qui est rembourré), puis relu plus finement :
c'est à cette seconde lecture que viennent l'ourlet, les piqûres, les broderies et les points. Mètres, Z en haut, avant vers -Y.
"""
from math import cos, pi, sin

import numpy as np

from formes import clou, corde, courbe, ensemble, planche, poutre, spirale, tour, tube
from toile import TAU, Toile, bruit, nuage, repere, tourne, unit, vec


# -- lire une grille à n'importe quel endroit --------------------------------------------
def _poids(x, n):
    """Poids de Catmull-Rom pour lire une suite de n points aux places x (0 à n - 1)."""
    x = np.clip(np.asarray(x, float), 0, n - 1)
    i = np.minimum(x.astype(int), n - 2)
    s = x - i
    W, k = np.zeros((len(x), n)), np.arange(len(x))
    for d, c in ((-1, -.5 * s ** 3 + s ** 2 - .5 * s), (0, 1.5 * s ** 3 - 2.5 * s ** 2 + 1), (1, -1.5 * s ** 3 + 2 * s ** 2 + .5 * s), (2, .5 * s ** 3 - .5 * s ** 2)):
        j = i + d
        bas, haut = j < 0, j > n - 1
        bon = ~(bas | haut)
        np.add.at(W, (k[bon], j[bon]), c[bon])
        np.add.at(W, (k[bas], np.zeros(bas.sum(), int)), 2 * c[bas]), np.add.at(W, (k[bas], np.ones(bas.sum(), int)), -c[bas])
        np.add.at(W, (k[haut], np.full(haut.sum(), n - 1)), 2 * c[haut]), np.add.at(W, (k[haut], np.full(haut.sum(), n - 2)), -c[haut])
    return W


def relit(G, v, u):
    """Nouvelle grille : rangs v et colonnes u, de 0 à 1."""
    a, b = _poids(np.asarray(v) * (G.shape[0] - 1), G.shape[0]), _poids(np.asarray(u) * (G.shape[1] - 1), G.shape[1])
    return np.einsum("ai,ijk,bj->abk", a, G, b, optimize=True)


def normales(G):
    """Normales d'une grille. Là où la maille se pince (coin coupé en rond), on prend celles des voisines."""
    du, dv = np.gradient(G, axis=1), np.gradient(G, axis=0)
    c = np.cross(du, dv)
    faible = np.linalg.norm(c, axis=-1) < .45 * np.linalg.norm(du, axis=-1) * np.linalg.norm(dv, axis=-1)
    if faible.any():
        K = np.where(faible[..., None], 0, c)
        for _ in range(6):
            E = np.pad(K, ((1, 1), (1, 1), (0, 0)), mode="edge")
            K = np.where(faible[..., None], (E[:-2, 1:-1] + E[2:, 1:-1] + E[1:-1, :-2] + E[1:-1, 2:] + E[1:-1, 1:-1]) / 5, c)
        c = K
    return unit(c)


def sur(G, v, u):
    """Points et normales de l'étoffe aux places (v, u), de 0 à 1."""
    v, u = np.broadcast_arrays(np.asarray(v, float), np.asarray(u, float))
    forme, v, u = v.shape, v.ravel(), u.ravel()
    lis = lambda a, b: np.einsum("ni,ijk,nj->nk", _poids(a * (G.shape[0] - 1), G.shape[0]), G, _poids(b * (G.shape[1] - 1), G.shape[1]), optimize=True)
    e = .004
    du, dv = lis(v, np.minimum(u + e, 1)) - lis(v, np.maximum(u - e, 0)), lis(np.minimum(v + e, 1), u) - lis(np.maximum(v - e, 0), u)
    return lis(v, u).reshape(forme + (3,)), unit(np.cross(du, dv)).reshape(forme + (3,))


def crans(long, pas, ourlet=0., bandes=()):
    """Places des rangs le long d'un côté, avec une marche nette à chaque ourlet et à chaque bord de bande. Rend les places (m) et l'ourlet."""
    nets = [0., long] + [b for c in bandes for b in c]
    p = []
    if ourlet:
        for o in (ourlet, long - ourlet):
            p += [o - .0015, o + .0015]
        nets += [ourlet * .5, long - ourlet * .5]
    p = sorted(set(p + nets))
    out = []
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, int(round((b - a) / pas)))
        out += list(np.linspace(a, b, n, endpoint=False))
    out = np.array(out + [long])
    return out, (out < ourlet) | (out > long - ourlet) if ourlet else np.zeros(len(out), bool)


def tombe(P0, repos, tient=None, obstacle=None, tours=100, poids=9.8, raideur=.5, pli=.35, passes=8, absent=None):
    """Comme `formes.etoffe`, mais chaque lien garde la longueur qu'il a dans `repos` (coupe ronde, fronces) : rien ne s'étire."""
    P = np.asarray(P0, float).copy()
    depart, avant = P.copy(), P.copy()
    ny, nx = P.shape[:2]
    w = np.ones((ny, nx, 1)) if tient is None else np.where(tient, 0., 1.)[..., None]
    liens = []
    for a, b, k in ((0, 1, 1.), (1, 0, 1.), (1, 1, raideur), (1, -1, raideur), (0, 2, pli), (2, 0, pli)):
        A = slice(None, ny - a), slice(None, nx - b) if b >= 0 else slice(-b, None)
        B = slice(a, None), slice(b, None) if b >= 0 else slice(None, nx + b)
        m = np.maximum(w[A] + w[B], 1)
        k = k if absent is None else k * ~(absent[A] | absent[B])[..., None]      # coins ôtés : aucun lien
        liens.append((A, B, np.linalg.norm(repos[B] - repos[A], axis=-1, keepdims=True), k / m * w[A], k / m * w[B], max(a, abs(b)) == 2))
    for _ in range(tours):
        vit = (P - avant) * .95
        avant = P.copy()
        P = P + (vit + vec(0, 0, -poids / 3600)) * w
        for _ in range(passes):
            for A, B, L, ka, kb, plie in liens:
                d = P[B] - P[A]
                q = np.sqrt((d * d).sum(-1, keepdims=True)) + 1e-9
                e = (q - L) / q * d
                if plie:
                    e = e * (q < L)
                P[A] += e * ka * .9
                P[B] -= e * kb * .9
            if obstacle is not None:
                Q = obstacle(P)
                touche = np.abs(Q - P).sum(-1, keepdims=True) > 1e-7
                P = np.where(touche & (w > 0), Q - (Q - avant) * vec(.7, .7, 0), P)
        P = np.where(w > 0, P, depart)
    return P


def froisse(q, echelle, graine, finesse=6.):
    """Plis marqués, fins et rares, entre 0 et 1, lus sur les places q (..., 3)."""
    return np.clip(1 - np.abs(nuage(q, echelle, graine, 2)) * finesse, 0, 1) ** 1.5 * np.clip(.5 + 1.6 * nuage(q, echelle * .6, graine + 50, 2), 0, 1)


def nappe(t, G, matiere, ep=.003, u=None, v=None, use=.08, sale=0., relief=None, dos=None, alea=None, N=None, raccord=None, biais=None):
    """Coud une étoffe épaisse : endroit du côté `du × dv`, envers, chant. `matiere` : nom, ou tableau de noms par case (rangs, colonnes).

    `matiere` à trois axes (rangs, colonnes, 2) : chaque case de l'endroit est coupée en deux triangles, chacun de sa matière. `biais` dit
    où passe la coupe : vrai, du début de la ligne suivante à la fin de celle-ci ; faux, l'autre diagonale.
    `raccord` : points du bord où l'étoffe continue dans une autre nappe ; ni chant ni usure à cet endroit."""
    ny, nx = G.shape[:2]
    N = normales(G) if N is None else N
    e = np.broadcast_to(np.asarray(ep, float), (ny, nx))[..., None] / 2
    h = 0 if relief is None else relief[..., None]
    if u is None:
        u = np.concatenate([[0], np.cumsum(np.linalg.norm(G[:, 1:] - G[:, :-1], axis=2).mean(0))])
    if v is None:
        v = np.concatenate([[0], np.cumsum(np.linalg.norm(G[1:] - G[:-1], axis=2).mean(1))])
    U = (np.stack([u, v], -1) if np.ndim(u) == 2 else np.stack(np.meshgrid(u, v), -1)).reshape(-1, 2)
    i, j = (a.ravel() for a in np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij"))
    f = np.stack([i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j], 1)
    n = nx * ny
    bord = np.concatenate([np.arange(nx), np.arange(2 * nx - 1, n, nx), np.arange(n - 2, n - nx - 1, -1), np.arange(n - 2 * nx, 0, -nx)])
    suite = np.roll(bord, -1)
    if raccord is not None:
        libre = ~(raccord.ravel()[bord] & raccord.ravel()[suite])
        bord, suite = bord[libre], suite[libre]
    m = np.asarray(matiere, object)
    dessus, noms = f, None
    if m.ndim == 3:
        a, b, c, d, o = *f.T, np.full(len(f), -1)
        k = np.broadcast_to(biais, (ny - 1, nx - 1)).ravel()
        dessus = np.concatenate([np.stack([a, b, np.where(k, d, c), o], 1), np.stack([np.where(k, b, a), c, d, o], 1)])
        noms, m = list(m[..., 0].ravel()) + list(m[..., 1].ravel()), m[..., 0]
    F = np.concatenate([dessus, f[:, ::-1] + n, np.stack([bord, bord + n, suite + n, suite], 1)])
    m = np.broadcast_to(m, (ny - 1, nx - 1))
    case = lambda a, b: m[np.minimum(np.minimum(a // nx, b // nx), ny - 2), np.minimum(np.minimum(a % nx, b % nx), nx - 2)]
    M = (noms or list(m.ravel())) + (list(m.ravel()) if dos is None else [dos] * len(f)) + list(case(bord, suite))
    T = np.concatenate([U, U])
    plein = lambda x: np.tile(np.broadcast_to(x, (ny, nx)).ravel(), 2)
    usure = plein(use).copy()
    usure[bord] += .25
    return t.pose(np.concatenate([(G + N * (e + h)).reshape(-1, 3), (G - N * e).reshape(-1, 3)]), F, T[np.maximum(F, 0)], M, usure, plein(sale), alea if alea is None else plein(alea))


def tirets(t, A, B, N, large=.0016, haut=.0009, matiere="Lin", use=.2):
    """Points de couture : de A à B, posés sur l'étoffe de normale N."""
    A, B, N = (np.asarray(x, float).reshape(-1, 3) for x in (A, B, N))
    c = unit(np.cross(N, B - A)) * large / 2
    d = (B - A) * .18
    bas, h = -N * .0006, N * haut
    P = np.stack([A - c + bas, A + c + bas, B + c + bas, B - c + bas, A + d - c * .7 + h, A + d + c * .7 + h, B - d + c * .7 + h, B - d - c * .7 + h], 1)
    f = np.array([[4, 7, 6, 5], [0, 4, 5, 1], [2, 6, 7, 3], [1, 5, 6, 2], [0, 3, 7, 4]])
    F = (f[None] + np.arange(len(A))[:, None, None] * 8).reshape(-1, 4)
    q = np.tile(np.array([[0, 0], [large, 0], [large, .008], [0, .008]] * 2), (len(A), 1))
    return t.pose(P.reshape(-1, 3), F, q[F], matiere, use, 0.)


def couture(t, G, trajet, pas=.012, plein=.6, leve=.0015, **k):
    """Ligne de points le long d'un trajet [(v, u), …] lu sur la grille, de 0 à 1."""
    T = np.asarray(trajet, float)
    P, _ = sur(G, T[:, 0], T[:, 1])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(P[1:] - P[:-1], axis=1))])
    a = np.arange(pas * .3, s[-1] - pas, pas)
    lis = lambda x: sur(G, np.interp(x, s, T[:, 0]), np.interp(x, s, T[:, 1]))
    (A, N), (B, _) = lis(a), lis(a + pas * plein)
    return tirets(t, A + N * leve, B + N * leve, N, **k)


def branche(t, place, a, long, large, haut=.002, matiere="LinAmbre", n=7, racine=.0, use=.35, bas=.0006):
    """Une branche d'étoile (ou une feuille) brodée en plein : deux pans qui montent vers l'arête. `place(x, y)` rend points et normales."""
    s = np.linspace(0, 1, n + 1)
    demi = large / 2 * np.where(s < .3, .35 + .65 * (s / .3) ** .8, ((1 - s) / .7) ** .9)
    demi[-1] = large * .01
    k = np.array([-1, -.9, -.45, 0, .45, .9, 1.])
    h = np.array([-bas / haut, .35, .75, 1., .75, .35, -bas / haut])
    y = racine + s * (long - racine)
    X = np.outer(demi, k)
    x, z = X * cos(a) + y[:, None] * sin(a), -X * sin(a) + y[:, None] * cos(a)
    P, N = place(x, z)
    fin = np.clip(np.minimum(s / .08, (1 - s) / .12), .25, 1)[:, None]
    A = P + N * (haut * h[None] * np.where(h > 0, fin, 1))[..., None]
    return grille(t, A, matiere, np.stack(np.broadcast_arrays(X, y[:, None]), -1), use)


def grille(t, A, matiere, uv=None, use=.1, sale=0., alea=None, envers=False, lisse=True):
    """Peau simple sur une grille de points, à l'endroit du côté `du × dv`."""
    ny, nx = A.shape[:2]
    i, j = (a.ravel() for a in np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij"))
    f = np.stack([i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j], 1)
    f = f[:, ::-1] if envers else f
    if uv is None:
        uv = np.stack(np.meshgrid(np.concatenate([[0], np.cumsum(np.linalg.norm(A[:, 1:] - A[:, :-1], axis=2).mean(0))]), np.concatenate([[0], np.cumsum(np.linalg.norm(A[1:] - A[:-1], axis=2).mean(1))])), -1)
    plein = lambda x: np.broadcast_to(x, (ny, nx)).ravel()
    return t.pose(A.reshape(-1, 3), f, np.asarray(uv).reshape(-1, 2)[f], matiere, plein(use), plein(sale), alea, lisse)


def etoile(t, place, r, matieres=("LinAmbre", "Lin"), haut=.0022, n=7):
    """Étoile de compas à huit branches : quatre longues, quatre courtes."""
    for k in range(8):
        grand = k % 2 == 0
        branche(t, place, k * pi / 4, r * (1 if grand else .68), r * (.25 if grand else .2), haut * (1 if grand else .8), matieres[0 if grand else 1], n if grand else n - 2, r * .07)


def franges(t, base, sens, long=.06, r=.0035, matiere="Lin", cotes=4, sol=None, desordre=.25, noeud=True, graine=5, rangs=5):
    """Franges nouées, une mèche par point de `base`. `sol` : hauteur où elles se couchent ; sinon elles pendent selon `sens`."""
    B, S = np.asarray(base, float).reshape(-1, 3), unit(np.broadcast_to(sens, np.shape(base)).reshape(-1, 3))
    n = len(B)
    h = np.array([[t.h(-1, 1) for _ in range(4)] for _ in range(n)])
    s = np.linspace(0, 1, rangs + 1)
    L = long * (1 + .14 * h[:, 0])
    cote = unit(np.cross(S, vec(0, 0, 1) if sol is not None or abs(S[:, 2]).max() < .5 else vec(0, 1, 0)))
    tiers = unit(np.cross(cote, S))
    C = B[:, None] + S[:, None] * (s[None] * L[:, None])[..., None]
    C = C + cote[:, None] * (desordre * long * (h[:, 1:2] * s ** 1.6 + .35 * h[:, 2:3] * np.sin(s * 5 + h[:, 3:4] * 3)))[..., None]
    C = C + tiers[:, None] * (desordre * .5 * long * h[:, 3:4] * s ** 2)[..., None]
    if sol is not None:
        C[..., 2] = sol + r * .8 + (B[:, 2:3] - sol - r * .8) * (1 - s) ** 3 + np.maximum(0, h[:, 3:4]) * .002 * s
    profil = np.interp(s, [0, .1, .2, .32, .75, 1], [.7, 1.35, 1.3, .75, 1., .35] if noeud else [.8, .9, 1, 1, .9, .3])
    a = np.arange(cotes) * TAU / cotes + .6
    A = C[:, :, None] + (r * profil)[None, :, None, None] * (np.cos(a)[None, None, :, None] * cote[:, None, None] + np.sin(a)[None, None, :, None] * tiers[:, None, None])
    k = np.arange(cotes)
    f = np.concatenate([np.stack([i * cotes + k, i * cotes + (k + 1) % cotes, (i + 1) * cotes + (k + 1) % cotes, (i + 1) * cotes + k], 1) for i in range(rangs)])
    m = (rangs + 1) * cotes
    if np.dot(np.cross(cote[0], tiers[0]), S[0]) < 0:
        f = f[:, ::-1]
    F = (f[None] + np.arange(n)[:, None, None] * m).reshape(-1, 4)
    uv = np.stack([np.tile(np.tile(k * .004, rangs + 1), n), np.tile(np.repeat(s * long, cotes), n)], 1)
    use = np.tile(np.repeat(.15 + .5 * s, cotes), n)
    return t.pose(A.reshape(-1, 3), F, uv[F], matiere, use, np.tile(np.repeat(.25 * s, cotes), n))


# -- ce qui est rembourré --------------------------------------------------------------------
def gonfle(w, l, n=30, epais=.14, tours=150, creux=None, graine=1, pli=.3, sol=True):
    """Deux toiles cousues bord à bord que l'on remplit : la pression les écarte, la couture fronce toute seule. Rend (2, ny, nx, 3)."""
    ny = max(8, int(round(n * l / w)))
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, n), np.linspace(-l / 2, l / 2, ny))
    bosse = np.clip((1 - (2 * x / w) ** 2) * (1 - (2 * y / l) ** 2), 0, 1) ** .5
    bord = np.zeros((ny, n), bool)
    bord[[0, -1]] = bord[:, [0, -1]] = True
    P = np.stack([np.stack([x, y, s * bosse * epais * .3 + epais * .4 + (~bord) * .006 * nuage(np.stack([x, y, x * 0], -1), 9, graine + k, 2)], -1) for k, s in enumerate((1, -1))])
    avant = P.copy()
    dx, dy, dt2 = w / (n - 1), l / (ny - 1), 1 / 3600
    liens = [(0, 1, dx, 1.), (1, 0, dy, 1.), (1, 1, (dx * dx + dy * dy) ** .5, .45), (1, -1, (dx * dx + dy * dy) ** .5, .45), (0, 2, 2 * dx, pli), (2, 0, 2 * dy, pli)]
    plein = .60 * epais * w * l
    for pas in range(tours):
        vit = (P - avant) * .93
        avant = P.copy()
        N = np.cross(np.gradient(P, axis=2), np.gradient(P, axis=1)) / (dx * dy)
        N[1] *= -1
        vol = ((P[0, ..., 2] - P[1, ..., 2])).sum() * dx * dy
        P = P + vit + (np.clip(420 * (1 - vol / plein), -40, 70) * N + vec(0, 0, -9.8)) * dt2
        for _ in range(6):
            for a, b, L, k in liens:
                A = (slice(None), slice(None, ny - a), slice(None, n - b) if b >= 0 else slice(-b, None))
                B = (slice(None), slice(a, None), slice(b, None) if b >= 0 else slice(None, n + b))
                d = P[B] - P[A]
                q = np.sqrt((d * d).sum(-1, keepdims=True)) + 1e-9
                c = (q - L) / q * k * .45 * d
                if max(a, abs(b)) == 2:
                    c = c * (q < L)
                P[A] += c
                P[B] -= c
            m = P[:, bord].mean(0)
            P[:, bord] = m
            if creux is not None:
                P[0] = creux(P[0], pas / tours)
            if sol:
                P[..., 2] = np.maximum(P[..., 2], 0)
        croise = P[0, ..., 2] < P[1, ..., 2] + .012 * (~bord)
        P[0, ..., 2] = np.where(croise & ~bord, P[1, ..., 2] + .012, P[0, ..., 2])
    P[..., :2] -= (P[..., :2].reshape(-1, 2).max(0) + P[..., :2].reshape(-1, 2).min(0)) / 2
    return P


def coud_gonfle(t, S, w, l, matiere, dos=None, pas=.0095, passepoil=("LinSauge", .0035), use=.06):
    """Habille un coussin gonflé : deux faces, usure aux bosses, saleté douce dans les plis, passepoil sur la couture."""
    u, v = np.linspace(0, 1, int(round(w / pas)) + 1), np.linspace(0, 1, int(round(l / pas)) + 1)
    uv = np.stack(np.meshgrid(u * w, v * l), -1)
    G = [relit(S[0], v, u), relit(S[1], v, u)]
    q = np.concatenate([uv, uv[..., :1] * 0], -1)
    au_bord = np.minimum(np.minimum(uv[..., 0], w - uv[..., 0]), np.minimum(uv[..., 1], l - uv[..., 1]))
    for k in (0, 1):                                            # froissures : serrées près de la couture, longues au milieu
        rides = .0052 * froisse(q, 7, 31 + k + t.graine, 5) + .0030 * froisse(q + 7, 12, 61 + k + t.graine, 4) * np.clip(1.4 - au_bord / .09, .25, 1)
        G[k] = G[k] + normales(G[k]) * ((1 if k else -1) * rides * np.clip(au_bord / .018, 0, 1))[..., None]
    if S[1][..., 2].min() > -.001:
        G[1][..., 2] = np.maximum(G[1][..., 2], 0)
    for k, (g, m) in enumerate(zip(G, (matiere, dos or matiere))):
        flou = g.copy()
        for _ in range(3):
            flou[1:-1, 1:-1] = (flou[:-2, 1:-1] + flou[2:, 1:-1] + flou[1:-1, :-2] + flou[1:-1, 2:]) / 4
        relief = ((g - flou) * normales(g)).sum(-1) * (1 if k == 0 else -1)
        grille(t, g, m, uv, np.clip(use + relief * 120, 0, .5), np.clip(-relief * 130, 0, .4), envers=k == 1)
    if passepoil:
        g = G[0]
        b = np.concatenate([g[0, :-1], g[:-1, -1], g[-1, :0:-1], g[:0:-1, 0]])[::2]
        b[:, 2] = np.maximum(b[:, 2], passepoil[1] + .0002)
        tube(t, b, passepoil[1], passepoil[0], 6, ferme=True, use=.35)
    return G


def _enfonce(c, R, bas, large=(1.5, 1.05)):
    """Une tête (ou une main) s'enfonce dans l'étoffe du dessus : boule large dont le dessous descend jusqu'à `bas`."""
    def pousse(P, avance):
        d = (P[..., :2] - vec(c)) / vec(large)
        r = (d * d).sum(-1)
        fond = bas + .25 * max(0, 1 - avance * 1.8) + R - np.sqrt(np.maximum(R * R - r, 0))
        return np.concatenate([P[..., :2], np.where(r < R * R * .9, np.minimum(P[..., 2], fond), P[..., 2])[..., None]], -1)
    return pousse


def _place_sur(G, w, l):
    return lambda x, y: sur(G, .5 + y / l, .5 + x / w)


def miroir(t, nom):
    """La même pièce vue dans un miroir, de gauche à droite, faces à l'endroit."""
    m = Toile(nom, t.graine)
    for P, F, T, C, G in zip(t.P, t.F, t.T, t.C, t.G):
        m.P.append(P * vec(-1, 1, 1))
        tri = F[:, 3] < 0
        m.F.append(np.where(tri[:, None], F[:, [0, 2, 1, 3]], F[:, [0, 3, 2, 1]]))
        m.T.append(np.where(tri[:, None, None], T[:, [0, 2, 1, 0]], T[:, [0, 3, 2, 1]]))
        m.C.append(C)
        m.G.append(G)
    m.M, m.n = list(t.M), t.n
    m.creux = [((-c[0], c[1], c[2]), s, -a, b, -r) for c, s, a, b, r in t.creux]
    m.ancres = {k: ((-p[0], p[1], p[2]), -a) for k, (p, a) in t.ancres.items()}
    return m


def anneau(t, c, plan, r, fil, matiere="Fer", n=14, cotes=6, etire=0., use=.45, sale=0.):
    """Anneau ou maillon : `etire` allonge selon le second axe du plan."""
    u, v = (unit(x) for x in plan)
    a = np.arange(n) * TAU / n + TAU / n / 2
    L = vec(c) + (np.cos(a) * r)[:, None] * u + (np.sin(a) * r + np.sign(np.sin(a)) * etire / 2)[:, None] * v
    return tube(t, L, fil, matiere, cotes, ferme=True, use=use, sale=sale)


def chaine(t, a, b, fil=.0034, r=.0105, long=.054, matiere="Fer"):
    """Chaîne de vrais maillons, de a à b (centres des premières prises), un maillon sur deux tourné d'un quart."""
    a, b = vec(a), vec(b)
    d = np.linalg.norm(b - a)
    n = max(2, int(round(d / (long - 2 * fil))))
    pas = d / n
    R = repere(b - a, (0, 0, 1) if abs(unit(b - a)[2]) < .9 else (0, 1, 0))
    for i in range(n):
        q = R[0] if i % 2 else R[1]
        w = unit(q + R[i % 2] * t.h(-.12, .12))
        anneau(t, a + (b - a) * (i + .5) / n, (w, R[2]), r, fil, matiere, 10, 5, etire=pas + 2 * fil - 2 * r, use=t.h(.3, .55), sale=t.h(0, .35))
    return t


# -- le lit --------------------------------------------------------------------------------------
M_X, M_Y, M_Z = 1.46, 1.96, .20                                 # le matelas ; les autres pièces du lit s'y règlent


def _arrondi(x, y, a, b, r):
    """Ramène le coin carré d'une grille sur un coin rond de rayon r."""
    q = np.maximum(np.abs(x) - (a - r), 0), np.maximum(np.abs(y) - (b - r), 0)
    deux = (q[0] > 0) & (q[1] > 0)
    k = np.where(deux, np.maximum(*q) / np.maximum(np.hypot(*q), 1e-9), 1)
    return np.where(deux, np.sign(x) * (a - r + q[0] * k), x), np.where(deux, np.sign(y) * (b - r + q[1] * k), y)


def Matelas():
    t = Toile("Matelas", 101)
    a, b = M_X / 2 - .009, M_Y / 2 - .009
    pas = 2 * a / 9
    raies = [(-a + pas * (i + .5) + d - .004, -a + pas * (i + .5) + d + .004) for i in range(9) for d in (-.011, .011)]
    raies = [(p + a, q + a) for p, q in raies]
    ronds = [(0, .010), (.022, .034), (.046, .055)]              # mailles serrées là où les coins s'arrondissent
    xs = crans(2 * a, .046, 0, raies + ronds + [(2 * a - q, 2 * a - p_) for p_, q in ronds])[0] - a
    ys = crans(2 * b, .042, 0, ronds + [(2 * b - q, 2 * b - p_) for p_, q in ronds])[0] - b
    rayee = np.array([any(p - 1e-6 < c + a < q + 1e-6 for p, q in raies) for c in (xs[1:] + xs[:-1]) / 2])
    x, y = np.meshgrid(xs, ys)
    X, Y = _arrondi(x, y, a, b, .055)
    nx, ny = 6, 8                                               # capitons en quinconce : les plis courent de l'un à l'autre
    A, B = (x / (2 * a) + .5) * nx, (y / (2 * b) + .5) * ny
    bombe = np.sqrt(np.abs(np.sin(pi * (A + B) / 2) * np.sin(pi * (A - B) / 2)))
    au_bord = np.minimum(a - np.abs(x), b - np.abs(y))
    z = M_Z - .019 * (1 - bombe) - .016 * np.clip(1 - au_bord / .05, 0, 1) ** 2 + .003 * nuage(np.stack([x, y, x * 0], -1), 4, 5, 2) - .003
    bord = np.clip(au_bord / .09, 0, 1)
    z = z * bord + (1 - bord) * (M_Z - .019)
    z = np.minimum(z, M_Z)
    m = np.broadcast_to(np.where(rayee, "LinIndigo", "Lin").astype(object), (len(ys) - 1, len(xs) - 1))
    creux = np.clip(1 - bombe, 0, 1) ** 3
    D = np.stack([X, Y, z], -1)
    grille(t, D, list(m.ravel()), np.stack([x, y], -1), .05 + .12 * bombe, .55 * creux, alea=.5)
    # Le tour : trois rangs de piqûres qui font le bourrelet, les raies descendent jusqu'en bas.
    k = np.concatenate([np.stack([0 * np.arange(len(xs) - 1), np.arange(len(xs) - 1)], 1), np.stack([np.arange(len(ys) - 1), 0 * np.arange(len(ys) - 1) + len(xs) - 1], 1),
                        np.stack([0 * np.arange(len(xs) - 1) + len(ys) - 1, np.arange(len(xs) - 1, 0, -1)], 1), np.stack([np.arange(len(ys) - 1, 0, -1), 0 * np.arange(len(ys) - 1)], 1)])
    L = D[k[:, 0], k[:, 1]]
    dehors = unit(np.stack([L[:, 0] - np.clip(L[:, 0], -a + .055, a - .055), L[:, 1] - np.clip(L[:, 1], -b + .055, b - .055), 0 * L[:, 0]], 1) + 1e-9 * L * vec(1, 1, 0))
    tour_m = np.concatenate([[0], np.cumsum(np.linalg.norm(L[1:] - L[:-1], axis=1))])
    h = np.array([0, .006, .02, .038, .054, .060, .066, .082, .098, .114, .120, .126, .142, .158, .172, M_Z - .019])
    prof = np.interp(h, [0, .006, .02, .038, .06, .09, .12, .15, .172, M_Z - .019], [.0, .003, .002, .007, -.004, .008, -.004, .007, .003, .002])
    R = np.stack([L * vec(1, 1, 0) + dehors * (p + .0016 * np.sin(tour_m * TAU / .075 + 1.3 * i) * (p > .004))[:, None] + vec(0, 0, c) for i, (c, p) in enumerate(zip(h, prof))])
    nn = len(L)
    mat = []
    for _ in range(len(h) - 1):
        for i in range(nn):
            r, c = k[i]
            n0 = len(xs) - 1
            mat.append("LinIndigo" if (i < n0 and rayee[i]) or (n0 + len(ys) - 1 <= i < 2 * n0 + len(ys) - 1 and rayee[c - 1]) else "Lin")
    t.peau(R, mat, v=h, bouts=(False, False), use=np.repeat(np.where(np.abs(h - .1) < .03, .2, .08), nn), sale=np.repeat(np.clip((prof < 0) * .5 + (h < .03) * .25, 0, 1), nn), alea=.5)
    t.couvercle(R[0], "Lin", False, .05, .3, .5)
    for haut in (.007, M_Z - .0185):                            # passepoils, dessous et dessus
        tube(t, (L * vec(1, 1, 0) + dehors * .0035 + vec(0, 0, haut))[::2], .0055, "LinSauge", 6, ferme=True, use=.45)
    G = D
    for i in range(1, 2 * nx):
        for j in range(1, 2 * ny):
            if (i + j) % 2 == 0 and i % 2 == 0 or (i % 2 == 1 and j % 2 == 1):
                p, n = sur(G, [j / (2 * ny)], [i / (2 * nx)])
                if abs(sin(pi * (i / 2 + j / 2) / 2) * sin(pi * (i / 2 - j / 2) / 2)) > 1e-6:
                    continue
                c = p[0] + vec(0, 0, .0015)
                tour(t, [(.0125, -.003), (.0125, .0015), (.008, .0038), (0, .0042)], c, "LinSauge", 8, use=.45)
                franges(t, np.repeat([c + vec(0, 0, .003)], 4, 0), [(cos(w), sin(w), .10) for w in np.arange(4) * TAU / 4 + t.h(0, 1)], .016, .0022, "LaineIndigo", 3, desordre=.3, noeud=False, rangs=2)
    # Une pièce cousue au coin de tête : le matelas a déjà servi.
    i0 = len(xs) - 1 + int(.80 * (len(ys) - 1))
    Q = relit(R[2:-2, i0:i0 + 5], np.linspace(.12, .88, 6), np.linspace(0, 1, 6))
    Q += normales(Q) * .003
    nappe(t, Q, "LinAmbre", .003, use=.3)
    for tr in ([(.06, .04), (.06, .96)], [(.94, .04), (.94, .96)], [(.06, .05), (.94, .05)], [(.06, .95), (.94, .95)]):
        couture(t, Q, tr, .016, .55, .0016, matiere="LinIndigo", large=.003, haut=.0012)
    return t.volume((0, 0, M_Z / 2), (M_X - .01, M_Y - .01, M_Z))


def _oreiller(nom, graine, tete, matiere, galon):
    t = Toile(nom, graine)
    w, l = .66, .44
    S = gonfle(w - .035, l, 34, .165, 150, _enfonce(tete[:2], .24, tete[2]), graine)
    G = coud_gonfle(t, S, w - .035, l, matiere, passepoil=(galon, .0026), pas=.0105)
    # La taie dépasse d'un côté : volant ourlé, fermé par trois boutons de bois.
    e = G[0][:, -1]
    dx = unit(G[0][:, -1] - G[0][:, -3] * .5 - G[1][:, -3] * .5)
    dx[:, 2] = np.minimum(dx[:, 2], 0) * .5
    dx = unit(dx)
    s = np.array([-.004, .004, .009, .024, .027, .034])
    V = e[:, None] + dx[:, None] * s[None, :, None]
    V[..., 2] += .004 * np.sin(np.linspace(0, 19, len(e)))[:, None] * np.clip(s / .03, 0, 1)
    V[..., 2] = np.maximum(V[..., 2], .003)
    V = relit(V, np.linspace(0, 1, 40), np.linspace(0, 1, 6))
    nappe(t, V, matiere, np.where(np.arange(6) > 3, .0055, .0036)[None], use=.15)
    couture(t, V, [(.02, .62), (.98, .62)], .010, .6, .0024, matiere=galon)
    for v in (.25, .5, .75):
        p, n = sur(V, [v], [.34])
        R = repere(n[0], (0, 1, 0))
        tour(t, [(.0065, 0), (.0078, .0016), (.0072, .0034), (.0045, .0028), (0, .0026)], p[0] + n[0] * .0014, "Chene", 10, R.T, use=.5)
    place = _place_sur(G[0], w - .035, l)
    # Un brin de sauge brodé au coin.
    ox, oy = -.225, -.135
    dec = lambda x, y: place(x + ox, y + oy)
    branche(t, dec, .5, .085, .003, .0012, galon, 6)
    for k, (d, cote) in enumerate(((.018, 1), (.03, -1), (.042, 1), (.054, -1), (.066, 1))):
        a = .5 + cote * .85
        q = lambda x, y, d=d: dec(x + sin(.5) * d, y + cos(.5) * d)
        branche(t, q, a, .032 - .003 * k, .011, .0013, galon, 4)
    return t


def Oreiller():
    return _oreiller("Oreiller", 111, (-.03, .015, .098), "Lin", "LinSauge")


def OreillerB():
    return _oreiller("OreillerB", 118, (.07, -.03, .112), "Lin", "LinIndigo")


def _hors_bloc(centre, taille, marge, r=.03):
    """Repousse l'étoffe hors d'un bloc aux coins ronds. `marge` peut changer d'un point à l'autre (étoffe repliée sur elle-même)."""
    c, demi = vec(centre), vec(taille) / 2
    marge = np.asarray(marge)[..., None]

    def pousse(P):
        q = P - c
        d = np.abs(q) - (demi - r)
        dehors = np.maximum(d, 0)
        loin = np.linalg.norm(dehors, axis=-1, keepdims=True)
        dist = loin + np.minimum(d.max(-1, keepdims=True), 0) - r
        axe = d.argmax(-1)[..., None] == np.arange(3)
        n = np.where(loin > 1e-9, dehors / np.maximum(loin, 1e-9), axe) * np.where(q >= 0, 1, -1)
        return np.where(dist < marge, P + n * (marge - dist), P)
    return pousse


def _courtepointe(x, k):
    """Dessin de la courtepointe, compté en carrés depuis l'axe (x) et depuis la planche de pied (k) : une étoile de quatre carrés au milieu,
    un damier calme autour. Rend, par case, les deux étoffes, le sens du biais et le ton du morceau."""
    i, j = np.floor(x).astype(int), np.floor(k).astype(int)
    a, b = x - i, k - j
    forme = np.broadcast(x, k).shape
    i, j, a, b = (np.broadcast_to(q, forme) for q in (i, j, a, b))
    h = np.sin(i * 12.9898 + j * 78.233 + 4.7) * 43758.5453
    h = h - np.floor(h)
    fond = np.where((i + j) % 2 == 0, "LinSauge", "Lin").astype(object)
    loin = (i < -3) | (i > 2) | (j < 1) | (j > 6)                # les couleurs vives restent hors de la couronne de l'étoile
    fond = np.where(loin & ((i + j) % 2 == 1) & (h > .70), "LinAmbre", fond)
    fond = np.where(loin & ((i + j) % 2 == 1) & (h < .24), "LinIndigo", fond)
    etoffe = np.stack([fond, fond], -1)
    biais = np.abs(a + b - 1) < np.abs(a - b)                    # la coupe suit la piqûre la plus proche, sinon elle ferait un pont au-dessus du creux
    si, sj = i + 2, j - 2                                        # place dans le carré de quatre
    bloc4 = (si >= 0) & (si < 4) & (sj >= 0) & (sj < 4)
    etoffe[bloc4] = "LinSauge"
    etoffe[bloc4 & (si >= 1) & (si < 3) & (sj >= 1) & (sj < 3)] = "Lin"
    # Huit pointes : sur chaque côté, deux carrés coupés en biais, la pointe indigo vers le coin du milieu.
    for c, r_, sens, cote in ((1, 0, 0, 1), (2, 0, 1, 1), (1, 3, 1, 0), (2, 3, 0, 0), (0, 1, 0, 0), (0, 2, 1, 1), (3, 1, 1, 0), (3, 2, 0, 1)):
        la = bloc4 & (si == c) & (sj == r_)
        haut = (a + b > 1) if sens else (b > a)                  # au-dessus de la coupe
        coupe = np.abs(a + b - 1) < 1e-6 if sens else np.abs(a - b) < 1e-6
        pointe = la & (haut if cote else ~haut) & ~coupe
        etoffe[pointe] = "LinIndigo"
        etoffe[la & coupe, 0 if cote else 1] = "LinIndigo"
    return etoffe, biais, .18 + .7 * h


def Couette():
    """Courtepointe de carrés cousus, posée sur le matelas et sur le lit de la maison : elle passe par-dessus la planche de pied et s'ouvre aux deux poteaux."""
    t = Toile("Couette", 121)
    tete, pend, c0 = .47, .26, .712                              # bord de tête, tombée, demi-largeur du pan de pied (entre les poteaux)
    w, l, v0 = M_X + 2 * (pend + .035), tete + M_Y / 2 + .085 + pend, tete + .972
    ep, r = .017, .021
    # Le coin de tête, à droite, est repoussé : on plie l'étoffe sur une diagonale avant de la laisser tomber.
    A, B = vec(w / 2, -.17), vec(.36, tete)
    d = unit(B - A)
    n = vec(d[1], -d[0])
    xs = np.concatenate([np.linspace(-w / 2, -c0, 9)[:-1], np.linspace(-c0, c0, 40)[:-1], np.linspace(c0, w / 2, 9)])
    vs = np.concatenate([np.linspace(0, v0, 40)[:-1], np.linspace(v0, l, 10)])
    x, vv = np.meshgrid(xs, vs)
    y = tete - vv
    s = (x - A[0]) * n[0] + (y - A[1]) * n[1]
    arc = np.clip(s / r, 0, pi)
    recul = np.where(s > 0, r * np.sin(arc) - np.maximum(s - pi * r, 0) - s, 0)
    depart = np.stack([x + recul * n[0], y + recul * n[1], M_Z + .035 + np.where(s > 0, r * (1 - np.cos(arc)), 0) + .008 * nuage(np.stack([x, vv, 0 * x], -1), 3, 4, 2)], -1)
    marge = ep / 2 + .006 + 2 * r * np.clip(s / (pi * r), 0, 1)
    fendu = (np.abs(x) > c0 + 1e-6) & (vv > v0 + 1e-6)
    corps = ensemble(_hors_bloc((0, 0, M_Z / 2), (M_X, M_Y, M_Z), marge),
                     _hors_bloc((0, 0, -.2325), (1.606, 2.10, .535), marge, .012),      # longs pans du lit, 3 cm plus hauts que la base du matelas
                     _hors_bloc((0, -1.018, -.158), (1.47, .072, .690), marge, .012))   # planche de pied et son chapeau
    G = tombe(depart, np.stack([x, vv], -1), fendu, corps, 110, raideur=.35, pli=.3, absent=fendu)
    i0, j0, j1 = int(np.argmin(np.abs(vs - v0))), int(np.argmin(np.abs(xs + c0))), int(np.argmin(np.abs(xs - c0)))
    Ga, Gb = G.copy(), G.copy()                                  # on prolonge chaque pan dans la fente, pour le relire proprement jusqu'au bord
    for k in range(1, len(vs) - i0):
        for c in (slice(0, j0), slice(j1 + 1, None)):
            Ga[i0 + k, c] = G[i0, c] + k * (G[i0, c] - G[i0 - 1, c])
    for k in range(1, j0 + 1):
        Gb[i0 + 1:, j0 - k] = G[i0 + 1:, j0] + k * (G[i0 + 1:, j0] - G[i0 + 1:, j0 + 1])
        Gb[i0 + 1:, j1 + k] = G[i0 + 1:, j1] + k * (G[i0 + 1:, j1] - G[i0 + 1:, j1 - 1])
    o, p = .03, c0 / 4                                           # ourlet ; côté d'un carré : quatre de l'axe à la fente
    maille = p / 10                                              # la maille passe par les coins des carrés : coutures et biais tombent sur ses nœuds

    def rangs_(long, zero, *bandes):
        nets = crans(long, 10., o, bandes)[0]
        q = zero + maille * np.arange(-int(zero / maille), int((long - zero) / maille) + 1)
        q = q[(q > o + .004) & (q < long - o - .004) & (np.abs(q[:, None] - nets).min(1) > .004)]
        return np.sort(np.concatenate([q, nets]))
    u, v = rangs_(w, w / 2, (w / 2 - c0, w / 2 - c0 + o), (w / 2 + c0 - o, w / 2 + c0)), rangs_(l, v0, (v0 - o, v0))
    lu, lv = np.interp(u - w / 2, xs, np.linspace(0, 1, len(xs))), np.interp(v, vs, np.linspace(0, 1, len(vs)))
    U, V = np.meshgrid(w - u, v)                                 # relu de droite à gauche : l'endroit est vers le haut
    X, Y = U - w / 2, tete - V
    # Chaque carré est cousu sur ses quatre bords, puis piqué en croix : la ouate gonfle entre les coutures.
    fa, fb = X / p - np.floor(X / p + 1e-6), (v0 - V) / p - np.floor((v0 - V) / p + 1e-6)
    creux = np.minimum.reduce([fa, 1 - fa, fb, 1 - fb, np.abs(fa - fb) / 2 ** .5, np.abs(fa + fb - 1) / 2 ** .5])
    bombe = np.clip(creux / .2, 0, 1) ** .62
    # Plis du dormeur : il s'est levé du côté droit, l'étoffe garde la trace ; aux bords tombants, des godets.
    pli_ = 0
    for x0, y0, x1, y1, haut, large in ((.30, .10, -.42, -.30, .020, .034), (.28, .02, -.20, -.55, .017, .030), (.34, -.12, .05, -.78, .016, .032), (-.05, .30, -.62, .06, .014, .030), (.10, -.45, -.50, -.72, .012, .028), (.50, -.30, .42, -.86, .013, .030), (-.66, -.1, -.25, -.16, .010, .026)):
        d_ = vec(x1 - x0, y1 - y0)
        q = ((X - x0) * d_[0] + (Y - y0) * d_[1]) / (d_ @ d_)
        e_ = ((X - x0) * d_[1] - (Y - y0) * d_[0]) / np.linalg.norm(d_) + .035 * np.sin(q * 4 + x0 * 9)
        pli_ = np.maximum(pli_, haut * np.exp(-(e_ / large) ** 2) * np.clip(np.sin(pi * np.clip(q, 0, 1)), 0, 1) ** .7)

    def habille(g):
        F = relit(g, lv, lu[::-1])
        chute = np.clip((M_Z - .01 - F[..., 2]) / .22, 0, 1) * np.clip((V - .10) / .2, 0, 1)
        autour = np.where(np.abs(X) > c0, Y, X)
        godet = .024 * chute ** 1.3 * (.5 + .5 * np.sin(autour * TAU / .31 + 2.1 * nuage(np.stack([U, V, 0 * U], -1), 1.3, 3, 2)))
        F = F + normales(F) * (pli_ + godet + .007 * np.maximum(0, nuage(np.stack([U, V, 0 * U], -1), 3.2, 9, 3)))[..., None]
        return F, normales(F)
    F, Na = habille(Ga)
    F2, Nb = habille(Gb)
    i0 = int(np.argmin(np.abs(v - v0)))
    pan = np.abs(X[0]) < c0 + 1e-6
    fente = (np.abs(X) > c0 - 1e-6) & (V > v0 - o)
    lisiere = (np.abs(X) > c0 - o) & (V > v0 + 1e-6)
    for f, N, rangs, colonnes, ourle in ((F, Na, slice(0, i0 + 1), slice(None), (np.abs(X) > w / 2 - o) | (V < o) | fente), (F2, Nb, slice(i0, None), pan, lisiere | (V > l - o))):
        c = lambda a: a[rangs][:, colonnes]
        dedans = ~ourle
        mi = lambda a: (a[:-1, :-1] + a[1:, 1:]) / 2
        etoffe, biais, ton = _courtepointe(mi(c(X)) / p, mi(c(v0 - V)) / p)
        etoffe[mi(c(ourle * 1.)) > .6] = "LinIndigo"             # le biais qui borde l'ouvrage
        ton = np.pad(ton, ((0, 1), (0, 1)), mode="edge")
        nappe(t, c(f), etoffe, ep, c(U), c(V), use=c(.05 + .28 * bombe * dedans + .2 * ourle), sale=c(np.where(dedans, .6 * (1 - bombe) ** 3, .1)), relief=c(np.where(dedans, .0125 * bombe - .003, .003)), dos="Laine", alea=ton, N=c(N), raccord=c((np.abs(V - v0) < 1e-6) & (np.abs(X) < c0 + 1e-6)), biais=biais)
    index = lambda a, b: (np.interp(a, v, np.linspace(0, 1, len(v))), np.interp(w / 2 - np.asarray(b), u, np.linspace(0, 1, len(u))))

    def sur_(a, b, f=None):                                      # lire la couverture en mètres : a depuis la tête, b depuis l'axe
        return sur(F if f is None else f, *index(*np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))))

    def point(f, a0, b0, a1, b1, pas=.020, plein=.55, leve=ep / 2 + .0036, **k):
        m = 50
        a, b = index(np.linspace(a0, a1, m), np.linspace(b0, b1, m))
        couture(t, f, np.stack([a, b], 1), pas, plein, leve, **k)
    k = dict(matiere="Lin", large=.0026, haut=.0012)
    # Le point de piqûre, en croix dans chaque carré. On s'arrête à l'ourlet et au drap rabattu.
    bm = w / 2 - o - .006
    for f, k0, k1, demi in ((F, 0, int(np.ceil((v0 - .26) / p)), bm), (F2, int(np.floor((v0 - l) / p)), 0, c0 - o - .006)):
        for j in range(k0, k1):
            for i in range(-int(np.ceil(demi / p)), int(np.ceil(demi / p))):
                for s_ in (0, 1):
                    q = np.linspace(.05, .95, 12)
                    b = (i + q) * p
                    a = v0 - (j + (1 - q if s_ else q)) * p
                    bon = (np.abs(b) < demi) & (a > .262) & (a < (v0 - o if k1 else l - o) - .006)
                    if bon.sum() > 2:
                        point(f, a[bon][0], b[bon][0], a[bon][-1], b[bon][-1], .0155, .52, ep / 2 - .0022, **dict(k, large=.0021, haut=.0011))
    # Une étoile de compas brodée au milieu du carré clair.
    def milieu(x, y):
        P, n_ = sur_(v0 - 4 * p - y, -np.asarray(x))
        return P + n_ * (ep / 2 + .0085), n_
    etoile(t, milieu, .125, ("LinAmbre", "LinSauge"), .0026, 9)
    # Un accroc reprisé à la main, sur la tombée de droite : neuf fils dans un sens, neuf dans l'autre, et un carré recousu à gros points.
    P, n_ = sur_([v0 - 2.45 * p] * 2, [c0 - .5 * p] * 2)
    dv, du = unit(sur_(v0 - 2.35 * p, c0 - .5 * p)[0] - P[0]), unit(sur_(v0 - 2.45 * p, c0 - .4 * p)[0] - P[0])
    for m in range(9):
        q = (m - 4) * .0031
        z = n_[0] * (ep / 2 + .0095)
        for d1, d2, haut in ((du, dv, .0012), (dv, du, .0017)):
            long = .0165 + .002 * sin(m * 2.3)
            tirets(t, P[0] + z + d1 * q - d2 * long, P[0] + z + d1 * q + d2 * long, n_[0], .0021, haut, "LinAmbre", .35)
    for a0, b0, a1, b1 in ((1, -3, 1, -2), (1, -2, 2, -2), (2, -2, 2, -3), (2, -3, 1, -3)):
        m = np.linspace(.04, .96, 9)
        A_ = sur_(v0 - (a0 + (a1 - a0) * m) * p + .006 * (a0 == a1), (b0 + (b1 - b0) * m) * p + .006 * (b0 == b1))
        B_ = sur_(v0 - (a0 + (a1 - a0) * m) * p - .006 * (a0 == a1), (b0 + (b1 - b0) * m) * p - .006 * (b0 == b1))
        tirets(t, A_[0] + A_[1] * (ep / 2 + .0005), B_[0] + B_[1] * (ep / 2 + .0005), A_[1], .0024, .002, "LinAmbre", .3)
    g, h = o - .009, w / 2 - o + .009                            # au milieu de l’ourlet, là où il est plat
    for a0, b0, a1, b1 in ((g, h, v0 - g, h), (g, -h, v0 - g, -h), (v0 - g, h, v0 - g, c0 + .004), (v0 - g, -h, v0 - g, -c0 - .004)):
        point(F, a0, b0, a1, b1, **k)
    for a0, b0, a1, b1 in ((v0 + .004, c0 - g, l - g, c0 - g), (v0 + .004, g - c0, l - g, g - c0), (l - g, g - c0, l - g, c0 - g)):
        point(F2, a0, b0, a1, b1, **k)
    for c in (-1, 1):                                            # bride de renfort au fond de chaque fente
        P, n_ = sur_([v0 - .016] * 2, [c * (c0 - .016), c * (c0 + .016)])
        tirets(t, [P[0] + n_[0] * (ep / 2 + .0025)], [P[1] + n_[1] * (ep / 2 + .0025)], n_[:1], .010, .003, "LinAmbre")
    # Le drap de lin passe sous la couverture, tourne autour de son bord et se rabat dessus.
    us = np.linspace(w / 2 - .008, .008 - w / 2, 76)
    dessus = np.array([.245, .238, .225, .221, .19, .15, .11, .07, .035, .008])
    bande = []
    e = ep / 2 + .0065
    for m, c in enumerate(dessus):
        P, n_ = sur_(c, us)
        bande.append(P + n_ * (e + .0035 * np.maximum(0, nuage(np.stack([us, np.full(len(us), c * 2.2), us * 0], 1), 6, 31, 2)))[:, None])
    P0, n0 = sur_(0., us)
    P1, _ = sur_(.03, us)
    av = unit(P0 - P1)
    for a in np.linspace(.15, pi - .15, 5):
        bande.append(P0 + n0 * cos(a) * e + av * sin(a) * e * 1.1)
    for c in (.02, .07, .12):
        P, n_ = sur_(c, us)
        bande.append(P - n_ * (ep / 2 + .0022))
    D = np.stack(bande)[::-1]
    lon = np.concatenate([[0], np.cumsum(np.linalg.norm(D[1:] - D[:-1], axis=2).mean(1))])
    nappe(t, D, "Lin", np.where(np.arange(len(D)) > len(D) - 4, .0055, .0032)[:, None], w / 2 - us, lon, use=.12, alea=.6)
    for c in (.218,):                                           # jour échelle le long du rabat
        point(F, c, w / 2 - .016, c, .016 - w / 2, .014, .55, e + .0040, matiere="LinSauge", large=.0032, haut=.001)
    return t


def Plaid():
    t = Toile("Plaid", 131)
    w, avant, arriere, ep, dos = .62, .46, .36, .0085, .050      # se pose à cheval sur une planche de 5 cm (pied de lit, dossier)
    L = avant + arriere + dos + .05
    d = ep / 2 + .0045
    marge = d + ep / 2 + .004
    demi = vec(.5, dos / 2, .5)
    r = .018

    def hors(P):
        q = P - vec(0, 0, -.5)
        k = np.abs(q) - (demi - r)
        dehors = np.maximum(k * vec(0, 1, 1), 0)
        loin = np.linalg.norm(dehors, axis=-1, keepdims=True)
        dist = loin + np.minimum(k[..., 1:].max(-1, keepdims=True), 0) - r
        axe = np.stack([0 * k[..., 0], k[..., 1] >= k[..., 2], k[..., 1] < k[..., 2]], -1)
        n = np.where(loin > 1e-9, dehors / np.maximum(loin, 1e-9), axe) * np.where(q >= 0, 1, -1)
        return np.where(dist < marge, P + n * (marge - dist), P)

    def place(u, v):
        s = v * L - avant - .05 - dos / 2
        bas = np.maximum(np.abs(s) - dos / 2 - .012, 0)
        return np.stack([(u - .5) * w + .012 * np.sin(v * 5), np.clip(s, -dos / 2 - .02, dos / 2 + .02) * 1.15, marge + .01 - bas], -1)
    uu, vv = np.meshgrid(np.linspace(0, 1, 20), np.linspace(0, 1, 29))
    G = tombe(place(uu, vv), np.stack([uu * w, vv * L], -1), None, hors, 70, 5., .5, .45, 8)
    G[..., 2] = np.minimum(G[..., 2], marge + .006)
    raies = [(.045, .062), (.075, .115), (.128, .145)]
    bandes = raies + [(L - b, L - a) for a, b in raies]
    v, _ = crans(L, .024, 0, bandes)
    rang = np.array([next(("LinAmbre" if k % 3 == 1 else "Laine" for k, (a, b) in enumerate(bandes) if a - 1e-6 < c < b + 1e-6), "LaineIndigo") for c in (v[1:] + v[:-1]) / 2], object)
    us = np.linspace(0, 1, 24)
    F = relit(G, v / L, us)
    N = normales(F)
    X, S_ = np.meshgrid(us * w, v)
    descend = np.clip((np.abs(S_ - avant - .05 - dos / 2) - dos / 2) / .30, 0, 1)
    onde = np.sin(X * TAU / .235 + .9 + 1.6 * nuage(np.stack([X, S_, 0 * X], -1), 1.6, 5, 2) + (S_ > avant) * 1.4)
    F = F + N * (descend ** .8 * (.020 * (.5 + .5 * onde) + .012 * (.5 + .5 * nuage(np.stack([X, S_ * .5, 0 * X], -1), 5, 8, 2))))[..., None]
    F[..., 0] += -.014 * descend * np.sin(X / w * pi) + .010 * np.sin(S_ * 9) * descend      # il a été jeté là, pas rangé au cordeau
    F[..., 2] -= (.012 * np.sin(X / w * 4.2 + .4) * descend)
    N = normales(F)
    # Plié en deux dans sa largeur : la pliure à droite, les deux lisières décalées à gauche.
    cotes = []
    for i in range(len(us)):
        cotes.append(F[:, i] + N[:, i] * d)
    av = unit(F[:, -1] - F[:, -2])
    for a in np.linspace(.35, pi - .35, 4):
        cotes.append(F[:, -1] + N[:, -1] * cos(a) * d + av * sin(a) * d * 1.3)
    decal = unit(F[:, 0] - F[:, 1]) * .016
    for i in range(len(us) - 1, -1, -1):
        cotes.append(F[:, i] - N[:, i] * d + (decal * max(0, 1 - us[i] * 5)))
    D = np.stack(cotes, 1)
    D[..., :] += normales(D) * (.0018 * nuage(np.stack([np.broadcast_to(np.linspace(0, 1.2, D.shape[1]), D.shape[:2]), np.broadcast_to(v[:, None], D.shape[:2]), np.zeros(D.shape[:2])], -1), 7, 3, 2))[..., None]
    nappe(t, D, np.broadcast_to(rang[:, None], (len(v) - 1, D.shape[1] - 1)), ep, v=v, use=.12)
    for bout in (0, -1):
        rangee = D[bout]
        pas = np.concatenate([[0], np.cumsum(np.linalg.norm(rangee[1:] - rangee[:-1], axis=1))])
        q = np.arange(.006, pas[-1], .0155)
        base = np.stack([np.interp(q, pas, rangee[:, c]) for c in range(3)], 1)
        franges(t, base + vec(0, 0, .003), (0, 0, -1), .062, .0042, "LaineIndigo", 4, desordre=.22, rangs=4)
    return t


# -- au sol --------------------------------------------------------------------------------------
def Tapis():
    t = Toile("Tapis", 141)
    W, L, ep, fr = 3.10, 2.30, .012, .075
    w = W - 2 * fr
    u, v = np.linspace(0, 1, 63), np.linspace(0, 1, 49)
    u, v = (x - .055 * np.sin(x * TAU) for x in (u, v))      # plus serré vers les bords, qui ondulent
    U, V = np.meshgrid(u, v)
    x, y = (U - .5) * w, (V - .5) * L
    q = np.stack([x, y, 0 * x], -1)
    au_bord = np.minimum(w / 2 - np.abs(x), L / 2 - np.abs(y))
    x = x + .007 * nuage(q + 3, 1.6, 1, 2) * np.clip(1 - au_bord / .5, 0, 1)
    y = y + .010 * nuage(q + 9, 1.5, 2, 2) * np.clip(1 - au_bord / .5, 0, 1)
    haut = ep / 2 + .006 * np.maximum(0, nuage(q, 2.1, 7, 2)) * np.clip(1 - au_bord / .22, 0, 1) + .0035 * np.maximum(0, nuage(q * vec(1, 3, 1), 1.2, 9, 2) - .1)
    coin = np.clip(1 - np.hypot(w / 2 - (U - .5) * w, L / 2 + (V - .5) * L) / .34, 0, 1)
    haut = haut + .036 * coin ** 1.7
    G = np.stack([x - .012 * coin ** 2, y + .012 * coin ** 2, haut], -1)
    laine = .0016 * bruit(q, 34, 5)
    pas_use = .28 * np.exp(-((V - .32) / .16) ** 2) * (.6 + .4 * nuage(q, 2, 3, 2))    # on marche toujours au même endroit
    nappe(t, G, "Tapis", ep, u, v, use=np.clip(pas_use, 0, 1), sale=.25 * np.clip(1 - au_bord / .08, 0, 1), relief=laine, dos="Corde")
    for cote, c in ((-1, 0), (1, -1)):
        rang = G[:, c]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(rang[1:] - rang[:-1], axis=1))])
        q = np.arange(.010, s[-1], .0225)
        q = q[[not (cote > 0 and 31 < i < 34) for i in range(len(q))]]                 # deux mèches perdues
        base = np.stack([np.interp(q, s, rang[:, k]) for k in range(3)], 1)
        franges(t, base - vec(cote * .003, 0, 0), (cote, 0, 0), fr, .0048, "Lin", 4, sol=0., desordre=.3, rangs=5)
        tube(t, rang[::2] + vec(0, 0, .001), .0062, "Lin", 5, use=.3, sale=.2)           # chef tissé, d'où partent les nœuds
    return t


def TapisRond():
    t = Toile("TapisRond", 142)
    R, pas = .75, .0515
    tours_ = (R - pas / 2) / pas
    phi = [0.]
    while phi[-1] < tours_ * TAU:                               # pas constant le long de la corde
        phi.append(phi[-1] + .0125 / max(.03, phi[-1] / TAU * pas))
    a = np.array(phi)
    r = a / TAU * pas
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(r), (r[1:] + r[:-1]) / 2 * np.diff(a)))])
    c = np.stack([r * np.cos(a), r * np.sin(a)], 1) * (1 + .010 * nuage(np.stack([np.cos(a), np.sin(a), a * 0], 1), 1.4, 4, 2))[:, None]
    dehors = np.stack([np.cos(a), np.sin(a)], 1)
    fin = np.clip((s[-1] - s) / .12, .25, 1)
    bande = lambda k: np.where((np.abs(k - .30) < .045) | (np.abs(k - .655) < .03), "LaineIndigo", np.where(np.abs(k - .655) < .09, "LaineAmbre", "Laine"))
    b = np.linspace(-.5, pi + .5, 9)                                                         # une bande de laine roulée : un boudin rond, plus ou moins gonflé
    sillon = np.array([0, 0, .03, .05, .04, .05, .03, 0, 0])
    foule = np.exp(-((c[:, 0] * .55 + c[:, 1] * .84) / .20) ** 2)                            # on traverse toujours au même endroit : la tresse y est écrasée
    for k in range(3):
        f = s / .125 * TAU + k * TAU / 3
        lat, z = np.sin(f) * .0142 * fin, .0095 + .0042 * np.sin(2 * f) + .0012 * nuage(s[:, None], 9, k, 2)
        m = c + dehors * lat[:, None]
        rr = .0152 * (1 + .09 * nuage(s[:, None], 14, 7 + k, 2)) * fin ** .5
        froisse_ = 1 + .05 * nuage(np.stack([s, s * 0 + k, s * 0], 1), 55, 3, 2)
        A = np.stack([np.concatenate([m - dehors * (np.cos(x) * rr * froisse_)[:, None], ((z + np.sin(x) * rr * (.62 + q)) * (1 - .26 * foule))[:, None]], 1) for x, q in zip(b, sillon)], 1)
        A[..., 2] = np.maximum(A[..., 2], .0012)
        mat = np.repeat(bande((r[1:] + r[:-1]) / 2 / R), len(b) - 1)
        use = .10 + .30 * foule[:, None]
        grille(t, A, list(mat), np.stack([np.broadcast_to(b * .012, A.shape[:2]), np.broadcast_to(s[:, None], A.shape[:2])], -1), use, np.clip(np.array([.34, .16, .05, 0, 0, 0, .05, .16, .34]) + .20 * foule[:, None], 0, 1), envers=False)
        # Le duvet : des brins échappés, couchés en tous sens, plus rares là où l'on passe.
        alea = lambda u, v, *n: u + (v - u) * np.array([t.h() for _ in range(int(np.prod(n)))]).reshape(n)
        i = np.unique((len(a) * alea(0, 1, 1700)).astype(int))
        x = alea(.5, pi - .5, len(i))
        n_ = np.concatenate([-dehors[i] * np.cos(x)[:, None], np.sin(x)[:, None]], 1)
        o_ = np.concatenate([m[i] - dehors[i] * (np.cos(x) * rr[i])[:, None], ((z[i] + np.sin(x) * rr[i] * .62) * (1 - .26 * foule[i]))[:, None]], 1)
        va = unit(alea(-1, 1, len(i), 3) + n_ * .55)
        long_ = (alea(.005, .013, len(i)) * (1 - .6 * foule[i]))[:, None]
        cote_ = unit(np.cross(va, n_)) * .00035
        Q = np.stack([o_ - cote_, o_ + cote_, o_ + va * long_ * .6 + n_ * .0006 + cote_ * .8, o_ + va * long_ * .6 + n_ * .0006 - cote_ * .8, o_ + va * long_ - n_ * .0008], 1)
        Q[..., 2] = np.maximum(Q[..., 2], .001)
        F_ = (np.array([[0, 1, 2, 3], [3, 2, 4, -1]])[None] + np.arange(len(i))[:, None, None] * 5).reshape(-1, 4)
        F_[1::2, 3] = -1
        q_ = np.tile(np.array([[0, 0], [.001, 0], [.001, .008], [0, .008], [0, .012]]), (len(i), 1))
        t.pose(Q.reshape(-1, 3), F_, q_[np.where(F_ < 0, F_[:, :1], F_)], list(np.repeat(bande(r[i] / R), 2)), .35, 0.)
    tour(t, [(.026, .001), (.027, .009), (.021, .0165), (.010, .0195), (0, .020)], (.004, .002, 0), "Laine", 12, use=.35, ondule=.12)      # le nœud du départ
    n = 96
    g = np.arange(n) * TAU / n
    bord = np.interp(g, a[a > a[-1] - TAU] % TAU, r[a > a[-1] - TAU], period=TAU) - .004
    for z, dessus in ((0., False), (.0075, True)):
        t.couvercle(np.stack([np.cos(g) * bord, np.sin(g) * bord, g * 0 + z], 1), "Corde", dessus, 0, .7)
    t.peau(np.stack([np.stack([np.cos(g) * bord, np.sin(g) * bord, g * 0 + z], 1) for z in (0., .0075)]), "Corde", bouts=(False, False), sale=.5)
    return t


# -- aux fenêtres et aux murs --------------------------------------------------------------------
RING = .80 / 7                                                  # écart des anneaux, le même sur la tringle et le rideau
MUR = .09                                                       # de l'axe de la tringle au mur


def _gland(t, p, matiere="LinAmbre", h=.085, r=.014):
    """Gland de passementerie : tête nouée, jupe de mèches."""
    p = vec(p)
    tour(t, [(.002, 0), (r * .55, -.004), (r * .95, -.014), (r * .8, -.024), (r * .5, -.029), (r * .62, -.034), (r * .8, -.040)][::-1], p, matiere, 12, use=.4)
    a = np.arange(14) * TAU / 14
    base = p + np.stack([np.cos(a) * r * .62, np.sin(a) * r * .62, a * 0 - .034], 1)
    franges(t, base, np.stack([np.cos(a) * .14, np.sin(a) * .14, a * 0 - 1], 1), h - .034, .0032, matiere, 4, desordre=.08, noeud=False, rangs=3)
    for z in (-.029,):
        anneau(t, p + vec(0, 0, z), ((1, 0, 0), (0, 1, 0)), r * .62, .0018, "LinIndigo", 12, 5)
    return t


def _tige_brodee(t, place, trajet, large=.0026, haut=.0016, matiere="LinSauge", n=40):
    """Cordonnet couché le long d'un trajet [(x, y), …], cousu sur l'étoffe."""
    C = courbe(np.c_[np.asarray(trajet, float), np.zeros(len(trajet))], max(2, n // (len(trajet) - 1)))[:, :2]
    d = unit(np.gradient(C, axis=0))
    k = np.array([-1, -.55, 0, .55, 1.])
    X = C[:, None] + np.stack([-d[:, 1], d[:, 0]], 1)[:, None] * (k * large / 2)[None, :, None]
    P, N = place(X[..., 0], X[..., 1])
    return grille(t, (P + N * (haut * np.array([-.3, .75, 1, .75, -.3]))[None, :, None])[:, ::-1], matiere, use=.35)


def _rinceau(t, place, y0, y1, x=.051, pas=.135, onde_=.017):
    """Broderie de bordure : une tige de sauge qui serpente, ses feuilles par deux, une fleurette ou une étoile à chaque boucle."""
    n = max(2, int(round((y1 - y0) / pas)))
    pas = (y1 - y0) / n
    onde = lambda y: x + onde_ * np.sin((y - y0) / pas * pi)
    y = np.linspace(y0, y1, 4 * n + 1)
    _tige_brodee(t, place, np.c_[onde(y), y], .0042, .0022, "LinAmbre", n=160)
    for i in range(2 * n):
        yi = y0 + pas * (i + .5) / 2
        c = 1 if i % 2 else -1
        pente = np.arctan2(onde_ * pi / pas * np.cos((yi - y0) / pas * pi), 1)
        for m, (da, l) in enumerate(((.85, .050), (-.95, .040))):
            ou = lambda a_, b_, xi=onde(yi), yy=yi: place(a_ + xi, b_ + yy)
            branche(t, ou, pente + c * da * (1 if m == 0 else -1) * -1, l * t.h(.88, 1.12), .0175, .0026, "Lin" if (i + m) % 3 else "LinAmbre", 6)
    for i in range(n):
        yi, c = y0 + pas * (i + .5), 1 if i % 2 else -1
        ou = lambda a_, b_, xi=onde(yi) - .034 * c, yy=yi: place(a_ + xi, b_ + yy)
        if i % 3 == 1:
            etoile(t, ou, .0200, ("LinIndigo", "Lin"), .0026, 6)
        else:
            for k in range(5):
                branche(t, ou, TAU * k / 5 + .3, .0150, .0100, .0025, "LinIndigo", 5, .0018)
            branche(t, ou, .2, .0045, .0075, .0034, "LinAmbre", 4, -.0045)


def _pompons(t, G, bord, v, matieres=("LinAmbre", "Lin"), r=.0062):
    """Galon de pompons le long d'une lisière : une boule de laine tous les deux centimètres et demi, pendue à son fil."""
    P, N = sur(G, v, np.full(len(v), float(bord)))
    dedans, _ = sur(G, v, np.full(len(v), abs(bord - .01)))
    dehors = unit(P - dedans)
    for i, (q, o, m) in enumerate(zip(P, dehors, N)):
        a = q + o * .005 + vec(0, 0, -.0075)
        tube(t, courbe([q - o * .001, q + o * .0034 - vec(0, 0, .0004), q + o * .0048 - vec(0, 0, .0030), a - vec(0, 0, .002)], 3), .0008, matieres[0], 5, bouts=(False, False))
        k = r * t.h(.88, 1.12)
        R = repere(unit(vec(t.h(-.12, .12), t.h(-.12, .12), -1)), m)
        tour(t, [(k * .22, -k * .95), (k * .62, -k * .80), (k * .96, -k * .30), (k, k * .15), (k * .80, k * .62), (k * .30, k * .92), (0, k * .94)], a + vec(0, 0, -k * .8), matieres[i % 2], 10, R.T, use=.4, ondule=.16)
        d = unit(np.array([[t.h(-1, 1) for _ in range(3)] for _ in range(46)]))                 # la laine coupée : des mèches qui dépassent en tous sens
        c, cote = a + vec(0, 0, -k * .8), unit(np.cross(d, (.3, .8, .5))) * .00042
        bout_ = c + d * (k * np.array([t.h(1.10, 1.38) for _ in d]))[:, None] - vec(0, 0, .0006)
        t.pose(np.stack([c + d * k * .86 - cote, c + d * k * .86 + cote, bout_], 1).reshape(-1, 3), np.arange(len(d) * 3).reshape(-1, 3), np.tile([[0, 0], [.001, 0], [.0005, .003]], (len(d), 1, 1)), matieres[i % 2], .4, 0.)


def _serre(G, n, angle=.045):
    """Places de n colonnes le long d'une étoffe plissée : serrées où elle tourne, larges où elle file droit. Un pli reste rond de près."""
    d = G[:, 1:] - G[:, :-1]
    long, d = np.linalg.norm(d, axis=-1), unit(d)
    vire = np.arccos(np.clip((d[:, 1:] * d[:, :-1]).sum(-1), -1, 1))
    poids = long.mean(0) + angle * (np.pad(vire, ((0, 0), (1, 0))) + np.pad(vire, ((0, 0), (0, 1)))).mean(0) / 2
    s = np.concatenate([[0], np.cumsum(poids)])
    return np.interp(np.linspace(0, s[-1], n), s, np.linspace(0, 1, G.shape[1]))


def _au_vent(t, vent):
    """Broderies, points et pompons bougent avec l'étoffe qui les porte : même force de vent à même hauteur, même hasard, donc même instant."""
    for P, C in zip(t.P, t.C):
        C[:, 0], C[:, 2] = vent(P[:, 2]), t.C[0][0, 2]
    return t


def Rideau(tire=False):
    """Un pan de rideau doublé, à tête plissée : pris dans son embrasse, ou tiré, qui tombe droit. Le bord qui court sur la tringle est brodé."""
    t = Toile("RideauTire" if tire else "Rideau", 155 if tire else 151)
    large, haut, plis, tissu = .80, 2.05, 7, 1.72             # 1,72 m d'étoffe froncée sur 0,80
    tete, lien = .036, 1.22                                     # où commence l'étoffe, où passe l'embrasse
    H = haut - tete
    cx, lb = -.285, .150
    phase = 1.12 * pi                                           # le bord libre finit sur un pli tourné vers la pièce : on y voit la broderie
    pince = lambda k: (k - .06) / plis                          # le sommet de chaque pli pincé

    def place(u, v):
        s = (1 - v) * H                                         # v monte ; s descend depuis la tringle
        b = lien - tete
        f = np.where(s < b, np.clip(s / b, 0, 1) ** (1.35 + 1.5 * u), 1)
        sous = np.clip((s - b) / (H - b), 0, 1)
        l = lb + (.44 - lb) * sous ** .75
        if tire:
            f, l = np.clip(s / H, 0, 1), np.full_like(l, large * .97)
        centre = (0 if tire else cx - .005) + .035 * sous * (not tire)
        x0, x1 = (u - .5) * large, centre + (u - .5) * np.where(s < b, lb, l)
        x = x0 + (x1 - x0) * f
        larg = large + (np.where(s < b, lb, l) - large) * f
        if tire:
            x, larg = x0 * (1 - .03 * f), large * (1 - .03 * f)
        phi = TAU * plis * u + phase + (.9 * np.sin(u * 9 + 1) + 1.5 * nuage(np.stack([u * 5, s * .55, u * 0 + 2], -1), 1, 12, 2)) * np.clip(s * 2 - .15, 0, 1) * (1 - u ** 6)
        brin = tissu / plis
        a = .25 * np.sqrt(np.maximum(brin ** 2 - (larg / plis) ** 2, .0004)) * (.90 + .42 * bruit(np.stack([u * 6, s * .8, u * 0], -1), 1, 3))
        a = a * (1 - (0 if tire else .2) * np.exp(-((s - b) / .06) ** 2))
        a = a * (1 + .30 * np.sin(np.floor(u * plis + .25) * 2.4 + 1) * np.clip(s * 1.5, 0, 1))      # aucun pli n'a la profondeur de son voisin
        x = x + .078 * larg / plis * np.sin(2 * phi) + .009 * np.sin(phi * .37 + s * 3.1) * np.clip(s * 2, 0, 1) + .020 * nuage(np.stack([u * 4, s * 1.5, u * 0], -1), 1, 8, 2) * np.clip(s * 3, 0, 1)
        y = a * np.cos(phi) + .006 * np.sin(phi * 2.7 + s * 4) * np.clip(s * 1.5, 0, 1) + .014 * nuage(np.stack([u * 3, s * 2, u * 0 + 4], -1), 1, 6, 2) * np.clip(s * 3, 0, 1) - .008 * np.clip(s, 0, 1)
        # La tête : étoffe tendue entre les crochets, un pli pincé devant chacun ; il s'ouvre sous sa piqûre.
        tend = .010 - .040 * np.abs(np.cos((phi - pi) / 2)) ** 9 * (1 + .25 * np.cos((phi - pi) * 9))
        ouvre = np.clip((s - .070) / .13, 0, 1)
        y = tend + (y - tend) * ouvre * ouvre * (3 - 2 * ouvre)
        gonfle_ = np.exp(-((s - b + .13) / .10) ** 2)            # l'étoffe bouffe juste au-dessus du lien
        y = y * (1 + .25 * gonfle_ * (not tire))
        if not tire:                                            # et se tend en éventail de part et d'autre
            y = y + .0042 * np.sin(phi * 3 + (s - b) * 9) * np.exp(-np.abs(s - b) / .17) * np.clip(np.abs(s - b) / .03, 0, 1)
        return np.stack([x, np.minimum(y, MUR - .012), -tete - s], -1)
    nu, nv = plis * 14 + 1, 66
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
    G = place(u, v)
    s = (1 - v) * H
    tenus = (s < .072) | (np.abs(s - (lien - tete)) < .02) & (not tire)

    def mur(P):
        return np.stack([P[..., 0], np.minimum(P[..., 1], MUR - .006), P[..., 2]], -1)
    G = tombe(G, G, tenus, mur, 30, 1.5, .4, .5, 5)
    galons = [(.075, .083), (.095, .155), (.167, .175)]
    noeud = H - (lien - tete)                                   # rangs serrés là où l'embrasse étrangle l'étoffe
    vm, ov = crans(H, .034, .028, [(a + .03, b + .03) for a, b in galons] + [(noeud + .018 * i, noeud + .018 * (i + 1)) for i in range(-4, 11)] + [(H - .014 * (i + 1), H - .014 * i) for i in range(2, 8)])
    galons = galons[:3]
    un = _serre(relit(G, np.linspace(0, 1, 40), np.linspace(0, 1, plis * 60 + 1)), plis * 17 + 1)
    F = relit(G, vm / H, un)
    rang = np.array([next(("LinIndigo" if k != 1 else "Lin" for k, (a, b) in enumerate(galons) if a + .03 - 1e-6 < c < b + .03 + 1e-6), "LinSauge") for c in (vm[1:] + vm[:-1]) / 2], object)
    s = H - vm
    b = lien - tete
    q = np.stack(np.broadcast_arrays(un[None] * tissu, vm[:, None], 0. * vm[:, None]), -1)
    libre = np.clip(s / .15 - .4, 0, 1)[:, None]
    pli = (.0016 * froisse(q * vec(1, .55, 1), 7, 31, 5) + .0011 * froisse(q * vec(1, 2.2, 1), 9, 47, 6)) * libre
    sale = (.72 * np.clip(1 - vm / .19, 0, 1) ** 1.3 + .25 * np.exp(-((s - b) / .05) ** 2))[:, None] * (1 + .7 * nuage(q, 5, 21, 2))
    nappe(t, F, np.broadcast_to(rang[:, None], (len(vm) - 1, len(un) - 1)), np.where(ov, .0042, .0024)[:, None], un * tissu, vm, sale=np.clip(sale, 0, 1), relief=pli, dos="Lin")
    for k in range(8):                                          # crochets pris dans les anneaux de la tringle
        x = -large / 2 + RING * k
        p, _ = sur(F, [.985], [min(.998, max(.002, pince(k)))])
        anneau(t, (x, p[0][1] * .5, -.031), ((0, 1, 0), (0, 0, 1)), .0055, .0011, "Laiton", 8, 4, etire=.006)
        tube(t, courbe([(x, p[0][1] * .5, -.039), (p[0][0], p[0][1] * .8, -.046), p[0] + vec(0, 0, -.004)], 3), .0014, "Laiton", 5)
    for k in range(1, 8):                                       # chaque pli pincé est arrêté par quatre points et un bouton recouvert
        uk = min(.996, pince(k))
        p, n = (x[0] for x in sur(F, [1 - .066 / H], [uk]))
        tour(t, [(.0102, 0), (.0104, .0022), (.0078, .0050), (.0030, .0062), (0, .0058)], p - n * .001, "LinAmbre", 12, repere(n).T, use=.45)
        tube(t, [p + n * .0055 - vec(.002, 0, 0), p + n * .0062, p + n * .0055 + vec(.002, 0, 0)], .0007, "Lin", 4)
        e = np.linspace(-.010, .010, 5) / tissu * 2
        A, n2 = sur(F, np.full(4, 1 - .052 / H), np.clip(uk + e[:-1], 0, 1))
        B, _ = sur(F, np.full(4, 1 - .052 / H), np.clip(uk + e[:-1] + .6 * (e[1] - e[0]), 0, 1))
        tirets(t, A + n2 * .0016, B + n2 * .0016, n2, .0013, matiere="Lin")
    couture(t, F, [(1 - .030 / H, .004 + .992 * i / 60) for i in range(61)], .011, .58, .0022, large=.0011, matiere="Lin")     # ruflette
    couture(t, F, [(.0285 / H, .004 + .992 * i / 60) for i in range(61)], .013, .5, .0022, large=.0011, matiere="Lin")         # ourlet
    # La broderie court sur les douze derniers centimètres du bord libre, et une frise d'étoiles sur la bande claire.
    brode = lambda x_, y_: (lambda P, n: (P + n * .0027, n))(*sur(F, np.clip(np.asarray(y_) / H, 0, 1), np.clip(1 - np.asarray(x_) / tissu, 0, 1)))
    for y0, y1 in ((.245, noeud - .09), (noeud + .16, H - .17)) if not tire else ((.245, H - .17),):
        _rinceau(t, brode, y0, y1)
    for x_ in (.0115, .0165):
        couture(t, F, [(y_ / H, 1 - x_ / tissu) for y_ in np.linspace(.02, H - .03, 50)], .0105, .6, .0017, large=.0012, matiere="LinAmbre")
    for k in range(13):
        c = .075 + k * (tissu - .15) / 12
        ou = lambda a_, b_, c=c: brode(a_ + c, b_ + .155)
        if k % 2:
            etoile(t, ou, .021, ("LinIndigo", "LinAmbre"), .0019, 5)
        else:
            for m in range(3):
                branche(t, ou, (m - 1) * .95, .025, .0095, .0019, "LinSauge" if m != 1 else "LinIndigo", 5, .002)
            branche(t, ou, pi, .016, .003, .0016, "LinSauge", 4, 0)
    _pompons(t, F, 1, np.arange(.05, H - .10, .0265) / H if tire else np.array([y_ for y_ in np.arange(.05, H - .10, .0265) if abs(y_ - noeud) > .035]) / H)
    # Une pièce rapportée, un soir d'hiver : quelqu'un a déchiré ce rideau, quelqu'un d'autre l'a recousu.
    cu, cv, d = pince(4 if tire else 5) + .016, .33 if tire else .27, .036
    k, kv = (np.concatenate([[-1, -.965], np.linspace(-.92, .92, q), [.965, 1]]) for q in (25, 15))
    i, j = np.meshgrid(k, kv)
    A, n = sur(F, cv + (j * d + .0015 * np.sin(5 * i)) / H, cu + (i * d * .86 + .0012 * np.sin(4 * j + 1)) / tissu)
    bord = np.maximum(np.abs(i), np.abs(j))                       # le bord rentré fait bourrelet, l'étoffe plaque au milieu ; le chant redescend sous le tissu
    bombe = np.where(bord > .999, .0011, .0028 + .0011 * np.clip(bord, 0, .95) ** 8)
    grille(t, A + n * bombe[..., None], "LinIndigo", use=.25)
    le_long = np.linspace(-.93, .93, 12)
    bords = np.array([(m * c, i + .05 * c * (m > 1)) if couche else (i + .05 * c * (m > 1), m * c) for couche in (1, 0) for c in (-1, 1) for i in le_long for m in (.90, 1.06)])
    A, n = sur(F, cv + bords[:, 0] * d / H, cu + bords[:, 1] * d * .86 / tissu)
    tirets(t, A[::2] + n[::2] * .0036, A[1::2] + n[1::2] * .0016, n[::2], .0013, .0007, matiere="Lin")
    vent = lambda z: np.where(-tete - z < b, .22 * np.sin(pi * np.clip((-tete - z) / b, 0, 1)), np.clip((-tete - z - b) / (H - b), 0, 1))
    if tire:
        return _au_vent(t, vent)
    # L'embrasse : une corde passée deux fois autour du paquet, tenue par une patère au mur, et son gland.
    z = -lien
    paquet = F[np.argmin(np.abs(s - b))]
    c = (paquet.max(0) + paquet.min(0)) / 2
    rx, ry = (paquet.max(0) - paquet.min(0))[:2] / 2 + .006
    pat = vec(c[0] - .10, MUR - .022, z + .035)
    for m, dz in ((0, .0), (1, -.016)):
        a = np.linspace(pi * .62, pi * .62 + TAU * .94, 22)
        boucle = [(c[0] + cos(q) * rx, c[1] + sin(q) * ry, z + dz + .012 * cos(q + .6)) for q in a]
        corde(t, courbe([pat + vec(.002, 0, -.004 * m)] + boucle + [pat + vec(-.002, -.004, -.006 * m)], 2), .0068, "LinAmbre", 3, 13, 5)
    tour(t, [(.021, 0), (.021, .003), (.013, .007), (.007, .011), (.006, .020), (.009, .025), (.0125, .029), (.011, .034), (0, .036)], (pat[0], MUR, pat[2]), "Laiton", 14, tourne((1, 0, 0), pi / 2), use=.5)
    avant = vec(c[0] + rx * .45, c[1] - ry * .93, z - .016)
    corde(t, courbe([avant, avant + vec(.006, -.008, -.03), avant + vec(.008, -.008, -.075)], 5), .0042, "LinAmbre", 3, 16, 4)
    _gland(t, avant + vec(.008, -.008, -.072))
    return _au_vent(t, vent)


def RideauTire():
    return Rideau(True)


def RideauMiroir():
    return miroir(Rideau(), "RideauMiroir")


def Cantonniere():
    """Le voile court en haut des fenêtres de la rue : lin clair froncé sur une tringlette de laiton, et sa dentelle au fuseau, faite de vrais fils."""
    t = Toile("Cantonniere", 157)
    L, voile, tombe_, fronces = 1.30, .215, .012, 23
    onde = lambda x, d: np.minimum(.0035 + d * .05, tombe_) * np.sin(TAU * (x / L + .5) * fronces + 1.3 * np.sin(x * 7) + .8 * nuage(np.stack([x * 6, x * 0, x * 0], -1), 1, 5, 2)) + .006 * np.sin(x * 9 + 1) * np.clip(d * 4, 0, 1)

    def place(x, z):
        """Points et normales de l'étoffe, z compté vers le bas depuis la tringlette."""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        P = np.stack([x + .004 * np.sin(x * 40 + z * 9) * np.clip(z * 5, 0, 1), onde(x, np.maximum(z, 0)), -z], -1)
        e = .0008
        return P, unit(np.stack([(onde(x + e, np.maximum(z, 0)) - onde(x - e, np.maximum(z, 0))) / (2 * e), x * 0 - 1, x * 0], -1))
    x, z = np.linspace(-L / 2, L / 2, fronces * 12 + 1), np.array([-.020, -.0165, -.0120, -.0085, 0, .008, .0115, .03, .06, .09, .12, .15, .18, .2, voile - .004, voile])
    X, Z = np.meshgrid(x, z[::-1])
    G, _ = place(X, Z)
    G[..., 1] += np.where((Z < .0115) & (Z > -.0165), .0075 * np.sin(np.clip((Z + .0165) / .028, 0, 1) * pi), 0) * -1              # le fourreau passe devant la tringlette
    q = np.stack([X, Z, X * 0], -1)
    nappe(t, G, "Voile", .0012, relief=.0006 * froisse(q, 14, 9), sale=.15 * np.clip(-Z / .02, 0, 1), dos="Voile")
    for ligne in (-.0105, .0098, voile - .010):
        A, N = place(np.arange(-L / 2 + .006, L / 2 - .012, .011), ligne)
        B, _ = place(np.arange(-L / 2 + .006, L / 2 - .012, .011) + .006, ligne)
        tirets(t, A + N * (.0085 if ligne < .02 else .0012), B + N * (.0085 if ligne < .02 else .0012), N, .0010, .0006, "Lin")
    # La dentelle : treize éventails, chacun avec ses arcs, ses brides, ses picots et sa fleur au cœur.
    n, c = 13, L / 13
    fil = lambda X_, Z_, r_=.0010, ferme=False: tube(t, place(np.asarray(X_), voile - .001 + np.asarray(Z_))[0], r_, "Voile", 4, bouts=(False, False), ferme=ferme, use=0.)
    fil(np.linspace(-L / 2, L / 2, 131), np.zeros(131) + .0015, .0016)
    fil(np.linspace(-L / 2, L / 2, 131), .0085 + .0035 * np.abs(np.sin(np.linspace(0, n * 4 * pi, 131))), .0009)
    for i in range(n):
        x0 = -L / 2 + c * (i + .5)
        a = np.linspace(0, pi, 21)
        for rx, rz, e in ((.49, .070, .0015), (.455, .0635, .0009), (.30, .044, .0011)):
            fil(x0 - c * rx * np.cos(a), .012 + rz * np.sin(a), e)
        for k in range(1, 12):                                  # brides, de l'arc du cœur à l'arc du bord
            b = pi * k / 12
            fil(x0 - c * np.array([.30, .38, .455]) * np.cos(b), .012 + np.array([.044, .054, .0635]) * np.sin(b), .0008)
        for k in range(11):                                     # picots
            b = pi * (k + .5) / 11
            px, pz = x0 - c * .49 * np.cos(b), .012 + .070 * np.sin(b)
            g = np.linspace(0, TAU, 8)[:-1]
            fil(px - .0036 * np.cos(b) + .0036 * np.cos(g), pz + .0036 * np.sin(b) + .0036 * np.sin(g), .0007, True)
        for k in range(6):                                      # la fleur : six boucles autour d'un point plein
            b, g = TAU * k / 6, np.linspace(0, TAU, 10)[:-1]
            u_, v_ = .0085 + .0065 * np.cos(g), .0042 * np.sin(g)
            fil(x0 + u_ * np.cos(b) - v_ * np.sin(b), .034 + u_ * np.sin(b) + v_ * np.cos(b), .0009, True)
        P, N = place(x0, voile + .033)
        tour(t, [(.0030, 0), (.0024, .0012), (0, .0017)], P, "Voile", 8, repere(N).T, use=0.)
        for sx in (-1, 1):
            fil(x0 + sx * c * np.array([.30, .24, .165]), .012 + np.array([.004, .012, .020]), .0008)
    d = lambda z_: np.clip(-z_ / (voile + .08), 0, 1)
    _au_vent(t, lambda z_: .45 * d(z_) ** 1.3)
    tube(t, [(-L / 2 - .018, -.0005, 0), (0, -.0005, -.0012), (L / 2 + .018, -.0005, 0)], .0042, "Laiton", 10, use=.4)
    for s in (-1, 1):
        R = tourne((0, 1, 0), s * pi / 2)
        tour(t, [(.0042, 0), (.0070, .002), (.0078, .006), (.0060, .011), (.0025, .014), (0, .0145)], (s * (L / 2 + .016), -.0005, 0), "Laiton", 12, R, use=.5)
    return t


def _feuille_fer(t, p, direction, normale, long, large, ep=.003, matiere="Fer", creux=.22, retombe=.12, n=8):
    """Feuille de sauge forgée dans la tôle : nervure creusée, bord martelé, pointe qui retombe."""
    R = repere(direction, normale)
    s, k = np.linspace(0, 1, n + 1), np.linspace(-1, 1, 7)
    demi = np.maximum(np.interp(s, [0, .08, .35, .6, .85, 1], [.18, .45, 1, .88, .42, .03]) * large / 2, large * .01)
    X = np.outer(demi, k)
    Z = creux * np.abs(X) - retombe * long * s[:, None] ** 2 + .0009 * np.sin(s * 40)[:, None] * np.abs(k)
    G = vec(p) + X[..., None] * R[0] + (s * long)[:, None, None] * R[2] + Z[..., None] * R[1]
    return nappe(t, G[:, ::-1], matiere, ep, use=.3 + .3 * np.abs(k)[None], sale=np.where(np.abs(k) < .1, .5, .05)[None])


def Tringle():
    t = Toile("Tringle", 153)
    x = np.linspace(-.90, .90, 13)
    tube(t, np.stack([x, .0006 * np.sin(x * 9), .0012 * np.cos(x * 2.1) - .0012], 1), .011, "Fer", 12, use=.35)
    for c in (-1, 1):
        R = tourne((0, 1, 0), c * pi / 2)
        tour(t, [(.011, 0), (.017, .003), (.018, .009), (.012, .013), (.0105, .018), (.015, .023), (.0155, .029), (.008, .036), (0, .038)], (c * .895, 0, 0), "Fer", 14, R, use=.5)
        for k, (a, l, e) in enumerate(((0, .078, .036), (2.3, .052, .024), (-2.3, .052, .024))):
            d = unit(vec(c, -.0 + .25 * sin(a), .42 * sin(a) if k else .08))
            _feuille_fer(t, (c * .922, .0, 0), d, (0, -1, .2), l, e)
        # Support scellé : platine, bras, crosse qui porte la tringle, petite volute dessous.
        b = c * .80
        planche(t, (b, MUR - .003, -.075), (b, MUR - .003, .055), .034, .006, "Fer", (0, -1, 0), bout="Fer", use=.5)
        t.peau(np.stack([np.stack([b + np.cos(g) * r_, MUR + e_ + 0 * g, -.01 + np.sin(g) * r_ * 1.7], 1) for g in [np.arange(14) * TAU / 14] for r_, e_ in ((.046, .004), (.043, -.002), (.03, -.003))]), "Mortier", bouts=(False, False), sale=.2)
        for z in (-.060, .040):
            clou(t, (b, MUR - .007, z), (0, -1, 0), .0075)
        tube(t, courbe([(b, MUR - .004, -.020), (b, .050, -.024), (b, .018, -.022), (b, -.004, -.0165), (b, -.0165, -.004), (b, -.0165, .012), (b, -.022, .019)], 4), .0052, "Fer", 8, use=.45)
        tube(t, courbe([(b, MUR - .005, -.066), (b, .060, -.050), (b, .040, -.0265)], 4), .004, "Fer", 7)
        tube(t, spirale((b, .0595, -.0385), ((0, 1, 0), (0, 0, 1)), .002, .0085, 0, 8, 16), .0024, "Fer", 6)
    for cote in (-1, 1):                                         # deux rideaux de huit anneaux, axés à 0,50 du milieu
        for k in range(8):
            e = cote * .5 - .4 + RING * k
            anneau(t, (e, 0, -.0072), (unit(vec(t.h(-.12, .12), 1, 0)), (0, 0, 1)), .0200, .0021, "Laiton", 14, 5, use=.6)
    return t


def Tenture():
    t = Toile("Tenture", 161)
    W, H, patte, frange = 1.20, 1.60, .075, .085
    h = H - patte - frange - .012
    zt, yb = -.014 - patte, -.050                                # haut de l'étoffe, plan de la barre
    n = 7
    u, v = np.linspace(0, 1, 67), np.linspace(0, 1, 47)
    U, V = np.meshgrid(u, v)
    d = 1 - V                                                   # 0 en haut, 1 en bas
    feston = np.abs(np.sin(pi * (U * (n - 1) + .0)))
    souple = np.clip(d * 1.6, 0, 1)
    y = yb + .004 - .016 * np.sin(TAU * (U * 2.35 + .12 * np.sin(d * 3) + .08)) * souple - .007 * np.sin(TAU * (U * 5.2 + .2 * d)) * souple \
        - .010 * nuage(np.stack([U * 2, d * 1.2, 0 * U], -1), 1.2, 4, 2) * souple - .010 * feston * np.exp(-d * 14)
    z = zt - .013 * feston * np.exp(-d * 9) - d * h + .006 * np.sin(U * 7 + 1) * d
    x = (U - .5) * W * (1 - .012 * souple) + .008 * nuage(np.stack([U * 0, d * 2, 0 * U], -1), 1, 2, 2) * d
    coin = np.clip(1 - np.hypot((1 - U) * W, V * h) / .22, 0, 1)   # un coin rebique
    y = y - .030 * coin ** 1.5
    G = np.stack([x, np.minimum(y, -.008), z], -1)
    nappe(t, G, "Tenture", .0045, u, v, use=np.clip(.1 + .2 * coin, 0, 1), sale=.3 * np.clip(1 - V / .06, 0, 1), dos="Lin", alea=.5)
    for c in (0, -1):                                           # galons de lisière
        tube(t, G[::2, c] + vec(0, 0, 0), .0042, "LinAmbre", 5, use=.35)
    # La barre : chêne tourné, pommes en bouton de sauge ; deux crocs de fer la portent.
    R = tourne((0, 1, 0), pi / 2)
    L = W + .05
    zb, rb = -.014, .0125
    pomme = [(rb * .9, 0), (rb * 1.5, .004), (rb * 1.5, .009), (rb * .8, .013), (rb * 1.25, .022), (rb * 1.45, .032), (rb * 1.05, .046), (rb * .4, .057), (0, .060)]
    tour(t, [(rb, 0)] + [(rb * (1 + .03 * sin(i * 2.1)), L * i / 10) for i in range(1, 10)] + [(rb, L)], (-L / 2, yb, zb), "Chene", 12, R, use=.35)
    for c in (-1, 1):
        tour(t, pomme, (c * L / 2 - c * .002, yb, zb), "ChenePatine", 12, tourne((0, 1, 0), c * pi / 2), use=.5)
    for k in range(n):
        c = -W / 2 + .034 + (W - .068) * k / (n - 1)
        a = np.linspace(-.35, pi + .35, 9)
        boucle = [(yb - cos(q) * (rb + .0035), zb + sin(q) * (rb + .0035)) for q in a]
        p, _ = sur(G, [.985], [(c + W / 2) / W])
        p = p[0]
        prof = [(p[1] - .0045, p[2] - .012), (p[1] - .0045, p[2] + .012), ((p[1] + yb) / 2 - .005, zt + patte * .5)] + boucle + [((p[1] + yb) / 2 + .003, zt + patte * .5), (p[1] + .0040, p[2] + .012), (p[1] + .0040, p[2] - .012)]
        larg = np.array([-.026, -.0245, -.009, .009, .0245, .026])
        B = np.stack([np.stack([c + larg * (1 - .10 * sin(pi * i / (len(prof) - 1))) + t.h(-.001, .001), np.full(6, yy), np.full(6, zz)], 1) for i, (yy, zz) in enumerate(prof)])
        nappe(t, B[::-1], np.broadcast_to(np.array(["LinAmbre", "LinIndigo", "LinIndigo", "LinIndigo", "LinAmbre"], object), (len(prof) - 1, 5)), .003, use=.2)
        for s in (-1, 1):                                       # une croix de points tient chaque patte
            e = p[1] - .0062
            tirets(t, [(c - .009, e, p[2] - .006 * s)], [(c + .009, e, p[2] + .006 * s)], [(0, -1, 0)], .0024, .0012, "Lin")
    for c in (-.36, .36):
        planche(t, (c, -.003, -.060), (c, -.003, .0), .026, .006, "Fer", (0, -1, 0), bout="Fer", use=.5)
        clou(t, (c, -.007, -.050), (0, -1, 0), .007), clou(t, (c, -.007, -.008), (0, -1, 0), .007)
        tube(t, courbe([(c, -.005, -.030), (c, -.030, -.033), (c, yb, -.031), (c, yb - .0165, -.016), (c, yb - .019, -.002)], 4), .0042, "Fer", 7, use=.5)
    base = relit(G[:2], [0], np.linspace(.004, .996, 76))[0]
    base = base[[i not in (23, 51, 52) for i in range(len(base))]]
    franges(t, base + vec(0, 0, .004), (0, 0, -1), frange, .0046, "LinAmbre", 4, desordre=.12, rangs=5)
    return t


# -- coussins et petites étoffes ---------------------------------------------------------------------
def Coussin():
    t = Toile("Coussin", 171)
    w = .435
    S = gonfle(w, w, 32, .145, 150, None, 21)
    G = coud_gonfle(t, S, w, w, "LinIndigo", passepoil=("LinAmbre", .0038), pas=.0098)
    place = _place_sur(G[0], w, w)
    etoile(t, place, .125, ("LinAmbre", "Lin"), .0026)
    p, n = place(np.zeros(1), np.zeros(1))
    tour(t, [(.0115, -.002), (.0115, .0022), (.008, .004), (0, .0045)], p[0], "Lin", 12, repere(n[0], (0, 1, 0)).T, use=.4)
    for r, m, pas in ((.142, "LinSauge", .011), (.152, "Lin", .014)):          # deux cercles au point avant
        a = np.linspace(0, TAU, 60)
        couture(t, G[0], np.stack([.5 + np.sin(a) * r / w, .5 + np.cos(a) * r / w], 1), pas, .62, .0008, matiere=m, large=.0026, haut=.0013)
    for c in ((0, 0), (0, -1), (-1, 0), (-1, -1)):              # une houppe à chaque coin
        b = G[0][c]
        d = unit(b * vec(1, 1, 0))
        q = np.stack([b + vec(0, 0, .002)] * 7)
        a = np.linspace(-.5, .5, 7)
        franges(t, q, np.stack([d * cos(k) + vec(-d[1], d[0], 0) * sin(k) for k in a]) * 1., .042, .0026, "LinAmbre", 4, sol=.0004, desordre=.12, rangs=3)
    return t


def CoussinB():
    t = Toile("CoussinB", 172)
    w = .44
    S = gonfle(w, w, 32, .140, 150, _enfonce((.04, .06), .22, .105, (1, 1)), 29)
    G = coud_gonfle(t, S, w, w, "Laine", "LinSauge", passepoil=("LinSauge", .0036), pas=.0098)
    # Trois galons tissés, cousus en travers, et un bouton d'os à chaque croisement du milieu.
    for c, large, m in ((-.085, .030, "LinSauge"), (0., .016, "LinIndigo"), (.085, .030, "LinSauge")):
        vv = np.linspace(.012, .988, 44)
        k = np.array([-1, -.92, 0, .92, 1]) * large / 2
        P, N = sur(G[0], *np.broadcast_arrays(vv[:, None], .5 + (c + k)[None] / w))
        A = P + N * np.array([-.0005, .0016, .0019, .0016, -.0005])[None, :, None]
        grille(t, A, m, np.stack(np.broadcast_arrays(k[None], vv[:, None] * w), -1), .2)
        if large > .02:
            for e in (-.34, .34):
                couture(t, G[0], [(.02, .5 + (c + e * large) / w), (.98, .5 + (c + e * large) / w)], .012, .55, .0019, matiere="Lin", large=.0018)
    for y in (-.11, 0., .11):
        p, n = sur(G[0], [.5 + y / w], [.5])
        tour(t, [(.0115, 0), (.0135, .0018), (.0125, .0042), (.008, .0034), (0, .0032)], p[0] + n[0] * .0015, "Chene", 14, repere(n[0], (0, 1, 0)).T, use=.55)
    return t


def Torchon():
    t = Toile("Torchon", 181)
    w, h, yc = .46, .64, -.046
    place0 = lambda a, b: (np.hypot(a, b + .012), np.arctan2(a, b + .012))

    def place(u, v):
        a, b = (u - .5) * w, v * h
        r, al = place0(a, b)
        serre = .30 + .10 * np.clip(r / .6, 0, 1)
        x, z = r * np.sin(al * serre), -r * np.cos(al * serre) * .985
        y = yc + np.clip(r * .16, .004, .045) * np.sin(al * 6.6 + .7 + .5 * r) + .008 * nuage(np.stack([al * 2, r * 4, 0 * r], -1), 1, 4, 2)
        return np.stack([x + .01 * np.sin(r * 6), np.minimum(y, -.008), z - .030], -1)
    mur = lambda P: np.stack([P[..., 0], np.minimum(P[..., 1], -.006), P[..., 2]], -1)
    uu, vv = np.meshgrid(np.linspace(0, 1, 24), np.linspace(0, 1, 33))
    G = place(uu, vv)
    G = tombe(G, G, np.hypot((uu - .5) * w, vv * h) < .09, mur, 24, 1.2, .4, .4, 6)
    raies = [(.050, .058), (.066, .096), (.104, .112)]
    bandes = [(h - b, h - a) for a, b in raies] + raies
    v, ov = crans(h, .019, .012, bandes)
    u, ou = crans(w, .0165, .010)
    rang = np.array(["LinIndigo" if any(a - 1e-6 < c < b + 1e-6 for a, b in bandes) else "Lin" for c in (v[1:] + v[:-1]) / 2], object)
    F = relit(G, v / h, u / w)
    tache = np.exp(-(((u[None] / w - .68) / .09) ** 2 + ((v[:, None] / h - .58) / .06) ** 2)) * .55
    nappe(t, F[:, ::-1], np.broadcast_to(rang[:, None], (len(v) - 1, len(u) - 1)), np.where(ov[:, None] | ou[None, ::-1], .0036, .002), u[::-1], v, use=.1, sale=(tache + .15 * (v[:, None] > h * .9))[:, ::-1])
    p = F[0, len(u) // 2]
    # Le crochet : platine en feuille, tige qui avance et remonte, bouton au bout ; le torchon y pend par sa bride.
    _feuille_fer(t, (0, -.0045, -.052), (0, -.02, 1), (0, -1, 0), .084, .040, .003, creux=.05, retombe=0)
    clou(t, (0, -.007, -.022), (0, -1, 0), .0055), clou(t, (0, -.006, .018), (0, -1, 0), .005)
    tube(t, courbe([(0, -.005, -.006), (0, -.022, -.010), (0, yc + .004, -.017), (0, yc - .014, -.010), (0, yc - .018, .008)], 4), [.0045] * 9 + [.004] * 8, "Fer", 8, use=.5)
    tour(t, [(.003, -.004), (.0065, 0), (.0075, .005), (.005, .010), (0, .0115)], (0, yc - .018, .008), "Fer", 10, use=.7)
    tube(t, courbe([p + vec(-.012, .0, -.004), (-.005, yc, -.018), (0, yc, -.0115), (.005, yc, -.018), p + vec(.012, 0, -.004)], 4), .0022, "Lin", 6)
    return t


def Sac():
    t = Toile("Sac", 185)
    k = 56
    a = np.arange(k) * TAU / k
    z = np.array([0, .004, .016, .04, .075, .115, .155, .195, .235, .27, .30, .325, .345, .36])
    ax = np.interp(z, [0, .016, .06, .13, .22, .30, .36], [.140, .162, .182, .188, .172, .150, .142])
    ay = np.interp(z, [0, .016, .06, .13, .22, .30, .36], [.105, .126, .142, .148, .138, .124, .118])
    ex = np.interp(z, [0, .1, .36], [3.4, 2.7, 2.15])

    def anneau_(x, y, e, c, grossit=0.):
        q = (np.abs(np.cos(a)) ** e + np.abs(np.sin(a)) ** e) ** (-1 / e)
        return np.stack([np.cos(a) * q * (x + grossit), np.sin(a) * q * (y + grossit), a * 0 + c], 1)
    R = np.stack([anneau_(*q) for q in zip(ax, ay, ex, z)])
    d = unit(np.stack([np.cos(a), np.sin(a), 0 * a], 1))
    A, Z = np.broadcast_to(a, R.shape[:2]), np.broadcast_to(z[:, None], R.shape[:2])
    cyl = np.stack([np.cos(A) * .9, np.sin(A) * .9, Z * 11], -1)
    plisse = -.011 * np.maximum(0, 1 - np.abs(nuage(cyl, 1.6, 12, 3)) * 5) * np.clip(Z / .03, 0, 1) * np.clip((.34 - Z) / .1, 0, 1)      # creux des plis couchés
    froncé = .0055 * np.sin(A * 13 + 2.2 * np.sin(A * 2)) * np.clip((Z - .22) / .14, 0, 1)
    oreille = .030 * np.exp(-((Z - .012) / .018) ** 2) * (np.exp(-((np.cos(A) - .93) / .05) ** 2) * (np.abs(np.sin(A)) > .2) + np.exp(-((np.cos(A) + .93) / .05) ** 2) * (np.abs(np.sin(A)) > .2)) * .6
    bosse = .012 * nuage(cyl * vec(1, 1, .5), 1.1, 3, 2) * np.clip(Z / .05, 0, 1) * np.clip((.37 - Z) / .08, 0, 1)
    R = R + d[None] * (plisse + froncé + oreille + bosse)[..., None]
    R[..., 2] -= .010 * np.clip((Z - .2) / .1, 0, 1) * np.cos(A * 2 + .5)
    R[0, :, 2] = 0
    G = np.concatenate([R, R[:, :1]], 1)
    grille(t, G, "Lin", np.stack(np.broadcast_arrays(np.arange(k + 1) * TAU / k * .16, Z[:, :1]), -1), np.concatenate([np.clip(.15 + (bosse + oreille) * 14, 0, .6)] * 1 + [np.clip(.15 + (bosse + oreille) * 14, 0, .6)[:, :1]], 1),
           np.concatenate([np.clip(-plisse * 45 + .35 * (Z < .02), 0, .7)] + [np.clip(-plisse * 45 + .35 * (Z < .02), 0, .7)[:, :1]], 1), alea=.5)
    t.couvercle(R[0], "Lin", False, 0, .5)
    # Le bord roulé, plus haut derrière ; il retombe un peu devant.
    haut = R[-1]
    leve = .012 * np.sin(a) + .006 * nuage(np.stack([np.cos(a), np.sin(a), 0 * a], 1), 2.2, 8, 2)
    gros = 1 + .22 * nuage(np.stack([np.cos(a), np.sin(a), 0 * a + 3], 1), 3, 9, 2)
    prof = [(.001, -.016), (.016, -.018), (.027, -.010), (.030, .002), (.024, .013), (.013, .018), (.002, .014), (-.004, .004), (-.006, -.012), (-.008, -.05)]
    O = np.stack([haut + d * (o * gros)[:, None] + np.outer(c * gros + leve, (0, 0, 1)) for o, c in prof])
    t.peau(O, "Lin", bouts=(False, False), use=np.repeat([.1, .2, .4, .5, .5, .4, .3, .1, 0, 0], k), sale=np.repeat([.6, .4, 0, 0, 0, 0, 0, .1, .3, .4], k), alea=.5)
    # La farine : un tas, un creux là où l'on a puisé.
    f = np.linspace(1, 0, 11)
    c = haut.mean(0)
    Q = np.stack([c + (haut - c) * vec(1, 1, 0) * (.955 * q) for q in f])
    Q[..., 2] = .330 + .050 * (1 - f[:, None] ** 2) + .006 * nuage(Q, 14, 4, 3)
    trou = np.hypot(Q[..., 0] - .035, Q[..., 1] + .02)
    Q[..., 2] -= .040 * np.exp(-(trou / .045) ** 2) * (f[:, None] < .95) - .010 * np.exp(-((trou - .075) / .02) ** 2)
    t.peau(Q, "Enduit", bouts=(False, False), use=.5, sale=0., alea=.95)
    # La main de bois, piquée dedans.
    p, dd = vec(.045, -.012, .342), unit(vec(.34, .42, .84))
    M = repere(dd, (0, 1, 0)).T
    tour(t, [(.012, -.012), (.026, -.004), (.031, .012), (.030, .034), (.027, .034), (.027, .014), (.020, .002), (0, 0)], p, "Chene", 18, M @ tourne((1, 0, 0), pi), use=.4)
    tour(t, [(.011, .006), (.0085, .02), (.0095, .06), (.0115, .095), (.0105, .116), (.006, .124), (0, .126)], p, "Chene", 12, M, use=.55)
    # Marque de la maison au pochoir, couture de côté, et la ficelle qui fermait le sac.
    place = lambda x, y: sur(G, np.interp(.185 + y, z, np.linspace(0, 1, len(z))), .75 + x / (TAU * .165))
    for q in range(8):
        branche(t, place, q * pi / 4, .060 if q % 2 == 0 else .040, .014 if q % 2 == 0 else .011, .0007, "LinIndigo", 5, .006, use=.5, bas=.0012)
    for u in (.0, .5):
        couture(t, G, [(.06, u + .004), (.97, u + .004)], .016, .6, .0004, matiere="Corde", large=.0035, haut=.0016)
    q = [sur(G, [.86], [(.60 + .30 * s) % 1])[0][0] + sur(G, [.86], [(.60 + .30 * s) % 1])[1][0] * .003 for s in np.linspace(0, 1, 9)]
    b = q[-1]
    corde(t, courbe(q + [b + vec(.008, -.012, -.03), b + vec(.012, -.014, -.075), b + vec(.006, -.016, -.11)], 4), .0032, "Corde", 3, 30, 4)
    return t.volume((0, 0, .19), (.35, .28, .38))


# -- le feu ----------------------------------------------------------------------------------------------
def _flamme(t, p, h=.046, r=.0085):
    """Langue de feu, pleine en bas, effilée, un peu penchée."""
    p = vec(p)
    s = np.array([0, .06, .16, .28, .42, .58, .74, .88, 1.])
    m = np.array([.25, .68, .95, 1., .84, .58, .33, .14, .01]) * r
    a = np.arange(10) * TAU / 10
    pen = vec(t.h(-1, 1), t.h(-1, 1), 0) * .0022
    A = np.stack([p + pen * (q ** 2 * 1.5) + np.stack([np.cos(a) * k, np.sin(a) * k * .92, a * 0 + q * h], 1) for q, k in zip(s, m)])
    return t.peau(A, "Flamme", bouts=(True, False), use=0.)


def chandelle(t, p, h=.16, r=.021, coulures=5, feu=True, flaque=0., cotes=18, penche=0., cote=None):
    """Bougie de cire : bord fondu plus bas d'un côté, cuvette, larmes figées en plusieurs couches, mèche noire recourbée, flamme. Rend le cœur de la flamme."""
    p = vec(p)
    a = np.arange(cotes) * TAU / cotes
    cote = t.h(0, TAU) if cote is None else cote
    g = int(t.h(0, 1e6))
    bas = .5 + .5 * np.cos(a - cote)
    prof = [(1.05, 0, 0), (1.02, .04, 0), (1, .3, 0), (1, .62, 0), (1.01, .88, .3), (1.03, .965, .8), (.96, 1., 1), (.84, .995, 1), (.66, .972, .6), (.30, .958, .1), (.0, .955, 0)]
    A = []
    for k, c, f in prof:
        ray = r * k * (1 + (.035 * nuage(np.stack([np.cos(a), np.sin(a), a * 0 + c * h * 20], 1), 1.3, g, 2) if k else 0))
        z = c * h if c < .5 else h * .5 + (c - .5) * h
        A.append(p + np.stack([np.cos(a) * ray, np.sin(a) * ray, z - f * r * .42 * bas], 1))
    A = np.array(A)
    A[..., 0] += penche * ((A[..., 2] - p[2]) / h) ** 2 * r
    t.peau(A, "Cire", bouts=(True, False), use=0.)
    for i in range(coulures):
        q = cote + (t.h(-.7, .7) if i < coulures - 2 else t.h(0, TAU))
        l = min(h * .96, h * t.h(.25, .95))
        e = r * t.h(.13, .22)
        haut = h - r * .42 * (.5 + .5 * cos(q - cote)) - .001
        s = np.array([0, .1, .35, .7, .9, .98, 1.])
        R_ = r + e * .15
        L = [p + vec(cos(q + .10 * sin(5 * k)) * (R_ - (r * .12 if k == 0 else 0)) + penche * ((haut - l * k) / h) ** 2 * r, sin(q + .10 * sin(5 * k)) * (R_ - (r * .12 if k == 0 else 0)), haut - l * k) for k in s]
        tube(t, L, np.array([.6, .9, .75, .85, 1.35, 1.1, .4]) * e, "Cire", 7, use=0.)
    if flaque:
        b = 1 + .22 * nuage(np.stack([np.cos(a), np.sin(a), a * 0], 1), 1.7, g + 3, 2)
        t.peau(np.stack([p + np.stack([np.cos(a) * b * k, np.sin(a) * b * k, a * 0 + c], 1) for k, c in ((flaque, 0), (flaque * .98, .0018), (flaque * .85, .0036), (r * 1.15, .0052), (r * 1.0, .011))]), "Cire", bouts=(False, False), use=0.)
    c = p + vec(penche * r, 0, h * .955)
    meche = courbe([c - vec(0, 0, .003), c + vec(.0004, 0, .006), c + vec(.0022, .001, .0115)], 3)
    tube(t, meche, [.0013] * (len(meche) - 2) + [.0016, .0011], "Suie", 5, use=.2)
    if feu:
        _flamme(t, c + vec(.0008, .0004, .0035), min(.05, .03 + r * .9), .0055 + r * .17)
    return c + vec(0, 0, .024)


def _hexa(r, z, m=1):
    c = np.stack([np.cos(np.arange(7) * pi / 3), np.sin(np.arange(7) * pi / 3)], 1) * r
    s = np.arange(m) / m
    q = np.concatenate([c[i] + (c[i + 1] - c[i]) * s[:, None] for i in range(6)])
    return np.concatenate([q, np.full((len(q), 1), float(z))], 1)


def _pan_ajoure(t, coin, k, b0, b1, trou, matiere="Cuivre", ep=.0016, n=24):
    """Pan de tôle découpé. `coin(b)` : rayon et hauteur de l'arêtier. `trou` : contour (a, b) dans le pan, a de -1 à 1."""
    a0, a1 = k * pi / 3, (k + 1) * pi / 3

    def place(a, b):
        r, z = coin(b)
        p, q = np.stack([np.cos(a0) * r, np.sin(a0) * r, z], -1), np.stack([np.cos(a1) * r, np.sin(a1) * r, z], -1)
        return p + (q - p) * ((a + 1) / 2)[..., None]
    T = np.asarray(trou, float)
    c = T.mean(0)
    w = np.arctan2((T[:, 1] - c[1]) / (b1 - b0) * 2, T[:, 0] - c[0])
    # Le cadre du pan, parcouru au même rythme que le trou.
    m = len(T) // 4
    s = np.linspace(-1, 1, m + 1)[:-1]
    cadre = np.concatenate([np.stack([s, 0 * s + b1], 1), np.stack([0 * s + 1, b1 + (b0 - b1) * (s + 1) / 2], 1), np.stack([-s, 0 * s + b0], 1), np.stack([0 * s - 1, b0 + (b1 - b0) * (s + 1) / 2], 1)])
    cw = np.arctan2((cadre[:, 1] - c[1]) / (b1 - b0) * 2, cadre[:, 0] - c[0])
    dep = np.argmin(np.abs(np.angle(np.exp(1j * (w - cw[0])))))
    T = np.roll(T, -dep, 0)
    if np.angle(np.exp(1j * (np.arctan2((T[1, 1] - c[1]) / (b1 - b0) * 2, T[1, 0] - c[0]) - cw[0]))) * np.angle(np.exp(1j * (cw[1] - cw[0]))) < 0:
        T = np.concatenate([T[:1], T[:0:-1]])
    milieu = cadre * .45 + T * .55
    P = [place(x[:, 0], x[:, 1]) for x in (cadre, milieu, T)]
    axe = unit(vec(cos((a0 + a1) / 2), sin((a0 + a1) / 2), .9))
    r = len(T)
    E, D = [p for p in P], [p - axe * ep for p in P]
    anneaux = np.stack([D[0], D[1], D[2], E[2] * 1., E[1], E[0]])
    i, j = np.arange(r), (np.arange(r) + 1) % r
    f = np.concatenate([np.stack([q * r + i, q * r + j, (q + 1) * r + j, (q + 1) * r + i], 1) for q in range(5)])
    Q = anneaux.reshape(-1, 3)
    v = np.cross(Q[f[-1, 1]] - Q[f[-1, 0]], Q[f[-1, 2]] - Q[f[-1, 0]])
    if np.dot(v, axe) < 0:
        f = f[:, ::-1]
    u = repere(axe)
    uv = Q @ u[:2].T
    use = np.repeat([0, 0, .2, .75, .2, .3], r)
    vert = np.clip(.10 + 1.1 * nuage(Q, 30, 8, 3) + .5 * np.clip((.055 - np.hypot(Q[:, 0], Q[:, 1])) / .02, 0, 1), 0, .75)
    return t.pose(Q, f, uv[f], matiere, use, np.maximum(vert, np.repeat([.7, .7, .5, 0, 0, 0], r)), .5)


def _corps_lanterne(t, pose):
    """La lanterne de quai, anneau en haut à z = 0. `pose` : des pieds et une anse à la place du pendentif et de l'anneau."""
    H = lambda r, z, m=1: _hexa(r, z, m)
    # Chapeau de cuivre : pans relevés au bord, une feuille de sauge découpée dans chacun, arêtiers soudés.
    zh, zb = -.118, -.186
    prof = lambda b: (.040 + .0790 * np.asarray(b) ** 1.25, zh + (zb - zh) * np.asarray(b) ** .72)
    s = np.linspace(0, 1, 13)[:-1]
    demi = lambda q: np.sin(np.clip(q, 0, 1) ** .8 * pi) ** .85 * .30
    feuille_ = np.concatenate([np.stack([demi(s), .24 + .56 * s], 1), np.stack([-demi(1 - s), .24 + .56 * (1 - s)], 1)])
    for k in range(6):
        _pan_ajoure(t, prof, k, 0., 1., feuille_)
        b = np.linspace(0, 1, 8)
        r, z = prof(b)
        L = np.stack([np.cos(k * pi / 3) * r, np.sin(k * pi / 3) * r, z + .0005], 1)
        tube(t, np.concatenate([L, L[-1:] + vec(cos(k * pi / 3) * .0015, sin(k * pi / 3) * .0015, .006)]), [.0028] * 7 + [.0032, .0024], "Cuivre", 6, use=.65)
        a = (k + .5) * pi / 3                                    # nervure de la feuille : un fil laissé dans la découpe
        q0, q1 = prof(.22), prof(.82)
        tube(t, [(cos(a) * q[0] * .866, sin(a) * q[0] * .866, q[1] - .001) for q in (q0, prof(.5), q1)], .0011, "Cuivre", 5, use=.5)
    t.peau(np.stack([H(.1165, zb - .0062), H(.1190, zb - .0062), H(.1195, zb - .0005), H(.1165, zb + .0005)]), "Cuivre", bouts=(False, False), use=.6)
    # Lanterneau ajouré : huit colonnettes sous une calotte, la fumée sort par là.
    tour(t, [(.0455, 0), (.0455, .005), (.040, .007), (.030, .006), (0, .0055)], (0, 0, zh - .002), "Cuivre", 24, use=.5, sale=.2)
    for k in range(8):
        a = (k + .5) * TAU / 8
        tube(t, [(cos(a) * .034, sin(a) * .034, zh + .003), (cos(a) * .036, sin(a) * .036, zh + .012), (cos(a) * .034, sin(a) * .034, zh + .021)], [.0026, .0019, .0026], "Cuivre", 6, use=.4, sale=.4)
    tour(t, [(.0, .0), (.030, .0005), (.043, .001), (.0445, .004), (.040, .008), (.031, .0135), (.019, .0175), (.0095, .0200), (.0075, .0235), (.0105, .0265), (.0105, .0295), (.006, .033), (0, .034)], (0, 0, zh + .019), "Cuivre", 24, use=.45)
    if not pose:
        zo = zh + .053
        anneau(t, (0, 0, zo + .0075), ((1, 0, 0), (0, 0, 1)), .0085, .0028, "Fer", 14, 7, use=.5)
        anneau(t, (0, 0, -.0285), ((0, 1, 0), (0, 0, 1)), .0245, .0040, "Fer", 26, 8, use=.6)
    # Cadres de fer du haut et du bas, et la cage.
    zg0, zg1 = -.390, -.196
    rg0, rg1 = .0820, .0905
    cadre = lambda r, z, h, e: t.peau(np.stack([H(r - e, z), H(r, z), H(r + .0015, z + h * .5), H(r, z + h), H(r - e, z + h), H(r - e, z)]), "Fer", bouts=(False, False), use=.45, sale=.25)
    cadre(rg1 + .007, zg1 - .003, .010, .013), cadre(rg0 + .008, zg0 - .004, .010, .013)
    coins = [(cos(k * pi / 3), sin(k * pi / 3)) for k in range(6)]
    for k, (c, s_) in enumerate(coins):
        R_ = lambda r: (c * r, s_ * r)
        tube(t, [(*R_(rg0 + .002), zg0), (*R_(rg1 + .002), zg1)], .0038, "Fer", 7, use=.4)
        z = np.linspace(0, 1, 8)                                # barreau de la cage, forgé, qui s'écarte du verre
        r = .1055 + .0075 * np.sin(z * pi)
        L = np.stack([c * r, s_ * r, -.396 + z * .210], 1)
        tube(t, L, .0042 + .0008 * np.cos(z * 7), "Fer", 7, use=.5)
        tour(t, [(.0052, -.004), (.0068, -.002), (.0068, .002), (.0052, .004)], (c * .113, s_ * .113, -.291), "Laiton", 8, use=.6)
        tube(t, [(*R_(rg1 + .004), zg1 + .001), (*R_(.106), zg1 + .003)], .003, "Fer", 6)     # du cadre au barreau
    ceinture = _hexa(.1125, -.291, 3)
    tube(t, ceinture, .0024, "Fer", 6, ferme=True, use=.5)
    # Six verres minces ; la suie monte vers le chapeau, plus noire d'un côté.
    z = np.linspace(0, 1, 9)
    for k in range(6):
        p, q = vec(*coins[k], 0), vec(*coins[(k + 1) % 6], 0)
        x = np.linspace(.035, .965, 5)
        G = np.stack([(p + (q - p) * x[:, None]) * ((rg0 + (rg1 - rg0) * c) * .985) + vec(0, 0, zg0 + .002 + (zg1 - zg0 - .001) * c) for c in z])
        suie = np.clip((z[:, None] - .40) / .55, 0, 1) ** 1.3 * (1.15 + .9 * nuage(G, 26, 6, 2)) * (1 if k != 4 else .7) + .10 * np.clip(.12 - z[:, None], 0, 1) * 5
        halo = .10 + .9 * np.exp(-((x[None, :] - .5) / .40) ** 2 - ((G[..., 2] + .262) / .052) ** 2)                 # la flamme se lit dans le verre, à sa hauteur
        nappe(t, G, "VerreLanterne", .0018, use=halo, sale=np.clip(suie, 0, 1))
        m = (k + .5) * pi / 3                                    # deux petites crosses dans le haut de chaque vitre
        d = vec(-sin(m), cos(m), 0)
        rr = (rg1 - .002) * .866 + .0045
        for e in (-1, 1):
            o = vec(cos(m) * rr, sin(m) * rr, zg1 - .0155) + d * e * .0165
            V = spirale(o, (d * e, (0, 0, 1)), .0020, .0115, 1.9, 7.85, 15)
            tube(t, V, np.linspace(.0011, .0021, 15), "Fer", 5, use=.45)
        tube(t, [(cos(m) * rr + d[0] * e, sin(m) * rr + d[1] * e, zg1 - .004) for e in (-.0295, .0295)], .0022, "Fer", 5)
    # La porte, devant : deux gonds, un loquet en goutte.
    for z_ in (-.355, -.232):
        r = np.interp(z_, [zg0, zg1], [rg0, rg1]) + .0055
        tube(t, [(-.5 * r, -.866 * r, z_ - .009), (-.5 * r, -.866 * r, z_ + .009)], .0042, "Laiton", 8, use=.6)
    r = np.interp(-.305, [zg0, zg1], [rg0, rg1]) + .006
    tour(t, [(.0025, 0), (.0055, .003), (.006, .007), (.0035, .011), (0, .012)], (.5 * r - .006, -.866 * r + .002, -.305), "Laiton", 10, tourne((1, 0, 0), pi / 2), use=.8)
    tube(t, [(.5 * r - .012, -.866 * r - .002, -.305), (.5 * r + .008, -.866 * r - .002, -.305)], .0019, "Laiton", 6, use=.7)
    # Le fond mouluré, la coupelle et la bougie.
    t.peau(np.stack([H(.046, -.428), H(.060, -.424), H(.078, -.4165), H(.098, -.4115), H(.109, -.4075), H(.1120, -.4030), H(.1120, -.3985), H(.108, -.3960), H(.07, -.3955), H(.01, -.3955)]), "Fer", bouts=(True, True), bout="Fer", use=np.repeat([.2, .2, .3, .3, .5, .7, .7, .4, .1, 0], 6), sale=np.repeat([.1, .2, .3, .2, .1, 0, 0, .3, .5, .5], 6))
    tour(t, [(.030, 0), (.038, .004), (.0405, .010), (.0385, .0105), (.035, .005), (.0245, .0045), (.0235, .020), (.0212, .020), (.0212, .006), (0, .006)], (0, 0, -.3965), "Laiton", 24, use=.5, sale=.2)
    f = chandelle(t, (0, 0, -.3905), .092, .0195, 5, flaque=.0245)
    for k in range(6):                                           # rivets du fond
        a = (k + .5) * pi / 3
        clou(t, (cos(a) * .0965, sin(a) * .0965, -.4012), (cos(a), sin(a), 0), .004, "Laiton")
    t.ancre("flamme", f)
    return t


def Lanterne():
    t = _corps_lanterne(Toile("Lanterne", 201), False)
    tour(t, [(0, -.0325), (.0035, -.0315), (.0062, -.0265), (.0055, -.021), (.0032, -.018), (.0058, -.015), (.0135, -.0115), (.0165, -.007), (.013, -.002), (.022, .0005), (.022, .003)], (0, 0, -.4272), "Cuivre", 16, use=.6)
    return t


def LanternePosee():
    c = _corps_lanterne(Toile("LanternePosee", 205), True)
    for k in range(6):                                          # six pieds en goutte sous les angles
        a = k * pi / 3
        tour(c, [(.0045, 0), (.0095, .0035), (.0105, .009), (.006, .015), (.0085, .019), (.0085, .030)], (cos(a) * .084, sin(a) * .084, -.4405), "Fer", 12, use=.5)
    # L'anse : deux oreilles sur la calotte, un demi-cercle, une poignée de hêtre tourné.
    for e in (-1, 1):
        anneau(c, (e * .0475, 0, -.0955), ((1, 0, 0), (0, 0, 1)), .0055, .0020, "Fer", 10, 5)
    a = np.linspace(-.16, pi + .16, 21)
    L = np.stack([np.cos(a) * .0570, 0 * a + .0, -.0870 + np.sin(a) * .0650], 1)
    L = np.concatenate([[(.0475, 0, -.0955 + .004)], L, [(-.0475, 0, -.0955 + .004)]])
    tube(c, L, .0026, "Fer", 7, use=.5)
    tour(c, [(.0045, -.030), (.0075, -.026), (.0068, -.018), (.0082, 0), (.0068, .018), (.0075, .026), (.0045, .030)], (0, 0, -.0228), "Chene", 12, tourne((0, 1, 0), pi / 2), use=.7)
    t = Toile("LanternePosee", 205)
    bas = (0, 0, .4405)
    t.coud(c, a=bas)
    for n, (p, l) in c.ancres.items():
        t.ancre(n, vec(p) + vec(bas), l)
    return t


def _etoile_fer(t, c, r, h, matiere="Laiton", axes=((1, 0, 0), (0, 1, 0), (0, 0, 1)), court=.62, valle=.17):
    """Étoile de compas massive : huit pointes à arête vive, deux faces."""
    A = np.asarray(axes, float)
    a = np.arange(16) * TAU / 16
    ray = np.where(np.arange(16) % 2, r * valle / .7, np.where(np.arange(16) % 4 == 0, r, r * court))
    P = np.concatenate([np.stack([np.cos(a) * ray, np.sin(a) * ray, 0 * a + h * .12], 1), np.stack([np.cos(a) * ray, np.sin(a) * ray, 0 * a - h * .12], 1), [[0, 0, h / 2], [0, 0, -h / 2]]])
    i, j = np.arange(16), (np.arange(16) + 1) % 16
    F = np.concatenate([np.stack([i, j, 0 * i + 32, 0 * i - 1], 1), np.stack([j + 16, i + 16, 0 * i + 33, 0 * i - 1], 1), np.stack([i, i + 16, j + 16, j], 1)])
    Q = vec(c) + P @ A
    return t.pose(Q, F, P[np.where(F < 0, F[:, :1], F)][..., :2], matiere, np.concatenate([np.where(np.arange(32) % 2, .15, .75), [.6, .6]]), 0., lisse=False)


def Applique():
    t = Toile("Applique", 211)
    # Platine en écu, clouée ; l'étoile de la maison au milieu.
    demi = np.array([.004, .016, .024, .027, .022, .020, .024, .027, .024, .016, .004])
    zs = np.array([-.172, -.160, -.138, -.10, -.06, 0, .05, .085, .112, .130, .142])
    X = np.outer(demi, np.linspace(-1, 1, 5))
    G = np.stack([X, -.0042 - .0012 * (1 - np.linspace(-1, 1, 5)[None] ** 2) * np.ones((11, 1)), np.repeat(zs[:, None], 5, 1)], -1)
    nappe(t, G, "Fer", .0075, use=.25 + .35 * np.abs(np.linspace(-1, 1, 5))[None], sale=.15)
    for z in (-.128, .088):
        clou(t, (0, -.009, z), (0, -1, 0), .0095)
    _etoile_fer(t, (0, -.0105, .038), .024, .007, "Laiton", ((1, 0, 0), (0, 0, 1), (0, -1, 0)))
    # Le bras : carré de fer étiré qui monte, avance et finit en crosse ; le crochet est au bout.
    bras = courbe([(0, -.006, -.010), (0, -.06, .006), (0, -.16, .024), (0, -.27, .030), (0, -.37, .022), (0, -.425, .030), (0, -.452, .058)], 5)
    n = len(bras)
    tube(t, bras, np.linspace(1.15, .72, n), "Fer", plat=(.013, .013), use=.5, haut=(1, 0, 0), torsion=0.)
    bout = spirale((0, -.4405, .0665), ((0, -1, 0), (0, 0, 1)), .0045, .0155, TAU + pi * 1.12, -.58, 24)[::-1]
    tube(t, bout, np.linspace(.0046, .0030, 24), "Fer", 8, use=.5)
    tour(t, [(0, -.007), (.005, -.005), (.007, 0), (.005, .005), (0, .007)], bout[-1], "Fer", 10, use=.6)
    # Torsade au milieu du bras, deux colliers.
    for y in (-.145, -.235):
        z = np.interp(-y, -bras[::-1, 1][::-1], bras[:, 2])
        tube(t, [(0, y - .005, z), (0, y + .005, z)], .0112, "Laiton", 10, use=.65)
    tube(t, [(0, -.272, .0265), (0, -.284, .0265)], .0125, "Laiton", 12, use=.65)      # la jambe est serrée contre le bras
    for k in range(3):
        L = [(cos(q * 9 + k * TAU / 3) * .0075, -.150 - .08 * q, np.interp(.150 + .08 * q, -bras[:, 1], bras[:, 2]) + sin(q * 9 + k * TAU / 3) * .0075) for q in np.linspace(0, 1, 15)]
        tube(t, L, .0038, "Fer", 6, use=.55)
    # Grande volute dessous, qui porte ; une feuille de sauge forgée part de la jonction.
    jambe = courbe([(0, -.008, -.150), (0, -.040, -.128), (0, -.100, -.072), (0, -.175, -.026), (0, -.250, .014), (0, -.300, .0255)], 6)
    tube(t, jambe, np.linspace(1., .7, len(jambe)), "Fer", plat=(.012, .008), use=.45, haut=(1, 0, 0))
    g = spirale((0, -.060, -.043), ((0, -1, 0), (0, 0, 1)), .0055, .045, -8.3, -.90, 38)      # elle vient mourir le long de la jambe
    g = np.concatenate([g, [g[-1] + vec(0, -.016, .0105), g[-1] + vec(0, -.034, .0235)]])
    tube(t, g, np.concatenate([np.linspace(.0034, .0056, 38), [.0050, .0030]]), "Fer", 8, use=.45)
    q = g[-3] + vec(0, 0, -.003)                                 # collier qui serre les deux fers
    tube(t, [q - vec(0, .004, -.003), q + vec(0, .004, -.003)], .0118, "Laiton", 10, use=.6)
    tour(t, [(0, -.0095), (.0065, -.0065), (.0085, 0), (.0065, .0065), (0, .0095)], g[0], "Fer", 10, tourne((0, 1, 0), pi / 2), use=.5)
    _feuille_fer(t, (0, -.190, -.0195), (0, -.9, -.55), (0, -.5, .8), .092, .044, .0028, retombe=.25)
    _feuille_fer(t, (0, -.182, -.0235), (.0, -.55, -.9), (0, -.8, .5), .064, .032, .0028, retombe=.2)
    # Le crochet : il descend du bras et se referme ; la lanterne y pend par son anneau.
    zc = -.030
    c = courbe([(0, -.420, .029), (0, -.420, .012), (0, -.4235, -.006), (0, -.4300, -.018), (0, -.4265, zc - .0015), (0, -.4200, zc - .0040), (0, -.4125, zc), (0, -.4085, -.018), (0, -.4080, -.008)], 4)
    tube(t, c, np.linspace(.0044, .0030, len(c)), "Fer", 8, use=.65)
    tube(t, [(-.0085, -.420, .0285), (.0085, -.420, .0285)], .0088, "Fer", 8, use=.5)
    t.ancre("lanterne", (0, -.420, zc - .0040 + .0038 + .0082))
    return t.volume((0, -.21, .005), (.03, .42, .05))


def Lustre():
    t = Toile("Lustre", 221)
    zr, R = -.945, .405                                          # la couronne : milieu de la jante, rayon moyen
    lw, lh = .058, .050
    # Rosace au plafond, piton, grand anneau.
    tour(t, [(0, -.030), (.012, -.029), (.020, -.024), (.030, -.020), (.050, -.014), (.056, -.008), (.058, 0)], (0, 0, 0), "Fer", 24, use=.4)
    for k in range(3):
        a = k * TAU / 3 + .5
        clou(t, (cos(a) * .042, sin(a) * .042, -.0165), (cos(a) * .2, sin(a) * .2, -1), .007, "Laiton")
    anneau(t, (0, 0, -.040), ((1, 0, 0), (0, 0, 1)), .0125, .0044, "Fer", 14, 7)
    chaine(t, (0, 0, -.050), (0, 0, -.118), .0042, .013, .050)
    anneau(t, (0, 0, -.148), ((0, 1, 0), (0, 0, 1)), .032, .0055, "Fer", 24, 8, use=.5)
    # Jante de chêne en huit segments, assemblés sous les frettes de fer.
    for k in range(8):
        a = np.linspace(k, k + 1, 8) * TAU / 8 + np.array([.004] + [0] * 6 + [-.004])
        poutre(t, (0, 0, 0), (1, 0, 0), lw, lh, "Chene", chanfrein=.007, fente=False, use=.55, axe=np.stack([np.cos(a) * R, np.sin(a) * R, a * 0 + zr + .001 * np.sin(a * 3)], 1))
        cheville(t, k + .5, R, zr, lh)
    for k in range(8):
        a = k * TAU / 8
        d, tg = vec(cos(a), sin(a), 0), vec(-sin(a), cos(a), 0)
        o = d * R + vec(0, 0, zr)
        # Frette : un fer plat fait le tour de la jante.
        A = []
        for dt, ep in ((-.017, 0), (-.017, .0035), (-.0155, .0048), (.0155, .0048), (.017, .0035), (.017, 0)):
            e0, e1 = lw / 2 + ep, lh / 2 + ep
            c = .004
            A.append([o + d * x + tg * dt + vec(0, 0, z) for x, z in ((e0, -e1 + c), (e0, e1 - c), (e0 - c, e1), (-e0 + c, e1), (-e0, e1 - c), (-e0, -e1 + c), (-e0 + c, -e1), (e0 - c, -e1))])
        t.peau(np.array(A)[:, ::-1], "Fer", bouts=(False, False), use=np.repeat([.2, .5, .6, .6, .5, .2], 8), sale=.15, lisse=False)
        for z in (-.012, .012):
            clou(t, o + d * (lw / 2 + .005) + vec(0, 0, z) + tg * (.008 if z > 0 else -.008), d, .0052)
        # Console : elle part sous la frette, sort en volute et porte la bobèche.
        q = lambda x, z: d * x + vec(0, 0, zr + z)
        c = courbe([q(R + lw / 2 + .002, -.014), q(.452, -.030), q(.482, -.030), q(.5005, -.008), q(.500, .018)], 5)
        tube(t, c, np.linspace(.0062, .0052, len(c)), "Fer", 8, use=.45)
        V = spirale(d * .463 + vec(0, 0, zr - .049), (d, (0, 0, 1)), .003, .0165, -6.2, 1.2, 20)
        tube(t, V, np.linspace(.0020, .0036, 20), "Fer", 6, use=.45)
        p = d * .500 + vec(0, 0, zr + .014)
        tour(t, [(.006, 0), (.011, .004), (.010, .008), (.022, .010), (.042, .0145), (.0495, .021), (.0480, .0222), (.040, .0165), (.0235, .0135), (.0225, .030), (.0240, .034), (.0222, .0345), (.0185, .030), (0, .016)], p, "Laiton", 20, use=.5, sale=.25)
        h = t.h(.075, .125)
        f = chandelle(t, p + vec(0, 0, .0175), h, .0172, 5, cotes=14, penche=t.h(-.25, .25))
        for _ in range(2):                                       # larmes tombées dans la bobèche
            w = t.h(0, TAU)
            tour(t, [(.0075, 0), (.006, .002), (0, .003)], p + vec(cos(w) * .034, sin(w) * .034, .0155), "Cire", 8, use=0.)
        t.ancre(f"flamme_{k}", f)
        # Rayon de la rose des vents : fer plat de la jante au moyeu.
        tube(t, [o - d * (lw / 2 - .002) - vec(0, 0, .004), d * .20 + vec(0, 0, zr - .004), d * .035 + vec(0, 0, zr - .004)], [1., .85, .7], "Fer", plat=(.016, .007), use=.4, haut=(0, 0, 1))
        if k % 2 == 0:
            tour(t, [(0, -.010), (.007, -.007), (.010, 0), (.007, .007), (0, .010)], d * .29 + vec(0, 0, zr - .004), "Laiton", 10, use=.6)
    _etoile_fer(t, (0, 0, zr - .004), .175, .030, "Laiton")
    tour(t, [(0, -.151), (.005, -.149), (.0095, -.138), (.0075, -.128), (.004, -.122), (.009, -.117), (.021, -.104), (.026, -.088), (.021, -.070), (.009, -.056), (.007, -.046), (.014, -.040), (.028, -.030), (.033, -.016), (.030, .006), (.020, .018), (.008, .024), (.0, .026)], (0, 0, zr), "Laiton", 20, use=.5, sale=.15)
    # Trois chaînes de vrais maillons ; un piton à œil dans la jante pour chacune.
    for k in range(3):
        a = (k + .5) * TAU / 3
        d = vec(cos(a), sin(a), 0)
        b = d * R + vec(0, 0, zr + lh / 2)
        tour(t, [(.014, -.001), (.014, .003), (.007, .005), (.0055, .010)], b, "Fer", 12, use=.5)
        anneau(t, b + vec(0, 0, .018), (d, (0, 0, 1)), .0095, .0038, "Fer", 12, 6)
        dh = vec(d[0] * .010, d[1] * .010, -.1765)
        chaine(t, b + vec(0, 0, .022) - d * .004, dh, .0036, .0108, .056)
    return t.volume((0, 0, zr), (.80, .80, .10))


def cheville(t, k, R, z, h):
    """Deux chevilles visibles sur la face extérieure d'un segment de jante."""
    for e in (-.11, .11):
        a = (k + e) * TAU / 8
        d = vec(cos(a), sin(a), 0)
        tube(t, [d * (R + .024) + vec(0, 0, z), d * (R + .0325) + vec(0, 0, z)], .0052, "ChenePatine", 7, bout="BoisBout", use=.5)


def Bougeoir():
    t = Toile("Bougeoir", 231)
    # Plateau de laiton ovale à bord perlé, trois binets de hauteurs inégales, trois bougies.
    a = np.arange(40) * TAU / 40
    ov = lambda r, z: np.stack([np.cos(a) * r * 1.42, np.sin(a) * r, 0 * a + z], 1)
    prof = [(.070, .0055), (.074, .0045), (.080, .005), (.092, .012), (.097, .0185), (.0985, .0195), (.0975, .021), (.094, .019), (.088, .0125), (.078, .0085), (.040, .0080), (.0005, .0080)]
    t.peau(np.stack([ov(*p) for p in prof]), "Laiton", bouts=(True, False), use=np.repeat([.2, .2, .2, .25, .6, .8, .8, .6, .2, .15, .2, .2], 40), sale=np.repeat([.3, .4, .3, .1, 0, 0, 0, .1, .45, .5, .2, .1], 40))
    for k in range(4):
        q = k * TAU / 4 + pi / 4
        tour(t, [(.006, 0), (.0095, .003), (.0085, .007), (.004, .009)], (cos(q) * .088, sin(q) * .060, 0), "Laiton", 10, use=.5)
    for k in range(20):                                          # perles du bord
        q = k * TAU / 20
        tour(t, [(0, -.0028), (.0026, -.001), (.0026, .0014), (0, .0030)], (cos(q) * .0975 * 1.42, sin(q) * .0975, .0210), "Laiton", 6, use=.8)
    coeur = {}
    for nom, (x, y, pied, h, r) in {"flamme": (.004, .016, .052, .150, .0205), "flamme_1": (-.070, -.010, .030, .092, .0235), "flamme_2": (.072, -.014, .016, .052, .0265)}.items():
        o = vec(x, y, .0078)
        tour(t, [(.020, 0), (.021, .003), (.012, .006), (.0085, .010 if pied > .02 else .007), (.0085, max(.0085, pied * .42)), (.0125, max(.0095, pied * .50)), (.0085, max(.0105, pied * .58)), (.009, pied * .8),
                 (r + .010, pied - .002), (r + .0135, pied + .0015), (r + .0120, pied + .003), (r + .0045, pied + .0015), (r + .0038, pied + .016), (r + .0052, pied + .0175), (r + .0030, pied + .0185), (r + .0012, pied + .016), (r * .9, pied + .002), (0, pied + .002)],
             o, "Laiton", 22, use=.5, sale=.15)
        coeur[nom] = chandelle(t, o + vec(0, 0, pied + .002), h, r, 7, cotes=20, penche=t.h(-.2, .2), cote=-1.5 + 9 * x)
        # La cire a débordé du binet et figé en coulant jusqu'au plateau.
        for _ in range(3):
            q = t.h(0, TAU)
            d = vec(cos(q), sin(q), 0)
            bas = .0015
            L = courbe([o + d * (r + .0035) + vec(0, 0, pied + .019), o + d * (r + .0075) + vec(0, 0, pied + .0165), o + d * (r + .0095) + vec(0, 0, pied + .006), o + d * (r + .0150) + vec(0, 0, pied + .0015), o + d * (r + .0145) + vec(0, 0, max(bas, pied - t.h(.012, .03)))], 3)
            m = len(L)
            tube(t, L, .0030 * np.interp(np.linspace(0, 1, m), [0, .2, .6, .9, 1], [.7, 1.1, .8, 1.25, .5]), "Cire", 7, use=0.)
        b = np.arange(16) * TAU / 16
        g = (.030 + .004 * t.h()) * (1 + .25 * nuage(np.stack([np.cos(b), np.sin(b), b * 0 + x * 50], 1), 1.5, 3, 2))
        t.peau(np.stack([o + np.stack([np.cos(b) * g * k_, np.sin(b) * g * k_ * .8, b * 0 + z_], 1) for k_, z_ in ((1, 0), (.98, .0016), (.85, .0032), (.6, .0038))]), "Cire", bouts=(False, True), use=0.)
    # L'anse : un anneau pour le pouce et une feuille de sauge.
    anneau(t, (.1535, 0, .0235), ((1, 0, 0), (0, 0, 1)), .0165, .0034, "Laiton", 18, 7, use=.75)
    _feuille_fer(t, (.139, 0, .041), (1, 0, .18), (0, 0, 1), .046, .024, .0026, "Laiton", creux=.16, retombe=.3)
    # Un bout de mèche brûlée oublié dans le plateau.
    tube(t, [(.022, -.052, .0095), (.028, -.050, .0100), (.033, -.053, .0095)], .0012, "Suie", 5)
    for n, p in coeur.items():
        t.ancre(n, p)
    return t


def Chandelle():
    t = Toile("Chandelle", 241)
    tour(t, [(.040, .0015), (.043, 0), (.050, .001), (.060, .006), (.0665, .0135), (.0685, .0150), (.0672, .0168), (.0640, .0152), (.0575, .0085), (.048, .0042), (.030, .0038), (.0255, .0040), (.0245, .0250), (.0262, .0275), (.0240, .0285), (.0218, .0260), (.0215, .0060), (0, .0060)], (0, 0, 0), "Cuivre", 30,
         use=np.repeat([.3, .4, .3, .2, .5, .85, .85, .6, .2, .2, .15, .1, .4, .7, .7, .3, 0, 0], 30), sale=np.repeat([.3, .2, .1, .1, 0, 0, 0, .05, .3, .5, .5, .6, .1, 0, 0, .2, .5, .5], 30))
    for z in (.011, .020):                                       # deux filets sur le binet
        anneau(t, (0, 0, z), ((1, 0, 0), (0, 1, 0)), .0252, .0011, "Cuivre", 24, 5, use=.7)
    # Anse en ruban roulé, rivée au bord, avec l'appui du pouce.
    R = tourne((0, 0, 1), -.55)
    L = np.array([(.0610, 0, .0100), (.0700, 0, .0185), (.0830, 0, .0330), (.0975, 0, .0365), (.1085, 0, .0270), (.1060, 0, .0135), (.0930, 0, .0085), (.0790, 0, .0100), (.0655, 0, .0108)])
    tube(t, courbe(L, 4) @ R.T, 1., "Cuivre", plat=(.0135, .0022), use=.6)
    _feuille_fer(t, R @ vec(.086, 0, .0360), R @ vec(1, 0, .30), (0, 0, 1), .034, .021, .0020, "Cuivre", creux=.2, retombe=.25)
    for e in (-.004, .004):
        clou(t, R @ vec(.0665, e, .0158), (0, 0, 1), .0026, "Laiton")
    f = chandelle(t, (0, 0, .0062), .118, .0202, 8, cotes=22, cote=-1.9)
    for w, r, e in ((.6, .041, .009), (1.15, .046, .007), (3.9, .040, .008), (4.3, .052, .005)):
        tour(t, [(e, 0), (e * .85, .0022), (0, .0034)], (cos(w) * r, sin(w) * r, .0036 + max(0, r - .046) * .25), "Cire", 9, use=0.)
    tube(t, [(-.030, -.030, .0048), (-.040, -.027, .0050), (-.047, -.031, .0056)], [.0012, .0011, .0017], "Chene", 5)      # une allumette brûlée
    tube(t, [(-.0455, -.0302, .0055), (-.0490, -.0320, .0062)], .0018, "Suie", 5)
    t.ancre("flamme", f)
    return t


def GrandeLanterne():
    """La lanterne de la façade : le même dessin, presque deux fois plus grand."""
    t = Lanterne().echelle(1.85)
    t.nom = "GrandeLanterne"
    return t


def GrandeApplique():
    t = Applique().echelle(1.62)
    t.nom = "GrandeApplique"
    return t


PIECES = {"GrandeLanterne": GrandeLanterne, "GrandeApplique": GrandeApplique, "Matelas": Matelas, "Oreiller": Oreiller, "OreillerB": OreillerB, "Couette": Couette, "Plaid": Plaid, "Tapis": Tapis, "TapisRond": TapisRond,
          "Rideau": Rideau, "RideauMiroir": RideauMiroir, "RideauTire": RideauTire, "Tringle": Tringle, "Cantonniere": Cantonniere, "Tenture": Tenture, "Coussin": Coussin, "CoussinB": CoussinB, "Torchon": Torchon, "Sac": Sac,
          "Lanterne": Lanterne, "LanternePosee": LanternePosee, "Applique": Applique, "Lustre": Lustre, "Bougeoir": Bougeoir, "Chandelle": Chandelle}


def tout():
    return {n: f() for n, f in PIECES.items()}
