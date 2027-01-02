"""Ce qu'on voit d'une bête de loin : les niveaux de détail, sans jamais lui faire perdre un membre.

`personnages.niveaux` garde les coutures des textures et accepte qu'une petite pièce disparaisse. C'est ce qu'il faut de
près, mais deux choses l'arrêtent sur une bête : les sommets où trois morceaux de texture se rejoignent ne bougent jamais,
et une patte fine s'efface dès que l'erreur permise dépasse son épaisseur. Ici, chaque segment garde toujours quelques
faces, et aux niveaux lointains la forme se réduit d'abord sans penser à la texture ; chaque triangle reçoit ensuite les
coordonnées du morceau de texture qu'il recouvre le plus, un seul par triangle, dans le bon sens. Une patte ronde devenue
prisme est enfin regonflée : elle garde son épaisseur à l'écran.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from personnages.assemblage import Assemblage
from personnages.maillage import unitaire
from personnages.niveaux import ERREUR_ABSOLUE, _fonction

SOUDE = 1e-3                                             # centimètres : deux sommets plus proches sont la même place
FACE = 1.5                                               # une normale opposée compte comme trois centimètres : une pelle a deux côtés
PLAT = 0.4                                               # part du volume d'un segment sous laquelle il n'est plus qu'un ruban
MOLLE = 0.15                                             # part de la densité d'un morceau sous laquelle un triangle de texture est trop écrasé


@dataclass(frozen=True)
class Loin:
    triangles: int                                       # budget
    sans: tuple = ()                                     # pièces qu'on ne voit plus, débuts de noms
    coutures: bool = True                                # vrai : les coordonnées de texture restent exactes
    mini: int = 8                                        # faces gardées par segment, même quand il est plus fin que l'erreur permise
    normale: float = 1.2                                 # centimètres d'erreur comptés pour une normale retournée d'un radian


def _aire2(p):
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)


def _sens(q):
    """Deux fois l'aire de triangles plans (…, 3, 2), négative s'ils sont retournés."""
    a, b = q[..., 1, :] - q[..., 0, :], q[..., 2, :] - q[..., 0, :]
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _segments(a: Assemblage) -> list[np.ndarray]:
    """Triangles de chaque morceau d'un seul tenant : une phalange, une balane, la coque."""
    _, k = np.unique(np.column_stack([np.round(a.v / SOUDE).astype(np.int64), a.os[np.arange(len(a.v)), a.w.argmax(1)]]), axis=0, return_inverse=True)
    q = k.ravel()[a.t]
    e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]]])
    n, c = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(q.max() + 1,) * 2), directed=False)
    cle = c[q[:, 0]] + n * a.piece
    ordre = np.argsort(cle, kind="stable")
    return np.split(ordre, np.nonzero(np.diff(cle[ordre]))[0] + 1)


class _Segment:
    """La plus petite chose qui ne doit pas disparaître."""

    def __init__(self, a: Assemblage, triangles, soin: float, r: Loin):
        self.a, self.soin, self.r, self.faits = a, soin, r, {}
        t = a.t[triangles]
        if r.coutures:
            self.qui, inv = np.unique(t, return_inverse=True)
        else:
            u = np.unique(t)
            _, premier, inv = np.unique(np.round(a.v[u] / SOUDE).astype(np.int64), axis=0, return_index=True, return_inverse=True)
            place = np.empty(len(a.v), np.int64)
            place[u] = inv.ravel()
            self.qui, inv = u[premier], place[t]
        q = inv.reshape(-1, 3)
        self.t = q[(q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 2] != q[:, 0])]
        self.source = triangles
        self.centre = a.v[self.qui].mean(0)
        self.plein = self._volume(t)

    def _simplifie(self, erreur, vise):
        """Indices de sommets d'origine. `vise` arrête la réduction à ce nombre de triangles."""
        v, n = np.ascontiguousarray(self.a.v[self.qui], np.float32), np.ascontiguousarray(self.a.n[self.qui], np.float32)
        t = np.ascontiguousarray(self.t.ravel(), np.uint32)
        poids = np.full(3, self.r.normale / max(float(np.ptp(v, axis=0).max()), 1e-6), np.float32)
        dest = np.zeros(len(t), np.uint32)
        k = _fonction()(dest.ctypes.data, t.ctypes.data, len(t), v.ctypes.data, len(v), 12, n.ctypes.data, 12, poids.ctypes.data, 3, None, 3 * vise, erreur, ERREUR_ABSOLUE, None)
        r = self.qui[dest[:k]].reshape(-1, 3)
        return r[_aire2(self.a.v[r]) > 1e-5]

    def _volume(self, t) -> float:
        p = self.a.v[t] - self.centre
        return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum())

    def _tient(self, r) -> bool:
        """Assez de faces, et pas un ruban : vu par la tranche, un ruban n'est plus rien."""
        return len(r) >= min(self.r.mini, len(self.t)) and self._volume(r) >= PLAT * self.plein

    def reduit(self, erreur) -> np.ndarray:
        if erreur not in self.faits:
            r = self._simplifie(erreur * self.soin, 0)
            if not self._tient(r):
                if "mini" not in self.faits:
                    for k in (1, 1.5, 2, 3, 4):
                        self.faits["mini"] = self._simplifie(1e6, min(round(k * self.r.mini), len(self.t)))
                        if self._tient(self.faits["mini"]):
                            break
                r = self.faits["mini"]
            self.faits[erreur] = r
        return self.faits[erreur]


def _morceaux(a: Assemblage, triangles):
    """Morceaux de texture d'un segment : pour chaque triangle, le sien."""
    t = a.t[triangles]
    u, i = np.unique(t, return_inverse=True)
    i = i.reshape(-1, 3)
    e = np.concatenate([i[:, [0, 1]], i[:, [1, 2]]])
    return connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(u),) * 2), directed=False)[1][i[:, 0]]


def _seme(a: Assemblage, t, espace, graine=3):
    """Points semés sur des triangles, sommets et milieux compris : (triangle, barycentriques)."""
    aire = 0.5 * _aire2(a.v[t])
    n = np.clip(np.ceil(aire / espace ** 2).astype(int), 1, 200)
    qui = np.repeat(np.arange(len(t)), n)
    b = np.random.default_rng(graine).dirichlet((1, 1, 1), len(qui))
    fixes = np.concatenate([np.eye(3), np.full((1, 3), 1 / 3)])
    return np.concatenate([qui, np.repeat(np.arange(len(t)), 4)]), np.concatenate([b, np.tile(fixes, (len(t), 1))])


def reporte(a: Assemblage, source, t, gonfle=0.0) -> tuple[Assemblage, dict]:
    """Donne à des triangles `t`, indices de sommets de `a`, les coordonnées de texture de la surface `source` qu'ils remplacent.

    Chaque triangle ne regarde qu'un seul morceau de texture, celui qu'il recouvre le plus, et garde son sens : le relief
    reste éclairé du bon côté. Quand ses coins tombent trop au bord, il prend une petite place au milieu de ce qu'il couvre.
    `gonfle` borne, en centimètres, ce que chaque sommet peut regagner vers le dehors.
    """
    s = a.t[source]
    morceau = _morceaux(a, source)
    pv, pn, pu, pf = a.v[s], a.n[s], a.uv[s], a.uv2[s]
    qui, b = _seme(a, s, 0.6)
    sp, sn, su, sf = ((x[qui] * b[..., None]).sum(1) for x in (pv, pn, pu, pf))
    sn = unitaire(sn)
    fn = np.cross(a.v[t[:, 1]] - a.v[t[:, 0]], a.v[t[:, 2]] - a.v[t[:, 0]])
    aire = np.linalg.norm(fn, axis=1)
    fn = fn / np.maximum(aire, 1e-12)[:, None]
    # ce que chaque triangle recouvre : sept points, la face du même côté
    bary = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4), (2, 2, 0.5), (0.5, 2, 2), (2, 0.5, 2)], float)
    bary /= bary.sum(1, keepdims=True)
    points = np.einsum("kj,njc->nkc", bary, a.v[t])
    arbre = cKDTree(np.hstack([sp, FACE * sn]))
    _, pres = arbre.query(np.concatenate([points, np.broadcast_to(FACE * fn[:, None], points.shape)], 2))
    vote = np.zeros((len(t), morceau.max() + 1))
    np.add.at(vote, (np.repeat(np.arange(len(t)), len(bary)), morceau[qui[pres]].ravel()), np.tile([1.6, 1, 1, 1, 1, 1, 1], len(t)))
    choix = vote.argmax(1)
    # la surface d'origine passe au-dessus des facettes : chaque sommet sort de l'écart moyen de ses triangles
    creux = np.einsum("nkc,nc->nk", sp[pres] - points, fn).mean(1)
    compte = lambda x: np.bincount(t.ravel(), np.repeat(x, 3), len(a.v))
    sort = np.maximum(compte(creux * aire), 0) / np.maximum(compte(aire), 1e-12)
    # un sens et une densité par morceau : une pièce reflétée a ses textures à l'envers, c'est voulu
    au, a3 = np.bincount(morceau, _sens(pu)), np.bincount(morceau, _aire2(pv))
    uv, fin, dessous = np.empty((len(t), 3, 2)), np.empty((len(t), 3, 2)), np.empty((len(t), 3), int)
    for m in np.unique(choix):
        ici = np.nonzero(choix == m)[0]
        g = np.nonzero(morceau[qui] == m)[0]
        _, k = cKDTree(sp[g]).query(a.v[t[ici]].reshape(-1, 3))
        uv[ici], fin[ici], dessous[ici] = su[g[k]].reshape(-1, 3, 2), sf[g[k]].reshape(-1, 3, 2), qui[g[k]].reshape(-1, 3)
    densite = _sens(uv) / np.maximum(_aire2(a.v[t]), 1e-12) / (au / np.maximum(a3, 1e-12))[choix]
    mous = np.nonzero(densite < MOLLE)[0]
    for i in mous:
        # une petite place dans le triangle fin sous son centre : elle ne peut ni déborder du morceau, ni se retourner
        q = qui[next((k for k in pres[i] if morceau[qui[k]] == choix[i]), pres[i][0])]
        e = np.column_stack([pv[q, 1] - pv[q, 0], pv[q, 2] - pv[q, 0]])
        c = np.linalg.lstsq(e, (a.v[t[i]] - a.v[t[i]].mean(0)).T, rcond=None)[0].T
        if _sens(c) * np.linalg.norm(np.cross(*e.T)) < MOLLE * _aire2(a.v[t[i]][None])[0]:
            c = np.array([(-1, -1), (1, 0), (0, 1)]) / 3
        c = np.column_stack([-c.sum(1), c])
        c = 1 / 3 + c * min(0.25, 0.3 / max(float(-c.min()), 1e-9))
        uv[i], fin[i], dessous[i] = c @ pu[q], c @ pf[q], q
    uv = np.clip(uv, 0, 1)
    cle = np.column_stack([t.ravel(), np.round(uv.reshape(-1, 2) * 1e6).astype(np.int64)])
    _, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
    o = t.ravel()[premier]
    p = a.piece[source[0]], a.matiere[source[0]], a.zone[source[0]]
    plein = lambda x: np.full(len(t), x)
    # la couleur vient d'un seul sommet de la face du dessous : juste tant qu'elle est la même sur toute une pièce
    return replace(a, v=a.v[o] + a.n[o] * np.minimum(sort[o], gonfle)[:, None], n=a.n[o], uv=uv.reshape(-1, 2)[premier], os=a.os[o], w=a.w[o], t=inv.reshape(-1, 3), piece=plein(p[0]), matiere=plein(p[1]), zone=plein(p[2]),
                   uv2=fin.reshape(-1, 2)[premier], couleur=a.couleur[s[dessous.ravel()[premier], 0]]), \
        dict(triangles=len(t), ecrases=len(mous), morceaux=int(vote.shape[1]))


def _colle(l: list[Assemblage]) -> Assemblage:
    dec = np.cumsum([0] + [len(x.v) for x in l])
    c = {k: np.concatenate([getattr(x, k) for x in l]) for k in ("v", "n", "uv", "uv2", "couleur", "os", "w", "piece", "matiere", "zone")}
    return replace(l[0], t=np.concatenate([x.t + d for x, d in zip(l, dec)]), **c)


def reduit(a: Assemblage, r: Loin, soin: dict | None = None) -> tuple[Assemblage, float, dict]:
    """Le niveau de détail, l'erreur commune en centimètres, et ce que le report des textures a dû arranger.

    `soin` : début de nom de pièce -> part de l'erreur permise ; ce que l'oeil cherche d'abord s'use moins vite.
    """
    base = a.sans(*r.sans) if r.sans else a
    soigne = lambda nom: next((x for d, x in (soin or {}).items() if nom.startswith(d)), 1.0)
    segments = [_Segment(base, m, soigne(base.noms[base.piece[m[0]]]), r) for m in _segments(base)]
    bas, haut, meilleur = 0.005, 40.0, None
    for _ in range(16):
        e = (bas * haut) ** 0.5
        q = [s.reduit(e) for s in segments]
        if sum(map(len, q)) > r.triangles:
            bas = e
        else:
            haut, meilleur = e, (q, e)
    if meilleur is None:
        raise RuntimeError(f"{r.triangles} triangles ne suffisent pas à {len(segments)} segments")
    q, e = meilleur
    if r.coutures:
        p = np.concatenate([np.full(len(t), s.source[0]) for t, s in zip(q, segments)])
        return base.avec(np.concatenate(q), base.matiere[p], base.piece[p], base.zone[p]), e, dict(triangles=sum(map(len, q)), ecrases=0)
    l, compte = [], dict(triangles=0, ecrases=0)
    for t, s in zip(q, segments):
        x, k = reporte(base, s.source, t, gonfle=e)
        l.append(x)
        for n in compte:
            compte[n] += k[n]
    return _colle(l), e, compte
