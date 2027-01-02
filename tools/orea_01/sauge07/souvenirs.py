"""Oréa | Maison Sauge 07. Ce que l'on expose, ce que l'on rapporte, ce que l'on cuit : présentoirs, trophées, cuisine, foyer, enseigne.

Chaque fonction publique fabrique une pièce et rend une `Toile`, en mètres. Aucun appel à Blender ici.
La cité marche : les étagères ont un garde-corps de laiton, les chandeliers un pied lourd, et rien ne tient par miracle."""
from math import ceil, cos, pi, radians, sin

import numpy as np

from formes import bloc, cheville, clou, corde, courbe, etoffe, feuille, hors_boite, planche, poutre, spirale, toile_de, tube
from toile import TAU, Toile, nuage, tourne, unit, vec
from traces import Peau

# Repères en lignes (droite, haut, vers soi) : un dessin à plat devient une pièce posée, pendue au mur, ou tournée de côté.
SOL = np.eye(3)
MUR = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])
FLANC = np.array([[0., -1, 0], [0, 0, 1], [-1, 0, 0]])                     # u : loin du mur, v : haut, w : vers -X


# -- gestes de cette maison ------------------------------------------------------------
def incline(R, axe, angle):
    """Tourne un repère autour d'un axe du monde."""
    return np.asarray(R, float) @ tourne(axe, angle).T


def place(q, o=(0, 0, 0), R=SOL):
    return vec(o) + np.asarray(q, float) @ np.asarray(R, float)


def profil(*troncons, n=4):
    """Profil tourné (rayon, hauteur) : chaque tronçon est une courbe lisse, l'angle vif reste entre deux tronçons."""
    out = [courbe(s, n) if len(s) > 2 else np.asarray(s, float) for s in troncons]
    P = np.concatenate(out)
    return P[np.concatenate([[True], np.linalg.norm(np.diff(P, axis=0), axis=1) > 2e-5])]


def _champ(x, *a, forme=None):
    return np.broadcast_to(x(*a) if callable(x) else x, forme).ravel()


TOLERANCE = .00026
SERRE = {"Faience": 3.5, "Gres": 3.5, "PierreFoyer": 1.}                     # petites pièces : l'émail s'y craquelle plus fin


def _serre(t, debut, mat, k=None):
    """Resserre la lecture des morceaux cousus depuis `debut`, pour que le grain soit à l'échelle d'un petit objet."""
    k = k or (SERRE.get(mat, 1.) if isinstance(mat, str) else 1.)
    for i in range(debut, len(t.T)):
        t.T[i] = t.T[i] * k


def _utiles(A, *teintes, tol=TOLERANCE):
    """Rangs à garder : ceux que l'on ne retrouve pas, à un cinquième de millimètre près, en tirant droit entre leurs voisins."""
    n = len(A)
    Q = np.asarray(A, float).reshape(n, -1, 3)
    S = np.r_[0, np.cumsum(np.linalg.norm(Q[1:] - Q[:-1], axis=2).mean(1) + 1e-9)]
    E = np.concatenate([np.asarray(x, float).reshape(n, -1) for x in teintes], 1) * tol * 3.5 if teintes else np.zeros((n, 1))
    garde, pile = {0, n - 1}, [(0, n - 1)]
    while pile:
        i, j = pile.pop()
        if j < i + 2:
            continue
        f = ((S[i + 1:j] - S[i]) / (S[j] - S[i]))[:, None]
        e = np.linalg.norm(Q[i + 1:j] - Q[i] * (1 - f[..., None]) - Q[j] * f[..., None], axis=2).max(1)
        e = np.maximum(e, np.abs(E[i + 1:j] - E[i] * (1 - f) - E[j] * f).max(1))
        k = int(e.argmax())
        if e[k] > tol:
            garde.add(i + 1 + k)
            pile += [(i, i + 1 + k), (i + 1 + k, j)]
    return np.array(sorted(garde))


def galbe(t, P, o=(0, 0, 0), mat="Laiton", cotes=32, R=SOL, dr=None, use=.25, sale=0., forme=None, alea=None, lisse=True):
    """Pièce tournée avec du relief, laissée ouverte si le profil ne revient pas à l'axe. dr, use, sale : nombres ou fonctions (angle, longueur, hauteur). `forme` tord le tout (bec, bosse)."""
    P = np.asarray(P, float)
    a, k = np.arange(cotes) * TAU / cotes, cotes
    d = np.gradient(P, axis=0)
    N = unit(np.stack([d[:, 1], -d[:, 0]], 1))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    lu = (a[None], s[:, None], P[:, 1:])
    g = np.broadcast_to(dr(*lu) if dr else 0., (len(P), k)) * (P[:, :1] > 1e-6)
    r, z = P[:, :1] + N[:, :1] * g, P[:, 1:] + N[:, 1:] * g
    A = np.stack([r * np.cos(a), r * np.sin(a), z], 2)
    if forme is not None:
        A = forme(A)
    u, s_ = (_champ(x, *lu, forme=(len(P), k)).reshape(len(P), k) for x in (use, sale))
    i = _utiles(A, u, s_)
    A, u, s_, s = A[i], u[i].ravel(), s_[i].ravel(), s[i]
    t.peau(place(A, o, R), mat, u=np.arange(k + 1) * TAU / k * P[:, 0].max(), v=s, bouts=(False, False), use=np.clip(u, 0, 1), sale=np.clip(s_, 0, 1), alea=alea, lisse=lisse)
    if np.ptp(P[:, 1]) < .75 * P[:, 0].max():                        # pièce large et basse : tirée d'une planche, le fil la traverse
        q = A.reshape(-1, 3)
        q = np.stack([q[:, 1] + .8 * q[:, 2], q[:, 0] + .3 * q[:, 2]], 1) + vec(t.h(0, 3), t.h(0, 3))
        t.T[-1] = q[t.F[-1] - (t.n - len(q))]
    _serre(t, len(t.T) - 1, mat)
    return A


def boule(t, o, r, mat="Laiton", cotes=12, n=7, haut=1., R=SOL, **k):
    a = np.linspace(-pi / 2, pi / 2, n)
    P = np.stack([np.cos(a) * r, np.sin(a) * r * haut], 1)
    P[[0, -1], 0] = 0
    return galbe(t, P, o, mat, cotes, R, **k)


def _reperes(L, haut):
    """Côté et dessus le long d'une ligne, sans vrille."""
    T = unit(np.gradient(L, axis=0))
    d, out = np.asarray(haut, float), []
    for i in range(len(L)):
        d = d - T[i] * (d @ T[i])
        if np.linalg.norm(d) < 1e-6:
            d = np.cross(T[i], (1, 0, 0) if abs(T[i][0]) < .9 else (0, 1, 0))
        d = unit(d)
        out.append((np.cross(d, T[i]), d))
    return np.array(out)


def membre(t, L, w, h, mat, cotes=16, haut=(0, 0, 1), dr=None, use=.3, sale=0., bouts=(True, True), bout=None, carre=2., vrille=0., o=(0, 0, 0), R=SOL, lisse=True, alea=None):
    """Corps vivant ou forgé le long d'une ligne : demi-largeur w, demi-hauteur h, relief dr(angle, avance 0 à 1). `carre` : 2 rond, 6 presque carré."""
    L = np.asarray(L, float)
    n = len(L)
    w, h = np.broadcast_to(w, n), np.broadcast_to(h, n)
    a, s = np.arange(cotes) * TAU / cotes, np.linspace(0, 1, n)
    c, d = np.cos(a), np.sin(a)
    c, d = np.sign(c) * np.abs(c) ** (2 / carre), np.sign(d) * np.abs(d) ** (2 / carre)
    g = np.broadcast_to(dr(a[None], s[:, None]) if dr else 0., (n, cotes))
    X, Y = c[None] * w[:, None] + np.cos(a) * g, d[None] * h[:, None] + np.sin(a) * g
    if vrille:
        v = np.asarray(vrille(s) if callable(vrille) else vrille * s)[:, None]
        X, Y = X * np.cos(v) - Y * np.sin(v), X * np.sin(v) + Y * np.cos(v)
    K = _reperes(L, haut)
    A = L[:, None] + X[..., None] * K[:, None, 0] + Y[..., None] * K[:, None, 1]
    u, s_ = (_champ(x, a[None], s[:, None], forme=(n, cotes)).reshape(n, cotes) for x in (use, sale))
    if not callable(mat):
        i = _utiles(A, u, s_)
        A, u, s_, s = A[i], u[i], s_[i], s[i]
    u, s_ = u.ravel(), s_.ravel()
    if callable(mat):
        am, sm = np.meshgrid((np.arange(cotes) + .5) * TAU / cotes, (s[1:] + s[:-1]) / 2)
        m = mat(am.ravel(), sm.ravel())
        bout = bout or m[0]
    else:
        m = mat
    debut = len(t.T)
    t.peau(place(A, o, R), m, bouts=bouts, bout=bout, use=np.clip(u, 0, 1), sale=np.clip(s_, 0, 1), lisse=lisse, alea=alea)
    _serre(t, debut, mat if isinstance(mat, str) else bout)
    return place(A, o, R)


def _fondre(t, i, tours=7):
    """Adoucit la frontière entre matières de la peau numéro i : sans cela, elle suit la trame en marches d'escalier."""
    P, F, T = t.P[i], t.F[i], t.T[i]
    f = F - sum(len(p) for p in t.P[:i])
    j = sum(len(g) for g in t.F[:i])
    M = np.unique(t.M[j:j + len(f)], return_inverse=True)[1]
    vus, bord = {}, []
    for n, q in enumerate(f):
        for c in range(4):
            a, b = int(q[c]), int(q[(c + 1) % 4])
            d = T[n, (c + 1) % 4] - T[n, c]
            if (b, a) in vus:
                if M[vus[b, a]] != M[n]:
                    bord += [(a, b, *d), (b, a, *-d)]
            else:
                vus[a, b] = n
    if not bord:
        return
    B = np.array(bord)
    a, b, d = B[:, 0].astype(int), B[:, 1].astype(int), B[:, 2:]
    poids = np.maximum(np.bincount(a, minlength=len(P)), 1)[:, None]
    X, D = P.copy(), np.zeros((len(P), 2))
    for k in range(2 * tours):
        dx, dd = np.zeros_like(P), np.zeros_like(D)
        np.add.at(dx, a, X[b] - X[a])
        np.add.at(dd, a, d + D[b] - D[a])
        pas = .5 if k % 2 == 0 else -.20
        X, D = X + pas * dx / poids, D + pas * dd / poids
    court = np.full(len(P), 9.)
    for c in range(4):
        u, v = f[:, c], f[:, (c + 1) % 4]
        e = np.linalg.norm(P[u] - P[v], axis=1)
        np.minimum.at(court, u, e), np.minimum.at(court, v, e)
    g = np.minimum(1, .46 * court / (np.linalg.norm(X - P, axis=1) + 1e-9))[:, None]      # jamais plus d'une demi-maille
    t.P[i] = P + (X - P) * g
    t.T[i] = T + (D * g)[f]


def epais(G, e):
    """Deux faces de part et d'autre d'une nappe. e : nombre ou champ."""
    N = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)))
    e = np.broadcast_to(e, G.shape[:2])[..., None] / 2
    return G + N * e, G - N * e


def sandwich(t, A, B, mat, uv=None, use=0., sale=0., alea=None, lisse=True, garde=None):
    """Deux nappes (ny, nx, 3) cousues au bord et autour des trous. uv : None en mètres, "un" de 0 à 1, ou un champ (ny, nx, 2)."""
    A, B = np.asarray(A, float), np.asarray(B, float)
    ny, nx = A.shape[:2]
    if uv is None:
        u = np.concatenate([[0], np.cumsum(np.linalg.norm(A[:, 1:] - A[:, :-1], axis=2).mean(0))])
        v = np.concatenate([[0], np.cumsum(np.linalg.norm(A[1:] - A[:-1], axis=2).mean(1))])
        U = np.stack(np.meshgrid(u + t.h(0, 3), v + t.h(0, 3)), -1)
    elif isinstance(uv, str):
        U = np.stack(np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)), -1)
    else:
        U = np.asarray(uv, float)
    if garde is None:
        X = np.concatenate([A, B], 1), *(np.broadcast_to(x, (ny, nx)) for x in (use, sale)), U * 4
        r = _utiles(*X)
        c = _utiles(np.concatenate([A[r], B[r]]).swapaxes(0, 1), *(x[r].swapaxes(0, 1) for x in X[1:]))
        A, B, U = (x[np.ix_(r, c)] for x in (A, B, U))
        use, sale = (x[np.ix_(r, c)] for x in X[1:3])
        ny, nx = A.shape[:2]
    i, j = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing="ij")
    f = np.stack([i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j], -1)
    f = f.reshape(-1, 4) if garde is None else f[garde]
    n = nx * ny
    a, b = f.ravel(), np.roll(f, -1, 1).ravel()
    seul = ~np.isin(a * n + b, b * n + a)
    a, b = a[seul], b[seul]
    F = np.concatenate([f, f[:, ::-1] + n, np.stack([b, a, a + n, b + n], 1)])
    T = np.concatenate([U.reshape(-1, 2)] * 2)
    P = np.concatenate([A.reshape(-1, 3), B.reshape(-1, 3)])
    sert = np.zeros(2 * n, int)
    sert[F.ravel()] = 1
    rang = np.cumsum(sert) - 1
    g = sert > 0
    us, sa = (np.concatenate([np.broadcast_to(x, (ny, nx)).ravel()] * 2)[g] for x in (use, sale))
    return t.pose(P[g], rang[F], T[F], mat, us, sa, alea, lisse)


def _oreilles(C):
    """Découpe un contour simple en triangles, le plus court d'abord."""
    idx, out = list(range(len(C))), []
    while len(idx) > 3:
        P = C[idx]
        a, c = np.roll(P, 1, 0), np.roll(P, -1, 0)
        croix = lambda p, q, r: (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
        angle = croix(a, P, c)
        ordre = np.argsort(np.where(angle > 1e-12, ((a - c) ** 2).sum(1), 1e9))
        for k in ordre:
            q = P[None]
            dedans = (croix(a[k], P[k], q) >= -1e-12) & (croix(P[k], c[k], q) >= -1e-12) & (croix(c[k], a[k], q) >= -1e-12)
            dedans[0, [k, (k - 1) % len(idx), (k + 1) % len(idx)]] = False
            if angle[k] > 1e-12 and not dedans.any():
                break
        else:
            k = ordre[0]
        out.append((idx[k - 1], idx[k], idx[(k + 1) % len(idx)]))
        del idx[k]
    return np.array(out + [tuple(idx)])


def rentre(C, d):
    """Contour rétréci de d, sommets adoucis."""
    e = unit(np.roll(C, -1, 0) - C)
    n = np.stack([-e[:, 1], e[:, 0]], 1)
    m = unit(n + np.roll(n, 1, 0))
    return C + m * d / np.maximum(.45, (m * n).sum(1))[:, None]


def direct(C):
    C = np.asarray(C, float)
    x, y = C.T
    return C if (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() > 0 else C[::-1]


def plaque(t, C, e, mat, o=(0, 0, 0), R=SOL, biais=.0012, fil=1, use=.35, sale=0., forme=None, alea=None):
    """Pièce découpée dans une feuille d'épaisseur e, arêtes abattues. C : contour (u, v) ; fil : 1 si le fil suit v, 0 s'il suit u."""
    C = direct(C)
    k, alea = len(C), t.h() if alea is None else alea
    Ci = rentre(C, biais)
    Q = np.stack([np.concatenate([c, np.full((k, 1), z)], 1) for c, z in ((Ci, 0), (C, biais), (C, e - biais), (Ci, e))])
    Q = Q if forme is None else forme(Q)
    W = place(Q, o, R)
    t.peau(W, mat, bouts=(False, False), use=np.repeat([use, use * 1.5, use * 1.9, use * 1.4], k), sale=sale, alea=alea)
    tri = _oreilles(Ci)
    uv = Ci[:, ::-1] if fil == 0 else Ci
    uv = uv + vec(t.h(0, 3), t.h(0, 3))
    t.pose(np.concatenate([W[3], W[0]]), np.concatenate([tri, tri[:, ::-1] + k]), np.concatenate([uv[tri], uv[tri[:, ::-1]]]), mat, use * .5, sale, alea, forme is not None)
    return W


def cadre(t, o, R, larg, haut, P, mat="Chene", pas=.14, use=.4, sale=0., relief=.0006):
    """Moulure poussée sur quatre côtés, coupée d'onglet. P : section fermée (d depuis le bord du dehors, h vers soi)."""
    P = direct(P)
    d, h = P[:, 0], P[:, 1]
    vif = np.abs(np.cross(np.concatenate([unit(P - np.roll(P, 1, 0)), np.zeros((len(P), 1))], 1), np.concatenate([unit(np.roll(P, -1, 0) - P), np.zeros((len(P), 1))], 1))[:, 2])
    for c in range(4):
        e, n = (vec(1, 0), vec(0, 1)) if c % 2 == 0 else (vec(0, 1), vec(-1, 0))
        e, n = (e, n) if c < 2 else (-e, -n)
        a, b = (larg / 2, haut / 2) if c % 2 == 0 else (haut / 2, larg / 2)
        s = np.linspace(-1, 1, max(2, ceil(2 * a / pas)) + 1)
        g = nuage(np.stack([s * a * 5, s * 0 + c * 7.3, s * 0], 1), 1, t.graine, 2)[:, None] * relief
        uvw = (s[:, None, None] * (a - d)[None, :, None]) * e + (-(b - d))[None, :, None] * n
        A = np.concatenate([uvw, np.broadcast_to((h + g * (h > h.min() + 1e-6))[..., None], uvw.shape[:2] + (1,))], 2)
        t.peau(place(A, o, R), mat, bouts=(False, False), use=(use * (.25 + vif)[None] * (1 + .7 * g / max(relief, 1e-9))).clip(0, 1).ravel(), sale=sale)


def carre(t, P, mat="Calcaire", o=(0, 0, 0), rayon=.006, m=5, use=.5, sale=0., ronge=.004, R=SOL, large=1.):
    """Moulure tournée au carré : profil (demi-largeur, hauteur), coins arrondis et rongés par endroits. `large` étire la profondeur."""
    P = np.asarray(P, float)
    sec = []
    for q in range(4):
        for j in range(4):
            a = q * pi / 2 + j * pi / 6
            sec.append((cos(q * pi / 2 + pi / 4), sin(q * pi / 2 + pi / 4), cos(a), sin(a), 1.))
        for j in range(1, m):
            s, a = j / m, q * pi / 2 + pi / 2
            p0, p1 = vec(cos(a - pi / 4), sin(a - pi / 4)), vec(cos(a + pi / 4), sin(a + pi / 4))
            c = p0 * (1 - s) + p1 * s
            sec.append((c[0], c[1], cos(a), sin(a), 0.))
    S = np.array(sec)
    c = np.minimum(rayon, P[:, :1] * .5)
    A = np.stack([S[:, 0] * 2 ** .5 * (P[:, :1] - c) + c * S[:, 2], (S[:, 1] * 2 ** .5 * (P[:, :1] - c) + c * S[:, 3]), np.repeat(P[:, 1:], len(S), 1)], 2)
    g = int(t.h(0, 1e6))
    perte = np.clip(nuage(A, 11, g, 3) * 1.8 - .1, 0, 1.3) * S[:, 4] * ronge + nuage(A, 6, g + 3, 3) * ronge * .25
    A[..., 0] -= perte * S[:, 2]
    A[..., 1] -= perte * S[:, 3]
    A[..., 1] *= large
    u = use * (.3 + .7 * S[:, 4]) * (1 + .7 * nuage(A, 7, g + 5, 2))
    sa = sale(A) if callable(sale) else np.broadcast_to(sale, A.shape[:2])
    return t.peau(place(A, o, R), mat, use=u.ravel().clip(0, 1), sale=np.asarray(sa).ravel())


def etoile(t, o, R, r1, r2, r0, e, mat="Laiton", branches=8, creuse=False, pied=.001, use=.5, double=False):
    """Étoile de compas à facettes : une longue branche sur deux. Posée, ou recto verso."""
    a = np.arange(2 * branches) * pi / branches + pi / 2
    r = np.array([r0 if i % 2 else (r1 if i % 4 == 0 else r2) for i in range(2 * branches)])
    C = np.stack([np.cos(a) * r, np.sin(a) * r], 1)
    k = len(C)
    for cote in ((1, -1) if double else (1,)):
        P = np.concatenate([np.c_[C, np.full(k, -pied)], np.c_[C, np.full(k, e * .25)], [[0, 0, e]]]) * vec(cote, 1, cote)
        i, j = np.arange(k), (np.arange(k) + 1) % k
        F = np.concatenate([np.stack([i, j, j + k, i + k], 1), np.stack([i + k, j + k, np.full(k, 2 * k), -np.ones(k, int)], 1)])
        t.pose(place(P, o, R), F, (P[:, :2] + P[:, 2:])[np.where(F < 0, F[:, :1], F)], mat, np.r_[np.full(k, .1), np.full(k, use), use * 1.4], np.r_[np.full(k, .7), np.full(k, .12), 0], None, False)


def _demi_sauge(s):
    """Demi-largeur d'une feuille de sauge : pied étroit, ventre bas, bout rond."""
    return np.sin(pi * np.clip(s, 0, 1) ** .8) ** .72


def feuille_relief(t, o, R, long, large, e, mat="Laiton", double=False, n=22, m=7, nervures=5, courbure=0., pied=.0015, use=.45, sale=.5, tige=.22):
    """Feuille de sauge sculptée ou fondue : nervure creusée, veines, bord rabattu, queue. Part de o, pousse vers v."""
    s, w = np.meshgrid(np.linspace(0, 1, max(n, nervures * 6) + 1), np.linspace(-1, 1, 2 * m + 1), indexing="ij")
    demi = np.maximum(_demi_sauge(s), .035) * large / 2 * (1 + .05 * np.sin(s * nervures * TAU) * (np.abs(w) > .8))
    x, y = demi * w, s * long
    veine = ((s * nervures - np.abs(w) * 1.05) % 1 - .5)
    creux = .5 * np.exp(-(x / (.045 * large)) ** 2) * (1 - .5 * s) + .22 * np.exp(-(veine / .19) ** 2) * (1 - np.abs(w) ** 3) * (np.abs(w) > .12)
    bombe = 1 - .75 * np.abs(w) ** 2.4
    z = e * np.maximum(bombe * (.55 + .45 * np.sin(pi * s ** .7)) - creux, .10) + courbure * long * (s - .5) ** 2 * 4
    G = np.stack([x, y, z], 2)
    usure = use * (.3 + 1.1 * np.clip(bombe - creux * 1.3, 0, 1) * (1 - np.abs(w) * .3)) + .3 * (np.abs(w) > .95)
    salete = sale * np.clip(creux * 2.2, 0, 1)
    dos = np.stack([x, y, (-z + 2 * courbure * long * (s - .5) ** 2 * 4) if double else np.full_like(z, -pied)], 2)
    sandwich(t, place(G, o, R), place(dos, o, R), mat, use=usure.clip(0, 1), sale=salete.clip(0, 1))
    if tige:
        q = place([(0, long * .03, e * .25), (long * .012, -long * tige * .5, e * .2), (-long * .01, -long * tige, e * .2)], o, R)
        tube(t, courbe(q, 4), np.linspace(.05, .075, 9) * large, mat, 7, use=use)


def epingle(t, p, d, long=.016, r=.0042, mat="Laiton"):
    """Épingle à tête ronde plantée en p, qui sort dans la direction d."""
    d = unit(vec(d) + vec(t.h(-.16, .16), t.h(-.16, .16), t.h(-.16, .16)))
    p = vec(p)
    tube(t, [p - d * .004, p + d * long], .0009, mat, 5)
    K = _reperes(np.array([p, p + d]), (0, 0, 1))[0]
    galbe(t, [(0, -r * .25), (r * .55, -r * .2), (r * .6, 0), (r * .95, r * .35), (r, r * .8), (r * .75, r * 1.35), (r * .3, r * 1.62), (0, r * 1.66)], p + d * long, mat, 10, np.array([K[0], K[1], d]), use=.5)
    return p + d * (long + r)


def ruban(t, L, larg, mat, haut=(0, 0, 1), e=.0008, n=5, bombe=0., use=.15, uv=None):
    """Bande souple le long d'une ligne."""
    L = np.asarray(L, float)
    K, x = _reperes(L, haut), np.linspace(-.5, .5, n)
    larg = np.broadcast_to(larg, len(L))
    G = L[:, None] + (x[None] * larg[:, None])[..., None] * K[:, None, 0] + (bombe * (1 - 4 * x ** 2))[None, :, None] * K[:, None, 1]
    return sandwich(t, *epais(G, e)[::1], mat, use=use, uv=uv)


def vis(t, p, d, r=.006, mat="Laiton"):
    """Tête de vis ou de rivet bombée, avec son ombre de crasse."""
    d = unit(d)
    K = _reperes(np.array([vec(p), vec(p) + d]), (.1, .2, 1))[0]
    galbe(t, [(r * 1.02, -.001), (r, r * .18), (r * .8, r * .42), (r * .4, r * .55), (0, r * .58)], p, mat, 10, np.array([K[0], K[1], d]), use=.6, sale=lambda a, s, z: .6 * (z < r * .1))


def anneau(t, o, R, r, mat="Fer", axe=(0, 1, 0), cotes=8, n=24, use=.4, haut=None):
    """Anneau de rayon R autour d'un axe."""
    K = _reperes(np.array([vec(o), vec(o) + unit(axe)]), (0, 0, 1))[0]
    a = np.arange(n) * TAU / n
    return tube(t, vec(o) + R * (np.cos(a)[:, None] * K[0] + np.sin(a)[:, None] * K[1]), r, mat, cotes, ferme=True, use=use)


def pied_sale(force=.55, haut=.12):
    return lambda p: np.clip(force * (1 - p[..., 2] / haut), 0, 1)


# -- présentoirs -----------------------------------------------------------------------
def SocleTrophee():
    """Colonne basse : noyau de calcaire, quatre colonnettes de laiton dans les angles, plaque vierge à graver."""
    t = Toile("SocleTrophee", 701)
    bloc(t, (0, 0, .034), (.416, .416, .068), "Calcaire", arrondi=.008, eclat=.016, relief=.002, maille=.045, sale=pied_sale())
    carre(t, profil([(.196, .066), (.196, .080)], [(.196, .080), (.186, .085), (.172, .094), (.166, .108)], [(.166, .108), (.170, .110), (.172, .115), (.170, .120), (.164, .121)]), sale=pied_sale(.5, .2), ronge=.003)
    carre(t, [(.155, .118), (.163, .120), (.166, .124), (.166, .130), (.163, .134), (.15, .136)], "Laiton", ronge=.0004, rayon=.003)
    # Le fût a ses quatre angles creusés d'un quart de rond, où se logent les colonnettes.
    h, c = .147, .036
    sec = []
    for q in range(4):
        a0 = q * pi / 2
        M = np.array([[cos(a0), sin(a0)], [-sin(a0), cos(a0)]])
        coin = [(h, 0), (h, (h - c) * .55), (h, h - c)] + [(h - c * sin(b), h - c * cos(b)) for b in np.linspace(.18, pi / 2 - .18, 5)] + [(h - c, h), ((h - c) * .55, h)]
        sec += [vec(p) @ M for p in coin]
    sec = np.array(sec)
    z = np.linspace(.130, .742, 15)
    A = np.stack([np.c_[sec, np.full(len(sec), v)] for v in z])
    A[..., :2] *= 1 + .006 * nuage(A, 7, 71, 3)[..., None]
    vif = np.linalg.norm(sec, axis=1) > h * 1.2
    t.peau(A, "Calcaire", bouts=(False, False), use=np.tile(.12 + .6 * vif, 15), sale=(.55 * np.clip(1 - (z - .13) / .09, 0, 1)[:, None] + .35 * (np.linalg.norm(sec, axis=1) < h * 1.05 * (np.abs(sec).min(1) > .05)) * 1.).clip(0, 1).ravel())
    col = profil([(.0135, .134), (.0135, .144)], [(.0135, .144), (.0155, .149), (.0135, .155)], [(.0095, .158), (.0108, .30), (.0108, .45), (.0098, .60), (.0092, .700)], [(.0092, .700), (.013, .705), (.0135, .711), (.0115, .716)], [(.0115, .716), (.0125, .726), (.0155, .738), (.0155, .744)], n=3)
    for x in (-1, 1):
        for y in (-1, 1):
            galbe(t, col, (x * .1315, y * .1315, 0), "Laiton", 14, use=lambda a, s, z: .15 + .5 * (np.abs(z - .71) < .04) + .4 * (z < .16), sale=lambda a, s, z: .5 * (np.abs(z - .157) < .006) + .5 * (np.abs(z - .703) < .006))
    carre(t, [(.15, .738), (.163, .740), (.166, .744), (.166, .750), (.163, .754), (.155, .755)], "Laiton", ronge=.0004, rayon=.003)
    carre(t, profil([(.160, .752), (.164, .754), (.164, .760)], [(.164, .760), (.166, .776), (.180, .790), (.196, .796)], [(.196, .796), (.199, .800), (.196, .806)]), ronge=.0025, sale=lambda A: .3 * (A[..., 2] < .78))
    bloc(t, (0, 0, .8315), (.414, .414, .055), "CalcaireUse", arrondi=.009, eclat=.013, relief=.0018, maille=.045, use=.6)
    # Cartouche sur chaque face, plaque et étoile devant.
    mo = profil([(0, -.004), (0, .003), (.003, .007), (.008, .008), (.012, .005), (.014, .001), (.016, -.004)], n=3)
    for k in range(4):
        K = incline(MUR, (0, 0, 1), k * pi / 2)
        cadre(t, place((0, .436, h - .002), (0, 0, 0), K), K, .205, .50, mo, "Calcaire", pas=.05, use=.5, sale=.1)
    a = np.linspace(0, pi / 2, 5)
    coin = np.stack([.078 - .012 * np.cos(a), .047 - .012 * np.sin(a)], 1)
    C = np.concatenate([coin[::-1] * (1, 1), coin * (-1, 1), coin[::-1] * (-1, -1), coin * (1, -1)])
    av = lambda x, y, w=0.: place((x, y, h + w), (0, 0, 0), MUR)
    plaque(t, C, .0035, "Laiton", av(0, .36, -.0005), MUR, .0009, use=.3)
    cadre(t, av(0, .36, .0028), MUR, .138, .078, [(0, 0), (.0008, .0012), (.0022, .0012), (.003, 0)], "Laiton", pas=.07, relief=.0001)
    for x in (-.0685, .0685):
        vis(t, av(x, .36, .003), (0, -1, 0), .0042)
    galbe(t, [(.044, -.002), (.044, .003), (.041, .006), (.037, .005), (.035, .0012), (0, .0012)], av(0, .585), "Calcaire", 32, MUR, use=.5, sale=lambda a, s, z: .55 * (z < .002))
    etoile(t, av(0, .585, .001), MUR, .033, .024, .0085, .006, "Laiton")
    # Une fente ancienne, tenue par deux agrafes de laiton ; des gouttes de cire là où l'on a veillé.
    f = np.array([(.1475, -.03 + .012 * sin(k * 2.1) + .009 * k, .14 + .034 * k) for k in range(9)])
    tube(t, f, [.0004, .0012, .0016, .0018, .0016, .0016, .0013, .0009, .0003], "Suie", 5, use=0.)
    for k in (2, 5):
        y, z0 = f[k][1], f[k][2]
        tube(t, [(.1455, y - .019, z0), (.1492, y - .0185, z0), (.1496, y, z0 + .001), (.1492, y + .0185, z0 + .003), (.1455, y + .019, z0 + .003)], 1., "Laiton", plat=(.006, .0022), haut=(1, 0, 0), use=.6)
    for x, y, r in ((.148, .150, .013), (.168, .128, .008), (.126, .168, .006)):
        galbe(t, [(r * 1.1, -.001), (r, .0012), (r * .6, .0022), (0, .0024)], (x, y, .8585), "Cire", 14, dr=lambda a, s, z, r=r: .16 * r * np.sin(a * 3 + r * 900), use=0.)
    t.ancre("objet", (0, 0, .860))
    return t.volume((0, 0, .43), (.41, .41, .86))


def EtagereSouvenirs():
    """Étagère murale : consoles en crosse, feuille sculptée, garde-corps de laiton parce que la cité marche."""
    t = Toile("EtagereSouvenirs", 702)
    planche(t, (-.598, -.114, .030), (.598, -.114, .030), .222, .030, "ChenePatine", pas=.08, chanfrein=.004, brut=.7, use=.55)
    tube(t, [(x, -.2225, .0195) for x in np.linspace(-.590, .590, 9)], .0075, "ChenePatine", 8, use=.5)
    u = np.linspace(-1, 1, 41)
    crete = .030 + .026 * np.exp(-(u / .22) ** 2) + .042 * np.exp(-(u / .50) ** 4) - .012 * np.exp(-((np.abs(u) - .62) / .07) ** 2)
    C = np.concatenate([[(-.575, -.002), (.575, -.002)], np.stack([u[::-1] * .575, crete[::-1]], 1)])
    plaque(t, C, .016, "ChenePatine", (0, -.0005, .046), MUR, .0025, fil=0, use=.45)
    tube(t, place(np.c_[u * .548, crete - .010, np.full(41, .0155)], (0, 0, .046), MUR), .0022, "ChenePatine", 6, use=.6)
    etoile(t, (0, -.0162, .100), MUR, .030, .021, .0075, .0055, "Laiton")
    for s in (-1, 1):
        feuille_relief(t, (s * .045, -.0155, .084), incline(MUR, (0, 1, 0), s * 1.38), .125, .036, .0065, "ChenePatine", n=18, m=6, use=.6, tige=.12)
    # Consoles : une crosse découpée, puis reprise à la gouge.
    bas = courbe([(.196, .012), (.196, -.004), (.188, -.014), (.168, -.020), (.140, -.023), (.116, -.034), (.100, -.056), (.090, -.082), (.074, -.108), (.050, -.130), (.022, -.144), (.000, -.150)], 4)
    C = np.concatenate([[(0., .0155), (.196, .0155)], bas])
    C = C[np.r_[True, np.linalg.norm(np.diff(C, axis=0), axis=1) > 1e-4]]
    for s in (-1, 1):
        x = s * .415
        plaque(t, C, .036, "ChenePatine", (x + .018, -.0005, 0), FLANC, .003, fil=1, use=.5)
        tube(t, place(np.c_[np.maximum(bas[3:-3], (.009, -1)), np.full(len(bas) - 6, .018)], (x + .018, -.0005, 0), FLANC) + vec(0, .002, .001), .0055, "ChenePatine", 7, use=.75)
        for c in (-1, 1):
            w = .0355 if c < 0 else .0005
            q = spirale((.158, -.0015, w), ((1, 0, 0), (0, 1, 0)), .0135, .002, -1.9, 7.4, 26)
            tube(t, place(q, (x + .018, -.0005, 0), FLANC), np.linspace(.0034, .0018, 26), "ChenePatine", 6, use=.7)
            boule(t, place((.158, -.0015, w), (x + .018, -.0005, 0), FLANC), .0036, "ChenePatine", 9, 5, use=.8)
            # feuille couchée dans la crosse, sur chaque joue
            v = unit(vec(0, -.44, .90))
            n = vec(c, 0, 0)
            feuille_relief(t, (x + c * .0175, -.030, -.118), np.array([np.cross(v, n), v, n]), .112, .040, .0060, "ChenePatine", n=18, m=6, use=.65, tige=0)
        for dx in (-.009, .009):
            galbe(t, [(.0052, -.003), (.005, .0008), (.003, .0016), (0, .0018)], (x + dx * 1.2, -.05 - dx * 6, .0448), "BoisBout", 8, use=.4)
    # Garde-corps.
    poteaux = [-.583, -.292, 0., .292, .583]
    pied = profil([(.0068, -.003), (.0068, .002)], [(.0068, .002), (.0034, .0045), (.0042, .012), (.0034, .021), (.0036, .0245)], [(.0056, .026), (.0062, .030), (.0056, .034), (.0025, .0375), (0, .038)], n=3)
    for x in poteaux:
        galbe(t, pied, (x, -.212, .0448), "Laiton", 12, use=.45, sale=lambda a, s, z: .5 * (z < .004))
    for s in (-1, 1):
        galbe(t, pied, (s * .583, -.030, .0448), "Laiton", 12, use=.45)
        tube(t, [(s * .583, -.212, .0752), (s * .583, -.12, .0748), (s * .583, -.030, .0752)], .0026, "Laiton", 8, use=.6)
    tube(t, [(x, -.212, .0752 - .0007 * sin(k * 2.)) for k, x in enumerate(np.linspace(-.583, .583, 13))], .0026, "Laiton", 8, use=.6)
    # Une clé en queue d'aronde tient une fente ; un rond de pot, une brûlure de bougie, de la cire.
    plaque(t, [(-.022, -.011), (0, -.0045), (.022, -.011), (.022, .011), (0, .0045), (-.022, .011)], .004, "Chene", (.262, -.118, .0420), incline(SOL, (0, 0, 1), pi / 2), .0005, use=.5)
    tube(t, [(.212, -.117, .0447), (.245, -.1185, .0448), (.262, -.118, .0449), (.285, -.1172, .0448), (.330, -.119, .0446)], [.0002, .0007, .0009, .0007, .0002], "Suie", 5, use=0.)
    galbe(t, [(.0385, -.001), (.0382, .0004), (.0365, .0004), (.0362, -.001)], (-.215, -.128, .0450), "Suie", 30, dr=lambda a, s, z: .0006 * np.sin(a * 2 + 1), use=0.)
    galbe(t, [(.0125, -.001), (.011, .0003), (0, .0005)], (.118, -.172, .0450), "Suie", 14, dr=lambda a, s, z: .0022 * np.sin(a * 3), use=0.)
    for x, y, r in ((.139, -.160, .0075), (.150, -.174, .0045), (.131, -.184, .0035)):
        galbe(t, [(r * 1.1, -.001), (r, .0010), (r * .5, .0020), (0, .0021)], (x, y, .0450), "Cire", 12, use=0.)
    for k, x in enumerate((-.40, 0., .40), 1):
        t.ancre(f"objet{k}", (x, -.114, .0455))
    t.volume((0, -.113, .032), (1.20, .226, .036))
    return t.volume((0, -.09, -.065), (.87, .17, .16))


def vitre(t, o, R, larg, haut, e=.003, mat="Verre", nx=6, ny=8, fleche=.0005):
    """Carreau soufflé : deux faces qui ondulent, jamais tout à fait parallèles."""
    u, v = np.meshgrid(np.linspace(-larg / 2, larg / 2, nx), np.linspace(-haut / 2, haut / 2, ny))
    g = int(t.h(0, 1e6))
    onde = lambda k: nuage(np.stack([u, v, u * 0 + k], 2), 8, g, 2) * fleche
    sandwich(t, place(np.stack([u, v, e / 2 + onde(0)], 2), o, R), place(np.stack([u, v, -e / 2 + onde(3)], 2), o, R), mat, use=0., sale=.25 * (np.abs(v) > haut / 2 * .95))


def Vitrine():
    """Cabinet à deux portes vitrées de petits carreaux, tiroir, corniche, quatre places à souvenirs."""
    t = Toile("Vitrine", 703)
    B = "Chene"
    pied = profil([(.022, 0), (.030, .004)], [(.030, .004), (.036, .018), (.032, .036), (.020, .046)], [(.026, .048), (.028, .053), (.026, .058), (.018, .064)], n=4)
    for x in (-.285, .285):
        for y in (-.145, .145):
            galbe(t, pied, (x, y, 0), "ChenePatine", 20, use=lambda a, s, z: .3 + .4 * (z < .02), sale=lambda a, s, z: .5 * (z < .006) + .4 * (np.abs(z - .047) < .003))
    socle = profil([(.0, 0), (.0, .026)], [(.0, .026), (.006, .030), (.009, .040), (.016, .046)], [(.016, .050), (.060, .050)], [(.060, .050), (.060, 0)], n=3)
    cadre(t, (0, 0, .060), SOL, .686, .410, socle, B, use=.5, sale=.1)
    X, Y = .296, .158
    for x in (-X, X):
        for y in (-Y, Y):
            poutre(t, (x, y, .100), (x, y, 1.482), .044, .044, B, haut=(0, -1, 0), chanfrein=.0045, brut=.5, fente=False, use=.5)
    # Bas : traverses, tiroir, panneaux embrevés.
    for z0, h in ((.122, .032), (.288, .024)):
        poutre(t, (-.276, -.163, z0), (.276, -.163, z0), .030, h, B, chanfrein=.003, brut=.4, fente=False, use=.45, bouts=(False, False))
        for x in (-X, X):
            poutre(t, (x, -.138, z0), (x, .138, z0), .030, h, B, chanfrein=.003, brut=.4, fente=False, use=.4, bouts=(False, False))
    planche(t, (-.270, -.170, .207), (.270, -.170, .207), .132, .020, B, haut=(0, -1, 0), pas=.09, chanfrein=.004, use=.55)
    panneau = profil([(0, -.002), (.002, .003), (.006, .006), (.011, .005), (.014, .0015), (.020, -.002)], n=3)
    cadre(t, (0, -.1795, .207), MUR, .520, .112, panneau, B, pas=.1, use=.6)
    for s in (-1, 1):
        K = incline(MUR, (0, 0, 1), s * pi / 2)
        planche(t, (s * .294, -.140, .207), (s * .294, .140, .207), .142, .010, B, haut=(s, 0, 0), use=.3, bouts=(False, False))
        cadre(t, (s * .2985, 0, .207), K, .272, .142, panneau, B, pas=.1, use=.5)
    for x in (-.145, .145):
        galbe(t, [(.013, -.001), (.013, .0015), (.0115, .003), (.005, .0035), (.004, .011), (.0065, .014), (.0112, .0175), (.0122, .022), (.009, .0262), (.004, .0278), (0, .028)], (x, -.1798, .207), "Laiton", 18, MUR, use=.6)
    plaque(t, np.stack([.011 * np.cos(np.arange(20) * TAU / 20) * (1 + .18 * np.cos(np.arange(20) * TAU / 5)), .017 * np.sin(np.arange(20) * TAU / 20)], 1), .0022, "Laiton", (0, -.1792, .207), MUR, .0005)
    tube(t, [(0, -.1808, .2115), (0, -.1818, .2115)], .0026, "Suie", 8, use=0.), tube(t, [(0, -.1811, .2105), (0, -.1811, .2020)], .0013, "Suie", 6, use=0.)
    # Fond de planches, plancher, tablettes sur tasseaux.
    for k in range(5):
        x = -.226 + k * .113
        planche(t, (x, .168 + .001 * (k % 2), .110), (x, .168 + .001 * (k % 2), 1.475), .111, .012, B, haut=(0, -1, 0), pas=.2, use=.25, sale=.12)
    planche(t, (-.286, 0, .2925), (.286, 0, .2925), .330, .016, B, chanfrein=.002, use=.35, bouts=(False, False))
    for z in (.780, 1.130):
        planche(t, (-.290, .010, z - .009), (.290, .010, z - .009), .294, .018, B, chanfrein=.003, pas=.1, use=.5)
        tube(t, [(-.28, -.1365, z - .009), (.28, -.1365, z - .009)], .006, B, 8, use=.6)
        for s in (-1, 1):
            planche(t, (s * .279, -.12, z - .026), (s * .279, .145, z - .026), .014, .016, B, use=.3)
        for x in (-.268, -.09, .09, .268):
            galbe(t, [(.0042, -.002), (.0042, .0015), (.0022, .003), (.0024, .013), (.004, .0145), (.0042, .018), (.0024, .0205), (0, .021)], (x, -.127, z), "Laiton", 9, use=.5)
        tube(t, [(-.276, -.127, z + .0165), (0, -.127, z + .016), (.276, -.127, z + .0165)], .0019, "Laiton", 7, use=.6)
    # Côtés : deux petits bois, trois carreaux.
    traverses = (.683, 1.070)
    for s in (-1, 1):
        K = incline(MUR, (0, 0, 1), s * pi / 2)
        poutre(t, (s * X, -.138, 1.458), (s * X, .138, 1.458), .030, .040, B, chanfrein=.003, brut=.4, fente=False, bouts=(False, False))
        for z in traverses:
            poutre(t, (s * X, -.138, z), (s * X, .138, z), .020, .016, B, chanfrein=.003, brut=.3, fente=False, bouts=(False, False))
        for a, b in ((.300, .675), (.691, 1.062), (1.078, 1.438)):
            vitre(t, (s * X, 0, (a + b) / 2), K, .276, b - a + .006, mat="Verre")
    # Portes.
    for s in (-1, 1):
        x0, x1 = s * .0025, s * .2725
        xm = (x0 + x1) / 2
        for x in (x0 + s * .0165, x1 - s * .0165):
            poutre(t, (x, -.1690, .303), (x, -.1690, 1.440), .033, .022, B, haut=(0, -1, 0), chanfrein=.0035, brut=.4, fente=False, use=.55)
        for z, h in ((.3235, .041), (1.4195, .041)) + tuple((z, .016) for z in traverses):
            poutre(t, (x0 + s * .032, -.1690, z), (x1 - s * .032, -.1690, z), .020 if h > .03 else .018, h, B, chanfrein=.003, brut=.3, fente=False, use=.5, bouts=(False, False))
        for z in (.3235, 1.4195):
            for x in (x0 + s * .011, x1 - s * .011):
                cheville(t, (x, -.180, z + .004 * s), (0, -1, 0), .0038, .0022, "BoisBout")
        for k, (a, b) in enumerate(((.344, .675), (.691, 1.062), (1.078, 1.399))):
            vieux = s > 0 and k == 1
            vitre(t, (xm, -.1685, (a + b) / 2), MUR, .208, b - a + .006, mat="VerreSauge" if s < 0 and k == 2 else "Verre", nx=8, ny=10)
            if vieux:                                                                          # carreau fêlé, repris au plomb
                q = [(x0 + .030, a + .05), (x0 + .075, a + .12), (x0 + .105, a + .19), (x0 + .165, a + .235), (x0 + .238, a + .33)]
                for w in (-.1662, -.1708):
                    tube(t, [(p[0], w, p[1]) for p in q], 1., "Plomb", plat=(.0055, .0018), haut=(0, -1, 0), use=.5)
                vis(t, (q[2][0], -.1712, q[2][1]), (0, -1, 0), .0045, "Plomb")
        for z in (.42, .87, 1.32):                                                             # paumelles à boules
            xc = s * .2755
            galbe(t, [(0, -.034), (.003, -.0325), (.0042, -.029), (.0028, -.026), (.0052, -.025), (.0052, -.0005), (.0046, 0), (.0052, .0005), (.0052, .025), (.0028, .026), (.0042, .029), (.003, .0325), (0, .034)], (xc, -.1835, z), "Laiton", 10, use=.5)
            for c in (-1, 1):
                plaque(t, [(0, -.022), (c * .016, -.022), (c * .018, 0), (c * .016, .022), (0, .022)], .0018, "Laiton", (xc, -.1795, z), MUR, .0004)
                for dz in (-.014, .014):
                    vis(t, (xc + c * .0115, -.181, z + dz), (0, -1, 0), .0022)
    galbe(t, [(.0095, 0), (.0095, .0015), (.0035, .0025), (.003, .009), (.0052, .011), (.0088, .014), (.0092, .018), (.006, .0215), (0, .0225)], (.019, -.1797, .872), "Laiton", 16, MUR, use=.7)
    plaque(t, courbe([(0, -.020), (.006, -.014), (.0042, -.006), (.0075, .002), (.0055, .012), (0, .018), (-.0055, .012), (-.0075, .002), (-.0042, -.006), (-.006, -.014), (0, -.020)], 3)[:-1], .0018, "Laiton", (.019, -.1796, .815), MUR, .0004)
    # La clé et son ruban indigo.
    tube(t, [(.019, -.178, .817), (.019, -.205, .817)], .0023, "Laiton", 8, use=.7)
    boule(t, (.019, -.198, .817), .0036, "Laiton", 10, 5)
    for a in (pi / 2, pi * 7 / 6, pi * 11 / 6):
        anneau(t, (.019 + .0068 * cos(a), -.2115, .817 + .0068 * sin(a)), .0056, .0015, "Laiton", n=12, cotes=6, use=.7)
    boule(t, (.019, -.2065, .817), .0035, "Laiton", 8, 5)
    for c, l in ((-1, .105), (1, .088)):
        ruban(t, courbe([(.019, -.2115, .8065), (.019 + c * .006, -.2125, .79), (.019 + c * .004, -.2085, .76), (.019 + c * .012, -.2100, .8065 - l)], 5), .011, "LinIndigo", haut=(0, -1, 0))
    for y in (-.163, .158):
        poutre(t, (-.276, y, 1.4615), (.276, y, 1.4615), .030, .036, B, chanfrein=.003, brut=.4, fente=False, use=.4, bouts=(False, False))
    # Haut : plafond, corniche à larmier, fronton à la sauge.
    planche(t, (-.315, 0, 1.487), (.315, 0, 1.487), .37, .018, B, use=.2)
    corniche = profil([(.046, 0), (.046, .010)], [(.046, .010), (.040, .013), (.037, .020), (.031, .024)], [(.029, .026), (.026, .040), (.014, .050), (.004, .054)], [(.004, .054), (.0, .058), (.0, .068), (.004, .072)], [(.012, .073), (.090, .073)], [(.090, .073), (.090, 0)], n=3)
    cadre(t, (0, 0, 1.470), SOL, .700, .420, corniche, B, pas=.07, use=.6)
    planche(t, (-.27, 0, 1.532), (.27, 0, 1.532), .26, .012, B, use=.1, sale=.5)
    u = np.linspace(-1, 1, 33)
    C = np.concatenate([[(-.262, 0), (.262, 0)], np.stack([u[::-1] * .262, (.007 + .051 * np.exp(-(u / .34) ** 2) + .012 * np.exp(-((np.abs(u) - .93) / .06) ** 2))[::-1]], 1)])
    plaque(t, C, .016, B, (0, -.176, 1.5415), MUR, .002, fil=0, use=.5)
    for s in (-1, 1):
        feuille_relief(t, (s * .012, -.1915, 1.558), incline(MUR, (0, 1, 0), s * 1.28), .118, .030, .006, B, n=16, m=6, use=.65, tige=0)
    etoile(t, (0, -.1917, 1.5685), MUR, .0225, .016, .006, .006, "Laiton")
    for k, p in enumerate(((0, .01, .3005), (-.145, .01, .7805), (.145, .01, .7805), (0, .01, 1.1305)), 1):
        t.ancre(f"objet{k}", p)
    return t.volume((0, 0, .80), (.66, .385, 1.60))


def Cloche():
    """Globe de verre sur socle tourné : ce qu'on ne veut ni perdre ni laisser à la poussière."""
    t = Toile("Cloche", 704)
    for k in range(3):
        a = k * TAU / 3 + pi / 2
        boule(t, (.064 * cos(a), .064 * sin(a), .0065), .0075, "Laiton", 12, 6, .88)
    galbe(t, profil([(.0, .010), (.072, .010)], [(.072, .010), (.082, .0125), (.084, .0165), (.080, .020)], [(.080, .020), (.0735, .0235), (.0725, .0275)], [(.0725, .0275), (.0755, .0290), (.0762, .0315), (.0745, .0340)], [(.0745, .0340), (.071, .0345), (.071, .0310), (.0655, .0310), (.0655, .0345), (.0, .0345)], n=4), (0, 0, 0), "ChenePatine", 48, use=lambda a, s, z: .25 + .45 * (np.abs(z - .0155) < .003) + .3 * (np.abs(z - .0315) < .002) + .5 * np.exp(-((a - 4.4) / .25) ** 2) * (z < .02), sale=lambda a, s, z: .5 * (np.abs(z - .0250) < .002), dr=lambda a, s, z: -.0022 * np.exp(-((a - 4.4) / .07) ** 2) * (np.abs(z - .0165) < .003))
    galbe(t, [(.0738, .0330), (.0752, .0335), (.0758, .0350), (.0752, .0368), (.0730, .0372), (.0718, .0360), (.0715, .0330)], (0, 0, 0), "Laiton", 48, use=.6)
    for k in range(4):
        vis(t, (.0757 * cos(k * pi / 2 + .6), .0757 * sin(k * pi / 2 + .6), .0351), (cos(k * pi / 2 + .6), sin(k * pi / 2 + .6), 0), .0017)
    galbe(t, profil([(.064, .034), (.0635, .037), (.060, .0392), (.045, .0402), (.0, .0408)], n=4), (0, 0, 0), "LinIndigo", 40, dr=lambda a, s, z: .0006 * np.sin(a * 11 + s * 90), use=.1)
    dehors = courbe([(.0685, .033), (.0685, .08), (.0690, .13), (.0680, .165), (.0630, .195), (.0520, .218), (.0340, .2335), (.0150, .2400), (.0055, .2415)], 4)
    dedans = courbe([(.0045, .2385), (.0145, .2372), (.0325, .2310), (.0500, .2160), (.0607, .1940), (.0657, .165), (.0667, .13), (.0662, .08), (.0662, .033)], 4)
    galbe(t, np.concatenate([dehors, dedans, dehors[:1]]), (0, 0, 0), "Verre", 48, use=0., dr=lambda a, s, z: .0005 * np.sin(a * 3 + z * 40))
    galbe(t, profil([(.0, .2375), (.0052, .2385), (.0048, .2435)], [(.0048, .2435), (.0095, .2470), (.0105, .2520), (.0080, .2570), (.0030, .2595), (.0, .2600)], n=3), (0, 0, 0), "VerreNacre", 20, use=0.)
    t.ancre("objet", (0, 0, .0410))
    return t


# -- papiers, cordons, feuilles ----------------------------------------------------------
CARTE = ((.30, .54), (.44, .70), (.66, .56), (.52, .42))                       # les quatre étapes peintes sur la carte, v vers le haut


def feuillet(t, o, R, larg, haut, angle=0., mat="Page", leve=.010, boucle=.012, boite=(0, 0, 1, 1), e=.0006, nx=12, ny=14, sale=0.):
    """Feuille de papier punaisée par le haut : le bas se soulève, un coin se roule. Rend la fonction qui lit un point de la feuille."""
    g = int(t.h(0, 1e6))
    coin = t.h.signe()
    ca, sa = cos(angle), sin(angle)

    def lit(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        x, y = (u - .5) * larg, (v - .92) * haut
        b = np.clip((u if coin > 0 else 1 - u) * .8 + (1 - v) - 1.15, 0, 1)
        w = .0008 + leve * (1 - v) ** 2 * (.7 + .3 * np.sin(u * 5 + g)) + boucle * b ** 1.6 * 4 + .0016 * (1 + nuage(np.stack([u * 3, v * 3, u * 0 + g % 97], -1), 1, g, 2))
        x, y = x - b * .05 * coin * larg, y + b * .05 * haut
        return np.stack([x * ca - y * sa, x * sa + y * ca, w], -1)
    u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny))
    bu, bv = .006 * nuage(np.stack([v * 9, v * 0, v * 0], -1), 1, g + 1, 3), .006 * nuage(np.stack([u * 9, u * 0, u * 0], -1), 1, g + 2, 3)
    G = lit(u + bu * ((u == 0) | (u == 1)), v + bv * ((v == 0) | (v == 1)))
    a, b, c, d = boite
    sandwich(t, place(G + (0, 0, e), o, R), place(G, o, R), mat, uv=np.stack([a + u * (c - a), b + v * (d - b)], -1), use=.05, sale=sale)
    return lambda u, v: place(lit(u, v) + vec(0, 0, e), o, R)


def sechee(t, p, R, long, large, angle, mat="Sauge", lobes=None, dents=.06, n=9, queue=True):
    """Feuille pressée : presque à plat, queue collée au papier."""
    d, w = vec(-sin(angle), cos(angle), 0), vec(0, 0, 1)
    p = vec(p)
    feuille(t, p, place(d, R=R), place(w, R=R), long, large, mat, creux=.05, retombe=-.02, n=n, dents=dents, lobes=lobes, sale=.05)
    if queue:
        q = vec(cos(angle), sin(angle), 0)
        tube(t, [p + place(-d * long * .32 + q * long * .03 + w * .0004, R=R), p + place(-d * long * .15 + w * .0008, R=R), p + place(d * long * .35 + w * .0012, R=R)], [.0011, .0009, .0004], "TigeBois", 5, use=0.)


def penne(t, L, large, mat="FleurNacre", haut=(0, 0, 1), barbes=34, rachis="Corde", sombre=.35, depart=.24):
    """Vraie plume d'oiseau : tuyau, puis des barbes une à une, deux fentes, duvet au pied."""
    L = courbe(L, 8)
    n = len(L)
    K = _reperes(L, haut)
    T = unit(np.gradient(L, axis=0))
    long = np.linalg.norm(np.diff(L, axis=0), axis=1).sum()
    tube(t, L, np.linspace(.011, .002, n) * long, rachis, 6, use=.3)
    lu = lambda A, s: np.array([np.interp(s, np.linspace(0, 1, n), A[:, i]) for i in range(3)])
    P, F, V, sal = [], [], [], []
    for c in (-1, 1):
        for k in range(barbes):
            s = depart + (1 - depart) * (k + .3 * t.h()) / barbes
            x = (s - depart) / (1 - depart)
            l = large * (sin(pi * min(1, x * .86 + .14) ** .9) ** .55) * (.62 if c > 0 else 1.) * t.h(.93, 1.03)
            if x < .12:
                l *= .55 + 3 * x
            p, a, cote, nor = lu(L, s), unit(lu(T, s)), lu(K[:, 0], s), lu(K[:, 1], s)
            ang = .95 - .45 * x + (.16 if k in (barbes // 3, barbes * 2 // 3) else 0)
            pas = long * (1 - depart) / barbes * .62
            base = len(P)
            for j in range(5):
                f = j / 4
                an = ang * (1 - .30 * f)
                q = p + (cote * c * sin(an) + a * cos(an)) * l * f + nor * (.05 * l * f * (1 - f) * 4 - .10 * l * f * f)
                e = a * pas * (1 - .75 * f ** 3)
                P += [q - e, q + e]
                V += [(.5 + c * f * .45, s), (.5 + c * f * .45, s + .02)]
                sal += [sombre * ((sin(s * 31) > .35) * .8 + .5 * (f > .8))] * 2
            for j in range(4):
                b = base + 2 * j
                F.append((b, b + 2, b + 3, b + 1) if c > 0 else (b, b + 1, b + 3, b + 2))
    F = np.array(F)
    t.pose(np.array(P), F, np.array(V)[F], mat, 0., np.clip(sal, 0, 1))


def brin_sauge(t, p, d, n, long=.22, paires=7, mat="Sauge", ouvre=.85):
    """Brin de sauge : tige et feuilles par paires croisées, plus petites vers le bout."""
    p, d, n = vec(p), unit(d), unit(n)
    c = np.cross(d, n)
    L = courbe([p, p + d * long * .4 + n * long * .03, p + d * long * .8 + n * long * .02 + c * long * .03, p + d * long + c * long * .05], 5)
    tube(t, L, np.linspace(.0019, .0009, len(L)), "TigeBois", 6, use=0.)
    for k in range(paires):
        s = .14 + .82 * k / (paires - 1)
        q = np.array([np.interp(s, np.linspace(0, 1, len(L)), L[:, i]) for i in range(3)])
        l = long * (.34 - .17 * s) * t.h(.9, 1.1)
        for e in (-1, 1):
            lat = c * e if k % 2 else unit(c * e * .8 + n * .7)
            feuille(t, q, d * (.55 + .5 * s) + lat * ouvre, n + lat * t.h(-.3, .3), l, l * .36, mat if s < .8 else "SaugeTendre", n=7, dents=.05, retombe=t.h(.1, .35), use=.1 + .3 * s, sale=t.h(0, .2))


# -- murs qui racontent --------------------------------------------------------------------
def CarteMurale():
    """Carte d'exploration sous cadre ouvert : quatre étapes, un cordon indigo, des épingles de laiton."""
    t = Toile("CarteMurale", 705)
    mo = profil([(0, 0), (0, .020)], [(0, .020), (.004, .026), (.011, .029), (.018, .027), (.022, .022)], [(.022, .020), (.034, .019), (.044, .024), (.050, .030)], [(.050, .0315), (.057, .0315)], [(.057, .0315), (.062, .027), (.064, .019), (.070, .016)], [(.070, .016), (.070, 0)], n=3)
    cadre(t, (0, 0, 0), MUR, 1.30, .95, mo, "Chene", pas=.06, use=.55, sale=.04)
    for x in (-1, 1):
        for z in (-1, 1):                                                                      # clé d'onglet et chevilles à chaque coin
            a = -x * z * pi / 4
            K = incline(MUR, (0, 1, 0), a)
            plaque(t, [(-.030, -.0022), (.030, -.0022), (.030, .0022), (-.030, .0022)], .0016, "ChenePatine", (x * .610, -.0183, z * .435), K, .0003, fil=0, use=.3)
            for d in (-1, 1):
                cheville(t, (x * (.609 + .018 * d) - 0, -.0185, z * (.434 - .018 * d)), (0, -1, 0), .0042, .003, "ChenePatine")
    for k in range(5):
        z = -.336 + k * .168
        planche(t, (-.590, -.0065, z), (.590, -.0065, z), .167, .009, "Chene", haut=(0, -1, 0), pas=.3, use=.2, sale=.2)
    # La carte : pliée autrefois en huit, tenue par quatre clous, un coin se relève.
    LX, LZ = 1.150, .800
    plis = lambda u, v: .0030 * (np.exp(-(np.abs(u - .25) / .03)) - np.exp(-(np.abs(u - .5) / .03)) + np.exp(-(np.abs(u - .75) / .03)) - .8 * np.exp(-(np.abs(v - .5) / .04)))

    def carte(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        b = np.clip(u - v - .80, 0, 1)
        w = .0165 + plis(u, v) + .0024 * nuage(np.stack([u * 6, v * 4, u * 0], -1), 1, 5, 3) + 2.2 * b ** 2
        return np.stack([(u - .5) * LX - b * .10, (v - .5) * LZ + b * .10, w], -1)
    us = np.unique(np.concatenate([np.linspace(0, 1, 33), [.235, .265, .485, .515, .735, .765], np.linspace(.86, 1, 7)]))
    vs = np.unique(np.concatenate([np.linspace(0, 1, 23), [.48, .52], np.linspace(0, .14, 6)]))
    u, v = np.meshgrid(us, vs)
    G = carte(u, v)
    bord = (u == 0) | (u == 1), (v == 0) | (v == 1)
    G[..., 0] += bord[0] * .0022 * nuage(G * 30, 1, 8, 3)
    G[..., 1] += bord[1] * .0022 * nuage(G * 30, 1, 9, 3)
    sandwich(t, place(G + (0, 0, .0004), R=MUR), place(G - (0, 0, .0004), R=MUR), "Carte", uv=np.stack([u, v], -1), use=.1)
    for a, b in ((.018, .975), (.982, .975), (.018, .025), (.90, .022)):
        p = place(carte(a, b), R=MUR)
        tube(t, [p + (0, .012, 0), p], .0012, "Laiton", 5)
        vis(t, p + (0, -.0002, 0), (0, -1, 0), .0052)
    # Épingles, cordon enroulé d'une étape à l'autre, fil qui pend avec son plomb.
    tetes = []
    for k, (a, b) in enumerate(CARTE):
        p = place(carte(a, b), R=MUR)
        tetes.append((p, epingle(t, p + (0, .004, 0), (0, -1, .22), .024, .0062)))
    bouts = [p + (h - p) * .52 for p, h in tetes]
    ligne = []
    for k, c in enumerate(bouts):
        d = unit(tetes[k][1] - tetes[k][0])
        e1, e2 = _reperes(np.array([c, c + d]), (0, 0, 1))[0]
        for j in range(15):
            a = j * TAU * 2.0 / 14 + k
            ligne.append(c + (e1 * cos(a) + e2 * sin(a)) * .0026 + d * (.0042 * (j / 14 - .5)))
        if k < 3:
            suite = bouts[k + 1]
            for s in np.linspace(.08, .92, 9):
                ligne.append(c * (1 - s) + suite * s - vec(0, 0, .034 * sin(pi * s)) + vec(0, -.004 * sin(pi * s), 0))
    c = bouts[3]
    ligne += [c + (.004, -.001, -.006), c + (.006, 0, -.035), c + (.004, .0015, -.080), c + (.005, .002, -.122)]
    corde(t, ligne, .0021, "LinIndigo", 3, 48, 4, use=.2)
    f = ligne[-1]
    galbe(t, [(0, -.030), (.0022, -.024), (.0052, -.012), (.0060, -.005), (.0040, -.001), (.0022, .001), (.0026, .003), (0, .004)], f, "Laiton", 12, use=.5)
    # Un fanion par étape atteinte, et deux souvenirs glissés dans la feuillure.
    for k, (p, h) in enumerate(tetes[:3]):
        m = ("LinAmbre", "LinSauge", "Lin")[k]
        tube(t, [h - (0, 0, .002), h + (0, -.001, .034)], .0008, "Laiton", 5)
        x, y = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-.5, .5, 4))
        G = np.stack([h[0] + x * .026, h[1] - .001 + .0025 * np.sin(x * 5 + k), h[2] + .024 + y * .017 * (1 - .82 * x)], -1)
        sandwich(t, *epais(G, .0007), m)
    lit = feuillet(t, (.505, -.030, -.255), MUR, .115, .150, -.10, boite=(0, 0, 1, 1), leve=.004, boucle=.016)
    epingle(t, lit(.5, .93), (0, -1, .1), .008, .0042)
    sechee(t, (-.545, -.032, -.335), MUR, .115, .044, -.35, "Sauge")
    for s in (.02, .07):
        a = place((-.545 + sin(.35) * s, -.335 + cos(.35) * s, .0330), R=MUR)
        ruban(t, [a + (-.013, .0015, .005), a + (0, -.0016, 0), a + (.013, .0015, -.005)], .0055, "Enduit", haut=(0, -1, 0), e=.0005, n=3)
    return t


def coquille(t, o, R, r=.016, tours=2.3, mat="Faience"):
    """Petite coquille d'ammonite : spirale qui grossit, côtes serrées."""
    a = np.linspace(0, tours * TAU, int(tours * 26))
    k = np.exp((a - a[-1]) * .17)
    L = np.stack([np.cos(a) * r * k, np.sin(a) * r * k, a * 0], 1)
    membre(t, L, r * .46 * k, r * .40 * k, mat, 12, (0, 0, 1), dr=lambda b, s: r * .035 * np.sin(np.interp(s, np.linspace(0, 1, len(a)), a) * 9 * k[(s * (len(a) - 1)).astype(int)] ** 0) * np.interp(s, np.linspace(0, 1, len(a)), k), use=lambda b, s: .3 + .4 * np.sin(b), sale=lambda b, s: .35 * (1 - np.abs(np.sin(b))) + .2, o=o, R=R)


def TableauDecouvertes():
    """Tableau de liège et de lin : feuilles pressées, croquis, plume, pierre ficelée, coquille. Chaque chose a son épingle."""
    t = Toile("TableauDecouvertes", 706)
    mo = profil([(0, 0), (0, .016)], [(0, .016), (.005, .022), (.013, .023), (.019, .019)], [(.019, .0175), (.033, .0175)], [(.033, .0175), (.038, .021), (.043, .017), (.046, .011)], [(.046, .011), (.046, 0)], n=3)
    cadre(t, (0, 0, 0), MUR, 1.10, .80, mo, "ChenePatine", pas=.07, use=.6, sale=.04)
    for x in (-1, 1):
        for z in (-1, 1):
            C = [(0, 0), (.062, 0), (.066, .0105), (.060, .021), (.030, .0215), (.0215, .030), (.021, .060), (.0105, .066), (0, .062)]
            K = np.array([MUR[0] * -x, MUR[1] * -z, MUR[2]])
            C2 = np.array(C) * (-x, -z)
            plaque(t, C2, .0016, "Laiton", (x * .5445, -.0228, z * .3945), MUR, .0004, use=.4)
            for q in ((.0115, .0115), (.050, .0105), (.0105, .050)):
                vis(t, (x * (.5445 - q[0]), -.0243, z * (.3945 - q[1])), (0, -1, 0), .0034)
    u, v = np.meshgrid(np.linspace(-.507, .507, 34), np.linspace(-.357, .357, 24))
    w = .0105 + .0009 * nuage(np.stack([u, v, u * 0], -1), 22, 4, 3)
    sandwich(t, place(np.stack([u, v, w], -1), R=MUR), place(np.stack([u, v, w * 0 + .001], -1), R=MUR), "PierreFoyer", use=.15, sale=.25 * (nuage(np.stack([u, v, u * 0], -1), 40, 6, 2) > .28))
    _serre(t, len(t.T) - 1, "PierreFoyer", 5.)                                                  # grain de liège, pas de roche
    # Le tiers droit est tendu de lin, tenu par des semences ; deux rubans s'y croisent.
    u, v = np.meshgrid(np.linspace(.170, .505, 20), np.linspace(-.352, .352, 32))
    w = .0138 + .0012 * nuage(np.stack([u, v * .6, u * 0], -1), 14, 9, 3) + .0010 * np.exp(-((u - .172) / .008) ** 2)
    sandwich(t, place(np.stack([u + .0012 * np.sin(v * 60) * (u < .171), v, w], -1), R=MUR), place(np.stack([u, v, w - .0022], -1), R=MUR), "Lin", use=.1)
    for z in np.linspace(-.335, .335, 12):
        vis(t, (.1765 + t.h(-.001, .001), -.0150, z), (0, -1, 0), .0032)
    for s in (-1, 1):
        q = np.array([(.190 if s > 0 else .490, -.0168, -.340), (.34, -.0185 - .0016 * (s > 0), 0), (.490 if s > 0 else .190, -.0168, .340)])
        ruban(t, courbe(q, 8), .013, "LinSauge", haut=(0, -1, 0), e=.0009, n=4, bombe=.0006)
    vis(t, (.34, -.0207, 0), (0, -1, 0), .0060)

    for x, z, l, h, a, k in ((-.345, .318, .205, .265, .05, {}), (-.105, .010, .180, .235, -.07, dict(leve=.015)), (.040, .322, .165, .215, .09, {}), (.330, .305, .195, .250, -.05, dict(leve=.006)), (.350, -.060, .165, .215, .11, dict(leve=.012)), (-.350, -.030, .225, .190, -.04, dict(mat="Carte", boite=(.20, .34, .74, .80), leve=.012))):
        lit = feuillet(t, (x, -.0155 if x > .17 else -.0112, z), MUR, l, h, a, **k)
        for q in ((.5,) if l < .2 else (.12, .88)):
            epingle(t, lit(q, .93) + (0, .0005, 0), (0, -1, .15), .0095, .0046, t.h.parmi(("Laiton", "Laiton", "Cuivre")))
    # Feuilles pressées sous des bandes de papier.
    erable = (.10, .55, .30, .95, .42, .70, .22, .34, .05)
    for x, z, l, w, a, m, lo in ((-.205, .300, .105, .038, .2, "Sauge", None), (-.160, .215, .080, .066, -.35, "FeuilleMorte", erable), (-.478, -.060, .100, .035, .25, "SaugeTendre", None), (.100, .060, .092, .074, .3, "Lierre", (.25, .9, .6, 1., .55, .6, .35, .18, .05)), (.145, -.120, .088, .030, -.3, "FleurAmbre", None)):
        f = .0118
        sechee(t, (x, -f, z), MUR, l, w, a, m, lo, n=12 if lo else 9)
        d = vec(-sin(a), cos(a)) * l * -.16
        q = vec(x + d[0], -f - .0019, z + d[1])
        ruban(t, [q + (-.012 * cos(a), .0022, -.012 * sin(a)), q, q + (.012 * cos(a), .0022, .012 * sin(a))], .005, "Enduit", haut=(0, -1, 0), e=.0005, n=3)
    # Plume, pierre ficelée, coquille, fil qui relie deux trouvailles.
    penne(t, [(-.010, -.0165, -.345), (.006, -.0190, -.28), (.028, -.0190, -.20), (.062, -.0150, -.135)], .026, "FleurNacre", haut=(0, -1, 0), sombre=.8)
    p = vec(-.003, -.0165, -.305)
    ruban(t, [p + (-.014, .005, .004), p + (-.002, -.0035, 0), p + (.013, .005, -.004)], .006, "Enduit", haut=(0, -1, 0), e=.0005, n=3)
    c = vec(-.215, -.0270, -.285)
    bloc(t, c, (.056, .026, .040), "Ardoise", tourne((0, 1, 0), .35), arrondi=.0115, eclat=.002, relief=.003, maille=.012, use=.4)
    h = epingle(t, (-.212, -.0105, -.205), (0, -1, .25), .012, .005)
    for ax, r in (((.35, 0, 1.), (.0315, .0165)), ((1., 0, -.35), (.0235, .0165))):
        K = _reperes(np.array([c, c + unit(ax)]), (0, 1, 0))[0]
        a = np.arange(19) * TAU / 18
        corde(t, c + np.cos(a)[:, None] * K[0] * r[0] * .99 + np.sin(a)[:, None] * K[1] * r[1] * .99, .0012, "Corde", 2, 36, 3)
    corde(t, courbe([c + (-.006, -.002, .0235), h + (-.004, .006, -.030), h + (0, .004, 0), h + (.005, .006, -.030), c + (.008, -.002, .0225)], 6), .0012, "Corde", 2, 36, 3)
    coquille(t, (-.395, -.0190, -.305), MUR, .021)
    q = vec(-.395, -.0285, -.305)
    tube(t, courbe([(-.430, -.0105, -.300), (-.418, -.0265, -.302), q + (0, -.002, 0), (-.372, -.0265, -.308), (-.360, -.0105, -.310)], 5), .0009, "Laiton", 5)
    a, b = vec(-.438, -.0190, .296), vec(-.105, -.0210, -.004)
    L = [a * (1 - s) + b * s - vec(0, .006 * sin(pi * s), .030 * sin(pi * s)) for s in np.linspace(0, 1, 16)]
    corde(t, L, .0011, "LinIndigo", 2, 36, 3)
    return t


def Journal():
    """Grand livre ouvert : deux liasses de feuilles, une page qui se soulève, signet d'ambre, plume et brin oublié."""
    t = Toile("Journal", 707)
    X, Y = np.meshgrid(np.concatenate([np.linspace(-.258, -.024, 14), np.linspace(-.017, .017, 7), np.linspace(.024, .258, 14)]), np.linspace(-.179, .179, 21))
    dos = .0052 * np.exp(-(X / .016) ** 4)
    coin = np.clip((np.abs(X) - .235) / .023, 0, 1) * np.clip((np.abs(Y) - .157) / .022, 0, 1)
    X2, Y2 = X - np.sign(X) * coin * .006, Y - np.sign(Y) * coin * .006
    bord = (np.abs(X) > .2579) | (np.abs(Y) > .1789)
    z = .0050 + dos + .0004 * nuage(np.stack([X, Y, X * 0], -1), 30, 3, 2) - .0013 * bord + .0022 * coin
    sandwich(t, np.stack([X2, Y2, z], -1), np.stack([X2, Y2, .0003 + dos * .8 + .0010 * bord + .0015 * coin], -1), "Cuir", use=.15 + .7 * bord + .5 * coin, sale=.15)

    def dessus(s, c, H):
        """Hauteur d'une liasse de H mètres, à la distance s (0 au pli, 1 au bord)."""
        return .0062 + H * (1 - np.exp(-s / .045)) * (1 - .16 * s ** 2) + (.006 * np.exp(-((s - .16) / .11) ** 2)) * H / .03
    for c, H, feuilles in ((-1, .026, 8), (1, .020, 7)):
        for k in range(1, feuilles + 1):
            haut = k == feuilles
            nx, ny = (26, 22) if haut else (12, 9)
            s, v = np.meshgrid(np.linspace(0, 1, nx) ** 1.25, np.linspace(0, 1, ny))
            g = t.graine * 10 + k + 50 * (c > 0)
            lar, hau = .247 + t.h(-.0016, .0012), .172 + t.h(-.0010, .0010)
            onde = nuage(np.stack([s * 2.2, v * 3.2, s * 0 + c * 3], -1), 1, 77, 3)
            f = k / feuilles
            h = lambda q: dessus(s, c, H * q) + .0052 * q * onde * s * (.3 + .7 * s) + .0010 * q * np.sin(v * 21 + c) * s ** 2
            e = H / feuilles * .84
            zt = h(f)
            if haut and c > 0:                                                                  # la page de droite se gondole et rebique
                zt = zt + .030 * np.clip(s + (1 - v) * .55 - 1.12, 0, 1) ** 1.5
            zb = h((k - 1) / feuilles) + .0002 if not haut else zt - np.minimum(.0009, e)
            r = nuage(np.stack([v * 30, s * 0, s * 0 + g], -1), 1, g, 3) * .0008 * (s == 1)
            x, y = c * (.0016 + s * lar + r), (v - .5) * 2 * hau * (1 + .004 * np.sin(k * 2.3))
            A, B = np.stack([x, y, zt], -1), np.stack([x, y, np.minimum(zb, zt - .0004)], -1)
            uu = np.stack([(s if c > 0 else 1 - s), v], -1)
            if c < 0:
                A, B, uu = A[:, ::-1], B[:, ::-1], uu[:, ::-1]
            sandwich(t, A, B, "Page", uv=uu if haut else np.stack([.05 + .9 * uu[..., 0], .045 + .02 * uu[..., 1]], -1), use=.1, sale=0. if haut else .10 + .25 * (k % 3 == 0))
    # Signet : du pli au bord, puis sur la table.
    zs = lambda s, q: dessus(s, 1, .020) + q
    L = courbe([(.004, .168, .0125), (.010, .120, zs(.05, .0015)), (.022, .05, zs(.10, .0022)), (.030, -.05, zs(.13, .0030)), (.036, -.130, zs(.16, .0030)), (.040, -.172, zs(.17, .0012)), (.042, -.182, .018), (.043, -.186, .008), (.046, -.196, .0012), (.056, -.222, .0009), (.060, -.246, .0009)], 5)
    ruban(t, L, .0125, "LinAmbre", e=.0009, n=5, bombe=.0005, use=.2)
    for s in (-1, 1):                                                                            # bout coupé en queue d'hirondelle
        ruban(t, [(.060 + s * .0032, -.245, .0009), (.0605 + s * .0040, -.256, .0009)], [.0060, .0016], "LinAmbre", n=3)
    # Lanière de cuir et son bouton, rabattue à gauche.
    L = courbe([(-.225, .045, .0030), (-.262, .043, .0022), (-.285, .030, .0016), (-.300, .004, .0016), (-.296, -.030, .0016), (-.285, -.060, .0016)], 5)
    ruban(t, L, np.linspace(.014, .010, len(L)), "Cuir", e=.0024, n=4, use=.4)
    vis(t, (-.285, -.058, .0026), (0, 0, 1), .0055)
    # Une plume posée en travers, un brin de sauge mis à sécher.
    za = dessus(np.array(.45), 1, .020)
    penne(t, [(.118, -.118, za + .0125), (.128, -.060, za + .0100), (.150, .020, za + .0092), (.186, .098, za + .0125)], .021, "FleurNacre", sombre=.9, barbes=40)
    zg = dessus(np.array(.55), -1, .026)
    sechee(t, (-.118, -.120, zg + .0040), SOL, .088, .031, .5, "Sauge", n=10)
    sechee(t, (-.108, -.126, zg + .0052), SOL, .070, .025, -.35, "SaugeTendre", n=10)
    return t


def PoteauDesJours():
    """Montant de porte où la maison compte ses jours : douze entailles au couteau, des marques peintes, un brin de sauge."""
    t = Toile("PoteauDesJours", 708)
    h, LX, LY = t.h, .16, .10
    jours = []
    z = .930
    for k in range(12):
        jours.append((z, h(.0045, .0085), h(.007, .0125), h(.040, .088) if k not in (4, 9) else h(.112, .124), h(-.09, .09)))
        z += h(.034, .070)
    zs = set(np.round(np.concatenate([np.linspace(0, .9, 13), np.linspace(.9, z + .02, 16), np.linspace(z + .02, 2.1, 8), [.004, 2.096]]), 5))
    nx = 25
    x = np.linspace(-.5, .5, nx)
    for zi, e, *_ in jours:
        for q in (-1.7, -1, -.45, 0, .45, 1, 1.7):
            zs.add(round(zi + q * e, 5))
    zs = np.array(sorted(zs))
    zs = zs[np.r_[True, np.diff(zs) > 6e-4]]
    # Contour : face avant (nx points de gauche à droite), puis côté droit, dos, côté gauche.
    ch = lambda s: .0035 + .0125 * np.clip((s - .20) / .05, 0, 1) * np.clip((1.98 - s) / .05, 0, 1)
    A, U, Sa = [], [], []
    for s in zs:
        c, cg = ch(s), .0045
        fx = -LX / 2 + cg + (x + .5) * (LX - c - cg)
        fy = np.full(nx, -LY)
        us, sa = np.full(nx, .16), np.zeros(nx)
        rond = np.minimum(1, np.abs(s - 1.25) / .45)
        for zi, e, prof, lar, pente in jours:
            dx = fx + LX / 2
            dz = s - zi - pente * dx
            creux = np.clip(1 - np.abs(dz) / e, 0, 1) * np.clip(1.25 * (1 - (dx / lar) ** 2), 0, 1) * (dx < lar)
            fy += prof * creux
            sa = np.maximum(sa, .85 * (creux > .55) * 1.)
            us = np.maximum(us, .95 * (np.abs(np.abs(dz) / e - 1) < .25) * (dx < lar))
        us = np.maximum(us, .55 * (1 - rond) * (x < -.1))
        cote = [(LX / 2, -LY + c), (LX / 2, -LY * .55), (LX / 2, -.004), (LX / 2 - .004, 0), (0, 0), (-LX / 2 + .004, 0), (-LX / 2, -.004), (-LX / 2, -LY * .55), (-LX / 2, -LY + .0045)]
        e0 = max((prof * .8 * max(0, 1 - abs(s - zi) / e) for zi, e, prof, lar, _ in jours), default=0)
        cote[-1] = (-LX / 2 + e0, -LY + .0045 + e0 * .5)
        P = np.concatenate([np.stack([fx, fy], 1), cote])
        A.append(np.c_[P, np.full(len(P), s)])
        U.append(np.concatenate([us, [.7, .2, .3, .2, .1, .2, .3, .25, .8]]))
        Sa.append(np.concatenate([sa + .45 * max(0, 1 - s / .10), np.full(9, .45 * max(0, 1 - s / .10))]))
    A = np.array(A)
    bosse = nuage(A * vec(1, 1, .25), 16, 31, 3) * .0016
    A[..., 1] -= bosse * (A[..., 1] < -.02)
    A[..., 0] += .0012 * nuage(A * vec(0, 0, 1), 3, 8, 2)
    t.peau(A, "Chene", bout="BoisBout", use=np.array(U).ravel(), sale=np.clip(Sa, 0, 1).ravel())
    face = lambda a, b, w=0.: (a, -LY - w - .0002, b)
    # Marques peintes au doigt ou au pinceau, à droite des entailles qui ont compté.
    def touche(pts, ep, mat):
        L = courbe([face(*p, .0004) for p in pts], 4) if len(pts) > 2 else np.array([face(*p, .0004) for p in pts])
        n = len(L)
        s = np.linspace(0, 1, n)
        tube(t, L, ep * (.55 + .45 * np.sin(pi * (.12 + .8 * s))), mat, 6, use=.1, plat=None)
    marques = {0: "point", 2: "feuille", 4: "soleil", 6: "vague", 7: "point", 9: "etoile", 11: "feuille"}
    for k, (zi, e, prof, lar, pente) in enumerate(jours):
        m = marques.get(k)
        xm = min(.055, -LX / 2 + lar + .020)
        zm = zi + pente * lar
        if m == "point":
            for q in range(2):
                galbe(t, [(.0052, -.0012), (.0045, .0006), (.0025, .0011), (0, .0012)], face(xm + .013 * q, zm + .002 * q), "LinIndigo", 12, MUR, dr=lambda a, s, z: .0007 * np.sin(a * 3 + 1), use=0.)
        elif m == "feuille":
            for s in (-1, 1):
                touche([(xm - .010, zm - .006), (xm, zm + .0045 * s), (xm + .014, zm + .006)], .0011, "Volet")
            touche([(xm - .014, zm - .009), (xm + .010, zm + .004)], .0009, "Volet")
        elif m == "soleil":
            galbe(t, [(.0058, -.0012), (.0052, .0007), (0, .0012)], face(xm, zm), "LinAmbre", 14, MUR, use=0.)
            for q in range(8):
                a = q * pi / 4 + .2
                touche([(xm + .009 * cos(a), zm + .009 * sin(a)), (xm + .0145 * cos(a), zm + .0145 * sin(a))], .0010, "LinAmbre")
        elif m == "vague":
            for q in (0, 1):
                touche([(xm - .014 + .007 * i, zm - .005 * q + (.003 if i % 2 else -.001)) for i in range(5)], .0011, "LinIndigo")
        elif m == "etoile":
            for q in range(4):
                a = q * pi / 4 + .1
                l = .012 if q % 2 == 0 else .008
                touche([(xm - l * cos(a), zm - l * sin(a)), (xm + l * cos(a), zm + l * sin(a))], .0009, "LinAmbre")
    # Le brin cloué : on le change à chaque saison.
    p = vec(.030, -LY - .006, 1.830)
    brin_sauge(t, p, (-.12, -.10, -1), (0, -1, 0), .235, 8, ouvre=.7)
    brin_sauge(t, p + (.006, .001, .004), (.22, -.06, -1), (0, -1, 0), .185, 7, ouvre=.7)
    tube(t, [p + (.002, .010, .004), p + (.001, -.010, .007)], .0017, "Fer", 6)
    clou(t, p + (.001, -.010, .007), (0, -1, .1), .0068)
    K = np.arange(25) * TAU / 12
    corde(t, p + np.stack([.0052 * np.cos(K), .0046 * np.sin(K), .003 - .0005 * np.arange(25)], 1), .0011, "LinAmbre", 2, 36, 3)
    for c, l in ((-1, .040), (1, .052)):
        corde(t, courbe([p + (0, -.005, -.006), p + (c * .012, -.006, -.018), p + (c * .014, -.003, -l)], 5), .0011, "LinAmbre", 2, 36, 3)
    for zc in (.30, 1.05, 1.95):
        for c in (-1, 1):
            cheville(t, (c * .045 + (.01 if zc > 1 else 0), -LY + .001, zc + .012 * c), (0, -1, 0), .0072, .0035, "BoisBout") if zc != 1.05 else None
    return t.volume((0, -LY / 2, 1.05), (LX, LY, 2.10))


# -- trophées --------------------------------------------------------------------------------
def _socle(t, r=.085, h=.034, mat="ChenePatine", plaquette=True, bague=True):
    """Petit socle tourné commun : doucine, bague de laiton, plaquette vierge sur le devant. Rend la hauteur du dessus."""
    galbe(t, profil([(0, 0), (r * .95, 0)], [(r * .95, 0), (r, .002), (r, h * .24)], [(r, h * .24), (r * .97, h * .34), (r * .88, h * .46), (r * .845, h * .62)], [(r * .845, h * .64), (r * .875, h * .74), (r * .87, h * .90), (r * .83, h)], [(r * .83, h), (0, h)], n=4), (0, 0, 0), mat, 44,
          use=lambda a, s, z: .2 + .5 * (np.abs(z - h * .2) < h * .09) + .4 * (np.abs(z - h * .85) < h * .1), sale=lambda a, s, z: .5 * (np.abs(z - h * .60) < h * .07) + .3 * (z < .001))
    if bague:
        galbe(t, [(r * .838, h * .50), (r * .868, h * .505), (r * .874, h * .56), (r * .868, h * .61), (r * .838, h * .615)], (0, 0, 0), "Laiton", 44, use=.5)
    if plaquette:
        a = np.linspace(-.30, .30, 9)
        x = np.stack(np.meshgrid(a, [h * .10, h * .30]), -1)
        G = np.stack([np.sin(x[..., 0]) * r * 1.008, -np.cos(x[..., 0]) * r * 1.008, x[..., 1]], -1)
        sandwich(t, *epais(G, .0016), "Laiton", use=.5)
        for s in (-.26, .26):
            vis(t, (sin(s) * r * 1.014, -cos(s) * r * 1.014, h * .20), (sin(s), -cos(s), 0), .0016)
    return h


def TropheePince():
    """Pince de crabe de quille : chitine nervurée, dents d'ivoire, trois cicatrices, bague de laiton au poignet."""
    t = Toile("TropheePince", 711)
    h0 = _socle(t, .082, .036)
    galbe(t, profil([(.034, h0 - .002), (.034, h0 + .003)], [(.034, h0 + .003), (.024, h0 + .009), (.0205, h0 + .020)], [(.0235, h0 + .022), (.0260, h0 + .026), (.0235, h0 + .030)], [(.0215, h0 + .031), (.0228, h0 + .040), (.0200, h0 + .041)], n=3), (0, 0, 0), "Laiton", 24, use=.45, sale=lambda a, s, z: .5 * (np.abs(z - h0 - .0205) < .001))
    rond = lambda a, s: np.stack(np.broadcast_arrays(np.cos(a) * .9, np.sin(a) * .9, s * 5.5), -1)
    grains = lambda a, s, g: np.clip(nuage(rond(a, s), 5.2, g, 1) - .30, 0, 1) ** .7 + .6 * np.clip(nuage(rond(a, s), 11., g + 4, 1) - .34, 0, 1) ** .7   # tubercules, gros et petits mêlés
    marbre = lambda a, s, g: np.clip(.5 + 1.5 * nuage(rond(a, s), 1.9, g, 4), 0, 1)
    ventre = lambda a, s: np.clip(.5 - 1.3 * np.sin(a) + .5 * nuage(rond(a, s), 1.4, 21, 2), 0, 1)                                                    # clair dessous, sombre dessus
    plis = lambda s, n, fin: np.sin(s * n * TAU) * np.clip(1 - s / fin, 0, 1)                                                                          # le cou annelé, au poignet seulement
    entaille = lambda a, s, a0, s0, pente, l: np.exp(-((s - s0 - pente * (a - a0)) / .008) ** 2) * (np.abs(a - a0) < l)
    cic = lambda a, s: entaille(a, s, 4.55, .42, .050, .55) + entaille(a, s, 4.75, .47, .055, .45) + entaille(a, s, 4.35, .36, .045, .38)
    L = courbe([(0, 0, h0 + .024), (.002, 0, h0 + .052), (-.002, -.002, h0 + .092), (-.014, -.006, h0 + .140), (-.038, -.010, h0 + .188), (-.056, -.014, h0 + .240), (-.050, -.018, h0 + .290), (-.022, -.020, h0 + .330)], 16)
    s = np.linspace(0, 1, len(L))
    w = np.interp(s, [0, .06, .10, .15, .24, .40, .55, .70, .85, .95, 1], [.0175, .0225, .0190, .031, .050, .060, .040, .0265, .0180, .0095, .0015])
    h = np.interp(s, [0, .06, .10, .15, .24, .40, .55, .70, .85, .95, 1], [.0155, .0200, .0165, .026, .036, .040, .030, .0220, .0150, .0080, .0015])
    k = np.array([.25, .5, .25])
    lisse = lambda q: np.r_[q[0], np.convolve(q, k, "valid"), q[-1]]
    w, h = lisse(lisse(w)), lisse(lisse(h))
    ivoire = lambda lim: lambda a, s: ["Faience" if x > lim else "Chitine" for x in s + .012 * np.sin(a * 3 + 1)]
    bout = lambda s, lim: np.clip((s - lim + .13) / .11, 0, 1) * (s < lim + .02)                                                                       # la corne brunit avant l'ivoire
    membre(t, L, w, h, ivoire(.87), 72, (0, -1, 0), carre=2.25,
           dr=lambda a, s: .0034 * grains(a, s, 3) * (s < .84) * np.clip(s * 9 - .9, 0, 1) + .0042 * nuage(rond(a, s), .9, 5, 2) * (s < .8) + .0012 * plis(s, 34, .12) - .0062 * cic(a, s),
           use=lambda a, s: np.clip(.62 * ventre(a, s) * marbre(a, s, 2) + .9 * grains(a, s, 3) + .55 * (np.abs(cic(a, s) - .3) < .15) - .5 * bout(s, .87), 0, 1),
           sale=lambda a, s: .85 * (cic(a, s) > .55) + .55 * (1 - ventre(a, s)) * marbre(a, s, 8) * (1 - grains(a, s, 3)) + .85 * bout(s, .87) + .6 * (plis(s, 34, .12) < -.25) + .7 * np.exp(-((s - .10) / .016) ** 2))
    # Doigt mobile : la rotule dans sa membrane, puis la mâchoire qui se referme.
    q = vec(.040, -.006, h0 + .134)
    boule(t, q, .0215, "Cuir", 24, 11, use=.15, sale=.55)
    D = courbe([(.033, -.006, h0 + .122), (.052, -.007, h0 + .150), (.075, -.010, h0 + .192), (.083, -.014, h0 + .240), (.066, -.018, h0 + .290), (.022, -.021, h0 + .338)], 16)
    s = np.linspace(0, 1, len(D))
    w = lisse(lisse(np.interp(s, [0, .05, .12, .35, .6, .85, .95, 1], [.013, .021, .0235, .0250, .0210, .0140, .0080, .0012])))
    h = lisse(lisse(np.interp(s, [0, .05, .12, .35, .6, .85, .95, 1], [.014, .019, .0205, .0215, .0180, .0120, .0070, .0012])))
    membre(t, D, w, h, ivoire(.84), 60, (0, -1, 0), carre=2.2, dr=lambda a, s: .0030 * grains(a, s, 9) * (s < .80) * np.clip(s * 9, 0, 1) + .0026 * nuage(rond(a, s), .9, 15, 2) * (s < .78) - .0030 * entaille(a, s, 4.6, .36, .05, .5),
           use=lambda a, s: np.clip(.62 * ventre(a, s) * marbre(a, s, 12) + .9 * grains(a, s, 9) - .5 * bout(s, .84), 0, 1),
           sale=lambda a, s: .8 * (entaille(a, s, 4.6, .36, .05, .5) > .5) + .5 * (1 - ventre(a, s)) * marbre(a, s, 18) * (1 - grains(a, s, 9)) + .85 * bout(s, .84) + .7 * np.clip(1 - s / .06, 0, 1))
    # Dents : deux rangées face à face, usées, une manque.
    for ligne, sens, xs in ((L, 1, (.60, .66, .715, .77, .82, .865)), (D, -1, (.38, .47, .56, .72, .80))):
        for i, x in enumerate(xs):
            j = int(x * (len(ligne) - 1))
            T = unit(ligne[j + 1] - ligne[j - 1])
            n = unit(np.cross((0, 1, 0), T)) * sens
            larg = np.interp(x, [.38, .6, .85], [.0225, .0225, .0135] if sens < 0 else [.05, .034, .0165])
            l = (.0125 if i % 2 else .0090) * (1.1 - .35 * x)
            p = ligne[j] + n * (larg - .0035)
            K = _reperes(np.array([p, p + n]), T)[0]
            galbe(t, [(.0060, -.003), (.0056, .001), (.0040, l * .45), (.0021, l * .82), (0, l)], p, "Faience", 9, np.array([K[0], K[1] * 1.0, n]), use=.5, sale=lambda a, s, z: .55 * (z < .001))
    # Épines du dos.
    for x, c, l in ((.20, -1, .012), (.29, -1, .016), (.38, -1, .015), (.47, -1, .012), (.25, 1, .010)):
        j = int(x * (len(L) - 1))
        T = unit(L[j + 1] - L[j - 1])
        n = unit(np.cross((0, 1, 0), T)) * c
        p = L[j] + n * (np.interp(x, [.10, .24, .40, .55], [.026, .050, .060, .040]) - .004)
        q = p + n * l + T * l * .6
        membre(t, courbe([p, p + n * l * .6 + T * l * .1, q], 4), np.linspace(.0062, .0006, 9), np.linspace(.0062, .0006, 9), "Chitine", 9, (0, 1, 0), use=lambda a, s: .2 + .8 * s)
    return t


def cristal(t, o, d, r, h, mat="VerreNacre", faces=6, tourne_=0., pointe=.28):
    """Cristal à pans inégaux, pointe décentrée, petites marches de croissance."""
    d = unit(d)
    K = _reperes(np.array([vec(o), vec(o) + d]), (.3, -1, .2))[0]
    a = np.arange(faces) * TAU / faces + np.array([t.h(-.16, .16) for _ in range(faces)]) + tourne_
    R = r * np.array([t.h(.84, 1.12) for _ in range(faces)])
    P = []
    for z, k in ((-.04, .80), (.10, .97), (.34, 1.02), (.36, .955), (.52, .94), (.535, .90), (1 - pointe, .84), (1 - pointe * .55, .50), (1, .03)):
        v = h * z * (1 + (.10 * np.cos(a * 1. + 1.3) if .6 < z < .9 else 0))
        P.append(np.stack([np.cos(a) * R * k + r * .16 * max(0, z - .7), np.sin(a) * R * k, np.broadcast_to(v, a.shape)], 1))
    P = np.array(P)
    return t.peau(place(P, o, np.array([K[0], K[1], d])), mat, use=.5, sale=np.repeat([.5, .2, 0, .1, 0, .1, 0, 0, 0], faces), lisse=False)


def TropheeBrume():
    """Cristal de brume : des éclats de nacre pris dans une griffe de fer à quatre doigts."""
    t = Toile("TropheeBrume", 712)
    bloc(t, (0, 0, .018), (.150, .150, .036), "Ardoise", arrondi=.006, eclat=.008, relief=.003, maille=.018, use=.55)
    plaque(t, [(-.030, -.0075), (.030, -.0075), (.030, .0075), (-.030, .0075)], .0016, "Laiton", (0, -.0742, .018), MUR, .0004, use=.45)
    for s in (-1, 1):
        vis(t, (s * .0258, -.0756, .018), (0, -1, 0), .0017)
    galbe(t, profil([(.052, .034), (.052, .039)], [(.052, .039), (.040, .043), (.022, .050), (.0165, .064)], [(.0205, .067), (.0240, .073), (.0205, .079)], [(.018, .081), (.027, .094), (.030, .102), (.022, .105), (0, .105)], n=4), (0, 0, 0), "Fer", 28, use=.45, dr=lambda a, s, z: .0008 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), z * 30), -1), 3, 2, 2))
    for k in range(4):
        clou(t, (.043 * cos(k * pi / 2 + pi / 4), .043 * sin(k * pi / 2 + pi / 4), .0405), (0, 0, 1), .0055)
    # Doigts forgés, recourbés, griffes sur le cristal.
    for k in range(4):
        a = k * pi / 2 + .5 + t.h(-.08, .08)
        u = vec(cos(a), sin(a), 0)
        L = courbe([u * .014 + (0, 0, .092), u * .040 + (0, 0, .104), u * .0620 + (0, 0, .136), u * .0610 + (0, 0, .178), u * .0455 + (0, 0, .212 + .010 * (k % 2)), u * (.0285 if k % 2 else .0315) + (0, 0, .228 + .014 * (k % 2))], 7)
        n = len(L)
        s = np.linspace(0, 1, n)
        membre(t, L, .0085 * (1 - .45 * s) * (s < 1) + .0008, .0062 * (1 - .35 * s ** 2) * (s < 1) + .0008, "Fer", 12, (-sin(a), cos(a), 0), carre=3.2, dr=lambda b, q, k=k: .0007 * nuage(np.stack(np.broadcast_arrays(np.cos(b), np.sin(b), q * 16 + k), -1), 2, 5, 2) + .0022 * np.exp(-((q - .52) / .035) ** 2), use=lambda b, q: .25 + .6 * (np.abs(q - .52) < .05) + .5 * (q > .9))
        membre(t, courbe([u * .040 + (0, 0, .108), u * .030 + (0, 0, .116), u * .026 + (0, 0, .130), u * .034 + (0, 0, .136), u * .038 + (0, 0, .128)], 5), np.linspace(.0036, .0018, 21), np.linspace(.0036, .0018, 21), "Fer", 8, (-sin(a), cos(a), 0), use=.5)
    cristal(t, (0, 0, .104), (.03, -.05, 1), .0355, .232, "VerreNacre", 6, .2)
    cristal(t, (.004, .004, .106), (.03, -.05, 1), .0175, .150, "Faience", 6, .6, .5)             # le cœur laiteux : la brume prise dedans
    for p, d, r, h, m in (((.020, -.012, .104), (.55, -.38, 1), .0165, .105, "VerreNacre"), ((-.022, -.010, .104), (-.62, -.30, 1), .0150, .088, "VerreIndigo"), ((-.006, .024, .104), (-.15, .62, 1), .0160, .098, "VerreNacre"), ((.020, .018, .104), (.60, .45, 1), .0110, .062, "VerreIndigo"), ((-.004, -.026, .103), (-.10, -.75, 1), .0115, .058, "VerreNacre"), ((-.026, .012, .103), (-.9, .3, 1), .0085, .045, "VerreNacre")):
        cristal(t, p, d, r, h, m, 6, t.h(0, 1))
    return t


def TropheePlume():
    """Longue plume d'un oiseau de marée : barbes une à une, barrées de brun, deux accrocs, duvet au pied, œil de nacre cerclé."""
    t = Toile("TropheePlume", 713)
    h0 = _socle(t, .070, .030)
    galbe(t, profil([(.020, h0 - .002), (.020, h0 + .002)], [(.020, h0 + .002), (.011, h0 + .006), (.0078, h0 + .016)], [(.0098, h0 + .018), (.0104, h0 + .022), (.0092, h0 + .026)], [(.0070, h0 + .027), (.0068, h0 + .034), (.0052, h0 + .036)], n=3), (0, 0, 0), "Laiton", 20, use=.5)
    L = courbe([(0, 0, h0 + .030), (-.006, -.001, h0 + .075), (-.014, -.004, h0 + .155), (-.008, -.008, h0 + .240), (.018, -.012, h0 + .325), (.058, -.014, h0 + .400)], 9)
    n = len(L)
    s = np.linspace(0, 1, n)
    K, T = _reperes(L, (0, -1, 0)), unit(np.gradient(L, axis=0))
    membre(t, L, .0044 * (1 - .80 * s) + .0003, .0036 * (1 - .80 * s) + .0003, "Cire", 12, (0, -1, 0), dr=lambda a, q: -.0006 * np.exp(-((a - pi / 2) / .5) ** 2) * (1 - q), use=.35, sale=lambda a, q: .5 * (q < .1) + .25 * q)
    lu = lambda A, q: np.array([np.interp(q, s, A[:, i]) for i in range(3)])
    N, f = 92, np.linspace(0, 1, 9)
    for c in (-1, 1):
        fentes = {27: .07, 28: .11, 29: .05, 59: .10, 60: .06} if c < 0 else {41: .09, 42: .12, 43: .05, 74: .08}                       # barbes décrochées : la plume a servi
        derive = 0.
        for k in range(N):
            x = k / (N - 1)
            q = .17 + .815 * x
            l = .078 * (sin(pi * min(1, (x * .87 + .13)) ** .95) ** .62) * (1. if c < 0 else .74) * t.h(.955, 1.03) * (.55 + min(.45, 3.4 * x))
            ecart = fentes.get(k, 0.)
            l *= 1 - 1.6 * ecart
            derive = .7 * derive + .3 * t.h(-.05, .05)
            p, a, cote, nor = lu(L, q), unit(lu(T, q)), lu(K[:, 0], q), lu(K[:, 1], q)
            ang = 1.02 - .62 * x + derive + ecart
            B = []
            for g in f:
                an = ang * (1 - .42 * g) - .5 * ecart * g
                B.append(p + (cote * c * sin(an) + a * cos(an)) * l * g + nor * (.011 * g * (1 - g) * 4 * (l / .07) * (1 - .92 * np.exp(-((q + .09 * g - .80) / .052) ** 2)) - .016 * g * g * (l / .07) + .0008 * (k % 2) + .0005 * sin(k * 1.7)))   # couchées sous l'œil
            e = .0036 * (1 - .35 * x) * (1 - .85 * f ** 2.5)
            barre = lambda g: np.clip(1.5 * np.sin((x * 9.5 - .55 * g) * TAU) - .35, 0, 1)                                          # bandes brunes en chevron
            ocelle = lambda g: np.exp(-(((q - .80) / .085) ** 2 + ((g - .18) / .42) ** 2))
            membre(t, np.array(B), .0010 * (1 - .6 * f), e, "Plumage", 6, a,
                   use=lambda a_, g: np.clip(.18 + .75 * g ** 3 + .25 * np.sin(k * 2.4) * (1 - g) - .6 * barre(g), 0, 1) * (1 - ocelle(g)),
                   sale=lambda a_, g: np.clip(.85 * barre(g) * (1 - .5 * g) + .9 * ocelle(g) + .35 * np.clip(.06 - x, 0, 1) * 16, 0, 1))
    # L'œil : nacre cerclée, près du bout.
    p, a, cote, nor = lu(L, .80), unit(lu(T, .80)), lu(K[:, 0], .80), lu(K[:, 1], .80)
    M = np.array([cote, a, np.cross(cote, a)])
    M = M if M[2] @ nor > 0 else M * vec(-1, 1, -1)[:, None]
    ovale = lambda A: A * vec(.72, 1.15, 1)
    galbe(t, [(.0215, -.0006), (.0225, .0016), (.0205, .0032), (.0182, .0028), (.0178, .0012), (.0170, -.0006)], p + nor * .0036, "Laiton", 30, M, use=.6, forme=ovale)
    galbe(t, [(.0180, .0000), (.0165, .0026), (.0105, .0044), (0, .0052)], p + nor * .0036, "VerreIndigo", 26, M, forme=ovale, use=0.)
    galbe(t, [(.0092, .0030), (.0080, .0066), (.0045, .0082), (0, .0088)], p + nor * .0036 + a * .002, "Faience", 18, M, forme=ovale, use=0.)
    # Duvet au pied : des brins courts, courbés chacun à sa façon ; ruban indigo noué dessous.
    for k in range(46):
        q = .108 + .075 * k / 45
        c = -1 if k % 2 else 1
        p, a, cote, nor = lu(L, q), unit(lu(T, q)), lu(K[:, 0], q), lu(K[:, 1], q)
        v = unit(cote * c * t.h(.5, 1.) + nor * t.h(-.7, .7))
        l = t.h(.014, .027) * (.7 + 4. * (q - .108))
        tube(t, courbe([p, p + v * l * .5 + a * l * .12, p + v * l * .9 + a * l * t.h(.3, .7), p + v * l * t.h(.75, 1.05) + a * l * t.h(.7, 1.2)], 3), np.linspace(.00085, .0003, 10), "Plumage", 4, use=.85)
    q = lu(L, .075)
    r = np.arange(31) * TAU / 10
    corde(t, q + np.stack([.0052 * np.cos(r), .0048 * np.sin(r), (np.arange(31) - 15) * .00033], 1), .0013, "LinIndigo", 2, 36, 3)
    for c, l in ((-1, .046), (1, .036)):
        ruban(t, courbe([q + (0, -.0045, 0), q + (c * .010, -.0075, .002), q + (c * .017, -.0085, -l * .5), q + (c * .014, -.0105, -l)], 5), .0068, "LinIndigo", haut=(0, -1, 0), e=.0007)
    return t


def TropheeBoussole():
    """Boussole de marine ouverte : boîtier bosselé, rose d'émail à huit branches, aiguille qui a fini de tourner."""
    t = Toile("TropheeBoussole", 714)
    h0 = _socle(t, .088, .034)
    R = incline(SOL, (1, 0, 0), .42)
    o = vec(0, -.002, .088)
    # Berceau : trois montants de laiton partant du socle.
    for k in range(3):
        a = k * TAU / 3 + pi / 2
        p = vec(.046 * cos(a), .046 * sin(a), h0 - .002)
        q = place((.0555 * cos(a), .0555 * sin(a), -.008), o, R)
        m = (p + q) / 2 + vec(.016 * cos(a), .016 * sin(a), -.004)
        L = courbe([p, m, q], 8)
        membre(t, L, np.linspace(.0042, .0030, len(L)), np.linspace(.0034, .0026, len(L)), "Laiton", 10, (0, 0, 1), use=.5)
        galbe(t, [(.0095, -.001), (.0095, .002), (.006, .0045), (.0045, .0052)], p, "Laiton", 14, use=.4)
        boule(t, q, .0055, "Laiton", 10, 6, use=.6)
    bosse = lambda a, s, z: -.0028 * np.exp(-(((a - 5.25) / .16) ** 2 + ((z + .006) / .007) ** 2)) - .0018 * np.exp(-(((a - 3.6) / .12) ** 2 + ((z + .012) / .006) ** 2)) + .0002 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 3, np.sin(a) * 3, z * 90), -1), 1, 3, 2)
    galbe(t, profil([(0, -.022), (.034, -.0215), (.050, -.0185), (.0575, -.010), (.0585, .006), (.0585, .012)], [(.0585, .012), (.0612, .0128), (.0618, .0148), (.0605, .0165), (.0570, .0168)], [(.0570, .0168), (.0545, .0150), (.0540, .0045)], n=5), o, "Laiton", 56, R, dr=bosse, use=lambda a, s, z: .25 + .5 * (np.abs(z - .0148) < .002), sale=lambda a, s, z: .45 * (np.abs(z - .0115) < .0012) + .4 * (z < -.0205))
    galbe(t, [(.0545, .0042), (.0500, .0046), (.0, .0046)], o, "Faience", 48, R, use=0.)
    galbe(t, [(.0545, .0044), (.0542, .0060), (.0520, .0062), (.0514, .0048)], o, "Laiton", 48, R, use=.5)
    for k in range(32):                                                                       # aires de vent
        a = k * TAU / 32
        l = .0068 if k % 4 == 0 else .0036
        d = vec(cos(a), sin(a), 0)
        tube(t, place([d * .0502 + (0, 0, .0048), d * (.0502 - l) + (0, 0, .0048)], o, R), .0006 if k % 4 else .0010, "LinIndigo", 5, use=0.)
    anneau(t, place((0, 0, .0047), o, R), .0395, .0006, "LinIndigo", axe=R[2], cotes=5, n=48)
    etoile(t, place((0, 0, .0046), o, R), R, .0385, .0265, .0092, .0018, "LinIndigo", use=0., pied=.0006)
    etoile(t, place((0, 0, .0056), o, R), incline(R, R[2], pi / 8), .0190, .0135, .0050, .0015, "Laiton", use=.5, pied=.0010)
    # Aiguille : deux losanges, pivot d'ambre.
    K = incline(R, R[2], .62)
    for s, m in ((1, "VerreAmbre"), (-1, "Fer")):
        P = np.array([[-.0042, 0, .0094], [.0042, 0, .0094], [0, s * .0440, .0092], [0, s * .004, .0108], [0, s * .012, .0084]])
        F = np.array([[0, 1, 3], [1, 2, 3], [2, 0, 3], [1, 0, 4], [2, 1, 4], [0, 2, 4]])
        F = F if s > 0 else F[:, ::-1]
        t.pose(place(P, o, K), F, P[F][..., :2], m, .5, 0., None, False)
    galbe(t, [(.0020, .0055), (.0016, .0090), (.0040, .0100), (.0042, .0115), (.0028, .0130), (0, .0134)], o, "Laiton", 14, R, use=.6)
    galbe(t, [(.0542, .0146), (.0535, .0160), (.0300, .0176), (0, .0182), (0, .0170), (.0300, .0164), (.0530, .0146)], o, "Verre", 44, R, use=0.)
    # Couvercle, charnière, étoile gravée au dedans, chaînette.
    cote = place((0, .0600, .0155), o, R)
    tube(t, [cote - (.012, 0, 0), cote + (.012, 0, 0)], .0034, "Laiton", 10, use=.6)
    for x in (-.0125, .0125):
        boule(t, cote + (x, 0, 0), .0038, "Laiton", 10, 5, use=.6)
    C = incline(SOL, (1, 0, 0), 1.36)
    oc = cote + C[1] * .0625 + C[2] * .002
    galbe(t, profil([(0, -.0105), (.030, -.0100), (.050, -.0070), (.0592, .0010)], [(.0592, .0010), (.0615, .0022), (.0608, .0044), (.0580, .0046)], [(.0580, .0046), (.0560, .0030), (.0480, -.0042), (.029, -.0070), (0, -.0076)], n=5), oc, "Laiton", 56, C, use=lambda a, s, z: .25 + .5 * (np.abs(z - .003) < .002), dr=lambda a, s, z: -.0020 * np.exp(-(((a - 1.1) / .2) ** 2 + ((z + .004) / .005) ** 2)))
    etoile(t, place((0, 0, -.0076), oc, C), C, .0330, .0230, .0080, .0030, "Laiton", use=.4, pied=.002)
    anneau(t, place((0, 0, -.0070), oc, C), .0390, .0009, "Laiton", axe=C[2], cotes=6, n=40)
    p = place((-.0605, 0, .004), o, R)
    anneau(t, p + (-.0062, 0, -.002), .0072, .0015, "Laiton", axe=(0, 1, .3), n=18, cotes=7, use=.6)
    L = courbe([p + (-.0135, 0, -.005), p + (-.022, -.004, -.030), (-.094, -.018, .020), (-.092, -.040, .0045), (-.070, -.072, .0032), (-.036, -.096, .0032), (-.010, -.104, .0032)], 12)
    pas = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))])
    m = int(pas[-1] / .0060)
    M = np.stack([np.interp(np.linspace(0, pas[-1], m + 1), pas, L[:, i]) for i in range(3)], 1)
    for k in range(m):
        d = unit(M[k + 1] - M[k])
        K = _reperes(np.array([M[k], M[k + 1]]), (0, 0, 1) if k % 2 else (.8, .6, .1))[0]
        a = np.arange(10) * TAU / 10
        tube(t, M[k] + d * .003 + np.cos(a)[:, None] * d * .0044 + np.sin(a)[:, None] * K[0] * .0024, .00075, "Laiton", 5, ferme=True, use=.6)
    return t


def TropheeEclat():
    """Éclat d'écaille de Titan : strates comme des saisons, cernes de croissance, une veine d'ambre qui traverse et luit encore un peu (`lueur`)."""
    t = Toile("TropheeEclat", 715)
    h0 = _socle(t, .090, .034, "Charpente")
    k = 72
    a = np.arange(k) * TAU / k
    # Contour brisé : pointe haute, cassures franches.
    an = np.array([0, .35, .75, 1.15, 1.45, 1.75, 2.1, 2.5, 2.95, 3.4, 3.85, 4.25, 4.71, 5.15, 5.6, 5.95, TAU])
    ra = np.array([.078, .088, .112, .150, .172, .140, .121, .090, .084, .074, .090, .098, .100, .096, .078, .080, .078])
    R = np.interp(a, an, ra) * (1 + .035 * nuage(np.stack([np.cos(a), np.sin(a), a * 0], 1), 5, 7, 3))
    # Anneaux : cœur du devant, cernes, tranche en strates, dos.
    rho = np.r_[0, np.linspace(.07, .985, 30)]
    A, mats, us, sa = [], [], [], []
    nz = lambda r, g, f=7: nuage(np.stack([np.cos(a) * r, np.sin(a) * r, a * 0 + g], 1), f, 5, 4)
    bombe = lambda r: .034 * (1 - r ** 2)
    for r in rho:
        cerne = .0009 * np.sign(np.sin(r * 34 + .6 * nz(r, 1, 3))) * (r > .1) + .0042 * nz(r, 2) * r
        A.append(np.c_[np.cos(a) * R * r, np.sin(a) * R * r, .016 + bombe(r) + cerne])
        us.append(.15 + .55 * (np.sin(r * 34 + .6 * nz(r, 1, 3)) > .5)), sa.append(.45 * (np.sin(r * 34 + .6 * nz(r, 1, 3)) < -.55))
    strates = [(1.0, .013), (.995, .010), (.955, .0092), (.960, .0052), (1.010, .0046), (1.005, .0005), (.965, -.0003), (.970, -.0046), (1.030, -.0052), (1.022, -.0100), (.975, -.0108), (.982, -.0150), (1.0, -.0156), (.985, -.0198), (.93, -.0215)]
    for i, (q, z) in enumerate(strates):
        A.append(np.c_[np.cos(a) * R * (q + .018 * nz(1, 10 + i // 2, 9)), np.sin(a) * R * (q + .018 * nz(1, 10 + i // 2, 9)), z + .0012 * nz(1, 30 + i // 2, 4)])
        us.append(np.full(k, .75 if q > .99 else .1)), sa.append(np.full(k, .55 if q < .97 else .05))
    for r in np.linspace(.80, 0, 9):
        A.append(np.c_[np.cos(a) * R * r, np.sin(a) * R * r, -.0215 + .010 * (1 - r ** 2) + .003 * nz(r, 50) * (r > 0)])
        us.append(np.full(k, .15)), sa.append(np.full(k, .35))
    A = np.array(A)
    n = len(A)
    teintes = ["Ardoise"] * (len(rho)) + ["PierreFoyer", "PierreFoyer", "Ardoise", "Ardoise", "CalcaireUse", "CalcaireUse", "Ardoise", "Ardoise", "PierreFoyer", "PierreFoyer", "Ardoise", "Ardoise", "CalcaireUse", "Ardoise", "Ardoise"] + ["Ardoise"] * 9
    K = incline(incline(MUR, (1, 0, 0), .17), (0, 1, 0), .10)
    o = vec(.004, .004, h0 + .110)
    t.peau(place(A[:, ::-1], o, K), [teintes[i] for i in range(n - 1) for _ in range(k)], bouts=(False, False), use=np.clip(us, 0, 1)[:, ::-1].ravel(), sale=np.clip(sa, 0, 1)[:, ::-1].ravel())

    def sur(x, y, w=0.):
        """Point de la face avant, sous (x, y)."""
        th, r = np.arctan2(y, x) % TAU, np.hypot(x, y)
        q = min(.985, r / np.interp(th, np.r_[a, TAU], np.r_[R, R[0]]))
        i = np.interp(q, rho, np.arange(len(rho)))
        j = th / TAU * k
        i0, j0 = min(int(i), len(rho) - 2), int(j) % k
        z = (A[i0, j0, 2] * (1 - i + i0) + A[i0 + 1, j0, 2] * (i - i0)) * (1 - j % 1) + (A[i0, (j0 + 1) % k, 2] * (1 - i + i0) + A[i0 + 1, (j0 + 1) % k, 2] * (i - i0)) * (j % 1)
        return place((x, y, z + w), o, K)
    veine = [(-.070, -.016), (-.056, -.006), (-.040, -.012), (-.018, .018), (.004, .024), (.020, .052), (.016, .080), (.034, .104), (.040, .128)]
    V = courbe(np.c_[veine, np.zeros(len(veine))], 6)[:, :2]
    s = np.linspace(0, 1, len(V))
    L = np.array([sur(x, y, .0004) for x, y in V])
    membre(t, L, .0052 + .0030 * np.sin(s * 17) + .0016 * np.sin(s * 41), .0034 + .0008 * np.sin(s * 23), "VerreAmbre", 12, K[2], use=0., dr=lambda b, q: .0008 * nuage(np.stack(np.broadcast_arrays(np.cos(b), np.sin(b), q * 30), -1), 1, 3, 2))
    for i0, d, l in ((14, (.9, -.5), .050), (22, (-.55, .8), .046), (30, (.85, .30), .040), (38, (-.8, .5), .030)):
        x0, d = V[i0], unit(d)
        q = np.array([sur(*(x0 + d * l * f + vec(-d[1], d[0]) * .006 * sin(f * 7)), .0002) for f in np.linspace(0, 1, 12)])
        membre(t, q, np.linspace(.0032, .0005, 12), np.linspace(.0024, .0005, 12), "VerreAmbre", 8, K[2], use=0.)
    for i0, r in ((16, .0062), (29, .0078), (45, .0050)):
        boule(t, L[i0], r, "VerreAmbre", 12, 7, .8, use=0.)
    # Chevalet forgé : deux crochets devant, un dos.
    for s_ in (-1, 1):
        p = vec(s_ * .040, .0, h0)
        membre(t, courbe([p + (0, .030, -.001), p + (0, .020, .012), p + (0, -.012, .010), p + (0, -.040, .010), p + (0, -.046, .022), p + (0, -.043, .034)], 6), .0045, np.r_[np.full(26, .0034), np.linspace(.0034, .0012, 5)], "Fer", 10, (1, 0, 0), carre=3, use=.5)
        galbe(t, [(.0085, -.001), (.0085, .0025), (.005, .0045), (0, .005)], p + (0, .030, 0), "Fer", 10, use=.5)
    membre(t, courbe([(0, .034, h0 - .001), (0, .046, h0 + .050), (0, .052, h0 + .110), (0, .036, h0 + .128)], 7), .006, .0036, "Fer", 10, (1, 0, 0), carre=3, use=.4)
    t.ancre("lueur", (.01, -.080, h0 + .130))
    return t


def _campane(h, r, e=.0045):
    """Profil d'une cloche : pince épaisse, robe creusée, épaule, dedans."""
    return profil([(r * .96, 0), (r, h * .018), (r * .985, h * .07)], [(r * .985, h * .07), (r * .83, h * .22), (r * .665, h * .46), (r * .60, h * .70), (r * .545, h * .84), (r * .42, h * .935), (r * .20, h * .985), (0, h)], n=7), \
        profil([(0, h - e), (r * .18, h * .985 - e), (r * .40 - e * .3, h * .93 - e), (r * .535 - e, h * .82), (r * .60 - e, h * .68), (r * .665 - e, h * .46), (r * .82 - e * 1.1, h * .22), (r * .94 - e, h * .06), (r * .96, 0)], n=5)


def TropheeCloche():
    """Petite cloche des noms : bronze gravé d'une ronde de signes, pendue à une potence, battant et lanière."""
    t = Toile("TropheeCloche", 716)
    h0 = _socle(t, .092, .036)
    r, h, z0 = .058, .112, h0 + .060
    dehors, dedans = _campane(h, r)
    filet = lambda z: sum(.0014 * np.exp(-((z / h - q) / .012) ** 2) for q in (.115, .155, .36, .395, .665, .70, .86))
    galbe(t, dehors, (0, 0, z0), "Laiton", 56, dr=lambda a, s, z: filet(z), use=lambda a, s, z: .15 + 320 * filet(z) * .9 + .5 * (z < h * .05), sale=lambda a, s, z: .30 * ((z > h * .40) & (z < h * .655)) + .22 * (z > h * .87) + .15)
    galbe(t, dedans, (0, 0, z0), "Cuivre", 40, sale=.6, use=.05)
    # Les noms : signes cousus de trois traits, lisibles de personne, en relief autour de la robe.
    rz = lambda z: np.interp(z, dehors[:, 1], dehors[:, 0])
    for rang, (zc, haut, n) in enumerate(((.53, .020, 26), (.255, .0165, 34))):
        for k in range(n):
            a0 = k * TAU / n + .05 * rang
            g = [(t.h(-.35, .35), y) for y in (-.5, -.1, .2, .5)]
            forme = k * 7 % 5
            traits = [[g[0], g[1], g[2], g[3]]]
            traits.append([[(-.5, .25), (.45, .05)], [(-.45, -.25), (.4, .3)], [(.1, .5), (.5, .1)], [(-.5, 0), (0, -.35), (.5, -.1)], [(-.4, .5), (.45, .45)]][forme])
            if k % 3 == 0:
                traits.append([(.3, -.5), (.5, -.2)])
            for tr in traits:
                q = []
                for x, y in (courbe(np.array(tr), 2) if len(tr) > 2 else tr):
                    z = zc * h + y * haut
                    a = a0 + x * .0085 / rz(z)
                    q.append((rz(z) * cos(a) * 1.002, rz(z) * sin(a) * 1.002, z0 + z))
                tube(t, q, .00085, "Laiton", 5, use=.95)
    etoile(t, place((0, 0, 0), (0, -rz(.775 * h) * 1.0, z0 + .775 * h)), incline(MUR, (1, 0, 0), -.10), .0125, .0088, .0032, .0026, "Laiton", use=.9, pied=.002)
    # Couronne, battant, potence.
    for a in (0, pi / 2):
        u = vec(cos(a), sin(a), 0)
        q = [u * .0130 * cos(b) + vec(0, 0, z0 + h - .002 + .0155 * sin(b)) for b in np.linspace(0, pi, 11)]
        tube(t, q, .0030, "Laiton", 9, use=.5)
    zc = z0 + h + .0135
    anneau(t, (0, 0, zc + .0075), .0095, .0022, "Fer", axe=(0, 1, 0), n=20)
    tube(t, [(0, 0, z0 + h - .005), (.001, 0, z0 + .030)], .0016, "Fer", 7)
    boule(t, (.0012, 0, z0 + .012), .0120, "Fer", 16, 9, 1.15, use=.4)
    tube(t, [(.0012, 0, z0 + .001), (.0012, 0, z0 - .010)], .0026, "Fer", 7)
    ruban(t, courbe([(.0012, 0, z0 - .006), (.002, -.001, z0 - .024), (-.002, .002, z0 - .046)], 5), .0085, "Cuir", haut=(0, -1, 0), e=.0018, n=4, use=.5)
    L = courbe([(.072, .0, h0 - .002), (.075, 0, h0 + .060), (.074, 0, h0 + .150), (.062, 0, h0 + .206), (.032, 0, h0 + .225), (.004, 0, zc + .0220), (-.016, 0, zc + .0200), (-.024, 0, zc + .0310), (-.014, 0, zc + .0400), (-.006, 0, zc + .0340)], 8)
    L[:, 2] = np.minimum(L[:, 2], h0 + .236)
    s = np.linspace(0, 1, len(L))
    membre(t, L, .0068 * (1 - .55 * s ** 2), .0060 * (1 - .55 * s ** 2), "Fer", 12, (0, 1, 0), carre=3.5, use=.45, dr=lambda a, q: .0005 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), q * 26), -1), 2, 5, 2))
    anneau(t, (.001, 0, zc + .0195), .0052, .0017, "Fer", axe=(1, 0, 0), n=16)
    membre(t, courbe([(.073, 0, h0 + .135), (.052, 0, h0 + .150), (.046, 0, h0 + .180), (.058, 0, h0 + .196), (.064, 0, h0 + .182)], 6), np.linspace(.0042, .0020, 25), np.linspace(.0042, .0020, 25), "Fer", 9, (0, 1, 0), use=.5)
    galbe(t, [(.0165, h0 - .001), (.0165, h0 + .003), (.0105, h0 + .006), (.0085, h0 + .010)], (.072, 0, 0), "Fer", 14, use=.5)
    for a in (.6, 2.2, 3.8, 5.3):
        vis(t, (.072 + .0135 * cos(a), .0135 * sin(a), h0 + .0036), (0, 0, 1), .0020, "Fer")
    return t


def TropheeMasque():
    """Masque de cendre fendu : deux moitiés recousues de laiton, paupières baissées, braises éteintes au bord."""
    t = Toile("TropheeMasque", 717)
    h0 = _socle(t, .078, .034, "Charpente")
    vs = np.r_[np.linspace(0, .90, 58), np.linspace(.90, 1, 15)[1:]]
    ix = lambda v: int(np.abs(vs - v).argmin())
    demi = np.interp(vs, [0, .04, .12, .25, .42, .58, .72, .84, .93, .98, 1], [.018, .031, .046, .064, .078, .0845, .0850, .0780, .0620, .0420, .0240])
    demi = np.convolve(np.pad(demi, 3, "edge"), np.ones(7) / 7, "valid")
    zs = -.130 + .275 * vs
    fente = np.interp(vs, [0, .10, .17, .28, .36, .47, .55, .66, .74, .86, 1], [.006, .003, .010, .002, .009, .001, .010, .004, .013, .008, .017])
    yeux = [(-.0365, .026, .0215, .0098, -.20), (.0365, .026, .0215, .0098, .20)]

    def relief(x, z):
        v = (z + .130) / .275
        W = np.interp(v, vs, demi)
        q = np.clip(np.abs(x) / W, 0, 1)
        w = .062 * np.sqrt(np.clip(1 - q ** 2.3, 0, 1)) * (.80 + .20 * np.sin(pi * np.clip(v, 0, 1))) * np.sqrt(1 - .995 * np.clip((v - .74) / .26, 0, 1) ** 2.6)
        g = lambda x0, z0, sx, sz: np.exp(-((np.abs(x) - x0) / sx) ** 2 - ((z - z0) / sz) ** 2)
        nez = np.exp(-(x / (.0095 + .010 * np.clip((.03 - z) / .06, 0, 1))) ** 2) * np.interp(z, [-.045, -.033, -.024, .03, .055], [0, .016, .0195, .0085, 0])
        w = w + nez - .013 * g(.0365, .024, .020, .013) + .0085 * g(.036, .052, .026, .0085) + .0070 * g(.050, -.012, .020, .022)
        w = w + .0060 * g(0, -.062, .024, .0060) + .0070 * g(0, -.078, .020, .0070) - .0068 * g(0, -.0695, .027, .0034) + .006 * g(0, -.112, .018, .014)
        for k in range(3):                                                                    # cernes gravés au front
            w = w - .0024 * np.exp(-((z - .088 - .016 * k - .35 * np.abs(x)) / .0040) ** 2) * (np.abs(x) < .050 - .010 * k)
        return w
    for c in (-1, 1):
        q, v = np.meshgrid(np.linspace(0, 1, 30), np.arange(72))
        W, f = demi[v], fente[v]
        x = f + (c * W - f) * (q ** 1.0)
        z = zs[v] + .0
        ex, ez, a, b, inc = yeux[0 if c < 0 else 1]
        ci, si = cos(inc), sin(inc)
        oeil = lambda x, z: (((x - ex) * ci + (z - ez) * si) / a, (-(x - ex) * si + (z - ez) * ci) / b)
        mx, mz = (x[1:, 1:] + x[:-1, :-1]) / 2, (z[1:, 1:] + z[:-1, :-1]) / 2
        eu, ev = oeil(mx, mz)
        garde = (eu ** 2 + np.abs(ev) ** 1.7) > 1
        pris, libre = np.zeros(x.shape, bool), np.zeros(x.shape, bool)
        for i in (0, 1):
            for j in (0, 1):
                s = (slice(i, i + 71), slice(j, j + 29))
                pris[s] |= garde
                libre[s] |= ~garde
        bord = pris & libre
        eu, ev = oeil(x, z)
        k = np.where(bord, 1 / np.maximum(.35, (eu ** 2 + np.abs(ev) ** 1.7) ** .54), 1)
        eu, ev = eu * k * a, ev * k * b
        x, z = np.where(bord, ex + eu * ci - ev * si, x), np.where(bord, ez + eu * si + ev * ci, z)
        w = relief(x, z)
        g = nuage(np.stack([x, z, w], -1), 55, 6, 3)
        w = w + .0011 * g + .0016 * bord
        G = np.stack([x, z, w], -1)
        if c < 0:
            G = G[:, ::-1]
        N = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)))
        D = G - N * .0062
        D[..., 2] = np.minimum(D[..., 2], G[..., 2] - .0035)
        r = lambda y: y[:, ::-1] if c < 0 else y
        v_ = (z + .13) / .275
        us = .12 + .45 * np.clip(g, 0, 1) + .7 * np.exp(-(x / .012) ** 2) * (z > -.03) * (z < .03) + .6 * (q > .97) + .5 * (q < .02)
        sa = .70 * np.exp(-((z + .0695) / .0030) ** 2) * (np.abs(x) < .028) + .5 * np.exp(-((np.abs(x) - .0365) / .026) ** 2 - ((z - .022) / .015) ** 2) + .55 * np.clip((v_ - .90) / .1, 0, 1) + .35 * (q > .9) * (g < 0) + sum(.5 * np.exp(-((z - .088 - .016 * k_ - .35 * np.abs(x)) / .0026) ** 2) * (np.abs(x) < .050 - .010 * k_) for k_ in range(3))
        K = incline(incline(MUR, (1, 0, 0), .10), (0, 1, 0), c * (-.022))
        o = vec(c * .0022, .020, h0 + .172)
        sandwich(t, place(G, o, K), place(D, o, K), "Mortier", use=r(us.clip(0, 1)), sale=r(sa.clip(0, 1)))
        mk = place(G, o, K)
        if c < 0:
            gauche = (mk, r(fente[v]))
        else:
            droite = mk
    # Agrafes de laiton à cheval sur la fente, pont de cuir en haut.
    for v, e in ((.127, 3), (.28, 4), (.66, 3), (.80, 4)):
        i = ix(v)
        p, q = gauche[0][i, -1 - e], droite[i, e]
        m = (gauche[0][i, -1] + droite[i, 0]) / 2
        d = vec(0, -.0036, 0)
        membre(t, courbe([p - d * 1.2, p + d * .8, m + d * 1.5, q + d * .8, q - d * 1.2], 4), .0030, .0013, "Laiton", 8, (0, -1, 0), carre=3, use=.7)
        for x in (p, q):
            vis(t, x + d * .45, (0, -1, 0), .0036)
    # Support : tige, fourche derrière, butée de menton.
    membre(t, courbe([(0, .030, h0 - .001), (0, .036, h0 + .060), (0, .030, h0 + .120), (0, .010, h0 + .170)], 6), .0055, .0055, "Fer", 10, (1, 0, 0), carre=3, use=.35)
    for s in (-1, 1):
        q = droite if s > 0 else gauche[0]
        for i, j in ((ix(.563), 19), (ix(.197), 10)):
            b = q[i, j if s > 0 else -1 - j] + vec(0, .0055, 0)
            a = vec(0, .030 if i < 30 else .011, h0 + (.118 if i < 30 else .168))
            tube(t, courbe([a, (a + b) / 2 + vec(0, .012, .004), b], 6), np.linspace(.0036, .0024, 13), "Fer", 8, use=.35)
    b = vec(0, -.012, h0 + .044)
    membre(t, courbe([(0, -.030, h0 - .001), (0, -.036, h0 + .020), (0, -.030, h0 + .036), (0, -.022, h0 + .040), (0, .012, h0 + .0395)], 5), .0060, .0026, "Fer", 9, (1, 0, 0), carre=3, use=.5)
    for s in (-1, 1):
        L = courbe([gauche[0][ix(.62), 2] + (.004, .006, 0) if s < 0 else droite[ix(.62), -3] + (-.004, .006, 0), vec(s * .092, .034, h0 + .170), vec(s * .096, .040, h0 + .110), vec(s * .088, .036, h0 + .070)], 6)
        ruban(t, L, .0085, "Cuir", haut=(0, -1, 0), e=.0020, n=4, use=.5)
        vis(t, (gauche[0][ix(.62), 3] if s < 0 else droite[ix(.62), -4]) + vec(0, -.0005, 0), (s * .6, -1, 0), .0042)
    return t


# -- cuisine -----------------------------------------------------------------------------------
def Chaudron():
    """Marmite de fonte sur trois pieds : coutures de moule, anse forgée, soupe aux herbes qui frémit."""
    t = Toile("Chaudron", 721)
    fonte = lambda a, s, z: .0009 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 3, np.sin(a) * 3, z * 16), -1), 3, 5, 3) + .0016 * np.exp(-((np.abs(np.sin(a - .9)) * .2) / .0035) ** 2) * (z < .25) + .0022 * (np.exp(-((z - .212) / .0035) ** 2) + np.exp(-((z - .222) / .0025) ** 2))
    dehors = profil([(0, .052), (.060, .054), (.130, .068), (.185, .112), (.207, .165), (.198, .215), (.172, .255), (.165, .272)], [(.165, .272), (.172, .284), (.188, .293), (.194, .300), (.192, .306), (.184, .307)], [(.184, .307), (.170, .298), (.157, .278), (.160, .262), (.180, .225), (.190, .180)], n=6)
    galbe(t, dehors, (0, 0, 0), "Fer", 64, dr=fonte, use=lambda a, s, z: .12 + .6 * (z > .296) + .25 * (np.abs(z - .216) < .008), sale=lambda a, s, z: np.clip(.85 - (z - .05) / .13, 0, .85) + .12)
    # Soupe : peau qui plisse, bulles, rondelles, sauge.
    rs = np.linspace(.184, 0, 13)
    P = np.stack([rs, np.full(13, .222)], 1)
    galbe(t, P, (0, 0, 0), "EnduitChaud", 56, dr=lambda a, s, z: .0016 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * s * 40, np.sin(a) * s * 40, z * 0), -1), 1, 4, 3) + .0022 * np.exp(-(s / .010) ** 2), use=0., sale=lambda a, s, z: .18 + .22 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * (.184 - s) * 14, np.sin(a) * (.184 - s) * 14, z * 0), -1), 1, 9, 3) + .5 * np.exp(-(s / .007) ** 2))
    for _ in range(26):
        a, r = t.h(0, TAU), .168 * t.h() ** .5
        p = vec(r * cos(a), r * sin(a), .2225)
        c = t.h()
        if c < .36:                                                                            # rondelle de racine
            K = incline(incline(SOL, (0, 0, 1), t.h(0, 6)), (1, 0, 0), t.h(-.3, .3))
            q = t.h(.010, .015)
            galbe(t, [(0, -.002), (q, -.002), (q * 1.04, .0006), (q * .96, .0030), (q * .45, .0034), (0, .0026)], p, "TerreCuite", 14, K, use=.5, dr=lambda a, s, z: .0005 * np.sin(a * 5))
        elif c < .58:
            bloc(t, p, (t.h(.014, .022), t.h(.012, .018), .010), "Cire", tourne((0, 0, 1), t.h(0, 3)) @ tourne((1, 0, 0), t.h(-.4, .4)), arrondi=.004, eclat=.002, relief=.001, maille=.008, use=0.)
        elif c < .80:
            d = vec(cos(a * 3), sin(a * 3), 0)
            feuille(t, p + (0, 0, .001), d, (0, 0, 1), t.h(.026, .040), .013, t.h.parmi(("Sauge", "SaugeTendre")), n=6, retombe=.05)
        else:
            boule(t, p - (0, 0, .002), t.h(.003, .0065), "EnduitChaud", 10, 5, .8, use=0., sale=.1)
    # Pieds, oreilles, anse.
    for k in range(3):
        a = k * TAU / 3 + pi / 2
        u = vec(cos(a), sin(a), 0)
        L = courbe([u * .118 + (0, 0, .088), u * .142 + (0, 0, .052), u * .150 + (0, 0, .024), u * .164 + (0, 0, .004)], 5)
        membre(t, L, np.interp(np.linspace(0, 1, 16), [0, .6, .85, 1], [.024, .0145, .0150, .018]), np.interp(np.linspace(0, 1, 16), [0, .6, 1], [.022, .0125, .012]), "Fer", 14, (0, 0, 1), use=.2, sale=.6)
    for s in (-1, 1):
        L = courbe([(s * .182, 0, .238), (s * .206, 0, .246), (s * .212, 0, .268), (s * .200, 0, .286), (s * .186, 0, .292)], 6)
        membre(t, L, .0085, .0062, "Fer", 10, (0, 1, 0), use=.5)
    A = [(-.196, 0, .254), (-.214, 0, .262), (-.222, 0, .285), (-.214, 0, .310)] + [(-.212 * cos(b), 0, .310 + .175 * sin(b)) for b in np.linspace(.2, pi / 2, 6)]
    A = A + [(-x, y, z) for x, y, z in A[-2::-1]]
    L = courbe(A, 5)
    s = np.linspace(-1, 1, len(L))
    membre(t, L, .0052 + .0022 * np.exp(-(s / .14) ** 2), .0052 + .0022 * np.exp(-(s / .14) ** 2), "Fer", 12, (0, 1, 0), use=lambda a, q: .3 + .6 * np.exp(-((q - .5) / .1) ** 2), sale=.1, dr=lambda a, q: .0004 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), q * 50), -1), 2, 5, 2))
    for s in (-1, 1):
        boule(t, (s * .1945, 0, .2535), .0085, "Fer", 12, 7, use=.5)
    # Coulure séchée au bord, là où la louche s'égoutte.
    for a, l in ((4.95, .074), (5.16, .038)):
        u = vec(cos(a), sin(a), 0)
        q = np.array([u * np.interp(z, [.05, .112, .165, .215, .255, .272, .293, .306], [.14, .185, .207, .198, .172, .166, .189, .193]) + (0, 0, z) for z in np.linspace(.3055, .3055 - l, 9)])
        q = q + np.outer(.0030 * np.sin(np.linspace(0, 4, 9) + a * 9), np.cross((0, 0, 1), u))
        membre(t, q, np.array([.0012, .0060, .0050, .0036, .0030, .0029, .0034, .0044, .0018]), np.array([.0008, .0014, .0014, .0013, .0013, .0014, .0019, .0026, .0008]), "EnduitChaud", 10, u, use=0., sale=.55)
    t.ancre("anse", (0, 0, .490))
    t.ancre("vapeur", (0, 0, .235))
    return t.volume((0, 0, .153), (.37, .37, .306))


def Cremaillere():
    """Crémaillère : anneau, lame à crans, étrier qui coulisse, torsade et crochet. Origine en haut."""
    t = Toile("Cremaillere", 722)
    anneau(t, (0, 0, -.026), .0210, .0050, "Fer", axe=(0, 1, 0), cotes=10, n=28, use=.6)
    membre(t, courbe([(0, 0, -.044), (.012, 0, -.052), (.013, 0, -.066), (0, 0, -.078), (0, 0, -.098)], 5), .0050, .0050, "Fer", 10, (0, 1, 0), use=.5)
    anneau(t, (0, 0, -.050), .0085, .0044, "Fer", axe=(1, 0, 0), cotes=9, n=18, use=.6)
    # Lame à crans : dos droit gravé de coups de pointeau, dents inclinées, une cassée.
    C, z = [(-.014, -.098), (-.017, -.110), (-.0175, -.300), (-.0165, -.500), (-.0175, -.660), (-.012, -.672), (.006, -.672)], -.655
    for k in range(13):
        h = .040
        fin = z + h
        creux = .0055 + .001 * sin(k)
        C += [(creux, z + .004), (.019 if k != 5 else .0125, z + .010 if k != 5 else z + .014), (.0215 if k != 5 else .0135, z + .016 if k != 5 else z + .022), (.014, fin - .006)]
        z = fin
    C += [(.0135, -.110), (.010, -.098)]
    plaque(t, np.array(C), .0090, "Fer", (0, .0045, 0), MUR, .0014, use=.45, sale=.15)
    for k in range(12):
        vis(t, (-.0095, -.0044, -.150 - .042 * k), (0, -1, 0), .0022, "Fer")
    etoile(t, (-.002, -.0044, -.1175), MUR, .0100, .0070, .0026, .0018, "Fer", use=.9)
    # Étrier : il embrasse la lame et prend un cran.
    zc = -.435
    for y in (-.0085, .0085):
        plaque(t, [(-.024, -.014), (.027, -.014), (.030, 0), (.027, .014), (-.024, .014), (-.027, 0)], .0040, "Fer", (0, y + .002, zc), MUR, .0008, fil=0, use=.6)
    for x in (-.0215, .0245):
        tube(t, [(x, -.0125, zc), (x, .0125, zc)], .0048, "Fer", 10, use=.7)
    L = courbe([(.0245, 0, zc), (.034, 0, zc - .020), (.030, 0, zc - .120), (.024, 0, zc - .260), (.010, 0, zc - .300), (0, 0, zc - .325)], 6)
    membre(t, L, .0046, .0046, "Fer", 10, (0, 1, 0), use=.5)
    # Tige torsadée, bague, crochet.
    for z in (-.752, -.930):
        galbe(t, [(.0055, -.010), (.0105, -.008), (.0118, 0), (.0105, .008), (.0055, .010)], (0, 0, z), "Fer", 16, use=.6)
    Z = np.linspace(-.750, -.932, 46)
    membre(t, np.stack([Z * 0, Z * 0, Z], 1), .0068, .0068, "Fer", 12, (0, 1, 0), carre=5, vrille=lambda s: TAU * 1.5 * np.clip((s - .08) / .84, 0, 1), use=lambda a, s: .2 + .6 * (np.abs(np.sin(2 * a)) > .8))
    b = np.linspace(0, 1, 15)
    L = courbe([(0, 0, -.930), (-.001, 0, -.985), (-.010, 0, -1.020), (-.006, 0, -1.066), (.022, 0, -1.090), (.050, 0, -1.072), (.056, 0, -1.040), (.049, 0, -1.022), (.040, 0, -1.026)], 7)
    s = np.linspace(0, 1, len(L))
    membre(t, L, np.interp(s, [0, .5, .85, 1], [.0062, .0078, .0050, .0030]), np.interp(s, [0, .5, .85, 1], [.0062, .0068, .0046, .0030]), "Fer", 12, (0, 1, 0), use=lambda a, q: .3 + .6 * np.exp(-((q - .58) / .1) ** 2))
    boule(t, L[-1], .0042, "Fer", 10, 6, use=.6)
    t.ancre("crochet", (.022, 0, -1.082))
    return t


def _queue(t, L, mat="Fer", large=(.0125, .0085, .0125), ep=.0030, haut=(0, 0, 1), R=SOL, o=(0, 0, 0)):
    """Queue de casserole : fer plat qui s'affine puis s'évase, œil au bout."""
    L = courbe(L, 7)
    s = np.linspace(0, 1, len(L))
    membre(t, L, np.interp(s, [0, .18, .7, 1], [large[0] * 1.5, large[1], large[1], large[2] * .8]), ep, mat, 12, haut, carre=3.5, use=lambda a, q: .3 + .4 * (q > .4) * (q < .85), o=o, R=R)
    d = unit(L[-1] - L[-2])
    K = _reperes(L[-2:], haut)[0]
    anneau(t, place(L[-1] + d * .011, o, R), .0100, .0034, mat, axe=place(K[1], R=R), cotes=9, n=20, use=.7)
    return place(L[-1] + d * .011, o, R)


def Casseroles():
    """Trois cuivres sur leur barre : casserole, poêle martelée, écumoire. Étamés dedans, rivets, un fond noirci."""
    t = Toile("Casseroles", 723)
    # Barre : origine au milieu, au mur ; l'axe de la barre est à 6 cm du mur.
    tube(t, [(x, -.060, 0) for x in np.linspace(-.335, .335, 9)], .0068, "Fer", 12, use=.6)
    for s in (-1, 1):
        galbe(t, [(.0068, -.002), (.0115, .001), (.0125, .006), (.0090, .012), (.0060, .016), (0, .017)], (s * .334, -.060, 0), "Laiton", 16, np.array([[0, 1, 0], [0, 0, s], [s, 0, 0]]) if s > 0 else np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]]), use=.6)
        x = s * .285
        plaque(t, courbe([(0, -.050), (.011, -.040), (.0075, -.018), (.013, 0), (.0075, .018), (.011, .034), (0, .050), (-.011, .034), (-.0075, .018), (-.013, 0), (-.0075, -.018), (-.011, -.040), (0, -.050)], 3)[:-1], .0045, "Fer", (x, -.0002, 0), MUR, .0010, use=.5)
        for z in (-.034, .034):
            clou(t, (x, -.0046, z), (0, -1, 0), .0052)
        membre(t, courbe([(x, -.002, -.004), (x, -.030, -.017), (x, -.055, -.0135), (x, -.0705, -.004), (x, -.0700, .010)], 6), .0062, .0038, "Fer", 10, (1, 0, 0), carre=3, use=.5)
    marteau = lambda f, g: lambda a, s, z: -.0005 * np.clip(nuage(np.stack(np.broadcast_arrays(np.cos(a) * 1., np.sin(a) * 1., s * f), -1), 8, g, 1), -.2, .8)

    def esse(x):
        """Crochet en S ; rend le point bas où l'œil de la queue s'accroche."""
        q = [(x, -.060 + .0098 * cos(b), .0098 * sin(b)) for b in np.linspace(-.5, pi * 1.02, 9)][::1]
        bas = -.046
        L = courbe(q + [(x, -.0680, -.018), (x, -.0620, -.032)] + [(x, -.0610 - .0090 * cos(b), bas - .0005 - .0090 * sin(b)) for b in np.linspace(pi * 1.02, .0, 7)][::1], 4)
        tube(t, L, np.r_[np.linspace(.0016, .0026, 5), np.full(len(L) - 10, .0026), np.linspace(.0026, .0016, 5)], "Fer", 8, use=.6)
        return vec(x, -.0612, bas - .0090)
    # Chaque ustensile est fait debout (ouverture vers +Z, queue vers +X), puis pendu.
    def pend(u, oeil, x, lacet=0., retourne=False):
        p = esse(x)
        # queue vers le haut ; ouverture vers le mur (fond visible) ou vers la pièce
        K = np.array([[0, 0, 1.], [1, 0, 0], [0, 1, 0]]) if not retourne else np.array([[0, 0, 1.], [-1, 0, 0], [0, -1, 0]])
        K = K @ tourne((0, 0, 1), lacet).T
        bas = vec(0, 0, -.0026 - .0066)
        o = p + bas - vec(oeil) @ K
        for i in range(len(u.P)):
            t.P.append(u.P[i] @ K + o), t.F.append(np.where(u.F[i] >= 0, u.F[i] + t.n, -1)), t.T.append(u.T[i]), t.C.append(u.C[i]), t.G.append(u.G[i])
        t.M += u.M
        t.n += u.n

    def rivets(u, x, z, d=(1, 0, 0)):
        for y, dz in ((-.0095, 0), (.0095, 0), (0, -.010)):
            vis(u, (x - .0006 - 9 * y * y, y, z + dz), d, .0034, "Cuivre")
    # Casserole : bord roulé, bec ; fond tourné vers la pièce.
    u = Toile("casserole", 7231)
    r, h = .078, .082
    bec = lambda A: A + np.stack([0 * A[..., 0], -.010 * np.exp(-((np.arctan2(A[..., 1], A[..., 0]) + pi / 2) / .20) ** 2) * np.clip((A[..., 2] - h * .72) / (h * .28), 0, 1) ** 2, 0 * A[..., 0]], -1)
    galbe(u, profil([(0, 0), (r * .90, 0), (r * .97, .003), (r, .010)], [(r, .010), (r * 1.005, h * .5), (r * 1.01, h * .96)], [(r * 1.01, h * .96), (r * 1.040, h * .975), (r * 1.045, h), (r * 1.02, h * 1.012), (r * .995, h)], n=6), (0, 0, 0), "Cuivre", 48, dr=marteau(70, 3), forme=bec, use=lambda a, s, z: .25 + .5 * (z > h * .95), sale=lambda a, s, z: np.clip(.8 - s / (r * .95), 0, 1) * .75 + .5 * (np.abs(s - r * .98) < .006))
    galbe(u, profil([(r * .995, h), (r * .975, h * .9), (r * .965, .014)], [(r * .965, .014), (r * .93, .005), (0, .0035)], n=5), (0, 0, 0), "Plomb", 48, use=.3, sale=.1, forme=bec)
    oeil = _queue(u, [(r * .99, 0, h * .64), (r + .022, 0, h * .70), (r + .080, 0, h * .92), (r + .150, 0, h * 1.02)])
    plaque(u, [(-.0165, -.018), (.0165, -.018), (.0165, .004), (-.0165, .004)], .0026, "Fer", (r * .992, 0, h * .66), np.array([[0, 1., 0], [0, 0, 1], [1, 0, 0]]), .0007, use=.5)
    rivets(u, r * .992 + .0040, h * .62)
    pend(u, oeil, -.205, .30)
    # Poêle : évasée, martelée ; dedans étamé tourné vers la pièce.
    u = Toile("poele", 7232)
    r, h = .098, .038
    galbe(u, profil([(0, 0), (r * .74, 0), (r * .80, .003), (r * .90, h * .45), (r, h * .96)], [(r, h * .96), (r * 1.022, h * .99), (r * 1.022, h * 1.03), (r * .995, h * 1.02)], n=6), (0, 0, 0), "Cuivre", 48, dr=marteau(90, 8), use=.35, sale=lambda a, s, z: .55 * (s < r * .75))
    galbe(u, profil([(r * .995, h * 1.02), (r * .88, h * .50), (r * .785, .0060)], [(r * .785, .0060), (r * .72, .0032), (0, .0030)], n=6), (0, 0, 0), "Plomb", 48, dr=marteau(90, 12), use=lambda a, s, z: .3 + .4 * (z > h * .9), sale=lambda a, s, z: .35 * np.clip(nuage(np.stack(np.broadcast_arrays(np.cos(a) * s * 9, np.sin(a) * s * 9, z * 0), -1), 2, 6, 3) + .35, 0, 1) * (z < .012))
    oeil = _queue(u, [(r * .93, 0, h * .60), (r + .020, 0, h * .85), (r + .070, 0, h * 1.15), (r + .140, 0, h * 1.25)])
    rivets(u, r * .905, h * .66, unit(vec(-1, 0, .75)))
    pend(u, oeil, .010, -.10, True)
    # Écumoire : disque percé, long manche.
    u = Toile("ecumoire", 7233)
    a = np.arange(40) * TAU / 40
    galbe(u, profil([(0, -.0120), (.030, -.0095), (.048, -.0030), (.0545, .0022)], [(.0545, .0022), (.0560, .0030), (.0545, .0040)], [(.0545, .0040), (.0475, -.0010), (.030, -.0073), (0, -.0098)], n=5), (0, 0, 0), "Cuivre", 40, dr=lambda a, s, z: .0003 * np.sin(a * 9 + s * 200), use=.4)
    for rr, n in ((0, 1), (.012, 6), (.0235, 12), (.035, 18)):
        for k in range(n):
            b = k * TAU / max(1, n) + rr * 30
            zz = np.interp(rr, [0, .030, .048], [-.0098, -.0073, -.0010])
            for e, w in ((.0006, zz + .0004), (-.0006, zz - .0030)):
                galbe(u, [(.0024, -.0004), (.0023, .0003), (0, .0003)] if e > 0 else [(0, -.0003), (.0023, -.0003), (.0024, .0004)], (rr * cos(b), rr * sin(b), w), "Suie", 9, use=0.)
    oeil = _queue(u, [(.046, 0, .0010), (.066, 0, .0100), (.120, 0, .0240), (.215, 0, .0250)], large=(.0100, .0052, .0095), ep=.0024)
    for y in (-.0055, .0055):
        vis(u, (.049, y, .0034), (-.1, 0, 1), .0028, "Cuivre")
    pend(u, oeil, .215, .16, True)
    return t


def faience(t, P, o, cotes, use=.1, sale=0., mat="Faience", **k):
    return galbe(t, P, o, mat, cotes, use=use, sale=sale, **k)


def _liseret(t, r, z, o, e=.0022, mat="Gres", cotes=40, dr=None):
    """Filet d'émail sauge peint au tour."""
    galbe(t, [(r - .001, z - e), (r + .0004, z - e * .8), (r + .0006, z), (r + .0004, z + e * .8), (r - .001, z + e)], o, mat, cotes, use=0., dr=dr)


def _assiette(t, o, r, ebreche=None, mat="Faience"):
    dr = None if ebreche is None else (lambda a, s, z: -.0052 * np.exp(-((a - ebreche) / .045) ** 2) * (np.abs(s - r * 1.06) < r * .075))
    P = profil([(0, .0030), (r * .50, .0030), (r * .53, 0), (r * .58, 0), (r * .60, .0040)], [(r * .60, .0040), (r * .74, .0105), (r * .985, .0190)], [(r * .985, .0190), (r, .0208), (r * .985, .0226)], [(r * .985, .0226), (r * .76, .0150), (r * .68, .0100), (r * .56, .0070), (0, .0068)], n=3)
    galbe(t, P, o, mat, 44, dr=dr, use=.1, sale=lambda a, s, z: .0 + (.5 * np.exp(-((a - ebreche) / .06) ** 2) * (np.abs(s - r * 1.06) < r * .05) if ebreche is not None else 0))
    galbe(t, [(r * .905, .0190), (r * .945, .0213), (r * .955, .0222), (r * .915, .0203)], o, "Gres", 48, use=0.)


def Vaisselle():
    """Pile d'assiettes, bols, pichet de faïence crème au filet sauge ; une ébréchure, un torchon plié dessous."""
    t = Toile("Vaisselle", 724)
    x, y = np.meshgrid(np.linspace(-.5, .5, 26), np.linspace(-.5, .5, 18))
    for k in range(3):                                                                          # torchon plié en trois
        g = .0011 * nuage(np.stack([x * 5, y * 5, x * 0 + .35 * k], -1), 1, 3, 3)
        zz = .0013 + .0030 * k + g + .0012 * np.exp(-((np.abs(x) - .30) / .05) ** 2)
        G = np.stack([-.105 + x * (.222 - .004 * k), .004 + y * (.235 - .006 * k) + .002 * np.sin(x * 7 + k), zz], -1)
        sandwich(t, *epais(G, .0026), "LinIndigo", use=.15 + .4 * (np.abs(x) > .48), sale=.05)
    z = .0088
    for k, r in enumerate((.108, .107, .1075, .106, .084, .0835)):
        o = vec(-.105 + t.h(-.0025, .0025), .004 + t.h(-.0025, .0025), z)
        _assiette(t, o, r, 5.1 if k == 3 else None)
        z += .0078
    # Bols gigognes, le dernier penché.
    Pb = lambda r: profil([(0, .0030), (r * .40, .0030), (r * .42, 0), (r * .50, 0), (r * .52, .0050)], [(r * .52, .0050), (r * .80, r * .26), (r * .965, r * .62), (r, r * .88)], [(r, r * .88), (r * 1.005, r * .91), (r * .97, r * .92)], [(r * .97, r * .92), (r * .925, r * .62), (r * .76, r * .29), (r * .45, .0110), (0, .0100)], n=3)
    for k, (dz, inc) in enumerate(((0, 0), (.0215, .02), (.0430, .075))):
        r = .062
        K = incline(SOL, (1, .4, 0), inc)
        o = vec(.120 + .001 * k, -.070, dz + .0008 * k)
        galbe(t, Pb(r), o, "Faience", 40, K, use=.1, dr=(lambda a, s, z: -.004 * np.exp(-((a - 4.2) / .06) ** 2) * (z > r * .86)) if k == 1 else None, sale=.03)
        galbe(t, [(r * .966, r * .635), (r * .9735, r * .640), (r * .982, r * .70), (r * .9735, r * .705)], o, "Gres", 44, K, use=0.)
    # Pichet : panse, col, bec tiré, anse rapportée au pouce.
    o = vec(.122, .068, 0)
    H = .205
    bec = lambda A: A + np.stack([0 * A[..., 0], -np.exp(-((np.abs(np.arctan2(A[..., 1], A[..., 0]) + 2.0)) / .26) ** 2) * np.clip((A[..., 2] - H * .78) / (H * .22), 0, 1) ** 1.6 * .024, np.exp(-((np.abs(np.arctan2(A[..., 1], A[..., 0]) + 2.0)) / .26) ** 2) * np.clip((A[..., 2] - H * .78) / (H * .22), 0, 1) ** 2 * .007], -1) + np.stack([-np.exp(-((np.abs(np.arctan2(A[..., 1], A[..., 0]) + 2.0)) / .26) ** 2) * np.clip((A[..., 2] - H * .78) / (H * .22), 0, 1) ** 1.6 * .011, 0 * A[..., 0], 0 * A[..., 0]], -1)
    P = profil([(0, .003), (.036, .003), (.038, 0), (.043, 0), (.045, .006)], [(.045, .006), (.060, .038), (.0665, .078), (.058, .118), (.0420, .152), (.0395, .172), (.0455, .198)], [(.0455, .198), (.0480, .203), (.0470, .207), (.0440, .206)], [(.0440, .206), (.0365, .174), (.0385, .152), (.0540, .117), (.0615, .078), (.040, .012), (0, .010)], n=4)
    galbe(t, P, o, "Faience", 48, forme=bec, use=.1, dr=lambda a, s, z: .0004 * np.sin(z * 900) * (z < .15), sale=lambda a, s, z: .25 * (z < .004))
    for zc, e in ((.0905, .0020), (.0985, .0009), (.1525, .0016)):
        _liseret(t, np.interp(zc, [.078, .118, .152], [.0665, .0585, .0422]) + .0006, zc, o, e)
    for k in range(7):                                                                        # brins peints au pinceau sur la panse
        a = -pi / 2 - .95 + k * .32
        zc = .066
        r = .0658
        q = lambda da, dz: o + ((r + .0007 - 2.2 * (zc + dz - .078) ** 2 * 3) * cos(a + da), (r + .0007 - 2.2 * (zc + dz - .078) ** 2 * 3) * sin(a + da), zc + dz)
        tube(t, [q(0, -.016), q(.02, 0), q(0, .016)], [.0004, .0009, .0004], "Gres", 5, use=0.)
        for s in (-1, 1):
            for dz in (-.006, .003, .010):
                tube(t, [q(.01, dz - .004), q(s * .09, dz + .003)], [.0009, .0004], "Gres", 5, use=0.)
    d = vec(cos(1.15), sin(1.15), 0)
    L = courbe([o + d * .041 + (0, 0, .184), o + d * .060 + (0, 0, .197), o + d * .086 + (0, 0, .176), o + d * .092 + (0, 0, .136), o + d * .080 + (0, 0, .098), o + d * .060 + (0, 0, .086)], 7)
    s = np.linspace(0, 1, len(L))
    membre(t, L, .0092 - .0025 * s + .0022 * (s > .95), .0052, "Faience", 14, np.cross(d, (0, 0, 1)), carre=2.4, use=.1)
    return t


def Theiere():
    """Théière de grès sauge : côtes douces, anse d'osier sur pattes de laiton, bec verseur, couvercle à bouton."""
    t = Toile("Theiere", 725)
    cotes_ = lambda a, s, z: .0014 * np.cos(a * 16) * np.clip((z - .010) / .03, 0, 1) * np.clip((.108 - z) / .02, 0, 1)
    galbe(t, profil([(0, .004), (.044, .004), (.046, 0), (.052, 0), (.054, .005)], [(.054, .005), (.076, .030), (.084, .058), (.074, .088), (.050, .108), (.040, .112)], [(.040, .112), (.0405, .117), (.0365, .1175)], [(.0365, .1175), (.0345, .108), (.060, .088), (.070, .06)], n=7), (0, 0, 0), "Gres", 64, dr=cotes_, use=.2, sale=lambda a, s, z: .4 * (z < .004) + .25 * (np.cos(a * 16) < -.8) * (z > .01) * (z < .1))
    galbe(t, profil([(.0355, .1135), (.0385, .1180), (.0400, .1195), (.0385, .1215)], [(.0385, .1215), (.026, .1300), (.010, .1340)], [(.0065, .1350), (.0058, .1390)], [(.0058, .1390), (.0110, .1440), (.0118, .1500), (.0070, .1545), (0, .1555)], n=5), (0, 0, 0), "Gres", 40, use=.25, sale=lambda a, s, z: .5 * (np.abs(z - .1365) < .002) + .4 * (z < .1185))
    galbe(t, [(.0055, .1358), (.0078, .1362), (.0080, .1378), (.0055, .1382)], (0, 0, 0), "Laiton", 20, use=.5)
    L = courbe([(-.066, 0, .040), (-.088, 0, .050), (-.106, 0, .072), (-.116, 0, .096), (-.128, 0, .112), (-.134, 0, .114)], 7)
    s = np.linspace(0, 1, len(L))
    membre(t, L, np.interp(s, [0, .15, .5, .85, 1], [.0250, .0195, .0125, .0082, .0092]), np.interp(s, [0, .15, .5, .85, 1], [.0260, .0200, .0125, .0078, .0084]), "Gres", 24, (0, 1, 0), bouts=(True, False), use=.25, dr=lambda a, q: .0006 * np.cos(a * 8) * (q < .7))
    galbe(t, [(.0092, -.001), (.0082, -.0025), (.0055, -.006), (0, -.007)], L[-1], "Suie", 16, np.array([_reperes(L[-2:], (0, 1, 0))[0][0], (0, 1, 0), unit(L[-1] - L[-2])]), use=0.)
    galbe(t, [(.0100, -.0045), (.0106, -.002), (.0102, .0006), (.0086, .0008)], L[-1], "Laiton", 20, np.array([_reperes(L[-2:], (0, 1, 0))[0][0], (0, 1, 0), unit(L[-1] - L[-2])]), use=.7)
    # Anse haute : laiton, osier tressé au milieu.
    for s_ in (-1, 1):
        galbe(t, [(.0085, -.002), (.0085, .002), (.006, .0042), (0, .005)], (s_ * .0640, 0, .0985), "Laiton", 14, np.array([_reperes(np.array([(0, 0, 0), (s_ * .6, 0, .8)]), (0, 1, 0))[0][0], (0, 1, 0), unit((s_ * .6, 0, .8))]), use=.5)
        anneau(t, (s_ * .0685, 0, .1070), .0058, .0016, "Laiton", axe=(0, 1, 0), n=16, cotes=7, use=.6)
    b = np.linspace(-.08, pi + .08, 33)
    A = np.stack([.0700 * np.cos(b), 0 * b, .113 + .083 * np.sin(b)], 1)
    membre(t, A, .0036, .0026, "Laiton", 10, (0, 1, 0), use=.5)
    M = A[8:25]
    c = np.linspace(0, 1, 200)
    Q = np.stack([np.interp(c, np.linspace(0, 1, 17), M[:, i]) for i in range(3)], 1)
    N = unit(Q - (0, 0, .113))
    for p in (0, pi):
        tube(t, Q + N * (np.cos(c * TAU * 15 + p) * .0048)[:, None] + np.outer(np.sin(c * TAU * 15 + p) * .0056, (0, 1, 0)), .0017, "Osier", 5, use=.4)
    # Le thé qui goutte du bec, deux éclats jusqu'à la terre, le talon noirci par le trépied.
    peau = Peau(t, lambda m: m == "Gres")
    for x, y, z, long, large, f, g in ((-.0735, -.012, .066, .052, .009, .75, 3), (-.0700, .018, .060, .038, .006, .55, 8), (.030, -.070, .078, .040, .005, .40, 5)):
        n = unit(vec(x, y, 0))
        peau.coulure((x, y, z), n, long, large, force=f, graine=g, portee=.05)
    for c, n, l, g in (((.0262, -.0262, .1213), (.5, -.5, .7), .0042, 2), ((-.030, -.0715, .070), (-.38, -.92, .1), .0036, 6), ((.0520, -.0610, .046), (.62, -.78, 0), .0026, 9)):
        peau.tache(c, n, l, .9, .9, 0., g, .75, 3, 12, matiere="TerreCuite")
    return t


def Tasse():
    """Tasse de faïence sur sa soucoupe, thé encore chaud, filet sauge, éclat au bord."""
    t = Toile("Tasse", 726)
    galbe(t, profil([(0, .0022), (.028, .0022), (.030, 0), (.034, 0), (.036, .003)], [(.036, .003), (.052, .0085), (.0655, .0150)], [(.0655, .0150), (.0672, .0165), (.0655, .0178)], [(.0655, .0178), (.050, .0110), (.0300, .0062)], [(.0290, .0052), (0, .0052)], n=5), (0, 0, 0), "Faience", 48, use=.1, sale=lambda a, s, z: .35 * np.exp(-((a - 5.3) / .5) ** 2) * (np.abs(s - .100) < .012) * (z < .012))
    galbe(t, [(.0570, .0136), (.0600, .0158), (.0614, .0166), (.0588, .0146)][::-1], (0, 0, 0), "Gres", 48, use=0.)
    o = vec(.001, .001, .0050)
    galbe(t, profil([(0, .002), (.021, .002), (.022, 0), (.0255, 0), (.0265, .004)], [(.0265, .004), (.036, .020), (.0405, .042), (.0425, .066)], [(.0425, .066), (.0430, .0680), (.0405, .0682)], [(.0405, .0682), (.0385, .042), (.0365, .030)], n=6), o, "Faience", 48, use=.1, dr=lambda a, s, z: -.0024 * np.exp(-((a - 3.9) / .07) ** 2) * (z > .0655), sale=lambda a, s, z: .3 * np.exp(-((a - 3.9) / .07) ** 2) * (z > .0655))
    _liseret(t, .0420, .0580, o, .0015)
    galbe(t, [(.0398, .0545), (.030, .0543), (0, .0543)], o, "VerreAmbre", 40, use=0.)
    galbe(t, [(.0395, .0520), (.020, .0500), (0, .0490)], o, "Cuir", 32, use=0., sale=.3)
    L = courbe([o + (.0400, 0, .0545), o + (.054, 0, .0580), o + (.0655, 0, .0470), o + (.0610, 0, .0280), o + (.0470, 0, .0190), o + (.0345, 0, .0200)], 7)
    s = np.linspace(0, 1, len(L))
    membre(t, L, .0048 - .001 * np.sin(pi * s), .0032, "Faience", 12, (0, 1, 0), use=.1)
    boule(t, L[4] + (0, 0, .0035), .0034, "Faience", 10, 5, use=.1)
    # Cuillère de laiton couchée dans la soucoupe.
    K = incline(SOL, (0, 0, 1), -.95)
    q = place(courbe([(-.005, -.0535, .0150), (.020, -.0515, .0150), (.055, -.0490, .0185), (.084, -.0480, .0215)], 6), (0, 0, 0), K)
    membre(t, q, np.r_[np.linspace(.0018, .0013, 12), np.linspace(.0014, .0032, 7)], .0011, "Laiton", 9, (0, 0, 1), use=.6)
    M = incline(K, K[1], .1)
    galbe(t, [(0, -.0035), (.007, -.0025), (.0098, .0008), (.0095, .0012), (.0066, -.0012), (0, -.0020)], place((-.0180, -.0540, .0172), R=K), "Laiton", 22, M, forme=lambda A: A * vec(1.5, 1, 1), use=.6)
    t.ancre("vapeur", (0, 0, .062))
    return t


def a_plat(t, u, v):
    """Relit la dernière peau à plat, selon deux axes : une tranche coupée n'a pas de centre."""
    F = np.where(t.F[-1] < 0, t.F[-1][:, :1], t.F[-1])
    t.T[-1] = np.concatenate(t.P)[F][..., [u, v]].astype(t.T[-1].dtype)


def Pain():
    """Miche entamée sur sa planche : grignes ouvertes, mie alvéolée, deux tranches, couteau, miettes."""
    t = Toile("Pain", 727)
    # Planche en goutte, trou pour la pendre, rayures du couteau.
    b = np.linspace(-pi / 2, pi / 2, 9)
    C = np.concatenate([[(-.135, -.100), (.115, -.100)], [(.150, -.078), (.168, -.040), (.195, -.022)], np.stack([.232 + .022 * np.cos(b), .022 * np.sin(b)], 1), [(.195, .022), (.168, .040), (.150, .078)], [(.115, .100), (-.135, .100)], np.stack([-.135 - .018 * np.cos(b), .100 - .200 * np.linspace(0, 1, 9)], 1)[1:-1]])
    plaque(t, C, .020, "ChenePatine", (0, 0, 0), SOL, .0035, fil=0, use=.5)
    galbe(t, [(.0095, -.0004), (.0082, .0010), (.0078, .0006), (0, .0006)], (.232, 0, .0198), "Suie", 20, use=0.)
    anneau(t, (.232, 0, .0200), .0095, .0016, "ChenePatine", axe=(0, 0, 1), n=22, cotes=6, use=.8)
    for k in range(11):
        x, y, a, l = t.h(-.02, .125), t.h(-.07, .07), t.h(1.2, 1.9), t.h(.03, .07)
        d = vec(cos(a), sin(a), 0) * l / 2
        tube(t, [vec(x, y, .0197) - d, vec(x, y, .0199), vec(x, y, .0197) + d], [.0002, .0006, .0002], "BoisBout", 5, use=0., sale=.4)
    # Miche : corps le long de X, coupée net à droite.
    z0 = .0196
    X = np.concatenate([np.linspace(-.128, -.112, 6), np.linspace(-.106, .034, 44)])
    s = (X + .128) / .256
    W = .068 * np.sin(pi * np.clip(s, .004, 1) ** .78) ** .48
    H = .088 * np.sin(pi * np.clip(s, .004, 1) ** .80) ** .55
    a = np.arange(46) * TAU / 46
    ca, sa = np.cos(a), np.sin(a)
    py = np.sign(ca) * np.abs(ca) ** .88
    pz = np.where(sa > 0, sa, sa * .16)
    A = np.stack([np.broadcast_to(X[:, None], (len(X), 46)), W[:, None] * py, H[:, None] * (pz + .16) / 1.16], 2)
    gr = 0
    for xg in (-.074, -.030, .014):                                                               # trois grignes de biais
        u = (A[..., 0] - xg - .42 * A[..., 1])
        gr = gr + np.exp(-(u / .0088) ** 2) * (sa > .25) * np.clip((sa - .25) * 3, 0, 1)
        A[..., 2] += .0042 * (np.exp(-((u - .0140) / .0062) ** 2)) * (sa > .25) * np.clip((sa - .25) * 3, 0, 1)
    A[..., 2] -= .0068 * gr
    bosse = nuage(A, 26, 5, 4)
    A += .0022 * bosse[..., None] * np.stack([0 * bosse, np.broadcast_to(py, bosse.shape), np.broadcast_to(np.maximum(sa, 0), bosse.shape)], -1)
    farine = np.clip(.25 + .9 * nuage(A, 30, 9, 3) + .4 * sa - 1.2 * gr, 0, 1)
    t.peau(A + vec(-.012, .012, z0), "Croute", bouts=(True, False), use=(.50 * farine ** 2).ravel(), sale=(np.clip(.30 + .30 * gr + .45 * np.clip(1 - sa, 0, 1) * (sa < .2) + .18 * (bosse > .15), 0, 1)).ravel())

    def mie(contour, x, dx, g):
        """Tranche vue de face : croûte mince, mie à trous."""
        c = vec(0, 0, contour[:, 2].max() * .46)
        R = []
        for f in np.linspace(1, 0, 15):
            q = contour * (0, f, f) + c * (1 - f)
            trou = np.clip(nuage(q + (0, 0, g), 95, int(g) + 3, 2) - .22, 0, 1) * (f < .95) * .0125 + .0008 * nuage(q, 200, 8, 1) * (f < .97)
            q[:, 0] = x - dx * trou
            R.append(q)
        return np.array(R), trou
    M, _ = mie(A[-1], A[-1][0, 0], 1, 1)
    trous = np.clip((A[-1][0, 0] - M[..., 0]) * 130, 0, 1)
    t.peau(M + vec(-.012, .012, z0), "Mie", bouts=(False, False), use=.1, sale=(.1 + .6 * trous + .35 * (np.arange(15) < 1)[:, None]).clip(0, 1).ravel())
    a_plat(t, 1, 2)
    # Deux tranches couchées l'une sur l'autre.
    for k, (o, lac, inc, e) in enumerate(((vec(.060, -.028, z0), .35, 0., .0135), (vec(.082, -.038, z0 + .0122), -.25, .10, .0120))):
        c = A[-6 + k] * vec(0, 1, 1) * (1, .93, .90)
        D, _ = mie(c, e / 2, 1, 5 + k)
        E, _ = mie(c, -e / 2, -1, 11 + k)
        # couchée : la coupe (axe X) devient la verticale
        K = np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]]) @ tourne((0, 0, 1), lac).T @ tourne((1, .3, 0), inc).T
        p = o + vec(0, 0, e / 2)
        m = vec(0, 0, c[:, 2].max() / 2)
        t.peau((np.array([c + (-e / 2, 0, 0), (c - m) * 1.012 + m + (-e / 6, 0, 0), (c - m) * 1.012 + m + (e / 6, 0, 0), c + (e / 2, 0, 0)]) - m) @ K + p, "Croute", bouts=(False, False), use=.1, sale=.45)
        t.peau((D - m) @ K + p, "Mie", bouts=(False, False), use=.1, sale=.12)
        a_plat(t, 0, 1)
        t.peau((E - m)[:, ::-1] @ K + p, "Mie", bouts=(False, False), use=.1, sale=.12)
        a_plat(t, 0, 1)
    # Couteau de boulanger.
    o, K = vec(.020, -.078, .0200), incline(SOL, (0, 0, 1), .10)
    C = np.concatenate([[(0, -.0095)], np.stack([np.linspace(.004, .118, 20), -.0110 + .0012 * (np.arange(20) % 2)], 1), [(.140, -.0060), (.150, .0030), (.146, .0075), (.120, .0098), (0, .0098)]])
    plaque(t, C, .0018, "Acier", o + (0, 0, .0055), K, .0007, use=.5)
    membre(t, place(courbe([(.004, 0, .0064), (-.020, 0, .0066), (-.060, .001, .0078), (-.098, -.002, .0066)], 6), o, K), np.interp(np.linspace(0, 1, 19), [0, .2, .55, .9, 1], [.0098, .0088, .0106, .0118, .0080]), np.interp(np.linspace(0, 1, 19), [0, .2, .55, .9, 1], [.0068, .0064, .0076, .0070, .0050]), "Chene", 16, (0, 0, 1), bout="BoisBout", use=.5)
    galbe(t, [(.0066, -.003), (.0074, -.0025), (.0074, .0025), (.0066, .003)], place((.002, 0, .0064), o, K), "Laiton", 18, np.array([K[1], K[2], K[0]]), forme=lambda A: A * vec(1.42, 1, 1), use=.6)
    for x in (-.028, -.060):
        vis(t, place((x, .0005, .0145 if x < -.05 else .0132), o, K), (0, 0, 1), .0028)
    for _ in range(34):                                                                        # miettes
        r = t.h(.0012, .0036)
        bloc(t, (t.h(.012, .150), t.h(-.060, .070), .0200 + r * .35), (r * 1.6, r * 1.2, r), t.h.parmi(("Mie", "Mie", "Croute")), tourne((0, 0, 1), t.h(0, 3)), arrondi=r * .4, eclat=r * .3, relief=r * .2, maille=.02, use=.2)
    return t


def _coiffe(t, o, r, z, mat="Lin", plis=18, jupe=.022):
    """Carré de toile noué sur un pot : dessus tendu, fronces sous la ficelle, jupe qui s'évase."""
    P = profil([(r * 1.34, z - jupe), (r * 1.18, z - jupe * .72), (r * 1.045, z - jupe * .46)], [(r * 1.045, z - jupe * .46), (r * 1.06, z - jupe * .25), (r * 1.05, z + .0005), (r * .96, z + .0035)], [(r * .96, z + .0035), (r * .5, z + .0052), (0, z + .0058)], n=4)
    jup = lambda a, s, z_: np.clip(1 - s / (jupe * .7), 0, 1) ** 1. * (.0042 * np.sin(a * plis * .5 + .6 * np.sin(a * 2)) + .0020 * np.sin(a * 4 + 1)) + .0010 * np.sin(a * plis + .8 * np.sin(a * 3)) * (z_ < z) + .0006 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), z_ * 40), -1), 4, 7, 2)
    galbe(t, P, o, mat, 54, dr=jup, use=.1)
    b = np.arange(49) * TAU / 24
    corde(t, vec(o) + np.stack([r * 1.062 * np.cos(b), r * 1.062 * np.sin(b), z - jupe * .46 + .0011 * (b / TAU - 1)], 1), .0011, "Corde", 2, 36, 3)
    q = vec(o) + (0, -r * 1.07, z - jupe * .46)
    for c in (-1, 1):
        corde(t, courbe([q, q + (c * .009, -.0035, .0040), q + (c * .013, -.0035, -.0010), q + (c * .003, -.0025, -.0008), q + (c * .010, -.0050, -.0200)], 5), .0010, "Corde", 2, 36, 3)


def Bocaux():
    """Cinq pots en rang : miel, sauge séchée, sel, baies, et un grès de la maison. Toile nouée ou bouchon de liège."""
    t = Toile("Bocaux", 728)
    xs = (-.212, -.106, .004, .108, .206)

    def verre(x, r, h, mat="Verre"):
        galbe(t, profil([(0, .0025), (r * .80, .0010), (r * .94, .0015), (r, .0070)], [(r, .0070), (r * 1.005, h * .5), (r, h * .74), (r * .86, h * .87), (r * .80, h * .91)], [(r * .80, h * .91), (r * .88, h * .935), (r * .88, h * .985), (r * .80, h)], [(r * .80, h), (r * .74, h * .99), (r * .74, h * .90), (r * .935, h * .74), (r * .935, h * .30), (r * .93, .012), (r * .80, .006), (0, .0065)], n=5), (x, 0, 0), mat, 36, use=0., dr=lambda a, s, z: .0005 * np.sin(a * 2 + 1))

    def dedans(x, r, h0, h1, mat, creux=0., **k):
        galbe(t, profil([(0, h0), (r * .88, h0), (r * .91, h0 + .005)], [(r * .91, h0 + .005), (r * .915, h1)], [(r * .915, h1), (r * .6, h1 + creux), (0, h1 + creux * 1.3)], n=4), (x, 0, 0), mat, 32, **k)
    grain = lambda f, g, e: lambda a, s, z: e * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 2, np.sin(a) * 2, z * 34), -1), f, g, 2)
    # Miel, toile de lin.
    verre(xs[0], .042, .120)
    dedans(xs[0], .042, .0066, .088, "VerreAmbre", -.0015, use=0.)
    dedans(xs[0], .034, .0070, .080, "Cire", 0., use=0., sale=.55)
    _coiffe(t, (xs[0], 0, 0), .0375, .1195, "Lin")
    # Sauge séchée, bouchon de liège.
    verre(xs[1], .046, .150)
    dedans(xs[1], .030, .0066, .100, "Sauge", .004, use=0., dr=grain(3, 4, .0040))
    for k in range(38):
        a, z = t.h(0, TAU), t.h(.014, .104)
        rr = t.h(.030, .0385)
        p = vec(xs[1] + rr * cos(a), rr * sin(a), z)
        d = unit(vec(-sin(a) * t.h(-1, 1), cos(a) * t.h(-1, 1), t.h(-1, 1)))
        feuille(t, p - d * .012, d, (cos(a), sin(a), 0), t.h(.022, .032), .0105, t.h.parmi(("Sauge", "Sauge", "SaugeTendre", "FeuilleMorte")), n=5, creux=.3, retombe=t.h(-.1, .15))
    bouchon = lambda x, r, h: _serre(t, len(t.T) - 1, 0, 5.) if galbe(t, profil([(r * .72, h - .010), (r * .74, h + .001)], [(r * .78, h + .0015), (r * .815, h + .016)], [(r * .80, h + .0190), (0, h + .0195)], n=3), (x, 0, 0), "PierreFoyer", 30, dr=grain(4, 8, .0012), use=.35, sale=.1) is not None else None
    bouchon(xs[1], .046, .149)
    # Grès de la maison, filet, toile indigo.
    galbe(t, profil([(0, .002), (.040, .002), (.043, 0), (.046, .003)], [(.046, .003), (.0525, .030), (.0540, .070), (.0480, .104), (.0405, .116)], [(.0405, .116), (.0440, .121), (.0445, .129), (.0405, .1315)], [(.0405, .1315), (.0370, .128), (.0370, .116)], n=6), (xs[2], .004, 0), "Gres", 48, dr=lambda a, s, z: .0005 * np.sin(z * 620) + .0004 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), z * 9), -1), 3, 2, 2), use=.25, sale=lambda a, s, z: .45 * (z < .005))
    etoile(t, (xs[2], .004 - .0537, .066), MUR, .0155, .0110, .0040, .0030, "Faience", use=.1, pied=.003)
    _coiffe(t, (xs[2], .004, 0), .0420, .1305, "LinIndigo", 20, .026)
    # Sel gris, bouchon et petite pelle de bois.
    verre(xs[3], .040, .104)
    dedans(xs[3], .040, .0066, .058, "Enduit", .005, use=0., dr=grain(8, 3, .0009))
    bouchon(xs[3], .040, .103)
    # Baies, toile ambre.
    verre(xs[4], .043, .134)
    dedans(xs[4], .034, .0068, .088, "TerreCuite", .003, use=0., sale=.35, dr=grain(5, 7, .0020))
    for k in range(60):
        a, z = k * 2.39996, .0115 + .084 * ((k * .618) % 1)
        rb = t.h(.0052, .0064)
        boule(t, (xs[4] + (.0385 - rb) * cos(a), (.0385 - rb) * sin(a), z), rb, "TerreCuite" if k % 5 else "FeuilleMorte", 8, 5, t.h(.85, 1.), use=.15, sale=.25 * (k % 3 == 0))
    _coiffe(t, (xs[4], 0, 0), .0385, .1335, "LinAmbre", 19, .023)
    # Deux étiquettes pendues.
    for x, r, z in ((xs[0], .0425, .097), (xs[4], .0435, .110)):
        q = vec(x + .012, -r - .0020, z - .024)
        u, v = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 6))
        G = np.stack([q[0] + (u - .5) * .024, q[1] + .0016 * np.sin(u * 3) + .0005, q[2] + (v - .5) * .030], -1)
        sandwich(t, G - (0, .0004, 0), G + (0, .0004, 0), "Page", uv=np.stack([.10 + .30 * u, .55 + .30 * v], -1))
        tube(t, courbe([q + (0, 0, .011), q + (-.002, -.0016, .016), q + (-.006, -.0025, .0265)], 4), .0006, "Corde", 5, use=0.)
    return t


def Mortier():
    """Mortier de calcaire à deux oreilles et bec, pilon usé d'un côté, sauge à demi broyée."""
    t = Toile("Mortier", 729)

    def forme(A):
        th = np.arctan2(A[..., 1], A[..., 0])
        haut = np.clip((A[..., 2] - .062) / .030, 0, 1)
        r = np.hypot(A[..., 0], A[..., 1])
        f = 1 + haut * (r > .045) * (.17 * np.exp(-((np.abs(np.abs(th) - 0)) / .20) ** 2) + .17 * np.exp(-((np.abs(np.abs(th) - pi)) / .20) ** 2)) + np.clip((A[..., 2] - .070) / .024, 0, 1) ** 2 * .13 * np.exp(-((th + pi / 2) / .16) ** 2)
        return A * np.stack([f, f, 1 - .030 * np.clip((A[..., 2] - .070) / .024, 0, 1) * np.exp(-((th + pi / 2) / .13) ** 2)], -1)
    galbe(t, profil([(0, 0), (.046, 0), (.049, .004)], [(.049, .004), (.048, .012), (.043, .019)], [(.043, .019), (.055, .038), (.0655, .066), (.0685, .088)], [(.0685, .088), (.0675, .0935), (.0610, .0945), (.0560, .0905)], [(.0560, .0905), (.0510, .060), (.0360, .034), (.0160, .026), (0, .0250)], n=6), (0, 0, 0), "CalcaireUse", 60, forme=forme,
          dr=lambda a, s, z: .0010 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 1.5, np.sin(a) * 1.5, z * 24), -1), 4, 5, 3) - .0038 * np.exp(-(((a - 3.9) / .07) ** 2 + ((z - .093) / .005) ** 2)), use=lambda a, s, z: .2 + .6 * (z > .086), sale=lambda a, s, z: .45 * (z < .006) + .45 * (s > .215) + .2 * (np.abs(z - .019) < .003))
    galbe(t, [(.0400, .0360), (.030, .0385), (.0, .0400)], (0, 0, 0), "Sauge", 24, dr=lambda a, s, z: .0030 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * (.05 - s) * 30, np.sin(a) * (.05 - s) * 30, z * 0), -1), 2, 3, 3), use=0., sale=.15)
    for k in range(13):
        a, r = t.h(0, TAU), t.h(.004, .032)
        feuille(t, (r * cos(a), r * sin(a), .0395), (cos(a * 2 + 1), sin(a * 2 + 1), .25), (t.h(-.3, .3), t.h(-.3, .3), 1), t.h(.014, .028), .010, t.h.parmi(("Sauge", "SaugeTendre", "FleurSauge")), n=5)
    d = unit(vec(.52, .20, .80))
    p = vec(-.016, -.006, .0400)
    K = _reperes(np.array([p, p + d]), (0, 1, 0))[0]
    galbe(t, profil([(0, -.003), (.0105, -.001), (.0165, .009), (.0168, .019)], [(.0168, .019), (.0120, .034), (.0088, .062), (.0092, .092)], [(.0092, .092), (.0125, .101), (.0138, .112), (.0105, .122), (0, .125)], n=6), p, "CalcaireUse", 28, np.array([K[0], K[1], d]), use=lambda a, s, z: .3 + .4 * (z > .095), sale=lambda a, s, z: .55 * np.clip((.022 - z) / .012, 0, 1), dr=lambda a, s, z: .0005 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), z * 30), -1), 3, 4, 2))
    for k in range(9):                                                                          # poussière d'herbe tombée autour
        a, r = t.h(0, TAU), t.h(.060, .085)
        feuille(t, (r * cos(a), r * sin(a), .0008), (cos(a * 3), sin(a * 3), 0), (0, 0, 1), t.h(.006, .013), .005, "Sauge", n=3, retombe=0.)
    return t


# -- foyer ---------------------------------------------------------------------------------------
def Chenets():
    """Paire de chenets, 0,70 d'axe en axe : jambes en arche, fût tors, pomme de laiton à facettes, volute."""
    t = Toile("Chenets", 731)
    forge = lambda g, e=.0006: lambda a, s: e * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), s * 22 + g), -1), 2, 5, 2)
    for c in (-1, 1):
        x = c * .35
        for s in (-1, 1):
            L = courbe([(x, -.180, .112), (x + s * .026, -.180, .104), (x + s * .060, -.182, .066), (x + s * .078, -.184, .024), (x + s * .100, -.186, .0075), (x + s * .116, -.186, .0130), (x + s * .112, -.186, .0240)], 6)
            q = np.linspace(0, 1, len(L))
            membre(t, L, np.interp(q, [0, .6, .85, 1], [.0120, .0105, .0085, .0040]), np.interp(q, [0, .6, .85, 1], [.0090, .0078, .0072, .0036]), "Fer", 14, (0, 1, 0), carre=3.6, dr=forge(c * s), use=.45, sale=lambda a, z: .35 * (z > .6))
        bloc(t, (x, -.180, .112), (.036, .030, .034), "Fer", arrondi=.0045, eclat=.003, relief=.0012, maille=.012, use=.7)
        # Fût : carré, tors, carré, avec bagues forgées.
        Z = np.linspace(.118, .405, 56)
        lx = .0098 + 0 * Z
        membre(t, np.stack([0 * Z + x, 0 * Z - .180, Z], 1), lx, lx, "Fer", 16, (0, 1, 0), carre=5.5, vrille=lambda s, c=c: c * TAU * .75 * np.clip((s - .26) / .44, 0, 1), dr=forge(3, .0004), use=lambda a, s: .15 + .7 * (np.abs(np.sin(2 * a)) > .82))
        for z, r in ((.186, .0165), (.326, .0165), (.398, .0180)):
            galbe(t, profil([(.009, z - .0090), (r * .84, z - .0080)], [(r * .84, z - .0080), (r, z - .002), (r, z + .002), (r * .84, z + .0080)], [(r * .84, z + .0080), (.009, z + .0090)], n=3), (x, -.180, 0), "Fer", 20, use=.55)
        # Pomme de laiton : seize facettes au ciseau.
        P = [(.0065, .404), (.0120, .409), (.0135, .413), (.0100, .418), (.0190, .428), (.0262, .4425), (.0262, .4535), (.0200, .4670), (.0110, .4740), (.0060, .4765), (.0072, .4800), (.0050, .4850), (0, .4870)]
        galbe(t, P, (x, -.180, 0), "Laiton", 16, use=.6, lisse=False, sale=lambda a, s, z: .5 * (np.abs(z - .418) < .003) + .4 * (np.abs(z - .4765) < .002))
        # Volute sur le devant et crochet à broche.
        L = np.concatenate([courbe([(x, -.190, .176), (x, -.206, .182), (x, -.224, .206)], 5)[:-1], spirale((x, -.2110, .2200), ((0, -1, 0), (0, 0, 1)), .0190, .0030, -.80, 8.2, 30)])
        q = np.linspace(0, 1, len(L))
        membre(t, L, .0062 - .0026 * q, .0044 - .0020 * q, "Fer", 10, (1, 0, 0), carre=3, use=.55)
        membre(t, courbe([(x, -.190, .300), (x, -.214, .292), (x, -.232, .302), (x, -.236, .322), (x, -.230, .330)], 6), np.linspace(.0058, .0036, 25), np.linspace(.0052, .0032, 25), "Fer", 10, (1, 0, 0), carre=3, use=.6)
        # Barre qui porte les bûches, brûlée au milieu, et son pied de derrière.
        L = courbe([(x, -.176, .106), (x, -.080, .104), (x, .040, .100), (x, .160, .101), (x, .200, .094), (x, .214, .060), (x, .218, .004)], 7)
        q = np.linspace(0, 1, len(L))
        membre(t, L, .0112, .0108, "Fer", 14, (1, 0, 0), carre=4, dr=forge(9 + c, .0009), use=lambda a, s: .35 + .3 * (s > .8), sale=lambda a, s: .75 * np.exp(-((s - .45) / .22) ** 2))
        galbe(t, [(0, 0), (.0190, 0), (.0195, .003), (.0150, .0060), (.0110, .0075)], (x, .218, 0), "Fer", 16, use=.4)
        membre(t, [(x, .150, .104), (x, .150, .118), (x, .151, .136)], [.0070, .0062, .0040], [.0070, .0062, .0040], "Fer", 8, (1, 0, 0), carre=3, use=.6, sale=.4)
    return t


def BuchesFoyer():
    """Trois bûches croisées sur leur lit de braise, cendre fine, flammes en langues. Ancre « feu » pour la lumière."""
    t = Toile("BuchesFoyer", 732)
    an, ro = np.meshgrid(np.arange(52) * TAU / 52, np.linspace(1, 0, 15))
    flou = lambda f, g: nuage(np.stack([np.cos(an) * ro * f, np.sin(an) * ro * f, an * 0 + g], -1), 1, 4, 3)
    bord = 1 + .13 * nuage(np.stack([np.cos(an), np.sin(an), an * 0], -1), 2.2, 6, 3) * ro
    cen = np.stack([np.cos(an) * ro * .265 * bord, np.sin(an) * ro * .150 * bord, .0004 + .026 * np.clip(1 - ro ** 2.2, 0, 1) * (1 + .6 * flou(3, 0))], -1)
    t.peau(cen, "Mortier", bouts=(False, False), use=.1, sale=np.clip(.95 - .9 * ro + .6 * flou(6, 5), 0, 1).ravel())

    def buche(p, q, r, feu, g):
        """Bûche : écorce fendue, aubier au bout, flanc mangé par le feu entre feu[0] et feu[1]."""
        p, q = vec(p), vec(q)
        s = np.linspace(0, 1, 58)
        d = unit(q - p)
        K = _reperes(np.array([p, q]), (0, 0, 1))[0]
        L = p + (q - p) * s[:, None] + K[0] * (.008 * np.sin(s * 4 + g))[:, None] + K[1] * (.005 * np.sin(s * 6 + g))[:, None]
        k = 34
        P = lambda a, s: np.stack(np.broadcast_arrays(np.cos(a) * 1.3, np.sin(a) * 1.3, s * 2.2 + g), -1)
        brule = lambda a, s: np.clip(np.minimum(s - feu[0], feu[1] - s) / .12, 0, 1) * np.clip(.62 - .75 * np.sin(a) + .5 * nuage(P(a, s), 2.5, 7 + g, 2), 0, 1)
        ecorce = lambda a, s: .0060 * np.abs(nuage(P(a, s) * vec(3.2, 3.2, .9), 2, 3 + g, 3)) + .0030 * nuage(P(a, s), 2, 5 + g, 2)
        carreaux = lambda a, s: np.minimum(np.abs(((a * 5 / pi + .3 * np.sin(s * 30)) % 1) - .5), np.abs(((s * 15 + .3 * np.sin(a * 3)) % 1) - .5) * 1.0) * 2     # charbon craquelé en carrés
        dr = lambda a, s: ecorce(a, s) * (1 - brule(a, s)) - r * .24 * brule(a, s) + .0055 * np.clip(carreaux(a, s) * 2.2, 0, 1) * (brule(a, s) > .3)

        def mat(am, sm):
            b = brule(am, sm)
            f = carreaux(am, sm)
            n = nuage(P(am, sm) * vec(1, 1, 2.2), 2.6, 11 + g, 3)
            return ["Braise" if x > .50 and z > .04 + .10 * (y > .7) else "Suie" if x > .26 else "Buche" for x, y, z in zip(b, f, n)]
        i = len(t.P)
        membre(t, L, r * (1 + .05 * np.sin(s * 5 + g)), r * .94, mat, k, (0, 0, 1), dr=dr, bout="BoisBout", use=lambda a, s: .15 + .5 * (ecorce(a, s) > .0042) * (1 - brule(a, s)), sale=lambda a, s: np.clip(1.4 * brule(a, s) + .6 * np.clip(1 - np.abs(brule(a, s) - .25) / .2, 0, 1), 0, 1) * (s > .02))
        _fondre(t, i)
        return L
    buche((-.285, .050, .070), (.262, .062, .066), .052, (.18, .88), 1)
    buche((-.240, -.078, .062), (.285, -.060, .060), .046, (.10, .80), 2)
    buche((-.225, -.100, .128), (.205, .105, .166), .043, (.14, .95), 3)
    for x, y, z, l, w, lac in ((.150, .004, .020, .090, .034, .7), (-.120, -.005, .022, .105, .030, -.4), (.02, .125, .018, .080, .028, .2), (-.02, -.130, .016, .070, .026, 1.1)):
        L = vec(x, y, z) + np.linspace(-.5, .5, 9)[:, None] * l * vec(cos(lac), sin(lac), .05)
        f = lambda am, sm, l=l: ["Braise" if m > .05 else "Suie" for m in nuage(np.stack([np.cos(am) * 2, np.sin(am) * 2, sm * 6 + l * 90], -1), 2, 3, 2)]
        membre(t, L, w * .5, w * .42, f, 12, dr=lambda a, s, l=l: .0035 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 2, np.sin(a) * 2, s * 5 + l * 50), -1), 2, 9, 2), carre=3, bout="Suie", use=.2)
    for k in range(64):                                                                        # lit de braises
        an, ra = t.h(0, TAU), t.h() ** .6
        x, y = .215 * ra * cos(an), .115 * ra * sin(an)
        z = .026 * (1 - ra ** 2 * .6) + .004
        e = t.h(.012, .027)
        bloc(t, (x, y, z), (e, e * t.h(.7, 1.), e * t.h(.6, .9)), "Braise" if t.h() < .62 - .35 * ra else t.h.parmi(("Suie", "Suie", "Mortier")), tourne((0, 0, 1), t.h(0, 3)) @ tourne((1, 0, 0), t.h(-.5, .5)), arrondi=e * .25, eclat=e * .2, relief=e * .06, maille=.03, use=.2)
    # Flammes : langues plates qui s'enroulent, chacune née d'une braise.
    for k, (x, y, z, h, w, pen) in enumerate(((-.020, .000, .120, .285, .030, .045), (.055, .010, .118, .225, .026, -.040), (-.095, .004, .100, .205, .025, .035), (.120, .004, .105, .165, .022, -.030), (-.050, .034, .105, .175, .020, -.050), (.020, -.040, .100, .150, .020, .040), (-.150, -.010, .075, .120, .017, .018), (.170, .010, .078, .100, .015, -.015))):
        s = np.linspace(0, 1, 18)
        L = np.stack([x + pen * s ** 1.5 + .016 * np.sin(s * 6.5 + k * 1.7) * s, y + .012 * np.sin(s * 5 + k) * s, z - .030 + (h + .030) * s], 1)
        larg = w * np.sin(pi * np.clip(s * .93 + .07, 0, 1) ** .62) ** .9 * (1 - .15 * np.sin(s * 9 + k)) + .0005
        membre(t, L, larg, larg * .30 + .0004, "Flamme", 10, (cos(k * 1.1) * .4, -1, 0), vrille=lambda q, k=k: .9 * q * (1 if k % 2 else -1), use=0.)
    t.ancre("feu", (.005, -.005, .215))
    return t


def _goutte(n=5):
    """Demi-contour du soufflet : poignée, ventre, col."""
    return courbe([(-.262, .0), (-.261, .0105), (-.250, .0185), (-.232, .0165), (-.196, .0135), (-.166, .0160), (-.146, .0340), (-.118, .0660), (-.078, .0880), (-.030, .0935), (.026, .0840), (.076, .0630), (.116, .0410), (.142, .0300), (.160, .0260)], n)


def Soufflet():
    """Soufflet de foyer posé à plat : deux ais de chêne, poumon de cuir plissé, clous de laiton, feuille sculptée."""
    t = Toile("Soufflet", 733)
    H = _goutte()
    C = np.concatenate([H[1:] * (1, -1), H[::-1][:-1]])
    plaque(t, C, .0125, "ChenePatine", (0, 0, 0), SOL, .0022, fil=0, use=.5)
    pente = lambda x: .078 - .030 * (x + .262) / .422                                          # l'ais du dessus remonte vers la poignée

    def leve(Q):
        Q = Q.copy()
        Q[..., 2] = Q[..., 2] + pente(Q[..., 0])
        return Q
    plaque(t, C, .0125, "ChenePatine", (0, 0, 0), SOL, .0022, fil=0, use=.6, forme=leve)
    # Cuir : huit plis entre les deux ais.
    h = H[(H[:, 0] > -.150) & (H[:, 0] < .158)]
    h = np.concatenate([[(-.1485, .0)], h * (1, .975) - (0, .001), [(.156, .0)]])
    P = np.concatenate([h * (1, -1), h[::-1][1:-1]])
    n = 21
    A, us, sa = [], [], []
    for i in range(n):
        f = i / (n - 1)
        pli = .5 - .5 * cos(f * 5 * TAU)
        Q = rentre(direct(P), .0015 + .0115 * pli + .002 * sin(f * 3))
        onde = .0016 * nuage(np.c_[Q * 30, np.full(len(Q), f * 5)], 1, 3, 2)
        A.append(np.c_[Q, .0115 + f * (pente(Q[:, 0]) + .0010 - .0115) + onde * sin(pi * f)])
        us.append(np.full(len(Q), .15 + .75 * (1 - pli))), sa.append(np.full(len(Q), .55 * pli))
    t.peau(np.array(A), "Cuir", bouts=(False, False), use=np.concatenate(us), sale=np.concatenate(sa))
    S = direct(P)
    pas = np.linalg.norm(np.roll(S, -1, 0) - S, axis=1)
    cum = np.r_[0, np.cumsum(pas)]
    bord = rentre(S, .0005)
    for d in np.arange(.012, cum[-1], .0255):
        i = int(np.searchsorted(cum, d) - 1)
        p = S[i] + (S[(i + 1) % len(S)] - S[i]) * (d - cum[i]) / pas[i]
        e = unit(S[(i + 1) % len(S)] - S[i])
        nn = vec(e[1], -e[0], 0)
        for z in (.0165, pente(p[0]) - .0045):                                                 # bande clouée dessus et dessous
            vis(t, vec(p[0], p[1], z) + nn * -.0012, nn, .0030)
    # Tuyère de laiton et son collet de cuir.
    o, R = vec(.150, 0, .0300), np.array([[0, 1., 0], [0, 0, 1], [1, 0, 0]])
    bloc(t, (.150, 0, .0300), (.034, .050, .0400), "ChenePatine", arrondi=.006, eclat=.003, relief=.0010, maille=.014, use=.5, fil=0)
    galbe(t, profil([(.0200, .008), (.0215, .012), (.0215, .020), (.0180, .024)], [(.0180, .024), (.0140, .034), (.0105, .070), (.0075, .108)], [(.0095, .1100), (.0102, .1140), (.0092, .1180), (.0062, .1185)], [(.0062, .1185), (.0052, .1100), (.0050, .090)], n=5), o, "Laiton", 26, R, use=lambda a, s, z: .3 + .3 * (z > .10), sale=lambda a, s, z: np.clip((z - .07) / .05, 0, .8))
    boule(t, o + (.088, 0, 0), .0052, "Suie", 10, 5, use=0.)
    K = incline(SOL, (0, 1, 0), np.arctan(.030 / .422))
    zt = lambda x: pente(x) + .0125
    # Sur l'ais : une feuille sculptée, étoile au talon, une brûlure d'étincelle.
    F = np.array([K[1] * -1, K[0], K[2]])
    feuille_relief(t, (-.082, 0, zt(-.082) - .0005), F, .168, .078, .0072, "ChenePatine", n=26, m=8, use=.7, tige=.14, nervures=8)
    etoile(t, (-.120, 0, zt(-.120) - .0003), F, .0155, .0110, .0038, .0030, "Laiton")
    galbe(t, [(.0062, -.0006), (.0048, .0004), (0, .0002)], (.030, -.058, zt(.030)), "Suie", 12, K, dr=lambda a, s, z: .0012 * np.sin(a * 3), use=0.)
    # Lanière pour le pendre.
    L = courbe([(-.246, .004, zt(-.246) + .0002), (-.262, .012, zt(-.246) - .001), (-.285, .020, .060), (-.300, .010, .020), (-.302, -.012, .0015), (-.290, -.032, .0014), (-.272, -.030, .0015)], 6)
    ruban(t, L, .0075, "Cuir", e=.0018, n=4, use=.5)
    vis(t, (-.246, .004, zt(-.246) + .0010), (0, 0, 1), .0045)
    return t


def Tisonniers():
    """Serviteur de cheminée : pied lourd, colonne torse, quatre crochets, tisonnier, pelle et balayette."""
    t = Toile("Tisonniers", 734)
    galbe(t, profil([(0, 0), (.108, 0), (.112, .003), (.112, .009)], [(.112, .009), (.104, .016), (.082, .020)], [(.080, .0225), (.050, .027), (.026, .038), (.015, .060)], [(.0185, .062), (.0210, .068), (.0185, .074), (.0100, .076)], n=4), (0, 0, 0), "Fer", 44, use=lambda a, s, z: .2 + .5 * (np.abs(z - .008) < .004), sale=lambda a, s, z: .4 * (z < .002) + .3 * (np.abs(z - .021) < .002), dr=lambda a, s, z: .0008 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 2, np.sin(a) * 2, z * 30), -1), 2, 3, 2))
    Z = np.linspace(.070, .655, 60)
    membre(t, np.stack([0 * Z, 0 * Z, Z], 1), .0082, .0082, "Fer", 14, (0, 1, 0), carre=5, vrille=lambda s: TAU * 2.2 * np.clip((s - .12) / .62, 0, 1), use=lambda a, s: .15 + .7 * (np.abs(np.sin(2 * a)) > .82))
    for z in (.148, .512, .606):
        galbe(t, [(.0075, z - .009), (.0135, z - .007), (.0152, z), (.0135, z + .007), (.0075, z + .009)], (0, 0, 0), "Fer", 18, use=.6)
    galbe(t, profil([(.0080, .650), (.0140, .654), (.0150, .660), (.0100, .666)], [(.0100, .666), (.0220, .676), (.0270, .692), (.0210, .709), (.0085, .718)], [(.0085, .718), (.0095, .723), (.0050, .729), (0, .730)], n=4), (0, 0, 0), "Laiton", 24, use=.55, dr=lambda a, s, z: .0012 * np.cos(a * 10) * np.clip(1 - np.abs(z - .692) / .016, 0, 1))
    # Bras du haut et anneau de garde en bas.
    for k in range(4):
        a = k * pi / 2 + pi / 4
        u = vec(cos(a), sin(a), 0)
        L = courbe([u * .010 + (0, 0, .606), u * .034 + (0, 0, .618), u * .060 + (0, 0, .600), u * .076 + (0, 0, .586), u * .086 + (0, 0, .592), u * .086 + (0, 0, .606)], 6)
        q = np.linspace(0, 1, len(L))
        membre(t, L, .0052 - .0020 * q, .0046 - .0016 * q, "Fer", 10, np.cross(u, (0, 0, 1)), carre=3, use=.6)
        boule(t, L[-1], .0042, "Fer", 9, 5, use=.7)
        tube(t, [u * .010 + (0, 0, .148), u * .040 + (0, 0, .152), u * .0655 + (0, 0, .150)], .0036, "Fer", 8, use=.5)
        anneau(t, u * .0765 + (0, 0, .150), .0112, .0026, "Fer", axe=(0, 0, 1), n=18, cotes=7, use=.6)

    def manche(a, bas):
        """Tige pendue à un crochet : œil, poignée de laiton torsadé, fer jusqu'à `bas`."""
        u = vec(cos(a), sin(a), 0) * .0765
        anneau(t, u + (0, 0, .5860 + .0035), .0078, .0024, "Fer", axe=np.cross(u, (0, 0, 1)), n=18, cotes=8, use=.7)
        galbe(t, profil([(.0030, .5830), (.0062, .5810), (.0066, .5770), (.0050, .5730)], [(.0050, .5730), (.0078, .556), (.0086, .530), (.0066, .496)], [(.0066, .496), (.0080, .4930), (.0080, .4870), (.0045, .4840)], n=4)[::-1], u, "Laiton", 18, use=.5, dr=lambda b, s, z: .0009 * np.cos(b * 5 + z * 420) * np.clip(1 - np.abs(z - .532) / .038, 0, 1) ** .5)
        L = np.stack([np.full(12, u[0]), np.full(12, u[1]), np.linspace(.488, bas, 12)], 1)
        membre(t, L, .0042, .0042, "Fer", 9, (0, 1, 0), carre=3, use=.5)
        return u
    # Tisonnier : pointe et ergot.
    u = manche(-pi * .25, .090)
    d = unit(u)
    membre(t, courbe([u + (0, 0, .096), u + (0, 0, .066), u + d * .002 + (0, 0, .046), u + d * .003 + (0, 0, .030)], 5), np.linspace(.0044, .0010, 16), np.linspace(.0044, .0010, 16), "Fer", 9, d, carre=3, use=.7, sale=.3)
    membre(t, courbe([u + (0, 0, .092), u + d * .016 + (0, 0, .088), u + d * .027 + (0, 0, .072), u + d * .025 + (0, 0, .058)], 5), np.linspace(.0042, .0010, 16), np.linspace(.0042, .0010, 16), "Fer", 9, np.cross(d, (0, 0, 1)), carre=3, use=.7, sale=.3)
    # Pelle : tôle relevée sur trois côtés, rivetée, noircie.
    u = manche(pi * .25, .158)
    d = unit(u)
    l = np.cross((0, 0, 1), d)
    a, b = np.meshgrid(np.linspace(-1, 1, 19), np.linspace(0, 1, 16))
    releve = .017 * np.clip((np.abs(a) - .70) / .30, 0, 1) ** 1.5 * (1 - .55 * b) + .020 * np.clip((.20 - b) / .20, 0, 1) ** 1.6
    G = u + d * .004 + (a * (.034 + .007 * b - .012 * np.clip(.10 - b, 0, 1) * 5))[..., None] * l + (releve - .0035)[..., None] * d + (.176 - .128 * b + .006 * a ** 2 * b)[..., None] * vec(0, 0, 1)
    sandwich(t, *epais(G, .0022), "Fer", use=.25 + .6 * (b > .93) + .3 * (np.abs(a) > .97), sale=np.clip(.25 + .6 * b * (1 - a ** 2), 0, 1) * (b < .93))
    for z in (.160, .146):
        vis(t, u + d * .0026 + (0, 0, z), d, .0042, "Fer")
        tube(t, [u + (0, 0, z), u + d * .004 + (0, 0, z)], .0026, "Fer", 7)
    membre(t, [u + (0, 0, .162), u + (0, 0, .150), u + (0, 0, .138)], [.0044, .0070, .0050], [.0042, .0026, .0018], "Fer", 10, d, carre=3, use=.5)
    # Balayette : bois tourné, crin lié à la corde.
    u = manche(pi * 1.25, .182)
    galbe(t, profil([(.0045, .196), (.0105, .192), (.0150, .182), (.0165, .170), (.0150, .158)], [(.0150, .158), (.0125, .156)], n=4)[::-1], u, "ChenePatine", 20, use=.55)
    B = np.arange(0, 3.02, .0834) * TAU
    corde(t, u + np.stack([.0158 * np.cos(B), .0158 * np.sin(B), .1625 - .0024 * B / TAU], 1), .0013, "Corde", 2, 36, 3)
    for k in range(110):
        a, r = k * 2.39996, .0138 * ((k + .5) / 110) ** .5
        p = u + (r * cos(a), r * sin(a), .160)
        e = vec(cos(a), sin(a), 0) * r * 1.35 + vec(t.h(-.0035, .0035), t.h(-.0035, .0035), 0)
        long = t.h(.092, .106)
        tube(t, [p, p + e * .45 + (0, 0, -long * .5), p + e * 1.15 + (0, 0, -long)], [.0011, .0011, .0007], "Osier", 3, use=.2, bouts=(False, True))
    galbe(t, [(.0125, .1585), (.0185, .125), (.0240, .088), (0, .088)][::-1], u, "Osier", 16, dr=lambda a, s, z: .0009 * np.sin(a * 16) * (z > .09), use=.1, sale=.45)
    t.volume((0, 0, .012), (.20, .20, .024))
    return t.volume((0, 0, .36), (.17, .17, .70))


# -- dehors ------------------------------------------------------------------------------------------
def EnseignePotence():
    """Potence de fer forgé : platine feuillue, bras carré, grande volute, tirant tors. Le panneau pend à l'ancre « panneau »."""
    t = Toile("EnseignePotence", 741)
    forge = lambda g, e=.0007: lambda a, s: e * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), s * 30 + g), -1), 2, 5, 2)
    # Platine : longue feuille double, quatre clous.
    v = np.linspace(-1, 1, 49)
    demi = .016 + .020 * np.exp(-(v / .16) ** 2) + .016 * np.exp(-((np.abs(v) - .78) / .13) ** 2)
    demi = demi * np.clip((1 - np.abs(v)) / .10, 0, 1) ** .6
    C = np.concatenate([np.stack([demi, v * .315], 1), np.stack([-demi, v * .315], 1)[::-1][1:-1]])
    plaque(t, C, .0075, "Fer", (0, -.0002, .070), MUR, .0016, use=.5)
    for z in (-.265, -.095, .095, .265):
        clou(t, (0, -.0074, .070 + z * 1.0), (0, -1, 0), .0105)
    for s in (-1, 1):
        feuille_relief(t, (0, -.0072, .070 + s * .182), MUR * vec(1, s, 1)[:, None] if s > 0 else incline(MUR, (0, 1, 0), pi), .115, .044, .0050, "Fer", n=18, m=5, use=.8, tige=.30)
    # Bras : carré, chanfreiné, relevé au bout en volute et feuille.
    L = np.concatenate([np.stack([np.zeros(18), np.linspace(-.004, -.815, 18), np.full(18, .046)], 1), spirale((0, -.832, .0865), ((0, -1, 0), (0, 0, 1)), .0420, .0060, -1.45, 6.9, 40)])
    q = np.linspace(0, 1, len(L))
    membre(t, L, np.interp(q, [0, .55, 1], [.0125, .0115, .0050]), np.interp(q, [0, .55, 1], [.0125, .0105, .0045]), "Fer", 14, (0, 0, 1), carre=4.5, dr=forge(1), use=.45)
    boule(t, L[-1], .0088, "Laiton", 14, 8, use=.6)
    # Grande volute sous le bras, petite contre-volute, colliers.
    g = np.concatenate([spirale((0, -.078, -.145), ((0, -1, 0), (0, 0, 1)), .0060, .0480, -5.6, .55, 36), courbe([(0, -.140, -.085), (0, -.225, -.035), (0, -.330, -.022), (0, -.430, -.010), (0, -.500, .016)], 7), ])
    g = np.concatenate([g, spirale((0, -.505, -.018), ((0, -1, 0), (0, 0, 1)), .0345, .0050, 1.45, -5.6, 34)[1:]])
    d = np.r_[True, np.linalg.norm(np.diff(g, axis=0), axis=1) > 1e-4]
    g = g[d]
    q = np.linspace(0, 1, len(g))
    membre(t, g, .0095, np.interp(q, [0, .3, .5, .7, 1], [.0032, .0062, .0070, .0062, .0032]), "Fer", 12, (0, 0, 1), carre=3.6, dr=forge(4, .0005), use=.5)
    for p, r in ((g[0], .0078), (g[-1], .0066)):
        boule(t, p, r, "Fer", 12, 7, use=.7)
    h = courbe([(0, -.006, -.205), (0, -.030, -.198), (0, -.044, -.176), (0, -.040, -.150)], 6)
    membre(t, h, .0090, .0052, "Fer", 10, (0, 0, 1), carre=3.4, use=.5)
    bride = lambda p, l, e: [bloc(t, vec(p), (.030, l, e), "Fer", arrondi=.0030, eclat=.0020, relief=.0008, maille=.011, use=.75)]
    bride((0, -.488, .028), .022, .050), bride((0, -.010, .046), .020, .040)
    # Une feuille forgée part de la volute, une étoile se tient dans le coin.
    feuille_relief(t, (0, -.178, -.064), np.array([vec(1, 0, 0), unit((0, -.72, -.69)), np.cross((1, 0, 0), unit((0, -.72, -.69)))]), .125, .046, .0052, "Fer", double=True, n=18, m=5, courbure=.16, use=.8, tige=.16)
    etoile(t, (0, -.118, -.022), np.array([vec(0, -1, 0), vec(0, 0, 1), vec(-1, 0, 0)]), .0360, .0250, .0088, .0065, "Laiton", double=True, pied=0., use=.6)
    tube(t, [(0, -.118, .034), (0, -.118, .010)], .0034, "Fer", 8), tube(t, [(0, -.118, -.054), (0, -.135, -.086)], .0034, "Fer", 8)
    # Tirant du haut, tors au milieu.
    a, b = vec(0, -.010, .330), vec(0, -.640, .060)
    L = a + (b - a) * np.linspace(0, 1, 56)[:, None]
    membre(t, L, .0066, .0066, "Fer", 12, (1, 0, 0), carre=5, vrille=lambda s: TAU * 3 * np.clip((s - .30) / .40, 0, 1), use=lambda a, s: .2 + .6 * (np.abs(np.sin(2 * a)) > .82))
    for s in (.28, .72):
        boule(t, a + (b - a) * s, .0112, "Fer", 14, 7, use=.6)
    bride((0, -.640, .052), .026, .034), bride((0, -.010, .326), .018, .034)
    # Deux pitons sous le bras : l'axe des anneaux est à z = 0.
    for s in (-1, 1):
        y = -.415 + s * .220
        tube(t, [(0, y, .040), (0, y, .012)], .0052, "Fer", 9, use=.5)
        galbe(t, [(.0052, .0355), (.0115, .0345), (.0115, .0290), (.0070, .0265), (.0052, .0260)][::-1], (0, y, 0), "Fer", 12, use=.5)
        anneau(t, (0, y, .0050), .0105, .0040, "Fer", axe=(1, 0, 0), n=20, cotes=9, use=.8)
    t.ancre("panneau", (0, -.415, 0), pi / 2)
    return t


def EnseignePanneau():
    """Panneau de bois pendu par deux anneaux : champ creusé, étoile de compas au-dessus d'une feuille de sauge, des deux côtés."""
    t = Toile("EnseignePanneau", 742)
    e = .030
    yo = -.325                                                                                 # milieu de la planche, sous l'axe
    k = 84
    a = np.arange(k) * TAU / k
    # Contour : rectangle adouci, épaules creusées, bas en accolade.
    c, s = np.cos(a), np.sin(a)
    p = 5.2
    r = 1 / (np.abs(c / .335) ** p + np.abs(s / .252) ** p) ** (1 / p)
    X, Y = r * c, r * s
    Y = Y + np.where(s < 0, -.018 * np.exp(-(X / .085) ** 2) + .012 * np.exp(-((np.abs(X) - .19) / .07) ** 2), .014 * np.exp(-(X / .16) ** 2)) * np.clip(np.abs(s) * 1.6, 0, 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dd = np.hypot(X - sx * .318, Y - sy * .232)
            creux = np.clip(.050 - dd, 0, 1)
            X, Y = X - sx * creux * .62, Y - sy * creux * .62
    B = np.stack([X, Y], 1)
    oval = np.stack([c * .262, s * .196], 1)

    def rang(C, w, u, sa=0.):
        rings.append(np.c_[C, np.broadcast_to(w, k)]), use.append(np.broadcast_to(u, k)), sale.append(np.broadcast_to(sa, k))
    ondule = lambda C, g, f=26., h=.0010: h * nuage(np.c_[C * vec(.35, 1.), np.full(len(C), g * 1.)], f, 5, 3)
    for cote in (1, -1):
        rings, use, sale = [], [], []
        rang(B, 0, .55, .1), rang(B, e / 2 - .006, .8, .05), rang(rentre(B, .0035), e / 2 - .0012, 1., 0), rang(rentre(B, .0085), e / 2 + ondule(B, 1), .6, 0)
        rang(rentre(B, .0135), e / 2 - .0030, .3, .55), rang(rentre(B, .0190), e / 2 + ondule(B, 2), .55, 0.)
        for f in (.35, .70):
            C = rentre(B, .0190) * (1 - f) + oval * 1.045 * f
            rang(C, e / 2 + ondule(C, 2), .28, .04)
        rang(oval * 1.045, e / 2 + ondule(oval, 2), .7, 0), rang(oval * 1.018, e / 2 - .0008, 1., 0), rang(oval * .992, e / 2 - .0060, .25, .75), rang(oval * .965, e / 2 - .0070, .1, .65)
        for f in np.linspace(.90, .06, 13):                                                    # fond repris à la gouge
            C = oval * f
            rang(C, e / 2 - .0068 + .0016 * nuage(np.c_[C * vec(38, 60), np.full(k, 3. + cote)], 1, 8, 2), .22 + .5 * np.clip(nuage(np.c_[C * vec(38, 60), np.full(k, 3. + cote)], 1, 8, 2), 0, 1), .22)
        rang(oval * 0, e / 2 - .0068, .2, .22)
        Q = np.array(rings)
        if cote < 0:
            Q = Q * vec(-1, 1, -1)
        n = len(Q)
        i, j = np.meshgrid(np.arange(n - 1), np.arange(k), indexing="ij")
        i, j = i.ravel(), j.ravel()
        F = np.stack([i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j], 1)
        P = Q.reshape(-1, 3)
        uv = np.stack([P[:, 1] + P[:, 2] * .7 + 1.3 * (cote > 0), P[:, 0] + .4], 1)
        t.pose(place(P + (0, yo, 0), R=MUR), F, uv[F], "Chene", np.clip(np.concatenate(use), 0, 1), np.clip(np.concatenate(sale), 0, 1), .45)
        K = MUR if cote > 0 else MUR * vec(-1, 1, -1)[:, None]
        av = lambda x, y, w: place((x, y + yo, w), R=K)
        feuille_relief(t, av(.040, -.142, e / 2 - .0070), incline(K, K[2], .36), .198, .096, .0115, "Volet", n=30, m=9, nervures=7, use=.55, sale=.45, tige=.30)
        etoile(t, av(0, .124, e / 2 - .0070), K, .0540, .0375, .0130, .0105, "Laiton", use=.55, pied=.003)
        anneau(t, av(0, .124, e / 2 - .0062), .0585, .0022, "Laiton", axe=K[2], n=44, cotes=7, use=.6)
        for x, y in ((-.125, .080), (.140, -.030), (-.165, -.010), (.120, .085)):                # clous d'étoiles semés
            vis(t, av(x, y, e / 2 - .0070), K[2], .0042)
    # Ferrures : deux bandes qui enserrent le bois, équerres, clous, puis les anneaux.
    for s_ in (-1, 1):
        x = s_ * .220
        i = int(np.argmin(np.hypot(B[:, 0] - x, (B[:, 1] - .25))))
        h = B[i, 1] + yo
        for w in (e / 2 + .0006, -e / 2 - .0030):
            C = np.concatenate([[(-.0125, h + .004), (-.0125, h - .078), (-.020, h - .092), (0, h - .122), (.020, h - .092), (.0125, h - .078), (.0125, h + .004)]])
            plaque(t, C, .0028, "Fer", place((x, 0, w - .0004), R=MUR), MUR, .0008, use=.6)
            cs = 1 if w > 0 else -1
            for z in (h - .030, h - .066, h - .096):
                vis(t, place((x, z, cs * (e / 2 + .0030)), R=MUR), MUR[2] * cs, .0048, "Fer")
        bloc(t, place((x, h + .0035, 0), R=MUR), (.026, e + .0076, .0060), "Fer", arrondi=.0018, eclat=.001, relief=.0005, maille=.012, use=.7)
        tube(t, [(x, 0, h + .003), (x, 0, h + .016)], .0058, "Fer", 9, use=.5)
        # piton du panneau (dans le plan X-Z) et grand anneau qui passe dans celui de la potence
        zo = h + .0235
        anneau(t, (x, 0, zo), .0105, .0038, "Fer", axe=(1, 0, 0), n=20, cotes=9, use=.8)
        haut, bas = -.0015, zo + .0045
        ro = (haut - bas) / 2
        anneau(t, (x, 0, (haut + bas) / 2), ro, .0042, "Fer", axe=(0, 1, 0), n=28, cotes=10, use=.85)
    # Bas fendu, tenu par une agrafe : la maison ne jette rien.
    q = [place((.150 + .004 * sin(j * 2), -.236 + .018 * j + yo, e / 2 + .0006), R=MUR) for j in range(4)]
    tube(t, q, [.0016, .0014, .0010, .0003], "Suie", 5, use=0.)
    tube(t, [place((.150 + dx, -.204 + yo, w), R=MUR) for dx, w in ((-.019, e / 2 - .002), (-.0185, e / 2 + .002), (0, e / 2 + .0024), (.0185, e / 2 + .002), (.019, e / 2 - .002))], 1., "Fer", plat=(.007, .0026), haut=(0, -1, 0), use=.7)
    return t


def Heurtoir():
    """Heurtoir en feuille de sauge : rosace, charnière, feuille battante et son enclume polie par les mains."""
    t = Toile("Heurtoir", 743)
    b = np.arange(64) * TAU / 64
    C = np.stack([np.cos(b) * (.034 + .0032 * np.cos(8 * b)), np.sin(b) * (.034 + .0032 * np.cos(8 * b))], 1)
    plaque(t, C, .0045, "Laiton", (0, -.0002, 0), MUR, .0010, use=.4)
    galbe(t, profil([(.0290, .0040), (.0280, .0070), (.0250, .0080)], [(.0250, .0080), (.0215, .0062), (.0180, .0068)], [(.0180, .0068), (.0165, .0120), (.0120, .0165), (0, .0180)], n=4), (0, 0, 0), "Laiton", 40, MUR, use=.45, sale=lambda a, s, z: .55 * (np.abs(z - .0064) < .0006))
    for k in range(4):
        a = k * pi / 2 + pi / 4
        vis(t, place((.0305 * cos(a), .0305 * sin(a), .0043), R=MUR), (0, -1, 0), .0030)
    # Charnière : deux joues, axe.
    for s in (-1, 1):
        plaque(t, [(.010, -.0095), (.026, -.0075), (.0305, 0), (.026, .0075), (.010, .0095)], .0042, "Laiton", (s * .0125 + .0021, 0, 0), FLANC, .0009, use=.6)
    tube(t, [(-.0185, -.0235, 0), (.0185, -.0235, 0)], .0036, "Laiton", 12, use=.7)
    for s in (-1, 1):
        boule(t, (s * .0190, -.0235, 0), .0050, "Laiton", 12, 6, use=.7)
    galbe(t, [(.0036, -.0088), (.0082, -.0084), (.0086, 0), (.0082, .0084), (.0036, .0088)], (0, -.0235, 0), "Laiton", 20, np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]]), use=.7)
    # La feuille pend, pointe en bas, un peu décollée de la porte.
    bas = unit(vec(0, .035, -1))
    R = np.array([vec(-1, 0, 0), bas, np.cross(vec(-1, 0, 0), bas)])
    R = R if R[2][1] < 0 else R * vec(-1, 1, -1)[:, None]
    feuille_relief(t, (0, -.0250, -.018), R, .150, .068, .0095, "Laiton", double=True, n=42, m=11, nervures=7, courbure=.030, use=.75, sale=.55, tige=.16)
    # Masselotte derrière le bout, enclume sur la porte.
    z = -.140
    galbe(t, profil([(0, -.001), (.0085, .000), (.0098, .004), (.0080, .0085), (.0060, .0110)], n=3), (0, -.0105, z), "Laiton", 18, MUR, use=.8)
    galbe(t, profil([(.0165, -.0002), (.0165, .0028)], [(.0165, .0028), (.0140, .0045), (.0110, .0050)], [(.0110, .0050), (.0105, .0088), (.0085, .0100), (0, .0104)], n=3), (0, 0, z), "Laiton", 28, MUR, use=lambda a, s, z: .35 + .6 * (z > .0095), sale=lambda a, s, z: .5 * (np.abs(z - .0050) < .0006))
    for a in (pi / 2, pi * 7 / 6, pi * 11 / 6):
        vis(t, place((.0138 * cos(a), .0138 * sin(a) + z, .0030), R=MUR), (0, -1, 0), .0018)
    return t


def GirouetteAxe():
    """Mât de faîtage : chapeau de plomb, quatre volutes, bras des vents sans lettres (étoile au nord, soleil, feuille, lune)."""
    t = Toile("GirouetteAxe", 744)
    galbe(t, profil([(.098, -.012), (.100, .000), (.092, .010)], [(.092, .010), (.060, .022), (.036, .050), (.024, .088)], [(.027, .090), (.0285, .096), (.0265, .102), (.0165, .104)], n=5), (0, 0, 0), "Plomb", 40, use=.35, dr=lambda a, s, z: .0022 * nuage(np.stack(np.broadcast_arrays(np.cos(a) * 2, np.sin(a) * 2, z * 18), -1), 2, 3, 3) * (z < .085), sale=lambda a, s, z: .3 + .3 * np.sin(a * 7 + z * 20) * (z < .08))
    for k in range(8):
        a = k * pi / 4 + .2
        vis(t, (.088 * cos(a), .088 * sin(a), .0115), (cos(a) * .35, sin(a) * .35, 1), .0058, "Plomb")
    Z = np.linspace(.080, .612, 30)
    q = np.linspace(0, 1, 30)
    membre(t, np.stack([0 * Z, 0 * Z, Z], 1), .0130 - .0050 * q, .0130 - .0050 * q, "Fer", 14, (0, 1, 0), use=.35, dr=lambda a, s: .0005 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), s * 24), -1), 2, 5, 2))
    for k in range(4):
        a = k * pi / 2 + pi / 4
        u = vec(cos(a), sin(a), 0)
        L = np.concatenate([courbe([u * .010 + (0, 0, .262), u * .016 + (0, 0, .225), u * .030 + (0, 0, .185), u * .046 + (0, 0, .150)], 6)[:-1], spirale(u * .0395 + vec(0, 0, .1215), (u, (0, 0, 1)), .0290, .0045, 1.25, -5.2, 30)])
        s = np.linspace(0, 1, len(L))
        membre(t, L, .0060 - .0022 * s, .0046 - .0018 * s, "Fer", 10, np.cross(u, (0, 0, 1)), carre=3.2, use=.5)
    for z, r in ((.272, .0210), (.396, .0235), (.520, .0165)):
        galbe(t, profil([(.0095, z - .016), (r * .72, z - .013)], [(r * .72, z - .013), (r, z - .004), (r, z + .004), (r * .72, z + .013)], [(r * .72, z + .013), (.0090, z + .016)], n=3), (0, 0, 0), "Fer", 24, use=.5)
    # Bras des vents.
    zb = .396
    for k in range(4):
        a = pi / 2 - k * pi / 2                                                               # nord (+Y), est, sud, ouest
        u = vec(cos(a), sin(a), 0)
        n = np.cross(u, (0, 0, 1))
        L = np.stack([u * d + vec(0, 0, zb) for d in np.linspace(.012, .208, 12)])
        membre(t, L, np.linspace(.0062, .0040, 12), np.linspace(.0062, .0040, 12), "Fer", 10, (0, 0, 1), carre=4, use=.5)
        boule(t, u * .135 + (0, 0, zb), .0088, "Laiton", 14, 7, use=.5)
        R = np.array([u, vec(0, 0, 1), np.cross(u, (0, 0, 1))])
        o = u * .238 + vec(0, 0, zb)
        if k == 0:
            etoile(t, o, R, .0400, .0270, .0095, .0060, "Laiton", double=True, pied=0., use=.6)
        elif k == 1:                                                                           # est : soleil levant
            b = np.linspace(0, pi, 15)
            C = np.concatenate([np.stack([np.cos(b) * (.036 - .010 * (np.arange(15) % 2)), np.sin(b) * (.036 - .010 * (np.arange(15) % 2))], 1), [(-.034, -.006), (.034, -.006)]])
            plaque(t, C, .0050, "Laiton", o - R[2] * .0025, R, .0010, use=.6)
            boule(t, o + (0, 0, .002), .0125, "Laiton", 16, 7, use=.6)
        elif k == 2:                                                                           # sud : feuille de sauge
            feuille_relief(t, o - u * .034, np.array([vec(0, 0, 1), u, np.cross((0, 0, 1), u)]), .080, .034, .0042, "Laiton", double=True, n=18, m=5, use=.7, tige=.12)
        else:                                                                                  # ouest : croissant
            b, q = np.linspace(.62, TAU - .62, 25), np.linspace(TAU - 1.05, 1.05, 21)
            C = np.concatenate([np.stack([np.cos(b) * .034, np.sin(b) * .034], 1), np.stack([.012 + np.cos(q) * .0246, np.sin(q) * .0246], 1)])
            plaque(t, C, .0050, "Laiton", o - R[2] * .0025, R, .0006, use=.6)
    galbe(t, profil([(.0078, .604), (.0120, .607), (.0125, .613), (.0085, .617)], [(.0045, .6175), (.0040, .640), (0, .650)], n=3), (0, 0, 0), "Laiton", 16, use=.6)
    t.ancre("girouette", (0, 0, .620))
    return t


def Girouette():
    """La flèche et la voile : pointe en feuille, voile de cuivre gonflée par le vent, rivets, vert-de-gris. Tourne sur son axe."""
    t = Toile("Girouette", 745)
    galbe(t, profil([(.0050, -.002), (.0115, .000), (.0125, .006), (.0095, .012)], [(.0095, .012), (.0088, .050), (.0080, .230)], [(.0080, .230), (.0115, .234), (.0120, .240), (.0070, .245)], [(.0070, .245), (.0130, .253), (.0140, .261), (.0090, .270), (.0030, .275), (0, .280)], n=4), (0, 0, 0), "Laiton", 20, use=.45, sale=lambda a, s, z: .3 * (np.abs(z - .013) < .004) + .3 * (np.abs(z - .232) < .003))
    za = .052
    L = np.stack([np.linspace(-.330, .262, 22), np.zeros(22), za + .0015 * np.sin(np.linspace(0, 6, 22))], 1)
    membre(t, L, .0062, .0062, "Fer", 12, (0, 0, 1), use=.45, dr=lambda a, s: .0005 * nuage(np.stack(np.broadcast_arrays(np.cos(a), np.sin(a), s * 24), -1), 2, 5, 2))
    galbe(t, [(.0060, -.015), (.0115, -.012), (.0130, 0), (.0115, .012), (.0060, .015)], (.016, 0, za), "Fer", 18, np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]]), use=.6), boule(t, (0, 0, za), .0150, "Laiton", 18, 9, use=.5)
    # Pointe : une feuille de sauge double face, nervure au vent.
    feuille_relief(t, (.246, 0, za), np.array([vec(0, 0, -1), vec(1, 0, 0), np.cross((0, 0, -1), (1, 0, 0))]), .110, .058, .0056, "Laiton", double=True, n=24, m=7, nervures=7, use=.75, tige=.14)
    for s in (-1, 1):                                                                           # barbelures forgées
        q = courbe([(.240, 0, za), (.222, 0, za + s * .016), (.196, 0, za + s * .027), (.178, 0, za + s * .024)], 5)
        membre(t, q, np.linspace(.0044, .0014, 16), np.linspace(.0044, .0014, 16), "Fer", 9, (0, 1, 0), use=.6)
    # Contrepoids et empennage.
    for dz, l in ((.0, .052), (.022, .040), (-.022, .040)):
        membre(t, courbe([(-.268, 0, za), (-.300, 0, za + dz * .7), (-.320 - l * .35, 0, za + dz * 1.25)], 5), np.linspace(.0050, .0016, 11), np.linspace(.0030, .0012, 11), "Fer", 9, (0, 1, 0), use=.5)
    # Voile latine : vergue oblique, trois laizes cousues, ralingue, ventre gonflé.
    A, B, D = vec(-.012, 0, .236), vec(-.262, 0, .072), vec(-.020, 0, .072)
    u, v = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 21))
    haut = B + (A - B) * u[..., None]
    pied = B + (D - B) * u[..., None]
    G = pied + (haut - pied) * (v ** 1.)[..., None]
    G[..., 2] += .0015 * np.sin(u * 20)
    ventre = .046 * np.sin(pi * np.clip(u, 0, 1) ** .8) * np.sin(pi * v ** .85) * (.4 + .6 * u) + .0030 * nuage(np.stack([u * 4, v * 4, u * 0], -1), 1, 5, 3)
    G[..., 1] = ventre
    couture = np.minimum(np.abs(u - .38), np.abs(u - .70)) < .025
    G[..., 1] += .0016 * couture
    G[:, 0] += np.linspace(0, 1, 21)[:, None] * vec(0, 0, .0045)                                # le coin n'est jamais un point
    sandwich(t, *epais(G, .0020), "Cuivre", use=np.clip(.25 + .5 * couture + .5 * (v > .96) + .4 * np.clip(nuage(G, 20, 4, 3), 0, 1), 0, 1), sale=np.clip(.25 * (1 - v) + .35 * nuage(G, 16, 8, 3), 0, 1))
    verg = np.stack([B + (A - B) * s + vec(0, .0008, .0035 + .008 * sin(pi * s)) for s in np.linspace(-.04, 1.03, 18)])
    for i in range(1, 17):
        verg[i, 1] += G[-1, int(np.clip((i / 17 * 1.07 - .04), 0, 1) * 24), 1] * .3
    membre(t, verg, .0046 - .0016 * np.abs(np.linspace(-1, 1, 18)), .0046 - .0016 * np.abs(np.linspace(-1, 1, 18)), "Fer", 9, (0, 1, 0), use=.5)
    for i in range(1, 24, 3):                                                                   # transfilage sur la vergue
        s = i / 24
        p = G[-1, i]
        anneau(t, p + (0, 0, .0030), .0078, .0011, "Laiton", axe=unit(A - B), n=14, cotes=5, use=.5)
    for uu in (.38, .70):
        for j in range(2, 20, 3):
            i = int(round(uu * 24))
            vis(t, G[j, i] + vec(0, -.0012, 0), (0, -1, 0), .0021), vis(t, G[j, i] + vec(0, .0012, 0), (0, 1, 0), .0021)
    for s in (.10, .45, .80):                                                                   # bosses qui tiennent le pied à la flèche
        x = B[0] + (D[0] - B[0]) * s
        tube(t, courbe([(x, .004 + .0006, .0745), (x + .002, .0080, .063), (x, 0, za - .0066), (x - .002, -.0080, .063), (x, -.002, .0745)], 4), .0013, "Laiton", 6, use=.5)
    tube(t, [(-.0095, 0, .090), (-.020, .001, .090)], .0016, "Laiton", 6), tube(t, [(-.0080, 0, .190), (-.0165, .004, .190)], .0016, "Laiton", 6)
    return t


# -- vues et catalogue --------------------------------------------------------------------------------
def _dressee(nom, graine, fond, decor):
    """Assiette dressée contre le fond d'un vaisselier : elle pose sur son bord, penchée de 13 degrés."""
    u = Toile(nom, graine)
    galbe(u, [(0, .0045), (.058, .0045), (.062, .0), (.067, .0), (.069, .004), (.098, .0155), (.1125, .0190), (.1140, .0212), (.1120, .0228), (.096, .0195), (.068, .0092), (.058, .0078), (0, .0076)], (0, 0, 0), fond, 48, use=.25, sale=.12)
    for r, z, e in ((.1115, .0228, .0015), (.090, .0184, .0009), (.060, .0083, .0009)):
        a = np.linspace(0, TAU, 65)[:-1]
        tube(u, np.stack([np.cos(a) * r, np.sin(a) * r, np.full(64, z)], 1), e, decor, 6, ferme=True, use=.3)
    for k in range(8):                                                          # huit feuilles peintes, comme la rose des vents
        a = k * TAU / 8
        d, n = vec(cos(a), sin(a), 0), vec(-sin(a), cos(a), 0)
        l = .046 if k % 2 == 0 else .030
        q = np.array([d * .006, d * l * .5 + n * .0052, d * l, d * l * .5 - n * .0052]) + vec(0, 0, .0084)
        u.pose(q, np.array([(0, 3, 2, 1)]), q[np.array([(0, 3, 2, 1)])][..., :2], decor, .2, .1, None, False)
    t = Toile(nom, graine)
    p = radians(77)
    R = np.array([[1, 0, 0], [0, cos(p), -sin(p)], [0, sin(p), cos(p)]])
    return t.coud(u, R, (0, -.010, .1125 * sin(p)))


def Assiette():
    return _dressee("Assiette", 751, "Faience", "Gres")


def AssietteB():
    return _dressee("AssietteB", 752, "Gres", "Faience")


PIECES = {f.__name__: f for f in (Assiette, AssietteB,
   
    SocleTrophee, EtagereSouvenirs, Vitrine, Cloche, CarteMurale, TableauDecouvertes, Journal, PoteauDesJours,
    TropheePince, TropheeBrume, TropheePlume, TropheeBoussole, TropheeEclat, TropheeCloche, TropheeMasque,
    Chaudron, Cremaillere, Casseroles, Vaisselle, Theiere, Tasse, Pain, Bocaux, Mortier,
    Chenets, BuchesFoyer, Soufflet, Tisonniers,
    EnseignePotence, EnseignePanneau, Heurtoir, GirouetteAxe, Girouette)}


def tout():
    return {n: f() for n, f in PIECES.items()}
