"""Fabrique les images dont les effets ont besoin : bruits, fissures et fumée. Aucune image importée.

    pip install numpy scipy pillow
    python tools/vfx/textures.py dossier [--taille 256] [--grille 96]

bruits.png   : R volutes, V cellules, B stries le long de U, A grain. Se répète sans raccord ; chaque
               canal couvre 0 à 1 de façon égale, donc un seuil à 0,3 efface exactement 30 % de la surface.
fissure.png  : R distance au bord de la fente, V ordre d'ouverture depuis le centre, B plaque, A relief.
nervure.png  : R distance à la nervure la plus proche (0,12 de l'image au plus), V ordre de pousse depuis le centre.
fumee_a.png  : 64 images d'une bouffée simulée en 3D. R, V, B : lumière venant de droite, du haut, de face.
fumee_b.png  : les mêmes images. R, V, B : lumière venant de gauche, du bas, de derrière. A : épaisseur.
"""
import argparse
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


def fumee(taille, g, rng):
    images = 64
    planche = np.zeros((8 * taille, 8 * taille, 7))
    for i, rho in enumerate(simuler(g, images, rng)):
        t = i / (images - 1)
        case = eclairer(rho, taille, .05 * t + .9 * max(t - .62, 0) ** 1.4)
        marge = np.clip(np.minimum(np.arange(taille), np.arange(taille)[::-1]) / (taille * .05), 0, 1)
        case[..., 6] *= marge[:, None] * marge[None, :]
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
    lire.add_argument("--sans-fumee", action="store_true")
    o = lire.parse_args()
    o.dossier.mkdir(parents=True, exist_ok=True)
    ecrire(o.dossier / "bruits.png", bruits(512, np.random.default_rng(HASARD)))
    ecrire(o.dossier / "fissure.png", fissure(1024, np.random.default_rng(HASARD + 4)))
    ecrire(o.dossier / "nervure.png", nervure(512, np.random.default_rng(HASARD + 5)))
    if not o.sans_fumee:
        a, b = fumee(o.taille, o.grille, np.random.default_rng(HASARD + 2))
        ecrire(o.dossier / "fumee_a.png", a)
        ecrire(o.dossier / "fumee_b.png", b)


if __name__ == "__main__":
    main()
