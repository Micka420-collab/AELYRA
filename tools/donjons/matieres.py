"""Matières du donjon, calculées à partir d'un relief : couleur, normale DirectX et ORM (occlusion, rugosité, métal).

Aucune photo, aucune image générée. Chaque matière est une fonction qui rend un `Carreau`, raccordé bord à bord.
L'alpha de la couleur porte la hauteur (0 creux, 1 crête) : l'eau et la patine s'en servent pour se poser au bon endroit.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .bruits import aretes, cellules, courbure, cretes, flou, lisse, melange, normale, nuage, occlusion, perlin, semis, tord


@dataclass
class Carreau:
    couleur: np.ndarray            # linéaire, n x n x 3
    hauteur: np.ndarray            # 0..1
    relief: float                  # hauteur totale divisée par la largeur de la tuile
    rugosite: np.ndarray
    metal: np.ndarray
    taille_m: float                # largeur réelle d'une tuile
    creux: float = 1.0             # force de l'occlusion

    def images(self):
        n = self.hauteur.shape[0]
        no = normale(self.hauteur, self.relief)
        ao = occlusion(self.hauteur, self.relief * self.creux)
        bc = np.dstack([srgb(np.clip(self.couleur, 0.003, 0.92)), np.clip(self.hauteur, 0, 1)])
        orm = np.dstack([ao, np.clip(self.rugosite, 0.05, 1), np.clip(self.metal, 0, 1)])
        o = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
        assert bc.shape == (n, n, 4)
        return {"BC": o(bc), "N": o(no * 0.5 + 0.5), "ORM": o(orm)}


def srgb(x):
    x = np.asarray(x, float)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)


def lineaire(code):
    """Couleur « #rrvvbb » en valeurs linéaires."""
    c = np.array([int(code[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def teinte(*paires):
    """Dégradé de couleurs : teinte((0, '#…'), (0.5, '#…'), …)(valeurs)."""
    x = np.array([p for p, _ in paires], float)
    c = np.array([lineaire(k) for _, k in paires])
    return lambda v: np.stack([np.interp(v, x, c[:, k]) for k in range(3)], -1)


def pose(base, masque, valeur):
    m = np.clip(masque, 0, 1)
    return melange(base, valeur, m[..., None] if np.ndim(base) == 3 else m)


def piqures(n, nombre, graine, rayon, ou, decal=(0, 0), etire=(1.0, 1.0)):
    """Petits trous de tailles très inégales, groupés là où `ou` le permet."""
    d1, _, i = cellules(n, semis(nombre, graine, 1.0), (np.asarray(decal[0]) * 0.4, np.asarray(decal[1]) * 0.4), etire)
    t = rayon * (0.12 + 0.88 * np.random.default_rng(graine).uniform(0, 1, nombre * 2)[i] ** 3)
    return lisse(d1, t * 1.05, t * 0.45) * lisse(ou, 0.15, 0.6)


def norme(h):
    a, b = np.percentile(h, 0.2), np.percentile(h, 99.8)
    return np.clip((h - a) / (b - a), 0, 1)


# ---- pierre -----------------------------------------------------------------------------------------------------
def calcaire(n, graine=1):
    """Calcaire ivoire taillé à la main : lits à peine visibles, coups d'outil, trous de coquilles, fissures fines.
    Sans joints : ils viennent des blocs eux-mêmes."""
    dx, dy = tord(n, 0.025, 3, graine)
    lits = nuage(n, 2, 5, graine + 1, fy=9, decal=(dx, dy))
    grain = nuage(n, 24, 5, graine + 2, 0.62)
    large = nuage(n, 3, 5, graine + 3)
    # coups de ciseau : courts traits parallèles, effacés par plaques là où la pierre s'est usée
    biais = perlin(n, 46, 30, graine + 4, (0.35 * perlin(n, 3, graine=graine + 5) / 3, dx))
    outil = np.clip(biais, 0, 1) ** 1.5 * lisse(nuage(n, 4, 3, graine + 6), -0.08, 0.22)
    trous = piqures(n, 2200, graine + 7, 0.0068, lisse(nuage(n, 5, 4, graine + 9), 0.02, 0.24), (dx, dy))
    f = cretes(n, 3, 5, graine + 10, decal=(dx * 1.5, dy * 1.5))
    fissure = lisse(f, 0.905, 0.955) * lisse(nuage(n, 2, 3, graine + 11), 0.02, 0.24)
    eclat = lisse(nuage(n, 7, 5, graine + 12, 0.6), 0.16, 0.26)
    h = 0.55 * large + 0.30 * lits + 0.20 * grain - 0.16 * outil - 0.42 * trous - 0.55 * fissure - 0.22 * eclat
    h = norme(h)
    ton = 0.5 + 0.55 * nuage(n, 3, 6, graine + 13) + 0.35 * lits
    c = teinte((0.0, "#8c8777"), (0.35, "#b4ac99"), (0.62, "#d2cbb9"), (1.0, "#ebe6da"))(ton)
    # veines rousses et voiles gris : l'eau de mer a traversé la pierre
    c = pose(c, 0.38 * lisse(cretes(n, 4, 4, graine + 14, decal=(dx * 2, dy)), 0.82, 0.95), lineaire("#93744f"))
    c = pose(c, 0.34 * lisse(nuage(n, 5, 5, graine + 15), 0.06, 0.40), lineaire("#77807a"))
    c = c * (0.86 + 0.32 * grain[..., None] + 0.10 * outil[..., None])
    c = pose(c, 0.55 * trous, lineaire("#6b5e47"))
    c = pose(c, 0.80 * fissure, lineaire("#4a4132"))
    c = pose(c, 0.35 * eclat, lineaire("#efe8d6"))
    r = 0.80 + 0.10 * grain - 0.10 * lisse(large, 0.05, 0.5) + 0.12 * np.maximum(trous, fissure)
    return Carreau(c, h, 0.012, r, np.zeros((n, n)), 2.0, 1.4)


def dalle(n, graine=2):
    """Sol de pierre poli par huit siècles de bottes : lisse, creusé par endroits, rayures dans tous les sens."""
    dx, dy = tord(n, 0.03, 3, graine)
    large, moyen, grain = nuage(n, 2, 4, graine + 1), nuage(n, 7, 4, graine + 2), nuage(n, 40, 4, graine + 3, 0.6)
    raies = np.zeros((n, n))
    r = np.random.default_rng(graine)
    for k in range(5):
        a, b = int(r.integers(2, 9)), int(r.integers(60, 140))
        fx, fy = (a, b) if k % 2 else (b, a)
        raies = np.maximum(raies, lisse(np.abs(perlin(n, fx, fy, graine + 20 + k, (dx, dy))), 0.035, 0.0) * lisse(perlin(n, 5, graine=graine + 40 + k), 0.12, 0.45))
    use = lisse(nuage(n, 3, 4, graine + 4), -0.10, 0.25)                       # là où l'on marche
    trous = piqures(n, 1600, graine + 5, 0.0060, lisse(nuage(n, 6, 3, graine + 6), 0.05, 0.25), (dx, dy)) * (1 - 0.7 * use)
    fi = lisse(cretes(n, 3, 5, graine + 7, decal=(dx, dy)), 0.925, 0.965) * lisse(nuage(n, 2, 2, graine + 8), 0.05, 0.25)
    h = norme(0.6 * large + 0.35 * moyen * (1 - 0.6 * use) + 0.16 * grain * (1 - 0.75 * use) - 0.10 * raies - 0.4 * trous - 0.6 * fi)
    c = teinte((0.0, "#736e60"), (0.45, "#9b9483"), (0.75, "#b8b19f"), (1.0, "#d3cdbd"))(0.5 + 0.5 * moyen + 0.35 * large)
    c = pose(c, 0.30 * lisse(nuage(n, 4, 5, graine + 9), 0.05, 0.35), lineaire("#555b57"))
    c = c * (0.88 + 0.22 * grain[..., None]) * (1 + 0.10 * raies[..., None])
    c = pose(c, 0.50 * trous, lineaire("#574d3c"))
    c = pose(c, 0.75 * fi, lineaire("#39332a"))
    ru = 0.72 - 0.26 * use + 0.10 * grain + 0.12 * np.maximum(trous, fi) + 0.06 * raies
    return Carreau(c, h, 0.007, ru, np.zeros((n, n)), 2.0, 1.3)


def strate(n, graine=3):
    """Pierre feuilletée des ruines d'Aelyra : des lames qui se décalent, jamais tout à fait parallèles."""
    dx, dy = tord(n, 0.05, 2, graine, 5)
    y, x = np.mgrid[0:n, 0:n] / n
    p = (y + dy + 0.35 * perlin(n, 2, graine=graine + 1) / 12) * 14
    lame = np.floor(p)
    f = p - lame
    tir = np.random.default_rng(graine).uniform(0, 1, 14)[lame.astype(int) % 14]
    large, grain = nuage(n, 3, 5, graine + 2, fy=5), nuage(n, 30, 4, graine + 3, 0.6)
    rompu = lisse(nuage(n, 5, 4, graine + 4, fy=11), 0.10, 0.22)
    h = 0.45 * tir + 0.35 * f * (0.5 + tir) + 0.35 * large + 0.12 * grain - 0.35 * lisse(f, 0.12, 0.0) - 0.30 * rompu
    h = norme(h)
    c = teinte((0.0, "#4c4a41"), (0.4, "#7b725e"), (0.7, "#a39678"), (1.0, "#c6b996"))(0.15 + 0.6 * tir + 0.5 * large)
    c = c * (0.85 + 0.35 * grain[..., None])
    c = pose(c, 0.7 * lisse(f, 0.14, 0.0), lineaire("#2e2a23"))
    return Carreau(c, h, 0.030, 0.86 + 0.10 * grain, np.zeros((n, n)), 3.0, 1.2)


# ---- le Titan ------------------------------------------------------------------------------------------------------
def ecaille(n, graine=4):
    """Quatre plaques de la peau d'Oréa par image, une par quart : le même ivoire que sa tête sur l'image de référence.
    Le milieu est lisse et craquelé comme un cuir très vieux ; seuls les derniers siècles se lisent, en terrasses, près du bord.
    Au bord, la patine turquoise et la mousse ; tout au bout, la corne laisse passer l'ambre de la sève."""
    m = n // 2
    tout = {k: np.zeros((n, n) + ((3,) if k == "c" else ())) for k in ("c", "h", "r")}
    y, x = np.mgrid[0:m, 0:m]
    u, v = (x + 0.5) / m * 2 - 1, (y + 0.5) / m * 2 - 1
    for q in range(4):
        g = graine * 100 + q * 17
        r = np.random.default_rng(g)
        rho, phi = np.hypot(u, v), np.arctan2(v, u)                              # rayon 1 = bord de la plaque
        b1, b2, b3 = nuage(m, 3, 5, g + 1), nuage(m, 12, 4, g + 2, 0.6), nuage(m, 46, 3, g + 3, 0.6)
        dx, dy = tord(m, 0.035, 4, g + 7)
        # terrasses : quatre au plus, dans la moitié extérieure, larges et inégales, rompues par endroits
        s = rho + 0.030 * b1 + 0.014 * np.sin(phi * 6 + r.uniform(0, 6)) + 0.012 * b2
        bords = np.cumsum(np.concatenate([[r.uniform(0.46, 0.56)], r.uniform(0.09, 0.19, 5)]))
        k = np.searchsorted(bords, s.ravel()).reshape(s.shape)
        bas, haut = np.concatenate([[0.0], bords]), np.concatenate([bords, [bords[-1] + 0.4]])
        f = np.clip((s - bas[k]) / (haut[k] - bas[k]), 0, 1)
        efface = lisse(nuage(m, 4, 3, g + 9), -0.16, 0.14)                       # le temps a fondu une partie des marches
        marche = -k * 0.16 + (lisse(f, 0.80, 1.0) * 0.10 - lisse(f, 0.10, 0.0) * 0.05) * (k > 0)
        pas = lisse(f, 0.09, 0.0) * (k > 0) * efface
        # craquelures : un filet fin de vieille peau, plus serré vers le bord
        filet = np.maximum(lisse(aretes(m, semis(90, g + 11, 0.95), (dx * 1.4, dy * 1.4)), 0.0060, 0.0010) * lisse(nuage(m, 3, 4, g + 13), -0.12, 0.16),
                           0.6 * lisse(aretes(m, semis(420, g + 12, 0.95), (dx, dy)), 0.0030, 0.0006) * lisse(nuage(m, 5, 4, g + 14), 0.02, 0.24))
        # quelques vraies fentes : elles s'ouvrent en leur milieu et finissent en cheveu
        ouvre = lisse(nuage(m, 3, 4, g + 17), 0.02, 0.30)
        fente = lisse(aretes(m, semis(14, g + 4, 1.0), (dx * 2.6 + 0.012 * b2, dy * 2.6)), 0.0012 + 0.0052 * ouvre, 0.0006 + 0.0012 * ouvre) * lisse(ouvre, 0.0, 0.25)
        dome = 1 - rho.clip(0, 1) ** 2.6
        h = 0.62 * dome + marche * efface + 0.12 * b1 + 0.055 * b2 + 0.018 * b3 - 0.12 * filet - 0.42 * fente - 0.05 * pas
        ton = 0.62 + 0.42 * b1 + 0.14 * dome + 0.16 * b2 + 0.05 * (k % 2) * efface
        c = teinte((0.0, "#6d6a5d"), (0.25, "#99917f"), (0.5, "#c3baa6"), (0.75, "#dfd8c7"), (1.0, "#f2ede1"))(ton)
        c = pose(c, 0.34 * lisse(nuage(m, 4, 4, g + 15), 0.02, 0.36), lineaire("#a9a79d"))        # voile gris de vieille peau
        c = pose(c, 0.26 * lisse(b1 - 0.5 * b2, 0.02, 0.34), lineaire("#d2b9a4"))               # et un peu de rose
        nappe = lisse(nuage(m, 3, 5, g + 16, decal=(dx, dy)) + 0.22 * rho, 0.16, 0.42)
        vert = np.maximum(0.55 * nappe, 0.62 * pas * lisse(b2, -0.25, 0.25))
        c = pose(c, 0.86 * vert, teinte((0.0, "#1f5d59"), (0.55, "#4f9c92"), (1.0, "#a5d6c8"))(0.55 + 1.1 * b2))
        mousse = lisse(rho + 0.30 * b2 + 0.16 * b1, 0.90, 1.08)
        c = pose(c, 0.70 * mousse, teinte((0.0, "#2c3416"), (0.5, "#59662c"), (1.0, "#8a9448"))(0.5 + 1.2 * b3))
        c = c * (0.93 + 0.12 * b3[..., None])
        c = pose(c, 0.42 * filet, lineaire("#6f6552"))
        c = pose(c, 0.62 * fente, lineaire("#4a4436"))
        z = (slice(m * (q // 2), m * (q // 2) + m), slice(m * (q % 2), m * (q % 2) + m))
        tout["c"][z], tout["h"][z] = c, h
        tout["r"][z] = 0.46 + 0.12 * b2 + 0.22 * vert + 0.34 * mousse - 0.10 * dome * lisse(b1, -0.1, 0.3) + 0.20 * fente + 0.08 * filet
    return Carreau(tout["c"], norme(tout["h"]), 0.020, tout["r"], np.zeros((n, n)), 2.0, 1.5)


def os(n, graine=5):
    """Os vivant du Titan : fibres dans la longueur (vertical de l'image), pores, sutures, reflets de cire."""
    dx, dy = tord(n, 0.02, 3, graine)
    fibre = nuage(n, 26, 4, graine + 1, 0.6, fy=3, decal=(dx, dy))
    large, grain = nuage(n, 3, 5, graine + 2), nuage(n, 48, 3, graine + 3, 0.6)
    pores = piqures(n, 2600, graine + 4, 0.0058, lisse(nuage(n, 4, 5, graine + 5), 0.02, 0.26), (dx, dy), (1.0, 0.36))
    fil = lisse(cretes(n, 5, 4, graine + 6, fy=1, decal=(dx * 2, dy)), 0.90, 0.965) * lisse(nuage(n, 3, 3, graine + 7), 0.0, 0.22)
    h = norme(0.45 * fibre + 0.40 * large + 0.14 * grain - 0.55 * pores - 0.60 * fil)
    c = teinte((0.0, "#7e6e55"), (0.35, "#b8a789"), (0.65, "#dcd2ba"), (1.0, "#f3eee1"))(0.52 + 0.45 * large + 0.40 * fibre)
    c = pose(c, 0.40 * lisse(nuage(n, 4, 5, graine + 8, fy=2), 0.06, 0.40), lineaire("#8c7a55"))
    c = pose(c, 0.30 * lisse(nuage(n, 5, 4, graine + 9), 0.12, 0.45), lineaire("#6f8f80"))
    c = c * (0.90 + 0.24 * grain[..., None])
    c = pose(c, 0.60 * pores, lineaire("#5a4830"))
    c = pose(c, 0.85 * fil, lineaire("#3b2f1e"))
    return Carreau(c, h, 0.010, 0.50 + 0.18 * fibre + 0.10 * grain + 0.3 * np.maximum(pores, fil), np.zeros((n, n)), 2.0, 1.4)


# ---- métaux, bois, toile ----------------------------------------------------------------------------------------------
def cuivre(n, graine=6):
    """Cuivre battu : martelage, brun chaud sur les bosses, vert-de-gris dans les creux et sous les coulures."""
    d1, d2, i = cellules(n, semis(420, graine, 0.95))
    martel = lisse(d1, 0.040, 0.0)
    large, grain = nuage(n, 3, 5, graine + 1), nuage(n, 36, 4, graine + 2, 0.6)
    pluie = nuage(n, 15, 4, graine + 3, fy=2)
    h = norme(0.40 * (1 - martel) + 0.55 * large + 0.10 * grain)
    v = lisse(0.75 * large + 0.55 * pluie + 0.35 * grain + 0.30 * martel, -0.02, 0.34)
    c = teinte((0.0, "#3c2215"), (0.5, "#7b4527"), (1.0, "#c07f4c"))(0.5 + 0.55 * grain + 0.5 * large - 0.25 * martel)
    vert = teinte((0.0, "#1e4a42"), (0.5, "#3f7a6c"), (1.0, "#86b8a2"))(0.5 + 0.7 * grain + 0.35 * pluie)
    c = pose(c, 0.93 * v, vert)
    c = pose(c, 0.5 * lisse(nuage(n, 5, 4, graine + 5), 0.14, 0.42) * (1 - v), lineaire("#20140d"))
    return Carreau(c, h, 0.006, melange(0.34 + 0.16 * grain, 0.82, v), melange(0.95, 0.10, v), 1.0, 1.2)


def fer(n, graine=7):
    """Fer de marine : écailles de rouille superposées, métal noir dessous, sel dans les creux."""
    dx, dy = tord(n, 0.03, 4, graine)
    a, b, grain = nuage(n, 4, 6, graine + 1, 0.58, decal=(dx, dy)), nuage(n, 9, 5, graine + 2, 0.6), nuage(n, 44, 4, graine + 3, 0.62)
    p1, p2 = lisse(a, -0.02, 0.05), lisse(b + 0.4 * a, 0.10, 0.17)                # deux couches qui s'écaillent
    pique = lisse(grain, 0.20, 0.45)
    h = norme(0.42 * p1 + 0.34 * p2 + 0.22 * b + 0.20 * grain - 0.18 * pique)
    noir = teinte((0.0, "#17161a"), (1.0, "#3c3a3c"))(0.5 + grain)
    r1 = teinte((0.0, "#2c130b"), (0.5, "#5e2a14"), (1.0, "#8f4a20"))(0.5 + 0.8 * grain + 0.3 * b)
    r2 = teinte((0.0, "#4d2411"), (0.5, "#8a4a22"), (1.0, "#b8743a"))(0.5 + 0.8 * grain)
    c = pose(pose(noir, p1, r1), 0.85 * p2, r2)
    c = pose(c, 0.30 * lisse(nuage(n, 7, 6, graine + 6, 0.62) + 0.35 * grain, 0.20, 0.55), lineaire("#a9a08c"))      # sel
    return Carreau(c, h, 0.012, 0.62 + 0.26 * p1 + 0.08 * grain, melange(0.85, 0.12, p1), 1.0, 1.5)


def bois(n, graine=8):
    """Bois de pont : planches dans la longueur (vertical), fil creusé par le sel, nœuds."""
    k = 4
    y, x = np.mgrid[0:n, 0:n] / n
    pl = np.floor(x * k).astype(int)
    fx = x * k - pl
    r = np.random.default_rng(graine)
    dec = r.uniform(0, 1, k)[pl]
    noeuds = np.zeros((n, n))
    tx = np.zeros((n, n))
    for j in range(k):
        for _ in range(2):
            cx, cy = (j + r.uniform(0.25, 0.75)) / k, r.uniform(0, 1)
            ex, ey = x - cx, (y - cy + 0.5) % 1 - 0.5
            d = np.hypot(ex * 3.2, ey * 1.1)
            noeuds = np.maximum(noeuds, (pl == j) * lisse(d, 0.055, 0.03))
            tx += (pl == j) * np.exp(-(d / 0.09) ** 2) * np.sign(ex) * 0.018
    q = ((x + tx + 0.010 * nuage(n, 2, 3, graine + 1, fy=1)) * n).astype(int) % n
    lig = (((y + dec) % 1) * n).astype(int) % n
    fil = nuage(n, 70, 3, graine + 2, 0.6, fy=2)[lig, q]
    cerne = np.sin((nuage(n, 7, 3, graine + 3, fy=1)[lig, q] + 1.5 * noeuds) * 22) * 0.5 + 0.5
    grain = nuage(n, 60, 3, graine + 4, 0.6)
    joint = lisse(np.minimum(fx, 1 - fx), 0.030, 0.008)
    bout = np.abs((y - dec) % 1 - 0.5)
    joint = np.maximum(joint, lisse(0.5 - bout, 0.006, 0.0015))
    h = norme(0.35 * fil + 0.25 * cerne + 0.10 * grain + 0.10 * r.uniform(0, 1, k)[pl] - 1.1 * joint + 0.25 * noeuds)
    c = teinte((0.0, "#2c2016"), (0.4, "#5b442e"), (0.75, "#8a6d4c"), (1.0, "#b3997a"))(0.42 + 0.45 * fil + 0.22 * cerne + 0.18 * (dec - 0.5))
    c = pose(c, 0.34 * lisse(nuage(n, 4, 6, graine + 5, 0.62) + 0.25 * fil, 0.0, 0.5), lineaire("#8d8a80"))         # gris de mer
    c = pose(c, 0.7 * noeuds, lineaire("#2b1a10"))
    c = pose(c, 0.92 * joint, lineaire("#100c08"))
    return Carreau(c, h, 0.010, 0.74 + 0.14 * fil + 0.1 * joint, np.zeros((n, n)), 1.0, 1.3)


def laque(n, graine=16):
    """Laque rouge du Casque : treize couches, polie par endroits, écaillée jusqu'au fer, avec une coulure plus sombre sous chaque éclat."""
    dx, dy = tord(n, 0.03, 4, graine)
    large, moyen, grain = nuage(n, 3, 5, graine + 1), nuage(n, 12, 4, graine + 2, 0.6), nuage(n, 48, 3, graine + 3, 0.6)
    # éclats : des plaques à bords francs, groupées
    champ = nuage(n, 5, 5, graine + 4, 0.62, decal=(dx, dy))
    nu = lisse(champ, 0.215, 0.235)                                                # le fer
    couche = lisse(champ, 0.165, 0.180) * (1 - nu)                                 # l'apprêt noir autour
    d1, d2, _ = cellules(n, semis(260, graine + 5, 0.95), (dx, dy))
    filet = lisse(d2 - d1, 0.0085, 0.0015) * lisse(nuage(n, 4, 3, graine + 6), -0.05, 0.25) * (1 - nu)
    raies = lisse(np.abs(perlin(n, 5, 90, graine + 7, (dx, dy))), 0.030, 0.0) * lisse(perlin(n, 4, graine=graine + 8), 0.15, 0.45)
    h = norme(0.25 * large + 0.10 * moyen - 0.55 * nu - 0.22 * couche - 0.10 * filet - 0.05 * raies + 0.05 * grain * nu)
    c = teinte((0.0, "#3a0a0a"), (0.35, "#7c1712"), (0.65, "#a92418"), (1.0, "#cf4527"))(0.52 + 0.55 * large + 0.30 * moyen)
    c = pose(c, 0.55 * lisse(nuage(n, 6, 4, graine + 9, fy=2), 0.05, 0.35), lineaire("#4d0f0e"))
    c = pose(c, 0.55 * filet + 0.30 * raies, lineaire("#2a0807"))
    c = pose(c, couche, lineaire("#171210"))
    fer_ = teinte((0.0, "#2a211c"), (0.5, "#57483e"), (0.8, "#8a7a6c"), (1.0, "#b8a898"))(0.5 + 0.9 * moyen + 0.4 * grain)
    fer_ = pose(fer_, 0.75 * lisse(moyen + 0.4 * large, -0.05, 0.25), lineaire("#7a3a1b"))
    c = pose(c, nu, fer_)
    ru = 0.30 + 0.16 * moyen + 0.10 * lisse(large, 0.0, 0.4) + 0.12 * filet + 0.42 * nu + 0.40 * couche + 0.10 * raies
    return Carreau(c, h, 0.010, ru, 0.55 * nu, 1.0, 1.5)


def mousse(n, graine=15):
    """Mousse d'ancre : brins serrés, vert olive, dorée au bout. Elle ne pousse que là où la sève éclaire."""
    dx, dy = tord(n, 0.02, 5, graine)
    brins = np.maximum(np.clip(perlin(n, 60, 22, graine + 1, (dx, dy)), 0, 1), np.clip(perlin(n, 84, 34, graine + 2, (dy, dx)), 0, 1))
    large, moyen = nuage(n, 3, 4, graine + 3), nuage(n, 11, 4, graine + 4, 0.6)
    h = norme(0.8 * brins + 0.45 * moyen + 0.2 * large)
    c = teinte((0.0, "#141a0a"), (0.35, "#343f18"), (0.65, "#5f6d2b"), (0.88, "#8d9544"), (1.0, "#b9b063"))(0.22 + 0.62 * h + 0.35 * large)
    c = pose(c, 0.45 * lisse(nuage(n, 4, 4, graine + 5), 0.10, 0.36), lineaire("#2f6458"))
    return Carreau(c, h, 0.030, 0.90 - 0.10 * h, np.zeros((n, n)), 0.5, 1.6)


def toile(n, graine=9):
    """Toile indigo passée au sel : armure visible, plis pâlis."""
    y, x = np.mgrid[0:n, 0:n] / n
    k = 96
    a, b = np.sin(np.pi * x * k) ** 2, np.sin(np.pi * y * k) ** 2
    pair = (np.floor(x * k) + np.floor(y * k)) % 2
    trame = np.where(pair > 0, a, b)
    large, grain = nuage(n, 3, 5, graine + 1), nuage(n, 30, 4, graine + 2, 0.6)
    h = norme(0.55 * trame + 0.25 * large + 0.25 * grain)
    c = teinte((0.0, "#131a30"), (0.5, "#2b3a5e"), (1.0, "#5f7396"))(0.42 + 0.60 * large + 0.30 * grain + 0.10 * trame)
    c = pose(c, 0.16 * lisse(nuage(n, 5, 6, graine + 3, 0.62), 0.05, 0.55), lineaire("#8a8f94"))
    return Carreau(c, h, 0.004, 0.88 + 0.08 * grain, np.zeros((n, n)), 0.6, 1.0)


def garance(n, graine=12):
    """Toile rouge passée, réservée au Casque rouge : le joueur doit la remarquer parce qu'elle est seule."""
    t = toile(n, graine)
    g = np.log(t.couleur @ np.array([0.2126, 0.7152, 0.0722]) + 1e-4)
    t.couleur = teinte((0.0, "#2c0a09"), (0.5, "#6f1812"), (1.0, "#a5402c"))(np.clip(0.5 + 0.13 * (g - g.mean()) / g.std(), 0, 1))
    return t


def craie(n, graine=13):
    """Le mur du réfectoire : une croix par oublié. La dernière colonne rapetisse pour que ça tienne."""
    from PIL import Image, ImageDraw
    r = np.random.default_rng(graine)
    k = 2
    im = Image.new("L", (n * k, n * k), 0)
    t = ImageDraw.Draw(im)
    colonnes, y0, y1 = 11, 0.07, 0.94

    def croix(x, y, e):
        for s in (1, -1):
            a, b = r.normal(0, 0.10 * e, 2)
            p = [((x - e / 2 + a) * n * k, (y - s * e / 2 + b) * n * k), ((x + r.normal(0, 0.05 * e)) * n * k, (y + r.normal(0, 0.05 * e)) * n * k), ((x + e / 2 - b) * n * k, (y + s * e / 2 + a) * n * k)]
            t.line(p, fill=int(r.uniform(170, 255)), width=max(1, int(e * n * k * 0.085)), joint="curve")
    for c in range(colonnes):
        x = 0.07 + c * 0.079
        dernier = c == colonnes - 1
        y, e = y0, 0.040
        while y < y1:
            croix(x + r.normal(0, 0.004), y + r.normal(0, 0.004), e)
            y += e * 1.36
            if dernier:
                e = max(0.0075, e * 0.955)
    c = np.asarray(im.resize((n, n), Image.LANCZOS)).astype(float) / 255
    grain, large = nuage(n, 48, 4, graine, 0.65), nuage(n, 3, 5, graine + 1)
    c = c * lisse(grain, -0.22, 0.10)                       # la craie n'accroche que les bosses
    efface = lisse(nuage(n, 4, 4, graine + 2), 0.10, 0.35)
    fond = teinte((0.0, "#2c3336"), (0.6, "#454d4e"), (1.0, "#6a6f6a"))(0.5 + 0.6 * large + 0.35 * grain)
    fond = pose(fond, 0.22 * efface, lineaire("#a7aaa2"))
    co = pose(fond, 0.92 * c * (1 - 0.5 * efface), lineaire("#ece8dc"))
    h = norme(0.5 * large + 0.35 * grain + 0.25 * c)
    return Carreau(co, h, 0.004, 0.90 + 0.06 * grain, np.zeros((n, n)), 3.4, 1.0)


ECRITS = {"ecriteau": "Pas de souvenirs\nà table.", "barreau": "Attention, il manque\nle quarantième."}


def ecrits(n, graine=14):
    """Les deux phrases gravées du donjon, sur bois : l'écriteau du réfectoire en haut, le barreau de l'échelle en bas."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("L", (n, n), 0)
    t = ImageDraw.Draw(im)
    for i, texte in enumerate(ECRITS.values()):
        f = ImageFont.load_default(size=int(n * 0.105))
        a = t.multiline_textbbox((0, 0), texte, font=f, align="center", spacing=n * 0.02)
        t.multiline_text((n / 2 - (a[2] + a[0]) / 2, n * (0.25 + 0.5 * i) - (a[3] + a[1]) / 2), texte, fill=255, font=f, align="center", spacing=n * 0.02)
    g = np.asarray(im).astype(float) / 255
    dx, dy = tord(n, 0.004, 16, graine)                    # la main tremble un peu
    y, x = np.mgrid[0:n, 0:n]
    g = flou(g[np.clip((y + dy * n).astype(int), 0, n - 1), np.clip((x + dx * n).astype(int), 0, n - 1)], 0.8)
    fil, large = nuage(n, 4, 4, graine + 1, 0.6, fy=70), nuage(n, 3, 4, graine + 2)
    c = teinte((0.0, "#4a3522"), (0.5, "#7d6142"), (1.0, "#b09470"))(0.5 + 0.5 * fil + 0.3 * large)
    c = pose(c, 0.88 * g, lineaire("#1d130b"))
    return Carreau(c, norme(0.3 * fil + 0.2 * large - 0.9 * g), 0.010, 0.75 + 0.1 * fil, np.zeros((n, n)), 1.0, 1.0)


def masques(n, graine=10):
    """Une seule image de bruits, lue par la matière maîtresse en coordonnées du monde : grandes taches, cellules, coulures, grain."""
    d1, d2, _ = cellules(n, semis(64, graine, 0.95), tord(n, 0.03, 4, graine))
    k = lambda h: norme(h)
    return np.dstack([k(nuage(n, 3, 6, graine + 1)), k(d2 - d1), k(nuage(n, 24, 5, graine + 2, fy=2)), k(nuage(n, 32, 4, graine + 3, 0.62))])


MATIERES = {"Calcaire": calcaire, "Dalle": dalle, "Strate": strate, "Ecaille": ecaille, "Os": os, "Cuivre": cuivre, "Fer": fer, "Bois": bois, "Toile": toile, "Garance": garance, "Mousse": mousse, "Laque": laque, "Craie": craie, "Ecrits": ecrits}
TAILLES = {"Calcaire": 2048, "Dalle": 2048, "Strate": 1024, "Ecaille": 2048, "Os": 2048, "Cuivre": 1024, "Fer": 1024, "Bois": 1024, "Toile": 512, "Garance": 512, "Mousse": 512, "Laque": 1024, "Craie": 1024, "Ecrits": 512}
TUILE_M = {"Calcaire": 2.0, "Dalle": 2.0, "Strate": 3.0, "Ecaille": 2.0, "Os": 2.0, "Cuivre": 1.0, "Fer": 1.0, "Bois": 1.0, "Toile": 0.6, "Garance": 0.6, "Mousse": 0.5, "Laque": 1.0, "Craie": 3.4, "Ecrits": 1.0}


def ecris(dossier, noms=None, reduit=1):
    """Écrit les PNG et rend la liste des fichiers. `reduit` divise la définition pour les essais."""
    from PIL import Image
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    faits = []
    for nom in noms or list(MATIERES):
        for genre, im in MATIERES[nom](TAILLES[nom] // reduit).images().items():
            f = d / f"T_Donjon_{nom}_{genre}.png"
            Image.fromarray(im).save(f, compress_level=6)
            faits.append(f)
    if noms is None:
        f = d / "T_Donjon_Masques.png"
        Image.fromarray((masques(1024 // reduit) * 255 + 0.5).astype(np.uint8)).save(f, compress_level=6)
        faits.append(f)
    return faits
