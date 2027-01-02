"""Filme une bête en mouvement, sur processeur : matières cuites, ombres douces, reflets dans l'eau, flou de bouger.

Même calcul que la matière du jeu, triangle par triangle comme sur une carte graphique, dans un décor relevé par
`decor.py`. Une minute de film demande une dizaine de minutes de calcul. Ce sont des images de l'atelier, pas des captures
du jeu.
"""
from __future__ import annotations

import math
import multiprocessing as mp
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from numba import njit

ECART = (-12.0, 6.0)                                     # bornes de la table des couleurs, comme dans decor.py
RUGOSITES = np.array([0.08, 0.18, 0.32, 0.5, 0.72, 1.0])  # niveaux de la sonde floutée
LUEUR = 5.0


# ---- triangles -> pixels ---------------------------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _pixels(xy, q, t, larg, haut, envers, pres, qui, bar):
    """Pour chaque pixel, le triangle le plus proche et ses poids. `q` grandit quand on s'approche de la caméra."""
    for k in range(t.shape[0]):
        a, b, c = t[k, 0], t[k, 1], t[k, 2]
        if q[a] <= 0 or q[b] <= 0 or q[c] <= 0:
            continue
        xa, ya, xb, yb, xc, yc = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        aire = (xb - xa) * (yc - ya) - (xc - xa) * (yb - ya)
        if aire * envers >= 0:                           # vu de dos : le jeu ne le dessine pas non plus
            continue
        x0, x1 = max(0, int(math.ceil(min(xa, xb, xc) - 0.5))), min(larg - 1, int(math.floor(max(xa, xb, xc) - 0.5)))
        y0, y1 = max(0, int(math.ceil(min(ya, yb, yc) - 0.5))), min(haut - 1, int(math.floor(max(ya, yb, yc) - 0.5)))
        inv = 1.0 / aire
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                wa = ((xb - px) * (yc - py) - (xc - px) * (yb - py)) * inv
                wb = ((xc - px) * (ya - py) - (xa - px) * (yc - py)) * inv
                wc = 1.0 - wa - wb
                if wa < 0 or wb < 0 or wc < 0:
                    continue
                d = wa * q[a] + wb * q[b] + wc * q[c]
                if d > pres[y, x]:
                    pres[y, x] = d
                    qui[y, x] = k
                    bar[y, x, 0], bar[y, x, 1] = wa * q[a] / d, wb * q[b] / d


@njit(cache=True, fastmath=True)
def _ombre(xy, q, t, m, carte):
    """Carte d'ombre : ce qui est le plus près de la lampe, des deux côtés de la peau."""
    for k in range(t.shape[0]):
        a, b, c = t[k, 0], t[k, 1], t[k, 2]
        xa, ya, xb, yb, xc, yc = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        aire = (xb - xa) * (yc - ya) - (xc - xa) * (yb - ya)
        if aire == 0.0:
            continue
        x0, x1 = max(0, int(math.ceil(min(xa, xb, xc) - 0.5))), min(m - 1, int(math.floor(max(xa, xb, xc) - 0.5)))
        y0, y1 = max(0, int(math.ceil(min(ya, yb, yc) - 0.5))), min(m - 1, int(math.floor(max(ya, yb, yc) - 0.5)))
        inv = 1.0 / aire
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                wa = ((xb - px) * (yc - py) - (xc - px) * (yb - py)) * inv
                wb = ((xc - px) * (ya - py) - (xa - px) * (yc - py)) * inv
                wc = 1.0 - wa - wb
                if wa < 0 or wb < 0 or wc < 0:
                    continue
                d = wa * q[a] + wb * q[b] + wc * q[c]
                if d > carte[y, x]:
                    carte[y, x] = d


# ---- lumière ---------------------------------------------------------------------------------------------------------
@njit(cache=True, fastmath=True, inline="always")
def _visible(p0, p1, p2, l, lb, lo, lk, lg, cartes, saut):
    """Part de la lampe `l` qui arrive en ce point, de 0 à 1."""
    m = cartes.shape[1]
    x, y, z = p0 - lo[l, 0], p1 - lo[l, 1], p2 - lo[l, 2]
    u = x * lb[l, 0, 0] + y * lb[l, 0, 1] + z * lb[l, 0, 2]
    v = x * lb[l, 1, 0] + y * lb[l, 1, 1] + z * lb[l, 1, 2]
    d = x * lb[l, 2, 0] + y * lb[l, 2, 1] + z * lb[l, 2, 2]
    if lg[l] == 0:
        q, k, marge = 1e5 - d, lk[l], 0.7
    else:
        if d <= 1:
            return 1.0
        q, k = 1.0 / d, lk[l] / d
        marge = 0.9 * q * q
    px, py = m * 0.5 + u * k, m * 0.5 - v * k
    if px < 2 or py < 2 or px > m - 3 or py > m - 3:
        return 1.0
    s = 0.0
    c, e = math.cos(saut * 6.2831853), math.sin(saut * 6.2831853)
    for i in range(4):
        a, b = (1.1, 0.3) if i == 0 else (-0.3, 1.1) if i == 1 else (-1.1, -0.3) if i == 2 else (0.3, -1.1)
        if cartes[l, int(py + a * e + b * c), int(px + a * c - b * e)] <= q + marge:
            s += 0.25
    return s


@njit(cache=True, fastmath=True, inline="always")
def _sonde(d0, d1, d2, rug, sonde, sortie):
    """Lumière du décor dans une direction, plus ou moins floue. Carte en latitude et longitude, par niveaux de rugosité."""
    n, h, l = sonde.shape[0], sonde.shape[1], sonde.shape[2]
    if rug <= RUGOSITES[0]:
        i, f = 0, 0.0
    else:
        i = 0
        while i < n - 2 and rug > RUGOSITES[i + 1]:
            i += 1
        f = min(1.0, (rug - RUGOSITES[i]) / (RUGOSITES[i + 1] - RUGOSITES[i]))
    x = (math.atan2(d1, d0) / 6.2831853 + 0.5) * l - 0.5
    y = math.acos(max(-1.0, min(1.0, d2))) / 3.14159265 * h - 0.5
    y = max(0.0, min(h - 1.001, y))
    x0, y0 = int(math.floor(x)), int(y)
    fx, fy = x - x0, y - y0
    xa, xb = x0 % l, (x0 + 1) % l
    for k in range(3):
        a = (sonde[i, y0, xa, k] * (1 - fx) + sonde[i, y0, xb, k] * fx) * (1 - fy) + (sonde[i, y0 + 1, xa, k] * (1 - fx) + sonde[i, y0 + 1, xb, k] * fx) * fy
        b = (sonde[i + 1, y0, xa, k] * (1 - fx) + sonde[i + 1, y0, xb, k] * fx) * (1 - fy) + (sonde[i + 1, y0 + 1, xa, k] * (1 - fx) + sonde[i + 1, y0 + 1, xb, k] * fx) * fy
        sortie[k] = a * (1 - f) + b * f


@njit(cache=True, fastmath=True)
def _texels(pyr, debut, cote, jeu, uv0, uv1, niveau, brut):
    """Lit la texture en ce point : quatre voisins, au niveau de détail voulu. Couleur en lumière, le reste entre 0 et 1."""
    n = int(max(0.0, min(debut.shape[1] - 1.0, niveau + 0.5)))
    c = cote[jeu, n]
    x, y = (uv0 - math.floor(uv0)) * c - 0.5, (1.0 - (uv1 - math.floor(uv1))) * c - 0.5
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - x0, y - y0
    xa, xb, ya, yb = x0 % c, (x0 + 1) % c, y0 % c, (y0 + 1) % c
    o = debut[jeu, n]
    p, q, r, s = o + ya * c + xa, o + ya * c + xb, o + yb * c + xa, o + yb * c + xb
    w0, w1, w2, w3 = (1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy
    for k in range(10):
        brut[k] = pyr[p, k] * w0 + pyr[q, k] * w1 + pyr[r, k] * w2 + pyr[s, k] * w3


@njit(cache=True, fastmath=True)
def _peint(qui, bar, v, n, uv, t, jeu, tan, niveaux, pyr, debut, cote, lueurs, oeil, lb, lo, lk, lg, lsens, lecl, llarge, cartes,
           sonde, diffus, graine, masque, sortie, couvre):
    """Lumière de chaque pixel de la bête : lampes, ombres, reflets du décor et lueur propre."""
    haut, larg = qui.shape
    brut, env = np.empty(10, np.float32), np.empty(3, np.float32)
    for y in range(haut):
        for x in range(larg):
            k = qui[y, x]
            if k < 0 or masque[y, x] <= 0:
                continue
            a, b, c = t[k, 0], t[k, 1], t[k, 2]
            wa, wb = bar[y, x, 0], bar[y, x, 1]
            wc = 1.0 - wa - wb
            p0 = v[a, 0] * wa + v[b, 0] * wb + v[c, 0] * wc
            p1 = v[a, 1] * wa + v[b, 1] * wb + v[c, 1] * wc
            p2 = v[a, 2] * wa + v[b, 2] * wb + v[c, 2] * wc
            n0 = n[a, 0] * wa + n[b, 0] * wb + n[c, 0] * wc
            n1 = n[a, 1] * wa + n[b, 1] * wb + n[c, 1] * wc
            n2 = n[a, 2] * wa + n[b, 2] * wb + n[c, 2] * wc
            i_ = 1.0 / math.sqrt(n0 * n0 + n1 * n1 + n2 * n2 + 1e-12)
            n0, n1, n2 = n0 * i_, n1 * i_, n2 * i_
            _texels(pyr, debut, cote, jeu[k], uv[a, 0] * wa + uv[b, 0] * wb + uv[c, 0] * wc, uv[a, 1] * wa + uv[b, 1] * wb + uv[c, 1] * wc,
                    niveaux[k], brut)
            # repère de la texture, redressé sur la normale lisse
            h = tan[k, 0] * n0 + tan[k, 1] * n1 + tan[k, 2] * n2
            t0, t1, t2 = tan[k, 0] - h * n0, tan[k, 1] - h * n1, tan[k, 2] - h * n2
            i_ = 1.0 / math.sqrt(t0 * t0 + t1 * t1 + t2 * t2 + 1e-12)
            t0, t1, t2 = t0 * i_, t1 * i_, t2 * i_
            b0, b1, b2 = (n1 * t2 - n2 * t1) * tan[k, 3], (n2 * t0 - n0 * t2) * tan[k, 3], (n0 * t1 - n1 * t0) * tan[k, 3]
            m0, m1, m2 = brut[4] * 2 - 1, 1 - brut[5] * 2, brut[6] * 2 - 1           # normale DirectX : vert vers le bas
            long = math.sqrt(m0 * m0 + m1 * m1 + m2 * m2 + 1e-9)
            n0, n1, n2 = t0 * m0 + b0 * m1 + n0 * m2, t1 * m0 + b1 * m1 + n1 * m2, t2 * m0 + b2 * m1 + n2 * m2
            i_ = 1.0 / math.sqrt(n0 * n0 + n1 * n1 + n2 * n2 + 1e-12)
            n0, n1, n2 = n0 * i_, n1 * i_, n2 * i_
            ao, rug, met = brut[7], brut[8], brut[9]
            # une normale moyenne raccourcit là où le relief est plus fin que le pixel : la matière y paraît plus mate
            rug = min(1.0, math.sqrt(max(rug * rug, 0.0045) + min(0.25, 0.5 * max(0.0, 1.0 / min(long, 1.0) - 1.0))))
            e0, e1, e2 = oeil[0] - p0, oeil[1] - p1, oeil[2] - p2
            i_ = 1.0 / math.sqrt(e0 * e0 + e1 * e1 + e2 * e2)
            e0, e1, e2 = e0 * i_, e1 * i_, e2 * i_
            nv = max(n0 * e0 + n1 * e1 + n2 * e2, 0.04)
            occ = 0.65 + 0.35 * ao
            r0, r1, r2 = 0.0, 0.0, 0.0
            f0, f1, f2 = 0.04 * (1 - met) + brut[0] * occ * met, 0.04 * (1 - met) + brut[1] * occ * met, 0.04 * (1 - met) + brut[2] * occ * met
            d0, d1, d2 = brut[0] * occ * (1 - met), brut[1] * occ * (1 - met), brut[2] * occ * (1 - met)
            saut = ((x * 0.754877666 + y * 0.569840296 + graine * 0.618033989) % 1.0)
            # part du reflet pour un miroir parfait de cette rugosité ; le reste rebondit entre les facettes et ressort teinté
            q0, q1 = 1.0 - rug, 0.0425 - 0.0275 * rug
            aa = min(q0 * q0, 2.0 ** (-9.28 * nv)) * q0 + q1
            x_, y_ = -1.04 * aa + 1.04 - 0.572 * rug, 1.04 * aa - 0.04 + 0.022 * rug
            rend = 1.0 / max(x_ + y_, 0.2) - 1.0
            c0, c1, c2 = 1.0 + f0 * rend, 1.0 + f1 * rend, 1.0 + f2 * rend
            for l in range(lg.shape[0]):
                if lg[l] == 0:
                    l0, l1, l2, force = -lsens[l, 0], -lsens[l, 1], -lsens[l, 2], 1.0
                    r_ = rug
                else:
                    l0, l1, l2 = lo[l, 0] - p0, lo[l, 1] - p1, lo[l, 2] - p2
                    dd = l0 * l0 + l1 * l1 + l2 * l2
                    i_ = 1.0 / math.sqrt(dd)
                    l0, l1, l2 = l0 * i_, l1 * i_, l2 * i_
                    force = max(0.0, -(l0 * lsens[l, 0] + l1 * lsens[l, 1] + l2 * lsens[l, 2])) / (dd + 0.25 * llarge[l] ** 2)
                    r_ = min(1.0, rug + 0.25 * llarge[l] * i_)
                nl = n0 * l0 + n1 * l1 + n2 * l2
                if nl <= 0 or force <= 0:
                    continue
                vu = _visible(p0 + n0 * 0.4, p1 + n1 * 0.4, p2 + n2 * 0.4, l, lb, lo, lk, lg, cartes, saut)
                if vu <= 0:
                    continue
                h0, h1, h2 = l0 + e0, l1 + e1, l2 + e2
                i_ = 1.0 / math.sqrt(h0 * h0 + h1 * h1 + h2 * h2 + 1e-9)
                nh, vh = max(0.0, (n0 * h0 + n1 * h1 + n2 * h2) * i_), max(0.0, (e0 * h0 + e1 * h1 + e2 * h2) * i_)
                a2 = r_ ** 4
                base = rug ** 4
                dn = nh * nh * (a2 - 1) + 1
                g = 0.5 / (nl * math.sqrt(nv * nv * (1 - a2) + a2) + nv * math.sqrt(nl * nl * (1 - a2) + a2) + 1e-6)
                sp = a2 / (3.14159265 * dn * dn) * g * min(1.0, math.sqrt(base / a2) + 0.15)
                fr = (1 - vh) ** 5
                e_ = nl * vu * force
                r0 += lecl[l, 0] * e_ * (d0 * 0.318309886 + sp * c0 * (f0 + (1 - f0) * fr))
                r1 += lecl[l, 1] * e_ * (d1 * 0.318309886 + sp * c1 * (f1 + (1 - f1) * fr))
                r2 += lecl[l, 2] * e_ * (d2 * 0.318309886 + sp * c2 * (f2 + (1 - f2) * fr))
            # le décor : lumière diffuse sur neuf harmoniques, reflet dans la sonde
            for i, dc in ((0, d0), (1, d1), (2, d2)):
                s = (diffus[0, i] + diffus[1, i] * n1 + diffus[2, i] * n2 + diffus[3, i] * n0 + diffus[4, i] * n0 * n1 + diffus[5, i] * n1 * n2
                     + diffus[6, i] * (3 * n2 * n2 - 1) + diffus[7, i] * n0 * n2 + diffus[8, i] * (n0 * n0 - n1 * n1))
                s = max(0.0, s) * ao * dc
                if i == 0: r0 += s
                elif i == 1: r1 += s
                else: r2 += s
            h = 2 * (n0 * e0 + n1 * e1 + n2 * e2)
            _sonde(h * n0 - e0, h * n1 - e1, h * n2 - e2, rug, sonde, env)
            so = min(1.0, max(0.0, (nv + ao) ** (2.0 ** (-16 * rug - 1)) - 1 + ao))
            lu = brut[3] * lueurs[jeu[k]]
            sortie[y, x, 0] = r0 + env[0] * (f0 * x_ + y_) * c0 * so + lu * brut[0]
            sortie[y, x, 1] = r1 + env[1] * (f1 * x_ + y_) * c1 * so + lu * brut[1]
            sortie[y, x, 2] = r2 + env[2] * (f2 * x_ + y_) * c2 * so + lu * brut[2]
            couvre[y, x] = 1.0


@njit(cache=True, fastmath=True)
def _fond(qui, plaques, sol, creux, bornes, oeil, base, foc, cx, cy, lb, lo, lk, lg, cartes, reflet, rcouvre, sonde, graine, sortie):
    """Le décor, moins la lumière que la bête lui prend, plus son reflet dans l'eau."""
    haut, larg = qui.shape
    env = np.empty(3, np.float32)
    nl = lg.shape[0]
    for y in range(haut):
        for x in range(larg):
            if qui[y, x] >= 0:
                continue
            for i in range(3):
                sortie[y, x, i] = plaques[0, y, x, i]
            present = sol[y, x, 1]
            if present <= 0.02:
                for l in range(nl):
                    for i in range(3):
                        sortie[y, x, i] += plaques[l + 1, y, x, i]
                continue
            u, w = (x + 0.5 - cx) / foc, (cy - y - 0.5) / foc
            d0 = base[0, 0] * u + base[1, 0] * w + base[2, 0]
            d1 = base[0, 1] * u + base[1, 1] * w + base[2, 1]
            d2 = base[0, 2] * u + base[1, 2] * w + base[2, 2]
            s = -oeil[2] / d2 if d2 < -1e-6 else 1e9
            p0, p1 = oeil[0] + d0 * s, oeil[1] + d1 * s
            # lumière du ciel cachée sous le ventre
            gx, gy = (p0 - bornes[0]) * bornes[2], (p1 - bornes[1]) * bornes[2]
            o = 1.0
            if 0 <= gx < creux.shape[1] - 1 and 0 <= gy < creux.shape[0] - 1:
                ix, iy = int(gx), int(gy)
                fx, fy = gx - ix, gy - iy
                o = (creux[iy, ix] * (1 - fx) + creux[iy, ix + 1] * fx) * (1 - fy) + (creux[iy + 1, ix] * (1 - fx) + creux[iy + 1, ix + 1] * fx) * fy
                o = 1 - present * (1 - o)
            for i in range(3):
                sortie[y, x, i] *= o
            saut = ((x * 0.754877666 + y * 0.569840296 + graine * 0.618033989) % 1.0)
            for l in range(nl):
                vu = 1 - present * (1 - _visible(p0, p1, 0.0, l, lb, lo, lk, lg, cartes, saut)) if s < 1e8 else 1.0
                for i in range(3):
                    sortie[y, x, i] += plaques[l + 1, y, x, i] * vu
            c = rcouvre[y, x] * present
            if c > 0:
                rug = sol[y, x, 0] / present
                i_ = 1.0 / math.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
                f = (0.03 + 0.97 * (1 + d2 * i_) ** 5) * max(0.0, 1.0 - rug * 2.2) ** 1.5
                _sonde(d0 * i_, d1 * i_, -d2 * i_, 0.1, sonde, env)
                for i in range(3):
                    sortie[y, x, i] = max(0.0, sortie[y, x, i] + f * (reflet[y, x, i] - c * env[i]))


@njit(cache=True, fastmath=True)
def _ecran(im, table):
    """Lumière -> couleurs d'écran, par la table relevée dans Blender."""
    n = table.shape[0]
    h, l = im.shape[:2]
    r = np.empty((h, l, 3), np.uint8)
    k = (n - 1) / (ECART[1] - ECART[0])
    for y in range(h):
        for x in range(l):
            f = min(n - 1.0001, max(0.0, (math.log2(max(im[y, x, 0], 1e-6)) - ECART[0]) * k))
            g = min(n - 1.0001, max(0.0, (math.log2(max(im[y, x, 1], 1e-6)) - ECART[0]) * k))
            e = min(n - 1.0001, max(0.0, (math.log2(max(im[y, x, 2], 1e-6)) - ECART[0]) * k))
            a, b, c = int(f), int(g), int(e)
            f, g, e = f - a, g - b, e - c
            for i in range(3):
                s = 0.0
                for u in (0, 1):
                    for v in (0, 1):
                        for w in (0, 1):
                            s += table[a + u, b + v, c + w, i] * (f if u else 1 - f) * (g if v else 1 - g) * (e if w else 1 - e)
                r[y, x, i] = int(min(255.0, max(0.0, s * 255 + 0.5)))
    return r


# ---- préparation -----------------------------------------------------------------------------------------------------
def _lineaire(u):
    x = np.asarray(u, np.float32) / 255
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def textures(dossier, jeux, prefixe="T_"):
    """Pyramide des textures de chaque jeu, moitié par moitié : couleur en lumière, lueur, normale, occlusion, rugosité, métal."""
    from PIL import Image
    tout, debut, cote, o = [], [], [], 0
    for j in jeux:
        lu = {k: np.asarray(Image.open(Path(dossier) / f"{prefixe}{j}_{k}.png")) for k in ("BC", "N", "ORM")}
        c = lu["BC"].shape[0]
        n = np.concatenate([_lineaire(lu["BC"][..., :3]),
                            (lu["BC"][..., 3:4] / 255 if lu["BC"].shape[2] == 4 else np.zeros((c, c, 1))).astype(np.float32)], 2)
        g = np.concatenate([n] + [np.asarray(lu[k][..., :3] / 255, np.float32) if lu[k].shape[0] == c else
                                  np.asarray(Image.fromarray(lu[k][..., :3]).resize((c, c), Image.BILINEAR), np.float32) / 255 for k in ("N", "ORM")], 2)
        d_, c_ = [], []
        for _ in range(8):
            tout.append(g.reshape(-1, 10))
            d_.append(o); c_.append(g.shape[0])
            o += g.shape[0] ** 2
            g = g.reshape(g.shape[0] // 2, 2, g.shape[1] // 2, 2, 10).mean((1, 3))
        debut.append(d_); cote.append(c_)
    return np.concatenate(tout).astype(np.float32), np.array(debut), np.array(cote)


@njit(cache=True, fastmath=True)
def _floute(dirs, poids, lum, h, l, sortie):
    for k in range(sortie.shape[0]):
        a2 = RUGOSITES[k] ** 4
        for y in range(h):
            th = (y + 0.5) / h * math.pi
            for x in range(l):
                ph = ((x + 0.5) / l - 0.5) * 2 * math.pi
                d0, d1, d2 = math.cos(ph) * math.sin(th), math.sin(ph) * math.sin(th), math.cos(th)
                s0, s1, s2, sw = 0.0, 0.0, 0.0, 0.0
                for i in range(dirs.shape[0]):
                    c = d0 * dirs[i, 0] + d1 * dirs[i, 1] + d2 * dirs[i, 2]
                    if c <= 0:
                        continue
                    nh2 = (1 + c) / 2                    # la normale est à mi-chemin entre le regard et la lumière
                    dn = nh2 * (a2 - 1) + 1
                    w = c * poids[i] * a2 / (dn * dn)
                    s0 += lum[i, 0] * w; s1 += lum[i, 1] * w; s2 += lum[i, 2] * w; sw += w
                sortie[k, y, x, 0], sortie[k, y, x, 1], sortie[k, y, x, 2] = s0 / sw, s1 / sw, s2 / sw


def sonde(faces, sens) -> tuple[np.ndarray, np.ndarray]:
    """Six vues carrées -> reflets par rugosité, et neuf harmoniques pour la lumière diffuse."""
    c = faces.shape[1]
    x = (np.arange(c) + 0.5) / c * 2 - 1
    u, w = np.meshgrid(x, -x)
    dirs, poids = [], []
    for dr, ht in sens:
        dr, ht = np.array(dr, float), np.array(ht, float)
        d = np.cross(ht, dr) + u[..., None] * dr + w[..., None] * ht       # une caméra regarde à l'opposé de droite x haut
        n = np.linalg.norm(d, axis=2)
        dirs.append(d / n[..., None]); poids.append((2 / c) ** 2 / n ** 3)
    d, p, lum = np.concatenate([k.reshape(-1, 3) for k in dirs]), np.concatenate([k.ravel() for k in poids]), faces.reshape(-1, 3).astype(float)
    r = np.zeros((len(RUGOSITES), 48, 96, 3), np.float32)
    _floute(d, p, lum, 48, 96, r)
    X, Y, Z = d.T
    B = np.stack([np.full(len(d), 0.282095), 0.488603 * Y, 0.488603 * Z, 0.488603 * X, 1.092548 * X * Y, 1.092548 * Y * Z,
                  0.315392 * (3 * Z * Z - 1), 1.092548 * X * Z, 0.546274 * (X * X - Y * Y)])
    A = np.array([1, 2 / 3, 2 / 3, 2 / 3, 1 / 4, 1 / 4, 1 / 4, 1 / 4, 1 / 4])
    N = np.array([0.282095, 0.488603, 0.488603, 0.488603, 1.092548, 1.092548, 0.315392, 1.092548, 0.546274])
    return r, ((B * p) @ lum * (A * N)[:, None]).astype(np.float32)


@dataclass
class Plan:
    """Un plan du film. `sommets(i)` et `normales(i)` donnent la bête à l'image i, en centimètres, déjà placée dans le décor."""
    decor: str                                           # fichier écrit par decor.releve
    poses: list                                          # [(sommets, normales)] à la cadence du film
    texte: str = ""
    secousse: dict = field(default_factory=dict)         # image -> force en pixels
    fige: int = 0                                        # images d'arrêt ajoutées à la fin


class Studio:
    """Ce qui ne change pas d'une image à l'autre : décor, lampes, textures, triangles."""

    def __init__(self, decor, t, uv, matiere, tex, lueurs, passes=8, carte=900):
        d = dict(np.load(decor))
        self.plaques, self.sol, self.table = d["plaques"].astype(np.float32), d["sol"].astype(np.float32), d["table"]
        self.base, self.oeil, self.foc = d["cam_base"], d["cam_oeil"], float(d["cam_focale"])
        self.lg, self.lou, self.lvers = d["lampe_genre"].astype(np.int64), d["lampe_ou"], d["lampe_vers"]
        self.lecl, self.llarge = d["lampe_eclat"], d["lampe_large"]
        sens = [((0, -1, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1)), ((1, 0, 0), (0, -1, 0)), ((1, 0, 0), (0, 1, 0))]
        self.sonde, self.diffus = sonde(d["sonde"], sens)
        self.t, self.uv, self.jeu = np.asarray(t, np.int64), np.asarray(uv, np.float64), np.asarray(matiere, np.int64)
        self.pyr, self.debut, self.cote = tex
        self.lueurs = np.asarray(lueurs, float)
        self.passes, self.m = passes, carte
        self.haut, self.larg = self.sol.shape[:2]

    def _projette(self, v, oeil, cx, cy):
        r = (v - oeil) @ self.base.T
        z = np.maximum(r[:, 2], 1e-3)
        return np.column_stack([cx + self.foc * r[:, 0] / z, cy - self.foc * r[:, 1] / z]), np.where(r[:, 2] > 5, 1 / z, -1.0)

    def _lampes(self, v, tirage):
        """Une carte d'ombre par lampe, chacune prise d'un point différent de la lampe à chaque passage."""
        n, m = len(self.lg), self.m
        cartes = np.zeros((n, m, m), np.float32)
        lb, lo, lk, sens = np.empty((n, 3, 3)), np.empty((n, 3)), np.empty(n), np.empty((n, 3))
        c = (v.min(0) + v.max(0)) / 2
        r = np.linalg.norm(v - c, axis=1).max() * 1.03
        for l in range(n):
            d = self.lvers[l]
            a = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.95 else [0, 1.0, 0])
            a /= np.linalg.norm(a)
            b = np.cross(a, d)
            x, y = tirage[l]
            if self.lg[l] == 0:
                e = math.tan(math.radians(self.llarge[l] / 2))
                d = d + e * (a * x + b * y)
                d = d / np.linalg.norm(d)
                lo[l], sens[l] = c, d
            else:
                lo[l] = self.lou[l] + 0.5 * self.llarge[l] * (a * x + b * y)
                d, sens[l] = (c - lo[l]) / np.linalg.norm(c - lo[l]), self.lvers[l]
            a = np.cross(d, a); a = np.cross(a, d); a /= np.linalg.norm(a)
            b = np.cross(a, d)
            lb[l] = a, b, d
            p = (v - lo[l]) @ lb[l].T
            if self.lg[l] == 0:
                lk[l] = (m / 2 - 3) / r
                q, k = 1e5 - p[:, 2], lk[l]
            else:
                dist = np.linalg.norm(c - lo[l])
                lk[l] = (m / 2 - 3) * math.sqrt(max(dist ** 2 - r ** 2, (0.2 * dist) ** 2)) / r
                q = 1 / np.maximum(p[:, 2], 1.0)
                k = lk[l] * q
            _ombre(np.column_stack([m / 2 + p[:, 0] * k, m / 2 - p[:, 1] * k]), q, self.t, m, cartes[l])
        return lb, lo, lk, sens, cartes

    def _creux(self, v):
        """Ciel caché au sol par ce qui le surplombe : plus c'est bas et large, plus c'est sombre."""
        from scipy.ndimage import gaussian_filter
        pas = 3.0
        x0, y0 = v[:, 0].min() - 90, v[:, 1].min() - 90
        l, h = int((v[:, 0].max() + 90 - x0) / pas) + 2, int((v[:, 1].max() + 90 - y0) / pas) + 2
        bas = np.full((h, l), 1e4, np.float32)
        q = np.zeros((h, l), np.float32)
        _ombre(np.column_stack([(v[:, 0] - x0) / pas, (v[:, 1] - y0) / pas]), 1e4 - v[:, 2], self.t, max(h, l), q) if h == l else None
        if h != l:
            m = max(h, l)
            q = np.zeros((m, m), np.float32)
            _ombre(np.column_stack([(v[:, 0] - x0) / pas, (v[:, 1] - y0) / pas]), 1e4 - v[:, 2], self.t, m, q)
            q = q[:h, :l]
        bas = np.where(q > 0, 1e4 - q, 1e4)
        o = np.ones((h, l), np.float32)
        for ht, f in ((4, 0.45), (14, 0.30), (40, 0.28), (110, 0.25)):
            o *= 1 - f * gaussian_filter((bas < ht).astype(np.float32), 0.75 * ht / pas)
        return o.astype(np.float64), np.array([x0, y0, 1 / pas])

    def image(self, v0, n0, v1, n1, graine=0, secousse=(0.0, 0.0)) -> np.ndarray:
        """Une image, le temps que la bête passe de la pose 0 à la pose 1 (obturateur ouvert la moitié du temps)."""
        h, l = self.haut, self.larg
        somme = np.zeros((h, l, 3), np.float32)
        hasard = np.random.default_rng(graine)
        creux, bornes = self._creux(v0)
        plaques, sol = self.plaques, self.sol
        dx, dy = secousse
        if dx or dy:
            import cv2
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            f = lambda a: cv2.warpAffine(a, M, (l, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            plaques, sol = np.stack([f(p) for p in plaques]), f(sol)
        n = self.passes
        for k in range(n):
            u = 0.5 * (k + 0.5) / n
            v = v0 * (1 - u) + v1 * u
            no = n0 * (1 - u) + n1 * u
            jx, jy = (0.7548776662 * (k + 0.5)) % 1 - 0.5, (0.5698402910 * (k + 0.5)) % 1 - 0.5
            cx, cy = l / 2 + dx + jx, h / 2 + dy + jy
            xy, q = self._projette(v, self.oeil, cx, cy)
            pres, qui, bar = np.zeros((h, l)), np.full((h, l), -1, np.int32), np.zeros((h, l, 2), np.float32)
            _pixels(xy, q, self.t, l, h, 1, pres, qui, bar)
            a = 2 * np.pi * (hasard.random() + np.arange(len(self.lg)) * 0.37)
            r = np.sqrt((k + 0.5) / n)
            tirage = np.column_stack([np.cos(a + k * 2.39996) * r, np.sin(a + k * 2.39996) * r])
            lb, lo, lk, sens, cartes = self._lampes(v, tirage)
            tan, niv = self._reperes(v, xy)
            im, couvre = np.zeros((h, l, 3), np.float32), np.zeros((h, l), np.float32)
            com = (v, no, self.uv, self.t, self.jeu, tan)
            lum = (lb, lo, lk, self.lg, sens, self.lecl, self.llarge, cartes, self.sonde, self.diffus, graine * 7 + k)
            _peint(qui, bar, *com, niv, self.pyr, self.debut, self.cote, self.lueurs, self.oeil, *lum, np.ones((h, l), np.float32), im, couvre)
            # la même bête vue dans l'eau : l'oeil passe sous le sol
            reflet, rcouvre = np.zeros((h, l, 3), np.float32), np.zeros((h, l), np.float32)
            mir = v * [1, 1, -1]
            xy2, q2 = self._projette(mir, self.oeil, cx, cy)
            pres2, qui2, bar2 = np.zeros((h, l)), np.full((h, l), -1, np.int32), np.zeros((h, l, 2), np.float32)
            _pixels(xy2, q2, self.t, l, h, -1, pres2, qui2, bar2)
            qui2[qui >= 0] = -1
            mouille = np.where((sol[..., 1] > 0.02) & (sol[..., 0] < 0.45 * np.maximum(sol[..., 1], 0.02)), 1, 0).astype(np.float32)
            _peint(qui2, bar2, *com, niv + 1, self.pyr, self.debut, self.cote, self.lueurs, self.oeil * [1, 1, -1], *lum, mouille, reflet, rcouvre)
            _fond(qui, plaques, sol, creux, bornes, self.oeil, self.base, self.foc, cx, cy, lb, lo, lk, self.lg, cartes, reflet, rcouvre,
                  self.sonde, graine * 7 + k, im)
            somme += im
        return somme / n

    def _reperes(self, v, xy):
        """Sens de la texture sur chaque triangle, et niveau de détail d'après sa taille à l'écran."""
        t = self.t
        e1, e2 = v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]
        d1, d2 = self.uv[t[:, 1]] - self.uv[t[:, 0]], self.uv[t[:, 2]] - self.uv[t[:, 0]]
        det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
        s = np.where(det < 0, -1.0, 1.0)
        tan = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) * s[:, None]
        tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
        s1, s2 = xy[t[:, 1]] - xy[t[:, 0]], xy[t[:, 2]] - xy[t[:, 0]]
        ecran = np.abs(s1[:, 0] * s2[:, 1] - s2[:, 0] * s1[:, 1])
        c = self.cote[self.jeu, 0]
        return np.column_stack([tan, s]), 0.5 * np.log2(np.maximum(np.abs(det) * c * c, 1e-9) / np.maximum(ecran, 1e-3)) - 0.35

    def developpe(self, im, halo=0.22) -> np.ndarray:
        """Halo autour de ce qui éblouit, puis couleurs d'écran."""
        import cv2
        vif = np.clip(im - 1.6, 0, 12)
        s = self.haut / 720
        f = sum(cv2.GaussianBlur(vif, (0, 0), k * s) * p for k, p in ((2.5, 0.5), (9, 0.35), (30, 0.25)))
        return _ecran((im + halo * f).astype(np.float64), self.table)


_S: dict = {}


def _une(a):
    i, j, k, graine, sec = a
    s, poses = _S["studio"][i], _S["poses"][i]
    im = s.image(*poses[j], *poses[k], graine, sec)
    im = s.developpe(im)
    f = _S["finit"]
    return f(im, i, j) if f else im


def tourne(chemin, plans, studios, cadence=30, finit=None, ouvriers=4, ralenti=1):
    """Calcule tous les plans et écrit le film. `finit(image, plan, i)` peut écrire un texte par-dessus."""
    h, l = studios[0].haut, studios[0].larg
    if h % 2 or l % 2:
        raise ValueError(f"image de {l} sur {h} : la vidéo demande des côtés pairs")
    travaux, graine = [], 0
    hasard = np.random.default_rng(3)
    for i, p in enumerate(plans):
        n = len(p.poses)
        for j in range(n):
            f = p.secousse.get(j, 0.0)
            for d, g in p.secousse.items():
                if d < j <= d + 9:
                    f = max(f, g * 0.62 ** (j - d))
            sec = tuple(f * hasard.normal(size=2)) if f > 0.15 else (0.0, 0.0)
            travaux.append((i, j, min(j + 1, n - 1), graine, sec))
            graine += 1
        travaux += [(i, n - 1, n - 1, graine, (0.0, 0.0))] * p.fige
    _S.update(studio=studios, poses=[p.poses for p in plans], finit=finit)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{l}x{h}", "-r", str(cadence), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(chemin)]
    # les ouvriers héritent du tuyau vers ffmpeg : ils doivent s'arrêter avant lui, sinon il attend la fin du film pour toujours
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ff:
        with ProcessPoolExecutor(ouvriers, mp_context=mp.get_context("fork")) as ex:
            for im in ex.map(_une, travaux, chunksize=2):
                ff.stdin.write(im.tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ffmpeg n'a pas pu écrire le film")
    return len(travaux)
