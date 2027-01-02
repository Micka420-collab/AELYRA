"""Garnitures : ce qu'on coud, lace ou boutonne sur un vêtement une fois qu'il est tombé.

Une `Assise` répond à la question « où se trouve maintenant ce point du patron ? ». Tout ce qu'on y pose garde
son ancre, un triangle de l'étoffe et ses barycentriques : la garniture suit donc le pli, le poids des os et
l'usure de ce qui la porte, même si l'étoffe est encore serrée par une ceinture après coup.
Les dessins viennent de la planche commune (`mercerie`).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import cKDTree

from . import mercerie
from .champ import normales
from .maille import Couche, Morceau, proche
from .patrons import longueur
from .squelette import unitaire

PLAN = mercerie.plan()
NEUTRE = (1.0, 1.0, 1.0)


def suit(l, pas: float, angle=14.0) -> np.ndarray:
    """Points le long d'une ligne brisée : tous les `pas` cm, plus serrés dans les courbes."""
    l = np.asarray(l, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
    fin = np.linspace(0, s[-1], max(int(s[-1] / 0.1), 2) + 1)
    q = np.column_stack([np.interp(fin, s, l[:, k]) for k in range(l.shape[1])])
    d = np.diff(q, axis=0)
    a = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    cout = np.concatenate([[0], np.cumsum(np.maximum(np.diff(fin) / pas, np.abs(np.gradient(a)) / np.radians(angle)))])
    n = max(int(np.ceil(cout[-1])), 1)
    t = np.interp(np.linspace(0, cout[-1], n + 1), cout, fin)
    return np.column_stack([np.interp(t, s, l[:, k]) for k in range(l.shape[1])])


def decale(l, d: float) -> np.ndarray:
    """La même ligne, `d` cm sur sa gauche."""
    l = np.asarray(l, float)
    t = unitaire(np.gradient(l, axis=0))
    return l + d * np.column_stack([-t[:, 1], t[:, 0]])


class Assise:
    """Une étoffe posée, interrogée en centimètres de patron. Pour une coque, les centimètres partent du coin de chaque pièce."""

    def __init__(self, c: Couche, rang: int, ouvrage=None):
        self.c, self.rang, self.o = c, rang, ouvrage
        self.noms = {p.nom: i for i, p in enumerate(ouvrage.pieces)} if ouvrage is not None else {}
        a, b, d = (c.p[c.t[:, k]] for k in range(3))
        m = np.stack([b - a, d - a], -1)
        det = m[:, 0, 0] * m[:, 1, 1] - m[:, 0, 1] * m[:, 1, 0]
        det = np.where(np.abs(det) < 1e-9, 1e-9, det)
        self.inv = np.stack([np.stack([m[:, 1, 1], -m[:, 0, 1]], -1), np.stack([-m[:, 1, 0], m[:, 0, 0]], -1)], 1) / det[:, None, None]
        self.a = a
        il = c.ilot[c.t[:, 0]]
        cen = c.p[c.t].mean(1)
        self.arbres = {int(i): (cKDTree(cen[il == i]), np.flatnonzero(il == i)) for i in np.unique(il)}
        self.sens = {i: 1.0 if det[k].sum() > 0 else -1.0 for i, (_, k) in self.arbres.items()}         # une coque retournée se lit à l'envers
        self.coin = {i: (c.p[c.ilot == i].min(0) if ouvrage is None else np.zeros(2)) for i in self.arbres}
        self.taille = {i: np.ptp(c.p[c.ilot == i], axis=0) for i in self.arbres}

    @property
    def x(self):
        return self.c.x

    def ilot(self, piece) -> int:
        return self.noms[piece] if isinstance(piece, str) else int(piece)

    def ancre(self, piece, uv, voisins=10):
        """(sommets soudés, barycentriques, triangles) du patron sous chaque point."""
        i = self.ilot(piece)
        arbre, idx = self.arbres[i]
        uv = np.atleast_2d(np.asarray(uv, float)) + self.coin[i]
        k = min(voisins, len(idx))
        t, b = self._dans(idx[arbre.query(uv, k=k)[1].reshape(len(uv), k)], uv)
        perdu = np.flatnonzero(b.min(1) < -0.02)
        if len(perdu) and k < len(idx):                         # un long triangle a son centre loin : on cherche plus large
            k = min(12 * voisins, len(idx))
            t2, b2 = self._dans(idx[arbre.query(uv[perdu], k=k)[1].reshape(len(perdu), k)], uv[perdu])
            mieux = b2.min(1) > b[perdu].min(1)
            t[perdu[mieux]], b[perdu[mieux]] = t2[mieux], b2[mieux]
        # au-delà du bord on prolonge un peu le triangle ; très au-delà, on reste sur son bord (sinon la somme s'annule et le point s'envole)
        loin = (b.min(1) < -1.5) | (b.max(1) > 2.5)
        b[loin] = np.clip(b[loin], 0, 1)
        return self.c.soude[self.c.t[t]], b / b.sum(1, keepdims=True), t

    def _dans(self, t, uv):
        """Parmi les triangles proposés, celui qui contient le mieux chaque point : (triangles, barycentriques)."""
        l = np.einsum("nkij,nkj->nki", self.inv[t], uv[:, None] - self.a[t])
        b = np.concatenate([1 - l.sum(-1, keepdims=True), l], -1)
        j = np.argmax(b.min(-1) - 1e-6 * np.arange(t.shape[1]), 1)
        r = np.arange(len(uv))
        return t[r, j], b[r, j]

    def repere(self, piece, uv, doux=1):
        """Position, normale, direction de u et de v (unitaires) ; `doux` : triangles moyennés."""
        uv = np.atleast_2d(np.asarray(uv, float))
        s, b, t = self.ancre(piece, uv)
        x = self.c.x
        p = (x[s] * b[..., None]).sum(1)
        if doux > 1:
            arbre, idx = self.arbres[self.ilot(piece)]
            t = idx[arbre.query(uv + self.coin[self.ilot(piece)], k=min(doux, len(idx)))[1].reshape(len(uv), -1)]
        else:
            t = t[:, None]
        f = x[self.c.soude[self.c.t[t]]]                        # (n, k, 3, 3)
        e = np.stack([f[:, :, 1] - f[:, :, 0], f[:, :, 2] - f[:, :, 0]], -1)
        j = np.einsum("nkij,nkjl->nkil", e, self.inv[t]).mean(1)
        n = unitaire(np.cross(j[..., 0], j[..., 1])) * self.sens[self.ilot(piece)]
        u = unitaire(j[..., 0] - (j[..., 0] * n).sum(1, keepdims=True) * n)
        return p, n, u, np.cross(n, u)

    def poids(self, s, b) -> np.ndarray:
        return (self.c.os[s] * b[..., None]).sum(1)

    # ---- lignes du patron --------------------------------------------------------------------------
    def cote(self, piece: str, nom: str, dedans=0.0, bouts=0.0) -> np.ndarray:
        """Un côté du patron, ramené de `dedans` cm vers l'intérieur et raccourci de `bouts` cm à chaque bout."""
        p = self.o.par_nom[piece]
        l = np.asarray(p.cote(nom), float)
        q = np.concatenate([np.asarray(x, float)[:-1] for _, x in p.cotes])
        aire = (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()
        l = decale(suit(l, 0.8), dedans * np.sign(aire))
        if bouts:
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
            if s[-1] <= 2 * bouts:
                return l[:0]
            t = np.linspace(bouts, s[-1] - bouts, max(int(s[-1] / 0.8), 2))
            l = np.column_stack([np.interp(t, s, l[:, k]) for k in range(2)])
        return l


@dataclass
class Brin:
    """Un morceau de garniture, encore attaché à ses ancres."""
    rang: int                     # couche qui le porte
    s: np.ndarray                 # (n, 3) sommets soudés
    b: np.ndarray                 # (n, 3) barycentriques
    d: np.ndarray                 # (n, 3) écart à l'ancre, en cm
    n: np.ndarray                 # (n, 3) normale
    uv: np.ndarray                # (n, 2) dans la planche
    t: np.ndarray                 # (m, 3)
    teinte: tuple
    gros: bool                    # encore visible au deuxième niveau de détail
    bloc: np.ndarray              # (n,) ce qui se soulève d'une pièce : un bouton ne se plie pas
    w: np.ndarray | None = None   # poids imposés, sinon ceux de l'étoffe
    libre: bool = False           # posé dans l'espace et non sur une étoffe : `d` est alors sa place (une boucle d'oreille)


@dataclass
class Point:
    """Un endroit de la tenue, ou de la tête, où accrocher un objet rigide ; ses axes : côté, dehors, haut."""
    rang: int
    p: np.ndarray                 # (3,)
    R: np.ndarray                 # (3, 3) en colonnes
    w: np.ndarray                 # (os,) poids
    s: np.ndarray | None = None   # triangle qui le porte ; rien pour la tête


@dataclass
class Mercier:
    """Coud les garnitures et les rend en un seul maillage."""
    graine: int = 0
    brins: list[Brin] = field(default_factory=list)

    def __post_init__(self):
        self.g = np.random.default_rng(self.graine + 77)

    # ---- ce qui se colle à l'étoffe --------------------------------------------------------------------
    def _plaque(self, a: Assise, piece, uv, tex, t, teinte, h, gros, doux=1):
        s, b, _ = a.ancre(piece, uv)
        _, n, _, _ = a.repere(piece, uv, doux)
        if a.sens[a.ilot(piece)] < 0:
            t = t[:, ::-1]
        self.brins.append(Brin(a.rang, s, b, n * np.broadcast_to(h, (len(uv),))[:, None], n, tex, t, teinte, gros, np.arange(len(uv))))

    def bande(self, a: Assise, piece, ligne, nom, teinte=NEUTRE, large=None, h=0.03, pas=1.5, gros=False, echelle=1.0, phase=None, retourne=False):
        """Un point, un galon ou un ruban le long d'une ligne. Le haut du dessin est à gauche du sens de marche."""
        if len(ligne) < 2 or longueur(np.asarray(ligne)) < 0.6:
            return
        l = suit(ligne, pas)
        large = mercerie.HAUTEURS[nom] if large is None else large
        rangs = np.array([-0.5, 0.5]) if large < 1.3 else np.linspace(-0.5, 0.5, 3)
        g = decale(l, 1.0) - l
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]) if phase is None else phase(l)
        k, m = len(l), len(rangs)
        uv = (l[:, None] + g[:, None] * (large * rangs)[None, :, None]).reshape(-1, 2)
        y = 0.5 - rangs if not retourne else 0.5 + rangs
        tex = PLAN[nom].uv(np.repeat(s / (mercerie.LONG * echelle), m), np.tile(0.02 + 0.96 * y, k))
        i = np.arange(k * m).reshape(k, m)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        self._plaque(a, piece, uv, tex, np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), teinte, h, gros)

    def case(self, a: Assise, piece, centre, nom, teinte=NEUTRE, angle=0.0, taille=1.0, h=0.035, gros=False, maille=1.3):
        """Un dessin isolé posé à plat : œillet, boutonnière, reprise, gouttes de cire."""
        l, t = (taille * x for x in mercerie.CASES[nom])
        nu, nv = max(int(np.ceil(l / maille)), 1) + 1, max(int(np.ceil(t / maille)), 1) + 1
        u, v = (x.ravel() for x in np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij"))
        w = np.radians(angle)
        q = np.column_stack([(u - 0.5) * l, (v - 0.5) * t]) @ np.array([[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]])
        i = np.arange(nu * nv).reshape(nu, nv)
        f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        self._plaque(a, piece, q + centre, PLAN[nom].uv(u, 1 - v), np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]), teinte, h, gros, doux=3)

    def frange(self, a: Assise, piece, ligne, nom="frange", teinte=NEUTRE, long_=None, champ=None, pas=1.5, gros=True, tombe=1.6):
        """Des brins qui pendent d'un bord. `ligne` suit le bord, l'étoffe à sa gauche ; chaque brin suit d'abord l'étoffe, puis le poids."""
        if len(ligne) < 2:
            return
        l = suit(ligne, pas)
        L = long_ or mercerie.HAUTEURS[nom]
        p, n, u, v = a.repere(piece, l, 4)
        s, b, _ = a.ancre(piece, l)
        d2 = l - decale(l, 1.0)                                 # vers l'extérieur, dans le patron
        sg = a.sens[a.ilot(piece)]
        dehors = unitaire(d2[:, :1] * u + d2[:, 1:] * v * sg)
        k, m = len(l), 4 if L > 3 else 2
        t = np.linspace(0, 1, m)
        D, q = np.zeros((k, m, 3)), np.zeros((k, 3))
        for j in range(1, m):
            r = np.clip(t[j] * tombe, 0, 1)
            q = q + unitaire((1 - r) * dehors + r * np.array([0, 0, -1.0])) * L * (t[j] - t[j - 1])
            if champ is not None:
                for _ in range(8):
                    e = champ.lit(p + q)
                    loin = e < 0.35
                    if not loin.any():
                        break
                    q = q + ((0.35 - e) * loin)[:, None] * champ.pente(p + q)
            D[:, j] = q
        D += 0.05 * n[:, None]
        ab = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
        tex = PLAN[nom].uv(np.repeat(ab / mercerie.LONG, m), np.tile(0.01 + 0.98 * t, k))
        i = np.arange(k * m).reshape(k, m)
        f = np.stack([i[:-1, 1:], i[1:, 1:], i[1:, :-1], i[:-1, :-1]], -1).reshape(-1, 4)
        if sg < 0:
            f = f[:, ::-1]
        N = np.repeat(n, m, 0)
        self.brins.append(Brin(a.rang, np.repeat(s, m, 0), np.repeat(b, m, 0), D.reshape(-1, 3), N, tex, np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]), teinte, gros, np.repeat(np.arange(k), m)))

    # ---- ce qui a du volume ------------------------------------------------------------------------------
    def solide(self, a: Assise, piece, uv, x, n, tex, t, teinte=NEUTRE, gros=True, doux=10, w=None):
        """Un petit objet rigide dans le repère (u, v, dehors) d'un point de l'étoffe."""
        p, nn, u, v = a.repere(piece, uv, doux)
        s, b, _ = a.ancre(piece, uv)
        R = np.column_stack([u[0], v[0], nn[0]])
        k = len(x)
        W = None if w is None else np.repeat(np.atleast_2d(w), k, 0)
        self.brins.append(Brin(a.rang, np.repeat(s, k, 0), np.repeat(b, k, 0), x @ R.T, unitaire(n @ R.T), tex, t, teinte, gros, np.zeros(k, int), W))

    def bouton(self, a: Assise, piece, uv, nom="bouton_os", r=0.75, h=0.10, teinte=NEUTRE, seg=14):
        """Un bouton bombé, cousu un peu de travers comme à la main."""
        profil = np.array([(0.0, .30), (.45, .285), (.80, .235), (.97, .13), (.90, .0)]) * [r, r]
        an = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        x, n, q = [np.array([[0, 0, profil[0, 1] + h]])], [np.array([[0, 0, 1.0]])], [np.zeros((1, 2))]
        pente = np.radians([0, 12, 38, 75, 115])
        for (rr, z), w in zip(profil[1:], pente[1:]):
            c = np.column_stack([np.cos(an), np.sin(an)])
            x.append(np.column_stack([c * rr, np.full(seg, z + h)])); n.append(np.column_stack([c * np.sin(w), np.full(seg, np.cos(w))]))
            q.append(c * min(rr / r, 1) * (1.0 if z > 0 else 1.06))
        x, n, q = np.concatenate(x), np.concatenate(n), np.concatenate(q)
        t = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
        for k in range(len(profil) - 2):
            o = 1 + k * seg
            for i in range(seg):
                j = (i + 1) % seg
                t += [(o + i, o + seg + i, o + seg + j), (o + i, o + seg + j, o + j)]
        w, pen = self.g.uniform(0, 6.3), self.g.normal(0, 0.10, 2)
        R = np.array([[np.cos(w), -np.sin(w), 0], [np.sin(w), np.cos(w), 0], [0, 0, 1.0]])
        P = np.array([[1, 0, pen[0]], [0, 1, pen[1]], [-pen[0], -pen[1], 1.0]])
        M = P @ R
        self.solide(a, piece, uv, x @ M.T, n @ M.T, PLAN[nom].uv(0.5 + 0.44 * q[:, 0], 0.5 - 0.44 * q[:, 1]), np.array(t), teinte)

    def anneau(self, a: Assise, piece, uv, R=2.0, r=0.28, matiere="os", h=0.25, aplat=1.0, seg=22, tour=7, coupe=0.0, angle=0.0, doux=14):
        """Anneau posé à plat ; `coupe` : ouverture, en radians (fibule)."""
        w = np.linspace(coupe / 2, 2 * np.pi - coupe / 2, seg + 1) + np.radians(angle)
        q = np.linspace(0, 2 * np.pi, tour + 1)
        W, Q = np.meshgrid(w, q, indexing="ij")
        d = np.stack([np.cos(W), np.sin(W), 0 * W], -1)
        n = np.cos(Q)[..., None] * d + np.sin(Q)[..., None] * [0, 0, 1.0]
        x = R * d + r * np.cos(Q)[..., None] * d + (h + r * aplat * (1 + np.sin(Q)))[..., None] * [0, 0, 1.0]
        i = np.arange((seg + 1) * (tour + 1)).reshape(seg + 1, tour + 1)
        f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        tex = PLAN[matiere].uv(0.5 + x[..., 0].ravel() / 6.4, 0.5 - x[..., 1].ravel() / 6.4)
        self.solide(a, piece, uv, x.reshape(-1, 3), n.reshape(-1, 3), tex, np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]), doux=doux)

    def olive(self, a: Assise, piece, uv, long_=3.0, r=0.5, matiere="bois", h=0.15, angle=0.0, pointu=0.6, seg=9, n=9, teinte=NEUTRE, doux=10):
        """Bûchette, épingle ou perle : un fuseau couché sur l'étoffe. `pointu` : 1 = ovale, près de 0 = cylindre."""
        t = np.linspace(-1, 1, n)
        ray = r * np.maximum(1 - np.abs(t) ** (2 / max(pointu, 0.05)), 0.0) ** 0.5
        q = np.linspace(0, 2 * np.pi, seg + 1)
        w = np.radians(angle)
        ax, la = np.array([np.cos(w), np.sin(w), 0]), np.array([-np.sin(w), np.cos(w), 0])
        o = np.cos(q)[None, :, None] * la + np.sin(q)[None, :, None] * np.array([0, 0, 1.0])
        x = (t * long_ / 2)[:, None, None] * ax + ray[:, None, None] * o + (h + r) * np.array([0, 0, 1.0])
        nn = unitaire((o + 0.6 * (np.sign(t) * np.abs(t) ** 4)[:, None, None] * ax).reshape(-1, 3))
        i = np.arange(n * (seg + 1)).reshape(n, seg + 1)
        f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        tex = PLAN[matiere].uv(np.repeat(0.5 + t * min(long_, 6.0) / 12.8, seg + 1), np.tile(0.1 + 0.8 * q / (2 * np.pi), n))
        self.solide(a, piece, uv, x.reshape(-1, 3), nn, tex, np.concatenate([f[:, [0, 2, 1]], f[:, [0, 3, 2]]]), teinte, doux=doux)

    def tube(self, rang, pts, s, b, rayon, teinte=NEUTRE, nom="cordon", seg=6, gros=True, w=None, tendu=1.0, base=None, aplat=1.0, matiere=False):
        """Un cordon ou une tige le long de points de l'espace. `s`, `b` : l'ancre de chaque point ; `base` : sa position."""
        from .formes import reperes
        pts = np.asarray(pts, float)
        t, n, bi = reperes(pts)
        k = len(pts)
        r = np.broadcast_to(np.asarray(rayon, float), (k,))
        psi = np.linspace(0, 2 * np.pi, seg + 1)
        o = np.cos(psi)[None, :, None] * n[:, None] * aplat + np.sin(psi)[None, :, None] * bi[:, None]
        x = pts[:, None] + r[:, None, None] * o
        d = x - base[:, None]
        ab = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        if matiere:                                             # laiton, bois : un carré de la planche, sans répétition
            c = PLAN[nom]
            tour = 2 * np.pi * float(r.max())
            ech = min(5.6 / max(ab[-1], 1e-6), 1.0)
            tex = c.uv(np.repeat(0.06 + ab * ech / 6.4, seg + 1), np.tile(0.1 + 0.8 * psi / (2 * np.pi) * min(tour / 5.0, 1.0), k))
        elif nom == "perles":                                   # chaque perle se dessine devant, et en miroir derrière ; entre elles, on voit le jour
            tex = PLAN[nom].uv(np.repeat(ab / mercerie.LONG, seg + 1), np.tile(1 - np.abs(1 - psi / np.pi), k))
        else:
            tex = PLAN[nom].uv(np.repeat(ab / (2 * np.pi * float(r.mean()) * mercerie.LONG) * tendu, seg + 1), np.tile(psi / (2 * np.pi), k))
        i = np.arange(k * (seg + 1)).reshape(k, seg + 1)
        f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        W = None if w is None else np.repeat(w, seg + 1, 0)
        self.brins.append(Brin(rang, np.repeat(s, seg + 1, 0), np.repeat(b, seg + 1, 0), d.reshape(-1, 3), unitaire(o.reshape(-1, 3)), tex,
                               np.concatenate([f[:, [0, 2, 1]], f[:, [0, 3, 2]]]), teinte, gros, np.zeros(k * (seg + 1), int), W))

    def lacet(self, a: Assise, prises, rayon=0.13, teinte=NEUTRE, h=0.12, pas=0.5, mou=0.0, gros=True):
        """Un cordon tendu d'une prise à l'autre ; `prises` : liste de (pièce, uv). Entre deux œillets il passe par-dessus."""
        P, N, S, B, W = [], [], [], [], []
        for piece, uv in prises:
            p, n, _, _ = a.repere(piece, uv, 8)
            s, b, _ = a.ancre(piece, uv)
            P.append(p[0]); N.append(n[0]); S.append(s[0]); B.append(b[0]); W.append(a.poids(s, b)[0])
        pts, s_, b_, w_, base = [], [], [], [], []
        for i in range(len(P) - 1):
            m = max(int(np.linalg.norm(P[i + 1] - P[i]) / pas), 3)
            for t in np.linspace(0, 1, m + 1)[: None if i == len(P) - 2 else -1]:
                j = i if t < 0.5 else i + 1
                arc = np.sin(np.pi * t)
                pts.append(P[i] * (1 - t) + P[i + 1] * t + (N[i] * (1 - t) + N[i + 1] * t) * (h * arc ** 0.5 - 0.10 * (1 - arc)) - [0, 0, mou * arc])
                s_.append(S[j]); b_.append(B[j]); w_.append(W[i] * (1 - t) + W[i + 1] * t); base.append(P[j])
        self.tube(a.rang, pts, np.array(s_), np.array(b_), rayon, teinte, gros=gros, w=np.array(w_), base=np.array(base))

    def pend(self, a: Assise, piece, uv, chemin, rayon, teinte=NEUTRE, nom="cordon", w=None, **k):
        """Quelque chose qui part d'un point de l'étoffe et suit un chemin donné (cm, repère du monde, depuis ce point)."""
        p, n, _, _ = a.repere(piece, uv, 8)
        s, b, _ = a.ancre(piece, uv)
        chemin = np.asarray(chemin, float)
        m = len(chemin)
        self.tube(a.rang, p + n * 0.12 + chemin, np.repeat(s, m, 0), np.repeat(b, m, 0), rayon, teinte, nom, base=np.repeat(p, m, 0), w=None if w is None else np.repeat(np.atleast_2d(w), m, 0), **k)

    def coque(self, pt: Point, q, nom, teinte=NEUTRE, gros=True, w=None, double=False):
        """Un petit objet modelé (`formes.Coque`, cm) dans le repère d'un point. `nom` : une matière de la planche, ou l'un de ses dessins."""
        t = np.concatenate([q.f[:, [0, 1, 2]], q.f[:, [0, 2, 3]]])
        x = q.x
        _, i = np.unique(np.round(x, 3), axis=0, return_inverse=True)
        i = i.reshape(-1) if not getattr(q, "vif", False) else np.arange(len(x))      # `vif` : des faces franches, chacune avec sa normale
        j = i[t]
        t = t[(j[:, 0] != j[:, 1]) & (j[:, 1] != j[:, 2]) & (j[:, 2] != j[:, 0])]
        f = np.cross(x[t[:, 1]] - x[t[:, 0]], x[t[:, 2]] - x[t[:, 0]])
        n = np.zeros((i.max() + 1, 3))
        for k in range(3):
            np.add.at(n, i[t[:, k]], f)
        n = unitaire(n[i] + 1e-12)
        u = q.uv - q.uv.min(0)
        if nom in mercerie.CASES:
            u = u / np.maximum(np.ptp(q.uv, axis=0), 1e-6)
            tex = PLAN[nom].uv(u[:, 0], 1 - u[:, 1])
        else:
            u = 0.06 + u * np.minimum(5.6 / np.maximum(np.ptp(q.uv, axis=0), 1e-6), 1.0) / 6.4
            tex = PLAN[nom].uv(u[:, 0], u[:, 1])
        m, libre = len(x), pt.s is None
        d, s = x @ pt.R.T, np.zeros((m, 3), int) if libre else np.repeat(pt.s[None], m, 0)
        W = np.repeat(np.atleast_2d(pt.w if w is None else w), m, 0) if w is None or np.ndim(w) == 1 else w
        self.brins.append(Brin(pt.rang, s, np.full((m, 3), 1 / 3), d + (pt.p if libre else 0), unitaire(n @ pt.R.T), tex, t, teinte, gros, np.zeros(m, int), W, libre))

    # ---- le tout ------------------------------------------------------------------------------------------------
    def morceau(self, couches: list[Couche], legers: dict, marge=3.5) -> Morceau | None:
        """Tout en un maillage ; uv1.x vaut 1 pour ce qui se voit encore au deuxième niveau. `legers` : triangles allégés par couche, pour s'y poser exactement."""
        from tools.personnages.rayons import Tireur
        sol = {}
        for k in {b.rang for b in self.brins if not b.libre}:
            c = couches[k]
            if k not in legers or not len(legers[k]):
                continue
            vu = proche(c.x, c.vu, marge) if c.vu is not None else np.ones(len(c.x), bool)
            if c.cache is not None:
                vu = vu & ~c.cache
            sol[k] = (Tireur(c.x.astype(np.float64), c.soude[legers[k]]), vu.astype(float), c.jour if c.jour is not None else np.ones(len(c.x)), normales(c.x, c.ts))
        fin = None
        for br in self.brins:
            if br.libre:
                col = np.column_stack([np.tile(np.sqrt(np.clip(br.teinte, 0, 1)), (len(br.d), 1)), np.ones(len(br.d))])
                m = Morceau(br.d, br.n, br.uv, np.tile([float(br.gros), 0.0], (len(br.d), 1)), col, br.w, br.t).compact()
                fin = m if fin is None else fin + m
                continue
            if br.rang not in sol:
                continue
            tir, vu, jour, nc = sol[br.rang]
            c = couches[br.rang]
            lit = lambda q: (q[br.s] * (br.b[..., None] if q.ndim == 2 else br.b)).sum(1)
            v = lit(vu) > 0.5
            garde = v[br.t].any(1) if len(np.unique(br.bloc)) > 1 else np.full(len(br.t), v.any())
            if not garde.any():
                continue
            p, n = lit(c.x), unitaire(lit(nc))
            tri, _, loin = tir.tire(p + 0.8 * n, -n)
            e = np.where(tri >= 0, 0.8 - loin, 0.0)
            e = np.where(np.abs(e) < 0.45, e, 0.0)
            haut = np.full(int(br.bloc.max()) + 1, -9.0)
            np.maximum.at(haut, br.bloc, e)
            x = p + n * haut[br.bloc][:, None] + br.d
            w = br.w if br.w is not None else (c.os[br.s] * br.b[..., None]).sum(1)
            w = np.clip(w, 0, None)
            w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
            col = np.column_stack([np.tile(np.sqrt(np.clip(br.teinte, 0, 1)), (len(x), 1)), np.clip(lit(jour), 0, 1)])
            m = Morceau(x, br.n, br.uv, np.tile([float(br.gros), 0.0], (len(x), 1)), col, w, br.t[garde]).compact()
            fin = m if fin is None else fin + m
        return fin
