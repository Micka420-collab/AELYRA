# SPDX-License-Identifier: GPL-3.0-or-later
"""Formes communes aux armes des ateliers : plats découpés, gaines le long d'un chemin, pièces tournées.

Repère du dessin, en centimètres : x le long de l'arme vers la pointe, y vers le tranchant, z à plat. L'origine est au
centre de la prise. `fabrique.vers_arme` passe au repère commun de toutes les armes du jeu.

Une forme existe deux fois : fine, pour l'ombre et le relief ; légère, pour le jeu. Le relief fin ne vit que dans les textures.
"""
from __future__ import annotations

import math

import numpy as np
from personnages.maillage import Contour, Maillage, Surface, courbe, interpole, reechantillonne, reperes_paralleles, simplifie, unitaire
from personnages.organiques import Organique
from personnages.pieces import Leger, Miroir, Piece

PAS = 0.02                                   # cm, dérivées numériques


def fonction(x):
    """Un nombre ou une fonction : toujours une fonction."""
    return x if callable(x) else lambda *a: np.full(np.shape(a[0]), float(x))


# ---- plats --------------------------------------------------------------------------------------------------
class Plat(Piece):
    """Un côté d'une lame ou d'une plaque : un contour libre, une demi-épaisseur ample et un relief fin.

    `bord` et `trous` sont les points du modèle léger ; `fin`, s'il est donné, est le contour exact. `lignes` sont des
    arêtes à garder dans le modèle léger (biseaux, moulures). `coupes` sépare l'image en tronçons, sans rien changer à la
    forme : une lame d'un mètre remplit ainsi mieux sa texture.
    """

    def __init__(self, nom, matiere, bord, epais, relief=None, surface=None, envers=False, trous=(), lignes=(), points=(), coupes=(), fin=None, **kw):
        super().__init__(nom, matiere, **{"jeu": "tout", **kw})
        self.bord, self.trous = np.asarray(bord, float), [np.asarray(x, float) for x in trous]
        self.contour = Contour(self.bord if fin is None else fin, self.trous)
        self.surface = Surface(surface or (lambda u, v: np.stack([u, v, 0 * u], -1)), retourne=envers)
        self.epais, self.relief = fonction(epais), relief
        self.lignes, self.points, self.coupes = [np.asarray(x, float) for x in lignes], np.asarray(points, float).reshape(-1, 2), sorted(coupes)

    def _monde(self, u, v):
        """Position sur la surface de base, sa normale, la demi-épaisseur et la normale de la forme ample."""
        p, su, sv, n = self.surface.repere(u, v)
        f = self.epais
        hu, hv = (f(u + PAS, v) - f(u - PAS, v)) / (2 * PAS), (f(u, v + PAS) - f(u, v - PAS)) / (2 * PAS)
        return p, n, f(u, v), unitaire(n - unitaire(su) * hu[:, None] - unitaire(sv) * hv[:, None])

    def _pose(self, u, v):
        p, n, h, ample = self._monde(u, v)
        m = {}
        if self.relief is not None:
            r, m = self.relief(u, v, p + n * h[:, None])
            h = h + r
        return p + n * h[:, None], ample, m

    def releve(self, l: Leger, tri, bar):
        par = (l.param[l.t[tri]] * bar[..., None]).sum(1)
        P, N, m = self._pose(par[:, 0], par[:, 1])
        return P, N, m, np.zeros(len(P), bool)

    def dense(self, pas=0.16) -> Maillage:
        (u0, v0), (u1, v1) = self.contour.boite
        nu, nv = max(3, int((u1 - u0) / pas) + 2), max(3, int((v1 - v0) / pas) + 2)
        uu, vv = np.meshgrid(np.linspace(u0, u1, nu), np.linspace(v0, v1, nv), indexing="ij")
        u, v = uu.ravel(), vv.ravel()
        d, proche, _ = self.contour.distance(u, v)
        i = np.arange(nu * nv).reshape(nu, nv)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        q = q[(d > 1e-6)[q].any(1)]
        u, v = np.where(d > 1e-6, u, proche[:, 0]), np.where(d > 1e-6, v, proche[:, 1])
        util, inv = np.unique(q, return_inverse=True)
        q = inv.reshape(-1, 4)
        P, _, _ = self._pose(u[util], v[util])
        if self.surface.signe < 0:
            q = q[:, ::-1]
        return Maillage(P, np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])).nettoie()

    def leger(self, qualite=1.0) -> Leger:
        import bpy  # noqa: F401  (mathutils arrive avec lui)
        from mathutils import Vector
        from mathutils.geometry import delaunay_2d_cdt
        pts, aretes = [], []

        def trace(c, ferme):
            k = len(pts)
            pts.extend(map(tuple, c))
            aretes.extend((k + i, k + (i + 1) % len(c)) for i in range(len(c) if ferme else len(c) - 1))
        for c in (self.bord, *self.trous):
            trace(c, True)
        for c in self.lignes:
            trace(c, False)
        v0, v1 = self.bord[:, 1].min() - 1, self.bord[:, 1].max() + 1
        for x in self.coupes:
            trace([(x, v0), (x, v1)], False)
        pts.extend(map(tuple, self.points))
        co, _, faces, _, _, _ = delaunay_2d_cdt([Vector(map(float, p)) for p in pts], aretes, [], 0, 1e-5)
        co, t = np.array([tuple(c) for c in co]), np.array(faces, np.int64)
        cadre = Contour(self.bord, self.trous)
        cen = co[t].mean(1)
        d, _, _ = cadre.distance(cen[:, 0], cen[:, 1])
        a, b = co[t[:, 1]] - co[t[:, 0]], co[t[:, 2]] - co[t[:, 0]]
        aire = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        ok = (d > 1e-5) & (np.abs(aire) > 1e-5)
        t = np.where(aire[:, None] > 0, t, t[:, ::-1])[ok]
        if self.surface.signe < 0:
            t = t[:, ::-1]
        util, inv = np.unique(t, return_inverse=True)
        uv, t = co[util], inv.reshape(-1, 3)
        p, n, h, _ = self._monde(uv[:, 0], uv[:, 1])
        v = p + n * h[:, None]
        nn = Maillage(v, t).normales()
        # un tronçon par intervalle entre deux coupes : les sommets de la coupe sont dédoublés, normales comprises
        bloc = np.searchsorted(self.coupes, uv[t].mean(1)[:, 0])
        cle, inv = np.unique(t.ravel() * (len(self.coupes) + 1) + np.repeat(bloc, 3), return_inverse=True)
        i = cle // (len(self.coupes) + 1)
        _, ilot = np.unique(cle % (len(self.coupes) + 1), return_inverse=True)
        plan = uv[i] * [1, self.surface.signe]
        return Leger(v[i], nn[i], inv.reshape(-1, 3), uv[i], plan, np.zeros(len(i), int), ilot)


def polygone(c, tolerance=0.05, pas=12.0, ferme=True):
    """Points légers d'un contour fin : ses angles restent en place, ses longs côtés sont recoupés tous les `pas` centimètres."""
    s = simplifie(np.asarray(c, float), tolerance, ferme)
    r = []
    for a, b in zip(s, np.roll(s, -1, axis=0) if ferme else s[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / pas)))
        r += [a + (b - a) * i / k for i in range(k)]
    return np.array(r if ferme else r + [s[-1]])


def abscisse(points, ligne):
    """Longueur parcourue le long d'une ligne brisée jusqu'au plus près de chaque point."""
    ligne, a = np.asarray(ligne, float), np.asarray(ligne, float)[:-1]
    d = np.diff(ligne, axis=0)
    long_ = np.linalg.norm(d, axis=1)
    debut = np.concatenate([[0], np.cumsum(long_)[:-1]])
    r = []
    for p in np.asarray(points, float):
        t = np.clip(((p - a) * d).sum(1) / np.maximum(long_ ** 2, 1e-12), 0, 1)
        i = int(np.argmin(np.linalg.norm(a + d * t[:, None] - p, axis=1)))
        r.append(debut[i] + t[i] * long_[i])
    return np.array(r)


# ---- gaines -------------------------------------------------------------------------------------------------
def _tour(cotes, section, arc):
    w = np.linspace(*(arc or (0.0, 2 * math.pi)), cotes + 1)
    return w, (np.column_stack([np.cos(w), np.sin(w)]) if section is None else np.asarray(section(w), float))


def ovale(y, z):
    """Section ovale : demi-largeur vers le tranchant, demi-largeur à plat."""
    return lambda w: np.column_stack([y * np.cos(w), z * np.sin(w)])


def rectangle(y, z, puissance=6.0):
    """Section presque rectangulaire, aux angles adoucis."""
    def f(w):
        c, s = np.cos(w), np.sin(w)
        r = (np.abs(c) ** puissance + np.abs(s) ** puissance) ** (-1 / puissance)
        return np.column_stack([y * r * c, z * r * s])
    return f


def _grille(p, long_, w, tour):
    """Maillage d'une grille (rangs, tour) : sommets, triangles, UV en centimètres, attributs."""
    n, k = p.shape[:2]
    i = np.arange(n * k).reshape(n, k)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    v, t = p.reshape(-1, 3), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    l, ww = np.repeat(long_, k), np.tile(w, n)
    return v, t[a > 1e-9], np.column_stack([l, np.tile(tour, n)]), {"long": l, "tour": ww, "part": l / max(long_[-1], 1e-9)}


def gaine(c, rayon, cotes, haut=(0, 1, 0), section=None, arc=None):
    """Tube balayé le long de `c`. `rayon(l)` : facteur (n,) ou (n, 2) appliqué à la section, `l` en centimètres."""
    c = np.asarray(c, float)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    r = np.asarray(rayon(l), float)
    r = np.column_stack([r, r]) if r.ndim == 1 else r
    _, a, b = reperes_paralleles(c, haut)
    w, s = _tour(cotes, section, arc)
    p = c[:, None] + a[:, None] * (s[None, :, :1] * r[:, None, :1]) + b[:, None] * (s[None, :, 1:] * r[:, None, 1:])
    tour = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]) * float(np.sqrt((r ** 2).mean()))
    return _grille(p, l, w, tour)


def _piece(nom, matiere, fine, legere, relief, **kw) -> Organique:
    v, t, uv, _ = legere
    p = Organique(nom, matiere, Maillage(fine[0], fine[1], fine[3]), v, t, uv[t], relief, None, **{"jeu": "tout", **kw})
    return p


def _repere(f, repere):
    if repere is None:
        return f
    m, o = np.asarray(repere[0], float), np.asarray(repere[1], float)
    return (f[0] @ m.T + o, *f[1:])


def tige(nom, matiere, chemin, rayon, cotes=8, stations=2.0, relief=None, haut=(0, 1, 0), section=None, arc=None, doux=True, tours=48, pas=0.08, repere=None, **kw):
    """Tube fin et léger le long d'un chemin. `stations` : pas du modèle léger, ou positions de ses anneaux en centimètres."""
    c = courbe(chemin, pas, ferme=False) if doux else reechantillonne(chemin, pas, ferme=False)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    s = np.linspace(0, l[-1], max(2, int(round(l[-1] / stations)) + 1)) if np.ndim(stations) == 0 else np.clip(np.asarray(stations, float), 0, l[-1])
    cb = np.column_stack([np.interp(s, l, c[:, k]) for k in range(3)])
    r = fonction(rayon)
    # la version légère suit exactement les repères de la version fine : sinon une section plate se vrillerait
    _, a, b = reperes_paralleles(c, haut)
    a, b = (unitaire(np.column_stack([np.interp(s, l, x[:, k]) for k in range(3)])) for x in (a, b))
    rb = np.asarray(r(s), float)
    rb = np.column_stack([rb, rb]) if rb.ndim == 1 else rb
    w, sec = _tour(cotes, section, arc)
    p = cb[:, None] + a[:, None] * (sec[None, :, :1] * rb[:, None, :1]) + b[:, None] * (sec[None, :, 1:] * rb[:, None, 1:])
    tour = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sec, axis=0), axis=1))]) * float(np.sqrt((rb ** 2).mean()))
    return _piece(nom, matiere, _repere(gaine(c, r, tours, haut, section, arc), repere), _repere(_grille(p, s, w, tour), repere), relief, **kw)


def tourne(nom, matiere, profil, cotes=12, relief=None, section=None, doux=False, tours=64, pas=0.05, repere=None, arc=None, **kw):
    """Pièce tournée autour de x. `profil` : points (x, rayon) du modèle léger ; `section` déforme le tour (ovale, rectangle)."""
    q = np.asarray(profil, float)

    def corps(pr, k):
        l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
        w, s = _tour(k, section, arc)
        p = np.stack([np.broadcast_to(pr[:, :1], (len(pr), len(w))), pr[:, 1:2] * s[None, :, 0], pr[:, 1:2] * s[None, :, 1]], -1)
        moyen = float(np.average(pr[1:, 1] + pr[:-1, 1], weights=np.diff(l) + 1e-9)) / 2
        tour = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]) * moyen
        v, t, uv, att = _grille(p, l, w, tour)
        # le tour croît de y vers z autour de +x : la grille doit être retournée pour regarder dehors
        return v, t, uv, {**att, "x": v[:, 0].copy()}
    fin = courbe(q, pas, ferme=False) if doux else np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / pas) + 1))[:-1] for a, b in zip(q, q[1:])] + [q[-1:]])
    fin[:, 1] = np.maximum(fin[:, 1], 0.004)
    q = np.column_stack([q[:, 0], np.maximum(q[:, 1], 0.004)])
    return _piece(nom, matiere, _repere(corps(fin, tours), repere), _repere(corps(q, cotes), repere), relief, **kw)


def anneau(nom, matiere, rayon, fil, ouverture=0.0, cap=0.0, segs=16, cotes=8, relief=None, repere=None, bout=1.35, aplati=1.0, **kw):
    """Anneau dans le plan (x, y), interrompu de `ouverture` radians autour de la direction `cap`, aux bouts renflés."""
    a = np.linspace(cap + ouverture / 2, cap + 2 * math.pi - ouverture / 2, 200)
    c = np.column_stack([rayon * np.cos(a), rayon * np.sin(a), 0 * a])
    total = rayon * (2 * math.pi - ouverture)

    def r(l):
        e = np.minimum(l, total - l)
        f = fil * (1 + (bout - 1) * np.exp(-((e - 0.55 * fil) / (0.9 * fil)) ** 2))
        f = f * np.sqrt(np.clip(e / (0.7 * fil), 0.0, 1.0)) if ouverture else f
        return np.column_stack([np.maximum(f, 0.004), np.maximum(f * aplati, 0.004)])
    s = np.linspace(0, total, segs + 1)
    if ouverture:
        s = np.unique(np.concatenate([[0, 0.35 * fil, 1.1 * fil, total - 1.1 * fil, total - 0.35 * fil, total], s[(s > 2 * fil) & (s < total - 2 * fil)]]))
    return tige(nom, matiere, c, r, cotes, s, relief, haut=c[0], doux=False, repere=repere, **kw)


def base(x, z):
    """Repère orthonormé (colonnes) dont le troisième axe est z et le premier au plus près de x."""
    z = unitaire(np.asarray(z, float))
    x = np.asarray(x, float)
    x = unitaire(x - (x @ z) * z)
    return np.column_stack([x, np.cross(z, x), z])


__all__ = ["Plat", "Miroir", "Contour", "abscisse", "anneau", "base", "courbe", "fonction", "gaine", "interpole", "ovale", "polygone", "rectangle", "reechantillonne",
           "tige", "tourne", "unitaire"]
