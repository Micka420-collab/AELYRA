"""Range des îlots d'UV dans un carré, par corrélation d'images (FFT).

Chaque îlot est dessiné à plusieurs angles ; une corrélation donne d'un coup toutes les places libres.
On garde la plus basse, puis on cherche la plus grande échelle à laquelle tout tient.
"""
from __future__ import annotations

import math

import numpy as np
import scipy.fft as fft

GRILLE = 512


def _dessine(xy, t, marge):
    """Image booléenne de l'îlot (xy en cases), élargie de `marge` cases. Renvoie (image, décalage)."""
    import cv2
    o = np.floor(xy.min(0)) - marge - 1
    l, h = (np.ceil(xy.max(0)) + marge + 2 - o).astype(int)
    im = np.zeros((h, l), np.uint8)
    pts = np.round((xy - o) * 16).astype(np.int32)
    for a in t:
        cv2.fillConvexPoly(im, pts[a], 1, lineType=cv2.LINE_8, shift=4)
    m = int(math.ceil(marge))
    if m:
        im = cv2.dilate(im, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * m + 1, 2 * m + 1)))
    return im.astype(np.float32), o


def essaie(ilots, echelle, marge=1.5, grille=GRILLE, coeurs=1):
    """Place tous les îlots à cette échelle, ou renvoie None. Résultat : (angle, décalage) par îlot."""
    aires = [np.abs(np.cross(np.pad(p[t[:, 1]] - p[t[:, 0]], ((0, 0), (0, 1))), np.pad(p[t[:, 2]] - p[t[:, 0]], ((0, 0), (0, 1))))[:, 2]).sum() / 2 for p, t in ilots]
    tailles = [np.ptp(p, axis=0).max() for p, _ in ilots]
    ordre = np.argsort([-(a + 0.12 * d * d) for a, d in zip(aires, tailles)])
    occ = np.zeros((grille, grille), np.float32)
    r = [None] * len(ilots)
    n = fft.next_fast_len(grille + 1)
    for i in ordre:
        p, t = ilots[i]
        fo = fft.rfft2(occ, (n, n), workers=coeurs)
        na = 16 if aires[i] * echelle ** 2 > 0.004 * grille ** 2 else 4
        mieux = None
        for k in range(na):
            a = 2 * math.pi * k / na
            c, s = math.cos(a), math.sin(a)
            q = (p @ np.array([[c, s], [-s, c]])) * echelle
            im, o = _dessine(q, t, marge)
            h, l = im.shape
            if h > grille or l > grille:
                continue
            cor = fft.irfft2(fo * np.conj(fft.rfft2(im, (n, n), workers=coeurs)), (n, n), workers=coeurs)[: grille - h + 1, : grille - l + 1]
            libre = cor < 0.5
            if not libre.any():
                continue
            yy, xx = np.nonzero(libre)
            # au plus près du coin, en croissant par l'équerre
            cout = np.maximum(yy + h, xx + l) + 0.25 * np.minimum(yy + h, xx + l) + 0.02 * (yy + xx)
            j = int(np.argmin(cout))
            v = cout[j] + 0.10 * math.sqrt(h * l)
            if mieux is None or v < mieux[0]:
                mieux = (v, a, np.array([xx[j], yy[j]]) - o, im, yy[j], xx[j])
        if mieux is None:
            return None
        _, a, d, im, y, x = mieux
        occ[y:y + im.shape[0], x:x + im.shape[1]] = np.maximum(occ[y:y + im.shape[0], x:x + im.shape[1]], im)
        r[i] = (a, d)
    return r


def _un(a):
    return a[1], essaie(*a)


def range_carre(ilots, marge=1.5, grille=GRILLE, processus=4):
    """`ilots` : liste de (positions (n, 2) en cm, triangles). Renvoie ([matrice 2x3 cm -> 0..1], remplissage)."""
    import multiprocessing as mp
    aire = sum(np.abs((p[t[:, 1], 0] - p[t[:, 0], 0]) * (p[t[:, 2], 1] - p[t[:, 0], 1]) - (p[t[:, 1], 1] - p[t[:, 0], 1]) * (p[t[:, 2], 0] - p[t[:, 0], 0])).sum() / 2
               for p, t in ilots)
    ech = lambda taux: math.sqrt(taux * grille * grille / aire)
    bas, haut, bon = 0.30, 0.90, None
    with mp.get_context("fork").Pool(processus) as pool:
        for _ in range(3):
            taux = np.linspace(bas, haut, processus + 2)[1:-1]
            for (e, r), x in zip(pool.map(_un, [(ilots, ech(x), marge, grille) for x in taux]), taux):
                if r is not None:
                    bas, bon = max(bas, x), (e, r) if bon is None or e > bon[0] else bon
                else:
                    haut = min(haut, x)
            if haut <= bas:
                haut = bas + 0.02
    if bon is None:
        raise RuntimeError("les îlots ne tiennent pas dans le carré")
    e, r = bon
    m = []
    for a, d in r:
        c, s = math.cos(a), math.sin(a)
        m.append(np.array([[c * e, -s * e, d[0]], [s * e, c * e, d[1]]]) / grille)
    return m, e * e * aire / grille ** 2
