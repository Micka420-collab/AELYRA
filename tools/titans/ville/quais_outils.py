# SPDX-License-Identifier: GPL-3.0-or-later
"""La boîte à outils des quais d'Ostrelle : mesures communes, os, câbles, lames, lanternes, et les petites choses d'un quai.

Tout ce qui sert à deux pièces ou plus est ici, pour que le ponton, la passerelle, les nacelles et la barque aient la même main.
"""
from __future__ import annotations

from contextlib import contextmanager
import math

import bpy  # noqa: F401  (mathutils, dont la forge a besoin, n'existe qu'une fois bpy chargé)
import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, lisser, rotation, unitaire
from ..commun.matieres import MATIERES

S = kit.OSTRELLE
PI, TAU = math.pi, 2 * math.pi

# ------------------------------------------------------------------ les mesures dont d'autres dépendent
LARGEUR, LONGUEUR = 24.0, 95.0                 # le ponton
LIBRE = 14.0                                   # le passage central, que rien n'encombre sous 4,5 m
INCRUSTE = (0.010, 0.016, 0.022, 0.028)        # les hauteurs des incrustations d'un plancher, de la première couche à la quatrième
MATS = tuple(-14.5 - 20.0 * k for k in range(5))   # les mâts-lanternes, tous les vingt mètres exactement
NACELLE_Y, NACELLE_X, OUVERTURE = -86.0, 17.0, 10.0
VOIES, ECART = (-3.6, 3.6), 1.1                # axes des deux voies, écart des filets de laiton (celui de kit.rail)
COUPES = (0.0, -24.5, -64.5, -95.0)            # où le ponton se coupe en trois actifs
SEGMENT, SEGMENTS = 9.0, 5                     # la passerelle : cinq pièces de neuf mètres
DEBATTEMENT = 16.0                             # degrés permis à chaque articulation

# L'os des quais est le calcaire lisse teinté d'ivoire, comme dans les rues : la matière `corne` est cadrée pour un Titan (24 m par
# répétition) et ne peut pas s'éclaircir, la teinte ne sachant que multiplier.
MAT_OS = "calcaire_lisse"
OS, OS_VIEUX, BRONZE, LAITON = "#FFF8E8", "#DCCBA8", "#A9A69E", "#FFFFFF"
SERRAGE = {"laiton": (0.28, 1.7)}              # le martelage du laiton, couché dans le fil : du métal tourné et brossé, à la taille de nos ferrures
EMAUX = ("#2F4A5E", "#3E6F7E", "#27404F", "#4C8288", "#35566B")      # les écailles bleu-vert
INDIGO, CREME = S.toiles
BOIS = "#F0DCCB"
CARRE6 = [(math.cos(a), math.sin(a)) for a in np.arange(6) / 6 * TAU + PI / 6]


# ------------------------------------------------------------------------------------------------ outils
@contextmanager
def tirage(f: Forge, graine: int):
    """Un hasard à part, le même à chaque niveau de détail : sans lui, une caisse changerait de place en s'éloignant."""
    garde, f.alea = f.alea, np.random.default_rng(graine)
    try:
        yield f
    finally:
        f.alea = garde


@contextmanager
def patine(f: Forge, fonction):
    """Multiplie la couleur de tout ce qui est posé dedans par fonction(P[n, 3]) -> facteur, dans le repère de l'objet."""
    debut = len(f.lots)
    yield f
    for k in range(debut, len(f.lots)):
        p, n, uv, c, m = f.lots[k]
        q = np.asarray(fonction(p.reshape(-1, 3)), float).reshape(p.shape[:2] + (-1,))
        f.lots[k] = (p, n, uv, np.concatenate([np.clip(c[..., :3] * q, 0, 1), c[..., 3:]], 2), m)


@contextmanager
def etire(f: Forge, k=(0.20, 1.0)):
    """Étire la matière le long du fil : sur un câble, le martelage du laiton devient des brins."""
    n = len(f.lots)
    yield f
    for i in range(n, len(f.lots)):
        p, nn, uv, c, m = f.lots[i]
        f.lots[i] = (p, nn, uv * k, c, m)


def _feuilles(p: np.ndarray) -> np.ndarray:
    """Les faces des morceaux ouverts, une voile, une bannière, par opposition aux volumes fermés, un coussin, un sac : vrai si le morceau a une arête libre."""
    q = np.round(p * 5000).astype(np.int64)
    n, k = p.shape[:2]
    aretes: dict = {}
    for i in range(n):
        for j in range(k):
            a, b = tuple(q[i, j]), tuple(q[i, (j + 1) % k])
            aretes.setdefault((a, b) if a < b else (b, a), []).append(i)
    chef = list(range(n))

    def tete(i):
        while chef[i] != i:
            i = chef[i]
        return i
    for faces in aretes.values():
        for i in faces[1:]:
            chef[tete(i)] = tete(faces[0])
    libres = {tete(faces[0]) for faces in aretes.values() if len(faces) == 1}
    return np.array([tete(i) in libres for i in range(n)], bool)


def fondre(f: Forge, vers: dict | str, sauf=()) -> Forge:
    """Réunit des matières en gardant leur couleur moyenne. `vers` : {ancienne: nouvelle}, ou un seul nom pour tout réunir."""
    plan = vers if isinstance(vers, dict) else {n: vers for n in f.noms if n not in sauf and n != vers}
    noms, lots = [], []
    for p, n, uv, c, m in f.lots:
        a = f.noms[m]
        b = plan.get(a, a)
        if a != b:
            c = c.copy()
            c[..., :3] = np.clip(c[..., :3] * lineaire(MATIERES[a]["secours"]) / lineaire(MATIERES[b]["secours"]), 0, 1)
            uv = uv * MATIERES[a]["taille_m"] / MATIERES[b]["taille_m"]
        if b not in noms:
            noms.append(b)
        lots.append((p, n, uv, c, noms.index(b)))
        if a != b and MATIERES[a].get("deux_faces") and not MATIERES[b].get("deux_faces"):
            o = _feuilles(p)                       # la toile se voyait des deux côtés, la nouvelle matière non : on lui rend son envers
            if o.any():
                lots.append(((p[o] - 0.015 * n[o])[:, ::-1], -n[o][:, ::-1], uv[o][:, ::-1], c[o][:, ::-1], noms.index(b)))
    f.lots, f.noms, f._mat = lots, noms, 0
    return f


def melange(vers: str, *parts) -> np.ndarray:
    """La teinte à donner à la matière `vers` pour qu'une grande face ait, de loin, la couleur moyenne de ce qu'elle remplace.
    `parts` : (poids, matière, teinte). La brique, le volet et le bois d'un flanc deviennent un seul aplat, et le flanc ne change pas de couleur."""
    c = sum(p * lineaire(MATIERES[m]["secours"]) * lineaire(t) for p, m, t in parts) / sum(p for p, _, _ in parts)
    return np.clip(c / lineaire(MATIERES[vers]["secours"]), 0, 1)


def apparente(matiere: str, couleur) -> np.ndarray:
    """La teinte à donner à `matiere` pour qu'elle se voie de cette couleur."""
    return np.clip(lineaire(couleur) / lineaire(MATIERES[matiere]["secours"]), 0, 1)


ENSEIGNES = {"courrier": ("#252B45", "#D3B88E", 0.40), "reviens_vite": ("#282B43", "#C69C56", 0.29), "caravane": ("#2E314C", "#CDAA74", 0.41)}          # dans l'atlas : le champ, le motif, la part qu'il couvre


def enseigne_de_loin(f: Forge, dessin: str, centre, taille, l: float, faces=(-1,)):
    """Une enseigne sans son image : une planche couleur du champ, et au milieu un carré couleur du motif, grand comme lui. La moyenne reste la même,
    et l'on voit encore que c'est une enseigne. `taille` : la planche, qui se lit par son côté mince ; `l` : le côté de l'image ; `faces` : -1, 1 ou les deux."""
    champ, motif, part = ENSEIGNES[dessin]
    centre, taille = np.asarray(centre, float), np.asarray(taille, float)
    f.matiere("toile", apparente("toile", champ))
    f.boite(centre, taille, 0)
    f._teinte = apparente("toile", motif)
    k = int(np.argmin(taille))
    u, v = (np.eye(3)[i] * l * math.sqrt(part) / 2 for i in range(3) if i != k)
    for s in faces:
        c, axe = centre + np.eye(3)[k] * s * (taille[k] / 2 + 0.004), np.eye(3)[k] * s
        q = [c - u - v, c + u - v, c + u + v, c - u + v]
        f.polygone(q if np.cross(u, v) @ axe > 0 else q[::-1])


def base_vers(z, x=None) -> np.ndarray:
    """Une base directe dont la troisième colonne suit `z`."""
    z = unitaire(z)
    x = np.asarray((1.0, 0, 0) if x is None else x, float)
    x = x - z * np.dot(x, z)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross((0, 1.0, 0), z)
        if np.linalg.norm(x) < 1e-4:
            x = np.cross((0, 0, 1.0), z)
    x = unitaire(x)
    return np.stack([x, np.cross(z, x), z], 1)


class Os:
    """Un os : sa ligne, ses rayons et son repère, pour le couper où l'on veut et y serrer des colliers.

    `rayons` : un par point. `plat` : largeur rapportée à la hauteur de la section. `crete` : arête du dessus, là où
    s'attachent les tendons. `noeuds` : [(part, force, mètres)], les renflements des articulations."""

    def __init__(self, points, rayons, plat=0.80, haut=(0, 0, 1), crete=0.10, noeuds=(), fin=240):
        p = np.asarray(points, float)
        self.q = lisser(p, fin)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        self.t = np.linspace(0, 1, fin)
        self.r, self.plat, self.crete, self.noeuds = np.interp(self.t, s / s[-1], np.broadcast_to(np.asarray(rayons, float), len(p))), plat, crete, tuple(noeuds)
        self.longueur = float(np.linalg.norm(np.diff(self.q, axis=0), axis=1).sum())
        self.poses = []                                    # les anneaux des morceaux posés, pour que les colliers les suivent
        d = unitaire(np.gradient(self.q, axis=0))
        v = unitaire(np.asarray(haut, float) - d[0] * np.dot(haut, d[0]))
        vs = [v]
        for i in range(1, fin):
            v = unitaire(v - d[i] * np.dot(v, d[i]))
            vs.append(v)
        self.d, self.v = d, np.array(vs)

    def _lire(self, a, t):
        return np.stack([np.interp(t, self.t, a[:, k]) for k in range(3)], -1)

    def en(self, t):
        return self._lire(self.q, t)

    def rayon(self, t):
        r = np.interp(t, self.t, self.r)
        for c, force, large in self.noeuds:
            r = r * (1 + force * np.exp(-((np.asarray(t) - c) * self.longueur / large) ** 2))
        return r

    def vers(self, t):
        return unitaire(self._lire(self.d, t))

    def a(self, axe: int, valeur: float) -> float:
        """Où l'os passe un plan : la part de sa longueur, pour un os qui avance toujours dans le même sens."""
        x = self.q[:, axe]
        return float(np.interp(valeur, x, self.t) if x[-1] > x[0] else np.interp(-valeur, -x, self.t))

    def _section(self, n):
        """Un ovale qui porte une arête en haut et un léger creux de chaque côté."""
        a = np.arange(n) / n * TAU
        e = np.minimum(a, TAU - a)
        r = 1 + self.crete * np.exp(-(e / 0.34) ** 2) - 0.45 * self.crete * np.exp(-((e - 1.0) / 0.42) ** 2)
        return [(x, y) for x, y in zip(-np.sin(a) * r, np.cos(a) * r)]

    def poser(self, f: Forge, t0=0.0, t1=1.0, cotes=10, pas=3.0, bouts=True, matiere=MAT_OS, teinte=OS):
        d = f.detail
        m = max(3, round(self.longueur * (t1 - t0) / (pas * (1, 1.9, 3.6, 7)[d])) + 1)
        t = np.linspace(t0, t1, m)
        if d == 0 and self.noeuds:
            plus = [c + k * large / self.longueur for c, _, large in self.noeuds for k in (-1.7, -0.8, 0, 0.8, 1.7)]
            t = np.array(sorted([x for x in t if min(abs(x - y) for y in plus) > 0.4 * pas / self.longueur or x in (t0, t1)] + [x for x in plus if t0 + 1e-3 < x < t1 - 1e-3]))
        m0 = len(t)
        n = max((5, 5, 4, 3)[d], round(cotes / (1, 1.6, 2.4, 3)[d]))
        f.matiere(matiere, teinte)
        # Tout se lit sur l'os entier : deux morceaux coupés au même endroit ont exactement le même anneau, la même lumière et le même grain.
        r, e = self.rayon(t), 0.01 / self.longueur
        pente = (self.rayon(t + e) - self.rayon(t - e)) / 0.02
        p, axe, v = self.en(t), self.vers(t), self._lire(self.v, t)
        v = unitaire(v - axe * np.sum(v * axe, 1, keepdims=True))
        u, sec = np.cross(v, axe), np.array(self._section(n)) * (self.plat, 1.0)
        A = p[:, None] + (u[:, None] * sec[None, :, 0:1] + v[:, None] * sec[None, :, 1:2]) * r[:, None, None]
        self.poses.append((t, A))
        c = np.roll(sec, -1, 0) - np.roll(sec, 1, 0)
        c = unitaire(np.stack([c[:, 1], -c[:, 0]], 1))
        N = unitaire(u[:, None] * c[None, :, 0:1] + v[:, None] * c[None, :, 1:2] - axe[:, None] * pente[:, None, None])
        # Le grain de la pierre, couché et étiré dans le fil de l'os.
        tours = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(sec, -1, 0) - sec, axis=1))]) * float(self.r.mean())
        G = np.stack(np.broadcast_arrays(0.40 * self.longueur * t[:, None], 1.3 * tours[None]), -1) + float(np.abs(self.q[0]).sum() * 7.31 % 3)
        i, k = np.arange(n), (np.arange(n) + 1) % n
        coins = lambda X, q=k: np.stack([X[:-1][:, i], X[:-1][:, q], X[1:][:, q], X[1:][:, i]], 2)
        f.poser(coins(A).reshape(-1, 4, 3), coins(N).reshape(-1, 4, 3), coins(G, i + 1).reshape(-1, 4, 2))
        for j, sens, ferme in zip((0, m0 - 1), (-1, 1), np.broadcast_to(bouts, 2)):          # `bouts` : les deux, aucun, ou (celui d'entrée, celui de sortie)
            if not ferme:
                continue
            f.poser(A[j][::sens][None], np.broadcast_to(axe[j] * sens, (n, 3))[None], (sec * r[j])[::sens][None])
        return self

    def collier(self, f: Forge, t, large=0.5, epais=0.07, cotes=10, matiere="laiton", teinte=BRONZE, simple=False):
        """Un collier de bronze serré sur l'os, un peu plus fort en son milieu."""
        if f.detail >= 3:
            return
        f.matiere(matiere, teinte)
        for ts, A in self.poses if f.detail else ():
            if ts[0] - 1e-6 <= t <= ts[-1] + 1e-6:
                return self._collier_de_loin(f, ts, A, t, large, epais)
        p, d, r, v = self.en(t), self.vers(t), float(self.rayon(t)) * (1 + 0.5 * self.crete), self._lire(self.v, t)
        # Un anneau se referme toujours dans l'os, sous les méplats de sa section : ouvert, on verrait au travers.
        b = -0.015 - 0.09 * r
        if f.detail == 2:
            c, e = (-0.5, 0.5), (epais, epais)
        elif f.detail:
            c, e = (-0.5, 0.0, 0.5), (b, epais * 1.1, b)
        elif simple:
            c, e = (-0.5, -0.32, 0.32, 0.5), (b, epais, epais, b)
        else:
            c, e = (-0.5, -0.42, -0.16, 0.16, 0.42, 0.5), (b, epais * 0.7, epais, epais, epais * 0.7, b)
        f.tube([p + d * large * k for k in c], [((r + x) * self.plat + (1 - self.plat) * x, r + x) for x in e], cotes, haut=v, bouts=False)

    def _collier_de_loin(self, f: Forge, ts, A, t, large, epais):
        """De loin, l'os n'a plus que quelques pans et quelques anneaux : un cercle s'y perdrait par endroits. Le collier prend ces pans-là, un peu plus grands."""
        c, e = ((-0.5, 0.0, 0.5), (-0.012, epais * 1.1, -0.012)) if f.detail == 1 else ((-0.5, 0.5), (epais, epais))
        demi = large / 2 / self.longueur
        x = min(max(t, ts[0] + demi), ts[-1] - demi) + 2 * demi * np.array(c)          # tout entier sur le morceau posé
        j = np.clip(np.searchsorted(ts, x, side="right") - 1, 0, len(ts) - 2)
        w = np.clip((x - ts[j]) / (ts[j + 1] - ts[j]), 0, 1)[:, None, None]
        R = A[j] * (1 - w) + A[j + 1] * w
        axe = unitaire(R[-1].mean(0) - R[0].mean(0))
        O = R - R.mean(1, keepdims=True)
        O = unitaire(O - (O @ axe)[..., None] * axe)
        P, n = R + O * np.array(e)[:, None, None], A.shape[1]
        i, k = np.arange(n), (np.arange(n) + 1) % n
        tour = np.concatenate([[0], np.cumsum(np.linalg.norm(P[0, k] - P[0], axis=1))])
        for a in range(len(c) - 1):
            b, pente = a + 1, (e[a + 1] - e[a]) / ((c[a + 1] - c[a]) * large)
            N = [unitaire(O[z] - axe * pente) for z in (a, b)]
            g = [np.stack([tour, np.full(n + 1, c[z] * large)], 1) for z in (a, b)]
            f.poser(np.stack([P[a][i], P[a][k], P[b][k], P[b][i]], 1), np.stack([N[0][i], N[0][k], N[1][k], N[1][i]], 1), np.stack([g[0][i], g[0][i + 1], g[1][i + 1], g[1][i]], 1))


def cable(f: Forge, a, b, r=0.03, fleche=0.0, cotes=5, n=7, matiere="laiton", teinte=BRONZE):
    """Un câble ou une corde entre deux points. `fleche` : de combien il pend en son milieu."""
    if f.detail >= 3:
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = 2 if fleche == 0 else max(3, int(n / (1 + f.detail)))
    t = np.linspace(0, 1, m)[:, None]
    f.matiere(matiere, teinte)
    with etire(f):
        f.tube(a + (b - a) * t - np.array([0, 0, 1.0]) * fleche * 4 * t * (1 - t), r, cotes, bouts=False)


def fleche_en(f: Forge, t, n=7) -> float:
    """De combien pend, à la fraction t, le câble de `cable` tel qu'il est vraiment tracé : une ligne brisée, plus tendue de loin."""
    q = np.linspace(0, 1, max(3, int(n / (1 + f.detail))))
    return float(np.interp(t, q, 4 * q * (1 - q)))


def lames(f: Forge, rect, z=0.0, fil="x", bombe=0.10, ecart=0.10, joint=0.0, jeu=0.004):
    """Des lames ou des dalles posées à plat : rect[n, 4] = x0, x1, y0, y1. Une face, une teinte et un léger bombé chacune.
    `jeu` : de combien leur hauteur varie. Ce qui passe par-dessus des lames se pose sans jeu, au moins 5 mm plus haut que lui (`INCRUSTE`) :
    deux surfaces presque confondues scintillent."""
    r = np.asarray(rect, float).reshape(-1, 4)
    if not len(r):
        return
    x0, x1, y0, y1 = r[:, 0] + joint / 2, r[:, 1] - joint / 2, r[:, 2] + joint / 2, r[:, 3] - joint / 2
    k = len(r)
    z = np.broadcast_to(np.asarray(z, float), k) + f.alea.uniform(-1, 1, k) * jeu * (f.detail == 0)
    P = np.stack([np.stack([x0, y0, z], 1), np.stack([x1, y0, z], 1), np.stack([x1, y1, z], 1), np.stack([x0, y1, z], 1)], 1)
    sx, sy = np.array([-1, 1, 1, -1.0]), np.array([-1, -1, 1, 1.0])
    b = bombe if f.detail == 0 else 0
    N = unitaire(np.stack([np.tile(sx * b * (0.25 if fil == "x" else 1), (k, 1)), np.tile(sy * b * (0.25 if fil == "y" else 1), (k, 1)), np.ones((k, 4))], 2))
    dec = f.alea.uniform(0, 5, (k, 1, 2))
    UV = (P[..., (0, 1)] if fil == "x" else P[..., (1, 0)]) + dec
    T = np.repeat((f._teinte * f.alea.uniform(1 - ecart, 1, (k, 1)))[:, None], 4, 1)
    f.poser(P, N, UV, teinte=T)


def aire_tour(profil, n) -> float:
    """L'aire du flanc d'une révolution à n pans, telle que `Forge.tour` la trace."""
    p, c, a = np.asarray(profil, float), 2 * math.sin(PI / n), math.cos(PI / n)
    return sum(n * c * (p[i, 0] + p[i + 1, 0]) / 2 * math.hypot(p[i + 1, 1] - p[i, 1], (p[i + 1, 0] - p[i, 0]) * a) for i in range(len(p) - 1))


def papier_moyen(f: Forge, p, r, z, aire, bague=True):
    """Une lanterne de papier au niveau 1 : un tonneau à six pans entre deux bagues, ou, pour les petites, un ventre à cinq pans qui se ferme
    lui-même. Elle garde sa forme de lanterne et l'`aire` lumineuse de celle qu'elle remplace."""
    if not bague:
        pr = np.array([(0, -z), (0.94 * r, -0.42 * z), (0.94 * r, 0.42 * z), (0, z)])
        f.tour(pr * math.sqrt(aire / aire_tour(pr, 5)), 8, p, seuil=75)
        return
    pr = np.array([(0.46 * r, -z), (r, -0.36 * z), (r, 0.36 * z), (0.46 * r, z)])
    pr *= math.sqrt(aire / aire_tour(pr, 6))
    f.tour(pr, 11, p, seuil=75)
    f.matiere("laiton", BRONZE)
    b, h = pr[-1]
    f.tour([(0, -h - 0.05), (b, -h)], 11, p, seuil=75)
    f.tour([(b, h), (0, h + 0.05)], 11, p, seuil=75)


def lueur(f: Forge, p, aire, teinte=None, elance=1.05):
    """De loin, une lanterne n'est plus qu'un éclat : un fuseau à quatre pans, de même aire que ce qu'il remplace. La nuit garde ainsi
    toute sa lumière d'un niveau de détail à l'autre. `elance` : la demi-hauteur, comptée en rayons."""
    f.matiere("verre_chaud", *(() if teinte is None else (teinte,)))
    r = math.sqrt(aire / (4 * math.sqrt(2 * elance ** 2 + 1)))
    f.tour([(0, -elance * r), (r, 0), (0, elance * r)], 4, p, seuil=179, facettes=True)


def fanal(f: Forge, p, h=0.62, nom="Lumiere", pans=6, chaine=0.0):
    """La lanterne du kit en trois matières et cent quatre-vingts triangles : on en pose beaucoup. `p` : le centre de sa base."""
    r = h * 0.34
    with f.repere(p):
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (0, 0, h * 0.42))
        verre, nu = [(r * 0.80, 0.10 * h), (r * 0.92, 0.70 * h)], 0.76          # les montants cachent un quart du verre : sans eux, il éclaire d'autant moins
        if f.detail >= 3:
            return lueur(f, (0, 0, 0.42 * h), aire_tour(verre, pans) * nu)
        f.matiere("verre_chaud", np.ones(3) * (nu if f.detail else 1))
        f.tour(verre, pans, facettes=True)
        f.matiere("laiton", BRONZE)
        if f.detail == 2:
            f.tour([(r * 1.3, 0.70 * h), (0, 1.02 * h)], pans, facettes=True)
            f.tour([(0, 0.05 * h), (r * 0.9, 0.09 * h)], pans)              # son fond : on regarde souvent les quais d'en bas
            return
        f.tour([(r * 0.96, 0.69 * h), (r * 1.34, 0.735 * h), (r * 0.74, 0.83 * h), (r * 0.26, 0.95 * h), (0, 1.05 * h)], pans, facettes=True)
        f.tour([(0, -0.05 * h), (r * 0.98, 0.03 * h), (r * 0.98, 0.09 * h), (r * 0.80, 0.115 * h)], pans, facettes=True)
        if f.detail == 0:
            f.matiere("bois_sombre")
            for k in range(pans):
                a = TAU * k / pans
                c, s = math.cos(a), math.sin(a)
                f.tube([(c * r * 0.81, s * r * 0.81, 0.09 * h), (c * r * 0.93, s * r * 0.93, 0.72 * h)], 0.030 * h, 4, bouts=False)
            f.tour([(r * 0.87, 0.385 * h), (r * 0.93, 0.40 * h), (r * 0.89, 0.43 * h)], pans, facettes=True)
        if chaine:
            f.matiere("laiton", BRONZE)
            f.tube([(0, 0, 1.0 * h), (0, 0, 1.0 * h + chaine)], 0.018, 4, bouts=False)


def lampion(f: Forge, p, r=0.30, h=0.62, teinte="#FFE9C8", pans=8, nom=None, bague=True, poids=1.0):
    """Une lanterne de papier plissé, renflée. `p` : son centre. `poids` : combien de lanternes elle remplace, de loin."""
    p = np.asarray(p, float)
    if nom:
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", p)
    z = h / 2
    pr = [(0.42 * r, -z), (0.84 * r, -0.62 * z), (r, 0), (0.84 * r, 0.62 * z), (0.42 * r, z)]
    pr = pr if bague else [(0, -z), *pr, (0, z)]                       # sans bague, le papier se ferme lui-même : on passe dessous
    aire = aire_tour(pr, pans) * poids
    if f.detail >= 2:
        return lueur(f, p, aire, teinte, z / r)
    f.matiere("verre_chaud", teinte)
    if f.detail:
        return papier_moyen(f, p, r, z, aire, bague)
    f.tour(pr, pans, p, seuil=75)
    if bague:
        f.matiere("laiton", BRONZE)
        b = 0.42 * r * (1 + 0.03 / (0.38 * z)) + 0.002                # le rayon du papier, trois centimètres plus bas que sa bouche
        for s in (-1, 1):
            f.tour([(b, -0.03), (b * 0.88, 0.035), (0, 0.05)] if s > 0 else [(0, -0.05), (b * 0.88, -0.035), (b, 0.03)], pans, p + (0, 0, s * z))


def fourchette(f: Forge, p, tour=0.0):
    """Le pied d'une barrière : l'os de voeu d'un grand oiseau, ses deux branches écartées selon Y. L'axe du bras passe à 1,02 m."""
    d = f.detail
    with f.repere(p, tour):
        f.matiere(MAT_OS, OS)
        if d >= 2:
            f.boite((0, 0, 0.55), (0.10, 0.36, 1.10), 0, sans=("-z",))
        else:
            Os([(0, 0, 0), (0, 0, 0.09), (0, 0, 0.20)], [0.15, 0.10, 0.085], 0.8, haut=(1, 0, 0)).poser(f, cotes=8, pas=0.12)
            for s in (-1, 1):
                Os([(0, s * 0.02, 0.16), (0, s * 0.15, 0.30), (0, s * 0.215, 0.60), (0, s * 0.185, 0.90), (0, s * 0.20, 1.14)], [0.075, 0.062, 0.050, 0.056, 0.030], 0.85, haut=(1, 0, 0)).poser(f, cotes=7, pas=0.16)
        f.volume((0, 0, 0.57), (0.26, 0.50, 1.14))


def guirlande(f: Forge, a, b, fleche=1.2, n=6, r=0.24, teintes=("#FFE9C8", "#FFC98A", "#FFB59A", "#FFF3DE"), graine=3, phase=0):
    """Une corde de lanternes de papier entre deux points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if f.detail < 3:
        cable(f, a, b, 0.018, fleche, 3, 9)
    n, toutes = max(2, n // 2) if f.detail >= 2 else n, n          # de loin, une lumière sur deux, deux fois plus forte
    for k in range(n):
        t = (k + 0.5) / n
        q = a + (b - a) * t - np.array([0, 0, 1.0]) * (fleche * fleche_en(f, t, 9) + r * 1.05)
        lampion(f, q, r * (1.0 if (k + phase) % 2 else 0.86), r * 2.1, teintes[(k + phase) % len(teintes)], bague=False, poids=toutes / n)


def bouton(f: Forge, p, r=0.07, matiere="laiton", teinte=LAITON, n=6):
    """Le bouton de laiton qui finit un poteau."""
    if f.detail:
        return
    f.matiere(matiere, teinte)
    f.tour([(r, 0), (r * 0.5, 0.5 * r), (r * 0.95, 1.4 * r), (0, 2.2 * r)], n, p)


def rambarde(f: Forge, a, b, h=1.1, pas=2.5, teinte="#F0DCCB", debut=True, fin=True, retrait=0.0):
    """La rambarde des quais : lisse de bois, poteaux à bouton, barreaux droits. Légère : on en pose cent soixante-dix mètres.
    `retrait` : de combien la main courante part après `a`, pour buter contre celle d'un angle au lieu de se confondre avec elle."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    lo = float(np.linalg.norm(b - a))
    n = max(1, round(lo / pas))
    d, z = (b - a) / lo, np.array([0, 0, 1.0])
    ax = kit._axe(d)
    f.matiere("bois_sombre", teinte)
    if f.detail >= 3:                      # de très loin, un seul trait, haut comme tout le bois qu'elle a : le jour passe dessous
        f.boite((a + b) / 2 + z * h * 0.84, (lo, 0.05, h * 0.32), base=ax, sans=("-z", "+x", "-x"))
        return
    m = max(1, round(lo / 5)) if f.detail == 0 else 1
    f.tube([a + (b - a) * (k / m if k else retrait / lo) + z * h for k in range(m + 1)], [(0.085, 0.055)] * (m + 1), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, seuil=30)
    if f.detail == 2:                      # les poteaux et les barreaux couvrent un cinquième du vide : une lisse en tient lieu
        f.boite((a + b) / 2 + z * h * 0.46, (lo, 0.04, h * 0.20), base=ax, sans=("-z", "+x", "-x"))
        return
    f.tube([a + (b - a) * k / m + z * 0.16 for k in range(m + 1)], [(0.04, 0.045)] * (m + 1), section=kit.CARRE, bouts=f.detail == 0 and not (debut and fin))
    poteaux = [k for k in range(n + 1) if (k or debut) and (k < n or fin)]
    for k in poteaux:
        q = a + d * lo * k / n
        f.matiere("bois_sombre", teinte)
        f.boite(q + z * h * 0.53, (0.15, 0.15, h * 1.06), 0, fil="z", base=ax, sans=("-z",))
        bouton(f, q + z * h * 1.06, 0.085)
    f.matiere("bois_sombre", teinte)
    m = 6 if f.detail == 0 else 2          # barreaux par travée
    for k in range(n):
        for j in range(1, m + 1):
            q = a + d * lo * (k + j / (m + 1)) / n
            f.boite(q + z * (0.16 + (h - 0.16) / 2), (0.045, 0.045, h - 0.2), 0, fil="z", base=ax, sans=("-z", "+z"))


def dans(y, y0, y1):
    """La ligne y appartient-elle à la pièce qui va de y0 (côté ville) à y1 (côté large) ? Une coupe revient à la pièce du large."""
    return y1 + 1e-6 < y <= y0 + 1e-6


# ------------------------------------------------------------------------------------------------ petites choses des quais
def caisse(f: Forge, p, t=(1.0, 0.8, 0.75), tour=0.0, teinte="#E9D3B8", cercle=True, fond=False):
    """Une caisse de bois cerclée de bronze. `p` : le milieu de son dessous. `fond` : pour celles que l'on voit d'en bas."""
    with f.repere(p, tour):
        f.matiere("bois_clair", teinte)
        f.boite((0, 0, t[2] / 2), t, 0.02 if f.detail == 0 else 0, sans=() if fond else ("-z",))
        if cercle and f.detail == 0:
            f.matiere("bois_sombre", "#E2CDBE")
            for s in (-1, 1):
                f.boite((s * t[0] * 0.40, 0, t[2] / 2 + 0.012), (0.09, t[1] + 0.05, t[2] + 0.025), 0, sans=("-z",))


def malle(f: Forge, p, l=1.0, tour=0.0, teinte="#C98F6A", h=0.55):
    """Une malle à couvercle bombé, sangles et coins de laiton."""
    with f.repere(p, tour):
        e = l * 0.55
        n = 6 if f.detail == 0 else 2
        f.matiere("bois_sombre", teinte)
        coupe = [(-e / 2, 0), (e / 2, 0), (e / 2, h * 0.62)] + [(e / 2 * math.cos(a), h * 0.62 + h * 0.38 * math.sin(a)) for a in np.linspace(0, PI, n + 1)[1:-1]] + [(-e / 2, h * 0.62)]
        f.prisme(coupe, -l / 2, l / 2, 0, base=base_vers((1, 0, 0), (0, 1, 0)))
        if f.detail == 0:
            f.matiere("laiton", "#E8C9A0")
            for x in (-l * 0.30, l * 0.30):
                f.prisme([(a * 1.03, b * 1.025 + 0.005) for a, b in coupe], x - 0.035, x + 0.035, 0, base=base_vers((1, 0, 0), (0, 1, 0)), sans=("bas", "haut"))
            f.boite((0, -e / 2 - 0.012, h * 0.60), (0.13, 0.03, 0.15), 0, sans=("+y",))


def sac(f: Forge, p, r=0.30, h=0.62, teinte="#D9C6A0", matiere="toile", couche=0.0):
    """Un sac noué. `couche` : degrés dont il penche."""
    n = 8 if f.detail == 0 else 5
    with f.repere(p, base=rotation("x", math.radians(couche))):
        f.matiere(matiere, teinte)
        f.tour([(0, 0.0)] * (couche != 0) + [(r * 0.70, 0.0), (r, h * 0.22), (r * 0.92, h * 0.55), (r * 0.40, h * 0.82), (r * 0.22, h * 0.88), (r * 0.42, h), (0, h * 0.95)], n, seuil=70)


def tonneau(f: Forge, p, r=0.38, h=0.95, teinte="#F0DCCB"):
    with f.repere(p):
        f.matiere("bois_sombre", teinte)
        f.tour([(r * 0.82, 0), (r, h * 0.5), (r * 0.82, h), (0, h * 0.97)], 10, seuil=60)
        if f.detail == 0:
            f.matiere("laiton", BRONZE)
            for z in (0.16, 0.36, 0.66, 0.86):
                a = [r * (1 - 0.18 * abs(2 * t - 1)) + 0.006 for t in (z - 0.03 / h, z + 0.03 / h)]          # les douelles sont droites, du bout au ventre
                f.tour([(a[0], h * z - 0.03), (a[1], h * z + 0.03)], 10)


def banc(f: Forge, p, l=2.2, tour=0.0, teinte="#F0DCCB", dossier=False):
    """Un banc : deux pieds d'os, une assise un peu creusée."""
    with f.repere(p, tour):
        f.matiere("bois_sombre", teinte)
        f.boite((0, 0, 0.46), (l, 0.46, 0.08), 0.02 if f.detail == 0 else 0, sans=("-z",) if f.detail > 1 else ())
        if dossier and f.detail < 2:
            f.boite((0, 0.24, 0.86), (l, 0.06, 0.34), 0.015 if f.detail == 0 else 0)
        if f.detail < 2:
            f.matiere(MAT_OS, OS)
            for s in (-1, 1):
                x = s * (l / 2 - 0.28)
                f.tube([(x, -0.20, 0.0), (x, -0.10, 0.24), (x, -0.17, 0.46)], [0.07, 0.05, 0.06], 5, bouts=False)
                f.tube([(x, 0.22, 0.0), (x, 0.10, 0.24), (x, 0.17, 0.46)] + ([(x, 0.27, 1.0)] if dossier else []), [0.07, 0.05, 0.06] + ([0.035] if dossier else []), 5, bouts=dossier)
        f.volume((0, 0, 0.25), (l, 0.5, 0.5))


def treuil(f: Forge, p, tour=0.0, r=0.34, l=1.0, nom="Treuil"):
    """Un treuil : deux joues d'os, un tambour de corde, une roue à poignées. Il tire vers -Y."""
    with f.repere(p, tour):
        f.prise(nom, (0, 0, 0.78))
        if f.detail >= 2:
            f.matiere("bois_sombre")
            f.boite((0, 0, 0.55), (l + 0.3, 0.9, 1.1), sans=("-z",))
            return
        bx = base_vers((1, 0, 0), (0, 1, 0))
        f.matiere(MAT_OS, OS)
        joue = [(-0.52, 0), (0.52, 0), (0.42, 0.20), (0.20, 0.86), (0.0, 1.04), (-0.20, 0.86), (-0.42, 0.20)]
        for s in (-1, 1):
            f.prisme(joue, -0.06, 0.06, 0.015, base=bx, centre=(s * l / 2, 0, 0))
        f.matiere("bois_clair", "#E3C795")
        k = 5 if f.detail == 0 else 1
        pr = [(r * 0.94, -l * 0.42)]
        for i in range(k):
            z0, dz = -l * 0.42 + l * 0.84 * i / k, l * 0.84 / k
            pr += [(r * 1.04, z0 + dz * 0.5), (r * 0.94, z0 + dz)]
        f.tour(pr, 12, (0, 0, 0.78), base=bx, seuil=80)
        f.matiere("laiton", LAITON)
        for s in (-1, 1):
            f.tour([(0, -0.03), (r * 1.35, -0.03), (r * 1.35, 0.03), (0, 0.03)], 12, (s * l * 0.44, 0, 0.78), base=bx)
        if f.detail == 0:
            f.tour([(0.50, -0.03), (0.56, 0), (0.50, 0.03), (0.44, 0), (0.50, -0.03)], 14, (l / 2 + 0.22, 0, 0.78), base=bx, seuil=80)
            for i in range(4):
                a = i * PI / 4
                f.tube([(l / 2 + 0.22, math.cos(a) * 0.66, 0.78 + math.sin(a) * 0.66), (l / 2 + 0.22, -math.cos(a) * 0.66, 0.78 - math.sin(a) * 0.66)], 0.025, 4)
            f.tube([(-l / 2 - 0.10, 0, 0.78), (l / 2 + 0.30, 0, 0.78)], 0.05, 6)
        f.volume((0.1, 0, 0.6), (l + 0.5, 1.1, 1.2))


def grue(f: Forge, p, tour=0.0, h=5.6, porte=4.4, charge=True):
    """La grue du quai : un mât de bois sur un pivot de pierre, une flèche d'os en cou de héron, et sa charge au-dessus du vide (+X)."""
    d = f.detail
    with f.repere(p, tour):
        if d >= 3:                                             # de loin : le mât, la flèche et la caisse, qui font la silhouette du port
            f.matiere("bois_sombre", "#F0DCCB")
            f.tube([(0, 0, 0), (0, 0, h)], 0.26, 3, bouts=False)
            f.matiere(MAT_OS, OS)
            f.tube([(0.15, 0, 0.9), (1.6, 0, h - 1.0), (porte, 0, h + 0.4)], [0.22, 0.17, 0.10], 3, bouts=False)
            if charge:
                f.matiere("bois_sombre")
                f.boite((porte + 0.18, 0, 1.95), (1.05, 0.9, 0.7), 0)
            return
        f.matiere("dalle")
        f.tour([(0.74, 0), (0.70, 0.34), (0.52, 0.42), (0, 0.42)], 10)
        f.matiere("bois_sombre", "#F0DCCB")
        f.tube([(0, 0, 0.4), (0, 0, h)], [0.24, 0.17], 8)
        fl = Os([(0.15, 0, 0.9), (0.95, 0, 2.6), (1.6, 0, 4.6), (2.9, 0, h + 0.5), (porte, 0, h + 0.35)], [0.20, 0.18, 0.15, 0.12, 0.08], 0.75, haut=(0, 1, 0))
        fl.poser(f, cotes=8, pas=0.7)
        for t in (0.03, 0.36, 0.70):
            fl.collier(f, t, 0.16, 0.03, 8, simple=True)
        bout = fl.en(1.0)
        cable(f, (0, 0, h - 0.55), fl.en(0.72), 0.022, cotes=4)
        cable(f, (0, 0, h - 0.1), bout + (0, 0, 0.05), 0.022, cotes=4)
        cable(f, (0, 0, h - 0.3), (-0.95, 0, 2.0), 0.022, cotes=4)
        f.matiere("dalle", "#C9C0B0")
        f.boite((-0.98, 0, 1.6), (0.62, 0.8, 0.85), 0.04 if d == 0 else 0)
        f.matiere("bois_sombre")
        f.boite((-0.45, 0, 1.6), (0.7, 0.16, 0.16), 0)
        if d == 0:
            f.matiere("laiton", LAITON)
            f.tour([(0, -0.05), (0.22, -0.05), (0.18, 0), (0.22, 0.05), (0, 0.05)], 10, bout + (0.02, 0, 0.12), base=base_vers((0, 1, 0)), seuil=20)
            f.tour([(0.14, 0), (0.28, 0.03), (0.10, 0.14), (0.13, 0.26), (0, 0.40)], 8, (0, 0, h))
            f.tour([(0.40, -0.03), (0.45, 0), (0.40, 0.03), (0.35, 0), (0.40, -0.03)], 12, (0, -0.42, 1.35), base=base_vers((0, 1, 0)), seuil=80)
            f.tube([(0, -0.1, 1.35), (0, -0.46, 1.35)], 0.05, 6)
            for a in (0, PI / 2):
                f.tube([(math.cos(a) * 0.42, -0.42, 1.35 + math.sin(a) * 0.42), (-math.cos(a) * 0.42, -0.42, 1.35 - math.sin(a) * 0.42)], 0.022, 4)
        if charge:
            z = 1.6
            cable(f, bout + ((0.18, 0, 0.1) if d == 0 else (0, 0, 0)), (bout[0] + 0.18, 0, z + 1.25), 0.02, cotes=4)          # de loin, sans poulie
            with f.repere((bout[0] + 0.18, 0, z), 20):
                caisse(f, (0, 0, 0), (1.05, 0.9, 0.7), fond=True)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        cable(f, (sx * 0.52, sy * 0.45, 0.68), (0, 0, 1.28), 0.014, cotes=3)
        f.prise("Grue", (0, 0, h))
        f.volume((0, 0, 1.6), (1.5, 1.5, 3.2))


def bigarrer(f: Forge, teintes, force=0.7):
    """Au niveau 1 une couverture n'est plus que des rangs pleins d'une seule couleur. On rend à chaque maille une teinte tirée parmi celles des
    écailles : le toit garde sa bigarrure sans un triangle de plus. Une maille couvre deux écailles ou davantage, dont les couleurs se mêlent :
    `force` est ce qui reste de l'écart de chacune à la moyenne (un sur la racine de leur nombre)."""
    p, n, uv, c, m = f.lots[-1]
    t, c = np.array([lineaire(x) for x in teintes]), c.copy()
    t = t.mean(0) + force * (t - t.mean(0))
    c[..., :3] = np.clip(c[..., :3] / t.mean(0) * t[f.alea.integers(0, len(t), len(p))][:, None], 0, 1)
    f.lots[-1] = (p, n, uv, c, m)


def petit_toit(f: Forge, l, profil, z=0.0, cambre=0.18, tuile=(0.56, 0.52), teintes=EMAUX, epi=True):
    """Le toit du kit pour les petits abris : mêmes écailles, mêmes rives en volute, deux fois moins de triangles."""
    d = f.detail
    v = np.linspace(0, 1, 30)
    y, h = profil(v)
    dev = float(np.sum(np.hypot(np.diff(y), np.diff(h))))
    bout = lambda x: z + cambre * abs(2 * x / l) ** 3.2
    if d:                                          # de loin les écailles n'ont plus d'ombre entre elles : on la leur rend
        teintes = [lineaire(c) * 0.72 for c in teintes]
    creuse, col, rangs = cambre > 0.2, max(3, round(l / tuile[0])), max(3, round(dev / tuile[1]))
    fines = d == 1 and tuile[0] < 0.5              # de petites écailles se voient encore quand le niveau 1 arrive : leurs mailles restent petites
    if d >= 2:
        nu = 12 if d == 2 and creuse else 3
        cambre *= 1 if nu > 3 else 0.45            # d'une seule travée, la rive passe à la hauteur moyenne de celle qu'elle remplace
        hausse = lambda w: 0.14 - 0.20 * w         # la surface seule prend la place de la faîtière, qui dépassait, et de la volige, qui pendait
    for c in (-1, 1):
        f.matiere("tuile", teintes[0] if d < 2 else np.mean(teintes, 0))
        if d < 2:
            f.couverture(kit.pan(profil, l, c, z, cambre), 5 * round(col / 2) if fines else col, 2 * rangs if fines else rangs, teintes=list(teintes), matiere_loin="tuile")
            if fines:
                bigarrer(f, teintes)
        else:
            def pan(u, w, g=kit.pan(profil, l, c, z, cambre), c=c):
                x, y, h = g(1 - u if c < 0 else u, w)
                return x, y, h + hausse(w)
            f.nappe(pan, nu, 9 if d == 2 else 8)
        if d < 2:
            f.matiere("bois_sombre", "#C9B4A4")
            g, m = kit.pan(profil, l - 0.10, c, z - 0.10, cambre), 4 if d == 0 else 2 * (round(col / 2) if fines and creuse else max(2, col // 5))          # les pans des écailles
            # La volige : son dessous se voit de l'abri, son dessus ferme le jour entre les écailles, sa tranche ferme l'égout.
            f.nappe(lambda u, w, g=g, c=c: g(u if c < 0 else 1 - u, w * (0.985 if d == 0 else 1)), m, 5 if d == 0 else 8, epaisseur=0.08 if d == 0 else 0)
            if d:                                  # au niveau 1 les rangs sont pleins : il ne manque que la tranche
                def tranche(u, w, g=g, c=c):
                    x, y, h = g(u if c < 0 else 1 - u, 1.0 + 0 * w)
                    return x, y, h + 0.16 * w
                f.nappe(tranche, m, 1)
    if d >= 2:
        # De loin, le toit est un volume plein : deux pignons et un plafond.
        f.matiere("bois_sombre", "#C9B4A4")
        v = np.linspace(0, 1, (4, 3)[d - 2])
        py, pz = profil(v)
        pz = pz + hausse(v)
        a, b, haut = py[-1], pz[-1], z + cambre
        ligne = [*zip(py[::-1], pz[::-1]), *zip(-py[1:], pz[1:])]                     # d'un égout à l'autre, par le faîte
        for sx in (-1, 1):
            f.polygone([(sx * l / 2, u, haut + w) for u, w in [(0.0, b), *ligne[::sx]]])
        f.nappe(lambda u, w: ((u - 0.5) * l, a * (1 - 2 * w), z + b + cambre * np.abs(2 * u - 1) ** 3.2), nu, 1)          # il suit la rive
        return
    f.matiere("tuile", teintes[2])
    xs = np.linspace(-l / 2 - 0.05, l / 2 + 0.05, 7 if d == 0 or creuse else 3)
    f.tube([(x, 0, bout(x) + h[0] + 0.07) for x in xs], [(0.13, 0.11)] * len(xs), 6)
    m = 8 if d == 0 else 4
    py, pz = profil(np.linspace(0, 1, m))
    f.matiere("bois_sombre")
    ry, rz = np.concatenate([-py[::-1], py[1:]]), np.concatenate([pz[::-1], pz[1:]])
    for sx in (-1, 1):
        f.tube(np.stack([np.full(2 * m - 1, sx * (l / 2 - 0.02)), ry, z + cambre + rz - 0.03], 1), [(0.05, 0.12)] * (2 * m - 1), section=kit.CARRE, seuil=30)
    if d == 0:
        f.matiere("laiton", LAITON)
        for x in np.arange(-l / 2 + 0.6, l / 2 - 0.4, 1.4):
            q = bout(x) + h[0] + 0.07
            f.tube([(x - 0.04, 0, q), (x + 0.04, 0, q)], [(0.155, 0.135)] * 2, 6)
        if epi:
            for sx in (-1, 1):
                q = np.array([sx * (l / 2 + 0.02), 0, bout(l / 2) + h[0] + 0.08])
                f.tube([q, q + (sx * 0.18, 0, 0.08), q + (sx * 0.28, 0, 0.34), q + (sx * 0.13, 0, 0.50), q + (sx * 0.03, 0, 0.39)], [0.08, 0.068, 0.05, 0.034, 0.016], 6, lisse=8)


def abri(f: Forge, p, tour=0.0, l=5.0, prof=2.0):
    """L'abri d'attente : quatre poteaux, un dos ajouré percé d'un oculus, un banc, un petit toit d'écailles. Il s'ouvre vers -Y."""
    d = f.detail
    h = 2.55
    with f.repere(p, tour):
        f.matiere("bois_sombre", BOIS)
        if d == 3:
            f.boite((0, prof / 2 - 0.08, h / 2 + 0.09), (l, 0.14, h + 0.18), 0, sans=("-z", "+z"))          # jusqu'au plafond
        elif d == 2:                                   # le bas plein, le haut à jour : de chaque côté, les lattes serrées contre leur poteau
            w = 0.16 + 0.38 * (l / 2 - 1.07)
            f.boite((0, prof / 2 - 0.08, 0.62), (l - 0.08 - 2 * w, 0.10, 1.0), 0, sans=("+x", "-x"))
            for sx in (-1, 1):
                f.boite((sx * (l / 2 - 0.04 - w / 2), prof / 2 - 0.08, 1.36), (w, 0.10, 2.72), 0, sans=("-z", "+z"))
                f.tube([(sx * (l / 2 - 0.12), -prof / 2 + 0.22, 0), (sx * (l / 2 - 0.12), -prof / 2 + 0.12, 2.72)], 0.09, 3, bouts=False)
        else:
            for sx in (-1, 1):
                x = sx * (l / 2 - 0.12)
                f.boite((x, prof / 2 - 0.08, h / 2), (0.16, 0.16, h), 0, fil="z", sans=("-z", "+z"))
                kit.courbe(f, [(x, -prof / 2 + 0.30, 0), (x, -prof / 2 + 0.10, 1.1), (x, -prof / 2 + 0.12, h)], 0.14, 0.14, 6, haut=(0, 1, 0), bouts=False)
            for y in (-prof / 2 + 0.12, prof / 2 - 0.08):
                f.boite((0, y, h + 0.06), (l + 0.1, 0.15, 0.18), 0)
            # Le dos : lattes debout, sauf au milieu où l'on regarde passer le monde.
            f.boite((0, prof / 2 - 0.08, 0.62), (l - 0.3, 0.06, 1.0), 0, sans=("+x", "-x"))
            n = 14 if d == 0 else 5
            for k in range(n):
                x = -l / 2 + 0.35 + (l - 0.7) * k / (n - 1)
                if abs(x) > 0.72:
                    f.boite((x, prof / 2 - 0.08, 1.82), (0.10 if d == 0 else 0.22, 0.04, 1.4), 0, fil="z", sans=("-z", "+z"))
            m = 14 if d == 0 else 8
            f.prisme(cercle(0.72, m), -0.06, 0.06, 0, trous=[cercle(0.60, m)], base=kit.FACADE, centre=(0, prof / 2 - 0.08, 1.85))
        with f.repere((0, 0.0, h + 0.14)):
            petit_toit(f, l + 0.9, kit.profil_toit("coque", prof, 0.95, 0.55))
        if d < 2:
            banc(f, (0, prof / 2 - 0.42, 0), l - 0.9, teinte="#FFFFFF")
        fanal(f, (0, -prof / 2 + 0.12, 1.98), 0.50, chaine=0.12)              # elle pend à la poutre de devant
        f.volume((0, prof / 2 - 0.08, 1.3), (l, 0.2, 2.6))
        for sx in (-1, 1):
            f.volume((sx * (l / 2 - 0.12), -prof / 2 + 0.15, 1.3), (0.2, 0.25, 2.6))


def _nettoyer(f: Forge):
    """Une surface qui finit en pointe donne des faces dont deux sommets se confondent, et Blender tombe en posant leurs normales.
    On retire le sommet en trop ; la face réduite à une arête s'en va."""
    lots = []
    for p, n, uv, c, m in f.lots:
        q = np.round(p * 5000).astype(np.int64)                        # la même soudure que Forge.tableaux
        utile = (q != np.roll(q, 1, axis=1)).any(-1)
        reste = utile.sum(1)
        for k in range(3, p.shape[1] + 1):
            r = reste == k
            if r.any():
                lots.append((*(a[r][utile[r]].reshape(int(r.sum()), k, a.shape[-1]) for a in (p, n, uv, c)), m))
    f.lots = lots


def finir(f: Forge, plan: dict | None = None, sauf=("verre_chaud", "enseignes", MAT_OS)) -> Forge:
    """Réunit les matières : celles du plan toujours, presque toutes de loin. Retire les faces écrasées."""
    _nettoyer(f)
    for i, (p, n, uv, c, m) in enumerate(f.lots):
        if f.noms[m] in SERRAGE:
            f.lots[i] = (p, n, uv * np.asarray(SERRAGE[f.noms[m]]), c, m)
    if plan:
        fondre(f, {a: b for a, b in plan.items() if a in f.noms})
    if f.detail == 2:
        fondre(f, "crepi", sauf)
    elif f.detail == 3:
        fondre(f, "crepi", ("verre_chaud",))
    return f


def rosace(f: Forge, p, r=1.6, branches=8, base=None, anneau=True):
    """Une étoile de laiton et d'os couchée à plat, face à +z de `base`."""
    if f.detail >= 2:
        return
    b = np.eye(3) if base is None else np.asarray(base, float)
    clair, sombre = [], []
    for k in range(branches):
        a, q = TAU * k / branches, r if k % 2 == 0 else r * 0.58
        for s in (-1, 1):
            c = a + s * PI / branches
            t = [(0, 0, 0), (q * math.cos(a), q * math.sin(a), 0), (r * 0.30 * math.cos(c), r * 0.30 * math.sin(c), 0)]
            (clair if s > 0 else sombre).append(t if s > 0 else [t[0], t[2], t[1]])
    if anneau:
        m = 20 if f.detail == 0 else 10
        e = np.array(cercle(1.0, m))
        g = np.roll(e, -1, axis=0)
        anneau = np.concatenate([np.stack([e * r * 1.03, e * r * 1.10, g * r * 1.10, g * r * 1.03], 1), np.zeros((m, 4, 1))], 2)
    for liste, mat, teinte in ((clair, "laiton", LAITON), (sombre, MAT_OS, OS), (anneau if anneau is not False else [], "laiton", BRONZE)):
        if len(liste):
            f.matiere(mat, teinte)
            P = np.array(liste, float)
            f.poser(np.asarray(p, float) + P @ b.T, np.tile(b[:, 2], P.shape[:2] + (1,)), P[..., :2])


def aiguilles(f: Forge, centre, r, heure, saillie):
    """Les deux aiguilles d'un cadran de `kit.horloge`, la grande devant la petite : dans le kit, elles sont dans le même plan."""
    if f.detail:
        return
    with f.repere(centre):
        f.matiere("bois_sombre", "#2A2A2A")
        for angle, lo, la, z in ((heure / 12, 0.55, 0.075, 0.48), (heure % 1, 0.84, 0.05, 0.66)):
            t = PI / 2 - angle * TAU
            ex, ey = r * np.array([math.cos(t), math.sin(t)]), r * np.array([-math.sin(t), math.cos(t)])
            f.prisme([-0.16 * ex + 0.7 * la * ey, -0.16 * ex - 0.7 * la * ey, 0.72 * lo * ex - la * ey, lo * ex, 0.72 * lo * ex + la * ey], saillie * z, saillie * (z + 0.12), 0, base=kit.FACADE, sans=("bas",))
        f.matiere("laiton", LAITON)
        f.tour([(0.07 * r, saillie * 0.4), (0.07 * r, saillie * 0.9), (0, saillie * 1.05)], 10, base=kit.FACADE)


def poulie(f: Forge, p, r=0.5, e=0.09, axe=(0, 1, 0), chape=True, n=16):
    """Une poulie à gorge, ses rayons, son axe, et sa chape de bois si on la veut."""
    d = f.detail
    if d >= 3:
        return
    b = base_vers(axe, (0, 0, 1) if abs(axe[2]) < 0.9 else (1, 0, 0))
    f.matiere("laiton", LAITON)
    if d == 0:
        f.tour([(r * 0.80, -e), (r * 1.06, -e), (r * 1.06, -e * 0.7), (r * 0.94, 0), (r * 1.06, e * 0.7), (r * 1.06, e), (r * 0.80, e), (r * 0.80, -e)], n, p, base=b, seuil=30)
        for k in range(3):
            a = PI * k / 3
            v = b[:, 0] * math.cos(a) + b[:, 1] * math.sin(a)
            f.tube([np.asarray(p) - v * r * 0.84, np.asarray(p) + v * r * 0.84], [(e * 0.55, e * 0.42)] * 2, 4, bouts=False)
        f.tour([(0, -e * 1.9), (r * 0.17, -e * 1.9), (r * 0.17, e * 1.9), (0, e * 1.9)], 8, p, base=b)
    else:
        f.tour([(0, -e), (r * 1.04, -e), (r * 1.04, e), (0, e)], 10, p, base=b)


def bandeau_toile(f: Forge, points, h=0.36, teintes=None, dehors=0.0, plis=1.0):
    """Un lambrequin : des languettes rondes, tour à tour indigo et crème, pendues à une ligne `points`."""
    if f.detail >= 3:
        return
    teintes = teintes or (INDIGO, CREME)
    p = np.asarray(points, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    n = max(2, round(s[-1] / (0.42 if f.detail == 0 else 0.9) / plis))
    f.matiere("toile")
    en = lambda x: np.array([np.interp(x, s / s[-1], p[:, i]) for i in range(3)])
    for k in range(n):
        a, b = en(k / n), en((k + 1) / n)
        m = en((k + 0.5) / n)
        z = np.array([0, 0, -1.0])
        f._teinte = lineaire(teintes[k % len(teintes)])
        f.polygone([a, a + z * h * 0.62, a + (b - a) * 0.22 + z * h * 0.92, m + z * h, b + (a - b) * 0.22 + z * h * 0.92, b + z * h * 0.62, b] if f.detail == 0 else [a, a + z * h * 0.6, m + z * h, b + z * h * 0.6, b])
