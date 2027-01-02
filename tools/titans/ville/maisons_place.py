"""Les cinq maisons uniques de la grand-place : l'auberge, la banque, le bureau des logements, le registre des guildes et la halle."""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, lineaire, lisser, unitaire
from .maisons_caracteres import TOITS, _guichet
from .maisons_outils import *
from .maisons_pieces import *

CUIVRE = "#D8A47E"            # le laiton rougi : la couleur d'une bouilloire


# ------------------------------------------------------------------------------------------------ L'Auberge du Quart d'heure
def theiere(f, p, r=1.3, tour=-18.0):
    """La théière géante de cuivre qui sert de cheminée. Elle fume par le bec (`Fumee`) et par le couvercle (`Fumee_01`)."""
    n = {0: 22, 1: 20, 2: 16}.get(f.detail, 14)
    with f.repere(p, tour):
        f.matiere("laiton", CUIVRE)
        corps = [(r * 0.60, 0), (r * 0.72, 0.06), (r * 0.95, r * 0.40), (r, r * 0.74), (r * 0.93, r * 1.06), (r * 0.68, r * 1.34), (r * 0.47, r * 1.44)]
        f.tour(corps if f.detail < 2 else [corps[0], corps[2], corps[4], corps[6]], n)
        f.tour([(r * 0.52, r * 1.42), (r * 0.52, r * 1.50), (r * 0.32, r * 1.66), (r * 0.08, r * 1.74), (r * 0.07, r * 1.80), (r * 0.14, r * 1.90), (r * 0.08, r * 1.99), (0, r * 2.02)] if f.detail < 2 else [(r * 0.5, r * 1.42), (0, r * 1.9)], max(8, n // 2))
        bec = np.array([(-r * 0.80, 0, r * 0.46), (-r * 1.22, 0, r * 0.62), (-r * 1.42, 0, r * 1.08), (-r * 1.62, 0, r * 1.42), (-r * 1.86, 0, r * 1.52)])
        f.tube(bec, [r * 0.27, r * 0.22, r * 0.145, r * 0.115, r * 0.125], 10, lisse={0: 12, 1: 6}.get(f.detail, 3))
        if f.detail < 3:
            f.matiere("bois_sombre", "#FFFFFF")
            a = np.linspace(math.radians(-6), math.radians(186), 17 if f.detail == 0 else 7)
            q = np.stack([r * 0.92 * np.cos(a), np.zeros(len(a)), r * 1.22 + r * 1.18 * np.sin(a)], 1)
            f.tube(q, [(0.075, 0.10)] * len(q), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, haut=(0, 1, 0), seuil=35)
        if f.detail < 2:
            f.matiere("laiton", LAITON)
            for z, q in ((r * 0.40, 0.955), (r * 1.06, 0.94)):
                f.tour([(r * q - 0.07, z - 0.045), (r * q + 0.045, z), (r * q - 0.07, z + 0.045)], n)
            for s in (-1, 1):
                f.tour([(0, -0.10), (0.13, -0.08), (0.13, 0.08), (0, 0.10)], 8, (s * r * 0.90, 0, r * 1.12), base=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]))
        if f.detail == 0:
            kit.etoile(f, (0, -r * 0.985, r * 0.72), r * 0.46, relief=0.07)
        f.prise("Fumee", bec[-1] + (0, 0, 0.1))
        f.prise("Fumee_01", (0, 0, r * 2.05))


def _table(f, p, nappe_=ECRU, service=True):
    """Une table de terrasse et son thé servi."""
    if f.detail >= 2:
        return
    with f.repere(p):
        f.matiere("bois_sombre", "#F0CDB0")
        f.tour([(0.20, 0), (0.05, 0.10), (0.05, 0.73)], 7)
        f.matiere("toile", nappe_)
        f.tour([(0.43, 0.56), (0.42, 0.72), (0.0, 0.735)], 12)
        if service and f.detail == 0:
            f.matiere("laiton", CUIVRE)
            f.tour([(0.05, 0.735), (0.10, 0.79), (0.09, 0.86), (0.03, 0.89), (0.0, 0.93)], 8, (0.05, 0.08, 0))
            f.tube([(-0.02, 0.08, 0.80), (-0.10, 0.08, 0.84), (-0.13, 0.08, 0.90)], [0.022, 0.016, 0.012], 5)
            f.matiere("tuile", "#D9E2E8")
            for x, y in ((-0.20, -0.14), (0.22, -0.12)):
                f.tour([(0.03, 0.735), (0.05, 0.79), (0.038, 0.79), (0.0, 0.755)], 7, (x, y, 0))


def auberge(d):
    """L'Auberge du Quart d'heure : une terrasse sous arcades, deux grandes avancées vitrées, et une théière sur le toit."""
    f = Maison("SM_AEL_OST_Auberge", d, 901, style(toits=TOITS["A"], portes=(ROUILLE,), enduits=("#FBE8C9",)), garde=("feuillage", "enseignes"), l=8.54, p=7.42)
    mur, t = f.s.enduits[0], TOITS["A"]
    ym = 2.42
    toit = Toit(8.92, 8.30, 2.95, 6.2, "berceau", sourcils=[(-2.55, 1.55, 0.50, -1), (2.55, 1.55, 0.50, -1)])
    murs(f, -4.12, 4.12, -ym, 3.25, 0, 3.0, teinte=mur, haut=0.5)
    with f.mur("rue", ym):
        socle(f, -4.12, 4.12, 0.70, libre=[(-0.92, 0.92)])
        porte(f, 0, 0, 1.40, 2.25, teinte=ROUILLE, lampe=0)
        for s in (-1, 1):
            applique(f, (s * 1.18, 0, 2.05))
            fenetre(f, s * 2.65, 0.92, 2.05, 1.50, chaud=True, voussure=0.5, petits=(5, 3), linge="mi")
    if d < 2:
        plafond(f, -4.2, 4.2, -3.92, -ym, 2.94, solives=0.62)
    # Les arcades de la terrasse et ses tables.
    with f.mur("rue", 3.52):
        porche(f, (-4.02, -1.42, 1.42, 4.02), 2.60, 0, l=0.26, monte=0.80, de=0.55, poutre=0.30)
        if d < 2:
            for x in (-2.72, 2.72):
                kit.lanterne(f, (x, 0.15, 1.96), 0.46, suspendue=True, pompon=False)
    for s in (-1, 1):
        _table(f, (s * 2.75, -3.02, 0), (ECRU, "#C9D3DE")[s > 0])
        chaise(f, (s * 2.75 - 0.72, -3.05, 0), 90)
        chaise(f, (s * 2.75 + 0.72, -2.95, 0), -95)
    if d < 2:                                                  # la carte du jour
        with f.repere((-1.98, -3.30, 0), 14):
            f.matiere("bois_sombre")
            for s in (-1, 1):
                f.poutre((s * 0.27, 0.10, 0), (s * 0.27, 0, 1.02), 0.05, 0.04, 0)
            f.boite((0, 0.0, 0.62), (0.60, 0.05, 0.80), 0.01 if d == 0 else 0)
            f.matiere("enseignes")
            f.carton((0, -0.030, 0.62), 0.50, 0.66, kit.case("reviens_vite"))
    plante(f, (-3.72, -2.75, 0), 0.22, 0.38, "erable_vert", ARDOISE, 1.2)
    plante(f, (1.62, -2.70, 0), 0.20, 0.34, "fleur_blanche", ARDOISE)
    # L'étage : deux avancées de verre et, sur le balcon, l'enseigne.
    murs(f, -4.20, 4.20, -3.74, 3.60, 2.94, 6.2, teinte=mur, haut=0.6, toit=toit, n=16)
    with f.mur("rue", 3.74):
        sabliere(f, -4.28, 4.28, 3.05, 0.26, 0.18, -0.03)
        pans(f, (-4.11, -3.84, -1.30, 1.30, 3.84, 4.11), 3.16, 6.30, ".....", sablieres=(False, True))
        for s in (-1, 1):
            oriel(f, s * 2.57, 3.42, 5.80, 2.30, 0.40, corps=ROUILLE, chaud=True, petits=(4, 3))
        fenetre(f, 0, 3.38, 1.45, 2.25, chaud=True, voussure=1.0, petits=(4, 4), appui=False, linge="deux")
        balcon(f, 0, 3.32, 2.35, 0.40, motif="plein", consoles=2, fleurs=False)
        if d < 3:
            f.matiere("bois_sombre")
            f.boite((0, -0.41, 3.86), (1.22, 0.05, 1.22), 0.012, sans=("+y",)) if d < 2 else None
            f.matiere("enseignes")
            f.carton((0, -0.44, 3.86), 1.10, 1.10, kit.case("auberge"))
        for s in (-1, 1):
            jard = (s * 2.57, -0.34, 3.98)
            if d < 2:
                kit.jardiniere(f, f.s, jard, 1.35)
    toit.couvrir(f, t, (0.50, 0.50), dos=(0.60, 0.58), large=0.22)
    # La théière sur son réchaud de pierre.
    tx, ty = 1.30, 0.15
    zt = toit.haut(tx, ty - 0.9)
    f.matiere("calcaire_taille", f.s.socle)
    tour_a_pans(f, (tx, ty, 0), [(1.12, zt - 0.6), (1.12, zt + 0.52), (1.22, zt + 0.56), (1.22, zt + 0.72), (0.9, zt + 0.74)] if d < 3 else [(1.15, zt - 0.4), (1.15, zt + 0.72)], 8 if d < 3 else 5)
    if d < 2:                                                  # les bouches du réchaud
        for k in range(8):
            a = -math.pi / 2 + TAU * k / 8
            with f.repere((tx + 1.045 * math.cos(a), ty + 1.045 * math.sin(a), zt + 0.06), math.degrees(a) + 90):
                f.matiere("verre_chaud", "#FF9A5A")
                f.polygone([(px, -0.01, pz) for px, pz in kit.baie(0.42, 0.34, 1.0, 6)])
    theiere(f, (tx, ty, zt + 0.74), 1.32)
    # Une lucarne à gauche, et les murs que l'on voit des tours.
    luc = Toit(2.8, 2.1, 0.95, 7.92, "berceau", x=-2.3, y=-2.55, tour=90)      # assez haut pour passer le sourcil de l'égout
    if d < 3:
        murs(f, -3.10, -1.50, -3.55, -1.4, 6.6, 8.0, teinte=mur, cotes="rdg", toit=luc)
        with f.mur("rue", 3.55, x=-2.3):
            hublot(f, 0, 8.06, 0.43, chaud=True)
        luc.pignon(f, 3.55, 8.0, mur, "rue", portee=1.60, n=8)
        luc.couvrir(f, t, (0.44, 0.42), epis=False, large=0.15, colliers=0.9)
    for cote_, s in (("droite", 1), ("gauche", -1)):
        with f.mur(cote_, 4.20), f.sobre():
            hublot(f, 0, 7.35, 0.50, chaud=True, leger=True)
            fenetre(f, 0.6, 3.95, 0.85, 1.25, chaud=True, petits=(2, 2))
            sabliere(f, *flanc(cote_, -3.6, 3.5), 6.10, 0.22, 0.12)
            sabliere(f, *flanc(cote_, -3.6, 3.5), 3.05, 0.22, 0.12)
    f.l = 8.2
    arriere(f, 3.25, porte_=-0.2, fenetres=(1.7,), abri=(2.4, 3.95), teinte=CANARD, prof=0.42, sous=(4.20, 3.60, 2.94))
    f.l = 8.54
    with f.mur("jardin", 3.25):                                # la réserve : trois tonneaux et des bouteilles
        for x, z in ((-3.45, 0.0), (-2.80, 0.0), (-3.12, 0.56)):
            tonneau(f, (x, -0.05, z + 0.31), 0.30, 0.42, couche=True)
    with f.mur("jardin", 3.60):
        with f.sobre():
            for x in (-2.5, 0, 2.5):
                fenetre(f, x, 3.95, 0.95, 1.35, chaud=True, petits=(2, 2))
        linge(f, (0.7, -0.22, 5.6), (2.0, -0.22, 5.6), "ddt"[:2], bras=0)
    guirlande(f, (-3.9, -3.90, 6.05), (3.9, -3.90, 6.05), 13, 0.30)
    for a, b in ((-4.12, -0.70), (0.70, 4.12)):                # les murs, la porte en niche, les piliers, les tables
        f.volume(((a + b) / 2, 0.42, 1.5), (b - a, 5.65, 3.0))
    f.volume((0, 0.60, 1.5), (1.4, 5.25, 3.0))
    f.volume((0, -2.55, 0.07), (1.9, 0.50, 0.14))
    for x in (-4.02, -1.42, 1.42, 4.02):
        f.volume((x, -3.52, 1.4), (0.40, 0.38, 2.8))
    for s in (-1, 1):
        f.volume((s * 2.75, -2.98, 0.45), (1.5, 0.75, 0.9))
    f.volume((0, -0.15, 4.6), (8.5, 7.9, 3.3))
    coiffe(f, toit)
    f.volume((tx, ty, zt + 1.6), (2.6, 2.6, 3.2))
    return f.finir()


# ------------------------------------------------------------------------------------------------ Le Comptoir des Marées
def coquille(f, x, z, r, y=0.0, n=9, ep=0.24, teinte="#FFFFFF", perle=False, a0=6.0, dos=False):
    """Une coquille Saint-Jacques de pierre, charnière en bas : une valve bombée, cannelée, au bord festonné. `dos` : on en voit aussi l'arrière."""
    a0, t = math.radians(a0), lineaire(teinte)
    f.matiere("calcaire_lisse", teinte)
    if f.detail >= 3:
        q = [(x + r * math.cos(a), y - ep, z + r * math.sin(a)) for a in np.linspace(a0, math.pi - a0, 6)]
        f.polygone(q)
        if dos:
            f.polygone([(a, b + 0.02, c) for a, b, c in q[::-1]])
        return
    fines = f.detail < 2

    def valve(u, v):
        a = math.pi - a0 - u * (math.pi - 2 * a0)
        cote = np.abs(np.sin(math.pi * n * u)) if fines else 0.7
        bord = r * (1.0 - 0.10 * np.abs(2 * u - 1) ** 2.5) * (0.955 + 0.045 * cote)
        rho = bord * (0.06 + 0.94 * v)
        saillie = ep * (0.18 + 0.95 * np.sin(math.pi * (0.10 + 0.72 * v)) + 0.55 * (cote - 0.6) * v)
        return x + rho * np.cos(a), y - saillie, z + rho * np.sin(a)
    creux = (lambda u, v: t * (1 - 0.42 * v * (1 - np.abs(np.sin(math.pi * n * u)) ** 0.5))[..., None]) if fines else None
    f.nappe(valve, n * 4 if fines else 18, 6 if fines else 5, teinte=creux)
    if dos:                                                    # le revers et la tranche, dix centimètres derrière
        def revers(u, v, e=0.10):
            a, b, c = valve(1 - u, v)
            return a, b + e, c

        def tranche(u, v, e=0.10):
            a, b, c = valve(u, np.ones_like(v))
            return a, b + e * v, c
        f.matiere("calcaire_lisse", teinte, ombre=0.9)
        f.nappe(revers, n * 4 if fines else 18, 3)
        f.nappe(tranche, n * 4 if fines else 18, 1)
    if fines:
        f.matiere("calcaire_lisse", teinte)
        f.boite((x, y - ep * 0.35, z + r * 0.01), (r * 0.62, ep * 0.8, r * 0.13), 0.02 if f.detail == 0 else 0, haut=(0.8, 0.9), sans=("+y",))
    if perle:
        f.matiere("verre_chaud", "#FFF4E2")
        f.tour([(0, -0.15 * r), (0.105 * r, -0.105 * r), (0.15 * r, 0), (0.105 * r, 0.105 * r), (0, 0.15 * r)], 10, (x, y - ep * 1.15, z + 0.21 * r), seuil=80)
        f.prise(f"Lumiere_{sum(k.startswith('Lumiere') for k in f.prises):02d}", (x, y - ep - 0.4, z + 0.2 * r))


def vagues(f, x0, x1, z, h=0.24, y=0.0, n=14):
    """Une frise de vagues qui déferlent, en laiton, entre deux filets de pierre."""
    if f.detail >= 2:
        return
    f.matiere("calcaire_lisse", "#FFFFFF")
    for zz in (z - h * 0.72, z + h * 0.86):
        f.boite(((x0 + x1) / 2, y - 0.05, zz), (x1 - x0, 0.11, 0.07), 0.01 if f.detail == 0 else 0, sans=("+y",))
    f.matiere("laiton", LAITON)
    w = (x1 - x0) / n
    m = np.array([(-0.10, -0.50), (0.30, -0.40), (0.68, 0.05), (0.80, 0.48), (0.58, 0.62), (0.36, 0.36), (0.46, 0.08), (0.62, 0.16)])
    for k in range(n):
        q = [(x0 + w * (k + a * 0.98), y - 0.045, z + h * b) for a, b in (m if f.detail == 0 else m[:5])]
        f.tube(q, np.linspace(0.042, 0.020, len(q)), 5 if f.detail == 0 else 3, bouts=False, lisse=11 if f.detail == 0 else None)


def porte_de_coffre(f, x, z, r, y=0.0):
    """La porte ronde du coffre, rabattue contre la façade : tout son mécanisme est à la vue. Prise `Coffre`."""
    if f.detail >= 3:
        f.matiere("laiton", LAITON)
        f.polygone([(x + r * math.cos(a), y - 0.2, z + r * math.sin(a)) for a in np.arange(7) * TAU / 7])
        return
    n = {0: 28, 1: 24}.get(f.detail, 24)
    c = (x, y, z)
    f.matiere("laiton", LAITON)
    pr = [(r, 0), (r, 0.15), (r * 0.93, 0.21), (r * 0.85, 0.21), (r * 0.83, 0.14), (r * 0.56, 0.14), (r * 0.52, 0.22), (r * 0.30, 0.22), (r * 0.27, 0.16), (0, 0.16)]
    if f.detail < 2:                                           # l'acier bronzé autour, le laiton au cœur
        f.matiere("laiton", "#9A8A80")
        f.tour(pr[:7], n, c, base=kit.FACADE, seuil=30)
        f.matiere("laiton", LAITON)
        f.tour(pr[6:], n, c, base=kit.FACADE, seuil=30)
    else:
        f.tour([(r, 0), (r, 0.18), (0, 0.18)], n, c, base=kit.FACADE, seuil=30)
    if f.detail >= 2:
        return
    for k in range(8):                                         # les pênes sortis
        a = TAU * (k + 0.5) / 8
        u = np.array([math.cos(a), 0, math.sin(a)])
        f.matiere("laiton", LAITON)
        f.tube([np.array(c) + u * r * 0.60 + (0, -0.19, 0), np.array(c) + u * (r + 0.09) + (0, -0.10, 0)], [0.060, 0.050], 6 if f.detail == 0 else 4)
    f.matiere("laiton", "#C98F62")
    t = np.arange(17 if f.detail == 0 else 9)
    t = t / (len(t) - 1) * TAU
    f.tube(np.stack([x + r * 0.42 * np.cos(t), np.full(len(t), y - 0.40), z + r * 0.42 * np.sin(t)], 1), 0.038, 5, bouts=False)
    f.tour([(0.13, 0.16), (0.10, 0.40), (0.13, 0.42), (0.10, 0.48), (0, 0.50)], 9, c, base=kit.FACADE)
    for k in range(5):
        a = TAU * k / 5 + 0.3
        f.tube([(x + 0.08 * math.cos(a), y - 0.40, z + 0.08 * math.sin(a)), (x + r * 0.42 * math.cos(a), y - 0.40, z + r * 0.42 * math.sin(a))], 0.026, 4, bouts=False)
    if f.detail == 0:
        f.matiere("laiton", LAITON)
        for k in range(12):
            a = TAU * k / 12
            f.tour([(0.045, 0), (0.030, 0.03), (0, 0.04)], 5, (x + r * 0.70 * math.cos(a), y - 0.14, z + r * 0.70 * math.sin(a)), base=kit.FACADE)
    f.prise("Coffre", (x, y - 0.40, z))


def maregraphe(f, x, z0, z1, y=-0.20, niveau=0.62, r=0.15):
    """Le marégraphe : une colonne de verre cerclée de laiton ; l'eau y monte et descend avec la marée. Prise `Maree`."""
    if f.detail >= 3:
        return
    zm = z0 + (z1 - z0) * niveau
    n = 10
    f.matiere("verre_chaud", lineaire("#5FA8B8"))
    f.tour([(r, z0), (r, zm)], n, (x, y, 0))
    f.matiere("verre_froid")
    f.tour([(r, zm), (r, z1)], n, (x, y, 0))
    if f.detail >= 2:
        return
    f.matiere("laiton", LAITON)
    f.tour([(r * 1.5, z0 - 0.22), (r * 1.7, z0 - 0.12), (r * 1.15, z0 + 0.03), (r * 1.15, z0 + 0.10)], n, (x, y, 0))
    f.tour([(r * 1.15, z1 - 0.10), (r * 1.2, z1), (r * 1.7, z1 + 0.08), (r * 0.7, z1 + 0.22), (0, z1 + 0.48)], n, (x, y, 0))
    m = round((z1 - z0) / 0.62)
    for k in range(1, m):
        z = z0 + (z1 - z0) * k / m
        f.tour([(r * 1.10, z - 0.028), (r * 1.24, z), (r * 1.10, z + 0.028)], n if f.detail == 0 else 6, (x, y, 0))
        if f.detail == 0 and k % 2 == 0:
            f.boite((x, y / 2 + 0.05, z), (0.05, abs(y) - 0.1, 0.05), sans=("+y",))
    if f.detail == 0:                                          # le flotteur et sa graduation
        f.matiere("crepi", GARANCE)
        f.tour([(0, zm - 0.10), (r * 0.8, zm), (0, zm + 0.10)], 6, (x, y - r * 0.42, 0))
        f.matiere("calcaire_lisse")
        f.boite((x + r + 0.16, -0.0375, (z0 + z1) / 2), (0.22, 0.075, z1 - z0), 0.01, sans=("+y",))
        f.matiere("bois_sombre", "#6A5A50")
        for k in range(2 * m):
            f.boite((x + r + 0.12, -0.079, z0 + (z1 - z0) * (k + 0.5) / (2 * m)), (0.10 if k % 2 else 0.15, 0.012, 0.022), sans=("+y",))
    f.prise("Maree", (x, y, zm))


def _moulure(f, z, x, y0, y1, h=0.22, avance=0.16, teinte=None, matiere="calcaire_lisse"):
    """Un bandeau mouluré qui fait le tour des trois côtés visibles."""
    if f.detail >= 3:
        return
    f.matiere(matiere, teinte)
    if f.detail == 2:
        f.boite((0, (y0 + y1) / 2, z), (2 * x + 2 * avance, y1 - y0 + 2 * avance, h), sans=("-z", "+z"))
        return
    kit.moulure(f, [(-x, y1, z), (-x, y0, z), (x, y0, z), (x, y1, z)], h, avance, matiere, teinte)


def comptoir(d):
    """Le Comptoir des Marées : une banque de pierre, sa porte de coffre grande ouverte, une coquille au fronton et le niveau de la mer sur la façade."""
    f = Maison("SM_AEL_OST_Comptoir", d, 902, style(toits=TOITS["E"], portes=(NUIT,), socle="#93A6BC", pierre="#FFFBF2"), garde=("calcaire_lisse", "enseignes") if d < 2 else (), l=8.16, p=7.78)
    t, pierre = TOITS["E"], "#D9DEE6"
    toit = Toit(8.56, 8.30, 2.75, 6.35, [(0, 1.0), (0.22, 0.86), (0.48, 0.60), (0.72, 0.30), (0.88, 0.11), (1.0, 0.03)], 2.1, jour=(-1.52, 1.52, -3.0))
    murs(f, -3.94, 3.94, -3.42, 3.50, 0, 3.3, "calcaire_taille", pierre, haut=0.8)
    murs(f, -3.88, 3.88, -3.36, 3.46, 3.2, 6.42, "calcaire_lisse", "#FBF3E4", haut=0.72, toit=toit, n=12)
    with f.mur("rue", 3.42):
        socle(f, -3.94, 3.94, 0.62, 0.12, libre=[(-1.72, 1.72)])
        # Le portail rond ; derrière, la porte de tous les jours.
        f.matiere("bois_sombre", "#E2CDBE")
        f.polygone([(1.46 * math.cos(a), -0.03, 1.42 + 1.46 * math.sin(a)) for a in np.linspace(math.radians(-15), math.radians(195), 17 if d < 2 else 9)] + [(-1.40, -0.03, 0), (1.40, -0.03, 0)])
        arche(f, 0, 1.42, 1.42, 0.40, 0.34, pied=0.0, n=18, matiere="calcaire_lisse", collier=False, clef=False)
        coquille(f, 0, 2.86, 0.44, -0.40, 7, 0.16)
        porte(f, 0, -0.05, 1.20, 2.10, teinte=NUIT, lampe=0, montant=0.12)
        if d < 2:
            eventail(f, 0, 1.42, 1.06, 1.36, 8, y=-0.05, a0=18, a1=162, bois=d == 0, l=0.05)
            f.matiere("laiton", LAITON)
            for s in (-1, 1):                                  # les gonds du coffre
                f.boite((1.74, -0.18, 1.55 + s * 0.55), (0.50, 0.16, 0.16), 0.02)
        porte_de_coffre(f, 2.86, 1.55, 1.02, -0.02)
        maregraphe(f, -3.30, 0.95, 5.75)
        for x in (-2.20,):
            fenetre(f, x, 1.05, 0.85, 1.55, chaud=True, voussure=1.0, petits=(2, 3), appui=False)
            encadrement(f, x, 1.05, 0.99, 1.62, 1.0, ep=0.11)
        applique(f, (-1.98 + 0.50, -0.12, 2.86), 0.50)
        applique(f, (1.98 - 0.50, -0.12, 2.86), 0.50)
    _moulure(f, 3.30, 3.94, -3.42, 3.46, 0.26, 0.17)
    with f.mur("rue", 3.36):
        vagues(f, -3.80, 3.80, 3.72, 0.26, 0.0, 15)
        for s in (-1, 1):
            fenetre(f, s * 2.25, 4.12, 1.15, 1.45, chaud=True, voussure=0.0, petits=(3, 3), appui=False)
            encadrement(f, s * 2.25, 4.12, 1.29, 1.52, 0.0, ep=0.12, cle=False)
            coquille(f, s * 2.25, 5.78, 0.62, -0.02, 7, 0.16)
        for x in (-3.74, 3.74):                                 # les pilastres d'angle
            if d < 2:
                f.matiere("calcaire_lisse", "#FFFFFF")
                f.boite((x, -0.06, 5.10), (0.30, 0.14, 2.24), 0.016, fil="z", sans=("+y", "+z", "-z"))
                f.boite((x, -0.08, 6.18), (0.42, 0.20, 0.16), 0.02, haut=(1.12, 1.1), sans=("+y",))
    # L'avant-corps du milieu porte l'enseigne ; il coupe l'avant-toit et finit en coquille.
    if d < 3:
        f.matiere("calcaire_lisse", "#FBF3E4")
        f.boite((0, -3.27, 5.28), (2.72, 0.74, 3.36), 0.03 if d == 0 else 0, fil="z", sans=("-z", "+z", "+y"))
        f.boite((0, -3.30, 6.93), (3.00, 0.94, 0.14), 0.03 if d == 0 else 0, haut=(1.05, 1.08))
        f.matiere("calcaire_lisse", "#FFFFFF")
        f.boite((0, -3.30, 7.08), (3.30, 1.08, 0.18), 0.04 if d == 0 else 0, sans=("-z",) if d else ())
    if d < 2:
        for s in (-1, 1):                                      # deux piles, deux consoles
            f.boite((s * 1.22, -3.67, 5.20), (0.26, 0.10, 2.90), 0.016 if d == 0 else 0, fil="z", sans=("+y", "+z"))
            f.boite((s * 1.22, -3.68, 6.72), (0.36, 0.18, 0.22), 0.02 if d == 0 else 0, haut=(1.15, 1.2), sans=("+y",))
    if d < 3:
        f.matiere("laiton", LAITON)
        f.boite((0, -3.68, 5.12), (1.86, 0.10, 1.86), 0.02 if d == 0 else 0, sans=("+y",))
        f.matiere("enseignes")
        f.carton((0, -3.738, 5.12), 1.68, 1.68, kit.case("banque"))
    if d == 0:
        f.matiere("calcaire_lisse", "#FFFFFF")
        f.boite((0, -3.70, 6.30), (2.10, 0.10, 0.07), 0.01, sans=("+y",))
        for k in range(9):                                     # des perles sous la corniche
            f.tour([(0, 0), (0.07, 0.03), (0.055, 0.08), (0, 0.10)], 6, (-0.88 + 0.22 * k, -3.64, 6.52), base=kit.FACADE)
    _moulure(f, 6.40, 3.88, -3.36, 3.46, 0.30, 0.30)
    toit.couvrir(f, t, (0.50, 0.50), dos=(0.60, 0.58))
    coquille(f, 0, 7.10, 1.86, -3.36, 11, 0.44, perle=True, dos=True)
    for s in (-1, 1):
        if d < 2:
            f.matiere("calcaire_lisse", "#FFFFFF")
            f.tour([(0.20, 0), (0.24, 0.10), (0.14, 0.20), (0.27, 0.42), (0.27, 0.58), (0.10, 0.80), (0, 0.95)], 9, (s * 1.44, -3.62, 7.15))
    # Le petit phare des marées sur le faîte.
    zf = toit.haut(0, 0.6)
    cabine(f, 0, 0.6, zf - 0.35, zf + 1.15, 0.78, 6 if d < 3 else 4, 0.62, 0.12, corps="#FBF3E4", petits=(1, 1))
    cone(f, (0, 0.6, zf + 1.13), 1.02, 1.05, t, (0.38, 0.34), cotes=6, tour0=-math.pi / 2 - math.pi / 6, loin=((6, 1), (6, 1), (4, 1)))
    souche(f, (-2.0, 1.9, toit.haut(-2.0, 1.9) - 0.4), 1.7, 0.75)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 3.94), f.sobre():
            fenetre(f, 0.8, 1.2, 0.8, 1.3, chaud=True, petits=(2, 2))
        with f.mur(cote_, 3.88), f.sobre():
            for x in (-1.6, 1.6):
                fenetre(f, x, 4.2, 0.9, 1.4, petits=(2, 2))
    f.l = 7.9
    arriere(f, 3.50, porte_=1.8, fenetres=(-0.3,), abri=None, teinte=CANARD)
    f.l = 8.16
    with f.mur("jardin", 3.46), f.sobre():
        for x in (-2.4, 0, 2.4):
            fenetre(f, x, 4.15, 0.95, 1.40, petits=(2, 2))
    if d == 0:                                                 # deux coffres et la balance du changeur près de la porte
        malle(f, (-2.62, -3.72, 0), (0.70, 0.30, 0.40), tour=0, teinte=CUIR)
    solide(f, -4.02, 4.02, -3.72, 3.55, 3.2, 0.30, porte=2.4, haut=6.5, avance=0.0)
    coiffe(f, toit)
    f.volume((0, -3.35, 7.9), (3.6, 0.9, 2.2))
    return f.finir()


# ------------------------------------------------------------------------------------------------ Le Bureau des logements
def maquette(f, x, z, l=0.95, h=0.80, prof=0.34, y=0.0, teinte=CREME, toit=0, genre=0):
    """Une petite maison accrochée à la façade, lumière comprise : le modèle à taille d'oiseau de ce que le bureau loue."""
    if f.detail >= 2:
        if f.detail == 2:
            f.matiere("tuile", ("#3E6A78", "#5A6A88", "#7A5E72", "#5E8A7A")[toit % 4])
            f.boite((x, y - prof / 2, z + h * 0.9), (l * 1.1, prof, h * 0.5), haut=(0.1, 1), sans=("+y", "-z"))
            f.matiere("crepi", teinte)
            f.boite((x, y - prof / 2, z + h * 0.32), (l * 0.9, prof, h * 0.64), sans=("+y", "+z"))
        return
    tuiles = TOITS["ABGEDC"[toit % 6]]
    corps = h * (0.62 if genre != 2 else 0.80)
    with f.repere((x, y, z)):
        f.matiere("bois_sombre")
        f.boite((0, -prof / 2, -0.03), (l * 1.06, prof, 0.06), sans=("+y",))
        f.matiere("crepi", teinte)
        f.boite((0, -prof * 0.46, corps / 2), (l * 0.86, prof * 0.92, corps), sans=("+y", "-z"))
        f.matiere("tuile", tuiles[0])
        e = h - corps + (0.10 if genre == 1 else 0.0)
        if genre == 1:                                         # le pignon sur rue
            f.polygone([(-l * 0.43, -prof * 0.92, corps), (l * 0.43, -prof * 0.92, corps), (0, -prof * 0.92, corps + e * 0.9)])
            f.lots[-1][3][..., :3] = lineaire(teinte) * 0.95
            f.lots[-1] = (*f.lots[-1][:4], f.noms.index("crepi"))
            for s in (-1, 1):
                q = [(s * l * 0.52, -prof * 1.06, corps - 0.05), (s * l * 0.52, 0, corps - 0.05), (0, 0, corps + e), (0, -prof * 1.06, corps + e)]
                f.polygone(q if s > 0 else q[::-1])
                w = [(a, b, c + 0.045) for a, b, c in q]
                f.polygone([q[0], w[0], w[3], q[3]] if s > 0 else [q[3], w[3], w[0], q[0]])
                f.polygone(w if s > 0 else w[::-1])
                f.polygone([(a, b, c - 0.004) for a, b, c in (q[::-1] if s > 0 else q)])
        else:                                                  # le versant sur rue, bombé ou droit
            r = [(0, corps + e), (-prof * 0.55, corps + e * 0.86), (-prof * 0.95, corps + e * 0.42), (-prof * 1.12, corps - 0.05)] if genre == 0 else [(0, corps + e), (-prof * 1.10, corps - 0.03)]
            for (a, za), (b, zb) in zip(r[:-1], r[1:]):
                f.polygone([(-l * 0.52, b, zb), (l * 0.52, b, zb), (l * 0.52, a, za), (-l * 0.52, a, za)])
            a, b = r[-2], r[-1]                                # le dessous de l'avant-toit
            f.matiere("bois_sombre")
            f.polygone([(-l * 0.52, 0, corps - 0.055), (l * 0.52, 0, corps - 0.055), (l * 0.52, b[0], b[1] - 0.004), (-l * 0.52, b[0], b[1] - 0.004)])
            for s in (-1, 1):
                f.matiere("tuile", tuiles[-1])
                q = [(s * l * 0.52, 0.0, corps - 0.055)] + [(s * l * 0.52, a, c) for a, c in r]
                f.polygone(q if s > 0 else q[::-1])
        f.matiere("verre_chaud", kit.melange(f, LUEURS))
        if genre == 2:
            for zz in (0.18, 0.52):
                for k in (-1, 1):
                    f.polygone([(k * l * 0.2 + a * l, -prof * 0.93, corps * (zz + b)) for a, b in ((-0.10, 0), (0.10, 0), (0.10, 0.26), (-0.10, 0.26))])
        else:
            for k in (-1, 1):
                f.polygone([(k * l * 0.24 + a * l, -prof * 0.93, corps * (0.34 + b)) for a, b in ((-0.09, 0), (0.09, 0), (0.09, 0.42), (-0.09, 0.42))])
        if f.detail == 0:
            f.matiere("crepi", kit.melange(f, (LIE, NUIT, SAUGE, OCRE)))
            f.polygone([(a * l, -prof * 0.93, corps * b) for a, b in ((-0.07, 0), (0.07, 0), (0.07, 0.46), (-0.07, 0.46))])
            f.matiere("calcaire_taille", f.s.socle)
            f.boite((l * 0.24, -prof * 0.35, corps + e * 0.95), (0.09, 0.09, e * 0.8), sans=("-z", "+y"))


def cle(f, x, z, h=0.42, y=0.0, teinte=None, ep=0.03):
    """Une clé pendue par son anneau. (x, z) : l'anneau."""
    if f.detail:
        return
    r = h * 0.20
    rond = lambda q: [(x + q * math.cos(a), z + q * math.sin(a)) for a in np.arange(8) * TAU / 8 + TAU / 16]
    f.matiere("laiton", teinte or LAITON)
    f.prisme(rond(r), 0, ep, 0, trous=[rond(r * 0.55)], base=kit.FACADE, centre=(0, y, 0), sans=("bas", "cotes"))
    f.boite((x, y - ep / 2, z - r - h * 0.36), (h * 0.10, ep, h * 0.72), sans=("+y", "+z"))
    for k in (0.62, 0.90):
        f.boite((x + h * 0.11, y - ep / 2, z - r - h * 0.72 * k), (h * 0.14, ep, h * 0.09), sans=("+y", "-x"))


def _grande_cle(f, x, z0, z1, y=0.0):
    """La clé de la ville : son anneau est une maison. Elle descend sur deux étages."""
    if f.detail >= 3:
        return
    h = z1 - z0
    f.matiere("laiton", LAITON)
    w = h * 0.24
    toit_ = [(-w, 0), (w, 0), (w, w * 1.15), (w * 1.28, w * 1.15), (0, w * 2.35), (-w * 1.28, w * 1.15), (-w, w * 1.15)]
    trou = [(-w * 0.55, w * 0.38), (w * 0.55, w * 0.38), (w * 0.55, w * 1.20), (0, w * 1.72), (-w * 0.55, w * 1.20)]
    f.prisme(toit_, 0, 0.12, 0.018 if f.detail == 0 else 0, trous=[trou], base=kit.FACADE, centre=(x, y, z1 - w * 2.35), sans=("bas",))
    f.matiere("verre_chaud", "#FFE2BC")
    f.prisme(trou, 0, 0.05, base=kit.FACADE, centre=(x, y, z1 - w * 2.35), sans=("bas", "cotes"))
    if f.detail >= 2:
        f.matiere("laiton", LAITON)
        f.boite((x, y - 0.06, (z0 + z1 - w * 2.35) / 2), (0.16, 0.12, h - w * 2.35), sans=("+y",))
        return
    f.matiere("laiton", LAITON)
    b = h - w * 2.35
    f.tour([(0.02, 0), (0.09, 0.03), (0.09, b * 0.86), (0.15, b * 0.90), (0.10, b * 0.95), (0.17, b)], 9, (x, y - 0.09, z0))
    for zz, r in ((z0 + b * 0.62, 0.030), (z1 - w * 0.32, 0.036)):         # deux corbeaux de laiton la portent
        f.tube([(x, 0, zz), (x, y - 0.03, zz)], r, 6, bouts=False)
    for zz, lo in ((0.10, 0.46), (0.24, 0.32), (0.36, 0.40)):
        f.boite((x + lo / 2 + 0.05, y - 0.09, z0 + b * zz), (lo, 0.09, 0.13), 0.012 if f.detail == 0 else 0)


def logements(d):
    """Le Bureau des logements : une façade de petites maisons et de clés ; sur le toit, trois vraies petites maisons de trois couleurs."""
    f = Maison("SM_AEL_OST_Logements", d, 903, style(toits=TOITS["B"], portes=(SAUGE,), enduits=("#F4E0C0",)), garde=("feuillage", "enseignes"), l=9.29, p=7.97, h=9.3)
    mur = f.s.enduits[0]
    toit = Toit(9.72, 8.80, 2.6, 9.3, "brise", y=0.10)
    murs(f, -4.50, 4.50, -3.50, 3.50, 0, 3.0, teinte=mur, haut=0.55)
    with f.mur("rue", 3.50):
        socle(f, -4.50, 4.50, 0.85, libre=[(-0.80, 0.80)])
        porte(f, teinte=SAUGE, lampe=0)
        _guichet(f, -2.90, 2.30, z=1.02, volet=NUIT, avance=0.42)
        # Le tableau des annonces : des petits papiers, et une loupe pour les lire.
        if d < 2:
            f.matiere("bois_sombre")
            f.boite((2.90, -0.05, 1.75), (2.40, 0.10, 1.40), 0.014, sans=("+y",))
            f.matiere("crepi", "#7E8F78")
            f.polygone([(1.80, -0.104, 1.15), (4.00, -0.104, 1.15), (4.00, -0.104, 2.35), (1.80, -0.104, 2.35)])
        if d == 0:
            for k in range(17):
                px, pz, a = 2.02 + 0.36 * (k % 6) + f.alea.uniform(-0.05, 0.05), 1.36 + 0.40 * (k // 6) + f.alea.uniform(-0.05, 0.05), f.alea.uniform(-9, 9)
                f.matiere("crepi", kit.melange(f, ("#FFF8E8", "#F2E3C0", "#E4D2D0", "#D5E0DC")))
                with f.repere((px, -0.108 - 0.002 * (k % 3), pz), base=incline(a)):
                    f.polygone([(-0.13, 0, -0.17), (0.13, 0, -0.17), (0.13, 0, 0.17), (-0.13, 0, 0.17)])
                    f.matiere("crepi", kit.melange(f, (LIE, NUIT, SAUGE, OCRE)))
                    f.polygone([(-0.07, -0.002, -0.02), (0.07, -0.002, -0.02), (0.07, -0.002, 0.05), (0, -0.002, 0.12), (-0.07, -0.002, 0.05)])
        # Le porche en forme de maison.
        if d < 2:
            f.matiere("bois_sombre")
            for s in (-1, 1):
                poteau(f, s * 1.20, 0, 2.78, 0.15, -0.26, collier=(1.9,))
                f.matiere("bois_sombre")
                f.poutre((s * 1.44, -0.24, 2.70), (0, -0.24, 3.62), 0.34, 0.12, 0.012, dessus=(-s * 0.7, 0, 0.7))
            for s in (-1, 1):
                applique(f, (s * 1.46, 0, 2.02), 0.42)
    if d < 2:
        plafond(f, -4.55, 4.55, -3.86, -3.48, 2.96)
    y1 = 3.84
    murs(f, -4.55, 4.55, -y1, 3.70, 2.95, 9.3, teinte=mur, haut=0.7, toit=toit, n=12)
    with f.mur("rue", y1):
        # Les râteliers à clés : une planche sous chaque étage, une clé par logement.
        for z in (3.18, 6.22):
            for a, b in ((-4.6, -1.35), (1.35, 4.6)) if z < 4 else ((-4.6, 4.6),):
                sabliere(f, a, b, z, 0.30, 0.18, -0.03)
            if d == 0:
                for k in range(23):
                    x = -4.3 + 0.39 * k
                    if (z > 4 or abs(x) > 1.5) and f.alea.random() < 0.86:
                        cle(f, x, z - 0.04, f.alea.uniform(0.34, 0.48), -0.13, kit.melange(f, (LAITON, "#D9C7A0", "#C98F62")))
        pans(f, (-4.46, 4.46), 3.30, 9.36, ".", sablieres=(False, True))
        for x, z, l in ((-2.95, 4.05, 1.15), (2.95, 4.05, 1.15), (-1.55, 7.05, 1.05), (1.55, 7.05, 1.05)):
            fenetre(f, x, z, l, 1.45, chaud=(x, z) != (2.95, 4.05), voussure=0.35, petits=(3, 3), bac=z < 5)
        # Les maquettes, accrochées comme des nichoirs dans les vides.
        teintes = (CREME, "#E9C8A0", "#C9D3CE", "#E3B9A0", "#D8CFB4", "#B9C4D0")
        places = [(-4.00, 5.05, 0.74, 0.92, 2), (-1.80, 3.62, 0.76, 0.72, 0), (-1.80, 4.86, 0.76, 0.84, 1), (1.80, 3.60, 0.76, 0.84, 1), (1.80, 4.86, 0.78, 0.74, 0),
                  (4.00, 4.02, 0.74, 0.76, 0), (4.00, 5.06, 0.74, 0.86, 1), (-4.00, 3.80, 0.74, 0.82, 1), (-3.72, 6.86, 1.05, 0.88, 0), (-2.70, 7.62, 0.74, 0.92, 1), (-3.78, 8.06, 0.90, 0.92, 1),
                  (0.0, 7.12, 0.88, 0.84, 1), (0.0, 8.22, 0.84, 0.84, 2), (2.70, 6.80, 0.74, 0.90, 2), (3.74, 6.96, 0.92, 0.84, 1), (2.72, 8.05, 0.78, 0.82, 0), (3.80, 8.10, 0.82, 0.90, 2)]
        for k, (x, z, l, h, g) in enumerate(places):
            maquette(f, x, z, l, h, 0.36, 0, teintes[k % 6], k, g)
        _grande_cle(f, 0, 4.72, 6.96, -0.19)
        if d < 3:
            f.matiere("bois_sombre")
            f.boite((0, -0.12, 4.02), (1.22, 0.24, 1.22), 0.014 if d == 0 else 0, sans=("+y",))
            f.matiere("enseignes")
            f.carton((0, -0.246, 4.02), 1.08, 1.08, kit.case("logement"))
    toit.couvrir(f, TOITS["B"], (0.56, 0.54), dos=(0.70, 0.66))
    # Trois petites maisons sur le toit, chacune sa couleur.
    for x, w, z, fl, mu, pal, ch in ((-2.96, 2.20, 10.75, 1.65, "#E9C8A0", "A", True), (0.0, 2.70, 11.60, 2.10, CREME, "C", True), (2.96, 2.20, 10.55, 1.75, "#C9D3CE", "G", False)):
        y0 = -3.62 if x else -3.70
        petit = Toit(4.7, w + 0.56, fl, z, "cloche" if x == 0 else "berceau" if x < 0 else "miche", x=x, y=-1.85, tour=90, cambre=0.18)
        murs(f, x - w / 2, x + w / 2, y0, 0.4, 9.4, z, teinte=mu, cotes="rdg", haut=0.7, toit=petit)
        with f.mur("rue", -y0, x=x):
            if x:
                fenetre(f, 0, 9.98 if x < 0 else 9.86, 0.85, 1.05, chaud=ch, voussure=1.0, petits=(2, 3), linge="deux")
            else:
                fenetre(f, -0.62, 10.28, 0.70, 1.05, chaud=True, voussure=1.0, petits=(2, 3))
                fenetre(f, 0.62, 10.28, 0.70, 1.05, chaud=False, voussure=1.0, petits=(2, 3))
                hublot(f, 0, 12.18, 0.36, chaud=True, leger=True, loin=False)
            pans(f, (-w / 2 + 0.09, w / 2 - 0.09), 9.72, z + 0.02, ".") if d < 2 else None
        petit.pignon(f, -y0, z, mu, "rue", portee=w, n=8)
        with f.sobre():
            petit.pignon(f, 0.35, z, mu, "jardin", portee=w, n=8)
        petit.couvrir(f, TOITS[pal], (0.46, 0.44), epis=x == 0, large=0.17, colliers=1.1)
        if d < 3:
            f.matiere("calcaire_taille", f.s.socle)
            zc = petit.haut(x + 0.62, -0.9)
            f.boite((x + 0.62, -0.9, zc + 0.25), (0.42, 0.42, 1.1), 0.02 if d == 0 else 0, sans=("-z",))
            f.matiere("cuivre_patine", "#C9A58A")
            f.tour([(0.12, 0), (0.09, 0.30), (0, 0.29)], 7, (x + 0.62, -0.9, zc + 0.80))
            f.prise("Fumee" if x == 0 else f"Fumee_{1 if x < 0 else 2:02d}", (x + 0.62, -0.9, zc + 1.15))
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.55), f.sobre():
            for z in (3.95, 7.0):
                fenetre(f, 0.6, z, 0.85, 1.25, petits=(2, 2))
            for z in (3.05, 6.15, 9.2):
                sabliere(f, *flanc(cote_, -3.8, 3.6), z, 0.22, 0.12)
            hublot(f, 0, 10.2, 0.45, chaud=True, leger=True)
    arriere(f, 3.50, porte_=-1.9, fenetres=(0.4,), abri=(1.7, 4.3), teinte=NUIT, prof=0.45, sous=(4.55, 3.70, 2.95))
    with f.mur("jardin", 3.70):
        with f.sobre():
            for z in (3.95, 7.05):
                for x in (-2.7, 0, 2.7):
                    fenetre(f, x, z, 0.95, 1.35, petits=(2, 2))
        for z in (3.05, 6.15):
            sabliere(f, -4.55, 4.55, z, 0.22, 0.12)
        linge(f, (0.5, -0.22, 5.6), (2.2, -0.22, 5.6), "tcs", bras=0)
    banc(f, (2.90, -3.80, 0), 1.35, dossier=False)
    plante(f, (1.55, -3.76, 0), dessin="fleur_jaune")
    solide(f, -4.60, 4.60, -3.98, 3.72, 2.95, 0.52, haut=9.3)
    coiffe(f, toit)
    f.volume((0, -1.7, 11.2), (8.6, 4.4, 2.6))
    return f.finir()


# ------------------------------------------------------------------------------------------------ Le Registre des guildes
def plume(f, base, bout, l=0.85, teinte="#F7EFE0", bord=GARANCE):
    """Une plume d'écriture haute comme une maison : le rachis, les barbes, une pointe de couleur."""
    base, bout = np.asarray(base, float), np.asarray(bout, float)
    n = {0: 14, 1: 8, 2: 6}.get(f.detail, 4)
    m = base + (bout - base) * 0.55 + np.array([-(bout - base)[2] * 0.10, 0, 0])
    q = lisser(np.array([base, m, bout]), n + 1)
    d = unitaire(np.gradient(q, axis=0))
    cote_ = unitaire(np.cross(d, (0, 1.0, 0)))
    t = np.linspace(0, 1, n + 1)
    w = l * np.clip((t - 0.24) / 0.20, 0, 1) ** 0.6 * np.clip((1.02 - t) / 0.42, 0, 1) ** 0.55
    for s, k in ((1, 1.0), (-1, 0.72)):
        for i in range(n):
            if w[i + 1] < 1e-3 and w[i] < 1e-3:                # le tuyau nu
                continue
            c = bord if t[i] > 0.74 else teinte
            f.matiere("crepi", lineaire(c) * (1.0 if i % 2 else 0.93))
            a, b = q[i], q[i + 1]
            e = 0.10 if f.detail < 2 else 0.0                   # les barbes remontent vers la pointe
            a1, b1 = a + cote_[i] * s * w[i] * k + d[i] * e * 2 - (0, 0.10 * w[i], 0), b + cote_[i + 1] * s * w[i + 1] * k + d[i + 1] * e * 2 - (0, 0.10 * w[i + 1], 0)
            face = ([b, b1, a1, a] if s > 0 else [a, a1, b1, b]) if w[i] > 1e-3 else ([b, b1, a] if s > 0 else [a, b1, b])
            f.polygone(face).polygone([p + (0, 0.01, 0) for p in face[::-1]])
    f.matiere("laiton", LAITON)
    f.tube(q, np.linspace(0.075, 0.02, n + 1), 5 if f.detail < 2 else 3)


def livre(f, x, z, l=2.2, h=1.05, y=0.0):
    """Le grand registre, ouvert au fronton : deux pages bombées, des lignes, un ruban."""
    if f.detail >= 3:
        return
    m = {0: 6, 1: 3}.get(f.detail, 2)
    f.matiere("bois_sombre", "#C98F62")
    f.boite((x, y - 0.05, z), (l + 0.16, 0.10, h + 0.14), 0.015 if f.detail == 0 else 0, sans=("+y",))
    for s in (-1, 1):
        g = lambda t: (x + s * l / 2 * t, y - 0.12 - 0.17 * math.sin(math.pi * min(1.0, t * 0.92 + 0.10)) * (1 - 0.35 * t))
        for i in range(m):
            (xa, ya), (xb, yb) = g(i / m), g((i + 1) / m)
            f.matiere("crepi", lineaire("#FFF6E2") * (0.80 + 0.20 * (i + 0.5) / m))
            q = [(xa, ya, z - h / 2), (xb, yb, z - h / 2), (xb, yb, z + h / 2), (xa, ya, z + h / 2)]
            f.polygone(q if s > 0 else [q[1], q[0], q[3], q[2]])
            f.matiere("crepi", "#E4D6BC")
            f.polygone([(xa, ya, z + h / 2), (xb, yb, z + h / 2), (xb, y, z + h / 2), (xa, y, z + h / 2)] if s > 0 else [(xb, yb, z + h / 2), (xa, ya, z + h / 2), (xa, y, z + h / 2), (xb, y, z + h / 2)])
            if f.detail == 0 and 0 < i < m - 1:
                f.matiere("bois_sombre", "#6A5A50")
                for k in range(6):
                    zz = z + h * (0.36 - 0.135 * k)
                    q = [(xa, ya - 0.004, zz - 0.012), (xb, yb - 0.004, zz - 0.012), (xb, yb - 0.004, zz + 0.012), (xa, ya - 0.004, zz + 0.012)]
                    if not (k == 5 and i > 2):
                        f.polygone(q if s > 0 else [q[1], q[0], q[3], q[2]])
    if f.detail < 2:
        f.matiere("crepi", GARANCE)
        f.boite((x + 0.05, y - 0.16, z - h * 0.58), (0.11, 0.03, h * 0.42))


def guildes(d):
    """Le Registre des guildes : quatre bannières, un balcon d'apparat, le registre ouvert au fronton, l'encrier et sa plume sur le toit."""
    f = Maison("SM_AEL_OST_Guildes", d, 904, style(toits=TOITS["D"], portes=(LIE,), enduits=("#F7E8CE",)), garde=("toile", "enseignes"), l=9.19, p=8.06)
    mur, t = f.s.enduits[0], TOITS["D"]
    toit = Toit(9.62, 8.96, 3.55, 6.3, "cloche", 1.9)
    murs(f, -4.45, 4.45, -3.52, 3.55, 0, 3.0, "calcaire_taille", "#C9D2DE", haut=0.6)
    with f.mur("rue", 3.52):
        socle(f, -4.45, 4.45, 0.75, 0.12, libre=[(-1.35, 1.35)])
        arche(f, 0, 1.62, 0.98, 0.34, 0.30, pied=0.0, n=14, matiere="calcaire_taille", teinte="#FFFFFF", collier=False)
        porte(f, 0, -0.02, 1.45, 2.20, teinte=LIE, lampe=0, montant=0.14, voussure=1.0)
        for s in (-1, 1):
            applique(f, (s * 1.42, -0.10, 2.10), 0.50)
            fenetre(f, s * 2.95, 0.98, 1.55, 1.55, chaud=True, voussure=1.0, petits=(4, 3), appui=False)
            encadrement(f, s * 2.95, 0.98, 1.69, 1.62, 1.0, ep=0.12)
    murs(f, -4.50, 4.50, -3.72, 3.70, 2.95, 6.35, teinte=mur, haut=0.65, toit=toit, n=14)
    if d < 2:
        plafond(f, -4.5, 4.5, -3.73, -3.50, 2.97)
    with f.mur("rue", 3.72):
        sabliere(f, -4.58, 4.58, 3.08, 0.30, 0.20, -0.03)
        pans(f, (-4.41, -2.32, 2.32, 4.41), 3.22, 6.36, "...", sablieres=(False, True))
        # Le balcon d'apparat, sur quatre consoles sculptées.
        fenetre(f, 0, 3.52, 1.70, 2.35, chaud=True, voussure=1.0, petits=(4, 4), appui=False, linge="deux")
        for s in (-1, 1):
            fenetre(f, s * 1.62, 3.52, 0.78, 1.90, chaud=True, voussure=1.0, petits=(2, 4), appui=False)
        if d < 3:
            f.matiere("bois_sombre")
            f.boite((0, -0.41, 3.40), (4.50, 0.82, 0.18), 0.025 if d == 0 else 0, fil="x", sans=("+y",))
            rambarde(f, [(-2.18, -0.04, 3.49), (-2.18, -0.74, 3.49), (2.18, -0.74, 3.49), (2.18, -0.04, 3.49)], 0.95, "plein", 1.09, teinte="#FFFFFF")
            for x in (-1.95, -1.30, 1.30, 1.95):
                aisselier(f, x, 3.31, 0.66, 1.0 if abs(x) > 1.5 else 0.7, l=0.17, pied=False)
            f.matiere("bois_sombre")
            if d < 2:
                f.boite((0, -0.80, 4.02), (1.26, 0.06, 1.26), 0.014, sans=("+y",))
            f.matiere("enseignes")
            f.carton((0, -0.836, 4.02), 1.12, 1.12, kit.case("guilde"))
        for x, l, h, c, e in ((-4.06, 0.74, 3.30, INDIGO, "etoile"), (-2.96, 0.92, 2.55, GARANCE, "caravane"), (2.96, 0.92, 2.55, "#5E7A62", "vague"), (4.06, 0.74, 3.30, OCRE, "courrier")):
            if d < 3:
                kit.banniere(f, f.s, (x, -0.26, 6.10), l, h, e, c, vent=0.05)
                if d < 2:                                      # la tringle repose sur deux corbeaux
                    f.matiere("laiton", LAITON)
                    for s in (-1, 1):
                        f.tube([(x + s * l * 0.52, 0, 6.02), (x + s * l * 0.52, -0.26, 6.10)], 0.020, 4, bouts=False)
            else:
                f.matiere("toile", c)
                f.polygone([(x - l / 2, -0.1, 6.1 - h), (x + l / 2, -0.1, 6.1 - h), (x + l / 2, -0.1, 6.1), (x - l / 2, -0.1, 6.1)])
    # Le fronton au grand registre.
    fr = Toit(4.4, 5.15, 2.35, 6.75, "cloche", y=-2.32, tour=90, cambre=0.25)
    murs(f, -2.15, 2.15, -3.95, -1.2, 6.2, 6.95, teinte=mur, cotes="rdg", haut=0.8, toit=fr)
    fr.pignon(f, 3.95, 6.95, mur, "rue", portee=4.30, n=14)
    fr.couvrir(f, t, (0.48, 0.46), large=0.22, colliers=1.0, epis="avant")
    with f.mur("rue", 3.95):
        livre(f, 0, 7.06, 2.35, 1.05)
        if d < 2:
            sabliere(f, -2.2, 2.2, 6.36, 0.22, 0.18)
        hublot(f, 0, 8.18, 0.33, chaud=True, leger=d > 0)
    toit.couvrir(f, t, (0.52, 0.52), dos=(0.64, 0.62))
    # L'encrier : un tambour éclairé, une bouteille de verre sombre, et la plume.
    ex, ey = 2.62, 0.35
    ze = toit.haut(ex, ey - 1.0)
    cabine(f, ex, ey, ze - 0.3, ze + 1.35, 1.28, 8 if d < 3 else 5, 0.75, 0.16, corps=LIE, petits=(1, 2))
    f.matiere("verre_froid")
    f.tour([(1.22, 0), (1.34, 0.12), (1.34, 0.78), (1.10, 1.12), (0.52, 1.34), (0.46, 1.44)] if d < 2 else [(1.25, 0), (1.34, 0.78), (0.5, 1.4)], 16 if d < 2 else 14, (ex, ey, ze + 1.40))
    if d < 3:
        f.matiere("laiton", LAITON)
        f.tour([(1.36, -0.06), (1.40, 0.02), (1.36, 0.10)], 16 if d < 2 else 14, (ex, ey, ze + 1.38))
        f.tour([(0.46, 0), (0.60, 0.06), (0.60, 0.22), (0.48, 0.28), (0.40, 0.28), (0.38, 0.05)], 14, (ex, ey, ze + 2.80))
        f.matiere("fer_noir")
        f.tour([(0.40, 0.06), (0, 0.06)], 14, (ex, ey, ze + 2.80))     # l'encre
    if d < 2:
        kit.etoile(f, (ex, ey - 1.335, ze + 1.88), 0.36, relief=0.05)
    plume(f, (ex - 0.05, ey, ze + 2.4), (ex - 2.1, ey - 0.25, ze + 6.9), 0.82)
    souche(f, (-2.5, 2.0, toit.haut(-2.5, 2.0) - 0.4), 2.0, 0.75)
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.50), f.sobre():
            for x in (-1.6, 1.6):
                fenetre(f, x, 3.95, 0.9, 1.35, petits=(2, 2))
            sabliere(f, -3.6, 3.6, 3.06, 0.24, 0.12)
            sabliere(f, -3.6, 3.6, 6.24, 0.24, 0.12)
    arriere(f, 3.55, porte_=1.9, fenetres=(-0.3,), abri=(-4.2, -1.7), teinte=NUIT, prof=0.45, sous=(4.50, 3.70, 2.95))
    with f.mur("jardin", 3.70):
        with f.sobre():
            for x in (-2.7, 0, 2.7):
                fenetre(f, x, 3.95, 0.95, 1.35, petits=(2, 2))
        sabliere(f, -4.5, 4.5, 3.06, 0.24, 0.12)
    for s in (-1, 1):                                          # deux bornes de pierre à l'entrée
        if d < 2:
            f.matiere("calcaire_taille", "#FFFFFF")
            f.tour([(0.24, 0), (0.24, 0.16), (0.17, 0.24), (0.17, 0.72), (0.23, 0.80), (0.12, 0.98), (0, 1.02)], 8, (s * 1.72, -3.76, 0))
    solide(f, -4.52, 4.52, -3.90, 3.72, 2.95, 0.42, porte=2.6, haut=6.35)
    f.volume((0, -4.12, 3.95), (4.5, 0.82, 1.30))
    coiffe(f, toit)
    f.volume((ex, ey, ze + 1.6), (2.7, 2.7, 3.2))
    return f.finir()


# ------------------------------------------------------------------------------------------------ Le Marché de l'Heure
def balance(f, x, z, y, l=5.9, penche=4.0):
    """La balance du marché. Prises `Balance` (le couteau), `Plateau_00` et `Plateau_01`."""
    if f.detail >= 3:
        f.matiere("laiton", LAITON)
        f.boite((x, y, z), (l, 0.10, 0.22), sans=("+y",))
        return
    c = np.array([x, y, z])
    f.matiere("laiton", LAITON)
    n = {0: 13, 1: 7}.get(f.detail, 5)
    with f.repere(c, base=incline(penche)):
        u = np.linspace(-1, 1, n)
        f.tube(np.stack([u * l / 2, np.zeros(n), 0.16 - 0.30 * np.abs(u) ** 1.6 + 0.10 * np.abs(u) ** 6], 1), np.stack([0.16 - 0.10 * np.abs(u), 0.075 - 0.03 * np.abs(u)], 1)[:, ::-1], section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, haut=(0, 0, 1), seuil=40)
        if f.detail < 2:
            f.prisme([(0.09 * math.cos(a), -0.72 + 0.09 * math.sin(a)) for a in np.arange(3) * TAU / 3 - math.pi / 2] , 0, 0.03, 0, base=kit.FACADE, centre=(0, -0.10, 0))
            f.boite((0, -0.11, -0.35), (0.045, 0.03, 0.72))
    if f.detail < 2:
        f.tour([(0.26, 0), (0.26, 0.06), (0.16, 0.12), (0.10, 0.20), (0, 0.22)], 14, c - (0, 0.08, 0), base=kit.FACADE)
        kit.etoile(f, c - (0, 0.30, 0), 0.20) if f.detail == 0 else None
        a = np.radians(np.linspace(225, 315, 9))               # l'arc gradué du fléau
        f.tube(np.stack([x + 0.86 * np.cos(a), np.full(9, y - 0.05), z + 0.86 * np.sin(a)], 1), 0.025, 4, bouts=False)
    f.prise("Balance", c)
    s0, k0 = math.sin(math.radians(penche)), math.cos(math.radians(penche))
    for i, s in enumerate((-1, 1)):
        b = c + np.array([s * l / 2 * k0 * 0.985, 0, s * l / 2 * s0 - 0.05])
        zp = b[2] - 2.35
        f.matiere("laiton", LAITON)
        f.tour([(0, 0), (0.34, 0.04), (0.60, 0.18), (0.63, 0.24), (0.58, 0.22), (0.30, 0.09), (0, 0.06)] if f.detail < 2 else [(0, 0), (0.6, 0.2), (0, 0.2)], 16 if f.detail == 0 else 12, (b[0], y, zp))
        if f.detail < 2:
            for k in range(3):
                a = TAU * k / 3 + 0.5
                f.tube([b, (b[0] + 0.60 * math.cos(a), y + 0.60 * math.sin(a), zp + 0.23)], 0.014, 3, bouts=False)
            f.tour([(0, -0.08), (0.06, -0.03), (0.06, 0.03), (0, 0.08)], 6, b)
        if s < 0 and f.detail < 2:                             # d'un côté les fruits, de l'autre l'heure, en poids de laiton
            for k in range(11 if f.detail == 0 else 4):
                a, q = f.alea.uniform(0, TAU), 0.36 * math.sqrt(f.alea.random())
                f.matiere("tuile", ("#D96A4A", "#E0B24C", "#9FB86A")[k % 3])
                f.tour([(0, 0), (0.12, 0.07), (0.12, 0.15), (0, 0.22)], 6, (b[0] + q * math.cos(a), y + q * math.sin(a), zp + 0.10 + (0.16 if k > 6 else 0)))
        elif f.detail < 2:
            f.matiere("laiton", "#C98F62")
            for px, r in ((-0.20, 0.17), (0.18, 0.13)):
                f.tour([(r, 0), (r, r * 2.0), (r * 0.4, r * 2.2), (r * 0.5, r * 2.7), (0, r * 2.9)], 8, (b[0] + px, y, zp + 0.10))
        f.prise(f"Plateau_{i:02d}", (b[0], y, zp))


def etal(f, x0, x1, y0, y1, genre="fruits", toile=GARANCE):
    """Un étal en gradins sous l'arcade : cageots de fruits ou rouleaux d'étoffe, une nappe rayée devant."""
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", "#FFE2C4")
    p, l = (y1 - y0) / 3, x1 - x0
    for k in range(3):
        f.boite(((x0 + x1) / 2, y0 + p * (k + 0.5), (0.46 + 0.28 * k) / 2), (l, p, 0.46 + 0.28 * k), 0.012 if f.detail == 0 else 0, fil="x", sans=("-z", "+y"))
    m = 10                                                     # la nappe rayée, festonnée
    for k in range(m if f.detail == 0 else 0):
        a, b = x0 + l * k / m, x0 + l * (k + 1) / m
        f.matiere("toile", toile if k % 2 == 0 else "#F6EFDF")
        f.polygone([(a, y0 - 0.02, 0.17), ((a + b) / 2, y0 - 0.02, 0.10), (b, y0 - 0.02, 0.17), (b, y0 - 0.02, 0.475), (a, y0 - 0.02, 0.475)])
        f.polygone([(a, y0 - 0.02, 0.475), (b, y0 - 0.02, 0.475), (b, y0 + 0.10, 0.475), (a, y0 + 0.10, 0.475)])
    if f.detail:
        return
    n = max(2, round(l / 0.50))
    for k in range(3):
        for i in range(n):
            cx, cy, cz = x0 + l * (i + 0.5) / n, y0 + p * (k + 0.5) + 0.03, 0.47 + 0.28 * k
            if genre == "fruits":
                w, e = l / n * 0.88, p * 0.82
                f.matiere("bois_clair", "#D8B48C")
                f.boite((cx, cy, cz + 0.07), (w, e, 0.14), haut=(1.08, 1.05), sans=("-z", "+y"))
                f.matiere("crepi", ("#E0573A", "#F0B93C", "#9CC05A", "#C44E78", "#F08A34", "#7A4E8C")[(i * 2 + k * 3) % 6])
                for j in range(7):
                    a, q = TAU * j / 6, 0.0 if j == 6 else 1.0
                    f.tour([(0, 0), (0.085, 0.04), (0.090, 0.10), (0, 0.16)], 6, (cx + q * w * 0.30 * math.cos(a), cy + q * e * 0.28 * math.sin(a), cz + 0.10 + 0.07 * (1 - q)))
            else:
                f.matiere("crepi", ("#C9503E", "#46608E", "#E0A840", "#7E9C74", "#F2E8D2", "#8A5A78")[(i + 2 * k) % 6])
                f.tube([(cx, y0 + p * k + 0.03, cz + 0.13), (cx, y0 + p * (k + 1) - 0.03, cz + 0.13)], 0.135, 9)
                f.matiere("crepi", "#F6EFDF")
                f.polygone([(cx + 0.05 * math.cos(a), y0 + p * k + 0.027, cz + 0.13 + 0.05 * math.sin(a)) for a in np.arange(6) * TAU / 6])


def halle(d):
    """Le Marché de l'Heure : des arcades de pierre ouvertes sur les étals, une terrasse, et la balance qui pèse les heures."""
    f = Maison("SM_AEL_OST_Halle", d, 905, style(toits=TOITS["C"], portes=(CANARD,), enduits=("#F7E4C4",), toiles=("#A8483E", "#F1E8D6")), garde=("toile", "enseignes"), l=8.86, p=8.41, h=9.3)
    mur, t, pierre = f.s.enduits[0], TOITS["C"], "#C9D2DE"
    toit = Toit(9.28, 9.24, 2.85, 9.3, "miche", 1.7, 0.18, sourcils=[(0, 1.9, 0.75, -1)])
    yb = 0.35                                                  # le fond de la halle est à y = -0,35
    # La halle : murs latéraux, fond, sol, plafond de solives.
    murs(f, -4.28, 4.28, -3.98, 3.70, 0, 4.5, "calcaire_taille", pierre, haut=0.7, cotes="djg")
    if d < 3:
        with f.mur("rue", yb):
            f.matiere("crepi", mur)
            panneau(f, -4.0, 4.0, 0, 4.42, haut=0.5)
            porte(f, 0, 0, 1.45, 2.35, teinte=CANARD, lampe=1)
            for s in (-1, 1):
                fenetre(f, s * 2.65, 1.55, 1.50, 1.40, chaud=True, voussure=0.5, petits=(4, 3))
            for s in (-1, 1):
                horaires(f, s * 1.42, 1.25, 0.85, 1.05, dessin="horaires" if s < 0 else "reviens_vite", toitet=False)
        f.matiere("calcaire_taille", pierre, ombre=0.75)
        for s in (-1, 1):
            q = [(s * 4.0, -3.98, 0), (s * 4.0, -yb, 0), (s * 4.0, -yb, 4.42), (s * 4.0, -3.98, 4.42)]
            f.polygone(q if s < 0 else q[::-1])
        plafond(f, -4.05, 4.05, -3.98, -yb, 4.40, solives=0.72)
    else:
        f.matiere("crepi", "#5E4636")
        with f.mur("rue", 3.6):
            panneau(f, -4.2, 4.2, 0, 4.4)
        f.matiere("verre_chaud", "#D9A870")
        for x in (-2.8, 0, 2.8):
            f.polygone([(x - 0.9, -3.63, 0.6), (x + 0.9, -3.63, 0.6), (x + 0.9, -3.63, 3.0), (x - 0.9, -3.63, 3.0)])
    # Les piles et les arcs de pierre.
    with f.mur("rue", 4.18):
        for x in (-4.05, -1.52, 1.52, 4.05):
            f.matiere("calcaire_taille", "#FFFFFF" if d < 3 else pierre)
            f.boite((x, 0.24, 1.35), (0.52, 0.48, 2.7), 0.03 if d == 0 else 0, fil="z", sans=("-z", "+z")) if d < 3 else None
            if d < 2:
                f.boite((x, 0.24, 0.22), (0.66, 0.60, 0.44), 0.04, haut=(0.90, 0.90), sans=("-z",))
                f.boite((x, 0.24, 2.74), (0.64, 0.58, 0.16), 0.03, haut=(1.08, 1.06), sans=())
        for a, b in ((-3.79, -1.78), (-1.26, 1.26), (1.78, 3.79)):
            w, c = (b - a) / 2, (a + b) / 2
            m = {0: 11, 1: 7}.get(d, 5)
            if d < 3:
                f.matiere("calcaire_taille", pierre)
                bas = [(c + w * math.cos(k), 2.82 + min(w, 1.26) * math.sin(k)) for k in np.linspace(0, math.pi, m)]
                ga, gb = -4.28 if a < -3 else a - 0.26, 4.28 if b > 3 else b + 0.26
                f.prisme([(ga, 2.82), (ga, 4.55), (gb, 4.55), (gb, 2.82)] + bas, -0.46, 0.0, 0.014 if d == 0 else 0, base=kit.FACADE, sans=(), seuil=30)
            if d < 2:
                f.matiere("calcaire_taille", "#FFFFFF")
                f.boite((c, -0.04, 2.82 + min(w, 1.26) + 0.16), (0.30, 0.16, 0.46), 0.03, haut=(1.25, 1), sans=("+y",))
    if d < 3:
        _moulure(f, 4.62, 4.28, -4.18, 3.70, 0.26, 0.18, matiere="calcaire_taille", teinte="#FFFFFF")
        dalle(f, -4.36, 4.36, -4.30, -3.1, 4.76, 0.10, "bois_sombre", "#E2CDBE")
        rambarde(f, [(-4.30, -3.30, 4.76), (-4.30, -4.28, 4.76), (4.30, -4.28, 4.76), (4.30, -3.30, 4.76)], 0.72, "croix", 1.72)
    # Les étals.
    etal(f, -3.85, -1.75, -3.35, -1.85, "fruits")
    etal(f, 1.75, 3.85, -3.35, -1.85, "etoffes", INDIGO)
    for x, y, h, c in ((-3.3, -2.2, 0.62, "#C9503E"), (-2.85, -2.35, 0.50, "#E0A840"), (-2.4, -2.15, 0.58, "#7E9C74"), (2.3, -2.3, 0.70, "#46608E"), (3.35, -2.2, 0.62, "#C9503E")):
        if d == 0:                                             # paniers et étoffes pendus aux solives
            suspente(f, (x, y, 4.41), (x, y, 3.48 if x < 0 else 3.28 + h), 0.010)
            if x < 0:
                panier(f, (x, y, 3.05), 0.21, 0.24, c)
            else:
                f.matiere("toile", c)
                f.nappe(lambda u, v, x=x, y=y, h=h: (x + (u - 0.5) * 0.62, y + 0.05 * np.sin(u * 14), 3.28 + h - v * 0.95 + 0 * u), 8, 1, recto_verso=True)
    if d < 2:
        for x in (-2.75, 0, 2.75):
            kit.lanterne(f, (x, -2.7, 3.05), 0.62, suspendue=True, pompon=False)
            suspente(f, (x, -2.7, 3.6), (x, -2.7, 4.41), 0.012)
    for x, y, r in ((-3.55, -1.25, 0.30), (-2.95, -1.05, 0.26), (3.6, -1.2, 0.30)):
        tonneau(f, (x, y, 0), r, 0.78)
    for x, y in ((2.75, -1.10), (-2.2, -1.15)):
        caisse(f, (x, y, 0), (0.62, 0.52, 0.46))
    ballot(f, (2.75, -1.10, 0.46), 0.26, 0.40, ECRU)
    # Les étages, en retrait derrière la balance.
    y2 = 3.42
    murs(f, -4.28, 4.28, -y2, 3.70, 4.5, 9.42, teinte=mur, haut=0.65, toit=toit, n=14)
    with f.mur("rue", y2):
        pans(f, (-4.19, -2.95, -1.02, 1.02, 2.95, 4.19), 4.80, 7.05, "g...d", sablieres=(True, True))
        pans(f, (-4.19, -2.95, -1.02, 1.02, 2.95, 4.19), 7.05, 9.45, "g...d", sablieres=(False, True))
        for x in (-1.98, 0.0, 1.98):
            fenetre(f, x, 5.05 if x else 4.86, 1.25, 1.55 if x else 1.85, chaud=True, voussure=0.0, petits=(3, 3), appui=x != 0, linge="mi" if x < 0 else None)
            fenetre(f, x, 7.45, 1.25, 1.50, chaud=x != 1.98, voussure=0.7 if x else 1.0, petits=(3, 3))
        for x in (-4.1, -2.95, 2.95, 4.1):
            aisselier(f, x, 9.36, 1.05, 1.05, l=0.15, pied=False)
    # Le mât, l'enseigne et la balance.
    if d < 3:
        f.matiere("bois_sombre", "#FFFFFF")
        f.boite((0, -3.94, 6.62), (0.26, 0.26, 3.75), 0.03 if d == 0 else 0, fil="z", sans=("-z",))
        f.poutre((0, -3.4, 7.55), (0, -3.94, 8.1), 0.14, 0.14, 0.01) if d == 0 else None
        f.matiere("bois_sombre")
        f.boite((0, -4.12, 5.62), (1.36, 0.10, 1.36), 0.014 if d == 0 else 0)
        f.matiere("enseignes")
        f.carton((0, -4.176, 5.62), 1.20, 1.20, kit.case("marche"))
    balance(f, 0, 8.52, -4.02)
    toit.couvrir(f, t, (0.52, 0.52), dos=(0.62, 0.60), faitage=False)
    lanterneau(f, 0, 0.1, toit.haut(0, 0) - 0.02, 5.0, 1.7, 0.62, 8, corps="#6E8F7E", cuivre="#D9E2D6", events=2)
    # La cloche du marché, au-dessus du fronton.
    zc = toit.haut(0, 0) + 0.95
    if d < 3:
        f.matiere("bois_sombre")
        for s in (-1, 1):
            f.boite((s * 0.42, 0.1, zc + 0.55), (0.11, 0.30, 1.1), fil="z", sans=("-z",))
        cone(f, (0, 0.1, zc + 1.05), 0.78, 0.72, t, (0.34, 0.30), cotes=4, tour0=math.pi / 4, loin=((4, 1), (4, 1), (4, 1)))
        f.matiere("laiton", LAITON)
        f.tour([(0.32, 0), (0.27, 0.09), (0.20, 0.30), (0.12, 0.42), (0, 0.46)], 10 if d < 2 else 8, (0, 0.1, zc + 0.42))
        f.prise("Cloche", (0, 0.1, zc + 0.90))
    else:
        f.matiere("tuile", t[0])
        f.boite((0, 0.1, zc + 0.85), (0.9, 0.7, 1.8), haut=(0.1, 0.1), sans=("-z",))
    souche(f, (-2.5, 2.3, toit.haut(-2.5, 2.3) - 0.4), 1.9, 0.75)
    guirlande(f, (-4.2, -4.32, 7.9), (-0.2, -4.05, 8.25), 8, 0.55, "fanions")
    guirlande(f, (0.2, -4.05, 8.25), (4.2, -4.32, 7.9), 8, 0.55, "fanions")
    for cote_ in ("droite", "gauche"):
        with f.mur(cote_, 4.28), f.sobre():
            for z in (5.1, 7.5):
                fenetre(f, 0.6, z, 0.9, 1.3, petits=(2, 2))
            sabliere(f, *flanc(cote_, -3.3, 3.6), 7.05, 0.22, 0.12)
    f.l = 8.6
    arriere(f, 3.70, porte_=1.8, fenetres=(-0.3,), abri=(-4.0, -1.6), teinte=ROUILLE, prof=0.45)
    f.l = 8.86
    with f.mur("jardin", 3.70):
        with f.sobre():
            for z in (3.4, 5.1, 7.5)[1:]:
                for x in (-2.6, 0, 2.6):
                    fenetre(f, x, z, 0.95, 1.35, petits=(2, 2))
        for z in (4.6, 7.05):
            sabliere(f, -4.28, 4.28, z, 0.24, 0.12)
    # On marche dans la halle : quatre piles, deux étals, le fond et ses côtés.
    for x in (-4.05, -1.52, 1.52, 4.05):
        f.volume((x, -3.94, 1.4), (0.56, 0.52, 2.8))
    for s in (-1, 1):
        f.volume((s * 4.14, -2.1, 2.2), (0.28, 3.8, 4.4))
        f.volume((s * 2.80, -2.60, 0.55), (2.1, 1.5, 1.1))
        f.volume((s * 2.90, -1.05, 0.45), (1.9, 0.75, 0.9))
        f.volume((s * 2.45, 1.70, 2.2), (3.6, 4.1, 4.4))
    f.volume((0, 1.92, 2.2), (1.3, 3.65, 4.4))
    f.volume((0, -4.18, 3.95), (8.9, 0.5, 0.95))
    f.volume((0, -0.05, 7.0), (8.6, 8.4, 4.8))
    coiffe(f, toit)
    return f.finir()
