"""Ce que les gens posent dans la rue : caisses, malles, tonneaux, paniers, sacs, jarres, foin, rouleaux d'étoffe.

Des pièces à poser dans une forge, jamais des actifs : les étals, les guichets, les tas de bagages et l'écurie les
partagent. `p` est toujours le milieu du dessous. Au niveau 1 il reste la forme, au niveau 2 une boîte, au niveau 3 rien.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, lineaire, unitaire
from .rue_outils import CREME, FACE, INDIGO, TAU, chiffres, debout, fin, gabarit, nuance, semer

LONG = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])            # un profil (y, z) extrudé le long de x
CUIR, CUIR_CLAIR, CUIR_VERT = "#7C4934", "#B08256", "#4F6B58"
PAILLE = "#FFF3CE"


def lame(f: Forge, a, b, largeur, epaisseur, dessus=(0, 0, 1), jeu=0.10, teinte="#FFFFFF", matiere="bois_sombre", biseau=0.004):
    """Une latte de bois, jamais tout à fait de la couleur de sa voisine."""
    f.matiere(matiere)
    f._teinte = np.clip(lineaire(teinte) * f.alea.uniform(1 - jeu, 1 + jeu), 0, 1)
    f.poutre(a, b, largeur, epaisseur, biseau, dessus)


# ------------------------------------------------------------------------------------------------ bois
def caisse(f: Forge, p, l=0.6, la=0.6, h=0.5, tour=0.0, rangs=3, teinte="#EBD9C4", ouverte=False, echarpe=False, numero=None, coins=False):
    """Une caisse à claire-voie : planches, montants, fond sombre entre les lattes."""
    d = f.detail
    with f.repere(p, tour):
        if d >= 1:
            f.matiere("bois_clair", teinte)
            f.boite((0, 0, h / 2), (l, la, h), 0, fil="x", sans=("-z",))
            return
        e, jour = 0.020, 0.012
        f.matiere("bois_clair", "#3E3128")
        f.boite((0, 0, h * 0.48), (l - 2.6 * e, la - 2.6 * e, h * 0.90), 0, sans=("-z",) + (("+z",) if ouverte else ()))
        hh = (h - jour * (rangs - 1)) / rangs
        for k in range(rangs):
            z = (k + 0.5) * hh + k * jour
            for s in (-1, 1):
                lame(f, (-l / 2 + e, s * (la / 2 - 1.5 * e), z), (l / 2 - e, s * (la / 2 - 1.5 * e), z), hh, e, (0, s, 0), teinte=teinte, matiere="bois_clair", biseau=0)
                lame(f, (s * (l / 2 - 1.5 * e), -la / 2 + e, z), (s * (l / 2 - 1.5 * e), la / 2 - e, z), hh, e, (s, 0, 0), teinte=teinte, matiere="bois_clair", biseau=0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                f.matiere("bois_clair", "#CDB79E")
                f.boite((sx * (l / 2 - 0.032), sy * (la / 2 - e / 2), h / 2), (0.064, e, h), 0.003, fil="z", sans=("-z",))
                f.boite((sx * (l / 2 - e / 2), sy * (la / 2 - e - 0.022), h / 2), (e, 0.044, h), 0.003, fil="z", sans=("-z",))
                if coins:
                    f.matiere("laiton")
                    f.boite((sx * (l / 2 - 0.035), sy * (la / 2 - 0.035), h - 0.034), (0.078, 0.078, 0.076), 0.006)
        if echarpe:
            for s in (-1, 1):
                lame(f, (-l / 2 + 0.05, s * (la / 2 - e / 2), 0.05), (l / 2 - 0.05, s * (la / 2 - e / 2), h - 0.05), 0.062, e * 0.9, (0, s, 0), teinte="#CDB79E", matiere="bois_clair", biseau=0)
        if not ouverte:
            m = max(3, round(la / 0.17))
            for k in range(m):
                y = -la / 2 + (k + 0.5) * la / m
                lame(f, (-l / 2, y, h - 0.004), (l / 2, y, h - 0.004), la / m - jour, e, (0, 0, 1), teinte=teinte, matiere="bois_clair", biseau=0.003)
        if numero:
            chiffres(f, numero, (0.0, -la / 2 + 0.4 * e, h * 0.52), min(0.17, h * 0.3), FACE, 0.15, matiere="bois_sombre", teinte="#5A6E9C")


def tonneau(f: Forge, p, r=0.27, h=0.74, couche=False, tour=0.0, teinte="#E8CDB4", robinet=False, cerclage="laiton"):
    """Un tonneau. `couche` : il repose sur le flanc, l'axe selon y, la bonde vers le haut ; `p` reste son point d'appui."""
    d = f.detail
    base = None
    p = np.asarray(p, float)
    if couche:
        base = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]).T @ np.eye(3)
        base = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])                # l'axe z du tonneau regarde -y
    with f.repere(p, tour):
        with f.repere((0, h / 2, r) if couche else (0, 0, 0), base=base if couche else np.eye(3)):
            f.matiere("bois_clair" if d < 2 else "bois_sombre", teinte)
            z = np.array([0, 0.14, 0.5, 0.86, 1.0]) * h
            q = np.array([0.80, 0.91, 1.0, 0.91, 0.80]) * r
            if d >= 1:
                z, q = z[[0, 2, 4]], q[[0, 2, 4]]
            prof = list(zip(q, z))
            with debout(f):
                f.tour(prof + [(q[-1] * 0.88, h), (q[-1] * 0.88, h - 0.03), (0, h - 0.03)] if d == 0 else prof + [(0, h)], 14, seuil=60)
            if couche:
                f.tour([(0, 0), (q[0], 0.0)], 14)
            if d == 0:
                f.matiere(cerclage)
                for k, b in ((0.05, 0.030), (0.24, 0.024), (0.76, 0.024), (0.95, 0.030)):
                    rr = np.interp([k - b / h / 2, k + b / h / 2], z / h, q)
                    f.tour([(rr[0] + 0.001, k * h - b / 2), (rr[0] + 0.008, k * h - b / 2 + 0.004), (rr[1] + 0.008, k * h + b / 2 - 0.004), (rr[1] + 0.001, k * h + b / 2)], 14, seuil=20)
                if robinet:
                    f.matiere("laiton")
                    f.tour([(0.024, 0), (0.020, 0.09), (0.0, 0.095)], 7, (0, -r * 0.52, h - 0.03))


# ------------------------------------------------------------------------------------------------ bagages
def malle(f: Forge, p, l=0.8, la=0.45, h=0.45, tour=0.0, teinte=CUIR, bombe=True, etiquette=None):
    """Une malle de voyage : couvercle bombé, sangles, coins et serrure de laiton."""
    d = f.detail
    hb = h * (0.62 if bombe else 0.80)
    n = 7 if d == 0 else 3
    arc = [(la / 2 * math.cos(t), hb + (h - hb) * math.sin(t)) for t in np.linspace(0, math.pi, n + 2)[1:-1]] if bombe else [(la / 2, h - 0.02), (-la / 2, h - 0.02)]
    prof = lambda k: [(-la / 2 - k, 0), (la / 2 + k, 0), (la / 2 + k, hb)] + [(y * (1 + 2 * k / la), hb + (z - hb) * (1 + k / max(0.05, h - hb))) for y, z in arc] + [(-la / 2 - k, hb)]
    with f.repere(p, tour):
        if d >= 2:
            f.matiere("bois_sombre", teinte)
            f.boite((0, 0, h * 0.46), (l, la, h * 0.92), 0, fil="x", sans=("-z",))
            return
        f.matiere("toile", teinte)
        f.prisme(prof(0), -l / 2, l / 2, 0.010, base=LONG)
        if d:
            return
        f.matiere("bois_sombre", "#C9A58A")
        for x in (-l * 0.27, l * 0.27):
            f.prisme(prof(0.007), x - 0.024, x + 0.024, 0, base=LONG)
        f.boite((0, 0, hb), (l + 0.016, la + 0.016, 0.034), 0.004, fil="x")
        f.matiere("laiton")
        for sx in (-1, 1):
            for sy in (-1, 1):
                f.boite((sx * (l / 2 - 0.030), sy * (la / 2 - 0.030), 0.032), (0.072, 0.072, 0.064), 0.006, sans=("-z",))
                f.boite((sx * (l / 2 - 0.030), sy * (la / 2 - 0.030), hb - 0.006), (0.072, 0.072, 0.046), 0.006)
        f.boite((0, -la / 2 - 0.008, hb - 0.012), (0.075, 0.020, 0.095), 0.006)
        f.tour([(0.012, 0), (0.012, 0.012), (0, 0.016)], 6, (0, -la / 2 - 0.018, hb - 0.028), base=FACE)
        f.matiere("toile", CUIR_CLAIR)
        for sx in (-1, 1):
            f.tube([(sx * l / 2, -0.07, hb * 0.66), (sx * (l / 2 + 0.030), 0, hb * 0.60), (sx * l / 2, 0.07, hb * 0.66)], 0.010, 4, bouts=False)
        if etiquette:
            f.matiere("enseignes")
            f.carton((l * 0.385, -la / 2 - 0.0025, hb * 0.52), hb * 0.48, hb * 0.48, kit.case(etiquette))


def valise(f: Forge, p, l=0.6, la=0.2, h=0.4, tour=0.0, teinte=CUIR_CLAIR, couchee=False):
    """Une valise de cuir, debout, ou couchée si `couchee`."""
    d = f.detail
    b = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]) if couchee else np.eye(3)
    with f.repere(p, tour):
        with f.repere((0, 0, la / 2) if couchee else (0, 0, h / 2), base=b):
            f.matiere("toile" if d < 2 else "bois_sombre", teinte)
            f.boite((0, 0, 0), (l, la, h), 0.028, fil="x")
            if d:
                return
            f.matiere("bois_sombre", "#A57C62")
            for x in (-l * 0.28, l * 0.28):
                f.boite((x, 0, 0), (0.036, la + 0.012, h + 0.012), 0.004, fil="z")
            f.matiere("laiton")
            for x in (-l * 0.28, l * 0.28):
                f.boite((x, -la / 2 - 0.008, h * 0.22), (0.048, 0.012, 0.040), 0.003)
            f.matiere("toile", CUIR)
            f.tube([(-0.075, 0, h / 2), (-0.060, 0, h / 2 + 0.042), (0.060, 0, h / 2 + 0.042), (0.075, 0, h / 2)], 0.011, 5, bouts=False)


def carton_a_chapeau(f: Forge, p, r=0.19, h=0.22, teintes=(CREME, INDIGO)):
    """Un carton à chapeau et son ruban."""
    f.matiere("toile", teintes[0])
    with f.repere(p):
        f.tour([(r * 0.97, 0), (r * 0.97, h * 0.74)] if f.detail < 2 else [(r, 0), (r, h), (0, h)], 14)
        if f.detail < 2:
            f.matiere("toile", teintes[1])
            f.tour([(r, h * 0.72), (r, h), (0, h + 0.006)] if f.detail else [(r * 0.97, h * 0.72), (r, h * 0.72), (r, h * 0.985), (r * 0.97, h), (0, h + 0.004)], 14)
        if f.detail == 0:
            f.matiere("corde")
            for a in (0, math.pi / 2):
                c, s = math.cos(a), math.sin(a)
                f.tube([(-r * 1.02 * c, -r * 1.02 * s, 0.01), (-r * 1.02 * c, -r * 1.02 * s, h), (0, 0, h + 0.014), (r * 1.02 * c, r * 1.02 * s, h), (r * 1.02 * c, r * 1.02 * s, 0.01)], 0.0065, 4, bouts=False)


def rouleau(f: Forge, a, b, r=0.07, teinte=INDIGO, bord=CREME, n=10, spire=True, lien=True):
    """Un rouleau d'étoffe ou de tapis, de a à b, avec sa spirale au bout et ses liens."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = f.detail
    if d >= 3:
        return
    if d == 2:
        f.matiere("toile", teinte)
        f.tube([a, b], r, section=kit.CARRE)
        return
    x = unitaire(b - a)
    f.matiere("toile", teinte)
    f.tube([a, a + (b - a) * 0.5, b], [r, r * 1.02, r], n, bouts=d > 0)
    if d:
        return
    h = np.array([0, 0, 1.0]) if abs(x[2]) < 0.9 else np.array([0, 1.0, 0])
    v = unitaire(h - x * np.dot(h, x))
    u = np.cross(v, x)
    for bout, s in ((a, -1), (b, 1)):
        t = np.linspace(0, 1, n, endpoint=False) * TAU * s
        q = bout + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v)
        f.matiere("toile", bord)
        f.polygone(q)
        if spire:                                                                # l'enroulement, une spirale plate un peu plus sombre
            f.matiere("toile", teinte)
            th = np.linspace(0.6, 2.35 * TAU, 15)
            rr = r * (0.16 + 0.76 * th / th[-1])
            P = []
            for k in range(14):
                c0, c1 = [np.cos(th[k + i]) * u + np.sin(th[k + i]) * v for i in (0, 1)]
                e = r * 0.055
                z = bout + x * s * 0.002
                P.append([z + c0 * (rr[k] - e), z + c0 * (rr[k] + e), z + c1 * (rr[k + 1] + e), z + c1 * (rr[k + 1] - e)] if s * np.dot(np.cross(u, v), x) > 0 else
                         [z + c1 * (rr[k + 1] - e), z + c1 * (rr[k + 1] + e), z + c0 * (rr[k] + e), z + c0 * (rr[k] - e)])
            P = np.array(P)
            N = np.broadcast_to(x * s, P.shape)
            f.poser(P, N, np.zeros(P.shape[:2] + (2,)))
    if lien:
        for k in (0.22, 0.78):
            c = a + (b - a) * k
            f.matiere("corde")
            f.tube([c - x * 0.012, c + x * 0.012], r * 1.10, n, bouts=False)


# ------------------------------------------------------------------------------------------------ contenants
def panier(f: Forge, p, r=0.2, h=0.18, teinte="#FFFFFF", n=12, anse=False, evase=1.22, ovale=1.0):
    """Un panier tressé, ouvert. Rend la hauteur et le rayon du bord, pour le remplir."""
    with f.repere(p, echelle=(ovale, 1.0, 1.0)):
        f.matiere("corde", teinte)
        if f.detail >= 2:
            f.tour([(r / evase, 0), (r, h), (0, h * 0.9)], 8)
            return h, r
        f.tour([(r / evase, 0), (r * 0.94, h * 0.55), (r, h * 0.90)], n)
        f.tour([(r, h * 0.88), (r * 1.09, h * 0.93), (r * 1.05, h * 1.03), (r * 0.93, h * 1.0), (r * 0.90, h * 0.75)] if f.detail == 0 else [(r, h * 0.9), (r * 0.9, h), (0, h * 0.8)], n, seuil=70)
        if f.detail == 0:
            f.matiere("corde", "#6B5237")
            f.tour([(r * 0.91, h * 0.76), (0, h * 0.74)], n)
        if anse and f.detail < 2:
            f.matiere("corde", teinte)
            t = np.linspace(0, math.pi, 9)
            f.tube(np.stack([r * np.cos(t), 0 * t, h * 0.92 + r * 1.15 * np.sin(t)], 1), 0.012, 5, bouts=False)
    return h, r


def sac(f: Forge, p, r=0.2, h=0.42, teinte="#E8D6B4", contenu=None, tour=0.0, n=10):
    """Un sac de toile. `contenu` : une couleur de grain ; le sac est alors ouvert, son bord roulé."""
    a = f.alea
    with f.repere(p, tour, echelle=(1.0, 0.88, 1.0)):
        f.matiere("toile", teinte)
        if f.detail >= 2:
            f.tour([(r, 0), (r * 0.9, h), (0, h)], 7)
            return
        if contenu is None:
            f.tour([(r * 0.86, 0), (r * 1.04, h * 0.18), (r, h * 0.52), (r * 0.62, h * 0.80), (r * 0.20, h * 0.90), (r * 0.36, h * 1.04), (0, h * 0.99)], n, seuil=80)
            if f.detail == 0:
                f.matiere("corde")
                f.tour([(r * 0.22, h * 0.875), (r * 0.27, h * 0.90), (r * 0.22, h * 0.925)], 8)
        else:
            f.tour([(r * 0.88, 0), (r * 1.04, h * 0.22), (r * 1.0, h * 0.62), (r * 0.92, h * 0.84), (r * 1.06, h * 0.86), (r * 1.08, h * 0.96), (r * 0.92, h * 1.0), (r * 0.84, h * 0.90)], n, seuil=80)
            f.matiere("toile", contenu)
            f.tour([(r * 0.88, h * 0.88), (r * 0.55, h * 0.99), (0, h * (1.05 + a.uniform(0, 0.05)))], n, seuil=80)


def jarre(f: Forge, p, r=0.16, h=0.4, teinte="#6E8FA3", bande=CREME, bouchon=True):
    """Une jarre vernissée, son bandeau clair et son bouchon de toile ficelé."""
    with f.repere(p):
        f.matiere("tuile", teinte)
        if f.detail >= 2:
            f.tour([(r * 0.7, 0), (r, h * 0.55), (r * 0.5, h), (0, h)], 7)
            return
        f.tour([(r * 0.62, 0), (r * 0.94, h * 0.30), (r, h * 0.52), (r * 0.86, h * 0.72), (r * 0.52, h * 0.85), (r * 0.54, h * 0.92)], 12, seuil=80)
        if f.detail == 0:
            f.matiere("tuile", bande)
            f.tour([(r * 0.965, h * 0.36), (r * 1.012, h * 0.42), (r * 1.018, h * 0.53), (r * 0.985, h * 0.58)], 12, seuil=80)
        if bouchon:
            f.matiere("toile", "#C9614A" if bande == CREME else CREME)
            f.tour([(r * 0.70, h * 0.87), (r * 0.60, h * 0.93), (r * 0.46, h * 1.0), (0, h * 1.02)], 10, seuil=80)
        else:
            f.matiere("tuile", teinte)
            f.tour([(r * 0.54, h * 0.92), (r * 0.66, h), (r * 0.52, h), (r * 0.44, h * 0.9)], 12)
            f.matiere("bois_sombre", "#3A2E28")
            f.tour([(r * 0.45, h * 0.905), (0, h * 0.90)], 10)


def bol(f: Forge, p, r=0.075, h=0.05, teinte="#DCE6EA", plein=None):
    """Un bol de céramique. `plein` : la couleur de ce qu'il contient."""
    f.matiere("tuile", teinte)
    f.tour([(r * 0.45, 0), (r * 0.50, h * 0.12), (r * 0.86, h * 0.55), (r, h), (r * 0.92, h), (r * 0.80, h * 0.62)], 10, p, seuil=70)
    f.matiere("toile" if plein else "tuile", plein or teinte)
    f.tour([(r * 0.86, h * 0.72), (0, h * 0.76)], 10, p)


# ------------------------------------------------------------------------------------------------ tas
def grille(lx, ly, pas, couches=1, alea=None, jeu=0.10, serre=0.86):
    """Les positions d'un tas bien rangé : chaque couche en quinconce sur la précédente. Rend [n, 3], centré, z du premier rang = 0."""
    q = []
    for c in range(couches):
        nx, ny = int(round(lx / pas)) - c, int(round(ly / pas)) - c
        if nx < 1 or ny < 1:
            break
        x, y = np.meshgrid((np.arange(nx) - (nx - 1) / 2) * pas, (np.arange(ny) - (ny - 1) / 2) * pas, indexing="ij")
        q.append(np.stack([x.ravel(), y.ravel(), np.full(nx * ny, c * pas * 0.72)], 1))
    q = np.concatenate(q)
    if alea is not None:
        q = q + alea.uniform(-jeu, jeu, q.shape) * pas * (1, 1, 0.4)
    return q


def monceau(rayon, pas, alea, creux=0.55, jeu=0.18):
    """Les positions d'un tas rond, bombé, dans un panier : spirale de tournesol. z du bord = 0."""
    n = max(3, int(1.02 * (rayon / pas * 2) ** 2))
    k = np.arange(n) + 0.5
    r, a = np.sqrt(k / n) * (rayon - pas * 0.36), k * 2.39996
    z = creux * rayon * (1 - (r / rayon) ** 2)
    q = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    return q + alea.uniform(-jeu, jeu, q.shape) * pas


_FRUITS = {}


def fruit(genre, d=0) -> Forge:
    """Le gabarit d'un fruit de l'étal : tous différents de forme, pas seulement de couleur. Le dessous, toujours caché, est ouvert."""
    if (genre, d) in _FRUITS:
        return _FRUITS[genre, d]

    def faire(g):
        if genre == "nacrine":                                                   # la pêche-nacre : ronde, sa petite feuille
            g.matiere("tuile")
            g.tour([(0.031, -0.026), (0.040, 0.000), (0.028, 0.028), (0, 0.037)], 6, seuil=100)
            g.matiere("toile", "#8FB052")
            g.polygone([(0, 0, 0.036), (0.030, -0.012, 0.048), (0.046, 0.0, 0.042), (0.028, 0.014, 0.044)])
        elif genre == "ronde":                                                   # la même, sans feuille
            g.matiere("tuile")
            g.tour([(0.031, -0.026), (0.040, 0.000), (0.028, 0.028), (0, 0.034)], 6, seuil=100)
        elif genre == "lampion":                                                 # la courge-lampion : à côtes, un pédoncule
            g.matiere("tuile")
            a = np.arange(10) / 10 * TAU
            w = 1 - 0.10 * (np.arange(10) % 2)
            q = lambda r, z: np.stack([r * w * np.cos(a), r * w * np.sin(a), np.full(10, z)], 1)
            j = np.roll(np.arange(10), -1)
            for z0, z1, r0, r1 in ((-0.045, -0.010, 0.050, 0.083), (-0.010, 0.030, 0.083, 0.068), (0.030, 0.046, 0.068, 0.010)):
                A, B = q(r0, z0), q(r1, z1)
                g.poser(np.stack([A, A[j], B[j], B], 1), unitaire(np.stack([A, A[j], B[j], B], 1) * (1, 1, 1.6)), np.stack([A, A[j], B[j], B], 1)[..., :2])
            g.matiere("bois_clair", "#8FA05A")
            g.tube([(0, 0, 0.040), (0.006, 0, 0.062), (0.020, 0.004, 0.078)], [0.016, 0.008, 0.007], 4)
        elif genre == "vague":                                                   # la figue-vague : une goutte
            g.matiere("tuile")
            g.tour([(0.030, -0.022), (0.036, -0.002), (0.022, 0.024), (0, 0.050)], 6, seuil=100)
        elif genre == "corne":                                                   # la corne douce : une gousse courbe
            g.matiere("tuile")
            g.tube([(-0.075, 0, 0.006), (-0.030, 0, -0.012), (0.030, 0, -0.010), (0.078, 0, 0.014)], [0.007, 0.023, 0.022, 0.006], 4, bouts=False)
        elif genre == "perle":                                                   # la perle de brume : une grosse baie
            g.matiere("tuile")
            g.tour([(0.024, -0.004), (0.017, 0.016), (0, 0.024)], 5, seuil=100)
        elif genre == "racine":                                                  # la racine d'ambre et ses fanes
            g.matiere("tuile")
            g.tour([(0, -0.115), (0.016, -0.050), (0.024, 0.016), (0.008, 0.032)], 6, seuil=90)
            for t, l, c in ((0, 0.105, "#7FA048"), (100, 0.090, "#95B45A"), (205, 0.120, "#6B9040"), (300, 0.085, "#8AAA50")):
                g.matiere("toile", c)
                u = np.array([math.cos(math.radians(t)), math.sin(math.radians(t)), 0])
                w = np.array([-u[1], u[0], 0])
                g.polygone([(0, 0, 0.026), u * 0.018 - w * 0.011 + (0, 0, 0.026 + l * 0.6), u * 0.040 + (0, 0, 0.026 + l), u * 0.018 + w * 0.011 + (0, 0, 0.026 + l * 0.6)])
        elif genre == "pain":                                                    # la miche en vague
            g.matiere("toile")
            g.tour([(0.090, 0), (0.098, 0.020), (0.080, 0.050), (0.040, 0.066), (0, 0.070)], 9, seuil=90)
    _FRUITS[genre, d] = gabarit(faire, d)
    return _FRUITS[genre, d]


def charger(f: Forge, genre, positions, couleurs, jeu=0.10, echelle=(0.9, 1.1), penche=0.35, couche=False):
    """Pose des fruits à ces positions, tournés au hasard et légèrement penchés."""
    a = f.alea
    n = len(positions)
    c = np.array([lineaire(x) for x in couleurs])[a.integers(0, len(couleurs), n)] * a.uniform(1 - jeu, 1 + jeu, (n, 1))
    t, u, v = a.uniform(0, TAU, n), a.uniform(-penche, penche, n), a.uniform(-penche, penche, n)
    ct, st, cu, su, cv, sv, o, i = np.cos(t), np.sin(t), np.cos(u), np.sin(u), np.cos(v), np.sin(v), np.zeros(n), np.ones(n)
    Z = np.stack([np.stack([ct, -st, o], 1), np.stack([st, ct, o], 1), np.stack([o, o, i], 1)], 1)
    X = np.stack([np.stack([i, o, o], 1), np.stack([o, cu, -su], 1), np.stack([o, su, cu], 1)], 1)
    Y = np.stack([np.stack([cv, o, sv], 1), np.stack([o, i, o], 1), np.stack([-sv, o, cv], 1)], 1)
    b = X @ Y @ Z if not couche else Z @ X
    semer(f, fruit(genre), positions, echelles=a.uniform(*echelle, n), teintes=np.clip(c, 0, 1), bases=b, blanc_seul=True)


# ------------------------------------------------------------------------------------------------ foin
def foin(f: Forge, p, lx=1.0, ly=0.6, h=0.35, nombre=22, graine_bosse=0.0, teinte=PAILLE, cartes=True):
    """Un tas de foin : une bosse irrégulière, noyée sous les brins qui dépassent. Sans `cartes`, ces brins sont modelés."""
    a = f.alea
    ph = graine_bosse or a.uniform(0, 6)

    def bosse(u, v):
        x, y = 2 * u - 1, 2 * v - 1
        k = np.clip(1 - np.maximum(np.abs(x), np.abs(y)) ** 2.2, 0, 1)
        onde = 1 + 0.13 * np.sin(x * 4.1 + ph) * np.cos(y * 3.3 - ph) + 0.09 * np.sin(x * 11 + y * 7 + ph) * np.cos(y * 13 - x * 5) + 0.05 * np.sin(x * 23 - y * 17)
        return x * lx / 2 * (1 - 0.05 * np.sin(y * 5 + ph)), y * ly / 2 * (1 - 0.05 * np.sin(x * 6 + ph)), h * k ** 0.62 * onde * (1 - 0.14 * (x * x + y * y))
    with f.repere(p):
        with nuance(f, lambda P: (0.88 + 0.12 * np.sin(P[:, 0] * 31) * np.sin(P[:, 1] * 27 + P[:, 2] * 19))[:, None]), fin(f, 1.5):
            f.matiere("corde", teinte)
            f.nappe(bosse, 12, 9)
        if f.detail == 0 and not cartes:
            n = 3 * nombre
            r, t = 0.45 * np.sqrt((np.arange(n) + 0.5) / n), np.arange(n) * 2.39996
            x, y, z = bosse(0.5 + r * np.cos(t), 0.5 + r * np.sin(t))
            u = np.stack([np.cos(t) + a.normal(size=n) * 0.7, np.sin(t) + a.normal(size=n) * 0.7, a.uniform(0.25, 1.1, n)], 1)
            brins(f, np.stack([x, y, z - 0.01], 1), u, 0.17, 0.010, teinte)
        elif f.detail == 0:
            u0, v0, u1, v1 = kit.case("herbe_b")
            f.matiere("feuillage", "#FFE9B4")
            for k in range(nombre):
                r, t = 0.44 * math.sqrt((k + 0.5) / nombre), k * 2.39996
                x, y = r * math.cos(t), r * math.sin(t)
                z = float(bosse(np.float64(x + 0.5), np.float64(y + 0.5))[2])
                b = _penche(math.degrees(t) + a.uniform(-60, 60), a.uniform(35, 85))
                f.carton(np.array([x * lx, y * ly, z - 0.02]) + b @ np.array([0, 0, 0.07]), a.uniform(0.22, 0.36), a.uniform(0.18, 0.28), (u0, v0, u1, v1), base=b, recto_verso=True)


def _penche(tour, angle):
    from ..commun.forge import rotation
    return rotation("z", math.radians(tour)) @ rotation("x", math.radians(angle))


def brins(f: Forge, points, sens, longueur=0.20, largeur=0.012, teinte=PAILLE):
    """Des brins de paille modelés : une lame en pointe par brin, vue des deux côtés."""
    a = f.alea
    p, u = np.asarray(points, float), unitaire(np.asarray(sens, float))
    n = len(p)
    w = unitaire(np.cross(u, unitaire(a.normal(size=(n, 3))))) * largeur
    l = (longueur * a.uniform(0.6, 1.25, n))[:, None]
    q = np.stack([p - w, p + w, p + u * l], 1)
    nn = unitaire(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]))[:, None].repeat(3, 1)
    f.matiere("corde", teinte)
    uv = np.tile(np.array([[0, 0], [0, 0.03], [0.2, 0.015]]), (n, 1, 1))
    f.poser(np.concatenate([q, q[:, ::-1]]), np.concatenate([nn, -nn[:, ::-1]]), np.concatenate([uv, uv[:, ::-1]]))


def botte(f: Forge, p, l=0.8, la=0.42, h=0.36, tour=0.0, teinte=PAILLE, cartes=True):
    """Une botte de foin, ses deux liens. Sans `cartes`, les brins qui dépassent sont modelés (pas de matière à découpe)."""
    with f.repere(p, tour):
        with fin(f, 1.5):
            f.matiere("corde", teinte)
            f.boite((0, 0, h / 2), (l, la, h), 0.035, fil="x", haut=(0.97, 0.95))
        if f.detail == 0:
            f.matiere("corde", "#8C6A44")
            for x in (-l * 0.24, l * 0.24):
                f.boite((x, 0, h / 2), (0.020, la + 0.012, h + 0.012), 0.003, haut=(1, 0.95))
            if not cartes:
                a, n = f.alea, 26
                c = a.uniform(-0.5, 0.5, (n, 3)) * (l, la, h) + (0, 0, h / 2)
                k = a.integers(0, 3, n)
                k[k == 2] = np.where(a.uniform(size=(k == 2).sum()) < 0.5, 2, 0)
                e = np.array([l, la, h]) / 2
                cote = np.where(k == 2, 1.0, np.sign(a.uniform(-1, 1, n)))
                c[np.arange(n), k] = cote * e[k] * 0.96 + np.where(k == 2, h / 2, 0)
                u = a.normal(size=(n, 3)) * 0.8
                u[np.arange(n), k] = cote * 0.9
                brins(f, c, u, 0.13, 0.008, teinte)
                return
            u0, v0, u1, v1 = kit.case("herbe_b")
            f.matiere("feuillage", "#FFE9B4")
            for s in (-1, 1):
                for k in range(3):
                    b = _penche(90 * s + f.alea.uniform(-30, 30), f.alea.uniform(60, 110))
                    f.carton((s * (l / 2 + 0.03), (k - 1) * la * 0.3, h * f.alea.uniform(0.25, 0.8)), 0.16, 0.14, (u0, v0, u1, v1), base=b, recto_verso=True)
            for k in range(5):                                                   # et quelques brins sur le dessus
                b = _penche(f.alea.uniform(0, 360), f.alea.uniform(55, 80))
                f.carton((f.alea.uniform(-0.42, 0.42) * l, f.alea.uniform(-0.35, 0.35) * la, h + 0.02), 0.20, 0.15, (u0, v0, u1, v1), base=b, recto_verso=True)
