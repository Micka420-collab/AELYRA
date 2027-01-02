"""Ce que les siècles laissent sur un Titan : mousse, lichens, coulures de pluie, algues, sel et coquillages.

La cuisson donne la matière nue et son relief. Ici, chaque texel retrouve sa place sur la bête, puis le temps passe : la pluie
descend des arêtes, la mousse tient les replats humides, les lichens gagnent par colonies les pierres au soleil, la mer
mouille les pieds. Tout se lit en mètres et dans la pose de repos : la patine suit la peau quand la patte bouge, et ne change pas
d'une image à l'autre.

    p = patiner(mailles, cartes, hauteur_mer=...)   -> {"BC", "N", "ORM", "masques"} en uint8
        mailles : [{"P", "T", "N", "UV", "matiere"}], en pose de repos, qui partagent les mêmes images
        cartes  : (BC, N, ORM, M) telles que la cuisson les écrit
    masques : R creux (0) et arêtes (255), 128 au repos ; V mousse ; B mer (mouillé, algues, coquillages) ; A lumière propre
"""
from __future__ import annotations

import numpy as np
from numba import njit, prange


# ================================================================ bruits, fonctions pures de la position
@njit(inline="always")
def _hache(i, j, k, g):
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (g * 2654435761)
    h = (h ^ (h >> 15)) * 2246822519 & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 3266489917 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777215.0


@njit(inline="always")
def _valeur(x, y, z, g):
    i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    u, v, w = x - i, y - j, z - k
    u, v, w = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10), w * w * w * (w * (w * 6 - 15) + 10)
    r = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                r += _hache(i + a, j + b, k + c, g) * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return 2 * r - 1


@njit(parallel=True, cache=True)
def nuage(P, maille, octaves=4, graine=0):
    """Bruit fractal entre -1 et 1 environ. `maille` : mètres par axe (trois nombres)."""
    n = len(P)
    r = np.empty(n, np.float32)
    for q in prange(n):
        x, y, z, s, a, t = P[q, 0] / maille[0], P[q, 1] / maille[1], P[q, 2] / maille[2], 0.0, 1.0, 0.0
        for o in range(octaves):
            s += a * _valeur(x, y, z, graine + 17 * o)
            t += a
            a *= 0.5
            x, y, z = 2.03 * x + 11.3, 2.03 * y - 7.1, 2.03 * z + 3.7
        r[q] = 1.6 * s / t
    return r


@njit(parallel=True, cache=True)
def cellules(P, maille, graine=0, desordre=0.95):
    """Distance au plus proche germe et au second, en mailles, et le tirage du premier (0 à 1)."""
    n = len(P)
    r = np.empty((n, 3), np.float32)
    for q in prange(n):
        x, y, z = P[q, 0] / maille, P[q, 1] / maille, P[q, 2] / maille
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        d1, d2, t = 9.0, 9.0, 0.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    u, v, w = i + a, j + b, k + c
                    dx = u + 0.5 + desordre * (_hache(u, v, w, graine) - 0.5) - x
                    dy = v + 0.5 + desordre * (_hache(u, v, w, graine + 1) - 0.5) - y
                    dz = w + 0.5 + desordre * (_hache(u, v, w, graine + 2) - 0.5) - z
                    d = dx * dx + dy * dy + dz * dz
                    if d < d1:
                        d1, d2, t = d, d1, _hache(u, v, w, graine + 3)
                    elif d < d2:
                        d2 = d
        r[q, 0], r[q, 1], r[q, 2] = np.sqrt(d1), np.sqrt(d2), t
    return r


def pas(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ================================================================ du triangle au texel
@njit(cache=True)
def _etaler(UV, A, cote, sortie, plein):
    k = A.shape[2]
    for t in range(len(UV)):
        x0, y0 = UV[t, 0, 0] * cote - 0.5, (1 - UV[t, 0, 1]) * cote - 0.5
        x1, y1 = UV[t, 1, 0] * cote - 0.5, (1 - UV[t, 1, 1]) * cote - 0.5
        x2, y2 = UV[t, 2, 0] * cote - 0.5, (1 - UV[t, 2, 1]) * cote - 0.5
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 1e-9:
            continue
        a0, a1 = max(0, int(np.floor(min(x0, x1, x2)))), min(cote - 1, int(np.ceil(max(x0, x1, x2))))
        b0, b1 = max(0, int(np.floor(min(y0, y1, y2)))), min(cote - 1, int(np.ceil(max(y0, y1, y2))))
        m = 0.75 * (abs(x1 - x0) + abs(x2 - x0) + abs(y1 - y0) + abs(y2 - y0)) / abs(d)       # un demi-texel de débord, en barycentres
        m = min(m, 0.9)
        for r in range(b0, b1 + 1):
            for c in range(a0, a1 + 1):
                u = ((c - x0) * (y2 - y0) - (x2 - x0) * (r - y0)) / d
                v = ((x1 - x0) * (r - y0) - (c - x0) * (y1 - y0)) / d
                w = 1 - u - v
                bord = min(u, v, w)
                if bord < -m or (bord < 0 and plein[r, c] == 2):
                    continue
                if bord < 0:
                    u, v = max(0.0, min(1.0, u)), max(0.0, min(1.0, v))
                    s = u + v
                    if s > 1:
                        u, v = u / s, v / s
                    w = 1 - u - v
                plein[r, c] = 2 if bord >= 0 else 1
                for q in range(k):
                    sortie[r, c, q] = w * A[t, 0, q] + u * A[t, 1, q] + v * A[t, 2, q]


def etaler(UV, A, cote):
    """Des attributs par coin (m, 3, k) vers une image (cote, cote, k) ; hors des planches, la valeur la plus proche."""
    from scipy import ndimage
    A = np.ascontiguousarray(A, np.float32)
    s, plein = np.zeros((cote, cote, A.shape[2]), np.float32), np.zeros((cote, cote), np.uint8)
    _etaler(np.ascontiguousarray(UV, np.float64), A, cote, s, plein)
    i, j = ndimage.distance_transform_edt(plein == 0, return_distances=False, return_indices=True)
    return s[i, j], plein > 0


def lire_image(im, UV):
    """La valeur d'une image (uint8 ou réel) aux UV donnés, bilinéaire."""
    c = im.shape[0]
    x, y = np.clip(UV[..., 0] * c - 0.5, 0, c - 1.001), np.clip((1 - UV[..., 1]) * c - 0.5, 0, c - 1.001)
    i, j = y.astype(int), x.astype(int)
    fy, fx = (y - i)[..., None], (x - j)[..., None]
    im = im.reshape(c, c, -1).astype(np.float32)
    return (im[i, j] * (1 - fx) + im[i, j + 1] * fx) * (1 - fy) + (im[i + 1, j] * (1 - fx) + im[i + 1, j + 1] * fx) * fy


# ================================================================ la patine
def teinte(h):
    return np.array([int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def _vers(c, t, f):
    f = f[:, None]
    return c * (1 - f) + t * f


def patiner(mailles, cartes, mer=None, mousse=1.0, humide=1.0, lichen=1.0, texels_m=None):
    """`mer` : hauteur de la mer dans la pose de repos (None : la bête marche au sec)."""
    BC, N, ORM, M = cartes
    cote = BC.shape[0]
    UV = np.concatenate([m["UV"] for m in mailles])
    coins = np.concatenate([np.concatenate([m["P"][m["T"]], m["N"], np.repeat(np.eye(5, dtype=np.float32)[m["matiere"]][:, None], 3, 1)], 2) for m in mailles])
    A, plein = etaler(UV, coins, cote)
    A = A.reshape(-1, 11)
    P, Nz = A[:, :3], A[:, 5] / np.maximum(np.linalg.norm(A[:, 3:6], axis=1), 1e-6)
    est = lambda k: A[:, 6 + k]                                          # 0 carapace, 1 peau, 2 corne, 3 sève, 4 œil
    c = BC.reshape(-1, 3).astype(np.float32) / 255
    ao, rug = ORM.reshape(-1, 3)[:, 0].astype(np.float32) / 255, ORM.reshape(-1, 3)[:, 1].astype(np.float32) / 255
    sculpt, seve, usure, haut = (M.reshape(-1, 4)[:, k].astype(np.float32) / 255 for k in range(4))
    roche, chair, corne = est(0), est(1), est(2)
    nu = np.clip(1 - est(3) - est(4) - seve, 0, 1)                       # ni sève ni œil : le reste vieillit
    c = c * (1 - nu * (0.10 * chair + 0.08 * roche))[:, None]
    creux = 1 - pas(0.35, 0.95, ao)

    grand, moyen, petit = nuage(P, (140., 140., 140.), 3, 11), nuage(P, (38., 38., 38.), 4, 23), nuage(P, (9., 9., 9.), 4, 37)
    grain = nuage(P, (2.6, 2.6, 2.6), 3, 41)
    pente = pas(0.80, 0.25, np.abs(Nz))

    # ---- grandes masses : aucune plaque n'a la clarté de sa voisine
    c = c * (1 + 0.20 * grand + 0.10 * moyen)[:, None]
    c = _vers(c, c * teinte("#E8D6B8") * 1.06, 0.55 * pas(0.05, 0.6, grand + 0.3 * moyen) * nu)             # côté soleil
    c = _vers(c, c * teinte("#B9C2C4") * 1.10, 0.55 * pas(0.05, 0.6, -grand - 0.3 * moyen) * nu)            # côté vent
    c = c * (1 - 0.34 * creux * nu)[:, None]

    # ---- coulures : noires d'algues sous les arêtes, blanches de calcaire ou de sel
    fil = nuage(P, (3.4, 3.4, 75.), 3, 53)
    large = nuage(P, (11., 11., 190.), 3, 59)
    noire = pas(0.10, 0.62, fil + 0.55 * large + 0.18 * grain) * pente * (0.35 + 0.65 * roche) * nu
    c = _vers(c, teinte("#2F2C22"), 0.52 * noire)
    blanche = pas(0.34, 0.74, nuage(P, (2.2, 2.2, 60.), 3, 61) - 0.25 * large) * pente * nu * (1 - noire)
    c = _vers(c, teinte("#D9D2BF"), 0.34 * blanche)
    # Le bas des jupes et le ventre boivent la brume : vert sombre.
    dessous = pas(0.05, -0.65, Nz) * nu
    c = _vers(c, teinte("#39402C"), 0.38 * dessous * pas(-0.25, 0.45, moyen + 0.4 * grand))

    # ---- lichens : des croûtes rondes, par colonies, sur ce qui voit le ciel
    def croutes(maille, graine, seuil, couleur, force, mini):
        f = cellules(P, maille, graine)
        colonie = pas(mini, mini + 0.35, nuage(P, (52., 52., 52.), 3, graine + 5) + 0.35 * petit)
        rond = pas(seuil + 0.10, seuil - 0.06, f[:, 0] + 0.10 * grain) * (f[:, 2] > 0.42)
        bord = rond * pas(seuil - 0.22, seuil - 0.02, f[:, 0])                                             # plus clair au bord, qui pousse
        m = np.clip(rond * colonie * nu * pas(-0.35, 0.25, Nz) * (1 - 0.45 * chair) * lichen, 0, 1)         # le cuir bouge et se plisse : il en garde moins
        return _vers(c, teinte(couleur) * (0.86 + 0.24 * bord + 0.12 * grain)[:, None], force * m), m
    c, l1 = croutes(6.5, 71, 0.40, "#B4B8A2", 0.72, -0.05)
    c, l2 = croutes(2.9, 83, 0.44, "#C9CBBB", 0.66, 0.05)
    c, l3 = croutes(3.8, 97, 0.34, "#B88A3A", 0.62, 0.34)

    # ---- mousse : les replats, les joints, l'ombre ; épaisse sur le dos, en plaques sur l'échine et les épaules
    eau = 0.55 * moyen + 0.45 * grand + 0.30 * petit
    plat = pas(0.30, 0.86, Nz + 0.16 * petit)
    joint = pas(0.10, 0.55, creux) * pas(-0.15, 0.45, Nz)
    hauteur = pas(150, 330, P[:, 2])                                     # les pattes basses en portent peu
    gain = 0.55 * (mousse - 1)                                           # plus de mousse : elle part de moins d'eau, pas plus épaisse
    pend = roche * pas(0.25, 0.75, nuage(P, (7., 7., 46.), 3, 113) + 0.5 * eau + gain) * pente               # elle retombe en barbes le long des jupes
    vert = roche * (0.95 * plat * pas(-0.42, 0.28, eau + 0.35 * sculpt + gain) + 0.75 * joint * pas(-0.5, 0.2, eau + gain)) + 0.85 * pend * (mousse > 0)
    vert = vert + chair * (0.98 * pas(0.42, 0.88, Nz + 0.10 * petit) * pas(-0.30, 0.25, eau + gain) * (0.25 + 0.75 * hauteur) + 0.42 * joint * pas(-0.1, 0.5, eau + gain) * hauteur)
    vert = vert + corne * 0.65 * plat * pas(0.0, 0.5, eau + gain)
    vert = np.clip(vert * nu * min(mousse, 1.0) * (1 - 0.55 * usure), 0, 1)
    touffe = nuage(P, (1.9, 1.9, 1.9), 3, 101)
    vert = pas(0.16, 0.62, vert + 0.20 * touffe * (vert > 0.04))
    mt = _vers(np.broadcast_to(teinte("#343D1F"), c.shape).copy(), teinte("#59642F"), pas(-0.5, 0.6, petit + 0.5 * touffe))
    mt = _vers(mt, teinte("#72673A"), 0.55 * pas(0.15, 0.65, moyen - 0.4 * grand))                          # sèche au soleil
    mt = _vers(mt, teinte("#232C18"), 0.60 * creux)
    c = _vers(c, mt * (0.92 + 0.30 * touffe)[:, None], 0.94 * vert)

    # ---- la mer
    sel = np.zeros(len(P), np.float32)
    coq = sel
    if mer is not None:
        z = P[:, 2] - mer + 3.4 * moyen + 1.6 * petit                    # la houle monte à une quinzaine de mètres sur un pied de 36 m
        mouille, algue = pas(15.0, 3.0, z), pas(21.0, 7.0, z) * pas(-0.7, 0.3, petit + 0.4 * grain)
        g = cellules(P, 1.5, 131)
        coq = pas(20.0, 8.0, z) * pas(0.46, 0.30, g[:, 0]) * (g[:, 2] > 0.30) * pas(-0.35, 0.25, moyen + 0.6 * petit)
        trait = pas(38.0, 25.0, z) * pas(18.0, 24.0, z)
        c = _vers(c, teinte("#B7B3A4"), 0.34 * trait * pas(-0.3, 0.5, petit) * nu)                          # la laisse de sel
        c = _vers(c, teinte("#2C3620"), 0.74 * algue * nu)
        c = _vers(c, teinte("#CFC7B2") * (0.80 + 0.25 * grain)[:, None], 0.85 * coq * nu)
        c = c * (1 - 0.42 * mouille)[:, None]
        rug = rug * (1 - 0.62 * mouille)
        sel = np.clip(np.maximum(mouille, 0.8 * algue) + 0.25 * trait, 0, 1)
        vert = vert * (1 - mouille)

    rug = np.clip(rug * (1 - vert) + 0.94 * vert + 0.05 * (l1 + l2), 0.04, 1)
    # ---- le relief que la mousse, les lichens et les coquillages ajoutent, en mètres puis en pente
    texels_m = texels_m or _finesse(UV, coins, cote)
    relief = (vert * (0.55 + 0.42 * touffe + 0.20 * grain) * 1.05 + 0.12 * (l1 + l2) + 0.55 * coq).reshape(cote, cote)
    relief[~plein] = 0
    dy, dx = np.gradient(relief)
    flou = plein & np.roll(plein, 1, 0) & np.roll(plein, -1, 0) & np.roll(plein, 1, 1) & np.roll(plein, -1, 1)
    n = N.reshape(-1, 3).astype(np.float32) / 127.5 - 1
    doux = 1 - 0.55 * vert                                               # sous la mousse, la strate s'efface
    n[:, 0] = n[:, 0] * doux - (dx * flou).ravel() * texels_m
    n[:, 1] = n[:, 1] * doux - (dy * flou).ravel() * texels_m
    n /= np.linalg.norm(n, axis=1, keepdims=True)

    vif = np.clip(0.5 - 0.5 * np.maximum(creux, 1 - pas(0.15, 0.55, haut)) * 0.9 + 0.5 * usure * (1 - creux), 0, 1)
    octet = lambda a: np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    return {"BC": octet(c).reshape(cote, cote, 3), "N": octet(n * 0.5 + 0.5).reshape(cote, cote, 3),
            "ORM": octet(np.stack([np.maximum(ao, 0.35 * vert), rug, np.zeros_like(rug)], 1)).reshape(cote, cote, 3),
            "masques": octet(np.stack([vif, vert, np.maximum(sel, coq), np.maximum(est(3) + seve * (est(3) < 0.5) * 0.7, 0.22 * est(4))], 1)).reshape(cote, cote, 4), "plein": plein}


def _finesse(UV, coins, cote):
    """Texels par mètre, en moyenne."""
    a, b = (UV[:, k].astype(float) - UV[:, 0] for k in (1, 2))
    uv = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    m = np.linalg.norm(np.cross(coins[:, 1, :3] - coins[:, 0, :3], coins[:, 2, :3] - coins[:, 0, :3]), axis=1)
    return float(np.sqrt(uv.sum() / m.sum()) * cote)
