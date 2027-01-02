"""Le demi-manteau du Bretteur : un patron en éventail, ouvert sur l'épaule gauche, et sa capuche tombée."""
from __future__ import annotations

import numpy as np

from .couture import LAINE, Vetement, echantillonne, maille
from .visage import lisse

SERRE = .66  # part d'un cercle plein : en dessous de 1 le manteau tombe en cône
R0 = 13.6  # rayon de l'encolure sur le patron
COL = np.array([0.0, .9, 150.2])  # centre de l'encolure sur le corps
# longueur du patron depuis l'encolure, selon l'angle autour du cou : 0 devant, négatif à droite, 180 derrière.
# Le patron commence devant l'épaule gauche, passe sur la poitrine et l'épaule droite, puis fait le dos.
TAILLE = np.array([(-292, 26.0), (-300, 25.0)])
BORD = [(64, 8), (45, 13), (20, 17), (0, 19), (-25, 21), (-50, 22.5), (-75, 23), (-96, 23.5), (-101, 27), (-106, 62), (-111, 86), (-118, 90), (-140, 95),
        (-165, 102), (-190, 109), (-215, 115), (-236, 119), (-247, 120), (-252, 112), (-256, 70), (-261, 30), (-272, 17), (-282, 14)]


def contour(h):
    """Contour du patron, dans l'ordre : encolure d'abord, puis le bord bas au retour."""
    b = np.array(BORD, float)
    phi = b[:, 0]
    th = np.radians(phi * SERRE)
    r = R0 + b[:, 1]
    bas = np.column_stack([r * np.sin(th), -r * np.cos(th)])
    a = np.radians(np.linspace(phi[0], phi[-1], 400) * SERRE)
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
    th = np.where(th > np.radians(66 * SERRE) + 1e-3, th - 2 * np.pi, th)
    phi = th / SERRE
    X = np.zeros((len(P), 3))
    table = np.radians(np.arange(-290, 72, 3.0))
    L = np.arange(0, 140, .5)
    C = np.zeros((len(table), len(L), 2))
    for k, a in enumerate(table):
        rho, haut, bord = _profil(obstacle, a, COL, jeu, 130)
        x, z = [8.6], [COL[2] + .5]
        q = 8.6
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


CAPUCHE = dict(large=27.0, haut=31.0, pointe=12.0, avant=-2.0, debut=-30.0)


def capuche(v, obstacle, h, jeu=3.2, **reglages):
    """Ajoute la capuche, cousue à l'encolure et sur elle-même au sommet, posée tombée dans le dos."""
    k = {**CAPUCHE, **reglages}
    W, H = k["large"], k["haut"]
    phi = np.degrees(v.phi[v.col])
    couture = v.col[phi <= k["debut"]]  # de l'avant droit à l'épaule gauche, par le dos
    n = len(couture)
    a = np.linspace(-W, W, n)
    m = max(int(round(2 * W / h / 2)), 4)
    s = np.linspace(W, -W, 2 * m + 1)
    sommet = H + k["pointe"] * np.exp(-(np.abs(s) / (.30 * W)) ** 1.5) + k["avant"] * (np.abs(s) / W) ** 2
    e = max(int(round(sommet[0] / h)), 4)
    droite = np.column_stack([np.full(e, W), np.linspace(0, sommet[0], e + 1)[1:]])[:-1]
    c = np.vstack([np.column_stack([a, np.zeros(n)]), droite, np.column_stack([s, sommet]), droite[::-1] * [-1, 1]])
    P, F = maille(c, h)
    # couture du sommet : chaque point rejoint son symétrique
    d = n + len(droite)
    fusion = np.arange(len(P))
    for i in range(m):
        fusion[d + 2 * m - i] = d + i
    N0 = len(v.x)
    idx = np.full(len(P), -1)
    idx[:n] = couture
    reste = (fusion == np.arange(len(P))) & (idx < 0)
    idx[reste] = N0 + np.arange(reste.sum())
    idx[d + 2 * m - np.arange(m)] = idx[d + np.arange(m)]
    # position tombée : l'axe du dos descend, la ligne du sommet remonte vers la nuque
    B = np.column_stack([np.interp(P[:, 0], a, v.x[couture][:, j]) for j in range(3)])
    q = np.abs(P[:, 0]) / W
    hm = np.interp(P[:, 0], s[::-1], sommet[::-1])
    t = np.clip(P[:, 1] / hm, 0, 1)
    T = np.column_stack([np.zeros(len(P)), 17 + 5 * np.sin(np.pi * q) ** 1.0 - 1.0 * q, (COL[2] - .86 * (H + k["pointe"])) * (1 - q) ** 1.3 + (COL[2] + 2.5) * (1 - (1 - q) ** 1.3)])
    x = B * (1 - t)[:, None] + T * t[:, None]
    x[:, 0] += np.sign(P[:, 0]) * 3.0 * np.sin(np.pi * t) * q
    x[:, 2] += 4.0 * np.sin(np.pi * t) * (.4 + .6 * q)
    x[:, 1] += 2.5 * np.sin(np.pi * t) * (1 - q)
    for _ in range(30):
        dist, g = obstacle.lit(x)
        vise = jeu + 2.2 * q * t
        x += g * np.clip(vise - dist, 0, 2.0)[:, None] * .6
    X = np.vstack([v.x, np.zeros((reste.sum(), 3))])
    X[idx[reste]] = x[reste]
    coins = np.concatenate([v.coins, P[F] + [0, 400.0]])
    r = Vetement(X, np.concatenate([v.f, idx[F]]), None, etoffe=v.etoffe, coins=coins)
    r.col, r.phi = v.col, np.concatenate([v.phi, np.full(reste.sum(), np.nan)])
    r.partie = np.r_[np.zeros(len(v.f), int), np.ones(len(F), int)]
    return r
