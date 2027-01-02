"""Le Crabe de quille, la peau : détail fin au pixel, puis les matières de ses trois apparences."""
from __future__ import annotations

import numpy as np

from personnages.bruits import cellules, cretes, fbm, lisse
from personnages.matieres import Contexte, Couche, melange, rouille, salit
from personnages.reliefs import Fissure, entailles, ligne_brisee

from . import crabe_coque as C
from . import crabe_membres as M
from . import crabe_parures as U
from . import sculpture as S

GRAINE = 24000


def _alea(k, g=0):
    x = np.sin(k * 127.1 + g * 311.7) * 43758.5453
    return x - np.floor(x)


def _dome(r, rayon, haut):
    return haut * np.sqrt(np.maximum(1 - (r / rayon) ** 2, 0))


def _pores(p, taille, creux, graine):
    f1, _, ident = cellules(p, taille, graine)
    return -creux * lisse(f1, 0.30, 0.10) * (ident > 0.45)


def _granules(p, taille, haut, graine, part=0.75):
    """Petits grains de calcaire, serrés ou absents selon `part`."""
    f1, _, ident = cellules(p, taille, graine, 0.75)
    r = 0.24 + 0.20 * ident
    g = np.sqrt(np.maximum(1 - (f1 / r) ** 2, 0)) * (ident < part)
    return haut * g * (0.6 + 0.8 * ident), g


# ================================ relief ================================================================================
# la voie d'eau : une fente part de la tôle et court vers l'avant du flanc gauche ; la sève l'a refermée
VOIE = Fissure([
    (ligne_brisee((-6.0, 25.5), (3.0, 28.2), 1.1, 0.40, GRAINE + 1), 0.34, 0.20),
    (ligne_brisee((3.0, 28.2), (13.5, 24.6), 1.1, 0.45, GRAINE + 2), 0.20, 0.03),
    (ligne_brisee((1.2, 27.6), (5.2, 33.4), 0.9, 0.35, GRAINE + 3), 0.15, 0.02),
    (ligne_brisee((6.6, 27.0), (9.0, 21.4), 0.9, 0.30, GRAINE + 4), 0.13, 0.02),
    (ligne_brisee((-13.0, 15.5), (-15.5, 8.5), 0.9, 0.35, GRAINE + 5), 0.16, 0.02)])


def detail_corps(P, N, att):
    d, t, x = C.situe(P)
    i, f, bas, joint, ident = C.virures(t, x, P[:, 1], P)
    u = t * U.developpe(x)
    q = lisse(C.quille(P), 0.55, 0.10) * lisse(d, 0.4, 1.4)
    be = np.where(P[:, 0] > 26, lisse(C.bec(P), 0.55, 0.10), 0) * lisse(P[:, 0], 31.0, 34.0)
    q = np.maximum(q, be)
    bo = lisse(C.plat_bord(P), 0.50, 0.08)
    ve = lisse(C.dessous(P), 0.60, 0.10)
    ta = lisse(P[:, 0] - (C.POUPE + 0.14 * (P[:, 2] - 34)), 1.6, 0.9) * lisse(-N[:, 0], 0.3, 0.7)
    to, bout = np.zeros(len(P)), np.zeros(len(P))
    for a, r, cassee in C.TOLETS:
        k = np.linalg.norm(P - a.point(0.45), axis=1) < 0.6 * a.long + r + 0.6
        if k.any():
            m = lisse(C._tolet(P[k], a, r, cassee), 0.45, 0.05)
            to[k] = np.maximum(to[k], m)
            bout[k] = np.maximum(bout[k], m * a.situe(P[k])[0])
    ec = np.zeros(len(P))
    fond_ecubier = np.zeros(len(P))
    for s in (1, -1):
        o, n = C._miroir(C.ECUBIER, s), C._miroir(C.REGARD, s)
        ec = np.maximum(ec, lisse(S.tore(P, o + 0.2 * n, n, 3.35, 0.95), 0.40, 0.08))
        z = (P - o) @ n
        fond_ecubier = np.maximum(fond_ecubier, lisse(np.linalg.norm(P - o - z[:, None] * n, axis=1), 3.1, 2.7) * lisse(z, 0.4, -0.8))
    plafond = lisse(N[:, 2], 0.05, -0.25) * lisse(P[:, 2], C.bord(x) + 1.0, C.bord(x) - 0.5) * (1 - ve) * (1 - bo)
    libre = (1 - q) * (1 - bo) * (1 - ve) * (1 - ta) * (1 - ec) * (1 - to) * (1 - plafond) * (1 - fond_ecubier)
    # le bordé : fil dans le sens des virures, stries de croissance, pores
    h = libre * (0.016 * fbm(P * [0.16, 1, 1], 0.42, 3, GRAINE + 10) + 0.020 * fbm(P, 2.2, 3, GRAINE + 11))
    h += libre * 0.012 * np.sin(2 * np.pi * bas / 0.46 + 2.2 * fbm(P, 3.0, 2, GRAINE + 12)) * lisse(f, 0.75, 0.35)
    h += libre * _pores(P, 0.62, 0.030, GRAINE + 13) * lisse(fbm(P, 5.0, 2, GRAINE + 14), -0.2, 0.2)
    # rang de tubercules au-dessus de chaque recouvrement, comme les clous d'un bordage à clin
    k = np.round((x + 1.7 * _alea(ident)) / 2.9)
    r = np.hypot(x + 1.7 * _alea(ident) - 2.9 * k, bas - 0.95) / (0.30 + 0.10 * _alea(k + 31 * ident, 1))
    clou = np.sqrt(np.maximum(1 - r ** 2, 0)) * (_alea(k + 17 * ident, 2) > 0.16) * (i > 0) * lisse(np.abs(x - 1), 30, 24) * libre
    h += 0.13 * clou - 0.03 * np.exp(-((r - 1.15) / 0.2) ** 2) * (r > 1) * (i > 0) * libre
    # rayures des rochers et des quais
    en, nu = entailles(x + 100 * (P[:, 1] < 0), u, ((-30, 2), (132, 42)), 120, GRAINE + 15, (2.0, 8.5), (0.055, 0.125), 0.25)
    frotte = lisse(fbm(P, 6.5, 3, GRAINE + 26), 0.02, 0.22)
    nu = nu * frotte
    h += 0.6 * en * libre * frotte
    # quille : couches de croissance debout, semelle raclée
    h += q * (0.050 * lisse(cretes(np.column_stack([P[:, 0], 0.22 * P[:, 1], 0.22 * P[:, 2]]), 1.9, 3, GRAINE + 16), 0.45, 0.95) + 0.06 * fbm(P * [0.30, 1, 1], 0.9, 4, GRAINE + 17))
    h -= q * 0.14 * lisse(cretes(np.column_stack([P[:, 0], 0 * x, 0.35 * P[:, 2]]), 4.6, 3, GRAINE + 27), 0.80, 0.97) * lisse(N[:, 2], 0.1, 0.6)
    gr, mg = _granules(P, 0.75, 0.075, GRAINE + 18, 0.7)
    h += (bo * 0.9 + to * 0.35 * lisse(bout, 0.6, 0.3) + ec * 0.5) * gr
    h += to * 0.02 * np.cos(30 * bout)
    # plat-bord : le fil du bois mort et les morsures des amarres
    h += bo * (0.05 * fbm(np.column_stack([0.18 * P[:, 0], P[:, 1], P[:, 2]]), 0.8, 3, GRAINE + 24) - 0.10 * lisse(cretes(np.column_stack([P[:, 0], 0 * x, 0 * x]), 3.1, 2, GRAINE + 25), 0.55, 0.9))
    # ventre : plaques mates, pores fins
    h += ve * (0.02 * fbm(P, 1.6, 3, GRAINE + 19) + _pores(P, 0.5, 0.02, GRAINE + 20))
    h += plafond * 0.10 * fbm(P, 2.6, 3, GRAINE + 21) + ta * 0.03 * fbm(P * [1, 1, 0.15], 0.5, 3, GRAINE + 22)
    # la fente et sa sève
    df, sf, wf = VOIE.distance(x, u)
    gauche = (P[:, 1] > 0) * libre
    df = np.where(gauche > 0.05, df + 0.03 * fbm(P, 0.5, 2, GRAINE + 23), 9.0)
    seve = lisse(df, 0.03, -0.03)
    h += -0.11 * lisse(df, 0.14, 0.0) + 0.13 * seve + 0.03 * np.exp(-((df - 0.22) / 0.10) ** 2)
    levre = np.where(i > 0, np.exp(-(bas / 0.42) ** 2), 0) * libre
    # rouille qui a coulé sous les clous du feuillard et sous la tôle
    coule = np.zeros(len(P))
    for x0, u0, l0 in [(-14.6 + 0.085 * k, k, 7.0) for k in U.CLOUS] + [(-19.0, 17.6, 6.0), (-15.8, 17.0, 8.5), (-9.5, 17.4, 5.0), (-7.2, 18.4, 4.0)]:
        bas_ = u0 - u
        coule = np.maximum(coule, np.exp(-((x - x0 - 0.35 * np.sin(bas_ * 0.8 + x0)) / (0.45 + 0.07 * np.maximum(bas_, 0))) ** 2) * lisse(bas_, -0.2, 0.6) * lisse(bas_, l0, 0.25 * l0))
    coule = coule * (P[:, 1] > 0) * libre
    # sur le tableau de poupe, l'emblème du bateau disparu : un anneau rompu, à demi effacé
    ry, rz = P[:, 1] - 1.2, P[:, 2] - 37.2
    an = np.degrees(np.arctan2(rz, ry))
    marque = lisse(np.abs(np.hypot(ry, rz) - 6.4), 0.75, 0.60) * lisse(np.abs((an - 38 + 180) % 360 - 180), 24, 27) * ta
    return h, dict(montee=t, ecaille=_alea(ident, 3), levre=levre, joint=np.exp(-(joint / 0.25) ** 2) * libre, clou=clou, rayure=nu * libre, quille=q, bord=bo, ventre=ve,
                   tableau=ta, tolet=to, bout=bout, ecubier=ec, fond_ecubier=fond_ecubier, plafond=plafond, borde=libre, seve=seve, pres_seve=np.exp(-(np.maximum(df, 0) / 0.9) ** 2),
                   source=np.exp(-(np.maximum(sf, 0) / 7.0) ** 2), grain=mg * bo, coule=coule, marque=marque, bec=be)


def detail_membre(axe, rotule, sorte, grain=0.7, haut=0.05, grand=1.0, molaires=()):
    """Détail d'un segment : grains sur le dos, pores, soies sous le ventre, peau plissée autour de la rotule.

    `axe` est à l'échelle de la sculpture d'origine, `grand` l'agrandissement du morceau ; `sorte` change le tirage.
    """
    g = GRAINE + 100 + 13 * sorte

    def detail(P, N, att):
        a, c, h_, _, _ = axe.situe(P / grand)
        dos = h_ / np.maximum(np.hypot(c, h_), 1e-6)
        memb = lisse(np.linalg.norm(P, axis=1), rotule * 1.30, rotule * 1.04)
        gr, mg = _granules(P, grain, haut, g, 0.6)
        ou = lisse(dos, 0.10, 0.70) * (1 - memb)
        h = gr * ou + 0.018 * fbm(P, 1.7, 3, g + 1) + 0.010 * fbm(P * [0.2, 1, 1], 0.35, 3, g + 2)
        h += _pores(P, 0.45, 0.022, g + 3) * (1 - memb) * (1 - 0.8 * mg)
        # coque des renflements : grenure serrée et petits éclats
        h += (1 - memb) * (0.014 * fbm(P, 0.34, 2, g + 6) - 0.05 * lisse(cretes(P, 1.5, 3, g + 7), 0.90, 0.99))
        # peau de l'articulation : plis serrés autour de l'axe
        h = h * (1 - memb) + memb * 0.07 * np.sin(P[:, 0] * 7.5 + 1.2 * fbm(P, 1.5, 2, g + 4))
        # soies couchées le long du ventre du segment
        soie = lisse(cretes(P * [0.22, 1.0, 1.0], 0.75, 3, g + 5), 0.30, 0.75) * lisse(dos, -0.45, -0.85) * (1 - memb)
        h += 0.05 * soie
        mol = np.zeros(len(P))
        for m, r in molaires:
            mol = np.maximum(mol, lisse(np.linalg.norm(P / grand - m, axis=1) / r, 1.12, 0.95))
        return h * (1 - 0.7 * mol), dict(a=a, dos=dos, membrane=memb, grain=mg * ou * (1 - mol), soie=soie, molaire=mol)
    return detail


def detail_lame(axe, rotule, grand=1.0):
    long = axe.long

    def detail(P, N, att):
        a, c, h_, bout, _ = axe.situe(P / grand)
        s = np.clip(a + np.maximum(bout, 0) / long, 0, 1.05)
        q = np.column_stack([a * long * 0.10, c, 0 * c])
        fil = cretes(q, 0.55, 3, GRAINE + 301)
        h = 0.030 * fil * lisse(s, 0.10, 0.25) + 0.05 * fbm(P, 2.4, 3, GRAINE + 302)
        fente = lisse(cretes(np.column_stack([a * long * 0.07, c * 0.8, 0 * c]), 2.4, 2, GRAINE + 303), 0.88, 0.98) * lisse(s, 0.45, 0.7)
        h -= 0.07 * fente + 0.035 * np.cos(2 * np.pi * a * long / 1.9 + 1.4 * fbm(q * 3, 2.0, 2, GRAINE + 305)) * lisse(s, 0.10, 0.2) * lisse(s, 0.86, 0.80)
        en, nu = entailles(a * long * grand, c * grand, ((0.08 * long * grand, -8), (long * grand, 8)), 26, GRAINE + 304, (1.4, 5.5), (0.05, 0.11), 0.15)
        h += 0.5 * en
        dos = h_ / np.maximum(np.hypot(c, h_), 1e-6)
        return h, dict(a=s, dos=dos, fil=fil, fente=fente, rayure=nu, membrane=lisse(np.linalg.norm(P, axis=1), rotule * 1.12, rotule * 0.98))
    return detail


def detail_tole(P, N, att):
    d, q = U._tole_plan(P)
    r = np.min(np.hypot(q[:, None, 0] - U.RIVETS[None, :, 0], q[:, None, 1] - U.RIVETS[None, :, 1]), axis=1)
    e = -U._contour_tole(q)
    face = d > 1.66 + U.leve(q)
    h = 0.05 * fbm(np.column_stack([q, 0 * d]), 2.8, 3, GRAINE + 401) + _dome(r, 0.62, 0.30) * face - 0.05 * np.exp(-((r - 0.75) / 0.12) ** 2)
    en, nu = entailles(q[:, 0], q[:, 1], ((-8, -7), (8, 7)), 11, GRAINE + 402, (1.6, 6.5), (0.04, 0.08), 0.5)
    nu = nu * lisse(fbm(P, 1.1, 3, GRAINE + 403), -0.15, 0.15)
    return h + en, dict(qx=q[:, 0], qy=q[:, 1], d=np.maximum(e, 0), rivet=lisse(r, 0.66, 0.58) * face, pres_rivet=np.exp(-(r / 1.1) ** 2), rayure=nu, face=face.astype(float))


def detail_feuillard(P, N, att):
    d, x, u = U._feuillard_plan(P)
    h = 0.05 * fbm(P, 1.1, 4, GRAINE + 411) + 0.03 * cretes(P, 0.4, 3, GRAINE + 412)
    r = np.min(np.hypot(x[:, None], u[:, None] - U.CLOUS[None]), axis=1)
    return h, dict(rivet=lisse(r, 0.62, 0.5), pres_rivet=np.exp(-(r / 1.0) ** 2), d=np.maximum(1.3 - np.abs(x), 0), u=u)


def detail_seve(P, N, att):
    h, x, u = U._plan(P)
    e = np.clip((h - U.appui(P, x, u)) / 0.85, 0, 1)
    return 0.012 * fbm(P, 1.4, 2, GRAINE + 421), dict(epais=e, fente=np.exp(-((u - 25.6) / 3.2) ** 2), bulle=lisse(cellules(P, 0.8, GRAINE + 422)[0], 0.16, 0.08))


def detail_balane(P, N, att):
    r, a = np.hypot(P[:, 0], P[:, 1]), np.arctan2(P[:, 1], P[:, 0])
    dedans = lisse(r, 0.52, 0.40) * lisse(P[:, 2], 1.15, 0.95)
    return 0.012 * fbm(P, 0.3, 3, GRAINE + 431) + 0.010 * np.sin(P[:, 2] * 40) * (1 - dedans), dict(dedans=dedans, cote=0.5 + 0.5 * np.cos(30 * a), pied=lisse(P[:, 2], 0.25, -0.05))


def detail_bernique(P, N, att):
    a = np.arctan2(P[:, 1] / 1.32, (P[:, 0] - 0.35 * np.clip(P[:, 2], 0, 1)) / 1.62)
    return 0.015 * np.cos(51 * a) * lisse(P[:, 2], 0.95, 0.5) + 0.012 * fbm(P, 0.4, 3, GRAINE + 441), dict(cote=0.5 + 0.5 * np.cos(17 * a), z=P[:, 2])


def detail_fer(P, N, att):
    return 0.035 * fbm(P, 0.8, 4, GRAINE + 451) + 0.02 * cretes(P, 0.3, 3, GRAINE + 452), {}


def detail_cordage(P, N, att):
    a, c, h_, _, _ = U.AXE_CORDE.situe(P)
    phi = np.arctan2(h_, c) - 2 * np.pi * a * 4.2
    fil = np.cos(14 * np.arctan2(h_, c) + 30 * a * np.pi)
    return 0.035 * fil + 0.02 * fbm(P, 0.25, 2, GRAINE + 461), dict(entre=lisse(np.abs(np.cos(1.5 * phi)), 0.35, 0.05), fil=0.5 + 0.5 * fil, a=a)


def detail_goemon(P, N, att):
    v = np.min([np.min([np.linalg.norm(P - ax.point(k + 0.03 * s, 0.55 * s, 0.0), axis=1) for k in (0.45, 0.62) for s in (-1, 1)], axis=0) for ax in U._BRINS[1:]], axis=0)
    return 0.012 * fbm(P, 0.5, 3, GRAINE + 471), dict(vesicule=lisse(v, 0.62, 0.45), tige=lisse(P[:, 2], -3.0, 0.0))


def detail_tete(P, N, att):
    gr, mg = _granules(P, 0.65, 0.07, GRAINE + 481, 0.65)
    y = np.abs(P[:, 1])
    creux = lisse(S.pave(np.column_stack([P[:, 0], y, P[:, 2]]), (28.5, 0, 23.0), (3.0, 5.4, 5.6), 1.2), 0.5, 0.1)
    return gr * (1 - creux) + 0.03 * fbm(P, 1.5, 3, GRAINE + 482), dict(grain=mg * (1 - creux), bouche=creux)


def detail_mandibule(P, N, att):
    soie = lisse(cretes(P * [1.5, 1.5, 0.35], 0.32, 2, GRAINE + 491), 0.3, 0.7) * lisse(-P[:, 1], 1.3, 2.4)
    gr, mg = _granules(P, 0.42, 0.04, GRAINE + 492, 0.5)
    palpe = lisse(M.PALPE.situe(P)[4], 1.05, 0.90)
    soie = soie * lisse(P[:, 2], -3.8, -4.6) * (1 - palpe)
    return gr + 0.018 * fbm(P, 0.9, 3, GRAINE + 493) + 0.03 * soie, dict(soie=soie, grain=mg, chant=lisse(-P[:, 1], 1.7, 2.2), palpe=palpe)


def detail_oeil(P, N, att):
    globe = lisse(P[:, 0], 3.0, 3.6)
    f1, f2, _ = cellules(P, 0.20, GRAINE + 501, 0.25)
    g = np.linalg.norm((P - [5.2, 0, 0.35]) / [2.35, 2.5, 3.0], axis=1)
    return globe * 0.004 * lisse(f2 - f1, 0.0, 0.25) + (1 - globe) * 0.05 * np.sin(P[:, 0] * 9), dict(globe=globe, x=P[:, 0], z=P[:, 2] - 0.35, y=P[:, 1])


def detail_queue(P, N, att):
    a, c, h_, _, _ = M.AXE_Q.situe(P)
    n = a * 6.0 + 0.10 * np.cos(c * 0.55)
    f = n - np.floor(n)
    gr, mg = _granules(P, 0.8, 0.06, GRAINE + 511, 0.5)
    dehors = lisse(h_, -0.3, 0.3)
    return gr * dehors * lisse(f, 0.1, 0.5) + 0.02 * fbm(P, 1.5, 3, GRAINE + 512), dict(anneau=f, dehors=dehors, a=a, grain=mg * dehors, levre=lisse(f, 0.80, 0.94) * dehors)


# ================================ couleurs ===============================================================================
# valeurs linéaires ; un seul accent vif : l'ambre
SARCELLE = (0.015, 0.047, 0.052), (0.058, 0.132, 0.126)                 # flancs, œuvres mortes
OXYDE = (0.056, 0.019, 0.012), (0.165, 0.060, 0.034)                    # dos, œuvres vives
IVOIRE = (0.230, 0.178, 0.112), (0.500, 0.425, 0.305)
OCRE = (0.052, 0.025, 0.013), (0.165, 0.083, 0.040)
CORNE = (0.012, 0.009, 0.007), (0.045, 0.028, 0.018)
CREME = (0.115, 0.080, 0.048), (0.310, 0.232, 0.148)
JOINTURE = (0.055, 0.017, 0.009), (0.170, 0.058, 0.026)
AMBRE = (0.095, 0.018, 0.002), (0.640, 0.215, 0.020)
VASE = (0.012, 0.013, 0.011)
BRUNE = (0.030, 0.021, 0.013)


def franche(c: Contexte, x, seuil, large=0.018, force=1.0, graine=80):
    """Passage net d'une teinte à l'autre, au bord rongé à deux échelles : jamais un dégradé d'aérographe."""
    b = force * (0.13 * c.bruit(2.8, 4, graine) + 0.07 * c.bruit(0.6, 3, graine + 1))
    return lisse(x + b, seuil - large, seuil + large)


def lisere(c: Contexte, x, seuil, large=0.035, plein=0.0, force=1.0, graine=80):
    """Filet clair, mangé par endroits, qui suit le même bord que `franche`."""
    b = force * (0.13 * c.bruit(2.8, 4, graine) + 0.07 * c.bruit(0.6, 3, graine + 1))
    return lisse(np.abs(x + b - seuil), large, 0.55 * large) * lisse(c.bruit(1.9, 4, graine + 2) + plein, -0.05, 0.12)


def mouille(k: Couche, force=1.0, graine=85):
    """Film d'eau : la même teinte, plus sombre et plus brillante, là où la bête vient de sortir."""
    c = k.c
    m = force * lisse(c.bruit(7.5, 4, graine) - 0.22 * c.haut + 0.10 * c.creux, 0.10, 0.17)
    k.multiplie(1 - 0.24 * m)
    k.rug = k.rug - m * np.maximum(k.rug - 0.27, 0) * 0.8
    return k


def grain(k: Couche, force=1.0, graine=95):
    """La surface n'accroche jamais la lumière partout pareil : mats, satinés et luisants à trois échelles."""
    c = k.c
    k.rug = np.clip(k.rug + force * (0.10 * c.bruit(4.0, 3, graine) + 0.09 * c.bruit(0.9, 3, graine + 1) + 0.07 * c.bruit(0.28, 2, graine + 2)) + 0.10 * c.creux, 0.16, 0.95)
    return k


def trainees(k: Couche, couleur, force=0.5, graine=87, seuil=0.05):
    """Traînées de pluie et d'algues le long des pentes."""
    c = k.c
    m = lisse(c.bruit(1.5, 4, graine, (1, 1, 0.09)) + 0.35 * c.bruit(5.0, 3, graine + 1), seuil, seuil + 0.35) * lisse(np.abs(c.haut), 0.97, 0.75)
    return k.pose(force * m, couleur, 0.7)


def nuance(c: Contexte, paire, graine=0, force=1.0, sens=None):
    t = 0.45 + force * (0.55 * c.bruit(9.0, 4, graine + 1) + 0.38 * c.bruit(1.8, 4, graine + 2, sens) + 0.14 * c.bruit(0.45, 2, graine + 3))
    return melange(paire[0], paire[1], t)


def use(k: Couche, couleur, force=0.8, rug=0.5):
    """Arêtes et bosses frottées par la pierre : la couche claire du dessous ressort."""
    c = k.c
    return k.pose(force * c.vif * lisse(c.bruit(1.1, 3, 91), -0.45, 0.15), couleur, rug)


def verdit(k: Couche, force=1.0):
    """Film d'algues dans les creux humides."""
    c = k.c
    v = lisse(c.bruit(4.0, 4, 95) + 0.5 * c.creux - 0.35 * c.haut, 0.10, 0.55)
    return k.pose(0.55 * force * v, melange((0.020, 0.026, 0.008), (0.070, 0.082, 0.024), 0.5 + c.bruit(0.9, 3, 96)), 0.62)


def carapace(c: Contexte, rivets=None) -> Couche:
    t, long = c["montee"], c.bruit(1.3, 4, 4, (0.16, 1, 1))
    ligne = 0.49 + 0.030 * c.bruit(12.0, 3, 5) + 0.016 * c.bruit(1.4, 4, 6)
    vives = lisse(t, ligne - 0.010, ligne + 0.010)
    ec = 0.75 * (c["ecaille"] - 0.5) + 0.35 * long
    flanc = nuance(c, SARCELLE, 10) * (1 + 0.60 * ec)[:, None]
    dos = nuance(c, OXYDE, 20) * (1 + 0.60 * ec)[:, None]
    k = Couche(c, melange(flanc, dos, vives), 0.50 + 0.12 * c.bruit(2.2, 4, 7) + 0.08 * vives, 0.0)
    b = c["borde"]
    # le bleu a viré par plaques, le rouge a blanchi au soleil et au sel
    k.pose(0.45 * b * (1 - vives) * lisse(c.bruit(3.6, 5, 12), 0.10, 0.26), (0.100, 0.150, 0.115), 0.62)
    k.pose(0.50 * b * vives * lisse(t + 0.20 * c.bruit(3.0, 5, 9), 0.76, 0.98), (0.255, 0.165, 0.112), 0.68)
    k.pose(0.55 * b * vives * lisse(c.bruit(2.4, 5, 13), 0.16, 0.28), (0.048, 0.017, 0.012), 0.55)
    # la ligne de flottaison, à la craie, mangée par endroits
    e = np.abs(t - ligne - 0.020) * 41.0
    k.pose(0.88 * lisse(e, 0.80, 0.66) * lisse(c.bruit(2.6, 5, 8) + 0.25 * long, -0.20, -0.02), nuance(c, IVOIRE, 30), 0.62)
    # chant des virures : la peinture a sauté, la coquille nue ressort
    k.pose(0.80 * c["levre"] * lisse(c.bruit(1.5, 5, 11) + 0.15 * c.vif, 0.00, 0.14), melange((0.165, 0.170, 0.132), (0.300, 0.180, 0.108), vives), 0.58)
    k.pose(0.55 * c["clou"] * b * lisse(c.bruit(3.5, 3, 14), -0.25, 0.2), nuance(c, IVOIRE, 35), 0.52)
    k.pose(0.80 * c["joint"], (0.010, 0.012, 0.011), 0.8)
    trainees(k, melange((0.018, 0.026, 0.016), (0.034, 0.015, 0.010), vives), 0.55 * b)
    k.pose(0.42 * c["rayure"], melange((0.135, 0.165, 0.142), (0.270, 0.155, 0.098), vives), 0.62)
    k.pose(0.75 * c["coule"] * lisse(c.bruit(0.8, 4, 15), -0.45, 0.05), melange((0.080, 0.026, 0.009), (0.220, 0.082, 0.024), 0.5 + c.bruit(0.7, 3, 16)), 0.8)
    # quille et bec, plat-bord, tolets, écubiers
    q = c["quille"]
    k.pose(q, nuance(c, ((0.052, 0.027, 0.016), (0.180, 0.098, 0.055)), 40, 1.2, (1, 1, 0.3)), 0.55)
    k.pose(0.85 * q * lisse(c.N[:, 2], 0.45, 0.80) * lisse(c.bruit(2.0, 5, 41), -0.20, 0.02), nuance(c, IVOIRE, 42), 0.46)
    be = c["bec"]
    k.pose(be * franche(c, 35.2 - c.P[:, 2], 2.0, 0.10, 6.0, 43), nuance(c, CORNE, 44, 1.0, (1, 1, 0.4)), 0.34)
    k.pose(0.75 * be * c.vif * lisse(c.bruit(1.0, 3, 49), -0.3, 0.0), nuance(c, IVOIRE, 42), 0.42)
    bo = c["bord"]
    k.pose(bo, nuance(c, ((0.020, 0.042, 0.042), (0.085, 0.128, 0.112)), 45), 0.52)
    k.pose(0.75 * bo * lisse(c.bruit(1.7, 5, 53) + 0.35 * c.vif, 0.10, 0.24), nuance(c, ((0.110, 0.080, 0.050), (0.270, 0.205, 0.130)), 54), 0.6)
    k.pose(0.35 * bo * c["grain"], nuance(c, IVOIRE, 46), 0.55)
    to, s = c["tolet"], c["bout"]
    k.pose(to, melange((0.040, 0.060, 0.055), OCRE[1], franche(c, s, 0.18, 0.02, 0.7, 57)), 0.45)
    k.pose(to * franche(c, s, 0.52, 0.03, 0.8, 58), nuance(c, IVOIRE, 59), 0.40)
    k.pose(c["ecubier"], nuance(c, OCRE, 47), 0.48)
    k.pose(0.65 * c["ecubier"] * lisse(c.bruit(1.2, 4, 50) + 0.4 * c.vif, 0.05, 0.25), nuance(c, IVOIRE, 48), 0.48)
    k.pose(c["fond_ecubier"], (0.014, 0.007, 0.005), 0.6)
    # tableau de poupe : bois mort, algues en bas, l'emblème presque effacé
    ta = c["tableau"]
    k.pose(ta, nuance(c, ((0.028, 0.034, 0.031), (0.110, 0.114, 0.092)), 50, 1.3, (1, 1, 0.10)), 0.62)
    k.pose(0.70 * c["marque"] * lisse(c.bruit(1.3, 5, 60) + 0.5 * c.bruit(0.5, 3, 61, (1, 1, 0.2)), -0.12, 0.10), nuance(c, IVOIRE, 62), 0.62)
    k.pose(0.70 * ta * lisse(c.P[:, 2] + 3.0 * c.bruit(2.2, 4, 63, (1, 1, 0.25)), 33.0, 29.0), (0.026, 0.032, 0.013), 0.72)
    k.pose(c["plafond"], nuance(c, ((0.020, 0.015, 0.011), (0.066, 0.045, 0.030)), 52), 0.60)
    # plastron : corne claire tachée, brune dans les sutures et vers les bords
    ve = c["ventre"]
    k.pose(ve, nuance(c, CREME, 55), 0.50)
    k.pose(0.75 * ve * lisse(c.bruit(2.8, 5, 56) + 0.02 * (np.abs(c.P[:, 1]) - 9), 0.06, 0.20), (0.092, 0.050, 0.026), 0.52)
    k.pose(0.55 * ve * lisse(c.bruit(1.1, 4, 66), 0.20, 0.34), (0.170, 0.066, 0.026), 0.5)
    use(k, melange((0.225, 0.230, 0.188), (0.350, 0.225, 0.145), vives), 0.75)
    salit(k, 1.05, VASE)
    verdit(k, 0.95 * (1 - 0.7 * vives) * (1 - ve))
    grain(k)
    mouille(k, 0.7)
    coule_seve(k, c["seve"], 0.35 + 0.65 * c["source"], c["pres_seve"])
    return k


def coule_seve(k: Couche, masque, feu, pres):
    """Sève d'Oréa dans la fente : ambre sombre aux lèvres, une lueur au fond, un peu de résine bue par la coque autour."""
    c = k.c
    k.pose(0.60 * pres * (1 - masque) * feu, (0.085, 0.030, 0.010), 0.42)
    a = np.clip(0.5 + 0.9 * c.bruit(1.2, 3, 61), 0, 1)
    k.pose(masque, melange(*AMBRE, 0.30 + 0.60 * a), 0.16)
    k.alpha = np.maximum(k.alpha, masque * feu * (0.20 + 0.45 * a) * lisse(c.creux, 1.1, 0.0))
    return k


def patte(c: Contexte, rivets=None) -> Couche:
    a, dos = c["a"], c["dos"]
    flanc = nuance(c, OCRE, 10)
    ventre = franche(c, -dos, 0.48, 0.05, 1.4, 12)
    k = Couche(c, melange(flanc, nuance(c, CREME, 15), ventre), 0.56 + 0.10 * c.bruit(2.0, 4, 1), 0.0)
    # sur les renflements, l'ocre s'écaille et laisse voir la corne claire
    k.pose(0.60 * (1 - ventre) * lisse(c.bruit(1.3, 5, 18) + 0.25 * c.vif, 0.16, 0.26), nuance(c, ((0.150, 0.100, 0.058), (0.330, 0.245, 0.155)), 19), 0.60)
    # le dos porte la teinte de la coque, en deux bandes au bord franc que l'ocre des jointures interrompt
    long = np.minimum(np.minimum((a - 0.17) / 0.10, (0.83 - a) / 0.10), np.abs(a - 0.55) / 0.045)
    d = np.minimum(np.clip(long, -1, 1.5) * 0.35, dos + 0.12)
    teint = franche(c, d, 0.06, 0.02, 1.3, 20)
    k.pose(0.95 * teint, nuance(c, SARCELLE, 22), 0.46)
    k.pose(0.60 * lisere(c, d, 0.03, 0.045, -0.02, 1.3, 20), nuance(c, IVOIRE, 27), 0.55)
    k.pose(0.55 * lisse(c.bruit(1.6, 5, 5), 0.12, 0.24), BRUNE, 0.55)
    k.pose(0.32 * c["grain"] * lisse(c.bruit(3.0, 3, 28), -0.1, 0.25), nuance(c, IVOIRE, 25), 0.52)
    k.pose(0.75 * c["soie"], melange((0.028, 0.018, 0.010), (0.085, 0.056, 0.030), 0.5 + c.bruit(0.6, 2, 29)), 0.85)
    k.pose(c["membrane"], nuance(c, JOINTURE, 30), 0.42)
    k.pose(0.75 * c["membrane"] * c.creux, (0.022, 0.007, 0.004), 0.6)
    use(k, IVOIRE[1], 0.80, 0.50)
    salit(k, 1.05, VASE)
    return mouille(grain(verdit(k, 0.40)), 0.7)


def ongle(c: Contexte, rivets=None) -> Couche:
    k = patte(c)
    a = c["a"] + 0.05 * c.bruit(1.4, 4, 71) + 0.02 * c.bruit(0.4, 3, 73)
    k.pose(lisse(a, 0.31, 0.35), nuance(c, CORNE, 72, 1.0, (0.2, 1, 1)), 0.32)
    k.pose(0.75 * lisse(a, 0.26, 0.29) * lisse(a, 0.36, 0.33), OXYDE[1], 0.42)
    return k.pose(0.6 * lisse(a, 0.92, 1.0), (0.20, 0.15, 0.10), 0.5)


def aviron(c: Contexte, rivets=None) -> Couche:
    """Pelle d'aviron : bois mort ferré d'ivoire, un bout peint de sarcelle que l'eau a mangé."""
    k = patte(c)
    a = c["a"]
    lame = franche(c, a, 0.27, 0.02, 0.5, 74)
    k.pose(lame, nuance(c, ((0.044, 0.027, 0.014), (0.180, 0.112, 0.056)), 75, 1.35, (0.10, 1, 1)), 0.56)
    k.pose(0.92 * franche(c, a, 0.60, 0.015, 0.8, 76), nuance(c, SARCELLE, 77), 0.48)
    k.pose(0.75 * lisere(c, a, 0.575, 0.030, 0.10, 0.8, 76), nuance(c, IVOIRE, 78), 0.55)
    k.pose(0.85 * lisse(a + 0.02 * c.bruit(0.8, 4, 79), 0.945, 0.970), nuance(c, IVOIRE, 79), 0.55)
    use(k, IVOIRE[1], 0.85)
    return mouille(grain(salit(k, 0.9, VASE)), 0.6)


def pince(c: Contexte, rivets=None) -> Couche:
    """La même coque en petit : dessus rouge, flanc sarcelle, une flottaison d'ivoire que l'usage a rompue."""
    a, dos = c["a"], c["dos"]
    ventre = franche(c, -dos, 0.52, 0.03, 1.2, 1)
    k = Couche(c, melange(nuance(c, SARCELLE, 15), nuance(c, CREME, 10), ventre), 0.48 + 0.10 * c.bruit(2.0, 4, 2), 0.0)
    d = np.minimum(dos, (0.60 - a) * 3.0)
    k.pose(franche(c, d, 0.40, 0.015, 1.1, 3), nuance(c, OXYDE, 20), 0.52)
    k.pose(0.80 * lisere(c, d, 0.36, 0.045, 0.08, 1.1, 3), nuance(c, IVOIRE, 27), 0.58)
    k.pose(0.45 * lisse(c.bruit(3.2, 5, 28), 0.12, 0.24) * (1 - ventre), (0.030, 0.050, 0.042), 0.6)
    k.pose(0.85 * franche(c, -a, -0.11, 0.015, 0.5, 4), nuance(c, OCRE, 25), 0.48)
    k.pose(0.55 * lisse(c.bruit(1.4, 5, 26), 0.16, 0.28), BRUNE, 0.55)
    doigt = franche(c, a, 0.665, 0.012, 0.55, 6)
    k.pose(0.95 * doigt, nuance(c, CORNE, 30, 1.0, (0.2, 1, 1)), 0.33)
    k.pose(0.70 * lisse(a + 0.05 * c.bruit(1.6, 4, 31), 0.955, 0.985), nuance(c, IVOIRE, 32), 0.45)
    k.pose(0.92 * c["molaire"], nuance(c, IVOIRE, 33), 0.36)
    k.pose(0.45 * c["grain"] * (1 - doigt) * lisse(c.bruit(3.4, 3, 34), -0.1, 0.2), nuance(c, IVOIRE, 35), 0.52)
    k.pose(c["membrane"], nuance(c, JOINTURE, 40), 0.42)
    k.pose(0.75 * c["membrane"] * c.creux, (0.022, 0.007, 0.004), 0.6)
    trainees(k, (0.018, 0.022, 0.015), 0.45 * (1 - doigt))
    use(k, IVOIRE[1], 0.85, 0.48)
    salit(k, 1.05, VASE)
    return mouille(grain(verdit(k, 0.45)), 0.7)


def lame(c: Contexte, rivets=None) -> Couche:
    """Fer d'herminette en corne : ivoire strié, biseau noirci puis poli par l'ouvrage, un fil clair au tranchant."""
    a = c["a"]
    k = Couche(c, nuance(c, ((0.215, 0.160, 0.092), (0.470, 0.392, 0.270)), 10, 1.0, None), 0.46 - 0.10 * c["fil"], 0.0)
    k.pose(0.60 * lisse(c["fil"], 0.55, 0.30), (0.140, 0.088, 0.045), 0.55)
    k.pose(0.65 * lisse(c.bruit(2.6, 5, 11), 0.10, 0.24), (0.125, 0.078, 0.040), 0.55)
    k.pose(0.90 * franche(c, -a, -0.22, 0.015, 0.7, 1), nuance(c, OXYDE, 15), 0.50)
    k.pose(0.75 * lisere(c, -a, -0.25, 0.025, 0.05, 0.7, 1), nuance(c, IVOIRE, 16), 0.55)
    k.pose(0.80 * c["fente"], (0.050, 0.028, 0.015), 0.7)
    e = a + 0.016 * c.bruit(1.8, 4, 2) + 0.006 * c.bruit(0.4, 3, 3)
    k.pose(0.95 * lisse(e, 0.838, 0.850), nuance(c, CORNE, 20, 1.0, (1, 0.25, 1)), 0.36)
    k.pose(0.85 * lisse(e, 0.965, 0.978), (0.420, 0.355, 0.255), 0.30)
    k.pose(0.45 * c["rayure"] * lisse(c.bruit(1.2, 3, 4), -0.2, 0.2), melange((0.360, 0.290, 0.190), (0.130, 0.095, 0.065), lisse(e, 0.838, 0.850)), 0.5)
    k.pose(c["membrane"], nuance(c, JOINTURE, 40), 0.42)
    use(k, (0.520, 0.450, 0.330), 0.7, 0.38)
    return grain(salit(k, 0.95, (0.030, 0.017, 0.010)), 0.8)


def tete(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange(nuance(c, CREME, 10), nuance(c, SARCELLE, 15), franche(c, c.N[:, 2], 0.05, 0.05, 1.6, 1)), 0.50, 0.0)
    k.pose(0.60 * lisse(c.bruit(1.6, 5, 12), 0.05, 0.18), (0.082, 0.044, 0.022), 0.52)
    k.pose(0.35 * c["grain"], nuance(c, IVOIRE, 20), 0.52)
    k.pose(0.95 * c["bouche"], (0.020, 0.007, 0.004), 0.42)
    use(k, IVOIRE[1], 0.75)
    return mouille(grain(salit(k, 1.15, VASE)), 0.7)


def mandibule(c: Contexte, rivets=None) -> Couche:
    z = c.P[:, 2]
    k = Couche(c, nuance(c, CREME, 10), 0.46, 0.0)
    k.pose(franche(c, z, -4.0, 0.15, 5.0, 1) * lisse(z, -4.35, -4.15), nuance(c, SARCELLE, 15), 0.46)
    k.pose(0.60 * lisse(c.bruit(1.2, 5, 12), 0.05, 0.18), (0.082, 0.044, 0.022), 0.52)
    k.pose(0.95 * c["palpe"], nuance(c, OCRE, 16), 0.45)
    k.pose(0.8 * c["chant"] * (1 - c["palpe"]), nuance(c, CORNE, 18), 0.42)
    k.pose(0.75 * c["soie"], (0.050, 0.030, 0.015), 0.85)
    use(k, IVOIRE[1], 0.75)
    return mouille(grain(salit(k, 1.15, (0.022, 0.012, 0.007))), 0.7)


def oeil(c: Contexte, rivets=None) -> Couche:
    g = c["globe"]
    k = Couche(c, nuance(c, OCRE, 10), 0.42, 0.0)
    salit(k, 0.9, VASE)
    k.pose(g, (0.010, 0.008, 0.008), 0.13)
    # un anneau d'ambre rompu en haut, autour de la prunelle couchée
    r = np.hypot(c["y"] / 1.45, c["z"] / 1.05)
    ang = np.degrees(np.arctan2(c["z"], c["y"]))
    face = lisse(c["x"], 5.6, 6.2)
    anneau = lisse(np.abs(r - 0.92), 0.20, 0.10) * face * lisse(np.abs((ang - 62 + 180) % 360 - 180), 15, 24)
    k.pose(g * anneau, melange(AMBRE[0], (0.62, 0.25, 0.035), 0.5 + 0.6 * c.bruit(0.35, 2, 1)), 0.16)
    return k


def queue(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange(nuance(c, CREME, 10), nuance(c, SARCELLE, 15), c["dehors"]), 0.45, 0.0)
    k.pose(0.90 * c["dehors"] * franche(c, -c["anneau"], -0.30, 0.03, 0.9, 1), nuance(c, OXYDE, 20), 0.52)
    k.pose(0.80 * c["levre"] * lisse(c.bruit(1.4, 5, 2), -0.10, 0.06), nuance(c, IVOIRE, 25), 0.52)
    k.pose(0.30 * c["grain"], nuance(c, IVOIRE, 26), 0.52)
    use(k, IVOIRE[1], 0.75)
    salit(k, 1.05, VASE)
    return mouille(grain(verdit(k, 0.6)), 0.7)


def antenne(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, nuance(c, JOINTURE, 10), 0.45, 0.0)
    return salit(k, 0.8, (0.03, 0.012, 0.006))


# ---- ce qu'il a ramassé ------------------------------------------------------------------------------------------------------
def tole(c: Contexte, rivets=None) -> Couche:
    x, y = c["qx"], c["qy"]
    peinture = melange((0.008, 0.068, 0.076), (0.028, 0.160, 0.156), 0.5 + 0.6 * c.bruit(5.0, 4, 1) + 0.25 * c.bruit(0.8, 3, 2))
    k = Couche(c, rouille(c), 0.86, 0.10)
    k.pose(0.55 * lisse(c.bruit(2.2, 4, 3), 0.0, 0.35), (0.055, 0.030, 0.020), 0.8, 0.35)
    # la peinture tient au milieu, elle s'écaille au bord, sous les rivets et le long des coups
    e = c.bruit(1.9, 5, 4) + 0.30 * c.rides(0.6, 3, 5)
    tient = lisse(e, 0.27, 0.19) * lisse(c["d"] + 0.9 * c.bruit(1.4, 4, 6), 0.45, 0.60) * (1 - 0.9 * lisse(c["rayure"], 0.1, 0.5)) * (1 - 0.75 * c.vif) * c["face"]
    k.pose(tient, peinture, 0.38 + 0.08 * c.bruit(1.0, 3, 7), 0.0)
    # reste de la marque peinte du bateau : un anneau rompu, coupé par le bord de la tôle
    r, an = np.hypot(x - 5.2, y + 1.2), np.degrees(np.arctan2(y + 1.2, x - 5.2))
    marque = lisse(np.abs(r - 4.5), 0.82, 0.70) * lisse(np.abs((an - 148 + 180) % 360 - 180), 14, 17)
    k.pose(0.92 * marque * tient * lisse(c.bruit(1.1, 4, 8), -0.45, -0.1), nuance(c, IVOIRE, 20), 0.5, 0.0)
    k.pose(0.55 * c["pres_rivet"] * (1 - c["rivet"]) * lisse(c.bruit(0.9, 3, 9), -0.3, 0.2), rouille(c, 7), 0.88, 0.05)
    k.pose(0.60 * c["rivet"], melange(rouille(c, 9), (0.18, 0.15, 0.13), lisse(c.bosse, 0.0, 0.5)), 0.6, 0.5)
    k.pose(0.75 * lisse(c["rayure"], 0.4, 0.8) * c["face"], melange((0.085, 0.040, 0.020), (0.230, 0.190, 0.160), lisse(c.bruit(0.7, 3, 11), -0.1, 0.3)), 0.55, 0.6)
    k.pose(0.8 * c.vif * lisse(c.bruit(1.2, 3, 10), -0.2, 0.2), (0.42, 0.36, 0.31), 0.42, 0.85)
    return salit(k, 0.9)


def feuillard(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, rouille(c), 0.85, 0.12)
    k.pose(0.70 * lisse(c.bruit(1.7, 4, 1), -0.05, 0.30), (0.050, 0.034, 0.027), 0.66, 0.55)
    k.pose(0.75 * c.vif * lisse(c.bruit(0.9, 3, 2), -0.4, 0.1), (0.40, 0.33, 0.28), 0.42, 0.9)
    k.pose(0.55 * c["rivet"], (0.16, 0.115, 0.090), 0.5, 0.7)
    return salit(k, 1.0)


def seve(c: Contexte, rivets=None) -> Couche:
    """Résine : presque noire au bord mince, rouge sombre sur les flancs, miel au sommet ; elle ne luit que près de la fente."""
    e = np.clip(c["epais"] + 0.16 * c.bruit(1.7, 3, 1) + 0.05 * c.bruit(0.5, 3, 4), 0, 1)
    k = Couche(c, melange((0.060, 0.012, 0.002), (0.330, 0.085, 0.008), lisse(e, 0.25, 0.80)), 0.15, 0.0)
    k.pose(0.90 * lisse(e, 0.72, 1.0), (0.660, 0.260, 0.032), 0.12)
    k.pose(0.55 * c["bulle"] * lisse(e, 0.5, 0.8), (0.820, 0.440, 0.100), 0.2)
    k.pose(0.85 * lisse(e, 0.30, 0.08), (0.022, 0.007, 0.003), 0.30)
    # ce que la résine a pris au piège : poussière et brins
    k.pose(0.55 * lisse(c.bruit(0.8, 4, 3), 0.22, 0.32), (0.035, 0.016, 0.008), 0.35)
    k.alpha = np.clip(lisse(e, 0.55, 0.98) * (0.04 + 0.42 * c["fente"]) * (0.6 + 0.8 * c.bruit(1.8, 3, 2)), 0, 1)
    return k


def balane(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.185, 0.160, 0.135), (0.470, 0.430, 0.355), 0.5 + 0.6 * c.bruit(0.8, 3, 1) + 0.45 * (c["cote"] - 0.5)), 0.72, 0.0)
    k.pose(0.55 * lisse(c["cote"], 0.4, 0.0) * lisse(c.bruit(0.5, 3, 2), -0.2, 0.2), (0.135, 0.088, 0.105), 0.7)
    k.pose(0.9 * c["dedans"], melange((0.030, 0.022, 0.018), (0.20, 0.16, 0.12), lisse(c.ao, 0.15, 0.6)), 0.6)
    k.pose(0.75 * lisse(c["pied"] + 0.8 * c.bruit(0.5, 3, 3), 0.25, 0.75), (0.040, 0.046, 0.022), 0.85)
    k.pose(0.6 * c.vif, (0.560, 0.520, 0.430), 0.6)
    return salit(k, 1.0, VASE)


def bernique(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.110, 0.068, 0.038), (0.480, 0.400, 0.275), 0.35 + 0.65 * c["cote"] + 0.3 * c.bruit(0.6, 3, 1)), 0.58, 0.0)
    k.pose(0.6 * lisse(np.sin(c["z"] * 14 + c.bruit(1.0, 2, 2)), 0.4, 0.9), (0.070, 0.044, 0.028), 0.6)
    k.pose(0.7 * lisse(c["z"], 0.85, 1.05), (0.56, 0.50, 0.39), 0.5)
    return salit(k, 0.9, VASE)


def anneau(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.045, 0.040, 0.038), (0.120, 0.105, 0.095), 0.5 + c.bruit(1.2, 4, 1)), 0.55, 0.85)
    k.pose(lisse(c.bruit(1.1, 4, 2), -0.18, 0.15), rouille(c), 0.88, 0.10)
    k.pose(0.8 * c.vif, (0.44, 0.40, 0.36), 0.36, 1.0)
    return salit(k, 0.9)


def cordage(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.090, 0.066, 0.038), (0.300, 0.235, 0.145), 0.35 + 0.45 * c["fil"] + 0.5 * c.bruit(1.4, 3, 1)), 0.92, 0.0)
    k.pose(0.85 * c["entre"], (0.024, 0.016, 0.009), 0.95)
    k.pose(0.55 * lisse(c["a"] + 0.2 * c.bruit(1.0, 3, 2), 0.35, 0.95), (0.055, 0.056, 0.026), 0.9)
    return salit(k, 0.8, (0.020, 0.015, 0.009))


def goemon(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.022, 0.022, 0.006), (0.110, 0.092, 0.022), 0.5 + 0.8 * c.bruit(2.4, 4, 1)), 0.30, 0.0)
    k.pose(0.85 * c["vesicule"], (0.190, 0.160, 0.040), 0.24)
    k.pose(0.6 * c["tige"], (0.030, 0.020, 0.010), 0.5)
    k.pose(0.6 * c.vif, (0.20, 0.175, 0.060), 0.35)
    return salit(k, 0.6, (0.010, 0.010, 0.004))


MATIERES = {f"crabe_{f.__name__}": f for f in (carapace, patte, ongle, aviron, pince, lame, tete, mandibule, oeil, queue, antenne, tole, feuillard, seve, balane, bernique, anneau, cordage, goemon)}
