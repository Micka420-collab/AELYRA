"""Fabrique les images dont les effets ont besoin : bruits, fissures et fumée. Aucune image importée.

    pip install numpy scipy pillow
    python tools/vfx/textures.py dossier [--taille 256] [--grille 96]

bruits.png   : R volutes, V cellules, B stries le long de U, A grain. Se répète sans raccord ; chaque
               canal couvre 0 à 1 de façon égale, donc un seuil à 0,3 efface exactement 30 % de la surface.
fissure.png  : R distance au bord de la fente, V ordre d'ouverture depuis le centre, B plaque, A relief.
dalles.png   : un sol brisé depuis son centre. R distance au joint (0,04 de l'image au plus), V hasard de la dalle,
               B et A : où est le milieu de la dalle, en partant du point lu (0,5 : ici même, ±0,25 de l'image au plus).
strates.png  : la terre vue en tranche, 13 couches ; se répète sans raccord. R ton, V et B pentes du relief le long de U et
               de V (0,5 : plat, ±2 au plus), A joints : 1 au milieu d'un joint par où la lumière passe, 0,58 d'un joint fermé.
clivage.png  : le dessus d'un feuillet fendu ; se répète sans raccord. R ton, V et B pentes, A fentes fines.
nervure.png  : R distance à la nervure la plus proche (0,12 de l'image au plus), V ordre de pousse depuis le centre.
fumee_a.png  : 64 images d'une bouffée simulée en 3D. R, V, B : lumière venant de droite, du haut, de face.
fumee_b.png  : les mêmes images. R, V, B : lumière venant de gauche, du bas, de derrière. A : épaisseur.
terre_a.png, terre_b.png : même principe, pour un jet de terre qui monte d'un coup puis retombe.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

HASARD = 1713  # une seule graine : les images sortent identiques à chaque fois


def egaliser(a):
    ordre = np.argsort(a, axis=None, kind="stable")
    rendu = np.empty(a.size)
    rendu[ordre] = np.linspace(0, 1, a.size)
    return rendu.reshape(a.shape)


def spectre(rng, n, poids):
    """Bruit façonné par ses fréquences : il se répète sans raccord."""
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    return np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * poids(fx, fy)).real


def bruits(n, rng):
    r = lambda x, y: np.sqrt(x * x + y * y)  # noqa: E731
    volutes = spectre(rng, n, lambda x, y: np.where(r(x, y) < 1.5, 0, 1 / np.maximum(r(x, y), 1) ** 1.75))
    pts = rng.random((56, 2))
    tous = np.concatenate([pts + (i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    yx = np.stack(np.meshgrid(*[(np.arange(n) + .5) / n] * 2, indexing="ij"), -1)
    d, _ = cKDTree(tous).query(yx.reshape(-1, 2), k=2)
    cellules = (d[:, 1] - d[:, 0]).reshape(n, n)
    stries = spectre(rng, n, lambda x, y: np.exp(-(x / 2.2) ** 2) * (np.abs(y) > 1.5) / np.maximum(np.abs(y), 1) ** .55 * np.exp(-(y / 95) ** 2))
    grain = spectre(rng, n, lambda x, y: np.clip(r(x, y) / (n * .35), 0, 1) ** 1.5)
    return np.stack([egaliser(c) for c in (volutes, cellules, stries, grain)], -1)


def fissure(n, rng):
    """Une couture maîtresse le long de U, des branches qui en partent, et les plaques qu'elles séparent."""
    traits = []

    def marcher(p, cap, long, large, ordre, niveau):
        pas, reste, virage = .006, long, 0.
        while reste > 0 and np.abs(p).max() < .97:
            virage = virage * .82 + rng.normal(0, .17 + .05 * niveau)
            a = cap + virage * .8
            q = p + np.array([np.cos(a), np.sin(a)]) * pas
            f = max(reste / long, 0)
            traits.append((p, q, large * f ** .75 + .0012, ordre))
            if niveau < 3 and rng.random() < (.085 if niveau == 0 else .06):
                cote = rng.choice([-1, 1])
                marcher(q, a + cote * rng.uniform(.5, 1.25), reste * rng.uniform(.28, .62), large * f * .52, ordre, niveau + 1)
            ordre += pas
            reste -= pas
            p = q

    for cap, long, large in ((0, .93, .030), (np.pi, .90, .030), (1.15, .50, .014), (-1.32, .46, .013), (2.1, .43, .012), (-2.2, .52, .014)):
        marcher(np.zeros(2), cap, long, large, 0., 0 if abs(np.sin(cap)) < .1 else 1)
    a = np.array([t[0] for t in traits])
    b = np.array([t[1] for t in traits])
    large, ordre = np.array([t[2] for t in traits]), np.array([t[3] for t in traits])
    yx = (np.arange(n) + .5) / n * 2 - 1
    y, x = np.meshgrid(yx, yx, indexing="ij")
    p = np.stack([x, y], -1).reshape(-1, 2)
    grosse = spectre(rng, n, lambda u, v: 1 / np.maximum(np.sqrt(u * u + v * v), 6) ** 1.3)
    grosse = (grosse / np.abs(grosse).max()).reshape(-1)
    arbre = cKDTree((a + b) / 2)
    _, voisins = arbre.query(p, k=10)
    dist, quand = np.full(len(p), 9.), np.zeros(len(p))
    for k in range(voisins.shape[1]):
        i = voisins[:, k]
        ba = b[i] - a[i]
        t = np.clip(((p - a[i]) * ba).sum(1) / (ba * ba).sum(1), 0, 1)
        d = np.linalg.norm(p - a[i] - t[:, None] * ba, axis=1) - large[i] * (1 + .55 * grosse)
        mieux = d < dist
        dist, quand = np.where(mieux, d, dist), np.where(mieux, ordre[i], quand)
    dalles = rng.uniform(-1.1, 1.1, (90, 2)) * (1, .8)
    _, dalle = cKDTree(dalles).query(p + .05 * np.stack([grosse, grosse[::-1]], -1))
    teinte = rng.random(len(dalles))[dalle].reshape(n, n)
    relief = egaliser(grosse.reshape(n, n))
    return np.stack([np.clip(.5 + dist.reshape(n, n) * 5, 0, 1), np.clip(quand.reshape(n, n), 0, 1), teinte, relief], -1)


def dalles(n, rng):
    """Un dallage qui a reçu un coup au milieu : petites plaques au centre, grandes au bord. Chaque point connaît le milieu de sa dalle."""
    pts = [np.zeros(2)]
    for r, combien in ((.10, 6), (.195, 9), (.30, 12), (.425, 14), (.57, 16), (.735, 18), (.92, 21), (1.12, 25), (1.34, 28)):
        a = (np.arange(combien) + rng.uniform(-.30, .30, combien) + rng.random()) / combien * 2 * np.pi
        ray = r * rng.uniform(.88, 1.12, combien)
        pts += list(np.stack([np.cos(a), np.sin(a)], 1) * ray[:, None])
    pts = np.array(pts)
    yx = (np.arange(n) + .5) / n * 2 - 1
    y, x = np.meshgrid(yx, yx, indexing="ij")
    p = np.stack([x, y], -1).reshape(-1, 2)
    pli = np.stack([spectre(rng, n, lambda u, v: 1 / np.maximum(np.sqrt(u * u + v * v), 5) ** 1.5).reshape(-1) for _ in range(2)], -1)
    pli *= .016 / np.abs(pli).max()  # un joint de pierre cassée n'est jamais droit
    q = p + pli * np.minimum(np.hypot(*p.T) * 4, 1)[:, None]
    _, v = cKDTree(pts).query(q, k=7)
    c = pts[v[:, 0]]
    bord = np.full(len(q), 9.)
    for k in range(1, 7):
        autre = pts[v[:, k]]
        d = autre - c
        bord = np.minimum(bord, (((c + autre) / 2 - q) * d).sum(1) / np.linalg.norm(d, axis=1))
    hasard = rng.permutation(np.linspace(.04, .96, len(pts)))[v[:, 0]]
    milieu = .5 + (c - p) / 2 / .5  # en part d'image, de -.25 à .25
    return np.stack([np.clip(bord / 2 / .04, 0, 1), hasard, milieu[:, 0], milieu[:, 1]], -1).reshape(n, n, 4)


def unir(a):
    return a / np.abs(a).max()


def pentes(h, metres):
    """Pentes d'une hauteur en mètres, sur une image qui se répète tous les `metres` ; codées 0,5 ± pente / 4."""
    pas = metres / len(h)
    return [np.clip(.5 + (np.roll(h, -1, k) - np.roll(h, 1, k)) / (8 * pas), 0, 1) for k in (1, 0)]


def strates(n, rng, metres=.8, couches=13):
    """La terre vue en tranche : des couches d'épaisseurs inégales, chacune rompue en blocs plus ou moins en retrait."""
    frequences = np.arange(n // 2 + 1)
    ligne = lambda f, p: unir(np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * np.where(frequences < 1, 0, 1 / np.maximum(frequences, f) ** p), n))  # noqa: E731
    v, u = np.meshgrid((np.arange(n) + .5) / n, np.arange(n), indexing="ij")
    epais = np.exp(rng.normal(0, .60, couches))
    epais /= epais.sum()
    fort = np.where(rng.permutation(couches) < couches * .4, 1., .58)  # joints par où la lumière peut passer
    clair = rng.permutation(np.linspace(0, 1, couches))
    pli = .022 * ligne(2, 1.9)
    bords = np.stack([np.cumsum(epais)[i] - epais[i] + pli + .16 * epais[i] * ligne(3, 1.3) + .0018 * ligne(14, .8) for i in range(couches)])
    lamine = unir(spectre(rng, n, lambda x, y: np.exp(-(x / 9) ** 2) * (np.abs(y) > 6) / np.maximum(np.abs(y), 6) ** .45 * np.exp(-(y / 210) ** 2)))
    gros = unir(spectre(rng, n, lambda x, y: 1 / np.maximum(np.hypot(x, y), 5) ** 1.35 * (np.hypot(x, y) > 1.5)))
    grain = unir(spectre(rng, n, lambda x, y: np.clip(np.hypot(x, y) / (n * .22), 0, 1) ** 1.2 * np.exp(-(np.hypot(x, y) / (n * .42)) ** 4)))
    h, ton, joint = (np.zeros((n, n)) for _ in range(3))
    for i in range(couches):
        haut = np.roll(bords, -1, 0)[i] + (i == couches - 1) - bords[i]
        reste = (v - bords[i][u]) % 1
        dans = reste < haut[u]
        f = reste / haut[u]
        nb = int(np.clip(round(.30 / epais[i]), 3, 12))  # une couche mince se rompt plus souvent
        coupe = (np.arange(nb) + rng.uniform(-.34, .34, nb)) / nb
        x = (u + .5) / n + .05 * (f - .5) * epais[i] * rng.uniform(-1, 1) * 4 + .008 * gros
        d = (x[..., None] - coupe) % 1
        place = d.argmin(-1)                              # le bloc commence à la dernière cassure passée
        larg = (np.roll(coupe, -1) - coupe) % 1
        dx = d.min(-1)
        cote = np.minimum(dx, larg[place] - dx)
        arete = np.clip(1 - np.minimum(reste, haut[u] - reste) / .012, 0, 1)
        travers = np.clip(1 - cote / .006, 0, 1) * rng.uniform(.25, 1, nb)[place]
        bloc = -.017 * rng.random(nb)[place] ** 1.3 + .055 * rng.normal(0, 1, nb)[place] * (dx - larg[place] / 2) - .010 * rng.random()
        ici = bloc - .021 * arete ** 2 - .012 * travers ** 2
        t = .15 + .60 * clair[i] + .13 * (rng.random(nb)[place] - .5) + .08 * (f - .5)
        l = np.maximum(np.clip(1 - reste / .05, 0, 1) * fort[i], np.clip(1 - (haut[u] - reste) / .05, 0, 1) * fort[(i + 1) % couches])
        h, ton, joint = np.where(dans, ici, h), np.where(dans, t * (1 - .5 * arete ** 1.5) * (1 - .3 * travers), ton), np.where(dans, l, joint)
    h = h + .0040 * gros + .0013 * lamine + .0007 * grain
    floue = lambda s: ndimage.gaussian_filter(h, n * s, mode="wrap")  # noqa: E731
    usure, ombre = np.clip((h - floue(.010)) / .010, 0, 1), np.clip((h - floue(.030)) / .016, -1, 0)
    ton = np.clip(ton + .08 * lamine + .10 * gros + .05 * grain + .17 * usure + .20 * ombre, 0, 1)
    return np.stack([ton, *pentes(h * metres / .8, metres), joint], -1)


def clivage(n, rng, metres=.8):
    """Le dessus d'un feuillet fendu : des éclats plats qui se recouvrent, comme sur un silex taillé."""
    y, x = np.meshgrid(*[(np.arange(n) + .5) / n] * 2, indexing="ij")
    gros = unir(spectre(rng, n, lambda a, b: 1 / np.maximum(np.hypot(a, b), 5) ** 1.35 * (np.hypot(a, b) > 1.5)))
    fin = unir(spectre(rng, n, lambda a, b: 1 / np.maximum(np.hypot(a, b), 24) ** 1.1 * (np.hypot(a, b) > 6)))
    grain = unir(spectre(rng, n, lambda a, b: np.clip(np.hypot(a, b) / (n * .22), 0, 1) ** 1.2 * np.exp(-(np.hypot(a, b) / (n * .42)) ** 4)))
    h, ton = np.zeros((n, n)), np.full((n, n), .5)
    combien = 85
    for k in range(combien):
        c, taille = rng.random(2), rng.uniform(.07, .30) * (1.25 - .7 * k / combien)
        dx, dy = (x - c[0] + .5) % 1 - .5 + .008 * gros, (y - c[1] + .5) % 1 - .5 + .008 * fin
        cotes = rng.integers(5, 8)
        a = (np.arange(cotes) + rng.uniform(-.35, .35, cotes)) / cotes * 2 * np.pi + rng.random()
        d = np.max([np.cos(q) * dx + np.sin(q) * dy - taille * rng.uniform(.55, 1) for q in a], 0)
        penche = rng.normal(0, .045, 2)
        h = np.where(d < 0, -.022 * rng.random() + penche[0] * dx + penche[1] * dy, h)
        ton = np.where(d < 0, .5 + .22 * (rng.random() - .5), ton)
    pts = rng.random((16, 2))
    tous = np.concatenate([pts + (i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    q = np.stack([y + .02 * gros, x + .02 * np.roll(gros, n // 3, 0)], -1).reshape(-1, 2)
    dd, _ = cKDTree(tous).query(q, k=2)
    fente = np.clip(1 - (dd[:, 1] - dd[:, 0]).reshape(n, n) / .030, 0, 1) * np.clip((np.roll(gros, n // 2, 1) + .35) * 2.2, 0, 1)
    h = h + .0045 * gros + .0016 * fin + .0006 * grain - .010 * np.clip(fente * 2 - 1, 0, 1)
    floue = lambda s: ndimage.gaussian_filter(h, n * s, mode="wrap")  # noqa: E731
    usure, ombre = np.clip((h - floue(.008)) / .007, 0, 1), np.clip((h - floue(.025)) / .014, -1, 0)
    ton = np.clip(ton + .16 * gros + .10 * fin + .06 * grain + .22 * usure + .22 * ombre - .25 * np.clip(fente * 3 - 2, 0, 1), 0, 1)
    return np.stack([ton, *pentes(h, metres), fente], -1)


def nervure(n, rng):
    """Des nervures de feuille qui cherchent la lumière : chaque point attire le brin le plus proche, puis s'éteint une fois atteint."""
    a = rng.random((1500, 2)) * 2 - 1
    a = a[np.hypot(*a.T) < .93]
    noeuds, parent, long = [np.zeros(2)], [0], [0.]
    pas, atteint = .016, .040
    while len(a) and len(noeuds) < 9000:
        d, i = cKDTree(np.array(noeuds)).query(a)
        a, d, i = a[d > atteint], d[d > atteint], i[d > atteint]
        if not len(a):
            break
        base, avant = np.array(noeuds), len(noeuds)
        for k in np.unique(i):
            v = a[i == k] - base[k]
            v = (v / np.linalg.norm(v, axis=1)[:, None]).sum(0) + rng.normal(0, .10, 2)
            q = base[k] + v / max(np.linalg.norm(v), 1e-6) * pas
            if np.linalg.norm(base - q, axis=1).min() > pas * .45:  # jamais deux fois le même brin
                noeuds.append(q)
                parent.append(int(k))
                long.append(long[k] + pas)
        if len(noeuds) == avant:
            break
    p, q, l = np.array(noeuds), np.array(noeuds)[parent], np.array(long)
    yx = (np.arange(n) + .5) / n * 2 - 1
    y, x = np.meshgrid(yx, yx, indexing="ij")
    pts = np.stack([x, y], -1).reshape(-1, 2)
    _, voisins = cKDTree((p + q) / 2).query(pts, k=6)
    dist, quand = np.full(len(pts), 9.), np.zeros(len(pts))
    for k in range(voisins.shape[1]):
        i = voisins[:, k]
        ba = q[i] - p[i]
        t = np.clip(((pts - p[i]) * ba).sum(1) / np.maximum((ba * ba).sum(1), 1e-9), 0, 1)
        d = np.linalg.norm(pts - p[i] - t[:, None] * ba, axis=1)
        mieux = d < dist
        dist, quand = np.where(mieux, d, dist), np.where(mieux, l[i] - t * pas, quand)
    # la distance est rendue en part d'image (0 à 1 d'un bord à l'autre), soit la moitié d'un repère de -1 à 1
    r = np.clip(dist / 2 / .12, 0, 1).reshape(n, n)
    return np.stack([r, np.clip(quand / l.max(), 0, 1).reshape(n, n), np.zeros((n, n)), np.ones((n, n))], -1)


# ---- fumée : un vrai fluide, dans une boîte, sans bibliothèque
def simuler(g, images, rng):
    z, y, x = np.meshgrid(*[(np.arange(g) + .5) / g * 2 - 1] * 3, indexing="ij")  # z en haut, x à droite, y vers le fond
    k = np.fft.fftfreq(g) * 2 * np.pi
    kr = np.fft.rfftfreq(g) * 2 * np.pi
    kz, ky, kx = np.meshgrid(k, k, kr, indexing="ij")
    k2 = kx * kx + ky * ky + kz * kz
    k2[0, 0, 0] = 1

    def projeter(v, souffle=None):
        """Rend l'air incompressible, sauf là où l'explosion pousse."""
        f = [np.fft.rfftn(c) for c in v]
        div = f[0] * kz + f[1] * ky + f[2] * kx
        if souffle is not None:
            div = div + 1j * np.fft.rfftn(souffle - souffle.mean()) * 2 / g
        return [np.fft.irfftn(c - div / k2 * q, s=(g, g, g), axes=(0, 1, 2)) for c, q in zip(f, (kz, ky, kx))]

    def bruit3(e, pic):
        s = np.sqrt(k2) * g / (2 * np.pi)
        return [np.fft.irfftn(np.fft.rfftn(rng.standard_normal((g, g, g))) * np.exp(-((s - pic) / (pic * .55)) ** 2), s=(g, g, g), axes=(0, 1, 2)) * e for _ in range(3)]

    norme = lambda v: [c / np.sqrt(sum(q * q for q in v)).mean() for c in v]  # noqa: E731
    r = np.sqrt(x * x + y * y + (z + .22) ** 2)
    bosses = bruit3(1, 6)[0]
    bosses /= np.abs(bosses).max()
    rho = np.clip((.24 + .12 * bosses - r) / .05, 0, 1)
    turb = [a + .8 * b for a, b in zip(norme(projeter(bruit3(1, 3))), norme(projeter(bruit3(1, 8))))]
    elan = np.exp(-(r / .42) ** 2)
    v = [turb[0] * elan * 1.7 + .9 * elan, turb[1] * elan * 1.7, turb[2] * elan * 1.7]
    grille = np.stack(np.meshgrid(*[np.arange(g, dtype=float)] * 3, indexing="ij"))
    bord = np.clip((1 - np.maximum(np.maximum(np.abs(x), np.abs(y)), np.abs(z))) / .10, 0, 1)
    rendu, dt = [], 1 / images
    for i in range(images):
        rendu.append(rho.copy())
        t = i / images
        for _ in range(2 if t < .2 else 1):  # l'explosion va vite : deux petits pas valent mieux qu'un grand
            pas = dt * (.8 if t < .2 else 1.35)
            dz, dy, dx = ([np.gradient(c, axis=a) * g / 2 for a in range(3)] for c in v)
            tour = [dy[2] - dx[1], dx[0] - dz[2], dz[1] - dy[0]]  # z, y, x : relance les petits tourbillons
            force = np.sqrt(sum(c * c for c in tour)) + 1e-9
            pente = np.gradient(force)
            long = np.sqrt(sum(c * c for c in pente)) + 1e-9
            nz, ny, nx = (c / long for c in pente)
            eps = .055 * pas
            v = [v[0] + eps * (nx * tour[1] - ny * tour[2]) + .35 * pas * rho, v[1] + eps * (nz * tour[2] - nx * tour[0]), v[2] + eps * (ny * tour[0] - nz * tour[1])]
            souffle = 15 * np.exp(-(t / .10) ** 2) * np.clip(rho, 0, 1) * (1 + .8 * bosses)
            v = projeter([c * bord for c in v], souffle)
            ech = pas * g / 2
            depart = grille - np.stack(v) * ech
            rho = np.clip(ndimage.map_coordinates(rho, depart, order=1, mode="constant"), 0, None) * bord ** .15
            v = [ndimage.map_coordinates(c, depart, order=1, mode="wrap") * (1 - (1.1 if t > .2 else .5) * pas) for c in v]
    return rendu


def eclairer(rho, taille, vide):
    """Lumière reçue depuis six côtés, pour que la fumée réagisse aux lampes du jeu."""
    g = rho.shape[0]
    k = 16. / g
    rho = np.clip(rho - vide, 0, None)
    vue = np.exp(-k * (np.cumsum(rho, 1) - rho / 2))  # on regarde vers le fond (axe 1)
    poids = rho * vue
    masse = poids.sum(1) + 1e-6
    faces = []
    for axe, sens in ((2, 1), (0, 1), (1, -1), (2, -1), (0, -1), (1, 1)):  # droite, haut, face, gauche, bas, derrière
        a = np.flip(rho, axe) if sens > 0 else rho
        ombre = np.cumsum(a, axe) - a / 2
        ombre = np.flip(ombre, axe) if sens > 0 else ombre
        lumiere = .82 * np.exp(-k * .75 * ombre) + .18 * np.exp(-k * .16 * ombre)
        faces.append((poids * lumiere).sum(1) / masse)
    image = np.stack(faces + [1 - np.exp(-k * rho.sum(1))], -1)[::-1]
    pilote = [ndimage.zoom(image[..., c], taille / g, order=3) for c in range(7)]
    return np.clip(np.stack(pilote, -1), 0, 1)


def jaillir(g, images, rng):
    """Un coup au sol : la terre part en doigts, chacun traîne sa poussière, une jupe roule au ras du sol, puis tout retombe.
    Les trajectoires sont exactes ; le sol est au bas de l'image."""
    doigts, grains, m, k, poids, haut = 30, 8, 190, 3.2, 4.6, 1.9
    n = doigts * grains
    angle, tour, elan = np.sqrt(rng.random(doigts)) * .86, rng.uniform(0, 2 * np.pi, doigts), rng.uniform(.38, 1, doigts)
    angle = np.repeat(angle, grains) + rng.normal(0, .055, n)
    tour, elan = np.repeat(tour, grains) + rng.normal(0, .10, n), np.repeat(elan * 9.4 * (1 - .40 * (angle[::grains] / .9) ** 2), grains) * rng.uniform(.55, 1.04, n)
    v = np.stack([np.cos(angle), np.sin(angle) * np.sin(tour), np.sin(angle) * np.cos(tour)], 1) * elan[:, None]  # z, y, x
    pied = np.stack([np.zeros(n), *rng.normal(0, .060, (2, n))], 1)
    gros, part = rng.uniform(.009, .026, n), np.repeat(rng.uniform(0, .05, doigts), grains) + rng.uniform(0, .02, n)
    cap, roule = rng.uniform(0, 2 * np.pi, m), rng.uniform(.6, 2.9, m)
    leve, retard = rng.uniform(.02, .34, m) ** 1.25, rng.uniform(0, .10, m)
    flou = lambda pas: unir(ndimage.gaussian_filter(rng.standard_normal((g, g, g)), pas, mode="wrap"))  # noqa: E731
    voile = flou(g / 30) + .65 * flou(g / 64)
    remous = np.stack([flou(g / 13) + .55 * flou(g / 34) for _ in range(3)])  # ce qui roule les bords en volutes
    place = np.indices((g, g, g), dtype=float)
    tailles = np.array([.012, .022, .040, .070, .115, .17])

    def ou(s):
        return pied[:, None] + v[:, None] * ((1 - np.exp(-k * s)) / k)[..., None] - np.array([.5 * poids, 0, 0]) * (s ** 2)[..., None]

    def image(i):
        t = i / (images - 1)
        age = np.clip(t - part, 0, None)[:, None]
        s = age * np.linspace(1, 0, 34) ** 1.6                          # la motte, puis sa traîne jusqu'au sol
        vieux, q = age - s, ou(s)
        vit = v[:, None] * np.exp(-k * s)[..., None] - np.array([poids, 0, 0]) * s[..., None]
        q = q + vit * (.24 * (1 - np.exp(-5 * vieux)) / 5)[..., None] - np.array([.30, 0, 0]) * (vieux ** 1.3)[..., None]
        sol = q[..., 0] < .015
        q[..., 0] = np.maximum(q[..., 0], .015)
        motte = vieux < 1e-6
        ray = np.where(motte, gros[:, None] * (1 - .4 * t), gros[:, None] + .125 * (1 - np.exp(-1.6 * vieux)))
        masse = np.where(motte, 1.7 * (1 - .7 * t), .23 * np.exp(-(vieux / .36) ** 1.2) * (.25 + .75 * np.exp(-s / .22))) * (age > 0)
        masse = np.where(sol & (age > .2), masse * .25, masse)
        a = np.clip(t - retard, 0, None)
        loin = roule * (1 - np.exp(-3.8 * a)) / 3.8
        jupe = np.stack([.03 + leve * (1 - np.exp(-3 * a)), np.sin(cap) * loin, np.cos(cap) * loin], 1)
        p, r = np.concatenate([q.reshape(-1, 3), jupe]), np.concatenate([ray.ravel(), .035 + .15 * (1 - np.exp(-2.2 * a))])
        w = np.concatenate([masse.ravel(), .42 * np.exp(-2.4 * a) * (a > 0)])
        case = np.stack([p[:, 0] / haut * g, (p[:, 1] / haut + .5) * g, (p[:, 2] / haut + .5) * g], 1).astype(int)
        bon = (w > 1e-3) & np.all((case >= 0) & (case < g), 1)
        bac = np.abs(np.log(np.maximum(r, 1e-4)[:, None] / tailles)).argmin(1)
        rho = np.zeros((g, g, g))
        for b, taille in enumerate(tailles):
            qui = bon & (bac == b)
            if qui.any():
                sigma = max(taille * g / haut, .55)
                grille = np.bincount(np.ravel_multi_index(case[qui].T, (g, g, g)), w[qui], g ** 3).reshape(g, g, g)
                rho += ndimage.gaussian_filter(grille, sigma, truncate=2.6) * 15.75 * sigma ** 3
        tordu = place + np.roll(remous, int(t * g * .16), 1) * (g * (.010 + .085 * t ** .6))
        rho = ndimage.map_coordinates(rho, tordu, order=1, mode="nearest")
        rho = np.clip(rho * np.clip(1 + (.35 + .75 * t) * np.roll(voile, int(t * g * .12), 0), .10, 2.4), 0, 2.2)
        ronge = (.07 + .30 * t ** .8) * np.clip(1 + 1.5 * np.roll(voile, int(t * g * .20), 0), .10, 3)  # l'air mange la poussière par les creux
        return np.clip(rho * 1.15 - ronge, 0, 1.7) * (1 - .55 * np.clip((t - .20) / .8, 0, 1)) * (1 - .95 * np.clip((t - .55) / .45, 0, 1) ** 1.3)

    with ThreadPoolExecutor(4) as equipe:
        return list(equipe.map(image, range(images)))


def fumee(taille, g, rng, scene=simuler):
    images = 64
    planche = np.zeros((8 * taille, 8 * taille, 7))
    for i, rho in enumerate(scene(g, images, rng)):
        t = i / (images - 1)
        case = eclairer(rho, taille, .05 * t + .9 * max(t - .62, 0) ** 1.4 if scene is simuler else .03 * t)
        marge = np.clip(np.minimum(np.arange(taille), np.arange(taille)[::-1]) / (taille * .05), 0, 1)
        case[..., 6] *= marge[None, :] * (marge[:, None] if scene is simuler else np.where(np.arange(taille) < taille / 2, marge, 1)[:, None])
        y, x = divmod(i, 8)
        planche[y * taille:(y + 1) * taille, x * taille:(x + 1) * taille] = case
    return planche[..., [0, 1, 2, 6]], planche[..., [3, 4, 5, 6]]


def ecrire(chemin, a):
    Image.fromarray(np.round(np.clip(a, 0, 1) * 255).astype("u1"), "RGBA").save(chemin, optimize=True)
    print(chemin.name, a.shape[1], "x", a.shape[0], chemin.stat().st_size // 1024, "Ko")


def main():
    lire = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    lire.add_argument("dossier", type=Path)
    lire.add_argument("--taille", type=int, default=256, help="côté d'une image de fumée")
    lire.add_argument("--grille", type=int, default=96, help="finesse de la simulation")
    lire.add_argument("--seul", nargs="+", metavar="IMAGE", help="ne refaire que ces images, par exemple : --seul dalles terre")
    o = lire.parse_args()
    o.dossier.mkdir(parents=True, exist_ok=True)
    faire = {"bruits": (bruits, 512, 0), "fissure": (fissure, 1024, 4), "dalles": (dalles, 1024, 6), "strates": (strates, 1024, 7), "clivage": (clivage, 1024, 8), "nervure": (nervure, 512, 5)}
    nuages = {"fumee": (simuler, 2), "terre": (jaillir, 9)}
    inconnues = set(o.seul or ()) - set(faire) - set(nuages)
    if inconnues:
        lire.error("image inconnue : " + ", ".join(sorted(inconnues)))
    for nom, (f, n, graine) in faire.items():
        if not o.seul or nom in o.seul:
            ecrire(o.dossier / f"{nom}.png", f(n, np.random.default_rng(HASARD + graine)))
    for nom, (scene, graine) in nuages.items():
        if not o.seul or nom in o.seul:
            for lettre, image in zip("ab", fumee(o.taille, o.grille, np.random.default_rng(HASARD + graine), scene)):
                ecrire(o.dossier / f"{nom}_{lettre}.png", image)


if __name__ == "__main__":
    main()
