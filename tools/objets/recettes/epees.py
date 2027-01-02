"""Épées, sabres et dague du Bretteur des Plis. Pointe entre 96 et 112 cm de la prise, talon à 12 cm."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import TAU
from .forge import ACIER, AMBRE, BRAISE, CU, CU_V, CUIR_BLEU, CUIR_NOIR, CUIR_ROUX, FER, IV, VIOLET, agrafe, ambre_clair, brise, cabochon, cordon_croise, coulee, finit, frappe, fusee, lum, nacre_mat, ovale, queue, reperes, virole

PENCHE = ((0.940, 0.342, 0.0), -20)      # la lame se couche un peu, pour que son plat prenne la lumière
VUE = dict(az=-70, el=10, pose=[("y", 45), PENCHE], trapu=0.37, force=1.25)
SEVE = ("seve_durcie", M.sceau, dict(graine=4))


def hauteur(z1, bout=112.0, z0=12.0):
    """Hauteur réelle d'un point de la lame dessinée jusqu'à `z1` : la pointe arrive à `bout`, là où les gestes la règlent."""
    k = (bout - z0) / (z1 - z0)
    return lambda z: z0 + F.long((z - z0) * k)


def _loin(l, x, z):
    """Distance de chaque point à une ligne brisée du plan (x, z)."""
    p = np.stack([x, z], -1)[..., None, :]
    a, b = l[:-1], l[1:]
    d = b - a
    u = np.clip(((p - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
    return np.linalg.norm(p - a - u[..., None] * d, axis=-1).min(-1)


def lame(o, pts, ep=0.72, fil=1.05, gorge=None, matiere=None, graine=0, coups=7, relief=None, nom="lame", z0=12.0, bout=112.0, pas=None, aretes=(), dessous=None, trous=(), tranche=0.0, demi=None):
    """Lame découpée dans un contour. `gorge` : (x, demi-largeur, z début, z fin, profondeur)."""
    H = hauteur(max(p[1] for p in pts), bout, z0)
    b = P.trace([(p[0], H(p[1])) + tuple(p[2:]) for p in pts])
    b = P.use(b, graine, 0.03, coups, (0.06, 0.28), zone=lambda x, z: z > H(z0 + 8))
    c = P.Contour(b, *[P.trace([(p[0], H(p[1])) + tuple(p[2:]) for p in t]) for t in trous])
    bt = P.battu(graine, 1.5, 0.014, 0.002)

    def h(d, x, z):
        r = P.biseau(ep, fil)(d, x, z) if demi is None else demi(d, x, z)
        if gorge:
            x0, l, a, e, pr = gorge
            xc = x0(z) if callable(x0) else x0
            r = r - pr * np.clip(1 - ((x - xc) / l) ** 2, 0, 1) ** 0.5 * lisse(z, H(a), H(a) + 2.0) * lisse(z, H(e) + 1.0, H(e) - 5.0)
        return r

    def rel(x, z, d, cote):
        r = bt(x, z, d, cote) * lisse(d, fil * 0.7, fil * 1.3)
        return r + (relief(x, z, d, cote) if relief else 0)
    m = P.plaque(c, h, aretes=aretes, lignes=(fil,), relief=rel, pas=pas, tranche=tranche)
    o.ajoute(nom, m, matiere or ACIER(graine=graine, fil=fil), vif=26)
    return H, h, c


def coupe(b, l, jeu):
    """Partage un contour fermé de part et d'autre d'une ligne brisée qui le traverse de gauche à droite.

    `jeu(x)` : vide laissé entre les deux morceaux. Renvoie le morceau du bas, puis celui du haut."""
    zf = lambda x: np.interp(x, l[:, 0], l[:, 1])
    s = b[:, 1] - zf(b[:, 0])
    r = []
    for sens in (-1, 1):
        k = s * sens > jeu(b[:, 0]) / 2
        i = int(np.flatnonzero(k & ~np.roll(k, 1))[0])
        q = np.roll(b, -i, 0)[np.roll(k, -i)]
        x = np.linspace(q[-1, 0], q[0, 0], max(int(abs(q[-1, 0] - q[0, 0]) / 0.06), 3))[1:-1]
        r.append(np.concatenate([q, np.stack([x, zf(x) + sens * jeu(x) / 2], 1)]))
    return r


def acier_recousu(g, chaude=1.0, **k):
    """Acier cassé puis recuit pour la couture : autour de la cassure, le feu a laissé ses couleurs, du brun au bleu."""
    r = ACIER()[1](g, **k)
    if F.icone():                                     # en petit, des couleurs franches passeraient pour une magie
        chaude *= 0.45
    p = g.pos()
    f = g.att("casse") + (g.bruit(p, 1.1, 4, 0.6, 0.3, 77) - 0.5) * 0.9
    t = g.rampe(f.borne(0, 2.6), [(0.0, (0.030, 0.026, 0.028)), (0.12, (0.085, 0.080, 0.088)), (0.30, (0.060, 0.105, 0.190)), (0.44, (0.150, 0.070, 0.165)), (0.58, (0.290, 0.130, 0.070)), (0.76, (0.420, 0.300, 0.150)), (1.0, (0.38, 0.378, 0.376))])
    a = f.lisse(2.4, 0.9) * 0.56 * chaude * g.bruit(p, 2.2, 3, 0.6, 0.3, 78).borne(0.30, 0.62, 0.45, 1.0)
    r["couleur"] = g.mel(r["couleur"], t, a)
    r["rug"] = g.mel(r["rug"], 0.34, a * 0.6)
    return r


def _rond(x, z, r, n=18):
    a = np.linspace(0, TAU, n, endpoint=False)
    return np.stack([x + r * np.cos(a), z + r * np.sin(a)], 1)


LAITON = ("laiton_arme", M.laiton, dict(graine=3, oxy=0.55))
VERMILLON = ("fil_vermillon", M.corde, dict(clair=(0.560, 0.085, 0.036), sombre=(0.175, 0.018, 0.010), graine=4))


@recette("iron_suture", 108.0, budget=8000, **VUE)
def iron_suture(o):
    """Lame de Suture : commune, l'arme du Bretteur des Plis. Large et droite, cassée net puis recousue : cinq points de laiton
    tordu traversent la gorge de biais, le feu du forgeron a bleui la cassure. Un quillon se recourbe en crochet, l'autre est
    resté court. Douze croisements de cordon de nacre sur la poignée, et la place vide du treizième."""
    ep, fil, gorge = 0.80, 1.25, (0.0, 0.92, 14.5, 86, 0.19)
    H = hauteur(100)
    b = P.trace([(p[0], H(p[1])) + tuple(p[2:]) for p in [(-2.45, 12, 1), (-2.62, 30), (-2.60, 62), (-2.35, 83), (-1.35, 93.5), (0.35, 100, 1), (1.75, 92.5), (2.60, 82), (2.78, 60), (2.72, 30), (2.55, 12, 1)]], 0.10)
    # une vieille fêlure part du tranchant, arrêtée par un trou
    zk = H(80)
    k0 = int(np.argmin(np.hypot(b[:, 0] - 2.66, b[:, 1] - zk)))
    sens = np.sign(b[(k0 + 3) % len(b), 1] - b[k0 - 3, 1])
    fe = np.array([(0.02, -0.05), (-0.50, 0.14), (-0.86, 0.06), (-1.30, 0.34), (-1.34, 0.38), (-0.90, 0.16), (-0.52, 0.25), (0.02, 0.09)])[:: 1 if sens > 0 else -1]
    plein = P.use(b, 5, 0.03, 12, (0.07, 0.30), zone=lambda x, z: (z > H(22)) & (np.abs(z - H(54)) > 3.5) & (np.abs(z - zk) > 1.2))
    b = np.concatenate([plein[:k0 - 1], plein[k0] + fe, plein[k0 + 2:]])
    zc = H(54)
    l = np.array([(-3.4, -2.9), (-2.5, -2.3), (-2.05, -1.55), (-1.62, -1.75), (-1.15, -0.55), (-0.62, -0.70), (-0.20, 0.10), (0.32, -0.12), (0.80, 0.95), (1.22, 0.80), (1.70, 1.75), (2.25, 1.62), (2.75, 2.35), (3.4, 2.6)])
    x = np.linspace(-3.4, 3.4, 140)
    l = np.stack([x, zc + np.interp(x, l[:, 0], l[:, 1]) + (0.07 * fbm(np.stack([x, 0 * x, 0 * x], -1), 0.5, 3, 4) if F.fin() else 0)], 1)
    jeu = lambda x: 0.16 + 0.055 * (x + 2.6)
    entier = P.Contour(plein)
    bas, haut = coupe(b, l, jeu)
    za = lambda x: np.interp(x, l[:, 0], l[:, 1])
    xb = np.array([-1.90, -1.02, -0.10, 0.82, 1.72])
    xa = xb + 0.42
    zb, zh = za(xb) - 1.28, za(xa) + 1.22
    bt = P.battu(5, 1.6, 0.016, 0.003)

    def demi(d, x, z):
        d = np.maximum(entier.distance(np.stack([x, z], -1)), 0)
        r = P.biseau(ep, fil)(d, x, z)
        x0, w, a, e, pr = gorge
        return np.maximum(r - pr * np.clip(1 - ((x - x0) / w) ** 2, 0, 1) ** 0.55 * lisse(z, H(a), H(a) + 1.6) * lisse(z, H(e) + 1.0, H(e) - 7.0), 0.012)

    mat = ("acier_suture", acier_recousu, dict(graine=5, fil=fil, rouille=0.24, use=0.5, plat=((0.017, 0.018, 0.022), (0.060, 0.060, 0.066))))
    for nom, c, pts in (("lame_bas", bas, [(xb, zb)]), ("lame_haut", haut, [(xa, zh)])):
        trous = [_rond(x, z, 0.27) for a_, z_ in pts for x, z in zip(a_, z_)]
        if nom == "lame_haut":
            trous.append(_rond(2.66 - 1.36, zk + 0.36, 0.15))
        m = P.plaque(P.Contour(c, *trous), demi, lignes=(), aretes=[q for q in entier.niveau(fil, 0.12)] if F.fin() else [q[(q[:, 1] < zc + 3.5) if nom == "lame_bas" else (q[:, 1] > zc - 3.5)] for q in entier.niveau(fil, 0.3)],
                     relief=lambda x, z, d, k: bt(x, z, np.maximum(entier.distance(np.stack([x, z], -1)), 0), k) * lisse(entier.distance(np.stack([x, z], -1)), fil * 0.7, fil * 1.3), tranche=0.024, pas=0.10)
        q = m.v[:, [0, 2]]
        m.att["d"] = np.maximum(entier.distance(q), 0)
        m.att["casse"] = _loin(l, q[:, 0], q[:, 1])
        if nom == "lame_haut":                       # les deux moitiés ne se rejoignent pas tout à fait
            a = math.radians(-0.35)
            dz, dx = m.v[:, 2] - zc, m.v[:, 0].copy()
            m.v[:, 0], m.v[:, 2] = dx * math.cos(a) + dz * math.sin(a) + 0.10, zc + dz * math.cos(a) - dx * math.sin(a)
            m.v[:, 1] += 0.055
        o.ajoute(nom, m, mat, vif=26)
    ha = lambda x, z: demi(None, np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float)))
    # la brasure a coulé dans la cassure, sans la remplir
    for f in (-1, 1):
        for n, (x0, x1) in enumerate(((-2.35, -0.55), (0.10, 1.35))):
            x = np.linspace(x0, x1, 40)
            c = np.stack([x, f * (ha(x, za(x)) * 0.80), za(x)], 1)
            o.ajoute(f"brasure{f}{n}", F.tube(F.courbe(c, 160 if F.fin() else 8), lambda t: (0.17 + 0.05 * np.sin(t * 19 + n)) * np.clip(np.minimum(t, 1 - t) * 8, 0.2, 1) ** 0.5, aplati=0.6, haut=(0, 1, 0)), LAITON, vif=80)
    # le fil : un surjet, de biais devant, de biais derrière
    w, r0 = [], 0.285 if F.icone() else 0.215
    for k in range(5):
        yb, yh = float(ha(xb[k], zb[k])[0]) + r0 * 0.75, float(ha(xa[k], zh[k])[0]) + r0 * 0.75
        ym = max(float(ha(0.5 * (xb[k] + xa[k]) + e, 0.5 * (zb[k] + zh[k]))[0]) for e in (-0.5, 0, 0.5)) + r0 * 1.15
        if k == 0:
            w += [(xb[0] - 0.9, yb + 0.02, zb[0] - 0.9), (xb[0] - 0.35, yb + 0.05, zb[0] - 0.35)]
        w += [(xb[k], yb, zb[k] - 0.06), (xb[k], 0, zb[k] - 0.02), (xb[k], -yb, zb[k] + 0.02), (0.72 * xb[k] + 0.28 * xa[k], -ym, 0.72 * zb[k] + 0.28 * zh[k]), (0.28 * xb[k] + 0.72 * xa[k], -ym - 0.02, 0.28 * zb[k] + 0.72 * zh[k]), (xa[k], -yh, zh[k] - 0.02), (xa[k], 0.055, zh[k] + 0.02), (xa[k], yh + 0.055, zh[k])]
        if k < 4:
            w += [(0.66 * xa[k] + 0.34 * xb[k + 1], ym + 0.10, 0.66 * zh[k] + 0.34 * zb[k + 1]), (0.34 * xa[k] + 0.66 * xb[k + 1], ym + 0.10, 0.34 * zh[k] + 0.66 * zb[k + 1])]
    w += [(xa[4] + 0.15, yh + 0.12, zh[4] + 0.7), (xa[4] - 0.25, yh + 0.14, zh[4] + 1.25)]
    o.ajoute("points", F.corde(F.courbe(np.array(w), 900 if F.fin() else 260), r0, 2, pas=1.05, haut=(0, 1, 0)), LAITON, vif=60)
    # l'ancienne fêlure tient par deux points
    ag = []
    for dx, h_ in ((-0.45, 1.35), (-1.0, 1.05)):
        for f in (-1, 1):
            yy = float(ha(2.66 + dx, zk + 0.1)[0])
            ag.append(agrafe((2.66 + dx, f * (yy + 0.02), zk + 0.12), (0.18, 1.0), h_, 0.15, 0.115, face=f, pique=0.25))
    o.ajoute("vieux_points", F.reunit(ag), LAITON, vif=60)

    # garde de laiton : une barre forgée, un crochet devant, un moignon fendu derrière, deux languettes sur la lame
    def g_(p):
        q = p * (1, 1.0, 1)
        r = Q.chaine(q, [(0.5, 0, 11.35), (3.2, 0, 11.60), (5.4, 0, 12.45), (6.9, 0, 14.05), (7.25, 0, 16.0), (6.55, 0, 17.45), (5.35, 0, 17.70), (4.70, 0, 16.85)], [1.02, 0.92, 0.80, 0.70, 0.60, 0.50, 0.42, 0.36], 0.35)
        r = Q.union(r, Q.chaine(q, [(-0.5, 0, 11.35), (-3.0, 0, 11.10), (-4.9, 0, 10.55)], [1.02, 0.90, 0.98], 0.35), 0.4)
        r = Q.union(r, Q.pave(q, (0.02, 0, 11.45), (5.7, 2.55, 2.1), 0.35), 0.45)
        r = Q.moins(r, Q.pave(q, (-5.7, 0, 10.35), (1.7, 3.0, 0.24), 0.05), 0.10)                 # bout fendu au burin
        for f in (-1, 1):
            r = Q.union(r, Q.pave(q, (0.0, f * 0.62, 13.3), (1.75, 0.62, 3.5), 0.18), 0.22)
        for xg in (-3.45, 3.55):                                                                # deux filets limés
            r = Q.moins(r, Q.tore(q, (xg, 0, 11.35 if xg < 0 else 11.72), 1.10, 0.14, axe=0), 0.06)
        u = (q[..., 0] + 0.55 * (q[..., 2] - 11.45)) / 1.25                                     # la bande de laiton est repliée trois fois
        pli = (u + 0.5) % 1.0
        dedans = lisse(np.abs(q[..., 0]), 2.55, 2.25) * lisse(np.abs(q[..., 2] - 11.45), 1.25, 0.95)
        r = r - (0.17 * pli - 0.10) * dedans * lisse(np.abs(q[..., 1]), 0.7, 1.0)
        return r
    m = Q.volume(g_, (-6.6, -1.6, 8.9), (8.4, 1.6, 18.9), 0.075, relief=lambda v: P.battu(3, 0.9, 0.035, 0.010)(v[:, 0], v[:, 2], np.ones(len(v)), np.sign(v[:, 1])), lissage=2, erreur=max(0.028, 1.2 * F.ecart()))
    o.ajoute("garde", m, LAITON, vif=45)
    o.ajoute("rivet_garde", F.reunit([F.tour([(0, 0), (0.30, 0, "v"), (0.26, 0.12), (0, 0.19)]).matrice(F.vers((0, f, 0)), (0.0, f * 0.91, 14.1)) for f in (-1, 1)]), FER, vif=40)
    cordon_croise(o, -8.5, 10.35, 1.42, 0.82, graine=3)
    # fil vermillon, à la naissance de la prise
    t = np.linspace(0, TAU * 4, 300 if F.fin() else 30)
    se = ovale(0.84)
    o.ajoute("fil_rouge", F.corde(np.stack([1.60 * se(t) * np.cos(t), 1.60 * se(t) * np.sin(t), 9.25 + 0.98 * t / t[-1]], 1), 0.155, 3, poils=0.03) if F.fin() else
             F.tour([(1.40, 9.1, "v"), (1.72, 9.2), (1.72, 10.3), (1.40, 10.4, "v")], section=se, ferme=True), VERMILLON, vif=70)
    o.ajoute("fil_rouge_bouts", F.reunit([F.corde(F.courbe(c, 40), 0.14, 3, poils=0.06 if F.fin() else 0, graine=n) for n, c in enumerate(([(0.5, -1.35, 9.6), (1.0, -1.72, 9.0), (0.9, -1.72, 7.8), (1.25, -1.66, 6.8)], [(0.5, -1.35, 9.6), (0.1, -1.78, 8.8), (0.35, -1.76, 8.0), (0.05, -1.74, 7.4)]))]), VERMILLON, vif=70)
    o.ajoute("rondelle", F.tour([(0.4, -9.0, "v"), (1.72, -9.0), (1.80, -8.75), (1.72, -8.5), (0.4, -8.5, "v")], section=ovale(0.86), ferme=True), LAITON, vif=40)
    o.ajoute("pommeau", F.tour([(0, -12.55), (0.95, -12.45), (1.80, -11.85), (2.12, -10.85), (1.86, -9.75), (1.25, -9.0, "v"), (0, -9.0)], section=ovale(0.94), relief=frappe(8, 0.95, 0.055, 0.014)), ("fer_pommeau", M.fer, dict(graine=8, rouille=0.16, use=0.7)), vif=50)
    o.ajoute("soie", F.tour([(0, -12.95), (0.34, -12.90), (0.46, -12.70), (0.50, -12.42, "v"), (0, -12.40)], relief=lambda t, s, r, z: 0.03 * np.sin(t * 5)), LAITON, vif=40)
    reperes(o, lame_talon=(2.55, 0, 12), lame_pointe=(0.35, 0, H(100)), main_gauche=(0, 0, -7.5))
    finit(o, garde=15.5)


@recette("dawn_blade", 108.0, **VUE)
def dawn_blade(o):
    """Lame de l'Aube : commune. Droite et claire, une garde en demi-soleil, comme l'astre à moitié sorti de l'eau."""
    H = hauteur(102)
    H, h, c = lame(o, [(-2.1, 12, 1), (-2.3, 30), (-1.9, 70), (-1.35, 90), (0, 102, 1), (1.35, 90), (1.9, 70), (2.3, 30), (2.1, 12, 1)], 0.8, 2.2, None, ("acier_aube", ACIER()[1], dict(graine=8, fil=2.6, rouille=0.10, vif=(0.60, 0.585, 0.55))), 8, 5,
                   aretes=[np.array([(0, 12.2), (0, H(100))])], demi=lambda d, x, z: 0.42 * np.clip(d / np.maximum(2.1 - 0.95 * lisse(z, H(32), H(96)), 0.5), 0, 1) ** 0.92)
    # demi-soleil : un disque coupé, neuf rayons inégaux
    p = [(-5.2, 11.2, 1)]
    for k in range(9):
        a = math.pi - math.pi * (k + 0.5) / 9
        r1 = (6.4, 7.6, 7.0, 8.4, 9.2, 8.2, 7.2, 7.8, 6.2)[k]
        for da, rr, v in ((0.155, 4.9, 1), (0.0, r1, 1), (-0.155, 4.9, 1)):
            p.append((rr * math.cos(a + da), 11.2 + rr * 0.86 * math.sin(a + da), v))
    p += [(5.2, 11.2, 1), (4.2, 10.0), (0, 9.4), (-4.2, 10.0)]
    so = P.plaque(P.trace(p), lambda d, x, z: 0.30 + 0.62 * np.clip(d / 0.8, 0, 1) ** 0.5 * lisse(np.hypot(x, (z - 11.2) / 0.86), 7.5, 3.6), lignes=(0.4,), relief=lambda x, z, d, k: P.battu(5, 0.9, 0.03, 0.01)(x, z, d, k) + 0.10 * np.exp(-((np.hypot(x, (z - 11.2) / 0.86) - 3.9) / 0.18) ** 2), tranche=0.42)
    o.ajoute("soleil", so, ("bronze_aube", M.bronze, dict(graine=3, oxy=0.35)), vif=40)
    fusee(o, -8.8, 9.8, 1.40, "cuir", CUIR_BLEU, graine=2, pas=1.7)
    virole(o, 9.4, 0.9, 1.40, matiere=("bronze_aube", M.bronze, dict(graine=3, oxy=0.35)), epais=0.32, nom="col")
    queue(o, -11.8, -8.6, 1.85, 0.8, ("bronze_aube", M.bronze, dict(graine=3, oxy=0.35)), "pommeau")
    reperes(o, lame_talon=(2.1, 0, 12), lame_pointe=(0, 0, H(102)), main_gauche=(0, 0, -7.5))
    finit(o, 1.5, 1.35, fixes=("soleil",))


def plume_garde(base, bout, larg, graine=0, creux=0.8):
    """Une plume de métal, tracée dans le plan (x, z)."""
    b, e = np.array(base, float), np.array(bout, float)
    d = e - b
    q = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    c = lambda t, k: tuple(b + d * t + q * k)
    s = creux
    return [c(0, larg * 0.16) , c(0.25, larg * 0.42 + s * 0.4), c(0.6, larg * 0.52 + s * 0.5), c(0.88, larg * 0.30 + s * 0.2), c(1.0, 0) + (1,), c(0.80, -larg * 0.34 + s * 0.35), c(0.45, -larg * 0.46 + s * 0.5), c(0.12, -larg * 0.28 + s * 0.2)]


@recette("phoenix_saber", 110.0, **VUE)
def phoenix_saber(o):
    """Sabre du Phénix : peu commun. Le bord garde les couleurs de la trempe ; la garde est faite de trois plumes de cuivre."""
    H, h, c = lame(o, [(-1.5, 12, 1), (-1.9, 30), (-3.2, 55), (-6.4, 80), (-11.6, 101, 1), (-7.2, 92), (-1.8, 76), (1.6, 55), (2.3, 32), (2.0, 12, 1)], 0.72, 1.35, (lambda z: -0.55 - 0.0009 * np.maximum((z - 12) / (hauteur(101)(13) - 12) - 14, 0) ** 2.02, 0.42, 15, 74, 0.11),
                   ("acier_phenix", ACIER()[1], dict(graine=11, fil=1.35, rouille=0.12, trempe=1.0)), 11, 5)
    pl = [((1.2, 11.4), (9.6, 15.6), 2.6), ((1.0, 10.6), (10.8, 9.6), 2.5), ((0.8, 9.6), (9.0, 3.6), 2.3)]
    for k, (a, e, w) in enumerate(pl):
        m = P.plaque(P.trace(plume_garde(a, e, w, k)), P.biseau(0.55, 0.6, 0.7), lignes=(0.5,), tranche=0.14,
                     relief=lambda x, z, d, f, a=np.array(a), e=np.array(e): 0.055 * np.sin(((x - a[0]) * (e - a)[0] + (z - a[1]) * (e - a)[1]) / np.linalg.norm(e - a) * 7.5 - np.abs(((x - a[0]) * (e - a)[1] - (z - a[1]) * (e - a)[0]) / np.linalg.norm(e - a)) * 7.0) + 0.16 * np.exp(-((((x - a[0]) * (e - a)[1] - (z - a[1]) * (e - a)[0]) / np.linalg.norm(e - a) + 0.25) / 0.14) ** 2))
        m.deforme(lambda v, k=k: v + np.stack([0 * v[:, 0], (k - 1) * 0.55 + 0 * v[:, 0], 0 * v[:, 0]], 1))
        o.ajoute(f"plume{k}", m, ("cuivre_plume", M.cuivre, dict(graine=4 + k, oxy=0.2)), vif=40)
    o.ajoute("croisee", P.plaque(P.trace([(-4.8, 12.8), (-5.5, 11.6), (-3.4, 10.5), (0, 10.0), (2.6, 10.3), (2.9, 11.8), (0, 12.4)]), P.biseau(2.3, 0.6, 0.6), lignes=(0.5,), tranche=0.5, relief=P.battu(6, 1.0, 0.03, 0.01)), CU, vif=40)
    fusee(o, -8.4, 10.4, 1.42, "cuir", CUIR_ROUX, graine=6, pas=1.6)
    virole(o, 1.0, 0.75, 1.52, nom="cercle", epais=0.30)
    o.ajoute("pommeau", P.plaque(P.trace([(-1.7, -8.2), (-2.3, -10.2), (-1.0, -12.4), (2.6, -13.4, 1), (2.0, -10.8), (1.7, -8.2)]), P.biseau(2.3, 0.9, 0.6), lignes=(0.8,), tranche=0.3), CU, vif=40)
    reperes(o, lame_talon=(2.0, 0, 12), lame_pointe=(-11.6, 0, H(101)), main_gauche=(0, 0, -7.5))
    finit(o, 1.5, 1.25, fixes=("plume0", "plume1", "plume2"))


@recette("sap_dagger", 44.0, az=-70, el=10, pose=[("y", 45), PENCHE], trapu=0.80, carte=0.6, force=1.15)
def sap_dagger(o):
    """Dague de Sève : peu commune. Une feuille de sève durcie coulée autour d'une veine de fer."""
    Z = lambda z: 7 + F.long(z - 7)
    b = P.trace([(-1.5, 7, 1), (-2.7, 13), (-3.2, 19), (-2.2, 28), (0.2, 37, 1), (2.6, 28), (3.6, 19), (3.0, 13), (1.6, 7, 1)])
    b[:, 1] = Z(b[:, 1])
    ax = np.array([(0, 7.0), (0.05, 14), (0.1, 24), (0.2, 36)])
    ax[:, 1] = Z(ax[:, 1])

    def nerv(x, z, d, k):
        r = 0.0
        for s in (-1, 1):
            u = (z - Z(9)) - np.abs(x) * 0.95
            v = np.abs(((u / 3.1 + 0.18 * s) % 1.0) - 0.5) * 3.1
            r = r - 0.16 * np.exp(-((1.55 - v) / 0.13) ** 2) * (x * s > 0) * lisse(d, 0.1, 0.8)
        return r + 0.03 * fbm(np.stack([x, 0 * x + k, z], -1), 1.1, 3, 4)
    m = P.plaque(P.use(b, 3, 0.02, 4, (0.05, 0.16)), lambda d, x, z: 0.52 * np.clip(d / 2.6, 0, 1) ** 0.72, aretes=[ax], relief=nerv, pas=0.085)
    o.ajoute("feuille", m, ("lame_seve", ambre_clair, dict(graine=4)), vif=30, clair=True)
    v = lambda t: 0.36 * (1 - 0.72 * t)
    n = F.courbe(np.stack([ax[:, 0], 0 * ax[:, 0], ax[:, 1]], 1), 80)
    ram = [F.tube(n, v, aplati=1.7)]
    for k in range(6):
        for s in (-1, 1):
            z = 11.2 + 3.3 * k + 0.6 * s
            l = (2.6, 2.9, 2.7, 2.2, 1.6, 0.9)[k]
            p0 = np.array([0.05, 0, Z(z)])
            ram.append(F.tube(F.courbe([p0, p0 + [s * l * 0.5, 0, l * 0.42], p0 + [s * l, 0, l * 1.0]], 24), lambda t: 0.13 * (1 - 0.6 * t), aplati=1.8))
    o.ajoute("veine", F.reunit(ram), ("fer_veine", M.fer, dict(graine=5, rouille=0.5)), vif=60)
    o.ajoute("garde", P.plaque(P.trace([(-4.2, 6.6), (-4.8, 8.2, 1), (-2.4, 7.6), (0, 8.4), (2.4, 7.6), (5.2, 8.6, 1), (4.4, 6.4), (1.8, 5.4), (-1.8, 5.4)]), P.biseau(1.7, 0.6, 0.6), lignes=(0.5,), tranche=0.35, relief=P.battu(3, 0.8, 0.03, 0.01)), FER, vif=40)
    fusee(o, -5.6, 5.8, 1.35, "bois", graine=5, galbe=0.16)
    virole(o, 4.4, 0.8, 1.38, nom="cercle", epais=0.26)
    queue(o, -7.6, -5.4, 1.7, 0.85, FER, "pommeau")
    reperes(o, lame_talon=(1.6, 0, 7), lame_pointe=(0.2, 0, Z(37)))


@recette("seam_cleaver", 112.0, **VUE)
def seam_cleaver(o):
    """Fend-Couture : rare. Un découd-vite à la taille d'une épée : la longue pointe entre sous le fil, la boule protège, le creux coupe."""
    H, h, c = lame(o, [(-2.0, 12, 1), (-2.2, 34), (-2.6, 58), (-3.5, 74), (-4.6, 90), (-5.0, 108, 1), (-2.6, 96), (-1.3, 86), (0.2, 79.5), (1.6, 79), (2.7, 82.5), (3.9, 88, 1), (5.0, 86.6, 1), (4.9, 78), (3.4, 66), (2.6, 50), (2.4, 32), (2.2, 12, 1)], 0.95, 1.0, (0.1, 0.55, 14, 62, 0.16),
                   ("acier_couture", ACIER()[1], dict(graine=14, fil=1.0, rouille=0.12, use=0.35)), 14, 3)
    zb = H(88)
    o.ajoute("boule", F.boule(1.45, centre=(4.9, 0, zb + 0.6)), ("seve_boule", M.sceau, dict(graine=6, lueur=0.35)), vif=80)
    # le dernier fil coupé, pris dans la fourche
    t = np.linspace(0, 1, 60)
    fi = [F.courbe([(-2.0, -0.8, H(88)), (-0.4, -1.0, H(82) + 0.2), (1.2, -0.7, H(80.5)), (3.0, 0.5, H(84)), (6.0, 1.0, H(80)), (9.0, 0.6, H(83))], 160)]
    o.ajoute("fil", F.tube(fi[0], 0.17), lum("fil_ambre", AMBRE, 5.0), vif=80)
    for k, z in enumerate((16.2, 18.4, 26.0)):
        virole(o, z, 1.15, 2.35, k=0.30, epais=0.34, matiere=CU_V, nom=f"lien{k}", graine=k, ouvert=30 if k == 2 else 0, angle=-1.2)
    g = P.plaque(P.trace([(-7.0, 14.4, 1), (-5.6, 11.4), (-2.4, 10.0), (2.6, 10.0), (5.4, 11.0), (8.0, 9.0, 1), (6.6, 12.4), (3.0, 13.2), (-2.6, 13.0)]), P.biseau(1.9, 0.7, 0.6), lignes=(0.6,), tranche=0.3, relief=P.battu(9, 1.0, 0.03, 0.01))
    o.ajoute("garde", g, CU_V, vif=40)
    fusee(o, -8.6, 10.2, 1.42, "cuir", CUIR_NOIR, graine=8, pas=1.8)
    # le pommeau est un dé à coudre
    d = F.tour([(0, -13.4), (1.35, -13.3), (1.85, -12.4), (2.05, -9.6), (2.3, -8.9, "v"), (2.3, -8.3, "v"), (1.2, -8.3, "v"), (0, -8.3)], relief=lambda a, s, r, z: -0.10 * (np.sin(a * 12 + 6 * np.floor((z + 13) / 0.62) * 0.5) > 0.35) * (np.abs(((z + 13) / 0.62) % 1 - 0.5) < 0.30) * lisse(z, -9.6, -9.9))
    o.ajoute("de", d, CU_V, vif=40)
    reperes(o, lame_talon=(2.2, 0, 12), lame_pointe=(-5.0, 0, H(108)), main_gauche=(0, 0, -7.5), foyer=(1.4, 0, H(80)), lueur=AMBRE["couleur"])
    finit(o, 1.35, 1.2, fixes=("boule",))


@recette("oath_needle", 116.0, **dict(VUE, trapu=0.30))
def oath_needle(o):
    """Aiguille des Serments : épique. Une aiguille à coudre les paroles. Sept nœuds sur le fil, un par cité qui a promis."""
    H = hauteur(112)
    e = 1.45 if F.icone() else 1.0                      # une aiguille est fine : l'image l'élargit pour qu'elle se lise en petit
    b = P.trace([(e * x, *q) for x, *q in [(-1.2, 12, 1), (-2.35, H(18)), (-2.5, H(25)), (-1.75, H(35)), (-1.45, H(60)), (-0.95, H(92)), (0, H(112), 1), (0.95, H(92)), (1.45, H(60)), (1.75, H(35)), (2.5, H(25)), (2.35, H(18)), (1.2, 12, 1)]])
    chas = P.trace([(e * x, z) for x, z in [(0, H(15.5)), (-0.95, H(18.5)), (-1.05, H(25)), (0, H(31.5)), (1.05, H(25)), (0.95, H(18.5))]])
    ax = np.array([(0, H(34)), (0, H(70)), (0, H(104))])
    lv = lambda z: e * np.maximum(1.75 - 0.85 * lisse(z, H(35), H(96)), 0.4)
    m = P.plaque([b, chas], lambda d, x, z: np.where(z < H(33), 0.62 * np.clip(d / 0.55, 0, 1) ** 0.5, 0.82 * np.clip(d / lv(z), 0, 1) ** 0.85), aretes=[ax], relief=P.battu(4, 1.6, 0.010, 0.003), pas=0.10)
    o.ajoute("aiguille", m, ("acier_aiguille", ACIER()[1], dict(graine=16, fil=2.4, rouille=0.0, vif=(0.66, 0.68, 0.74), plat=((0.110, 0.118, 0.145), (0.27, 0.285, 0.33)))), vif=30)
    # incrustation d'ivoire : deux filets le long du plat
    for f in (-1, 1):
        o.ajoute(f"filet{f}", F.tube(F.courbe([(0, f * 0.70, H(36)), (0, f * 0.76, H(52)), (0, f * 0.60, H(74))], 60), lambda t: 0.20 * np.sqrt(np.clip(np.minimum(t, 1 - t) * 8, 0.05, 1)), aplati=0.5), IV, vif=70)
    # le fil passe par le chas et tombe, avec ses sept nœuds
    c = F.courbe([(-3.4, -2.2, H(40)), (-2.6, -1.8, H(33)), (-0.6, -1.1, H(26)), (0.1, 0, H(23)), (0.8, 1.1, H(21.5)), (3.6, 1.0, H(18)), (6.6, -0.2, H(20)), (9.2, -0.9, H(15)), (10.4, -0.6, H(6)), (9.6, 0.2, H(-3))], 400)
    o.ajoute("fil", F.tube(c, 0.15 * e), lum("fil_serment", AMBRE, 4.5), vif=80)
    s = F.longueur(c) / F.longueur(c)[-1]
    no = []
    for k in range(7):
        i = int(np.searchsorted(s, 0.47 + 0.078 * k))
        t = np.linspace(0, TAU, 60, endpoint=False)
        tt = c[min(i + 3, 399)] - c[i - 3]
        R = F.vers(tt)
        q = np.stack([(0.36 + 0.14 * np.cos(3 * t)) * np.cos(2 * t), (0.36 + 0.14 * np.cos(3 * t)) * np.sin(2 * t), 0.22 * np.sin(3 * t)], 1)
        no.append(F.tube(q * e, 0.17 * e, ferme=True).matrice(R, c[i]))
    o.ajoute("noeuds", F.reunit(no), ("nacre_noeud", nacre_mat, dict(graine=5)), vif=80)
    # garde : l'anneau rompu, en ivoire, cerclé de cuivre
    t = np.linspace(-0.35, 4.95, 160)
    an = np.stack([5.4 * np.cos(t), 0 * t, 11.6 + 3.4 * np.sin(t)], 1)
    o.ajoute("anneau", F.tube(an, lambda u: 0.98 * np.clip(np.minimum(u, 1 - u) * 16, 0.55, 1) ** 0.5, aplati=0.8, haut=(0, 1, 0)), IV, vif=60)
    for k, u in enumerate((3, 156)):
        o.ajoute(f"bout{k}", F.boule(1.12, centre=tuple(an[u])), CU_V, vif=60)
    fusee(o, -8.8, 9.0, 1.36, "fil", CU_V, graine=3)
    virole(o, 9.6, 1.6, 1.45, matiere=IV, epais=0.42, nom="col")
    cabochon(o, (0, -1.28, 11.4), 1.05, lum("serment", AMBRE, 3.2), "coeur_garde", monture=CU_V)
    cabochon(o, (0, 1.28, 11.4), 1.05, lum("serment", AMBRE, 3.2), "coeur_garde2", (0, 1, 0), monture=CU_V)
    o.ajoute("noyau", F.tour([(0, 9.6), (1.4, 9.6, "v"), (1.7, 11.4), (1.4, 13.6, "v"), (0, 13.6)], section=ovale(0.75)), IV, vif=50)
    queue(o, -13.2, -8.6, 1.75, 0.9, IV, "pommeau", profil=[(0, 0), (0.30, 0.03), (0.55, 0.22), (1.0, 0.58), (0.85, 0.86), (0.72, 1.0, "v"), (0, 1.0)])
    reperes(o, lame_talon=(1.2, 0, 14), lame_pointe=(0, 0, H(112)), main_gauche=(0, 0, -7.5), foyer=(0, 0, H(23)), lueur=AMBRE["couleur"])
    finit(o, 1.45, 1.3, fixes=("anneau", "bout0", "bout1", "fil", "noeuds", "coeur_garde", "coeur_garde2", "coeur_garde_monture", "coeur_garde2_monture", "noyau", "col"))


@recette("thirteenth_stitch", 118.0, **VUE)
def thirteenth_stitch(o):
    """Le Treizième Point : légendaire. Deux demi-lames qui ne se touchent pas, tenues par douze points. Le treizième flotte."""
    H = hauteur(113)
    U = H(13) - 12
    on = lambda z: 0.55 * np.sin((z - 12) / U * 0.105 + 0.6) + 0.25 * np.sin((z - 12) / U * 0.31)
    zz = np.linspace(12, H(106), 90)
    j = 0.46 + 0.35 * lisse(zz, H(70), H(106))
    dos = [(-2.6, 12), (-3.5, H(30)), (-3.2, H(60)), (-3.7, H(84)), (-2.7, H(98)), (-0.9, H(108))]
    fil = [(2.7, 12), (3.6, H(34)), (3.4, H(62)), (4.3, H(84)), (3.4, H(97)), (0.5, H(113))]
    cb = lambda p: F.courbe(np.array([(a, 0, z) for a, z in p]), 260)[:, [0, 2]]
    ga = np.concatenate([cb(dos), np.stack([on(zz) - j, zz], 1)[::-1]])
    dr = np.concatenate([np.stack([on(zz) + j, zz], 1), cb(fil)[::-1]])
    mt = ("acier_treizieme", ACIER()[1], dict(graine=21, fil=0.95, rouille=0.0, vif=(0.62, 0.60, 0.565), use=0.4, plat=((0.080, 0.078, 0.080), (0.20, 0.19, 0.18))))
    for n, b in (("lame_dos", ga), ("lame_fil", dr)):
        o.ajoute(n, P.plaque(P.use(b, 5, 0.012, 3, (0.04, 0.12)), P.biseau(0.86, 0.95, 0.85), lignes=(0.95,), relief=P.battu(7, 1.6, 0.010, 0.003), pas=0.105), mt, vif=28)
    # les points d'or pâle : douze en place
    pts = []
    for k in range(12):
        z = H(18.5 + 6.35 * k)
        x = float(on(np.array(z)))
        for f in (-1, 1):
            pts.append(agrafe(np.array([x, f * 0.34, z]), (1, 0.22 * (-1) ** k), 3.5, 0.34, 0.20, f, pique=0.5))
    o.ajoute("points", F.reunit(pts), ("or_pale", M.orfevre, dict(graine=3)), vif=60)
    # la couture ouverte laisse passer la lumière
    c = np.stack([on(zz), 0 * zz, zz], 1)
    o.ajoute("couture", F.tube(c[3:-2], lambda t: 0.135 * np.clip(np.minimum(t, 1 - t) * 10, 0.1, 1)), lum("couture_ambre", AMBRE, 5.5), vif=80, flotte=True)
    # le treizième point flotte à côté de la pointe
    p13 = np.array([7.6, 0, H(103)])
    q = F.courbe([p13 + d for d in ((-2.2, 0, -1.3), (-1.6, 0, 0.2), (0, 0, 0.95), (1.6, 0, 0.4), (2.3, 0, -1.0))], 60)
    o.ajoute("treizieme", F.tube(q, lambda t: 0.30 * (1 - 0.4 * np.abs(2 * t - 1) ** 3)), lum("treizieme_point", AMBRE, 5.0), vif=80, flotte=True)
    # garde : trois lignes de marée décalées
    for k, (z, l, dx) in enumerate(((13.4, 7.8, -0.9), (11.6, 9.2, 0.7), (9.9, 6.6, -0.4))):
        t = np.linspace(-1, 1, 120)
        c = np.stack([dx + t * l, 0 * t, z + 0.62 * np.sin(t * 6.2 + k * 1.3) * (0.4 + 0.6 * np.abs(t))], 1)
        o.ajoute(f"maree{k}", F.tube(c, lambda u: 0.72 * np.clip(np.minimum(u, 1 - u) * 6, 0.12, 1) ** 0.7, aplati=1.5, haut=(0, 0, 1)), ("or_pale", M.orfevre, dict(graine=3)), vif=60)
    fusee(o, -9.0, 9.2, 1.36, "cuir", CUIR_BLEU, graine=4, pas=1.5)
    t = np.linspace(0, TAU * 1.5, 200)
    o.ajoute("fil_poignee", F.tube(np.stack([1.53 * ovale(0.8)(t) * np.cos(t), 1.53 * ovale(0.8)(t) * np.sin(t), -8 + 16 * t / t[-1]], 1), 0.13), ("or_pale", M.orfevre, dict(graine=3)), vif=60)
    queue(o, -13.6, -8.8, 1.9, 0.9, ("nacre_goutte", nacre_mat, dict(graine=3)), "pommeau", profil=[(0, 0), (0.42, 0.05), (0.86, 0.26), (1.0, 0.46), (0.80, 0.74), (0.62, 1.0, "v"), (0, 1.0)])
    virole(o, -9.0, 0.7, 1.36, matiere=("or_pale", M.orfevre, dict(graine=3)), nom="col")
    reperes(o, lame_talon=(2.7, 0, 12), lame_pointe=(0.5, 0, H(113)), main_gauche=(0, 0, -7.5), foyer=tuple(p13), lueur=AMBRE["couleur"], axe_flottant=dict(piece="treizieme", centre=[float(x) for x in p13], axe=[0, 1, 0], genre="flotte"))
    finit(o, 1.35, 1.2, fixes=("treizieme",))


@recette("flue_saber", 110.0, **VUE)
def flue_saber(o):
    """Sabre de Cheminée : rare. Le dos est un conduit percé : la braise y tire, la suie noircit la lame."""
    U = hauteur(107)(13) - 12
    x0 = lambda z: -2.1 - 0.00125 * np.maximum((z - 12) / U - 8, 0) ** 1.95
    H, h, c = lame(o, [(-1.9, 12, 1), (-2.2, 30), (-3.6, 54), (-6.4, 78), (-8.4, 90, 1), (-7.0, 98), (-8.6, 107, 1), (-3.4, 99), (0.6, 82), (2.6, 60), (2.8, 34), (2.2, 12, 1)], 0.80, 1.25, None,
                   ("acier_suie", ACIER()[1], dict(graine=24, fil=1.25, rouille=0.08, use=0.25, plat=((0.012, 0.011, 0.012), (0.050, 0.046, 0.045)), vif=(0.34, 0.33, 0.325))), 24, 5)
    z = np.linspace(12.5, H(88), 200)
    c = np.stack([x0(z), 0 * z, z], 1)
    T_, N_, B_ = F.reperes(c, haut=(1, 0, 0))
    lar = [H(26), H(37), H(48), H(59), H(70), H(80)]

    def tuyau(u, v):
        i = u * (len(z) - 1)
        P0 = np.stack([np.interp(i, np.arange(len(z)), c[:, k]) for k in range(3)], -1)
        Nn = np.stack([np.interp(i, np.arange(len(z)), N_[:, k]) for k in range(3)], -1)
        Bb = np.stack([np.interp(i, np.arange(len(z)), B_[:, k]) for k in range(3)], -1)
        a = v * TAU
        r = 1.12 + 0.10 * lisse(u, 0.93, 1.0)
        if F.fin():
            for l in lar:
                e = np.hypot((P0[..., 2] - l) / 1.75, (np.minimum(np.abs(a - TAU * 0.25), np.abs(a - TAU * 0.75))) * 1.12 / 0.52)
                r = r - 0.42 * lisse(e, 1.05, 0.92) + 0.09 * np.exp(-((e - 1.18) / 0.14) ** 2)
            r = r + 0.03 * fbm(P0 + np.stack([np.cos(a), np.sin(a), 0 * a], -1), 0.7, 4, 3)
        return P0 + (Nn * np.cos(a)[..., None] + Bb * np.sin(a)[..., None]) * np.asarray(r)[..., None]
    m = F.nappe(tuyau, 900 if F.fin() else 14, 150 if F.fin() else 7, ferme_v=True)
    o.ajoute("conduit", m, ("fer_conduit", M.fer, dict(graine=8, rouille=0.45)), vif=50)
    br = []
    for l in lar:
        i = int(np.argmin(np.abs(z - l)))
        for f in (-1, 1):
            b = F.boule(1.0).taille((0.44, 0.30, 1.45)).bouge(c[i, 0], f * 0.72, l)
            br.append(b)
    o.ajoute("ouies", F.reunit(br), lum("ouies_braise", BRAISE, 5.0), vif=80)
    e = c[-1]
    o.ajoute("chapeau", F.tour([(1.05, -0.6, "v"), (1.62, -0.6, "v"), (1.62, 0.25, "v"), (1.35, 0.35), (1.30, 1.05, "v"), (0.95, 1.05, "v"), (0.95, -0.6)]).matrice(F.vers(T_[-1]), e), CU_V, vif=40)
    for k, u in enumerate((0.03, 0.34, 0.66)):
        i = int(u * 199)
        o.ajoute(f"collier{k}", F.tour([(1.05, -0.45, "v"), (1.42, -0.42), (1.46, 0), (1.42, 0.42), (1.05, 0.45, "v")]).matrice(F.vers(T_[i]), c[i]), CU_V, vif=50)
    o.ajoute("garde", P.plaque(P.trace([(-5.4, 12.6), (-6.2, 11.0), (-3.0, 9.6), (3.0, 9.8), (7.0, 11.2), (8.6, 6.0), (6.4, -2.0), (3.4, -8.6), (2.2, -9.4), (2.4, -7.4), (4.6, -1.0), (6.2, 5.6), (5.4, 8.2), (3.4, 12.4), (0, 12.6)]), P.biseau(1.6, 0.6, 0.6), lignes=(0.5,), tranche=0.35, relief=P.battu(5, 1.1, 0.03, 0.01)), CU_V, vif=40)
    fusee(o, -8.6, 9.9, 1.42, "cuir", CUIR_NOIR, graine=9, pas=1.8)
    queue(o, -11.8, -8.4, 2.0, 0.85, CU_V, "pommeau")
    reperes(o, lame_talon=(2.2, 0, 12), lame_pointe=(-8.6, 0, H(107)), main_gauche=(0, 0, -7.5), foyer=(float(c[120, 0]), 0, float(c[120, 2])), lueur=BRAISE["couleur"])
    finit(o, 1.30, 1.15, fixes=("chapeau",))


@recette("idem_blade", 112.0, **VUE)
def idem_blade(o):
    """Idem : épique. Une lime usée par trois cents ans du même geste. Deux petits traits par jour ; le dernier jour, une ligne entière."""
    H, h, c = lame(o, [(-2.7, 12, 1), (-2.85, 40), (-2.7, 74), (-2.3, 88), (-1.0, 97), (1.4, 105, 1), (2.6, 90), (3.05, 74), (3.05, 40), (2.8, 12, 1)], 1.15, 0.75, (0.12, 1.02, 16, 90, 0.30),
                   ("acier_lime", ACIER()[1], dict(graine=27, fil=0.75, rouille=0.85, plat=((0.060, 0.054, 0.052), (0.165, 0.150, 0.142)))), 27, 12,
                   relief=lambda x, z, d, k: 0.060 * (np.abs(((z * 1.0 + x * 0.62) / 0.52) % 1 - 0.5) * 2 - 0.5) * lisse(np.abs(x - 0.12), 1.08, 1.22) * lisse(d, 0.55, 0.75) + 0.045 * (np.abs(((z * 1.0 - x * 0.62) / 0.66) % 1 - 0.5) * 2 - 0.5) * lisse(np.abs(x - 0.12), 1.08, 1.22) * lisse(d, 0.55, 0.75), pas=0.085)
    tr = []
    n = 11
    for k in range(n):
        z = 19.5 + k * 5.7
        for f in (-1, 1):
            for s in (-0.30, 0.30):
                tr.append(F.tube(np.array([(0.12 + s - 0.12, f * 0.26, H(z) - 0.75), (0.12 + s + 0.12, f * 0.26, H(z) + 0.75)]), 0.20, aplati=0.7))
    o.ajoute("idem", F.reunit(tr), IV, vif=60)
    li = []
    for f in (-1, 1):
        li.append(F.tube(F.courbe([(0.12, f * 0.27, H(82.5)), (0.05, f * 0.27, H(85)), (0.18, f * 0.26, H(88)), (0.10, f * 0.24, H(91.5))], 60), 0.19, aplati=0.7))
    o.ajoute("nom_entier", F.reunit(li), lum("nom_entier", VIOLET, 6.0), vif=80)
    # garde : la lime est prise dans un étau d'ivoire bagué
    o.ajoute("garde", P.plaque(P.trace([(-6.4, 11.4), (-6.0, 13.4), (-3.4, 13.6), (0, 14.4), (3.6, 13.6), (6.4, 13.4), (6.9, 11.4), (5.0, 10.2), (0, 9.8), (-4.8, 10.2)]), P.biseau(2.6, 0.9, 0.55), lignes=(0.7,), tranche=0.5, relief=lambda x, z, d, k: 0.04 * fbm(np.stack([x, 0 * x + k, z], -1), 1.4, 4, 3) - 0.14 * np.exp(-((np.abs(x) - 4.1) / 0.13) ** 2)), IV, vif=40)
    for s in (-1, 1):
        o.ajoute(f"vis{s}", F.tour([(0, 0), (0.62, 0, "v"), (0.60, 0.30), (0.35, 0.46), (0, 0.48)]).matrice(F.vers((0, -1, 0)), (s * 5.35, -1.20, 11.9)), CU_V, vif=40)
    # quatre creux usés par les doigts
    fusee(o, -9.4, 10.0, 1.62, "bois", IV, graine=6, galbe=0.0)
    f = o.pieces[-1].m
    f.deforme(lambda v: v * np.stack([1 - 0.115 * np.clip(np.cos((v[:, 2] + 5.6) * TAU / 3.4), 0, 1) ** 1.5 * (v[:, 0] > 0) * lisse(np.abs(v[:, 2]), 7.8, 6.8), 1 + 0 * v[:, 0], 1 + 0 * v[:, 0]], 1))
    virole(o, 9.0, 1.0, 1.60, matiere=CU_V, nom="cercle")
    virole(o, -9.2, 1.0, 1.60, matiere=CU_V, nom="cercle2")
    queue(o, -12.8, -9.4, 2.05, 0.85, IV, "pommeau")
    reperes(o, lame_talon=(2.8, 0, 12), lame_pointe=(1.4, 0, H(105)), main_gauche=(0, 0, -7.5), foyer=(0.1, 0, H(87)), lueur=VIOLET["couleur"])
    finit(o, 1.35, 1.2)


@recette("last_turn", 118.0, **VUE)
def last_turn(o):
    """Le Dernier Tour : légendaire. L'anneau de garde tourne sans toucher la lame. Douze jetons, un par tour ; le dernier est encore allumé."""
    H, h, c = lame(o, [(-2.4, 12, 1), (-3.0, 30), (-3.1, 60), (-3.9, 84), (-3.0, 97), (0, 112, 1), (3.0, 97), (3.9, 84), (3.1, 60), (3.0, 30), (2.4, 12, 1)], 0.98, 1.25, (0, 0.78, 16, 82, 0.22),
                   ("acier_tour", ACIER()[1], dict(graine=31, fil=1.25, rouille=0.10, use=0.30, vif=(0.55, 0.53, 0.50), plat=((0.026, 0.025, 0.028), (0.078, 0.074, 0.074)))), 31, 4)
    # filet de lumière au fond de la gorge
    for f in (-1, 1):
        o.ajoute(f"veille{f}", F.tube(F.courbe([(0, f * 0.27, H(20)), (0, f * 0.27, H(50)), (0, f * 0.27, H(78))], 80), lambda t: 0.13 * np.clip(np.minimum(t, 1 - t) * 8, 0.1, 1)), lum("veille", BRAISE, 5.0), vif=80)
    c = np.array([0, 0, H(24)])
    or_ = ("or_pale", M.orfevre, dict(graine=5))
    R = F.rotation("x", 16) @ F.rotation("y", -10)
    t = np.linspace(0, TAU, 260, endpoint=False)
    an = F.tube(np.stack([7.4 * np.cos(t), 7.4 * np.sin(t), 0 * t], 1), 0.56, ferme=True, aplati=1.7, haut=(0, 0, 1))
    o.ajoute("anneau_tournant", an.matrice(R, c), or_, vif=60, flotte=True)
    je, der = [], None
    for k in range(12):
        a = TAU * k / 12 - 1.15
        d = np.array([math.cos(a), math.sin(a), 0])
        pl = P.plaque(P.trace([(-0.95, 1.5), (-1.15, -0.6), (0, -1.9), (1.15, -0.6), (0.95, 1.5)]), P.biseau(0.42, 0.3, 0.7), lignes=(0.25,), tranche=0.14, relief=lambda x, z, d_, f: -0.07 * (np.abs(((z + 0.9) / 0.55) % 1 - 0.5) < 0.18) * lisse(d_, 0.30, 0.42) * (np.abs(z) < 0.95))
        W = np.stack([np.cross(d, (0, 0, 1)) * -1, d * -1, (0, 0, 1)], 1)
        pl = pl.matrice(W, d * 7.45 + np.array([0, 0, -1.9])).matrice(R, c)
        if k == 0:
            der = pl
        else:
            je.append(pl)
    o.ajoute("jetons", F.reunit(je), ("jeton_fer", M.fer, dict(graine=6, rouille=0.6)), vif=40, flotte=True)
    o.ajoute("dernier_jeton", der, lum("dernier_jeton", BRAISE, 3.6), vif=40, flotte=True)
    o.ajoute("garde", P.plaque(P.trace([(-7.4, 10.2, 1), (-4.0, 11.2), (0, 14.6), (4.0, 11.2), (7.4, 10.2, 1), (4.2, 9.0), (0, 8.6), (-4.2, 9.0)]), P.biseau(2.0, 0.8, 0.6), lignes=(0.7,), tranche=0.3, relief=P.battu(3, 1.2, 0.02, 0.008)), or_, vif=40)
    fusee(o, -9.0, 9.2, 1.42, "cuir", CUIR_NOIR, graine=12, pas=1.5)
    queue(o, -13.0, -8.8, 1.9, 0.9, or_, "pommeau", profil=[(0, 0), (0.62, 0.02), (1.0, 0.20), (1.0, 0.44), (0.70, 0.62), (0.78, 0.82), (0.72, 1.0, "v"), (0, 1.0)])
    reperes(o, lame_talon=(2.4, 0, 12), lame_pointe=(0, 0, H(112)), main_gauche=(0, 0, -7.5), foyer=tuple(c), lueur=BRAISE["couleur"], axe_flottant=dict(piece="anneau_tournant", avec=["jetons", "dernier_jeton"], tour_s=14.0, centre=[float(x) for x in c], axe=[float(x) for x in R @ np.array([0, 0, 1.0])]))
    finit(o, 1.30, 1.2, fixes=("anneau_tournant", "jetons", "dernier_jeton"))
