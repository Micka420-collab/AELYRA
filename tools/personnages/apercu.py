"""Aperçu rapide sur processeur : rasterisation, ombre portée et creux, sans Blender ni carte graphique.

Sert à juger une forme en une ou deux secondes. Ce n'est ni un rendu final ni une capture du jeu.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter


@njit(cache=True)
def _raster(xy, z, f, att, larg, haut, prof, tampon):
    na = att.shape[1]
    for t in range(f.shape[0]):
        a, b, c = f[t, 0], f[t, 1], f[t, 2]
        xa, ya, xb, yb, xc, yc = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        aire = (xb - xa) * (yc - ya) - (xc - xa) * (yb - ya)
        if aire == 0.0:
            continue
        x0 = max(0, int(math.floor(min(xa, xb, xc) - 0.5)))
        x1 = min(larg - 1, int(math.ceil(max(xa, xb, xc) - 0.5)))
        y0 = max(0, int(math.floor(min(ya, yb, yc) - 0.5)))
        y1 = min(haut - 1, int(math.ceil(max(ya, yb, yc) - 0.5)))
        if x0 > x1 or y0 > y1:
            continue
        inv = 1.0 / aire
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                w0 = ((xb - px) * (yc - py) - (xc - px) * (yb - py)) * inv
                w1 = ((xc - px) * (ya - py) - (xa - px) * (yc - py)) * inv
                w2 = 1.0 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                    continue
                d = w0 * z[a] + w1 * z[b] + w2 * z[c]
                if d < prof[y, x]:
                    prof[y, x] = d
                    for k in range(na):
                        tampon[y, x, k] = w0 * att[a, k] + w1 * att[b, k] + w2 * att[c, k]


def triangles(f):
    f = np.asarray(f)
    if f.shape[1] == 3:
        return f.astype(np.int64)
    q = f.astype(np.int64)
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    return t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]


def normales(v, t):
    n = np.zeros_like(v, dtype=np.float64)
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        for i in range(3):
            n[:, i] += np.bincount(t[:, k], fn[:, i], minlength=len(v))
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def vue(v, f, couleur=None, angle=0.0, hauteur=8.0, centre=None, champ=None, taille=(520, 760),
        lumiere=(-0.55, -0.75, 0.75), ombre=True, normale=None, fond=(0.30, 0.32, 0.35), emissif=None):
    """Image (h, l, 3) uint8 en projection orthographique. `angle` 0 = de face, 90 = son côté gauche."""
    v = np.asarray(v, dtype=np.float64)
    t = triangles(f)
    n = normales(v, t) if normale is None else normale
    c = np.full((len(v), 3), 0.55) if couleur is None else np.asarray(couleur, dtype=np.float64)
    e = np.zeros((len(v), 3)) if emissif is None else np.asarray(emissif, dtype=np.float64)
    a, h = math.radians(angle), math.radians(hauteur)
    avant = np.array([-math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), -math.sin(h)])
    droite = np.array([math.cos(a), math.sin(a), 0.0])
    haut3 = np.cross(droite, avant)
    centre = (v.min(0) + v.max(0)) / 2 if centre is None else np.asarray(centre, dtype=np.float64)
    ss = 2
    larg, haut = taille[0] * ss, taille[1] * ss
    champ = (v[:, 2].max() - v[:, 2].min()) * 1.08 if champ is None else champ
    k = haut / champ
    r = v - centre
    xy = np.column_stack([larg / 2 + (r @ droite) * k, haut / 2 - (r @ haut3) * k])
    prof = np.full((haut, larg), 1e9)
    att = np.column_stack([n, c, r, e])
    tampon = np.zeros((haut, larg, att.shape[1]))
    _raster(xy, r @ avant, t, att, larg, haut, prof, tampon)
    vu = prof < 1e8
    nn = tampon[..., :3]
    nn = nn / np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-9)
    face = (nn @ avant) > 0
    nn = np.where(face[..., None], -nn, nn)
    lum = np.asarray(lumiere, dtype=np.float64)
    lum = lum / np.linalg.norm(lum)
    lum = lum[0] * droite + lum[1] * np.array([-avant[0], -avant[1], 0]) * -1 + lum[2] * np.array([0, 0, 1.0])
    lum = lum / np.linalg.norm(lum)
    diff = np.clip(nn @ lum, 0, 1)
    if ombre:
        ld = np.cross(lum, [0, 0, 1.0])
        ld = ld / np.linalg.norm(ld)
        lh = np.cross(ld, -lum)
        m = 1100
        etend = np.abs(r).max() * 1.75 + 1e-6
        kl = m / (2 * etend)
        lxy = np.column_stack([m / 2 + (r @ ld) * kl, m / 2 - (r @ lh) * kl])
        lp = np.full((m, m), 1e9)
        _raster(lxy, -(r @ lum), t, np.zeros((len(v), 1)), m, m, lp, np.zeros((m, m, 1)))
        p = tampon[..., 6:9]
        ix = np.clip((m / 2 + (p @ ld) * kl).astype(int), 0, m - 1)
        iy = np.clip((m / 2 - (p @ lh) * kl).astype(int), 0, m - 1)
        s = np.zeros(prof.shape)
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            s += -(p @ lum) < lp[np.clip(iy + dy, 0, m - 1), np.clip(ix + dx, 0, m - 1)] + 2.6 / kl
        diff = diff * (0.12 + 0.88 * s / 5)
    # creux : profondeur locale comparée à sa moyenne
    pz = np.where(vu, prof, np.nan)
    remplace = np.nanmax(pz) if vu.any() else 0.0
    pz = np.where(vu, prof, remplace)
    ao = np.ones(prof.shape)
    for sig, force in ((2.5 * ss, 0.30), (9 * ss, 0.030), (26 * ss, 0.012)):
        d = np.clip(pz - gaussian_filter(pz, sig), 0, None) * force * 8
        ao *= 1 / (1 + d)
    ciel = 0.5 + 0.5 * nn[..., 2]
    contre = np.clip(nn @ (-0.2 * lum + 0.9 * droite + 0.2 * haut3), 0, 1) ** 2
    vuedir = -avant
    demi = (lum + vuedir) / np.linalg.norm(lum + vuedir)
    spec = np.clip(nn @ demi, 0, 1) ** 28 * diff
    base = tampon[..., 3:6]
    img = base * (0.95 * diff[..., None] * np.array([1.0, 0.95, 0.87])
                  + (0.10 + 0.32 * ciel[..., None]) * np.array([0.78, 0.88, 1.0]) * ao[..., None]
                  + 0.16 * contre[..., None])
    img = img + 0.18 * spec[..., None] + tampon[..., 9:12]
    img = np.where(vu[..., None], img, np.asarray(fond))
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    img = img.reshape(taille[1], ss, taille[0], ss, 3).mean((1, 3))
    return (img * 255).astype(np.uint8)


def planche(images, colonnes=None, chemin=None):
    from PIL import Image
    colonnes = colonnes or len(images)
    lignes = math.ceil(len(images) / colonnes)
    h, l = images[0].shape[:2]
    p = np.zeros((h * lignes, l * colonnes, 3), np.uint8)
    for i, im in enumerate(images):
        p[(i // colonnes) * h:(i // colonnes) * h + im.shape[0], (i % colonnes) * l:(i % colonnes) * l + im.shape[1]] = im
    if chemin:
        Image.fromarray(p).save(chemin)
    return p
