# SPDX-License-Identifier: GPL-3.0-or-later
# -*- coding: utf-8 -*-
"""
Primordial : tete et cou, yeux et pattes avant d'une tortue geante qui porte une cite.

Tout est calcule : volume implicite -> marching cubes -> relaxation -> traces sculptes -> plaques,
plis, craquelures, usure -> mousse -> couleurs de sommet -> FBX.
Aucune ressource exterieure, graine fixe : une seule commande refait toutes les pieces.

    python primordial.py tout                 toutes les pieces, les controles et les apercus
    python primordial.py tete --brouillon     un etage seul, en basse resolution

Repere du monde : metres, x vers l'est, y vers le nord, z vers le haut.
Repere canonique (la tete avant la pose) : x vers le bec, y vers le flanc gauche, z vers le haut,
origine au centre de la tete ; le cou y est droit, le long de -x.
"""
import os, sys, math, json, time, hashlib, argparse, ctypes, gc
FILS = int(os.environ.get("AELYRA_FILS", "2"))
for _v in ("OMP_NUM_THREADS", "NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, str(FILS))
import numpy as np
import numba as nb
from numba import njit, prange
from scipy.interpolate import PchipInterpolator, CubicSpline, BSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

nb.set_num_threads(FILS)
ICI = os.path.dirname(os.path.abspath(__file__))
GRAINE = 80027
JIT = dict(fastmath=True, cache=True)

_t0 = time.time()
try: ctypes.CDLL(None).mallopt(-3, 1 << 20)          # les grands tableaux sont rendus au systeme des qu'ils sont liberes
except (OSError, AttributeError): pass

def memoire():
    """memoire occupee en ce moment (Go), 0 si le systeme ne la donne pas"""
    try:
        with open("/proc/self/statm") as f: return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e9
    except OSError: return 0.0

# dessin dans une image : remplir un polygone, tracer un trait, mesurer une distance, flouter (PIL et scipy)
def _plein(p, k=4):
    from PIL import Image, ImageDraw
    im = Image.new("L", (1480, 1120)); q = [tuple(v) for v in np.asarray(p, float)]
    if k == 1: ImageDraw.Draw(im).polygon(q, fill=255); return np.asarray(im)
    im = im.resize((1480 * k, 1120 * k)); ImageDraw.Draw(im).polygon([(a * k, b * k) for a, b in q], fill=255)
    return np.asarray(im.resize((1480, 1120), Image.BOX))

def _loin(plein):
    from scipy.ndimage import distance_transform_edt
    return distance_transform_edt(plein).astype(np.float32)

def _flou(M, e):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(M, e, mode="nearest", truncate=3.0)

def dire(*a):
    """journal horodate, avec la memoire occupee"""
    print("[%6.1f s %4.1f Go]" % (time.time() - _t0, memoire()), *a, flush=True)

# =====================================================================================================
# 1. OUTILS NUMERIQUES
# =====================================================================================================
@njit(**JIT)
def pas(a, b, x):
    """marche lissee de a vers b"""
    t = (x - a) / (b - a)
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)

def Pas(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

@njit(**JIT)
def smin(a, b, k):
    """union lissee (rayon k)"""
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25

@njit(**JIT)
def smax(a, b, k):
    return -smin(-a, -b, k)

@njit(**JIT)
def lin2(T, j, x, x0, dx):
    """lecture lineaire de la colonne j d'une table reguliere"""
    u = (x - x0) / dx
    if u < 0: u = 0.0
    if u > T.shape[0] - 1.0001: u = T.shape[0] - 1.0001
    i = int(u); f = u - i
    return T[i, j] * (1 - f) + T[i + 1, j] * f

@njit(**JIT)
def _hache(i, j, k, g):
    h = (i * 374761393 + j * 668265263 + k * 2147483647 + g * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return h ^ (h >> 15)

@njit(**JIT)
def bruit(x, y, z, g):
    """bruit de gradient 3D (Perlin), environ dans [-1, 1]"""
    fx = np.floor(x); fy = np.floor(y); fz = np.floor(z)
    i = int(fx); j = int(fy); k = int(fz)
    x -= fx; y -= fy; z -= fz
    u = x * x * x * (x * (x * 6 - 15) + 10); v = y * y * y * (y * (y * 6 - 15) + 10); w = z * z * z * (z * (z * 6 - 15) + 10)
    s = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                h = _hache(i + a, j + b, k + c, g) & 15
                p = x - a; q = y - b; r = z - c
                A = p if h < 8 else q
                B = q if h < 4 else (p if (h == 12 or h == 14) else r)
                d = (A if (h & 1) == 0 else -A) + (B if (h & 2) == 0 else -B)
                s += d * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return s * 1.05

@njit(**JIT)
def fbm(x, y, z, g, octaves, lac, gain):
    s = 0.0; a = 1.0; n = 0.0
    for o in range(octaves):
        s += a * bruit(x, y, z, g + o * 17); n += a
        x = x * lac + 3.1; y = y * lac + 7.7; z = z * lac + 1.3; a *= gain
    return s / n

@njit(parallel=True, **JIT)
def Fbm(P, ech, g, octaves=4, lac=2.03, gain=0.5):
    """fbm vectorise ; ech = longueur d'onde (m), scalaire ou par axe"""
    R = np.empty(len(P), np.float32)
    for i in prange(len(P)):
        R[i] = fbm(P[i, 0] / ech[0], P[i, 1] / ech[1], P[i, 2] / ech[2], g, octaves, lac, gain)
    return R

@njit(parallel=True, **JIT)
def Crete(P, ech, g, octaves=4, lac=2.07, gain=0.5):
    """bruit a cretes : 1 sur la crete, 0 loin"""
    R = np.empty(len(P), np.float32)
    for i in prange(len(P)):
        x = P[i, 0] / ech[0]; y = P[i, 1] / ech[1]; z = P[i, 2] / ech[2]
        s = 0.0; a = 1.0; n = 0.0
        for o in range(octaves):
            b = 1 - abs(bruit(x, y, z, g + o * 31)) * 1.7
            b = max(b, 0.0); s += a * b * b; n += a
            x = x * lac + 5.1; y = y * lac + 2.7; z = z * lac + 9.3; a *= gain
        R[i] = s / n
    return R

def ech3(*a):
    a = (a * 3)[:3] if len(a) == 1 else a
    return np.array(a, float)

def normer(A):
    return A / np.maximum(np.linalg.norm(A, axis=1, keepdims=True), 1e-12)

# =====================================================================================================
# 2. POSE : COURBE PORTEUSE DU COU
# =====================================================================================================
# Le cou sort de la carapace vers l'ouest, se deporte un peu au nord, puis s'enroule vers le sud : la tete
# presente son flanc GAUCHE au quai et l'oeil y reste visible. Les coefficients viennent d'une recherche
# d'energie de flexion minimale sous contraintes ; ils sont figes ici pour que le resultat ne depende pas
# d'un optimiseur.
ECHELLE = 4.9                               # une unite de ce fichier vaut 4,9 m sur la carte : la tete fait 300 m
CENTRE_TETE = np.array([0.0, 0.0, 216.5 / 4.9])
RIGIDE = -32.0                              # au dela (x canonique plus grand) la tete est rigide
PAS_ECHINE = 0.5
ECHINE_X = (-215.0, 70.0)
FIN_COU = -104.0                            # le cou finit la, arrondi, loin sous la carapace
CAP_CARTE = math.radians(36.0)              # l'avant de la tete, au nord de l'est
TANGAGE = -1.3                              # degres : nez baisse. Le cou descend par ses sections, pas par la courbe : rien ne se replie sous la gorge
CAP_COU = (-16.0, -46.0, -82.0)             # degres : la racine du cou s'en va un peu vers le flanc gauche

def echine():
    """la courbe porteuse et son repere (avant, gauche, haut) : droite sous la tete, puis elle tourne un peu sous la carapace.
    x vers l'avant de la tete, y vers son flanc gauche, z au-dessus de la mer, en unites de 4,9 m"""
    x = np.arange(ECHINE_X[0], ECHINE_X[1] + PAS_ECHINE / 2, PAS_ECHINE)
    S = lambda a, b: (lambda t: t * t * t * (t * (6 * t - 15) + 10))(np.clip((x - a) / (b - a), 0, 1))
    p = np.radians(TANGAGE + 0 * x); h = np.radians(CAP_COU[0] * S(*CAP_COU[1:]))
    T = np.stack([np.cos(p) * np.cos(h), np.cos(p) * np.sin(h), np.sin(p)], 1)
    G = np.stack([-np.sin(h), np.cos(h), 0 * h], 1); U = np.cross(T, G)
    I = np.vstack([[0, 0, 0], np.cumsum((T[1:] + T[:-1]) * 0.5 * PAS_ECHINE, 0)])
    return dict(x=x, P=I - I[int(round(-ECHINE_X[0] / PAS_ECHINE))] + CENTRE_TETE, T=T, G=G, U=U)

def vers_carte(W):
    """unites de ce fichier -> carte d'Orea, en metres : x est, y nord, z au-dessus de la mer"""
    c, s = math.cos(CAP_CARTE), math.sin(CAP_CARTE)
    return np.stack([ECHELLE * (c * W[:, 0] - s * W[:, 1]) + 1298.5, ECHELLE * (s * W[:, 0] + c * W[:, 1]) + 289.0, ECHELLE * W[:, 2]], 1)

def depuis_carte(M):
    c, s = math.cos(CAP_CARTE), math.sin(CAP_CARTE); a, b = (M[:, 0] - 1298.5) / ECHELLE, (M[:, 1] - 289.0) / ECHELLE
    return np.stack([c * a + s * b, -s * a + c * b, M[:, 2] / ECHELLE], 1)


@njit(**JIT)
def deplie(px, py, pz, P, T, G, U, i0, i1):
    """monde -> canonique : pied de la perpendiculaire sur la courbe porteuse, entre les indices i0 et i1"""
    ds = 0.5; best = 1e18; bi = i0
    for i in range(i0, i1, 4):
        d = (px - P[i, 0]) ** 2 + (py - P[i, 1]) ** 2 + (pz - P[i, 2]) ** 2
        if d < best: best = d; bi = i
    for i in range(max(i0, bi - 4), min(i1, bi + 5)):
        d = (px - P[i, 0]) ** 2 + (py - P[i, 1]) ** 2 + (pz - P[i, 2]) ** 2
        if d < best: best = d; bi = i
    t = (px - P[bi, 0]) * T[bi, 0] + (py - P[bi, 1]) * T[bi, 1] + (pz - P[bi, 2]) * T[bi, 2]
    j = bi + 1 if t > 0 else bi - 1
    x = -215.0 + bi * ds
    if j < 0 or j >= P.shape[0]:            # au dela des extremites : prolongement droit
        x += t; u = 0.0; j = bi
    else:
        t2 = (px - P[j, 0]) * T[j, 0] + (py - P[j, 1]) * T[j, 1] + (pz - P[j, 2]) * T[j, 2]
        u = abs(t) / (abs(t) + abs(t2)) if t * t2 < 0 else min(abs(t) / ds, 1.0)
        x += (j - bi) * u * ds
    w = 1 - u
    ex = px - (P[bi, 0] * w + P[j, 0] * u) - (0.0 if j != bi else t * T[bi, 0])
    ey = py - (P[bi, 1] * w + P[j, 1] * u) - (0.0 if j != bi else t * T[bi, 1])
    ez = pz - (P[bi, 2] * w + P[j, 2] * u) - (0.0 if j != bi else t * T[bi, 2])
    y = ex * (G[bi, 0] * w + G[j, 0] * u) + ey * (G[bi, 1] * w + G[j, 1] * u) + ez * (G[bi, 2] * w + G[j, 2] * u)
    z = ex * (U[bi, 0] * w + U[j, 0] * u) + ey * (U[bi, 1] * w + U[j, 1] * u) + ez * (U[bi, 2] * w + U[j, 2] * u)
    return x, y, z

@njit(parallel=True, **JIT)
def Deplie(W, P, T, G, U):
    Q = np.empty_like(W); n = P.shape[0]
    for i in prange(len(W)):
        a, b, c = deplie(W[i, 0], W[i, 1], W[i, 2], P, T, G, U, 0, n)
        Q[i, 0] = a; Q[i, 1] = b; Q[i, 2] = c
    return Q

def _repere(E, x):
    u = (np.asarray(x) - ECHINE_X[0]) / PAS_ECHINE
    i = np.clip(np.floor(u).astype(int), 0, len(E["x"]) - 2); f = (u - i)[:, None]
    return [E[k][i] * (1 - f) + E[k][i + 1] * f for k in ("P", "T", "G", "U")]

def replie(Q, E):
    """canonique -> monde (positions)"""
    P, T, G, U = _repere(E, Q[:, 0])
    return P + G * Q[:, 1:2] + U * Q[:, 2:3]

def tourne(V, x, E, inverse=False):
    """vecteurs canonique -> monde a l'abscisse x (ou l'inverse)"""
    _, T, G, U = _repere(E, x)
    if inverse:
        return np.stack([(V * T).sum(1), (V * G).sum(1), (V * U).sum(1)], 1)
    return T * V[:, 0:1] + G * V[:, 1:2] + U * V[:, 2:3]

# =====================================================================================================
# 3. ANATOMIE : VOLUME IMPLICITE (repere canonique, symetrique en y)
# =====================================================================================================
X0, X1, DX = -230.0, 60.0, 0.25
_xs = np.arange(X0, X1 + DX / 2, DX)
# sections du corps : haut, bas, hauteur de la plus grande largeur, demi largeur, carrure haute et basse
SECTIONS = np.array([
    # x     haut   bas    zmax   larg  n haut n bas
    [-230, -2.0, -62.0, -24.0, 31.0, 2.00, 1.90],
    [-104, -0.5, -61.5, -23.0, 31.0, 2.00, 1.90],
    [-85.5, 2.6, -60.8, -20.0, 30.6, 2.00, 1.88],                 # quatre sections posees par la carte : rien ne doit s'en ecarter de plus de 3 m
    [-65.0, 7.4, -59.2, -15.5, 29.8, 2.05, 1.86],
    [-45.5, 11.6, -55.0, -11.3, 28.2, 2.10, 1.86],
    [-30,  15.2, -50.0,  -9.6, 27.9, 2.25, 2.02],                 # la gorge est pleine, comme sur l'image : 12 m de plus qu'a la tete du quai
    [-15,  19.0, -41.4,  -7.4, 25.9, 2.35, 2.12],
    [0,    21.4, -33.8,  -5.2, 23.1, 2.45, 2.18],
    [11,   23.0, -28.8,  -4.0, 20.6, 2.40, 2.22],
    [21,   22.2, -25.4,  -3.0, 18.7, 2.70, 2.30],
    [29,   21.4, -23.8,  -2.5, 17.2, 3.00, 2.45],
    [36,   20.6, -22.8,  -2.0, 16.4, 3.20, 2.55],
    [60,   19.8, -21.6,  -2.0, 15.8, 3.30, 2.55]], float)

def _table_corps():
    T = np.stack([PchipInterpolator(SECTIONS[:, 0], SECTIONS[:, j + 1])(_xs) for j in range(6)], 1)
    return gaussian_filter1d(T, 10, axis=0, mode="nearest")

# profil avant (ligne mediane) : abscisse du front selon la hauteur ; la pointe du bec est vers z = -12.5
_PF = np.array([[-40, 17], [-30, 23], [-27, 27.6], [-24.5, 33.6], [-22, 37.6], [-20, 39.8], [-17, 41.8], [-13, 42.8], [-9, 42.8], [-4, 41.9], [2, 39.5],
                [8, 38.2], [12.5, 36.2], [16, 35.7], [18.5, 34.5], [21, 30.5], [30, 19], [40, 14]], float)
# carrure du front vu de dessus : pointe ronde en bas (2,6), face presque plate a hauteur des narines (4,4)
_CF = np.array([[-40, 2.5], [-12, 2.5], [-6, 2.6], [-2, 3.0], [2, 3.8], [6, 4.4], [40, 4.4]], float)
_zf = np.arange(-40, 40.01, 0.25)
TAB_FRONT = np.stack([gaussian_filter1d(PchipInterpolator(T_[:, 0], T_[:, 1])(_zf), 4, mode="nearest") for T_ in (_PF, _CF)], 1)

# --- bouche : hauteur de la fente selon l'angle autour du pivot (10, 0), 0 = devant, 90 = flanc
PIVOT = 10.0
_um = np.arange(0, 180.01, 0.5)
_LB = np.array([[0, -13.4], [2, -13.1], [3.5, -12.0], [5, -9.6], [6.5, -6.7], [8, -4.3], [9.5, -2.8], [11.5, -1.95], [14, -1.65], [17, -1.45], [20, -0.95], [23.5, -0.45], [27, -0.75],
                [30, -1.35], [34.5, -2.6], [42, -4.15], [48.4, -5.3], [55.7, -6.4], [69, -8.45], [77, -9.35], [87, -10.6], [96, -11.75], [104.7, -12.85],
                [113, -13.55], [118, -13.9], [124, -15.2], [140, -15.4], [180, -15.4]], float)

def _table_bouche(corps_T):
    zb = gaussian_filter1d(PchipInterpolator(_LB[:, 0], _LB[:, 1])(_um), 3, mode="nearest")
    # rayon du contour de la tete a la hauteur de la bouche
    ray = np.empty(len(_um))
    for i, u in enumerate(np.radians(_um)):
        a, b = 5.0, 45.0
        for _ in range(40):
            m = 0.5 * (a + b)
            if corps(PIVOT + m * math.cos(u), m * math.sin(u), zb[i], corps_T, TAB_FRONT) < 0: a = m
            else: b = m
        ray[i] = a
    pente = np.gradient(zb, np.radians(_um)) / ray
    cosb = gaussian_filter1d(1 / np.sqrt(1 + pente ** 2), 3, mode="nearest")
    I = lambda xs, ys, l=5: gaussian_filter1d(np.interp(_um, xs, ys), l, mode="nearest")
    # bord bas de la mandibule, releve sur l'image ; bande = distance de la fente a ce bord, qui tombe a xi = 1,2
    zl = PchipInterpolator([0, 6, 12, 19.4, 24.6, 29.8, 35.2, 41.4, 48.3, 56.4, 65.8, 76.7, 87.4, 93.5, 101, 108, 114, 119.5, 124.6, 129.5, 134, 140, 180],
                           [-21.5, -18.2, -15.4, -13.7, -13.1, -12.95, -13.25, -13.95, -14.9, -15.9, -16.85, -17.8, -18.7, -19.3, -20.05, -20.75, -21.3, -21.75, -21.95, -21.9, -21.6, -21.2, -21.0])(_um)
    bande = gaussian_filter1d(np.maximum((zb - zl) * cosb / 1.2, 4.5), 4, mode="nearest")
    ventre = I([0, 8, 16, 28, 50, 90, 112, 135, 180], [0.60, 0.60, 0.75, 1.1, 1.7, 1.9, 1.5, 0.3, 0])         # saillie de la mandibule
    levre = I([0, 6, 14, 30, 60, 90, 118, 128, 180], [1.00, 0.85, 0.58, 0.74, 0.95, 1.0, 0.7, 0, 0])         # surplomb de la levre haute
    fente = I([0, 6, 15, 30, 90, 108, 117, 120, 121, 180], [0.11, 0.12, 0.13, 0.13, 0.13, 0.12, 0.08, -0.2, -0.4, -1], 2)      # demi ouverture : deux mailles au moins
    return np.stack([zb, cosb, bande, ventre, levre, fente, ray], 1)

def _capsules(pts, k, n=14):
    """chaine de capsules le long d'une spline de points (x, y, z, rayon)"""
    pts = np.array(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :3], axis=0), axis=1))]
    q = CubicSpline(s, pts)(np.linspace(0, s[-1], n))
    return np.array([list(q[i]) + list(q[i + 1]) + [k] for i in range(n - 1)])

ARCADE = _capsules([[22, 11.4, 12.2, 1.2], [17, 15.2, 13.5, 2.4], [9.5, 18.9, 14.3, 3.3], [1, 20.9, 12.5, 3.2],
                    [-8, 21.2, 9.6, 2.4], [-18, 20.4, 6.4, 0.8]], 4.0)
MACHOIRE = _capsules([[27, 11.0, -11.4, 0.4], [18, 13.6, -14.0, 1.2], [9, 17.0, -17.2, 1.8], [0, 19.8, -19.4, 2.4], [-8, 21.4, -19.8, 3.0], [-15, 22.2, -18.0, 3.2], [-20, 22.8, -13.6, 2.9],
                      [-22.6, 22.6, -8, 2.0], [-23.5, 21.6, -2, 0.8]], 4.5)
# ellipsoides : centre, rayons, tangage et lacet (degres), rayon de fusion
MASSES = np.array([
    [-6, 18.0, -3.0, 17, 6.6, 10.5, 0, 0, 6.0],      # joue
    [7, 17.9, -7.8, 12.5, 4.0, 4.4, 25, 0, 2.6],     # bourrelet arriere de la levre superieure
    [28.4, 7.8, 12.4, 6.4, 5.4, 5.2, 0, 0, 4.0],     # gonflement des narines
], float)

# --- oeil : centre, rayon du globe, epaisseur des paupieres, reperes (axe, horizontal, vertical)
OEIL_C = np.array([9.7, 12.6, 9.2]); OEIL_R = 6.6; PAUPIERE = 0.85
_az = math.radians(9.0)
OEIL_N = normer(np.array([[math.sin(_az), math.cos(_az), 0.02]]))[0]
OEIL_A = np.array([math.cos(_az), -math.sin(_az), 0.0])                      # vers l'avant
OEIL_B = np.cross(OEIL_A, OEIL_N); OEIL_B *= np.sign(OEIL_B[2])              # vers le haut
_pa = np.arange(-9, 9.01, 0.1)
# bords de l'ouverture, releves sur l'image et ramenes dans le plan de l'oeil (avant, haut) : paupiere haute presque droite, iris d'un coin a l'autre
_FH = np.array([[-9, -4.6], [-5.2, -1.15], [-3.95, -0.30], [-3.0, 0.30], [-2.0, 0.66], [-1.0, 0.82], [0.0, 0.86], [1.0, 0.80], [2.0, 0.58], [2.8, 0.20], [3.5, -0.48], [4.3, -1.62], [5.2, -2.25], [6.0, -2.7], [9, -4.2]])
_FB = np.array([[-9, 2.6], [-5.2, 0.55], [-3.95, -0.30], [-3.2, -0.92], [-2.4, -1.50], [-1.2, -2.15], [0.0, -2.48], [1.2, -2.60], [2.6, -2.44], [3.5, -2.20], [4.3, -1.98], [5.2, -2.02], [6.0, -1.9], [9, -0.4]])
FENTE = np.stack([gaussian_filter1d(PchipInterpolator(T_[:, 0], T_[:, 1])(_pa), 2) for T_ in (_FH, _FB)], 1)
OEIL_P = np.concatenate([OEIL_C, [OEIL_R, PAUPIERE], OEIL_N, OEIL_A, OEIL_B])
# --- narines : par cote, deux capsules (ouverture oblique, puis fond) ; la droite est un peu plus pres du milieu
NARINE = np.array([[35.9, 9.8, 10.7, 0.55], [33.7, 12.4, 13.5, 1.05], [34.7, 11.3, 12.5, 0.95], [30.4, 7.6, 11.0, 1.0],
                   [36.2, 7.6, 11.3, 0.55], [35.6, 8.9, 13.7, 1.00], [35.9, 8.3, 12.6, 0.95], [31.0, 6.0, 11.0, 1.0]])
# --- concretion ancienne sur l'arete droite du bec (sur l'image, c'est elle qui dessine le bord bossele du nez) : x, y, z, rayon
CROUTE = np.array([[32.6, -12.6, 16.2, 1.2], [33.6, -13.4, 14.5, 1.6], [34.6, -14.0, 11.4, 2.3], [34.7, -14.2, 9.2, 1.4], [35.3, -14.1, 7.1, 0.9], [35.8, -14.0, 4.9, 1.8], [36.2, -13.8, 2.8, 1.3],
                   [36.5, -13.6, 0.8, 1.3]])
CROUTE[:, 3] *= .62                                                       # discrète : un bord usé, pas un chapelet de bosses

@njit(**JIT)
def capsule(x, y, z, ax, ay, az, ra, bx, by, bz, rb):
    dx = bx - ax; dy = by - ay; dz = bz - az
    t = ((x - ax) * dx + (y - ay) * dy + (z - az) * dz) / (dx * dx + dy * dy + dz * dz + 1e-9)
    t = min(max(t, 0.0), 1.0)
    return np.sqrt((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2 + (z - az - t * dz) ** 2) - (ra + t * (rb - ra))

@njit(**JIT)
def capsules(x, y, z, C):
    d = 1e9
    for i in range(C.shape[0]):
        d = min(d, capsule(x, y, z, C[i, 0], C[i, 1], C[i, 2], C[i, 3], C[i, 4], C[i, 5], C[i, 6], C[i, 7]))
    return d

@njit(**JIT)
def ongles(x, y, z, O):
    """ongles courts et larges : demi ellipsoides courbes vers le sol, plus plats dessous.
    colonnes : base x, y, z, direction x, y, longueur, demi largeur, demi hauteur, hauteur de l'axe a la pointe"""
    d = 1e9
    for i in range(O.shape[0]):
        px = x - O[i, 0]; py = y - O[i, 1]; s = (px * O[i, 3] + py * O[i, 4]) / O[i, 5]; w = O[i, 6]
        v = z - O[i, 2] - (O[i, 8] - O[i, 2]) * max(s, 0.0) ** 2; h = O[i, 7] * (1.0 if v > 0 else 0.75)
        a = s; b = (py * O[i, 3] - px * O[i, 4]) / w; c = v / h
        k0 = np.sqrt(a * a + b * b + c * c); k1 = np.sqrt((a / O[i, 5]) ** 2 + (b / w) ** 2 + (c / h) ** 2) + 1e-9; d = min(d, k0 * (k0 - 1.0) / k1)
    return d

@njit(**JIT)
def ellipsoide(x, y, z, E, i):
    px = x - E[i, 0]; py = y - E[i, 1]; pz = z - E[i, 2]
    a = np.radians(E[i, 6]); b = np.radians(E[i, 7])
    c = np.cos(b); s = np.sin(b); qx = c * px + s * py; qy = -s * px + c * py
    c = np.cos(a); s = np.sin(a); rx = c * qx + s * pz; rz = -s * qx + c * pz
    k0 = np.sqrt((rx / E[i, 3]) ** 2 + (qy / E[i, 4]) ** 2 + (rz / E[i, 5]) ** 2)
    k1 = np.sqrt((rx / E[i, 3] ** 2) ** 2 + (qy / E[i, 4] ** 2) ** 2 + (rz / E[i, 5] ** 2) ** 2) + 1e-9
    return k0 * (k0 - 1.0) / k1

@njit(**JIT)
def corps(x, y, z, T, TF):
    """fut principal : crane, gorge et cou d'un seul tenant"""
    zm = lin2(T, 2, x, X0, DX); w = lin2(T, 3, x, X0, DX); dz = z - zm
    if dz > 0: h = lin2(T, 0, x, X0, DX) - zm; n = lin2(T, 4, x, X0, DX)
    else: h = zm - lin2(T, 1, x, X0, DX); n = lin2(T, 5, x, X0, DX)
    v = ((abs(y) / w) ** n + (abs(dz) / h) ** n) ** (1.0 / n); r = min(w, h)
    if x > 14.0:
        xf = max(lin2(TF, 0, z, -40.0, 0.25), 19.0); c = lin2(TF, 1, z, -40.0, 0.25); t = (x - 14.0) / (xf - 14.0); q = pas(14.0, 26.0, x)
        v = (v ** c + t ** c) ** (1.0 / c); r = r * (1 - q) + min(r, xf - 14.0) * q
    return (v - 1.0) * r

@njit(**JIT)
def tete(x, y, z, T, TF, TB, ARC, MAC, MAS, OE, FE, NA, CR):
    """distance approchee a la surface de la tete et du cou (negatif dedans)"""
    ay = abs(y)
    f = corps(x, ay, z, T, TF)
    if x < -85.0: f = smax(f, -104.0 - x, 5.0)                           # le bout du cou, ferme sous la carapace (FIN_COU)
    if f > 13.0: return f - 5.0
    if f < -14.0: return f
    delta = 100.0; u = 180.0; devant = x > -26.0
    if devant:
        rho = np.sqrt((x - PIVOT) ** 2 + ay * ay); u = np.degrees(np.arctan2(ay, x - PIVOT))
        delta = (z - lin2(TB, 0, u, 0.0, 0.5)) * lin2(TB, 1, u, 0.0, 0.5)
        q = pas(0.60, 0.86, rho / lin2(TB, 6, u, 0.0, 0.5))          # seulement sur le pourtour, pas dessous
        b = lin2(TB, 2, u, 0.0, 0.5); xi = -delta / b; t = lin2(TB, 3, u, 0.0, 0.5); w = pas(-0.22, 0.22, delta)
        f -= q * w * lin2(TB, 4, u, 0.0, 0.5) * np.exp(-(delta / 2.6) ** 2)
        pres = min(t, lin2(TB, 4, u, 0.0, 0.5) * (0.35 + 0.47 * pas(10.0, 28.0, u)))     # au ras de la fente, la levre basse affleure presque la haute
        f -= q * (1.0 - w) * ((pres * pas(0.02, 0.30, -delta) + (t - pres) * pas(-0.02, 0.36, xi)) * (1.0 - pas(0.82, 1.10, xi)) - 0.08 * t * np.exp(-(delta / 0.35) ** 2)) * pas(-26.0, -18.0, x)
        # la gorge rentre sous le bord de la machoire : marche nette en haut, puis raccord doux vers le bas
        s = pas(0.98, 1.20, xi) * np.exp(-(max(xi - 1.20, 0.0) / 0.62) ** 1.6)
        f += 1.35 * s * pas(0.30, 0.60, rho / lin2(TB, 6, u, 0.0, 0.5)) * pas(10.0, 34.0, u) * (1.0 - pas(122.0, 142.0, u)) * pas(-26.0, -18.0, x)
    f = smin(f, ellipsoide(x, ay, z, MAS, 0), MAS[0, 8])
    f = smin(f, ellipsoide(x, ay, z, MAS, 1), MAS[1, 8])
    f = smin(f, ellipsoide(x, ay, z, MAS, 2), MAS[2, 8])
    if -34.0 < x < 38.0:
        f = smin(f, capsules(x, ay, z, MAC), MAC[0, 8])
        f = smin(f, capsules(x, ay, z, ARC), ARC[0, 8])
    # orbite, paupieres, fente palpebrale, loge du globe
    dx = x - OE[0]; dy = ay - OE[1]; dz = z - OE[2]; r = np.sqrt(dx * dx + dy * dy + dz * dz)
    if r < 24.0:
        n = dx * OE[5] + dy * OE[6] + dz * OE[7]; a = dx * OE[8] + dy * OE[9] + dz * OE[10]; b = dx * OE[11] + dy * OE[12] + dz * OE[13]
        R = OE[3]
        k0 = np.sqrt(((a - 0.5) / 8.0) ** 2 + ((b + 0.5) / (2.55 if b > -0.5 else 4.9)) ** 2 + ((n - R - 2.0) / 3.0) ** 2)
        f = smax(f, -(k0 - 1.0) * 3.1, 1.8)
        h = lin2(FE, 0, a, -9.0, 0.1); l = lin2(FE, 1, a, -9.0, 0.1)
        fente = max(max(b - h, l - b) * 0.85, -n)
        ourlet = 0.34 * np.exp(-((fente - 0.42) / 0.36) ** 2)                            # bord de paupiere, epais et rond
        f = smin(f, r - (R + OE[4] + ourlet + 0.45 * pas(-0.6, 1.4, b)), 1.0)               # paupiere haute plus lourde
        f = smax(f, -fente, 0.34)
        f = smax(f, -(r - (R + 0.10)), 0.15)
    # narine et son ourlet
    if x > 25.0 and y < -4.0 and z > -4.0:
        for i in range(CR.shape[0]): f = smin(f, np.sqrt((x - CR[i, 0]) ** 2 + (y - CR[i, 1]) ** 2 + (z - CR[i, 2]) ** 2) - CR[i, 3], 1.1)
    if x > 25.0 and z > 4.0:
        j = 4 if y < 0 else 0
        d = capsule(x, ay, z, NA[j, 0], NA[j, 1], NA[j, 2], NA[j, 3], NA[j + 1, 0], NA[j + 1, 1], NA[j + 1, 2], NA[j + 1, 3])
        d = smin(d, capsule(x, ay, z, NA[j + 2, 0], NA[j + 2, 1], NA[j + 2, 2], NA[j + 2, 3], NA[j + 3, 0], NA[j + 3, 1], NA[j + 3, 2], NA[j + 3, 3]), 1.0)
        f -= 0.80 * np.exp(-((d - 0.80) / 0.8) ** 2)
        f = smax(f, -d, 0.6)
    if devant:                                                        # fente de la bouche, profonde de 3,2 m
        g = lin2(TB, 5, u, 0.0, 0.5)
        e = pas(10.0, 38.0, u)                                       # au bout du bec, une simple ligne
        f = smax(f, -max(abs(delta) - g, -(f + 0.7 + 1.2 * e)), 0.20 + 0.14 * e)
    return f

@njit(**JIT)
def patte(x, y, z, T, DOI, ONG, MAS):
    """patte avant : fut par tranches horizontales, coude, doigts et ongles ; semelle a plat sur z = 0"""
    y = y * MAS[0, 0]                                                 # +1 patte droite, -1 patte gauche
    if z < -6.0: return -z
    cx = lin2(T, 0, z, -4.0, 0.25); cy = lin2(T, 1, z, -4.0, 0.25); a = lin2(T, 2, z, -4.0, 0.25); b = lin2(T, 3, z, -4.0, 0.25); n = lin2(T, 4, z, -4.0, 0.25)
    dx = x - cx; dy = y - cy; f = ((abs(dx / a) ** n + abs(dy / b) ** n) ** (1.0 / n) - 1.0) * min(a, b) * 0.92
    if f > 16.0: return f - 6.0
    f = smin(f, ellipsoide(x, y, z, MAS, 1), 5.0); f = smin(f, ellipsoide(x, y, z, MAS, 2), 5.0)
    if z < 16.0:
        for i in range(DOI.shape[0]): f = smin(f, capsule(x, y, z, DOI[i, 0], DOI[i, 1], DOI[i, 2], DOI[i, 3], DOI[i, 4], DOI[i, 5], DOI[i, 6], DOI[i, 7]), 2.4)
        f = smin(f, ongles(x, y, z, ONG), 0.45)
    f = smax(f, -z, 0.7); return smax(f, z - T[-1, 5], 1.5)

def anatomie():
    T = _table_corps()
    return (T, TAB_FRONT, _table_bouche(T), ARCADE, MACHOIRE, MASSES, OEIL_P, FENTE, NARINE, CROUTE)

@njit(**JIT)
def tete_monde(px, py, pz, i0, i1, P, TT, G, U, T, TF, TB, ARC, MAC, MAS, OE, FE, NA, CR):
    """champ dans le monde ; une echine d'un seul rang signale une patte (voir section 12)"""
    if i1 - i0 < 2: return patte(px, py, pz, T, ARC, MAC, MAS)
    x, y, z = deplie(px, py, pz, P, TT, G, U, i0, i1)
    return tete(x, y, z, T, TF, TB, ARC, MAC, MAS, OE, FE, NA, CR)

# =====================================================================================================
# 4. MAILLAGE : grille creuse, marching cubes, relaxation, subdivision
# =====================================================================================================
@njit(parallel=True, **JIT)
def _grille(o, h, n, cote, A):
    """echantillonne le champ par blocs ; les blocs loin de la surface recoivent la valeur de leur centre"""
    nx, ny, nz = n; Gd = np.empty((nx, ny, nz), np.float32)
    bx = (nx + cote - 1) // cote; by = (ny + cote - 1) // cote; bz = (nz + cote - 1) // cote
    marge = cote * h * 0.87 * 1.9 + 2.0
    for b in prange(bx * by):
        i = b // by; j = b % by
        for k in range(bz):
            c = tete_monde(o[0] + (i + 0.5) * cote * h, o[1] + (j + 0.5) * cote * h, o[2] + (k + 0.5) * cote * h, 0, A[0].shape[0], *A)
            loin = abs(c) > marge
            for ii in range(i * cote, min((i + 1) * cote, nx)):
                for jj in range(j * cote, min((j + 1) * cote, ny)):
                    for kk in range(k * cote, min((k + 1) * cote, nz)):
                        Gd[ii, jj, kk] = c if loin else tete_monde(o[0] + ii * h, o[1] + jj * h, o[2] + kk * h, 0, A[0].shape[0], *A)
    return Gd

@njit(parallel=True, **JIT)
def _projette(V, A, tours, eps):
    """ramene les sommets sur la surface (Newton) et renvoie la normale du champ"""
    N = np.empty_like(V); n = A[0].shape[0]
    for i in prange(len(V)):
        x = V[i, 0]; y = V[i, 1]; z = V[i, 2]
        for t in range(tours + 1):
            gx = tete_monde(x + eps, y, z, 0, n, *A) - tete_monde(x - eps, y, z, 0, n, *A)
            gy = tete_monde(x, y + eps, z, 0, n, *A) - tete_monde(x, y - eps, z, 0, n, *A)
            gz = tete_monde(x, y, z + eps, 0, n, *A) - tete_monde(x, y, z - eps, 0, n, *A)
            g = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9
            if t == tours: break
            f = tete_monde(x, y, z, 0, n, *A); s = -f / (g / (2 * eps))
            s = min(max(s, -0.35), 0.35)
            x += s * gx / g; y += s * gy / g; z += s * gz / g
        V[i, 0] = x; V[i, 1] = y; V[i, 2] = z; N[i, 0] = gx / g; N[i, 1] = gy / g; N[i, 2] = gz / g
    return N

@njit(**JIT)
def voisinage(F, nv):
    """listes d'adjacence compactes (sommet -> sommets voisins, avec doublons)"""
    d = np.zeros(nv + 1, np.int64)
    for f in F:
        d[f[0] + 1] += 2; d[f[1] + 1] += 2; d[f[2] + 1] += 2
    for i in range(nv): d[i + 1] += d[i]
    p = d[:-1].copy(); a = np.empty(d[-1], np.int32)
    for f in F:
        for k in range(3):
            v = f[k]; a[p[v]] = f[(k + 1) % 3]; a[p[v] + 1] = f[(k + 2) % 3]; p[v] += 2
    return d, a

@njit(parallel=True, **JIT)
def lissage(X, d, a, lam, n):
    """lissage laplacien d'un champ (n x k) defini aux sommets"""
    for _ in range(n):
        Y = X.copy()
        for i in prange(len(X)):
            m = d[i + 1] - d[i]
            if m == 0: continue
            for c in range(X.shape[1]):
                s = 0.0
                for j in range(d[i], d[i + 1]): s += Y[a[j], c]
                X[i, c] = Y[i, c] + lam * (s / m - Y[i, c])
    return X

@njit(parallel=True, **JIT)
def _relache(V, N, d, a, fige, lam):
    """lissage tangentiel : regularise les triangles sans bouger la surface"""
    W = V.copy()
    for i in prange(len(V)):
        m = d[i + 1] - d[i]
        if m == 0 or fige[i]: continue
        s0 = 0.0; s1 = 0.0; s2 = 0.0
        for j in range(d[i], d[i + 1]): s0 += W[a[j], 0]; s1 += W[a[j], 1]; s2 += W[a[j], 2]
        e0 = s0 / m - W[i, 0]; e1 = s1 / m - W[i, 1]; e2 = s2 / m - W[i, 2]
        p = e0 * N[i, 0] + e1 * N[i, 1] + e2 * N[i, 2]
        V[i, 0] = W[i, 0] + lam * (e0 - p * N[i, 0]); V[i, 1] = W[i, 1] + lam * (e1 - p * N[i, 1]); V[i, 2] = W[i, 2] + lam * (e2 - p * N[i, 2])

@njit(**JIT)
def normales(V, F):
    N = np.zeros((len(V), 3))
    for f in F:
        a = V[f[0]]; b = V[f[1]]; c = V[f[2]]
        ux = b[0] - a[0]; uy = b[1] - a[1]; uz = b[2] - a[2]; vx = c[0] - a[0]; vy = c[1] - a[1]; vz = c[2] - a[2]
        n0 = uy * vz - uz * vy; n1 = uz * vx - ux * vz; n2 = ux * vy - uy * vx
        for k in range(3): N[f[k], 0] += n0; N[f[k], 1] += n1; N[f[k], 2] += n2
    for i in range(len(V)):
        g = np.sqrt(N[i, 0] ** 2 + N[i, 1] ** 2 + N[i, 2] ** 2) + 1e-20
        N[i, 0] /= g; N[i, 1] /= g; N[i, 2] /= g
    return N

@njit(parallel=True, **JIT)
def _envers(W, F, M, seuil):
    """triangles qui tournent le dos a la surface moyenne"""
    r = np.zeros(len(F), np.bool_)
    for i in prange(len(F)):
        a, b, c = F[i, 0], F[i, 1], F[i, 2]; g = np.cross(W[b] - W[a], W[c] - W[a]); m = M[a] + M[b] + M[c]
        r[i] = g[0] * m[0] + g[1] * m[1] + g[2] * m[2] < seuil * np.sqrt((g ** 2).sum() * (m ** 2).sum())
    return r

@njit(parallel=True, **JIT)
def _detend(W, d, a, sel, n):
    """lissage laplacien limite aux sommets choisis"""
    for _ in range(n):
        Y = W.copy()
        for i in prange(len(W)):
            m = d[i + 1] - d[i]
            if m == 0 or not sel[i]: continue
            for c in range(3):
                t = 0.0
                for j in range(d[i], d[i + 1]): t += Y[a[j], c]
                W[i, c] = 0.35 * Y[i, c] + 0.65 * t / m

def deplisse(W, F, d, a, tours=14):
    """defait les petits replis nes des deplacements : les sommets des triangles retournes sont detendus, de proche en proche"""
    n0 = 0
    for t in range(tours):
        k = _envers(W, F, lissage(normales(W, F), d, a, 0.6, 2), 0.05); n0 = n0 or int(k.sum())
        if k.sum() < 20: break
        sel = np.zeros((len(W), 1)); sel[F[k].ravel()] = 1; sel = lissage(sel, d, a, 0.6, 1 + (t > 5))[:, 0] > 0; _detend(W, d, a, sel, 3)
    dire("  replis : %d triangles retournes, %d apres reprise" % (n0, int(k.sum()))); return W

def subdivise(V, F, choix, attributs=()):
    """decoupe en 4 les triangles choisis, referme sans fissure (1 -> 2, 3 ou 4 selon les aretes coupees)"""
    F = np.asarray(F, np.int64); nv = len(V)
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); cle = E[:, 0] * nv + E[:, 1]
    uq, inv = np.unique(cle, return_inverse=True); inv = inv.reshape(3, -1).T
    coupe = np.zeros(len(uq), bool); coupe[inv[choix].ravel()] = True
    num = np.full(len(uq), -1, np.int64); num[coupe] = nv + np.arange(coupe.sum())
    a, b = uq[coupe] // nv, uq[coupe] % nv
    milieux = lambda X: np.concatenate([X, 0.5 * (X[a] + X[b])]).astype(X.dtype)
    m = num[inv]; c = m >= 0; n = c.sum(1); out = [F[n == 0]]
    G, M = F[n == 3], m[n == 3]
    out += [np.stack([G[:, 0], M[:, 0], M[:, 2]], 1), np.stack([M[:, 0], G[:, 1], M[:, 1]], 1), np.stack([M[:, 2], M[:, 1], G[:, 2]], 1), M]
    for k in range(3):
        s = (n == 1) & c[:, k]; G, M = F[s], m[s, k]; i, j, l = k, (k + 1) % 3, (k + 2) % 3
        out += [np.stack([G[:, i], M, G[:, l]], 1), np.stack([M, G[:, j], G[:, l]], 1)]
        s = (n == 2) & ~c[:, k]; G = F[s]; p, q = m[s, j], m[s, l]            # arete k intacte
        out += [np.stack([p, G[:, l], q], 1), np.stack([G[:, i], G[:, j], p], 1), np.stack([G[:, i], p, q], 1)]
    return milieux(V), np.concatenate(out).astype(np.int32), [milieux(X) for X in attributs]

def composante_principale(V, F):
    """ne garde que la plus grande piece connexe et retire les sommets orphelins"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    nv = len(V); r = np.concatenate([F[:, 0], F[:, 1]]); c = np.concatenate([F[:, 1], F[:, 2]])
    n, l = connected_components(coo_matrix((np.ones(len(r), np.int8), (r, c)), (nv, nv)), directed=False)
    if n > 1: F = F[l[F[:, 0]] == np.argmax(np.bincount(l[F[:, 0]]))]
    return compacte(V, F)[:2] + (n,)

def compacte(V, F, *attr):
    u = np.zeros(len(V), bool); u[F.ravel()] = True; idx = np.cumsum(u) - 1
    return (V[u], idx[F].astype(np.int32)) + tuple(a[u] for a in attr)

def maille_base(E, brouillon=False):
    """surface lisse de la tete et du cou, deja posee dans le monde, triangles reguliers"""
    return maille((E["P"], E["T"], E["G"], E["U"]) + anatomie(), [-112.0, -44.0, -20.0], [47.0, 58.0, 76.0], 0.5 if brouillon else 0.26)

def maille(A, lo, hi, h):
    """isosurface du champ A dans la boite lo..hi, au pas h"""
    from skimage.measure import marching_cubes
    lo = np.array(lo, float); hi = np.array(hi, float)
    n = tuple(int(v) for v in np.ceil((hi - lo) / h))
    Gd = _grille(lo, h, n, 8, A); dire("grille", Gd.shape)
    V, F, _, _ = marching_cubes(Gd, 0.0, spacing=(h, h, h)); del Gd
    V = V.astype(np.float64) + lo; F = F.astype(np.int32)
    V, F, nc = composante_principale(V, F); dire("marching cubes : %d triangles, %d pieces" % (len(F), nc))
    d, a = voisinage(F, len(V)); bord = _bord(F, len(V))
    N = _projette(V, A, 2, 0.04)
    for i in range(6):
        _relache(V, N, d, a, bord, 0.5); N = _projette(V, A, 1, 0.04)
    return V, F, N, A

def _bord(F, nv):
    """sommets du bord ouvert (base du cou)"""
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1).astype(np.int64)
    u, c = np.unique(E[:, 0] * nv + E[:, 1], return_counts=True); u = u[c == 1]
    b = np.zeros(nv, bool); b[u // nv] = True; b[u % nv] = True
    return b

# =====================================================================================================
# 5. TRACES SCULPTES : plis, fissures et plaques
# =====================================================================================================
# Les traits sont releves sur l'image cible du projet, dans une vue fixe de la tete (cadre de 1480 x 1120 pixels,
# camera ci-dessous, trois quarts avant gauche) : les grands plis a la main, les traits fins par detection de lignes.
# Seules leurs coordonnees figurent ici. Ils sont projetes par lancer de rayon sur la surface ; le flanc droit recoit
# les memes en miroir, deformes par un bruit doux pour que les deux profils ne soient pas jumeaux.
VUE = dict(al=0.6194, ep=-0.0745, d=216.0, f=2033.0, cx=450.0, cy=287.0)

def _vue():
    a, e = VUE["al"], VUE["ep"]
    D = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    v = -D; r = np.cross(v, [0, 0, 1.0]); r /= np.linalg.norm(r)
    return D * VUE["d"], v, r, np.cross(r, v)

def vers_vue(Q):
    """canonique -> pixels de la vue"""
    o, v, r, u = _vue(); q = Q - o; z = q @ v
    return np.stack([VUE["cx"] + VUE["f"] * (q @ r) / z, VUE["cy"] - VUE["f"] * (q @ u) / z], 1)

@njit(**JIT)
def _rayons(o, d, Q, A):
    for i in range(len(d)):
        t = 60.0; ok = False
        while t < 330.0:
            f = tete(o[0] + t * d[i, 0], o[1] + t * d[i, 1], o[2] + t * d[i, 2], *A)
            if f < 0.015: ok = True; break
            t += max(0.02, min(f * 0.5, 4.0))
        for k in range(3): Q[i, k] = o[k] + t * d[i, k] if ok else np.nan

def depuis_vue(px, A):
    """pixels de la vue -> points de la surface (canonique)"""
    px = np.asarray(px, float); o, v, r, u = _vue()
    d = v + ((px[:, :1] - VUE["cx"]) / VUE["f"]) * r - ((px[:, 1:2] - VUE["cy"]) / VUE["f"]) * u
    Q = np.empty((len(px), 3)); _rayons(o, normer(d), Q, A)
    return Q

# contours des trois grandes plaques de la joue (bombement et lichen)
_PA = [(541, 243), (552, 241), (563, 237), (573, 228), (581, 218), (592, 214), (606, 213), (619, 217), (631, 226), (642, 238), (652, 250), (658, 262), (656, 278), (651, 296), (647, 312), (644, 327), (636, 339), (622, 345), (607, 343), (593, 337), (580, 327), (568, 315), (556, 302), (544, 290), (535, 276), (531, 261), (534, 250), (541, 243)]
_PB = [(660, 288), (668, 282), (680, 275), (694, 270), (708, 272), (717, 281), (720, 298), (722, 318), (723, 338), (725, 356), (729, 374), (728, 391), (721, 406), (710, 420), (698, 431), (686, 436), (675, 430), (666, 417), (656, 402), (646, 386), (638, 370), (634, 354), (637, 342), (644, 327), (649, 309), (653, 296), (660, 288)]
_PC = [(660, 184), (680, 192), (700, 200), (718, 211), (732, 224), (745, 240), (756, 256), (754, 268), (740, 270), (724, 263), (709, 251), (697, 238), (688, 222), (680, 206)]

# grand bourrelet de l'arcade, au-dessus de la paupiere
_PD = [(423, 170), (434, 146), (446, 126), (458, 110), (476, 97), (495, 92), (523, 97), (560, 109), (602, 127), (640, 146), (640, 170), (606, 165), (575, 159), (550, 149), (527, 137), (505, 131), (484, 132), (464, 141), (446, 156), (434, 168)]

# (points, largeur m, profondeur m) ; largeur = echelle de l'evasement du pli
PLIS = [
    # --- couture entre la corne du bec et la peau du visage, puis pli naso-jugal jusqu'a la commissure
    ([(258, 88), (267, 102), (271, 120), (275, 138), (283, 156), (295, 174), (309, 190), (327, 204), (347, 215), (370, 225), (394, 235), (414, 246), (430, 261), (448, 277), (470, 292), (497, 305), (524, 317), (548, 329), (572, 342), (595, 355), (614, 369), (628, 383), (638, 396)], 0.85, 0.95),
    # second pli, cote peau
    ([(296, 100), (300, 122), (308, 142), (322, 160), (340, 176), (362, 191), (386, 203), (410, 216), (432, 232), (452, 250), (476, 268), (502, 284), (528, 299), (552, 314), (575, 331)], 0.65, 0.55),
    # --- sillon palpebral superieur, sous l'arcade : le pli le plus noir du visage, juste au-dessus de la paupiere
    ([(374, 184), (386, 194), (399, 199), (409, 195), (420, 181), (431, 167), (443, 156), (457, 150), (475, 147), (494, 149), (511, 155), (527, 163), (543, 171), (560, 177), (580, 181)], 0.62, 1.15),
    # replis de l'arcade, l'un sur l'autre
    ([(404, 180), (414, 166), (427, 152), (442, 141), (459, 135), (478, 133), (498, 135), (518, 141), (538, 149), (560, 158), (584, 166), (608, 171), (632, 174)], 0.55, 0.62),
    ([(398, 168), (408, 151), (421, 137), (437, 126), (456, 119), (478, 116), (502, 117), (526, 122), (550, 130), (575, 140), (600, 149), (628, 156), (652, 160)], 0.60, 0.70),
    ([(392, 148), (404, 131), (420, 118), (438, 109), (458, 103), (480, 99), (506, 100), (532, 105), (558, 113), (582, 123)], 0.60, 0.50),
    ([(470, 117), (481, 104)], 0.4, 0.4), ([(520, 104), (529, 119), (536, 131)], 0.4, 0.35), ([(425, 119), (431, 134)], 0.4, 0.4), ([(566, 134), (578, 121)], 0.4, 0.32),
    # --- paupiere inferieure : replis concentriques, serres sous l'oeil, qui se rejoignent derriere lui
    ([(416, 196), (430, 201), (447, 205), (466, 207), (486, 205), (503, 198), (518, 188), (533, 181)], 0.42, 0.62),
    ([(404, 200), (419, 208), (438, 214), (460, 218), (484, 217), (506, 210), (524, 199), (540, 189), (556, 183)], 0.48, 0.70),
    ([(410, 213), (430, 222), (453, 228), (478, 230), (502, 226), (523, 216), (541, 203), (557, 192)], 0.48, 0.62),
    ([(432, 230), (458, 239), (485, 242), (509, 238), (531, 227), (549, 213), (563, 200)], 0.45, 0.52),
    # --- bord bas de la mandibule, rouleaux de peau sous la machoire
    ([(590, 495), (622, 500), (655, 500), (688, 496), (722, 483), (750, 463), (770, 436), (781, 408), (787, 380)], 0.95, 1.05),
    ([(425, 467), (470, 492), (512, 518), (550, 537), (590, 550), (640, 553), (690, 549), (730, 538), (762, 519), (790, 493), (806, 466)], 1.15, 1.25),
    ([(560, 545), (618, 567), (660, 591), (700, 624), (740, 655)], 1.2, 1.15), ([(700, 560), (740, 585), (790, 610), (840, 634), (880, 650)], 1.1, 1.1),
    # contours des plaques de la joue
    (_PA, 0.25, 0.40), (_PB, 0.25, 0.40), (_PC, 0.24, 0.32),
    # la derniere plaque de la levre haute, qui finit en rond au coin de la bouche
    ([(447, 296), (468, 305), (492, 317), (517, 332), (543, 348), (566, 365), (585, 383), (598, 402), (597, 419), (581, 430)], 0.28, 0.52),
    # long pli oblique du canthus interne vers la joue
    ([(376, 168), (390, 177), (403, 187), (418, 201), (431, 215), (442, 230)], 0.55, 0.65),
    # plis fins des paupieres, entre les grands, et rides en travers
    ([(406, 177), (421, 170), (435, 159), (451, 152), (466, 145), (484, 142), (502, 143), (520, 148), (537, 155), (553, 164), (570, 171)], 0.20, 0.34),
    ([(431, 140), (450, 133), (469, 131), (488, 128), (508, 128), (527, 133), (546, 140), (564, 149), (582, 156)], 0.20, 0.28),
    ([(403, 149), (414, 135), (428, 123), (445, 115), (463, 110), (481, 109), (499, 110), (517, 112)], 0.20, 0.24),
    ([(420, 202), (430, 207), (440, 209), (451, 210), (462, 211), (472, 212), (483, 211), (493, 208), (503, 204), (513, 199), (522, 193)], 0.20, 0.32),
    ([(422, 213), (434, 216), (445, 220), (456, 224), (469, 224), (481, 222), (492, 220), (504, 217), (515, 211), (525, 205), (535, 198), (546, 193)], 0.20, 0.32),
    ([(428, 226), (438, 229), (450, 232), (461, 234), (472, 235), (484, 235), (495, 234), (506, 231), (516, 226), (527, 221), (536, 215)], 0.20, 0.30),
    ([(445, 243), (455, 248), (466, 251), (477, 252), (488, 252), (498, 248), (509, 245), (519, 242), (529, 238), (538, 233), (547, 226)], 0.20, 0.28),
    ([(440, 203), (441, 210), (442, 215)], 0.16, 0.20),
    ([(471, 207), (478, 212), (482, 217)], 0.16, 0.20),
    ([(500, 199), (501, 206), (502, 211)], 0.16, 0.20),
    ([(454, 217), (462, 221), (471, 229)], 0.16, 0.20),
    ([(494, 214), (491, 223), (487, 228)], 0.16, 0.20),
    ([(530, 195), (533, 204), (534, 208)], 0.16, 0.20),
    ([(440, 225), (448, 231), (456, 238)], 0.16, 0.20),
    ([(483, 229), (498, 234), (506, 238)], 0.16, 0.20),
    ([(510, 222), (514, 228), (516, 234)], 0.16, 0.20),
    ([(456, 136), (446, 130), (435, 127)], 0.16, 0.20),
    ([(511, 139), (516, 129), (518, 120)], 0.16, 0.20),
    ([(570, 161), (566, 149), (564, 136)], 0.16, 0.20),
    ([(490, 116), (474, 109), (460, 103)], 0.16, 0.20),
    ([(558, 133), (544, 119), (527, 104)], 0.16, 0.20),
]
# Gerces du bec : (points, largeur, profondeur). Chacune part du bord de la levre, la ou la corne fatigue, et s'amincit en montant ;
# entre deux gerces, une plaque. Relevees une a une sur l'image.
GERCES = [
    # levre haute : la couture sous la narine, les deux plis du devant, puis les fentes
    ([(203, 156), (204, 172), (203, 195), (204, 220), (203, 245), (203, 266)], 0.20, 0.62), ([(158, 112), (150, 135), (144, 165), (141, 195), (142, 225), (146, 250), (151, 284)], 0.32, 0.34),
    ([(118, 150), (108, 180), (103, 215), (102, 250), (106, 285)], 0.36, 0.34), ([(128, 205), (118, 228), (116, 250), (124, 268), (136, 284)], 0.26, 0.46), ([(228, 232), (225, 250), (227, 276)], 0.11, 0.26),
    ([(262, 244), (258, 264), (252, 288)], 0.16, 0.50), ([(253, 253), (268, 251)], 0.12, 0.32), ([(292, 244), (297, 268), (299, 302)], 0.14, 0.42), ([(322, 270), (325, 290), (322, 316)], 0.11, 0.28),
    ([(349, 254), (357, 276), (361, 298), (360, 330)], 0.19, 0.66), ([(390, 296), (393, 318), (391, 344)], 0.13, 0.40), ([(418, 316), (421, 336), (419, 358)], 0.11, 0.28), ([(447, 314), (449, 340), (448, 370)], 0.17, 0.50),
    # levre basse
    ([(238, 282), (225, 298), (222, 312), (228, 328), (233, 342)], 0.18, 0.58), ([(273, 294), (270, 322), (269, 345), (266, 364), (276, 384), (291, 400)], 0.19, 0.66), ([(266, 364), (262, 380), (276, 396)], 0.12, 0.40),
    ([(262, 316), (271, 322), (283, 318)], 0.11, 0.30), ([(318, 312), (324, 334), (325, 356)], 0.14, 0.42), ([(296, 322), (304, 350), (303, 374)], 0.11, 0.26), ([(371, 334), (381, 354), (379, 378), (376, 402), (380, 432)], 0.21, 0.74),
    ([(381, 354), (393, 350)], 0.12, 0.34), ([(441, 366), (448, 392), (444, 420), (448, 450)], 0.18, 0.58), ([(412, 356), (415, 376), (411, 398)], 0.11, 0.28), ([(496, 396), (498, 428), (490, 452)], 0.18, 0.54),
    ([(470, 428), (491, 443)], 0.11, 0.30), ([(546, 420), (558, 450), (555, 476)], 0.15, 0.46), ([(588, 452), (626, 464), (633, 486)], 0.15, 0.46),
    # le devant de la mandibule, en longs plis courbes
    ([(170, 292), (174, 330), (183, 368), (200, 398)], 0.34, 0.38), ([(135, 300), (128, 335), (134, 372), (150, 404)], 0.36, 0.40), ([(108, 345), (114, 380), (130, 420), (150, 450)], 0.32, 0.36),
]

HAUTES = 13                                                              # les premieres sont sur la levre haute, ecrites de haut en bas

# Traits fins : fissures de la corne, joints des plaques, plis de la machoire et de la gorge. Chaque trait s'ecrit
# « demi largeur (dixiemes de pixel) force (centiemes) x y x y ... » avec des coordonnees en demi pixels de la vue.
RELEVE = """
28 46 812 914 822 917 871 943 923 981 956 994 970 1005 1016 1037 1040 1052 1088 1077 1114 1088 1161 1104 1169 1105 1181 1102 1204 1105 1216 1108 1236
1130 1262 1142 1320 1174 1337 1190 1351 1198 1371 1220 1398 1244 1409 1265 1418 1276 1432 1284;28 78 1288 270 1295 280 1302 286 1333 301 1348 315 1358
321 1396 369 1413 384 1422 388 1447 394 1468 410 1476 419 1528 500 1544 511 1564 533 1570 544;28 48 1204 1010 1214 1007 1223 1000 1235 998 1255 999
1292 1006 1314 1005 1342 1000 1361 993 1377 990 1404 982 1431 970 1463 950 1470 942 1479 927 1493 916 1514 904 1527 889;20 70 772 675 776 693 785 710
790 730 784 759 790 786 788 822 790 850 793 860 800 867 819 877 850 885 870 885 878 879;16 65 1484 462 1450 423 1402 395 1363 386 1305 368 1272 364
1248 364 1236 360;21 45 1116 982 1104 984 1096 982 1076 966 1032 951 1018 944 952 928 898 920 873 913 853 910;21 48 1200 1076 1212 1084 1221 1087 1320
1104 1326 1102 1338 1096 1368 1092 1382 1092 1401 1096 1421 1096 1441 1091 1453 1083 1466 1078;20 39 260 561 258 558 243 548 227 527 220 484 220 454
217 440 218 396 222 375 222 353 231 328 240 312;20 94 192 362 198 347 202 332 211 314 211 304 208 291 209 277 216 262 219 251 226 239 287 196 320 183
328 182 336 184;22 35 299 553 293 542 278 495 270 450 268 404 284 323;20 72 434 288 422 304 409 357 410 399 413 426 412 516;25 77 1444 652 1440 672
1440 700 1444 723 1454 758 1453 782 1448 797 1434 822 1422 835 1407 848 1392 857;18 73 1534 984 1550 972 1557 960 1562 943 1565 921 1565 887 1571 862
1566 847 1564 823 1574 796 1572 777;20 78 1532 852 1539 831 1547 817 1552 802 1572 768 1572 734 1566 710 1567 674 1574 655;20 65 1608 954 1613 941
1617 911 1624 878 1616 845 1620 783 1614 756;28 76 1068 615 1024 591 1017 588 1005 590 987 586 935 553 915 548 903 542 891 539;19 49 914 1100 896 1092
849 1057 827 1049 777 1040 760 1024 748 1016;28 73 170 452 166 476 165 498 158 537 156 579 158 605 168 640;26 81 744 308 722 294 709 290 683 278 668
274 624 214 602 201;25 68 154 380 150 394 151 399 156 408 154 432 156 444 145 480 146 502 140 540 140 556;27 45 1054 920 1073 930 1105 954 1123 957
1160 977 1210 992;22 51 1586 974 1575 988 1562 993 1548 993 1532 985 1524 983 1482 986 1469 995 1445 1019;28 60 818 142 811 137 804 135 758 130 751
126 738 117 722 114 706 114 696 109 676 112 673 117 674 123;28 79 1276 750 1288 757 1298 767 1306 778 1314 797 1319 803 1357 824 1363 830 1379 857;25
56 794 906 754 883 730 874 708 860 690 856 673 850 661 848 654 850;20 98 724 494 725 504 730 523 740 543 746 564 755 603 755 621 749 640;33 48 1522
510 1496 499 1478 478 1455 458 1436 453 1416 440 1394 434;21 104 1490 788 1488 820 1484 829 1476 837 1454 852 1416 869 1404 872 1386 870;20 43 1330
1120 1364 1126 1408 1127 1429 1121 1462 1135 1473 1143;16 43 904 1076 897 1072 884 1060 824 1032 787 1012 778 1001;20 48 1114 1040 1111 1033 1103 1026
1083 1019 1048 1003 1023 990 991 979 984 974;15 40 1488 950 1478 968 1452 989 1421 1007 1384 1022 1371 1031;25 35 1636 1246 1622 1248 1597 1243 1562
1228 1542 1224 1515 1207 1505 1195;28 61 1618 986 1613 992 1605 1008 1599 1014 1533 1042 1520 1046 1501 1061;23 89 808 162 764 168 748 179 721 189 692
210 683 223;30 64 1272 452 1216 430 1195 424 1167 425 1148 421 1134 416;17 54 568 612 569 624 563 636 562 652 557 668 555 686 553 715 550 731 554
751;20 51 1020 750 1015 724 1003 702 994 680 984 662 967 645 955 627;20 90 1296 860 1285 865 1265 866 1236 873 1225 878 1217 879 1204 876 1176 866
1164 858;15 77 450 168 444 176 425 181 415 182 404 178 396 177 361 185 348 191 335 204 324 207;26 45 1137 642 1137 636 1134 624 1120 602 1111 576 1088
568 1066 567 1047 560;17 72 1514 972 1536 934 1548 918 1549 910 1547 898 1551 873 1557 858 1566 850;22 124 1296 694 1291 675 1292 651 1302 610 1304
594 1317 569 1323 564;28 31 792 1072 783 1064 758 1055 737 1040 707 1028 689 1016 671 1008;14 59 1200 832 1196 780 1188 764 1176 728 1162 704;20 62
1322 908 1330 913 1336 914 1368 908 1392 911 1423 905 1449 886;20 58 454 584 456 604 454 626 464 654 480 693 487 697 497 698;14 58 212 764 217 777 225
791 236 825 275 879;16 94 848 164 867 158 897 158 914 152 934 152 948 155 957 159 966 164 971 173;20 71 1348 428 1370 449 1378 469 1390 490 1412 506
1428 530;28 76 1264 732 1245 721 1234 709 1224 694 1207 681 1158 664;19 68 654 118 647 115 639 116 613 131 574 141 560 148 533 154;18 66 1354 316 1361
312 1367 312 1395 327 1403 333 1418 352 1440 372 1448 381 1452 388;20 41 1414 742 1422 740 1425 730 1418 708 1414 674 1415 656 1419 647 1424 640 1431
636 1438 634;14 42 384 784 447 833 455 835 464 833 480 833 486 835 491 841;17 39 700 988 671 975 653 962 636 956 618 947 590 924;28 73 1332 556 1338
556 1351 552 1372 539 1389 536 1421 543 1432 556 1445 563;22 48 1262 984 1284 984 1292 981 1309 972 1322 956 1323 948 1319 929 1314 916 1306 909 1305
905;20 103 902 468 908 476 916 495 923 502 974 536 984 538 996 536;22 45 1206 1066 1196 1068 1183 1073 1169 1074 1129 1061 1086 1054;20 63 1280 438
1279 446 1275 457 1277 465 1282 471 1299 485 1318 508 1325 533 1329 539;21 40 440 310 452 299 459 296 469 294 485 296 506 290 518 279 528 262 536
253;14 150 580 152 624 154 644 158 700 156;14 110 652 170 624 168 596 170 580 173 535 164;23 36 766 948 741 928 732 912 710 892 688 861;16 64 1496 898
1508 890 1522 871 1525 864 1524 858 1517 842 1504 798;14 50 1522 1018 1516 1017 1509 1020 1494 1039 1473 1060 1430 1076;28 44 308 382 317 321 314 303
320 288 330 273;20 41 858 960 844 957 826 949 808 946 753 918;18 44 654 368 643 356 625 328 602 305 594 274;24 40 542 952 565 959 584 970 612 981 630
993 646 998;20 62 826 464 802 443 766 426 758 420 737 398;20 62 627 398 618 413 618 419 624 428 650 458 662 465 679 482;25 67 508 218 487 202 470 198
440 204 420 213 407 222;28 51 1107 294 1163 311 1201 310 1214 304;14 40 490 926 478 912 452 868 434 859 414 856;20 69 1492 1108 1499 1105 1517 1105
1527 1103 1552 1091 1563 1082 1572 1074 1577 1063 1578 1055;17 55 666 926 711 955 720 966 728 987 742 1002;28 45 1602 724 1604 680 1598 659 1598 639
1588 619;15 56 1264 374 1278 383 1288 394 1300 403 1309 416 1335 434 1343 445;27 35 1254 1190 1218 1165 1173 1148 1160 1144;19 50 1480 1046 1468 1047
1442 1057 1430 1058 1414 1055 1386 1046 1378 1044;20 31 888 820 872 788 869 740 856 722;26 40 416 806 423 803 439 802 481 810 520 812;20 48 600 462
592 446 584 413 585 401 584 385 591 362;20 57 310 212 281 219 266 224 256 232 248 245 222 259;28 72 944 180 926 183 865 207 845 206;16 50 498 322 496
348 497 358 511 391 520 422;16 50 312 214 305 230 291 248 284 260 279 291 278 307;16 90 1608 1170 1600 1156 1591 1146 1559 1125 1534 1104;19 48 164
312 174 305 187 293 189 287 190 273 193 264 205 246 218 236;20 32 1576 618 1573 628 1560 648 1539 669 1525 680 1521 687 1520 695;20 34 1350 1174 1396
1199 1423 1219 1435 1222;14 99 1100 415 1105 413 1121 400 1141 390 1187 378;20 41 932 936 951 946 1011 965 1022 966;20 64 608 498 620 534 622 564 616
592;22 62 1544 904 1538 906 1532 912 1521 930 1514 937 1507 954 1493 974 1490 981;19 50 1548 794 1549 776 1546 748 1551 717 1546 699;14 81 774 184 769
195 756 207 726 223 706 227 697 232;32 44 156 612 148 628 147 634 159 685 160 703;28 37 1606 1204 1608 1210 1613 1216 1658 1241 1672 1243 1680 1236;26
44 1536 426 1526 420 1514 416 1482 397 1463 390 1455 390;20 84 1494 688 1493 720 1488 747 1487 769 1490 777;28 39 960 1052 970 1058 1004 1086 1020
1104 1028 1109;14 57 280 766 289 774 312 809 343 824;26 81 507 176 487 172 466 165 434 165 422 166;14 34 566 900 578 907 609 916 631 930 644 934;20 35
1106 1118 1067 1098 1027 1084;18 59 1596 1162 1586 1160 1561 1147 1544 1136 1530 1122 1523 1118;14 52 518 944 497 912 469 873;14 138 1040 192 1030 193
991 186 969 188 959 182;16 44 936 1030 924 1020 899 1007 866 985;14 53 652 670 655 700 652 754;15 58 1354 796 1335 773 1295 737;26 79 1264 692 1266
702 1266 728 1273 751 1271 773;28 41 1484 606 1486 602 1491 605 1494 622 1493 632 1487 654 1494 675;17 72 752 270 765 261 790 248 826 236;26 79 1196
272 1175 265 1141 249 1122 252;20 37 382 486 380 492 381 512 377 516 373 517 368 514 363 505 360 486 356 478;20 44 1446 930 1426 944 1417 946 1388 939
1375 929;20 37 1064 674 1074 689 1088 720 1097 733 1098 741 1097 745;27 39 1404 1246 1416 1248 1455 1264 1477 1277;24 85 1378 860 1371 864 1365 865
1351 858 1334 834 1328 814;20 41 954 392 943 387 930 390 890 382 877 384;26 46 1308 954 1343 964 1355 965 1369 964 1386 958;19 56 1676 1174 1668 1172
1658 1174 1652 1180 1646 1192 1641 1196 1610 1202;14 51 348 708 357 718 374 752 379 770 378 778;20 59 734 168 714 168 692 173 682 179 666 181 660
185;36 45 1444 1092 1455 1097 1488 1105 1503 1131;20 41 1230 928 1204 914 1160 900;30 38 426 842 410 844 385 849 351 842;23 46 458 444 459 452 458 468
462 488 469 502 470 518;20 81 1588 826 1594 868 1586 901;20 71 1166 464 1176 463 1199 456 1241 458;17 112 1078 205 1046 192 1026 176 1012 172;24 65
572 344 562 332 548 305 542 284 542 278;20 67 1214 388 1238 389 1249 384 1265 394 1283 396;14 56 1426 492 1436 520 1450 549 1448 560;20 63 1172 502
1160 492 1127 478 1115 459;20 98 1384 872 1372 883 1355 887 1341 888 1332 891 1326 897 1323 904;14 42 1064 704 1032 654 1023 643;39 60 620 130 631 134
645 134 679 126 693 126;28 63 958 494 973 507 985 523 990 546 995 553;25 58 823 500 825 512 831 526 834 540 850 566;18 62 1206 360 1194 373 1189 386
1181 398 1182 408 1188 416 1190 421;14 71 1306 888 1295 880 1289 877 1257 888 1240 892;28 55 1040 304 1050 307 1063 315 1108 324;39 56 1064 494 1042
496 1028 503 1012 505 994 510;20 123 1062 508 1068 495 1076 487 1085 483 1107 480 1120 474;24 72 1086 196 1106 204 1124 218 1149 230;14 44 644 976 592
950 582 940;20 34 882 1018 926 1038 942 1056;28 36 408 930 348 895;14 49 540 624 479 590;20 49 778 1018 766 1007 753 985 730 968;26 37 944 834 942 866
939 884 935 891 924 896;34 52 176 310 178 338 176 352 164 377;30 41 1086 586 1080 576 1076 554 1056 524;20 60 1670 856 1674 926;14 50 370 774 364 766
352 741 348 725 346 712;23 54 1466 1096 1474 1087 1482 1081 1494 1075 1510 1072 1525 1066;22 31 1280 644 1276 626 1277 611 1288 594 1293 591 1301
590;17 48 1186 506 1202 524 1213 548 1218 551 1230 552;14 63 1006 796 1014 805 1039 822 1063 832;20 44 1184 954 1196 952 1208 941 1214 922 1224 905;14
37 310 782 294 754 284 730 278 722;20 39 802 596 810 614 821 633 821 647 816 658;20 83 1133 327 1158 343 1180 345 1194 348;19 34 1538 574 1545 586
1549 600 1562 614 1569 631;14 51 1276 266 1273 259 1259 251 1227 238 1220 238;14 47 548 654 566 662 574 668 591 678 604 688;24 65 674 298 680 299 687
303 704 320 715 336 722 342;20 65 1404 460 1393 446 1388 430 1378 414 1370 404;14 50 668 444 674 445 680 449 696 475 710 492;14 69 1104 673 1092 671
1060 654 1048 644;14 39 640 682 625 620;18 56 1604 618 1598 608 1586 597 1580 582 1569 565;18 51 584 818 578 816 575 811 572 795 555 763;14 91 660 288
667 298 673 315 689 345;20 32 1424 1162 1438 1169 1460 1184 1468 1185 1481 1182;18 39 726 478 741 484 763 512 772 520;14 99 1274 268 1260 265 1236 256
1226 249 1218 240;20 46 1668 1000 1674 975 1676 949 1674 937;24 37 577 343 573 365 565 383 565 391 570 402;28 64 1674 984 1679 987 1681 995 1674 1014
1670 1041;15 61 1694 1108 1667 1132 1655 1155;19 81 1442 356 1453 361 1474 376 1495 388;15 69 1038 826 1040 842 1038 856 1032 875 1025 885;14 50 244
638 242 648 243 660 256 698;26 81 584 200 576 199 559 188 528 180;28 58 1118 250 1111 243 1090 232 1068 219;15 57 552 806 563 792 570 787 579 784 588
787 595 799;14 41 1312 524 1310 534 1313 558 1316 563 1326 566 1334 572;14 73 1116 488 1135 495 1152 508 1169 516;14 41 920 744 949 762 967 781;20 37
1472 570 1473 580 1470 618 1472 630;20 46 666 504 661 495 658 482 665 462 666 447;17 36 438 646 434 626 430 620 402 610;14 87 798 390 809 402 824 411
831 419 843 425;20 35 1670 932 1660 942 1653 965 1646 969 1635 972;20 36 742 852 701 832 691 825;17 43 1360 706 1351 679 1338 652;14 51 1424 1046 1442
1038 1471 1013;14 36 224 698 240 754;40 33 606 840 597 836 567 836 555 832 553 829;20 31 708 754 723 782 730 805;14 44 1260 826 1263 834 1261 839 1241
856 1234 870;20 31 1386 772 1377 759 1371 734 1362 723;40 42 342 690 332 662 327 651 318 640;20 67 1204 892 1149 880;20 40 678 794 673 771 670 739;14
89 1188 718 1195 728 1230 751;17 42 872 292 865 299 851 308 824 313;17 60 158 406 169 397 180 376 180 368 176 361;20 53 1402 1274 1392 1272 1352
1254;16 43 188 428 187 416 193 389 198 375;22 63 1454 856 1450 874 1454 891 1452 909;14 68 1618 922 1624 920 1630 912 1640 888 1642 876;20 116 1276
818 1293 823 1310 831 1322 832 1327 830;20 57 1238 602 1232 600 1225 593 1202 562;19 42 1054 250 1036 234 1030 226 1026 215 1022 211;14 55 806 174 796
188 796 198 794 208 784 218;20 61 1504 730 1508 753 1503 766 1494 777;18 39 1342 348 1308 347 1299 344 1293 339;18 36 574 766 570 761 564 757 544 754
528 746;28 30 312 814 303 818 296 828 291 845 290 857;16 45 498 948 449 932;25 54 954 654 945 646 938 630 936 620 940 608;20 98 1130 464 1146 455 1157
444 1166 428;20 39 530 962 542 981 554 996 558 1006;22 57 1542 996 1524 1017 1521 1027 1520 1041;14 65 674 720 672 668;16 54 660 632 659 640 662 652
672 664 685 670;14 54 1502 1076 1502 1082 1506 1086 1510 1087 1518 1086 1529 1077 1530 1072 1528 1066;23 55 194 310 188 318 172 330 154 337;34 46 1630
1054 1633 1062 1637 1066 1653 1073 1671 1078;22 50 636 208 643 211 653 213 659 212 669 205 683 202;29 78 754 158 744 152 720 147 709 139;14 65 1162
236 1170 242 1186 246 1208 256;17 36 1418 626 1421 610 1430 590 1438 581;18 38 1464 1152 1440 1142 1420 1128;14 96 816 154 802 151 782 148 767 150;19
47 336 578 331 610 332 628;21 35 826 596 823 584 822 574 830 550;26 37 1592 1046 1619 1052 1629 1051 1638 1047;14 54 210 706 226 751;25 35 1588 1046
1572 1054 1554 1054 1542 1058;22 39 380 310 374 298 358 289 346 278;14 66 1606 954 1597 949 1567 926;28 50 1216 304 1226 307 1244 319 1260 320;14 43
1304 722 1308 718 1311 710 1312 676;21 89 964 448 929 439 920 434;20 50 711 428 702 401 694 393 688 392;21 66 866 370 860 372 851 367 845 367 822
370;22 54 517 554 529 521 530 511;14 49 706 318 714 312 722 314 730 325 734 338;20 45 936 718 940 696 936 673;18 57 1200 736 1198 742 1200 748 1216
778;20 29 1228 570 1234 568 1248 560 1259 557 1269 550;20 42 1358 722 1350 767;14 37 404 886 442 912;18 71 1123 372 1136 366 1165 362;14 57 1066 292
1027 272;16 69 600 428 611 449 617 468;15 37 628 650 620 648 612 639 606 616;17 32 180 446 182 440 194 422 201 408;20 34 1360 666 1351 631 1352 623;14
42 402 196 407 199 413 199 445 192;20 86 1250 400 1261 430 1262 442;15 75 1016 882 995 864 982 855;14 35 466 282 492 272 497 266 496 258;25 32 362 362
354 354 351 348 348 332 350 323;16 34 852 674 848 660 844 631;20 39 452 786 440 784 408 786;14 66 1010 886 995 880 972 864;14 88 593 249 583 240 559
225;18 38 1386 574 1390 581 1394 582 1398 578 1399 572 1394 555;15 47 1340 502 1333 495 1327 482 1312 472;17 141 1166 218 1185 229 1204 234;14 67 1330
284 1303 271 1291 268;14 56 940 760 942 770 952 787 952 799;14 71 1096 864 1115 874 1135 880;20 39 1118 588 1127 583 1140 580 1157 573;14 53 354 614
358 610 361 598 372 576;14 41 808 1004 784 989 775 979;14 48 1298 566 1296 534 1297 528 1299 525;19 34 854 884 857 872 872 846;14 49 1500 832 1502 852
1508 873;14 136 768 354 765 344 753 328 750 317;15 39 954 1080 990 1102;16 43 542 904 556 912 575 929;20 50 1274 902 1302 901 1315 896;20 80 1208 360
1232 358 1248 350;24 39 787 332 764 317 752 314;22 71 940 606 930 599 914 576;17 39 1082 536 1078 529 1080 526 1096 529 1101 532 1104 538;20 46 278
768 277 780 280 791 284 796 293 801;20 41 628 744 638 754 650 777;16 36 1158 828 1151 821 1147 810 1146 802 1150 793;15 33 1214 468 1223 476 1231 477
1237 476 1249 469;14 48 736 680 742 678 748 678 762 688 772 692;20 52 302 404 296 425 297 437 299 442;14 45 526 686 512 669 504 653;23 37 1142 1002
1156 1003 1181 1008;20 36 998 906 980 906 958 902;14 104 870 146 830 146;22 58 1011 433 1025 432 1046 421;20 37 1368 538 1362 528 1355 521 1347 521
1342 528;14 38 1666 1002 1644 989 1640 988 1633 992;24 27 554 826 566 828 574 842 582 848;14 45 606 716 639 735;14 58 776 480 796 497 803 506;14 57
230 832 222 826 216 818 210 801;22 35 1356 580 1359 602 1368 615;28 36 1428 778 1426 768 1421 760 1413 753 1406 750;28 48 678 274 682 252 682 236;14
91 589 230 560 208;18 93 1340 412 1332 410 1318 403 1306 402;18 49 1536 458 1545 462 1557 485;18 30 496 934 502 951 511 966;14 39 672 996 700 1001 707
998;14 76 772 442 802 461;20 49 1508 940 1487 947 1473 946;14 35 900 604 910 639;17 48 900 512 891 504 877 501 868 496;28 46 526 468 535 481 536
501;15 68 784 272 764 282 751 286;20 34 262 244 270 239 282 235 296 238;16 81 732 236 744 236 766 246;15 48 1534 596 1536 612 1530 631;14 34 468 954
499 972;17 40 1370 648 1371 628 1377 614;18 62 1382 498 1385 516 1386 534;20 76 714 128 738 132 749 128;18 33 1272 930 1293 936 1307 938;14 37 312 524
306 509 304 489;14 46 1444 596 1440 612 1442 632;19 31 532 810 542 808 568 808;28 35 1394 762 1387 774 1384 796;20 34 464 966 452 960 434 946;15 58
744 382 724 352;17 33 1134 590 1150 605 1160 615;20 39 342 392 342 368 344 356;35 60 1053 371 1077 347;32 43 394 274 398 288 401 290 409 288 415
282;22 48 1524 556 1518 557 1512 556 1504 545 1497 541;20 26 244 312 250 327 252 345;23 28 1140 932 1120 924 1111 915;17 56 1334 486 1348 487 1367
492;14 31 1270 594 1260 561;20 37 1380 688 1377 683 1376 673 1377 665 1381 656;22 41 1020 490 1034 507 1044 513;17 62 1350 412 1367 422 1373 424 1381
422;19 118 756 368 770 376 787 382;14 39 1092 878 1108 886 1123 892;21 59 1170 346 1167 358 1170 379;14 64 1382 376 1363 365 1354 356;15 61 1342 928
1352 934 1367 951;15 76 1464 842 1454 830 1439 819;14 35 728 946 698 930;14 54 1358 1246 1345 1226 1342 1216;28 71 1264 692 1254 691 1230 694;14 34
1184 294 1178 295 1150 292;15 34 1028 536 1013 520 1008 509;14 51 1134 688 1144 706 1151 715;19 30 1338 472 1348 470 1357 466 1368 466;17 56 926 154
929 159 943 170 946 177;14 84 1260 912 1248 912 1229 904;14 56 642 232 648 230 653 230 671 239;15 35 302 596 299 605 301 619 304 627;19 48 1474 568
1479 565 1486 555 1488 541;14 46 1516 628 1516 618 1522 597;28 48 536 376 526 346;15 36 478 300 468 317 468 329;14 130 834 168 826 171 820 176 816 183
814 190;20 63 542 606 559 633;14 35 278 748 261 721;14 61 252 870 242 853 233 845;14 35 652 884 666 892 682 896;14 104 514 156 482 158;14 37 1354 1036
1335 1041 1323 1042;20 44 1440 1196 1428 1180 1419 1172;40 30 230 846 234 857 248 872;28 92 1524 512 1524 544;18 42 730 420 722 404 723 398 727 394;20
55 952 599 955 611 968 624;20 38 1344 574 1372 584;17 60 626 824 613 797;32 45 924 180 920 176 906 168 902 160;15 43 1462 808 1454 802 1435 795;23 36
412 338 400 324 391 317;26 39 1024 888 1029 897 1045 909;14 39 804 722 804 716 801 706 793 695;16 52 1002 742 1001 726 1004 712;22 32 1242 544 1239
528 1244 515;23 84 686 178 696 185 712 192;28 46 1538 572 1556 569 1567 564;16 37 672 558 682 565 693 579;16 38 734 266 729 244 730 237;15 49 1204 962
1183 983;20 34 1234 514 1213 535;14 49 1262 528 1262 514 1270 500;14 52 1172 772 1188 798;14 51 828 1092 819 1087 804 1074;36 74 1240 832 1222 840
1214 842;20 50 722 476 716 449;14 89 1053 469 1058 470 1076 484;14 31 888 740 906 743 911 740 913 737;28 59 778 232 779 218 774 205;19 46 852 174 840
181 830 191;23 33 1122 906 1130 900 1137 884;19 66 798 732 811 741 815 752;39 52 1460 526 1475 532 1485 538;18 67 1140 438 1136 434 1130 432 1114
434;21 46 1468 704 1468 694 1474 677;28 93 1264 692 1274 682 1286 677;17 80 1316 346 1303 321;17 32 1566 974 1569 958 1568 952 1564 948;32 36 1524 448
1516 421;15 61 1032 524 1046 538 1052 543;15 39 380 346 381 336 388 319;20 40 1638 1152 1650 1127;21 41 1648 1026 1641 1012 1632 1004;15 40 378 606
381 594 393 585;14 99 178 408 166 433;19 73 1454 516 1438 493;14 39 1152 276 1179 282;16 43 710 694 716 704 720 720;14 38 420 876 441 895;15 42 1226
506 1198 504;16 35 1696 1044 1697 1032 1691 1020;14 39 614 340 624 357 629 361;14 36 1280 510 1279 524 1284 535;28 27 1486 1184 1490 1210;20 34 1624
866 1629 860 1634 842;16 37 1226 662 1212 651 1204 648;14 36 1522 1252 1543 1267;20 37 1592 1114 1607 1093;20 44 1418 468 1432 477 1441 478;20 129 756
356 734 342;22 62 1478 1160 1500 1146;20 55 1510 748 1532 734;15 81 1616 1176 1625 1184 1632 1196;19 39 644 872 636 865 622 858;21 28 746 790 748 802
746 816;16 41 1010 824 1027 843;22 58 905 415 913 415 929 419;14 47 572 276 578 289 573 297;15 63 1156 344 1143 353 1139 360;20 56 1676 1176 1668 1188
1659 1192;28 32 532 358 536 351 537 345 535 342 530 338;27 42 1050 920 1042 925 1033 936;15 60 1376 338 1386 339 1397 347;22 45 1014 240 1013 232 1004
218;26 89 1272 818 1258 825 1250 826;28 41 186 280 181 283 178 288 177 294 178 300;14 28 838 312 832 320 820 328;19 30 1222 790 1239 807;14 95 376 282
359 265;26 41 366 256 370 249 381 237;14 35 616 814 593 820;20 38 426 722 422 708 424 699;19 44 1324 460 1301 454;17 31 746 552 756 553 767 561;20 37
994 814 982 806 972 804;14 38 460 492 454 500 454 514;14 59 1130 667 1120 656 1118 649;14 89 1238 760 1246 780;14 91 628 250 609 240;15 63 922 214 942
224;15 67 796 402 774 398;16 45 1087 340 1080 337 1067 342;20 41 1496 704 1502 702 1503 698 1502 692 1498 688;15 46 1694 1058 1676 1046;15 35 816 224
802 227 795 224;14 35 204 474 207 460 211 454;17 50 868 484 877 488 883 499;20 55 1256 338 1246 336 1236 330;20 29 1308 1064 1305 1054 1296 1047;24 39
846 334 835 339 829 344;20 61 789 307 788 327;24 39 819 348 803 341;15 57 856 227 860 221 864 211;14 57 1127 340 1142 349;14 93 502 186 516 193;21 39
818 294 810 293 803 289;15 49 1218 328 1208 340
"""

def lire_releve():
    """decode RELEVE : liste de (points en pixels, demi largeur en pixels, force)"""
    out = []
    for t in RELEVE.replace("\n", " ").split(";"):
        v = [int(k) for k in t.split()]; out.append((np.array(v[2:], float).reshape(-1, 2) / 2, v[0] / 10, v[1] / 100))
    return out

# plaques bombees : contour ferme (repris des plis ci-dessus), hauteur du bombement (m), rayon d'arrondi (m)
PLAQUES = [(_PA, 0.60, 1.4), (_PB, 0.58, 1.4), (_PC, 0.45, 1.0), (_PD, 0.50, 1.9),
           ([(460, 300), (500, 308), (548, 332), (595, 358), (622, 384), (622, 408), (606, 422), (580, 422), (550, 408), (520, 390), (498, 370), (470, 352), (452, 330)], 0.55, 2.0)]

@njit(**JIT)
def _pente(Q, A, N):
    """normale canonique du champ aux points Q"""
    e = 0.05
    for i in range(len(Q)):
        x, y, z = Q[i]
        N[i, 0] = tete(x + e, y, z, *A) - tete(x - e, y, z, *A); N[i, 1] = tete(x, y + e, z, *A) - tete(x, y - e, z, *A); N[i, 2] = tete(x, y, z + e, *A) - tete(x, y, z - e, *A)

def _pose(px, A):
    """projette des pixels sur la surface ; renvoie points, normales et facteur de face (0 = rasant)"""
    Q = depuis_vue(px, A); ok = ~np.isnan(Q[:, 0]); N = np.zeros_like(Q); N[:, 1] = 1; q = Q[ok]; n = np.empty_like(q)
    _pente(q, A, n); N[ok] = normer(n); face = np.zeros(len(Q)); face[ok] = Pas(0.10, 0.32, (N[ok] * normer(_vue()[0] - q)).sum(1))
    return Q, N, face

def _deviation(P):
    """petit gondolement du miroir : les deux profils ne sont pas jumeaux"""
    return np.stack([Fbm(P, ech3(13.0), 41 + k, 2) for k in range(3)], 1) * [1.6, 0.0, 1.3]

def _deux_flancs(P, L, H, T, B):
    """flanc gauche tel quel, flanc droit en miroir, deforme et d'intensite inegale ; rangs = colonnes d'un seul tableau"""
    f = 0.85 + 0.55 * Fbm(P, ech3(9.0), 47, 2)
    return np.concatenate([np.c_[P, T, L, H, B], np.c_[P * [1, -1, 1] + _deviation(P), T * [1, -1, 1], L, H * f, B]])

def echantillonne_plis(traits, A, rng, pas_m=0.16, mou=0.10, franc=0.0, effile=False):
    """plis structurants : (points, largeur, profondeur) -> echantillons sur la surface"""
    P_, T_, L_, H_ = [], [], [], []
    for px, larg, prof in traits:
        px = np.array(px, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1))]
        n = max(4, int(s[-1] / 9.4 / pas_m)); t = np.linspace(0, s[-1], n); c = CubicSpline(s, px, bc_type="natural")(t)
        ph = rng.uniform(0, 100, 2)                                           # tremblement de la main
        for k in range(2): c[:, k] += 9.4 * mou * Fbm(np.stack([t / 9.4, t * 0 + ph[k], t * 0], 1), ech3(1.7), 5 + k, 3)
        Q, N, face = _pose(c, A); g = face > 0.05
        if g.sum() < 3: continue
        tt = t / s[-1]; bout = np.minimum(1, np.minimum(tt, 1 - tt) / 0.14) ** 0.7
        if effile and larg < 0.3: larg = larg * (1.15 - 0.75 * tt); bout = np.minimum(1, tt / 0.05 + 0.5) * (1 - tt) ** 0.75 * (0.85 + 0.30 * Fbm(np.stack([t / 9.4, tt * 0 + ph[1], tt * 0 + 7], 1), ech3(1.1), 13, 2))      # ouverte au bord de la levre, puis un cheveu
        grain = 0.82 + 0.36 * Fbm(np.stack([t / 9.4, tt * 0 + ph[0], tt * 0 + 3], 1), ech3(3.0), 11, 3)
        P_.append(Q[g]); T_.append(normer(np.gradient(Q[g], axis=0))); L_.append(np.broadcast_to(larg, len(t))[g]); H_.append((prof * bout * grain * face)[g])
    P = np.concatenate(P_); return _deux_flancs(P, np.concatenate(L_), np.concatenate(H_), np.concatenate(T_), 0 * P[:, 0] + franc)

def ramifier(traits, graine=29):
    """Une corne ne se fend pas d'un trait de regle : de chaque longue gerce partent une ou deux fourches plus fines, du cote ou elle tourne."""
    rng = np.random.default_rng(graine); out = []
    for i, (px, larg, prof) in enumerate(traits):
        if i < HAUTES: px = px[::-1]                                      # toutes partent du bord de la levre
        out.append((px, larg, prof)); p = np.array(px, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        if s[-1] < 42 or larg > 0.3: continue
        for a in ([rng.uniform(0.28, 0.42), rng.uniform(0.55, 0.72)] if s[-1] > 70 else [rng.uniform(0.35, 0.6)]):
            o = np.array([np.interp(a * s[-1], s, p[:, k]) for k in range(2)]); v = np.array([np.interp(min(a + 0.12, 1) * s[-1], s, p[:, k]) for k in range(2)]) - o; v /= np.linalg.norm(v)
            c = rng.choice((-1, 1)) * rng.uniform(0.5, 0.95); l = s[-1] * rng.uniform(0.18, 0.34); d = lambda q: np.array([v[0] * math.cos(q) - v[1] * math.sin(q), v[0] * math.sin(q) + v[1] * math.cos(q)])
            out.append(([tuple(o), tuple(o + 0.45 * l * d(c)), tuple(o + 0.45 * l * d(c) + 0.55 * l * d(0.45 * c))], 0.62 * larg, 0.60 * prof))
    return out

def _retrait(p):
    """masque de l'interieur d'une plaque, bord exclu"""
    return Pas(5.0, 9.0, _loin(_plein(p, 1))).astype(np.float32)

def echantillonne_releve(A, rng, pas_px=1.4):
    """traits fins : largeur, profondeur et profil (pli mou ou fissure franche) dependent de la zone traversee"""
    C, I, S, G = [], [], [], []; tr = lire_releve()
    for i, (px, w, f) in enumerate(tr):
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1))]; n = max(5, int(s[-1] / pas_px)); t = np.linspace(0, s[-1], n)
        c = np.stack([np.interp(t, s, px[:, k]) for k in range(2)], 1); c = gaussian_filter1d(c, 1.6, axis=0, mode="nearest")
        c += 0.5 * np.stack([Fbm(np.stack([t / 9.4 + 31 * i, 0 * t + k, 0 * t], 1), ech3(0.9), 5 + k, 3) for k in range(2)], 1)
        lon = min(max((s[-1] / 55) ** 0.55, 0.40), 1.25); bout = np.minimum(1, np.minimum(t + 1.0, s[-1] - t + 1.0) / (0.26 * s[-1])) ** 0.65
        inegal = np.clip(0.80 + 1.5 * Fbm(np.stack([t / 9.4 + 17 * i, 0 * t + 5, 0 * t], 1), ech3(3.2), 9, 3), 0.22, 1.25)     # une fissure s'ouvre et se referme
        C.append(c); I.append(np.full(n, i)); S.append(np.full(n, w)); G.append(f ** 1.7 * lon * bout * inegal)
    c, i, w, g = np.concatenate(C), np.concatenate(I), np.concatenate(S), np.concatenate(G)
    Q, N, face = _pose(c, A); T = np.gradient(c, axis=0); d = np.zeros_like(Q)
    ok = (face > 0.05) & ~np.isnan(Q[:, 0]); d[1:-1] = Q[2:] - Q[:-2]; meme = np.zeros(len(i), bool); meme[1:-1] = (i[2:] == i[1:-1]) & (i[:-2] == i[1:-1])
    a = np.flatnonzero(~meme); av = np.clip(a - 1, 0, None); ap = np.clip(a + 1, None, len(i) - 1); un = np.where((i[ap] == i[a]), 1, 0)[:, None]
    d[a] = un * (Q[ap] - Q[a]) + (1 - un) * (Q[a] - Q[av])
    ok &= (np.linalg.norm(np.nan_to_num(d, nan=99.0), axis=1) < 2.5)                       # saut de profondeur : trait coupe
    Q, N, T, w, g, face = Q[ok], N[ok], normer(d[ok]), w[ok], g[ok], face[ok]
    Z = zones(Q, N, A); corne = np.clip(np.maximum(Z["bec"], Z["mand"]), 0, 1); joue = np.clip(Z["joue"] * 1.3, 0, 1) * (1 - corne)
    dans = np.maximum.reduce([_lit_vue(_retrait(p), Q, N, False) for p in (_PA, _PB, _PC, _PD)])     # a l'interieur des plaques : a peine griffe
    B = np.clip(0.40 + corne + 0.8 * joue, 0, 1); fort = np.clip(g, 0, 1)
    L = ((0.28 + 0.06 * w) * (1 - B) + (0.15 + 0.045 * w) * B) * (0.65 + 0.35 * fort)
    H = np.minimum(g, 1.3) * face * (0.62 * corne + 1.05 * joue + 0.95 * (1 - corne - joue)) * (1 - 0.35 * Z["oeil"]) * (1 - 0.75 * dans)
    H *= 1 - 0.45 * corne * Pas(0.72, 0.95, N[:, 0])
    H *= np.sqrt(np.minimum(1, L / 0.19)); L = np.maximum(L, 0.19)                                       # jamais plus fin que trois aretes du maillage
    return _deux_flancs(Q, L, H, T, B)

@njit(parallel=True, **JIT)
def _profil_traits(X, D, I, S, R, ray):
    """creuse les traits : on garde l'entaille la plus profonde parmi les echantillons proches.
    colonnes de S : position, tangente, largeur, profondeur, profil (0 = pli de peau, vallee vive entre deux
    flancs bombes ; 1 = fissure a bords francs, epaules usees) ; tout s'eteint avant le rayon de recherche, sinon une marche
    se verrait a cette distance de chaque trait"""
    for i in prange(len(X)):
        m = 0.0; b = 0.0
        for j in range(D.shape[1]):
            k = I[i, j]
            if k >= len(S): break
            # distance au segment local plutot qu'au point
            ex = X[i, 0] - S[k, 0]; ey = X[i, 1] - S[k, 1]; ez = X[i, 2] - S[k, 2]
            a = ex * S[k, 3] + ey * S[k, 4] + ez * S[k, 5]; a = min(max(a, -0.2), 0.2)
            d = np.sqrt(max(ex * ex + ey * ey + ez * ez - a * a, 0.0)); w = S[k, 6]; H = S[k, 7]; f = S[k, 8]
            e = np.sqrt(d * d + 0.0036) - 0.06; q = d / (2.6 * w)
            c = (1 - f) * H * np.exp(-e / w) + f * H * (0.72 * (1 - pas(0.10 * w, 1.15 * w, d)) + 0.28 * np.exp(-d / (3.0 * w)))
            t = 1 - pas(0.50 * ray, 0.96 * ray, d); c *= t; g = 0.30 * H * q * q * np.exp(2 - 2 * q) * (1 - 0.6 * f) * t
            if c > m: m = c
            if g > b: b = g
        R[i, 0] = m; R[i, 1] = b

def creuse(Q, S, rayon=5.0, k=20):
    """profondeur et bourrelet des traits S (echantillons) aux points Q"""
    R = np.zeros((len(Q), 2)); pres = np.flatnonzero(Q[:, 0] > -44)
    D, I = cKDTree(S[:, :3]).query(Q[pres], k=k, distance_upper_bound=rayon, workers=FILS)
    r = np.zeros((len(pres), 2)); _profil_traits(Q[pres], D, I, S, r, rayon); R[pres] = r
    return R[:, 0], R[:, 1]

def mosaique(rng):
    """cases delimitees par les traits (ligne de partage des eaux) : chacune recoit une hauteur et une pente propres.
    Renvoie la carte des hauteurs (env. -1..1) et la densite de traits [0, 1], dans la vue"""
    from PIL import Image, ImageDraw
    from skimage.segmentation import watershed
    from scipy.ndimage import maximum_filter, label
    im = Image.new("L", (1480, 1120)); trait = ImageDraw.Draw(im)
    for px in [t[0] for t in lire_releve()] + [np.array(t[0], float) for t in PLIS + GERCES]: trait.line([tuple(v) for v in px], fill=255)
    M = np.asarray(im); d = _loin(M == 0); m, n = label((d == maximum_filter(d, 19)) & (d > 3)); C = watershed(-d, m) - 1
    y, x = np.mgrid[0:1120, 0:1480].astype(np.float32); c = C.ravel(); eff = np.bincount(c, minlength=n) + 1e-6
    cx, cy = np.bincount(c, x.ravel(), n) / eff, np.bincount(c, y.ravel(), n) / eff; r = np.sqrt(eff) * 0.6
    h, a = rng.normal(0, 0.75, n).clip(-1.4, 1.4), rng.uniform(0, 2 * math.pi, n); p = rng.uniform(0.2, 0.8, n)
    H = (h[C] + p[C] * ((x - cx[C]) * np.cos(a)[C] + (y - cy[C]) * np.sin(a)[C]) / r[C]).astype(np.float32)
    # la ou deux cases se touchent sans trait entre elles, la marche est remplacee par une pente douce
    b = np.zeros(C.shape, bool); b[:, 1:] |= C[:, 1:] != C[:, :-1]; b[1:] |= C[1:] != C[:-1]; nu = b & (d > 2.5)
    db = _loin(~nu); doux = 1 - np.clip((db - 4) / 9, 0, 1); doux = doux * doux * (3 - 2 * doux)
    H = _flou(H, 2.4) * (1 - doux) + _flou(H, 5.5) * doux
    dens = _flou((M > 0).astype(np.float32), 16)
    return H, np.clip(dens / 0.055, 0, 1)

def masque_vue(Q, Nc, polygones, flou=3.0, face=True):
    """masque peint dans la vue : interieur des polygones, adouci, lu a la position projetee (flancs confondus)"""
    M = np.zeros((1120, 1480), np.uint8)
    for p in polygones: M = np.maximum(M, _plein(p))
    M = _flou(M.astype(np.float32) / 255, flou)
    return _lit_vue(M, Q, Nc, face)

def _lit_vue(M, Q, Nc, face=True):
    from scipy.ndimage import map_coordinates
    q = Q * [1, 1, 1]; q[:, 1] = np.abs(q[:, 1]); d = np.flatnonzero((Q[:, 1] < 0) & (Q[:, 0] > -48)); q[d] -= _deviation(q[d]); px = vers_vue(q)
    v = map_coordinates(M, [px[:, 1], px[:, 0]], order=1, mode="constant")
    if face:
        n = Nc.copy(); n[:, 1] *= np.where(Q[:, 1] < 0, -1, 1); o, _, _, _ = _vue()
        v = v * Pas(0.0, 0.25, (n * normer(o - q)).sum(1))
    return v * (Q[:, 0] > -48)

def champ_plaques(Q, Nc, plaques):
    """bombement des plaques : distance au contour mesuree dans la vue"""
    H = np.zeros((1120, 1480), np.float32)
    for p, h, r in plaques:
        d = _loin(_plein(p, 1)) / 9.4; t = np.clip(d / r, 0, 1)
        H = np.maximum(H, h * np.sqrt(1 - (1 - t) ** 2))
    return _lit_vue(_flou(H, 2.0), Q, Nc)

# =====================================================================================================
# 6. CHAMPS PROCEDURAUX : plaques de Voronoi anisotropes et plis orientes
# =====================================================================================================
def tenseur_flux(Q, Nc, corne=None):
    """direction des lignes de la peau (canonique) : melange de champs de lignes par tenseurs"""
    n = len(Q); x, y, z = Q[:, 0], np.abs(Q[:, 1]), Q[:, 2]; sg = np.where(Q[:, 1] < 0, -1, 1)
    def T(v, w): v = normer(v); return (v[:, :, None] * v[:, None, :]) * w[:, None, None]
    un = np.ones(n); zero = np.zeros(n)
    flanc = Pas(0.25, 0.7, np.abs(Nc[:, 1]))
    # fil general : de l'avant vers l'arriere ; sur la gorge il plonge vers l'arriere et le bas
    # derriere la machoire, il descend franchement, puis se recouche avant la carapace
    M = T(np.stack([-un, zero, -0.26 * Pas(-5, -30, x) * Pas(8, -12, z) * (1 - Pas(-30, -44, x)) - 0.52 * Pas(-28, -46, x) * (1 - Pas(-76, -112, x))], 1), 0.35 * un)
    if corne is not None: M += T(np.stack([0.10 * un, zero, un], 1), 2.4 * corne)                 # fibres de la corne : verticales
    # autour de l'oeil : cercles aplatis
    dx, dz = x - 9.0, z - 10.0; r = np.sqrt((dx / 1.5) ** 2 + dz ** 2)
    M += T(np.stack([-dz * 1.5, zero, dx / 1.5], 1) + 1e-6, 1.6 * np.exp(-(r / 8.5) ** 2) * flanc)
    # autour de la joue : les plis contournent l'angle de la machoire
    dx, dz = x + 6.0, z + 5.0; r = np.sqrt((dx / 1.05) ** 2 + (dz / 0.95) ** 2)
    M += T(np.stack([-dz, zero, dx], 1) + 1e-6, 1.5 * np.exp(-((r - 17) / 7.0) ** 2) * flanc * Pas(2, -12, x))
    w, U = np.linalg.eigh(M); t = U[:, :, 2]
    t = t - (t * Nc).sum(1, keepdims=True) * Nc                                  # tangente a la surface
    return normer(t)

@njit(**JIT)
def _cases(P, lo, cel, dim):
    n = len(P); c = np.empty(n, np.int64)
    for i in range(n):
        a = min(max(int((P[i, 0] - lo[0]) / cel), 0), dim[0] - 1); b = min(max(int((P[i, 1] - lo[1]) / cel), 0), dim[1] - 1); d = min(max(int((P[i, 2] - lo[2]) / cel), 0), dim[2] - 1)
        c[i] = (a * dim[1] + b) * dim[2] + d
    o = np.argsort(c); deb = np.zeros(dim[0] * dim[1] * dim[2] + 1, np.int64)
    for i in range(n): deb[c[i] + 1] += 1
    for i in range(len(deb) - 1): deb[i + 1] += deb[i]
    return o, deb

@njit(**JIT)
def _semis(C, T, R, An, lo, cel, dim):
    """tirage de graines a ecartement variable et anisotrope (lancer de flechettes)"""
    tete_ = np.full(dim[0] * dim[1] * dim[2], -1, np.int64); suiv = np.full(len(C), -1, np.int64); pris = np.zeros(len(C), np.bool_)
    for i in range(len(C)):
        a = min(max(int((C[i, 0] - lo[0]) / cel), 0), dim[0] - 1); b = min(max(int((C[i, 1] - lo[1]) / cel), 0), dim[1] - 1); d = min(max(int((C[i, 2] - lo[2]) / cel), 0), dim[2] - 1)
        ok = True
        for ii in range(max(a - 1, 0), min(a + 2, dim[0])):
            for jj in range(max(b - 1, 0), min(b + 2, dim[1])):
                for kk in range(max(d - 1, 0), min(d + 2, dim[2])):
                    j = tete_[(ii * dim[1] + jj) * dim[2] + kk]
                    while j >= 0 and ok:
                        e0 = C[i, 0] - C[j, 0]; e1 = C[i, 1] - C[j, 1]; e2 = C[i, 2] - C[j, 2]
                        al = e0 * T[j, 0] + e1 * T[j, 1] + e2 * T[j, 2]; q = e0 * e0 + e1 * e1 + e2 * e2 - al * al
                        rr = 0.5 * (R[i] + R[j])
                        if (al / An[j]) ** 2 + q < rr * rr: ok = False
                        j = suiv[j]
                if not ok: break
            if not ok: break
        if ok:
            pris[i] = True; c = (a * dim[1] + b) * dim[2] + d; suiv[i] = tete_[c]; tete_[c] = i
    return pris

@njit(parallel=True, **JIT)
def _voronoi(P, S, T, R, An, o, deb, lo, cel, dim, sortie, force, dec):
    """pour chaque point : bord le plus proche (m, pondere), graine, abscisse le long du fil, decalage de plaque,
    orientation du joint (1 = en travers du fil) et abscisse vers le haut dans la plaque"""
    for i in prange(len(P)):
        a = min(max(int((P[i, 0] - lo[0]) / cel), 0), dim[0] - 1); b = min(max(int((P[i, 1] - lo[1]) / cel), 0), dim[1] - 1); d = min(max(int((P[i, 2] - lo[2]) / cel), 0), dim[2] - 1)
        d1 = 1e18; d2 = 1e18; i1 = -1; i2 = -1
        for ii in range(max(a - 1, 0), min(a + 2, dim[0])):
            for jj in range(max(b - 1, 0), min(b + 2, dim[1])):
                for kk in range(max(d - 1, 0), min(d + 2, dim[2])):
                    c = (ii * dim[1] + jj) * dim[2] + kk
                    for q in range(deb[c], deb[c + 1]):
                        j = o[q]; e0 = P[i, 0] - S[j, 0]; e1 = P[i, 1] - S[j, 1]; e2 = P[i, 2] - S[j, 2]
                        al = e0 * T[j, 0] + e1 * T[j, 1] + e2 * T[j, 2]
                        v = ((al / An[j]) ** 2 + e0 * e0 + e1 * e1 + e2 * e2 - al * al) / (R[j] * R[j])
                        if v < d1: d2 = d1; i2 = i1; d1 = v; i1 = j
                        elif v < d2: d2 = v; i2 = j
        if i2 < 0: sortie[i] = 0; sortie[i, 0] = 99.0; continue
        e0 = S[i2, 0] - S[i1, 0]; e1 = S[i2, 1] - S[i1, 1]; e2 = S[i2, 2] - S[i1, 2]
        al = e0 * T[i1, 0] + e1 * T[i1, 1] + e2 * T[i1, 2]
        l = np.sqrt((al / An[i1]) ** 2 + e0 * e0 + e1 * e1 + e2 * e2 - al * al) / R[i1]
        bord = max((d2 - d1) / (2 * l + 1e-9), 0.0) * R[i1]
        sortie[i, 4] = (al / An[i1]) ** 2 / (l * R[i1]) ** 2
        e0 = P[i, 0] - S[i1, 0]; e1 = P[i, 1] - S[i1, 1]; e2 = P[i, 2] - S[i1, 2]; al = e0 * T[i1, 0] + e1 * T[i1, 1] + e2 * T[i1, 2]
        sortie[i, 5] = (e2 - al * T[i1, 2]) / R[i1]
        sortie[i, 0] = bord; sortie[i, 1] = i1
        sortie[i, 2] = ((P[i, 0] - S[i1, 0]) * T[i1, 0] + (P[i, 1] - S[i1, 1]) * T[i1, 1] + (P[i, 2] - S[i1, 2]) * T[i1, 2]) / (An[i1] * R[i1])
        s = 0.5 + 0.5 * pas(0.0, 0.22 * R[i1], bord)
        sortie[i, 3] = dec[i1] * s + dec[i2] * (1 - s)

def aires(V, F):
    return 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)

class Surface:
    """maillage porteur des champs : positions monde W, canoniques Q, normales N (monde) et Nc (canonique)"""
    def __init__(s, W, F, N, Q, E, flux=None):
        s.W, s.F, s.N, s.Q, s.E = W, F, N, Q, E; s.Nc = tourne(N, Q[:, 0], E, True); s.flux = flux or tenseur_flux

    def tirage(s, n, rng, poids=None):
        """points au hasard sur la surface : position monde, canonique et normale canonique"""
        a = aires(s.W, s.F)
        if poids is not None: a = a * poids[s.F].mean(1)
        f = s.F[rng.choice(len(s.F), n, p=a / a.sum())]; r = rng.random((n, 2)); r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
        b = np.stack([1 - r.sum(1), r[:, 0], r[:, 1]], 1)[:, :, None]
        return (s.W[f] * b).sum(1), (s.Q[f] * b).sum(1), normer((s.Nc[f] * b).sum(1))

def plaques_voronoi(s, taille, aniso, rng, graine, gondole=0.35, dens=9.0, ondul=1.3, raccord=0.30):
    """cellules de Voronoi de taille et d'allongement variables. taille(Q, Nc), aniso(Q, Nc) -> par point.
    Renvoie la distance au bord (m) et, par plaque : graine, abscisse dans le fil, hauteur au hasard, abscisse verticale ;
    ces trois champs s'annulent au bord sur la largeur raccord, sinon la marche se verrait en dents de scie"""
    W, Q, Nc = s.W, s.Q, s.Nc
    tq = taille(Q, Nc); aq = aniso(Q, Nc)
    nb_ = int(dens * (aires(s.W, s.F) / np.maximum((tq ** 2 * aq)[s.F].mean(1), 1e-3)).sum())
    C, Cq, Cn = s.tirage(nb_, rng, 1 / (tq ** 2 * aq))
    R, An = taille(Cq, Cn), aniso(Cq, Cn); t = tourne(s.flux(Cq, Cn), Cq[:, 0], s.E)
    cel = float(np.max(R * An)) * 1.02; lo = W.min(0) - 1; dim = tuple(int(v) for v in ((W.max(0) - lo + 1) / cel).astype(int) + 1)
    g = _semis(C, t, R, An, lo, cel, dim); S, t, R, An = C[g], t[g], R[g] * (0.86 + 0.28 * rng.random(g.sum())), An[g]
    # gondolement du domaine : contours organiques plutot que des bissectrices droites
    e = np.median(R) * ondul
    Pw = W + np.stack([Fbm(W, ech3(e * 1.6), graine + 3 * k, 3) for k in range(3)], 1) * (gondole * tq[:, None])
    cel2 = cel * 1.45; dim2 = tuple(int(v) for v in ((W.max(0) - lo + 1) / cel2).astype(int) + 1)
    o, deb = _cases(S, lo, cel2, dim2); out = np.empty((len(W), 6)); dec = rng.normal(0, 1, len(S)).clip(-1.8, 1.8)
    _voronoi(Pw, S, t, R, An, o, deb, lo, cel2, dim2, out, None, dec)
    k = Pas(0.0, raccord, out[:, 0])
    return dict(bord=out[:, 0], graine=out[:, 1].astype(np.int64), long=out[:, 2] * k, decal=out[:, 3] * k, travers=out[:, 4], haut=np.clip(out[:, 5], -1.2, 1.2) * k, n=len(S))

@njit(parallel=True, **JIT)
def _phases(K, o, deb, lo, cel, dim, Kv, sig, ph, tours):
    """accorde les phases des noyaux voisins : les plis se raccordent, avec des fourches naturelles"""
    for _ in range(tours):
        q = ph.copy()
        for i in prange(len(K)):
            a = min(max(int((K[i, 0] - lo[0]) / cel), 0), dim[0] - 1); b = min(max(int((K[i, 1] - lo[1]) / cel), 0), dim[1] - 1); d = min(max(int((K[i, 2] - lo[2]) / cel), 0), dim[2] - 1)
            re = 0.0; im = 0.0
            for ii in range(max(a - 1, 0), min(a + 2, dim[0])):
                for jj in range(max(b - 1, 0), min(b + 2, dim[1])):
                    for kk in range(max(d - 1, 0), min(d + 2, dim[2])):
                        c = (ii * dim[1] + jj) * dim[2] + kk
                        for m in range(deb[c], deb[c + 1]):
                            j = o[m]; e0 = K[i, 0] - K[j, 0]; e1 = K[i, 1] - K[j, 1]; e2 = K[i, 2] - K[j, 2]
                            w = np.exp(-(e0 * e0 + e1 * e1 + e2 * e2) / (2 * sig[j] * sig[j]))
                            if w < 0.02: continue
                            f = Kv[i, 0] * Kv[j, 0] + Kv[i, 1] * Kv[j, 1] + Kv[i, 2] * Kv[j, 2]
                            sg = 1.0 if f >= 0 else -1.0            # lignes sans orientation
                            v = e0 * 0.5 * (Kv[i, 0] + sg * Kv[j, 0]) + e1 * 0.5 * (Kv[i, 1] + sg * Kv[j, 1]) + e2 * 0.5 * (Kv[i, 2] + sg * Kv[j, 2])
                            p = sg * q[j] + v
                            re += w * np.cos(p); im += w * np.sin(p)
            ph[i] = np.arctan2(im, re)

@njit(parallel=True, **JIT)
def _phaseur(P, K, o, deb, lo, cel, dim, Kv, sig, ph, R):
    for i in prange(len(P)):
        a = min(max(int((P[i, 0] - lo[0]) / cel), 0), dim[0] - 1); b = min(max(int((P[i, 1] - lo[1]) / cel), 0), dim[1] - 1); d = min(max(int((P[i, 2] - lo[2]) / cel), 0), dim[2] - 1)
        re = 0.0; im = 0.0; sw = 1e-9; rx = 0.0; ry = 0.0; rz = 0.0; prem = True
        for ii in range(max(a - 1, 0), min(a + 2, dim[0])):
            for jj in range(max(b - 1, 0), min(b + 2, dim[1])):
                for kk in range(max(d - 1, 0), min(d + 2, dim[2])):
                    c = (ii * dim[1] + jj) * dim[2] + kk
                    for m in range(deb[c], deb[c + 1]):
                        j = o[m]; e0 = P[i, 0] - K[j, 0]; e1 = P[i, 1] - K[j, 1]; e2 = P[i, 2] - K[j, 2]
                        w = np.exp(-(e0 * e0 + e1 * e1 + e2 * e2) / (2 * sig[j] * sig[j]))
                        if w < 0.015: continue
                        if prem:
                            s0 = 1.0 if Kv[j, 2] >= 0 else -1.0; rx = s0 * Kv[j, 0]; ry = s0 * Kv[j, 1]; rz = s0 * Kv[j, 2]; prem = False
                        sg = 1.0 if rx * Kv[j, 0] + ry * Kv[j, 1] + rz * Kv[j, 2] >= 0 else -1.0
                        p = sg * (ph[j] + e0 * Kv[j, 0] + e1 * Kv[j, 1] + e2 * Kv[j, 2])
                        re += w * np.cos(p); im += w * np.sin(p); sw += w
        R[i, 0] = np.arctan2(im, re); R[i, 1] = np.sqrt(re * re + im * im) / sw; R[i, 2] = abs(rz) / (np.sqrt(rx * rx + ry * ry + rz * rz) + 1e-9)

def plis_orientes(s, onde, rng, graine, travers=False, tours=14, bande=0.62, gondole=0.12, drape=0.0):
    """plis paralleles au fil de la peau (ou en travers) : bourrelets arrondis separes par des vallees vives ;
    drape > 0 : le pli pend sur celui du dessous (face basse raide, face haute douce).
    onde(Q, Nc) = longueur d'onde en metres. Renvoie hauteur dans [-1, 0.5], coherence [0, 1], distance au fond du pli (m)"""
    W = s.W; oq = onde(s.Q, s.Nc); nb_ = int(7 * (aires(s.W, s.F) / np.maximum(((0.62 * oq) ** 2)[s.F].mean(1), 1e-3)).sum())
    C, Cq, Cn = s.tirage(nb_, rng, 1 / oq ** 2); on = onde(Cq, Cn)
    lo = W.min(0) - 3; un = np.ones(len(C)); cel = float(on.max()) * 0.62; dim = tuple(int(v) for v in ((W.max(0) - lo + 3) / cel).astype(int) + 1)
    g = _semis(C, np.zeros_like(C), 0.62 * on, un, lo, cel, dim); K, Kq, Kn, on = C[g], Cq[g], Cn[g], on[g]
    t = s.flux(Kq, Kn); k = t if travers else np.cross(Kn, t)
    k = tourne(normer(k), Kq[:, 0], s.E) * (2 * math.pi / on)[:, None]
    sig = bande * on; cel = float(sig.max()) * 2.9; dim = tuple(int(v) for v in ((W.max(0) - lo + 3) / cel).astype(int) + 1)
    o, deb = _cases(K, lo, cel, dim); ph = rng.uniform(-math.pi, math.pi, len(K))
    _phases(K, o, deb, lo, cel, dim, k, sig, ph, tours)
    Pw = W + np.stack([Fbm(W, ech3(float(np.median(on)) * 1.4), graine + 3 * j, 3) for j in range(3)], 1) * (gondole * oq[:, None])
    R = np.empty((len(W), 3)); _phaseur(Pw, K, o, deb, lo, cel, dim, k, sig, ph, R)
    t = R[:, 0] / (2 * math.pi) + 0.5; h = np.abs(np.cos(R[:, 0] / 2)); tc = 0.24
    pend = np.where(t < tc, (np.clip(t / tc, 0, 1)) ** 0.7, 1 - np.clip((t - tc) / (1 - tc), 0, 1) ** 1.25)          # crete franche
    w = drape * Pas(0.25, 0.75, R[:, 2]); return (h * (1 - w) + pend * w) * 1.5 - 1.0, R[:, 1], np.minimum(t, 1 - t) * oq

@njit(parallel=True, **JIT)
def _fibres(X, W, T, d, a, n):
    """diffuse un bruit le long du fil de la peau : fibres fines, a la limite du maillage"""
    for _ in range(n):
        Y = X.copy()
        for i in prange(len(X)):
            s = Y[i] * 0.6; p = 0.6
            for j in range(d[i], d[i + 1]):
                k = a[j]; e0 = W[k, 0] - W[i, 0]; e1 = W[k, 1] - W[i, 1]; e2 = W[k, 2] - W[i, 2]
                c = (e0 * T[i, 0] + e1 * T[i, 1] + e2 * T[i, 2]) ** 2 / (e0 * e0 + e1 * e1 + e2 * e2 + 1e-12); c = c * c * c * c
                s += c * Y[k]; p += c
            X[i] = s / p
    return X

def fibres(s, corne, d, a, rng, longueur=16):
    T = tourne(s.flux(s.Q, s.Nc, corne), s.Q[:, 0], s.E)
    X = lissage(rng.normal(0, 1, (len(s.W), 1)), d, a, 0.6, 1)[:, 0]; X = _fibres(X, s.W, T, d, a, longueur)
    return np.clip(X / X.std(), -2.5, 2.5)

# =====================================================================================================
# 7. ZONES ET SCULPTURE
# =====================================================================================================
_ZC = np.array([-40, -16, -11.9, -9.4, -6.9, -4.6, -2.3, 0.5, 2.9, 4.5, 6.7, 9.9, 13.3, 16.6, 20, 40], float)
_XC = np.array([-6, -6, -5.5, -2.0, 2.9, 7.9, 13.0, 16.3, 19.8, 24.3, 27.7, 29.8, 30.5, 30.6, 30.8, 30.8], float)

def zones(Q, Nc, An):
    """poids des grandes regions de la peau, entre 0 et 1"""
    x, y, z = Q[:, 0], np.abs(Q[:, 1]), Q[:, 2]; TB = An[2]
    u = np.degrees(np.arctan2(y, x - PIVOT)); rho = np.hypot(x - PIVOT, y)
    I = lambda j: np.interp(u, _um, TB[:, j])
    delta = (z - I(0)) * I(1); b = I(2); pourtour = Pas(0.60, 0.80, rho / I(6))
    Zn = {}
    haut = np.maximum(Pas(-0.6, 0.6, delta), 0)
    bec = Pas(-0.6, 0.9, x - np.interp(z, _ZC, _XC)) * haut * Pas(-20, -12, x)
    xi = -delta / b; mand = (1 - haut) * (1 - Pas(0.95, 1.18, xi)) * pourtour * Pas(-26, -20, x)
    Zn["delta"], Zn["xi"], Zn["u"], Zn["rho"] = delta, xi, u, rho
    Zn["bec"], Zn["mand"] = bec, mand
    d = Q * [1, 1, 1]; d[:, 1] = y; d = d - OEIL_C; a, h = d @ OEIL_A, d @ OEIL_B
    r = np.sqrt((a / 1.35) ** 2 + h ** 2); face = Pas(9.0, 14.0, y)
    Zn["oeil"] = (1 - Pas(5.0, 8.5, r)) * face; Zn["r_oeil"] = r
    Zn["paupiere"] = (1 - Pas(2.6, 4.2, r)) * face
    Zn["arcade"] = np.exp(-(((x - 5) / 15) ** 2)) * Pas(11.5, 13.5, z) * (1 - Pas(18.5, 21, z)) * face
    Zn["cou"] = 1 - Pas(-44, -27, x)
    sommet = Pas(0.30, 0.62, Nc[:, 2])
    Zn["crane"] = sommet * (1 - Zn["cou"]) * (1 - bec)
    Zn["joue"] = Pas(0.45, 0.75, np.abs(Nc[:, 1])) * Pas(-30, -20, x) * (1 - Pas(14, 20, x)) * Pas(-17, -13, z) * (1 - Pas(9, 13, z)) * haut
    Zn["flanc"] = haut * (1 - bec) * (1 - Zn["cou"]) * (1 - Zn["crane"]) * (1 - Zn["joue"]) * (1 - Zn["oeil"]) * Pas(4, -14, x)
    Zn["gorge"] = (1 - haut) * (1 - mand) * (1 - Zn["cou"])
    Zn["gorge"] = np.maximum(Zn["gorge"], Zn["cou"] * Pas(-0.15, -0.55, Nc[:, 2]))
    return Zn

def fente_oeil(Q):
    """distance au bord de l'ouverture de l'oeil, comptee dans le plan de l'oeil (negative dans l'ouverture), et cote le long de son axe"""
    d = Q * [1, 1, 1]; d[:, 1] = np.abs(Q[:, 1]); d = d - OEIL_C; a, b = d @ OEIL_A, d @ OEIL_B
    return np.maximum(b - np.interp(a, _pa, FENTE[:, 0]), np.interp(a, _pa, FENTE[:, 1]) - b) * 0.85, d @ OEIL_N, np.linalg.norm(d, axis=1)

def garde_oeil(Q):
    """0 au bord des paupieres et dans la loge du globe, 1 ailleurs : protege la fente palpebrale sans lisser les plis qui l'entourent"""
    f, n, r = fente_oeil(Q)
    return np.where(n > 1.0, np.where(r < 14, Pas(0.45, 1.35, f), 1.0) * Pas(OEIL_R + 0.15, OEIL_R + 0.55, r), Pas(OEIL_R + 0.2, OEIL_R + 0.6, r))

def sculpte(s, An, rng, d, a, fin=True, journal=True):
    """applique les trois passes de relief ; renvoie positions et champs utiles aux couleurs"""
    Q, Nc = s.Q, s.Nc; Z = zones(Q, Nc, An); x, y, z = Q[:, 0], Q[:, 1], Q[:, 2]; ay = np.abs(y); n = len(Q)
    garde = garde_oeil(Q)
    lisse_corne = np.maximum(Z["bec"], 0.85 * Z["mand"])
    bouche = np.exp(-(Z["delta"] / 0.55) ** 4) * Pas(0.55, 0.75, Z["rho"] / np.interp(Z["u"], _um, An[2][:, 6])) * (1 - Pas(119, 124, Z["u"])) * Pas(-26, -20, x)
    garde = garde * (1 - 0.85 * bouche)                                                             # rien ne pousse dans la fente de la bouche
    # ---------------------------------------------------------------- passe 1 : grandes formes
    creux, bombe = creuse(Q, echantillonne_plis(PLIS, An, rng))
    trait, epaule = creuse(Q, echantillonne_releve(An, rng), rayon=1.9, k=16)
    trait, epaule = trait * (1 - 0.30 * lisse_corne), epaule * (1 - 0.40 * lisse_corne)
    gerce, levre_g = creuse(Q, echantillonne_plis(ramifier(GERCES), An, rng, mou=0.07, franc=0.9, effile=True), rayon=2.2, k=18)                             # les fentes du bec, franches, aux bords uses
    garde_g = garde_oeil(Q) * (1 - 0.45 * bouche)                                                     # elles entament la levre
    mos, dens = mosaique(rng); mos, dens = _lit_vue(mos, Q, Nc), _lit_vue(dens, Q, Nc)
    plq = champ_plaques(Q, Nc, PLAQUES); tendu = 1 - np.maximum(0.72 * masque_vue(Q, Nc, [_PA, _PB, _PC], 3.0), 0.55 * masque_vue(Q, Nc, [_PD], 3.0))
    rec = np.interp(z, _ZC, _XC) - x
    peau = np.where(rec > -0.4, np.exp(-np.clip(rec, 0, None) / 2.4), 0) * Pas(-0.4, 0.5, rec) * Pas(1.0, 4.0, Z["delta"]) * Pas(-12, -8, z)
    h1 = -1.5 * creux + bombe + plq + 0.45 * peau
    # longs plis de la gorge et du cou, dans le fil
    onde1 = lambda q, nn: (7.0 + 4.5 * Pas(-30, -60, q[:, 0]) - 2.4 * Pas(-25, 10, q[:, 0])) * (1 + 1.1 * Fbm(q, ech3(30.0), 303, 2)).clip(0.55, 1.6)
    f1, c1, dv = plis_orientes(s, onde1, rng, 301, tours=18, gondole=0.24, drape=0.6)
    inegal = lambda e, g: 0.22 + 1.15 * Pas(-0.26, 0.34, Fbm(s.W, ech3(e), g, 2)) ** 1.3
    carre = Pas(-44, -72, x); amp1 = (1.45 * Z["cou"] * (1 - 0.45 * carre) * (0.55 + 0.45 * Pas(0.6, -0.1, Nc[:, 2])) + 1.15 * Z["gorge"] * (1 - Z["cou"]) * (1 - 0.8 * Pas(14, 26, x))) * inegal(17.0, 311)
    h1 += amp1 * (f1 - (0.42 - 0.17 * Z["cou"]) * np.exp(-dv / 0.42)) * Pas(0.05, 0.45, c1)                               # fond de pli incise
    # grands drapes : la peau lache de la gorge et de l'encolure, quatre ou cinq rouleaux par flanc, que les plis suivent
    onde0 = lambda q, nn: (13.0 + 5.0 * Pas(-35, -75, q[:, 0])) * (1 + 0.5 * Fbm(q, ech3(40.0), 323, 2)).clip(0.7, 1.4)
    f0, c0, _ = plis_orientes(s, onde0, rng, 321, tours=20, gondole=0.16, drape=0.8)
    h1 += 1.25 * np.maximum(Z["cou"], 0.8 * Z["gorge"]) * (1 - 0.8 * Pas(10, 24, x)) * inegal(30.0, 325) ** 0.7 * (f0 + 0.25) * Pas(0.05, 0.45, c0)
    h1 *= garde
    if journal: dire("  passe 1", "%.2f %.2f" % (h1.min(), h1.max()))
    W1 = s.W + s.N * h1[:, None]; N1 = normales(W1, s.F)
    # ---------------------------------------------------------------- passe 2 : plaques et rides
    frotte = np.clip(0.9 * Z["gorge"] * (1 - Z["cou"]) + 0.8 * Pas(-58, -72, x) + 0.6 * Z["cou"] * Pas(-0.1, -0.5, Nc[:, 2]), 0, 1)           # sous la machoire, au ras de la carapace, sous le cou
    plage = Pas(0.02, 0.26, Fbm(s.W, ech3(13.0), 405, 3)) * (1 - 0.9 * frotte)
    plage2 = Pas(0.06, 0.30, Fbm(s.W, ech3(9.0), 407, 3)) * (1 - frotte)
    def taille(q, nn):
        zz = zones(q, nn, An)
        t = 3.3 + 2.0 * zz["crane"] - 1.0 * zz["arcade"] - 1.2 * zz["oeil"] + 2.0 * zz["cou"] + 0.5 * zz["joue"] + 0.9 * zz["gorge"] * (1 - zz["cou"]) + 2.6 * Pas(-44, -76, q[:, 0])
        return t * (1 + (0.5 + 0.5 * zz["cou"]) * Fbm(q, ech3(14.0), 351, 2)).clip(0.5, 1.6)
    def allonge(q, nn):
        zz = zones(q, nn, An); return 1.3 + 1.1 * zz["cou"] + 1.9 * zz["gorge"] * (1 - zz["cou"]) + 1.5 * zz["crane"] + 0.8 * zz["flanc"]
    v1 = plaques_voronoi(s, taille, allonge, rng, 401, gondole=0.42)
    if journal: dire("  plaques :", v1["n"])
    force = np.clip(0.62 + 1.1 * Fbm(s.W, ech3(5.5), 411, 3), 0.08, 1.2)
    a2 = 0.95 * Z["crane"] + 0.35 * Z["arcade"] + 0.64 * Z["cou"] + 0.45 * Z["gorge"] * (1 - Z["cou"]) + 0.22 * Z["joue"] + 0.60 * Z["flanc"]
    a2 = np.clip(a2, 0, 0.98) * (1 - lisse_corne) * (1 - 0.9 * Z["oeil"]) * (1 - 0.72 * dens)
    larg = (0.46 + 0.14 * Z["crane"] - 0.12 * Z["cou"]) * np.clip(1 + 1.5 * Fbm(s.W, ech3(7.0), 413, 2), 0.45, 1.9)        # joints fins ici, ouverts la
    fil = np.maximum(Z["cou"], Z["gorge"]); force = force * (1 - (0.72 - 0.30 * Z["cou"]) * fil * v1["travers"])        # joints en travers estompes
    h2 = -a2 * force * (1 + 0.15 * Z["cou"]) * np.exp(-v1["bord"] / larg) + a2 * (0.22 - 0.12 * fil) * v1["decal"] - 0.24 * Z["cou"] * v1["haut"]
    h2 += a2 * (0.10 + 0.34 * Z["cou"] * (0.45 + 0.55 * carre)) * np.clip(v1["long"], -1, 1)                   # les ecailles se chevauchent, de plus en plus vers l'epaule
    h2 += 0.62 * np.maximum(Z["cou"], 0.5 * Z["gorge"]) * (1 - np.exp(-(v1["bord"] / 1.5) ** 1.5)) * np.clip(0.45 + 1.1 * Fbm(s.W, ech3(13.0), 415, 2), 0.1, 1)     # dos arrondi, use
    h2 += Z["crane"] * (1 - lisse_corne) * (0.46 * (1 - np.exp(-(v1["bord"] / 1.2) ** 1.6)) - 0.20)              # ecussons bombes sur le crane
    # traits fins et cases qu'ils delimitent
    cote = np.maximum(Z["arcade"], Z["crane"])
    trait = trait * (1 + 0.55 * np.maximum(Z["arcade"], 0.7 * Z["oeil"] * (1 - Z["paupiere"])))                  # l'arcade porte trois ou quatre plis lourds
    h2 += -trait + 0.38 * epaule + mos * np.maximum(dens, 0.45) * (0.19 * Z["joue"] + 0.20 * lisse_corne + 0.17 * cote + 0.12 * Z["flanc"] + 0.12 * Z["gorge"]) * (1 - Z["oeil"])
    # sous-plaques, a l'interieur des grandes
    v1b = plaques_voronoi(s, lambda q, nn: (1.75 - 0.5 * zones(q, nn, An)["oeil"]) * (1 + 0.4 * Fbm(q, ech3(9.0), 451, 2)), lambda q, nn: 1.35 + 1.4 * zones(q, nn, An)["cou"] + 0.8 * zones(q, nn, An)["gorge"], rng, 461, gondole=0.45)
    fb = np.clip(0.42 + 1.4 * Fbm(s.W, ech3(4.0), 471, 3), 0, 1.1)
    h2 += -(0.27 - 0.13 * Z["cou"] - 0.17 * Z["crane"]) * np.clip(a2 * 1.5, 0, 1) * (0.12 + 0.88 * plage) * fb * np.exp(-v1b["bord"] / (0.26 + 0.06 * Z["cou"])) + (0.045 + 0.02 * Z["cou"]) * a2 * v1b["decal"]
    # rides fines dans le fil : paupieres, arcade, front, joue
    onde3 = lambda q, nn: 1.55 - 0.45 * zones(q, nn, An)["oeil"] + 0.5 * zones(q, nn, An)["cou"]
    f3, c3, _ = plis_orientes(s, onde3, rng, 431, tours=10, gondole=0.25)
    f4, c4, _ = plis_orientes(s, lambda q, nn: 2.9 * (1 + 1.2 * Fbm(q, ech3(22.0), 433, 2)).clip(0.6, 1.6), rng, 435, tours=12, gondole=0.3, drape=0.7)
    h2 += 0.15 * np.maximum(0.45 * Z["cou"], 1.0 * Z["gorge"] * (1 - 0.8 * Pas(14, 26, x))) * f4 * Pas(0.05, 0.45, c4) * inegal(9.0, 437)
    a3 = (0.09 * Z["oeil"] * (1 - Z["paupiere"]) + 0.07 * Z["arcade"] + 0.045 * Z["crane"] + 0.045 * Z["flanc"] + 0.05 * Z["cou"] + 0.08 * Z["gorge"] * (1 - Z["cou"]) + 0.05 * Z["joue"]) * (1 - lisse_corne)
    h2 += a3 * f3 * Pas(0.05, 0.5, c3) * (0.5 + 0.9 * Pas(-0.3, 0.3, Fbm(s.W, ech3(6.0), 441, 2)))
    h2 = (h2 + trait - 0.38 * epaule) * tendu - trait + 0.38 * epaule
    # la corne : longues cannelures molles de haut en bas, et la marche d'une plaque a l'autre de part et d'autre de chaque gerce
    arc = np.radians(Z["u"]) * Z["rho"] + np.where(y < 0, 37.0, 0.0)
    cannel = Crete(np.stack([arc + 1.1 * Fbm(s.W, ech3(9.0), 481, 2), z, 0 * z], 1), ech3(3.6, 30.0, 1.0), 483, 2, gain=0.45) * np.clip(0.4 + 1.5 * Fbm(s.W, ech3(10.0), 485, 2), 0, 1.1)
    h2 -= 0.06 * lisse_corne * cannel
    h2 = h2 * garde - (gerce - 0.30 * levre_g) * garde_g
    if journal: dire("  passe 2", "%.2f %.2f" % (h2.min(), h2.max()))
    W2 = W1 + N1 * h2[:, None]; N2 = normales(W2, s.F)
    # ---------------------------------------------------------------- passe 3 : fissures, grain, usure
    h3 = (0.046 - 0.006 * Z["cou"] - 0.012 * Z["paupiere"] - 0.036 * lisse_corne - 0.014 * Z["joue"]) * 1.35 * fibres(s, lisse_corne, d, a, rng) * np.clip(0.75 + 1.2 * Fbm(s.W, ech3(7.0), 503, 2), 0.2, 1.4)
    v2 = plaques_voronoi(s, lambda q, nn: 0.85 + 0.35 * zones(q, nn, An)["cou"], lambda q, nn: 1.3 + 0 * q[:, 0], rng, 501, gondole=0.4) if fin else None
    if v2 is not None:
        f = np.clip(0.35 + 1.5 * Fbm(s.W, ech3(3.2), 511, 3), 0, 1) * plage2
        h3 -= (0.085 - 0.015 * Z["cou"]) * (1 - 0.92 * lisse_corne) * (1 - 0.7 * Z["paupiere"]) * f * np.exp(-v2["bord"] / 0.13)
    h3 += (0.13 - 0.05 * Z["cou"] - 0.05 * lisse_corne) * Fbm(s.W, ech3(2.4), 521, 5) + (0.05 - 0.025 * lisse_corne) * Fbm(s.W, ech3(0.8), 523, 3)
    # pierre taillee par le temps : meplats inclines, eclats le long des aretes
    v4 = plaques_voronoi(s, lambda q, nn: 2.6 * (1 + 0.5 * Fbm(q, ech3(11.0), 551, 2)), lambda q, nn: 1.4 + 0 * q[:, 0], rng, 561, gondole=0.5)
    plat = (1 - 0.6 * Z["crane"]) * (v4["decal"] * 0.05 + 0.12 * np.clip(v4["long"], -1, 1) * np.sign(np.sin(v4["graine"] * 12.9898)) - 0.05 * np.exp(-v4["bord"] / 0.20))
    h3 += plat * (0.35 + 0.05 * lisse_corne) * (1 - Z["paupiere"]) * np.clip(0.5 + 1.4 * Fbm(s.W, ech3(8.0), 571, 2), 0, 1)
    ecl = np.clip(Fbm(s.W, ech3(1.6, 1.6, 1.1), 581, 4) - 0.10, 0, 0.35)
    arete = np.exp(-((Z["delta"] - 0.35) / 0.55) ** 2) + 0.8 * np.exp(-((Z["delta"] + 0.55) / 0.5) ** 2)
    h3 -= 1.1 * ecl * arete * Pas(-8, 0, x)
    # corne : stries verticales et lignes de croissance paralleles au bord
    arc = np.radians(Z["u"]) * Z["rho"]; cote = np.where(y < 0, 37.0, 0.0)
    ond = 0.9 * Fbm(s.W, ech3(6.0), 535, 3)
    stries = Crete(np.stack([arc + cote + ond, z, 0 * z], 1), ech3(2.1, 13.0, 1.0), 531, 4, gain=0.6) * np.clip(0.45 + 1.6 * Fbm(s.W, ech3(7.0), 537, 3), 0, 1.2)
    croiss = Fbm(np.stack([Z["delta"], arc + cote, 0 * z], 1), ech3(1.1, 26.0, 1.0), 541, 3)
    h3 += lisse_corne * (-0.055 * stries + 0.06 * croiss + 0.10 * Fbm(s.W, ech3(5.0, 5.0, 8.0), 543, 3))
    # croute de la concretion, sur l'arete droite du bec
    cr = Pas(27, 31, x) * Pas(-2.0, 0.5, z) * (1 - Pas(16.0, 18.5, z)) * Pas(-10.6, -12.6, y) * np.clip(0.45 + 1.7 * Fbm(s.W, ech3(4.0), 545, 2), 0, 1)
    h3 += cr * (.45 * (1 - np.exp(-(v4["bord"] / 0.55) ** 1.4)) * (0.65 + 0.3 * v4["decal"]) + 0.25 * Fbm(s.W, ech3(1.6), 547, 3))
    h3 *= (0.3 + 0.7 * garde) * (0.35 + 0.65 * tendu)
    if journal: dire("  passe 3", "%.2f %.2f" % (h3.min(), h3.max()))
    W3 = W2 + N2 * h3[:, None]
    return W3, dict(Z=Z, garde=garde, creux=creux, v1=v1, force=force, a2=a2, trait=trait, h=(h1, h2, h3), gerce=gerce, mos=mos)

# =====================================================================================================
# 8. OCCLUSION, MOUSSE, LICHEN, CORNE
# =====================================================================================================
@njit(parallel=True, **JIT)
def _occlusion_champ(W, N, A):
    """occlusion a grande echelle lue dans le champ de distance : on avance le long de la normale"""
    n = A[0].shape[0]; R = np.empty(len(W)); d = np.array([0.8, 1.6, 3.2, 6.4, 12.0]); p = np.array([0.30, 0.26, 0.20, 0.14, 0.10])
    for i in prange(len(W)):
        o = 0.0
        for k in range(5):
            f = tete_monde(W[i, 0] + d[k] * N[i, 0], W[i, 1] + d[k] * N[i, 1], W[i, 2] + d[k] * N[i, 2], 0, n, *A)
            o += p[k] * min(max(1 - f / (0.78 * d[k]), 0.0), 1.4)
        R[i] = o
    return R

def creux_multi(W, N, d, a, echelles):
    """profondeur sous la surface lissee, a plusieurs echelles : positif au fond des plis"""
    out = []; X = W.copy(); fait = 0
    for t in echelles:
        X = lissage(X, d, a, 0.6, t - fait); fait = t
        out.append(((X - W) * N).sum(1))
    return out

def pousse_mousse(s, W, N, C, d, a, rng):
    """ou pousse la mousse, et son relief en coussins ; renvoie masque [0,1] et epaisseur (m)"""
    Q, Nc, Z = s.Q, s.Nc, C["Z"]; x, y, z = Q.T; ay = np.abs(y); g = (y < 0) * 57.0
    haut_monde = lissage(N.copy(), d, a, 0.6, 14)[:, 2]
    axe = np.interp(x, [-90, -45, -25, 0, 30], [-10, -9, -6, -2, 2]); th = np.arctan2(ay, z - axe); arc = th * 26.0     # distance au sommet (m)
    # tablier de mousse : nuque et dos du cou, avec des coulees etroites qui suivent la pente
    xb = x + 2.2 * Fbm(s.W, ech3(9.0), 611, 3) + g
    larges = Pas(-0.10, 0.45, Fbm(np.stack([xb, 0 * x, 0 * x + 3.7], 1), ech3(15.0), 613, 2))
    fines = Crete(np.stack([xb, arc * 0.05, 0 * x], 1), ech3(4.4, 9.0, 1.0), 617, 2) ** 2.0
    bordure = 1.6 * Fbm(s.W, ech3(3.0), 621, 4) + 0.8 * Fbm(s.W, ech3(0.9), 623, 3)
    base = np.interp(x, [-170, -120, -80, -50, -36, -24, -10, 6, 20, 30], [9, 10.5, 12.0, 14.0, 15.0, 13.0, 7.5, 2.0, -4, -12])
    long_ = base + larges * np.interp(x, [-120, -60, -38, -20, 0], [6, 9, 6, 3, 1]) + fines * (0.45 + larges) * np.interp(x, [-120, -75, -45, -28, -8], [12, 20, 16, 8, 1])
    ret = np.clip(C["creux_s"] / 0.35, -1, 1); bordure = bordure + 0.55 * ret                             # le creux retient, l'arete affleure
    m = Pas(-0.9, 0.9, long_ + 3.2 * bordure - arc)
    trous = Pas(-0.20, 0.02, Fbm(s.W, ech3(9.0), 631, 4) + 0.15 * ret + 0.12 * Pas(-10, -30, x) - 0.05 * Pas(-60, -100, x))
    m *= trous
    # echarpe : elle nait derriere l'arcade, passe derriere la joue et tombe en biais sur le flanc du cou
    cen = np.interp(x, [-62, -53, -48, -43, -38, -34, -28, -20, -12, -5], [58, 54, 48, 43, 38, 31.5, 25.5, 22, 18.5, 17]); dl = np.interp(x, [-60, -53, -48, -43, -38, -34, -28, -20, -12, -5], [-4, 2, 7, 10, 10.5, 9.5, 11.5, 13.5, 10, -1])
    q = arc - cen + 9.0 * Fbm(s.W, ech3(13.0), 635, 3); bas_ = dl + 2.5 * larges + fines ** 1.1 * (0.45 + 0.8 * larges) * np.interp(x, [-64, -50, -37, -30, -14], [14, 26, 22, 7, 3])
    ech_ = Pas(-0.9, 0.9, np.minimum(bas_ - q, 0.9 * dl + q) + 3.4 * bordure) * Pas(-0.30, -0.08, Fbm(s.W, ech3(8.0), 633, 4) + 0.10 * ret) * Pas(-1, 3, dl); m = np.maximum(m, ech_)
    # plaques eparses sur le crane et le museau, dans les replats et les creux
    creux = np.clip(C["creux_s"] / 0.35, 0, 1)
    ep = Fbm(s.W, ech3(6.0), 641, 4) + 0.42 * creux + 0.75 * (haut_monde - 0.80) + 0.16 * Pas(18, -30, x) - 0.45 * Z["bec"]
    m = np.maximum(m, Pas(0.16, 0.30, ep) * Pas(0.35, 0.6, haut_monde) * (1 - Z["cou"] * 0.4))
    # couture du bec : un filet de mousse au fond du sillon
    cout, _ = creuse(Q, echantillonne_plis(PLIS[:1], C["An"], np.random.default_rng(5)), rayon=3.0)
    fil = cout / 0.95 * Pas(4, 16, x) * (0.75 + 0.9 * Fbm(s.W, ech3(4.0), 651, 3))
    m = np.maximum(m, Pas(0.30, 0.52, fil))
    # haut de la joue, entre les plaques, et filets dans les creux tournes vers le haut
    v = C["v1"]["bord"]; cr = np.exp(-v / 0.6) * C["force"]
    m = np.maximum(m, Pas(0.42, 0.72, cr + 0.7 * Fbm(s.W, ech3(8.0), 661, 3) - 0.25 + 0.35 * haut_monde) * Pas(0.05, 0.35, haut_monde) * (1 - Z["bec"]) * Pas(-90, -60, -np.abs(x)) )
    m *= (1 - Z["mand"]) * (1 - Z["paupiere"]) * (1 - 0.95 * Z["oeil"]) * Pas(-0.75, -0.30, haut_monde)
    m = Pas(0.30, 0.70, m + 0.22 * Fbm(s.W, ech3(1.1), 665, 3))                                          # bord net mais dechiquete
    # relief : buttes, coussins de tailles melees, touffes ; sur les pentes, meches qui tombent
    v3 = plaques_voronoi(s, lambda q, nn: 0.50 * (1 + 0.9 * Fbm(q, ech3(4.0), 671, 2)).clip(0.6, 1.8), lambda q, nn: 1.4 + 0 * q[:, 0], rng, 681, gondole=0.55)     # une feuille de mousse ne fait jamais dix metres
    cous = 1 - np.exp(-(v3["bord"] / 0.17) ** 1.5); pente = 1 - Pas(0.40, 0.80, haut_monde)
    aval = Surface(s.W, s.F, s.N, Q, s.E, lambda q, nn, corne=None: normer(np.stack([nn[:, 0] * nn[:, 2], nn[:, 1] * nn[:, 2], nn[:, 2] ** 2 - 1], 1)))       # fil = ligne de pente
    v5 = plaques_voronoi(aval, lambda q, nn: 0.58 * (1 + 0.9 * Fbm(q, ech3(5.0), 673, 2)).clip(0.6, 1.7), lambda q, nn: 3.0 + 0 * q[:, 0], rng, 683, gondole=0.6)   # meches qui se recouvrent
    meche = Crete(np.stack([x + g + 0.7 * Fbm(s.W, ech3(2.5), 691, 2), arc, 0 * x], 1), ech3(0.95, 8.0, 1.0), 693, 3)
    brins = Crete(np.stack([x + g + 0.35 * Fbm(s.W, ech3(1.6), 695, 2), arc, 0 * x], 1), ech3(0.40, 3.6, 1.0), 701, 2)      # fils serres
    bourgeon = 1 - 1.9 * np.abs(Fbm(s.W, ech3(5.2), 697, 5, gain=0.62)); touffe = Fbm(s.W, ech3(0.95), 699, 3, gain=0.7)
    e = 0.30 + 0.60 * bourgeon.clip(0, 1) ** 1.3 + 0.25 * ret.clip(0, 1) + (1 - pente) * (0.10 * cous + 0.34 * touffe) + pente * (0.30 * meche + 0.17 * brins + 0.30 * touffe + 0.20 * v5["long"].clip(-1, 1) - 0.15 * np.exp(-(v5["bord"] / 0.14) ** 1.5))
    dedans = lissage(m[:, None].copy(), d, a, 0.6, 40)[:, 0]                                            # l'epaisseur monte en s'eloignant du bord
    e = (np.clip(e, 0.10, 1.9) + 0.45 * ech_) * Pas(0.10, 0.90, m) * (0.25 + 0.75 * Pas(0.35, 0.95, dedans))
    e *= 1 - 0.45 * Pas(-20, 5, x)                                                                      # plus fine sur le crane
    return m, e

def lichen(s, C, m):
    """taches turquoise : grandes plaques de la joue, puis eclaboussures plus rares ailleurs"""
    Q, Nc, Z = s.Q, s.Nc, C["Z"]; x, y, z = Q.T
    A = masque_vue(Q, Nc, [_PA], 7.0) * 1.25; B = masque_vue(Q, Nc, [_PB], 7.0) * 1.0; D = masque_vue(Q, Nc, [_PC, [(596, 200), (640, 190), (690, 246), (660, 262), (640, 236)]], 6.0) * 0.6
    P = np.stack([x + 0.4 * z, np.abs(y) + (y < 0) * 31, z * 0.55], 1)                              # taches etirees vers le bas
    n = Fbm(P, ech3(5.0), 711, 5, gain=0.58) + 0.55 * Fbm(P, ech3(1.5, 1.5, 4.0), 715, 4, gain=0.6); fin = Fbm(s.W, ech3(1.2), 713, 4)
    zone = np.maximum(np.maximum(A, B), D)
    cou = 0.34 * Z["cou"] * Pas(-0.2, 0.3, Nc[:, 1] * np.sign(y)) * Pas(-105, -50, x) + 0.16 * Z["joue"] + 0.22 * Z["arcade"] + 0.10 * Z["crane"]
    l = Pas(0.00, 0.30, 1.15 * n + 0.35 * fin + 0.46 * zone - 0.24) * Pas(0.05, 0.3, zone)
    l = np.maximum(l, 0.85 * Pas(0.10, 0.30, n + 0.4 * fin + cou - 0.30) * Pas(0.0, 0.2, cou))
    return np.clip(l * (1 - 0.9 * m) * (1 - 0.92 * Z["bec"]) * (1 - 0.75 * Z["mand"]) * (1 - Z["oeil"] * 0.8), 0, 1)

def couleurs(s, W, F, C, m, l, d, a, A):
    """R exposition, V mousse, B lichen, A corne : valeurs lineaires entre 0 et 1"""
    N = normales(W, F); occ = _occlusion_champ(s.W + s.N * 0.3, s.N, A)
    c = creux_multi(W, N, d, a, (3, 12, 45))
    cav = 0.55 * np.clip(c[0] / 0.05, -0.6, 1) + 0.75 * np.clip(c[1] / 0.16, -0.5, 1) + 0.6 * np.clip(c[2] / 0.45, -0.4, 1)
    R = np.clip(0.80 - 0.42 * cav, 0, 1) * np.clip(1.04 - 0.95 * occ, 0.02, 1)
    traits = np.clip(C["creux"] / 0.95, 0, 1) ** 1.5 * 0.55 + np.clip(C["trait"] / 0.55, 0, 1) ** 1.2 * 0.55 + np.clip(C["a2"], 0, 1) * C["force"] * np.exp(-(C["v1"]["bord"] / 0.22) ** 2) * (0.55 - 0.25 * C["Z"]["cou"])
    traits = traits + 0.75 * np.clip(C["gerce"] / 0.34, 0, 1) ** 1.2
    R *= 1 - np.clip(traits, 0, 0.88) * (1 - m)
    Z = C["Z"]; corne = np.maximum(Z["bec"], Z["mand"] * (1 - 0.18 * np.clip(Z["xi"], 0, 1)) * Pas(-22, -8, s.Q[:, 0]))
    R *= 1 + 0.16 * np.clip(C["mos"], -1, 1) * corne
    bord = np.exp(-(Z["delta"] / 1.6) ** 2) * Pas(-6, 0, s.Q[:, 0]) * Pas(0.6, 0.8, Z["rho"] / np.interp(Z["u"], _um, A[6][:, 6]))
    corne = np.maximum(corne, 0.9 * bord) * (1 - m)
    return np.clip(np.stack([R, m, l, corne], 1), 0, 1), N

# =====================================================================================================
# 9. YEUX
# =====================================================================================================
REGARD_AVANT, REGARD_BAS = 18.0, 2.5        # degres : vers le bec depuis le flanc, et vers le bas (negatif : vers le haut)
IRIS_R = 4.00                               # rayon de l'iris (m) ; en UV : 0,5 * 3,45 / 6,6 = 0,261

def oeil(E, cote):
    """globe ferme : sphere en anneaux autour de l'axe du regard, cornee bombee, UV de face centrees sur la pupille"""
    a, b = math.radians(REGARD_AVANT), math.radians(REGARD_BAS)
    n = np.array([[math.sin(a) * math.cos(b), cote * math.cos(a) * math.cos(b), -math.sin(b)]])
    c = OEIL_C * [1, cote, 1]; C = replie(c[None], E)[0]
    ax = normer(tourne(n, c[:1], E))[0]; h = np.array([0, 0, 1.0]); h = h - (h @ ax) * ax; h /= np.linalg.norm(h); d = np.cross(h, ax)
    nt, nf = 72, 128                                                  # anneaux, meridiens
    th = np.concatenate([np.linspace(0, 40, 41)[1:], np.linspace(40, 180, nt - 40 + 1)[1:-1]]) * math.pi / 180
    ph = np.arange(nf) * 2 * math.pi / nf
    r = OEIL_R + 0.34 * np.clip(1 - (th / math.radians(38)) ** 2, 0, None) ** 1.6
    P = (np.cos(th)[:, None, None] * ax + np.sin(th)[:, None, None] * (np.cos(ph)[None, :, None] * d + np.sin(ph)[None, :, None] * h)) * r[:, None, None]
    V = np.concatenate([[ax * (OEIL_R + 0.34)], P.reshape(-1, 3), [-ax * OEIL_R]])
    ruv = np.where(th <= math.pi / 2, 0.5 * np.sin(th), 1 - 0.5 * np.sin(th))
    uv = np.concatenate([[[0.5, 0.5]], (0.5 + ruv[:, None, None] * np.stack([np.cos(ph), np.sin(ph)], 1)[None]).reshape(-1, 2), [[1.5, 0.5]]])
    m = len(th); i = np.arange(nf); j = (i + 1) % nf; F = [np.stack([0 * i, 1 + i, 1 + j], 1)]
    for k in range(m - 1):
        p, q = 1 + k * nf, 1 + (k + 1) * nf; F += [np.stack([p + i, q + i, q + j], 1), np.stack([p + i, q + j, p + j], 1)]
    F += [np.stack([1 + (m - 1) * nf + i, 0 * i + len(V) - 1, 1 + (m - 1) * nf + j], 1)]
    return V, np.concatenate(F).astype(np.int32), uv, C, ax

# =====================================================================================================
# 10. ETAGE « TETE » : de la surface lisse au maillage colore
# =====================================================================================================

def maillage_fin(E, brouillon=False):
    """surface lisse subdivisee par zones : 0,13 m d'arete sur la tete et le cou proche du quai, 0,26 m ailleurs (brouillon : 0,25)"""
    V, F, N, A = maille_base(E, brouillon)
    Q = Deplie(V, *A[:4]); c = Q[F].mean(1)
    choix = np.ones(len(F), bool) if brouillon else c[:, 0] > -80                                     # tout ce qui depasse de la carapace
    V, F, (N,) = subdivise(V, F, choix, [N]); N = _projette(V, A, 2, 0.03)
    dire("surface lisse : %d sommets, %d triangles" % (len(V), len(F)))
    return V, F, N, A

def construit_tete(E, base):
    V, F, N, A = base; rng = np.random.default_rng(GRAINE)
    s = Surface(V, F, N, Deplie(V, *A[:4]), E); An = A[4:]; d, a = voisinage(F, len(V))
    W, C = sculpte(s, An, rng, d, a); C["An"] = An; N3 = normales(W, F)
    n = 25 if np.linalg.norm(V[F[:300, 0]] - V[F[:300, 1]], axis=1).mean() > 0.2 else 90
    C["creux_s"] = creux_multi(W, N3, d, a, (n,))[0]
    m, e = pousse_mousse(s, W, N3, C, d, a, rng); dire("  mousse : %.0f %% de la surface" % (100 * m.mean()))
    X = lissage(W.copy(), d, a, 0.6, 12 if n == 25 else 40); k = 0.85 * Pas(0.15, 0.8, m)[:, None]     # la mousse nappe les petits creux
    W = W * (1 - k) + X * k + normales(X, F) * e[:, None]; del X; W = deplisse(W, F, d, a)
    l = lichen(s, C, m); col, N4 = couleurs(s, W, F, C, m, l, d, a, A); dire("  couleurs")
    return dict(W=W, F=F, col=col, N=N4, Q=s.Q, V=V, creux=C["creux"], E=E)

# =====================================================================================================
# 11. MOUSSE PENDANTE : points d'accroche
# =====================================================================================================
def points_mousse(T, An, rng):
    """choisit des points d'accroche pour franges et lianes ; T = maillage colore (W, Q, N, col)"""
    W, Q, N, V = T["W"], T["Q"], T["N"], T["col"][:, 1]; x, y, z = Q.T; ay = np.abs(y)
    Z = zones(Q, tourne(N, x, T["E"], True), An); xi, dl = Z["xi"], Z["delta"]
    surplomb = Pas(-0.10, -0.55, N[:, 2]); flanc = Pas(0.70, 0.30, np.abs(N[:, 2]))      # regarde vers le bas ; vers le cote
    # lisiere basse de la mousse : de la mousse ici et au-dessus, de la pierre au-dessous
    lis = np.zeros(len(W)); i = np.nonzero((flanc > 0.2) & (x < -4) & (V > 0.5))[0]; arbre = cKDTree(W[::5]); v = V[::5]
    lit = lambda dz: v[arbre.query(W[i] + [0, 0, dz], k=6, workers=FILS)[1]].mean(1)
    lis[i] = Pas(0.45, 0.1, lit(-1.6)) * Pas(0.4, 0.8, lit(1.2))
    paquets = Pas(0.02, 0.16, Fbm(W, ech3(6.5), 911, 2))                                                # les franges pendent en touffes
    # nom : poids, nombre, longueurs mini et maxi, ecart mini entre deux points (m)
    zone = {
        "menton": (surplomb * paquets * (dl < 0) * Pas(13, 19, x) * Pas(13, 9, ay) * (xi > 1.35), 44, 2.0, 15.0, 1.2),
        "machoire": (np.exp(-((xi - 1.02) / 0.16) ** 2) * (dl < 0) * Pas(-24, -16, x) * Pas(4, -4, x) * Pas(-0.02, -0.25, N[:, 2]), 14, 1.5, 5.5, 2.3),
        "gorge": (surplomb * paquets * np.maximum(Z["gorge"], Z["mand"]) * Pas(-62, -40, x) * Pas(16, 4, ay) * Pas(19, 13, x) * (xi > 1.25), 70, 2.0, 12.0, 1.6),
        "arcade": (np.exp(-((Z["r_oeil"] - 5.6) / 0.8) ** 2) * (z > 13.2) * (ay > 14) * (np.abs(x - 7) < 9), 10, 1.0, 2.2, 1.6),
        "plaques": (np.clip(T["creux"] / 0.8, 0, 1) * Pas(-26, -20, x) * (1 - Pas(3, 8, x)) * Pas(-12, -6, z) * (z < 11) * (ay > 18), 26, 1.0, 3.2, 1.8),
        "levre": (np.exp(-((dl - 0.25) / 0.3) ** 2) * Pas(-3, 4, x) * (N[:, 2] < 0.1), 10, 1.0, 2.0, 3.4),
        "echarpe": (lis * flanc * Pas(-70, -56, x) * (z < 6), 80, 3.0, 30.0, 1.5),
        "cou": (lis * flanc * (1 - Pas(-70, -56, x)) * (1 - Pas(-150, -165, x)), 44, 2.5, 20.0, 2.6),
        "ventre": (surplomb * Z["cou"] * Pas(26, 10, ay) * Pas(-168, -150, x), 26, 2.0, 12.0, 4.0)}
    pts = []; pris = np.zeros((0, 3))
    for nom, (w, n, l0, l1, ec) in zone.items():
        w = np.nan_to_num(np.clip(w, 0, None)); w = np.where(w > 0.25, w, 0)
        if w.sum() == 0: continue
        cand = rng.choice(len(W), min(6000, int((w > 0).sum())), replace=False, p=w / w.sum()); k = 0
        for i in cand:
            if k >= n: break
            p = W[i]
            if len(pris) and ((pris - p) ** 2).sum(1).min() < ec * ec: continue
            L = l0 + (l1 - l0) * rng.random() ** 2.6; pris = np.vstack([pris, p]); k += 1
            pts.append(dict(position=[round(float(c), 3) for c in p], normale=[round(float(c), 4) for c in N[i]], longueur=round(float(np.clip(L, 1, 30)), 2),
                            genre="liane" if L > 5 else "frange", zone=nom))
    C = chute(np.array([p["position"] for p in pts]) + 0.15 * np.array([p["normale"] for p in pts]), np.array([p["longueur"] for p in pts]), (cKDTree(W), W, N), 6)
    for p, c in zip(pts, C): p["chemin"] = [[round(float(v), 2) for v in q] for q in c]                 # la frange suit la peau, puis pend
    return pts

def chute(P0, L, peau, n, sort=0.16, derive=None):
    """trajet de franges qui pendent de P0 sur la longueur L sans traverser la peau : n points par frange.
    peau = (arbre des sommets, sommets, normales) ; derive = balancement lateral ajoute a chaque pas"""
    arbre, W, N = peau; p = P0.copy(); C = [p.copy()]; m = 4                       # m sous-pas par segment
    for k in range((n - 1) * m):
        p = p + [0, 0, -1.0] * (L / ((n - 1) * m))[:, None]
        if derive is not None: p = p + derive(k / ((n - 1) * m))
        j = arbre.query(p, workers=FILS)[1]; e = ((p - W[j]) * N[j]).sum(1); proche = np.linalg.norm(p - W[j], axis=1) < 2.5
        p = p + N[j] * np.where(proche, np.clip(sort - e, 0, 1.0), 0)[:, None]
        if (k + 1) % m == 0: C.append(p.copy())
    return np.stack(C, 1)

def meches(pts, rng, peau):
    """franges provisoires pour les apercus seulement : brins garnis de petites feuilles, pendus aux points d'accroche"""
    O, L, T_ = [], [], []
    for p in pts:
        o, nrm, l = np.array(p["position"]), np.array(p["normale"]), p["longueur"]; t = np.cross(nrm, [0, 0, 1.0]); t = t / np.linalg.norm(t) if np.linalg.norm(t) > 0.1 else np.array([1.0, 0, 0])
        for _ in range(int(6 + 1.4 * l + rng.integers(0, 4))): O.append(o + t * rng.normal(0, 0.08 * l + 0.30) + nrm * 0.1); L.append(l * (0.22 + 0.78 * rng.random() ** 1.5)); T_.append(t)
    O, L, T_ = np.array(O), np.array(L), np.array(T_); g = rng.uniform(0, 100, len(L)); n = 21
    C = chute(O, L, peau, n, 0.10 + 0.22 * rng.random(len(L)), lambda u: T_ * (0.004 * L * np.cos(2.6 * u + g))[:, None]); s = np.linspace(0, 1, n); Vs, Fs, n0 = [], [], 0
    def ajoute(V, F):
        nonlocal n0
        Vs.append(V); Fs.append(F + n0); n0 += len(V)
    for c, l, h0 in zip(C, L, g):
        r = (0.05 + 0.05 * rng.random(n)) * (1 - 0.7 * s); a = np.arange(3) * math.pi * 2 / 3 + h0                                        # brin
        R = c[:, None] + r[:, None, None] * np.stack([np.cos(a), np.sin(a), 0 * a], 1)[None]; i = np.arange(n - 1)[:, None] * 3; k = np.arange(3)[None]; q = (k + 1) % 3
        ajoute(R.reshape(-1, 3), np.concatenate([np.stack([i + k, i + 3 + k, i + 3 + q], 2).reshape(-1, 3), np.stack([i + k, i + 3 + q, i + q], 2).reshape(-1, 3)]))
        m = int(l / 0.07); u = np.sort(rng.random(m)); u = u[np.sin(u * l * 1.9 + h0) + 1.1 > rng.random(m) * 1.6]; m = len(u)                    # feuilles par paquets
        if m == 0: continue
        X = np.stack([np.interp(u, s, c[:, j]) for j in range(3)], 1); h = rng.uniform(0, 2 * math.pi, m); d = normer(np.stack([np.cos(h), np.sin(h), -rng.uniform(0.5, 2.4, m)], 1))
        e = np.stack([-np.sin(h), np.cos(h), 0 * h], 1); t = (rng.uniform(0.22, 0.55, m) * (1 - 0.6 * u))[:, None]
        ajoute(np.stack([X, X + d * t * 0.45 + e * t * 0.27, X + d * t, X + d * t * 0.45 - e * t * 0.27], 1).reshape(-1, 3), (np.arange(m)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3))
    return np.concatenate(Vs), np.concatenate(Fs).astype(np.int32)

# =====================================================================================================
# 12. PATTES AVANT
# =====================================================================================================
# Reperes du monde ; la patte droite (nord, y > 0) sert de modele, la gauche est son miroir avec une autre graine
# et un pas un peu plus avance. Tranches : hauteur, centre x, centre y, demi largeurs avant-arriere et laterale, carrure.
TRANCHES = np.array([
    [-4, -152.0, 90.8, 16.0, 15.0, 2.30], [0, -152.0, 90.8, 16.0, 15.0, 2.30], [2.5, -151.8, 90.7, 16.4, 15.3, 2.30], [6, -150.6, 90.0, 15.4, 14.4, 2.25],
    [10, -148.6, 88.7, 13.9, 13.0, 2.20], [15, -145.4, 86.3, 13.5, 12.6, 2.15], [21, -141.2, 83.0, 15.3, 13.8, 2.15], [30, -135.0, 78.0, 17.6, 15.6, 2.20],
    [38, -128.5, 72.5, 19.0, 16.6, 2.20], [48, -120.0, 65.0, 20.0, 17.0, 2.20]], float)
PLAFOND = 46.0                              # sommet de la patte, cache dans la carapace

def anatomie_patte(cote):
    """cote = +1 droite, -1 gauche"""
    av = 0.0 if cote > 0 else -5.0; z = np.arange(-4, 48.01, 0.25); Tr = TRANCHES.copy(); Tr[:, 1] += av * Pas(34, 4, Tr[:, 0])
    T = np.stack([PchipInterpolator(Tr[:, 0], Tr[:, j])(z) for j in range(1, 6)] + [0 * z + PLAFOND], 1); T[:, :5] = gaussian_filter1d(T[:, :5], 4, axis=0, mode="nearest")
    cx, cy = -152.0 + av, 90.8; doigts, ong = [], []
    for deg, l in ((-66, 0.84), (-34, 1.0), (-3, 1.08), (29, 1.0), (62, 0.86)):             # cinq doigts noyes dans la sole, ongles courts
        t = math.radians(deg + 10); d = np.array([-math.cos(t), math.sin(t)]); r = 1 / math.sqrt((d[0] / 16.4) ** 2 + (d[1] / 15.3) ** 2)
        doigts.append([cx + d[0] * r * 0.60, cy + d[1] * r * 0.60, 7.0, 5.0 * l, cx + d[0] * r * 0.93, cy + d[1] * r * 0.93, 3.9, 3.7 * l, 0])
        ong.append([cx + d[0] * (r - 1.0), cy + d[1] * (r - 1.0), 3.7, d[0], d[1], 1.0 + 5.4 * l, 2.75 * l, 2.5 * l, 0.9])
    MAS = np.array([[cote, 0, 0, 0, 0, 0, 0, 0, 0], [-133.5 + 0.6 * av, 88.5, 19.5, 6.8, 6.4, 7.6, 0, 0, 0], [-154.5 + 0.8 * av, 82.5, 20.0, 6.0, 8.0, 9.5, 0, 0, 0]], float)   # coude, avant-bras
    un = np.zeros((1, 3)); return (un, un, un, un, T, TAB_FRONT, np.zeros((361, 7)), np.array(doigts), np.array(ong), MAS, OEIL_P, FENTE, NARINE, CROUTE)

def repere_monde():
    """echine neutre : canonique = monde"""
    x = np.arange(ECHINE_X[0], ECHINE_X[1] + PAS_ECHINE / 2, PAS_ECHINE); u = np.ones_like(x); o = 0 * x
    return dict(x=x, P=np.stack([x, o, o], 1), T=np.stack([u, o, o], 1), G=np.stack([o, u, o], 1), U=np.stack([o, o, u], 1))

@njit(parallel=True, **JIT)
def _distance(W, C, cote):
    R = np.empty(len(W))
    for i in prange(len(W)): R[i] = ongles(W[i, 0], W[i, 1] * cote, W[i, 2], C)
    return R

def construit_patte(cote, brouillon=False):
    """patte complete : grosses ecailles imbriquees devant, peau ridee derriere, ongles de corne"""
    A = anatomie_patte(cote); rng = np.random.default_rng(GRAINE + (11 if cote > 0 else 12)); g = 900 if cote > 0 else 960
    lo, hi = [-186.0, 40.0, -1.0], [-94.0, 116.0, 48.0]
    if cote < 0: lo[1], hi[1] = -hi[1], -lo[1]
    V, F, N, _ = maille(A, lo, hi, 0.55 if brouillon else 0.28); V, F, (N,) = subdivise(V, F, np.ones(len(F), bool), [N]); N = _projette(V, A, 2, 0.03)
    T = A[4]; axe = lambda z: np.stack([np.interp(z, np.arange(-4, 48.01, 0.25), T[:, 0]), cote * np.interp(z, np.arange(-4, 48.01, 0.25), T[:, 1])], 1)
    def flux(q, n, corne=None):                                      # vers le bas, puis vers le dehors sur le pied
        d = q[:, :2] - axe(q[:, 2]); d = d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-6)
        t = np.concatenate([d * 0.35, -np.ones((len(q), 1))], 1); t = t - (t * n).sum(1, keepdims=True) * n; return normer(t + 1e-6)
    s = Surface(V, F, N, V.copy(), repere_monde(), flux); d, a = voisinage(F, len(V)); x, y, z = V.T
    ongle = Pas(0.35, 0.0, _distance(V, A[8], cote))
    dev = lambda q, n: Pas(-0.25, 0.45, -n[:, 0] + 0.25 * n[:, 1] * cote)                                   # face avant et externe
    poignet = np.exp(-((z - 9.5) / 3.2) ** 2); sem = Pas(0.6, 2.2, z)
    # plis de peau derriere, au poignet et sous la carapace
    f1, c1, _ = plis_orientes(s, lambda q, n: 3.4 * (1 + 0.8 * Fbm(q, ech3(16.0), g, 2)).clip(0.6, 1.5), rng, g + 1, travers=True, tours=14, gondole=0.3, drape=0.6)
    ar = 1 - dev(V, N); h = (0.55 * ar + 0.30 * poignet + 0.35 * Pas(26, 36, z)) * f1 * Pas(0.05, 0.45, c1) * (1 - ongle) * sem + 0.55 * Fbm(V, ech3(11.0), g + 3, 3)
    W1 = V + N * (h * (1 - ongle))[:, None]; N1 = normales(W1, F)
    # ecailles : grandes devant, petites derriere et au poignet
    taille = lambda q, n: (2.0 + 2.5 * dev(q, n) * Pas(4, 12, q[:, 2]) - 0.5 * np.exp(-((q[:, 2] - 9.0) / 3.0) ** 2)) * (1 + 0.55 * Fbm(q, ech3(9.0), g + 5, 2))
    v = plaques_voronoi(s, taille, lambda q, n: 1.15 + 0 * q[:, 0], rng, g + 7, gondole=0.22, raccord=0.50); D = dev(V, N); am = (0.45 + 0.75 * D) * sem * (1 - ongle) * np.clip(taille(V, N) / 3.3, 0.45, 1.1)
    long_ = np.clip(v["long"], -1.1, 1.1); dome = 1 - np.exp(-(v["bord"] / 0.9) ** 1.5)
    h2 = am * (0.50 * long_ * (0.35 + 0.65 * D) + 0.42 * dome - 0.62 * np.exp(-v["bord"] / 0.34) + 0.12 * v["decal"])
    v1b = plaques_voronoi(s, lambda q, n: 1.25 + 0 * q[:, 0], lambda q, n: 1.3 + 0 * q[:, 0], rng, g + 9, gondole=0.45)
    h2 -= 0.12 * (1 - ongle) * np.clip(0.35 + 1.5 * Fbm(V, ech3(5.0), g + 11, 3), 0, 1) * np.exp(-v1b["bord"] / 0.20)
    W2 = W1 + N1 * h2[:, None]; N2 = normales(W2, F)
    # grain, meplats, stries des ongles
    v4 = plaques_voronoi(s, lambda q, n: 2.4 + 0 * q[:, 0], lambda q, n: 1.4 + 0 * q[:, 0], rng, g + 13, gondole=0.5)
    fib = fibres(s, None, d, a, rng); h3 = 0.12 * Fbm(V, ech3(2.4), g + 15, 5) + 0.05 * Fbm(V, ech3(0.8), g + 17, 3) + 0.045 * fib * (1 - 0.3 * ongle)
    h3 += 0.10 * np.clip(v4["long"], -1, 1) * np.sign(np.sin(v4["graine"] * 12.9898)) - 0.05 * np.exp(-v4["bord"] / 0.2) - 0.10 * ongle * Crete(V, ech3(1.6, 1.6, 9.0), g + 19, 3)
    cut = _distance(V, A[8], cote); h3 -= 0.35 * np.exp(-((cut - 0.45) / 0.30) ** 2) * (1 - ongle) * Pas(9, 6, z)                            # sillon au pied de l'ongle
    W = W2 + N2 * h3[:, None]; W[:, 2] = np.maximum(W[:, 2], 0.0); N3 = normales(W, F)
    # mousse : replats, joints tournes vers le haut, coulees sous la carapace ; lichen : taches
    hm = lissage(N3.copy(), d, a, 0.6, 14)[:, 2]; cr = np.clip(creux_multi(W, N3, d, a, (60,))[0] / 0.35, -1, 1)
    m = Pas(0.10, 0.34, Fbm(V, ech3(8.0), g + 21, 4) + 0.55 * (hm - 0.25) + 0.22 * cr + 0.45 * Pas(20, 38, z) - 0.10) * Pas(-0.35, 0.05, hm + 0.1) * (1 - ongle) * Pas(1.0, 3.0, z)
    e = (0.25 + 0.55 * (1 - 1.9 * np.abs(Fbm(V, ech3(4.2), g + 23, 5, gain=0.62))).clip(0, 1) + 0.30 * Fbm(V, ech3(0.95), g + 25, 3, gain=0.7)).clip(0.08, 1.2) * Pas(0.10, 0.90, m)
    W = W + N3 * e[:, None]; W[:, 2] = np.maximum(W[:, 2], 0.0); W = deplisse(W, F, d, a); l = 0.9 * Pas(0.12, 0.32, Fbm(V * [1, 1, 0.6], ech3(5.5), g + 27, 5, gain=0.58) + 0.3 * Fbm(V, ech3(1.2), g + 29, 3) - 0.06) * (1 - 0.9 * m) * (1 - ongle) * Pas(3, 8, z)
    N4 = normales(W, F); occ = _occlusion_champ(V + N * 0.3, N, A); c = creux_multi(W, N4, d, a, (3, 12, 45))
    cav = 0.55 * np.clip(c[0] / 0.05, -0.6, 1) + 0.75 * np.clip(c[1] / 0.16, -0.5, 1) + 0.6 * np.clip(c[2] / 0.45, -0.4, 1)
    R = np.clip(0.80 - 0.42 * cav, 0, 1) * np.clip(1.04 - 0.95 * occ, 0.02, 1) * (1 - 0.5 * am.clip(0, 1) * np.exp(-(v["bord"] / 0.22) ** 2) * (1 - m))
    dire("patte %s : %d triangles" % ("droite" if cote > 0 else "gauche", len(F)))
    return dict(W=W, F=F, N=N4, Q=V, col=np.clip(np.stack([R, m, l, ongle], 1), 0, 1))

# =====================================================================================================
# 13. FINITION : reduction, UV, export FBX, controles
# =====================================================================================================
MATIERE_PEAU, MATIERE_OEIL = "M_Primordial_Peau", "M_Primordial_Oeil"
CIBLE_TETE = 2_450_000                      # triangles de la tete et du cou apres reduction

def objet(nom, V, F, col=None, uv=None, matiere=None, origine=(0, 0, 0)):
    """cree un objet Blender ; col = RVBA lineaire par sommet, uv = par sommet ou par coin"""
    import bpy
    me = bpy.data.meshes.new(nom); me.vertices.add(len(V)); me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    me.loops.add(len(F) * 3); me.loops.foreach_set("vertex_index", np.asarray(F, np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    if uv is not None:
        u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", (uv if len(uv) == 3 * len(F) else uv[F.ravel()]).astype(np.float32).ravel())
    if col is not None:
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.asarray(col, np.float32).ravel()); me.color_attributes.active_color = a
    if matiere: me.materials.append(bpy.data.materials.get(matiere) or bpy.data.materials.new(matiere))
    ob = bpy.data.objects.new(nom, me); ob.location = origine; bpy.context.scene.collection.objects.link(ob)
    return ob

def tableaux(me):
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V)
    F = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", F)
    return V.reshape(-1, 3).astype(np.float64), F.reshape(-1, 3)

def reduit(V, F, cible):
    """decimation par effondrement d'aretes : garde les triangles la ou la surface est travaillee"""
    import bpy
    if len(F) <= cible: return V, F
    bpy.ops.wm.read_factory_settings(use_empty=True); ob = objet("t", V, F); m = ob.modifiers.new("d", "DECIMATE"); m.ratio = cible / len(F); m.use_collapse_triangulate = True
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); V2, F2 = tableaux(me)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return nettoie(V2, F2)

def nettoie(V, F):
    """retire les triangles nuls ou replies en double et les sommets orphelins"""
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    _, u = np.unique(np.sort(F, 1), axis=0, return_index=True); F = F[np.sort(u)]
    return compacte(V, F)

def reporte(V2, V, champs, k=3):
    """lit des champs du maillage dense aux sommets du maillage reduit (moyenne ponderee des plus proches)"""
    d, i = cKDTree(V).query(V2, k=k, workers=FILS); w = 1 / (d ** 2 + 1e-6); w /= w.sum(1, keepdims=True)
    return [(c[i] * w[:, :, None]).sum(1) for c in champs]

def uv_cylindre(Q, F, axe_z, rayon):
    """projection cylindrique en metres : U le long de l'axe, V autour (couture sous la gorge, reprise par coin)"""
    v = np.arctan2(Q[:, 1], Q[:, 2] - axe_z)[F]; v = np.where((v.max(1) - v.min(1) > math.pi)[:, None] & (v < 0), v + 2 * math.pi, v)
    return np.stack([Q[F][:, :, 0], v * rayon], 2).reshape(-1, 2)

def exporte(ob, chemin):
    import bpy
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=chemin, use_selection=True, object_types={"MESH"}, global_scale=1.0, axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=False, bake_anim=False, path_mode="STRIP", embed_textures=False)

def controle_maillage(V, F, N=None, champ=None, base_ouverte=None):
    """controles : valeurs finies, bords, orientation coherente, volume, normales vers l'exterieur"""
    r = dict(sommets=int(len(V)), triangles=int(len(F)), pas_de_nan=bool(np.isfinite(V).all()))
    nv = len(V); a = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]).astype(np.int64); c = np.minimum(a[:, 0], a[:, 1]) * nv + np.maximum(a[:, 0], a[:, 1])
    u, inv, n = np.unique(c, return_inverse=True, return_counts=True); sens = np.bincount(inv, np.where(a[:, 0] < a[:, 1], 1, -1))
    r["aretes_de_bord"] = int((n == 1).sum()); r["aretes_non_manifold"] = int((n > 2).sum()); r["aretes_mal_orientees"] = int(((n == 2) & (sens != 0)).sum())
    if base_ouverte is not None:
        b = u[n == 1]; b = np.unique(np.concatenate([b // nv, b % nv])); r["bord_seulement_a_la_base_du_cou"] = bool(len(b) and base_ouverte(V[b]).all())
    else: r["surface_fermee"] = r["aretes_de_bord"] == 0
    p = V[F]; r["volume_m3"] = round(float((p[:, 0] * np.cross(p[:, 1], p[:, 2])).sum() / 6), 1)
    if champ is not None:
        i = np.random.default_rng(1).choice(len(F), min(len(F), 60000), replace=False); g = np.cross(p[i, 1] - p[i, 0], p[i, 2] - p[i, 0]); s = 2 * np.sqrt(np.linalg.norm(g, axis=1).mean())
        r["essai_du_sens_des_normales_par_le_champ_lisse_pct"] = round(100 * float((champ(p[i].mean(1) + normer(g) * max(s, 1.5)) > champ(p[i].mean(1) - normer(g) * max(s, 1.5))).mean()), 2)
    r["normales_vers_l_exterieur"] = bool(r["volume_m3"] > 0 and r["aretes_mal_orientees"] == 0)
    return r

def empreinte(f):
    h = hashlib.sha256()
    with open(f, "rb") as g:
        for b in iter(lambda: g.read(1 << 22), b""): h.update(b)
    return h.hexdigest()

def relit(chemin):
    """reimporte le FBX dans une scene vide et mesure ce qu'il contient vraiment"""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=chemin); obs = [o for o in bpy.data.objects if o.type == "MESH"]; ob = obs[0]; me = ob.data
    V, F = tableaux(me); M = np.array(ob.matrix_world); W = V @ M[:3, :3].T + M[:3, 3]
    r = dict(objets=len(obs), triangles=int(len(me.polygons)), boite_min=[round(float(v), 3) for v in W.min(0)], boite_max=[round(float(v), 3) for v in W.max(0)],
             origine=[round(float(v), 3) for v in M[:3, 3]], materiaux=[m.name for m in me.materials], couches_uv=len(me.uv_layers), taille_octets=os.path.getsize(chemin), sha256=empreinte(chemin))
    if len(me.color_attributes):
        a = me.color_attributes[0]; c = np.empty(len(a.data) * 4, np.float32); a.data.foreach_get("color", c); c = c.reshape(-1, 4)
        r["couleurs"] = {k: dict(min=round(float(c[:, i].min()), 3), moyenne=round(float(c[:, i].mean()), 3), max=round(float(c[:, i].max()), 3)) for i, k in enumerate(("R_exposition", "V_mousse", "B_lichen", "A_corne"))}
        r["couleurs_sans_nan"] = bool(np.isfinite(c).all())
    n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); n = n.reshape(-1, 3) @ M[:3, :3].T; p = W[F]; g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    r["normales_lissees_du_bon_cote_pct"] = round(100 * float(((n.reshape(-1, 3, 3).mean(1) * g).sum(1) > 0).mean()), 3)
    return r

# =====================================================================================================
# 14. APERCUS : matieres provisoires, lumiere de fin de jour, points de vue
# =====================================================================================================
class Noeuds:
    """petit assembleur de noeuds Blender : chaque methode renvoie une prise de sortie"""
    def __init__(n, arbre):
        n.t = arbre
    def _met(n, prise, v):
        if isinstance(v, (int, float)): prise.default_value = v
        elif isinstance(v, tuple): prise.default_value = (*v, 1) if len(v) == 3 and prise.type == "RGBA" else v
        else: n.t.links.new(v, prise)
    def neuf(n, genre, **k):
        x = n.t.nodes.new(genre)
        for a, v in k.items(): setattr(x, a, v)
        return x
    def calcul(n, op, a, b=0.0, c=0.0):
        x = n.neuf("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b, c)): n._met(x.inputs[i], v)
        return x.outputs[0]
    def bruit(n, P, echelle, detail=6, rugosite=0.6, etire=None):
        if etire: v = n.neuf("ShaderNodeVectorMath", operation="MULTIPLY"); n.t.links.new(P, v.inputs[0]); v.inputs[1].default_value = etire; P = v.outputs[0]
        x = n.neuf("ShaderNodeTexNoise"); x.inputs["Scale"].default_value = echelle; x.inputs["Detail"].default_value = detail; x.inputs["Roughness"].default_value = rugosite
        n.t.links.new(P, x.inputs["Vector"]); return x.outputs[0]
    def rampe(n, f, *paliers):
        x = n.neuf("ShaderNodeValToRGB"); e = x.color_ramp.elements
        while len(e) < len(paliers): e.new(0.5)
        for i, (p, c) in enumerate(paliers): e[i].position = p; e[i].color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        n._met(x.inputs[0], f); return x.outputs[0]
    def melange(n, f, a, b, mode="MIX"):
        x = n.neuf("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        for i, v in ((0, f), (6, a), (7, b)): n._met(x.inputs[i], v)
        return x.outputs[2]

def _matiere(nom):
    import bpy
    m = bpy.data.materials.new(nom); m.use_nodes = True
    return m, Noeuds(m.node_tree), m.node_tree.nodes["Principled BSDF"]

def matiere_peau():
    """pierre beige grisee, corne veinee et satinee, mousse, lichen : tout est pilote par les couleurs de sommet"""
    m, n, b = _matiere("apercu_peau"); lie = m.node_tree.links.new; fois = lambda x, k: n.calcul("MULTIPLY", x, k)
    at = n.neuf("ShaderNodeVertexColor", layer_name="Col"); se = n.neuf("ShaderNodeSeparateColor"); lie(at.outputs[0], se.inputs[0]); R, V, B, A = se.outputs[0], se.outputs[1], se.outputs[2], at.outputs[1]
    P = n.neuf("ShaderNodeTexCoord").outputs["Object"]; g, h, f, r = n.bruit(P, 0.05, 5), n.bruit(P, 0.35, 8, 0.65), n.bruit(P, 2.2, 8, 0.7), n.bruit(P, 0.11, 7, 0.62)
    st, vn = n.bruit(P, 0.75, 7, 0.62, (1, 1, 0.13)), n.bruit(P, 0.16, 7, 0.62, (1, 1, 0.22)); gris, rouille = n.rampe(r, (0.42, 0.0), (0.60, 1.0)), n.rampe(h, (0.50, 0.0), (0.68, 1.0))
    # pierre : beige, voile gris bleu, rouille
    pierre = n.melange(n.rampe(g, (0.38, 0.0), (0.62, 1.0)), (0.33, 0.255, 0.18), (0.49, 0.385, 0.265)); pierre = n.melange(fois(gris, 0.85), pierre, (0.205, 0.215, 0.22)); pierre = n.melange(fois(rouille, 0.50), pierre, (0.40, 0.215, 0.080))
    # corne : veines verticales brunes et claires, plages grises et ocre
    corne = n.melange(n.rampe(st, (0.34, 0.0), (0.64, 1.0)), (0.35, 0.265, 0.175), (0.60, 0.48, 0.33)); corne = n.melange(fois(n.rampe(vn, (0.47, 0.0), (0.60, 1.0)), 0.62), corne, (0.30, 0.31, 0.315))
    corne = n.melange(fois(n.rampe(vn, (0.33, 1.0), (0.46, 0.0)), 0.65), corne, (0.50, 0.275, 0.085))
    col = n.melange(fois(f, 0.30), n.melange(A, pierre, corne), (0.17, 0.115, 0.072))
    col = n.melange(fois(B, 0.80), col, n.melange(n.rampe(f, (0.35, 0.0), (0.65, 1.0)), (0.055, 0.235, 0.245), (0.20, 0.43, 0.40)))
    col = n.melange(1.0, col, n.rampe(R, (0.0, (0.07, 0.048, 0.034)), (0.35, (0.42, 0.35, 0.285)), (0.68, (0.92, 0.88, 0.83)), (1.0, (1.28, 1.24, 1.17))), "MULTIPLY")      # terre sombre au creux, aretes claires
    mo = n.melange(n.rampe(n.bruit(P, 0.9, 8, 0.8), (0.36, 0.0), (0.64, 1.0)), (0.040, 0.062, 0.010), (0.215, 0.205, 0.024))
    mo = n.melange(fois(n.rampe(n.bruit(P, 5.0, 3), (0.46, 0.0), (0.60, 1.0)), 0.60), mo, (0.030, 0.045, 0.008)); mo = n.melange(1.0, mo, n.rampe(R, (0.1, 0.30), (0.8, 1.13)), "MULTIPLY")
    lie(n.melange(V, col, mo), b.inputs["Base Color"]); lie(n.melange(V, n.melange(A, (0.80, 0.80, 0.80), n.melange(f, (0.36, 0.36, 0.36), (0.56, 0.56, 0.56))), (0.95, 0.95, 0.95)), b.inputs["Roughness"])
    fin = n.calcul("ADD", n.calcul("ADD", fois(f, 0.6), fois(n.bruit(P, 7.0, 4), 0.4)), fois(n.calcul("MULTIPLY", n.bruit(P, 4.5, 6, 0.75), V), 2.6))
    bo = n.neuf("ShaderNodeBump"); bo.inputs["Distance"].default_value = 0.10; bo.inputs["Strength"].default_value = 0.55; lie(fin, bo.inputs["Height"]); lie(bo.outputs[0], b.inputs["Normal"])
    sp = n.neuf("ShaderNodeMapRange"); lie(V, sp.inputs[0]); sp.inputs[3].default_value = 0.40; sp.inputs[4].default_value = 0.03; lie(sp.outputs[0], b.inputs["Specular IOR Level"])
    return m

def matiere_oeil():
    """iris ambre a fibres radiales, limbe sombre, ombre de la paupiere ; se lit dans les UV de face"""
    m, n, b = _matiere("apercu_oeil"); lie = m.node_tree.links.new; uv = n.neuf("ShaderNodeUVMap").outputs[0]
    d = n.neuf("ShaderNodeVectorMath", operation="SUBTRACT"); lie(uv, d.inputs[0]); d.inputs[1].default_value = (0.5, 0.5, 0); l = n.neuf("ShaderNodeVectorMath", operation="LENGTH"); lie(d.outputs[0], l.inputs[0]); r = l.outputs["Value"]
    x = n.neuf("ShaderNodeSeparateXYZ"); lie(d.outputs[0], x.inputs[0]); an = n.calcul("ARCTAN2", x.outputs[1], x.outputs[0])
    q = n.neuf("ShaderNodeCombineXYZ"); lie(n.calcul("MULTIPLY", an, 9.0), q.inputs[0]); lie(n.calcul("MULTIPLY", r, 7.0), q.inputs[1]); f = n.bruit(q.outputs[0], 1.4)
    k = IRIS_R / 0.261 / 13.2; iris = n.rampe(n.calcul("ADD", r, n.calcul("MULTIPLY_ADD", f, 0.022, -0.011)), (0.0, 0.002), (0.074 * k, 0.002), (0.090 * k, (0.40, 0.16, 0.012)), (0.155 * k, (0.92, 0.36, 0.015)), (0.232 * k, (0.70, 0.18, 0.006)),
                                              (0.256 * k, (0.13, 0.030, 0.004)), (0.276 * k, (0.035, 0.016, 0.009)), (1.0, (0.075, 0.036, 0.020)))
    iris = n.melange(0.75, iris, n.rampe(f, (0.3, (0.35, 0.3, 0.25)), (0.68, (1.3, 1.25, 1.1))), "MULTIPLY")
    iris = n.melange(1.0, iris, n.rampe(n.calcul("ADD", x.outputs[1], 0.5), (0.47, 1.0), (0.60, (0.10, 0.075, 0.06))), "MULTIPLY")
    lie(iris, b.inputs["Base Color"]); lie(iris, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.12
    b.inputs["Roughness"].default_value = 0.06; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.02
    return m

def matiere_franges():
    """feuillage mince : diffus et un peu traverse par le contre-jour"""
    m, n, b = _matiere("apercu_franges"); lie = m.node_tree.links.new; P = n.neuf("ShaderNodeTexCoord").outputs["Object"]
    c = n.rampe(n.bruit(P, 0.8), (0.35, (0.045, 0.062, 0.010)), (0.68, (0.21, 0.20, 0.025))); lie(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.95; b.inputs["Specular IOR Level"].default_value = 0.2
    t = n.neuf("ShaderNodeBsdfTranslucent"); lie(c, t.inputs[0]); x = n.neuf("ShaderNodeMixShader"); x.inputs[0].default_value = 0.45; lie(b.outputs[0], x.inputs[1]); lie(t.outputs[0], x.inputs[2])
    lie(x.outputs[0], m.node_tree.nodes["Material Output"].inputs[0]); return m

def matiere_unie(c):
    m, n, b = _matiere("apercu_unie"); b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = 0.7; return m

def repere_tete(E):
    """matrice repere canonique de la tete -> monde"""
    from mathutils import Matrix
    i = int(round(-ECHINE_X[0] / PAS_ECHINE)); T, G, U, O = E["T"][i], E["G"][i], E["U"][i], E["P"][i]
    return Matrix([[T[k], G[k], U[k], O[k]] for k in range(3)] + [[0, 0, 0, 1]])

def _soleil(sc, direction, force, couleur, angle):
    import bpy
    l = bpy.data.lights.new("soleil", "SUN"); l.energy = force; l.color = couleur; l.angle = math.radians(angle); o = bpy.data.objects.new("soleil", l)
    o.rotation_euler = direction.to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(o); return o

def decor_apercu(sc, E):
    """contre-jour dore, ciel bleu en remplissage, brume sombre sous l'horizon"""
    import bpy
    from mathutils import Vector
    M = repere_tete(E).to_3x3(); w = bpy.data.worlds.new("ciel"); sc.world = w; w.use_nodes = True; n = Noeuds(w.node_tree); lie = w.node_tree.links.new; D = n.neuf("ShaderNodeTexCoord").outputs["Generated"]
    x = n.neuf("ShaderNodeSeparateXYZ"); lie(D, x.inputs[0]); s = (M @ Vector((-0.55, -0.80, 0.0))).normalized(); p = n.neuf("ShaderNodeVectorMath", operation="DOT_PRODUCT"); lie(D, p.inputs[0]); p.inputs[1].default_value = (s.x, s.y, 0.12)
    bleu = n.rampe(n.calcul("MULTIPLY_ADD", x.outputs[2], 0.5, 0.5), (0.36, (0.018, 0.045, 0.055)), (0.485, (0.10, 0.13, 0.15)), (0.52, (0.30, 0.30, 0.33)), (0.62, (0.10, 0.17, 0.27)), (1.0, (0.06, 0.11, 0.22)))
    dore = n.rampe(n.calcul("MULTIPLY_ADD", p.outputs["Value"], 0.5, 0.5), (0.45, 0.0), (0.72, (0.34, 0.15, 0.06)), (1.0, (1.05, 0.50, 0.17)))
    haut = n.neuf("ShaderNodeMath", operation="MULTIPLY_ADD", use_clamp=True); lie(x.outputs[2], haut.inputs[0]); haut.inputs[1].default_value = 9.0; haut.inputs[2].default_value = 0.75
    eclaire = n.melange(haut.outputs[0], bleu, dore, "ADD")
    # fond vu par la camera : couchant plus sombre et plus sature que le ciel qui eclaire
    nuee = n.neuf("ShaderNodeMapping"); lie(D, nuee.inputs[0]); nuee.inputs["Scale"].default_value = (2.0, 2.0, 9.0); v = n.calcul("MULTIPLY_ADD", n.bruit(nuee.outputs[0], 1.6, 7, 0.6), 0.10, -0.05)
    fond = n.rampe(n.calcul("ADD", n.calcul("MULTIPLY_ADD", x.outputs[2], 0.5, 0.5), v), (0.40, (0.020, 0.050, 0.060)), (0.475, (0.075, 0.105, 0.120)), (0.505, (0.42, 0.24, 0.14)), (0.545, (0.66, 0.31, 0.12)), (0.60, (0.42, 0.24, 0.17)), (0.70, (0.17, 0.17, 0.22)), (1.0, (0.07, 0.10, 0.18)))
    fond = n.melange(n.calcul("MULTIPLY", haut.outputs[0], 0.40), fond, dore, "ADD"); vu = n.neuf("ShaderNodeLightPath").outputs["Is Camera Ray"]
    lie(n.melange(vu, eclaire, fond), w.node_tree.nodes["Background"].inputs[0])
    _soleil(sc, M @ Vector((-0.70, -0.62, 0.40)), 13.0, (1, 0.57, 0.25), 1.2)
    _soleil(sc, M @ Vector((0.80, 0.42, 0.42)), 2.2, (1, 0.80, 0.58), 35).visible_glossy = False

def _rendu_couleur(sc):
    """vue AgX, contraste un peu soutenu (le nom du reglage change selon le contexte de Blender)"""
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 0.55
    for nom in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: sc.view_settings.look = nom; return
        except TypeError: pass

def cadre(sc, o, oeil_, cible, champ, taille):
    """camera libre : position, point vise, champ horizontal en degres"""
    from mathutils import Vector
    o.data.shift_x = o.data.shift_y = 0; o.data.angle = math.radians(champ); o.location = oeil_; o.rotation_mode = "XYZ"
    o.rotation_euler = (Vector(cible) - Vector(oeil_)).to_track_quat("-Z", "Y").to_euler(); sc.render.resolution_x, sc.render.resolution_y = taille

def cadre_vue(sc, o, E, largeur):
    """camera de la vue de travail (section 5) : tete de trois quarts, vue d'en bas a gauche"""
    from mathutils import Matrix
    D, v, r, u = _vue(); L, H = 1480, 1120; R = np.eye(4); R[:3, 0], R[:3, 1], R[:3, 2], R[:3, 3] = r, u, -v, D
    o.matrix_world = repere_tete(E) @ Matrix(R.tolist()); o.data.lens = VUE["f"] * 36 / L; o.data.shift_x = -(VUE["cx"] - L / 2) / L; o.data.shift_y = (VUE["cy"] - H / 2) / L
    sc.render.resolution_x, sc.render.resolution_y = largeur, int(largeur * H / L)

def etape_apercus(sortie, brouillon=False, choix=""):
    """rend les FBX livres (et non les maillages de travail) avec les matieres provisoires"""
    import bpy
    from mathutils import Vector
    E = echine(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; dossier = os.path.join(ICI, "apercus_brouillon" if brouillon else "apercus"); os.makedirs(dossier, exist_ok=True)
    peau, oeil_, fr = matiere_peau(), matiere_oeil(), matiere_franges()
    for f in sorted(os.listdir(sortie)):
        if not f.endswith(".fbx"): continue
        avant = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(sortie, f))
        for o in set(bpy.data.objects) - avant:
            if o.type == "MESH": o.data.materials.clear(); o.data.materials.append(oeil_ if "Oeil" in f else peau)
            if o.type == "MESH" and len(o.data.color_attributes): o.data.color_attributes[0].name = "Col"
            if o.type == "MESH" and "Tete" in f:
                X = tableaux(o.data)[0]; N = np.empty(len(X) * 3, np.float32); o.data.vertex_normals.foreach_get("vector", N); R_ = np.array(o.matrix_world); X = X @ R_[:3, :3].T + R_[:3, 3]; peau_ = (cKDTree(X), X, normer(N.reshape(-1, 3) @ R_[:3, :3].T))
    j = os.path.join(sortie, "mousse_pendante.json")
    if os.path.exists(j): V, F = meches(json.load(open(j))["points"], np.random.default_rng(3), peau_); objet("franges", V, F).data.materials.append(fr)
    decor_apercu(sc, E); c = bpy.data.cameras.new("c"); c.sensor_fit = "HORIZONTAL"; c.sensor_width = 36; c.clip_end = 20000; o = bpy.data.objects.new("c", c); sc.collection.objects.link(o); sc.camera = o
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.render.threads_mode = "FIXED"; sc.render.threads = FILS; sc.cycles.samples = 10 if brouillon else 36; sc.cycles.max_bounces = 4
    sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"; sc.render.image_settings.file_format = "PNG"; _rendu_couleur(sc)
    M = repere_tete(E); g = lambda x, y, z: M @ Vector((x, y, z)); L = 1100 if brouillon else 1200; t = (L, L * 3 // 4); vues = []
    def rend(nom):
        if choix and nom[0] not in choix: return
        sc.render.filepath = os.path.join(dossier, nom + ".png"); bpy.ops.render.render(write_still=True); dire("  apercu", nom); vues.append(nom)
    cadre_vue(sc, o, E, L); rend("a_angle_reference")
    cadre(sc, o, g(42, 82, 6), g(1, 20, 1), 33, t); rend("c_oeil_et_joue")
    cadre(sc, o, g(150, 40, -14), g(8, 0, -2), 32, t); rend("e_face")
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-151, 0, 77)); q = bpy.context.object; q.scale = (68, 34, 2); q.data.materials.append(matiere_unie((0.20, 0.17, 0.14)))
    bpy.ops.mesh.primitive_plane_add(size=16000, location=(0, 0, -0.05)); bpy.context.object.data.materials.append(matiere_unie((0.030, 0.060, 0.060)))
    cadre(sc, o, (-172, -4, 79.7), g(0, 0, 8), 80, t); rend("b_joueur_sur_le_quai")
    cadre(sc, o, (-184.5, -6, 79.7), g(-8, 0, 2), 80, t); rend("d_bout_du_quai")
    cadre(sc, o, (-420, -235, 26), (-205, 0, 42), 52, t); sc.view_settings.exposure = 0.2; rend("f_ensemble")
    cadre(sc, o, (-262, 158, 16), (-146, 84, 21), 34, t); sc.view_settings.exposure = -0.55; rend("g_patte_avant_droite")
    return vues

# =====================================================================================================
# 15. ETAPES ET LIGNE DE COMMANDE
# =====================================================================================================
def ecrit_rapport(sortie, cle, valeur):
    f = os.path.join(sortie, "rapport.json"); r = json.load(open(f)) if os.path.exists(f) else {}
    r[cle] = valeur; json.dump(r, open(f, "w"), ensure_ascii=False, indent=1)

@njit(parallel=True, **JIT)
def _champ(X, A):
    R = np.empty(len(X)); n = A[0].shape[0]
    for i in prange(len(X)): R[i] = tete_monde(X[i, 0], X[i, 1], X[i, 2], 0, n, *A)
    return R

def livre(ob, sortie, V, F, champ=None, base_ouverte=None):
    """exporte, relit le fichier et consigne dimensions, empreinte et controles"""
    nom = ob.name; f = os.path.join(sortie, nom + ".fbx"); exporte(ob, f); r = dict(fichier=nom + ".fbx"); r.update(relit(f)); r["controles"] = controle_maillage(V, F, champ=champ, base_ouverte=base_ouverte)
    ecrit_rapport(sortie, nom, r); dire("  livre", nom, r["triangles"], "triangles, %.1f Mo" % (r["taille_octets"] / 1e6)); return r

def etape_tete(sortie, brouillon=False):
    import bpy
    E = echine(); base = maillage_fin(E, brouillon); A = base[3]; T = construit_tete(E, base); del base
    W, F = reduit(T["W"], T["F"], CIBLE_TETE if not brouillon else 600_000); dire("reduction : %d -> %d triangles" % (len(T["F"]), len(F)))
    col, Q, creux_ = reporte(W, T["W"], [T["col"], T["Q"], T["creux"][:, None]]); N = normales(W, F); del T
    pts = points_mousse(dict(W=W, Q=Q, N=N, col=col, creux=creux_[:, 0], E=E), A[4:], np.random.default_rng(GRAINE + 5))
    json.dump(dict(unite="metre", repere="monde : x est, y nord, z haut", champs="position, normale (unitaire, vers l'exterieur), longueur conseillee (m)", nombre=len(pts), points=pts),
              open(os.path.join(sortie, "mousse_pendante.json"), "w"), ensure_ascii=False, indent=0); dire("mousse pendante : %d points" % len(pts))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    uv = uv_cylindre(Q, F, np.interp(Q[:, 0], [-90, -45, -25, 0, 30], [-10, -9, -6, -2, 2]), 26.0)
    ob = objet("SM_Primordial_Tete", W, F, np.clip(col, 0, 1), uv, MATIERE_PEAU)
    livre(ob, sortie, W, F, lambda X: _champ(X, A), lambda B: B[:, 0] > -139.0)
    e = np.array(np.nonzero(Q[:, 0] > -32)[0]); b = W[e]; ecrit_rapport(sortie, "tete_seule", dict(boite_min=b.min(0).round(2).tolist(), boite_max=b.max(0).round(2).tolist(), note="tete sans le cou, en avant de l'abscisse canonique -32 m"))

def etape_yeux(sortie, brouillon=False):
    import bpy
    E = echine(); axes = {}
    for nom, cote in (("G", 1), ("D", -1)):
        V, F, uv, C, ax = oeil(E, cote); bpy.ops.wm.read_factory_settings(use_empty=True)
        ob = objet("SM_Primordial_Oeil_" + nom, V, F, None, uv, MATIERE_OEIL, C); livre(ob, sortie, V, F)
        axes[nom] = dict(centre=[round(float(v), 3) for v in C], axe_du_regard=[round(float(v), 4) for v in ax], rayon_du_globe_m=OEIL_R, rayon_iris_m=IRIS_R, iris_en_uv=round(0.5 * IRIS_R / OEIL_R, 4))
    ecrit_rapport(sortie, "yeux", axes)

def etape_pattes(sortie, brouillon=False):
    import bpy
    for nom, cote in (("AvD", 1), ("AvG", -1)):
        P = construit_patte(cote, brouillon); A = anatomie_patte(cote); W, F = reduit(P["W"], P["F"], 500_000); W[:, 2] = np.maximum(W[:, 2], 0); col, = reporte(W, P["W"], [P["col"]])
        c = np.array([np.interp(W[:, 2], TRANCHES[:, 0], TRANCHES[:, 1]), cote * np.interp(W[:, 2], TRANCHES[:, 0], TRANCHES[:, 2])]).T; L = np.c_[W[:, 2], W[:, 0] - c[:, 0], W[:, 1] - c[:, 1]]
        bpy.ops.wm.read_factory_settings(use_empty=True); ob = objet("SM_Primordial_Patte_" + nom, W, F, np.clip(col, 0, 1), uv_cylindre(L, F, 0.0, 14.0), MATIERE_PEAU)
        livre(ob, sortie, W, F, lambda X: _champ(X, A))

def main():
    import resource, subprocess
    etages = dict(tete=etape_tete, yeux=etape_yeux, pattes=etape_pattes, apercus=etape_apercus)
    p = argparse.ArgumentParser(description="Tete, yeux et pattes du Primordial")
    p.add_argument("etapes", nargs="*", default=["tout"], help="tout, " + ", ".join(etages)); p.add_argument("--brouillon", action="store_true", help="basse resolution, dans sortie_brouillon et apercus_brouillon")
    p.add_argument("--vues", default="", help="lettres des apercus a rendre, par exemple ac (tous par defaut)"); a = p.parse_args(); s = "_brouillon" if a.brouillon else ""; sortie = os.path.join(ICI, "sortie" + s); os.makedirs(sortie, exist_ok=True)
    if "tout" in a.etapes:                                           # chaque etage dans son processus : la memoire est rendue entre deux
        f = os.path.join(sortie, "rapport.json")
        if os.path.exists(f): os.remove(f)
        ecrit_rapport(sortie, "pose", dict(graine=GRAINE, centre_tete=CENTRE_TETE.tolist(), cap_au_sud_de_l_ouest_deg=CAP_TETE, tangage_deg=TANGAGE_TETE, unite="metre", repere="x est, y nord, z haut", canaux="R exposition, V mousse, B lichen, A corne ; lineaire"))
        for e in etages: subprocess.run([sys.executable, os.path.abspath(__file__), e] + ["--brouillon"] * a.brouillon, check=True)
        return
    for e in a.etapes:
        dire("==== etape", e); etages[e](sortie, a.brouillon, *([a.vues] if e == "apercus" else []))
        dire("etape %s terminee, memoire maximale %.1f Go" % (e, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6))

if __name__ == "__main__":
    main()
