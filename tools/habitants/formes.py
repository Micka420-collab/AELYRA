"""Formes dures et cuirs : chaussures montées sur le pied, cordes torsadées, sacs, et tout ce qui se tient en main.

Chaque forme est une `Coque` : sommets, quadrilatères, et un dépliage en centimètres, comme les étoffes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import ConvexHull

from .champ import Champ, triangles
from .mesures import Mesures
from .squelette import unitaire


@dataclass
class Coque:
    nom: str
    x: np.ndarray            # (n, 3) cm
    f: np.ndarray            # (m, 4) quadrilatères, orientés vers l'extérieur
    uv: np.ndarray           # (n, 2) cm

    def miroir(self, nom=None) -> "Coque":
        return Coque(nom or self.nom, self.x * [-1, 1, 1], self.f[:, ::-1], self.uv * [-1, 1])

    def deplace(self, rot=np.eye(3), t=(0, 0, 0), ech=1.0) -> "Coque":
        return Coque(self.nom, (self.x * ech) @ np.asarray(rot).T + np.asarray(t, float), self.f, self.uv * (ech if np.isscalar(ech) else 1.0))


def reunit(nom, *c: Coque) -> Coque:
    d, x, f, uv, large = 0, [], [], [], 0.0
    for k in c:
        x.append(k.x); f.append(k.f + d); uv.append(k.uv + [large - k.uv[:, 0].min(), -k.uv[:, 1].min()])
        d += len(k.x)
        large += np.ptp(k.uv[:, 0]) + 1.0
    return Coque(nom, np.concatenate(x), np.concatenate(f), np.concatenate(uv))


def nappe(nom, p: np.ndarray, ferme_u=False, retourne=False) -> Coque:
    """Grille (nu, nv, 3) → coque. `ferme_u` : le premier et le dernier rang de u se touchent, avec une couture d'UV."""
    if ferme_u:
        p = np.concatenate([p, p[:1]])
    nu, nv = p.shape[:2]
    k = np.arange(nu * nv).reshape(nu, nv)
    f = np.stack([k[:-1, :-1], k[1:, :-1], k[1:, 1:], k[:-1, 1:]], -1).reshape(-1, 4)
    du = np.concatenate([np.zeros((1, nv)), np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=-1), axis=0)])
    dv = np.concatenate([np.zeros((nu, 1)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=-1), axis=1)], axis=1)
    tour = np.median(du[-1]) if nu > 1 else 1.0
    u = du / np.maximum(du[-1:], 1e-9) * tour
    v = np.repeat(dv.mean(0, keepdims=True), nu, 0)
    return Coque(nom, p.reshape(-1, 3), f[:, ::-1] if retourne else f, np.stack([u, v], -1).reshape(-1, 2))


def reperes(c: np.ndarray, haut=(0, 0, 1), ferme=False):
    """Repères sans torsion le long d'une courbe : tangente, normale, binormale."""
    t = np.gradient(c, axis=0) if not ferme else np.roll(c, -1, 0) - np.roll(c, 1, 0)
    t = unitaire(t)
    n = np.empty_like(t)
    h = np.asarray(haut, float)
    if abs(t[0] @ h) > 0.95:
        h = np.array([1.0, 0, 0])
    n[0] = unitaire(h - (h @ t[0]) * t[0])
    for i in range(1, len(c)):
        q = n[i - 1] - (n[i - 1] @ t[i]) * t[i]
        n[i] = unitaire(q)
    if ferme:                                                   # répartit l'écart de fermeture sur tout le tour
        q = n[-1] - (n[-1] @ t[0]) * t[0]
        a = np.arctan2(np.cross(q, n[0]) @ t[0], q @ n[0])
        for i in range(len(c)):
            w = a * i / len(c)
            n[i] = np.cos(w) * n[i] + np.sin(w) * np.cross(t[i], n[i])
    return t, n, np.cross(t, n)


def tube(nom, c, rayon, seg=10, ferme=False, bouts=True, profil=None) -> Coque:
    """Tube le long d'une courbe ; `rayon` constant ou par point ; `profil(psi, s)` module le rayon (torons, cannelures)."""
    c = np.asarray(c, float)
    r = np.broadcast_to(np.asarray(rayon, float), (len(c),)).copy()
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    t, n, b = reperes(c, ferme=ferme)
    if bouts and not ferme:                                     # extrémités arrondies
        k = np.array([0.0, 0.6, 0.9])
        c = np.concatenate([c[:1] - t[:1] * (r[0] * (1 - k)[:, None] * 0.6), c, c[-1:] + t[-1:] * (r[-1] * (1 - k[::-1])[:, None] * 0.6)])
        r = np.concatenate([r[0] * (k + 1e-3), r, r[-1] * (k[::-1] + 1e-3)])
        n, b, s = (np.concatenate([np.repeat(q[:1], 3, 0), q, np.repeat(q[-1:], 3, 0)]) for q in (n, b, s))
    psi = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    m = np.ones((seg, len(c))) if profil is None else profil(psi[:, None], s[None, :])
    p = c[None] + (r * m)[..., None] * (np.cos(psi)[:, None, None] * n + np.sin(psi)[:, None, None] * b)
    if ferme:
        p = np.concatenate([p, p[:, :1]], axis=1)
    return nappe(nom, p, ferme_u=True)


def corde(nom, c, rayon=0.8, seg=9, torons=3, pas=5.0, ferme=False) -> Coque:
    """Corde à `torons` brins : les creux tournent autour de l'axe."""
    return tube(nom, c, rayon, seg, ferme, profil=lambda a, s: 0.80 + 0.20 * np.abs(np.cos(0.5 * torons * (a - 2 * np.pi * s / pas))))


def tourne(nom, profil, seg=28, centre=(0, 0, 0)) -> Coque:
    """Solide de révolution : profil (rayon, hauteur) du bas vers le haut."""
    q = np.asarray(profil, float)
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    p = np.stack([q[None, :, 0] * np.cos(a)[:, None], q[None, :, 0] * np.sin(a)[:, None], np.repeat(q[None, :, 1], seg, 0)], -1)
    return nappe(nom, p + np.asarray(centre, float), ferme_u=True)


def boite(nom, demi, arrondi=0.35, n=10) -> Coque:
    """Boîte aux angles doux (superellipsoïde), centrée à l'origine."""
    a, b = np.linspace(-np.pi, np.pi, 4 * n + 1)[:-1], np.linspace(-np.pi / 2, np.pi / 2, 2 * n + 1)
    e = arrondi
    sp = lambda x: np.sign(x) * np.abs(x) ** e
    p = np.stack([demi[0] * sp(np.cos(b))[None] * sp(np.cos(a))[:, None], demi[1] * sp(np.cos(b))[None] * sp(np.sin(a))[:, None], np.repeat((demi[2] * sp(np.sin(b)))[None], len(a), 0)], -1)
    return nappe(nom, p, ferme_u=True)


# ---- chaussures ----------------------------------------------------------------------------------------
def _sections(v, t, plans, phi):
    """Enveloppe convexe de chaque coupe : centres (lissés le long du pied) et rayons dans les directions phi."""
    polys = []
    for c, e1, e2, n, demi_plan in plans:
        d = (v - c) @ n
        s = d[t]
        k = (s > 0).sum(1)
        c_ = t[(k > 0) & (k < 3)]
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = d[c_[:, a]], d[c_[:, b]]
            m = (da > 0) != (db > 0)
            w = (da[m] / (da[m] - db[m]))[:, None]
            pts.append(v[c_[m, a]] * (1 - w) + v[c_[m, b]] * w)
        p = np.concatenate(pts) if pts else np.zeros((0, 3))
        if demi_plan is not None:
            p = p[(p - demi_plan[0]) @ demi_plan[1] > 0]
        q = np.column_stack([(p - c) @ e1, (p - c) @ e2])
        polys.append(q[ConvexHull(q).vertices] if len(q) >= 6 else None)
    i = np.arange(len(plans))
    bon = np.array([h is not None for h in polys])
    mil = np.array([0.5 * (h.min(0) + h.max(0)) if h is not None else (np.nan, np.nan) for h in polys])
    mil = np.column_stack([gaussian_filter1d(np.interp(i, i[bon], mil[bon, k]), 1.5, mode="nearest") for k in range(2)])
    dirs = np.column_stack([np.sin(phi), np.cos(phi)])
    r = np.full((len(plans), len(phi)), np.nan)
    for j in np.nonzero(bon)[0]:
        h = polys[j] - mil[j]
        e = np.roll(h, -1, axis=0) - h
        nn = np.column_stack([e[:, 1], -e[:, 0]])
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        o = np.maximum((nn * h).sum(1), 0.15)
        den = dirs @ nn.T
        with np.errstate(divide="ignore", invalid="ignore"):
            r[j] = np.where(den > 1e-9, o / den, np.inf).min(1)
    for k in range(len(phi)):
        r[:, k] = np.interp(i, i[bon], r[bon, k])
    return mil, r


def chausse(m: Mesures, faces, tige=12.0, cuir=0.45, jeu=0.35, revers=0.0, pointe=1.6, plis=0.22, pas=0.8, nphi=56, graine=3, nom="botte"):
    """Chaussure ou botte du pied gauche, montée par coupes successives autour du pied. Renvoie (dessus, semelle).

    `tige` : hauteur au-dessus de la cheville ; `revers` : rabat en haut de la tige ; `plis` : creux à la cheville.
    """
    h, g, a = m.jambe("l")
    vraie = m.v[:, 0] > 0.3
    t = triangles(faces)
    t = t[vraie[t].all(1) & (m.v[t][:, :, 2].max(1) < g[2] + 6)]
    bout = m.v[(m.v[:, 0] > 0) & (m.v[:, 2] < 6)][:, 1].min()
    piv = np.array([a[0], a[1] - 8.5, a[2] + 4.5])
    phi = np.linspace(0, 2 * np.pi, nphi, endpoint=False)
    ex = np.array([1.0, 0, 0])
    plans, chemin = [], []
    zs = np.arange(a[2] + tige, piv[2], -pas)
    for z in zs:                                                # tige : coupes horizontales
        k = np.interp(z, [a[2], g[2]], [0, 1])
        c = np.array([a[0] + (g[0] - a[0]) * k, a[1] + (g[1] - a[1]) * k + 1.0, z])
        plans.append((c, ex, np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), None)); chemin.append(("t", z))
    for w in np.radians(np.linspace(0, 90, max(8, int(14 / pas)))):  # talon : coupes en éventail autour du cou-de-pied
        d = np.array([0, np.cos(w), -np.sin(w)])
        prof = 8.5 * np.cos(w) + 6.5 * np.sin(w)
        plans.append((piv + d * prof, ex, d, np.array([0, np.sin(w), np.cos(w)]), (piv, d))); chemin.append(("e", w))
    for y in np.arange(piv[1] - pas, bout + 0.4, -pas):         # avant du pied : coupes verticales
        plans.append((np.array([a[0] + 0.3, y, 3.2]), ex, np.array([0, 0, -1.0]), np.array([0, 1.0, 0]), None)); chemin.append(("p", y))
    mil, r = _sections(m.v, t, plans, phi)
    plans = [(c + a_ * e1 + b_ * e2, e1, e2, n, q) for (c, e1, e2, n, q), (a_, b_) in zip(plans, mil)]
    r = gaussian_filter(np.concatenate([r, r, r], 1), (1.3, 1.6), mode="nearest")[:, nphi:2 * nphi] + cuir + jeu
    n_t = sum(1 for c in chemin if c[0] == "t")
    # plis de marche : au cou-de-pied et à la cheville, devant surtout
    bruit = gaussian_filter(np.random.default_rng(graine).normal(size=(len(r), nphi)), (1.1, 4.0), mode=("nearest", "wrap"))
    bruit /= np.abs(bruit).max() + 1e-9
    i = np.arange(len(r))
    force = np.exp(-((i - n_t - 2) / (5.0 / pas)) ** 2) * 1.0 + 0.35 * (i < n_t)
    r += plis * 2.0 * bruit * force[:, None]
    p = np.stack([c + rr[:, None] * (np.sin(phi)[:, None] * e1 + np.cos(phi)[:, None] * e2) for (c, e1, e2, _, _), rr in zip(plans, r)], 1)
    # bout arrondi : quelques coupes qui se referment
    fin = p[:, -1]
    centre = np.array([fin[:, 0].mean(), 0, 2.4])
    cap = []
    for q in np.radians([22, 42, 60, 75, 86]):
        s, av = np.cos(q), np.sin(q) * pointe
        b = fin.copy()
        b[:, 0] = centre[0] + (fin[:, 0] - centre[0]) * s
        b[:, 2] = centre[2] + (fin[:, 2] - centre[2]) * s ** 0.8
        b[:, 1] = fin[:, 1] - av
        cap.append(b)
    p = np.concatenate([p, np.stack(cap, 1)], 1)
    p[..., 2] = np.maximum(p[..., 2], 0.9)                      # le dessus s'arrête sur la semelle
    if revers > 0:                                              # rabat : on remonte, on tourne, on redescend
        hautb = p[:, 0]
        c0 = hautb.mean(0)
        dirh = unitaire((hautb - c0) * [1, 1, 0])
        rab = []
        for k in np.linspace(1, 0, max(4, int(revers / pas))):
            z = np.interp(a[2] + tige - revers * k, [c[1] for c in chemin[:n_t]][::-1], np.arange(n_t)[::-1])
            j = int(np.clip(round(float(z)), 0, n_t - 1))
            base = p[:, j] * [1, 1, 0] + [0, 0, a[2] + tige - revers * k]
            rab.append(base + dirh * (cuir + 0.35 + 0.25 * k))
        rab.append(hautb + dirh * 0.35 + [0, 0, 0.45])
        p = np.concatenate([np.stack(rab, 1), p], 1)
    dessus = nappe(nom, p, ferme_u=True, retourne=True)
    # semelle : contour du pied vu de dessus, débordant un peu
    b = p[..., :2][p[..., 2] < 3.0]
    hull = b[ConvexHull(b).vertices]
    hull = hull[np.argsort(np.arctan2(hull[:, 1] - hull[:, 1].mean(), hull[:, 0] - hull[:, 0].mean()))]
    from .patrons import repartit
    cont = repartit(np.concatenate([hull, hull[:1]]), 48)[:-1]
    cont = gaussian_filter1d(cont, 1.0, axis=0, mode="wrap")
    mil = cont.mean(0)
    # cambrure : le côté intérieur se creuse
    creux = np.exp(-((cont[:, 1] - (a[1] - 5.0)) / 4.5) ** 2) * (cont[:, 0] < mil[0]) * 1.1
    cont = cont + np.column_stack([creux, np.zeros(len(cont))])
    dehors = unitaire(np.column_stack([np.gradient(cont[:, 1]), -np.gradient(cont[:, 0])]))
    dehors *= np.sign(((cont - mil) * dehors).sum(1, keepdims=True))
    anneaux = [np.column_stack([mil + (cont - mil) * 0.02, np.zeros(len(cont))]), np.column_stack([cont + dehors * 0.25, np.zeros(len(cont))]),
               np.column_stack([cont + dehors * 0.45, np.full(len(cont), 0.25)]), np.column_stack([cont + dehors * 0.45, np.full(len(cont), 0.95)]),
               np.column_stack([cont + dehors * 0.20, np.full(len(cont), 1.15)]), np.column_stack([cont - dehors * 0.9, np.full(len(cont), 1.2)])]
    q = np.stack(anneaux, 1)
    sem = nappe("semelle", q, ferme_u=True)
    # orientation : la paroi doit regarder dehors
    f0 = sem.f[3]
    nrm = np.cross(sem.x[f0[1]] - sem.x[f0[0]], sem.x[f0[3]] - sem.x[f0[0]])
    if nrm @ np.append(dehors[0], 0) < 0:
        sem.f = sem.f[:, ::-1]
    return dessus, sem


# ---- autour de la taille -----------------------------------------------------------------------------------
def tour_de_taille(m: Mesures, champ: Champ, z: float, ecart: float, n=96, incline=0.0):
    """Courbe fermée posée sur les vêtements, à la hauteur z ; `incline` : pente vers la hanche gauche (cm)."""
    from .vestiaire import rayon_libre
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.column_stack([np.sin(a), -np.cos(a), np.zeros(n)])
    centre = m.milieu(z)
    c = centre + np.column_stack([np.zeros(n), np.zeros(n), -incline * np.sin(a)])
    r = rayon_libre(champ, c, d, ecart, m.depart(z, d))
    # une corde tendue passe sur les creux : enveloppe convexe des rayons
    p = r[:, None] * d[:, :2]
    h = ConvexHull(p).vertices
    from .patrons import repartit
    q = repartit(np.concatenate([p[h], p[h[:1]]]), n)[:-1]
    q = gaussian_filter1d(q, 1.0, axis=0, mode="wrap")
    b = np.arctan2(q[:, 0], -q[:, 1])
    return np.column_stack([q + centre[:2], centre[2] - incline * np.sin(b)])


def longe(m: Mesures, champ: Champ, z: float, rayon=0.75, tours=2, bouts=(34.0, 26.0), angle=35.0, incline=1.5) -> Coque:
    """La longe d'Oréa : une corde enroulée à la taille, nouée sur la hanche gauche, un anneau d'os au bout.

    Tout Oréen en porte une. Sur un Titan qui marche, on s'attache avant de se pencher.
    """
    pieces, centre = [], m.milieu(z)
    for k in range(tours):
        c = tour_de_taille(m, champ, z + (k - (tours - 1) / 2) * 1.9 * rayon, rayon * 0.95, incline=incline * (1 + 0.4 * k))
        pieces.append(corde(f"tour{k}", c, rayon, ferme=True))
    w = np.radians(angle)
    from .vestiaire import rayon_libre
    d = np.array([[np.sin(w), -np.cos(w), 0.0]])
    r = rayon_libre(champ, centre[None], d, rayon + 0.3, m.depart(z, d))[0]
    noeud = centre + (r + rayon * 0.9) * d[0] - [0, 0, incline * np.sin(w)]
    lat = np.array([np.cos(w), np.sin(w), 0.0])
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    boucle = noeud + 1.7 * rayon * np.cos(a)[:, None] * lat + 1.25 * rayon * np.sin(a)[:, None] * [0, 0, 1.0] + 0.5 * rayon * np.sin(2 * a)[:, None] * d[0]
    pieces.append(corde("noeud", boucle, rayon * 1.05, ferme=True))
    for k, l in enumerate(bouts):
        s = np.linspace(0, l, max(6, int(l / 2.2)))
        c = noeud + (-1) ** k * lat * (0.8 + 1.6 * np.sin(np.clip(s / 12, 0, 1.4)))[:, None] - s[:, None] * [0, 0, 1.0]
        ecr = champ.lit(c)
        for _ in range(25):                                     # le bout pend devant les vêtements, sans les traverser
            loin = ecr < rayon + 0.35
            if not loin.any():
                break
            c[loin] += 0.5 * d[0]
            ecr = champ.lit(c)
        c = gaussian_filter1d(c, 1.2, axis=0, mode="nearest")
        pieces.append(corde(f"bout{k}", c, rayon * 0.92))
        if k == 0:
            a = np.linspace(0, 2 * np.pi, 18, endpoint=False)
            an = c[-1] - [0, 0, 2.2] + 2.0 * np.cos(a)[:, None] * lat + 2.0 * np.sin(a)[:, None] * [0, 0, 1.0]
            pieces.append(tube("anneau", an, 0.5, 8, ferme=True))
    return reunit("longe", *pieces)


def sacoche(m: Mesures, champ: Champ, z: float, angle=-62.0, taille=(7.5, 3.4, 8.5), descend=9.0) -> Coque:
    """Sacoche de cuir pendue à la ceinture, avec son rabat."""
    from .vestiaire import rayon_libre
    w = np.radians(angle)
    d = np.array([np.sin(w), -np.cos(w), 0.0])
    c = m.milieu(z) - [0, 0, descend]
    zs = np.linspace(-taille[2], taille[2], 5)
    r = max(rayon_libre(champ, (c + [0, 0, k])[None], d[None], 0.4, m.depart(z + k, d[None]))[0] for k in zs)
    lat = np.array([np.cos(w), np.sin(w), 0.0])
    R = np.column_stack([lat, d, [0, 0, 1.0]])
    if np.linalg.det(R) < 0:
        R[:, 0] *= -1
    corps = boite("sac", (taille[0], taille[1], taille[2]), 0.45)
    corps.x[:, 1] *= 1 + 0.18 * np.clip(-corps.x[:, 2] / taille[2], -1, 1)
    rabat = boite("rabat", (taille[0] * 1.06, taille[1] * 1.16, taille[2] * 0.52), 0.42)
    rabat.x[:, 2] += taille[2] * 0.56
    return reunit("sacoche", corps.deplace(R, c + (r + taille[1]) * d), rabat.deplace(R, c + (r + taille[1]) * d))
