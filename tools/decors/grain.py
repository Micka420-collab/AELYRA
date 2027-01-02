"""Le grain : ce que l'œil voit à trente centimètres, et que les planches partagées sont trop grandes pour porter.

Une planche de matière couvre trois mètres : de près, son pixel fait un millimètre et demi. Chaque matière ajoute donc une
petite tuile répétée douze fois plus serrée, soit un quart de millimètre : fibres et vaisseaux du bois, trame d'une
toile, brins du chanvre, rayures du fer, grains de la pierre. Une tuile tient en une seule texture :

    R, G : pente du relief (normale DirectX)      B : clarté, 0,5 = ne change rien      A : rugosité, 0,5 = idem

La matière en règle la force par classe (`usure.GRAIN`) : l'émail reste lisse, la toile montre ses fils.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .bruits import Toile, lisse
from .peinture import creux, fentes, flou, normale, octets

# nom : (planche, côté de la tuile en mètres) ; la planche en contient un nombre entier
TUILES = {"Fibre": ("Bois", 0.50), "Fer": ("Metal", 0.125), "Trame": ("Etoffe", 0.125), "Chanvre": ("Etoffe", 0.125), "Pierre": ("Terre", 0.24)}
DOUBLE = ("Fibre",)                      # deux fois plus de pixels : ses sillons sont longs, et le bois est partout


def _centre(a, k=1.0):
    """Ramène une image à une moyenne nulle et un écart type de `k`."""
    return (a - a.mean()) * (k / max(float(a.std()), 1e-9))


def fibre(t: Toile):
    """Bois que la mer a lavé : le tendre est parti, le dur reste en côtes ; vaisseaux ouverts, échardes, fils de fente."""
    y = t.y + 0.0016 * t.fbm(0.17, 3, 1) + 0.00022 * t.fbm((0.012, 0.0016), 2, 9)                       # le bord d'un sillon est fait de fibres cassées, jamais d'un trait
    fil = 0.55 * t.fbm((0.125, 0.00100), 3, 2, y=y) + 0.45 * t.fbm((0.050, 0.00055), 2, 3, y=y)
    veine = t.cretes((0.25, 0.0062), 2, 4, y=y)
    def sillons(motif, k, part):
        """Creux longs, par nappes : ici le bois est mangé, là il est resté lisse."""
        c = t.cretes(motif, 2, k, 0.55, y=y)
        a, b = np.quantile(c[::4, ::4], (1 - part, 1 - 0.30 * part))
        return lisse(c, a, b) * lisse(t.fbm((0.17, 0.05), 3, k + 20), -0.50, 0.35)
    large, fin, tenu = sillons((0.25, 0.0083), 6, 0.20), sillons((0.125, 0.0038), 7, 0.34), sillons((0.10, 0.0017), 8, 0.36)
    r = (0.000045 * _centre(fil) + 0.000040 * _centre(veine) - 0.00055 * large - 0.00034 * fin - 0.00016 * tenu).astype(np.float32)
    pore = fentes(r, t, 5200, 11, longueur=(0.0025, 0.016), demi=(0.00010, 0.00022), prof=(0.00006, 0.00024), derive=0.0003, haut=t.h, onde=(0.00001, 0.00006))
    fente = fentes(r, t, 42, 12, longueur=(0.03, 0.22), demi=(0.00016, 0.00052), prof=(0.0003, 0.0009), derive=0.0028, haut=t.h, onde=(0.00006, 0.00030))
    echarde = fentes(np.zeros_like(r), t, 700, 13, longueur=(0.003, 0.026), demi=(0.00010, 0.00024), prof=(0.0001, 0.0001), derive=0.0016, haut=t.h, onde=(0.00002, 0.00012))
    r += 0.00010 * echarde
    duvet = t.fbm((0.0045, 0.00045), 2, 5)
    clair = 0.5 + 0.080 * _centre(fil) + 0.045 * _centre(veine) + 0.030 * _centre(duvet) + 0.15 * echarde - 0.15 * pore - 0.36 * fente - 0.28 * large - 0.26 * fin - 0.17 * tenu
    rug = 0.5 + 0.055 * _centre(fil) - 0.06 * _centre(veine) + 0.16 * np.maximum(pore, fente) + 0.20 * np.maximum(large, 0.7 * fin) + 0.08 * tenu
    return r, clair, rug


def fer(t: Toile):
    """Métal travaillé à la main : coups de marteau presque effacés, piqûres, rayures de toutes les directions."""
    import cv2
    g = np.random.default_rng(t.graine + 41)
    n = t.nx
    def rayures(nb, lo, hi, ep):
        """Traits tirés au hasard, repris de l'autre côté quand ils sortent de la tuile."""
        im = np.zeros((n, n), np.float32)
        for _ in range(nb):
            a, l, x, y = g.normal(0.35, 0.9), g.uniform(lo, hi) * n, g.uniform(0, n), g.uniform(0, n)
            d = np.array([math.cos(a), math.sin(a)]) * l
            c = np.zeros_like(im) if nb < 60 else im
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    p = np.array([x + i * n, y + j * n])
                    q = p + d
                    if max(p.max(), q.max()) < -4 or min(p.min(), q.min()) > n + 4:
                        continue
                    cv2.line(c, tuple(int(v * 16) for v in p), tuple(int(v * 16) for v in q), float(g.uniform(0.35, 1.0)), ep, cv2.LINE_AA, 4)
            if c is not im:
                im = np.maximum(im, c)
        return flou(im, 0.55, True)
    fines, fortes = rayures(900, 0.03, 0.28, 1), rayures(34, 0.10, 0.55, 2)
    marteau = t.fbm(0.0085, 2, 1)
    peau = t.fbm(0.0011, 3, 2)
    d1, _, ident = t.cellules(0.0034, 3)
    pique = (1 - lisse(d1, 0.10, 0.24)) * (ident > 0.60) * lisse(t.fbm(0.022, 2, 4), -0.15, 0.35)
    r = 0.000050 * _centre(marteau) + 0.0000050 * _centre(peau) - 0.000012 * fines - 0.000040 * fortes - 0.000085 * pique
    clair = 0.5 + 0.030 * _centre(marteau) + 0.040 * _centre(peau) + 0.13 * fines + 0.20 * fortes - 0.30 * pique
    rug = 0.5 + 0.11 * _centre(peau) + 0.07 * _centre(marteau) - 0.16 * fines - 0.20 * fortes + 0.32 * pique
    return r.astype(np.float32), clair, rug


def trame(t: Toile, fils=96):
    """Toile unie : un fil dessus, un fil dessous, aucun tout à fait comme son voisin."""
    g = np.random.default_rng(t.graine + 51)
    p = t.l / fils
    ondule = 0.16 * p * t.fbm(0.016, 2, 1)
    x, y = (t.x + ondule) / p, (t.y + 0.16 * p * t.fbm(0.018, 2, 2)) / p
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i, y - j
    gros = lambda q: (1.0 + 0.16 * q)
    ec, el = g.normal(0, 1, fils), g.normal(0, 1, fils)
    bosse_c, bosse_l = t.fbm((0.0011, 0.020), 2, 3), t.fbm((0.020, 0.0011), 2, 4)                       # chaque fil a ses renflements
    def rond(f, e):
        d = (2 * f - 1) / np.clip(0.86 * gros(e), 0.5, 1.12)
        return np.sqrt(np.clip(1 - d * d, 0, 1))
    signe = np.where((i + j) % 2 == 0, 1.0, -1.0)
    ch = rond(fx, 0.6 * ec[i % fils] + 1.5 * bosse_c)                                                   # chaîne, le long de y
    tr = rond(fy, 0.6 * el[j % fils] + 1.5 * bosse_l)                                                   # trame, le long de x
    hc = ch * (0.62 + 0.38 * signe * np.sin(math.pi * np.clip(fy, 0, 1)))
    hl = tr * (0.62 - 0.38 * signe * np.sin(math.pi * np.clip(fx, 0, 1)))
    dessus = hc > hl
    h = np.maximum(hc, hl)
    torsion = np.where(dessus, np.sin(2 * math.pi * (3.0 * y + 1.6 * fx)), np.sin(2 * math.pi * (3.0 * x + 1.6 * fy)))
    duvet = t.fbm(0.0008, 2, 5)
    r = 0.00016 * h + 0.000010 * torsion * (h > 0.25) + 0.000008 * _centre(duvet)
    ton = np.where(dessus, ec[i % fils], el[j % fils])
    clair = 0.5 + 0.30 * (h - h.mean()) + 0.035 * ton + 0.030 * torsion * (h > 0.3) + 0.030 * _centre(duvet)
    return flou(r.astype(np.float32), 0.6, True), clair, 0.5 + 0.10 * (0.6 - h) + 0.03 * _centre(duvet)


def chanvre(t: Toile):
    """Brins d'un toron : ils suivent la corde, se croisent à peine, et quelques-uns s'échappent."""
    y = t.y + 0.0009 * t.fbm((0.040, 0.012), 3, 1)
    brin = 0.6 * t.cretes((0.045, 0.00085), 2, 2, y=y) + 0.4 * t.cretes((0.022, 0.00050), 2, 3, y=y)
    gaine = t.fbm((0.030, 0.0030), 2, 4, y=y)
    r = (0.000080 * _centre(brin) + 0.000034 * _centre(gaine)).astype(np.float32)
    fuite = fentes(np.zeros_like(r), t, 120, 21, longueur=(0.006, 0.040), demi=(0.00008, 0.00015), prof=(0.0001, 0.0001), derive=0.0060, haut=t.h, onde=(0.00005, 0.0003))
    r = r + 0.00009 * fuite
    return r, 0.5 + 0.130 * _centre(brin) + 0.050 * _centre(gaine) + 0.20 * fuite, 0.5 + 0.05 * _centre(gaine) - 0.04 * _centre(brin)


def pierre(t: Toile):
    """Grès et terre : grains serrés, trous de sable parti, éclats de quartz."""
    gros, fin = t.fbm(0.0046, 3, 1), t.fbm(0.0011, 3, 2)
    d1, d2, ident = t.cellules(0.0021, 3)
    grain = np.clip(1 - d1 / 0.62, 0, 1)
    e1, _, i2 = t.cellules(0.0075, 4)
    trou = (1 - lisse(e1 + 0.10 * _centre(fin) * 0.4, 0.08, 0.26)) * (i2 > 0.55)
    r = 0.000085 * _centre(gros) + 0.000030 * _centre(fin) + 0.00010 * grain - 0.00042 * trou
    eclat = (ident > 0.93) * lisse(grain, 0.2, 0.6)
    clair = 0.5 + 0.050 * _centre(gros) + 0.060 * _centre(fin) + 0.085 * (ident - 0.5) + 0.20 * eclat - 0.25 * trou
    return r.astype(np.float32), clair, 0.5 + 0.06 * _centre(fin) - 0.30 * eclat + 0.10 * trou


def tuile(nom: str, taille: int = 1024) -> np.ndarray:
    """Une tuile RGBA, 8 bits, qui se referme dans les deux sens."""
    cote, taille = TUILES[nom][1], taille * (2 if nom in DOUBLE else 1)
    t = Toile(cote, cote, taille / cote, True, 300 + 7 * list(TUILES).index(nom))
    r, clair, rug = globals()[nom.lower()](t)
    n = normale(r, t.densite, True)
    o = creux(r, t.densite, (0.0004, 0.0012), True)
    clair = (clair - clair.mean()) + 0.16 * (o - o.mean()) + 0.5                                       # la moyenne reste neutre : de loin, le grain s'efface
    rug = rug - rug.mean() + 0.5
    n = n - [*n[..., :2].mean((0, 1)), 0]
    return np.dstack([octets(n[..., 0] * 0.5 + 0.5), octets(-n[..., 1] * 0.5 + 0.5), octets(clair), octets(rug)])


def ecrit(sortie: Path, taille: int = 1024):
    import cv2
    for nom in TUILES:
        cv2.imwrite(str(Path(sortie) / f"T_Decor_Grain_{nom}.png"), cv2.cvtColor(tuile(nom, taille), cv2.COLOR_RGBA2BGRA))
