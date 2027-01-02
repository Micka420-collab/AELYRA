"""Le demi-manteau du Bretteur : un patron en éventail, ouvert sur l'épaule gauche, et sa capuche tombée."""
from __future__ import annotations

import dataclasses

import numpy as np

from .couture import LAINE, Vetement, echantillonne, maille
from .visage import lisse

# part d'un cercle plein selon l'angle autour du cou : près de 1 l'étoffe fait des plis profonds, plus bas elle reste lisse
AMPLE = ((-310, .80), (-250, 1.10), (-232, 1.12), (-190, .98), (-140, .84), (-104, .74), (-70, .62), (0, .60), (75, .60))
R0 = 13.6  # rayon de l'encolure sur le patron
COL = np.array([0.0, .9, 150.2])  # centre de l'encolure sur le corps
RAYON_COL = 9.4
EPAULE = 9.5  # longueur cousue sur l'épaule gauche
# longueur du patron depuis l'encolure, selon l'angle autour du cou : 0 devant, négatif à droite, 180 derrière.
# Le patron commence devant l'épaule gauche, passe sur la poitrine et l'épaule droite, puis fait le dos.
BORD = [(64, 8), (45, 13), (20, 17), (0, 19), (-25, 21), (-50, 22.5), (-75, 23), (-96, 23.5), (-101, 27), (-106, 62), (-111, 86), (-118, 90), (-140, 95),
        (-165, 102), (-190, 109), (-215, 115), (-233, 119), (-241, 119), (-245, 112), (-247, 70), (-248, 30), (-248.5, 6)]


def _tour():
    q = np.array(AMPLE, float)
    a = np.arange(-310, 76, 1.0)
    w = np.interp(a, q[:, 0], q[:, 1])
    th = np.r_[0, np.cumsum(.5 * (w[1:] + w[:-1]))]
    return a, np.radians(th - np.interp(0, a, th))


def vers_patron(phi):
    """Angle autour du cou (degrés) vers angle du patron (radians)."""
    return np.interp(phi, *_tour())


def vers_cou(th):
    a, b = _tour()
    return np.interp(th, b, a)


def contour(h):
    """Contour du patron, dans l'ordre : encolure d'abord, puis le bord bas au retour."""
    b = np.array(BORD, float)
    phi = b[:, 0]
    th = vers_patron(phi)
    r = R0 + b[:, 1]
    bas = np.column_stack([r * np.sin(th), -r * np.cos(th)])
    a = vers_patron(np.linspace(phi[0], phi[-1], 400))
    col = np.column_stack([R0 * np.sin(a), -R0 * np.cos(a)])
    n = int(round(np.linalg.norm(np.diff(col, axis=0), axis=1).sum() / h)) + 1
    haut = echantillonne(col, n)
    # le bord bas est adouci avant d'être découpé à pas égal
    from personnages.maillage import courbe

    l = np.linalg.norm(np.diff(bas, axis=0), axis=1)
    fin = courbe(bas, pas=.4, ferme=False, tension=.5) if l.min() > 0 else bas
    m = max(int(round(np.linalg.norm(np.diff(fin, axis=0), axis=1).sum() / h)), 8)
    bas = echantillonne(fin, m + 1)
    return haut, bas


def _profil(obstacle, phi, col, jeu, longueur, bras=True):
    """Ligne de chute à l'angle phi : elle suit le dessus du corps, puis pend. Rend (rho, z) tous les 0,5 cm."""
    d = np.array([np.sin(phi), -np.cos(phi)])
    rho = np.arange(0, 60, .5)
    z = np.arange(col[2] + 6, 20, -.5)
    R, Z = np.meshgrid(rho, z, indexing="ij")
    p = np.column_stack([col[0] + R.ravel() * d[0], col[1] + R.ravel() * d[1], Z.ravel()])
    s = obstacle.lit(p)[0].reshape(R.shape)
    dans = s < jeu
    haut = np.where(dans.any(1), z[np.argmax(dans, 1)], -1)
    # le dernier rayon où quelque chose porte au-dessus de la taille
    porte = haut > 118
    bord = rho[np.flatnonzero(porte)[-1]] if porte.any() else 10
    if not bras:
        bord = min(bord, 21)
    return rho, haut, bord


def place(obstacle, P, jeu=2.2, plis=11, graine=3):
    """Pose le patron autour du corps sans le toucher : chaque rayon suit les épaules, puis tombe droit."""
    rng = np.random.default_rng(graine)
    r = np.linalg.norm(P, axis=1)
    th = np.arctan2(P[:, 0], -P[:, 1])
    # l'angle du patron fait plus d'un tour : on le déroule depuis le début du bord
    th = np.where(th > float(vers_patron(66.0)) + 1e-3, th - 2 * np.pi, th)
    phi = np.radians(vers_cou(th))
    X = np.zeros((len(P), 3))
    table = np.radians(np.arange(-290, 72, 3.0))
    L = np.arange(0, 140, .5)
    C = np.zeros((len(table), len(L), 2))
    for k, a in enumerate(table):
        rho, haut, bord = _profil(obstacle, a, COL, jeu, 130)
        x, z = [RAYON_COL], [COL[2] + .5]
        q = RAYON_COL
        while len(x) < len(L):
            if q < bord:
                h = np.interp(q + .5, rho, np.where(haut > 0, haut, z[-1]))
                if h < 0 or h > z[-1]:
                    h = z[-1]
                dz = z[-1] - h
                if dz > .45:
                    # pente forte : on descend d'abord
                    q += .12
                    z.append(z[-1] - .48)
                else:
                    q += np.sqrt(max(.25 - dz * dz, .01))
                    z.append(h)
                x.append(q)
            else:
                x.append(q + .06)
                q += .06
                z.append(z[-1] - .496)
        C[k, :, 0], C[k, :, 1] = x, z
    from scipy.ndimage import gaussian_filter1d, map_coordinates

    C = gaussian_filter1d(C, 1.0, axis=0, mode="nearest")
    i = (phi - table[0]) / (table[1] - table[0])
    j = (r - R0) / .5
    rho = map_coordinates(C[..., 0], [i, j], order=1, mode="nearest")
    z = map_coordinates(C[..., 1], [i, j], order=1, mode="nearest")
    onde = (1 + np.sin(phi * plis + .7 * np.sin(phi * 3))) * lisse(r - R0, 25, 110) * 4.0
    rho = rho + onde + rng.random(len(r)) * .2
    X[:, 0] = COL[0] + rho * np.sin(phi)
    X[:, 1] = COL[1] - rho * np.cos(phi)
    X[:, 2] = z
    return X, phi


def manteau(obstacle, h=2.0, etoffe=LAINE):
    """Le patron maillé et posé. Rend le vêtement et les repères utiles (encolure, angles)."""
    haut, bas = contour(h)
    c = np.vstack([haut, bas[1:-1][::-1]]) if np.linalg.norm(haut[0] - bas[0]) < 1e-6 else np.vstack([haut, bas[::-1]])
    P, F = maille(c, h)
    X, phi = place(obstacle, P)
    v = Vetement(X, F, P, etoffe=etoffe)
    v.col = np.arange(len(haut))
    v.phi = phi
    return v


AGRAFE = np.array([11.6, -8.6, 145.2])


def tombe(v, obstacle, agrafe=AGRAFE, epaisseur=.55, secondes=(1.5, 1.0), dit=None):
    """Fait tomber la cape : l'encolure tient sur les épaules, son bout de devant va à l'agrafe de gauche."""
    dit = dit or (lambda *_: None)
    phi = np.degrees(v.phi)
    v.etoffe = dataclasses.replace(LAINE, epaisseur=epaisseur, soi=1.1)
    cible = v.x[v.col].copy()
    d, g = obstacle.lit(cible)
    cible += g * np.clip(epaisseur - d, 0, 3)[:, None]
    v.attache(v.col, cible, 2e-5)
    i = np.flatnonzero(phi > 55)
    v.attache(i, agrafe + (v.x[i] - v.x[i].mean(0)) * .30, 2e-6)
    # à gauche, le haut du bord est cousu le long de l'épaule, juste derrière la spalière
    i = np.setdiff1d(np.flatnonzero((phi < -228) & (np.linalg.norm(v.patron, axis=1) < R0 + EPAULE)), v.col)
    p = v.x[i].copy()
    d, g = obstacle.lit(p)
    v.attache(i, p - g * (d - epaisseur)[:, None], 1e-5)
    v.simule(obstacle, secondes[0], murit=.5)
    dit("posée", v)
    f = v.affine()
    f.col = v.col
    f.etoffe = dataclasses.replace(LAINE, epaisseur=epaisseur, soi=.75, pli=1.6e-6)
    f.attaches = v.attaches
    f.simule(obstacle, secondes[1])
    dit("fine", f)
    return f


# ---- chaperon ------------------------------------------------------------------------------------------------------------
# profils du chaperon rabattu, du bord caché contre le col jusqu'au repli du bas : (distance au cou, hauteur)
DEVANT = ((8.6, 148.0), (9.6, 151.2), (11.0, 151.9), (12.9, 149.6), (14.2, 146.4), (15.0, 143.4), (14.2, 141.2), (12.2, 140.6))
FLANC = ((8.6, 150.6), (9.8, 154.6), (11.4, 155.9), (13.8, 154.4), (16.2, 152.2), (18.2, 150.4), (18.0, 148.9), (16.0, 148.6))
DOS = ((8.8, 149.0), (10.6, 155.2), (12.8, 157.4), (15.6, 154.6), (17.6, 146.0), (18.6, 133.0), (19.2, 119.5), (17.0, 124.0))


def _profils(a, t):
    """Point (distance, hauteur) du chaperon à l'angle `a` (0 devant, pi derrière) et à l'abscisse t de 0 à 1."""
    from scipy.interpolate import CubicSpline, PchipInterpolator

    k = []
    for q in (DEVANT, FLANC, DOS):
        q = np.array(q)
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        k.append(CubicSpline(l / l[-1], q)(t))
    b = np.abs(a)
    # la pointe n'occupe que le milieu du dos
    dos = np.clip((b - np.radians(92)) / np.radians(88), 0, 1)
    dos = dos ** 2.3
    dev = PchipInterpolator(np.radians([0, 40, 88]), [1, .62, 0], extrapolate=True)(np.clip(b, 0, np.radians(88)))
    return k[0] * dev[..., None] + k[1] * (1 - dev - dos)[..., None] + k[2] * dos[..., None]


def chaperon(obstacle, h=1.7, graine=5, centre=(0.0, .9), ampleur=1.0):
    """Le chaperon rabattu : une nappe qui sort du col, fait crête autour du cou, retombe en plis et finit en pointe."""
    tour, L = 74.0, 30.0
    n, m = int(round(tour / h)), int(round(L / (h * .866)))
    rng = np.random.default_rng(graine)
    a, t, f = [], [], []
    for j in range(m + 1):
        a.append((np.arange(n) + .5 * (j % 2)) / n * 2 * np.pi - np.pi)
        t.append(np.full(n, j / m))
    a, t = np.concatenate(a), np.concatenate(t)
    for j in range(m):
        i = np.arange(n)
        s = (i + 1) % n
        b0, b1, h0, h1 = j * n + i, j * n + s, (j + 1) * n + i, (j + 1) * n + s
        f += [np.column_stack([b0, b1, h0]), np.column_stack([b1, h1, h0])] if j % 2 == 0 else [np.column_stack([b0, b1, h1]), np.column_stack([b0, h1, h0])]
    f = np.concatenate(f)
    q = _profils(a, t)
    e = 1e-3
    d = _profils(a, np.clip(t + e, 0, 1)) - _profils(a, np.clip(t - e, 0, 1))
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    nr = np.column_stack([-d[:, 1], d[:, 0]])  # dehors dans le plan du profil
    nr *= np.where(nr[:, :1] * 1 + nr[:, 1:] * .6 < 0, -1, 1)
    b = np.abs(a)
    # plis en guirlande devant, serrés sur les épaules, presque rien derrière
    force = ampleur * np.interp(b, np.radians([0, 50, 95, 130, 180]), [1.15, 1.0, .75, .45, .25]) * lisse(t, .22, .40) * lisse(t, .98, .80)
    onde = np.sin(2 * np.pi * (3.1 * t + .22 * np.sin(a * 1.0 + .5) + .10 * np.sin(2.3 * a + 1.0)))
    q = q + nr * (force * onde * .85)[:, None]
    q[:, 0] += rng.normal(0, .05, len(q))
    x = np.column_stack([centre[0] + q[:, 0] * np.sin(a), centre[1] - q[:, 0] * np.cos(a), q[:, 1]])
    for _ in range(25):
        dist, g = obstacle.lit(x)
        x += g * np.clip(.7 - dist, 0, 1.5)[:, None] * .7
    st = np.column_stack([a / (2 * np.pi) * tour, t * L])
    coin = st[f]
    # la couture de la nappe est derrière : un triangle ne fait pas le tour
    large = np.ptp(coin[..., 0], axis=1) > tour / 2
    coin[large, :, 0] = np.where(coin[large][..., 0] < 0, coin[large][..., 0] + tour, coin[large][..., 0])
    nf = np.cross(x[f[:, 1]] - x[f[:, 0]], x[f[:, 2]] - x[f[:, 0]])
    dehors = np.column_stack([np.sin(a), -np.cos(a), 0 * a])[f].mean(1) + [0, 0, .3]
    visible = (t[f].mean(1) > .45) & (t[f].mean(1) < .75)
    if (nf * dehors).sum(1)[visible].sum() < 0:
        f, coin = f[:, ::-1], coin[:, ::-1]
    v = Vetement(x, f, None, etoffe=dataclasses.replace(LAINE, pli=6e-7, epaisseur=.5, soi=1.0))
    v.st, v.angle, v.t = coin, a, t
    return v


def rabat(v, obstacle, secondes=(.7, .5), dit=None):
    """Laisse le chaperon se poser : bord caché tenu contre le col, crête à peine retenue."""
    dit = dit or (lambda *_: None)
    v.repos *= 1.01
    v.attache(np.flatnonzero(v.t < 1e-9), None, 1e-7)
    v.attache(np.flatnonzero((v.t > .16) & (v.t < .27)), None, 4e-5)
    v.simule(obstacle, secondes[0])
    dit("chaperon posé", v)
    f = v.affine()
    q = v.st
    mab, mbc, mca = .5 * (q[:, 0] + q[:, 1]), .5 * (q[:, 1] + q[:, 2]), .5 * (q[:, 2] + q[:, 0])
    f.st = np.concatenate([np.stack(z, 1) for z in ((q[:, 0], mab, mca), (mab, q[:, 1], mbc), (mca, mbc, q[:, 2]), (mab, mbc, mca))])
    f.etoffe = dataclasses.replace(LAINE, pli=5e-7, epaisseur=.45, soi=.65)
    f.attaches = v.attaches
    f.simule(obstacle, secondes[1])
    dit("chaperon fin", f)
    return f


__all__ = ["manteau", "tombe", "chaperon", "rabat", "contour", "AGRAFE", "COL"]
