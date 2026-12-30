"""La roche autour du donjon : une coque étanche derrière tous les modules.

Un jeu de construction laisse toujours un jour d'un centimètre quelque part. Plutôt que de les chasser un à un, on coule
la roche d'un seul bloc autour des cases : elle arrête la vue, la lumière des pièces voisines, et sert d'écran au calcul
de ce qui est caché. Elle ne coûte que quelques triangles par lieu et on ne la voit jamais en face.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .formes import Maille
from .kit import CASE, COULOIR, GABARIT, PIECE, RIVE

RECUL = 0.95                               # derrière le nu des murs
SOUS = 0.95                                # sous le sol
SUR = 0.95                                 # au-dessus de la clef des voûtes
DEBORDE = ("cabine", "gouffre", "oculus", "jour", "puits_echelle", "paroi_", "eau_puits", "cascade")


@dataclass
class Boite:
    a: np.ndarray
    b: np.ndarray
    lieu: str


def boites(D):
    """Une boîte par case, plus celles des morceaux qui sortent de leur case."""
    P, r = D.plan, []

    def met(x, y, z0, z1, lieu, e=RIVE + RECUL):
        r.append(Boite(np.array([x - e, y - e, z0]), np.array([x + e, y + e, z1]), lieu))
    from . import kit_arene as A
    for p in P.pieces:
        h = A.gabarit(p.l, p.genre == "boss")[1] + 0.7 if p.ronde else sum(GABARIT[PIECE])
        for c in p.cases:
            met(*P.centre(c)[:2], p.z - SOUS, p.z + h + SUR, f"p{p.id}")
    for l in P.liens:
        for i, m in enumerate(l.marches):
            haut = max(m.z0, m.z1, l.marches[i - 1].z1 if m.chute and i else -1e9, P.pieces[l.a].z if m.chute and not i else -1e9)
            met(*P.centre(m.case)[:2], min(m.z0, m.z1) - SOUS, haut + sum(GABARIT[COULOIR]) + SUR, f"c{l.id}")
    cache = {}
    for q in D.poses:
        if any(k in q.module for k in DEBORDE):
            if q.module not in cache:
                ma = D.modules[q.module].maille(2)
                cache[q.module] = np.concatenate([x[0] for x in ma.lots])
            v = cache[q.module] @ q.m[:3, :3].T + q.m[:3, 3]
            r.append(Boite(v.min(0) - 0.12, v.max(0) + 0.12, q.lieu))
    return r


class Coque:
    """Réunion des boîtes sur une grille irrégulière : ce qui est dedans, et à quel lieu cela appartient."""

    def __init__(self, D):
        self.boites = boites(D)
        A = np.array([b.a for b in self.boites]).round(3)
        B = np.array([b.b for b in self.boites]).round(3)
        self.lignes = [np.unique(np.concatenate([A[:, k], B[:, k]])) for k in range(3)]
        self.lieux = sorted({b.lieu for b in self.boites}, key=lambda s: (s[0] != "p", int(s[1:])))
        rang = {l: i + 1 for i, l in enumerate(self.lieux)}
        self.plein = np.zeros([len(l) - 1 for l in self.lignes], np.int16)
        i0 = [np.searchsorted(self.lignes[k], A[:, k]) for k in range(3)]
        i1 = [np.searchsorted(self.lignes[k], B[:, k]) for k in range(3)]
        for n in np.argsort([-np.prod(b.b - b.a) for b in self.boites], kind="stable"):     # les petites cases passent après les grandes
            s = tuple(slice(i0[k][n], i1[k][n]) for k in range(3))
            self.plein[s] = rang[self.boites[n].lieu]

    def dedans(self, p):
        p = np.asarray(p, float).reshape(-1, 3)
        i = [np.searchsorted(self.lignes[k], p[:, k], "right") - 1 for k in range(3)]
        ok = np.all([(i[k] >= 0) & (i[k] < self.plein.shape[k]) for k in range(3)], 0)
        r = np.zeros(len(p), np.int16)
        r[ok] = self.plein[i[0][ok], i[1][ok], i[2][ok]]
        return r

    def rectangles(self):
        """Faces du bord, regroupées en rectangles : (rang du lieu, axe, sens vers l'intérieur, abscisse, u0, u1, v0, v1)."""
        for axe in range(3):
            q = np.moveaxis(np.pad(self.plein, 1), axe, 0)
            u, v = [k for k in range(3) if k != axe]
            for i in range(q.shape[0] - 1):
                a, b = q[i, 1:-1, 1:-1], q[i + 1, 1:-1, 1:-1]
                for sens, m in ((1, np.where((a == 0) & (b > 0), b, 0)), (-1, np.where((b == 0) & (a > 0), a, 0))):
                    if m.any():
                        for g, u0, u1, v0, v1 in _regroupe(m):
                            yield g, axe, sens, self.lignes[axe][i], self.lignes[u][u0], self.lignes[u][u1], self.lignes[v][v0], self.lignes[v][v1]


def _regroupe(m):
    """Découpe gloutonne d'une image d'étiquettes en grands rectangles."""
    m = m.copy()
    for i, j in zip(*np.nonzero(m)):
        g = m[i, j]
        if not g:
            continue
        k = j + 1
        while k < m.shape[1] and m[i, k] == g:
            k += 1
        n = i + 1
        while n < m.shape[0] and (m[n, j:k] == g).all():
            n += 1
        m[i:n, j:k] = 0
        yield int(g), i, n, j, k


def mailles(coque):
    """Une maille par lieu, faces tournées vers l'intérieur."""
    lots = {}
    for g, axe, sens, x, u0, u1, v0, v1 in coque.rectangles():
        u, v = [k for k in range(3) if k != axe]
        p = np.zeros((4, 3))
        p[:, axe] = x
        p[:, u], p[:, v] = (u0, u1, u1, u0), (v0, v0, v1, v1)
        n = np.zeros(3)
        n[axe] = sens
        t = np.array([(0, 1, 2), (0, 2, 3)])
        if np.cross(p[1] - p[0], p[2] - p[0]) @ n < 0:
            t = t[:, ::-1]
        lots.setdefault(coque.lieux[g - 1], []).append((p, t, p[:, (u, v)] / 3.0, np.tile(n, (4, 1))))
    r = {}
    for lieu, l in lots.items():
        m = Maille()
        P, T, U, N, k = [], [], [], [], 0
        for p, t, uv, n in l:
            P.append(p); T.append(t + k); U.append(uv); N.append(n)
            k += 4
        P = np.concatenate(P)
        m.ajoute(P, np.concatenate(T), np.concatenate(U), "Strate", n=np.concatenate(N), c=np.tile((0.20, 0.90, 0.0, 0.0), (len(P), 1)))
        r[lieu] = m
    return r


class Roche:
    """Fabrique d'un module de roche : la maille est propre au lieu, et la même à tous les niveaux de détail (deux triangles par facette, on ne la voit qu'aux joints)."""

    def __init__(self, maille):
        self.m = maille

    def __call__(self, d=0):
        return self.m


def coule(D):
    """Ajoute la roche au donjon assemblé : un module et une instance par lieu."""
    c = Coque(D)
    for lieu, m in mailles(c).items():
        nom = D.module(f"roche_{lieu}", Roche(m))
        D.met(nom, np.eye(4), lieu, patine=0.0, humide=0.0, cendre=0.0)
    return c
