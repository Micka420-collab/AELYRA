"""Le jardin du quai : touffes à poser en instances, et la jardinière de pierre qui les porte.

Le pivot d'une touffe est au niveau de la terre, au milieu. Chaque variante a son âge : des boutons, des fleurs ouvertes,
des fleurs passées et des feuilles de l'an dernier. Le fichier de places (`scenes.jardinieres`) dit où chacune se pose.
"""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, objet
from ..formes import joint
from .. import plantes as P

IRIS = {"a": (3, 2, 0.54), "b": (2, 1, 0.48), "c": (3, 1, 0.58), "d": (2, 0, 0.44)}              # éventails, hampes, longueur des feuilles
LIS = {"a": (4, 3, 0.42), "b": (3, 2, 0.38), "c": (4, 2, 0.45), "d": (3, 1, 0.36)}


@objet("touffe_iris", "Iris des marées", "vivant", "Donner la couleur et la hauteur aux plates-bandes du quai.",
       ("éventails de glaives emboîtés, jamais une rosette", "bouton, fleur ouverte et fleur passée sur la même hampe", "une feuille sur dix est cassée par le vent du large"),
       ("fleurs et feuilles en vraie forme, gardées", "cartes à transparence découpée, plates de près et chères avec Nanite"), tuple(IRIS), 16000, 0.0)
def touffe_iris(A, v):
    n, h, L = IRIS[v]
    brins, r, t0 = [], [], A.u(0, 180)
    centres = []
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.030, 0.062) if n > 1 else 0.0
        o = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        centres.append((o, math.degrees(a) + 90 + A.u(-30, 30)))
        brins += P.eventail(A, o, centres[-1][1], int(A.r.integers(6, 9)), L * A.u(0.88, 1.06), 0.031)
    r += P.bouquet(A, brins, P.GLAIVE, 0.0, P.VERTES, 4, onde=0.0)
    r += P.bouquet(A, P.vieilles(A, (0, 0, 0), 2 + n // 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    for k in range(h):
        o, plan = centres[k % n]
        H = L * A.u(1.06, 1.24)
        tete = ("iris_ouverte", A.u(0.80, 1.0), A.u(0.92, 1.06)) if k == 0 or A.u() < 0.6 else ("iris_bouton", 1.0, 1.0)
        bas = A.choix("iris_bouton", "iris_fanee", "iris_ouverte")
        fleurs = [(1.0, 0.0, 0.0, *tete), (A.u(0.70, 0.78), 26, 0.070, bas, A.u(0.62, 0.9), A.u(0.86, 0.98))]
        if A.u() < 0.6:
            fleurs.append((A.u(0.50, 0.60), 24, 0.085, "iris_bouton", A.u(0.7, 1.0), 0.85))
        r.append(P.hampe(A, o + [0, 0, -0.012], H, 0.0052, A.u(3, 11), plan + A.u(-40, 40), "Jardin:tige1", fleurs))
    return Produit(joint(r), [])


@objet("touffe_lis", "Lis des quais", "vivant", "Éclaircir les plates-bandes, du printemps aux premières pluies.",
       ("fontaine de lanières pliées en gouttière", "ocre pâle à gorge brune, la couleur des voiles d'Oréa", "toutes les fleurs cherchent le même soleil"),
       ("lanières qui ploient sous leur propre poids, gardées", "courbes dessinées à la main, trop régulières"), tuple(LIS), 12000, 0.0)
def touffe_lis(A, v):
    n, h, L = LIS[v]
    brins, r, t0 = [], [], A.u(0, 180)
    centres = []
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.022, 0.055)
        o = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        centres.append(o)
        brins += P.fontaine(A, o, A.u(0, 180), int(A.r.integers(6, 9)), L * A.u(0.90, 1.08), 0.031)
    r += P.bouquet(A, brins, P.LANIERE, 27.0, P.LANIERES, 5)
    r += P.bouquet(A, P.vieilles(A, (0, 0, 0), 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    for k in range(h):
        H = L * A.u(0.98, 1.24)
        genre = "lis_ouverte" if k < max(1, h - 1) or A.u() < 0.5 else "lis_fanee"
        fleurs = [(1.0, A.u(14, 38), 0.022, genre, A.u(0.78, 1.0), A.u(0.94, 1.10)), (0.985, A.u(20, 34), 0.040, "lis_bouton", A.u(0.5, 1.0), 0.95)]
        if A.u() < 0.55:
            fleurs.append((0.97, A.u(24, 40), 0.030, A.choix("lis_bouton", "lis_fanee"), A.u(0.45, 0.8), 0.9))
        r.append(P.hampe(A, centres[k % n] + [0, 0, -0.012], H, 0.0042, A.u(2, 10), A.u(0, 360), "Jardin:tige2", fleurs))
    return Produit(joint(r), [])


@objet("touffe_feuilles", "Touffe de feuilles", "vivant", "Remplir les plates-bandes et le pied des murs entre les fleurs.",
       ("les mêmes lanières que les lis, sans fleur", "les bouts jaunissent et se cassent les premiers", "la paille de l'an passé reste au pied"),
       ("touffes de tailles différentes, gardées", "une seule touffe agrandie, dont on reconnaît la silhouette"), ("a", "b", "c"), 9000, 0.0)
def touffe_feuilles(A, v):
    n, L = {"a": (4, 0.38), "b": (3, 0.30), "c": (2, 0.22)}[v]
    brins, t0 = [], A.u(0, 180)
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.015, 0.045)
        brins += P.fontaine(A, (d * math.cos(a), d * math.sin(a), 0), A.u(0, 180), int(A.r.integers(6, 9)), L * A.u(0.85, 1.1), 0.029, leve=(46, 84))
    r = P.bouquet(A, brins, P.LANIERE, 27.0, P.LANIERES, 5) + P.bouquet(A, P.vieilles(A, (0, 0, 0), 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    return Produit(joint(r), [])
