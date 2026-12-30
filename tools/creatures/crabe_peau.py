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
    h += 0.15 * clou - 0.03 * np.exp(-((r - 1.15) / 0.2) ** 2) * (r > 1) * (i > 0) * libre
    # rayures des rochers et des quais
    en, nu = entailles(x + 100 * (P[:, 1] < 0), u, ((-30, 2), (132, 42)), 210, GRAINE + 15, (1.2, 6.5), (0.025, 0.085), 0.25)
    h += 0.8 * en * libre
    # quille : couches de croissance debout, semelle raclée
    h += q * (0.035 * np.sin(P[:, 0] * 5.2 + 1.5 * fbm(P, 2.0, 2, GRAINE + 16)) + 0.05 * fbm(P * [1, 1, 0.3], 0.8, 3, GRAINE + 17))
    gr, mg = _granules(P, 0.75, 0.075, GRAINE + 18, 0.7)
    h += (bo * 0.9 + to * 0.35 * lisse(bout, 0.6, 0.3) + ec * 0.5) * gr
    h += to * 0.02 * np.cos(30 * bout)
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
    return h, dict(montee=t, ecaille=_alea(ident, 3), levre=levre, joint=np.exp(-(joint / 0.25) ** 2) * libre, clou=clou, rayure=nu * libre, quille=q, bord=bo, ventre=ve,
                   tableau=ta, tolet=to, bout=bout, ecubier=ec, fond_ecubier=fond_ecubier, plafond=plafond, borde=libre, seve=seve, pres_seve=np.exp(-(np.maximum(df, 0) / 0.9) ** 2),
                   source=np.exp(-(np.maximum(sf, 0) / 7.0) ** 2), grain=mg * bo)


def detail_membre(axe, sorte, grain=0.7, haut=0.05, retourne=False):
    """Détail d'un segment : `sorte` choisit où vont les grains, les pores et les soies."""
    g = GRAINE + 100 + 13 * sorte

    def detail(P, N, att):
        a, c, h_, bout, r = axe.situe(P)
        dos = h_ / np.maximum(np.hypot(c, h_), 1e-6)
        memb = lisse(np.linalg.norm(P, axis=1), M.R1 * 1.35, M.R1 * 1.05) if sorte < 10 else lisse(np.linalg.norm(P, axis=1), 4.6, 3.8)
        gr, mg = _granules(P, grain, haut, g, 0.6)
        ou = lisse(dos, 0.15, 0.75) * (1 - memb)
        h = gr * ou + 0.018 * fbm(P, 1.7, 3, g + 1) + 0.010 * fbm(P * [0.2, 1, 1], 0.35, 3, g + 2)
        h += _pores(P, 0.45, 0.022, g + 3) * (1 - memb) * (1 - 0.8 * mg)
        # peau de l'articulation : plis serrés autour de l'axe
        h = np.where(memb > 0, h * (1 - memb) + memb * 0.07 * np.sin(P[:, 0] * 7.5 + 1.2 * fbm(P, 1.5, 2, g + 4)), h)
        # soies couchées le long du ventre du segment
        soie = lisse(cretes(P * [0.35, 1.6, 1.6], 0.35, 2, g + 5), 0.35, 0.75) * lisse(dos, -0.35, -0.8) * (1 - memb)
        h -= 0.03 * soie
        return h, dict(a=a, dos=dos, membrane=memb, grain=mg * ou, soie=soie, bout=np.maximum(bout, 0))
    return detail


def detail_lame(axe, long, grand):
    def detail(P, N, att):
        a, c, h_, bout, _ = axe.situe(P / grand)
        s = np.clip(a + np.maximum(bout, 0) / long, 0, 1.05)
        q = np.column_stack([a * long * 0.10, c, 0 * c])
        fil = cretes(q, 0.55, 3, GRAINE + 301)
        h = 0.030 * fil * lisse(s, 0.10, 0.25) + 0.05 * fbm(P, 2.4, 3, GRAINE + 302)
        fente = lisse(cretes(np.column_stack([a * long * 0.16, c * 0.9, 0 * c]), 1.7, 2, GRAINE + 303), 0.80, 0.95)
        h -= 0.07 * fente
        en, nu = entailles(a * long * grand, c * grand, ((2, -8), (long * grand, 8)), 60, GRAINE + 304, (0.8, 4.0), (0.02, 0.07))
        h += 0.7 * en
        dos = h_ / np.maximum(np.hypot(c, h_), 1e-6)
        return h, dict(a=s, dos=dos, fil=fil, fente=fente, rayure=nu, membrane=lisse(np.linalg.norm(P, axis=1), 3.1 * grand * 1.12, 3.1 * grand * 0.95), travers=c)
    return detail


def detail_tole(P, N, att):
    d, q = U._tole_plan(P)
    r = np.min(np.hypot(q[:, None, 0] - U.RIVETS[None, :, 0], q[:, None, 1] - U.RIVETS[None, :, 1]), axis=1)
    e = -U._contour_tole(q)
    face = d > 1.66 + U.leve(q)
    h = 0.05 * fbm(np.column_stack([q, 0 * d]), 2.8, 3, GRAINE + 401) + _dome(r, 0.62, 0.30) * face - 0.05 * np.exp(-((r - 0.75) / 0.12) ** 2)
    en, nu = entailles(q[:, 0], q[:, 1], ((-8, -7), (8, 7)), 26, GRAINE + 402, (1.0, 6.0), (0.03, 0.09))
    return h + en, dict(qx=q[:, 0], qy=q[:, 1], d=np.maximum(e, 0), rivet=lisse(r, 0.66, 0.58) * face, pres_rivet=np.exp(-(r / 1.1) ** 2), rayure=nu, face=face.astype(float))


def detail_feuillard(P, N, att):
    d, x, u = U._feuillard_plan(P)
    h = 0.05 * fbm(P, 1.1, 4, GRAINE + 411) + 0.03 * cretes(P, 0.4, 3, GRAINE + 412)
    r = np.min(np.hypot(x[:, None], u[:, None] - U.CLOUS[None]), axis=1)
    return h, dict(rivet=lisse(r, 0.62, 0.5), pres_rivet=np.exp(-(r / 1.0) ** 2), d=np.maximum(1.3 - np.abs(x), 0), u=u)


def detail_seve(P, N, att):
    d, x, u = U._plan(P)
    return 0.02 * fbm(P, 1.4, 2, GRAINE + 421), dict(epais=np.clip((d - 0.6) / 1.6, 0, 1), bulle=lisse(cellules(P, 0.8, GRAINE + 422)[0], 0.16, 0.08))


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
    return gr + 0.018 * fbm(P, 0.9, 3, GRAINE + 493) - 0.03 * soie, dict(soie=soie, grain=mg, chant=lisse(-P[:, 1], 1.6, 2.6))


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
SARCELLE = (0.022, 0.060, 0.064), (0.072, 0.150, 0.142)                 # flancs, œuvres mortes
OXYDE = (0.070, 0.026, 0.017), (0.190, 0.078, 0.046)                    # dos, œuvres vives
IVOIRE = (0.300, 0.235, 0.150), (0.560, 0.485, 0.360)
OCRE = (0.120, 0.055, 0.022), (0.270, 0.135, 0.052)
CORNE = (0.014, 0.010, 0.008), (0.045, 0.028, 0.018)
CREME = (0.180, 0.125, 0.075), (0.400, 0.310, 0.205)
JOINTURE = (0.150, 0.045, 0.016), (0.360, 0.130, 0.040)
AMBRE = (0.260, 0.070, 0.008), (0.850, 0.360, 0.050)
VASE = (0.012, 0.013, 0.011)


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
    ligne = 0.49 + 0.030 * c.bruit(12.0, 3, 5) + 0.012 * c.bruit(1.4, 3, 6)
    vives = lisse(t, ligne - 0.012, ligne + 0.012)
    ec = 0.55 * (c["ecaille"] - 0.5) + 0.30 * long
    flanc = nuance(c, SARCELLE, 10) * (1 + 0.55 * ec)[:, None]
    dos = nuance(c, OXYDE, 20) * (1 + 0.55 * ec)[:, None]
    k = Couche(c, melange(flanc, dos, vives), 0.44 + 0.10 * c.bruit(2.2, 3, 7) + 0.10 * vives, 0.0)
    # la ligne de flottaison, à la craie, mangée par endroits
    e = np.abs(t - ligne - 0.020) * 41.0
    trait = lisse(e, 0.80, 0.62) * lisse(c.bruit(2.6, 4, 8) + 0.25 * long, -0.30, 0.02)
    k.pose(0.86 * trait, nuance(c, IVOIRE, 30), 0.62)
    # dépôt de sel et d'usure vers la quille
    k.pose(0.40 * vives * lisse(t + 0.18 * c.bruit(3.0, 4, 9), 0.74, 1.0), (0.34, 0.235, 0.165), 0.66)
    b = c["borde"]
    k.pose(0.70 * c["levre"] * lisse(c.bruit(1.5, 4, 11) + 0.15 * c.vif, -0.12, 0.28), melange((0.235, 0.245, 0.200), (0.40, 0.245, 0.150), vives), 0.55)
    k.pose(0.75 * c["clou"] * b, nuance(c, IVOIRE, 35), 0.48)
    k.pose(0.75 * c["joint"], (0.012, 0.016, 0.015), 0.8)
    k.pose(0.70 * c["rayure"], melange((0.260, 0.285, 0.245), (0.42, 0.27, 0.175), vives), 0.6)
    # quille, plat-bord, tolets, écubiers
    q = c["quille"]
    k.pose(q, nuance(c, ((0.085, 0.040, 0.024), (0.235, 0.125, 0.070)), 40, 1.1, (1, 1, 0.3)), 0.55)
    k.pose(0.85 * q * lisse(c.N[:, 2], 0.35, 0.85) * lisse(c.bruit(2.0, 4, 41), -0.45, 0.10), nuance(c, IVOIRE, 42), 0.42)
    bo = c["bord"]
    k.pose(bo, nuance(c, ((0.030, 0.062, 0.060), (0.110, 0.165, 0.145)), 45), 0.46)
    k.pose(0.60 * bo * c["grain"], nuance(c, IVOIRE, 46), 0.5)
    to, s = c["tolet"], c["bout"]
    k.pose(to, melange(melange((0.050, 0.075, 0.068), OCRE[1], lisse(s, 0.05, 0.40)), IVOIRE[1], lisse(s, 0.35, 0.80)), 0.42)
    k.pose(c["ecubier"], nuance(c, OCRE, 47), 0.42)
    k.pose(0.7 * c["ecubier"] * lisse(c.N[:, 2], 0.2, 0.8), nuance(c, IVOIRE, 48), 0.45)
    k.pose(c["fond_ecubier"], (0.020, 0.010, 0.007), 0.6)
    # tableau de poupe, dessous
    k.pose(c["tableau"], nuance(c, ((0.045, 0.055, 0.050), (0.135, 0.145, 0.120)), 50, 1.1, (1, 1, 0.12)), 0.58)
    k.pose(c["plafond"], nuance(c, ((0.030, 0.022, 0.016), (0.090, 0.062, 0.042)), 52), 0.60)
    k.pose(c["ventre"], nuance(c, CREME, 55), 0.45)
    k.pose(0.55 * c["ventre"] * lisse(c.bruit(2.8, 4, 56), 0.08, 0.36), JOINTURE[1], 0.45)
    use(k, melange((0.30, 0.31, 0.26), (0.46, 0.32, 0.215), vives), 0.80)
    salit(k, 0.95, VASE)
    verdit(k, 0.9 * (1 - 0.7 * vives) * (1 - c["ventre"]))
    coule_seve(k, c["seve"], 0.35 + 0.65 * c["source"], c["pres_seve"])
    return k


def coule_seve(k: Couche, masque, feu, pres):
    """Sève d'Oréa : ambre lisse, une lueur au cœur, un halo doré sur la coque autour."""
    c = k.c
    k.pose(0.55 * pres * (1 - masque) * feu, (0.230, 0.095, 0.025), 0.45)
    a = np.clip(0.5 + 0.9 * c.bruit(1.2, 3, 61), 0, 1)
    k.pose(masque, melange(*AMBRE, 0.35 + 0.55 * a), 0.17)
    k.alpha = np.maximum(k.alpha, masque * feu * (0.35 + 0.65 * a) * lisse(c.creux, 1.1, 0.0))
    return k


def patte(c: Contexte, rivets=None) -> Couche:
    a, dos = c["a"], c["dos"]
    flanc = nuance(c, OCRE, 10)
    k = Couche(c, melange(nuance(c, CREME, 15), flanc, lisse(dos, -0.75, -0.15)), 0.46 + 0.08 * c.bruit(2.0, 3, 1), 0.0)
    # le dos porte la teinte de la coque, en deux bandes que l'ocre des jointures interrompt
    bande = lisse(a + 0.04 * c.bruit(1.8, 3, 2), 0.12, 0.26) * lisse(a + 0.05 * c.bruit(1.8, 3, 3), 0.90, 0.76) * (0.35 + 0.65 * lisse(np.abs(a - 0.56) + 0.03 * c.bruit(1.4, 3, 6), 0.035, 0.07))
    k.pose(0.92 * bande * lisse(dos + 0.35 * c.bruit(1.6, 4, 4), -0.30, 0.25), nuance(c, SARCELLE, 20), 0.42)
    k.pose(0.30 * lisse(c.bruit(1.0, 4, 5), 0.18, 0.40), OXYDE[0], 0.5)
    k.pose(0.75 * c["grain"], nuance(c, IVOIRE, 25), 0.5)
    k.pose(0.60 * c["soie"], (0.030, 0.018, 0.010), 0.8)
    k.pose(c["membrane"], nuance(c, JOINTURE, 30), 0.40)
    k.pose(0.6 * c["membrane"] * c.creux, (0.045, 0.012, 0.006), 0.6)
    use(k, IVOIRE[1], 0.85, 0.48)
    salit(k, 0.95, VASE)
    return verdit(k, 0.35)


def ongle(c: Contexte, rivets=None) -> Couche:
    k = patte(c)
    a = c["a"] + 0.05 * c.bruit(1.4, 3, 71)
    k.pose(lisse(a, 0.24, 0.46), nuance(c, CORNE, 72, 1.0, (0.2, 1, 1)), 0.27)
    k.pose(0.65 * lisse(a, 0.26, 0.34) * lisse(a, 0.46, 0.38), OXYDE[1], 0.38)
    return k.pose(0.6 * lisse(a, 0.90, 1.0), (0.23, 0.17, 0.115), 0.45)


def aviron(c: Contexte, rivets=None) -> Couche:
    k = patte(c)
    a = c["a"]
    lame = lisse(a, 0.24, 0.42)
    bois = nuance(c, ((0.060, 0.036, 0.018), (0.215, 0.130, 0.062)), 75, 1.25, (0.10, 1, 1))
    k.pose(lame, bois, 0.50)
    k.pose(0.8 * lame * lisse(np.abs(c.P[:, 1]) + 0.3 * c.bruit(1.6, 3, 76), 2.7, 3.6), nuance(c, SARCELLE, 77), 0.45)
    k.pose(0.85 * lisse(a + 0.02 * c.bruit(0.8, 3, 78), 0.93, 0.99), nuance(c, IVOIRE, 79), 0.55)
    use(k, IVOIRE[1], 0.9)
    return salit(k, 0.7, VASE)


def pince(c: Contexte, rivets=None) -> Couche:
    a, dos = c["a"], c["dos"]
    k = Couche(c, melange(nuance(c, CREME, 10), nuance(c, SARCELLE, 15), lisse(dos + 0.22 * c.bruit(3.0, 4, 1), -0.72, -0.35)), 0.42 + 0.08 * c.bruit(2.0, 3, 2), 0.0)
    k.pose(0.90 * lisse(dos + 0.20 * c.bruit(3.4, 4, 3), 0.52, 0.80) * lisse(a, 0.62, 0.48), nuance(c, OXYDE, 20), 0.48)
    k.pose(0.80 * lisse(a + 0.05 * c.bruit(2.0, 3, 4), 0.17, 0.07), nuance(c, OCRE, 25), 0.45)
    # moucheture claire, plus serrée vers le bas
    f1, _, idc = cellules(c.P, 1.35, c.graine + 5)
    k.pose(0.55 * lisse(f1, 0.36, 0.24) * (idc > 0.45) * lisse(dos, 0.45, -0.1), nuance(c, IVOIRE, 27), 0.45)
    doigt = lisse(a + 0.03 * c.bruit(2.0, 3, 6), 0.60, 0.74)
    k.pose(0.9 * doigt, nuance(c, CORNE, 30, 1.0, (0.2, 1, 1)), 0.30)
    k.pose(0.9 * c["molaire"], nuance(c, IVOIRE, 33), 0.35)
    k.pose(0.75 * c["grain"] * (1 - doigt), nuance(c, IVOIRE, 35), 0.5)
    k.pose(c["membrane"], nuance(c, JOINTURE, 40), 0.40)
    use(k, IVOIRE[1], 0.85, 0.46)
    salit(k, 0.95, VASE)
    return verdit(k, 0.4)


def lame(c: Contexte, rivets=None) -> Couche:
    a = c["a"]
    k = Couche(c, nuance(c, ((0.330, 0.255, 0.155), (0.600, 0.520, 0.385)), 10, 1.0, None), 0.40 + 0.06 * c["fil"], 0.0)
    k.pose(0.55 * lisse(-c["fil"], 0.1, 0.7), (0.215, 0.135, 0.070), 0.5)
    k.pose(0.75 * lisse(a + 0.12 * c.bruit(2.2, 4, 1), 0.42, 0.12), nuance(c, OCRE, 15), 0.45)
    k.pose(0.85 * c["fente"], (0.045, 0.024, 0.012), 0.7)
    # la corne noircit avant le tranchant, puis l'usage l'a poli
    e = a + 0.018 * c.bruit(1.8, 3, 2)
    k.pose(0.90 * lisse(e, 0.77, 0.89), nuance(c, CORNE, 20), 0.26)
    k.pose(0.92 * lisse(e, 0.955, 0.985), (0.52, 0.455, 0.35), 0.24)
    k.pose(0.7 * c["rayure"], (0.62, 0.55, 0.43), 0.45)
    k.pose(c["membrane"], nuance(c, JOINTURE, 40), 0.40)
    use(k, (0.66, 0.59, 0.46), 0.7, 0.32)
    return salit(k, 0.8, (0.030, 0.017, 0.010))


def tete(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange(nuance(c, CREME, 10), nuance(c, OCRE, 15), lisse(c.N[:, 2] + 0.3 * c.bruit(2.0, 3, 1), -0.35, 0.45)), 0.45, 0.0)
    k.pose(0.75 * c["grain"], nuance(c, IVOIRE, 20), 0.5)
    k.pose(0.9 * c["bouche"], (0.030, 0.010, 0.006), 0.45)
    use(k, IVOIRE[1], 0.8)
    return salit(k, 1.0, VASE)


def mandibule(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, nuance(c, CREME, 10), 0.42, 0.0)
    k.pose(0.7 * lisse(c.P[:, 2] + 0.8 * c.bruit(1.2, 3, 1), -2.6, -0.4), nuance(c, OCRE, 15), 0.45)
    k.pose(0.8 * c["chant"], nuance(c, CORNE, 18), 0.4)
    k.pose(0.7 * c["soie"], (0.060, 0.034, 0.016), 0.8)
    use(k, IVOIRE[1], 0.8)
    return salit(k, 1.0, (0.030, 0.014, 0.008))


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
    k.pose(0.65 * c["dehors"] * lisse(c["anneau"] + 0.15 * c.bruit(1.6, 3, 1), 0.42, 0.12), nuance(c, OXYDE, 20), 0.5)
    k.pose(0.75 * c["levre"] * lisse(c.bruit(1.4, 3, 2), -0.3, 0.2), nuance(c, IVOIRE, 25), 0.48)
    k.pose(0.6 * c["grain"], nuance(c, IVOIRE, 26), 0.5)
    use(k, IVOIRE[1], 0.8)
    salit(k, 1.0, VASE)
    return verdit(k, 0.6)


def antenne(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, nuance(c, JOINTURE, 10), 0.45, 0.0)
    return salit(k, 0.8, (0.03, 0.012, 0.006))


# ---- ce qu'il a ramassé ------------------------------------------------------------------------------------------------------
def tole(c: Contexte, rivets=None) -> Couche:
    x, y = c["qx"], c["qy"]
    peinture = melange((0.012, 0.105, 0.112), (0.040, 0.215, 0.205), 0.5 + 0.6 * c.bruit(5.0, 4, 1) + 0.25 * c.bruit(0.8, 3, 2))
    k = Couche(c, rouille(c), 0.86, 0.10)
    k.pose(0.55 * lisse(c.bruit(2.2, 4, 3), 0.0, 0.35), (0.055, 0.030, 0.020), 0.8, 0.35)
    # la peinture tient au milieu, elle s'écaille au bord, sous les rivets et le long des coups
    e = c.bruit(1.9, 5, 4) + 0.30 * c.rides(0.6, 3, 5)
    tient = lisse(e, 0.36, 0.24) * lisse(c["d"] + 0.6 * c.bruit(1.4, 3, 6), 0.30, 0.65) * (1 - 0.9 * lisse(c["rayure"], 0.1, 0.5)) * (1 - 0.75 * c.vif) * c["face"]
    k.pose(tient, peinture, 0.38 + 0.08 * c.bruit(1.0, 3, 7), 0.0)
    # reste de la marque peinte du bateau : un anneau rompu, coupé par le bord de la tôle
    r, an = np.hypot(x - 5.2, y + 1.2), np.degrees(np.arctan2(y + 1.2, x - 5.2))
    marque = lisse(np.abs(r - 4.5), 0.82, 0.70) * lisse(np.abs((an - 148 + 180) % 360 - 180), 14, 17)
    k.pose(0.92 * marque * tient * lisse(c.bruit(1.1, 4, 8), -0.45, -0.1), nuance(c, IVOIRE, 20), 0.5, 0.0)
    k.pose(0.55 * c["pres_rivet"] * (1 - c["rivet"]) * lisse(c.bruit(0.9, 3, 9), -0.3, 0.2), rouille(c, 7), 0.88, 0.05)
    k.pose(0.60 * c["rivet"], melange(rouille(c, 9), (0.18, 0.15, 0.13), lisse(c.bosse, 0.0, 0.5)), 0.6, 0.5)
    k.pose(0.85 * lisse(c["rayure"], 0.4, 0.8) * c["face"], (0.45, 0.42, 0.39), 0.38, 0.9)
    k.pose(0.8 * c.vif * lisse(c.bruit(1.2, 3, 10), -0.2, 0.2), (0.42, 0.36, 0.31), 0.42, 0.85)
    return salit(k, 0.9)


def feuillard(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, rouille(c), 0.85, 0.12)
    k.pose(0.70 * lisse(c.bruit(1.7, 4, 1), -0.05, 0.30), (0.050, 0.034, 0.027), 0.66, 0.55)
    k.pose(0.75 * c.vif * lisse(c.bruit(0.9, 3, 2), -0.4, 0.1), (0.40, 0.33, 0.28), 0.42, 0.9)
    k.pose(0.55 * c["rivet"], (0.16, 0.115, 0.090), 0.5, 0.7)
    return salit(k, 1.0)


def seve(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange(AMBRE[0], AMBRE[1], 0.25 + 0.65 * c["epais"] + 0.35 * c.bruit(1.3, 3, 1)), 0.15, 0.0)
    k.pose(0.55 * c["bulle"], (0.90, 0.52, 0.14), 0.2)
    k.pose(0.75 * lisse(c["epais"], 0.22, 0.0), (0.075, 0.024, 0.006), 0.35)
    k.alpha = np.clip(lisse(c["epais"], 0.25, 0.95) * (0.55 + 0.55 * c.bruit(1.8, 3, 2)), 0, 1)
    return k


def balane(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.340, 0.300, 0.235), (0.620, 0.580, 0.490), 0.5 + 0.5 * c.bruit(0.8, 3, 1) + 0.35 * (c["cote"] - 0.5)), 0.62, 0.0)
    k.pose(0.45 * lisse(c["cote"], 0.4, 0.0) * lisse(c.bruit(0.5, 3, 2), -0.2, 0.2), (0.175, 0.120, 0.130), 0.65)
    k.pose(0.9 * c["dedans"], melange((0.030, 0.022, 0.018), (0.20, 0.16, 0.12), lisse(c.ao, 0.15, 0.6)), 0.6)
    k.pose(0.6 * c["pied"], (0.070, 0.066, 0.048), 0.8)
    return salit(k, 0.9, VASE)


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
