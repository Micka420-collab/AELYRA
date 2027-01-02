"""Étoffes, broderies et passementerie : la trame se voit, l'emblème est cousu dans la même image que la toile.

Trois sortes de planches :
    - `serge` : une laine à chevrons, chaque fil a son épaisseur, sa teinte et ses défauts ; aucun nuage, sinon la toile devient tôle ;
    - `broderie` : un emblème de `emblemes.py`, en fils couchés, bordé d'un cordon, posé sur la même serge que le reste de la bannière ;
    - `passementerie` : galons, cordage, satin et fils défaits, huit rangées pour tout ce qui est textile dans les donjons.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .bruits import flou, lisse, melange, nuage
from .matieres import Carreau, lineaire, norme, teinte

IVOIRE = ((0.0, "#5e4d36"), (0.45, "#b39d78"), (0.80, "#ddcda8"), (1.0, "#f2e8cf"))
OR_ROUX = ((0.0, "#3b1f0c"), (0.5, "#99622a"), (1.0, "#d9a556"))


def _fils(n, k, graine, fil=1.0):
    """Valeurs propres à chaque fil : décalage de teinte et de grosseur, répétées sur toute sa longueur."""
    r = np.random.default_rng(graine)
    return r.normal(0, 1, k) * fil


def _duvet(n, nombre, graine, long=(0.006, 0.030)):
    """Les poils qui se lèvent d'une laine portée : des traits courts et frisés, posés un par un. Rien d'autre ne casse aussi bien la régularité d'une trame."""
    from PIL import Image, ImageDraw
    r, m = np.random.default_rng([graine, nombre]), 2 * n
    im = Image.new("L", (m, m), 0)
    t = ImageDraw.Draw(im)
    for _ in range(nombre):
        pas, a = np.exp(r.uniform(*np.log(long))) / 9, r.uniform(0, 2 * np.pi) + np.cumsum(r.normal(0, 0.30, 9) + r.normal(0, 0.16))
        q = r.uniform(0, 1, 2) + np.cumsum(np.column_stack([np.cos(a), np.sin(a)]) * pas, 0)
        f = int(255 * r.uniform(0.30, 1.0) ** 1.4)
        for dx, dy in {(0, 0), (-np.floor(q[:, 0].min()), 0), (0, -np.floor(q[:, 1].min())), (-np.floor(q[:, 0].max()), 0), (0, -np.floor(q[:, 1].max()))}:
            t.line([tuple(x) for x in (q + (dx, dy)) * m], fill=f, width=2)
    return np.asarray(im, float).reshape(n, 2, n, 2).mean((1, 3)) / 255


def serge(n, graine, couleurs, fils=208, taille=0.40):
    """Serge deux et deux : la côte monte en biais, un fil fait deux millimètres. Rend un `Carreau` raccordé."""
    y, x = np.mgrid[0:n, 0:n] / n * fils
    i, j = np.floor(x).astype(int) % fils, np.floor(y).astype(int) % fils
    fx, fy = x - np.floor(x) - 0.5, y - np.floor(y) - 0.5
    dessus = (i + j) % 4 < 2                                # la chaîne passe devant, puis derrière
    long = ((i + j) % 4 + np.where(dessus, 0, -2) + 0.5) / 2 - 0.5     # place le long du flotté, de -0,5 à 0,5
    slub = nuage(n, 40, 3, graine + 1, 0.6, fy=6), nuage(n, 6, 3, graine + 2, 0.6, fy=40)
    gros_c, gros_t = 1 + 0.10 * _fils(n, fils, graine + 3)[i] + 0.22 * slub[0], 1 + 0.10 * _fils(n, fils, graine + 4)[j] + 0.22 * slub[1]
    rond = lambda f, g: np.sqrt(np.clip(1 - (f / (0.52 * np.clip(g, 0.6, 1.4))) ** 2, 0, 1))
    voute = 0.55 + 0.45 * np.cos(np.pi * long)
    h = np.where(dessus, rond(fx, gros_c), 0.96 * rond(fy, gros_t)) * voute
    fibre = np.where(dessus, nuage(n, fils * 2, 2, graine + 5, 0.6, fy=16), nuage(n, 16, 2, graine + 6, 0.6, fy=fils * 2))
    h = norme(0.86 * h + 0.10 * fibre)
    ton = 0.40 + 0.34 * h + 0.10 * fibre + np.where(dessus, 0.030 * _fils(n, fils, graine + 7)[i], 0.030 * _fils(n, fils, graine + 8)[j] - 0.05)
    bouloche = lisse(nuage(n, 60, 3, graine + 9, 0.6), 0.34, 0.55)
    c = teinte(*couleurs)(np.clip(ton + 0.10 * bouloche + 0.05 * nuage(n, 5, 4, graine + 10), 0, 1))
    c = c * (0.55 + 0.45 * lisse(h, 0.05, 0.45))[..., None]                   # entre les fils, il fait noir
    poil = _duvet(n, 5200, graine + 11) * lisse(nuage(n, 7, 3, graine + 12), -0.42, 0.20)
    c = melange(c, teinte(*couleurs)(np.clip(0.80 + 0.16 * nuage(n, 30, 2, graine + 13), 0, 1)), (0.42 * poil)[..., None])
    h = np.clip(h * (1 - 0.35 * poil) + 0.62 * poil + 0.20 * bouloche, 0, 1)
    return Carreau(c, h, 0.0026, 0.86 + 0.08 * (1 - h), np.zeros((n, n)), taille, 1.0)


def garance(n, graine=12):
    """Laine teinte à la garance, réservée au Casque rouge : le joueur doit la remarquer parce qu'elle est seule."""
    return serge(n, graine, ((0.0, "#120303"), (0.35, "#3f0b09"), (0.62, "#6a1711"), (0.85, "#8d2b1d"), (1.0, "#ad4a33")))


def toile(n, graine=9):
    """Laine indigo du guet, passée au sel."""
    return serge(n, graine, ((0.0, "#070a14"), (0.35, "#151d36"), (0.62, "#253452"), (0.85, "#3f5474"), (1.0, "#667b96")))


def chanvre(n, graine=33):
    """Cordage. Moitié basse de l'image : trois torons, pour un simple tube ; moitié haute : un toron et ses fils. U file le long, 0,25 m par tour."""
    y, x = np.mgrid[0:n, 0:n]
    u, v = x / n, (n - 1 - y) / n
    w, tube = ((v * 2) % 1 - 0.024) / 0.952, v < 0.5             # de v = 0,012 à 0,488, exactement un tour : la couture ne se voit pas
    t = (u * 2 + w) % 1 * 3                                  # deux tours de torsade par tuile, trois torons
    toron = np.sqrt(np.clip(1 - (2 * (t % 1) - 1) ** 2, 0, 1))
    fil_a = 0.5 + 0.5 * np.sin(2 * np.pi * (u * 34 - 5 * w + 0.25 * np.sin(2 * np.pi * u * 7)))
    f = (u * 9 + w) % 1 * 5                                  # le toron : cinq fils visibles, tordus dans l'autre sens
    fil_b = np.sqrt(np.clip(1 - (2 * (f % 1) - 1) ** 2, 0, 1))
    brin = nuage(n, 28, 3, graine, 0.65, fy=90)
    brin = brin[(y + (x * 0.55 * np.where(tube, -1, 1)).astype(int)) % n, x] if n % 20 == 0 else brin
    peluche = lisse(nuage(n, 50, 3, graine + 1, 0.6), 0.26, 0.5)
    h = np.where(tube, 0.72 * toron + 0.20 * fil_a, 0.72 * fil_b + 0.12) + 0.14 * brin
    large = nuage(n, 4, 4, graine + 2)
    ton = np.where(tube, 0.10 + 0.50 * toron + 0.20 * fil_a, 0.16 + 0.56 * fil_b) + 0.26 * brin + 0.12 * large + 0.10 * peluche
    c = teinte((0.0, "#1b130a"), (0.35, "#4d3a20"), (0.65, "#80643c"), (0.88, "#a88c5c"), (1.0, "#c8b083"))(np.clip(ton, 0, 1))
    c = c * (0.45 + 0.55 * lisse(h, 0.08, 0.45))[..., None]
    return Carreau(c, norme(h), 0.0200, 0.90 + 0.05 * brin, np.zeros((n, n)), 0.25, 1.0)


FONDS = {"garance": garance, "toile": toile}


def tissee(nom, n):
    """Les planches tissées par leur nom. `Broderie_<donjon>` porte l'emblème de ce donjon ; `Broderie_guet`, l'anneau rompu."""
    if nom.startswith("Broderie_"):
        from .emblemes import forme
        lieu = nom[9:]
        return broderie(n, anneau_rompu(), "toile", graine=44) if lieu == "guet" else broderie(n, forme(lieu), "garance")
    return {"Toile": toile, "Garance": garance, "Chanvre": chanvre, "Passementerie": passementerie}[nom](n)


# ---- un dessin, sa distance au bord et le sens de ses fils -----------------------------------------------------------------------------------------------
def _trame(g, n, etendue):
    """Image du dessin (1 dedans, 0 dehors), lissée. `etendue` : demi-largeur couverte, dans l'unité du dessin."""
    from PIL import Image, ImageDraw
    k = 3 if n <= 1024 else 2
    im = Image.new("L", (n * k, n * k), 0)
    d = ImageDraw.Draw(im)
    e = n * k / 2 / etendue
    for q in getattr(g, "geoms", [g]):
        for i, an in enumerate((q.exterior, *q.interiors)):
            d.polygon([(n * k / 2 + x * e, n * k / 2 - y * e) for x, y in an.coords], fill=0 if i else 255)
    return np.asarray(im.resize((n, n), Image.BOX)).astype(np.float32) / 255


def _distance(a):
    """Distance signée au bord, en pixels : positive dedans."""
    from scipy.ndimage import distance_transform_edt as edt
    d = edt(a > 0.5) - edt(a <= 0.5)
    return np.where(np.abs(d) <= 1.5, (a - 0.5) * 2, d - 0.5 * np.sign(d))


def _peigne(vx, vy, graine, pas=26):
    """Le bruit coiffé dans le sens des fils : chaque pixel est la moyenne de ceux que le fil traverse."""
    from numba import njit, prange

    @njit(parallel=True, cache=False, fastmath=True)
    def lic(b, vx, vy, pas):
        n = b.shape[0]
        r = np.zeros_like(b)
        for y in prange(n):
            for x in range(n):
                s, w = b[y, x], 1.0
                for sens in (1.0, -1.0):
                    px, py = float(x), float(y)
                    ux, uy = vx[y, x] * sens, vy[y, x] * sens
                    for _ in range(pas):
                        px += ux; py += uy
                        i, j = int(py + 0.5), int(px + 0.5)
                        if i < 0 or j < 0 or i >= n or j >= n:
                            break
                        s += b[i, j]; w += 1.0
                        ax, ay = vx[i, j], vy[i, j]
                        if ax * ux + ay * uy < 0:
                            ax, ay = -ax, -ay
                        ux, uy = ax, ay
                r[y, x] = s / w
        return r
    n = vx.shape[0]
    b = np.random.default_rng(graine).random((n, n)).astype(np.float32)
    b = flou(b, 0.75).astype(np.float32)
    r = lic(b, vx.astype(np.float32), vy.astype(np.float32), pas)
    m, s = r.mean(), r.std()
    return np.clip(0.5 + (r - m) / (4.2 * s), 0, 1)


def _abscisse(a, etendue, g, n, bande):
    """Longueur parcourue le long du contour, en pixels, pour les pixels proches du bord."""
    from scipy.spatial import cKDTree
    e = n / 2 / etendue
    P, S = [], []
    depart = 0.0
    for q in getattr(g, "geoms", [g]):
        for an in (q.exterior, *q.interiors):
            c = np.array(an.segmentize(1.0 / e).coords)
            l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]) * e
            P.append(np.column_stack([n / 2 + c[:, 0] * e, n / 2 - c[:, 1] * e])); S.append(l + depart)
            depart += l[-1] + 40
    P, S = np.concatenate(P), np.concatenate(S)
    y, x = np.nonzero(bande)
    r = np.zeros((n, n))
    d, i = cKDTree(P).query(np.column_stack([x + 0.5, y + 0.5]))
    r[y, x] = S[i]
    return r


def broderie(n, g, fond="garance", graine=20, cote_m=1.22, rayon=0.90, fil=IVOIRE, bord=OR_ROUX, carreaux=4, usee=0.5):
    """L'emblème `g` (dans un cercle de rayon 1) brodé sur `carreaux` x `carreaux` tuiles du fond. `cote_m` : largeur réelle de l'image."""
    m = n // carreaux
    t, k = FONDS[fond](max(m, 1024)), max(1, 1024 // m)
    reduit = lambda q: q.reshape(m, k, m, k, *q.shape[2:]).mean((1, 3))      # la même toile, vue de plus loin : aucune couture autour de l'emblème
    rep = lambda q: np.tile(reduit(q), (carreaux, carreaux) + (1,) * (q.ndim - 2))
    co, h, ru = rep(t.couleur), rep(t.hauteur), rep(t.rugosite)
    mm = n / cote_m / 1000                                  # pixels par millimètre
    a = _trame(g, n, 1 / rayon)
    d = _distance(a)
    # le sens des fils : ils traversent la forme au plus court, comme un passé plat
    lisse_d = flou(np.clip(d, -40 * mm, 60 * mm), 9 * mm)
    gy, gx = np.gradient(lisse_d)
    ang = np.arctan2(gy, gx)
    c2, s2 = flou(np.cos(2 * ang) * np.hypot(gx, gy), 14 * mm), flou(np.sin(2 * ang) * np.hypot(gx, gy), 14 * mm)
    ang = 0.5 * np.arctan2(s2, c2) + 0.10 * nuage(n, 7, 3, graine)
    fils = _peigne(np.cos(ang), np.sin(ang), graine + 1, int(9 * mm))
    fils = lisse(fils, 0.22, 0.80)
    gonfle = 1 - np.exp(-np.clip(d, 0, None) / (10 * mm))
    dedans = lisse(d, -0.7, 0.7)
    # l'usure : des fils ont lâché un à un, dans leur sens, plus serrés là où la bannière frotte ; on voit la toile entre les autres. Jamais de trou : de loin, il ferait une tache
    brins = _peigne(np.cos(ang), np.sin(ang), graine + 2, int(26 * mm))
    brins = np.interp(brins, np.quantile(brins[::7, ::7], np.linspace(0, 1, 65)), np.linspace(0, 1, 65))
    frotte = usee * (0.10 + 0.50 * lisse(nuage(n, 3, 3, graine + 3), -0.15, 0.55)) * lisse(d, 1.5 * mm, 7 * mm)
    brode = dedans * lisse(brins, frotte - 0.05, frotte + 0.02)
    ton = np.clip(0.30 + 0.48 * fils + 0.16 * gonfle + 0.10 * nuage(n, 9, 4, graine + 4) - 0.20 * lisse(nuage(n, 3, 5, graine + 5), 0.05, 0.6) - 0.25 * frotte, 0, 1)
    c = melange(co * np.where(dedans > 0.5, 1.12, 1.0)[..., None], teinte(*fil)(ton), brode[..., None])
    rel = 0.0060 / cote_m * 1.22
    part = t.relief * t.taille_m / (rel * cote_m)            # la trame garde la même épaisseur que sur le reste de la bannière
    hh = part * h + brode * (0.10 + 0.34 * gonfle + 0.16 * fils)
    ru = melange(ru, 0.52 + 0.16 * (1 - fils), brode)
    # le cordon : deux brins tordus, couchés sur le bord et cousus par des points
    l = 5.2 * mm
    bande = np.abs(d) < l * 1.5
    s = _abscisse(a, 1 / rayon, g, n, bande)
    q = np.clip(1 - (d / l) ** 2, 0, 1)
    tors = 0.5 + 0.5 * np.cos(2 * np.pi * (s / (11 * mm) + 0.42 * d / l))
    point = lisse(np.cos(2 * np.pi * s / (31 * mm)), 0.93, 0.985)
    casse = lisse(nuage(n, 6, 4, graine + 6), 0.40, 0.44) * min(1.0, 2 * usee)
    k = np.sqrt(q) * (1 - casse) * (np.abs(d) < l)
    kk = lisse(k, 0.02, 0.35)
    tc = np.clip(0.16 + 0.62 * tors * np.sqrt(q) + 0.10 * nuage(n, 20, 2, graine + 7), 0, 1)
    c = melange(c, melange(teinte(*bord)(tc), teinte(*fil)(0.75 + 0 * tc), point[..., None]), kk[..., None])
    hh = np.maximum(hh, kk * (0.36 + 0.46 * np.sqrt(q) * (0.70 + 0.30 * tors) + 0.10 * point))
    ru = melange(ru, 0.50, kk)
    # la toile tire un peu autour du dessin : une ombre fine, et la suie retenue par le relief
    autour = np.exp(-np.clip(-d - l, 0, None) / (7 * mm)) * (1 - dedans) * (1 - kk)
    c = c * (1 - 0.42 * autour)[..., None]
    return Carreau(c, np.clip(hh, 0, 1), rel, np.clip(ru, 0.3, 1), np.zeros((n, n)), cote_m, 1.0)


# ---- passementerie --------------------------------------------------------------------------------------------------------------------------------------
def passementerie(n, graine=31):
    """Huit rangées : galon aux vagues (2), galon aux anneaux (2), cordage, satin, fils, frange. U file le long du ruban, 0,40 m par tour."""
    from shapely import union_all
    from shapely.geometry import LineString, Point
    r8 = n // 8
    y, x = np.mgrid[0:n, 0:n]
    u, v = x / n, (n - 1 - y) / r8                           # v compte depuis le bas de l'image, comme les UV
    rang = np.floor(v).astype(int)
    mm = n / 400                                            # pixels par millimètre le long du ruban ; en travers, la rangée est mise à la largeur de l'objet
    c, h, ru = np.zeros((n, n, 3)), np.zeros((n, n)), np.full((n, n), 0.7)
    grain, large = nuage(n, 64, 3, graine, 0.6), nuage(n, 5, 4, graine + 1)

    def galon(q0, motif):
        """Un ruban tissé : fond roux, motif ivoire, deux lisières tordues."""
        z = (rang >= q0) & (rang < q0 + 2)
        w = (v - q0) / 2                                    # 0 au bord, 1 vers le milieu de la bannière
        trame = np.abs(np.sin(np.pi * u * 200)) * (0.75 + 0.25 * np.cos(np.pi * w * 60))
        m = motif(u, w)
        fil = 0.5 + 0.5 * np.sin(2 * np.pi * (w * 34 + 0.25 * np.floor(u * 100) % 1))
        lis = np.maximum(np.exp(-((w - 0.055) / 0.040) ** 2), np.exp(-((w - 0.945) / 0.040) ** 2))
        tors = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 44 + w * 9))
        fond = teinte((0.0, "#1a0b05"), (0.5, "#4a2414"), (1.0, "#74452a"))(np.clip(0.35 + 0.35 * trame + 0.2 * large, 0, 1))
        cl = teinte(*IVOIRE)(np.clip(0.30 + 0.42 * fil * 0.6 + 0.30 * trame + 0.16 * large, 0, 1))
        k = melange(fond, cl, m[..., None])
        k = melange(k, teinte(*OR_ROUX)(np.clip(0.15 + 0.75 * tors, 0, 1)), lisse(lis, 0.25, 0.6)[..., None])
        hh = 0.25 + 0.16 * trame + 0.30 * m * (0.7 + 0.3 * fil) + 0.40 * lis * (0.7 + 0.3 * tors)
        c[z], h[z], ru[z] = k[z], hh[z], (0.74 - 0.18 * m)[z]

    def vagues(u, w):
        m = 0
        for i, (y0, a, p) in enumerate(((0.27, 0.050, 0.0), (0.50, 0.060, 0.33), (0.73, 0.050, 0.62))):
            f = y0 + a * np.sin(2 * np.pi * (3 * u + p)) + 0.35 * a * np.sin(2 * np.pi * (6 * u + 2.3 * p))
            e = 0.050 + 0.018 * np.sin(2 * np.pi * (3 * u + p) + 1.2)
            m = np.maximum(m, lisse(e - np.abs(w - f), -0.006, 0.010))
        return m

    def anneaux(u, w):
        m = 0
        for i in range(4):                                  # l'anneau rompu, quatre fois, et un point entre deux
            dx, dy = (((u * 4 - i - 0.5) + 2) % 4 - 2) * 1.0, (w - 0.5) * 1.05
            ray, an = np.hypot(dx, dy), np.arctan2(dy, dx)
            m = np.maximum(m, lisse(0.050 - np.abs(ray - 0.25), -0.008, 0.012) * (1 - lisse(np.cos(an - 0.9), 0.90, 0.95)))
            for g in (-0.5, 0.5):
                m = np.maximum(m, lisse(0.055 - np.hypot(dx - g, dy), -0.008, 0.012))
        return m
    galon(*[PLACES["vagues"][0]], vagues)
    galon(*[PLACES["anneaux"][0]], anneaux)
    # le cordage : trois torons, chacun fait de fils ; le motif se répète 4 fois
    z = rang == PLACES["corde"][0]
    w = v - rang
    f = (u * 4 + w) % 1
    toron = (f * 3) % 1
    bombe = np.sqrt(np.clip(1 - (2 * toron - 1) ** 2, 0, 1))
    fibre = 0.5 + 0.5 * np.sin(2 * np.pi * (u * 60 - 7 * w + 0.6 * np.sin(2 * np.pi * u * 5)))
    k = teinte((0.0, "#1f1409"), (0.45, "#77582f"), (0.8, "#b1905a"), (1.0, "#d2b680"))(np.clip(0.10 + 0.52 * bombe + 0.22 * fibre + 0.18 * grain + 0.12 * large, 0, 1))
    c[z], h[z], ru[z] = k[z], (0.75 * bombe + 0.20 * fibre)[z], 0.88
    # satin, fil défait, frange
    z = rang == PLACES["satin"][0]
    fil = 0.5 + 0.5 * np.sin(2 * np.pi * (u * 130 + 0.8 * w + 0.35 * nuage(n, 6, 3, graine + 2)))
    k = teinte(*IVOIRE)(np.clip(0.30 + 0.45 * fil + 0.18 * grain + 0.14 * large, 0, 1))
    c[z], h[z], ru[z] = k[z], (0.45 + 0.35 * fil)[z], 0.55
    z = rang == PLACES["fil"][0]
    fil = 0.5 + 0.5 * np.sin(2 * np.pi * (w * 5 + 2 * u))
    k = teinte(*IVOIRE)(np.clip(0.18 + 0.35 * fil + 0.3 * grain, 0, 1))
    c[z], h[z], ru[z] = k[z], (0.4 + 0.3 * fil)[z], 0.8
    z = rang == PLACES["frange"][0]
    fil = np.abs(np.sin(np.pi * u * 48)) ** 0.5
    k = teinte(*OR_ROUX)(np.clip(0.10 + 0.70 * fil + 0.2 * grain, 0, 1))
    c[z], h[z], ru[z] = k[z], (0.2 + 0.6 * fil)[z], 0.7
    return Carreau(c, np.clip(h, 0, 1), 0.0040, ru, np.zeros((n, n)), 0.40, 1.0)


PLACES = dict(vagues=(0, 2), anneaux=(2, 4), corde=(4, 5), satin=(5, 6), fil=(6, 7), frange=(7, 8))


def anneau_rompu():
    """L'emblème du guet et d'Oréa : l'anneau rompu, à demi noyé sous trois lignes de marée."""
    from shapely.geometry import box

    from .emblemes import _sans_miettes, _trait, _u, _vague
    a = np.radians(np.linspace(78, 366, 60))                # la brèche est en haut, à droite
    t = np.linspace(0, 1, 60)
    an = _trait(np.column_stack([0.66 * np.cos(a), 0.18 + 0.66 * np.sin(a)]), 0.185 * (0.72 + 0.42 * np.sin(np.pi * t) ** 0.7))
    an = an.intersection(box(-2, -0.27, 2, 2))
    return _sans_miettes(_u(an, _vague(-0.86, 0.80, -0.40, 0.050, 0.86, 0.3, 0.105), _vague(-0.66, 0.96, -0.62, 0.050, 0.92, 2.2, 0.105), _vague(-0.70, 0.60, -0.84, 0.044, 0.84, 4.0, 0.095)))
