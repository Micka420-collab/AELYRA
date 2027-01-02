"""Le corps d'Oréa autour du cou, lissé depuis l'enveloppe de la carte : épaule nord, patte sud, lèvre et rebord.

    python -m tools.titans.oree.socle      écrit build/titans/oree/socle.npz : V (mètres de la carte), F, N, zones

La carte fixe les volumes (champ-de-distance.npz, une valeur tous les 3 m). Ici on n'en garde que la forme : ses écailles et ses strates sont
fondues, la sculpture les remplace. Les dômes sont lissés fort, la lèvre à peine, sinon elle perdrait son tranchant.
"""
import json

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from . import tete as T
from .lieux import ici, carte

CARTE = carte()
pas = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def donnees():
    c = json.load(open(CARTE + "cou.json"))
    m = {q["id"]: np.array(q["points"], float) for q in c["membres_et_bourrelets"]["liste"]}
    r = np.array([[q["x_est"], q["y_nord"], q["z"], q["face_rad"]] for q in c["rebord"]["tous_les_5_m"]])
    return m, r


def chaine(P, pts):
    """Le plus proche endroit d'une suite de boules reliées : distance à l'axe moins le rayon, abscisse 0..1, direction de l'axe."""
    best, s, d = np.full(len(P), 1e9), np.zeros(len(P)), np.zeros((len(P), 3))
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts[:, :3], axis=0), axis=1))]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        u = b[:3] - a[:3]
        t = np.clip((P - a[:3]) @ u / (u @ u), 0, 1)
        q = np.linalg.norm(P - a[:3] - t[:, None] * u, axis=1) - (a[3] + t * (b[3] - a[3]))
        k = q < best
        best[k], s[k], d[k] = q[k], (L[i] + t[k] * (L[i + 1] - L[i])) / L[-1], u / np.linalg.norm(u)
    return best, s, d


# ce que la carte laisse vide et que l'image montre : le flanc dans l'ombre du rebord. Rien de tout cela ne se marche.
CHUTES = ((692., 401.), (839., 337.), (958., 263.))                       # départs des trois cascades de la carte : rien ne déborde à moins de 14 m
FLANC = np.array([[530, 300, 52, 112], [700, 262, 62, 108], [840, 212, 72, 98], [945, 150, 84, 84]], float)


def rideau(lid):
    """Les grands plis de peau qui tombent du bout gauche de la lèvre jusqu'à l'eau, en éventail devant le flanc du dôme."""
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lid[:, :3], axis=0), axis=1))]
    sur = lambda m: np.array([np.interp(m, L, lid[:, k]) for k in range(3)])
    out = []
    for m, rentre, ecart, ray in ((2, 12, 30, 9.0), (13, 18, 30, 11.5), (25, 20, 27, 12.5), (38, 16, 24, 11.5)):
        a = sur(m) - [0, 8, 8]
        bas = np.array([a[0] + ecart, a[1] - rentre, -24.0])
        t = np.linspace(0, 1, 7)[:, None]
        c = a * (1 - t) + bas * t
        c[:, 1] -= 7 * np.sin(np.pi * t[:, 0]) * (1 - .4 * t[:, 0])      # le pli se creuse vers l'intérieur avant de retomber
        c[:, 0] += 9 * t[:, 0] ** 2
        out.append(np.column_stack([c, ray * (.75 + .55 * t[:, 0])]))
    return out


def sous_levre(r):
    """La peau qui remonte sous le rebord : sans elle, on voit le ciel entre la carapace et l'épaule. En retrait du bord, jamais sous une chute."""
    q = r[(r[:, 0] > 545) & (r[:, 1] > -75)][::3]
    d = np.column_stack([np.cos(q[:, 3]), np.sin(q[:, 3])])
    creux = 4 * np.sin(np.arange(len(q)) * 1.7)                          # des rouleaux inégaux, pas un tuyau
    chute = np.min([np.hypot(q[:, 0] - x, q[:, 1] - y) for x, y in CHUTES], 0)
    rentre = 40 + creux + 13 * np.exp(-(chute / 38) ** 2)                # plus loin encore derrière les cascades
    return np.column_stack([q[:, :2] - d * rentre[:, None], q[:, 2] - 55 + .5 * creux, 31 + .4 * creux])


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def prolonger(D, o, n=14):
    """Le champ de la carte s'arrête au milieu de la patte sud : `n` rangées de plus, relevées sur son enveloppe, pour que la patte se referme."""
    z = np.load(CARTE + "SM_Oree_Enveloppe.npz")
    o2 = o - [0, 3.0 * n, 0]
    g = np.stack(np.meshgrid(*[o2[k] + 3.0 * np.arange((D.shape[0], n, D.shape[2])[k]) for k in range(3)], indexing="ij"), 3).reshape(-1, 3)
    d, i = cKDTree(z["V"]).query(g, workers=4)
    s = ((g - z["V"][i]) * z["normale"][i]).sum(1)
    return np.concatenate([(np.where(s < 0, -1, 1) * np.maximum(np.abs(s), .6 * d)).reshape(D.shape[0], n, D.shape[2]).astype(np.float32), D], 1), o2


def sentiers(D, o):
    """Part (0 à 1) de chaque nœud où la forme de la carte doit rester telle quelle : le sol où l'on marche et l'air au-dessus."""
    from .sol import Sol
    P = Sol().P + [0, 0, 2.0]
    P = P[np.unique(np.floor(P / 1.5).astype(np.int64), axis=0, return_index=True)[1]]
    g = np.stack(np.meshgrid(*[o[k] + 3.0 * np.arange(D.shape[k]) for k in range(3)], indexing="ij"), 3).reshape(-1, 3)
    d = cKDTree(P).query(g, distance_upper_bound=16.0, workers=4)[0]
    return pas(15.0, 5.0, np.where(np.isfinite(d), d, 99)).reshape(D.shape).astype(np.float32)


def champ():
    """Le champ lissé par endroits, sur la grille de la carte : (valeurs, origine, pas)."""
    d = np.load(CARTE + "champ-de-distance.npz")
    D, o = prolonger(d["distance_dm"].astype(np.float32) / 10, d["origine"].astype(float))
    fin, gros = ndimage.gaussian_filter(D, .9), ndimage.gaussian_filter(D, 3.0)
    m, r = donnees()
    g = np.stack(np.meshgrid(*[o[k] + 3.0 * np.arange(D.shape[k]) for k in range(3)], indexing="ij"), 3).reshape(-1, 3)
    w = np.zeros(len(g), np.float32)
    for n in ("shoulder_north", "shoulder_south", "foreleg_south"):
        w = np.maximum(w, pas(34, 8, np.abs(chaine(g, m[n])[0])))
    bord = np.concatenate([r[:, :3], m["lid_north"][:, :3]])
    dl = cKDTree(bord).query(g, workers=4)[0]
    w = w * pas(42, 78, dl)
    f = fin * (1 - w.reshape(D.shape)) + gros * w.reshape(D.shape)
    for c, k in [(FLANC, 16.0), (sous_levre(r), 14.0)] + [(c, 9.0) for c in rideau(m["lid_north"])]:
        b = [np.searchsorted(o[j] + 3.0 * np.arange(D.shape[j]), (c[:, j].min() - c[:, 3].max() - 40, c[:, j].max() + c[:, 3].max() + 40)) for j in range(3)]
        q = tuple(slice(*x) for x in b)
        g = np.stack(np.meshgrid(*[o[j] + 3.0 * np.arange(*b[j]) for j in range(3)], indexing="ij"), 3)
        f[q] = smin(f[q], chaine(g.reshape(-1, 3), c)[0].reshape(g.shape[:3]).astype(np.float32), k)
    w = sentiers(D, o)
    f = f * (1 - w) + ndimage.gaussian_filter(D, .45) * w
    f[:3] = np.maximum(f[:3], 1.5)                                       # la coupe de l'ouest est bouchée : on ne voit jamais dans le corps
    return f, o, 3.0


if __name__ == "__main__":
    from skimage.measure import marching_cubes
    F, o, p = champ()
    V, T_, _, _ = marching_cubes(F, 0.0, spacing=(p,) * 3)
    V = V + o
    lo, hi = o + 2 * p, o + p * (np.array(F.shape) - 3)
    dans = ((V > lo) & (V < hi)).all(1)
    T_ = T_[dans[T_].all(1)]
    k = np.unique(T_)
    V, T_ = V[k], np.searchsorted(k, T_).astype(np.int32)
    print(len(V), len(T_))
    np.savez(ici("socle.npz"), V=V.astype(np.float32), F=T_, N=T.normales(V.astype(float), T_).astype(np.float32))
