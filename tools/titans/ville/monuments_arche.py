"""L'Arche-sœur : la moitié d'une plaque de mue, dressée au bord du chemin. L'autre moitié est ailleurs ; l'écaille, elle, s'en souvient.

Une demi-arche sort du sol à gauche, monte, et s'arrête net au plus haut, le bras tendu vers celle qui manque. Le bord du dehors est
lisse : c'est la lèvre de la plaque. Le bout est une cassure à feuillets, où dort un filet d'ambre. Dessous, sur un biseau de pierre
bleue, sept lettres d'ambre, qui ne sont d'aucune langue connue. Trois anneaux de cuivre ont glissé à son pied, comme des bracelets.

Tout est dessiné à plat, puis enroulé par `arc` : X descend de la cassure (0) au sol (`DEVELOPPE`), Z va de la lèvre (0) à l'intrados
(`BANDE`), -Y regarde le voyageur.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge
from ..commun.kit import CARRE
from .monuments_outils import BLEU, IVOIRE, NUIT, coquille, cycle, finir

LARGE, HAUT = 7.8, 6.4                                        # l'emprise : de x = -3,9 à x = +3,9
BOUT = LARGE / 2                                               # l'aplomb de la cassure, et le centre des deux ellipses
DEHORS, DEDANS = (7.48, 6.34), (5.80, 4.68)                    # demi-axes de la lèvre et de l'intrados
DEVELOPPE, BANDE, EPAIS = 9.6, 1.80, 0.55
BISEAU, DOS = 1.26, 1.46                                       # où commence le biseau des lettres, et celui du dos
VOILE = (0.95, 0.0, 2.10)


def arc(p):
    """Du dessin à plat à l'arche debout."""
    x, y, z = np.asarray(p, float).T
    t = (1 - x / DEVELOPPE) * math.pi / 2
    c, s, q = np.cos(t), np.sin(t), z / BANDE
    a, b = DEHORS[0] + (DEDANS[0] - DEHORS[0]) * q, DEHORS[1] + (DEDANS[1] - DEHORS[1]) * q
    h = b * s
    pied = np.exp(-(np.maximum(h, 0) / 0.55) ** 2)             # le pied s'évase
    return np.column_stack([BOUT - a * c + pied * (0.50 * q - 0.18), y * (0.84 + 0.28 * c ** 1.5 + 0.30 * pied) + 0.10 * np.sin(2 * t), h])


# ================================================================================================ la section et la cassure
def _coupe(z, s):
    """Le contour de la plaque à la hauteur z : le devant (s = -1) et le dos (s = 1)."""
    z = np.asarray(z, float)
    levre = np.interp(z, (-0.07, -0.05, 0.0, 0.08, 0.17, 0.26), (0.10, 0.34, 0.55, 0.64, 0.60, EPAIS))
    fin = BISEAU if s < 0 else DOS
    creux = np.clip((z - fin) / (BANDE - fin), 0, 1) * (0.45 if s < 0 else 0.30)
    return s * (np.where(z < 0.26, levre, EPAIS) - creux)


Z_FIN = np.array([-0.07, -0.05, 0.0, 0.08, 0.17, 0.26, 0.36, 0.45, 0.56, 0.64, 0.76, 0.87, 0.95, 1.05, 1.16, BISEAU, 1.36, DOS, 1.64, BANDE])
FEUILLETS = np.array([0.0, 0.18, 0.44, 0.53, 0.80, 1.0])       # du devant au dos ; le troisième est la veine d'ambre
RETRAIT = np.array([0.66, 0.38, 0.22, 0.0, 0.46])              # ce que chaque feuillet recule derrière le plus long


def cassure(z, k):
    """L'abscisse à plat où casse le feuillet k. Les deux sœurs ont la même, dent pour dent."""
    z = np.asarray(z, float)
    dents = np.interp(z, Z_FIN, np.array([0, .02, .08, .02, .10, .26, .30, .34, .12, .06, .10, .20, .46, .40, .16, .04, .10, .34, .20, 0]) * 1.10)
    propre = np.interp(z, Z_FIN, np.random.default_rng(700 + k).uniform(-0.07, 0.07, len(Z_FIN)))
    garde = np.clip((z + 0.07) / 0.22, 0, 1) * np.clip((BANDE - z) / 0.22, 0, 1)
    return 0.02 + 0.50 * np.clip(z / BANDE, 0, 1) + (dents + RETRAIT[k] + propre) * garde


def _plaque(f: Forge):
    """Le corps : une peau par face, la cassure à feuillets au bout."""
    zs = cycle(f, Z_FIN, Z_FIN[[0, 2, 5, 7, 9, 11, 13, 15, 17, 19]], np.array([-0.07, 0.26, 0.76, BISEAU, DOS, BANDE]), np.array([-0.07, 0.26, BISEAU, DOS, BANDE]))
    rangs = cycle(f, 26, 13, 9, 6)
    d = 1 + f.detail
    dernier = len(FEUILLETS) - 2
    long = int(np.argmin(RETRAIT))                             # de loin, la silhouette est celle du feuillet le plus long

    def bande(z, y, k):
        """Une peau tendue entre les hauteurs `z`, de la cassure du feuillet k jusqu'au sol."""
        m = len(z) - 1
        def peau(u, v):
            zz = np.interp(v * m, np.arange(m + 1), z)
            x0 = cassure(zz, k)
            return x0 + (DEVELOPPE - x0) * u, y(zz), zz
        return peau, rangs * d, m * d
    for s, k in ((-1, 0), (1, dernier)) if f.detail < 2 else ((-1, long), (1, long)):
        pli = BISEAU if s < 0 else DOS
        for a, b, m, t in ((-0.07, 0.26, "calcaire_lisse", "#FFFBF2"), (0.26, pli, "calcaire_lisse", "#D9D3C6" if f.detail < 2 else "#C2BBAD"), (pli, BANDE, "calcaire_lisse", "#7F9DC6" if s < 0 else "#E3E8E4")):
            z = zs[(zs >= a - 1e-6) & (zs <= b + 1e-6)]
            f.matiere(m, t)
            fonction, nu, nv = bande(z, lambda q, s=s: _coupe(q, s), k)
            f.nappe((lambda u, v, g=fonction: g(1 - u, v)) if s < 0 else fonction, nu, nv)
    # L'intrados, poli par le voile ; l'arête de la lèvre.
    for z, m, t, sens in ((BANDE, "calcaire_lisse", "#DCEBE6", 1), (-0.07, "calcaire_lisse", "#FFFBF2", -1)):
        a, b = float(_coupe(z, -1)), float(_coupe(z, 1))
        f.matiere(m, t)
        x0 = float(cassure(z, 0))
        g = lambda u, v, z=z, a=a, b=b, x0=x0: (x0 + (DEVELOPPE - x0) * u, a + (b - a) * v, 0 * u + z)
        f.nappe(g if sens > 0 else (lambda u, v, g=g: g(1 - u, v)), rangs * d, d)
    # La cassure : chaque feuillet a son bout, et l'on voit la tranche de ceux qui dépassent.
    if f.detail >= 2:
        y0, y1 = _coupe(zs, -1), _coupe(zs, 1)
        f.matiere("calcaire_lisse", "#E9E4DA")
        P = np.stack([np.column_stack([cassure(zs, long), y0, zs]), np.column_stack([cassure(zs, long), y1, zs])], 1)
        _tranche(f, P)
        return
    y0, y1 = _coupe(zs, -1), _coupe(zs, 1)
    y = lambda q: y0 + (y1 - y0) * q
    for k in range(dernier + 1):
        m, t = (("calcaire_lisse", "#F3EDE2"), ("calcaire_lisse", "#D5DEE2"), ("ambre", "#FFE2B0"), ("calcaire_lisse", "#FFFFFF"), ("calcaire_lisse", "#E6DACD"))[k]
        f.matiere(m, t)
        x = cassure(zs, k)
        _tranche(f, np.stack([np.column_stack([x, y(FEUILLETS[k]), zs]), np.column_stack([x, y(FEUILLETS[k + 1]), zs])], 1))
        if k < dernier:
            suivant = cassure(zs, k + 1)
            f.matiere("calcaire_lisse", "#CBD6DC" if k != 1 else "#F6DDB0")
            q = y(FEUILLETS[k + 1])
            _tranche(f, np.stack([np.column_stack([x, q, zs]), np.column_stack([suivant, q, zs])], 1), (0, -1 if RETRAIT[k] > RETRAIT[k + 1] else 1, 0))


def _tranche(f: Forge, P, vers=(-1, 0, 0)):
    """Une bande de faces plates entre deux lignes P[:, 0] et P[:, 1], tournée vers `vers`."""
    Q = np.stack([P[:-1, 0], P[1:, 0], P[1:, 1], P[:-1, 1]], 1)
    n = np.cross(Q[:, 2] - Q[:, 0], Q[:, 3] - Q[:, 1])
    l = np.linalg.norm(n, axis=1)
    Q, n = Q[l > 1e-5], n[l > 1e-5] / l[l > 1e-5][:, None]
    inverse = n @ np.asarray(vers, float) < 0
    Q[inverse] = Q[inverse][:, ::-1]
    n[inverse] *= -1
    i, j = (1, 2) if abs(vers[0]) > 0.5 else (0, 2)
    f.poser(Q, np.repeat(n[:, None], 4, 1), Q[..., [i, j]])


# ================================================================================================ les lits de croissance
def _croissance(f: Forge, hasard):
    """Quatre lits de coquille par face, la lèvre vers le dehors. Ils cassent l'un après l'autre avant d'atteindre le bout."""
    if f.detail >= 2:
        return
    lignes = (0.22, 0.37, 0.55, 0.76, 0.99, BISEAU - 0.015)
    n = len(lignes) - 1
    onde = lambda x, k: 0.030 * np.sin(1.05 * x + 1.7 * k) + 0.018 * np.sin(2.3 * x + 2.6 * k)
    casse = (0.06, 0.40, 0.12, 0.66, 0.30)                     # aucun lit ne s'arrête au même endroit
    for s in (-1, 1):
        fin = lignes if s < 0 else (*lignes[:-1], 1.45)
        with f.repere((0, 0, 0), echelle=(1, -s, 1)):          # le dos est le reflet du devant
            for k in range(n):
                bas = lambda x, k=k: fin[k] + onde(x, k) * (k > 0)
                haut = lambda x, k=k: fin[k + 1] + onde(x, k + 1) * (k < n - 1)
                depart = float(cassure((fin[k] + fin[k + 1]) / 2, 0 if s < 0 else 4)) + casse[k if s < 0 else n - 1 - k] + hasard.uniform(0, 0.10)
                coquille(f, hasard, bas, haut, depart, DEVELOPPE - 0.02, -EPAIS + 0.01, 0.05, (0.05 + 0.012 * k, 0.085 + 0.018 * k), (0.75, 1.55),
                         ("#FFFFFF", "#E3E9EC", "#FFF6E8", "#D3DEE4", "#F7EDE2")[k], 1.6, grains=5, long=2.4, matiere="calcaire_lisse")


# ================================================================================================ les lettres
def _spire(cx, cz, r0, r1, a0, a1, n=9):
    a, r = np.radians(np.linspace(a0, a1, n)), np.linspace(r0, r1, n)
    return [(cx + q * math.cos(b), cz + q * math.sin(b)) for q, b in zip(r, a)]


# Sept signes faits des mêmes gestes : une queue qui s'enroule, une vague, une barre, un point. Aucun ne se répète.
LETTRES = (
    # la fougère : une tige qui s'enroule en bas, deux feuilles
    ([[(0.22, 0.50), (0.02, 0.30), (-0.10, 0.05)] + _spire(0.08, -0.24, 0.24, 0.07, 160, 510, 11), [(-0.40, 0.34), (-0.12, 0.26)], [(-0.44, 0.06), (-0.16, 0.00)]], []),
    # l'oreille : un anneau ouvert en bas, un point dedans
    ([_spire(0.0, 0.02, 0.42, 0.38, -60, 235, 12) + [(-0.36, -0.48)]], [(0.06, 0.02)]),
    # les deux vagues
    ([[(-0.30, 0.50), (-0.12, 0.34), (-0.16, 0.10), (-0.34, -0.10), (-0.32, -0.34), (-0.12, -0.50)], [(0.14, 0.50), (0.32, 0.34), (0.28, 0.10), (0.10, -0.10), (0.12, -0.34), (0.32, -0.50)]], []),
    # la coquille : trois rayons, un bord
    ([_spire(0.0, -0.36, 0.78, 0.78, 142, 38, 8), [(-0.02, -0.46), (-0.36, 0.02)], [(0.0, -0.46), (0.0, 0.26)], [(0.02, -0.46), (0.36, 0.02)]], []),
    # les deux mains : deux arcs qui se cherchent
    ([_spire(-0.12, 0.14, 0.30, 0.30, 12, 205, 8), _spire(0.12, -0.14, 0.30, 0.30, 192, 385, 8)], [(0.40, 0.40), (-0.40, -0.40)]),
    # la ville sur la mer
    ([_spire(0.02, 0.16, 0.07, 0.32, 200, 540, 11) + [(-0.36, -0.10)], [(-0.46, -0.36), (-0.22, -0.28), (0.02, -0.40), (0.24, -0.30), (0.46, -0.40)]], []),
    # l'épine
    ([[(0.10, 0.50), (-0.02, 0.24), (0.03, -0.06), (-0.04, -0.50)], [(-0.40, 0.30), (-0.08, 0.20)], [(0.08, 0.04), (0.42, 0.12)], [(-0.38, -0.20), (-0.06, -0.26)]], [(0.34, -0.30)]),
)
TAILLE, PAS = 0.50, 0.905


def _lettres(f: Forge):
    """Le mot : du pied vers la cassure. Les signes sont couchés dans le biseau, à moitié pris dans la pierre."""
    dz, dy = BANDE - BISEAU, 0.45
    l = math.hypot(dz, dy)
    monte, sort = np.array([0, -dy / l, -dz / l]), np.array([0, -dz / l, dy / l])          # vers la lèvre ; hors du biseau
    centre = np.array([0, -EPAIS + dy / 2, (BANDE + BISEAU) / 2])
    f.matiere("ambre")
    for i, (traits, points) in enumerate(LETTRES):
        o = centre + (1.72 + PAS * (6 - i), 0, 0)
        place = lambda q, e: o + np.array([-q[0] * TAILLE * 1.12, 0, 0]) + monte * (q[1] * TAILLE) + sort * e
        if f.detail >= 3:
            a = [place(q, 0.10) for q in ((-0.24, -0.36), (0.24, -0.36), (0.24, 0.36), (-0.24, 0.36))]
            f.polygone(a)
            continue
        for t in traits:
            q = np.array(t)
            if f.detail == 2 and len(t) > 4:
                q = q[np.linspace(0, len(t) - 1, 4).round().astype(int)]
            f.tube([place(v, cycle(f, 0.012, 0.012, 0.05)) for v in q], [(0.036, 0.026)] * len(q), cycle(f, 5, 3, 3), haut=sort, bouts=f.detail == 0)
        if f.detail < 2:
            for q in points:
                f.tube([place(q, -0.01), place(q, 0.032)], 0.052, cycle(f, 7, 5))


# ================================================================================================ le pied, le seuil
def _anneaux(f: Forge):
    """Trois anneaux de cuivre, trop grands pour le pied qu'ils serrent : un large, un rond aux bouts enroulés, un mince qui a glissé."""
    n = cycle(f, 26, 14, 8, 6)
    def tour(x, penche, phase, marge, ouvert=0.0):
        a = np.linspace(-90 + ouvert, 270 - ouvert, n + 1) * math.pi / 180
        c, s = np.cos(a), np.sin(a)
        plat = lambda v, e: np.sign(v) * np.abs(v) ** e
        return np.column_stack([x + penche * np.cos(a - phase), (EPAIS + 0.17 + marge) * plat(s, 0.62), 0.88 + (1.00 + marge) * plat(c, 0.62)])
    for j, (x, penche, phase, marge, r, m, t, ouvert) in enumerate((
            (DEVELOPPE - 0.50, 0.06, 2.9, -0.02, (0.040, 0.17), "cuivre_patine", "#FFFFFF", 0),
            (DEVELOPPE - 1.16, 0.14, 2.6, 0.08, (0.062, 0.062), "laiton", "#E39A6E", 13),
            (DEVELOPPE - 1.72, 0.22, 0.9, 0.05, (0.034, 0.034), "cuivre_patine", "#EADFD0", 0))):
        if f.detail >= 3 and j == 2:
            continue
        p = tour(x, penche, phase, marge, ouvert)
        f.matiere(m, t)
        f.tube(p, [r] * len(p), section=CARRE if j == 0 or f.detail >= 2 else None, n=cycle(f, 7, 6), haut=(1.0, 0, 0), bouts=bool(ouvert), seuil=55)
        if j == 1 and f.detail == 0:                           # les deux bouts du torque se regardent, enroulés
            for q, s in ((p[0], 1), (p[-1], -1)):
                u = np.array(_spire(0, 0, 0.17, 0.05, 90, 90 + 420, 13))
                f.tube([q + (0.17 - b, -0.02 - 0.03 * i / 12, s * a) for i, (a, b) in enumerate(u)], np.linspace(0.058, 0.026, 13), 6)


def _seuil(f: Forge, hasard):
    """Quatre dalles de jade serties entre deux bordures de pierre ; tout est rompu à l'aplomb de la cassure. Autour, quelques pavés, et ce qui pousse."""
    x = (-1.62, -0.42, 0.72, 1.98)
    z, w = 0.085, 0.50
    dents = [(2.94, -w), (3.22, -0.38), (3.30, -0.14), (3.04, -0.06), (3.00, 0.16), (3.36, 0.26), (3.40, w)]
    if f.detail >= 2:
        f.matiere("jade", "#77A595")
        f.prisme([(-1.62, -w), (3.05, -w), (3.30, w), (-1.62, w)], 0, z, sans=("bas",))
        f.matiere("calcaire_taille", "#7E8894")                # les pavés du pied, d'un seul tenant
        f.polygone([(-3.62, -0.85, 0.045), (-2.75, -1.30, 0.045), (0.20, -1.25, 0.045), (1.75, -0.95, 0.045), (1.75, 0.95, 0.045), (0.20, 1.25, 0.045), (-2.75, 1.30, 0.045), (-3.62, 0.85, 0.045)])
        if f.detail == 2:
            f.matiere("calcaire_lisse", "#CFC9BC")
            for s in (-1, 1):
                f.boite((0.85, s * (w + 0.14), 0.05), (4.9, 0.24, 0.10), sans=("-z",))
        return
    for i in range(4):
        f.matiere("jade", ("#7FAA9B", "#6B998A", "#8FB9A9", "#749F91")[i])
        a, b = x[i] + 0.014, (x[i + 1] - 0.014 if i < 3 else 0)
        q = [(a, -w), (b, -w), (b, w), (a, w)] if i < 3 else [(a, -w), *(dents if f.detail == 0 else dents[::3]), (a, w)]
        f.prisme(q, 0.0, z - 0.008 * (i % 2), 0.024, sans=("bas",))
    # Un filet de cuivre au milieu du seuil : c'est là que se tient le voile. Un autre à chaque joint.
    f.matiere("cuivre_patine", "#F2E4D0")
    f.boite((0.70, 0, z + 0.004), (4.56, 0.045, 0.014), 0, sans=("-z",))
    if f.detail == 0:
        for a in x[1:]:
            f.boite((a, 0, z + 0.002), (0.040, 2 * w, 0.012), 0, sans=("-z", "-y", "+y"))
        # « Un caillou posé d'un côté manque de l'autre. » Ceux qui passent en laissent un, pour voir.
        h = 0.105
        for r, e, dx, t in ((0.115, 0.065, 0, BLEU), (0.092, 0.055, 0.012, "#EDE3D0"), (0.070, 0.048, -0.010, NUIT), (0.048, 0.036, 0.006, IVOIRE)):
            f.matiere("calcaire_lisse", t)
            f.tour([(0, 0), (r * 0.8, e * 0.10), (r, e * 0.5), (r * 0.72, e * 0.92), (0, e)], 8, (2.28 + dx, -(w + 0.15) + dx, h), seuil=60)
            h += e * 0.94
    # Les bordures : de longues pierres claires, usées, deux par côté, rompues elles aussi.
    for s in (-1, 1):
        for k, (a, b) in enumerate(((-1.66, 0.34 + 0.3 * s), (0.36 + 0.3 * s, 2.92 + 0.22 * s))):
            f.matiere("calcaire_lisse", (IVOIRE, "#E9E1D2", "#F4EEE4")[(k + (s > 0)) % 3])
            c = [(a, s * (w + 0.02)), (b, s * (w + 0.02)), (b + (0.16 if k else 0), s * (w + 0.14)), (b - (0.05 if k else 0), s * (w + 0.27)), (a, s * (w + 0.27))]
            f.prisme(c, 0.0, 0.115 - 0.01 * k, 0.026, sans=("bas",))
    # Des pavés bleus autour, de plus en plus rares. Leur hasard est à eux : les mêmes pavés à chaque niveau.
    sort, biseau = np.random.default_rng(778), cycle(f, 0.02, 0)
    for cote in (-1, 1):
        xx = -1.70
        while xx < 3.0:
            l, la, quoi, dy, h, k = sort.uniform(0.40, 0.74), sort.uniform(0.34, 0.44), sort.random(), sort.uniform(-0.02, 0.05), sort.uniform(0.03, 0.06), int(sort.integers(3))
            if quoi < 0.86 - 0.16 * xx:
                f.matiere("calcaire_taille", (BLEU, NUIT, "#B4C0CE")[k])
                f.boite((xx + l / 2, cote * (w + 0.52 + dy), h / 2), (l - 0.03, la, h), biseau, sans=("-z",))
            xx += l
    for a in np.radians((98, 128, 158, 205, 234, 262)):
        k, penche, l, h = int(sort.integers(3)), sort.uniform(-6, 6), sort.uniform(0.50, 0.68), 0.08 + sort.uniform(-0.02, 0.02)
        f.matiere("calcaire_taille", (BLEU, NUIT, "#B4C0CE")[k])
        with f.repere((max(-3.50, -2.72 + 1.45 * math.cos(a)), 1.30 * math.sin(a), 0), tour=math.degrees(a) + 90 + penche):
            f.boite((0, 0, 0.04), (l, 0.44, h), biseau, sans=("-z",))
    # Ce qui a poussé au pied depuis qu'on l'a posée là.
    for nom, px, py, l, h in (("fougere", -1.72, -0.98, 0.70, 0.55), ("herbe_a", -2.20, -1.22, 0.55, 0.42), ("fleur_violette", -3.25, -1.12, 0.50, 0.46), ("lavande", -1.66, 1.00, 0.55, 0.52),
                              ("herbe_b", -3.30, 1.05, 0.60, 0.45), ("herbe_a", 3.36, -0.86, 0.45, 0.34), ("fleur_blanche", 2.55, 1.02, 0.42, 0.36))[: cycle(f, 7, 4)]:
        kit.touffe(f, nom, (px, py, 0.0), l, h, cycle(f, 3, 2))


def _filets(f: Forge):
    """Le liseré de cuivre du biseau, et les fêlures où l'ambre remonte."""
    if f.detail >= 2:
        return
    n = cycle(f, 24, 11)
    f.matiere("cuivre_patine", "#F2E4D0")
    for z, y in ((BISEAU + 0.012, -EPAIS - 0.012), (BANDE - 0.004, -EPAIS + 0.45 - 0.012)):
        x = np.linspace(float(cassure(z, 0)) + 0.03, DEVELOPPE - 0.01, n + 1)
        f.tube(np.column_stack([x, 0 * x + y, 0 * x + z]), 0.026, cycle(f, 5, 3), bouts=False)
    if f.detail == 0:
        f.matiere("ambre", "#FFDDA6")
        for pts in ([(0.95, 0.60), (1.25, 0.56), (1.45, 0.66), (1.85, 0.60)], [(0.80, 1.02), (1.05, 1.10), (1.30, 1.04), (1.52, 1.12), (1.80, 1.07)]):
            f.tube([(x, -EPAIS - 0.012, z) for x, z in pts], np.linspace(0.022, 0.006, len(pts)), 4, bouts=False)


# ================================================================================================ la pièce
def arche_soeur(d):
    """La demi-arche des voyages."""
    f = Forge("SM_AEL_OST_Arche_Soeur", d, graine=7)
    hasard = np.random.default_rng(777)
    with f.courbe(arc):
        _plaque(f)
        _croissance(f, hasard)
        _filets(f)
        _lettres(f)
        _anneaux(f)
        if d == 0:
            bornes = np.linspace(0.45, DEVELOPPE, 8)
            for a, b in zip(bornes[:-1], bornes[1:]):
                f.volume_convexe([(x, y, z) for x in (a, b) for y in (-0.72, 0.72) for z in (-0.05, BANDE)])
    _seuil(f, hasard)
    if d == 0:
        f.volume_convexe([(x, y, z) for x, y in ((-1.66, -0.77), (2.9, -0.77), (3.3, 0.77), (-1.66, 0.77)) for z in (0.0, 0.10)])
    f.prise("Voile", VOILE)
    f.prise("Lumiere_Lettres", (0.4, -1.1, 3.4)), f.prise("Lumiere_Cassure", (BOUT, 0, 5.4)), f.prise("Lumiere_Seuil", (0.7, -0.4, 0.5))
    finir(f, mousse=0.75, ombre=0.45, humide=1.1, garder=("jade",),
          passage=lambda x, y, z: 0.85 * (z < 0.2) * np.clip((x + 1.9) / 0.5, 0, 1))
    return f
