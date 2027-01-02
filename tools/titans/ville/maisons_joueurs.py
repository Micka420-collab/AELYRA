"""Les deux maisons des joueurs, vues de dehors : on économise des semaines pour en pousser la porte.

La Maison du Quai Neuf est une voiture de caravane garée pour toujours le long de son quai ; celle des Horaires, une petite gare
que l'on habite. Emprise de chacune : 12,5 x 10 m au plus, avant-toits compris. Budget : 35 000 triangles au niveau 0.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, lineaire, unitaire
from .maisons_caracteres import _tympans, _voiture
from .maisons_outils import *
from .maisons_outils import _lueur, _sans_tranche
from .maisons_pieces import *

VERDET = ("#3C7672", "#4A8581", "#326563", "#5A948E")            # les écailles des deux maisons : le vert-de-gris clair
CUIVRE = "#CFE2D8"


# ------------------------------------------------------------------------------------------------ petites pièces
def _disque(f, r, n=20):
    """Un cercle, avec autant de côtés que `Forge.tour` en garderait à ce niveau de détail."""
    n = max(5, int(n / (1 + 0.75 * f.detail)))
    return [(r * math.cos(a), r * math.sin(a)) for a in np.arange(n) / n * TAU]


def _cadran(f, p, r=0.4, heure=10.2, tour=0.0):
    """Une horloge de quai bâtie à la main : un disque de nacre éclairé, douze traits, deux aiguilles, un cercle de laiton."""
    with f.repere(p, tour):
        f.matiere("verre_chaud", "#FFF3DC")
        f.prisme(_disque(f, r), 0, 0.02, base=kit.FACADE, sans=("bas", "cotes"))
        if f.detail >= 2:
            return
        f.matiere("laiton", LAITON)
        f.tour([(r * 1.16, -0.02), (r * 1.16, 0.05), (r * 1.06, 0.09), (r * 0.98, 0.02)], 20, base=kit.FACADE)
        f.matiere("fer_noir")
        for k in range(12 if f.detail == 0 else 0):
            a = TAU * k / 12
            c, s, l = math.cos(a), math.sin(a), 0.17 if k % 3 == 0 else 0.10
            f.poutre((c * r * (0.90 - l), -0.024, s * r * (0.90 - l)), (c * r * 0.90, -0.024, s * r * 0.90), 0.05 * r if k % 3 == 0 else 0.03 * r, 0.008, 0, dessus=(0, -1, 0))
        for t, l, w in ((heure % 12 / 12, 0.52, 0.085), (heure % 1, 0.80, 0.055)):
            a = math.pi / 2 - TAU * t
            c, s = math.cos(a), math.sin(a)
            f.poutre((-c * r * 0.16, -0.045, -s * r * 0.16), (c * r * l, -0.045, s * r * l), w * r, 0.012, 0, dessus=(0, -1, 0))
        f.matiere("laiton", LAITON)
        f.tour([(0.08 * r, 0.02), (0.08 * r, 0.06), (0, 0.07)], 8, base=kit.FACADE)


def _neuf(f, p, r=0.30, tour=0.0, plaque=True):
    """Le chiffre du quai : un 9 de laiton sur sa plaque d'émail. Le quai est-il neuf, ou le neuvième ? Personne n'a tranché."""
    if f.detail >= 2:
        return
    with f.repere(p, tour):
        if plaque:
            f.matiere("crepi", NUIT)
            f.prisme(_disque(f, r), 0, 0.03, base=kit.FACADE, sans=("bas",))
            f.matiere("laiton", LAITON)
            f.tour([(r * 1.12, 0.0), (r * 1.12, 0.045), (r * 0.96, 0.045), (r * 0.96, 0.02)], 20, base=kit.FACADE)
        if f.detail:
            return
        f.matiere("laiton", LAITON)
        a = np.radians(np.linspace(-10, 350, 13))
        q = [(r * 0.27 * math.cos(t), -0.05, r * 0.20 + r * 0.27 * math.sin(t)) for t in a]
        queue = [(r * 0.27, -0.05, r * 0.16), (r * 0.24, -0.05, -r * 0.18), (r * 0.10, -0.05, -r * 0.46), (-r * 0.16, -0.05, -r * 0.58)]
        f.tube(q, [(0.055 * r, 0.02)] * len(q), section=kit.CARRE, haut=(0, 1, 0), bouts=False, seuil=40)
        f.tube(queue, [(0.055 * r, 0.02), (0.075 * r, 0.02), (0.065 * r, 0.02), (0.035 * r, 0.02)], section=kit.CARRE, haut=(0, 1, 0), lisse=9, seuil=40)


def _erable(f, p, h=4.6, r=1.35, cartes=66, sol=0.0, dessins=("erable_a", "erable_b")):
    """Un érable rouge : un tronc qui se tord, trois branches, trois nuages de feuilles. `h` : le milieu de la couronne."""
    p = np.asarray(p, float)
    lobes = ((0.0, 0.0, 0.12, 0.72), (-0.42, 0.18, -0.16, 0.54), (0.40, -0.22, -0.10, 0.56))      # centre et rayon, en fractions de r
    if f.detail >= 2:
        f.matiere("crepi", "#B4502F")
        for x, y, z, q in lobes[:1] if f.detail >= 3 else lobes:
            q = q * (1.25 if f.detail >= 3 else 1.05) * r
            f.tour([(0, -q * 0.72), (q, -q * 0.10), (0, q * 0.80)] if f.detail >= 3 else [(0, -q * 0.75), (q * 0.95, -q * 0.15), (q * 0.7, q * 0.5), (0, q * 0.80)], 5 if f.detail >= 3 else 6, p + (x * r, y * r, h + z * r), seuil=80)
        if f.detail >= 3:
            return
    f.matiere("bois_sombre", "#C7AE9C")
    tronc = [p + (0, 0, sol - 0.05), p + (0.10, 0.02, h * 0.30), p + (-0.12, 0.05, h * 0.58), p + (0.04, 0.0, h * 0.92)]
    f.tube(tronc, [0.19, 0.13, 0.11, 0.04], {0: 7, 1: 5}.get(f.detail, 3), bouts=False, lisse={0: 10, 1: 5}.get(f.detail))
    if f.detail >= 2:
        return
    for k, (x, y, z, q) in enumerate(lobes):
        b, c = p + (-0.08, 0.04, h * (0.50 + 0.05 * k)), p + (x * r, y * r, h + z * r)
        f.tube([b, (b + c) / 2 + (0.10 * (k - 1), 0, -0.12), c], [0.075, 0.050, 0.018], 5 if f.detail == 0 else 3, bouts=False, lisse=6 if f.detail == 0 else None)
    f.matiere("feuillage")
    m = cartes if f.detail == 0 else cartes // 3
    for i, (x, y, z, q) in enumerate(lobes):
        n = round(m * (0.44, 0.27, 0.29)[i])
        for k in range(n):
            h_ = 1 - 1.7 * (k + 0.5) / n                        # une spirale de haut en bas, chaque rameau tourné vers le dehors
            a, c = k * 2.39996 + i, math.sqrt(max(0.0, 1 - h_ * h_))
            d = np.array([c * math.cos(a), c * math.sin(a), h_])
            lacet, pente = a + f.alea.uniform(-0.9, 0.9), 0.75 * h_ + f.alea.uniform(-0.35, 0.35)
            e = np.array([math.cos(lacet) * math.cos(pente), math.sin(lacet) * math.cos(pente), math.sin(pente)])
            u = np.array([-math.sin(lacet), math.cos(lacet), 0.0])
            v = np.cross(e, u)
            roulis = f.alea.uniform(-0.7, 0.7)
            u, v = u * math.cos(roulis) + v * math.sin(roulis), v * math.cos(roulis) - u * math.sin(roulis)
            w = q * r * (0.86 if f.detail == 0 else 1.35) * f.alea.uniform(0.85, 1.12)
            ecart = 0.78 if k % 3 else 0.48
            f._teinte = lineaire(("#FFFFFF", "#F2D9C6", "#FFE4C4", "#DDB49E")[k % 4]) * (0.58 + 0.42 * (0.5 + 0.5 * h_)) * (1.0 if k % 3 else 0.8)
            with f.repere(p + (x * r, y * r, h + z * r) + d * q * r * ecart, base=np.stack([u, -e, v], 1)):
                f.carton((0, 0, 0), w, w, kit.case(dessins[k % len(dessins)]), recto_verso=True)


def _longue_vue(f, p, tour=0.0):
    """La longue-vue de laiton sur son trépied."""
    if f.detail >= 2:
        return
    with f.repere(p, tour):
        f.matiere("bois_sombre")
        for a in (0.5, 2.6, 4.7):
            f.tube([(0, 0, 1.05), (0.34 * math.cos(a), 0.34 * math.sin(a), 0)], 0.020, 4, bouts=False)
        f.matiere("laiton", LAITON)
        a, b = np.array([0.0, 0.34, 0.98]), np.array([0.0, -0.62, 1.42])
        u = unitaire(b - a)
        n = 9 if f.detail == 0 else 5
        f.tube([a, a + u * 0.34, a + u * 0.35, a + u * 0.70, a + u * 0.71, b], [0.035, 0.035, 0.050, 0.050, 0.066, 0.070], n, seuil=30)
        f.tour([(0.05, -0.08), (0.05, 0.02), (0, 0.05)], 6, (0, 0, 1.08))


def _chariot(f, p, tour=0.0):
    """Le chariot du quai : deux roues, un plateau de lattes, et les bagages d'un voyage que l'on ne fera plus."""
    if f.detail >= 2:
        return
    with f.repere(p, tour):
        f.matiere("bois_sombre", "#E6CBB4")
        f.boite((0, 0, 0.36), (1.15, 0.62, 0.06), 0.01, fil="x")
        f.matiere("crepi", GARANCE)
        for y in (-0.33, 0.33):
            f.boite((0, y, 0.33), (1.22, 0.05, 0.11), 0.01)
        roue(f, (0.18, -0.38, 0.23), 0.23, 0.05, 6)
        f.matiere("fer_noir")
        f.tube([(-0.55, -0.20, 0.36), (-0.80, -0.20, 0.78), (-0.86, 0, 0.86), (-0.80, 0.20, 0.78), (-0.55, 0.20, 0.36)], 0.020, 4, bouts=False, lisse=11 if f.detail == 0 else 5)
        f.boite((0.48, -0.22, 0.17), (0.05, 0.05, 0.34), sans=("+z", "-z"))
        malle(f, (0.18, 0.02, 0.39), (0.66, 0.44, 0.36), 0, "#8E5A44", leger=f.detail > 0)
        if f.detail == 0:
            valise(f, (-0.33, 0.02, 0.39), (0.46, 0.17, 0.33), 84, NUIT)
            valise(f, (0.16, 0.0, 0.79), (0.48, 0.30, 0.16), 8, OCRE)


def _boite_aux_lettres(f, p, teinte=GARANCE):
    if f.detail >= 2:
        return
    with f.repere(p):
        poteau(f, 0, 0, 0.98, 0.09)
        f.matiere("crepi", teinte)
        f.prisme(kit.baie(0.30, 0.30, 0.9, 6 if f.detail == 0 else 3), -0.17, 0.17, 0.008, base=kit.FACADE, centre=(0, 0, 0.98))
        f.matiere("laiton", LAITON)
        f.boite((0, -0.178, 1.14), (0.17, 0.02, 0.028))
        f.boite((0.165, -0.02, 1.27), (0.02, 0.05, 0.20))
        f.boite((0.165, 0.05, 1.35), (0.02, 0.14, 0.08))


def _pergola(f, x0, x1, y0, y1, z0, z1, n=6, dessins=("liane_a", "liane_b", "lierre")):
    """Quatre poteaux, des chevrons cintrés, et la vigne qui a pris le dessus."""
    if f.detail >= 3:
        return
    for x in (x0, x1):
        for y in (y0, y1):
            poteau(f, x, z0, z1, 0.14, y, collier=(z1 - 0.32,) if f.detail == 0 else ())
    f.matiere("bois_sombre")
    for y in (y0, y1):
        f.boite(((x0 + x1) / 2, y, z1 + 0.06), (x1 - x0 + 0.5, 0.11, 0.15), 0.015, fil="x")
    if f.detail >= 2:
        f.matiere("feuillage", "#C9D9A8")
        f.polygone([(x0 - 0.15, y0 - 0.15, z1 + 0.2), (x1 + 0.15, y0 - 0.15, z1 + 0.2), (x1 + 0.15, y1 + 0.15, z1 + 0.2), (x0 - 0.15, y1 + 0.15, z1 + 0.2)])
        return
    m = n if f.detail == 0 else 3
    for k in range(m):
        x = x0 + (x1 - x0) * k / (m - 1)
        f.boite((x, (y0 + y1) / 2, z1 + 0.19), (0.08, y1 - y0 + 0.55, 0.12), 0.01 if f.detail == 0 else 0, fil="y")
    f.matiere("feuillage")
    for k in range(10 if f.detail == 0 else 4):               # la treille, à plat, et ce qui pend
        with f.repere((f.alea.uniform(x0 + 0.2, x1 - 0.2), f.alea.uniform(y0, y1), z1 + 0.30 + 0.015 * k), f.alea.uniform(0, 360)):
            f.polygone([(-0.62, -0.5, 0), (0.62, -0.5, 0), (0.62, 0.5, 0.05), (-0.62, 0.5, 0.05)], uv=_coins(kit.case("lierre")))
    if f.detail == 0:
        for k in range(9):
            t = (k + 0.5) / 9
            y = y1 if k % 3 == 0 else y0
            f.carton((x0 + (x1 - x0) * t, y + f.alea.uniform(-0.08, 0.08), z1 - 0.24), 0.52, f.alea.uniform(0.6, 0.95), kit.case(dessins[k % 3]), recto_verso=True)


def _coins(c):
    u0, v0, u1, v1 = c
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def _croupe(f, toit, x, long, sens, teinte, nervures=9, dessous=1.0, joint=True):
    """Le bout arrondi d'un toit en berceau : la même courbe, tournée d'un demi-tour. De la tôle de cuivre à joints de laiton."""
    demi = toit.p / 2

    def g(sur=0.0, envers=False):
        def fonction(u, v):
            u, v = np.asarray(u, float), np.asarray(v, float)
            t = (1.5 * math.pi - math.pi * u) if sens < 0 else (0.5 * math.pi - math.pi * u)
            t = t if not envers else (0.5 * math.pi + math.pi * u if sens < 0 else -0.5 * math.pi + math.pi * u)
            q, h = np.interp(v, toit.v, toit.cy) / demi, np.interp(v, toit.v, toit.ch)
            return x + long * q * np.cos(t), toit.y + demi * q * np.sin(t), toit.z + h + sur
        return fonction
    f.matiere("cuivre_patine", teinte)
    nu, nv = {0: (18, 7), 1: (18, 8), 2: (15, 6)}.get(f.detail, (16, 8) if sens < 0 else (12, 4))
    f.nappe(g(), nu, nv)
    if f.detail >= 2:
        return g
    f.matiere("bois_sombre", "#CDB6A6", ombre=0.85)
    s = g(-0.07, True)
    f.nappe(lambda u, v: s(u, 1 - dessous + dessous * v), 14, 3 if dessous < 0.5 else 5)
    if f.detail == 0:
        f.matiere("laiton", LAITON)
        c = g(0.018)
        for k in range(nervures):
            t = np.array([0.04, 0.35, 0.58, 0.76, 0.90, 1.0])
            q = np.stack(np.broadcast_arrays(*c(np.full(6, (k + (0 if joint else 0.5)) / (nervures - (1 if joint else 0))), t)), 1)
            f.tube(q, [(0.028, 0.022)] * 6, section=kit.CARRE, bouts=False, seuil=40)
    return g


# ------------------------------------------------------------------------------------------------ la Maison du Quai Neuf
AXE, DEMI = -0.75, 2.15                                          # l'axe de la voiture et sa demi-largeur
AVANT, FOND = AXE - DEMI, AXE + DEMI                             # y de ses deux flancs : -2.90 et 1.40


def quai_neuf(d):
    """Une longue voiture à salon de verre, garée contre son quai ; une couchette haute sur le toit, une bagagerie et un bain au jardin."""
    f = Maison("SM_AEL_OST_Quai_Neuf", d, 211, style(toits=VERDET, portes=(GARANCE,), enduits=("#F7EBD6",)), garde=("feuillage", "toile"), l=12.5, p=10.0, h=6.5)
    _voie(f)
    toit = _voiture_salon(f)
    _couchette(f)
    _pont_du_toit(f)
    _quai(f)
    _bagagerie(f)
    _jardin_du_quai(f)
    f.volume((-1.1, AXE, 2.45), (9.5, 4.3, 3.0))
    f.volume((-0.65, AXE, 5.5), (5.9, 3.4, 2.2))
    coiffe(f, toit)
    return f.finir()


def _voie(f):
    """Le ballast, les traverses, deux rails de laiton, un butoir peint : la voiture ne repartira pas, mais tout est prêt."""
    if f.detail >= 3:
        return
    f.matiere("calcaire_taille", "#6F7C88")
    f.boite((0, AXE, 0.03), (12.36, 4.75, 0.06), 0, haut=(0.995, 0.97), sans=("-z",))
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", "#D9BFAB")
    for x in ([-5.85, -5.2, -4.5, -3.8, -3.1, 3.4, 4.1, 4.8, 5.5] if f.detail == 0 else [-5.6, -4.5, -3.4, 3.9, 5.0]):
        f.boite((x + f.alea.uniform(-0.05, 0.05), AXE, 0.075), (0.26, 4.55, 0.11), 0, fil="y", sans=("-z",))
    f.matiere("laiton", LAITON)
    for y in (AXE - 1.87, AXE + 1.87):
        f.boite((0, y, 0.165), (12.2, 0.075, 0.09), sans=("-z",))
    f.matiere("bois_sombre")                                    # le butoir
    for y in (AXE - 1.05, AXE + 1.05):
        f.boite((6.02, y, 0.55), (0.22, 0.24, 1.10), 0.02, fil="z", sans=("-z",))
        f.poutre((6.0, y, 0.75), (5.62, y, 0.10), 0.13, 0.13, 0.01)
    f.matiere("crepi", GARANCE)
    f.boite((5.86, AXE, 0.84), (0.13, 2.95, 0.36), 0.02)
    f.matiere("crepi", CREME)
    for k in range(3 if f.detail == 0 else 0):
        f.boite((5.79, AXE - 0.98 + 0.98 * k, 0.84), (0.03, 0.30, 0.34), 0, sans=("+x",))


def _voiture_salon(f):
    """La voiture : un bout tout en verre, un flanc à cinq fenêtres, une plate-forme à l'arrière."""
    x0, x1, bas, haut = -3.80, 3.60, 0.95, 3.75
    toit = Toit(8.35, 4.84, 1.18, haut, "miche", x=0.375, y=AXE, avant=0.95)
    toit.loin = ((11, 4), (6, 3), (2, 2))
    zf = toit.haut(0, AVANT, f.detail) - 0.03                   # les murs montent jusque sous la courbe
    appui, linteau = 1.94, 3.30
    # Le châssis et les roues.
    if f.detail < 2:
        f.matiere("fer_noir", ombre=0.45)
        f.boite((0, AXE, 0.58), (10.2, 3.2, 0.72), sans=("+z", "-z"))
        f.matiere("bois_sombre", "#A08C7C", ombre=0.55)
        f.polygone(_plan_salon(x0, 4.5, 9)[::-1])
        for x in (-4.62, -3.62, 3.62, 4.62):
            for y, t in ((AXE - 1.87, 0), (AXE + 1.87, 180)):
                if t and x > 0:
                    continue                                    # la bagagerie les cache
                with f.repere((x, y, 0.61), t):
                    roue(f, (0, 0, 0), 0.40, 0.10, 8 if not t else 6)
        f.matiere("fer_noir")
        for x in (-4.12, 4.12):
            f.tube([(x - 0.78, AXE - 1.93, 0.86), (x, AXE - 1.97, 0.66), (x + 0.78, AXE - 1.93, 0.86)], [(0.05, 0.035)] * 3, section=kit.CARRE, lisse=7 if f.detail == 0 else 3)
    # Les deux flancs et le mur de la plate-forme.
    for cote, y in (("rue", -AVANT), ("jardin", FOND)):
        with f.mur(cote, y - NU):
            a, b = (x0, x1) if cote == "rue" else (-x1, -x0)
            bandes = ((bas - (0.55 if f.detail >= 2 else 0), appui, NUIT, 1.0), (appui, linteau, CREME, 0.92), (linteau, zf, NUIT, 0.6))
            for za, zb, t, h in bandes if f.detail < 3 or cote == "rue" else ((0.4, zf, NUIT, 1.0),):
                f.matiere("crepi", t)
                panneau(f, a, b, za, zb, haut=h)
            if f.detail < 2:
                for z, h, m in ((bas + 0.06, 0.14, 1), (appui, 0.08, 0), (linteau, 0.08, 0)):
                    f.matiere("bois_sombre" if m else "laiton", None if m else LAITON)
                    f.boite(((a + b) / 2, -0.012, z), (b - a, 0.07, h), sans=("+y", "+x", "-x"))
            if f.detail == 0:
                f.matiere("crepi", lineaire(NUIT) * 0.72)
                for x in np.linspace(a + 0.12, b - 0.12, 20):
                    if cote == "jardin" or abs(x) > 0.92:
                        f.boite((x, -0.012, 1.46), (0.05, 0.03, 0.82), sans=("+y", "+z", "-z"))
    f.matiere("crepi", NUIT)
    with f.mur("droite", x1 - NU, x=AXE):
        panneau(f, -DEMI, DEMI, bas, 3.40)
        glace(f, -1.15, appui + 0.05, 1.0, 1.15, chaud=True, linge="mi")
        glace(f, 1.15, appui + 0.05, 1.0, 1.15, chaud=True)
        glace(f, 0, bas + 0.10, 0.86, 2.15, chaud=True, r=0.24, traverse=0.45)
    toit.pignon(f, x1, 3.40, NUIT, "droite", portee=2 * DEMI)
    with f.mur("rue", -AVANT):
        for x, l, linge_ in ((-3.08, 1.02, "deux"), (-1.86, 1.02, None), (1.86, 1.02, "mi"), (3.05, 0.96, None)):
            glace(f, x, appui + 0.10, l, 1.14, chaud=True, linge=linge_)
        _portiere(f, 0, 0.90)
        if f.detail < 3:
            applique(f, (-0.98, 0, 2.86), 0.46, 0.26)
            applique(f, (0.98, 0, 2.86), 0.46, 0.26)
        _neuf(f, (3.05, 0.02, 1.47), 0.46, plaque=False)
    with f.mur("jardin", FOND):
        for x, linge_ in ((-0.2, "mi"), (2.9, "deux")):
            glace(f, x, appui + 0.10, 1.02, 1.14, chaud=True, linge=linge_)
        with f.repere((1.38, -0.004, bas + 0.05)):
            glace(f, 0, 0, 0.86, 2.15, chaud=True, r=0.24, traverse=0.45)
        applique(f, (0.72, 0, 2.95), 0.40, 0.24)
    _salon(f, x0, bas, zf)
    # Les toits : des écailles sur la voiture, du cuivre à ses deux bouts.
    toit.couvrir(f, VERDET, (0.52, 0.50), rive=None, faitage=False)
    _croupe(f, toit, x0, 2.38, -1, CUIVRE, 10, 0.32)
    _croupe(f, toit, 4.55, 1.16, 1, CUIVRE, 7, 1.0)
    if f.detail < 3:
        z = haut + 0.005
        rond = [(4.55 + 1.16 * math.cos(a), AXE + 2.42 * math.sin(a), z) for a in np.radians(np.linspace(-90, 90, {0: 11, 1: 6}.get(f.detail, 4)))]
        rond += [(x0 + 2.38 * math.cos(a), AXE + 2.42 * math.sin(a), z) for a in np.radians(np.linspace(90, 270, {0: 15, 1: 8}.get(f.detail, 5)))]
        f.matiere("laiton", LAITON)
        f.tube(np.array(rond + rond[:1]), [(0.055, 0.095)] * (len(rond) + 1), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, bouts=False, seuil=40)
        for x, l in ((x0, 2.42), (4.55, 2.42)) if f.detail < 2 else ():    # le jonc qui couvre la couture des deux toitures
            v = np.linspace(0.0, 1.0, 9 if f.detail == 0 else 5)
            q = np.concatenate([np.stack(np.broadcast_arrays(*toit.pan(c, 0.05)(np.full(len(v), 0.0 if x < 0 else 1.0), v if c > 0 else v[::-1])), 1)[c > 0:] for c in (-1, 1)])
            f.tube(q, [(0.06, 0.035)] * len(q), section=kit.CARRE, haut=(1, 0, 0), seuil=40)
    _plate_forme(f, x1, bas)
    return toit


def _plan_salon(x0, x1, n):
    """Le plan de la voiture : deux flancs droits, un demi-cercle à gauche, une plate-forme arrondie à droite."""
    q = [(x0 + DEMI * math.cos(a), AXE + DEMI * math.sin(a), 0.95) for a in np.radians(np.linspace(90, 270, n + 1))]
    return q + [(x1 + math.cos(a), AXE + DEMI * math.sin(a), 0.95) for a in np.radians(np.linspace(-90, 90, n + 1))]


def _salon(f, x0, bas, zf, n=9):
    """Le salon panoramique : neuf pans de verre du plancher au plafond, une frise de carreaux de couleur, une banquette dessous."""
    n = {3: 3}.get(f.detail, n if f.detail < 2 else 5)
    appui, traverse, linteau = 1.46, 2.98, 3.38
    ap, w = DEMI * math.cos(math.pi / n / 2), 2 * DEMI * math.sin(math.pi / n / 2)
    for k in range(n):
        a = math.radians(270 - 180 * (k + 0.5) / n)
        with f.repere((x0 + ap * math.cos(a), AXE + ap * math.sin(a), 0), math.degrees(a) + 90):
            f.matiere("crepi", NUIT)
            f.polygone([(-w / 2, 0, bas - (0.55 if f.detail >= 2 else 0)), (w / 2, 0, bas - (0.55 if f.detail >= 2 else 0)), (w / 2, 0, appui), (-w / 2, 0, appui)])
            f.polygone([(-w / 2, 0, linteau), (w / 2, 0, linteau), (w / 2, 0, zf), (-w / 2, 0, zf)])
            n0 = len(f.lots)
            f.matiere("verre_chaud", "#FFF0D8")
            haut = traverse if f.detail == 0 else linteau
            f.polygone([(-w / 2, 0, appui), (w / 2, 0, appui), (w / 2, 0, haut), (-w / 2, 0, haut)])
            _lueur(f, n0, True, appui, haut - appui + 0.8)
            if f.detail >= 2:
                continue
            if f.detail == 0:
                for i in range(3):                              # la frise d'ambre et de jade
                    f.matiere("verre_chaud", ("#FFB064", "#8FD8BE", "#FF8E62", "#FFD58A")[(i + k) % 4])
                    f.polygone([(-w / 2 + w * i / 3, 0, traverse), (-w / 2 + w * (i + 1) / 3, 0, traverse), (-w / 2 + w * (i + 1) / 3, 0, linteau), (-w / 2 + w * i / 3, 0, linteau)])
                if k in (0, 1, 7, 8):
                    rideau(f, 0, appui, w * 0.94, traverse - appui, 0.0, "deux", chaud=True)
                _ombres(f, k, appui + 0.05, traverse - appui - 0.05)
            f.matiere("bois_sombre")
            for z, h, e in ((bas + 0.06, 0.14, 0.09), (appui, 0.11, 0.15), (linteau, 0.09, 0.10)) + (((traverse, 0.06, 0.08),) if f.detail == 0 else ()):
                f.boite((0, -0.012, z + 0.003 * (k % 2)), (w + 0.03, e, h), sans=("+y", "+x", "-x"))
            f.matiere("laiton", LAITON)
            f.boite((-w / 2, 0.0, (appui + linteau) / 2), (0.075, 0.12, linteau - appui), sans=("+y", "+z", "-z"))
            if f.detail:
                continue
            f.boite((0, -0.012, (appui + traverse) / 2), (0.028, 0.032, traverse - appui), sans=("+y", "+z", "-z"))
            for i in (1, 2):
                f.boite((-w / 2 + w * i / 3, -0.012, (traverse + linteau) / 2), (0.022, 0.03, linteau - traverse), sans=("+y", "+z", "-z"))
            f.matiere("crepi", CREME)
            f.boite((0, -0.01, (bas + appui) / 2 + 0.05), (w * 0.66, 0.03, 0.22), sans=("+y",))
            f.matiere("crepi", NUIT)
            f.boite((0, -0.012, (bas + appui) / 2 + 0.05), (w * 0.54, 0.04, 0.13), sans=("+y",))


def _balustrade(f, points, h=0.92, pas=0.24):
    """Un garde-corps de laiton qui suit une courbe : deux lisses, des barreaux fins, une onde entre les deux."""
    q = np.asarray(points, float)
    z = np.array([0, 0, 1.0])
    n = {0: 6, 1: 4}.get(f.detail, 4)
    f.matiere("bois_sombre")
    f.tube(q + z * h, [(0.055, 0.035)] * len(q), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, seuil=40)
    f.matiere("laiton", LAITON)
    f.tube(q + z * 0.12, [(0.026, 0.026)] * len(q), section=kit.CARRE, bouts=False, seuil=40)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    m = max(3, round(s[-1] / (pas if f.detail == 0 else 3 * pas)))
    au = lambda t: np.stack([np.interp(t * s[-1], s, q[:, k]) for k in range(3)], -1)
    for k in range(m + 1):
        c = au(np.array(k / m))
        f.tube([c, c + z * h], 0.030 if k % 6 == 0 else 0.013, n if k % 6 == 0 else 3, bouts=False)
    if f.detail == 0:
        t = np.linspace(0, 1, 4 * round(s[-1] / 0.72) + 1)
        f.tube(au(t) + z * (h * 0.70 + 0.10 * np.sin(np.arange(len(t)) * math.pi / 2))[:, None], [(0.018, 0.022)] * len(t), section=kit.CARRE, bouts=False, seuil=50)


def _plate_forme(f, x1, bas):
    """Le balcon de queue : un plancher arrondi, des colonnettes de laiton, une lanterne, deux tampons."""
    if f.detail >= 3:
        return
    n = {0: 10, 1: 5}.get(f.detail, 3)
    bord = [(4.5 + 1.0 * math.cos(a), AXE + DEMI * math.sin(a)) for a in np.radians(np.linspace(-90, 90, n + 1))]
    f.matiere("bois_sombre", "#E2CDBE")
    f.prisme([(x1 - 0.02, AVANT)] + bord + [(x1 - 0.02, FOND)], bas - 0.16, bas + 0.02, 0.012, sans=() if f.detail < 2 else ("bas",))
    if f.detail >= 2:
        f.matiere("fer_noir", ombre=0.5)
        f.boite((4.35, AXE, 0.44), (1.5, 3.4, 0.80), sans=("+z", "-z", "-x"))
        return
    q = [(x - 0.06 * (x - 4.5), AXE + (y - AXE) * 0.965, bas + 0.02) for x, y in bord]
    _balustrade(f, [(x1 + 0.35, AVANT + 0.075, bas + 0.02)] + q + [(x1 + 0.12, FOND - 0.075, bas + 0.02)])
    f.matiere("laiton", LAITON)
    for a in (-88, -36, 36, 88):
        a = math.radians(a)
        x, y = 4.5 + 0.94 * math.cos(a), AXE + 2.06 * math.sin(a)
        f.tour([(0.075, 0), (0.075, 0.10), (0.042, 0.16), (0.036, 1.2), (0.052, 1.24), (0.036, 1.30), (0.034, 2.45), (0.08, 2.62), (0.10, 2.78)] if f.detail == 0 else [(0.05, 0), (0.04, 2.78)], 7 if f.detail == 0 else 4, (x, y, bas + 0.02))
    for y in (AXE - 1.0, AXE + 1.0):
        tampon(f, (5.32, y, bas - 0.12), 1, 0.18)
    _veilleuse(f, (4.55, AXE, 3.72), 0.52, tige=[(4.55, AXE, 4.84)])
    chaise(f, (4.35, AXE + 1.2, bas + 0.02), 215)
    plante(f, (4.95, AXE + 0.95, bas + 0.02), 0.17, 0.28, "fougere", ARDOISE)


def _couchette(f):
    """La couchette haute : une petite voiture posée sur la grande, ses fenêtres rondes et son lanterneau."""
    y0, y1, z0, z1 = AXE - 1.70, AXE + 1.70, 4.32, 6.42
    a, b = _voiture(f, -3.55, 2.25, y0, y1, z0, z1, bas=NUIT, bande=CREME, r=0.50, appui=0.98, linteau=0.42, lattes="rjd", sous=0.0)
    toit = Toit(6.70, 4.16, 1.12, z1, "miche", 1.25, 0.34, sourcils=[(-0.05, 1.05, 0.50, -1)], x=-0.65, y=AXE)
    toit.loin = ((12, 5), (8, 3), (3, 2))
    _tympans(f, toit, (-3.55, 2.25, y0, y1), z1, NUIT, r=0.45)
    with f.mur("rue", -y0):
        for x in (-2.85, -1.98, 0.66, 1.52):
            glace(f, x, a + 0.05, 0.66, b - a - 0.12, chaud=x != 0.66, r=0.24, traverse=0.55, linge="mi" if x < -2 else None)
        with f.repere((-0.68, -0.02, 4.92)):
            glace(f, 0, 0, 1.30, 1.50, chaud=True, r=0.62, traverse=0.44, linge="deux")
        balcon(f, -0.68, 4.86, 1.75, 0.42, motif="vague", consoles=0, fleurs=True, h=0.55)
    with f.mur("jardin", y1):
        for x in (-1.3, 0.6, 2.5):
            glace(f, x, a + 0.05, 0.80, b - a - 0.12, chaud=x > 0, r=0.24, traverse=0.55, loin=False)
    with f.mur("droite", 2.25, x=AXE):
        glace(f, 0, 5.06, 0.82, 1.72, chaud=True, r=0.30, traverse=0.45)
        _veilleuse(f, (0.66, -0.16, 6.30), 0.30, tige=[(0.66, -0.16, 6.34), (0.66, -0.11, 6.40), (0.66, 0, 6.40)])
    with f.mur("gauche", 3.55, x=-AXE):
        glace(f, 0, a + 0.05, 1.05, b - a - 0.12, chaud=True, r=0.24, traverse=0.55, loin=False)
    toit.couvrir(f, VERDET, (0.50, 0.48), dos=(0.55, 0.52))
    lanterneau(f, -0.65, AXE, toit.haut(-0.65, AXE), 3.9, 1.15, 0.46, n=6, corps=NUIT, cuivre=CUIVRE)
    fumee(f, 1.25, AXE + 1.05, toit.haut(1.25, AXE + 1.05) - 0.2, toit.haut(-0.65, AXE) + 0.95)
    coiffe(f, toit)


def _pont_du_toit(f):
    """Le pont du toit : un plancher, une toile rayée, une longue-vue ; c'est là que l'on boit son thé quand le Titan marche."""
    x0, x1, y0, y1, z = 2.20, 5.25, AXE - 1.62, AXE + 1.62, 5.06
    if f.detail >= 3:
        return
    dalle(f, x0, x1, y0, y1, z, 0.12, "bois_sombre", "#EAD4C2", 0.02)
    if f.detail < 2:
        f.matiere("bois_sombre")
        for y in (y0 + 0.10, y1 - 0.10):
            f.boite(((x0 + x1) / 2, y, z - 0.21), (x1 - x0 - 0.1, 0.13, 0.18), 0.01, fil="x")
        for x in (2.7, 3.6, 4.45):
            for y in (y0 + 0.10, y1 - 0.10):
                f.boite((x, y, z - 0.45), (0.11, 0.11, 0.40), 0, fil="z", sans=("+z", "-z"))
    rambarde(f, [(x0 + 0.1, y0 + 0.06, z), (x1 - 0.06, y0 + 0.06, z), (x1 - 0.06, y1 - 0.06, z), (x0 + 0.1, y1 - 0.06, z)], 0.88, "croix", 1.5)
    velum(f, x0 + 0.30, x1 + 0.02, y0 - 0.05, y1 + 0.05, 7.02, 7.40, creux=0.22, n=8, teintes=(INDIGO, ECRU), poteaux=((x1 - 0.06, y0 + 0.06), (x1 - 0.06, y1 - 0.06)), base=z)
    _longue_vue(f, (4.72, y0 + 0.62, z), -28)
    chaise(f, (3.75, AXE + 0.35, z), 25)
    if f.detail == 0:
        f.matiere("bois_sombre", "#E2C2A6")
        f.tour([(0.04, 0), (0.04, 0.52), (0.30, 0.54), (0.30, 0.58), (0, 0.58)], 10, (3.05, AXE + 0.55, z))
        f.matiere("laiton", LAITON)
        f.tour([(0.05, 0.58), (0.10, 0.64), (0.10, 0.72), (0.04, 0.78), (0, 0.80)], 8, (3.05, AXE + 0.55, z))
    plante(f, (2.62, y0 + 0.34, z), 0.18, 0.30, "lavande", ROUILLE)
    plante(f, (4.88, y1 - 0.36, z), 0.22, 0.36, "erable_vert", ARDOISE, 1.2)
    f.volume(((x0 + x1) / 2, AXE, z - 0.2), (x1 - x0, y1 - y0, 0.4))


def _quai(f):
    """Le quai : quatre marches, un banc, un chariot, une horloge, et le sémaphore qui dit si l'on est chez soi."""
    x0, x1, y0, y1, h, l = -2.85, 3.10, -4.85, AVANT - 0.10, 0.75, 1.95
    pierre = f.s.socle
    if f.detail >= 2:
        f.matiere("calcaire_taille", pierre)
        f.boite(((x0 + x1) / 2, (y0 + y1) / 2, h / 2), (x1 - x0, y1 - y0, h), sans=("-z", "+y"))
        if f.detail >= 3:
            return
    else:
        f.matiere("calcaire_taille", pierre)
        for a, b in ((x0, -l / 2), (l / 2, x1)):
            f.boite(((a + b) / 2, (y0 + y1) / 2, (h - 0.12) / 2), (b - a, y1 - y0, h - 0.12), 0, haut=(0.99, 0.985), sans=("-z", "+y", "+z"))
            f.matiere("calcaire_taille", lineaire(pierre) * 1.30)
            f.boite(((a + b) / 2, (y0 + y1) / 2 - 0.02, h - 0.06), (b - a + 0.08, y1 - y0 + 0.08, 0.12), 0.025, fil="x")
            f.matiere("calcaire_taille", pierre)
        f.boite((0, (-3.95 + y1) / 2, h / 2 - 0.004), (l, y1 + 3.95, h - 0.008), 0, sans=("-z", "+y", "+x", "-x"))
        for k in range(3):
            z = h * (k + 1) / 4
            f.matiere("calcaire_taille", lineaire(pierre) * (1.12 + 0.06 * k))
            f.boite((0, (-4.94 + 0.33 * k - 3.95) / 2, z - h / 8), (l - 0.01, -3.95 + 4.94 - 0.33 * k, h / 4), 0.022, sans=("-z", "+y"))
        if f.detail == 0:
            for a, b in ((x0, -l / 2), (l / 2, x1)):            # quelques pierres qui débordent, un filet de laiton au bord
                for zz, t in ((0.15, 0.22), (0.15, 0.80), (0.34, 0.50), (0.53, 0.18), (0.53, 0.74)):
                    w = f.alea.uniform(0.36, 0.62)
                    f.matiere("calcaire_taille", kit.melange(f, (pierre, "#8496A6", "#6E8090")))
                    f.boite((a + (b - a) * (t + f.alea.uniform(-0.05, 0.05)), y0 + 0.01, zz), (w, 0.07, 0.17), 0.02, sans=("+y",))
            f.matiere("laiton", LAITON)
            f.boite(((x0 + x1) / 2, y1 - 0.06, h + 0.004), (x1 - x0, 0.06, 0.02), sans=("-z",))
        for s in (-1, 1):                                       # les deux dés de l'escalier
            f.matiere("calcaire_taille", lineaire(pierre) * 1.15)
            f.boite((s * (l / 2 + 0.17), y0 + 0.10, 0.47), (0.36, 0.37, 0.94), 0.03, sans=("-z",))
    with f.mur("rue", -AVANT):
        kit.auvent(f, f.s, 0, 3.52, 2.62, 1.42, 0.52, 9, teintes=(INDIGO, ECRU))
    # À gauche, on attend ; à droite, on arrive.
    banc(f, (-1.98, -3.42, h), 1.45, 0)
    if f.detail == 0:
        _chat(f, (-1.62, -3.42, h + 0.47), 20)
    plante(f, (-(l / 2 + 0.17), y0 + 0.12, 0.94), 0.16, 0.24, "lavande", ROUILLE)
    plante(f, (l / 2 + 0.17, y0 + 0.12, 0.94), 0.16, 0.24, "fleur_blanche", ROUILLE)
    _chariot(f, (2.18, -3.72, h), 14)
    _boite_aux_lettres(f, (-3.18, -4.62, 0))
    if f.detail < 3:                                            # le poteau du quai : horloge à deux faces, lanterne, chiffre
        p = (-2.55, -4.52)
        f.matiere("fer_noir")
        f.tour([(0.13, 0), (0.13, 0.10), (0.07, 0.20), (0.055, 1.6), (0.075, 1.65), (0.05, 1.72), (0.045, 2.55)] if f.detail == 0 else [(0.09, 0), (0.05, 2.55)], 8 if f.detail == 0 else 5, (*p, h))
        for t in (0, 180):
            with f.repere((*p, h + 2.90), t):
                _cadran(f, (0, -0.07, 0), 0.32, 10.25)
        if f.detail < 2:
            f.matiere("laiton", LAITON)
            f.tour([(0.32 * 1.14, -0.06), (0.32 * 1.14, 0.06)], 20, (*p, h + 2.90), base=kit.FACADE)
            f.tour([(0.07, 0), (0.10, 0.05), (0.04, 0.14), (0, 0.32)], 7, (*p, h + 3.25))
            f.matiere("fer_noir")
            f.tube([(p[0], p[1], h + 2.28), (p[0] + 0.42, p[1], h + 2.40), (p[0] + 0.62, p[1], h + 2.32)], 0.018, 5, lisse=7 if f.detail == 0 else 3)
        _veilleuse(f, (p[0] + 0.62, p[1], h + 2.32), 0.46)
        _neuf(f, (p[0], p[1] - 0.09, h + 1.98), 0.21)
    if f.detail < 2:
        semaphore(f, (2.92, -4.62, h), 2.35, ((0.86, 0, GARANCE),), l=0.72, cote=-1, echelons=False, section=0.10)
    f.volume(((x0 - l / 2) / 2, (y0 + y1) / 2, h / 2), (-l / 2 - x0, y1 - y0, h))
    f.volume(((x1 + l / 2) / 2, (y0 + y1) / 2, h / 2), (x1 - l / 2, y1 - y0, h))
    f.volume_convexe([(s * l / 2, y, z) for s in (-1, 1) for y, z in ((-4.95, 0), (-3.95, h), (y1, h), (y1, 0))])
    f.volume((-2.55, -4.52, h + 1.2), (0.16, 0.16, 2.4))


def _veilleuse(f, p, h=0.36, nom="Lumiere", tige=()):
    """Une petite lanterne ronde, pendue : la cousine modeste de celle du kit. `p` : son anneau ; `tige` : les points par où elle tient, de l'anneau à la charpente."""
    if f.detail >= 3:
        return
    n = 8
    if tige and f.detail == 0:
        f.matiere("laiton", LAITON)
        f.tube([np.asarray(p, float) - (0, 0, 0.01), *tige], 0.012, 4, bouts=False)
    with f.repere(np.asarray(p, float) - (0, 0, h)):
        if f.detail >= 2:
            f.matiere("verre_chaud", "#FFE6C2")
            f.boite((0, 0, h * 0.45), (h * 0.5, h * 0.5, h * 0.7), sans=("-z", "+z"))
            return
        f.matiere("verre_chaud", "#FFE6C2")
        f.tour([(h * 0.20, h * 0.10), (h * 0.27, h * 0.40), (h * 0.20, h * 0.66)], n, seuil=70)
        f.matiere("laiton", LAITON)
        f.tour([(0, -h * 0.02), (h * 0.16, 0.0), (h * 0.24, h * 0.05), (h * 0.21, h * 0.12)], n)
        f.tour([(h * 0.18, h * 0.65), (h * 0.34, h * 0.62), (h * 0.20, h * 0.74), (h * 0.05, h * 0.84), (h * 0.03, h)], n)
        f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (0, 0, h * 0.4))


def _portiere(f, x, z, l=1.16, h=2.12, teinte=GARANCE):
    """La portière de la voiture : laque rouge, glace ovale, barre de laiton, et son marchepied. (x, z) : le bas du vantail."""
    n = {0: 9, 1: 4}.get(f.detail, 3)
    with f.repere((x, 0, z)):
        f.matiere("crepi", teinte)
        f.prisme(kit.baie(l, h, 0.9, n), 0, 0.045, base=kit.FACADE, sans=("bas", "cotes"))
        n0 = len(f.lots)
        f.matiere("verre_chaud")
        g = rondi(l * 0.58, h * 0.40, l * 0.27, {0: 6, 1: 3}.get(f.detail, 1), z=h * 0.46)
        f.prisme(g, 0, 0.058, base=kit.FACADE, sans=("bas", "cotes"))
        _lueur(f, n0, True, z + h * 0.40, h * 0.5)
        if f.detail < 3:
            f.prise("Porte", (0, -0.6, -0.12))
        if f.detail >= 2:
            return
        f.matiere("bois_sombre")
        f.prisme(kit.baie(l + 0.26, h + 0.13, 0.9, n), 0, 0.11, 0.014, trous=[kit.baie(l, h, 0.9, n)], base=kit.FACADE, sans=("bas",))
        f.matiere("laiton", LAITON)
        f.prisme(rondi(l * 0.58 + 0.13, h * 0.40 + 0.13, l * 0.27 + 0.065, {0: 6, 1: 3}[f.detail], z=h * 0.46 - 0.065), 0, 0.085, trous=[g], base=kit.FACADE, sans=("bas",))
        f.boite((0, -0.05, 0.10), (l - 0.10, 0.03, 0.17), 0.006, sans=("+y",))             # la plaque où l'on pousse du pied
        if f.detail == 0:
            f.tube([(-l * 0.37, -0.05, h * 0.42), (-l * 0.37, -0.12, h * 0.44), (-l * 0.37, -0.12, h * 0.60), (-l * 0.37, -0.05, h * 0.62)], 0.017, 5, bouts=False)
            f.matiere("crepi", lineaire(teinte) * 0.72)
            f.boite((0, -0.05, h * 0.27), (l * 0.60, 0.022, h * 0.20), 0.008, sans=("+y",))
        f.matiere("bois_sombre", "#E2CDBE")                      # le marchepied
        f.boite((0, -0.17, -0.045), (l + 0.34, 0.32, 0.07), 0.012)
        f.matiere("laiton", LAITON)
        f.boite((0, -0.335, -0.045), (l + 0.34, 0.02, 0.078))


def _ombres(f, k, z, h):
    """Ce que l'on devine du salon à contre-jour : une liane pendue, un fauteuil à oreilles, une lampe basse, des livres."""
    if f.detail:
        return
    y, couche = -0.018, iter(-0.004 - 0.0015 * np.arange(40))      # chaque découpe un peu devant la précédente

    def poly(teinte, pts):
        f.matiere("verre_chaud", teinte)
        e = next(couche)
        f.polygone([(a, e, z + b) for a, b in pts])
    brun = "#7A4A32"
    if k == 2:
        poly(brun, [(-0.12, h * 0.84), (0.12, h * 0.84), (0.16, h * 0.94), (-0.16, h * 0.94)])
        f.matiere("feuillage", "#5E6A48")
        f.carton((0, y, z + h * 0.66), 0.60, h * 0.46, kit.case("liane_a"))
    elif k == 3:
        poly(brun, [(-0.31, 0.0), (0.31, 0.0), (0.31, h * 0.20), (0.24, h * 0.23), (0.25, h * 0.40), (0.12, h * 0.46), (-0.12, h * 0.46), (-0.25, h * 0.40), (-0.24, h * 0.23), (-0.31, h * 0.20)])
        poly("#A8683E", [(-0.17, h * 0.22), (0.17, h * 0.22), (0.17, h * 0.37), (0.09, h * 0.41), (-0.09, h * 0.41), (-0.17, h * 0.37)])
    elif k == 4:
        poly(brun, [(-0.30, 0.0), (0.30, 0.0), (0.30, h * 0.10), (-0.30, h * 0.10)])
        poly("#7A4E34", [(-0.02, h * 0.10), (0.02, h * 0.10), (0.02, h * 0.32), (-0.02, h * 0.32)])
        poly("#FFB37A", [(-0.21, h * 0.30), (0.21, h * 0.30), (0.12, h * 0.46), (-0.12, h * 0.46)])
    elif k == 5:
        for j in range(3):
            for i in range(5):
                a, t = -0.30 + 0.12 * i, f.alea.uniform(0.62, 0.95)
                poly(("#9A5A3C", "#7C6A4C", "#A0703E", "#6A5A58")[(i + j) % 4], [(a, h * 0.21 * j + 0.03), (a + 0.10, h * 0.21 * j + 0.03), (a + 0.10, h * 0.21 * (j + t)), (a, h * 0.21 * (j + t))])
    elif k == 6:
        poly(brun, [(-0.11, 0.0), (0.11, 0.0), (0.15, h * 0.16), (-0.15, h * 0.16)])
        f.matiere("feuillage", "#66704C")
        f.carton((0, y, z + h * 0.36), 0.64, h * 0.50, kit.case("fougere"))


def _chat(f, p, tour=0.0):
    """Le chat du quai, roulé en boule sur le banc : il est arrivé avec la voiture."""
    with f.repere(p, tour):
        f.matiere("crepi", "#C98A52")
        f.tour([(0.0, 0.0), (0.15, 0.01), (0.185, 0.07), (0.14, 0.135), (0, 0.155)], 10, seuil=80)
        with f.repere((0.14, -0.08, 0.02)):
            f.tour([(0, 0.0), (0.075, 0.03), (0.075, 0.09), (0.0, 0.125)], 8, seuil=80)
            for s in (-1, 1):
                f.tour([(0.030, 0.09), (0, 0.165)], 3, (0.02 * s + 0.01, 0.034 * s, 0), seuil=10)
        f.matiere("crepi", CREME)
        f.tube([(-0.16, 0.02, 0.03), (-0.10, -0.17, 0.03), (0.06, -0.20, 0.03), (0.15, -0.17, 0.035)], [0.030, 0.032, 0.028, 0.014], 5, lisse=9)


def _bagagerie(f):
    """La bagagerie : un petit bâtiment de pierre derrière la voiture, sa porte de charge et sa potence."""
    x0, x1, y0, y1, h = 0.75, 5.55, 1.76, 4.60, 2.62
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    pierre = f.s.socle
    toit = Toit(5.32, 3.40, 1.72, h, "coque", x=cx, y=cy, cambre=0.12, avant=0.34)
    toit.loin = ((6, 4), (3, 3), (1, 2))
    if f.detail < 3:
        murs(f, x0, x1, y0, y1, 0, 0.95, "calcaire_taille", pierre)
    bas = 0.95 if f.detail < 3 else 0
    murs(f, x0, x1, y0, y1, bas, h, teinte=f.s.enduits[0], haut=0.70, cotes="dg")
    murs(f, x0, x1, y0, y1, bas, h, teinte=f.s.enduits[0], haut=0.70, cotes="rj", toit=toit, n=2)
    toit.pignon(f, x1, h, f.s.enduits[0], "droite", portee=y1 - y0)
    toit.pignon(f, -x0, h, f.s.enduits[0], "gauche", portee=y1 - y0)
    with f.mur("droite", x1, x=cy):
        porte_charge(f, 0, 0.02, 1.70, 2.05, teinte=CANARD, voussure=0.6)
        if f.detail < 2:
            for s in (-1, 1):
                chaine(f, s * (y1 - y0) / 2, 0, h, -s, l=(0.52, 0.34), ep=0.06, pas=0.44)
        hublot(f, 0, 3.12, 0.30, True, leger=True)
        palan(f, 0, 3.62, 0.50, 0.7, None, poutre=0.7)
    with f.mur("jardin", y1, x=-cx):
        if f.detail < 2:
            chaine(f, -(x1 - x0) / 2, 0, h, 1, l=(0.52, 0.34), ep=0.06, pas=0.44)
            chaine(f, (x1 - x0) / 2, 0, h, -1, l=(0.52, 0.34), ep=0.06, pas=0.44)
        fenetre(f, -1.25, 1.15, 0.95, 1.05, chaud=True, voussure=0.5, petits=(3, 3), loin=False)
        fenetre(f, 0.95, 1.15, 0.95, 1.05, chaud=True, voussure=0.5, petits=(3, 3), loin=False)
        if f.detail < 2:
            echelle(f, (1.95, -0.10, 1.35), (1.95, -0.16, 2.35), 0.36, 4)
    with f.mur("gauche", -x0, x=-cy):
        with f.sobre():
            porte(f, -0.55, 0, 0.92, 2.0, CANARD, lampe=0, montant=0.10, voussure=0.4)
        fenetre(f, 0.72, 1.20, 0.72, 0.95, chaud=True, voussure=0.4, petits=(2, 3), loin=False)
    toit.couvrir(f, VERDET, (0.52, 0.50))
    malle(f, (5.86, 4.20, 0), (0.62, 0.42, 0.40), 90, "#8E5A44", leger=True)
    f.volume((cx, cy, h / 2), (x1 - x0, y1 - y0, h))
    coiffe(f, toit)


def _jardin_du_quai(f):
    """Derrière la voiture : un plancher, une pergola, un bain fumant dans un foudre, l'érable que la maison contourne."""
    x0, x1, y0, y1, z = -6.05, 0.62, 1.52, 4.85, 0.38
    if f.detail < 3:
        dalle(f, x0, x1, y0, y1, z, 0.10, "bois_sombre", "#E0C6B2", 0)
    if f.detail < 2:
        f.matiere("bois_sombre")
        f.boite(((x0 + x1) / 2, y1 - 0.05, z / 2 - 0.05), (x1 - x0, 0.10, z - 0.10), 0, fil="x", sans=("+z", "-z"))
        f.boite((x0 + 0.05, (y0 + y1) / 2, z / 2 - 0.05), (0.10, y1 - y0, z - 0.10), 0, fil="y", sans=("+z", "-z"))
        f.matiere("calcaire_taille", f.s.socle)
        f.boite((-1.35, y1 + 0.06, 0.10), (1.3, 0.16, 0.20), 0.02, sans=("-z",))
    if f.detail == 0:
        f.matiere("bois_sombre", "#8A7466")
        for k in range(1, 9):                                   # les joints du plancher
            f.boite(((x0 + x1) / 2, y0 + (y1 - y0) * k / 9, z + 0.001), (x1 - x0, 0.022, 0.008), 0, sans=("-z", "+x", "-x"))
    _erable(f, (-4.72, 3.36, 0), 4.9, 1.34, sol=z)
    if f.detail < 2:
        f.matiere("calcaire_taille", f.s.socle)
        f.tour([(0.52, 0.0), (0.54, 0.14), (0.40, 0.16), (0.40, 0.08)], 9 if f.detail == 0 else 6, (-4.72, 3.36, z), facettes=True)
        f.matiere("bois_sombre", "#7A5C46")
        f.tour([(0.41, 0.09), (0, 0.09)], 9 if f.detail == 0 else 6, (-4.72, 3.36, z))
    _pergola(f, -2.75, 0.20, 2.35, 4.45, z, 2.72)
    if f.detail >= 2:
        return
    # Le bain : un demi-foudre cerclé, son eau tiède et sa marche.
    p = (-3.25, 3.95, z)
    n = 14 if f.detail == 0 else 8
    f.matiere("bois_sombre", "#F0D2B8")
    f.tour([(0.60, 0), (0.68, 0.34), (0.66, 0.72), (0.60, 0.72), (0.60, 0.62)], n, p, facettes=True)
    f.matiere("laiton", LAITON)
    for t in (0.12, 0.54):
        f.tour([(0.64 + 0.03 * (t > 0.3), t), (0.70, t + 0.01), (0.695, t + 0.07)], n, p, facettes=True)
    f.matiere("verre_chaud", "#2F9BE0", ombre=0.62)
    f.tour([(0.61, 0.62), (0, 0.62)], n, p)
    f.prise("Vapeur", (p[0], p[1], z + 0.8))
    if f.detail == 0:
        f.matiere("bois_sombre", "#E0C6B2")
        f.boite((p[0] + 0.05, p[1] - 0.86, z + 0.12), (0.62, 0.32, 0.24), 0.015, sans=("-z",))
        seau(f, (p[0] + 0.62, p[1] - 0.72, z))
    # La table du soir, sous la treille.
    f.matiere("bois_sombre", "#E6CBB4")
    f.tour([(0.05, 0), (0.05, 0.68), (0.52, 0.70), (0.52, 0.75), (0, 0.75)], 12 if f.detail == 0 else 7, (-1.15, 3.30, z))
    chaise(f, (-1.92, 3.35, z), 88)
    chaise(f, (-0.42, 3.20, z), -80)
    if f.detail == 0:
        f.matiere("laiton", LAITON)
        f.tour([(0.06, 0.0), (0.13, 0.06), (0.13, 0.15), (0.05, 0.21), (0.0, 0.24)], 9, (-1.05, 3.22, z + 0.75))
        f.tube([(-0.93, 3.22, z + 0.84), (-0.83, 3.22, z + 0.92), (-0.80, 3.22, z + 0.97)], [0.022, 0.016, 0.012], 5)
        f.matiere("crepi", CREME)
        for x, y in ((-1.36, 3.12), (-1.28, 3.52)):
            f.tour([(0.03, 0), (0.05, 0.06), (0.042, 0.06), (0.0, 0.02)], 7, (x, y, z + 0.75))
        panier(f, (-0.12, 4.22, z))
    guirlande(f, (-2.75, 2.35, 2.95), (-3.55, AXE + 1.95, 6.35), 6, 0.35)
    guirlande(f, (0.20, 2.35, 2.95), (2.2, AXE + 1.85, 6.35), 6, 0.35)
    guirlande(f, (-2.75, 4.45, 2.90), (0.20, 4.45, 2.90), 6, 0.28)
    plante(f, (0.30, 4.55, z), 0.22, 0.36, "fougere", ROUILLE)
    # Devant le salon : la lavande a pris le ballast.
    for x, y, t in ((-5.75, -3.55, "lavande"), (-5.05, -3.72, "herbe_a"), (-4.35, -3.62, "lavande"), (-3.55, -3.70, "fleur_blanche"), (3.75, -3.55, "lavande"), (4.55, -3.65, "fleur_violette"), (5.35, -3.45, "herbe_b")):
        kit.touffe(f, t, (x, y, 0), 0.72, 0.62, 3)


# ------------------------------------------------------------------------------------------------ la Maison des Horaires
PAON = ("#2F5D6C", "#3A6B79", "#274E5D", "#4B7E88")              # les écailles de la gare
HALL = (-3.10, 3.10, -3.10, 4.05)                                # x0, x1, y0, y1 de la halle
SOL, EGOUT = 0.60, 4.10                                          # le plancher de la halle, le bas de son toit
TOUR = (-4.58, -2.10)                                            # le centre de la tour de l'horloge


def maison_des_horaires(d):
    """Une petite gare que l'on habite : la halle, la tour aux quatre cadrans, le Bureau des retards, la verrière, la consigne en cave."""
    f = Maison("SM_AEL_OST_Horaires", d, 223, style(toits=PAON, portes=(CANARD,), enduits=("#F9EDD8",)), garde=("feuillage", "enseignes"), l=12.5, p=10.0, h=6.5)
    toit = _halle(f)
    _tour_de_l_horloge(f)
    _bureau_des_retards(f)
    _serre(f)
    _perron(f)
    _consigne(f)
    _jardin_de_la_gare(f, toit)
    x0, x1, y0, y1 = HALL
    f.volume(((x0 + x1) / 2, (y0 + y1) / 2, 2.4), (x1 - x0, y1 - y0, 4.8))
    coiffe(f, toit)
    return f.finir()


def _halle(f):
    """La halle : un pignon en plein cintre, un éventail de verre, l'horloge ronde de la grand-place en son milieu."""
    x0, x1, y0, y1 = HALL
    mur, pierre = f.s.enduits[0], f.s.socle
    toit = Toit(8.10, 7.0, 3.10, EGOUT, "berceau", x=0, y=0.42, tour=90, avant=0.52)
    toit.loin = ((11, 6), (6, 4), (2, 3))
    bas = 1.05
    murs(f, x0, x1, y0, y1, 0, bas, "calcaire_taille", pierre)
    murs(f, x0, x1, y0, y1, bas, EGOUT, teinte=mur, haut=0.75, cotes="rj")
    murs(f, x0, x1, y0, y1, bas, EGOUT, teinte=mur, haut=0.70, cotes="dg", toit=toit, n=2)
    for cote, d in (("rue", -y0), ("jardin", y1)):
        toit.pignon(f, d, EGOUT, mur, cote, portee=x1 - x0, n=16 if f.detail == 0 else 12)
    with f.mur("rue", -y0):
        _grande_porte(f, SOL)
        for x in (-2.08, 2.08):
            fenetre(f, x, 1.55, 1.10, 1.62, chaud=True, voussure=0.9, petits=(2, 4), appui=False, linge="deux" if x < 0 else None)
            encadrement(f, x, 1.55, 1.24, 1.69, 0.9, ep=0.09, large=0.15)
        # Le grand éventail et son horloge.
        zc = 4.72
        if f.detail < 3:
            eventail(f, 0, zc, 0.55, 1.98, 11, -0.02)
            arche(f, 0, zc, 1.98, 0.22, 0.20, pied=EGOUT + 0.2, collier=False)
            sabliere(f, x0, x1, EGOUT + 0.10, 0.24, 0.24, -0.03)
            sabliere(f, -2.30, 2.30, zc - 0.05, 0.12, 0.16, -0.03)
        else:
            eventail(f, 0, zc, 0.55, 1.98, 5, -0.05)
        horloge(f, (0, -0.10, zc + 0.04), 0.58, 10.25, 0.12, "cadran_ronde")
        if f.detail == 0:                                       # les corbeaux de la rive, et l'étoile au sommet
            for s in (-1, 1):
                kit.corbeau(f, f.s, s * 2.86, EGOUT + 0.62, 0.40, 0.62, 0.15)
            f.matiere("laiton", LAITON)
            for a in range(1, 11):
                t = math.radians(180 * a / 11)
                f.tour([(0.05, 0), (0.03, 0.03), (0, 0.045)], 6, (2.09 * math.cos(t), -0.20, zc + 2.09 * math.sin(t)), base=kit.FACADE)
    toit.couvrir(f, PAON, (0.52, 0.50), dos=(0.55, 0.52), large=0.16, colliers=1.0)
    return toit


def _grande_porte(f, z, l=1.72, h=2.62):
    """La porte de la gare : deux vantaux vitrés, une imposte rayonnante, un écriteau qui promet de revenir vite."""
    n = {0: 9, 1: 5}.get(f.detail, 3)
    zi = h * 0.72                                               # le bas de l'imposte
    n0 = len(f.lots)
    with f.repere((0, 0, z)):
        f.matiere("verre_chaud")
        f.prisme(kit.baie(l, h, 0.95, n), 0, 0.014, base=kit.FACADE, sans=("bas", "cotes"))
        _lueur(f, n0, True, z, h)
        if f.detail < 3:
            f.prise("Porte", (0, -0.7, 0))
        f.matiere("crepi", CANARD)
        if f.detail >= 2:
            f.polygone([(-l / 2, -0.03, 0), (l / 2, -0.03, 0), (l / 2, -0.03, h * 0.36), (-l / 2, -0.03, h * 0.36)])
            return
        for s in (-1, 1):
            for x, w in ((s * 0.055, 0.10), (s * (l / 2 - 0.06), 0.12)):
                f.boite((x, -0.035, zi / 2), (w, 0.05, zi), 0.006, sans=("+y", "+z", "-z"))
            f.boite((s * l / 4, -0.03, h * 0.17), (l / 2 - 0.12, 0.045, h * 0.34), 0, sans=("+y", "-z"))
            f.boite((s * l / 4, -0.03, zi - 0.06), (l / 2 - 0.12, 0.045, 0.12), 0, sans=("+y",))
        f.matiere("bois_sombre")
        f.boite((0, -0.04, zi + 0.05), (l, 0.11, 0.11), 0.01, sans=("+y",))
        n1 = len(f.lots)
        f.prisme(kit.baie(l + 0.28, h + 0.14, 0.95, n), 0, 0.13, 0.014, trous=[kit.baie(l, h, 0.95, n)], base=kit.FACADE, sans=("bas",))
        _sans_tranche(f, n1, z, partout=True)
        if f.detail:
            return
        for s in (-1, 1):
            f.boite((s * l / 4, -0.028, h * 0.53), (0.03, 0.03, h * 0.38), sans=("+y", "+z", "-z"))
            f.boite((s * l / 4, -0.028, h * 0.52), (l / 2 - 0.12, 0.03, 0.03), sans=("+y", "+x", "-x"))
        for a in np.radians((22, 56, 90, 124, 158)):            # l'imposte
            c, s = math.cos(a), math.sin(a)
            f.poutre((0.10 * c, -0.03, zi + 0.10), (c * l * 0.46, -0.03, zi + 0.10 + s * (h - zi - 0.14)), 0.03, 0.035, 0, dessus=(-s, 0, c))
        f.matiere("crepi", lineaire(CANARD) * 0.70)
        for s in (-1, 1):
            f.boite((s * l / 4, -0.055, h * 0.17), (l / 2 - 0.30, 0.02, h * 0.21), 0.006, sans=("+y",))
        f.matiere("laiton", LAITON)
        for s in (-1, 1):
            f.boite((s * l / 4, -0.056, 0.10), (l / 2 - 0.14, 0.02, 0.15), 0.004, sans=("+y",))
            f.tube([(s * 0.10, -0.05, h * 0.38), (s * 0.10, -0.13, h * 0.40), (s * 0.10, -0.13, h * 0.52), (s * 0.10, -0.05, h * 0.54)], 0.017, 5, bouts=False)
        f.matiere("enseignes")
        with f.repere((-l / 4, -0.062, h * 0.52), base=incline(-7)):
            f.carton((0, 0, 0), 0.36, 0.36, kit.case("reviens_vite"))
        f.matiere("calcaire_lisse", f.s.pierre)
        f.boite((0, -0.16, 0.035), (l + 0.5, 0.42, 0.07), 0.02, sans=("-z", "+y"))


def _halo(f, r0, r1, y=-0.008):
    """L'anneau de verre qui fait luire un cadran la nuit : une ceinture de lampes derrière du verre dépoli."""
    f.matiere("verre_chaud", "#FFE9C4")
    if f.detail >= 2:
        f.polygone([(r1 * math.cos(a), y, r1 * math.sin(a)) for a in (np.arange(8) + 0.5) / 8 * TAU])
        return
    n = 24 if f.detail == 0 else 12
    c = [(math.cos(a), math.sin(a)) for a in np.linspace(0, TAU, n + 1)]
    for (ca, sa), (cb, sb) in zip(c[:-1], c[1:]):
        f.polygone([(r0 * cb, y, r0 * sb), (r0 * ca, y, r0 * sa), (r1 * ca, y, r1 * sa), (r1 * cb, y, r1 * sb)])


def _tour_de_l_horloge(f):
    """La tour : quatre cadrans, quatre heures ; chacun jure que c'est la bonne. La cloche, elle, sonne quand elle veut."""
    cx, cy = TOUR
    mur, pierre = f.s.enduits[0], f.s.socle
    carre = lambda q, z0, z1, m, t=None, **k: murs(f, cx - q, cx + q, cy - q, cy + q, z0, z1, m, t, **k)
    if f.detail >= 3:
        carre(1.26, 0, 6.8, "crepi", mur)
        carre(1.42, 6.8, 10.0, "crepi", CANARD)
    else:
        carre(1.32, 0, 2.55, "calcaire_taille", pierre)
        carre(1.24, 2.55, 6.85, "crepi", mur, haut=0.62)
        carre(1.40, 6.85, 9.10, "crepi", CANARD)
    if f.detail < 2:
        f.matiere("calcaire_taille", lineaire(pierre) * 1.25)
        f.boite((cx, cy, 2.62), (2.84, 2.84, 0.17), 0.03, haut=(0.96, 0.96))
        plafond(f, cx - 1.40, cx + 1.40, cy - 1.40, cy + 1.40, 6.85)
    faces = (("rue", 0), ("droite", 90), ("jardin", 180), ("gauche", -90))
    baies = {"rue": ((3.02, 0.80, 1.35, "mi"), (5.10, 0.62, 0.92, None)), "gauche": ((3.55, 0.62, 0.95, None), (5.35, 0.62, 0.92, "mi")), "jardin": ((5.0, 0.62, 0.95, None),), "droite": ()}
    heures = {"rue": 10.40, "gauche": 7.05, "jardin": 1.75, "droite": 4.55}
    for cote, t in faces:
        with f.repere((cx, cy, 0), t):
            devant = cote in ("rue", "gauche")
            for z, l, h, linge_ in baies[cote]:
                with f.repere((0, -1.24, 0)):
                    fenetre(f, 0, z, l, h, chaud=True, voussure=0.8, petits=(2, 3), linge=linge_, loin=devant, bac=cote == "rue" and z < 4, appui=z > 4 or cote != "rue")
            with f.repere((0, -1.40, 7.98)):
                _halo(f, 0.90, 1.07)
                horloge(f, (0, -0.02, 0), 0.82, heures[cote], 0.13, "cadran")
            if f.detail >= 3:
                continue
            with f.repere((0, -1.24, 0)):
                for z in (4.78,) if f.detail < 2 else ():
                    sabliere(f, -1.24, 1.24, z, 0.15, 0.13, -0.02)
                if f.detail < 2:
                    poteau(f, -1.15, 2.70, 6.85, 0.20, -0.02, 0.14)
                    poteau(f, 1.15, 2.70, 6.85, 0.20, -0.02, 0.14)
                if f.detail == 0 and cote != "droite":
                    for s in (-1, 1):
                        kit.corbeau(f, f.s, s * 1.12, 6.85, 0.15, 0.72, 0.15)
            with f.repere((0, -1.40, 0)):
                if f.detail < 2:
                    for z, h in ((6.93, 0.18), (9.02, 0.18)):
                        sabliere(f, -1.44, 1.44, z, h, 0.13, -0.01)
                    for s in (-1, 1):
                        f.matiere("bois_sombre")
                        f.boite((s * 1.33, -0.01, 7.98), (0.15, 0.11, 1.92), 0.01, fil="z", sans=("+y", "+z", "-z"))
                if f.detail == 0:                               # les quatre écoinçons : quatre étoiles
                    for sx in (-1, 1):
                        for sz in (-1, 1):
                            kit.etoile(f, (sx * 1.04, -0.01, 7.98 + sz * 0.80), 0.15, 8)
    # Le campanile : quatre poteaux, quatre arcs, une cloche.
    z0, z1, q = 9.10, 10.05, 1.18
    if f.detail < 3:
        dalle(f, cx - 1.46, cx + 1.46, cy - 1.46, cy + 1.46, z0 + 0.09, 0.09, "calcaire_taille", lineaire(pierre) * 1.2, 0.02)
        for sx in (-1, 1):
            for sy in (-1, 1):
                poteau(f, cx + sx * q, z0 + 0.09, z1 + 0.05, 0.20, cy + sy * q, collier=(z0 + 0.62,))
    if f.detail < 2:
        for _, t in faces:
            with f.repere((cx, cy, 0), t):
                arcade(f, -q, q, z1 - 0.46, z1 + 0.05, 0.13, -q + 0.065, monte=0.34, dos=True)
                if f.detail == 0:
                    f.matiere("bois_sombre")
                    f.boite((0, -q, z0 + 0.46), (2 * q, 0.07, 0.07), 0, sans=("+x", "-x"))
        f.matiere("laiton", LAITON)
        f.tour([(0.0, 0.10), (0.30, 0.07), (0.34, 0.0), (0.33, 0.03), (0.26, 0.16), (0.215, 0.40), (0.15, 0.53), (0, 0.57)], 12 if f.detail == 0 else 7, (cx, cy, z0 + 0.26))
        f.matiere("fer_noir")
        f.tube([(cx - q, cy, z1 - 0.10), (cx + q, cy, z1 - 0.10)], 0.045, 5, bouts=False)
        f.tube([(cx, cy, z1 - 0.08), (cx, cy, z0 + 0.80)], 0.03, 4, bouts=False)
    elif f.detail == 2:
        f.matiere("bois_sombre", "#6A5040")
        carre(0.95, z0, z1, "bois_sombre", "#8A6A58")
    f.prise("Cloche", (cx, cy, z1 - 0.10))
    cone(f, (cx, cy, z1), 1.62 * math.sqrt(2), 2.55, ("#5E9C90", "#6FAE9F", "#4F8A80", "#7FBCAD"), (0.42, 0.38), 4, 1.35, ((8, 3), (4, 2), (4, 1)), evase=1.5, tour0=math.pi / 4)
    girouette(f, (cx, cy, z1 + 3.05), 0.95)
    f.volume((cx, cy, 4.6), (2.64, 2.64, 9.2))
    f.volume((cx, cy, 10.6), (2.4, 2.4, 2.8))


def _bureau_des_retards(f):
    """Le Bureau des retards : un étage de colombage posé sur l'office, son bow-window au-dessus de la verrière."""
    x0, x1, y0, y1, zp = 3.02, 5.88, 0.86, 4.30, 2.95
    mur, pierre = f.s.enduits[0], f.s.socle
    if f.detail < 3:
        murs(f, x0, x1 - 0.12, y0 + 0.25, y1 - 0.10, 0, 0.95, "calcaire_taille", pierre)
    murs(f, x0, x1 - 0.12, y0 + 0.25, y1 - 0.10, 0.95 if f.detail < 3 else 0, zp, teinte=mur, haut=0.62)
    toit = Toit(4.10, 3.50, 1.95, 5.62, "coque", x=(x0 + x1) / 2, y=(y0 + y1) / 2, tour=90, cambre=0.12, avant=0.33)
    toit.loin = ((6, 4), (3, 3), (1, 2))
    murs(f, x0, x1, y0, y1, zp, 5.62, teinte=mur, haut=0.72, cotes="rj")
    murs(f, x0, x1, y0, y1, zp, 5.62, teinte=mur, haut=0.72, cotes="dg", toit=toit, n=2)
    for cote, d in (("rue", -y0), ("jardin", y1)):
        toit.pignon(f, d, 5.62, mur, cote, portee=x1 - x0)
    plafond(f, x0, x1, y0, y1, zp, solives=0.55)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    with f.mur("rue", -y0, x=cx):
        oriel(f, 0, 4.02, 5.52, 1.95, 0.44, corps=CANARD, petits=(4, 3), appui=0.42)
        pans(f, (-1.36, 1.36), zp, 5.66, ".", sablieres=(False, True))
        hublot(f, 0, 6.42, 0.27, True, leger=True)
    with f.mur("droite", x1, x=cy):
        pans(f, (-1.64, -0.55, 0.55, 1.64), zp, 5.66, "o.o")
        fenetre(f, 0, 3.75, 0.82, 1.15, chaud=True, voussure=0.7, petits=(2, 3))
        if f.detail < 2:
            solives(f, -1.6, 1.6, zp - 0.08, 0.12, 0.55, 0.10)
    with f.mur("droite", x1 - 0.12, x=cy):
        fenetre(f, -0.75, 1.15, 0.95, 1.10, chaud=True, voussure=0.5, petits=(3, 3), linge="mi")
        fenetre(f, 0.75, 1.15, 0.95, 1.10, chaud=True, voussure=0.5, petits=(3, 3), loin=False)
        if f.detail < 2:
            chaine(f, 1.54, 0, zp - 0.05, -1, l=(0.52, 0.34), ep=0.06, pas=0.44)
    with f.mur("jardin", y1, x=-cx):
        pans(f, (-1.36, -0.45, 1.36), zp, 5.66, "d.")
        with f.repere((0.42, 0, zp + 0.10)):
            if f.detail < 3:
                with f.sobre():
                    porte(f, 0, 0, 0.88, 1.98, CANARD, lampe=0, montant=0.10, voussure=0.3)
        hublot(f, 0, 6.42, 0.27, True, leger=True, loin=False)
    toit.couvrir(f, PAON, (0.50, 0.48))
    with f.mur("rue", -y0):
        if f.detail < 2:
            kit.enseigne(f, f.s, (x1 - 0.10, 0, 5.18), "horaires", 0.58, 0.58, 0.62)
    f.volume((cx, cy, 2.9), (x1 - x0, y1 - y0, 5.8))
    coiffe(f, toit)


def _profil_serre(n=8):
    """Le demi-profil de la verrière, de la droite vers la gauche : un mur de verre, puis une anse de panier."""
    gx0, gx1 = HALL[1] + 0.04, 5.96
    c, w = (gx0 + gx1) / 2, (gx1 - gx0) / 2
    return [(gx1, 0.62), (gx1, 1.34), (gx1, 2.06)] + [(c + w * math.cos(a), 2.06 + 1.40 * math.sin(a)) for a in np.linspace(0, math.pi, n + 1)[1:]]


def _serre(f):
    """La verrière : cinq travées de fer et de verre, une jungle qui pousse dedans, un châssis ouvert d'où elle s'échappe."""
    y0, y1 = -3.45, 0.98
    gx0, gx1 = HALL[1] + 0.04, 5.96
    c, w = (gx0 + gx1) / 2, (gx1 - gx0) / 2
    pierre = f.s.socle
    q = _profil_serre({0: 8, 1: 6, 2: 4}.get(f.detail, 3))
    if f.detail >= 2:
        q = [q[0]] + q[2:]
    m = {0: 5, 1: 5, 2: 1}.get(f.detail, 1)
    ys = np.linspace(y0, y1, m + 1)
    f.matiere("calcaire_taille", pierre)
    murs(f, gx0, gx1 + 0.05, y0 - 0.05, y1, 0, 0.55, "calcaire_taille", pierre, cotes="rd")
    # Le verre, carreau par carreau : du miel, de la mousse, un peu d'eau.
    lueurs = ("#F4EFC2", "#E3EDB8", "#FFF3CF", "#CFE3B0", "#F7E3A8", "#D6EBCB")
    for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])):
        for j, ((xa, za), (xb, zb)) in enumerate(zip(q[:-1], q[1:])):
            if (i, j) == (1, 1) and f.detail == 0:
                continue                                        # le châssis ouvert
            f.matiere("verre_chaud", lineaire(lueurs[(i * 5 + j * 3) % 6]) * (0.62 + 0.30 * f.alea.random()) if f.detail < 2 else lineaire("#E9EDC0") * 0.75)
            f.polygone([(xa, a, za), (xa, b, za), (xb, b, zb), (xb, a, zb)])
    # Le pignon de verre.
    rond = [(x, z) for x, z in q[1 if f.detail >= 2 else 2:]]
    f.matiere("verre_chaud", lineaire("#EDEFC4") * 0.85)
    f.polygone([(gx0, y0, 0.55), (gx1, y0, 0.55), (gx1, y0, 2.06), (gx0, y0, 2.06)])
    f.polygone([(x, y0, z) for x, z in rond])
    f.polygone([(gx0, HALL[2] + 0.05, 0.55), (gx0, y0, 0.55), (gx0, y0, 2.06), (gx0, HALL[2] + 0.05, 2.06)])     # le retour, contre la halle
    f.matiere("calcaire_taille", pierre)
    f.polygone([(gx0, HALL[2] + 0.05, 0), (gx0, y0 - 0.044, 0), (gx0, y0 - 0.044, 0.55), (gx0, HALL[2] + 0.05, 0.55)])
    if f.detail >= 2:
        return
    fin = f.detail == 0
    fer = "#5C7A72"                                             # du fer peint en vert d'eau
    f.matiere("calcaire_taille", lineaire(pierre) * 1.28)
    f.boite((c + 0.04, y0 - 0.02, 0.585), (gx1 - gx0 + 0.16, 0.20, 0.09), 0.015)
    f.boite((gx1 + 0.02, (y0 + y1) / 2, 0.585), (0.20, y1 - y0, 0.088), 0.015, fil="y")
    f.matiere("crepi", fer)
    for k, y in enumerate(ys):                                  # les arceaux
        p = np.array([(x, y - (0.02 if k == 0 else 0), z) for x, z in q])
        f.tube(p, [(0.045, 0.045)] * len(p), section=kit.CARRE, haut=(0, 1, 0), bouts=False, seuil=40)
    for j, (x, z) in enumerate(q[1:-1] if fin else q[2:-1:2]):  # les pannes
        f.tube([(x, y0, z), (x, y1, z)], [(0.024, 0.024)] * 2, section=kit.CARRE, bouts=False)
    f.boite((c, y0 - 0.03, 2.06), (gx1 - gx0, 0.08, 0.10), 0, sans=("+y",))
    for k in (-1, 0, 1) if fin else (0,):                       # les montants du pignon
        f.boite((c + k * w / 2, y0 - 0.02, 1.33), (0.05, 0.06, 1.42), sans=("+y", "+z", "-z"))
    if fin:
        f.boite((c, y0 - 0.02, 1.34), (gx1 - gx0, 0.05, 0.04), sans=("+y", "+x", "-x"))
        for a in np.radians((36, 72, 108, 144)):
            f.poutre((c + 0.40 * math.cos(a), y0 - 0.02, 2.06 + 0.36 * math.sin(a)), (c + w * math.cos(a), y0 - 0.02, 2.06 + 1.40 * math.sin(a)), 0.04, 0.045, 0, dessus=(-math.sin(a), 0, math.cos(a)))
        t = np.linspace(0, math.pi, 9)
        f.tube(np.stack([c + 0.42 * np.cos(t), np.full(9, y0 - 0.025), 2.06 + 0.38 * np.sin(t)], 1), [(0.022, 0.03)] * 9, section=kit.CARRE, haut=(0, 1, 0), bouts=False, seuil=40)
    f.matiere("laiton", LAITON)
    for y in (ys if fin else ys[::5]):                          # les épis du faîte
        f.tour([(0.05, -0.02), (0.075, 0.06), (0.02, 0.13), (0.045, 0.19), (0, 0.30)] if fin else [(0.06, 0), (0, 0.3)], 6 if fin else 4, (c, y, 3.46))
    if not fin:
        return
    f.tube([(c, y0, 3.50), (c, y1, 3.50)], [(0.03, 0.02)] * 2, section=kit.CARRE, bouts=False)
    # Le châssis ouvert de la deuxième travée, et ce qui en sort.
    a, b = ys[1], ys[2]
    f.matiere("verre_chaud", "#3E4A2C")
    f.polygone([(gx1 - 0.22, a, 1.34), (gx1 - 0.22, b, 1.34), (gx1 - 0.22, b, 2.06), (gx1 - 0.22, a, 2.06)])
    with f.repere((gx1 + 0.02, (a + b) / 2, 2.05), base=np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, -1.0]]) @ np.array([[1.0, 0, 0], [0, math.cos(0.75), -math.sin(0.75)], [0, math.sin(0.75), math.cos(0.75)]])):
        f.matiere("crepi", fer)
        f.prisme([(-0.42, 0), (0.42, 0), (0.42, 0.40), (-0.42, 0.40)], -0.02, 0.02, trous=[[(-0.36, 0.06), (0.36, 0.06), (0.36, 0.34), (-0.36, 0.34)]], base=kit.FACADE)
    # Les plantes : à contre-jour derrière le verre, ou dehors, en pots.
    ombre = "#4E5C3A"
    f.matiere("feuillage", ombre)
    for k, (x, z, l, h, t) in enumerate(((gx0 + 0.42, 1.08, 0.78, 0.92, "fougere"), (gx0 + 1.05, 1.22, 0.66, 1.25, "erable_vert"), (gx1 - 1.02, 1.02, 0.74, 0.84, "feuille_a"), (gx1 - 0.40, 1.20, 0.62, 1.20, "fougere"), (c - 0.72, 2.45, 0.62, 0.74, "liane_a"), (c + 0.70, 2.42, 0.66, 0.70, "liane_b"), (c, 2.78, 0.56, 0.62, "lierre"))):
        f.carton((x, y0 - 0.008 - 0.003 * (k % 3), z), l, h, kit.case(t), recto_verso=False)
    for y, z, l, h, t in ((ys[0] + 0.44, 1.10, 0.74, 0.96, "feuille_b"), (ys[2] + 0.46, 1.24, 0.70, 1.22, "erable_vert"), (ys[3] + 0.42, 1.06, 0.78, 0.86, "fougere"), (ys[4] + 0.44, 1.18, 0.72, 1.10, "feuille_a")):
        with f.repere((gx1 + 0.012, y, z), 90):
            f.carton((0, 0, 0), l, h, kit.case(t), recto_verso=False)
    f.matiere("feuillage")
    for k in range(4):
        y = a + (b - a) * (k + 0.5) / 4
        with f.repere((gx1 + 0.03 + 0.03 * (k % 2), y, 1.42 - 0.08 * (k % 2)), 90 + f.alea.uniform(-14, 14)):
            f.carton((0, 0, 0), 0.40, 0.74, kit.case(("liane_a", "fleur_violette", "lierre", "liane_b")[k]), recto_verso=True)
    f.volume((c, (y0 + y1) / 2, 1.7), (2 * w, y1 - y0, 3.4))


def _perron(f):
    """Le perron et sa marquise de fer et de verre : on attend au sec un train qui n'est plus attendu."""
    x0, x1, y0, y1 = HALL[0], HALL[1], -4.80, HALL[2]
    pierre, h, l = f.s.socle, SOL, 2.10
    clair = lineaire(pierre) * 1.28
    f.matiere("calcaire_taille", pierre)
    if f.detail >= 2:
        f.boite((0, (y0 + y1) / 2, h / 2), (x1 - x0, y1 - y0, h), sans=("-z", "+y"))
    else:
        for a, b in ((x0, -l / 2), (l / 2, x1)):
            f.matiere("calcaire_taille", pierre)
            f.boite(((a + b) / 2, (y0 + y1) / 2, (h - 0.11) / 2), (b - a, y1 - y0, h - 0.11), sans=("-z", "+y", "+z"))
            f.matiere("calcaire_taille", clair)
            f.boite(((a + b) / 2, (y0 + y1) / 2 - 0.02, h - 0.055), (b - a + 0.06, y1 - y0 + 0.08, 0.11), 0.02)
            with f.repere(((a + b) / 2, y0, 0)):                # les soupiraux de la consigne
                f.matiere("verre_chaud", "#FFC98A")
                f.polygone([(-0.42, -0.006, 0.12), (0.42, -0.006, 0.12), (0.42, -0.006, 0.40), (-0.42, -0.006, 0.40)])
                f.matiere("fer_noir")
                for k in range(5 if f.detail == 0 else 0):
                    f.boite((-0.34 + 0.17 * k, -0.025, 0.26), (0.025, 0.025, 0.28), sans=("+y", "+z", "-z"))
                f.matiere("calcaire_taille", clair)
                f.boite((0, -0.02, 0.085), (1.02, 0.09, 0.075), 0.01, sans=("+y",))
        f.matiere("calcaire_taille", pierre)
        f.boite((0, (-4.10 + y1) / 2, h / 2 - 0.004), (l, y1 + 4.10, h - 0.008), sans=("-z", "+y", "+x", "-x"))
        for k in range(2):
            f.matiere("calcaire_taille", lineaire(pierre) * (1.12 + 0.08 * k))
            f.boite((0, (-4.88 + 0.37 * k - 4.10) / 2, 0.10 + 0.20 * k), (l - 0.01, 4.88 - 0.37 * k - 4.10, 0.20), 0.02, sans=("-z", "+y"))
    _marquise(f)
    if f.detail < 2:
        banc(f, (-2.05, -3.55, h), 1.35, 0)
        valise(f, (-1.62, -3.58, h + 0.475), tour=12)
        malle(f, (2.42, -3.66, h), (0.74, 0.46, 0.42), 6, "#8E5A44", leger=f.detail > 0)
        plante(f, (1.28, -4.52, h), 0.19, 0.30, "fleur_blanche", ROUILLE)
        plante(f, (-1.28, -4.52, h), 0.19, 0.30, "lavande", ROUILLE)
    if f.detail == 0:
        valise(f, (2.38, -3.66, h + 0.47), (0.46, 0.30, 0.17), 14, OCRE)
        cage(f, (1.72, -3.92, 3.40), chaine=0.73)
        balai(f, (1.28, -3.20, h))
    for a, b in ((x0, -l / 2), (l / 2, x1)):
        f.volume(((a + b) / 2, (y0 + y1) / 2, h / 2), (b - a, y1 - y0, h))
    f.volume_convexe([(s * l / 2, y, z) for s in (-1, 1) for y, z in ((-4.90, 0), (-4.08, h), (y1, h), (y1, 0))])


def _marquise(f):
    """Douze carreaux de verre dépoli sur des consoles de fer, un lambrequin de laiton, quatre colonnes fines."""
    y1, y0, z1, z0, w = HALL[2], -4.74, 3.62, 3.18, 3.06
    n = {0: 10, 1: 5}.get(f.detail, 1)
    for k in range(n):
        a, b = -w + 2 * w * k / n, -w + 2 * w * (k + 1) / n
        f.matiere("verre_chaud", lineaire(("#F7F0D2", "#E8EED0", "#FFF4DC")[k % 3]) * (0.55 + 0.25 * f.alea.random() if f.detail < 2 else 0.7))
        q = [(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)]
        f.polygone(q)
        if f.detail < 3:
            f.polygone([(x, y, z - 0.012) for x, y, z in q[::-1]])
    if f.detail >= 2:
        return
    fer = "#37545A"
    f.matiere("crepi", fer)
    for k in range(n + 1):
        x = -w + 2 * w * k / n
        f.poutre((x, y0, z0), (x, y1, z1), 0.035, 0.075, 0)
    f.boite((0, y0, z0 - 0.02), (2 * w + 0.10, 0.09, 0.14), 0.01 if f.detail == 0 else 0, fil="x")
    f.boite((0, y1 - 0.04, z1 + 0.01), (2 * w, 0.10, 0.13), 0, fil="x", sans=("+y",))
    xs = (-2.92, -1.36, 1.36, 2.92)
    for x in xs:                                                # colonnes, chapiteaux, consoles
        f.matiere("crepi", fer)
        f.tour([(0.13, 0), (0.13, 0.10), (0.075, 0.18), (0.055, 0.60), (0.045, 2.20), (0.10, 2.34), (0.10, 2.48)] if f.detail == 0 else [(0.08, 0), (0.05, 2.48)], 8 if f.detail == 0 else 5, (x, y0 + 0.06, SOL))
        if f.detail:
            continue
        f.matiere("laiton", LAITON)
        for z in (0.60, 2.16):
            f.tour([(0.058, -0.03), (0.080, -0.02), (0.080, 0.02), (0.058, 0.03)], 8, (x, y0 + 0.06, SOL + z))
        f.matiere("crepi", fer)
        for s in (-1, 1):
            if abs(x + s * 0.5) < 2.95:
                f.tube([(x + s * 0.04, y0 + 0.05, 2.62), (x + s * 0.22, y0 + 0.05, 2.90), (x + s * 0.56, y0 + 0.05, 3.10)], [(0.022, 0.03)] * 3, section=kit.CARRE, haut=(0, 1, 0), lisse=6, bouts=False, seuil=40)
        f.tube([(x, y0 + 0.10, 2.62), (x, y0 + 0.32, 2.95), (x, y0 + 0.78, 3.34)], [(0.022, 0.03)] * 3, section=kit.CARRE, haut=(1, 0, 0), lisse=6, bouts=False, seuil=40)
    f.matiere("laiton", LAITON)
    m = 26 if f.detail == 0 else 0
    for k in range(m):                                          # le lambrequin
        x = -w + 2 * w * (k + 0.5) / m
        f.polygone([(x - w / m, y0 - 0.047, z0 - 0.08), (x, y0 - 0.047, z0 - 0.23), (x + w / m, y0 - 0.047, z0 - 0.08)])
        f.polygone([(x + w / m, y0 - 0.043, z0 - 0.08), (x, y0 - 0.043, z0 - 0.23), (x - w / m, y0 - 0.043, z0 - 0.08)])
    for x in (-1.36, 1.36):
        fanal(f, (x, -3.95, 2.46), 0.50)
        suspente(f, (x, -3.95, 3.09), (x, -3.95, 3.35), 0.012)


def _consigne(f):
    """La trappe de la consigne : un vantail relevé, trois marches, et la lumière de la cave où tout ce qu'on oublie est rangé."""
    if f.detail >= 3:
        return
    cx, y1 = TOUR[0], TOUR[1] - 1.32
    l, y0, za, zb = 1.72, -4.66, 0.98, 0.34
    pierre = f.s.socle
    f.matiere("calcaire_taille", lineaire(pierre) * 1.1)
    for s in (-1, 1):                                           # les deux joues
        with f.repere((cx + s * l / 2, 0, 0)):
            f.prisme([(y0, 0), (y1, 0), (y1, za + 0.05), (y0, zb + 0.05)], -0.09, 0.09, 0.015, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]))
    f.boite((cx, y0 + 0.05, zb / 2), (l, 0.14, zb), 0, sans=("-z",))
    pente = lambda t, dz=0.0: (y0 + (y1 - y0) * t, zb + (za - zb) * t + dz)
    n0 = len(f.lots)
    f.matiere("verre_chaud", "#FFB56E")
    (ya, zza), (yb, zzb) = pente(0.06, -0.20), pente(1.0, -0.20)
    f.polygone([(cx - l / 2, ya, zza), (cx + l / 2, ya, zza), (cx + l / 2, yb, zzb), (cx - l / 2, yb, zzb)])
    _lueur(f, n0, True, zza, 1.2)
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", "#C9A98C")
    for k in range(3):                                          # les marches que l'on devine
        y, z = pente(0.20 + 0.26 * k, -0.19)
        f.boite((cx + 0.42, y, z), (0.74, 0.13, 0.05), 0, sans=("-z",))
    f.matiere("crepi", CANARD)                                  # un vantail fermé, un vantail relevé
    (ya, zza), (yb, zzb) = pente(0.0, 0.03), pente(1.0, 0.03)
    f.poutre((cx - l / 4, ya, zza), (cx - l / 4, yb, zzb), l / 2 - 0.08, 0.06, 0.008)
    f.poutre((cx + l / 2 + 0.02, ya + 0.02, zza + 0.02), (cx + l / 2 + 0.02, yb, zzb + 0.02), 0.05, 0.06, 0.0)
    a, b = np.array((cx + l / 2 + 0.05, ya, zza)), np.array((cx + l / 2 + 0.05, yb, zzb))
    u = unitaire(np.cross(b - a, (1.0, 0, 0)))
    u = u if u[2] > 0 else -u
    d = 0.36 * u + np.array((0.10, 0, 0))
    f.poutre(a + d, b + d, 0.05, 0.74, 0.008, dessus=unitaire(d))
    f.matiere("laiton", LAITON)
    for t in (0.22, 0.78):
        y, z = pente(t, 0.068)
        f.boite((cx - l / 4, y, z), (l / 2 - 0.12, 0.07, 0.02))
    f.boite((cx - 0.12, *pente(0.5, 0.085)), (0.05, 0.16, 0.03))
    with f.repere((cx, TOUR[1] - 1.32, 0)):
        horaires(f, -0.36, 1.26, 0.96, 0.88)
        _veilleuse(f, (0.62, -0.22, 2.14), 0.36)
        f.matiere("fer_noir")
        f.tube([(0.62, 0, 2.16), (0.62, -0.12, 2.22), (0.62, -0.22, 2.14)], 0.014, 4, lisse=5 if f.detail == 0 else None)
    if f.detail == 0:
        malle(f, (cx - 1.12, -4.45, 0), (0.60, 0.40, 0.36), 84, "#6E4E3C")
        valise(f, (cx - 1.10, -3.85, 0), (0.46, 0.16, 0.33), 78, GARANCE)
        ballot(f, (cx + 1.18, -4.62, 0), 0.24, 0.32)
        seau(f, (cx + 1.12, -4.12, 0))
    f.volume_convexe([(cx + s * (l / 2 + 0.1), y, z) for s in (-1, 1) for y, z in ((y0, 0), (y0, zb), (y1, za), (y1, 0))])


def _cadran_solaire(f, p):
    """Le sixième cadran de la maison, au milieu du jardin : une pierre, une lame de laiton, et le seul qui soit à l'heure."""
    if f.detail >= 2:
        return
    n = 8 if f.detail == 0 else 5
    with f.repere(p):
        f.matiere("calcaire_taille", "#C4CCD0")
        f.tour([(0.30, 0), (0.30, 0.10), (0.17, 0.18), (0.13, 0.62), (0.20, 0.74), (0.30, 0.78), (0.30, 0.86), (0, 0.86)], n, facettes=True)
        if f.detail:
            return
        f.matiere("laiton", LAITON)
        f.tour([(0.25, 0.862), (0.25, 0.874), (0, 0.874)], 16)
        f.prisme([(-0.16, 0), (0.17, 0), (-0.16, 0.24)], -0.010, 0.010, base=kit.FACADE, centre=(0, 0, 0.874))
        f.matiere("bois_sombre", "#8A7466")
        for a in np.radians(np.arange(0, 181, 30)):
            f.poutre((0.13 * math.cos(a), 0.13 * math.sin(a), 0.877), (0.22 * math.cos(a), 0.22 * math.sin(a), 0.877), 0.014, 0.004, 0)
        for k in range(9):                                      # le cercle de dalles, usé par les pas
            a = TAU * k / 9 + 0.2
            f.matiere("calcaire_taille", kit.melange(f, (f.s.socle, "#A9B4B8", "#8FA0AC")))
            with f.repere((0.78 * math.cos(a), 0.78 * math.sin(a), 0), math.degrees(a) + f.alea.uniform(-8, 8)):
                f.prisme([(-0.21, -0.22), (0.20, -0.26), (0.24, 0.23), (-0.18, 0.25)], 0, 0.045 + 0.01 * (k % 2), 0.012, sans=("bas",))


def _cloture(f, a, b, h=0.86, pas=0.17, teinte=CREME):
    """Une petite palissade peinte : elle ne retient personne, elle dit seulement que le jardin est habité."""
    if f.detail >= 3:
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    d, l = b - a, float(np.linalg.norm(b - a))
    z = np.array([0, 0, 1.0])
    base = np.stack([d / l, np.cross(z, d / l), z], 1)
    f.matiere("crepi", teinte)
    if f.detail >= 2:
        for q in ([a, b, b + z * h * 0.9, a + z * h * 0.9],):
            f.polygone(q).polygone(q[::-1])
        return
    for t in (0.26, 0.70):
        f.poutre(a + z * h * t, b + z * h * t, 0.035, 0.07, 0)
    if f.detail:
        for k in range(round(l / 0.6) + 1):
            f.boite(a + d * k / round(l / 0.6) + z * h / 2, (0.10, 0.05, h), base=base, sans=("-z",))
        return
    n = round(l / pas)
    for k in range(n):
        q = a + d * (k + 0.5) / n + base[:, 1] * -0.035
        haut = h * (0.90 + 0.10 * math.sin(k * math.pi / 5) ** 2)
        with f.repere(q, base=base):
            f.prisme([(-0.05, 0), (0.05, 0), (0.05, haut - 0.06), (0, haut), (-0.05, haut - 0.06)], -0.011, 0.011, base=kit.FACADE)


def _jardin_de_la_gare(f, toit):
    """Le jardin, à l'ombre de la tour : un cadran solaire, un érable, l'appentis, l'escalier qui monte au Bureau des retards."""
    x0, x1, y0, y1 = HALL
    souche(f, (-1.75, 2.55, toit.haut(-1.75, 2.55) - 0.35), 2.05, 0.72)
    with f.mur("jardin", y1):
        if f.detail < 3:
            eventail(f, 0, 4.72, 0.14, 1.30, 7, -0.02, bois=f.detail == 0)
            arche(f, 0, 4.72, 1.30, 0.18, 0.13, pied=EGOUT + 0.2, collier=False, clef=False)
            sabliere(f, -2.9, 2.9, EGOUT + 0.10, 0.20, 0.15, -0.02)
            pans(f, (-2.96, -0.62, 1.18, 2.96), 1.05, EGOUT, "d..", sablieres=(False, False))
            with f.repere((2.02, 0, 0)), f.sobre():
                porte(f, 0, 0, 0.98, 2.05, CANARD, lampe=0, montant=0.10, voussure=0.3)
            if f.detail < 2:
                applique(f, (1.18, -0.08, 2.40), 0.38, 0.24)
        fenetre(f, 0.28, 1.35, 0.90, 1.20, chaud=True, voussure=0.6, petits=(2, 3), linge="mi", bac=True)
    with f.mur("gauche", -x0):                                  # le long de la halle : l'appentis, une fenêtre, la glycine
        appentis(f, -1.30, 0.62, 0.72, 2.45, 0.42)
        fenetre(f, -2.72, 1.35, 0.95, 1.25, chaud=True, voussure=0.6, petits=(3, 3), linge="deux", loin=False)
        if f.detail < 2 and "feuillage" in f.permis:
            f.matiere("feuillage")
            for k in range(13 if f.detail == 0 else 6):         # la glycine court sous l'égout
                x = -3.55 + 4.2 * (k + 0.5) / (13 if f.detail == 0 else 6)
                t = ("fleur_violette", "liane_a", "lierre", "fleur_violette", "liane_b")[k % 5]
                f.carton((x + f.alea.uniform(-0.1, 0.1), -0.07 - 0.03 * (k % 3), 3.72 - 0.16 * (k % 3)), 0.62 if f.detail == 0 else 1.0, 0.98, kit.case(t), recto_verso=False)
            lierre(f, -3.62, 0.5, 3.9, 0.66)
    # L'escalier du Bureau des retards longe le mur du fond.
    escalier_bois(f, (0.55, 4.64, 0.0), (3.62, 4.64, 3.02), 0.60, rampe=(-1,))
    if f.detail < 2:
        f.matiere("bois_sombre")
        f.boite((4.12, 4.62, 2.99), (1.04, 0.64, 0.10), 0.01)
        poteau(f, 4.56, 0, 2.95, 0.13, 4.86)
        poteau(f, 3.70, 0, 2.95, 0.13, 4.86)
        rambarde(f, [(3.66, 4.88, 3.04), (4.58, 4.88, 3.04), (4.58, 4.40, 3.04)], 0.92, "croix", 1.0, boules=False)
        portillon(f, (0.60, 4.62, 0.0), 0.60, 0.95)
        tonneau(f, (2.62, 4.42, 0), 0.27, 0.72)
        caisse(f, (3.20, 4.45, 0), (0.50, 0.42, 0.40), 4)
    # Le jardin clos.
    _cadran_solaire(f, (-4.72, 1.42, 0))
    _erable(f, (-4.98, 3.68, 0), 4.0, 1.16, 54)
    _cloture(f, (-6.12, -0.75, 0), (-6.12, 4.88, 0))
    _cloture(f, (-6.12, 4.88, 0), (-3.95, 4.88, 0))
    if f.detail < 2:
        banc(f, (-5.72, 1.40, 0), 1.30, -90)
        linge(f, (-4.30, TOUR[1] + 1.24, 2.62), (-3.72, 4.60, 2.45), "tcst", fleche=0.18)
        poteau(f, -3.72, 0, 2.52, 0.10, 4.62)
        for x, y, t in ((-5.65, 0.10, "lavande"), (-5.72, 2.55, "fleur_blanche"), (-4.35, 4.50, "fougere"), (-5.60, 4.45, "lavande"), (-3.62, 2.85, "herbe_a"), (-3.60, 1.55, "fleur_violette")):
            kit.touffe(f, t, (x, y, 0), 0.62, 0.56, 3)
        panier(f, (-3.62, 3.75, 0))
        seau(f, (-1.05, 4.42, 0))
    f.volume((-6.12, 2.06, 0.5), (0.10, 5.6, 1.0))
    f.volume((-5.04, 4.88, 0.5), (2.2, 0.10, 1.0))
    f.volume((-4.72, 1.42, 0.45), (0.5, 0.5, 0.9))
    f.volume((-5.02, 3.70, 1.2), (0.4, 0.4, 2.4))
    f.volume_convexe([(x, y, z) for x, z in ((0.55, 0.0), (3.62, 3.0), (4.6, 3.0), (4.6, 0.0)) for y in (4.32, 4.92)])
    # Devant la verrière : la lampe du jardin et un banc.
    if f.detail < 3:
        p = (5.62, -4.42)
        f.matiere("fer_noir")
        f.tour([(0.12, 0), (0.12, 0.10), (0.06, 0.20), (0.045, 1.9), (0.065, 1.95), (0.04, 2.02), (0.035, 2.35)] if f.detail == 0 else [(0.08, 0), (0.04, 2.35)], 8 if f.detail == 0 else 4, (*p, 0))
        fanal(f, (p[0], p[1], 2.32), 0.62)
    if f.detail < 2:
        banc(f, (4.42, -4.02, 0), 1.30, 0)
        for x, y, t in ((3.45, -3.80, "lavande"), (5.52, -3.78, "fleur_violette"), (3.40, -4.55, "herbe_a"), (5.10, -4.62, "lavande"), (5.92, -4.55, "herbe_b")):
            kit.touffe(f, t, (x, y, 0), 0.62, 0.60, 3)
    f.volume((5.62, -4.42, 1.2), (0.2, 0.2, 2.4))
