"""Le mur de la terrasse haute : trois modules de huit mètres, et le pilier qui les termine.

Le mur se lit de bas en haut : la pierre bleue que la ville a posée, l'ivoire maçonné, les lits de carapace que le Titan a posés
lui-même et qu'on a laissés en place, puis des corbeaux, une corniche et un parapet de vagues ajourées.

Chaque module commence, à gauche, par un contrefort qui déborde toutes les moulures. C'est lui qui cache le raccord avec le voisin :
on peut donc aligner A, B et C dans n'importe quel ordre. Le contrefort porte une lampe prise dans la pierre, une tous les huit mètres.

- A, les arcades : trois arcs aveugles ; une queue d'os sur son socle, les horaires de la Ronde, une fenêtre de cave éclairée.
- B, la fontaine sèche : une coquille, une bouche de bronze qui ne dit plus rien, deux racines d'os qui tiennent le bassin.
- C, la plaque : un morceau de carapace entier, fendu puis agrafé de laiton, avec des hublots, une petite porte et du lierre.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, bezier, lineaire, lisser
from ..commun.kit import CARRE, CHANFREIN, FACADE, baie, case, etoile
from .monuments_outils import (BLEU, BRONZE, IVOIRE, NUIT, OS, OS_FIL, Os, anneau, claveaux, collier, coquille, cycle, grande_lanterne, embrasure, finir, grain, ossature, paves, pierres,
                               vagues, volute)

L, H, EP = 8.0, 12.0, 1.6
G, D = -L / 2, L / 2
CF = 1.10                                                     # largeur du contrefort
X0 = G + CF                                                   # la travée commence où finit le contrefort
SOCLE, LIT0, LIT1, CORB, CORN = 1.24, 6.75, 9.00, 10.05, 11.05
PROFIL = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])      # (avance vers -Y, hauteur), extrudé selon X
CLAIR = "#DEDDDA"


# ================================================================================================ ce que les trois modules ont en commun
def _lignes(x):
    """Les cinq lignes des lits de carapace, périodiques sur huit mètres : elles filent d'un module à l'autre derrière les contreforts."""
    a = np.asarray(x, float) * TAU / L
    w = 0.20 * np.sin(a + 0.6)
    return (LIT0 + 1.15 * w + 0.07 * np.sin(2 * a + 2.0), 7.38 + w + 0.06 * np.sin(2 * a + 0.4), 7.94 + 0.9 * w - 0.05 * np.sin(3 * a), 8.52 + 0.8 * w + 0.06 * np.sin(2 * a + 3.0), LIT1 + 0.6 * w + 0.05 * np.sin(3 * a))


def _champ(f: Forge, trous=(), teinte=CLAIR):
    f.matiere("calcaire_taille", teinte)
    f.prisme([(G, 0.0), (D, 0.0), (D, H - 0.05), (G, H - 0.05)], -0.01, 0.0, base=FACADE, trous=trous, sans=("bas", "cotes"))


def _lits(f: Forge, hasard):
    """Les lits du Titan, laissés en place : quatre rangs serrés, chacun à son plan. Une plaque sur six est tombée ; des pierres la remplacent."""
    ligne = lambda k: (lambda x: _lignes(x)[k])
    for k, (y, ep, long, clair) in enumerate(((-0.02, (0.20, 0.30), 2.3, "#FFFFFF"), (0.0, (0.15, 0.25), 1.7, "#EDEFEE"), (-0.01, (0.18, 0.28), 2.1, "#FFFDF8"), (0.0, (0.12, 0.20), 1.6, "#E8EAE8"))):
        x0, bords = X0, [X0, D]
        trou = None
        if f.detail == 0 and k in (1, 2) or f.detail == 0 and hasard.random() < 0.3:
            a = hasard.uniform(X0 + 0.9, D - 2.0)
            trou = (a, a + hasard.uniform(0.7, 1.15))
        morceaux = [(X0, trou[0]), (trou[1], D)] if trou else [(X0, D)]
        for a, b in morceaux:
            coquille(f, hasard, ligne(k), ligne(k + 1), a, b, y, 0.05, ep, clair=clair, long=long)
        if trou:
            m = (trou[0] + trou[1]) / 2
            pierres(f, hasard, trou[0], trou[1], float(ligne(k)(m)) - 0.02, float(ligne(k + 1)(m)) + 0.02, -y + 0.15, 0.55, (BLEU, NUIT, "#E9E2D4"), 0.3, 0.03, 0.022)


def _socle(f: Forge, hasard, trous=()):
    """Deux rangs de pierre bleue et leur tablette. `trous` : intervalles [x0, x1] laissés libres."""
    x, bords = X0, []
    for a, b in sorted(trous):
        bords.append((x, a))
        x = b
    bords.append((x, D))
    for a, b in bords:
        if b - a < 0.15:
            continue
        if f.detail == 0:
            pierres(f, hasard, a, b, 0.0, 0.62, 0.38, 1.35, (NUIT, "#74869C", BLEU), 0.0, 0.03, 0.03)
            pierres(f, hasard, a, b, 0.62, 1.12, 0.28, 1.1, (BLEU, NUIT, "#A9B6C4"), 0.06, 0.03, 0.026)
        else:
            f.matiere("calcaire_taille", "#8596AB")
            f.boite(((a + b) / 2, -0.10, 0.56), (b - a, 0.52, 1.12), sans=("+y", "-z"))
        f.matiere("calcaire_lisse", "#D9D8D2")
        f.boite(((a + b) / 2, -0.12, 1.18), (b - a, 0.46, 0.12), 0.03, sans=("+y",))


def _contrefort(f: Forge, hasard, x, motif=True):
    """Le contrefort : une base, des pierres longues et courtes, une lampe prise dedans, une queue gravée, une console sous la corniche."""
    f.matiere("calcaire_taille", NUIT)
    f.boite((x, -0.30, 0.62), (CF, 0.96, 1.24), 0.04, sans=("+y", "-z"))
    f.matiere("calcaire_lisse", "#D9D8D2")
    f.boite((x, -0.27, 1.31), (CF - 0.06, 0.92, 0.14), 0.035, haut=(0.94, 0.96), sans=("+y", "-z"))
    avant = lambda z: 0.61 - 0.013 * z
    z = 1.38
    for k, h in enumerate((1.02, 1.62, 0.92, 1.16, 1.02, 0.98, 1.02, 0.93) if f.detail == 0 else (1.02, 1.62, 3.10, 2.93)):
        y = avant(z + h / 2) + hasard.uniform(-0.012, 0.012)
        l = 0.98 if k % 2 == 0 or f.detail else 0.84
        t = (NUIT, "#8EA0B6", BLEU, "#C3C8CB", "#DAD6CB", "#F1E8D6", "#E9E0D0", "#FFFFFF")[k] if f.detail == 0 else ("#8596AB", "#8EA0B6", "#C6C9C8", "#F1E8D6")[k]
        if k == 1:
            _lampe_de_pierre(f, x, z, h, y, t)
        else:
            f.matiere("calcaire_taille", t)
            f.boite((x, 0.10 - (y + 0.10) / 2, z + h / 2), (l, y + 0.10, h - 0.012), 0.028, fil="x", sans=("+y",))
            if k == 3 and motif and f.detail == 0:
                volute(f, (x, -y - 0.02, z + h * 0.50), 0.40, 1.55, 0.085, matiere="calcaire_lisse", teinte=IVOIRE, n=17, debut=-60, sens=1 if hasard.random() < 0.5 else -1)
        z += h
    # La console, puis le ressaut de la corniche.
    f.matiere("calcaire_lisse", IVOIRE)
    q = [(-0.10, CORB), (0.46, CORB), (0.50, CORB + 0.16), (0.60, CORB + 0.36), (0.72, CORB + 0.62), (0.74, CORN), (-0.10, CORN)] if f.detail == 0 else [(-0.10, CORB), (0.46, CORB), (0.74, CORN), (-0.10, CORN)]
    f.prisme(q, -0.40, 0.40, 0.03, base=PROFIL, centre=(x, 0, 0))
    f.boite((x, -0.27, CORN + 0.17), (CF - 0.06, 0.92, 0.34), 0.04, sans=("+y",))
    f.boite((x, -0.29, CORN + 0.64), (CF, 1.00, 0.61), 0.06, sans=("+y",))


def _lampe_de_pierre(f: Forge, x, z, h, y, teinte):
    """Un creux dans le contrefort, une vitre de nacre derrière trois barreaux : la lampe que le vent ne souffle pas."""
    f.matiere("calcaire_taille", teinte)
    for s in (-1, 1):
        f.boite((x + s * 0.375, 0.10 - (y + 0.10) / 2, z + h / 2), (0.23, y + 0.10, h - 0.012), 0.024, fil="z", sans=("+y",))
    f.matiere("calcaire_lisse", IVOIRE)
    f.boite((x, 0.08 - (y + 0.14) / 2, z + h - 0.17), (0.66, y + 0.16, 0.30), 0.03, sans=("+y",))
    f.boite((x, 0.08 - (y + 0.14) / 2, z + 0.08), (0.66, y + 0.16, 0.14), 0.03, sans=("+y",))
    f.matiere("verre_chaud")
    a, b = z + 0.14, z + h - 0.30
    f.polygone([(x - 0.27, -y + 0.20, a), (x + 0.27, -y + 0.20, a), (x + 0.27, -y + 0.20, b), (x - 0.27, -y + 0.20, b)])
    f.prise(f"Lumiere_{sum(k.startswith('Lumiere') for k in f.prises):02d}", (x, -y - 0.30, (a + b) / 2))
    if f.detail == 0:
        f.matiere("laiton", BRONZE)
        for s in (-1, 0, 1):
            f.tube([(x + s * 0.13, -y + 0.05, a), (x + s * 0.17, -y - 0.03, (a + b) / 2), (x + s * 0.13, -y + 0.05, b)], 0.014, 4, bouts=False)
        f.boite((x, -y + 0.02, (a + b) / 2), (0.54, 0.02, 0.03), 0)


def _couronne(f: Forge, hasard):
    """Un rang de pierres, les corbeaux, la corniche."""
    if f.detail == 0:
        pierres(f, hasard, X0, D, 9.45, CORB, 0.06, 1.05, (CLAIR, "#EDE3D0", "#DCD6CA", "#C6CDD2"), 0.3, 0.02, 0.02)
    f.matiere("calcaire_lisse", "#EFE7D6")
    n = 8
    q = [(0, 0), (0.42, 0), (0.42, -0.17), (0.31, -0.34), (0.12, -0.60), (0, -0.84)] if f.detail == 0 else [(0, 0), (0.42, 0), (0.40, -0.2), (0, -0.84)]
    for k in range(n):
        f.prisme(q, -0.13, 0.13, base=PROFIL, centre=(X0 + (D - X0) * (k + 0.5) / n, 0, CORN), sans=())
    kit.moulure(f, [(X0 - 0.05, 0, CORN + 0.13), (D, 0, CORN + 0.13)], 0.26, 0.45, "calcaire_lisse", "#E4DCCB")
    f.matiere("calcaire_lisse", "#B9B0A0")
    f.boite(((X0 + D) / 2, -0.17, CORN + 0.37), (D - X0, 0.44, 0.24), 0, sans=("+y", "+z", "-z", "-x", "+x"))
    if f.detail == 0:
        n = 23
        x = X0 + (D - X0) * (np.arange(n) + 0.5) / n
        f.matiere("calcaire_lisse", IVOIRE)
        paves(f, np.column_stack([x, 0 * x - 0.42, 0 * x + CORN + 0.375]), np.tile((0.17, 0.12, 0.21), (n, 1)), None, ("-y", "-z", "-x", "+x"))
    kit.moulure(f, [(X0 - 0.05, 0, CORN + 0.72), (D, 0, CORN + 0.72)], 0.46, 0.62, "calcaire_lisse", IVOIRE)


def vague_de_pierre(f: Forge, x, z, l, h, sens=1, matiere="calcaire_lisse", teinte=IVOIRE):
    """Une vague ajourée : la tige monte du bas à gauche, passe par-dessus et s'enroule. C'est la maille du parapet."""
    r, cx, cz = 0.42 * h, 0.13 * l, 0.545 * h
    a = np.radians(np.linspace(180, 180 - 465, cycle(f, 12, 7)))
    t = np.linspace(0, 1, len(a))
    q = r * (1 - 0.74 * t)
    tige = bezier((-0.56 * l, 0.02 * h, 0), (-0.30 * l, 0.0, 0), (cx - r, cz - 0.42 * h, 0), (cx - r, cz, 0), cycle(f, 5, 3))[:-1, :2]
    p = np.vstack([tige, np.column_stack([cx + q * np.cos(a), cz + q * np.sin(a)])])
    e = np.interp(np.linspace(0, 1, len(p)), (0, 0.25, 0.6, 1), (0.052, 0.046, 0.040, 0.026))
    f.matiere(matiere, teinte)
    f.tube(np.column_stack([x + sens * p[:, 0], 0 * p[:, 0], z + p[:, 1]]), np.stack([0 * e + 0.062, e], 1), section=CARRE, haut=(0, 0, 1), seuil=60)


def _parapet(f: Forge, hasard, manque=None):
    """Un mètre de parapet : socle, vagues ajourées, main courante ; un dé de pierre sur le contrefort. `manque` : la vague réparée au laiton."""
    xc = G + CF / 2
    f.matiere("calcaire_lisse", IVOIRE)
    f.boite((xc, 0.0, H + 0.56), (0.84, 0.60, 1.12), 0.04, sans=("-z",))
    f.boite((xc, 0.0, H + 1.18), (0.98, 0.74, 0.13), 0.035, sans=())
    if f.detail == 0:
        f.tour([(0.20, 0), (0.12, 0.06), (0.10, 0.11), (0.21, 0.24), (0.23, 0.36), (0.15, 0.50), (0.05, 0.56), (0, 0.66)], 9, (xc, 0, H + 1.24))
    f.boite(((X0 + D) / 2, 0.0, H + 0.08), (D - X0 + 0.1, 0.40, 0.16), 0.03, sans=("-z", "-x", "+x"))
    f.tube([(X0 - 0.05, 0, H + 0.905), (D, 0, H + 0.905)], [(0.215, 0.095)] * 2, section=[(-1, -0.7), (-0.75, -1), (0.75, -1), (1, -0.7), (1, 0.45), (0.6, 1), (-0.6, 1), (-1, 0.45)] if f.detail == 0 else CARRE, seuil=50, bouts=False)
    xm = (X0 + D) / 2 + 0.02
    f.boite((xm, 0.0, H + 0.48), (0.30, 0.30, 0.66), 0.025, sans=("-z", "+z"))
    if f.detail == 0:
        etoile(f, (xm, -0.15, H + 0.48), 0.11, 8, 0.03, matiere="calcaire_lisse")
    k = 0
    for a, b in ((X0, xm - 0.15), (xm + 0.15, D)):
        n = 3
        l = (b - a) / n
        for j in range(n):
            rep = k == manque
            vague_de_pierre(f, a + l * (j + 0.5), H + 0.16, l, 0.66, 1, *(("laiton", "#C39C66") if rep else ("calcaire_lisse", ("#FFFFFF", "#F1E9DA", "#E8E2D6")[int(hasard.integers(3))])))
            k += 1


def _bout(f: Forge):
    """La tranche de droite, au cas où le mur s'arrête là : le contrefort du voisin la cache d'ordinaire."""
    f.matiere("calcaire_taille", "#CFC8BA")
    f.polygone([(D, 0, 0), (D, EP, 0), (D, EP, H - 0.05), (D, 0, H - 0.05)])
    f.polygone([(X0, 0.0, H - 0.05), (D, 0.0, H - 0.05), (D, EP, H - 0.05), (X0, EP, H - 0.05)])


def _collisions(f: Forge):
    f.volume((0, EP / 2, H / 2), (L, EP, H))
    f.volume((0, -0.19, 0.62), (L, 0.38, 1.24))
    f.volume((G + CF / 2, -0.39, H / 2), (CF, 0.78, H))
    f.volume((0, 0.0, H + 0.5), (L, 0.46, 1.0))


def _commun(f: Forge, hasard, trous=(), libres=(), manque=None, bas=0.0):
    """Tout ce qui se répète. `trous` : les contours percés dans le champ. `libres` : ce que le socle laisse passer."""
    _champ(f, trous)
    _socle(f, hasard, libres)
    _contrefort(f, hasard, G + CF / 2)
    _lits(f, hasard)
    _couronne(f, hasard)
    _parapet(f, hasard, manque)
    _bout(f)


# ================================================================================================ A, les arcades
ARCS, DEMI, HAUT_ARC = (-1.73, 0.55, 2.83), 0.80, 3.85


def _arcades(f: Forge, hasard):
    n = cycle(f, 10, 6)
    forme = np.array(baie(2 * DEMI, HAUT_ARC, 1.0, n))
    for k, x in enumerate(ARCS):
        c = forme + (x, SOCLE)
        embrasure(f, c, 0.52, "calcaire_taille", "#B9B4A8", 0.85)
        f.matiere("calcaire_lisse", ("#DDD3C0", "#6F8DB4", "#CFC6B6")[k])
        f.prisme(c, -0.53, -0.52, base=FACADE, sans=("bas", "cotes"))
        if f.detail == 0:
            with f.repere((x, 0, SOCLE)):
                claveaux(f, 2 * DEMI, HAUT_ARC, 1.0, 7, 0.34, 0.07, 0.18, dent=0.06)
        else:
            f.matiere("calcaire_taille", BLEU)
            f.prisme(np.array(baie(2 * DEMI + 0.62, HAUT_ARC + 0.31, 1.0, n)) + (x, SOCLE), 0, 0.09, base=FACADE, trous=[c], sans=("bas",))
    # Les colonnettes engagées, entre les arcs.
    for x in ((ARCS[0] + ARCS[1]) / 2, (ARCS[1] + ARCS[2]) / 2):
        f.matiere("calcaire_lisse", IVOIRE)
        f.tour([(0.25, 0), (0.25, 0.12), (0.17, 0.20), (0.155, 0.34), (0.14, 2.52), (0.16, 2.62), (0.13, 2.68), (0.26, 2.98), (0.27, 3.08)] if f.detail == 0 else [(0.25, 0), (0.155, 0.2), (0.14, 2.6), (0.27, 3.08)],
               cycle(f, 7, 9), (x, 0.0, SOCLE), angles=(180, 360), seuil=30)
    if f.detail == 0:
        # La vague s'arrête avant le dernier arc : la place était prise par l'os.
        f.matiere("calcaire_lisse", "#C6BAA4")
        f.boite(((X0 + 2.55) / 2, -0.02, 6.33), (2.55 - X0, 0.08, 0.62), 0.02, sans=("+y",))
        with f.repere((0, -0.06, 0)):
            vagues(f, X0 + 0.12, 1.98, 6.11, 0.44, 0.05, teinte=IVOIRE, pas=0.60)
    # 1. Les horaires de la Ronde.
    x = ARCS[0]
    f.matiere("enseignes")
    f.carton((x, 0.46, SOCLE + 1.75), 1.22, 1.22, case("horaires"))
    f.matiere("laiton", BRONZE)
    q = 0.65
    f.tube([(x - q, 0.45, SOCLE + 1.75 - q), (x + q, 0.45, SOCLE + 1.75 - q), (x + q, 0.45, SOCLE + 1.75 + q), (x - q, 0.45, SOCLE + 1.75 + q), (x - q, 0.45, SOCLE + 1.75 - q)], [(0.05, 0.045)] * 5, section=CARRE, haut=(0, -1, 0), bouts=False)
    if f.detail == 0:
        anneau(f, (x, 0.47, SOCLE + 2.98), 0.30, 0.03, FACADE, 14, 4, teinte="#C39C66")
        etoile(f, (x, 0.47, SOCLE + 2.98), 0.26, 8, 0.06)
    # 2. La queue d'os, sur son socle, une goutte d'ambre au centre.
    x = ARCS[1]
    f.matiere("calcaire_lisse", "#E9E2D4")
    f.boite((x, 0.18, SOCLE + 0.30), (0.92, 0.62, 0.60), 0.04, haut=(0.86, 0.86), sans=("-z", "+y"))
    f.boite((x, 0.17, SOCLE + 0.65), (0.94, 0.66, 0.11), 0.03, sans=("+y",))
    volute(f, (x, 0.12, SOCLE + 1.62), 0.66, 1.55, 0.17, n=24, debut=-78, sens=1)
    i0 = len(f.lots)
    f.matiere(OS)
    f.tube([(x - 0.30, 0.14, SOCLE + 0.68), (x - 0.12, 0.13, SOCLE + 0.86), (x + 0.14, 0.12, SOCLE + 0.97)], [0.24, 0.19, 0.17], cycle(f, 7, 5), bouts=False)
    grain(f, i0, OS_FIL * 0.8, anneaux=True)
    f.matiere("ambre")
    f.tour([(0, -0.13), (0.11, -0.06), (0.13, 0.02), (0.07, 0.12), (0, 0.19)], cycle(f, 8, 8), (x, 0.08, SOCLE + 1.62))
    f.prise("Lumiere_Niche", (x, -0.15, SOCLE + 1.62))
    # 3. La cave est habitée : une fenêtre à barreaux, chaude.
    x = ARCS[2]
    c = np.array(baie(1.16, 2.55, 1.0, n)) + (x, SOCLE + 0.55)
    f.matiere("verre_chaud", "#FFE2B8")
    f.prisme(c, -0.505, -0.50, base=FACADE, sans=("bas", "cotes"))
    f.matiere("calcaire_taille", BLEU)
    f.prisme(np.array(baie(1.44, 2.72, 1.0, n)) + (x, SOCLE + 0.52), -0.52, -0.40, 0.0, base=FACADE, trous=[c], sans=("bas",))
    f.prise("Lumiere_Cave", (x, -0.2, SOCLE + 1.8))
    if f.detail == 0:
        f.matiere("laiton", "#6E5844")
        for s in (-0.36, -0.12, 0.12, 0.36):
            f.boite((x + s, 0.44, SOCLE + 0.55 + (2.53 - 0.36 * abs(s) / 0.36 * 0.5) / 2), (0.035, 0.035, 2.50 - 0.5 * (abs(s) / 0.36) ** 2 * 0.6), 0, sans=("+y", "+z", "-z"))
        for z in (0.95, 1.75, 2.45):
            f.boite((x, 0.43, SOCLE + z), (1.16, 0.03, 0.045), 0, sans=("+y", "-x", "+x"))
        f.matiere("calcaire_lisse", IVOIRE)
        f.boite((x, 0.30, SOCLE + 0.49), (1.55, 0.42, 0.11), 0.025, sans=("+y",))
    # Un banc devant le socle.
    f.matiere("calcaire_lisse", "#E9E2D4")
    f.boite((-0.55, -0.56, 0.45), (3.60, 0.46, 0.10), 0.028, sans=("+y",))
    f.matiere("calcaire_taille", NUIT)
    for s in (-2.05, -0.55, 0.95) if f.detail == 0 else ():
        f.boite((s, -0.55, 0.20), (0.30, 0.36, 0.40), 0, haut=(1.0, 1.0), sans=("+y", "-z", "+z"))
    # Une racine d'os descend des lits jusqu'au socle.
    o = Os([(3.78, -0.02, 7.9), (3.88, -0.14, 6.9), (3.70, -0.20, 5.4), (3.80, -0.17, 3.7), (3.66, -0.22, 2.0), (3.72, -0.36, 0.9), (3.60, -0.52, -0.05)], [0.26, 0.20, 0.155, 0.13, 0.125, 0.15, 0.20], None, 0, cap=(1, 0, 0), n=70, stries=0.12, gorge=0.2)
    ossature(f, [o], [cycle(f, (22, 8), (9, 5))], k=0, sol=0.0)


# ================================================================================================ B, la fontaine sèche
FX, FR, FN = 0.62, 1.42, 4.15                                  # axe, demi-largeur et naissance de la coquille


def _bouche_de_bronze(f: Forge, w, galbe):
    """Une bouche entrouverte, fondue d'une pièce : le bord meurt dans la pierre, la lèvre roule, le creux est noir. `galbe` suit le mur."""
    def forme(u, v):
        t = -TAU * u
        c, s = np.cos(t), np.sin(t)
        haut = s >= 0
        # Le bord des lèvres : un arc à deux bosses en haut, une coupe pleine en bas.
        dehors = np.where(haut, 0.47 * np.abs(s) ** 1.32 * (1 - 0.20 * np.exp(-(c / 0.17) ** 2)), -0.52 * np.abs(s) ** 1.20)
        dedans = np.where(haut, 0.17 * np.abs(s) ** 1.5 * (1 - 0.10 * np.exp(-(c / 0.2) ** 2)), -0.19 * np.abs(s) ** 1.4)
        # Du fond du creux au bord : part du chemin entre les deux contours, et avance hors du mur.
        q = np.interp(v, (0, 0.22, 0.40, 0.60, 0.80, 1), (-1.0, 0.0, 0.18, 0.46, 0.80, 1.0))
        y = np.interp(v, (0, 0.22, 0.40, 0.60, 0.80, 1), (0.26, 0.62, 0.92, 1.0, 0.70, -0.14))
        plein = 0.45 + 0.55 * np.abs(s) ** 0.7                      # les commissures sont minces
        x = w * c * np.where(q < 0, 0.86 * (1 + 0.5 * q), 0.86 + 0.14 * q)
        z = w * np.where(q < 0, dedans * (1 + q), dedans + (dehors - dedans) * np.maximum(q, 0))
        return x, galbe(x) - 0.150 * y * np.where((y > 0) & (v > 0.1), plein, 1), z
    def teinte(u, v):
        k = np.interp(v, (0, 0.18, 0.32, 0.50, 1), (0.0, 0.03, 0.42, 1.0, 0.80))[..., None]
        use = np.exp(-((v - 0.56) / 0.13) ** 2)[..., None]                     # l'arête, frottée par les mains, est restée blonde
        return lineaire("#15181A") * (1 - k) + (lineaire("#E9F2EC") * (1 - use) + lineaire("#D9A566") * use) * k
    f.matiere("cuivre_patine")
    f.nappe(forme, cycle(f, 32, 14) * (1 + f.detail), cycle(f, 7, 4) * (1 + f.detail), teinte=teinte)


def _fontaine(f: Forge, hasard):
    prof = 0.86
    n = cycle(f, 12, 8)
    a = np.linspace(0, math.pi, n + 1)
    # Le tambour de la niche, demi-ellipse, puis la coquille à sept côtes qui rayonnent du fond.
    f.matiere("calcaire_lisse")
    # Des siècles d'eau ont laissé leur trace sous la bouche : la teinte coule, s'élargit, verdit.
    def trace(u, v):
        x, z = np.cos(math.pi * (1 - u)) * FR, 0.7 + (FN - 0.7) * v
        t = np.clip((3.0 - z) / 2.3, 0, 1)
        k = np.where(z < 3.0, np.exp(-(x / (0.24 + 0.42 * t)) ** 2) * (0.80 + 0.20 * np.sin(x * 23 + 2 * z)), 0)
        bas = np.clip((1.35 - z) / 0.6, 0, 1)
        k = np.clip(np.maximum(k, 0.8 * bas), 0, 1)[..., None]
        return lineaire("#E6DECF") * (1 - k) + lineaire("#5F7560") * k
    f.nappe(lambda u, v: (FX + FR * np.cos(math.pi * (1 - u)), prof * np.sin(math.pi * (1 - u)), 0.7 + (FN + 0.03 - 0.7) * v), cycle(f, 24, 12) * (1 + f.detail), cycle(f, 8, 3) * (1 + f.detail), teinte=trace)
    cotes = 7
    lobe = lambda phi: np.abs(np.sin(cotes * phi))
    def onde(phi):
        """Le creux des côtes, éteint aux deux naissances : la coquille y retrouve le galbe du tambour, sans jour ni marche."""
        t = np.clip(np.sin(phi) / 0.24, 0, 1)
        return 1 - (1 - lobe(phi) ** 0.8) * t * t * (3 - 2 * t)
    # Elle descend de quatre centimètres derrière le tambour, un doigt plus loin que lui.
    tour_ = lambda u: math.pi / 2 + (math.pi + 0.06) * (0.5 - u)
    def coquille(u, v):
        phi, psi = tour_(u), v * math.pi / 2
        s = np.sin(psi)
        creux = 1 - 0.13 * (1 - onde(phi)) * s ** 0.6 * (1 - s ** 8) + s ** 10 * (0.045 + 0.055 * lobe(phi) ** 0.7)
        return FX + 1.012 * FR * np.cos(phi) * s * creux, prof * np.cos(psi) * (0.2 + 0.8 * creux) + 0.02, FN + 1.012 * FR * np.sin(phi) * s * creux
    f.matiere("calcaire_lisse")
    teinte = lambda u, v: lineaire("#FFFFFF") * (0.42 + 0.58 * onde(tour_(u)) * (0.45 + 0.55 * v))[..., None]
    f.nappe(coquille, cycle(f, 42, 21) * (1 + f.detail), cycle(f, 5, 3) * (1 + f.detail), teinte=teinte)
    # Le bourrelet : sept festons, puis les piédroits.
    phi = np.linspace(0, math.pi, cycle(f, 43, 22))
    fest = 1.045 + 0.055 * lobe(phi) ** 0.7
    arc_ = np.column_stack([FX + FR * fest * np.cos(phi), np.full(len(phi), -0.07), FN + FR * fest * np.sin(phi)])
    f.matiere("calcaire_lisse", IVOIRE)
    f.tube(np.vstack([[(FX + FR * 1.045, -0.07, 0.9)], arc_, [(FX - FR * 1.045, -0.07, 0.9)]]), [(0.10, 0.15)] * (len(phi) + 2), section=CARRE if f.detail else [(-1, -1), (1, -1), (1, 0.4), (0.4, 1), (-0.4, 1), (-1, 0.4)], haut=(0, -1, 0), seuil=40, bouts=False)
    # Le fond du trou dans le mur : la face avant du champ est percée au même contour, aucun jour ne reste.
    # La bouche de bronze, et ce qu'elle a laissé couler pendant des siècles.
    with f.repere((FX, prof, 3.05)):
        _bouche_de_bronze(f, 0.56, lambda x: prof * (np.sqrt(1 - (x / FR) ** 2) - 1))
    # La vasque haute, en coquille, puis le grand bassin, godronné.
    f.matiere("calcaire_lisse", "#EDE6D8")
    f.tour([(0.05, 1.52), (0.20, 1.66), (0.52, 1.86), (0.64, 2.02), (0.60, 2.06), (0.42, 1.94), (0, 1.90)], cycle(f, 14, 14), (FX, 0.22, 0), seuil=40)
    f.tour([(0.17, 0.6), (0.12, 1.0), (0.15, 1.45), (0.10, 1.56)], cycle(f, 8, 8), (FX, 0.22, 0))
    m = cycle(f, 28, 16)
    m2 = m * (1 + 0.75 * f.detail)
    with f.repere((FX, 0.02, 0), echelle=(1, 0.415, 1)):
        f.matiere("calcaire_taille", BLEU)
        f.tour([(1.66, 0.0), (1.70, 0.10), (1.60, 0.20)], round(m2), angles=(180, 360), seuil=30)
        f.matiere("calcaire_lisse", "#E4DED2")
        f.tour([(1.60, 0.20), (1.76, 0.34), (1.86, 0.55), (1.84, 0.72), (1.92, 0.78), (1.92, 0.90), (1.80, 0.94), (1.66, 0.90), (1.58, 0.62)], round(m2), angles=(180, 360), seuil=36)
        f.matiere("calcaire_lisse", "#8E9A86")
        f.tour([(1.62, 0.62), (0, 0.60)], round(m2), angles=(180, 360))
    f.polygone([(FX - FR, 0.02, 0.61), (FX + FR, 0.02, 0.61), (FX + FR * 0.7, prof * 0.75, 0.61), (FX, prof, 0.61), (FX - FR * 0.7, prof * 0.75, 0.61)])
    # Plus d'eau : des feuilles, une fougère, de la mousse qui pend du bord.
    for k, (nom, x, y, l, h) in enumerate((("fougere", FX - 0.95, -0.20, 0.72, 0.74), ("herbe_a", FX + 0.98, -0.12, 0.62, 0.55), ("fougere", FX + 0.55, 0.42, 0.55, 0.60), ("fleur_blanche", FX - 0.35, -0.42, 0.42, 0.40), ("herbe_b", FX - 0.62, 0.30, 0.5, 0.52))):
        if f.detail == 0 or k < 2:
            kit.touffe(f, nom, (x, y, 0.58), l, h, 2)
    f.matiere("feuillage")
    if f.detail == 0:
        for x, l in ((FX - 1.1, 0.5), (FX + 0.35, 0.62), (FX + 1.25, 0.42)):
            y = 0.02 - 0.415 * math.sqrt(max(0.0, 1.95 ** 2 - (x - FX) ** 2)) - 0.012
            f.carton((x, max(y, -0.795), 0.92 - l / 2), l, l, case("mousse_pend"))
        f.carton((FX, 0.22 - 0.655, 2.02 - 0.24), 0.62, 0.48, case("mousse_pend"))
        for k in range(7):
            b = hasard.uniform(0, TAU)
            f.carton((FX + hasard.uniform(-1.1, 1.1), hasard.uniform(-0.45, 0.3), 0.63), 0.34, 0.34, case(("erable_a", "erable_b", "feuille_b")[k % 3]), base=_a_plat(b))
    # Deux racines d'os sortent des lits, longent la coquille et tiennent le bassin comme des doigts.
    droite = Os([(2.78, -0.02, 8.2), (2.92, -0.24, 7.2), (2.72, -0.30, 6.0), (2.52, -0.27, 4.9), (2.56, -0.24, 3.6), (2.66, -0.30, 2.3), (2.62, -0.52, 1.15), (2.38, -0.70, 0.55), (2.05, -0.72, 0.08)],
                [0.42, 0.34, 0.27, 0.22, 0.19, 0.18, 0.17, 0.13, 0.06], None, 0, cap=(1, 0, 0), n=90, stries=0.14, gorge=0.22, noeuds=((0.18, 0.16, 0.5), (0.55, 0.12, 0.4)))
    gauche = Os([(-2.10, 0.0, 8.0), (-2.02, -0.22, 6.9), (-1.62, -0.27, 5.9), (-1.28, -0.24, 4.7), (-1.34, -0.22, 3.2), (-1.42, -0.28, 2.0), (-1.38, -0.50, 1.10), (-1.10, -0.70, 0.62), (-0.78, -0.74, 0.30)],
                [0.36, 0.28, 0.24, 0.20, 0.17, 0.155, 0.15, 0.11, 0.05], None, 0, cap=(1, 0, 0), n=90, stries=0.14, gorge=0.22, noeuds=((0.25, 0.14, 0.5), (0.62, 0.12, 0.4)))
    fourche = Os([(2.66, -0.26, 6.1), (3.10, -0.27, 5.0), (3.36, -0.22, 3.6), (3.28, -0.24, 2.2), (3.42, -0.40, 1.15), (3.36, -0.58, 0.0)], [0.20, 0.165, 0.13, 0.12, 0.13, 0.17], None, 0, cap=(1, 0, 0), n=70, stries=0.12, gorge=0.2)
    ossature(f, [droite, fourche, gauche], [cycle(f, (30, 9), (12, 5)), cycle(f, (18, 7), (7, 5)), cycle(f, (28, 9), (11, 5))], k=0.22, sol=0.0)


def _a_plat(b):
    """Une carte couchée, tournée de `b` : elle regarde le ciel. La carte de l'atlas regarde -Y : on couche -Y vers +Z."""
    c, s = math.cos(b), math.sin(b)
    return np.array([[c, 0, -s], [s, 0, c], [0, -1.0, 0]])


# ================================================================================================ C, la plaque
PX, PZ = 0.95, 4.10                                            # le coeur de la plaque


def _tour_plaque(t):
    """Le bord de la plaque, en rayon : un hexagone mou, plus large que haut."""
    return 2.70 + 0.17 * np.cos(6 * t + 0.5) + 0.28 * np.cos(2 * t) - 0.16 * np.sin(3 * t + 0.8)


def _creux_plaque(q, t):
    """De combien la plaque avance, à la fraction q du bord, dans la direction t."""
    q = np.clip(q, 0, 1)
    dome = 0.52 * (1 - q ** 5) * (0.72 + 0.28 * (1 - q ** 1.5))
    s = (q * 5.0 + 0.22 * np.sin(2 * t) + 0.12 * np.sin(3 * t + 1)) % 1              # les saisons : pente douce, puis un ressaut
    return dome + 0.060 * np.where(s < 0.82, s / 0.82, (1 - s) / 0.18) * np.clip(q * 4, 0, 1) * (1 - q ** 8)


def _plaque(f: Forge, hasard):
    n, m = cycle(f, 36, 16), cycle(f, 16, 5)
    def peau(u, v):
        t = TAU * (1 - u)
        q = np.asarray(v, float)
        r = _tour_plaque(t) * q
        return PX + r * np.cos(t), 0.03 - _creux_plaque(q, t), PZ + r * np.sin(t)
    f.matiere(OS, "#FFF6E6")
    i0 = len(f.lots)
    f.nappe(peau, n * (1 + f.detail), m * (1 + f.detail), uv_m=(5.0, 2.6))
    grain(f, i0, OS_FIL * 0.42)
    # Une fente la traverse ; la ville l'a agrafée au laiton, et la sève y affleure encore.
    q = np.array([(-2.05, 0.95), (-1.35, 0.55), (-0.75, 0.72), (-0.10, 0.18), (0.62, 0.30), (1.20, -0.25), (1.75, -0.35)])
    fente = lisser(np.column_stack([q, 0 * q[:, 0]]), cycle(f, 22, 9))[:, :2]
    def dessus(x, z, e):
        t, r = np.arctan2(z, x), np.hypot(x, z)
        return np.stack([PX + x, 0.03 - _creux_plaque(r / _tour_plaque(t), t) - e, PZ + z], -1)
    f.matiere("ambre", "#C98A4A")
    f.tube(dessus(fente[:, 0], fente[:, 1], 0.004), np.stack([0.045 * np.sin(np.linspace(0.15, math.pi - 0.15, len(fente))) + 0.006, np.full(len(fente), 0.022)], 1), 4, haut=(0, -1, 0), bouts=False)
    if f.detail == 0:
        f.matiere("laiton", "#D9B783")
        for k in (3, 7, 11, 15, 18):
            c, d = fente[k], fente[k + 1] - fente[k - 1]
            nn = np.array([-d[1], d[0]]) / np.hypot(*d)
            l = 0.24
            pts = [c - nn * l, c - nn * l * 0.5, c + nn * l * 0.5, c + nn * l]
            f.tube(np.array([dessus(p[0], p[1], e) for p, e in zip(pts, (0.0, 0.045, 0.045, 0.0))]), [(0.040, 0.018)] * 4, section=CARRE, haut=(0, -1, 0))
    # Trois hublots : quelqu'un habite derrière.
    for k, (x, z, r) in enumerate(((1.12, 0.92, 0.50), (0.18, 1.42, 0.27), (-1.10, -0.85, 0.38))):
        p = dessus(np.array(x), np.array(z), 0.0)
        y = float(p[1]) - 0.02
        nn = cycle(f, 14, 9)
        a = np.arange(nn) / nn * TAU
        f.matiere("verre_chaud")
        f.polygone([(p[0] + r * math.cos(t), y - 0.03, p[2] + r * math.sin(t)) for t in a])
        f.matiere("laiton", BRONZE)
        f.tour([(r + 0.13, -0.14), (r + 0.13, 0.05), (r + 0.06, 0.10), (r - 0.02, 0.07), (r - 0.03, 0.03)] if f.detail == 0 else [(r + 0.12, -0.1), (r + 0.10, 0.09), (r - 0.02, 0.05)], round(nn * (1 + 0.75 * f.detail)), (p[0], y, p[2]), base=FACADE, seuil=40)
        if f.detail == 0:
            for b in (0.3 + k, 0.3 + k + math.pi / 2):
                f.boite((p[0], y - 0.05, p[2]), (2 * r, 0.03, 0.035), 0, base=np.array([[math.cos(b), 0, -math.sin(b)], [0, 1.0, 0], [math.sin(b), 0, math.cos(b)]]), sans=("+y", "-x", "+x"))
        f.prise(f"Lumiere_Hublot_{k + 1}", (p[0], y - 0.4, p[2]))


def _porte_basse(f: Forge, x=-1.95):
    """La petite porte du pied de mur, par où passent les balayeurs."""
    n = cycle(f, 7, 4)
    c = np.array(baie(0.96, 2.12, 0.9, n)) + (x, 0.10)
    f.matiere("bois_sombre", "#E7CDB8")
    i0 = len(f.lots)
    f.prisme(c, 0.10, 0.12, base=FACADE, sans=("bas", "cotes"))
    for i in range(i0, len(f.lots)):
        p, nn, uv, col, m = f.lots[i]
        f.lots[i] = (p, nn, uv[..., ::-1], col, m)
    f.matiere("calcaire_lisse", IVOIRE)
    f.prisme(np.array(baie(1.44, 2.38, 0.9, n)) + (x, 0.0), -0.05, 0.36, 0.03, base=FACADE, trous=[c], sans=("bas",))
    f.boite((x, -0.44, 0.05), (1.30, 0.62, 0.10), 0.02, sans=("-z",))
    if f.detail == 0:
        f.matiere("laiton", BRONZE)
        for z in (0.55, 1.55):
            f.boite((x - 0.05, -0.135, z), (0.80, 0.02, 0.07), 0, sans=("+y",))
        anneau(f, (x + 0.30, -0.15, 1.10), 0.075, 0.014, FACADE, 9, 4, teinte="#D9B783")


def _lierre(f: Forge, hasard):
    """Le lierre tombe du parapet et prend l'angle de droite. Il laisse la plaque à peu près tranquille."""
    f.matiere("feuillage")
    bord = lambda x: np.interp(x, (1.2, 2.0, 2.8, 3.4, 4.0), (10.6, 9.6, 7.6, 4.2, 2.6))
    pas = cycle(f, 0.46, 0.95)
    c = cycle(f, 0.78, 1.45)
    for x in np.arange(1.35, 3.95, pas):
        for z in np.arange(float(bord(x)) + hasard.uniform(-0.5, 0.5), 12.1 + (0.5 if hasard.random() < 0.35 else 0), pas):
            if hasard.random() < 0.20:
                continue
            xx, zz = x + hasard.uniform(-0.12, 0.12), z + hasard.uniform(-0.12, 0.12)
            y = -0.64 if zz > CORN + 0.1 else -0.50 if zz > CORN - 0.4 else -0.34 if zz > 6.7 else -0.10
            r = float(np.hypot(xx - PX, zz - PZ))
            q = r / float(_tour_plaque(np.arctan2(zz - PZ, xx - PX)))
            if q < 1:
                y = min(y, 0.03 - float(_creux_plaque(q, 0)) - 0.05)
            souple = 1.0 if y > -0.45 else 0.4                 # devant la corniche, les feuilles se plaquent
            a, b = souple * hasard.uniform(-0.45, 0.45), souple * hasard.uniform(-0.35, 0.15)
            f._teinte = np.ones(3) * hasard.uniform(0.72, 1.05)
            cx, sx, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
            r = hasard.uniform(0, TAU)                         # chaque carte tourne dans son plan : le carré de l'atlas ne se lit plus
            base = np.array([[cx, -sx, 0], [sx, cx, 0], [0, 0, 1.0]]) @ np.array([[1.0, 0, 0], [0, cb, -sb], [0, sb, cb]]) @ np.array([[math.cos(r), 0, math.sin(r)], [0, 1.0, 0], [-math.sin(r), 0, math.cos(r)]])
            marge = c * 0.46 * (abs(math.cos(r)) + abs(math.sin(r)))        # il s'arrête au bord du module : le suivant commence là
            avant = c / 2 * (abs(base[1, 0]) + abs(base[1, 2])) - 0.79     # aucune feuille ne sort des 0,80 m permis
            f.carton((min(xx, D + hasard.uniform(-0.10, 0.10) - marge), max(-0.66, avant, y - hasard.uniform(0, 0.08)), zz), c, c, case("lierre"), base=base)
    if f.detail == 0:
        for x, l in ((1.05, 1.1), (1.62, 1.7), (2.4, 1.3), (3.2, 1.5)):
            f._teinte = np.ones(3)
            f.carton((x, -0.66, H + 0.10 - l / 2), 1.0, l, case("liane_a" if l < 1.6 else "liane_b"))


# ================================================================================================ de loin
def _mur_loin(f: Forge, genre):
    """Le même mur en quelques faces : le socle, le champ, les lits, la corniche, le parapet, et l'ombre des grandes pièces."""
    loin = f.detail >= 3
    f.matiere("calcaire_lisse", "#8C9AAA")
    f.boite(((X0 + D) / 2, -0.06, SOCLE / 2), (D - X0, 0.60, SOCLE), sans=("+y", "-z"))
    f.matiere("calcaire_lisse", "#DDD3BE")
    f.polygone([(G, 0, SOCLE), (D, 0, SOCLE), (D, 0, CORN), (G, 0, CORN)])      # il passe derrière le contrefort, plus étroit que son pied
    # Les lits : la lèvre claire, le haut dans l'ombre du suivant. La teinte des sommets dessine ce que les festons ne dessinent plus.
    n = cycle(f, 1, 1, 4, 2)
    x = np.linspace(X0, D, n + 1)
    lignes = _lignes(x)
    clair, sombre, noir = (lineaire(c) for c in ("#D9CFBB", "#8F8572", "#5E574B"))
    for bas, haut in zip(lignes[:-1], lignes[1:]) if not loin else ((lignes[0], lignes[4]),):
        f.matiere("calcaire_lisse")
        for k in range(n):
            p = np.array([(x[k], -0.17, bas[k]), (x[k + 1], -0.17, bas[k + 1]), (x[k + 1], -0.05, haut[k + 1]), (x[k], -0.05, haut[k])])
            m = np.cross(p[1] - p[0], p[3] - p[0])
            f.poser(p, np.tile(m / np.linalg.norm(m), (4, 1)), p[:, [0, 2]], teinte=np.array([clair, clair, sombre, sombre])[None] if not loin else lineaire("#B3A995"))
            if not loin:
                f.poser(np.array([(x[k], 0.02, bas[k]), (x[k + 1], 0.02, bas[k + 1]), p[1], p[0]]), np.tile((0, 0, -1.0), (4, 1)), p[:, :2], teinte=noir)
    f.matiere("calcaire_lisse", "#A9A191")
    f.boite(((X0 + D) / 2, -0.14, CORN - 0.30), (D - X0, 0.40, 0.60), sans=("+y", "+z"))
    f.matiere("calcaire_lisse", "#EDE5D3")
    f.boite(((X0 + D) / 2, -0.24, CORN + 0.475), (D - X0, 0.72, 0.95), sans=("+y",))
    # Le contrefort, sa lampe, le dé.
    xc = G + CF / 2
    f.matiere("calcaire_lisse", "#A3AAAD")
    f.boite((xc, -0.24, 0.62), (CF, 1.08, 1.24), sans=("+y", "-z"))
    f.boite((xc, -0.20, (SOCLE + CORN) / 2), (0.94, 0.72, CORN - SOCLE), sans=("+y", "+z", "-z"))
    f.matiere("calcaire_lisse", "#EDE5D3")
    f.boite((xc, -0.29, CORN + 0.475), (CF, 1.00, 0.95), sans=("+y",))
    f.matiere("verre_chaud")
    f.polygone([(xc - 0.27, -0.575, 2.54), (xc + 0.27, -0.575, 2.54), (xc + 0.27, -0.575, 3.72), (xc - 0.27, -0.575, 3.72)])
    if loin:
        f.matiere("calcaire_lisse", "#C6BEAF")
        f.boite((0, 0, H + 0.5), (L, 0.30, 1.0), sans=("-z", "-x", "+x"))
    else:
        f.matiere("calcaire_lisse", "#DAD2C2")
        f.boite((xc, 0, H + 0.62), (0.90, 0.66, 1.24), sans=("-z",))
        f.boite((0, 0, H + 0.08), (L, 0.40, 0.16), sans=("-z", "-x", "+x"))
        f.boite((0, 0, H + 0.905), (L, 0.42, 0.19), sans=("-x", "+x"))
        f.boite(((X0 + D) / 2, 0, H + 0.48), (0.30, 0.30, 0.66), sans=("-z", "+z"))
        l = (D - X0) / 6
        f.matiere("calcaire_lisse", "#C6BEAF")
        for k in range(6):                                    # les vagues : la tige et la crête, à jour
            c = X0 + l * (k + 0.5)
            f.tube([(c - 0.55, 0, H + 0.17), (c - 0.16, 0, H + 0.48), (c + 0.14, 0, H + 0.80), (c + 0.36, 0, H + 0.50), (c + 0.10, 0, H + 0.36)], 0.055, 3, bouts=False)
    f.matiere("calcaire_lisse", "#B9B1A2")
    f.polygone([(D, -0.3, 0), (D, EP, 0), (D, EP, H), (D, -0.3, H)])
    # La grande pièce.
    rond = lambda x, z, r, n, y, e=1.0: f.polygone([(x + r * math.cos(t), y, z + r * e * math.sin(t)) for t in np.arange(n) / n * TAU])
    nn = 5 if not loin else 3
    if genre == "A":
        for x, t in zip(ARCS, ("#8F877A", "#61748F", "#8F877A")):
            if not loin:
                f.matiere("calcaire_lisse", "#98A5B3")
                f.prisme(np.array(baie(2 * DEMI + 0.6, HAUT_ARC + 0.3, 1.0, nn)) + (x, SOCLE), 0, 0.06, base=FACADE, sans=("bas", "cotes"))
            f.matiere("calcaire_lisse", t)
            f.prisme(np.array(baie(2 * DEMI, HAUT_ARC, 1.0, nn)) + (x, SOCLE), 0, 0.09, base=FACADE, sans=("bas", "cotes"))
        f.matiere("verre_chaud", "#C9A878")
        f.prisme(np.array(baie(1.0, 2.4, 1.0, 3)) + (ARCS[2], SOCLE + 0.6), 0, 0.12, base=FACADE, sans=("bas", "cotes"))
        if not loin:
            f.matiere("calcaire_lisse", "#EDE5D3")
            rond(ARCS[1], SOCLE + 1.6, 0.66, 7, -0.12)
    elif genre == "B":
        f.matiere("calcaire_lisse", "#F1EADB")
        f.prisme(np.array(baie(2 * FR + 0.5, FN + FR + 0.2 - 0.8, 1.0, nn + 2)) + (FX, 0.8), 0, 0.10, base=FACADE, sans=("bas", "cotes"))
        f.matiere("calcaire_lisse", "#A49D90")
        f.prisme(np.array(baie(2 * FR, FN + FR - 0.8, 1.0, nn + 2)) + (FX, 0.8), 0, 0.13, base=FACADE, sans=("bas", "cotes"))
        f.matiere("calcaire_lisse", "#CFC8BA")
        with f.repere((FX, 0.0, 0), echelle=(1, 0.41, 1)):
            f.tour([(1.65, 0), (1.92, 0.92), (0.2, 0.75)], cycle(f, 1, 1, 14, 14), angles=(180, 360))
        for a, b, e in (((2.9, -0.2, 8.0), (2.5, -0.3, 0.6), 0.26), ((-1.9, -0.2, 7.9), (-1.3, -0.3, 0.6), 0.22)):
            f.matiere("calcaire_lisse", "#D9CFBC")
            f.tube([a, ((a[0] + b[0]) / 2 - 0.1, -0.28, 4.6), b], [e * 1.3, e, e * 0.7], 4, bouts=False)
    else:
        n2 = cycle(f, 1, 1, 12, 7)
        t = np.arange(n2) / n2 * TAU
        r = _tour_plaque(t)
        q = np.column_stack([PX + r * np.cos(t), 0 * t - 0.01, PZ + r * np.sin(t)])
        f.matiere("calcaire_lisse", "#D8CDB7")
        c = np.array((PX, -0.44, PZ))
        for k in range(n2):
            f.polygone([c, q[k], q[(k + 1) % n2]])
        f.matiere("verre_chaud")
        for x, z, r in ((1.12, 0.92, 0.52), (0.18, 1.42, 0.30), (-1.10, -0.85, 0.40)):
            rond(PX + x, PZ + z, r, 6 if not loin else 4, -0.46)
        f.matiere("calcaire_lisse", "#436B5E")
        bas = [(1.1, 11.2), (1.5, 10.3), (1.95, 10.6), (2.2, 9.0), (2.65, 8.3), (3.0, 6.7), (3.35, 5.9), (3.5, 4.2), (3.95, 3.1)] if not loin else [(1.2, 10.9), (2.4, 8.8), (3.95, 3.3)]
        haut = [12.45, 12.2, 12.6, 12.3, 12.15, 12.5, 12.2, 12.4, 12.1] if not loin else [12.3, 12.4, 12.2]
        for (xa, za), (xb, zb), ha, hb in zip(bas[:-1], bas[1:], haut[:-1], haut[1:]):
            f.polygone([(xa, -0.63, za), (xb, -0.63, zb), (xb, -0.63, hb), (xa, -0.63, ha)])


# ================================================================================================ les quatre pièces
def mur(d, genre):
    """Un module de mur : "A" les arcades, "B" la fontaine sèche, "C" la plaque."""
    f = Forge(f"SM_AEL_OST_Mur_Terrasse_{genre}", d, graine=ord(genre))
    hasard = np.random.default_rng(1200 + ord(genre))
    if d >= 2:
        _mur_loin(f, genre)
        f.prise("Lumiere_00", (G + CF / 2, -0.9, 3.1))
    elif genre == "A":
        n = cycle(f, 10, 6)
        _commun(f, hasard, [np.array(baie(2 * DEMI, HAUT_ARC, 1.0, n)) + (x, SOCLE) for x in ARCS])
        _arcades(f, hasard)
    elif genre == "B":
        n = cycle(f, 24, 12)
        a = np.linspace(0, math.pi, n + 1)
        # Les côtés droits au ras du tambour, l'arc un peu plus large, derrière les festons : aucun jour ne passe.
        r = FR * np.where((a > 0.01) & (a < math.pi - 0.01), 1.03, 1.0)
        trou = np.vstack([[(FX - FR, SOCLE - 0.09), (FX + FR, SOCLE - 0.09)], np.column_stack([FX + r * np.cos(a), FN + r * np.sin(a)])])
        _commun(f, hasard, [trou], [(FX - 1.62, FX + 1.62)], manque=4)
        _fontaine(f, hasard)
    else:
        _commun(f, hasard, (), [(-2.67, -1.23)], manque=1)
        _plaque(f, hasard)
        _porte_basse(f)
        _lierre(f, hasard)
    if d == 0:
        _collisions(f)
        if genre == "B":
            f.volume_convexe([(FX + 1.92 * math.cos(t), 0.02 + 0.80 * math.sin(t), z) for t in np.linspace(math.pi, TAU, 7) for z in (0.0, 0.94)])
        if genre == "A":
            f.volume((-0.55, -0.56, 0.25), (3.60, 0.46, 0.50))
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF")}, mousse=0.8 if d < 2 else 0.5, humide=2.4, loin=cycle(f, 1.0, 1.0, 0.93, 0.87))
    return f


# ================================================================================================ le pilier d'angle
APO = 0.95                                                     # du centre à une face du fût, qui est octogonal


def _os_du_pilier():
    """L'os sort du sol à un coin, fait un tour et quart autour du fût, traverse la corniche, et se recourbe au-dessus de la lanterne."""
    t = np.linspace(0, 1, 15)
    a = np.radians(-128 + 415 * t)
    q = 1.04 + 0.16 * np.exp(-t * 9) - 0.02 * t
    p = [(r * math.cos(b), r * math.sin(b), -0.3 + 12.6 * u ** 0.94) for r, b, u in zip(q, a, t)]
    b = a[-1]
    c, s = math.cos(b), math.sin(b)
    crosse = [(0.96, 13.6), (1.02, 14.9), (0.90, 16.1), (0.46, 16.92), (-0.12, 16.98), (-0.42, 16.52), (-0.24, 16.12), (0.02, 16.20)]
    p += [(r * c, r * s, z) for r, z in crosse]
    w = np.concatenate([np.interp(t, (0, 0.10, 0.5, 1), (0.34, 0.20, 0.185, 0.18)), [0.175, 0.165, 0.150, 0.130, 0.110, 0.090, 0.070, 0.030]])
    return Os(p, w, w * 0.92, 0, cap=(c, s, 0), n=220, stries=0.12, gorge=0.10, noeuds=((0.30, 0.12, 0.5), (0.58, 0.12, 0.5), (0.80, 0.14, 0.4)))


def angle(d):
    """Le pilier d'angle : un fût à huit pans, un os qui s'y enroule et finit en crosse, une grande lanterne pendue à la crosse."""
    f = Forge("SM_AEL_OST_Mur_Terrasse_Angle", d, graine=9)
    hasard = np.random.default_rng(1309)
    cote = lambda z, ha, l, m, t, bis=0.05, sans=("-z",): (f.matiere(m, t), f.boite((0, 0, z + ha / 2), (l, l, ha), bis, sans=sans))
    cote(0, 1.24, 2.40, "calcaire_taille", NUIT)
    cote(1.24, 0.14, 2.30, "calcaire_lisse", "#D9D8D2", 0.04)
    r8 = lambda q: q / math.cos(math.pi / 8)
    fut = lambda z0, z1, q0, q1, m, t: (f.matiere(m, t), f.tour([(r8(q0), z0), (r8(q1), z1)], round(8 * (1 + 0.75 * f.detail)), facettes=True, phase=math.pi / 8))      # huit pans à tous les niveaux
    if d >= 2:
        fut(1.38, 6.75, APO + 0.02, APO, "calcaire_lisse", "#C9D1D4")
        fut(6.75, 9.0, APO + 0.16, APO + 0.04, "calcaire_lisse", "#B3A995")
        fut(9.0, CORN, APO, APO, "calcaire_lisse", "#DDD3BE")
    else:
        # Des assises, une par une : bleues en bas, ivoire en haut, un pan sur trois d'une autre pierre.
        # Aucune n'avance autant que sa voisine : un noyau sombre, six centimètres en retrait, ferme le fond des joints.
        fut(1.36, 6.76, APO - 0.06, APO - 0.06, "calcaire_taille", "#77787C")
        z = 1.38
        haut = (0.78, 0.60, 0.72, 0.66, 0.80, 0.62, 0.70, 0.49)
        for k, h in enumerate(haut):
            u = k / max(1, len(haut) - 1)
            f.matiere("calcaire_taille")
            e = hasard.uniform(-0.012, 0.012)
            i0 = len(f.lots)
            b = 0.03 if d == 0 else 0.0
            q = [(r8(APO + e - b), z), (r8(APO + e), z + b), (r8(APO + e), z + h - b), (r8(APO + e - b), z + h)] if b else [(r8(APO + e), z), (r8(APO + e), z + h)]
            f.tour(q, 8 if d == 0 else 14, facettes=True, phase=math.pi / 8)
            for i in range(i0, len(f.lots)):
                p, nn, uv, c, m = f.lots[i]
                pan = np.floor((np.arctan2(p[:, :, 1].mean(1), p[:, :, 0].mean(1)) / (TAU / 8)) + 0.5).astype(int) % 8
                tt = np.array([lineaire("#FFFFFF" if hasard.random() < 0.12 + 0.7 * u else (BLEU, NUIT, "#B4C0CE")[int(hasard.integers(3))]) * hasard.uniform(0.86, 1.0) for _ in range(8)])
                c = c.copy()
                c[..., :3] = tt[pan][:, None]
                f.lots[i] = (p, nn, uv + pan[:, None, None] * 0.37 + k * 0.21, c, m)
            z += h
        # Les lits du Titan passent aussi dans le pilier : quatre anneaux de plaques, à la même hauteur que dans le mur, sur un noyau sombre.
        fut(6.70, 9.05, APO - 0.03, APO - 0.03, "calcaire_lisse", "#8F8572")
        for k in range(4):
            for j in range(8):
                with f.repere((0, 0, 0), tour=45 * j + (22.5 if k % 2 else 0)):
                    w = APO * math.tan(math.pi / 8) * (1.08 if k % 2 == 0 else 1.0)
                    x = np.linspace(-w, w, 3)
                    m0, m1 = (float(np.interp(k + q, range(5), (6.75, 7.38, 7.94, 8.52, 9.0))) + hasard.uniform(-0.03, 0.03) for q in (0, 1))
                    if hasard.random() < 0.10 and d == 0:
                        pierres(f, hasard, -w, w, m0, m1, 0.10 + APO, 0.8, (BLEU, NUIT), 0.2, 0.02, 0.02, fond=-APO + 0.1)
                    else:
                        coquille(f, hasard, lambda x, m0=m0: 0 * x + m0, lambda x, m1=m1: 0 * x + m1, -w, w, -APO if k % 2 == 0 else -r8(APO) * 0.985, 0.05, (0.07, 0.13), (0.36, 0.44), ("#FFFFFF", "#EDEFEE")[k % 2], long=3.0)
        fut(9.0, 9.45, APO, APO, "calcaire_taille", CLAIR)
        fut(9.45, CORB, APO + 0.06, APO + 0.06, "calcaire_taille", "#EDE3D0")
        fut(CORB, CORN, APO, APO, "calcaire_taille", CLAIR)
        f.matiere("calcaire_lisse", "#EFE7D6")
        for j in range(8):
            with f.repere((0, 0, 0), tour=45 * j):
                f.prisme([(APO - 0.04, 0), (APO + 0.24, 0), (APO + 0.24, -0.16), (APO + 0.14, -0.36), (APO - 0.04, -0.78)], -0.12, 0.12, base=PROFIL, centre=(0, 0, CORN))
    # La corniche : les mêmes moulures que le mur, au carré.
    cote(CORN, 0.26, 2.32, "calcaire_lisse", "#E4DCCB", 0.05, ())
    cote(CORN + 0.26, 0.24, 2.20, "calcaire_lisse", "#B9B0A0", 0, ("-z", "+z"))
    cote(CORN + 0.49, 0.46, 2.50, "calcaire_lisse", IVOIRE, 0.07, ())
    cote(H - 0.02, 1.06, 1.42, "calcaire_lisse", "#F1E9DA", 0.05)
    cote(H + 1.02, 0.15, 1.60, "calcaire_lisse", IVOIRE, 0.045, ())
    if d == 0:
        for j in range(4):
            with f.repere((0, 0, 0), tour=90 * j):
                volute(f, (0, -0.72, H + 0.50), 0.32, 1.5, 0.06, matiere="calcaire_lisse", teinte=IVOIRE, n=14, debut=-60, sens=1 if j % 2 else -1)
                n = 7
                x = -1.05 + 2.10 * (np.arange(n) + 0.5) / n
                f.matiere("calcaire_lisse", IVOIRE)
                paves(f, np.column_stack([x, 0 * x - 1.13, 0 * x + CORN + 0.375]), np.tile((0.17, 0.12, 0.21), (n, 1)), None, ("-y", "-z", "-x", "+x"))
    # L'os, son collier, et la lanterne pendue à la crosse.
    o = _os_du_pilier()
    if d < 2:                                                  # deux racines courent au pied du socle
        racines = [Os(p, r, np.multiply(r, 0.8), 0, cap=(0, 0, 1.0), n=60, stries=0.10) for p, r in (
            ([(-0.58, -1.02, 0.30), (-0.20, -1.20, 0.10), (0.28, -1.26, 0.075), (0.72, -1.25, 0.03), (1.02, -1.27, -0.05)], (0.16, 0.13, 0.095, 0.065, 0.030)),
            ([(-0.66, -1.00, 0.34), (-1.02, -1.10, 0.13), (-1.21, -0.84, 0.09), (-1.25, -0.36, 0.06), (-1.23, 0.16, -0.05)], (0.16, 0.13, 0.095, 0.065, 0.030)))]
        ossature(f, [o, *racines], [cycle(f, (104, 10), (44, 6)), *[cycle(f, (12, 7), (6, 4))] * 2], k=0.20, sol=0.0)
    else:
        ossature(f, [o], [cycle(f, 0, 0, (24, 4), (np.concatenate([np.linspace(0, 0.82, 8), np.linspace(0.82, 1, 8)[1:]]), 4))], k=0, sol=0.0)
    for t in (0.18, 0.66):
        collier(f, o, t, 0.16, 0.035, 10, BRONZE)
    grande_lanterne(f, (0, 0, 13.60), 1.95, "Lumiere_Angle")
    f.matiere("laiton", BRONZE)
    if d < 2:
        f.tube([(0, 0, 13.60 + 1.95 * 1.0), (0, 0, 16.14)], 0.028, 4, bouts=False)
    if d == 0:
        anneau(f, (0, 0, 15.72), 0.10, 0.022, FACADE, 10, 4, teinte="#C39C66")
        f.volume((0, 0, H / 2 + 0.55), (2.40, 2.40, H + 1.10))
        f.volume((0, 0, 14.6), (1.5, 1.5, 3.0))
    finir(f, mousse=0.8 if d < 2 else 0.5, humide=2.4, lueur=cycle(f, 1.0, 0.85, 0.50, 0.50))
    return f
