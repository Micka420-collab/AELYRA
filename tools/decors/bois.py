"""Le bois d'Oréa : bois de mât, blond quand on le touche, gris quand la mer le lave.

Le fil n'est pas un bruit étiré : chaque planche est une coupe dans un tronc calculé, avec son cœur, ses cernes et
ses noeuds. Les cernes se resserrent d'un côté : le tronc a poussé penché, sur un sol qui marche.
"""
from __future__ import annotations

import numpy as np

from .bruits import Toile, lisse, mele
from .peinture import coul, creux, fentes, flou, saillie
from .planche import Champs, bord_de, bord_piece

CLAIR, SOMBRE = coul(0.116, 0.061, 0.031), coul(0.034, 0.016, 0.009)
GRIS, NOEUD = coul(0.100, 0.071, 0.050), coul(0.021, 0.010, 0.006)
VIF, CRASSE = coul(0.225, 0.134, 0.073), coul(0.010, 0.008, 0.006)


def _cernes(phase):
    """Profil d'un cerne : le bois tendre du printemps monte vers le bois dur de l'été, puis retombe d'un coup."""
    f = phase - np.floor(phase)
    return lisse(f, 0.25, 0.88) * (1.0 - lisse(f, 0.93, 1.0))


def _pores(t: Toile, y=None):
    """Les petits vaisseaux du chêne : des traits noirs de quelques millimètres, couchés dans le fil, par nappes."""
    n = t.fbm((0.022, 0.0012), 2, 24, 0.6, y=y)
    return lisse(n + 0.30 * t.fbm((0.30, 0.020), 3, 25, y=y), 0.24, 0.62)


def _maitresse(t: Toile, x, y, xk, yk, R, graine):
    """Une maîtresse branche coupée en long : un oeil ovale d'une main, des cernes serrés en relief, le fil qui s'écarte autour.

    Rend (déviation du fil, cernes, place des cernes, oeil, étoile de fentes). `R` : demi-largeur en travers du fil ; elle fait le triple en long."""
    r = np.random.default_rng(graine)
    dx, dy = ((x - xk + t.l / 2) % t.l - t.l / 2) / 1.52, y - yk
    a = np.arctan2(dy, dx)
    e = np.hypot(dx, dy) * (1 + 0.07 * np.sin(2 * a + r.uniform(0, 6)) + 0.035 * np.sin(5 * a + r.uniform(0, 6))) + 0.0011 * t.fbm((0.07, 0.035), 3, graine)
    oeil = 1 - lisse(e, 0.27 * R, 0.36 * R)
    rang = (e - 0.30 * R) / 0.0064 + 0.35 * t.fbm((0.10, 0.05), 2, graine + 1)                # un cerne tous les six millimètres
    cerne = 0.5 - 0.5 * np.cos(2 * np.pi * np.clip(rang, 0, None) + 0.9 * np.sin(2 * np.pi * rang))
    place = lisse(e, 1.05 * R, 0.50 * R) * (1 - oeil)
    n = int(r.integers(5, 8))
    rayon = np.abs(np.sin(0.5 * n * (a + 0.25 * np.sin(3 * a + r.uniform(0, 6)) + 9.0 * e)))                                       # en séchant, l'oeil se fend en étoile
    etoile = lisse(rayon * e, 0.0011, 0.0002) * lisse(e, 0.46 * R, 0.12 * R)
    return dy * np.clip((0.58 * R / np.maximum(e, 1e-5)) ** 2, 0, 1), cerne, place, oeil, etoile


def face(t: Toile, graine: int, ton=1.0, gris=0.5, use=0.6, noeuds=3, coeur=0.4, n_fentes=26, teinte=None, peinture=None, ecaille=0.45, taille_main=0.5, motif=(), branches=()) -> Champs:
    """Face d'une planche. `coeur` : place du cœur du tronc dans la largeur ; `peinture` : couleur posée au pinceau, écaillée.

    `motif` : [(masque, couleur)], peints par-dessus la première couche et usés avec elle. `branches` : gros noeuds, (x, y, demi-largeur).
    """
    r = np.random.default_rng(graine)
    x, y, h = t.x, t.y, t.largeur
    ligne = Toile(t.l, 0.004, t.densite, False, graine)
    onde = lambda m, k, o=2: np.interp(x[0], ligne.x[0], ligne.fbm((m, 1.0), o, k)[0])[None, :]
    yy = y.copy()
    masque_n, phase_n, bord_n = np.zeros_like(y), np.zeros_like(y), np.zeros_like(y)
    for _ in range(noeuds):
        xk, yk, rk = r.uniform(0, t.l), r.uniform(0.12, 0.88) * h, min(r.uniform(0.006, 0.017), 0.16 * h)
        dx = (x - xk + t.l / 2) % t.l - t.l / 2
        dy = y - yk
        yy -= dy * 0.93 * np.exp(-(dx / (3.4 * rk)) ** 2 - (dy / (2.3 * rk)) ** 2)
        d = np.sqrt((dx / r.uniform(1.1, 1.6)) ** 2 + dy ** 2) * (1 + 0.10 * np.sin(3 * np.arctan2(dy, dx) + r.uniform(0, 6)))
        m = 1 - lisse(d, rk * 0.86, rk * 1.05)
        masque_n = np.maximum(masque_n, m)
        phase_n = np.where(m > 0, d / 0.0021, phase_n)
        bord_n = np.maximum(bord_n, np.exp(-((d - rk) / (0.11 * rk + 0.0006)) ** 2))
    gros = [_maitresse(t, x, y, *b, graine + 200 + 7 * i) for i, b in enumerate(branches)]
    for g in gros:
        yy -= g[0]
    yc = h * coeur + 0.35 * h * onde(1.6, 3)
    z = 0.030 + 0.034 * (1 + onde(0.75, 5, 3))
    rayon = np.sqrt((yy - yc) ** 2 + z ** 2) + 0.0034 * t.fbm((0.30, 0.035), 3, 11) + 0.0007 * t.fbm((0.09, 0.006), 2, 12)
    serre = 0.0052 * (1.0 + 0.45 * np.tanh((yy - yc) / (0.6 * h)))        # poussé penché : cernes serrés d'un côté
    phase = rayon / serre + 0.8 * t.fbm((1.0, 0.03), 2, 13)
    dur = _cernes(phase)
    dur = mele(dur, _cernes(phase_n), masque_n)
    fil, fibre = t.fbm((0.11, 0.0013), 3, 21, 0.62), t.fbm((0.34, 0.0046), 3, 22)
    relief = 0.00040 * dur + 0.00020 * fil + 0.00030 * fibre + 0.0007 * masque_n
    if taille_main:      # coups d'herminette : de grandes facettes à peine creusées
        f1, f2, ident = t.cellules((0.13, 0.060), 31, 0.85, x=x + 0.004 * fibre)
        relief += flou(taille_main * 0.0030 * np.minimum(f1, 0.75) ** 2, 0.0022 * t.densite)
    relief += 0.0008 * t.fbm((0.5, 0.09), 2, 23)
    for _, cerne, place, oeil, etoile in gros:            # le bois dur du noeud s'use moins que le tendre : il reste en bosse, cerne par cerne
        relief = mele(relief, 0.0010 * cerne + 0.00016 * fil + 0.0005, place) + 0.0007 * oeil - 0.0016 * etoile
    pores = _pores(t)
    relief -= 0.00016 * pores
    m_f = fentes(relief, t, n_fentes, graine + 5)
    bord = bord_de(t)
    ebreche = lisse(0.0042 + 0.0050 * t.fbm((0.05, 0.02), 4, 41) - bord, 0.0, 0.0035) * use
    relief -= 0.0016 * ebreche
    o = creux(relief, t.densite)
    haut = saillie(relief, t.densite, 0.0025)

    # couleur : du cerne, puis le temps, puis les gestes
    c = mele(CLAIR, SOMBRE, np.clip(0.74 * dur + 0.16 * fil + 0.10, 0, 1))
    c = mele(c, NOEUD * (0.7 + 0.9 * _cernes(phase_n))[..., None], 0.80 * masque_n)
    c = mele(c, NOEUD * 0.6, 0.75 * bord_n)
    chaud = t.fbm((0.7, 0.13), 3, 51)
    c = c * mele(coul(1.05, 1.0, 0.94), coul(0.95, 1.0, 1.06), lisse(chaud, -0.45, 0.45)) * (1 + 0.24 * t.fbm((0.42, 0.07), 3, 52))[..., None]
    c = c * (1 - 0.42 * pores * (1 - 0.6 * dur))[..., None]
    for _, cerne, place, oeil, etoile in gros:            # et le tanin s'y amasse : brun au bord, presque noir au milieu
        c = mele(c, mele(SOMBRE * 0.52, CLAIR * 0.80, np.clip(cerne + 0.10 * fil, 0, 1)), 0.72 * place)
        c = mele(c, NOEUD * (1.7 + 0.5 * fil)[..., None], 0.80 * oeil)
        c = mele(c, NOEUD * 0.35, etoile)
    if teinte is not None:
        c = c * np.asarray(teinte, np.float32)
    rug = 0.74 - 0.10 * dur + 0.07 * fil
    lave = lisse(t.fbm((0.65, 0.085), 4, 61) + 0.42 * fibre + 0.22 * dur, 0.42 - 0.95 * gris, 0.95 - 0.75 * gris) * min(1.0, 0.35 + gris)
    c = mele(c, GRIS * (0.80 + 0.26 * fil + 0.20 * (1 - dur))[..., None], 0.80 * lave)
    rug = mele(rug, 0.88, lave)
    if peinture is not None:
        p = np.asarray(peinture, np.float32)
        tient = lisse(t.fbm((0.21, 0.040), 5, 71) - 0.34 * fibre - 0.9 * m_f - 1.1 * ebreche + 0.55 - 1.15 * ecaille + 0.10 * (1 - dur), -0.03, 0.05)
        bord_p = flou(tient, 1.6) * (1 - tient) * 2.0
        brosse = t.fbm((0.5, 0.0024), 3, 72)
        cp = p * (1 + 0.16 * brosse + 0.20 * t.fbm((0.30, 0.06), 3, 73))[..., None]
        cp = mele(cp, p * 0.35 + GRIS * 0.62, 0.55 * lisse(t.fbm((0.5, 0.08), 4, 74), 0.0, 0.7))      # farinée par le sel
        for masque, couleur in motif:
            cp = mele(cp, np.asarray(couleur, np.float32) * (1 + 0.14 * brosse + 0.10 * t.fbm((0.10, 0.03), 3, 75))[..., None], 0.96 * masque)
            relief = relief + 0.00012 * masque * tient
        c = mele(c, cp, tient)
        relief = relief + 0.00030 * tient + 0.00006 * brosse * tient
        rug = mele(rug, 0.58 + 0.10 * brosse, tient)
        c = c * (1 - 0.30 * np.clip(bord_p, 0, 1))[..., None]
    poli = np.clip(haut * (0.35 + 0.65 * lisse(t.fbm((0.4, 0.06), 3, 81), -0.2, 0.5)), 0, 1) * use
    c = mele(c, VIF, 0.34 * poli)
    rug -= 0.12 * poli
    arete = lisse(0.0055 + 0.0040 * t.fbm((0.07, 0.03), 3, 82) - bord, 0.0, 0.005) * use
    c = mele(c, VIF * (0.86 + 0.25 * fil)[..., None], 0.55 * arete * (1 - m_f))
    joint = lisse(bord, 0.030, 0.004) * (1 - arete)
    c = c * (1 - 0.26 * joint * (0.6 + 0.4 * lisse(t.fbm((0.2, 0.05), 3, 83), -0.3, 0.4)))[..., None]
    c = mele(c, CRASSE, np.clip(0.93 * m_f + 0.55 * (1 - o) ** 1.4, 0, 0.95))
    rug = mele(rug, 0.95, m_f)
    return Champs(relief, c * ton, np.clip(rug, 0.35, 0.98), 0.0, 0.0, np.minimum(o, 1 - 0.8 * m_f))


def fut(t: Toile, graine: int, ton=1.0, gris=0.6, algue=0.0, n_fentes=60) -> Champs:
    """Tour d'un pieu ou d'un mât : un tronc écorcé, donc sans coupe de cernes, mais long fil, noeuds et fentes profondes."""
    r = np.random.default_rng(graine)
    x, y, h = t.x, t.y, t.h
    yy = y + 0.010 * t.fbm((0.55, 0.12), 3, 1)
    masque_n = np.zeros_like(y)
    for _ in range(7):
        xk, yk, rk = r.uniform(0, t.l), r.uniform(0, h), r.uniform(0.008, 0.020)
        dx, dy = (x - xk + t.l / 2) % t.l - t.l / 2, (y - yk + h / 2) % h - h / 2
        yy = yy - dy * 0.90 * np.exp(-(dx / (4 * rk)) ** 2 - (dy / (2.4 * rk)) ** 2)
        masque_n = np.maximum(masque_n, 1 - lisse(np.hypot(dx / 1.35, dy), 0.8 * rk, 1.1 * rk))
    fil = t.fbm((0.16, 0.0018), 3, 11, 0.6, y=yy)
    veine = t.fbm((0.60, 0.011), 4, 12, 0.55, y=yy)
    cotes = t.cretes((0.9, 0.05), 3, 13, y=yy)
    relief = 0.00025 * fil + 0.0010 * veine + 0.0016 * cotes + 0.0018 * masque_n + 0.0011 * t.fbm((0.28, 0.12), 2, 14)
    m_f = fentes(relief, t, n_fentes, graine + 5, (0.12, 1.5), (0.0005, 0.0024), (0.002, 0.010), 0.012, h)
    o = creux(relief, t.densite, (0.0015, 0.006, 0.018), True)
    haut = saillie(relief, t.densite, 0.004, True)
    c = mele(CLAIR * 0.92, SOMBRE * 1.15, np.clip(0.50 - 0.36 * veine + 0.34 * fil, 0, 1))
    c = mele(c, NOEUD, 0.75 * masque_n)
    pores = _pores(t, yy)
    relief = relief - 0.00018 * pores
    c = c * (1 + 0.22 * t.fbm((0.5, 0.12), 3, 21))[..., None] * (1 - 0.40 * pores)[..., None]
    lave = lisse(t.fbm((0.7, 0.14), 4, 22) + 0.5 * veine, 0.40 - 0.95 * gris, 0.95 - 0.75 * gris) * min(1.0, 0.35 + gris)
    c = mele(c, GRIS * (0.84 + 0.42 * fil)[..., None] * (1 - 0.30 * pores)[..., None], 0.80 * lave)
    c = mele(c, VIF, 0.24 * haut)
    rug = mele(0.78 + 0.05 * fil, 0.92, lave)
    if algue:
        a = lisse(t.fbm((0.25, 0.09), 5, 31) - 0.5 * veine + 0.5 * (1 - o), 0.55 - 1.1 * algue, 0.95 - 0.9 * algue)
        c = mele(c, coul(0.030, 0.045, 0.016) * (1 + 0.6 * t.fbm((0.02, 0.015), 3, 32))[..., None], 0.85 * a)
        rug = mele(rug, 0.42, a)
        relief += 0.0008 * a * (0.5 + t.fbm((0.012, 0.012), 3, 33))
    c = mele(c, CRASSE, np.clip(0.95 * m_f + 0.6 * (1 - o) ** 1.3, 0, 0.96))
    return Champs(relief, c * ton, np.clip(rug, 0.3, 0.98), 0.0, 0.0, np.minimum(o, 1 - 0.85 * m_f))


def bout(t: Toile, graine: int, rond=True, ton=1.0, gris=0.5) -> Champs:
    """Bois de bout : cernes décentrés, grande fente qui part du cœur, traits de scie."""
    r = np.random.default_rng(graine)
    lx, ly = t.longueur, t.largeur
    x, y = t.x - lx / 2, t.y - ly / 2
    if rond:
        cx, cy = 0.13 * lx * np.array([np.cos(graine), np.sin(graine)])
        bord = min(lx, ly) / 2 - np.hypot(x, y)
        espace = 0.0048
    else:
        cx, cy = r.uniform(-0.3, 0.3) * lx, (ly * 0.5 + r.uniform(0.01, 0.05)) * r.choice([-1, 1])
        bord = bord_piece(t)
        espace = 0.0056
    dx, dy = x - cx, y - cy
    a = np.arctan2(dy, dx)
    d = np.hypot(dx, dy) * (1 + 0.05 * np.sin(2 * a + r.uniform(0, 6)) + 0.03 * np.sin(5 * a + r.uniform(0, 6))) + 0.0018 * t.fbm(0.03, 3, 1)
    dur = _cernes(d / (espace * (1 + 0.35 * np.cos(a - graine))) + 0.4 * t.fbm(0.05, 2, 2))
    relief = 0.00026 * dur + 0.00018 * t.fbm(0.0016, 2, 3) + 0.00020 * t.fbm((0.4, 0.004), 2, 4)
    m_f = np.zeros_like(d)
    n = 5
    for k in range(n):
        ang = 2 * np.pi * (k + r.uniform(-0.3, 0.3)) / n
        lon = (0.98 if k == 0 else r.uniform(0.25, 0.75)) * max(lx, ly) * 0.62
        u, v = dx * np.cos(ang) + dy * np.sin(ang), -dx * np.sin(ang) + dy * np.cos(ang)
        v = v + 0.0016 * np.sin(u * 47 + k) + 0.0022 * t.fbm(0.06, 2, 9 + k)
        w = (0.0030 if k == 0 and not rond else r.uniform(0.0011, 0.0018)) * np.clip(u / lon, 0, 1) * lisse(u, lon, lon * 0.82)
        m_f = np.maximum(m_f, (u > 0) * (1 - lisse(np.abs(v), w * 0.5 + 1e-5, w * 1.2 + 9e-4)) * (w > 1e-5))
    relief -= 0.005 * m_f
    relief -= 0.0012 * lisse(0.004 - bord + 0.003 * t.fbm(0.012, 3, 5), 0, 0.004)
    o = creux(relief, t.densite)
    c = mele(CLAIR * 0.80, SOMBRE * 0.85, 0.85 * dur)
    c = mele(c, GRIS * 0.72, gris * lisse(t.fbm(0.05, 4, 6), -0.4, 0.5))
    c = c * (1 + 0.2 * t.fbm(0.06, 3, 7))[..., None]
    c = mele(c, VIF * 0.9, 0.5 * lisse(0.006 - bord + 0.004 * t.fbm(0.02, 3, 8), 0, 0.006))
    c = mele(c, CRASSE, np.clip(0.95 * m_f + 0.6 * (1 - o), 0, 0.96))
    return Champs(relief, c * ton, np.full_like(d, 0.88), 0.0, 0.0, np.minimum(o, 1 - 0.8 * m_f))


def frise_marees(t: Toile):
    """Frise peinte des boiseries d'Oréa : des vagues ivoire sur l'indigo, un filet garance, treize points par vague double."""
    from .metal import vagues
    h = t.largeur
    v = vagues(t, 26, 0.016, h - 0.022, 0.0050)
    p = t.l / 156
    d = np.hypot((t.x / p - np.floor(t.x / p) - 0.5) * p, t.y - (h - 0.0125))
    filet = lisse(np.abs(t.y - 0.0085), 0.0030, 0.0018)
    bas = lisse(np.abs(t.y - (h - 0.0055)), 0.0020, 0.0010)
    return [(v, (0.460, 0.390, 0.265)), (filet, (0.250, 0.028, 0.018)), (bas, (0.250, 0.028, 0.018)), (lisse(d, 0.0038, 0.0024), (0.480, 0.300, 0.085))]
