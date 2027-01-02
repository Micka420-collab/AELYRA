"""La porte du Greffe des Serments, au bout de l'avenue, adossée à la nuque du Titan.

Deux grandes côtes montent du dallage et se croisent au sommet, l'une devant l'autre. Entre elles, la nuque a été taillée en strates :
des lits de carapace brute et des assises maçonnées, qui s'écartent autour de l'ouverture comme l'eau autour d'une pile. Une troisième
côte, plus fine, longe le battant gauche et s'enroule autour de la rosace.

Sur les battants, une spirale de bronze : la queue d'Ostrelle, ou une oreille. De part et d'autre, huit trous dans la pierre, un par
ville. Le deuxième est rebouché au plâtre. Le troisième, celui d'Ostrelle, est si poli que la pierre s'y creuse ; le dallage aussi.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, cercle, lineaire, lisser, unitaire
from ..commun.kit import CARRE, FACADE, courbe, etoile
from .monuments_outils import (BLEU, BRONZE, IVOIRE, NUIT, OS, OS_FIL, Os, anneau, collier, coquille, cycle, embrasure, fanal, fil_debout, finir, grain, ossature,
                               vagues, volute)

SOL = 0.48                                                    # le palier, en haut des trois marches
L, H, NAISSANCE = 4.8, 7.0, 4.10                              # l'ouverture : largeur, hauteur, naissance de l'ogive au-dessus du palier
C = ((H - NAISSANCE) ** 2 - L * L / 4) / L                    # décalage des centres de l'ogive
MUR, FOND = -0.60, 0.95                                       # le nu du mur, le plan des battants
VOUSSURE = 0.78                                               # largeur des archivoltes
ROSE_Z, ROSE_R = 10.36, 1.86
TROUS = (-5.92, -5.28, -4.56, -3.90, 3.90, 4.56, 5.22, 5.88)
FINE = 3.30                                                   # l'écart des deux côtes fines, entre les archivoltes et les trous
TROU_Z = SOL + 1.50
LITS = (0.0, SOL, 1.27, 2.70, 3.25, 4.10, 4.62, 5.60, 6.20, 7.15, 7.75, 8.65, 9.25, 10.20, 10.85, 11.75, 12.35, 13.05)


def ogive(a=0.0, n=9, bas=0.0):
    """Le contour de l'ouverture, élargi de `a`, en (x, z), de gauche à droite en passant par la pointe."""
    r = L / 2 + C + a
    fin = math.acos(min(1.0, C / r))
    t = np.linspace(0, fin, n)
    d = np.column_stack([-C + r * np.cos(t), SOL + NAISSANCE + r * np.sin(t)])
    d[-1, 0] = 0.0
    droite = np.vstack([[(L / 2 + a, SOL + bas)], d])
    return np.vstack([droite[:-1] * (-1, 1), droite[::-1]])


def _dedans(z):
    """Demi-largeur du vide à la hauteur z : les archivoltes de la porte, puis le cercle de la rosace."""
    z = np.asarray(z, float)
    r = L / 2 + C + VOUSSURE
    h = z - SOL - NAISSANCE
    porte = np.where(h <= 0, L / 2 + VOUSSURE, np.sqrt(np.maximum(0, r * r - np.maximum(h, 0) ** 2)) - C)
    rose = np.sqrt(np.maximum(0, (ROSE_R + 0.42) ** 2 - (z - ROSE_Z) ** 2))
    return np.maximum(np.maximum(porte, rose), 0.0)


def _dehors(z):
    """Demi-largeur de la masse de pierre."""
    return np.interp(z, (0, 4.6, 6.2, 7.6, 9.2, 10.6, 11.8, 12.6, 13.2), (7.80, 7.76, 7.58, 7.08, 6.30, 5.32, 4.10, 2.90, 1.70))


def _lit(x, z):
    """Les lits ondulent de plus en plus en montant, et se soulèvent au-dessus de l'ouverture."""
    k = np.clip((z - 2.7) / 4.0, 0, 1)
    return z + k * (0.16 * np.sin(0.95 * x + 0.16 * z + 0.7) + 0.09 * np.sin(2.1 * x - 0.4 * z) - 0.012 * (np.abs(x) - 3) ** 2)


# ================================================================================================ la masse
TEINTES = ("#8796AA", "#A9B7C6", "#F6EFDF", "#CFC6B6", "#F2E6CF", "#B4BFCA", "#EFE4CF", "#D8C7A8")


def _bord(s, u, z, bord=0.0, dalle=False):
    """Le point (x, z) d'un lit de hauteur z, à la fraction u entre l'ouverture (0) et l'épaule (1), du côté s."""
    u = np.asarray(u, float)
    x = np.full(u.shape, 4.0)
    for _ in range(4):
        zz = np.minimum(_lit(s * x, z), 13.35)
        a = np.full(u.shape, 6.30) if dalle else _dedans(zz) if z > 1e-6 else np.full(u.shape, L / 2 + VOUSSURE)
        x = a + (np.maximum(np.minimum(_dehors(zz) + bord, 7.90), a + 0.02) - a) * u
    return np.stack([s * x, zz], -1)


def _strates(f: Forge):
    """Un lit après l'autre, de chaque côté de l'ouverture : des plaques de carapace qui bombent, des pierres appareillées entre elles."""
    hasard = np.random.default_rng(77)
    n = cycle(f, 9, 6, 3, 2)
    lits = LITS if f.detail < 2 else LITS[:4] + LITS[4::2] if f.detail == 2 else (0.0, 1.27, 2.70, 5.60, 8.65, 11.75, 13.05)
    for i, (z0, z1) in enumerate(zip(lits[:-1], lits[1:])):
        brut = i >= 4 and i % 2 == 0                          # carapace brute une fois sur deux, maçonnerie entre deux
        saillie = (-0.16, -0.08, 0.0, -0.16, -0.05)[i] if i < 5 else (-0.15 if brut else 0.03) + hasard.uniform(-0.04, 0.04)
        bord = 0.0 if i < 4 else hasard.uniform(-0.22, 0.12)
        dalle = i == 2 and f.detail < 2
        if dalle:
            _dalle_des_trous(f, z0, z1)
        for s in (-1, 1):
            u = np.linspace(0, 1, n + 1)
            a, b = _bord(s, u, z0, bord, dalle), _bord(s, u, z1, bord, dalle)
            plaque, pierres = brut and f.detail < 2, not brut and not dalle and f.detail == 0 and i > 0
            y = np.full(n + 1, MUR + (0.10 if plaque or pierres else saillie))
            A, B = np.column_stack([a[:, 0], y, a[:, 1]]), np.column_stack([b[:, 0], y, b[:, 1]])

            def bande(P0, P1, vers, uv0, uv1):
                q = np.stack([P0[:-1], P0[1:], P1[1:], P1[:-1]], 1)
                t = np.stack([uv0[:-1], uv0[1:], uv1[1:], uv1[:-1]], 1)
                m = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) + np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 0])
                ok = np.linalg.norm(m, axis=1) > 1e-6
                q, t, m = q[ok], t[ok], unitaire(m[ok])
                inv = m @ np.asarray(vers, float) < 0
                q[inv], t[inv], m[inv] = q[inv][:, ::-1], t[inv][:, ::-1], -m[inv]
                f.poser(q, np.repeat(m[:, None], 4, 1), t)
            nom = OS if brut else "calcaire_taille" if i not in (2, 3) else "calcaire_lisse"
            k = OS_FIL * 0.55 if brut else 1.0
            clair = ("#FFFFFF", "#F4F1EA")[i // 2 % 2]
            fond = TEINTES[i % len(TEINTES)] if not brut else clair
            if f.detail >= 2:                                 # de loin, l'ombre entre les plaques se fond dans la teinte
                fond = tuple(lineaire(fond) * (0.50 if brut or i in (2, 3) else 0.62))
            f.matiere(nom, fond)
            uv = lambda P, w=0.0: np.column_stack([P[:, 0], P[:, 2] + w]) * k
            derriere = lambda P: P * (1, 0, 1) + (0, 4.0, 0)
            # Dessus jusqu'au fond : c'est lui qu'on voit sur les épaules, où les lits s'étagent. Dessous : l'ombre du surplomb.
            bande(B, derriere(B) if f.detail < 3 or i > 1 else B + (0, 0.6, 0), (0, 0, 1), uv(B), uv(B, 4.0))
            if f.detail < 2 and i > 1 and not plaque:
                bande(A, A + (0, 0.5, 0), (0, 0, -1), uv(A), uv(A, 0.5))
            C0 = np.array([A[-1], B[-1]])
            bande(C0, C0 * (1, 0, 1) + (0, 4.0, 0), (s, 0, 0), np.column_stack([C0[:, 1], C0[:, 2]]) * k, np.column_stack([C0[:, 1] * 0 + 4, C0[:, 2]]) * k)
            if plaque:
                _plaques(f, hasard, s, z0, z1, bord, clair)
            elif pierres:
                bande(A, B, (0, -1, 0), uv(A), uv(B))
                _pierres(f, hasard, i, s, z0, z1, bord)
            else:
                bande(A, B, (0, -1, 0), uv(A), uv(B))
    # Le dos : plat, à y = 4, invisible contre la nuque. On le ferme pour les ombres.
    z = np.array([q for q in (0, 4.6, 7.6, 10.6, 12.6, 13.2)])
    f.matiere("calcaire_taille", "#8A8A88")
    w = _dehors(z) - 0.05
    f.polygone([(-a, 4.0, b) for a, b in zip(w[::-1], z[::-1])] + [(a, 4.0, b) for a, b in zip(w, z)])
    if f.detail < 2:
        # La vague d'Ostrelle court sur le bandeau, au-dessus des trous. Elle s'arrête où le tailleur s'est arrêté.
        with f.repere((0, MUR - 0.16, 0)):
            for x0, x1 in ((-6.15, -4.31), (3.62, 6.15)):
                vagues(f, x0, x1, 2.79, 0.36, 0.055, "calcaire_lisse", "#FFFFFF", pas=0.46)


def _plaques(f: Forge, hasard, s, z0, z1, bord, clair):
    """Un lit de carapace brute, vu par la tranche : deux rangs de feuillets à la lèvre festonnée, couchés dans la courbe du lit."""
    p0, p1 = _bord(s, np.array([0.0, 1.0]), (z0 + z1) / 2, bord)
    large, h = abs(p1[0] - p0[0]), z1 - z0

    def coucher(p):
        u = np.clip(np.abs(p[:, 0]) / large, 0, 1)
        a, b = _bord(s, u, z0, bord), _bord(s, u, z1, bord)
        q = a + (b - a) * (p[:, 2:3] / h)
        return np.column_stack([q[:, 0], MUR + 0.10 + p[:, 1], q[:, 1]])
    x = (0.0, large) if s > 0 else (-large, 0.0)
    phase = hasard.uniform(0, TAU)
    mi = lambda v: h * 0.50 + 0.05 * np.sin(1.9 * v + phase)
    with f.courbe(coucher):
        coquille(f, hasard, lambda v: 0 * v, mi, *x, 0.0, 0.05, (0.24, 0.36), (0.46, 0.86), clair)
        coquille(f, hasard, mi, lambda v: 0 * v + h - 0.03, *x, 0.0, 0.05, (0.19, 0.29), (0.46, 0.86), clair)


def _pierres(f: Forge, hasard, i, s, z0, z1, bord):
    """Un rang de pierres : longueurs inégales, une sur cinq en ivoire, chacune un peu plus ou un peu moins avancée."""
    p0, p1 = _bord(s, np.array([0.0, 1.0]), (z0 + z1) / 2, bord)
    large = abs(p1[0] - p0[0])
    m = max(1, round(large / (1.35 if i == 3 else 1.0)))
    c = np.linspace(0, 1, m + 1)
    c[1:-1] += hasard.uniform(-0.28, 0.28, max(0, m - 1)) / m
    for u0, u1 in zip(c[:-1], c[1:]):
        j = 0.007 / max(0.5, large)
        b, h = _bord(s, np.array([u0 + j, u1 - j]), z0, bord), _bord(s, np.array([u0 + j, u1 - j]), z1, bord)
        q = np.array([b[0] + (0, 0.006), b[1] + (0, 0.006), h[1] - (0, 0.006), h[0] - (0, 0.006)])
        if i == 3:
            f.matiere("calcaire_lisse", ("#C9BBA2", "#BFB29B", "#D2C6B0")[int(hasard.integers(3))])
            f.prisme(q, -MUR - 0.12, -MUR + 0.16, 0.035, base=FACADE, sans=("bas",))
        else:
            ivoire = hasard.random() < 0.2
            f.matiere("calcaire_lisse", "#FFFFFF" if ivoire else (BLEU, "#B4C0CE", NUIT, "#A7B2BC")[int(hasard.integers(4))])      # une pierre modelée n'a pas de joints dessinés
            f.prisme(q, -MUR - 0.12, -MUR + (0.085 if i == 1 else -0.03) + hasard.uniform(-0.025, 0.045), 0.024, base=FACADE, sans=("bas",))


# ================================================================================================ les huit trous
def _dalle_des_trous(f: Forge, z0, z1):
    """La dalle lisse, à hauteur de bouche : huit panneaux percés, polis, chacun sous son signe."""
    n = cycle(f, 18, 10)
    a = np.arange(n) / n * TAU
    x0, x1 = L / 2 + VOUSSURE, 6.30
    for s in (-1, 1):
        ici = sorted(x for x in TROUS if x * s > 0)
        bords = [min(s * x0, s * x1)] + [(p + q) / 2 for p, q in zip(ici[:-1], ici[1:])] + [max(s * x0, s * x1)]
        for j, x in enumerate(ici):
            k = TROUS.index(x)
            use = (0.8, 0.0, 1.9, 0.9, 1.15, 0.7, 1.0, 0.85)[k]                 # ce que les bouches ont usé
            rx, rz = 0.215 + 0.045 * use, 0.165 + 0.030 * use
            f.matiere("calcaire_lisse", "#F4ECDC")
            coins = np.array([(bords[j], z0), (bords[j + 1], z0), (bords[j + 1], z1), (bords[j], z1)])
            m = [max(1, round(float(np.hypot(*(q - p))) / cycle(f, 0.22, 0.5))) for p, q in zip(coins, np.roll(coins, -1, 0))]
            bord = [p + (q - p) * i / e for p, q, e in zip(coins, np.roll(coins, -1, 0), m) for i in range(e)]      # un bord serré : l'ombre s'y pose sans faire de coins
            f.prisme(bord, -MUR - 0.01, -MUR, base=FACADE, trous=[np.stack([x + rx * np.cos(a), TROU_Z + rz * np.sin(a)], 1)], sans=("bas", "cotes"))
            _trou(f, k, x, rx, rz, use, n)


def _trou(f: Forge, k, x, rx, rz, use, n):
    f.prise(f"Trou_{k + 1}", (x, MUR - 0.10, TROU_Z))
    nn = round(n * (1 + 0.75 * f.detail))
    with f.repere((x, MUR, TROU_Z), echelle=(1.0, 1.0, rz / rx)):
        if k == 1:
            # Rebouché : un paquet de plâtre, lissé au pouce, qui déborde et qui a craqué.
            f.matiere("crepi")
            f.tour([(rx * 1.32, -0.004), (rx * 1.22, 0.030), (rx * 0.80, 0.062), (rx * 0.35, 0.050), (0, 0.058)], nn, base=FACADE)
            if f.detail == 0:
                f.matiere("calcaire_taille", "#6C6A66")
                for p in ([(-0.19, 0.10), (-0.08, 0.04), (0.02, 0.07), (0.12, -0.02), (0.20, -0.05)], [(0.02, 0.07), (0.06, 0.16), (0.04, 0.22)]):
                    f.tube([(a, -0.064 + 0.10 * (a * a + b * b), b) for a, b in p], 0.0055, 3, bouts=False)
            return
        # Une lèvre de pierre, bombée par l'usage ; puis l'entonnoir et le noir.
        e = 0.030 + 0.022 * use
        f.matiere("calcaire_lisse", ("#E9DDC6", "#FFFFFF")[use > 1.5])
        f.tour([(rx * 1.42, -0.003), (rx * 1.30, e * 0.75), (rx * 1.12, e), (rx * 0.94, e * 0.45), (rx * 0.74, -0.05), (rx * 0.56, -0.16)], nn, base=FACADE, seuil=60)
        f.matiere("calcaire_taille", "#4E4A48")
        f.tour([(rx * 0.56, -0.16), (rx * 0.46, -0.42)], nn, base=FACADE)
        f.matiere("calcaire_taille", "#141416")
        f.tour([(rx * 0.47, -0.42), (0, -0.43)], nn, base=FACADE)
    if f.detail == 0:
        _signe(f, k, (x, MUR - 0.012, TROU_Z + 0.50))


def _signe(f: Forge, k, p, r=0.13):
    """Le signe d'une ville, en bronze : huit dessins de la même main, jamais deux pareils."""
    p = np.asarray(p, float)
    f.matiere("laiton", "#C9A878" if k != 1 else "#5E5048")
    q = lambda pts: [p + (a * r, 0, b * r) for a, b in pts]
    arc_ = lambda x, y, s, a0, a1, n=9: [(x + s * math.cos(math.radians(t)), y + s * math.sin(math.radians(t))) for t in np.linspace(a0, a1, n)]
    trait = lambda pts, e=0.016: f.tube(q(pts), e, 4)
    point = lambda x, y, e=0.028: f.tour([(e, 0), (e * 0.7, 0.014), (0, 0.018)], 6, p + (x * r, 0, y * r), base=FACADE)
    if k == 0:                                                # deux feuilles
        trait(arc_(0.75, -0.1, 0.95, 120, 200)), trait(arc_(-0.75, -0.1, 0.95, 60, -20)), point(0, 0.95)
    elif k == 1:                                              # un poisson barré
        trait(arc_(0, -0.7, 1.05, 40, 140)), trait(arc_(0, 0.7, 1.05, 220, 320)), trait([(-0.9, -0.7), (0.9, 0.7)])
    elif k == 2:                                              # la queue enroulée d'Ostrelle
        t = np.linspace(0, 1, 18)
        trait([((1 - 0.8 * a) * math.cos(5.2 * math.pi / 2 * a + 0.4), (1 - 0.8 * a) * math.sin(5.2 * math.pi / 2 * a + 0.4)) for a in t], 0.022)
    elif k == 3:                                              # une trame
        for a in (-0.6, 0.0, 0.6):
            trait([(a, -0.9), (a, 0.9)])
        trait([(-0.95, 0.25), (0.95, -0.25)])
    elif k == 4:                                              # une braise
        trait([(-0.7, -0.8), (-0.35, 0.1), (0.1, 0.95), (0.35, 0.0), (0.7, -0.8)]), point(0.02, -0.45, 0.034)
    elif k == 5:                                              # un croissant couché
        trait(arc_(0, 0.35, 0.95, 190, 350)), trait(arc_(0, 0.75, 0.85, 215, 325)), point(0, 0.75)
    elif k == 6:                                              # trois îles
        point(-0.7, -0.1, 0.036), point(0, 0.35, 0.036), point(0.7, -0.1, 0.036), trait([(-0.95, -0.75), (-0.3, -0.55), (0.3, -0.75), (0.95, -0.55)])
    else:                                                     # une fleur ouverte d'un côté
        for a in (-20, 40, 100, 160):
            trait([(0, 0)] + arc_(0.55 * math.cos(math.radians(a)), 0.55 * math.sin(math.radians(a)), 0.33, a + 150, a - 150, 7) + [(0, 0)], 0.013)


# ================================================================================================ l'ouverture
def _ouverture(f: Forge):
    """Les archivoltes, les battants, et la spirale de bronze qui écoute."""
    n = cycle(f, 10, 6, 4, 3)
    if f.detail >= 2:
        # De loin : une embrasure sombre, deux battants, la spirale.
        c = ogive(0.16, n)
        f.matiere("calcaire_lisse", "#7F8B99")
        f.prisme(ogive(1.25, n), -MUR - 0.2, -MUR + 0.05, base=FACADE, trous=[c], sans=("bas",))
        embrasure(f, c, 0.55, "calcaire_lisse", "#8A857C", avant=MUR)
        f.matiere("bois_sombre", "#B89880")
        f.prisme(c, -0.56, -0.55, base=FACADE, sans=("bas", "cotes"))
        if f.detail == 2:
            volute(f, (0, 0.50, SOL + 3.75), 1.62, 2.0, 0.17, matiere="laiton", n=66, debut=200)
        return
    embrasure(f, ogive(0.0, n), FOND, "calcaire_taille", "#8E8D8C", 0.7, avant=0.25)
    # Quatre archivoltes qui reculent : pierre bleue, os cordé, ivoire, bronze.
    for j, (a, y, l, e, mat, t) in enumerate(((0.60, MUR + 0.02, 0.19, 0.26, "calcaire_taille", BLEU), (0.41, MUR + 0.32, 0.12, 0.12, OS, None), (0.24, MUR + 0.56, 0.13, 0.22, "calcaire_lisse", IVOIRE), (0.07, MUR + 0.84, 0.08, 0.10, "laiton", BRONZE))):
        c = ogive(a, n + 2)
        c = np.vstack([c[:1], [(c[0, 0], SOL + 1.6)], c[1:-1], [(c[-1, 0], SOL + 1.6)], c[-1:]])
        f.matiere(mat, t)
        i0 = len(f.lots)
        if j == 1:
            fin = lisser(np.column_stack([c[:, 0], np.full(len(c), y), c[:, 1]]), cycle(f, 90, 34))
            f.tube(fin, np.stack([l * (1 + 0.16 * np.sin(np.arange(len(fin)) * 1.35)), np.full(len(fin), e)], 1), cycle(f, 7, 5), haut=(0, -1, 0), bouts=False)
            grain(f, i0)
        else:
            f.tube(np.column_stack([c[:, 0], np.full(len(c), y), c[:, 1]]), [(l, e)] * len(c), section=CARRE if f.detail or j == 3 else kit.CHANFREIN, haut=(0, -1, 0), seuil=24, bouts=False)
    # Les gorges entre les archivoltes : une surface sombre qui ferme les jours.
    ext, inte = ogive(VOUSSURE + 0.02, n), ogive(0.0, n)
    f.matiere("calcaire_taille", "#77787C")
    P = np.stack([np.column_stack([ext[:-1, 0], np.full(len(ext) - 1, MUR + 0.10), ext[:-1, 1]]), np.column_stack([ext[1:, 0], np.full(len(ext) - 1, MUR + 0.10), ext[1:, 1]]),
                  np.column_stack([inte[1:, 0], np.full(len(ext) - 1, MUR + 0.95), inte[1:, 1]]), np.column_stack([inte[:-1, 0], np.full(len(ext) - 1, MUR + 0.95), inte[:-1, 1]])], 1)
    m = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) + np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0])
    inv = m[:, 1] > 0
    P[inv], m[inv] = P[inv][:, ::-1], -m[inv]
    f.poser(P, np.repeat(unitaire(m)[:, None], 4, 1), np.tile(np.array([(0, 0), (1.2, 0), (1.2, 1.0), (0, 1.0)]), (len(P), 1, 1)))
    _battants(f, n)


def _battants(f: Forge, n):
    """Bois debout, cadre et pentures de bronze. La spirale court sur les deux feuilles ; huit fils la relient aux huit villes."""
    c = ogive(-0.02, n)
    i0 = len(f.lots)
    f.matiere("bois_sombre", "#EFD9C6")
    f.prisme(ogive(0.06, n), -FOND - 0.02, -FOND, base=FACADE, sans=("bas", "cotes"))      # six centimètres de plus que la baie : le bois passe derrière la pierre, aucun jour autour
    fil_debout(f, i0)
    large = lambda z: float(np.interp(z, c[len(c) // 2:, 1][::-1], c[len(c) // 2:, 0][::-1]))
    haut = lambda x: float(np.interp(abs(x), c[len(c) // 2:, 0], c[len(c) // 2:, 1]))
    y = FOND
    if f.detail == 0:
        f.matiere("bois_sombre", "#6E5748")
        for x in np.linspace(-2.1, 2.1, 13):
            if abs(x) > 0.1:
                f.boite((x, y - 0.004, (SOL + haut(x)) / 2), (0.024, 0.014, haut(x) - SOL - 0.05), 0, sans=("+y", "-z", "+z"))
    f.matiere("laiton", BRONZE)
    for s in (-1, 1):
        # Le montant du milieu, et le cadre de chaque feuille.
        f.boite((s * 0.085, y - 0.05, SOL + H / 2 - 0.06), (0.13, 0.10, H - 0.14), 0.02, sans=("+y",))
    for z, e in ((0.22, 0.34), (1.55, 0.16), (5.85 - 0.45, 0.16)):
        w = large(SOL + z)
        for s in (-1, 1):
            f.boite((s * (w / 2 + 0.07), y - 0.03, SOL + z), (w - 0.16, 0.06, e), 0.015, sans=("+y",))
            if f.detail == 0:
                for x in np.arange(0.34, w - 0.12, 0.36):
                    f.tour([(0.048, 0), (0.036, 0.030), (0, 0.042)], 6, (s * x, y - 0.06, SOL + z), base=FACADE)
    zc, ro = SOL + 3.55, 1.52
    # Le disque sur lequel la spirale est rivée : il s'arrête un peu avant le bord, à droite.
    f.matiere("laiton", "#6E5844")
    f.tour([(ro + 0.20, 0.0), (ro + 0.20, 0.05), (ro + 0.10, 0.075), (ro + 0.02, 0.05), (0, 0.035)], cycle(f, 40, 30), (0, y, zc), base=FACADE, seuil=30)
    volute(f, (0.0, y - 0.13, zc), ro - 0.10, 2.35, 0.165, matiere="laiton", teinte="#D9B783", n=64, debut=205, sens=1)
    # Au fond de l'oreille, une goutte d'ambre : la seule lumière des battants.
    f.matiere("ambre")
    f.tour([(0.15, 0.03), (0.135, 0.10), (0.08, 0.16), (0, 0.18)], cycle(f, 14, 12), (0, y - 0.02, zc), base=FACADE)
    f.prise("Lumiere_Oreille", (0, y - 0.5, zc))
    if f.detail == 0:
        f.matiere("laiton", "#C39C66")
        for k in range(8):
            a = math.radians(90 - 45 * k - 22.5)
            p0, p1 = np.array([math.cos(a), math.sin(a)]) * (ro + 0.22), np.array([math.cos(a), math.sin(a)]) * (ro + 0.58)
            f.tube([(p0[0], y - 0.03, zc + p0[1]), ((p0[0] + p1[0]) / 2 + 0.05, y - 0.045, zc + (p0[1] + p1[1]) / 2), (p1[0], y - 0.03, zc + p1[1])], 0.020, 4, bouts=False)
            # Huit clous d'étoile, un par ville. Celui d'Halmyre manque : il reste son trou.
            if k != 6:
                etoile(f, (p1[0], y - 0.02, zc + p1[1]), 0.155, 8, 0.05)
            else:
                f.tour([(0.045, 0.0), (0.04, 0.004), (0, 0.004)], 8, (p1[0], y - 0.002, zc + p1[1]), base=FACADE)
        for s in (-1, 1):
            f.matiere("laiton", "#D9B783")
            t = np.linspace(0, TAU, 15)
            f.tube(np.column_stack([s * 0.42 + 0.17 * np.cos(t), 0 * t + y - 0.16, SOL + 1.30 + 0.19 * np.sin(t)]), 0.032, 6, bouts=False)
            f.tour([(0.10, 0), (0.10, 0.05), (0.05, 0.10), (0, 0.12)], 8, (s * 0.42, y - 0.05, SOL + 1.50), base=FACADE)
    # Le haut de l'ogive : deux plumes dressées, dos à dos.
    if f.detail == 0:
        for s in (-1, 1):
            with f.repere((s * 0.52, y - 0.01, SOL + 5.62), echelle=(s, 1, 1)):
                from .monuments_salle import _plume
                _plume(f, 0, 0, 0.98, 0.05, penche=-6, matiere="laiton", teinte="#D9B783")


def _rosace(f: Forge):
    """Huit pétales qui tournent. Le deuxième depuis la gauche est muré : on ne l'éclaire plus."""
    z, r = ROSE_Z, ROSE_R
    n = cycle(f, 40, 22, 14, 10)
    a = np.arange(n) / n * TAU
    rond = lambda q: np.stack([q * np.cos(a), z + q * np.sin(a)], 1)
    nn = round(n * (1 + 0.75 * f.detail))
    with f.repere((0, 0, z)):
        f.matiere("calcaire_lisse", IVOIRE)
        f.tour([(r + 0.46, -MUR - 0.10), (r + 0.46, -MUR + 0.10), (r + 0.34, -MUR + 0.20), (r + 0.12, -MUR + 0.14), (r - 0.02, -MUR - 0.15)] if f.detail < 2 else [(r + 0.44, -MUR - 0.1), (r + 0.30, -MUR + 0.16), (r, -MUR - 0.1)], nn, base=FACADE, seuil=30)
        if f.detail < 2:
            f.matiere("calcaire_taille", "#8E8D8C")
            f.tour([(r - 0.02, -MUR - 0.15), (r - 0.10, -MUR - 0.72)][::-1], nn, base=FACADE, sens=-1)
    f.matiere("verre_chaud", "#FFDDAA" if f.detail < 3 else "#D9AF72")
    f.prisme(rond(r if f.detail >= 2 else r - 0.05), MUR * -1 - 0.62 if f.detail < 2 else 0.50, MUR * -1 - 0.61 if f.detail < 2 else 0.52, base=FACADE, sans=("bas", "cotes"))
    f.prise("Lumiere_Rosace", (0, MUR - 0.9, z))
    if f.detail >= 3:
        return
    y = 0.02 if f.detail < 2 else MUR - 0.0
    # Le remplage : huit bras d'os qui spiralent du moyeu à la couronne.
    for k in range(8):
        t = np.linspace(0, 1, cycle(f, 9, 5, 3))
        b = math.radians(45 * k + 12) + 0.95 * t ** 1.3
        q = 0.42 + (r - 0.34) * t
        f.matiere(OS)
        i0 = len(f.lots)
        f.tube(np.column_stack([q * np.cos(b), np.full(len(t), y), z + q * np.sin(b)]), np.stack([0.085 + 0.05 * (2 * t - 1) ** 2, np.full(len(t), 0.15)], 1), cycle(f, 6, 4, 3), haut=(0, -1, 0), bouts=False)
        grain(f, i0)
        if k == 2 and f.detail < 2:
            # Le pétale muré.
            b2 = b + math.radians(45)
            f.matiere("crepi", "#CFC6B4")
            for i in range(len(t) - 1):
                f.polygone([(q[i] * math.cos(b[i]), y - 0.03, z + q[i] * math.sin(b[i])), (q[i + 1] * math.cos(b[i + 1]), y - 0.03, z + q[i + 1] * math.sin(b[i + 1])),
                            (q[i + 1] * math.cos(b2[i + 1]), y - 0.03, z + q[i + 1] * math.sin(b2[i + 1])), (q[i] * math.cos(b2[i]), y - 0.03, z + q[i] * math.sin(b2[i]))])
    with f.repere((0, 0, z)):
        f.matiere("laiton", "#D9B783")
        f.tour([(0.50, -y - 0.10), (0.50, -y + 0.16), (0.40, -y + 0.22), (0.30, -y + 0.16), (0.0, -y + 0.16)], cycle(f, 18, 14, 14), base=FACADE)
        if f.detail < 2:
            anneau(f, (0, y - 0.02, 0), 1.16, 0.045, FACADE, 36, 4, (0.05, -0.03), teinte="#C39C66")
            etoile(f, (0, y - 0.16, 0), 0.40, 8, 0.10)


# ================================================================================================ les os
def cotes_de_la_porte():
    """Les deux grandes côtes croisées, puis les deux fines : celle qui embrasse la rosace, et celle qui s'arrête en crosse."""
    grandes = []
    for s, y, fin in ((-1, -1.15, [(3.55, 12.60), (1.25, 13.72), (-1.20, 14.42), (-3.0, 14.55)]), (1, -0.62, [(3.60, 12.35), (1.55, 13.45), (-0.35, 14.45), (-1.35, 14.86)])):
        p = [(6.92, -0.9), (7.08, 1.0), (7.14, 3.2), (7.08, 5.6), (6.74, 7.9), (5.92, 9.9), (4.92, 11.35)] + fin
        q = [(s * a, y - 0.30 * math.sin(max(0, b) / 13 * math.pi) * (1 if s < 0 else 0.4), b) for a, b in p]
        w = [0.94, 0.76, 0.69, 0.68, 0.66, 0.60, 0.54, 0.46, 0.36, 0.22, 0.04]
        e = [0.80, 0.70, 0.62, 0.58, 0.54, 0.48, 0.42, 0.35, 0.27, 0.17, 0.03]
        grandes.append(Os(q, w, e, 0, cap=(1.0, 0, 0), gorge=0.34, vif=1.15, anneaux=0.05, n=140, stries=0.13,
                          noeuds=((0.30, 0.10, 1.2), (0.52, 0.12, 1.0), (0.66, 0.13, 0.8), (0.78, 0.14, 0.7), (0.88, 0.16, 0.5))))
    t = np.radians([205, 180, 150, 118, 86, 54, 22, -8, -34])
    tour_ = [(2.62 * (1 - 0.018 * k) * math.cos(a), ROSE_Z + 2.62 * (1 - 0.018 * k) * math.sin(a)) for k, a in enumerate(t)]
    p = [(-FINE, 0.2), (-FINE - 0.02, 2.6), (-3.30, 4.9), (-3.00, 6.7), (-2.62, 7.9)] + tour_[1:]
    fine = Os([(a, MUR - 0.24, b) for a, b in p], [0.30, 0.25, 0.23, 0.22, 0.22, 0.22, 0.22, 0.21, 0.20, 0.18, 0.15, 0.11, 0.03], None, 0, cap=(1.0, 0, 0), gorge=0.2, anneaux=0.012, n=120, stries=0.12)
    a = np.linspace(0, 1, 9)
    crosse = [(3.72 - 0.62 * (1 - 0.72 * q) * math.cos(4.6 * q), 8.10 + 0.62 * (1 - 0.72 * q) * math.sin(4.6 * q)) for q in a]
    p = [(FINE, 0.2), (FINE + 0.02, 2.6), (3.30, 4.9), (3.05, 6.9)] + crosse
    courte = Os([(x, MUR - 0.24 - 0.62 * max(0.0, (k - 3) / 9) ** 1.2, b) for k, (x, b) in enumerate(p)], [0.30, 0.25, 0.23, 0.22, 0.21, 0.19, 0.17, 0.15, 0.13, 0.11, 0.09, 0.07, 0.03], None, 0, cap=(1.0, 0, 0), gorge=0.2, anneaux=0.012, n=120, stries=0.12)
    return grandes, fine, courte


def _os(f: Forge):
    grandes, fine, courte = cotes_de_la_porte()
    for o in grandes:
        ossature(f, [o], [cycle(f, (58, 22), (26, 10), (13, 6), (8, 4))], k=0, sol=0.0, teinte="#FFFFFF" if f.detail < 2 else "#EFE8DA")
        for t in (0.245, 0.43):
            collier(f, o, t, 0.20, 0.06, 18, BRONZE)
    if f.detail < 3:
        for o in (fine, courte):
            ossature(f, [o], [cycle(f, (52, 10), (26, 6), (14, 4))], k=0)
        # La crosse porte une lanterne : la seule du portail qu'on allume à la main.
        fanal(f, courte.c[-1] + (0.0, -0.02, -1.30), 0.86, 0.36, "Lumiere_Crosse")
    if f.detail < 2:
        # Des sabots de pierre au pied des grandes, des consoles sous les fines.
        for s, y in ((-1, -1.15), (1, -0.62)):
            f.matiere("calcaire_taille", NUIT)
            q = cercle(1.0, 8, phase=math.pi / 8)
            f.prisme(q * (0.98, 1.05), 0, SOL + 0.34, 0.07, centre=(s * 6.88, y - 0.05, 0), sans=("bas",))
            f.matiere("calcaire_lisse")
            f.boite((s * FINE, MUR - 0.24, SOL + 0.17), (0.74, 0.74, 0.34), 0.05, haut=(0.86, 0.86), sans=("-z",))


# ================================================================================================ le sol, les braseros
def _parvis(f: Forge):
    """Trois marches, un palier creusé sous le troisième trou, deux socles et leurs braseros."""
    f.matiere("calcaire_taille", "#B9C0C6")
    creux = lambda x, y: 0.055 * np.exp(-((x - TROUS[2]) / 0.42) ** 2 - ((y + 1.25) / 0.50) ** 2) + 0.022 * np.exp(-(x / 1.6) ** 2 - ((y + 1.8) / 1.2) ** 2)
    if f.detail >= 2:
        f.polygone([(-7.95, -2.86, SOL), (7.95, -2.86, SOL), (7.95, 0.9, SOL), (-7.95, 0.9, SOL)])
        f.prisme([(-3.95, 0), (-2.86, SOL), (-2.86, 0)], -6.0, 6.0, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), sans=("haut", "bas"))
    else:
        d = 1 + f.detail
        def dessus(u, v):
            x, y = -7.95 + 15.9 * np.asarray(u, float), -2.86 + 3.76 * np.asarray(v, float)
            return x, y, SOL - creux(x, y)
        f.nappe(dessus, cycle(f, 46, 14) * d, cycle(f, 9, 3) * d)
        for k in range(3):
            z = SOL * (3 - k) / 3
            y0 = -2.86 - 0.36 * k
            f.matiere("calcaire_lisse", ("#E7E2D6", "#DDD8CE", "#D2D0CA")[k])
            f.boite((0, y0 - 0.15 + (0.20 if k == 0 else 0.0), z / 2 - 0.004), (12.0, 0.42 if k else 0.60, z), 0.03, fil="x", sans=("-z", "+y"))
    for j, s in enumerate((-1, 1)):
        x, y = s * 6.85, -3.02
        f.matiere("calcaire_taille", BLEU)
        f.boite((x, y, 0.45), (1.72, 1.80, 0.90), 0.05, sans=("-z",))
        if f.detail < 2:
            f.matiere("calcaire_lisse")
            f.boite((x, y, 0.95), (1.88, 1.94, 0.14), 0.04)
        _brasero(f, (x, y, 1.02), j)


def _brasero(f: Forge, p, j):
    """Une coupe de bronze portée par trois griffes, une cage à demi ouverte, l'ambre dedans."""
    with f.repere(p, tour=24 + 60 * j):
        f.prise(f"Feu_{j + 1}", (0, 0, 1.72))
        f.prise(f"Lumiere_Brasero_{j + 1}", (0, 0, 2.05))
        n = cycle(f, 16, 10, 7, 5)
        nn = round(n * (1 + 0.75 * f.detail))
        f.matiere("laiton", BRONZE)
        f.tour([(0.0, 1.10), (0.34, 1.16), (0.62, 1.38), (0.70, 1.60), (0.76, 1.66), (0.70, 1.70), (0.60, 1.62), (0.40, 1.50), (0, 1.46)] if f.detail < 2 else [(0.1, 1.10), (0.74, 1.66), (0, 1.55)], nn, seuil=50)
        f.matiere("ambre")
        if f.detail < 2:
            f.tour([(0.58, 1.60), (0.42, 1.68), (0.0, 1.72)], nn)
            for k in range(cycle(f, 7, 4)):
                a, r = 2.4 * k, 0.10 + 0.045 * k
                h = 0.62 - 0.055 * k
                c, s = math.cos(a) * r, math.sin(a) * r
                f.tube([(c, s, 1.62), (c * 1.25, s * 1.25, 1.62 + h * 0.45), (c * 0.55 + 0.05, s * 0.55, 1.62 + h)], [0.11, 0.095, 0.004], 5)
        else:
            f.tour([(0.52, 1.60), (0.34, 1.95), (0, 2.30)], nn)
        if f.detail >= 3:
            return
        for k in range(3):
            a = TAU * k / 3
            c, s = math.cos(a), math.sin(a)
            pts = [(0.62, 0.0), (0.72, 0.30), (0.50, 0.75), (0.56, 1.22), (0.84, 1.62), (0.74, 2.10), (0.34, 2.62)]
            o = Os([(c * r, s * r, z) for r, z in pts], [0.17, 0.13, 0.10, 0.10, 0.09, 0.07, 0.012], None, 0, cap=(c, s, 0), n=40, stries=0.08)
            ossature(f, [o], [cycle(f, (18, 8), (9, 5), (4, 3))], k=0)
        if f.detail < 2:
            anneau(f, (0, 0, 2.08), 0.78, 0.030, None, 24, 4, teinte=BRONZE)
            anneau(f, (0, 0, 0.42), 0.62, 0.026, None, 20, 4, teinte=BRONZE)
            f.matiere("laiton", BRONZE)
            f.tour([(0.0, 0.50), (0.10, 0.52), (0.07, 0.80), (0.12, 1.02), (0.10, 1.14)], cycle(f, 8, 6))


def _caisse(f: Forge):
    """La caisse de Mirel, sous le deuxième trou : il n'est pas assez grand."""
    if f.detail >= 2:
        return
    with f.repere((TROUS[1] - 0.05, MUR - 0.62, SOL), tour=9):
        f.matiere("bois_sombre", "#E2C9B4")
        f.boite((0, 0, 0.21), (0.62, 0.46, 0.40), 0.0, sans=("-z",))
        f.matiere("bois_sombre")
        for z in (0.07, 0.35):
            for s in (-1, 1):
                f.boite((0, s * 0.24, z), (0.68, 0.035, 0.11), 0.008)
                f.boite((s * 0.32, 0, z), (0.035, 0.50, 0.11), 0.008, fil="y")
        f.boite((0, 0.0, 0.42), (0.68, 0.50, 0.035), 0.010)


def _collisions(f: Forge):
    f.volume_convexe([(x, y, z) for x in (-6.0, 6.0) for y, z in ((-3.98, 0.0), (-2.86, SOL), (1.0, SOL), (1.0, 0.0))])
    f.volume((0, 1.6, 4.2), (6.6, 1.4, 8.4))                  # les battants, fermés
    for s in (-1, 1):
        f.volume((s * 7.0, -1.0, SOL / 2), (2.0, 4.0, SOL))
        f.volume((s * 6.85, -3.02, 0.51), (1.84, 1.90, 1.02))
        f.volume((s * 6.85, -3.02, 2.0), (1.3, 1.3, 2.0))
        f.volume((s * 5.55, 1.70, 3.6), (4.8, 4.6, 7.2))
        f.volume((s * 7.0, -1.15, 3.5), (1.7, 1.5, 7.0))
        f.volume((s * FINE, -0.85, 3.4), (0.60, 0.55, 6.6))
    f.volume_convexe([(x, y, z) for y in (-0.75, 4.0) for x, z in ((-7.3, 7.2), (7.3, 7.2), (-5.2, 11.0), (5.2, 11.0), (-1.6, 13.4), (1.6, 13.4), (-3.2, 8.3), (3.2, 8.3))])


def porte_greffe(d):
    """La porte du Greffe des Serments."""
    f = Forge("SM_AEL_OST_Porte_Greffe", d, graine=608)
    _strates(f)
    _ouverture(f)
    _rosace(f)
    _os(f)
    _parvis(f)
    _caisse(f)
    f.prise("Porte", (0, -1.4, SOL))
    f.prise("Lumiere_Porte", (0, -1.2, 7.2))
    if d == 0:
        _collisions(f)
    if d >= 2:
        for k, x in enumerate(TROUS):
            f.prise(f"Trou_{k + 1}", (x, MUR - 0.10, TROU_Z))
            if d == 2:
                f.matiere("calcaire_taille", "#4A4A4C" if k != 1 else "#FFFFFF")
                f.polygone([(x + 0.24 * math.cos(a), MUR - 0.02, TROU_Z + 0.19 * math.sin(a)) for a in np.arange(6) / 6 * TAU])
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF")}, mousse=0.7, loin=cycle(f, 1.0, 1.0, 0.95, 0.80), lueur=cycle(f, 1.0, 1.0, 0.8, 0.5),
          passage=lambda x, y, z: (z < 1.0) * (y < 0.2) * np.clip((6.6 - np.abs(x)) / 1.6, 0, 1))
    return f
