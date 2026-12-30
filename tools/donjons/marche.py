"""Le corps du joueur dans le donjon : où il tient debout, où il passe, où il tombe.

Les volumes de collision sont découpés en colonnes de 12,5 cm ; chaque colonne garde les tranches pleines, du bas vers le haut.
La capsule, les marches, la pente et le saut sont ceux du jeu : AelyraCharacter.cpp, le composant de marche d'Unreal, design/data/realm.json.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit

from .collisions import coques, faces, pave
from .formes import pose

PAS = 0.125
RAYON, TAILLE = 0.35, 1.80                 # InitCapsuleSize(35, 90)
ENJAMBE = 0.45                             # MaxStepHeight d'Unreal
PENTE = np.cos(np.radians(44.765))         # sol praticable d'Unreal
GRAVITE = 9.8


def hauteur_saut(vitesse=4.2):
    """Plus haut rebord qu'un saut atteint : la montée, plus ce que l'arrondi de la capsule rattrape sur une pente praticable."""
    return vitesse ** 2 / (2 * GRAVITE) + RAYON * (1 - PENTE)


@njit(cache=True)
def _colonnes(plans, debut, boites, x0, y0, pas, nx, ny):
    """Tranche verticale de chaque coque dans chaque colonne qu'elle touche. Deux passes : compter, puis remplir."""
    n = 0
    for passe in range(2):
        if passe:
            c, a, b, h = np.empty(n, np.int64), np.empty(n, np.float32), np.empty(n, np.float32), np.empty(n, np.int32)
            n = 0
        for i in range(len(boites)):
            i0, i1 = max(0, int(np.ceil((boites[i, 0] - x0) / pas - 0.5))), min(nx - 1, int(np.floor((boites[i, 1] - x0) / pas - 0.5)))
            j0, j1 = max(0, int(np.ceil((boites[i, 2] - y0) / pas - 0.5))), min(ny - 1, int(np.floor((boites[i, 3] - y0) / pas - 0.5)))
            for q in range(i0, i1 + 1):
                x = x0 + (q + 0.5) * pas
                for j in range(j0, j1 + 1):
                    y = y0 + (j + 0.5) * pas
                    lo, hi, ok = -1e9, 1e9, True
                    for k in range(debut[i], debut[i + 1]):
                        s = plans[k, 0] * x + plans[k, 1] * y + plans[k, 3]
                        w = plans[k, 2]
                        if abs(w) < 1e-9:
                            if s > 1e-6:
                                ok = False
                                break
                        elif w > 0:
                            hi = min(hi, -s / w)
                        else:
                            lo = max(lo, -s / w)
                    if ok and hi - lo > 1e-4:
                        if passe:
                            c[n], a[n], b[n], h[n] = q * ny + j, lo, hi, i
                        n += 1
    return c, a, b, h


@njit(cache=True)
def _fusionne(ordre, c, a, b, n):
    """Tranches triées, réunies quand elles se touchent. Rend le début de chaque colonne dans les tableaux fusionnés."""
    debut = np.zeros(n + 1, np.int64)
    lo, hi = np.empty(len(ordre), np.float32), np.empty(len(ordre), np.float32)
    k, courant = 0, -1
    for t in range(len(ordre)):
        i = ordre[t]
        if c[i] == courant and a[i] <= hi[k - 1] + 0.02:
            hi[k - 1] = max(hi[k - 1], b[i])
            continue
        while courant < c[i]:
            courant += 1
            debut[courant] = k
        lo[k], hi[k] = a[i], b[i]
        k += 1
    while courant < n:
        courant += 1
        debut[courant] = k
    return debut, lo[:k].copy(), hi[:k].copy()


@njit(cache=True)
def _debout(debut, lo, hi, nx, ny, di, dj, taille, enjambe):
    """Une tranche porte-t-elle un joueur ? Il faut la place au-dessus, et rien dans le corps autour."""
    ok = np.zeros(len(hi), np.bool_)
    for q in range(nx):
        for j in range(ny):
            c = q * ny + j
            for t in range(debut[c], debut[c + 1]):
                z = hi[t]
                libre = True
                for k in range(len(di)):
                    a, b = q + di[k], j + dj[k]
                    if a < 0 or b < 0 or a >= nx or b >= ny:
                        libre = False
                        break
                    v = a * ny + b
                    for s in range(debut[v], debut[v + 1]):
                        if lo[s] < z + taille and hi[s] > z + enjambe:
                            libre = False
                            break
                    if not libre:
                        break
                ok[t] = libre
    return ok


@njit(cache=True)
def _libre_ligne(debut, lo, hi, ny, q0, j0, q1, j1, z0, z1):
    n = max(abs(q1 - q0), abs(j1 - j0))
    for k in range(n + 1):
        v = int(round(q0 + (q1 - q0) * k / max(n, 1))) * ny + int(round(j0 + (j1 - j0) * k / max(n, 1)))
        for s in range(debut[v], debut[v + 1]):
            if lo[s] < z1 and hi[s] > z0:
                return False
    return True


@njit(cache=True)
def _parcours(debut, lo, hi, ok, col, nx, ny, depart, enjambe, taille, saut, ci, cj):
    """Remplit de proche en proche. `ci, cj` : colonnes d'atterrissage à essayer quand le sol se dérobe.
    Rend, pour chaque tranche, le nombre de pas depuis le départ (-1 : jamais atteinte) et la tranche d'où l'on vient."""
    vu, de = np.full(len(hi), -1, np.int32), np.full(len(hi), -1, np.int64)
    pile = np.empty(len(hi), np.int64)
    h = t = 0
    for d in depart:
        if ok[d] and vu[d] < 0:
            vu[d] = 0
            pile[t] = d
            t += 1
    while h < t:
        s = pile[h]
        h += 1
        c = col[s]
        q, j, z = c // ny, c % ny, hi[s]
        bord = False
        for dq, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = q + dq, j + dj
            if a < 0 or b < 0 or a >= nx or b >= ny:
                continue
            v = a * ny + b
            trouve = False
            for u in range(debut[v], debut[v + 1]):
                if ok[u] and -enjambe <= hi[u] - z <= max(enjambe, saut):
                    trouve = True
                    if vu[u] < 0:
                        vu[u], de[u] = vu[s] + 1, s
                        pile[t] = u
                        t += 1
            bord = bord or not trouve
        if bord:                                             # le sol se dérobe peut-être : tomber est permis
            for k in range(len(ci)):
                a, b = q + ci[k], j + cj[k]
                if a < 0 or b < 0 or a >= nx or b >= ny:
                    continue
                v = a * ny + b
                for u in range(debut[v + 1] - 1, debut[v] - 1, -1):
                    if hi[u] > z + 0.02:
                        continue
                    if ok[u] and vu[u] < 0 and hi[u] < z - enjambe and _libre_ligne(debut, lo, hi, ny, q, j, a, b, z + 0.05, z + taille):
                        vu[u], de[u] = vu[s] + 1, s
                        pile[t] = u
                        t += 1
                    break                                    # la première tranche sous les pieds arrête la chute
    return vu, de


@njit(cache=True)
def _aretes(debut, hi, vu, col, ny, noeuds, rang, aise, enjambe):
    """Voisinages entre tranches foulées ; longer un mur coûte plus cher que marcher au large."""
    n = len(noeuds)
    a, b, w = np.empty(n * 8, np.int32), np.empty(n * 8, np.int32), np.empty(n * 8, np.float32)
    k = 0
    for i in range(n):
        s = noeuds[i]
        for dq, dj, l in ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            v = col[s] + dq * ny + dj
            if v < 0 or v >= len(debut) - 1:
                continue
            for u in range(debut[v], debut[v + 1]):
                if vu[u] >= 0 and abs(hi[u] - hi[s]) <= enjambe:
                    a[k], b[k], w[k] = i, rang[u], l * (1 + aise[v])
                    k += 1
    return a[:k], b[:k], w[:k]


@dataclass
class Volumes:
    """Les coques posées, en mètres d'atelier."""
    plans: np.ndarray
    debut: np.ndarray
    boites: np.ndarray                     # x0 x1 y0 y1 z0 z1
    pose_: np.ndarray                      # rang de la pose d'où vient chaque coque ; -1 : barrière
    points: list


def volumes(D):
    """Toutes les coques du donjon, et ses barrières (qui n'arrêtent que les corps)."""
    cache = {}
    pl, deb, bo, po, pts = [], [0], [], [], []

    def met(p, f, m, k):
        q = p @ m[:3, :3].T + m[:3, 3]
        n = f[:, :3] @ np.linalg.inv(m[:3, :3])
        d = f[:, 3] - n @ m[:3, 3]
        pl.append(np.column_stack([n, d]) / np.linalg.norm(n, axis=1, keepdims=True))
        deb.append(deb[-1] + len(n))
        bo.append((*q.min(0)[:1], *q.max(0)[:1], *q.min(0)[1:2], *q.max(0)[1:2], q[:, 2].min(), q[:, 2].max()))
        po.append(k)
        pts.append(q)
    for k, q in enumerate(D.poses):
        if q.module not in cache:
            c = coques(D.modules[q.module])
            cache[q.module] = [(p, faces(p)) for p in c]
        for p, f in cache[q.module]:
            met(p, f, q.m, k)
    for v in D.volumes:
        if v["genre"] == "barriere":
            l, e, h = (np.array(v["taille_m"]) / 2)
            p = pave(-l, l, -e, e, -h, h)
            met(p, faces(p), pose(*v["p"], v["lacet"]), -1)
    return Volumes(np.concatenate(pl), np.array(deb), np.array(bo), np.array(po), pts)


class Terrain:
    """Le donjon vu par les pieds. `ouvert` : rôles des pièces mobiles qui ne ferment plus rien."""

    def __init__(self, D, V=None, saut=0.0):
        self.D, self.V = D, V or volumes(D)
        self.saut = saut
        b = self.V.boites
        self.x0, self.y0 = np.floor(b[:, 0].min()) - 1, np.floor(b[:, 2].min()) - 1
        self.nx, self.ny = int((b[:, 1].max() + 1 - self.x0) / PAS) + 1, int((b[:, 3].max() + 1 - self.y0) / PAS) + 1
        self.brut = _colonnes(self.V.plans, self.V.debut, b, self.x0, self.y0, PAS, self.nx, self.ny)
        self.role = np.array([D.poses[k].role if k >= 0 else "" for k in self.V.pose_], dtype=object)
        n = int(np.ceil(RAYON / PAS))
        g = np.array([(i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if np.hypot(i, j) * PAS <= RAYON])
        self.di, self.dj = g[:, 0].copy(), g[:, 1].copy()
        n = int(np.ceil(1.0 / PAS))                          # une chute atterrit à moins d'un mètre du bord
        g = np.array(sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if 0.2 < np.hypot(i, j) * PAS <= 1.0), key=lambda q: q[0] ** 2 + q[1] ** 2))
        self.ci, self.cj = g[:, 0].copy(), g[:, 1].copy()
        self.ouvre(())

    def ouvre(self, ouvert):
        c, a, b, h = self.brut
        garde = ~np.isin(self.role[h].astype(str), list(ouvert) or [" "])
        c, a, b, self.coque = c[garde], a[garde], b[garde], h[garde]
        o = np.lexsort((a, c))
        self.debut, self.lo, self.hi = _fusionne(o, c, a, b, self.nx * self.ny)
        self.col = np.repeat(np.arange(self.nx * self.ny), np.diff(self.debut))
        self.ok = _debout(self.debut, self.lo, self.hi, self.nx, self.ny, self.di, self.dj, TAILLE, ENJAMBE)
        return self

    def colonne(self, x, y):
        return int((x - self.x0) / PAS) * self.ny + int((y - self.y0) / PAS)

    def xyz(self, s):
        c = self.col[s]
        return np.column_stack([self.x0 + (c // self.ny + 0.5) * PAS, self.y0 + (c % self.ny + 0.5) * PAS, self.hi[s]])

    def sol_sous(self, p, tolerance=0.6):
        """La tranche praticable la plus proche sous un point, ou -1."""
        c = self.colonne(p[0], p[1])
        t = [s for s in range(self.debut[c], self.debut[c + 1]) if self.ok[s] and abs(self.hi[s] - p[2]) <= tolerance]
        return min(t, key=lambda s: abs(self.hi[s] - p[2])) if t else -1

    def atteint(self, departs):
        return _parcours(self.debut, self.lo, self.hi, self.ok, self.col, self.nx, self.ny, np.array(departs, np.int64), ENJAMBE, TAILLE, self.saut, self.ci, self.cj)

    def route(self, vu, s0, s1):
        """Le trajet d'une personne qui marche au large des murs, de la tranche s0 à la tranche s1."""
        from scipy.ndimage import distance_transform_edt
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import dijkstra
        noeuds = np.where(vu >= 0)[0]
        rang = np.full(len(vu), -1, np.int64)
        rang[noeuds] = np.arange(len(noeuds))
        foule = np.zeros(self.nx * self.ny, bool)
        foule[self.col[noeuds]] = True
        d = distance_transform_edt(foule.reshape(self.nx, self.ny)).ravel() * PAS
        aise = 2.5 * np.clip(1.5 - d, 0, None) ** 2
        a, b, w = _aretes(self.debut, self.hi, vu, self.col, self.ny, noeuds, rang, aise.astype(np.float32), ENJAMBE)
        g = csr_matrix((w, (a, b)), shape=(len(noeuds),) * 2)
        _, de = dijkstra(g, indices=rang[s0], return_predecessors=True)
        r, k = [], rang[s1]
        while k >= 0:
            r.append(noeuds[k])
            k = de[k]
        return self.xyz(np.array(r[::-1]))

    def autour(self, p, rayon, haut=1.3):
        """Tranches praticables à portée de main d'un point."""
        n = int(rayon / PAS) + 1
        q, j = int((p[0] - self.x0) / PAS), int((p[1] - self.y0) / PAS)
        r = []
        for a in range(max(0, q - n), min(self.nx, q + n + 1)):
            c0 = a * self.ny + max(0, j - n)
            s = np.arange(self.debut[c0], self.debut[a * self.ny + min(self.ny, j + n + 1)])
            r.append(s)
        s = np.concatenate(r)
        s = s[self.ok[s]]
        x = self.xyz(s)
        return s[(np.hypot(x[:, 0] - p[0], x[:, 1] - p[1]) <= rayon) & (np.abs(x[:, 2] - p[2]) <= haut)]
