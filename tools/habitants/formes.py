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
    grille: np.ndarray | None = None      # une chaussure garde ses coupes (angles, rangs, 3), et où commence chaque partie
    rangs: dict | None = None

    def miroir(self, nom=None) -> "Coque":
        return Coque(nom or self.nom, self.x * [-1, 1, 1], self.f[:, ::-1], self.uv * [-1, 1], self.grille, self.rangs)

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
    bout_ = cap[-1].mean(0) - [0, 0.04 * pointe, 0]
    cap.append(np.repeat(bout_[None], len(fin), 0))             # dernier rang : un seul point, le bout est fermé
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
    rab_ = p.shape[1] - len(plans) - len(cap)                   # rangs du rabat, puis tige, talon, avant du pied, bout
    dessus.grille, dessus.rangs = p, dict(tige=rab_, talon=rab_ + n_t, avant=rab_ + sum(c[0] != "p" for c in chemin), bout=p.shape[1] - len(cap), fin=p.shape[1])
    # semelle : contour du pied vu de dessus, débordant un peu
    b = p[..., :2][p[..., 2] < 3.0]
    hull = b[ConvexHull(b).vertices]
    hull = hull[np.argsort(np.arctan2(hull[:, 1] - hull[:, 1].mean(), hull[:, 0] - hull[:, 0].mean()))]
    from .patrons import repartit
    cont = repartit(np.concatenate([hull, hull[:1]]), 96)[:-1]
    cont = gaussian_filter1d(cont, 2.0, axis=0, mode="wrap")
    mil = cont.mean(0)
    # cambrure : le côté intérieur se creuse
    creux = np.exp(-((cont[:, 1] - (a[1] - 5.0)) / 4.5) ** 2) * (cont[:, 0] < mil[0]) * 1.1
    cont = cont + np.column_stack([creux, np.zeros(len(cont))])
    dehors = unitaire(np.column_stack([np.gradient(cont[:, 1]), -np.gradient(cont[:, 0])]))
    dehors *= np.sign(((cont - mil) * dehors).sum(1, keepdims=True))
    # le talon se détache de la semelle : entre lui et l'avant du pied, le cuir ne touche pas le sol
    y0, y1 = cont[:, 1].min(), cont[:, 1].max()
    l_pied = y1 - y0
    monte = lambda y: 0.62 * np.clip((y1 - 0.27 * l_pied - y) / 0.35, 0, 1) * np.clip((y - (y0 + 0.40 * l_pied)) / (0.16 * l_pied), 0, 1)
    arche = monte(cont[:, 1])
    cran = np.exp(-((cont[:, 1] - (y1 - 0.27 * l_pied)) / 0.5) ** 2)
    rg = lambda o, z: np.column_stack([cont + dehors * np.broadcast_to(o, (len(cont),))[:, None], np.broadcast_to(z, (len(cont),))])
    fond = mil + (cont - mil) * 0.02
    anneaux = [np.column_stack([fond, np.full(len(cont), 0.35)]), rg(-0.9, 0.0 + arche), rg(0.18 - 0.35 * cran, 0.0 + arche), rg(0.34 - 0.30 * cran, 0.18 + 0.8 * arche),
               rg(0.34, 0.86), rg(0.62, 0.90), rg(0.70, 1.00), rg(0.62, 1.12), rg(0.10, 1.16), rg(-0.9, 1.20)]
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


def liens(m: Mesures, champ: Champ, z: float, large=1.7, bouts=(25.0, 20.0)) -> Coque:
    """Les liens d'un tablier : une bande de toile à la taille, nouée dans le dos en deux coques et deux pans qui pendent."""
    from .vestiaire import rayon_libre
    c = tour_de_taille(m, champ, z, 0.22, incline=0.0)
    c = np.concatenate([c, c[:1]])
    pieces = [nappe("lien", np.stack([c + [0, 0, k * large / 2] for k in (-1, 0, 1)], 1))]
    centre, d = m.milieu(z), np.array([0.0, 1.0, 0.0])
    o = centre + (rayon_libre(champ, centre[None], d[None], 0.3, m.depart(z, d[None]))[0] + 0.5) * d
    h = np.array([0, 0, large / 2])
    a = np.linspace(0, 2 * np.pi, 15)
    pieces.append(nappe("noeud", np.stack([o + np.column_stack([0.95 * np.sin(a), 0.5 - 0.5 * np.cos(a), 0 * a]) + k * h * 0.85 for k in (-1, 0, 1)], 1)))
    t = np.linspace(0, 1, 17)
    for s in (1.0, -1.0):                                       # une coque : l'aller dessus, le retour dessous
        x = s * 6.4 * np.sin(np.pi * t) ** 0.8
        prof = 0.5 + 0.9 * np.sin(np.pi * t) * np.where(t < 0.5, 1.6, 0.5)
        bas = -2.4 * np.sin(np.pi * t) ** 2 - 1.1 * (t - 0.5)
        m_ = o + np.column_stack([x, prof, bas])
        pieces.append(nappe("coque", np.stack([m_ + k * h * (0.55 + 0.6 * np.sin(np.pi * t))[:, None] for k in (-1, 0, 1)], 1)))
    for k, l in enumerate(bouts):
        u = np.linspace(0, 1, 12)
        s = 1.0 if k else -1.0
        q = o + np.column_stack([s * (1.0 + 3.2 * u), 0.5 + 0.5 * np.sin(3 * u), -l * u])
        for _ in range(25):
            loin = champ.lit(q) < 0.45
            if not loin.any():
                break
            q[loin] += 0.4 * d
        q = gaussian_filter1d(q, 1.0, axis=0, mode="nearest")
        biais = np.array([1.0, 0.0, 0.12 * s]) * large / 2
        pieces.append(nappe("pan", np.stack([q + j * biais for j in (-1, 0, 1)], 1)))
    return reunit("liens", *pieces)


# ---- sur la tête et au cou ---------------------------------------------------------------------------------
def crane(tete: np.ndarray, incline=0.0):
    """Centre et repère du crâne : (centre, avant, gauche, haut). `incline` : pente vers l'arrière, en degrés."""
    zc = tete[:, 2].max() - 11.5
    bande = tete[np.abs(tete[:, 2] - zc) < 2.0]
    a = np.radians(incline)
    return np.array([0.0, 0.5 * (bande[:, 1].min() + bande[:, 1].max()), zc]), np.array([0, -np.cos(a), np.sin(a)]), np.array([1.0, 0, 0]), np.array([0, np.sin(a), np.cos(a)])


def _calotte(tete, champ, ecart, incline, angles, nphi):
    """Points posés à `ecart(b, ph)` cm du crâne, sur une grille d'angles depuis le sommet."""
    from .vestiaire import rayon_libre
    c, av, ga, ha = crane(tete, incline)
    ph = np.linspace(0, 2 * np.pi, nphi, endpoint=False)
    P, B = np.meshgrid(ph, angles, indexing="ij")
    d = np.sin(B)[..., None] * (np.cos(P)[..., None] * av + np.sin(P)[..., None] * ga) + np.cos(B)[..., None] * ha
    R = rayon_libre(champ, c, d.reshape(-1, 3), 0.0, 32.0).reshape(P.shape)
    R = gaussian_filter(np.concatenate([R[-8:], R, R[:8]]), (2.0, 1.0), mode="nearest")[8:-8]
    return c, d, R + ecart(B, P), P, B


def bonnet(tete, champ, hauteur=2.5, bord=4.5, incline=25.0, cotes=46, graine=1, tombe=0.0, jusque=91.0) -> Coque:
    """Bonnet de laine côtelé, bord retourné ; `tombe` : pointe molle qui bascule vers l'arrière (cm) ; `jusque` : où s'arrête le bord, en degrés depuis le sommet."""
    bruit = np.random.default_rng(graine).normal(size=(184, 30))
    bruit = gaussian_filter(bruit, (7, 2.5), mode=("wrap", "nearest"))
    bruit /= np.abs(bruit).max()
    b = np.linspace(0.02, np.radians(jusque), 30)
    c, d, R, P, B = _calotte(tete, champ, lambda b, p: 0.55 + hauteur * np.exp(-(b / 0.75) ** 2), incline, b, 184)
    R += 0.10 * np.cos(cotes * P) * np.clip(B / 0.5, 0, 1) + 0.55 * bruit * np.clip(1.6 - B, 0, 1)
    q = c + R[..., None] * d
    if tombe:
        k = np.clip(1 - B / 0.9, 0, 1) ** 1.5
        q += k[..., None] * np.array([0, tombe, -0.55 * tombe])
    # bord retourné : il remonte en suivant la maille du dessous, puis sa tranche rentre contre elle
    l = np.concatenate([np.zeros((len(q), 1)), np.cumsum(np.linalg.norm(np.diff(q[:, ::-1], axis=1), axis=-1), axis=1)], 1)
    suit = lambda s_: np.stack([[np.interp(s_, l[i], q[i, ::-1, k]) for k in range(3)] for i in range(len(q))])
    n_ = np.cross(np.roll(q, -1, 0) - np.roll(q, 1, 0), np.gradient(q, axis=1))
    n_ = unitaire(gaussian_filter1d(n_ * np.sign((n_ * d).sum(-1, keepdims=True)), 3.0, axis=0, mode="wrap"))
    suit_n = lambda s_: np.stack([[np.interp(s_, l[i], n_[i, ::-1, k]) for k in range(3)] for i in range(len(q))])
    h, bas = q[:, -1], unitaire(q[:, -1] - q[:, -2])
    cote = 0.11 * np.cos(cotes * 0.5 * P[:, :1])
    lache = gaussian_filter1d(np.random.default_rng(graine + 7).normal(size=len(q)), 12, mode="wrap")
    lache = 0.16 * (lache / np.abs(lache).max())[:, None]       # la laine baille un peu par endroits
    rab = [h + 0.34 * n_[:, -1] + 0.34 * bas, h + 0.70 * n_[:, -1] + 0.12 * bas]
    for t in np.linspace(0.08, 1, 8):
        rab.append(suit(bord * t) + unitaire(suit_n(bord * t)) * (0.74 + 0.10 * np.sin(np.pi * t) + cote + lache * t))
    rab += [suit(bord + 0.20) + unitaire(suit_n(bord)) * (0.46 + cote + lache), suit(bord + 0.10) + unitaire(suit_n(bord)) * 0.05]
    return nappe("bonnet", np.concatenate([q, np.stack(rab, 1)], 1), ferme_u=True, retourne=False)


def _forme(tete, champ, calotte=9.5, incline=6.0):
    """Le creux d'un chapeau : pied, repère, rayon du tour de tête par angle, hauteur."""
    from .vestiaire import rayon_libre
    c, av, ga, ha = crane(tete, incline)
    ph = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    d = np.cos(ph)[:, None] * av + np.sin(ph)[:, None] * ga
    pied = c + 1.5 * ha
    r0 = gaussian_filter1d(rayon_libre(champ, pied, d, 0.5, 30.0), 3, mode="wrap")
    return pied, av, ga, ha, ph, d, r0, max(calotte, (tete @ ha).max() - pied @ ha + 1.0)


def sous_chapeau(x, tete, champ, calotte=9.5, plat=0.55, incline=6.0, **_):
    """Range des points de cheveux sous la calotte. Renvoie (points, lesquels sont cachés)."""
    pied, av, ga, ha, ph, _, r0, hmax = _forme(tete, champ, calotte, incline)
    q = x - pied
    h, a, b = q @ ha, q @ av, q @ ga
    r = np.hypot(a, b)
    an = np.mod(np.arctan2(b, a), 2 * np.pi)
    lim = np.interp(an, np.r_[ph, 2 * np.pi], np.r_[r0, r0[0]]) * np.clip(1 - np.clip(h / hmax, 0, 1) ** (2 / plat), 0, 1) ** (plat / 2) - 0.35
    k = np.where((h > -0.4) & (r > lim), np.maximum(lim, 0.1) / np.maximum(r, 1e-6), 1.0)
    return pied + h[:, None] * ha + (a * k)[:, None] * av + (b * k)[:, None] * ga, h > 1.4


def chapeau(tete, champ, bord=11.0, calotte=9.5, plat=0.55, incline=6.0, onde=0.9, releve=0.10, graine=2, nom="chapeau") -> Coque:
    """Chapeau de paille ou de feutre : calotte, puis aile qui ondule un peu. Un seul tenant, dessus et dessous."""
    pied, _, _, ha, ph, d, r0, hmax = _forme(tete, champ, calotte, incline)
    g = np.random.default_rng(graine)
    vague = sum(g.normal() * np.cos(k * ph + g.uniform(0, 6.3)) / k for k in (1, 2, 3, 4))
    vague *= onde / (np.abs(vague).max() + 1e-9)
    rangs = []
    for t in np.linspace(0, 1, 14):                             # calotte : superellipse
        a = t * np.pi / 2
        rangs.append(pied + (r0 * np.sin(a) ** plat)[:, None] * d + hmax * np.cos(a) ** plat * ha)
    for t in np.linspace(0.06, 1, 10):                          # aile, dessus
        rangs.append(pied + (r0 + bord * t)[:, None] * d + ((vague * t ** 1.5 + releve * bord * t ** 2 - 1.2 * np.sin(np.pi * min(t, 1) * 0.5) * 0.6)[:, None]) * ha)
    dessus = np.stack(rangs, 1)
    dessous = dessus[:, :12:-1] - 0.35 * ha                      # aile, dessous
    return nappe(nom, np.concatenate([dessus, dessous], 1), ferme_u=True)


def _pan(q, d, longueur, champ, ecart, pas=1.1, tombe=0.17):
    """Un bout d'écharpe quitte le cou dans la direction `d`, se courbe sous son poids et se pose sur la poitrine."""
    q, d, tr = np.asarray(q, float), unitaire(np.asarray(d, float)), []
    for i in range(int(longueur / pas)):
        d = unitaire(d * (1 - tombe) + np.array([0, 0, -tombe]))
        r = q + d * pas
        e = ecart(i * pas)
        for _ in range(3):
            v = float(champ.lit(r[None])[0])
            if v > 90 or v >= e:
                break
            r = r + champ.pente(r[None])[0] * (e - v)
        d, q = unitaire(r - q), r
        tr.append(r)
    return np.array(tr)


def echarpe(m: Mesures, champ: Champ, large=7.0, epais=1.5, bouts=(38.0, 30.0), z=None, graine=5, ecarte=52.0) -> Coque:
    """Écharpe de laine : un pan devant, à droite ; elle contourne la nuque, croise par-dessus ce pan, refait le tour et retombe à gauche.

    Chaque tour se pose sur le précédent : `couche` dit combien d'épaisseurs séparent la laine du cou."""
    from .vestiaire import rayon_libre
    cou = m.os("neck_01")
    z = cou[2] + 2.0 if z is None else z
    g = np.random.default_rng(graine)
    doux = lambda q: (lambda w: w * w * (3 - 2 * w))(np.clip(q, 0, 1))
    tours = 2 - 2 * ecarte / 360
    n = int(52 * tours)
    t = np.linspace(0, tours, n)
    a = -np.radians(ecarte) - 2 * np.pi * t
    couche = lambda q: np.where(q < 1, doux((q - 0.60) / 0.22), 1 + doux((q - 1.60) / 0.22))
    k_ = couche(t)
    e0, e1 = 0.62 * epais, 0.86 * epais                          # le tour du dessous est écrasé
    ep = e0 + (e1 - e0) * np.minimum(k_, 1)
    c0 = np.array([0.0, cou[1] - 0.5, z])
    d = np.column_stack([np.sin(a), -np.cos(a), np.zeros(n)])
    cen = c0 + np.column_stack([np.zeros(n), np.zeros(n), -2.1 * np.cos(a) + 0.9 - 1.5 * np.minimum(k_, 1.4) + 0.5 * np.sin(1.7 * a + g.uniform(0, 6))])
    # le rayon se lit sur toute la hauteur de la bande : un col ou une épaule plus bas l'écartent aussi
    r = np.max([rayon_libre(champ, cen + [0, 0, h], d, 0.12, 17.0) + b_ for h, b_ in ((-0.30 * large, -1.9), (0.0, -0.3), (0.30 * large, -0.3))], 0)
    r = gaussian_filter1d(np.maximum(gaussian_filter1d(r, 2.5, mode="nearest"), r - 0.3), 1.5, mode="nearest") + ep + 2 * e0 * np.minimum(k_, 1) + 2 * e1 * np.maximum(k_ - 1, 0)
    c = cen + r[:, None] * d
    # les deux pans : le premier sous le tour du devant, le second par-dessus
    plat = lambda s: epais * (0.62 - 0.24 * doux(s / 16.0))
    pa = _pan(c[0], c[0] - c[1], bouts[0], champ, lambda s: plat(s) + 0.15)
    dessus = champ.copie()
    u_ = np.array([-1.0, -0.5, 0.0, 0.5, 1.0]) * 0.5 * large
    av = (t > 0.60) & (t < 1.25)
    bande = nappe("b", np.stack([c[av] + d[av] * ep[av, None] + [0, 0, h] for h in u_]))
    dessus.feuille(bande.x, triangles(bande.f), 0.1)
    pb = _pan(c[-1], c[-1] - c[-2], bouts[1], dessus, lambda s: plat(s) + 0.15)
    nb = [len(pa), len(pb)]
    c = np.concatenate([pa[::-1], c, pb])
    c = gaussian_filter1d(c, 1.6, axis=0, mode="nearest")
    tg = unitaire(np.gradient(c, axis=0))
    k = np.arange(len(c))
    libre = np.clip(np.maximum(1 - k / nb[0], 1 - (len(c) - 1 - k) / nb[1]), 0, 1) ** 0.6       # 1 au bout des pans
    deh = np.concatenate([champ.pente(pa[::-1]), d, champ.pente(pb)])
    deh = gaussian_filter1d(unitaire(deh * [1, 1, 0.6]), 3.0, axis=0, mode="nearest")
    o = unitaire(deh - (deh * tg).sum(1, keepdims=True) * tg)
    b = np.cross(tg, o)
    # laine pliée : trois ou quatre bourrelets qui glissent le long de l'écharpe, pas un boudin
    m_ = 40
    psi = np.linspace(0, 2 * np.pi, m_, endpoint=False)
    lisse = lambda s_: (lambda q: q / (np.abs(q).max() + 1e-9))(gaussian_filter1d(g.normal(size=len(c)), s_, mode="nearest"))
    bruit = gaussian_filter(g.normal(size=(m_, len(c))), (1.4, 2.6), mode=("wrap", "nearest"))
    bruit /= np.abs(bruit).max()
    larg = large * 0.5 * (1 + 0.13 * lisse(5)) * (1 + 0.28 * libre)
    prof = np.concatenate([np.full(nb[0], e0), ep, np.full(nb[1], e1)])
    prof = gaussian_filter1d(prof, 3.0, mode="nearest") * (1 + 0.14 * lisse(5)) * (1 - 0.40 * libre)
    ph1, ph2 = 2.2 * lisse(8) + g.uniform(0, 6), 2.6 * lisse(7) + g.uniform(0, 6)
    creux = 0.20 * np.cos(4 * psi[:, None] + ph1) + 0.13 * np.cos(7 * psi[:, None] + ph2)
    plis = 1 + creux * (1 - 0.45 * libre) + 0.12 * bruit
    sn, cs = np.sin(psi), np.cos(psi)
    p = c[None] + (larg * plis * (np.sign(sn) * np.abs(sn) ** 0.85)[:, None])[..., None] * b + (prof * plis * cs[:, None])[..., None] * o
    dedans = -((p - c[None]) * o).sum(-1)                       # le côté du cou reste à sa place : rien n'entre dans la peau
    p += np.clip(dedans - prof * 1.02, 0, None)[..., None] * o
    for _ in range(8):                                          # le bas s'évase sur les épaules au lieu d'y entrer
        e = champ.lit(p.reshape(-1, 3)).reshape(p.shape[:2])
        w = np.where(e > 90, 0.0, np.clip(0.15 - e, 0, 1.0))[..., None] * champ.pente(p.reshape(-1, 3)).reshape(p.shape)
        p += 1.25 * gaussian_filter(w, (1.6, 2.6, 0), mode=("wrap", "nearest", "nearest"))
    fin = lambda q: np.repeat(q.mean(0)[None], len(q), 0)
    return nappe("echarpe", np.concatenate([fin(p[:, 0])[:, None], p, fin(p[:, -1])[:, None]], 1), ferme_u=True, retourne=True)


def ceinturon(c, r, z, large=4.2, epais=0.38, bout=17.0) -> Coque:
    """Ceinture de cuir : la bande, son bout qui dépasse de la boucle, et le passant.

    `c` : centre ; `r` (hauteurs, tours) : rayon de ce qu'elle serre, du bas au haut de la bande ; `z` : sa hauteur par angle.
    """
    n = r.shape[1]
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    o = np.column_stack([np.sin(th), -np.cos(th), np.zeros(n)])
    hs = np.linspace(-0.5, 0.5, len(r))
    ray = lambda a: np.stack([np.interp(a, hs, r[:, i]) for i in range(n)])
    prof = np.array([[-0.5, 0.15], [-0.47, 0.8], [-0.40, 1.0], [0.0, 1.06], [0.40, 1.0], [0.47, 0.8], [0.5, 0.15], [0.44, 0.0], [-0.44, 0.0]])
    place = lambda a, b: c * [1, 1, 0] + (z + large * a)[:, None] * [0, 0, 1.0] + (ray(a) + epais * b)[:, None] * o
    p = np.stack([place(a, b) for a, b in prof])
    p = np.concatenate([p, p[:, :1]], 1)
    bande = nappe("cuir", p, ferme_u=True, retourne=True)
    # le bout : de la boucle vers la hanche gauche, posé sur la bande, pointe arrondie
    rm = float(r.mean())
    k = int(np.ceil(bout / rm / (2 * np.pi) * n))
    i = np.arange(0, k + 1)
    s = i / max(k, 1)
    fin = np.sqrt(np.clip(1 - np.clip((s - 0.90) / 0.10, 0, 1) ** 2, 0, 1)) * 0.995 + 0.005
    sur = epais * (1.02 + 0.55 * np.clip(s / 0.10, 0, 1)) + 0.25 * np.clip((s - 0.45) / 0.55, 0, 1) ** 2
    q = np.stack([c * [1, 1, 0] + (z[i % n] + large * 0.94 * a * fin - 0.35 * s ** 2)[:, None] * [0, 0, 1.0] + (ray(0.0)[i % n] + sur + epais * 0.8 * (b - 0.5) * np.minimum(fin * 3, 1))[:, None] * o[i % n] for a, b in prof])
    queue = nappe("bout", q, ferme_u=True, retourne=True)
    # le passant, une boucle de cuir
    j = int(round(5.2 / rm / (2 * np.pi) * n))
    la = np.linspace(-0.55, 0.55, 5) / rm
    w0 = th[j]
    tour = []
    for w in la:
        oo = np.array([np.sin(w0 + w), -np.cos(w0 + w), 0.0])
        rr = float(np.interp(w0 + w, th, ray(0.0)))
        m = np.array([[-0.56, 0.1], [-0.58, 1.3], [-0.50, 2.15], [0.0, 2.3], [0.50, 2.15], [0.58, 1.3], [0.56, 0.1]])
        tour.append(c * [1, 1, 0] + (z[j] + large * m[:, :1]) * [0, 0, 1.0] + (rr + epais * m[:, 1:]) * oo)
    passant = nappe("passant", np.stack(tour, 0))
    return reunit("ceinturon", bande, queue, passant)


def boucle(c, r, z, large=4.2, epais=0.38, rayon=0.30):
    """Ce qu'il faut pour forger la boucle sur la ceinture : (cadre fermé, ardillon), deux lignes dans l'espace."""
    n = r.shape[1]
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rm = r[len(r) // 2]
    e = lambda x: np.sign(x) * np.abs(x) ** 0.55

    def pose(s, h, d):
        """s cm le long de la ceinture, h cm de haut, d cm au-dessus du cuir."""
        w = np.asarray(s, float) / float(rm.mean())
        rr = np.interp(np.mod(w, 2 * np.pi), np.r_[th, 2 * np.pi], np.r_[rm, rm[0]])
        zz = np.interp(np.mod(w, 2 * np.pi), np.r_[th, 2 * np.pi], np.r_[z, z[0]])
        return c * [1, 1, 0] + np.column_stack([np.sin(w) * (rr + epais + d), -np.cos(w) * (rr + epais + d), zz + h])

    a = np.linspace(0, 2 * np.pi, 33)
    cadre = pose(2.5 * e(np.cos(a)) - 0.6, large * 0.68 * e(np.sin(a)), 0.30 + 0.45 * (np.cos(a) > 0.3))
    t = np.linspace(0, 1, 9)
    return cadre, pose(-2.9 + 4.9 * t, 0 * t, 0.25 + 0.95 * np.sin(np.pi * np.clip(t * 1.05, 0, 1)) ** 0.7 + 0.35 * t)


# ---- cols et poignets ----------------------------------------------------------------------------------------
def col(bord, m: Mesures, champ: Champ, haut=3.0, ep=0.24, rabat=0.0, baille=1.3, pointe=0.5, fronce=0.0, ecart=0.55, pas=1.0, clos=False, galbe=0.0, nom="col"):
    """Col monté sur une encolure. `bord` : ses points, du devant gauche au devant droit en passant par la nuque.

    `rabat` : longueur rabattue ; `baille` : ce que les bouts s'écartent du cou ; `fronce` : ruché ; `clos` : une collerette sans
    ouverture, dont le premier et le dernier point du bord sont les mêmes ; `galbe` : ce qu'elle bouffe entre ses deux coutures.
    Renvoie (coque, hauteur de 0 à 1, rang du bord).
    """
    from .patrons import longueur, repartit
    from .vestiaire import rayon_libre
    n = max(int(longueur(bord) / (pas if not fronce else 0.35)), 16)
    large, b = 1.5 / (pas if not fronce else 0.35), repartit(bord, n)
    if clos:                                                    # le tour se lisse en rond : aucune marche à la jonction
        b = gaussian_filter1d(b[:-1], large, axis=0, mode="wrap")
        b = np.concatenate([b, b[:1]])
    else:
        b = gaussian_filter1d(b, large, axis=0, mode="nearest")
    s = np.linspace(0, 1, n + 1)
    dist = np.full(n + 1, 99.0) if clos else np.minimum(s, 1 - s) * longueur(b)
    c0, c1 = m.os("neck_01"), m.os("head")
    ondes = longueur(b) / (2.3 if clos else 1.25)
    pli = np.zeros(n + 1)
    if fronce:
        pli = fronce * np.sin(2 * np.pi * s * (round(ondes) if clos else ondes) + 0.8 * np.sin(2 * np.pi * s if clos else 9 * s))

    def lisse(x):
        if not clos:
            return gaussian_filter1d(x, 1.2, mode="nearest")
        x = gaussian_filter1d(x[:-1], 1.2, mode="wrap")
        return np.append(x, x[0])

    def rang(t, plus=0.0):
        zz = b[:, 2] + haut * t - 0.25 * (t == 0)
        cen = c0 + (c1 - c0) * ((zz - c0[2]) / (c1[2] - c0[2]))[:, None]
        d = (b - cen) * [1, 1, 0]
        rb = np.linalg.norm(d, axis=1)
        d = d / rb[:, None]
        rn = rayon_libre(champ, cen, d, ecart, 18.0)
        rr = lisse(rn + np.maximum(rb - rn, 0) * (1 - t) ** 1.5) + baille * np.exp(-(dist / 3.2) ** 2) * t + (pli * (0.25 + t) if not clos else pli * np.sin(np.pi * t)) + galbe * np.sin(np.pi * t)
        return cen * [1, 1, 0] + zz[:, None] * [0, 0, 1.0] + d * (np.maximum(rr, rn) + plus)[:, None], d

    ts = [0.0, 0.25, 0.5, 0.75, 0.94]
    dehors = [rang(t)[0] for t in ts]
    faite, d = rang(1.0)
    dedans = [rang(t, -ep)[0] for t in ts[::-1]]
    if rabat:
        # Le rabat tombe brin par brin depuis le pli : il descend le long du montant, puis se couche sur l'épaule.
        l = rabat * (1 + pointe * np.exp(-(dist / 3.5) ** 2))
        pas_ = l.max() / 30
        x, t, trace, normales = faite + d * 0.30 + [0, 0, 0.10], 0.45 * d + [0, 0, -0.85], [], []
        for k in range(31):
            trace.append(x)
            v = champ.pente(x)
            e = champ.lit(x)
            sol = np.clip(1.0 - 1.4 * (e - 0.3), 0, 1)[:, None]               # près de l'étoffe, le rabat en prend la pente
            t = unitaire(0.60 * unitaire(t) + 0.40 * (0.04 * d + [0, 0, -1.0]))
            t = t - sol * np.minimum((t * v).sum(1), 0)[:, None] * v
            t = unitaire(gaussian_filter1d(t, 1.2, axis=0, mode="nearest"))
            normales.append(unitaire(d * 0.5 + [0, 0, 0.5] if k == 0 else np.cross(np.gradient(x, axis=0), t) * (1 if (np.cross(np.gradient(x, axis=0), t) * d).sum() > 0 else -1)))
            x = x + t * pas_
            for _ in range(4):
                e = champ.lit(x)
                if not (e < 0.30).any():
                    break
                x = x + np.clip(0.30 - e, 0, 0.4)[:, None] * champ.pente(x)
            x = gaussian_filter1d(x, 0.7, axis=0, mode="nearest")
        trace, normales = np.array(trace), np.array(normales)
        dessous, dessus = [], []
        for q in (0.0, 0.10, 0.28, 0.48, 0.68, 0.86, 1.0):
            f = q * l / pas_
            i = np.minimum(f.astype(int), 29)
            f = (f - i)[:, None]
            j = np.arange(n + 1)
            x = trace[i, j] * (1 - f) + trace[i + 1, j] * f
            dessous.append(x)
            dessus.append(x + ep * unitaire(normales[i, j] * (1 - f) + normales[i + 1, j] * f))
        rangs = dehors[:4] + dessous[1:] + dessus[::-1][:-1] + [faite + d * 0.20 + [0, 0, ep]] + dedans
        haut_ = ts[:4] + [1.0] * (len(rangs) - 4 - len(ts)) + ts[::-1]
        p = np.stack(rangs, 1)
    else:
        p = np.stack(dehors + [faite - d * ep * 0.5 + [0, 0, 0.06]] + dedans, 1)
        haut_ = ts + [1.0] + ts[::-1]
        k = np.arange(p.shape[1])
        for j, v in ((0, 1), (-1, -2)):                         # les deux bouts se ferment
            bouche = 0.5 * (p[j][k] + p[j][k[::-1]]) + 0.35 * ep * unitaire(p[j] - p[v])
            p = np.concatenate([bouche[None], p]) if j == 0 else np.concatenate([p, bouche[None]])
    nu = p.shape[0]
    rg = np.clip(np.arange(nu) - (0 if rabat else 1), 0, n) / n
    return nappe(nom, p), np.tile(haut_, nu), np.repeat(rg, len(haut_))


def manchette(m: Mesures, champ: Champ, cote: str, large=3.6, ep=0.22, au_bout=1.0, leve=0.12, serre=True, n=40, nom="poignet") -> Coque:
    """Poignet rapporté, ou revers de manche. `au_bout` : où il finit, en cm au-delà du poignet ; `leve` : espace sous lui."""
    from scipy.ndimage import maximum_filter1d
    from .vestiaire import rayon_libre
    _, k, w, _ = m.bras(cote)
    axe = unitaire(w - k)
    e1 = unitaire(np.cross(axe, [0, 1.0, 0]))
    e2 = np.cross(axe, e1)
    ph = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.cos(ph)[:, None] * e1 + np.sin(ph)[:, None] * e2
    o = w + axe * au_bout
    ts = np.linspace(0, 1, 5)
    R = np.stack([rayon_libre(champ, o - axe * large * t, d, leve, 13.0) for t in ts])
    R = gaussian_filter1d(maximum_filter1d(R, 5, axis=1, mode="wrap"), 2.2, axis=1, mode="wrap")
    if serre:
        R = np.maximum(R, 0.5 * (R + R.max(0)))
    ray = lambda t: np.stack([np.interp(t, ts, R[:, i]) for i in range(n)])
    rangs = [(0.86, 0.02), (0.985, 0.05), (1.0, 0.55), (0.985, 0.95), (0.9, 1.0), (0.7, 1.0), (0.5, 1.0), (0.3, 1.0), (0.1, 1.0), (0.015, 0.95), (0.0, 0.55), (0.015, 0.1), (0.15, 0.0), (0.45, 0.0)]
    p = np.stack([o - axe * large * t + d * (ray(t) + ep * q)[:, None] for t, q in rangs], 1)
    return nappe(nom, p, ferme_u=True)
