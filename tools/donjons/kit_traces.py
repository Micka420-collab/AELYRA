"""Ce que les pas, la chaîne et la barre du gardien ont laissé sur le sol de sa salle.

Chaque marque est posée sur les dalles vraies, qu'on interroge point par point : elle en suit la pente et s'interrompt aux joints.
Rien ne dépasse de deux millimètres, le sol du combat reste plat. Et rien n'est là pour faire joli : les sillons courbes sont à la
portée de sa barre, les empreintes de maillons vont droit vers ceux qu'il vise, et deux paires de pas gravées devant sa porte
disent où se tenir pour la relève.

Repère : celui de la salle, tourné pour que la chaîne de garde coure sur l'axe des x."""
import numpy as np

from .formes import Maille, alea, normales

PALE = (1.0, 0.0, 1.0, 0)                                   # l'ardoise rayée à sec : sa propre poudre, à peine plus claire qu'elle
CRU = (0.10, 0.62, 0.55, 0)                                 # au fond des coups, la pierre broyée
DEDANS = 0.0008                                             # une marque flotte de moins d'un millimètre : assez pour ne pas clignoter
POUDRE, SABLE = "Ardoise", "Calcaire"
HAUT = 0.0050                                               # aucune marque au-dessus : le sol du combat varie de six millimètres au plus


class Sol:
    """La hauteur du sol posé. `pieces` : [(module, matrice 4×4)] ; on ne garde que les faces qui regardent le ciel."""

    def __init__(self, pieces, d=0, case=0.4):
        tri = []
        for mo, g in pieces:
            g = np.asarray(g, float)
            for p, _, _, _, t, _ in mo.maille(min(d, 1)).lots:
                w = (p @ g[:3, :3].T + g[:3, 3])[t]
                n = np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])
                tri.append(w[n[:, 2] > 0.6 * np.linalg.norm(n, axis=1)])
        self.t, self.case = np.concatenate(tri), case
        bas, haut = np.floor(self.t[:, :, :2].min(1) / case).astype(int), np.floor(self.t[:, :, :2].max(1) / case).astype(int)
        cases = {}
        for i, (a, b) in enumerate(zip(bas, haut)):
            for x in range(a[0], b[0] + 1):
                for y in range(a[1], b[1] + 1):
                    cases.setdefault((x, y), []).append(i)
        self.cases = {k: np.array(v) for k, v in cases.items()}

    def __call__(self, q):
        """Hauteur sous chaque point (n, 2) ; rien là où il n'y a pas de pierre."""
        q = np.asarray(q, float)
        z, c = np.full(len(q), np.nan), np.floor(q / self.case).astype(int)
        cle, ou = np.unique(c, axis=0, return_inverse=True)
        for k, (x, y) in enumerate(cle):
            i = self.cases.get((int(x), int(y)))
            if i is None:
                continue
            j = np.flatnonzero(ou.ravel() == k)
            a, b, e = self.t[i, 0], self.t[i, 1] - self.t[i, 0], self.t[i, 2] - self.t[i, 0]
            det = b[:, 0] * e[:, 1] - b[:, 1] * e[:, 0]
            det = np.where(np.abs(det) < 1e-12, np.nan, det)
            w = q[j][:, None, :] - a[None, :, :2]
            u, v = (w[..., 0] * e[:, 1] - w[..., 1] * e[:, 0]) / det, (b[:, 0] * w[..., 1] - b[:, 1] * w[..., 0]) / det
            h = np.where((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6), a[:, 2] + u * b[:, 2] + v * e[:, 2], -np.inf).max(1)
            z[j] = np.where(np.isfinite(h), h, np.nan)
        return z

    def couche(self):
        """Une marque posée sur une autre passe un demi-millimètre plus haut : deux marques au même niveau clignoteraient."""
        self.rang = (getattr(self, "rang", -1) + 1) % 5
        return 0.00045 * self.rang


def _raie(m, sol, q, large, c=PALE, matiere=POUDRE, tient=None):
    """Un sillon le long de `q` (k, 2), large de `large` (k,) ; `tient` (k,) : combien la pierre a marqué, de 0 à 1."""
    q, large = np.asarray(q, float), np.broadcast_to(large, len(q))
    if tient is not None:
        large, tient = large * np.clip(tient, 0.2, 1), tient > 0.06
    t = np.gradient(q, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.column_stack([-t[:, 1], t[:, 0]]) * large[:, None] / 2
    b = np.concatenate([q + n, q - n])
    z, h = sol(b), sol.couche()
    k = len(q)
    bon = np.isfinite(z) & (z > -0.013) & (z < HAUT - h)
    bon = bon[:k] & bon[k:] & (np.abs(z[:k] - z[k:]) < 0.006)
    if tient is not None:
        bon &= tient
    i = np.flatnonzero(bon[:-1] & bon[1:] & (np.abs(np.diff(z[:k])) < 0.007))
    if not len(i):
        return 0
    f = np.concatenate([np.stack([i, i + k, i + k + 1], 1), np.stack([i, i + k + 1, i + 1], 1)])
    p = np.column_stack([b, np.nan_to_num(z) + DEDANS + h])
    u, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    w = np.cross(p[u][f][:, 1] - p[u][f][:, 0], p[u][f][:, 2] - p[u][f][:, 0])
    f[w[:, 2] < 0] = f[w[:, 2] < 0][:, ::-1]
    m.ajoute(p[u], f, p[u][:, :2] / 2, matiere, n=np.tile((0, 0, 1.0), (len(u), 1)), c=np.tile(c, (len(u), 1)))
    return len(f)


def _eclat(m, sol, o, r, rayon, c=CRU, matiere=SABLE, k=11, aplat=1.0, cap=0.0):
    """Une tache aux bords cassés, posée sur la pierre."""
    a = np.sort(r.uniform(0, 2 * np.pi, k))
    e = rayon * r.uniform(0.62, 1.12, k)
    x, y = e * np.cos(a), e * np.sin(a) * aplat
    q = np.column_stack([np.cos(cap) * x - np.sin(cap) * y, np.sin(cap) * x + np.cos(cap) * y]) + o
    q = np.vstack([np.asarray(o)[None], q])
    z, h = sol(q), sol.couche()
    if not np.isfinite(z).all() or np.ptp(z) > 0.008 or z.min() < -0.013 or z.max() > HAUT - h:
        return 0
    f = [(0, i + 1, (i + 1) % k + 1) for i in range(k)]
    m.ajoute(np.column_stack([q, z + DEDANS + h]), f, q / 2, matiere, n=np.tile((0, 0, 1.0), (k + 1, 1)), c=np.tile(c, (k + 1, 1)))
    return k


def _dans(a, l, pas):
    return np.linspace(0, l, max(3, int(np.ceil(l / pas)) + 1)) + a


def _hoquet(s, r, part):
    """Un trait qui saute : ce qui frotte rebondit, mord, puis lâche. Rend une force de 0 à 1, effilée à chaque reprise."""
    f = np.concatenate([r.uniform(4, 13, 3), r.uniform(26, 80, 3)])
    p = r.uniform(0, 6.28, 6)
    b = sum(w * np.sin(s * k + g) for w, k, g in zip((1, 1, 1, 0.8, 0.8, 0.8), f, p)) / 2.6
    seuil = np.quantile(b, 1 - min(part, 0.97))
    return np.clip((b - seuil) / 0.34, 0, 1)


def traces(pieces, entree, sortie, vises=(), portees=(3.6, 6.0, 14.0), demi=0.36, mur=16.0, d=0):
    """`entree`, `sortie`, `vises` : caps en radians, comptés depuis la chaîne. `portees` : les trois cercles du cadran."""
    m = Maille()
    if d > 1:                                               # au-delà de quinze mètres, un sillon d'un centimètre ne se voit plus
        return m
    sol, r, pas = Sol(pieces, d), alea("traces", d), (0.028, 0.11)[d]
    # la chaîne de garde fouette le sol de part et d'autre de sa rigole
    for i in range((96, 40)[d]):
        s, l = (1, -1)[i % 2], 0.22 + 1.7 * r.uniform() ** 2.2
        x0, y0 = r.uniform(-mur, mur - l), s * (demi + 0.06 + 1.15 * r.beta(1.1, 2.6))
        t = _dans(0, l, pas)
        a, g = r.normal(0, 0.085), r.normal(0, 0.10) / l
        for j in range(int(r.integers(1, 4)) if d == 0 else 1):
            e = j * r.uniform(0.016, 0.050)
            q = np.column_stack([x0 + t, y0 + s * e + a * t + g * t ** 2])
            if (np.abs(q[:, 1]) < demi + 0.02).any():
                continue
            _raie(m, sol, q, r.uniform(0.003, 0.011) * np.clip(np.sin(np.pi * np.clip(t / l, 0.02, 0.98)) * 1.8, 0.25, 1), (r.uniform(0.80, 1.0), 0.0, 1.0, 0), tient=_hoquet(t, r, r.uniform(0.40, 0.85)))
    for i in range((70, 24)[d]):                            # et l'écorne là où elle retombe
        s = (1, -1)[i % 2]
        _eclat(m, sol, np.array([r.uniform(-mur, mur), s * (demi + 0.05 + abs(r.normal(0, 0.28)))]), r, r.uniform(0.014, 0.052), (r.uniform(0.0, 0.25), r.uniform(0.45, 0.8), 0.6, 0), aplat=r.uniform(0.4, 0.9), cap=r.uniform(0, 3.1))
    # « Un » : la barre balaie devant lui, toujours à la même portée
    for i in range((15, 8)[d]):
        ou = entree if i % 3 else float(r.choice(vises)) if len(vises) else entree
        rr, ouv = r.uniform(0.60, 0.985) * portees[0], r.uniform(0.35, 1.5)
        a0 = ou + r.normal(0, 0.45) - ouv / 2
        t = _dans(0, ouv * rr, pas)
        for j in range(int(r.integers(1, 4)) if d == 0 else 1):
            rj = rr - j * r.uniform(0.02, 0.06) + 0.05 * np.sin(t / (ouv * rr) * np.pi) * r.uniform(-1, 1)
            an = a0 + t / rr
            _raie(m, sol, np.column_stack([rj * np.cos(an), rj * np.sin(an)]), r.uniform(0.004, 0.015) * np.clip(1.7 * np.sin(np.pi * np.clip(t / t[-1], 0.02, 0.98)), 0.2, 1), (r.uniform(0.80, 1.0), 0.0, 1.0, 0), tient=_hoquet(t, r, r.uniform(0.35, 0.8)))
    # « Deux » : la chaîne jetée droit devant imprime ses maillons, deux flancs puis une tranche
    for c0 in (entree, *vises):
        cap, r0, r1 = c0 + r.normal(0, 0.05), r.uniform(1.6, 2.6), r.uniform(0.72, 0.97) * portees[2]
        u, v = np.array([np.cos(cap), np.sin(cap)]), np.array([-np.sin(cap), np.cos(cap)])
        for k, x in enumerate(np.arange(r0, r1, 0.215)):
            if r.uniform() < 0.34 or (d and k % 2):
                continue
            o, e = u * x + v * 0.05 * np.sin(x * 1.3 + cap), 0.5 * r.uniform(0.11, 0.17)
            cote = (0.046, -0.046) if k % 2 == 0 else (0.0,)
            for y in cote:
                t = np.linspace(-e, e, (6, 3)[d])
                _raie(m, sol, o + v * y + np.outer(t, u) + np.outer(np.sign(y) * 0.020 * (1 - (t / e) ** 2), v), 0.011 * np.clip(1.5 * (1 - (t / e) ** 2) + 0.15, 0, 1), (r.uniform(0.75, 1.0), 0.0, 1.0, 0))
    # « Trois » : il frappe autour de lui ; la pierre éclate en étoile
    for i in range(7):
        a, x = r.uniform(0, 2 * np.pi), r.uniform(0.52, 0.94) * portees[1]
        o = x * np.array([np.cos(a), np.sin(a)])
        if abs(o[1]) < demi + 0.5:
            o[1] = np.sign(o[1] or 1) * (demi + 0.75)
        for j in range((9, 3)[d]):
            _eclat(m, sol, o + r.normal(0, 0.055, 2), r, r.uniform(0.02, 0.062), (r.uniform(0.0, 0.3), r.uniform(0.4, 0.75), 0.7, 0))
        n = int(r.integers(6, 10))
        for j in range(n):
            l, b = r.uniform(0.18, 0.95), 2 * np.pi * (j + r.uniform(-0.3, 0.3)) / n
            s = _dans(0.04, l, pas)
            w = b + np.cumsum(r.normal(0, 0.13 if d == 0 else 0.2, len(s)))
            q = o + np.column_stack([np.cumsum(np.cos(w)), np.cumsum(np.sin(w))]) * (s[1] - s[0])
            _raie(m, sol, q, 0.011 * (1 - 0.85 * (s - s[0]) / l), (0.0, 1.0, 0.0, 0), "Ardoise")
    # la barre qu'il traîne depuis sa porte, et ses pas de cendre
    t = np.linspace(0, 1, (300, 70)[d])
    x = 14.1 - 11.3 * t
    a = sortie + 0.10 * np.sin(2.4 * np.pi * t) * (1 - t) + 0.10 * t
    for e, w, part in ((0.0, 0.015, 0.8), (0.085, 0.009, 0.55)):
        _raie(m, sol, np.column_stack([x * np.cos(a), x * np.sin(a)]) + e * np.column_stack([-np.sin(a), np.cos(a)]), w, (1.0, 0.0, 1.0, 0), tient=_hoquet(t * 12, r, part))
    for k, x in enumerate(np.arange(13.2, 2.4, -0.96)):
        s = (1, -1)[k % 2]
        o = x * np.array([np.cos(sortie), np.sin(sortie)]) + (0.72 + 0.20 * s) * np.array([-np.sin(sortie), np.cos(sortie)])
        _pas(m, sol, o, sortie + np.pi + 0.10 * s, 0.44, r, d, s, force=np.clip(0.35 + 0.05 * k, 0, 0.8))
    return m


def _semelle(q, l):
    """Distance signée au bord d'une semelle ferrée longue de `l`, la pointe vers +x : l'avant, puis le talon, séparés."""
    x, y = q[:, 0] / l, q[:, 1] / l
    avant = np.hypot((x - 0.13) / 1.75, y) - 0.165 - 0.030 * np.clip(x / 0.3, -0.6, 1)
    avant = np.maximum(avant, -0.115 - x)
    talon = np.maximum(np.hypot((x + 0.31) / 1.15, y) - 0.145, x + 0.175)
    return np.minimum(avant, talon) * l


def _pas(m, sol, o, cap, l, r, d, cote, force=0.6):
    """Une empreinte de cendre : la semelle a retenu la poussière, et les joints l'ont bue."""
    n = (26, 9)[d]
    g = np.stack(np.meshgrid(np.linspace(-0.55, 0.55, n), np.linspace(-0.24, 0.24, max(4, n // 2)), indexing="ij"), -1).reshape(-1, 2) * l
    u, v = np.array([np.cos(cap), np.sin(cap)]), np.array([-np.sin(cap), np.cos(cap)])
    q, s = o + np.outer(g[:, 0], u) + np.outer(g[:, 1], v) * cote, _semelle(g, l)
    z = sol(q)
    k = max(4, n // 2)
    i = np.arange(len(g)).reshape(n, k)
    a, b, c, e = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    mange = r.uniform(size=len(f)) < 1 - force
    f = f[(s[f].max(1) < 0.004) & np.isfinite(z[f]).all(1) & (np.ptp(z[f], axis=1) < 0.006) & (z[f].min(1) > -0.013) & (z[f].max(1) < HAUT) & ~mange]
    if not len(f):
        return
    j, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    if cote < 0:
        f = f[:, ::-1]
    m.ajoute(np.column_stack([q[j], z[j] + DEDANS]), f, q[j] / 2, SABLE, n=np.tile((0, 0, 1.0), (len(j), 1)), c=np.tile((0.0, 0.66, 0.1, 0), (len(j), 1)))


FACTION = (1.20, 0.40)                                      # demi-largeur et demi-profondeur : elle tient entre le disque de combat et les bottes de l'arche


def dalle_de_faction(d=0):
    """Devant la porte, deux paires de pas gravées dans l'ardoise. La sienne est polie par les années ; celle d'à côté, à la taille d'un homme, n'a jamais servi.

    La pointe des pieds regarde la salle, vers -y. Huit millimètres de haut, rien où buter."""
    m, r = Maille(), alea("faction", 0)
    l, p = FACTION
    pas = (0.0135, 0.045, 0.16, 0.5)[d]
    x, y = np.linspace(-l, l, int(2 * l / pas) + 1), np.linspace(-p, p, max(3, int(2 * p / pas) + 1))
    q = np.stack(np.meshgrid(x, y, indexing="ij"), -1).reshape(-1, 2)
    ronge = 0.010 * np.sin(q[:, 0] * 9.1 + 1.0) * np.sin(q[:, 1] * 13.0) + 0.006 * np.sin(q[:, 0] * 31 + q[:, 1] * 17)
    bord = np.minimum(l - np.abs(q[:, 0]), p - np.abs(q[:, 1])) + ronge * 0.35
    lisse = lambda v, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    z = 0.008 * lisse(bord, 0.0, 0.016) - 0.004 * (bord < 0.0)
    z += 0.0007 * np.sin(q[:, 0] * 23 + 3 * np.sin(q[:, 1] * 11)) * np.sin(q[:, 1] * 19)
    c = np.column_stack([np.full(len(q), 0.44), 0.10 + 0.35 * lisse(bord, 0.05, 0.0), 0.15 + 0.65 * lisse(bord, 0.03, 0.008), np.zeros(len(q))])
    for cx, long, flou, lui in ((-0.57, 0.50, 0.030, True), (0.57, 0.33, 0.006, False)):
        creuse = np.zeros(len(q))
        for s in (-1, 1):
            e = q - (cx + s * long * 0.31, 0.0)
            a = np.radians(7 * s)                           # les pointes s'ouvrent un peu
            f = np.column_stack([-e[:, 1], e[:, 0]]) @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
            creuse = np.maximum(creuse, lisse(-_semelle(f * (1, s), long), -flou * 0.4, flou))
        z -= creuse * (0.0062 if lui else 0.0050)
        if lui:                                             # le poli déborde de la trace : il a pivoté là, des milliers de nuits
            tour = np.exp(-((q[:, 0] - cx) ** 2 / 0.16 + q[:, 1] ** 2 / 0.11))
            c[:, 0] += 0.30 * tour + 0.14 * creuse
            c[:, 1] *= 1 - 0.8 * tour
            c[:, 2] += 0.45 * tour
        else:                                               # la poussière s'est assise au fond, personne ne l'a chassée
            c[:, 0] -= 0.10 * creuse
            c[:, 1] += 0.62 * creuse
    n = len(y)
    i = np.arange(len(q)).reshape(len(x), n)
    a, b, e, f = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    t = np.concatenate([np.stack([a, b, e], 1), np.stack([a, e, f], 1)])
    s = np.column_stack([q, z])
    m.ajoute(s, t, q + r.uniform(0, 1, 2), "Ardoise", n=normales(s, t), c=np.clip(c, 0, 1))
    if d < 3:
        _filets(m, d, r)
    return m


def _filets(m, d, r):
    """Le cuivre du règlement autour de chaque semelle : entier là où personne ne s'est tenu, usé jusqu'à disparaître sous ses pieds."""
    import cv2
    for cx, long, reste in ((-0.57, 0.50, 0.45), (0.57, 0.33, 1.0)):
        for cote in (-1, 1):
            pas = long / 150
            x, y = np.meshgrid(np.arange(-0.62 * long, 0.62 * long, pas), np.arange(-0.32 * long, 0.32 * long, pas), indexing="ij")
            e = _semelle(np.column_stack([x.ravel(), y.ravel()]), long).reshape(x.shape)
            traits, _ = cv2.findContours((e < 0.014).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            a = np.radians(7 * cote)
            for k in traits:
                k = k[:, 0, ::-1].astype(float)
                f = np.column_stack([x[:, 0][k[:, 0].astype(int)], y[0][k[:, 1].astype(int)]])
                f = f[:: (4, 11, 26)[d]]
                f = (np.roll(f, 1, 0) + f * 2 + np.roll(f, -1, 0)) / 4 * (1, cote)
                f = f @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
                q = np.column_stack([f[:, 1] + cx + cote * long * 0.31, -f[:, 0]])
                n = len(q)
                u = np.roll(q, -1, 0) - np.roll(q, 1, 0)
                u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
                v = np.column_stack([-u[:, 1], u[:, 0]]) * 0.0095
                p = np.column_stack([np.concatenate([q + v, q - v]), np.full(2 * n, 0.0096)])
                i = np.arange(n)
                j = (i + 1) % n
                if reste < 1:
                    g = r.uniform(0, 6.28, 3)
                    b = sum(np.sin(2 * np.pi * i / n * w + o) for w, o in zip((2, 3, 5), g))
                    ok = (b > np.quantile(b, 1 - reste))
                    i, j = i[ok], j[ok]
                t = np.concatenate([np.stack([i, i + n, j + n], 1), np.stack([i, j + n, j], 1)])
                w = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])[:, 2]
                t[w < 0] = t[w < 0][:, ::-1]
                m.ajoute(p, t, p[:, :2], "Cuivre", n=np.tile((0, 0, 1.0), (2 * n, 1)), c=np.tile((0.80, 0.02, 0.9, 0) if reste < 1 else (0.90, 0.30, 0.45, 0), (2 * n, 1)))


def polit(fabrique, *args, couronnes=((15.72, 0.46, 0.9), (2.35, 0.55, 0.7)), d=0, **options):
    """Un secteur du sol, usé par les rondes : un chemin large d'un pas au pied du mur, et l'endroit où il tourne sur lui-même."""
    m = fabrique(*args, d=d, **options)
    for k, (p, n, uv, c, t, mat) in enumerate(m.lots):
        if mat != "Ardoise" or c is None:
            continue
        x = np.hypot(p[:, 0], p[:, 1])
        w = sum(f * np.exp(-((x - a) / l) ** 2) for a, l, f in couronnes) * (0.80 + 0.20 * np.sin(p[:, 0] * 2.3 + 1.1 * np.sin(p[:, 1] * 1.7)))
        c = np.array(c, float)
        c[:, 0] = np.clip(c[:, 0] + 0.30 * w * (c[:, 1] < 0.6), 0, 1)
        c[:, 1] = np.clip(c[:, 1] * (1 - 0.45 * w), 0, 1)
        c[:, 2] = np.clip(c[:, 2] + 0.50 * w, 0, 1)
        m.lots[k] = (p, n, uv, c, t, mat)
    return m
