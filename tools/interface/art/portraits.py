# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • portraits d'attente des seize familles d'animaux de design/data/mounts.json, pour l'écran Montures.

À quoi il sert : chaque animal est modelé par un champ de distance (tubes, œufs, plumes et cloches qui se fondent), puis peint :
lumière en haut à gauche, ombre portée, poil au pinceau, tailles de graveur, cerne d'encre et rehauts d'or, devant un médaillon
de son milieu. L'image est pleine, sans transparence : l'écran la pose dans un rectangle 4 × 3 et cerne lui-même son bord.
La couleur vient de la première robe de la famille. Ces portraits attendent les rendus des vrais modèles.

    python tools/interface/art/portraits.py --sortie DOSSIER [--seuls star_lynx,bell_stag] [--echelle .5] [--fils 2]
    python tools/interface/art/portraits.py --sortie DOSSIER --verifier [--planche IMAGE.png]     contrôle et planche contact
    python tools/interface/art/portraits.py --sortie DOSSIER --livrer DOSSIER_ANIMAUX             copie et fiche de provenance

Dépendances de fabrication seulement : numpy, Pillow. Image : 1024 × 768, montrée en 512 × 384 points au plus.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import json
import math
from multiprocessing import Pool
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
LARGE, HAUT, UNITE = 1024, 768, 128             # l'image ; une unité de modèle vaut 128 pixels
RECUL = 26.                                     # distance de la caméra, en unités
LUMIERE = np.array([-.56, .66, .50], np.float32) / math.sqrt(.56 ** 2 + .66 ** 2 + .50 ** 2)
OR = ((60, 32, 12), (150, 94, 40), (226, 170, 88), (255, 226, 160), (255, 248, 226))
ENCRE = (6, 14, 20)
F = np.float32


def rgb(c):
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    return np.array(c, F) / 255
def lisse(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def mele(a, b, t):
    t = np.asarray(t, F)
    return a + (b - a) * (t[..., None] if t.ndim else t)
def unit(v):
    v = np.asarray(v, F)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
def flou(c, s):
    """Flou gaussien séparable, bords prolongés."""
    if s < .3:
        return c
    r = int(math.ceil(s * 2.6))
    if s > 6:                                   # large : on calcule en petit
        q = int(s / 3)
        h, w = c.shape[:2]
        petit = np.asarray(Image.fromarray(c.astype(F)).resize((max(8, w // q), max(8, h // q)), Image.BOX))
        return np.asarray(Image.fromarray(flou(petit, s / q)).resize((w, h), Image.BICUBIC))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2).astype(F)
    k /= k.sum()
    for axe in (0, 1):
        p = np.pad(c, [(r, r) if a == axe else (0, 0) for a in range(2)], mode="edge")
        c = sum(k[i] * (p[i:i + c.shape[0]] if axe == 0 else p[:, i:i + c.shape[1]]) for i in range(2 * r + 1))
    return c.astype(F)
def hasard(i, j, graine=0):
    s = np.sin(i * 127.1 + j * 311.7 + graine * 74.7) * 43758.5453
    return (s - np.floor(s)).astype(F)
def nuage(x, y, octaves=5, graine=0, force=.5):
    """Bruit de valeur en deux dimensions, entre 0 et 1."""
    total = poids = 0
    a = 1.
    for o in range(octaves):
        i, j = np.floor(x), np.floor(y)
        u, v = lisse(x - i, 0, 1), lisse(y - j, 0, 1)
        q = lambda di, dj: hasard(i + di, j + dj, graine + o)
        total = total + a * ((q(0, 0) * (1 - u) + q(1, 0) * u) * (1 - v) + (q(0, 1) * (1 - u) + q(1, 1) * u) * v)
        poids += a
        a *= force
        x, y = x * 2.03 + 17.3, y * 2.03 + 5.1
    return (total / poids).astype(F)
def nuage3(x, y, z, octaves=3, graine=0):
    """Bruit bon marché dans le volume : trois plans mêlés."""
    return (nuage(x + z * .7, y - z * .4, octaves, graine) + nuage(y + 31.7, z + x * .5, octaves, graine + 9)) * .5


# ================================================================ Modelage
def courbe(points, pas=.12):
    """Ligne souple (Catmull-Rom) à travers des points ; les colonnes en plus (rayon…) suivent."""
    p = np.array(points, np.float64)
    if len(p) < 3:
        n = max(2, int(np.linalg.norm(p[-1, :3] - p[0, :3]) / (pas * 6)) + 1)
        return p[:1] + (p[-1:] - p[:1]) * np.linspace(0, 1, n)[:, None]
    q = np.vstack([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        n = max(2, int(np.linalg.norm(c[:3] - b[:3]) / pas))
        t = (np.arange(n) / n)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack([*out, p[-1:]])


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


class Tube:
    """Suite de cônes arrondis ; `f` aplatit la section le long de z."""
    def __init__(self, pts, f=1.):
        self.f = f
        p = np.array(pts, F)
        self.a, self.b, self.r = p[:-1, :3].copy(), p[1:, :3].copy(), p[:, 3]
        self.centres, m = (self.a + self.b) / 2, np.maximum(self.r[:-1], self.r[1:])
        self.rayons = np.linalg.norm(self.b - self.a, axis=1) / 2 + m * max(1, f)
        self.a[:, 2] /= f
        self.b[:, 2] /= f

    def __call__(self, ids, x, y, z):
        z, d = z / self.f, None
        for i in ids:
            (ax, ay, az), (bx, by, bz) = self.a[i], self.b[i] - self.a[i]
            u, v, w = x - ax, y - ay, z - az
            t = np.clip((u * bx + v * by + w * bz) / max(1e-9, bx * bx + by * by + bz * bz), 0, 1)
            u, v, w = u - t * bx, v - t * by, w - t * bz
            e = np.sqrt(u * u + v * v + w * w) - (self.r[i] + t * (self.r[i + 1] - self.r[i]))
            d = e if d is None else np.minimum(d, e)
        return d * min(1., self.f)


def rotation(cap=0., roulis=0., tangage=0.):
    """Tourne d'abord autour de y (cap), puis de x (tangage), puis de z (roulis), en degrés."""
    a, b, c = (math.radians(v) for v in (cap, roulis, tangage))
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rz = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.cos(c), -math.sin(c)], [0, math.sin(c), math.cos(c)]])
    return (rz @ rx @ ry).astype(F)


class Pivot:
    """Tourne une partie, une tête surtout, autour d'un point de l'animal."""
    def __init__(self, c, *angles):
        self.c, self.r = np.array(c, F), rotation(*angles)
    def vers(self, p):
        return (p - self.c) @ self.r.T + self.c
    def depuis(self, p):
        return (p - self.c) @ self.r + self.c


def base(axe, normale):
    """Repère direct : a le long de l'axe, c au plus près de la normale donnée, b en travers."""
    a = unit(axe)
    n = np.asarray(normale, F)
    c = unit(n - a * (n @ a))
    return np.stack([a, np.cross(c, a), c])


class Oeuf:
    def __init__(self, c, r, axe=(1, 0, 0), normale=(0, 0, 1)):
        self.c, self.r, self.m = np.array(c, F), np.array(r, F), base(axe, normale)
        self.centres, self.rayons = self.c[None], np.array([self.r.max()])

    def __call__(self, ids, x, y, z):
        u, v, w = x - self.c[0], y - self.c[1], z - self.c[2]
        q = [(m[0] * u + m[1] * v + m[2] * w) / r for m, r in zip(self.m, self.r)]
        k0 = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
        k1 = np.sqrt((q[0] / self.r[0]) ** 2 + (q[1] / self.r[1]) ** 2 + (q[2] / self.r[2]) ** 2)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-5)


PROFILS = {
    "plume": lambda s: np.minimum(1, .34 + 3.2 * s) * np.sqrt(np.clip(1 - np.clip((s - .52) / .48, 0, 1) ** 2.2, 0, 1)),
    "feuille": lambda s: np.clip(np.sin(np.pi * np.clip(s, 0, 1) ** .72), 0, 1) ** .8,
    "ecaille": lambda s: np.sqrt(np.clip(1 - np.clip((s - .45) / .55, 0, 1) ** 2, 0, 1)),
    "oreille": lambda s: (.55 + 1.5 * np.clip(s, 0, 1)) ** .6 * np.sqrt(np.clip(1 - np.clip((s - .25) / .75, 0, 1) ** 1.7, 0, 1)) * .86,
    "pointe": lambda s: 1 - .97 * np.clip(s, 0, 1),
    "regle": lambda s: np.ones_like(s),
    "papier": lambda s: np.interp(s, (0, .55, .80, 1), (.34, 1, .96, .22)).astype(F),
}


class Lame:
    """Pièce mince posée de a vers b : plume, feuille, écaille, oreille. `fleche` la cambre hors de son plan."""
    def __init__(self, a, b, large, ep, normale=(0, 0, 1), forme="plume", fleche=0., creux=0., plis=(0., 0)):
        self.a, d = np.array(a, F), np.array(b, F) - np.array(a, F)
        self.l, self.large, self.ep, self.fleche, self.creux, self.plis = float(np.linalg.norm(d)), large, ep, fleche, creux, plis
        self.m, self.w = base(d, normale), PROFILS[forme]
        self.centres = (self.a + d / 2)[None]
        self.rayons = np.array([math.hypot(self.l / 2, large) + abs(fleche) + abs(creux) + plis[0] + ep])

    def __call__(self, ids, x, y, z):
        u, v, w = x - self.a[0], y - self.a[1], z - self.a[2]
        s, b, c = (m[0] * u + m[1] * v + m[2] * w for m in self.m)
        s = s / self.l
        t = np.clip(s, 0, 1)
        c = c - self.fleche * 4 * t * (1 - t) - self.creux * (b / self.large) ** 2
        l = np.maximum(self.w(t) * self.large - self.ep, .001)
        if self.plis[0]:                                         # plié en accordéon, comme du papier
            q = b / l * self.plis[1] / 2
            c = c - self.plis[0] * (np.abs(q - np.floor(q) - .5) * 4 - 1) * lisse(t, 0, .3)
        d1, d2, d3 = np.abs(b) - l, np.abs(c), np.maximum(-s, s - 1) * self.l
        return (np.sqrt(np.maximum(d1, 0) ** 2 + d2 ** 2 + np.maximum(d3, 0) ** 2) - self.ep) * (.5 if self.plis[0] else .82)


class Tour:
    """Pièce tournée autour d'un axe : `profil` = ((hauteur, rayon), …) ; cloches, perles, colliers."""
    def __init__(self, c, axe, profil):
        self.c, self.m, self.p = np.array(c, F), base(axe, (.3, .2, 1)), np.array(profil, F)
        h = self.p[:, 0]
        self.centres = (self.c + self.m[0] * (h.min() + h.max()) / 2)[None]
        self.rayons = np.array([math.hypot((h.max() - h.min()) / 2, self.p[:, 1].max())])

    def __call__(self, ids, x, y, z):
        u, v, w = x - self.c[0], y - self.c[1], z - self.c[2]
        h, b, c = (m[0] * u + m[1] * v + m[2] * w for m in self.m)
        r = np.interp(h, self.p[:, 0], self.p[:, 1]).astype(F)
        d1, d2 = (np.sqrt(b * b + c * c) - r) * .8, np.maximum(self.p[0, 0] - h, h - self.p[-1, 0])
        return np.minimum(np.maximum(d1, d2), 0) + np.sqrt(np.maximum(d1, 0) ** 2 + np.maximum(d2, 0) ** 2)


class Rideau:
    """Un voile qui pend : rayon et dérive selon la hauteur, plis en rond, ourlet qui ondule."""
    def __init__(self, c, long_, rayon, derive, plis, ep=.02):
        self.c, self.l, self.rayon, self.derive, self.plis, self.ep = np.array(c, F), long_, rayon, derive, plis, ep
        self.centres = (self.c + np.array((derive(.5), -long_ / 2, 0), F))[None]
        self.rayons = np.array([math.hypot(long_ * .62, max(rayon(t) for t in np.linspace(0, 1, 9)) * 1.45) + .5 * abs(derive(1.) - derive(0.))])

    def __call__(self, ids, x, y, z):
        h = (self.c[1] - y) / self.l
        q = np.clip(h, 0, 1.12)
        u, w = x - self.c[0] - self.derive(q), z - self.c[2]
        rho, t = np.sqrt(u * u + w * w), np.arctan2(w, u)
        pli, bas = self.plis(q, t)
        d1 = np.abs(rho - self.rayon(q) * pli) * .42
        d2 = np.maximum(-h, h - bas) * self.l * .8
        return np.sqrt(d1 ** 2 + np.maximum(d2, 0) ** 2) - self.ep


class Bloc:
    """Une pierre taillée à grands pans."""
    def __init__(self, c, r, graine=1, pans=17):
        a = np.random.default_rng(graine)
        self.c, self.r = np.array(c, F), np.array(r, F)
        i = np.arange(pans) + .5
        t, y = i * 2.399963 + a.uniform(0, 6), 1 - 2 * i / pans
        n = np.stack([np.cos(t) * np.sqrt(1 - y * y), y, np.sin(t) * np.sqrt(1 - y * y)], 1) + a.normal(0, .16, (pans, 3))
        self.n, self.h = unit(n), a.uniform(.70, .98, pans)
        self.centres, self.rayons = self.c[None], np.array([self.r.max() * 1.35])

    def __call__(self, ids, x, y, z):
        u, v, w = (x - self.c[0]) / self.r[0], (y - self.c[1]) / self.r[1], (z - self.c[2]) / self.r[2]
        d = None
        for (a, b, c), h in zip(self.n, self.h):
            e = a * u + b * v + c * w - h
            d = e if d is None else np.maximum(d, e)
        return d * self.r.min() * .8


class Groupe:
    """Formes qui se fondent entre elles, avec leur couleur, leur poil et leur relief.

    peau    (x, y, z, n, teinte) -> teinte, ou (teinte, lueur) ; motifs peints dans le repère de l'animal
    relief  (x, y, z) -> hauteur ajoutée à la forme, au plus `amp`
    pivot   Pivot qui tourne tout le groupe ; peau, relief et poil restent dans son repère d'avant
    poil    (sens, longueur, densité) ou (fonction du lieu, longueur, densité) ; mèches peintes dans ce sens
    """
    def __init__(self, teinte, k=.12, peau=None, relief=None, amp=0., poil=None, brille=.12, taille=(1., .35, .25), mat=False, pivot=None):
        self.teinte, self.k, self.peau, self.relief, self.amp, self.poil, self.brille = rgb(teinte), k, peau, relief, amp, poil, brille
        self.taille, self.mat, self.pivot, self.formes = unit(taille), mat, pivot, []

    def _pose(self, faire, miroir, teinte):
        c = self.teinte if teinte is None else rgb(teinte)
        self.formes.append((faire(1), c))
        if miroir:
            self.formes.append((faire(-1), c))
        return self

    def tube(self, pts, f=1., pas=.12, miroir=False, teinte=None):
        q = courbe(pts, pas)
        return self._pose(lambda s: Tube(q * np.array([1, 1, s, 1]), f), miroir, teinte)

    def oeuf(self, c, r, axe=(1, 0, 0), normale=(0, 0, 1), miroir=False, teinte=None):
        m = lambda v, s: (v[0], v[1], v[2] * s)
        return self._pose(lambda s: Oeuf(m(c, s), r, m(axe, s), m(normale, s)), miroir, teinte)

    def lame(self, a, b, large, ep=.03, normale=(0, 0, 1), forme="plume", fleche=0., creux=0., plis=(0., 0), miroir=False, teinte=None):
        m = lambda v, s: (v[0], v[1], v[2] * s)
        return self._pose(lambda s: Lame(m(a, s), m(b, s), large, ep, m(normale, s), forme, fleche, creux, plis), miroir, teinte)

    def rideau(self, *a, teinte=None):
        return self._pose(lambda s: Rideau(*a), False, teinte)

    def bloc(self, c, r, graine=1, teinte=None):
        return self._pose(lambda s: Bloc(c, r, graine), False, teinte)

    def tour(self, c, axe, profil, miroir=False, teinte=None):
        m = lambda v, s: (v[0], v[1], v[2] * s)
        return self._pose(lambda s: Tour(m(c, s), m(axe, s), profil), miroir, teinte)


class Modele:
    """Un animal : ses groupes, tourné de `cap` degrés vers nous, grandi et posé dans le cadre."""
    def __init__(self, cap=-24., taille=1., place=(0, 0, 0), roulis=0., tangage=0.):
        self.r, self.e, self.o = rotation(cap, roulis, tangage), taille, np.array(place, F)
        self.groupes, self.traits = [], []

    def trait(self, points, large, teinte, miroir=False, pivot=None, lot=None):
        """Un trait de pinceau fin, posé après l'encre : moustache, soie, barbe d'antenne. Ceux d'un `lot` (un lieu) se posent d'affilée."""
        for q in (1, -1) if miroir else (1,):
            p = np.array(points, F) * np.array((1, 1, q), F)
            self.traits.append((p if pivot is None else pivot.vers(p), large, rgb(teinte), lot))

    def groupe(self, *a, **k):
        self.groupes.append(Groupe(*a, **k))
        return self.groupes[-1]

    def monde(self, p):
        return (p @ self.r.T) * self.e + self.o

    def local(self, p):
        return ((p - self.o) @ self.r) / self.e

    def prete(self):
        """Table des pièces élémentaires, pour n'évaluer dans chaque carreau que celles qui le touchent."""
        c, r, qui = [], [], []
        for i, g in enumerate(self.groupes):
            for j, (f, _) in enumerate(g.formes):
                c.append(f.centres if g.pivot is None else g.pivot.vers(f.centres))
                r.append(f.rayons + g.k * .5 + g.amp)
                qui += [(i, j, k) for k in range(len(f.rayons))]
        self.centres, self.rayons, self.qui = self.monde(np.vstack(c).astype(F)), np.concatenate(r) * self.e, np.array(qui)

    def trie(self, ids):
        t = {}
        for i, j, k in self.qui[ids]:
            t.setdefault(i, {}).setdefault(j, []).append(k)
        return t

    def champ(self, t, x0, y0, z0, detail=False):
        """Distance au modèle ; avec `detail`, le groupe touché et sa teinte fondue."""
        best = gid = None
        for i, formes in t.items():
            g, d, tous = self.groupes[i], None, []
            x, y, z = (x0, y0, z0) if g.pivot is None else g.pivot.depuis(np.stack([x0, y0, z0], -1)).T
            for j, ids in formes.items():
                e = g.formes[j][0](ids, x, y, z)
                tous.append((j, e))
                d = e if d is None else smin(d, e, g.k)
            if g.relief:
                pres = d < g.amp * 2 + .1
                if pres.any():
                    d = d.copy()
                    d[pres] -= g.relief(x[pres], y[pres], z[pres])
            if detail:
                total, teinte = 1e-9, 0
                bas = np.min([e for _, e in tous], 0)
                for j, e in tous:
                    p = np.exp(-(e - bas) / max(.012, g.k * .45))
                    total, teinte = total + p, teinte + p[:, None] * g.formes[j][1]
                teinte = teinte / total[:, None]
                if best is None:
                    best, gid, coul = d, np.full(len(d), i), teinte
                else:
                    m = d < best
                    best, gid, coul = np.where(m, d, best), np.where(m, i, gid), np.where(m[:, None], teinte, coul)
            else:
                best = d if best is None else np.minimum(best, d)
        return (best, gid, coul) if detail else best


class Vue:
    """Caméra : de `o` vers `c`, `haut` en haut ; l'image couvre large × haut unités dans le plan de `c`."""
    def __init__(self, o, c, haut, large, hauteur, w, h):
        self.o, self.c = np.array(o, F), np.array(c, F)
        self.f = unit(self.c - self.o)
        self.d = float(np.linalg.norm(self.c - self.o))
        self.v = unit(np.asarray(haut, F) - self.f * (np.asarray(haut, F) @ self.f))
        self.u = np.cross(self.f, self.v)
        self.l, self.h, self.w_, self.h_ = large, hauteur, w, h

    def miroir(self, sol):
        """La même vue, vue dans l'eau."""
        q = object.__new__(Vue)
        q.__dict__.update(self.__dict__)
        q.o, q.c = self.o * [1, -1, 1] + [0, 2 * sol, 0], self.c * [1, -1, 1] + [0, 2 * sol, 0]
        q.u, q.v, q.f = (a * np.array([1, -1, 1], F) for a in (self.u, self.v, self.f))
        q.o, q.c = q.o.astype(F), q.c.astype(F)
        return q

    def plan(self, i, j):
        return ((i + .5) / self.w_ - .5) * self.l, (.5 - (j + .5) / self.h_) * self.h

    def rayon(self, i, j):
        x, y = self.plan(np.asarray(i, F), np.asarray(j, F))
        return unit((self.c - self.o) + x[..., None] * self.u + y[..., None] * self.v)

    def projete(self, p):
        q = p - self.o
        prof = q @ self.f
        return (q @ self.u) * self.d / prof, (q @ self.v) * self.d / prof, prof


def rendre(m, vue, detail=True, carreau=64):
    """Lancer de rayons par carreaux. Rend la profondeur et, avec `detail`, lieu, normale, groupe et teinte de chaque pixel."""
    w, h = vue.w_, vue.h_
    prof = np.full((h, w), np.inf, F)
    if detail:
        lieu, norm, gid, coul = np.zeros((h, w, 3), F), np.zeros((h, w, 3), F), np.full((h, w), -1, np.int16), np.zeros((h, w, 3), F)
    cx, cy, cz = vue.projete(m.centres)
    cr = m.rayons * vue.d / np.maximum(cz - m.rayons, .1) + 1.5 * vue.l / w
    e = m.e
    for j0 in range(0, h, carreau):
        for i0 in range(0, w, carreau):
            i1, j1 = min(w, i0 + carreau), min(h, j0 + carreau)
            x0, y1 = vue.plan(i0 - .5, j0 - .5)
            x1, y0 = vue.plan(i1 - .5, j1 - .5)
            ids = np.where(np.hypot(cx - np.clip(cx, x0, x1), cy - np.clip(cy, y0, y1)) < cr)[0]
            if not len(ids):
                continue
            t = m.trie(ids)
            jj, ii = np.mgrid[j0:j1, i0:i1]
            ii, jj = ii.ravel(), jj.ravel()
            d = vue.rayon(ii, jj)
            o, dl = m.local(vue.o[None])[0], (d @ m.r)                                  # le pas se compte en unités de l'animal
            s = np.full(len(ii), float((cz - m.rayons)[ids].min() * .995 / e), F)
            fin = float((np.hypot(np.hypot(cx, cy), cz) + m.rayons)[ids].max() * 1.02 / e)
            vif, touche = np.arange(len(ii)), np.zeros(len(ii), bool)
            for _ in range(90):
                p = o + dl[vif] * s[vif, None]
                q = m.champ(t, p[:, 0], p[:, 1], p[:, 2])
                s[vif] += q * .9
                ici = q < .0025
                touche[vif[ici]] = True
                vif = vif[~ici & (s[vif] < fin)]
                if not len(vif):
                    break
            k = np.where(touche)[0]
            if not len(k):
                continue
            jk, ik = jj[k], ii[k]
            p = o + dl[k] * s[k, None]
            prof[jk, ik] = s[k] * e * (d[k] @ vue.f)
            if detail:
                _, g, c = m.champ(t, p[:, 0], p[:, 1], p[:, 2], True)
                n, eps = 0, .006
                for a in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
                    a = np.array(a, F)
                    n = n + a * m.champ(t, *(p + a * eps).T)[:, None]
                lieu[jk, ik], norm[jk, ik], gid[jk, ik], coul[jk, ik] = p, unit(n) @ m.r.T, g, c
    return dict(prof=prof, lieu=lieu, norm=norm, gid=gid, teinte=coul) if detail else prof


# ================================================================ Peinture de l'animal
CIEL = Vue((0, -.35, RECUL), (0, 0, 0), (0, 1, 0), LARGE / UNITE, HAUT / UNITE, LARGE, HAUT)


def vue_de(w, h, vue=CIEL):
    q = object.__new__(Vue)
    q.__dict__.update(vue.__dict__)
    q.w_, q.h_ = w, h
    return q


class Jour:
    """Carte d'ombre : la profondeur vue de la lumière, lue avec un bord adouci."""
    def __init__(self, m, sens, n=560, doux=.05):
        lo, hi = (m.centres - m.rayons[:, None]).min(0), (m.centres + m.rayons[:, None]).max(0)
        c = (lo + hi) / 2
        cote = float(np.linalg.norm(hi - lo)) * 1.02
        self.vue = Vue(c + np.asarray(sens, F) * 300, c, (0, 1, 0) if abs(sens[1]) < .95 else (0, 0, -1), cote, cote, n, n)
        self.prof, self.n, self.doux = rendre(m, self.vue, False), n, doux

    def __call__(self, p, marge=.035):
        x, y, z = self.vue.projete(p)
        total = 0
        for a in range(12):                                  # disque de douze prises
            r, t = self.doux * math.sqrt((a + .5) / 12), a * 2.399963
            i = np.clip(((x + r * math.cos(t)) / self.vue.l + .5) * self.n, 0, self.n - 1).astype(int)
            j = np.clip((.5 - (y + r * math.sin(t)) / self.vue.h) * self.n, 0, self.n - 1).astype(int)
            total = total + (self.prof[j, i] > z - marge)
        return (total / 12).astype(F)


def teinter(c, t, ombre=(.40, .46, .74), jour=(1., .95, .84)):
    """Une teinte dans la lumière `t` : l'ombre tire vers la nuit, la pleine lumière vers l'or pâle."""
    nuit = c * np.array(ombre, F) * .46 + np.array((.012, .022, .042), F)
    clair = np.clip(mele(c * 1.14, np.array(jour, F), .15), 0, 1)
    t = t[..., None]
    return np.where(t < .5, mele(nuit, c * .90, lisse(t[..., 0], -.04, .54)), mele(c * .90, clair, lisse(t[..., 0], .46, 1.02)))


def eclairer(m, g, jour, decor, tailles=True):
    """Couleur peinte de chaque pixel de l'animal, et sa lueur propre."""
    vu = g["gid"] >= 0
    n, p, c = g["norm"][vu], g["lieu"][vu], g["teinte"][vu].copy()
    gid = g["gid"][vu]
    lueur, brille, mat = np.zeros_like(c), np.zeros(len(c), F), np.zeros(len(c), bool)
    nl = n @ m.r
    axe = np.zeros_like(c)
    for i, gr in enumerate(m.groupes):
        k = gid == i
        if not k.any():
            continue
        brille[k], mat[k], axe[k] = gr.brille, gr.mat, gr.taille
        if gr.peau:
            q = gr.peau(*p[k].T, nl[k], c[k]) if gr.pivot is None else gr.peau(*gr.pivot.depuis(p[k]).T, nl[k] @ gr.pivot.r, c[k])
            if isinstance(q, tuple):
                c[k], lueur[k] = q
            else:
                c[k] = q
    monde = m.monde(p)
    oeil = unit(CIEL.o - monde)
    kd = np.clip(n @ LUMIERE, 0, 1)
    face = np.clip(n @ unit(np.array((.62, .12, .78), F)), 0, 1) ** 1.5              # un jour doux de face : les têtes regardent à droite
    ombre = jour(monde + n * .03)
    # Creux : la profondeur lissée dit ce qui est en retrait de son voisinage.
    prof = g["prof"]
    h, w = prof.shape
    e = w / (LARGE / UNITE)
    fond = np.where(vu, prof, 0).astype(F)
    creux = np.zeros_like(fond)
    for s, f in ((.05, .5), (.14, .8), (.42, .7)):
        a = flou(vu.astype(F), s * e)
        creux += np.clip((fond - flou(fond, s * e) / np.maximum(a, .02)) / (s * 1.6), -.35, 1) * f
    creux = creux[vu]
    ciel = .5 + .5 * n[:, 1]
    t = (.08 + .27 * ciel + .20 * face) * (1 - .75 * np.clip(creux, 0, 1)) + .72 * kd * (.12 + .88 * ombre) * (1 - .40 * np.clip(creux, 0, 1)) + .10 * np.clip(-creux, 0, 1)
    t = t + .035 * np.sin(t * 2 * np.pi * 4.)                                  # le passage du pinceau : des tons qui se posent par paliers
    if tailles:
        # Tailles : les coupes de l'animal par des plans parallèles, plus épaisses dans l'ombre.
        s = (p * axe).sum(1) * 15.5 * m.e
        ligne = np.abs(s - np.floor(s) - .5) * 2
        epais = np.clip(.80 - 1.25 * t, 0, .62)
        trait = lisse(ligne, 1 - epais - .16, 1 - epais + .16) * (epais > .02) * ~mat
        t = t - .15 * trait
        c = mele(c, c * .55, trait * .34)
    out = teinter(c, np.clip(t, 0, 1))
    bord = np.clip(1 - (n * oeil).sum(1), 0, 1)
    contre = unit(np.array((.80, .30, -.52), F))
    out += (bord ** 2.2 * np.clip(n @ contre + .15, 0, 1) * (1 - .5 * np.clip(creux, 0, 1)))[:, None] * rgb(decor.contre) * .95
    demi = unit(oeil + LUMIERE)
    ec = np.clip((n * demi).sum(1), 0, 1)
    out += ((ec ** 42 * .85 + ec ** 9 * .16) * brille * (.25 + .75 * ombre))[:, None] * np.array((1., .95, .82), F)
    out += lueur
    image = np.zeros((h, w, 3), F)
    image[vu] = np.clip(out, 0, 1.2)
    ton, eclat = np.zeros((h, w), F), np.zeros((h, w, 3), F)
    ton[vu], eclat[vu] = t, lueur
    return image, ton, eclat


def poils(m, g, image, ton, e, graine):
    """Mèches peintes par-dessus les volumes, dans le sens du poil ; elles débordent un peu la silhouette."""
    gid, prof = g["gid"], g["prof"]
    alea = np.random.default_rng(graine)
    im = Image.fromarray((np.clip(image, 0, 1) * 255).astype(np.uint8))
    al = Image.fromarray(((gid >= 0) * 255).astype(np.uint8))
    d1, d2 = ImageDraw.Draw(im), ImageDraw.Draw(al)
    traits = []
    for i, gr in enumerate(m.groupes):
        if not gr.poil:
            continue
        sens, long_, dense = gr.poil
        jj, ii = np.where(gid == i)
        if not len(jj):
            continue
        nb = int(len(jj) / e ** 2 * dense)
        k = alea.integers(0, len(jj), nb)
        j, i_ = jj[k], ii[k]
        p, n = g["lieu"][j, i_], g["norm"][j, i_]
        if gr.pivot is not None:
            p = gr.pivot.depuis(p)
        v = np.asarray(sens(*p.T) if callable(sens) else np.broadcast_to(np.array(sens, F), p.shape), F)
        v = unit(v) @ m.r.T if gr.pivot is None else unit(v) @ gr.pivot.r.T @ m.r.T
        v = v - n * (v * n).sum(1, keepdims=True) * .85
        dx, dy = v @ CIEL.u, -(v @ CIEL.v)
        q = np.hypot(dx, dy)
        traits.append((prof[j, i_], i_, j, dx, dy, q, long_ * m.e * e * (.55 + .8 * alea.random(nb)) * np.clip(q, .25, 1), image[j, i_], alea.random(nb), alea.random(nb)))
    if not traits:
        return image, (gid >= 0).astype(F)
    cols = [np.concatenate(c) for c in zip(*traits)]
    for t in np.argsort(-cols[0] + .05 * cols[8]):
        _, x, y, dx, dy, q, l, c, a, b = (c[t] for c in cols)
        if q < 1e-3 or l < 2:
            continue
        dx, dy = dx / q, dy / q
        w = max(.7, l * .075)
        cb = (b - .5) * l * .30
        mx, my = x + dx * l * .5 - dy * cb, y + dy * l * .5 + dx * cb
        fx, fy = x + dx * l, y + dy * l
        poly = [(x - dy * w * .5, y + dx * w * .5), (mx - dy * w, my + dx * w), (fx, fy), (mx + dy * w, my - dx * w), (x + dy * w * .5, y - dx * w * .5)]
        k = .74 + .52 * a
        coul = tuple(int(v) for v in np.clip(c * k * 255 + (10 if a > .8 else 0), 0, 255))
        d1.polygon(poly, fill=coul)
        d2.polygon(poly, fill=255)
    net = np.isin(gid, [i for i, gr in enumerate(m.groupes) if gr.mat])       # aucun poil ne passe sur un œil
    return np.where(net[..., None], image, np.asarray(im, F) / 255), np.asarray(al, F) / 255


def cerner(g, image, alpha, ton, e, m):
    """Cerne d'encre, plus gras dans l'ombre, et filet d'or sur les arêtes qui regardent la lumière."""
    prof, gid = g["prof"], g["gid"]
    vu = gid >= 0
    z = np.where(vu, prof, prof[vu].max() + 6).astype(F)
    n = g["norm"]
    def ecart(r):
        saut = np.zeros_like(z)
        pli = np.zeros_like(z)
        for dj, di in ((0, r), (0, -r), (r, 0), (-r, 0)):
            zz = np.roll(z, (dj, di), (0, 1))
            saut = np.maximum(saut, zz - z)
            pli = np.maximum(pli, np.where(np.isfinite(zz), 1 - (np.roll(n, (dj, di), (0, 1)) * n).sum(-1), 0) * vu * np.roll(vu, (dj, di), (0, 1)))
        return saut, pli
    r = max(1, int(round(.011 * e)))
    saut, pli = ecart(r)
    dehors = lisse(saut, .10, .22) * vu
    dedans = np.maximum(lisse(saut, .05, .13), lisse(pli, .45, 1.0) * .75) * vu
    fort = flou(np.maximum(dehors, dedans), .006 * e)
    jour = np.clip((n @ LUMIERE), 0, 1)
    encre = np.clip(fort * (1.12 - .55 * lisse(jour, .35, .8)), 0, 1)
    image = mele(image, rgb(ENCRE), encre * .86)
    # Filet d'or : le bord intérieur, une largeur plus loin, là où le jour frappe.
    r2 = max(2, int(round(.030 * e)))
    large, _ = ecart(r2)
    filet = np.clip(flou(lisse(large, .16, .3) * vu, .007 * e) - fort * 1.05, 0, 1) * lisse(jour, .45, .85) * lisse(ton, .45, .8)
    image = mele(image, rgb(OR[3]), np.clip(filet * 1.25, 0, 1) * .85)
    # Le cerne extérieur déborde l'animal : il le détache du fond.
    tour = np.clip(flou(alpha, .016 * e) * 2.3, 0, 1) * (1 - alpha)
    return image, tour


def traits_fins(m, g, image, alpha, e):
    """Pose les traits fins du plus loin au plus près ; ce qui passe derrière l'animal est caché."""
    if not m.traits:
        return image, alpha
    im, al = Image.fromarray((np.clip(image, 0, 1) * 255).astype(np.uint8)), Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8))
    d1, d2 = ImageDraw.Draw(im), ImageDraw.Draw(al)
    prof, (h, w) = g["prof"], g["prof"].shape
    lot = []
    for pts, large, c, ou in m.traits:
        q = m.monde(courbe(pts, .06).astype(F) if len(pts) > 2 else pts)
        x, y, z = CIEL.projete(q)
        x, y = (x / CIEL.l + .5) * w, (.5 - y / CIEL.h) * h
        i, j = np.clip(x, 0, w - 1).astype(int), np.clip(y, 0, h - 1).astype(int)
        lot.append((float(z.mean()) if ou is None else float(CIEL.projete(m.monde(np.array([ou], F)))[2][0]), x, y, prof[j, i] > z - .06, large * m.e * e, c))
    for _, x, y, vu, l, c in sorted(lot, key=lambda t: -t[0]):
        n = len(x)
        for k in range(n - 1):
            if vu[k] and vu[k + 1]:
                r = max(1, int(round(l * (1 - .7 * k / n))))
                q = [(x[k], y[k]), (x[k + 1], y[k + 1])]
                d1.line(q, fill=tuple(int(v * 255) for v in c), width=r)
                d2.line(q, fill=255, width=r)
    return np.asarray(im, F) / 255, np.asarray(al, F) / 255


# ================================================================ Le milieu
class Scene:
    """Ce que voit le décor : le plan de l'image (u, v), le sol (gx, gz), ses ombres et ses reflets."""
    def __init__(self, w, h, sol, m, jour, vue=CIEL):
        self.w, self.h, self.e, self.sol = w, h, w / (LARGE / UNITE), sol
        self.vue = vue_de(w, h, vue)
        jj, ii = np.mgrid[0:h, 0:w]
        self.u, self.v = (a.astype(F) for a in self.vue.plan(ii, jj))
        d = self.vue.rayon(ii, jj)
        pente = -d[..., 1]
        self.t = np.where(pente > 1e-4, (self.vue.o[1] - sol) / np.maximum(pente, 1e-4), 1e4).astype(F)
        self.par_terre = self.t < 400
        self.horizon = float(self.v[np.where(self.par_terre[:, w // 2])[0].min(), 0]) if self.par_terre.any() else -9.
        g = self.vue.o + d * np.minimum(self.t, 400)[..., None]
        self.gx, self.gz = g[..., 0], g[..., 2]
        self.loin = lisse(-self.gz, 2., 60.)                   # 0 à nos pieds, 1 à l'horizon
        self.c = np.zeros((h, w, 3), F)
        pres = self.par_terre & (np.abs(self.gx) < 9) & (self.gz > -9)
        self.ombre, self.contact = np.ones((h, w), F), np.zeros((h, w), F)
        if pres.any():
            self.ombre[pres] = jour(g[pres], .02)
            dessous = Jour(m, (0, -1, 0), 220, .01)            # l'animal vu du sol : sa hauteur fait la force du contact
            x, y, z = dessous.vue.projete(g[pres])
            i, j = (np.clip((a / dessous.vue.l + .5) * 220, 0, 219).astype(int) for a in (x, -y))
            haut = np.clip(dessous.prof - (dessous.vue.d - (dessous.vue.c[1] - sol)), 0, 9)
            champ = flou(np.where(np.isfinite(dessous.prof), np.exp(-haut / .22), 0).astype(F), 3.)
            self.contact[pres] = champ[j, i]
        self.ombre = flou(self.ombre, .02 * self.e)

    # -------- outils de peintre
    def fond(self, *tons):
        """Dégradé vertical : ((v, teinte), …) de bas en haut."""
        v = [a for a, _ in tons]
        c = np.stack([rgb(b) for _, b in tons])
        self.c = np.stack([np.interp(self.v, v, c[:, i]) for i in range(3)], -1).astype(F)
    def poser(self, teinte, alpha):
        self.c = mele(self.c, rgb(teinte) if not isinstance(teinte, np.ndarray) else teinte, np.clip(alpha, 0, 1))
    def eclairer(self, teinte, force):
        self.c = self.c + (1 - np.clip(self.c, 0, 1)) * rgb(teinte) * np.asarray(force, F)[..., None]
    def forme(self, points, doux=0.):
        """Masque d'un contour donné en unités de l'image."""
        im = Image.new("L", (self.w * 2, self.h * 2), 0)
        ImageDraw.Draw(im).polygon([((x / 8 + .5) * self.w * 2, (.5 - y / 6) * self.h * 2) for x, y in points], fill=255)
        a = np.asarray(im.resize((self.w, self.h), Image.BOX), F) / 255
        return flou(a, doux * self.e)
    def ligne(self, points, large, doux=0.):
        im = Image.new("L", (self.w * 2, self.h * 2), 0)
        q = [((x / 8 + .5) * self.w * 2, (.5 - y / 6) * self.h * 2) for x, y in points]
        ImageDraw.Draw(im).line(q, fill=255, width=max(1, int(round(large * 2 * self.e))), joint="curve")
        return flou(np.asarray(im.resize((self.w, self.h), Image.BOX), F) / 255, doux * self.e)
    def crete(self, bas, haut, pas, graine, rude=.5, octaves=5):
        """Masque d'une crête : tout ce qui est sous une ligne de relief entre `bas` et `haut`."""
        y = bas + (haut - bas) * nuage(self.u[0] / pas + graine * 7.7, self.u[0] * 0 + graine, octaves, graine, rude)
        return lisse(y[None, :] - self.v, 0, 1.6 / self.e)
    def astre(self, x, y, r, teinte, halo=1.2, force=1.):
        d = np.hypot(self.u - x, self.v - y)
        self.eclairer(teinte, np.exp(-np.clip(d - r, 0, 9) / halo) * .75 * force)
        self.poser(mele(rgb(teinte), np.ones(3, F), .6), lisse(d, r + 1.2 / self.e, r - 1.2 / self.e) * force)
    def etoiles(self, n, graine, ymin=-3., teinte="#fff4d8", gros=.03):
        a = np.random.default_rng(graine)
        for _ in range(n):
            x, y, r, f = a.uniform(-4, 4), a.uniform(ymin, 3), gros * a.uniform(.3, 1) ** 2, a.uniform(.4, 1)
            i, j, k = int((x / 8 + .5) * self.w), int((.5 - y / 6) * self.h), int(max(4, r * 9 * self.e))
            s = np.s_[max(0, j - k):j + k, max(0, i - k):i + k]
            dx, dy = np.abs(self.u[s] - x), np.abs(self.v[s] - y)
            croix = np.exp(-(dx * dy) / (r * r * .10) - (dx + dy) / (r * 2.4))
            self.c[s] = self.c[s] + (1 - np.clip(self.c[s], 0, 1)) * rgb(teinte) * np.clip(croix * f, 0, 1)[..., None]


def terre(s, proche, loin, pas=1.6, rude=.35, graine=1, brume=None):
    """Un sol en perspective : teinte de près et de loin, grain, ombre portée et contact des pattes."""
    n = nuage(s.gx * pas, s.gz * pas * .8, 5, graine) * (1 - s.loin) + .5 * s.loin
    c = mele(rgb(proche), rgb(loin), lisse(-s.gz, -8, 26)) * (1 - rude * .5 + rude * (n * 2 - .5))[..., None]
    c = mele(c * np.array((.36, .42, .62), F), c, .25 + .75 * s.ombre) * (1 - .62 * s.contact)[..., None]
    if brume:
        c = mele(c, rgb(brume), s.loin * .9)
    s.poser(c.astype(F), s.par_terre * lisse(s.horizon - s.v, -.01, .02))
    return n


def onde(s, surface, profond, reflet=.62, pas=1., vague=.10, ecume=None, graine=3):
    """Une eau en perspective : le ciel, des rides couchées, l'image de l'animal et l'ombre de ses pattes."""
    pres = 1 - s.loin
    r = nuage(s.gx * 1.1 * pas, s.gz * 3.2 * pas, 4, graine) - .5
    ride = np.sin((s.gz * 5.2 + r * 7 + .5 * np.sin(s.gx * 1.3)) * pas) * pres
    c = mele(rgb(profond), rgb(surface), lisse(-s.gz, -9, 24) * .8 + .2 * lisse(ride, -.6, 1))
    c = c * (1 - .45 * s.contact)[..., None]
    dx = ((ride * vague + r * vague * 1.6) * s.e).astype(int)
    jj, ii = np.mgrid[0:s.h, 0:s.w]
    ii = np.clip(ii + dx, 0, s.w - 1)
    a = s.masque_reflet[jj, ii] * reflet
    c = mele(c, s.reflet[jj, ii] * .72 + rgb(surface) * .12, a)
    eclat = lisse(ride + r * 1.4, .92, 1.25) * pres
    c = c + (1 - c) * (eclat * .55)[..., None] * rgb(ecume or "#ffffff")
    s.poser(np.clip(c, 0, 1).astype(F), s.par_terre * lisse(s.horizon - s.v, -.01, .02))
    return ride


def medaillon(s, r=2.52, y0=.06):
    """Le décor s'éclaire dans le cercle ; autour, il plonge dans la laque de nuit, sous des tailles d'or."""
    d = np.hypot(s.u, s.v - y0)
    px = 1 / s.e
    hors = lisse(d, r, r + 2 * px)
    gris = (s.c * np.array((.3, .55, .15), F)).sum(-1, keepdims=True)
    laque = mele(rgb("#04121b"), rgb("#0b2a35"), lisse(s.v, 3.4, -3.2)) + (s.c * .5 + gris * .5) * .15
    # Houle gravée : des arcs qui se chevauchent, comme les vagues de l'emblème d'Oréa.
    pas, trait, pris = .62, np.zeros_like(d), np.zeros_like(d, bool)
    rang = np.floor((s.v + 3) / (pas * .25))
    for k in range(-1, 4):                                       # l'écaille du dessous est devant
        ry = rang + 1 - k
        cx = (np.floor(s.u / pas - .5 * (ry % 2)) + .5 * (ry % 2) + .5) * pas
        q = np.hypot(s.u - cx, s.v + 3 - (ry - 1) * pas * .25) / (pas * .5)
        ici = ~pris & (q < 1) & (s.v + 3 > (ry - 1) * pas * .25)
        for a_ in (.96, .72, .48):
            trait = np.where(ici, np.maximum(trait, np.exp(-((q - a_) * pas * .5 * s.e / .8) ** 2)), trait)
        pris |= ici
    laque = laque + trait[..., None] * rgb(OR[2]) * (.15 * lisse(d, r + .1, r + 1.5) * lisse(s.v, 2.6, -2.2))[..., None]
    s.c = mele(s.c, laque, hors)
    s.c = s.c * (1 - .32 * np.exp(-np.clip(r - d, 0, 9) / .20) * (1 - hors))[..., None]      # la moulure porte ombre sur le tableau
    s.c = s.c * (1 - .5 * hors * np.exp(-np.clip(d - r - .22, 0, 9) / .12))[..., None]
    a = np.arctan2(s.v - y0, s.u)
    jour = .5 + .5 * np.cos(a - math.radians(130))
    def jonc(rr, ep, force=1.):
        q = (d - rr) / ep                                        # -1 dedans, 1 dehors : un tore vu de face
        masque = lisse(np.abs(q), 1 + px / ep, 1 - px / ep)
        ton = np.clip(.44 + .50 * (q * (jour * 2 - 1)) + .16 * jour + .22 * np.exp(-((q - .45 * (jour * 2 - 1)) / .22) ** 2) * (.4 + .6 * jour), 0, 1)
        c = np.stack([np.interp(ton, (0, .28, .55, .82, 1), [o[i] / 255 for o in OR]) for i in range(3)], -1).astype(F)
        s.c = mele(s.c, c, masque * force)
    jonc(r + .04, .052)
    jonc(r + .215, .020)
    k = a / (2 * np.pi) * 96
    cran = lisse(np.abs(k - np.round(k)) / 96 * 2 * np.pi * d, .011 + px * .5, .011 - px * .5) * lisse(np.abs(d - r - .145), .035 + px, .035)
    s.poser(OR[1], cran * .9)
    for q in range(8):                                           # losanges aux points cardinaux
        t = math.radians(45 * q)
        x, y = (r + .125) * math.cos(t), y0 + (r + .125) * math.sin(t)
        x_, y_ = (s.u - x) * math.cos(t) + (s.v - y) * math.sin(t), -(s.u - x) * math.sin(t) + (s.v - y) * math.cos(t)
        l = .15 if q % 2 == 0 else .085
        f = np.abs(x_) / l + np.abs(y_) / (l * .62)
        s.poser(ENCRE, lisse(f, 1.34, 1.18) * .8)
        pan = np.where((s.u - x) * -.6 + (s.v - y) * .8 > 0, 1., 0.)
        s.poser(mele(rgb(OR[1]), rgb(OR[3]), pan), lisse(f, 1 + px / l, 1 - px / l))


DECORS, ANIMAUX = {}, {}


def animal(nom, **reglages):
    """Inscrit une recette : une fonction qui rend le modèle ; `reglages` : sol, contre, teinte des contours…"""
    def poser(f):
        ANIMAUX[nom] = (f, reglages)
        return f
    return poser


def decor(nom):
    def poser(f):
        DECORS[nom] = f
        return f
    return poser


class Reglages:
    """sol : hauteur du sol ; contre : contre-jour ; eau : l'animal s'y reflète ; estompe : (x, y, z) -> part visible ; devant : premier plan."""
    sol, contre, eau, estompe, devant = -2.05, "#7fd8c8", 0., None, None
    def __init__(self, **k):
        self.__dict__.update(k)


def peindre(nom, echelle=1., sur=2):
    faire, k = ANIMAUX[nom]
    r = Reglages(**k)
    m = faire()
    m.prete()
    w, h = int(LARGE * echelle), int(HAUT * echelle)
    W, H = w * sur, h * sur
    e = W / (LARGE / UNITE)
    jour = Jour(m, LUMIERE, int(300 + 300 * echelle))
    g = rendre(m, vue_de(W, H))
    image, ton, eclat = eclairer(m, g, jour, r)
    image, alpha = poils(m, g, image, ton, e, sum(map(ord, nom)))
    image, tour = cerner(g, image, alpha, ton, e, m)
    image, alpha = traits_fins(m, g, image, alpha, e)
    if r.estompe:
        q = r.estompe(*np.moveaxis(g["lieu"], -1, 0)) * (g["gid"] >= 0)
        q = flou(q.astype(F), .02 * e) / np.maximum(flou((g["gid"] >= 0).astype(F), .02 * e), .05)
        alpha, tour = alpha * np.clip(q, 0, 1), tour * np.clip(q, 0, 1)
    s = Scene(w, h, r.sol, m, jour)
    if r.eau:                                                   # l'image renversée de l'animal, pour l'eau et l'ambre
        gm = rendre(m, vue_de(w, h).miroir(r.sol))
        im, _, _ = eclairer(m, gm, jour, r, False)
        s.reflet, s.masque_reflet = im, (gm["gid"] >= 0).astype(F)
    DECORS[nom](s)
    medaillon(s)
    reduit = lambda c: c.reshape(h, sur, w, sur, -1).mean((1, 3))
    a, t = reduit(alpha)[..., 0], reduit(tour)[..., 0]
    c = reduit(image * alpha[..., None])
    aura = flou(a, .16 * s.e) * (1 - a)
    fond = s.c * (1 - .42 * aura)[..., None]
    fond = mele(fond, rgb(ENCRE), t * .85)
    c = c + fond * (1 - a)[..., None]
    l = reduit(eclat)
    if l.max() > .02:                                           # ce qui luit déborde
        for rayon, force in ((.05, .5), (.18, .45), (.5, .30)):
            c = c + np.stack([flou(l[..., i], rayon * s.e) for i in range(3)], -1) * force
    if r.devant:
        s.c = np.clip(c, 0, 1)
        r.devant(s)
        c = s.c
    v = np.hypot(s.u / 4, s.v / 3)
    c = c * (1 - .30 * lisse(v, .75, 1.35))[..., None]
    grain = np.random.default_rng(5).normal(0, 1, (h, w)).astype(F)
    c = c + flou(grain, .7)[..., None] * .012
    return Image.fromarray((np.clip(c, 0, 1) * 255 + .5).astype(np.uint8), "RGB")


# ================================================================ Les seize familles
def tente(s, x, y, l, h, toile, ombre, lueur=None):
    """Une tente de caravane au loin : deux pans, un mât, un fanion."""
    s.poser(ombre, s.forme([(x - l, y), (x - l * .16, y + h), (x + l * .1, y + h * .98), (x + l * .22, y)]))
    s.poser(toile, s.forme([(x - l, y), (x - l * .16, y + h), (x - l * .10, y)]))
    s.poser(ombre, s.forme([(x + l * .1, y + h * .98), (x + l, y), (x + l * .22, y)]) * .8)
    s.poser(ENCRE, s.ligne([(x - l * .13, y + h * .9), (x - l * .13, y + h * 1.35)], .012) * .8)
    s.poser("#c4503c", s.forme([(x - l * .13, y + h * 1.34), (x + l * .22, y + h * 1.25), (x - l * .13, y + h * 1.14)]))
    if lueur:
        s.poser(lueur, s.forme([(x - l * .02, y), (x + l * .07, y + h * .52), (x + l * .18, y)]))
        s.eclairer(lueur, np.exp(-np.hypot(s.u - x - l * .08, (s.v - y - h * .15) * 1.3) / .28) * .8)


@decor("caravan_beast")
def halte(s):
    s.fond((-3, "#8a5a3c"), (-.4, "#f3bd80"), (.4, "#eec896"), (1.4, "#a9b9a8"), (2.8, "#3f7378"))
    n = nuage(s.u * .5 + 3, s.v * 2.2, 5, 4)
    s.poser("#ffe6bc", lisse(n, .52, .74) * lisse(s.v, .2, 1.4) * .45)
    s.astre(1.35, .55, .30, "#ffdf9a", .8, .9)
    s.poser("#a98f86", s.crete(-.1, 1.7, 1.3, 2) * .75)
    s.poser("#8d6a5c", s.crete(-.5, .75, .9, 5) * .8)
    s.eclairer("#ffca86", np.exp(-np.abs(s.v + .35) / .25) * .5)
    terre(s, "#c08a55", "#e0ac74", 1.3, .4, 2, "#f0bf88")
    for x, y, l in ((-1.95, -.44, .46), (-1.15, -.46, .30), (2.0, -.50, .40)):
        tente(s, x, y, l, l * 1.05, "#f0d9ab", "#97593c", "#ffd27a")


@animal("caravan_beast", contre="#ffcf94")
def bete_de_caravane():
    m = Modele(cap=-26, taille=.86, place=(-.22, .02, 0))
    laine = m.groupe("#c3a06a", k=.34, poil=(lambda x, y, z: np.stack([-.35 - .1 * x, np.full_like(x, -1.), z * .1], -1), .34, 260), brille=.04,
                     peau=lambda x, y, z, n, c: mele(c, rgb("#7d5836"), lisse(y, .5, -1.0) * .55))
    laine.tube([(-2.05, .25, 0, .80), (-1.25, .38, 0, 1.02), (-.2, .42, 0, 1.08), (.85, .22, 0, .98), (1.5, .12, 0, .78)], f=.86)
    laine.oeuf((-.45, 1.30, 0), (.92, .92, .58))
    laine.tube([(1.45, .10, 0, .72), (2.05, .00, 0, .56), (2.45, .48, 0, .44), (2.62, 1.05, 0, .38)], f=.85)
    laine.oeuf((2.66, 1.62, 0), (.36, .34, .34))
    tour = Pivot((2.6, 1.3, 0), -22)
    tete = m.groupe("#d9bd88", k=.10, pivot=tour, poil=((-1, -.25, 0), .11, 420), brille=.10,
                    peau=lambda x, y, z, n, c: mele(mele(c, rgb("#6b4b33"), lisse(x, 3.28, 3.62) * .75), rgb("#20140e"), lisse(np.hypot((x - 3.60) * 1., (y - 1.13) * 1.6), .055, .03) * (np.abs(z) > .05)))
    tete.tube([(2.70, 1.42, 0, .32), (3.05, 1.30, 0, .275), (3.40, 1.12, 0, .235), (3.52, 1.04, 0, .225)], f=.84)
    tete.tube([(2.86, 1.12, 0, .20), (3.44, .84, 0, .13)], f=.8)
    tete.lame((2.50, 1.55, .26), (2.02, 1.50, .74), .17, .035, (.3, .9, .4), "oreille", creux=.08, miroir=True)
    corne = m.groupe("#5b4636", k=.03, brille=.5, taille=(1, .2, .6), pivot=tour)
    corne.tube([(2.62, 1.82, .18, .11), (2.52, 2.08, .36, .095), (2.70, 2.34, .50, .065), (2.98, 2.36, .54, .02)], miroir=True)
    for x, z, dx in ((1.35, .52, .06), (-1.75, .52, -.08)):
        p = m.groupe("#9a7448", k=.12, poil=((0, -1, 0), .16, 260))
        p.tube([(x, -.1, z, .42), (x + dx, -.85, z, .27), (x + dx * .3, -1.45, z, .19), (x + dx * .6, -1.98, z, .20)], miroir=True)
        p.oeuf((x + .06, -2.18, z), (.31, .17, .27), miroir=True, teinte="#4a3a2e")
    franges = m.groupe("#b88d56", k=.05, poil=((0, -1, 0), .26, 380), peau=lambda x, y, z, n, c: mele(c, rgb("#7a4a2c"), lisse(y, -.7, -1.5) * .6))
    noeuds = m.groupe("#b03c2a", k=.02, brille=.4, mat=True)
    a = np.random.default_rng(4)
    for i in range(13):
        x = -2.35 + i * .335
        haut, bas = -.12 + .1 * math.sin(i * 1.7), -1.42 + .22 * a.random() - .15 * math.sin(i / 12 * math.pi)
        z = .86 - .10 * abs(i - 6) / 6
        franges.tube([(x, haut + .25, z - .06, .13), (x - .02, (haut + bas) / 2, z + .07, .15), (x - .04, bas + .34, z + .06, .075), (x - .05, bas + .14, z + .06, .13), (x - .08, bas, z + .05, .02)], miroir=True)
        noeuds.tour((x - .04, bas + .37, z + .06), (0, -1, 0), ((-.06, .06), (-.05, .125), (.05, .125), (.06, .06)), miroir=True)
    for i in range(6):
        t = i / 5
        x, y = 1.62 + .95 * t, -.55 + .62 * t ** 2
        franges.tube([(x, y + .3, .38 - .1 * t, .12), (x, y - .12, .46 - .1 * t, .13), (x - .02, y - .36, .44 - .1 * t, .06), (x - .02, y - .62, .42 - .1 * t, .02)], miroir=True)
    queue = m.groupe("#a47f4d", k=.06, poil=((-.2, -1, 0), .22, 300))
    queue.tube([(-2.72, .55, 0, .13), (-3.02, .15, .05, .09), (-3.08, -.45, .08, .10), (-3.10, -.85, .08, .17), (-3.12, -1.2, .08, .03)])
    regard(m, (2.975, 1.47, .235), .080, sens=(.62, .08, .78), pivot=tour)
    return m


def regard(m, c, r, iris="#d98a2b", sens=(.35, .1, .93), fente=0., pivot=None):
    """Un œil : le globe sombre, l'iris, la pupille et l'éclat, peints sur une bille qui dépasse à peine."""
    c, s = np.array(c, F), unit(np.array(sens, F))
    def peau(x, y, z, n, teinte):
        face = np.stack([np.full_like(z, s[0]), np.full_like(z, s[1]), s[2] * np.sign(z)], -1)
        q = np.arccos(np.clip((n * face).sum(1), -1, 1))
        large = q * (1 + fente * np.abs(n[:, 0]))
        t = mele(rgb("#120c0a"), rgb(iris), lisse(q, 1.02, .90))
        t = mele(t, rgb("#0a0606"), lisse(large, .50, .42))
        o = np.array((-.45, .55, 0), F) * .55
        eclat = np.arccos(np.clip((n * unit(face + o)).sum(1), -1, 1))
        l = lisse(eclat, .26, .16)
        return mele(t, np.ones(3, F), l), l[:, None] * np.ones(3, F) * .5
    g = m.groupe("#120c0a", k=.0, brille=.9, mat=True, peau=peau, pivot=pivot)
    g.oeuf(c, (r, r, r * .8), miroir=True)


# ---------------------------------------------------------------- Sylvarque
def rameau(bois, feuilles, p, d, l, r, n, a, bourgeon, dense=2):
    """Une branche qui se divise ; des feuilles et des bourgeons au bout."""
    p, d = np.array(p, float), np.array(d, float) / np.linalg.norm(d)
    q = p + d * l * .5 + a.normal(0, .06, 3) * l
    f = p + d * l + np.array((0, .10, 0)) * l
    bois.tube([(*p, r), (*q, r * .82), (*f, r * .62)], pas=.2)
    if n:
        for s in (-1, 1):
            e = np.cross(d, a.normal(0, 1, 3) * .35 + np.array((0, 0, 1)))
            rameau(bois, feuilles, f, d + e * s * .75 + a.normal(0, .22, 3) + np.array((0, .22, 0)), l * a.uniform(.62, .82), r * .62, n - 1, a, bourgeon, dense)
        return
    bourgeon.oeuf(f, (.075, .05, .05), d)
    for _ in range(dense):
        v = d * .5 + a.normal(0, .8, 3)
        v /= np.linalg.norm(v)
        b = q + (f - q) * a.random()
        feuilles.lame(b, b + v * a.uniform(.24, .38), .105, .012, a.normal(0, .6, 3) + np.array((0, .4, 1)), "feuille", fleche=.03, creux=-.03,
                      teinte=a.choice(["#7fa04a", "#93b257", "#5f8a42", "#b4c667"]))


@decor("sylvarque")
def clairiere(s):
    s.fond((-3, "#24331f"), (-.4, "#a9c98a"), (.7, "#dcecb0"), (1.8, "#8fbf90"), (3, "#2d6a58"))
    s.eclairer("#fff6c4", np.exp(-np.hypot(s.u + .9, s.v - 1.0) / 1.0) * .9)
    a = np.random.default_rng(8)
    for rang, (t, k, y) in enumerate((("#9fc48f", 9, -.25), ("#6c9a74", 7, -.45), ("#3c6b55", 5, -.75))):
        m = s.crete(-.6 - rang * .1, .1 - rang * .12, .5, 3 + rang) * .8
        for i in range(k):
            x, l = a.uniform(-2.9, 2.9), (.05 + .05 * rang) * a.uniform(.7, 1.4)
            if rang == 2 and abs(x) < 1.5:
                x = math.copysign(abs(x) + 1.2, x)
            y1 = a.uniform(-.1, .1)
            m = np.maximum(m, s.forme([(x - l * 1.6, y), (x - l, y + .5), (x - l * .8 + y1, 3.2), (x + l * .8 + y1, 3.2), (x + l, y + .5), (x + l * 1.8, y)], .004))
        s.poser(t, m * (.6 + .15 * rang))
        haut = lisse(nuage(s.u * 1.4 + rang * 3, s.v * 1.4, 5, 20 + rang) + (s.v - 1.9 - .25 * rang) * .35, .50, .60)
        s.poser(mele(rgb(t), rgb("#d9e88e"), .25), haut * (.45 + .1 * rang))
    for k in range(4):                                          # rais de lumière
        x = -2.4 + k * .75
        s.eclairer("#fff3b8", s.forme([(x, 3), (x + .28, 3), (x + 1.7 + k * .1, -1.6), (x + 1.0, -1.6)], .06) * .20)
    terre(s, "#4d6b35", "#9cbf78", 2.2, .7, 6, "#a9c98a")
    for _ in range(90):
        x, y = a.uniform(-3, 3), -2.9 + a.random() ** 1.6 * 1.9
        h = .10 * (1.6 + (-y - 1) * .7)
        s.poser(mele(rgb("#7d9c49"), rgb("#33502c"), a.random()), s.ligne([(x, y), (x + a.normal(0, .05), y + h)], .012) * .8)


@animal("sylvarque", contre="#d9f7a0")
def sylvarque():
    m = Modele(cap=-28, taille=.80, place=(-.30, -.42, 0))
    def fentes(x, y, z):                                        # l'écorce se fend dans le sens du membre
        w = nuage3(x * 1.4, y * 1.4, z * 1.4, 3, 3)
        patte, cou = lisse(y, .30, -.10), lisse(x + y, 2.1, 2.7)
        s = (y * 11 + z * 6 + w * 7) * (1 - patte) * (1 - cou) + (x * 15 + z * 11 + w * 6) * patte + ((x - y) * 11 + z * 7 + w * 6) * cou * (1 - patte)
        fin = lisse(nuage3(x * 2.1 + 7, y * 2.1, z * 2.1, 2, 11), .56, .66)
        return np.maximum(lisse(np.abs(np.sin(s)), .02, .55), fin * .8)
    def ecorce(x, y, z, n, c):
        r = fentes(x, y, z)
        c = mele(c * .26, c * (.82 + .45 * nuage3(x * 7, y * 7, z * 7, 2, 5))[:, None], r)
        mousse = lisse(n[:, 1] + nuage3(x * 2.4, y * 2.4, z * 2.4, 3, 8) * 1.1, 1.02, 1.30)
        return mele(c, rgb("#86a34a"), mousse * .9)
    corps = m.groupe("#86633f", k=.24, relief=lambda x, y, z: .05 * fentes(x, y, z), amp=.05, peau=ecorce, brille=.10, taille=(.3, 1, .2))
    corps.tube([(-1.70, .60, 0, .54), (-1.0, .66, 0, .66), (0, .58, 0, .66), (.90, .74, 0, .80), (1.35, .98, 0, .66)], f=.76)
    corps.tube([(1.25, 1.05, 0, .58), (1.72, 1.62, 0, .40), (1.98, 2.12, 0, .30)], f=.82)
    racine = m.groupe("#7a5836", k=.05, peau=ecorce, brille=.10, taille=(.3, 1, .2))
    for x, z, pts in ((1.05, .40, [(0, .45, .38), (.14, -.42, .20), (.02, -1.10, .125), (.08, -1.86, .105)]), (-1.52, .38, [(0, .45, .42), (.30, -.32, .23), (-.24, -.92, .135), (-.06, -1.86, .105)])):
        corps.tube([(x + a, b, z, r) for a, b, r in pts], miroir=True)
        x += pts[-1][0]
        for t in (-1, 0, 1):                                    # le pied s'ouvre en racines
            racine.tube([(x, -1.58, z, .10), (x + .16 - .05 * abs(t), -1.94, z + t * .15, .062), (x + .46 - .12 * abs(t), -2.14, z + t * .32, .014)], miroir=True)
        racine.tube([(x, -1.62, z, .08), (x - .12, -1.98, z, .05), (x - .34, -2.14, z, .012)], miroir=True)
    tour = Pivot((1.95, 2.15, 0), -16)
    tete = m.groupe("#9b764c", k=.10, pivot=tour, relief=lambda x, y, z: .02 * fentes(x, y, z), amp=.02, peau=lambda x, y, z, n, c: mele(ecorce(x, y, z, n, c * 1.1), rgb("#3f2b1a"), lisse(x, 2.80, 3.02) * .8), brille=.12, taille=(.3, 1, .2))
    tete.tube([(1.98, 2.20, 0, .285), (2.26, 2.14, 0, .245), (2.66, 1.92, 0, .165), (2.90, 1.78, 0, .145)], f=.82)
    tete.lame((2.05, 2.46, 0), (2.72, 2.06, 0), .15, .035, (.4, 1, 0), "feuille", creux=-.05, teinte="#7a5a3a")
    feuilles = m.groupe("#7fa04a", k=0, brille=.25, taille=(.6, .6, .5))
    a = np.random.default_rng(12)
    feuilles.lame((1.88, 2.26, .20), (1.44, 2.34, .72), .17, .025, (.3, .8, .5), "feuille", creux=.06, miroir=True, teinte="#a4bf55")
    bois = m.groupe("#6e5030", k=.05, brille=.12, taille=(.3, 1, .2))
    bourgeon = m.groupe("#eef5a8", k=0, brille=.6, mat=True, peau=lambda x, y, z, n, c: (c, c * .22))
    for z in (-1, 1):
        rameau(bois, feuilles, (1.98, 2.42, .14 * z), (-.42, .80, .62 * z), .56, .115, 3, a, bourgeon, 6)
        rameau(bois, feuilles, (2.10, 2.42, .12 * z), (.80, .55, .55 * z), .46, .085, 2, a, bourgeon, 6)
        rameau(bois, feuilles, (1.88, 2.40, .14 * z), (-1.2, .30, .55 * z), .52, .085, 2, a, bourgeon, 6)
    for i in range(120):                                        # crinière de feuilles, du front à la croupe
        t = i / 119
        x, y = np.interp(t, (0, .3, .5, 1), (1.90, 1.15, .4, -1.9)), np.interp(t, (0, .3, .5, 1), (2.40, 1.72, 1.32, 1.12))
        v = np.array((-.55, a.uniform(-.35, .5), a.normal(0, .55)))
        p = np.array((x, y - .08, a.normal(0, .15 + .12 * t)))
        feuilles.lame(p, p + unit(v) * a.uniform(.28, .46) * (1.15 - .35 * t), .115, .012, (a.normal(0, .3), 1, .6), "feuille", fleche=.05, creux=-.03,
                      teinte=a.choice(["#7fa04a", "#93b257", "#5f8a42", "#b4c667"]))
    for i in range(11):
        t = i / 10 - .5
        feuilles.lame((-2.12, .85, t * .15), (-2.50 - .12 * abs(t), .25 - .45 * a.random(), t * .8), .12, .012, (-1, .4, t), "feuille", teinte=a.choice(["#7fa04a", "#93b257", "#5f8a42"]))
    regard(m, (2.24, 2.24, .205), .072, "#c8ea70", (.55, .1, .83), pivot=tour)
    return m


# ---------------------------------------------------------------- Grimpe-Roche
def rocher(m, teinte, pts, graine=1, mousse=None):
    """Des roches à grands pans sous les pattes, dans la même lumière que l'animal."""
    def forme(x, y, z):
        q = nuage3(x * 2.2, y * 2.2, z * 2.2, 4, graine)
        t = np.abs(nuage3(x * .9, y * .9, z * .9, 2, graine + 5) * 2 - 1)
        return .06 * q + .04 * lisse(t, 0, .07)
    def peau(x, y, z, n, c):
        t = np.abs(nuage3(x * .9, y * .9, z * .9, 2, graine + 5) * 2 - 1)
        lits = lisse(np.abs(np.sin((y + .25 * x) * 9 + 2 * nuage3(x, y, z, 2, graine + 8))), .22, .02)
        c = c * (.70 + .62 * nuage3(x * 4, y * 4, z * 4, 4, graine + 2))[:, None] * (.42 + .58 * lisse(t, .0, .06))[:, None] * (1 - .28 * lits)[:, None]
        return mele(c, rgb(mousse) * (.75 + .5 * nuage3(x * 8, y * 8, z * 8, 2, 4))[:, None], lisse(n[:, 1] + nuage3(x * 2.6, y * 2.6, z * 2.6, 4, graine + 3) * 1.5, 1.35, 1.55) * .85) if mousse else c
    g = m.groupe(teinte, k=.05, relief=forme, amp=.10, peau=peau, brille=.05, taille=(.35, 1, .3))
    for i, (c, r) in enumerate(pts):
        g.bloc(c, r, graine * 10 + i)
    return g


@decor("cliff_mounter")
def paroi(s):
    s.fond((-3, "#5d8790"), (-.5, "#a9cdc9"), (.8, "#d7e6da"), (3, "#7aa9b8"))
    s.poser("#ffffff", lisse(nuage(s.u * .55, s.v * 1.5, 5, 3), .5, .75) * .6)
    a = np.random.default_rng(3)
    for t, f in (("#a3c0bd", .7), ("#7ea3a3", .8), ("#5d8488", .8)):
        m = 0
        for _ in range(5):
            x, l, h = a.uniform(-3, 2.8), a.uniform(.25, .6), a.uniform(-.6, 1.7)
            m = np.maximum(m, s.forme([(x - l * 1.5, -3), (x - l * 1.1, h * .3 - .4), (x - l * .8, h - .1), (x - l * .1, h + .18), (x + l * .6, h), (x + l * .9, h * .4 - .6), (x + l * 1.4, -3)], .01))
        s.poser(t, m * f)
        s.poser("#dcebe4", lisse(-s.v, .4, 2.6) * .35)
    for k in range(5):                                          # oiseaux
        x, y = -1.9 + .33 * k, 1.35 + .22 * math.sin(k * 2.1)
        s.poser("#355a62", s.ligne([(x - .09, y + .04), (x - .03, y + .05), (x, y), (x + .03, y + .05), (x + .09, y + .04)], .014))


@animal("cliff_mounter", contre="#c9f0f0", sol=-9.)
def grimpe_roche():
    m = Modele(cap=-20, roulis=34, taille=.86, place=(-.05, .12, 0))
    dessous = m.groupe("#a79d8f", k=.22, brille=.08, taille=(1, .2, .3), peau=lambda x, y, z, n, c: mele(c, c * .6, .5 * lisse(np.sin(x * 26), .2, .8)))
    axe = courbe([(-3.35, -.72, .15, .10), (-2.6, -.40, .05, .26), (-1.75, .02, 0, .52), (-.8, .22, 0, .78), (.2, .22, 0, .84), (1.05, .18, 0, .70), (1.65, .28, 0, .50), (2.05, .42, 0, .42)], .10)
    dessous.tube(axe[::2], f=.95, pas=.3)
    dessous.tube([(2.0, .44, 0, .40), (2.42, .38, 0, .33), (2.78, .22, 0, .22)], f=.95)
    membre = m.groupe("#8f857a", k=.16, brille=.12, taille=(.4, 1, .2))
    for x, z, dx in ((1.15, .55, .42), (-1.0, .62, -.30)):
        membre.tube([(x, .05, z, .36), (x + dx * .2, -.42, z + .30, .30), (x + dx, -.92, z + .26, .22)], miroir=True)
        membre.oeuf((x + dx * 1.12, -1.08, z + .27), (.36, .15, .32), miroir=True, teinte="#c8a98a")
        for t in (-1, -.33, .33, 1):
            membre.oeuf((x + dx * 1.12 + .28 - .05 * t * t, -1.10, z + .27 + t * .22), (.15, .10, .085), miroir=True, teinte="#c8a98a")
    plaques = m.groupe("#8d8a86", k=0, brille=.45, taille=(.2, .3, 1),
                       peau=lambda x, y, z, n, c: mele(c * (.80 + .4 * nuage3(x * 3, y * 3, z * 3, 3, 2))[:, None], rgb("#9aa36a"), lisse(nuage3(x * 1.6 + 9, y * 1.6, z * 1.6, 3, 5), .58, .70) * .5))
    n, rang = len(axe), 0
    t = 6.
    while t < n - 1:                                            # écailles en tuiles, de la queue au cou
        c, tan = axe[int(t)], unit(axe[min(n - 1, int(t) + 2)][:3] - axe[max(0, int(t) - 2)][:3])
        r = c[3]
        haut = unit(np.cross(np.cross(tan, (0, 1, 0)), tan))
        cote = np.cross(tan, haut)
        nb = 9 if r > .4 else 7 if r > .2 else 5
        for k in range(nb):
            phi = ((k + (.5 if rang % 2 else 0)) / (nb - 1) - .5) * math.radians(250)
            if abs(phi) > math.radians(130):
                continue
            nn = haut * math.cos(phi) + cote * math.sin(phi)
            p = c[:3] + nn * np.array((1, 1, .95)) * r * .96 + tan * r * .30
            l = .24 + r * .62
            plaques.lame(p, p - tan * l + nn * (.10 + .16 * r), (.10 + r * .36), .028 + .03 * r, nn, "ecaille", creux=-.10 * r)
        t += 1.1 + r * 3.4
        rang += 1
    casque = m.groupe("#a5a19b", k=.05, brille=.5, taille=(.2, .3, 1))
    casque.lame((2.86, .36, 0), (1.95, .86, 0), .34, .05, (-.3, 1, 0), "ecaille", creux=-.16)
    casque.lame((2.95, .30, 0), (2.55, .62, 0), .20, .06, (.2, 1, 0), "ecaille", creux=-.10)
    casque.tube([(2.78, .42, 0, .13), (2.98, .66, 0, .07), (3.02, .86, 0, .015)])
    casque.lame((2.42, .30, .36), (1.88, .42, .52), .17, .04, (.2, .2, 1), "ecaille", creux=-.05, miroir=True)
    regard(m, (2.56, .43, .285), .068, "#8fd6c0")
    rocher(m, "#87928c", [((.2, -2.30, -.1), (2.0, 1.30, 1.7)), ((2.5, -2.15, .1), (1.8, 1.25, 1.6)), ((-1.9, -2.45, .2), (1.6, 1.10, 1.5)), ((4.4, -2.2, -.2), (1.7, 1.5, 1.6)), ((-3.9, -3.0, .1), (1.7, 1.3, 1.6)), ((1.0, -3.8, .6), (3.4, 1.5, 1.6))], 4, "#8a9a5b")
    return m


# ---------------------------------------------------------------- Patineur d'Ambre
@decor("amber_skater")
def lac_d_ambre(s):
    s.fond((-3, "#7a3a10"), (-.4, "#ffe6a4"), (.5, "#f6cf86"), (1.6, "#a8743c"), (3, "#4b2a1c"))
    s.eclairer("#fff6d0", np.exp(-np.hypot(s.u * .7, s.v - .1) / 1.1) * .9)
    a = np.random.default_rng(5)
    for t, k, f in (("#c79a5c", 9, .6), ("#8c5c2c", 6, .75), ("#4e2a14", 4, .92)):
        m = 0
        for _ in range(k):                                      # fûts gorgés de sève
            x, l = a.uniform(-3, 3), a.uniform(.06, .17) * (1.3 if k < 7 else 1)
            if k == 4:
                x = math.copysign(1.9 + abs(x) * .3, x)
            m = np.maximum(m, s.forme([(x - l * 1.8, -.40), (x - l, .2), (x - l * .9, 3.2), (x + l * .9, 3.2), (x + l, .2), (x + l * 1.8, -.40)], .008))
        s.poser(t, m * f)
    for _ in range(16):                                         # gouttes suspendues
        x, y, r = a.uniform(-2.5, 2.5), a.uniform(.9, 2.3), a.uniform(.025, .06)
        s.poser("#7a3f12", s.ligne([(x, y), (x, 3)], .008) * .5)
        s.poser("#ffcf6a", lisse(np.hypot((s.u - x), (s.v - y) * .7), r, r * .75))
        s.eclairer("#ffe2a0", np.exp(-np.hypot(s.u - x, s.v - y) / (r * 2.2)) * .5)
    onde(s, "#ffc96a", "#b06216", .75, .55, .035, "#fff2c4", 6)


@animal("amber_skater", contre="#fff0b0", eau=1., sol=-1.56)
def patineur():
    m = Modele(cap=-32, taille=1.0, place=(-.05, .12, 0))
    def resine(x, y, z, n, c):
        v = nuage3(x * 1.1, y * 1.1 + 4, z * 1.1, 4, 6)
        bulle = lisse(nuage3(x * 5, y * 5, z * 5, 2, 2), .70, .76)
        c = mele(mele(c, rgb("#6b2a08"), lisse(v, .56, .34) * .85), rgb("#ffd977"), lisse(v, .58, .74) * .7)
        dessous = lisse(n[:, 1], .15, -.80)                      # la lumière traverse et sort par le ventre
        return mele(c, rgb("#fff0b8"), bulle * .6), rgb("#ff8a1a") * (dessous * .42)[:, None]
    def elytre(x, y, z, n, c):
        c, l = resine(x, y, z, n, c)
        w = np.abs(z)
        strie = lisse(np.abs(np.sin(w * 15 + .5 * np.sin(x * 2))), .24, .06) * lisse(w, .08, .16)
        tache = lisse(np.hypot((x + 1.35) / .40, (w - .46) / .22), 1.0, .86) + lisse(np.hypot((x + .45) / .30, (w - .44) / .20), 1.0, .86)
        c = mele(mele(c, rgb("#5a2208"), strie * .7), rgb("#ffe48e"), np.clip(tache, 0, 1) * .85)
        return mele(c, rgb("#331004"), lisse(w, .040, .018)), l
    ventre = m.groupe("#b5641a", k=.05, brille=1.2, peau=resine, taille=(1, .1, .1))
    for x, r in ((-2.36, .24), (-1.92, .40), (-1.36, .54), (-.72, .60), (-.10, .58)):
        ventre.oeuf((x, -.06 + .03 * x, 0), (.40, r * .74, r * .98))
    dos = m.groupe("#d48a26", k=0, brille=1.1, peau=elytre, taille=(1, .1, .1))
    dos.oeuf((-1.05, .12, 0), (1.52, .60, .86), (1, .05, 0))
    thorax = m.groupe("#a85a18", k=.06, brille=1.2, peau=resine, taille=(1, .1, .1))
    thorax.oeuf((.62, .24, 0), (.44, .50, .68), (1, -.04, 0))
    thorax.oeuf((.96, .20, 0), (.26, .40, .50), (1, -.04, 0), teinte="#d48a26")
    tete = m.groupe("#d48a26", k=.08, brille=1.2, peau=resine)
    tete.oeuf((1.40, .20, 0), (.42, .36, .45))
    tete.oeuf((1.72, .04, 0), (.18, .13, .20), teinte="#6b2a08")
    tete.tube([(1.72, .00, .12, .06), (1.96, -.08, .20, .045), (2.06, -.18, .10, .015)], miroir=True, teinte="#5a2208")
    yeux = m.groupe("#3a1408", k=0, brille=2.6, mat=True, peau=lambda x, y, z, n, c: (mele(c, rgb("#d8541e"), lisse(np.sin(x * 55) * np.sin(y * 55), .1, .6) * .6), rgb("#5a1a08") * np.ones((len(x), 1), F) * .3))
    yeux.oeuf((1.52, .34, .34), (.24, .26, .20), miroir=True)
    antenne = m.groupe("#7a3d10", k=.02, brille=.8)
    antenne.tube([(1.56, .50, .12, .045), (1.92, 1.04, .30, .034), (2.42, 1.34, .46, .024), (2.86, 1.30, .54, .030)], miroir=True)
    antenne.oeuf((2.92, 1.28, .55), (.10, .055, .055), miroir=True)
    patte = m.groupe("#a8581c", k=.04, brille=1.2, taille=(.6, 1, .2))
    lame_ = m.groupe("#ffe6a6", k=.03, brille=2.2, taille=(1, 0, 0))
    for x, kx, kz, gx, gz in ((1.00, 1.62, .95, 2.45, 1.10), (.55, .70, 1.45, .75, 1.95), (.10, -1.05, 1.35, -2.15, 1.75)):
        patte.tube([(x, .02, .42, .13), ((x + kx) / 2, .55, (kz + .42) / 2, .095), (kx, .86, kz, .080)], miroir=True)
        patte.oeuf((kx, .86, kz), (.115, .115, .115), miroir=True, teinte="#7a3d10")
        patte.tube([(kx, .86, kz, .075), ((kx + gx) / 2 + (gx - kx) * .16, -.10, (kz + gz) / 2 + .10, .055), (gx, -1.36, gz, .042)], miroir=True)
        patte.oeuf((gx, -1.40, gz), (.085, .075, .075), miroir=True, teinte="#7a3d10")
        lame_.tube([(gx - .66, -1.52, gz, .025), (gx - .32, -1.58, gz, .055), (gx + .25, -1.58, gz, .058), (gx + .62, -1.50, gz, .045), (gx + .84, -1.28, gz, .018)], miroir=True)
    return m


# ---------------------------------------------------------------- Plumes
def aile(g, os, sens, longs, large, n, normale, teintes, part=(0, 1), forme="plume", fleche=.06, tuile=.22, ep=.018, miroir=False, a=None):
    """Un rang de plumes le long d'un os : `sens` et `longs` donnent la première et la dernière, `tuile` leur recouvrement."""
    q = courbe(os, .05)
    s0, s1, nn = (unit(np.array(v, float)) for v in (*sens, normale))
    for i in range(n):
        t = i / max(1, n - 1)
        p = q[int((part[0] + (part[1] - part[0]) * t) * (len(q) - 1))][:3]
        v = unit(s0 + (s1 - s0) * t ** 1.15)
        l = np.interp(t, np.linspace(0, 1, len(longs)), longs) * (1 if a is None else a.uniform(.94, 1.06))
        cote = np.cross(nn, v)
        c = teintes[i % len(teintes)] if isinstance(teintes, (list, tuple)) else teintes
        g.lame(p, p + v * l, large * (.8 + .2 * l / max(longs)), ep, nn + cote * tuile, forme, fleche=fleche, creux=-.03, miroir=miroir, teinte=c)


def plumage(g, axe, tours, teintes, long_, large, a, part=(0, 1), ouvre=.18, arc=150, f=1., miroir=False):
    """Des plumes en tuiles autour d'un corps, de l'arrière vers l'avant."""
    n = len(axe)
    for r in range(tours):
        t = part[0] + (part[1] - part[0]) * r / max(1, tours - 1)
        i = int(np.clip(t * (n - 1), 1, n - 2))
        c, tan = axe[i], unit(axe[i + 1][:3] - axe[i - 1][:3])
        haut = unit(np.cross(np.cross(tan, (0, 1, .001)), tan))
        cote = np.cross(tan, haut)
        nb = max(5, int(c[3] * 2 * math.radians(arc) / (large * 1.25)))
        for k in range(nb):
            phi = ((k + .5 * (r % 2)) / (nb - 1) * 2 - 1) * math.radians(arc)
            nn = haut * math.cos(phi) + cote * math.sin(phi)
            p = c[:3] + nn * np.array((1, 1, f)) * c[3] * .97
            l = long_ * a.uniform(.88, 1.12)
            g.lame(p, p - tan * l + nn * ouvre * l, large, .014, nn, "ecaille", creux=-.03, teinte=a.choice(teintes))


# ---------------------------------------------------------------- Griffon des courants
def vents(s, teinte, n, graine, force=.5):
    """Des courants d'air, en longs filets qui s'enroulent."""
    a = np.random.default_rng(graine)
    for _ in range(n):
        x, y, l, p = a.uniform(-3, 1), a.uniform(-2.2, 2.2), a.uniform(1.2, 3), a.uniform(0, 6)
        q = [(x + l * t, y + .16 * math.sin(p + t * 4.5) + .22 * t) for t in np.linspace(0, 1, 40)]
        fx, fy = q[-1]
        q += [(fx + .16 * math.sin(k * .32) * (1 - k / 26), fy + .16 - .16 * math.cos(k * .32) * (1 - k / 26)) for k in range(22)]
        s.poser(teinte, s.ligne(q, a.uniform(.012, .028), .004) * force * a.uniform(.5, 1))


@decor("current_glider")
def crete_des_astres(s):
    s.fond((-3, "#8a6f9a"), (-1.2, "#e3a8a0"), (-.2, "#8f86b8"), (1.2, "#3c5590"), (3, "#152a56"))
    s.etoiles(70, 7, -.2)
    n = nuage(s.u * .5, s.v * 1.5, 5, 12)
    s.poser("#f2c3b2", lisse(n, .5, .74) * lisse(s.v, .8, -1.4) * .7)
    s.poser("#6b6a9c", s.crete(-2.4, -.2, .8, 4, .55) * .85)
    s.poser("#f6e2da", s.crete(-2.4, -.2, .8, 4, .55) * lisse(nuage(s.u * 3, s.v * 5, 4, 2) + s.v * .5, .1, .3) * .55)
    s.poser("#33375f", s.crete(-3.1, -1.1, .7, 9, .55) * .95)
    s.poser("#ffffff", lisse(nuage(s.u * .7 + 4, s.v * 2.2, 5, 30), .46, .7) * lisse(s.v, -1.3, -2.6) * .75)
    vents(s, "#e9f6ff", 9, 5, .55)


@animal("current_glider", contre="#bcd8ff", sol=-9.)
def griffon():
    m = Modele(cap=-30, tangage=34, roulis=9, taille=.80, place=(-.05, -.02, 0))
    a = np.random.default_rng(6)
    bruns = ["#8a6a48", "#7a5b3c", "#9c7a54"]
    corps = m.groupe("#96754f", k=.22, brille=.06, poil=((-1, -.2, 0), .16, 260), peau=lambda x, y, z, n, c: mele(c, rgb("#ead9b8"), lisse(y, .0, -.42) * .75))
    axe = courbe([(-1.70, -.10, 0, .30), (-1.0, .02, 0, .46), (-.1, .06, 0, .56), (.75, .12, 0, .54), (1.30, .28, 0, .40), (1.75, .50, 0, .31), (2.05, .62, 0, .28)], .08)
    corps.tube(axe[::2], f=.88, pas=.3)
    corps.oeuf((-1.35, -.12, .26), (.46, .34, .26), miroir=True)
    for z in (1,):                                              # serres repliées, pattes arrière étirées
        corps.tube([(-1.35, -.20, .30, .26), (-1.95, -.42, .34, .15), (-2.45, -.36, .34, .10), (-2.80, -.42, .34, .09)], miroir=True)
        corps.tube([(.95, -.22, .28, .19), (1.35, -.62, .32, .12), (1.72, -.62, .32, .08)], miroir=True)
    serre = m.groupe("#d9a441", k=.03, brille=.6)
    for t in (-.10, 0, .10):
        serre.tube([(1.68, -.62, .32 + t * .4, .06), (1.95, -.62, .32 + t, .05), (2.08, -.76, .32 + t * 1.2, .015)], miroir=True)
        serre.tube([(-2.78, -.42, .34 + t * .4, .07), (-3.02, -.44, .34 + t, .055), (-3.12, -.54, .34 + t, .015)], miroir=True)
    col = m.groupe("#c9b08a", k=0, brille=.08)
    plumage(col, axe, 7, ["#cdb68e", "#b89a70", "#e2d2ae"], .36, .12, a, (.62, .97), .20, 165)
    tete = m.groupe("#efe2c4", k=.10, brille=.12, poil=((-1, .1, 0), .11, 420), peau=lambda x, y, z, n, c: mele(c, rgb("#6e4f35"), lisse(np.hypot(x - 2.42, (y - .74) * 1.7), .22, .13) * .8))
    tete.oeuf((2.24, .70, 0), (.34, .30, .27), (1, .05, 0))
    tete.lame((2.10, .92, .14), (1.70, 1.22, .24), .08, .02, (.3, .2, 1), "feuille", miroir=True)
    tete.lame((2.16, .94, .08), (1.86, 1.34, .12), .07, .02, (.3, .2, 1), "feuille", miroir=True)
    bec = m.groupe("#e0a63c", k=.06, brille=1.1, peau=lambda x, y, z, n, c: mele(c, rgb("#3a2a1e"), lisse(x, 2.70, 2.86)))
    bec.tube([(2.46, .70, 0, .165), (2.68, .70, 0, .12), (2.84, .60, 0, .07), (2.86, .44, 0, .015)], f=.72)
    bec.tube([(2.44, .57, 0, .09), (2.70, .53, 0, .04)], f=.8)
    regard(m, (2.40, .75, .205), .062, "#f0b53a")
    # Ailes : trois rangs, et la membrane qui les relie au flanc.
    os = [(.75, .42, .22), (1.05, .72, .95), (.95, .82, 1.75), (.35, .78, 2.75), (.05, .76, 3.15)]
    nor = (.05, 1, -.10)
    voile = m.groupe("#c46a4a", k=0, brille=.5, taille=(.2, 0, 1), peau=lambda x, y, z, n, c: (mele(c, rgb("#6b2f2a"), lisse(np.abs(np.sin(np.abs(z) * 7 + x * 1.2)), .22, .05) * .7), c * .10))
    voile.lame((.45, .30, .55), (-1.75, .10, .52), .42, .016, (0, 1, 0), "feuille", fleche=.08, miroir=True)
    voile.lame((.30, .46, .95), (-1.20, .34, 1.20), .40, .016, (0, 1, 0), "feuille", fleche=.08, miroir=True)
    aile_ = m.groupe("#8a6a48", k=0, brille=.14, taille=(.2, 0, 1))
    aile(aile_, os, ((-1, -.02, .10), (-.55, .02, .95)), (1.30, 1.36, 1.55, 1.75, 1.60), .155, 21, nor, ["#5f4630", "#6b4f36"], (.10, 1), miroir=True, a=a)
    bout = m.groupe("#efe0bd", k=0, brille=.14, taille=(.2, 0, 1))
    aile(aile_, [(x, y + .06, z) for x, y, z in os], ((-1, 0, .08), (-.62, .04, .85)), (.86, .90, .98, 1.02, .90), .135, 21, nor, ["#b08b5e", "#a37d52"], (.06, 1), miroir=True, a=a)
    aile(bout, [(x, y + .11, z) for x, y, z in os], ((-1, .02, .06), (-.70, .06, .75)), (.52, .56, .60, .58, .50), .115, 23, nor, ["#e9d7b0", "#d9c092"], (.03, 1), miroir=True, a=a)
    bras = m.groupe("#7a5b3c", k=.05, brille=.08, poil=((-.8, 0, .5), .14, 420))
    bras.tube([(x, y + .10, z, r) for (x, y, z), r in zip(os, (.20, .15, .12, .08, .04))], miroir=True)
    for i in range(9):                                          # queue en éventail
        t = i / 8 - .5
        aile_.lame((-1.75, -.06, t * .22), (-3.05 + .5 * t * t, -.02, t * 1.9), .16, .018, (0, 1, t * .5), "plume", teinte=bruns[i % 2])
        bout.lame((-1.70, .02, t * .20), (-2.35 + .3 * t * t, .06, t * 1.1), .13, .018, (0, 1, t * .5), "plume", teinte="#d9c092")
    return m


# ---------------------------------------------------------------- Échassier des marées
def pilotis(s, x0, x1, y, h, teinte, pas=.34):
    m = s.forme([(x0, y + h), (x1, y + h * .96), (x1, y + h * .82), (x0, y + h * .84)])
    for x in np.arange(x0 + .1, x1, pas):
        m = np.maximum(m, s.ligne([(x, y + h * .9), (x + .01, y - .12)], .045))
    s.poser(teinte, m)


def maison(s, x, y, l, h, mur, toit, feu="#ffd27a"):
    s.poser(mur, s.forme([(x - l, y), (x - l, y + h), (x + l, y + h), (x + l, y)]))
    s.poser(toit, s.forme([(x - l * 1.5, y + h * .98), (x - l * .9, y + h * 1.32), (x, y + h * 1.9), (x + l * .9, y + h * 1.32), (x + l * 1.5, y + h * .98)]))
    for i in (-.45, .25):
        s.poser(feu, s.forme([(x + l * i, y + h * .25), (x + l * i, y + h * .72), (x + l * (i + .28), y + h * .72), (x + l * (i + .28), y + h * .25)]))
    s.eclairer(feu, np.exp(-np.hypot(s.u - x, s.v - y - h * .5) / .22) * .55)


@decor("tide_strider")
def hauts_fonds(s):
    s.fond((-3, "#1d5a66"), (-.4, "#f0c9a8"), (.35, "#8fc4bd"), (1.6, "#3f8c98"), (3, "#184a5c"))
    s.poser("#fbe6d2", lisse(nuage(s.u * .5, s.v * 2.4, 5, 8), .52, .74) * lisse(s.v, -.4, .6) * .55)
    s.poser("#5f9ea4", s.crete(-.42, .25, 1.6, 4) * .7)
    pilotis(s, -3.2, -1.5, -.42, .42, "#1f4f5a")
    maison(s, -2.15, -.04, .24, .30, "#2c5f66", "#173f4b")
    pilotis(s, 1.7, 3.2, -.42, .34, "#285c66")
    onde(s, "#8fd0c6", "#14606a", .55, 1., .06, "#ffffff", 5)
    for r in (.55, .95, 1.4, 1.9):                              # ronds dans l'eau, autour des pattes
        d = np.abs(np.hypot(s.gx - .15, (s.gz - .1) * 1.) - r - .05 * np.sin(np.arctan2(s.gz, s.gx) * 5))
        s.poser("#f4fffb", lisse(d, .10, .01) * s.par_terre * (.55 - .2 * r / 1.9))


@animal("tide_strider", contre="#a8fff0", eau=1., sol=-2.30)
def echassier():
    m = Modele(cap=-30, taille=.88, place=(-.05, .02, 0))
    a = np.random.default_rng(3)
    blancs = ["#dfe8e4", "#cfdcd9", "#eef3ef"]
    axe = courbe([(-1.65, .52, 0, .22), (-1.05, .56, 0, .52), (-.25, .52, 0, .70), (.45, .58, 0, .62), (.95, .80, 0, .38), (1.22, 1.15, 0, .24), (1.25, 1.65, 0, .19), (1.05, 2.10, 0, .17), (1.16, 2.52, 0, .165), (1.42, 2.68, 0, .16)], .07)
    corps = m.groupe("#cfdcd9", k=.2, brille=.06, poil=((-.4, -1, 0), .15, 300))
    corps.tube(axe[::2], f=.86, pas=.3)
    pl = m.groupe("#dfe8e4", k=0, brille=.10, taille=(.4, 1, .2), peau=lambda x, y, z, n, c: mele(c, rgb("#7fb3ad"), lisse(y, .45, -.35) * .55))
    plumage(pl, axe, 13, blancs, .46, .15, a, (.06, .44), .26, 150, .86)
    plumage(pl, axe, 11, blancs, .24, .085, a, (.46, .86), .30, 175, 1.)
    os = [(.50, .82, .50), (.05, 1.02, .78), (-.60, .92, .80), (-1.05, .72, .72)]
    al = m.groupe("#b9cfcb", k=0, brille=.12, taille=(.4, 1, .2))
    aile(al, os, ((-.55, -1, .15), (-1, -.20, .05)), (.72, .95, 1.20, 1.35), .15, 13, (.1, .25, 1), ["#5d9691", "#6aa39c"], (.05, 1), miroir=True, a=a)
    aile(al, [(x, y + .03, z + .07) for x, y, z in os], ((-.5, -1, .15), (-1, -.15, .05)), (.50, .62, .76, .84), .13, 13, (.1, .25, 1), ["#a9c8c3", "#bcd6d1"], (.05, 1), miroir=True, a=a)
    aile(al, [(x, y + .06, z + .13) for x, y, z in os], ((-.45, -1, .15), (-1, -.1, .05)), (.30, .36, .42, .44), .11, 14, (.1, .25, 1), ["#f6faf7", "#e9f0ec"], (.02, 1), miroir=True, a=a)
    for i in range(9):                                          # queue d'écume
        t = i / 8 - .5
        al.lame((-1.55, .62, t * .2), (-2.45 - .3 * math.cos(t * 3), .28 + .55 * abs(t) + .30 * (i % 2), t * 1.1), .12, .016, (0, 1, .4), "plume", fleche=.10, teinte=blancs[i % 3])
    tete = m.groupe("#f2f6f3", k=.08, brille=.14, poil=((-1, .1, 0), .09, 460), peau=lambda x, y, z, n, c: mele(c, rgb("#1f5560"), lisse(np.abs(y - 2.74 + (x - 1.4) * .10), .085, .05) * lisse(x, 1.15, 1.35)))
    tete.oeuf((1.48, 2.74, 0), (.29, .215, .20), (1, -.05, 0))
    for i in range(6):
        t = i / 5
        tete.lame((1.36 - .10 * t, 2.90 - .03 * i, .04), (.92 - .42 * t, 3.18 - .42 * t, .10 * (i % 2)), .055, .012, (0, .3, 1), "plume", fleche=.06, teinte=["#1f5560", "#f2f6f3"][i % 2])
    bec = m.groupe("#e07a52", k=.05, brille=.9, peau=lambda x, y, z, n, c: mele(c, rgb("#2a2a30"), lisse(x, 2.55, 2.75)))
    bec.tube([(1.70, 2.72, 0, .12), (1.98, 2.62, 0, .072), (2.32, 2.48, 0, .062), (2.55, 2.38, 0, .07)])
    bec.lame((2.28, 2.52, 0), (2.92, 2.20, 0), .17, .035, (.35, 1, 0), "oreille")
    regard(m, (1.62, 2.80, .165), .050, "#f3c04a")
    patte = m.groupe("#d9764f", k=.04, brille=.5, taille=(.1, 1, 0))
    cuisse = m.groupe("#cfdcd9", k=.1, brille=.06, poil=((0, -1, 0), .16, 380))
    # Une patte plantée, l'autre qui se lève.
    for z, pts, pied in ((.26, [(-.05, .05), (.28, -.62), (-.02, -1.45), (.05, -2.36)], True), (-.28, [(.05, .05), (.62, -.40), (.30, -1.10), (.72, -1.72)], False)):
        cuisse.tube([(pts[0][0], pts[0][1] + .15, z, .34), (pts[1][0] - .04, pts[1][1] + .08, z, .13)])
        patte.tube([(pts[1][0], pts[1][1], z, .085), (pts[2][0], pts[2][1], z, .055), (pts[3][0], pts[3][1], z, .05)], pas=.3)
        patte.oeuf((pts[1][0], pts[1][1], z), (.10, .10, .10))
        x, y = pts[3]
        for t in (-1, 0, 1):
            patte.tube([(x, y, z, .05), (x + .30, y - (.02 if pied else .16), z + t * .15, .035), (x + .48, y - (.02 if pied else .30), z + t * .22, .012)])
        patte.lame((x, y, z), (x + .42, y - (.02 if pied else .26), z), .20, .012, (.3, 1, 0), "oreille", teinte="#b85a3c")
    return m


# ---------------------------------------------------------------- Grande Loutre de limon
@decor("silt_otter")
def vasiere(s):
    s.fond((-3, "#4a3f3a"), (-.4, "#f7c792"), (.4, "#f09f7c"), (1.4, "#a5646e"), (3, "#43395c"))
    s.astre(-1.1, .30, .36, "#ffe0a0", .9, 1.)
    s.poser("#8a5360", s.crete(-.42, .20, 1.4, 6) * .6)
    # Une coque abandonnée, couchée sur la vase.
    s.poser("#4a3344", s.forme([(.9, -.45), (.75, .10), (1.05, .30), (2.5, .52), (3.0, .75), (2.75, -.45)]))
    for i in range(6):
        x = 1.15 + i * .28
        s.poser("#2f2132", s.ligne([(x, -.4), (x - .05, .16 + i * .05), (x + .02, .55 + .1 * (i % 3))], .035))
    s.poser("#2f2132", s.ligne([(1.9, .4), (1.75, 1.5)], .04))
    s.poser("#3a2a3c", s.ligne([(1.78, 1.2), (2.35, .55)], .010) + s.ligne([(1.76, 1.35), (1.1, .3)], .010))
    onde(s, "#f0a884", "#5b4a56", .55, .8, .05, "#ffe9c9", 9)
    s.poser("#7a5d4c", lisse(nuage(s.gx * .45, s.gz * .8, 4, 14), .55, .60) * s.par_terre * .55 * (1 - s.masque_reflet))


@animal("silt_otter", contre="#ffc39a", eau=1., sol=-1.62)
def loutre():
    m = Modele(cap=-24, taille=.92, place=(-.10, .06, 0))
    def robe(x, y, z, n, c):
        ventre = lisse(n[:, 1] * .8 + (y - .15 * x) * .55, -.25, -.72)
        ligne = np.sin((y * 1.5 + .40 * np.sin(x * 2.6 + .6) - x * .30) * 9.)          # les vagues sombres du flanc
        vague = lisse(ligne, .25, .70) * lisse(n[:, 1], -.35, .05) * lisse(x, 2.0, 1.2)
        return mele(mele(c, rgb("#35281f"), vague * .72), rgb("#e8d6b8"), ventre * .85)
    corps = m.groupe("#7d6248", k=.24, brille=.34, poil=((-1, -.22, 0), .20, 300), peau=robe)
    corps.tube([(-2.05, -.70, 0, .40), (-1.45, -.38, 0, .60), (-.75, -.12, 0, .68), (0, -.05, 0, .62), (.70, .10, 0, .60), (1.25, .48, 0, .52), (1.62, .98, 0, .42), (1.84, 1.40, 0, .38)], f=.9)
    corps.tube([(-2.0, -.78, 0, .36), (-2.65, -1.12, .05, .27), (-3.15, -1.42, .15, .19), (-3.55, -1.50, .35, .10), (-3.85, -1.36, .55, .03)], f=.9)
    corps.oeuf((-1.55, -.72, .34), (.52, .46, .30), miroir=True)
    tour = Pivot((1.85, 1.5, 0), -30, 0, 0)
    tete = m.groupe("#7a6650", k=.12, brille=.30, pivot=tour, poil=((-1, .05, 0), .12, 460), peau=lambda x, y, z, n, c: mele(c, rgb("#ecdcc0"), lisse(y - .10 * (x - 2.), 1.47, 1.33) * .9))
    tete.oeuf((2.05, 1.60, 0), (.46, .36, .40), (1, -.04, 0))
    tete.oeuf((2.42, 1.47, .10), (.22, .165, .18), miroir=True)
    tete.oeuf((2.30, 1.34, 0), (.24, .12, .18))
    tete.oeuf((1.83, 1.86, .30), (.10, .11, .06), miroir=True)
    nez = m.groupe("#1b1413", k=.03, brille=1.4, mat=True, pivot=tour)
    nez.oeuf((2.63, 1.57, 0), (.075, .070, .105))
    regard(m, (2.345, 1.735, .262), .092, "#7a4522", (.78, .06, .62), pivot=tour)
    for i in range(5):
        m.trait([(2.50, 1.47 - i * .025, .24), (2.72 - i * .05, 1.44 - i * .06, .56), (2.70 - i * .11, 1.34 - i * .11, .92)], .022, "#fff3dc", miroir=True, pivot=tour)
    pattes = m.groupe("#5d4b3a", k=.10, brille=.3, poil=((.3, -1, 0), .12, 420))
    pattes.tube([(1.10, .15, .36, .30), (1.40, -.42, .42, .19), (1.46, -.92, .42, .15)], miroir=True)
    pattes.tube([(-1.45, -.75, .46, .30), (-1.15, -1.22, .54, .19), (-1.30, -1.50, .56, .15)], miroir=True)
    for x, y, z in ((1.50, -1.02, .42), (-1.22, -1.56, .56)):
        for t in (-1.2, -.4, .4, 1.2):
            pattes.tube([(x, y + .03, z, .10), (x + .30 - .04 * t * t, y - .04, z + t * .11, .055)], miroir=True)
        pattes.lame((x, y, z), (x + .30, y - .05, z), .17, .02, (.2, 1, 0), "oreille", miroir=True, teinte="#3b2d24")
    rocher(m, "#77727a", [((1.50, -1.66, .05), (.95, .62, 1.0)), ((2.45, -1.78, -.25), (.85, .52, .8)), ((.70, -1.90, .5), (.7, .42, .7))], 8, "#5d7a4c")
    return m


# ---------------------------------------------------------------- Tortue-Jardin
@decor("garden_tortoise")
def sentiers_d_ambre(s):
    s.fond((-3, "#59613a"), (-.4, "#f4dd9c"), (.6, "#cfe0b0"), (1.7, "#7fb7a4"), (3, "#2b6660"))
    s.eclairer("#fff2bc", np.exp(-np.hypot(s.u - 1.2, s.v - .4) / 1.1) * .8)
    s.poser("#ffffff", lisse(nuage(s.u * .6, s.v * 1.8, 5, 17), .54, .74) * lisse(s.v, .2, 1.2) * .6)
    s.poser("#9fbf95", s.crete(-.2, .8, 1.1, 8) * .75)
    s.poser("#d8a24a", s.crete(-.5, .4, .7, 3) * .55)
    a = np.random.default_rng(11)
    for _ in range(9):
        x, h = a.uniform(-3, 3), a.uniform(.5, 1.0)
        s.poser("#5a6b3f", s.ligne([(x, -.5), (x + .03, -.4 + h * .7)], .04) * .8)
        d = np.full(s.u.shape, 9.)                             # houppier : une grappe de boules, pas un carré
        for _ in range(9):
            g, r = a.uniform(0, 2 * np.pi), a.uniform(.10, .17)
            d = np.minimum(d, np.hypot(s.u - x - .03 - .20 * np.cos(g), s.v + .35 - h - .13 * np.sin(g)) - r)
        s.poser(a.choice(["#d9a13c", "#c9852c", "#8fa653"]), lisse(d, .015, -.015) * .85)
    terre(s, "#7f8a45", "#d8c47a", 1.8, .5, 9, "#e7d79c")


@animal("garden_tortoise", contre="#fff0b0", sol=-1.98)
def tortue():
    m = Modele(cap=-26, taille=.95, place=(-.25, .10, 0))
    a = np.random.default_rng(5)
    def ecailles(x, y, z, n, c):
        t = np.arctan2(z, x + .15) * 13 / np.pi
        q = np.abs(t - np.round(t))                              # 0 au milieu d'une plaque, .5 au joint
        haut = lisse(n[:, 1], .62, .85)
        cerne = lisse(np.abs(q - .30), .035, .01) + lisse(np.abs(q - .16), .03, .01)
        pierre = c * (.70 + .6 * nuage3(x * 5, y * 5, z * 5, 3, 4))[:, None]
        pierre = mele(pierre, rgb("#e3c78a"), lisse(q, .14, .0) * .35)
        pierre = mele(mele(pierre, c * .42, np.clip(cerne, 0, 1) * .6), c * .18, lisse(q, .43, .47))
        coule = lisse(nuage3(x * 3.2, y * 1.1, z * 3.2, 3, 12) + .55 * n[:, 1], .52, .68)
        pierre = mele(pierre, rgb("#7c9a42"), coule * .8)
        return mele(pierre, rgb("#8aa846") * (.7 + .6 * nuage3(x * 9, y * 9, z * 9, 2, 6))[:, None], haut * .95)
    dos = m.groupe("#8a6b45", k=.03, brille=.30, peau=ecailles, taille=(.1, 1, .1),
                   relief=lambda x, y, z: .05 * lisse(np.abs((np.arctan2(z, x + .15) * 13 / np.pi + .5) % 1 - .5), .0, .16), amp=.05)
    dos.tour((-.15, -.78, 0), (0, 1, 0), ((-.16, 1.72), (-.10, 2.10), (.0, 2.34), (.08, 2.36), (.16, 2.30), (.50, 2.10), (.60, 1.98), (.62, 1.70), (.70, 1.62), (1.00, 1.46), (1.10, 1.34), (1.12, 1.08), (1.20, 1.0), (1.46, .86), (1.54, .74), (1.56, .2)))
    peau = m.groupe("#6e8b3d", k=.16, brille=.16, taille=(.3, 1, .2), peau=lambda x, y, z, n, c: mele(mele(c, rgb("#d9cf92"), lisse(n[:, 1], -.1, -.8) * .6), c * .42, lisse(np.abs(np.sin(x * 11 + np.sin(y * 9) * 1.2) * np.sin(y * 12 + z * 9)), .20, .05) * .65))
    peau.oeuf((-.15, -.92, 0), (1.95, .40, 1.8))
    for x, z, dx in ((1.42, 1.10, .26), (-1.72, 1.06, -.22)):
        peau.tube([(x, -.95, z, .46), (x + dx, -1.40, z + .14, .39), (x + dx * 1.1, -1.80, z + .14, .39)], miroir=True)
        for t in (-1.2, -.4, .4, 1.2):
            peau.oeuf((x + dx * 1.1 + .36 - .06 * t * t, -1.98, z + .14 + t * .20), (.12, .10, .085), miroir=True, teinte="#e2d2a4")
    peau.tube([(1.75, -.80, 0, .46), (2.25, -.62, 0, .37), (2.66, -.18, 0, .31)], f=.95)
    peau.oeuf((2.90, .04, 0), (.50, .38, .39), (1, .02, 0))
    peau.tube([(-2.2, -1.0, 0, .22), (-2.6, -1.2, 0, .12), (-2.8, -1.36, 0, .03)])
    bec = m.groupe("#d8c48c", k=.06, brille=.4, taille=(.3, 1, .2))
    bec.tube([(3.20, .06, 0, .20), (3.40, -.06, 0, .11), (3.42, -.18, 0, .03)], f=1.2)
    bec.lame((3.04, .38, 0), (2.42, .42, 0), .24, .04, (0, 1, 0), "ecaille", creux=-.10)
    regard(m, (3.05, .16, .315), .088, "#d98a2b")
    # Le jardin : buissons, fleurs et trois arbres sur les terrasses.
    pousse = lambda x, y, z: np.stack([np.sin(x * 31 + z * 17), np.cos(y * 23) + .5, np.sin(z * 29 + 1)], -1)
    touffe = lambda x, y, z: .07 * nuage3(x * 9, y * 9, z * 9, 2, 3)
    vert = m.groupe("#6f9a3e", k=.06, brille=.04, relief=touffe, amp=.07, poil=(pousse, .13, 1000),
                    peau=lambda x, y, z, n, c: mele(c * .62, mele(c, rgb("#e4f090"), .50), lisse(n[:, 1] + .5 * nuage3(x * 7, y * 7, z * 7, 2, 1), -.1, 1.1)))
    fleur = m.groupe("#ffffff", k=0, brille=.2, mat=True)
    for r, y, nb, t in ((1.86, -.16, 30, .15), (1.24, .34, 22, .14), (.52, .76, 9, .13)):
        for i in range(nb):
            u = 2 * math.pi * (i + a.uniform(-.3, .3)) / nb
            q = t * a.uniform(.45, 1.5)
            x, z = -.15 + r * math.cos(u), r * math.sin(u)
            vert.oeuf((x, y + q * .4, z), (q * 1.3, q, q * 1.2), teinte=a.choice(["#6f9a3e", "#5c8a45", "#8fb04a", "#4d7a4a"]))
            if a.random() < .6:
                for _ in range(4):
                    c = np.array((x, y + q * .4, z)) + unit(np.array((a.normal(0, .6), 1, a.normal(0, .6) + .5))) * q * 1.25
                    fleur.oeuf(c, (.045, .045, .045), teinte=a.choice(["#ffd45c", "#f8f4e6", "#f2857a"]))
            if a.random() < .35:                                # une liane qui déborde de la terrasse
                for k in range(4):
                    vert.oeuf((-.15 + (r + .20) * math.cos(u), y - .06 - .13 * k, (r + .20) * math.sin(u)), (.075, .085, .075), teinte="#5c8a45")
    tronc = m.groupe("#5a3f2a", k=.05, brille=.05)
    for x, y, z, h, r in ((-.55, .70, -.05, 1.15, .62), (.40, .70, .15, .72, .40), (-1.42, .22, .55, .62, .34)):
        tronc.tube([(x, y - .1, z, .11), (x + .07, y + h * .35, z, .07), (x - .02, y + h * .7, z, .055)])
        for v in (-1, 1):
            tronc.tube([(x + .06, y + h * .40, z, .05), (x + v * r * .5, y + h * .72, z + .1 * v, .03)])
        for i in range(17):
            u, e_ = i * 2.4, math.sqrt((i + .3) / 17)
            q = r * a.uniform(.26, .42)
            vert.oeuf((x + r * 1.05 * e_ * math.cos(u), y + h * .92 + r * .42 * (1 - e_) + a.uniform(-.06, .06), z + r * .95 * e_ * math.sin(u)), (q * 1.15, q * .72, q * 1.1), teinte=a.choice(["#86ab45", "#a4bf55", "#6f9a3e"]))
        for i in range(8):
            u = i * 2.1
            fleur.oeuf((x + r * 1.0 * math.cos(u), y + h * .92 + .10 * math.sin(i * 3), z + abs(r * 1.0 * math.sin(u)) + .06), (.055, .055, .055), teinte="#f0913a")
    return m


# ---------------------------------------------------------------- Grand Lièvre des Plis
@decor("fold_hare")
def plis(s):
    s.fond((-3, "#4f8a72"), (-.4, "#e9f3cf"), (.6, "#bfe3cf"), (1.8, "#6fb3ac"), (3, "#2a6a6c"))
    s.eclairer("#fffbe0", np.exp(-np.hypot(s.u + 1.3, s.v - .7) / .9) * .7)
    a = np.random.default_rng(21)
    for rang, (clair, sombre, y, h) in enumerate((("#cfe6bd", "#9cc8ae", -.35, 1.5), ("#a5d0a0", "#6aa58d", -.55, 1.05), ("#7db57f", "#43806d", -.8, .55))):
        x = -3.4 + rang * .3                                    # des collines pliées dans une feuille
        while x < 3.4:
            l, c = a.uniform(.55, 1.0), h * a.uniform(.55, 1.)
            s.poser(clair, s.forme([(x, y - 2.5), (x, y + .1), (x + l * .45, y + c), (x + l * .55, y - 2.5)]))
            s.poser(sombre, s.forme([(x + l * .45, y + c), (x + l, y + .1), (x + l, y - 2.5), (x + l * .55, y - 2.5)]))
            s.poser("#f6ffe6", s.ligne([(x, y + .1), (x + l * .45, y + c)], .016) * .7)
            x += l
    terre(s, "#8cbf74", "#a9d39a", 1.4, .3, 4)
    for _ in range(60):
        x, y = a.uniform(-3, 3), -2.9 + a.random() ** 1.5 * 1.5
        h = .16 + .10 * (-y - 1)
        s.poser(a.choice(["#4f8f55", "#cfe88f", "#6aa863"]), s.ligne([(x - .05, y), (x, y + h * .5), (x + .07, y + h * .6), (x + .10, y + h)], .014) * .85)


@animal("fold_hare", contre="#f2ffd0", sol=-2.14)
def lievre():
    m = Modele(cap=-28, taille=.88, place=(-.05, -.22, 0))
    def robe(x, y, z, n, c):
        return mele(mele(c, rgb("#a9763f"), lisse(n[:, 1] + .3 * np.sin(x * 5 + y * 3), .55, 1.1) * .6), rgb("#fbf1d8"), lisse(n[:, 1], -.15, -.75) * .8)
    corps = m.groupe("#d8b36a", k=.24, brille=.06, poil=((-1, -.45, 0), .22, 280), peau=robe)
    corps.tube([(-1.55, -.95, 0, .72), (-1.10, -.35, 0, .95), (-.35, .05, 0, .88), (.35, .28, 0, .68), (.85, .62, 0, .48), (1.10, 1.02, 0, .38)], f=.82)
    corps.oeuf((-1.10, -1.02, .55), (.92, .80, .36), (1, -.12, 0), miroir=True)
    corps.oeuf((-2.22, -.95, 0), (.34, .30, .28), teinte="#fdf6e6")
    pattes = m.groupe("#cfa65c", k=.12, brille=.06, poil=((.5, -1, 0), .13, 380))
    pattes.tube([(-1.0, -1.55, .66, .26), (-.35, -1.92, .70, .18), (.10, -1.98, .72, .15)], miroir=True)
    pattes.tube([(.50, .00, .36, .29), (.72, -.75, .38, .165), (.70, -1.45, .38, .12), (.80, -1.92, .38, .125), (1.02, -1.98, .38, .11)], miroir=True)
    tour = Pivot((1.05, 1.35, 0), -24)
    tete = m.groupe("#dcb970", k=.12, brille=.08, pivot=tour, poil=((-1, -.1, 0), .12, 460), peau=lambda x, y, z, n, c: mele(c, rgb("#fbf1d8"), np.maximum(lisse(y, 1.16, .98), .8 * lisse(np.hypot(x - 1.40, y - 1.50), .24, .17))))
    tete.oeuf((1.22, 1.42, 0), (.48, .39, .35), (1, -.20, 0))
    tete.oeuf((1.56, 1.24, 0), (.36, .25, .22), (1, -.35, 0))
    tete.oeuf((1.74, 1.12, .07), (.17, .14, .12), miroir=True)
    nez = m.groupe("#8a4a42", k=.02, brille=.7, mat=True, pivot=tour)
    nez.oeuf((1.90, 1.17, 0), (.06, .05, .075))
    regard(m, (1.38, 1.50, .290), .100, "#a8502c", (.60, .06, .80), pivot=tour)
    for i in range(4):
        m.trait([(1.80, 1.10 - i * .03, .17), (1.98 - i * .04, 1.08 - i * .07, .52), (1.92 - i * .10, .98 - i * .13, .90)], .020, "#fffbe8", miroir=True, pivot=tour)
    def papier(x, y, z, n, c):
        t = np.hypot(x - 1.0, y - 1.7)
        return mele(c, rgb("#7a4b2a"), lisse(t, 1.52, 1.72) * .85) * (1 + .10 * np.sign(n[:, 0]))[:, None]
    oreilles = m.groupe("#ecca86", k=0, brille=.25, peau=papier, taille=(.4, 1, .4))
    dedans = m.groupe("#f0b49c", k=0, brille=.25, peau=papier, taille=(.4, 1, .4))
    for o, dz, l in ((oreilles, 0, .50), (dedans, .05, .37)):
        o.lame((1.10, 1.68, .16 + dz), (.86, 3.42, .42 + dz), l, .02, (.40, .10, 1), "papier", plis=(.05, 5))
        o.lame((.98, 1.70, -.10 + dz), (-.42, 2.92, -.22 + dz), l, .02, (.25, .30, 1), "papier", plis=(.05, 5))
    return m


# ---------------------------------------------------------------- Bélier des Cendres
@decor("cinder_ram")
def ravin(s):
    s.fond((-3, "#1c1414"), (-.8, "#ffb25a"), (-.1, "#ef6a34"), (1.1, "#8f2f2a"), (2.2, "#40202a"), (3, "#201722"))
    n = nuage(s.u * .7, s.v * 1.1 - s.u * .3, 6, 5, .58)
    s.poser("#2a1c22", lisse(n, .48, .72) * lisse(s.v, -.2, 1.3) * .85)
    s.eclairer("#ffcf7a", np.exp(-np.hypot(s.u + .5, s.v + .5) / 1.0) * .8)
    s.poser("#7a2c26", s.crete(-1.0, 1.1, .55, 6, .6) * .85)
    s.poser("#381a1e", s.forme([(-3.2, 2.0), (-2.2, 1.7), (-2.0, .8), (-1.75, .3), (-1.6, -.9), (-3.2, -1.2)], .01) + s.forme([(3.2, 1.6), (2.35, 1.3), (2.1, .3), (1.75, -.2), (1.7, -1.), (3.2, -1.2)], .01))
    terre(s, "#3a2e2d", "#a8482c", 1.8, .8, 5, "#ff9a4c")
    f = np.abs(nuage(s.gx * .75, s.gz * .75, 4, 31) * 2 - 1)
    s.poser("#ff7a2a", lisse(f, .05, .0) * s.par_terre * (1 - s.contact) * .9)
    s.eclairer("#ff6a20", lisse(f, .22, .0) * s.par_terre * .45)


def braises(s):
    a = np.random.default_rng(2)
    for _ in range(70):
        x, y, r = a.uniform(-3, 3), a.uniform(-2.4, 2.4), a.uniform(.008, .022)
        d = np.hypot(s.u - x, s.v - y)
        s.c = s.c + (np.exp(-(d / r) ** 2)[..., None] * rgb("#ffd890") + np.exp(-d / (r * 3))[..., None] * rgb("#ff6a20") * .35) * lisse(np.hypot(x, y), 2.5, 2.1)


@animal("cinder_ram", contre="#ff9a4a", sol=-2.02, devant=braises)
def belier():
    m = Modele(cap=-30, taille=.92, place=(-.22, .02, 0))
    def boucles(x, y, z):
        w = nuage3(x * 1.6, y * 1.6, z * 1.6, 2, 3) * 2.2
        return .13 * (.5 + .5 * np.sin(x * 9.5 + w * 3) * np.sin(y * 9.5 - w * 2) * np.sin(z * 9.5 + w)) ** .7
    laine = m.groupe("#6a6462", k=.28, relief=boucles, amp=.13, brille=.05, poil=(lambda x, y, z: np.stack([np.sin(y * 9 + z * 4), -.4 + np.cos(x * 9), np.sin(x * 8)], -1), .13, 420),
                     peau=lambda x, y, z, n, c: mele(mele(c, rgb("#c9c0b8"), lisse(n[:, 1], .2, 1.) * .42), rgb("#2c2627"), lisse(y, .1, -.8) * .6))
    laine.tube([(-1.65, .18, 0, .84), (-.85, .30, 0, .98), (.05, .28, 0, .96), (.80, .38, 0, .86), (1.30, .72, 0, .66)], f=.9)
    laine.oeuf((1.62, 1.28, 0), (.36, .26, .30))
    laine.oeuf((-2.45, .20, 0), (.24, .34, .20))
    face = m.groupe("#3b3535", k=.12, brille=.22, poil=((-.6, .5, 0), .10, 380), taille=(.6, .5, .3), peau=lambda x, y, z, n, c: mele(c, rgb("#8f8580"), lisse(x, 2.28, 2.52) * .8))
    face.tube([(1.55, 1.05, 0, .37), (1.92, .92, 0, .33), (2.26, .60, 0, .235), (2.42, .42, 0, .20)], f=.88)
    face.lame((1.48, 1.08, .34), (1.22, .82, .92), .13, .03, (.3, .8, .4), "feuille", creux=.05, miroir=True)
    nez = m.groupe("#141011", k=.02, brille=.9, mat=True)
    nez.oeuf((2.56, .46, .07), (.05, .035, .04), miroir=True)
    regard(m, (1.98, .98, .275), .068, "#ff8a2a")
    def anneaux(x, y, z):
        t = np.arctan2(y - 1.02, x - 1.42)
        return .035 * np.abs(np.sin(t * 15))
    corne = m.groupe("#cdb491", k=.02, brille=.55, relief=anneaux, amp=.035, taille=(.5, .5, .2),
                     peau=lambda x, y, z, n, c: mele(c, rgb("#5a4436"), lisse(np.abs(np.sin(np.arctan2(y - 1.02, x - 1.42) * 15)), .35, .05) * .75))
    q = []
    for i in range(26):                                          # la corne s'enroule et s'écarte
        t = i / 25
        an = math.radians(62 + 505 * t)
        r = .74 - .52 * t
        q.append((1.42 + r * math.cos(an), 1.02 + r * math.sin(an), .30 + .20 * t + .34 * math.sin(t * math.pi * .5), .235 * (1 - t) ** .75 + .03))
    corne.tube(q, miroir=True, pas=.06)
    for x, z, dx in ((.95, .46, .06), (-1.40, .48, -.10)):
        p = m.groupe("#3b3535", k=.08, brille=.15, poil=((0, -1, 0), .12, 300))
        p.tube([(x, -.35, z, .30), (x + dx, -1.0, z, .175), (x + dx * .4, -1.42, z, .125), (x + dx, -1.82, z, .13)], miroir=True)
        s = m.groupe("#1c1718", k=.03, brille=.7, taille=(0, 1, 0))
        for t in (-.075, .075):
            s.tube([(x + dx, -1.84, z + t, .12), (x + dx + .16, -2.04, z + t, .09)], miroir=True)
    return m


# ---------------------------------------------------------------- Cerf-Carillon
@decor("bell_stag")
def cite_sans_memoire(s):
    s.fond((-3, "#1d1b3a"), (-.5, "#a99ad0"), (.4, "#7b78bd"), (1.6, "#3f4588"), (3, "#1a1d48"))
    s.astre(.72, 1.02, .92, "#dfe2ff", .7, .95)
    m = lisse(nuage(s.u * 1.6, s.v * 1.6, 5, 4), .45, .65) * lisse(np.hypot(s.u - .72, s.v - 1.02), .93, .88)
    s.poser("#b2b6ea", m * .45)
    def arche(x, y, l, h, teinte, f):
        b = s.forme([(x - l, y), (x - l, y + h), (x + l, y + h), (x + l, y)])
        cr = np.maximum(s.forme([(x - l * .62, y), (x - l * .62, y + h * .52), (x + l * .62, y + h * .52), (x + l * .62, y)]), lisse(np.hypot(s.u - x, s.v - y - h * .52), l * .62 + .008, l * .62 - .008) * (s.v > y + h * .5))
        s.poser(teinte, np.clip(b + s.forme([(x - l * 1.1, y + h), (x - l * 1.1, y + h * 1.05), (x + l * 1.1, y + h * 1.05), (x + l * 1.1, y + h)]) - cr, 0, 1) * f)
    for x, h in ((-2.6, 1.7), (-1.9, 1.3), (-1.2, .9), (1.5, .8), (2.15, 1.2), (2.85, 1.75)):
        arche(x, -.5, .33, h, "#6a66ab", .75)
    for x, h in ((-2.45, 2.6), (2.55, 2.4)):
        arche(x, -.75, .55, h, "#35336d", .92)
        s.poser("#35336d", s.forme([(x - .6, h - .75), (x, h + .15), (x + .6, h - .75)]) * .92)
    s.poser("#cfc6f2", lisse(-np.abs(s.v + .45), -.4, 0) * .45)
    terre(s, "#34315f", "#8f86c4", 1.2, .5, 8, "#a99ad0")
    x_, z_ = s.gx / 1.1, s.gz / 1.6                              # les dalles de la rue
    j = np.minimum(np.abs(x_ + .5 * (np.floor(z_) % 2) - np.round(x_ + .5 * (np.floor(z_) % 2))) * 1.1, np.abs(z_ - np.round(z_)) * 1.6)
    s.poser("#1c1a3c", lisse(j, .05, .015) * s.par_terre * (1 - s.loin) * .7)


@animal("bell_stag", contre="#c9ccff", sol=-2.30)
def cerf():
    m = Modele(cap=-30, taille=.75, place=(-.30, -.62, 0))
    a = np.random.default_rng(2)
    def robe(x, y, z, n, c):
        tache = 0
        for i in range(16):
            tx, ty = -1.7 + (i % 8) * .36 + .1 * math.sin(i * 5), .92 - .28 * (i // 8) - .05 * math.cos(i * 3)
            tache = np.maximum(tache, lisse(np.hypot(x - tx, y - ty), .075, .05))
        c = mele(c, rgb("#f0dca8"), np.maximum(tache * .9, lisse(n[:, 1], -.2, -.8) * .75))
        return mele(c, rgb("#5f4420"), lisse(n[:, 1], .75, 1.) * .45)
    corps = m.groupe("#a07a3c", k=.22, brille=.16, poil=((-1, -.25, 0), .14, 320), peau=robe)
    corps.tube([(-1.75, .55, 0, .46), (-1.15, .62, 0, .56), (-.3, .56, 0, .54), (.5, .62, 0, .60), (.98, .82, 0, .52)], f=.80)
    corps.tube([(.92, .85, 0, .46), (1.30, 1.42, 0, .31), (1.42, 1.98, 0, .23), (1.50, 2.22, 0, .22)], f=.84)
    for i in range(16):                                         # fanon de poil clair sous le cou
        t = i / 15
        corps.tube([(1.30 + .28 * t, .75 + 1.05 * t, 0, .14 - .05 * t), (1.44 + .22 * t, .45 + 1.08 * t, a.normal(0, .06), .02)], teinte="#e6cf98")
    tour = Pivot((1.50, 2.25, 0), -14)
    tete = m.groupe("#a9834a", k=.10, pivot=tour, brille=.18, poil=((-1, .2, 0), .09, 460), peau=lambda x, y, z, n, c: mele(mele(c, rgb("#f0dca8"), lisse(n[:, 1], -.1, -.7) * .8), rgb("#2a1c10"), lisse(x, 2.24, 2.33)))
    tete.tube([(1.50, 2.30, 0, .235), (1.75, 2.24, 0, .205), (2.08, 2.08, 0, .135), (2.26, 2.00, 0, .115)], f=.84)
    tete.lame((1.40, 2.42, .18), (1.02, 2.50, .66), .13, .025, (.3, .7, .6), "feuille", creux=.05, miroir=True)
    regard(m, (1.77, 2.34, .165), .060, "#c98a3a", (.55, .1, .83), pivot=tour)
    corps.lame((-2.12, .78, 0), (-2.42, .35, 0), .14, .06, (-.7, .4, 0), "feuille", teinte="#f0dca8")
    pattes = m.groupe("#8f6a33", k=.09, brille=.14, poil=((0, -1, 0), .11, 340), taille=(.2, 1, 0), peau=lambda x, y, z, n, c: mele(c, rgb("#3b2917"), lisse(y, -1.1, -1.9) * .8))
    pattes.tube([(.78, .45, .30, .29), (.98, -.42, .32, .145), (.94, -1.25, .32, .085), (.98, -2.0, .32, .10)])
    pattes.tube([(.78, .45, -.30, .29), (1.42, -.12, -.32, .14), (1.36, -.82, -.32, .085), (1.18, -1.30, -.32, .095)])
    pattes.tube([(-1.45, .40, .32, .38), (-1.22, -.38, .34, .20), (-1.66, -1.02, .34, .10), (-1.52, -2.0, .34, .10)], miroir=True)
    sabot = m.groupe("#1d150f", k=.02, brille=.8)
    for x, y, z in ((1.0, -2.10, .32), (1.12, -1.42, -.32), (-1.50, -2.10, .34), (-1.50, -2.10, -.34)):
        for t in (-.045, .045):
            sabot.tube([(x, y + .05, z + t, .075), (x + .11, y - .12, z + t, .055)])
    # Bois ajourés : deux cornes en lyre, leurs barreaux et leurs cloches.
    bois = m.groupe("#e0b765", k=.03, brille=1.0, taille=(.4, 1, .2))
    cloche = m.groupe("#ffcf6e", k=0, brille=1.8, taille=(0, 1, 0), peau=lambda x, y, z, n, c: (c, c * .14))
    for sg in (-1, 1):
        lyre = courbe([(1.42, 2.46, .13 * sg, .085), (1.20, 2.86, .42 * sg, .080), (1.02, 3.32, .92 * sg, .070), (1.08, 3.82, 1.10 * sg, .055), (1.38, 4.12, .86 * sg, .035), (1.62, 4.16, .62 * sg, .015)], .05)
        bois.tube(lyre[::3], pas=.2)
        second = courbe([(1.46, 2.50, .13 * sg, .06), (1.72, 2.90, .34 * sg, .055), (1.86, 3.30, .62 * sg, .045), (2.10, 3.58, .70 * sg, .015)], .05)
        bois.tube(second[::3], pas=.2)
        arriere = courbe([(1.14, 2.96, .50 * sg, .055), (.72, 3.14, .74 * sg, .05), (.42, 3.50, .90 * sg, .035), (.44, 3.80, .86 * sg, .012)], .05)
        bois.tube(arriere[::3], pas=.2)
        n = len(lyre)
        for t, u in ((.30, .55), (.45, .72), (.60, .88)):        # barreaux
            p, q = lyre[int(t * n)], second[int(min(.98, u) * len(second)) - 1]
            bois.tube([(*p[:3], .028), (*((p[:3] + q[:3]) / 2 + (0, -.05, 0)), .024), (*q[:3], .028)], pas=.3)
        for p, l, r in ((lyre[int(.52 * n)], .30, .135), (lyre[int(.80 * n)], .22, .11), (second[int(.55 * len(second))], .24, .105), (second[-6], .20, .09), (arriere[int(.45 * len(arriere))], .30, .13), (arriere[-8], .20, .09)):
            x, y, z = p[:3]
            bois.tube([(x, y, z, .014), (x, y - l, z, .014)])
            cloche.tour((x, y - l, z), (0, -1, 0), ((-.02, .02), (.0, r * .40), (r * .35, r * .62), (r * 1.1, r * .72), (r * 1.6, r * 1.0), (r * 1.75, r * 1.12), (r * 1.80, r * 1.0)))
            cloche.oeuf((x, y - l - r * 1.95, z), (r * .26, r * .26, r * .26))
    for i, (x, y) in enumerate(((1.10, 1.02), (1.30, .98), (1.48, 1.06))):      # grelots au collier
        cloche.oeuf((x + .10, y - .16, .30 - .12 * i), (.075, .075, .075))
    return m


# ---------------------------------------------------------------- Lynx des Astres
@decor("star_lynx")
def crete_de_nuit(s):
    s.fond((-3, "#0c1430"), (-.6, "#5a78b8"), (.3, "#2d4590"), (1.5, "#141f5a"), (3, "#0a0f33"))
    d = (s.v - .55 - .42 * s.u) * .9                              # la voie des astres
    n = nuage(s.u * 1.1, s.v * 1.1, 6, 15, .6)
    s.eclairer("#b9a5ff", np.exp(-(d / .62) ** 2) * lisse(n, .30, .75) * .85)
    s.eclairer("#7fe0ff", np.exp(-((d + .18) / .28) ** 2) * lisse(n, .42, .78) * .7)
    s.etoiles(230, 3, -.8, gros=.026)
    s.etoiles(16, 6, 0, gros=.055)
    s.poser("#3a4f8c", s.crete(-1.5, .35, .7, 4, .58) * .8)
    s.poser("#dfeaff", s.crete(-1.5, .35, .7, 4, .58) * lisse(nuage(s.u * 4, s.v * 6, 4, 2) + s.v * .8, .35, .6) * .5)
    s.poser("#141d45", s.crete(-2.3, -.45, .6, 8, .58) * .95)


@animal("star_lynx", contre="#a9c8ff", sol=-9.)
def lynx():
    m = Modele(cap=-30, taille=.94, place=(-.05, .20, 0))
    etoiles = [(-1.75, .55), (-1.38, .82), (-1.02, .50), (-.62, .74), (-.30, .36), (.10, .66), (.48, .84), (.80, .48), (1.12, .72), (-.98, .10), (-.55, -.02), (.42, .22)]
    liens = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (2, 9), (9, 10), (10, 4), (5, 11), (11, 7)]
    def ciel(x, y, z, n, c):
        c = mele(c, rgb("#fbeed8"), np.maximum(lisse(n[:, 1], -.2, -.75), lisse(y, -.75, -1.3) * .3) * .85)
        c = mele(c, rgb("#6a5a56"), lisse(n[:, 1], .2, .95) * .55)
        taches = lisse(nuage3(x * 5.5, y * 5.5, z * 5.5, 2, 4), .62, .70) * lisse(y, .5, -.1)
        c = mele(c, rgb("#5d4630"), taches * .7)
        l = np.zeros_like(x)
        for i, j in liens:
            (ax, ay), (bx, by) = etoiles[i], etoiles[j]
            t = np.clip(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
            l = np.maximum(l, lisse(np.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)), .020, .008) * .55)
        for k, (ax, ay) in enumerate(etoiles):
            dx, dy = np.abs(x - ax), np.abs(y - ay)
            r = .050 if k % 3 else .068
            l = np.maximum(l, np.clip(np.exp(-(dx * dy) / (r * r * .16) - (dx + dy) / (r * 1.5)) * 1.5, 0, 1))
        return mele(c, rgb("#eaf6ff"), l), l[:, None] * rgb("#9fd4ff") * .85
    corps = m.groupe("#c2a27a", k=.22, brille=.08, poil=((-1, -.25, 0), .17, 300), peau=ciel)
    corps.tube([(-1.70, .28, 0, .50), (-1.10, .36, 0, .58), (-.3, .28, 0, .54), (.5, .34, 0, .60), (1.05, .46, 0, .54), (1.42, .72, 0, .42)], f=.80)
    corps.oeuf((-1.45, -.02, .34), (.52, .52, .26), miroir=True)
    corps.oeuf((.88, .08, .34), (.36, .52, .24), miroir=True)
    corps.tube([(-2.08, .50, 0, .18), (-2.42, .66, .04, .155), (-2.72, .96, .06, .15), (-2.80, 1.14, .06, .13)])
    bout = m.groupe("#1d1a24", k=.05, brille=.1, poil=((-.3, 1, 0), .14, 500))
    bout.tube([(-2.76, 1.04, .06, .165), (-2.84, 1.28, .06, .13)])
    pattes = m.groupe("#b8966c", k=.12, brille=.08, poil=((0, -1, 0), .12, 380), peau=lambda x, y, z, n, c: mele(mele(c, rgb("#5d4630"), lisse(nuage3(x * 5.5, y * 4, z * 5.5, 2, 4), .62, .70) * .6), rgb("#fbeed8"), lisse(y, -1.05, -1.4) * .6))
    #            devant près, devant loin, arrière près, arrière loin
    for z, q in ((.34, [(.90, -.10), (1.02, -.70), (.86, -1.28)]), (-.34, [(.92, -.10), (1.50, -.60), (1.62, -1.16)]),
                 (.36, [(-1.45, -.20), (-1.12, -.78), (-1.58, -1.28)]), (-.36, [(-1.45, -.20), (-1.60, -.80), (-2.06, -1.22)])):
        pattes.tube([(*q[0], z, .27), (*q[1], z, .175), (*q[2], z, .15)])
        x, y = q[2]
        pattes.oeuf((x + .13, y - .10, z), (.26, .15, .21))
        for t in (-1, -.33, .33, 1):
            pattes.oeuf((x + .32 - .04 * t * t, y - .13, z + t * .14), (.10, .09, .065))
    tour = Pivot((1.55, .95, 0), -30, 0, 0)
    def masque(x, y, z, n, c):                                   # museau et gorge clairs, joues rayées, contour des yeux
        w = np.abs(z)
        blanc = np.maximum(lisse(np.hypot((x - 2.06) * .8, (y - .84) * 1.1, ) + w * .25, .24, .15), lisse(y, .74, .60))
        blanc = np.maximum(blanc, .8 * lisse(np.hypot((y - 1.17) * 1.1, w - .22), .20, .15) * lisse(x, 1.70, 1.85))
        c = mele(c, rgb("#fff4e2"), blanc * .92)
        raie = np.minimum(np.abs(y - .98 + (w - .30) * .9), np.abs(y - .86 + (w - .30) * .9))
        noir = lisse(raie, .030, .010) * lisse(w, .27, .33) * lisse(x, 1.45, 1.6)
        noir = np.maximum(noir, lisse(np.abs(w - .10 - (y - 1.25) * .25), .026, .008) * lisse(y, 1.26, 1.33))
        return mele(c, rgb("#33241f"), noir * .85)
    tete = m.groupe("#c9aa82", k=.09, brille=.10, poil=((-1, -.10, 0), .11, 460), peau=masque, pivot=tour)
    tete.oeuf((1.68, 1.10, 0), (.48, .47, .54))
    tete.oeuf((1.98, .88, .105), (.18, .145, .15), miroir=True)
    tete.oeuf((1.96, .73, 0), (.14, .10, .13))
    tete.tube([(1.90, 1.20, 0, .14), (2.10, 1.00, 0, .085)])
    nez = m.groupe("#9a4c48", k=.02, brille=.9, mat=True, pivot=tour)
    nez.oeuf((2.18, .985, 0), (.045, .045, .080))
    poils_ = m.groupe("#f6ead2", k=0, brille=.08, pivot=tour)
    for i in range(13):                                          # favoris
        t = i / 12
        poils_.lame((1.66 - .04 * t, 1.02 - .36 * t, .40 - .16 * t), (1.52 - .04 * t, .74 - .58 * t, .78 - .42 * t), .080, .018, (.8, 0, .6), "feuille", miroir=True, teinte=["#f8eed8", "#c9aa82", "#f8eed8", "#3a2a22"][i % 4])
    tete.lame((1.58, 1.34, .27), (1.50, 1.98, .46), .25, .03, (1, .1, .15), "feuille", creux=.09, miroir=True)
    creux = m.groupe("#6a4a40", k=0, brille=.05, pivot=tour)
    creux.lame((1.66, 1.44, .30), (1.57, 1.86, .43), .13, .02, (1, .1, .15), "feuille", creux=.06, miroir=True)
    plumet = m.groupe("#1d1a24", k=.02, brille=.1, pivot=tour)
    for t in (-.05, 0, .05):
        plumet.tube([(1.50, 1.92, .45, .038), (1.44, 2.18, .50 + t, .028), (1.34, 2.40, .52 + t * 2.4, .004)], miroir=True)
    regard(m, (2.02, 1.17, .215), .125, "#7fdcff", (.90, .02, .42), 1.2, pivot=tour)
    for i in range(4):
        m.trait([(2.08, .88 - i * .03, .20), (2.16 - i * .03, .85 - i * .07, .56), (2.04 - i * .07, .74 - i * .12, .92)], .018, "#ffffff", miroir=True, pivot=tour)
    rocher(m, "#6a74a0", [((.2, -2.02, 0), (1.5, .72, 1.3)), ((1.7, -2.02, -.1), (1.2, .72, 1.2)), ((-1.5, -1.98, .1), (1.3, .70, 1.2)), ((-3.1, -2.20, -.2), (1.2, .80, 1.1)), ((3.1, -2.25, -.3), (1.3, .75, 1.1)), ((-.4, -3.0, .3), (2.8, .9, 1.4)), ((2.4, -3.1, .2), (2.2, 1.0, 1.4)), ((-3.2, -3.2, .1), (1.8, 1.1, 1.3))], 12)
    return m


# ---------------------------------------------------------------- Porte-Graines d'Oréa
def aigrette(m, p, v, l, r, a, n=26):
    """Une graine de pissenlit : la tige, puis son ombrelle de soies."""
    p, v = np.array(p, float), unit(np.array(v, float))
    f = p + v * l
    m.trait([p, p + v * l * .5 + np.array((0, .03, 0)), f], .034, "#7f8c3e")
    u = unit(np.cross(v, (.3, .2, 1)))
    w = np.cross(v, u)
    soies = []
    for k in range(n):                                           # une boule de soies autour du bout de la tige
        c = 1 - 1.62 * (k + .5) / n
        t = k * 2.399963
        d = v * c + (u * math.cos(t) + w * math.sin(t)) * math.sqrt(1 - c * c)
        soies.append((f, f + d * r * .6, f + d * r * a.uniform(.92, 1.06)))
    for q in soies:
        m.trait(q, .055, "#a58f4e", lot=f)
    for q in soies:
        m.trait(q, .020, "#fffdf0", lot=f)
        d = unit(q[2] - q[0])
        for s_ in (-1, 1):                                       # le bout de la soie se divise
            m.trait([q[2], q[2] + (d * .6 + np.cross(v, d) * s_ + np.array((0, .1, 0))) * r * .17], .018, "#ffffff", lot=f)


@decor("seed_carrier")
def prairie(s):
    s.fond((-3, "#5f7a35"), (-.5, "#fdf0ae"), (.5, "#ffe59a"), (1.6, "#e9b96a"), (3, "#a56a4a"))
    s.eclairer("#fffbe0", np.exp(-np.hypot(s.u - .3, s.v - .3) / 1.2) * .9)
    s.poser("#d3c274", s.crete(-.45, .35, 1.2, 9) * .6)
    s.poser("#a5ab54", s.crete(-.7, .0, .8, 5) * .7)
    a = np.random.default_rng(14)
    terre(s, "#6d8a3a", "#d9cf78", 2., .5, 6, "#f0dc8a")
    for _ in range(130):
        x, y = a.uniform(-3, 3), -2.9 + a.random() ** 1.5 * 2.1
        h = .25 + .22 * (-y - .5)
        s.poser(a.choice(["#4d6d2f", "#8fa844", "#d8cf74", "#6f8a3a"]), s.ligne([(x, y), (x + a.normal(0, .05), y + h * .6), (x + a.normal(0, .12), y + h)], .012) * .85)
    for _ in range(12):                                          # aigrettes emportées
        x, y, r = a.uniform(-2.3, 2.3), a.uniform(.5, 2.2), a.uniform(.07, .15)
        m = s.ligne([(x, y), (x - r * .4, y - r * 1.6)], .010)
        for k in range(7):
            t = math.radians(20 + k * 23)
            m = np.maximum(m, s.ligne([(x, y), (x + r * math.cos(t), y + r * math.sin(t))], .008))
        s.poser("#ffffff", m * .85)


@animal("seed_carrier", contre="#fff6c0", sol=-1.72)
def porte_graines():
    m = Modele(cap=-32, taille=1.02, place=(-.05, -.08, 0))
    a = np.random.default_rng(9)
    corps = m.groupe("#d9c27a", k=.20, brille=.05, poil=((-1, -.2, 0), .15, 360), peau=lambda x, y, z, n, c: mele(mele(c, rgb("#fff6dc"), lisse(n[:, 1], -.05, -.7) * .9), rgb("#8f7238"), lisse(n[:, 1], .4, 1.) * .5))
    corps.oeuf((-.55, -.55, 0), (1.05, .82, .80), (1, .10, 0))
    corps.oeuf((.28, -.38, 0), (.66, .66, .62))
    tour = Pivot((.85, .1, 0), -20)
    tete = m.groupe("#e3cf8c", k=.14, pivot=tour, brille=.06, poil=((-1, .1, 0), .12, 460), peau=lambda x, y, z, n, c: mele(mele(c, rgb("#fff9e8"), np.maximum(lisse(y, .02, -.18), lisse(np.hypot(x - 1.10, y - .36), .24, .15))), rgb("#a5823f"), lisse(np.abs(z), .11, .05) * lisse(y, .3, .5) * .8))
    tete.oeuf((.92, .16, 0), (.58, .52, .54))
    tete.oeuf((1.36, -.02, .0), (.24, .18, .22))
    nez = m.groupe("#4a2a24", k=.02, brille=1.2, mat=True, pivot=tour)
    nez.oeuf((1.59, .06, 0), (.065, .055, .08))
    regard(m, (1.24, .27, .385), .135, "#6a9a3c", (.68, .06, .73), pivot=tour)
    feuille = m.groupe("#8fae4a", k=0, brille=.25, taille=(.5, .8, .3), pivot=tour)
    feuille.lame((.68, .52, .30), (.22, 1.12, .66), .21, .022, (.6, .3, .7), "feuille", creux=.06, miroir=True)
    feuille.lame((.90, .66, 0), (1.12, 1.22, .10), .13, .018, (.8, .2, .5), "feuille", creux=.04, teinte="#a9c45c")
    feuille.lame((.86, .66, 0), (.72, 1.12, -.16), .11, .018, (.8, .2, .5), "feuille", creux=.04, teinte="#7f9c40")
    pattes = m.groupe("#c2a65c", k=.08, brille=.06, poil=((0, -1, 0), .09, 420))
    for x, z in ((.52, .36), (-1.05, .44)):
        pattes.tube([(x, -.80, z, .25), (x + .05, -1.32, z, .17), (x + .10, -1.60, z, .165)], miroir=True)
        pattes.oeuf((x + .20, -1.64, z), (.23, .11, .17), miroir=True)
    graine = m.groupe("#7a4f2a", k=0, brille=.4)
    for i in range(44):                                         # le manteau, du col à la croupe
        t, q = a.uniform(0, 1), a.uniform(-1.45, 1.45)
        c = np.array((.42 - 1.95 * t, -.50, 0))
        n = unit(np.array((-.25 - .75 * t, math.cos(q), math.sin(q))))
        p = c + n * np.array((.55, .80, .78))
        aigrette(m, p, n + a.normal(0, .14, 3) + np.array((-.15, .12, 0)), a.uniform(.20, .62), a.uniform(.25, .36), a)
        graine.oeuf(p + n * .06, (.09, .035, .035), n)
    return m


# ---------------------------------------------------------------- Lichen-Voile
@decor("lichen_veil")
def galerie(s):
    s.fond((-3, "#07181b"), (-1, "#123a3d"), (.4, "#1f5a56"), (1.6, "#123a40"), (3, "#071a20"))
    s.eclairer("#9fe6b0", np.exp(-np.hypot(s.u * .9, s.v - .3) / 1.1) * .55)
    a = np.random.default_rng(6)
    for t, y0, f in (("#174a49", .2, .8), ("#0e3135", .7, .9), ("#081d22", 1.35, .95)):      # stalactites
        for _ in range(9):
            x, l, h = a.uniform(-3, 3), a.uniform(.08, .26), a.uniform(.4, 1.5)
            s.poser(t, s.forme([(x - l, 3), (x - l * .3, 3 - (3 - y0) * .55), (x, y0 + h * .5), (x + l * .3, 3 - (3 - y0) * .6), (x + l, 3)], .008) * f)
    for t, y0, f in (("#174a49", -1.1, .8), ("#0a2529", -1.7, .95)):
        s.poser(t, s.crete(y0 - .8, y0 + .3, .5, int(-y0 * 10)) * f)
    for _ in range(60):                                         # lichens qui luisent au loin
        x, y, r = a.uniform(-2.6, 2.6), a.uniform(-2.4, 2.2), a.uniform(.01, .035)
        if abs(x) + abs(y) * .4 < 1.6:
            continue
        s.eclairer(a.choice(["#b8ffb0", "#7fffd8", "#fff3a0"]), np.exp(-np.hypot(s.u - x, s.v - y) / r) * .9)


@animal("lichen_veil", contre="#a8ffd8", sol=-9.)
def voile_de_lichen():
    m = Modele(cap=-20, tangage=10, roulis=-24, taille=1.0, place=(.10, .34, 0))
    long_, haut = 3.7, 1.75
    rayon = lambda h: 1.22 * np.sqrt(np.clip(1 - (1 - np.clip(h / .30, 0, 1)) ** 2, 1e-4, 1)) + 1.05 * np.clip(h - .42, 0, 1) ** 1.7
    derive = lambda h: -1.35 * h ** 1.7
    def plis_(h, t):
        o = np.sin(9 * t + 2.2 * np.sin(t * 2) + h * 2.5) * .13 * lisse(h, .10, .75) + np.sin(23 * t + h * 5) * .05 * lisse(h, .60, 1.)
        return 1 + o, .84 + .10 * np.sin(3 * t + .8) + .035 * np.sin(18 * t)
    def peau(x, y, z, n, c):
        h = (haut - y) / long_
        t = np.arctan2(z, x - derive(np.clip(h, 0, 1.2)))
        _, bas = plis_(h, t)
        q = h / bas
        nerf = np.abs(np.sin(16 * t + 2.6 * nuage3(x * .9, y * .9, z * .9, 3, 4)))
        c = mele(c, rgb("#4f7f62"), lisse(nerf, .30, .05) * lisse(q, .05, .3) * .65)
        rose = nuage3(x * 2.1, y * 2.1, z * 2.1, 3, 21)
        rosette = lisse(rose, .55, .59) * lisse(rose, .68, .63)
        c = mele(c, rgb("#f0f6c4"), rosette * .7)
        c = c * (.74 + .5 * nuage3(x * 5, y * 5, z * 5, 3, 9))[:, None]
        ourlet = lisse(q, .93, .985)
        dedans = lisse((n * unit(np.stack([x - derive(np.clip(h, 0, 1.2)), np.zeros_like(x), z], -1))).sum(1), .1, -.2)
        c = mele(mele(c, c * .45, dedans * .6), rgb("#fbffd6"), ourlet * .85)
        return c, rgb("#8fe89a") * (.02 + .08 * lisse(q, .3, 1.) + .20 * ourlet + .05 * rosette)[:, None]
    voile = m.groupe("#a9c98e", k=.02, brille=.14, peau=peau, taille=(.2, 1, .2))
    voile.rideau((0, haut, 0), long_, rayon, derive, plis_, .022)
    spores = m.groupe("#fdffce", k=0, brille=.5, mat=True, peau=lambda x, y, z, n, c: (c, c * .22))
    for i in range(38):
        t = 2 * math.pi * i / 38
        h = float(plis_(np.array(.9), np.array(t))[1])
        r = rayon(h) * float(plis_(np.array(h), np.array(t))[0])
        spores.oeuf((derive(h) + r * math.cos(t), haut - h * long_, r * math.sin(t)), (.036 + .016 * (i % 3),) * 3)
    a = np.random.default_rng(3)
    for i in range(15):                                          # filaments qui traînent, une spore au bout
        t = 2 * math.pi * i / 15
        r, l, o = a.uniform(.2, .9), a.uniform(1.0, 1.7), a.uniform(0, 6)
        q = [(derive(.8) + r * math.cos(t) - .55 * k ** 1.3 + .08 * math.sin(o + k * 3), haut - .75 * long_ - l * k, r * math.sin(t) + .10 * math.cos(o + k * 3)) for k in np.linspace(0, 1, 7)]
        m.trait(q, .040, "#cfeab0")
        spores.oeuf(q[-1], (.05, .05, .05))
    regard(m, (1.02, 1.12, .40), .115, "#2f7f6f", (.72, .10, .68))
    for z in (-1, 1):                                           # deux palpes en crosse
        m.trait([(.42, 1.66, .24 * z), (.80, 2.02, .40 * z), (1.22, 2.02, .52 * z), (1.36, 1.80, .54 * z)], .062, "#d8efb4")
        spores.oeuf((1.36, 1.78, .54 * z), (.075, .075, .075))
    return m


# ---------------------------------------------------------------- Goéland de brume
@decor("mist_gull")
def port_dans_la_brume(s):
    s.fond((-3, "#3b6b84"), (-1.2, "#86adbd"), (.2, "#a5c4cd"), (1.6, "#6f9db4"), (3, "#34647f"))
    s.astre(1.35, 1.25, .30, "#fff0d0", .8, .55)
    s.poser("#6f98aa", s.crete(-1.3, -.55, 1.3, 7) * .7)
    s.poser("#5b8497", s.forme([(-2.05, -1.2), (-1.93, .75), (-1.67, .75), (-1.55, -1.2)]) * .9)       # le phare
    s.poser("#5b8497", s.forme([(-2.02, .74), (-2.02, .82), (-1.58, .82), (-1.58, .74)]) * .9)
    s.poser("#fff2c0", s.forme([(-1.90, .82), (-1.90, 1.02), (-1.70, 1.02), (-1.70, .82)]))
    s.poser("#5b8497", s.forme([(-1.98, 1.02), (-1.80, 1.22), (-1.62, 1.02)]) * .9)
    s.eclairer("#fff2c0", s.forme([(-1.8, .92), (3, 1.75), (3, .75)], .05) * np.exp(-(s.u + 1.8) / 1.8) * .7)
    s.eclairer("#fff2c0", np.exp(-np.hypot(s.u + 1.8, s.v - .92) / .22) * .9)
    for x, h, l in ((.7, 1.05, .42), (1.75, 1.35, .52), (-.75, .7, .30)):                  # mâts des barques
        y = -1.45
        s.poser("#3f6a80", s.forme([(x - l, y + .12), (x - l * .75, y - .10), (x + l * .75, y - .10), (x + l * 1.05, y + .16)]) * .85)
        s.poser("#3f6a80", s.ligne([(x, y), (x, y + h)], .022) * .85)
        s.poser("#4f7b90", s.forme([(x + .03, y + h * .95), (x + .03, y + .22), (x + l * .9, y + .28)]) * .8)
    s.poser("#4c7d94", lisse(-1.5 - s.v, 0, .05) * .85)
    b = nuage(s.u * .45, s.v * 1.7, 5, 9)
    s.poser("#e6f0f0", lisse(b, .42, .72) * lisse(s.v, .6, -1.5) * .85)


def brume_devant(s):
    b = nuage(s.u * .5 + 7, s.v * 2.1, 5, 19)
    f = lisse(b, .48, .74) * lisse(s.v, -.7, -2.2) * lisse(np.hypot(s.u, s.v), 2.5, 2.35) * .8
    s.c = mele(s.c, rgb("#e6f0f0"), f)


def bouts_estompes(x, y, z):
    return .06 + .94 * lisse(y + .25 * np.abs(z) - .15 * x, 3.05, 1.75)


@animal("mist_gull", contre="#ffffff", sol=-9., devant=brume_devant, estompe=bouts_estompes)
def goeland():
    m = Modele(cap=-30, tangage=6, roulis=8, taille=1.06, place=(-.10, -.72, 0))
    a = np.random.default_rng(8)
    axe = courbe([(-1.45, .10, 0, .12), (-.95, .06, 0, .28), (-.25, .0, 0, .39), (.40, .05, 0, .36), (.82, .22, 0, .25), (1.10, .38, 0, .21)], .08)
    corps = m.groupe("#eef0ee", k=.16, brille=.12, poil=((-1, 0, 0), .13, 320))
    corps.tube(axe[::2], f=.90, pas=.3)
    corps.oeuf((1.22, .44, 0), (.30, .25, .235))
    bec = m.groupe("#f0b23c", k=.05, brille=1.0, peau=lambda x, y, z, n, c: mele(c, rgb("#d8432c"), lisse(np.hypot(x - 1.76, y - .28), .08, .05)))
    bec.tube([(1.44, .42, 0, .10), (1.70, .38, 0, .072), (1.88, .32, 0, .048), (1.93, .22, 0, .012)], f=.75)
    regard(m, (1.36, .50, .170), .050, "#f3c04a")
    #      épaule, coude, poignet, main ; les deux ailes levées
    os = [(.40, .22, .22), (.62, .92, .62), (.42, 1.72, .98), (-.28, 2.52, 1.28), (-.92, 3.02, 1.42)]
    nor = (.12, -.38, 1)
    al = m.groupe("#c9d3d6", k=0, brille=.16, taille=(.2, 1, .2))
    for z, longs, large, sens, t, part in ((0, (.95, 1.0, 1.10, 1.25, 1.05), .125, ((-1, -.30, -.05), (-.86, .52, .18)), ["#e6ecec", "#d6dfe1"], (.04, 1)),
                                           (.05, (.62, .64, .68, .70, .58), .115, ((-1, -.25, -.05), (-.90, .42, .16)), ["#b3c1c7", "#bfcbd0"], (.03, 1)),
                                           (.10, (.36, .36, .36, .36, .30), .10, ((-1, -.2, -.05), (-.92, .34, .14)), ["#93a6ae", "#9fb1b8"], (.01, 1))):
        aile(al, [(x, y, w + z) for x, y, w in os], sens, longs, large, 25, nor, t, part, miroir=True, a=a)
    bras = m.groupe("#a5b6bd", k=.04, brille=.1, poil=((-.8, .3, 0), .11, 420))
    bras.tube([(x, y, z + .08, r) for (x, y, z), r in zip(os, (.16, .11, .085, .05, .025))], miroir=True)
    for i in range(9):
        t = i / 8 - .5
        al.lame((-1.28, .10, t * .16), (-2.20 + .35 * t * t, .16, t * 1.25), .13, .015, (0, 1, t * .4), "plume", teinte="#f4f6f5")
    patte = m.groupe("#e39a4a", k=.03, brille=.5)
    patte.tube([(-.60, -.28, .13, .05), (-1.10, -.36, .14, .035), (-1.45, -.30, .15, .03)], miroir=True)
    patte.lame((-1.42, -.30, .15), (-1.80, -.28, .17), .11, .012, (0, 1, 0), "oreille", miroir=True)
    return m


# ---------------------------------------------------------------- Phalène de sève
@decor("sap_moth")
def source_de_seve(s):
    s.fond((-3, "#0c1f1c"), (-.8, "#1c4a3c"), (.6, "#1a4a46"), (1.8, "#102f38"), (3, "#091a24"))
    s.eclairer("#ffb24a", np.exp(-np.hypot(s.u * 1.1, (s.v + .1)) / 1.25) * .75)
    a = np.random.default_rng(31)
    for t, k, f in (("#1f5a4c", 10, .7), ("#123b38", 7, .85), ("#0a2526", 5, .95)):
        for _ in range(k):
            x, l = a.uniform(-3, 3), a.uniform(.05, .16)
            if k == 5:
                x, l = math.copysign(1.95 + abs(x) * .25, x), .26
            s.poser(t, s.forme([(x - l * 1.7, -3), (x - l, -1), (x - l * .9, 3), (x + l * .9, 3), (x + l * 1.1, -1), (x + l * 1.9, -3)], .008) * f)
    for x in (-2.12, 2.08):                                     # la sève coule le long des fûts
        q = [(x + .05 * math.sin(k * .5), 2.6 - k * .24) for k in range(16)]
        s.poser("#ffb03a", s.ligne(q, .035) * .9)
        s.eclairer("#ff9a2a", flou(s.ligne(q, .05), .14 * s.e) * 1.2)
    for _ in range(46):
        x, y, r = a.uniform(-2.5, 2.5), a.uniform(-2.4, 2.4), a.uniform(.012, .04)
        d = np.hypot(s.u - x, s.v - y)
        s.eclairer("#ffd070", np.exp(-(d / r) ** 2) + .4 * np.exp(-d / (r * 2.5)))


@animal("sap_moth", contre="#ffdf9a", sol=-9.)
def phalene():
    m = Modele(cap=72, tangage=14, roulis=-13, taille=1.02, place=(.02, -.02, 0))
    # Le corps suit y, tête en haut ; le dos regarde vers -x, et les ailes s'ouvrent en z.
    ocelles = ((1.55, 1.18, .37), (-.86, 1.10, .30))
    def aile_peinte(x, y, z, n, c):
        w = np.abs(z)
        haut = y > .10 - .30 * w + .10 * np.sin(w * 3)
        r, t = np.hypot(y - .15, w), np.arctan2(y - .15, w)
        nerf = lisse(np.abs(np.sin(t * 9.5)), .15, .03)
        c = mele(c, rgb("#8a4a1c"), nerf * .55 * lisse(r, .3, .8))
        onde_ = np.sin(r * 9.5 + .35 * np.sin(t * 12))
        c = mele(c, rgb("#fbe2a0"), lisse(onde_, .55, .9) * .6)
        c = mele(c, rgb("#7a3b18"), lisse(onde_, -.75, -.95) * .5)
        b = np.where(haut, r / (2.62 - .25 * np.cos(t * 3.2)), r / 2.0)
        c = mele(c, rgb("#46210f"), lisse(b, .86, .95) * .9)
        c = mele(c, rgb("#fff0c0"), lisse(np.abs(b - .955), .022, .008) * lisse(np.sin(t * 42), -.1, .3) * .9)
        l = np.zeros_like(x)
        for oy, oz, rr in ocelles:
            d = np.hypot((y - oy) * 1.05, w - oz) / rr
            for bord, col in ((1.0, "#3a1a10"), (.86, "#ffe6a0"), (.72, "#0f4a48"), (.50, "#2fd0b0"), (.30, "#0a1c24")):
                c = mele(c, rgb(col), lisse(d, bord + .035, bord - .035))
            e = np.hypot(y - oy - rr * .16, w - oz + rr * .14) / rr
            c = mele(c, np.ones(3, F), lisse(e, .15, .09))
            l = np.maximum(l, lisse(d, .55, .35) * .55)
        return c, l[:, None] * rgb("#2fd0b0") * .6 + c * .05
    bas = m.groupe("#e0a748", k=.03, brille=.18, peau=aile_peinte, taille=(0, 1, .4))
    bas.lame((-.02, .05, .14), (.22, -1.72, 1.52), .92, .022, (-1, .02, .16), "oreille", creux=.10, fleche=.06, miroir=True)
    haute = m.groupe("#d99a3a", k=.03, brille=.18, peau=aile_peinte, taille=(0, 1, .4))
    haute.lame((-.07, .38, .12), (.10, 1.72, 2.46), 1.02, .022, (-1, .02, .10), "oreille", creux=.10, fleche=.10, miroir=True)
    corps = m.groupe("#e8bd6a", k=.10, brille=.05, poil=((0, -1, .0), .13, 620), peau=lambda x, y, z, n, c: mele(c, rgb("#7a3f1a"), lisse(np.sin(y * 17), .25, .7) * lisse(y, .0, -.2) * .8))
    corps.oeuf((-.12, .42, 0), (.30, .42, .33), (1, 0, 0), teinte="#f6dfa6")
    corps.tube([(-.10, .08, 0, .26), (-.10, -.45, 0, .24), (-.06, -.95, 0, .16), (-.02, -1.32, 0, .04)])
    corps.oeuf((-.14, .92, 0), (.21, .19, .22), teinte="#c98c3c")
    antenne = m.groupe("#f0d090", k=0, brille=.3)
    for sg in (-1, 1):
        q = courbe([(-.16, 1.05, .10 * sg, .028), (-.22, 1.50, .34 * sg, .024), (-.20, 1.92, .78 * sg, .016), (-.14, 2.05, 1.12 * sg, .008)], .055)
        antenne.tube(q[::2], pas=.2)
        for i in range(3, len(q) - 2):                          # barbes
            t = i / len(q)
            v = unit(q[i + 1][:3] - q[i - 1][:3])
            c = np.cross(v, (1, 0, 0))
            for u in (-1, 1):
                l = .22 * math.sin(math.pi * min(1, .12 + t)) + .02
                m.trait([q[i][:3], q[i][:3] + (c * u + v * .55) * l], .020, "#f6dca0")
    oeil = m.groupe("#1a0f14", k=0, brille=2.2, mat=True)
    oeil.oeuf((-.24, .97, .155), (.085, .10, .085), miroir=True)
    return m


# ================================================================ Atelier
def familles():
    return [r["id"] for r in json.loads((ROOT / "design" / "data" / "mounts.json").read_text("utf-8"))["records"]]


def verifier(dossier):
    """Une image par famille des données, à la bonne taille, pleine, et dont chaque vignette se distingue des autres."""
    fautes, vues = [], {}
    if sorted(familles()) != sorted(ANIMAUX) or sorted(ANIMAUX) != sorted(DECORS):
        fautes.append("les recettes ne suivent plus design/data/mounts.json")
    for nom in familles():
        f = Path(dossier) / f"{nom}.png"
        if not f.exists():
            fautes.append(f"{nom} : absent")
            continue
        im = Image.open(f)
        if im.size != (LARGE, HAUT) or im.mode != "RGB":
            fautes.append(f"{nom} : {im.size} {im.mode}")
        vues[nom] = np.asarray(im.convert("RGB").resize((96, 72), Image.LANCZOS), F) / 255
    noms = list(vues)
    ecarts = {(a, b): float(np.abs(vues[a] - vues[b])[6:66, 16:80].mean()) for i, a in enumerate(noms) for b in noms[i + 1:]}
    fautes += [f"{a} et {b} se ressemblent en vignette ({e:.3f})" for (a, b), e in ecarts.items() if e < .06]
    if ecarts:
        (a, b), e = min(ecarts.items(), key=lambda t: t[1])
        print(f"{len(vues)} portraits ; les deux vignettes les plus proches : {a} et {b}, écart moyen {e:.3f}")
    return fautes


def planche(dossier, sortie):
    """Planche contact sur la laque de l'écran : 296 × 222 points comme dans la fiche, puis 125 × 94, 96 × 72, 76 × 57 et 58 × 44."""
    noms = [n for n in familles() if (Path(dossier) / f"{n}.png").exists()]
    ims = {n: Image.open(Path(dossier) / f"{n}.png") for n in noms}
    c = Image.new("RGB", (8 * 308 + 12, 2 * 234 + 12 + 330), (7, 26, 34))
    for i, n in enumerate(noms):
        c.paste(ims[n].resize((296, 222), Image.LANCZOS), (12 + i % 8 * 308, 12 + i // 8 * 234))
        y = 492
        for l, h in ((125, 94), (96, 72), (76, 57), (58, 44)):
            c.paste(ims[n].resize((l, h), Image.LANCZOS), (12 + i * 153, y))
            y += h + 10
    c.save(sortie)


def livrer(dossier, destination):
    """Copie les portraits et leur fiche : taille en points, provenance, et ce qu'ils remplacent en attendant."""
    destination.mkdir(parents=True, exist_ok=True)
    for nom in familles():
        shutil.copyfile(Path(dossier) / f"{nom}.png", destination / f"{nom}.png")
    fiche = {"provenance": "Création originale, procédurale, sans ressource tierce : tools/interface/art/portraits.py",
             "etat": "Portraits d'attente : ils laissent la place aux rendus des vrais modèles, sous le même nom.",
             "pixels": [LARGE, HAUT], "utile": [LARGE // 2, HAUT // 2], "images": familles()}
    (destination / "manifeste.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1) + "\n", "utf-8")


def portrait(tache):
    nom, sortie, echelle, sur = tache
    im = peindre(nom, echelle, sur)
    im.save(Path(sortie) / f"{nom}.png", optimize=True)
    return nom


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sortie", required=True, type=Path, help="dossier des portraits")
    p.add_argument("--seuls", default="", help="familles à peindre, séparées par des virgules")
    p.add_argument("--echelle", type=float, default=1., help="1 pour la livraison, .5 pour un essai")
    p.add_argument("--sur", type=int, default=2, help="suréchantillonnage de l'animal")
    p.add_argument("--fils", type=int, default=2)
    p.add_argument("--planche", type=Path, help="écrit la planche contact de ce qui est déjà peint")
    p.add_argument("--livrer", type=Path, help="copie les portraits et leur fiche dans ce dossier")
    p.add_argument("--verifier", action="store_true")
    o = p.parse_args()
    if o.verifier or o.planche or o.livrer:
        fautes = verifier(o.sortie)
        print("\n".join(fautes) or "aucun défaut")
        if o.planche:
            planche(o.sortie, o.planche)
        if fautes:
            raise SystemExit(1)
        if o.livrer:
            livrer(o.sortie, o.livrer)
        return
    o.sortie.mkdir(parents=True, exist_ok=True)
    noms = o.seuls.split(",") if o.seuls else familles()
    with Pool(min(o.fils, len(noms))) as pool:
        for nom in pool.imap_unordered(portrait, [(n, str(o.sortie), o.echelle, o.sur) for n in noms]):
            print(nom, flush=True)


if __name__ == "__main__":
    main()
