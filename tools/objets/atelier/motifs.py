"""Marques en relief : une par usage et une par affinité. Elles se lisent sans la couleur.

Un motif est une hauteur entre 0 et 1 dans un carré de -1 à 1. On le dessine en traits et en aplats, puis une distance
au bord donne un bombé régulier, comme un sceau pressé dans une matière molle.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

N = 768


class Dessin:
    def __init__(s):
        s.i = Image.new("L", (N * 2, N * 2), 0)
        s.d = ImageDraw.Draw(s.i)

    def _p(s, pts):
        return [((x + 1) * N, (1 - y) * N) for x, y in pts]

    def trait(s, pts, e=0.12, fin=None, plein=255):
        """Trait d'épaisseur `e`, qui peut s'affiner vers `fin`."""
        p = np.asarray(pts, float)
        l = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        x = np.linspace(0, l[-1], max(2, int(l[-1] * 260)))
        q = np.stack([np.interp(x, l, p[:, 0]), np.interp(x, l, p[:, 1])], 1)
        for k, (a, b) in enumerate(q):
            t = k / max(1, len(q) - 1)
            r = (e if fin is None else e + (fin - e) * t) / 2
            c = s._p([(a, b)])[0]
            s.d.ellipse((c[0] - r * N, c[1] - r * N, c[0] + r * N, c[1] + r * N), fill=plein)

    def arc(s, cx, cy, r, a0, a1, e=0.12, fin=None, plein=255):
        t = np.radians(np.linspace(a0, a1, 200))
        s.trait(np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], 1), e, fin, plein)

    def aplat(s, pts, plein=255):
        s.d.polygon(s._p(pts), fill=plein)

    def rond(s, cx, cy, r, plein=255):
        c = s._p([(cx, cy)])[0]
        s.d.ellipse((c[0] - r * N, c[1] - r * N, c[0] + r * N, c[1] + r * N), fill=plein)

    def fini(s, bombe=0.07):
        from scipy.ndimage import distance_transform_edt, gaussian_filter
        m = np.asarray(s.i.resize((N, N), Image.LANCZOS), float) / 255 > 0.5
        d = distance_transform_edt(m) / (N / 2)
        h = np.sqrt(np.clip(1 - (1 - np.clip(d / bombe, 0, 1)) ** 2, 0, 1))
        return gaussian_filter(h, 2.0)


def _goutte(cx=0.0, cy=0.0, k=1.0):
    t = np.linspace(0, 2 * math.pi, 160)
    x = np.sin(t) * np.sin(t / 2) ** 1.6 * 0.62
    y = np.cos(t) * 0.80
    return np.stack([cx + x * k, cy + y * k], 1)


def _dessine(nom):
    d = Dessin()
    if nom == "soin":  # une goutte de sève, une nervure qui s'arrête avant le bord
        d.aplat(_goutte(0, -0.02))
        d.trait([(0, -0.62), (0, 0.18)], 0.09, 0.03, 0)
        for y, l in ((-0.44, 0.24), (-0.22, 0.22), (0.0, 0.14)):
            d.trait([(0, y), (l, y + 0.17)], 0.06, 0.03, 0)
        d.trait([(0, -0.34), (-0.23, -0.17)], 0.06, 0.03, 0)
    elif nom == "purge":  # un nœud qu'on dénoue : la boucle est ouverte
        d.arc(-0.02, 0.18, 0.40, -50, 215, 0.17)
        d.trait([(0.24, -0.12), (-0.10, -0.46), (-0.44, -0.72)], 0.17, 0.10)
        d.trait([(-0.34, -0.06), (-0.12, -0.22)], 0.17)
        d.trait([(0.10, -0.42), (0.46, -0.72)], 0.17, 0.10)
    elif nom == "garde":  # quatre montants, un angle laissé ouvert
        d.trait([(0.14, 0.62), (-0.62, 0.62), (-0.62, -0.62), (0.62, -0.62), (0.62, 0.20)], 0.17)
        d.rond(0, 0, 0.22)
    elif nom == "elan":  # trois vagues qui se décalent
        for k, (dx, y) in enumerate(((-0.10, 0.42), (0.02, 0.0), (0.14, -0.42))):
            x = np.linspace(-0.62, 0.62, 60)
            d.trait(np.stack([x + dx, y + 0.15 * np.sin(x * 4.4 + k * 0.7)], 1), 0.18, 0.07)
    elif nom == "route":  # une aiguille et son nord, décentrés
        d.arc(0, 0, 0.66, 70, 350, 0.11)
        d.aplat([(0.42, 0.60), (0.12, -0.10), (-0.12, 0.10)])
        d.aplat([(-0.36, -0.50), (0.06, -0.12), (-0.14, 0.02)])
    elif nom == "embleme":  # l'anneau rompu, à demi noyé sous trois lignes de marée
        d.arc(0, 0.12, 0.54, -18, 128, 0.17)
        d.arc(0, 0.12, 0.54, 150, 200, 0.17)
        for k, (x0, x1, y) in enumerate(((-0.78, 0.42, -0.20), (-0.50, 0.72, -0.44), (-0.66, 0.30, -0.68))):
            d.trait([(x0, y), (x1, y)], 0.12, 0.09)
    elif nom == "sap":  # une feuille à nervure interrompue
        t = np.linspace(0, math.pi, 80)
        b = np.stack([0.44 * np.sin(t) ** 1.25, -0.78 * np.cos(t)], 1)
        d.aplat(np.concatenate([b, (b * [-0.82, 1])[::-1]]))
        d.trait([(0, -0.80), (0, 0.34)], 0.09, 0.04, 0)
        for y in (-0.36, -0.10, 0.16):
            d.trait([(0, y), (0.26, y + 0.20)], 0.06, 0.03, 0)
            if y < 0.1:
                d.trait([(0, y - 0.05), (-0.22, y + 0.13)], 0.06, 0.03, 0)
    elif nom == "stone":  # trois strates, la deuxième est brisée
        d.trait([(-0.66, 0.44), (0.46, 0.52)], 0.24)
        d.trait([(-0.56, 0.02), (-0.14, 0.05)], 0.24)
        d.trait([(0.16, -0.08), (0.66, -0.04)], 0.24)
        d.trait([(-0.46, -0.50), (0.60, -0.46)], 0.24)
    elif nom == "frost":  # une aiguille de givre et ses barbes, d'un seul côté en bas
        d.trait([(0, -0.80), (0, 0.80)], 0.13, 0.05)
        for y, l, c in ((0.34, 0.30, 1), (0.34, 0.30, -1), (0.0, 0.42, 1), (0.0, 0.42, -1), (-0.36, 0.34, 1)):
            d.trait([(0, y - 0.10), (c * l, y + 0.20)], 0.11, 0.04)
    elif nom == "fire":  # une braise qui respire
        t = np.linspace(0, 1, 40)
        g = np.stack([-0.46 * np.sin(np.pi * t ** 0.8) - 0.05 * t, -0.74 + 1.10 * t], 1)
        r = np.stack([0.48 * np.sin(np.pi * t ** 0.62) + 0.22 * t ** 2, -0.74 + 1.52 * t], 1)
        d.aplat(np.concatenate([g, [(0.02, 0.08)], r[::-1]]))
        d.aplat(_goutte(0.04, -0.42, 0.36), 0)
    elif nom == "storm":  # un éclair en deux morceaux
        d.aplat([(0.30, 0.84), (-0.44, 0.02), (-0.04, 0.06), (0.10, 0.10)])
        d.aplat([(-0.04, -0.02), (0.46, 0.06), (-0.30, -0.84), (0.02, -0.18)])
    elif nom == "echo":  # deux anneaux, l'un est le souvenir de l'autre
        d.arc(-0.16, 0.10, 0.46, 0, 360, 0.15)
        d.arc(0.22, -0.14, 0.46, -112, 72, 0.10, 0.05)
    else:
        raise KeyError(nom)
    return d.fini()


@lru_cache(maxsize=64)
def motif(nom):
    return _dessine(nom)


NOMS = ("soin", "purge", "garde", "elan", "route", "embleme", "sap", "stone", "frost", "fire", "storm", "echo")


def lit(nom, x, y):
    """Hauteur du motif aux points (x, y) du carré -1..1, avec interpolation."""
    from scipy.ndimage import map_coordinates
    m = motif(nom) if isinstance(nom, str) else nom
    h, w = m.shape
    return map_coordinates(m, [(1 - np.asarray(y)) / 2 * (h - 1), (np.asarray(x) + 1) / 2 * (w - 1)], order=1, mode="constant")
