"""AELYRA • échantillons des murs et des sols de la demeure : une plaquette par finition de design/data/estate.json.

À quoi il sert : montre chaque matière dans le catalogue de « Ma demeure », telle que la salle la porte. Les teintes et les
mesures (lames, dalles, écailles) sont celles de native/interface/preview/essais/demeure/nuances.js.

    python tools/interface/art/finitions.py --sortie DOSSIER [--seules Mur_dusk,Sol_mosaic]

Dépendances de fabrication seulement : numpy, Pillow. Image : 512 × 512, alpha droit, plaquette à 86 % du cadre.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

COTE, FIN = 512, 3                              # image livrée, suréchantillonnage
N = COTE * FIN
BORD, RAYON = .07, .075                         # marge et arrondi de la plaquette, en part du cadre
LUMIERE = np.array([-.46, -.58, .67])           # d'en haut à gauche, comme les autres pièces du kit


def rgb(*c): return np.array(c, np.float32)
def lisse(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def mele(a, b, t): return a + (b - a) * (t[..., None] if np.ndim(t) and (np.ndim(a) == 1 or a.ndim == 3) else t)
def hasard(*n):
    s = sum(np.floor(v) * k for v, k in zip(n, (127.1, 311.7, 74.7)))
    return np.modf(np.abs(np.sin(s) * 43758.5453))[0].astype(np.float32)


class Grain:
    """Bruit de valeur à plusieurs octaves, en mètres ; `etire` allonge les veines."""
    def __init__(self, graine): self.r = np.random.default_rng(graine)
    def __call__(self, x, y, pas, octaves=5, etire=(1, 1), force=.55):
        total, poids, somme = 0, 1, 0
        for o in range(octaves):
            g = self.r.random((97, 97), np.float32)
            u, v = np.asarray(x / (pas * etire[0]) * 2 ** o), np.asarray(y / (pas * etire[1]) * 2 ** o)
            i, j = np.floor(u).astype(int), np.floor(v).astype(int)
            a, b = lisse(u - i, 0, 1), lisse(v - j, 0, 1)
            q = lambda di, dj: g[(j + dj) % 97, (i + di) % 97]
            total = total + poids * ((q(0, 0) * (1 - a) + q(1, 0) * a) * (1 - b) + (q(0, 1) * (1 - a) + q(1, 1) * a) * b)
            somme += poids
            poids *= force
        return (total / somme).astype(np.float32)


def metres(largeur, haut=None):
    """Coordonnées en mètres ; y monte pour un mur (de `haut` - largeur à `haut`), descend pour un sol."""
    c = (np.arange(N, dtype=np.float32) + .5) / N
    x = np.broadcast_to(c[None, :] * largeur, (N, N))
    y = np.broadcast_to(c[:, None] * largeur, (N, N))
    return x, (haut - y if haut is not None else y)


# ---------------------------------------------------------------- Murs : couleur linéaire, hauteur en mètres, éclat
def enduit(x, y, g):
    nuage, crete = g(x, y, .42), 1 - np.abs(2 * g(x, y, .16, 5) - 1)
    taloche = g(x + .5 * y, y - .5 * x, .5, 4, (1, .16))                    # le passage de la taloche
    return nuage, crete, nuage * .006 + crete * .0012 + taloche * .0025 + g(x, y, .012, 3) * .0005

def chaux(g):
    x, y = metres(1.5, 2.2)
    n, b, h = enduit(x, y, g)
    c = rgb(.70, .62, .50) * (.80 + .34 * n)[..., None]
    return mele(c, rgb(.50, .40, .29), lisse(b, .82, 1.) * .22), h, .06

def aurore(g):
    x, y = metres(1.9, 2.55)
    n, b, h = enduit(x, y, g)
    t = lisse((y - .7) / 1.8 + (n - .5) * .3, .02, .98)
    c = mele(mele(rgb(.70, .17, .13), rgb(.84, .33, .17), lisse(t, 0, .5)), rgb(.95, .69, .42), lisse(t, .42, 1.))
    return c * (.84 + .3 * n)[..., None], h, .07

def crepuscule(g):
    x, y = metres(1.9, 2.55)
    n, b, h = enduit(x, y, g)
    t = lisse((y - .7) / 1.8 + (n - .5) * .28, .02, .98)
    c = mele(mele(rgb(.42, .15, .33), rgb(.20, .10, .30), lisse(t, 0, .5)), rgb(.035, .050, .175), lisse(t, .4, 1.)) * (.82 + .34 * n)[..., None]
    semis = np.random.default_rng(12)
    eclat = np.zeros_like(x)
    for _ in range(46):                                                      # étoiles à quatre branches, posées à la feuille d'or
        px, py = semis.random() * 1.9, .85 + 1.65 * semis.random() ** .75
        r = .010 + .026 * semis.random() ** 3
        dx, dy = np.abs(x - px), np.abs(y - py)
        eclat = np.maximum(eclat, lisse(1 - ((dx / (r * 2.1)) ** .62 + (dy / (r * 2.1)) ** .62), 0, .10))
    or_ = rgb(.88, .60, .22) * (.8 + .5 * g(x, y, .05))[..., None]
    return mele(c, or_, eclat), h * (1 - .6 * eclat) + eclat * .0012, .07 + .5 * eclat

def nacre(g):
    x, y = metres(1.0, 2.2)
    r = .20
    c, h, brille = np.zeros((N, N, 3), np.float32), np.zeros((N, N), np.float32), np.zeros((N, N), np.float32)
    pris = np.zeros((N, N), bool)
    ondule = g(x, y, .3)
    for rang in range(1, -3, -1):                                            # l'écaille du dessus d'abord : elle cache la suivante
        ry = np.floor(y / (r * .5)) + rang
        cx = (np.floor(x / r - np.mod(ry, 2) * .5) + np.mod(ry, 2) * .5 + .5) * r
        dx, dy = x - cx, (ry + 1) * r * .5 - y
        d = np.hypot(dx, np.maximum(dy, 0)) / (r * .5)
        ici = ~pris & (d < 1.) & (dy > -r * .5)
        a, t = hasard(ry * 3, cx * 40), d
        strie = .5 + .5 * np.cos(t * 34 + ondule * 9 + a * 6)
        phase = .34 * t + a * .30 + ondule * .55 + .52
        irise = .5 + .5 * np.cos(6.2832 * (np.stack([phase, phase + .33, phase + .67], -1)))
        teinte = mele(rgb(.80, .76, .74), irise * rgb(.92, .86, .96) + rgb(.05, .10, .09), .16 + .20 * t) * (.86 + .10 * strie)[..., None]
        teinte = mele(teinte, rgb(.30, .22, .15), lisse(t, .93, 1.) * .85)
        c = np.where(ici[..., None], teinte, c)
        h = np.where(ici, (1 - t ** 2.4) * .0075 + strie * .0002 + dy * .02, h)
        brille = np.where(ici, .55, brille)
        pris |= ici
    return np.where(pris[..., None], c, rgb(.30, .22, .15)), h, brille


# ---------------------------------------------------------------- Sols
def joints(f, large):
    """Creux d'un joint : 0 au fond, 1 sur la pièce ; f est la part parcourue de la pièce, large sa part de joint."""
    return lisse(f, large * .25, large) * lisse(1 - f, large * .25, large)

def plancher(g):
    x, y = metres(.92)
    large, long_ = .168, 1.05
    i = np.floor(x / large)
    v = y + hasard(i, i * 0 + 3) * long_
    j = np.floor(v / long_)
    a = hasard(i, j)
    q, l = x + a * 3.1, y + a * 5.7
    fil, fin = g(q, l, .055, 5, (1, 11)), g(q, l, .007, 3, (1, 26))
    coeur = .5 + .5 * np.sin(q * 190 + fil * 17 + 2.2 * np.sin(l * 2.1 + a * 9))
    c = mele(rgb(.175, .070, .032), rgb(.350, .165, .075), a) * ((.52 + .78 * fil) * (.80 + .28 * coeur) * (.84 + .30 * fin))[..., None]
    k = joints(np.mod(x / large, 1), .05) * joints(np.mod(v / long_, 1), .008)
    for bout in (.030, long_ - .030):                                        # deux chevilles à chaque bout de lame
        for cote in (.24, .76):
            d = np.hypot(np.mod(x, large) - cote * large, np.mod(v, long_) - bout)
            c = mele(c, rgb(.045, .018, .010), 1 - lisse(d, .0046, .0066))
    return c * (.16 + .84 * k)[..., None], k * .0032 + (coeur * .5 + fin) * .0003, .30

def ardoise(g):
    x, y = metres(1.34)
    qy = y / .335
    j = np.floor(qy)
    qx = x / .52 + .5 * np.mod(j, 2) + .18
    a = hasard(np.floor(qx) + 5, j)
    n, b = g(x + a * 3, y + a * 7, .24), 1 - np.abs(2 * g(x + a * 5, y, .11, 5, (2.2, 1)) - 1)
    feuille = np.floor(n * 7) / 7                                            # l'ardoise se clive par feuillets
    c = mele(rgb(.070, .100, .132), rgb(.165, .200, .228), a) * (.62 + .5 * n + .22 * feuille)[..., None] + rgb(.036, .016, .004) * (lisse(b, .7, 1.) * a)[..., None]
    k = joints(np.mod(qx, 1), .030) * joints(np.mod(qy, 1), .046)
    return mele(rgb(.040, .042, .046), c, k), k * .0062 + feuille * .0028 + b * .0010, .22

def mosaique(g):
    x, y = metres(.92)
    t, r = .0178, .46
    cx, cy = (np.floor(x / t) + .5) * t, (np.floor(y / t) + .5) * t
    part, ecaille, pris = np.full((N, N), 9., np.float32), np.zeros((N, N), np.float32), np.zeros((N, N), bool)
    for rang in range(3, -2, -1):
        ry = np.floor(cy / (r * .25)) + rang
        ox = (np.floor(cx / r - np.mod(ry, 2) * .5) + np.mod(ry, 2) * .5 + .5) * r
        l = np.hypot(cx - ox, cy - ry * r * .25 - .02)
        ici = ~pris & (l < r * .5)
        part, ecaille = np.where(ici, l / (r * .5), part), np.where(ici, hasard(ry + 9, ox * 13), ecaille)
        pris |= ici
    a = hasard(cx / t + 3, cy / t)
    palette = np.stack([rgb(.70, .45, .13), rgb(.030, .105, .235), rgb(.42, .60, .54), rgb(.040, .285, .275), rgb(.78, .68, .47)])
    zone = np.digitize(part, (.26, .50, .66, .88))
    c = palette[zone] * (.70 + .62 * a)[..., None]
    c = mele(c, c[..., ::-1] * .9, np.where((a > .93) & (zone == 3), .35, 0).astype(np.float32))
    tourne = (a - .5) * .16                                                  # chaque petite pierre est posée un peu de travers
    u, v = (x - cx) / t, (y - cy) / t
    u, v = u * np.cos(tourne) - v * np.sin(tourne) + .5, u * np.sin(tourne) + v * np.cos(tourne) + .5
    k = joints(np.clip(u, 0, 1), .17) * joints(np.clip(v, 0, 1), .17)
    h = k * .0024 + (a - .5) * .0016 * (u - .5) * k + (hasard(cy / t, cx / t + 8) - .5) * .0016 * (v - .5) * k
    return mele(rgb(.105, .085, .062), c, k), h, .62 * k + .04


FINITIONS = {"Mur_lime": (chaux, 1.5), "Mur_dawn": (aurore, 1.9), "Mur_dusk": (crepuscule, 1.9), "Mur_nacre": (nacre, 1.0),
             "Sol_plank": (plancher, .92), "Sol_slate": (ardoise, 1.34), "Sol_mosaic": (mosaique, .92)}


# ---------------------------------------------------------------- Plaquette
def plaquette(nom):
    peindre, largeur = FINITIONS[nom]
    c, h, brille = peindre(Grain(sum(map(ord, nom))))
    px = (np.arange(N, dtype=np.float32) + .5) / N
    X, Y = np.meshgrid(px, px)
    qx, qy = np.abs(X - .5) - (.5 - BORD - RAYON), np.abs(Y - .5) - (.5 - BORD - RAYON)
    dedans = RAYON - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)      # distance au bord, positive dedans
    chanfrein = .020
    pente = np.clip(1 - dedans / chanfrein, 0, 1)
    relief = h / largeur * 1.5 - pente ** 2 * chanfrein * .55                 # la matière et le chanfrein de la plaquette
    gy, gx = np.gradient(relief.astype(np.float64), 1 / N)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    l = LUMIERE / np.linalg.norm(LUMIERE)
    m = l + np.array([0, 0, 1.])
    m /= np.linalg.norm(m)
    jour = np.clip(n @ l, 0, 1) / l[2]
    reflet = np.clip(n @ m, 0, 1) ** 38 * brille
    balaye = np.exp(-((X * .75 + Y - .62) / .20) ** 2) * brille * .10        # une fenêtre, au loin, sur ce qui brille
    c = c * (.26 + .80 * jour)[..., None] + (reflet * .42 + balaye)[..., None] * rgb(1., .94, .82)
    c = c * (1 - .16 * lisse(np.hypot(X - .42, Y - .38), .25, .75))[..., None]
    s = np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, None) ** (1 / 2.4) - .055)
    a = np.clip(dedans * N + .5, 0, 1)
    ombre = .42 * (1 - lisse(-(RAYON - np.hypot(np.maximum(qx, 0), np.maximum(np.abs(Y - .5 - .008) - (.5 - BORD - RAYON), 0))), -.004, .024))
    total = a + ombre * (1 - a)
    teinte = np.clip(s, 0, 1) * (a / np.maximum(total, 1e-6))[..., None]      # l'ombre est noire
    image = np.concatenate([teinte * total[..., None], total[..., None]], -1).reshape(COTE, FIN, COTE, FIN, 4).mean((1, 3))
    image[..., :3] /= np.maximum(image[..., 3:], 1e-6)
    return Image.fromarray((np.clip(image, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sortie", required=True, type=Path)
    p.add_argument("--seules", default="")
    o = p.parse_args()
    o.sortie.mkdir(parents=True, exist_ok=True)
    for nom in o.seules.split(",") if o.seules else FINITIONS:
        plaquette(nom).save(o.sortie / f"T_UI_{nom}.png", optimize=True)
        print(nom)


if __name__ == "__main__":
    main()
