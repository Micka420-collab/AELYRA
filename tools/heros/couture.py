"""Couture : des patrons à plat, cousus, qui tombent sur le corps.

Un vêtement est un patron en centimètres. Ses mailles gardent leur longueur, plient selon l'étoffe, butent
sur le corps avec du frottement et ne se traversent pas entre elles. La dynamique est par positions (XPBD),
en petits pas, avec des contraintes coloriées : même entrée, même résultat.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numba import njit, prange
from scipy.spatial import Delaunay, cKDTree

G = 981.0


# ---- champ de distance ------------------------------------------------------------------------------------
class Obstacle:
    """Distance signée à des maillages, positive dehors, sur une grille régulière.

    `ouvert` : une étoffe a un bord. Ce qui est au-delà du bord est dehors, même un peu plus bas que l'étoffe.
    """

    def __init__(self, morceaux, pas=.9, marge=6.0, bas=None, haut=None, workers=-1, ouvert=False):
        from personnages.maillage import normales_sommets

        P, N, B = [], [], []
        for v, f in morceaux:
            f = np.asarray(f)
            t = f if f.shape[1] == 3 else np.concatenate([f[:, [0, 1, 2]], f[f[:, 3] >= 0][:, [0, 2, 3]]])
            n = normales_sommets(v, t)
            u = np.unique(t)
            P.append(np.asarray(v)[u]), N.append(n[u])
            # milieux des grandes arêtes : la distance reste juste entre deux sommets éloignés
            e, fois = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0, return_counts=True)
            bord = np.zeros(len(v), bool)
            bord[e[fois == 1].ravel()] = True
            B.append(bord[u])
            L = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
            fois, e = fois[L > 1.2 * pas], e[L > 1.2 * pas]
            if len(e):
                B.append(fois == 1)
                P.append(.5 * (v[e[:, 0]] + v[e[:, 1]]))
                m = n[e[:, 0]] + n[e[:, 1]]
                N.append(m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9))
        P, N = np.concatenate(P), np.concatenate(N)
        self.bas = np.asarray(P.min(0) - marge if bas is None else bas, float)
        h = np.asarray(P.max(0) + marge if haut is None else haut, float)
        self.pas = float(pas)
        self.n = np.ceil((h - self.bas) / pas).astype(int) + 1
        ax = [self.bas[k] + np.arange(self.n[k]) * pas for k in range(3)]
        q = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        d, i = cKDTree(P).query(q, k=5, workers=workers)
        plan = ((q[:, None] - P[i]) * N[i]).sum(-1)
        w = 1 / (d + .04) ** 2
        s = (plan * w).sum(1) / w.sum(1)
        # près de la surface, la distance au plan est plus juste que la distance au sommet
        proche = np.clip(1 - d[:, 0] / (1.6 * pas), 0, 1)
        loin = np.where(s >= 0, d[:, 0], -d[:, 0])
        r = loin * (1 - proche) + s * proche
        if ouvert:
            r = np.where(np.concatenate(B)[i[:, 0]], d[:, 0], r)
        self.d = r.reshape(self.n).astype(np.float32)

    def union(self, autre):
        if (self.n != autre.n).any() or np.abs(self.bas - autre.bas).max() > 1e-6:
            raise ValueError("les deux champs n'ont pas la même grille")
        r = object.__new__(Obstacle)
        r.bas, r.pas, r.n, r.d = self.bas, self.pas, self.n, np.minimum(self.d, autre.d)
        return r

    def enfle(self, e, z0, z1, fondu=1.5):
        """Le même volume, plus épais de `e` entre deux hauteurs : une botte, un pantalon déjà porté."""
        z = self.bas[2] + np.arange(self.n[2]) * self.pas
        k = np.clip((z - z0) / fondu + .5, 0, 1) * np.clip((z1 - z) / fondu + .5, 0, 1)
        r = object.__new__(Obstacle)
        r.bas, r.pas, r.n, r.d = self.bas, self.pas, self.n, (self.d - (e * k).astype(np.float32))
        return r

    def lit(self, p):
        p = np.asarray(p, float)
        r = np.zeros((len(p), 4))
        _lit_tout(self.d, self.bas, self.pas, p, r)
        return r[:, 0], r[:, 1:]


@njit(cache=True, fastmath=True, inline="always")
def _lit(d, bas, pas, x, y, z):
    a, b, c = (x - bas[0]) / pas, (y - bas[1]) / pas, (z - bas[2]) / pas
    n0, n1, n2 = d.shape
    if not (a >= 0 and b >= 0 and c >= 0 and a < n0 - 1 and b < n1 - 1 and c < n2 - 1):
        return 1e3, 0.0, 0.0, 1.0
    i, j, k = int(a), int(b), int(c)
    a -= i
    b -= j
    c -= k
    d000, d001, d010, d011 = d[i, j, k], d[i, j, k + 1], d[i, j + 1, k], d[i, j + 1, k + 1]
    d100, d101, d110, d111 = d[i + 1, j, k], d[i + 1, j, k + 1], d[i + 1, j + 1, k], d[i + 1, j + 1, k + 1]
    e00, e01 = d000 * (1 - a) + d100 * a, d001 * (1 - a) + d101 * a
    e10, e11 = d010 * (1 - a) + d110 * a, d011 * (1 - a) + d111 * a
    f0, f1 = e00 * (1 - b) + e10 * b, e01 * (1 - b) + e11 * b
    v = f0 * (1 - c) + f1 * c
    gx = ((d100 - d000) * (1 - b) + (d110 - d010) * b) * (1 - c) + ((d101 - d001) * (1 - b) + (d111 - d011) * b) * c
    gy = (e10 - e00) * (1 - c) + (e11 - e01) * c
    gz = f1 - f0
    l = (gx * gx + gy * gy + gz * gz) ** .5 + 1e-9
    return v, gx / l, gy / l, gz / l


@njit(cache=True, parallel=True)
def _lit_tout(d, bas, pas, p, r):
    for i in prange(len(p)):
        r[i, 0], r[i, 1], r[i, 2], r[i, 3] = _lit(d, bas, pas, p[i, 0], p[i, 1], p[i, 2])


# ---- patrons -------------------------------------------------------------------------------------------------
def dans_polygone(p, c):
    x, y = p[:, 0], p[:, 1]
    r = np.zeros(len(p), bool)
    j = len(c) - 1
    for i in range(len(c)):
        k = ((c[i, 1] > y) != (c[j, 1] > y))
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= k & (x < (c[j, 0] - c[i, 0]) * (y - c[i, 1]) / (c[j, 1] - c[i, 1]) + c[i, 0])
        j = i
    return r


def maille(contour, h, trous=(), phase=(0.0, 0.0)):
    """Remplit un patron d'un réseau presque équilatéral. Le contour garde ses points, dans l'ordre, en tête."""
    bords = [np.asarray(contour, float)] + [np.asarray(t, float) for t in trous]
    c = bords[0]
    b, a = c.min(0), c.max(0)
    y = np.arange(b[1] + (.5 - phase[1]) * h, a[1], h * np.sqrt(3) / 2)
    rangs = [np.arange(b[0] + (.5 * (k % 2) - phase[0]) * h, a[0], h) for k in range(len(y))]
    p = np.concatenate([np.column_stack([r, np.full(len(r), v)]) for r, v in zip(rangs, y)])
    g = dans_polygone(p, c)
    for t in bords[1:]:
        g &= ~dans_polygone(p, t)
    p = p[g]
    fixe = np.concatenate(bords)
    p = p[cKDTree(fixe).query(p)[0] > .62 * h]
    # aucun point libre dans le cercle d'un segment du bord : le bord reste une arête de la triangulation
    arbre = cKDTree(p)
    hors = np.ones(len(p), bool)
    for l in bords:
        q = np.roll(l, -1, axis=0)
        for i in arbre.query_ball_point(.5 * (l + q), .55 * np.linalg.norm(q - l, axis=1) + 1e-6):
            hors[i] = False
    p = p[hors]
    P = np.concatenate([fixe, p])
    f, k = Delaunay(P).simplices, 0
    for l in bords:
        f = _impose(P, f, np.column_stack([k + np.arange(len(l)), k + np.roll(np.arange(len(l)), -1)]))
        k += len(l)
    m = P[f].mean(1)
    g = dans_polygone(m, c)
    for t in bords[1:]:
        g &= ~dans_polygone(m, t)
    e1, e2 = P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]
    s = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    f = f[g & (np.abs(s) > 1e-3 * h * h)]
    s = s[g & (np.abs(s) > 1e-3 * h * h)]
    f[s < 0] = f[s < 0][:, ::-1]
    return P, f


def _impose(P, f, segments):
    """Rétablit les arêtes du bord que la triangulation a sautées, en basculant des diagonales."""
    def aire(a, b, c):
        return (P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1]) - (P[b, 1] - P[a, 1]) * (P[c, 0] - P[a, 0])

    f = [tuple(int(x) for x in q) for q in f]
    autour = {}
    for k, q in enumerate(f):
        for i in range(3):
            autour.setdefault(frozenset((q[i], q[(i + 1) % 3])), set()).add(k)
    for a, b in segments:
        a, b = int(a), int(b)
        for _ in range(200):
            if frozenset((a, b)) in autour and autour[frozenset((a, b))]:
                break
            fait = False
            for e, ks in list(autour.items()):
                if len(ks) != 2 or a in e or b in e:
                    continue
                i, j = tuple(e)
                if aire(a, b, i) * aire(a, b, j) >= 0 or aire(i, j, a) * aire(i, j, b) >= 0:
                    continue
                k1, k2 = tuple(ks)
                u = next(x for x in f[k1] if x not in e)
                v = next(x for x in f[k2] if x not in e)
                if aire(u, v, i) * aire(u, v, j) >= 0:
                    continue
                for k in (k1, k2):
                    for s in range(3):
                        autour[frozenset((f[k][s], f[k][(s + 1) % 3]))].discard(k)
                f[k1], f[k2] = (u, v, i), (u, v, j)
                for k in (k1, k2):
                    for s in range(3):
                        autour.setdefault(frozenset((f[k][s], f[k][(s + 1) % 3])), set()).add(k)
                fait = True
                break
            if not fait:
                raise ValueError("un bord du patron ne peut pas être rétabli : contour croisé ?")
    return np.array(f)


def echantillonne(p, n, ferme=False):
    """n points à pas égal le long d'une ligne."""
    p = np.asarray(p, float)
    if ferme:
        p = np.vstack([p, p[:1]])
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    u = np.linspace(0, l[-1], n + 1)[:-1] if ferme else np.linspace(0, l[-1], n)
    return np.column_stack([np.interp(u, l, p[:, k]) for k in range(p.shape[1])])


# ---- le vêtement ------------------------------------------------------------------------------------------------
@dataclass
class Etoffe:
    """Ce qu'est un tissu pour le calcul : raideur en longueur, en pli, épaisseur, frottement."""

    pli: float = 2e-5  # plus petit, plus raide
    fil: float = 1e-8
    epaisseur: float = .45  # jeu avec le corps, en cm
    soi: float = .8  # jeu entre deux couches
    frotte: float = .45
    amorti: float = 1.2


LAINE = Etoffe(4e-6, 1e-8, .45, .8, .45, 1.2)
MATELASSE = Etoffe(2e-7, 2e-9, .75, 1.0, .5, 2.0)
TOILE = Etoffe(2.5e-5, 1e-8, .30, .7, .45, 1.2)
CUIR = Etoffe(4e-7, 1e-9, .35, .8, .55, 2.0)


class Vetement:
    def __init__(self, x, f, patron=None, aisance=None, etoffe=LAINE, coins=None):
        """`patron` (n, 2) ou `coins` (m, 3, 2) donne les longueurs au repos ; sinon celles de `x`, fois `aisance`."""
        self.x = np.asarray(x, float).copy()
        self.f = np.asarray(f, np.int64)
        self.etoffe = etoffe
        self.patron = None if patron is None else np.asarray(patron, float)
        self.coins = self.patron[self.f] if coins is None and patron is not None else coins
        self.aisance = aisance
        self.masse = np.ones(len(self.x))
        self.attaches = []  # (indices, cibles, souplesse)
        self._contraintes()

    def _contraintes(self):
        f = self.f
        src = self.coins if self.coins is not None else self.x[f]
        ii, jj, kk, ll = [], [], [], []
        for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            ii.append(f[:, a]), jj.append(f[:, b]), kk.append(f[:, c])
            ll.append(np.linalg.norm(src[:, a] - src[:, b], axis=1))
        i, j, k, l = (np.concatenate(z) for z in (ii, jj, kk, ll))
        cle = np.minimum(i, j) * len(self.x) + np.maximum(i, j)
        o = np.argsort(cle, kind="stable")
        cle, i, j, k, l = cle[o], i[o], j[o], k[o], l[o]
        u, deb, nb = np.unique(cle, return_index=True, return_counts=True)
        e = np.column_stack([i[deb], j[deb]])
        L = np.add.reduceat(l, deb) / nb
        if self.aisance is not None:
            m = .5 * (self.x[e[:, 0]] + self.x[e[:, 1]])
            d = self.x[e[:, 1]] - self.x[e[:, 0]]
            L = L * self.aisance(m, d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))
        # pli : les deux sommets opposés à une arête commune
        deux = nb == 2
        p = np.column_stack([k[deb[deux]], k[deb[deux] + 1]])
        a, b = e[deux, 0], e[deux, 1]
        if self.coins is not None:
            # à plat : on déplie les deux triangles autour de l'arête
            t = np.tile(np.arange(len(f)), 3)[o]
            sm = np.repeat(np.arange(3), len(f))[o]
            def plat(rang):
                T, S = t[rang], sm[rang]
                A, B, C = src[T, S], src[T, (S + 1) % 3], src[T, (S + 2) % 3]
                AB = B - A
                n = np.maximum(np.linalg.norm(AB, axis=1), 1e-9)
                x = ((C - A) * AB).sum(1) / n
                y = np.abs(AB[:, 0] * (C - A)[:, 1] - AB[:, 1] * (C - A)[:, 0]) / n
                sens = i[rang] == np.minimum(a, b)
                return np.where(sens, x, n - x), y
            x0, y0 = plat(deb[deux])
            x1, y1 = plat(deb[deux] + 1)
            Lp = np.hypot(x0 - x1, y0 + y1)
        else:
            Lp = np.linalg.norm(self.x[p[:, 0]] - self.x[p[:, 1]], axis=1)
            if self.aisance is not None:
                m = .5 * (self.x[a] + self.x[b])
                d = self.x[p[:, 1]] - self.x[p[:, 0]]
                Lp = Lp * self.aisance(m, d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))
        garde = p[:, 0] != p[:, 1]
        self.aretes, self.repos = e, L
        self.plis, self.repos_plis = p[garde], Lp[garde]
        self.pas = float(np.median(L))

    def attache(self, indices, cibles=None, souplesse=0.0):
        """Retient des sommets : cousus (souplesse 0) ou tirés vers un point."""
        i = np.asarray(indices, np.int64)
        self.attaches.append([i, self.x[i].copy() if cibles is None else np.asarray(cibles, float).copy(), float(souplesse)])
        return self

    def affine(self):
        """Coupe chaque triangle en quatre, positions lissées, même patron."""
        f, n = self.f, len(self.x)
        e = self.aretes
        cle = np.minimum(e[:, 0], e[:, 1]) * n + np.maximum(e[:, 0], e[:, 1])
        o = np.argsort(cle)
        def mil(a, b):
            return n + o[np.searchsorted(cle[o], np.minimum(a, b) * n + np.maximum(a, b))]
        ab, bc, ca = mil(f[:, 0], f[:, 1]), mil(f[:, 1], f[:, 2]), mil(f[:, 2], f[:, 0])
        g = np.concatenate([np.column_stack(z) for z in ((f[:, 0], ab, ca), (ab, f[:, 1], bc), (ca, bc, f[:, 2]), (ab, bc, ca))])
        x = np.concatenate([self.x, .5 * (self.x[e[:, 0]] + self.x[e[:, 1]])])
        c = None
        if self.coins is not None:
            q = self.coins
            mab, mbc, mca = .5 * (q[:, 0] + q[:, 1]), .5 * (q[:, 1] + q[:, 2]), .5 * (q[:, 2] + q[:, 0])
            c = np.concatenate([np.stack(z, 1) for z in ((q[:, 0], mab, mca), (mab, q[:, 1], mbc), (mca, mbc, q[:, 2]), (mab, mbc, mca))])
        r = object.__new__(Vetement)
        r.x, r.f, r.etoffe, r.coins, r.masse, r.attaches, r.aisance = x, g, self.etoffe, c, np.ones(len(x)), [], None
        r.patron = None if self.patron is None else np.concatenate([self.patron, .5 * (self.patron[e[:, 0]] + self.patron[e[:, 1]])])
        r.parents = e
        if c is None:
            # longueurs au repos de la maille grossière, réparties
            r._contraintes()
            r._longueurs_de(self, n)
        else:
            r._contraintes()
        return r

    def _longueurs_de(self, gros, n):
        """Sans patron, une demi-arête garde la moitié de la longueur au repos ; les autres suivent leur triangle."""
        L = {}
        for (a, b), l in zip(np.sort(gros.aretes, 1).tolist(), gros.repos.tolist()):
            L[a, b] = l
        par = gros.aretes
        r = self.repos
        for q, (a, b) in enumerate(self.aretes.tolist()):
            if (a >= n) != (b >= n):
                m, s = (a, b) if a >= n else (b, a)
                p0, p1 = par[m - n]
                r[q] = .5 * L[min(p0, p1), max(p0, p1)]
            else:
                # arête intérieure entre deux milieux : moitié de l'arête parallèle
                c = set(par[a - n].tolist()) ^ set(par[b - n].tolist())
                u, v = sorted(c) if len(c) == 2 else (None, None)
                if (u, v) in L:
                    r[q] = .5 * L[u, v]

    def simule(self, obstacle, secondes=2.0, sous_pas=18, images_s=60, gravite=(0, 0, -G), vent=None, soi=True, pousse=None, suit=None, garde=None, murit=0.0):
        """Fait tomber le vêtement. `vent(t, x)` et `pousse(t)` changent les forces et les attaches au fil du temps.

        `murit` : durée pendant laquelle les longueurs passent de celles de la pose à celles du patron. Une étoffe posée
        loin de sa forme ne claque pas et ne s'emmêle pas.
        """
        et, n = self.etoffe, len(self.x)
        dt = 1 / images_s / sous_pas
        if not hasattr(self, "v"):
            self.v = np.zeros_like(self.x)
        w = 1 / self.masse
        att = np.full(n, -1.0)
        cible = self.x.copy()
        for i, c, s in self.attaches:
            att[i] = s / dt ** 2
            cible[i] = c
            if s == 0:
                w[i] = 0
        ea, el, ed = colorie(self.aretes, self.repos, n)
        pa, pl, pd = colorie(self.plis, self.repos_plis, n)
        fin, debut = (el, pl), None
        if murit > 0:
            debut = tuple(np.linalg.norm(self.x[c[:, 0]] - self.x[c[:, 1]], axis=1) for c in (ea, pa))
        h = self.pas
        af, ap = et.fil / dt ** 2, et.pli / dt ** 2
        d0 = obstacle.d if obstacle is not None else np.full((2, 2, 2), 1e3, np.float32)
        bas = obstacle.bas if obstacle is not None else np.zeros(3)
        pg = obstacle.pas if obstacle is not None else 1.0
        jeu = min(et.soi, .92 * h)
        # deux voisins sur l'étoffe ne se repoussent pas au-delà de leur distance au repos
        films = []
        for im in range(int(round(secondes * images_s))):
            t = im / images_s
            if pousse is not None:
                i, c = pousse(t)
                cible[i] = c
            if debut is not None:
                k = min(t / murit, 1.0)
                el, pl = (a + (b - a) * k for a, b in zip(debut, fin))
            g = np.asarray(gravite, float)
            acc = np.zeros((n, 3)) if vent is None else np.asarray(vent(t, self.x), float)
            if suit is not None:
                d0, bas, pg = suit(t)
            pi, pj = (voisins(self.x, jeu * 1.9) if soi else (np.zeros(n + 1, np.int64), np.zeros(0, np.int64)))
            _pas(self.x, self.v, w, ea, el, ed, pa, pl, pd, pi, pj, d0, bas, pg, g, acc, att, cible, af, ap, et.epaisseur, jeu, et.frotte, et.amorti, dt, sous_pas, h)
            if garde is not None and im % garde == 0:
                films.append(self.x.copy())
        return films if garde is not None else self


def colorie(c, l, n):
    """Range les contraintes par couleur : deux de même couleur ne partagent aucun sommet."""
    k = _couleurs(c.astype(np.int64), n)
    o = np.argsort(k, kind="stable")
    deb = np.r_[0, np.cumsum(np.bincount(k))]
    return c[o].astype(np.int64), np.asarray(l, float)[o], deb.astype(np.int64)


@njit(cache=True)
def _couleurs(c, n):
    pris = np.zeros(n, np.uint64)
    k = np.zeros(len(c), np.int64)
    for q in range(len(c)):
        u = pris[c[q, 0]] | pris[c[q, 1]]
        z = 0
        while z < 63 and (u >> np.uint64(z)) & np.uint64(1):
            z += 1
        k[q] = z
        b = np.uint64(1) << np.uint64(z)
        pris[c[q, 0]] |= b
        pris[c[q, 1]] |= b
    return k


@njit(cache=True)
def _case(x, r, n):
    """Table de hachage des cases : tri par comptage."""
    m = 2 * n + 1
    h = np.empty(n, np.int64)
    for i in range(n):
        a, b, c = int(np.floor(x[i, 0] / r)), int(np.floor(x[i, 1] / r)), int(np.floor(x[i, 2] / r))
        h[i] = abs((a * 92837111) ^ (b * 689287499) ^ (c * 283923481)) % m
    deb = np.zeros(m + 1, np.int64)
    for i in range(n):
        deb[h[i] + 1] += 1
    for i in range(m):
        deb[i + 1] += deb[i]
    pos = deb.copy()
    q = np.empty(n, np.int64)
    for i in range(n):
        q[pos[h[i]]] = i
        pos[h[i]] += 1
    return deb, q, m


@njit(cache=True, parallel=True)
def _cherche(x, r, deb, q, m, nb, pj, remplit, pi):
    n = len(x)
    for i in prange(n):
        a, b, c = int(np.floor(x[i, 0] / r)), int(np.floor(x[i, 1] / r)), int(np.floor(x[i, 2] / r))
        vus = np.empty(27, np.int64)
        nv = 0
        k = 0
        for u in range(-1, 2):
            for v in range(-1, 2):
                for w in range(-1, 2):
                    h = abs(((a + u) * 92837111) ^ ((b + v) * 689287499) ^ ((c + w) * 283923481)) % m
                    deja = False
                    for z in range(nv):
                        if vus[z] == h:
                            deja = True
                            break
                    if deja:
                        continue
                    vus[nv] = h
                    nv += 1
                    for s in range(deb[h], deb[h + 1]):
                        j = q[s]
                        if j != i and (x[i, 0] - x[j, 0]) ** 2 + (x[i, 1] - x[j, 1]) ** 2 + (x[i, 2] - x[j, 2]) ** 2 < r * r:
                            if remplit:
                                pj[pi[i] + k] = j
                            k += 1
        nb[i] = k


def voisins(x, r):
    n = len(x)
    deb, q, m = _case(x, r, n)
    nb = np.zeros(n, np.int64)
    _cherche(x, r, deb, q, m, nb, np.zeros(1, np.int64), False, np.zeros(1, np.int64))
    pi = np.r_[0, np.cumsum(nb)].astype(np.int64)
    pj = np.empty(pi[-1], np.int64)
    _cherche(x, r, deb, q, m, nb, pj, True, pi)
    return pi, pj


@njit(cache=True, parallel=True, fastmath=True)
def _resout(x, w, c, l, deb, a):
    for k in range(len(deb) - 1):
        for q in prange(deb[k], deb[k + 1]):
            i, j = c[q, 0], c[q, 1]
            s = w[i] + w[j]
            if s == 0:
                continue
            d0, d1, d2 = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
            n = (d0 * d0 + d1 * d1 + d2 * d2) ** .5
            if n < 1e-9:
                continue
            u = -(n - l[q]) / (s + a) / n
            x[i, 0] += w[i] * u * d0
            x[i, 1] += w[i] * u * d1
            x[i, 2] += w[i] * u * d2
            x[j, 0] -= w[j] * u * d0
            x[j, 1] -= w[j] * u * d1
            x[j, 2] -= w[j] * u * d2


@njit(cache=True, parallel=True, fastmath=True)
def _pas(x, v, w, ea, el, ed, pa, pl, pd, pi, pj, d, bas, pg, g, acc, att, cible, af, ap, ep, jeu, mu, amorti, dt, nsp, h):
    n = len(x)
    p = np.empty_like(x)
    dx = np.zeros_like(x)
    frein = np.exp(-amorti * dt)
    vmax = .45 * h / dt
    soi = len(pj) > 0
    j2 = jeu * jeu
    for s in range(nsp):
        for i in prange(n):
            for k in range(3):
                p[i, k] = x[i, k]
            if w[i] == 0:
                for k in range(3):
                    x[i, k] = cible[i, k]
                continue
            q = 0.0
            for k in range(3):
                v[i, k] = (v[i, k] + (g[k] + acc[i, k]) * dt) * frein
                q += v[i, k] ** 2
            q = q ** .5
            f = min(1.0, vmax / (q + 1e-9))
            for k in range(3):
                x[i, k] += v[i, k] * f * dt
            if att[i] > 0:
                a = w[i] / (w[i] + att[i])
                for k in range(3):
                    x[i, k] += (cible[i, k] - x[i, k]) * a
        _resout(x, w, ea, el, ed, af)
        _resout(x, w, pa, pl, pd, ap)
        if soi:
            for i in prange(n):
                c0 = c1 = c2 = 0.0
                nb = 0
                for z in range(pi[i], pi[i + 1]):
                    j = pj[z]
                    e0, e1, e2 = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
                    r2 = e0 * e0 + e1 * e1 + e2 * e2
                    if r2 < j2 and r2 > 1e-12 and w[i] > 0:
                        r = r2 ** .5
                        m = .5 if w[j] > 0 else 1.0
                        u = m * (jeu - r) / r
                        # frottement entre couches
                        f0, f1, f2 = (x[j, 0] - p[j, 0]) - (x[i, 0] - p[i, 0]), (x[j, 1] - p[j, 1]) - (x[i, 1] - p[i, 1]), (x[j, 2] - p[j, 2]) - (x[i, 2] - p[i, 2])
                        c0 += u * e0 + .12 * f0
                        c1 += u * e1 + .12 * f1
                        c2 += u * e2 + .12 * f2
                        nb += 1
                k = 1.0 / max(nb, 1) if nb > 1 else 1.0
                k = min(1.0, k * 1.6)
                dx[i, 0], dx[i, 1], dx[i, 2] = c0 * k, c1 * k, c2 * k
            for i in prange(n):
                for k in range(3):
                    x[i, k] += dx[i, k]
        for i in prange(n):
            if w[i] == 0:
                continue
            e, n0, n1, n2 = _lit(d, bas, pg, x[i, 0], x[i, 1], x[i, 2])
            if e < ep:
                u = ep - e
                if u > .5 * pg + .6:
                    u = .5 * pg + .6
                x[i, 0] += u * n0
                x[i, 1] += u * n1
                x[i, 2] += u * n2
                t0, t1, t2 = x[i, 0] - p[i, 0], x[i, 1] - p[i, 1], x[i, 2] - p[i, 2]
                a = t0 * n0 + t1 * n1 + t2 * n2
                t0 -= a * n0
                t1 -= a * n1
                t2 -= a * n2
                l = (t0 * t0 + t1 * t1 + t2 * t2) ** .5
                if l > 1e-9:
                    f = min(1.0, mu * u / l) if l > mu * u else 1.0
                    x[i, 0] -= f * t0
                    x[i, 1] -= f * t1
                    x[i, 2] -= f * t2
        for i in prange(n):
            for k in range(3):
                v[i, k] = (x[i, k] - p[i, k]) / dt


def controle(v, n_aretes, repos):
    """Étirement du vêtement : part moyenne et au pire."""
    l = np.linalg.norm(v[n_aretes[:, 0]] - v[n_aretes[:, 1]], axis=1) / repos
    return float(np.mean(l)), float(np.percentile(l, 99)), float(l.max())
