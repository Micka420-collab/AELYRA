"""Ce qui fait un visage : cils, mimiques des poils, rides, taches de rousseur et de l'âge, vaisseaux des joues.

Tout se place d'après les repères du visage, donc suit l'âge, le poids et les origines de chacun sans réglage à la main.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from . import cheveux as poil
from .accessoires import lire
from .corps import NB_CORPS
from .cuisson import Grains, Traits
from .maille import Morceau, _composantes
from .squelette import RANG, unitaire


def _rangs(f) -> np.ndarray:
    """Une bande de quadrilatères, sommets rangés en lignes : (rangs, colonnes), les lignes dans le sens le plus long."""
    f = np.asarray(f)
    vu = np.bincount(f.reshape(-1))
    voisins: dict[int, set] = {}
    bord: dict[tuple, int] = {}
    for q in f:
        for i, j in zip(q.tolist(), np.roll(q, -1).tolist()):
            voisins.setdefault(i, set()).add(j)
            voisins.setdefault(j, set()).add(i)
            k = (min(i, j), max(i, j))
            bord[k] = bord.get(k, 0) + 1
    libre: dict[int, list] = {}
    for (i, j), n in bord.items():
        if n == 1:
            libre.setdefault(i, []).append(j)
            libre.setdefault(j, []).append(i)
    c0 = next(i for i in libre if vu[i] == 1)

    def suit(i):
        r = [c0, i]
        while vu[r[-1]] != 1:
            r.append(next(j for j in libre[r[-1]] if j != r[-2]))
        return r

    ligne = max((suit(i) for i in libre[c0]), key=len)
    g, pris = [ligne], set(ligne)
    while len(pris) < len(voisins):
        ligne = [next(j for j in voisins[i] if j not in pris) for i in g[-1]]
        g.append(ligne)
        pris |= set(ligne)
    return np.array(g)


def cils(e, formes_v) -> Morceau:
    """Cils, plus courts et plus clairs chez les hommes, les enfants et les anciens."""
    co = e.r["corps"]
    enfant, age, homme = e.r["carrure"] == "enfant", co.get("age", .5), co.get("sexe", 0)
    f = 0.72 - 0.24 * homme - 0.14 * enfant - 0.16 * (age > .8)
    case = poil.CILS["clairs" if enfant or age > .7 or homme > .5 else "fournis"]
    a = lire(e.at.mh / "eyelashes/eyelashes02/eyelashes02.mhclo")
    x, poses = a.pose(e.v), {nom: a.pose(w) for nom, w in formes_v.items()}
    il = _composantes(len(x), np.concatenate([a.f[:, [0, 1, 2]], a.f[:, [0, 2, 3]]]))
    M = None
    for i in np.unique(il):
        g = _rangs(a.f[(il[a.f] == i).all(1)])
        cote = np.sign(x[g].mean((0, 1))[0])
        o = e.vis.oeil * [cote, 1, 1] + [0, 1.5, 0]
        if np.linalg.norm(x[g[0]] - o, axis=1).mean() > np.linalg.norm(x[g[-1]] - o, axis=1).mean():
            g = g[::-1]                                         # la paupière d'abord
        if abs(x[g[0, 0], 0]) > abs(x[g[0, -1], 0]):
            g = g[:, ::-1]                                      # du nez vers la tempe
        haut = x[g[-1]][:, 2].mean() > x[g[0]][:, 2].mean()

        def pose(y):
            return y[g[0]][None] + (y[g] - y[g[0]][None]) * f

        p = pose(x)
        nr, nc = g.shape
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[0], axis=0), axis=1))])
        uv = np.empty((nr, nc, 2))
        uv[..., 0] = (case[0 if haut else 1] + 0.01 + 0.98 * s / s[-1]) / 4
        uv[..., 1] = ((1 - poil.V_MECHES) * (1 - np.linspace(0, 1, nr)))[:, None]
        j = np.arange(nr * nc).reshape(nr, nc)
        q = np.stack([j[:-1, :-1], j[1:, :-1], j[1:, 1:], j[:-1, 1:]], -1).reshape(-1, 4)
        os = np.zeros((nr * nc, e.w.shape[1]))
        os[:, RANG["head"]] = 1
        m = Morceau(p.reshape(-1, 3), np.tile([0, -0.9, 0.43], (nr * nc, 1)), uv.reshape(-1, 2), np.zeros((nr * nc, 2)), np.tile([0.0, 0.0, 0.0, 1.0], (nr * nc, 1)), os,
                    np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), {nom: (pose(w) - p).reshape(-1, 3) for nom, w in poses.items()})
        M = m if M is None else M + m
    return M


def mimique(e, x, formes_v, portee=1.4) -> dict:
    """Barbe, moustache et sourcils suivent la peau qui les porte quand le visage bouge."""
    tete = np.flatnonzero(e.w[:NB_CORPS, RANG["head"]] > 0.3)
    d, i = cKDTree(e.vb[tete]).query(x, k=5)
    w = 1 / (d + 0.05) ** 2
    w = w / w.sum(1, keepdims=True) * np.exp(-(np.maximum(d[:, :1] - 0.5, 0) / portee) ** 2)
    r = {}
    for nom, v2 in formes_v.items():
        m = ((v2[:NB_CORPS] - e.vb)[tete][i] * w[..., None]).sum(1)
        m[np.linalg.norm(m, axis=1) < 0.012] = 0
        if np.abs(m).max() > 0.02:
            r[nom] = m
    return r


def _pose_devant(e, p) -> np.ndarray:
    """Des points donnés devant le visage avancent jusqu'à la peau."""
    q = np.array(p, float)
    for _ in range(70):
        d = e.champ_tete.lit(q)
        q[:, 1] += np.clip(np.where(d > 100, 1.0, d) - 0.01, 0, 1.0) * 0.8
    return q


def rides(e, graine) -> tuple:
    """Ce que le vent et les années creusent : front, pattes d'oie, sillons du nez, cernes, entre les sourcils, cou."""
    age, pr = e.r["corps"].get("age", .5), e.r.get("peau", {})
    a = pr.get("rides", float(np.clip((age - 0.46) / 0.42, 0, 1)) + 0.35 * pr.get("hale", 0.15))
    if a < 0.08 or e.r["carrure"] == "enfant":
        return ()
    g, v = np.random.default_rng(graine + 77), e.vis
    o, k = v.oeil, float(np.clip((v.oeil[2] - v.menton[2]) / 11.5, 0.6, 1.15))
    y0 = v.nez[1] - 4.0
    traits = []                                                 # (points, creux, épaisseur)
    for z in np.linspace(3.5, 6.3, 4) + g.normal(0, 0.12, 4):
        m = g.uniform(2.4, 3.9) * k
        x = np.linspace(-m, m * g.uniform(0.8, 1.0), 26) + g.normal(0, 0.3)
        traits.append((np.column_stack([x, np.full(26, y0), o[2] + k * (z + 0.28 * np.cos(x / 1.9) + 0.06 * np.sin(x * 2.3 + g.uniform(0, 6)))]), 0.75, 0.075))
    for c in (1.0, -1.0):
        for th in np.radians([34, 15, -4, -24]) + g.normal(0, 0.07, 4):
            s = np.linspace(0, g.uniform(0.7, 1.5) * k, 9)
            traits.append((np.column_stack([c * (o[0] + 1.95 * k + s * np.cos(th)), np.full(9, y0 + 2), o[2] - 0.05 + s * np.sin(th) - 0.10 * s ** 2]), 0.85, 0.055))
        s = np.linspace(0, 1, 20)
        x0, x1, z0, z1 = 1.55 * k, v.bouche[0] + 0.75 * k, v.nez[2] + 0.55 * k, v.bouche[2] - 0.5 * k
        traits.append((np.column_stack([c * (x0 + (x1 - x0) * s + 0.35 * np.sin(np.pi * s)), np.full(20, y0), z0 + (z1 - z0) * s]), 0.9, 0.10))
        for r in (1.55, 1.95):
            th = np.radians(np.linspace(-150, -42, 16))
            traits.append((np.column_stack([c * (o[0] + 1.5 * k * np.cos(th)), np.full(16, y0), o[2] + 0.35 * k + r * k * np.sin(th) * 0.92]), 0.45, 0.06))
        s = np.linspace(0, 1, 7)
        traits.append((np.column_stack([c * (0.42 + 0.10 * s) * k, np.full(7, y0), o[2] + k * (1.15 + 1.15 * s)]), 0.55, 0.06))
    for z in (-3.4, -5.2):
        x = np.linspace(-4.2, 4.2, 30) * k
        traits.append((np.column_stack([x, np.full(30, y0), v.menton[2] + z * k + 0.055 * x ** 2]), 0.5, 0.08))
    brins = []
    for pts, creux, ep in traits:
        q = _pose_devant(e, pts)
        d = np.diff(q, axis=0)
        n = np.linalg.norm(d, axis=1)
        bon = (n < 0.9) & (n > 1e-3)                            # un trait qui saute le bord du visage s'arrête là
        fondu = np.minimum(1, 1.6 * np.sin(np.pi * (np.arange(len(d)) + 0.5) / len(d)))
        brins.append((q[:-1][bon], (d / np.maximum(n, 1e-6)[:, None])[bon], n[bon] * 1.25, (creux * fondu)[bon], np.full(bon.sum(), ep)))
    P, D, lo, F, E = (np.concatenate(x) for x in zip(*brins))
    r = []
    for s0, s1 in ((0.0, 0.5), (0.5, 0.8), (0.8, 2.0)):         # trois profondeurs suffisent
        m = (F >= s0) & (F < s1)
        if m.any():
            r.append((Traits(P[m], D[m], lo[m], (0, 0, 0), float(E[m].mean()), 1.0), float(F[m].mean() * min(a, 1.25))))
    return tuple(r)


def grains(e, graine) -> tuple:
    """Grains de beauté, taches de rousseur (`rousseur`) et taches de l'âge."""
    g, pr, v, t = np.random.default_rng(graine + 5), e.r.get("peau", {}), e.vb, e.at.t
    clair = e.at.image_peau(pr.get("image", "young_caucasian_male")).mean() > 0.35
    vis, age, w = e.vis, e.r["corps"].get("age", .5), e.w[:NB_CORPS]
    tete = (w[:, RANG["head"]] > 0.6) & (v[:, 1] < vis.centre[1] + 1) & (v[:, 2] < vis.centre[2] + 7)
    bras = w[:, [RANG[f"{k}_{c}"] for k in ("lowerarm", "lowerarm_twist_01", "hand") for c in "lr"]].sum(1) > 0.5
    r = []

    def seme(zone, nombre, r0, r1, teinte, f0, f1, graine_):
        if nombre >= 1 and (zone > 0.35).sum() > 20:
            p, _, _ = poil.racines(v, t, zone.astype(float), int(nombre), graine_, tirages=2)
            p = p[g.random(len(p)) < 0.8]                       # semées au hasard, pas en quinconce
            r.append(Grains(p, r0 * (r1 / r0) ** g.random(len(p)) ** 1.6, teinte, g.uniform(f0, f1, len(p))))

    seme(tete | bras | (w[:, RANG["neck_01"]] > 0.5), g.integers(5, 13), 0.045, 0.11, (.34, .22, .18) if clair else (.35, .33, .33), 0.45, 0.85, graine % 991)
    if pr.get("rousseur"):
        nez = np.exp(-(((np.abs(v[:, 0]) - 2.2) / 3.6) ** 2 + ((v[:, 2] - vis.nez[2] - 1.6) / 2.3) ** 2)) * tete
        seme(nez, 340 * pr["rousseur"], 0.030, 0.10, (.74, .55, .42), 0.25, 0.75, graine % 983)
        seme(tete | bras, 420 * pr["rousseur"], 0.03, 0.085, (.78, .60, .47), 0.15, 0.55, graine % 977)
    if age > 0.7:
        seme(bras, 34 * (age - 0.5), 0.10, 0.28, (.80, .68, .58), 0.25, 0.60, graine % 971)
        seme(tete & (np.abs(v[:, 0]) > 4.0), 22 * (age - 0.5), 0.10, 0.30, (.82, .70, .60), 0.25, 0.55, graine % 967)
    return tuple(r)


def couperose(e, force, graine) -> Traits:
    """Fins vaisseaux sur les joues et le nez de ceux qui vivent dehors, ou qui goûtent leur bière."""
    g, v, vis = np.random.default_rng(graine + 9), e.vb, e.vis
    z = np.exp(-(((np.abs(v[:, 0]) - 3.6) / 1.9) ** 2 + ((v[:, 2] - vis.nez[2] - 0.6) / 1.6) ** 2)) + np.exp(-((v - (vis.nez + [0, 0, 0.8])) ** 2).sum(1) / 2.2)
    p, n, _ = poil.racines(v, e.at.t, z * (v[:, 1] < vis.centre[1] - 3), int(190 * force), graine % 953, tirages=3)
    d = g.normal(size=p.shape)
    d = unitaire(d - (d * n).sum(1, keepdims=True) * n)
    return Traits(p, d, g.uniform(0.15, 0.55, len(p)), (.50, .13, .10), 0.016, 0.34 * min(force, 1.5))


def paupieres(e) -> np.ndarray:
    """Par sommet, où la photo de peau portait du fard ou un trait de crayon à effacer."""
    v, o = e.vb, e.vis.oeil
    nu = e.r["carrure"] == "enfant" or e.r["corps"].get("sexe", 0) > 0.5
    return np.exp(-(((np.abs(v[:, 0]) - o[0]) / 2.1) ** 2 + ((v[:, 2] - o[2] - 0.25) / 1.15) ** 2)) * (v[:, 1] < e.vis.centre[1] - 4) * (0.75 if nu else 0.5)
