"""Le tombé des jupes, des robes et des manteaux pendant un geste.

Une nappe fine (32 colonnes, 15 rangs) à la taille des vêtements mesurés pend aux hanches, contourne la vraie forme des jambes
habillées, se pose sur les genoux, le siège et le sol. Les 24 os d'étoffe suivent ensuite cette nappe au plus près, avec les
mêmes poids que les vêtements : ce que le jeu affiche est donc ce que la simulation a posé.
"""
from __future__ import annotations

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter1d

from .gabarits import ANGLES, COLONNES, RANGS, bassin_capsules, niveaux
from .squelette import ETOFFE, ETOFFE_TOURS, RANG, poids_pans, unitaire


DT = 1.0 / 30


@njit(cache=True, fastmath=True)
def _tient(x, p, q, r, s, haut, bas, force, wa, wb):
    """Garde la distance entre deux points de la nappe dans [bas, haut]."""
    dx, dy, dz = x[r, s, 0] - x[p, q, 0], x[r, s, 1] - x[p, q, 1], x[r, s, 2] - x[p, q, 2]
    n = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
    if n > haut:
        g = (n - haut) / n
    elif n < bas:
        g = force * (n - bas) / n
    else:
        return
    x[p, q, 0] += wa * g * dx; x[p, q, 1] += wa * g * dy; x[p, q, 2] += wa * g * dz
    x[r, s, 0] -= wb * g * dx; x[r, s, 1] -= wb * g * dy; x[r, s, 2] -= wb * g * dz


@njit(cache=True, fastmath=True)
def _simule(lim, x, Lv, Lh, Ld, A, B, ray, marges, raide, ouvre, siege, sous, tours, vent, amorti):
    """`lim` (F, L, C, 3) : la nappe portée par le bassin et les cuisses ; `x` (L, C, 3) : départ. Renvoie (F, L, C, 3)."""
    F, L, C, M = lim.shape[0], lim.shape[1], lim.shape[2], A.shape[1]
    v, prec = np.zeros((L, C, 3)), np.zeros((L, C, 3))
    a, b, va, vb = np.zeros((M, 3)), np.zeros((M, 3)), np.zeros((M, 3)), np.zeros((M, 3))
    frotte = np.zeros((L, C, 4))
    out = np.zeros((F, L, C, 3))
    dt = DT / sous
    for f in range(F):
        f0 = f - 1 if f else 0
        for s in range(sous):
            w = (s + 1) / sous
            for m in range(M):
                for e in range(3):
                    a[m, e] = A[f0, m, e] * (1 - w) + A[f, m, e] * w
                    b[m, e] = B[f0, m, e] * (1 - w) + B[f, m, e] * w
                    va[m, e] = (A[f, m, e] - A[f0, m, e]) / DT
                    vb[m, e] = (B[f, m, e] - B[f0, m, e]) / DT
            for r in range(L):
                for c in range(C):
                    frotte[r, c, 3] = 0.0
                    for e in range(3):
                        prec[r, c, e] = x[r, c, e]
                        but = lim[f0, r, c, e] * (1 - w) + lim[f, r, c, e] * w
                        if r == 0:
                            x[r, c, e] = but
                            continue
                        v[r, c, e] = (v[r, c, e] + (vent[e] - (981.0 if e == 2 else 0.0)) * dt) * amorti
                        x[r, c, e] += v[r, c, e] * dt
                        x[r, c, e] += (but - x[r, c, e]) * raide[r, c]
            for it in range(tours):
                for r in range(1, L):
                    for c in range(C):
                        _tient(x, r - 1, c, r, c, Lv[r - 1, c], 0.95 * Lv[r - 1, c], 0.5, 0.0 if r == 1 else 0.35, 1.0 if r == 1 else 0.65)
                for r in range(1, L):
                    for c in range(C):
                        d = (c + 1) % C
                        _tient(x, r, c, r, d, ouvre[r] * Lh[r, c], 0.6 * Lh[r, c], 0.25, 0.5, 0.5)
                        k = 0.0 if r == 1 else 0.2
                        _tient(x, r - 1, c, r, d, 1.06 * ouvre[r] * Ld[r - 1, c, 0], 0.0, 0.0, k, 0.3)
                        _tient(x, r - 1, d, r, c, 1.06 * ouvre[r] * Ld[r - 1, c, 1], 0.0, 0.0, k, 0.3)
                        if r > 2:
                            _tient(x, r - 2, c, r, c, 1e9, 0.80 * (Lv[r - 1, c] + Lv[r - 2, c]), 0.25, 0.3, 0.4)
                for m in range(M):
                    R = max(ray[m, 0], ray[m, 1]) + 2.5
                    bx, hx = min(a[m, 0], b[m, 0]) - R, max(a[m, 0], b[m, 0]) + R
                    by, hy = min(a[m, 1], b[m, 1]) - R, max(a[m, 1], b[m, 1]) + R
                    bz, hz = min(a[m, 2], b[m, 2]) - R, max(a[m, 2], b[m, 2]) + R
                    ux, uy, uz = b[m, 0] - a[m, 0], b[m, 1] - a[m, 1], b[m, 2] - a[m, 2]
                    l = ux * ux + uy * uy + uz * uz + 1e-9
                    for r in range(1, L):
                        for c in range(C):
                            px, py, pz = x[r, c, 0], x[r, c, 1], x[r, c, 2]
                            if pz < bz or pz > hz or px < bx or px > hx or py < by or py > hy:
                                continue
                            if raide[r, c] >= 0.5:
                                continue
                            t = min(max(((px - a[m, 0]) * ux + (py - a[m, 1]) * uy + (pz - a[m, 2]) * uz) / l, 0.0), 1.0)
                            dx, dy, dz = px - a[m, 0] - t * ux, py - a[m, 1] - t * uy, pz - a[m, 2] - t * uz
                            n = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
                            e_ = ray[m, 0] * (1 - t) + ray[m, 1] * t + marges[r, c, m] - n
                            if e_ > 0.0:
                                g = e_ / n
                                x[r, c, 0] += g * dx; x[r, c, 1] += g * dy; x[r, c, 2] += g * dz
                                frotte[r, c, 3] = 1.0
                                for e in range(3):
                                    frotte[r, c, e] = va[m, e] * (1 - t) + vb[m, e] * t
                for r in range(1, L):
                    for c in range(C):
                        if siege[f, 4] > 0.0 and raide[r, c] < 0.5 and siege[f, 0] < x[r, c, 0] < siege[f, 1] and siege[f, 2] < x[r, c, 1] < siege[f, 3] and x[r, c, 2] < siege[f, 4] + 0.6:
                            # dans le siège : ressortir par le dessus, ou par l'avant si c'est plus court
                            haut, avant = siege[f, 4] + 0.6 - x[r, c, 2], x[r, c, 1] - siege[f, 2]
                            if haut <= avant and haut < 9.0:
                                x[r, c, 2] += haut
                            elif avant < 15.0:
                                x[r, c, 1] -= avant
                            if frotte[r, c, 3] == 0.0:
                                frotte[r, c, 0] = frotte[r, c, 1] = frotte[r, c, 2] = 0.0
                                frotte[r, c, 3] = 1.0
                        if x[r, c, 2] < 1.0:
                            x[r, c, 2] = 1.0
            for r in range(1, L):
                for c in range(C):
                    n = 0.0
                    for e in range(3):
                        u = (x[r, c, e] - prec[r, c, e]) / dt
                        if frotte[r, c, 3] > 0.0:
                            u = frotte[r, c, e] + 0.55 * (u - frotte[r, c, e])
                        if e == 2 and u > 90.0:                       # une jupe se soulève, elle ne saute pas
                            u = 90.0
                        v[r, c, e] = u
                        n += u * u
                    n = n ** 0.5
                    if n > 380.0:
                        for e in range(3):
                            v[r, c, e] *= 380.0 / n
        for r in range(L):
            for c in range(C):
                for e in range(3):
                    out[f, r, c, e] = x[r, c, e]
    return out


def _tournees(w, p, x):
    """Meilleure rotation et position (F, 3, 3), (F, 3) qui amènent les points p (n, 3) de poids w sur x (F, n, 3)."""
    s = w.sum()
    a, b = (w[:, None] * p).sum(0) / s, np.einsum("n,fni->fi", w, x) / s
    H = np.einsum("n,fni,nj->fij", w, x - b[:, None], p - a)
    U, _, V = np.linalg.svd(H)
    d = np.ones((len(x), 3))
    d[:, 2] = np.sign(np.linalg.det(U @ V))
    return (U * d[:, None]) @ V, a, b


@njit(cache=True, fastmath=True)
def _repousse(X, A, B, ray, marges):
    """Ce qui manque à chaque point (F, n, 3) pour rester hors des jambes : un déplacement (F, n, 3)."""
    out = np.zeros_like(X)
    for f in range(X.shape[0]):
        for i in range(X.shape[1]):
            pire = 0.0
            for m in range(A.shape[1]):
                ux, uy, uz = B[f, m, 0] - A[f, m, 0], B[f, m, 1] - A[f, m, 1], B[f, m, 2] - A[f, m, 2]
                px, py, pz = X[f, i, 0] - A[f, m, 0], X[f, i, 1] - A[f, m, 1], X[f, i, 2] - A[f, m, 2]
                t = min(max((px * ux + py * uy + pz * uz) / (ux * ux + uy * uy + uz * uz + 1e-9), 0.0), 1.0)
                dx, dy, dz = px - t * ux, py - t * uy, pz - t * uz
                n = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
                e = ray[m, 0] * (1 - t) + ray[m, 1] * t + marges[i, m] - n
                if e > pire:
                    pire = e
                    out[f, i, 0], out[f, i, 1], out[f, i, 2] = e * dx / n, e * dy / n, e * dz / n
    return out


def _suit(repos, p0, X, tours=5):
    """Les os d'étoffe qui, avec les poids des vêtements, ramènent au mieux les points de repos p0 sur X (F, n, 3)."""
    W, prise = poids_pans(repos, p0)
    bon = prise > 0.35
    W, p0, X = W[bon] / prise[bon, None], p0[bon], X[:, bon]
    F, K = len(X), W.shape[1]
    c = repos[ETOFFE]
    Q, T = np.empty((F, K, 3, 3)), np.empty((F, K, 3))
    for k in range(K):
        r, a, b = _tournees(W[:, k] ** 2 + 1e-9, p0, X)
        Q[:, k], T[:, k] = r, b + np.einsum("fij,j->fi", r, c[k] - a)
    fait = np.einsum("nk,fkij,nkj->fni", W, Q, p0[:, None] - c, optimize=True) + np.einsum("nk,fki->fni", W, T)
    for _ in range(tours):
        for k in range(K):
            s = W[:, k] > 0.02
            w = W[s, k]
            mien = np.einsum("fij,nj->fni", Q[:, k], p0[s] - c[k]) + T[:, None, k]
            reste = (X[:, s] - fait[:, s]) / np.maximum(w, 0.15)[None, :, None] * 0.9 + mien
            r, a, b = _tournees(w * w, p0[s], reste)
            t = b + np.einsum("fij,j->fi", r, c[k] - a)
            fait[:, s] += w[None, :, None] * (np.einsum("fij,nj->fni", r, p0[s] - c[k]) + t[:, None] - mien)
            Q[:, k], T[:, k] = r, t
    return Q, T, fait, bon


class Drape:
    """La nappe d'une carrure. `pend(...)` renvoie les rotations, avec les os d'étoffe, et la place de ces os."""

    def __init__(self, rep, gab):
        self.rep, self.gab, self.p = rep, gab, rep.p
        p = self.p
        z = niveaux(p)
        self.axe = np.array([p[RANG[f"etoffe_{k}_0"]][:2] for k in range(ETOFFE_TOURS)]).mean(0)
        a = np.arange(COLONNES) * 2 * np.pi / COLONNES
        sym = np.minimum(a, 2 * np.pi - a)
        self.sens = np.column_stack([np.sin(a), -np.cos(a)])
        rayon = lambda t: np.stack([np.interp(sym, ANGLES, l) for l in t])
        etroit = np.array(gab["nappe"])
        self.etroit, self.large = (self._anneau(rayon(t), z) for t in (etroit, etroit + np.array(gab["ampleur"])))
        x = self.etroit
        self.Lv = np.linalg.norm(x[1:] - x[:-1], axis=-1)
        self.Lh = np.linalg.norm(np.roll(x, -1, 1) - x, axis=-1)
        self.Ld = np.stack([np.linalg.norm(np.roll(x, -1, 1)[1:] - x[:-1], axis=-1), np.linalg.norm(x[1:] - np.roll(x, -1, 1)[:-1], axis=-1)], -1)
        h = np.linspace(0, 1, RANGS)
        self.raide = np.interp(h, [0, 0.08, 0.16, 0.24, 0.30, 1], [1.0, 0.5, 0.15, 0.02, 0.0, 0.0])
        self.ouvre = np.interp(h, [0, 0.2, 0.5, 1], [1.02, 1.12, 1.4, 1.75])

    def _anneau(self, rayon, z):
        return np.concatenate([self.axe + rayon[..., None] * self.sens, np.broadcast_to(z[:, None, None], (*rayon.shape, 1))], -1)

    def _chevauche(self, R, P):
        """La nappe (F, L, C, 3) portée comme un pantalon large : toujours du bon côté des deux jambes, même assis."""
        p, x = self.p, self.etroit
        s = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
        zt, zk = p[RANG["thigh_l"]][2], p[RANG["calf_l"]][2]
        bas, mollet = s((zt + 6 - x[..., 2]) / 14), s((zk + 5 - x[..., 2]) / 10)
        g = s(0.5 + x[..., 0] / 22)
        y = np.zeros((len(R), *x.shape))
        for os, w in [("pelvis", 1 - bas)] + [(f"{o}_{c}", bas * q * f) for c, f in (("l", g), ("r", 1 - g)) for o, q in (("thigh", 1 - mollet), ("calf", mollet))]:
            i = RANG[os]
            y += w[..., None] * (np.einsum("fij,lcj->flci", R[:, i], x - p[i]) + P[:, None, None, i])
        return y

    def volumes(self, R, P, jambes):
        """Jambes habillées et hanches : bouts (F, M, 3) et rayons (M, 2), en mouvement puis au repos."""
        A, B, r, A0, B0 = jambes(self.rep, self.gab["jambe"], R, P)
        h, i = bassin_capsules(self.gab, self.p), RANG["pelvis"]
        a, b = (np.stack([P[:, i] + R[:, i] @ (q - self.p[i]) for q in h[:, k]], 1) for k in (0, 1))
        rh = np.array([[x] * 2 for x in h[:, 2, 0]])
        return np.concatenate([A, a], 1), np.concatenate([B, b], 1), np.concatenate([r, rh]), np.concatenate([A0, h[:, 0]]), np.concatenate([B0, h[:, 1]])

    def bord(self, P, bassin, siege):
        """Distance du bassin au bord avant du siège (cm) : là où la cuisse passe sous le plan de l'assise, 15 au plus."""
        t = np.linspace(0, 1, 40)[:, None, None]
        loin = []
        for c in "lr":
            x = P[:, RANG[f"thigh_{c}"]] * (1 - t) + P[:, RANG[f"calf_{c}"]] * t
            sous = x[..., 2] - 7.0 * self.p[RANG["head"]][2] / 150 < siege - 1.5
            loin.append(np.where(sous, bassin[:, 1] - x[..., 1], 99.0).min(0))
        return float(np.clip(np.percentile(np.minimum(*loin), 10), 4.0, 15.0))

    def pend(self, R, bassin, jambes, boucle=True, vitesse=0.0, siege=None, marge=2.2, pose=45, retouches=4):
        F = len(R)
        P = self.rep.place(R, bassin)
        A, B, ray, A0, B0 = self.volumes(R, P, jambes)
        u = B0 - A0
        x0 = self.etroit
        s = np.clip(((x0[:, :, None] - A0) * u).sum(-1) / ((u * u).sum(-1) + 1e-9), 0, 1)
        jeu = np.linalg.norm(x0[:, :, None] - A0 - s[..., None] * u, axis=-1) - (ray[:, 0] + (ray[:, 1] - ray[:, 0]) * s)
        marges = np.minimum(marge, jeu - 0.1)
        lim = self._chevauche(R, P)                                 # le haut y reste attaché, le reste n'en garde que le départ
        tour = (max(1, int(np.ceil(50 / F))) if boucle else 0) * F           # assez longtemps pour oublier le départ
        ordre = np.concatenate([np.zeros(pose, int), np.arange(tour + F) % F])
        banc, raide = np.zeros((F, 5)), np.repeat(self.raide[:, None], COLONNES, 1)
        if siege:
            # on est assis dessus : ce pan-là ne glisse plus entre la cuisse et le banc
            bord = self.bord(P, bassin, siege)
            pris = (np.median(lim[..., 2], 0) < siege + 3.5) & (np.median(lim[..., 1] - bassin[:, None, None, 1], 0) > 2 - bord)
            pris &= np.arange(RANGS)[:, None] > 1
            raide[pris] = 0.6
            lim[..., 2] = np.where(pris, np.maximum(lim[..., 2], siege + 0.5), lim[..., 2])
            banc[:] = np.column_stack([bassin[:, 0] - 30, bassin[:, 0] + 30, bassin[:, 1] - bord, bassin[:, 1] + 30, np.full(F, float(siege))])
        a = np.ascontiguousarray
        X = _simule(a(lim[ordre]), a(lim[0].copy()), self.Lv, self.Lh, self.Ld, a(A[ordre]), a(B[ordre]), ray, marges, raide, self.ouvre, a(banc[ordre]), 8, 8,
                    np.array([0.0, 0.9 * vitesse, 0.0]), 0.982)[-F:]
        if boucle:                                                  # dernier petit raccord
            n = min(8, F // 3)
            e = X[0] - (2 * X[-1] - X[-2])
            for k in range(n):
                X[F - n + k] += e * ((k + 1) / (n + 1)) ** 2 * 0.5
        X = gaussian_filter1d(X, 0.7, axis=0, mode="wrap" if boucle else "nearest")
        # les os ne reproduisent pas chaque pli : là où la jupe affichée toucherait une jambe, on vise un peu plus loin
        but, mg = X.reshape(F, -1, 3).copy(), marges.reshape(-1, len(ray))
        for k in range(1 + retouches):
            Q, T, fait, bon = _suit(self.p, x0.reshape(-1, 3), but, 5)
            if k < retouches:
                but[:, bon] += _repousse(a(fait), a(A), a(B), ray, a(mg[bon]))
        ecart = np.linalg.norm(fait - X.reshape(F, -1, 3)[:, bon], axis=-1)
        R = R.copy()
        R[:, ETOFFE] = Q
        self.dernier = {"nappe": X, "ecart": ecart}
        return R, T

    def surface(self, R, T, bassin):
        """Dessus des jupes larges : points (F, n, 3) et normales vers l'extérieur, pour que les mains restent dehors."""
        x = self.large
        W, prise = poids_pans(self.p, x.reshape(-1, 3))
        c, pel = self.p[ETOFFE], RANG["pelvis"]
        p0 = x.reshape(-1, 3)
        X = np.einsum("nk,fkij,nkj->fni", W, R[:, ETOFFE], p0[:, None] - c, optimize=True) + np.einsum("nk,fki->fni", W, T)
        X += (1 - prise)[None, :, None] * (bassin[:, None] + np.einsum("fij,nj->fni", R[:, pel], p0 - self.p[pel]))
        X = X.reshape(len(R), *x.shape)
        n = np.cross(np.roll(X, -1, 2) - np.roll(X, 1, 2), np.gradient(X, axis=1))
        n *= np.sign((n * (X - X.mean(2, keepdims=True))).sum(-1, keepdims=True))
        return X.reshape(len(R), -1, 3).copy(), unitaire(n).reshape(len(R), -1, 3).copy()
