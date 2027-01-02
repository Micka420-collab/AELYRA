"""Usure et taches de métier, peintes dans l'espace sur les vêtements portés.

Un coude s'use là où il s'appuie, pas au milieu d'un patron : chaque point de l'image connaît sa place sur la personne
debout, et la peinture se décide là. Une fiche dit combien la tenue a vécu (`"usure"`, 0 à 1,5) et ce que le métier y a
laissé (`"taches": {"farine": 1.0}`). Tout est tiré de l'identifiant de la personne : la même fiche rend la même tache.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .squelette import RANG, unitaire

HAUTS = ("chemise", "tunique", "robe", "manteau", "gilet", "col", "poignet", "chemisette")
DEVANT = ("tablier", "robe", "jupe", "tunique", "chemise", "gilet", "manteau", "braies")
CUIRS = ("botte", "sac", "rabat", "passant", "ceinturon", "garant", "bride")


def _doux(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Usure:
    """Appelée une fois par pièce de tissu ; garde d'une pièce à l'autre la place des taches, pour qu'elles se suivent."""

    def __init__(self, e, graine=0):
        self.e, self.r = e, e.r
        self.g = np.random.default_rng(graine + 101)
        self.force = float(e.r.get("usure", 0.5))
        self.taches = {k: float(v) for k, v in e.r.get("taches", {}).items()}
        for k in self.taches:
            if k not in METIERS:
                raise KeyError(f"tache inconnue : {k}")
        os = lambda n: np.asarray(e.repos[RANG[n]], float)
        self.os, self.zt = os, e.m.taille()
        self.coudes, self.aisselles, self.poignets, self.genoux, self.fesses = [], [], [], [], []
        for c, s in (("l", 1), ("r", -1)):
            a = unitaire(os(f"hand_{c}") - os(f"upperarm_{c}"))
            dos = unitaire(np.array([0, 1.0, 0]) - a[1] * a)
            self.coudes.append((os(f"lowerarm_{c}") + 3.5 * dos, dos))
            self.aisselles.append(os(f"upperarm_{c}") + [-s * 1.5, 0.5, -9.0])
            self.poignets.append((os(f"hand_{c}"), a))
            self.genoux.append((os(f"calf_{c}") + [0, -5.5, 1.0], np.array([0, -1.0, 0.1])))
            self.fesses.append((os("pelvis") + [s * 7.5, 11.0, -6.0], np.array([0, 1.0, -0.2])))
        self.petit = 0.72 if e.r["carrure"] == "enfant" else 1.0
        self.semis: dict[str, np.ndarray] = {}

    # ---- pinceaux ------------------------------------------------------------------------------------------------------
    def _appui(self, X, N, lieux, rayon):
        """Là où le corps frotte : une bosse douce autour de chaque lieu, du côté tourné vers lui."""
        k = np.zeros(len(X))
        for p, n in lieux:
            d2 = ((X - p) ** 2).sum(1)
            k = np.maximum(k, np.exp(-d2 / (2 * (rayon * self.petit) ** 2)) * np.clip(N @ unitaire(n) * 1.5 + 0.15, 0, 1))
        return k

    def _centres(self, nom, c, X, N, n, larg, bas, haut, face=-0.35, cote=0.0):
        """Des points tirés au sort sur le devant d'une pièce ; les mêmes d'une pièce à l'autre."""
        cle = f"{nom}"
        if cle not in self.semis:
            self.semis[cle] = np.zeros((0, 3))
        deja = self.semis[cle]
        if len(deja) >= n:
            return deja
        m = np.flatnonzero((N[:, 1] < face) & (np.abs(X[:, 0] - cote) < larg) & (X[:, 2] > bas) & (X[:, 2] < haut))
        if len(m) < 50:
            return deja
        p = X[self.g.choice(m, n - len(deja))]
        self.semis[cle] = np.concatenate([deja, p])
        return self.semis[cle]

    @staticmethod
    def _rond(X, c, rayon, bruit, rude=0.28, net=0.25):
        """Tache ronde au bord irrégulier, de 0 à 1."""
        d = np.linalg.norm(X - c, axis=1) / rayon
        k = np.zeros(len(X))
        m = d < 1.9
        k[m] = np.clip((1 - d[m] - rude * bruit[m]) / net, 0, 1)
        return k

    @staticmethod
    def _gouttes(X, centres, rayons):
        """Des éclaboussures : autant de petits disques."""
        k = np.zeros(len(X))
        if not len(centres):
            return k
        d, i = cKDTree(centres).query(X, distance_upper_bound=float(rayons.max()) * 1.2)
        m = np.isfinite(d)
        k[m] = np.clip((1 - d[m] / rayons[i[m]]) / 0.30, 0, 1)
        return k

    @staticmethod
    def _main(X, c, angle, gauche, h=1.0):
        """Empreinte d'une main ouverte à plat, doigts vers le bas et le dehors."""
        a = np.radians(angle)
        x, z = X[:, 0] - c[0], X[:, 2] - c[2]
        u, v = (x * np.cos(a) + z * np.sin(a)) * (1 if gauche else -1) / h, (-x * np.sin(a) + z * np.cos(a)) / h
        k = np.clip(1.15 - np.hypot(np.maximum(np.abs(u) - 2.2, 0), np.maximum(np.abs(v) - 2.0, 0)) / 1.6, 0, 1)
        k *= 1 - 0.55 * np.exp(-((u + 0.4) ** 2 + (v - 0.3) ** 2) / 3.0)     # le creux de la paume touche à peine
        for du, l, pen in ((-3.0, 5.0, -0.16), (-1.05, 6.4, -0.04), (0.95, 6.9, 0.04), (2.85, 6.2, 0.14)):
            t = np.clip(-(v + 3.4), 0, l)
            k = np.maximum(k, np.clip(1.2 - np.hypot(u - du - pen * t, v + 3.4 + t) / 0.82, 0, 1))
        t = np.clip((u - 2.6) * 0.75 + (-v + 0.5) * 0.66, 0, 4.6)
        return np.maximum(k, np.clip(1.2 - np.hypot(u - 2.6 - 0.75 * t, v - 0.5 + 0.66 * t) / 0.95, 0, 1))

    # ---- une pièce -----------------------------------------------------------------------------------------------------------
    def __call__(self, c, X, N, b, r, large, moyen, fin):
        """`c` : la couche ; `X`, `N` : place et normale de chaque point ; `b`, `r` : couleur et rugosité, rendues retouchées."""
        cuir = c.etoffe == "cuir"
        f = self.force
        if c.nom in HAUTS + ("braies", "jupe", "tablier") and f > 0:
            k = np.zeros(len(X))
            if c.nom in ("chemise", "tunique", "robe", "manteau"):
                k = np.maximum(k, self._appui(X, N, self.coudes, 4.2))
            if c.nom == "braies":
                k = np.maximum(k, self._appui(X, N, self.genoux, 5.6))
            if c.nom in ("braies", "manteau", "robe", "jupe"):
                k = np.maximum(k, 0.8 * self._appui(X, N, self.fesses, 7.5))
            k = _doux(k * (1.05 + 0.20 * moyen + 0.10 * fin)) * min(f, 1.5)
            if cuir:                                            # le cuir se patine : plus sombre et plus lisse
                b = b * (1 - 0.30 * k)[:, None]
                r = r - 0.20 * k
            else:                                               # la laine et le lin perdent leur duvet, puis leur teinture
                gris = b.mean(1, keepdims=True)
                b = b + (0.50 * k)[:, None] * (0.45 * gris + 0.55 * b + 0.045 - b) * 1.25
                fils = np.clip(fin * 0.7 - 0.55, 0, 1) * np.clip(k - 0.35, 0, 1)
                b = b + (0.55 * fils)[:, None] * (1.5 * gris + 0.05 - b)
                r = r - 0.10 * k
            if c.nom in ("chemise", "tunique", "robe", "manteau", "poignet"):       # crasse des poignets
                k = np.zeros(len(X))
                for p, a in self.poignets:
                    k = np.maximum(k, np.exp(-(((X - p) @ a + 1.0) / 3.2) ** 2) * (np.linalg.norm(X - p, axis=1) < 13))
                k = np.clip(k * (0.55 + 0.35 * moyen + 0.2 * fin), 0, 1) * 0.34 * f
                b = b * (1 - k[:, None] * np.array([0.75, 0.85, 1.0]))
            if c.nom in ("col", "chemisette", "chemise", "tunique", "robe"):       # et du tour de cou
                k = np.exp(-((X[:, 2] - self.e.z("neck_01", 2.0)) / 2.4) ** 2) * (np.abs(X[:, 0]) < 9)
                k = np.clip(k * (0.6 + 0.3 * moyen), 0, 1) * 0.28 * f
                b = b * (1 - k[:, None] * np.array([0.7, 0.85, 1.0]))
        for nom, force in self.taches.items():
            b, r = METIERS[nom](self, force, c, X, N, b, r, (large, moyen, fin))
        return b, r

    def _mele(self, b, k, col):
        return b + np.clip(k, 0, 1)[:, None] * (np.asarray(col, float) - b)


# ---- ce que le métier laisse -----------------------------------------------------------------------------------------------------
def farine(u, f, c, X, N, b, r, bruit):
    """Deux mains essuyées sur le tablier, une poudre fine sur le ventre et les avant-bras."""
    if c.nom not in ("tablier", "robe", "bavette"):
        return b, r
    large, moyen, fin = bruit
    k = np.zeros(len(X))
    devant = np.clip(-N[:, 1] * 4, 0, 1)
    h = np.sin(np.round(X / 0.11) @ np.array([12.9898, 78.233, 37.719])) * 43758.5453      # une poudre : un grain par millimètre, pas des nuages
    grain = np.clip(0.50 + 0.55 * (h - np.floor(h)) + 0.14 * fin, 0.10, 1)
    for s, a, z in ((1, -24.0, -11.0), (-1, 20.0, -15.0), (1, -40.0, 8.0)):
        m = u._main(X, np.array([s * (9.5 if z < 0 else 4.5), 0, u.zt + z]), s * a * s, s > 0) * devant
        k = np.maximum(k, m * grain * (1.0 if z < 0 else 0.55))
    nuage = np.exp(-((X[:, 0] / 12) ** 2 + ((X[:, 2] - u.zt + 4) / 17) ** 2)) * devant
    k = np.maximum(k, nuage * np.clip((0.26 + 0.09 * large + 0.07 * moyen + 0.05 * fin) * (0.55 + 0.9 * (h - np.floor(h))), 0, 0.5))
    for p, a in u.poignets:
        t = (X - p) @ a
        k = np.maximum(k, np.exp(-((t + 12) / 9) ** 2) * (np.linalg.norm(X - p, axis=1) < 26) * np.clip(0.18 + 0.10 * moyen + 0.16 * fin, 0, 0.5))
    return u._mele(b, 0.88 * f * k, (.68, .64, .56)), r + 0.06 * k


def encre(u, f, c, X, N, b, r, bruit):
    """Des gouttes, une traînée au poignet qui écrit, un pouce essuyé."""
    if c.nom not in ("tablier", "robe", "chemise", "poignet"):
        return b, r
    _, moyen, fin = bruit
    o = u._centres("encre", c, X, N, 16, 13, u.zt - 34, u.zt + 6)
    k = u._gouttes(X, o, np.array([.10, .16, .22, .12, .35, .14, .18, .55, .11, .2, .13, .3, .1, .15, .24, .12])[:len(o)]) if len(o) else np.zeros(len(X))
    for p in o[:2]:                                             # le pouce essuyé, en descendant
        q = (X - p) * [1.0, 1.0, 0.32]
        k = np.maximum(k, 0.6 * np.clip((1 - np.linalg.norm(q, axis=1) / 1.1 - 0.35 * fin) / 0.5, 0, 1))
    p, a = u.poignets[1]
    t = (X - p) @ a
    k = np.maximum(k, 0.7 * np.exp(-((t + 1.5) / 1.6) ** 2) * (np.linalg.norm(X - p, axis=1) < 8) * np.clip(0.2 + 0.6 * moyen + 0.3 * fin, 0, 1))
    return u._mele(b, 0.92 * f * k, (.016, .022, .062)), r - 0.06 * k


def _doigts(X, p, angle, longueur, nombre=4, ecart=1.75, large=0.68):
    """Des doigts essuyés côte à côte : la trace est pleine au départ et se vide en descendant. Renvoie (épaisseur, avancée de 0 à 1)."""
    a = np.radians(angle)
    d = X - p
    s, t = d[:, 0] * np.cos(a) + d[:, 2] * np.sin(a), d[:, 0] * np.sin(a) - d[:, 2] * np.cos(a)
    k, av = np.zeros(len(X)), np.zeros(len(X))
    for j in range(nombre):
        l = longueur * (1.0, 1.18, 1.10, 0.80)[j % 4]
        u = (t - (0.0, -0.9, -0.7, 0.5)[j % 4]) / l
        w = large * (0.75 + 0.35 * np.sin(np.pi * np.clip(u, 0, 1)) + 0.25 * np.clip(u, 0, 1))
        q = np.clip((1 - np.abs(s - ecart * (j - 0.5 * (nombre - 1)) - 0.5 * np.clip(u, 0, 1) ** 2) / w) / 0.45, 0, 1) * np.clip(np.minimum(u / 0.06 + 0.3, (1 - u) / 0.25), 0, 1) * (np.abs(d[:, 1]) < 7)
        av = np.where(q > k, np.clip(u, 0, 1), av)
        k = np.maximum(k, q)
    return k, av


def goudron(u, f, c, X, N, b, r, bruit):
    """Le goudron des cordages : des doigts essuyés sur la cuisse et le flanc, et des gouttes dures."""
    if c.nom not in ("braies", "chemise", "tablier", "gilet", "tunique"):
        return b, r
    _, moyen, fin = bruit
    bas = c.nom == "braies"
    o = u._centres("goudron-" + ("bas" if bas else "haut"), c, X, N, 15, 17, 34 if bas else u.zt - 8, u.zt - 10 if bas else u.zt + 20, face=-0.15)
    k = np.zeros(len(X))
    for i, p in enumerate(o[:3]):
        q, av = _doigts(X, p, (38, -14, 64)[i] * (1 if p[0] > 0 else -1), (9.0, 6.0, 12.0)[i], (4, 3, 2)[i], (1.75, 1.6, 2.1)[i], (0.72, 0.6, 1.0)[i])
        k = np.maximum(k, q * (1.0, 0.75, 0.5)[i] * np.clip(1.15 - 0.95 * av - (0.35 + 0.5 * av) * moyen - 0.55 * av * np.clip(fin, -1, 1), 0, 1))
        paume = u._rond(X * [1, 1, 0.7], (p + [0, 0, 2.6]) * [1, 1, 0.7], 3.4, moyen, 0.30, 0.9)
        k = np.maximum(k, (0.30, 0.0, 0.18)[i] * paume * np.clip(0.8 + 0.3 * fin, 0, 1))
    if len(o) > 3:
        k = np.maximum(k, u._gouttes(X, o[3:], np.array([.34, .16, .22, .5, .13, .28, .18, .12, .4, .15, .2, .25])[:len(o) - 3]))
    return u._mele(b, 0.84 * f * k, (.026, .019, .013)), r + k * (0.42 - r) * 0.8


def sel(u, f, c, X, N, b, r, bruit):
    """La mer sèche en lignes blanches sur les bottes, le bas des braies et les pans."""
    if c.nom not in ("braies", "botte", "manteau", "robe", "jupe", "tunique"):
        return b, r
    large, moyen, fin = bruit
    k = np.zeros(len(X))
    t = np.arctan2(X[:, 0], -X[:, 1])
    for i, (h, l) in enumerate(((17, .30), (26, .45), (38, .35), (52, .55))):
        # une jambe n'a pas pris l'eau comme l'autre : la ligne monte d'un côté, se coupe, reprend plus loin
        ligne = h + 2.4 * (-1) ** i * np.sin(t) + 1.5 * np.sin(3 * t + i) + 1.1 * np.sin(7 * t + 2 * i) + 0.7 * moyen
        q = X[:, 2] - ligne
        reste = np.clip(0.60 + 0.55 * np.sin(2 * t + 1.9 * i) + 0.35 * large, 0, 1)
        k = np.maximum(k, reste * np.exp(-(q / l) ** 2) * (0.62 - 0.10 * i) + 0.16 * np.clip(1 + q / 5.0, 0, 1) * (q < 0))
    k = k * np.clip(0.45 + 0.35 * large + 0.25 * moyen + 0.2 * fin, 0, 1) * (X[:, 2] < 62)
    return u._mele(b, 0.40 * f * k, (.50, .50, .47)), r + 0.08 * k


def maree(u, f, c, X, N, b, r, bruit):
    """L'étal de la marée : le tablier est mouillé par le ventre, et l'eau y descend goutte à goutte, jamais deux fois pareil."""
    if c.nom not in ("tablier", "bavette"):
        return b, r
    large, moyen, fin = bruit
    g = np.random.default_rng(41)
    x, z = X[:, 0] + 0.35 * moyen, X[:, 2]
    base = u.zt - 22 + 2.2 * np.sin(x * 0.31 + 1.0) + 1.6 * large
    k = _doux((z - base) / 5.5 + 0.5)
    for x0, l, w in zip(g.uniform(-15, 15, 15), g.gamma(2.2, 4.0, 15) + 2.0, g.uniform(0.45, 1.5, 15)):
        bas = base - l
        w_ = w * (0.75 + 0.25 * np.clip((base - z) / l, 0, 1))      # la goutte pèse au bout de sa traînée
        k = np.maximum(k, _doux(1.25 - np.abs(x - x0) / w_) * _doux((z - bas) / 1.6 + 0.5) * (z < base + 3))
    k = k * _doux((u.zt + 9 - z + 2 * large) / 6.0) * (N[:, 1] < 0.2)
    bord = np.exp(-((k - 0.5) / 0.20) ** 2) * (k > 0.02) * np.clip(0.5 + 0.5 * moyen, 0, 1)
    b = b * (1 - 0.34 * f * k)[:, None]
    b = u._mele(b, 0.09 * f * bord, (.40, .40, .38))
    return b, r + f * k * (0.20 + 0.05 * np.clip(fin, -1, 1) - r) * 0.80


def boisson(u, f, c, X, N, b, r, bruit):
    """Le rond d'une chope posée contre soi, et ce qui a débordé."""
    if c.nom not in ("tablier", "bavette", "gilet", "chemise", "jupe"):
        return b, r
    _, moyen, fin = bruit
    o = u._centres("boisson", c, X, N, 7, 11, u.zt - 30, u.zt - 4)
    k = np.zeros(len(X))
    for i, p in enumerate(o[:3]):
        d = np.hypot(X[:, 0] - p[0], X[:, 2] - p[2])
        t = np.arctan2(X[:, 2] - p[2], X[:, 0] - p[0])
        k = np.maximum(k, np.exp(-((d - 4.1) / 0.22) ** 2) * np.clip(0.55 + 0.55 * np.sin(t + 2 * i) + 0.3 * moyen, 0, 1) * (np.abs(X[:, 1] - p[1]) < 9))
    for p in o[3:5]:
        q = u._rond(X * [1, 1, 0.45], p * [1, 1, 0.45], 3.2, moyen, 0.22, 0.12)
        k = np.maximum(k, 0.30 * q + 0.55 * np.exp(-((q - 0.45) / 0.20) ** 2) * (q > 0.05))     # le bord d'une tache sèche est plus foncé que son milieu
    k = np.maximum(k, u._gouttes(X, o[5:], np.array([0.5, 0.35])[:len(o[5:])]) * 0.6)
    return b * (1 - f * k[:, None] * np.array([0.45, 0.72, 0.80])), r


def suie(u, f, c, X, N, b, r, bruit):
    """La suie des mèches : des doigts essuyés, des manches noircies."""
    if c.nom not in ("robe", "tablier", "pelerine", "chemise", "poignet", "manteau", "tunique"):
        return b, r
    _, moyen, fin = bruit
    k = np.zeros(len(X))
    for p, a in u.poignets:
        t = (X - p) @ a
        k = np.maximum(k, np.exp(-((t + 3.5) / 5.0) ** 2) * (np.linalg.norm(X - p, axis=1) < 17) * np.clip(0.35 + 0.4 * moyen + 0.2 * fin, 0, 0.9))
    o = u._centres("suie", c, X, N, 5, 12, u.zt - 26, u.zt + 14)
    for i, p in enumerate(o):
        q, av = _doigts(X, p, 20 * np.sin(1.3 * i), 4.2, 3)
        k = np.maximum(k, 0.72 * q * np.clip(1.05 - 0.7 * av - 0.4 * moyen - 0.3 * fin, 0, 1))
    return u._mele(b, 0.75 * f * k, (.022, .020, .018)), r + 0.05 * k


def terre(u, f, c, X, N, b, r, bruit):
    """Genoux dans la terre, mains essuyées sur les cuisses, et le vert de l'herbe."""
    if c.nom not in ("braies", "tunique", "piece", "tablier", "robe"):
        return b, r
    large, moyen, fin = bruit
    k = _doux(u._appui(X, N, u.genoux, 6.5) * (1.1 + 0.35 * moyen + 0.15 * fin)) * (c.nom != "tunique")
    b = u._mele(b, 0.66 * f * k, (.085, .058, .036))
    h = k * np.clip(0.2 + 0.7 * large - 0.3 * fin, 0, 1)
    b = u._mele(b, 0.50 * f * h, (.060, .085, .022))
    q = np.zeros(len(X))
    for s in (1, -1):
        q = np.maximum(q, u._main(X, np.array([s * 10.0, 0, u.zt - 25.0]), 10.0 * s, s > 0, u.petit) * (N[:, 1] < 0.1))
    return u._mele(b, 0.74 * f * q * np.clip(0.62 + 0.4 * moyen + 0.3 * fin, 0, 1), (.062, .040, .024)), r + 0.05 * k


def sciure(u, f, c, X, N, b, r, bruit):
    """La sciure dans les plis tournés vers le ciel, et trois gouttes de vernis."""
    if c.nom not in HAUTS + ("braies",):
        return b, r
    _, moyen, fin = bruit
    k = np.clip(N[:, 2] * 1.3 + 0.1, 0, 1) * np.clip(0.15 + 0.35 * moyen + 0.55 * fin, 0, 0.9)
    b = u._mele(b, 0.42 * f * k, (.50, .36, .20))
    o = u._centres("vernis", c, X, N, 5, 12, u.zt - 20, u.zt + 20)
    v = u._gouttes(X, o, np.array([.28, .4, .22, .5, .3])[:len(o)]) if len(o) else np.zeros(len(X))
    return u._mele(b, 0.75 * f * v, (.16, .065, .014)), r + v * (0.18 - r) * 0.8


def craie(u, f, c, X, N, b, r, bruit):
    """La craie de tailleur : des traits tirés à la règle sur la cuisse, un doigt blanc sur la hanche."""
    if c.nom not in ("robe", "tunique", "jupe", "braies", "chale", "tablier"):
        return b, r
    _, moyen, fin = bruit
    o = u._centres("craie", c, X, N, 6, 13, u.zt - 32, u.zt - 4)
    k = np.zeros(len(X))
    for i, p in enumerate(o):
        a = 0.5 * np.sin(1.7 * i) + (np.pi / 2 if i % 2 else 0)
        d = X - p
        s, t = d[:, 0] * np.cos(a) + d[:, 2] * np.sin(a), -d[:, 0] * np.sin(a) + d[:, 2] * np.cos(a)
        l = 1.6 + 0.9 * (i % 3)
        k = np.maximum(k, np.clip((0.13 - np.abs(t)) / 0.06, 0, 1) * (np.abs(s) < l) * (np.abs(d[:, 1]) < 5) * np.clip(0.75 + 0.5 * fin, 0, 1))
    for p in o[:2]:
        k = np.maximum(k, 0.45 * u._rond(X, p + [3.0, 0, -4.0], 2.4, moyen, 0.35, 0.8) * np.clip(0.5 + 0.5 * fin, 0, 1))
    return u._mele(b, 0.80 * f * k, (.66, .66, .62)), r + 0.05 * k


def bouillon(u, f, c, X, N, b, r, bruit):
    """La marmite éclabousse à hauteur du ventre."""
    if c.nom not in ("tablier", "bavette", "robe"):
        return b, r
    _, moyen, _ = bruit
    o = u._centres("bouillon", c, X, N, 26, 12, u.zt - 24, u.zt + 14)
    g = np.random.default_rng(7)
    k = u._gouttes(X, o, g.uniform(0.10, 0.48, len(o))) if len(o) else np.zeros(len(X))
    for p in o[:3]:
        q = u._rond(X * [1, 1, 0.5], p * [1, 1, 0.5], 2.0, moyen, 0.25, 0.15)
        k = np.maximum(k, 0.35 * q + 0.5 * np.exp(-((q - 0.45) / 0.2) ** 2) * (q > 0.05))
    return b * (1 - f * k[:, None] * np.array([0.30, 0.66, 0.88])), r


def fusain(u, f, c, X, N, b, r, bruit):
    """Le charbon du dessinateur : des doigts noirs au bord des poches et sur les manches."""
    return suie(u, 0.9 * f, c, X, N, b, r, bruit)


def sucre(u, f, c, X, N, b, r, bruit):
    """Un beignet mangé trop vite."""
    if c.nom not in ("tunique", "gilet", "echarpe", "robe"):
        return b, r
    _, moyen, _ = bruit
    z = u.e.z("spine_03", 4.0)
    k = np.exp(-((X[:, 0] - 1.5) / 5.0) ** 2 - ((X[:, 2] - z) / 7.5) ** 2) * (N[:, 1] < 0)
    h = np.sin(np.round(X / 0.11) @ np.array([12.9898, 78.233, 37.719])) * 43758.5453      # des grains isolés sur un voile, pas des flocons
    grains = np.clip((h - np.floor(h) - (1 - 0.16 * k)) / 0.03, 0, 1)
    k = np.maximum(0.20 * k * np.clip(0.75 + 0.35 * moyen, 0, 1), 0.85 * grains)
    return u._mele(b, 0.9 * f * k, (.72, .70, .66)), r


METIERS = {k.__name__: k for k in (farine, encre, goudron, sel, maree, boisson, suie, terre, sciure, craie, bouillon, fusain, sucre)}
