"""Ce qui borde le passage du quai : échoppes sous coque retournée et arches du Levant."""
from __future__ import annotations

import math

import numpy as np

from .. import drape
from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import AO, NEUF, VENT, Maille, courbe, joint, masques, nettoie, unit
from ..ornements import repere
from ..pieces import feu, galbe, nervure_section, rect, rond
from .amarrage import glene
from .garniture import bol, etoffes, vaisselle
from .marche import ardoise_etal, balance, suit, velum_lourd
from .navire import Coque, virure
from .peche import bac_de_poissons, bulot, caissette, coquille, eparpille, lit_de_sel, poisson
from .signes import enseigne
from .stockage import caisse, jarre, pelle_sel, sac, tas_sel
from .travail import flotteurs

METIERS = {
    "drapier": (["Etoffe:garance1", "Etoffe:ivoire1"], "brut", "voilier"),
    "saline": (["Etoffe:indigo1", "Etoffe:ivoire1"], "brut", None),
    "potier": (["Etoffe:ivoire1", "Etoffe:ivoire1", "Etoffe:indigo1"], "indigo", "potier"),
    "cordier": (["Etoffe:indigo1", "Etoffe:indigo1", "Etoffe:ivoire1"], "brut", "cordier"),
}


def toit_coque(A, L=5.56, B=2.86, H=1.20, faite=4.34, y0=1.30):
    """Une vieille gabare retournée sert de toit : bordé à clin, membrures vues d'en bas, quille en faîtage."""
    C = Coque(L, B, H, virures=8, rondeur=3.6)
    r = []
    for cote in (-1, 1):
        for k in range(C.virures):
            r.append(virure(A, C, k, cote, "indigo" if k == C.virures - 1 else "brut", ep=0.026, n=29).teinte(A.u(0.02, 0.40)))
    s = np.linspace(-0.95, 0.95, 13)
    r.append(A.prisme(rect(0.085, 0.135), C.point(s, 0.0) * [1, 0, 1] - [0, 0, 0.036], "equarri", None, 0.012, haut=(0, 0, 1)))
    for x in (-0.70, -0.24, 0.24, 0.70):                                                           # semelles de cuivre clouées sur la quille
        q = float(C.quille(x)) - 0.036
        r.append(A.ruban([(x * L / 2, -0.052, q + 0.050), (x * L / 2, -0.050, q - 0.074), (x * L / 2, 0.050, q - 0.074), (x * L / 2, 0.052, q + 0.050)], None, 0.060, 0.004, "Metal:feuillard_c1"))
        r += [A.clou((x * L / 2 + d, c * 0.0545, q + 0.020), (0, c, 0), 0.0085, "c", segments=6) for d in (-0.016, 0.016) for c in (-1, 1)]
    for sg in (-1, 1):                                                                            # étrave et étambot, roulés comme une vague
        b, x = float(C.bord(sg * 1.0)), sg * L / 2
        e = courbe([(0.90 * x, 0, float(C.quille(0.90)) - 0.045), (0.965 * x, 0, 0.34), (0.995 * x, 0, 0.85), (1.002 * x, 0, b + 0.05)], 0.12)
        r.append(A.prisme(nervure_section(0.100, 0.140), e, "equarri", None, 0.009, haut=(sg, 0, 0)))
        r.append(A.crosse(e[-1], e[-1] - e[-2], (sg, 0, 0), 0.115, 0.100, 0.115, 1.25, fin=0.42))
        for g in (0.30, 0.55, 0.80):                                                              # ferrures de l'étrave
            p = e[int(g * (len(e) - 1))]
            r += [A.clou(p + [sg * 0.074, c * 0.022, 0], (sg, 0, 0), 0.0100, "c", segments=6) for c in (-1, 1)]
    s = np.sin(np.linspace(-1, 1, 29) * math.pi / 2) * 0.985
    for cote in (-1, 1):                                                                          # plat-bord et liston
        r.append(A.prisme(rect(0.085, 0.040), C.point(s, 1.0) * [1, cote, 1] + [0, 0, 0.014], "equarri", None, 0.007, haut=(0, 0, 1), teinte=0.6))
        r.append(A.prisme(rect(0.036, 0.046), (C.point(s, 0.960) + C.normale(s, np.full(29, 0.960)) * 0.030) * [1, cote, 1], "equarri", None, 0.006, haut=(0, 0, 1), teinte=0.2))
    memb = (-0.84, -0.56, -0.28, 0.0, 0.28, 0.56, 0.84)
    for x in memb:
        g = np.linspace(-1, 1, 15)
        p = np.array([C.point(x, abs(a)) * [1, np.sign(a) or 1, 1] for a in g])
        n = np.array([C.normale(np.array(x), np.array(max(abs(a), 0.02))) * [1, np.sign(a) or 1, 1] for a in g])
        r.append(A.prisme(rect(0.060, 0.050), p - n * 0.020, "equarri", None, 0.006, haut=(0, 0, 1), bouts=(False, False)))
        for cote in (-1, 1):                                                                      # deux clous de cuivre par virure et par membrure
            for k in range(1, C.virures):
                q = (k + 0.17) / C.virures
                o, m = C.point(x, q) * [1, cote, 1], C.normale(np.array(x), np.array(q)) * [1, cote, 1]
                for d in (-0.015, 0.015):
                    r.append(A.clou(o + m * 0.0465 + [d, 0, 0], m, 0.0095, "c", segments=6))
    # une pièce de cuivre clouée sur une vieille avarie, et une fente recollée à la sève
    S, G = np.meshgrid(np.linspace(-0.44, -0.31, 6), np.linspace(0.47, 0.62, 5), indexing="ij")
    P = C.point(S, G) + C.normale(S, G) * 0.054
    r.append(A.nappe(P[:, ::-1], ["Metal:tole_c1"], np.linspace(0, 0.36, 6)))
    for i, j in [(i, j) for i in range(6) for j in range(5) if i in (0, 5) or j in (0, 4)]:
        n = C.normale(np.array(S[i, j]), np.array(G[i, j]))
        r.append(A.clou(P[i, j] * [0.995, 1, 1] + 0.001 * n, n, 0.0085, "c", segments=6))
    q = [(0.30, 0.535), (0.335, 0.545), (0.37, 0.533), (0.415, 0.549), (0.455, 0.540), (0.50, 0.552)]
    r.append(A.seve([C.point(a, b) + C.normale(np.array(a), np.array(b)) * 0.0335 for a, b in q], 0.0135, normale=C.normale(np.array(0.4), np.array(0.54)), goutte=0.62))
    m = joint(r).rx(180)
    dz = faite - float(m.v[:, 2].max())
    m = m.deplace(0, y0, dz)
    monde = lambda p: np.asarray(p, float) * [1, -1, -1] + [0, y0, dz]
    r = [m]
    for x in (-0.53, 0.53):                                                                        # la gabare est amarrée à sa charpente, comme au temps où la ville marchait
        g = np.concatenate([np.linspace(-1, -0.12, 10), np.linspace(0.12, 1, 10)])
        p = np.array([C.point(x, abs(a)) * [1, np.sign(a), 1] + C.normale(np.array(x), np.array(max(abs(a), 0.02))) * [1, np.sign(a), 1] * (0.058 if abs(a) < 0.97 else 0.066) for a in g])
        z = np.array([[x * L / 2, 0, float(C.quille(x)) - 0.036 - 0.0675 - 0.017]])
        p = np.concatenate([p[:10], z + [0, -0.062, 0.014], z + [0, 0.062, 0.014], p[10:]])
        r.append(A.corde(monde(p), 0.0165, "Etoffe:corde2", 7, pas=0.10))
    # les feuilles des érables du quai se prennent dans les clins
    for _ in range(26):
        a, b, c = A.u(-0.85, 0.85), A.u(0.10, 0.62), A.choix(-1, -1, 1)
        n = C.normale(np.array(a), np.array(b)) * [1, c, 1]
        r.append(feuille(A, monde(C.point(a, b) * [1, c, 1] + n * 0.040), n * [1, -1, -1]))
    return joint(r), C, monde


def feuille(A, o, n, l=None):
    """Une feuille d'érable tombée là, un peu recroquevillée."""
    l = A.u(0.060, 0.095) if l is None else l
    n = unit(np.asarray(n, float) + A.r.normal(0, 0.10, 3))
    t = unit(np.cross(n, [math.cos(k := A.u(0, 6.28)), math.sin(k), 0.3]))
    b = np.cross(n, t)
    z = A.choix("feuille1", "feuille2", "feuille3", "feuille4", "feuille5")
    pl, zo, _ = A.zone(f"Vivant:{z}")
    q = zo.h / zo.l * l
    x, y = np.meshgrid([-0.5, 0.0, 0.5], [-0.5, 0.0, 0.5], indexing="ij")
    P = np.asarray(o, float) + l * x[..., None] * t + q * y[..., None] * b + (0.10 * l * (np.abs(x) * 2) ** 2 + 0.06 * l * np.abs(y))[..., None] * n + 0.004 * n
    return A.nappe(P, [f"Vivant:{z}"], np.array([0, 0.5, 1.0]) * zo.l, teinte=A.u(0.2, 0.9))


def rayon(A, L, y, z, prof=0.30):
    """Étagère à rebord : le sol marche, rien ne doit glisser."""
    r = [A.planche(L, prof, 0.026, "brut", pas=0.7).deplace(0, y, z)]
    r.append(A.poutre((-L / 2, y - prof / 2 - 0.004, z + 0.022), (L / 2, y - prof / 2 - 0.004, z + 0.022), 0.052, 0.016, "ivoire", 0.003, haut=(0, -1, 0), pas=0.8))
    for x in np.linspace(-L / 2 + 0.08, L / 2 - 0.08, 5):
        r.append(A.nervure(0, 0.030, 0.036, 0.024, 0.028, [(x, y + prof / 2 - 0.02, z - 0.20), (x, y + 0.03, z - 0.085), (x, y - prof / 2 + 0.05, z - 0.016)], "equarri", 0.14, c=0.003))
    return joint(r)


def pan_pendu(A, x, y, z, l, h, zone, galon=True, n=9, frange=True):
    """Étoffe pendue à une barre : plis qui s'ouvrent vers le bas, galon et franges."""
    nl = 11
    t = np.linspace(0, 1, nl)
    c = np.linspace(-0.5, 0.5, 4 * n + 1)
    ph = A.r.uniform(0, 6.28, 3)
    f = lambda q: 0.030 * np.sin(2 * math.pi * 4.0 * c + ph[0] + 0.5 * np.sin(5 * c + ph[1])) * (0.35 + 0.65 * q)
    P = np.zeros((nl, len(c), 3))
    for i, q in enumerate(t):
        P[i] = np.column_stack([x + c * l * (0.90 + 0.08 * q), y + f(q) + 0.012 * q * math.sin(ph[2]), np.full(len(c), z - q * h) + 0.006 * np.sin(9 * c + ph[1]) * q])
    k = max(1, round(l / 0.36))
    r = [A.tenture(P, [zone] * k, h, vent=np.repeat((0.55 * t ** 1.4)[:, None], len(c), 1), teinte=0.55)]
    if galon:
        i = 9
        r.append(A.nappe(np.stack([P[i] - [0, 0.0035, 0], P[i + 1] - [0, 0.0035, 0]], 0) * 1.0, ["Etoffe:broderie1"], np.array([0.0, 1.0]) * 0 + np.array([0.0, h / 10]), vent=np.repeat(np.array([[0.48], [0.55]]), len(c), 1)) if False else A.bande_brodee(P[9] - [0, 0.004, 0], (0, -1, 0), 0.030).masque(VENT, 0.48))
    if frange:
        r.append(A.frange(P[-1, 0], P[-1, -1], 0.040, 2 * n, 0.0014, noue=False).masque(VENT, 0.55))
    return joint(r)


def lampe_cardan(A, o, h=0.34, R=0.102, chaine=0.24, tourne=0.0):
    """Lanterne montée sur deux anneaux croisés : droite même quand la ville penche."""
    o = np.asarray(o, float)
    r = [A.crochet(0.09, 0.0058).deplace(*o), A.chaine([o - [0, 0, 0.060], o - [0, 0, 0.060 + chaine]], 0.052, 0.0045, "Metal:jonc_c1", 5, 3)]
    c = o - [0, 0, 0.060 + chaine + 0.052]
    r.append(A.anneau(0.052, 0.0050, segments=20, cotes=6).rx(90).deplace(*c))
    r.append(A.anneau(0.043, 0.0044, segments=18, cotes=6).rx(90).rz(90).deplace(*c))
    q = c - [0, 0, 0.040]
    r.append(A.lanterne(h, R).rz(tourne).deplace(*q))
    return joint(r), feu(q - [0, 0, 0.60 * h], 0.8, 6.5)


@objet("echoppe", "Échoppe sous coque", "marché", "Boutique du passage : comptoir garni, rayons, auvent de toile. Remplace les anciennes salines du quai.",
       ("toit fait d'une vieille gabare retournée, quille au ciel, encore marquée de sa ligne de peinture", "lanternes montées sur cardan et rayons à rebord : la ville a marché huit cents ans", "auvent cousu lé par lé, posé sur trois barres, plombé d'écailles de cuivre"),
       ("coque retournée sur des côtes, gardée : silhouette lisible de loin", "cabane à toit de planches, écartée : c'était l'ancienne"), ("drapier", "saline", "potier", "cordier"), 610000, 0.30,
       recit="Oréa marchait : tout est calé, sanglé, bordé ; depuis l'arrêt, une cale traîne à côté de sa jarre")
def echoppe(A, v):
    A.finesse = 0.35 if v == "cordier" else 0.5
    zones, peinture, signe = METIERS[v]
    L, zc = 4.90, 0.955
    r, feux = [], []
    toit, C, coque_ = toit_coque(A)
    r.append(toit)
    montants = []
    # charpente : quatre côtes devant, trois derrière, sur des dés de pierre
    xs = (-2.36, -0.80, 0.80, 2.36)
    for x in xs:
        ch = [(x, 0.105, 0.08), (x, 0.085, 0.95), (1.004 * x, 0.060, 1.95), (1.010 * x, 0.085, 2.96)]
        sec = A.coupe(ch, 0.112, 0.130, 0.086, 0.098)
        r += [A.bloc(0.27, 0.29, 0.17, 0.014).deplace(x, 0.105, -0.06), A.nervure(0, 0.112, 0.130, 0.086, 0.098, ch, "equarri", 0.36, c=0.008)]
        montants.append(r[-1])
        r.append(A.ceinture(sec(0.20) * 1.0, 0.190, 0.100, "Metal:tole_c1", 0.005, rivets=(1, 2)))
        r.append(A.bandeau_montant(sec(0.27), 0.268, "Metal:frise_c2", 0.028, 0.006))
        r.append(A.ligature(montants[-1], (1.008 * x, 0.076, 2.52), r=0.0110, n=4, bout=0.16, limite=0.11))
    for x in (-2.36, 0.0, 2.36):
        r += [A.bloc(0.27, 0.27, 0.15, 0.014).deplace(x, 2.48, -0.06), A.nervure(0, 0.110, 0.120, 0.090, 0.098, [(x, 2.48, 0.07), (x, 2.50, 1.4), (x, 2.50, 2.92)], "equarri", 0.6, c=0.008)]
    avant = A.poutre((-2.70, 0.085, 2.905), (2.93, 0.085, 2.905), 0.085, 0.120, "equarri", 0.008, pas=0.7)
    r.append(avant)
    for x in (-0.53 * C.L / 2, 0.53 * C.L / 2):
        for y, m in ((0.085, avant),):
            r.append(A.ligature(m, (x + 0.02, y, 2.905), (1, 0, 0), r=0.0165, n=4, zone="Etoffe:corde2", cotes=7, bout=0.13, limite=0.10))
            o = coque_(C.point(np.array(x / (C.L / 2)), np.array(1.0)) * [1, 1, 1]) if False else np.array([x, 1.30 - float(C.largeur(np.array(x / (C.L / 2)))) - 0.066, 0.0])
            r.append(A.corde([(x, o[1] + 0.004, 3.20), (x + 0.004, o[1] - 0.004, 3.10), (x + 0.010, 0.030, 2.995)], 0.0165, "Etoffe:corde2", 7, bouts=False))
    r.append(A.poutre((-2.60, 2.50, 2.905), (2.60, 2.50, 2.905), 0.085, 0.120, "equarri", 0.008, pas=0.9))
    for x in (-2.36, 2.36):
        r.append(A.poutre((x, 0.10, 2.80), (x, 2.50, 2.80), 0.075, 0.095, "equarri", 0.007, pas=0.9))
    # sol, murs de planches, rayons
    r.append(A.panneau(5.0, 2.52, 0.030, "brut", 0.19, 0.005, 0.02, pas=1.0, ebreche=0).deplace(0, 1.30, 0.075))
    r.append(A.poutre((-2.50, 0.04, 0.030), (2.50, 0.04, 0.030), 0.080, 0.070, "equarri", 0.006, pas=0.9))
    n = 26
    for i in range(n):
        x = -2.44 + 4.88 * (i + 0.5) / n
        r.append(A.planche(2.42 + A.u(-0.03, 0.05), 4.88 / n - 0.006, 0.022, "brut", dessous=False, pas=0.8, ebreche=0).ry(90).rz(-90).deplace(x, 2.425, 1.30))
    for s in (-1, 1):
        for k in range(6):
            r.append(A.planche(2.34, 0.176, 0.024, "indigo" if k == 5 else "brut", pas=0.6).rx(90).rz(90).deplace(s * (2.455 + 0.006 * (k % 2)), 1.29, 0.190 + 0.180 * k))
        r.append(A.poutre((s * 2.46, 0.12, 1.205), (s * 2.46, 2.46, 1.205), 0.070, 0.045, "equarri", 0.005, pas=0.8))
    for z in (0.62, 1.14, 1.68):
        r.append(rayon(A, 4.72, 2.225, z))
    # comptoir : dessus usé, nez, rebord ; devanture peinte, frise, médaillon, équerres de cuivre
    r.append(A.panneau(L, 0.70, 0.044, "brut", 0.176, 0.003, 0.010, pas=0.42).deplace(0, -0.325, zc - 0.022))
    r.append(A.poutre((-L / 2 - 0.01, -0.690, zc - 0.026), (L / 2 + 0.01, -0.690, zc - 0.026), 0.078, 0.034, "equarri", 0.007, haut=(0, -1, 0), pas=0.6))
    r.append(A.poutre((-L / 2 + 0.02, -0.684, zc + 0.018), (L / 2 - 0.02, -0.684, zc + 0.018), 0.026, 0.026, "ivoire", 0.004, pas=0.6))
    n = 25
    for i in range(n):
        x = -L / 2 + 0.05 + (L - 0.10) * (i + 0.5) / n
        r.append(A.planche(0.700 + A.u(-0.008, 0.008), (L - 0.10) / n - 0.006, 0.020, peinture, dessous=False, pas=0.35).ry(90).rz(-90).deplace(x, -0.612, 0.470))
    r.append(A.poutre((-L / 2, -0.628, 0.075), (L / 2, -0.628, 0.075), 0.130, 0.042, "equarri", 0.007, haut=(0, -1, 0), pas=0.7))
    r.append(A.bandeau_plat((-L / 2 + 0.02, -0.624, 0.838), (L / 2 - 0.02, -0.624, 0.838), 0.080, (0, -1, 0), "Bois:frise_b1", 0.012, rivets=0.41))
    r.append(A.medaillon((0, -0.646, 0.490), (0, -1, 0), 0.150, rivets=8, segments=36))
    for s in (-1, 1):
        for x in (0.82, 1.62):
            r.append(A.poutre((s * x, -0.636, 0.145), (s * x, -0.636, 0.795), 0.060, 0.026, "equarri", 0.005, haut=(0, -1, 0), pas=0.7))
        for z in (0.24, 0.70):
            r.append(A.cornier((s * (L / 2 - 0.045), -0.626, z), (0, -1, 0), (s, 0, 0), 0.080, 0.090))
        for k in range(3):
            r.append(A.planche(0.60, 0.225, 0.022, peinture, dessous=False).rx(90).rz(90 * s).deplace(s * (L / 2 - 0.046), -0.315, 0.245 + 0.232 * k))
    # auvent : une grosse toile jetée sur la traverse, tendue devant par une corde nouée aux bras de la charpente
    yb, zb, xa = -0.985, 2.330, 2.640
    k = 15
    lez = [zones[i % len(zones)] for i in range(k)]
    appuis = (-xa, 1.006 * xs[1], 1.006 * xs[2], xa)
    m, Q, W, zcorde = velum_lourd(A, 5.30, (0.020, 2.965), (-0.50, 2.665), (yb, zb), appuis, lez)
    r.append(m)
    r.append(A.poutre((-2.72, -0.50, 2.665), (2.72, -0.50, 2.665), 0.050, 0.055, "equarri", 0.006, pas=0.8))
    for x, q in zip(xs, appuis):                                                                     # les bras : ceux des bouts s'ouvrent vers le coin de la toile
        r.append(A.nervure(0, 0.050, 0.060, 0.034, 0.040, [(1.006 * x, 0.04, 2.02), (1.006 * x, -0.20, 2.30), (1.006 * x, -0.50, 2.615)], "equarri", 0.16, c=0.004))
        r.append(A.nervure(0, 0.040, 0.050, 0.030, 0.036, [(1.006 * x, -0.20, 2.29), (0.5 * (1.006 * x + q), -0.60, 2.285), (q, yb - 0.028, zb - 0.031)], "equarri", 0.16, c=0.004))
        r.append(A.noeud((q, yb, zb), (1, 0, 0), 0.0165, 0.0165, 3, "Etoffe:corde1", 0.22 if abs(x) > 2 else 0.10, 9))
    for s_ in (-1, 1):                                                                               # le coin : un gros nœud, et la corde qui repart tirer sur le montant
        o = np.array([s_ * (xa + 0.055), yb - 0.006, zb - 0.004])
        r.append(A.noeud(o, (1, 0.10, 0.12 * s_), 0.0260, 0.0230, 3, "Etoffe:corde1", 0.24, 10, s_))
        r.append(A.noeud(o + [0.004 * s_, -0.004, -0.006], (0.25 * s_, 0.35, 1.0), 0.0560, 0.0200, 2, "Etoffe:corde1", 0.13, 10, -s_))
        r.append(A.corde([o + [0.0, 0.03, -0.03], o + [-s_ * 0.06, 0.34, -0.27], o + [-s_ * 0.16, 0.72, -0.53], (s_ * 2.395, 0.020, 1.640)], 0.0165, "Etoffe:corde1", 9, bouts=False, pas=0.07))
        r.append(A.ligature(montants[0 if s_ < 0 else -1], (s_ * 2.366, 0.072, 1.630), r=0.0165, n=3, zone="Etoffe:corde1", bout=0.14, limite=0.14))
    nc = Q.shape[1]
    for _ in range(9):
        a, b = int(A.r.integers(3, 15)), int(A.r.integers(2, nc - 2))
        d = np.cross(Q[a, b + 1] - Q[a, b - 1], Q[a + 1, b] - Q[a - 1, b])
        r.append(suit(feuille(A, Q[a, b], d * np.sign(d[2])), Q, W))
    # deux grosses lanternes sous la toile, au-dessus du comptoir
    for i, x in enumerate((-1.58, 1.58)):
        q, f = lampe_cardan(A, (x + A.u(-0.04, 0.04), -0.50, 2.640), 0.44, 0.132, (0.40, 0.46)[i], 15 * i + 8)
        r.append(q)
        feux.append(f)
    if signe:                                                                                       # l'enseigne dépasse de l'auvent : on la voit en venant
        r.append(enseigne(A, signe).m.deplace(2.815, 0.040, 2.905))
    else:                                                                                           # la saunière accroche un bloc de sel allumé
        r.append(A.tube(courbe([(2.815, 0.03, 2.905), (2.815, -0.25, 2.965), (2.815, -0.55, 2.965), (2.815, -0.66, 3.03), (2.815, -0.60, 3.07)], 0.07), 0.0145, "Metal:jonc_c1", 8, bouts=True, haut=(1, 0, 0)))
        r.append(A.chaine([(2.815, -0.46, 2.945), (2.815, -0.46, 2.80)], 0.045, 0.0045, "Metal:jonc_c1", 5, 3))
        r += [A.tube([(2.815, -0.46, 2.80), (2.815 + 0.10 * math.cos(a), -0.46 + 0.10 * math.sin(a), 2.72), (2.815 + 0.105 * math.cos(a), -0.46 + 0.105 * math.sin(a), 2.50)], 0.0050, "Metal:jonc_c1", 5) for a in (0.5, 2.6, 4.7)]
        r += [A.anneau(0.106, 0.0070, segments=22, cotes=6).deplace(2.815, -0.46, 2.52), lampe_sel(A, 0.27).deplace(2.815, -0.46, 2.500)]
        feux.append(feu((2.815, -0.46, 2.62), 0.5, 4.5))
    r += [m.masque(NEUF, 1.0) for m in {"drapier": drapier, "saline": saline, "potier": potier, "cordier": cordier}[v](A, zc)]
    r += commun(A, zc)
    corps = [c_boite(0, -0.32, 0, L, 0.74, zc + 0.02), c_boite(0, 2.42, 0, 4.95, 0.14, 2.5), c_boite(-2.46, 1.30, 0, 0.12, 2.4, 1.24), c_boite(2.46, 1.30, 0, 0.12, 2.4, 1.24), c_boite(0, 1.30, 0, 5.0, 2.5, 0.09), c_boite(0, 2.22, 0.55, 4.7, 0.30, 1.2)]
    corps += [c_boite(x, 0.10, 0, 0.14, 0.15, 2.95) for x in xs]
    corps += [c_barre((s_ * 2.66, -0.95, 2.28), (s_ * 2.395, 0.02, 1.64), 0.022) for s_ in (-1, 1)]
    corps += [c_boite(0, 1.30, 2.86, 5.3, 2.70, 0.55), c_boite(0, 1.30, 3.41, 4.8, 1.9, 0.75)]
    return Produit(joint(r), corps, feux, prises={"comptoir": [0, -0.32, zc], "marchand": [0, 0.9, 0.09]})


def commun(A, zc):
    """Ce que tout marchand du quai a sous la main : ardoise, coudée gravée, bol de monnaie, balai, tabouret, cale oubliée."""
    from .mobilier import tabouret
    r = [ardoise_etal(A, "pendue").m.rz(0)]
    b = r[0].boite()
    r[0] = r[0].deplace(-1.58 - 0.5 * (b[0][0] + b[1][0]), -0.70 - b[1][1], 0.735 - b[1][2] + 0.02)
    r.append(tabouret(A, "a").m.rz(30).deplace(0.35, 0.95, 0.09))
    # le balai, contre le montant
    r.append(A.tube([(2.22, 0.34, 0.22), (2.25, 0.27, 0.95), (2.30, 0.18, 1.62)], [0.0135, 0.0130, 0.0115], "Bois:fut1", 7, bouts=True, tour=0.4))
    for k in range(15):
        a = 2 * math.pi * k / 15
        p = np.array([2.217, 0.348, 0.27])
        q = p + [0.060 * math.cos(a) + 0.01, 0.034 * math.sin(a) + 0.02, -0.185 + A.u(-0.012, 0.012)]
        r.append(A.tube(courbe([p + [0.012 * math.cos(a), 0.012 * math.sin(a), 0], 0.5 * (p + q) + [0.012 * math.cos(a), 0.006 * math.sin(a), 0.01], q], 0.07), 0.0055, "Etoffe:corde2", 4, bouts=False))
    r.append(A.cale().rz(24).deplace(2.02, -0.80, 0.0))
    r.append(bol(A, 0.062, 0.050, "Terre:vernis_vert").deplace(0.42, -0.50, zc))
    r.append(A.poutre((0.62, -0.60, zc + 0.006), (1.14, -0.585, zc + 0.006), 0.034, 0.011, "ivoire", 0.002, pas=0.3))
    r += [A.ruban([(0.66 + 0.055 * k, -0.6135 + 0.0016 * k, zc + 0.0118), (0.66 + 0.055 * k, -0.5985 + 0.0016 * k + (0.007 if k % 4 == 0 else 0), zc + 0.0118)], (0, 0, 1), 0.0030, 0.0006, "Metal:feuillard_f1", bouts=False) for k in range(9)]
    return r


def pose_sur(m, x, y, z):
    b = m.boite()
    return m.deplace(x, y, z - b[0][2])


def drapier(A, zc):
    """Le drapier : tissus qui pendent à la poutre, rouleaux debout, piles pliées, ciseaux et bobines."""
    r = []
    T = ("Etoffe:garance1", "Etoffe:ivoire1", "Etoffe:indigo1")
    r.append(etoffes(A, "rouleaux").m.rz(90).deplace(-1.62, -0.30, zc))
    r.append(etoffes(A, "pliees").m.deplace(-0.52, -0.34, zc))
    r.append(etoffes(A, "coupon").m.rz(12).deplace(1.62, -0.36, zc))
    r.append(A.poutre((-2.30, 0.42, 2.62), (2.30, 0.42, 2.62), 0.040, 0.040, "equarri", 0.005, pas=0.9))
    for x, l, h, t in ((-2.02, 0.50, 1.18, 0), (-1.02, 0.46, 1.34, 1), (0.94, 0.52, 1.24, 0), (1.98, 0.46, 1.06, 2)):
        r.append(pan_pendu(A, x, 0.375, 2.655, l, h, T[t]))
    for e, z in enumerate((0.645, 1.165, 1.705)):
        x = -2.26
        while x < 1.98:
            t = T[int(A.r.integers(3))]
            if A.u() < 0.52:                                                                        # pile d'étoffes pliées
                l, h = A.u(0.27, 0.34), 0.0
                for q in range(int(A.r.integers(4, 9))):
                    m = A.pliee(l * A.u(0.94, 1.0), 0.24, 3, 0.0052, t if A.u() < 0.6 else T[int(A.r.integers(3))], 0.004, couture=False, leger=True)
                    r.append(m.rz(A.u(-3, 3)).deplace(x + l / 2, 2.205 + A.u(-0.012, 0.012), z + h))
                    h += 0.94 * float(np.percentile(m.v[:, 2], 97))
                x += l + A.u(0.04, 0.08)
            else:                                                                                   # pyramide de rouleaux, bouts vers la rue
                R, n = A.u(0.042, 0.050), int(A.r.integers(3, 6))
                for q in range(min(n, 4)):
                    for i in range(n - q):
                        if q < 3 or A.u() < 0.5:
                            r.append(A.bout_rouleau(0.26, R * A.u(0.95, 1.0), t if A.u() < 0.65 else T[int(A.r.integers(3))]).deplace(x + R * (1 + 2 * i + q), 2.075 + A.u(-0.012, 0.018), z + R * (1 + 1.732 * q)))
                x += 2 * R * n + A.u(0.05, 0.09)
    # un panier de rouleaux debout devant le comptoir
    for k, (dx, dy) in enumerate(((0, 0), (0.085, 0.02), (0.03, 0.085), (-0.07, 0.05), (-0.04, -0.06))):
        m = A.rouleau(A.u(0.62, 0.84), 0.040, 3.2, 0.0046, T[k % 3], lien=k % 2 == 0, galon="Etoffe:broderie1" if T[k % 3] != T[1] else None)
        b = m.boite()
        r.append(m.deplace(-b[0][0], 0, -0.04).ry(-90).rx(A.u(-5, 5)).ry(A.u(-5, 5)).deplace(-2.16 + dx, -0.875 + dy, 0.03))
    r.append(corbeille(A, 0.175, 0.30).deplace(-2.15, -0.86, 0))
    r.append(ciseaux(A).rz(35).deplace(0.98, -0.30, zc + 0.004))
    for x, y, t in ((1.18, -0.20, "Etoffe:garance1"), (1.25, -0.28, "Etoffe:indigo1"), (1.14, -0.32, "Etoffe:ivoire1")):
        r.append(bobine(A, t).deplace(x, y, zc))
    return r


def corbeille(A, R, h):
    """Corbeille d'osier tressée en trois torsades."""
    r = [A.tour([(0.84 * R, 0.0), (0.90 * R, 0.02), (0.98 * R, 0.55 * h), (R, h), (0.93 * R, h), (0.90 * R, 0.55 * h), (0.82 * R, 0.03), (0.0, 0.03)], "Terre:osier1", 20, v=(0.95, 0.05), repete=2)]
    for z, k in ((h, 0.968), (0.52 * h, 1.0), (0.012, 0.87)):
        r.append(A.tube(np.column_stack([k * R * np.cos(np.linspace(0, 6.283, 22, endpoint=False)), k * R * np.sin(np.linspace(0, 6.283, 22, endpoint=False)), np.full(22, z)]), 0.0125 if z != 0.52 * h else 0.008, "Etoffe:corde2", 6, ferme=True, haut=(0, 0, 1)))
    return joint(r)


def ciseaux(A):
    r = []
    for s in (-1, 1):
        r.append(A.plaque([(0.0, 0.004 * s), (0.125, 0.001 * s), (0.10, 0.011 * s), (0.0, 0.013 * s)][::s], 0.0032, "Metal:tole_f1", 0.0008).rz(-9 * s).deplace(0, 0, 0.002 + 0.0034 * (s > 0)))
        q = [(0.0, -0.006 * s, 0.003), (-0.030, -0.012 * s, 0.003), (-0.060, -0.034 * s, 0.003), (-0.088, -0.038 * s, 0.003), (-0.096, -0.020 * s, 0.003), (-0.070, -0.010 * s, 0.003), (-0.045, -0.014 * s, 0.003)]
        r.append(A.tube(courbe(q, 0.014), 0.0036, "Metal:jonc_f1", 6, haut=(0, 0, 1), bouts=True))
    r.append(A.clou((0.004, 0, 0.0075), (0, 0, 1), 0.0060, "c"))
    return joint(r)


def bobine(A, zone):
    return joint([A.tour([(0.0, 0.0), (0.019, 0.0), (0.019, 0.006), (0.0085, 0.009)], "Bois:fut1", 10, v=(0.1, 0.5)), A.tour([(0.0145, 0.008), (0.0165, 0.022), (0.0145, 0.044)], zone, 10, v=(0.1, 0.4)), A.tour([(0.0085, 0.043), (0.019, 0.046), (0.019, 0.052), (0.0, 0.052)], "Bois:fut1", 10, v=(0.1, 0.5))])


def saline(A, zc):
    """La marée du jour : maquereaux sur le sel, coquillages, cordage lové, jarres, linge plié, et le sel tombé au pied."""
    r = []
    def bac(x, y, L, P, h, penche, fond):
        """Un bac incliné vers le client, calé par un tasseau."""
        q = joint([caissette(A, L, P, h)] + fond).rx(penche)
        return [q.deplace(x, y, zc + 0.5 * P * math.sin(math.radians(penche)) + 0.004), A.poutre((x - 0.42 * L, y + 0.40 * P, zc + 0.5 * math.sin(math.radians(penche)) * 0.80 * P), (x + 0.42 * L, y + 0.40 * P, zc + 0.5 * math.sin(math.radians(penche)) * 0.80 * P), max(0.90 * P * math.sin(math.radians(penche)) - 0.006, 0.01), 0.040, "equarri", 0.003, pas=0.5)]
    # maquereaux : deux bacs, le dos sombre vers le client
    for x, L, n in ((-1.42, 0.78, 5), (-0.56, 0.66, 4)):
        r += bac(x, -0.335, L, 0.50, 0.068, 9, [bac_de_poissons(A, L, 0.50, n)])
    # coquillages : pétoncles d'un côté, bulots de l'autre
    f = [lit_de_sel(A, 0.626, 0.426, 0.010, 0.006), A.planche(0.42, 0.045, 0.012, "brut", pas=0.3).rx(90).rz(90).deplace(-0.01, 0, 0.036)]
    for k in range(26):
        z = 0.022 + 0.022 * (k // 11)
        m = coquille(A, A.u(0.032, 0.047), k % 6 == 0).rx(A.u(-24, 24)).ry(A.u(-24, 24)).rz(A.u(0, 360))
        f.append(m.deplace(-0.16 + A.u(-0.110, 0.110) * (1 - 0.25 * (k // 11)), A.u(-0.155, 0.155) * (1 - 0.3 * (k // 11)), z))
    for k in range(34):
        z = 0.018 + 0.024 * (k // 14)
        f.append(bulot(A, A.u(0.050, 0.074)).deplace(0.155 + A.u(-0.110, 0.110) * (1 - 0.25 * (k // 14)), A.u(-0.155, 0.155) * (1 - 0.3 * (k // 14)), z))
    r += bac(0.66, -0.335, 0.64, 0.44, 0.060, 9, f)
    r.append(balance(A, "a").m.rz(4).deplace(0.06, -0.27, zc))
    # fond du comptoir et bout : jarres, linge, cordage, lampe de sel
    for x, y, h, w, zo in ((1.25, -0.13, 0.30, 0.105, "Terre:terre_cuite"), (1.50, -0.16, 0.25, 0.112, "Terre:vernis_vert"), (1.72, -0.12, 0.19, 0.078, "Terre:vernis_bleu")):
        r.append(jarre_ronde(A, h, w, zo).rz(A.u(0, 360)).deplace(x, y, zc))
    r.append(joint([A.pliee(0.34, 0.26, 3, 0.0060, "Etoffe:jute1", 0.010, teinte=0.3), A.pliee(0.31, 0.24, 3, 0.0056, "Etoffe:ivoire1", 0.014, teinte=0.2).rz(6).deplace(z=0.036)]).rz(-7).deplace(1.36, -0.46, zc))
    r.append(A.glene_plate(0.050, 5, 0.0135, "Etoffe:corde2", 8, queue=0.10, segments=24).deplace(1.96, -0.42, zc))
    r.append(A.glene_plate(0.062, 4, 0.0135, "Etoffe:corde2", 8, queue=0.0, segments=24).rz(70).deplace(1.965, -0.415, zc + 0.026))
    r.append(lampe_sel(A, 0.24).rz(40).deplace(2.20, -0.14, zc))
    r.append(A.glene_plate(0.055, 4, 0.0135, "Etoffe:corde1", 9, queue=0.10, segments=26).rz(200).deplace(-2.16, -0.44, zc))
    r.append(A.glene_plate(0.060, 3, 0.0135, "Etoffe:corde1", 9, queue=0.0, segments=26).rz(80).deplace(-2.155, -0.445, zc + 0.026))
    for k in range(5):
        r.append(sachet(A).rz(A.u(0, 360)).deplace(-2.26 + 0.11 * (k % 3) + A.u(-0.008, 0.008), -0.10 - 0.10 * (k // 3), zc))
    # au pied : paniers, sac de sel ouvert, et ce qui est tombé
    r.append(joint([corbeille(A, 0.190, 0.27), flotteurs_en_tas(A, 0.150, 0.20)]).deplace(2.10, -0.95, 0))
    r.append(joint([corbeille(A, 0.170, 0.30), linge_en_panier(A, 0.150, 0.27)]).deplace(1.70, -0.90, 0))
    r.append(sac(A, "debout").m.rz(-20).deplace(-2.10, -0.93, 0.0))
    for x, y, R in ((-1.30, -0.80, 0.11), (-0.40, -0.84, 0.085), (0.72, -0.82, 0.10), (-1.74, -0.90, 0.13)):
        r.append(eparpille(A, R, n=70).rz(A.u(0, 360)).deplace(x, y, 0.001))
    for k, (x, y) in enumerate(((0.80, -0.88), (0.64, -0.96), (0.98, -0.84), (-0.36, -0.90), (1.22, -1.00), (-1.18, -0.94))):
        m = coquille(A, A.u(0.034, 0.048), k % 3 == 1) if k % 4 != 3 else bulot(A, 0.066)
        r.append(m.rx(A.u(-6, 6)).rz(A.u(0, 360)).deplace(x, y, 0.001))
    # au mur : poissons pendus par la queue, herbes, rayons
    r.append(A.poutre((-2.30, 0.40, 2.52), (2.30, 0.40, 2.52), 0.040, 0.040, "equarri", 0.005, pas=0.9))
    for x in (-0.62, -0.42, -0.21, 0.02, 0.22):
        L = A.u(0.36, 0.44)
        r += [A.crochet(0.055, 0.0032).deplace(x, 0.40, 2.498), A.corde([(x, 0.40, 2.462), (x, 0.398, 2.43), (x + 0.004, 0.40, 2.395)], 0.0022, "Etoffe:filin1", 4, bouts=False)]
        r.append(poisson(A, L, A.u(-0.006, 0.006)).deplace(0.46 * L, 0, 0).ry(90).rz(A.u(-60, 60) + 180).deplace(x + 0.004, 0.40, 2.40 - 0.02))
    r += [herbes(A).deplace(x, 0.40, 2.52) for x in (-2.05, -1.25, 0.75, 1.30, 2.10)]
    r.append(sac(A, "couche").m.rz(80).deplace(1.50, 1.30, 0.09))
    r.append(sac(A, "pile").m.rz(8).deplace(-1.55, 1.35, 0.09))
    for z in (0.645, 1.165, 1.705):
        x = -2.15
        while x < 2.05:
            c = A.u()
            if c < 0.05:
                q, l = pain_sel(A), 0.17
            elif c < 0.66:
                q, l = bocal(A, A.choix("Terre:vernis_bleu", "Terre:vernis_vert", "Terre:terre_cuite")), 0.19
            elif c < 0.84:
                h, w = A.u(0.20, 0.30), A.u(0.075, 0.100)
                q, l = jarre_ronde(A, h, w, A.choix("Terre:terre_cuite", "Terre:vernis_vert")), 2 * w + 0.02
            else:
                q, l = joint([sachet(A), sachet(A).rz(80).deplace(0.10, 0.02, 0)]), 0.24
            r.append(q.rz(A.u(-14, 14)).deplace(x + l / 2, 2.215 + A.u(-0.02, 0.02), z))
            x += l + A.u(0.02, 0.10)
    return r


def jarre_ronde(A, h, w, zone):
    """Pot ventru tourné à la main : pied, panse, col, lèvre roulée, l'intérieur sombre."""
    p = galbe([(0.50 * w, 0.0), (0.58 * w, 0.03 * h), (0.93 * w, 0.30 * h), (w, 0.52 * h), (0.84 * w, 0.76 * h), (0.55 * w, 0.89 * h), (0.53 * w, 0.935 * h)], 0.022)
    levre = [(0.60 * w, 0.955 * h), (0.635 * w, 0.978 * h), (0.60 * w, 0.998 * h), (0.54 * w, 0.992 * h)]
    m = A.tour([(0.0, 0.004)] + p + levre + [(0.47 * w, 0.93 * h), (0.60 * w, 0.78 * h)], zone, 30, v=(0.98, 0.02))
    return joint([m, A.disque(0.62 * w, "Terre:ecaille3", 16).masque(AO, 0.10).deplace(z=0.78 * h)])


def flotteurs_en_tas(A, R, h):
    """Flotteurs de liège et de verre jetés dans un panier."""
    r = [A.disque(0.97 * R, "Terre:osier1", 18).masque(AO, 0.35).deplace(z=0.55 * h)]
    for k in range(11):
        d, a = R * (0.62 if k < 7 else 0.25), 2 * math.pi * k / 7 + 0.3
        z, e = A.choix("Terre:liege1", "Terre:vernis_vert", "Terre:liege1"), A.u(0.044, 0.056)
        r.append(A.tour(galbe([(0.0, -e), (0.72 * e, -0.69 * e), (e, 0.0), (0.72 * e, 0.69 * e), (0.0, e)], 0.5 * e), z, 16, v=(0.98, 0.02)).rx(A.u(0, 90)).rz(A.u(0, 360)).deplace(d * math.cos(a), d * math.sin(a), h * (0.78 if k < 7 else 1.10)))
    return joint(r)


def linge_en_panier(A, R, h):
    """Une toile jetée en boule dans un panier : elle déborde à peine."""
    n, k = 26, 9
    a = np.linspace(0, 2 * math.pi, n + 1)
    ph = A.r.uniform(0, 6.28, 5)
    s = np.linspace(0.03, 1, k)
    P = np.array([np.column_stack([q * R * np.cos(a + 0.5 * q * math.sin(ph[0])), q * R * np.sin(a + 0.5 * q * math.sin(ph[0])),
                                   h + 0.055 * (1 - q * q) + 0.020 * np.sin(3 * a + ph[1] + 5 * q) * q * (1.2 - q) * 3 + 0.011 * np.sin(7 * a + ph[2] - 7 * q) * q - 0.030 * q ** 6]) for q in s])
    P[:, -1] = P[:, 0]
    return A.nappe(P, ["Etoffe:jute1"], s * R, teinte=0.35)


def lampe_sel(A, h):
    """Bloc de sel gemme taillé au ciseau, évidé, posé sur son socle : chaque éclat laisse passer un peu de la flamme."""
    from scipy.spatial import ConvexHull
    n = 42
    k = np.arange(n) + 0.5
    phi, th = np.arccos(1 - 2 * k / n), math.pi * (1 + math.sqrt(5)) * k + A.u(0, 6.28)
    d = np.column_stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)])
    q = d * A.r.uniform(0.84, 1.08, n)[:, None] * [0.33 * h, 0.29 * h, 0.52 * h] + [0, 0, 0.47 * h]
    q[:, :2] *= (1.12 - 0.42 * np.clip(q[:, 2:] / h, 0, 1))
    q[:, 2] = np.maximum(q[:, 2], 0.0)
    f = ConvexHull(q)
    t = f.simplices
    g = unit(np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]))
    g = np.where((np.einsum("ij,ij->i", g, q[t].mean(1) - [0, 0, 0.45 * h]) < 0)[:, None], -g, g)
    pl, z, mat = A.zone("Terre:lueur1")
    v = q[t].reshape(-1, 3)
    i = unit(np.cross([0, 0, 1.0], g) + [1e-6, 0, 0])
    c = q[t].mean(1)
    dx = np.einsum("ijk,ik->ij", q[t] - c[:, None], i)                                                # chaque éclat montre son propre bout de lueur, plus claire près de la flamme
    uv = pl.uv(z.nom, ((0.50 + A.r.uniform(-0.13, 0.13, len(t)))[:, None] * z.l + 0.55 * dx).ravel(), np.clip((0.70 - 0.50 * np.clip(c[:, 2] / h - 0.18, 0, 1))[:, None] * z.h - 0.55 * (q[t][..., 2] - c[:, 2:]) , 0.01, z.h - 0.01).ravel())
    m = nettoie(Maille(v, np.repeat(g, 3, 0), uv, masques(len(v), A.u(0.4, 0.8)), np.arange(len(v)).reshape(-1, 3), np.full(len(t), mat), np.zeros(len(t), int)))
    return joint([A.tour([(0.0, 0.0), (0.42 * h, 0.0), (0.44 * h, 0.012), (0.40 * h, 0.026), (0.0, 0.028)], "Bois:fut1", 20, v=(0.1, 0.8)), m.deplace(z=0.026)])


def sachet(A):
    """Une livre de sel dans un carré de lin, le col serré par un lien, les coins froissés au-dessus."""
    n = 28
    a = np.arange(n) * 2 * np.pi / n
    ph = A.r.uniform(0, 6.28, 5)
    fl = 0.55 * np.sin(5 * a + ph[0]) + 0.45 * np.sin(8 * a + ph[1]) + 0.35 * np.sin(13 * a + ph[2])
    rangs = []
    for R, z, pli, plomb in ((0.0, 0.0, 0, 0), (0.028, 0.0, 0, 0), (0.041, 0.007, 0.02, 0), (0.0455, 0.026, 0.035, 0), (0.0425, 0.050, 0.05, 0), (0.032, 0.067, 0.09, 0), (0.0160, 0.078, 0.16, 0), (0.0118, 0.084, 0.16, 0),
                             (0.0125, 0.089, 0.18, 0), (0.0185, 0.098, 0.24, 0.10), (0.0235, 0.108, 0.30, 0.22), (0.0265, 0.114, 0.34, 0.34)):
        k = R * (1 + pli * fl) * (1 + 0.05 * np.sin(2 * a + ph[3]))
        rangs.append(np.column_stack([k * np.cos(a), k * np.sin(a), z + 0.030 * plomb * (np.sin(3 * a + ph[4]) + 0.6 * fl)]))
    P = np.array(rangs)
    m = A.toile(np.concatenate([P, P[:, :1]], 1).transpose(1, 0, 2), [A.choix("Etoffe:jute1", "Etoffe:jute1", "Etoffe:ivoire1")], np.linspace(0, 0.27, n + 1), (1, 1), True, A.u(0.2, 0.8), dehors=(0, 0, 0.03))
    return joint([m, A.noeud((0, 0, 0.0865), (0, 0, 1), 0.0122, 0.0022, 2, "Etoffe:filin1", 0.034, 5)])


def pain_sel(A):
    """Pain de sel moulé, enveloppé d'une bande de papier."""
    h = A.u(0.15, 0.22)
    k = h / 0.222
    m = A.tour(galbe([(0.066 * k, 0.0), (0.064 * k, 0.05 * k), (0.046 * k, 0.16 * k), (0.022 * k, 0.215 * k), (0.0, 0.222 * k)], 0.03), "Terre:sel1", 22, v=(1.0, 0.0))
    return joint([m, A.tour([(0.0655 * k, 0.030 * k), (0.0672 * k, 0.032 * k), (0.0630 * k, 0.082 * k), (0.0612 * k, 0.082 * k)], "Terre:etiquette1", 22, v=(0.9, 0.1))])


def bocal(A, zone):
    """Pot de réserve à couvercle de toile ficelé."""
    p = galbe([(0.055, 0.0), (0.078, 0.05), (0.080, 0.12), (0.060, 0.170), (0.056, 0.184)], 0.03)
    t = [(0.063, 0.166), (0.068, 0.176), (0.064, 0.196), (0.050, 0.203), (0.0, 0.206)]
    return joint([A.tour([(0.0, 0.004), (0.050, 0.0)] + p, zone, 18, v=(0.98, 0.02)), A.tour(t, "Etoffe:ivoire1", 18, v=(0.1, 0.6)), A.tours(0.172, 0.0635, 0.0026, 2, None, "Etoffe:filin1", 5, 14, bout=0.05)])


def herbes(A):
    """Botte de livèche et de lavande qui sèche, tête en bas."""
    r = [A.corde([(0, 0, 0), (0.003, 0, -0.10)], 0.0025, "Etoffe:filin1", 4, bouts=False), A.tours(-0.125, 0.0165, 0.0026, 3, None, "Etoffe:filin1", 4, 10, bout=0.03)]
    for k in range(11):
        a, d = A.u(0, 6.28), A.u(0.2, 1.0)
        L = A.u(0.26, 0.38)
        q = np.array([[0.008 * math.cos(a), 0.008 * math.sin(a), -0.085], [0.012 * math.cos(a), 0.012 * math.sin(a), -0.13], [d * 0.040 * math.cos(a), d * 0.040 * math.sin(a), -0.10 - 0.6 * L], [d * 0.062 * math.cos(a), d * 0.062 * math.sin(a), -0.10 - L]])
        r.append(A.tube(courbe(q, 0.09), 0.0020, "Etoffe:corde2", 3))
        e = q[-1]
        for j in range(4):
            w, h = A.u(0.016, 0.026), A.u(0.05, 0.08)
            b = A.u(0, 6.28)
            c = e + [0.012 * math.cos(b), 0.012 * math.sin(b), 0.05 * j]
            d_ = np.array([math.cos(b), math.sin(b), 0])
            u_ = np.array([-math.sin(b), math.cos(b), 0])
            P = np.array([[c - w * u_, c + w * u_], [c - 0.9 * w * u_ + 0.3 * h * d_ - [0, 0, 0.6 * h], c + 0.9 * w * u_ + 0.3 * h * d_ - [0, 0, 0.6 * h]], [c - 0.1 * w * u_ + 0.45 * h * d_ - [0, 0, h], c + 0.1 * w * u_ + 0.45 * h * d_ - [0, 0, h]]])
            r.append(A.nappe(P, [A.choix("Vivant:mousse_pend1", "Vivant:mousse_pend2")], np.array([0.05, 0.05 + 0.6 * h, 0.05 + h]), teinte=A.u(0.2, 0.9)))
    return joint(r, False)


def potier(A, zc):
    """Le potier : vases en rang, bols empilés, jarres sanglées, tasses pendues à la poutre."""
    r = [vaisselle(A, "vases").m.deplace(-1.70, -0.33, zc), vaisselle(A, "bols").m.deplace(-0.95, -0.34, zc), vaisselle(A, "service").m.rz(8).deplace(1.62, -0.33, zc)]
    r.append(jarre(A, "bleue").m.deplace(-2.10, -0.93 + 0.02, 0))
    r.append(jarre(A, "terre").m.rz(50).deplace(1.72, 1.15, 0.09))
    r.append(jarre(A, "recollee").m.rz(130).deplace(1.10, 1.45, 0.09))
    r.append(caisse(A, "ouverte").m.rz(5).deplace(-1.50, 1.35, 0.09))
    r.append(A.poutre((-2.30, 0.40, 2.52), (2.30, 0.40, 2.52), 0.040, 0.040, "equarri", 0.005, pas=0.9))
    for x in np.linspace(-2.1, 2.1, 17):                                                            # tasses à leur crochet
        z = A.choix("Terre:vernis_bleu", "Terre:vernis_vert", "Terre:terre_cuite")
        r += [A.crochet(0.055, 0.0032).deplace(x, 0.40, 2.498), tasse(A, z).ry(62).rz(A.u(70, 110)).deplace(x, 0.40, 2.40)]
    for z in (0.645, 1.165, 1.705):
        x = -2.18
        while x < 2.02:
            c = A.u()
            zo = A.choix("Terre:vernis_bleu", "Terre:vernis_vert", "Terre:terre_cuite")
            if c < 0.36:
                R, n = A.u(0.066, 0.092), int(A.r.integers(3, 6))
                q = joint([bol(A, R, 0.058, zo, dedans=k == n - 1).deplace(z=0.021 * k) for k in range(n)])
                l = 2 * R
            elif c < 0.72:
                h, l = A.u(0.19, 0.31), 0.0
                w = h * A.u(0.30, 0.40)
                q = A.tour([(0.0, 0.003), (0.55 * w, 0.0)] + galbe([(0.62 * w, 0.02 * h), (w, 0.36 * h), (0.74 * w, 0.68 * h), (0.36 * w, 0.86 * h), (0.42 * w, h)], 0.035) + [(0.34 * w, h), (0.28 * w, 0.88 * h)], zo, 18, v=(0.98, 0.02))
                l = 2 * w
            else:
                q, l = bocal(A, zo), 0.17
            r.append(q.rz(A.u(0, 360)).deplace(x + l / 2, 2.215 + A.u(-0.015, 0.015), z))
            x += l + A.u(0.018, 0.07)
    return r


def tasse(A, zone):
    R, h = 0.040, 0.068
    m = [A.tour([(0.0, 0.003), (0.60 * R, 0.0)] + galbe([(0.70 * R, 0.004), (R, 0.55 * h), (0.94 * R, h)], 0.02) + [(0.84 * R, h), (0.86 * R, 0.5 * h), (0.55 * R, 0.10 * h), (0.0, 0.08 * h)], zone, 14, v=(0.98, 0.02))]
    m.append(A.tube(courbe([(0.93 * R, 0, 0.80 * h), (1.55 * R, 0, 0.78 * h), (1.62 * R, 0, 0.42 * h), (0.95 * R, 0, 0.24 * h)], 0.012), 0.0046, zone, 5, haut=(0, 1, 0)) if False else A.tube(courbe([(0.93 * R, 0, 0.80 * h), (1.55 * R, 0, 0.78 * h), (1.62 * R, 0, 0.42 * h), (0.95 * R, 0, 0.24 * h)], 0.012), 0.0046, "Metal:jonc_c1", 5, haut=(0, 1, 0)))
    return joint(m).deplace(0, 0, -h)


def cordier(A, zc):
    """Le cordier : glènes sur le comptoir, écheveaux pendus, poulies, flotteurs, bobines de filin."""
    r = [glene(A, "tas").m.deplace(-1.72, -0.33, zc), glene(A, "plate").m.deplace(1.70, -0.34, zc)]
    r.append(A.poutre((-2.30, 0.40, 2.62), (2.30, 0.40, 2.62), 0.045, 0.045, "equarri", 0.005, pas=0.9))
    for i, x in enumerate((-2.06, -1.62, -1.02, -0.66, 0.58, 0.98, 1.72, 2.10)):
        z = f"Etoffe:corde{1 + i % 3}"
        r += [A.crochet(0.08, 0.0050).deplace(x, 0.40, 2.60), A.echeveau(A.u(0.46, 0.70), A.u(0.17, 0.22), 4, A.u(0.012, 0.017), z, 5, 2).deplace(x, 0.40, 2.545)]
    for i, (x, z) in enumerate(((-0.95, "Etoffe:corde2"), (-0.62, "Etoffe:filin1"), (0.02 + 0.85, "Etoffe:corde3"))):
        r.append(touret(A, 0.115 if i != 1 else 0.080, 0.19 if i != 1 else 0.14, z).deplace(x, -0.33, zc))
    for x, y, a in ((1.12, -0.42, 20), (1.26, -0.24, -50)):
        r.append(poulie(A).rx(90).rz(a).deplace(x, y, zc + 0.034))
    for z in (0.645, 1.165, 1.705):
        x = -2.12
        while x < 1.98:
            c = A.u()
            if c < 0.45:
                R = A.u(0.085, 0.125)
                q, l = A.glene_plate(0.022, 4, R / 4.6, f"Etoffe:corde{int(A.r.integers(1, 4))}", 5, queue=0.0, segments=11), 2 * R + 0.03
                q = joint([q, q.rz(40).deplace(z=2 * R / 4.6)])
            elif c < 0.80:
                q, l = touret(A, 0.075, 0.13, A.choix("Etoffe:filin1", "Etoffe:corde2")), 0.17
            else:
                q, l = poulie(A).rx(90).deplace(z=0.034), 0.17
            r.append(q.rz(A.u(0, 360)).deplace(x + l / 2, 2.215 + A.u(-0.015, 0.015), z))
            x += l + A.u(0.02, 0.09)
    r.append(glene(A, "goudronnee").m.deplace(-1.50, 1.35, 0.09))
    r.append(glene(A, "tas").m.deplace(-2.08, -0.96, 0.0))
    return r


def touret(A, R, h, zone):
    """Bobine de bois pleine de filin."""
    n = max(4, round(h * 0.72 / 0.022))
    r = [A.tour([(0.0, z0), (R, z0), (R, z0 + 0.014), (0.55 * R, z0 + 0.015)][::1 if z0 == 0 else -1] if z0 == 0 else [(0.55 * R, z0 - 0.001), (R, z0), (R, z0 + 0.014), (0.0, z0 + 0.014)], "Bois:fut1", 16, v=(0.1, 0.9)) for z0 in (0.0, h - 0.014)]
    z = np.linspace(0.024, h - 0.024, n)
    r += [A.anneau(0.80 * R, 0.52 * (z[1] - z[0]), zone, 12, 5).deplace(0, 0, q) for q in z]
    r.append(A.corde([(0.80 * R, 0.02, z[-1]), (1.05 * R, 0.03, z[-1] - 0.02), (1.12 * R, 0.05, 0.03), (1.30 * R, 0.09, 0.008)], 0.45 * (z[1] - z[0]), zone, 5))
    return joint(r)


def poulie(A):
    """Poulie de gréement : deux joues, un réa de bronze, son estrope."""
    c = lambda k: np.column_stack([0.050 * k * np.cos(np.linspace(0, 6.283, 16, endpoint=False)), 0.070 * k * np.sin(np.linspace(0, 6.283, 16, endpoint=False))])
    r = [A.plaque(c(1.0), 0.016, "Bois:moyen1", 0.005).rx(90).deplace(0, s * 0.020, 0) for s in (-1, 1)]
    r.append(A.tour([(0.040, -0.011), (0.034, 0.0), (0.040, 0.011)], "Metal:tole_c1", 14, v=(0.1, 0.4)).rx(90))
    r.append(A.tube([(0, -0.032, 0), (0, 0.032, 0)], 0.0085, "Metal:jonc_f1", 7, bouts=True, haut=(0, 0, 1)))
    a = np.linspace(0, 2 * np.pi, 22, endpoint=False)
    r.append(A.tube(np.column_stack([0.056 * np.cos(a), 0 * a, 0.078 * np.sin(a) + 0.012 * np.exp(-((a - 1.57) / 0.35) ** 2)]), 0.0068, "Etoffe:corde3", 6, ferme=True, haut=(0, 1, 0)))
    return joint(r)


# ------------------------------------------------------------------------------------------------ l'arche

@objet("arche_levant", "Arche du Levant", "passage", "Rythme le passage des érables et porte sa lumière. Remplace les anciennes arches à poteaux.",
       ("deux côtes jumelles par pied, qui se rejoignent comme une cage", "à la clé, une goutte de sève dans deux anneaux croisés : elle bat avec la ville", "un pied de pierre où les vagues sont taillées"),
       ("quatre côtes en ogive ronde, gardée", "deux poteaux et une poutre cintrée, écartée : c'était l'ancienne, elle bouchait la vue"), ("fanions", "coquilles"), 60000, 0.35,
       recit="chapitre 2 : la sève bat treize fois, puis une pause")
def arche(A, v):
    A.finesse = 0.6
    r, feux = [], []
    f = [(1.99, 0.40), (2.05, 1.20), (2.035, 2.10), (1.86, 2.95), (1.46, 3.63), (0.88, 4.10), (0.30, 4.315), (0.0, 4.345)]
    for s in (-1, 1):
        for x in (-1, 1):
            ch = courbe([(x * (0.120 - 0.055 * i / 7), s * y, z) for i, (y, z) in enumerate(f)], 0.22)
            k = np.linspace(0, 1, len(ch))
            ech = np.column_stack([np.interp(k, [0, 1], [1.0, 0.62]), np.interp(k, [0, 1], [1.0, 0.60])])
            r.append(A.prisme(nervure_section(0.092, 0.150), ch, "equarri", ech, 0.008, haut=(0, 0, 1) if False else (0, -s, 0.001), bouts=(True, False)))
        # contre-côte : elle quitte le pied, passe dehors et déferle au-dessus de l'épaule
        q = courbe([(0, s * 2.12, 0.40), (0, s * 2.205, 1.20), (0, s * 2.235, 2.00), (0, s * 2.200, 2.62)], 0.20)
        k = np.linspace(0, 1, len(q))
        e = np.interp(k, [0, 1], [1.0, 0.80])
        r.append(A.prisme(nervure_section(0.088, 0.100), q, "equarri", np.column_stack([e, e]), 0.008, haut=(1, 0, 0), bouts=(False, False)))
        r.append(A.crosse(q[-1], q[-1] - q[-2], (0, s, 0), 0.150, 0.070, 0.080, 1.30, fin=0.45))
        # pied de pierre taillé
        r += [A.bloc(0.74, 0.60, 0.130, 0.018, bossue=0.6).deplace(0, s * 2.055, -0.03), A.bloc_sculpte(0.600, 0.480, 0.200, 0.120, 0.011).deplace(0, s * 2.055, 0.095), A.bloc(0.540, 0.420, 0.075, 0.018, bossue=0.4).deplace(0, s * 2.055, 0.290)]
        r.append(A.medaillon((0, s * (2.055 - 0.252), 0.195), (0, -s, 0), 0.066, rivets=4))
        # sabot de cuivre à frise autour des trois côtes
        c = np.array([(-0.185, 1.90), (0.185, 1.90), (0.200, 1.93), (0.200, 2.09), (0.115, 2.185), (-0.115, 2.185), (-0.200, 2.09), (-0.200, 1.93)]) * [1, s]
        c = c if s > 0 else c[::-1]
        r.append(A.ceinture(c, 0.440, 0.150, "Metal:tole_c1", 0.005, rivets=()))
        r.append(A.bandeau_montant(c, 0.545, "Metal:frise_c1", ep=0.008, jonc=0.0065))
        for z in (1.18, 1.98):                                                                       # ligatures et cercles jumeaux
            w = 0.044 if z < 1.5 else 0.036
            y1 = 2.05 if z < 1.5 else 2.045
            q = np.array([(-0.170, y1 - 0.085), (0.170, y1 - 0.085), (0.175, y1 + 0.070), (0.058, y1 + 0.215), (-0.058, y1 + 0.215), (-0.175, y1 + 0.070)]) * [1, s]
            q = q if s > 0 else q[::-1]
            r += [A.ceinture(q, z, w, "Metal:feuillard_c1", 0.005, rivets=(0,)), A.ceinture(q, z + 0.075, w, "Metal:feuillard_c1", 0.005, rivets=(0,))]
        for i, z in enumerate(np.linspace(0.78, 2.72, 9)):                                           # barreaux chevillés entre les deux côtes
            y = np.interp(z, [p[1] for p in f], [p[0] for p in f])
            x0 = 0.125 - 0.004 * i
            r.append(A.tube([(-x0, s * y, z), (0, s * (y - 0.004), z + 0.004), (x0, s * y, z)], 0.0165, "Bois:fut1", 8, haut=(0, 0, 1), tour=0.4))
            for x in (-1, 1):
                r.append(A.cheville((x * (0.158 - 0.004 * i), s * y, z), (x, 0, 0), 0.0100, 0.006))
        r.append(A.gravee((0, s * 1.945, 1.52), (0, -s, 0), 0.150))
        r.append(A.nervure(0, 0.030, 0.012, 0.030, 0.012, [(0, s * 1.957, 1.40), (0, s * 1.957, 1.64)], "equarri", 0.2, c=0.002))
        # la lanterne pend sous l'arc, plus haut que les têtes : une seule par pied
        o = np.array([0, s * 1.50, 3.46])
        r.append(A.tube([(-0.11, o[1], o[2]), (0, o[1], o[2] + 0.004), (0.11, o[1], o[2])], 0.0125, "Metal:jonc_c1", 8, haut=(0, 0, 1)))
        q, ft = lampe_cardan(A, o + [0, 0, 0.012], 0.42, 0.126, 0.05 if s > 0 else 0.12, 15)
        r.append(q)
        feux.append(ft)
        # une fissure recollée
        q = [(0.120 + 0.050, s * (2.030 + 0.010 * math.sin(3 * t)), 1.32 + 0.36 * t) for t in np.linspace(0, 1, 8)]
        r.append(A.seve(q, 0.0105, normale=(1, 0, 0), goutte=0.10))
    # treize écailles de mue, comme les treize marées : le bas de chacune couvre le haut de la suivante
    dos = courbe([(0, y, z) for y, z in f[2:]], 0.02)
    dos = np.concatenate([dos * [1, -1, 1], dos[::-1][1:]])
    k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(dos, axis=0), axis=1))])
    pas = k[-1] / 13.0
    for i in range(13):
        a = pas * (i + 0.5)
        o = np.array([np.interp(a, k, dos[:, c]) for c in range(3)])
        t = unit(np.array([np.interp(a + 0.05, k, dos[:, c]) - np.interp(a - 0.05, k, dos[:, c]) for c in range(3)]))
        n = np.cross([1.0, 0, 0], t)                                                               # vers le dehors de l'arc
        n = n * np.sign(n @ (o - [0, 0, 2.6]))
        haut = t if i < 6 else -t if i > 6 else t                                                  # vers la clé
        penche = 0.0 if i == 6 else 9.0
        w = 0.245 + 0.075 * math.cos((i - 6) / 6 * math.pi / 2)
        e = A.ecaille(w, "Metal:ecaille_c1" if i == 6 else ("Terre:ecaille1", "Terre:ecaille2", "Terre:ecaille3")[(i * 2) % 3], bombe=0.26, ep=0.055, segments=22, lobes=6, creux=0.05, ry=pas * (0.72 if i != 6 else 0.62), tourne=math.pi / 2)
        e = e.rx(penche)                                                                           # le bas se relève au-dessus de la voisine
        x = np.cross(haut, n)
        e = e.pose(np.column_stack([x, haut, n, o + n * (0.052 + (0.030 if i == 6 else 0.010))]))
        r.append(e)
        if i != 6:
            for c in (-1, 1):
                r.append(A.clou(o + n * (0.052 + 0.010 + 0.26 * w * 0.70) + x * c * 0.42 * w - haut * 0.20 * pas, n + 0.35 * c * x, 0.0125, "c", segments=8))
    r.append(A.tour([(0.070, -0.02), (0.052, 0.012), (0.026, 0.030), (0.016, 0.075), (0.027, 0.100), (0.021, 0.118), (0.0, 0.235)], "Metal:tole_c1", 14, v=(0.1, 0.8)).deplace(0, 0, 4.480))
    for s in (-1, 1):
        r.append(A.poutre((-0.13, s * 0.27, 4.268), (0.13, s * 0.27, 4.268), 0.050, 0.060, "equarri", 0.006, pas=0.2))
    c = np.array([0, 0, 4.055])
    r.append(A.chaine([c + [0, 0, 0.255], c + [0, 0, 0.150]], 0.055, 0.0050, "Metal:jonc_c1", 5, 3))
    r.append(A.anneau(0.142, 0.0095, segments=34, cotes=8, manque=0.10).rx(90).rz(90).deplace(*c))
    r.append(A.anneau(0.118, 0.0080, segments=30, cotes=8).rx(90).deplace(*c))
    r.append(A.tour(galbe([(0.0, -0.105), (0.052, -0.075), (0.068, -0.030), (0.048, 0.030), (0.018, 0.078), (0.0, 0.110)], 0.020), "Terre:seve1", 20, v=(1.0, 0.0)).deplace(*c))
    r.append(A.tour([(0.024, 0.066), (0.030, 0.074), (0.020, 0.094), (0.0085, 0.125), (0.0, 0.128)], "Metal:tole_c1", 12, v=(0.1, 0.6)).deplace(*c))
    feux.append(feu(c, 0.55, 5.5))
    # ce qui pend entre les épaules
    y = np.linspace(-1.62, 1.62, 37)
    zf = lambda t: 3.18 - 0.46 * (1 - (t / 1.62) ** 2) + 0.20 * (t / 1.62) ** 2
    for x in ((-0.115, 0.115) if v == "fanions" else (0.0,)):
        p = np.column_stack([np.full(37, x) + 0.01 * np.sin(4 * y), y, zf(y) + 0.02 * np.sin(5 * y + 9 * x)])
        r.append(A.corde(p[::2], 0.0055, "Etoffe:corde2", 5, pas=0.12))
        if v == "fanions":
            T = ("Etoffe:garance1", "Etoffe:ivoire1", "Etoffe:indigo1", "Etoffe:ivoire1")
            for i, j in enumerate(range(2 if x < 0 else 4, 35, 4)):
                o, h = p[j], A.u(0.21, 0.27)
                a = np.linspace(-0.5, 0.5, 5)
                t = np.linspace(0, 1, 6)
                G = np.array([[(o[0] + 0.026 * math.sin(3.2 * u_ + 2.5 * q + i) * q, o[1] + u_ * 0.175 * (1 - 0.92 * q), o[2] - 0.004 - h * q - 0.004 * math.cos(6 * u_)) for u_ in a] for q in t])
                r.append(A.tenture(G, [T[(i + (x > 0)) % 4]], h, vent=np.repeat((0.10 + 0.85 * t ** 1.2)[:, None], 5, 1), teinte=A.u(0.35, 0.85)))
        else:                                                                                        # chapelet de flotteurs, d'écailles et de coquilles que le vent fait tinter
            for i, j in enumerate(range(3, 35, 3)):
                o, h = p[j], (0.16, 0.30, 0.22, 0.38, 0.19)[i % 5]
                r.append(A.corde([o, o - [0, 0, h]], 0.0022, "Etoffe:filin1", 4, bouts=False).masque(VENT, 0.25))
                for q in range(1 + i % 3):
                    e = A.ecaille(0.038 - 0.006 * q, A.choix("Terre:ecaille1", "Terre:ecaille2", "Metal:ecaille_c1"), bombe=0.30, ep=0.10, segments=10, lobes=5).rx(90).rz(A.u(-40, 40)).deplace(*(o - [0, 0, h - 0.075 * q]))
                    r.append(e.masque(VENT, 0.25))
    corps = [c_boite(0, s * 2.055, 0, 0.74, 0.60, 0.34) for s in (-1, 1)] + [c_barre((0, s * 2.05, 0.3), (0, s * 2.05, 2.4), 0.17) for s in (-1, 1)] + [c_barre((0, s * 2.03, 2.4), (0, s * 1.46, 3.62), 0.15) for s in (-1, 1)] + [c_barre((0, s * 1.46, 3.62), (0, 0, 4.33), 0.12) for s in (-1, 1)]
    return Produit(joint(r), corps, feux)
