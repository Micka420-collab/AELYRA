"""Champ de distance exact autour d'un maillage, pour que l'étoffe ne traverse jamais le corps.

La distance est calculée triangle par triangle dans une bande étroite autour de la surface, puis le
signe (dedans, dehors) est propagé au reste de la grille. Les vêtements du dessous s'ajoutent comme
des feuilles orientées : le manteau se pose sur la chemise, pas dedans.
"""
from __future__ import annotations

import numpy as np
from numba import njit

LOIN = 1e3


def triangles(f: np.ndarray) -> np.ndarray:
    """Quadrilatères (dont certains répètent un sommet) → triangles non dégénérés."""
    f = np.asarray(f, np.int64)
    if f.shape[1] == 3:
        t = f
    else:
        t = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
    ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])
    return t[ok]


def normales(v: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Normales aux sommets, pondérées par les angles : les seules qui donnent un signe toujours juste."""
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    r = np.zeros_like(v)
    for p, q, s, k in ((a, b, c, 0), (b, c, a, 1), (c, a, b, 2)):
        u, w = q - p, s - p
        cosinus = (u * w).sum(1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(w, axis=1) + 1e-12)
        np.add.at(r, t[:, k], n * np.arccos(np.clip(cosinus, -1, 1))[:, None])
    return r / (np.linalg.norm(r, axis=1, keepdims=True) + 1e-12)


def _aretes(t: np.ndarray):
    """Pour chaque côté de triangle : numéro d'arête, et si cette arête est au bord de la feuille."""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    u, inv, nb = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    return u, inv.reshape(3, -1).T, nb == 1


@njit(cache=True, fastmath=True)
def _proche(p0, p1, p2, a, b, c):
    """Point du triangle abc le plus proche de p : coordonnées barycentriques et région (0 face, 1-3 sommet, 4-6 arête)."""
    ab0, ab1, ab2 = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    ac0, ac1, ac2 = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    ap0, ap1, ap2 = p0 - a[0], p1 - a[1], p2 - a[2]
    d1 = ab0 * ap0 + ab1 * ap1 + ab2 * ap2
    d2 = ac0 * ap0 + ac1 * ap1 + ac2 * ap2
    if d1 <= 0 and d2 <= 0:
        return 1.0, 0.0, 0.0, 1
    bp0, bp1, bp2 = p0 - b[0], p1 - b[1], p2 - b[2]
    d3 = ab0 * bp0 + ab1 * bp1 + ab2 * bp2
    d4 = ac0 * bp0 + ac1 * bp1 + ac2 * bp2
    if d3 >= 0 and d4 <= d3:
        return 0.0, 1.0, 0.0, 2
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1 - d3)
        return 1 - v, v, 0.0, 4
    cp0, cp1, cp2 = p0 - c[0], p1 - c[1], p2 - c[2]
    d5 = ab0 * cp0 + ab1 * cp1 + ab2 * cp2
    d6 = ac0 * cp0 + ac1 * cp1 + ac2 * cp2
    if d6 >= 0 and d5 <= d6:
        return 0.0, 0.0, 1.0, 3
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return 1 - w, 0.0, w, 6
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return 0.0, 1 - w, w, 5
    s = 1.0 / (va + vb + vc)
    return 1 - (vb + vc) * s, vb * s, vc * s, 0


@njit(cache=True, fastmath=True)
def _bande(d, signe, bord, v, t, nf, ns, na, arete, libre, sommet_libre, bas, pas, bande):
    """Distance exacte (valeur absolue), signe et « vient du bord d'une feuille » dans la bande autour du maillage."""
    n0, n1, n2 = d.shape
    for k in range(len(t)):
        a, b, c = v[t[k, 0]], v[t[k, 1]], v[t[k, 2]]
        i0 = max(int((min(a[0], b[0], c[0]) - bande - bas[0]) / pas), 0)
        i1 = min(int((max(a[0], b[0], c[0]) + bande - bas[0]) / pas) + 2, n0)
        j0 = max(int((min(a[1], b[1], c[1]) - bande - bas[1]) / pas), 0)
        j1 = min(int((max(a[1], b[1], c[1]) + bande - bas[1]) / pas) + 2, n1)
        k0 = max(int((min(a[2], b[2], c[2]) - bande - bas[2]) / pas), 0)
        k1 = min(int((max(a[2], b[2], c[2]) + bande - bas[2]) / pas) + 2, n2)
        for i in range(i0, i1):
            x = bas[0] + i * pas
            for j in range(j0, j1):
                y = bas[1] + j * pas
                for q in range(k0, k1):
                    z = bas[2] + q * pas
                    # rejet rapide : plan du triangle trop loin
                    h = (x - a[0]) * nf[k, 0] + (y - a[1]) * nf[k, 1] + (z - a[2]) * nf[k, 2]
                    if abs(h) > bande or abs(h) > d[i, j, q]:
                        continue
                    l0, l1, l2, r = _proche(x, y, z, a, b, c)
                    e0 = x - (l0 * a[0] + l1 * b[0] + l2 * c[0])
                    e1 = y - (l0 * a[1] + l1 * b[1] + l2 * c[1])
                    e2 = z - (l0 * a[2] + l1 * b[2] + l2 * c[2])
                    e = (e0 * e0 + e1 * e1 + e2 * e2) ** 0.5
                    if e >= d[i, j, q] or e > bande:
                        continue
                    d[i, j, q] = e
                    if r == 0:
                        g, lb = nf[k], False
                    elif r <= 3:
                        g, lb = ns[t[k, r - 1]], sommet_libre[t[k, r - 1]]
                    else:
                        g, lb = na[arete[k, r - 4]], libre[arete[k, r - 4]]
                    signe[i, j, q] = 1 if (e0 * g[0] + e1 * g[1] + e2 * g[2]) >= 0 else -1
                    bord[i, j, q] = lb


@njit(cache=True)
def _propage(d, signe, bande):
    """Hors de la bande : dedans si le voisin connu est dedans. Balayages jusqu'à stabilité."""
    n0, n1, n2 = d.shape
    for tour in range(8):
        change = 0
        for sens in range(2):
            for i0 in range(n0):
                i = i0 if sens == 0 else n0 - 1 - i0
                for j0 in range(n1):
                    j = j0 if sens == 0 else n1 - 1 - j0
                    for k0 in range(n2):
                        k = k0 if sens == 0 else n2 - 1 - k0
                        if signe[i, j, k] != 0:
                            continue
                        for di, dj, dk in ((-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1)):
                            a, b, c = i + di, j + dj, k + dk
                            if 0 <= a < n0 and 0 <= b < n1 and 0 <= c < n2 and signe[a, b, c] != 0:
                                signe[i, j, k] = signe[a, b, c]
                                change += 1
                                break
        if change == 0:
            break


class Champ:
    """Distance signée (cm, positive dehors) sur une grille régulière."""

    def __init__(self, bas, haut, pas: float = 0.5):
        self.bas, self.pas = np.asarray(bas, float), float(pas)
        self.n = tuple(int(x) for x in np.ceil((np.asarray(haut, float) - self.bas) / pas).astype(int) + 1)
        self.d = np.full(self.n, LOIN, np.float32)

    @classmethod
    def autour(cls, v: np.ndarray, marge: float = 6.0, pas: float = 0.5) -> "Champ":
        return cls(v.min(0) - marge, v.max(0) + marge, pas)

    def _mesure(self, v, f, bande):
        t = triangles(f)
        v = np.ascontiguousarray(v, np.float64)
        nf = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        aire = np.linalg.norm(nf, axis=1)
        t, nf = t[aire > 1e-9], (nf[aire > 1e-9] / aire[aire > 1e-9][:, None])
        ns = normales(v, t)
        aretes, cote, libre = _aretes(t)
        na = np.zeros((len(aretes), 3))
        for k in range(3):
            np.add.at(na, cote[:, k], nf)
        na /= np.linalg.norm(na, axis=1, keepdims=True) + 1e-12
        sommet_libre = np.zeros(len(v), bool)
        sommet_libre[aretes[libre].ravel()] = True
        d = np.full(self.n, LOIN, np.float32)
        signe = np.zeros(self.n, np.int8)
        bord = np.zeros(self.n, np.bool_)
        _bande(d, signe, bord, v, t, nf, ns, na, cote, libre, sommet_libre, self.bas, self.pas, float(bande))
        return d, signe, bord

    def solide(self, v, f, bande: float = 3.0) -> "Champ":
        """Ajoute un volume fermé, orienté vers l'extérieur."""
        d, signe, _ = self._mesure(v, f, bande)
        connu = signe != 0
        _propage(d, signe, bande)
        d = np.where(connu, d, bande) * np.where(signe == 0, 1, signe)
        np.minimum(self.d, d.astype(np.float32), out=self.d)
        return self

    def feuille(self, v, f, epaisseur: float = 0.25, bande: float = 2.0) -> "Champ":
        """Ajoute un vêtement déjà posé : on reste du côté de ses normales, à `epaisseur` au moins."""
        d, signe, bord = self._mesure(v, f, bande)
        s = np.where(signe == 0, LOIN, np.where(bord, d, d * signe)) - epaisseur
        np.minimum(self.d, s.astype(np.float32), out=self.d)
        return self

    def copie(self) -> "Champ":
        c = object.__new__(Champ)
        c.bas, c.pas, c.n, c.d = self.bas, self.pas, self.n, self.d.copy()
        return c

    def lit(self, p: np.ndarray) -> np.ndarray:
        return lit_tout(self.d, self.bas, self.pas, np.ascontiguousarray(p, np.float64))

    def pente(self, p: np.ndarray) -> np.ndarray:
        """Direction qui s'éloigne de l'obstacle."""
        h = self.pas
        g = np.stack([self.lit(p + e) - self.lit(p - e) for e in np.eye(3) * h], -1)
        return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)


@njit(cache=True, fastmath=True)
def lit(d, bas, pas, x, y, z):
    a, b, c = (x - bas[0]) / pas, (y - bas[1]) / pas, (z - bas[2]) / pas
    n0, n1, n2 = d.shape
    if a < 0 or b < 0 or c < 0 or a >= n0 - 1 or b >= n1 - 1 or c >= n2 - 1:
        return LOIN
    i, j, k = int(a), int(b), int(c)
    a -= i; b -= j; c -= k
    return ((d[i, j, k] * (1 - a) + d[i + 1, j, k] * a) * (1 - b) + (d[i, j + 1, k] * (1 - a) + d[i + 1, j + 1, k] * a) * b) * (1 - c) \
        + ((d[i, j, k + 1] * (1 - a) + d[i + 1, j, k + 1] * a) * (1 - b) + (d[i, j + 1, k + 1] * (1 - a) + d[i + 1, j + 1, k + 1] * a) * b) * c


@njit(cache=True)
def lit_tout(d, bas, pas, p):
    r = np.empty(len(p))
    for i in range(len(p)):
        r[i] = lit(d, bas, pas, p[i, 0], p[i, 1], p[i, 2])
    return r
