"""Ce qui est rembourré : coussins, matelas, oreillers. Deux pièces de toile cousues au bord, et le poids de ceux qui s'en sont servis.

La couture fronce la toile tout autour, une corde l'étrangle, un capiton la tire, un corps y laisse sa place : chaque pli part de ce qui le tient.
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .formes import _unite, accorde, alea, balayage, courbe

PAS = (0.0085, 0.022, 0.055, 0.12)                          # la maille, en mètres, du plus fin au plus simple


class Rembourre:
    """`l` x `w` x `e` mètres, origine dessous, au milieu. `liens` : abscisses des cordes qui le serrent ; `capitons` : points où un fil le traverse ;
    `creux` : (x, y, rayon, profondeur) laissés par un corps ; `joue` : rondeur du bord, en mètres ; `plis` : force des fronces."""

    def __init__(self, l, w, e, graine=0, liens=(), capitons=(), creux=(), joue=0.060, plis=1.0, rentre=0.035, couture=0.42):
        self.l, self.w, self.e, self.g, self.liens, self.capitons, self.creux = l, w, e, graine, tuple(liens), tuple(capitons), tuple(creux)
        self.joue, self.plis, self.rentre, self.zs = joue, plis, rentre, couture * e

    def plan(self, u, v):
        """Du carré [-1, 1] au contour : les côtés rentrent un peu, les coins sortent en oreilles arrondies."""
        k = 1 - 0.085 * (u * v) ** 6
        return self.l / 2 * u * k * (1 - self.rentre * (1 - v ** 2)), self.w / 2 * v * k * (1 - self.rentre * (1 - u ** 2) * self.l / self.w)

    def haut(self, u, v):
        """Hauteur du dessus, et ce qui la creuse (0 tendu, 1 au fond d'un pli)."""
        x, y = self.plan(u, v)
        dx, dy = (1 - np.abs(u)) * self.l / 2, (1 - np.abs(v)) * self.w / 2
        s = (np.clip(dx, 1e-5, None) ** -4.0 + np.clip(dy, 1e-5, None) ** -4.0) ** -0.25
        f = np.sqrt(np.clip(1 - (1 - np.clip(s / self.joue, 0, 1)) ** 2, 0, 1)) * (0.80 + 0.20 * np.cos(np.pi / 2 * u) * np.cos(np.pi / 2 * v)) / (0.80 + 0.20)
        g = lambda a, b, e_, k: volume(np.column_stack([np.ravel(a), np.ravel(b), np.full(np.size(a), 3.7 * self.g + k)]), e_, 2, 5 + k).reshape(np.shape(a))
        fronce = np.zeros(np.shape(x))
        for t, n_, k in ((y, dx, 1), (x, dy, 2)):           # les fronces courent droit vers l'intérieur et meurent en route, chacune à sa distance
            long = 0.030 + 0.050 * np.clip(g(t, 0 * t, 0.075, k + 4) + 0.2, 0, 1)
            fronce += g(t, 0.22 * n_, 0.024, k) * np.exp(-n_ / long)
        h = self.zs + (self.e - self.zs) * f + self.plis * 0.026 * fronce * lisse(s, 0.0, 0.010)
        h += self.plis * (0.010 * g(x, y, 0.13, 7) + 0.0035 * g(x, y, 0.040, 8)) * f
        creux = np.clip(-3.2 * fronce, 0, 1) * lisse(s, 0.0, 0.006)
        for x0 in self.liens:                               # la corde étrangle, et la toile fait des plis en travers d'elle
            d_ = np.abs(x - x0)
            gorge = np.exp(-(d_ / 0.0125) ** 2)
            h -= (h - self.zs) * 0.56 * gorge * f
            p = g(0.20 * x, y, 0.021, 9)
            h += 0.022 * p * np.exp(-d_ / 0.032) * (1 - 0.6 * gorge) * f
            creux = np.maximum(creux, np.maximum(0.55 * gorge, np.clip(-2.6 * p, 0, 1) * np.exp(-d_ / 0.030)))
        for x0, y0 in self.capitons:                        # un fil traverse : une fossette, et des plis en étoile, jamais réguliers
            r_, a_ = np.hypot(x - x0, y - y0), np.arctan2(y - y0, x - x0)
            etoile = np.cos(5 * a_ + 9 * x0 + 1.3 * np.sin(2 * a_ + 31 * y0)) * np.exp(-r_ / 0.055) * lisse(r_, 0.004, 0.018)
            h -= (h - 0.25 * self.e) * 0.80 * np.exp(-(r_ / 0.020) ** 1.5) * f
            h += 0.0055 * etoile * f
            creux = np.maximum(creux, np.maximum(np.exp(-(r_ / 0.017) ** 2), np.clip(-etoile, 0, 1) * 0.7))
        poids = np.zeros(np.shape(x))
        for x0, y0, r0, p0 in self.creux:
            k = np.exp(-((x - x0) ** 2 + (y - y0) ** 2) / r0 ** 2)
            h -= p0 * k * f
            poids = np.maximum(poids, k)
        return np.maximum(h, 0.10 * self.e), creux, poids, s

    def sur(self, x, y, leve=0.0):
        """Le point du dessus à l'abscisse et l'ordonnée données, levé de `leve`."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        u, v = np.clip(2 * x / self.l, -1, 1), np.clip(2 * y / self.w, -1, 1)
        for _ in range(4):
            px, py = self.plan(u, v)
            u, v = np.clip(u + 2 * (x - px) / self.l, -1, 1), np.clip(v + 2 * (y - py) / self.w, -1, 1)
        return np.stack([x, y, self.haut(u, v)[0] + leve], -1)

    def bord(self, n, retrait=0.0):
        """Le tour, `n` points, à `retrait` mètres en dedans de la couture."""
        t = np.linspace(0, 4, n, endpoint=False)
        k, f = np.floor(t).astype(int), 2 * (t - np.floor(t)) - 1
        u, v = np.select([k == 0, k == 1, k == 2], [f, 1 + 0 * f, -f], -1), np.select([k == 0, k == 1, k == 2], [-1 + 0 * f, f, 1 + 0 * f], -f)
        return u * (1 - 2 * retrait / self.l), v * (1 - 2 * retrait / self.w)

    def maille(self, m, matiere, d=0, ton=0.5, use=0.6, epouse=None, piece=None, paille=None, passepoil=True, coutures=True):
        """Pose l'étoffe dans `m`. `use` : combien le dessus est passé là où l'on s'assied ; `piece` : (x, y, largeur, hauteur, lacet) rapiécée ; `paille` : (x, y, direction) d'une couture ouverte."""
        from .formes import Maille
        q, r = Maille(), alea("rembourre", self.g)
        ku, kv = (max(n, 5) for n in (int(self.l / PAS[d]) | 1, int(self.w / PAS[d]) | 1))
        u, v = np.sin(np.linspace(-1, 1, ku) * np.pi / 2), np.sin(np.linspace(-1, 1, kv) * np.pi / 2)
        if d and self.liens:                                # la gorge d'une corde est plus étroite que la maille simplifiée : on la garde, sinon la corde traverse la toile
            serre = np.array([2 * (x + k) / self.l / (1 - 0.6 * self.rentre) for x in self.liens for k in (-0.022, 0.0, 0.022)])
            u = np.sort(np.concatenate([u[np.abs(u[:, None] - serre).min(1) > 0.018 / self.l], serre]))
            ku = len(u)
        U, V = np.meshgrid(u, v)
        X, Y = self.plan(U, V)
        H, creux, poids, s = self.haut(U, V)
        B = self.zs * (1 - np.sqrt(np.clip(1 - (1 - np.clip(s / self.joue, 0, 1)) ** 2, 0, 1)))
        i = (np.arange(kv - 1)[:, None] * ku + np.arange(ku - 1)).ravel()
        t = np.concatenate([np.stack([i, i + 1, i + ku + 1], 1), np.stack([i, i + ku + 1, i + ku], 1)])
        v2, v3 = (volume(np.column_stack([X.ravel(), Y.ravel(), np.full(X.size, self.g + 0.5)]), e_, 3, 11).reshape(X.shape) for e_ in (0.11, 0.030))
        bord_ = np.exp(-s / 0.016)
        for Z, signe in ((H, 1), (B, -1)):
            p = np.stack([X, Y, Z], -1).reshape(-1, 3)
            g = np.gradient(p.reshape(kv, ku, 3), axis=(0, 1))
            nn = _unite(np.cross(g[1], g[0]).reshape(-1, 3))
            nn *= np.where(nn[:, 2:] * signe < 0, -1, 1)
            dessus = signe > 0
            c = np.stack([ton + 0.22 * v2 + 0.10 * v3 + (0.34 * use * poids + 0.10 * use * np.clip(1 - creux, 0, 1) * np.exp(-((X / self.l) ** 2 + (Y / self.w) ** 2) * 5) - 0.14 * creux if dessus else -0.16 + 0 * X),
                          0.10 + (0.62 * creux if dessus else 0.35 + 0 * X) + 0.38 * np.exp(-s / 0.005) + 0.45 * np.clip(v2 + 0.6 * v3 - 0.10, 0, 1) * (1 - 0.6 * poids),
                          0.16 + 0.55 * bord_ * np.clip(0.7 + 1.6 * v3, 0, 1) + (0.40 * use * poids if dessus else 0 * X), 0 * X], -1)
            q.ajoute(p, accorde(p, t, nn), np.column_stack([X.ravel(), Y.ravel()]) / 0.4 + 0.31 * self.g, matiere, n=nn, c=np.clip(c, 0, 1).reshape(-1, 4))
        if d < 3 and passepoil:                             # le passepoil : la couture, habillée d'un cordon de la même toile, usé jusqu'à la trame aux coins
            n = (220, 84, 36)[d]
            ub, vb = self.bord(n)
            x, y = self.plan(ub, vb)
            o = np.column_stack([x, y, np.full(n, self.zs)])
            coin = np.clip(np.abs(ub * vb), 0, 1) ** 6
            balayage(q, o * (1.004, 1.004, 1), np.column_stack([0.0036 + 0.0006 * np.sin(np.arange(n) * 2.1)] * 2), matiere, cotes=(8, 5, 4)[d], ferme=True, haut=(0, 0, 1), tuile=0.10,
                     c=lambda l_, a_: np.stack([np.broadcast_to(np.interp(l_, np.linspace(l_[0], l_[-1], n), ton + 0.10 + 0.25 * coin)[:, None], (len(l_), len(a_))), np.full((len(l_), len(a_)), 0.25),
                                                np.broadcast_to(np.interp(l_, np.linspace(l_[0], l_[-1], n), 0.35 + 0.6 * coin)[:, None], (len(l_), len(a_))), np.zeros((len(l_), len(a_)))], -1))
        if d == 0:
            from .etoffe import points
            if coutures:                                    # la surpiqûre, à un centimètre du bord, un point sauté de temps en temps
                n = int(2 * (self.l + self.w) / 0.0068)
                ub, vb = self.bord(n, 0.0105)
                x, y = self.plan(ub, vb)
                P = np.column_stack([x, y, self.haut(ub, vb)[0] + 0.0006])
                j = np.arange(0, n - 1, 2)
                j = j[r.uniform(0, 1, len(j)) > 0.06]
                Q = P[j + 1] - P[j]
                points(q, P[j] + 0.08 * Q, P[j + 1] - 0.08 * Q, np.tile((0.0, 0.0, 1.0), (len(j), 1)), demi=0.0007, bombe=0.0010, c=(0.34, 0.25, 0.2, 0.0))
            if piece:                                       # une pièce d'une toile moins passée, cousue à grands points
                px, py, pl, ph, cap = piece
                a = np.radians(cap)
                k = 13
                gu, gv = np.meshgrid(np.linspace(-1, 1, k), np.linspace(-1, 1, k))
                lx, ly = pl / 2 * gu * (1 + 0.02 * np.sin(5 * gv)), ph / 2 * gv * (1 + 0.03 * np.sin(4 * gu + 1))
                wx, wy = px + lx * np.cos(a) - ly * np.sin(a), py + lx * np.sin(a) + ly * np.cos(a)
                P = self.sur(wx, wy, 0.0016 * 1.0)
                P[..., 2] -= 0.0013 * (np.maximum(np.abs(gu), np.abs(gv)) > 0.99)
                g = np.gradient(P, axis=(0, 1))
                nn = _unite(np.cross(g[1], g[0]).reshape(-1, 3))
                nn *= np.where(nn[:, 2:] < 0, -1, 1)
                i = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel()
                t = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)])
                P = P.reshape(-1, 3)
                q.ajoute(P, accorde(P, t, nn), np.column_stack([lx.ravel(), ly.ravel()]) / 0.4 + 0.77, matiere, n=nn,
                         c=np.column_stack([np.full(k * k, min(1.0, ton + 0.30)), 0.10 + 0.5 * (np.maximum(np.abs(gu), np.abs(gv)).ravel() > 0.9), np.full(k * k, 0.25), np.zeros(k * k)]))
                b = np.concatenate([np.column_stack([np.linspace(-1, 1, 12)[:-1], np.full(11, -1.0)]), np.column_stack([np.full(9, 1.0), np.linspace(-1, 1, 10)[:-1]]),
                                    np.column_stack([np.linspace(1, -1, 12)[:-1], np.full(11, 1.0)]), np.column_stack([np.full(9, -1.0), np.linspace(1, -1, 10)[:-1]])])
                a0, a1 = b * (1 - 0.010 / np.array([pl, ph])), b * (1 + 0.007 / np.array([pl, ph])) + r.normal(0, 0.012, b.shape)
                la = lambda w_: self.sur(px + pl / 2 * w_[:, 0] * np.cos(a) - ph / 2 * w_[:, 1] * np.sin(a), py + pl / 2 * w_[:, 0] * np.sin(a) + ph / 2 * w_[:, 1] * np.cos(a), 0.0022)
                points(q, la(a0), la(a1), np.tile((0.0, 0.0, 1.0), (len(b), 1)), demi=0.0008, bombe=0.0013, c=(0.42, 0.20, 0.2, 0.0))
            if paille:                                      # la couture a lâché : la bourre d'algue sèche sort
                px, py, cap = paille
                o = self.sur(np.array(px), np.array(py))
                o[2] = self.zs + 0.004
                for _ in range(16):
                    a = np.radians(cap + r.normal(0, 34))
                    l_ = r.uniform(0.018, 0.060)
                    p0 = o + (r.normal(0, 0.006) * -np.sin(a), r.normal(0, 0.006) * np.cos(a), r.uniform(-0.003, 0.004))
                    bout = p0 + (l_ * np.cos(a), l_ * np.sin(a), r.uniform(-0.016, 0.012))
                    balayage(q, courbe([p0 - 0.015 * np.array((np.cos(a), np.sin(a), 0)), p0, 0.5 * (p0 + bout) + (0, 0, r.uniform(0.0, 0.010)), bout], 6), np.linspace((0.0011, 0.0004), (0.0004, 0.0002), 6), "Chanvre", cotes=4,
                             haut=(0, 0, 1), c=(r.uniform(0.6, 0.95), 0.15, 0.4, 0))
        if epouse is not None:
            q.deforme(epouse)
        m.joint(q)
        return m


def rembourre(m, l, w, e, place, matiere, d=0, ton=0.5, use=0.6, graine=0, epouse=None, piece=None, paille=None, passepoil=True, coutures=True, **forme):
    """Un coussin posé d'un coup : voir `Rembourre`."""
    from .formes import Maille
    q = Rembourre(l, w, e, graine, **forme).maille(Maille(), matiere, d, ton, use, epouse, piece, paille, passepoil, coutures)
    m.joint(q, place)
    return m


def pliee(m, l, w, e, tours, place, matiere="Garance", d=0, ton=0.55, graine=0, ourlet=0.022):
    """Une laine pliée et repliée sur elle-même : une seule étoffe qui fait demi-tour à chaque bord, jamais des plaques empilées.
    `l` selon X (les lisières, où l'on voit la tranche et l'ourlet), `w` selon Y (les plis), `e` l'épaisseur d'une couche, `tours` le nombre de couches. Posée sur z = 0."""
    r = alea("pliee", graine)
    nx, droit, arc = (34, 16, 7)[min(d, 2)], (13, 5, 2)[min(d, 2)], (7, 4, 3)[min(d, 2)]
    if d >= 3:
        nx, droit, arc = 2, 2, 2
    x = np.linspace(-0.5, 0.5, nx)
    t0 = 0.47 * e                                           # demi-épaisseur : un jour de quelques dixièmes reste entre deux couches
    bouts = w / 2 - e / 2 + r.normal(0, 0.0045, (tours + 1, 1)) + (0.0035 * volume(np.column_stack([x * l + 9, 0 * x, 0 * x]), 0.13, 2, graine) + 0.004 * np.sin(x * 5 + r.uniform(0, 6)))[None]
    P, N, creux, pli = [], [], [], []
    for k in range(tours):                                  # le milieu de l'étoffe, station par station
        s = 1 if k % 2 == 0 else -1
        a, b, z = -s * bouts[k], s * bouts[k + 1], e * (k + 0.5)
        f = np.linspace(0, 1, droit + 1)[(0 if k == 0 else 1):]
        for q in f:
            P.append(np.column_stack([a + (b - a) * q, np.full(nx, z)]))
            N.append(np.tile((0.0, 1.0), (nx, 1)) * s)
            creux.append(lisse(min(q, 1 - q), 0.0, 0.06))
            pli.append(1 - lisse(min(q, 1 - q), 0.0, 0.05))
        if k < tours - 1:
            for g in np.linspace(-90, 90, arc + 1)[1:-1]:
                g = np.radians(g)
                P.append(np.column_stack([b + s * np.cos(g) * e / 2, np.full(nx, e * (k + 1) + np.sin(g) * e / 2)]))
                N.append(np.tile((-s * np.cos(g), -np.sin(g)), (nx, 1)) * 1.0)
                creux.append(0.0)
                pli.append(1.0)
            P.append(np.column_stack([b, np.full(nx, e * (k + 1.5))]))
            N.append(np.tile((0.0, 1.0), (nx, 1)) * -s)
            creux.append(0.0)
            pli.append(1.0)
    P, N, creux, pli = np.array(P), np.array(N), np.array(creux), np.array(pli)
    n = len(P)
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P.mean(1), axis=0), axis=1))])
    rang = np.clip((P[..., 1] / e - 0.5), 0, tours - 1)
    bord = l / 2 * (1 + 0 * rang) + 0.0045 * np.sin(2.1 * rang + graine) + 0.003 * np.sin(5.3 * rang + 1)      # les lisières ne tombent jamais tout à fait l'une sur l'autre
    dessus, dessous = rang > tours - 1.02, rang < 0.02
    lots = []
    for sens in (1, -1):
        q = P + N * t0 * sens
        xx = (x[None] * 2) * bord
        haut = q[..., 1]
        v = np.column_stack([xx.ravel(), q[..., 0].ravel(), haut.ravel()])
        jeu = 0.0042 * volume(v, 0.16, 3, graine + 5) * np.clip(v[:, 2] / (e * tours), 0, 1)                   # elle a pris un peu de gonflant
        coin = lisse(np.abs(v[:, 0]) / (l / 2), 0.80, 1.05) * lisse(np.abs(v[:, 1]) / (w / 2), 0.70, 1.05)
        v[:, 2] = v[:, 2] * (1 - 0.10 * coin) + jeu
        nn = np.column_stack([np.zeros(n * nx), np.repeat(N[..., 0:1] * sens, 1, 2).ravel(), (N[..., 1] * sens).ravel()])
        cache = np.repeat(creux, nx) * np.where(sens > 0, 1.0, 1.0) * ~((dessus & (N[..., 1] * sens > 0.5)) | (dessous & (N[..., 1] * sens < -0.5))).ravel()
        j = (np.arange(n - 1)[:, None] * nx + np.arange(nx - 1)).ravel()
        t = np.concatenate([np.stack([j, j + 1, j + nx + 1], 1), np.stack([j, j + nx + 1, j + nx], 1)])
        t = accorde(v, t, nn)
        c = np.column_stack([np.clip(ton + 0.10 * np.repeat(pli, nx) + 0.05 * volume(v, 0.3, 2, graine + 7), 0, 1), np.clip(0.12 + 0.80 * cache, 0, 1), 0.55 * np.repeat(pli, nx), np.zeros(n * nx)])
        lots.append((v, nn, t, np.column_stack([np.repeat(long, nx), np.tile(x * l, n)]), c))
    un_ = type(m)()
    from .matieres import TUILE_M
    for v, nn, t, uv, c in lots:
        un_.ajoute(v, t, uv / TUILE_M[matiere], matiere, c=c)
    (va, _, _, _, ca), (vb, _, _, _, _) = lots
    for i, s in ((0, -1), (nx - 1, 1)):                     # la tranche, aux deux lisières, et aux deux bouts de l'étoffe
        a, b = va[i::nx], vb[i::nx]
        mil = (a + b) / 2 + (s * 0.35 * t0, 0, 0)
        v = np.concatenate([a, mil, b])
        j = np.arange(n - 1)
        t = np.concatenate([np.stack([j + u, j + u + 1, j + u + n + 1], 1) for u in (0, n)] + [np.stack([j + u, j + u + n + 1, j + u + n], 1) for u in (0, n)])
        c = np.tile((np.clip(ton + 0.14, 0, 1), 0.25, 0.6, 0.0), (len(v), 1))
        un_.ajoute(v, accorde(v, t, np.tile((s, 0.0, 0.0), (len(v), 1))), np.column_stack([np.tile(long, 3), np.repeat((0.0, t0, 2 * t0), n)]) / TUILE_M[matiere], matiere, c=c)
    for k in (0, n - 1):
        a, b = va[k * nx:(k + 1) * nx], vb[k * nx:(k + 1) * nx]
        v = np.concatenate([a, b])
        j = np.arange(nx - 1)
        t = np.concatenate([np.stack([j, j + 1, j + nx + 1], 1), np.stack([j, j + nx + 1, j + nx], 1)])
        vers = np.tile((0.0, np.sign(P[k, 0, 0]), 0.0), (len(v), 1))
        un_.ajoute(v, accorde(v, t, vers), np.column_stack([np.tile(x * l, 2), np.repeat((0.0, 2 * t0), nx)]) / TUILE_M[matiere], matiere, c=np.tile((np.clip(ton + 0.14, 0, 1), 0.2, 0.7, 0.0), (len(v), 1)))
    if d == 0 and ourlet:                                   # l'ourlet des lisières, cousu à grands points, sur la couche du dessus
        from .etoffe import points
        k = np.where(np.repeat(dessus[:, :1], 1, 1)[:, 0] & (N[:, 0, 1] > 0.5))[0]
        cote, sens = (va, 1) if len(k) else (vb, -1)
        if not len(k):
            k = np.where(dessus[:, 0] & (N[:, 0, 1] < -0.5))[0]
        q = cote.reshape(n, nx, 3)[k]
        for s in (-1, 1):
            i = np.argmin(np.abs(q[len(k) // 2, :, 0] - s * (l / 2 - ourlet)))
            y = np.arange(q[:, i, 1].min() + 0.01, q[:, i, 1].max() - 0.01, 0.0125)
            o = np.argsort(q[:, i, 1])
            z = np.interp(y, q[o, i, 1], q[o, i, 2]) + 0.0006
            a = np.column_stack([np.full(len(y), q[0, i, 0]), y, z])
            points(un_, a, a + (0.0, 0.0078, 0.0), np.tile((0.0, 0.0, 1.0), (len(y), 1)))
    m.joint(un_, place)
    return m
