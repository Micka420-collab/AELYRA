"""L'atlas du feuillage : seize cases peintes par le calcul, sans une seule image empruntée.

Chaque case est une petite scène. Des feuilles (une grille courbe et un motif : contour, nervures, trous, bords roussis),
des tiges, des pétales et des aiguilles sont posés en trois dimensions, puis regardés de face avec un tampon de profondeur :
les chevauchements, l'ombre d'une feuille sur l'autre et le relief sont donc ceux d'un vrai rameau. On peint quatre fois
trop grand, on réduit, puis on étale la couleur au-delà de la découpe pour que les réductions ne prennent pas de liseré.

    python -m tools.titans.textures.feuillage                 # écrit T_AEL_feuillage_BC, _N et _ORM
    python -m tools.titans.textures.feuillage --planche P.png  # plus une planche de contrôle

Où est l'attache d'un rameau dans sa case ? En bas au milieu pour tout ce qui pousse, en haut pour ce qui pend
(liane_a, liane_b, mousse_pend). `lierre` se plaque et n'a pas d'attache. `feuille_a` porte des aiguilles (l'arbre de dos),
`feuille_b` des feuilles lancéolées et vernies (haies, buissons).

Couleur en sRVB, relief en convention DirectX (vert inversé, comme Unreal), ORM : ombre, rugosité, métal nul.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path

import numpy as np
from numba import njit
from scipy import ndimage as ndi
from scipy.interpolate import PchipInterpolator

from ..commun.forge import lineaire, lisser, unitaire
from ..commun.kit import FEUILLAGE
from ..commun.matieres import fichier

COTE = 512            # côté d'une case, en pixels
SUR = 4               # suréchantillonnage de la peinture
MARGE = 0.018         # bord laissé vide autour de ce qui flotte
SEUIL = 0.4           # découpe lue par le moteur : la même que dans matieres.py
ACCROCHES = {n: "haut" for n in ("liane_a", "liane_b", "mousse_pend")} | {"lierre": "aucune"}


# ------------------------------------------------------------------------------------------------ motifs
@dataclass
class Motif:
    """Une feuille à plat, en champs scalaires sur [0, 1]² : u en travers, v du pied vers la pointe."""
    a: np.ndarray              # découpe
    g: np.ndarray              # 0 au pied, 1 à la pointe
    n: np.ndarray              # nervures
    r: np.ndarray              # bords roussis, tour des trous
    t: np.ndarray              # marbrures, de -1 à 1
    sx: np.ndarray             # pentes du relief
    sy: np.ndarray
    pied: tuple = (0.5, 0.0)   # où s'attache le pétiole


def _bruit(alea, m, mailles, octaves=3):
    """Bruit doux de moyenne nulle, entre -1 et 1 environ."""
    s, poids = np.zeros((m, m), np.float32), 1.0
    for _ in range(octaves):
        k = int(mailles) + 3
        b = ndi.zoom(alea.random((k, k)).astype(np.float32), m / (k - 3) if k > 3 else m, order=3)[:m + 8, :m + 8]
        d = int(alea.integers(0, max(1, min(b.shape) - m + 1)))
        s += poids * (b[d:d + m, d:d + m] - 0.5)
        poids, mailles = poids * 0.55, mailles * 2.1
    return np.clip(s * 1.6, -1, 1)


def _gauss(x, s):
    return np.exp(-(x / s) ** 2)


def _pas(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _finir(alea, d, g, n, h, cote, pied, trous=0, roussi=0.35, ourlet=0.02, relief=1.0):
    """D'un champ de distance `d` (positif dedans, en largeur de feuille) aux champs d'un motif."""
    m = d.shape[0]
    pas = cote / m
    dedans = d > 0
    # Trous d'insectes : petits, irréguliers, cernés de brun, jamais sur la nervure.
    grain = _bruit(alea, m, 26, 2)
    anneau = np.zeros((m, m), np.float32)
    ys, xs = np.nonzero((d > 0.05 * cote) & (n < 0.25))
    for _ in range(trous if len(ys) else 0):
        i = int(alea.integers(0, len(ys)))
        yy, xx = np.mgrid[0:m, 0:m]
        r = alea.uniform(0.012, 0.034) * m
        q = np.hypot((xx - xs[i]) * alea.uniform(0.8, 1.25), yy - ys[i]) / r + 0.45 * grain
        dedans &= q > 1
        anneau = np.maximum(anneau, _pas(q, 2.4, 1.1))
    dist = ndi.distance_transform_edt(dedans).astype(np.float32) * pas
    a = np.clip(0.5 + np.where(dedans, dist, -ndi.distance_transform_edt(~dedans) * pas) / (1.6 * pas), 0, 1).astype(np.float32)
    # Le roussi ronge le bord par plaques et la pointe des lobes.
    plaque = _bruit(alea, m, 5, 3)
    r = _pas(roussi * 0.10 * cote * np.clip(plaque + 0.18 + 0.5 * (g - 0.72), 0, 1) - dist - 0.005 * cote, -0.012 * cote, 0.012 * cote)
    r = np.clip(np.maximum(r, anneau), 0, 1) * (a > 0)
    h = h - ourlet * cote * np.exp(-dist / (0.02 * cote)) + 0.0035 * cote * grain
    h = ndi.gaussian_filter(h, 1.2)
    sy, sx = np.gradient(h, pas)
    t = np.clip(0.75 * _bruit(alea, m, 7, 4) + 0.35 * grain, -1, 1)
    c = lambda x: np.asarray(x, np.float32)
    return Motif(a, c(np.clip(g, 0, 1)), c(np.clip(n, 0, 1)), c(r), c(t), c(sx * relief), c(sy * relief), pied)


def _profil(x, points):
    """Une largeur donnée par quelques points, sans facettes."""
    t, w = zip(*points)
    return PchipInterpolator(t, w, extrapolate=False)(np.clip(x, t[0], t[-1])).astype(np.float32)


def _toile(m, x0, y0, cote):
    q = (np.arange(m) + 0.5) / m * cote
    return np.meshgrid(x0 + q, y0 + q)


def motif_erable(alea, m=512, lobes=7, trous=1, roussi=0.4):
    """L'érable des marées : sept lobes en pointe, doublement dentés, sinus creusés à mi-rayon."""
    cote, x0, y0 = 1.86, -0.93, -0.70
    X, Y = _toile(m, x0, y0, cote)
    angles = np.radians([0, 41, -41, 83, -83, 128, -128][:lobes]) + alea.normal(0, 0.05, lobes)
    longs = np.array([1.0, 0.95, 0.95, 0.77, 0.77, 0.47, 0.47][:lobes]) * alea.uniform(0.92, 1.06, lobes)
    larges = np.array([0.195, 0.185, 0.185, 0.185, 0.185, 0.215, 0.215][:lobes]) * alea.uniform(0.92, 1.10, lobes)
    courbes = np.array([0, 0.07, -0.07, 0.13, -0.13, 0.18, -0.18][:lobes]) + alea.normal(0, 0.035, lobes)
    fuseau = [(-0.09, 0), (-0.04, 0.42), (0.0, 0.60), (0.10, 0.80), (0.26, 0.96), (0.42, 1.0), (0.56, 0.86), (0.70, 0.58), (0.82, 0.30), (0.92, 0.10), (1.0, 0.0)]
    d = np.full((m, m), -9.0, np.float32)
    g, v1, v2, dos = (np.zeros((m, m), np.float32) for _ in range(4))
    for a, l, w, c in zip(angles, longs, larges, courbes):
        t = (X * math.sin(a) + Y * math.cos(a)) / l
        s = (X * math.cos(a) - Y * math.sin(a)) / l + c * np.clip(t, 0, 1.2) ** 2
        cotes = np.abs(s)
        phase = alea.random(2)
        nd = 7 if l > 0.6 else 5
        env = _pas(t, 0.22, 0.44) * np.clip(1.03 - t, 0, 1) ** 0.6
        ph = np.where(s > 0, phase[0], phase[1])
        forme = _profil(t, fuseau)
        dents = env * (0.062 * ((t * nd + ph) % 1) ** 1.7 + 0.022 * ((t * nd * 3 + ph * 3) % 1) ** 1.4 - 0.026)
        q = np.where((t > -0.09) & (t < 1), (forme * w + dents * (forme > 0) - cotes) * l, -9.0)
        mieux = q > d
        # Le fond d'un sinus est arrondi : une union douce entre lobes voisins.
        d = np.where(np.minimum(q, d) > -0.06, np.maximum(q, d) + 0.25 * np.clip(0.045 - np.abs(q - d), 0, 1), np.maximum(q, d))
        v1 = np.maximum(v1, _gauss(s * l, 0.0120 * (1.12 - np.clip(t, 0, 1))) * ((t > -0.01) & (t < 0.985)))
        f = (t - cotes * 0.95) * nd + ph
        sec = _gauss((np.abs((f + 0.5) % 1 - 0.5)) / nd * l * 0.72, 0.0066) * _pas(cotes, 0.004, 0.03) * (t > 0.10)
        v2 = np.where(mieux, sec, v2)
        g = np.where(mieux, np.clip(t, 0, 1) ** 1.15, g)
        dos = np.where(mieux, 0.045 * l * np.cos(np.clip(((f + 0.5) % 1 - 0.5) * 2, -1, 1) * 1.2) * _pas(cotes, 0.0, 0.05) - 0.10 * cotes ** 1.5, dos)
    n = np.clip(v1 + 0.55 * v2, 0, 1)
    h = ndi.gaussian_filter(dos, 2.0) * 0.55 - 0.030 * ndi.gaussian_filter(v1, 1.5) - 0.010 * v2
    return _finir(alea, d, g, n, h, cote, (-x0 / cote, -y0 / cote), trous, roussi)


def motif_lancette(alea, m=384, large=0.30, dents=0.0, trous=1, roussi=0.25, ventre=0.42, nv=9, relief=1.0):
    """Une feuille lancéolée. Le motif est étiré : `large` donne le rapport largeur sur longueur."""
    q = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid((q - 0.5) * 1.06, q * 1.04 - 0.02)
    v = np.clip(V, 0, 1)
    k = math.log(0.5) / math.log(ventre)
    fuse = np.sin(np.pi * v ** k) ** 0.85 * (1 - 0.30 * v ** 6)
    ph = alea.random(2)
    dd = dents * np.where(U > 0, (v * 22 + ph[0]) % 1, (v * 22 + ph[1]) % 1) * np.sin(np.pi * v)
    larg = 0.5 * fuse + dd - 0.4 * dents
    axe = 0.03 * np.sin(v * 3 + ph[0] * 6)
    s = U - axe
    d = np.where((V > 0) & (V < 1), (larg - np.abs(s)), -9.0) * large
    g = v
    v1 = _gauss(s * large, 0.0105 * (1.15 - v))
    f = (v - np.abs(s) * large * 1.15 - 0.9 * (np.abs(s) * large) ** 2) * nv + 0.35 * (s > 0)
    ecart = np.abs((f + 0.5) % 1 - 0.5) / nv
    v2 = _gauss(ecart * 0.75, 0.0060) * _pas(np.abs(s) * large, 0.003, 0.02)
    n = np.clip(v1 + 0.24 * v2, 0, 1)
    h = 0.008 * np.cos(np.clip(((f + 0.5) % 1 - 0.5) * 2, -1, 1) * 1.3) - 0.014 * ndi.gaussian_filter(v1, 1.0) - 0.30 * (s * large) ** 2 / max(large, 0.05)
    # L'unité de travers vaut `large` fois l'unité de long : les distances et les pentes en tiennent compte.
    mo = _finir(alea, d / large, g, n, h, 1.0, (0.5, 0.02), trous, roussi, 0.010, relief)
    mo.sx /= max(large, 0.05) ** 0.5
    return mo


def motif_lierre(alea, m=384, trous=1):
    """Le lierre : cinq lobes courts, nervures pâles très nettes, bord entier."""
    cote, x0, y0 = 1.72, -0.86, -0.56
    X, Y = _toile(m, x0, y0, cote)
    angles = np.radians([0, 58, -58, 118, -118]) + alea.normal(0, 0.05, 5)
    longs = np.array([1.0, 0.82, 0.82, 0.56, 0.56]) * alea.uniform(0.92, 1.06, 5)
    fuseau = [(-0.12, 0), (0, 0.72), (0.15, 0.95), (0.32, 1.0), (0.5, 0.88), (0.7, 0.58), (0.86, 0.27), (0.95, 0.10), (1.0, 0)]
    d = np.full((m, m), -9.0, np.float32)
    g, v1, v2 = (np.zeros((m, m), np.float32) for _ in range(3))
    for k, (a, l) in enumerate(zip(angles, longs)):
        t = (X * math.sin(a) + Y * math.cos(a)) / l
        s = (X * math.cos(a) - Y * math.sin(a)) / l
        larg = _profil(t, fuseau) * (0.36 if k == 0 else 0.37)
        q = np.where((t > -0.12) & (t < 1), (larg - np.abs(s)) * l, -9.0)
        mieux = q > d
        d = np.where(np.minimum(q, d) > -0.15, np.maximum(q, d) + 0.25 * np.clip(0.11 - np.abs(q - d), 0, 1), np.maximum(q, d))
        v1 = np.maximum(v1, _gauss(s * l, 0.017 * (1.1 - np.clip(t, 0, 1))) * ((t > 0) & (t < 0.94)))
        f = (t - np.abs(s) * 0.9) * 6
        v2 = np.where(mieux, _gauss(np.abs((f + 0.5) % 1 - 0.5) / 6 * l * 0.74, 0.0080) * _pas(np.abs(s), 0.01, 0.05), v2)
        g = np.where(mieux, np.clip(t, 0, 1), g)
    n = np.clip(v1 + 0.5 * v2, 0, 1)
    h = -0.022 * ndi.gaussian_filter(v1, 1.5) - 0.008 * v2 - 0.05 * (X * X + Y * Y)
    return _finir(alea, d, g, n, h, cote, (-x0 / cote, -y0 / cote), trous, 0.2)


def motif_coeur(alea, m=384, trous=1):
    """Une feuille en cœur, pour les lianes."""
    q = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid(q - 0.5, q)
    v = np.clip(V, 0, 1)
    tour = [(0, 0.10), (0.02, 0.25), (0.07, 0.375), (0.16, 0.455), (0.28, 0.475), (0.42, 0.425), (0.58, 0.315), (0.74, 0.180), (0.88, 0.070), (0.96, 0.022), (1.0, 0)]
    creux = np.where(V < 0.15, 0.085 * np.sqrt(np.clip(1 - V / 0.15, 0, 1)), 0)
    d = np.minimum(_profil(v, tour) - np.abs(U), np.where(V < 0.15, np.abs(U) - creux, 9))
    w = V - 0.14 + 0.22 * np.clip(0.30 - V, 0, 1)
    v1 = _gauss(U, 0.013 * (1.1 - v)) * (V > 0.13)
    f = (w - np.abs(U) * 0.75) * 8
    v2 = _gauss(np.abs((f + 0.5) % 1 - 0.5) / 8 * 0.8, 0.0070) * _pas(np.abs(U), 0.008, 0.04)
    n = np.clip(v1 + 0.5 * v2, 0, 1)
    h = 0.010 * np.cos(np.clip(((f + 0.5) % 1 - 0.5) * 2, -1, 1) * 1.2) - 0.015 * ndi.gaussian_filter(v1, 1.5) - 0.25 * U * U
    return _finir(alea, d, v, n, h, 1.0, (0.5, 0.14), trous, 0.22)


def motif_penne(alea, m=384, lobes=11):
    """Une penne de fougère : un axe, des lobes ronds qui raccourcissent jusqu'à la pointe."""
    q = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid(q - 0.5, q)
    v = np.clip(V, 0, 1)
    env = 0.47 * (1 - v) ** 0.62 * _pas(v, -0.02, 0.05)
    p = v + np.abs(U) * -0.22
    f = p * lobes * (1 + 0.35 * p)
    c = np.abs((f % 1) - 0.5) * 2
    lobe = (1 - c ** 2.6) ** 0.5
    larg = env * (0.30 + 0.70 * lobe)
    d = np.where((V > 0) & (V < 1), larg - np.abs(U), -9)
    d = np.maximum(d, np.where((V > 0) & (V < 0.985), 0.035 * (1.1 - v) - np.abs(U), -9))
    v1 = _gauss(U, 0.030 * (1.15 - v))
    v2 = _gauss(((f % 1) - 0.5) * 0.09, 0.008) * _pas(np.abs(U), 0.02, 0.06)
    h = 0.06 * lobe * _pas(np.abs(U), 0.0, 0.08) - 0.03 * v1
    return _finir(alea, d, v, np.clip(v1 * 0.9 + 0.5 * v2, 0, 1), h, 1.0, (0.5, 0.0), 0, 0.12, 0.012, 0.6)


def motif_petale(alea, m=256, pointe=0.0, ventre=0.62, echancre=0.05, plis=7):
    """Un pétale : étroit au pied, large vers le bout, veines fines en éventail."""
    q = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid(q - 0.5, q)
    v = np.clip(V, 0, 1)
    k = math.log(0.5) / math.log(ventre)
    fuse = np.sin(np.pi * np.clip(v, 0, 1) ** k)
    larg = 0.48 * np.maximum(fuse, 0) ** (0.62 + 0.5 * pointe)
    d = np.where((V > 0) & (V < 1), larg - np.abs(U), -9)
    d = np.minimum(d, 1 - V - echancre * np.exp(-(U / 0.10) ** 2) - 0.02)
    a = np.arctan2(U, v + 0.12)
    n = 0.5 * _gauss(np.abs((a * plis * 2.2 + 0.5) % 1 - 0.5), 0.13) * _pas(v, 0.05, 0.3)
    h = 0.010 * np.cos(a * plis * 2.2 * 2 * np.pi) - 0.5 * U * U
    mo = _finir(alea, d, v, n, h, 1.0, (0.5, 0.0), 0, 0.04, 0.006, 0.55)
    mo.t *= 0.35
    return mo


def motif_disque(alea, m=256, grains=150):
    """Le cœur d'une fleur composée : des grains rangés en spirale."""
    q = (np.arange(m) + 0.5) / m * 2 - 1
    X, Y = np.meshgrid(q, q)
    R = np.hypot(X, Y)
    k = np.arange(grains)
    r, a = 0.95 * np.sqrt((k + 0.5) / grains), k * 2.399963
    from scipy.spatial import cKDTree
    dist, _ = cKDTree(np.stack([r * np.cos(a), r * np.sin(a)], 1)).query(np.stack([X.ravel(), Y.ravel()], 1))
    grain = np.clip(1 - dist.reshape(m, m) / 0.075, 0, 1)
    h = 0.05 * np.sqrt(grain) + 0.28 * np.sqrt(np.clip(1 - R * R, 0, 1))
    return _finir(alea, 0.98 - R, R, 0.6 * grain, h, 2.0, (0.5, 0.5), 0, 0.0, 0.0, 0.7)


def motif_plein(m=64):
    """Tiges, brins, aiguilles : la forme vient du ruban, le motif ne donne que des fibres."""
    q = (np.arange(m) + 0.5) / m
    U, V = np.meshgrid(q, q)
    un = np.ones((m, m), np.float32)
    fibre = np.clip(_gauss((U - 0.5), 0.09) + 0.35 * np.cos(U * 2 * np.pi * 5) ** 8, 0, 1).astype(np.float32)
    zero = np.zeros((m, m), np.float32)
    return Motif(un, V.astype(np.float32), fibre, zero, (0.5 * np.sin(V * 40) * np.sin(V * 13 + U * 3)).astype(np.float32), zero, zero, (0.5, 0.0))


_FAITS: dict[str, list[Motif]] = {}


def motifs() -> dict[str, list[Motif]]:
    """Tous les motifs, tirés une seule fois à graine fixe."""
    if not _FAITS:
        r = np.random.default_rng(410)
        _FAITS.update({
            "plein": [motif_plein()],
            "erable": [motif_erable(r, trous=k % 3, roussi=0.25 + 0.16 * (k % 4)) for k in range(6)],
            "laurier": [motif_lancette(r, large=0.34, trous=k % 2, roussi=0.16, ventre=0.46, nv=11) for k in range(4)],
            "saule": [motif_lancette(r, m=256, large=0.18, trous=0, roussi=0.2, ventre=0.40, nv=14) for _ in range(3)],
            "ronde": [motif_lancette(r, m=256, large=0.62, trous=k % 2, roussi=0.2, ventre=0.52, nv=7, dents=0.02) for k in range(3)],
            "lierre": [motif_lierre(r, trous=k % 2) for k in range(4)],
            "coeur": [motif_coeur(r, trous=k % 3) for k in range(4)],
            "penne": [motif_penne(r) for _ in range(3)],
            "petale": [motif_petale(r) for _ in range(3)],
            "rayon": [motif_petale(r, pointe=0.2, ventre=0.60, echancre=0.03, plis=4) for _ in range(2)],
            "bouton": [motif_petale(r, pointe=0.5, ventre=0.45, echancre=0.0, plis=3) for _ in range(2)],
            "disque": [motif_disque(r)],
        })
    return _FAITS


# ------------------------------------------------------------------------------------------------ peinture
@njit(cache=True, fastmath=True)
def _peindre(P, UV, motif, piles, A, Z, T, B1, B2):
    """Pose les triangles P[nt, 3, 3] (pixels, y vers le bas, z vers l'œil) avec découpe et profondeur."""
    hh, ww = Z.shape
    for t in range(P.shape[0]):
        ax, ay, az = P[t, 0, 0], P[t, 0, 1], P[t, 0, 2]
        bx, by, bz = P[t, 1, 0], P[t, 1, 1], P[t, 1, 2]
        cx, cy, cz = P[t, 2, 0], P[t, 2, 1], P[t, 2, 2]
        aire = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(aire) < 1e-9:
            continue
        inv = 1.0 / aire
        x0, x1 = max(0, int(math.floor(min(ax, bx, cx)))), min(ww - 1, int(math.ceil(max(ax, bx, cx))))
        y0, y1 = max(0, int(math.floor(min(ay, by, cy)))), min(hh - 1, int(math.ceil(max(ay, by, cy))))
        k, cote = piles[motif[t], 0], piles[motif[t], 1]
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                w1 = ((px - ax) * (cy - ay) - (cx - ax) * (py - ay)) * inv
                w2 = ((bx - ax) * (py - ay) - (px - ax) * (by - ay)) * inv
                w0 = 1.0 - w1 - w2
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                z = w0 * az + w1 * bz + w2 * cz
                if z <= Z[y, x]:
                    continue
                u = (w0 * UV[t, 0, 0] + w1 * UV[t, 1, 0] + w2 * UV[t, 2, 0]) * cote - 0.5
                v = (w0 * UV[t, 0, 1] + w1 * UV[t, 1, 1] + w2 * UV[t, 2, 1]) * cote - 0.5
                iu, iv = int(math.floor(u)), int(math.floor(v))
                fu, fv = u - iu, v - iv
                i0, i1 = min(max(iu, 0), cote - 1), min(max(iu + 1, 0), cote - 1)
                j0, j1 = min(max(iv, 0), cote - 1), min(max(iv + 1, 0), cote - 1)
                a = (A[k + j0 * cote + i0] * (1 - fu) + A[k + j0 * cote + i1] * fu) * (1 - fv) + (A[k + j1 * cote + i0] * (1 - fu) + A[k + j1 * cote + i1] * fu) * fv
                if a < 0.5:
                    continue
                Z[y, x], T[y, x], B1[y, x], B2[y, x] = z, t, w1, w2


def _lire(champ, u, v):
    """Lecture bilinéaire d'un champ de motif."""
    m = champ.shape[0]
    return ndi.map_coordinates(champ, [v * m - 0.5, u * m - 0.5], order=1, mode="nearest", prefilter=False)


BOIS = ("#5A3A2C", "#7A4632", "#8A5A42", "#3E2A22")


class Case:
    """Une case en cours de composition. Repère : x et y de 0 à 1, y vers le haut, z vers celui qui regarde."""

    def __init__(self, graine: int, cote=COTE, sur=SUR):
        self.alea, self.cote, self.sur = np.random.default_rng(graine), cote, sur
        self.P, self.UV, self.N, self.T, self.I, self.M = [], [], [], [], [], []
        self.fiches: list[tuple] = []                  # par feuille : quatre couleurs, rugosité, relief, éclat
        self.noms: list[tuple[str, int]] = []

    # -------------------------------------------------------------- pose
    def _motif(self, nom, variante=None):
        k = int(self.alea.integers(0, len(motifs()[nom]))) if variante is None else variante % len(motifs()[nom])
        if (nom, k) not in self.noms:
            self.noms.append((nom, k))
        return self.noms.index((nom, k))

    def fiche(self, couleurs, rugosite=0.62, relief=1.0, jeu=0.09):
        """`couleurs` : pied, pointe, nervure, roussi."""
        c = np.array([lineaire(x) for x in couleurs]) * self.alea.uniform(1 - jeu, 1 + jeu)
        self.fiches.append((c, rugosite, relief))
        return len(self.fiches) - 1

    def grille(self, P, UV, motif, fiche, N=None):
        """Une surface P[a, b, 3] avec ses UV[a, b, 2]."""
        P, UV = np.asarray(P, float), np.asarray(UV, float)
        du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
        if N is None:
            N = unitaire(np.cross(du, dv))
        T = unitaire(du - N * np.sum(du * N, -1, keepdims=True))
        q = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 3, a.shape[-1])
        for liste, a in ((self.P, P), (self.UV, UV), (self.N, N), (self.T, T)):
            liste.append(q(a).astype(np.float32))
        n = len(self.P[-1])
        self.I.append(np.full(n, fiche, np.int32)), self.M.append(np.full(n, motif, np.int32))

    def limbe(self, nom, pied, angle, taille, couleurs, large=1.0, tangage=0.0, roulis=0.0, creux=0.35, pli=0.12, vrille=0.0, rugosite=0.62, relief=1.0, jeu=0.09, k=7, variante=None, garde=None):
        """Une feuille. `pied` : l'attache ; `angle` : où va la pointe, en degrés, 90 = vers le haut ; `taille` : longueur du motif ;
        `large` : largeur sur longueur ; `tangage` : la pointe s'éloigne de l'œil ; `creux` : elle retombe ; `pli` : elle se ferme en V.
        Rend l'endroit où l'attache se trouve vraiment, ou None si la feuille sort de la case de plus de `garde`."""
        im = self._motif(nom, variante)
        m = motifs()[nom][self.noms[im][1]]
        u, v = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, k), indexing="ij")
        x, y = (u - m.pied[0]) * taille * large, (v - m.pied[1]) * taille
        z = -creux * (x * x + y * y) / taille - pli * np.abs(x) + vrille * x * y / taille
        a, b = math.radians(tangage), math.radians(roulis)
        y, z = y * math.cos(a) + z * math.sin(a), -y * math.sin(a) + z * math.cos(a)
        x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
        c, s = math.cos(math.radians(angle - 90)), math.sin(math.radians(angle - 90))
        P = np.stack([x * c - y * s, x * s + y * c, z], -1) + np.asarray(pied, float)
        # Rien ne dépasse de la case : on pousse la feuille vers l'intérieur s'il le faut.
        lo, hi = P[..., :2].min((0, 1)), P[..., :2].max((0, 1))
        pousse = np.maximum(0, MARGE - lo) - np.maximum(0, hi - (1 - MARGE))
        if garde is not None and np.hypot(*pousse) > garde:
            return None
        P[..., :2] += pousse
        self.grille(P, np.stack([u, v], -1), im, self.fiche(couleurs, rugosite, relief, jeu))
        return np.array([pied[0] + pousse[0], pied[1] + pousse[1], pied[2]])

    def ruban(self, points, largeurs, couleurs, nom="plein", rond=0.85, rugosite=0.75, relief=1.0, jeu=0.10, profondeur=None, tranche=None):
        """Une tige, un brin ou une aiguille le long d'un chemin (n, 3). `rond` : bombé de la section, 0 = plat."""
        p = np.asarray(points, float)
        if p.shape[1] == 2:
            p = np.column_stack([p, np.zeros(len(p))])
        w = np.broadcast_to(np.asarray(largeurs, float), len(p)) / 2
        t = unitaire(np.gradient(p, axis=0))
        c = unitaire(np.stack([t[:, 1], -t[:, 0], np.zeros(len(p))], 1))
        d = np.array([-1.0, 0.0, 1.0])
        P = p[None] + c[None] * (d[:, None, None] * w[None, :, None])
        P[1, :, 2] += w * rond * (1.0 if profondeur is None else profondeur)
        face = unitaire(np.cross(c, t))
        N = unitaire(face[None] * (1 - 0.55 * rond * np.abs(d))[:, None, None] + c[None] * (d * rond)[:, None, None])
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        uv = np.stack(np.meshgrid((d + 1) / 2, arc / max(arc[-1], 1e-9), indexing="ij"), -1)
        self.grille(P, uv, self._motif(nom), self.fiche(couleurs, rugosite, relief, jeu), N)

    def aiguilles(self, pieds, angles, longueurs, courbes, z1, largeurs, fiches, rond=0.7):
        """Des milliers de petits brins posés d'un seul coup : tous les paramètres sont des tableaux (n,)."""
        t = np.linspace(0, 1, 4)
        an = np.radians(angles[:, None] + courbes[:, None] * t)
        d = np.stack([np.cos(an), np.sin(an)], -1)
        q = np.concatenate([np.zeros((len(angles), 1, 2)), np.cumsum(d[:, :-1], 1)], 1) * (longueurs / 3)[:, None, None]
        ax = np.concatenate([pieds[:, None, :2] + q, (pieds[:, 2:3] + (z1 - pieds[:, 2])[:, None] * t)[..., None]], -1)       # n, 4, 3
        w = largeurs[:, None] * np.array([0.40, 0.50, 0.42, 0.09])
        c = np.stack([d[..., 1], -d[..., 0], np.zeros(an.shape)], -1)
        b = np.array([-1.0, 0.0, 1.0])
        P = ax[:, None] + c[:, None] * (b[None, :, None, None] * w[:, None, :, None])                                           # n, 3, 4, 3
        P[:, 1, :, 2] += w * rond
        N = unitaire(np.array([0, 0, 1.0]) * (1 - 0.55 * rond * np.abs(b))[None, :, None, None] + c[:, None] * (b * rond)[None, :, None, None])
        T = np.broadcast_to(c[:, None], P.shape)
        UV = np.broadcast_to(np.stack(np.meshgrid((b + 1) / 2, t, indexing="ij"), -1), P.shape[:3] + (2,))
        g = lambda a: np.stack([a[:, :-1, :-1], a[:, 1:, :-1], a[:, 1:, 1:], a[:, :-1, :-1], a[:, 1:, 1:], a[:, :-1, 1:]], 3).reshape(-1, 3, a.shape[-1]).astype(np.float32)
        for liste, a in ((self.P, P), (self.UV, UV), (self.N, N), (self.T, T)):
            liste.append(g(a))
        self.I.append(np.repeat(fiches, 12).astype(np.int32)), self.M.append(np.full(len(fiches) * 12, self._motif("plein"), np.int32))

    # -------------------------------------------------------------- cuisson
    def _passe(self, n):
        P = np.concatenate(self.P).astype(np.float32) * n
        P[..., 1] = n - P[..., 1]
        ms = [motifs()[a][b] for a, b in self.noms]
        piles = np.array([(0, m.a.shape[0]) for m in ms], np.int64)
        piles[1:, 0] = np.cumsum([m.a.size for m in ms])[:-1]
        A = np.concatenate([m.a.ravel() for m in ms]).astype(np.float32)
        Z, T = np.full((n, n), -1e9, np.float32), np.full((n, n), -1, np.int32)
        B1, B2 = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
        _peindre(P, np.concatenate(self.UV), np.concatenate(self.M), piles, A, Z, T, B1, B2)
        return Z / n, T, B1, B2

    def couverture(self, n=128):
        """La part de la case déjà couverte, et le masque, à petite échelle."""
        T = self._passe(n)[1]
        return float((T >= 0).mean()), T >= 0

    def cuire(self):
        """Rend (couleur linéaire, alpha, normale, ombre, rugosité) à la taille de la case."""
        n = self.cote * self.sur
        Z, T, B1, B2 = self._passe(n)
        plein = T >= 0
        t, b1, b2 = T[plein], B1[plein], B2[plein]
        w = np.stack([1 - b1 - b2, b1, b2], 1)[:, :, None]
        lire = lambda a: (np.concatenate(a)[t] * w).sum(1)
        uv, N, U = lire(self.UV), lire(self.N), lire(self.T)
        inst, mot = np.concatenate(self.I)[t], np.concatenate(self.M)[t]
        N = unitaire(N).astype(np.float32)
        U = unitaire(U - N * np.sum(U * N, 1, keepdims=True)).astype(np.float32)
        V = np.cross(N, U)
        ch = {k: np.zeros(len(t), np.float32) for k in ("g", "n", "r", "t", "sx", "sy")}
        for i, (a, b) in enumerate(self.noms):
            q = mot == i
            for k in ch:
                ch[k][q] = _lire(getattr(motifs()[a][b], k), uv[q, 0], uv[q, 1])
        pal = np.array([f[0] for f in self.fiches], np.float32)[inst]
        rug, rel = (np.array([f[i] for f in self.fiches], np.float32)[inst] for i in (1, 2))
        # Vue de dos, une feuille est plus pâle et plus mate, et son relief s'inverse.
        dos = N[:, 2] < 0
        N[dos] *= -1
        g, nv, ro, ta = (ch[k][:, None] for k in ("g", "n", "r", "t"))
        col = pal[:, 0] * (1 - g) + pal[:, 1] * g
        col = col * (1 + 0.17 * ta)
        col = col + (pal[:, 2] - col) * nv * 0.55
        col = col + (pal[:, 3] * (1 + 0.3 * ta) - col) * ro * 0.88
        col[dos] = col[dos] * 0.72 + 0.10 * col[dos].mean(1, keepdims=True) + 0.02
        sg = np.where(dos, -1.0, 1.0) * rel
        N2 = unitaire(N - U * (ch["sx"] * sg)[:, None] - V * (ch["sy"] * sg)[:, None])
        N2 = unitaire(N2 * np.array([0.72, 0.72, 1.0]))          # une carte trop accidentée scintille : on la calme un peu
        rug = np.clip(rug + 0.10 * ro[:, 0] - 0.07 * nv[:, 0] + 0.06 * ta[:, 0] + 0.12 * dos, 0.15, 1)
        # Ombre : le voisinage plus haut cache le ciel, à trois échelles ; et une ombre courte, lumière d'en haut à gauche.
        q = 2
        Zp = np.where(plein, Z, np.nan)
        fond = np.nanmin(Zp) - 0.05
        Zp = np.where(plein, Z, fond).reshape(n // q, q, n // q, q).mean((1, 3)).astype(np.float32)
        occ = np.zeros_like(Zp)
        for r, p in ((0.006, 0.45), (0.018, 0.40), (0.05, 0.30)):
            occ += p * np.clip((ndi.gaussian_filter(Zp, r * n / q, mode="nearest", truncate=2.5) - Zp) / (0.9 * r), 0, 1)
        portee = np.zeros_like(Zp)
        for i in range(1, 7):
            e = 0.0045 * i
            dz = ndi.shift(Zp, (e * 0.80 * n / q, e * 0.55 * n / q), order=0, mode="nearest") - Zp - e * 0.9
            portee = np.maximum(portee, _pas(dz, 0, 0.012) * (1.12 - 0.12 * i))
        portee = ndi.gaussian_filter(portee, 0.0022 * n / q)
        occ, portee = (np.repeat(np.repeat(x, q, 0), q, 1)[plein] for x in (np.clip(occ, 0, 1), np.clip(portee, 0, 1)))
        col = col * (1 - 0.34 * portee - 0.30 * occ)[:, None]
        ao = np.clip(1 - 0.62 * occ - 0.25 * portee, 0, 1)

        def reduire(x):
            y = np.zeros((n, n) + x.shape[1:], np.float32)
            y[plein] = x
            y = y.reshape((self.cote, self.sur, self.cote, self.sur) + x.shape[1:])
            return y.mean((1, 3))
        al = plein.reshape(self.cote, self.sur, self.cote, self.sur).mean((1, 3)).astype(np.float32)
        d = np.maximum(al, 1e-6)
        return reduire(col) / d[..., None], al, unitaire(reduire(N2) / d[..., None] + (0, 0, 1e-6)), reduire(ao) / d, reduire(rug) / d


def _etaler(x, al):
    """Remplit ce qui est hors de la découpe avec la couleur voisine, de proche en proche (pyramide aller-retour)."""
    x = x if x.ndim == 3 else x[..., None]
    a = np.clip((al - 0.25) / 0.5, 0, 1).astype(np.float64)[..., None]
    niveaux = [(x * a, a)]
    while niveaux[-1][0].shape[0] > 1:
        p, q = niveaux[-1]
        h = p.shape[0] // 2
        niveaux.append((p.reshape(h, 2, h, 2, -1).mean((1, 3)), q.reshape(h, 2, h, 2, 1).mean((1, 3))))
    fond = niveaux[-1][0] / np.maximum(niveaux[-1][1], 1e-9)
    for p, q in reversed(niveaux[:-1]):
        fond = ndi.zoom(fond, (2, 2, 1), order=1, grid_mode=True, mode="nearest")
        plein = np.clip(q * 1.0, 0, 1)
        fond = p + fond * (1 - plein)
    return fond


# ------------------------------------------------------------------------------------------------ compositions
ROUGE = [("#9E1F1B", "#C4301D"), ("#A8231C", "#D9431E"), ("#B22A1D", "#DC4A20"), ("#8E1C1C", "#B92A1D"), ("#AE281C", "#D03A1D")]
ORANGE = [("#C2461E", "#E98A34"), ("#B63A1D", "#E2702A")]
VERT = [("#7D9A3E", "#A3BC5C"), ("#8FA84A", "#AFC566"), ("#86A046", "#9DB654"), ("#748F3B", "#93AD4E")]
VERT_DORE = [("#A3AD4C", "#C9C36A")]


def _tire(alea, *lots):
    """Une couleur dans des lots pondérés : (poids, lot)..."""
    p = np.array([x[0] for x in lots], float)
    lot = lots[int(alea.choice(len(lots), p=p / p.sum()))][1]
    return lot[int(alea.integers(0, len(lot)))]


def _chemin(alea, a, angle, longueur, courbe=0.0, n=14, z0=0.0, z1=0.0, onde=0.0):
    """Un arc partant de `a` : `courbe` en degrés de dérive jusqu'au bout."""
    t = np.linspace(0, 1, n)
    an = np.radians(angle + courbe * t + onde * np.sin(t * 6.3 + alea.uniform(0, 6)))
    d = np.stack([np.cos(an), np.sin(an)], 1) * longueur / (n - 1)
    p = np.asarray(a[:2], float) + np.concatenate([[(0, 0)], np.cumsum(d[:-1], 0)])
    return np.column_stack([p, z0 + (z1 - z0) * t])


def _silhouette(alea, cx, cy, rx, ry, puissance=2.5, lobes=0.06, creux_bas=0.0):
    """Le contour d'un rameau : une ellipse gonflée, à lobes irréguliers. Fonction (x, y) -> positive dedans.
    `creux_bas` : le bas s'amincit vers la tige."""
    ph = alea.uniform(0, 6.28, 3)

    def f(x, y):
        a = np.arctan2(y - cy, x - cx)
        r = 1 + lobes * (np.sin(3 * a + ph[0]) + 0.7 * np.sin(5 * a + ph[1]) + 0.5 * np.sin(8 * a + ph[2]))
        r = r - creux_bas * np.clip(-np.sin(a), 0, 1) ** 2
        return 1 - (np.abs((x - cx) / (rx * r)) ** puissance + np.abs((y - cy) / (ry * r)) ** puissance)
    return f


def _doigts(alea, cx, cy, rayon, n=6, fond=0.17, large=0.10, premier=None):
    """Le contour d'un rameau en doigts : un disque irrégulier, entaillé entre les pousses. De loin, ces entailles font le feuillage."""
    ph = alea.uniform(0, 6.28, 2)
    a0 = (alea.uniform(0, 360) if premier is None else premier) + (np.arange(n) + alea.uniform(-0.22, 0.22, n)) * 360 / n
    a0 = np.radians(a0)
    creux, ouv = fond * alea.uniform(0.75, 1.3, n), large * alea.uniform(0.8, 1.25, n)

    def f(x, y):
        dx, dy = x - cx, y - cy
        a, d = np.arctan2(dy, dx), np.hypot(dx, dy)
        v = rayon * (1 + 0.035 * np.sin(3 * a + ph[0]) + 0.03 * np.sin(5 * a + ph[1])) - d
        for k in range(n):
            le, tr = dx * math.cos(a0[k]) + dy * math.sin(a0[k]), np.abs(-dx * math.sin(a0[k]) + dy * math.cos(a0[k]))
            dedans = le - (rayon - creux[k])                      # l'entaille s'ouvre du fond vers le bord
            v = np.where(dedans > 0, np.minimum(v, tr - 0.5 * ouv[k] * dedans / creux[k]), v)
        return v
    return f


def _combler(c: Case, but, forme, poser, essais=260, n=96):
    """Bouche les vides de la silhouette jusqu'à la couverture voulue, sans toujours commencer par le plus grand."""
    q = (np.arange(n) + 0.5) / n
    X, Y = np.meshgrid(q, 1 - q)
    dans = forme(X, Y) > 0
    for _ in range(essais):
        part, plein = c.couverture(n)
        if part >= but:
            break
        vide = ndi.distance_transform_edt(np.pad(dans & ~plein, 1))[1:-1, 1:-1] / n
        j, i = np.nonzero(vide > 0.62 * vide.max())
        k = int(c.alea.integers(0, len(j)))
        poser(X[j[k], i[k]], Y[j[k], i[k]], vide[j[k], i[k]])


def _cap(ch, j=-1, k=-3):
    return math.degrees(math.atan2(*(ch[j] - ch[k])[[1, 0]]))


def rameau_erable(c: Case, lots, but=0.60, taille=0.262, penche=0.0, retombe=0.0, nervure="#D68A58", roussi="#5E2A18", bois=("#4B2620", "#7C3428"), petiole=("#8A2C22", "#B23A26", "#D07048", "#5A241C")):
    """Un rameau plat, étagé comme les étages d'un érable : paires de brindilles opposées, feuilles tournées vers la lumière."""
    r = c.alea
    axe = lisser([(0.5, -0.01, -0.03), (0.49 + 0.10 * penche, 0.18, -0.02), (0.52 + 0.20 * penche, 0.38, -0.01), (0.49 + 0.30 * penche, 0.55, 0.0), (0.51 + 0.36 * penche, 0.69, 0.0)], 40)
    c.ruban(axe, np.linspace(0.017, 0.006, 40), (*bois, "#A8604A", "#3A1C18"))
    points = [axe[8:]]
    forme = _doigts(r, 0.5, 0.500, 0.500, 6, 0.150, 0.085, premier=30 + 25 * penche)

    def feuille(p, angle, k=1.0, z=0.0, pet=0.05, garde=0.035, bord=0.010):
        """La feuille d'abord, puis le pétiole qui va jusqu'à elle."""
        d = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
        pied, pointe = _tire(r, *lots)
        a = angle - retombe * math.copysign(1, d[0]) * r.uniform(0.6, 1.3) + r.normal(0, 13)
        q = np.asarray(p[:2]) + d * pet * r.uniform(0.7, 1.3)
        m = q + taille * k * 0.42 * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        if forme(m[0], m[1]) < bord:                      # elle boucherait une entaille
            return
        q = c.limbe("erable", (*q, z), a, taille * k * r.uniform(0.86, 1.12), (pied, pointe, nervure, roussi), tangage=r.normal(12, 16), roulis=r.normal(0, 18),
                    creux=r.uniform(0.15, 0.6), pli=r.uniform(0.02, 0.18), vrille=r.uniform(-0.5, 0.5), rugosite=r.uniform(0.52, 0.66), garde=garde)
        if q is not None:
            m = (np.asarray(p[:2]) + q[:2]) / 2 + np.array([-d[1], d[0]]) * r.uniform(-0.012, 0.012)
            c.ruban(lisser([(p[0], p[1], p[2]), (*m, (p[2] + z) / 2), (q[0], q[1], z - 0.002)], 7), np.linspace(0.0065, 0.0042, 7), petiole)

    for t, lo, ouv in ((0.20, 0.30, 64), (0.44, 0.33, 58), (0.68, 0.28, 48), (0.92, 0.16, 40)):
        i = int(t * 39)
        dire = _cap(axe, min(39, i + 2), i - 2)
        for s in (-1, 1):
            z = r.uniform(-0.02, 0.05)
            ch = _chemin(r, axe[i], dire + s * (ouv + r.normal(0, 6)), lo * r.uniform(0.86, 1.14), -s * r.uniform(6, 30) - s * retombe * 0.5, 16, axe[i, 2], z)
            c.ruban(ch, np.linspace(0.0095, 0.0045, 16), (*bois, "#A8604A", "#3A1C18"))
            points.append(ch[4:])
            for j, k in ((7, 0.86), (12, 0.94)):
                an = _cap(ch, j, j - 2)
                for q in (-1, 1):
                    feuille(ch[j], an + q * r.uniform(46, 76), k, z + r.uniform(0.0, 0.05), 0.045)
            feuille(ch[-1], _cap(ch), 1.05, z + 0.06, 0.035, 0.09)
    an = _cap(axe)
    for q in (-52, 48, 0):
        feuille(axe[-1], an + q, 0.95 if q else 1.08, 0.07 + 0.02 * (q == 0), 0.05, 0.09)
    pts = np.concatenate(points)

    def boucher(x, y, vide):
        nonlocal pts
        k = float(np.clip(vide / 0.06, 0.78, 1.0)) * r.uniform(0.92, 1.06)
        d = np.hypot(pts[:, 0] - x, pts[:, 1] - y)
        p = pts[int(np.argmin(d + 0.4 * np.maximum(0, pts[:, 1] - y)))]
        l = math.hypot(x - p[0], y - p[1])
        a = math.degrees(math.atan2(y - p[1], x - p[0])) if l > 0.03 else r.uniform(20, 160)
        if l > 0.13:                                     # trop loin d'un bois : on y mène une brindille
            ch = _chemin(r, p, a + r.uniform(-14, 14), l - 0.07, r.uniform(-22, 22), 9, p[2], -0.04)
            c.ruban(ch, np.linspace(0.0062, 0.0042, 9), (*bois, "#A8604A", "#3A1C18"))
            pts = np.concatenate([pts, ch[3:]])
            p, l = ch[-1], 0.07
        # Le milieu du limbe tombe dans le vide : l'attache est donc un peu en deçà.
        feuille(p, a, k, -0.05 + r.uniform(-0.03, 0.02), max(0.012, l - 0.13 * taille * k), 0.05, -0.02)
    _combler(c, but, forme, boucher, 420)


def case_erable_a(c):
    rameau_erable(c, [(0.88, ROUGE), (0.12, ORANGE)], 0.565)


def case_erable_b(c):
    rameau_erable(c, [(0.78, ROUGE), (0.22, ORANGE)], 0.56, taille=0.232, penche=0.20, retombe=24)


def case_erable_vert(c):
    rameau_erable(c, [(0.88, VERT), (0.12, VERT_DORE)], 0.565, nervure="#C3CF86", roussi="#A08A44", bois=("#5A4630", "#7E6A3C"), petiole=("#8A5A34", "#A89A54", "#C9C080", "#5A4A2C"))


def case_feuille_a(c):
    """Un rameau d'aiguilles bleu-vert sombre : des pousses séparées, en écouvillons, plus claires au bout. Les jours entre elles
    comptent autant qu'elles : une palme pleine se lirait comme une seule grande feuille."""
    r = c.alea
    bois = ("#4A3E36", "#685848", "#7E6E5C", "#2C2520")
    sombre, clair = [("#1C3630", "#365C4E"), ("#223F37", "#446C5A"), ("#1A3233", "#305453"), ("#243E33", "#42664F")], [("#3A5C48", "#7C9E78"), ("#446650", "#8AAA80")]
    fs = [c.fiche((*x, "#8CAA98", "#7A5A38"), 0.58, jeu=0.18) for x in sombre for _ in range(5)]
    fn = [c.fiche(("#122622", "#223E36", "#4A6458", "#5A4A34"), 0.66, jeu=0.14) for _ in range(4)]
    fc = [c.fiche((*x, "#AAC6A4", "#7A5A38"), 0.55, jeu=0.12) for x in clair for _ in range(4)]
    lots = []

    def garnir(ch, k, fond=False, pas=0.0043):
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ch, axis=0), axis=1))])
        n = max(8, int(arc[-1] / pas))
        u = np.repeat(np.linspace(0.02, 1.0, n), 2)
        s_ = np.tile([-1.0, 1.0], n)
        pied = np.stack([np.interp(u * arc[-1], arc, ch[:, i]) for i in range(3)], 1)
        d = np.gradient(ch, axis=0)
        an = np.degrees(np.arctan2(np.interp(u * arc[-1], arc, d[:, 1]), np.interp(u * arc[-1], arc, d[:, 0])))
        bout = u > 0.80
        m = len(u)
        pal = int(r.integers(0, len(fs)))
        fi = np.where(r.random(m) < 0.72, fs[pal], np.array(fs)[r.integers(0, len(fs), m)])
        fi = np.where(bout & (r.random(m) < 0.55), np.array(fc)[r.integers(0, len(fc), m)], fi)
        if fond:
            fi = np.array(fn)[r.integers(0, len(fn), m)]
        # L'écouvillon s'effile : longues aiguilles au milieu, courtes au bout, toutes couchées vers la pointe.
        lo = 0.0545 * k * (0.62 + 0.50 * np.sin(np.pi * np.clip(0.18 + 0.72 * u, 0, 1))) * r.uniform(0.80, 1.18, m)
        lots.append((pied, an + s_ * r.normal(np.where(bout, 20, 38), 8), lo, -s_ * r.uniform(2, 18, m), pied[:, 2] + r.uniform(-0.014, 0.022, m), 0.0102 * r.uniform(0.8, 1.15, m), fi))

    axe = lisser([(0.5, -0.01, 0), (0.508, 0.22, 0.01), (0.488, 0.48, 0.02), (0.50, 0.74, 0.02), (0.515, 0.905, 0.02)], 48)
    c.ruban(axe, np.linspace(0.016, 0.005, 48), bois)
    garnir(axe[6:], 0.95)
    limite = 0.5 - 1.6 * MARGE - 0.030

    def pousse(dep, an, lo, z0, z1, k, fond, courbe):
        ch = _chemin(r, dep, an, lo, courbe, 20, z0, z1)
        e = min(1.0, limite / max(1e-6, np.abs(ch[:, 0] - 0.5).max()))
        ch[:, 0] = 0.5 + (ch[:, 0] - 0.5) * e
        ch[:, 1] = np.minimum(ch[:, 1], 0.945)
        c.ruban(ch, np.linspace(0.0080, 0.0032, 20), bois)
        garnir(ch, k, fond)
        return ch

    # Le fond d'abord, sombre et court ; puis neuf paires de pousses qui ne se touchent pas toutes.
    for t in np.linspace(0.12, 0.72, 5):
        i = int(t * 47)
        for s in (-1, 1):
            pousse(axe[i], 90 + s * (62 - 22 * t + r.normal(0, 6)), 0.33 * r.uniform(0.8, 1.1), -0.10, -0.12, 0.92, True, -s * r.uniform(5, 25))
    for j, t in enumerate(np.linspace(0.09, 0.90, 9)):
        for s in (-1, 1):
            i = int(np.clip(t + s * 0.022 + r.normal(0, 0.008), 0.05, 0.95) * 47)
            lo = 0.505 * math.sin(math.pi * min(1, 0.36 + 0.55 * t)) ** 0.8 * r.uniform(0.80, 1.08)
            z = r.uniform(-0.03, 0.06)
            ch = pousse(axe[i], 90 + s * (66 - 30 * t + r.normal(0, 5)), lo, axe[i, 2], z, 1.0, False, -s * r.uniform(10, 32))
            for f in ((7, 0.40), (12, 0.30)) if lo > 0.22 else ((9, 0.32),):
                for q in (-1, 1):
                    if r.random() < 0.86:
                        an = math.degrees(math.atan2(*(ch[f[0]] - ch[f[0] - 1])[[1, 0]]))
                        c2 = _chemin(r, ch[f[0]], an + q * r.uniform(30, 44), lo * f[1] * r.uniform(0.8, 1.1), -q * 14, 10, z, z + r.uniform(-0.02, 0.03))
                        if np.abs(c2[-1, 0] - 0.5) > 0.445 or c2[-1, 1] > 0.945 or c2[-1, 1] < 0.03:
                            continue
                        c.ruban(c2, np.linspace(0.005, 0.003, 10), bois)
                        garnir(c2, 0.84)
    c.aiguilles(*(np.concatenate([l[i] for l in lots]) for i in range(7)))


def case_feuille_b(c):
    """Feuillage persistant à feuilles lancéolées et vernies, pousses claires au bout."""
    r = c.alea
    bois = ("#4C4030", "#6E6844", "#8A865C", "#2E261E")
    vieux = [("#2C5247", "#4A7A68"), ("#345C4C", "#578A72"), ("#28493F", "#437062"), ("#3B6450", "#639078")]
    jeune = [("#5D8A5C", "#93B77E"), ("#6B955F", "#A6C48A")]
    axe = lisser([(0.5, -0.01, -0.02), (0.49, 0.2, -0.01), (0.51, 0.45, 0), (0.50, 0.70, 0.01)], 30)
    c.ruban(axe, np.linspace(0.018, 0.008, 30), bois)
    tiges = [(axe, 0.30)]
    for t, lo, ouv in ((0.18, 0.44, 58), (0.36, 0.42, 48), (0.56, 0.38, 38), (0.78, 0.30, 30)):
        for s in (-1, 1):
            i = int(t * 29)
            ch = _chemin(r, axe[i], 90 + s * (ouv + r.normal(0, 5)), lo * r.uniform(0.9, 1.08), -s * r.uniform(4, 26), 18, axe[i, 2], r.uniform(-0.02, 0.05))
            c.ruban(ch, np.linspace(0.010, 0.0045, 18), bois)
            tiges.append((ch, 0.12))
    pts = np.concatenate([t[0] for t in tiges])

    def feuille(p, an, k, z, pal):
        c.limbe("laurier", (p[0], p[1], z), an, 0.215 * k * r.uniform(0.85, 1.12), (*pal, "#A9C49A", "#8A6A3A"), large=0.35 * r.uniform(0.9, 1.15), tangage=r.normal(14, 14), roulis=r.normal(0, 20),
                creux=r.uniform(0.2, 0.7), pli=r.uniform(0.10, 0.34), rugosite=r.uniform(0.34, 0.46), relief=1.2)
    for ch, depart in tiges:
        n = max(5, int(len(ch) * 0.52))
        for k, u in enumerate(np.linspace(depart, 0.97, n)):
            j = min(len(ch) - 2, int(u * (len(ch) - 1)))
            an = math.degrees(math.atan2(*(ch[j + 1] - ch[j])[[1, 0]]))
            for s in ((-1, 1) if u > 0.8 else ((-1) ** k,)):
                feuille(ch[j], an + s * r.uniform(30, 60) * (1 - 0.45 * u), 0.78 + 0.22 * math.sin(math.pi * u), ch[j, 2] + r.uniform(0.0, 0.05), _tire(r, (1 - 0.8 * (u > 0.85), vieux), (0.9 * (u > 0.85) + 0.02, jeune)))
        an = math.degrees(math.atan2(*(ch[-1] - ch[-2])[[1, 0]]))
        feuille(ch[-1], an, 0.84, ch[-1, 2] + 0.06, _tire(r, (0.3, vieux), (0.7, jeune)))

    def boucher(x, y, vide):
        p = pts[int(np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - y) + 0.5 * np.maximum(0, pts[:, 1] - y)))]
        a = (math.degrees(math.atan2(y - p[1], x - p[0])) if math.hypot(x - p[0], y - p[1]) > 0.02 else r.uniform(30, 150)) + r.uniform(-34, 34)
        d = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))])
        q = np.array([x, y]) - d * 0.09
        c.ruban(np.array([[p[0], p[1], -0.05], [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, -0.05], [q[0], q[1], -0.05]]), 0.004, bois)
        feuille(q, a + r.normal(0, 14), 0.95, -0.05 + r.uniform(-0.03, 0.01), _tire(r, (1, vieux)))
    _combler(c, 0.62, _silhouette(r, 0.5, 0.52, 0.485, 0.460, 2.15, 0.05, 0.10), boucher, 220)


def case_liane_a(c):
    """Lianes à feuilles en cœur. Elles entrent par toute la largeur du haut et finissent à des hauteurs différentes."""
    r = c.alea
    bois = ("#4E4A30", "#6E7A44", "#8E9A62", "#3A3422")
    vert = [("#3E6A3A", "#6E9A52"), ("#4A7640", "#82AA5C"), ("#35603A", "#5E8A50"), ("#517C3E", "#93B565")]
    bouts = [0.60, 0.95, 0.42, 0.80, 0.97, 0.52, 0.70, 0.90, 0.38, 0.62]
    for k, (x, lo) in enumerate(zip((0.08, 0.20, 0.29, 0.36, 0.49, 0.57, 0.64, 0.78, 0.86, 0.93), bouts)):
        z = 0.05 * ((k * 3) % 4) - 0.06 - 0.10 * (lo < 0.55)
        n = 46
        t = np.linspace(0, 1, n)
        px = x + 0.030 * np.sin(t * r.uniform(5, 9) + r.uniform(0, 6)) + r.uniform(-0.04, 0.04) * t
        ch = np.stack([np.clip(px, 0.04, 0.96), 1.0 - t * lo, np.full(n, z)], 1)
        c.ruban(ch, np.linspace(0.0095, 0.003, n), bois)
        s = 1 if r.random() < 0.5 else -1
        for u in np.arange(0.015, 0.99, 0.052 / lo):
            j = int(u * (n - 1))
            s = -s
            k2 = (1.05 - 0.45 * u) * r.uniform(0.82, 1.15)
            a = -90 + s * r.uniform(28, 78)
            pet = _chemin(r, ch[j], -90 + s * r.uniform(50, 95), 0.030 * k2, -s * 30, 5, z, z + 0.02)
            c.ruban(pet, 0.0032, bois)
            c.limbe("coeur", (*pet[-1, :2], z + r.uniform(0.01, 0.05)), a, 0.120 * k2, (*_tire(r, (1, vert)), "#BFD08A", "#8A6A34"), large=0.92, tangage=r.normal(16, 14), roulis=r.normal(0, 24), creux=0.5, pli=0.12, rugosite=0.5)
    # Deux vrilles.
    for x in (0.27, 0.66):
        t = np.linspace(0, 1, 40)
        c.ruban(np.stack([x + 0.05 * t + 0.018 * np.cos(t * 26) * t, 0.55 - 0.16 * t + 0.018 * np.sin(t * 26) * t, np.full(40, 0.09)], 1), 0.0030, bois)


def case_liane_b(c):
    """Lianes fines à folioles paires, avec quelques grappes mauves : elles s'emmêlent plus légèrement que liane_a."""
    r = c.alea
    bois = ("#5A5238", "#7E8452", "#9AA36C", "#3A3422")
    vert = [("#4F7A4A", "#8DB06A"), ("#5C8650", "#A3BE78"), ("#446C48", "#769C62")]
    for k, (x, lo) in enumerate(zip((0.06, 0.15, 0.21, 0.29, 0.37, 0.44, 0.50, 0.57, 0.65, 0.71, 0.80, 0.87, 0.94), (0.66, 0.96, 0.45, 0.58, 0.88, 0.40, 0.97, 0.62, 0.92, 0.44, 0.76, 0.52, 0.70))):
        z = 0.04 * ((k * 2) % 5) - 0.08 - 0.08 * (lo < 0.5)
        n = 50
        t = np.linspace(0, 1, n)
        px = x + 0.022 * np.sin(t * r.uniform(4, 8) + r.uniform(0, 6)) + r.uniform(-0.03, 0.03) * t
        ch = np.stack([np.clip(px, 0.03, 0.97), 1.0 - t * lo, np.full(n, z)], 1)
        c.ruban(ch, np.linspace(0.0075, 0.0022, n), bois)
        for u in np.arange(0.01, 0.985, 0.028 / lo):
            j = int(u * (n - 1))
            for s in (-1, 1):
                if r.random() < 0.90:
                    c.limbe("saule", (ch[j, 0], ch[j, 1], z + r.uniform(0, 0.03)), -90 + s * r.uniform(34, 66), 0.077 * (1.12 - 0.5 * u) * r.uniform(0.85, 1.2), (*_tire(r, (1, vert)), "#C9D79A", "#8A6A34"),
                            large=0.40, tangage=r.normal(10, 12), roulis=r.normal(0, 22), creux=0.5, pli=0.2, rugosite=0.5, k=5)
        if k in (1, 6, 8):
            y0 = 1 - lo * 0.62
            for i in range(52):
                q = i / 51
                w = 0.040 * (1 - q) ** 0.8
                e = r.uniform(-1, 1)
                ton = ("#8468B4", "#B49CDA") if r.random() < 0.35 + 0.5 * q else ("#A892CC", "#DDD0EE")
                c.limbe("petale", (x + e * w, y0 - 0.20 * q, z + 0.04 + 0.03 * (1 - abs(e))), -90 + 62 * e + r.uniform(-24, 24), 0.024 * (1.15 - 0.6 * q) * r.uniform(0.8, 1.2), (*ton, "#F2EAF8", "#7A5A7A"), large=0.72, tangage=r.normal(0, 24), creux=0.6, pli=0.35, rugosite=0.6, k=4)


def case_mousse_pend(c):
    """Barbe de mousse : des mèches gris-vert pâle, inégales, qui se tordent et s'accrochent les unes aux autres."""
    r = c.alea
    tons = [("#7F8F70", "#B2C09C"), ("#8C9C7C", "#C3CDAE"), ("#728464", "#9DAC88"), ("#9BA688", "#CFD6BC")]
    tient = lambda x: 0.5 + (x - 0.5) * np.minimum(1, 0.475 / np.maximum(np.abs(x - 0.5), 1e-6))
    x = 0.02
    while x < 0.985:
        large = r.uniform(0.022, 0.062)
        x += large * 0.62
        z, lo = r.uniform(-0.08, 0.07), r.uniform(0.40, 0.97) * (1 - 0.35 * abs(x - 0.5))
        derive = r.normal(0, 0.030)
        vague, ph = r.uniform(3, 7), r.uniform(0, 6)
        for i in range(int(700 * large)):
            n = 24
            t = np.linspace(0, 1, n)
            l = lo * r.uniform(0.35, 1.0) ** 0.8
            e = r.normal(0, 0.55)
            # La mèche s'ouvre, puis se resserre en pointe ; chaque filament y serpente à son rythme.
            px = x + large * e * (0.55 + 0.75 * np.sin(np.pi * np.minimum(1, t * 0.95)) - 0.55 * t) + derive * t * l / lo + 0.012 * np.sin(t * vague + ph) + 0.0075 * np.sin(t * r.uniform(12, 30) + r.uniform(0, 6)) * np.minimum(1, t * 5)
            ch = np.stack([tient(px), 1.0 - t * l, z + 0.03 * (1 - min(1, abs(e))) + 0.012 * np.sin(t * 9 + i)], 1)
            ton = (*_tire(r, (1, tons)), "#D6DCC2", "#8A7A54")
            c.ruban(ch, np.linspace(0.0050, 0.0018, n) * r.uniform(0.7, 1.4), ton, rond=0.6, rugosite=0.94, jeu=0.16)
            js = r.integers(3, n - 1, 4)
            pied = ch[js]
            c.aiguilles(pied, -90 + r.uniform(-95, 95, 4), r.uniform(0.012, 0.030, 4), r.uniform(-90, 90, 4), pied[:, 2] + 0.008, np.full(4, 0.0075), np.array([c.fiche(ton, 0.94, jeu=0.16)] * 4))
        x += large * 0.62


def _brins(c, n, haut, ouverture, tons, large=0.011, retombe=70, base=0.15, sec=0.08, z=0.10):
    """Une touffe : les brins partent d'un pied étroit et retombent d'autant plus qu'ils sont au bord."""
    r = c.alea
    for i in range(n):
        u = -1 + 2 * (i + r.random()) / n
        x = 0.5 + base * u * r.uniform(0.5, 1)
        an = 90 - ouverture * u * r.uniform(0.35, 1.1) + r.normal(0, 7)
        h = haut * r.uniform(0.48, 1.04) * (1 - 0.20 * abs(u))
        ch = _chemin(r, (x, -0.01), an, h, math.copysign(retombe, an - 90) * r.uniform(0.15, 1.0) * (0.25 + 0.75 * abs(u)), 16, r.uniform(-z, 0), r.uniform(0, z))
        # Un brin trop long se raccourcit au lieu de s'écraser contre le bord.
        dep = max(np.abs(ch[:, 0] - 0.5).max() / (0.5 - MARGE), ch[:, 1].max() / (1 - MARGE))
        ch[:, :2] = ch[0, :2] + (ch[:, :2] - ch[0, :2]) * min(1.0, 0.985 / dep) ** 1.15
        w = large * r.uniform(0.7, 1.25)
        t = np.linspace(0, 1, 16)
        c.ruban(ch, w * (0.55 + 0.45 * np.sin(np.pi * np.minimum(1, 0.25 + 0.5 * t))) * (1 - t ** 3.5) + 0.0008, (*(("#8A7440", "#C4AC68") if r.random() < sec else _tire(r, (1, tons))), "#D6DEA0", "#A08848"), rond=0.45, rugosite=0.6, jeu=0.14)


def case_herbe_a(c):
    _brins(c, 230, 0.93, 44, [("#4A6A30", "#8DAE55"), ("#54763A", "#9DBC62"), ("#3F6030", "#7A9E4C"), ("#5F7F3A", "#B1C872")], 0.0125, 62, 0.20)


def case_herbe_b(c):
    """Herbe haute, plus sèche, avec des panicules légères."""
    r = c.alea
    _brins(c, 165, 0.80, 42, [("#5E7440", "#A6B469"), ("#6C7E46", "#BFC07A"), ("#54703E", "#93AA5E")], 0.0095, 66, 0.17, 0.20)
    for i in range(24):
        u = -1 + 2 * (i + r.random()) / 24
        ch = _chemin(r, (0.5 + 0.12 * u, -0.01), 90 - 30 * u + r.normal(0, 4), r.uniform(0.66, 0.97) * (1 - 0.13 * abs(u)), -34 * u + r.normal(0, 9), 30, -0.02, r.uniform(0.02, 0.10))
        dep = max(np.abs(ch[:, 0] - 0.5).max() / 0.435, ch[:, 1].max() / 0.945)
        ch[:, :2] = ch[0, :2] + (ch[:, :2] - ch[0, :2]) * min(1.0, 1 / dep)
        c.ruban(ch, np.linspace(0.0055, 0.0022, 30), ("#7A8048", "#B8A868", "#D8CC94", "#8A7440"))
        mur = (("#A8905A", "#D8C48C"), ("#9A8456", "#C6B07C"), ("#8E8C58", "#BDBC84"))[int(r.integers(0, 3))]
        d0 = int(r.integers(17, 21))
        for j in range(d0, 30):
            an, q = _cap(ch, j, j - 2), 1 - (j - d0) / (30 - d0)
            for s in (-1, 1):
                b = _chemin(r, ch[j], an + s * r.uniform(12, 40), 0.034 * (0.35 + q) * r.uniform(0.6, 1.3), -s * r.uniform(0, 30), 4, ch[j, 2], ch[j, 2] + 0.01)
                c.ruban(b, (0.0024, 0.0020, 0.0018, 0.0014), ("#9A9058", "#C4B070", "#D8CC94", "#8A7440"))
                for m in (2, 3):
                    c.limbe("bouton", b[m], an + s * r.uniform(-6, 26), 0.021 * r.uniform(0.8, 1.25), (*mur, "#EFE2B8", "#8A7440"), large=0.40, creux=0.2, pli=0.0, rugosite=0.8, k=3)


def _feuilles_basses(c, n, haut, tons, nom="saule", large=0.17, ouverture=70, z=-0.04, base=0.10, nervure="#BFD08A"):
    r = c.alea
    for i in range(n):
        u = -1 + 2 * (i + 0.5) / n + r.uniform(-0.1, 0.1)
        c.limbe(nom, (0.5 + base * u, 0.0 + r.uniform(0, 0.03), z + r.uniform(-0.03, 0.05)), 90 - ouverture * u + r.normal(0, 6), haut * r.uniform(0.75, 1.1) * (1 - 0.15 * abs(u)), (*_tire(r, (1, tons)), nervure, "#8A6A34"),
                large=large, tangage=r.normal(14, 9), roulis=r.normal(0, 16), creux=r.uniform(0.3, 0.7), pli=0.25, rugosite=0.55, k=8)


def _semis(alea, n, x0, x1, y0, y1, dome=0.30):
    """Des têtes bien réparties : à chaque fois, le candidat le plus loin des autres. Le haut du massif est bombé."""
    pts = []
    for _ in range(n):
        q = np.column_stack([alea.uniform(x0, x1, 24), alea.uniform(y0, y1, 24)])
        q[:, 1] *= 1 - dome * np.abs(2 * q[:, 0] - 1) ** 2
        d = np.full(24, 1.0) if not pts else np.min(np.hypot(q[:, None, 0] - np.array(pts)[None, :, 0], q[:, None, 1] - np.array(pts)[None, :, 1]), 1)
        pts.append(tuple(q[int(np.argmax(d))]))
    return pts


def _corolle(c, centre, r0, petales, couleurs, coeur=("#D9A83A", "#F2D26A"), rc=0.24, nom="petale", large=0.86, tangage=0.0, azimut=0.0, creux=0.45, rangs=1, disque=True):
    """Une fleur de face ou penchée. `tangage`, `azimut` : de combien et vers où elle se détourne."""
    r = c.alea
    x0, y0, z0 = centre
    t, az = math.radians(tangage), math.radians(azimut)
    for rang in range(rangs):
        k = 1 - 0.24 * rang
        dep = r.uniform(0, 360)
        for i in range(petales):
            a = dep + 360 * (i + 0.5 * rang) / petales + r.normal(0, 3)
            # On penche la fleur entière autour d'un axe perpendiculaire à l'azimut.
            d = math.cos(math.radians(a) - az)
            c.limbe(nom, (x0 + 0.10 * r0 * math.cos(math.radians(a)), y0 + 0.10 * r0 * math.sin(math.radians(a)), z0 + 0.006 * rang), a, r0 * k * r.uniform(0.93, 1.06) * (1 - (1 - math.cos(t)) * d * d), couleurs,
                    large=large, tangage=-math.degrees(t) * d * 0.8 + 8 - 18 * rang, roulis=r.normal(0, 7), creux=creux, pli=0.06, rugosite=0.62, relief=1.0, jeu=0.05, k=6)
    if disque:
        c.limbe("disque", (x0, y0, z0 + 0.012 + 0.006 * rangs), 90, 2 * rc * r0, (coeur[0], coeur[0], coeur[1], coeur[0]), creux=0.6, pli=0, rugosite=0.8, jeu=0.05, k=6)


def case_fleur_blanche(c):
    """Fleurs blanches à cinq pétales, cœur doré, feuillage lancéolé : celles des pots de la ville."""
    r = c.alea
    vert = [("#3E6440", "#74985A"), ("#4A7048", "#88AA66"), ("#365A3E", "#668C54")]
    _feuilles_basses(c, 26, 0.50, vert, "saule", 0.20, 78)
    _feuilles_basses(c, 15, 0.36, vert, "laurier", 0.36, 82, 0.0)
    fleurs = [(0.50, 0.86, 0.105, 0.09), (0.27, 0.76, 0.100, 0.07), (0.74, 0.74, 0.104, 0.08), (0.39, 0.60, 0.092, 0.11), (0.63, 0.56, 0.095, 0.12), (0.15, 0.55, 0.084, 0.05), (0.87, 0.53, 0.086, 0.05), (0.50, 0.41, 0.084, 0.13), (0.29, 0.40, 0.078, 0.10), (0.75, 0.37, 0.078, 0.10)]
    for x, y, ra, z in fleurs:
        pied = (0.5 + (x - 0.5) * 0.22, -0.01, -0.03)
        ch = lisser([pied, (0.5 + (x - 0.5) * 0.55, y * 0.52, -0.01), (x, y - 0.01, z - 0.02)], 22)
        c.ruban(ch, np.linspace(0.0095, 0.0055, 22), ("#4E6A3A", "#86A25C", "#B4C888", "#5A4A2A"))
        for j in (9, 15):
            c.limbe("saule", ch[j], 90 + math.copysign(r.uniform(35, 60), (j % 2) - 0.5) - 30 * (x - 0.5), 0.15, (*_tire(r, (1, vert)), "#BFD08A", "#8A6A34"), large=0.24, creux=0.5, pli=0.2, rugosite=0.55)
        _corolle(c, (x, y, z), ra, 5, ("#E9DDB8", "#FBF7EC", "#E6DCC6", "#C9A878"), ("#C98F2E", "#F0C858"), 0.20, large=0.96, tangage=r.uniform(10, 42), azimut=math.degrees(math.atan2(y - 0.45, x - 0.5)))
    for x, y in ((0.60, 0.90), (0.17, 0.68), (0.84, 0.66)):
        ch = lisser([(0.5 + (x - 0.5) * 0.3, 0.05, -0.02), (0.5 + (x - 0.5) * 0.7, y * 0.6, 0.0), (x, y, 0.03)], 16)
        c.ruban(ch, np.linspace(0.008, 0.0045, 16), ("#4E6A3A", "#86A25C", "#B4C888", "#5A4A2A"))
        for a in (-24, 0, 24):
            c.limbe("bouton", (x, y - 0.012, 0.04 + 0.01 * (a == 0)), 90 + a - 40 * (x - 0.5), 0.062, ("#B9C48C", "#F4EFDC", "#E6DCC6", "#C9A878"), large=0.46, creux=0.1, pli=0.0, rugosite=0.6)


def case_fleur_jaune(c):
    """Boutons d'or des bacs : corolles à deux rangs, hautes tiges ramifiées."""
    r = c.alea
    vert = [("#46683A", "#86A454"), ("#527642", "#9AB662"), ("#3C5E38", "#759650")]
    _feuilles_basses(c, 30, 0.44, vert, "saule", 0.19, 80)
    _feuilles_basses(c, 12, 0.30, vert, "ronde", 0.62, 80, 0.0)
    for x, y in _semis(r, 27, 0.08, 0.92, 0.36, 0.925, 0.30):
        z = r.uniform(0.0, 0.12)
        ch = lisser([(0.5 + (x - 0.5) * 0.25, -0.01, -0.04), (0.5 + (x - 0.5) * 0.62, y * 0.55, -0.01), (x, y, z - 0.01)], 18)
        c.ruban(ch, np.linspace(0.0078, 0.0042, 18), ("#54703A", "#8FA85A", "#BCCB88", "#5A4A2A"))
        _corolle(c, (x, y, z), 0.056 * r.uniform(0.85, 1.15), 6, ("#D98E1E", "#F7CF45", "#F9E28A", "#A86A24"), ("#B9741E", "#E9A83A"), 0.26, large=0.92, tangage=r.uniform(0, 40), azimut=r.uniform(0, 360), rangs=2, creux=-0.35)


def case_fleur_violette(c):
    """Asters des talus : vingt rayons violets autour d'un cœur jaune, en coussin."""
    r = c.alea
    vert = [("#3C5E42", "#6E8E58"), ("#466A48", "#7F9E62"), ("#33543E", "#5E7E50")]
    _feuilles_basses(c, 40, 0.40, vert, "saule", 0.17, 86, -0.05, 0.16)
    _feuilles_basses(c, 26, 0.26, vert, "saule", 0.22, 86, 0.0, 0.20)
    for x, y in _semis(r, 34, 0.085, 0.915, 0.27, 0.92, 0.32):
        z = r.uniform(0.0, 0.12)
        ch = lisser([(0.5 + (x - 0.5) * 0.4, -0.01, -0.05), (0.5 + (x - 0.5) * 0.75, y * 0.55, -0.02), (x, y, z - 0.01)], 16)
        c.ruban(ch, np.linspace(0.0070, 0.0038, 16), ("#4A6038", "#7C9254", "#AEBE84", "#4A3A2A"))
        t = [("#5B3F92", "#8E70C8"), ("#6A4AA4", "#A286D6"), ("#4F3A86", "#7C62B8")][int(r.integers(0, 3))]
        _corolle(c, (x, y, z), 0.062 * r.uniform(0.82, 1.15), 17, (*t, "#C4B0E8", "#6A4A6A"), ("#C98A24", "#F2C850"), 0.27, "rayon", 0.24, tangage=r.uniform(0, 45), azimut=r.uniform(0, 360), creux=0.25)


def case_lavande(c):
    r = c.alea
    gris = [("#5E7460", "#9DB092"), ("#6A806A", "#AFC0A2"), ("#546A5A", "#8CA084")]
    for i in range(150):
        u = r.uniform(-1, 1)
        ch = _chemin(r, (0.5 + 0.17 * u, -0.01), 90 - 62 * u + r.normal(0, 6), r.uniform(0.20, 0.44) * (1 - 0.15 * abs(u)), 30 * u, 8, r.uniform(-0.06, 0.02), r.uniform(-0.03, 0.05))
        c.ruban(ch, np.array([0.006, 0.0085, 0.009, 0.0088, 0.008, 0.0066, 0.0045, 0.0012]), (*_tire(r, (1, gris)), "#CBD6BC", "#8A7A54"), rond=0.6, rugosite=0.8)
    for i in range(27):
        u = -1 + 2 * (i + 0.5) / 27 + r.uniform(-0.05, 0.05)
        h = r.uniform(0.66, 0.95) * (1 - 0.24 * abs(u) ** 1.5)
        z = r.uniform(-0.04, 0.09)
        ch = _chemin(r, (0.5 + 0.13 * u, -0.01), 90 - 37 * u, h, 16 * u + r.normal(0, 5), 40, -0.02, z)
        c.ruban(ch, np.linspace(0.0062, 0.0040, 40), ("#7A8E70", "#A3B08C", "#C9D2B4", "#6A5A42"))
        t = [("#5A4A96", "#8C7ACA"), ("#6A58A8", "#A294DA"), ("#50428A", "#7E6EBE")][int(r.integers(0, 3))]
        debut = int(r.integers(23, 27))
        for j in range(debut, 40):
            if (j - debut) % 6 == 5 and j < 36:
                continue
            an = math.degrees(math.atan2(*(ch[j] - ch[j - 1])[[1, 0]]))
            k = 1 - 0.55 * max(0, (j - 33) / 7)
            for s in (-1, -0.45, 0.1, 0.5, 1):
                c.limbe("bouton", (ch[j, 0] + s * 0.004, ch[j, 1], z + 0.02 * (1 - abs(s))), an - s * r.uniform(34, 56), 0.036 * k * r.uniform(0.85, 1.15), (*t, "#CFC4F0", "#6A5A6A"), large=0.52, creux=0.2, pli=0.0, rugosite=0.75, k=3, jeu=0.16)


# Le tiers central de la case ne porte que la grande fronde : `verdure.py` la découpe pour ses fougères en volume.
FRONDE = (0.335, 0.0, 0.665, 0.985)


def _fronde(c, chemin, largeur, tons, paires=24, z=0.0, plis=1.0):
    r = c.alea
    n = len(chemin)
    c.ruban(chemin, np.linspace(0.012, 0.003, n), ("#6A5230", "#7E9048", "#B4BE7A", "#4A3A22"))
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(chemin[:, :2], axis=0), axis=1))])
    for k in range(paires):
        u = 0.11 + 0.885 * (1 - (1 - k / (paires - 1)) ** 1.45)
        j = min(n - 2, int(np.searchsorted(arc, u * arc[-1])))
        p, d = chemin[j], unitaire(chemin[min(n - 1, j + 1)] - chemin[max(0, j - 1)])
        an = math.degrees(math.atan2(d[1], d[0]))
        w = largeur * min(1.0, 0.62 + 1.9 * (u - 0.11)) * (1 - u) ** 0.62 * 1.18 + 0.008
        for s in (-1, 1):
            pal = _tire(r, (1, tons))
            c.limbe("penne", (p[0], p[1], p[2] + 0.004), an + s * (76 - 30 * u + r.normal(0, 2.5)), max(0.012, w * r.uniform(0.94, 1.05)), (*pal, "#C9D68E", "#9A7A3A"), large=0.30 + 0.05 * u, tangage=r.normal(10, 5) * plis, roulis=s * r.normal(10, 6),
                    creux=0.55, pli=0.12, rugosite=0.62, k=6)


def case_fougere(c):
    r = c.alea
    vert = [("#3F6A34", "#7FA64C"), ("#48743A", "#8FB459"), ("#396230", "#6E9644")]
    vieux = [("#5C7434", "#9FAE58"), ("#6A7A3A", "#B0B062")]
    from ..commun.forge import bezier
    for s, x1, y1, h, lots, z in ((-1, 0.055, 0.16, 0.56, vieux, -0.12), (1, 0.945, 0.20, 0.58, vert, -0.11), (-1, 0.060, 0.50, 0.80, vert, -0.07), (1, 0.940, 0.46, 0.78, vert, -0.06), (-1, 0.155, 0.80, 0.93, vert, -0.03), (1, 0.845, 0.78, 0.92, vert, -0.02)):
        ch = bezier((0.5 + 0.02 * s, -0.01, z), (0.5 + 0.06 * s, h * 0.55, z), (0.5 + 0.72 * abs(x1 - 0.5) * s, h * 1.12, z), (x1, y1, z - 0.02), 44)
        _fronde(c, ch, 0.128, lots, 30)
    ch = lisser([(0.5, -0.01, 0.06), (0.493, 0.34, 0.08), (0.506, 0.70, 0.09), (0.500, 0.975, 0.07)], 44)
    _fronde(c, ch, 0.158, vert, 32)


def case_lierre(c):
    """Une touffe de lierre à plaquer : feuilles étagées comme des tuiles, bord irrégulier d'où partent des tiges coureuses.
    Le contour n'est surtout pas celui de la carte : on en chevauche plusieurs sur un mur sans qu'un carré se lise."""
    r = c.alea
    bois = ("#4A3C2C", "#6A5A3C", "#8A7A5A", "#2E261E")
    vert = [("#24463A", "#3E6A50"), ("#2C5040", "#4C7A58"), ("#20403A", "#366050"), ("#355C40", "#5E8A5C")]
    jeune = [("#5A8248", "#8CB066")]
    forme = _silhouette(r, 0.5, 0.515, 0.445, 0.440, 2.35, 0.09)

    def feuille(x, y, k, z, a=None, tendre=0.10, garde=0.008):
        # Sur un mur, la pointe tombe et les feuilles se recouvrent de haut en bas. Celle qu'il faudrait repousser dans la case est laissée : repoussées, elles s'aligneraient.
        a = -90 + r.normal(0, 26) + 34 * (x - 0.5) if a is None else a
        pal = _tire(r, (1 - tendre, vert), (tendre, jeune))
        c.limbe("lierre", (x, y + 0.03 * k, z), a, 0.158 * k * r.uniform(0.78, 1.18), (*pal, "#B9CC9E", "#7A5A34"), tangage=r.normal(-12, 12), roulis=r.normal(0, 16), creux=r.uniform(0.2, 0.5), pli=0.06, rugosite=r.uniform(0.38, 0.50), garde=garde)

    # Les coureuses d'abord, dessous : elles sortent du bord en se courbant, leurs feuilles rapetissent vers la pointe.
    for az, lo in ((14, 0.24), (47, 0.33), (79, 0.21), (112, 0.23), (139, 0.34), (171, 0.23), (206, 0.27), (232, 0.31), (268, 0.17), (309, 0.32), (338, 0.24)):
        az += r.normal(0, 5)
        p = (0.5 + 0.25 * math.cos(math.radians(az)), 0.505 + 0.25 * math.sin(math.radians(az)))
        ch = _chemin(r, p, az, lo, r.choice((-1, 1)) * r.uniform(15, 55), 20, -0.14, -0.06, 9)
        ch[:, :2] = np.clip(ch[:, :2], 0.045, 0.955)
        c.ruban(ch, np.linspace(0.0095, 0.0035, 20), bois)
        n = int(round(lo / 0.052))
        for q in range(n):
            t = (q + 0.9) / n
            m = ch[min(19, int(t * 19))]
            cote = 1 if q % 2 else -1
            va = az + cote * r.uniform(35, 75) * (1 - 0.6 * (q == n - 1))
            mele = np.array([math.cos(math.radians(va)), math.sin(math.radians(va)) - 0.45])          # vers dehors, un peu vers le bas
            feuille(m[0], m[1] - 0.03 * 0.6, 0.74 - 0.34 * t, -0.05 + 0.02 * t, math.degrees(math.atan2(mele[1], mele[0])), tendre=0.18 + 0.3 * t, garde=0.05)
    tiges = []
    for x0, a in ((0.22, 80), (0.38, 97), (0.5, 86), (0.63, 96), (0.78, 98)):
        ch = _chemin(r, (x0, 0.20), a, 0.60, r.uniform(-14, 14), 30, -0.10, -0.10, 14)
        c.ruban(ch, np.linspace(0.013, 0.005, 30), bois)
        tiges.append(ch)
    grille = []
    for _ in range(156):
        q = r.uniform(0.04, 0.96, (90, 2))
        q = q[forme(q[:, 0], q[:, 1]) > 0.02][:26]
        d = np.full(len(q), 1.0) if not grille else np.min(np.hypot(q[:, None, 0] - np.array(grille)[None, :, 0], q[:, None, 1] - np.array(grille)[None, :, 1]), 1)
        grille.append(tuple(q[int(np.argmax(d))]))
    for x, y in grille:
        feuille(x, y, r.uniform(0.86, 1.06), 0.10 * y + r.uniform(-0.03, 0.05))


# ------------------------------------------------------------------------------------------------ assemblage
def peindre(nom: str, cote=COTE, sur=SUR):
    """Une case finie : (BC sRVB + alpha, N DirectX, ORM), tableaux de 0 à 1."""
    c = Case(1000 + 17 * FEUILLAGE.index(nom), cote, sur)
    globals()[f"case_{nom}"](c)
    col, al, nor, ao, rug = c.cuire()
    col = _etaler(col, al)
    nor = unitaire(_etaler(nor, al))
    ao, rug = _etaler(ao, al), _etaler(rug, al)
    s = np.clip(col, 0, 1)
    s = np.where(s <= 0.0031308, s * 12.92, 1.055 * s ** (1 / 2.4) - 0.055)
    n = np.stack([0.5 + 0.5 * nor[..., 0], 0.5 - 0.5 * nor[..., 1], 0.5 + 0.5 * nor[..., 2]], -1)
    return np.concatenate([s, al[..., None]], -1), n, np.concatenate([ao, rug, np.zeros_like(ao)], -1)


def atlas(cote=COTE, sur=SUR, cases=FEUILLAGE):
    """Les trois images de l'atlas, en octets. Les cases qu'on ne demande pas restent vides."""
    bc, n, orm = np.zeros((4 * cote, 4 * cote, 4), np.uint8), np.zeros((4 * cote, 4 * cote, 3), np.uint8), np.zeros((4 * cote, 4 * cote, 3), np.uint8)
    n[..., :2], n[..., 2], orm[..., :2] = 128, 255, 200
    oct_ = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
    from concurrent.futures import ProcessPoolExecutor
    fils = min(len(cases), int(os.environ.get("AELYRA_FILS", "2")))
    if fils > 1:
        with ProcessPoolExecutor(fils) as p:
            faits = list(p.map(peindre, cases, [cote] * len(cases), [sur] * len(cases)))
    else:
        faits = [peindre(n, cote, sur) for n in cases]
    for nom, (a, b, c) in zip(cases, faits):
        k = FEUILLAGE.index(nom)
        y, x = k // 4 * cote, k % 4 * cote
        bc[y:y + cote, x:x + cote], n[y:y + cote, x:x + cote], orm[y:y + cote, x:x + cote] = oct_(a), oct_(b), oct_(c)
    return bc, n, orm


def _enregistrer(tableau, chemin: Path):
    """Sous un nom provisoire, puis renommé : personne ne lit jamais une image à moitié écrite."""
    from PIL import Image
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(f".{chemin.stem}.{os.getpid()}.png")
    Image.fromarray(tableau).save(tmp, optimize=False, compress_level=6)
    tmp.replace(chemin)


def ecrire(cases=None):
    """Écrit les trois images. `cases` : n'en refait que quelques-unes, les autres sont relues."""
    from PIL import Image
    images = atlas(cases=cases or FEUILLAGE)
    sortie = [fichier("feuillage", i) for i in ("BC", "N", "ORM")]
    if cases and all(p.exists() for p in sortie):
        for im, p in zip(images, sortie):
            ancien = np.array(Image.open(p))
            for nom in cases:
                k = FEUILLAGE.index(nom)
                y, x = k // 4 * COTE, k % 4 * COTE
                ancien[y:y + COTE, x:x + COTE] = im[y:y + COTE, x:x + COTE]
            im[...] = ancien
    for im, p in zip(images, sortie):
        _enregistrer(im, p)
    return images


def couvertures(bc) -> dict[str, float]:
    """La part de chaque case qui passe le seuil de découpe."""
    c = bc.shape[0] // 4
    return {n: float((bc[k // 4 * c:(k // 4 + 1) * c, k % 4 * c:(k % 4 + 1) * c, 3] >= SEUIL * 255).mean()) for k, n in enumerate(FEUILLAGE)}


def planche(images, chemin, fond=(96, 104, 112)):
    """L'atlas découpé sur fond uni, à côté du relief : pour l'œil."""
    from PIL import Image
    bc, n, orm = (x.astype(np.float32) for x in images)
    a = (bc[..., 3:] >= SEUIL * 255) * 1.0
    vue = bc[..., :3] * a + np.array(fond) * (1 - a)
    Image.fromarray(np.concatenate([vue, n * a + 40 * (1 - a)], 1).astype(np.uint8)).save(chemin)


def main(argv=None):
    import argparse
    import time
    p = argparse.ArgumentParser()
    p.add_argument("cases", nargs="*", help="n'en refaire que quelques-unes")
    p.add_argument("--planche")
    o = p.parse_args(argv)
    t = time.time()
    images = ecrire(o.cases or None)
    for nom, part in couvertures(images[0]).items():
        print(f"{nom:16s} couverture {part:.0%}")
    if o.planche:
        planche(images, o.planche)
    print(f"{time.time() - t:.1f} s")


if __name__ == "__main__":
    main()
