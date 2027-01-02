"""Oréa | Maison Sauge 07. La toile : un maillage que l'on coud pièce par pièce, en mètres, sans Blender.

Chaque pièce (poutre, pierre, ardoise, plante) ajoute ses points, ses faces, sa matière, sa lecture de texture et trois usures :
`use` (arêtes touchées, décapées), `sale` (suie, mousse, coulure) et `alea` (teinte propre à la pièce). L'ombre de contact
est calculée à la fin, sur la maison montée. Tout dépend d'une graine : deux machines fabriquent la même maison.
"""
from math import cos, pi, sin

import numpy as np

TAU = 2 * pi


def vec(*a):
    return np.array(a if len(a) > 1 else a[0], float)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n < 1e-12, 1, n)


def tourne(axe, angle):
    """Matrice de rotation autour d'un axe."""
    x, y, z = unit(axe)
    c, s, k = cos(angle), sin(angle), 1 - cos(angle)
    return np.array([[c + x * x * k, x * y * k - z * s, x * z * k + y * s], [y * x * k + z * s, c + y * y * k, y * z * k - x * s], [z * x * k - y * s, z * y * k + x * s, c + z * z * k]])


def repere(direction, haut=(0, 0, 1)):
    """Trois axes directs : côté, dessus, avant (côté × dessus = avant). `avant` suit la direction donnée."""
    a = unit(direction)
    h = np.asarray(haut, float)
    if abs(np.dot(a, unit(h))) > .999:
        h = vec(0, 1, 0) if abs(a[1]) < .9 else vec(1, 0, 0)
    c = unit(np.cross(h, a))
    return np.array([c, np.cross(a, c), a])


# -- hasard et bruit -----------------------------------------------------------
def _brasse(n):
    n = np.asarray(n, np.uint64)
    with np.errstate(over="ignore"):
        n = (n ^ (n >> np.uint64(33))) * np.uint64(0xff51afd7ed558ccd)
        n = (n ^ (n >> np.uint64(33))) * np.uint64(0xc4ceb9fe1a85ec53)
        return n ^ (n >> np.uint64(33))


def bruit(p, echelle=1., graine=0):
    """Bruit de valeur lissé, entre -1 et 1. `p` : (..., 3) ou (..., 1). Mêmes nombres sur toutes les machines."""
    p = np.asarray(p, float) * echelle
    if p.shape[-1] < 3:
        p = np.concatenate([p, np.zeros(p.shape[:-1] + (3 - p.shape[-1],))], -1)
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                with np.errstate(over="ignore"):
                    h = (i[..., 0] + dx).astype(np.uint64) * np.uint64(73856093) ^ (i[..., 1] + dy).astype(np.uint64) * np.uint64(19349663) ^ (i[..., 2] + dz).astype(np.uint64) * np.uint64(83492791) ^ np.uint64(graine * 2654435761 % (1 << 63))
                v = (_brasse(h) >> np.uint64(40)).astype(float) / float(1 << 24) * 2 - 1
                out = out + v * (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
    return out


def nuage(p, echelle=1., graine=0, octaves=4, gain=.5):
    out, a, t = 0, 1., 0.
    for o in range(octaves):
        out = out + a * bruit(p, echelle * 2.03 ** o, graine + 17 * o)
        t, a = t + a, a * gain
    return out / t


class Hasard:
    """Petit tirage reproductible, indépendant de la version de Python ou de numpy."""

    def __init__(self, graine):
        self.n = int(graine) * 1000003 + 11

    def __call__(self, a=0., b=1.):
        self.n += 1
        return a + (b - a) * float(_brasse(np.uint64(self.n * 0x9E3779B97F4A7C15 % (1 << 64))) >> np.uint64(11)) / float(1 << 53)

    def parmi(self, suite):
        return suite[min(len(suite) - 1, int(self() * len(suite)))]

    def signe(self):
        return 1 if self() < .5 else -1


# -- toile ---------------------------------------------------------------------
class Toile:
    def __init__(self, nom, graine=7):
        self.nom, self.h = nom, Hasard(graine)
        self.graine = graine
        self.P, self.F, self.T, self.M, self.C, self.G = [], [], [], [], [], []     # points, faces, lectures, matières, usures, lissage
        self.n = 0
        self.pivot = vec(0, 0, 0)
        self.creux = []                                                             # volumes de collision : (centre, taille, lacet, tangage) ou points
        self.ancres = {}                                                            # nom -> (point, lacet) : lampes, trophées, charnières

    def pose(self, points, faces, uv, matiere, use=0., sale=0., alea=None, lisse=True):
        """points (n,3) ; faces : (m,4) ou (m,3), -1 pour un triangle ; uv (m,4,2) ou (m,3,2), en mètres, fil du bois le long de v."""
        points, faces, uv = np.asarray(points, float), np.asarray(faces, np.int64), np.asarray(uv, float)
        if len(faces) == 0:
            return self
        if faces.shape[1] == 3:
            faces = np.concatenate([faces, -np.ones((len(faces), 1), np.int64)], 1)
            uv = np.concatenate([uv, uv[:, :1]], 1)
        n = len(points)
        c = np.empty((n, 3))
        c[:, 0], c[:, 1], c[:, 2] = use, sale, self.h() if alea is None else alea
        self.P.append(points)
        self.F.append(np.where(faces >= 0, faces + self.n, -1))
        self.T.append(uv)
        self.M += [matiere] * len(faces) if isinstance(matiere, str) else list(matiere)
        self.C.append(np.clip(c, 0, 1))
        self.G.append(np.full(len(faces), bool(lisse)))
        self.n += n
        return self

    def tout(self):
        if not self.P:
            raise ValueError("Toile vide : " + self.nom)
        return np.concatenate(self.P), np.concatenate(self.F), np.concatenate(self.T), self.M, np.concatenate(self.C), np.concatenate(self.G)

    def coud(self, autre, matrice=None, a=(0, 0, 0)):
        """Ajoute une autre toile, tournée puis déplacée."""
        R = np.eye(3) if matrice is None else np.asarray(matrice, float)
        for p, f, t, c, g in zip(autre.P, autre.F, autre.T, autre.C, autre.G):
            self.P.append(p @ R.T + np.asarray(a, float))
            self.F.append(np.where(f >= 0, f + self.n, -1))
            self.T.append(t)
            self.C.append(c)
            self.G.append(g)
        self.M += autre.M
        self.n += autre.n
        return self

    def echelle(self, k):
        """La pièce agrandie k fois ; la matière garde son grain."""
        self.P, self.T = [p * k for p in self.P], [l * k for l in self.T]
        self.creux = [(tuple(x * k for x in c), tuple(x * k for x in d), a, b, r) for c, d, a, b, r in self.creux]
        self.ancres = {n: (tuple(x * k for x in p), a) for n, (p, a) in self.ancres.items()}
        return self

    def miroir(self):
        """La pièce vue dans un miroir, de gauche à droite : points, faces, collisions et ancres."""
        self.P = [p * vec(-1, 1, 1) for p in self.P]
        for i, (f, l) in enumerate(zip(self.F, self.T)):
            tri = f[:, 3] < 0
            self.F[i] = np.where(tri[:, None], f[:, [0, 2, 1, 3]], f[:, [0, 3, 2, 1]])
            self.T[i] = np.where(tri[:, None, None], l[:, [0, 2, 1, 0]], l[:, [0, 3, 2, 1]])
        self.creux = [((-c[0], c[1], c[2]), d, -a, b, -r) for c, d, a, b, r in self.creux]
        self.ancres = {k: ((-p[0], p[1], p[2]), -a) for k, (p, a) in self.ancres.items()}
        return self

    def epure(self, pres=1e-6):
        """Retire les faces sans surface (pointes, pôles des pièces tournées) : Unreal les jetterait sans le dire, et le compte ne serait plus vrai."""
        P, i, F, T, M, G = np.concatenate(self.P), 0, [], [], [], []
        for f, l, g in zip(self.F, self.T, self.G):
            m, i = np.array(self.M[i:i + len(f)], object), i + len(f)
            tri = f[:, 3] < 0
            q = np.where(tri[:, None], f[:, [0, 1, 2, 2]], f)
            double = np.linalg.norm(P[q] - P[np.roll(q, -1, 1)], axis=2) < pres                # le coin k touche le suivant
            reste = 4 - double.sum(1)
            f, l = np.where(tri[:, None], f, q), l.copy()
            mue = ~tri & (reste == 3)                                                          # un quad pincé devient le triangle qu'il est
            if mue.any():
                k = double[mue].argmax(1)
                ordre = (k[:, None] + np.arange(1, 4)) % 4
                f[mue] = np.concatenate([np.take_along_axis(q[mue], ordre, 1), -np.ones((int(mue.sum()), 1), np.int64)], 1)
                coins = np.take_along_axis(l[mue], ordre[..., None], 1)
                l[mue] = np.concatenate([coins, coins[:, :1]], 1)
            garde = reste >= 3
            F.append(f[garde]), T.append(l[garde]), G.append(g[garde])
            M += m[garde].tolist()
        self.F, self.T, self.G, self.M = F, T, G, M
        return self

    def dos_a_dos(self):
        """Deux faces cousues dos à dos sur les mêmes points : Blender efface la seconde sans le dire, et l'objet n'a plus de dos. La seconde reçoit ses propres points."""
        avant, apres = 0, 0                                                                   # rang du premier point de chaque morceau
        for i, (p, f, c) in enumerate(zip(self.P, self.F, self.C)):
            l = np.where(f >= 0, f - avant, -1)
            avant += len(p)
            vue = np.zeros(len(l), bool)
            vue[np.unique(np.sort(l, 1), axis=0, return_index=True)[1]] = True
            if not vue.all():
                q = l[~vue]
                k = q[q >= 0]
                q[q >= 0] = len(p) + np.arange(len(k))
                l[~vue] = q
                self.P[i], self.C[i] = np.concatenate([p, p[k]]), np.concatenate([c, c[k]])
            self.F[i] = np.where(l >= 0, l + apres, -1)
            apres += len(self.P[i])
        return self

    @property
    def triangles(self):
        f = np.concatenate(self.F)
        return int(len(f) * 2 - (f[:, 3] < 0).sum())

    # -- volumes de base -------------------------------------------------------
    def peau(self, anneaux, matiere, u=None, v=None, ferme=True, bouts=(True, True), bout=None, use=0., sale=0., alea=None, lisse=True, du=None, dv=None):
        """Tend une peau entre des anneaux (r, k, 3). Les lectures suivent la longueur vraie, en mètres."""
        A = np.asarray(anneaux, float)
        r, k = A.shape[:2]
        suite = np.arange(k + 1) % k if ferme else np.arange(k)
        if u is None:
            pas = np.linalg.norm(A[:, suite[1:]] - A[:, suite[:-1]], axis=2).mean(0)
            u = np.concatenate([[0], np.cumsum(pas)])
        if v is None:
            pas = np.linalg.norm(A[1:] - A[:-1], axis=2).mean(1)
            v = np.concatenate([[0], np.cumsum(pas)])
        u, v = np.asarray(u) + (self.h(0, 3) if du is None else du), np.asarray(v) + (self.h(0, 3) if dv is None else dv)
        i, j = np.meshgrid(np.arange(r - 1), np.arange(len(suite) - 1), indexing="ij")
        i, j = i.ravel(), j.ravel()
        f = np.stack([i * k + suite[j], i * k + suite[j + 1], (i + 1) * k + suite[j + 1], (i + 1) * k + suite[j]], 1)
        t = np.stack([np.stack([u[a], v[b]], 1) for a, b in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))], 1)
        alea = self.h() if alea is None else alea
        use, sale = (np.broadcast_to(np.asarray(x, float).reshape(-1) if np.ndim(x) else x, r * k).copy() for x in (use, sale))
        self.pose(A.reshape(-1, 3), f, t, matiere, use, sale, alea, lisse)
        for fin, garde in ((0, bouts[0]), (r - 1, bouts[1])):
            if garde and ferme:
                self.couvercle(A[fin], bout or matiere, fin != 0, use[fin * k:fin * k + k].mean(), sale[fin * k:fin * k + k].mean(), alea)
        return self

    def couvercle(self, tour, matiere, dehors=True, use=0., sale=0., alea=None):
        """Ferme un contour par un éventail centré."""
        k, c = len(tour), tour.mean(0)
        R = repere(np.cross(tour[1] - tour[0], tour[k // 2] - tour[0]) + 1e-12)
        q = (np.concatenate([tour, [c]]) - c) @ R[:2].T + self.h(0, 3)
        a, b = np.arange(k), (np.arange(k) + 1) % k
        f = np.stack([a, b, np.full(k, k)], 1)
        if not dehors:
            f = f[:, ::-1]
        return self.pose(np.concatenate([tour, [c]]), f, q[f], matiere, use, sale, alea, False)

    def volume(self, centre, taille, lacet=0., tangage=0., roulis=0.):
        """Boîte de collision, exportée en UCX."""
        self.creux.append((tuple(map(float, centre)), tuple(map(float, taille)), float(lacet), float(tangage), float(roulis)))
        return self

    def ancre(self, nom, point, lacet=0.):
        if nom in self.ancres:
            raise ValueError("Ancre en double : " + nom)
        self.ancres[nom] = (tuple(map(float, point)), float(lacet))
        return self

    def separe(self, choix):
        """Coupe la toile en deux : ce que `choix` (matière -> bool) garde, et le reste. Une moitié vide rend None."""
        moities = []
        for voulu in (True, False):
            t = Toile(self.nom, self.graine)
            i, depart = 0, 0
            for p, f, l, c, g in zip(self.P, self.F, self.T, self.C, self.G):
                mats = self.M[i:i + len(f)]
                ici = np.array([choix(m) == voulu for m in mats])
                if ici.any():
                    q = np.where(f[ici] >= 0, f[ici] - depart, -1)
                    garde = np.unique(q[q >= 0])
                    rang = np.full(len(p) + 1, -1)
                    rang[garde] = np.arange(len(garde))
                    t.P.append(p[garde]), t.F.append(np.where(q >= 0, rang[q] + t.n, -1)), t.T.append(l[ici]), t.C.append(c[garde]), t.G.append(g[ici])
                    t.M += [m for m, v in zip(mats, ici) if v]
                    t.n += len(garde)
                i, depart = i + len(f), depart + len(p)
            moities.append(t if t.P else None)
        return moities
