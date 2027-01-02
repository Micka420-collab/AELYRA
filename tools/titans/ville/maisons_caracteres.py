"""Les huit caractères des maisons courantes d'Ostrelle, chacun à deux et à trois niveaux."""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, lineaire
from .maisons_outils import *
from .maisons_outils import _lueur
from .maisons_pieces import *

TOITS = {
    "A": ("#2B4C5B", "#355C68", "#233F4E", "#3C6A70"),       # canard
    "B": ("#43515F", "#4D5D6C", "#374452", "#5A6A78"),       # ardoise
    "C": ("#3B5249", "#466056", "#31453D", "#547066"),       # bronze vert
    "D": ("#3C4459", "#484F66", "#32394B", "#5A6178"),       # indigo
    "E": ("#2F5F5A", "#3A6E66", "#254C49", "#4A7F75"),       # jade
    "F": ("#6F8791", "#7F979E", "#5E747E", "#93A8AA"),       # nacre
    "G": ("#4C4760", "#5B5570", "#3F3B52", "#6C6682"),       # prune
    "H": ("#4C7A80", "#5A8A8E", "#3F686F", "#6E9A9A"),       # turquoise lavé
}


# ------------------------------------------------------------------------------------------------ A. Le Wagon
def _voiture(f, x0, x1, y0, y1, z0, z1, bas=LIE, bande=CREME, r=0.6, appui=1.05, linteau=0.72, lattes="rj", sous=0.64):
    """La caisse d'une voiture : panneau bas à couvre-joints, bande des vitres, frise, filets de laiton.
    `sous` : le jour sous le châssis, que l'on ferme aux niveaux éloignés."""
    l, p, c = x1 - x0, y1 - y0, ((x0 + x1) / 2, (y0 + y1) / 2, 0)
    a, b = z0 + appui, z1 - linteau
    n = {0: 5, 1: 3}.get(f.detail, 1)
    with f.repere(c):
        for za, zb, t in ((z0, a, bas), (a, b, bande), (b, z1, bas)):
            f.matiere("crepi", t)
            f.prisme(boucle(l, p, r, n), za - (sous if za == z0 and f.detail >= 2 else 0), zb, sans=("haut", "bas"))
        if f.detail >= 2:
            return a, b
        f.matiere("bois_sombre", "#A08C7C", ombre=0.62)         # le plancher, vu de la rue
        f.polygone([(x, y, z0 + 0.02) for x, y in boucle(l, p, r, n)][::-1])
        for z, h in ((z0 + 0.05, 0.10), (a, 0.075), (b, 0.075)):
            q = np.array([(x, y, z) for x, y in boucle(l, p, r, n)])      # la même boucle que le mur : le filet ne rentre pas dans l'angle
            f.matiere("laiton" if h < 0.1 else "bois_sombre", LAITON if h < 0.1 else None)
            f.tube(np.vstack([q, q[:1]]), [(0.035, h / 2)] * (len(q) + 1), section=kit.CARRE, bouts=False, seuil=30)
        if f.detail == 0:
            for cote, w, d in (("r", l, p), ("j", l, p), ("d", p, l), ("g", p, l)):
                if cote not in lattes:
                    continue
                with f.repere((0, 0, 0), {"r": 0, "d": 90, "j": 180, "g": -90}[cote]):
                    f.matiere("crepi", lineaire(bas) * 0.78)
                    m = round((w - 2 * r) / 0.36)
                    for k in range(m + 1):
                        x = -w / 2 + r + (w - 2 * r) * k / m
                        f.boite((x, -d / 2 - 0.008, (z0 + a) / 2 + 0.03), (0.045, 0.03, a - z0 - 0.14), sans=("+y", "+z", "-z"))
    return a, b


def _tympans(f, toit, plan, z, teinte, r=0.55, n=12):
    """Ferme le jour entre le haut d'une caisse aux coins ronds et la courbe du toit."""
    if f.detail >= 3:
        return
    x0, x1, y0, y1 = plan
    for cote, q in zip("rdjg", (y0, x1, y1, x0)):
        toit.appui(cote, q)
    f.matiere("crepi", teinte)
    for c, (p, w) in {0: (((x0 + x1) / 2, y0), x1 - x0), 90: ((x1, (y0 + y1) / 2), y1 - y0), 180: (((x0 + x1) / 2, y1), x1 - x0), 270: ((x0, (y0 + y1) / 2), y1 - y0)}.items():
        a = math.radians(c)
        with f.repere((*p, 0), c):
            panneau(f, -w / 2 + r, w / 2 - r, z, lambda x: max(z, toit.haut(p[0] + x * math.cos(a), p[1] + x * math.sin(a), f.detail) - 0.06), haut=0.6, n=n)
    if f.detail >= 2:
        return
    f._teinte = f._teinte * 0.8
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):      # les quatre angles ronds
        q = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.radians(np.linspace(a0, a0 + 90, 4 if f.detail == 0 else 2))]
        h = [max(z + 0.01, toit.haut(*c, f.detail) - 0.05) for c in q]
        for u, v, hu, hv in zip(q[:-1], q[1:], h[:-1], h[1:]):
            f.polygone([(*u, z), (*v, z), (*v, hv), (*u, hu)])


def wagon(d, etages=2):
    return (_wagon_a_quai if etages == 2 else _wagon_perche)(d)


def _wagon_a_quai(d):
    """Deux niveaux : une voiture de caravane posée sur son quai de pierre, roues comprises."""
    f = Maison("SM_AEL_OST_Maison_A2", d, 102, style(toits=TOITS["A"], portes=(CANARD,)), garde=("feuillage", "enseignes"))
    pierre = f.s.socle
    # Le quai : un rez-de-chaussée tout en pierre bleue, sa bordure en saillie.
    murs(f, -4.40, 4.40, -3.42, 2.95, 0, 2.45, "calcaire_taille", pierre, haut=0.62)
    with f.mur("rue", 3.42):
        porte(f, teinte=CANARD, lampe=-1)
        for x in (-2.75, 2.75):
            fenetre(f, x, 0.98, 1.45, 1.10, chaud=x < 0, voussure=0.45, petits=(4, 2), appui=False, cadre=0.07, saillie=0.06)
            encadrement(f, x, 0.98, 1.59, 1.17, 0.45, ep=0.11)
        chaine(f, -4.40, 0, 2.35, 1, l=(0.70, 0.46), ep=0.10)
        chaine(f, 4.40, 0, 2.35, -1, l=(0.70, 0.46), ep=0.10)
    if d < 3:
        dalle(f, -4.5, 4.5, -3.875, -3.30, 2.58, 0.24, "calcaire_taille", lineaire(pierre) * 1.25, 0.03)
        f.matiere("calcaire_taille", pierre)
        f.polygone([(-4.394, -3.414, 2.45), (4.394, -3.414, 2.45), (4.394, 2.944, 2.45), (-4.394, 2.944, 2.45)])
    if d < 2:
        f.matiere("fer_noir", ombre=0.5)
        f.boite((0, -0.55, 2.88), (7.9, 5.4, 0.66), sans=("+z", "-z"))      # l'ombre sous le châssis
        for x in (-3.55, -1.95, 1.95, 3.55):
            roue(f, (x, -3.70, 2.98), 0.42, 0.10, 6)
            f.matiere("fer_noir")
            f.tube([(x - 0.5, -3.80, 3.06), (x, -3.80, 2.93), (x + 0.5, -3.80, 3.06)], [(0.05, 0.03)] * 3, section=kit.CARRE, lisse=6)
        cale(f, (-1.42, -3.70, 2.58), 1)
        cale(f, (-4.05, -3.70, 2.58), -1)
        sabliere(f, -4.55, 4.55, 3.14, 0.24, 0.20, -3.90, sans=())
        for s in (-1, 1):
            for y in (-2.6, 2.2):
                tampon(f, (s * 4.52, y, 3.14), s)
    # La voiture.
    a, b = _voiture(f, -4.52, 4.52, -3.95, 3.90, 3.20, 6.22)
    toit = Toit(9.40, 8.70, 2.45, 6.22, "miche", 1.9, 0.20, sourcils=[(0, 1.45, 0.62, -1)])
    _tympans(f, toit, (-4.52, 4.52, -3.95, 3.90), 6.22, LIE)
    with f.mur("rue", 3.95):
        for x in (-3.42, -1.92, 1.92, 3.42):
            glace(f, x, a + 0.06, 1.20, b - a - 0.14, chaud=x != 1.92)
        for x in (-0.36, 0.36):
            glace(f, x, 3.62, 0.56, 1.84, chaud=True, r=0.14, traverse=0.36, loin=x > 0)
        balcon(f, 0, 3.24, 2.3, 0.47, motif="vague", fleurs=False, consoles=2)
        if d < 2:
            f.matiere("enseignes")
            f.carton((0, -0.03, 5.98), 0.62, 0.62, kit.case("caravane"))
    with f.mur("jardin", 3.90), f.sobre():
        for x in (-2.9, 0, 2.9):
            glace(f, x, a + 0.06, 1.20, b - a - 0.14)
    # Côté jardin, la voiture déborde du quai : deux béquilles de bois la portent, et l'on vit dessous.
    arriere(f, 2.95, porte_=1.9, fenetres=(-0.2, 3.5), abri=(-3.9, -1.6), teinte=OCRE, prof=0.62, pierre=0.30)
    if d < 3:
        with f.mur("jardin", 2.95):
            for x in (-4.20, 0.80, 4.20):
                poteau(f, x, 0.0, 3.04, 0.22, -0.74, collier=(2.55,) if d == 0 else ())
            sabliere(f, -4.45, 4.45, 3.12, 0.20, 0.25, -0.74, sans=("+z",))
            linge(f, (0.92, -0.74, 2.62), (4.08, -0.74, 2.62), "tcst", fleche=0.10)
    toit.couvrir(f, TOITS["A"], (0.50, 0.50))
    lanterneau(f, 0, 0, toit.haut(0, 0), 5.6, 1.5)
    fumee(f, 2.7, 1.9, toit.haut(2.7, 1.9) - 0.2, toit.haut(0, 0) + 0.9)
    # Ce qui traîne sur le quai.
    banc(f, (-2.75, -3.64, 0), 1.35, 0)
    valise(f, (-3.12, -3.66, 0.475), tour=8)
    plante(f, (1.42, -3.62, 0), dessin="fleur_blanche")
    seau(f, (3.75, -3.64, 0))
    solide(f, -4.5, 4.5, -3.875, 2.95, 2.58, 0.46, haut=6.22, avance=0.08, cote=0.1)
    coiffe(f, toit)
    return f.finir()


def _wagon_perche(d):
    """Trois niveaux : la voiture est garée sur le toit, sur sa voie de garage ; au bout des rails, une terrasse et un butoir."""
    f = Maison("SM_AEL_OST_Maison_A3", d, 103, style(toits=TOITS["A"], portes=(ROUILLE,), enduits=("#F7E7CC",)), garde=("feuillage", "toile"), h=9.3)
    mur = f.s.enduits[0]
    murs(f, -4.40, 4.40, -3.40, 3.30, 0, 2.95, teinte=mur, haut=0.55)
    with f.mur("rue", 3.40):
        socle(f, -4.40, 4.40, 0.80, libre=[(-0.80, 0.80)])
        porte(f, teinte=ROUILLE, lampe=1)
        for x in (-2.85, 2.85):
            fenetre(f, x, 1.02, 1.70, 1.10, chaud=x > 0, voussure=0.35, petits=(4, 2), linge="mi" if x > 0 else None)
        porche(f, (-4.28, -1.42, 1.42, 4.28), 2.64, -0.33)
    if d < 2:
        plafond(f, -4.5, 4.5, -4.0, -3.38, 2.92, solives=0.6)
    # L'étage : pans de bois, une avancée vitrée à gauche, un balcon à droite.
    murs(f, -4.50, 4.50, -3.84, 3.84, 2.92, 6.22, teinte=mur, haut=0.6)
    with f.mur("rue", 3.84):
        kit.colombage(f, f.s, 9.0, 2.92, 6.2, 6, "cintre", libres=(1, 2, 4))
        oriel(f, -1.55, 3.45, 5.75, 2.5, 0.50, corps=ROUILLE)
        fenetre(f, 2.22, 3.62, 1.05, 1.75, chaud=True, voussure=0.8, petits=(2, 4), appui=False, linge="deux")
        balcon(f, 2.22, 3.30, 2.3, 0.50, motif="croix", consoles=2)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            kit.colombage(f, f.s, 7.68, 2.92, 6.2, 4, "cintre", libres=(1, 2))
            fenetre(f, 1.0, 3.9, 0.8, 1.2)
    # La voie de garage : traverses, deux rails de laiton, un butoir.
    dalle(f, -4.62, 4.62, -4.05, 4.05, 6.34, 0.18, "bois_sombre", "#E9D2C0")
    if d < 2:
        f.matiere("bois_sombre", "#C9A98C")
        for k in range(13 if d == 0 else 0):
            f.boite((-4.35 + 0.725 * k, 0, 6.38), (0.26, 8.30, 0.14), 0, fil="y")
        f.matiere("laiton", LAITON)
        for y in (-3.05, 3.05):
            f.boite((0, y, 6.49), (9.24, 0.08, 0.10), sans=("-z",))
            for x in (-3.5, -1.9, 0.2, 1.6):
                roue(f, (x, y - 0.02, 6.90), 0.38, 0.12, 6) if y < 0 else None
        f.matiere("fer_noir", ombre=0.5)
        f.boite((-0.95, 0.05, 6.75), (6.2, 5.8, 0.55), sans=("+z", "-z"))
        cale(f, (2.02, -3.05, 6.54), 1)
    plan = (-4.45, 2.35, -3.30, 3.30)
    a, b = _voiture(f, *plan, 6.98, 9.32, bas=CANARD, appui=0.82, linteau=0.52, lattes="rjd")
    toit = Toit(7.95, 7.55, 2.05, 9.32, "miche", 1.55, 0.34, x=-0.72, sourcils=[(0.55, 1.2, 0.42, -1)])
    _tympans(f, toit, plan, 9.32, CANARD)
    with f.mur("rue", 3.30):
        if d < 2:
            sabliere(f, -4.45, 2.35, 6.92, 0.20, 0.18, -0.02)
        for x in (-3.72, -2.52, -1.32, -0.12, 1.42):
            glace(f, x, a + 0.05, 1.0, b - a - 0.12, chaud=x != -1.32, linge="mi" if x == 1.42 else None)
    with f.mur("jardin", 3.30), f.sobre():
        for x in (0.2, 2.6):
            glace(f, x, a + 0.05, 1.0, b - a - 0.12)
    arriere(f, 3.30, porte_=-1.9, fenetres=(0.4,), abri=(1.7, 4.2), teinte=SAUGE, prof=0.50, sous=(4.5, 3.84, 2.92))
    with f.mur("jardin", 3.84), f.sobre():
        pans(f, (-4.40, -1.60, 1.60, 4.40), 2.92, 6.22, "g.d")
        for x in (-0.62, 0.62):
            fenetre(f, x, 3.95, 0.85, 1.30, voussure=0.3, petits=(2, 3))
        linge(f, (2.0, -0.30, 5.35), (4.1, -0.30, 5.45), "cst", fleche=0.10, bras=0)
    with f.mur("droite", 2.35):
        glace(f, 0.0, 7.05, 0.85, 2.0, chaud=True, r=0.3, traverse=0.45)
        for y in (-1.9, 1.9):
            glace(f, y, a + 0.05, 1.0, b - a - 0.12, chaud=y > 0)
    toit.couvrir(f, TOITS["A"], (0.55, 0.53))
    lanterneau(f, -0.75, 0, toit.haut(-0.75, 0), 4.3, 1.4, n=7, corps=CANARD)
    fumee(f, -3.3, 1.7, toit.haut(-3.3, 1.7) - 0.2, toit.haut(-0.75, 0) + 0.8)
    # La terrasse au bout des rails.
    rambarde(f, [(2.5, -3.97, 6.34), (4.55, -3.97, 6.34), (4.55, 3.97, 6.34), (2.5, 3.97, 6.34)], 1.0, "croix", 1.6)
    velum(f, 2.75, 4.50, -1.9, 2.6, 8.75, 9.0, poteaux=((4.5, -1.9), (4.5, 2.6)), base=6.34, n=6)
    if d < 2:
        f.matiere("bois_sombre")
        f.boite((4.28, -3.05, 6.80), (0.22, 0.34, 0.75), 0.02)
        f.matiere("crepi", GARANCE)
        f.boite((4.15, -3.05, 6.95), (0.08, 0.50, 0.34), 0.02)
    plante(f, (3.9, -2.2, 6.34), 0.30, 0.46, "erable_a", ARDOISE, 1.5)
    plante(f, (3.0, 3.4, 6.34), 0.24, 0.40, "lavande", ROUILLE)
    chaise(f, (3.6, 0.5, 6.34), 60)
    linge(f, (2.33, 2.72, 8.45), (4.5, 2.62, 8.25), "tst")
    banc(f, (-2.85, -3.62, 0), 1.35)
    panier(f, (-3.3, -3.62, 0.475))
    plante(f, (1.95, -3.66, 0), dessin="lavande")
    tonneau(f, (3.4, -3.60, 0), 0.24, 0.66)
    solide(f, -4.5, 4.5, -3.875, 3.4, 2.66, 0.47, haut=6.34, avance=0.1)
    f.volume((-1.05, 0, 7.9), (6.8, 6.6, 3.1))
    coiffe(f, toit)
    return f.finir()


# ------------------------------------------------------------------------------------------------ B. Le Pignon à l'heure
def pignon(d, etages=2):
    return (_pignon_etoile if etages == 2 else _pignon_horloge)(d)


def _heures(f, x, z, r0, haut, pas=30, teinte=None, y=0.0, l=0.13, r1=9.0):
    """Le pignon en cadran : un rayon de bois par heure, du cercle central jusque sous le toit ; un clou de laiton au bout."""
    if f.detail >= 2:
        return
    t = teinte or f.s.bois[0]
    for a in range(0, 181, pas):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        r = r0
        while r < r1 and z + s * (r + 0.1) < haut(x + c * (r + 0.1)) - 0.12 and abs(x + c * r) < f.l / 2:
            r += 0.05
        if r - r0 < 0.15:
            continue
        f.matiere("bois_sombre", t)
        f.poutre((x + c * r0, y - 0.03, z + s * r0), (x + c * r, y - 0.03, z + s * r), 0.07, l, 0.010, dessus=(-s, 0, c))
        if f.detail == 0:
            q = r0 + 0.14
            f.matiere("laiton", LAITON)
            f.tour([(0.055, 0), (0.05, 0.03), (0, 0.045)], 6, (x + c * q, y - 0.065, z + s * q), base=kit.FACADE)


def _pignon_etoile(d):
    """Deux niveaux : le pignon entier est un cadran, une étoile de verre au milieu et un rayon de bois par heure."""
    f = Maison("SM_AEL_OST_Maison_B2", d, 202, style(toits=TOITS["B"], portes=(NUIT,), enduits=("#FBEBD2",)), garde=("feuillage", "enseignes"))
    mur = f.s.enduits[0]
    toit = Toit(8.70, 9.34, 3.7, 6.2, "berceau", tour=90)
    murs(f, -4.42, 4.42, -3.45, 3.25, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.45):
        socle(f, -4.42, 4.42, 0.85, libre=[(-0.80, 0.80)])
        chaine(f, -4.42, 0.85, 2.7, 1)
        chaine(f, 4.42, 0.85, 2.7, -1)
        porte(f, teinte=NUIT, lampe=1)
        fenetre(f, -2.65, 1.05, 1.35, 1.35, chaud=True, voussure=1.0, petits=(3, 3), linge="mi")
        fenetre(f, 2.75, 1.05, 1.35, 1.35, chaud=False, voussure=1.0, petits=(3, 3))
        for x in (-4.22, -1.42, 1.42, 4.22):
            aisselier(f, x, 2.94, 0.46, 1.2)
        eclat(f, -3.75, 1.75, 0.7, 0.6)
    if d < 2:
        plafond(f, -4.5, 4.5, -3.95, -3.40, 2.955, solives=0.62)
    murs(f, -4.5, 4.5, -3.92, 3.80, 2.94, 6.2, teinte=mur, haut=0.65, toit=toit)
    with f.mur("rue", 3.92):
        sabliere(f, -4.62, 4.62, 3.05, 0.26, 0.20, -0.04)
        pans(f, (-4.41, -3.88, -2.02, -1.02, 1.02, 2.02, 3.88, 4.41), 3.16, 6.30, ".n...n.", sablieres=(False, True), allege=0.82)
        fenetre(f, 0, 3.36, 1.50, 2.20, chaud=True, voussure=1.0, petits=(4, 4), appui=False, linge="deux")
        for x in (-2.95, 2.95):
            fenetre(f, x, 4.12, 0.95, 1.40, voussure=0.5, petits=(2, 3), volets=True, chaud=x < 0)
        balcon(f, 0, 3.30, 3.3, 0.50, motif="vague", consoles=3)
    toit.pignon(f, 3.92, 6.2, mur, "rue", portee=9.0, n=18)
    with f.mur("rue", 3.92):
        z = 7.66
        _heures(f, 0, z, 1.16, lambda x: toit.haut(x, -3.92), teinte="#FFFFFF")
        croissant(f, 0, z, 0.93, 1.27, 0.09, -0.07, ep=0.11)
        hublot(f, 0, z, 0.80)
    toit.couvrir(f, TOITS["B"], (0.52, 0.54), large=0.24)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            fenetre(f, -1.6, 3.95, 0.8, 1.2, petits=(2, 3))
            if d < 2:
                sabliere(f, *flanc(cote, -3.9, 3.8), 3.05, 0.24, 0.10)
    toit.pignon(f, 3.80, 6.2, mur, "jardin", portee=9.0, n=14)
    arriere(f, 3.25, porte_=1.9, fenetres=(-0.4,), abri=(-4.2, -1.4), sous=(4.5, 3.80, 2.94))
    with f.mur("jardin", 3.80):
        pans(f, (-4.41, -2.2, 0, 2.2, 4.41), 2.94, 6.30, "d..g")
        for x in (-1.1, 1.1):
            fenetre(f, x, 4.0, 0.95, 1.35, petits=(2, 2))
        hublot(f, 0, 7.45, 0.55, chaud=False, loin=False, leger=True)
        linge(f, (-4.1, -0.32, 5.5), (-1.9, -0.32, 5.5), "ctst", bras=0)
    souche(f, (2.55, 1.5, toit.haut(2.55, 1.5) - 0.4), 1.9, 0.75)
    banc(f, (2.75, -3.66, 0), 1.3)
    plante(f, (-1.55, -3.66, 0), dessin="fleur_violette")
    balai(f, (3.75, -3.47, 0))
    panier(f, (2.45, -3.66, 0.475), 0.20, fruits="#E0B24C")
    solide(f, -4.5, 4.5, -3.875, 3.85, 2.94, 0.43, haut=6.2, avance=0.05)
    coiffe(f, toit)
    return f.finir()


def _pignon_horloge(d):
    """Trois niveaux : une gare en miniature. Un seul grand arc vitré sur deux étages, l'horloge au milieu de l'éventail."""
    f = Maison("SM_AEL_OST_Maison_B3", d, 203, style(toits=TOITS["B"], portes=(OCRE,), enduits=("#F6DEBE",)), garde=("feuillage", "enseignes"), h=9.3)
    mur = f.s.enduits[0]
    toit = Toit(8.75, 9.48, 4.3, 9.3, [(0, 1.0), (0.16, 0.93), (0.36, 0.72), (0.56, 0.44), (0.76, 0.19), (0.91, 0.07), (1.0, 0.09)], tour=90, cambre=0.35)
    murs(f, -4.42, 4.42, -3.40, 3.25, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.40):
        socle(f, -4.42, 4.42, 0.70, libre=[(-0.80, 0.80)])
        porte(f, teinte=OCRE, lampe=-1)
        for x in (-2.85, 2.85):
            fenetre(f, x, 0.92, 1.90, 1.45, chaud=True, voussure=0.7, petits=(5, 3), linge="mi" if x < 0 else None)
        porche(f, (-4.27, -1.45, 1.45, 4.27), 2.62, -0.34, monte=0.80)
    if d < 2:
        plafond(f, -4.5, 4.5, -3.95, -3.38, 2.90, solives=0.6)
    murs(f, -4.5, 4.5, -3.90, 3.80, 2.90, 9.3, teinte=mur, haut=0.65, toit=toit)
    toit.pignon(f, 3.90, 9.3, mur, "rue", portee=9.0, n=18)
    r, zn = 2.75, 8.55                                        # le jour de la grande verrière et la naissance de son arc
    with f.mur("rue", 3.90):
        pans(f, (-4.41, -3.25, 3.25, 4.41), 2.92, 6.10, "g.d", sablieres=(True, False))
        pans(f, (-4.41, 4.41), 6.10, 9.36, ".", sablieres=(False, False))
        if d < 3:
            arche(f, 0, zn, r, 0.28, 0.24, pied=3.1, teinte="#FFFFFF")
        # Deux étages de carreaux entre les jambes de l'arc, puis l'éventail et son horloge.
        for z0, h, m in ((3.35, 2.35, 3), (6.34, zn - 6.34, 3)):
            for k, x in enumerate((-2.06, -0.69, 0.69, 2.06)):
                if d < 2:
                    _carreaux(f, x, z0, 1.30, h, 3, m + (z0 < 4), chaud=(k, z0 < 4) != (3, True), linge="deux" if (k, z0 < 4) == (0, True) else None)
                else:
                    vitre(f, x, z0, 1.25, h - 0.1, -0.02, chaud=True) if d == 2 or k % 3 == 0 else None
        eventail(f, 0, zn, 1.10, r, 10, y=-0.02)
        if d < 2:
            f.matiere("bois_sombre")
            f.boite((0, -0.06, zn), (2 * r, 0.14, 0.16), 0.012, sans=("+y",))
            f.boite((0, -0.06, 5.95), (2 * r, 0.14, 0.52), 0.012, sans=("+y",))
            f.boite((0, -0.06, 3.24), (2 * r, 0.14, 0.22), 0.012, sans=("+y",))
            for x in (-1.375, 0, 1.375):
                f.boite((x, -0.05, (3.3 + zn) / 2), (0.13, 0.12, zn - 3.3), 0, fil="z", sans=("+y", "+z", "-z"))
        croissant(f, 0.0, 9.45, 1.02, 1.36, -0.10, -0.05, y=-0.02, ep=0.12)
        horloge(f, (0, -0.10, 9.45), 0.98, heure=7.75)
        balcon(f, 0, 6.30, 5.7, 0.52, motif="vague", consoles=4, h=0.95)
        for s in (-1, 1):
            fenetre(f, s * 3.83, 4.1, 0.50, 1.15, voussure=1.0, petits=(1, 3), chaud=s < 0, cadre=0.07)
            fenetre(f, s * 3.83, 7.0, 0.50, 1.15, voussure=1.0, petits=(1, 3), chaud=s > 0, cadre=0.07)
    toit.couvrir(f, TOITS["B"], (0.54, 0.54), large=0.24)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            fenetre(f, -1.6, 3.95, 0.8, 1.2)
            fenetre(f, 1.4, 7.10, 0.8, 1.2)
            if d < 2:
                sabliere(f, *flanc(cote, -3.9, 3.8), 6.05, 0.22, 0.10)
    toit.pignon(f, 3.80, 9.3, mur, "jardin", portee=9.0, n=14)
    arriere(f, 3.25, porte_=-1.9, fenetres=(0.5,), abri=(1.5, 4.2), sous=(4.5, 3.80, 2.90))
    with f.mur("jardin", 3.80):
        with f.sobre():
            for z in (3.95, 7.05):
                for x in (-2.3, 0.1, 2.5):
                    fenetre(f, x, z, 0.92, 1.30, volets=z > 5, petits=(2, 2))
        sabliere(f, -4.5, 4.5, 6.05, 0.22, 0.12)
        hublot(f, 0, 10.8, 0.55, chaud=True, loin=False, leger=True)
    zc, yc = toit.haut(0, -0.8), -0.8                       # le campanile et sa cloche
    if d == 3:
        f.matiere("bois_sombre")
        f.boite((0, yc, zc + 0.75), (0.95, 0.95, 1.5), sans=("-z", "+z"))
        cone(f, (0, yc, zc + 1.42), 1.0, 1.05, TOITS["B"], loin=((8, 2), (6, 1), (1, 1)))
    else:
        f.matiere("bois_sombre")
        f.boite((0, yc, zc + 0.10), (1.25, 1.25, 0.6), 0.02, sans=("-z",))
        if d == 2:
            f.boite((0, yc, zc + 0.95), (0.80, 0.80, 1.1), sans=("-z", "+z"))
        if d < 2:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    poteau(f, sx * 0.48, zc + 0.35, zc + 1.45, 0.13, yc + sy * 0.48)
            f.matiere("laiton", LAITON)
            f.tour([(0.36, 0), (0.30, 0.10), (0.22, 0.34), (0.14, 0.46), (0, 0.50)], 10, (0, yc, zc + 0.68))
            f.tube([(0, yc, zc + 1.10), (0, yc, zc + 1.75)], 0.03, 5, bouts=False)
            f.prise("Cloche", (0, yc, zc + 1.20))
        cone(f, (0, yc, zc + 1.42), 1.0, 1.05, TOITS["B"], (0.40, 0.35))
        girouette(f, (0, yc, zc + 2.4), 0.9)
    souche(f, (-2.4, 1.9, toit.haut(-2.4, 1.9) - 0.4), 1.7, 0.75)
    seau(f, (3.6, -3.62, 0))
    chaise(f, (-3.3, -3.64, 0), 170)
    plante(f, (1.98, -3.66, 0), dessin="fleur_jaune")
    solide(f, -4.5, 4.5, -3.875, 3.85, 2.90, 0.47, haut=9.3, avance=0.03)
    coiffe(f, toit)
    return f.finir()


def _carreaux(f, x, z, l, h, nx, nz, y=0.0, chaud=True, linge=None, t=0.034):
    """Un panneau de verrière : un carreau de fond, une grille de petits bois."""
    n0 = len(f.lots)
    f.matiere("verre_chaud" if chaud else "verre_froid")
    f.polygone([(x - l / 2, y - 0.012, z), (x + l / 2, y - 0.012, z), (x + l / 2, y - 0.012, z + h), (x - l / 2, y - 0.012, z + h)])
    _lueur(f, n0, chaud, f.point((x, y, z))[2], h)
    if linge:
        rideau(f, x, z, l, h, y, linge, chaud=chaud)
    if f.detail == 0:
        f.matiere("bois_sombre")
        for k in range(1, nx):
            f.boite((x - l / 2 + l * k / nx, y - 0.028, z + h / 2), (t, 0.035, h), sans=("+y", "+z", "-z"))
        for k in range(1, nz):
            f.boite((x, y - 0.025, z + h * k / nz), (l, 0.035, t), sans=("+y", "+x", "-x"))


# ------------------------------------------------------------------------------------------------ C. La Consigne
def consigne(d, etages=2):
    return (_consigne_malles if etages == 2 else _consigne_tour)(d)


def _guichet(f, x, l=2.2, z=0.98, h=1.45, avance=0.40, volet=ROUILLE):
    """Le guichet de dépôt : tablette, volet relevé en auvent, lumière au fond, un registre ouvert."""
    vitre(f, x, z, l, h, -0.01, True)
    if f.detail >= 2:
        return
    f.matiere("bois_sombre")
    for s in (-1, 1):
        f.boite((x + s * (l / 2 + 0.06), -0.06, z + h / 2), (0.14, 0.14, h + 0.1), 0.012, sans=("+y",))
    f.boite((x, -0.06, z + h + 0.07), (l + 0.28, 0.14, 0.14), 0.012, sans=("+y",))
    f.boite((x, -avance / 2, z - 0.04), (l + 0.36, avance, 0.09), 0.018, sans=("+y",))
    f.matiere("crepi", volet)
    a = math.radians(28)
    f.boite((x, -avance * 0.5, z + h - 0.02), (l + 0.02, avance / math.cos(a) * 0.98, 0.045), 0.01, base=np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]))
    if f.detail == 0:
        f.matiere("fer_noir")
        for s in (-1, 1):
            f.tube([(x + s * l * 0.46, -0.02, z + h - 0.55), (x + s * l * 0.46, -avance + 0.03, z + h - 0.15)], 0.012, 4, bouts=False)
        f.matiere("bois_sombre")
        for k in (-1, 1):
            f.boite((x + k * l / 6, -0.03, z + h / 2), (0.05, 0.04, h), sans=("+y", "+z", "-z"))
        f.matiere("crepi", "#FFF8E8")
        f.boite((x - 0.45, -avance * 0.55, z + 0.03), (0.44, 0.28, 0.04))
        f.matiere("laiton", LAITON)                            # la sonnette du comptoir
        f.tour([(0.075, 0), (0.06, 0.045), (0.015, 0.065), (0.02, 0.09), (0, 0.095)], 8, (x + 0.35, -avance * 0.55, z + 0.005))


def _consigne_malles(d):
    """Deux niveaux : l'étage est une étagère. Dessus, la galerie à bagages d'une diligence, chargée pour toujours."""
    f = Maison("SM_AEL_OST_Maison_C2", d, 302, style(toits=TOITS["C"], portes=(SAUGE,), enduits=("#F3E2C2",)), garde=("toile", "enseignes"))
    mur = f.s.enduits[0]
    toit = Toit(9.48, 8.72, 2.75, 6.2, "brise")
    murs(f, -4.42, 4.42, -3.42, 3.30, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.42):
        socle(f, -4.42, 4.42, 0.80, libre=[(-0.80, 0.80)])
        porte(f, teinte=SAUGE, lampe=1)
        _guichet(f, -2.75, 2.3)
        porche(f, (-4.27, -1.45, 1.45, 4.27), 2.62, -0.32, monte=0.55, libres=(0, 2))
        if d < 3:
            etageres(f, 1.72, 4.05, 0.82, 2.48, ("ppp", "ppp", "ppp"), 0.20)
    if d < 2:
        plafond(f, -4.5, 4.5, -3.94, -3.40, 2.92, solives=0.62)
    murs(f, -4.5, 4.5, -3.42, 3.80, 2.92, 6.2, teinte=mur, haut=0.65, cotes="djg", toit=toit, n=12)
    if d < 3:                                                  # la lisse sous les rayonnages, la planche sous l'égout
        dalle(f, -4.5, 4.5, -3.95, -3.42, 3.08, 0.17, biseau=0)
        murs(f, -4.5, 4.5, -3.90, 3.8, 6.10, 6.2, "bois_sombre", cotes="r", toit=toit, n=12, haut=0.8)
    if d < 2:                                                  # les joues des rayonnages
        for s in (-1, 1):
            f.matiere("bois_sombre")
            f.boite((s * 4.45, -3.68, 4.62), (0.13, 0.54, 3.30), 0.012, fil="z")
    with f.mur("rue", 3.42):
        etageres(f, -4.45, -1.18, 3.10, 6.12, ("pmf", "tpb", "fjp"), 0.52)
        etageres(f, 1.18, 4.45, 3.10, 6.12, ("ngp", "pcf", "bpo"), 0.52)
        # La travée de levage.
        f.matiere("crepi", mur)
        panneau(f, -1.18, 1.18, 2.98, 6.30, -0.30, haut=0.7)
    with f.mur("rue", 3.72):
        porte_charge(f, 0, 3.05)
        dalle(f, -1.12, 1.12, -0.68, 0, 3.12, 0.16, teinte="#E2CDBE") if d < 3 else None
    # La lucarne au palan : un pignon étroit qui perce l'égout.
    luc = Toit(4.6, 3.5, 1.45, 8.05, "cloche", x=0, y=-2.12, tour=90, cambre=0.2)
    if d < 3:
        murs(f, -1.30, 1.30, -3.92, -0.6, 6.05, 8.05, teinte=mur, cotes="rdg", haut=0.7, toit=luc)
    with f.mur("rue", 3.92):
        fenetre(f, 0, 6.62, 1.05, 1.25, chaud=True, voussure=1.0, petits=(3, 3))
        pans(f, (-1.21, 1.21), 6.15, 8.15, ".", sablieres=(True, True))
    luc.pignon(f, 3.92, 8.05, mur, "rue", portee=2.6, n=10)
    with f.sobre():
        luc.pignon(f, 0.02, 8.6, mur, "jardin", portee=1.9, n=6)
    luc.couvrir(f, TOITS["C"], (0.46, 0.46), large=0.17, colliers=0.9)
    with f.mur("rue", 3.92):
        palan(f, 0, 8.45, 0.38, 2.0)
    toit.couvrir(f, TOITS["C"], (0.56, 0.55), dos=(0.68, 0.66), faitage=False, large=0.20)
    galerie_bagages(f, -3.5, 3.5, -0.85, 1.35, toit.haut(0, 0) + 0.02, n=7)
    fumee(f, 3.45, 2.45, toit.haut(3.45, 2.45) - 0.2, toit.haut(0, 0) + 0.75)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            fenetre(f, 0.0, 6.75, 1.0, 1.15, voussure=1.0, petits=(2, 2))
            if d < 2:
                sabliere(f, *flanc(cote, -3.4, 3.8), 6.10, 0.22, 0.12)
                sabliere(f, *flanc(cote, -3.4, 3.8), 3.02, 0.22, 0.12)
            fenetre(f, 0.9, 3.9, 0.8, 1.2, petits=(2, 2))
    arriere(f, 3.30, porte_=0.4, fenetres=(-1.6, 2.6), abri=(-4.2, -2.4), teinte=ROUILLE, sous=(4.5, 3.80, 2.92))
    with f.mur("jardin", 3.80):
        with f.sobre():
            for x in (-2.7, 0, 2.7):
                fenetre(f, x, 3.95, 0.92, 1.30, petits=(2, 2))
        sabliere(f, -4.5, 4.5, 3.05, 0.22, 0.12)
        linge(f, (-2.3, -0.30, 5.55), (-0.45, -0.30, 5.55), "tcs", bras=0)
    valise(f, (-1.98, -3.66, 0), tour=-20)
    malle(f, (-3.6, -3.62, 0), (0.80, 0.40, 0.42), tour=2)
    solide(f, -4.5, 4.5, -3.875, 3.85, 2.92, 0.45, haut=6.2, avance=0.08)
    coiffe(f, toit)
    return f.finir()


def _consigne_tour(d):
    """Trois niveaux : une tour de levage pour les malles, un mur de casiers à gauche, l'échelle roulante du gardien."""
    f = Maison("SM_AEL_OST_Maison_C3", d, 303, style(toits=TOITS["C"], portes=(CANARD,), enduits=("#EFDAB6",)), garde=("toile", "enseignes"), h=9.3)
    mur = f.s.enduits[0]
    toit = Toit(7.24, 8.72, 2.35, 9.3, "brise", x=-1.12, jour=(1.45, 5.0, -3.6), jour_dos=(1.45, 5.0, 3.6))      # il vient mourir dans l'aile
    murs(f, -4.42, 4.42, -3.42, 3.30, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.42):
        socle(f, -4.42, 4.42, 0.80, libre=[(-0.80, 0.80), (1.95, 3.85)])
        porte(f, teinte=CANARD, lampe=-1)
        _guichet(f, -2.85, 2.1, volet=NUIT)
        porte_charge(f, 2.9, 0.02, 1.70, 2.20, teinte=ROUILLE, voussure=0.25)
        porche(f, (-4.27, -1.45, 1.45, 4.27), 2.62, -0.32, monte=0.50, libres=(0, 2))
    if d < 2:
        plafond(f, -4.5, 4.5, -3.90, -3.40, 2.92, solives=0.62)
    murs(f, -4.5, 1.47, -3.42, 3.80, 2.92, 9.3, teinte=mur, haut=0.65, cotes="jg", toit=toit, n=12)
    murs(f, 1.45, 4.5, 0.0, 3.80, 2.92, 10.0, teinte=mur, haut=1.0, cotes="j")
    # Le mur de casiers, coupé par la passerelle du gardien.
    if d < 3:
        dalle(f, -4.5, 1.45, -3.91, -3.42, 3.08, 0.17, biseau=0)
        murs(f, -4.5, 1.45, -3.86, 3.8, 9.18, 9.3, "bois_sombre", cotes="r", toit=toit, n=8, haut=0.8)
    if d < 2:
        f.matiere("bois_sombre")
        f.boite((-4.45, -3.66, 6.10), (0.13, 0.50, 6.30), 0.012, fil="z")
    with f.mur("rue", 3.42):
        etageres(f, -4.45, 1.45, 3.10, 6.00, ("pfpmp", "bpnpt", "ppfjp"), 0.48)
        etageres(f, -4.45, 1.45, 6.30, 9.20, ("fppcp", "pgpfp", "ompop"), 0.48, leger=True)
    if d < 3:
        dalle(f, -4.52, 1.45, -4.38, -3.42, 6.22, 0.12, teinte="#E2CDBE")
        rambarde(f, [(-4.46, -3.95, 6.22), (-4.46, -4.32, 6.22), (1.45, -4.32, 6.22)], 0.92, "croix", 1.45)
    if d < 2:
        f.matiere("laiton", LAITON)
        f.tube([(-4.40, -4.02, 8.92), (1.45, -4.02, 8.92)], 0.032, 6)
        echelle(f, (-0.55, -4.20, 6.24), (-0.55, -4.02, 9.05), 0.46, 9)
        if d == 0:
            f.matiere("laiton", LAITON)
            for x in (-0.78, -0.32):
                f.tour([(0, -0.03), (0.075, -0.03), (0.075, 0.03), (0, 0.03)], 8, (x, -4.02, 8.98), base=kit.FACADE)
    # L'aile de levage : une porte par étage, son propre pignon plus haut que le faîte, et toute la profondeur de la maison.
    luc = Toit(8.70, 3.80, 2.45, 9.85, "cloche", x=2.83, y=-0.04, tour=90, cambre=0.30, loin=((6, 3), (4, 2), (2, 2)))
    murs(f, 1.45, 4.5, -4.02, 3.80, 2.92, 10.0, teinte=CREME, cotes="rd", haut=0.7, toit=luc)
    murs(f, 1.45, 4.5, -4.02, -2.2, 2.92, 10.0, teinte=CREME, cotes="g", haut=0.7, toit=luc)
    if d < 2:
        plafond(f, 1.45, 4.5, -4.02, -3.40, 2.93)
    with f.mur("rue", 4.02, x=2.975):
        pans(f, (-1.445, 1.445), 2.94, 10.05, ".")
        for z in (6.18, 9.42):
            sabliere(f, -1.55, 1.55, z, 0.20, 0.16, -0.02)
        porte_charge(f, 0, 3.20, 1.55, 2.45, teinte=ROUILLE)
        porte_charge(f, 0, 6.42, 1.55, 2.45, teinte=OCRE, ouverte=True)
        if d < 3:
            for z in (3.18, 6.40):
                dalle(f, -0.98, 0.98, -0.36, 0, z, 0.14, teinte="#E2CDBE")
        hublot(f, -0.12, 10.42, 0.48, chaud=True, leger=True)
        with f.sobre():
            applique(f, (-1.12, 0, 5.05), 0.40)
    luc.pignon(f, 4.02, 10.0, CREME, "rue", portee=3.3, n=12)
    luc.pignon(f, 3.80, 10.0, mur, "jardin", portee=3.3, n=8)
    luc.couvrir(f, TOITS["C"], (0.62, 0.60), large=0.18, colliers=1.6, debord=0.60)
    with f.mur("rue", 4.02, x=2.83):
        palan(f, 0, 11.10, 0.38, 3.2)
    if d < 3:                                                  # le filet, à mi-hauteur
        for k, (x, z, r) in enumerate(((2.55, 6.78, 0.30), (3.12, 6.80, 0.27))):
            ballot(f, (x, -4.15, z), r, 0.44, (ECRU, "#C98F72")[k])
    toit.couvrir(f, TOITS["C"], (0.60, 0.58), dos=(0.86, 0.80), faitage=False, large=0.20)
    galerie_bagages(f, -3.9, 0.35, -0.85, 1.25, toit.haut(0, 0) + 0.02, n=4)
    fumee(f, 3.4, 2.5, luc.haut(3.4, 2.5) - 0.2, luc.haut(2.83, 2.5) + 0.7)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            for z in (3.02, 6.12, 9.20):
                if d < 2:
                    sabliere(f, *flanc(cote, -3.4, 3.8), z, 0.22, 0.12)
            fenetre(f, 1.2, 3.9, 0.8, 1.2, petits=(2, 2))
            fenetre(f, 1.2, 7.0, 0.8, 1.2, petits=(2, 2))
            if cote == "gauche":
                hublot(f, 0.2, 10.1, 0.46, loin=False, leger=True)
    arriere(f, 3.30, porte_=-0.4, fenetres=(1.6,), abri=(2.4, 4.2), teinte=CANARD, sous=(4.5, 3.80, 2.92))
    with f.mur("jardin", 3.80):
        with f.sobre():
            hublot(f, -2.83, 10.35, 0.42, leger=True)
            for z in (3.95, 7.05):
                for x in (-2.7, 0, 2.7):
                    fenetre(f, x, z, 0.92, 1.30, petits=(2, 2))
        for z in (3.05, 6.12):
            sabliere(f, -4.5, 4.5, z, 0.22, 0.12)
        linge(f, (0.45, -0.30, 5.55), (2.25, -0.30, 5.55), "stt", bras=0)
        lierre(f, 4.0, 0.4, 4.6, 1.0)
    caisse(f, (1.90, -3.64, 0), (0.46, 0.40, 0.42))
    ballot(f, (4.02, -3.62, 0), 0.20, 0.42, ECRU)
    malle(f, (-3.7, -3.62, 0), (0.80, 0.40, 0.42), tour=2)
    solide(f, -4.5, 4.5, -3.875, 3.85, 2.92, 0.45, haut=9.3, avance=0.35)
    coiffe(f, toit)
    coiffe(f, luc)
    return f.finir()


# ------------------------------------------------------------------------------------------------ D. L'Aiguilleur
def aiguilleur(d, etages=2):
    return (_aiguilleur_tourelle if etages == 2 else _aiguilleur_poste)(d)


def _aiguilleur_tourelle(d):
    """Deux niveaux : une cabine vitrée à l'angle, portée par un cul-de-lampe, et le sémaphore sur le faîte."""
    f = Maison("SM_AEL_OST_Maison_D2", d, 402, style(toits=TOITS["D"], portes=(OCRE,), enduits=("#F8E6CC",)), garde=("feuillage", "enseignes"))
    mur = f.s.enduits[0]
    cx, cy, r = 3.02, -2.76, 1.54
    toit = Toit(9.36, 8.72, 3.3, 6.2, [(0, 1.0), (0.16, 0.84), (0.42, 0.53), (0.68, 0.25), (0.86, 0.09), (1.0, 0.03)], 2.1, jour=(1.45, 5.0, -2.02))
    murs(f, -4.30, 4.30, -3.42, 3.45, 0, 3.0, "crepi", mur, haut=0.9)
    murs(f, -4.36, 4.36, -3.50, 3.50, 2.95, 6.3, teinte=mur, haut=0.58, toit=toit, n=12, cotes="jg" if d < 3 else "rdjg")
    if d < 3:                                                  # les murs montent jusqu'au toit, sauf sous la cabine
        a, b = -3.50 + NU, 4.36 - NU
        with f.repere((0, a, 0)):
            panneau(f, -b, 1.45, 2.95, lambda x: max(6.3, toit.haut(x, a, d) - SOUS[d]), haut=0.58, n=10)
            panneau(f, 1.45, 1.80, 2.95, 6.15, haut=0.7)
            panneau(f, 1.80, b, 2.95, 5.33)
        with f.repere((b, 0, 0), 90):
            panneau(f, a, -2.09, 2.95, 5.33)
            panneau(f, -2.09, -a, 2.95, lambda y: max(6.3, toit.haut(b, y, d) - SOUS[d]), haut=0.58, n=8)
    with f.mur("rue", 3.42):
        socle(f, -4.30, 4.30, 0.95, libre=[(-0.80, 0.80)])
        chaine(f, -4.30, 0.95, 2.9, 1)
        chaine(f, 4.30, 0.95, 2.9, -1)
        porte(f, teinte=OCRE, lampe=-1)
        fenetre(f, -2.65, 1.12, 1.75, 1.30, chaud=True, voussure=0.55, petits=(4, 3), linge="mi")
        fenetre(f, 1.75, 1.16, 0.85, 1.20, chaud=False, voussure=0.55, petits=(2, 3))
        leviers(f, 3.42, 5, -0.24)
    with f.mur("rue", 3.50):
        sabliere(f, -4.42, 4.42, 3.04, 0.26, 0.20, -0.03)
        pans(f, (-4.27, -3.55, -1.75, -0.92, 0.92), 3.15, 6.24, "dagg", sablieres=(False, False), allege=0.90)
        fenetre(f, -2.65, 4.12, 1.25, 1.45, chaud=True, voussure=0.35, petits=(3, 3), linge="deux")
        fenetre(f, 0.0, 3.40, 1.25, 2.10, chaud=True, voussure=0.35, petits=(3, 4), appui=False)
        balcon(f, 0, 3.34, 2.7, 0.72, motif="croix", consoles=2)
        for x in (-4.24, -1.72, 1.10):                         # les grands bras qui portent l'avant-toit
            aisselier(f, x, 6.12, 0.78, 1.25, pied=False)
    # La cabine, son cul-de-lampe et la petite terrasse qui la contourne.
    if d < 3:
        cul_de_lampe(f, cx, cy, 2.72, 5.30, r, teinte="#E9D3B4")
        toit.joues(f, mur, 6.2, plan=[(1.45, -4.24), (2.46, -4.24), (1.66, -3.32), (1.66, -2.02), (1.45, -2.02)])
    pans_ = 8 if d < 3 else 6
    cabine(f, cx, cy, 5.30, 8.05, r, pans_, appui=0.86, corps=NUIT, eteintes=(6,), petits=(2, 3))
    cone(f, (cx, cy, 8.02), 1.74, 2.45, TOITS["D"], (0.46, 0.45), cotes=pans_, loin=((8, 2), (8, 1), (6, 1)), tour0=-math.pi / 2 - math.pi / pans_, evase=1.15, bosse=1.35)
    if d < 2:
        f.matiere("laiton", LAITON)
        q = [(cx + 1.64 * math.cos(a), cy + 1.64 * math.sin(a), 6.20) for a in -math.pi / 2 - math.pi / 8 + np.arange(9) * TAU / 8]
        f.tube(q, 0.028, 5, bouts=False)
    toit.couvrir(f, TOITS["D"], (0.57, 0.56), dos=(0.74, 0.70))
    # Sur le faîte : le mât, ses deux bras, l'échelle.
    zf = toit.haut(-1.5, 0)
    semaphore(f, (-1.5, -0.05, zf - 0.25), 3.5, l=1.35)
    lucarne = Toit(2.7, 1.85, 0.85, 7.40, "berceau", x=-2.65, y=-2.70, tour=90)
    if d < 3:
        murs(f, -3.36, -1.94, -3.72, -1.8, 6.46, 7.5, teinte=mur, cotes="rdg", toit=lucarne)
        with f.mur("rue", 3.72, x=-2.65):
            fenetre(f, 0, 6.70, 0.85, 0.98, chaud=True, voussure=1.0, petits=(2, 3))
        lucarne.pignon(f, 3.72, 7.50, mur, "rue", portee=1.42, n=6)
        lucarne.couvrir(f, TOITS["D"], (0.44, 0.42), epis=False, large=0.13, colliers=0.9)
    souche(f, (0.6, 1.9, toit.haut(0.6, 1.9) - 0.4), 2.2, 0.75)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.36):
            if d < 2:
                sabliere(f, -3.5, 3.5, 3.04, 0.24, 0.12)
            fenetre(f, 0.9, 3.95, 0.8, 1.2, petits=(2, 2), loin=False)
    arriere(f, 3.45, porte_=1.9, fenetres=(-0.3,), abri=(-4.1, -1.6), teinte=NUIT, prof=0.42, sous=(4.36, 3.50, 2.95))
    with f.mur("jardin", 3.50):
        pans(f, (-4.27, -2.2, 0, 2.2, 4.27), 2.94, 6.24, "d..g")
        for x in (-1.1, 1.1):
            fenetre(f, x, 4.0, 0.95, 1.30, petits=(2, 2))
        linge(f, (2.3, -0.42, 5.5), (4.15, -0.42, 5.5), "tsc", bras=0)
    if d == 0:                                                 # les tringles qui montent à la cabine
        f.matiere("laiton", LAITON)
        for x in (3.22, 3.42, 3.62):
            f.tube([(x, -3.58, 0.36), (x, -3.58, 2.3), (3.02 + (x - 3.42) * 0.6, -3.02, 2.80)], 0.012, 3, bouts=False)
    plante(f, (-1.55, -3.66, 0), dessin="fleur_jaune")
    chaise(f, (-3.85, -3.64, 0), 195)
    cage(f, (-3.55, -4.05, 6.33), chaine=0.68)
    solide(f, -4.5, 4.5, -3.875, 3.875, 2.92, 0.45, haut=6.2)
    f.volume_convexe([(cx + q * math.cos(a), cy + q * math.sin(a), z) for z, q in ((3.6, 0.9), (5.30, 1.57), (8.0, 1.75), (10.3, 0.1)) for a in np.arange(8) * TAU / 8 + TAU / 16])
    coiffe(f, toit)
    return f.finir()


def _aiguilleur_poste(d):
    """Trois niveaux : le dernier est un vrai poste d'aiguillage, vitré d'un bout à l'autre, les leviers en ombre chinoise ; dessus, la vigie."""
    f = Maison("SM_AEL_OST_Maison_D3", d, 403, style(toits=TOITS["D"], portes=(LIE,), enduits=("#F4DCC0",)), garde=("feuillage", "enseignes"), h=9.3)
    mur = f.s.enduits[0]
    toit = Toit(9.36, 8.72, 2.15, 9.3, [(0, 1.0), (0.20, 0.85), (0.46, 0.58), (0.72, 0.30), (0.88, 0.12), (1.0, 0.03)], 2.3)
    murs(f, -4.42, 4.42, -3.40, 3.30, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.40):
        socle(f, -4.42, 4.42, 0.70, libre=[(-0.80, 0.80)])
        porte(f, teinte=LIE, lampe=1)
        fenetre(f, 2.85, 0.95, 1.80, 1.40, chaud=True, voussure=0.3, petits=(4, 3), linge="mi")
        fenetre(f, -3.45, 1.00, 0.80, 1.35, chaud=False, voussure=0.3, petits=(2, 3))
        horaires(f, -2.15, 1.05, 1.0, 1.15)
        porche(f, (-4.27, -1.45, 1.45, 4.27), 2.62, -0.34, monte=0.70)
    if d < 2:
        plafond(f, -4.5, 4.5, -3.86, -3.38, 2.90, solives=0.6)
    murs(f, -4.5, 4.5, -3.84, 3.80, 2.90, 6.05, teinte=mur, haut=0.62)
    with f.mur("rue", 3.84):
        pans(f, (-4.41, -3.62, -1.86, -0.95, 0.95, 1.86, 3.62, 4.41), 2.92, 6.02, "gaxaxad", allege=1.08)
        for x, l in ((-2.74, 1.25), (0, 1.35), (2.74, 1.25)):
            fenetre(f, x, 4.12, l, 1.45, chaud=x <= 0, voussure=0.0, petits=(3, 3), bac=x != 0, linge="deux" if x < 0 else None, saillie=0.115)
    # Le poste : une seule bande de verre, qui tourne les deux angles.
    z0, za, zb, z1 = 6.05, 7.05, 8.85, 9.35
    murs(f, -4.5, 4.5, -3.95, 3.80, z0, z1, teinte=NUIT, haut=0.75, cotes="rdg")
    murs(f, -4.5, 4.5, -3.95, 3.80, z0, z1, teinte=mur, haut=0.75, cotes="j")
    for cote, dist, x0, x1, n in (("rue", 3.95, -4.42, 4.42, 7), ("droite", 4.5, -3.87, -0.55, 3), ("gauche", 4.5, 0.55, 3.87, 3)):
        with f.mur(cote, dist):
            w = (x1 - x0) / n
            for k in range(n):
                x = x0 + w * (k + 0.5)
                if d < 2:
                    _carreaux(f, x, za, w - 0.10, zb - za, 2, 3, chaud=(cote, k) not in (("rue", 5), ("droite", 2)))
                elif d == 2 or (cote == "rue" and k % 2 == 0):
                    vitre(f, x, za, w - 0.14, zb - za, -0.02, True)
            if d < 2:
                f.matiere("bois_sombre")
                for zz, h, e in ((za - 0.05, 0.13, 0.16), (zb + 0.07, 0.16, 0.14), (z0 + 0.16, 0.12, 0.10)):
                    f.boite(((x0 + x1) / 2, -0.04, zz), (x1 - x0 + 0.16, e, h), 0.012, sans=("+y",))
                for k in range(n + 1):
                    f.boite((x0 + w * k, -0.035, (z0 + z1) / 2), (0.12, 0.12, z1 - z0), 0.010 if d == 0 else 0, fil="z", sans=("+y", "+z", "-z"))
            if cote == "rue" and d == 0:                       # les leviers et le chapeau du guetteur, derrière le verre
                f.matiere("bois_sombre", "#4A3A34")
                for k in range(9):
                    a, b = -3.95 + 0.36 * k, 0.12 if k in (2, 5, 6) else -0.05
                    f.polygone([(a - 0.022, -0.020, za), (a + 0.022, -0.020, za), (a + b + 0.018, -0.020, za + 0.82), (a + b - 0.018, -0.020, za + 0.82)])
                    f.polygone([(a + b + 0.045 * math.cos(t), -0.021, za + 0.85 + 0.06 * math.sin(t)) for t in np.arange(6) * TAU / 6])
                f.polygone([(1.62, -0.020, za), (2.16, -0.020, za), (2.08, -0.020, za + 0.50), (1.70, -0.020, za + 0.50)])
                f.polygone([(1.89 + 0.14 * math.cos(t), -0.021, za + 0.64 + 0.16 * math.sin(t)) for t in np.arange(8) * TAU / 8])
                f.polygone([(1.66, -0.022, za + 0.72), (2.12, -0.022, za + 0.72), (2.00, -0.022, za + 0.80), (1.98, -0.022, za + 0.92), (1.80, -0.022, za + 0.92), (1.78, -0.022, za + 0.80)])
    if d < 3:
        dalle(f, -4.62, 4.62, -4.40, -3.90, 6.14, 0.14, teinte="#E2CDBE")
        rambarde(f, [(-4.56, -3.95, 6.14), (-4.56, -4.34, 6.14), (4.56, -4.34, 6.14), (4.56, -3.95, 6.14)], 0.72, "croix", 2.3)
    with f.mur("rue", 3.84):
        for x in (-4.30, -1.40, 1.40, 4.30):
            aisselier(f, x, 6.00, 0.50, 0.85, pied=False)
    toit.couvrir(f, TOITS["D"], (0.58, 0.55), dos=(0.76, 0.70))
    # La vigie, et le mât des signaux à l'autre bout.
    cx, cy, r = -2.55, -2.05, 1.18
    zt = toit.haut(cx, cy - r) - 0.1
    pans_ = 8 if d < 3 else 6
    cabine(f, cx, cy, zt, 12.35, r, pans_, appui=11.05 - zt, corps=LIE, petits=(2, 2), eteintes=(1,))
    cone(f, (cx, cy, 12.32), 1.50, 1.75, TOITS["D"], (0.40, 0.38), cotes=pans_, loin=((8, 2), (8, 1), (6, 1)), tour0=-math.pi / 2 - math.pi / pans_, evase=1.15, bosse=1.35)
    semaphore(f, (2.35, -0.05, toit.haut(2.35, 0) - 0.25), 3.6, ((0.88, 35, OCRE), (0.60, 0, GARANCE)), 1.35, cote=-1)
    souche(f, (0.2, 1.9, toit.haut(0.2, 1.9) - 0.4), 1.8, 0.75)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 4.5), f.sobre():
            for z in (3.02, 6.10):
                sabliere(f, *flanc(cote, -3.7, 3.8), z, 0.22, 0.12)
            fenetre(f, 0.4, 3.95, 0.8, 1.2, petits=(2, 2))
    arriere(f, 3.30, porte_=-1.9, fenetres=(0.4,), abri=(1.6, 4.2), teinte=OCRE, sous=(4.5, 3.80, 2.90))
    with f.mur("jardin", 3.80):
        with f.sobre():
            pans(f, (-4.41, -2.3, 0, 2.3, 4.41), 2.94, 6.02, "d..g")
            for z in (4.0, 7.05):
                for x in (-1.15, 1.15):
                    fenetre(f, x, z, 0.95, 1.30, petits=(2, 2))
        linge(f, (2.5, -0.30, 5.4), (4.3, -0.30, 5.4), "sct", bras=0)
    banc(f, (-2.6, -3.62, 0), 1.35)
    valise(f, (-2.2, -3.64, 0.475), tour=10)
    plante(f, (1.98, -3.64, 0), dessin="fleur_blanche")
    seau(f, (3.75, -3.64, 0))
    solide(f, -4.5, 4.5, -3.875, 3.85, 2.90, 0.47, haut=9.3, avance=0.05)
    coiffe(f, toit)
    return f.finir()


# ------------------------------------------------------------------------------------------------ E. La Coque
COQUE = [(0, 1.0), (0.10, 0.955), (0.32, 0.76), (0.56, 0.49), (0.76, 0.24), (0.90, 0.10), (1.0, 0.07)]      # le flanc d'une barque, plat-bord évasé


def coque(d, etages=2):
    return (_coque_deux_ponts if etages == 2 else _coque_trois_ponts)(d)


def _bordage(f, x0, x1, z0, z1, y=0.0, teinte="#E2CDBE", h=0.30, toit=None):
    """Un bordé à clins : des planches qui se recouvrent, comme sur une coque. `toit` : elles s'arrêtent sous cette ligne."""
    if f.detail >= 2 or (f.detail and toit):
        f.matiere("bois_sombre", teinte)
        panneau(f, x0, x1, z0, (lambda x: toit(x) - 0.02) if toit else z1, y - 0.03, n=16)
        return
    if toit is None:                                          # une cornière à chaque bout : l'arête du mur ne se voit pas
        f.matiere("bois_sombre", f.s.bois[0])
        for s, x in ((-1, x0), (1, x1)):
            f.boite((x + s * 0.02, y - 0.03, (z0 + z1) / 2), (0.10, 0.10, z1 - z0), fil="z", sans=("+y", "+z", "-z"))
    n = max(1, round((z1 - z0) / (h if f.detail == 0 else 3 * h)))
    libres = np.linspace(x0, x1, 61)
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        h0, h1 = x0, x1
        if toit is not None:                                   # la planche court d'un versant à l'autre, taillée à leur pente
            en_bas, en_haut = ([x for x in libres if toit(x) - 0.05 > z] for z in (a, b))
            if len(en_bas) < 2:
                break
            x0, x1 = en_bas[0], en_bas[-1]
            h0, h1 = (en_haut[0], en_haut[-1]) if len(en_haut) > 1 else ((x0 + x1) / 2 - 0.05, (x0 + x1) / 2 + 0.05)
            b = b if len(en_haut) > 1 else min(b, min(toit(h0), toit(h1)) - 0.05)
        f.matiere("bois_sombre", lineaire(teinte) * f.alea.uniform(0.86, 1.10))
        f.polygone([(x0, y - 0.055, a), (x1, y - 0.055, a), (h1, y - 0.012, b), (h0, y - 0.012, b)])
        f.matiere("bois_sombre", teinte, ombre=0.5)
        f.polygone([(x0, y - 0.012, a), (x1, y - 0.012, a), (x1, y - 0.055, a), (x0, y - 0.055, a)])


def _coque_deux_ponts(d):
    """Deux niveaux : une coque renversée sur l'étage, une autre, plus basse, qui en fait le tour. Les fanaux pendent aux proues."""
    f = Maison("SM_AEL_OST_Maison_E2", d, 502, style(toits=TOITS["E"], portes=(CANARD,), enduits=("#F9EBD4",)), garde=("feuillage", "toile"))
    mur, t = f.s.enduits[0], TOITS["E"]
    toit = Toit(9.30, 8.66, 2.95, 5.80, COQUE, fuseau=0.45, cambre=0.95, retrousse=0.55, avant=0.95)
    bords = (-4.68, 4.68, -4.31, 3.30), (-3.86, 3.86, -3.02, 3.02), 2.82, 3.72
    g, dr = (sous_jupe(f, *bords, c, 0.14) for c in "gd")
    murs(f, -4.42, 4.42, -3.40, 3.30, 0, 3.10, teinte=mur, haut=0.5, cotes="rdg", sommets={"g": g, "d": dr, "r": lambda x, y: min(3.28, g(x, y), dr(x, y))})
    f.matiere("crepi", mur)
    with f.mur("jardin", 3.30 - NU):                           # au jardin, le mur monte jusque sous le pont, et s'efface derrière l'avant-toit
        panneau(f, -4.414, 4.414, 0, lambda x: min(3.47, 3.68 - 0.90 * max(0.0, (abs(x) - 3.86) / 0.82) ** 0.72), haut=0.5, n=14)
    with f.mur("rue", 3.40):
        socle(f, -4.42, 4.42, 0.62, libre=[(-0.80, 0.80)])
        porte(f, teinte=CANARD, lampe=1)
        for x in (-2.72, 2.72):
            fenetre(f, x, 0.95, 2.10, 1.30, chaud=True, voussure=0.18, petits=(5, 3), linge="mi" if x < 0 else None)
        porche(f, (-4.27, -1.32, 1.32, 4.27), 2.42, -0.34, l=0.20, monte=0.0, arcs=False, poutre=0.20)
        for x in (-4.27, -1.32, 1.32, 4.27):
            if d < 2:
                aisselier(f, x, 2.66, 0.62, 0.62, l=0.13, pied=False)
    jupe(f, *bords, t, cotes="rdg", retrousse=0.14)
    # Le pont haut, en retrait, bordé à clins jusqu'à l'appui.
    murs(f, -3.86, 3.86, -3.02, 3.02, 3.0, 6.0, teinte=mur, haut=0.5, cotes="rj", toit=toit, n=14)
    for cote in ("droite", "gauche"):
        with f.mur(cote, 3.86):
            f.matiere("bois_sombre", "#D9BFAE")
            panneau(f, -3.02, 3.02, 3.0, 3.72)
            _bordage(f, -3.02, 3.02, 3.70, 9.2, teinte="#D9BFAE", h=0.42, toit=lambda x: toit.haut(3.86, x, d))
            if d < 2:
                f.matiere("bois_sombre")
                for x in (-2.97, 2.97):
                    f.boite((x, -0.01, 5.05), (0.17, 0.15, 2.9), 0.012 if d == 0 else 0, fil="z", sans=("-z", "+z"))
    with f.mur("rue", 3.02):
        _bordage(f, -3.80, 3.80, 3.62, 4.32, teinte="#D9BFAE")
        xs = (-3.77, -2.30, -0.78, 0.78, 2.30, 3.77)
        pans(f, xs, 4.28, 6.22, ".....", section=0.16)
        for k, x in enumerate((-3.03, -1.54, 0.0, 1.54, 3.03)):
            fenetre(f, x, 4.52, 1.10, 1.28, chaud=k != 3, voussure=0.0, petits=(3, 2) if k != 2 else (4, 2), appui=False, linge=("mi", "deux", None, None, "mi")[k], cadre=0.07)
        for x in xs:                                           # leur bout reste sous les planches de l'avant-toit
            av = 4.35 * (1 - 0.45 * abs(x / 4.65) ** 3) - 3.14
            aisselier(f, x, min(6.14, toit.haut(x, -3.02 - av, d) - 0.12), av, 0.95, l=0.14, pied=False)
    toit.couvrir(f, t, (0.56, 0.52), faitage=False, large=0.26, chevrons=0.72, debord=0.55, dos=(0.70, 0.62))
    quille(f, toit, 0.95)
    for cote, s in (("droite", 1), ("gauche", -1)):
        with f.mur(cote, 3.86):
            hublot(f, 0, 6.95, 0.62, chaud=True, leger=True, y=-0.06)
            with f.sobre():
                sabliere(f, -2.95, 2.95, 5.98, 0.22, 0.12)
                fenetre(f, s * 0.9, 4.45, 0.9, 1.15, petits=(2, 2), y=-0.06)
    arriere(f, 3.30, porte_=1.9, fenetres=(-0.4,), abri=(-4.2, -1.4), teinte=ROUILLE)
    with f.mur("jardin", 3.02):
        with f.sobre():
            for x in (-2.3, 0, 2.3):
                fenetre(f, x, 4.45, 0.95, 1.20, petits=(2, 2))
        linge(f, (0.6, -0.75, 5.35), (3.0, -0.75, 5.35), "tcst", bras=0)
    if d < 3:
        dalle(f, -4.42, 4.42, 2.95, 3.80, 3.58, 0.12, teinte="#E2CDBE")
    fumee(f, 1.9, 1.7, toit.haut(1.9, 1.7) - 0.2, toit.haut(0, 0) + 0.7)
    banc(f, (2.72, -3.64, 0), 1.4)
    balai(f, (-1.55, -3.46, 0))
    plante(f, (-3.70, -3.64, 0), dessin="fougere")
    panier(f, (3.05, -3.64, 0.475), 0.20)
    cage(f, (-3.75, -3.62, 2.72), chaine=0.18)
    solide(f, -4.5, 4.5, -3.875, 3.4, 2.80, 0.47, haut=3.7, avance=0.3)
    f.volume((0, 0, 4.9), (7.8, 6.1, 2.6))
    coiffe(f, toit)
    return f.finir()


def _pavois(f, points, h=0.98, teinte=CANARD):
    """Le pavois d'un pont : un bordé plein, peint, son plat-bord de bois, et quelques jours ronds."""
    for a, b in zip(points[:-1], points[1:]):
        a, b = np.array(a, float), np.array(b, float)
        lo = float(np.linalg.norm(b - a))
        # Dehors est à droite du sens de marche inverse : on parcourt le bord dans le sens des aiguilles, vu du ciel.
        with f.repere((a + b) / 2, math.degrees(math.atan2(a[1] - b[1], a[0] - b[0]))):
            f.matiere("crepi", teinte)
            f.boite((0, 0, h / 2), (lo, 0.09, h), sans=("-z", "+z") if f.detail < 2 else ("-z",))
            if f.detail >= 2:
                continue
            f.matiere("bois_sombre", "#FFFFFF")
            f.boite((0, 0, h + 0.03), (lo + 0.10, 0.17, 0.08), 0.015, fil="x")
            f.boite((0, -0.05, h * 0.36), (lo, 0.03, 0.07), sans=("+y",))
            if f.detail == 0:
                n = max(1, round(lo / 1.05))
                for k in range(n):
                    rond = [(0.13 * math.cos(t), 0.13 * math.sin(t)) for t in np.arange(9) * TAU / 9]
                    f.matiere("laiton", LAITON)
                    f.prisme(rond, 0, 0.06, 0, trous=[[(0.7 * x, 0.7 * y) for x, y in rond]], base=kit.FACADE, centre=(lo * ((k + 0.5) / n - 0.5), -0.045, h * 0.70), sans=("bas",))
                    f.matiere("bois_sombre", "#3A302C")
                    f.prisme([(0.72 * x, 0.72 * y) for x, y in rond], 0, 0.01, 0, base=kit.FACADE, centre=(lo * ((k + 0.5) / n - 0.5), -0.045, h * 0.70), sans=("bas", "cotes"))


def _coque_trois_ponts(d):
    """Trois niveaux décalés, chacun sous sa coque ; la dernière tourne sa proue vers la rue."""
    f = Maison("SM_AEL_OST_Maison_E3", d, 503, style(toits=TOITS["E"], portes=(GARANCE,), enduits=("#F1DDBD",)), garde=("feuillage", "toile"), h=9.3)
    mur, t = f.s.enduits[0], TOITS["E"]
    toit = Toit(8.55, 7.8, 3.3, 8.75, COQUE, fuseau=0.52, cambre=1.20, retrousse=0.60, tour=90, x=0.85, y=0.0, avant=1.45)
    bords = (-4.68, 4.68, -4.31, 3.30), (-4.30, 3.10, -3.30, 3.25), 2.78, 3.52
    pan = sous_jupe(f, *bords, "d", 0.14)
    murs(f, -4.42, 4.42, -3.40, 3.30, 0, 3.0, teinte=mur, haut=0.5, sommets={"d": pan, "r": lambda x, y: min(3.32, pan(x, y))})
    with f.mur("rue", 3.40):
        socle(f, -4.42, 4.42, 0.85, libre=[(-0.80, 0.80)])
        porte(f, teinte=GARANCE, lampe=-1)
        fenetre(f, -2.85, 1.05, 1.60, 1.35, chaud=True, voussure=0.8, petits=(4, 3))
        fenetre(f, 2.45, 1.05, 1.00, 1.35, chaud=False, voussure=0.8, petits=(2, 3), linge="deux")
        for x in (-4.2, -1.35, 1.35, 4.2):
            aisselier(f, x, 2.86, 0.78 if abs(x) > 5 else 0.46, 1.1)
    jupe(f, *bords, t, cotes="rdg", chevrons=0.7, retrousse=0.14)
    # Le deuxième pont, poussé vers la gauche.
    murs(f, -4.30, 3.10, -3.30, 3.30, 3.0, 6.42, teinte=mur, haut=0.5)
    with f.mur("rue", 3.30, x=-0.60):
        _bordage(f, -3.64, 3.64, 3.42, 4.18, teinte="#D9BFAE")
        xs = (-3.61, -2.05, -0.62, 0.90, 2.25, 3.61)
        pans(f, xs, 4.14, 6.20, "d...g", section=0.16)
        for k, (x, l) in enumerate(((-1.34, 1.05), (0.14, 1.12), (1.58, 0.98))):
            fenetre(f, x, 4.38, l, 1.40, chaud=k != 2, voussure=0.0, petits=(3, 3), appui=False, cadre=0.07, linge=("mi", None, "store")[k])
    if d < 3:                                                  # la terrasse gagnée sur le pont du dessous
        dalle(f, 3.05, 4.55, -3.30, 2.9, 3.56, 0.12, teinte="#E2CDBE")
        rambarde(f, [(3.20, -3.26, 3.56), (4.50, -3.26, 3.56), (4.50, 2.8, 3.56)], 0.9, "barreaux", 1.6)
    plante(f, (3.95, -2.7, 3.56), 0.28, 0.42, "erable_a", ARDOISE, 1.35)
    # À gauche, le pont découvert et son pavois ; à droite, un court avant-toit.
    if d < 3:
        dalle(f, -4.40, 3.90, -3.85, 3.36, 6.52, 0.14, teinte="#E2CDBE")
        plafond(f, -4.40, 3.90, -3.85, -3.30, 6.38, solives=0.62)
        plafond(f, 3.10, 3.90, -3.30, 3.36, 6.38)
        _pavois(f, [(-2.10, -3.78, 6.52), (-4.32, -3.78, 6.52), (-4.32, 3.28, 6.52), (-2.10, 3.28, 6.52)])
        for x in (-4.0, -1.35, 1.35, 2.9):
            with f.mur("rue", 3.30):
                aisselier(f, x, 6.38, 0.50, 0.80, l=0.14, pied=False)
    velum(f, -4.25, -2.2, -2.6, 1.6, 8.55, 8.75, poteaux=((-4.25, -2.6), (-4.25, 1.6)), base=6.52, n=6)
    chaise(f, (-3.3, -0.6, 6.52), 70)
    linge(f, (-4.25, 1.6, 8.2), (-2.04, 2.7, 8.3), "tst")
    jupe(f, (2.2, 4.70, -3.95, 3.30), (2.2, 3.75, -3.0, 3.0), 6.15, 7.0, t, cotes="d", chevrons=0.7)
    # Le troisième, poussé vers la droite, sous la grande coque dont la proue regarde la rue.
    murs(f, -2.05, 3.75, -3.0, 3.0, 6.4, 9.0, teinte=mur, haut=0.5, cotes="dg", toit=toit)
    with f.mur("rue", 3.0, x=0.85):
        f.matiere("crepi", mur)
        panneau(f, -2.9, 2.9, 6.5, 9.3, haut=0.6)
        f.matiere("bois_sombre", "#B79C8A")                    # le fond, là où les clins s'arrêtent sous la rive
        panneau(f, -2.90, 2.90, 9.30, lambda x: max(9.31, toit.haut(0.85 + x, -3.0, d) - SOUS[d]), n=14)
        _bordage(f, -2.90, 2.90, 9.25, 12.6, teinte="#D9BFAE", h=0.36, toit=lambda x: toit.haut(0.85 + x, -3.0, d))
        _bordage(f, -2.86, 2.86, 6.56, 7.52, teinte="#D9BFAE")
        pans(f, (-2.80, -1.55, 1.55, 2.80), 7.48, 9.35, "d.g", section=0.16)
        fenetre(f, -0.78, 7.70, 1.30, 1.42, chaud=True, voussure=0.0, petits=(3, 3), appui=False, cadre=0.07, linge="deux")
        fenetre(f, 0.78, 7.70, 1.30, 1.42, chaud=True, voussure=0.0, petits=(3, 3), appui=False, cadre=0.07)
        hublot(f, 0.0, 10.10, 0.46, chaud=True, leger=True, y=-0.05)
        for x in (-2.78, 2.78):
            aisselier(f, x, 9.15, 0.85, 0.95, l=0.14, pied=False)
    f.matiere("crepi", mur)
    with f.mur("jardin", 3.0, x=-0.85):
        panneau(f, -2.9, 2.9, 6.4, lambda x: max(8.8, toit.haut(0.85 - x, 3.0, d) - SOUS[d]), haut=0.6, n=16)
        with f.sobre():
            for x in (-1.4, 1.4):
                fenetre(f, x, 7.55, 0.95, 1.25, petits=(2, 2))
    toit.couvrir(f, t, (0.56, 0.52), faitage=False, large=0.26, chevrons=0.75, debord=0.55, dos=(0.66, 0.60))
    quille(f, toit, 1.05, fanal=True)
    with f.mur("droite", 3.75), f.sobre():
        fenetre(f, 0.4, 7.55, 0.9, 1.15, petits=(2, 2))
    with f.mur("droite", 3.10), f.sobre():
        fenetre(f, 0.9, 4.2, 0.95, 1.50, petits=(2, 2))
    with f.mur("gauche", 4.30), f.sobre():
        sabliere(f, -3.2, 3.2, 6.05, 0.22, 0.12)
        fenetre(f, -0.9, 4.2, 0.9, 1.20, petits=(2, 2))
    with f.mur("gauche", 2.05), f.sobre():
        fenetre(f, 0.4, 7.55, 0.9, 1.15, petits=(2, 2))
    arriere(f, 3.30, porte_=-1.9, fenetres=(0.4,), abri=(1.6, 4.2), teinte=CANARD)
    with f.mur("jardin", 3.30), f.sobre():
        sabliere(f, -4.4, 4.4, 3.30, 0.22, 0.12)
        for x in (-1.6, 0.6, 2.8):
            fenetre(f, x, 4.2, 0.95, 1.30, petits=(2, 2))
    fumee(f, -1.0, 1.9, toit.haut(-1.0, 1.9) - 0.2, toit.haut(0.85, 0) + 0.5)
    guirlande(f, (3.08, -3.15, 6.3), (4.46, -3.22, 5.6), 4, 0.15)
    if d < 3:
        poteau(f, 4.46, 3.56, 5.72, 0.08, -3.22, biseau=0)
    tonneau(f, (3.6, -3.60, 0), 0.24, 0.66)
    chaise(f, (-1.85, -3.62, 0), 190)
    plante(f, (-3.85, -3.64, 0), dessin="lavande")
    solide(f, -4.5, 4.5, -3.875, 3.4, 2.78, 0.47, haut=3.6, avance=0.2)
    f.volume((-0.6, 0, 5.0), (7.4, 6.7, 3.2))
    f.volume((0.85, 0, 7.9), (5.9, 6.1, 2.8))
    coiffe(f, toit)
    return f.finir()
