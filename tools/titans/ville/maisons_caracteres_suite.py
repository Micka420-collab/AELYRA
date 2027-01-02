"""Les trois derniers caractères des maisons courantes : F. La Côte, G. L'Atelier d'horloger, H. Le Dortoir des caravaniers."""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, unitaire
from .maisons_caracteres import TOITS
from .maisons_outils import *
from .maisons_outils import _lueur
from .maisons_pieces import *


# ------------------------------------------------------------------------------------------------ F. La Côte
def os_du_titan(d, etages=2):
    return (_cotes_en_etreinte if etages == 2 else _cotes_en_ogive)(d)


def _cotes_en_etreinte(d):
    """Deux niveaux : une côte sort du pavé, l'autre du jardin ; elles passent au-dessus du toit et le portent par des tringles."""
    f = Maison("SM_AEL_OST_Maison_F2", d, 602, style(toits=TOITS["F"], portes=(PRUNE,), enduits=("#FBF0DC",)), garde=("corne", "feuillage"))
    mur, t = f.s.enduits[0], TOITS["F"]
    toit = Toit(8.60, 8.50, 2.75, 6.05, [(0, 1.0), (0.22, 0.965), (0.46, 0.84), (0.68, 0.60), (0.84, 0.32), (0.94, 0.12), (1.0, 0.05)], 2.1, 0.55, sourcils=[(0.0, 1.75, 0.60, -1)])
    murs(f, -3.72, 3.72, -3.30, 3.40, 0, 6.1, teinte=mur, haut=0.55, toit=toit, n=12)
    with f.mur("rue", 3.30):
        socle(f, -3.72, 3.72, 0.75, libre=[(-0.80, 0.80)])
        porte(f, teinte=PRUNE, lampe=0)
        for x in (-2.35, 2.35):
            fenetre(f, x, 1.02, 1.45, 1.50, chaud=True, voussure=1.0, petits=(4, 3), linge="mi" if x < 0 else None)
        # Le balcon court d'une côte à l'autre.
        if d < 3:
            dalle(f, -4.0, 4.0, -0.98, 0, 3.22, 0.16, teinte="#E2CDBE")
            solives(f, -3.6, 3.6, 3.06, 0.82, 0.72)
            rambarde(f, [(-3.62, -0.92, 3.22), (3.62, -0.92, 3.22)], 0.92, "vague", 1.81)
        for x in (-3.0, -1.25, 1.25, 3.0):
            aisselier(f, x, 3.04, 0.52, 0.85, l=0.15, pied=False)
        for x, l in ((-2.42, 1.15), (0.0, 1.50), (2.42, 1.15)):
            fenetre(f, x, 3.52, l, 2.0 if x else 2.35, chaud=x <= 0, voussure=1.0, petits=(3, 3) if x else (4, 4), appui=False, linge="deux" if x == 0 else None)
        for s in (-1, 1):
            pans(f, (s * 3.63, s * 1.42) if s < 0 else (1.42, 3.63), 3.24, 6.30, ".", sablieres=(False, False))
    # Deux petites côtes flottantes encadrent la porte et se croisent sous le balcon.
    if d < 2:
        for s in (-1, 1):
            kit.cote(f, f.s, [(s * 1.18, -3.52, -0.05), (s * 1.30, -3.58, 1.2), (s * 1.08, -3.62, 2.25), (s * 0.30, -3.60 - 0.09 * s, 2.92), (-s * 0.28, -3.60 - 0.09 * s, 3.02)], 0.16, 0.06, 13, 1.35, anneaux=False)
    # Les deux grandes côtes : l'une part de la rue, l'autre du jardin.
    a = cote(f, [(-3.88, -3.22, -0.1), (-4.05, -3.28, 1.6), (-4.28, -3.86, 4.2), (-4.24, -3.52, 7.0), (-3.72, -1.9, 9.35), (-3.1, 0.6, 10.35), (-2.65, 2.7, 9.75), (-2.45, 3.85, 8.4)], 0.44, 0.17, (0.17, 0.30, 0.47, 0.66), lisse=27)
    b = cote(f, [(3.88, 3.22, -0.1), (4.05, 3.28, 1.6), (4.28, 3.80, 4.2), (4.24, 3.42, 7.0), (3.75, 1.8, 9.35), (3.2, -0.9, 10.25), (2.80, -2.9, 9.55), (2.62, -3.98, 8.35)], 0.44, 0.17, (0.17, 0.30, 0.47, 0.66), lisse=27)
    toit.couvrir(f, t, (0.54, 0.52), dos=(0.66, 0.62))
    for q in (a, b):
        for k in (0.47, 0.66):
            p = le_long(q, k)
            suspente(f, p, (p[0] * 0.96, p[1], toit.haut(p[0] * 0.96, p[1]) - 0.05))
            if d < 2:
                f.matiere("laiton", LAITON)
                f.tour([(0, -0.02), (0.13, 0), (0.10, 0.07), (0.03, 0.10)], 7, (p[0] * 0.96, p[1], toit.haut(p[0] * 0.96, p[1])))
    if d < 3:
        fanal(f, b[-1] - (0, -0.03, 1.12), 0.86)
        for p, v in ((le_long(a, 0.17), (0.75, -0.66, 0)), (le_long(a, 0.30), (0.75, -0.66, 0))):
            applique(f, p + unitaire(v) * 0.30, 0.44, 0.22, vers=v)
    fumee(f, 1.5, 1.7, toit.haut(1.5, 1.7) - 0.2, toit.haut(0, 0) + 0.8)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 3.72), f.sobre():
            fenetre(f, 0.2, 3.95, 0.9, 1.35, voussure=1.0, petits=(2, 2))
    f.l = 7.6
    arriere(f, 3.40, porte_=1.7, fenetres=(-0.3,), abri=(-3.6, -1.4), teinte=SAUGE, prof=0.45)
    f.l = 9.0
    with f.mur("jardin", 3.40):
        with f.sobre():
            for x in (-2.1, 0, 2.1):
                fenetre(f, x, 3.95, 0.92, 1.35, voussure=1.0, petits=(2, 2))
        sabliere(f, -3.7, 3.7, 3.05, 0.22, 0.12)
        linge(f, (0.25, -0.35, 5.6), (1.95, -0.35, 5.6), "tsc", bras=0)
    plante(f, (-1.62, -3.56, 0), dessin="fleur_blanche")
    banc(f, (2.35, -3.58, 0), 1.25)
    panier(f, (2.0, -3.58, 0.475), 0.20, fruits="#E0B24C")
    plante(f, (3.1, -3.95, 3.22), 0.17, 0.28, "lavande", ROUILLE)
    seau(f, (-3.2, -3.58, 0))
    solide(f, -3.8, 3.8, -3.62, 3.45, 3.10, 0.38, haut=6.2, avance=0.0)
    f.volume((0, -3.80, 3.7), (8.0, 1.0, 1.1))
    for s in (-1, 1):
        f.volume((s * 4.12, s * 3.40, 1.6), (0.76, 0.86, 3.2))
    coiffe(f, toit)
    return f.finir()


def _cotes_en_ogive(d):
    """Trois niveaux : deux paires de côtes se croisent en ogive au-dessus d'un toit en flamme. Une grande lanterne pend à la croisée."""
    f = Maison("SM_AEL_OST_Maison_F3", d, 603, style(toits=TOITS["F"], portes=(ARDOISE,), enduits=("#F7E6D0",)), garde=("corne", "feuillage"), h=9.3)
    mur, t = f.s.enduits[0], TOITS["F"]
    toit = Toit(8.10, 8.30, 3.35, 9.0, [(0, 1.0), (0.10, 0.90), (0.27, 0.73), (0.48, 0.54), (0.70, 0.33), (0.87, 0.13), (1.0, 0.04)], tour=90, y=0.0)
    murs(f, -3.70, 3.70, -3.28, 3.40, 0, 3.0, teinte=mur, haut=0.6)
    with f.mur("rue", 3.28):
        socle(f, -3.70, 3.70, 1.02, libre=[(-0.80, 0.80)])
        porte(f, teinte=ARDOISE, lampe=1)
        for x in (-2.35, 2.45):
            fenetre(f, x, 1.22, 1.25, 1.25, chaud=x < 0, voussure=1.0, petits=(3, 3))
        for x in (-3.45, -1.30, 1.36, 3.45):
            aisselier(f, x, 2.98, 0.34, 0.95, l=0.15)
    murs(f, -3.74, 3.74, -3.55, 3.45, 2.95, 9.3, teinte=mur, haut=0.62, toit=toit)
    toit.pignon(f, 3.55, 9.3, mur, "rue", portee=7.48, n=16)
    toit.pignon(f, 3.45, 9.3, mur, "jardin", portee=7.48, n=12)
    if d < 2:
        plafond(f, -3.74, 3.74, -3.56, -3.26, 2.98)
    with f.mur("rue", 3.55):
        sabliere(f, -3.80, 3.80, 3.08, 0.24, 0.16, -0.03)
        pans(f, (-3.62, -2.90, -1.05, 1.05, 2.90, 3.62), 3.18, 6.10, ".a.a.", sablieres=(False, True), allege=0.95)
        for x in (-1.98, 1.98):
            fenetre(f, x, 4.22, 1.20, 1.42, chaud=x > 0, voussure=1.0, petits=(3, 3), linge="mi")
        fenetre(f, 0, 3.42, 1.40, 2.25, chaud=True, voussure=1.0, petits=(4, 4), appui=False)
        balcon(f, 0, 3.36, 2.3, 0.62, motif="vague", consoles=2, fleurs=True)
        # L'étage haut : une rosace à demi levée, comme un soleil derrière les os.
        sabliere(f, -3.74, 3.74, 6.18, 0.22, 0.18, -0.03)
        for x in (-2.72, 2.72):
            fenetre(f, x, 6.95, 0.95, 1.55, chaud=x < 0, voussure=1.0, petits=(2, 3), bac=x > 0)
        zr = 7.75
        eventail(f, 0, zr, 0.62, 1.42, 10, y=-0.02, a0=0, a1=360) if d < 3 else vitre(f, 0, zr - 0.9, 1.9, 1.9, -0.03, True, 1.0)
        hublot(f, 0, zr, 0.55, chaud=True) if d < 3 else None
        croissant(f, 0, zr, 1.42, 1.74, 0.10, -0.08, y=-0.02, ep=0.13)
        pans(f, (-2.10, 2.10), 6.28, 9.05, ".", sablieres=(False, True)) if d < 2 else None
        hublot(f, 0, 10.35, 0.40, chaud=True, leger=True, loin=False)
    toit.couvrir(f, t, (0.54, 0.52), large=0.22, dos=(0.54, 0.52))
    # Les côtes : la paire de la rue se croise haut, celle du jardin un peu plus bas.
    devant = []
    for s in (-1, 1):
        y = -3.92 - 0.10 * s
        devant.append(cote(f, [(s * 3.90, -3.26, -0.1), (s * 4.06, -3.40, 2.0), (s * 4.28, y, 5.2), (s * 3.90, y, 8.4), (s * 2.55, y, 11.2), (s * 0.55, y + 0.05, 13.35), (-s * 1.05, y + 0.18, 14.35 - 0.25 * s)], 0.42, 0.14, (0.15, 0.35, 0.52), lisse=27))
        if d < 3:
            cote(f, [(s * 3.92, 3.30, -0.1), (s * 4.08, 3.42, 2.0), (s * 4.26, 3.78, 5.2), (s * 3.85, 3.80, 8.2), (s * 2.45, 3.74, 10.8), (s * 0.45, 3.70, 12.75), (-s * 0.95, 3.6, 13.5 + 0.2 * s)], 0.38, 0.13, (0.35,), lisse=20)
    if d < 3:                                                  # la ligature de la croisée et sa lanterne
        c = np.array([0.0, -3.92, 13.62])
        if d < 2:
            f.matiere("bois_sombre", "#C98F62")
            f.boite(c, (0.42, 0.50, 0.34), 0.06)
            f.matiere("laiton", LAITON)
            f.boite(c, (0.46, 0.54, 0.09))
        fanal(f, c - (0, 0.05, 1.55), 1.05)
        suspente(f, c, c - (0, 0.05, 0.45))
        for q in devant:
            p = le_long(q, 0.52)
            suspente(f, p, (p[0] * 0.80, p[1] + 0.2, toit.haut(p[0] * 0.80, -3.6)))
    guirlande(f, le_long(devant[0], 0.42), le_long(devant[1], 0.42), 9, 0.75)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 3.74), f.sobre():
            for z in (3.95, 7.0):
                fenetre(f, 0.2, z, 0.9, 1.35, voussure=1.0, petits=(2, 2))
            sabliere(f, -3.4, 3.4, 6.18, 0.22, 0.12)
    f.l = 7.6
    arriere(f, 3.40, porte_=-1.7, fenetres=(0.3,), abri=(1.4, 3.5), teinte=PRUNE, prof=0.45, sous=(3.74, 3.45, 2.95))
    f.l = 9.0
    with f.mur("jardin", 3.45):
        with f.sobre():
            for z in (3.95, 7.0):
                for x in (-2.0, 0, 2.0):
                    fenetre(f, x, z, 0.92, 1.35, voussure=1.0, petits=(2, 2))
        for z in (3.05, 6.18):
            sabliere(f, -3.7, 3.7, z, 0.22, 0.12)
        linge(f, (-3.4, -0.30, 5.6), (-1.6, -0.30, 5.6), "sct", bras=0)
        lierre(f, 3.2, 0.5, 5.2, 0.9)
    souche(f, (1.9, 1.6, toit.haut(1.9, 1.6) - 0.4), 1.9, 0.75)
    plante(f, (-1.55, -3.58, 0), dessin="fleur_violette")
    chaise(f, (-3.05, -3.56, 0), 170)
    balai(f, (1.32, -3.36, 0))
    tonneau(f, (3.0, -3.55, 0), 0.24, 0.66)
    solide(f, -3.8, 3.8, -3.62, 3.50, 2.95, 0.40, haut=9.2)
    f.volume((0, -3.85, 3.8), (2.3, 0.6, 1.1))
    for s in (-1, 1):
        for y in (-3.42, 3.42):
            f.volume((s * 4.10, y, 1.6), (0.78, 0.82, 3.2))
    coiffe(f, toit)
    return f.finir()


# ------------------------------------------------------------------------------------------------ G. L'Atelier d'horloger
def horloger(d, etages=2):
    return (_horloger_atelier if etages == 2 else _horloger_pendule)(d)


def _vitrine_montres(f, x, z, l, h, y=0.0, n=3):
    """Ce qu'on voit derrière la vitre : une étagère, des cadrans, des clés pendues, en découpe devant la lumière."""
    if f.detail:
        return
    f.matiere("bois_sombre", "#5A4436")
    f.polygone([(x - l / 2, y, z + h * 0.40), (x + l / 2, y, z + h * 0.40), (x + l / 2, y, z + h * 0.45), (x - l / 2, y, z + h * 0.45)])
    for k in range(n):
        cx, r = x + l * ((k + 0.5) / n - 0.5), l / n * (0.30 + 0.09 * (k % 2))
        f.matiere("bois_sombre", "#5A4436")
        f.polygone([(cx - r * 0.75, y - 0.004, z), (cx + r * 0.75, y - 0.004, z), (cx + r * 0.6, y - 0.004, z + h * 0.20), (cx - r * 0.6, y - 0.004, z + h * 0.20)])
        u0, v0, u1, v1 = kit.case("cadran")
        a = np.arange(10) * TAU / 10
        f.matiere("enseignes")
        f.polygone(np.stack([cx + r * np.cos(a), np.full(10, y - 0.010), z + h * 0.45 + r * 1.02 + r * np.sin(a)], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(a), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(a)], 1))


def _horloger_atelier(d):
    """Deux niveaux : deux vitrines en avancée, un train d'engrenages sur la façade, une verrière dans le toit et la coupole de l'armillaire."""
    f = Maison("SM_AEL_OST_Maison_G2", d, 702, style(toits=TOITS["G"], portes=(LIE,), enduits=("#F8E7CB",), toiles=("#4A5578", "#F1E8D6")), garde=("toile", "enseignes"))
    mur, t = f.s.enduits[0], TOITS["G"]
    toit = Toit(9.45, 8.62, 3.0, 6.2, "brise", vitrage=(0.10, 0.52, 0.42, 0.90))
    murs(f, -4.40, 4.40, -3.38, 3.40, 0, 6.2, teinte=mur, haut=0.6, toit=toit, n=12)
    with f.mur("rue", 3.38):
        socle(f, -4.40, 4.40, 0.35, 0.06, libre=[(-0.80, 0.80)], pierres=0)
        porte(f, teinte=LIE, lampe=-1)
        for x in (-2.72, 2.72):
            oriel(f, x, 0.10, 2.52, 2.65, 0.44, corps=CANARD, chaud=True, console=False, petits=(5, 3), appui=0.72)
            _vitrine_montres(f, x, 0.86, 1.70, 1.40, -0.466)
            kit.auvent(f, f.s, x, 3.42, 2.85, 0.98, 0.44, rayures=8)
        sabliere(f, -4.46, 4.46, 3.56, 0.22, 0.16, -0.02)
        # Le train d'engrenages, de la grande roue à l'horloge.
        chaine(f, -4.40, 3.68, 6.1, 1, teinte="#FFFFFF", l=(0.55, 0.36))
        chaine(f, 4.40, 3.68, 6.1, -1, teinte="#FFFFFF", l=(0.55, 0.36))
        horloge(f, (0, -0.05, 5.0), 0.86, heure=4.35, dessin="cadran_ronde")
        engrenage(f, -1.72, 4.72, 0.72, 18, tour=4, ep=0.075)
        engrenage(f, -1.24, 5.72, 0.42, 11, tour=2, ep=0.05)
        engrenage(f, 1.62, 5.42, 0.62, 16, tour=0)
        engrenage(f, 1.42, 4.36, 0.46, 12, tour=10, ep=0.05)
        engrenage(f, 2.26, 4.62, 0.40, 10, tour=8)
        for x in (-3.22, 3.32):
            fenetre(f, x, 4.05, 0.95, 1.50, chaud=x < 0, voussure=0.7, petits=(2, 3), linge="deux" if x < 0 else None)
    # Le toit : la verrière de l'atelier à gauche, la coupole à droite.
    toit.couvrir(f, t, (0.54, 0.54), dos=(0.70, 0.66), large=0.20)
    verriere(f, toit, 0.10, 0.52, 0.42, 0.90, 7, 4, 0.10)
    cx, cy = 2.35, -0.55
    zc = toit.haut(cx, cy)
    if d == 3:
        f.matiere("verre_chaud", "#FFF0DA")
        tour_a_pans(f, (cx, cy, zc), [(1.18, -0.6), (1.18, 1.0), (0.74, 1.8), (0, 2.1)], 5)
        f.matiere("crepi", COULEUR["laiton"] / COULEUR["crepi"])
        f.boite((cx, cy, zc + 2.58), (0.6, 0.6, 1.36), sans=("-z",))
    else:
        tour_a_pans(f.matiere("crepi", CREME), (cx, cy, 0), [(1.18, zc - 0.9), (1.18, zc + 0.55)], 8)
        cabine(f, cx, cy, zc - 0.5, zc + 0.95, 1.20, appui=0.78, linteau=0.14, corps=LIE, petits=(1, 1))
        f.matiere("verre_chaud", "#FFF0DA")
        tour_a_pans(f, (cx, cy, zc + 0.95), [(1.16, 0), (1.06, 0.42), (0.78, 0.80), (0.40, 1.02), (0, 1.10)] if d < 2 else [(1.16, 0), (0.78, 0.80), (0, 1.10)], 8)
        if d < 2:
            f.matiere("cuivre_patine", "#C9A58A")
            for k in range(8):
                a = -math.pi / 2 - math.pi / 8 + TAU * k / 8
                f.tube([(cx + q * math.cos(a), cy + q * math.sin(a), zc + 0.95 + z) for q, z in ((1.20, 0), (1.09, 0.43), (0.80, 0.82), (0.41, 1.05), (0.10, 1.13))], [(0.035, 0.045)] * 5, section=kit.CARRE, bouts=False, seuil=50)
            f.tour([(1.24, 0.86), (1.28, 0.93), (1.24, 1.0)], 8, (cx, cy, zc), facettes=False, phase=math.pi / 8)
    armillaire(f, (cx, cy, zc + 2.12), 0.64)
    souche(f, (-2.6, 2.0, toit.haut(-2.6, 2.0) - 0.4), 1.9, 0.75)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.40), f.sobre():
            hublot(f, 0, 7.15, 0.55, chaud=True, leger=True)
            fenetre(f, 0.4, 3.95, 0.85, 1.25, petits=(2, 2))
            sabliere(f, -3.3, 3.3, 6.12, 0.22, 0.12)
    arriere(f, 3.40, porte_=1.9, fenetres=(-0.3,), abri=(-4.2, -1.6), teinte=NUIT, prof=0.45)
    with f.mur("jardin", 3.40):
        with f.sobre():
            for x in (-2.6, 0, 2.6):
                fenetre(f, x, 4.0, 0.92, 1.30, petits=(2, 2))
        sabliere(f, -4.4, 4.4, 3.05, 0.22, 0.12)
        linge(f, (0.7, -0.35, 5.55), (2.0, -0.35, 5.55), "ct", bras=0)
    if d == 0:                                                 # l'échelle du remonteur, contre la grande roue
        echelle(f, (-1.02, -3.80, 0.02), (-1.02, -3.44, 2.45), 0.40, 8)
    kit.enseigne(f, f.s, (4.08, -3.40, 3.95), "cadran", 0.62, 0.62, 0.92) if d < 2 else None
    seau(f, (1.02, -3.66, 0), 0.14, 0.24)
    solide(f, -4.45, 4.45, -3.82, 3.45, 2.6, 0.44, haut=6.2)
    f.volume((cx, cy, zc + 1.0), (2.3, 2.3, 2.6))
    coiffe(f, toit)
    return f.finir()


def _horloger_pendule(d):
    """Trois niveaux : la maison entière est une horloge de parquet. Le balancier bat au-dessus de la porte."""
    f = Maison("SM_AEL_OST_Maison_G3", d, 703, style(toits=TOITS["G"], portes=(NUIT,), enduits=("#F3DDBC",), toiles=("#7A4A48", "#F1E8D6")), garde=("toile", "enseignes"), h=9.3)
    mur, t = f.s.enduits[0], TOITS["G"]
    caisse_ = "#8E5A46"
    toit = Toit(9.45, 8.62, 2.7, 9.3, "brise", jour=(-1.62, 1.62, -2.75))
    toit.appui("r", -3.38)
    murs(f, -4.40, 4.40, -3.38, 3.40, 0, 9.3, teinte=mur, haut=0.6, toit=toit, n=12, cotes="djg")
    with f.mur("rue", 3.38):
        f.matiere("crepi", mur)
        for s in (-1, 1):
            panneau(f, min(s * 1.4, s * 4.4), max(s * 1.4, s * 4.4), 0, lambda x: max(9.32, toit.haut(x, -3.38, d) - SOUS[d]), haut=0.6, n=4)
        panneau(f, -1.4, 1.4, 0, 2.95, haut=0.55)
        socle(f, -4.40, 4.40, 0.60, libre=[(-0.80, 0.80)])
        porte(f, teinte=NUIT, lampe=0)
        for x in (-2.85, 2.85):
            fenetre(f, x, 0.82, 2.15, 1.62, chaud=True, voussure=0.12, petits=(5, 3), appui=True)
            _vitrine_montres(f, x, 0.86, 1.95, 1.45, -0.018, 3)
            kit.auvent(f, f.s, x, 3.30, 2.70, 0.92, 0.36, rayures=8)
        for z in (3.42, 6.36):
            for s in (-1, 1):
                sabliere(f, min(s * 1.5, s * 4.46), max(s * 1.5, s * 4.46), z, 0.22, 0.18, -0.02)
        for s in (-1, 1):
            xs = (-4.31, -2.02) if s < 0 else (2.02, 4.31)
            pans(f, xs, 3.52, 6.30, "a", allege=0.85)
            pans(f, xs, 6.46, 9.36, "n", allege=0.80, sablieres=(False, True))
            fenetre(f, s * 3.16, 4.42, 1.15, 1.45, chaud=s < 0, voussure=0.7, petits=(3, 3), linge="deux", saillie=0.115)
            fenetre(f, s * 3.16, 7.32, 1.15, 1.45, chaud=True, voussure=0.7, petits=(3, 3), bac=False, saillie=0.115)
    # La caisse de l'horloge : socle galbé, porte de verre, tête en arc.
    y0 = -4.10
    murs(f, -1.40, 1.40, y0, -1.0, 2.95, 7.92, teinte=caisse_, cotes="rdg", haut=0.85)
    murs(f, -1.62, 1.62, y0 - 0.12, -1.0, 7.92, 10.6, teinte=caisse_, cotes="rdg", haut=0.85)
    tete = Toit(4.00, 3.62, 1.25, 10.55, [(0, 1.0), (0.30, 0.95), (0.58, 0.77), (0.80, 0.48), (0.93, 0.20), (1.0, 0.08)], tour=90, y=-2.40)
    tete.pignon(f, 4.22, 10.6, caisse_, "rue", portee=3.24, n=12)
    tete.couvrir(f, t, (0.46, 0.44), large=0.20, epis=False, colliers=0.9)
    if d < 2:
        plafond(f, -1.40, 1.40, y0, -3.38, 2.94)
        f.matiere("bois_sombre", "#B79C8A", ombre=0.7)
        for s in (-1, 1):
            f.polygone([(s * 1.62, y0 - 0.12, 7.92), (s * 1.40, y0 - 0.12, 7.92), (s * 1.40, -1.0, 7.92), (s * 1.62, -1.0, 7.92)][::s])
        f.polygone([(-1.40, y0, 7.92), (1.40, y0, 7.92), (1.40, y0 - 0.12, 7.92), (-1.40, y0 - 0.12, 7.92)])
    with f.mur("rue", -y0):
        # Le balancier derrière sa vitre.
        n0 = len(f.lots)
        f.matiere("verre_chaud", "#D9A870")
        f.polygone([(-0.86, -0.01, 3.55), (0.86, -0.01, 3.55), (0.86, -0.01, 7.55), (-0.86, -0.01, 7.55)])
        _lueur(f, n0, True, 3.2, 5.0)
        if d < 2:
            cadre = lambda l, z0, z1: [(-l / 2, z0), (l / 2, z0), (l / 2, z1), (-l / 2, z1)]
            f.matiere("bois_sombre", "#FFFFFF")
            f.prisme(cadre(2.12, 3.34, 7.76), 0, 0.15, 0.016, trous=[cadre(1.70, 3.55, 7.55)], base=kit.FACADE, sans=("bas",))
            f.boite((0, -0.10, 3.10), (2.86, 0.34, 0.26), 0.03, fil="x")
            f.boite((0, -0.11, 7.90), (3.30, 0.36, 0.20), 0.03, fil="x", sans=("+y",))
            f.boite((0, -0.10, 10.52), (3.34, 0.34, 0.18), 0.03, fil="x", sans=("+y",))
            f.matiere("laiton", LAITON)
            f.boite((0.10, -0.06, 5.68), (0.045, 0.03, 3.55), sans=("+y",))
            f.tour([(0.44, 0), (0.44, 0.03), (0.38, 0.07), (0.16, 0.10), (0.12, 0.13), (0, 0.14)], 20 if d == 0 else 10, (0.10, -0.05, 4.18), base=kit.FACADE)
            for x, z in ((-0.55, 5.05), (0.62, 5.75)):
                f.tour([(0, 0), (0.12, 0.02), (0.12, 0.62), (0.05, 0.68), (0, 0.70)], 9, (x, -0.16, z))
                f.tube([(x, -0.16, z + 0.7), (x, -0.16, 7.55)], 0.012, 3, bouts=False)
        f.prise("Balancier", (0.10, -0.06, 7.45))
        horloge(f, (0, -0.13 if d < 3 else -0.30, 9.22), 1.12, heure=8.6)      # tout au loin, devant l'égout du grand toit
        for s in (-1, 1):                                      # les colonnettes et leurs boules
            if d < 2:
                f.matiere("bois_sombre", "#FFFFFF")
                f.tour([(0.13, 8.02), (0.09, 8.12), (0.11, 9.2), (0.09, 10.28), (0.13, 10.42)], 8, (s * 1.46, -0.19, 0))
                f.matiere("laiton", LAITON)
                f.tour([(0.10, 10.60), (0.05, 10.70), (0.14, 10.83), (0.14, 10.93), (0.05, 11.05), (0, 11.27)], 7, (s * 1.50, -0.05, 0))
        hublot(f, 0, 11.02, 0.32, chaud=True, leger=True, loin=False, y=-0.12)
    with f.mur("rue", 3.38):
        engrenage(f, -1.96, 8.95, 0.44, 12, tour=6)
        engrenage(f, 1.96, 7.05, 0.44, 12, tour=0)
        applique(f, (-1.12, 0, 2.05), 0.44)
        applique(f, (1.12, 0, 2.05), 0.44)
    toit.couvrir(f, t, (0.58, 0.56), dos=(0.78, 0.72), large=0.20)
    toit.joues(f, caisse_, 9.3) if d < 3 else None
    kit.etoile(f, (0, -4.33, 11.92), 0.30) if d == 0 else None
    for s in (-1, 1):                                          # deux lucarnes rondes
        luc = Toit(2.3, 1.75, 0.75, 10.45, "berceau", x=s * 3.1, y=-2.5, tour=90)
        if d < 3:
            murs(f, s * 3.1 - 0.62, s * 3.1 + 0.62, -3.45, -1.6, 9.5, 10.5, teinte=mur, cotes="rdg")
            with f.mur("rue", 3.45, x=s * 3.1):
                hublot(f, 0, 10.54, 0.37, chaud=s > 0, leger=True)
            luc.pignon(f, 3.45, 10.5, mur, "rue", portee=1.24, n=6)
            luc.couvrir(f, t, (0.42, 0.42), epis=False, large=0.13, colliers=0.9)
    souche(f, (-2.4, 2.0, toit.haut(-2.4, 2.0) - 0.4), 1.8, 0.75)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.40), f.sobre():
            hublot(f, 0, 10.2, 0.50, chaud=True, leger=True)
            for z in (3.95, 7.0):
                fenetre(f, 0.4, z, 0.85, 1.25, petits=(2, 2))
            sabliere(f, -3.3, 3.3, 6.3, 0.22, 0.12)
    arriere(f, 3.40, porte_=-1.9, fenetres=(0.4,), abri=(1.6, 4.2), teinte=LIE, prof=0.45)
    with f.mur("jardin", 3.40):
        with f.sobre():
            for z in (4.0, 7.05):
                for x in (-2.6, 0, 2.6):
                    fenetre(f, x, z, 0.92, 1.30, petits=(2, 2))
            for z in (3.05, 6.2):
                sabliere(f, -4.4, 4.4, z, 0.22, 0.12)
        linge(f, (0.6, -0.35, 5.6), (2.1, -0.35, 5.6), "sct", bras=0)
    chaise(f, (-1.42, -3.62, 0), 185)
    caisse(f, (4.05, -3.62, 0), (0.50, 0.40, 0.40))
    panier(f, (4.02, -3.62, 0.40), 0.16, 0.16)
    solide(f, -4.45, 4.45, -3.86, 3.45, 2.95, 0.48, haut=9.3)
    f.volume((0, -3.3, 6.9), (3.2, 1.9, 7.9))
    coiffe(f, toit)
    return f.finir()


# ------------------------------------------------------------------------------------------------ H. Le Dortoir des caravaniers
def dortoir(d, etages=2):
    return (_dortoir_deux_galeries if etages == 2 else _dortoir_trois_galeries)(d)


def _galerie(f, z, xs, h=2.75, y0=-4.28, ym=-2.35, sol=True, arcs=True, l=0.17, trou=None):
    """Une galerie de bois : son plancher, ses poteaux, ses arcs, ses perches. `trou` : (x0, x1) laissé libre pour l'escalier."""
    if sol:
        if trou and f.detail < 2:
            a, b = trou
            dalle(f, xs[0] - 0.10, a, y0, ym, z, 0.14, teinte="#E2CDBE")
            dalle(f, a, b, y0, ym - 1.02, z, 0.14, teinte="#E2CDBE")
            if xs[-1] + 0.10 - b > 0.12:
                dalle(f, b, xs[-1] + 0.10, y0, ym, z, 0.14, teinte="#E2CDBE")
        else:
            dalle(f, xs[0] - 0.10, xs[-1] + 0.10, y0, ym, z, 0.14, teinte="#E2CDBE")
        if f.detail < 2:
            f.matiere("bois_sombre", "#B79C8A", ombre=0.75)
            for k in range(round((xs[-1] - xs[0]) / 0.75) if f.detail == 0 else 0):
                x = xs[0] + 0.375 + 0.75 * k
                if not (trou and trou[0] - 0.05 < x < trou[1] + 0.05):
                    f.boite((x, (y0 + ym) / 2, z - 0.20), (0.10, ym - y0, 0.13), fil="y", sans=("+z", "+y"))
    if f.detail >= 3:
        return
    t = kit.melange(f, f.s.bois)
    for x in xs:
        poteau(f, x, z, z + h, l, y0 + 0.13, teinte=t, collier=(z + h * 0.72,), biseau=0.014)
    if arcs:
        for a, b in zip(xs[:-1], xs[1:]):
            arcade(f, a + l / 2 - 0.02, b - l / 2 + 0.02, z + h - 0.62, z + h + 0.02, 0.11, y0 + 0.19, monte=0.50, teinte=t, n=8, dos=True)
    sabliere(f, xs[0] - 0.10, xs[-1] + 0.10, z + h + 0.09, 0.18, 0.18, y0 + 0.13, teinte=t, sans=())
    for a, b in zip(xs[:-1], xs[1:]):
        garde_corps_perche(f, a + l / 2, b - l / 2, y0 + 0.11, z, teinte=t)
    for x, tour in ((xs[0], -90), (xs[-1], 90)):               # les deux bouts
        with f.repere((x, 0, 0), tour):
            a, b = sorted((ym * (1 if tour > 0 else -1), (y0 + 0.22) * (1 if tour > 0 else -1)))
            garde_corps_perche(f, a, b, 0, z, teinte=t)


def _dortoir_deux_galeries(d):
    """Deux niveaux : une galerie de lits-alcôves au-dessus de la rue ; sur le toit, une tente et la lessive de la caravane."""
    f = Maison("SM_AEL_OST_Maison_H2", d, 802, style(toits=TOITS["H"], portes=(GARANCE,), enduits=("#F6E3C6",)), garde=("feuillage", "toile"))
    mur, t = f.s.enduits[0], TOITS["H"]
    ym = 2.35
    toit = Toit(8.62, 5.05, 2.35, 6.1, "miche", 1.4, 0.25, x=-2.16, tour=90, avant=0.98, loin=((10, 4), (6, 3), (4, 2)))
    with f.mur("rue", ym):
        f.matiere("crepi", mur)
        niches = [(-3.95, -2.25, 3.32, 4.78), (-1.62, 0.08, 3.32, 4.78)]
        mur_perce(f, -4.394, 4.394, 0, 6.1, [(a, b, c, e) for a, b, c, e in niches] if d < 2 else [], haut=0.6)
        for k, (a, b, c, e) in enumerate(niches):
            alcove(f, (a + b) / 2, c, b - a, e - c, drap=(GARANCE, INDIGO)[k], rideau_=("#C6944F", "#758C78")[k], ouvert=(0.62, 0.35)[k])
            if d < 2:
                f.matiere("bois_sombre")
                q = lambda m: [(a - m, c - m), (b + m, c - m), (b + m, e + m), (a - m, e + m)]
                f.prisme(q(0.12), 0, 0.10, 0.012, trous=[q(0.0)], base=kit.FACADE, sans=("bas",))
        socle(f, -4.40, 4.40, 0.75, libre=[(-0.80, 0.80)])
        porte(f, teinte=GARANCE, lampe=-1)
        fenetre(f, -2.85, 0.98, 1.55, 1.30, chaud=True, voussure=0.4, petits=(4, 3), linge="mi")
        fenetre(f, 2.05, 3.10, 1.05, 2.15, chaud=True, voussure=0.8, petits=(2, 4), appui=False)
        fenetre(f, 3.55, 3.95, 0.80, 1.20, chaud=False, voussure=0.8, petits=(2, 3))
    murs(f, -4.40, 4.40, -ym, 3.40, 0, 6.1, teinte=mur, haut=0.6, cotes="djg")
    # Le rez-de-chaussée : poteaux de pierre et de bois, l'escalier de meunier derrière son portillon.
    with f.mur("rue", ym):
        porche(f, (-4.22, -1.42, 1.42, 4.22), 2.42, -1.33, l=0.22, monte=0.50, poutre=0.24)
    _galerie(f, 2.86, (-4.22, -1.42, 1.42, 4.22), 2.72, trou=(1.55, 3.05))
    escalier_bois(f, (4.08, -2.88, 0), (1.62, -2.88, 2.86), 0.86, rampe=(1,))
    portillon(f, (4.12, -2.88, 0), 0.86, 1.0, 90)
    if d < 2:
        plafond(f, -4.40, 0.10, -4.20, -ym, 6.06, solives=0.75)
    # Le toit : une voiture renversée à gauche, le pont des tentes à droite.
    if d < 3:
        dalle(f, 0.10, 4.62, -4.30, 3.80, 6.30, 0.24, teinte="#E2CDBE")
    else:
        f.matiere("bois_sombre", "#E2CDBE")
        f.polygone([(0.10, -4.30, 6.30), (4.62, -4.30, 6.30), (4.62, 3.80, 6.30), (0.10, 3.80, 6.30)])
    murs(f, -4.40, 0.10, -3.85, 3.40, 6.06, 6.2, teinte=mur, cotes="d", haut=0.8, toit=toit)
    murs(f, -4.40, 0.10, -3.85, 3.40, 6.1, 6.2, teinte=mur, cotes="g", haut=0.8, toit=toit)
    toit.pignon(f, 3.85, 6.0, mur, "rue", portee=4.48, n=10)
    toit.pignon(f, 3.40, 6.1, mur, "jardin", portee=4.48, n=10)
    toit.couvrir(f, t, (0.52, 0.50), dos=(0.52, 0.50))
    if d < 3:
        luc = Toit(2.2, 1.7, 0.72, 7.46, "berceau", x=-2.18, y=-3.22, tour=90)
        murs(f, -2.80, -1.56, -4.22, -2.4, 6.45, 7.5, teinte=mur, cotes="rdg", toit=luc)
        with f.mur("rue", 4.22, x=-2.18):
            fenetre(f, 0, 6.91, 0.78, 0.86, chaud=True, voussure=1.0, petits=(2, 2))
        luc.pignon(f, 4.22, 7.5, mur, "rue", portee=1.24, n=6)
        luc.couvrir(f, t, (0.42, 0.40), epis=False, large=0.13, colliers=0.9)
    tente(f, (2.62, -1.55, 6.30), 1.52, 1.30, 1.30, ouverture=(9,))
    if d < 3:
        rambarde(f, [(0.55, -4.18, 6.30), (4.52, -4.18, 6.30), (4.52, 3.68, 6.30), (0.55, 3.68, 6.30)], 0.88, "croix", 2.0)
        for x, y, z in ((0.95, 3.3, 8.6), (4.3, 3.3, 8.6), (0.70, 1.0, 8.2), (4.3, 1.55, 8.2)):
            poteau(f, x, 6.3, z, 0.09, y)
    linge(f, (0.95, 3.3, 8.45), (4.3, 3.3, 8.45), "dtcds")
    linge(f, (0.70, 1.0, 8.05), (4.3, 1.55, 8.05), "stcst")
    tonneau(f, (4.0, 0.6, 6.30), 0.34, 0.85)
    plante(f, (0.72, -3.7, 6.30), 0.24, 0.36, "erable_vert", ROUILLE, 1.4)
    plante(f, (4.05, -3.7, 6.30), 0.22, 0.34, "lavande", ARDOISE, 1.2)
    fumee(f, -3.4, 1.6, toit.haut(-3.4, 1.6) - 0.2, toit.haut(-2.18, 0) + 0.8)
    # La vie des galeries.
    guirlande(f, (-4.15, -4.16, 5.35), (-1.45, -4.16, 5.35), 6, 0.22)
    linge(f, (1.46, -4.0, 5.28), (4.18, -4.0, 5.28), "tcst", bras=-4.10)
    plante(f, (-4.0, -3.95, 2.86), 0.17, 0.26, "liane_a", ARDOISE, 1.0)
    plante(f, (1.12, -3.95, 2.86), 0.18, 0.28, "fleur_jaune", ROUILLE, 1.0)
    chaise(f, (0.75, -3.05, 2.86), 30)
    banc(f, (-2.85, -2.72, 0), 1.45)
    ballot(f, (-3.75, -3.05, 0), 0.26, 0.40, ECRU)
    malle(f, (-3.70, -3.45, 0), (0.62, 0.36, 0.34), tour=12)
    balai(f, (1.20, -2.46, 0))
    cage(f, (0.0, -3.70, 2.42), chaine=0.12)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.40), f.sobre():
            fenetre(f, 1.0, 3.95, 0.8, 1.2, petits=(2, 2))
            sabliere(f, *flanc(cote_, -2.3, 3.3), 3.02, 0.22, 0.12)
    arriere(f, 3.40, porte_=1.9, fenetres=(-0.3,), abri=(-4.2, -1.6), teinte=CANARD, prof=0.45)
    with f.mur("jardin", 3.40):
        with f.sobre():
            for x in (-2.6, 0, 2.6):
                fenetre(f, x, 4.0, 0.92, 1.30, petits=(2, 2))
        sabliere(f, -4.4, 4.4, 3.05, 0.22, 0.12)
    f.volume((0, 0.53, 3.05), (8.8, 5.75, 6.1))                # les murs
    for x in (-4.22, -1.42, 1.42, 4.22):
        f.volume((x, -3.68, 1.4), (0.36, 0.36, 2.8))
    f.volume((2.90, -2.90, 1.45), (2.85, 1.05, 2.9))           # l'escalier, fermé par son portillon
    f.volume((0, -3.34, 2.80), (9.0, 1.95, 0.20))
    f.volume((0, -4.17, 3.40), (9.0, 0.16, 1.05))
    f.volume((2.35, -0.2, 7.0), (4.6, 8.0, 1.7))
    coiffe(f, toit)
    return f.finir()


def _dortoir_trois_galeries(d):
    """Trois niveaux : trois galeries superposées, et tout le campement sur la terrasse, sous une pergola."""
    f = Maison("SM_AEL_OST_Maison_H3", d, 803, style(toits=TOITS["H"], portes=(SAUGE,), enduits=("#FAEBD2",), toiles=("#A8483E", "#F1E8D6")), garde=("feuillage", "toile"), h=9.3)
    mur, t = f.s.enduits[0], TOITS["H"]
    ym = 2.35
    niches = [(-4.05, -2.45, 6.48, 7.92), (-0.80, 0.80, 6.48, 7.92), (2.45, 4.05, 6.48, 7.92)]
    with f.mur("rue", ym):
        f.matiere("crepi", mur)
        mur_perce(f, -4.394, 4.394, 0, 9.3, niches if d < 2 else [], haut=0.6)
        for k, (a, b, c, e) in enumerate(niches):
            alcove(f, (a + b) / 2, c, b - a, e - c, drap=(SAUGE, GARANCE, INDIGO)[k], rideau_=("#A8483E", "#C6944F", "#64768A")[k], ouvert=(0.35, 0.70, 0.50)[k])
            if d < 2:
                f.matiere("bois_sombre")
                q = lambda m: [(a - m, c - m), (b + m, c - m), (b + m, e + m), (a - m, e + m)]
                f.prisme(q(0.12), 0, 0.10, 0.012, trous=[q(0.0)], base=kit.FACADE, sans=("bas",))
        socle(f, -4.40, 4.40, 0.75, libre=[(-0.80, 0.80)])
        porte(f, teinte=SAUGE, lampe=1)
        fenetre(f, 2.85, 0.98, 1.55, 1.30, chaud=True, voussure=0.4, petits=(4, 3))
        for x in (-1.75, 0.0, 1.75):
            fenetre(f, x, 3.10 if x == 0 else 3.75, 1.05, 2.10 if x == 0 else 1.40, chaud=x <= 0, voussure=0.8, petits=(2, 4) if x == 0 else (3, 3), appui=x != 0, linge="mi" if x > 0 else None)
        fenetre(f, 3.55, 3.75, 0.90, 1.40, chaud=True, voussure=0.8, petits=(2, 3))
        for x in (-1.62, 1.62):
            fenetre(f, x, 6.20, 0.85, 1.95, chaud=x < 0, voussure=0.8, petits=(2, 3), appui=False)
    murs(f, -4.40, 4.40, -ym, 3.40, 0, 9.3, teinte=mur, haut=0.6, cotes="djg")
    with f.mur("rue", ym):
        porche(f, (-4.22, -1.42, 1.42, 4.22), 2.42, -1.33, l=0.22, monte=0.50, poutre=0.24)
    _galerie(f, 2.86, (-4.22, -1.42, 1.42, 4.22), 2.84, trou=(-3.05, -1.55))
    _galerie(f, 5.96, (-4.22, -1.42, 1.42, 4.22), 2.86)
    escalier_bois(f, (-4.08, -2.88, 0), (-1.62, -2.88, 2.86), 0.86, rampe=(1,))
    portillon(f, (-4.12, -2.88, 0), 0.86, 1.0, -90)
    # La ceinture d'écailles et le campement.
    jupe(f, (-4.68, 4.68, -4.30, 3.86), (-4.20, 4.20, -3.72, 3.30), 9.02, 9.55, t, (0.48, 0.44), retrousse=0.20, cotes="rdgj", chevrons=0.0, loin=((10, 1), (6, 1), (2, 1)))
    dalle(f, -4.25, 4.25, -3.76, 3.34, 9.56, 0.12, teinte="#E2CDBE") if d < 3 else None
    if d >= 3:
        f.matiere("bois_sombre", "#E2CDBE")
        f.polygone([(-4.2, -3.7, 9.56), (4.2, -3.7, 9.56), (4.2, 3.3, 9.56), (-4.2, 3.3, 9.56)])
    if d < 3:
        rambarde(f, [(-4.12, 3.2, 9.56), (-4.12, -3.62, 9.56), (4.12, -3.62, 9.56), (4.12, 3.2, 9.56), (-4.12, 3.2, 9.56)], 0.85, "croix", 2.1)
    tente(f, (-2.25, -1.25, 9.56), 1.55, 1.35, 1.45, ouverture=(9,), fanion=INDIGO)
    tente(f, (2.45, 1.45, 9.56), 1.25, 1.15, 1.10, ("#4A5578", "#F1E8D6"), 10, ouverture=(7,), fanion=OCRE)
    if d < 3:                                                  # la pergola et la citerne
        for x in (0.45, 3.85):
            for y in (-3.2, -0.7):
                poteau(f, x, 9.56, 11.75, 0.11, y, biseau=0)
        for y in (-3.2, -0.7):
            sabliere(f, 0.25, 4.05, 11.80, 0.13, 0.11, y, sans=())
        if d == 0:
            for k in range(6):
                f.boite((0.55 + 0.64 * k, -1.95, 11.91), (0.07, 3.1, 0.09), fil="y")
        for k in range(4):
            if d < 2:
                f.matiere("feuillage")
                f.carton((0.9 + 0.85 * k, -3.27 - 0.04 * (k % 2), 11.55), 0.95, 0.75, kit.case("liane_b" if k % 2 else "liane_a"), recto_verso=True)
    table = (2.15, -1.95, 9.56)
    tonneau(f, table, 0.36, 0.72)
    chaise(f, (1.35, -1.8, 9.56), 100)
    chaise(f, (2.9, -2.2, 9.56), -80)
    tonneau(f, (-3.35, 2.35, 10.15), 0.62, 1.25)
    if d < 2:
        for x in (-3.75, -2.95):
            for y in (1.95, 2.75):
                poteau(f, x, 9.56, 10.18, 0.10, y, biseau=0)
    linge(f, (-2.4, 2.9, 11.3), (0.9, 2.9, 11.3), "dstd")
    for x in (-2.4, 0.9):
        if d < 3:
            poteau(f, x, 9.56, 11.45, 0.08, 2.9, biseau=0)
    fumee(f, 0.1, 0.9, 9.5, 11.6)
    # La vie des galeries.
    guirlande(f, (1.45, -4.16, 5.5), (4.15, -4.16, 5.5), 6, 0.22)
    guirlande(f, (-4.15, -4.16, 8.6), (-1.45, -4.16, 8.6), 6, 0.22, "fanions")
    linge(f, (1.46, -4.0, 8.52), (4.18, -4.0, 8.52), "ctst", bras=-4.10)
    linge(f, (-1.38, -4.0, 5.40), (1.38, -4.0, 5.40), "tdt", bras=-4.10)
    plante(f, (-4.0, -3.95, 5.96), 0.18, 0.28, "liane_b", ROUILLE, 1.0)
    plante(f, (1.12, -3.95, 5.96), 0.17, 0.26, "fougere", ARDOISE, 1.0)
    plante(f, (3.95, -3.95, 2.86), 0.18, 0.28, "fleur_violette", ARDOISE, 1.0)
    chaise(f, (2.2, -3.1, 2.86), -20)
    banc(f, (2.85, -2.72, 0), 1.45)
    malle(f, (3.70, -3.35, 0), (0.62, 0.36, 0.34), tour=-12)
    seau(f, (1.95, -3.62, 0))
    cage(f, (0.0, -3.70, 2.42), chaine=0.12)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.40), f.sobre():
            for z in (3.95, 7.0):
                fenetre(f, 1.0, z, 0.8, 1.2, petits=(2, 2))
            for z in (3.02, 6.1):
                sabliere(f, *flanc(cote_, -2.3, 3.3), z, 0.22, 0.12)
    arriere(f, 3.40, porte_=-1.9, fenetres=(0.4,), abri=(1.6, 4.2), teinte=GARANCE, prof=0.45)
    with f.mur("jardin", 3.40):
        with f.sobre():
            for z in (4.0, 7.05):
                for x in (-2.6, 0, 2.6):
                    fenetre(f, x, z, 0.92, 1.30, petits=(2, 2))
            for z in (3.05, 6.1):
                sabliere(f, -4.4, 4.4, z, 0.22, 0.12)
    f.volume((0, 0.53, 4.75), (8.8, 5.75, 9.5))
    for x in (-4.22, -1.42, 1.42, 4.22):
        f.volume((x, -3.68, 1.4), (0.36, 0.36, 2.8))
    f.volume((-2.90, -2.90, 1.45), (2.85, 1.05, 2.9))
    for z in (2.80, 5.90):
        f.volume((0, -3.34, z), (9.0, 1.95, 0.20))
        f.volume((0, -4.17, z + 0.60), (9.0, 0.16, 1.05))
    f.volume((0, -0.2, 10.4), (8.6, 7.2, 1.8))
    return f.finir()
