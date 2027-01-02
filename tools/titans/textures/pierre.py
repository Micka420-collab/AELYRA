"""La pierre : murs en blocs, pierre lisse, pavés, dalles en écailles, enduit."""
from __future__ import annotations

import math

import numpy as np

from .marques import cuvettes, fissures, rayures, taloche
from .socle import F, Toile, alea, fois, lin, lisse, livrer, mele, nuancer, pos, rampe
from numba import njit, prange  # après le socle, qui fixe le nombre de fils


# ------------------------------------------------------------------------------------------------ appareils
def appareil(r, nc, nl, largeurs, doubles=0.0):
    """Remplit un tore de nc × nl cases de rectangles (colonne, ligne, largeur, hauteur) sans aligner les joints montants."""
    qui = -np.ones((nl, nc), int)
    blocs = []

    def pose(i, j, w, h):
        for b in range(h):
            for a in range(w):
                qui[(j + b) % nl, (i + a) % nc] = len(blocs)
        blocs.append((i, j, w, h))
    if doubles:                                  # à cheval sur le raccord, pour qu'aucun lit ne traverse tout le mur
        i = int(r.integers(nc))
        for _ in range(2):
            pose(i % nc, nl - 1, int(max(largeurs)) - 1, 2)
            i += nc // 2 + int(r.integers(-2, 3))
    for j in range(nl):
        i0 = int(r.integers(nc))
        for k in range(nc):
            i = (i0 + k) % nc
            if qui[j, i] >= 0:
                continue
            libre = 1
            while libre < nc and qui[j, (i + libre) % nc] < 0:
                libre += 1
            essais = []
            for w in largeurs:
                reste = libre - w
                if w > libre or 0 < reste < min(largeurs):
                    continue
                e, haut = (i + w) % nc, (j - 1) % nl
                croise = qui[haut, e] >= 0 and qui[haut, e] != qui[haut, (e - 1) % nc]
                essais += [w] * (1 if croise else 8)
            w = int(r.choice(essais)) if essais else libre
            deux = doubles and j < nl - 1 and r.random() < doubles and w >= np.median(largeurs) and all(qui[j + 1, (i + a) % nc] < 0 for a in range(w))
            pose(i, j, w, 2 if deux else 1)
    return blocs, qui


def rectangles(r, m, blocs, nc, nl, hauteurs, jeu):
    """Des cases aux mètres : lits de hauteurs variées, joints montants décalés d'au plus `jeu`, blocs doubles cohérents."""
    pere = {}

    def racine(a):
        while pere.setdefault(a, a) != a:
            a = pere[a]
        return a
    for i, j, w, h in blocs:
        if h == 2:
            for c in (i, (i + w) % nc):
                pere[racine((j, c))] = racine(((j + 1) % nl, c))
    dec = {}
    lits = np.concatenate([[0], np.cumsum(hauteurs)]) * m / np.sum(hauteurs)
    out = []
    for i, j, w, h in blocs:
        g = [dec.setdefault(racine((j, c % nc)), r.uniform(-jeu, jeu)) for c in (i, i + w)]
        x0, x1 = i * m / nc + g[0], (i + w) * m / nc + g[1]
        y0 = lits[j]
        y1 = lits[j + h] if j + h <= nl else m + lits[j + h - nl]
        out.append((x0, y0, x1, y1))
    return np.array(out)


def carre_rond(px, py, hx, hy, r):
    """Distance signée au rectangle arrondi, positive dedans."""
    qx, qy = np.abs(px) - hx + r, np.abs(py) - hy + r
    return r - np.sqrt(pos(qx) ** 2 + pos(qy) ** 2) - np.minimum(np.maximum(qx, qy), 0)


def arrondi(s, r):
    """Profil d'arête usée : 0 sur le plat, -r au bord (quart de cercle)."""
    k = np.clip(s / r, 0, 1)
    return (np.sqrt(1 - (1 - k) ** 2) - 1) * r


def coquilles(t, n, tailles, graine, spirale=0.55):
    """Fossiles pris dans la pierre : spirales à côtes et valves en éventail. Rend (relief de 0 à 1, masque, id)."""
    r = alea(graine, 21)
    a, b, h, vu = _fossiles(t, r, n, tailles, spirale)
    return a, b, h, vu


def _fossiles(t, r, n, tailles, spirale):
    ray = r.uniform(*tailles, n) * (0.6 + 0.4 * r.random(n))
    idx, a, b, _ = t.semis(r.uniform(0, t.m, n), r.uniform(0, t.m, n), ray, ray * r.uniform(0.72, 0.98, n), r.uniform(0, 2 * math.pi, n))
    genre = np.append(r.random(n) < spirale, False)[idx]
    q = np.sqrt(a * a + b * b)
    th = np.arctan2(b, a)
    ph = np.log(np.maximum(q, 1e-3)) / math.log(2.15) - th / (2 * math.pi)
    ph = ph - np.floor(ph)
    tube = np.sqrt(np.clip(1 - (2 * ph - 1) ** 2, 0, 1))
    cotes = 0.80 + 0.20 * np.cos(th * 26 + 3.5 * ph)
    sp = tube * cotes * (0.35 + 0.65 * q) * lisse(1.0, 0.90, q)
    # Valve : le crochet en b = -0,8, les côtes en éventail.
    phi, dist = np.arctan2(a, b + 0.82), np.sqrt(a * a + (b + 0.82) ** 2) / 1.75
    bord = np.cos(np.clip(phi * 1.05, -1.5, 1.5)) ** 0.55
    va = lisse(1.0, 0.86, dist / np.maximum(0.05, bord)) * (0.35 + 0.65 * np.sin(np.clip(dist / np.maximum(0.05, bord), 0, 1) * math.pi * 0.62))
    va = va * (0.78 + 0.22 * np.cos(phi * 24)) * (0.93 + 0.07 * np.sin(dist * 46))
    f = np.where(genre, sp, va) * (idx >= 0)
    return f.astype(F), lisse(0.04, 0.22, f), idx, ray


# ------------------------------------------------------------------------------------------------ murs
def calcaire_taille(n=None):
    t = Toile("calcaire_taille", n)
    r = alea(410)
    nc, nl = 32, 11
    blocs, _ = appareil(r, nc, nl, (3, 4, 5, 6, 7), 0.20)
    q = rectangles(r, t.m, blocs, nc, nl, r.uniform(0.74, 1.22, nl), 0.035)
    k = len(q)
    cx, cy, hx, hy = (q[:, 0] + q[:, 2]) / 2, (q[:, 1] + q[:, 3]) / 2, (q[:, 2] - q[:, 0]) / 2, (q[:, 3] - q[:, 1]) / 2
    # Les lits ondulent à peine : on pose les blocs, puis on relit à travers une onde.
    idx, a, b, _ = t.semis(cx, cy, hx + 0.002, hy + 0.002, rect=True)
    par = lambda lo, hi, g: alea(410, g).uniform(lo, hi, k).astype(F)[idx]
    px, py = a * hx.astype(F)[idx], b * hy.astype(F)[idx]
    ox, oy = 0.0035 * t.bruit(0.55, 3, 0.5, 11), 0.0035 * t.bruit(0.55, 3, 0.5, 12)
    an = par(-0.012, 0.012, 1)
    lx, ly = px + ox - an * py + par(-.003, .003, 2), py + oy + an * px + par(-.003, .003, 3)
    marge = par(0.0055, 0.0105, 4)
    s = carre_rond(lx, ly, hx.astype(F)[idx] - marge, hy.astype(F)[idx] - marge, par(0.012, 0.038, 5))
    s = s + 0.0022 * t.bruit(0.09, 4, 0.55, 13)
    eclat = t.bruit(0.24, 4, 0.5, 14)
    s = s - 0.030 * pos(eclat - 1.15) * lisse(0.09, 0.0, s)                       # coins ébréchés
    # Face des blocs. L'arête est plus ou moins mangée, jamais tirée au cordeau.
    usure = par(0.009, 0.020, 6) * (1 + 0.45 * np.clip(t.bruit(0.13, 3, 0.5, 34), -1.4, 2.0))
    h = arrondi(s, usure)
    th = par(-0.9, 0.9, 7) + math.pi / 2 * (par(0, 1, 35) > 0.7)
    c, d = np.cos(th), np.sin(th)
    u, v = (lx * c + ly * d) / t.m, (-lx * d + ly * c) / t.m
    # Trois finitions : bloc lisse, bloc rayé au ciseau (coups longs et espacés), bloc dégrossi à la pointe.
    genre = par(0, 1, 8)
    genre = np.where(np.array([b[3] for b in blocs])[idx] == 2, 0.20 + 0.80 * genre, genre)    # jamais dégrossi s'il est grand : on ne verrait que lui en répétition
    outil = t.bruit((0.20, 0.026), 1, 0.5, 15, "plis", u + par(0, 1, 36), v + par(0, 1, 37))
    pique = lisse(0.50, 0.62, genre) * lisse(-0.7, 0.7, t.bruit(0.40, 3, 0.5, 16))
    pointe, _ = cuvettes(t, 0.060, 411, 9.0, 1.0, 0.6, 0.7, x=t.x + 0.006 * t.bruit(0.10, 2, 0.5, 38) / t.m, y=t.y + 0.006 * t.bruit(0.10, 2, 0.5, 39) / t.m)
    rude = lisse(0.17, 0.13, genre)
    large = t.bruit(0.35, 5, 0.52, 17)
    fin = t.bruit(0.045, 5, 0.62, 18)
    trous = pos(t.bruit(0.035, 3, 0.55, 19) - 1.5) * lisse(-0.2, 1.2, t.bruit(0.6, 3, 0.5, 20))
    lit = t.bruit((1.6, 0.05), 4, 0.6, 21, "", (lx * np.cos(an * 14) + ly * 0.10) / t.m + par(0, 1, 9), ly / t.m + par(0, 1, 10) + 0.004 * large)
    f, fm, fid, _ = _fossiles(t, alea(410, 30), 34, (0.022, 0.060), 0.6)
    fm = fm * lisse(-0.8, 0.3, t.bruit(0.05, 3, 0.5, 22))
    plein = lisse(0.0, 0.02, s)
    h = h + plein * (par(-0.0035, 0.0035, 11) + 0.018 * (par(-1, 1, 12) * lx + par(-1, 1, 13) * ly) + 0.0012 * large - 0.0009 * pique * np.clip(0.4 - outil, 0, 1.5) + 0.0060 * rude * (pointe - 0.6) + 0.00022 * fin
                     - 0.0022 * trous + 0.00035 * lit + 0.0021 * f * fm)
    # Veines de calcite et fissures : quelques blocs seulement, et elles s'arrêtent au joint.
    ordre = alea(410, 14).permutation(k)
    zv, zf = ordre[: k // 6], ordre[k // 6: k // 6 + k // 7]
    veine = fissures(t, len(zv), 412, (0.25, 0.60), (0.0030, 0.0065), None, 0.30, 2, list(zip(cx[zv], cy[zv]))) * np.isin(idx, zv) * plein
    veine = veine * lisse(-1.2, 0.2, t.bruit(0.06, 3, 0.55, 24))
    fend = fissures(t, len(zf), 413, (0.18, 0.45), (0.0018, 0.0036), None, 0.42, 2, list(zip(cx[zf] + hx[zf] * 0.3, cy[zf] - hy[zf] * 0.2))) * np.isin(idx, zf) * plein
    h = h + 0.0006 * veine - 0.0032 * fend
    # Joints : du sable tassé, en retrait, qui mange le bas des arêtes.
    sable = -0.0125 + 0.0016 * t.bruit(0.12, 4, 0.55, 27) + 0.0006 * t.grain(28, 2, 6) - 0.02 * lisse(0.012, 0.035, s)
    joint = lisse(-0.0012, 0.0012, sable - h)
    h = np.maximum(h, sable)
    # Couleur : chaque bloc a son ivoire ; un sur dix vient d'ailleurs.
    teintes = ["#D8CBAB", "#CFC0A0", "#D7CBB0", "#CBBB98", "#D3C3A6", "#D8CDB3", "#CABEA4", "#D5C49E"]
    base = np.array([lin(teintes[i]) for i in alea(410, 40).integers(0, len(teintes), k)]) * alea(410, 41).uniform(0.89, 1.10, (k, 1)) ** np.where(np.array([b[3] for b in blocs]) == 2, 0.35, 1)[:, None]
    simples = np.flatnonzero(np.array([b[3] for b in blocs]) == 1)
    rares = alea(410, 42).permutation(simples)[: max(4, round(k * 0.12))]
    for z, i in enumerate(rares):
        base[i] = lin(["#B4A78F", "#B7A17A", "#B6B1A4", "#B9A680", "#C2B08C"][z % 5])
    col = base.astype(F)[idx]
    col = fois(col, 1 + 0.045 * large + 0.045 * lit + 0.030 * fin)
    col = nuancer(col, "#D8A766", 0.26 * lisse(0.0, 2.2, t.bruit(0.8, 4, 0.55, 31)))
    col = nuancer(col, "#9FB0B4", 0.20 * lisse(0.3, 2.4, t.bruit(1.0, 4, 0.55, 32)))
    col = fois(col, 1 - 0.07 * rude)
    col = mele(col, "#EFE6CF", 0.55 * veine + 0.45 * f * fm)
    creux = t.bosse(h, 0.012)
    col = fois(col, 1 + 0.55 * np.clip(creux, -0.25, 0.30))
    col = mele(col, "#7A6548", np.clip(0.75 * fend + 0.45 * trous, 0, 0.8))
    col = mele(col, rampe(t.bruit(0.10, 4, 0.6, 33), (-2, "#8E7753"), (0, "#A8916A"), (2, "#BFA983")), joint)
    occ = t.creux(h, (0.006, 0.02, 0.06), 1.1)
    rug = 0.82 + 0.04 * large * 0.5 - 0.10 * np.clip(creux, 0, 0.4) + 0.10 * joint - 0.10 * veine - 0.08 * fm
    return livrer(t, col, h, rug, occ=occ)


def calcaire_lisse(n=None):
    """Pierre sciée puis poncée : un grain fin, des lits de sédiment à peine visibles, des coquilles prises dans la masse."""
    t = Toile("calcaire_lisse", n)
    ox = 0.022 * t.bruit(0.9, 3, 0.5, 1)
    y = t.y + (ox + 0.006 * t.bruit(0.25, 3, 0.5, 2)) / t.m
    lit = t.bruit((3.0, 0.20), 5, 0.60, 3, "", t.x + 0.02 * t.bruit(1.0, 2, 0.5, 4), y)
    raies = t.bruit((1.5, 0.07), 3, 0.5, 5, "cretes", None, y) * lisse(0.2, 1.6, t.bruit((1.2, 0.5), 3, 0.5, 6))
    large, moy, fin = t.bruit(0.70, 5, 0.5, 7), t.bruit(0.12, 4, 0.55, 28), t.bruit(0.026, 5, 0.65, 8)
    f, fm, _, _ = _fossiles(t, alea(420), 95, (0.014, 0.050), 0.70)
    fm = fm * lisse(-0.9, 0.5, t.bruit(0.04, 3, 0.5, 9))
    debris = rayures(t, 1500, 421, (0.006, 0.026), 0.0013, 1.6)                        # éclats de coquilles, en croissants
    pores = pos(t.bruit(0.020, 3, 0.55, 10) - 1.95) * lisse(0.2, 1.8, t.bruit(0.4, 3, 0.5, 11))
    veine = fissures(t, 5, 422, (0.5, 1.4), (0.0025, 0.006), 0.6, 0.35, 2)
    fend = fissures(t, 4, 423, (0.25, 0.7), (0.0009, 0.0016), 1.2, 0.45, 1)
    h = 0.0012 * large + 0.0003 * moy + 0.00030 * lit + 0.00020 * raies + 0.00011 * fin - 0.0015 * pores + 0.0017 * f * fm + 0.00035 * debris + 0.00025 * veine - 0.0016 * fend
    # Taches d'eau : un liseré à peine plus sombre que l'intérieur, comme une goutte séchée.
    tx, ty = t.deforme(0.3, 0.02, 15)
    eau = t.bruit(0.60, 4, 0.5, 16, "", tx, ty)
    tache = lisse(0.80, 1.40, eau)
    lisere = lisse(0.16, 0.0, np.abs(eau - 1.05)) * (0.3 + 0.7 * lisse(-1, 1, t.bruit(0.3, 2, 0.5, 17)))
    col = rampe(0.30 * lit + 0.45 * large + 0.34 * moy, (-2.4, "#C6B99D"), (-0.8, "#D1C4A9"), (0.6, "#DBD0B9"), (2.4, "#E6DDC9"))
    col = nuancer(col, "#E0B07A", 0.18 * lisse(-0.4, 2.2, t.bruit(0.6, 4, 0.55, 18)))
    col = nuancer(col, "#A9B9BA", 0.22 * lisse(0.0, 2.2, t.bruit(0.6, 4, 0.55, 19)))
    col = fois(col, 1 + 0.026 * fin + 0.022 * raies - 0.030 * tache - 0.060 * lisere)
    col = mele(col, "#F0EADC", 0.55 * veine + 0.60 * f * fm + 0.42 * debris)
    col = mele(col, "#A48F6E", np.clip(0.42 * fm * (1 - f) + 0.7 * pores + 0.6 * fend, 0, 0.75))
    rug = 0.74 + 0.02 * large - 0.06 * tache + 0.04 * lisere - 0.12 * veine - 0.10 * fm * f - 0.05 * debris + 0.012 * fin
    return livrer(t, col, h, rug, occ=t.creux(h, (0.004, 0.012, 0.04), 1.6))


def pave(n=None):
    t = Toile("pave", n)
    r = alea(430)
    nc, nl = 60, 20
    blocs, _ = appareil(r, nc, nl, (3, 3, 4, 4, 4, 5), 0.03)
    q = rectangles(r, t.m, blocs, nc, nl, r.uniform(0.84, 1.18, nl), 0.012)
    k = len(q)
    cx, cy, hx, hy = (q[:, 0] + q[:, 2]) / 2, (q[:, 1] + q[:, 3]) / 2, (q[:, 2] - q[:, 0]) / 2, (q[:, 3] - q[:, 1]) / 2
    # Les rangs font des vagues lentes : on pose droit, puis on relit de travers.
    onde = 0.028 * t.bruit((1.35, 2.0), 2, 0.4, 1) + 0.012 * t.bruit(0.8, 2, 0.5, 47)
    glisse = 0.024 * t.bruit((2.0, 1.35), 2, 0.4, 2) + 0.009 * t.bruit(0.7, 2, 0.5, 48)
    idx, a, b, _ = t.semis(cx, cy, hx + 0.002, hy + 0.002, rect=True)
    X, Y = np.floor(t.x * t.n + glisse / t.px).astype(np.int64) % t.n, np.floor(t.y * t.n + onde / t.px).astype(np.int64) % t.n
    fx, fy = (t.x * t.n + glisse / t.px) % 1 - 0.5, (t.y * t.n + onde / t.px) % 1 - 0.5
    idx, a, b = idx[Y, X], a[Y, X], b[Y, X]
    par = lambda lo, hi, g: alea(430, g).uniform(lo, hi, k).astype(F)[idx]
    HX, HY = hx.astype(F)[idx], hy.astype(F)[idx]
    px, py = a * HX + fx * t.px, b * HY + fy * t.px
    an = par(-0.05, 0.05, 1)
    lx, ly = px - an * py + par(-.004, .004, 2), py + an * px + par(-.004, .004, 3)
    marge = par(0.006, 0.013, 4)
    s = carre_rond(lx, ly, HX - marge, HY - marge, np.minimum(par(0.028, 0.060, 5), np.minimum(HX, HY) - marge - 0.002))
    s = s + 0.0030 * t.bruit(0.10, 4, 0.5, 6) - 0.022 * pos(t.bruit(0.16, 3, 0.5, 7) - 1.35) * lisse(0.05, 0.0, s)
    # Bombé : l'usure a rond les bords et poli le milieu.
    R = np.minimum(HX, HY)
    k0 = np.clip(s / (0.72 * R), 0, 1)
    dome = np.sqrt(1 - (1 - k0) ** 2)
    large, fin = t.bruit(0.16, 4, 0.55, 8), t.bruit(0.028, 5, 0.62, 9)
    plein = lisse(0.0, 0.012, s)
    trous = pos(t.bruit(0.024, 3, 0.55, 10) - 1.70) * lisse(0.45, 0.95, par(0, 1, 11))
    h = 0.021 * (dome - 1) + plein * (par(-0.005, 0.005, 12) + 0.045 * (par(-1, 1, 13) * lx + par(-1, 1, 14) * ly) + 0.0011 * large + 0.00028 * fin - 0.0020 * trous)
    z = alea(430, 19).permutation(k)[:34]                                          # un pavé sur dix est fendu
    fend = fissures(t, len(z), 431, (0.10, 0.20), (0.0016, 0.0032), None, 0.40, 1, list(zip(cx[z] - glisse[(cy[z] / t.px).astype(int) % t.n, (cx[z] / t.px).astype(int) % t.n], cy[z] - onde[(cy[z] / t.px).astype(int) % t.n, (cx[z] / t.px).astype(int) % t.n])))
    fend = fend * plein * np.isin(idx, z)
    h = h - 0.0045 * fend
    humide = t.bruit(0.85, 5, 0.55, 20)
    mou = lisse(0.15, 0.95, humide + 0.35 * t.bruit(0.10, 3, 0.6, 21))
    coussin = t.bruit(0.030, 3, 0.6, 22)
    lit = -0.0165 + 0.0016 * t.bruit(0.10, 4, 0.6, 23) + 0.0005 * t.grain(24, 2, 6) + mou * (0.0062 + 0.0022 * coussin)
    joint = lisse(-0.0014, 0.0014, lit - h)
    h = np.maximum(h, lit)
    teintes = ["#A89C87", "#B3A791", "#9C9181", "#A1998D", "#B8A88C", "#8F8A82", "#AD9A80", "#BDB19C", "#97917F"]
    base = np.array([lin(teintes[i]) for i in alea(430, 40).integers(0, len(teintes), k)]) * alea(430, 41).uniform(0.80, 1.20, (k, 1))
    col = base.astype(F)[idx]
    poli = lisse(0.45, 0.95, dome) * plein
    col = fois(col, 1 + 0.05 * large + 0.035 * fin + 0.16 * poli - 0.06)
    col = nuancer(col, "#D1A06A", 0.25 * lisse(0.2, 2.0, t.bruit(0.7, 4, 0.5, 25)))
    col = nuancer(col, "#8FA3B0", 0.35 * lisse(0.4, 2.0, t.bruit(0.9, 4, 0.5, 26)))
    creux = t.bosse(h, 0.010)
    col = fois(col, 1 + 0.6 * np.clip(creux, -0.3, 0.25))
    col = mele(col, "#5C4E3C", np.clip(0.8 * fend + 0.5 * trous, 0, 0.8))
    sable = rampe(t.bruit(0.06, 4, 0.65, 27), (-2, "#6E5E45"), (0, "#8C7A5C"), (2, "#AD9A78"))
    mousse = rampe(coussin + 0.5 * t.bruit(0.4, 3, 0.5, 28), (-2, "#3E4A22"), (0, "#5C6B32"), (2, "#7F8C48"))
    col = mele(col, mele(sable, mousse, mou), joint)
    voile = mou * lisse(0.55, 0.05, k0) * plein * lisse(-0.3, 1.2, coussin)
    col = mele(col, "#66743C", 0.55 * voile)
    rug = 0.86 - 0.22 * poli + 0.03 * large + 0.10 * joint
    return livrer(t, col, h, rug, occ=t.creux(h, (0.006, 0.02, 0.05), 1.0))


# ------------------------------------------------------------------------------------------------ places
def ecailles(t, colonnes, rangs, rayon, gigue, graine, x=None, y=None):
    """Pavage en écailles : des rangs de disques, celui de devant (vers le bas) couvre les autres.
    Rend (id, distance au bord, dx, dy depuis le centre du disque, distance au centre), en mètres."""
    r = alea(graine, 8)
    ox, oy = r.uniform(-gigue, gigue, (2, rangs, colonnes))
    ray = rayon * r.uniform(0.97, 1.03, (rangs, colonnes))
    o = [t.vide() for _ in range(4)]
    i = t.vide(0, np.int64)
    _ecailles(t.x if x is None else x.astype(F), t.y if y is None else y.astype(F), t.m / colonnes, t.m / rangs, ox, oy, ray, i, *o)
    return i, *o


@njit(parallel=True, fastmath=True, cache=True)
def _ecailles(X, Y, ex, ey, ox, oy, ray, ident, bord, DX, DY, Q):
    nl, nc = ray.shape
    m = ex * nc
    H, W = X.shape
    devant = int(math.ceil(ray.max() / ey)) + 1
    for j in prange(H):
        for i in range(W):
            x, y = X[j, i] * m, Y[j, i] * m
            l0 = int(math.floor(y / ey))
            fait, mini = False, 1e9
            # Du rang le plus en avant (bas de l'image) vers l'arrière : le premier disque qui contient le point gagne.
            for l in range(l0 + devant, l0 - 3, -1):
                b = l % nl
                dec = 0.5 * (b & 1)
                c0 = int(math.floor(x / ex - dec))
                mieux, mk, mdx, mdy, mq = -1e9, 0, 0.0, 0.0, 0.0
                for c in range(c0 - 1, c0 + 3):
                    a = c % nc
                    dx, dy = x - ((c + dec) * ex + ox[b, a]), y - (l * ey + oy[b, a])
                    q = math.sqrt(dx * dx + dy * dy)
                    e = ray[b, a] - q
                    if e > mieux:
                        mieux, mk, mdx, mdy, mq = e, b * nc + a, dx, dy, q
                if mieux > 0:
                    # Deux disques voisins du même rang se partagent leur recouvrement.
                    for c in range(c0 - 1, c0 + 3):
                        a = c % nc
                        if b * nc + a == mk:
                            continue
                        dx, dy = x - ((c + dec) * ex + ox[b, a]), y - (l * ey + oy[b, a])
                        nx, ny = mdx - dx, mdy - dy
                        k = math.sqrt(nx * nx + ny * ny)
                        if k > 1e-6:
                            mini = min(mini, (dx * dx + dy * dy - mdx * mdx - mdy * mdy) / (2 * k))
                    ident[j, i], bord[j, i], DX[j, i], DY[j, i], Q[j, i] = mk, min(mini, mieux), mdx, mdy, mq
                    fait = True
                    break
                mini = min(mini, -mieux)
            if not fait:
                bord[j, i] = 0


def dalle(n=None):
    """Une place en écailles : chaque écaille est d'un seul morceau, ou en croissant autour d'un coeur, ou fendue en claveaux."""
    t = Toile("dalle", n)
    nc, nl, R = 6, 12, 0.575
    x, y = t.deforme(1.2, 0.007, 1)
    idx, bord, dx, dy, q = ecailles(t, nc, nl, R, 0.012, 440, x, y)
    k = nc * nl
    par0 = lambda lo, hi, g: alea(440, g).uniform(lo, hi, k).astype(F)[idx]
    # Les découpes : genre 0 entière, 1 croissant et coeur, 2 fendue en deux, 3 trois claveaux et un coeur.
    genre = alea(440, 60).choice(4, k, p=(0.44, 0.24, 0.14, 0.18))[idx]
    rc = R * par0(0.50, 0.60, 61)
    coeur = ((genre == 1) | (genre == 3)) & (q < rc)
    e1 = np.where((genre == 1) | (genre == 3), np.abs(q - rc), 9)
    a0 = par0(-0.10, 0.10, 62) + np.where(genre == 2, par0(-0.45, 0.45, 63), 0)
    rais = lambda a: np.abs(dx * np.cos(a) + dy * np.sin(a))                         # distance au rayon d'angle a, compté depuis le haut
    ang = np.arctan2(dx, -dy)
    e2 = np.where(genre == 2, rais(a0), 9)
    b1, b2 = a0 - par0(0.40, 0.56, 64), a0 + par0(0.40, 0.56, 65)
    e2 = np.where((genre == 3) & ~coeur, np.minimum(rais(b1), rais(b2)), e2)
    part = np.where(genre == 2, ang > a0, 0) + np.where((genre == 3) & ~coeur, 1 + (ang > b1) + (ang > b2), 0) + np.where((genre == 1) & ~coeur, 1, 0)
    piece = (idx * 4 + part).astype(np.int64)
    par = lambda lo, hi, g: alea(440, g).uniform(lo, hi, k * 4).astype(F)[piece]
    fente = np.minimum(e1, e2).astype(F)
    s = np.minimum(bord - par0(0.0035, 0.0065, 1), fente - 0.0030) + 0.0016 * t.bruit(0.12, 4, 0.5, 2)
    s = s - 0.024 * pos(t.bruit(0.26, 4, 0.5, 3) - 1.55) * lisse(0.08, 0.0, s)       # épaufrures
    plein = lisse(0.0, 0.014, s)
    large, fin = t.bruit(0.45, 5, 0.52, 4), t.bruit(0.05, 5, 0.62, 5)
    usure = par(0.007, 0.014, 6) * (1 + 0.4 * np.clip(t.bruit(0.20, 3, 0.5, 33), -1.4, 2))
    h = arrondi(s, usure) + plein * (par(-0.0030, 0.0030, 7) + 0.007 * (par(-1, 1, 8) * dx + par(-1, 1, 9) * dy) + 0.0012 * large + 0.00020 * fin)
    # Deux filets gravés suivent le bord des dalles entières, et s'interrompent.
    rayon = q / R
    filet = np.maximum(lisse(0.0105, 0.004, np.abs(rayon - 0.80)), 0.8 * lisse(0.0075, 0.003, np.abs(rayon - 0.752)))
    trace = (genre == 0) * (par0(0, 1, 10) > 0.35) * lisse(0.04, 0.10, np.abs(ang - par0(-0.7, 0.7, 11)) - par0(0.02, 0.14, 12)) * lisse(1.30, 1.16, np.abs(ang))
    filet = filet * trace * plein * lisse(-1.7, -0.5, t.bruit(0.25, 3, 0.5, 13))
    z = alea(440, 66).permutation(k)[:15]
    cx = (np.arange(k) % nc + 0.5 * ((np.arange(k) // nc) & 1)) * t.m / nc
    cy = (np.arange(k) // nc) * t.m / nl + 0.72 * R
    fend = fissures(t, len(z), 441, (0.35, 0.85), (0.0022, 0.0042), None, 0.34, 2, list(zip(cx[z], cy[z]))) * plein * np.isin(idx, z)
    trous = pos(t.bruit(0.035, 3, 0.55, 20) - 1.65) * lisse(0.2, 1.4, t.bruit(0.8, 3, 0.5, 21))
    f, fm, _, _ = _fossiles(t, alea(440, 50), 34, (0.025, 0.075), 0.8)
    fm = fm * plein * lisse(-0.6, 0.5, t.bruit(0.07, 3, 0.5, 22))
    ray = rayures(t, 260, 442, (0.05, 0.35), 0.0016, 0.10)                           # roues, pieds de bancs
    h = h - 0.0030 * filet - 0.0038 * fend - 0.0022 * trous + 0.0012 * f * fm - 0.0002 * ray
    lit = -0.0080 + 0.0010 * t.bruit(0.15, 4, 0.6, 23) + 0.0004 * t.grain(24, 2, 6)
    joint = lisse(-0.0012, 0.0012, lit - h)
    h = np.maximum(h, lit)
    teintes = ["#CBBFA6", "#C5B99F", "#D1C6AE", "#C0B49D", "#CDBE9F", "#C6BDAB", "#CFBFA3"]
    base = np.array([lin(teintes[i]) for i in alea(440, 40).integers(0, len(teintes), k * 4)]) * alea(440, 41).uniform(0.88, 1.09, (k * 4, 1))
    col = base.astype(F)[piece]
    # Les coeurs répondent aux croissants : pierre plus blonde dans un quartier, plus grise dans l'autre.
    fonce = par0(0, 1, 67) > 0.5
    col = np.where((coeur & fonce)[..., None], col * lin("#B9A98C") / lin("#C6BAA0"), np.where((coeur & ~fonce)[..., None], col * lin("#CDC3AB") / lin("#C6BAA0"), col)).astype(F)
    strate = t.bruit((2.0, 0.10), 4, 0.6, 25, "", (dx + par(0, 6, 26)) / t.m, (dy + 0.25 * dx * par(-1, 1, 27) + par(0, 6, 28)) / t.m + 0.003 * large)
    pas = lisse(-0.8, 1.4, t.bruit(1.4, 4, 0.55, 29)) * lisse(0.01, 0.12, s)           # où l'on marche
    col = fois(col, 1 + 0.050 * large + 0.045 * strate + 0.022 * fin + 0.05 * pas)
    col = nuancer(col, "#D6A56C", 0.20 * lisse(0.0, 2.2, t.bruit(1.3, 4, 0.55, 30)))
    col = nuancer(col, "#93A6B0", 0.24 * lisse(0.2, 2.2, t.bruit(1.6, 4, 0.55, 31)))
    col = mele(col, "#EDE4CF", 0.5 * f * fm + 0.16 * ray)
    bosse = t.bosse(h, 0.012)
    col = fois(col, 1 + 0.6 * np.clip(bosse, -0.25, 0.28))
    col = mele(col, "#6B5840", np.clip(0.75 * fend + 0.55 * filet + 0.45 * trous, 0, 0.8))
    col = mele(col, rampe(t.bruit(0.10, 4, 0.65, 32), (-2, "#7B6A4C"), (0, "#97866A"), (2, "#B3A27F")), joint)
    rug = 0.74 - 0.20 * pas + 0.03 * large + 0.16 * joint + 0.08 * trous + 0.05 * ray
    return livrer(t, col, h, rug, occ=t.creux(h, (0.006, 0.02, 0.06), 1.1))


# ------------------------------------------------------------------------------------------------ enduit
def crepi(n=None):
    """Enduit à la chaux : des passes de taloche qui se recouvrent, un filet de matière d'un seul côté, le sable dessous."""
    t = Toile("crepi", n)
    champ = 0.9 * t.bruit(1.6, 2, 0.5, 1) + 0.35
    passe, u, v, idx = taloche(t, 620, 450, (0.55, 1.20), (0.16, 0.30), 0.0010, 0.0011, champ, 0.86)
    petite, u2, v2, i2 = taloche(t, 260, 452, (0.22, 0.50), (0.09, 0.15), 0.0006, 0.0008, champ, 0.86)
    k = 621
    par = lambda lo, hi, g: alea(450, g).uniform(lo, hi, k).astype(F)[idx]
    relief = 1.45 * t.flou(passe + 0.55 * petite, 0.0030)
    raies = t.bruit((1.6, 0.020), 2, 0.55, 3, "", u / t.m + par(0, 1, 4), v / t.m + par(0, 1, 5)) * lisse(-0.6, 1.2, t.bruit(0.5, 2, 0.5, 2))
    large, moy, fin = t.bruit(0.60, 4, 0.5, 8), t.bruit(0.16, 3, 0.5, 22), t.bruit(0.040, 4, 0.6, 9)
    # Le sable affleure là où la taloche n'a pas serré.
    serre = lisse(-1.2, 0.8, t.bruit(0.45, 4, 0.55, 23))
    sable = t.grain(10, 2.4, 16, 0.5)
    grains = pos(t.bruit(0.009, 1, 0.5, 24) - 1.5) * (1 - serre)
    reprise = t.bruit(1.1, 5, 0.46, 11)
    couche = lisse(0.42, 0.52, reprise)                                               # une reprise plus tardive
    ourlet = lisse(0.09, 0.0, np.abs(reprise - 0.50)) * lisse(-0.8, 0.8, t.bruit(0.2, 2, 0.5, 25))
    h = relief + 0.00012 * raies + 0.0021 * large + 0.0005 * moy + 0.00010 * fin + 0.00012 * sable * (1.35 - serre) + 0.0005 * grains + 0.0010 * couche + 0.0005 * ourlet
    fissure = fissures(t, 16, 453, (0.25, 0.95), (0.0016, 0.0030), None, 0.42, 2)
    trous = pos(t.bruit(0.026, 2, 0.5, 16) - 2.15) * lisse(0.3, 1.5, t.bruit(0.55, 3, 0.55, 27))
    h = h - 0.0016 * fissure - 0.0016 * trous
    clair = t.flou(par(-1, 1, 18), 0.012)
    col = rampe(0.45 * large + 0.45 * t.bruit(1.2, 5, 0.55, 17) + 0.20 * moy, (-2.2, "#D5C6A8"), (-0.5, "#E2D6BD"), (0.8, "#EADFC9"), (2.2, "#F1E9D8"))
    col = fois(col, 1 + 0.022 * clair + 0.012 * raies + 0.012 * sable * (1.3 - serre) + 0.012 * fin + 0.03 * grains)
    col = nuancer(col, "#E3B27C", 0.17 * lisse(-0.6, 2.2, t.bruit(0.8, 4, 0.55, 19)))
    col = nuancer(col, "#A9B4B8", 0.20 * lisse(0.3, 2.2, t.bruit(0.9, 4, 0.55, 26)))
    col = fois(col, 1 - 0.055 * couche)
    # Coulures : verticales, courtes, à peine plus sombres.
    coule = t.bruit((0.07, 1.2), 4, 0.55, 20) * lisse(0.2, 1.4, t.bruit((0.8, 1.6), 3, 0.5, 21))
    col = fois(col, 1 - 0.050 * pos(coule))
    bosse = t.bosse(h, 0.012)
    col = fois(col, 1 + 1.7 * np.clip(bosse, -0.07, 0.05))
    col = mele(col, "#A08863", np.clip(0.60 * fissure + 0.6 * trous, 0, 0.75))
    rug = 0.88 + 0.02 * large - 0.07 * (serre - 0.5) + 0.02 * couche + 0.01 * raies
    return livrer(t, col, h, rug, occ=t.creux(h, (0.004, 0.012, 0.05), 1.8))


SERIE = {"calcaire_taille": calcaire_taille, "calcaire_lisse": calcaire_lisse, "pave": pave, "dalle": dalle, "crepi": crepi}
