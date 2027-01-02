"""Patrons de couture : des pièces à plat, taillées aux mesures du corps, puis cousues bord à bord.

Une pièce est un polygone dont chaque côté porte un nom. Coudre deux côtés soude leurs points un à un :
ils peuvent avoir des longueurs différentes, l'étoffe en trop fronce, comme sous une vraie aiguille.
Le patron sert aussi de dépliage pour les textures : la rayure suit le droit fil sans se déformer.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import Delaunay, cKDTree


def courbe(a, b, creux: float, n: int = 12) -> np.ndarray:
    """Arc de a vers b, creusé de `creux` cm sur sa gauche (négatif : bombé)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    g = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    t = np.linspace(0, 1, n + 1)[:, None]
    return a * (1 - t) + b * t + g * creux * 4 * t * (1 - t)


def longueur(l: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(l, axis=0), axis=1).sum())


def repartit(l: np.ndarray, n: int) -> np.ndarray:
    """n + 1 points régulièrement espacés le long d'une ligne brisée."""
    l = np.asarray(l, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n + 1)
    return np.column_stack([np.interp(t, s, l[:, k]) for k in range(l.shape[1])])


def dedans(poly: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Points à l'intérieur d'un polygone simple."""
    r = np.zeros(len(p), bool)
    x, y = p[:, 0], p[:, 1]
    a, b = poly, np.roll(poly, -1, axis=0)
    for (x0, y0), (x1, y1) in zip(a, b):
        c = (y0 > y) != (y1 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= c & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


Pose = Callable[[np.ndarray], np.ndarray]


@dataclass
class Piece:
    nom: str
    cotes: list[tuple[str, np.ndarray]]        # dans l'ordre, chacun finit où le suivant commence
    pose: Pose                                 # patron (u, v) → position de départ autour du corps
    points: np.ndarray = field(default=None)   # (n, 2), rempli par l'atelier
    tri: np.ndarray = field(default=None)
    bord: dict[str, np.ndarray] = field(default_factory=dict)

    def __post_init__(self):
        for (n0, a), (n1, b) in zip(self.cotes, self.cotes[1:] + self.cotes[:1]):
            if np.linalg.norm(np.asarray(a)[-1] - np.asarray(b)[0]) > 1e-6:
                raise ValueError(f"{self.nom} : le côté {n0} ne rejoint pas {n1}")

    def cote(self, nom) -> np.ndarray:
        return dict(self.cotes)[nom]


class Ouvrage:
    """Un vêtement : ses pièces, ses coutures, et le maillage soudé qui en résulte."""

    def __init__(self, pas: float = 1.0):
        self.pas = pas
        self.pieces: list[Piece] = []
        self.coutures: list[tuple[tuple[str, str], tuple[str, str], bool]] = []

    def piece(self, nom, cotes, pose) -> "Ouvrage":
        self.pieces.append(Piece(nom, [(n, np.asarray(l, float)) for n, l in cotes], pose))
        return self

    def coud(self, a: tuple[str, str], b: tuple[str, str], inverse: bool = False) -> "Ouvrage":
        """Coud le côté a au côté b ; `inverse` quand ils se parcourent en sens contraires."""
        self.coutures.append((a, b, inverse))
        return self

    # ---- assemblage ------------------------------------------------------------------------
    def assemble(self) -> "Ouvrage":
        par_nom = {p.nom: p for p in self.pieces}
        nombre = {(p.nom, n): max(2, int(round(longueur(l) / self.pas))) for p in self.pieces for n, l in p.cotes}
        for _ in range(len(self.coutures) + 1):             # deux côtés cousus ont le même nombre de points
            for a, b, _inv in self.coutures:
                nombre[a] = nombre[b] = max(nombre[a], nombre[b])
        debut = 0
        pts, tris, grp, x = [], [], [], []
        for g, p in enumerate(self.pieces):
            contour, place = [], {}
            k = 0
            for n, l in p.cotes:
                q = repartit(l, nombre[(p.nom, n)])
                place[n] = (k, len(q))
                contour.append(q[:-1])
                k += len(q) - 1
            contour = np.concatenate(contour)
            p.points, p.tri = _maille(contour, self.pas, p.nom)
            p.bord = {n: debut + (np.arange(m) + d) % len(contour) for n, (d, m) in place.items()}
            pts.append(p.points); tris.append(p.tri + debut); grp.append(np.full(len(p.points), g))
            x.append(p.pose(p.points))
            debut += len(p.points)
        self.patron = np.concatenate(pts)                   # un point par sommet de pièce
        self.coins = np.concatenate(tris)
        self.groupe_coin = np.concatenate(grp)
        x = np.concatenate(x)
        # soudure : union des points cousus
        chef = np.arange(debut)

        def racine(i):
            while chef[i] != i:
                chef[i] = chef[chef[i]]
                i = chef[i]
            return i

        for (pa, ca), (pb, cb), inv in self.coutures:
            a, b = par_nom[pa].bord[ca], par_nom[pb].bord[cb]
            if inv:
                b = b[::-1]
            for i, j in zip(a, b):
                i, j = racine(int(i)), racine(int(j))
                if i != j:
                    chef[max(i, j)] = min(i, j)
        rac = np.array([racine(i) for i in range(debut)])
        u, self.soude = np.unique(rac, return_inverse=True)
        n = len(u)
        nb = np.bincount(self.soude, minlength=n)
        self.x0 = np.column_stack([np.bincount(self.soude, x[:, k], n) / nb for k in range(3)])
        self.repos2, self.groupe = self.patron[u], self.groupe_coin[u]
        self.tri = self.soude[self.coins]
        ok = (self.tri[:, 0] != self.tri[:, 1]) & (self.tri[:, 1] != self.tri[:, 2]) & (self.tri[:, 2] != self.tri[:, 0])
        self.tri, self.coins = self.tri[ok], self.coins[ok]
        self.par_nom = par_nom
        return self

    def bord(self, piece: str, cote: str) -> np.ndarray:
        """Particules soudées le long d'un côté."""
        return self.soude[self.par_nom[piece].bord[cote]]

    def ligne(self, piece: str, a, b) -> np.ndarray:
        """Particules les plus proches d'un trait tracé sur le patron (une taille, un pli)."""
        p = self.par_nom[piece]
        d = sum(len(q.points) for q in self.pieces[: self.pieces.index(p)])
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(2, int(round(np.linalg.norm(b - a) / self.pas)))
        q = a + (b - a) * np.linspace(0, 1, n + 1)[:, None]
        i = cKDTree(p.points).query(q)[1]
        r = self.soude[i + d]
        return r[np.concatenate([[True], r[1:] != r[:-1]])]


def _maille(contour: np.ndarray, pas: float, nom: str):
    """Trame régulière à l'intérieur, points exacts sur le bord, triangles de Delaunay."""
    bas, haut = contour.min(0), contour.max(0)
    gx = np.arange(bas[0] + pas / 2, haut[0], pas)
    gy = np.arange(bas[1] + pas / 2, haut[1], pas)
    g = np.stack(np.meshgrid(gx, gy, indexing="ij"), -1).reshape(-1, 2)
    g = g[dedans(contour, g)]
    # distance au bord, échantillonné finement
    fin = np.concatenate([a + (b - a) * np.linspace(0, 1, 6)[:-1, None] for a, b in zip(contour, np.roll(contour, -1, axis=0))])
    g = g[cKDTree(fin).query(g)[0] > 0.62 * pas]
    p = np.concatenate([contour, g])
    t = Delaunay(p).simplices.astype(np.int64)
    c = p[t].mean(1)
    u, w = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    aire = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    t[aire < 0] = t[aire < 0][:, ::-1]
    t = t[dedans(contour, c) & (np.abs(aire) > 1e-3 * pas * pas)]
    n = len(contour)
    aretes = {tuple(sorted(e)) for e in np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).tolist()}
    manque = [i for i in range(n) if tuple(sorted((i, (i + 1) % n))) not in aretes]
    if manque:
        raise ValueError(f"{nom} : {len(manque)} points du bord mal maillés, le patron est trop pincé pour ce pas")
    return p, t
