"""La peau d'Oréa vue de tout près : quatre planches qui se répètent sans couture, à poser par-dessus les grandes planches du Titan.

    python -m tools.titans.oree.de_pres [cote]      écrit build/titans/oree/pres_{Peau,Corne,Carapace,Mousse}_{D,N}.png

N : normale DirectX. D : rouge = clarté à multiplier (128 = neutre), vert = rugosité, bleu = hauteur. Tailles au sol dans TAILLES, en mètres.
Les motifs sont des tirages périodiques écrits ici : aucune photo, aucun contenu tiers.
"""
import sys

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy import ndimage
from .lieux import ici

TAILLES = {"Peau": 4.0, "Corne": 4.0, "Carapace": 6.0, "Mousse": 3.0}


@njit(cache=True)
def _h(i, j, g):
    n = (i * 374761393 + j * 668265263 + g * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 13)) & 0xFFFFFF) / 16777216.0


@njit(parallel=True, cache=True)
def _bruit(x, y, pu, pv, g):
    """Bruit de gradient, période (pu, pv) mailles ; x et y vont de 0 à 1."""
    r = np.empty(x.shape, np.float32)
    for a in prange(x.shape[0]):
        for b in range(x.shape[1]):
            u, v = x[a, b] * pu, y[a, b] * pv
            i, j = int(np.floor(u)), int(np.floor(v))
            fu, fv = u - i, v - j
            su, sv = fu * fu * fu * (fu * (fu * 6 - 15) + 10), fv * fv * fv * (fv * (fv * 6 - 15) + 10)
            s = 0.0
            for di in range(2):
                for dj in range(2):
                    t = 6.2831853 * _h((i + di) % pu, (j + dj) % pv, g)
                    s += (np.cos(t) * (fu - di) + np.sin(t) * (fv - dj)) * (su if di else 1 - su) * (sv if dj else 1 - sv)
            r[a, b] = s * 1.5
    return r


def bruit(x, y, pu, pv, octaves, g, gain=.5):
    s, a, t = 0.0, 1.0, 0.0
    for k in range(octaves):
        s, t, a = s + a * _bruit(x, y, pu << k, pv << k, g + 17 * k), t + a * a, a * gain
    return s / np.sqrt(t)


@njit(parallel=True, cache=True)
def _cellules(x, y, pu, pv, g, jeu, grosse):
    """Cellules périodiques : distance au joint (mailles), distance au centre, angle, tirage. `grosse` : inégalité des tailles (0 à 1)."""
    out = np.empty((x.shape[0], x.shape[1], 4), np.float32)
    for a in prange(x.shape[0]):
        for b in range(x.shape[1]):
            u, v = x[a, b] * pu, y[a, b] * pv
            i, j = int(np.floor(u)), int(np.floor(v))
            m, ex, ey, ew, t = 1e9, 0.0, 0.0, 0.0, 0.0
            for di in range(-2, 3):
                for dj in range(-2, 3):
                    p, q = (i + di) % pu, (j + dj) % pv
                    dx, dy = i + di + .5 + jeu * (_h(p, q, g) - .5) - u, j + dj + .5 + jeu * (_h(p, q, g + 1) - .5) - v
                    w = grosse * .9 * _h(p, q, g + 2) ** 2
                    d = dx * dx + dy * dy - w
                    if d < m:
                        m, ex, ey, ew, t = d, dx, dy, w, _h(p, q, g + 3)
            e = 1e9
            for di in range(-3, 4):
                for dj in range(-3, 4):
                    p, q = (i + di) % pu, (j + dj) % pv
                    dx, dy = i + di + .5 + jeu * (_h(p, q, g) - .5) - u, j + dj + .5 + jeu * (_h(p, q, g + 1) - .5) - v
                    fx, fy = dx - ex, dy - ey
                    l = np.sqrt(fx * fx + fy * fy)
                    if l > 1e-5:
                        w = grosse * .9 * _h(p, q, g + 2) ** 2
                        e = min(e, ((dx * dx + dy * dy - w) - (ex * ex + ey * ey - ew)) / (2 * l))
            out[a, b, 0], out[a, b, 1], out[a, b, 2], out[a, b, 3] = e, np.sqrt(ex * ex + ey * ey), np.arctan2(ey, ex), t
    return out


pas = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def grille(cote):
    y, x = np.mgrid[0:cote, 0:cote].astype(np.float64)
    return (x + .5) / cote, (y + .5) / cote


def tordre(x, y, pu, force, g):
    """Décale les coordonnées par un bruit périodique : les joints ne sont plus des segments droits."""
    return x + force * bruit(x, y, pu, pu, 3, g), y + force * bruit(x, y, pu, pu, 3, g + 7)


def peau(x, y):
    """Écailles de 15 à 40 cm, bombées, ridées vers leur centre, séparées par des fentes où la crasse se tient ; pores et fendillements."""
    X, Y = tordre(x, y, 9, .010, 11)
    A, B = _cellules(X, Y, 15, 19, 3, .92, .55), _cellules(X, Y, 44, 52, 23, .95, .3)
    gros, moyen, fin = bruit(x, y, 4, 4, 4, 31), bruit(x, y, 18, 18, 4, 37), bruit(x, y, 110, 110, 3, 41)
    b, r, an, t = A[..., 0], A[..., 1], A[..., 2], A[..., 3]
    tour = np.abs(np.sin(an * 7 + 6 * t + 2.6 * moyen + 1.5 * gros)) ** 4 * pas(.30, .52, r)               # plis courts, au bord seulement
    C = _cellules(x + .006 * moyen, y + .006 * gros, 78, 26, 61, .95, .4)
    rides = .55 * tour + .8 * np.exp(-C[..., 0] / .10) * pas(-.35, .35, bruit(x, y, 7, 7, 3, 47))          # rides fines couchées en travers
    fend = np.exp(-B[..., 0] / .07) * pas(-.1, .5, moyen + .5 * gros)
    pores = pas(.24, .10, _cellules(x, y, 150, 150, 53, .9, 0)[..., 1]) * pas(.0, .6, moyen)
    h = .020 * (1 - np.exp(-(b / .13) ** 1.3)) + .006 * (t - .5) * pas(0, .1, b) - .006 * np.exp(-b / .03) - .0042 * rides - .0055 * fend - .0016 * pores + .004 * moyen + .0011 * fin + .004 * gros
    creux = np.exp(-b / .06)
    c = 1 + .15 * (t - .5) - .42 * creux - .20 * fend - .10 * rides - .16 * pores + .13 * moyen + .07 * fin + .12 * pas(.16, .34, b) * pas(-.2, .5, gros)
    return h, c, .74 - .10 * pas(.15, .35, b) + .14 * creux + .06 * fin


def corne(x, y):
    """Le bec : fibres verticales, lignes de croissance, gerces longues et fines, éclats et rayures."""
    w = .012 * bruit(x, y, 5, 5, 3, 61)
    X = x + w
    fib = bruit(X, y, 120, 5, 4, 67)
    veine = bruit(X, y, 26, 2, 4, 71)
    crois = np.sin(2 * np.pi * (11 * y + 1.1 * bruit(x, y, 3, 3, 3, 73)))
    G = _cellules(X + .004 * bruit(x, y, 40, 40, 2, 79), y, 9, 3, 83, .9, .3)
    gerce = np.exp(-G[..., 0] * (4.0 / 9) / .010) * pas(-.15, .35, bruit(x, y, 6, 6, 3, 89))
    E = bruit(x, y, 22, 14, 5, 97)
    eclat = pas(.52, .80, E)
    ray = pas(.965, .998, 1 - np.abs(bruit(x + .55 * y, y, 7, 2, 2, 101))) * pas(.1, .6, bruit(x, y, 9, 9, 2, 103))
    fin = bruit(x, y, 190, 90, 2, 107)
    h = .0030 * fib + .006 * veine + .0022 * crois - .016 * gerce - .010 * eclat - .0025 * ray + .0008 * fin
    c = 1 + .09 * fib + .13 * veine + .05 * crois - .50 * gerce - .12 * eclat + .10 * ray + .04 * fin
    return h, c, .55 + .16 * eclat + .20 * gerce - .05 * veine + .05 * fib


def carapace(x, y):
    """La dalle nue : feuillets qui s'écaillent, trous de pluie, fissures, rosettes de lichen."""
    X, Y = tordre(x, y, 6, .02, 113)
    n = bruit(X, Y, 5, 7, 6, 127, .55)
    marche = np.floor(n * 4.2) / 4.2
    bord = pas(.0, .16, (n * 4.2) % 1.0)
    F = _cellules(X, Y, 7, 9, 131, .95, .5)
    G = _cellules(X, Y, 26, 30, 137, .95, .3)
    fiss = np.exp(-F[..., 0] * (6 / 7) / .018) * pas(-.25, .3, bruit(x, y, 5, 5, 3, 139))
    f2 = np.exp(-G[..., 0] * (6 / 26) / .006) * pas(.0, .5, bruit(x, y, 7, 7, 3, 149))
    T = _cellules(x, y, 62, 62, 151, .95, .6)
    trou = pas(.36, .14, T[..., 1]) * (T[..., 3] > .55) * pas(-.1, .5, bruit(x, y, 6, 6, 3, 157))
    L = _cellules(x + .004 * bruit(x, y, 60, 60, 2, 163), y, 17, 17, 167, .95, .7)
    la = (L[..., 3] > .62) * pas(.46, .38, L[..., 1] + .05 * bruit(x, y, 70, 70, 3, 173))
    anneau = la * (.55 + .45 * np.sin(L[..., 1] * 46)) * pas(.02, .2, L[..., 1])
    fin = bruit(x, y, 170, 170, 3, 179)
    h = .016 * marche + .005 * bord + .010 * n - .022 * fiss - .007 * f2 - .007 * trou + .0030 * la + .0025 * anneau + .0015 * fin
    c = 1 + .14 * n + .07 * (marche - n) - .48 * fiss - .24 * f2 - .28 * trou + .20 * la + .07 * anneau + .07 * fin
    return h, c, .70 + .12 * fiss + .10 * la + .05 * fin - .06 * n


@njit(cache=True)
def _feuilles(cote, nb, feuilles, longueur, g):
    """Tapis de tiges vues de dessus : chacune ouvre une étoile de feuilles étroites, la plus haute l'emporte. Longueur en fraction du carré."""
    h, ton = np.zeros((cote, cote), np.float32), np.zeros((cote, cote), np.float32)
    for k in range(nb):
        cx, cy, z0, t = _h(k, 1, g) * cote, _h(k, 2, g) * cote, _h(k, 3, g), _h(k, 4, g)
        n, a0 = feuilles + int(4 * _h(k, 5, g)), 6.2831853 * _h(k, 6, g)
        pen = 6.2831853 * _h(k, 7, g)                                    # la tige penche : les feuilles d'un côté paraissent plus longues
        for f in range(n):
            a = a0 + 6.2831853 * (f + .7 * (_h(k, 10 + f, g) - .5)) / n
            l = longueur * cote * (.6 + .7 * _h(k, 40 + f, g)) * (1 + .45 * np.cos(a - pen))
            e = l * .13 * (.8 + .5 * _h(k, 70 + f, g))
            arc = .9 * (_h(k, 100 + f, g) - .5)                          # la feuille se courbe
            ca, sa = np.cos(a), np.sin(a)
            R = int(l) + 2
            for i in range(-R, R + 1):
                for j in range(-R, R + 1):
                    u, v = (j * ca + i * sa) / l, -j * sa + i * ca
                    if u <= 0 or u >= 1:
                        continue
                    v -= arc * l * u * u * .35
                    d = abs(v) / (e * (1.15 * np.sqrt(u) * (1 - u) * 2.2 + .04))
                    if d >= 1:
                        continue
                    z = .30 + .50 * z0 + .22 * np.sin(3.1416 * min(1.0, u * 1.25)) - .30 * u * u - .10 * d * d + (.05 if d < .18 else 0.0)
                    y, x = (int(cy) + i) % cote, (int(cx) + j) % cote
                    if z > h[y, x]:
                        h[y, x], ton[y, x] = z, .45 * t + .35 * u + .2 * (1 - d)
    return h, ton


def mousse(x, y):
    """Mousse étoilée : des milliers de tiges serrées, coussins bombés, creux sombres où l'eau se tient, quelques tiges sèches."""
    cote = len(x)
    a, ta = _feuilles(cote, 9000, 8, .0105, 191)
    b, tb = _feuilles(cote, 3200, 9, .0165, 193)
    coussin, moyen, brin = bruit(x, y, 4, 4, 4, 211), bruit(x, y, 13, 13, 3, 217), bruit(x, y, 210, 210, 2, 223)
    b = np.where(b > 0, b + .30 * moyen - .05, 0)                        # les grandes tiges percent par plaques
    m = b > a
    h, ton = np.where(m, b, a), np.where(m, tb, ta)
    sec = pas(.55, .95, bruit(x, y, 17, 17, 3, 227))
    c = .34 + .62 * h + .42 * (ton - .4) + .10 * coussin + .07 * moyen + .05 * brin + .18 * sec
    return .026 * h + .034 * coussin + .010 * moyen + .0012 * brin, c, .84 - .12 * ton * (h > .5) + .05 * brin


def image(nom, cote):
    x, y = grille(cote)
    h, c, r = {"Peau": peau, "Corne": corne, "Carapace": carapace, "Mousse": mousse}[nom](x, y)
    m = TAILLES[nom] / cote
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * m), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * m)
    n = np.stack([-gx, -gy, np.ones_like(h)], 2)                         # DirectX : le vert descend avec l'image
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    lo, hi = np.percentile(h, [.1, 99.9])
    c = c / c.mean() * .5                                                # neutre en moyenne : la couleur reste celle du Titan
    o8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)
    return o8(np.stack([c, r, (h - lo) / (hi - lo)], 2)), o8(n * .5 + .5), float(hi - lo)


if __name__ == "__main__":
    cote = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
    for nom in sys.argv[2:] or TAILLES:
        D, N, e = image(nom, cote)
        Image.fromarray(D).save(ici(f"pres_{nom}_D.png")), Image.fromarray(N).save(ici(f"pres_{nom}_N.png"))
        print(nom, "%.1f m, relief %.1f cm" % (TAILLES[nom], 100 * e), D.reshape(-1, 3).mean(0).round())
