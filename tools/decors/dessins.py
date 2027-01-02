"""Dessins à la main : craie d'étal, encre d'avis, pictogrammes d'enseigne. Aucun texte lisible, donc rien à traduire."""
from __future__ import annotations

import math

import cv2
import numpy as np


class Trait:
    """Une feuille où l'on trace en mètres (x vers la droite, y vers le bas). Rend un masque 0..1."""

    def __init__(self, t, graine=0):
        self.t, self.r = t, np.random.default_rng(graine)
        self.im = np.zeros(t.y.shape, np.uint8)

    def ligne(self, pts, gras=0.0022, tremble=0.0006):
        p = np.asarray(pts, float)
        n = max(2, int(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / 0.004))
        s = np.linspace(0, len(p) - 1, n)
        q = np.stack([np.interp(s, np.arange(len(p)), p[:, k]) for k in (0, 1)], 1)
        b = np.cumsum(self.r.normal(0, tremble * 0.35, q.shape), 0)
        q = q + b - np.linspace(0, 1, n)[:, None] * b[-1]
        o = np.array([self.t.x[0, 0], self.t.y[0, 0]])
        pas = max(1, round(gras * self.t.densite))
        cv2.polylines(self.im, [((q - o) * self.t.densite * 16).round().astype(np.int32).reshape(-1, 1, 2)], False, 255, pas, cv2.LINE_AA, 4)

    def courbe(self, f, a=0.0, b=1.0, n=40, **k):
        self.ligne([f(x) for x in np.linspace(a, b, n)], **k)

    def rond(self, x, y, r, a0=0.0, a1=2 * math.pi, **k):
        self.courbe(lambda a: (x + r * math.cos(a), y + r * math.sin(a)), a0, a1, **k)

    def poisson(self, x, y, l, **k):
        s = 1 if l > 0 else -1
        l = abs(l)
        for d in (1, -1):
            self.courbe(lambda u: (x + s * l * (u - 0.5), y + d * 0.20 * l * math.sin(math.pi * u ** 0.8) * (1 if u < 0.92 else 0.7)), 0, 0.90, **k)
        q = x + s * l * 0.40
        self.ligne([(q, y - 0.03 * l), (q + s * 0.17 * l, y - 0.15 * l), (q + s * 0.12 * l, y), (q + s * 0.17 * l, y + 0.15 * l), (q, y + 0.03 * l)], **k)
        self.rond(x - s * 0.33 * l, y - 0.05 * l, 0.022 * l, **k)
        self.courbe(lambda u: (x - s * l * (0.22 - 0.05 * math.sin(math.pi * u)), y + l * (0.24 * u - 0.12)), **k)

    def crabe(self, x, y, l, **k):
        self.courbe(lambda a: (x + 0.32 * l * math.cos(a), y + 0.20 * l * math.sin(a)), 0, 2 * math.pi, **k)
        for s in (-1, 1):
            self.ligne([(x + s * 0.26 * l, y - 0.12 * l), (x + s * 0.42 * l, y - 0.26 * l), (x + s * 0.36 * l, y - 0.40 * l)], **k)
            self.rond(x + s * 0.34 * l, y - 0.44 * l, 0.075 * l, 0.6, 5.6, **k)
            for i in range(3):
                self.ligne([(x + s * 0.30 * l, y + (0.02 + 0.06 * i) * l), (x + s * 0.48 * l, y + (0.02 + 0.10 * i) * l), (x + s * 0.52 * l, y + (0.16 + 0.10 * i) * l)], **k)
            self.ligne([(x + s * 0.08 * l, y - 0.19 * l), (x + s * 0.09 * l, y - 0.27 * l)], **k)

    def vagues(self, x, y, l, n=3, **k):
        for i in range(n):
            self.courbe(lambda u: (x + l * (u - 0.5) + 0.06 * l * (i % 2), y + 0.10 * l * i + 0.030 * l * math.sin(u * 4 * math.pi + i)), **k)

    def batons(self, x, y, h, n, **k):
        """Compte à bâtons, par paquets de cinq. Au port, on compte jusqu'à treize."""
        for i in range(n):
            g, j = divmod(i, 5)
            x0 = x + g * 0.95 * h + j * 0.16 * h
            if j < 4:
                self.ligne([(x0, y), (x0 + self.r.normal(0, 0.03) * h, y + h)], **k)
            else:
                self.ligne([(x + g * 0.95 * h - 0.10 * h, y + 0.80 * h), (x + g * 0.95 * h + 0.60 * h, y + 0.18 * h)], **k)

    def griffonne(self, x, y, l, h, **k):
        """Une ligne d'écriture que personne ne peut lire."""
        n = int(l / h * 2.6)
        p, u = [], 0.0
        for i in range(n):
            u += self.r.uniform(0.6, 1.4)
            haut = self.r.choice([0.45, 0.5, 0.55, 1.0], p=[0.35, 0.3, 0.2, 0.15])
            p += [(u, 0.0), (u + 0.25, -haut), (u + 0.5, -0.12 * haut)]
            if self.r.random() < 0.18:
                if len(p) > 4:
                    q = np.array(p)
                    self.ligne(np.column_stack([x + q[:, 0] / (1.02 * n) * l, y + q[:, 1] * h]), **k)
                p = []
                u += 0.8
        if len(p) > 3:
            q = np.array(p)
            self.ligne(np.column_stack([x + np.minimum(q[:, 0] / (1.02 * n), 1.0) * l, y + q[:, 1] * h]), **k)

    @property
    def masque(self):
        return self.im.astype(np.float32) / 255


def ardoise_poisson(t):
    d = Trait(t, 3)
    l, h = t.longueur, t.largeur
    d.poisson(0.30 * l, 0.24 * h, 0.40 * l, gras=0.0030)
    d.batons(0.62 * l, 0.14 * h, 0.17 * h, 4, gras=0.0030)
    d.crabe(0.27 * l, 0.62 * h, 0.27 * l, gras=0.0030)
    d.batons(0.62 * l, 0.48 * h, 0.17 * h, 8, gras=0.0030)
    d.ligne([(0.08 * l, 0.82 * h), (0.90 * l, 0.80 * h)], gras=0.0024)
    d.vagues(0.30 * l, 0.89 * h, 0.34 * l, 1, gras=0.0024)
    return d.masque


def ardoise_compte(t):
    d = Trait(t, 5)
    l, h = t.longueur, t.largeur
    for i, n in enumerate((13, 13, 7)):
        d.batons(0.10 * l, (0.12 + 0.25 * i) * h, 0.17 * h, n, gras=0.0028)
    d.rond(0.80 * l, 0.72 * h, 0.09 * l, 0.4, 5.7, gras=0.0028)
    d.vagues(0.80 * l, 0.72 * h, 0.13 * l, 2, gras=0.0022)
    return d.masque


def avis(t, graine):
    d = Trait(t, graine)
    l, h = t.longueur, t.largeur
    if graine % 2:
        d.poisson(0.5 * l, 0.27 * h, 0.52 * l, gras=0.0016)
        lignes = np.linspace(0.52, 0.86, 5)
    else:
        d.rond(0.5 * l, 0.25 * h, 0.17 * l, 0.6, 5.9, gras=0.0018)
        d.vagues(0.5 * l, 0.27 * h, 0.30 * l, 2, gras=0.0016)
        lignes = np.linspace(0.50, 0.80, 4)
    for y in lignes:
        d.griffonne(0.13 * l, y * h, d.r.uniform(0.55, 0.74) * l, 0.030 * h, gras=0.0010, tremble=0.0002)
    return d.masque


def avis_grave(t):
    """Avis à cachet : quelques lignes, et une liste de noms à puces."""
    d = Trait(t, 11)
    l, h = t.longueur, t.largeur
    d.griffonne(0.16 * l, 0.17 * h, 0.55 * l, 0.045 * h, gras=0.0014, tremble=0.0002)
    for i, y in enumerate(np.linspace(0.30, 0.66, 6)):
        d.rond(0.15 * l, (y - 0.012) * h, 0.012 * l, gras=0.0010)
        d.griffonne(0.21 * l, y * h, d.r.uniform(0.34, 0.60) * l, 0.032 * h, gras=0.0010, tremble=0.0002)
    return d.masque


def affiche_fete(t):
    """L'affiche peinte de la Fête des marées : la tortue porte la ville sur l'eau, sous une guirlande de lanternes."""
    l, h = t.longueur, t.largeur
    x, y = t.x / l, t.y / h
    X = (x - 0.46) * l / h                                                 # en hauteurs de feuille, centré sur la carapace
    dos = 0.66 - 0.23 * np.sqrt(np.clip(1 - (X / 0.36) ** 2, 0, 1))
    carapace = ((np.abs(X) < 0.36) & (y > dos) & (y < 0.67)).astype(np.float32)
    f = np.abs(((X * 9 + 0.5 * np.floor((y - dos) * 22)) % 1) - 0.5)
    ecailles = carapace * ((np.abs(((y - dos) * 22) % 1 - 0.12) < 0.12) | (f < 0.05))
    cou = np.hypot((X - 0.42 - 0.10 * (0.62 - y)) / 0.075, (y - 0.585) / 0.105) < 1
    tete = np.hypot((X - 0.485) / 0.070, (y - 0.500) / 0.046) < 1
    bete = ((cou & (X > 0.33)) | tete).astype(np.float32)
    oeil = (np.hypot((X - 0.505) / 0.010, (y - 0.492) / 0.010) < 1).astype(np.float32)
    ville = np.zeros_like(x)
    for x0, etages, w in ((-0.20, 2, 0.075), (-0.075, 4, 0.095), (0.075, 3, 0.085), (0.205, 2, 0.070)):
        base = 0.66 - 0.23 * math.sqrt(1 - (x0 / 0.36) ** 2) + 0.012
        for k in range(etages):
            z, q = base - 0.056 * k, w * (1 - 0.15 * k)
            ville = np.maximum(ville, ((np.abs(X - x0) < 0.32 * q) & (y < z) & (y > z - 0.050)).astype(np.float32))
            toit = z - 0.050 + 0.9 * (np.abs(X - x0) / q) ** 2 * 0.022
            ville = np.maximum(ville, ((np.abs(X - x0) < 0.62 * q) & (y < toit + 0.012) & (y > toit - 0.004)).astype(np.float32))
    v = np.zeros_like(x)
    for i in range(5):
        yy = 0.665 + 0.056 * i + 0.016 * np.sin(x * (25 - 2 * i) + 1.7 * i)
        v = np.maximum(v, ((y > yy) & (y < yy + 0.024)).astype(np.float32))
    ciel = ((y > 0.055) & (y < 0.665)).astype(np.float32) * (1 - carapace) * (1 - bete)
    lant, fil = np.zeros_like(x), Trait(t, 22)
    pend = lambda s: 0.085 + 0.085 * (1 - (2 * ((s * 2) % 1) - 1) ** 2)
    fil.courbe(lambda s: (s * l, pend(min(s, 0.9999)) * h), 0.05, 0.95, 60, gras=0.0014)
    for s in np.linspace(0.10, 0.90, 9):
        lant = np.maximum(lant, (np.hypot((x - s) * l / h / 0.026, (y - pend(s) - 0.038) / 0.036) < 1).astype(np.float32))
    b = np.minimum(np.minimum(t.x, l - t.x), np.minimum(t.y, h - t.y))
    cadre, dedans = ((b > 0.009) & (b < 0.0125)).astype(np.float32), (b > 0.0155).astype(np.float32)
    return [(ciel * dedans, (0.600, 0.330, 0.110)), (carapace * dedans, (0.330, 0.045, 0.022)), (ecailles * dedans, (0.600, 0.250, 0.060)), (bete * dedans, (0.070, 0.120, 0.090)),
            (oeil, (0.800, 0.560, 0.180)), (ville * dedans, (0.050, 0.034, 0.040)), (v * dedans, (0.030, 0.050, 0.125)), (fil.masque * dedans, (0.045, 0.030, 0.024)),
            (lant * dedans, (0.900, 0.560, 0.130)), (cadre, (0.030, 0.050, 0.125))]


def faience(t, dessin):
    """Quatre décors de carreau : l'anneau rompu, le poisson, la feuille, les écailles."""
    d = Trait(t, 40 + dessin)
    l = t.longueur
    c = l / 2
    if dessin == 0:
        d.rond(c, c, 0.27 * l, -2.7, 0.35, gras=0.0062)
        for i, (a, b) in enumerate(((0.16, 0.76), (0.28, 0.88), (0.22, 0.66))):
            d.courbe(lambda u: ((a + (b - a) * u) * l, (0.56 + 0.105 * i) * l + 0.016 * l * math.sin(u * 9 + i)), gras=0.0044)
    elif dessin == 1:
        d.poisson(c, 0.50 * l, 0.66 * l, gras=0.0046)
        for i in range(3):
            d.courbe(lambda a: ((0.40 + 0.10 * i) * l + 0.030 * l * math.cos(a), 0.50 * l + 0.075 * l * math.sin(a)), -1.2, 1.2, gras=0.0030)
        d.vagues(c, 0.80 * l, 0.62 * l, 1, gras=0.0040)
        d.vagues(c, 0.20 * l, 0.50 * l, 1, gras=0.0036)
    elif dessin == 2:
        for k in range(8):
            a = k * math.pi / 4
            d.courbe(lambda u: (c + (0.06 + 0.33 * u) * l * math.cos(a) - 0.060 * l * math.sin(math.pi * u) * math.sin(a), c + (0.06 + 0.33 * u) * l * math.sin(a) + 0.060 * l * math.sin(math.pi * u) * math.cos(a)), gras=0.0046)
            d.courbe(lambda u: (c + (0.06 + 0.33 * u) * l * math.cos(a) + 0.060 * l * math.sin(math.pi * u) * math.sin(a), c + (0.06 + 0.33 * u) * l * math.sin(a) - 0.060 * l * math.sin(math.pi * u) * math.cos(a)), gras=0.0046)
        d.rond(c, c, 0.045 * l, gras=0.0050)
    else:
        for j in range(5):
            for i in range(-1, 5):
                x, y = (i + 0.5 * (j % 2) + 0.25) * 0.25 * l, (0.04 + 0.24 * j) * l
                for q in (0.125, 0.075):
                    d.rond(x, y, q * l, 0.0, math.pi, gras=0.0036)
    for a, b in (((0.03, 0.03), (0.97, 0.03)), ((0.97, 0.03), (0.97, 0.97)), ((0.97, 0.97), (0.03, 0.97)), ((0.03, 0.97), (0.03, 0.03))):
        d.ligne([(a[0] * l, a[1] * l), (b[0] * l, b[1] * l)], gras=0.0026)
    return d.masque


def etiquette(t):
    d = Trait(t, 60)
    l, h = t.longueur, t.largeur
    d.rond(0.12 * l, 0.5 * h, 0.09 * h, gras=0.0016)
    d.batons(0.28 * l, 0.24 * h, 0.44 * h, 7, gras=0.0016)
    d.vagues(0.76 * l, 0.44 * h, 0.26 * l, 2, gras=0.0014)
    return d.masque
