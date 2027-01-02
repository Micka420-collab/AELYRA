"""Mercerie d'Oréa : points de couture, galons, franges, boutons et cordons dessinés fil par fil.

Une seule planche pour tous les habitants. Un point de 4 mm n'a que deux pixels dans la texture d'un
vêtement ; ici il en a seize, et la planche ne coûte qu'une fois sa mémoire, quel que soit le monde sur le quai.
Repère : centimètres, u vers la droite, v vers le bas. Une bande se répète sans couture dans sa longueur.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

PX = 40                                     # pixels par centimètre
T = 2048
LONG = T / PX                               # longueur d'une bande : 51,2 cm
S = 3                                       # dessin trois fois plus fin, puis réduit
MARGE = 8

# hauteurs des bandes (cm), de haut en bas de la planche
HAUTEURS = {"avant": .5, "sellier": .6, "surjet": .9, "croix": .8, "chainette": .6, "feston": 1.0, "vague": 3.0, "galon": 2.0, "cordon": 1.0,
            "laniere": .8, "frange": 6.5, "effiloche": 1.4, "ruban": 1.6, "dentelle": 2.6, "perles": .9, "mesure": 1.5}
MATIERES = ("laiton", "fer", "os", "bois", "corne", "cuir", "ambre", "nacre")          # carrés de 6,4 cm
CASES = {"bouton_os": (2.0, 2.0), "bouton_bois": (2.0, 2.0), "bouton_corne": (2.0, 2.0), "bouton_laiton": (2.0, 2.0), "noeud_cuir": (2.0, 2.0),
         "oeillet_fil": (1.2, 1.2), "oeillet_laiton": (1.2, 1.2), "trou": (.8, .8), "boutonniere": (2.4, 1.0), "croisillon": (2.4, 2.4),
         "reprise0": (4.0, 4.0), "reprise1": (4.0, 4.0), "reprise2": (4.0, 4.0), "bouts0": (3.0, 3.0), "bouts1": (3.0, 3.0), "bouts2": (3.0, 3.0),
         "cire0": (2.0, 3.0), "cire1": (2.0, 3.0), "ecailles0": (3.0, 3.0), "ecailles1": (3.0, 3.0),
         "insigne": (4.4, 4.4), "etiquette": (3.0, 4.4), "plume": (13.0, 2.4), "feuille": (3.2, 1.6), "fleur": (2.4, 2.4), "epi": (6.0, 1.6), "cadran": (4.0, 4.0), "patte_cuir": (3.2, 2.2)}


@dataclass(frozen=True)
class Cadre:
    """Rectangle de la planche, en pixels."""
    x: float
    y: float
    l: float
    h: float

    def uv(self, a, b):
        """(a, b) de 0 à 1 dans le cadre, b vers le bas → coordonnées de texture, v vers le haut."""
        return np.column_stack([(self.x + np.asarray(a, float) * self.l) / T, 1 - (self.y + np.asarray(b, float) * self.h) / T])


def plan() -> dict[str, Cadre]:
    """Où se trouve chaque dessin."""
    r, y = {}, MARGE
    for n, h in HAUTEURS.items():
        r[n] = Cadre(0, y, T, h * PX)
        y += int(round(h * PX)) + MARGE
    for k, n in enumerate(MATIERES):
        r[n] = Cadre(k * 256, y, 256, 256)
    y += 256 + MARGE
    x, rang = MARGE, 0
    for n, (l, h) in sorted(CASES.items(), key=lambda c: -c[1][1]):
        l, h = int(round(l * PX)), int(round(h * PX))
        if x + l + MARGE > T:
            x, y, rang = MARGE, y + rang + MARGE, 0
        r[n] = Cadre(x, y, l, h)
        x, rang = x + l + MARGE, max(rang, h)
    if y + rang > T:
        raise ValueError("la planche déborde")
    return r


class Dessin:
    """Un petit tableau : hauteur (cm), couleur, couverture, rugosité, métal."""

    def __init__(self, l, h, boucle=False, graine=0):
        self.l, self.e, self.boucle = l, PX * S, boucle
        self.W, self.H_ = int(round(l * self.e)), int(round(h * self.e))
        f = (self.H_, self.W)
        self.z, self.c = np.full(f, -9.0, np.float32), np.zeros((*f, 3), np.float32)
        self.r, self.m = np.full(f, .8, np.float32), np.zeros(f, np.float32)
        self.g = np.random.default_rng(graine)

    def _fenetre(self, x0, y0, x1, y1):
        i0, i1 = max(int(y0 * self.e), 0), min(int(y1 * self.e) + 2, self.H_)
        j0, j1 = int(np.floor(x0 * self.e)), int(x1 * self.e) + 2
        if not self.boucle:
            j0, j1 = max(j0, 0), min(j1, self.W)
        if i1 <= i0 or j1 <= j0:
            return None
        j = np.arange(j0, j1)
        y, x = np.meshgrid((np.arange(i0, i1) + .5) / self.e, (j + .5) / self.e, indexing="ij")
        return slice(i0, i1), np.mod(j, self.W), x, y

    def pose(self, f, z, ici, coul, rug=.8, met=0.0):
        """Peint là où `ici` est vrai et plus haut que ce qui est déjà dessiné."""
        i, j, *_ = f
        vu = ici & (z > self.z[i, j])
        for a, v in ((self.z, z), (self.r, rug), (self.m, met)):
            b = a[i, j]
            b[vu] = np.broadcast_to(v, vu.shape)[vu]
            a[i, j] = b
        b = self.c[i, j]
        b[vu] = np.broadcast_to(coul, (*vu.shape, 3))[vu]
        self.c[i, j] = b

    def fil(self, a, b, r, ton=.85, h0=0.0, bout=.6, tors=1.0, r2=None, rug=.78):
        """Un brin tordu de a vers b : rond en coupe, enfoncé à ses deux bouts."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        R = max(r, r2 or r) * 1.05
        f = self._fenetre(min(a[0], b[0]) - R, min(a[1], b[1]) - R, max(a[0], b[0]) + R, max(a[1], b[1]) + R)
        if f is None:
            return
        _, _, x, y = f
        d = b - a
        L = float(np.hypot(*d)) + 1e-9
        d = d / L
        t, q = (x - a[0]) * d[0] + (y - a[1]) * d[1], (x - a[0]) * d[1] - (y - a[1]) * d[0]
        rr = r if r2 is None else r + (r2 - r) * np.clip(t / L, 0, 1)
        loin = np.hypot(q, np.maximum(0, np.maximum(-t, t - L))) / rr
        rond = np.sqrt(np.clip(1 - loin ** 2, 0, 1))
        s = np.sin(2 * np.pi * (t / (3.4 * r) + .5 * q / rr)) * tors
        creux = np.clip(np.minimum(t, L - t) / (2.2 * r), 0, 1) ** .5 if bout else 1.0
        z = h0 + rr * rond * (1 + .16 * s) - bout * r * (1 - creux)
        k = ton * (.62 + .38 * rond) * (1 + .20 * s) * self.g.uniform(.93, 1.07)
        self.pose(f, z, loin < 1, k[..., None] * np.ones(3), rug)

    def trait(self, pts, r, **k):
        """Un brin qui suit une ligne brisée."""
        pts = np.asarray(pts, float)
        for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            self.fil(a, b, r, bout=0, **k)

    def disque(self, c, r, z, coul, rug=.8, met=0.0):
        f = self._fenetre(c[0] - r, c[1] - r, c[0] + r, c[1] + r)
        d = np.hypot(f[2] - c[0], f[3] - c[1])
        self.pose(f, np.broadcast_to(z, d.shape) if np.isscalar(z) else z(d, f[2], f[3]), d < r, coul if not callable(coul) else coul(d, f[2], f[3]), rug if not callable(rug) else rug(d, f[2], f[3]), met)

    def plein(self, z, coul, rug, met=0.0):
        self.z[:], self.c[:], self.r[:], self.m[:] = z, coul, rug, met

    def fini(self):
        """Réduit, et rend (couleur, couverture, normale DirectX, occlusion, rugosité, métal)."""
        a = (self.z > -5).astype(np.float32)
        z = np.where(a > 0, self.z, 0)
        mode = ("nearest", "wrap") if self.boucle else "nearest"
        den = gaussian_filter(a, S * 2.0, mode=mode) + 1e-4
        bas = np.where(a > 0, z, gaussian_filter(z * a, S * 2.0, mode=mode) / den * .6)
        lisse = gaussian_filter(bas, S * .45, mode=mode)
        gx = (np.roll(lisse, -1, 1) - np.roll(lisse, 1, 1)) * .5 * self.e
        if not self.boucle:
            gx[:, 0] = gx[:, -1] = 0
        gy = np.gradient(lisse, axis=0) * self.e
        n = np.dstack([-gx, -gy, np.ones_like(gx)])              # DirectX : le vert descend avec les lignes
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        o = np.clip(1 - np.clip(gaussian_filter(bas, S * 3.0, mode=mode) - bas, 0, 1) * 9, .35, 1)
        H, W = self.H_ // S, self.W // S
        red = lambda x: cv2.resize(x[:H * S, :W * S].astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)
        al = red(a)
        coul = red(self.c * a[..., None]) / np.maximum(al, 1e-3)[..., None]
        m = (al > .02).astype(np.float32)
        for _ in range(6):                                       # la couleur déborde sous le bord, pour que les petites mips ne noircissent pas
            d = cv2.blur(m, (3, 3))
            neuf = (m < .5) & (d > 1e-3)
            coul[neuf] = (cv2.blur(coul * m[..., None], (3, 3))[neuf] / d[neuf][:, None])
            m = np.maximum(m, neuf.astype(np.float32))
        nn = red(n)
        return coul, al, nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6), red(o), red(self.r), red(self.m)


def _nuage(g, forme, s, boucle=False):
    """Bruit lisse. `boucle` : vrai pour une bande qui se répète en longueur, "wrap" pour un carré sans bord."""
    b = gaussian_filter(g.normal(size=forme), s, mode=boucle if isinstance(boucle, str) else ("nearest", "wrap") if boucle else "nearest")
    return b / (b.std() + 1e-9)


# ---- les bandes ---------------------------------------------------------------------------------------------------
def bande(nom: str) -> Dessin:
    h = HAUTEURS[nom]
    d = Dessin(LONG, h, True, 100 + list(HAUTEURS).index(nom))
    g, m = d.g, h / 2
    n = lambda p: int(round(LONG / p))
    if nom == "avant":                                           # point avant : un brin sur deux passe dessous
        k = n(.62)
        for i in range(k):
            x, a = LONG * (i + .5) / k, g.normal(0, .05)
            l = .19 + g.normal(0, .018)
            d.fil((x - l, m - l * a), (x + l, m + l * a), .052, .9)
    elif nom == "sellier":                                       # fil poissé, deux aiguilles, trous visibles
        k = n(.50)
        for i in range(k):
            x = LONG * (i + .5) / k
            d.disque((x - .25, m - .05), .075, -.06, (.02, .016, .012), .9)
            d.fil((x - .225, m - .045 + g.normal(0, .01)), (x + .215, m + .045 + g.normal(0, .01)), .068, .86, rug=.5)
    elif nom == "surjet":
        k = n(.42)
        for i in range(k):
            x = LONG * (i + .5) / k + g.normal(0, .02)
            d.fil((x - .13, .10 + g.normal(0, .03)), (x + .13, h - .10 + g.normal(0, .03)), .05, .88)
    elif nom == "croix":
        k = n(.80)
        for i in range(k):
            x, q = LONG * (i + .5) / k, .30
            d.fil((x - q, m - q), (x + q, m + q), .055, .84)
            d.fil((x - q, m + q), (x + q, m - q), .055, .92, h0=.045)
    elif nom == "chainette":
        k = n(.44)
        for i in range(k):
            x = LONG * i / k
            for s in (-1, 1):
                t = np.linspace(0, 1, 7)
                d.trait(np.column_stack([x + .50 * t, m + s * .115 * np.sin(np.pi * t) ** .7]), .042, ton=.86, h0=.02 * (i % 2))
    elif nom == "feston":
        k = n(.55)
        for i in range(k):
            x = LONG * i / k
            d.fil((x, h - .09), (x + LONG / k, h - .09), .05, .9, bout=0)
            d.fil((x + .02, h - .09), (x + .05 + g.normal(0, .02), .12 + g.normal(0, .04)), .048, .84)
    elif nom == "vague":                                         # la vague d'Oréa au passé plat, deux chaînettes, un point par creux
        per = LONG / 16
        y = lambda x: m - .62 * np.sin(2 * np.pi * x / per)
        for i in range(n(.062)):
            x = .062 * i * LONG / (.062 * n(.062))
            p = -.62 * 2 * np.pi / per * np.cos(2 * np.pi * x / per)
            nx, ny = -p / np.hypot(1, p), 1 / np.hypot(1, p)
            l = .165 + g.normal(0, .006)
            d.fil((x - nx * l, y(x) - ny * l), (x + nx * l + .03, y(x) + ny * l), .036, .92, tors=.45, rug=.55)
        for i in range(16):
            for sg, x0 in ((1, .75), (-1, .25)):
                c = np.array([(i + x0) * per, m - sg * .30])
                for q in np.linspace(-.14, .14, 9):
                    l = np.sqrt(max(.16 ** 2 - q * q, 0))
                    d.fil((c[0] + q, c[1] - l), (c[0] + q + .01, c[1] + l), .024, .92, tors=.4, rug=.55)
        for yy in (.20, h - .20):
            for i in range(n(.40)):
                x = LONG * i / n(.40)
                for s in (-1, 1):
                    t = np.linspace(0, 1, 6)
                    d.trait(np.column_stack([x + .46 * t, yy + s * .085 * np.sin(np.pi * t) ** .7]), .036, ton=.80, h0=.015 * (i % 2))
    elif nom == "galon":                                         # tissé aux plaquettes : chaque case est un brin penché
        d.plein(-.03, .30, .9)
        R, K = 18, n(.24)
        for j in range(R):
            for i in range(K):
                x, yy = LONG * (i + .5 * (j % 2)) / K, h * (j + .5) / R
                u = np.mod(x, LONG / 16) / (LONG / 16) * 2 - 1
                lo = abs(u) * 6.5 + abs(j - 8.5)
                clair = (1.5 < j < 15.5) and (lo < 4.2 or 6.4 < lo < 7.6)
                ton = .95 if clair else (.34 if 1.5 < j < 15.5 else .62)
                s = -1 if j % 2 else 1
                d.fil((x - .115, yy - s * .022), (x + .115, yy + s * .022), .060, ton, tors=.35, rug=.72)
    elif nom == "cordon":                                        # trois torons, se répète aussi en hauteur
        u, v = np.meshgrid((np.arange(d.W) + .5) / d.W, (np.arange(d.H_) + .5) / d.H_)
        a = np.mod(u * n(.9) + v * 1.0, 1.0) * 3 % 1.0
        z = .11 * np.sqrt(np.clip(1 - (2 * a - 1) ** 2, 0, 1))
        fi = np.sin(2 * np.pi * (a * 6 + u * n(.30)))
        ton = (.45 + .5 * np.sqrt(np.clip(1 - (2 * a - 1) ** 2, 0, 1))) * (1 + .13 * fi) * (1 + .05 * _nuage(g, u.shape, 6, True))
        d.plein((z + .008 * fi).astype(np.float32), ton[..., None].astype(np.float32), .82)
    elif nom == "laniere":
        u, v = np.meshgrid((np.arange(d.W) + .5) / d.e, (np.arange(d.H_) + .5) / d.H_)
        b1, b2 = _nuage(g, u.shape, 3.0, True), _nuage(g, u.shape, 22, True)
        z = .07 * np.clip(1 - (2 * v - 1) ** 2, 0, 1) ** .5 + .006 * b1
        d.plein(z.astype(np.float32), np.clip(.62 + .10 * b2 + .05 * b1 + .18 * (np.abs(2 * v - 1) > .8), .2, 1)[..., None].astype(np.float32), .55)
    elif nom == "frange":                                        # brins retors, noués par deux, bouts ouverts
        k = n(.58)
        for i in range(k):
            x, l = LONG * (i + .5) / k, h - .35 - abs(g.normal(0, .45))
            dx = np.cumsum(np.r_[0, g.normal(0, .035, 7)])
            t = np.r_[0, .95, np.linspace(1.15, l - .5, 6)]
            for s in (-1, 1):
                d.trait(np.column_stack([x + s * np.interp(t, [0, .95, 1.15, l], [.13, .02, .035, .045]) + dx, t]), .060, ton=.80 + .06 * s, rug=.9)
            d.disque((x + dx[1], 1.0), .15, lambda q, a, b: .10 + np.sqrt(np.clip(.15 ** 2 - q * q, 0, 1)), lambda q, a, b: (.55 + 2.2 * np.sqrt(np.clip(.15 ** 2 - q * q, 0, 1)) + .08 * np.sin(40 * (a + b)))[..., None] * np.ones(3), .9)
            for _ in range(7):
                a = np.array([x + dx[-1] + g.normal(0, .03), l - .55])
                d.fil(a, a + [g.normal(0, .10), g.uniform(.35, .62)], .022, .84, bout=0, r2=.012, rug=.95)
        d.trait([(0, .05), (LONG, .05)], .05, ton=.7)
    elif nom == "effiloche":                                     # bord usé : la trame s'en va, la chaîne reste
        for i in range(n(.075)):
            x, l = .075 * i, float(np.clip(abs(g.normal(.35, .28)), .08, h - .1))
            p = np.column_stack([x + np.cumsum(np.r_[0, g.normal(0, .035, 4)]), np.linspace(0, l, 5)])
            d.trait(p, .021, ton=.82, tors=.5, rug=.95)
        for y_ in (.03, .09):
            d.trait(np.column_stack([np.linspace(0, LONG, 200), y_ + .012 * g.normal(size=200)]), .024, ton=.78, tors=.5)
    elif nom == "ruban":                                         # gros-grain
        u, v = np.meshgrid((np.arange(d.W) + .5) / d.W, (np.arange(d.H_) + .5) / d.H_)
        c = np.abs(np.sin(np.pi * u * n(.085)))
        b = np.clip((np.abs(2 * v - 1) - .9) / .05, 0, 1)
        d.plein((.022 * c + .018 * b).astype(np.float32), ((.58 + .34 * c) * (1 - .12 * b) * (1 + .05 * _nuage(g, u.shape, 8, True)))[..., None].astype(np.float32), .6)
    elif nom == "dentelle":                                      # au fuseau : arcs, barrettes et picots
        k = 32
        p = LONG / k
        for i in range(k):
            x = (i + .5) * p
            for r, e in ((.74, .034), (.66, .026), (.40, .030)):
                t = np.linspace(0, np.pi, 15)
                d.trait(np.column_stack([x + r * np.cos(t), .55 + r * 1.9 * np.sin(t)]), e, ton=.9, tors=.5)
            for t in np.linspace(.25, np.pi - .25, 7):
                d.fil((x + .40 * np.cos(t), .55 + .76 * np.sin(t)), (x + .66 * np.cos(t), .55 + 1.25 * np.sin(t)), .022, .88, tors=.5)
                d.disque((x + .78 * np.cos(t), .57 + 1.48 * np.sin(t)), .05, .05, (.9, .9, .9))
            for t in np.linspace(0, 2 * np.pi, 7)[:-1]:          # une fleur par arc
                d.fil((x, .88), (x + .24 * np.cos(t), .88 + .24 * np.sin(t)), .045, .9, tors=.4, r2=.03)
        for y_ in (.10, .22, .46):
            d.trait([(0, y_), (LONG, y_)], .035, ton=.88)
        for i in range(n(.20)):
            x = LONG * i / n(.20)
            d.fil((x, .10), (x + .10, .46), .020, .86, tors=.4, bout=0)
    elif nom == "mesure":                                        # le ruban des tailleurs : un trait par pouce de main, un grand tous les cinq
        y, x = np.mgrid[0:d.H_, 0:d.W] / d.e
        trame = np.sin(2 * np.pi * x / (LONG / n(.10)))
        u = np.mod(x / (LONG / 20), 1.0) * 5
        petit = np.clip((.045 - np.abs(np.mod(u + .5, 1) - .5) * LONG / 100) / .03, 0, 1) * (y < h * .48)
        grand = np.clip((.06 - np.abs(np.mod(u / 5 + .5, 1) - .5) * LONG / 20) / .03, 0, 1) * (y < h * .80)
        t = np.maximum(petit, grand) * (y > .1)
        bord = np.minimum(y, h - y)
        ton = (.82 + .05 * trame + .04 * _nuage(g, x.shape, 18, True)) * (1 - .25 * np.exp(-((bord - .13) / .03) ** 2))
        d.plein((.03 + .006 * trame - .012 * np.exp(-((bord - .13) / .04) ** 2)).astype(np.float32), (ton[..., None] * (1 - .86 * t[..., None] * np.array([.8, .95, 1.0]))).astype(np.float32), .8)
    elif nom == "perles":                                        # enfilées serré, une petite sur quatre
        x, i = 0.0, 0
        pas = [(.86, .42)] * 3 + [(.52, .25)]                    # (longueur, rayon)
        ech = LONG / (16 * sum(p for p, _ in pas))
        d.fil((0, m), (LONG, m), .05, .5, bout=0, tors=.5)
        for _ in range(16):
            for p, r in pas:
                c, r = (x + .5 * p * ech, m), r * ech
                ton = .84 + g.normal(0, .05)
                d.disque(c, r, lambda q, a, b, r=r: np.sqrt(np.clip(r * r - q * q, 0, 1)) * .9 - .10 * np.exp(-((a - c[0]) ** 2 + (b - c[1]) ** 2) / .002),
                         lambda q, a, b, r=r, ton=ton: (ton * (1 - .45 * (q / r) ** 6))[..., None] * np.ones(3), .30)
                x += p * ech
    else:
        raise KeyError(nom)
    return d


# ---- les matières dures ---------------------------------------------------------------------------------------------
def matiere(nom: str, l=6.4, h=None) -> Dessin:
    d = Dessin(l, h or l, False, 300 + MATIERES.index(nom))
    g, f = d.g, (d.H_, d.W)
    y, x = np.mgrid[0:f[0], 0:f[1]] / d.e
    a, b, c = (_nuage(g, f, k, "wrap") for k in (2.0, 9, 40))
    rayures = np.zeros(f, np.float32)
    if nom in ("laiton", "fer"):
        for _ in range(260):
            p, t, k = g.uniform(0, l, 2), g.uniform(0, np.pi), g.uniform(.2, 1.6)
            q = np.round((np.stack([p, p + k * np.array([np.cos(t), np.sin(t)])]) * d.e)).astype(int)
            cv2.line(rayures, tuple(q[0].tolist()), tuple(q[1].tolist()), float(g.uniform(.3, 1)), 1, cv2.LINE_AA)
        coups = np.clip(_nuage(g, f, 14, "wrap"), -1, 1)
        base = np.array([.60, .42, .18] if nom == "laiton" else [.34, .33, .32])
        terni = np.clip(.5 + .5 * c + .25 * b, 0, 1)[..., None]
        col = base * (1 - .45 * terni) + (np.array([.16, .13, .07]) if nom == "laiton" else np.array([.17, .10, .06])) * .45 * terni
        d.plein((.010 * coups + .0016 * a - .004 * rayures).astype(np.float32), (col * (1 + .25 * rayures[..., None])).astype(np.float32), np.clip(.30 + .16 * terni[..., 0] - .10 * rayures + .03 * a, .12, .8).astype(np.float32), 1.0)
    elif nom == "os":
        fib = _nuage(g, (f[0], f[1] // 12 + 2), 1.2)
        fib = cv2.resize(fib.astype(np.float32), (f[1], f[0]), interpolation=cv2.INTER_LINEAR)
        pores = np.clip(a - 2.1, 0, 1)
        col = np.array([.66, .56, .38]) * (1 + .07 * c + .05 * fib)[..., None] * (1 - .55 * pores)[..., None]
        d.plein((.0022 * fib - .012 * pores).astype(np.float32), col.astype(np.float32), np.clip(.42 + .06 * b, .2, .8).astype(np.float32))
    elif nom == "bois":
        v = y * 7 + .5 * c + .22 * np.sin(x * .9 + 3 * c)
        vei = .5 + .5 * np.sin(2 * np.pi * v)
        fib = cv2.resize(_nuage(g, (f[0], f[1] // 20 + 2), .9).astype(np.float32), (f[1], f[0]), interpolation=cv2.INTER_LINEAR)
        col = np.array([.25, .135, .062]) * (1 + .38 * (vei - .5) + .14 * fib + .05 * b)[..., None]
        d.plein((.004 * vei + .0035 * fib).astype(np.float32), col.astype(np.float32), np.clip(.58 - .10 * vei + .04 * b, .2, .9).astype(np.float32))
    elif nom == "corne":
        v = .5 + .5 * np.sin(2 * np.pi * (y * 1.1 + .55 * c + .15 * b))
        col = np.array([.055, .040, .030]) * (1 - v)[..., None] + np.array([.40, .27, .13]) * (v ** 2.2)[..., None]
        d.plein((.0015 * b).astype(np.float32), col.astype(np.float32), np.clip(.28 + .05 * b, .1, .6).astype(np.float32))
    elif nom == "cuir":
        col = np.array([.62, .60, .58]) * (1 + .10 * b + .08 * c)[..., None]
        d.plein((.008 * b + .004 * a).astype(np.float32), col.astype(np.float32), np.clip(.56 + .06 * b, .3, .9).astype(np.float32))
    elif nom == "ambre":
        col = np.array([.62, .25, .035]) * (1 + .22 * c + .12 * b)[..., None]
        d.plein((.0015 * c).astype(np.float32), np.clip(col, 0, 1).astype(np.float32), .14)
    else:                                                        # nacre
        w = x * 1.3 + y * .7 + .7 * c
        col = np.stack([.62 + .10 * np.sin(2 * np.pi * (w + k)) for k in (0, .33, .66)], -1)
        d.plein((.002 * b).astype(np.float32), col.astype(np.float32), .22)
    return d


def _bouton(nom) -> Dessin:
    """Face d'un bouton, vue de dessus : elle se pose telle quelle sur le dôme modelé."""
    m = {"bouton_os": "os", "bouton_bois": "bois", "bouton_corne": "corne", "bouton_laiton": "laiton", "noeud_cuir": "cuir"}[nom]
    d = matiere(m, 2.0)
    y, x = np.mgrid[0:d.H_, 0:d.W] / d.e - 1.0
    r, a = np.hypot(x, y), np.arctan2(y, x)
    if nom == "noeud_cuir":                                      # lanière nouée en boule
        k = np.abs(np.sin(3 * a + 5.5 * r))
        d.z = (.10 * k ** .6 + .02 * d.z).astype(np.float32)
        d.c *= (.45 + .6 * k ** .5)[..., None].astype(np.float32)
        return d
    bord = np.exp(-((r - .80) / .07) ** 2)
    d.z += (.045 * bord - .03 * np.exp(-((r - .62) / .05) ** 2)).astype(np.float32)
    d.c *= (1 - .35 * np.exp(-((r - .66) / .05) ** 2) + .12 * bord)[..., None].astype(np.float32)
    if nom == "bouton_laiton":                                   # la vague d'Oréa, frappée au coin
        o = np.exp(-((y + .16 * np.sin(x * 9.0)) / .055) ** 2) * (r < .6) + np.exp(-((r - .50) / .03) ** 2)
        d.z += (.05 * np.clip(o, 0, 1)).astype(np.float32)
        d.c *= (.72 + .5 * np.clip(o, 0, 1))[..., None].astype(np.float32)
        return d
    trous = [(.24 * sx, .24 * sy) for sx in (-1, 1) for sy in (-1, 1)] if nom != "bouton_bois" else [(-.26, 0), (.26, 0)]
    for tx, ty in trous:
        q = np.hypot(x - tx, y - ty)
        d.z -= (.16 * np.clip((.115 - q) / .03, 0, 1)).astype(np.float32)
        d.c *= (1 - .88 * np.clip((.12 - q) / .03, 0, 1))[..., None].astype(np.float32)
    for (ax, ay), (bx, by) in ([(trous[0], trous[3]), (trous[1], trous[2])] if len(trous) == 4 else [(trous[0], trous[1])] * 2):
        for s in (-.035, .035):
            d.fil((ax + 1 + s, ay + 1 + s), (bx + 1 + s, by + 1 - s), .040, .80, h0=.05)
    return d


def case(nom: str) -> Dessin:
    if nom.startswith("bouton_") or nom == "noeud_cuir":
        return _bouton(nom)
    l, h = CASES[nom]
    d = Dessin(l, h, False, 500 + list(CASES).index(nom))
    g, c = d.g, np.array([l / 2, h / 2])
    if nom == "oeillet_fil":
        d.disque(c, .22, -.08, (.015, .013, .012), .95)
        for a in np.linspace(0, 2 * np.pi, 27)[:-1]:
            e = np.array([np.cos(a), np.sin(a)])
            d.fil(c + e * .20, c + e * (.50 + g.normal(0, .02)), .052, .88, tors=.6)
    elif nom == "oeillet_laiton":
        d.disque(c, .56, lambda q, x, y: .09 * np.sqrt(np.clip(1 - ((q - .37) / .19) ** 2, 0, 1)), (.56, .39, .17), .34, 1.0)
        d.disque(c, .20, 1.0, (.012, .010, .009), .95)
        d.z[d.z > .9] = -.05
    elif nom == "trou":
        d.disque(c, .30, lambda q, x, y: .02 * (q > .2), lambda q, x, y: (.03 + .25 * np.clip((q - .17) / .1, 0, 1))[..., None] * np.array([1, .8, .6]), .8)
    elif nom == "boutonniere":
        d.fil((.35, h / 2), (l - .35, h / 2), .05, .03, h0=-.1, bout=0, tors=0)
        for s in (-1, 1):
            for x in np.linspace(.32, l - .32, 27):
                d.fil((x, h / 2 + s * .045), (x + g.normal(0, .01), h / 2 + s * .25), .040, .88, tors=.5)
        for x, s in ((.30, -1), (l - .30, 1)):
            for y_ in np.linspace(-.22, .22, 8):
                d.fil((x, h / 2 + y_), (x + s * .17, h / 2 + y_), .036, .90, tors=.5, h0=.03)
    elif nom == "croisillon":                                    # bout de bretelle cousu en carré, croix au milieu
        q = l / 2 - .22
        A = [c + [-q, -q], c + [q, -q], c + [q, q], c + [-q, q]]
        for a, b in [(A[i], A[(i + 1) % 4]) for i in range(4)] + [(A[0], A[2]), (A[1], A[3])]:
            k = int(round(np.linalg.norm(b - a) / .36))
            for i in range(k):
                d.fil(a + (b - a) * (i + .14) / k, a + (b - a) * (i + .86) / k, .050, .88, h0=.01 * (i % 2))
    elif nom.startswith("reprise"):                              # trou raccommodé : une trame refaite à l'aiguille
        a, p = l / 2 - .55, .155
        t = np.arange(-a, a + .01, p)
        dist = lambda v: a * (1 - .18 * abs(v / a) ** 3) + g.normal(0, .07)
        for i, v in enumerate(t):
            e = dist(v)
            d.trait([c + [v, -e], c + [v + g.normal(0, .02), 0], c + [v, e]], .058, ton=.74, h0=0)
        for j, v in enumerate(t):
            e, n_ = dist(v), 2 * len(t)
            x = np.linspace(-e, e, n_)
            sens = np.sin(np.pi * (x / p) + np.pi * (j % 2))
            for x0, x1, s in zip(x[:-1], x[1:], .5 * (sens[:-1] + sens[1:])):
                d.fil(c + [x0, v], c + [x1, v], .058, .92, h0=.045 * s, bout=0, tors=.5)
    elif nom.startswith("bouts"):                                # fils qui dépassent
        for _ in range(3 + int(nom[-1])):
            p, t, k = c + g.normal(0, .25, 2), g.uniform(0, 6.3), g.normal(0, 1.5)
            L = [p]
            for _ in range(int(g.uniform(26, 44))):
                k = .90 * k + g.normal(0, 1.1)                   # la courbure change doucement : le fil se tortille
                t += .05 * k
                L.append(np.clip(L[-1] + .05 * np.array([np.cos(t), np.sin(t)]), .06, l - .06))
            d.trait(L, .022, ton=.86, tors=.6, rug=.9)
    elif nom.startswith("cire"):                                 # gouttes figées
        for _ in range(4):
            x, y0, y1, r = g.uniform(.4, l - .4), g.uniform(.3, .9), g.uniform(1.2, h - .5), g.uniform(.08, .15)
            for t in np.linspace(0, 1, 26):
                q = r * (.75 + .7 * t ** 3)
                d.disque((x + .05 * np.sin(4 * t), y0 + (y1 - y0) * t), q, lambda e, a, b, q=q: .8 * np.sqrt(np.clip(q * q - e * e, 0, 1)), (.74, .66, .50), .30)
    elif nom.startswith("ecailles"):                             # elles collent par paquets, l'une sur l'autre
        for _ in range(7):
            o, t0 = g.uniform(.5, l - .5, 2), g.uniform(0, 6.3)
            for _ in range(g.integers(1, 5)):
                p, r, t = o + g.normal(0, .16, 2), g.uniform(.10, .18), t0 + g.normal(0, .5)
                p = np.clip(p, r + .05, l - r - .05)
                gris = np.array([.47, .50, .51]) * g.uniform(.75, 1.1) + .035 * np.sin(np.array([0, 2.1, 4.2]) + g.uniform(0, 6.3))
                pente = g.uniform(.02, .08) * np.array([np.cos(t), np.sin(t)])
                d.disque(p, r, lambda e, a, b: .03 + (a - p[0]) * pente[0] * 3 + (b - p[1]) * pente[1] * 3 + .005 * np.sin(70 * e), lambda e, a, b: gris * (.82 + .18 * np.sin(70 * e))[..., None], .18, .25)
    elif nom == "insigne":                                       # la garde du seuil : une arche, sa lanterne, et la vague d'Oréa dessous
        m = matiere("laiton", 4.4)
        d.z, d.c, d.r, d.m = m.z, m.c, m.r, m.m
        y, x = np.mgrid[0:d.H_, 0:d.W] / d.e - 2.2
        r, a = np.hypot(x, y), np.arctan2(y, x)
        rond = lambda q, e: np.sqrt(np.clip(1 - (q / e) ** 2, 0, 1))
        o = np.exp(-((r - 1.92) / .11) ** 2) * (.72 + .28 * np.sin(30 * a + 9 * r)) + .55 * np.exp(-((r - 1.62) / .035) ** 2)
        pied = .86
        voute = np.where(y < -.18, np.abs(np.hypot(x, y + .18) - .80), np.where(y < pied, np.abs(np.abs(x) - .80), 9.0))
        joint = 1 - .55 * np.exp(-((np.mod(np.where(y < -.18, np.arctan2(y + .18, x) * .80, y), .30) - .15) / .022) ** 2)
        o = np.maximum(o, rond(voute, .17) * joint)              # les claveaux
        o = np.maximum(o, .9 * np.exp(-((np.abs(x) - .80) / .26) ** 8) * np.exp(-((y - pied) / .075) ** 4))
        o = np.maximum(o, .6 * np.exp(-(x / .03) ** 2) * (y > -.80) * (y < -.30))
        o = np.maximum(o, rond(np.hypot(x / .19, (y + .06) / .26), 1.0) * (.75 + .25 * np.cos(x * 34)))
        o = np.maximum(o, .85 * np.exp(-((y - 1.20 - .10 * np.sin(x * 6.3)) / .070) ** 2) * np.clip((1.45 - r) * 8, 0, 1))
        d.z = np.where(r < 2.1, d.z + .11 * o, -9.0).astype(np.float32)
        d.c *= (.50 + .72 * np.clip(o, 0, 1))[..., None].astype(np.float32)
        d.r += (.14 * (1 - np.clip(o, 0, 1))).astype(np.float32)
    elif nom == "cadran":                                        # la boussole d'Arpemonde : émail jauni, trente-deux vents, le large en haut, le refuge en bas
        y, x = np.mgrid[0:d.H_, 0:d.W] / d.e - 2.0
        r, a = np.hypot(x, y), np.arctan2(x, -y)
        trait = lambda q, e: np.clip((e - np.abs(q)) / .012 + .5, 0, 1)
        encre = np.maximum(trait(r - 1.86, .018), trait(r - 1.58, .010))
        for n_, r0, e in ((128, 1.76, .008), (32, 1.70, .012), (8, 1.62, .020)):
            q = (np.mod(a * n_ / (2 * np.pi) + .5, 1) - .5) * 2 * np.pi / n_ * r
            encre = np.maximum(encre, trait(q, e) * (r > r0) * (r < 1.86))
        clair = np.zeros_like(x)
        for n_, L, l0 in ((4, 1.02, .24), (4, 1.42, .30)):       # la rose : chaque branche a une face à l'ombre
            t = a + (np.pi / 4 if L < 1.2 else 0)
            b = np.mod(t * 4 / (2 * np.pi) + .5, 1) - .5
            b = b * 2 * np.pi / 4
            long_, cote = r * np.cos(b), r * np.sin(b)
            l_ = np.where(long_ < l0, long_, l0 * np.clip((L - long_) / (L - l0), 0, 1))
            dedans = (np.abs(cote) < l_) & (long_ > 0)
            encre = np.where(dedans, (cote > 0) * 1.0, encre)
            clair = np.where(dedans, (cote <= 0) * 1.0, clair)
            encre = np.maximum(encre, trait(np.abs(cote) - l_, .008) * (long_ > 0) * (long_ < L))
        for k, v in enumerate((-.055, .0, .055)):                # trois vagues du côté du large
            encre = np.maximum(encre, trait(y + 1.50 - v - .020 * np.sin(x * 26 + k), .010) * (np.abs(x) < .20 - .03 * k))
        arche = np.where(y < 1.48, np.abs(np.hypot(x, y - 1.48) - .085), np.abs(np.abs(x) - .085))
        encre = np.maximum(encre, trait(arche, .016) * (y > 1.36) * (y < 1.57) * (np.abs(x) < .13))
        vieux = .5 + .5 * _nuage(g, x.shape, 40)
        email = np.array([.80, .72, .54]) * (1 - .10 * vieux - .22 * np.clip((r - 1.1) / .8, 0, 1) ** 2)[..., None]
        email = email * (1 - clair[..., None] * (1 - np.array([.95, .52, .20])))
        fente = np.abs(y - .55 + .34 * x + .07 * np.sin(5 * x) + .03 * np.sin(17 * x)) / 1.06        # le verre fendu : il l'était déjà à l'achat
        fente = np.minimum(fente, np.where(x > .35, np.abs(x - .35 - .55 * (y - .42) - .04 * np.sin(13 * y)), 9) + 9 * (y > .44))
        casse = np.clip((.026 - fente) / .012, 0, 1)
        coul = email * (1 - .93 * encre[..., None]) * (1 - .55 * np.clip((.060 - fente) / .03, 0, 1))[..., None] + casse[..., None] * .75
        d.z = np.where(r < 1.985, .02 - .012 * casse, -9.0).astype(np.float32)
        d.c = np.clip(coul, 0, 1).astype(np.float32)
        d.r = (.07 + .35 * casse).astype(np.float32)             # lisse comme le verre qui le couvre
    elif nom == "patte_cuir":                                    # la patte cousue où s'accroche la bûchette d'un manteau : la pointe vers le dehors
        m = matiere("cuir", l, h)
        coin = [(.14, .34), (.20, .18), (.36, .12), (2.05, .12), (2.90, .86), (3.03, 1.0), (3.06, 1.1)]
        coin = np.array(coin + [(x_, h - y_) for x_, y_ in coin[-2::-1]])
        masque = np.zeros((d.H_, d.W), np.uint8)
        cv2.fillPoly(masque, [np.round(coin * d.e).astype(np.int32)], 1, lineType=cv2.LINE_8)
        bord = cv2.distanceTransform(masque, cv2.DIST_L2, 5) / d.e
        bombe = np.clip(bord / .16, 0, 1) ** .6
        d.z = np.where(masque > 0, m.z + .09 * bombe - .018 * np.exp(-((bord - .24) / .055) ** 2), -9.0).astype(np.float32)
        d.c = (m.c * (.42 + .58 * np.clip(bord / .15, 0, 1))[..., None]).astype(np.float32)          # tranche brunie à l'os
        d.r = (m.r - .16 * np.clip(1 - bord / .12, 0, 1)).astype(np.float32)
        ligne = coin + .24 * (c - coin) / np.maximum(np.linalg.norm(c - coin, axis=1, keepdims=True), 1e-6) * [1.15, 1.15]
        ligne = np.concatenate([ligne, ligne[:1]])
        s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ligne, axis=0), axis=1))])
        k = int(round(s_[-1] / .30))
        au = lambda v: np.array([np.interp(v, s_, ligne[:, j]) for j in (0, 1)])
        for i in range(k):
            d.fil(au((i + .16) / k * s_[-1]), au((i + .84) / k * s_[-1]), .042, 1.35, h0=.075)
        for y_ in (h / 2 - .44, h / 2 + .44):                    # les deux trous du cordon
            d.disque((.72, y_), .20, lambda q, x, y: 1.0 + .10 * np.clip((q - .11) / .05, 0, 1) + .04 * np.exp(-((q - .17) / .025) ** 2), lambda q, x, y: (.05 + .40 * np.clip((q - .13) / .05, 0, 1))[..., None] * np.array([1, .93, .86]), .6)
        d.z[d.z > .9] -= 1.0
    elif nom == "etiquette":                                     # le compte du jour, marqué au fer
        m = matiere("cuir", l, h)
        y, x = np.mgrid[0:d.H_, 0:d.W] / d.e
        u, v = np.abs(x - l / 2), np.abs(y - h / 2)
        ici = (u < l / 2 - .12) & (v < h / 2 - .12) & (u + np.maximum(h / 2 - y, 0) * .8 < l / 2 + h / 2 * .8 - .75)
        d.z, d.c, d.r = np.where(ici, m.z + .06, -9.0).astype(np.float32), m.c, m.r
        brule = np.zeros_like(x)
        for k in range(4):
            brule = np.maximum(brule, np.clip((.055 - np.abs(x - .85 - .36 * k - .03 * np.sin(9 * y))) / .03, 0, 1) * (np.abs(y - 2.15) < .48))
        brule = np.maximum(brule, np.clip((.05 - np.abs((x - 1.4) * .62 - (y - 2.15) * .9) / 1.1) / .03, 0, 1) * (np.abs(x - 1.4) < .8))
        brule = np.maximum(brule, np.clip((.05 - np.abs(y - 3.35 - .14 * np.sin(x * 6))) / .03, 0, 1) * (u < 1.05))
        d.z -= (.03 * brule * ici).astype(np.float32)
        d.c *= (1 - .85 * brule)[..., None].astype(np.float32)
        d.disque((l / 2, .62), .17, 1.0, (.02, .016, .013), .95)
        d.z[d.z > .9] = -.05
    elif nom == "plume":                                         # une rémige de mouette de brume
        axe = lambda t: np.array([.25 + 12.4 * t, 1.25 - .55 * np.sin(np.pi * .9 * t)])
        for s_, large in ((-1, .62), (1, .98)):
            fente = g.uniform(.45, .9, 3)
            for t in np.linspace(.20, .985, 210):
                b = large * np.sin(np.pi * min(1, (t - .18) / .84) ** .62) ** .75
                if np.abs(t - fente).min() < .006 or b < .05:
                    continue
                p = axe(t)
                e = p + [.62 * b + .10, s_ * b]
                sombre = .88 - .50 * np.clip((t - .62) / .2, 0, 1) * (s_ > 0) - .06 * (s_ < 0)
                d.trait([p, .5 * (p + e) + [-.03, s_ * .05], np.clip(e, .03, [l - .03, h - .03])], .030, ton=sombre + g.normal(0, .03), tors=0, rug=.7)
        t = np.linspace(0, .97, 40)
        for a_, b_ in zip(t[:-1], t[1:]):
            d.fil(axe(a_), axe(b_), .075 * (1 - .75 * a_) + .012, .80, h0=.06, bout=0, tors=0, rug=.35)
    elif nom in ("feuille", "fleur"):
        y, x = np.mgrid[0:d.H_, 0:d.W] / d.e
        if nom == "feuille":
            t = np.clip(x / l, 0, 1)
            b = .70 * np.sin(np.pi * t ** .75) ** .9
            v = (y - h / 2 - .08 * np.sin(3 * t)) / np.maximum(b, 1e-3)
            ner = np.exp(-(v * b / .035) ** 2) + .55 * np.exp(-((np.mod(x - .9 * np.abs(v) * b, .36) - .18) / .030) ** 2)
            d.z = np.where((np.abs(v) < 1 - .08 * np.sin(x * 21) ** 2) & (t > .01), .05 - .03 * ner + .03 * (1 - v * v), -9.0).astype(np.float32)
            d.c = np.repeat((.66 + .22 * ner + .05 * _nuage(g, x.shape, 9))[..., None], 3, -1).astype(np.float32)
        else:
            r, a = np.hypot(x - l / 2, y - h / 2), np.arctan2(y - h / 2, x - l / 2)
            k = np.abs(np.cos(3.5 * a + .25 * np.sin(2 * a)))
            bord = .55 + .55 * k ** .45
            d.z = np.where(r < bord, .05 + .05 * np.sin(np.pi * np.clip(r / bord, 0, 1)) * k, -9.0).astype(np.float32)
            d.c = np.repeat((.62 + .28 * np.clip(r / bord, 0, 1) - .10 * np.cos(28 * a) ** 2)[..., None], 3, -1).astype(np.float32)
            for _ in range(46):                                  # le cœur
                p = np.array([l / 2, h / 2]) + g.normal(0, .12, 2)
                d.disque(p, .055, lambda e, a, b: .13 + .4 * np.sqrt(np.clip(.055 ** 2 - e * e, 0, 1)), (.34, .24, .10), .8)
    elif nom == "epi":                                           # un épi de blé des serres
        d.fil((.05, h / 2), (l - 1.2, h / 2), .045, .72, h0=0, bout=0, tors=0)
        for i, x in enumerate(np.linspace(1.5, l - 1.25, 11)):
            for s_ in (-1, 1):
                p, q = np.array([x, h / 2 + .03 * s_]), np.array([x + .50, h / 2 + s_ * .30])
                for t in np.linspace(.1, 1, 7):
                    d.disque(p + (q - p) * t, .135 * np.sin(np.pi * (.12 + .82 * t)) + .02, lambda e, a, b: .10 + np.sqrt(np.clip(.16 ** 2 - e * e, 0, 1)) * .6, (.80, .78, .72), .7)
                d.fil(q, q + [.75, s_ * .32], .016, .88, h0=.05, bout=0, tors=0)
    return d


def planche() -> dict[str, np.ndarray]:
    """La planche entière : BC (couleur linéaire et couverture), N (DirectX, −1 à 1), ORM."""
    BC, N, ORM = np.zeros((T, T, 4), np.float32), np.zeros((T, T, 3), np.float32), np.ones((T, T, 3), np.float32)
    N[..., 2] = 1
    ORM[..., 2] = 0
    for nom, c in plan().items():
        d = bande(nom) if nom in HAUTEURS else matiere(nom) if nom in MATIERES else case(nom)
        coul, al, n, o, r, m = d.fini()
        y, x, H, W = int(c.y), int(c.x), coul.shape[0], coul.shape[1]
        z = (slice(y, y + H), slice(x, x + W))
        BC[z] = np.dstack([np.clip(coul, 0, 1), al])
        N[z], ORM[z] = n, np.dstack([o, r, m])
    return dict(BC=BC, N=N, ORM=ORM)
