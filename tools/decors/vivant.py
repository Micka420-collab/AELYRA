"""Ce qui pousse, ce qui s'accroche et ce qui reste au sol : mousse pendante, algues, coquillages, feuilles, traces.

Toutes ces images ont une opacité. La même planche sert à deux matières du jeu : l'une découpée, à deux faces, pour ce
qui pend ou dépasse, l'autre en décalcomanie, pour ce qui est posé à plat sur un mur ou sur le sol.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from .bruits import Toile, lisse, mele
from .dessins import Trait
from .peinture import coul, creux, flou
from .planche import Champs

MOUSSE_S, MOUSSE_C, MOUSSE_G = coul(0.010, 0.015, 0.005), coul(0.085, 0.100, 0.026), coul(0.150, 0.150, 0.070)
ALGUE_S, ALGUE_C, ALGUE_J = coul(0.014, 0.017, 0.006), coul(0.060, 0.062, 0.015), coul(0.170, 0.115, 0.022)


class Calque:
    """Feuille deux fois plus fine que la planche, où l'on pose des brins du fond vers l'avant."""

    def __init__(self, t: Toile, graine: int):
        self.t, self.r, self.k = t, np.random.default_rng(graine), 2.0 * t.densite
        n = (t.ny * 2, t.nx * 2)
        self.relief, self.jour, self.ton, self.alpha = (np.zeros(n, np.float32) for _ in range(4))
        self.o = np.array([t.x[0, 0], t.y[0, 0]])

    def px(self, p):
        return ((np.asarray(p, float) - self.o) * self.k * 16).round().astype(np.int32)

    def brin(self, p, larg, ton, fond=0.0, rond=((1.0, 0.45, 0.15), (0.62, 0.80, 0.70), (0.26, 1.0, 1.0))):
        q = self.px(p)
        larg = np.broadcast_to(larg, len(p))
        for e, j, h in rond:
            for a in range(len(q) - 1):
                w = max(1, round(float(larg[a]) * e * self.k))
                s = (tuple(map(int, q[a])), tuple(map(int, q[a + 1])))
                cv2.line(self.relief, *s, fond + h * float(larg[a]) * 0.5, w, cv2.LINE_8, 4)
                cv2.line(self.jour, *s, j, w, cv2.LINE_8, 4)
                if e == rond[0][0]:
                    cv2.line(self.ton, *s, float(ton), w, cv2.LINE_8, 4)
                    cv2.line(self.alpha, *s, 1.0, w, cv2.LINE_8, 4)

    def ruban(self, axe, larg, ton, plis, fond=0.0, n=16):
        """Lanière large, ondulée sur ses bords."""
        axe = np.asarray(axe, float)
        m = max(len(axe), int(np.linalg.norm(np.diff(axe, axis=0), axis=1).sum() / 0.0022))       # un pas de deux millimètres : aucun pan coupé
        x0, x1 = np.linspace(0, 1, len(axe)), np.linspace(0, 1, m)
        larg = np.interp(x1, x0, np.broadcast_to(np.asarray(larg, float), len(axe)))
        axe = np.column_stack([np.interp(x1, x0, axe[:, k]) for k in (0, 1)])
        g = np.gradient(axe, axis=0)
        g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9
        nor = np.column_stack([-g[:, 1], g[:, 0]])
        w = np.linspace(-1, 1, n + 1)
        ph = self.r.uniform(0, 6.28, 3)
        s = np.linspace(0, 1, len(axe))
        bord = 1 + 0.14 * np.sin(plis * 6.28 * s + ph[0]) + 0.08 * np.sin(2.3 * plis * 6.28 * s + ph[1])
        P = axe[:, None] + nor[:, None] * (w[None, :, None] * (np.asarray(larg) * bord)[:, None, None] / 2)
        q = self.px(P.reshape(-1, 2)).reshape(*P.shape)
        for a in range(len(axe) - 1):
            for b in range(n):
                x = (w[b] + w[b + 1]) / 2
                pli = math.sin(plis * 6.28 * s[a] + ph[2] + 2.2 * x)
                j = 0.62 + 0.30 * pli * abs(x) ** 0.7 + 0.12 * math.exp(-(x / 0.10) ** 2)
                h = 0.0016 * (pli * abs(x) + 1.0) + 0.0012 * math.exp(-(x / 0.12) ** 2)
                c = q[[a, a, a + 1, a + 1], [b, b + 1, b + 1, b]].reshape(-1, 1, 2)
                for im, val in ((self.relief, fond + h), (self.jour, j), (self.ton, ton + 0.18 * abs(x)), (self.alpha, 1.0)):
                    cv2.fillPoly(im, [c], float(val), cv2.LINE_8, 4)

    def rend(self):
        f = lambda a: cv2.resize(a, (self.t.nx, self.t.ny), interpolation=cv2.INTER_AREA)
        al = f(self.alpha)
        d = np.maximum(al, 1e-3)
        return f(self.relief) / d, f(self.jour) / d, f(self.ton) / d, al


def mousse_pend(t: Toile, graine: int, n=150) -> Champs:
    """Rideau de mousse accroché en haut : filaments fins, courts sur les bords, longs au milieu."""
    c, r = Calque(t, graine), np.random.default_rng(graine + 1)
    l, h = t.longueur, t.largeur
    x0 = np.sort(r.beta(1.5, 1.5, n)) * l
    for i in r.permutation(n):
        a = abs(2 * x0[i] / l - 1)
        L = h * (0.25 + 0.75 * (1 - a ** 2)) * r.uniform(0.35, 1.0) * 0.98
        s = np.linspace(0, 1, 22)
        x = x0[i] + 0.012 * r.normal() * s + 0.004 * np.sin(6.28 * (r.uniform(1, 2.6) * s + r.random())) * s + 0.0015 * np.sin(6.28 * (7 * s + r.random()))
        y = 0.002 + L * s
        ton = r.beta(2, 2)
        c.brin(np.column_stack([x, y]), 0.0042 * (1 - 0.65 * s) * r.uniform(0.7, 1.35), ton)
        for k in range(int(L / 0.016)):                       # barbules
            u = r.uniform(0.05, 0.98)
            b = np.array([np.interp(u, s, x), 0.002 + L * u])
            d = r.choice([-1, 1]) * r.uniform(0.004, 0.012) * (1 - 0.4 * u)
            c.brin(np.array([b, b + [0.6 * d, 0.004], b + [d, 0.011]]), 0.0019 * r.uniform(0.7, 1.3), np.clip(ton + r.normal(0, 0.12), 0, 1), rond=((1.0, 0.65, 0.3), (0.5, 1.0, 1.0)))
    # le coussin d'où tout pend
    for _ in range(260):
        b = np.array([r.beta(1.3, 1.3) * l, 0.018 * r.random() ** 1.5])
        d = r.normal(0, 1, 2) * [0.008, 0.004] + [0, 0.006]
        c.brin(np.array([b, b + 0.6 * d, b + d]), 0.0030, r.beta(2, 2), rond=((1.0, 0.6, 0.3), (0.5, 1.0, 1.0)))
    rel, jour, ton, al = c.rend()
    co = mele(MOUSSE_S, MOUSSE_C, np.clip(0.25 + 0.75 * ton, 0, 1))
    co = mele(co, MOUSSE_G, 0.55 * lisse(ton, 0.62, 0.95))
    co = co * (0.30 + 0.85 * jour)[..., None] * (1 + 0.25 * t.fbm(0.05, 3, 3))[..., None]
    return Champs(rel, co, np.full_like(rel, 0.92), 0.0, lisse(al, 0.15, 0.75), np.clip(0.45 + 0.6 * jour, 0, 1))


ALGUE_V = coul(0.070, 0.135, 0.018)


def algues(t: Toile, graine: int, sortes=("vesicule", "ruban", "fils", "laitue")) -> Champs:
    """Quatre algues côte à côte, chacune dans sa colonne : la grille du modèle les découpe au plus près."""
    c, r = Calque(t, graine), np.random.default_rng(graine + 1)
    l, h = t.longueur, t.largeur
    n = len(sortes)
    col = l / n
    vert = np.zeros_like(t.x)
    for i, sorte in enumerate(sortes):
        x0 = col * (i + 0.5)
        s = np.linspace(0, 1, 46)
        onde = lambda k, a=0.0030: a * np.sin(6.28 * (k * s + r.random())) * np.minimum(1, s * 4)
        if sorte == "ruban":                                       # laminaire : une lame large, ondulée, au pied étroit
            q = np.column_stack([x0 + onde(1.2), 0.003 + 0.985 * h * s])
            c.ruban(q, 0.78 * col * np.clip((s / 0.14) ** 0.7, 0.18, 1) * np.clip((1.01 - s) / 0.13, 0, 1) ** 0.5, 0.30, 7.5)
        elif sorte == "vesicule":                                  # varech : une tige qui fourche, des flotteurs par paires
            q = np.column_stack([x0 + onde(1.0), 0.003 + 0.95 * h * s])
            c.ruban(q, 0.0085 * (1 - 0.35 * s), 0.35, 5)
            for k, u in enumerate(np.linspace(0.14, 0.86, 9)):
                p = np.array([np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])])
                sg = (-1) ** k
                e = np.linspace(0, 1, 12)[:, None]
                b_ = p + e * [sg * 0.34 * col, 0.052] + np.sin(e * 3.1) * [sg * 0.10 * col, -0.006]
                c.ruban(b_, 0.0078 * np.clip(1.25 - e[:, 0], 0.2, 1), 0.45 + 0.1 * r.random(), 2, 0.0008)
                c.brin(np.array([b_[7], b_[7] + [0.0004, 0.0008]]), 0.0088, 0.95, 0.001)
                c.brin(np.array([p, p + [0.0004, 0.0008]]), 0.0072, 0.88, 0.001)
        elif sorte == "fils":                                      # lacet : une mèche de fils fins
            for _ in range(15):
                L = r.uniform(0.45, 0.98) * h
                q = np.column_stack([x0 + r.normal(0, 0.12) * col * np.minimum(1, s * 3) + 0.30 * col * r.normal() * s ** 2 * 0.6 + onde(r.uniform(1, 2.4), 0.0022), 0.003 + L * s])
                q[:, 0] = np.clip(q[:, 0], col * i + 0.002, col * (i + 1) - 0.002)
                c.brin(q, 0.0030 * (1 - 0.5 * s), r.beta(2, 2) * 0.7)
        else:                                                      # laitue de mer : des feuilles froissées, vertes et minces
            for u, w in ((0.0, 0.62), (0.20, 0.80), (0.42, 0.70), (0.60, 0.52)):
                e = np.linspace(0, 1, 20)
                q = np.column_stack([x0 + 0.10 * col * np.sin(9 * u + 3 * e), 0.003 + (u + 0.40 * e) * 0.96 * h])
                c.ruban(q, w * col * np.clip(np.sin(np.pi * np.clip(e * 0.9 + 0.08, 0, 1)), 0.05, 1) ** 0.6, 0.5 + 0.3 * r.random(), 4.5, 0.0006)
        if sorte == "laitue":
            vert = np.maximum(vert, ((t.x > col * i) & (t.x < col * (i + 1))).astype(np.float32))
    rel, jour, ton, al = c.rend()
    rel, jour = flou(rel, 0.0009 * t.densite), flou(jour, 0.0006 * t.densite)
    co = mele(ALGUE_S, ALGUE_C, np.clip(1.1 * ton, 0, 1))
    co = mele(co, ALGUE_J, 0.85 * lisse(ton, 0.55, 1.0) * (1 - vert))
    co = mele(co, ALGUE_V * (0.6 + 0.8 * ton)[..., None], 0.9 * vert)
    co = co * (0.35 + 0.95 * jour)[..., None] * (1 + 0.3 * t.fbm(0.03, 4, 3))[..., None]
    v = np.clip(t.y / h, 0, 1)
    co = mele(co, coul(0.060, 0.048, 0.030), 0.45 * lisse(v, 0.30, 0.02))        # le haut a séché au soleil
    trou = lisse(t.fbm(0.012, 2, 9), 0.55, 0.62) * vert
    rug = np.clip(0.20 + 0.45 * lisse(v, 0.45, 0.05) + 0.12 * t.fbm(0.02, 3, 4), 0.12, 0.8)
    return Champs(rel, co, rug, 0.0, lisse(al, 0.2, 0.8) * (1 - trou), np.clip(0.5 + 0.55 * jour, 0, 1))


def coquillages(t: Toile, graine: int) -> Champs:
    """Balanes serrées en petits volcans, et grappes de moules couchées dans le même sens, comme la marée les laisse."""
    r = np.random.default_rng(graine)
    u, v = 2 * t.x / t.longueur - 1, 2 * t.y / t.largeur - 1
    tache = 1 - np.sqrt((u / 0.96) ** 2 + (v / 0.96) ** 2) + 0.36 * t.fbm(0.055, 3, 5)
    h, al, co = np.zeros_like(t.x), np.zeros_like(t.x), np.zeros((*t.x.shape, 3), np.float32) + coul(0.050, 0.050, 0.036)
    for k, mot in enumerate((0.0088, 0.0165)):                        # les petites d'abord, les grandes par-dessus
        f1, f2, ident = t.cellules(mot, 1 + k, 0.92)
        x = f1 / np.maximum(0.5 * (f1 + f2), 1e-3)                      # 0 au centre de la balane, 1 à son pied
        la = (ident > (0.12, 0.45)[k]) & (tache > (0.10, 0.18)[k] + 0.10 * ident) & (x < 0.96)
        a = t.fbm(mot * 0.30, 2, 7 + k)
        cone = np.where(x > 0.36, 1 - 0.80 * (x - 0.36) / 0.60, 0.30 + 0.35 * np.cos(x * 8)) * mot * 0.55
        cote = 0.88 + 0.12 * np.sin(26 * a + 40 * ident)
        z = np.where(la, cone * (0.94 + 0.06 * cote) + 0.004 * k, 0)
        mieux = z > h
        h = np.where(mieux, z, h)
        c = mele(coul(0.215, 0.190, 0.145), coul(0.560, 0.530, 0.450), np.clip(0.35 + 0.9 * (1 - x) + 0.5 * (cote - 0.9) * 4, 0, 1)) * (0.80 + 0.40 * ident)[..., None]
        c = mele(c, coul(0.022, 0.018, 0.014), lisse(x, 0.34, 0.26) * 0.92)
        co, al = np.where(mieux[..., None], c, co), np.maximum(al, la * lisse(x, 0.97, 0.90))
    for _ in range(5):                                                   # cinq grappes
        x0, y0, a0 = r.uniform(0.24, 0.76) * t.longueur, r.uniform(0.28, 0.72) * t.largeur, r.uniform(1.0, 2.2)
        for _ in range(int(r.integers(6, 12))):
            x, y, a = x0 + r.normal(0, 0.017), y0 + r.normal(0, 0.013), a0 + r.normal(0, 0.35)
            L = r.uniform(0.0115, 0.0185)
            j, i = (np.abs(t.y[:, 0] - y) < 1.05 * L), (np.abs(t.x[0] - x) < 1.05 * L)
            if not j.any() or not i.any():
                continue
            q = np.s_[np.where(j)[0][0]:np.where(j)[0][-1] + 1, np.where(i)[0][0]:np.where(i)[0][-1] + 1]
            X, Y = t.x[q] - x, t.y[q] - y
            U, V = (math.cos(a) * X + math.sin(a) * Y) / L, (-math.sin(a) * X + math.cos(a) * Y) / L      # U : du crochet (−1) au bord rond (+1)
            large = 0.47 * np.sqrt(np.clip(1 - U ** 2, 0, 1)) * (0.62 + 0.38 * np.clip(U + 0.6, 0, 1))
            e = np.abs(V + 0.10 * (1 - U ** 2)) / np.maximum(large, 1e-3)
            dans = (np.abs(U) < 1) & (e < 1)
            z = np.where(dans, 0.0065 + 0.36 * L * np.sqrt(np.clip(1 - e ** 2, 0, 1)) * np.sqrt(np.clip(1 - U ** 2, 0, 1)), 0)
            anneaux = 0.5 + 0.5 * np.sin(34 * np.hypot(U + 1, 1.3 * V))
            c = mele(coul(0.012, 0.016, 0.030), coul(0.060, 0.078, 0.140), np.clip(0.25 + 0.45 * anneaux + 0.35 * np.clip(U, 0, 1), 0, 1))
            c = mele(c, coul(0.330, 0.320, 0.300), 0.75 * lisse(U, -0.62, -0.95))
            mieux = z > h[q]
            h[q], co[q], al[q] = np.where(mieux, z, h[q]), np.where(mieux[..., None], c, co[q]), np.maximum(al[q], dans)
    o = creux(h, t.densite, (0.0010, 0.003, 0.008))
    fond = lisse(tache, 0.06, 0.24) * 0.85
    co = co * (0.35 + 0.65 * o)[..., None]
    return Champs(h, co, np.clip(0.72 - 0.42 * (co[..., 2] > 1.35 * co[..., 0]), 0.2, 0.9), 0.0, np.clip(np.maximum(al, fond), 0, 1), o)


LOBES = tuple(zip(np.radians([-112, -56, 0, 56, 112]), (0.62, 0.93, 1.0, 0.93, 0.62)))


def _feuille(X, Y, R, f):
    """Érable rouge d'Oréa : cinq lobes larges, soudés jusqu'à mi-feuille, à grandes dents rares. Pointe vers le haut.

    Rend opacité, nervure et position le long du lobe."""
    al, ner, pos = np.zeros_like(X), np.zeros_like(X), np.zeros_like(X)
    dist = np.full_like(X, -1e3)
    for a, k in LOBES:
        L = R * k
        u, b = X * math.sin(a) - Y * math.cos(a), np.abs(X * math.cos(a) + Y * math.sin(a))
        s = np.clip(u / L, 0, 1)
        dent = 0.0
        for m, h in ((0.52, 0.095), (0.72, 0.060)):               # deux dents par côté, pointées vers le bout
            dent = dent + h * np.where((s > m - 0.16) & (s < m), (s - m + 0.16) / 0.16, 0.0) * np.clip((m + 0.02 - s) / 0.02, 0, 1)
        w = L * (0.30 * np.clip(s / 0.40, 0, 1) ** 0.55 * (1 - s) ** 0.80 * 1.36 + dent)
        dist = np.maximum(dist, np.where((u > 0) & (u < L), w - b, -np.hypot(b, np.maximum(u - L, -u))))
        pos = np.where((w - b > 0) & (u > 0), np.maximum(pos, s), pos)
        ner = np.maximum(ner, (1 - lisse(b, 0.0050 * R * (1.4 - s), 0.017 * R * (1.4 - s))) * (u > -0.02 * R) * (u < 0.95 * L))
        for m in (0.26, 0.40, 0.54, 0.68):                     # nervures secondaires, en arêtes
            e = np.abs((u - m * L) - 0.95 * b)
            ner = np.maximum(ner, 0.45 * (1 - lisse(e, 0.002 * R, 0.010 * R)) * (w - b > 0) * (u > 0))
    dist = np.maximum(dist, 0.36 * R - np.hypot(X, Y + 0.10 * R))         # la paume qui soude les lobes
    al = lisse(dist, -f, f)
    tige = (np.abs(X + 0.05 * np.sin(4 * Y / R) * R * np.clip(Y / R, 0, 1)) < 0.014 * R) & (Y > 0) & (Y < 0.66 * R)
    return np.maximum(al, tige.astype(np.float32)), np.maximum(ner * al, tige * 0.8), pos


TONS = ((coul(0.170, 0.016, 0.012), coul(0.380, 0.046, 0.022)), (coul(0.270, 0.058, 0.016), coul(0.500, 0.185, 0.050)), (coul(0.082, 0.036, 0.020), coul(0.215, 0.105, 0.050)))


def feuille(t: Toile, graine: int, ton=0, etat="entiere") -> Champs:
    """Une feuille d'érable. `etat` : entière, déchirée, ou réduite à ses nervures."""
    l, h = t.longueur, t.largeur
    a = 0.12 * t.fbm(0.05, 2, 1)
    X, Y = t.x - l / 2 + 0.02 * l * a, t.y - 0.60 * h
    R = 0.56 * h
    al, ner, pos = _feuille(X, Y, R, 0.7 / t.densite)
    s, c = TONS[ton]
    n = t.fbm(0.03, 4, 2)
    fin = t.fbm(0.0045, 3, 11)
    co = mele(s, c, np.clip(0.25 + 0.45 * pos + 0.55 * n + 0.22 * fin, 0, 1))
    autre = TONS[(ton + 1) % 3][1]                                                                            # la sève se retire par plages : l'orange ou le brun gagne entre les nervures
    co = mele(co, autre, 0.55 * lisse(t.fbm(0.020, 4, 12) + 0.35 * fin - 0.6 * ner, 0.16, 0.56))
    co = mele(co, c * 1.10 + coul(0.050, 0.030, 0.014), 0.42 * ner)
    bord = 1 - lisse(flou(al, 0.0016 * t.densite), 0.55, 0.98)                                                # le tour sèche le premier
    co = mele(co, coul(0.060, 0.028, 0.016), np.clip(0.75 * lisse(t.fbm(0.010, 4, 5), 0.30, 0.60) + 0.60 * lisse(pos + 0.30 * n, 0.84, 1.04) + 0.55 * bord * (0.6 + 0.6 * n), 0, 0.92))
    if etat == "dechiree":
        f1, _, ident = t.cellules(0.017, 6, 0.95)
        f1 = f1 * (1 + 0.5 * t.fbm(0.006, 2, 7))
        mord = lisse(0.52 * np.clip((ident - 0.55) / 0.45, 0, 1) ** 0.5 - f1, -0.02, 0.05) * (1 - 0.7 * ner)
        coupe = lisse(X * 0.55 + Y - 0.02 * l * t.fbm(0.012, 3, 8), -0.26 * R, -0.30 * R) * (X > 0.05 * R)
        al = al * (1 - np.maximum(mord, coupe))
        co = mele(co, coul(0.045, 0.020, 0.010), 0.7 * lisse(flou(np.maximum(mord, coupe), 0.0012 * t.densite), 0.05, 0.4))
    elif etat == "squelette":                                    # l'hiver dernier : il ne reste que la dentelle
        f1, f2, _ = t.cellules((0.0052, 0.0052), 6, 0.9)
        maille = 1 - lisse((f2 - f1) * 0.0052, 0.00020, 0.00060)
        reste = lisse(t.fbm(0.022, 3, 7), 0.05, 0.35)
        al = al * np.clip(ner * 1.4 + 0.85 * maille + reste * 0.9, 0, 1)
        co = mele(coul(0.110, 0.062, 0.030), coul(0.260, 0.170, 0.085), np.clip(0.3 + ner + 0.4 * n, 0, 1))
    cloque = t.fbm(0.0030, 2, 13)                                                                             # le limbe gaufre entre les petites nervures
    rel = 0.0007 * ner - 0.0008 * n * pos + 0.00016 * cloque
    return Champs(rel, co, np.clip(0.58 - 0.10 * fin - 0.12 * ner, 0.3, 0.85), 0.0, al, None)


def feuilles_sol(t: Toile, graine: int, n=27) -> Champs:
    """Feuilles tombées, tassées par l'eau et les semelles."""
    r = np.random.default_rng(graine)
    l, h = t.longueur, t.largeur
    rel, al = np.zeros_like(t.x), np.zeros_like(t.x)
    co = np.zeros((*t.x.shape, 3), np.float32) + coul(0.10, 0.03, 0.015)
    omb = np.ones_like(t.x)
    for i in range(n):
        d, a = 0.40 * r.random() ** 0.6, r.uniform(0, 6.28)
        x, y, b, R = l / 2 + l * d * math.cos(a), h / 2 + h * d * math.sin(a), r.uniform(0, 6.28), r.uniform(0.026, 0.044)
        m = (np.abs(t.x - x) < 1.1 * R) & (np.abs(t.y - y) < 1.1 * R)
        j0, j1 = np.where(m.any(1))[0][[0, -1]]
        i0, i1 = np.where(m.any(0))[0][[0, -1]]
        k = np.s_[j0:j1 + 1, i0:i1 + 1]
        X, Y = t.x[k] - x, t.y[k] - y
        X, Y = math.cos(b) * X + math.sin(b) * Y, -math.sin(b) * X + math.cos(b) * Y
        f, ner, pos = _feuille(X * r.uniform(1, 1.25), Y, R, 0.7 / t.densite)
        s, c = TONS[int(r.choice(3, p=[0.5, 0.25, 0.25]))]
        q = mele(mele(s, c, np.clip(0.2 + 0.6 * pos + r.normal(0, 0.12), 0, 1)), c * 1.2, 0.45 * ner) * r.uniform(0.65, 1.0)
        omb[k] *= 1 - 0.5 * flou(f, 0.0025 * t.densite) * (1 - f)
        co[k], rel[k], al[k] = mele(co[k], q, f), np.where(f > 0.5, rel[k] + 0.0010 + 0.0005 * ner, rel[k]), np.maximum(al[k], f)
    al2 = np.maximum(al, 0.45 * flou(al, 0.004 * t.densite))    # une ombre mouillée borde chaque feuille
    co = mele(coul(0.020, 0.013, 0.009), co, al)
    return Champs(rel, co * omb[..., None], np.where(al > 0.5, 0.50, 0.30), 0.0, al2, omb)


def flaque(t: Toile, graine: int) -> Champs:
    """Eau qui stagne entre les pavés : bord mouillé et mat, cœur lisse comme un miroir."""
    u, v = 2 * t.x / t.longueur - 1, 2 * t.y / t.largeur - 1
    b = 1 - np.sqrt(u ** 2 + v ** 2) + 0.42 * t.fbm(0.16, 4, 1)
    mouille, eau = lisse(b, 0.16, 0.30), lisse(b, 0.36, 0.40)
    co = mele(coul(0.040, 0.034, 0.027), coul(0.012, 0.014, 0.014), eau)
    return Champs(0.0004 * (1 - eau) * t.fbm(0.01, 3, 2), co, mele(np.float32(0.42), np.float32(0.045), eau), 0.0, 0.55 * mouille + 0.30 * eau, None)


def fissures(t: Toile, graine: int) -> Champs:
    w = 0.012
    x, y = t.x + w * t.fbm(0.05, 3, 1), t.y + w * t.fbm(0.05, 3, 2)
    f1, f2, _ = t.cellules(0.16, 3, 0.95, x, y)
    g1, g2, _ = t.cellules(0.05, 4, 0.95, x, y)
    u, v = 2 * t.x / t.longueur - 1, 2 * t.y / t.largeur - 1
    zone = lisse(1 - np.sqrt(u ** 2 + v ** 2) + 0.35 * t.fbm(0.12, 3, 5), 0.10, 0.45)
    large = zone * (0.55 + 0.75 * np.clip(0.5 + t.fbm(0.05, 3, 6), 0, 1))                     # la largeur varie : une vraie fissure bâille par endroits
    gr = (1 - lisse((f2 - f1) * 0.16, 0.0012 * large, 0.0052 * large + 1e-5)) * zone
    pt = (1 - lisse((g2 - g1) * 0.05, 0.0002, 0.0021 * zone + 1e-5)) * lisse(zone, 0.60, 0.95) * 0.7 * lisse(t.fbm(0.09, 2, 7), -0.1, 0.25)
    m = np.maximum(gr, pt)
    bord = np.maximum(flou(m, 0.0022 * t.densite) - 0.2 * m, 0)
    co = mele(coul(0.30, 0.265, 0.205), coul(0.012, 0.010, 0.008), np.clip(1.4 * m, 0, 1))
    return Champs(-0.0035 * m, co, np.full_like(m, 0.95), 0.0, np.clip(m + 0.55 * bord, 0, 1), 1 - 0.8 * m)


def coulure(t: Toile, graine: int, teinte="cuivre") -> Champs:
    """Traînée sous un clou, une ferrure ou un anneau."""
    u, v = 2 * t.x / t.longueur - 1, t.y / t.largeur
    f = t.fbm((0.011, 0.45), 4, 1) + 0.5 * t.fbm((0.004, 0.25), 3, 2)
    env = np.clip(1 - np.abs(u) ** 2.2, 0, 1) * lisse(v, 0.0, 0.015) * np.clip(1 - v, 0, 1) ** 0.75
    m = np.clip(env * (0.55 + 1.15 * f), 0, 1)
    c, s = (coul(0.150, 0.330, 0.255), coul(0.045, 0.110, 0.085)) if teinte == "cuivre" else (coul(0.260, 0.095, 0.030), coul(0.075, 0.026, 0.011))
    co = mele(c, s, lisse(f, 0.0, 0.7))
    return Champs(0.0003 * m, co, np.full_like(m, 0.86), 0.0, 0.85 * m, None)


def ecailles_poisson(t: Toile, graine: int) -> Champs:
    """Écailles semées autour des étals : elles brillent quand le soleil est bas."""
    f1, f2, ident = t.cellules(0.0105, 1, 0.95)
    u, v = 2 * t.x / t.longueur - 1, 2 * t.y / t.largeur - 1
    garde = ident + 0.45 * np.sqrt(u ** 2 + v ** 2) < 0.62 - 0.55 * np.clip(np.sqrt(u ** 2 + v ** 2) - 0.75, 0, 1)
    d = f1 * 0.0105
    R = 0.0023 + 0.0012 * ((ident * 37) % 1)
    m = lisse(d, R, R - 0.8 / t.densite) * garde
    anneaux = 0.5 + 0.5 * np.sin(d * 9000)
    co = mele(coul(0.36, 0.38, 0.37), coul(0.66, 0.68, 0.64), 0.6 * anneaux)
    co = co * np.where(((ident * 91) % 1)[..., None] > 0.7, coul(1.0, 0.82, 0.62), coul(1, 1, 1))
    return Champs(0.0003 * m * (1 - 0.3 * anneaux), co, np.full_like(m, 0.16), 0.35, m, None)


def pas_mouille(t: Toile, graine: int) -> Champs:
    """Empreinte de pied nu, encore humide : quelqu'un vient de sortir de l'eau."""
    l, h = t.longueur, t.largeur
    u, v = t.x / l, t.y / h
    e = lambda x, y, a, b: 1 - np.sqrt(((u - x) / a) ** 2 + ((v - y) / b) ** 2)
    f = np.maximum.reduce([e(0.51, 0.35, 0.44, 0.175), e(0.50, 0.84, 0.31, 0.15), e(0.63, 0.58, 0.25, 0.34)])
    for x, y, a in ((0.22, 0.095, 0.125), (0.44, 0.060, 0.090), (0.61, 0.075, 0.080), (0.76, 0.110, 0.072), (0.89, 0.165, 0.062)):
        f = np.maximum(f, e(x, y, a, a * l / h * 1.15))
    m = lisse(f + 0.10 * t.fbm(0.02, 3, 1), 0.02, 0.16)
    sec = lisse(t.fbm(0.03, 3, 2), -0.35, 0.35)
    return Champs(np.zeros_like(m), np.zeros((*m.shape, 3), np.float32) + coul(0.026, 0.021, 0.016), np.full_like(m, 0.20), 0.0, m * (0.38 + 0.30 * sec), None)


def pied_nu(t: Toile, graine: int) -> Champs:
    """Pied d'enfant, mouillé : court, large devant, cinq orteils ronds."""
    l, h = t.longueur, t.largeur
    u, v = t.x / l, t.y / h
    e = lambda x, y, a, b: 1 - np.sqrt(((u - x) / a) ** 2 + ((v - y) / b) ** 2)
    f = np.maximum.reduce([e(0.50, 0.38, 0.43, 0.170), e(0.52, 0.83, 0.33, 0.155), e(0.64, 0.60, 0.24, 0.30)])
    for x, y, a in ((0.20, 0.130, 0.135), (0.42, 0.085, 0.105), (0.60, 0.095, 0.095), (0.76, 0.130, 0.085), (0.89, 0.185, 0.075)):
        f = np.maximum(f, e(x, y, a, a * l / h * 1.10))
    m = lisse(f + 0.12 * t.fbm(0.014, 3, 1), 0.02, 0.18)
    goutte, _, ident = t.cellules(0.013, 2, 0.9)
    m = np.maximum(m, (ident > 0.90) * lisse(goutte, 0.20, 0.12) * 0.9)
    return Champs(np.zeros_like(m), np.zeros((*m.shape, 3), np.float32) + coul(0.026, 0.021, 0.016), np.full_like(m, 0.16), 0.0, m * (0.50 + 0.25 * lisse(t.fbm(0.03, 3, 2), -0.35, 0.35)), None)


def caisse_disparue(t: Toile, graine: int) -> Champs:
    """Là où une caisse a longtemps attendu : un rectangle plus clair, bordé de poussière, de brins et de feuilles poussées par le vent."""
    b = np.minimum(np.minimum(t.x, t.longueur - t.x), np.minimum(t.y, t.largeur - t.y)) - 0.026
    b = b + 0.0035 * t.fbm(0.02, 3, 1)
    dedans = lisse(b, 0.0, 0.004)
    lisere = np.exp(-((b + 0.003) / 0.0060) ** 2) + 0.45 * lisse(b, -0.022, -0.004) * (b < 0)
    f1, _, ident = t.cellules((0.0105, 0.0034), 2, 0.95, x=t.x + 0.6 * t.y)
    brin = (ident > 0.62) * lisse(f1, 0.40, 0.22) * lisse(lisere, 0.12, 0.5)
    grain = t.fbm(0.0040, 3, 3)
    co = mele(coul(0.062, 0.047, 0.032), coul(0.420, 0.375, 0.300), dedans)
    co = mele(co, mele(coul(0.110, 0.036, 0.014), coul(0.270, 0.190, 0.095), np.clip(3.0 * (ident - 0.66), 0, 1)), brin)
    al = np.clip(0.30 * dedans * (0.75 + 0.5 * t.fbm(0.05, 3, 4)) + 0.75 * lisere * (0.65 + 0.7 * grain) + 0.9 * brin, 0, 1)
    al = al * lisse(b, -0.026, -0.016)
    return Champs(0.0010 * brin + 0.0004 * lisere, co, np.full_like(b, 0.94), 0.0, al, None)


def graisse(t: Toile, graine: int) -> Champs:
    """Traînée de graisse d'une caisse que l'on a tirée : deux patins, des reprises, un départ net."""
    u, v = t.x / t.longueur, t.y / t.largeur
    f = np.zeros_like(u)
    for y0, w in ((0.27, 0.085), (0.74, 0.065)):
        y = y0 + 0.035 * t.fbm((0.12, 1.0), 2, 1)
        f = np.maximum(f, lisse(np.abs(v - y), w, 0.45 * w) * (0.55 + 0.45 * lisse(t.fbm((0.060, 0.0032), 3, 2), -0.35, 0.35)))
    f = f * lisse(u, 0.02, 0.05) * lisse(u, 1.0, 0.55) * (0.72 + 0.5 * t.fbm((0.05, 0.05), 3, 3))
    return Champs(0.0 * f, np.zeros((*u.shape, 3), np.float32) + coul(0.030, 0.021, 0.013), np.full_like(u, 0.26), 0.0, np.clip(0.80 * f, 0, 0.85), None)


def plume(t: Toile, graine: int) -> Champs:
    """Plume de mouette : blanche, un bout gris, deux ou trois barbes écartées."""
    l, h = t.longueur, t.largeur
    v = np.clip(t.y / h, 0, 1)
    axe = l * (0.5 + 0.13 * np.sin(2.4 * v - 0.6))
    x = t.x - axe
    larg = 0.46 * l * np.maximum(np.sin(np.pi * np.clip(v / 0.78, 0, 1)), 0) ** 0.55 * (v < 0.78) * np.where(x > 0, 1.0, 0.62)
    barbe = (t.y + 0.9 * np.abs(x)) / 0.0021
    fente = lisse(np.abs((barbe * 0.045 + 0.4 * graine) % 1 - 0.5), 0.020, 0.045)
    al = lisse(larg - np.abs(x) + 0.00022 * np.sin(barbe * 6.28), 0.0, 0.0009) * np.maximum(fente, lisse(np.abs(x), 0.25 * l, 0.05 * l))
    tige = lisse(np.abs(x), 0.0011 * (1.25 - v), 0.0005 * (1.25 - v)) * (v > 0.04)
    c = mele(coul(0.62, 0.61, 0.58), coul(0.17, 0.17, 0.175), lisse(v + 0.10 * t.fbm(0.02, 2, 1), 0.36, 0.10))
    c = c * (0.92 + 0.08 * np.sin(barbe * 6.28))[..., None]
    return Champs(0.0004 * tige, mele(c, coul(0.55, 0.47, 0.34), tige), np.full_like(v, 0.75), 0.0, np.maximum(al, tige), None)


def toile_araignee(t: Toile, graine: int) -> Champs:
    """Toile tendue dans un angle : des rayons, des fils qui creusent, un secteur déchiré."""
    x, y = np.maximum(t.x / t.longueur, 0), np.maximum(t.y / t.largeur, 0)      # le centre est en haut à gauche, dans l'angle
    d, a = np.hypot(x, y), np.arctan2(y, x)
    r = np.random.default_rng(graine)
    rayons = np.sort(np.concatenate([[0.02, 1.55], np.linspace(0.02, 1.55, 9)[1:-1] + r.normal(0, 0.05, 7)]))
    da = np.min([np.abs(a - q) for q in rayons], 0) * d * t.longueur
    f = lisse(da, 0.00075, 0.0002) * (d < 0.985)
    i = np.clip(np.searchsorted(rayons, a.ravel()).reshape(a.shape), 1, len(rayons) - 1)
    w = (a - rayons[i - 1]) / (rayons[i] - rayons[i - 1])
    e = d * (1 + 0.115 * 4 * w * (1 - w)) + 0.004 * i                # entre deux rayons, le fil rentre vers le centre
    n = 15 * np.maximum(e, 0) ** 1.25
    cercle = lisse(np.abs(n - np.round(n)) / (15 * 1.25 * np.maximum(e, 0.05) ** 0.25) * t.longueur, 0.00062, 0.00018) * (e < 0.93) * (e > 0.10)
    casse = 1 - lisse(a, 0.86, 0.90) * lisse(a, 1.16, 1.12) * (d > 0.42)
    m = np.clip(np.maximum(f, 0.85 * cercle * casse), 0, 1)
    gouttes = (np.abs(n - np.round(n)) < 0.12) * (np.sin(a * d * 420) > 0.90) * (e < 0.93) * casse
    return Champs(0.0002 * m, np.zeros((*a.shape, 3), np.float32) + coul(0.62, 0.62, 0.60), np.full_like(a, 0.35), 0.0, np.clip(0.62 * m + 0.9 * gouttes * m, 0, 1), None)


def fiente(t: Toile, graine: int) -> Champs:
    """Ce que les mouettes laissent en haut des poteaux : une étoile blanche, un cœur gris, deux coulures."""
    x, y = t.x / t.longueur - 0.5, t.y / t.largeur - 0.36
    a, d = np.arctan2(y, x), np.hypot(x, y * 1.1)
    f = 0.17 + 0.050 * np.sin(3 * a + 1) + 0.045 * np.sin(4 * a + 4) + 0.030 * np.sin(9 * a + 2) + 0.11 * t.fbm(0.022, 3, 1) - d
    for x0, L in ((-0.07, 0.36), (0.09, 0.52)):
        f = np.maximum(f, 0.030 * (1.1 - np.clip(y / L, 0, 1)) - np.abs(x - x0 - 0.02 * np.sin(14 * y)) + np.where((y > 0) & (y < L), 0, -1))
    g, _, ident = t.cellules(0.016, 2, 0.95)
    f = np.maximum(f, np.where(ident > 0.80, 0.10 - 0.42 * g, -1) * (d < 0.46))
    m = lisse(f, 0.0, 0.016)
    c = mele(coul(0.66, 0.65, 0.60), coul(0.160, 0.150, 0.120), 0.8 * lisse(0.085 - d + 0.04 * t.fbm(0.012, 3, 3), 0.0, 0.05))
    return Champs(0.0008 * m, c * (0.85 + 0.25 * t.fbm(0.008, 3, 4))[..., None], np.full_like(m, 0.82), 0.0, 0.92 * m, None)


def pattes(t: Toile, graine: int) -> Champs:
    """Petites pattes passées dans le goudron frais : quatre empreintes de chat, qui pâlissent."""
    m = np.zeros_like(t.x)
    for k in range(4):
        x, y = t.longueur * (0.14 + 0.24 * k), t.largeur * (0.30 if k % 2 else 0.70)
        X, Y = (t.x - x) / 0.0135, (t.y - y) / 0.0135             # le chat marche vers +u
        f = 1 - np.hypot((X + 0.35) / 0.62, Y / 0.72)
        for q in (-0.85, -0.30, 0.30, 0.85):
            f = np.maximum(f, 0.8 - np.hypot(X - 0.62 + 0.32 * abs(q), Y - 0.78 * q) / 0.33)
        m = np.maximum(m, lisse(f + 0.12 * t.fbm(0.004, 2, k), 0.0, 0.18) * (1 - 0.18 * k))
    return Champs(0.0002 * m, np.zeros((*m.shape, 3), np.float32) + coul(0.012, 0.010, 0.009), np.full_like(m, 0.42), 0.0, 0.92 * m, None)


POISSON_CORPS, POISSON_OEIL = 0.80, (0.80, 0.91, 0.0210)     # part de la bande prise par le flanc ; centre de l'œil et rayon en mètres


def poisson(t: Toile, graine: int) -> Champs:
    """Un maquereau de rade. En haut de la bande, son flanc : de la tête (v = 0) à la queue, du dos (u = 0) au ventre.
    En bas, une nageoire aux rayons debout et un œil rond : le modèle les pose sur leurs propres formes."""
    x, y = t.x / t.longueur, t.y / (POISSON_CORPS * t.largeur)
    n1, n2, n3 = t.fbm(0.040, 4, 1), t.fbm(0.008, 3, 2), t.fbm((0.10, 0.03), 3, 3)
    corps = lisse(y, 0.205, 0.250)
    # écailles minuscules, en quinconce ; la bande est trois fois plus large que le poisson, d'où leur forme
    j = np.floor(t.y / 0.0021)
    a, b = t.y / 0.0021 - j, (t.x / 0.0064 + 0.5 * (j % 2)) % 1.0 - 0.5
    ecaille = np.clip(1 - np.hypot(b * 1.5, a - 0.1), 0, 1) ** 0.6 * corps
    dos, ventre = 1 - lisse(x + 0.030 * n1, 0.24, 0.46), lisse(x + 0.03 * n1, 0.62, 0.92)
    c = mele(coul(0.300, 0.325, 0.325), coul(0.640, 0.625, 0.585), np.clip(0.35 + 0.30 * n3 + 0.75 * ventre, 0, 1))
    c = c * mele(coul(1.14, 0.95, 0.90), coul(0.84, 1.03, 1.10), lisse(n3 + 0.5 * n1, -0.35, 0.45))                # reflets de nacre, roses ou bleus
    c = mele(c, mele(coul(0.014, 0.038, 0.046), coul(0.032, 0.092, 0.100), np.clip(0.5 + 0.6 * n1, 0, 1)), dos)
    raie = np.sin(2 * np.pi * (t.y / 0.0102 + 0.34 * np.sin(t.x / 0.012 + 2.5 * n1) + 0.50 * n1 + 0.9 * t.x / 0.10))
    c = mele(c, coul(0.005, 0.008, 0.011), 0.88 * lisse(raie, -0.05, 0.50) * (1 - lisse(x + 0.10 * n2 + 0.05 * n1, 0.30, 0.44)) * lisse(y, 0.17, 0.25))
    ligne = np.exp(-((t.x - t.longueur * (0.47 + 0.03 * np.sin(5 * y))) / 0.0016) ** 2) * corps
    c = mele(c, coul(0.120, 0.115, 0.095), 0.5 * ligne)
    c = c * (0.90 + 0.18 * ecaille)[..., None]
    # la tête : sombre dessus, l'ouïe, la bouche
    ouie = y - (0.215 + 0.040 * np.sin(np.pi * np.clip(x, 0, 1)))
    c = mele(c, coul(0.050, 0.022, 0.020), 0.85 * np.exp(-(ouie / 0.0055) ** 2) * lisse(x, 0.14, 0.28))
    c = mele(c, coul(0.300, 0.070, 0.050), 0.45 * np.exp(-((ouie - 0.012) / 0.009) ** 2) * lisse(x, 0.45, 0.62))      # un peu de sang sous l'ouïe
    tete = 1 - lisse(ouie, -0.01, 0.01)
    c = mele(c, c * coul(1.14, 1.02, 0.74), 0.55 * tete * (1 - dos))
    bouche = np.abs(x - (0.56 + 1.15 * y)) * t.longueur
    c = mele(c, coul(0.022, 0.014, 0.013), (1 - lisse(bouche, 0.0014, 0.0040)) * (1 - lisse(y, 0.075, 0.100)))
    c = mele(c, coul(0.050, 0.055, 0.055), 0.30 * tete * lisse(t.fbm((0.05, 0.010), 3, 7), 0.10, 0.45))               # plis de l'opercule
    relief = 0.00010 * ecaille - 0.0009 * np.exp(-(ouie / 0.0050) ** 2) * lisse(x, 0.14, 0.28) - 0.0007 * np.exp(-(bouche / 0.0025) ** 2) * (1 - lisse(y, 0.075, 0.100)) + 0.00016 * n2
    rug = 0.19 + 0.05 * n2 + 0.05 * (1 - ecaille) * corps
    metal = 0.50 * (1 - 0.45 * dos) * (1 - 0.55 * ventre)
    # la nageoire
    nag = lisse(t.y, (POISSON_CORPS + 0.008) * t.largeur, (POISSON_CORPS + 0.016) * t.largeur)
    fy = np.clip((t.y / t.largeur - 0.83) / 0.16, 0, 1)
    rayon = (0.5 + 0.5 * np.cos(2 * np.pi * (t.x / 0.0052 + 0.10 * n1))) ** 2
    cn = mele(coul(0.052, 0.064, 0.068), coul(0.190, 0.200, 0.190), np.clip(0.60 * rayon + 0.25 * fy + 0.22 * n2, 0, 1))
    c, rug, metal = mele(c, cn, nag), mele(rug, 0.30, nag), metal * (1 - nag)
    relief = mele(relief, 0.00035 * rayon, nag)
    # l'œil
    oe = np.hypot(t.x - POISSON_OEIL[0] * t.longueur, t.y - POISSON_OEIL[1] * t.largeur) / POISSON_OEIL[2]
    an = np.arctan2(t.y - POISSON_OEIL[1] * t.largeur, t.x - POISSON_OEIL[0] * t.longueur)
    ci = mele(coul(0.300, 0.255, 0.150), coul(0.560, 0.530, 0.430), np.clip(0.5 + 0.4 * np.sin(9 * an + 4 * n1) + 0.8 * (oe - 0.7), 0, 1))
    ci = mele(ci, coul(0.018, 0.018, 0.018), lisse(oe, 0.86, 0.99))
    ci = mele(ci, coul(0.0045, 0.0045, 0.0055), 1 - lisse(oe, 0.50, 0.57))
    dans = 1 - lisse(oe, 1.10, 1.16)
    c, rug, metal, relief = mele(c, ci, dans), mele(rug, 0.06, dans), metal * (1 - dans), relief * (1 - dans)
    return Champs(relief, c, np.clip(rug, 0.05, 0.6), np.clip(metal, 0, 1), 0.0, creux(relief, t.densite))


def coquille(t: Toile, graine: int) -> Champs:
    """Valve de pétoncle ouverte à plat, de la charnière (v = 0) au bord : dix-neuf côtes, des stries de croissance, des flammes brunes."""
    x, y = t.x / t.longueur, t.y / t.largeur
    yy = np.clip(y, 0, 1)
    n1, n2, n3 = t.fbm(0.045, 4, 1), t.fbm(0.009, 3, 2), t.fbm((0.012, 0.11), 3, 5)
    onde = 0.5 + 0.5 * np.cos(2 * np.pi * 19 * x + 0.35 * n1)
    cote = onde ** 0.75
    c = mele(coul(0.470, 0.375, 0.280), coul(0.600, 0.520, 0.420), np.clip(0.5 + 0.55 * n1, 0, 1))
    flamme = lisse(n3 + 0.55 * t.fbm((0.05, 0.030), 3, 6) + 0.35 * yy, 0.10, 0.62)                          # taches brunes qui suivent les côtes
    c = mele(c, mele(coul(0.395, 0.215, 0.140), coul(0.300, 0.140, 0.090), yy), 0.46 * flamme)               # roulée par la mer, puis blanchie au soleil : il ne reste qu'un souvenir de ses flammes
    c = mele(c, coul(0.660, 0.600, 0.515), 0.55 * (1 - lisse(yy, 0.02, 0.26)))
    c = mele(c, coul(0.690, 0.650, 0.580), 0.55 * lisse(t.fbm(0.030, 4, 7), 0.05, 0.55))                     # craie
    ph = 15.0 * yy ** 1.3 + 0.30 * n1                                                                       # les arrêts d'hiver : de fines marches, jamais deux pareilles
    f = ph - np.floor(ph)
    force = 0.35 + 0.65 * np.abs(np.sin(12.9898 * np.floor(ph)))
    strie = np.exp(-((f - 0.95) / 0.07) ** 2) * force
    c = c * (1 - 0.20 * strie - 0.34 * (1 - cote) * lisse(yy, 0.03, 0.20) + 0.06 * n2)[..., None]
    c = mele(c, coul(0.090, 0.085, 0.055), 0.40 * lisse(t.fbm(0.026, 3, 4), 0.34, 0.66))
    relief = 0.0023 * cote * lisse(yy, 0.0, 0.25) + 0.0004 * (f - 0.5) * force + 0.00016 * n2
    return Champs(relief, c, np.clip(0.55 + 0.14 * n2 - 0.10 * cote, 0.3, 0.8), 0.0, 0.0, creux(relief, t.densite))


def cire_gouttes(t: Toile, graine: int) -> Champs:
    """Gouttes de cire d'ambre tombées en ligne sous une guirlande, le lendemain de la fête."""
    r = np.random.default_rng(graine)
    h = np.zeros_like(t.x)
    for _ in range(17):
        x, y, R = r.uniform(0.06, 0.94) * t.longueur, t.largeur * (0.5 + 0.16 * r.normal()), r.uniform(0.0018, 0.0066)
        d = np.hypot(t.x - x, t.y - y) / R
        a = np.arctan2(t.y - y, t.x - x)
        d = d * (1 + 0.045 * np.sin(2 * a + x * 900) + 0.030 * np.sin(3 * a + y * 700))
        h = np.maximum(h, np.clip(1 - d ** 2.6, 0, 1) ** 0.5 * R * 0.30 + np.where(d < 1, 0.0006, 0))
    m = lisse(h, 0.0001, 0.0005)
    c = mele(coul(0.420, 0.170, 0.036), coul(0.800, 0.460, 0.150), np.clip(h * 500, 0, 1))
    return Champs(h, c, np.full_like(m, 0.30), 0.0, m, None)


def rond_tasse(t: Toile, graine: int) -> Champs:
    """Rond laissé par un bol : un cercle presque fermé, et le début d'un second."""
    m = np.zeros_like(t.x)
    for x, y, R, f in ((0.46, 0.52, 0.40, 1.0), (0.60, 0.44, 0.38, 0.45)):
        X, Y = t.x / t.longueur - x, t.y / t.largeur - y
        d, a = np.hypot(X, Y), np.arctan2(Y, X)
        w = 0.020 * (1 + 0.5 * np.sin(a * 2 + 6 * x)) * (f if f == 1 else 1)
        m = np.maximum(m, f * lisse(np.abs(d - R), w, 0.4 * w) * lisse(np.sin(a * 0.5 + 9 * x) + 0.4 * t.fbm(0.02, 3, 1), -0.75, -0.30))
    return Champs(0.0 * m, np.zeros((*m.shape, 3), np.float32) + coul(0.060, 0.030, 0.014), np.full_like(m, 0.55), 0.0, 0.62 * m, None)


# -------------------------------------------------------------------------------- écritures

GLYPHES = {
    "L": [[(0, 1), (0, 0), (.45, 0)]], "i": [[(0, .6), (0, 0)], [(0, .84), (.02, .80)]], "s": [[(.34, .52), (.17, .6), (.02, .47), (.30, .2), (.17, 0), (0, .08)]],
    "a": [[(.36, .6), (.36, 0)], [(.36, .45), (.18, .6), (0, .3), (.18, 0), (.36, .15)]], "n": [[(0, .6), (0, 0)], [(0, .42), (.2, .6), (.34, .45), (.34, 0)]],
    "e": [[(0, .32), (.36, .34), (.2, .6), (0, .32), (.16, 0), (.36, .1)]], "t": [[(.14, .9), (.14, .06), (.3, 0)], [(0, .6), (.3, .6)]],
    "m": [[(0, .6), (0, 0)], [(0, .42), (.16, .6), (.28, .45), (.28, 0)], [(.28, .42), (.44, .6), (.56, .45), (.56, 0)]],
    "o": [[(.18, .6), (.03, .48), (0, .3), (.05, .1), (.18, 0), (.32, .1), (.36, .3), (.31, .5), (.18, .6)]],
    "O": [[(.28, 1), (.07, .82), (0, .5), (.08, .16), (.28, 0), (.49, .17), (.56, .5), (.48, .84), (.28, 1)]],
    "d": [[(.36, 1), (.36, 0)], [(.36, .45), (.18, .6), (0, .3), (.18, 0), (.36, .15)]], "r": [[(0, .6), (0, 0)], [(0, .38), (.14, .58), (.28, .56)]], "l": [[(0, 1), (0, 0)]],
    "K": [[(0, 1), (0, 0)], [(.5, 1), (0, .45), (.52, 0)]], "B": [[(0, 1), (0, 0), (.35, .02), (.48, .25), (.32, .5), (0, .52)], [(.32, .52), (.44, .76), (.3, .98), (0, 1)]],
    "S": [[(.46, .86), (.26, 1), (.04, .8), (.42, .3), (.22, 0), (0, .14)]], "u": [[(0, .6), (0, .15), (.16, 0), (.34, .16)], [(.34, .6), (.34, 0)]],
    "f": [[(.32, .96), (.18, 1), (.12, .85), (.12, 0)], [(0, .6), (.28, .6)]], "N": [[(0, 0), (0, 1), (.5, 0), (.5, 1)]],
    "p": [[(0, .6), (0, -.35)], [(0, .45), (.18, .6), (.36, .3), (.18, 0), (0, .15)]], "c": [[(.34, .5), (.18, .6), (0, .3), (.18, 0), (.34, .1)]],
    "h": [[(0, 1), (0, 0)], [(0, .42), (.2, .6), (.34, .45), (.34, 0)]], "C": [[(.5, .84), (.3, 1), (.06, .8), (0, .5), (.06, .2), (.3, 0), (.5, .16)]], ".": [[(0, .03), (.02, 0)]],
}
GLYPHES |= {
    "b": [[(0, 1), (0, 0)], [(0, .45), (.18, .6), (.36, .3), (.18, 0), (0, .15)]], "g": [[(.36, .6), (.36, -.16), (.20, -.35), (.02, -.26)], [(.36, .45), (.18, .6), (0, .3), (.18, 0), (.36, .15)]],
    "j": [[(.16, .6), (.16, -.2), (0, -.34)], [(.16, .84), (.18, .80)]], "k": [[(0, 1), (0, 0)], [(.32, .58), (0, .24), (.34, 0)]], "q": [[(.36, .6), (.36, -.35)], [(.36, .45), (.18, .6), (0, .3), (.18, 0), (.36, .15)]],
    "v": [[(0, .6), (.17, 0), (.34, .6)]], "w": [[(0, .6), (.12, 0), (.25, .45), (.38, 0), (.50, .6)]], "x": [[(0, .6), (.34, 0)], [(.34, .6), (0, 0)]], "y": [[(0, .6), (.17, .06)], [(.34, .6), (.06, -.35)]],
    "z": [[(0, .6), (.32, .6), (0, 0), (.34, 0)]],
    "A": [[(0, 0), (.27, 1), (.54, 0)], [(.10, .34), (.44, .34)]], "D": [[(0, 1), (0, 0), (.28, .04), (.50, .30), (.50, .70), (.28, .96), (0, 1)]], "E": [[(.44, 1), (0, 1), (0, 0), (.46, 0)], [(0, .52), (.36, .52)]],
    "F": [[(.44, 1), (0, 1), (0, 0)], [(0, .52), (.36, .52)]], "G": [[(.50, .84), (.30, 1), (.06, .8), (0, .5), (.06, .2), (.30, 0), (.52, .16), (.52, .44), (.32, .44)]], "H": [[(0, 1), (0, 0)], [(.48, 1), (.48, 0)], [(0, .52), (.48, .52)]],
    "I": [[(0, 1), (0, 0)]], "J": [[(.30, 1), (.30, .18), (.15, 0), (0, .16)]], "M": [[(0, 0), (.04, 1), (.32, .30), (.60, 1), (.64, 0)]], "P": [[(0, 0), (0, 1), (.32, .97), (.46, .75), (.32, .50), (0, .47)]],
    "Q": [[(.28, 1), (.07, .82), (0, .5), (.08, .16), (.28, 0), (.49, .17), (.56, .5), (.48, .84), (.28, 1)], [(.34, .24), (.58, -.06)]], "R": [[(0, 0), (0, 1), (.32, .97), (.46, .75), (.32, .52), (0, .48)], [(.20, .50), (.50, 0)]],
    "T": [[(0, 1), (.52, 1)], [(.26, 1), (.26, 0)]], "U": [[(0, 1), (0, .20), (.22, 0), (.46, .20), (.46, 1)]], "V": [[(0, 1), (.26, 0), (.52, 1)]], "W": [[(0, 1), (.18, 0), (.36, .7), (.54, 0), (.72, 1)]],
    "X": [[(0, 1), (.48, 0)], [(.48, 1), (0, 0)]], "Y": [[(0, 1), (.25, .5), (.50, 1)], [(.25, .5), (.25, 0)]], "Z": [[(0, 1), (.46, 1), (0, 0), (.48, 0)]],
    "0": [[(.20, 1), (.03, .75), (0, .4), (.18, 0), (.36, .25), (.38, .65), (.20, 1)]], "1": [[(0, .78), (.16, 1), (.16, 0)]], "2": [[(0, .78), (.18, 1), (.38, .78), (.30, .5), (0, 0), (.42, 0)]],
    "3": [[(0, .92), (.20, 1), (.36, .78), (.14, .54), (.38, .28), (.18, 0), (0, .10)]], "4": [[(.30, 0), (.30, 1), (0, .30), (.42, .30)]], "5": [[(.36, 1), (.04, 1), (.02, .56), (.24, .60), (.38, .30), (.20, 0), (0, .08)]],
    "6": [[(.32, .96), (.08, .62), (0, .25), (.18, 0), (.36, .22), (.22, .48), (.02, .34)]], "7": [[(0, 1), (.40, 1), (.14, 0)]], "8": [[(.20, .54), (.04, .76), (.20, 1), (.36, .76), (.02, .24), (.20, 0), (.38, .24), (.20, .54)]],
    "9": [[(.36, .70), (.18, .52), (.02, .76), (.18, 1), (.36, .76), (.28, .30), (.10, 0)]], "'": [[(.04, 1), (0, .78)]], ",": [[(.05, .05), (0, -.16)]], "-": [[(0, .32), (.24, .33)]], "!": [[(0, 1), (0, .28)], [(0, .03), (.02, 0)]],
    "?": [[(0, .84), (.18, 1), (.36, .78), (.16, .48), (.16, .26)], [(.16, .03), (.18, 0)]], "/": [[(0, -.08), (.30, 1.05)]],
}
for _lettre, _nue, _accent in (("à", "a", [(.10, .94), (.24, .76)]), ("é", "e", [(.14, .76), (.28, .94)]), ("è", "e", [(.10, .94), (.24, .76)]), ("ù", "u", [(.10, .94), (.24, .76)]),
                               ("ê", "e", [(.06, .76), (.18, .92), (.30, .76)]), ("ô", "o", [(.06, .76), (.18, .92), (.30, .76)]), ("â", "a", [(.06, .76), (.18, .92), (.30, .76)]), ("î", "i", [(-.10, .76), (0, .92), (.10, .76)]),
                               ("û", "u", [(.06, .76), (.18, .92), (.30, .76)]), ("ç", "c", [(.18, 0), (.22, -.10), (.10, -.18)])):
    GLYPHES[_lettre] = (GLYPHES[_nue][:1] if _nue == "i" else GLYPHES[_nue]) + [_accent]
GLYPHES["ï"] = GLYPHES["i"][:1] + [[(-.08, .84), (-.06, .80)], [(.08, .84), (.10, .80)]]


def ecrit(d: Trait, texte, x, y, corps, gras=0.0022, monte=0.0, tremble=0.0008, espace=0.17, vacille=0.03):
    """Écrit à main levée, sans police : chaque lettre est une suite de traits de lame ou de craie. Rend l'abscisse de fin."""
    for ch in texte:
        if ch == " ":
            x += 0.42 * corps
            continue
        larg = max((p[0] for g in GLYPHES[ch] for p in g), default=0)
        e, dy = corps * (1 + d.r.normal(0, vacille)), corps * d.r.normal(0, vacille)
        for g in GLYPHES[ch]:
            d.ligne([(x + p[0] * e, y - p[1] * e + dy - monte * x) for p in g], gras=gras, tremble=tremble)
        x += (larg + espace) * corps
    return x


def gravure(t: Toile, graine: int, lignes=(), prof=0.0016, gras=0.0022) -> Champs:
    """Mots taillés au couteau. `lignes` : (texte, x, y, hauteur, profondeur relative)."""
    rel, al = np.zeros_like(t.x), np.zeros_like(t.x)
    for i, (texte, x, y, corps, p) in enumerate(lignes):
        d = Trait(t, graine + i)
        ecrit(d, texte, x, y, corps, gras * (0.6 + 0.4 * p))
        m = cv2.GaussianBlur(d.masque, (0, 0), 0.00035 * t.densite) if t.densite > 1000 else d.masque
        rel, al = np.minimum(rel, -prof * p * m), np.maximum(al, m * min(1.0, 0.25 + 0.75 * p))
    leve = np.clip(flou(al, 0.0014 * t.densite) - al, 0, 1)      # la lame soulève un copeau de chaque côté
    co = mele(coul(0.030, 0.015, 0.008), coul(0.240, 0.150, 0.085), np.clip(2.2 * leve, 0, 1))
    return Champs(rel + 0.0005 * leve, co, np.full_like(rel, 0.85), 0.0, np.clip(al + 0.9 * leve, 0, 1), 1 - 0.6 * al)


def craie(t: Toile, graine: int, dessin=None) -> Champs:
    m = dessin(t)
    grain = lisse(t.fbm(0.0022, 2, 1) + 0.35 * t.fbm(0.03, 3, 2), -0.55, 0.25)
    al = np.clip(m * (0.35 + 0.65 * grain), 0, 1) * (0.82 + 0.18 * t.fbm(0.12, 2, 3))
    return Champs(0.00015 * al, np.zeros((*m.shape, 3), np.float32) + coul(0.62, 0.59, 0.53), np.full_like(m, 0.95), 0.0, 0.92 * al, None)


def marelle(t: Toile):
    """Sept cases, comptées en bâtons, avec une vague dans la dernière. Le galet est resté sur la quatrième."""
    d = Trait(t, 11)
    l, h = t.longueur, t.largeur
    c = 0.30 * h
    k = dict(gras=0.0060, tremble=0.0012)
    cases = [(0.02 * l + i * 0.137 * l, h / 2 - c / 2, 0.137 * l, c) for i in range(3)]
    x4 = 0.02 * l + 3 * 0.137 * l
    cases += [(x4, h / 2 - c, 0.137 * l, c), (x4, h / 2, 0.137 * l, c), (x4 + 0.137 * l, h / 2 - c / 2, 0.137 * l, c)]
    for i, (x, y, a, b) in enumerate(cases):
        d.ligne([(x, y), (x + a, y), (x + a, y + b), (x, y + b), (x, y)], **k)
        d.batons(x + (0.44 - 0.055 * min(i, 4)) * a, y + 0.24 * b, 0.52 * b, i + 1, gras=0.0026)
    x7 = x4 + 2 * 0.137 * l
    d.courbe(lambda a: (x7 + 0.30 * l * math.sin(a), h / 2 - 0.44 * h * math.cos(a)), 0, math.pi, **k)
    d.ligne([(x7, 0.06 * h), (x7, 0.94 * h)], **k)
    d.vagues(x7 + 0.12 * l, h / 2 - 0.05 * h, 0.14 * l, 3, gras=0.0046)
    return d.masque


def pas_touche(t: Toile):
    """Deux mains d'enfant : l'une a écrit « pas », l'autre « touche »."""
    d = Trait(t, 23)
    ecrit(d, "pas", 0.012, 0.052, 0.040, 0.0040, 0.05, 0.0014, vacille=0.10)
    ecrit(d, "touche", 0.090, 0.056, 0.030, 0.0030, -0.06, 0.0010, vacille=0.05)
    return d.masque
