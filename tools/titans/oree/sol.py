"""Le sol où l'on marche, tel que la carte le pose sur le Titan : la peau passe juste dessous, et rien ne pousse au milieu d'une rue."""
import numpy as np
from scipy.spatial import cKDTree

from . import socle
from . import tete as T

MONTE = 12.0                                                             # au-delà, c'est une autre pièce qui porte ce sol : on ne dresse pas un talus vers lui
SOUS = .15                                                               # la peau reste 15 cm sous les pas : le sol de la carte se voit, sans jour à ses bords


def sous_les_pas(S, V, F, haut=MONTE, voisins=12):
    """Hauteur du sol S au-dessus de la surface (V, F), à la verticale, dans le triangle même où elle tombe ; nan là où rien ne le porte."""
    A, B, C = (V[F[:, i]] for i in range(3))
    aire = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
    k = np.flatnonzero(aire > 1e-4)                                      # tourné vers le ciel
    A, B, C, aire = A[k], B[k], C[k], aire[k]
    d, i = cKDTree(((A + B + C) / 3)[:, :2]).query(S[:, :2], k=voisins, distance_upper_bound=6.0, workers=T.FILS)
    vide = ~np.isfinite(d)
    i = np.where(vide, 0, i)
    x, y = S[:, None, 0], S[:, None, 1]
    croix = lambda P, Q: (P[i, 0] - x) * (Q[i, 1] - y) - (P[i, 1] - y) * (Q[i, 0] - x)
    a, b, c = croix(B, C) / aire[i], croix(C, A) / aire[i], croix(A, B) / aire[i]
    e = S[:, 2:3] - (a * A[i, 2] + b * B[i, 2] + c * C[i, 2])
    e = np.where(vide | (np.minimum(np.minimum(a, b), c) < -.02) | (np.abs(e) > haut), np.inf, e)
    m = e[np.arange(len(S)), np.abs(e).argmin(1)]
    return np.where(np.isfinite(m), m, np.nan)


class Sol:
    def __init__(s, P=None, F=None):
        if P is None:
            z = np.load(socle.CARTE + "SM_Oree_Sol.npz")
            P, F = z["V"].astype(float), z["F"]
        a = P[F]
        n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        a = a[np.abs(n[:, 2]) > .25 * np.linalg.norm(n, axis=1)]         # les tranches verticales ne se marchent pas
        pts = [a.reshape(-1, 3), a.mean(1)] + [(a[:, i] + a[:, (i + 1) % 3]) / 2 for i in range(3)]
        for k in range(3):                                               # un point tous les mètres environ, même dans un grand triangle
            pts.append(a[:, k] * .5 + a[:, (k + 1) % 3] * .25 + a[:, (k + 2) % 3] * .25)
        s.P = np.unique(np.round(np.concatenate(pts), 2), axis=0)
        s.arbre = cKDTree(s.P[:, :2])

    def proche(s, M, haut=9.0, rayon=7.0):
        """Pour chaque point : distance à plat au sol marchable le plus proche, et hauteur de ce sol (celui de l'étage le plus voisin)."""
        d, i = s.arbre.query(M[:, :2], k=24, distance_upper_bound=rayon, workers=T.FILS)
        vide = ~np.isfinite(d)
        z = s.P[np.where(vide, 0, i), 2]
        d = np.where(vide | (np.abs(z - M[:, 2:3]) > haut), np.inf, d)
        m = d.min(1)
        w = np.where(np.isfinite(d), np.exp(-((d - np.where(np.isfinite(m), m, 0)[:, None]) / .8) ** 2), 0)
        return m, (w * z).sum(1) / np.maximum(w.sum(1), 1e-12)

    def epouser(s, M, F):
        """Amène la surface sous le sol de la carte là où l'on marche. D'abord une déformation ample, d'autant plus large que l'écart est grand ;
        puis, sous les pas, la hauteur exacte. Rend la surface et la part de sol (0 à 1) de chaque point."""
        M = M.copy()
        _, k = np.unique(np.floor(s.P / 2.5).astype(np.int64), axis=0, return_index=True)
        S = s.P[k]
        for tour in range(2):
            e = sous_les_pas(S, M, F) - SOUS
            ok = np.isfinite(e) & (tour == 0 or np.abs(np.nan_to_num(e, nan=99)) < 2.5)
            if not ok.any():
                return M, np.zeros(len(M))
            C, e = S[ok], e[ok]
            d, i = cKDTree(C * [1, 1, .5]).query(M * [1, 1, .5], k=12, distance_upper_bound=44.0, workers=T.FILS)
            vide = ~np.isfinite(d)
            dm = np.where(vide, 99, d)
            w = np.exp(-((dm - dm[:, :1]) / 5.0) ** 2) * ~vide
            dz = (w * e[np.where(vide, 0, i)]).sum(1) / np.maximum(w.sum(1), 1e-12)
            M[:, 2] += dz * T.Pas(5 + 3.0 * np.abs(dz), 1.5, dm[:, 0])
        d, a = T.voisinage(F, len(M))
        N = T.normales(M, F)
        m, z = s.proche(M)
        m = np.where(np.isfinite(m) & (np.abs(z - M[:, 2]) < 2.5), m, 99)
        w = T.Pas(4.5, 1.2, m) * np.maximum(T.Pas(.05, .35, N[:, 2]), T.Pas(2.0, 1.0, m))
        dz = np.where(w > 0, w * (z - SOUS - M[:, 2]), 0.0)
        M[:, 2] += np.where(w > .98, dz, T.lissage(dz[:, None].copy(), d, a, .5, 4)[:, 0])
        return s.rentrer(M, F), w

    def degager(s, M, F, tours=5, debout=1.7):
        """Un sentier taillé dans un flanc ne doit pas être avalé par la peau : là où un héros debout serait dans la chair, elle se creuse doucement jusqu'à le libérer.
        Rend la surface et le nombre de points encore avalés."""
        M = M.copy()
        u = np.unique(F)
        _, k = np.unique(np.floor(s.P / 2.0).astype(np.int64), axis=0, return_index=True)
        p = s.P[k] + [0, 0, debout]
        reste = 0
        for tour in range(tours + 1):
            N = T.normales(M, F)
            d, i = cKDTree(M[u]).query(p, k=8, distance_upper_bound=34.0, workers=T.FILS)
            vide = ~np.isfinite(d)
            i = u[np.where(vide, 0, i)]
            e = np.median(np.where(vide, np.nan, ((p[:, None] - M[i]) * N[i]).sum(2)), axis=1)
            q = np.flatnonzero(np.nan_to_num(e, nan=1) < -.2)
            reste = len(q)
            if tour == tours or not reste:
                break
            C, manque = M[i[q, 0]], np.minimum(.6 - e[q], 9.0)               # au plus neuf mètres par tour : le creux s'étale au lieu de percer
            _, j = cKDTree(M[u]).query(C, k=200, workers=T.FILS)
            sens = N[u[j]].mean(1)
            sens /= np.maximum(np.linalg.norm(sens, axis=1, keepdims=True), 1e-9)
            d, j = cKDTree(C).query(M, k=min(16, reste), distance_upper_bound=26.0, workers=T.FILS)
            d, j = d.reshape(len(M), -1), j.reshape(len(M), -1)
            vu = np.isfinite(d)
            j = np.where(vu, j, 0)
            f = np.where(vu, T.Pas(6 + 2.0 * manque[j], 1.5, np.where(vu, d, 99)), 0)
            g = f ** 4
            M -= (g[..., None] * f[..., None] * manque[j][..., None] * sens[j]).sum(1) / np.maximum(g.sum(1), 1e-9)[:, None]
        return M, reste

    def corniche(s, M, F, large=16.0, haut=15.0):
        """Un sentier à flanc de peau est une corniche, pas une tranchée : du côté du vide, les plis qui dépassent les pas s'abaissent à leur niveau."""
        M, u = M.copy(), np.unique(F)
        N, v = T.normales(M, F), u[::12]
        _, k = np.unique(np.floor(s.P / 2.0).astype(np.int64), axis=0, return_index=True)
        C = s.P[k]
        d, i = cKDTree(M[v]).query(C, k=120, distance_upper_bound=26.0, workers=T.FILS)
        vu = np.isfinite(d)
        n = (N[v[np.where(vu, i, 0)]] * vu[..., None]).sum(1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        plat = np.linalg.norm(n[:, :2], axis=1)
        q = (vu.sum(1) > 30) & (plat > .5)                               # à flanc : la peau alentour regarde de côté
        C, e = C[q], n[q, :2] / plat[q, None]
        if not len(C):
            return M
        d, j = cKDTree(C * [1, 1, .3]).query(M * [1, 1, .3], k=min(12, len(C)), distance_upper_bound=large, workers=T.FILS)
        d, j = d.reshape(len(M), -1), j.reshape(len(M), -1)
        vu = np.isfinite(d)
        r = M[:, None] - C[np.where(vu, j, 0)]
        e = e[np.where(vu, j, 0)]
        vide, long = (r[..., :2] * e).sum(2), np.abs(r[..., 0] * e[..., 1] - r[..., 1] * e[..., 0])
        trop = r[..., 2] + SOUS + .35 * vide                             # la pente qui part des pas vers le vide
        f = vu * T.Pas(.3, 1.5, vide) * T.Pas(large, .7 * large, vide) * T.Pas(haut, .75 * haut, r[..., 2]) * T.Pas(6.0, 3.0, long)
        dz = (np.maximum(trop, 0) * f).max(1)
        d, a = T.voisinage(F, len(M))
        M[:, 2] -= T.lissage(dz[:, None].copy(), d, a, .5, 6)[:, 0]
        return M

    def rentrer(s, M, F, tours=5, pas=1):
        """Rien ne repasse au-dessus des pas : là où un triangle crève le sol, ses sommets voisins descendent d'autant."""
        M, S = M.copy(), s.P[::pas]
        haut = np.unique(F)
        for _ in range(tours):
            e = sous_les_pas(S, M, F, haut=7.5)
            q = np.flatnonzero(e < .05)
            if not len(q):
                break
            d, i = cKDTree(M[haut, :2]).query(S[q, :2], k=4, distance_upper_bound=4.0, workers=T.FILS)
            vu = np.isfinite(d)
            i, bas = haut[np.where(vu, i, 0)], np.zeros(len(M))
            vu &= np.abs(M[i, 2] - S[q, 2:3]) < np.maximum(3.0, 1 - e[q])[:, None]
            np.maximum.at(bas, i[vu], np.broadcast_to((SOUS - e[q])[:, None], i.shape)[vu])
            M[:, 2] -= bas
        return M

    def loin(s, M, marge=1.5):
        """Vrai là où l'on peut planter quelque chose."""
        return s.proche(M, 7.0, marge + .5)[0] > marge
