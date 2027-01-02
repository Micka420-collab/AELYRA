"""Où chaque touffe se plante, dans une jardinière de pierre ou au pied d'un arbre : les mêmes places pour les rendus et pour Unreal.

Les iris poussent par nappes, les lis et les feuilles comblent ; personne ne plante en rangs. Une touffe cherche l'orientation
où ses feuilles entrent le moins dans la pierre.
"""
from __future__ import annotations

import functools
import math

import numpy as np
from scipy.spatial import cKDTree

from ..catalogue import fabrique
from ..objets import jardin as J
from ..terrain import bruit
from ..usure import noms_zones, zones


@functools.lru_cache(None)
def _touffe(cle, v):
    """Quelques centaines de points d'une touffe, pour savoir où elle passe."""
    m = fabrique(cle, v, cuit=False).m
    return m.v[np.random.default_rng(0).permutation(len(m.v))[:900]]


@functools.lru_cache(None)
def _terre(cle, v):
    """Hauteur de la terre en un point, lue sur le maillage livré."""
    m = fabrique(cle, v, cuit=False).m
    k = np.array([p == "Jardin" and n.startswith("humus") for p, n in noms_zones()])[zones(m)]
    p = m.v[np.unique(m.t[k])]
    arbre = cKDTree(p[:, :2])
    def haut(x, y):
        d, i = arbre.query((x, y), 4)
        return float(np.average(p[i, 2], weights=1 / (d + 1e-3)))
    return haut


@functools.lru_cache(None)
def places(v="grande", graine=3) -> tuple:
    """((objet, variante, x, y, z, cap, échelle)…) dans le repère de la jardinière, en mètres et degrés."""
    lx, ly, px, py = J.JARDINIERES[v]
    r = np.random.default_rng(graine)
    haut = _terre("jardiniere_pierre", v)
    dedans = lambda p: (((np.abs(p[:, 0]) > lx / 2 - J.EP) | (np.abs(p[:, 1]) > ly / 2 - J.EP)) & (p[:, 2] < J.HM + J.HC)
                        | (np.abs(p[:, 0]) > lx / 2 - px) & (np.abs(p[:, 1]) > ly / 2 - py) & (p[:, 2] < J.HM + J.HC + J.HR + J.HP)) & (np.abs(p[:, 0]) < lx / 2 + 0.03) & (np.abs(p[:, 1]) < ly / 2 + 0.03)
    pris, r_ = [], []
    nappe = lambda x, y: bruit(np.asarray(x, float), np.asarray(y, float), 0.80, 2, graine + 1)
    seuil = float(np.quantile(nappe(r.uniform(-0.5, 0.5, 600) * lx, r.uniform(-0.5, 0.5, 600) * ly), 0.56))      # un peu moins d'une touffe sur deux est un iris
    for essai in range(5200):
        x, y = r.uniform(-1, 1) * (lx / 2 - J.EP - 0.10), r.uniform(-(ly / 2 - J.EP - 0.15), ly / 2 - J.EP - 0.09)
        if abs(x) > lx / 2 - px - 0.11 and abs(y) > ly / 2 - py - 0.11:
            continue
        bord = min(lx / 2 - J.EP - abs(x), ly / 2 - J.EP - abs(y))
        cle = ("touffe_feuilles" if essai > 2600 or bord < 0.20 and r.random() < 0.45 else "touffe_iris" if nappe(x, y) > seuil else "touffe_lis")
        ecart = {"touffe_iris": 0.150, "touffe_lis": 0.145, "touffe_feuilles": 0.115}[cle]
        if pris and min(math.hypot(x - a, y - b) / max(ecart, c) for a, b, c in pris) < 1:
            continue
        va = str(r.choice({"touffe_iris": list("abcd"), "touffe_lis": list("abcd"), "touffe_feuilles": list("bc") if essai > 2600 else list("abc")}[cle]))
        p, z, e, c0 = _touffe(cle, va), haut(x, y), float(r.uniform(0.88, 1.10)), r.uniform(0, 360)
        meilleur = (9.0, 0.0)
        for k in range(12):
            a = math.radians(c0 + 30 * k)
            q = np.column_stack([x + e * (p[:, 0] * math.cos(a) - p[:, 1] * math.sin(a)), y + e * (p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)), z + e * p[:, 2]])
            meilleur = min(meilleur, (float(dedans(q).mean()), (c0 + 30 * k) % 360))
        if meilleur[0] > 0.10:
            continue
        pris.append((x, y, ecart))
        r_.append((cle, va, round(x, 4), round(y, 4), round(z - 0.004, 4), round(meilleur[1], 1), round(e, 3)))
    return tuple(r_)


@functools.lru_cache(None)
def pied(v="grande", graine=3) -> tuple:
    """Ce que le ressac et le vent ont poussé contre le mur de devant, posé au sol : mêmes colonnes que `places`.

    Le vent vient du large : les feuilles s'entassent d'un seul côté, à l'abri d'un pilier ; les coquilles restent où l'eau les a laissées."""
    lx, ly, px, _ = J.JARDINIERES[v]
    r = np.random.default_rng(graine + 40)
    y = -(ly / 2 + J.BORDURE + 0.036)
    ici = [("feuilles_erable", "pied", -lx / 2 + 0.34 * lx * 0.5 + 0.10, y, 0.0, 0.0), ("coquilles", "tas", 0.16 * lx, y - 0.085, 0.0, 180.0)]
    if v == "grande":
        ici += [("coquilles", "trois", -0.06 * lx, y - 0.10, 0.0, 0.0), ("feuilles_erable", "semis", 0.20, y - 0.72, 0.0, 15.0)]
    return tuple((c, va, round(x + float(r.normal(0, 0.03)), 4), round(yy, 4), z, cap, 1.0) for c, va, x, yy, z, cap in ici)


@functools.lru_cache(None)
def arbre(v="a", graine=3, abri=0.0) -> tuple:
    """Au pied d'un arbre : l'herbe en couronne inégale, quelques fleurs, et les feuilles tombées du côté abrité. Mêmes colonnes que `places`.
    `abri` : cap de ce côté, compté depuis −Y.

    Personne ne plante ici : l'herbe pousse serrée contre la pierre, où l'eau reste, et jamais contre le tronc."""
    r, haut = np.random.default_rng(graine + 80), _terre("pied_arbre", v)
    pris, r_, f0 = [], [], r.uniform(0, 9)
    for essai in range(900):
        a, d = r.uniform(0, 2 * math.pi), J.RD - 0.022 - abs(r.normal(0, 0.055))
        if d < 0.50 or float(bruit(np.cos(a) + f0, np.sin(a), 0.9, 2, graine)) < -0.42 + 0.5 * (essai > 600):                       # des trous : là, la terre reste nue
            continue
        cle, va, ecart = (("touffe_herbe", "a", 0.082) if essai < 260 else ("touffe_herbe", "b", 0.055))
        if essai < 12:
            cle, va, ecart = [("touffe_lis", "d", 0.15), ("touffe_feuilles", "c", 0.14), ("touffe_iris", "d", 0.15), ("touffe_lis", "b", 0.15)][essai % 4]
            d = min(d, J.RD - 0.095)
        x, y = d * math.cos(a), d * math.sin(a)
        if pris and min(math.hypot(x - p, y - q) / max(ecart, e) for p, q, e in pris) < 1:
            continue
        pris.append((x, y, ecart))
        r_.append((cle, va, round(x, 4), round(y, 4), round(haut(x, y) - 0.003, 4), round(float(r.uniform(0, 360)), 1), round(float(r.uniform(0.86, 1.24)), 3)))
    for k in range(7):                                                          # dehors, dans le joint entre la pierre et le sol
        a, d = r.uniform(0, 2 * math.pi), J.RD + J.RB + 0.006
        r_.append(("touffe_herbe", "c" if k % 3 else "b", round(d * math.cos(a), 4), round(d * math.sin(a), 4), 0.0, round(float(r.uniform(0, 360)), 1), round(float(r.uniform(0.8, 1.15)), 3)))
    return tuple(r_) + (("feuilles_erable", "arbre", 0.0, 0.0, 0.0, round(float(abri + r.uniform(-25, 25)) % 360, 1), 1.0),)


def garnie(cle, v, graine=3) -> tuple:
    """Tout ce qui va avec un bac de pierre : ce qu'on y a planté, ce que le vent et la mer ont laissé à son pied."""
    return arbre(v, graine) if cle == "pied_arbre" else places(v, graine) + pied(v, graine)


def pour_unreal(liste) -> dict:
    """Des places en centimètres, y retourné : une liste de transformations par maillage."""
    d = {}
    for cle, va, x, y, z, cap, e in liste:
        d.setdefault(f"{cle}:{va}", []).append([round(100 * x, 2), round(-100 * y, 2), round(100 * z, 2), round(-cap % 360, 1), e])
    return dict(sorted(d.items()))
