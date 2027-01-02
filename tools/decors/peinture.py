"""Outils communs aux peintres de matière : creux, usure des arêtes, fentes, et passage du relief aux textures."""
from __future__ import annotations

import math

import cv2
import numpy as np
from numba import njit

from .bruits import lisse, mele


def coul(*c):
    return np.array(c, np.float32)


def flou(a, sigma, ferme_v=False):
    """Flou gaussien qui se referme dans la longueur (et dans la largeur si la zone est un tour complet)."""
    if sigma < 0.2:
        return a
    k = int(math.ceil(sigma * 3)) + 1
    kh = min(k, a.shape[1])
    b = np.concatenate([a[:, -kh:], a, a[:, :kh]], 1)
    kv = min(k, a.shape[0]) if ferme_v else 0
    if kv:
        b = np.concatenate([b[-kv:], b, b[:kv]], 0)
    b = cv2.GaussianBlur(b, (0, 0), sigma, borderType=cv2.BORDER_REPLICATE)
    return b[kv:b.shape[0] - kv, kh:b.shape[1] - kh] if kv else b[:, kh:-kh]


def creux(relief, densite, rayons=(0.0012, 0.004, 0.012), ferme_v=False):
    """Occlusion tirée du relief : chaque rayon compare un point à la moyenne de son voisinage. 1 = dégagé."""
    o = np.zeros_like(relief)
    for r in rayons:
        d = flou(relief, r * densite, ferme_v) - relief
        o += np.clip(d / (0.55 * r), 0, 1.4)
    return np.clip(1.0 - 0.62 * o, 0.0, 1.0)


def saillie(relief, densite, rayon=0.003, ferme_v=False):
    """1 sur les crêtes, 0 au fond : là où les mains, les semelles et les cordes polissent."""
    d = relief - flou(relief, rayon * densite, ferme_v)
    return np.clip(d / (0.25 * rayon), 0, 1)


def normale(relief, densite, ferme_v=False):
    """Normales tangentes (x vers u, y vers le haut de l'image) d'un relief en mètres."""
    gx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) * (0.5 * densite)
    if ferme_v:
        gy = (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) * (0.5 * densite)
    else:
        p = np.pad(relief, ((1, 1), (0, 0)), "edge")
        gy = (p[2:] - p[:-2]) * (0.5 * densite)
    n = np.stack([-gx, gy, np.ones_like(gx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


@njit(cache=True)
def _fentes(relief, masque, x0, y0, longueur, demi, prof, derive, phase, l, h0, d, ondul):
    ny, nx = relief.shape
    for k in range(len(x0)):
        n, i0 = max(3, int(longueur[k] * d)), int(x0[k] * d)
        for a in range(n):
            s = (a + 0.5) / n
            i = (i0 + a) % nx
            x = i * l / nx
            y = (y0[k] + derive[k] * (s - 0.5) + ondul[k] * (math.sin(6.283185 * (3 * x / l + phase[k])) + 0.45 * math.sin(6.283185 * (17 * x / l + 3.1 * phase[k]))
                 + 0.22 * math.sin(6.283185 * (53 * x / l + 7.7 * phase[k]))))
            w = demi[k] * math.sqrt(max(math.sin(math.pi * s), 0.0)) * (0.66 + 0.22 * math.sin(23.0 * s + 9.0 * phase[k]) + 0.12 * math.sin(71.0 * s + 5.0 * phase[k]))
            if w * d < 0.35:
                w = 0.35 / d
            j0, j1 = int((y - w * 1.8 - h0) * d), int((y + w * 1.8 - h0) * d) + 1
            for j in range(max(j0, 0), min(j1, ny - 1) + 1):
                e = abs((j + 0.5) / d + h0 - y) / w
                if e < 1.8:
                    p = (1.0 - e * e) if e < 1 else 0.0
                    c = prof[k] * min(1.0, 3.2 * math.sin(math.pi * s)) * p
                    relief[j, i] -= c
                    m = max(0.0, 1.0 - max(0.0, e - 0.75) / 1.05)
                    if m > masque[j, i]:
                        masque[j, i] = m


def fentes(relief, t, n, graine, longueur=(0.08, 0.7), demi=(0.0003, 0.0013), prof=(0.001, 0.006), derive=0.006, haut=None, onde=(0.0004, 0.0022)):
    """Fentes de séchage : longues, fines, qui suivent le fil. Modifie le relief et rend leur masque."""
    r = np.random.default_rng(graine)
    masque = np.zeros_like(relief)
    if n == 0:
        return masque
    f = r.random(n) ** 2.2
    lo = longueur[0] + (longueur[1] - longueur[0]) * f
    haut = t.largeur if haut is None else haut
    _fentes(relief, masque, r.random(n) * t.l, r.random(n) * haut, lo, demi[0] + (demi[1] - demi[0]) * f * r.uniform(0.5, 1, n),
            prof[0] + (prof[1] - prof[0]) * f, r.uniform(-derive, derive, n), r.random(n), t.l, float(t.y[0, 0]) - 0.5 / t.densite, t.densite, r.uniform(*onde, n))
    return masque


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)


def octets(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
