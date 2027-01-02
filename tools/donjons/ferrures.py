"""Ferrures et cordages : tout ce qui tient quelque chose, et le tient vraiment.

    - un cercle de cuivre épouse la section de l'os qu'il serre, mesurée sur le maillage déjà posé ; il est fendu, boulonné, calé ;
    - une ligature suit cette même section, tour après tour ;
    - un cordage est fait de trois torons, il est lié au bout et finit en fils ;
    - un maillon passe dans le suivant ; un clou entre dans son support.

Aucune de ces pièces ne connaît d'avance la forme de son support : elles la lisent. Rien ne flotte, rien ne traverse.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .formes import Maille, _unite, accorde, alea, balayage, boite, cotes_rond, courbe, normales, pose, tournage
from .matieres import TUILE_M

CORDAGE, TORON = (0.012, 0.488), (0.512, 0.988)            # les deux moitiés de la planche « Chanvre »
EFFILOCHE = 0.0014


# ---- lire la forme du support ---------------------------------------------------------------------------------------------------------------
def repere(axe, vers=None):
    """Deux directions perpendiculaires à `axe` ; la première regarde du côté de `vers`."""
    w = np.asarray(axe, float) / np.linalg.norm(axe)
    h = np.asarray(vers if vers is not None else ((1.0, 0, 0) if abs(w[0]) < 0.9 else (0, 1.0, 0)), float)
    u = h - w * (h @ w)
    u /= np.linalg.norm(u)
    return u, np.cross(w, u), w


def section(m, o, axe=(0, 0, 1), portee=0.6, rayon=0.1, matieres=("Os", "Bois"), vers=None, n=96):
    """Coupe ce qui est déjà posé dans `m` par le plan de normale `axe` passant par `o`.
    Rend le centre, les deux directions du plan, l'axe, et le rayon de la pièce pour tout angle. Sans support, un cercle de rayon `rayon`."""
    from scipy.ndimage import gaussian_filter1d
    o = np.asarray(o, float)
    u, v, w = repere(axe, vers)
    A, B = [], []
    for p, _, _, _, t, mat in m.lots:
        if mat not in matieres:
            continue
        s = (p - o) @ w
        q = s[t]
        k = (q.min(1) < 0) & (q.max(1) >= 0)
        if not k.any():
            continue
        T, S = t[k], q[k]
        bouts = [[], []]
        rang = np.zeros(len(T), int)
        X = np.empty((len(T), 2, 3))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            c = (S[:, a] < 0) != (S[:, b] < 0)
            f = S[c, a] / (S[c, a] - S[c, b])
            X[np.flatnonzero(c), rang[c]] = p[T[c, a]] + (p[T[c, b]] - p[T[c, a]]) * f[:, None]
            rang[c] += 1
        A.append(X[:, 0]); B.append(X[:, 1])
    rond = (o, u, v, w, lambda a: np.full(np.shape(a), float(rayon)))
    if not A:
        return rond
    A, B = np.concatenate(A) - o, np.concatenate(B) - o
    pres = (np.linalg.norm(A, axis=1) < portee) & (np.linalg.norm(B, axis=1) < portee)
    A, B = A[pres], B[pres]
    if len(A) < 3:
        return rond
    lg = np.linalg.norm(B - A, axis=1)
    c = (((A + B) / 2) * lg[:, None]).sum(0) / lg.sum()
    f = np.linspace(0, 1, 9)[None, :, None]
    x = (A[:, None] * (1 - f) + B[:, None] * f - c).reshape(-1, 3)
    a, r = np.arctan2(x @ v, x @ u), np.hypot(x @ u, x @ v)
    i = np.floor((a / (2 * np.pi) % 1) * n).astype(int) % n
    R = np.zeros(n)
    np.maximum.at(R, i, r)
    plein = np.flatnonzero(R > 0)
    if len(plein) < 6:
        return rond
    R = np.interp(np.arange(n), np.concatenate([plein - n, plein, plein + n]), np.tile(R[plein], 3))
    L = gaussian_filter1d(R, 1.6, mode="wrap")
    L = L + gaussian_filter1d(np.maximum(R - L, 0), 1.2, mode="wrap") * 1.6        # jamais sous la vraie surface
    an = (np.arange(n) + 0.5) / n * 2 * np.pi
    return o + c, u, v, w, lambda q: np.interp(np.asarray(q) % (2 * np.pi), np.concatenate([an - 2 * np.pi, an, an + 2 * np.pi]), np.tile(np.maximum(L, R), 3))


def touche(m, o, vers, matieres=None, portee=2.0):
    """Lance un rayon depuis `o` et rend (point, normale) du premier morceau de `m` rencontré, ou rien. Ce qui s'accroche part de là, jamais d'un plan supposé."""
    o, w = np.asarray(o, float), np.asarray(vers, float) / np.linalg.norm(vers)
    mieux = (portee, None, None)
    for p, n, _, _, t, mat in m.lots:
        if matieres is not None and mat not in matieres:
            continue
        a, e1, e2 = p[t[:, 0]], p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
        h = np.cross(w, e2)
        det = (e1 * h).sum(1)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = o - a
        u = (s * h).sum(1) * inv
        q = np.cross(s, e1)
        v = (q @ w) * inv
        d = (e2 * q).sum(1) * inv
        k = np.flatnonzero(ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (d > 1e-6) & (d < mieux[0]))
        if len(k):
            i = k[d[k].argmin()]
            nn = n[t[i, 0]] * (1 - u[i] - v[i]) + n[t[i, 1]] * u[i] + n[t[i, 2]] * v[i]
            mieux = (float(d[i]), o + w * d[i], nn / max(np.linalg.norm(nn), 1e-9))
    return None if mieux[1] is None else (mieux[1], mieux[2])


MARINES = ("Calcaire", "Dalle", "Ardoise", "Strate", "Os", "Ecaille", "Fer", "Bois", "Laque")      # jamais le cuivre : rien ne s'y accroche, on en doublait les coques pour cela


def bernique(m, o, n, e, r, d=0, matiere="Os"):
    """Une bernique collée en `o` sur une surface de normale `n`, large de 2 `e` : un cône bas, des côtes qui débordent au bord, des stries d'âge, un sommet décentré et usé."""
    k, g, h = int(r.integers(13, 20)), r.uniform(0, 6.28, 2), r.uniform(0.62, 0.95)
    prof = ([(1.03, -0.30), (1.0, 0.02), (0.90, 0.115), (0.885, 0.120), (0.72, 0.300), (0.705, 0.306), (0.52, 0.520), (0.31, 0.740), (0.13, 0.900), (0.04, 0.945), (0.0, 0.950)] if d == 0 else [(1.0, -0.30), (0.96, 0.05), (0.50, 0.54), (0.10, 0.92), (0.0, 0.94)])
    un = Maille()
    n_ = (min(3 * k, 48) if e > 0.030 else 2 * k, 9, 5, 4)[d]
    tournage(un, prof, matiere, cotes=n_, section=lambda a: 1 + (0.070 * np.abs(np.cos(0.5 * k * a + g[0])) ** 0.7 - 0.045 if d == 0 else 0) + 0.09 * np.cos(2 * a + g[1]), vif=9, c=(r.uniform(0.22, 0.72), 0, 0, 0), tuile=0.35)
    ray_, fonce = int(r.integers(5, 9)), r.uniform(0.10, 0.34)
    for p, _, _, c, _, _ in un.lots:                        # rayée de brun, sale au pied et entre les côtes, usée au sommet
        a, l = np.arctan2(p[:, 1], p[:, 0]), np.clip(p[:, 2] / 0.95, 0, 1)
        c[:, 0] = np.clip(c[:, 0] + fonce * np.sign(np.cos(ray_ * a + g[0])) * np.abs(np.cos(ray_ * a + g[0])) ** 0.5 * (1 - 0.6 * l), 0, 1)
        c[:, 1] = np.clip(0.95 - 1.5 * l, 0.05, 0.95) + (0.38 * (1 - np.abs(np.cos(0.5 * k * a + g[0]))) * (1 - l) if d == 0 else 0)
        c[:, 2] = 0.85 * np.clip((l - 0.62) / 0.3, 0, 1)
    M, t = np.eye(4), r.uniform(0, 6.28)
    M[:3, :3] = base(_unite((np.asarray(n, float) + r.normal(0, 0.09, 3))[None])[0]) @ np.array([(1, 0, 0.26 * np.cos(t)), (0, 1, 0.26 * np.sin(t)), (0, 0, h)]) * e
    M[:3, 3] = o
    m.joint(un, M)
    return m


def balane(m, o, n, e, r, d=0, matiere="Os"):
    """Une balane, large de 2 `e` : un petit volcan de plaques, ouvert en haut sur du noir. Elles vivent par dizaines, serrées."""
    h, k, g = r.uniform(0.75, 1.25), int(r.integers(5, 7)), r.uniform(0, 6.28)
    a = np.arange(2 * k) / (2 * k) * 2 * np.pi + g
    b = 1 + 0.10 * (-1.0) ** np.arange(2 * k)
    q = np.concatenate([np.column_stack([x * b * np.cos(a), x * b * np.sin(a), np.full(2 * k, z)]) for x, z in ((1.0, -0.12), (0.62, 0.62 * h), (0.40, h), (0.28, 0.45 * h))] + [[(0, 0, 0.40 * h)]])
    i = np.arange(2 * k)
    j = np.roll(i, -1)
    t = np.concatenate([np.concatenate([np.stack([u + i, u + j, u + 2 * k + j], 1), np.stack([u + i, u + 2 * k + j, u + 2 * k + i], 1)]) for u in (0, 2 * k, 4 * k)] + [np.stack([6 * k + i, 6 * k + j, np.full(2 * k, 8 * k)], 1)])
    c = np.zeros((len(q), 4))
    c[:, 0] = r.uniform(0.25, 0.9)
    c[:, 1] = np.repeat((0.85, 0.15, 0.10, 1.0, 1.0), (2 * k, 2 * k, 2 * k, 2 * k, 1))
    M = np.column_stack([*repere(n)]) * e
    m.ajoute(np.asarray(o, float) + q @ M.T, t, q[:, :2] * e * 2 + r.uniform(0, 1, 2), matiere, c=c)
    return m


def base(n, vers=None):
    """Matrice 3 x 3 dont la troisième colonne est `n` : ce qui est modelé debout se pose sur une surface de normale `n`."""
    u, v, w = repere(n, vers)
    return np.column_stack([u, v, w])


# ---- surfaces ---------------------------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Coup:
    """Un coup reçu : où, de quel rayon, dans quelle direction, à quelle profondeur."""
    centre: tuple
    rayon: float
    vers: tuple
    fond: float


def frappe(P, coups):
    """Enfonce les coups. Rend les points, la lèvre relevée (0 à 1) et le creux (0 à 1) de chaque sommet. Aucun n'est rond : la tôle cède d'un côté."""
    P = np.array(P, float)
    lev, cre = np.zeros(len(P)), np.zeros(len(P))
    for i, c in enumerate(coups):
        u, v, w = repere(c.vers)
        q = P - np.asarray(c.centre, float)
        x, y, z = q @ u, q @ v, q @ w
        an = np.arctan2(y, x)
        f = 1.7 * i + 13.0 * c.rayon
        t = np.hypot(x, y) / (c.rayon * (1 + 0.20 * np.sin(2 * an + f) + 0.11 * np.sin(3 * an + 2.1 * f) + 0.05 * np.sin(7 * an + f)))
        pres = np.abs(z) < 1.3 * c.rayon
        k = np.clip(1 - t ** 2, 0, 1) ** 1.35 * pres
        b = np.exp(-((t - 1.03) / 0.17) ** 2) * pres
        P += w * (c.fond * (k - 0.13 * b))[:, None]
        cote = np.clip(0.42 + 0.62 * np.cos(an - 2.2 * f) + 0.30 * np.sin(5 * an + 3 * f), 0, 1)      # l'arme a raclé la lèvre d'un côté seulement
        lev, cre = np.maximum(lev, np.exp(-((t - 0.97) / 0.10) ** 2) * cote * pres), np.maximum(cre, k)
    return P, lev, cre


def nappe(m, P, n, k, matiere, c, oeil, tuile=None, ferme=False, vers=1, dec=(0.0, 0.0)):
    """Surface écrite point par point : `n` colonnes de `k` points. `oeil` : un point du côté opposé à la face vue (`vers` = 1), ou du même côté (-1).
    Les UV suivent la longueur vraie, mesurée depuis le milieu : une pièce qui se resserre garde le grain de sa matière."""
    P = np.asarray(P, float).reshape(-1, 3)
    i = (np.arange(n - 1)[:, None] * k + np.arange(k - 1)).ravel()
    t = np.concatenate([np.stack([i, i + k, i + k + 1], 1), np.stack([i, i + k + 1, i + 1], 1)])
    g = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
    aire = np.linalg.norm(g, axis=1)
    if (g * (P[t].mean(1) - np.asarray(oeil, float))).sum() * vers < 0:
        t = t[:, ::-1]
    t = t[aire > 1e-12]
    nn = normales(P, t).reshape(n, k, 3)
    if ferme:
        nn[0] = nn[-1] = _unite(nn[0] + nn[-1])
    X = P.reshape(n, k, 3)
    lu = np.concatenate([np.zeros((1, k)), np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=2), 0)])
    lv = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(X, axis=1), axis=2), 1)], 1)
    tuile = tuile or TUILE_M.get(matiere, 1.0)
    if ferme:                                               # un nombre entier de tuiles : la couture ne se voit pas
        tour = lu[-1].max()
        lu = lu / lu[-1:].clip(1e-9) * max(1, round(tour / tuile)) * tuile
    else:
        lu = lu - lu[n // 2]
    uv = np.stack([lu, np.broadcast_to(lv[n // 2], (n, k)) if not ferme else lv], -1).reshape(-1, 2) / tuile + dec
    return m.ajoute(P, t, uv, matiere, n=nn.reshape(-1, 3), c=c)


def couture(m, a, b, loin, matiere="Fer", c=(0.5, 0.25, 0.85, 0), c2=None):
    """La tranche entre deux bords, même s'ils n'ont pas autant de points l'un que l'autre : sans elle, deux tôles laissent voir leur envers, et Unreal n'y dessine rien.
    `loin` : un point que la tranche regarde de dos ; `c2` : couleur du second bord."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u, v = (np.append(0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))) for q in (a, b))
    u, v, i, j, t = u / max(u[-1], 1e-9), v / max(v[-1], 1e-9), 0, 0, []
    while i < len(a) - 1 or j < len(b) - 1:                 # on avance toujours sur le bord qui a pris du retard
        if j == len(b) - 1 or (i < len(a) - 1 and u[i + 1] <= v[j + 1]):
            t.append((i, i + 1, len(a) + j)); i += 1
        else:
            t.append((i, len(a) + j + 1, len(a) + j)); j += 1
    p, t = np.concatenate([a, b]), np.array(t)
    g = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    dos = (g * (p[t].mean(1) - np.asarray(loin, float))).sum(1) < 0
    t[dos] = t[dos][:, ::-1]
    t = t[np.linalg.norm(g, axis=1) > 1e-12]
    k = TUILE_M.get(matiere, 1.0)
    lg = np.append(0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1)))[-1]
    ep = np.linalg.norm(a[0] - b[0])
    return m.ajoute(p, t, np.column_stack([np.concatenate([u, v]) * lg, np.repeat([0.0, ep], (len(a), len(b)))]) / k, matiere, n=normales(p, t), c=np.repeat([c, c2 or c], (len(a), len(b)), 0))


def ourlet(m, chemin, r, matiere="Cuivre", d=0, ferme=False, c=(0.55, 0.12, 0.80, 0), plat=1.0, haut=None, cotes=(8, 6, 4, 3)):
    """Un bord roulé : le fil de métal qui ferme une tôle."""
    return balayage(m, chemin, (np.tile((r, r * plat), (len(chemin), 1)) if np.ndim(r) == 0 else np.column_stack([r, np.asarray(r) * plat])), matiere, cotes=cotes[d], ferme=ferme, c=c, haut=haut)


def _bande(m, angles, profil, place, matiere, c, tuile, vif=0.55):
    """Surface d'un profil (hauteur, épaisseur) mené le long d'angles. `place(a, h, e)` rend les points. Les arêtes vives gardent leur cassure."""
    P = np.asarray(profil, float)
    dr = np.diff(P, axis=0)
    ang = np.arctan2(dr[:, 1], dr[:, 0])
    casse = [i + 1 for i in range(len(ang) - 1) if abs(np.angle(np.exp(1j * (ang[i + 1] - ang[i])))) > vif]
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(dr, axis=1))])
    n = len(angles)
    for a, b in zip([0, *casse], [*casse, len(P) - 1]):
        q = P[a:b + 1]
        k = len(q)
        X = np.stack([place(angles, h, e) for h, e in q], 1).reshape(-1, 3)
        i = (np.arange(n - 1)[:, None] * k + np.arange(k - 1)).ravel()
        t = np.concatenate([np.stack([i, i + k, i + k + 1], 1), np.stack([i, i + k + 1, i + 1], 1)])
        nn = normales(X, t).reshape(n, k, 3)
        if abs(angles[-1] - angles[0] - 2 * np.pi) < 1e-6:
            nn[0] = nn[-1] = _unite(nn[0] + nn[-1])
        x0 = place(angles, 0.0, 0.0)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(x0, axis=0), axis=1))])
        uv = np.stack([np.broadcast_to(s[:, None], (n, k)), np.broadcast_to(long[a:b + 1], (n, k))], -1).reshape(-1, 2) / tuile
        m.ajoute(X, t, uv, matiere, n=nn.reshape(-1, 3), c=np.stack([c(h, e) for h, e in q] * n))
    return m


# ---- cuivre et fer ------------------------------------------------------------------------------------------------------------------------------
def clou(m, o, vers, r=0.012, d=0, matiere="Fer", ton=0.55):
    """Une tête forgée, posée sur son support et tournée vers `vers` ; sa jupe entre dedans."""
    u, v, w = repere(vers)
    k = (8, 6, 4, 4)[d]
    a = np.arange(k) / k * 2 * np.pi + 0.3
    e = np.outer(np.cos(a), u) + np.outer(np.sin(a), v)
    o = np.asarray(o, float)
    p = np.concatenate([o + e * r - w * r * 0.35, o + e * r * 0.94 + w * r * 0.34, o[None] + w * r * 0.62])
    nn = _unite(np.concatenate([e * 0.95 + w * 0.3, e * 0.55 + w * 0.8, w[None]]))
    j = np.arange(k); jj = (j + 1) % k
    t = np.concatenate([np.stack([j, jj, jj + k], 1), np.stack([j, jj + k, j + k], 1), np.stack([j + k, jj + k, 0 * j + 2 * k], 1)])
    return m.ajoute(p, accorde(p, t, nn), np.column_stack([(p - o) @ u, (p - o) @ v]) + 0.37, matiere, n=nn, c=np.repeat([(ton, 0.55, 0.35, 0), (ton, 0.1, 0.80, 0), (ton, 0.0, 0.95, 0)], (k, k, 1), 0))


def boulon(m, a, b, r, d=0, matiere="Fer"):
    """Une tige de `a` à `b` : tête carrée martelée d'un côté, écrou de travers de l'autre, le filet dépasse."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u, v, w = repere(b - a)
    balayage(m, [a, b + w * r * 1.9], r, matiere, cotes=(8, 5, 4, 3)[d], c=(0.5, 0.25, 0.55, 0))
    for o, s, tour in ((a, -1, 0.2), (b, 1, 0.75)):
        g = np.eye(4)
        c, k = np.cos(tour), np.sin(tour)
        g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = u * c + v * k, v * c - u * k, w, o + w * s * r * 0.75
        boite(m, (r * 3.4, r * 3.4, r * 1.6), matiere, biseau=r * 0.32, d=d, ton=0.5, mat4=g, creux=0.1)
    return m


def collier(m, o, rayon, d=0, h=0.13, axe=(0, 0, 1), ouvre=None, serre=True, matiere="Cuivre", sur=("Os", "Bois"), graine=0):
    """Cercle serré sur la pièce déjà posée dans `m`. `h` : demi-hauteur ; `ouvre` : direction où il est fendu et boulonné (par défaut vers -Y)."""
    r = alea("collier", graine, int(abs(rayon) * 1e4), int(abs(np.asarray(o, float)).sum() * 997))
    c0, u, v, w, ray = section(m, o, axe, rayon * 1.75 + 0.05, rayon, sur, ouvre if ouvre is not None else (0.45, -1.0, 0) if abs(np.asarray(axe, float)[2]) > 0.5 else None)
    moyen = float(ray(np.linspace(0, 2 * np.pi, 24)).mean())
    e = 0.006 + 0.026 * moyen
    fendu = serre and d < 2
    g = min(0.30, (0.010 + 0.040 * moyen) / moyen) / 2 if fendu else 0.0       # demi-angle de la fente
    k = cotes_rond(moyen, d, (18, 11, 7, 5))
    an = np.linspace(g, 2 * np.pi - g, k + 1)
    f1, f2, f3 = r.uniform(0, 6.28, 3)
    bosse = (lambda a: 1 + 0.16 * np.sin(5 * a + f1) + 0.10 * np.sin(11 * a + f2)) if d == 0 else (lambda a: 1.0 + 0 * a)
    pente = r.uniform(-0.05, 0.05)

    def place(a, z, ep):
        q = ray(a) + ep * (bosse(a) if ep > 0 else 1.0)
        return c0 + (np.cos(a) * q)[:, None] * u + (np.sin(a) * q)[:, None] * v + (z + pente * moyen * np.cos(a + f3) + 0.02 * h * np.sin(7 * a + f2))[:, None] * w
    prof = {0: ((-1, -0.5), (-1, 0.95), (-0.94, 1.45), (-0.80, 1.45), (-0.70, 0.80), (-0.30, 0.70), (0.30, 0.70), (0.70, 0.80), (0.80, 1.45), (0.94, 1.45), (1, 0.95), (1, -0.5)),
            1: ((-1, -0.5), (-1, 1.2), (-0.80, 1.4), (-0.66, 0.75), (0.66, 0.75), (0.80, 1.4), (1, 1.2), (1, -0.5))}.get(d, ((-1, -0.5), (-1, 1.1), (1, 1.1), (1, -0.5)))
    ton = r.uniform(0.38, 0.60)
    couleur = lambda z, ep: (ton, 0.75 if ep < 0 else 0.10 + 0.45 * (abs(z) < 0.72 * h and abs(z) > 0.6 * h), 0.86 if ep > 1.2 * e else 0.30 if ep > 0 else 0.0, 0.0)
    _bande(m, an, [(z * h, ep * e) for z, ep in prof], place, matiere, couleur, 1.0)
    if fendu:
        for a, s in ((an[0], -1), (an[-1], 1)):             # les deux bouts de la bande sont fermés, puis relevés en oreilles
            q = np.array([place(np.array([a]), z * h, ep * e)[0] for z, ep in prof])
            tg = -np.sin(a) * u + np.cos(a) * v
            m.ajoute(np.vstack([q, q.mean(0)]), accorde(np.vstack([q, q.mean(0)]), [(i, (i + 1) % len(q), len(q)) for i in range(len(q))], np.tile(tg * s, (len(q) + 1, 1))), np.zeros((len(q) + 1, 2)) + 0.2, matiere, n=np.tile(tg * s, (len(q) + 1, 1)), c=np.tile((ton, 0.3, 0.6, 0), (len(q) + 1, 1)))
        L, ep = 0.030 + 0.42 * h, max(0.0045, 0.85 * e)
        rr = float(ray(np.array([0.0]))[0]) + e * 0.6
        for s in (-1, 1):
            t = s * (np.sin(g) * rr + ep * 0.30)          # l'oreille recouvre le bout de la bande : deux faces à un cheveu l'une de l'autre scintillent
            G = np.eye(4)
            G[:3, 0], G[:3, 1], G[:3, 2], G[:3, 3] = u, v, w, c0 + u * (rr + L / 2 - e) + v * t
            boite(m, (L, ep, 1.62 * h), matiere, biseau=min(ep * 0.4, 0.005), d=d, ton=ton, mat4=G @ pose(lacet=s * r.uniform(1, 5)), creux=0.05)
        x = c0 + u * (rr + L * 0.52)
        q = np.sin(g) * rr + ep * 1.10
        if h > 0.10:
            for z in (-0.48 * h, 0.48 * h):
                boulon(m, x - v * q + w * z, x + v * q + w * z, 0.0085 + 0.012 * moyen, d)
        else:
            boulon(m, x - v * q, x + v * q, min(0.0060 + 0.014 * moyen, 0.30 * h), d)
        if d == 0:
            n = max(4, int(round(2 * np.pi * moyen / 0.26)))
            for i in range(n):
                if n > 5 and i == n // 2:                   # il en manque un
                    continue
                a = 0.55 + i * (2 * np.pi - 1.1) / max(n - 1, 1) + r.uniform(-0.05, 0.05)
                p = place(np.array([a]), r.uniform(-0.12, 0.12) * h, e * 0.66)[0]
                clou(m, p, np.cos(a) * u + np.sin(a) * v, min(0.011 + 0.010 * moyen, 0.24 * h), d, matiere, ton)
            a = r.uniform(1.9, 4.4)                         # le coin qu'on a chassé là où l'os s'est rétréci
            n_ = np.cos(a) * u + np.sin(a) * v
            G = np.eye(4)
            G[:3, 0], G[:3, 1], G[:3, 2], G[:3, 3] = -np.sin(a) * u + np.cos(a) * v, n_, w, c0 + n_ * (float(ray(np.array([a]))[0]) + e * 0.35) + w * h * 1.02
            boite(m, (0.022 + 0.05 * moyen, e * 1.1, 0.55 * h + 0.02), "Fer", biseau=0.003, d=d, ton=0.45, mat4=G @ pose(tangage=-5, roulis=r.uniform(-6, 6)))
    return m


def sabot(m, o, rayon, d=0, graine=0, large=None):
    """Le pied de cuivre d'une côte : large au sol, il se resserre et finit exactement sur l'os. Origine au sol ; il monte à 36 cm.
    `rayon` : vers la pièce ; `large` : le long du mur, pour un os aplati."""
    o = np.asarray(o, float)
    r = alea("sabot", graine, int(rayon * 1e4))
    c0, u, v, w, ray = section(m, o + (0, 0, 0.35), (0, 0, 1), max(rayon, large or 0) * 1.5, rayon * 0.8)
    dc = (c0 - o) * (1, 1, 0)
    k = cotes_rond(max(rayon, large or 0), d, (20, 12, 8, 6))
    lx = large or rayon

    def pied(a):
        """Le contour au sol : une ellipse, longue dans le sens du mur."""
        n = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
        return 1 / np.sqrt((n[:, 0] / lx) ** 2 + (n[:, 1] / rayon) ** 2)
    an = np.linspace(0, 2 * np.pi, k + 1)
    f = r.uniform(0, 6.28, 4)
    bosse = (lambda a, z: 0.012 * np.sin(4 * a + f[0]) * np.sin(9 * z + f[1]) + 0.006 * np.sin(9 * a + f[2])) if d == 0 else (lambda a, z: 0 * a)

    def place(a, z, x):
        """x : 0 suit l'os, 1 suit le cercle du pied."""
        t = np.clip(z / 0.36, 0, 1)
        q = (ray(a) + 0.010) * (1 - x) + pied(a) * x + bosse(a, z) * (1 - abs(2 * t - 1))
        return o + dc * t + (np.cos(a) * q)[:, None] * u + (np.sin(a) * q)[:, None] * v + np.full(len(a), z)[:, None] * w
    prof = [(-0.30, 1.10), (0.035, 1.10), (0.060, 1.04), (0.075, 0.96), (0.13, 0.84), (0.20, 0.62), (0.255, 0.42), (0.265, 0.62), (0.285, 0.66), (0.305, 0.60), (0.315, 0.30), (0.345, 0.16), (0.362, 0.10), (0.352, -0.06)]
    if d >= 1:
        prof = [(-0.30, 1.10), (0.050, 1.08), (0.075, 0.96), (0.20, 0.62), (0.265, 0.50), (0.305, 0.62), (0.362, 0.10), (0.352, -0.06)]
    if d >= 2:
        prof = [(-0.30, 1.10), (0.055, 1.08), (0.22, 0.60), (0.36, 0.12)]
    ton = r.uniform(0.40, 0.60)
    _bande(m, an, prof, lambda a, z, x: place(a, z, x), "Cuivre", lambda z, x: (ton, 0.75 if z < 0.02 else 0.55 if x < 0.2 or abs(z - 0.08) < 0.01 else 0.15, 0.85 if 0.03 < z < 0.07 or 0.26 < z < 0.31 else 0.32, 0.0), 1.0, vif=0.7)
    if d == 0:
        n = max(5, int(round(np.pi * (rayon + lx) / 0.34)))
        for i in range(n):
            a = 2 * np.pi * (i + r.uniform(-0.12, 0.12)) / n
            clou(m, place(np.array([a]), 0.052, 1.055)[0] + (0, 0, 0.001), (0.25 * np.cos(a), 0.25 * np.sin(a), 1.0), 0.017, d, "Cuivre", ton)
    return m


def potence(m, x, d=0, avance=0.30, haut=0.0, hampe=0.034):
    """La ferrure de mur : une platine à quatre clous, un bras de fer forgé, un crochet où repose la hampe. Le mur est en y = avance."""
    boite(m, (0.11, 0.030, 0.24), "Fer", o=(x, avance - 0.001, haut + 0.02), biseau=0.004, d=d, ton=0.45)
    if d < 2:
        for a in (-0.034, 0.034):
            for b in (-0.085, 0.095):
                clou(m, (x + a, avance - 0.0165, haut + 0.02 + b), (0, -1, 0), 0.012, d)
    q = courbe([(x, avance - 0.008, haut - 0.045), (x, avance * 0.60, haut - 0.115), (x, 0.055, haut - hampe - 0.036), (x, 0.0, haut - hampe - 0.013), (x, -0.045, haut - 0.030), (x, -0.062, haut + 0.012), (x, -0.050, haut + 0.040)], (22, 11, 6, 4)[d])
    balayage(m, q, np.interp(np.linspace(0, 1, len(q)), [0, 0.7, 1], [0.0155, 0.0135, 0.0065]), "Fer", cotes=(8, 6, 4, 3)[d], c=(0.45, 0.2, 0.62, 0))
    if d < 3:
        q = courbe([(x, avance - 0.008, haut + 0.09), (x, avance * 0.72, haut + 0.045), (x, avance * 0.45, haut - 0.080)], (12, 6, 4)[d])
        balayage(m, q, 0.0095, "Fer", cotes=(7, 5, 3)[d], c=(0.45, 0.2, 0.55, 0))
    return m


def anneau(m, o, axe, rayon, r, d=0, matiere="Fer", c=(0.5, 0.15, 0.62, 0), vers=None):
    """Un anneau de fer rond, d'axe `axe`."""
    u, v, _ = repere(axe, vers)
    a = np.linspace(0, 2 * np.pi, (20, 12, 8, 6)[d], endpoint=False)
    return balayage(m, np.asarray(o, float) + rayon * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v)), r, matiere, cotes=(8, 6, 4, 3)[d], ferme=True, c=c)


def chainette(m, a, b, d=0, r=0.0075, long=0.062, matiere="Fer", mou=0.0):
    """Des maillons vrais entre deux points, un sur deux tourné d'un quart de tour. Chacun tient dans le précédent."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    milieu = (a + b) / 2 - (0, 0, mou)
    if d >= 2:
        return balayage(m, courbe([a, milieu, b], 6) if mou else [a, b], r * 1.5, matiere, cotes=4, c=(0.45, 0.3, 0.5, 0))
    q = courbe([a, milieu, b], 60) if mou else np.linspace(a, b, 60)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    long = max(long, 6.3 * r)                               # plus court, l'oeil ne laisserait pas passer le voisin
    n = max(1, int(round(s[-1] / (long - 4 * r))))          # deux maillons se touchent sans se mordre quand leurs milieux sont à une longueur moins quatre rayons
    demi, lar = s[-1] / n / 2 + 1.98 * r, max(long * 0.33 - r, 2.06 * r)
    an = np.linspace(0, 2 * np.pi, (12, 8)[d], endpoint=False)
    h = None
    for k in range(n):
        lit = lambda x: np.array([np.interp(x, s, q[:, i]) for i in range(3)])
        x = (k + 0.5) / n * s[-1]
        t = _unite((lit(min(x + 0.01, s[-1])) - lit(max(x - 0.01, 0)))[None])[0]
        h = repere(t, h)[0]
        v = np.cross(t, h) if k % 2 else h
        y = np.sign(np.sin(an)) * (np.abs(np.sin(an)) > 1e-6) * max(demi - r - lar, 0) + lar * np.sin(an)
        balayage(m, lit(x) + np.outer(lar * np.cos(an), v) + np.outer(y, t), r, matiere, cotes=(6, 4)[d], ferme=True, c=(0.45, 0.25, 0.60, 0))
    return m


# ---- cordages -------------------------------------------------------------------------------------------------------------------------------------
def brins(m, depart, sens, longueur, rayon, matiere, uv, d=0, chute=1.0, c=(0.5, 0.1, 0.2, 0.0), graine=0, tuile=0.4):
    """Des fils défaits : chacun part de `depart` dans la direction `sens`, puis retombe. Tout est écrit d'un coup."""
    depart, sens = np.asarray(depart, float), np.asarray(sens, float)
    n = len(depart)
    if n == 0:
        return m
    k, cotes = (4, 3) if d == 0 else (2, 3)
    r = alea("brins", graine, n)
    t = np.linspace(0, 1, k + 1)
    L = np.broadcast_to(np.asarray(longueur, float), (n,))[:, None, None]
    cote = r.normal(0, 0.35, (n, 1, 3)) * (1, 1, 0.2)
    f = t[None, :, None]
    axe = depart[:, None] + L * (sens[:, None] * (f - 0.45 * chute * f ** 2) + np.array([0, 0, -1.0]) * chute * 0.75 * f ** 2 + cote * f ** 2 * 0.6)
    tg = np.gradient(axe, axis=1)
    tg /= np.linalg.norm(tg, axis=2, keepdims=True).clip(1e-9)
    u = np.cross(tg, np.array([0.3, 0.9, 0.2]))
    u /= np.linalg.norm(u, axis=2, keepdims=True).clip(1e-9)
    v = np.cross(tg, u)
    a = np.arange(cotes) / cotes * 2 * np.pi
    ray = np.broadcast_to(np.asarray(rayon, float), (n,))[:, None, None, None] * (1 - 0.65 * t)[None, :, None, None]
    nn = u[:, :, None] * np.cos(a)[None, None, :, None] + v[:, :, None] * np.sin(a)[None, None, :, None]
    p = axe[:, :, None] + nn * ray
    i = np.arange(k)[:, None] * cotes + np.arange(cotes)
    j = np.arange(k)[:, None] * cotes + (np.arange(cotes) + 1) % cotes
    q = np.concatenate([np.stack([i, j, j + cotes], -1).reshape(-1, 3), np.stack([i, j + cotes, i + cotes], -1).reshape(-1, 3), [(k * cotes, k * cotes + 1, k * cotes + 2)]])
    T = (q[None] + np.arange(n)[:, None, None] * (k + 1) * cotes).reshape(-1, 3)
    UV = np.empty((n, k + 1, cotes, 2))
    UV[..., 0] = uv[0] + (t[None, :, None] * L[:, :, 0:1] + r.uniform(0, 1, (n, 1, 1))) / tuile
    UV[..., 1] = uv[1] + (uv[2] - uv[1]) * (0.2 + 0.6 * np.arange(cotes) / cotes)
    P, N = p.reshape(-1, 3), nn.reshape(-1, 3)
    return m.ajoute(P, accorde(P, T, N), UV.reshape(-1, 2), matiere, n=N, c=np.tile(c, (len(P), 1)))


def fil(m, chemin, rayon, bande, tuile, cotes, c, relief=None, bouts=True):
    """Un tube dont la texture fait exactement un tour : la torsade ne se casse nulle part. `tuile` : longueur d'une tuile le long du fil."""
    avant = len(m.lots)
    balayage(m, chemin, rayon, "Chanvre", cotes=cotes, c=c, relief=relief, bouts=bouts)
    n = len(chemin)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.asarray(chemin, float), axis=0), axis=1))])
    p, nn, _, co, t, mat = m.lots[avant]
    uv = np.stack([np.broadcast_to(s[:, None] / tuile, (n, cotes + 1)), np.broadcast_to(bande[0] + (bande[1] - bande[0]) * np.arange(cotes + 1) / cotes, (n, cotes + 1))], -1).reshape(-1, 2)
    m.lots[avant] = (p, nn, uv, co, t, mat)
    for i in range(avant + 1, len(m.lots)):                 # les deux bouts : un rond pris dans la même bande
        p, nn, uv, co, t, mat = m.lots[i]
        e = np.ptp(uv, axis=0).max().clip(1e-6)
        m.lots[i] = (p, nn, (uv - uv.mean(0)) / e * (bande[1] - bande[0]) * 0.8 + (0.3, (bande[0] + bande[1]) / 2), co, t, mat)
    return m


def _suit(a):
    """Repère qui avance le long d'une courbe sans vriller."""
    t = _unite(np.gradient(a, axis=0))
    u, h = np.zeros_like(a), np.array([0.0, 0, 1]) if abs(t[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    for i in range(len(a)):
        h = h - t[i] * (h @ t[i])
        h /= np.linalg.norm(h)
        u[i] = h
    return t, u, np.cross(t, u)


def corde(m, points, rayon=0.02, d=0, c=(0.5, 0.18, 0.30, 0), lisse_=True, debut=None, fin=None, graine=0, usee=0.0):
    """Un cordage de chanvre : trois vrais torons de près, un tube qui porte leur dessin plus loin.
    `debut` et `fin` : None (caché ou noué), « lie » (surliure de fil) ou « effiloche » (il a cassé)."""
    q = np.asarray(points, float)
    long = np.linalg.norm(np.diff(q, axis=0), axis=1).sum()
    pas = 7.5 * rayon                                       # longueur d'un tour de torsade
    r = alea("corde", graine, int(long * 1e3))
    if d == 0 and rayon >= 0.009 and long / pas < 90:
        n = max(8, int(long / pas * 8))
        a = courbe(q, n) if lisse_ else np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(q)), q[:, i]) for i in range(3)], 1)
        _, u, w = _suit(a)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
        for k in range(3):
            f = 2 * np.pi * (s / pas + k / 3)
            fil(m, a + 0.52 * rayon * (u * np.cos(f)[:, None] + w * np.sin(f)[:, None]), 0.54 * rayon, TORON, 26 * rayon, 6, (c[0] + 0.05 * (k - 1), c[1], c[2], 0))
    else:
        n = max(3, int(np.ceil(long / (max(0.06, 2.4 * rayon), 0.12, 0.32, 0.9)[d])) + 1)
        a = courbe(q, n) if lisse_ else q                   # un tour serré garde ses points : en ôter le ferait entrer dans ce qu'il serre
        fil(m, a, rayon, CORDAGE, 15 * rayon, max((7, 6, 4, 3)[d], cotes_rond(rayon, d, (7, 6, 4, 3))), c)
    if d < 2:
        for o, t, genre in ((a[0], a[0] - a[1], debut), (a[-1], a[-1] - a[-2], fin)):
            if genre is None:
                continue
            t = t / np.linalg.norm(t)
            if genre == "lie":                              # sept tours de fil, serrés
                k = 14 if d == 0 else 2
                fil(m, o - t * rayon * np.linspace(3.2, 0.6, k)[:, None], rayon * (1.12 + (0.05 * (np.arange(k) % 2) if d == 0 else 0)), TORON, 40 * rayon, (9, 6)[d], (0.30, 0.35, 0.45, 0))
            k = (26 if genre == "effiloche" else 10) if d == 0 else 7
            e = r.normal(0, 1, (k, 3))
            e = _unite(t + 0.42 * e * (1.4 if genre == "effiloche" else 0.8))
            brins(m, o + _unite(r.normal(0, 1, (k, 3))) * rayon * r.uniform(0.1, 0.75, (k, 1)) - t * rayon * 0.4, e, r.uniform(1.6, 5.2 if genre == "effiloche" else 2.4, k) * rayon, max(0.0011, rayon * 0.075) * (1 if d == 0 else 1.8), "Chanvre", (0.0, *TORON), d, 0.7, (0.62, 0.1, 0.3, 0), graine, 0.25)
    if d == 0 and usee > 0:                                 # des fils cassés tout du long
        k = int(long * 26 * usee)
        i = r.integers(0, len(a) - 1, k)
        t = _unite(a[i + 1] - a[i])
        x = _unite(np.cross(t, r.normal(0, 1, (k, 3))))
        brins(m, a[i] + (a[i + 1] - a[i]) * r.uniform(0, 1, (k, 1)) + x * rayon * 0.9, _unite(x + t * r.uniform(-0.8, 0.8, (k, 1))), r.uniform(0.6, 2.2, k) * rayon, max(0.0010, rayon * 0.05), "Chanvre", (0.0, *TORON), 0, 0.5, (0.66, 0.1, 0.3, 0), graine + 1, 0.25)
    return m


def ligature(m, o, axe, tours, rayon, d=0, portee=0.6, defaut=0.1, sur=("Os", "Bois"), croise=False, vers=None, graine=0, bout=0.0):
    """Des tours de corde serrés sur ce qui est déjà là, bord à bord. `bout` : longueur du bout qui pend."""
    c0, u, v, w, ray = section(m, o, axe, portee, defaut, sur, vers)
    n = (24, 14, 8, 6)[d]
    a = np.linspace(0, 2 * np.pi * tours, int(n * tours) + 1)
    z = (a / (2 * np.pi) - tours / 2) * rayon * 2.02
    r = alea("ligature", graine, tours)
    e = ray(a) + rayon * (0.86 + 0.10 * np.sin(1.7 * a + r.uniform(0, 6)))
    q = c0 + (np.cos(a) * e)[:, None] * u + (np.sin(a) * e)[:, None] * v + z[:, None] * w
    corde(m, q, rayon, d if tours * moyen_tour(ray) / (7.5 * rayon) < 90 else max(d, 1), lisse_=False, graine=graine)
    if bout and d < 3:
        x = q[-1]
        n_ = np.cos(a[-1]) * u + np.sin(a[-1]) * v
        t = -np.sin(a[-1]) * u + np.cos(a[-1]) * v
        corde(m, [x, x + t * rayon * 2.5 + n_ * rayon * 1.2 - (0, 0, rayon), x + t * rayon * 4 + n_ * rayon * 1.6 - (0, 0, bout * 0.45), x + t * rayon * 3 + n_ * rayon * 0.9 - (0, 0, bout)], rayon * 0.94, d, fin="effiloche", graine=graine + 3)
    return m


def brelage(m, coupe, z, barre, rayon=0.013, d=0, tours=3, ecart=0.085, graine=0, bout=0.34):
    """Une barre tenue en travers d'un gros support : des tours de corde en croix, chacun passe sur la barre et derrière le support.

    `coupe` : ce que rend `section` au pied du croisement, sa première direction tournée vers la barre ; `z` : hauteur de la barre le long
    de l'axe, depuis cette coupe ; `barre` : son rayon. Les tours ne se touchent pas : chacun croise un peu plus loin que le précédent."""
    c0, u, v, w, ray = coupe
    n = (56, 32, 16, 10)[d]
    f = np.linspace(-np.pi, np.pi, n + 1)
    r, tours_ = alea("brelage", graine), []
    for k in range(2 * tours):
        sens, i = (1, -1)[k % 2], k // 2
        h = ecart + (i + 0.5 * (k % 2)) * 2.3 * rayon
        p = f - (i - (tours - 1) / 2) * 2.5 * rayon / ray(0.0)
        y = sens * h * np.sin(p) * (1 + 0.04 * r.normal())
        saut = np.clip((1.9 * barre + 2 * rayon - np.abs(y)) / (1.1 * barre), 0, 1) * (np.abs(f) < np.pi / 2)
        e = ray(f) + rayon * 0.92 + saut ** 2 * (3 - 2 * saut) * (2 * barre + 0.002) + (k % 2) * 1.9 * rayon * np.exp(-(p / 0.16) ** 2)
        q = c0 + (np.cos(f) * e)[:, None] * u + (np.sin(f) * e)[:, None] * v + (z + y)[:, None] * w
        corde(m, q, rayon, d, lisse_=False, graine=graine + k)
        tours_.append(q)
    if bout and d < 3:                                      # le noeud et ses deux bouts, sur le côté
        for g, l in ((0.85, bout), (1.02, bout * 0.66)):
            o = np.cos(g) * u + np.sin(g) * v
            x = min((q[np.argmin(np.abs(f - g))] for q in tours_), key=lambda q: float((q - c0) @ w))      # il sort d'un vrai tour, le plus bas à cet endroit
            corde(m, [x, x + o * 1.9 * rayon - w * 0.10 * l, x + o * 2.7 * rayon - w * 0.5 * l, x + o * 1.3 * rayon - w * l], rayon * 0.92, d, fin="effiloche", graine=graine + 31 + int(100 * g))
    return m


def _traverse(m, o, u, v, w, s, portee, matieres):
    """Points (u, v) où les pièces déjà posées traversent le plan situé à `s` le long de `w`."""
    rendu = []
    for p, _, _, _, t, mat in m.lots:
        if mat not in matieres:
            continue
        x = p - o
        h = x @ w - s
        q = h[t]
        k = (q.min(1) < 0) & (q.max(1) >= 0)
        T, S = t[k], q[k]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            c = (S[:, a] < 0) != (S[:, b] < 0)
            f = S[c, a] / (S[c, a] - S[c, b])
            y = x[T[c, a]] + (x[T[c, b]] - x[T[c, a]]) * f[:, None]
            rendu.append(np.column_stack([y @ u, y @ v]))
    q = np.concatenate(rendu) if rendu else np.zeros((0, 2))
    return q[np.linalg.norm(q, axis=1) < portee]


def enlace(m, o, axe, tours, rayon, d=0, portee=0.6, sur=("Os", "Bois"), vers=None, graine=0, avec=(), bout=0.0, c=(0.5, 0.18, 0.30, 0)):
    """Des tours de corde tendus autour de tout ce qui passe là : la corde va droit d'une bosse à l'autre, elle ne rentre dans aucun creux.

    `axe` : la normale du plan des tours ; `avec` : d'autres points que la corde embrasse, un anneau qu'elle porte par exemple. Rend le point le plus bas."""
    from shapely.geometry import MultiPoint
    o = np.asarray(o, float)
    u, v, w = repere(axe, vers)
    plus = [((np.asarray(x, float) - o) @ u, (np.asarray(x, float) - o) @ v) for x in avec]
    an = np.linspace(-np.pi, np.pi, 241)
    centre, rayons = None, []
    for k in range(tours + 1):
        q = _traverse(m, o, u, v, w, (k - tours / 2) * 2.05 * rayon, portee, sur)
        h = MultiPoint(np.vstack([q, *([plus] if plus else [])])).convex_hull.buffer(0.94 * rayon)
        b = np.array(h.exterior.segmentize(0.01).coords)[:-1]
        centre = b.mean(0) if centre is None else centre
        x = b - centre
        a = np.arctan2(x[:, 1], x[:, 0])
        i = np.argsort(a)
        rayons.append(np.interp(an, a[i], np.linalg.norm(x, axis=1)[i], period=2 * np.pi))
    n = (44, 26, 14, 9)[d]
    t = np.linspace(0, tours, n * tours + 1)
    k = np.clip(np.floor(t).astype(int), 0, tours - 1)
    a = np.pi * (2 * (t % 1.0) - 1)
    lit = lambda j: np.array([np.interp(x, an, rayons[i]) for x, i in zip(a, j)])
    e = lit(k) * (1 - (t - k)) + lit(k + 1) * (t - k)
    q = o + np.outer(centre[0] + e * np.cos(a), u) + np.outer(centre[1] + e * np.sin(a), v) + np.outer((t - tours / 2) * 2.05 * rayon, w)
    corde(m, q, rayon, d, c=c, lisse_=False, graine=graine)
    if bout and d < 3:                                      # le noeud, et le bout qui pend
        i = len(q) // 2 + int(np.argmax(q[len(q) // 2:][:, 2] * 0.2 - q[len(q) // 2:][:, 1]))
        x, n_ = q[i], (q[i] - o - w * ((q[i] - o) @ w))
        n_ = n_ / max(np.linalg.norm(n_), 1e-9)
        corde(m, [x + n_ * rayon * 1.0, x + n_ * rayon * 2.6 - (0, 0, 0.10 * bout), x + n_ * rayon * 3.0 - (0, 0, 0.5 * bout), x + n_ * rayon * 2.2 - (0, 0, bout)], rayon * 0.94, d, c=c, fin="effiloche", graine=graine + 9)
    return q[int(np.argmin(q[:, 2]))]


def moyen_tour(ray):
    return float(2 * np.pi * ray(np.linspace(0, 2 * np.pi, 24)).mean())


# ---- la lampe de sève ----------------------------------------------------------------------------------------------------------------------------------
PANSE = np.array([(0.0, -0.462), (0.030, -0.456), (0.060, -0.440), (0.086, -0.412), (0.103, -0.374), (0.108, -0.330), (0.101, -0.286), (0.084, -0.247), (0.062, -0.218), (0.046, -0.200), (0.040, -0.186)])


def lampe_seve(d=0, e=1.0, niveau=0.70, v=0):
    """Une goutte de sève dans sa cage de cuivre. Accrochée en haut, à l'origine ; 48 cm de haut.

    La matière « Lampe » lit la couleur de sommet : R hauteur dans la goutte, V au-dessus du niveau de la sève, B bord du verre, A force."""
    m, r = Maille(), alea("lampe", v)
    n = (26, 13, 8, 6)[d]
    p = PANSE if d < 2 else PANSE[::2]
    z0, z1 = p[0, 1], p[-1, 1]
    zn = z0 + (z1 - z0) * niveau
    if d == 0:                                              # un rang exactement au niveau : la surface de la sève est nette
        rn = np.interp(zn, p[:, 1], p[:, 0])
        k = np.searchsorted(p[:, 1], zn)
        p = np.vstack([p[:k], [(rn * 1.001, zn - 0.0015), (rn, zn + 0.0015)], p[k:]])
    un = Maille()
    f = r.uniform(0, 6.28, 2)
    tournage(un, p, "Lampe", cotes=n, vif=9, section=lambda a: 1 + 0.022 * np.cos(a + f[0]) + 0.014 * np.cos(2 * a + f[1]))
    for i, (P, N, uv, c, t, mat) in enumerate(un.lots):
        h = np.clip((P[:, 2] - z0) / (z1 - z0), 0, 1)
        c = np.column_stack([h, (h > niveau).astype(float), np.clip((h - 0.88) / 0.1, 0, 1), np.ones(len(P))])
        m.lots.append((P, N, uv, c, t, mat))
    cui = (0.52, 0.12, 0.72, 0)
    # le chapeau : une bernique de cuivre, son bord roulé, la suie dessous
    prof = [(0.040, -0.206), (0.075, -0.203), (0.083, -0.196), (0.082, -0.186), (0.070, -0.176), (0.050, -0.152), (0.030, -0.134), (0.018, -0.126), (0.017, -0.112), (0.0, -0.108)]
    tournage(m, prof if d < 2 else prof[1::3] + [prof[-1]], "Cuivre", cotes=n, c=cui, section=(lambda a: 1 + 0.045 * np.cos(9 * a)) if d == 0 else None)
    if d < 2:
        tournage(m, [(0.030, -0.2075), (0.0745, -0.2045), (0.0752, -0.2028)], "Fer", cotes=n, c=(0.05, 1.0, 0, 0))
    # la cage : quatre griffes, un cercle, une goutte de cuivre au bout
    k = (13, 7, 4, 3)[d]
    for i in range(4 if d < 2 else 3 if d == 2 else 0):
        un = Maille()
        g = [(0.074, 0, -0.192), (0.101, 0, -0.222), (0.121, 0, -0.290), (0.1215, 0, -0.350), (0.103, 0, -0.412), (0.066, 0, -0.456), (0.016, 0, -0.478)]
        balayage(un, courbe(g, k), np.linspace(0.0085, 0.0060, k), "Cuivre", cotes=(7, 5, 3)[d], c=cui)
        m.joint(un, pose(lacet=360 / (4 if d < 2 else 3) * i + 20))
    if d < 2:
        anneau(m, (0, 0, -0.372), (0, 0, 1), 0.1195, 0.0055, d, "Cuivre", cui)
        tournage(m, [(0.0, -0.512), (0.007, -0.505), (0.011, -0.494), (0.008, -0.482), (0.020, -0.476), (0.022, -0.466), (0.0, -0.460)], "Cuivre", cotes=(10, 6)[d], c=cui)
        # l'attache : un piton, trois maillons
        anneau(m, (0, 0, -0.094), (1, 0, 0), 0.0165, 0.0042, d, "Fer")
        chainette(m, (0, 0, 0.006), (0, 0, -0.078), d, 0.0040, 0.040)
    else:
        balayage(m, [(0, 0, 0.0), (0, 0, -0.11)], 0.006, "Fer", cotes=3)
    if d == 0:                                              # la sève perle à une griffe et n'est jamais tombée
        a = np.radians(20 + 90 * int(r.integers(0, 4)))
        x = np.array([0.060 * np.cos(a), 0.060 * np.sin(a), -0.466])
        un = Maille()
        tournage(un, [(0.0, -0.030), (0.0042, -0.026), (0.0056, -0.020), (0.0035, -0.010), (0.0022, 0.004)], "Lampe", cotes=8, vif=9, c=(0.25, 0.0, 0.0, 1.0))
        m.joint(un, pose(*x))
    return m if e == 1.0 else m.deplacee(pose(e=e))
