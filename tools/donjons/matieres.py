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


# ---- traits communs ------------------------------------------------------------------------------------------------
def oblique(n, f, g, graine, octaves=2, sens=1):
    """Bruit étiré le long d'une oblique, toujours raccordé : f traits en travers, g dans la longueur."""
    y, x = np.mgrid[0:n, 0:n]
    b = nuage(n, g, octaves, graine, 0.55, fy=f)
    return b[(x + sens * y) % n, (x - sens * y) % n]


def raies(n, nombre, graine, long=(0.02, 0.22), large=1.0, ou=None):
    """Rayures : des traits fins, presque droits, chacun avec sa force. Rien d'autre ne dit mieux qu'une surface a servi."""
    from PIL import Image, ImageDraw
    r = np.random.default_rng([graine, nombre])
    im = Image.new("L", (n, n), 0)
    t = ImageDraw.Draw(im)
    for _ in range(nombre):
        p, a = r.uniform(0, 1, 2), r.uniform(0, np.pi)
        l, c = np.exp(r.uniform(*np.log(long))), r.normal(0, 0.10)
        s = np.linspace(-0.5, 0.5, 5)[:, None] * l
        q = p + s * (np.cos(a), np.sin(a)) + (s ** 2) * c / max(l, 1e-6) * (-np.sin(a), np.cos(a))
        f, e = int(255 * r.uniform(0.25, 1) ** 1.5), max(1, int(round(large * n / 1024 * r.choice([1, 1, 1, 2]))))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                z = (q + (dx, dy)) * n
                if z.max(0).min() >= 0 and z.min(0).max() <= n:
                    t.line([tuple(v) for v in z], fill=f, width=e)
    g = flou(np.asarray(im).astype(float) / 255, 0.55)
    return g if ou is None else g * ou


def fossiles(n, nombre, graine, rayon):
    """Coquilles et anneaux pris dans la pierre : un cercle fin, ouvert, de taille et de tour différents à chaque fois."""
    p = semis(nombre, graine, 1.0)
    d, _, i = cellules(n, p)
    r = np.random.default_rng([graine, 5])
    k = len(p)
    ray, a0 = rayon * r.uniform(0.25, 1.0, k) ** 1.6, r.uniform(0, 6.28, k)
    y, x = np.mgrid[0:n, 0:n]
    dx, dy = ((x + 0.5) / n - p[i, 0] + 0.5) % 1 - 0.5, ((y + 0.5) / n - p[i, 1] + 0.5) % 1 - 0.5
    an = np.cos(np.arctan2(dy, dx) - a0[i])
    anneau = np.exp(-((d - ray[i]) / (0.16 * ray[i] + 0.0006)) ** 2) * lisse(an, -0.75, -0.2)
    coeur = np.exp(-((d - 0.45 * ray[i]) / (0.12 * ray[i] + 0.0005)) ** 2) * lisse(-an, -0.6, 0.1)
    return np.maximum(anneau, 0.7 * coeur) * (r.random(k) < 0.6)[i]


def fissures(n, nombre, graine, large, ou, decal=None):
    """Fissures fines : le bord de grandes cellules, tordu, présent par endroits seulement."""
    return lisse(aretes(n, semis(nombre, graine, 1.0), decal), large, large * 0.35) * ou


# ---- pierre -----------------------------------------------------------------------------------------------------
def calcaire(n, graine=1):
    """Calcaire taillé à la main : coups de ciseau en biais, lits fins, coquilles prises dans la pierre, trous et cheveux de fissure.
    Aucun nuage : les grandes taches viennent de l'eau, de la suie et des arêtes, que la matière maîtresse pose au bon endroit."""
    dx, dy = tord(n, 0.020, 4, graine)
    grain, sable = nuage(n, 60, 4, graine + 2, 0.72), nuage(n, 230, 2, graine + 3, 0.7)
    lits = nuage(n, 3, 3, graine + 1, fy=70, decal=(dx * 0.4, dy * 0.4))
    zone = nuage(n, 3, 3, graine + 6)
    c1, c2 = oblique(n, 104, 9, graine + 4), oblique(n, 88, 8, graine + 5, sens=-1)
    outil = np.where(zone > 0, lisse(c1, -0.05, 0.42), lisse(c2, -0.05, 0.42)) * lisse(np.abs(zone), 0.015, 0.09) * lisse(nuage(n, 5, 3, graine + 8), -0.04, 0.24)
    trous = np.maximum(piqures(n, 3000, graine + 7, 0.0032, lisse(nuage(n, 5, 4, graine + 9), 0.06, 0.30), (dx, dy)), piqures(n, 220, graine + 17, 0.0090, lisse(nuage(n, 4, 4, graine + 19), 0.12, 0.30), (dx, dy)))
    fos = fossiles(n, 620, graine + 10, 0.0070) * lisse(nuage(n, 5, 3, graine + 11), 0.06, 0.26)
    fi = lisse(cretes(n, 5, 4, graine + 12, decal=(dx * 2.2, dy * 2.2)), 0.972, 0.990) * lisse(nuage(n, 4, 3, graine + 13), 0.02, 0.20)      # des cheveux, qui naissent et meurent ; les vraies fentes sont dans le maillage
    champ = nuage(n, 9, 5, graine + 14, 0.62)
    eclat = lisse(champ, 0.205, 0.222)                      # la peau de la pierre a sauté : bord franc, dessous grenu
    h = 0.30 * nuage(n, 4, 4, graine + 15) + 0.12 * lits + 0.13 * grain + 0.055 * sable - 0.11 * outil - 0.50 * trous + 0.09 * fos - 0.42 * fi - 0.24 * eclat + 0.12 * eclat * grain
    h = norme(h)
    ton = 0.52 + 0.20 * grain + 0.15 * sable + 0.13 * lits + 0.16 * nuage(n, 2, 4, graine + 16) - 0.05 * outil
    c = teinte((0.0, "#6f6a5c"), (0.30, "#989180"), (0.60, "#beb6a2"), (0.85, "#d8d0bd"), (1.0, "#ece6d8"))(np.clip(ton, 0, 1))
    c = pose(c, 0.22 * lisse(cretes(n, 5, 4, graine + 18, decal=(dx * 2, dy)), 0.86, 0.96), lineaire("#8b6a44"))
    c = pose(c, 0.28 * fos, lineaire("#e6decb"))
    c = pose(c, 0.42 * eclat, lineaire("#ddd5c1"))
    c = pose(c, 0.60 * trous, lineaire("#5a4f3c"))
    c = pose(c, 0.80 * fi, lineaire("#3b3326"))
    ru = 0.80 + 0.10 * grain - 0.05 * outil + 0.12 * np.maximum(trous, fi) + 0.05 * eclat
    return Carreau(c, h, 0.0085, ru, np.zeros((n, n)), 2.0, 1.5)


def dalle(n, graine=2):
    """Sol poli par huit siècles de bottes : grain serré, coquilles tranchées à plat, rayures par centaines, éclats et trous."""
    dx, dy = tord(n, 0.022, 4, graine)
    grain, sable = nuage(n, 70, 4, graine + 3, 0.7), nuage(n, 240, 2, graine + 4, 0.7)
    use = lisse(nuage(n, 3, 4, graine + 5), -0.12, 0.22)                       # là où l'on marche, la pierre brille
    ra = np.maximum(raies(n, 1500, graine + 6), 0.7 * raies(n, 260, graine + 7, (0.10, 0.6), 1.3))
    trous = piqures(n, 2600, graine + 8, 0.0046, lisse(nuage(n, 6, 3, graine + 9), 0.0, 0.24), (dx, dy)) * (1 - 0.6 * use)
    fos = fossiles(n, 1500, graine + 10, 0.0095)
    fi = fissures(n, 9, graine + 11, 0.0012, lisse(nuage(n, 2, 3, graine + 12), 0.02, 0.18), (dx * 1.8, dy * 1.8))
    eclat = lisse(nuage(n, 10, 5, graine + 13, 0.62), 0.225, 0.240)
    h = norme(0.34 * nuage(n, 3, 4, graine + 14) + 0.12 * grain * (1.1 - use) + 0.05 * sable * (1.1 - use) - 0.10 * ra - 0.50 * trous - 0.60 * fi - 0.26 * eclat)
    c = teinte((0.0, "#57534a"), (0.30, "#7e786a"), (0.60, "#a29a88"), (0.85, "#bdb5a2"), (1.0, "#d6cfbe"))(np.clip(0.50 + 0.19 * grain + 0.14 * sable + 0.16 * nuage(n, 2, 4, graine + 15) + 0.07 * use, 0, 1))
    c = pose(c, 0.50 * fos, lineaire("#cfc7b4"))
    c = pose(c, 0.22 * ra, lineaire("#ded7c6"))
    c = pose(c, 0.34 * eclat, lineaire("#8f8775"))
    c = pose(c, 0.74 * trous, lineaire("#3e3629"))
    c = pose(c, 0.86 * fi, lineaire("#282219"))
    ru = 0.66 - 0.30 * use + 0.10 * grain + 0.16 * np.maximum(trous, fi) + 0.10 * ra + 0.18 * eclat
    return Carreau(c, h, 0.0050, ru, np.zeros((n, n)), 2.0, 1.4)


def ardoise(n, graine=19):
    """Ardoise fendue d'un seul bloc : le clivage laisse des marches d'un demi-millimètre, jamais un joint. Le fond des textes gravés."""
    dx, dy = tord(n, 0.05, 2, graine)
    relief = nuage(n, 1, 6, graine + 1, 0.52, fy=2, decal=(dx, dy))
    p = relief * 6
    marche = np.floor(p) + lisse(p - np.floor(p), 0.90, 1.0)
    bord = lisse(p - np.floor(p), 0.80, 0.97) * (1 - lisse(p - np.floor(p), 0.97, 1.0))
    grain, fil = nuage(n, 90, 4, graine + 2, 0.7), nuage(n, 60, 3, graine + 3, 0.6, fy=6)
    ra = raies(n, 420, graine + 4, (0.02, 0.18))
    h = norme(0.070 * marche + 0.035 * grain + 0.03 * fil - 0.045 * ra)
    c = teinte((0.0, "#14191b"), (0.35, "#262e30"), (0.65, "#3a4543"), (1.0, "#5d6a63"))(np.clip(0.42 + 0.06 * (marche - marche.mean()) + 0.22 * grain + 0.22 * fil, 0, 1))
    c = pose(c, 0.20 * bord, lineaire("#5f6b64"))
    c = pose(c, 0.38 * ra, lineaire("#7d877f"))
    c = pose(c, 0.14 * lisse(nuage(n, 5, 5, graine + 5, 0.62), 0.14, 0.34), lineaire("#4d4536"))        # une trace de rouille dans un feuillet
    return Carreau(c, h, 0.0060, 0.52 + 0.16 * grain + 0.12 * bord + 0.12 * ra, np.zeros((n, n)), 1.0, 1.3)


def strate(n, graine=3):
    """Pierre feuilletée des ruines d'Aelyra : des bancs d'épaisseurs inégales, eux-mêmes faits de feuillets. Chaque banc avance ou recule, et se casse par morceaux."""
    r = np.random.default_rng(graine)
    dx, dy = tord(n, 0.050, 2, graine, 5)
    ex, ey = tord(n, 0.006, 14, graine + 9, 3)
    y, x = np.mgrid[0:n, 0:n] / n
    yy = (y + dy + ey) % 1.0
    ep = r.gamma(2.2, 1.0, 17) + 0.35
    bord = np.concatenate([[0], np.cumsum(ep)]) / ep.sum()
    k = np.clip(np.searchsorted(bord, yy.ravel(), side="right") - 1, 0, len(ep) - 1).reshape(yy.shape)
    bas, haut = bord[k], bord[k + 1]
    f = (yy - bas) / (haut - bas)
    au_bord = np.minimum(yy - bas, haut - yy)                                   # distance au joint, en part d'image
    tir, tir2 = r.uniform(0, 1, len(ep))[k], r.uniform(0, 1, len(ep))[k]
    # les cassures en travers : chaque banc a les siennes
    pas = 2 + np.floor(3 * r.uniform(0, 1, len(ep))).astype(int)[k]
    u = ((x + ex + tir2) * pas + 0.22 * nuage(n, 6, 3, graine + 6)) % 1.0
    morceau = np.floor((x + ex + tir2) * pas + 0.22 * nuage(n, 6, 3, graine + 6)).astype(int) % pas
    avance = np.random.default_rng(graine + 7).uniform(0, 1, (len(ep), 8))[k, morceau]
    joint = lisse(np.minimum(u, 1 - u) / pas, 0.0042, 0.0010)
    large, moyen, grain, fin = nuage(n, 3, 5, graine + 2, fy=4), nuage(n, 11, 4, graine + 8, 0.6, fy=22), nuage(n, 46, 4, graine + 3, 0.62), nuage(n, 190, 2, graine + 4, 0.7)
    feuillet = nuage(n, 3, 4, graine + 5, 0.66, fy=74, decal=(dx, dy + ey))      # les feuillets dans le banc
    creux = lisse(au_bord, 0.0052, 0.0008)
    mange = lisse(nuage(n, 8, 5, graine + 11), 0.10, 0.30) * lisse(au_bord, 0.016, 0.0)
    h = norme(0.42 * tir + 0.30 * avance + 0.16 * f + 0.24 * large + 0.13 * moyen + 0.11 * feuillet + 0.06 * grain + 0.02 * fin - 0.40 * creux - 0.30 * joint - 0.24 * mange)
    c = teinte((0.0, "#57564f"), (0.30, "#78756a"), (0.55, "#9a937f"), (0.80, "#b9ae94"), (1.0, "#cdc4ac"))(np.clip(0.30 + 0.34 * tir + 0.14 * avance + 0.42 * large + 0.20 * moyen + 0.16 * feuillet, 0, 1))
    c = pose(c, 0.42 * lisse(nuage(n, 4, 5, graine + 12, fy=9), 0.06, 0.34) * (tir2 > 0.45), lineaire("#8f6a42"))        # un banc ferrugineux sur deux
    c = pose(c, 0.30 * lisse(nuage(n, 5, 4, graine + 13, fy=3), 0.10, 0.36), lineaire("#4f5b58"))
    c = c * (0.90 + 0.26 * grain + 0.10 * fin)[..., None]
    c = pose(c, 0.74 * np.maximum(creux, joint) + 0.30 * mange, lineaire("#2b2822"))
    return Carreau(c, h, 0.034, 0.84 + 0.10 * grain + 0.06 * creux, np.zeros((n, n)), 3.0, 1.2)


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
        # des fentes de cheveu ; les grandes, qu'on reconnaîtrait d'une plaque à l'autre, sont dans le maillage
        ouvre = lisse(nuage(m, 3, 4, g + 17), 0.02, 0.30)
        fente = lisse(aretes(m, semis(14, g + 4, 1.0), (dx * 2.6 + 0.012 * b2, dy * 2.6)), 0.0012 + 0.0014 * ouvre, 0.0005 + 0.0006 * ouvre) * lisse(ouvre, 0.0, 0.25)
        dome = 1 - rho.clip(0, 1) ** 2.6
        h = 0.62 * dome + marche * efface + 0.12 * b1 + 0.055 * b2 + 0.018 * b3 - 0.10 * filet - 0.10 * fente - 0.05 * pas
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
        c = pose(c, 0.40 * fente, lineaire("#5d5544"))
        z = (slice(m * (q // 2), m * (q // 2) + m), slice(m * (q % 2), m * (q % 2) + m))
        tout["c"][z], tout["h"][z] = c, h
        tout["r"][z] = 0.46 + 0.12 * b2 + 0.22 * vert + 0.34 * mousse - 0.10 * dome * lisse(b1, -0.1, 0.3) + 0.20 * fente + 0.08 * filet
    return Carreau(tout["c"], norme(tout["h"]), 0.020, tout["r"], np.zeros((n, n)), 2.0, 1.5)


def os(n, graine=5):
    """Os du Titan : une peau d'ivoire cireuse, à peine fibreuse dans sa longueur (vertical de l'image), craquelée en mailles allongées.
    Aucune plaque sautée ni grande tache ici : à deux mètres de répétition, l'oeil les compte. Elles sont dans le maillage, comme les fentes et les trous."""
    dx, dy = tord(n, 0.016, 3, graine)
    fibre, fin = nuage(n, 26, 3, graine + 1, 0.6, fy=4, decal=(dx, dy)), nuage(n, 150, 2, graine + 2, 0.6, fy=34, decal=(dx, dy))      # trop longues, ces fibres font du bois
    grain, large = nuage(n, 90, 3, graine + 3, 0.65), nuage(n, 2, 4, graine + 4)
    pores = piqures(n, 6000, graine + 5, 0.0016, lisse(nuage(n, 5, 5, graine + 6), 0.06, 0.34), (dx, dy), (1.0, 0.42))
    trous = piqures(n, 90, graine + 15, 0.0062, lisse(nuage(n, 3, 3, graine + 16), 0.0, 0.2), (dx, dy), (1.0, 0.6))                # là passaient les vaisseaux
    maille_ = lisse(aretes(n, semis(260, graine + 14, 1.0) * (1.0, 1.0), (dx * 1.4 + 0.012 * nuage(n, 20, 2, graine + 17), dy * 1.4)), 0.0011, 0.0003) * lisse(nuage(n, 4, 4, graine + 18, fy=2), -0.02, 0.18)
    h = norme(0.050 * fibre + 0.034 * fin + 0.26 * large + 0.065 * grain - 0.12 * pores - 0.34 * trous - 0.16 * maille_)
    strie = lisse(cretes(n, 40, 3, graine + 21, fy=14, decal=(dx, dy)), 0.84, 0.97) * lisse(nuage(n, 6, 4, graine + 22), 0.0, 0.30)      # de fines rayures dans la longueur, prises de crasse
    c = teinte((0.0, "#877a63"), (0.30, "#aca189"), (0.60, "#c8bfaa"), (0.85, "#dad4c5"), (1.0, "#ece8de"))(np.clip(0.55 + 0.05 * fibre + 0.05 * fin + 0.40 * large + 0.28 * grain, 0, 1))
    c = pose(c, 0.12 * strie, lineaire("#7d6d50"))
    c = pose(c, 0.13 * lisse(nuage(n, 7, 5, graine + 10, fy=3), 0.02, 0.36), lineaire("#a88c5c"))                                 # la moelle a teinté l'os
    c = pose(c, 0.55 * pores, lineaire("#8a7248"))
    c = pose(c, 0.46 * maille_, lineaire("#7d663f"))
    c = pose(c, 0.80 * trous, lineaire("#2e2213"))
    return Carreau(c, h, 0.0070, 0.34 + 0.05 * fibre + 0.10 * grain + 0.30 * np.maximum(pores, maille_), np.zeros((n, n)), 2.0, 1.5)


# ---- métaux, bois, laque ----------------------------------------------------------------------------------------------
def cuivre(n, graine=6):
    """Cuivre battu : chaque coup de marteau laisse une facette. Le vert-de-gris ne prend que dans les creux du martelage ; le reste vient de la patine."""
    d1, d2, i = cellules(n, semis(980, graine, 0.95))
    coup = np.clip(d1 / 0.030, 0, 1) ** 2                    # cuvette
    crete = lisse(d2 - d1, 0.0060, 0.0)
    val = np.random.default_rng(graine).uniform(-1, 1, 980 * 2)[i]
    grain, fin = nuage(n, 60, 4, graine + 1, 0.68), nuage(n, 200, 2, graine + 2, 0.7)
    ra = raies(n, 700, graine + 3)
    v = lisse(0.16 * crete + 0.95 * nuage(n, 4, 6, graine + 5, 0.62) + 0.26 * grain + 0.10 * fin, 0.27, 0.40)
    h = norme(0.40 * coup + 0.10 * val + 0.07 * grain + 0.04 * fin - 0.05 * ra + 0.10 * v)
    c = teinte((0.0, "#331c10"), (0.30, "#663d24"), (0.60, "#96623f"), (0.85, "#be8759"), (1.0, "#ddae84"))(np.clip(0.44 + 0.09 * val + 0.24 * grain + 0.16 * fin + 0.14 * nuage(n, 3, 4, graine + 4), 0, 1))
    c = pose(c, 0.40 * ra, lineaire("#d79a66"))
    vert = teinte((0.0, "#1b423b"), (0.5, "#3c7668"), (1.0, "#7fb29b"))(np.clip(0.5 + 0.7 * grain + 0.4 * fin, 0, 1))
    c = pose(c, 0.80 * v, vert)
    return Carreau(c, h, 0.0036, melange(0.43 + 0.16 * grain + 0.06 * np.abs(val), 0.86, v), melange(0.96, 0.12, v), 1.0, 1.3)


def fer(n, graine=7):
    """Fer forgé : noir bleuté, facettes larges, calamine qui saute, piqûres de rouille. La rouille en plaques vient des creux et des arêtes, pas d'ici."""
    d1, d2, i = cellules(n, semis(260, graine, 0.95))
    val = np.random.default_rng(graine).uniform(-1, 1, 260 * 2)[i]
    coup = np.clip(d1 / 0.055, 0, 1) ** 2
    grain, fin = nuage(n, 60, 4, graine + 1, 0.70), nuage(n, 210, 2, graine + 2, 0.7)
    calamine = lisse(nuage(n, 7, 6, graine + 3, 0.66), 0.075, 0.100)
    pique = piqures(n, 5200, graine + 4, 0.0060, lisse(nuage(n, 5, 4, graine + 5), -0.10, 0.22))
    ra = raies(n, 420, graine + 6)
    h = norme(0.34 * coup + 0.06 * val + 0.10 * grain + 0.05 * fin + 0.10 * calamine - 0.42 * pique - 0.05 * ra)
    c = teinte((0.0, "#0f0f12"), (0.35, "#232326"), (0.70, "#3d3b3c"), (1.0, "#656060"))(np.clip(0.42 + 0.10 * val + 0.24 * grain + 0.18 * fin + 0.10 * calamine, 0, 1))
    roux = teinte((0.0, "#24100a"), (0.5, "#4a2415"), (1.0, "#7a4323"))(np.clip(0.5 + 0.8 * grain + 0.5 * fin, 0, 1))
    rouille = np.maximum(0.80 * lisse(pique, 0.05, 0.6), 0.36 * lisse(nuage(n, 11, 5, graine + 7, 0.68) + 0.3 * grain, 0.22, 0.60))
    c = pose(c, rouille, roux)
    c = pose(c, 0.45 * ra * (1 - rouille), lineaire("#8d8783"))
    return Carreau(c, h, 0.0070, melange(0.44 + 0.16 * grain, 0.88, rouille), melange(0.92, 0.10, rouille), 1.0, 1.5)


def bois(n, graine=8):
    """Bois de mer, sans aucun joint : les planches sont modelées. Les cernes se serrent près de l'écorce et s'ouvrent en flammes sur la dosse, aucun n'a la force du voisin ;
    pores, nœuds, gerces ; le sel a creusé le bois tendre, argenté les crêtes et laissé du tanin noir par traînées."""
    y, x = np.mgrid[0:n, 0:n] / n
    r = np.random.default_rng(graine)
    tours = 62                                              # cernes d'un bord à l'autre ; l'intervalle va de 9 à 50 mm sur un mètre
    phase = tours * x + sum(tours * a / (2 * np.pi * k) * np.sin(2 * np.pi * (k * x + b)) for k, a, b in ((1, 0.46, 0.1), (2, 0.24, 0.63), (3, 0.14, 0.27)))
    phase = phase + 3.4 * nuage(n, 2, 3, graine + 1, 0.45, fy=1) + 0.60 * nuage(n, 7, 2, graine + 11, fy=2)
    noeud, coeur = np.zeros((n, n)), np.zeros((n, n))
    for _ in range(2):
        cx, cy, t = r.uniform(0, 1), r.uniform(0, 1), r.uniform(0.45, 0.85)
        ex, ey = (x - cx + 0.5) % 1 - 0.5, (y - cy + 0.5) % 1 - 0.5
        d = np.hypot(ex * 2.4, ey) / t
        phase = phase + 2.6 * np.exp(-(d / 0.085) ** 2) * np.sign(ex) * (1 - np.exp(-(np.abs(ex) / 0.010) ** 2))
        noeud, coeur = np.maximum(noeud, lisse(d, 0.050, 0.032)), np.maximum(coeur, lisse(d, 0.020, 0.008))
        phase = np.where(d < 0.050, 90 * d, phase)
    f, rang = phase % 1, np.floor(phase).astype(int) % tours
    force, debut = r.uniform(0.25, 1.0, tours)[rang], r.uniform(0.25, 0.70, tours)[rang]
    cerne = force * lisse(f, debut, 0.94) * (1 - lisse(f, 0.95, 1.0))            # le bois d'été fonce doucement, puis s'arrête net
    fibre, fin = nuage(n, 110, 3, graine + 2, 0.66, fy=3), nuage(n, 250, 1, graine + 3, fy=8)
    grain = nuage(n, 90, 3, graine + 4, 0.65)
    pore = lisse(nuage(n, 300, 1, graine + 12, fy=26), 0.30, 0.50) * (1 - 0.8 * lisse(cerne, 0.1, 0.5))
    gerce = lisse(cretes(n, 16, 3, graine + 5, fy=1), 0.940, 0.985) * lisse(nuage(n, 6, 3, graine + 6, fy=2), 0.0, 0.18)
    ra = raies(n, 90, graine + 7, (0.02, 0.10), 1.2)
    h = norme(0.30 * cerne + 0.22 * fibre + 0.12 * fin + 0.07 * grain - 0.22 * pore - 0.85 * gerce + 0.16 * noeud - 0.30 * coeur - 0.10 * ra)
    ton = 0.58 - 0.30 * cerne + 0.28 * fibre + 0.16 * fin + 0.20 * nuage(n, 4, 3, graine + 8, fy=1) - 0.15 * pore
    c = teinte((0.0, "#150e09"), (0.30, "#35241a"), (0.60, "#5f4734"), (0.85, "#87705a"), (1.0, "#ac9780"))(np.clip(ton, 0, 1))
    c = pose(c, (0.12 + 0.42 * lisse(h, 0.35, 0.90)) * lisse(nuage(n, 5, 4, graine + 9, fy=1), -0.10, 0.34), lineaire("#85827a"))      # argenté par le sel, en longues traînées
    c = pose(c, 0.55 * lisse(nuage(n, 6, 4, graine + 10, fy=1), 0.10, 0.34), lineaire("#1d130c"))     # le tanin remonté par l'eau
    c = pose(c, 0.62 * noeud, lineaire("#2c1b10"))
    c = pose(c, 0.80 * coeur, lineaire("#120a05"))
    c = pose(c, 0.92 * gerce, lineaire("#0c0805"))
    c = pose(c, 0.30 * ra, lineaire("#a08a70"))
    return Carreau(c, h, 0.0060, 0.74 + 0.12 * fibre + 0.10 * gerce, np.zeros((n, n)), 1.0, 1.4)


def laque(n, graine=16):
    """Laque rouge du Casque : treize couches tendues, un peu de peau d'orange, des cheveux de craquelure, des frottements.
    Aucun éclat ici : ils partent des arêtes, des coups et de l'eau, par la matière maîtresse."""
    dx, dy = tord(n, 0.03, 4, graine)
    peau, fin, large = nuage(n, 26, 3, graine + 1, 0.55), nuage(n, 150, 2, graine + 2, 0.6), nuage(n, 3, 4, graine + 3)
    pinceau = nuage(n, 4, 3, graine + 4, fy=70)
    tx, ty = tord(n, 0.016, 22, graine + 9, 4)
    fi = np.maximum(fissures(n, 60, graine + 5, 0.0011, lisse(nuage(n, 4, 3, graine + 6), 0.06, 0.22), (dx + tx, dy + ty)), 0.6 * fissures(n, 900, graine + 8, 0.0008, lisse(nuage(n, 5, 3, graine + 6), 0.16, 0.30), (tx, ty)))
    ra = raies(n, 620, graine + 7, (0.015, 0.16))
    h = norme(0.20 * peau + 0.04 * fin + 0.10 * pinceau - 0.55 * fi - 0.16 * ra)
    c = teinte((0.0, "#240505"), (0.35, "#520c0b"), (0.65, "#7d150f"), (1.0, "#a8281a"))(np.clip(0.54 + 0.16 * large + 0.12 * pinceau + 0.10 * peau, 0, 1))
    c = pose(c, 0.80 * fi, lineaire("#190504"))
    c = pose(c, 0.30 * ra, lineaire("#c8583f"))
    return Carreau(c, h, 0.0030, 0.24 + 0.10 * peau + 0.16 * ra + 0.30 * fi + 0.10 * lisse(large, 0, 0.4), np.zeros((n, n)), 1.0, 1.2)


def cuir(n, graine=23):
    """Cuir gras des ancriers : grain serré, plis de travail, sel dans les creux, une graisse sombre là où la main passe. Pour les sangles, les coiffes, les soufflets."""
    tx, ty = tord(n, 0.010, 26, graine, 3)
    d = aretes(n, semis(5200, graine + 1, 1.0), (tx, ty))
    grain = lisse(d, 0.0002, 0.0042)                        # chaque perle du cuir, séparée par un sillon
    large, moyen, fin = nuage(n, 3, 4, graine + 2), nuage(n, 14, 4, graine + 3, 0.6), nuage(n, 160, 2, graine + 4, 0.6)
    dx, dy = tord(n, 0.030, 4, graine + 5)
    pli = lisse(cretes(n, 7, 3, graine + 6, fy=15, decal=(dx, dy)), 0.925, 0.985) * lisse(nuage(n, 4, 3, graine + 7), -0.14, 0.14)
    use = lisse(nuage(n, 4, 4, graine + 8), 0.04, 0.26)      # poli par les mains : le grain s'y efface
    ra = raies(n, 260, graine + 9, (0.02, 0.16), 1.1)
    h = norme(0.30 * grain * (1 - 0.6 * use) + 0.22 * moyen + 0.14 * large + 0.04 * fin - 0.55 * pli - 0.16 * ra)
    c = teinte((0.0, "#150c07"), (0.30, "#2f1c10"), (0.60, "#4f321e"), (0.85, "#744d30"), (1.0, "#99704a"))(np.clip(0.44 + 0.10 * large + 0.10 * moyen + 0.15 * (grain - 0.7) + 0.05 * use + 0.10 * fin, 0, 1))
    c = pose(c, 0.66 * pli, lineaire("#0d0704"))
    c = pose(c, 0.34 * ra, lineaire("#a47c55"))
    c = pose(c, 0.30 * lisse(0.9 - grain, 0.35, 0.80) * lisse(nuage(n, 22, 4, graine + 10, 0.62), -0.10, 0.34), lineaire("#8c8272"))      # le sel, au fond du grain seulement
    return Carreau(c, h, 0.0060, 0.62 - 0.20 * use + 0.10 * fin + 0.14 * pli, np.zeros((n, n)), 0.5, 1.4)


def coulures(n, graine, nombre=520):
    """Ce que l'eau laisse en descendant : chaque trace part d'un point, serpente un peu, s'élargit et s'efface. Raccordée."""
    r = np.random.default_rng(graine)
    g = np.zeros((n, n))
    x = np.arange(n)
    for _ in range(nombre):
        x0, y0, l = r.uniform(0, n), int(r.uniform(0, n)), int(n * np.exp(r.uniform(np.log(0.03), np.log(0.42))))
        w, a, f, ph = n * r.uniform(0.0016, 0.0075), r.uniform(0.35, 1.0), r.uniform(0.004, 0.02), r.uniform(0, 6.28)
        demi = int(3 * w) + 2
        for k in range(l):
            t = k / l
            c = x0 + w * 0.9 * np.sin(f * k + ph)
            i = np.arange(int(c) - demi, int(c) + demi + 1)
            v = a * min(1.0, k / 6) * (1 - t) ** 0.8 * np.exp(-((i - c) / (w * (0.7 + 0.6 * t))) ** 2)
            np.maximum.at(g[(y0 + k) % n], i % n, v)
    return g


def mousse(n, graine=15):
    """Mousse d'ancre : des coussins serrés, hérissés de brins en étoile, olive au creux, dorés au bout. Entre eux, un peu de terre."""
    ex, ey = tord(n, 0.007, 22, graine, 3)
    large, moyen = nuage(n, 3, 4, graine + 3), nuage(n, 9, 4, graine + 4, 0.6)
    d1, d2, i = cellules(n, semis(210, graine, 0.80), (ex, ey))
    e1, e2, j = cellules(n, semis(5200, graine + 1, 0.70), (0.35 * ex, 0.35 * ey))
    val = np.random.default_rng(graine).uniform(-1, 1, 420)[i]
    ton = np.random.default_rng(graine + 1).uniform(-1, 1, 10400)[j]
    dome = np.sqrt(np.clip(1 - (d1 / (0.5 * (d1 + d2) + 1e-6)) ** 2 * 0.92, 0, 1))      # un coussin : bombé, serré contre ses voisins
    brin = lisse(e1, 0.0105, 0.0) ** 1.3                                        # un brin vu de dessus : une étoile, claire au milieu
    fin = nuage(n, 210, 2, graine + 2, 0.7)
    nu = lisse(large + 0.45 * moyen + 0.25 * (1 - dome), 0.36, 0.50)             # la terre, là où la mousse n'a pas pris
    h = norme((0.62 * dome + 0.10 * val + 0.22 * brin * dome + 0.10 * moyen + 0.05 * fin) * (1 - 0.75 * nu) + 0.05 * nu * fin)
    t = 0.16 + 0.34 * dome + 0.26 * brin + 0.10 * val + 0.10 * ton + 0.20 * large
    c = teinte((0.0, "#0f1408"), (0.25, "#222c10"), (0.50, "#43511d"), (0.75, "#6f7a30"), (0.92, "#9a9a4c"), (1.0, "#b8ac66"))(np.clip(t, 0, 1))
    c = pose(c, 0.55 * lisse(nuage(n, 5, 4, graine + 5), 0.12, 0.34) * brin, lineaire("#8a6a34"))      # des pointes sèches
    c = pose(c, 0.86 * nu, teinte((0.0, "#1d1711"), (1.0, "#4a3c2b"))(np.clip(0.5 + 0.8 * fin + 0.4 * moyen, 0, 1)))
    return Carreau(c, h, 0.024, 0.93 - 0.10 * brin * (1 - nu), np.zeros((n, n)), 0.5, 1.6)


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
    return np.dstack([k(nuage(n, 3, 6, graine + 1)), k(d2 - d1), np.clip(0.40 + 0.10 * nuage(n, 10, 4, graine + 2, fy=3) + 0.62 * coulures(n, graine + 5), 0, 1), k(nuage(n, 32, 4, graine + 3, 0.62))])


def micro(famille, n=1024, graine=31):
    """Le grain qu'on ne voit qu'à un bras de distance, partagé par toute une famille : relief (R, V), ton (B), rugosité (A).

    La tuile mesure 30 cm. Le grain va du demi-millimètre au centimètre, sans taille préférée : c'est ce qui le garde vivant à un mètre comme à quatre, et aucune tache ne s'y reconnaît."""
    g = graine + 17 * list(MICRO).index(famille)
    seme = lambda nombre, rayon, k, ou=None, etire=(1.0, 1.0): piqures(n, nombre, g + k, rayon, np.ones((n, n)) if ou is None else ou, etire=etire)
    if famille == "mineral":                                 # des grains serrés l'un contre l'autre, des trous d'épingle, quelques grains tombés
        corps, fin = nuage(n, 16, 5, g, 0.84), nuage(n, 170, 2, g + 1, 0.9)
        dx, dy = tord(n, 0.006, 24, g + 5)
        grains = lisse(aretes(n, semis(2600, g + 6, 1.0), (dx, dy)), 0.0042, 0.0006) * lisse(nuage(n, 9, 3, g + 7), -0.10, 0.22)
        trous = np.maximum(seme(700, 0.0052, 2), seme(90, 0.0150, 3))
        h = 0.42 * corps + 0.14 * fin - 0.26 * grains - 0.62 * trous
        ton, rug = 0.78 * nuage(n, 22, 5, g + 4, 0.86) + 0.26 * fin - 0.42 * grains - 0.95 * trous, 0.5 * fin + 0.3 * corps + 0.6 * trous
    elif famille == "os":                                    # la fibre, des pores étirés avec elle, et des cheveux de vieille peau
        fibre, corps, fin = nuage(n, 90, 3, g, 0.84, fy=9), nuage(n, 18, 5, g + 5, 0.84), nuage(n, 170, 2, g + 1, 0.9)
        pores = np.maximum(seme(900, 0.0052, 2, lisse(nuage(n, 6, 2, g + 4), -0.30, 0.25), (1.0, 0.36)), seme(110, 0.0110, 3, None, (1.0, 0.45)))
        dx, dy = tord(n, 0.010, 14, g + 6)
        cheveux = lisse(aretes(n, semis(240, g + 7, 1.0), (dx, dy)), 0.0022, 0.0004) * lisse(nuage(n, 5, 3, g + 8), 0.02, 0.26)
        h = 0.26 * fibre + 0.24 * corps + 0.10 * fin - 0.60 * pores - 0.34 * cheveux
        ton, rug = 0.40 * fibre + 0.52 * nuage(n, 20, 5, g + 9, 0.86) + 0.20 * fin - 1.0 * pores - 0.75 * cheveux, 0.5 * corps + 0.3 * fin + 0.7 * pores
    elif famille == "metal":                                 # des rayures dans tous les sens, de la piqûre, les creux du marteau
        ra, rb = raies(n, 700, g, long=(0.02, 0.30)), raies(n, 160, g + 6, long=(0.10, 0.60), large=1.6)
        corps, fin, piq = nuage(n, 16, 5, g + 5, 0.84), nuage(n, 170, 2, g + 1, 0.9), np.maximum(seme(600, 0.0042, 2, lisse(nuage(n, 6, 3, g + 3), -0.1, 0.3)), seme(60, 0.0090, 7))
        h = 0.20 * corps + 0.08 * fin - 0.30 * ra - 0.40 * rb - 0.50 * piq
        ton, rug = 0.60 * corps + 0.20 * fin + 0.34 * ra + 0.42 * rb - 0.85 * piq, 0.75 * nuage(n, 18, 4, g + 4, 0.8) + 0.5 * piq - 0.25 * ra - 0.25 * rb
    else:                                                    # bois : la fibre court dans la longueur, comme les cernes (verticale de l'image), les vaisseaux l'ouvrent, elle se lève par endroits
        fibre, fin, corps = nuage(n, 5, 4, g, 0.84, fy=70), nuage(n, 22, 2, g + 1, 0.9, fy=230), nuage(n, 16, 4, g + 5, 0.84)
        vaisseaux = np.maximum(seme(900, 0.0062, 2, None, (0.10, 1.0)), seme(120, 0.0120, 3, None, (0.07, 1.0)))
        h = 0.44 * fibre + 0.16 * fin + 0.08 * corps - 0.60 * vaisseaux
        ton, rug = 0.66 * fibre + 0.22 * fin + 0.20 * corps - 0.95 * vaisseaux, 0.4 * corps + 0.3 * fibre + 0.6 * vaisseaux
        h, ton, rug = h.T, ton.T, rug.T                      # en travers des cernes, ce grain faisait une toile tissée de chaque planche
    borne = lambda x: np.clip(0.5 + 0.5 * (x - x.mean()) / (2.8 * x.std()), 0, 1)
    no = normale(norme(h), MICRO[famille]) * 0.5 + 0.5
    return (np.dstack([no[..., 0], no[..., 1], borne(ton), borne(rug)]) * 255 + 0.5).astype(np.uint8)


MICRO = {"mineral": 0.0090, "os": 0.0062, "metal": 0.0042, "bois": 0.0085}      # hauteur du relief rapportée à la largeur de la tuile
MATIERES = {"Calcaire": calcaire, "Dalle": dalle, "Ardoise": ardoise, "Strate": strate, "Ecaille": ecaille, "Os": os, "Cuivre": cuivre, "Fer": fer, "Bois": bois, "Mousse": mousse, "Laque": laque, "Cuir": cuir, "Craie": craie, "Ecrits": ecrits}
TAILLES = {"Calcaire": 2048, "Dalle": 2048, "Ardoise": 1024, "Strate": 1024, "Ecaille": 2048, "Os": 2048, "Cuivre": 1024, "Fer": 1024, "Bois": 1024, "Mousse": 512, "Laque": 1024, "Cuir": 1024, "Craie": 1024, "Ecrits": 512,
           "Toile": 1024, "Garance": 1024, "Chanvre": 512, "Passementerie": 1024, "Broderie_dg_underways": 2048, "Broderie_guet": 1024}
TUILE_M = {"Calcaire": 2.0, "Dalle": 2.0, "Ardoise": 1.0, "Strate": 3.0, "Ecaille": 2.0, "Os": 2.0, "Cuivre": 1.0, "Fer": 1.0, "Bois": 1.0, "Mousse": 0.5, "Laque": 1.0, "Cuir": 0.5, "Craie": 3.4, "Ecrits": 1.0,
           "Toile": 0.40, "Garance": 0.40, "Chanvre": 0.25, "Passementerie": 0.40}
ETOFFES = ("Toile", "Garance", "Passementerie", "Broderie_dg_underways", "Broderie_guet")          # la lumière rasante y accroche un duvet


def carreau(nom, reduit=1):
    """Une matière par son nom, qu'elle soit de pierre, de métal ou tissée."""
    n = TAILLES[nom] // reduit
    if nom in MATIERES:
        return MATIERES[nom](n)
    from . import matieres_tissees as T
    return T.tissee(nom, n)


def ecris(dossier, noms=None, reduit=1):
    """Écrit les PNG et rend la liste des fichiers. `reduit` divise la définition pour les essais."""
    from PIL import Image
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    faits = []
    for nom in noms or list(TAILLES):
        for genre, im in carreau(nom, reduit).images().items():
            f = d / f"T_Donjon_{nom}_{genre}.png"
            Image.fromarray(im).save(f, compress_level=6)
            faits.append(f)
    if noms is None:
        f = d / "T_Donjon_Masques.png"
        Image.fromarray((masques(1024 // reduit) * 255 + 0.5).astype(np.uint8)).save(f, compress_level=6)
        faits.append(f)
        for famille in MICRO:
            f = d / f"T_Donjon_Micro_{famille}.png"
            Image.fromarray(micro(famille, 1024 // reduit)).save(f, compress_level=6)
            faits.append(f)
    return faits
