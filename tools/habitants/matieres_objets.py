"""Bois, métaux, grès, corde et cuir des objets que les habitants tiennent en main ou posent près d'eux.

Une planche pour les outils et les meubles, une autre pour les instruments : tout le quai s'y sert, et la mémoire ne
se paie qu'une fois. Le bois n'est pas un motif : chaque planche est une tranche d'un tronc qui a ses cernes, son cœur,
ses nœuds et ses gerces. Une bande se répète sans couture dans sa longueur.
Repère : centimètres, x le long du fil, y en travers, vers le bas.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter

T = 2048
MARGE = 8
F = np.float32

# hauteur de la bande (cm), pixels par centimètre
OUTILS = {"chene": (14.0, 14), "chene_etroit": (9.0, 14), "frene": (5.0, 20), "noyer": (14.0, 13), "fer": (7.0, 16), "fonte": (7.0, 15),
          "cuivre": (7.0, 18), "etain": (5.0, 20), "gobelet": (10.0, 20), "chanvre": (3.0, 28), "cuir": (5.0, 18), "liege": (4.0, 20)}
CARRES_OUTILS = {"page0": (21.0, 29.0, 13), "page1": (21.0, 29.0, 13), "soupe": (13.0, 13.0, 22), "cidre": (7.0, 7.0, 24), "bout_chene": (9.0, 9.0, 20),
                 "bout_rond": (5.0, 5.0, 28), "croute": (10.0, 10.0, 20), "etiquette": (9.0, 6.0, 22)}
INSTRUMENTS = {"epicea": (10.5, 28), "erable": (10.5, 28), "ebene": (4.0, 28), "buis": (5.0, 28), "peau": (18.0, 16), "fut": (16.0, 16), "laiton": (5.0, 24), "boyau": (2.0, 28)}
CARRES_INSTRUMENTS = {"rosace": (8.0, 8.0, 40), "feutre": (8.0, 8.0, 22), "peau_usee": (20.0, 20.0, 16)}
PLANCHES = {"Outils": (OUTILS, CARRES_OUTILS), "Instruments": (INSTRUMENTS, CARRES_INSTRUMENTS)}


@dataclass(frozen=True)
class Zone:
    """Rectangle d'une planche, en pixels, et sa finesse."""
    x: float
    y: float
    l: float
    h: float
    px: float
    boucle: bool

    def uv(self, a, b):
        """(a, b) en centimètres, b vers le bas → coordonnées de texture, v vers le haut."""
        return np.column_stack([(self.x + np.asarray(a, float) * self.px) / T, 1 - (self.y + np.asarray(b, float) * self.px) / T])

    @property
    def long(self):
        return self.l / self.px

    @property
    def haut(self):
        return self.h / self.px


def plan(planche: str) -> dict[str, Zone]:
    bandes, carres = PLANCHES[planche]
    r, y = {}, MARGE
    for n, (h, px) in bandes.items():
        r[n] = Zone(0, y, T, round(h * px), px, True)
        y += round(h * px) + MARGE
    x, rang = MARGE, 0
    for n, (l, h, px) in sorted(carres.items(), key=lambda c: -c[1][1] * c[1][2]):
        l, h = round(l * px), round(h * px)
        if x + l + MARGE > T:
            x, y, rang = MARGE, y + rang + MARGE, 0
        r[n] = Zone(x, y, l, h, px, False)
        x, rang = x + l + MARGE, max(rang, h)
    if y + rang > T:
        raise ValueError(f"planche {planche} trop pleine : {y + rang} pixels")
    return r


def _doux(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Toile:
    """Un morceau de planche, dessiné plus fin qu'il ne sera : hauteur (cm), couleur linéaire, rugosité, métal."""

    def __init__(self, z: Zone, graine: int, s: int = 2):
        self.s, self.e, self.boucle = s, z.px * s, z.boucle
        self.l, self.h = z.long, z.haut
        f = (int(z.h) * s, int(z.l) * s)
        y, x = np.mgrid[0:f[0], 0:f[1]]
        self.x, self.y = ((x + .5) / self.e).astype(F), ((y + .5) / self.e).astype(F)
        self.g = np.random.default_rng(graine)
        self.z, self.c = np.zeros(f, F), np.zeros((*f, 3), F)
        self.r, self.m, self.o = np.full(f, .7, F), np.zeros(f, F), np.ones(f, F)

    # ---- bruits
    def bruit(self, sx, sy=None, x=None, y=None):
        """Bruit lisse d'écart type 1, aux grains de `sx` sur `sy` centimètres ; il se referme en longueur."""
        sy = sy or sx
        nx = max(int(round(self.l / sx)), 2)
        ny = int(np.ceil(self.h / sy)) + 6
        q = np.pad(self.g.normal(size=(ny, nx)).astype(F), 3, mode="wrap")
        X = np.mod((self.x if x is None else x) * (nx / self.l), nx)
        Y = np.mod((self.y if y is None else y) / sy, ny)
        b = cv2.remap(q, (X + 2.5).astype(F), (Y + 2.5).astype(F), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return (b - b.mean()) / (b.std() + 1e-6)

    def nuage(self, s, n=4, k=.55, ax=1.0):
        """Somme de bruits de plus en plus fins."""
        b = sum(k ** i * self.bruit(s * ax / 2 ** i, s / 2 ** i) for i in range(n))
        return b / (b.std() + 1e-6)

    def ligne(self, s):
        """Bruit qui ne dépend que de la longueur."""
        return self.bruit(s, 1e4)

    def cellules(self, pas, ax=1.0, jeu=.8):
        """Distances au plus proche et au deuxième point d'un semis irrégulier, et numéro du plus proche."""
        nx, ny = max(int(round(self.l / (pas * ax))), 2), int(np.ceil(self.h / pas)) + 2
        px, py = self.l / nx, pas
        ja, jb = (jeu * (self.g.random((ny, nx)) - .5) for _ in range(2))
        d1, d2, qui = np.full(self.x.shape, 1e9, F), np.full(self.x.shape, 1e9, F), np.zeros(self.x.shape, np.int32)
        i0, j0 = np.floor(self.y / py).astype(int), np.floor(self.x / px).astype(int)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i, j = np.clip(i0 + di + 1, 0, ny - 1), j0 + dj
                k = np.mod(j, nx)
                d = np.hypot((self.x - (j + .5 + ja[i, k]) * px) / ax, self.y - (i - 1 + .5 + jb[i, k]) * py).astype(F)
                plus = d < d1
                d2 = np.where(plus, d1, np.minimum(d2, d))
                qui = np.where(plus, i * nx + k, qui)
                d1 = np.where(plus, d, d1)
        return d1, d2, qui

    def rayures(self, n, long=(.5, 4.0), large=(.01, .03), angle=None, courbe=.15):
        """Griffures : 0 à 1, chacune avec sa force."""
        r = np.zeros(self.z.shape, F)
        H, W = r.shape
        for _ in range(n):
            p, L = self.g.uniform((0, 0), (self.l, self.h)), self.g.uniform(*long)
            a = self.g.uniform(0, np.pi) if angle is None else angle + self.g.normal() * .12
            t = np.linspace(0, 1, 12)
            a = a + courbe * self.g.normal() * t
            q = p + np.cumsum(np.column_stack([np.cos(a), np.sin(a)]) * L / 12, 0)
            e = max(1, int(round(self.g.uniform(*large) * self.e)))
            f = float(self.g.uniform(.25, 1))
            for dec in ((0, -W, W) if self.boucle else (0,)):
                v = q * self.e + [dec, 0]
                if v[:, 0].max() < 0 or v[:, 0].min() > W:
                    continue
                cv2.polylines(r, [np.round(v * 16).astype(np.int32)], False, f, e, cv2.LINE_AA, 4)
        return r

    def teinte(self, *k):
        """Mélange de couleurs : (couleur, poids), (couleur, poids)…, le premier est le fond."""
        c = np.broadcast_to(np.asarray(k[0], F), (*self.z.shape, 3)).copy()
        for coul, p in k[1:]:
            p = np.clip(p, 0, 1)[..., None] if np.ndim(p) else p
            c += (np.asarray(coul, F) - c) * p
        self.c = c.astype(F)

    def fini(self):
        """(couleur, normale DirectX, occlusion, rugosité, métal) à la finesse de la planche."""
        mode = ("nearest", "wrap") if self.boucle else "nearest"
        z = gaussian_filter(self.z, self.s * .4, mode=mode)
        gx = (np.roll(z, -1, 1) - np.roll(z, 1, 1)) * .5 * self.e
        if not self.boucle:
            gx[:, 0] = gx[:, -1] = 0
        n = np.dstack([-gx, -np.gradient(z, axis=0) * self.e, np.ones_like(gx)])
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        creux = gaussian_filter(z, self.e * .09, mode=mode) - z
        o = np.clip(self.o * (1 - np.clip(creux, 0, 1) * 7), .3, 1)
        H, W = self.z.shape[0] // self.s, self.z.shape[1] // self.s
        red = lambda a: cv2.resize(np.broadcast_to(a, self.z.shape + np.shape(a)[2:]).astype(F), (W, H), interpolation=cv2.INTER_AREA)
        n = red(n)
        return np.clip(red(self.c), 0, 1), n / np.linalg.norm(n, axis=-1, keepdims=True), red(o), np.clip(red(self.r), .05, 1), red(self.m)


# ---- bois -----------------------------------------------------------------------------------------------------------
def bois(t: Toile, coeur=5.0, loin=1.0, pas=.34, clair=(.36, .22, .115), fonce=(.17, .085, .038), pores=1.0, maille=.0, noeuds=0, gerces=0, onde=1.0, poli=.55, gris=.0, flammes=0.0):
    """Tranche d'un tronc. `coeur` : profondeur du cœur sous la planche ; `loin` : son écart au milieu de la planche (cm)."""
    x, y = t.x, t.y - t.h / 2
    fil = onde * (.55 * t.ligne(t.l / 5) + .22 * t.bruit(11, 5) + .05 * t.bruit(3.2, 1.3))
    noeud, bord, rho_n = np.zeros(x.shape, F), np.zeros(x.shape, F), np.full(x.shape, 9., F)
    pousse = np.zeros(x.shape, F)
    for _ in range(noeuds):
        R = t.g.uniform(.35, .95)
        c = t.g.uniform((0, -t.h * .36), (t.l, t.h * .36))
        dx = x - c[0]
        if t.boucle:
            dx = (dx + t.l / 2) % t.l - t.l / 2
        dy = y - c[1]
        rho = np.hypot(dx / 1.35, dy) / R * (1 + .07 * np.sin(3 * np.arctan2(dy, dx) + t.g.uniform(0, 6)))
        pousse -= np.sign(dy) * R * 1.15 * np.exp(-np.abs(dx) / (2.6 * R)) * np.exp(-np.abs(dy) / (2.1 * R)) * _doux(0, .8, np.abs(dy) / R)
        noeud = np.maximum(noeud, 1 - _doux(.86, 1.0, rho))
        bord = np.maximum(bord, np.exp(-((rho - 1.0) / .13) ** 2))
        rho_n = np.minimum(rho_n, rho)
    yy = y + fil + pousse
    r = np.sqrt((yy - loin) ** 2 + (coeur + onde * 1.5 * t.ligne(t.l / 4) + .5 * onde * t.bruit(24, 9)) ** 2)
    n = (r + .012 * t.bruit(1.4, .3)) / pas
    larg = t.g.uniform(.55, 1.45, 4096)
    larg = np.cumsum(larg / larg.mean())
    n = np.interp(n, np.arange(4096), larg).astype(F)           # des années grasses et des années maigres
    k, u = np.floor(n).astype(int), n - np.floor(n)
    tard = _doux(.35, .88, u) * (1 - _doux(.95, 1.0, u))
    an = t.g.normal(size=int(k.max()) + 2).astype(F)[np.clip(k, 0, None)]
    fibres = .6 * t.bruit(7, .055, y=t.y + fil + pousse) + .5 * t.bruit(2.2, .04, y=t.y + fil + pousse)
    trous = np.clip(t.bruit(.75, .045, y=t.y + fil + pousse) - 1.55 + .75 * (1 - tard), 0, 1.3) * pores
    rayons = np.clip(t.bruit(.32, .11) * .8 + t.bruit(1.6, .5) * .6 - 1.35, 0, 1) * maille
    taches = t.nuage(14, 4, .6, 2.2)
    vague = (.5 + .5 * np.sin(2 * np.pi * (x / 1.05 + .55 * t.bruit(4, 2.4) + .25 * t.bruit(1.6, 6)))) * flammes if flammes else 0
    gerce = np.zeros(x.shape, F)
    for _ in range(gerces):
        p, L, w = t.g.uniform((0, .08 * t.h), (t.l, .92 * t.h)), t.g.uniform(2.5, 16), t.g.uniform(.018, .055)
        dx = x - p[0]
        if t.boucle:
            dx = (dx + t.l / 2) % t.l - t.l / 2
        s = np.clip(1 - (2 * np.abs(dx) / L) ** 2, 0, 1)
        ligne = (t.y + fil + pousse) - (p[1] + .05 * np.sin(dx * 1.7 + p[0]))
        m = np.median(fil + pousse)
        gerce = np.maximum(gerce, np.clip(1 - np.abs(ligne - m) / (w * s + 1e-4), 0, 1) * (s > 0))
    t.teinte(clair, (fonce, .78 * tard * (1 + .22 * an)), (np.asarray(clair) * 1.16, .25 + .25 * an), (np.asarray(fonce) * .7, .17 * np.clip(fibres, 0, 2)), (np.asarray(clair) * 1.3, .13 * np.clip(-fibres, 0, 2)),
             (np.asarray(clair) * 1.35, .55 * rayons), (np.asarray(fonce) * .42, .70 * np.clip(trous, 0, 1)))
    if flammes:
        t.c *= (1 - .42 * vague)[..., None]
    if noeuds:
        cernes = .5 + .5 * np.sin(2 * np.pi * rho_n * 4.3 + 1.4 * t.bruit(1.2))
        dedans = np.asarray(fonce, F) * (.50 + .55 * cernes[..., None])
        t.c += (dedans - t.c) * (noeud * .88)[..., None]
        t.c *= (1 - .74 * np.clip(bord, 0, 1))[..., None]
    t.c *= (1 + .15 * taches)[..., None]
    if gris:
        v = np.clip(.5 + .42 * t.nuage(9, 4, .6, 3) + .25 * tard, 0, 1) * gris
        t.c += (t.c.mean(-1, keepdims=True) * np.array([1.05, 1.0, .93], F) * 1.10 - t.c) * v[..., None]
    t.c *= (1 - .9 * gerce)[..., None]
    t.z = (.010 * tard + .0034 * fibres - .016 * np.clip(trous, 0, 1) - .10 * gerce + .012 * noeud - .02 * bord * (noeuds > 0) + .006 * taches).astype(F)
    t.r = np.clip(poli + .07 * (1 - tard) + .05 * taches + .12 * np.clip(trous, 0, 1) - .10 * rayons + .03 * fibres, .1, .95)


# ---- métaux -----------------------------------------------------------------------------------------------------------
def metal(t: Toile, base, terni, coups=.9, creux=.010, rug=.38, griffes=900, rouille=0.0, vert=0.0, voile=.5, grain=0.0):
    """Martelé à la main : chaque coup laisse sa facette ; le terni reste dans les creux, le frottement polit les bosses."""
    d1, d2, qui = t.cellules(coups, 1.0, .9)
    facette = np.clip(d1 / (.62 * coups), 0, 1) ** 2
    dur = t.g.uniform(.4, 1.0, int(qui.max()) + 1).astype(F)[qui]
    bosses = creux * (facette * dur + .6 * t.bruit(3.5) * .5)
    fin = t.bruit(.10) * .5 + t.bruit(.05) * .5
    nua = t.nuage(5.5, 5, .6)
    ray = t.rayures(griffes) if griffes else 0
    sombre = np.clip(voile + .32 * nua - .30 * facette, 0, 1)
    t.teinte(base, (terni, .82 * sombre), (np.asarray(base) * 1.3, .5 * ray))
    t.z = (bosses + (.0009 + grain) * fin - .0016 * ray).astype(F)
    t.r = np.clip(rug + .24 * sombre + .05 * nua + .04 * fin - .08 * ray, .08, .95)
    t.m = np.ones(t.z.shape, F)
    if grain:                                                    # fonte : peau de sable
        g2 = t.bruit(.16) * .6 + t.bruit(.28) * .5
        t.z += (.011 * g2).astype(F)
        t.c *= (1 + .10 * g2)[..., None]
        t.r = np.clip(t.r + .05 * g2, .1, .95)
    if rouille:
        p = np.clip((t.nuage(3.2, 6, .68) - 1.55 + rouille) * 1.5, 0, 1) * np.clip(.75 + .4 * t.bruit(.18), 0, 1)
        v = .5 + .5 * np.clip(t.bruit(.5), -1, 1)
        brun = np.array([.115, .042, .016], F) * (1 - v)[..., None] + np.array([.27, .105, .032], F) * v[..., None]
        t.c += (brun - t.c) * p[..., None]
        t.z += (.007 * p * (1 + .6 * t.bruit(.12))).astype(F)
        t.r, t.m = t.r + (.86 - t.r) * p, t.m * (1 - .92 * p)
    if vert:                                                     # le vert-de-gris naît dans les creux, en fines croûtes bordées de brun
        q = t.nuage(1.5, 6, .72) + .55 * facette * dur - 2.05 + vert
        p = np.clip(q * 2.2, 0, 1) * np.clip(.55 + .6 * t.bruit(.12), 0, 1)
        t.c *= (1 - .55 * np.exp(-((q + .10) / .16) ** 2))[..., None]
        t.c += (np.array([.055, .125, .098], F) * (1 + .3 * fin)[..., None] - t.c) * (.85 * p)[..., None]
        t.r, t.m = t.r + (.82 - t.r) * p, t.m * (1 - .85 * p)


# ---- terre, corde, cuir, peau -------------------------------------------------------------------------------------------
def _onde(x, c, L, a):
    """La vague d'Oréa : une crête qui penche, répétée tous les `L` centimètres."""
    p = (x - c) / L
    return a * (np.sin(2 * np.pi * p) + .28 * np.sin(4 * np.pi * p + .9))


def gobelet(t: Toile):
    """Du bord (en haut) au pied (en bas) : lèvre brune où l'émail a coulé, corps gris bleu, vague d'indigo au pinceau, pied nu."""
    x, y = t.x, t.y
    tours = .5 * t.bruit(26, .30) + .5 * t.bruit(40, .55)
    nua, pique = t.nuage(4.5, 5, .6), t.bruit(.07)
    fer = np.clip(pique - 2.15, 0, 1) * 1.6
    gros = np.clip(t.bruit(.13) - 2.75, 0, 1) * 2
    levre = 1 - _doux(.25, .95 + 0, y - .22 * t.ligne(1.7) - .15 * t.ligne(.6))
    coule = 8.15 + .30 * t.ligne(3.1) + .16 * t.ligne(1.1)
    nu = _doux(-.05, .05, y - coule)
    bord = np.exp(-((y - coule + .10) / .13) ** 2)
    col = np.array([.30, .335, .36], F)
    t.teinte(col, ([.40, .43, .43], .45 + .4 * nua), ([.17, .20, .24], .35 - .35 * tours), ([.095, .050, .024], .9 * levre), ([.10, .055, .03], np.clip(fer + gros, 0, 1) * .85))
    bleu = np.zeros(x.shape, F)
    L = t.l / round(t.l / 4.1)
    charge = .72 + .28 * np.clip(t.bruit(3.2, .5), -1.4, 1.4)
    for k, (c, a, w) in enumerate(((3.7, .42, .20), (4.55, .34, .11), (5.25, .26, .07))):
        g = y - c - _onde(x, .5 * k, L, a) - .05 * t.ligne(2.5)
        e = w * (.75 + .45 * np.sin(2 * np.pi * x / L + 1.1 * k + .6) + .12 * t.ligne(.9))
        poils = .78 + .22 * t.bruit(2.4, .05)
        bleu = np.maximum(bleu, (1 - _doux(.6, 1.0, np.abs(g) / np.maximum(e, .03))) * charge * poils)
    t.c += (np.array([.022, .042, .135], F) * (1 + .2 * nua)[..., None] - t.c) * np.clip(bleu, 0, .94)[..., None]
    terre = np.array([.235, .135, .078], F) * (1 + .10 * t.bruit(.12) + .10 * nua)[..., None]
    t.c += (terre - t.c) * nu[..., None]
    craq = t.cellules(.55, 1.0, .95)
    fente = np.exp(-(((craq[1] - craq[0]) / .018) ** 2)) * np.clip(.6 + .7 * t.bruit(3.0), 0, 1) * (1 - nu)
    t.c *= (1 - .38 * fente)[..., None]
    t.z = (.020 * tours * 1.0 + .012 * nua + .05 * (1 - nu) + .05 * bord * (1 - nu) + .004 * pique * nu + .010 * bleu - .003 * fente).astype(F)
    t.r = np.clip(.20 + .05 * nua + .10 * tours * .3 + .04 * fer + .10 * bleu, .12, .6) * (1 - nu) + (.82 + .03 * pique) * nu


def chanvre(t: Toile):
    """Un toron : fils retors, en biais, poussière et poils cassés."""
    a = np.radians(24)
    n = 11
    L = t.l / round(t.l * n * np.tan(a) / t.h)                    # le biais se referme en longueur et en largeur
    p = t.x / L + t.y * n / t.h + .10 * t.bruit(3, .5)
    u, k = p - np.floor(p), np.floor(p).astype(int) % 997
    rond = np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
    an = t.g.normal(size=997).astype(F)[k]
    poil = t.rayures(5200, (.2, 1.3), (.012, .02), angle=-a * 1.1, courbe=.5)
    t.teinte([.36, .265, .150], ([.50, .40, .245], .45 + .28 * an), ([.13, .085, .045], .72 * (1 - rond)), ([.56, .47, .31], .5 * poil), ([.20, .135, .075], .22 + .24 * t.nuage(5, 4)))
    t.z = (.040 * rond + .010 * poil + .003 * t.bruit(.5, .04)).astype(F)
    t.r = .84 + .05 * t.bruit(1.0)


def cuir(t: Toile):
    gr = t.cellules(.13, 1.0, .9)
    grain = np.clip((gr[1] - gr[0]) / .05, 0, 1)
    plis = np.maximum(np.clip(1 - np.abs(t.bruit(.55, 2.2)) * 6.5, 0, 1) * np.clip(.15 + .7 * t.nuage(5), 0, 1), .6 * np.clip(1 - np.abs(t.bruit(.22, .9)) * 6, 0, 1) * np.clip(t.nuage(4), 0, 1))
    nua, ray = t.nuage(6, 5, .6), t.rayures(260, (.4, 3.0), (.012, .03))
    t.teinte([.150, .070, .034], ([.235, .120, .060], .38 + .32 * nua), ([.060, .028, .015], .62 * plis + .35 * (1 - grain)), ([.34, .20, .115], .55 * ray))
    t.z = (.0045 * grain - .020 * plis - .006 * ray + .008 * nua).astype(F)
    t.r = np.clip(.50 - .07 * nua + .16 * plis + .10 * ray + .08 * (1 - grain), .2, .9)


def liege(t: Toile):
    d = np.clip(t.bruit(.34, .10) - 1.05, 0, 1) + np.clip(t.bruit(.16, .07) - 1.6, 0, 1)
    gr = t.cellules(.24, 1.3, .9)
    joint = 1 - np.clip((gr[1] - gr[0]) / .05, 0, 1)
    nua = t.nuage(5, 4)
    t.teinte([.36, .215, .115], ([.47, .31, .18], .4 + .3 * nua), ([.16, .08, .04], .35 * joint), ([.05, .026, .014], np.clip(1.5 * d, 0, 1)))
    t.z = (-.07 * np.clip(d, 0, 1) - .008 * joint + .012 * nua).astype(F)
    t.r = np.full(t.z.shape, .88, F)


def peau(t: Toile, usee=False):
    """Peau de chèvre tendue : veines, pores, zones claires où le soleil passe, pores du poil rasé."""
    nua = t.nuage(8, 5, .6)
    vei = np.clip(1 - np.abs(t.bruit(7, 4) + .35 * t.bruit(2.2)) * 6.5, 0, 1) * np.clip(.3 + .8 * t.bruit(6), 0, 1)
    poil = np.clip(t.bruit(.10) - 1.9, 0, 1)
    t.teinte([.56, .43, .265], ([.68, .565, .39], .45 + .35 * nua), ([.36, .215, .115], .34 - .34 * t.nuage(11)), ([.30, .15, .085], .30 * vei), ([.22, .12, .065], .5 * poil))
    t.z = (.006 * vei - .006 * poil + .003 * t.bruit(.3) + .006 * nua).astype(F)
    t.r = np.clip(.46 + .06 * nua + .10 * poil, .2, .9)
    if usee:                                                     # là où la main frappe : gras, bruni, puis usé jusqu'au blanc
        d = np.hypot(t.x - t.l / 2, t.y - t.h / 2) / (t.h / 2)
        gras = np.exp(-((d - .40 - .05 * t.bruit(3)) / .26) ** 2)
        coups = sum(np.exp(-(np.hypot(t.x - t.g.normal(t.l / 2, 2.2), (t.y - t.g.normal(t.h / 2, 2.2)) / .7) / t.g.uniform(.5, 1.1)) ** 2) * t.g.uniform(.1, .4) for _ in range(70))
        t.c *= (1 - .42 * gras - .10 * np.clip(coups, 0, 1.6))[..., None]
        t.r = np.clip(t.r - .16 * gras, .16, .9)
        t.z -= (.010 * np.clip(coups, 0, 1.5)).astype(F)


def fut(t: Toile):
    """Fût de la grosse caisse : bois peint à l'indigo, vagues crème, écaillé jusqu'au bois là où les cordes frottent."""
    bois(t, 6, 1, .42, (.34, .21, .11), (.17, .09, .04), noeuds=2, gerces=7)
    bz, bc, br = t.z.copy(), t.c.copy(), t.r.copy()
    x, y, nua = t.x, t.y, t.nuage(7, 5, .6)
    L = t.l / round(t.l / 9.0)
    creme = np.zeros(x.shape, F)
    for k, (c, a, w) in enumerate(((5.2, 1.25, .55), (7.6, 1.25, .30), (9.7, 1.1, .16))):
        g = y - c - _onde(x, .9 * k, L, a)
        creme = np.maximum(creme, 1 - _doux(.82, 1.0, np.abs(g) / (w * (.85 + .35 * np.sin(2 * np.pi * x / L + k)))))
    for c in (1.15, 14.85):
        creme = np.maximum(creme, 1 - _doux(.85, 1.0, np.abs(y - c) / .22))
    pinceau = .5 * t.bruit(7, .09) + .5 * t.bruit(3, .05)
    bleu, cr = np.array([.028, .050, .135], F), np.array([.60, .53, .39], F)
    col = bleu + (cr - bleu) * creme[..., None]
    col = col * (1 + .13 * nua + .09 * pinceau)[..., None]
    ec = t.nuage(2.6, 6, .66) + .9 * np.exp(-((y - .5) / .8) ** 2) + .9 * np.exp(-((y - t.h + .5) / .8) ** 2)
    parti = _doux(1.52, 1.62, ec)
    bord = np.exp(-((ec - 1.50) / .06) ** 2)
    t.c = (col * (1 - .22 * bord)[..., None] * (1 - parti)[..., None] + bc * .82 * parti[..., None]).astype(F)
    t.z = (bz * (.35 + .65 * parti) + .022 * (1 - parti) + .008 * creme * (1 - parti) + .003 * pinceau).astype(F)
    t.r = np.clip((.42 + .07 * nua) * (1 - parti) + br * parti, .15, .95)


# ---- les carrés -----------------------------------------------------------------------------------------------------------
def page(t: Toile, k: int):
    """Une page du registre du quai : trois colonnes réglées, une plume qui s'use et se recharge, une ligne barrée, des pouces."""
    nua, fib = t.nuage(7, 5, .6), t.bruit(.5, .05)
    t.teinte([.62, .535, .385], ([.70, .625, .475], .5 + .3 * nua), ([.44, .33, .20], .16 * np.clip(t.nuage(3.5) - .6, 0, 1)))
    d = np.minimum(np.minimum(t.x, t.l - t.x), np.minimum(t.y, t.h - t.y))
    t.c *= (1 - .34 * np.exp(-(d + .12 * t.bruit(1.1)) / .55))[..., None]
    encre = np.zeros(t.z.shape, F)
    regle = np.zeros(t.z.shape, F)
    for y in np.arange(3.1, t.h - 1.6, .92):
        regle = np.maximum(regle, .30 * np.exp(-((t.y - y - .02 * t.ligne(5)) / .022) ** 2))
    for x in (2.3, 13.4, 17.2):
        regle = np.maximum(regle, .55 * np.exp(-((t.x - x) / .026) ** 2))
    H, W = t.z.shape
    g = t.g

    def ecrit(x, y, L, haut=.17, charge=1.0):
        """Un mot : boucles liées, hampes et jambages ; l'encre pâlit jusqu'à la prochaine trempe."""
        n = max(3, int(L / .17))
        q = []
        for i in range(n):
            a = haut * (g.choice([1.0, 1.0, 1.0, 2.1, -1.0], p=[.3, .25, .15, .18, .12]))
            s = np.linspace(0, 1, 9)[:-1]
            bas = haut * (.9 if a < 0 else 0)
            q.append(np.column_stack([x + (i + s + .10 * np.sin(2 * np.pi * s)) * .17 + .30 * np.sin(np.pi * s) * a * .32, y - np.sin(np.pi * s) ** 1.3 * max(a, haut * .8) + bas * np.sin(np.pi * s) ** 4 * 1.3]))
        q = np.concatenate(q)
        for (p0, p1) in zip(q[:-1], q[1:]):
            descend = p1[1] > p0[1]
            cv2.line(encre, tuple(np.round(p0 * t.e * 16).astype(int).tolist()), tuple(np.round(p1 * t.e * 16).astype(int).tolist()), float(charge * (1 if descend else .62)), 2 if descend else 1, cv2.LINE_AA, 4)
        return x + n * .17

    charge, lignes = 1.0, list(np.arange(3.1, t.h - 1.6, .92))
    for i, y in enumerate(lignes):
        if k and i > len(lignes) * .62:                          # la page en cours s'arrête au milieu d'une vie
            break
        x = 2.6 + g.uniform(0, .15)
        for _ in range(g.integers(2, 4)):
            L = g.uniform(1.3, 3.4)
            if x + L > 13.0:
                break
            x = ecrit(x, y - .06 + g.normal() * .02, L, charge=charge) + .32
            charge = charge - .10 if charge > .5 else 1.0
        ecrit(13.7, y - .06, g.uniform(.8, 2.6), .15, charge)
        ecrit(17.5, y - .06, g.uniform(.5, 1.7), .17, charge)
        if g.random() < .5:
            ecrit(1.0, y - .06, .5, .15, charge)
        if i == 7 + 4 * k:                                       # la faute qu'Indélébelle montre
            for dy in (-.12, -.20):
                cv2.line(encre, (int(2.5 * t.e), int((y + dy) * t.e)), (int(min(x, 13) * t.e), int((y + dy - .05) * t.e)), 1.0, 2, cv2.LINE_AA)
    ecrit(5.2, 1.7, 7.5, .30)
    tache = np.zeros_like(encre)
    c = (t.l * (.72 if k else .30), t.h * .83)
    a = np.arctan2(t.y - c[1], t.x - c[0])
    tache = 1 - _doux(.9, 1.05, np.hypot(t.x - c[0], t.y - c[1]) / (.42 + .07 * np.sin(5 * a + 1) + .05 * np.sin(9 * a)))
    encre = np.clip(np.maximum(cv2.GaussianBlur(encre, (0, 0), .7), tache), 0, 1) * np.clip(.86 + .14 * fib, .5, 1)
    t.c += (np.array([.24, .075, .05], F) - t.c) * regle[..., None]
    t.c += (np.array([.030, .020, .020], F) - t.c) * (.93 * encre)[..., None]
    for _ in range(3):                                           # pouces sales au coin que l'on tourne
        p = (t.l * (.91 if k else .09) + g.normal() * .6, t.h * .90 + g.normal() * 1.1)
        w = np.exp(-((np.hypot((t.x - p[0]) / .75, (t.y - p[1]) / 1.0)) ** 2)) * (.6 + .4 * np.sin(np.hypot(t.x - p[0], t.y - p[1]) * 52))
        t.c *= (1 - .22 * np.clip(w, 0, 1))[..., None]
    t.z = (.006 * nua + .0012 * fib + .003 * encre + .05 * np.sin(t.x / t.l * np.pi)).astype(F)
    t.r = .86 - .22 * np.clip(encre, 0, 1)


def soupe(t: Toile):
    """La soupe du quai vue de dessus : bouillon roux, yeux d'huile, poisson qui s'effeuille, racines, herbes."""
    nua = t.nuage(4, 5, .6)
    t.teinte([.235, .092, .022], ([.36, .165, .042], .45 + .38 * nua), ([.12, .042, .012], .3 - .3 * nua))
    t.r[:] = .11
    g = t.g

    def morceau(c, a, b, tour, coul, haut, strie=0.0, rug=.38):
        dx, dy = t.x - c[0], t.y - c[1]
        u, v = np.cos(tour) * dx + np.sin(tour) * dy, -np.sin(tour) * dx + np.cos(tour) * dy
        ang = np.arctan2(v / b, u / a)
        d = np.hypot(u / a, v / b) / (1 + .10 * np.sin(3 * ang + c[0]) + .07 * np.sin(5 * ang + c[1]) + .04 * t.bruit(.5))
        p = 1 - _doux(.86, 1.0, d)
        bombe = haut * np.sqrt(np.clip(1 - np.clip(d, 0, 1) ** 2, 0, 1))
        plein = np.clip(p, 0, 1)
        lam = .5 + .5 * np.sin(2 * np.pi * (u / .32 + .3 * np.sin(v * 2.2)))
        cc = np.asarray(coul, F) * (1 + .12 * nua - strie * .35 * lam)[..., None]
        t.c += (cc - t.c) * plein[..., None]
        t.c *= (1 - .35 * np.exp(-((d - 1.04) / .09) ** 2))[..., None]
        t.z = np.maximum(t.z, (bombe - .02 * strie * lam) * (plein > .02)).astype(F)
        t.r += (rug - t.r) * plein

    for _ in range(7):
        morceau(g.uniform(1.6, t.l - 1.6, 2), g.uniform(.9, 1.5), g.uniform(.6, .95), g.uniform(0, 3.1), (.66, .56, .42), .30, 1.0)
    for _ in range(9):
        r = g.uniform(.42, .68)
        morceau(g.uniform(1, t.l - 1, 2), r, r * g.uniform(.8, 1), 0, (.70, .235, .030), .16)
    for _ in range(8):
        morceau(g.uniform(1, t.l - 1, 2), g.uniform(.4, .9), g.uniform(.35, .6), g.uniform(0, 3.1), (.60, .46, .20), .2)
    for _ in range(16):
        morceau(g.uniform(.6, t.l - .6, 2), g.uniform(.35, .8), g.uniform(.10, .2), g.uniform(0, 3.1), (.045, .105, .022), .05, rug=.3)
    for _ in range(150):
        c, r = g.uniform(.2, t.l - .2, 2), g.uniform(.04, .26) ** 1.1
        d = np.hypot(t.x - c[0], t.y - c[1]) / r
        ici = (d < 1.15) & (t.z < .03)
        t.c[ici] += (np.array([.62, .30, .07], F) - t.c[ici]) * (.45 * (1 - _doux(.85, 1.1, d[ici])) + .25 * np.exp(-((d[ici] - .95) / .12) ** 2))[:, None]


def cidre(t: Toile):
    """Infusion d'ambre dans un gobelet : sombre au centre, mousse contre la paroi, bulles."""
    d = np.hypot(t.x - t.l / 2, t.y - t.h / 2)
    t.teinte([.20, .075, .014], ([.34, .150, .030], _doux(1.0, 3.3, d)), ([.11, .04, .01], .25 * t.nuage(3)))
    t.r[:] = .07
    b = t.cellules(.16, 1.0, .9)
    mousse = np.clip(_doux(2.35, 3.15, d + .28 * t.bruit(.9)) + .8 * np.clip(t.bruit(.8) - 1.75, 0, 1), 0, 1)
    rond = np.clip(1 - b[0] / .10, 0, 1)
    t.c += (np.array([.66, .54, .34], F) * (.72 + .28 * rond)[..., None] - t.c) * (.88 * mousse)[..., None]
    t.z = (.05 * mousse * (.5 + .5 * np.sqrt(rond))).astype(F)
    t.r = .07 + .35 * mousse


def bout(t: Toile, clair, fonce, pas=.30, centre=(.5, 1.5), fentes=5, rond=False):
    """Bois de bout : cernes, rayons, fentes qui partent du cœur, traits de scie."""
    c = (t.l * centre[0], t.h * centre[1])
    dx, dy = t.x - c[0], t.y - c[1]
    a, r = np.arctan2(dy, dx), np.hypot(dx, dy)
    n = (r + .06 * t.bruit(2.2) + .02 * t.bruit(.5) + .05 * np.sin(3 * a)) / pas
    u = n - np.floor(n)
    tard = _doux(.3, .9, u) * (1 - _doux(.94, 1, u))
    pores = np.clip(t.bruit(.06) - 1.0 + .8 * (1 - tard), 0, 1)
    ray = np.clip(np.sin(a * 190 + 2 * t.bruit(1.5)) - .72, 0, 1) * 2
    t.teinte(clair, (fonce, .7 * tard), (np.asarray(fonce) * .5, .6 * pores), (np.asarray(clair) * 1.2, .3 * ray))
    fente = np.zeros(t.z.shape, F)
    for _ in range(fentes):
        b, L = t.g.uniform(0, 2 * np.pi), t.g.uniform(.25, .9) * t.h * (1 + centre[1])
        da = (a - b + np.pi) % (2 * np.pi) - np.pi
        fente = np.maximum(fente, np.clip(1 - np.abs(da * r + .03 * t.bruit(.6)) / (.05 * np.clip(1 - r / L, 0, 1) + 1e-4), 0, 1) * (r < L))
    scie = t.bruit(6, .09)
    t.c *= ((1 - .85 * fente) * (.80 + .05 * scie + .07 * t.nuage(3)))[..., None]
    t.z = (.008 * tard - .010 * pores - .10 * fente + .004 * scie).astype(F)
    t.r = np.clip(.80 + .05 * scie, .4, .95)


def croute(t: Toile):
    """Beignet du quai : croûte dorée, cloques, sucre."""
    nua, cl = t.nuage(3.5, 5, .62), t.cellules(.5, 1, .95)
    cloque = np.clip(1 - cl[0] / .28, 0, 1) * np.clip(t.bruit(1.1) * .6 + .3, 0, 1)
    t.teinte([.46, .205, .050], ([.60, .315, .095], .45 + .35 * nua), ([.20, .068, .016], np.clip(.45 * np.clip(-nua, 0, 2) + .3 * cloque, 0, 1)))
    s = np.clip(t.bruit(.075) - 1.35 + .35 * nua, 0, 1)
    t.c += (np.array([.80, .77, .70], F) - t.c) * np.clip(1.5 * s, 0, 1)[..., None]
    t.z = (.04 * cloque + .03 * nua + .02 * np.clip(s, 0, .6)).astype(F)
    t.r = np.clip(.52 + .1 * nua + .2 * s, .25, .9)


def rosace(t: Toile):
    """Rosace du luth, découpée dans la table : huit vagues autour d'une lanterne. Le fond de la caisse est noir."""
    dx, dy = t.x - t.l / 2, t.y - t.h / 2
    a, r = np.arctan2(dy, dx), np.hypot(dx, dy)
    R = t.l / 2 * .94
    vague = np.abs(r - R * (.66 + .15 * np.sin(8 * a + 1.5 * r)))
    vague2 = np.abs(r - R * (.66 + .15 * np.sin(8 * a + np.pi + 1.5 * r)))
    plein = np.minimum.reduce([vague, vague2, np.abs(r - R * .92), np.abs(r - R * .40), np.abs(np.sin(4 * a)) * r * .45 + 9 * (r > R * .40)])
    b = 1 - _doux(.13, .17, plein)
    b = np.maximum(b, 1 - _doux(.52, .56, np.hypot(dx, dy * 1.15)))
    b = np.maximum(b, _doux(R * .97, R * .985, r))
    fil = t.bruit(6, .05)
    t.teinte([.010, .007, .005], (np.array([.50, .285, .105]) * 1.0, b))
    t.c *= (1 + .10 * fil * b)[..., None]
    t.z = (.16 * b * np.sqrt(np.clip(1 - (plein / .17) ** 2, .25, 1))).astype(F)
    t.o = (.35 + .65 * b).astype(F)
    t.r = .5 + .35 * (1 - b)


def feutre(t: Toile):
    f = t.rayures(5200, (.2, 1.2), (.01, .02), courbe=1.2)
    nua = t.nuage(2.5, 4)
    t.teinte([.46, .395, .30], ([.60, .54, .43], .5 * f), ([.26, .205, .14], .35 + .25 * nua))
    t.z = (.03 * f + .03 * nua).astype(F)
    t.r[:] = .95


def boyau(t: Toile):
    v = t.x * 1.9 + t.y * 3.0
    s = .5 + .5 * np.sin(2 * np.pi * v)
    t.teinte([.50, .385, .215], ([.66, .55, .36], .5 * s), ([.24, .15, .07], .3 * (1 - s)))
    t.z, t.r = (.006 * s).astype(F), np.full(t.z.shape, .42, F)


def etiquette(t: Toile):
    nua = t.nuage(4, 4)
    t.teinte([.52, .41, .25], ([.62, .52, .34], .5 + .3 * nua), ([.30, .20, .10], .25 * np.clip(t.nuage(2), 0, 1)))
    e = np.zeros(t.z.shape, F)
    for y in (1.6, 2.9, 4.2):
        q = np.column_stack([np.linspace(1, t.l - 1.2 - t.g.uniform(0, 3), 90), y + .22 * np.sin(np.linspace(0, 40, 90)) * t.g.uniform(.4, 1, 90)])
        cv2.polylines(e, [np.round(q * t.e * 16).astype(np.int32)], False, 1.0, 2, cv2.LINE_AA, 4)
    t.c += (np.array([.04, .03, .025], F) - t.c) * (.85 * e)[..., None]
    t.z, t.r = (.01 * nua).astype(F), np.full(t.z.shape, .85, F)


CHENE = dict(clair=(.285, .178, .098), fonce=(.135, .070, .034))
DESSINS = {
    "chene": lambda t: bois(t, 4.5, 1.2, .40, **CHENE, noeuds=7, gerces=26, maille=.25, gris=.55, poli=.68),
    "chene_etroit": lambda t: bois(t, 7.0, 5.0, .30, **CHENE, noeuds=3, gerces=18, maille=.8, gris=.5, poli=.66, onde=.7),
    "frene": lambda t: bois(t, 8.0, 6.0, .30, (.47, .325, .185), (.27, .155, .075), pores=.8, gerces=5, onde=.45, poli=.44),
    "noyer": lambda t: bois(t, 3.0, .6, .48, (.225, .118, .058), (.072, .034, .019), pores=.7, noeuds=2, gerces=3, onde=1.3, poli=.42),
    "fer": lambda t: metal(t, (.27, .262, .255), (.040, .036, .034), .85, .012, .42, 1300, rouille=.62, voile=.66),
    "fonte": lambda t: metal(t, (.13, .125, .12), (.022, .019, .017), 2.4, .010, .55, 260, rouille=.35, voile=.75, grain=.002),
    "cuivre": lambda t: metal(t, (.78, .40, .235), (.150, .056, .028), 1.0, .034, .27, 1100, vert=.30, voile=.46),
    "etain": lambda t: metal(t, (.47, .455, .425), (.085, .080, .074), 1.3, .015, .33, 1700, voile=.52),
    "gobelet": gobelet, "chanvre": chanvre, "cuir": cuir, "liege": liege,
    "page0": lambda t: page(t, 0), "page1": lambda t: page(t, 1), "soupe": soupe, "cidre": cidre,
    "bout_chene": lambda t: bout(t, (.27, .165, .09), (.125, .065, .03), .36, (.45, 1.35), 4),
    "bout_rond": lambda t: bout(t, (.43, .29, .16), (.24, .135, .065), .22, (.52, .49), 4),
    "croute": croute, "etiquette": etiquette,
    "epicea": lambda t: bois(t, 30., 22., .165, (.60, .345, .125), (.37, .165, .048), pores=.15, onde=.16, poli=.24),
    "erable": lambda t: bois(t, 9.0, 3.0, .30, (.44, .175, .046), (.25, .080, .020), pores=.15, onde=.5, poli=.20, flammes=1.0),
    "ebene": lambda t: bois(t, 7.0, 3.0, .25, (.034, .025, .020), (.014, .010, .008), pores=.6, onde=.4, poli=.34),
    "buis": lambda t: bois(t, 9.0, 4.0, .20, (.40, .22, .085), (.25, .115, .038), pores=.3, onde=.5, gerces=2, poli=.28),
    "peau": peau, "peau_usee": lambda t: peau(t, True), "fut": fut,
    "laiton": lambda t: metal(t, (.72, .50, .215), (.130, .082, .034), 1.2, .008, .30, 900, vert=.20, voile=.46),
    "boyau": boyau, "rosace": rosace, "feutre": feutre,
}


def dessine(planche: str, nom: str, s: int = 2):
    z = plan(planche)[nom]
    t = Toile(z, 700 + sorted(DESSINS).index(nom), s)
    DESSINS[nom](t)
    return t.fini()


def planche(nom: str) -> dict[str, np.ndarray]:
    """BC (couleur linéaire), N (DirectX, −1 à 1), ORM."""
    BC, N, ORM = np.zeros((T, T, 3), F), np.zeros((T, T, 3), F), np.ones((T, T, 3), F)
    N[..., 2], ORM[..., 2] = 1, 0
    for n, z in plan(nom).items():
        c, nn, o, r, m = dessine(nom, n)
        y, x = int(z.y), int(z.x)
        k = (slice(y, y + c.shape[0]), slice(x, x + c.shape[1]))
        BC[k], N[k], ORM[k] = c, nn, np.dstack([o, r, m])
        for d in range(1, MARGE // 2 + 1):                       # le bord déborde, pour les petites mips
            for a, b in ((y - d, y), (y + c.shape[0] - 1 + d, y + c.shape[0] - 1)):
                if 0 <= a < T:
                    for A in (BC, N, ORM):
                        A[a, k[1]] = A[b, k[1]]
            if not z.boucle:
                for a, b in ((x - d, x), (x + c.shape[1] - 1 + d, x + c.shape[1] - 1)):
                    if 0 <= a < T:
                        for A in (BC, N, ORM):
                            A[max(y - d, 0):y + c.shape[0] + d, a] = A[max(y - d, 0):y + c.shape[0] + d, b]
    return dict(BC=BC, N=N, ORM=ORM)
