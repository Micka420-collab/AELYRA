"""Le socle des matières : bruits raccordables, pavages, semis, relief, occlusion, couleur et assemblage.

Une image est un tore : tout ce qui sort par un bord rentre par l'autre, donc les raccords sont justes par construction.
Conventions : x va vers la droite (U), y vers le BAS de l'image (c'est -V), les longueurs et les hauteurs sont en mètres.
Le relief sort ainsi à sa vraie pente, sans réglage à l'oeil.

    t = Toile("crepi")                        # taille du monde et du fichier lues dans matieres.py
    h = 0.002 * t.bruit(0.30, 5, graine=1)    # bruit centré, d'écart type 1, plus grosses mailles de 30 cm
    livrer(t, rampe(h, (-.004, "#BBA"), (.004, "#FFE")), h, rugosite)
"""
from __future__ import annotations

import os

FILS = int(os.environ.get("AELYRA_FILS", "2"))
os.environ.setdefault("NUMBA_NUM_THREADS", str(FILS))

from concurrent.futures import ThreadPoolExecutor
import math
import time

import numpy as np
from numba import njit, prange
from scipy import fft as _fft

from ..commun.matieres import IMAGES, MATIERES, TEXTURES, fichier

GRANDES = ("calcaire_taille", "calcaire_lisse", "pave", "dalle", "crepi", "bois_sombre", "bois_clair", "tuile_rang",
           "carapace", "peau", "ecorce", "herbe", "terre", "enseignes")
ABSENTES = ("feuillage", "eau")             # le feuillage a son auteur ; l'eau n'a pas d'image
F = np.float32
BAS, HAUT = 25.0, 245.0                     # bornes sRVB de la couleur


def cote(nom: str) -> int:
    return 2048 if nom in GRANDES else 1024


# ------------------------------------------------------------------------------------------------ noyaux
@njit(parallel=True, fastmath=True, cache=True)
def _fbm(X, Y, G, dep, FX, FY, amp, mode, out):
    H, W = out.shape
    for j in prange(H):
        for i in range(W):
            s = np.float32(0.0)
            for o in range(len(FX)):
                fx, fy = FX[o], FY[o]
                x, y = X[j, i] * fx, Y[j, i] * fy
                ix, iy = math.floor(x), math.floor(y)
                tx, ty = np.float32(x - ix), np.float32(y - iy)
                a, b = int(ix), int(iy)
                while a < 0:
                    a += fx
                while a >= fx:
                    a -= fx
                while b < 0:
                    b += fy
                while b >= fy:
                    b -= fy
                a1 = a + 1 if a + 1 < fx else 0
                b1 = b + 1 if b + 1 < fy else 0
                d = dep[o]
                k00, k10, k01, k11 = d + b * fx + a, d + b * fx + a1, d + b1 * fx + a, d + b1 * fx + a1
                ux = tx * tx * tx * (tx * (tx * 6 - 15) + 10)
                uy = ty * ty * ty * (ty * (ty * 6 - 15) + 10)
                n00 = G[k00, 0] * tx + G[k00, 1] * ty
                n10 = G[k10, 0] * (tx - 1) + G[k10, 1] * ty
                n01 = G[k01, 0] * tx + G[k01, 1] * (ty - 1)
                n11 = G[k11, 0] * (tx - 1) + G[k11, 1] * (ty - 1)
                p, q = n00 + ux * (n10 - n00), n01 + ux * (n11 - n01)
                v = p + uy * (q - p)
                if mode == 1:
                    v = abs(v)
                elif mode == 2:
                    v = 1 - 2 * abs(v)
                    v = v * v
                s += amp[o] * v
            out[j, i] = s


@njit(parallel=True, fastmath=True, cache=True)
def _worley(X, Y, PX, PY, ex, ey, k, porte, f1, f2, bord, ident, DX, DY):
    """Sites PX, PY en unités de case, un par case. ex, ey : taille d'une case. k : rondeur des coins (1/longueur), 0 = vifs."""
    fy, fx = PX.shape
    H, W = f1.shape
    for j in prange(H):
        for i in range(W):
            x, y = X[j, i] * fx, Y[j, i] * fy
            cx, cy = int(math.floor(x)), int(math.floor(y))
            d1, d2, bx, by, vx, vy = 1e9, 1e9, 0, 0, 0.0, 0.0
            for q in range(-porte, porte + 1):
                for p in range(-porte, porte + 1):
                    a, b = (cx + p) % fx, (cy + q) % fy
                    dx, dy = (cx + p + PX[b, a] - x) * ex, (cy + q + PY[b, a] - y) * ey
                    d = dx * dx + dy * dy
                    if d < d1:
                        d2 = d1
                        d1, bx, by, vx, vy = d, cx + p, cy + q, dx, dy
                    elif d < d2:
                        d2 = d
            mini, som = 1e9, 0.0
            for q in range(-porte, porte + 1):
                for p in range(-porte, porte + 1):
                    if p == 0 and q == 0:
                        continue
                    a, b = (bx + p) % fx, (by + q) % fy
                    dx, dy = (bx + p + PX[b, a] - x) * ex, (by + q + PY[b, a] - y) * ey
                    nx, ny = dx - vx, dy - vy
                    l = math.sqrt(nx * nx + ny * ny)
                    if l < 1e-9:
                        continue
                    e = ((dx + vx) * nx + (dy + vy) * ny) / (2 * l)
                    if e < mini:
                        mini = e
                    if k > 0:
                        som += math.exp(-k * e)
            f1[j, i], f2[j, i] = math.sqrt(d1), math.sqrt(d2)
            bord[j, i] = mini if k <= 0 else -math.log(som + 1e-30) / k
            ident[j, i] = (by % fy) * fx + bx % fx
            DX[j, i], DY[j, i] = -vx, -vy


@njit(fastmath=True, cache=True)
def _semis(n, cx, cy, ax, ay, ca, sa, rect, z, hz, idx, A, B, D, sommet):
    """Pose des pièces. rect : rectangle ou ellipse. sommet : la plus haute gagne (dômes), sinon la dernière posée."""
    for k in range(len(cx)):
        ex, ey = abs(ax[k] * ca[k]) + abs(ay[k] * sa[k]), abs(ax[k] * sa[k]) + abs(ay[k] * ca[k])
        for j in range(int(math.floor(cy[k] - ey)), int(math.ceil(cy[k] + ey)) + 1):
            for i in range(int(math.floor(cx[k] - ex)), int(math.ceil(cx[k] + ex)) + 1):
                dx, dy = i + 0.5 - cx[k], j + 0.5 - cy[k]
                a, b = (dx * ca[k] + dy * sa[k]) / ax[k], (-dx * sa[k] + dy * ca[k]) / ay[k]
                q = max(abs(a), abs(b)) if rect else a * a + b * b
                if q >= 1:
                    continue
                jj, ii = j % n, i % n
                if sommet:
                    v = z[k] + hz[k] * math.sqrt(1 - q)
                    if idx[jj, ii] >= 0 and v <= D[jj, ii]:
                        continue
                    D[jj, ii] = v
                idx[jj, ii], A[jj, ii], B[jj, ii] = k, a, b


@njit(fastmath=True, cache=True)
def _traits(n, P, R, S, K, portee, D, T, idx, C):
    """Segments (x0, y0, x1, y1) en pixels, rayons (r0, r1), abscisses (s0, s1). D : distance / rayon, la plus petite gagne."""
    for k in range(len(P)):
        x0, y0, x1, y1 = P[k]
        r = max(R[k, 0], R[k, 1]) * portee + 1
        dx, dy = x1 - x0, y1 - y0
        l2 = dx * dx + dy * dy + 1e-12
        l = math.sqrt(l2)
        for j in range(int(math.floor(min(y0, y1) - r)), int(math.ceil(max(y0, y1) + r)) + 1):
            for i in range(int(math.floor(min(x0, x1) - r)), int(math.ceil(max(x0, x1) + r)) + 1):
                px, py = i + 0.5 - x0, j + 0.5 - y0
                t = min(1.0, max(0.0, (px * dx + py * dy) / l2))
                qx, qy = px - t * dx, py - t * dy
                ray = R[k, 0] + (R[k, 1] - R[k, 0]) * t
                d = math.sqrt(qx * qx + qy * qy) / max(ray, 1e-6)
                jj, ii = j % n, i % n
                if d < portee and d < D[jj, ii]:
                    D[jj, ii] = d
                    T[jj, ii] = S[k, 0] + (S[k, 1] - S[k, 0]) * t
                    idx[jj, ii] = K[k]
                    C[jj, ii] = (px * dy - py * dx) / (l * max(ray, 1e-6))


@njit(parallel=True, fastmath=True, cache=True)
def _prendre(a, X, Y, out):
    """Lecture bilinéaire en pixels, avec retour par le bord opposé."""
    n, m = a.shape
    H, W = out.shape
    for j in prange(H):
        for i in range(W):
            x, y = X[j, i], Y[j, i]
            ix, iy = int(math.floor(x)), int(math.floor(y))
            tx, ty = np.float32(x - ix), np.float32(y - iy)
            i0, j0 = ix % m, iy % n
            i1 = i0 + 1 if i0 + 1 < m else 0
            j1 = j0 + 1 if j0 + 1 < n else 0
            p = a[j0, i0] + tx * (a[j0, i1] - a[j0, i0])
            q = a[j1, i0] + tx * (a[j1, i1] - a[j1, i0])
            out[j, i] = p + ty * (q - p)


@njit(parallel=True, fastmath=True, cache=True)
def _couler(a, VX, VY, pas, out):
    """Étire une image le long d'un champ de directions : fils, fibres, coups de pinceau."""
    n, m = a.shape
    for j in prange(n):
        for i in range(m):
            s, w = a[j, i], np.float32(1.0)
            for sens in (-1.0, 1.0):
                x, y = i + 0.5, j + 0.5
                for k in range(pas):
                    ii, jj = int(x) % m, int(y) % n
                    x += sens * VX[jj, ii]
                    y += sens * VY[jj, ii]
                    if x < 0:
                        x += m
                    if y < 0:
                        y += n
                    if x >= m:
                        x -= m
                    if y >= n:
                        y -= n
                    p = np.float32(1.0 - (k + 1.0) / (pas + 1.0))
                    s += p * a[int(y) % n, int(x) % m]
                    w += p
            out[j, i] = s / w


# ------------------------------------------------------------------------------------------------ petits outils
def lisse(a, b, x):
    """Passage doux de 0 à 1 quand x va de a à b (a > b renverse)."""
    t = np.clip((np.asarray(x, F) - F(a)) / F(b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rampant(a, b, x):
    """Passage linéaire de 0 à 1 quand x va de a à b."""
    return np.clip((np.asarray(x, F) - F(a)) / F(b - a), 0, 1)


def pos(x):
    return np.maximum(x, F(0))


def norme(a):
    a = a - a.mean(dtype=np.float64)
    return (a / max(1e-12, float(a.std(dtype=np.float64)))).astype(F)


def alea(*graine) -> np.random.Generator:
    return np.random.default_rng([abs(int(g)) for g in graine])


def flou(a, s):
    """Flou gaussien raccordé, s en pixels."""
    return Flou(a)(s)


class Flou:
    """Plusieurs flous d'une même image : une seule transformée aller."""

    def __init__(self, a):
        self.n = a.shape
        self.f = _fft.rfft2(np.asarray(a, F), workers=FILS)
        self.fy = _fft.fftfreq(self.n[0]).astype(F)[:, None]
        self.fx = _fft.rfftfreq(self.n[1]).astype(F)[None]

    def __call__(self, s, sy=None):
        """s : écart type en pixels selon x ; sy selon y, le même par défaut."""
        sy = s if sy is None else sy
        c = -2 * math.pi ** 2
        k = np.exp(c * sy * sy * self.fy ** 2) * np.exp(c * s * s * self.fx ** 2)
        return _fft.irfft2(self.f * k, s=self.n, workers=FILS).astype(F)


# ------------------------------------------------------------------------------------------------ toile
class Pavage:
    """Résultat d'un Worley, en mètres : f1, f2, bord (distance à la frontière), id, dx, dy (depuis le germe)."""

    def __init__(self, nombre, **champs):
        self.nombre = nombre
        self.__dict__.update(champs)

    def tirage(self, graine, a=0.0, b=1.0):
        """Une valeur au hasard par case, étalée sur la case."""
        return alea(graine, 77).uniform(a, b, self.nombre).astype(F)[self.id]


class Toile:
    def __init__(self, nom: str, n: int | None = None):
        self.nom, self.fiche = nom, MATIERES[nom]
        self.m = float(self.fiche["taille_m"])
        self.n = n or cote(nom)
        self.px = self.m / self.n                          # mètres par pixel
        t = (np.arange(self.n, dtype=F) + F(0.5)) / F(self.n)
        self.x, self.y = (np.ascontiguousarray(a) for a in np.meshgrid(t, t))   # 0 à 1
        self.debut = time.time()

    def vide(self, v=0.0, genre=F):
        return np.full((self.n, self.n), v, genre)

    def _mailles(self, maille):
        mx, my = maille if isinstance(maille, (tuple, list)) else (maille, maille)
        return max(1, round(self.m / mx)), max(1, round(self.m / my))

    def bruit(self, maille, octaves=5, gain=0.5, graine=0, mode="", x=None, y=None, brut=False):
        """Bruit de Perlin raccordé, centré, d'écart type 1. `maille` : taille des plus grosses taches, en mètres, ou (selon x, selon y).
        mode : "" ordinaire, "plis" (creux fins), "cretes" (arêtes fines). x, y : coordonnées déformées, de 0 à 1."""
        fx, fy = self._mailles(maille)
        FX, FY, amp = [], [], []
        for o in range(octaves):
            if o and (max(fx, fy) << o) > self.n / 2.2:
                break
            FX.append(fx << o), FY.append(fy << o), amp.append(gain ** o)
        g, dep, tot = [], [], 0
        for o, (a, b) in enumerate(zip(FX, FY)):
            t = alea(graine, o, 5).random(a * b, dtype=F) * F(2 * math.pi)
            g.append(np.stack([np.cos(t), np.sin(t)], 1)), dep.append(tot)
            tot += a * b
        out = np.empty((self.n, self.n), F)
        _fbm(self.x if x is None else x.astype(F), self.y if y is None else y.astype(F), np.concatenate(g).astype(F), np.array(dep), np.array(FX), np.array(FY),
             np.array(amp, F), {"": 0, "plis": 1, "cretes": 2}[mode], out)
        return out if brut else norme(out)

    def grain(self, graine=0, bas=2.0, haut=1e9, pente=0.0, etire=(1.0, 1.0)):
        """Grain gaussien d'écart type 1, entre les longueurs d'onde `bas` et `haut` (pixels). pente : 0 blanc, 1 rose, 2 brun."""
        b = alea(graine, 9).standard_normal((self.n, self.n), dtype=F)
        f = _fft.rfft2(b, workers=FILS)
        fy, fx = _fft.fftfreq(self.n).astype(F)[:, None] * F(etire[1]), _fft.rfftfreq(self.n).astype(F)[None] * F(etire[0])
        r = np.sqrt(fx * fx + fy * fy)
        r[0, 0] = 1
        k = np.exp(-(r * bas / 2) ** 4) * (1 - np.exp(-(r * haut) ** 4)) * r ** -pente
        k[0, 0] = 0
        return norme(_fft.irfft2(f * k.astype(F), s=(self.n, self.n), workers=FILS))

    def deforme(self, maille, ampleur, graine=0, octaves=3, gain=0.5):
        """Coordonnées ondulées de `ampleur` mètres (écart type)."""
        a = F(ampleur / self.m)
        return self.x + a * self.bruit(maille, octaves, gain, graine), self.y + a * self.bruit(maille, octaves, gain, graine + 1000)

    def worley(self, maille, graine=0, gigue=0.85, decale=0.0, detendre=0, rondeur=0.0, x=None, y=None, porte=2, etire=1.0):
        """Pavage de Voronoï raccordé. `maille` : taille d'une case en mètres, ou (x, y). `decale` : un rang sur deux glisse d'autant.
        `detendre` : tours de relâchement, pour des cases plus régulières. `rondeur` : rayon des coins, en mètres.
        `etire` : allonge les cases selon x ; la distance au bord reste en mètres vrais."""
        fx, fy = self._mailles(maille)
        if decale:
            fy += fy & 1
        ex, ey = self.m / fx / etire, self.m / fy
        r = alea(graine, 3)
        jx, jy = np.meshgrid(np.arange(fx), np.arange(fy))
        PX = (0.5 + gigue * (r.random((fy, fx)) - 0.5) + decale * ((jy & 1) - 0.5)).astype(np.float64)
        PY = (0.5 + gigue * (r.random((fy, fx)) - 0.5)).astype(np.float64)
        for _ in range(detendre):
            m = min(512, self.n)
            t = (np.arange(m, dtype=F) + F(0.5)) / m
            gx, gy = np.meshgrid(t, t)
            o = [np.empty((m, m), F) for _ in range(3)] + [np.empty((m, m), np.int64)] + [np.empty((m, m), F) for _ in range(2)]
            _worley(gx, gy, PX, PY, ex, ey, 0.0, porte, o[0], o[1], o[2], o[3], o[4], o[5])
            c = np.maximum(1, np.bincount(o[3].ravel(), minlength=fx * fy))
            PX += (np.bincount(o[3].ravel(), o[4].ravel(), fx * fy) / c / ex).reshape(fy, fx)
            PY += (np.bincount(o[3].ravel(), o[5].ravel(), fx * fy) / c / ey).reshape(fy, fx)
        c = [self.vide() for _ in range(5)]
        i = np.empty((self.n, self.n), np.int64)
        _worley(self.x if x is None else x.astype(F), self.y if y is None else y.astype(F), PX, PY, ex, ey, 2.2 / rondeur if rondeur else 0.0, porte, c[0], c[1], c[2], i, c[3], c[4])
        if etire != 1:                             # la métrique était comprimée selon x : on divise par la pente du champ
            pente = lambda a: np.maximum(np.abs(np.roll(c[2], -1, a) - c[2]), np.abs(np.roll(c[2], 1, a) - c[2])) / F(self.px)
            c[2] = c[2] / np.clip(np.hypot(pente(0), pente(1)), 1 / etire, 1)
            c[3] = c[3] * F(etire)
        return Pavage(fx * fy, f1=c[0], f2=c[1], bord=c[2], id=i, dx=c[3], dy=c[4], cx=((jx + PX) * ex * etire).ravel(), cy=((jy + PY) * ey).ravel())

    def semis(self, x, y, ax, ay=None, angle=0.0, rect=False, z=None, h=None):
        """Pose des pièces en (x, y) mètres, demi-axes ax, ay, angle en radians. Rend (id ou -1, a, b, hauteur), a et b de -1 à 1.
        Avec `z` et `h` (base et bombé), la pièce la plus haute gagne ; sinon la dernière posée."""
        x = np.atleast_1d(np.asarray(x, float))
        g = lambda v: np.broadcast_to(np.asarray(v, float), x.shape).astype(np.float64)
        ay = ax if ay is None else ay
        a = g(angle)
        idx, A, B, D = self.vide(-1, np.int32), self.vide(), self.vide(), self.vide()
        _semis(self.n, x / self.px, g(y) / self.px, g(ax) / self.px, g(ay) / self.px, np.cos(a), np.sin(a), rect, g(0 if z is None else z), g(0 if h is None else h), idx, A, B, D, z is not None)
        return idx, A, B, D

    def traits(self, lignes, rayons, portee=1.0):
        """Lignes brisées en mètres : liste de (k, 2). `rayons` : liste de nombres ou de tableaux (k,). Rend (d, s, id, cote) :
        d = distance / rayon (99 dehors), s = abscisse en mètres, cote = distance signée / rayon."""
        P, R, S, K = [], [], [], []
        for k, (l, r) in enumerate(zip(lignes, rayons)):
            l = np.asarray(l, float)
            r = np.broadcast_to(np.asarray(r, float), (len(l),))
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(l, axis=0).T))])
            P.append(np.hstack([l[:-1], l[1:]])), R.append(np.stack([r[:-1], r[1:]], 1)), S.append(np.stack([s[:-1], s[1:]], 1)), K.append(np.full(len(l) - 1, k))
        D, T, C, idx = self.vide(99.0), self.vide(), self.vide(), self.vide(-1, np.int32)
        if P:
            _traits(self.n, np.vstack(P) / self.px, np.vstack(R) / self.px, np.vstack(S), np.concatenate(K), float(portee), D, T, idx, C)
        return D, T, idx, C

    def deplacer(self, a, dx, dy):
        """Relit l'image à (x + dx, y + dy), en mètres."""
        out = np.empty_like(a, F)
        _prendre(np.asarray(a, F), self.x * self.n - F(0.5) + (np.asarray(dx, F) / F(self.px)), self.y * self.n - F(0.5) + (np.asarray(dy, F) / F(self.px)), out)
        return out

    def couler(self, a, vx, vy, longueur):
        """Étire l'image sur `longueur` mètres le long du champ (vx, vy)."""
        l = np.sqrt(vx * vx + vy * vy) + F(1e-9)
        out = np.empty_like(a, F)
        _couler(np.asarray(a, F), (vx / l).astype(F), (vy / l).astype(F), max(1, int(longueur / self.px / 2)), out)
        return out

    def tourner(self, a, b, x=None, y=None):
        """Coordonnées tournées d'un angle de pente b/a, a et b entiers : la seule façon de tourner sans rompre le raccord.
        Les mailles se comptent alors sur un motif réduit de sqrt(a² + b²)."""
        x, y = self.x if x is None else x, self.y if y is None else y
        return a * x + b * y, a * y - b * x

    def flou(self, a, metres):
        return flou(a, metres / self.px)

    def creux(self, h, rayons, force=1.0):
        """Occlusion ouverte (1) à fermée (0) : somme des creux à plusieurs échelles, rayons en mètres."""
        f, s = Flou(h), 0.0
        for r in rayons:
            s = s + pos(f(r / self.px) - h) / F(r)
        return np.exp(-F(force) * s).astype(F)

    def bosse(self, h, rayon):
        """Convexité locale sans unité : positive sur les arêtes, négative dans les creux."""
        return ((h - self.flou(h, rayon)) / F(rayon)).astype(F)


# ------------------------------------------------------------------------------------------------ couleur
def lin(c) -> np.ndarray:
    """'#RRVVBB' ou sRVB de 0 à 1 vers linéaire."""
    if isinstance(c, str):
        h = c.lstrip("#")
        h = "".join(2 * q for q in h) if len(h) == 3 else h
        c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    c = np.asarray(c, F)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def srvb(c) -> np.ndarray:
    c = np.clip(np.asarray(c, F), 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, F(1 / 2.4)) - 0.055).astype(F)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])


def oklab(c):
    return np.cbrt(np.asarray(c, np.float64) @ _M1.T) @ _M2.T


def de_oklab(l):
    return np.clip((np.asarray(l, np.float64) @ np.linalg.inv(_M2).T) ** 3 @ np.linalg.inv(_M1).T, 0, None).astype(F)


def rampe(t, *arrets):
    """Dégradé : (valeur, '#couleur')... croissants, mêlés dans un espace perceptif. Rend du linéaire."""
    p = np.array([a[0] for a in arrets], float)
    c = np.array([oklab(lin(a[1])) for a in arrets])
    x = np.linspace(p[0], p[-1], 1024)
    table = de_oklab(np.stack([np.interp(x, p, c[:, k]) for k in range(3)], 1))
    i = np.clip((np.asarray(t, F) - F(p[0])) * F(1023 / (p[-1] - p[0])), 0, 1023).astype(np.int32)
    return table[i]


def mele(a, b, m):
    """a vers b selon le masque m. a et b : images linéaires ou '#couleur'."""
    a, b = (lin(c) if isinstance(c, str) else c for c in (a, b))
    m = np.asarray(m, F)
    m = m[..., None] if m.ndim == 2 else m
    return (a + (b - a) * m).astype(F)


def fois(c, k):
    """Éclaircit ou assombrit : k en 2D."""
    return (c * np.asarray(k, F)[..., None]).astype(F)


def nuancer(c, teinte, m):
    """Tire la couleur vers une teinte sans toucher à la clarté. La teinte est d'abord à demi désaturée : à la répétition,
    l'oeil voit une tache de couleur bien avant une tache de lumière."""
    t = lin(teinte)
    t = (t / (t @ np.array([0.2126, 0.7152, 0.0722], F))) ** F(0.55)
    m = np.asarray(m, F)[..., None]
    return (c * (1 + (t - 1) * m)).astype(F)


def calmer(c, t, force, rayon):
    """Retire une part des très grandes taches (plus larges que `rayon` mètres) : de loin, la répétition ne saute plus aux yeux."""
    out = np.empty_like(c)
    for k in range(3):
        f = flou(c[..., k], rayon / t.px)
        out[..., k] = c[..., k] * (F(f.mean()) / np.maximum(f, F(1e-4))) ** F(force)
    return out


def borner(s):
    """Écrase doucement les extrêmes : rien sous 25, rien au-dessus de 245 (valeurs de 0 à 255)."""
    g = 12.0
    a, b = BAS + 0.6 + g, HAUT - 0.6 - g
    s = np.where(s > b, b + g * (1 - np.exp(-(np.minimum(s, 900) - b) / g)), s)
    return np.where(s < a, a - g * (1 - np.exp((s - a) / g)), s).astype(F)


def accorder(c, cible):
    """Gain par canal pour que la moyenne sRVB tombe sur la cible. Rend l'image en 0 à 255 et les gains."""
    vise = np.array([int(cible.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
    vise = np.clip(vise, BAS + 2.5, HAUT - 1.6)
    out, gains = np.empty(c.shape, F), []
    for k in range(3):
        a = c[..., k]
        e = a[::3, ::3]
        lo, hi = -3.0, 3.0
        for _ in range(18):
            g = (lo + hi) / 2
            if float(borner(srvb(e * F(2 ** g)) * 255).mean()) < vise[k]:
                lo = g
            else:
                hi = g
        gains.append(2 ** g)
        out[..., k] = borner(srvb(a * F(2 ** g)) * 255)
    return out, gains


# ------------------------------------------------------------------------------------------------ relief et livraison
def normales(h, px, force=1.0):
    """Hauteur en mètres vers relief tangent, convention DirectX : le vert monte quand la surface regarde le bas de l'image."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * F(force / (2 * px))
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * F(force / (2 * px))
    k = 1 / np.sqrt(1 + dx * dx + dy * dy)
    return np.stack([-dx * k, -dy * k, k], -1).astype(F)


def _tramer(a):
    """Arrondit en huit bits avec une trame fine : pas de marches dans les dégradés."""
    n, m = a.shape[:2]
    j, i = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    b = np.modf(52.9829189 * np.modf(0.06711056 * i + 0.00583715 * j)[0])[0].astype(F)
    return np.clip(np.floor(a + (b[..., None] if a.ndim == 3 else b)), 0, 255).astype(np.uint8)


def ecarts(im, axe):
    """Écart moyen entre chaque ligne (axe 0) ou colonne (axe 1) et la précédente ; l'indice 0 est le raccord."""
    a = im.astype(np.int16)
    return np.abs(a - np.roll(a, 1, axe)).mean(axis=tuple(k for k in range(a.ndim) if k != axe))


def caler(images, axe, pas=None):
    """Le décalage qui pose le raccord là où l'image est la plus calme. `pas` : n'essayer que ses multiples ; 0 : ne rien bouger."""
    if pas == 0:
        return 0
    pire = np.max([ecarts(im, axe) / max(1e-9, ecarts(im, axe).mean()) for im in images], 0)
    k = np.arange(0, len(pire), pas or 1)
    return int(k[np.argmin(pire[k])])


def _ecrire(im, chemin):
    from PIL import Image
    tmp = chemin.with_name(f".{chemin.name}.{os.getpid()}.tmp")
    Image.fromarray(im).save(tmp, format="PNG", compress_level=4)
    tmp.replace(chemin)


def livrer(t: Toile, couleur, h, rugosite, metal=None, occ=None, relief=1.0, salir=0.30, pas=(None, None), normale=None, brut=False, calme=0.45):
    """Accorde, cale, contrôle et écrit les trois images. `salir` : part d'occlusion laissée dans la couleur.
    `pas` : contraintes de calage (colonnes, lignes), 0 pour ne pas bouger. `brut` : ne pas toucher à la couleur moyenne.
    `calme` : part des grandes taches retirée, pour que la répétition se voie moins."""
    d = t.fiche
    occ = t.creux(h, (t.px * 2, t.px * 6, t.px * 18)) if occ is None else occ
    c = fois(couleur, 1 - F(salir) * (1 - occ))
    if calme and not brut:
        c = calmer(c, t, calme, t.m / 9)
    if brut:
        bc, gains = borner(srvb(c) * 255), [1, 1, 1]
    else:
        bc, gains = accorder(c, d["secours"])
    r = np.asarray(rugosite, F)
    if not brut:
        for _ in range(3):
            r = np.clip(r + F(d["rugosite"] - r.mean()), 0.04, 1.0)
    if metal is None:
        metal = d.get("metal", 0.0)
    m = np.broadcast_to(np.asarray(metal, F), r.shape)
    n = normales(h, t.px, relief) if normale is None else normale
    bc = _tramer(bc)
    nn = _tramer(n * 127.5 + 127.5)
    orm = _tramer(np.stack([np.clip(occ, 0, 1), r, np.clip(m, 0, 1)], -1) * 255.0)
    dx, dy = caler((bc, nn, orm), 1, pas[0]), caler((bc, nn, orm), 0, pas[1])
    images = [np.roll(a, (-dy, -dx), (0, 1)) for a in (bc, nn, orm)]
    TEXTURES.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(FILS) as ex:
        list(ex.map(_ecrire, images, [fichier(t.nom, i) for i in IMAGES]))
    joint = max(float(ecarts(a, x)[0] / max(1e-9, ecarts(a, x).mean())) for a in images for x in (0, 1))
    moy = images[0].reshape(-1, 3).mean(0)
    print(f"{t.nom:16s} {t.n}  {time.time() - t.debut:5.1f} s  moyenne {moy.round(1)}  gains {np.round(gains, 2)}  sRVB {images[0].min()}-{images[0].max()}  "
          f"rugosité {r.mean():.2f} ±{r.std():.2f}  relief {h.max() - h.min():.4f} m  pente {np.degrees(np.arccos(np.clip(n[..., 2], 0, 1))).mean():.1f}°  occ {occ.mean():.2f}  raccord {joint:.2f}", flush=True)
    return images
