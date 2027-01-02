"""Oréa vue du quai, la nuit de l'arrivée : la grande sculpture allégée, tournée dans le repère du quai, cou dressé hors de la mer.

    python -m tools.titans.oree.leger DOSSIER      écrit SM_Oree_Arrivee_{Tete,Cou,Yeux,Paupiere,MousseMenton,MousseNuque,Bord}.fbx, leurs planches et arrivee.json

Repère du quai (L_Quai) : mètres, x est, y nord, z haut, planches à 78, mer à 71,2. 150 000 triangles au plus en tout.
"""
import json
import sys
from pathlib import Path

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial import cKDTree

from . import cuire as K
from . import habiller as H
from . import livrer as LI
from . import mousse as MO
from . import tete as T
from tools.titans.corps import lointain as LO
from tools.titans.corps import patine as PA
from .lieux import ici

CENTRE, CAP, MER = np.array([-1447., 111., 250.]), 236.0, 71.2           # centre de la tête, sens du museau (degrés, 0 vers l'est, 90 vers le nord)
CARTE_C, CARTE_CAP = np.array([1298.6, 289.1, 216.5]), 36.0
PLONGE, DEBUT, FIN = 235.0, 70.0, 400.0                                  # le cou descend de 235 m entre 70 et 400 m derrière le centre de la tête
BUDGET = {"Tete": 46_000, "Cou": 22_000, "Yeux": 5_000, "MousseMenton": 22_000, "MousseNuque": 14_000, "Bord": 34_000}
D = ici("")
dire = K.dire


# ================================================================ la pose
def pose(P, N=None):
    """De la carte au quai : un quart de monde de rotation, et le cou qui se dresse. Les normales suivent la déformation."""
    g = np.radians(CAP - CARTE_CAP)
    R = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]])
    a = -np.array([np.cos(np.radians(CARTE_CAP)), np.sin(np.radians(CARTE_CAP)), 0])            # vers l'arrière de la tête
    q = np.asarray(P, float) - CARTE_C
    t = np.clip((q @ a - DEBUT) / (FIN - DEBUT), 0, 1)
    dz, pente = -PLONGE * t * t * (3 - 2 * t), -PLONGE * 6 * t * (1 - t) / (FIN - DEBUT)
    M = (q + np.outer(dz, [0, 0, 1.])) @ R.T + CENTRE
    if N is None:
        return M
    n = (N - (pente * N[:, 2])[:, None] * a) @ R.T
    return M, T.normer(n)


# ================================================================ alléger sans toucher aux planches
def fendre(P, F, N, UV, C):
    """Un sommet par couple place et coin de planche."""
    q = np.round(UV.reshape(-1, 2) * 65536).astype(np.int64)
    _, k, i = np.unique(np.column_stack([F.ravel(), q]), axis=0, return_index=True, return_inverse=True)
    s = F.ravel()[k]
    return P[s], i.reshape(-1, 3).astype(np.int32), N[s], UV.reshape(-1, 2)[k], C[s]


def reduire(P, F, N, UV, C, cible):
    k, G = K.alleger(P, F, None, cible)
    return P[k], G, N[k], UV[k], C[k]


def repere(P, F, N, UV, cote):
    """Normale, tangente et sens de la planche, en chaque texel."""
    u = UV[F]
    e1, e2, d1, d2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]], u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    t = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / np.where(np.abs(det) < 1e-16, 1e-16, det)[:, None]
    A = np.concatenate([N[F], np.repeat(T.normer(t)[:, None], 3, 1), np.repeat(np.sign(det)[:, None, None], 3, 1)], 2)
    im, plein = PA.etaler(u, A, cote)
    im = im.reshape(-1, 7).astype(np.float64)
    n = T.normer(im[:, :3])
    t = T.normer(im[:, 3:6] - (im[:, 3:6] * n).sum(1, keepdims=True) * n)
    return n, t, np.cross(n, t) * np.where(im[:, 6:] < 0, -1, 1), plein


def relever(haut, bas, carte, cote=2048):
    """Le relief perdu par l'allègement passe dans la planche : normale du modèle fin, écrite dans le repère du modèle léger."""
    im = Image.open(carte).convert("RGB")
    m = np.asarray(im.reduce(im.size[0] // cote) if im.size[0] > cote else im, np.float64).reshape(-1, 3) / 127.5 - 1
    n, t, b, _ = repere(*haut, cote)
    w = T.normer(m[:, :1] * t - m[:, 1:2] * b + m[:, 2:] * n)
    n, t, b, _ = repere(*bas, cote)
    r = T.normer(np.stack([(w * t).sum(1), -(w * b).sum(1), np.maximum((w * n).sum(1), .2)], 1))
    return ((r * .5 + .5) * 255 + .5).astype(np.uint8).reshape(cote, cote, 3)


def coin_sombre(UV):
    """Les triangles enfouis (bouche, narines, orbites) lisent tous le même petit carré sombre : (lesquels, leur coin de planche à trois points)."""
    a, n = np.unique(np.round(UV.reshape(-1, 6) * 65536).astype(np.int64), axis=0, return_counts=True)
    c = a[n.argmax()]
    return (np.round(UV.reshape(-1, 6) * 65536).astype(np.int64) == c).all(1) & (n.max() > 50), c.reshape(3, 2) / 65536


def peau(nom, p, z, sortie):
    q = z["pl"] == p
    U = z["UV"][q].astype(float)
    noir, coin = coin_sombre(U)
    U[noir] = coin.mean(0)                                               # un seul point : sinon chaque triangle enfoui est une île, et l'allègement ne peut pas y toucher
    fin = fendre(z["M"].astype(float), z["F"][q], np.nan_to_num(z["N"].astype(float)), U, z["col"])
    M = pose(fin[0])
    F = fin[1][(M[fin[1]][:, :, 2] > MER - 9).any(1)]                    # le fond de la mer ne se voit pas
    k, G = np.unique(F, return_inverse=True)
    fin = (fin[0][k], G.reshape(-1, 3).astype(np.int32), T.normer(fin[2][k]), fin[3][k], fin[4][k])
    bas = reduire(*fin, BUDGET[nom])
    Image.fromarray(relever((fin[0], fin[1], fin[2], fin[3]), (bas[0], bas[1], bas[2], bas[3]), f"{D}{nom}_N.png")).save(sortie / f"T_Oree_Arrivee_{nom}_N.png")
    for s in ("BC", "ORM"):
        im = Image.open(f"{D}{nom}_{s}.png")
        im.reduce(im.size[0] // (2048 if s == "BC" else 1024)).save(sortie / f"T_Oree_Arrivee_{nom}_{s}.png")
    P, N = pose(bas[0], bas[2])
    U = bas[3][bas[1]].copy()
    if noir.any():
        U[(np.abs(U - coin.mean(0)) < 2e-5).all((1, 2))] = coin
    return P, bas[1], N[bas[1]], U, bas[4], nom


# ================================================================ la paupière
REGARDS = np.array([[-35, -101.3, 75.], [-117, -57.3, 75.8]])            # d'où la scène d'arrivée regarde l'œil, dans le repère du quai


def retour(P):
    """L'inverse de la pose, pour la tête seule : du quai à la carte."""
    g = np.radians(CAP - CARTE_CAP)
    R = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]])
    return (np.asarray(P, float) - CENTRE) @ R + CARTE_C


@njit(parallel=True, cache=True)
def _masque(O, d, A, E1, E2):
    """Pour chaque rayon, un triangle le coupe-t-il ?"""
    vu = np.zeros(len(O), np.bool_)
    for i in prange(len(O)):
        for k in range(len(A)):
            h = np.cross(d[i], E2[k])
            a = (E1[k] * h).sum()
            if abs(a) < 1e-12:
                continue
            s = O[i] - A[k]
            u = (s * h).sum() / a
            if u < 0 or u > 1:
                continue
            q = np.cross(s, E1[k])
            v = (d[i] * q).sum() / a
            if v < 0 or u + v > 1 or (E2[k] * q).sum() / a <= 1e-6:
                continue
            vu[i] = True
            break
    return vu


def ouverture(tete, C, ax, A, B, th, regards=REGARDS):
    """Jusqu'où l'œil se voit vraiment entre les paupières sculptées, méridien par méridien : l'angle le plus haut, en radians (-9 si rien ne se voit).
    `tete` est la peau posée devant le quai ; C, ax, A, B sont le centre et les axes de l'œil dans l'atelier."""
    P = T.depuis_carte(retour(tete[0]))
    t = P[tete[1]]
    t = t[np.linalg.norm(t.mean(1) - C, axis=1) < 3 * T.OEIL_R]
    ph = np.radians(np.arange(-25, 25.1, .5))
    q = np.cos(th)[:, None, None] * (np.cos(ph)[:, None] * ax + np.sin(ph)[:, None] * B) + np.sin(th)[:, None, None] * A
    O = (C + q * (T.OEIL_R + .32)).reshape(-1, 3)                        # la cornée, pas le globe
    haut = np.full(len(th), -9.)
    for r in T.depuis_carte(retour(regards)):
        d = T.normer(r - O)
        cache = _masque(O, d, t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).reshape(len(th), -1)
        haut = np.maximum(haut, np.where(cache.all(1), -9., np.where(cache, -9., ph).max(1)))
    return haut


def paupiere(cote=1, tete=None):
    """La paupière du bas, celle qui monte chez les tortues : une calotte mince, cachée sous le bord quand l'œil est ouvert.
    Rend (P autour du centre de l'œil, F, N, centre, axe, angle fermé en degrés), dans le repère de la carte. Avec `tete`, son bord se règle sur l'ouverture sculptée."""
    V, _, _, C, ax = T.oeil(T.echine(), cote)
    C = np.reshape(C, 3)
    g = np.linspace(-9, 9, len(T.FENTE))
    haut = np.array([0, 0, 1.0])
    B = T.normer((haut - (haut @ ax) * ax)[None])[0]
    A = np.cross(B, ax) * cote                                           # vers l'avant du Titan
    A = A * np.sign(A @ T.tourne(T.OEIL_A[None] * [1, cote, 1], T.OEIL_C[:1], T.echine())[0])
    r0, r1 = T.OEIL_R + .33, T.OEIL_R + .44                                # entre la cornée (+0,30) et la peau la plus proche (+0,59) : plus épaisse, elle crevait le coin de l'œil
    th = np.radians(np.linspace(-74, 74, 61))                            # le long de la fente
    a = r1 * np.sin(th)
    arc = lambda c: np.arcsin(np.clip(np.interp(a, g, T.FENTE[:, c]) / (r1 * np.cos(th)), -.97, .97))
    fh, fb = arc(0), arc(1)
    bord = fh + np.radians(2.5)
    if tete is not None:                                                 # un degré et demi au-dessus de ce qui se voit, adouci pour rester une courbe
        vu = ouverture(tete, C, ax, A, B, th)
        vu = np.where(vu > -5, vu + np.radians(1.5), bord)
        bord = np.maximum(bord, gaussian_filter1d(maximum_filter1d(np.maximum(bord, vu), 5), 1.5))
    ouvre = float((bord - fb).max() + np.radians(5))                     # de combien elle redescend pour disparaître
    ph = np.concatenate([[0], np.cumsum(np.r_[.02, .03, .05, np.linspace(.06, .09, 15)])])
    ph = ph / ph[-1] * np.radians(84)
    pli = .05 * np.sin(ph / np.radians(84) * 2 * np.pi * 7) * np.exp(-ph / .9) * (ph > .05)     # des plis fins, parallèles au bord
    def nappe(r, plis):
        phi = bord[None, :] - ph[:, None] - ouvre
        q = np.cos(th)[None, :, None] * (np.cos(phi)[..., None] * ax + np.sin(phi)[..., None] * B) + np.sin(th)[None, :, None] * A
        return q * (r + plis[:, None, None])
    dehors, dedans = nappe(r1, pli + .03 * np.exp(-(ph / .06) ** 2)), nappe(r0, 0 * ph)
    n, m = dehors.shape[:2]
    P = np.concatenate([dehors.reshape(-1, 3), dedans[:4].reshape(-1, 3)])
    i, j = np.mgrid[0:n - 1, 0:m - 1]
    q = (i * m + j).ravel()
    F = np.concatenate([np.stack([q, q + 1, q + m + 1], 1), np.stack([q, q + m + 1, q + m], 1)])
    o = n * m + np.arange(m - 1)                                         # la tranche du bord, puis un peu de l'envers
    t = np.arange(m - 1)
    F = np.concatenate([F, np.stack([t, o + 1, t + 1], 1), np.stack([t, o, o + 1], 1)])
    i, j = np.mgrid[0:3, 0:m - 1]
    q = (n * m + i * m + j).ravel()
    F = np.concatenate([F, np.stack([q, q + m + 1, q + 1], 1), np.stack([q, q + m, q + m + 1], 1)]).astype(np.int32)
    nn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if (nn[:2 * (n - 1) * (m - 1)] * P[F[:2 * (n - 1) * (m - 1)]].mean(1)).sum() < 0:
        F = F[:, ::-1].copy()
    dans = lambda w: T.vers_carte(w) - T.vers_carte(np.zeros((1, 3)))
    return dans(P), F, T.vers_carte(C[None])[0], T.normer(dans(A[None]))[0], ouvre, (B, ax, np.column_stack([np.tile(th, n + 4), np.r_[np.repeat(ph, m), np.repeat(ph[:4], m)]]))


PROMIS = np.array([-.73171, -.68162, 0]), np.radians(38.1)               # l'axe et l'angle que la scène d'arrivée a déjà dans ses clés : ils ne bougent plus


def tourner(P, axe, angle):
    return P * np.cos(angle) + np.cross(axe, P) * np.sin(angle) + np.outer(P @ axe, axe) * (1 - np.cos(angle))


def tenir(P, axe, angle, promis=PROMIS):
    """La même paupière fermée, mais ouverte par l'axe et l'angle promis : rend ses points une fois ouverte. Elle doit disparaître au moins aussi bas."""
    k, a = promis[0] / np.linalg.norm(promis[0]), promis[1]
    assert k @ axe > .97 and a >= angle, "la nouvelle fente demande une autre charnière : prévenir le fil des scènes (%.3f, %.1f degrés)" % (k @ axe, np.degrees(angle))
    return tourner(tourner(P, axe, angle), k, -a), k, a


def sens(P, axe, angle, vise):
    """Le signe de rotation qui fait monter la paupière."""
    return 1 if (tourner(P, axe, angle).mean(0) @ vise) > (tourner(P, axe, -angle).mean(0) @ vise) else -1


# ================================================================ la mousse
def mousse(z, z0, menton):
    """Une lame sur quelques-unes, élargie d'autant : à un kilomètre, la mèche garde sa masse."""
    lame = MO.lames_de(z)
    P, C, UV, Nv = z["P"].astype(float)[lame], z["C"][lame], np.zeros((len(z["P"]), 2)), np.zeros((len(z["P"]), 3))
    UV[z["T"].ravel()], Nv[z["T"].ravel()] = z["UV"].reshape(-1, 2), z["N"].reshape(-1, 3)
    h = T.depuis_carte(P.mean(1))
    bas = (h[:, 2] < T.CENTRE_TETE[2] - 3.5) & (h[:, 0] > -32)
    seule = cKDTree(z0["M"][np.unique(z0["F"])][::4]).query(P.mean(1), workers=T.FILS)[0] > np.where(h[:, 0] < -40, 5.0, 170.0)          # ce qui pend du rebord, absent d'ici
    q = np.flatnonzero(~seule & (h[:, 0] > -90) & (bas if menton else ~bas) & (pose(P.mean(1))[:, 2] > MER - 3) & (C[:, :, 3].max(1) > (.0 if menton else .10)))
    n = BUDGET["MousseMenton" if menton else "MousseNuque"]
    k = np.sort(np.random.default_rng(5).choice(q, min(n, len(q)), replace=False))
    m = P[k].mean(1, keepdims=True)
    bout = T.normer(P[k][:, 2] - P[k][:, :2].mean(1))[:, None]           # de l'attache à la pointe
    pend = PA.pas(.02, .25, C[k][:, 0, 3])[:, None, None]                # les longues mèches s'allongent surtout, le duvet couché s'élargit
    a = min(len(q) / len(k), 26.0)
    fl = a ** (.5 + .20 * pend)
    d = P[k] - m
    l = (d * bout).sum(2, keepdims=True) * bout
    G = m + l * fl + (d - l) * (a / fl)
    F = np.arange(3 * len(k), dtype=np.int32).reshape(-1, 3)
    i = lame[k].ravel()
    M, N = pose(G.reshape(-1, 3), T.normer(Nv[i]))
    return M, F, N[F], UV[i][F], C[k].reshape(-1, 4), "Mousse"


# ================================================================ le bord de carapace, sous le quai
CHEMIN = np.array([(-24, -37), (-58, -32), (-94, -30), (-117, -27.5), (-130, -20), (-140, -13.5), (-152, -13), (-163, -19), (-175, -27.5), (-192, -31), (-214, -32),
                   (-240, -28), (-264, -16), (-281, 5), (-291, 35), (-294, 72), (-289, 112), (-277, 152)], float)
PROFIL = np.array([(-17, 76.6), (-10, 77.0), (-4, 76.5), (-.8, 75.0), (1.2, 72.3), (1.5, 69.0), (.2, 65.0), (-4, 60.0), (-10, 56.5), (-17, 55.0)])


def bord(graine=29, pas_m=.55):
    rng = np.random.default_rng(graine)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(CHEMIN, axis=0), axis=1))]
    c = CubicSpline(l, CHEMIN)
    u = np.linspace(0, l[-1], 4000)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c(u), axis=0), axis=1))]
    s = np.arange(0, L[-1], pas_m)
    u = np.interp(s, L, u)
    p, d = c(u), c(u, 1)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    dehors = np.column_stack([-d[:, 1], d[:, 0]])
    lp = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PROFIL, axis=0), axis=1))]
    v = np.linspace(0, lp[-1], int(lp[-1] / pas_m))
    o, z = CubicSpline(lp, PROFIL)(v).T
    # les écussons du bord : joints en V, chacun bombé, un peu décalé, en dents de scie
    j = np.r_[-20, np.cumsum(rng.uniform(33, 49, 14)) - 20]
    e = np.searchsorted(j, s) - 1
    t = (s - j[e]) / (j[e + 1] - j[e])
    dj = np.minimum(s - j[e], j[e + 1] - s)
    face = PA.pas(4, 15, v) * PA.pas(lp[-1], lp[-1] - 9, v)
    libre = PA.pas(-188, -206, p[:, 0]) * PA.pas(120, 60, np.maximum(p[:, 1], 60)) + 0
    O = o[None] + (1.9 * (1 - (2 * t - 1) ** 4) - .6 + 1.5 * (t - .5) + rng.uniform(-.7, .7, 15)[e])[:, None] * (.25 + .75 * face)[None]
    Z = z[None] + (rng.uniform(-.25, .1, 15)[e] + 3.2 * libre * (1 - (2 * t - 1) ** 2) + 1.1 * libre)[:, None] * PA.pas(20, 6, v)[None]
    P = np.concatenate([p[:, None] + dehors[:, None] * O[..., None], Z[..., None]], 2)
    n, m = P.shape[:2]
    i, k = np.mgrid[0:n - 1, 0:m - 1]
    q = (i * m + k).ravel()
    F = np.concatenate([np.stack([q, q + 1, q + m + 1], 1), np.stack([q, q + m + 1, q + m], 1)]).astype(np.int32)
    P = P.reshape(-1, 3)
    N = T.normales(P, F)
    if (N[:, 2] * np.tile(PA.pas(8, 2, v), n)).sum() < 0:
        F = F[:, ::-1].copy()
        N = -N
    W = P / T.ECHELLE
    V_, S_, DJ = np.tile(v, n), np.repeat(s, m), np.repeat(dj, m)
    cerne = np.sin(2 * np.pi * (V_ / 2.3 + .55 * T.Fbm(W, T.ech3(5.0), 701, 3))) ** 2                      # lignes de croissance, parallèles au bord
    h = .55 * T.Fbm(W, T.ech3(2.4), 703, 4) + .20 * T.Fbm(W, T.ech3(.6), 705, 3) - .30 * cerne * np.clip(.4 + 1.4 * T.Fbm(W, T.ech3(3.5), 707, 2), 0, 1)
    eclat = PA.pas(.16, .30, T.Fbm(W, T.ech3(1.5), 709, 3)) * np.exp(-((V_ - 13.5) / 2.2) ** 2)           # le bord ébréché par les coques
    h = h - .9 * eclat - 2.1 * np.exp(-(DJ / .85) ** 2) + .35 * np.exp(-((DJ - 2.0) / .8) ** 2)
    P = P + N * h[:, None]
    N = T.normales(P, F)
    d_, a_ = T.voisinage(F, len(P))
    cr = T.creux_multi(P / T.ECHELLE, N, d_, a_, (2, 7, 22))
    cav = .6 * np.clip(cr[0] / .05, -.6, 1) + .7 * np.clip(cr[1] / .15, -.5, 1) + .5 * np.clip(cr[2] / .4, -.4, 1)
    expo = np.clip(.80 - .36 * cav, 0, 1)
    mous = PA.pas(.42, .80, N[:, 2] + .55 * T.Fbm(W, T.ech3(2.2), 711, 4) + .5 * np.exp(-(DJ / 1.6) ** 2)) * PA.pas(MER + .8, MER + 3.0, P[:, 2])
    mous *= 1 - np.repeat(PA.pas(-118, -126, p[:, 0]) * PA.pas(-168, -160, p[:, 0]), m)                   # rien ne pousse à l'ombre des planches
    col = np.clip(np.stack([expo, mous, .5 * PA.pas(.10, .35, T.Fbm(W, T.ech3(3.0), 713, 3)) * (1 - mous), .9 * (1 - mous)], 1), 0, 1).astype(np.float32)
    rang = np.minimum((S_ / (L[-1] / 3 + 1e-6)).astype(int), 2)          # trois bandes, l'une sous l'autre
    long, larg = L[-1] / 3, lp[-1]
    cote = max(long, 3 * (larg + 1.2))
    r = (s[:-1] + pas_m / 2)
    bande = np.minimum((r / long).astype(int), 2)
    fb = np.concatenate([np.repeat(bande, m - 1)] * 2)
    u_ = np.stack([(S_[F] - fb[:, None] * long) / cote, (V_[F] + fb[:, None] * (larg + 1.2) + .6) / cote], 2)
    goutte = [[*map(lambda x: round(float(x), 1), (*(p[q] + dehors[q] * 1.2), 74.2))] for q in np.searchsorted(s, j[(j > 2) & (j < L[-1] - 2)])]
    return P, F, N, np.clip(u_, 0, 1), col, cote, goutte


def cuire_bord(P, F, N, UV, col, metres, cote=2048):
    im, plein = PA.etaler(UV, np.concatenate([P[F], N[F], col[F]], 2), cote)
    a = im.reshape(-1, 10).astype(np.float64)
    Z = np.tile(np.float32([0, 0, 1, 0, 999, 0]), (len(a), 1))
    BC, h, rug, ao = H.patiner((a[:, :3] - [0, 0, MER]) * 2.6, T.normer(a[:, 3:6]), a[:, 6:], Z)           # vu à 50 m et non à un kilomètre : lichens et veines 2,6 fois plus fins
    gy, gx = np.gradient(h.reshape(cote, cote).astype(np.float64), metres / cote)
    nt = T.normer(np.stack([-gx.ravel(), -gy.ravel(), np.ones(len(a))], 1))                               # v descend dans l'image : convention DirectX
    o8 = lambda c: (np.clip(c, 0, 1).reshape(cote, cote, 3) * 255 + .5).astype(np.uint8)
    return o8(BC), o8(nt * .5 + .5), o8(np.stack([ao, rug, 0 * ao], 1))


# ================================================================ livraison
def principal(sortie: Path):
    sortie.mkdir(parents=True, exist_ok=True)
    z = np.load(D + "livre.npz")
    lots = {n: peau(n, p, z, sortie) for p, n in enumerate(("Tete", "Cou"))}
    e = np.load(D + "oeil.npz")
    P = e["P"].astype(float)
    n0 = np.zeros((len(P), 3))
    n0[e["T"].ravel()] = e["N"].reshape(-1, 3)
    o = reduire(*fendre(P, e["T"], n0, e["UV"].astype(float), np.tile(np.float32([1, 0, 0, 0]), (len(P), 1))), BUDGET["Yeux"])
    M, N = pose(o[0], o[2])
    lots["Yeux"] = (M, o[1], N[o[1]], o[3][o[1]], o[4], "Oeil")
    Q, F, c, axe, angle, (B, ax, coord) = paupiere(tete=lots["Tete"])
    g = np.radians(CAP - CARTE_CAP)
    R = np.array([[np.cos(g), -np.sin(g), 0], [np.sin(g), np.cos(g), 0], [0, 0, 1]])
    Q, axe = Q @ R.T, R @ axe
    angle *= sens(Q, axe, angle, (T.vers_carte(B[None]) - T.vers_carte(np.zeros((1, 3))))[0] @ R.T)
    Q, axe, angle = tenir(Q, axe, angle)
    c = pose(c[None])[0]
    uv = np.column_stack([.5 + coord[:, 0] / 3.2, .98 - coord[:, 1] / 1.6])
    lots["Paupiere"] = (Q, F, T.normales(Q, F)[F], uv[F], np.tile(np.float32([.85, 0, 0, 0]), (len(Q), 1)), "Paupiere")
    planche_paupiere(sortie)
    for nom, m in (("MousseMenton", True), ("MousseNuque", False)):
        lots[nom] = mousse(np.load(D + "mousse.npz"), z, m)
    P, F, N, UV, col, metres, gouttes = bord()
    for s, im in zip(("BC", "N", "ORM"), cuire_bord(P, F, N, UV, col, metres)):
        Image.fromarray(im).save(sortie / f"T_Oree_Arrivee_Bord_{s}.png")
    b = reduire(*fendre(P, F, N, UV, col), BUDGET["Bord"])
    Image.fromarray(relever((lambda f: (f[0], f[1], f[2], f[3]))(fendre(P, F, N, UV, col)), b[:4], sortie / "T_Oree_Arrivee_Bord_N.png")).save(sortie / "T_Oree_Arrivee_Bord_N.png")
    lots["Bord"] = (b[0], b[1], b[2][b[1]], b[3][b[1]], b[4], "Bord")
    for s in ("BC", "N", "ORM"):
        for nom in ("Mousse", "Oeil"):
            Image.open(f"{D}{nom}_{s}.png").save(sortie / f"T_Oree_Arrivee_{nom}_{s}.png")
    Image.open(D + "Oeil_eclat.png").save(sortie / "T_Oree_Arrivee_Oeil_E.png")
    fiches, total = [], 0
    for nom, (P, F, N, UV, C, cartes) in lots.items():
        plat = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) < 1e-5
        bon = ~plat
        bon[bon] = LI.sans_doubles(F[bon])
        F, N, UV = F[bon], N[bon], UV[bon]
        k, t = np.unique(F, return_inverse=True)
        f = sortie / f"SM_Oree_Arrivee_{nom}.fbx"
        mat = "M_AEL_ORE_" + {"Tete": "Peau", "Cou": "Peau", "Yeux": "Oeil", "Paupiere": "Peau", "Bord": "Carapace"}.get(nom, "Mousse")
        LO.ecrire_fbx(f, f.stem, P[k].astype(np.float32), t.reshape(-1, 3).astype(np.int32), N.astype(np.float32), UV.astype(np.float32), np.clip(C[k], 0, 1).astype(np.float32), [mat])
        fiches.append(LO.fiche(f, P[k], t.reshape(-1, 3), [mat], textures=f"T_Oree_Arrivee_{cartes}"))
        total += len(F)
        dire("%-14s %6d triangles" % (nom, len(F)))
        np.savez(f"{D}arrivee_{nom}.npz", P=P[k] + (c if nom == "Paupiere" else 0), T=t.reshape(-1, 3), N=N, UV=UV, C=C[k], cartes=np.array([str(sortie / f"T_Oree_Arrivee_{cartes}_{s}.png") for s in ("BC", "N", "ORM")]))
    (sortie / "arrivee.json").write_text(json.dumps({
        "titan": "Oree", "vue": "Arrivee", "repere": "celui du quai : mètres, x est, y nord, z haut, planches à 78, mer à 71,2", "triangles": total,
        "pose": "tout à l'origine, sans rotation ni échelle, sauf la paupière",
        "paupiere": {"lieu": [round(float(v), 3) for v in c], "axe": [round(float(v), 5) for v in axe], "ouverte_deg": 0.0, "fermee_deg": round(float(np.degrees(angle)), 2),
                     "sens": "règle de la main droite autour de l'axe, dans ce repère (x est, y nord, z haut)"},
        "oeil": {"centre": [round(float(v), 3) for v in c], "rayon_m": round(T.OEIL_R * T.ECHELLE, 1)},
        "eau_qui_tombe": {"pourquoi": "les joints entre les écailles du bord : l'eau s'y rassemble et tombe quand Oréa pose le pied", "points": gouttes},
        "fichiers": fiches + images(sortie)}, ensure_ascii=False, indent=1))
    print(total, "triangles")


def images(sortie: Path) -> list:
    """Les images, avec ce que l'importateur doit savoir de chacune."""
    fiches = []
    for f in sorted(sortie.glob("T_Oree_Arrivee_*.png")):
        with Image.open(f) as im:
            fiches.append({"fichier": f.name, "octets": f.stat().st_size, "sha256": LO.empreinte(f), "cote": im.size[0],
                           "srvb": f.stem.endswith("_BC"), "normale": f.stem.endswith("_N")})
    return fiches


def planche_paupiere(sortie, cote=512):
    """Une peau sombre et humide, plissée le long du bord."""
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float64) / cote
    Q = np.stack([u.ravel() * 60, v.ravel() * 30, 0 * u.ravel()], 1)
    n1, n2 = PA.nuage(Q, (9., 3., 1.), 4, 31).reshape(cote, cote), PA.nuage(Q, (2., 1., 1.), 3, 33).reshape(cote, cote)
    c = PA.teinte("#8A6A4E") * (1 + .30 * n1 + .16 * n2)[..., None] * (.55 + .45 * PA.pas(.0, .22, v))[..., None]
    h = .5 * np.sin(v * 2 * np.pi * 26 + 2.5 * n1) + .5 * n2
    gy, gx = np.gradient(h * 2.2)
    n = T.normer(np.stack([-gx.ravel(), -gy.ravel(), np.ones(cote * cote)], 1)).reshape(cote, cote, 3)
    o8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)
    for s, im in (("BC", c), ("N", n * .5 + .5), ("ORM", np.stack([.9 + 0 * u, .38 + .25 * PA.pas(.0, .3, v) + .05 * n1, 0 * u], 2))):
        Image.fromarray(o8(im)).save(sortie / f"T_Oree_Arrivee_Paupiere_{s}.png")


if __name__ == "__main__":
    principal(Path(sys.argv[1]))
