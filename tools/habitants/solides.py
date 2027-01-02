# SPDX-License-Identifier: GPL-3.0-or-later
"""De quoi bâtir un objet : planches équarries à la main, pièces tournées, tiges, cordes à trois torons, clous forgés.

Chaque solide garde son dépliage en centimètres dans une zone de la planche de matières, et deux notes par sommet :
`use` (là où les mains et les corps frottent) et `teinte` (chaque planche a la sienne). L'occlusion, les arêtes usées et
la crasse des creux se calculent une fois l'objet assemblé. Repère : centimètres, Z en haut.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .formes import reperes
from .matieres_objets import PLANCHES, plan
from .squelette import unitaire

OU = {n: p for p, (b, c) in PLANCHES.items() for n in (*b, *c)}


@dataclass
class Solide:
    v: np.ndarray                # (n, 3) cm
    t: np.ndarray                # (m, 3)
    uv: np.ndarray               # (n, 2) cm dans la zone
    zone: np.ndarray             # (n,) nom de la zone
    use: np.ndarray              # (n,) 0 à 1
    teinte: np.ndarray           # (n,) 0,5 neutre
    dur: float = 50.0            # au-delà de cet angle, l'arête reste vive

    def pose(self, rot=np.eye(3), t=(0, 0, 0), ech=1.0) -> "Solide":
        R = np.asarray(rot, float)
        f = self.t if np.linalg.det(R) > 0 else self.t[:, ::-1]
        return Solide(self.v * ech @ R.T + np.asarray(t, float), f, self.uv, self.zone, self.use, self.teinte, self.dur)

    def marque(self, f) -> "Solide":
        """`f(v)` ajoute de l'usage là où l'on touche."""
        self.use = np.clip(self.use + f(self.v), 0, 1)
        return self

    def ton(self, k) -> "Solide":
        self.teinte = np.full(len(self.v), k, float)
        return self


def joint(*s: Solide) -> Solide:
    d, t = 0, []
    for q in s:
        t.append(q.t + d)
        d += len(q.v)
    return Solide(np.concatenate([q.v for q in s]), np.concatenate(t), *(np.concatenate([getattr(q, n) for q in s]) for n in ("uv", "zone", "use", "teinte")), min(q.dur for q in s))


def _de(graine):
    return np.random.default_rng(abs(int(graine)) * 2 + (graine < 0))


def _solide(v, t, uv, zone, use=0.0, teinte=.5) -> Solide:
    n = len(v)
    return Solide(np.asarray(v, float), np.asarray(t, int), np.asarray(uv, float), np.full(n, zone, dtype="<U16"), np.broadcast_to(np.asarray(use, float), (n,)).copy(), np.full(n, float(teinte)))


def _haut(zone):
    return plan(OU[zone])[zone].haut


def _replie(b, zone):
    """Une pièce plus large que sa bande s'y mire, au lieu d'en sortir."""
    h = _haut(zone) - .1
    return .05 + np.abs((np.asarray(b, float) + h) % (2 * h) - h)


def _quads(k, ferme=False):
    a, b = (k, np.concatenate([k[1:], k[:1]])) if ferme else (k[:-1], k[1:])
    q = np.stack([a[:, :-1], b[:, :-1], b[:, 1:], a[:, 1:]], -1).reshape(-1, 4)
    return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def grille(p, uv, zone, use=0.0, teinte=.5, retourne=False) -> Solide:
    """Nappe (nu, nv, 3) ; la face regarde vers du × dv."""
    nu, nv = p.shape[:2]
    t = _quads(np.arange(nu * nv).reshape(nu, nv))
    return _solide(p.reshape(-1, 3), t[:, ::-1] if retourne else t, np.asarray(uv, float).reshape(-1, 2), zone, np.broadcast_to(use, (nu, nv)).ravel(), teinte)


def _bosses(g, x, pas, n=1):
    """Bruit lisse à une dimension, entre −1 et 1, le long de `x`."""
    x = np.asarray(x, float)
    k = np.arange(np.floor(x.min() / pas) - 1, np.ceil(x.max() / pas) + 2)
    q = g.uniform(-1, 1, (n, len(k)))
    f = (x - k[0] * pas) / pas
    i = np.clip(f.astype(int), 0, len(k) - 2)
    w = f - i
    w = w * w * (3 - 2 * w)
    r = q[:, i] * (1 - w) + q[:, i + 1] * w
    return r if n > 1 else r[0]


def planche(L, l, e, zone="chene", bout="bout_chene", graine=0, r=.28, pas=2.0, coupe=None, usees=(1, 1, 1, 1), ep=0.0, teinte=None, gauchi=.05, a0=None) -> Solide:
    """Planche équarrie : longue en x, large en y, épaisse en z. Chaque arête a ses éclats ; `usees` arrondit l'une plus que l'autre
    (+y+z, −y+z, −y−z, +y−z). `coupe` (x → y, z) courbe la pièce ; `ep` l'amincit vers ses bouts."""
    g = _de(graine)
    n = max(int(np.ceil(L / pas)), 4)
    x = np.linspace(-L / 2 + r, L / 2 - r, n + 1)
    arcs = np.linspace(0, np.pi / 2, 4)
    x = np.concatenate([-L / 2 + r * (1 - np.sin(arcs[:0:-1])), x, L / 2 - r * (1 - np.sin(arcs[1:]))])
    rentre = np.concatenate([r * (1 - np.cos(arcs[:0:-1])), np.zeros(n + 1), r * (1 - np.cos(arcs[1:]))])
    coins = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]], float)
    rayon = np.array([r * u * (1 + .45 * _bosses(g, x, 5.5) + .55 * np.clip(_bosses(g, x, 2.3) - .45, 0, 1) * 2.2) for u in usees])       # (4, nx)
    rayon = np.clip(rayon, .06, min(l, e) * .48)
    a0 = g.uniform(0, 120) if a0 is None else a0
    dessous = gauchi * _bosses(g, x, 31)
    morceaux, tour = [], []
    for k in range(4):                                          # quatre faces ; chacune va du milieu d'un coin au milieu du suivant
        i, j = k, (k + 1) % 4
        m = max(int(np.ceil((l if k % 2 == 0 else e) / pas)), 2)
        phi0, phi1 = np.pi / 4 + k * np.pi / 2, np.pi / 4 + (k + 1) * np.pi / 2
        mil = np.pi / 2 * (k + 1)
        rangs = []
        for c, angles in ((i, np.linspace(phi0, mil, 4)), (j, np.linspace(mil, phi1, 4))):
            centre = np.stack([coins[c, 0] * (l / 2 - rentre - rayon[c]), coins[c, 1] * (e / 2 - rentre - rayon[c])], -1)
            rangs.append([centre + rayon[c][:, None] * np.array([np.cos(a), np.sin(a)]) for a in angles])
        plat = [rangs[0][-1] + (rangs[1][0] - rangs[0][-1]) * w for w in np.linspace(0, 1, m + 1)[1:-1]]
        q = np.stack(rangs[0] + plat + rangs[1])               # (rangs, nx, 2)
        p = np.concatenate([np.broadcast_to(x[None, :, None], (*q.shape[:2], 1)), q], -1)
        if ep:
            p[..., 1:] *= (1 - ep * (2 * np.abs(p[..., :1]) / L) ** 2)
        p[..., 2] += dessous
        d = np.concatenate([np.zeros((1, len(x))), np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=-1), 0)])
        b = _replie(d + g.uniform(0, max(_haut(zone) - d.max(), .1)) if d.max() < _haut(zone) else d, zone)
        u = np.zeros(len(q))
        u[:3] = u[-3:] = .30
        if coupe is not None:
            p = coupe(p)
        morceaux.append(grille(p, np.stack([np.broadcast_to(x + a0 + 37 * k, b.shape), b], -1), zone, u[:, None]))
        tour.append(p[:-1])
    tour = np.concatenate(tour)
    h = _haut(bout) / 2
    ech = min(1.0, (2 * h - .3) / max(l, e))
    i = np.arange(len(tour))
    m, j = len(i), np.roll(i, -1)
    t = np.concatenate([np.column_stack([i, j, m + j]), np.column_stack([i, m + j, m + i]), np.column_stack([m + i, m + j, np.full(m, 2 * m)])])
    for s, k in ((-1, 0), (1, -1)):                             # bois de bout
        q, c = tour[:, k], tour[:, k].mean(0)
        v = np.concatenate([q, (q + c) / 2, c[None]])
        uv = (v[:, 1:] - c[1:]) * ech * [s, -1] + h
        morceaux.append(_solide(v, t if s > 0 else t[:, ::-1], np.clip(uv, .05, 2 * h - .05), bout))
    o = joint(*morceaux)
    return o.ton(g.uniform(.34, .66) if teinte is None else teinte)


def tourne(profil, seg, zone, mode="tour", graine=0, ovale=.006, houle=.012, b0=.1, tours=1, a0=None, use=0.0, teinte=.5, phase=0.0) -> Solide:
    """Pièce tournée : profil (rayon, hauteur), la face à gauche du sens de marche. Jamais tout à fait ronde.
    `mode` : "tour" enroule la bande ; "dessus" projette le fil du bois ; "carre" pose un carré centré."""
    g = _de(graine)
    q = np.asarray(profil, float)
    a = np.linspace(0, 2 * np.pi, seg + 1) + phase
    f1, f2 = g.uniform(0, 6, 2)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    def_ = 1 + ovale * np.cos(2 * a[:, None] + f1) + houle * (.4 * np.cos(3 * a[:, None] + f2 + .4 * s[None]) + .25 * np.cos(5 * a[:, None] + 2 * f2 - .7 * s[None])) / max(q[:, 0].max(), .1) ** .5
    r = q[None, :, 0] * def_
    p = np.stack([r * np.cos(a)[:, None], r * np.sin(a)[:, None], np.broadcast_to(q[None, :, 1], r.shape)], -1)
    if mode == "tour":
        R = plan(OU[zone])[zone].long / (2 * np.pi * tours) if tours != 1 else max(np.percentile(q[:, 0], 70), .2)
        u = a[:, None] * R + (g.uniform(0, 90) if a0 is None else a0)
        uv = np.stack([np.broadcast_to(u, r.shape), np.broadcast_to(_replie(s + b0, zone)[None], r.shape)], -1)
    elif mode == "dessus":
        uv = np.stack([p[..., 0] + (g.uniform(0, 90) if a0 is None else a0), _replie(p[..., 1] + _haut(zone) / 2 + .55 * (p[..., 2] - q[:, 1].min()), zone)], -1)
    else:
        uv = np.clip(p[..., :2] * ((_haut(zone) / 2 - .1) / max(q[:, 0].max(), 1e-6)) + _haut(zone) / 2, .05, _haut(zone) - .05)
    return grille(p, uv, zone, use, teinte)


def tige(c, rayon, seg=12, zone="frene", plat=1.0, haut=(0, 0, 1), bouts=True, a0=None, b0=None, graine=0, use=0.0, teinte=.5, profil=None) -> Solide:
    """Tige le long d'une courbe ; `plat` aplatit la section selon la normale ; `profil(psi, s)` la creuse."""
    g = _de(graine)
    c = np.asarray(c, float)
    r = np.broadcast_to(np.asarray(rayon, float), (len(c),)).copy()
    t, n, b = reperes(c, haut)
    k = 0
    if bouts:
        w = np.array([0.02, .55, .85, .97])
        av = (1 - np.sqrt(1 - w ** 2)) - 1
        c = np.concatenate([c[:1] + t[:1] * (r[0] * (av + 0) * .55 + 0)[:, None], c, c[-1:] - t[-1:] * (r[-1] * av[::-1] * .55)[:, None]])
        r = np.concatenate([r[0] * w, r, r[-1] * w[::-1]])
        n, b = (np.concatenate([np.repeat(q[:1], 4, 0), q, np.repeat(q[-1:], 4, 0)]) for q in (n, b))
        k = 4
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    psi = np.linspace(0, 2 * np.pi, seg + 1)
    m = np.broadcast_to(1.0 if profil is None else profil(psi[:, None], s[None, :]), (seg + 1, len(c)))
    p = c[None] + (r * m)[..., None] * (np.cos(psi)[:, None, None] * n * plat + np.sin(psi)[:, None, None] * b)
    R = float(np.median(r[k:len(r) - k] if k else r)) * (1 + plat) / 2
    large = 2 * np.pi * R
    h = _haut(zone)
    b0 = g.uniform(0, max(h - large, .01)) if b0 is None else b0
    uv = np.stack([np.broadcast_to(s[None] + (g.uniform(0, 90) if a0 is None else a0), m.shape), np.broadcast_to(_replie(b0 + psi * R, zone)[:, None], m.shape)], -1)
    u = np.broadcast_to(np.concatenate([np.full(k, np.ravel(use)[0]), np.broadcast_to(use, (len(c) - 2 * k,)), np.full(k, np.ravel(use)[-1])]) if k else use, (len(c),))
    return grille(p, uv, zone, np.broadcast_to(u[None], m.shape), teinte)


def corde(c, rayon=.8, pas=None, zone="chanvre", seg=7, finesse=10, graine=0, ferme=False, use=0.0, teinte=.5) -> Solide:
    """Trois torons qui tournent l'un autour de l'autre, pour de vrai."""
    g = _de(graine)
    c = np.asarray(c, float)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    pas = pas or 6.2 * rayon
    tours = max(1, round(L[-1] / pas)) if ferme else L[-1] / pas
    n = max(int(tours * finesse), 6)
    s = np.linspace(0, L[-1], n + 1)
    q = np.column_stack([np.interp(s, L, c[:, k]) for k in range(3)])
    if ferme:
        t, a, b = reperes(q[:-1], ferme=True)
        t, a, b = (np.concatenate([w, w[:1]]) for w in (t, a, b))
    else:
        t, a, b = reperes(q)
    o = []
    for k in range(3):
        w = 2 * np.pi * (tours * s / L[-1] + k / 3)
        axe = q + rayon * .515 * (np.cos(w)[:, None] * a + np.sin(w)[:, None] * b)
        r = rayon * .535 * (1 + .05 * _bosses(g, s, 2.5))
        o.append(tige(axe, r, seg, zone, bouts=not ferme, graine=graine + k, use=use, teinte=teinte + g.uniform(-.05, .05)))
    return joint(*o)


def clou(p, n, r=.55, h=.22, graine=0, zone="fer") -> Solide:
    """Tête de clou forgée : quatre ou cinq facettes, jamais centrées, un peu enfoncée d'un côté."""
    g = _de(graine)
    n = unitaire(np.asarray(n, float))
    u = unitaire(np.cross(n, [0, 0, 1.0] if abs(n[2]) < .9 else [1.0, 0, 0]))
    w = np.cross(n, u)
    m = 8
    a = np.arange(m) * 2 * np.pi / m + g.uniform(0, 1)
    R = r * g.uniform(.86, 1.10, m)
    c = g.normal(size=2) * r * .14
    x = np.concatenate([np.column_stack([R * np.cos(a), R * np.sin(a), np.full(m, -.10)]), np.column_stack([R * .96 * np.cos(a), R * .96 * np.sin(a), np.full(m, h * .35)]),
                        np.column_stack([c[0] + R * .45 * np.cos(a), c[1] + R * .45 * np.sin(a), h * g.uniform(.82, 1.0, m)]), [[*c, h]]])
    x[:, 2] += x[:, 0] * g.normal() * .10
    i, j = np.arange(m), (np.arange(m) + 1) % m
    t = np.concatenate([np.concatenate([np.column_stack([k * m + i, k * m + j, k * m + m + j]), np.column_stack([k * m + i, k * m + m + j, k * m + m + i])]) for k in (0, 1)] + [np.column_stack([2 * m + i, 2 * m + j, np.full(m, 3 * m)])])
    o = _solide(x @ np.stack([u, w, n]) + np.asarray(p, float), t, x[:, :2] + [g.uniform(1, 100), g.uniform(1, _haut(zone) - 1)], zone, .25, g.uniform(.35, .6))
    o.dur = 24.0
    return o


def disque(r, z, zone, seg=48, bord=.10, ech=1.0, graine=0, teinte=.5) -> Solide:
    """Un liquide au repos : plat, et qui remonte un peu contre la paroi."""
    g = _de(graine)
    q = np.array([1e-3, .25, .5, .72, .88, .95, .985, 1.0]) * r
    h = z + bord * np.array([0, 0, 0, 0, .02, .18, .5, 1.0])
    a = np.linspace(0, 2 * np.pi, seg + 1)
    p = np.stack([q[None] * np.cos(a)[:, None], q[None] * np.sin(a)[:, None], np.broadcast_to(h, (seg + 1, len(q)))], -1)
    R, k = g.uniform(0, 6), _haut(zone)
    rot = np.array([[np.cos(R), -np.sin(R)], [np.sin(R), np.cos(R)]])
    uv = np.clip((p[..., :2] @ rot) * ((k / 2 - .1) / r) * ech + k / 2, .05, k - .05)
    return grille(p, uv, zone, 0, teinte, retourne=True)


# ---- finitions ------------------------------------------------------------------------------------------------------
def normales(v, t, angle=50.0):
    """Normales lissées, sommets dédoublés aux arêtes vives. Rend (indices des sommets d'origine, normales, triangles)."""
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    aire = np.linalg.norm(fn, axis=1)
    fu = fn / np.maximum(aire, 1e-12)[:, None]
    _, pos = np.unique(np.round(v, 4), axis=0, return_inverse=True)
    pos = pos.ravel()
    coin = t.ravel()
    face = np.repeat(np.arange(len(t)), 3)
    ordre = np.argsort(pos[coin], kind="stable")
    cp = pos[coin][ordre]
    deb = np.searchsorted(cp, np.arange(pos.max() + 2))
    c = np.cos(np.radians(angle))
    N = np.zeros((len(coin), 3))
    for p in range(pos.max() + 1):
        ici = ordre[deb[p]:deb[p + 1]]
        f = face[ici]
        proche = (fu[f] @ fu[f].T) > c
        N[ici] = proche @ fn[f]
    N = unitaire(N)
    cle = np.column_stack([coin, np.round(N * 40).astype(int)])
    _, garde, nv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    return coin[garde], N[garde], nv.ravel().reshape(-1, 3)


def creux(v, n, t, rayons=48, portee=30.0, sol=None, graine=0):
    """Part du ciel vue de chaque sommet (0 à 1), jusqu'à `portee` centimètres. `sol` : hauteur du sol qui bouche le dessous."""
    import bpy  # noqa: F401  (mathutils n'existe qu'après)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    a = BVHTree.FromPolygons([tuple(p) for p in v], [tuple(int(i) for i in f) for f in t])
    k = np.arange(rayons) + .5
    z = np.sqrt(1 - k / rayons)
    w = np.pi * (1 + 5 ** .5) * k
    d = np.column_stack([np.sqrt(1 - z * z) * np.cos(w), np.sqrt(1 - z * z) * np.sin(w), z])
    _, rep, inv = np.unique(np.round(np.column_stack([v, n * .5]), 2), axis=0, return_index=True, return_inverse=True)
    o = np.empty(len(rep))
    for i, j in enumerate(rep):
        nn = n[j]
        u = unitaire(np.cross(nn, [0, 0, 1.0] if abs(nn[2]) < .9 else [1.0, 0, 0]))
        D = d @ np.stack([u, np.cross(nn, u), nn])
        p = Vector(v[j] + nn * .03)
        libre = 0.0
        for q in D:
            h = a.ray_cast(p, Vector(q), portee)[3]
            if sol is not None and q[2] < -1e-3:
                g = (sol - v[j][2]) / q[2]
                h = g if h is None or g < h else h
            libre += 1.0 if h is None or h > portee else (max(h, 0.0) / portee) ** .8
        o[i] = libre / rayons
    return o[inv.ravel()]


def saillie(v, n, t):
    """Arêtes vives (positif) et creux (négatif), par sommet, lissé d'un anneau."""
    _, pos = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    pos = pos.ravel()
    m = pos.max() + 1
    N, V, c = np.zeros((m, 3)), np.zeros((m, 3)), np.bincount(pos, minlength=m)
    np.add.at(N, pos, n)
    np.add.at(V, pos, v)
    N, V = unitaire(N), V / c[:, None]
    e = np.unique(np.sort(np.concatenate([pos[t[:, [0, 1]]], pos[t[:, [1, 2]]], pos[t[:, [2, 0]]]]), 1), axis=0)
    e = e[e[:, 0] != e[:, 1]]
    d = V[e[:, 1]] - V[e[:, 0]]
    L = np.linalg.norm(d, axis=1)
    k = ((N[e[:, 1]] - N[e[:, 0]]) * d).sum(1) / np.maximum(L, .05) ** 2
    s, w = np.zeros(m), np.zeros(m) + 1e-9
    for i in (0, 1):
        np.add.at(s, e[:, i], k)
        np.add.at(w, e[:, i], 1)
    s /= w
    b = s.copy()
    for i, j in ((0, 1), (1, 0)):
        np.add.at(b, e[:, i], .5 * s[e[:, j]])
    return (b / (1 + .5 * w))[pos]


@dataclass
class Objet:
    """Un objet fini, prêt pour le moteur : un morceau par planche de matières."""
    nom: str
    morceaux: dict               # planche → dict(v, n, uv, c, t)
    prises: dict                 # nom → (position, rotation)
    boites: list                 # collisions : (centre, demi-tailles)

    @property
    def triangles(self):
        return sum(len(m["t"]) for m in self.morceaux.values())


def finit(nom, s: Solide, sol=None, rayons=48, portee=None, prises=None, boites=(), crasse=1.0, usure=1.0, graine=0) -> Objet:
    """Normales, occlusion, usure des arêtes, crasse des creux, et coordonnées dans la planche."""
    g = _de(graine)
    taille = float(np.ptp(s.v, axis=0).max())
    qui, n, t = normales(s.v, s.t, s.dur)
    v = s.v[qui]
    o = creux(v, n, t, rayons, portee or np.clip(taille * .35, 2.0, 30.0), sol)
    k = saillie(v, n, t)
    bruit = .5 + .5 * np.sin(v @ g.normal(size=3) * .9 + 1.3 * np.sin(v @ g.normal(size=3) * 1.7 + g.uniform(0, 6)))
    vif = np.clip((k - .35) / 2.2, 0, 1) * (.45 + .55 * bruit)
    G = np.clip(s.use[qui] + .75 * vif, 0, 1) * usure
    B = np.clip((.80 - o) * 1.25, 0, 1) * (.55 + .45 * bruit) * (1 - .7 * np.clip(s.use[qui], 0, 1)) + .35 * np.clip(-k / 1.8, 0, 1)
    c = np.column_stack([np.clip(.12 + .88 * o, 0, 1), G, np.clip(B, 0, 1) * crasse, s.teinte[qui]])
    zone, uv = s.zone[qui], np.empty((len(v), 2))
    for z in np.unique(zone):
        i = zone == z
        uv[i] = plan(OU[z])[z].uv(s.uv[qui][i, 0], s.uv[qui][i, 1])
    morceaux, pl = {}, np.array([OU[z] for z in zone])
    for p in sorted(set(pl)):
        f = t[pl[t[:, 0]] == p]
        garde, inv = np.unique(f, return_inverse=True)
        morceaux[p] = dict(v=v[garde], n=n[garde], uv=uv[garde], c=c[garde], t=inv.reshape(-1, 3))
    return Objet(nom, morceaux, prises or {}, list(boites))
