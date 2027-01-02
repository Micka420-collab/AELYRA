"""Ce qui pousse et s'accroche : mousse pendante, algues, coquillages, feuilles d'érable tombées."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, objet
from ..formes import joint, rotation


def _pan(A, zone, P, vent=None, teinte=None):
    """Une image de la planche Vivant tendue sur une grille (colonnes de gauche à droite, lignes de haut en bas)."""
    z = A.pl["Vivant"].zones[zone]
    return A.nappe(P, [f"Vivant:{zone}"], np.linspace(0, z.l, P.shape[0]), vent=vent, teinte=teinte)


@objet("mousse_pendante", "Mousse pendante", "vivant", "Adoucir le dessous des poutres, des quais et des avant-toits.",
       ("tombe du bois comme un rideau, jamais en touffe ronde", "plus longue du côté de la mer", "bouge au rythme du souffle de la tortue"),
       ("rideau en pans décalés, gardé", "tapis de mousse en relief, déjà fait par la matière"), ("frange", "touffe"), 420, 0.0)
def mousse(A, v):
    n, larg = (5, 1.25) if v == "frange" else (3, 0.34)
    r = []
    for k in range(n):
        l, h = A.u(0.34, 0.46) if v == "frange" else A.u(0.26, 0.34), A.u(0.26, 0.62) if v == "frange" else A.u(0.34, 0.50)
        x0 = (k + 0.5) / n * larg - larg / 2 + A.u(-0.03, 0.03) if v == "frange" else A.u(-0.05, 0.05)
        x, t = np.linspace(-l / 2, l / 2, 5), np.linspace(0, 1, 5)
        P = np.zeros((5, 5, 3))
        P[..., 0], P[..., 2] = x0 + x[:, None], -h * t[None]
        P[..., 1] = -0.012 * k * (-1) ** k + 0.030 * np.sin(9 * x + k)[:, None] * t[None] + 0.02 * np.sin(5 * t + k)[None] * t[None]
        m = _pan(A, A.choix("mousse_pend1", "mousse_pend2"), P, vent=np.ones((5, 1)) * t[None] ** 1.4)
        r.append(m if v == "frange" else m.rz(60 * k + A.u(-12, 12)))
    return Produit(joint(r), [], pendu=True)


@objet("algues", "Algues de marée", "vivant", "Marquent la hauteur de la dernière marée sur les pieux et les murs.",
       ("lanières larges, à flotteurs dorés", "toutes accrochées à la même ligne : celle de la marée", "encore luisantes en bas, sèches en haut"),
       ("couronne de lanières, gardée", "filaments verts, trop proches de la mousse"), ("pieu", "bord"), 640, 0.0)
def algues(A, v):
    r, t = [], np.linspace(0, 1, 6)
    ouvre = np.minimum(1 / (1 - 0.72 * (1 - t) ** 3), 2.5)      # les lanières peintes se rejoignent en haut : la grille les écarte
    for k in range(8 if v == "pieu" else 13):
        l, h = (0.17 * A.u(0.8, 1.1), A.u(0.30, 0.62)) if v == "pieu" else (A.u(0.17, 0.24), A.u(0.24, 0.60) + 0.10 * (k % 2))
        w = np.linspace(-l / 2, l / 2, 4)
        P = np.zeros((4, 6, 3))
        if v == "pieu":                   # autour d'un pieu de 17 cm de rayon
            a = 2 * math.pi * k / 8 + A.u(-0.2, 0.2)
            R = 0.178 + 0.012 * (k % 2) + 0.030 * np.sin(2.4 * t + k)[None] * t[None]
            b = a + w[:, None] / 0.18 * (1 + 0.15 * t[None])
            P[..., 0], P[..., 1] = R * np.cos(b), R * np.sin(b)
            z = A.u(-0.05, 0.03)
        else:                             # deux rangs décalés : on ne lit plus les pans, seulement la ligne de la marée
            P[..., 0] = (k + 0.5) / 13 * 1.05 - 0.525 + A.u(-0.03, 0.03) + w[:, None] * ouvre[None]
            P[..., 1] = -0.006 - 0.0018 * (5 * k % 13) - 0.035 * np.sin(2.2 * t + k)[None] * t[None]      # treize profondeurs : aucun pan dans le plan d'un autre
            z = 0.035 * math.sin(2.1 * k) + 0.06 * (k % 2 == 0) - 0.03
        P[..., 2] = z - h * t[None]
        r.append(_pan(A, A.choix("algue1", "algue2"), P, vent=0.20 * np.ones((4, 1)) * t[None]))
    return Produit(joint(r), [], pendu=True)


@objet("coquillages", "Coquillages accrochés", "vivant", "Balanes et moules sous la ligne de marée.",
       ("en plaques, comme une seconde écaille", "moules d'un bleu presque indigo", "toujours sous les algues, jamais au-dessus"),
       ("plaques en relief, gardées", "coquilles isolées, trop chères pour ce qu'on en voit"), ("pieu", "mur"), 260, 0.0)
def coquillages(A, v):
    r = []
    for k in range(4 if v == "pieu" else 3):
        l, h = 0.30 * A.u(0.8, 1.15), 0.22 * A.u(0.8, 1.2)
        x, y = np.linspace(-1, 1, 7), np.linspace(-1, 1, 5)
        X, Y = np.meshgrid(x, y, indexing="ij")
        b = 0.015 * np.clip(1 - np.maximum(np.abs(X), np.abs(Y)) ** 2, 0, 1)
        P = np.zeros((7, 5, 3))
        if v == "pieu":
            a = 2 * math.pi * k / 4 + A.u(-0.4, 0.4) + X * l / 2 / 0.17
            P[..., 0], P[..., 1] = (0.1705 + b) * np.cos(a), (0.1705 + b) * np.sin(a)
            z = A.u(-0.55, -0.10)
        else:
            P[..., 0], P[..., 1] = (k - 1) * 0.27 + X * l / 2, -0.002 - b
            z = A.u(-0.10, 0.10)
        P[..., 2] = z - Y * h / 2
        r.append(_pan(A, "coquillages", P))
    return Produit(joint(r), [], pendu=True)


@objet("feuilles_erable", "Feuilles d'érable tombées", "vivant", "Relient les érables rouges au sol, aux marches et à l'eau.",
       ("sept doigts fins, dentés", "rassemblées par le vent contre un pied de mur", "une feuille brune sur trois : la saison avance"),
       ("feuilles une par une, gardées", "tapis peint, gardé pour le lointain en décalcomanie"), ("tas", "semis"), 900, 0.0)
def feuilles(A, v):
    r, n = [], 70 if v == "tas" else 34
    for k in range(n):
        s = A.u(0.055, 0.105)
        x = np.linspace(-0.5, 0.5, 3)
        X, Y = np.meshgrid(x, x, indexing="ij")
        c = A.u(-0.35, 0.65)
        P = np.stack([X * s, -Y * s, s * c * (X ** 2 + 0.4 * Y ** 2)], -1)
        P[..., 2] -= P[..., 2].min()
        R = rotation((0, 0, 1), A.u(0, 360)) @ rotation((1, 0, 0), A.u(-14, 14) if v == "semis" else A.u(-32, 32))
        P = P @ R.T
        P[..., 2] -= P[..., 2].min()
        if v == "tas":
            d, a = abs(A.r.normal(0, 0.17)), A.u(0, 2 * math.pi)
            o = np.array([1.7 * d * math.cos(a), d * math.sin(a), 0.002 + 0.055 * math.exp(-(d / 0.14) ** 2) * A.u()])
        else:
            o = np.array([A.u(-0.9, 0.9), A.u(-0.6, 0.6), 0.002])
        r.append(_pan(A, A.choix("feuille1", "feuille1", "feuille2", "feuille3"), P + o, vent=0.10 * np.clip(P[..., 2] / 0.03, 0, 1)))      # ce qui touche le sol ne glisse pas, le bord relevé tremble
    return Produit(joint(r), [])
