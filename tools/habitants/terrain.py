"""Où l'on peut marcher sur le quai, et par où l'on passe.

Le terrain est une grille vue de dessus, en mètres : x à l'est, y au nord. Chaque case dit si le centre d'une personne
peut s'y trouver, et à quelle distance est l'obstacle le plus proche. Les chemins ne sont pas les plus courts : une
personne évite de raser les murs, tient sa droite, laisse le milieu de la rue au héros et contourne les gens arrêtés.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from numba import njit
from scipy.ndimage import distance_transform_edt, label

EPAULES = 0.27                  # demi-largeur d'une personne qui marche
GENE = 0.45                     # en deçà de cette distance d'un mur, on s'écarte si l'on peut
DEBOUT = 0.62                   # entre les centres de deux personnes : épaules et un peu d'air
TRONC = 0.40
# ce que la boîte d'un acteur ne dit pas : on passe sous une arche, un érable ou un auvent
ARBRES = ("Passage_Erable", "Sylve_")
SAPINS = ("Jardins_Sapin",)     # leurs branches descendent jusqu'au sol : tout le rond est pris
PARTENT = ("Emprise_", "Veille_")  # les deux gardes d'avant : nos habitants prennent leur place
FLEURS = ("Jardins_Lavande",)   # on ne se tient pas debout dans un massif
RUE = 0.34                      # en mètres : plus haut que ça au-dessus de la rue, c'est le dessus d'un meuble, pas un sol
ARCHES = ("Passage_Arc",)
SANS_CORPS = ("Passage_Petales", "Passage_Pierres", "Guirlande", "Lueur", "Blason_", "Vie_", "Veille_", "Hab_", "Jardins_Lavande", "Artisan_", "Intendante")


@njit(cache=True)
def _cherche(cout, depart, arrivee, pas):
    """A* à huit directions sur une grille de coûts ; une case de coût infini est un mur. Rend la suite des cases."""
    h, w = cout.shape
    n = h * w
    g = np.full(n, np.inf)
    pere = np.full(n, -1, np.int64)
    ferme = np.zeros(n, np.uint8)
    tas_f = np.empty(8 * n + 8)
    tas_i = np.empty(8 * n + 8, np.int64)
    ay, ax = divmod(arrivee, w)
    g[depart] = 0.0
    tas_f[0], tas_i[0], t = 0.0, depart, 1
    dj = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
    di = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
    while t > 0:
        k = tas_i[0]
        t -= 1
        f, q = tas_f[t], tas_i[t]
        p = 0
        while True:                                      # descend le dernier à sa place
            c = 2 * p + 1
            if c >= t:
                break
            if c + 1 < t and tas_f[c + 1] < tas_f[c]:
                c += 1
            if tas_f[c] >= f:
                break
            tas_f[p], tas_i[p] = tas_f[c], tas_i[c]
            p = c
        tas_f[p], tas_i[p] = f, q
        if ferme[k]:
            continue
        ferme[k] = 1
        if k == arrivee:
            break
        y, x = divmod(k, w)
        for d in range(8):
            yy, xx = y + dj[d], x + di[d]
            if yy < 0 or xx < 0 or yy >= h or xx >= w:
                continue
            m = yy * w + xx
            if ferme[m] or not np.isfinite(cout[yy, xx]):
                continue
            if dj[d] and di[d] and not (np.isfinite(cout[y, xx]) and np.isfinite(cout[yy, x])):
                continue                                 # pas de passage en biais entre deux coins
            r = pas * (math.sqrt(2.0) if dj[d] and di[d] else 1.0)
            v = g[k] + r * 0.5 * (cout[y, x] + cout[yy, xx])
            if v < g[m]:
                g[m], pere[m] = v, k
                f = v + pas * math.hypot(yy - ay, xx - ax)
                p = t
                t += 1
                while p > 0:
                    c = (p - 1) // 2
                    if tas_f[c] <= f:
                        break
                    tas_f[p], tas_i[p] = tas_f[c], tas_i[c]
                    p = c
                tas_f[p], tas_i[p] = f, m
    if not ferme[arrivee]:
        return np.zeros(0, np.int64)
    L = [arrivee]
    while L[-1] != depart:
        L.append(pere[L[-1]])
    return np.array(L[::-1])


@njit(cache=True)
def _assouplit(P, libre, gens, zone_x, zone_y, pas, tours):
    """Tend le chemin comme un élastique. Les murs (`libre`, distance au plus proche) et les gens arrêtés (x, y, rayon) le repoussent."""
    h, w = libre.shape
    for _ in range(tours):
        for k in range(1, len(P) - 1):
            x = P[k, 0] + 0.45 * (0.5 * (P[k - 1, 0] + P[k + 1, 0]) - P[k, 0])
            y = P[k, 1] + 0.45 * (0.5 * (P[k - 1, 1] + P[k + 1, 1]) - P[k, 1])
            i, j = int(round((x - zone_x) / pas)), int(round((y - zone_y) / pas))
            if 1 <= i < w - 1 and 1 <= j < h - 1 and libre[j, i] < 0.30:
                gx, gy = libre[j, i + 1] - libre[j, i - 1], libre[j + 1, i] - libre[j - 1, i]
                n = math.hypot(gx, gy)
                if n > 1e-6:                             # trop près : on remonte la pente des distances
                    x += 0.5 * (0.30 - libre[j, i]) * gx / n
                    y += 0.5 * (0.30 - libre[j, i]) * gy / n
            for q in range(len(gens)):
                dx, dy = x - gens[q, 0], y - gens[q, 1]
                d = math.hypot(dx, dy)
                if 1e-6 < d < gens[q, 2]:
                    x, y = gens[q, 0] + dx / d * gens[q, 2], gens[q, 1] + dy / d * gens[q, 2]
            i, j = int(round((x - zone_x) / pas)), int(round((y - zone_y) / pas))
            if 0 <= i < w and 0 <= j < h and libre[j, i] > 0.0:
                P[k, 0], P[k, 1] = x, y                  # jamais dans un mur : sinon le point reste où il était
    return P


class Terrain:
    """Grille du quai. `libre[j, i]` : distance du centre (x, y) au plus proche endroit interdit, en mètres."""

    def __init__(self, x0, y0, pas, ouvert, sol=None):
        self.x0, self.y0, self.pas = float(x0), float(y0), float(pas)
        self.ouvert = np.asarray(ouvert, bool)
        self.h, self.w = self.ouvert.shape
        self.sol = np.full(self.ouvert.shape, 78.0) if sol is None else np.asarray(sol, float)
        bord = np.pad(self.ouvert, 1)                    # hors de la zone, on ne marche pas
        self.libre = distance_transform_edt(bord)[1:-1, 1:-1] * self.pas
        self.libre[~self.ouvert] = 0.0
        self.gene = np.where(self.ouvert, 1.0 + 1.6 * np.exp(-((self.libre - self.pas) / GENE) ** 2), np.inf)
        self.composantes, _ = label(self.ouvert, np.ones((3, 3)))
        self._fonds: dict = {}

    # ---- d'où vient la grille
    @classmethod
    def du_releve(cls, chemin):
        """Du relevé fait dans Unreal par `releve_quai.py`."""
        d = json.loads(Path(chemin).read_text(encoding="utf-8"))
        sol = np.array([[np.nan if v is None else v for v in l] for l in d["sol"]], float)
        ouvert = np.array([[c == "1" for c in l] for l in d["libre"]]) & np.isfinite(sol)
        rue = float(np.median(sol[ouvert]))
        x0, y0, pas = d["zone"][0], d["zone"][1], d["pas"]
        X, Y = np.meshgrid(x0 + np.arange(ouvert.shape[1]) * pas, y0 + np.arange(ouvert.shape[0]) * pas)
        for o in d["objets"]:
            if o["nom"].startswith(PARTENT):
                la = np.hypot(X - o["centre"][0], Y - o["centre"][1]) < 0.6 * max(min(o["dimensions"][:2]), 0.6) + EPAULES
                pres = la & ouvert & (np.abs(sol - rue) < RUE)
                if la.sum() < 60 and pres.any():
                    sol[la], ouvert[la] = float(np.median(sol[pres])), True
        ouvert &= np.abs(sol - rue) < RUE
        if "feuillage" in d:                             # la tranche à hauteur d'homme, quand le relevé l'a photographiée
            ouvert &= np.array([[c == "0" for c in l] for l in d["feuillage"]])
        for o in d["objets"]:                            # les plantes n'arrêtent pas un tracé : leur contour vient de leur boîte
            n, (x, y), (a, b) = o["nom"], o["centre"][:2], o["dimensions"][:2]
            if n.startswith(SAPINS):
                ouvert[np.hypot(X - x, Y - y) < 0.48 * max(a, b) + 0.5 * EPAULES] = False
            elif n.startswith(FLEURS):
                ouvert[np.hypot(X - x, Y - y) < 0.40 * max(a, b) + 0.5 * EPAULES] = False
            elif n.startswith(ARBRES):
                ouvert[np.hypot(X - o["position"][0], Y - o["position"][1]) < TRONC + EPAULES] = False
        quartiers, _ = label(ouvert, np.ones((3, 3)))    # ce qu'on ne peut pas rejoindre à pied depuis la rue n'est à personne
        tailles = np.bincount(quartiers.ravel())
        tailles[0] = 0
        t = cls(x0, y0, pas, quartiers == int(tailles.argmax()), sol)
        t.objets = {o["nom"]: o for o in d["objets"]}
        t.brut = ouvert
        return t

    @classmethod
    def des_positions(cls, chemin, zone=(-181.0, -16.0, -103.0, 12.0), pas=0.2, ajouts=()):
        """En attendant le relevé : les boîtes des acteurs, gonflées d'une demi-personne. Une estimation, pas une mesure."""
        A = json.loads(Path(chemin).read_text(encoding="utf-8"))["acteurs"]
        nx, ny = int(round((zone[2] - zone[0]) / pas)) + 1, int(round((zone[3] - zone[1]) / pas)) + 1
        X, Y = np.meshgrid(zone[0] + np.arange(nx) * pas, zone[1] + np.arange(ny) * pas)
        ouvert = np.ones((ny, nx), bool)
        objets = {}

        def boite(x0, x1, y0, y1, r=EPAULES):
            ouvert[(np.maximum(np.maximum(x0 - X, X - x1), 0) ** 2 + np.maximum(np.maximum(y0 - Y, Y - y1), 0) ** 2) < r * r] = False

        for a in A:
            c, s, nom = a["centre"], a["dimensions"], a["nom"]
            objets[nom] = {"nom": nom, "position": a["position"], "cap": a["cap"], "centre": c, "dimensions": s}
            if nom.startswith(SANS_CORPS) or max(s[0], s[1]) > 40 or c[2] + s[2] / 2 < 78.3 or c[2] - s[2] / 2 > 79.9:
                continue
            if nom.startswith(SAPINS):
                boite(c[0], c[0], c[1], c[1], 0.48 * max(s[0], s[1]) + 0.5 * EPAULES)
            elif nom.startswith(ARBRES):
                boite(c[0], c[0], c[1], c[1], EPAULES + TRONC)
            elif nom.startswith(ARCHES):
                for y in (c[1] - s[1] / 2 + 0.25, c[1] + s[1] / 2 - 0.25):
                    boite(c[0] - 0.3, c[0] + 0.3, y - 0.3, y + 0.3)
            else:
                boite(c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2)
        for x0, x1, y0, y1 in ajouts:
            boite(x0, x1, y0, y1)
        t = cls(zone[0], zone[1], pas, ouvert)
        t.objets = objets
        return t

    def encombre(self, meubles):
        """Le même quai avec des meubles en plus : (x, y, cap, longueur, largeur). On les contourne, on ne les traverse pas."""
        X, Y = np.meshgrid(self.x0 + np.arange(self.w) * self.pas, self.y0 + np.arange(self.h) * self.pas)
        ouvert = self.ouvert.copy()
        for x, y, cap, a, b in meubles:
            c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))
            u, v = np.abs((X - x) * c + (Y - y) * s) - a / 2, np.abs(-(X - x) * s + (Y - y) * c) - b / 2
            ouvert[np.hypot(np.maximum(u, 0), np.maximum(v, 0)) < 0.8 * EPAULES] = False
        t = Terrain(self.x0, self.y0, self.pas, ouvert, self.sol)
        t.objets, t.brut = getattr(self, "objets", {}), getattr(self, "brut", self.ouvert)
        return t

    # ---- questions simples
    def case(self, x, y):
        return int(round((y - self.y0) / self.pas)), int(round((x - self.x0) / self.pas))

    def dedans(self, j, i):
        return 0 <= j < self.h and 0 <= i < self.w

    def distance(self, x, y):
        j, i = self.case(x, y)
        return float(self.libre[j, i]) if self.dedans(j, i) else 0.0

    def hauteur(self, x, y):
        j, i = self.case(x, y)
        return float(self.sol[j, i]) if self.dedans(j, i) else float("nan")

    def proche(self, x, y, rayon=1.2, mini=0.0):
        """Le point praticable le plus proche, à moins de `rayon` ; rien si tout est bouché."""
        j, i = self.case(x, y)
        r = int(math.ceil(rayon / self.pas))
        j0, i0 = max(j - r, 0), max(i - r, 0)
        bloc = self.libre[j0:max(j + r + 1, 0), i0:max(i + r + 1, 0)]
        J, I = np.nonzero(bloc > mini)
        if not len(J):
            return None
        X, Y = self.x0 + (I + i0) * self.pas, self.y0 + (J + j0) * self.pas
        d = np.hypot(X - x, Y - y)
        k = int(d.argmin())
        return None if d[k] > rayon else (float(X[k]), float(Y[k]))

    def relies(self, a, b):
        A, B = self.case(*a), self.case(*b)
        return self.dedans(*A) and self.dedans(*B) and self.composantes[A] == self.composantes[B] != 0

    # ---- chemins
    def _fond(self, bande, droite, sens):
        """Le coût de chaque case quand personne n'est là ; gardé, car il ne dépend que du sens de la marche."""
        cle = (bande, droite, sens)
        if cle not in self._fonds:
            c = self.gene.copy()
            y = self.y0 + np.arange(self.h) * self.pas
            if bande is not None:
                c += (bande[2] * ((y > bande[0]) & (y < bande[1])))[:, None]
                if sens:
                    milieu = 0.5 * (bande[0] + bande[1])
                    c += (droite / (1.0 + np.exp(-sens * (y - milieu) / 0.6)) * (np.abs(y - milieu) < 4.5))[:, None]
            self._fonds[cle] = c
        return self._fonds[cle]

    def chemin(self, a, b, gens=(), gene=(), bande=None, droite=0.5):
        """De a à b, lissé, un point tous les 20 cm environ. Rien si b est hors d'atteinte ou si quelqu'un l'occupe.

        `gens` : ceux qui sont arrêtés, (x, y, distance à garder) ; `gene` : ce qu'il vaut mieux éviter, (x, y, rayon, poids).
        `bande` : (y bas, y haut, poids), le milieu de la rue laissé au héros ; `droite` : ce que coûte le mauvais côté de la rue."""
        ja, jb = self.case(*a), self.case(*b)
        if not self.dedans(*ja) or not self.dedans(*jb):
            return None
        G = []
        for x, y, r in gens:
            if math.hypot(b[0] - x, b[1] - y) < r - 0.05:
                return None
            r = min(r, math.hypot(a[0] - x, a[1] - y) - 0.02)    # on peut toujours s'éloigner de qui nous serre
            if r > 0.1:
                G.append((x, y, r))
        c = self._fond(bande, droite, 0 if abs(b[0] - a[0]) < 6.0 else 1 if b[0] > a[0] else -1).copy()
        for x, y, r, poids in [(*g, math.inf) for g in G] + list(gene):
            j, i = self.case(x, y)
            k = int(math.ceil(r / self.pas)) + 1
            j0, j1, i0, i1 = max(j - k, 0), min(j + k + 1, self.h), max(i - k, 0), min(i + k + 1, self.w)
            if j0 >= j1 or i0 >= i1:
                continue
            d = np.hypot(self.x0 + np.arange(i0, i1)[None] * self.pas - x, self.y0 + np.arange(j0, j1)[:, None] * self.pas - y)
            if math.isinf(poids):
                c[j0:j1, i0:i1][d < r] = np.inf
            else:
                c[j0:j1, i0:i1] += poids * np.exp(-((d / r) ** 2) * 2)
        for j, i in (ja, jb):                            # on peut toujours quitter ou rejoindre sa place
            z = c[max(j - 1, 0):j + 2, max(i - 1, 0):i + 2]
            z[~np.isfinite(z)] = 4.0
        k = _cherche(c, ja[0] * self.w + ja[1], jb[0] * self.w + jb[1], self.pas)
        if not len(k):
            return None
        P = np.stack([self.x0 + (k % self.w) * self.pas, self.y0 + (k // self.w) * self.pas], 1)
        P[0], P[-1] = a, b
        if len(P) < 3:
            return np.array([a, b], float)
        return _assouplit(P, self.libre, np.array(G, float).reshape(-1, 3), self.x0, self.y0, self.pas, 60)
