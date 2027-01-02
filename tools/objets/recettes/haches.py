"""Haches du Brise-Strate, tenues à deux mains. Tranchant de 56 à 98 cm au-dessus de la prise, à 24 cm de l'axe."""
from __future__ import annotations

import math
from functools import partial

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier.bruits import cellules, cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import TAU
from .epees import PENCHE, _loin
from .forge import ACIER, AMBRE, BLEU, BRAISE, CORDE, CU, CU_V, CUIR_BLEU, CUIR_NOIR, CUIR_ROUX, FER, IV, acier, braise, collier, cordon_croise, frappe, fusee, ligature, lum, ovale, pierre, queue, raccourci, reperes, rivets
from .forge import manche as manche_

VUE = dict(az=-66, el=10, pose=[("y", 38), PENCHE], trapu=0.24, force=1.0)
TETE = 50.0                              # au-dessus, rien ne se raccourcit
OR = ("or_pale", M.orfevre, dict(graine=5))


Z = raccourci(TETE)
manche = partial(manche_, Z=Z)


def fer(o, pts, ep=2.4, fil=2.4, matiere=None, graine=0, relief=None, nom="fer", oeil=(77.0, 13.0), bosse=1.15, coups=8, trous=(), pas=None, lignes=None, aminci=0.62, tranche=0.0, use=True, libres=(), att=None):
    """Tête de hache dans son contour. `oeil` : hauteur et demi-hauteur du trou où passe le manche."""
    b = P.trace(pts, 0.14)
    if use:
        b = P.use(b, graine, 0.05, coups, (0.12, 0.55), zone=lambda x, z: np.abs(x) > 9)
    c = P.Contour(b, *[P.trace(t, 0.10) for t in trous])

    def h(d, x, z):
        r = ep / 2 * np.clip(d / fil, 0, 1) ** 0.85 * (1 - aminci * lisse(np.abs(x), 4, 17))
        return r + bosse * np.exp(-(x / 3.0) ** 4) * lisse(np.abs(z - oeil[0]), oeil[1], oeil[1] - 2.5) * np.clip(d / 0.6, 0, 1) ** 0.5
    bt = P.battu(graine, 2.4, 0.045, 0.003)
    m = P.plaque(c, h, lignes=(fil,) if lignes is None else lignes, relief=lambda x, z, d, k: bt(x, z, d, k) * lisse(d, fil * 0.6, fil * 1.3) + (relief(x, z, d, k) if relief else 0), pas=pas, tranche=tranche, aretes=libres)
    for n, f in (att or {}).items():
        m.att[n] = f(m.v[:, 0], m.v[:, 2])
    o.ajoute(nom, m, matiere or ACIER("acier_hache", graine=graine, fil=fil, rouille=0.25), vif=26)
    return h, c


def fin_hache(o, x=24.0, **k):
    reperes(o, lame_talon=(x, 0, 56), lame_pointe=(x, 0, 98), main_gauche=(0, 0, -40), **k)


OCRE = ("corde_ocre", M.corde, dict(clair=(0.560, 0.265, 0.075), sombre=(0.170, 0.066, 0.018), graine=7))


def oeil(r, k, plat, c=1.0):
    """Renflement du fer autour du manche : un demi-rond de rayon `r` qui se fond dans la joue."""
    def f(x, h):
        a = k * np.sqrt(np.clip(r * r - x * x, 0, None))
        return np.maximum(a, h) + 0.25 * c * np.exp(-((a - h) / (0.55 * c)) ** 2)
    return f


@recette("tide_axe", 158.0, budget=8000, **VUE)
def tide_axe(o):
    """Hache des marées : commune, l'arme du Brise-Strate. Un seul grand fer corroyé, dont les couches dessinent des lignes de
    niveau ; son bec se relève comme une vague. Talon court, manche de bois flotté où la mer a laissé trois lignes de sel,
    deux attelles rivées, et la tête tenue par une corde ocre croisée."""
    fil = 2.3
    bord = [(18.4, 104.2, 1), (22.4, 99.4), (25.0, 91.0), (25.9, 80.0), (25.0, 68.5), (22.4, 58.0), (18.6, 50.4, 1)]
    pts = [(-6.3, 72.6, 1), (-6.7, 78.0), (-6.5, 83.4, 1), (-3.0, 84.0), (2.6, 84.4), (7.4, 86.0), (11.4, 90.4), (13.6, 97.0), (15.2, 101.6)] + bord + [(17.4, 56.8), (14.4, 62.6), (9.4, 67.0), (3.0, 69.8), (-2.6, 71.6)]
    b = P.trace(pts, 0.12)
    tr = F.courbe(np.array([(p[0], p[1], 0.0) for p in bord]), 340)[:, :2]                     # le tranchant, du bec au talon
    plein = P.Contour(b)
    use = P.use(b, 41, 0.035, 9, (0.10, 0.42), zone=lambda x, z: (_loin(tr, x, z) < 0.6) & (z > 53) & (z < 102))
    ro = oeil(2.72, 0.80, 0.0)

    def demi(d, x, z):
        q = np.stack([x, z], -1)
        dc = _loin(tr, x, z)
        joue = 1.45 - 1.02 * lisse(x, 1.5, 15.0) + 0.30 * lisse(x, -2.5, -5.0)
        h = ro(x, joue)
        h = h * np.clip(dc / fil, 0, 1) ** 0.88
        h = h - 0.34 * np.sin(np.pi * np.clip((dc - fil) / 19.0, 0, 1)) * lisse(x, 2.9, 7.0)      # les joues sont creusées à la meule : la lumière y glisse
        ch = np.clip(plein.distance(q), 0, None)
        return np.maximum(h - 0.16 * lisse(ch, 0.34, 0.0) * lisse(dc, 0.6, 2.0), 0.012)
    bt = P.battu(41, 3.4, 0.016, 0.004)

    def rel(x, z, d, k):
        dc = _loin(tr, x, z)
        r = bt(x, z, d, k) * lisse(dc, fil * 0.8, fil * 1.4)
        # le talon a servi de marteau : son bord s'est refoulé
        return r + 0.16 * lisse(x, -5.7, -6.35) * (0.6 + 0.8 * fbm(np.stack([x, 0 * x + k, z], -1), 1.2, 3, 5))
    m = P.plaque(P.Contour(use), demi, aretes=[c for c in [np.array([(2.72, 70.2), (2.72, 84.2)]), np.array([(-2.72, 71.8), (-2.72, 83.9)]), np.array([(0.0, 71.0), (0.0, 84.1)])]] + [c for c in P.Contour(b).niveau(fil, 0.15 if F.fin() else 0.35) if len(c) > 8 and not F.fin()],
                 relief=rel, tranche=0.024, pas=0.13)
    m.att["d"] = _loin(tr, m.v[:, 0], m.v[:, 2])
    o.ajoute("fer", m, ("acier_marees", acier, dict(graine=41, fil=fil, rouille=0.20, use=0.5, feuillete=1.0, tache=0.18, couches=(13.0, 1.15, 0.62))), vif=30)
    ha = lambda x, z: demi(None, np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float)))

    # manche : une branche roulée par la mer
    Z = raccourci(60.0)
    bas, haut = Z(-52.0), 90.6
    noeuds_ = [(0.9, Z(33.0), 0.9), (3.9, Z(20.0), 0.7), (2.6, Z(47.0), 0.8), (5.4, Z(-24.0), 0.75), (1.9, 88.0, 0.5)]

    def rbois(t, s, r, z):
        p = np.stack([r * np.cos(t), r * np.sin(t), z], -1)
        h = 0.045 * fbm(p * (1, 1, 0.16), 0.55, 4, 3) - 0.10 * lisse(cretes(p * (1, 1, 0.10), 0.75, 3, 4), 0.74, 0.94) + 0.10 * fbm(p * (1, 1, 0.3), 3.2, 2, 8)
        for a, zn, k in noeuds_:
            e = np.hypot(((t - a + math.pi) % TAU - math.pi) * 1.55, (z - zn) * 0.75) / k
            h = h + 0.20 * k * np.exp(-e ** 2) - 0.16 * k * np.exp(-(e / 0.42) ** 2)
        return h
    zz = lambda t: bas + (haut - bas) * t
    pr = [(0, bas), (1.60, bas, "v")] + [(1.46 + 0.10 * math.exp(-(t / 0.08) ** 2) + 0.13 * math.exp(-((t - 0.95) / 0.16) ** 2) + 0.05 * math.sin(t * 23), zz(t)) for t in (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95)] + [(1.60, haut, "v"), (0, haut + 0.1)]
    o.ajoute("manche", F.tour(pr, section=ovale(0.80), relief=rbois), ("bois_marees", M.bois_sale, dict(graine=4, lignes=(Z(-27.0), Z(-22.5), Z(-19.0)))), vif=50)
    # coin de chêne et coin de fer, vus du dessus
    o.ajoute("coin", F.reunit([F.pave((2.3, 0.34, 1.2), 0.08, lambda v: 0.03 * fbm(v, 0.5, 3, 2)).bouge(0, 0.05, haut + 0.05)]), ("bois_coin", M.bois, dict(graine=7, clair=(0.25, 0.14, 0.066), sombre=(0.07, 0.034, 0.016))), vif=40)
    o.ajoute("coin_fer", F.pave((0.36, 1.5, 1.0), 0.06, lambda v: 0.03 * fbm(v, 0.5, 3, 3)).bouge(0.15, 0, haut + 0.10), FER, vif=40)
    # attelles de fer le long du manche, sous l'œil
    for f in (-1, 1):
        a = P.plaque(P.trace([(-0.55, Z(44.0) + 0.7), (0, Z(44.0), 1), (0.55, Z(44.0) + 0.7), (0.62, 60), (0.66, 71.5, 1), (-0.66, 71.5, 1), (-0.62, 60)]), P.biseau(0.30, 0.16, 0.7), relief=P.battu(6, 0.8, 0.030, 0.008), tranche=0.12, pas=0.07)
        o.ajoute(f"attelle{f}", a.bouge(0, f * 1.33, 0), FER, vif=40)
    rivets(o, [(0, Z(44.0) + 2.0), (0, Z(44.0) + 7.2), (0, 61.0)], 0.34, 1.44, ("laiton_rivet", M.laiton, dict(graine=5, oxy=0.5)), "rivets_attelle")
    # corde ocre : trois tours dessous, trois dessus, et la croix sur l'œil
    ligature(o, 67.4, 2.9, 2.12, 5, 2, OCRE, "corde_bas", 0.88)
    ligature(o, 87.3, 2.4, 2.10, 4, 5, OCRE, "corde_haut", 0.86)
    br = []
    for f in (-1, 1):
        for s in (-1, 1):
            for e in range(3):
                t = np.linspace(0, 1, 40)
                x = s * (1.95 - 3.9 * t) + (e - 1) * 0.10
                z = 68.0 + (e - 1) * 0.62 + (86.8 - 68.0) * t
                y = f * (ha(x, np.clip(z, 70.4, 83.9)) + 0.22 + 0.30 * np.exp(-((t - 0.5) / 0.13) ** 2) * (s > 0))
                br.append(F.corde(F.courbe(np.stack([x, y, z], 1), 80 if F.fin() else 9), 0.27, 3, poils=0.05 if F.fin() else 0, graine=e))
    o.ajoute("corde_croix", F.reunit(br), OCRE, vif=70)
    # prise du haut nouée de nacre, prise du bas en chanvre
    cordon_croise(o, Z(-9.6), Z(9.6), 1.40, 0.82, graine=5)
    fusee(o, Z(-49.0), Z(-32.0), 1.46, "corde", CORDE, graine=6, nom="prise_basse")
    queue(o, bas - 3.6, bas + 1.3, 2.10, 0.86, FER, "pied", relief=frappe(5, 0.9, 0.05, 0.012), profil=[(0, 0), (0.55, 0.02), (0.95, 0.20), (1.0, 0.55), (0.90, 0.74, "v"), (0.90, 1.0, "v"), (0, 1.0)])
    reperes(o, lame_talon=(24, 0, 56), lame_pointe=(24, 0, 98), main_gauche=(0, 0, -40))


@recette("keel_axe", 158.0, **VUE)
def keel_axe(o):
    """Hache de Quille : peu commune. Un morceau de quille découpé, ses rivets encore en place, ses balanes aussi."""
    def tole(x, z, d, k):
        r = -0.20 * np.exp(-((x - 8.6 - 0.25 * np.sin(z * 0.5)) / 0.16) ** 2) + 0.16 * lisse(x, 8.6, 8.2) * lisse(x, 3.6, 4.4)
        d1, d2, _ = cellules(np.stack([x, 0 * x, z], -1), 3.4, 7)
        return r + 0.10 * lisse(fbm(np.stack([x, 0 * x + k, z], -1), 3.0, 4, 8), 0.05, 0.25) - 0.06
    h, c = fer(o, [(-5.4, 67, 1), (-5.9, 88, 1), (3.0, 89.5, 1), (9.0, 94.5), (13.0, 95.5, 1), (14.2, 99.0, 1), (22.8, 98.2, 1), (25.4, 86), (25.6, 74), (23.6, 61, 1), (20.0, 58.0, 1), (16.5, 62.0, 1), (12.0, 60.5, 1), (9.0, 66.0), (3.0, 66.6, 1)], 2.6, 1.9,
               ("tole_quille", acier, dict(graine=43, fil=1.9, rouille=0.95, use=0.30, plat=((0.040, 0.026, 0.022), (0.115, 0.066, 0.048)))), 43, tole, coups=10)
    ep = lambda x, z: float(h(np.array([3.0]), np.array([x]), np.array([z]))[0]) - 0.02
    rivets(o, [(6.3, z) for z in (69.5, 74.5, 79.5, 84.5, 89.0)] + [(-4.0, z) for z in (70.5, 77.5, 84.5)], 0.98, ep, ("rivet_quille", M.fer, dict(graine=5, rouille=0.8)))
    # balanes
    g = np.random.default_rng(6)
    ba = []
    for x, z, r in ((13.6, 91.5, 1.25), (15.9, 90.0, 0.95), (12.2, 89.0, 0.85), (14.7, 87.6, 0.7), (17.2, 93.2, 0.75), (11.6, 64.6, 0.95), (13.4, 66.0, 0.7)):
        f = -1
        n = F.tour([(r, 0, "v"), (r * 0.80, r * 0.42), (r * 0.52, r * 0.78, "v"), (r * 0.40, r * 0.74), (r * 0.30, r * 0.28, "v"), (0, r * 0.24)], relief=lambda t, s, rr, zz: 0.10 * np.abs(np.sin(t * 3.0)) ** 0.5 * (s < 0.62) - 0.05)
        ba.append(n.tourne("z", g.uniform(0, 90)).matrice(F.vers((g.uniform(-0.15, 0.15), f, g.uniform(-0.15, 0.15))), (x, f * (ep(x, z) - 0.05), z)))
    o.ajoute("balanes", F.reunit(ba), ("balane", M.ivoire, dict(graine=8, clair=(0.60, 0.575, 0.52), sombre=(0.30, 0.27, 0.235))), vif=40)
    manche(o, haut=93, graine=6, prise=("corde", None), pied=CU)
    collier(o, 62.6, 2.2, 2.2, 1.95, 0.42, CU, "cercle", 3)
    collier(o, 91.2, 1.5, 2.1, 1.85, 0.36, CU, "cercle_haut", 4)
    fin_hache(o)


def strates_mat(g, graine=0, tons=(), fil=3.0, mousse=0.0):
    """Roche déposée banc par banc : chaque banc garde sa couleur, son grain, et le tranchant est poli."""
    p = g.pos()
    b = g.att("banc")
    n = len(tons)
    cl = g.rampe(b, [(max(0.0, min(1.0, (k + e) / n)), t) for k, t in enumerate(tons) for e in (0.04, 0.96)])
    q = p * (0.35, 1.0, 2.6)
    v = g.bruit(q, 0.9, 6, 0.62, 0.3, graine) * 0.75 + g.bruit(p, 0.16, 4, 0.7, 0, graine + 1) * 0.45
    c = cl * (0.42 + v * 0.95)
    gros = g.cellules(p * (0.7, 1, 1.3), 0.42, "F1").lisse(0.10, 0.06) * g.bruit(p, 2.2, 2, 0.5, 0, graine + 2).lisse(0.50, 0.60)
    c = g.mel(c, cl * 1.9 + 0.04, gros * 0.55)
    c = g.mel(c, (0.012, 0.010, 0.012), M.crasse(g, p, graine, 0.40, 0.45) * 0.92)
    m = (g.att("d") + (g.bruit(p, 0.9, 3, 0.55, 0.2, graine + 9) - 0.5) * 0.8).lisse(fil * 0.62, fil * 0.42)
    c = g.mel(c, cl * 0.9 + (0.10, 0.10, 0.105), m)
    return dict(couleur=c, rug=g.mel(0.82, 0.26, m), relief=(v - 0.6) * 0.10 * (1.0 - m * 0.9), vernis=m * 0.6, vernis_rug=0.12)


@recette("strata_axe", 158.0, **VUE)
def strata_axe(o):
    """Hache de Strate : rare. Taillée dans la roche d'Oréa, couche après couche. Un fil de sève court encore entre deux bancs."""
    zs = np.array([50, 60.0, 65.2, 71.4, 74.6, 81.2, 84.4, 90.2, 94.4, 108.0])
    dec = np.array([0.10, -0.62, 0.42, -0.35, 0.60, -0.80, 0.25, -0.55, 0.40])
    pli = lambda x, z: z + 0.10 * (x - 8) + 1.3 * np.sin(x * 0.20 + 0.6)
    joint = lambda x, zz: zz - 0.10 * (x - 8) - 1.3 * np.sin(x * 0.20 + 0.6)
    banc = lambda q: np.clip(np.searchsorted(zs, q, side="right") - 1, 0, len(dec) - 1)

    def lits(x, z, d, k):
        q = pli(x, z) + 0.30 * fbm(np.stack([x, 0 * x + k, z * 0.3], -1), 4.0, 3, 5)
        i = banc(q)
        j = np.min(np.abs(q[..., None] - zs[1:-1]), -1)
        e = np.stack([x, 0 * x + k * 3, z * 1.8], -1)
        r = dec[i] - 0.55 * np.exp(-(j / 0.20) ** 2)
        r = r + 0.20 * (0.5 - cretes(e * (0.45, 1, 1), 3.0, 4, 11 + 0)) * (dec[i] > 0) + 0.10 * fbm(e, 1.0, 4, 9)
        return r * lisse(d, 1.2, 2.8)
    pts = [(-6.4, 68, 1), (-7.2, 75), (-6.0, 86.5, 1), (0.5, 89.0, 1), (6.5, 88.0, 1), (11.0, 94.5, 1), (17.0, 96.0, 1), (22.6, 100.4, 1), (25.6, 90, 1), (26.6, 78), (24.6, 65, 1), (18.8, 54.6, 1), (15.4, 61.5, 1), (10.0, 63.0, 1), (6.2, 68.6, 1), (0.0, 66.4, 1)]
    tons = ((0.060, 0.058, 0.066), (0.36, 0.235, 0.120), (0.120, 0.074, 0.052), (0.42, 0.345, 0.245), (0.075, 0.074, 0.084), (0.30, 0.130, 0.065), (0.115, 0.110, 0.115), (0.40, 0.300, 0.180), (0.070, 0.068, 0.078))
    h, c = fer(o, pts, 5.0, 3.0, ("roche_strate", strates_mat, dict(graine=45, tons=tons, fil=3.0)), 45, lits, coups=16, aminci=0.45, bosse=0.9, att=dict(banc=lambda x, z: (banc(pli(x, z)) + 0.5) / len(dec)))
    # le fil de sève suit un joint
    for f in (-1, 1):
        x = np.linspace(-4.6, 22.6, 70)
        z = joint(x, 81.2)
        ok = c.distance(np.stack([x, z], 1)) > 1.4
        x, z = x[ok], z[ok]
        y = h(c.distance(np.stack([x, z], 1)), x, z)
        k = F.courbe(np.stack([x, f * (y - 0.06), z], 1), 260 if F.fin() else 12)
        o.ajoute(f"seve{f}", F.tube(k, lambda t: (0.52 + 0.17 * np.sin(t * 31) * np.sin(t * 12.7 + 1)) * np.clip(np.minimum(t, 1 - t) * 14, 0.15, 1) ** 0.5, aplati=0.7, haut=(0, 1, 0)), lum("seve_vive", AMBRE, 2.9), vif=80)
    manche(o, haut=93.5, graine=8, prise=("cuir", CUIR_NOIR), pied=CU_V)
    for k, (z, l) in enumerate(((69.0, 2.4), (85.6, 2.2))):
        collier(o, z, l, 3.8, 3.35, 0.55, CU_V, f"bride{k}", 5 + k)
    collier(o, 62.8, 1.3, 2.15, 1.9, 0.36, CU_V, "bague", 9)
    fin_hache(o, foyer=(8, 0, 80.4), lueur=AMBRE["couleur"])


@recette("faultline_axe", 160.0, **VUE)
def faultline_axe(o):
    """Ligne de Faille : épique. Une hache double que la terre a fendue : le côté droit est monté d'une main. La lumière passe dans la faille."""
    li = np.array([(-0.8, 104.0), (1.6, 97.0), (-0.9, 91.5), (1.2, 85.5), (-1.4, 79.0), (0.9, 73.5), (-0.8, 67.0), (0.7, 58.0)])
    fb = lambda n, s: F.reechantillonne(np.column_stack([li + [s, 0], 0 * li[:, 0]]), n)[:, :2]
    zst = lambda z: (z % 5.2) / 5.2
    st = lambda dz: (lambda x, z, d, k: (-0.30 * np.exp(-((zst(z - dz + 0.05 * np.abs(x) * np.sin(x * 0.3)) - 0.5) * 5.2 / 0.20) ** 2)) * lisse(d, 1.6, 2.6))
    mt = ("acier_faille", acier, dict(graine=47, fil=2.4, rouille=0.0, use=0.25, plat=((0.020, 0.024, 0.034), (0.058, 0.066, 0.086)), vif=(0.50, 0.54, 0.60)))
    droite = np.concatenate([fb(90, 0.85)[::-1], P.trace([(1.5, 58.0 + 3.6, 1), (5.0, 66.0), (10.0, 67.4), (15.0, 63.0), (19.6, 57.0, 1), (24.4, 68), (25.8, 80), (24.8, 92), (21.4, 102.6, 1), (16.4, 96.4), (11.0, 93.0), (5.2, 95.0), (0.8, 104.0, 1)], 0.14)[:-20]])
    gauche = np.concatenate([fb(90, -0.85), P.trace([(-0.8, 57.4, 1), (-4.0, 62.0), (-8.0, 62.6), (-12.4, 58.6), (-16.4, 53.6, 1), (-20.4, 63.0), (-21.6, 74), (-20.6, 85), (-17.6, 94.6, 1), (-13.2, 89.4), (-8.6, 87.0), (-4.4, 90.0), (-2.0, 102.0, 1)], 0.14)[:-12]])
    for n, b, dz in (("fer_droit", droite, 3.6), ("fer_gauche", gauche, 0.0)):
        cc = P.Contour(b)
        P_ = P.plaque(cc, lambda d, x, z: 1.30 * np.clip(d / 2.4, 0, 1) ** 0.85 * (1 - 0.55 * lisse(np.abs(x), 5, 18)) + 0.9 * np.exp(-(x / 3.4) ** 4) * np.clip(d / 0.5, 0, 1) ** 0.5, lignes=(2.4,), relief=lambda x, z, d, k, dz=dz: P.battu(48, 2.6, 0.03, 0.003)(x, z, d, k) + st(dz)(x, z, d, k))
        o.ajoute(n, P_, mt, vif=26)
        # filet d'ivoire de chaque côté de la faille
        s = 1 if dz else -1
        l = fb(120, s * 1.75)
        ok = (l[:, 1] > 64) & (l[:, 1] < 95)
        for f in (-1, 1):
            o.ajoute(f"filet_{n}{f}", F.tube(np.stack([l[ok, 0], np.full(ok.sum(), f * 2.02), l[ok, 1]], 1), 0.34, aplati=0.6, haut=(0, 1, 0)), IV, vif=60)
    l = fb(200, 0)
    ok = (l[:, 1] > 60) & (l[:, 1] < 101)
    o.ajoute("faille", F.tube(np.stack([l[ok, 0], 0 * l[ok, 0], l[ok, 1]], 1), lambda t: 0.46 * np.clip(np.minimum(t, 1 - t) * 6, 0.12, 1), aplati=2.6, haut=(0, 1, 0)), lum("lumiere_faille", BLEU, 5.0), vif=80)
    manche(o, haut=62.5, r=1.6, graine=10, prise=("cuir", CUIR_BLEU), pied=IV, matiere=("manche_sombre", M.bois, dict(graine=4, clair=(0.095, 0.064, 0.045), sombre=(0.028, 0.017, 0.012))))
    collier(o, 60.4, 3.2, 2.5, 2.2, 0.6, CU_V, "douille", 4)
    collier(o, 56.6, 1.2, 2.05, 1.8, 0.4, IV, "bague", 6)
    fin_hache(o, foyer=(0, 0, 80), lueur=BLEU["couleur"])


def montagne_mat(g, graine=0, neige=91.0, fil=2.0):
    """Roche bleutée ; la neige tient sur ce qui regarde le ciel et sur les sommets, la mousse plus bas."""
    p, n = g.pos(), g.normale()
    v = g.bruit(p * (1, 1, 0.7), 2.2, 6, 0.62, 0.4, graine)
    c = g.mel((0.030, 0.034, 0.046), (0.155, 0.160, 0.180), (v * 1.15 - 0.10).borne(0, 1))
    c = g.mel(c, (0.30, 0.31, 0.33), M.usure(g, p, graine, 0.60, 0.18) * 0.45)
    c = g.mel(c, (0.010, 0.010, 0.014), M.crasse(g, p, graine, 0.42, 0.45) * 0.9)
    j = (g.bruit(p, 1.9, 5, 0.6, 0.3, graine + 3) - 0.5)
    mo = ((p.z * -1.0 + 86.0) * 0.06 + j * 3.2 + n.z * 1.1 - 0.75).lisse(0.0, 0.35) * g.att("d").lisse(fil, fil + 1.5)
    c = g.mel(c, g.mel((0.030, 0.058, 0.012), (0.125, 0.185, 0.045), g.bruit(p, 0.18, 4, 0.65, 0, graine + 5)), mo * 0.9)
    ne = ((p.z - neige) * 0.16 + j * 2.6 + n.z * 1.35).lisse(0.05, 0.30)
    c = g.mel(c, g.mel((0.62, 0.72, 0.84), (0.90, 0.92, 0.94), g.att("occ")), ne)
    m = (g.att("d") + j * 0.8).lisse(fil * 0.75, fil * 0.5) * (1.0 - ne)
    c = g.mel(c, (0.27, 0.30, 0.35), m)
    return dict(couleur=c, rug=g.mel(g.mel(0.80, 0.62, ne), 0.22, m), relief=g.mel((v - 0.5) * 0.12, j * 0.05 + 0.10, ne) * (1.0 - m) + mo * g.bruit(p, 0.14, 4, 0.7, 0, graine + 6) * 0.05, sss=ne * 0.25, sss_rayon=0.4, vernis=m * 0.5)


@recette("mountain_sleep", 160.0, **dict(VUE, pose=[("y", 34), PENCHE]))
def mountain_sleep(o):
    """Sommeil de la Montagne : légendaire. Une montagne couchée, la paupière close. Elle ne touche pas le manche ; des pierres dorment autour."""
    crete = [(-8.4, 70.5, 1), (-9.8, 77), (-8.4, 84.5, 1), (-5.0, 87.0), (-1.2, 96.5, 1), (1.6, 92.0), (4.0, 98.5), (7.4, 108.0, 1), (10.2, 99.0), (12.8, 102.4, 1), (16.0, 95.2), (20.4, 99.4, 1), (24.4, 91), (27.2, 79), (25.8, 67), (20.6, 57.0, 1), (15.8, 62.6), (9.6, 64.2, 1), (4.0, 67.4), (-2.0, 66.0)]
    oe = F.courbe([(4.6, 0, 78.4), (7.8, 0, 75.0), (12.0, 0, 73.6), (16.2, 0, 74.8), (19.2, 0, 77.9)], 60)[:, [0, 2]]
    ar = [F.courbe([(x, 0, z) for x, z in l], 40)[:, [0, 2]] for l in (
        [(-1.2, 96.5), (-1.8, 91.0), (-4.2, 85.6), (-5.4, 78.0), (-4.8, 71.0)], [(7.4, 108.0), (6.4, 100.0), (7.6, 93.6), (5.2, 88.6), (1.6, 83.0), (-0.6, 75.0)],
        [(7.6, 93.6), (11.0, 89.0), (12.8, 86.0)], [(12.8, 102.4), (13.2, 95.4), (15.6, 90.6), (18.0, 86.4)], [(20.4, 99.4), (20.0, 92.6), (22.4, 86.0)], [(5.2, 88.6), (3.8, 90.2), (2.2, 91.8)])]

    def visage(x, z, d, k):
        q = np.stack([x, 0 * x + k * 3, z], -1)
        w = 0.55 * fbm(q, 2.6, 3, 21)
        r = np.zeros_like(x)
        for l, a, b in zip(ar, (2.3, 3.0, 1.7, 2.2, 1.9, 1.5), (3.4, 4.4, 2.4, 3.2, 2.8, 2.0)):
            r = np.maximum(r, a * np.clip(1 - (_loin(l, x, z) + w) / b, 0, 1) ** 0.85)
        bombe = np.clip(1 - np.hypot((x - 12) / 8.4, (z - 78.4) / 5.4), 0, 1)
        calme = lisse(bombe, 0.0, 0.30)
        r = r * (1 - calme) + 0.26 * (0.5 - cretes(q * (1, 1, 0.55), 3.2, 5, 13)) * 2 * (1 - calme) + 0.10 * fbm(q, 1.1, 5, 14)
        r = r + 1.55 * np.sqrt(np.clip(bombe * 1.4, 0, 1)) - 1.05 * np.exp(-(_loin(oe, x, z) / 0.42) ** 2)
        return r * lisse(d, 0.7, 2.6) - 0.5
    h, c = fer(o, crete, 5.4, 4.6, ("montagne", montagne_mat, dict(graine=51, fil=2.2)), 51, visage, coups=0, aminci=0.35, bosse=0.0, lignes=(2.0, 5.2), use=False)
    # filet de sommeil sous la paupière
    y = lambda x, z: h(c.distance(np.stack([x, z], 1)), x, z)
    for f in (-1, 1):
        k = np.stack([oe[:, 0], f * (y(oe[:, 0], oe[:, 1]) + (0.16 if F.fin() else 0.10)), oe[:, 1]], 1)
        o.ajoute(f"paupiere{f}", F.tube(k[2:-2], lambda t: 0.36 * np.clip(np.minimum(t, 1 - t) * 5, 0.08, 1) ** 0.7), lum("sommeil", AMBRE, 3.0), vif=80)
    # la tête flotte : une mâchoire d'or pâle l'attend sans la toucher
    manche(o, haut=56.0, r=1.62, graine=12, prise=("cuir", CUIR_BLEU), pied=OR, matiere=("manche_sombre", M.bois, dict(graine=4, clair=(0.095, 0.064, 0.045), sombre=(0.028, 0.017, 0.012))))
    for s in (-1, 1):
        q = F.courbe([(s * 0.5, 0, 52.4), (s * 2.3, 0, 55.6), (s * 5.0, 0, 58.6), (s * 6.0, 0, 62.6)], 60)
        o.ajoute(f"machoire{s}", F.tube(q, lambda t: 1.45 * (1 - 0.74 * t), aplati=1.35, haut=(0, 1, 0)), OR, vif=60)
    for k in range(3):
        collier(o, 53.0 - 1.9 * k, 1.15 - 0.22 * k, 2.25 - 0.08 * k, 2.0 - 0.07 * k, 0.40, OR, f"maree{k}", 4 + k)
    o.ajoute("songe", F.boule((0.95, 0.95, 1.55), centre=(0, 0, 60.2)), lum("songe", AMBRE, 3.0), vif=80, flotte=True)
    g = np.random.default_rng(9)
    pi = []
    for k, (x, yy, z, r) in enumerate(((-9.4, -2.2, 62.2, 2.3), (-14.0, 0.6, 69.4, 1.7), (10.6, -3.0, 56.2, 2.0), (-14.6, -1.2, 80.6, 1.35), (-10.6, 0.6, 91.4, 1.15), (15.4, -3.2, 52.6, 1.15))):
        e = F.eclat(r, 20 + k, 13, (1, 0.85, 0.72), 0.12)
        pi.append(e.tourne("x", g.uniform(0, 180)).bouge(x, yy, z))
    o.ajoute("pierres", F.reunit(pi), ("pierre_dort", pierre, dict(graine=53, clair=(0.27, 0.28, 0.31), sombre=(0.080, 0.084, 0.100), lit_=0.8, use=0.9)), vif=30, flotte=True)
    fin_hache(o, foyer=(12, 0, 74.4), lueur=AMBRE["couleur"], axe_flottant=dict(piece="pierres", centre=[0, 0, 62], axe=[0, 0, 1]))


@recette("slag_axe", 158.0, **VUE)
def slag_axe(o):
    """Hache de Scorie : rare. Ce que le haut-fourneau rejette, coulé en forme de hache avant de refroidir. Il n'a pas tout à fait refroidi."""
    def bulles(x, z, d, k):
        q = np.stack([x, 0 * x + 5 * k, z], -1)
        d1, d2, _ = cellules(q, 1.7, 15)
        d3, _, _ = cellules(q, 0.75, 16)
        return (-0.62 * lisse(d1, 0.62, 0.42) * (fbm(q, 4.0, 2, 17) > -0.05) - 0.24 * lisse(d3, 0.30, 0.20) + 0.42 * fbm(q, 3.0, 5, 18)) * lisse(d, 1.6, 3.0)
    pts = [(-6.8, 66.5), (-8.0, 75), (-6.4, 86), (-1.0, 90.5), (5.0, 90.0), (9.6, 95.0), (15.4, 96.0), (21.6, 101.0, 1), (25.0, 91), (26.0, 79), (24.2, 66), (19.0, 55.2, 1), (15.6, 61.0), (13.4, 57.6), (12.2, 61.6), (9.0, 60.6), (8.0, 54.8), (6.8, 61.2), (3.0, 65.6), (-2.0, 64.4)]
    fer(o, pts, 5.0, 2.6, ("scorie", _scorie, dict(graine=55, fil=2.6)), 55, bulles, coups=9, aminci=0.45, bosse=0.8, pas=0.16)
    manche(o, haut=93.0, graine=14, prise=("cuir", CUIR_NOIR), pied=CU_V, matiere=("manche_brule", M.bois, dict(graine=6, clair=(0.080, 0.050, 0.034), sombre=(0.020, 0.012, 0.009))))
    collier(o, 60.8, 2.2, 2.3, 2.0, 0.5, CU_V, "douille", 3)
    collier(o, 91.8, 1.8, 2.3, 2.0, 0.5, CU_V, "bague_haute", 4)
    fin_hache(o, foyer=(8, 0, 78), lueur=BRAISE["couleur"])


def _scorie(g, graine=0, fil=2.6):
    a, b = braise(g, graine, 5.5, 2.6, (0.022, 0.019, 0.019), 0.085), acier(g, graine + 1, fil, rouille=0.15, vif=(0.40, 0.375, 0.36))
    d = g.att("d")
    m = d.lisse(fil * 1.10, fil * 0.86)
    p = g.pos()
    c = g.mel(a["couleur"], (0.105, 0.074, 0.056), M.usure(g, p, graine, 0.62, 0.2) * 0.8)
    coul = g.bruit(p, 7.0, 3, 0.5, 0, graine + 3).lisse(0.50, 0.62)      # le feu ne reste que par endroits
    return dict(couleur=g.mel(c, b["couleur"], m), rug=g.mel(0.62, b["rug"], m), metal=g.mel(0.15, 1.0, m), relief=g.mel(a["relief"], b["relief"], m), lueur=a["lueur"] * coul * (1.0 - m), force=5.5)


@recette("anchor_tooth", 160.0, **VUE)
def anchor_tooth(o):
    """Dent d'Ancre : épique. Une patte de l'Ancre arrachée au Titan. La rouille s'écaille, le métal dessous est rouge et propre comme une plaie."""
    croute = lambda x, z: fbm(np.stack([x, 0 * x, z], -1), 5.0, 5, 57) + 0.045 * (9.0 - np.abs(x - 5))

    def ecailles(x, z, d, k):
        q = np.stack([x, 0 * x + 4 * k, z], -1)
        m = lisse(croute(x, z), 0.02, 0.06)
        return m * (0.48 + 0.34 * fbm(q, 1.5, 5, 58) - 0.34 * lisse(cretes(q, 2.4, 3, 59), 0.60, 0.80)) * lisse(d, 0.7, 1.7)
    # le bras part du manche, se courbe, et finit en patte pointue tournée vers le haut
    pts = [(-3.6, 60.0, 1), (-4.2, 74), (-4.0, 88.0, 1), (0.4, 90.5), (4.6, 88.6), (7.0, 82.5), (11.0, 78.4), (15.0, 79.6), (16.2, 85.0), (13.4, 88.6, 1), (17.6, 94.6), (24.8, 103.6, 1), (26.8, 92.0), (28.0, 80.0, 1), (25.6, 80.4), (22.0, 70.0), (15.0, 62.6), (7.4, 60.0), (3.0, 56.6), (0.0, 55.8)]
    fer(o, pts, 4.4, 2.0, ("fer_ancre", _ancre, dict(graine=57, fil=2.0)), 57, ecailles, coups=7, aminci=0.35, bosse=0.9)
    # la plaie : une veine de lumière au creux du bras
    for f in (-1, 1):
        k = F.courbe([(0.8, f * 3.0, 76.0), (4.4, f * 2.45, 71.6), (9.6, f * 1.95, 69.8), (15.8, f * 1.75, 73.0), (20.6, f * 1.45, 80.4), (22.8, f * 1.12, 88.0)], 200)
        o.ajoute(f"plaie{f}", F.tube(k, lambda t: (0.30 + 0.10 * np.sin(t * 27)) * np.clip(np.minimum(t, 1 - t) * 9, 0.1, 1), haut=(0, 1, 0), aplati=0.7), lum("plaie", BRAISE, 4.6), vif=80)
    # l'organeau rompu, en ivoire
    t = np.linspace(0.55, TAU - 0.55, 140)
    o.ajoute("organeau", F.tube(np.stack([3.9 * np.sin(t), 0 * t, 95.0 - 3.9 * np.cos(t)], 1) if False else np.stack([3.9 * np.cos(t + math.pi / 2), 0 * t, 95.4 + 3.9 * np.sin(t + math.pi / 2)], 1), lambda u: 0.92 * np.clip(np.minimum(u, 1 - u) * 14, 0.5, 1) ** 0.5, haut=(0, 1, 0)), IV, vif=60)
    manche(o, haut=93.0, r=1.62, graine=16, prise=("cuir", CUIR_ROUX), pied=IV, matiere=("manche_sombre", M.bois, dict(graine=4, clair=(0.095, 0.064, 0.045), sombre=(0.028, 0.017, 0.012))))
    collier(o, 58.2, 2.4, 2.3, 2.0, 0.5, CU_V, "douille", 3)
    collier(o, 90.0, 1.8, 2.4, 2.1, 0.5, CU_V, "bague_haute", 5)
    # trois maillons pendent encore
    ma = []
    for k in range(3):
        t = np.linspace(0, TAU, 80, endpoint=False)
        q = np.stack([1.15 * np.cos(t), 0 * t, 1.75 * np.sin(t)], 1)
        ma.append(F.tube(q, 0.42, ferme=True, haut=(0, 1, 0)).tourne("z", 90 * (k % 2)).tourne("y", 10 * k).bouge(-4.6 - 0.35 * k, 0.4 * (k % 2), 57.2 - 2.6 * k))
    o.ajoute("chaine", F.reunit(ma), ("fer_maillon", M.fer, dict(graine=9, rouille=0.9)), vif=60, flotte=True)
    fin_hache(o, foyer=(12, 0, 71), lueur=BRAISE["couleur"])


def _ancre(g, graine=0, fil=2.0):
    p = g.pos()
    a = acier(g, graine, fil, rouille=0.0, use=0.12, plat=((0.105, 0.026, 0.018), (0.255, 0.070, 0.046)), vif=(0.60, 0.40, 0.36))
    x = g.att("rouille")
    m = x.lisse(0.30, 0.70)
    v = g.bruit(p, 0.7, 5, 0.65, 0.4, graine + 4)
    c = g.mel((0.075, 0.026, 0.012), (0.34, 0.135, 0.045), v.lisse(0.30, 0.72))
    c = g.mel(c, (0.020, 0.010, 0.008), M.crasse(g, p, graine, 0.42, 0.45) * 0.9)
    m = (g.att("courb") * 0.0 + (g.bruit(p, 5.0, 5, 0.55, 0.0, graine + 9) - 0.46) * 9.0).borne(0, 1) * g.att("d").lisse(0.9, 1.8)
    return dict(couleur=g.mel(a["couleur"], c, m), rug=g.mel(a["rug"], 0.92, m), metal=g.mel(a["metal"], 0.05, m), relief=g.mel(a["relief"], (v - 0.5) * 0.14, m))


def _or_vif(g, graine=0):
    """Pièce d'or pâle qui garde sa propre lumière."""
    r = M.orfevre(g, graine)
    r["couleur"] = g.mel((0.0, 0.0, 0.0), r["couleur"], 0.45)
    r["lueur"], r["force"] = g.mel((1.0, 0.10, 0.003), (1.0, 0.34, 0.02), g.att("occ")), 0.80
    return r


@recette("unpaid_watch", 162.0, **VUE)
def unpaid_watch(o):
    """La Garde impayée : légendaire. Douze trous pour douze soldes jamais versées. La douzième pièce flotte, toute proche, et ne tombe pas."""
    tr = []
    for k in range(12):
        a = math.radians(-58 + 118 * k / 11)
        r = 15.2 + (0.9 if k % 2 else -0.6)
        tr.append((1.6 + r * math.cos(a), 78.4 + 1.12 * r * math.sin(a)))
    trous = [[(x + 1.12 * math.cos(t), z + 1.12 * math.sin(t)) for t in np.linspace(0, TAU, 14, endpoint=False)] for x, z in tr]

    def rebord(x, z, d, k):
        r = np.min([np.hypot(x - a, z - b) for a, b in tr], 0)
        l = np.abs(np.hypot(x - 1.6, (z - 78.4) / 1.12) - 11.6)
        return 0.22 * np.exp(-((r - 1.55) / 0.22) ** 2) - 0.26 * np.exp(-(l / 0.17) ** 2) * (x > 4) + 0.05
    pts = [(-3.6, 66, 1), (-4.2, 90, 1), (0.0, 91.0), (2.4, 98.0), (3.4, 112.0, 1), (5.6, 99.0), (8.6, 95.6), (13.6, 97.6), (20.0, 101.6, 1), (24.8, 92), (26.4, 78.4), (24.6, 65), (19.4, 55.4, 1), (13.8, 59.6), (8.0, 63.6), (2.0, 65.4)]
    fer(o, pts, 2.8, 2.2, ("acier_garde", acier, dict(graine=61, fil=2.2, rouille=0.05, use=0.30, plat=((0.022, 0.021, 0.023), (0.064, 0.060, 0.060)), vif=(0.56, 0.535, 0.50))), 61, rebord, coups=5, trous=trous, bosse=1.1)
    # bec arrière
    b = P.plaque(P.trace([(-3.4, 82.6, 1), (-9.0, 83.0), (-15.4, 77.4, 1), (-9.4, 78.0), (-5.6, 74.6), (-3.4, 74.0, 1)]), lambda d, x, z: 1.35 * np.clip(d / 1.6, 0, 1) ** 0.8, lignes=(1.5,), relief=P.battu(62, 2.0, 0.03, 0.003))
    o.ajoute("bec", b, ("acier_garde", acier, dict(graine=61, fil=2.2, rouille=0.05, use=0.30, plat=((0.022, 0.021, 0.023), (0.064, 0.060, 0.060)), vif=(0.56, 0.535, 0.50))), vif=26)
    # la pièce qui flotte devant le dernier trou
    piece = lambda: F.tour([(0, -0.24), (1.45, -0.24), (1.62, -0.14, "v"), (1.62, 0.14, "v"), (1.45, 0.24), (0, 0.24)], relief=lambda t, s, r, z: 0.07 * lit("embleme", r * np.cos(t) / 1.18, r * np.sin(t) / 1.18) * (r < 1.16) * np.sign(z))
    x, z = tr[-1]
    p = np.array([x + 1.4, -3.4, z + 2.6])
    o.ajoute("solde", piece().matrice(F.vers((0.35, -1, 0.35)), p), ("solde", _or_vif, dict(graine=3)), vif=50, flotte=True)
    manche(o, haut=92.0, r=1.60, graine=18, prise=("cuir", CUIR_NOIR), pied=OR, matiere=("manche_cendre", M.bois, dict(graine=8, clair=(0.150, 0.130, 0.115), sombre=(0.050, 0.041, 0.036))))
    collier(o, 63.4, 2.4, 2.3, 2.0, 0.5, OR, "douille", 3)
    collier(o, 89.4, 1.6, 2.35, 2.05, 0.5, OR, "bague_haute", 5)
    # le reçu, noué au manche : « à rendre »
    def recu(u, v):
        xx, zz = -2.4 - 3.9 * v, 60.6 - 7.6 * u - 0.6 * v
        return np.stack([xx + 0.3 * np.sin(u * 5), -0.9 - 0.85 * np.sin(u * 3.0 + v * 1.4) * u, zz], -1)
    m = F.nappe(recu, 90 if F.fin() else 5, 60 if F.fin() else 3)
    e = F.epaissit(m, 0.06)
    o.ajoute("recu", e, ("papier_recu", M.papier, dict(graine=5, clair=(0.72, 0.62, 0.44), sombre=(0.42, 0.31, 0.17))), vif=80)
    li = []
    for k in range(5):
        u = 0.22 + 0.13 * k
        v = np.linspace(0.16, 0.80 - 0.22 * (k == 4), 40)
        q = recu(np.full(40, u) + 0.008 * np.sin(v * 60 + k), v) + [0, -0.06, 0]
        li.append(F.tube(q, 0.075, aplati=0.5))
    if F.fin():
        o.ajoute("ecriture", F.reunit(li), ("encre_recu", M.uni, dict(couleur=(0.030, 0.018, 0.016), rug=0.7)), vif=80)
    t = np.linspace(0, TAU, 60)
    o.ajoute("ficelle", F.corde(np.stack([1.95 * np.cos(t), 1.75 * np.sin(t), 60.9 + 0.2 * np.sin(t)], 1), 0.16, poils=0.05), CORDE, vif=70)
    fin_hache(o, foyer=tuple(p), lueur=AMBRE["couleur"], axe_flottant=dict(piece="solde", centre=[float(v) for v in p], axe=[0, 0, 1]))
