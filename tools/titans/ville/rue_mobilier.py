"""Le mobilier d'Ostrelle : bancs, tableau des départs, poteaux d'enseigne, caisses, tonneaux, bagages, pots.

Une ville-gare attend : ses bancs ont un porte-bagages, ses panneaux une horloge, ses tas de malles une cage à oiseau.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, lisser, rotation, unitaire
from .rue_emblemes import EMBLEMES
from .rue_lumiere import CARRE, LOIN, OCTO, _pied
from .rue_objets import CUIR, CUIR_CLAIR, CUIR_VERT, caisse, carton_a_chapeau, lame, malle, rouleau, tonneau, valise
from .rue_outils import BLEUE, BOIS, BOIS_USE, CREME, DOS, FACE, INDIGO, IVOIRE, OS, S, TAU, chiffres, collier, finir, os_, reunir


# ------------------------------------------------------------------------------------------------ bancs
ASSISE = np.array([(-0.262, 0.394), (-0.206, 0.430), (-0.136, 0.442), (-0.064, 0.438), (0.008, 0.430), (0.080, 0.424)])      # (y, z) des lattes
DOSSIER = np.array([(0.150, 0.545), (0.168, 0.635), (0.190, 0.725), (0.216, 0.815)])


def _latte(f, x0, x1, ligne, k, largeur, epaisseur, vers):
    """Une latte le long de x, posée sur la courbe `ligne` et tournée comme elle. `vers` : le côté où l'on s'assied."""
    t = unitaire(np.gradient(ligne, axis=0))[k]
    n = np.array([-t[1], t[0]]) * vers
    y, z = ligne[k]
    lame(f, (x0, y, z), (x1, y, z), largeur, epaisseur, (0, n[0], n[1]), 0.10, "#FFF1E2", biseau=0.006)


def houle(l, crete=0.045, vagues=3, cambre=0.05, bas=0.0, penche=0.35, pas=7):
    """Le contour d'une planche dont le bord haut est une houle qui grossit de gauche à droite. Rend [(x, y)]."""
    th = np.linspace(0, vagues * TAU, vagues * pas + 1)
    x = th - 0.62 * np.sin(th)
    a = 0.35 + 0.65 * th / th[-1]
    y = (1 - np.cos(th)) / 2 * a
    x = x / x[-1] * l - l / 2 + penche * y * crete
    haut = np.column_stack([x, bas + 0.052 + cambre * np.cos(np.pi * x / l) + crete * y])
    return [(l / 2, bas), (l / 2, haut[-1, 1])] + [tuple(p) for p in haut[-2:0:-1]] + [(-l / 2, haut[0, 1]), (-l / 2, bas)]


def _banc(nom, l, d, graine, milieu):
    f = Forge(nom, d, graine)
    e = l / 2
    if d >= 2:
        f.matiere("bois_sombre", BOIS)
        f.boite((0, -0.09, 0.42), (l, 0.40, 0.05), 0, fil="x")
        f.boite((0, 0.19, 0.76), (l - 0.05, 0.04, 0.42), 0, fil="x", base=rotation("x", math.radians(-14)))
        f.matiere(OS, IVOIRE)
        for x in (-e + 0.085, e - 0.085):
            if d == 2:
                f.boite((x, -0.22, 0.31), (0.05, 0.05, 0.62), 0, sans=("-z",))
                f.boite((x, 0.19, 0.50), (0.05, 0.05, 1.0), 0, sans=("-z",))
            else:
                for s in (-1, 1):
                    f.polygone([(x, 0.25, 0), (x, -0.25, 0), (x, -0.25, 0.4), (x, 0.25, 0.4)][::s])
    for x in ([] if d >= 2 else [-e + 0.085, e - 0.085] + ([0.0] if milieu else [])):
        f.matiere(OS, BLEUE)
        f.boite((x, 0, 0.03), (0.13, 0.56, 0.06), 0.012, fil="y", sans=("-z",))
        # Le montant du dos, une côte qui se cambre ; l'accoudoir, une autre, qui part du genou et la rejoint.
        os_(f, [(x, 0.215, 0.045), (x, 0.172, 0.25), (x, 0.174, 0.46), (x, 0.222, 0.72), (x, 0.262, 0.93), (x, 0.250, 1.015), (x, 0.222, 1.03)], [0.040, 0.029, 0.034, 0.030, 0.026, 0.018, 0.008], 7, 14, plat=0.78, pas=0.095, anneaux=0.05, haut=(1, 0, 0), bouts=False)
        if x:
            os_(f, [(x, -0.236, 0.045), (x, -0.205, 0.20), (x, -0.240, 0.40), (x, -0.262, 0.55), (x, -0.205, 0.648), (x, -0.06, 0.668), (x, 0.09, 0.640), (x, 0.215, 0.672)], [0.040, 0.028, 0.034, 0.030, 0.033, 0.036, 0.028, 0.020], 7, 18, plat=0.86, pas=0.095, anneaux=0.05, haut=(1, 0, 0), bouts=False)
            if d == 0:
                collier(f, (x, -0.222, 0.30), (0.036, 0.031), 0.034, n=8, jonc=0.006)
        else:
            os_(f, [(x, -0.236, 0.045), (x, -0.205, 0.20), (x, -0.215, 0.41)], [0.040, 0.028, 0.034], 7, 8, plat=0.86, pas=0.095, haut=(1, 0, 0), bouts=False)
        f.matiere("bois_sombre", BOIS_USE)
        f.poutre((x, -0.235, 0.392), (x, 0.175, 0.392), 0.046, 0.050, 0.006)
        if d == 0:
            for y, z, v in ((-0.262, 0.392, (0, -1, 0)), (0.205, 0.392, (0, 1, 0))):
                kit.cheville(f, (x, y - 0.0, z), 0.014, v)
    if d < 2:
        for k in range(len(ASSISE) if d == 0 else 0):
            _latte(f, -e + 0.02, e - 0.02, ASSISE, k, 0.064, 0.026, 1)
        for k in range(len(DOSSIER) if d == 0 else 0):
            _latte(f, -e + 0.03, e - 0.03, DOSSIER, k, 0.072, 0.020, 1)
        if d == 1:
            f.matiere("bois_sombre", BOIS)
            f.boite((0, -0.09, 0.425), (l - 0.04, 0.41, 0.03), 0, fil="x")
            f.boite((0, 0.183, 0.68), (l - 0.06, 0.02, 0.34), 0, fil="x", base=rotation("x", math.radians(-14)))
        # La traverse haute : une houle de bois sombre, chevillée aux deux côtes.
        b = rotation("x", math.radians(-15))
        f.matiere("bois_sombre", BOIS)
        f.prisme(houle(l - 0.10, 0.050, 3 if milieu else 2), -0.015, 0.017, 0.006, base=b @ FACE, centre=(0, 0.232, 0.862))
        if d == 0:
            for x in (-e + 0.085, e - 0.085):
                kit.cheville(f, (x, 0.214, 0.90), 0.014)
    f.volume((0, -0.02, 0.22), (l, 0.54, 0.44))
    f.volume((0, 0.22, 0.72), (l, 0.10, 0.60))
    return f


def _plaque(f, x, numero):
    """La plaque de laiton du banc : on dit « le banc VII » comme on dit « le quai 1 »."""
    if f.detail:
        return
    b = rotation("x", math.radians(-15))
    c = np.array([x, 0.232, 0.862]) + b @ np.array([0, -0.0165, 0.052])
    f.matiere("laiton")
    f.prisme([(0.062 * math.cos(a), 0.027 * math.sin(a)) for a in np.arange(10) / 10 * TAU], 0, 0.005, base=b @ FACE, centre=c, sans=("bas",))
    chiffres(f, numero, c + b @ np.array([0, -0.0058, 0]), 0.030, b @ FACE, 0.15, matiere="bois_sombre", teinte="#5A4A40")


def banc_a(d=0):
    """Le petit banc d'un voyageur, sa valise glissée dessous."""
    f = _banc("SM_AEL_OST_Banc_A", 1.4, d, 71, False)
    _plaque(f, 0.0, "IV")
    if d < 2:
        valise(f, (0.14, -0.02, 0.0), 0.52, 0.16, 0.34, 5, CUIR_VERT, couchee=True)
    return _banc_fini(f)


def banc_b(d=0):
    """Le grand banc : un coussin rayé d'un côté, un horaire oublié de l'autre."""
    f = _banc("SM_AEL_OST_Banc_B", 2.0, d, 72, True)
    _plaque(f, 0.0, "VII")
    if d < 2:
        y0, z0 = np.append(ASSISE[:, 0], 0.115), np.append(ASSISE[:, 1], 0.424)
        n = 9 if d == 0 else 1
        for k in range(n):
            f.matiere("toile", INDIGO if k % 2 == 0 else CREME) if d == 0 else f.matiere("toile", "#8E93A6")
            f.nappe(lambda u, v, k=k: (-0.83 + (k + u) * 1.02 / n, -0.255 + 0.36 * v, np.interp(-0.255 + 0.36 * v, y0, z0) + 0.016 + 0.040 * (np.sin(np.pi * v) ** 0.35) * (np.sin(np.pi * np.clip((k + u) / n, 0.0, 1)) ** 0.12 + 1e-6)), 1, 6)
    if d == 0:
        f.matiere("enseignes")
        with f.repere((0.52, -0.09, 0.4575), 24):
            f.carton((0, 0, 0), 0.19, 0.19, kit.case("horaires"), base=rotation("x", math.radians(-90)))
        f.matiere("toile", CREME)
        with f.repere((0.52, -0.09, 0.4545), 24):
            f.boite((0, 0, 0), (0.205, 0.205, 0.004), 0)
    return _banc_fini(f)


def _banc_fini(f):
    if f.detail >= 2:
        reunir(f, LOIN)
    return finir(f, 0.60, 0.35, 0.18, 0.25)


# ------------------------------------------------------------------------------------------------ tableau des départs
def tableau(d=0):
    """Le panneau des départs : l'horaire à gauche, l'horloge à droite, une paupière de cuivre par-dessus. Il se lit des deux côtés."""
    f = Forge("SM_AEL_OST_Tableau", d, 73)
    _pied(f, 0.60)
    f.matiere("bois_sombre", BOIS)
    f.tube([(0, 0, 0.59), (0, 0, 1.2), (0, 0, 1.75)], [0.078, 0.066, 0.060], section=OCTO if d < 2 else CARRE, seuil=30)
    cx, cz, R, g = 0.44, 2.135, 0.405, -0.735                                    # le centre de l'horloge, son rayon, le bord gauche
    n = (18, 10, 6, 4)[d]
    demi = [(cx + R * math.cos(t), cz + R * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, n)]
    contour = [(g + 0.05, cz - R), *demi, (g + 0.05, cz + R), (g, cz + R - 0.05), (g, cz - R + 0.05)] if d < 2 else [(g, cz - R), *demi, (g, cz + R)]
    f.matiere("bois_sombre", BOIS_USE)
    f.prisme(contour, -0.050, 0.050, 0, base=FACE)
    if d < 2:                                                                    # le cadre : une seule pièce de bois cintré, cerclée de laiton
        q = np.array([(x, 0, z) for x, z in contour + contour[:1]])
        f.matiere("bois_sombre", BOIS)
        f.tube(np.vstack([q[-2], q, q[1]])[1:-1], [(0.030, 0.082)] * len(q), section=CARRE if d else kit.CHANFREIN, haut=(0, 1, 0), bouts=False, seuil=30)
        if d == 0:
            f.matiere("laiton")
            for y in (-0.0835, 0.0835):
                f.tube(q + (0, y, 0), [(0.010, 0.005)] * len(q), section=CARRE, haut=(0, 1, 0), bouts=False, seuil=20)
    for s, base, cadran, heure in ((-1, None, "cadran", 10.4), (1, DOS, "cadran_ronde", 10.4)):
        f.matiere("enseignes")
        b = np.eye(3) if s < 0 else rotation("z", math.pi)
        f.carton((-0.330, s * 0.0525, cz), 0.715, 0.715, kit.case("horaires"), base=b)
        with f.repere((cx, s * 0.050, cz), 0 if s < 0 else 180):
            kit.horloge(f, S, (0, 0, 0), 0.315, heure, 0.050, cadran)
        if "Aiguilles" in f.prises:
            f.prises["Aiguilles_Avant" if s < 0 else "Aiguilles_Arriere"] = f.prises.pop("Aiguilles")
        if d < 2:                                                                # une réglette de nacre éclaire l'horaire par-dessus
            f.matiere("verre_chaud")
            f.boite((-0.33, s * 0.122, cz + R + 0.012), (0.66, 0.024, 0.022), 0, fil="x")
            f.prise(f"Reglette_{0 if s < 0 else 1:02d}", (-0.33, s * 0.16, cz + R - 0.02))
        if d == 0:                                                               # quatre vis, un filet entre l'horaire et l'horloge
            for x, z in ((-0.665, cz + 0.335), (-0.665, cz - 0.335), (0.005, cz + 0.335), (0.005, cz - 0.335)):
                kit.cheville(f, (x, s * 0.0525, z), 0.013, (0, s, 0))
    # La paupière : une feuille de cuivre qui suit le cadre et protège de la pluie.
    m = (22, 11, 6, 3)[d]
    fil = np.array([(g - 0.16, cz + R + 0.030), (g + 0.02, cz + R + 0.052), (cx - 0.12, cz + R + 0.052)] + [(cx + (R + 0.050) * math.cos(t), cz + (R + 0.050) * math.sin(t)) for t in np.linspace(math.pi / 2, 0.42, 9)] + [(cx + R + 0.105, cz + 0.115)])
    if d < 3:
        fil = lisser(fil, m)
    s0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fil, axis=0), axis=1))])
    fx, fz = lambda u: np.interp(u, s0 / s0[-1], fil[:, 0]), lambda u: np.interp(u, s0 / s0[-1], fil[:, 1])
    f.matiere("cuivre_patine", "#DDE8E2")
    f.nappe(lambda u, v: (fx(u), (v - 0.5) * 0.33, fz(u) - 0.030 * np.abs(2 * v - 1) ** 2.0), (m - 1) * (1 + d), 4 * (1 + d) if d < 2 else 2 * (1 + d), epaisseur=0.012 if d < 2 else 0.0, recto_verso=d >= 2)
    if d < 2:
        # Deux côtes tiennent le tableau comme deux mains.
        for s in (-1, 1):
            for y in (-0.085, 0.085) if d == 0 else (0.0,):
                p = [(s * 0.030, y * 0.75, 0.86), (s * 0.052, y, 1.18), (s * 0.075, y * 1.1, 1.48), (s * 0.19, y * 1.12, 1.665), (s * 0.36, y * 1.10, 1.735), (s * 0.47, y * 1.02, 1.80)]
                os_(f, p, [0.016, 0.026, 0.031, 0.029, 0.022, 0.008], 6, 12, plat=0.8, pas=0.10, anneaux=0.05, haut=(0, 1, 0), bouts=False)
        collier(f, (0, 0, 0.655), 0.084, 0.05, n=8)
        for z in (0.98, 1.40):
            collier(f, (0, 0, z), (0.112, 0.112), 0.045, n=8, plein=True)
        # Une lanterne au bout de la paupière, une cloche sous le tableau : « on descend quand la cloche le dit ».
        kit.lanterne(f, (g - 0.105, 0, cz + 0.045), 0.30, suspendue=False, pompon=False)
        f.matiere("laiton")
        f.tube([(g - 0.105, 0, cz + 0.045 + 0.305), (g - 0.105, 0, cz + R + 0.03)], 0.008, 4, bouts=False)
    else:
        f.matiere("verre_chaud")
        f.boite((g - 0.105, 0, cz + 0.17), (0.15, 0.15, 0.24), 0)
    if d == 0:
        c = np.array([0.0, -0.104, 1.30])
        f.matiere("laiton")
        f.tour([(0.070, 0), (0.060, 0.018), (0.046, 0.050), (0.040, 0.082), (0.022, 0.100), (0, 0.105)], 12, c, seuil=60)
        f.tour([(0, -0.022), (0.013, -0.012), (0.013, 0.004), (0, 0.01)], 6, c)
        f.tube([c + (0, 0, 0.10), c + (0, 0.018, 0.128), c + (0, 0.066, 0.128)], 0.008, 5, bouts=False)
        f.tube([c + (0, 0, -0.02), c + (0.004, 0.0, -0.17), c + (0, 0, -0.24)], [0.005, 0.005, 0.013], 5)
    f.volume((0, 0, 1.3), (0.30, 0.30, 2.6))
    reunir(f, {m: OS for m in ("laiton", "cuivre_patine", "fer_noir", "bois_sombre")} if d >= 2 else {"fer_noir": "bois_sombre"})
    return finir(f, 0.55, 0.35, 0.28)


# ------------------------------------------------------------------------------------------------ poteaux d'enseigne
PANNEAUX = {"courrier": "Courrier", "reviens_vite": "Reviens_Vite", "banque": "Banque", "logement": "Logement", "guilde": "Guilde", "marche": "Marche", "auberge": "Auberge", "ecurie": "Ecurie"}


def panneau(dessin, d=0):
    """Le poteau d'enseigne d'un guichet : sa crosse d'os, son enseigne qui pend, et l'emblème en petit au sommet."""
    f = Forge(f"SM_AEL_OST_Panneau_{PANNEAUX[dessin]}", d, 80 + list(PANNEAUX).index(dessin))
    _pied(f, 0.52)
    f.matiere("bois_sombre", BOIS)
    f.tube([(0, 0, 0.51), (0, 0, 1.2), (0, 0, 2.17)], [0.062, 0.052, 0.040], section=OCTO if d < 2 else CARRE, seuil=30)
    x, zh, c = 0.425, 2.315, 0.60                                                # l'enseigne : son axe, le haut de la crosse, son côté
    p = [(0.048, 0, 1.05), (0.070, 0, 1.45), (0.052, 0, 1.86), (0.085, 0, 2.14), (0.24, 0, 2.325), (x + 0.02, 0, zh + 0.025), (0.62, 0, 2.27), (0.655, 0, 2.18), (0.600, 0, 2.145)]
    r = [0.012, 0.027, 0.029, 0.034, 0.034, 0.027, 0.020, 0.013, 0.006]
    if d < 3:
        os_(f, p, r, 7, 20, plat=0.80, pas=0.10, anneaux=0.05, haut=(0, 1, 0), bouts=False)
    else:
        f.matiere(OS, IVOIRE)
        f.tube([p[1], p[4], p[6]], 0.03, 3, bouts=False)
    zc = zh - 0.055 - c / 2
    f.matiere("bois_sombre", BOIS_USE)
    f.boite((x, 0, zc), (c + 0.03, 0.052, c + 0.03), 0.010, fil="x")
    f.matiere("enseignes")
    for s in (-1, 1):
        f.carton((x, s * 0.0272, zc), c - 0.012, c - 0.012, kit.case(dessin), base=np.eye(3) if s < 0 else rotation("z", math.pi))
    if d < 2:
        for z, rr in ((0.555, 0.068), (1.62, 0.084), (2.02, 0.078)):
            collier(f, (0.016 if z > 1 else 0, 0, z), (rr, rr * 0.85), 0.042, n=8, jonc=0.008, plein=True)
    if d == 0:
        f.matiere("laiton")
        for k in (-0.20, 0.20):                                                  # les deux pattes qui la suspendent
            f.boite((x + k, 0, zh - 0.018), (0.024, 0.064, 0.090), 0.004)
        for sx in (-1, 1):
            for sz in (-1, 1):
                f.boite((x + sx * (c / 2 - 0.012), 0, zc + sz * (c / 2 - 0.012)), (0.062, 0.060, 0.062), 0.005)
        # Une petite lanterne, de l'autre côté : le poteau se trouve aussi la nuit.
        f.tube([(-0.035, 0, 1.94), (-0.13, 0, 2.01), (-0.205, 0, 1.99), (-0.215, 0, 1.955)], [0.014, 0.012, 0.009, 0.006], 5, lisse=8, haut=(0, 1, 0))
    if d < 2:
        kit.lanterne(f, (-0.215, 0, 1.655), 0.28, suspendue=False, pompon=False)
    # L'emblème, au sommet : vingt-cinq centimètres de laiton, de nacre ou de faïence.
    if d < 2:
        f.matiere("laiton")
        f.tour([(0.046, 2.165), (0.062, 2.178), (0.062, 2.194), (0.030, 2.204), (0.0, 2.206)], 8)
        h, o = {"ecurie": (0.26, 0.06), "marche": (0.24, 0.0), "banque": (0.30, 0.03), "guilde": (0.27, 0.0), "reviens_vite": (0.28, 0.01), "logement": (0.26, 0.0), "auberge": (0.26, 0.0), "courrier": (0.30, 0.05)}[dessin]
        with f.repere((-0.004, 0, 2.20 - o), echelle=h):
            g = Forge("e", max(d, 0), 5)
            EMBLEMES[dessin](g, 0.35 if dessin == "banque" else 0.0)
            f.ajouter(g)
    f.volume((0, 0, 1.2), (0.30, 0.30, 2.4))
    reunir(f, {"laiton": "bois_sombre", "cuivre_patine": "bois_sombre", "fer_noir": "bois_sombre"} if d >= 2 else {"cuivre_patine": "laiton"})
    return finir(f, 0.55, 0.30, 0.25)


# ------------------------------------------------------------------------------------------------ caisses, tonneaux, bagages
def _lointain(f, boites, matiere="bois_clair", teinte="#EBD9C4"):
    """Le niveau 3 d'un tas : ses quelques masses."""
    for c, t in boites:
        f.matiere(matiere, teinte)
        f.boite(c, t, 0, sans=("-z",))


def caisse_a(d=0):
    """Une petite caisse numérotée, un carton posé dessus."""
    f = Forge("SM_AEL_OST_Caisse_A", d, 91)
    if d >= 3:
        _lointain(f, [((0, 0, 0.26), (0.66, 0.62, 0.52))])
    else:
        caisse(f, (0, 0, 0), 0.66, 0.62, 0.50, rangs=3, numero="24")
        if d < 2:
            valise(f, (0.06, 0.05, 0.505), 0.40, 0.11, 0.27, -14, CUIR_CLAIR, couchee=True)
        else:
            f.matiere("bois_clair", "#C9A882")
            f.boite((0.06, 0.05, 0.56), (0.40, 0.27, 0.10), 0, sans=("-z",))
    if d == 0:
        for s in (-1, 1):                                                        # poignées de corde
            f.matiere("corde")
            f.tube([(s * 0.332, -0.09, 0.33), (s * 0.350, -0.07, 0.285), (s * 0.350, 0.07, 0.285), (s * 0.332, 0.09, 0.33)], 0.011, 5, bouts=False)
    f.volume((0, 0, 0.31), (0.70, 0.64, 0.62))
    return finir(f, 0.60, 0.35, 0.22, 0.25)


def caisse_b(d=0):
    """Une caisse ouverte, son couvercle appuyé contre elle ; des courges-lampions dans la paille."""
    from .rue_objets import charger, foin
    f = Forge("SM_AEL_OST_Caisse_B", d, 92)
    y = 0.05
    if d >= 3:
        _lointain(f, [((0, 0, 0.33), (0.84, 0.80, 0.66))])
    else:
        caisse(f, (0, y, 0), 0.82, 0.70, 0.60, rangs=4, ouverte=True, echarpe=True, coins=True)
        if d == 0:
            foin(f, (0, y - 0.02, 0.44), 0.74, 0.54, 0.10, 8, 2.0)
            charger(f, "lampion", np.array([(-0.24, 0.02, 0.60), (-0.05, 0.16, 0.61), (0.16, -0.02, 0.61), (0.27, 0.20, 0.585), (-0.22, 0.24, 0.58), (-0.04, -0.12, 0.59)]) + (0, y - 0.02, 0), ["#E8842E", "#F0A53C", "#D9602C"], echelle=(0.95, 1.25))
            b = rotation("x", math.radians(-9))
            for k in range(4):                                                   # le couvercle
                lame(f, np.array([-0.40, -0.395, 0.0]) + b @ np.array([0, 0, 0.085 + 0.158 * k]), np.array([0.36, -0.395, 0.0]) + b @ np.array([0, 0, 0.085 + 0.158 * k]), 0.148, 0.018, b @ np.array([0, -1.0, 0]), teinte="#EBD9C4", matiere="bois_clair", biseau=0.003)
            for x in (-0.26, 0.22):
                lame(f, np.array([x, -0.412, 0.0]) + b @ np.array([0, 0, 0.02]), np.array([x, -0.412, 0.0]) + b @ np.array([0, 0, 0.62]), 0.06, 0.016, b @ np.array([0, -1.0, 0]), teinte="#CDB79E", matiere="bois_clair", biseau=0.003)
        else:
            f.matiere("bois_clair", "#D98A4A")
            if d == 1:
                f.nappe(lambda u, v: ((u - 0.5) * 0.74, y + (v - 0.5) * 0.62, 0.585 + 0.10 * np.sin(np.pi * u) * np.sin(np.pi * v)), 6, 6)
            else:
                f.boite((0, y, 0.60), (0.70, 0.58, 0.14), 0, haut=(0.7, 0.7), sans=("-z",))
    f.volume((0, 0, 0.34), (0.86, 0.84, 0.68))
    return finir(f, 0.60, 0.40, 0.22, 0.25)


def caisse_c(d=0):
    """Le grand chargement : une caisse ferrée sur ses patins, deux petites, une bâche rayée et sa corde."""
    f = Forge("SM_AEL_OST_Caisse_C", d, 93)
    if d >= 3:
        _lointain(f, [((0, 0.02, 0.37), (1.02, 0.98, 0.74)), ((0.12, 0.10, 0.88), (0.62, 0.56, 0.30))])
    else:
        f.matiere("bois_sombre", BOIS_USE)
        for x in (-0.36, 0.36) if d < 2 else ():
            f.boite((x, 0.02, 0.04), (0.12, 0.98, 0.08), 0.006, fil="y", sans=("-z",))
        caisse(f, (0, 0.02, 0.08), 1.02, 0.94, 0.64, rangs=4, echarpe=True, coins=True, numero=None)
        caisse(f, (0.20, 0.14, 0.725), 0.52, 0.50, 0.32, 9, rangs=2, teinte="#DCC3A4", numero="VII")
        if d < 2:
            malle(f, (-0.27, 0.16, 0.725), 0.36, 0.44, 0.26, 84, CUIR, etiquette="caravane")
        else:
            f.matiere("bois_clair", "#A9714E")
            f.boite((-0.27, 0.16, 0.85), (0.42, 0.36, 0.26), 0, sans=("-z",))
        if d < 2:
            # La bâche a glissé : elle couvre un coin de la grande caisse et tombe devant.
            n = 6 if d == 0 else 1
            for k in range(n):
                f.matiere("toile", (INDIGO if k % 2 == 0 else CREME) if d == 0 else "#8E93A6")

                def bache(u, v, k=k):
                    x = -0.50 + (k + u) * 0.62 / n
                    s = (1 - v) * 0.92                                           # la distance parcourue depuis le dessus
                    y = np.where(s < 0.40, -0.05 - s, -0.45 - 0.020 - 0.012 * np.sin(x * 17 + s * 6) * np.clip(s - 0.4, 0, 1) * 3)
                    z = np.where(s < 0.40, 0.735 - 0.004 * np.sin(x * 9), 0.735 - (s - 0.40) * (1 + 0.10 * np.sin(x * 7)))
                    return x + 0.03 * np.sin(s * 3), y, z
                f.nappe(bache, 2, 12, recto_verso=True)
    if d == 0:
        f.matiere("corde")
        for x in (0.30, 0.375):
            f.tube([(x, -0.462, 0.10), (x, -0.466, 0.725), (x, -0.40, 0.737), (x, -0.16, 0.737)], 0.012, 5, bouts=False)
        f.tube([(0.337 + 0.075 * math.cos(t), -0.474 - 0.004 * k, 0.42 + 0.075 * math.sin(t)) for k, t in enumerate(np.linspace(0, TAU, 10))], 0.011, 5, bouts=False)
    f.volume((0, 0.01, 0.40), (1.04, 0.98, 0.80))
    f.volume((0.02, 0.14, 0.90), (0.94, 0.62, 0.36))
    return finir(f, 0.60, 0.45, 0.25, 0.3)


def tonneaux(d=0):
    """Deux tonneaux debout, un troisième en perce sur son chantier, une cruche dessous."""
    from .rue_objets import jarre
    f = Forge("SM_AEL_OST_Tonneaux", d, 94)
    if d >= 3:
        f.matiere("bois_sombre", "#FFFFFF")
        for c, t in (((-0.20, 0.20, 0.36), (0.40, 0.40, 0.72)), ((0.22, 0.20, 0.33), (0.40, 0.40, 0.66)), ((0.02, -0.22, 0.32), (0.60, 0.36, 0.36))):
            f.boite(c, t, 0, sans=("-z",))
        return finir(f, 0, 0, 0.25)
    tonneau(f, (-0.215, 0.215, 0), 0.225, 0.74, tour=12)
    tonneau(f, (0.235, 0.205, 0), 0.205, 0.64, tour=50, teinte="#D9BC9E")
    with f.repere((0.0, 0, 0.16), 90):
        tonneau(f, (-0.225, 0, 0), 0.185, 0.58, couche=True, robinet=True)
    f.matiere("bois_sombre", BOIS_USE)
    if d < 2:
        for x in (-0.17, 0.17):
            f.prisme([(-0.19, 0), (0.19, 0), (0.19, 0.10), (0.14, 0.20), (0.06, 0.165), (-0.06, 0.165), (-0.14, 0.20), (-0.19, 0.10)], -0.035, 0.035, 0.006, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), centre=(x, -0.225, 0), sans=())
    if d == 0:
        jarre(f, (0.375, -0.225, 0), 0.075, 0.19, "#4F7F78", CREME, bouchon=False)
        f.matiere("corde")                                                       # une glène de corde sur le grand tonneau
        t = np.linspace(0, 2.6 * TAU, 34)
        rr = 0.135 - 0.008 * t / TAU
        f.tube(np.stack([-0.215 + rr * np.cos(t), 0.215 + rr * np.sin(t), 0.728 + 0.021 * t / TAU], 1), 0.013, 5)
        f.matiere("bois_clair", "#C9A882")                                       # une planche de service, un bol
        f.boite((0.235, 0.205, 0.652), (0.30, 0.22, 0.022), 0.004, base=rotation("z", 0.4))
        from .rue_objets import bol
        bol(f, (0.20, 0.22, 0.663), 0.055, 0.045, "#E8E0D2", "#8C5A2E")
    f.volume((0, 0.02, 0.36), (0.90, 0.86, 0.72))
    return finir(f, 0.60, 0.35, 0.25, 0.3)


def malles(d=0):
    """Le tas de bagages d'une caravane : malle, valises, carton à chapeau, tapis, et l'oiseau dans sa cage."""
    f = Forge("SM_AEL_OST_Malles", d, 95)
    if d >= 3:
        f.matiere("bois_sombre", "#C98A6A")
        f.boite((-0.02, 0.06, 0.24), (0.76, 0.46, 0.48), 0, sans=("-z",))
        f.boite((0.0, 0.08, 0.64), (0.56, 0.36, 0.32), 0, sans=("-z",))
        return finir(f, 0, 0, 0.25)
    malle(f, (-0.03, 0.12, 0), 0.74, 0.46, 0.46, 2, CUIR, etiquette="vague")
    malle(f, (-0.10, 0.13, 0.455), 0.50, 0.34, 0.26, -7, INDIGO, bombe=False, etiquette="caravane")
    valise(f, (0.02, -0.225, 0), 0.52, 0.15, 0.36, -4, CUIR_CLAIR)
    if d < 2:
        valise(f, (-0.12, 0.10, 0.700), 0.42, 0.12, 0.27, 11, CUIR_VERT, couchee=True)
        carton_a_chapeau(f, (0.245, 0.13, 0.462), 0.135, 0.17)
        rouleau(f, (0.355, -0.16, 0.02), (0.340, -0.02, 0.86), 0.055, "#8E4038", "#E8C98A")
    if d == 0:
        # La cage : douze fils de laiton, un perchoir, un oiseau de jade qu'on n'a pas voulu laisser.
        c = np.array([-0.15, 0.10, 0.822])
        f.matiere("laiton")
        f.tour([(0.105, 0), (0.108, 0.012), (0.095, 0.020), (0, 0.020)], 12, c)
        for k in range(9):
            a = TAU * k / 9
            u = np.array([math.cos(a), math.sin(a), 0])
            f.tube([c + u * 0.098 + (0, 0, 0.018), c + u * 0.100 + (0, 0, 0.15), c + u * 0.070 + (0, 0, 0.215), c + (0, 0, 0.245)], 0.0035, 3, bouts=False)
        t = np.linspace(0, TAU, 13)
        f.tube(np.stack([c[0] + 0.102 * np.cos(t), c[1] + 0.102 * np.sin(t), 0 * t + c[2] + 0.147], 1), 0.0045, 3, bouts=False)
        f.tube([c + (0.022 * math.cos(t), 0, 0.262 + 0.022 * math.sin(t)) for t in np.linspace(-1.57, 4.71, 9)], 0.004, 4, bouts=False)
        f.matiere("jade")
        f.tube([c + (-0.055, 0, 0.068), c + (-0.015, 0, 0.085), c + (0.018, 0, 0.112), c + (0.040, 0, 0.118)], [0.006, 0.026, 0.020, 0.004], 6, lisse=7)
    f.volume((0.0, 0.03, 0.36), (0.84, 0.70, 0.72))
    f.volume((-0.10, 0.12, 0.86), (0.44, 0.32, 0.32))
    return finir(f, 0.60, 0.35, 0.22, 0.2)


def _nuage(f, c, rx, rz, n, dessin):
    """Une boule de feuillage taillé : des touffes couchées sur un ellipsoïde, dont les normales sont celles de la boule, et un cœur sombre."""
    if f.detail:
        n = max(6, n // 2)
    f.matiere("terre", "#3E5A44")
    f.tour([(0, -rz * 0.72), (rx * 0.62, -rz * 0.40), (rx * 0.74, rz * 0.05), (rx * 0.52, rz * 0.52), (0, rz * 0.72)], 7 if f.detail == 0 else 6, c, seuil=180)
    k = np.arange(n) + 0.5
    z, t = 1 - 1.86 * k / n, k * math.pi * (3 - math.sqrt(5))                    # une spirale d'or : pas deux touffes au même endroit
    v = np.stack([np.sqrt(1 - z ** 2) * np.cos(t), np.sqrt(1 - z ** 2) * np.sin(t), z], 1)
    s = rx * (1.02 if f.detail == 0 else 1.24) * f.alea.uniform(0.86, 1.16, n)
    w = unitaire(v + f.alea.normal(0, 0.20, (n, 3)) + (0, 0, 0.12))              # la touffe se couche presque sur la boule
    a = unitaire(np.cross(w, unitaire(f.alea.normal(size=(n, 3)))))
    b = np.cross(w, a)
    m = c + v * (rx, rx, rz) * 0.86
    P = np.stack([m + (x * a + y * b) * s[:, None] / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
    u0, v0, u1, v1 = kit.case(dessin)
    N = unitaire(unitaire(P - c) + v[:, None] * 0.6 + (0, 0, 0.25))
    T = np.broadcast_to(np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]), (n, 4, 2))
    f.matiere("feuillage")
    ombre = 0.62 + 0.38 * np.clip((P[..., 2] - c[2]) / rz * 0.5 + 0.55, 0, 1)    # le dessous est dans l'ombre
    f.poser(P, N, T, teinte=np.repeat((ombre * f.alea.uniform(0.86, 1.08, (n, 1)))[..., None], 3, 2) * lineaire("#EAF2D8"), uv_brut=True)


def pots(d=0):
    """Trois pots devant une porte : une fougère, une lavande, et un petit arbre qui a l'âge de la maison."""
    f = Forge("SM_AEL_OST_Pots", d, 96)
    trio = (((-0.16, 0.08, 0), 0.215, 0.40, "#5C7E94", "feuille_b", 0.78, 0.86), ((0.225, 0.03, 0), 0.155, 0.28, "#C9B493", "lavande", 0.52, 0.50), ((0.02, -0.215, 0), 0.115, 0.19, "#7C5A78", "fleur_blanche", 0.36, 0.34))
    for (p, r, h, teinte, plante, l, hp) in trio:
        f.matiere("tuile", teinte)
        with f.repere(p):
            if d < 2:
                f.tour([(r * 0.62, 0), (r * 0.66, 0.02), (r * 0.94, h * 0.50), (r * 0.96, h * 0.72), (r * 0.86, h * 0.84), (r * 1.0, h * 0.93), (r * 0.99, h), (r * 0.84, h), (r * 0.80, h * 0.9)], 14, seuil=50)
                f.matiere("terre")
                f.tour([(r * 0.82, h * 0.90), (0, h * 0.95)], 10)
                if d == 0:
                    f.matiere("tuile", CREME)
                    f.tour([(r * 0.968, h * 0.58), (r * 0.985, h * 0.60), (r * 0.985, h * 0.66), (r * 0.968, h * 0.68)], 14)
            else:
                f.tour([(r * 0.7, 0), (r, h), (0, h)], 7)
            if hp < 0.6 or d == 2:
                kit.touffe(f, plante, (0, 0, h * 0.86), l, hp, 3, tour=20)
                continue
            # Taillé en nuages, à la main, depuis longtemps : un tronc qui hésite, trois boules à trois hauteurs.
            f.matiere("bois_sombre", "#C9A98C")
            f.tube([(0, 0, h * 0.86), (0.045, 0.010, h + 0.14), (-0.030, -0.010, h + 0.30), (0.015, 0, h + 0.46)], [0.026, 0.020, 0.016, 0.010], 6, lisse=9, bouts=False)
            f.tube([(0.020, 0.005, h + 0.09), (-0.090, -0.040, h + 0.17), (-0.175, -0.050, h + 0.20)], [0.014, 0.011, 0.008], 5, bouts=False)
            f.tube([(0.005, 0.0, h + 0.21), (0.080, 0.030, h + 0.27), (0.150, 0.055, h + 0.29)], [0.012, 0.010, 0.007], 5, bouts=False)
            for c, rx, rz, n in (((0.005, 0.0, h + 0.55), 0.200, 0.165, 34), ((-0.190, -0.055, h + 0.25), 0.125, 0.095, 20), ((0.175, 0.065, h + 0.33), 0.095, 0.075, 17)):
                _nuage(f, np.array(c), rx, rz, n, plante)
    f.volume((0.0, 0.0, 0.24), (0.74, 0.60, 0.48))
    if d >= 2:
        reunir(f, {"terre": "tuile"})
    return finir(f, 0.55, 0.30, 0.15, 0.3)


# ------------------------------------------------------------------------------------------------ catalogue
_L3 = (0, 1, 2, 3)
CATALOGUE = {
    "SM_AEL_OST_Banc_A": Actif(banc_a, 3200, ecrans=(1.0, 0.18, 0.06, 0.02), note="voyageur assis face à -Y, assise à 0,44 m"),
    "SM_AEL_OST_Banc_B": Actif(banc_b, 3800, ecrans=(1.0, 0.18, 0.06, 0.02), note="voyageur assis face à -Y, assise à 0,44 m"),
    "SM_AEL_OST_Tableau": Actif(tableau, 5200, ecrans=(1.0, 0.22, 0.07, 0.02), note="prises `Aiguilles_Avant` et `Aiguilles_Arriere` : les deux horloges tournent à la même heure"),
    **{f"SM_AEL_OST_Panneau_{n}": Actif(lambda d, k=k: panneau(k, d), 3600, ecrans=(1.0, 0.20, 0.07, 0.02)) for k, n in PANNEAUX.items()},
    "SM_AEL_OST_Caisse_A": Actif(caisse_a, 1500, ecrans=(1.0, 0.12, 0.05, 0.02)),
    "SM_AEL_OST_Caisse_B": Actif(caisse_b, 2600, ecrans=(1.0, 0.14, 0.05, 0.02)),
    "SM_AEL_OST_Caisse_C": Actif(caisse_c, 3600, ecrans=(1.0, 0.16, 0.06, 0.02)),
    "SM_AEL_OST_Tonneaux": Actif(tonneaux, 2800, ecrans=(1.0, 0.14, 0.05, 0.02)),
    "SM_AEL_OST_Malles": Actif(malles, 3400, ecrans=(1.0, 0.14, 0.05, 0.02)),
    "SM_AEL_OST_Pots": Actif(pots, 1400, lods=(0, 1, 2), ecrans=(1.0, 0.14, 0.05)),
}
