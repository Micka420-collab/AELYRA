"""Les petites plantes d'Ostrelle : jardins, haies, potagers, et ce qui pend ou s'accroche aux parois.

Repère : mètres, z vers le haut, façade vers -Y, origine au sol. Deux exceptions, dites dans leur note : le rideau de lianes et la
cascade ont leur origine à la lèvre, tout en haut, parce que c'est là qu'on les pose.

Vent : le canal A du sommet des cartes de `feuillage` vaut 0 au pied et 1 à la pointe (voir la note de chaque actif).
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np

from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, lisser, rotation, unitaire
from ..commun.kit import case, courbe
from .verdure_outils import HAUT, Bouquets, Nuage, coloniser, feuiller, fut, habiller, loin, poser_libre, trier

FRONDE = (0.335, 0.0, 0.665, 0.985)         # dans la case `fougere`, la part qui ne montre que la grande fronde
SEMER = math.pi * (3 - math.sqrt(5))        # angle d'or : des pieds bien répartis sans aligner personne


# ================================================================================================ outils
def tournesol(n, rayon, alea, jeu=0.12, ry=None):
    """n pieds répartis dans une ellipse."""
    k = np.arange(n) + 0.5
    r, a = np.sqrt(k / n), k * SEMER + alea.uniform(0, 6.28)
    return np.column_stack([r * np.cos(a) * rayon, r * np.sin(a) * (ry or rayon)]) + alea.normal(0, jeu * rayon / math.sqrt(n), (n, 2))


def planter(f: Forge, pieds, azimuts, hauts, larges, penches, courbes, dessins, choix, teintes, segs=2, cadre=(0, 0, 1, 1), ciel=0.65, pied_sombre=0.50, plis=0.0, coeur=None, rayon=1.0, vent=1.0):
    """Des cartes qui montent d'un pied, penchent et se courbent. Toutes les listes ont n entrées ; angles en radians depuis la verticale.
    `plis` : la carte se plie en gouttière le long de sa nervure (deux fois plus de triangles). `ciel` : part de la verticale dans la normale,
    pour que l'herbe prenne la lumière du sol qui la porte et ne fasse pas de tache."""
    pieds = np.asarray(pieds, float)
    n = len(pieds)
    if pieds.shape[1] == 2:
        pieds = np.column_stack([pieds, np.zeros(n)])
    az, h, l = (np.broadcast_to(np.asarray(x, float), n) for x in (azimuts, hauts, larges))
    pen, cou = (np.broadcast_to(np.asarray(x, float), n) for x in (penches, courbes))
    d = np.stack([np.cos(az), np.sin(az), np.zeros(n)], 1)
    c = np.stack([-np.sin(az), np.cos(az), np.zeros(n)], 1)
    t = np.linspace(0, 1, segs + 1)
    axe = [pieds]
    haut = []
    for k in range(segs + 1):
        a = pen + cou * t[k]
        haut.append(np.cos(a)[:, None] * -d + np.sin(a)[:, None] * HAUT)           # le dessus de la carte, tourné vers le cœur
        if k < segs:
            m = pen + cou * (t[k] + t[k + 1]) / 2
            axe.append(axe[-1] + (h / segs)[:, None] * (np.sin(m)[:, None] * d + np.cos(m)[:, None] * HAUT))
    axe, haut = np.stack(axe, 1), np.stack(haut, 1)                                 # n, segs + 1, 3
    lat = c[:, None] * (l / 2)[:, None, None]
    cases = np.array([case(x) for x in dessins])[np.asarray(choix, int)]
    u0, u1 = cases[:, 0] + (cases[:, 2] - cases[:, 0]) * cadre[0], cases[:, 0] + (cases[:, 2] - cases[:, 0]) * cadre[2]
    v0, v1 = cases[:, 1] + (cases[:, 3] - cases[:, 1]) * cadre[1], cases[:, 1] + (cases[:, 3] - cases[:, 1]) * cadre[3]
    v = v0[:, None] + (v1 - v0)[:, None] * t
    creux = haut * (plis * l / 2)[:, None, None] if plis else 0
    bords = [(axe - lat + creux, u0), (axe, (u0 + u1) / 2), (axe + lat + creux, u1)] if plis else [(axe - lat, u0), (axe + lat, u1)]
    P, U, W = [], [], []
    for (A, ua), (B, ub) in zip(bords[:-1], bords[1:]):
        P.append(np.stack([A[:, :-1], B[:, :-1], B[:, 1:], A[:, 1:]], 2).reshape(-1, 4, 3))
        ua, ub = np.broadcast_to(ua[:, None], v.shape), np.broadcast_to(ub[:, None], v.shape)
        U.append(np.stack([np.stack([ua[:, :-1], v[:, :-1]], -1), np.stack([ub[:, :-1], v[:, :-1]], -1), np.stack([ub[:, 1:], v[:, 1:]], -1), np.stack([ua[:, 1:], v[:, 1:]], -1)], 2).reshape(-1, 4, 2))
        tt = np.broadcast_to(t, v.shape)
        W.append(np.stack([tt[:, :-1], tt[:, :-1], tt[:, 1:], tt[:, 1:]], 2).reshape(-1, 4))
    P, U, W = np.concatenate(P), np.concatenate(U), np.concatenate(W)
    rep = lambda x: np.tile(np.repeat(x, segs, 0), (len(bords) - 1, 1))
    coeur = np.append(pieds[:, :2].mean(0), 0.0) if coeur is None else np.asarray(coeur, float)
    face = rep(unitaire(HAUT * 0.8 + d * 0.6))
    N = unitaire(ciel * HAUT + (1 - ciel) * (0.6 * unitaire((P - coeur) / rayon) + 0.4 * face[:, None]))
    T = rep(np.asarray(teintes, float))[:, None] * (pied_sombre + (1 - pied_sombre) * W[..., None])
    poser_libre(f, P, N, U, T, vent * W ** 1.5)


def reunir(p, especes, n):
    """Les niveaux simplifiés d'un semis de fleurs : on fond toujours les deux groupes voisins de la même espèce, jusqu'à n. Rien n'est tiré à
    nouveau, donc aucune tache de couleur ne saute quand on s'éloigne. Rend les centres, le pied qui prête ses traits à chacun, et sa taille."""
    p, groupes = np.asarray(p, float), [[i] for i in range(len(p))]
    while len(groupes) > n:
        c, m = np.array([p[g].mean(0) for g in groupes]), np.array([len(g) for g in groupes], float)
        e = np.array([especes[g[0]] for g in groupes])
        cout = np.sum((c[:, None] - c[None]) ** 2, 2) * m[:, None] * m[None] / (m[:, None] + m[None])          # le critère de Ward : des groupes de taille voisine
        cout[(e[:, None] != e[None]) | np.eye(len(e), dtype=bool)] = np.inf
        i, j = sorted(np.unravel_index(int(np.argmin(cout)), cout.shape))
        if not np.isfinite(cout[i, j]):
            break
        groupes[i] += groupes.pop(j)
    c, m = np.array([p[g].mean(0) for g in groupes]), np.array([len(g) for g in groupes], float)
    chefs = np.array([g[int(np.argmin(np.linalg.norm(p[g] - q, axis=1)))] for g, q in zip(groupes, c)])
    return c, chefs, np.clip(np.sqrt(m / m.mean()), 0.75, 1.3)


def _tons(alea, n, *couleurs, jeu=(0.88, 1.0)):
    c = np.array([lineaire(x) for x in couleurs])
    return c[alea.integers(0, len(c), n)] * alea.uniform(*jeu, (n, 1))


def couvrir(alea, nuages, n, taille, dessins, poids, teintes, dedans=0.22, redresse=0.75, jeu=0.34, bas=-0.55) -> Bouquets:
    """Le feuillage d'un buisson : des cartes posées comme des bardeaux sur l'enveloppe des nuages, plus quelques-unes au cœur."""
    aire = np.array([c.rayons[0] * c.rayons[1] + c.rayons[2] * (c.rayons[0] + c.rayons[1]) for c in nuages])
    out = {x: [] for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")}
    pris = np.zeros((0, 3))
    zmin, zmax = min(c.centre[2] - c.rayons[2] for c in nuages), max(c.centre[2] + c.rayons[2] for c in nuages)
    for i in range(n):
        coeur_ = i < dedans * n
        best, note = None, -1
        for _ in range(12):
            k = int(alea.choice(len(nuages), p=aire / aire.sum()))
            c = nuages[k]
            q = unitaire(alea.normal(size=3))
            if q[2] < bas:
                q[2] *= -0.6
                q = unitaire(q)
            p = c.centre + q * c.rayons * (alea.uniform(0.35, 0.75) if coeur_ else alea.uniform(0.86, 1.0))
            if not coeur_ and any(np.sum(((p - o.centre) / o.rayons) ** 2) < 0.72 for o in nuages if o is not c):
                continue                                         # caché dans un autre nuage
            m = np.min(np.linalg.norm(pris - p, axis=1)) if len(pris) else 1.0
            if m > note:
                best, note = (k, q, p), m
        if best is None:
            continue
        k, q, p = best
        c = nuages[k]
        dehors = unitaire(q / c.rayons)
        axe = unitaire(HAUT * redresse + dehors * 0.65 + alea.normal(0, jeu, 3))
        face = unitaire(dehors + HAUT * 0.25 + alea.normal(0, jeu, 3))
        face = unitaire(face - axe * np.dot(face, axe))
        pris = np.concatenate([pris, p[None]])
        pal = teintes[c.teinte % len(teintes)]
        out["centre"].append(p), out["axe"].append(axe), out["face"].append(face), out["taille"].append(taille * alea.uniform(0.80, 1.20))
        out["dessin"].append(alea.choice(len(dessins), p=poids)), out["nuage"].append(c.centre)
        out["teinte"].append(lineaire(pal[int(alea.integers(0, len(pal)))]) * alea.uniform(0.90, 1.0))
        out["ombre"].append((0.50 if coeur_ else 0.62) + 0.38 * np.clip((p[2] - zmin) / (zmax - zmin), 0, 1))
    return trier(Bouquets(*(np.array(out[x]) for x in ("centre", "axe", "face", "taille", "dessin", "teinte", "ombre", "nuage")), tuple(dessins)))


def _enveloppe(nuages):
    lo, hi = np.min([c.centre - c.rayons for c in nuages], 0), np.max([c.centre + c.rayons for c in nuages], 0)
    return (lo + hi) / 2 * (1, 1, 0.75), (hi - lo) / 2


# ================================================================================================ buissons
VERTS = (("#FFFFFF", "#F2F6E4", "#E6EEDC"), ("#DCE8D8", "#EDF2E2", "#FFFFFF"), ("#FFFBE6", "#F0F0D2", "#FFFFFF"))
BUISSONS = {
    # Laurier des marées : dense, sombre, verni, plus haut d'un côté.
    "A": (53, [((0.05, 0.02, 0.62), (0.72, 0.66, 0.56), 0), ((-0.52, 0.18, 0.46), (0.46, 0.44, 0.42), 1), ((0.55, -0.26, 0.44), (0.44, 0.42, 0.40), 2), ((0.10, 0.10, 1.05), (0.50, 0.46, 0.36), 2), ((-0.18, -0.46, 0.38), (0.42, 0.34, 0.34), 1)],
          ("feuille_b", "feuille_b"), (0.6, 0.4), 0.52, 200, None),
    # Buisson à fleurs : bas, étalé, piqué de têtes blanches et mauves.
    "B": (59, [((0.0, 0.0, 0.42), (0.82, 0.70, 0.42), 1), ((-0.68, 0.10, 0.34), (0.50, 0.46, 0.34), 0), ((0.70, 0.16, 0.36), (0.50, 0.44, 0.36), 2), ((0.18, -0.46, 0.32), (0.52, 0.38, 0.30), 0), ((-0.22, 0.30, 0.62), (0.48, 0.42, 0.28), 2)],
          ("feuille_b",), (1.0,), 0.44, 170, ("fleur_blanche", "fleur_violette")),
}


@lru_cache(maxsize=None)
def _buisson(nom):
    graine, forme, dessins, poids, taille, n, fleurs = BUISSONS[nom]
    alea = np.random.default_rng(graine)
    nuages = [Nuage(np.array(c), np.array(r), t) for c, r, t in forme]
    return nuages, couvrir(alea, nuages, n, taille, dessins, poids, VERTS), *_enveloppe(nuages)


def buisson(d: int, nom: str) -> Forge:
    graine, _, _, _, taille, n, fleurs = BUISSONS[nom]
    f = Forge(f"SM_AEL_Buisson_{nom}", d, graine)
    nuages, b, coeur, rayon = _buisson(nom)
    alea = np.random.default_rng(graine + 1)
    longs = alea.uniform(0.55, 0.95, 7)
    if d == 0:
        f.matiere("ecorce", "#C8BEB4")
        for k, (a, l) in enumerate(zip(np.arange(7) * SEMER, longs)):
            Q = np.array([(0.05 * math.cos(a), 0.05 * math.sin(a), -0.10), (0.16 * math.cos(a), 0.16 * math.sin(a), 0.22), (0.46 * l * math.cos(a + 0.3), 0.46 * l * math.sin(a + 0.3), 0.55 * l + 0.1)])
            fut(f, lisser(Q, 4), [0.030, 0.024, 0.016, 0.006], 4, graine=k)
    f.matiere("feuillage")
    if d < 3:
        feuiller(f, b, coeur, rayon, (None, int(0.62 * n), int(0.20 * n))[d], (1.0, 1.24, 1.95)[d], bombe=0.16, plat=d > 0, part=(0.50, 0.30, 0.20))
    else:
        loin(f, b, coeur, rayon, ("feuille_b",), "#F0F4E8", etages=1, angles=(20.0, 110.0), dais=((0.76, 0.42),), gonfle=1.16, serre=1.0)
    if fleurs:                                                   # les têtes fleuries, posées sur le dessus, tournées vers la lumière : tirées une fois, puis réunies
        q = b.centre[(b.centre[:, 2] > 0.30) & (np.linalg.norm((b.centre - coeur) / rayon, axis=1) > 0.62)][:44]      # déjà rangées du plus lointain au plus proche : bien réparties
        m = len(q)
        tour, hauts, larges, penches = alea.normal(0, 0.5, m), alea.uniform(0.34, 0.46, m), alea.uniform(0.38, 0.50, m), alea.uniform(0.02, 0.45, m)
        choix, tons = (q[:, 0] + 0.6 * q[:, 1] + alea.normal(0, 0.25, m) > 0.15).astype(int), _tons(alea, m, "#FFFFFF", "#FFF4F8", "#F4F0FF")
        if d:
            loin_du_coeur = lambda x: np.linalg.norm((x - coeur) / rayon, axis=1, keepdims=True)
            q, i, gros = reunir(np.hstack([q, loin_du_coeur(q)]), choix, (0, 17, 6, 2)[d])
            q = coeur + (q[:, :3] - coeur) * q[:, 3:] / loin_du_coeur(q[:, :3])                                    # le milieu de plusieurs fleurs est sous les feuilles : on le ramène sur le dôme
            gros = gros * (0, 1.25, 1.7, 0)[d]
            tour, hauts, larges, penches, choix, tons = tour[i], hauts[i] * gros, larges[i] * gros, penches[i], choix[i], tons[i]
        if d == 3:                                               # au bout, une carte par couleur, couchée sur le dôme : sinon le buisson se fane d'un coup
            tour, hauts, larges, penches = 0.0, 0.78, 1.10, 0.60
        planter(f, q - (0, 0, (0.12, 0.17, 0.34, 0.42)[d]), np.arctan2(q[:, 1], q[:, 0]) + tour, hauts, larges, penches, 0.20, fleurs, choix, tons, 1, pied_sombre=0.80, coeur=coeur, rayon=rayon, ciel=0.45, plis=0.55 if d == 0 else 0.0)
    a = np.arange(8) / 8 * 2 * math.pi
    f.volume_convexe(np.array([(0.24 * math.cos(x), 0.24 * math.sin(x), z) for z in (0.0, 0.55) for x in a]))
    return f


# ================================================================================================ fougère, herbe, fleurs
def fougere(d: int) -> Forge:
    f = Forge("SM_AEL_Fougere", d, 61)
    alea = np.random.default_rng(61)
    f.matiere("feuillage")
    n = (12, 8, 5, 2)[d]
    az = np.arange(n) * SEMER + alea.normal(0, 0.12, n)
    k = np.arange(n) / n
    if d < 2:
        # Les frondes du dehors sont longues et retombent ; celles du cœur montent, encore jeunes.
        l = (0.92 - 0.38 * k) * alea.uniform(0.88, 1.10, n)
        planter(f, np.column_stack([np.cos(az), np.sin(az), np.zeros(n)]) * 0.05, az, l, l * 0.36, 0.62 - 0.42 * k + alea.normal(0, 0.07, n), 1.25 - 0.45 * k + alea.normal(0, 0.12, n),
                ("fougere",), np.zeros(n), _tons(alea, n, "#FFFFFF", "#F2F4DC", "#E4ECD4") * (0.86 + 0.14 * k[:, None]), 4 if d == 0 else 2, FRONDE, ciel=0.55, pied_sombre=0.45, plis=0.28 if d == 0 else 0.0)
    elif d == 2:
        planter(f, np.zeros((n, 2)), az, 0.84, 0.46, 0.75, 0.75, ("fougere",), np.zeros(n), _tons(alea, n, "#F2F4E2"), 1, FRONDE, ciel=0.55, pied_sombre=0.5)
    else:
        _croix(f, "fougere", 1.25, 0.68, "#D8DCC6", (20.0, 140.0, 260.0), (0.02, 0.03, 0.98, 0.98), verse=55)
    return f


def _croix(f: Forge, dessin, l, h, teinte, angles=(20.0, 110.0), cadre=(0, 0, 1, 1), z=0.0, centre=(0.0, 0.0), verse=0.0):
    """Des cartes croisées : le dernier niveau des petites plantes. `verse` les couche en gerbe, en degrés : debout, elles n'ont plus rien à montrer d'en haut."""
    f.matiere("feuillage")
    u0, v0, u1, v1 = case(dessin)
    u0, u1, v0, v1 = u0 + (u1 - u0) * cadre[0], u0 + (u1 - u0) * cadre[2], v0 + (v1 - v0) * cadre[1], v0 + (v1 - v0) * cadre[3]
    P, U, W = [], [], []
    for a in np.radians(angles):
        e = np.array([math.cos(a), math.sin(a)]) * l / 2
        c = np.asarray(centre, float)
        b = c + np.array([-e[1], e[0]]) * (2 / l) * h * math.sin(math.radians(verse))
        haut = z + h * math.cos(math.radians(verse))
        P.append([(*(c - e), z), (*(c + e), z), (*(b + e), haut), (*(b - e), haut)])
        U.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        W.append((0, 0, 1, 1))
    P, U, W = np.array(P), np.array(U), np.array(W, float)
    N = unitaire(HAUT + 0.5 * unitaire(P - (*centre, z)))
    poser_libre(f, P, N, U, lineaire(teinte) * (0.55 + 0.45 * W[..., None]), W)


def herbe_touffe(d: int) -> Forge:
    f = Forge("SM_AEL_Herbe_Touffe", d, 67)
    alea = np.random.default_rng(67)
    if d == 3:
        _croix(f, "herbe_a", 1.10, 0.62, "#ECEAD8", (20.0, 140.0, 260.0), verse=35)
        return f
    f.matiere("feuillage")
    n = 16
    p = tournesol(n, 0.34, alea)
    tour, r = alea.normal(0, 0.45, n), np.hypot(p[:, 0], p[:, 1]) / 0.34
    hauts, larges, choix, tons = alea.uniform(0.40, 0.66, n) * (1 - 0.18 * r), alea.uniform(0.46, 0.62, n), alea.random(n) < 0.32, _tons(alea, n, "#FFFFFF", "#F4F4DA", "#E2ECD6", "#FFF6DC")
    if d:
        p, i, gros = reunir(p, choix, (0, 8, 4)[d])
        r, tour, hauts, larges, choix, tons = np.hypot(p[:, 0], p[:, 1]) / 0.34, tour[i] * (0, 1, 0)[d], hauts[i] * (0, 1.07, 1.16)[d], larges[i] * (0, 1.32, 2.15)[d] * gros, choix[i], tons[i]
    planter(f, np.column_stack([p, np.full(len(p), -0.03)]), np.arctan2(p[:, 1], p[:, 0]) + tour, hauts, larges, 0.05 + 0.30 * r, 0.35 + 0.30 * r, ("herbe_a", "herbe_b"), choix, tons, 2 if d == 0 else 1, ciel=0.80, pied_sombre=0.42, rayon=0.5)
    return f


def massif_fleurs(d: int) -> Forge:
    """Un massif ovale de 2 m sur 1,3 : un dos de terre, un ourlet de galets, des fleurs par nappes de couleur."""
    f = Forge("SM_AEL_Massif_Fleurs", d, 71)
    alea = np.random.default_rng(71)
    rx, ry = 0.98, 0.64
    bosse = lambda x, y: 0.15 * np.clip(1 - (x / rx) ** 2 - (y / ry) ** 2, 0, 1) ** 0.7 - 0.02
    if d < 3:
        f.matiere("terre", "#D8CFC6")
        _tertre(f, rx, ry, bosse, *((14, 3), (10, 2), (6, 1))[d])
    # Tout est tiré pour le premier niveau, puis réuni pour les autres.
    galets = [(2 * math.pi * (i + alea.uniform(-0.2, 0.2)) / 17, alea.uniform(0.075, 0.115), alea.uniform(-20, 20), ("#E6DDCB", "#D3CFC6", "#F2EADA", "#C9C2B4")[i % 4]) for i in range(17)]
    for a, r, tour, ton in galets if d == 0 else galets[::2] if d == 1 else ():
        r *= 1 if d == 0 else 1.5
        f.matiere("calcaire_lisse", ton, mousse=0.35)
        with f.repere((rx * 1.02 * math.cos(a), ry * 1.03 * math.sin(a), -0.01), math.degrees(a) + tour, (1.0, 1.45, 1.0)):
            f.tour([(r * 1.0, 0.0), (r * 0.86, r * 0.62), (0, r * 0.95)], 7, seuil=80)
    f.matiere("feuillage", mousse=0.0)
    # Le tapis de feuilles basses, puis les fleurs. Chaque nappe a sa couleur et son foyer : un massif planté, pas des confettis.
    n = 26
    p = tournesol(n, rx * 0.90, alea, ry=ry * 0.88)
    tour, hauts, larges, choix, tons = alea.normal(0, 0.6, n), alea.uniform(0.24, 0.36, n), alea.uniform(0.34, 0.46, n), alea.random(n) < 0.35, _tons(alea, n, "#FFFFFF", "#EEF4DE")
    if d < 3:
        if d:
            p, i, gros = reunir(p, choix, (0, 12, 5)[d])
            tour, hauts, larges, choix, tons = tour[i], hauts[i] * (0, 1.2, 1.55)[d], larges[i] * (0, 1.35, 2.2)[d] * gros, choix[i], tons[i]
        planter(f, np.column_stack([p, bosse(*p.T) - 0.02]), np.arctan2(p[:, 1], p[:, 0]) + tour, hauts, larges, 0.65, 0.35, ("feuille_b", "herbe_a"), choix, tons, 1, ciel=0.7, pied_sombre=0.45, rayon=(1.0, 0.7, 0.5))
    else:                                                        # au loin, une seule carte de feuilles, à plat
        u0, v0, u1, v1 = case("feuille_b")
        P = np.array([[(-1.08, -0.72, 0.10), (1.08, -0.72, 0.10), (1.08, 0.72, 0.10), (-1.08, 0.72, 0.10)]])
        poser_libre(f, P, np.broadcast_to(HAUT, P.shape), np.array([[(u0, v0), (u0, v1), (u1, v1), (u1, v0)]]), np.broadcast_to(lineaire("#D2D8C4"), P.shape), np.full((1, 4), 0.2))
    foyers = np.array([(-0.62, 0.05), (-0.18, 0.30), (0.02, -0.24), (0.48, 0.18), (0.66, -0.16)])
    especes = ("lavande", "fleur_blanche", "fleur_jaune", "fleur_violette", "fleur_blanche")
    n = 50
    p = tournesol(n, rx * 0.86, alea, 0.35, ry=ry * 0.84)
    k = np.argmin(np.linalg.norm(p[:, None] - foyers[None] + alea.normal(0, 0.05, (n, 5, 2)), axis=2), 1)
    az, hauts, larges, penches, tons = alea.uniform(0, 6.28, n), np.array([0.58, 0.44, 0.36, 0.50, 0.38])[k] * alea.uniform(0.85, 1.18, n), alea.uniform(0.34, 0.44, n), alea.uniform(0.02, 0.30, n), _tons(alea, n, "#FFFFFF", "#FFFFFF", "#F6F2F6")
    if d:
        p, i, gros = reunir(p, k, (0, 22, 9, 5)[d])                       # au bout, une carte par nappe : aucune couleur ne s'éteint
        az, hauts, larges, penches, k, tons = az[i], hauts[i] * (0, 1.08, 1.17, 1.25)[d], larges[i] * (0, 1.4, 2.3, 2.9)[d] * gros, penches[i], k[i], tons[i]
        if d == 3:
            az, penches = 0.6 + np.arange(len(p)) * SEMER, 0.35
    planter(f, np.column_stack([p, bosse(*p.T) - 0.02]), az, hauts, larges, penches, 0.25, especes, k, tons, 2 if d == 0 else 1, ciel=0.72, pied_sombre=0.55, rayon=(1.0, 0.7, 0.5), plis=0.55 if d == 0 else 0.0)      # pliées, elles ne se réduisent jamais à un trait
    return f


def _tertre(f: Forge, rx, ry, hauteur, m, k, uv=1.0, teinte=None):
    """Un petit relief ovale en anneaux, normales tirées de `hauteur(x, y)`."""
    a = np.arange(m + 1) / m * 2 * math.pi
    r = np.concatenate([np.linspace(1.0, 0.25, k), [0.0]]) if k > 1 else np.array([1.0, 0.0])
    A, R = np.meshgrid(a, r, indexing="ij")
    X, Y = R * np.cos(A) * rx, R * np.sin(A) * ry
    e = 1e-3
    P = np.stack([X, Y, hauteur(X, Y)], -1)
    N = unitaire(np.stack([-(hauteur(X + e, Y) - hauteur(X - e, Y)) / (2 * e), -(hauteur(X, Y + e) - hauteur(X, Y - e)) / (2 * e), np.ones_like(X)], -1))
    T = np.stack([X, Y], -1) * uv
    q = lambda z: np.stack([z[:-1, :-1], z[1:, :-1], z[1:, 1:], z[:-1, 1:]], 2)
    C = None if teinte is None else teinte(X, Y)
    c = q(C) if C is not None else None
    P, N, T = q(P), q(N), q(T)
    if k > 1:
        f.poser(*(z[:, :-1].reshape(-1, 4, z.shape[-1]) for z in (P, N, T)), teinte=None if c is None else c[:, :-1].reshape(-1, 4, 3))
    f.poser(*(z[:, -1][:, [0, 1, 2]] for z in (P, N, T)), teinte=None if c is None else c[:, -1][:, [0, 1, 2]])


# ================================================================================================ haie et potager
def haie(d: int) -> Forge:
    """Un module de 2 m, taillé à la main : il se répète le long d'une allée. L'âme sombre arrête la lumière, les cartes font le bord."""
    f = Forge("SM_AEL_Haie", d, 73)
    alea = np.random.default_rng(73)
    L, E, H = 2.0, 0.60, 1.10
    f.matiere("herbe", ("#39452C", "#4A5A38", "#5A6C44", "#6E8052")[d])        # plus loin, les jours se referment : l'âme s'éclaircit
    f.boite((0, 0, (0.46 if d < 3 else 0.52) * H), (L - (0.26, 0.30, 0.42, 0.0)[d], E * (0.80, 0.62, 0.62, 1.10)[d], (0.88 if d < 3 else 1.04) * H), sans=("-z",), haut=(1.0, 0.86))
    f.matiere("feuillage")
    C, F, A, S, O = [], [], [], [], []
    def rang(n, m, fonction):
        for i in range(n):
            for j in range(m):
                p, nrm = fonction((i + 0.5 + alea.uniform(-0.28, 0.28)) / n, (j + 0.5 + alea.uniform(-0.25, 0.25)) / m)
                nrm = unitaire(np.asarray(nrm, float) + alea.normal(0, (0.24, 0.20, 0.08, 0)[d], 3))
                axe = unitaire(HAUT * (1 if abs(nrm[2]) < 0.8 else 0.2) + alea.normal(0, 0.45, 3))
                axe = unitaire(axe - nrm * np.dot(axe, nrm))
                C.append(p), F.append(nrm), A.append(axe), O.append(0.52 + 0.48 * np.clip(p[2] / H, 0, 1))
    cote = lambda s: lambda u, v: (np.array([(u - 0.5) * L, s * E * (0.44 - 0.05 * v), 0.06 + v * (H - 0.10)]), (0, s, 0.12))
    if d < 3:
        n, m = ((9, 5), (6, 4), (4, 2))[d]
        rang(n, m, cote(-1)), rang(n, m, cote(1))
        rang(n, (2, 1, 1)[d], lambda u, v: (np.array([(u - 0.5) * L, (v - 0.5) * E * 0.75, H - 0.05 + 0.03 * math.sin(7 * u)]), (0, 0, 1)))
        for s in (-1, 1):                                        # les bouts, pour la dernière haie d'un rang
            rang(2 if d == 0 else 1, (3, 2, 1)[d], lambda u, v, s=s: (np.array([s * (L / 2 - 0.02), (u - 0.5) * E * 0.7, 0.10 + v * (H - 0.18)]), (s, 0, 0.1)))
        n = len(C)
        t = np.array([0.46, 0.68, 1.06])[d] * alea.uniform(0.90, 1.12, n)
        if d == 2:                                                # le dessus et les deux bouts : une carte à la largeur de la haie
            t[np.abs(np.array(F)[:, 1]) < 0.5] *= 0.80
            C[-2:] = [np.array([p[0], 0.0, 0.52]) for p in C[-2:]]
        b = Bouquets(np.array(C), np.array(A), np.array(F), t, (alea.random(n) < 0.25).astype(int), _tons(alea, n, "#FFFFFF", "#EEF2DC", "#E2EAD6"), np.array(O), np.array(C) - np.array(F) * 0.3, ("feuille_b", "lierre"))
        lo = np.array([-L / 2 - 0.06, -E / 2 - 0.08, 0.0])
        plat = np.sqrt(np.clip(1 - b.face ** 2, 0, 1))            # la place que prend une carte le long d'un axe : nulle si elle lui fait face
        for k in range(3):                                       # rien ne sort du module : les voisines se touchent sans se percer
            marge = (0.42 * t * plat[:, 0], 0 * t, 0.40 * t * plat[:, 2])[k]
            b.centre[:, k] = np.clip(b.centre[:, k], lo[k] + marge, np.maximum((-lo[k] if k < 2 else H + 0.30) - marge, lo[k] + marge))
        feuiller(f, b, np.array([0, 0, 0.35 * H]), np.array([L * 1.4, E * 0.6, H * 0.8]), bombe=0.14, plat=d > 0, part=(0.45, 0.15, 0.40))
    else:
        # Le cœur plein de la case, sans ses coins vides ; les cartes débordent l'âme de tous côtés, comme les feuilles du niveau d'avant.
        u0, v0, u1, v1 = case("lierre")
        u0, u1, v0, v1 = u0 + 0.14 * (u1 - u0), u0 + 0.86 * (u1 - u0), v0 + 0.16 * (v1 - v0), v0 + 0.90 * (v1 - v0)
        carre = lambda a, b: np.array([[(u0, v0), (u0 + a * (u1 - u0), v0), (u0 + a * (u1 - u0), v0 + b * (v1 - v0)), (u0, v0 + b * (v1 - v0))]])
        x, h, ton = L / 2 + 0.03, 1.10 * H, "#F0F6E6"
        for s in (-1, 1):
            P = np.array([[(-x, s * E * 0.62, 0), (x, s * E * 0.62, 0), (x, s * E * 0.55, h), (-x, s * E * 0.55, h)]])
            poser_libre(f, P, np.broadcast_to(unitaire((0, s, 0.5)), P.shape), carre(1, 0.64), np.broadcast_to(lineaire(ton), P.shape), np.array([[0, 0, 1, 1]]))
            P = np.array([[(s * x, -E * 0.62, 0), (s * x, E * 0.62, 0), (s * x, E * 0.55, h), (s * x, -E * 0.55, h)]])
            poser_libre(f, P, np.broadcast_to(unitaire((s, 0, 0.5)), P.shape), carre(0.38, 0.64), np.broadcast_to(lineaire(ton), P.shape), np.array([[0, 0, 1, 1]]))
        P = np.array([[(-x, -E * 0.58, h), (x, -E * 0.58, h), (x, E * 0.58, h), (-x, E * 0.58, h)]])
        poser_libre(f, P, np.broadcast_to(HAUT, P.shape), carre(1, 0.38), np.broadcast_to(lineaire("#F8FBF0"), P.shape), np.ones((1, 4)))
    f.volume((0, 0, H / 2), (L, E * 0.85, H))
    return f


def _chou(f: Forge, alea, p, r, vert):
    """Un chou : des feuilles rondes, ourlées, qui se recouvrent autour d'une pomme serrée. En toile teintée : l'atlas n'a pas de chou."""
    c0, c1 = lineaire(vert), lineaire("#EEF4DE")

    def limbe(U, v, a, large, ouvre, l, z, frise):
        """Un point de feuille : `U` de -1 à 1 en travers, `v` du pied au bord. Elle s'ouvre en montant, son bord verse et ondule."""
        s_ = l * r * (v - 0.26 * v * v * U * U)
        t = ouvre * (0.45 + 0.55 * v) + 0.30 * v ** 3
        dehors = 0.26 * r + s_ * np.sin(t) - 0.08 * r * U * U * v
        haut = z * r + s_ * np.cos(t) + 0.10 * r * U * U * v + frise * r * np.sin(6.5 * U + 9 * a) * v * v
        b = a - U * large * l * r * (0.42 + 0.58 * np.sin(np.pi * (0.10 + 0.62 * v))) / np.maximum(dehors, 0.42 * r)
        return dehors * np.cos(b), dehors * np.sin(b), haut

    with f.repere(p, alea.uniform(0, 360)):
        f.matiere("toile", vert)
        f.tour([(0.40 * r, 0.10 * r), (0.54 * r, 0.42 * r), (0.38 * r, 0.76 * r), (0, 0.90 * r)], 14 if f.detail else 9, seuil=80)
        if f.detail:                                             # une seule coupe festonnée : cinq feuilles à deux coins, un creux entre elles
            feston = lambda u: np.cos(10 * np.pi * u - np.pi / 3)
            f.nappe(lambda u, v: limbe(0 * u, v * (0.93 + 0.12 * feston(u)), -2 * np.pi * u, 0, 0.84 + 0.10 * feston(u), 1.08, 0.0, 0.0), 15 * (1 + f.detail), 2 * (1 + f.detail),
                    teinte=lambda u, v: c0 * ((0.45 + 0.55 * v) * (0.86 + 0.20 * feston(u)))[..., None])
            return
        for n, ouvre, l, z in ((6, 0.86, 1.08, 0.0), (5, 0.44, 0.88, 0.10)):
            for k in range(n):
                a, e = 2 * math.pi * (k + 0.5 * (n == 5)) / n + alea.normal(0, 0.09), ouvre + alea.normal(0, 0.07)
                nervure = lambda u, v: (c0 * (0.42 + 0.58 * v[..., None])) * (1 - 0.25 * (np.abs(u - 0.5) < 0.1))[..., None] + c1 * 0.26 * ((np.abs(u - 0.5) < 0.1) * (1 - 0.6 * v))[..., None]
                f.nappe(lambda u, v, a=a, e=e, l=l, z=z: limbe(2 * u - 1, v, a, 0.66, e, l, z, 0.055), 4, 3, teinte=nervure)


def _courge(f: Forge, alea, p, r, teinte):
    """Une courge à côtes, couchée de guingois : ronde de flanc, creusée au pédoncule."""
    lobes = 8
    m = lobes * (2 if f.detail == 0 else 1)
    b = rotation((1, 0.3, 0), alea.uniform(-0.30, 0.30))
    a, h = np.linspace(0, 2 * math.pi, m + 1), np.radians((-90, -52, -18, 16, 46, 70, 90) if f.detail == 0 else (-90, -30, 25, 90))
    A, H = np.meshgrid(a, h, indexing="ij")
    cotes = 1 - 0.13 * (0.5 - 0.5 * np.cos(lobes * A)) * (f.detail == 0)          # un creux entre deux côtes
    R = r * np.cos(H) ** 0.72 * cotes
    P = np.stack([R * np.cos(A), R * np.sin(A), 0.70 * r * np.sin(H) - 0.16 * r * np.exp(-(R / (0.30 * r)) ** 2) * (H > 0)], -1)
    N = unitaire(np.stack([np.cos(A) * np.cos(H), np.sin(A) * np.cos(H), 1.5 * np.sin(H)], -1) + (0, 0, 1e-6))
    q = lambda z: np.stack([z[:-1, :-1], z[1:, :-1], z[1:, 1:], z[:-1, 1:]], 2).reshape(-1, 4, z.shape[-1])
    with f.repere(p, base=b @ rotation("z", alea.uniform(0, 6.28))):
        f.matiere("toile", teinte)
        ton = (0.52 + 0.48 * ((cotes - 0.87) / 0.13)) if f.detail == 0 else np.full_like(cotes, 0.80)
        f.poser(q(P), q(N), q(np.stack([A * r, H * r], -1)), teinte=q(lineaire(teinte) * (ton * (0.70 + 0.30 * (H > -0.6)))[..., None]))
        if f.detail < 2:
            f.matiere("toile", "#8E9A5E")
            fut(f, [(0, 0, 0.48 * r), (0.02, 0, 0.78 * r), (0.08, 0.02, 0.98 * r), (0.09, 0.0235, 0.98 * r + 0.006)], [0.034, 0.022, 0.026, 0.002], 5)


def _arrosoir(f: Forge, p, tour=0.0):
    """L'arrosoir d'éclisse : une lame de bois cintrée à la vapeur, deux cercles sombres, un bec de roseau, une anse ployée."""
    clair, sombre = "#E8CDA4", "#7A5C42"
    with f.repere(p, tour):
        f.matiere("bois_clair", clair, mousse=0.0)
        f.tour([(0.0, 0.004), (0.118, 0.0), (0.124, 0.02), (0.116, 0.225), (0.102, 0.225), (0.100, 0.17), (0.0, 0.165)], 14, seuil=50)
        f.tube([(0.10, 0, 0.055), (0.22, 0, 0.13), (0.34, 0, 0.265)], [0.022, 0.017, 0.014], 7, lisse=6)
        f.matiere("bois_clair", sombre)
        for z in (0.045, 0.180) if f.detail == 0 else (0.18,):
            e = 0.1235 - 0.036 * z
            f.tour([(e - 0.004, z - 0.016), (e + 0.007, z - 0.014), (e + 0.007, z + 0.014), (e - 0.004, z + 0.016)], 14, seuil=50)
        f.tour([(0.012, 0.0), (0.038, 0.034), (0.034, 0.046), (0, 0.050)], 9, centre=(0.332, 0, 0.255), base=rotation("y", math.radians(52)))
        f.matiere("bois_clair", clair)
        f.tube([(-0.108, 0, 0.17), (-0.150, 0, 0.30), (-0.02, 0, 0.395), (0.085, 0, 0.335), (0.106, 0, 0.18)], 0.0105, 6, lisse=12)
        f.matiere("feuillage", mousse=0.0)


def potager(d: int) -> Forge:
    """Un carré de 3 m sur 2 : bordure de planches, quatre rangs, deux tipis de haricots, l'arrosoir posé au bord."""
    f = Forge("SM_AEL_Potager", d, 79)
    alea = np.random.default_rng(79)
    L, P_, H = 3.0, 2.0, 0.24
    e = 0.05
    if d == 3:                                                   # à cent mètres : une caisse ouverte, et une croix de verdure par tipi
        x, y = L / 2, P_ / 2
        f.matiere("bois_clair", "#C4AB8C")
        for (x0, y0), (x1, y1) in (((-x, -y), (x, -y)), ((x, -y), (x, y)), ((x, y), (-x, y)), ((-x, y), (-x, -y))):
            f.polygone([(x0, y0, -0.03), (x1, y1, -0.03), (x1, y1, H), (x0, y0, H)])
        f.matiere("bois_clair", "#9AA068")                       # la terre et ses rangs, fondus
        f.polygone([(-x, -y, H), (x, -y, H), (x, y, H), (-x, y, H)])
        for x in (-0.86, 0.36):
            _croix(f, "feuille_b", 0.66, 1.62, "#D6DEC8", z=H, centre=(x, 0.58))
        f.volume((0, 0, 0.17), (L, P_, 0.34))
        return f
    f.matiere("bois_clair", "#D9C2A6", mousse=0.35)
    for s in (-1, 1):
        f.boite((0, s * (P_ / 2 - e / 2), H / 2 - 0.03), (L, e, H + 0.06), 0.010, "x")
        f.boite((s * (L / 2 - e / 2), 0, H / 2 - 0.03), (e, P_ - 2 * e, H + 0.05), 0.010, "y")
    if d < 2:
        f.matiere("bois_clair", "#B99F84")
        for x in (-1, 1):
            for y in (-1, 1):
                f.boite((x * (L / 2 - e - 0.03), y * (P_ / 2 - e - 0.03), H / 2 + 0.03), (0.06, 0.06, H + 0.14), 0.008, "z")
    f.matiere("terre", "#C9BCB0", mousse=0.0)
    sillon = lambda y: 0.035 * np.cos((y + 0.72) / 0.48 * 2 * math.pi)
    f.nappe(lambda u, v: ((u - 0.5) * (L - 2 * e), (v - 0.5) * (P_ - 2 * e), H - 0.055 + sillon((v - 0.5) * (P_ - 2 * e)) + 0.008 * np.sin(17 * u + 9 * v)), 4 if d < 2 else 1, (16, 16, 8)[d])
    sol = H - 0.03
    rangs = (-0.72, -0.24, 0.24, 0.72)
    choux = np.array([-1.22, -0.78, -0.33, 0.14])
    if d == 2:                                                   # de loin, un chou est une carte : une matière de moins
        f.matiere("feuillage", mousse=0.0)
        planter(f, np.column_stack([np.repeat(choux, 2), np.full(8, rangs[0]), np.full(8, sol - 0.03)]), np.arange(8) * math.pi / 2, np.full(8, 0.27), np.full(8, 0.44), np.full(8, 0.35), np.full(8, 0.2),
                ("lierre",), np.zeros(8, int), _tons(alea, 8, "#F4FFE8", "#E4F4EC"), 1, ciel=0.7, pied_sombre=0.6, vent=0.1)
    if d < 2:
        for x in choux:
            _chou(f, alea, (x + alea.normal(0, 0.02), rangs[0] + alea.normal(0, 0.02), sol - 0.02), alea.uniform(0.165, 0.20), ("#A9C795", "#8FB59A")[int(alea.integers(0, 2))])
        for x, y, r, t in ((0.78, -0.66, 0.175, "#E8813A"), (1.18, -0.78, 0.13, "#D9A04A")):
            _courge(f, alea, (x, y, sol + 0.60 * r), r, t)
    f.matiere("feuillage", mousse=0.0)
    # Fanes de carottes, salades montées, poireaux : trois rangs de cartes.
    n = (13, 7, 4)[d]
    x = np.linspace(-1.30, 1.30, n) + alea.normal(0, 0.03, n)
    planter(f, np.column_stack([np.repeat(x, 2), np.full(2 * n, rangs[1]) + alea.normal(0, 0.02, 2 * n), np.full(2 * n, sol)]), alea.uniform(0, 6.28, 2 * n), alea.uniform(0.24, 0.34, 2 * n), 0.13 * (1, 1.6, 2.6)[d], alea.uniform(0.10, 0.45, 2 * n), 0.7,
            ("fougere",), np.zeros(2 * n), _tons(alea, 2 * n, "#FFFFFF", "#F4F6D8"), 2 if d == 0 else 1, FRONDE, ciel=0.7, pied_sombre=0.6, vent=0.6)
    m = (22, 11, 6)[d]
    x = np.linspace(-1.30, 0.60, m)
    planter(f, np.column_stack([x, np.full(m, rangs[2]) + alea.normal(0, 0.03, m), np.full(m, sol)]), np.arange(m) * SEMER, alea.uniform(0.22, 0.32, m) * (1, 1.1, 1.2)[d], alea.uniform(0.26, 0.32, m) * (1, 1.4, 2.2)[d], 0.35, 0.5,
            ("feuille_b", "herbe_a"), alea.random(m) < 0.3, _tons(alea, m, "#FFFFF0", "#F0F8D8"), 1, ciel=0.7, pied_sombre=0.55, vent=0.5)
    # Les tipis : trois perches liées, des haricots qui grimpent autour.
    for k, x in enumerate((-0.86, 0.36)):
        som = np.array([x, rangs[3] - 0.14, sol + 1.42])
        pieds = [np.array([x + 0.32 * math.cos(a), rangs[3] - 0.14 + 0.20 * math.sin(a), sol - 0.06]) for a in (0.5, 2.6, 4.7)]
        f.matiere("bois_clair", "#C8AE90")
        for q in pieds[: 3 if d < 2 else 2]:
            v = unitaire(som - q)
            f.tube([q, som + v * 0.16], [0.016, 0.011], 5, bouts=d == 0)
        if d == 0:
            f.matiere("bois_clair", "#F6E4BC")                    # la ligature d'osier
            f.tour([(0.030, -0.02), (0.036, 0.0), (0.030, 0.02)], 7, centre=som)
        f.matiere("feuillage", mousse=0.0)
        n = (24, 10, 4)[d]
        j = np.arange(n) % len(pieds)
        t = np.clip((np.arange(n) + 0.5) / n + alea.normal(0, 0.03, n), 0, 1)
        q = np.array(pieds)[j]
        axe = unitaire(som - q)
        t0 = (0.32, 0.48, 0.80)[d] * alea.uniform(0.82, 1.18, n) * (1.12 - 0.35 * t)
        c = q + (som - q) * (0.10 + 0.78 * t)[:, None]
        dehors = unitaire((c - (x, rangs[3] - 0.14, 0)) * (1, 1, 0) + alea.normal(0, 0.10, (n, 3)) * (1, 1, 0))
        A = unitaire(axe + alea.normal(0, 0.34, (n, 3)))
        F = unitaire(dehors + 0.25 * HAUT + alea.normal(0, 0.30, (n, 3)))
        F = unitaire(F - A * np.sum(A * F, 1, keepdims=True))
        b = Bouquets(c + dehors * 0.05, A, F, t0, (alea.random(n) < 0.22).astype(int), _tons(alea, n, "#FFFFFF", "#F6FADC", "#EAF2D2"), 0.72 + 0.28 * t, np.tile((x, rangs[3] - 0.14, sol + 0.5), (n, 1)), ("feuille_b", "fleur_blanche"))
        feuiller(f, b, np.array([x, rangs[3] - 0.14, sol + 0.4]), np.array([0.45, 0.40, 1.1]), bombe=0.16, plat=d > 0, part=(0.45, 0.15, 0.40))
    if d < 2:
        _arrosoir(f, (1.12, 0.62, sol + 0.01), 205)
    f.volume((0, 0, 0.17), (L, P_, 0.34))
    return f


# ================================================================================================ ce qui s'accroche et ce qui pend
BRINS = ((0.128, 0.02, 0.318, 0.62), (0.430, 0.0, 0.602, 0.52), (0.640, 0.09, 0.846, 0.62))      # dans la case `liane_a`, trois brins seuls, du bout vers l'attache


@lru_cache(maxsize=None)
def _treille():
    """Le lierre avant ses feuilles : deux pieds, leurs tiges qui gagnent le mur par colonisation d'espace, et les points où il fait touffe.

    Rend (bois, touffes, pousses) : les squelettes, les centres (x, z) du plus utile au moins utile, et les tiges fines qui montent de la crête."""
    alea = np.random.default_rng(83)
    # Une nappe, pas un cône : large au pied, haute d'un côté, basse de l'autre, à crête ondulée.
    crete = lambda x: (1.14 + 1.28 / (1 + np.exp(5.0 * (x + 0.05))) + 0.16 * np.sin(3.1 * x + 0.9) + 0.17 * np.sin(6.6 * x + 2.2)) * (1 - 0.55 * np.clip((np.abs(x) - 0.62) / 0.55, 0, 1) ** 2)
    trou = lambda x, z: np.minimum(np.hypot((x - 0.36) / 1.2, z - 0.94) - 0.29, np.hypot(x + 0.74, (z - 1.38) / 1.5) - 0.27)      # la pierre se voit encore par deux trouées
    q = np.column_stack([alea.uniform(-1.16, 1.16, 1500), alea.uniform(0.04, 2.60, 1500)])
    q = q[(q[:, 1] < crete(q[:, 0])) & (trou(q[:, 0], q[:, 1]) > 0)]
    bois, tout = [], []
    for x0, a in ((-0.36, 100.0), (0.50, 74.0)):
        mien = q[(q[:, 0] < 0.16) == (x0 < 0)]
        mur = np.column_stack([mien[:, 0], np.full(len(mien), -0.022), mien[:, 1]])
        pied = np.array([(x0, -0.022, -0.06), (x0 + 0.02, -0.022, 0.08), (x0 + 0.10 * math.cos(math.radians(a)), -0.022, 0.24)])
        P, parent = coloniser(alea, pied, [-1, 0, 1], [False, True, True], mur, pas=0.105, portee=1.5, coupe=0.17, inertie=0.6, tropisme=(0, 0, 0.10), bruit=0.16, tours=60)
        P[:, 1] = -0.022
        b = habiller(P, parent, 0.028, 0.0045, lissage=2, fixes=2)
        bois.append(b), tout.append(b.P[2:])
    tout = np.vstack(tout)[:, ::2]
    # Les touffes : le nœud le plus loin de celles déjà posées, pour que les premières suffisent aux niveaux lointains.
    d = np.hypot(tout[:, 0] + 0.35, tout[:, 1] - 0.9)
    ordre = [int(np.argmin(d))]
    d = np.hypot(*(tout - tout[ordre[0]]).T)
    while len(ordre) < min(150, len(tout)):
        k = int(np.argmax(d * (1 + 0.10 * alea.random(len(d)))))
        ordre.append(k)
        d = np.minimum(d, np.hypot(*(tout - tout[k]).T))
    # Les pousses : elles quittent la crête et les bords, et filent sur le mur nu.
    pousses = []
    for x, haut, l in ((-1.02, 128, 0.52), (-0.74, 106, 0.66), (-0.46, 84, 0.60), (-0.16, 95, 0.72), (0.14, 70, 0.62), (0.40, 103, 0.80), (0.62, 82, 0.92), (0.90, 60, 0.70), (1.02, 24, 0.48), (-1.08, 160, 0.44)):
        t = np.linspace(0, 1, 5)
        an = np.radians(haut + alea.uniform(-8, 8) + alea.uniform(-34, 34) * t)
        pas = np.column_stack([np.cos(an), np.sin(an)]) * l / 4
        z = float(crete(np.array(x))) * (0.55 if 45 > haut or haut > 145 else 1.0) - 0.20
        r = np.vstack([[(x, z)], (x, z) + np.cumsum(pas[1:], 0)])
        pousses.append(np.column_stack([np.clip(r[:, 0], -1.40, 1.40), np.clip(r[:, 1], 0.10, 2.94)]))
    return bois, tout[ordre], pousses


def _brins(f: Forge, alea, chemins, gonfle=1.0, y=-0.03, teintes=("#B9CC98", "#A9BE92", "#C9D8A6")):
    """Des tiges à feuilles espacées, couchées sur un mur : une bande par chemin (n points x, z), l'attache au premier point."""
    u0, v0, u1, v1 = case("liane_a")
    for k, q in enumerate(chemins):
        cu0, cv0, cu1, cv1 = BRINS[k % len(BRINS)]
        t = np.gradient(q, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        large = gonfle * float(np.clip(0.27 * np.sum(np.hypot(*np.diff(q, axis=0).T)), 0.13, 0.20))
        c = np.column_stack([t[:, 1], -t[:, 0]]) * large / 2 * (1 if k % 2 else -1)
        n = len(q)
        g, dr = q - c, q + c
        X = lambda r, h: np.column_stack([r[:, 0], h, r[:, 1]])
        prof = y - 0.012 * (k % 3) - 0.03 * np.linspace(1, 0, n)
        G, D = X(g, prof), X(dr, prof)
        v = v0 + (v1 - v0) * np.linspace(cv1, cv0, n)
        a, b = u0 + (u1 - u0) * cu0, u0 + (u1 - u0) * cu1
        P = np.stack([G[:-1], D[:-1], D[1:], G[1:]], 1)
        U = np.stack([np.column_stack([np.full(n - 1, w), z]) for w, z in ((a, v[:-1]), (b, v[:-1]), (b, v[1:]), (a, v[1:]))], 1)
        if k % 2:                                              # la bande retournée garde sa face vers -Y
            P, U = P[:, ::-1], U[:, ::-1]
        if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0])[1] > 0:
            P, U = P[:, ::-1], U[:, ::-1]
        N = unitaire(np.array([0, -1.0, 0.25]) + alea.normal(0, 0.10, (n - 1, 4, 3)))
        poser_libre(f, P, N, U, np.broadcast_to(_tons(alea, 1, *teintes)[0], P.shape), np.full((n - 1, 4), 0.25))


def lierre_mur(d: int) -> Forge:
    """Un panneau de lierre de 2,5 m sur 3, contre un mur en y = 0 : une nappe inégale, et des tiges qui montent encore sur la pierre nue."""
    f = Forge("SM_AEL_Lierre_Mur", d, 83)
    alea = np.random.default_rng(84)
    bois, touffes, pousses = _treille()
    if d == 0:
        f.matiere("ecorce", "#B9AEA2")
        for b in bois:
            for c in b.chaines[:2]:
                c = c[:: 4] if len(c) > 5 else c
                fut(f, b.P[c], np.maximum(b.r[c], 0.007), 4, haut=(0, -1, 0), graine=float(c[0]))
    f.matiere("feuillage")
    if d == 3:
        u0, v0, u1, v1 = case("lierre")
        P = np.array([[(-1.62, -0.05, -0.22), (1.62, -0.05, -0.22), (1.30, -0.05, 1.62), (-1.48, -0.05, 1.90)], [(-1.42, -0.07, 1.00), (1.10, -0.07, 0.85), (0.92, -0.07, 2.66), (-1.05, -0.07, 3.02)]])
        poser_libre(f, P, np.broadcast_to(unitaire((0, -1, 0.35)), P.shape), np.tile([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]], (2, 1, 1)), np.broadcast_to(lineaire("#C8D2BA"), P.shape), np.tile([[0, 0, .3, .3]], (2, 1)))
        return f
    n, t0 = ((104, 0.48), (40, 0.74), (11, 1.16))[d]
    C = np.array(touffes[:n])
    n = len(C)
    t = t0 * alea.uniform(0.80, 1.22, n) * (1.0 - 0.14 * np.clip(C[:, 1] / 2.2, 0, 1))
    C = np.column_stack([np.clip(C[:, 0], 0.50 * t - 1.52, 1.52 - 0.50 * t), -0.045 - 0.09 * alea.random(n) ** 1.6, np.clip(C[:, 1], 0.40 * t, 2.95 - 0.52 * t)])
    a = alea.normal(0, 0.75, n)                                                        # chaque touffe tourne dans le plan du mur : on ne reconnaît pas la carte
    F = unitaire(np.column_stack([alea.normal(0, 0.17, n), -np.ones(n), alea.normal(0.13, 0.15, n)]))
    A = np.column_stack([np.sin(a), np.zeros(n), np.cos(a)])
    A = unitaire(A - F * np.sum(A * F, 1, keepdims=True))
    b = Bouquets(C, A, F, t, np.zeros(n, int), _tons(alea, n, "#FFFFFF", "#EEF2DC", "#DDE8D4"), 0.62 + 0.38 * alea.random(n), C + (0, 0.4, 0), ("lierre",))
    feuiller(f, b, np.array([0, 0.9, 1.0]), np.array([2.0, 1.0, 2.2]), bombe=0.10, plat=d > 0, part=(0.45, 0.10, 0.45))
    f.lots[-1][3][..., 3] *= 0.35                                                      # plaqué au mur, il ne fait que frémir
    _brins(f, alea, [q if d == 0 else q[::2] if d == 1 else q[::4] for q in pousses[:: (1, 1, 2)[d]]], (1.0, 1.15, 1.8)[d])
    return f


def _pendre(f: Forge, alea, hauts, longueurs, large, dessins, face=-90.0, avance=0.0, teintes=("#FFFFFF",), choix=None, tourne=35.0, poids=(0.0, 1.0), toit=0.0, noue=1.0):
    """Des cartes qui tombent d'une attache : le haut de la case en haut. `face` : azimut regardé, en degrés. `poids` : vent en haut et en bas.
    Le haut d'une carte est un bord droit, qui se voit. `toit` le taille en pointe de travers, chaque carte la sienne (trois triangles), et le
    rentre dans l'ombre du feuillage du dessus ; à défaut `noue` le resserre (deux triangles), ce qui suffit de loin."""
    n = len(hauts)
    a = np.radians(face + alea.uniform(-tourne, tourne, n))
    d, c = np.stack([np.cos(a), np.sin(a), 0 * a], 1), np.stack([-np.sin(a), np.cos(a), 0 * a], 1)
    l, h = (np.broadcast_to(np.asarray(x, float), n) for x in (large, longueurs))
    cases = np.array([case(x) for x in dessins])[(np.arange(n) % len(dessins)) if choix is None else np.asarray(choix, int)]
    w0, w1 = (np.broadcast_to(np.asarray(x, float), n) for x in poids)
    N0, T0 = unitaire(d + 0.35 * HAUT), _tons(alea, n, *teintes)

    def bande(coins, sort):
        """`coins` : pour chaque coin, (écart latéral de -1 à 1, part de la chute), un par carte."""
        x, t = (np.stack([np.broadcast_to(np.asarray(q[k], float), n) for q in coins], 1) for k in (0, 1))
        fond = np.clip(1 - t / max(toit, 1e-6), 0, 1) if toit else np.zeros_like(t)
        P = np.asarray(hauts, float)[:, None] + c[:, None] * (l[:, None] / 2 * x)[..., None] - HAUT * (h[:, None] * t)[..., None] + d[:, None] * (avance * np.sin(np.pi * t) - 0.13 * fond)[..., None]
        ux = np.stack([np.broadcast_to(np.asarray(q, float), n) for q in sort], 1)
        U = np.stack([cases[:, :1] + (cases[:, 2:3] - cases[:, :1]) * ux, cases[:, 3:4] + (cases[:, 1:2] - cases[:, 3:4]) * t], -1)
        N = unitaire(N0[:, None] + alea.normal(0, 0.08, P.shape))
        poser_libre(f, P, N, U, T0[:, None] * (1 - (0.30 + 0.35 * fond) * (t < 0.5) * (toit > 0))[..., None], w0[:, None] + (w1 - w0)[:, None] * t)

    if toit:
        cime, g, e = alea.uniform(-0.62, 0.62, n), toit * alea.uniform(0.7, 1.3, n), toit * alea.uniform(0.7, 1.3, n)
        bande(((-1, 1), (1, 1), (1, e), (-1, g)), (0, 1, 1, 0))
        bande(((-1, g), (1, e), (cime, 0)), (0, 1, 0.5 + 0.5 * cime))
    else:
        bande(((-1, 1), (1, 1), (noue, 0), (-noue, 0)), (0, 1, 1, 0))


@lru_cache(maxsize=None)
def _lianes():
    """Les brins du rideau : attache, longueur. Longs au milieu et par paquets, courts aux bords : un rideau, pas une frange de tapis."""
    alea = np.random.default_rng(89)
    n = 40
    x = np.sort((np.arange(n) + alea.uniform(0.05, 0.95, n)) / n * 5.6 - 2.80)
    onde = 0.5 + 0.5 * np.sin(1.7 * x + 0.6) * np.cos(0.6 * x - 0.4)
    l = 3.0 + 10.2 * np.clip(onde, 0, 1) ** 1.1 * (1 - 0.28 * (np.abs(x) / 2.85) ** 2) * alea.uniform(0.55, 1.05, n)
    l[int(np.argmax(l))] = 13.2
    y = -0.12 - 0.62 * alea.random(n)
    return x, y, l


def rideau_lianes(d: int) -> Forge:
    """6 m de large, jusqu'à 13,5 m de chute, pour les lèvres de la carapace. Origine en haut, sur la lèvre."""
    f = Forge("SM_AEL_Rideau_Lianes", d, 97)
    alea = np.random.default_rng(97)
    x, y, l = _lianes()
    f.matiere("feuillage")
    tons = ("#FFFFFF", "#EEF4DE", "#DCE8D6", "#F6F4DA") if d < 2 else ("#DADADA", "#CCD0BE", "#BCC6B7", "#D2D1BA")   # de loin, plus de têtes à l'ombre
    H = float(l.max())
    if d < 3:
        # Chaque brin part à sa hauteur et ses cartes se recouvrent d'un tiers : aucun rang ne se lit en travers du rideau.
        pas, carte, large, saute = ((1.08, 1.68, 0.72, 1), (2.1, 3.0, 1.20, 2), (4.4, 5.6, 2.2, 4))[d]
        hauts, longs, quels, w0, w1, larges = [], [], [], [], [], []
        for i in range(int(np.argmax(l)) % saute, len(x), saute):              # le brin le plus long reste à tous les niveaux
            z, dx, dy = 0.05 - alea.uniform(0, 0.22), 0.0, 0.0                 # l'attache se cache sous les feuilles de la lèvre
            k = 0
            while l[i] + z > 0.40 * pas or k == 0:
                h = min(carte * alea.uniform(0.86, 1.12), l[i] + z)
                fin = l[i] + z - h < 0.40 * pas
                h = l[i] + z if fin else h                                     # la dernière carte finit juste au bout du brin
                hauts.append((x[i] + dx, y[i] + dy, z)), longs.append(h)
                quels.append(2 if d < 2 and fin and alea.random() < 0.45 else int(alea.random() < 0.45))
                w0.append((max(-z, 0) / H) ** 1.2), w1.append(((h - z) / H) ** 1.2)
                larges.append(large * alea.uniform(0.75, 1.25) * (1.10 - 0.38 * -z / l[i]))
                z -= pas * alea.uniform(0.85 if k else 0.40, 1.15)            # le premier pas, inégal, décale tous les suivants
                dx, dy, k = dx + alea.normal(0, 0.06), dy + alea.normal(0, 0.05), k + 1
        w1 = np.clip(w1, 0, 1)
        _pendre(f, alea, np.array(hauts), np.array(longs), np.array(larges), ("liane_a", "liane_b", "mousse_pend"), -90, 0.03, tons, quels, 62, (np.array(w0), np.array(w1)), (0.30, 0.26, 0.0)[d], 0.38)
        # La lèvre : une bordure de feuilles qui passe par-dessus et cache les attaches.
        n = (30, 13, 6)[d]
        X = np.linspace(-2.9, 2.9, n) + alea.normal(0, 0.08, n)
        planter(f, np.column_stack([X, alea.uniform(0.05, 0.55, n), np.full(n, -0.12)]), np.radians(-90 + alea.uniform(-50, 50, n)), alea.uniform(0.75, 1.10, n) * (1, 1.2, 1.4)[d], alea.uniform(0.62, 0.85, n) * (1, 1.5, 2.2)[d], alea.uniform(0.55, 1.0, n), 1.15,
                ("feuille_b", "lierre", "fougere"), alea.choice(3, n, p=(0.45, 0.30, 0.25)), _tons(alea, n, *tons), 2 if d < 2 else 1, ciel=0.55, pied_sombre=0.6, coeur=(0, 0.8, -0.6), rayon=(4, 1, 1), vent=0.15)
    else:
        u = [case("liane_a"), case("liane_b"), case("liane_a")]
        for k, (cx, w, h) in enumerate(((-1.85, 2.1, 7.4), (0.10, 2.4, H), (1.95, 1.9, 6.4))):
            u0, v0, u1, v1 = u[k]
            P = np.array([[(cx - w / 2, -0.75, -h), (cx + w / 2, -0.75, -h), (cx + w / 2, -0.32, 0.4), (cx - w / 2, -0.32, 0.4)]])
            poser_libre(f, P, np.broadcast_to(unitaire((0, -1, 0.4)), P.shape), np.array([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]]), np.broadcast_to(lineaire("#B0B6A6"), P.shape), np.array([[1, 1, 0, 0]]))
    return f


# ================================================================================================ mousse et eau
DOMES = ((0.0, 0.0, 0.98, 0.52), (-0.88, 0.34, 0.66, 0.34), (0.84, 0.42, 0.62, 0.36), (0.50, -0.66, 0.60, 0.30), (-0.56, -0.62, 0.56, 0.27), (0.02, 0.92, 0.52, 0.25), (-1.30, -0.18, 0.40, 0.18), (1.32, -0.18, 0.42, 0.20))


def _bombe(x, y):
    """Un coussin : des dômes qui se touchent, chacun rond, avec un pli net entre eux."""
    z = np.full(np.broadcast(x, y).shape, -0.10)
    for cx, cy, r, h in DOMES:
        q = 1 - ((x - cx) ** 2 + (y - cy) ** 2) / r ** 2
        z = np.maximum(z, np.where(q > 0, h * np.sqrt(np.clip(q, 0, 1)) * (0.86 + 0.14 * np.clip(q, 0, 1)), 0) - 0.02)
    return z + 0.012 * np.sin(11 * x + 3 * y) * np.cos(9 * y - 2 * x)


def mousse_coussin(d: int) -> Forge:
    """Un coussin de mousse de 3 m : huit bosses serrées. À l'échelle 0,35 à 1, il fait des coussins de 1 à 3 m."""
    f = Forge("SM_AEL_Mousse_Coussin", d, 101)
    alea = np.random.default_rng(101)
    f.matiere("herbe")
    m, k = ((30, 9), (18, 5), (10, 3), (7, 1))[d]
    clair, sombre = lineaire("#FFFFFF"), lineaire("#8E9C74")

    def teinte(x, y):
        z = _bombe(x, y)
        voisin = np.mean([_bombe(x + 0.16 * math.cos(a), y + 0.16 * math.sin(a)) for a in np.arange(6) * math.pi / 3], 0)
        w = np.clip(0.62 + 3.6 * (z - voisin) + 0.5 * z, 0, 1)[..., None]        # clair sur les bosses, sombre dans les plis
        return sombre * (1 - w) + clair * w
    _tertre(f, 1.70, 1.42, _bombe, m, k, uv=2.6, teinte=teinte)
    if d < 2:
        f.matiere("feuillage")
        n = 16 if d == 0 else 7
        a = np.arange(n) * SEMER
        r = np.sqrt((np.arange(n) + 0.5) / n)
        p = np.column_stack([1.45 * r * np.cos(a), 1.18 * r * np.sin(a)])
        z = _bombe(*p.T)
        g = np.argsort(z)[: n * 3 // 4]                                          # les herbes poussent dans les plis
        q = len(g)
        planter(f, np.column_stack([p[g], z[g] - 0.05]), alea.uniform(0, 6.28, q), alea.uniform(0.20, 0.36, q), alea.uniform(0.24, 0.34, q) * (1 if d == 0 else 1.5), alea.uniform(0.1, 0.5, q), 0.5, ("herbe_b", "fougere", "herbe_a"), alea.integers(0, 3, q),
                _tons(alea, q, "#FFFFFF", "#EEF4DA"), 1, ciel=0.75, pied_sombre=0.5)
    return f


CHUTE, LARGEUR, ELAN = 40.0, 5.0, 2.4       # m, m, m/s : l'eau quitte la lèvre à 2,4 m/s vers -Y
PESANTEUR = 9.81


def _filet(centre, large, avance, retard, phase, coupe=1.0, dechire=0.55):
    """Une lanière d'eau : u en travers, v en fraction du temps de chute. Elle se resserre en accélérant, s'évase, puis s'effile.
    `dechire` : la fraction de chute où elle commence à s'amincir jusqu'à une pointe."""
    T = math.sqrt(2 * CHUTE * coupe / PESANTEUR)

    def forme(u, v):
        t = v * T
        z = -0.5 * PESANTEUR * t ** 2
        chute = -z / CHUTE
        serre = 1 - 0.38 * np.clip(chute / 0.25, 0, 1) + 0.30 * np.clip((chute - 0.25) / 0.6, 0, 1)
        fin = np.clip((v * v - dechire) / (1 - dechire), 0, 1)                    # la pointe, un peu de travers
        serre = serre * (1 - 0.94 * fin ** 1.5)
        w = (u - 0.5) * large * serre + 0.30 * large * fin * np.sin(phase * 2.3)
        pli = (0.05 + 0.30 * chute) * np.sin(5.0 * u * large / 1.6 + phase + 2.6 * v) * (1 - 0.7 * fin) + 0.08 * chute * np.sin(14 * u + 7 * v + 2 * phase)
        x = centre * (1 + 0.16 * chute) + w + chute * (0.34 * np.sin(4.3 * v + phase) + 0.12 * np.sin(11 * v + 1.7 * phase))
        y = 0.55 * (1 - np.clip(v / 0.10, 0, 1)) ** 2 - (ELAN + avance) * t * (1 - 0.10 * chute) + pli - retard
        return x, y, z + 0.10 * (1 - np.clip(v / 0.08, 0, 1))
    return forme, T


# Centre, largeur, élan en plus, recul, phase, part de la hauteur, début de l'effilochage : trois nappes, puis des lanières et des fils.
FILETS = ((-1.45, 1.75, 0.10, 0.00, 0.3, 0.90, 0.40), (0.10, 1.95, 0.00, 0.12, 2.1, 1.00, 0.52), (1.62, 1.45, 0.18, 0.05, 4.0, 0.80, 0.36), (-0.62, 0.95, -0.35, 0.30, 5.2, 0.98, 0.30), (0.98, 0.80, -0.28, 0.34, 1.2, 0.92, 0.28),
          (-2.10, 0.42, 0.26, -0.06, 3.3, 0.72, 0.20), (2.22, 0.38, 0.30, 0.0, 0.9, 0.62, 0.20), (-0.15, 0.46, 0.34, -0.16, 4.7, 1.00, 0.35), (0.62, 0.34, 0.42, -0.12, 2.9, 0.84, 0.25), (-1.10, 0.36, 0.46, -0.14, 1.9, 0.96, 0.30))


def cascade(d: int) -> Forge:
    """Un filet d'eau de 40 m : trois nappes courbes, des lanières et des fils, qui se déchirent et s'effilent en tombant."""
    f = Forge("SM_AEL_Cascade", d, 103)
    f.matiere("eau")
    vite = CHUTE / math.sqrt(2 * CHUTE / PESANTEUR)                               # m de texture par seconde de chute
    choix = (FILETS, FILETS[:8], FILETS[:4], FILETS[1:2])[d]
    for c, l, a, r, ph, k, dc in choix:
        if d == 3:
            c, l, dc = 0.0, 0.74 * LARGEUR, 0.80
        forme, T = _filet(c, l, a, r, ph, k, dc)
        nu, nv = ((5, 16), (3, 9), (2, 6), (1, 5))[d]
        nu = nu if l > 0.6 else 1
        u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
        q = lambda z: np.stack([z[:-1, 1:], z[1:, 1:], z[1:, :-1], z[:-1, :-1]], 2).reshape(-1, 4, z.shape[-1])
        P = np.stack(np.broadcast_arrays(*forme(u, v)), -1)
        e = 1e-3
        g = lambda uu, vv: np.stack(np.broadcast_arrays(*forme(uu, vv)), -1)
        N = unitaire(np.cross(g(u + e, v) - g(u - e, v), g(u, np.clip(v - e, 0, 1)) - g(u, np.clip(v + e, 0, 1))))
        N = np.where(N[..., 1:2] > 0.2, -N, N)
        UV = np.stack([(u - 0.5) * l + c, v * T * vite], -1)
        ecume = np.clip(0.12 + 0.95 * (v * math.sqrt(k)) ** 1.6 + 0.45 * np.abs(2 * u - 1) ** 3 * np.clip(3 * v, 0, 1), 0, 1)
        p, n, t = q(P), q(N), q(UV)
        geo = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) + np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0])
        n = np.where(np.sum(geo * n.mean(1), 1)[:, None, None] < 0, -n, n)
        f.poser(p, n, t)
        f.lots[-1][3][..., 3] = q(ecume[..., None])[..., 0]
    T = math.sqrt(2 * CHUTE / PESANTEUR)
    pied = -ELAN * T * 0.9
    f.prise("Embrun_Levre", (0, -0.4, 0.05))
    f.prise("Embrun_00", (0, -ELAN * T * 0.62, -CHUTE * 0.42))
    f.prise("Embrun_01", (-1.4, -ELAN * T * 0.82, -CHUTE * 0.72))
    f.prise("Embrun_02", (0, pied, -CHUTE)), f.prise("Embrun_03", (-2.0, pied + 0.3, -CHUTE)), f.prise("Embrun_04", (2.0, pied - 0.2, -CHUTE))
    return f


# ================================================================================================ catalogue
def _vent(texte, h, tronc, branche, feuille, plus=""):
    t = f"Tige : tout penche de {tronc:.2f} m x (z / {h:.1f} m)^2, période 3 s ; " if tronc else ""
    return f"{texte} Vent. {t}rameau : {branche:.2f} m x canal A du sommet, période 1,4 s ; feuille : {feuille:.3f} m x canal A, 6 Hz, phase tirée de la position.{plus}"


CATALOGUE = {
    "SM_AEL_Buisson_A": Actif(lambda d: buisson(d, "A"), 1000, nanite=False, note=_vent("Laurier des marées, 1,4 m de haut.", 1.4, 0.03, 0.05, 0.008), etiquettes=("jardin",)),
    "SM_AEL_Buisson_B": Actif(lambda d: buisson(d, "B"), 1100, nanite=False, note=_vent("Buisson fleuri, bas et étalé.", 0.9, 0.03, 0.05, 0.008), etiquettes=("jardin",)),
    "SM_AEL_Fougere": Actif(fougere, 260, nanite=False, collision="aucune", note=_vent("Fougère en rosette.", 0.7, 0, 0.06, 0.006), etiquettes=("jardin", "flanc")),
    "SM_AEL_Herbe_Touffe": Actif(herbe_touffe, 90, nanite=False, collision="aucune", note=_vent("Touffe d'herbe, à semer par milliers.", 0.6, 0, 0.10, 0.006), etiquettes=("jardin", "flanc")),
    "SM_AEL_Massif_Fleurs": Actif(massif_fleurs, 1100, nanite=False, collision="aucune", note=_vent("Massif de 2 m sur 1,3, bordé de galets.", 0.6, 0, 0.05, 0.006), etiquettes=("jardin",)),
    "SM_AEL_Haie": Actif(haie, 560, nanite=False, note=_vent("Module de 2 m selon X, à répéter ; les deux bouts sont fermés.", 1.1, 0, 0.015, 0.006), etiquettes=("jardin",)),
    "SM_AEL_Potager": Actif(potager, 3300, nanite=False, note=_vent("Carré potager de 3 m sur 2, le côté des choux vers -Y.", 1.6, 0, 0.03, 0.006), etiquettes=("jardin",)),
    "SM_AEL_Lierre_Mur": Actif(lierre_mur, 600, nanite=False, collision="aucune", note=_vent("Panneau de 2,5 m sur 3. Mur en y = 0, façade vers -Y, pied à z = 0.", 3.0, 0, 0.03, 0.006), etiquettes=("jardin", "mur")),
    "SM_AEL_Rideau_Lianes": Actif(rideau_lianes, 950, nanite=False, collision="aucune", etiquettes=("flanc", "levre"),
                                  note="Origine en haut, sur la lèvre de la carapace ; le vide est vers -Y, la chute descend jusqu'à z = -13,2 m. Vent : canal A = (profondeur / 13,2 m)^1,2 ; balancement de 0,9 m x A vers la queue, "
                                       "période 5 s, ondulation de 0,12 m x A à 0,8 Hz qui descend le brin (phase = z / 3 m), frémissement de 0,01 m x A à 6 Hz."),
    "SM_AEL_Mousse_Coussin": Actif(mousse_coussin, 640, nanite=False, collision="aucune", note="Coussin de 3 m ; à l'échelle 0,35 il en fait 1. La mousse ne bouge pas ; seules les herbes des plis suivent le vent : 0,05 m x canal A, 1,4 s.", etiquettes=("flanc", "jardin")),
    "SM_AEL_Cascade": Actif(cascade, 1100, nanite=False, collision="aucune", etiquettes=("flanc", "levre"),
                            note="Origine en haut, sur la lèvre ; l'eau part vers -Y et tombe de 40 m. V croît avec le temps de chute (14 m de texture par seconde) : un défilement constant de V à -1,75 répétition par seconde "
                                 "fait donc accélérer l'eau comme une vraie chute. Canal A = écume, de 0 à la lèvre à 1 en bas et sur les bords : mélanger vers le blanc et rendre plus opaque. Prises Embrun_* : sources de brume. Pas de vent, "
                                 "mais la chute entière peut dériver de 1,5 m x (z / 40 m)^2 vers la queue."),
}
