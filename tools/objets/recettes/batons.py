"""Bâtons du Tisseur d'échos. Pied à 76 cm sous la prise, tête à 90 cm au-dessus, seconde main 36 cm plus haut."""
from __future__ import annotations

import math
from functools import partial

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .communs import TAU
from .epees import PENCHE
from .forge import ACIER, AMBRE, BLEU, CORDE, CU, CU_V, CUIR_BLEU, CUIR_ENCRE, CUIR_NOIR, FER, IV, VIOLET, collier, cordon_croise, corail, fusee, lum, nacre_mat, ovale, queue, raccourci, reperes, virole
from .forge import manche as manche_

TETE = 57.0
Z = raccourci(TETE)
VUE = dict(az=-70, el=12, pose=[("y", 33), PENCHE], trapu=0.23, force=1.05)
OR = ("or_pale", M.orfevre, dict(graine=5))
NOIR = ("bois_noir", M.bois, dict(graine=4, clair=(0.095, 0.064, 0.045), sombre=(0.028, 0.017, 0.012)))
PRISES = ((-8.0, 8.0), (29.0, 43.0))
hampe = partial(manche_, Z=Z, bas=-73.0, r=1.42, prises=PRISES)


def fin_baton(o, foyer=(0, 0, 90), **k):
    reperes(o, pied_bas=(0, 0, -76), main_gauche=(0, 0, 36), foyer=foyer, **k)


def _ligature_courbe(o, nom, c, gros, long, x0, x1, tours, graine=0, fil=0.115, plat=0.84):
    """Fil serré autour d'un bois courbe, entre deux longueurs. Au jeu, un manchon simple ; les tours passent dans la normale."""
    t, a, b = F.reperes(c, False, (0, 1, 0))
    u = np.linspace(0, 1, len(c)) * long
    lit = lambda x, q: np.stack([np.interp(x, u, q[:, k]) for k in range(3)], 1)
    e = np.linspace(0, 1, tours * 40) if F.fin() else np.array([0, 0.03, 0.2, 0.35, 0.5, 0.65, 0.8, 0.97, 1])
    x, f = x0 + (x1 - x0) * e, TAU * tours * e
    r = np.interp(x, u, gros)
    if not F.fin():
        o.ajoute(nom, F.tube(lit(x, c), lambda y: np.interp(y, e, r) + np.interp(y, [0, 0.03, 0.97, 1], [-0.06, 1, 1, -0.06]) * fil * 1.1, n=9, haut=(0, 1, 0), aplati=plat + 0.02, tol=0.05, bouts=False), TURQUOISE, vif=60)
        return
    r = r + fil * 0.85 + 0.02 * np.sin(f * 0.23 + graine)
    o.ajoute(nom, F.corde(lit(x, c) + lit(x, a) * (r * np.cos(f))[:, None] + lit(x, b) * (r * plat * np.sin(f))[:, None], fil, 2, poils=0.03, graine=graine), TURQUOISE, vif=60)


def branche(pts, r0, r1, n=160, noeuds=0.10, graine=0, bout=0.6):
    """Bois rond et noueux qui suit une courbe et s'amincit."""
    c = F.courbe(np.asarray(pts, float), n if F.fin() else 26)
    g = np.random.default_rng(graine)
    no = g.uniform(0.08, 0.92, 5)
    r = lambda t: (r0 + (r1 - r0) * t) * (1 + noeuds * sum(np.exp(-((t - k) / 0.022) ** 2) for k in no)) * np.clip((1 - t) * 14 + bout, 0, 1) ** 0.5
    m = F.tube(c, r)
    if F.fin():
        m.gonfle(0.055 * fbm(m.v * (1, 1, 0.4), 0.8, 4, graine) - 0.07 * lisse(cretes(m.v * (1, 1, 0.22), 0.8, 3, graine + 1), 0.66, 0.90))
    return m


# ---- commun ---------------------------------------------------------------------------------------------------------
# Le limaçon : une spirale d'oreille de deux tours un tiers, dont les tours serrés avancent vers l'avant (-Y).
COEUR, R0, SERRE, TOURS, DEPART, CONE = np.array([0.0, 0.0, 76.5]), 14.2, 0.0905, 2.32, math.radians(222), 4.0
COL = 55.5                                                   # hauteur où le bois cintré est enté sur la hampe
TURQUOISE = ("fil_turquoise", M.soie, dict(graine=15, clair=(0.050, 0.285, 0.265), sombre=(0.009, 0.066, 0.068), reflet=0.25))
CHAINE = ("fil_chaine", M.soie, dict(graine=14, clair=(0.66, 0.63, 0.555), sombre=(0.29, 0.255, 0.20), sale=0.6))


def _spire(d):
    """Milieu du bois après un angle `d` parcouru dans le limaçon, en radians."""
    d = np.asarray(d, float)
    r, a = R0 * np.exp(-SERRE * d), DEPART - d
    return np.stack([COEUR[0] + r * np.cos(a), -CONE * (1 - r / R0), COEUR[2] + r * np.sin(a)], -1)


def _gros(d):
    """Demi-épaisseur du bois : il s'affine, puis le bout se referme en bourgeon."""
    u = np.clip(np.asarray(d, float) / (TAU * TOURS), 0, 1)
    return 1.56 - 0.98 * u ** 0.85 + 0.30 * np.exp(-((u - 0.985) / 0.022) ** 2)


def _dehors(d):
    a = DEPART - np.asarray(d, float)
    return np.stack([np.cos(a), 0 * a, np.sin(a)], -1)


PLAT = 0.84                                                  # le bois cintré est un peu plus mince dans le plan de la spirale


def _ecart(d, v):
    """Un point de la nappe de fils : `v` = 0 contre le tour du dehors, 1 contre le tour suivant."""
    v = np.asarray(v, float)[..., None]
    a = _spire(d) - _dehors(d) * (_gros(d) * PLAT)[..., None]
    b = _spire(d + TAU) + _dehors(d + TAU) * (_gros(d + TAU) * PLAT)[..., None]
    return a + (b - a) * v


def _droit(m, x=None, y=None, z=None):
    """Retient pour chaque point sa place dans le bois avant qu'on le cintre : le fil suit alors la courbe."""
    m.att.update(fx=m.v[:, 0] if x is None else x, fy=m.v[:, 1] if y is None else y, fz=m.v[:, 2] if z is None else z)
    return m


def _plane(p, graine):
    """Bois dégrossi à la plane : longs méplats, puis la main qui l'a poli."""
    d1, _, _ = cellules(p * (1, 1, 0.13), 1.15, graine)
    return -0.050 * np.clip(d1 / 1.15, 0, 1) ** 2 + 0.022 * fbm(p * (1, 1, 0.3), 0.8, 4, graine) - 0.05 * lisse(cretes(p * (1, 1, 0.10), 0.7, 3, graine + 1), 0.74, 0.92)


def _tissu(d, part):
    """Le début de tissage, entre les deux premiers tours : toile serrée, dont le bord inachevé a la forme d'une vague."""
    d0, d1, rangs = math.radians(112), math.radians(264), 22
    fin = lambda d: part(d)
    if not F.fin():
        m = F.nappe(lambda U, W: _ecart(d0 + (d1 - d0) * U, W * fin(d0 + (d1 - d0) * U)), 17, 3)
        for nom, f in dict(ru=lambda U, W: U, rv=lambda U, W: W).items():
            m.att[nom] = np.zeros(len(m.v))
        return F.epaissit(m, 0.20)
    nc = int(round(math.degrees(d1 - d0) / 2.5))                            # un fil de chaîne tous les 2,5 degrés
    U, W = np.meshgrid(np.linspace(0, 1, nc * 12 + 1), np.linspace(0, 1, rangs * 7 + 1), indexing="ij")
    dd = d0 + (d1 - d0) * U
    haut = np.maximum(np.round(fin(d0 + (d1 - d0) * (np.floor(U * nc * 0.5 + 0.25) / (nc * 0.5))) * rangs), 1)       # des rangs entiers
    ru, rv = U * nc, W * haut
    j, i = np.minimum(np.floor(rv), haut - 1), np.round(ru)
    p = _ecart(dd, rv / rangs)
    n = np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    if n[..., 1].mean() > 0:
        n = -n
    faces = []
    for s in (1, -1):                                                       # devant, puis derrière : les fils s'y échangent
        trame = s * 0.055 * np.cos(np.pi * (ru + j)) + 0.105 * np.sqrt(np.clip(1 - ((rv - j - 0.5) / 0.56) ** 2, 0, 1))
        chaine = -s * 0.050 * np.cos(np.pi * (rv - 0.5 + i)) + 0.085 * np.sqrt(np.clip(1 - ((ru - i) / 0.20) ** 2, 0, 1)) - 0.09 * (np.abs(ru - i) > 0.2)
        h = np.maximum(trame, chaine) + 0.012 * fbm(p, 0.35, 3, 5)
        q = p + n * (s * h)[..., None]
        m = F.nappe(lambda a, b, q=q: q, *q.shape[:2])
        m.att.update(ru=ru.ravel(), rv=rv.ravel(), trame=(trame > chaine).astype(float).ravel(), bord=((haut - rv) / rangs).ravel())
        if (m.normales()[:, 1].mean() > 0) == (s > 0):
            m.retourne()
        faces.append(m)
    return F.reunit(faces)


def tissage_mat(g, graine=0):
    """Trame turquoise teinte par petits bains, donc jamais deux rangs pareils ; la vague du bord se répète, plus pâle à chaque fois."""
    p = g.pos()
    rang, bord, trame = g.att("rv"), g.att("bord"), g.att("trame")
    bain = g.bruit(g.xyz(0.0, 0.0, rang * 0.9), 1.0, 2, 0.6, 0, graine)
    c = g.mel((0.006, 0.050, 0.055), (0.042, 0.245, 0.228), (bain * 1.5 - 0.25).borne(0.05, 0.95))
    for a, b, k in ((0.10, 0.20, 0.95), (0.34, 0.41, 0.70), (0.53, 0.575, 0.45)):
        c = g.mel(c, (0.62, 0.585, 0.50), bord.lisse(a - 0.012, a + 0.012) * bord.lisse(b + 0.012, b - 0.012) * k)
    c = g.mel((0.50, 0.465, 0.39), c, trame.lisse(0.3, 0.7))
    fil = g.bruit(p, 0.09, 3, 0.65, 0, graine + 2)
    c = c * (0.62 + fil * 0.72)
    c = g.mel(c, c * (0.50, 0.46, 0.40), M.crasse(g, p, graine + 3, 0.45, 0.5) * 0.8)
    return dict(couleur=c, rug=0.80 + fil * 0.1, relief=fil * 0.014, voile=0.35, voile_teinte=(0.5, 0.75, 0.72))


def frene_mat(g, graine=0, mains=(), pied=-66.0):
    """Frêne clair cintré. Il fonce et se lustre là où les mains le tiennent, il a bu la boue au pied."""
    r = M.bois(g, (0.335, 0.232, 0.128), (0.082, 0.046, 0.023), cerne=0.25, graine=graine, droit=True, noeuds=0.85, use=0.55, fentes=1.0, veine=1.25, grise=0.30)
    p, z = g.pos(), g.att("fz")
    n = g.bruit(p, 1.7, 4, 0.6, 0.3, graine + 21)
    main = 0.0
    for a, e in mains:
        main = (z - a).abs().lisse(e + 9.0, e - 1.0) + main
    main = (main * (0.35 + n * 1.1)).borne(0, 1)
    boue = (z + (n - 0.5) * 9.0).lisse(pied + 5.0, pied - 4.0)
    r["couleur"] = g.mel(r["couleur"], r["couleur"] * (0.46, 0.38, 0.30), main * 0.75)
    r["couleur"] = g.mel(r["couleur"], (0.040, 0.031, 0.024), boue * 0.78)
    sale = M.crasse(g, p, graine + 31, 0.30, 0.65)                                # la poussière reste dans la gorge et sous les fils
    r["couleur"] = g.mel(r["couleur"], r["couleur"] * (0.36, 0.30, 0.25), sale * 0.75)
    r["rug"] = (r["rug"] - main * 0.20 + boue * 0.10).borne(0.2, 1.0)
    return r


def perle_mat(g, graine=0):
    """Perle de mer, jamais polie : crème au milieu, vert d'eau au bord, des cernes de croissance et un côté plus gris."""
    p = g.pos()
    v, ang = g.bruit(p, 2.1, 4, 0.55, 0.9, graine), g.rasant()
    c = g.mel((0.66, 0.47, 0.41), (0.67, 0.62, 0.52), v.lisse(0.36, 0.64))
    c = g.mel(c, (0.115, 0.330, 0.330), (ang.lisse(0.12, 0.70) * 0.80 + (v - 0.5) * 0.45).borne(0, 0.9))
    cerne = ((p.z * 0.9 + p.x * 0.4 + (v - 0.5) * 1.6) * 9.0).sin() * 0.5 + 0.5
    c = g.mel(c, c * (0.72, 0.78, 0.82), cerne * 0.30)
    c = g.mel(c, (0.10, 0.115, 0.11), M.crasse(g, p, graine, 0.50, 0.5) * 0.65)
    return dict(couleur=c, rug=0.20 + v * 0.10, film=v * 200.0 + 320.0, metal=0.06, sss=0.15, sss_rayon=0.15, vernis=0.7, vernis_rug=0.10, relief=cerne * 0.006 + v * 0.03)


@recette("echo_staff", 176.0, budget=8000, **VUE)
def echo_staff(o):
    """Bâton d'Écho : commun. Un frêne clair cintré à la vapeur en limaçon d'oreille. Entre ses tours, des fils tendus comme sur un
    métier, et un tissage commencé, la navette encore en place ; au milieu, une perle que personne n'a percée."""
    bois = ("frene_clair", frene_mat, dict(graine=9, mains=((Z(0.0), 8.0), (Z(36.0), 6.0)), pied=Z(-66.0)))
    # la hampe, et sept anneaux gravés sous le col : chacun plus loin et moins creux que le précédent, comme un écho
    b, h, r = Z(-73.0), COL + 0.6, 1.46
    anneaux = [(COL - 3.2 - 0.95 * (1.28 ** k - 1) / 0.28, 0.17 * 0.82 ** k) for k in range(7)]

    def taille(t, s, rr, z):
        p = np.stack([rr * np.cos(t), rr * np.sin(t), z], -1)
        return _plane(p, 21) - sum(e * np.exp(-((z - a + 0.03 * np.sin(t * 2 + k)) / 0.085) ** 2) for k, (a, e) in enumerate(anneaux))
    pr = [(0, b), (r * 1.10, b, "v")] + [(r * (1 + 0.10 * (np.exp(-(t / 0.10) ** 2) + 0.7 * np.exp(-((t - 0.72) / 0.16) ** 2)) + 0.02 * math.sin(t * 40)), b + (h - b) * t) for t in (0.06, 0.18, 0.35, 0.55, 0.75, 0.92)] + [(r * 1.02, h, "v"), (0, h)]
    o.ajoute("manche", _droit(F.tour(pr, section=ovale(0.84), relief=taille)), bois, vif=50)
    queue(o, b - 3.4, b + 1.2, r * 1.42, 0.86, FER, "pied", profil=[(0, 0), (0.62, 0.02), (0.98, 0.24), (1.0, 0.62), (0.90, 0.80, "v"), (0.90, 1.0, "v"), (0, 1.0)])
    cordon_croise(o, Z(-8.5), Z(8.5), 1.50, graine=3)
    fusee(o, Z(29.0), Z(43.0), 1.56, "cuir", CUIR_ENCRE, graine=5, nom="prise_haute", pas=1.5)
    # le bois cintré : un col en S, puis la spirale, d'un seul tenant
    t = np.linspace(0, 1, 90)[:, None]
    p0, p1 = np.array([0, 0, COL]), _spire(0.0)
    m0, m1 = np.array([0, 0, 17.0]), 17.0 * (_spire(0.01) - p1) / np.linalg.norm(_spire(0.01) - p1)
    col = (2 * t ** 3 - 3 * t ** 2 + 1) * p0 + (t ** 3 - 2 * t ** 2 + t) * m0 + (3 * t ** 2 - 2 * t ** 3) * p1 + (t ** 3 - t ** 2) * m1
    d = np.linspace(0, TAU * TOURS, 1500)
    c = np.concatenate([[(0, 0, COL - 2.0)], col[:-1], _spire(d)])
    gros = np.concatenate([[1.38], np.interp(t[:-1, 0], [0, 0.35, 1], [1.44, 1.64, 1.56]), _gros(d)])
    s = F.longueur(c)
    u = np.linspace(0, 1, 2000 if F.fin() else 900)
    c, gros = np.stack([np.interp(u * s[-1], s, c[:, k]) for k in range(3)], 1), np.interp(u * s[-1], s, gros)
    gros = gros * np.sqrt(np.clip((1 - u) * s[-1] / 0.55, 0.01, 1))                     # le bout est rond, et la gorge s'arrête avant
    noeud = lambda x: 1 + 0.07 * sum(np.exp(-((x * s[-1] - a) / 1.1) ** 2) for a in (33.0, 68.0, 99.0))
    m = F.tube(c, lambda x: np.interp(x, u, gros) * noeud(x), n=None if F.fin() else 11, haut=(0, 1, 0), aplati=PLAT, tol=0.045)
    lg, a = m.att["long"], m.att["tour"]
    ro = np.interp(lg / s[-1], u, gros)
    _droit(m, ro * np.cos(a), ro * np.sin(a) * PLAT, COL - 2.0 + lg)
    if F.fin():
        q = np.stack([m.att["fx"], m.att["fy"], m.att["fz"]], 1)
        x = np.sin(a) / 0.60                                                          # une gorge creusée à la gouge sur chaque face
        gorge = np.sqrt(np.clip(1 - x ** 2, 0, 1)) * (0.36 + 0.05 * fbm(q * (1, 1, 0.5), 1.4, 3, 7)) * ro / 1.5 * lisse(lg, 12, 24) * lisse(lg, s[-1] - 1.2, s[-1] - 4.5)
        filet = np.exp(-((np.abs(np.sin(a)) - 0.74) / 0.045) ** 2) * lisse(lg, 12, 24) * lisse(lg, s[-1] - 1.2, s[-1] - 4.5) * 0.07
        lien = np.exp(-((lg - 28.0) / 9.0) ** 2)                                      # là où le cintre a forcé, le bois s'est fendu
        fente = np.exp(-((np.sin(a - 0.9 - 0.05 * np.sin(lg * 0.8))) / 0.035) ** 2) * (np.cos(a - 0.9) > 0) * lien
        m.gonfle(_plane(q, 33) - gorge - filet - 0.20 * fente)
    o.ajoute("crosse", m, bois, vif=50)
    # deux ligatures de fil turquoise : l'enture du col, et la fente
    for k, (x0, x1, tours) in enumerate(((0.7, 6.4, 24), (25.4, 29.2, 16))):
        _ligature_courbe(o, f"lien{k}", c, np.where(u * s[-1] < 2.9, np.maximum(gros, 1.52), gros), s[-1], x0, x1, tours, k)
    # la chaîne
    part = lambda d: np.clip(1.16 * np.exp(-((np.degrees(d) - 186) / 46) ** 2 / 2) + 0.16 * np.sin(np.degrees(d) / 9.0) * (np.degrees(d) > 186), 0.06, 1.0)
    o.ajoute("tissage", _tissu(d, part), ("tissage", tissage_mat, dict(graine=4)), vif=40)
    g = np.random.default_rng(12)
    fils, boucles = [], []
    for k, dk in enumerate(np.radians(np.arange(22, 476, 5.0))):
        deg = math.degrees(dk)
        if deg > 360 and k % 2:
            continue
        v0 = float(part(dk)) - 0.05 if 112 < deg < 264 else -0.04
        if abs(deg - 77) < 2.6:                                             # un fil a lâché
            z = _ecart(dk, 0.0)
            fils.append(F.tube(F.courbe([z, z + (0.2, -0.3, -1.0), z + (0.9, -0.5, -1.9), z + (0.7, -0.2, -2.6), z + (0.1, -0.5, -2.5)], 40), 0.085, n=None if F.fin() else 3))
            continue
        if v0 < 0.93:
            e = 0.05 * g.normal()
            x = np.linspace(v0, 1.03, 12 if F.fin() else 2)
            fils.append(F.tube(_ecart(np.full(len(x), dk), x) + np.array([0, 1, 0]) * (e * np.sin(np.pi * x))[:, None], 0.088 if F.fin() else 0.10, n=8 if F.fin() else 3, bouts=False))
        if F.fin():                                                         # il traverse le tour du dehors, et s'enroule sur le suivant
            f = np.linspace(0, TAU, 40)
            w = _gros(dk + TAU) + 0.06
            boucles.append(F.tube(_spire(dk + TAU) + _dehors(dk + TAU) * (w * PLAT * np.cos(f))[:, None] + np.array([0, 1, 0]) * (w * np.sin(f))[:, None] + np.gradient(_spire(dk + TAU + f * 0.004), axis=0) * 2, 0.088, n=8))
            if deg < 360 and k % 2:                                         # dehors, le même fil ressort par le trou d'à côté : un point de couture
                x = dk + np.radians(np.linspace(0, 5.0, 9))
                boucles.append(F.tube(_spire(x) + _dehors(x) * (_gros(x) * PLAT + 0.07 - 0.30 * np.abs(np.linspace(-1, 1, 9)) ** 6)[:, None] + (0, 0.06 * g.normal(), 0), 0.095, n=8))
    o.ajoute("chaine", F.reunit(fils), CHAINE, vif=60)
    if F.fin():
        o.ajoute("boucles", F.reunit(boucles), CHAINE, vif=60)
    # la navette d'os, glissée dans la chaîne là où le travail s'est arrêté
    dn = math.radians(299)
    axe = _spire(dn + 0.05) - _spire(dn - 0.05)
    Rn, on = F.vers(axe / np.linalg.norm(axe), haut=(0, 1, 0)), _ecart(dn, 0.46) + (0, -0.16, 0)
    L = 3.5
    nav = F.tour([(0, -L), (0.14, -L * 0.94), (0.44, -L * 0.72), (0.66, -L * 0.36), (0.72, 0), (0.66, L * 0.36), (0.44, L * 0.72), (0.14, L * 0.94), (0, L)], section=ovale(0.62))
    o.ajoute("navette", nav.matrice(Rn, on), IV, vif=40)
    if F.fin():
        q = np.linspace(0, TAU * 17, 17 * 30)
        z = -1.75 + 3.5 * q / q[-1] + 0.10 * np.sin(q * 0.31)
        rr = 0.70 - 0.05 * (z / 1.75) ** 2 + 0.085
        fn = F.corde(np.stack([rr * np.cos(q), rr * 0.64 * np.sin(q), z], 1), 0.115, 2)
    else:
        fn = F.tour([(0.50, -1.95, "v"), (0.80, -1.80), (0.86, 0), (0.80, 1.80), (0.50, 1.95, "v")], section=ovale(0.66))
    o.ajoute("navette_fil", fn.matrice(Rn, on), TURQUOISE, vif=60)
    bout = [_ecart(math.radians(x), v) + (0, y, 0) for x, v, y in ((262, 0.16, -0.10), (268, 0.30, 0.12), (274, 0.22, -0.14), (281, 0.42, 0.10), (287, 0.40, -0.2))]
    o.ajoute("fil_navette", F.corde(F.courbe(bout, 60), 0.10, 2), TURQUOISE, vif=60)
    # la perle, tenue entre trois fils devant et trois derrière
    cp, rp = np.array([0.0, -CONE * 0.735, COEUR[2]]), 2.75
    perle = F.boule(rp)
    if F.fin():
        perle.gonfle(0.045 * fbm(perle.v, 1.8, 3, 8) + 0.012 * fbm(perle.v, 0.5, 3, 9))
    o.ajoute("perle", perle.bouge(*cp), ("perle_pale", perle_mat, dict(graine=8)), vif=80)
    tenue = []
    for k in range(6):
        face, an = (-1 if k < 3 else 1), math.radians(18 + 60 * (k % 3) + (30 if k > 2 else 0))
        u_, w_ = np.array([math.cos(an), 0, math.sin(an)]), np.array([-math.sin(an), 0, math.cos(an)])
        e = 0.95 * (1 if k % 2 else -1)                                     # aucun ne passe au milieu : ils dessinent un triangle
        rc = math.sqrt(rp ** 2 - e ** 2) + 0.07
        pts = []
        for s_ in (-1, 1):                                                  # il part du bois, de chaque côté
            x = np.linspace(0, TAU, 721) + TAU * (TOURS - 1)
            i = np.argmax((_dehors(x) * u_ * s_).sum(1) - 0.02 * np.abs((_spire(x) - cp) @ w_ - e))
            pts.append(_spire(x[i]) - _dehors(x[i]) * _gros(x[i]) * PLAT * 0.9)
        ang = np.linspace(-1.12, 1.12, 24 if F.fin() else 5)
        arc = cp + w_ * e + u_ * (rc * np.sin(ang))[:, None] + np.array([0, face, 0]) * (rc * np.cos(ang))[:, None]
        tenue.append(F.tube(np.concatenate([pts[0][None], arc, pts[1][None]]), 0.088 if F.fin() else 0.10, n=8 if F.fin() else 3, bouts=False, tol=0.04))
    o.ajoute("tenue", F.reunit(tenue), CHAINE, vif=60)
    fin_baton(o, foyer=tuple(cp))


# ---- peu commun ------------------------------------------------------------------------------------------------------
def _corail(graine=2, niveaux=4):
    """Buisson de corail en éventail : chaque branche se partage en deux ou trois, le bout reste rond."""
    g = np.random.default_rng(graine)
    br = []

    def pousse(p, d, L, r, n):
        d = d / np.linalg.norm(d)
        q = p + d * L * 0.5 + g.normal(0, 0.05, 3) * L
        b = p + d * L + np.array([0, 0, 0.10 * L])
        br.append((np.array([p, q, b]), r, r * (0.80 if n else 0.92), n))
        if n:
            k = 3 if n >= niveaux - 1 else 2
            for j in range(k):
                a = (j - (k - 1) / 2) * (0.92 if k == 2 else 0.74) + g.normal(0, 0.13)
                c, s = math.cos(a), math.sin(a)
                e = np.array([d[0] * c + d[2] * s, d[1] * 0.6 + g.normal(0, 0.17), -d[0] * s + d[2] * c])
                pousse(b, e, L * g.uniform(0.70, 0.86), r * 0.76, n - 1)
    pousse(np.array([0, 0, 57.0]), np.array([0.05, 0, 1.0]), 10.0, 2.05, niveaux)
    return br


@recette("coral_staff", 176.0, **VUE)
def coral_staff(o):
    """Bâton de Corail sourd : peu commun. Un corail qui n'arrête pas de chanter, emmailloté de feutre pour que les voisins dorment."""
    hampe(o, haut=61.0, graine=22, matiere=("bois_flotte", M.bois, dict(graine=6, clair=(0.245, 0.205, 0.165), sombre=(0.090, 0.070, 0.055))), prise=("corde", None), pied=CU)
    br = _corail()
    if F.fin():
        def f(p):
            d = np.full(p.shape[:-1], 1e9)
            for l, a, b, n in br:
                d = Q.union(d, Q.chaine(p, l, (a, (a + b) / 2, b), 0.4), 0.55 * a)
            return d
        P_ = np.concatenate([b[0] for b in br])
        m = Q.volume(f, P_.min(0) - 2.4, P_.max(0) + 2.4, pas=0.24, relief=lambda p: 0.10 * fbm(p, 0.9, 4, 3) - 0.05 * lisse(cellules(p, 0.62, 4)[0], 0.22, 0.08))
        dmin = np.full(len(m.v), 1e9)
        for l, a, b, n in br:
            if n == 0:
                dmin = np.minimum(dmin, np.linalg.norm(m.v - l[-1], axis=1))
        m.att["bout"] = np.clip(1.25 - dmin / 2.4, 0, 1)
    else:
        l = []
        for q, a, b, n in br:
            if n or F.ecart() < 0.2:
                l.append(F.tube(F.courbe(np.vstack([q[:1] - (q[1] - q[0]) * 0.15, q[1:]]), 8), lambda t, a=a, b=b: (a + (b - a) * t) * (np.clip((1 - t) * 5 + 0.45, 0, 1) if n == 0 else 1.0), n=max(3, 6 - (4 - n))))
        m = F.reunit(l)
        m.att["bout"] = np.zeros(len(m.v))
    o.ajoute("corail", m, ("corail", corail, dict(graine=3)), vif=60)
    # le feutre, enroulé puis noué ; un pan pend
    feutre = ("feutre_sourd", M.toile, dict(clair=(0.150, 0.190, 0.250), sombre=(0.045, 0.058, 0.088), maille=0.16, graine=5, voile=1.0, sale=0.4))

    def bande_(u, v):
        s = v * TAU * 3.1
        z = 56.5 + 11.0 * v + (u - 0.5) * 5.4
        r = 2.55 + 1.9 * lisse(z, 60, 69) + 0.34 * v + 0.22 * np.sin(s * 2.3 + u * 4) + 0.35 * np.abs(u - 0.5) ** 2 * 4 * 0.3
        return np.stack([r * 1.05 * np.cos(s), r * 0.95 * np.sin(s), z], -1)
    o.ajoute("feutre", F.epaissit(F.nappe(bande_, 40 if F.fin() else 2, 520 if F.fin() else 22), 0.28), feutre, vif=60)

    def pan(u, v):
        x = 3.7 + 2.4 * v + 0.9 * np.sin(v * 3.0 + 0.5) + (u - 0.5) * 4.6 * (0.55 + 0.45 * v)
        return np.stack([x, -2.6 - 1.3 * np.sin(v * 2.4) + 0.55 * np.sin(u * 6 + v * 3), 66.0 - 15.0 * v + 0.6 * np.sin(u * 5)], -1)
    o.ajoute("pan", F.epaissit(F.nappe(pan, 60 if F.fin() else 3, 160 if F.fin() else 6), 0.26), feutre, vif=60)
    collier(o, 56.0, 2.2, 2.5, 2.3, 0.45, CU, "cercle", 3)
    collier(o, 66.6, 1.5, 4.5, 4.1, 0.42, CU, "cercle_haut", 5)
    fin_baton(o, foyer=(0, 0, 86))


# ---- rare ---------------------------------------------------------------------------------------------------------------
@recette("choir_staff", 180.0, **VUE)
def choir_staff(o):
    """Bâton du Chœur : rare. Cinq tuyaux de cuivre verdi, cinq voix. La plus haute n'est pas la plus juste."""
    hampe(o, haut=60.5, graine=23, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=CU_V)
    tuy = ("cuivre_tuyau", M.cuivre, dict(graine=8, oxy=0.95, use=0.9))
    haut = (87.0, 95.5, 103.0, 92.0, 83.0)
    for k, h in enumerate(haut):
        x = (k - 2) * 4.55
        y = -0.55 * (1 - ((k - 2) / 2) ** 2) + 0.35
        r = 1.98 - 0.08 * abs(k - 2)
        z0 = 69.5
        ext = [(0.62, 0.0, "v"), (r * 0.98, 4.6, "v"), (r, 4.9), (r, h - z0 - 1.5), (r * 1.10, h - z0 - 1.2, "v"), (r * 1.12, h - z0 - 0.3, "v"), (r * 0.98, h - z0, "v"), (r * 0.80, h - z0 - 0.4), (r * 0.78, h - z0 - 5.0, "v"), (0, h - z0 - 5.2)]
        rel = lambda t, s, rr, z, k=k: 0.035 * fbm(np.stack([rr * np.cos(t), rr * np.sin(t), z], -1), 1.4, 4, 30 + k) - 0.55 * lisse(np.abs(((t + math.pi / 2 + math.pi) % TAU) - math.pi), 0.62, 0.50) * lisse(z, 5.0, 5.5) * lisse(z, 7.6, 6.9) * (rr > 0.9 * r)
        m = F.tour(ext, relief=rel)
        o.ajoute(f"tuyau{k}", m.bouge(x, y, z0), tuy, vif=50)
        # la lèvre et le souffle qui luit derrière
        a = np.linspace(-math.pi / 2 - 0.60, -math.pi / 2 + 0.60, 40)
        for zz, e in ((z0 + 7.75, 0.24), (z0 + 5.05, 0.20)):
            o.ajoute(f"levre{k}{int(zz * 10)}", F.tube(np.stack([x + r * 1.03 * np.cos(a), y + r * 1.03 * np.sin(a), 0 * a + zz], 1), lambda t, e=e: e * (1 - 0.6 * np.abs(2 * t - 1) ** 3)), tuy, vif=60)
        o.ajoute(f"souffle{k}", F.tube(np.stack([x + r * 0.92 * np.cos(a * 0.82 - 0.283), y + r * 0.92 * np.sin(a * 0.82 - 0.283), 0 * a + z0 + 6.35], 1), 0.52, aplati=1.7, haut=(0, 0, 1)), lum("souffle", VERT_DOUX, 3.4), vif=80)
        # le pied du tuyau rejoint la hampe
        o.ajoute(f"pied{k}", F.tube(F.courbe([(0.55 * (k - 2) * 0.7, 0.2, 59.0), (x * 0.42, y * 0.6, 64.0), (x * 0.92, y, 67.4), (x, y, 70.4)], 50), lambda t: 0.62 + 0.10 * np.sin(np.pi * t)), tuy, vif=60)
    # deux bandes tiennent le rang
    for k, (z, e) in enumerate(((72.3, 0.62), (80.9, 0.50))):
        t = np.linspace(0, TAU, 220, endpoint=False)
        s = (np.abs(np.cos(t)) ** 6 + np.abs(np.sin(t)) ** 6) ** (-1 / 6)
        c = np.stack([11.35 * s * np.cos(t), 2.55 * s * np.sin(t) - 0.45 * (1 - np.clip(np.abs(11.35 * s * np.cos(t)) / 11, 0, 1) ** 2), z + 0 * t], 1)
        o.ajoute(f"bande{k}", F.tube(c, e, ferme=True, aplati=0.45, haut=(0, 0, 1), section=F.carre(4)), CU_V, vif=50)
    collier(o, 60.0, 3.2, 2.3, 2.1, 0.55, CU_V, "douille", 3)
    virole(o, 56.6, 0.9, 1.55, 0.86, 0.36, CU_V, "jonc", 2)
    fin_baton(o, foyer=(0, 0, 90), lueur=VERT_DOUX["couleur"])


VERT_DOUX = dict(couleur=(0.10, 0.80, 0.62), coeur=(0.50, 1.0, 0.86))


@recette("lamp_staff", 180.0, **dict(VUE, pose=[("y", 26), PENCHE]))
def lamp_staff(o):
    """Bâton des Lampes : rare. Trois lampes basses à la crosse. Les gens de la Galerie en éteignaient une par absent."""
    # la hampe et sa crosse ne font qu'une pièce de bois
    hampe(o, haut=58.0, graine=24, matiere=NOIR, prise=("cuir", CUIR_NOIR), pied=CU_V)
    cr = F.courbe([(0, 0, 55.0), (-0.6, 0, 66.0), (-1.6, 0, 78.0), (0.2, 0, 90.0), (6.6, 0, 98.6), (15.4, 0, 99.0), (21.6, 0, 92.6), (20.6, 0, 86.4), (16.6, 0, 86.2), (15.4, 0, 90.2)], 300)
    m = F.tube(cr, lambda t: 1.95 - 1.05 * t ** 1.2, haut=(0, 1, 0), aplati=1.08)
    if F.fin():
        m.gonfle(0.05 * fbm(m.v, 1.0, 4, 3) - 0.06 * lisse(cretes(m.v, 1.1, 3, 4), 0.68, 0.90))
    o.ajoute("crosse", m, NOIR, vif=50)
    # une veine de cuivre verdi court sur le dos de la crosse
    T_, N_, B_ = F.reperes(cr, haut=(0, 1, 0))
    dos = cr - np.cross(T_, [0, 1.0, 0]) * (1.95 - 1.05 * np.linspace(0, 1, 300)[:, None] ** 1.2) * 0.93
    o.ajoute("veine", F.tube(dos[14:-24:2], lambda t: 0.42 * np.clip(np.minimum(t, 1 - t) * 12, 0.2, 1) ** 0.5), CU_V, vif=60)
    verre_ = ("verre_lampe", M.verre, dict(teinte=(0.99, 0.95, 0.88), onde=0.3, sale=0.3, graine=5))
    for k, (u, L, s) in enumerate(((0.560, 4.0, 1.38), (0.735, 9.0, 1.62), (0.985, 7.0, 1.24))):
        p = cr[int(u * 299)] - [0, 0, 1.0]
        pend = np.array([p[0], p[1], p[2] - L])
        avant = len(o.pieces)
        # anneau, chaîne
        n = max(2, int(L / 1.55))
        ma = []
        for j in range(n):
            t = np.linspace(0, TAU, 60, endpoint=False)
            z = p[2] - (j + 0.5) * L / n
            ma.append(F.tube(np.stack([0.42 * np.cos(t), 0 * t, (L / n * 0.66) * np.sin(t)], 1), 0.15, ferme=True, haut=(0, 1, 0), n=None if F.fin() else 3).tourne("z", 90 * (j % 2)).bouge(p[0], p[1], z))
        o.ajoute(f"chaine{k}", F.reunit(ma), CU_V, vif=60)
        # la lampe : toit, trois montants, coupelle, verre, flamme
        toit = F.tour([(0, 0.9), (0.45, 0.8), (0.6, 0.1), (2.1, -1.1), (2.45, -1.5, "v"), (2.3, -1.75, "v"), (0, -1.5)], relief=lambda t, s_, r, z: 0.10 * np.cos(6 * t) * (r > 1.2))
        coup = F.tour([(0, -7.3), (0.5, -7.2), (0.7, -6.6), (1.9, -6.2), (2.2, -5.6, "v"), (2.05, -5.4, "v"), (0, -5.5)])
        o.ajoute(f"toit{k}", toit.taille(s).bouge(*pend), CU_V, vif=40)
        o.ajoute(f"coupelle{k}", coup.taille(s).bouge(*pend), CU_V, vif=40)
        mo = []
        for j in range(3):
            a = TAU * (j + 0.25) / 3
            c = F.courbe([(1.95 * math.cos(a), 1.95 * math.sin(a), -1.5), (2.45 * math.cos(a), 2.45 * math.sin(a), -3.5), (1.95 * math.cos(a), 1.95 * math.sin(a), -5.6)], 40)
            mo.append(F.tube(c, 0.24, n=None if F.fin() else 3))
        o.ajoute(f"montants{k}", F.reunit(mo).taille(s).bouge(*pend), CU_V, vif=60)
        dehors_ = [(0.0, -5.3), (1.35, -5.2), (1.85, -3.6), (1.45, -1.9)]
        v = F.tour(dehors_ + ([(1.30, -1.9), (1.68, -3.6), (1.22, -5.05), (0, -5.12)] if F.fin() else []))
        o.ajoute(f"verre{k}", v.taille(s).bouge(*pend), verre_, vif=60, flotte=True)
        fl = F.tour([(0, -5.1), (0.95, -4.7), (1.22, -3.9), (0.80, -2.8), (0, -1.8)])
        o.ajoute(f"flamme{k}", fl.taille(s).bouge(*pend), lum("flamme_basse", AMBRE, 11.0 if k != 2 else 7.0), vif=80, flotte=True)
        if F.icone():                                  # l'image penche le bâton : les lampes, elles, pendent droit
            for q in o.pieces[avant:]:
                q.m.tourne("y", -26, p)
    collier(o, 57.0, 2.6, 2.15, 2.0, 0.5, CU_V, "douille", 4)
    fin_baton(o, foyer=(12, 0, 78), lueur=AMBRE["couleur"])


# ---- épique --------------------------------------------------------------------------------------------------------------
@recette("tidal_memory", 178.0, **VUE)
def tidal_memory(o):
    """Mémoire des Marées : épique. Une coquille de nacre qui n'a jamais rendu son eau. Quand on l'incline, la marée descend dedans."""
    hampe(o, haut=61.0, graine=25, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=IV)
    cx, cz = 0.5, 80.5
    tours, a0 = 2.55, 0.85
    th1 = tours * TAU
    b = math.log(11.0 / a0) / th1
    phase = -0.62                                     # l'ouverture regarde en haut à droite
    R = lambda t: a0 * np.exp(b * t)

    def coq(u, v):
        t = v * th1
        r = R(t)
        k = 0.575 * r                                 # la spire touche la précédente
        a = u * TAU
        sect = 1 + 0.035 * np.cos(a * 2)
        rr = r + k * np.cos(a) * sect
        an = t + phase - th1
        return np.stack([cx + rr * np.cos(an), 0.86 * k * np.sin(a) * sect, cz + rr * np.sin(an)], -1)
    m = F.nappe(coq, 90 if F.fin() else (9 if F.ecart() < 0.2 else 6), 620 if F.fin() else (34 if F.ecart() < 0.2 else 20), ferme_u=True)
    if F.fin():
        n = m.normales()
        t = m.att["v"] * th1
        m.v += n * (0.085 * np.sin(t * 24) * np.clip(t / 9, 0.1, 1) + 0.10 * fbm(m.v, 1.6, 4, 5))[:, None]
    if (m.normales()[:, 1] * m.v[:, 1]).mean() < 0:
        m.retourne()
    m.att["tour_"] = m.att["v"] * tours
    o.ajoute("coquille", m, ("nacre_coquille", _coquille, dict(graine=6)), vif=60)
    # l'eau, retenue à l'ouverture
    an = phase
    rb, kb = R(th1), 0.575 * R(th1)
    t = np.linspace(0, TAU, 90 if F.fin() else 10, endpoint=False)
    c0 = np.array([cx + rb * math.cos(an), 0, cz + rb * math.sin(an)])
    e1, e3 = np.array([math.cos(an), 0, math.sin(an)]), np.array([-math.sin(an), 0, math.cos(an)])
    prof = F.tour([(0, 1.25), (kb * 0.55, 1.0), (kb * 0.86, 0.35, "v"), (kb * 0.80, -2.6), (0, -3.4)], section=lambda a: 1 / np.sqrt(np.cos(a) ** 2 + (np.sin(a) / 0.86) ** 2), relief=lambda a, s, r, z: 0.16 * np.sin(r * 2.1 + 0.6) * (z > 0.3))
    RM = np.stack([e1, [0, 1.0, 0], e3], 1)
    if np.linalg.det(RM) < 0:
        RM = np.stack([e1, [0, -1.0, 0], e3], 1)
    o.ajoute("eau", prof.matrice(RM, c0), ("eau_gardee", _eau, dict(graine=4)), vif=70, flotte=True)
    # lèvre d'ivoire autour de l'ouverture
    l = np.stack([(kb * 1.03) * np.cos(t), 0.86 * kb * 1.03 * np.sin(t), 0 * t], 1) @ RM.T + c0
    o.ajoute("levre", F.tube(l, 0.62, ferme=True), IV, vif=60)
    # griffes d'ivoire et anneau rompu
    for k, (x, y) in enumerate(((-4.6, 2.1), (-4.6, -2.1), (4.4, 2.0), (4.4, -2.0))):
        q = F.courbe([(0.16 * x, 0.4 * y, 58.0), (0.75 * x, 0.95 * y, 62.6), (1.15 * x, 1.55 * y, 68.2), (1.02 * x, 1.75 * y, 73.2 - 0.6 * (x > 0))], 60)
        o.ajoute(f"griffe{k}", F.tube(q, lambda t: 0.92 * (1 - 0.80 * t ** 1.4)), IV, vif=60)
    a = np.linspace(math.radians(-58), math.radians(222), 260)
    o.ajoute("anneau", F.tube(np.stack([cx + 17.4 * np.cos(a), 0 * a, cz + 17.4 * np.sin(a)], 1), lambda t: 0.74 * np.clip(np.minimum(t, 1 - t) * 26, 0.45, 1) ** 0.6, haut=(0, 1, 0), aplati=0.8), CU_V, vif=60)
    for k, d in enumerate((-58, 222)):
        p = np.array([cx + 17.4 * math.cos(math.radians(d)), 0, cz + 17.4 * math.sin(math.radians(d))])
        o.ajoute(f"embout{k}", F.boule((1.05, 1.05, 1.05), centre=p), IV, vif=60)
    for k, d in enumerate((-40, 204)):
        p = np.array([cx + 17.0 * math.cos(math.radians(d)), 0, cz + 17.0 * math.sin(math.radians(d))])
        o.ajoute(f"bras{k}", F.tube(F.courbe([(0.4 if d < 0 else -0.4, 0, 60.0), (p[0] * 0.55, 0, 62.4), p], 50), lambda t: 0.80 - 0.30 * t), CU_V, vif=60)
    collier(o, 59.0, 3.0, 2.3, 2.1, 0.6, IV, "douille", 3)
    fin_baton(o, foyer=tuple(c0), lueur=BLEU["couleur"])


def _coquille(g, graine=0):
    """Nacre de nautile : irisée au bord, zébrée d'indigo comme une carte des marées."""
    p = g.pos()
    r = nacre_mat(g, graine, a=(0.36, 0.44, 0.47), b=(0.50, 0.38, 0.42), lignes=1.4)
    t, u = g.att("tour_"), g.att("u")
    n = g.bruit3(p, 2.6, 3, graine + 3)
    bas = (u * 6.2832).cos()                                  # 1 sur le dos de la spire, -1 au creux
    z = ((t * 6.2832 * 6.0 + n.x * 1.5 + bas * 1.5).sin() * 0.5 + 0.5).lisse(0.50, 0.64) * bas.lisse(-0.75, 0.10) * t.lisse(2.45, 1.90) * t.lisse(0.25, 0.6)
    r["couleur"] = g.mel(r["couleur"], g.mel((0.018, 0.048, 0.090), (0.040, 0.120, 0.150), n.y + 0.5), z * 0.92)
    r["rug"] = 0.16
    return r


def _eau(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 2.0, 4, 0.55, 0.8, graine)
    k = g.cellules(p + g.bruit3(p, 1.5, 2, graine) * 0.8, 1.7, "DISTANCE_TO_EDGE").lisse(0.16, 0.02)
    c = g.mel((0.004, 0.060, 0.190), (0.030, 0.26, 0.52), v)
    return dict(couleur=c, rug=0.04, lueur=g.mel(c, (0.30, 0.78, 1.0), k * 0.75), force=1.7, relief=(v - 0.5) * 0.12, vernis=1.0, vernis_rug=0.03)


@recette("struck_sentence", 184.0, **dict(VUE, trapu=0.15))
def struck_sentence(o):
    """La Phrase rayée : épique. Une plume géante ; sur sa lame d'ivoire, le Greffier a rayé la même phrase tous les soirs."""
    hampe(o, haut=60.5, graine=26, matiere=NOIR, prise=("cuir", CUIR_NOIR), pied=IV)
    # la plume : deux becs séparés par une fente, un œil
    pts = [(-3.0, 60, 1), (-3.8, 66), (-8.6, 72.8), (-9.9, 81.0), (-7.0, 91.0), (-2.6, 101.0), (0.0, 109.0, 1), (2.6, 101.0), (7.0, 91.0), (9.9, 81.0), (8.6, 72.8), (3.8, 66), (3.0, 60, 1)]
    oeil = [(0 + 1.35 * math.cos(t), 86.2 + 1.9 * math.sin(t)) for t in np.linspace(0, TAU, 16, endpoint=False)]
    fente = np.stack([0 * np.linspace(0, 1, 40), np.linspace(88.2, 108.6, 40)], 1)
    c = P.Contour(P.trace(pts, 0.14), P.trace(oeil, 0.12))
    cr = lambda x, z: -0.055 * x ** 2 * lisse(z, 108, 92)               # la plume est creusée comme une vraie
    h = lambda d, x, z: 0.72 * np.clip(d / 0.9, 0, 1) ** 0.8 * (1 - 0.35 * lisse(z, 84, 108))
    m = P.plaque(c, h, lignes=(0.9, 1.5), aretes=(fente,), relief=lambda x, z, d, k: -0.55 * np.exp(-(x / 0.13) ** 2) * lisse(z, 87.6, 88.6) + 0.10 * np.exp(-((d - 2.3) / 0.16) ** 2) + P.battu(3, 1.8, 0.015, 0.003)(x, z, d, k), fond=lambda x, z: -cr(x, z) * 0.55)
    o.ajoute("plume", m, ("acier_plume", ACIER()[1], dict(graine=71, fil=1.7, rouille=0.0, use=0.5, plat=((0.030, 0.026, 0.052), (0.105, 0.092, 0.150)), vif=(0.74, 0.70, 0.80))), vif=26)
    # la tablette d'ivoire, sur les deux faces, et ses lignes rayées
    li = [(75.2, 6.2), (77.7, 7.0), (80.2, 7.3), (82.7, 6.9)]
    for f in (-1, 1):
        t = P.plaque(P.trace([(-6.4, 73.0, 1), (-7.7, 78.5), (-6.8, 84.6, 1), (-3.1, 83.7), (0, 82.9), (3.1, 83.7), (6.8, 84.6, 1), (7.7, 78.5), (6.4, 73.0, 1), (0, 72.2)], 0.14), lambda d, x, z: 0.46 * np.clip(d / 0.4, 0, 1) ** 0.6, lignes=(0.4,),
                     relief=lambda x, z, d, k: sum(-0.13 * np.exp(-((z - zz - 0.10 * np.sin(x * 5 + zz)) / 0.34) ** 4) * (np.sin(x * 4.3 + zz * 7) + 0.55 * np.sin(x * 9.7 + zz) > -0.35) * (np.abs(x) < w - 0.7) for zz, w in li) * (d > 0.5), fond=lambda x, z, f=f: f * 1.02 + 0 * x - cr(x, z) * 0.55)
        o.ajoute(f"tablette{f}", t, ("ivoire_ecrit", _ecrit, dict(graine=4)), vif=40)
        for k, (zz, w) in enumerate(li):
            x = np.linspace(-w + 0.4, w - 0.4 - (1.6 if k == 3 else 0), 50)
            y = f * (1.02 + 0.46 + 0.10) - cr(x, zz) * 0.55
            q = np.stack([x, y, zz + 0.10 * np.sin(x * 1.7 + k) + 0.05 * x], 1)
            # la rature est une barre d'encre ; la lumière passe dessous, comme si le mot insistait
            o.ajoute(f"rature{f}{k}", F.tube(q, lambda t: 0.52 * np.clip(np.minimum(t, 1 - t) * 12, 0.25, 1), aplati=0.45, haut=(0, 0, 1)), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.08)), vif=80)
            o.ajoute(f"dessous{f}{k}", F.tube(q[2:-2] + [0, -f * 0.04, -0.66], lambda t: 0.24 * np.clip(np.minimum(t, 1 - t) * 9, 0.12, 1), aplati=0.6, haut=(0, 0, 1)), lum("rature", VIOLET, 6.4), vif=80)
    # une goutte d'encre pend au bec, sans tomber
    o.ajoute("goutte", F.tour([(0, 0), (0.85, 0.6), (1.0, 1.5), (0.55, 2.8), (0, 4.2)][::1]).tourne("x", 180).bouge(0, 0, 116.0), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.08)), vif=70, flotte=True)
    # monture d'ivoire et bague
    queue(o, 57.4, 66.4, 3.6, 0.72, IV, "monture", profil=[(0.42, 0.0, "v"), (0.70, 0.02), (0.76, 0.22), (0.58, 0.36), (0.66, 0.52), (1.0, 0.78), (1.02, 0.98, "v"), (0, 1.0)])
    virole(o, 56.4, 1.2, 1.5, 0.84, 0.42, CU_V, "bague", 3)
    fin_baton(o, foyer=(0, 0, 79), lueur=VIOLET["couleur"])


def _ecrit(g, graine=0):
    r = M.ivoire(g, graine, clair=(0.66, 0.62, 0.54), sombre=(0.36, 0.32, 0.26))
    k = g.att("occ").lisse(0.80, 0.55) * g.att("d").lisse(0.35, 0.6)
    r["couleur"] = g.mel(r["couleur"], (0.030, 0.022, 0.030), k * 0.95)
    return r


# ---- légendaire --------------------------------------------------------------------------------------------------------
@recette("eight_centuries", 184.0, **dict(VUE, el=17))
def eight_centuries(o):
    """Huit Siècles : légendaire. Un anneau par siècle sans arrêt. Ils tournent encore, chacun à sa vitesse, autour d'un fil de lumière."""
    hampe(o, haut=58.0, graine=27, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=OR)
    ray = (5.2, 7.9, 10.0, 11.2, 11.0, 9.6, 7.3, 4.6)
    mats = [("siecle_pierre", M.fer, dict(graine=2, rouille=0.0)), ("siecle_rouille", M.fer, dict(graine=5, rouille=1.0)), ("siecle_vert", M.cuivre, dict(graine=6, oxy=1.15)), ("siecle_cuivre", M.cuivre, dict(graine=8, oxy=0.15)),
            ("siecle_bois", M.bois, dict(graine=9, clair=(0.26, 0.150, 0.075), sombre=(0.085, 0.042, 0.021))), ("siecle_ivoire", M.ivoire, dict(graine=3)), ("siecle_nacre", nacre_mat, dict(graine=6)), OR]
    g = np.random.default_rng(12)
    axes_ = []
    for k, (r, mt) in enumerate(zip(ray, mats)):
        z = 66.0 + 4.55 * k
        t = np.linspace(0, TAU, 260, endpoint=False)
        w = 1.12 - 0.05 * abs(k - 3.5)
        c = np.stack([r * np.cos(t), r * np.sin(t), 0 * t], 1)
        m = F.tube(c, w, ferme=True, section=F.carre(4.5), aplati=0.42, haut=(0, 0, 1), n=None if F.fin() else 4)
        if F.fin():
            an = np.arctan2(m.v[:, 1], m.v[:, 0])
            q = np.stack([np.cos(an) * r, np.sin(an) * r, m.v[:, 2] * 1.0], 1)
            m.gonfle(0.05 * fbm(m.v, 1.0, 4, k) - (0.16 - 0.018 * k) * lisse(cretes(m.v, 1.6, 4, k + 9), 0.60, 0.88) - 0.09 * (np.abs(np.sin(an * (9 + k))) < 0.06) * (np.abs(m.v[:, 2]) < w))
        a, b = g.uniform(-15, 15), g.uniform(-11, 11)
        o.ajoute(f"siecle{k}", m.tourne("x", a).tourne("y", b).bouge(0, 0, z), mt, vif=50, flotte=True)
        axes_.append(dict(piece=f"siecle{k}", centre=[0, 0, round(z, 2)], axe=[0, 0, 1], tour_s=round(9 + 3.7 * k, 1)))
    o.ajoute("fil", F.tube(np.stack([0 * np.linspace(0, 1, 60), 0 * np.linspace(0, 1, 60), np.linspace(60.5, 103.0, 60)], 1), lambda t: 0.62 * np.clip(np.minimum(t * 5, (1 - t) * 1.6), 0.06, 1) ** 0.8), lum("fil_siecles", AMBRE, 4.2), vif=80, flotte=True)
    # trois doigts d'or pâle, trois lignes de marée
    for k in range(3):
        a = TAU * (k + 0.30) / 3
        d = np.array([math.cos(a), math.sin(a), 0])
        q = F.courbe([d * 0.9 + [0, 0, 54.0], d * 2.2 + [0, 0, 57.4], d * 3.4 + [0, 0, 60.0], d * 2.6 + [0, 0, 63.2]], 50)
        o.ajoute(f"doigt{k}", F.tube(q, lambda t: 0.95 * (1 - 0.72 * t)), OR, vif=60)
        collier(o, 55.6 - 1.75 * k, 1.05 - 0.2 * k, 2.0 - 0.07 * k, 1.85 - 0.06 * k, 0.36, OR, f"maree{k}", k + 4)
    fin_baton(o, foyer=(0, 0, 82), lueur=AMBRE["couleur"], axe_flottant=dict(pieces=axes_))


def plume_oie(L, W, creux=0.9, graine=0, entailles=3):
    """Plume à écrire : barbes en deux moitiés, entaillées, autour d'un tuyau taillé. Debout, le tuyau en bas, face vers -y."""
    g = np.random.default_rng(graine)
    n = 90
    s = np.linspace(0, 1, n)
    prof = lambda s, k: W / 2 * k * np.sin(np.pi * np.clip(s, 0, 1) ** 0.62) ** 0.62 * (1 - 0.28 * s)
    g0, d0 = prof(s, 0.72), prof(s, 1.18)
    for q, k in ((g0, 0), (d0, 1)):
        for c in g.uniform(0.22, 0.88, entailles):
            i = int(c * n)
            for j in range(i, min(n, i + 5)):
                q[j] *= 0.42 + 0.13 * (j - i)
    b = np.concatenate([np.stack([d0, s * L], 1), np.stack([-g0, s * L], 1)[::-1]])
    b = b[np.concatenate([[True], np.linalg.norm(np.diff(b, axis=0), axis=1) > 1e-3])]
    m = P.plaque(P.Contour(F.reechantillonne(np.column_stack([np.vstack([b, b[:1]]), np.zeros(len(b) + 1)]), max(60, int(3.0 * L / 0.16)))[:-1, :2]), lambda d, x, z: 0.10 * np.clip(d / 0.3, 0, 1) + 0.045, aretes=(np.stack([0 * s[4:-4], s[4:-4] * L], 1),),
                 relief=lambda x, z, d, k: 0.030 * np.sin((z - np.abs(x) * 1.15) * 13.0) - 0.05 * lisse(cretes(np.stack([x * 0.2, 0 * x, z - np.abs(x) * 1.15], -1), 0.9, 2, graine), 0.80, 0.95), tranche=0.05)
    m.deforme(lambda v: v + np.stack([0 * v[:, 0], 0.30 * np.abs(v[:, 0]) ** 1.25 * 0.8, 0 * v[:, 0]], 1))
    t = F.tube(np.stack([0 * s, 0 * s - 0.02, -0.34 * L + s * 1.30 * L], 1), lambda u: 0.34 * (1 - 0.80 * u) * np.clip(u * 9 + 0.12, 0, 1), n=None if F.fin() else 4)
    f = lambda v: v + np.stack([0 * v[:, 0], creux * ((v[:, 2] + 0.34 * L) / L) ** 2, 0 * v[:, 0]], 1)
    return m.deforme(f), t.deforme(f)


def barbes(g, graine=0, clair=(0.70, 0.67, 0.60), sombre=(0.30, 0.27, 0.23), rayures=0.0):
    p = g.pos()
    v = g.bruit(p, 1.2, 4, 0.6, 0.2, graine)
    c = g.mel(sombre, clair, (v * 0.8 + g.att("occ") * 0.45 - 0.05).borne(0, 1))
    if rayures:
        c = g.mel(c, tuple(x * 0.35 for x in sombre), ((g.att("d") * 0.0 + g.bruit(p * (0.3, 0.3, 1.4), 1.8, 3, 0.5, 0, graine + 2)).lisse(0.50, 0.60)) * rayures)
    return dict(couleur=c, rug=0.62, sss=0.10, sss_rayon=0.06, voile=0.35, voile_teinte=clair)


@recette("ninth_hand", 184.0, **dict(VUE, el=14))
def ninth_hand(o):
    """Neuvième Écriture : légendaire. Huit plumes, les huit écritures de l'an un. La neuvième est une plume d'enfant, et elle écrit toujours."""
    hampe(o, haut=60.0, graine=28, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=OR)
    tons = (((0.66, 0.63, 0.57), (0.30, 0.27, 0.23), 0.0), ((0.215, 0.125, 0.066), (0.064, 0.034, 0.020), 0.5), ((0.120, 0.130, 0.160), (0.030, 0.034, 0.048), 0.0), ((0.50, 0.42, 0.30), (0.20, 0.145, 0.085), 0.7),
            ((0.090, 0.155, 0.170), (0.022, 0.044, 0.056), 0.0), ((0.60, 0.55, 0.47), (0.25, 0.20, 0.16), 0.8), ((0.300, 0.110, 0.055), (0.085, 0.028, 0.016), 0.0), ((0.36, 0.36, 0.38), (0.12, 0.12, 0.135), 0.4))
    for k, (cl, so, ra) in enumerate(tons):
        # un éventail en deux rangs : chaque plume se voit entière, de face comme de dos
        inc = -56.0 + 16.0 * k
        L = 27.5 - 0.0016 * inc ** 2 - 1.4 * (k % 2)
        pl, tu = plume_oie(L, 7.0, 2.6 if k % 2 else 3.6, graine=k, entailles=2 + k % 3)
        for n, m, mt in (("barbes", pl, (f"barbes{k}", barbes, dict(graine=k, clair=cl, sombre=so, rayures=ra))), ("tuyau", tu, ("tuyau_plume", M.ivoire, dict(graine=5, clair=(0.60, 0.52, 0.38), sombre=(0.30, 0.235, 0.15))))):
            m = m.tourne("z", 180 if inc < 0 else 0) if n == "barbes" and inc < 0 else m
            if n == "barbes" and inc < 0:
                m.v[:, 1] *= -1
                m.retourne()
            m = m.tourne("x", 7.0 if k % 2 else -9.0).bouge(0, 1.5 if k % 2 else -0.7, 9.0).tourne("y", inc).bouge(0, 0, 63.4)
            o.ajoute(f"{n}{k}", m, mt, vif=50)
    # l'encrier : une coupe d'or pâle à huit trous, trois lignes de marée
    o.ajoute("encrier", F.tour([(0, 58.0), (1.9, 58.0, "v"), (2.0, 59.6), (3.0, 60.8), (5.0, 62.2), (5.7, 64.2), (5.2, 66.0), (5.35, 66.5, "v"), (4.8, 66.7, "v"), (4.4, 65.6), (0, 65.2)], relief=lambda t, s, r, z: -0.10 * np.exp(-(((z - 63.0 - 0.28 * np.sin(3 * t)) % 1.05 - 0.5) / 0.13) ** 2) * (z > 61.8) * (z < 65.4) * (r > 4.4)), OR, vif=40)
    o.ajoute("encre", F.tour([(0, 65.55), (4.6, 65.5, "v"), (4.6, 65.2), (0, 65.0)]), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.06)), vif=60, flotte=True)
    for k in range(3):
        collier(o, 56.8 - 1.75 * k, 1.05 - 0.2 * k, 2.0 - 0.07 * k, 1.85 - 0.06 * k, 0.36, OR, f"maree{k}", k + 4)
    # la neuvième, petite, droite, qui flotte et qui éclaire
    pl, tu = plume_oie(15.0, 4.9, 1.2, graine=31, entailles=1)
    for n, m in (("neuvieme", pl), ("neuvieme_tuyau", tu)):
        o.ajoute(n, m.tourne("y", 7).bouge(-0.6, -6.6, 77.0), lum("neuvieme", AMBRE, 1.9) if n == "neuvieme" else lum("neuvieme_tuyau", AMBRE, 4.2), vif=50, flotte=True)
    q = F.courbe([(-1.3, -6.5, 71.6), (0.5, -6.6, 70.4), (-1.6, -6.0, 69.2), (0.8, -5.0, 68.4), (-0.6, -3.6, 67.6), (0.2, -2.0, 66.4)], 90)
    o.ajoute("trait", F.tube(q, lambda t: 0.26 * (1 - 0.7 * t)), lum("trait_vif", AMBRE, 3.0), vif=80, flotte=True)
    fin_baton(o, foyer=(0, -6.6, 84), lueur=AMBRE["couleur"], axe_flottant=dict(piece="neuvieme", avec=["neuvieme_tuyau"], centre=[0, -6.6, 84], axe=[0, 0, 1], genre="flotte"))
