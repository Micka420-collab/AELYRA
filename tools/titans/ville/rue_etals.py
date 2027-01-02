"""Les quatre étals du marché d'Ostrelle. Emprise 3,0 × 2,0 m, service du côté -Y, le marchand debout à l'origine.

On les distingue à soixante mètres par leur ligne : la capote d'une caravane (A), deux voiles pincées (B), un toit
d'écailles et son cadran (C), un parasol et sa cheminée (D). De près, tout est rangé par taille et par couleur, avec le prix
à la craie : c'est la ville exacte. Ce sont les gens qui laissent traîner une louche.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, rotation, unitaire
from .rue_emblemes import balance
from .rue_lumiere import CARRE, LOIN, OCTO
from .rue_objets import bol, charger, fruit, grille, jarre, monceau, panier, rouleau, sac
from .rue_outils import (BLEUE, BLEUE_CLAIRE, BOIS, BOIS_USE, CREME, FACE, INDIGO, IVOIRE, OS, S, TAU, ardoise, collier, fin, finir,
                         gabarit, os_, reunir, rive, rouet, ruban, semer, sous_toit, teinter)

GRENAT, OCRE, CELADON, ROSE = "#8C3B45", "#D9A24A", "#7FA898", "#C98A94"
AMBRE_BRUN = "#C77F2C"
PROFIL_X = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])                     # (y, z) extrudé le long de x
MARCHAND = (0.0, 0.08, 0.0)                                                      # le vendeur se tient là : on garde la place


# ------------------------------------------------------------------------------------------------ toile et bois
def raies(f: Forge, surface, n, teintes, nu=2, nv=8):
    """Une toile rayée : une bande par couleur, donc des bords nets. surface(u, v), u en travers des raies. Les raies restent au
    niveau 2, sinon la toile pâlit d'un coup quand on s'éloigne."""
    m = n if f.detail < 3 else 1
    for k in range(m):
        if f.detail < 3:
            f.matiere("toile", teintes[k % len(teintes)])
        else:
            f.matiere("toile")
            f._teinte = np.mean([lineaire(c) for c in teintes], 0)
        f.nappe(lambda u, v, k=k: surface((k + u) / m, v), nu, nv, recto_verso=True)


def feston(f: Forge, ligne, n, teintes, h=0.16, pointe=0.10, dehors=(0, -1, 0), seg=5, brins=None):
    """Le bord festonné d'une toile : une langue ronde par raie. ligne(u) -> [n, 3], le bord de la toile. `brins` : en combien de
    segments cette toile est maillée ; la courbe vraie passerait à côté de ses facettes, et l'on verrait le jour entre les deux."""
    if f.detail >= 2:
        return
    e = np.asarray(dehors, float)
    if brins:
        s = np.linspace(0, 1, brins + 1)
        bord = ligne(s)
        ligne = lambda u: np.stack([np.interp(u, s, bord[:, k]) for k in range(3)], -1)
    for k in range(n):
        f.matiere("toile", teintes[k % len(teintes)])

        def langue(u, v, k=k):
            p = ligne((k + u) / n)
            chute = (1 - v) * (h - pointe + pointe * np.sin(np.pi * u) ** 0.7)
            q = p + e * (0.012 + 0.03 * (1 - v))[..., None]
            return q[..., 0], q[..., 1], q[..., 2] - chute + 0.003 * v
        f.nappe(langue, seg, 1, recto_verso=True)


def roue(f: Forge, c, r=0.42, e=0.07, rayons=10, tour=0.0, n=22):
    """Une roue de charrette, dans le plan yz : jante de bois cerclée de laiton, rais, moyeu."""
    d = f.detail
    c = np.asarray(c, float)
    b = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])                         # l'axe z local regarde x
    if d >= 2:
        f.matiere("bois_sombre", BOIS)
        f.prisme([(r * math.cos(a), r * math.sin(a)) for a in np.arange(8) / 8 * TAU], -e / 2, e / 2, base=b, centre=c)
        return
    f.matiere("bois_sombre", BOIS)
    f.tour([(r * 0.97, -e / 2), (r * 0.97, e / 2), (r * 0.80, e / 2 * 0.8), (r * 0.80, -e / 2 * 0.8), (r * 0.97, -e / 2)], n, c, base=b, seuil=20)
    f.matiere("laiton")
    f.tour([(r * 0.97, -e * 0.46), (r, -e * 0.42), (r, e * 0.42), (r * 0.97, e * 0.46)], n, c, base=b, seuil=20)
    f.tour([(0, -e * 0.95), (r * 0.10, -e * 0.95), (r * 0.17, -e * 0.55), (r * 0.17, e * 0.55), (r * 0.10, e * 0.95), (0, e * 0.95)], 10, c, base=b, seuil=30)
    f.matiere("bois_sombre", BOIS_USE)
    for k in range(rayons if d == 0 else rayons // 2):
        a = TAU * k / (rayons if d == 0 else rayons // 2) + tour
        u = np.array([0, math.cos(a), math.sin(a)])
        f.tube([c + u * r * 0.14, c + u * r * 0.82], [(r * 0.052, e * 0.24), (r * 0.036, e * 0.20)], section=CARRE, haut=(1, 0, 0), bouts=False, seuil=20)


def petite_lanterne(f: Forge, p, h=0.26, teinte=None, fil=0.10, n=6):
    """Une lanterne de poche : pans de nacre teintée, chapeau et fond. `p` : son crochet."""
    p = np.asarray(p, float)
    r = h * 0.30
    z = p[2] - fil - h
    c = (p[0], p[1], z)
    f.matiere("verre_chaud", teinte)
    f.tour([(r * 0.74, 0.12 * h), (r, 0.42 * h), (r * 0.80, 0.74 * h)], n, c, facettes=True)
    if f.detail >= 2:
        return
    f.matiere("laiton", "#B98C5C")
    f.tour([(r * 0.86, 0.73 * h), (r * 1.16, 0.77 * h), (r * 0.42, 0.90 * h), (0.0, 1.0 * h)], n, c, facettes=True)
    f.tour([(0, 0.0), (r * 0.40, 0.03 * h), (r * 0.90, 0.10 * h), (r * 0.74, 0.14 * h)], n, c, facettes=True)
    if f.detail == 0:
        a = np.arange(n) / n * TAU
        for t in a:
            u = np.array([math.cos(t), math.sin(t), 0])
            f.tube([np.array(c) + u * r * 0.76 + (0, 0, 0.12 * h), np.array(c) + u * r * 1.02 + (0, 0, 0.42 * h), np.array(c) + u * r * 0.82 + (0, 0, 0.74 * h)], 0.022 * h, 3, bouts=False)
        f.tube([(p[0], p[1], z + 0.98 * h), p], 0.004, 3, bouts=False)


def poteau(f: Forge, x, y, h, r=0.045, pied=True, teinte=BOIS):
    """Un montant de bois octogonal sur son dé de pierre bleue."""
    if pied and f.detail < 2:
        f.matiere(OS, BLEUE)
        f.boite((x, y, 0.06), (0.17, 0.17, 0.12), 0.014, fil="x", haut=(0.88, 0.88), sans=("-z",))
    f.matiere("bois_sombre", teinte)
    f.tube([(x, y, 0.0 if f.detail >= 2 or not pied else 0.11), (x, y, h)], [r * 1.12, r], section=OCTO if f.detail == 0 else CARRE, seuil=30, bouts=f.detail < 2)


def plateau(f: Forge, c, l, la, incline=0.0, bord=0.05, teinte="#E0C6A6", fond="#7A5A44"):
    """Un éventaire incliné vers le client (-y) : un fond, quatre bords. `c` : le milieu de son fond. Rend sa base."""
    b = rotation("x", math.radians(incline))
    c = np.asarray(c, float)
    f.matiere("bois_clair", fond)
    if f.detail >= 2:
        return b
    f.polygone([c + b @ np.array(q) for q in ((-l / 2, -la / 2, 0), (l / 2, -la / 2, 0), (l / 2, la / 2, 0), (-l / 2, la / 2, 0))])
    f.matiere("bois_clair", teinte)
    ep = 0.018
    for s in (-1, 1):
        f.boite(c + b @ np.array([0, s * (la / 2 - ep / 2), bord / 2 - 0.01]), (l, ep, bord + 0.02), 0, fil="x", base=b, sans=("-z",) if s < 0 else ("-z", "-x", "+x"))
        f.boite(c + b @ np.array([s * (l / 2 - ep / 2), 0, bord / 2 - 0.01]), (ep, la - 2 * ep, bord + 0.02), 0, fil="y", base=b, sans=("-z", "-y", "+y"))
    return b


# ------------------------------------------------------------------------------------------------ A : fruits et graines
FRUITS = {"nacrine": ["#F2A98C", "#EE9480", "#F6C8A0"], "lampion": ["#E8842E", "#F0A53C", "#D9602C"], "vague": ["#6B4A8C", "#8456A0", "#573C78"], "corne": ["#F2C230", "#E8D048", "#DDB02C"],
          "perle": ["#7FA8D8", "#9CC0E8", "#5F88C0"], "racine": ["#F0822C", "#E8702C"], "pain": ["#C98B4A", "#B87838", "#DCA868"], "pomme": ["#C9443A", "#B8362F", "#D9603C"], "verte": ["#9DB84A", "#B4C860", "#86A43C"]}


def etal_a(d=0):
    """Fruits et graines : une charrette de caravane, sa capote rayée, des éventaires en gradins et des sacs ouverts."""
    f = Forge("SM_AEL_OST_Etal_A", d, 201)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    X, Y, Z = 1.40, 0.90, 2.02                                                   # les quatre montants, et la naissance de la capote
    fleche = 0.66
    # La capote : trois arceaux d'os, une toile à neuf raies, un feston devant et derrière.
    arc = lambda t: (-Y * 1.06 * np.cos(np.pi * t), Z + fleche * np.sin(np.pi * t) ** 0.82)

    def capote(u, v):
        y, z = arc(v)
        x = (u - 0.5) * 2 * (X + 0.075)
        return x, y, z + 0.018 - 0.022 * np.sin(np.pi * np.clip(np.abs(2 * u - 1), 0, 1)) * np.sin(np.pi * v)
    raies(f, capote, 9, (INDIGO, CREME), 1, (10, 12, 15, 20)[d])
    for s in (-1, 1):
        feston(f, lambda u, s=s: np.stack([(u - 0.5) * 2 * (X + 0.075) * (1 if s < 0 else -1), 0 * u + s * Y * 1.06, 0 * u + Z + 0.018], -1), 9, (INDIGO, CREME), 0.17, 0.09, (0, s, 0), 4)
    for x in (-X, 0.0, X) if d < 2 else ():
        t = np.linspace(0.0, 1.0, (11, 9, 5, 4)[d])
        y, z = arc(t)
        f.matiere(OS, IVOIRE)
        f.tube(np.stack([0 * y + x, y / 1.06 * (1 if d == 0 else 0.97), z - (0.022 if d == 0 else 0.055)], 1), 0.030 if x == 0 else 0.036, 5 if d == 0 else 4, haut=(1, 0, 0), bouts=False)
    for sy in (-1, 1):
        for sx in (-1, 1):
            poteau(f, sx * X, sy * Y, Z + 0.02, 0.040)
            if d < 2 and sy < 0:
                collier(f, (sx * X, sy * Y, Z - 0.05), 0.050, 0.06, n=6)
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            f.poutre((-X, sy * Y, Z - 0.02), (X, sy * Y, Z - 0.02), 0.060, 0.070, 0.008 if sy < 0 else 0)
    # La charrette : deux roues, un châssis, et ses gradins.
    for s in (-1, 1) if d < 3 else ():
        roue(f, (s * 1.315, -0.46, 0.40), 0.40, 0.065, 8, 0.2 * s, 13)
    f.matiere("bois_sombre", BOIS_USE)
    if d >= 2:
        f.boite((0, -0.66, 0.42), (2.46, 0.60, 0.56), 0, haut=(1, 0.9))
        pente = lambda y: 0.70 + (y + 0.93) * 0.46
        f.prisme([(-0.93, 0.70), (-0.28, 0.70), (-0.28, 1.00)], -1.21, 1.21, base=PROFIL_X)
        if d == 2:                                                               # huit nappes de couleur : de loin, c'est à elles qu'on reconnaît l'étal
            for j, r in enumerate((("perle", "nacrine", "vague", "pomme"), ("corne", "verte", "lampion", "racine"))):
                for k, g in enumerate(r):
                    f.matiere("toile")
                    f._teinte = np.mean([lineaire(q) for q in FRUITS[g]], 0) * 0.85
                    x, y0, y1 = -1.20 + 0.6 * k, -0.92 + 0.32 * j, -0.63 + 0.32 * j
                    f.polygone([(x + 0.02, y0, pente(y0) + 0.03), (x + 0.58, y0, pente(y0) + 0.03), (x + 0.58, y1, pente(y1) + 0.03), (x + 0.02, y1, pente(y1) + 0.03)])
        else:
            f.matiere("toile", "#C97A4E")
            f.polygone([(-1.19, -0.92, 0.735), (1.19, -0.92, 0.735), (1.19, -0.32, 1.01), (-1.19, -0.32, 1.01)])
    else:
        f.boite((0, -0.46, 0.50), (2.46, 0.84, 0.07), 0.008, fil="x")
        for y in (-0.84, -0.10):
            f.boite((0, y, 0.42), (2.46, 0.07, 0.10), 0.008, fil="x")
        for x in (-0.80, 0.80):                                                  # les béquilles de devant
            f.poutre((x, -0.80, 0.0), (x, -0.78, 0.40), 0.055, 0.055, 0.006)
        f.poutre((-1.34, -0.46, 0.40), (1.34, -0.46, 0.40), 0.05, 0.05, 0)
        # Trois gradins.
        f.matiere("bois_clair", "#D9BC9A")
        for y, z, h in ((-0.62, 0.70, 0.30), (-0.335, 0.80, 0.52)):
            f.boite((0, y, z), (2.44, 0.030, h), 0.0, fil="x")
        rangs = ((-0.785, 0.640, 0.330, 16, (("perle", 0.062), ("nacrine", 0.084), ("vague", 0.088), ("pomme", 0.084))),
                 (-0.475, 0.880, 0.300, 16, (("corne", 0.0), ("verte", 0.084), ("lampion", 0.168), ("racine", 0.0))))
        l = 2.40 / 4
        for y, z, la, inc, genres in rangs:
            for k, (genre, pas) in enumerate(genres):
                x = -1.20 + (k + 0.5) * l
                b = plateau(f, (x, y, z), l - 0.012, la, inc)
                c = np.array([x, y, z])
                if d:
                    f.matiere("toile")
                    f._teinte = np.mean([lineaire(q) for q in FRUITS[genre]], 0) * 0.85
                    f.nappe(lambda u, v: tuple(np.einsum("ij,j...->i...", b, np.stack([(u - 0.5) * (l - 0.05), (v - 0.5) * (la - 0.04), 0.02 + 0.075 * np.sin(np.pi * u) * np.sin(np.pi * v)])) + c[:, None, None]), 4, 4)
                    continue
                if genre == "corne":                                             # les cornes douces : deux rangs couchés, tous du même côté
                    q = np.array([((i - 5.5) * 0.047, (j - 0.5) * 0.125, 0.022 + 0.016 * (i % 2)) for j in range(2) for i in range(12)])
                    p = q @ b.T + c
                    n = len(p)
                    t = np.radians(90 + a.uniform(-9, 9, n))
                    R = np.stack([np.stack([np.cos(t), -np.sin(t), 0 * t], 1), np.stack([np.sin(t), np.cos(t), 0 * t], 1), np.stack([0 * t, 0 * t, 0 * t + 1], 1)], 1)
                    semer(f, fruit("corne"), p, echelles=0.94, teintes=teinter(f, FRUITS["corne"], n), bases=b[None] @ R)
                elif genre == "racine":                                          # les racines d'ambre, fanes vers le marchand
                    q = np.array([((i - 3.0) * 0.074, -0.030, 0.040 + 0.012 * (i % 2)) for i in range(7)])
                    p = q @ b.T + c
                    couche = np.stack([rotation("x", math.radians(-82)) @ rotation("z", w) for w in a.uniform(-0.5, 0.5, 7)])
                    semer(f, fruit("racine"), p, echelles=1.05, teintes=teinter(f, FRUITS["racine"], 7), bases=b[None] @ couche, blanc_seul=True)
                else:
                    g = {"pomme": "ronde", "verte": "ronde"}.get(genre, genre)
                    q = grille(l - 0.05, la - 0.04, pas, 1, a, 0.07)
                    bombe = 0.052 if genre in ("nacrine", "pomme", "verte") else 0.0
                    dome = lambda x, y: bombe * np.clip(1 - (2 * x / l) ** 2, 0, 1) * np.clip(1.15 - (2 * y / la) ** 2, 0, 1)
                    q[:, 2] += pas * 0.42 + dome(q[:, 0], q[:, 1])
                    if bombe:                                                    # le tas bombe au milieu, sur un lit de paille ; deux fruits ont été reposés dessus
                        f.matiere("toile")
                        f._teinte = np.mean([lineaire(z) for z in FRUITS[genre]], 0) * 0.42
                        f.nappe(lambda u, v: tuple(np.moveaxis(np.stack([(u - 0.5) * (l - 0.05), (v - 0.5) * (la - 0.04), 0.012 + dome((u - 0.5) * l, (v - 0.5) * la)], -1) @ b.T + c, -1, 0)), 4, 2)
                        i = np.flatnonzero((q[:, 1] < pas * 0.5) & (np.abs(q[:, 0]) < l / 2 - pas * 1.5))
                        q = np.vstack([q, q[a.choice(i, 1)] + (pas * 0.5, pas * 0.48, pas * 0.60)])
                    charger(f, g, q @ b.T + c, FRUITS[genre], echelle={"vague": (1.14, 1.26), "lampion": (0.93, 1.03)}.get(genre, (1.02, 1.14)))
                ardoise(f, c + b @ np.array([a.uniform(-0.03, 0.03), -la / 2 - 0.022, 0.030]), str(2 + (k * 3 + (y > -0.6) * 4) % 8), 0.115, 0.082, a.uniform(-4, 4), 16)
    # Les sacs de graines, au pied du comptoir et derrière ; la balance à droite.
    if d < 2:
        for k, (x, y, r, h, c) in enumerate(((-0.46, -0.78, 0.155, 0.35, "#C98B3A"), (-0.10, -0.80, 0.145, 0.32, "#7C8F4A"), (0.24, -0.77, 0.155, 0.36, "#A8483A"), (0.56, -0.80, 0.14, 0.31, "#E8D9A8"))):
            sac(f, (x, y, 0), r, h, ("#E8D6B4", "#D9C49E")[k % 2], c, 25 * k, 7)
        sac(f, (-0.92, 0.66, 0), 0.25, 0.54, "#E0CDA8", n=8)
        f.matiere("bois_clair", "#EBD9C4")
        with f.repere((0.72, 0.68, 0), 4):
            f.boite((0, 0, 0.17), (0.62, 0.40, 0.34), 0.010, fil="x", sans=("-z",))
    if d == 0:
        charger(f, "lampion", np.array([(0.66, 0.66, 0.39)]), FRUITS["lampion"], echelle=(1.0, 1.2))
        # Pendus à la sablière : des chapelets, et la petite balance du marchand.
        for x, c, n in ((-1.12, "#E8DCC8", 7), (-0.94, "#C9614A", 6)):
            z = Z - 0.12 - 0.052 * np.arange(n)
            q = np.concatenate([np.stack([0 * z + x + s * 0.026, 0 * z - Y + 0.02 * np.cos(np.arange(n) * 2.1), z], 1) for s in (-1, 1)])
            g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0, -0.028), (0.025, -0.014), (0.025, 0.008), (0, 0.032)], 5, seuil=100)))
            semer(f, g, q, teintes=teinter(f, [c], 2 * n))
        with f.repere((1.02, -Y + 0.0, Z - 0.60), echelle=0.62):
            g = Forge("balance", 0, 3)
            balance(g, 0.0, 0.9, 3.0, plein=False, fleau=0.80, hauteur=0.34)
            f.ajouter(_sans_pied(g))
        for x in (-0.55, 0.55):
            petite_lanterne(f, (x, -Y - 0.0, Z - 0.05), 0.24, fil=0.06)
    for k, x in enumerate((-0.55, 0.55)):
        f.prise(f"Lumiere_{k:02d}", (x, -Y, Z - 0.22))
    f.volume((0, -0.62, 0.50), (2.80, 0.76, 1.00))
    f.volume((-0.92, 0.66, 0.28), (0.50, 0.46, 0.56))
    f.volume((0.74, 0.70, 0.22), (0.66, 0.44, 0.44))
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.volume((sx * X, sy * Y, Z / 2), (0.14, 0.14, Z))
    return _etal_fini(f)


def _sans_pied(g):
    """La balance suspendue : on ne garde que ce qui est au-dessus de sa colonne."""
    neuf = Forge("b", g.detail, 1)
    neuf.noms = list(g.noms)
    for p, n, uv, c, m in g.lots:
        ok = ~((np.abs(p[..., 0]).max(1) < 0.05) & (p[..., 2].min(1) < 0.55))
        if ok.any():
            neuf.lots.append((p[ok], n[ok], uv[ok], c[ok], m))
    return neuf


def _etal_fini(f, table=None):
    if f.detail >= 2:
        reunir(f, LOIN | {"bois_clair": "bois_sombre", "tuile": "toile"} | (table or {}))
    else:
        reunir(f, {"cuivre_patine": "laiton", "tuile": OS, "corde": "toile", "verre_froid": OS, "seve": "verre_chaud", "ambre": "verre_chaud"} | (table or {}))   # six matières au plus
    return finir(f, 0.55, 0.50, 0.25, 0.2)


# ------------------------------------------------------------------------------------------------ B : étoffes et tapis
def tapis(f: Forge, surface, nu=14, nv=20, fond=GRENAT, second=INDIGO, trait=CREME, motif=0, franges=True):
    """Un tapis tissé : une couleur par carreau, donc des bords nets, comme un vrai point noué. surface(u, v), v = 1 en haut."""
    d = f.detail
    if d >= 1:
        f.matiere("toile")
        f._teinte = lineaire(fond) * 0.72 + lineaire(second) * 0.14 + lineaire(trait) * 0.14
        f.nappe(surface, 4, 10, recto_verso=True)
        return
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    P = np.stack(np.broadcast_arrays(*surface(u, v)), -1).astype(float)
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    N = unitaire(np.cross(du, dv))
    q = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 4, a.shape[-1])
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    x, y = np.minimum(i, nu - 1 - i), np.minimum(j, nv - 1 - j)                   # le motif est le même des quatre côtés
    b = np.minimum(x, y)
    cx, cy = np.abs(i - (nu - 1) / 2), np.abs(j - (nv - 1) / 2)
    F, G, T, O = (lineaire(c) for c in (fond, second, trait, OCRE))
    C = np.where((b == 0)[..., None], G, F)
    C = np.where(((b == 1) & ((i + j) % 2 == 0))[..., None], T, C)
    C = np.where((b == 2)[..., None], O * 0.9, C)
    if motif == 0:                                                               # des losanges emboîtés, l'étoile au milieu
        r = cx * 1.35 + cy
        C = np.where(((b > 2) & (np.floor(r / 1.7).astype(int) % 3 == 1))[..., None], G, C)
        C = np.where(((b > 2) & (r < 1.8))[..., None], T, C)
    else:                                                                        # des chevrons, comme un sillage
        w = (j + np.floor(cx)).astype(int) % 5
        C = np.where(((b > 2) & (w == 0))[..., None], T, C)
        C = np.where(((b > 2) & ((w == 2) | (w == 3)))[..., None], G, C)
    T4 = np.repeat(C.reshape(-1, 1, 3), 4, 1)
    uv = np.stack([u * 0.9, v * 1.4], -1)
    f.matiere("toile")
    f.poser(q(P), q(N), q(uv), teinte=T4)
    if franges:
        f.matiere("toile", trait)
        for jj, s in ((0, -1),):
            A = P[:, jj]
            w = unitaire(P[:, 0] - P[:, 1]) * 0.055
            k = np.arange(nu)
            e = (A[k + 1] - A[k])
            Q = np.stack([A[k] + e * 0.18 + w[k], A[k] + e * 0.82 + w[k], A[k] + e * 0.70, A[k] + e * 0.30], 1)
            f.poser(Q, np.broadcast_to(N[:-1, jj][:, None], Q.shape), np.zeros(Q.shape[:2] + (2,)))


def pile(f: Forge, p, n, l=0.34, la=0.26, teintes=(INDIGO,), tour=0.0, e=0.040):
    """Une pile d'étoffes pliées, le pli rond du côté du client. Rend la hauteur."""
    a = f.alea
    c = teinter(f, teintes, n, 0.08)
    with f.repere(p, tour):
        if f.detail:
            f.matiere("toile")
            f._teinte = c.mean(0)
            f.boite((0, 0, n * e / 2), (l, la, n * e), 0, sans=("-z",))
            return n * e
        z = 0.0
        for k in range(n):
            h = e * a.uniform(0.85, 1.15)
            ll, w = l * a.uniform(0.95, 1.0), la * a.uniform(0.95, 1.0)
            f.matiere("toile")
            f._teinte = c[k]
            f.prisme([(-w / 2 + h * 0.18, 0.001), (w / 2, 0.001), (w / 2, h), (-w / 2 + h * 0.18, h), (-w / 2, h * 0.68), (-w / 2, h * 0.32)], -ll / 2, ll / 2, base=PROFIL_X, centre=(a.uniform(-0.008, 0.008), a.uniform(-0.006, 0.006), z), seuil=60)
            z += h
    return z


def etal_b(d=0):
    """Étoffes et tapis : deux mâts d'os, une voile pincée en deux pointes, un nid de rouleaux, des piles par couleur."""
    f = Forge("SM_AEL_OST_Etal_B", d, 202)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    X, YA, YR, Z = 1.40, -0.88, 0.88, 2.06
    # La voile : un grenat bordé de crème, deux pointes que tendent les mâts, un creux entre elles.
    px, py = 0.74, -0.10

    def voile(u, v):
        x, y = (u - 0.5) * 2 * (X + 0.07), (v - 0.5) * 2 * 0.985
        bosse = sum(np.exp(-(((x - s * px) / 0.52) ** 2 + ((y - py) / 0.70) ** 2) ** 0.62 * 1.55) for s in (-1, 1))
        bord = np.maximum(np.abs(x) / (X + 0.07), np.abs(y) / 0.985)
        return x, y, Z + 0.02 + 0.80 * bosse * (1 - bord ** 6) - 0.045 * np.sin(np.pi * np.clip(u, 0, 1)) * bord ** 8
    n = 12 if d == 0 else 8 if d == 1 else 4
    if d < 2:
        m = {0: 12, 1: 8}[d]
        u, v = np.meshgrid(np.linspace(0, 1, 2 * m + 1), np.linspace(0, 1, m + 1), indexing="ij")
        P = np.stack(voile(u, v), -1)
        e = 1e-3
        N = unitaire(np.cross(np.stack(voile(u + e, v), -1) - np.stack(voile(u - e, v), -1), np.stack(voile(u, v + e), -1) - np.stack(voile(u, v - e), -1)))
        q = lambda w: np.stack([w[:-1, :-1], w[1:, :-1], w[1:, 1:], w[:-1, 1:]], 2).reshape(-1, 4, w.shape[-1])
        i, j = np.meshgrid(np.arange(2 * m), np.arange(m), indexing="ij")
        quart = (i // max(1, m // 4)) % 2
        C = np.where((quart == 0)[..., None], lineaire(GRENAT), lineaire("#A9505A"))
        C = np.where((np.minimum(j, m - 1 - j) == 0)[..., None], lineaire(CREME), C)
        f.matiere("toile")
        f.poser(q(P), q(N), q(np.stack([P[..., 0], P[..., 1]], -1)), teinte=np.repeat(C.reshape(-1, 1, 3), 4, 1))
    else:
        f.matiere("toile")
        f._teinte = lineaire(GRENAT) * 0.94 + lineaire(CREME) * 0.06
        us = np.array([0.0, 0.5 - px / (2 * (X + 0.07)), 0.5, 0.5 + px / (2 * (X + 0.07)), 1.0])
        vs = np.array([0.0, 0.22, 0.5 + py / 1.97, 0.75, 1.0]) if d == 2 else np.array([0.0, 0.5 + py / 1.97, 1.0])
        k = lambda t, w: np.interp(np.asarray(t, float) * (len(w) - 1), np.arange(len(w)), w)
        f.nappe(lambda u, v: voile(k(u, us), k(v, vs)), 4 * (1 + d), (len(vs) - 1) * (1 + d), recto_verso=True)
    for s in (-1, 1):
        feston(f, lambda u, s=s: np.stack(voile(u if s < 0 else 1 - u, 0 * u + (0.0 if s < 0 else 1.0)), -1), 14, (CREME, GRENAT), 0.15, 0.09, (0, s * 0.2, 0), 3, 24 if d == 0 else 16)
    # Les mâts : deux os qui percent la voile et portent un gland d'or.
    for s in (-1, 1) if d < 3 else ():
        os_(f, [(s * (X - 0.02), py + 0.02, 0.0), (s * (X - 0.03), py, 0.7), (s * (X - 0.16), py, 1.6), (s * (px + 0.16), py, 2.35), (s * px, py, 2.93)], [0.060, 0.048, 0.050, 0.044, 0.030], 8 if d < 2 else 4, (14, 14, 12)[d], plat=0.9, pas=0.14, haut=(0, 1, 0), bouts=d < 2)
        if d < 2:
            f.matiere("laiton")
            f.tour([(0.034, 2.90), (0.050, 2.925), (0.030, 2.955), (0.044, 2.99), (0.030, 3.03), (0, 3.06)], 8, (s * px, py, 0), seuil=60)
            collier(f, (s * (X - 0.032), py, 0.62), (0.056, 0.050), 0.06, n=8)
    for sx in (-1, 1):
        for y in (YA, YR):
            poteau(f, sx * X, y, Z + 0.03, 0.036)
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            f.poutre((sx * X, YA, Z - 0.045), (sx * X, YR, Z - 0.045), 0.055, 0.060, 0.006)
    if d < 2:
        for y in (YA, YR):
            f.poutre((-X, y, Z - 0.045), (X, y, Z - 0.045), 0.055, 0.060, 0.006)
    # Le comptoir : un long coffre de bois, un chemin de table à vagues, les piles rangées de l'indigo au soleil.
    f.matiere("bois_sombre", BOIS_USE)
    f.boite((0.10, -0.70, 0.42), (2.30, 0.50, 0.84), 0.010 if d == 0 else 0, fil="x", sans=("-z",))
    f.matiere("bois_sombre", BOIS)
    if d < 2:
        f.boite((0.10, -0.70, 0.865), (2.40, 0.58, 0.05), 0.012, fil="x")
        for x in (-0.96, -0.26, 0.44):                                           # le coffre est sanglé de laiton
            f.matiere("laiton")
            f.boite((x, -0.955, 0.42), (0.052, 0.014, 0.82), 0.004, fil="z", sans=("-z",))
            kit.cheville(f, (x, -0.962, 0.74), 0.014)
            kit.cheville(f, (x, -0.962, 0.12), 0.014)
        zc = 0.892
        gammes = ((INDIGO, "#4F5F96", "#6B7DB4"), ("#3F7C84", CELADON, "#A8C8B8"), (CREME, "#E8D4A8", OCRE), (OCRE, "#D97C3C", "#C9553A"), (GRENAT, "#A9505A", ROSE), ("#6B4A8C", "#8C70AC", "#B8A0CC"))
        for k, g in enumerate(gammes):
            x = -0.88 + 0.385 * k
            h = pile(f, (x, -0.66, zc), (6, 4, 5, 6, 3, 5)[k], 0.33, 0.30, g, a.uniform(-3, 3))
            if k in (1, 4):
                ardoise(f, (x, -0.92, zc), "1" + str(2 + k), 0.13, 0.09, 6 - 4 * k, 14)
        # Une étoffe déroulée tombe du comptoir : c'est elle qu'on touche en passant.
        xs = 1.10

        def pan(u, v):
            t = (1 - v) * 1.10
            y = np.where(t < 0.40, -0.62 - t * 0.92, -0.992 + 0.006 * np.sin(u * 14))
            z = np.where(t < 0.40, zc + 0.015 + 0.008 * np.sin(u * 9), zc + 0.012 - (t - 0.40) * 1.0)
            return xs + (u - 0.5) * 0.30 + 0.015 * np.sin(t * 6), y, z
        raies(f, pan, 5, (OCRE, CREME, "#C9553A"), 1, 9)
    else:
        for k, c in enumerate(("#4F5F96", CELADON, "#EAD9B4", "#D97C3C", "#A9505A", "#8C70AC") if d == 2 else ("#A88A84",)):
            f.matiere("toile", c)
            f.boite((-0.88 + 0.385 * k if d == 2 else 0.0, -0.66, 0.96), (0.33 if d == 2 else 2.10, 0.32, 0.18 + 0.05 * (k % 3)), 0, sans=("-z", "+y"))
    # Le nid de rouleaux, contre le fond : trois rangs en quinconce, le bout vers la rue.
    f.matiere("bois_sombre", BOIS_USE)
    if d >= 2:
        f.boite((0, 0.77, 0.98), (2.50, 0.36, 1.86), 0, fil="x", sans=("-z",))
    else:
        f.polygone([(-1.25, 0.905, 0.05), (1.25, 0.905, 0.05), (1.25, 0.905, 1.90), (-1.25, 0.905, 1.90)])
        for k in range(5):                                                       # le dos : cinq planches debout, et un tapis à vendre
            x = 1.25 - 0.5 * k
            f.matiere("bois_sombre")
            f._teinte = lineaire((BOIS, "#E2B494", BOIS_USE)[k % 3]) * a.uniform(0.85, 1.0)
            f.polygone([(x, 0.955, 0.05), (x - 0.5, 0.955, 0.05), (x - 0.5, 0.955, 1.92), (x, 0.955, 1.92)], [(0.05, 0.31 * k), (0.05, 0.31 * k + 0.25), (0.98, 0.31 * k + 0.25), (0.98, 0.31 * k)])
        tapis(f, lambda u, v: (0.98 - 1.30 * u, 0.972 + 0.010 * np.sin(v * 8 + u * 5), 0.42 + 1.42 * v), 12, 15, INDIGO, "#C77F2C", CREME, 0)
        f.matiere("bois_sombre", BOIS)
        for x in (-1.245, -0.02, 1.245):
            f.boite((x, 0.7675, 0.96), (0.05, 0.375, 1.92), 0.006, fil="z", sans=("-z",))
        for z in (0.10, 0.70, 1.30, 1.90):
            f.boite((0, 0.76, z), (2.50, 0.36, 0.045), 0.006, fil="x")
        teintes = [INDIGO, "#3F7C84", CELADON, OCRE, "#D97C3C", "#C9553A", GRENAT, "#6B4A8C", CREME, "#4F5F96", ROSE, "#7C8F4A"]
        for casier in range(2):
            for etage in range(3):
                z0 = 0.125 + 0.60 * etage
                r = 0.092
                m = 6
                for i in range(m + (m - 1) + (2 if etage == 0 else 0)):
                    rang = 0 if i < m else 1 if i < 2 * m - 1 else 2
                    j = i if rang == 0 else i - m if rang == 1 else i - (2 * m - 1) + 1.0
                    x = -1.22 + casier * 1.225 + 0.098 + (j + 0.5 * (rang % 2) + 0.02) * 0.200
                    z = z0 + r + rang * 0.162
                    c = teintes[(i * 5 + casier * 3 + etage * 7) % len(teintes)]
                    _bout_de_rouleau(f, (x, 0.60 - a.uniform(0, 0.05), z), r, c, c)
    # Deux tapis : l'un pend sur le flanc gauche, l'autre est jeté sur la barre de droite.
    if d < 3:                                                                    # au niveau 3, il ne reste que les masses
        tapis(f, lambda u, v: (-X - 0.045 + 0.012 * np.sin(v * 9 + u * 3) + 0 * u, 0.58 - 1.16 * u, 0.30 + 1.66 * v), 14, 22, GRENAT, INDIGO, CREME, 0)
        tapis(f, lambda u, v: (X + 0.045 + 0.012 * np.sin(v * 8 + u * 4) + 0 * u, -0.62 + 1.10 * u, 0.62 + 1.34 * v), 14, 18, "#3F6C78", OCRE, CREME, 1)
    if d == 0:
        # Trois pans d'essai pendent de la sablière, et le mètre de laiton du marchand.
        for k, (x, l, c) in enumerate(((-1.12, 0.62, (OCRE,)), (-0.86, 0.80, (CELADON,)), (-0.60, 0.56, (ROSE,)))):
            raies(f, lambda u, v, x=x, l=l, k=k: (x + (u - 0.5) * 0.22 + 0.01 * np.sin(v * 7 + k), YA + 0.034 * np.sin(u * 12.5 + k) * (1.1 - v) - 0.02, Z - 0.04 - (1 - v) * l), 1, c, 7, 4)
        f.matiere("laiton")
        f.boite((0.36, -0.950, 0.900), (0.92, 0.030, 0.012), 0.003, fil="x")
        for x in (-0.42, 0.42):
            petite_lanterne(f, (x + 0.42, YA, Z - 0.05), 0.26, fil=0.06)
        ardoise(f, (-0.98, 0.575, 1.93), "30", 0.24, 0.17, 0, 8)
        rouleau(f, (-1.10, -0.12, 0.09), (-1.06, 0.50, 0.09), 0.085, "#8E4038", OCRE)
        rouleau(f, (-0.93, -0.06, 0.08), (-0.90, 0.52, 0.08), 0.075, INDIGO, CREME)
    for k, x in enumerate((0.0, 0.84)):
        f.prise(f"Lumiere_{k:02d}", (x, YA, Z - 0.22))
    f.volume((0.05, -0.70, 0.46), (2.50, 0.60, 0.92))
    f.volume((0, 0.77, 0.97), (2.56, 0.42, 1.94))
    for sx in (-1, 1):
        f.volume((sx * 1.42, 0, 1.03), (0.13, 1.90, 2.06))
    return _etal_fini(f)


def _bout_de_rouleau(f, p, r, teinte, bord):
    """Le bout d'un rouleau rangé : seize centimètres de couleur et sa spirale."""
    p = np.asarray(p, float)
    n = 10 if f.detail == 0 else 6
    a = np.arange(n) / n * TAU
    c = np.stack([r * np.cos(a), 0 * a, r * np.sin(a)], 1)
    j = np.roll(np.arange(n), -1)
    A, B = p + c, p + c + (0, 0.16, 0)
    f.matiere("toile", teinte)
    P = np.stack([A, A[j], B[j], B], 1)
    N = np.stack([c, c[j], c[j], c], 1) / r
    f.poser(P[:, ::-1] if np.dot(np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0]), N[0, 0]) < 0 else P, N[:, ::-1] if np.dot(np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0]), N[0, 0]) < 0 else N, np.zeros((n, 4, 2)))
    f.matiere("toile", bord if f.detail == 0 else teinte)
    f.polygone(A)
    if f.detail == 0:
        f.matiere("toile", "#3A3440" if teinte in (CREME, OCRE, CELADON, ROSE) else CREME)
        th = np.linspace(0.5, 1.9 * TAU, 9)
        rr = r * (0.16 + 0.74 * th / th[-1])
        q = np.stack([rr * np.cos(th), rr * np.sin(th)], 1)
        ruban(f, q, r * 0.075, FACE, p + (0, -0.0015, 0))


# ------------------------------------------------------------------------------------------------ C : horlogerie et lanternes
HEURE = 10.4                                                                     # toutes les horloges d'Ostrelle disent la même : 10 h 24


def _pendule(f, c, r, dessin="cadran", bois=BOIS, base=None):
    """Une petite horloge de mur : boîtier de bois tourné, cadran, deux aiguilles. `c` : le point du mur ; elle regarde -y."""
    n = 14 if f.detail == 0 else 8
    u0, v0, u1, v1 = kit.case(dessin)
    a = np.arange(n) / n * TAU
    with f.repere(c):
        f.matiere("bois_sombre", bois)
        f.tour([(r * 1.16, 0), (r * 1.18, 0.035), (r * 1.02, 0.052), (r * 0.98, 0.040)] if f.detail == 0 else [(r * 1.15, 0), (r * 1.15, 0.05), (0, 0.05)], n, base=FACE, seuil=30)
        f.matiere("enseignes")
        y = -0.041 if f.detail == 0 else -0.052
        f.polygone(np.stack([r * np.cos(a), 0 * a + y, r * np.sin(a)], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(a), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(a)], 1))
        if f.detail == 0:
            f.matiere("bois_sombre", "#4A4048")
            for frac, l, w in ((HEURE % 12 / 12, 0.52, 0.10), (HEURE % 1, 0.80, 0.07)):
                t = math.pi / 2 - frac * TAU
                e, o = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
                f.polygone([(q[0] * r, y - 0.004, q[1] * r) for q in (-e * 0.15 - o * w * 0.6, e * l * 0.7 - o * w, e * l, e * l * 0.7 + o * w, -e * 0.15 + o * w * 0.6)][::1])


def ronde(f: Forge, p, r=0.20, h=0.34):
    """Le planétaire de la Ronde : quatre villes de couleur tournent autour d'une étoile, chacune à son heure."""
    if f.detail >= 2:
        return
    p = np.asarray(p, float)
    f.matiere("laiton")
    f.tour([(0.080, 0), (0.084, 0.012), (0.030, 0.030), (0.014, 0.06), (0.012, h * 0.70), (0.026, h * 0.74), (0.012, h * 0.80), (0, h * 0.82)], 9, p, seuil=50)
    c = p + (0, 0, h)
    f.tour([(0.045, -0.020), (0.052, 0.0), (0.045, 0.020), (0, 0.034)], 8, c, seuil=60)
    f.tour([(0, -0.028), (0.045, -0.020)], 8, c)
    if f.detail == 0:
        t = np.linspace(0, TAU, 19)
        f.tube(np.stack([c[0] + r * 1.06 * np.cos(t), c[1] + r * 1.06 * np.sin(t) + 0.018, 0 * t + c[2] - 0.004], 1), [(0.004, 0.009)] * 19, 4, bouts=False)      # l'anneau est excentré
        for k, (ang, col) in enumerate(((0.4, INDIGO), (2.2, "#D9602C"), (3.6, "#7C5AA8"), (5.1, ROSE))):
            u = np.array([math.cos(ang), math.sin(ang), 0])
            f.matiere("laiton")
            f.tube([c + (0, 0, 0.01), c + u * r * 0.7 + (0, 0, 0.05), c + u * r + (0, 0, 0.012)], 0.004, 3, bouts=False)
            f.matiere("tuile", col)
            f.tour([(0, -0.026), (0.026, -0.008), (0.022, 0.016), (0, 0.030)], 7, c + u * r + (0, 0, 0.012), seuil=90)


def etal_c(d=0):
    """Horlogerie et lanternes : une armoire à pendules sous un petit toit d'écailles, un grand cadran sur l'égout, sept lanternes allumées."""
    f = Forge("SM_AEL_OST_Etal_C", d, 203)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    X, Z = 1.36, 2.14
    # Le toit : deux pans creux qui se relèvent au bord.
    prof = kit.profil_toit("coque", 1.72, 0.58, 0.10, 24)
    R, cz = 0.375, 2.715                                                         # le grand cadran, debout sur l'égout
    for c in (-1, 1):
        f.matiere("tuile", S.toits[1])
        i0, surface = len(f.lots), kit.pan(prof, 2.98, c, Z, 0.07)
        f.couverture(surface, 10, 4, teintes=list(S.toits), epaisseur=0.030, leve=0.055)
        if d == 0:
            if c < 0:                                                            # sous le cadran, trois écailles cèdent la place à une bavette de laiton
                q = f.lots[i0][0]
                garde = ~((np.abs(q[:, :, 0].mean(1) + 0.045) < 0.46) & (q[:, :, 1].min(1) < -0.88))
                f.lots[i0:] = [tuple(v[garde] for v in l[:4]) + (l[4],) for l in f.lots[i0:]]
                f.matiere("laiton", "#C9A878")
                f.nappe(lambda u, v: tuple(np.add(surface(0.5 + (0.55 - 1.18 * u) / 2.98, 0.70 + 0.295 * v), np.array([0, 0, 0.012]).reshape(3, *[1] * np.ndim(u)))), 2, 2)
            rive(f, surface, (0, c, 0), 8, 0.046, 0.012, "laiton", None, sort=0.004)
        sous_toit(f, kit.pan(prof, 2.92, c, Z - 0.040, 0.07), c, 3, 5)
    if d >= 2:                                                                   # de loin : le volume est fermé, sans jour sous le toit
        f.matiere("bois_sombre", BOIS_USE)
        f.boite((0, 0, Z + 0.05), (2.80, 1.66, 0.12), 0)
        f.boite((0, 0, Z + 0.62), (2.98, 0.17, 0.10), 0, sans=("-z", "-x", "+x"))   # la faîtière
        for sx in (-1, 1):
            q = [(sx * 1.40, -0.86, Z + 0.10), (sx * 1.40, 0.86, Z + 0.10), (sx * 1.40, 0, Z + 0.60)]
            f.polygone(q if sx > 0 else q[::-1])
    if d < 2:
        x = np.linspace(-1.52, 1.52, 8)
        f.matiere("tuile", S.toits[-1])
        f.tube(np.stack([x, 0 * x, Z + 0.62 + 0.07 * np.abs(x / 1.49) ** 3.2], 1), [(0.085, 0.065)] * 8, 6 if d == 0 else 5)
        t = np.linspace(0, 1, 7 if d == 0 else 4)
        py, pz = prof(t)
        f.matiere("bois_sombre", BOIS)
        for sx in (-1, 1):
            for c in (-1, 1):
                f.tube(np.stack([0 * t + sx * 1.475, c * py, Z + 0.07 + pz - 0.01], 1), [(0.022, 0.065)] * len(t), section=CARRE, haut=(0, 0, 1), seuil=30, bouts=False)
            kit.pignon(f, prof, Z - 0.02, sx * 1.40, 0.05, "bois_sombre", BOIS_USE, 0.05, 1.70)
    # Les montants, et la sablière de devant.
    for sx in (-1, 1):
        poteau(f, sx * X, -0.86, Z + 0.02, 0.046)
        if d < 2:
            os_(f, [(sx * (X - 0.03), -0.86, 1.62), (sx * (X - 0.10), -0.87, 1.90), (sx * (X - 0.40), -0.87, 2.08)], [0.016, 0.034, 0.010], 6, 7, plat=0.8, haut=(0, 1, 0), bouts=False)
    if d < 2:
        f.matiere("bois_sombre", BOIS)
        f.poutre((-1.44, -0.86, Z - 0.005), (1.44, -0.86, Z - 0.005), 0.070, 0.080, 0.008)
    # L'armoire du fond : un buffet, un dos de planches, deux tablettes, une corniche.
    f.matiere("bois_sombre", BOIS_USE)
    if d >= 2:
        f.boite((0, 0.80, 1.09), (2.72, 0.32, 2.18), 0, sans=("-z",))
        f.boite((-0.12, -0.70, 0.43), (2.36, 0.48, 0.86), 0, sans=("-z",))
        f.matiere(OS, "#E4D3B4")
        f.polygone([(-1.30, 0.635, 0.86), (1.30, 0.635, 0.86), (1.30, 0.635, 2.10), (-1.30, 0.635, 2.10)])
    else:
        f.boite((0, 0.79, 0.41), (2.70, 0.36, 0.82), 0.010 if d == 0 else 0, fil="x", sans=("-z",))
        f.boite((0, 0.955, 1.48), (2.70, 0.034, 1.33), 0, fil="z", sans=("-z", "-y"))
        f.matiere(OS, "#E4D3B4")                                                 # le fond peint, couleur de nacre : les pendules s'y lisent
        f.polygone([(-1.35, 0.938, 0.81), (1.35, 0.938, 0.81), (1.35, 0.938, 2.14), (-1.35, 0.938, 2.14)])
        f.matiere("bois_sombre", BOIS)
        for x in (-1.33, 1.33):
            f.boite((x, 0.86, 1.48), (0.05, 0.20, 1.33), 0.006, fil="z", sans=("-z", "+z"))
        for z, w in ((0.835, 0.40), (1.36, 0.22)):
            f.boite((0, 0.965 - w / 2, z), (2.74, w, 0.035), 0.006, fil="x")
        # Le mur de pendules.
        for x, z, r, m in ((-1.02, 1.74, 0.200, "cadran"), (-0.52, 1.88, 0.120, "cadran"), (-0.60, 1.56, 0.105, "cadran_ronde"), (0.52, 1.74, 0.165, "cadran_ronde"), (0.94, 1.86, 0.125, "cadran"), (1.02, 1.55, 0.095, "cadran")):
            _pendule(f, (x, 0.936, z), r, m, (BOIS, BOIS_USE, "#B08A6C")[int(r * 1000) % 3])
    if d == 0:
        # Sur les tablettes : réveils, sabliers, une cloche de verre.
        for k, x in enumerate((-1.12, -0.86, -0.36, 0.16, 0.44, 1.14)):
            f.matiere("laiton")
            if k % 3 == 2:                                                       # sablier
                for z in (0.0, 0.150):
                    f.tour([(0.045, z), (0.045, z + 0.012), (0, z + 0.012)], 7, (x, 0.84, 1.378))
                f.matiere("verre_froid")
                f.tour([(0.034, 0.012), (0.034, 0.045), (0.006, 0.081), (0.034, 0.117), (0.034, 0.150)], 7, (x, 0.84, 1.378), seuil=60)
            else:
                with f.repere((x, 0.80, 0.852 if k % 3 == 0 else 1.378), 10 * (-1) ** k):
                    f.tour([(0.062, -0.03), (0.066, 0.0), (0.062, 0.03), (0.054, 0.034)], 10, (0, 0, 0.082), base=FACE)
                    f.matiere("enseignes")
                    u0, v0, u1, v1 = kit.case("cadran")
                    t = np.arange(10) / 10 * TAU
                    f.polygone(np.stack([0.055 * np.cos(t), 0 * t - 0.033, 0.082 + 0.055 * np.sin(t)], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(t), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(t)], 1))
                    f.matiere("laiton")
                    for s in (-1, 1):
                        f.tube([(s * 0.030, 0, 0.030), (s * 0.048, 0, 0.0)], 0.007, 4, bouts=False)
                        f.tour([(0.026, 0.0), (0, 0.022)], 6, (s * 0.032, 0, 0.146))
    # Le comptoir : un meuble à tiroirs, un présentoir de velours incliné, le planétaire, une pendule en réparation.
    if d < 2:
        with fin(f, 1.4):
            f.matiere("bois_sombre", BOIS_USE)
            f.boite((-0.12, -0.695, 0.37), (2.36, 0.47, 0.74), 0.010 if d == 0 else 0, fil="x", sans=("-z",))
            f.matiere("bois_sombre", BOIS)
            f.boite((-0.12, -0.700, 0.055), (2.40, 0.50, 0.11), 0.010 if d == 0 else 0, fil="x", sans=("-z",))
        if d == 0:
            for j, (z, hh) in enumerate(((0.655, 0.115), (0.505, 0.145), (0.255, 0.255))):   # trois rangs : les petits en haut
                m = (8, 6, 4)[j]
                l = 2.28 / m
                for i in range(m):
                    ouvert = 0.030 if (j, i) == (1, 4) else 0.0                 # un tiroir est resté ouvert
                    x = -0.12 - 1.14 + (i + 0.5) * l
                    f.matiere("bois_sombre")
                    f._teinte = lineaire((BOIS, "#E2B494", BOIS_USE)[(i * 2 + j) % 3]) * a.uniform(0.9, 1.0)
                    f.boite((x, -0.928 - ouvert / 2, z), (l - 0.026, 0.032 + ouvert, hh), 0, fil="x", sans=("+y", "+z", "-z") if not ouvert else ("+y",))
                    f.matiere("laiton")
                    f.tour([(0.012, 0), (0.017, 0.016), (0, 0.026)], 4, (x, -0.944 - ouvert, z), base=FACE, seuil=100)
        f.matiere("bois_sombre", BOIS)
        f.boite((0.72, -0.68, 0.80), (0.72, 0.56, 0.12), 0.012 if d == 0 else 0, fil="x")
        c, l, la = np.array([-0.46, -0.70, 0.835]), 1.66, 0.50
        b = rotation("x", math.radians(20))
        f.matiere("toile", "#34407A")
        f.polygone([c + b @ np.array(q) for q in ((-l / 2, -la / 2, 0), (l / 2, -la / 2, 0), (l / 2, la / 2, 0), (-l / 2, la / 2, 0))])
        f.matiere("bois_sombre", BOIS)
        for s in (-1, 1):
            f.boite(c + b @ np.array([0, s * la / 2, -0.01]), (l + 0.04, 0.035, 0.075), 0.005, fil="x", base=b)
            f.prisme([(-0.93, 0.70), (-0.475, 0.70), (-0.475, 0.94), (-0.93, 0.775)], c[0] + s * l / 2 - 0.018, c[0] + s * l / 2 + 0.018, 0.004, base=PROFIL_X)
        f.polygone([(c[0] - l / 2, -0.465, 0.74), (c[0] - l / 2, -0.465, 0.90), (c[0] + l / 2, -0.465, 0.90), (c[0] + l / 2, -0.465, 0.74)])
        ronde(f, (0.56, -0.62, 0.860), 0.20, 0.36)
    if d == 0:
        # Quinze montres de gousset, en trois rangs ; il en manque une, vendue ce matin.
        g = gabarit(lambda g: (g.matiere("laiton"), g.tour([(0.045, 0), (0.045, 0.011), (0.036, 0.016), (0.034, 0.012)], 8), g.tube([(0, 0.044, 0.007), (0.0, 0.060, 0.010)], 0.009, 3)))
        q = np.array([(-0.70 + 0.135 * i, 0.145 - 0.145 * j, 0.004) for j in range(3) for i in range(6) if (i, j) not in ((3, 1), (5, 2), (5, 1), (5, 0))])
        semer(f, g, q @ b.T + c, teintes=teinter(f, ["#FFFFFF", "#FFE0B0", "#D8E0E8"], len(q)), bases=np.stack([b @ rotation("z", w) for w in a.uniform(-0.12, 0.12, len(q))]))
        f.matiere("enseignes")
        u0, v0, u1, v1 = kit.case("cadran")
        t = np.arange(8) / 8 * TAU
        for p in q:
            f.polygone((np.stack([p[0] + 0.0345 * np.cos(t), p[1] + 0.0345 * np.sin(t), 0 * t + 0.017], 1)) @ b.T + c, np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(t), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(t)], 1))
        for x, y, r, m in ((0.24, 0.10, 0.085, 9), (0.50, -0.02, 0.120, 12), (0.70, 0.14, 0.060, 7), (0.68, -0.15, 0.055, 7)):
            rouet(f, c + b @ np.array([x, y, 0.004]), r, m, 0.012, 4, base=b, teinte=("#FFE6B8", "#FFFFFF")[m % 2], plat=True)
        ardoise(f, c + b @ np.array([-0.35, -0.262, 0.03]), "24", 0.13, 0.09, 3, 14)
        ardoise(f, (0.92, -0.90, 0.86), "60", 0.13, 0.09, -8, 14)
        # Un métronome attend sur le comptoir : le même que celui des lampadaires, à vendre.
        f.matiere("bois_sombre", "#D9A07C")
        f.tour([(0.085, 0), (0.072, 0.04), (0.030, 0.24), (0, 0.25)], 4, (0.90, -0.62, 0.86), facettes=True, phase=math.pi / 4)
        f.matiere("laiton")
        f.tube([(0.90, -0.682, 0.895), (0.935, -0.665, 1.10)], 0.004, 4)
        f.tour([(0, -0.014), (0.016, 0), (0, 0.014)], 6, (0.925, -0.670, 1.03))
    # Les engrenages de l'enseigne : trois roues prises l'une dans l'autre, sur chaque joue.
    if d < 2:
        for s in (-1, 1):
            f.matiere("bois_sombre", BOIS_USE)
            f.boite((s * 1.385, 0.42, 1.30), (0.030, 0.92, 0.90), 0.006, fil="z")
            bx = np.array([[0, 0, s * 1.0], [s * 1.0, 0, 0], [0, 1.0, 0]])
            for y, z, r, m in (((0.30, 1.42, 0.215, 14), (0.60, 1.19, 0.150, 9)) if s < 0 else ((0.52, 1.44, 0.205, 14), (0.24, 1.22, 0.150, 9))):
                rouet(f, (s * 1.402, y, z), r, m, 0.022, 4, base=bx, teinte=("#FFFFFF", "#E8C090")[m % 2], plat=True)
    # Le grand cadran, posé sur l'égout : on le voit de l'autre bout de la place.
    with f.repere((0, -0.90, cz)):
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            f.tour([(0, -0.10), (R * 1.19, -0.10), (R * 1.19, 0.02), (R * 1.12, 0.02)], 16 if d == 0 else 24, base=FACE, seuil=30)
        elif d == 2:
            f.matiere("bois_sombre", BOIS)
            f.tour([(0, -0.08), (R * 1.20, -0.08), (R * 1.20, 0.02), (R * 1.05, 0.02)], 25, base=FACE, seuil=30)
        if d < 3:
            with fin(f, 2.2):
                kit.horloge(f, S, (0, 0, 0), R, HEURE, 0.07, "cadran")
        else:
            f.matiere("enseignes")
            u0, v0, u1, v1 = kit.case("cadran")
            t = np.arange(8) / 8 * TAU
            f.polygone(np.stack([R * np.cos(t), 0 * t - 0.03, R * np.sin(t)], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(t), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(t)], 1))
            f.matiere("bois_sombre", BOIS)
            f.polygone(np.stack([R * np.cos(t), 0 * t + 0.03, R * np.sin(t)], 1)[::-1])
        if d < 2:
            # Un seul croissant d'os, épais à gauche, qui file sous le cadran et meurt en pointe à droite : l'anneau de croissance, jamais centré.
            t = np.radians(np.linspace(74, 74 + 292, 12 if d == 0 else 9))
            e = np.sin(np.linspace(0, math.pi, len(t))) ** 0.75
            os_(f, np.stack([-0.045 + 0.495 * np.cos(t), 0 * t + 0.02, 0.012 + 0.495 * np.sin(t)], 1), list(0.010 + 0.050 * e), 7 if d == 0 else 5, len(t), plat=0.85, pas=0.10, haut=(0, 1, 0), bouts=False)
    # Les lanternes : de la plus grande à la plus petite, jamais au même niveau.
    for k, (x, h, fil, t) in enumerate(((-1.14, 0.30, 0.10, None), (-0.84, 0.22, 0.06, "#FFD9A0"), (-0.58, 0.26, 0.16, "#D8E8FF"), (0.56, 0.32, 0.08, None), (0.86, 0.22, 0.14, "#FFC8B8"), (1.13, 0.26, 0.06, "#FFD9A0"))):
        if d < 2:                                                                # plus loin, un pixel chacune : les prises `Lumiere_*` suffisent
            petite_lanterne(f, (x, -0.86, Z - 0.045), h, t, fil, 6 if d == 0 else 5)
    for k, x in enumerate((-0.84, 0.86)):
        f.prise(f"Lumiere_{k:02d}", (x, -0.90, Z - 0.28))
    f.volume((-0.10, -0.68, 0.46), (2.44, 0.54, 0.92))
    f.volume((0, 0.80, 1.07), (2.74, 0.38, 2.14))
    for sx in (-1, 1):
        f.volume((sx * X, -0.86, 1.07), (0.14, 0.14, 2.14))
        f.volume((sx * 1.39, 0.42, 1.30), (0.08, 0.92, 0.90))
    return _etal_fini(f, {"fer_noir": "bois_sombre", "tuile": ("tuile", "tuile_rang")[d], "toile": OS} if d < 2 else {"tuile": "tuile_rang", "verre_chaud": "enseignes" if d == 3 else "bois_sombre", OS: "bois_sombre"})


# ------------------------------------------------------------------------------------------------ D : soupes et brochettes
def etal_d(d=0):
    """Soupes et brochettes : un parasol ocre et crème, un fourneau rond, deux marmites, le gril, et la cheminée qui fume."""
    f = Forge("SM_AEL_OST_Etal_D", d, 204)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    RX, RY, Z, F = 1.44, 0.965, 2.10, 0.74
    # Le parasol : douze fuseaux, creusés entre leurs baleines.
    n = 12
    tt = lambda u: u * TAU - math.pi / 2

    def parasol(u, v):
        t = tt(u)
        creux = np.abs(np.sin(np.asarray(u, float) * n * math.pi))
        r = 1 - v
        return RX * r * np.cos(t), RY * r * np.sin(t), Z + F * (v ** 1.35 * 0.55 + v * 0.45) - 0.055 * creux * r * np.minimum(1, 3 * v + 0.25)
    if d < 3:
        raies(f, parasol, n, (AMBRE_BRUN, CREME), 2, 6 if d < 2 else 3)
    else:
        f.matiere("toile")
        f._teinte = (lineaire(AMBRE_BRUN) + lineaire(CREME)) / 2
        f.nappe(parasol, 32, 4, recto_verso=True)
    feston(f, lambda u: np.stack(parasol(u, 0 * u), -1), 2 * n, (CREME, AMBRE_BRUN), 0.15, 0.08, (0, 0, 0), 3, 2 * n if d == 0 else n)
    if d < 2:
        f.matiere("laiton")
        f.tour([(0.10, Z + F - 0.085), (0.12, Z + F - 0.06), (0.05, Z + F + 0.01), (0.062, Z + F + 0.05), (0.03, Z + F + 0.09), (0, Z + F + 0.18)], 10, seuil=50)
    # Quatre montants d'os, une couronne de bois.
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 1.00, sy * 0.675
            if d < 2:
                f.matiere(OS, BLEUE)
                f.boite((x, y, 0.06), (0.17, 0.17, 0.12), 0.014, fil="x", haut=(0.88, 0.88), sans=("-z",))
                os_(f, [(x, y, 0.10), (x * 1.015, y * 1.03, 0.8), (x * 1.01, y * 1.02, 1.5), (x * 0.985, y * 0.985, Z - 0.06), (x * 0.86, y * 0.86, Z + 0.055)], [0.046, 0.036, 0.038, 0.034, 0.014], 7, 9 if d == 0 else 12, plat=0.9, pas=0.12, bouts=False)
                collier(f, (x * 0.985, y * 0.99, Z - 0.16), 0.046, 0.06, n=7)
            else:
                f.matiere(OS, IVOIRE)
                f.boite((x * 0.96, y * 0.96, Z / 2), (0.08, 0.08, Z), 0, sans=("-z", "+z"))
    if d < 2:
        t = np.linspace(0, TAU, 25 if d == 0 else 13)
        f.matiere("bois_sombre", BOIS)
        f.tube(np.stack([1.22 * np.cos(t) * 0.99, 0.82 * np.sin(t) * 0.99, 0 * t + Z - 0.03], 1), [(0.026, 0.034)] * len(t), section=CARRE, bouts=False)
    # Le fourneau : un arc de pierre bleue, sa tablette de bois, deux gueules où rougeoie la braise.
    m = (16, 9, 5, 3)[d]
    arcs = np.radians(np.linspace(198, 342, m))
    ext = [(1.40 * math.cos(t), 0.955 * math.sin(t)) for t in arcs]
    dedans = [(0.98 * math.cos(t), 0.50 * math.sin(t)) for t in arcs[::-1]]
    f.matiere("calcaire_taille", "#A9BACB")
    f.prisme([(x * 0.975, y * 0.965) for x, y in ext] + dedans, 0, 0.80, 0, seuil=40, sans=("bas",) if d >= 2 else ("bas", "haut"))
    if d < 2:
        f.matiere("bois_sombre", BOIS)
        f.prisme(ext + [(x * 0.95, y * 0.93) for x, y in dedans], 0.80, 0.86, 0.012, seuil=40)
        for ang, w in ((252, 0.20), (287, 0.17)):
            t = math.radians(ang)
            c = np.array([1.40 * 0.975 * math.cos(t), 0.955 * 0.965 * math.sin(t), 0.16])
            nn = unitaire(np.array([math.cos(t) / 1.40, math.sin(t) / 0.955, 0]))
            b = np.stack([np.array([-nn[1], nn[0], 0]), np.array([0, 0, 1.0]), nn], 1)
            arche = kit.baie(2 * w, 0.36, 1.0, 7 if d == 0 else 4)
            f.matiere(OS, BLEUE_CLAIRE)
            f.prisme([(x * 1.28, z * 1.13 - 0.02) for x, z in arche], 0.0, 0.035, 0.008, trous=[arche], base=b, centre=c - nn * 0.010, sans=("bas",))
            f.matiere("bois_sombre", "#4A3A34")
            f.prisme(arche, 0.0, 0.012, base=b, centre=c - nn * 0.004, sans=("bas", "cotes"))
            f.matiere("verre_chaud", "#FF7430")
            f.prisme([(-w * 0.86, 0.02), (w * 0.86, 0.02), (w * 0.62, 0.10), (w * 0.25, 0.075), (-w * 0.15, 0.125), (-w * 0.6, 0.085)], 0.012, 0.016, base=b, centre=c - nn * 0.004, sans=("bas", "cotes"))
        f.prise("Feu_00", (-0.42, -1.02, 0.30))
    # Les deux marmites.
    for k, (x, y, r, soupe) in enumerate(((-0.40, -0.68, 0.235, "#D98436"), (0.14, -0.71, 0.190, "#8FA84E"))):
        if d >= 2:
            f.matiere("laiton", "#E8A488")
            f.tour([(r * 0.8, 0.80), (r, 1.05), (0, 1.03)], 8, (x, y, 0))
            continue
        with fin(f, 1.8):
            f.matiere("laiton", "#E8A488")
            f.tour([(r * 0.80, 0.855), (r * 1.02, 0.93), (r * 0.98, 1.025), (r * 1.10, 1.045), (r * 1.08, 1.06), (r * 0.92, 1.055), (r * 0.90, 0.99)], 16, (x, y, 0), seuil=50)
        f.matiere("toile", soupe)
        f.tour([(r * 0.92, 1.005), (0, 1.012)], 14, (x, y, 0))
        if d == 0:
            for s in (-1, 1):
                f.matiere("laiton")
                f.tube([(x + s * r * 1.02, y - 0.05, 0.99), (x + s * (r + 0.055), y, 0.985), (x + s * r * 1.02, y + 0.05, 0.99)], 0.010, 5, bouts=False)
            q = monceau(r * 0.72, 0.07, a, 0.0) + (x, y, 1.012)
            g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0.024, -0.004), (0.017, 0.010), (0, 0.013)], 5, seuil=100)))
            semer(f, g, q[:11], teintes=teinter(f, ["#F2E2B8", "#C9443A", "#7F9C48"], 11))
            f.matiere("bois_clair", "#C9A988")                                   # la louche
            f.tube([(x + r * 0.2, y + r * 0.3, 1.01), (x + r * 0.95, y + r * 0.9, 1.30)], 0.010, 5)
        f.prise(f"Fumee_{k:02d}", (x, y, 1.08))
    # La hotte de cuivre et sa cheminée, qui crève le parasol.
    cx, cy = -0.16, -0.575
    with fin(f, 1.6):
        f.matiere("laiton", "#D8A088")
        hotte = [(0.405, 1.70), (0.410, 1.745), (0.340, 1.79), (0.190, 1.97), (0.095, 2.12), (0.088, 2.98)]
        f.tour(hotte if d < 2 else [hotte[1], hotte[3], hotte[4], hotte[5], (0, 3.02)], 14 if d < 2 else 6, (cx, cy, 0), seuil=40)
        if d < 2:
            f.tour([(0.392, 1.705), (0.085, 2.09)], 14, (cx, cy, 0), sens=-1)
            f.tour([(0.088, 2.42), (0.115, 2.44), (0.115, 2.48), (0.088, 2.50)], 10, (cx, cy, 0))
            f.tour([(0.090, 2.94), (0.120, 2.97), (0.090, 3.00)], 10, (cx, cy, 0))
            f.tour([(0, 3.095), (0.165, 3.075), (0.135, 3.13), (0.030, 3.20), (0, 3.23)], 10, (cx, cy, 0), seuil=50)
            for k in range(3):
                t = TAU * k / 3
                f.tube([(cx + 0.085 * math.cos(t), cy + 0.085 * math.sin(t), 2.96), (cx + 0.125 * math.cos(t), cy + 0.125 * math.sin(t), 3.09)], 0.006, 3, bouts=False)
    f.prise("Fumee_02", (cx, cy, 3.10))
    # Le gril : une auge de fer, la braise, huit brochettes au garde-à-vous.
    c = np.array([0.76, -0.525, 0.86])
    with f.repere(c, 34):
        if d < 2:
            f.matiere("bois_sombre", "#5A5254")
            f.boite((0, 0, 0.075), (0.62, 0.30, 0.15), 0.008, fil="x", haut=(1.06, 1.10), sans=("-z", "+z"))
            for s in (-1, 1):
                f.boite((s * 0.27, 0, 0.015), (0.03, 0.26, 0.03), 0)
            f.matiere("verre_chaud", "#FF7430")
            f.boite((0, 0, 0.137), (0.652, 0.326, 0.02), 0, sans=("-z", "-x", "+x", "-y", "+y"))
        if d == 0:
            morceaux = ["#B5652C", "#C9443A", "#D9A24A", "#8C4A2A", "#7F9C48"]
            g = gabarit(lambda g: (g.matiere("toile"), g.boite((0, 0, 0), (0.040, 0.050, 0.036), 0, haut=(0.8, 0.85))))
            q, t = [], []
            for k in range(8):
                x = -0.255 + 0.073 * k
                f.matiere("bois_clair", "#E8D0A8")
                f.tube([(x, -0.24, 0.165), (x, 0.15, 0.170)], 0.005, 3, bouts=False)
                for j in range(4):
                    q.append((x + 0.003 * (j % 2), -0.105 + 0.058 * j, 0.170)), t.append(lineaire(morceaux[(k + 2 * j) % 5]))
            semer(f, g, q, tours=a.uniform(-14, 14, len(q)), teintes=np.array(t) * a.uniform(0.85, 1.1, (len(q), 1)))
        f.prise("Fumee_03", (0, 0, 0.24))
    # Les paniers à vapeur, empilés à gauche ; celui du dessus est ouvert sur ses brioches.
    p = np.array([-1.02, -0.40, 0.86])
    if d < 2:
        for k in range(3):
            f.matiere("bois_clair", ("#E8D0A8", "#DCC094")[k % 2])
            f.tour([(0.165, 0.005 + 0.105 * k), (0.170, 0.02 + 0.105 * k), (0.170, 0.088 + 0.105 * k), (0.165, 0.103 + 0.105 * k)] + ([(0.150, 0.103 + 0.21), (0.150, 0.265)] if k == 2 else []), 14, p, seuil=40)
        f.matiere("toile", CREME)
        f.tour([(0.152, 0.275), (0, 0.275)], 12, p)
        if d == 0:
            g = gabarit(lambda g: (g.matiere("toile"), g.tour([(0.046, 0), (0.050, 0.016), (0.034, 0.040), (0.008, 0.050), (0, 0.048)], 8, seuil=80)))
            semer(f, g, np.array([(0.075 * math.cos(t), 0.075 * math.sin(t), 0.275) for t in np.arange(5) / 5 * TAU]) + p, teintes=np.tile(lineaire("#F6EBD4"), (5, 1)))
            f.matiere("bois_clair", "#DCC094")                                   # le couvercle, appuyé contre la pile
            f.tour([(0, 0), (0.168, 0), (0.168, 0.02), (0.10, 0.045), (0, 0.05)], 14, p + (0.18, -0.115, 0.155), base=rotation("z", -0.7) @ rotation("y", math.radians(72)))
        f.prise("Fumee_04", p + (0, 0, 0.36))
    elif d == 2:
        f.matiere("toile", "#A8875A")
        f.tour([(0.17, 0), (0.17, 0.32), (0, 0.32)], 8, p)
    # Les bols : une pile par taille, et deux servis qui attendent.
    if d == 0:
        for x, y, r, k0, t in ((-0.76, -0.60, 0.072, 5, "#DCE6EA"), (-0.70, -0.76, 0.056, 4, "#A9C4D0")):
            for k in range(k0):
                f.matiere("tuile", t)
                f.tour([(r * 0.5, 0), (r * 0.9, 0.028), (r, 0.048)] + ([(r * 0.9, 0.048), (r * 0.5, 0.014), (0, 0.012)] if k == k0 - 1 else []), 9, (x, y, 0.86 + 0.021 * k), seuil=70)
        for x, y, s in ((0.36, -0.86, "#D98436"), (-0.12, -0.93, "#8FA84E")):
            bol(f, (x, y, 0.86), 0.072, 0.056, "#E8E0D2", s)
        ardoise(f, (-0.94, -0.665, 0.86), "3", 0.14, 0.10, -34, 14)
        ardoise(f, (0.50, -0.875, 0.86), "5", 0.13, 0.095, 24, 14)
    # Derrière : une table basse, les jarres, les légumes de demain ; au-dessus, louches et piments.
    f.matiere("bois_sombre", BOIS_USE)
    if d >= 2:
        f.boite((0, 0.72, 0.36), (1.30, 0.34, 0.72), 0, sans=("-z",))
    else:
        f.boite((0, 0.72, 0.70), (1.34, 0.36, 0.05), 0.008, fil="x")
        for x in (-0.60, 0.60):
            f.boite((x, 0.72, 0.34), (0.05, 0.32, 0.68), 0.005, fil="z", sans=("-z",))
        jarre(f, (-0.46, 0.73, 0.725), 0.130, 0.34, "#5C7E94")
        jarre(f, (-0.18, 0.76, 0.725), 0.095, 0.25, "#8C5A3C", OCRE)
        h, r = panier(f, (0.30, 0.72, 0.725), 0.19, 0.13, n=10)
        sac(f, (-0.12, 0.74, 0.0), 0.17, 0.38, n=8)
        if d == 0:
            q = monceau(r * 0.95, 0.12, a, 0.4)[:8] + (0.30, 0.72, 0.725 + h)
            charger(f, "racine", q + (0, 0, 0.03), FRUITS["racine"], penche=1.2)
            tonneau_d_eau = (0.36, 0.72, 0)
            from .rue_objets import tonneau
            f.matiere("bois_sombre")
            for k, x in enumerate((-0.42, -0.26, -0.10)):                        # louches et écumoires
                y = 0.80
                f.matiere("laiton", "#F0A078")
                f.tube([(x, y, Z - 0.04), (x, y, Z - 0.36)], 0.006, 4, bouts=False)
                f.tour([(0, -0.030), (0.040, -0.008), (0.044, 0.006), (0, -0.004)], 8, (x, y, Z - 0.37))
            z = Z - 0.10 - 0.045 * np.arange(8)
            g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0, -0.058), (0.011, -0.012), (0.009, 0.006), (0, 0.010)], 4, seuil=100)))
            q = np.concatenate([np.stack([0 * z + 0.42 + s * 0.022, 0 * z + 0.80 + 0.018 * np.cos(np.arange(8) * 2.3), z], 1) for s in (-1, 1)])
            semer(f, g, q, teintes=teinter(f, ["#C9342C", "#D9502C"], 16), bases=np.stack([rotation("y", s * 0.55) for s in (-1,) * 8 + (1,) * 8]))
            tonneau(f, tonneau_d_eau, 0.17, 0.46)
    if d == 0:
        for x, y in ((-0.86, -0.60), (0.80, -0.62)):
            petite_lanterne(f, (x * 1.08, y * 1.05, Z - 0.05), 0.24, "#FFD9A0", 0.08)
    for k, x in enumerate((-0.93, 0.86)):
        f.prise(f"Lumiere_{k:02d}", (x, -0.66, Z - 0.26))
    f.volume_convexe([(x, y, z) for x, y in ext[:: max(1, m // 5)] + [ext[-1], (0.95, -0.12), (-0.95, -0.12)] for z in (0, 0.90)])
    f.volume((0, 0.72, 0.36), (1.34, 0.36, 0.72))
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.volume((sx * 1.0, sy * 0.675, Z / 2), (0.13, 0.13, Z))
    return _etal_fini(f, {"calcaire_taille": OS} if d < 2 else {"calcaire_taille": OS, "laiton": "laiton", "bois_sombre": "toile"})


CATALOGUE = {
    "SM_AEL_OST_Etal_A": Actif(etal_a, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="fruits et graines ; le marchand se tient à la prise `Marchand`"),
    "SM_AEL_OST_Etal_B": Actif(etal_b, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="étoffes et tapis"),
    "SM_AEL_OST_Etal_C": Actif(etal_c, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="horlogerie et lanternes ; prise `Aiguilles` sur le grand cadran"),
    "SM_AEL_OST_Etal_D": Actif(etal_d, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="soupes et brochettes ; prises `Fumee_00` à `Fumee_04` et `Feu_00`"),
}
