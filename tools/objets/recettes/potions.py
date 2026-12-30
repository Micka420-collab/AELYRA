"""Fioles, remèdes, gardes et nécessaires de route.

L'emplacement de ceinture se lit à la silhouette : panse ronde pour une fiole, cône pour un remède, cage carrée pour une
garde. Le col, le bouchon et la marque pressée dans la sève disent ensuite laquelle. La couleur ne fait que confirmer.
"""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cretes, fbm, lisse
from .communs import (Paroi, TAU, anneau, bouchon, cachet_cire, cerclage, coiffe_toile, cordelette, etiquette, fiole, fiole_libre, main_levee, montant, pastille, verre_et_liquide)

AMBRE = dict(teinte=(1.0, 0.50, 0.035), absorbe=0.30, diffuse=0.030, trouble=0.7, lueur=0.085, vif=(1.0, 0.40, 0.02), fond=0.4)
SCEAU = ("sceau_seve", M.sceau, dict(graine=6))
FEUILLE = ("feuille_infusee", M.feuille, dict(clair=(0.30, 0.42, 0.06), sombre=(0.075, 0.15, 0.02)))


def feuille_nervurier(long=4.4, large=1.05, epais=0.05, creux=0.35):
    """Feuille de nervurier, dans le plan XY, la pointe vers +Y."""
    def f(u, w):
        x = (w - 0.5) * 2
        l = large * np.sin(np.pi * np.clip(u, 0, 1) ** 0.75) ** 0.8 * (1 + 0.10 * np.sin(u * 30) * np.abs(x))
        return np.stack([x * l, (u - 0.5) * long, 0.125 * long * np.sin(u * 2.6) + creux * np.abs(x) * l - 0.15 * np.sin(u * 14) * np.abs(x)], -1)
    return F.epaissit(F.nappe(f, 90 if F.fin() else 7, 40 if F.fin() else 5), epais)


@recette("heal_draught", 12.0, az=24, el=14)
def heal_draught(o):
    """Infusion de Sève : commune. Verre soufflé à la main, une feuille de nervurier infuse dedans."""
    ext = [(0, 0.42), (1.6, 0.18), (2.7, 0.0), (3.55, 0.35), (4.35, 1.9), (4.62, 3.7), (4.15, 5.55), (2.9, 7.05), (1.75, 7.95), (1.38, 8.7), (1.34, 9.5), (1.42, 9.85), (1.86, 10.05), (1.98, 10.35), (1.84, 10.66), (1.36, 10.72)]
    p = fiole(o, ext, 0.24, 6.3, AMBRE, graine=0)
    f = feuille_nervurier()
    f.tourne("x", 62).tourne("z", 68).tourne("y", 24).bouge(0.6, 0.5, 3.3)
    o.ajoute("feuille", f, FEUILLE, vif=80, flotte=True)
    o.ajoute("tige", F.tube(F.courbe([(0.35, 1.6, 1.55), (0.1, 2.1, 1.1), (-0.4, 2.3, 0.85)], 40), lambda t: 0.075 * (1 - 0.3 * t)), FEUILLE, flotte=True)
    bouchon(o, 9.35, 1.08, 1.42, 2.35, graine=2)
    cordelette(o, p, 8.85, 0.17, tours=3, graine=5, noeud=0.35)
    pastille(o, p, 4.15, -0.05, 1.30, "soin", SCEAU)


@recette("sap_balm", 11.0, az=24, el=20)
def sap_balm(o):
    """Baume des Nervures : peu commun. Panse basse, baume épais où une nervure est prise, coiffe de toile."""
    ext = [(0, 0.40), (2.0, 0.15), (3.4, 0.0), (4.4, 0.45), (5.15, 1.9), (5.25, 3.2), (4.75, 4.7), (3.7, 5.65), (2.95, 6.05), (2.62, 6.5), (2.62, 6.95), (2.95, 7.2), (3.15, 7.5), (3.0, 7.8), (2.5, 7.85)]
    p = fiole(o, ext, 0.27, 5.0, dict(teinte=(0.93, 0.80, 0.22), absorbe=0.20, diffuse=0.45, trouble=0.7, vif=(0.80, 0.62, 0.06), lueur=0.055, fond=0.2), graine=11, bulle=False)
    f = feuille_nervurier(5.4, 1.5, 0.05, 0.2)
    f.tourne("x", 90).tourne("z", 90).tourne("y", 8).bouge(2.4, 1.2, 2.9)
    o.ajoute("feuille", f, ("nervure_prise", M.feuille, dict(clair=(0.20, 0.36, 0.05), sombre=(0.045, 0.12, 0.015))), vif=80, flotte=True)
    coiffe_toile(o, "sap_balm", p, 6.75, 2.75, 7.95, (11.5, 11.5), ("coiffe_lin", M.toile, dict(graine=5, rayures=((0.075, 0.120, 0.030), 2.3, 0.10))), graine=4)
    cordelette(o, p, 6.75, 0.17, tours=2, graine=8, noeud=0.5, serre=2.0)
    cerclage(o, p, 1.15, 0.62, 0.13, graine=3, matiere=("cuivre", M.cuivre, dict(graine=3, oxy=0.45)))
    pastille(o, p, 3.45, -0.30, 1.30, "soin", SCEAU)


@recette("twin_draught", 13.0, az=8, el=13)
def twin_draught(o):
    """Fiole à deux goulots : rare. Une seule panse, deux cols qui se tournent le dos, deux bouchons reliés par un fil."""
    a = math.radians(33)
    cols, ouv = [], []
    for s in (-1, 1):
        d = np.array([0, s * math.sin(a), math.cos(a)])
        b = np.array([0, s * 1.55, 5.6])
        cols.append((b, d))
        ouv.append((b + d * 5.0, d, 1.5))

    def dist(p):
        r = Q.ellipse(p, (0, 0, 3.75), (4.3, 5.1, 3.75))
        for b, d in cols:
            c = Q.cone(p, b, b + d * 5.6, 1.5, 1.12)
            h = (p - b) @ d
            lev = Q.tore((p - (b + d * 4.75)) @ F.vers(d), (0, 0, 0), 1.12, 0.36)
            r = Q.union(r, Q.union(c, lev, 0.25), 0.9)
        return Q.inter(r, 0.25 - p[..., 2], 0.5)

    fiole_libre(o, dist, 0.25, 6.1, (-4.8, -6.6, 0.0), (4.8, 6.6, 11.2), dict(AMBRE, graine=21, teinte=(1.0, 0.42, 0.10), absorbe=0.28), graine=20, ouvertures=ouv)
    for k, (b, d) in enumerate(cols):
        R = F.vers(d)
        c = b + d * 4.7
        bois_ = F.tour([(0, 0), (0.72, 0, "v"), (0.80, 0.1, "v"), (1.02, 1.55, "v"), (0.92, 1.72, "v"), (0, 1.75)], section=lambda t: 1 + 0.018 * np.sin(t * 3 + k), relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 4, 30 + k))
        o.ajoute(f"bouchon{k}", bois_.matrice(R, c), ("liege", M.liege, dict(graine=30 + k)), vif=50)
        t = np.linspace(0, TAU, 80, endpoint=False)
        cer = np.stack([np.cos(t) * 1.42, np.sin(t) * 1.42, np.zeros_like(t)], 1) @ R.T + b + d * 2.6
        anneau(o, cer, 0.55, 0.20, ("cuivre_vert", M.cuivre, dict(graine=8 + k, oxy=0.85)), f"collier{k}", graine=k, haut=d)
    # le fil qui relie les deux bouchons, avec une perle de lumière au milieu
    p0, p1 = (b + d * 6.3 for b, d in cols)
    fil = F.courbe([p0 + [0.95, 0.1, -0.2], p0 + [0.9, 0.9, -0.55], [1.0, 0, 8.45], p1 + [0.9, -0.9, -0.55], p1 + [0.95, -0.1, -0.2]], 160)
    o.ajoute("fil", F.corde(fil, 0.13, poils=0.08, graine=3), ("ficelle", M.corde, {}))
    for k, (b, d) in enumerate(cols):
        t = np.linspace(0, TAU * 2, 90)
        R = F.vers(d)
        tour_ = np.stack([np.cos(t) * 1.06, np.sin(t) * 1.06, 0.95 + t * 0.045], 1) @ R.T + b + d * 4.7
        o.ajoute(f"lien{k}", F.corde(tour_, 0.12, poils=0.08, graine=5 + k), ("ficelle", M.corde, {}))
    o.ajoute("perle", F.boule(0.34, centre=(1.05, 0, 8.32)), ("perle_lueur", M.lumiere, dict(couleur=(1.0, 0.36, 0.03), coeur=(1.0, 0.62, 0.20), force=2.6)))
    ell = Paroi([(0, 0.0), (2.6, 0.55), (4.15, 2.6), (4.3, 3.75), (4.15, 4.9), (2.6, 6.95), (0, 7.5)])
    pastille(o, ell, 3.6, 0.0, 1.45, "soin", SCEAU)


@recette("ash_antidote", 12.5, az=24, el=13)
def ash_antidote(o):
    """Antidote des Cendres : peu commun. Cône de verre, la cendre repose au fond et l'eau s'éclaircit au-dessus."""
    ext = [(0, 0.35), (2.6, 0.12), (3.9, 0.0), (4.75, 0.35), (4.85, 0.95), (4.35, 2.2), (3.3, 4.6), (2.2, 7.0), (1.55, 8.4), (1.28, 9.2), (1.26, 9.9), (1.62, 10.1), (1.74, 10.4), (1.6, 10.7), (1.24, 10.74)]
    p = fiole(o, ext, 0.24, 6.4, dict(teinte=(0.56, 0.80, 0.40), absorbe=0.22, diffuse=0.10, trouble=0.9, vif=(0.55, 0.85, 0.35), lueur=0.02, fond=0.8), graine=31)
    r = lambda z: 4.55 - 0.44 * z
    cendre = F.tour([(0, 0.42), (3.9, 0.32), (4.42, 0.6), (4.30, 1.25), (3.6, 1.62), (1.6, 1.95), (0, 1.80)], relief=lambda t, s, q, z: 0.10 * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.6, 4, 3) * (z > 1.0))
    o.ajoute("cendre", cendre, ("cendre", C.poudre, dict(clair=(0.66, 0.63, 0.62), sombre=(0.24, 0.22, 0.225), graine=3, grain=0.09)), flotte=True)
    bouchon(o, 9.45, 1.0, 1.32, 2.0, graine=7)
    cerclage(o, p, 1.05, 0.70, 0.14, graine=5, angle=2.4, matiere=("cuivre", M.cuivre, dict(graine=5, oxy=0.45)))
    cordelette(o, p, 9.05, 0.15, tours=3, graine=14, noeud=-0.5, bouts=(1.9, 2.4))
    pastille(o, p, 3.75, 0.0, 1.22, "purge", ("sceau_cendre", M.sceau, dict(graine=9, clair=(0.78, 0.86, 0.60), sombre=(0.10, 0.15, 0.06))))


@recette("suture_powder", 12.0, az=24, el=14)
def suture_powder(o):
    """Poudre de Suture : commune. Cornet de papier ciré, cousu d'un gros point d'ambre, l'aiguille piquée dedans."""
    ext = [(0, 0.05), (3.2, 0.0), (4.35, 0.25), (4.5, 0.9), (3.7, 3.2), (2.55, 6.2), (1.45, 8.6), (0.95, 9.4), (0.88, 9.8), (1.35, 10.6), (1.95, 11.4), (1.8, 11.5), (1.1, 10.9), (0, 10.6)]

    def relief(t, s, r, z):
        q = np.stack([np.cos(t) * 2.2, np.sin(t) * 2.2, z * 0.35], -1)
        froisse = 0.16 * cretes(q, 1.3, 3, 4) * lisse(z, 0.4, 2.5) + 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.7, 3, 6)
        fronce = 0.16 * np.sin(t * 13 + 0.6 * np.sin(z)) * np.exp(-((z - 9.6) / 1.5) ** 2)
        bord = 0.12 * lisse((t - 1.05 + 0.13 * z) % TAU, 0.10, 0.0)
        return froisse + fronce + bord

    sec = lambda t: 1 + 0.03 * np.sin(2 * t + 0.4) + 0.02 * np.sin(5 * t)
    o.ajoute("cornet", F.tour(ext, section=sec, relief=relief), ("papier_cire", M.papier, dict(clair=(0.70, 0.52, 0.30), sombre=(0.36, 0.22, 0.10), graine=4)), vif=70)
    p = Paroi([(0, 0.05), (3.2, 0.0), (4.35, 0.25), (4.5, 0.9), (3.7, 3.2), (2.55, 6.2), (1.45, 8.6), (0.95, 9.4), (0.88, 9.8), (1.35, 10.6)], sec)
    cordelette(o, p, 9.55, 0.17, tours=3, graine=16, noeud=0.4, serre=1.1)
    # points de suture en croix, en fil d'ambre
    for k, z in enumerate((2.0, 3.25, 4.5, 5.75)):
        l = p.a_hauteur(z)
        for s in (-1, 1):
            w = 0.62 - 0.05 * k
            a = np.linspace(-1, 1, 24)
            r = p.rayon(z)
            c = p.point(0.02 + s * a * w / r, l + a * w * 0.72, 0.10 + 0.14 * (1 - a ** 2) + (0.06 if s > 0 else 0))
            o.ajoute(f"point{k}{s}", F.tube(c, 0.095), ("fil_ambre", M.sirop, dict(graine=5)))
    # aiguille courbe en os
    c = F.courbe([(3.5, 2.15, 2.6), (3.75, 1.9, 4.2), (3.2, 1.75, 5.9), (2.1, 1.75, 7.2)], 90)
    o.ajoute("aiguille", F.tube(c, lambda t: 0.13 * np.minimum(1, 0.10 + 2.2 * (1 - t)) + 0.05 * np.exp(-((t - 0.07) / 0.05) ** 2), aplati=0.8), ("os", M.ivoire, dict(graine=2)))
    fil = F.courbe([(3.5, 2.15, 2.75), (3.7, 2.9, 1.9), (3.4, 3.3, 0.9), (4.3, 2.6, 0.12), (4.9, 1.6, 0.10), (5.1, 0.7, 0.10)], 120)
    o.ajoute("fil_libre", F.tube(fil, 0.06), ("fil_ambre", M.sirop, dict(graine=5)))


@recette("thaw_drops", 12.5, az=24, el=13)
def thaw_drops(o):
    """Gouttes de Dégel : peu commun. Une braise de garde brûle au fond du cône, le col reste pris dans le givre."""
    ext = [(0, 0.35), (2.4, 0.12), (3.55, 0.0), (4.35, 0.35), (4.45, 0.9), (4.0, 2.2), (3.0, 4.6), (2.05, 6.7), (1.5, 7.9), (1.3, 8.6), (1.3, 9.2), (1.6, 9.4), (1.7, 9.7), (1.55, 9.95), (1.2, 10.0)]
    p = fiole(o, ext, 0.24, 5.6, dict(teinte=(0.62, 0.88, 0.97), absorbe=0.15, diffuse=0.05, trouble=0.8, vif=(0.4, 0.75, 1.0), lueur=0.02, fond=0.0), graine=41)
    m = Q.volume(lambda q: Q.ellipse(q, (0.1, 0, 1.25), (1.75, 1.6, 1.05)) + 0.28 * cretes(q, 1.1, 3, 5), (-2.4, -2.3, 0.0), (2.6, 2.3, 2.7), pas=0.06)
    o.ajoute("braise", m, ("braise", braise_mat, dict(graine=3)), flotte=True, vif=60)
    # poire de cuir et tube compte-gouttes
    o.ajoute("tube", F.tube(F.courbe([(0, 0, 9.0), (0.1, 0, 6.0), (0.15, 0, 3.0)], 60), lambda t: 0.30 - 0.14 * lisse(t, 0.82, 1.0)), ("verre_tube", M.verre, dict(graine=7, onde=0.4, sale=0.2)), clair=True)
    poire = F.tour([(0, 9.3), (1.0, 9.3, "v"), (1.08, 9.5), (1.12, 10.0), (0.80, 10.35), (0.86, 10.8), (1.12, 11.4), (1.08, 12.1), (0.66, 12.6), (0, 12.72)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 3, 2) - 0.03 * np.exp(-((np.cos(t * 2) - 1) / 0.02) ** 2))
    o.ajoute("poire", poire, ("cuir_poire", M.cuir, dict(graine=4, clair=(0.26, 0.105, 0.040))), vif=60)
    cordelette(o, Paroi([(1.12, 9.8), (0.80, 10.35), (0.86, 10.8), (1.12, 11.4)]), 10.4, 0.13, tours=2, graine=3, noeud=0.3, bouts=(1.2, 1.5))
    cerclage(o, p, 1.0, 0.70, 0.14, graine=6, angle=2.4, matiere=("cuivre", M.cuivre, dict(graine=6, oxy=0.45)))
    givre(o, p, 6.4, 9.6, graine=4)
    pastille(o, p, 3.5, 0.0, 1.15, "purge", SCEAU)


def braise_mat(g, graine=0, force=4.5, clair=(1.0, 0.13, 0.006), coeur=(1.0, 0.36, 0.05)):
    """Charbon ardent : croûte noire, fentes qui rougeoient."""
    p = g.pos()
    q = p + g.bruit3(p, 0.6, 3, graine) * 0.35
    f = g.cellules(q, 0.75, "DISTANCE_TO_EDGE").lisse(0.11, 0.0)
    f = (f + g.bruit(p, 0.5, 4, 0.6, 0.5, graine).lisse(0.56, 0.74) * 0.6).min(1.0) * g.bruit(p, 1.1, 2, 0.5, 0, graine + 2).lisse(0.30, 0.55)
    c = g.mel((0.018, 0.014, 0.013), (0.12, 0.10, 0.095), g.bruit(p, 0.16, 4, 0.65, 0, graine + 4).lisse(0.50, 0.72))
    return dict(couleur=c, rug=0.86, relief=f * -0.05, lueur=g.mel(clair, coeur, f.lisse(0.6, 1.0)), force=f * force)


def givre(o, paroi, z0, z1, graine=0, nom="givre", dens=620):
    """Aiguilles de givre serrées contre la paroi. En jeu, elles passent dans la texture."""
    if not F.fin():
        return
    g = np.random.default_rng(graine)
    r = []
    for _ in range(dens):
        z = z0 + (z1 - z0) * g.beta(2.2, 1.4)
        a = g.uniform(0, TAU)
        l = paroi.a_hauteur(z)
        c, n = paroi.point(a, l, 0.01), paroi.normale(a, l)
        d = n + g.normal(0, 0.55, 3)
        d /= np.linalg.norm(d)
        h = g.uniform(0.06, 0.24) * (0.4 + 0.9 * (z - z0) / (z1 - z0))
        r.append(F.tube(np.stack([c, c + d * h * 0.6, c + d * h]), lambda t: 0.045 * (1 - 0.96 * t), n=5))
    o.ajoute(nom, F.reunit(r), ("givre", givre_mat, {}), clair=True, vif=20)


def givre_mat(g):
    p = g.pos()
    return dict(couleur=(0.86, 0.94, 1.0), rug=0.28 + g.bruit(p, 0.2, 2, 0.5, 0, 1) * 0.2, trans=0.35, ior=1.31, sss=0.4, sss_rayon=0.12, sss_teinte=(0.6, 0.85, 1.0), lueur=(0.55, 0.80, 1.0), force=0.06)


# ---- la famille des gardes ------------------------------------------------------------------------------------
def garde(o, liquide, marque, graine, verre=None, sceau=None, plein=6.5):
    """Flacon carré tenu par quatre montants de cuivre : le même pour les six, seul le contenu change."""
    ext = [(0, 0.55), (2.5, 0.50), (2.95, 0.62), (3.05, 1.1), (3.05, 5.9), (2.9, 6.6), (2.0, 7.35), (1.32, 7.8), (1.18, 8.4), (1.2, 8.8), (1.55, 9.0), (1.62, 9.3), (1.5, 9.55), (1.12, 9.6)]
    sec, mel = F.carre(5.5), lambda z: lisse(z, 7.7, 6.3)
    v, l, _ = verre_et_liquide(ext, 0.27, plein, 1.5)
    if not F.fin():
        with F.niveau("sculpture", F._etat["taille"]):
            pp, c = F.profil(ext)
        c = c.copy()
        c[-1] = True
        v = (np.concatenate([pp, [[0.9, 9.58]]]), np.concatenate([c, [True]]))
    o.ajoute("verre", F.tour(v, section=sec, melange=mel), ("verre_garde", M.verre, {**dict(teinte=(0.945, 0.975, 0.965), graine=graine, onde=1.6, sale=0.8), **(verre or {})}), clair=True, vif=60)
    o.ajoute("liquide", F.tour(l, section=sec, melange=mel), ("liquide_garde", M.liquide, {**dict(absorbe=0.25, diffuse=0.06, trouble=0.7, graine=graine, zmin=0.8, zmax=plein, fond=0.3), **liquide}), clair=True, flotte=True, vif=60)

    def coin(z, dehors):
        r = float(np.interp(z, [0, 0.6, 1.1, 5.9, 6.6, 7.35, 7.8, 8.4], [2.95, 2.95, 3.05, 3.05, 2.9, 2.0, 1.32, 1.18]))
        k = 1 + (float(sec(np.array([math.pi / 4]))[0]) - 1) * float(mel(np.array([z]))[0])
        return r * k + dehors

    cu = ("cuivre_cage", M.cuivre, dict(graine=graine % 5, oxy=0.5))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        u = np.array([math.cos(a), math.sin(a), 0])
        pts = [u * coin(0.3, 0.30) + [0, 0, 0.0], u * coin(1.2, 0.10) + [0, 0, 1.2], u * coin(3.6, 0.14) + [0, 0, 3.6], u * coin(5.9, 0.10) + [0, 0, 5.9], u * coin(6.9, 0.13) + [0, 0, 6.95], u * coin(7.6, 0.13) + [0, 0, 7.65], u * coin(8.1, 0.10) + [0, 0, 8.15]]
        c = F.courbe(pts, 90)
        m = F.tube(c, lambda t: 0.27 * (1 - 0.30 * t) * (1 + 0.45 * np.exp(-(t / 0.05) ** 2)), section=lambda t: 1 + 0.18 * np.exp(-((((t) + math.pi) % TAU - math.pi) / 0.30) ** 2), aplati=0.62, haut=u)
        o.ajoute(f"montant{k}", m, cu, vif=50)
    with F.niveau("sculpture", F._etat["taille"]):
        t = np.linspace(0, TAU, 200, endpoint=False)
    q = np.stack([(3.05 * sec(t) + 0.16) * np.cos(t), (3.05 * sec(t) + 0.16) * np.sin(t), np.full_like(t, 1.75) + 0.05 * np.sin(2 * t)], 1)
    anneau(o, q, 0.62, 0.16, cu, "cercle", graine=graine)
    t = np.linspace(0, TAU, 90, endpoint=False)
    anneau(o, np.stack([1.36 * np.cos(t), 1.36 * np.sin(t), np.full_like(t, 8.12)], 1), 0.42, 0.18, cu, "collier", graine=graine + 1)
    bouchon(o, 8.55, 0.92, 1.22, 1.75, graine=graine)

    class Face:  # paroi plane devant, pour presser la marque
        p = np.array([[3.05, 1.0], [3.05, 6.0]])
    face = Paroi([(3.05, 1.0), (3.05, 6.0)], lambda a: 1 / np.maximum(np.cos(a), 0.5))
    pastille(o, face, 4.05, 0.0, 1.62, marque, sceau or SCEAU)


def _sceau(clair, sombre, graine=6):
    return (f"sceau_{graine}", M.sceau, dict(graine=graine, clair=clair, sombre=sombre))


@recette("ward_sap", 11.0, az=30, el=16)
def ward_sap(o):
    """Garde-Sève : résine verte et ambre, une feuille prise dedans."""
    garde(o, dict(teinte=(0.62, 0.86, 0.16), absorbe=0.24, diffuse=0.10, vif=(0.55, 0.80, 0.08), lueur=0.04), "sap", 51, sceau=_sceau((0.66, 0.80, 0.20), (0.09, 0.15, 0.015), 51))
    f = feuille_nervurier(4.6, 1.3, 0.05, 0.25)
    f.tourne("x", 84).tourne("z", 60).bouge(-0.4, 0.9, 3.6)
    o.ajoute("feuille", f, FEUILLE, vif=80, flotte=True)


@recette("ward_stone", 11.0, az=30, el=16)
def ward_stone(o):
    """Garde-Strate : le sable s'est déposé en couches, et la deuxième est brisée."""
    garde(o, dict(teinte=(0.96, 0.93, 0.84), absorbe=0.05, diffuse=0.05, trouble=0.8, vif=(0.98, 0.90, 0.72), lueur=0.10), "stone", 52, sceau=_sceau((0.74, 0.70, 0.62), (0.16, 0.14, 0.12), 52))
    sec = F.carre(5.5)
    zs = [0.86, 1.75, 2.35, 3.15, 3.75, 4.35]
    tons = [((0.36, 0.31, 0.27), (0.17, 0.14, 0.12)), ((0.86, 0.70, 0.46), (0.55, 0.40, 0.22)), ((0.62, 0.34, 0.18), (0.32, 0.15, 0.075)), ((0.92, 0.84, 0.70), (0.62, 0.54, 0.42)), ((0.52, 0.49, 0.46), (0.27, 0.25, 0.24))]
    for k, (z0, z1) in enumerate(zip(zs[:-1], zs[1:])):
        def onde(p, z, i):
            return z + 0.16 * np.sin(p[:, 0] * 0.9 + i * 1.7) + 0.12 * np.sin(p[:, 1] * 1.1 + i)
        r = 2.80 if k else 2.62
        m = F.tour([(0, 0), (r, 0, "v"), (r, 1, "v"), (0, 1)], section=sec, n=None if F.fin() else 12)
        s = m.v[:, 2].copy()
        m.v[:, 2] = np.where(s < 0.5, onde(m.v, z0, k) if k else z0, onde(m.v, z1, k + 1)) if not F.fin() else (1 - s) * (onde(m.v, z0, k) if k else z0) + s * onde(m.v, z1, k + 1)
        if F.fin() and k == len(tons) - 1:
            m.v[:, 2] += 0.08 * fbm(m.v, 0.6, 3, 3) * (s > 0.98)
        o.ajoute(f"couche{k}", m, (f"sable{k}", C.poudre, dict(clair=tons[k][0], sombre=tons[k][1], graine=k, grain=0.10)), vif=70, flotte=True)


@recette("ward_frost", 11.0, az=30, el=16)
def ward_frost(o):
    """Garde-Givre : des aiguilles de givre poussent depuis les parois."""
    garde(o, dict(teinte=(0.66, 0.90, 0.98), absorbe=0.17, diffuse=0.10, vif=(0.45, 0.80, 1.0), lueur=0.05), "frost", 53, sceau=_sceau((0.80, 0.92, 0.98), (0.14, 0.28, 0.38), 53))
    g = np.random.default_rng(5)
    r = []
    for k in range(34 if F.fin() else 12):
        s, a = g.integers(0, 4), g.uniform(-2.3, 2.3)
        z = g.uniform(1.1, 5.6)
        b = np.array([2.62, a, z]) @ F.rotation("z", 90 * int(s)).T
        d = np.array([-1, g.uniform(-0.5, 0.5), g.uniform(-0.2, 0.9)]) @ F.rotation("z", 90 * int(s)).T
        d /= np.linalg.norm(d)
        l = g.uniform(0.9, 2.6)
        r.append(F.tube(np.stack([b, b + d * l * 0.7, b + d * l]), lambda t, l=l: 0.15 * (l / 2) * np.minimum(1, (1 - t) * 1.6 + 0.02), n=6, section=None))
    o.ajoute("aiguilles", F.reunit(r), ("givre", givre_mat, {}), clair=True, vif=20, flotte=True)
    if F.fin():
        givre(o, Paroi([(3.32, 5.4), (3.2, 6.6), (2.2, 7.4), (1.42, 7.8), (1.25, 8.4)]), 5.6, 8.0, graine=7, dens=420)


@recette("ward_fire", 11.0, az=30, el=16)
def ward_fire(o):
    """Garde-Braise : la cendre rougeoie encore au fond."""
    garde(o, dict(teinte=(0.95, 0.30, 0.10), absorbe=0.22, diffuse=0.05, vif=(1.0, 0.16, 0.01), lueur=0.07, fond=0.8), "fire", 54, sceau=_sceau((0.95, 0.30, 0.085), (0.20, 0.020, 0.006), 54))
    r = lambda q: np.minimum.reduce([Q.ellipse(q, (0.9, 0.7, 1.4), (1.35, 1.2, 0.85)), Q.ellipse(q, (-1.0, 0.9, 1.3), (1.2, 1.1, 0.75)), Q.ellipse(q, (0.1, -1.1, 1.35), (1.5, 1.05, 0.8)), Q.ellipse(q, (0.0, 0.1, 2.0), (1.0, 0.9, 0.75))]) + 0.24 * cretes(q, 0.9, 3, 5)
    o.ajoute("braises", Q.volume(r, (-2.6, -2.6, 0.5), (2.6, 2.6, 3.1), pas=0.06), ("braise", braise_mat, dict(graine=3)), vif=60, flotte=True)


@recette("ward_storm", 11.0, az=30, el=16)
def ward_storm(o):
    """Garde-Foudre : un fil d'éclair captif, qui ne touche jamais le verre."""
    garde(o, dict(teinte=(0.36, 0.44, 0.92), absorbe=0.22, diffuse=0.06, vif=(0.30, 0.42, 1.0), lueur=0.06), "storm", 55, sceau=_sceau((0.60, 0.70, 0.98), (0.055, 0.065, 0.22), 55))
    g = np.random.default_rng(12)

    def zig(a, b, n, amp):
        p = np.linspace(a, b, n)
        p[1:-1] += g.normal(0, amp, (n - 2, 3))
        return p
    tronc = zig((0.3, 1.9, 6.0), (0.2, -1.7, 1.2), 11, 0.34)
    r = [F.tube(tronc, lambda t: 0.075 - 0.03 * t, n=6 if F.fin() else 3)]
    for i, d in ((3, (0.8, 1.3, -1.6)), (6, (-0.6, -1.5, 0.3)), (8, (0.7, 0.9, -1.2))):
        r.append(F.tube(zig(tronc[i], tronc[i] + d, 6, 0.18), lambda t: 0.045 - 0.03 * t, n=5 if F.fin() else 3))
    o.ajoute("eclair", F.reunit(r), ("eclair", M.lumiere, dict(couleur=(0.16, 0.30, 1.0), coeur=(0.50, 0.68, 1.0), force=5.0)), vif=60, flotte=True)


@recette("ward_echo", 11.0, az=30, el=16)
def ward_echo(o):
    """Garde-Écho : l'image du flacon flotte dedans, décalée d'un doigt."""
    garde(o, dict(teinte=(0.86, 0.72, 0.99), absorbe=0.16, diffuse=0.22, trouble=0.9, vif=(0.74, 0.52, 1.0), lueur=0.16), "echo", 56, sceau=_sceau((0.86, 0.80, 0.90), (0.20, 0.15, 0.25), 56))
    for k, (r, c, inc, ep) in enumerate(((1.55, (0.1, 0.55, 3.6), 24, 0.20), (1.55, (-0.7, -0.35, 4.1), 24, 0.11))):
        t = np.linspace(0, TAU, 120, endpoint=False)
        q = np.stack([np.zeros_like(t), r * np.cos(t), r * np.sin(t)], 1) @ F.rotation("z", inc).T + c
        anneau(o, q, ep * 2.0, ep, ("bronze_anneau", M.bronze, dict(graine=k)) if not k else ("reflet", M.verre, dict(teinte=(0.92, 0.86, 0.98), onde=0.3, sale=0.0, graine=3)), f"anneau{k}", graine=k, haut=(1, 0, 0))


@recette("clean_water", 11.5, az=24, el=14)
def clean_water(o):
    """Eau de source : commune. Une bouteille toute simple dans un filet de corde."""
    ext = [(0, 0.45), (2.0, 0.2), (3.1, 0.0), (3.9, 0.5), (4.1, 1.7), (4.05, 4.2), (3.7, 5.8), (2.7, 7.0), (1.7, 7.7), (1.35, 8.4), (1.33, 9.3), (1.75, 9.55), (1.85, 9.85), (1.7, 10.1), (1.3, 10.15)]
    p = fiole(o, ext, 0.24, 6.2, dict(teinte=(0.78, 0.94, 0.97), absorbe=0.10, diffuse=0.012, trouble=0.4, fond=0.0), graine=61)
    bouchon(o, 8.9, 1.02, 1.36, 1.9, graine=61)
    n, l0, l1 = 7, p.a_hauteur(0.15), p.a_hauteur(7.6)
    for s in (-1, 1):
        for k in range(n):
            t = np.linspace(0, 1, 90)
            a = TAU * k / n + s * t * TAU / n * 1.5 + 0.2
            o.ajoute(f"maille{s}{k}", F.corde(p.point(a, l0 + t * (l1 - l0), 0.09 + (0.05 if s > 0 else 0.0)), 0.095, poils=0.05, graine=k + 10 * s + 20), ("ficelle", M.corde, {}))
    cordelette(o, p, 7.75, 0.17, tours=2, graine=9, noeud=0.4)
    cordelette(o, p, 0.62, 0.15, tours=1, graine=10, noeud=2.6, bouts=(0, 0))


# ---- les fioles rares ---------------------------------------------------------------------------------------------
CU_VERT = ("cuivre_vert", M.cuivre, dict(graine=8, oxy=0.85))


def col_libre(o, b, d, r, nom="", graine=0, enfonce=0.35, haut=1.75):
    """Bouchon de liège dans un col de n'importe quelle direction : `b` est le centre de l'ouverture."""
    R = F.vers(d)
    m = F.tour([(0, 0), (r * 0.80, 0, "v"), (r * 0.88, 0.1, "v"), (r * 1.10, haut - 0.17, "v"), (r * 1.0, haut, "v"), (0, haut + 0.03)], section=lambda t: 1 + 0.018 * np.sin(t * 3 + graine), relief=lambda t, s, q, z: 0.03 * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.5, 4, 30 + graine) - 0.09 * r * lisse(cretes(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.4, 4, graine), 0.52, 0.8))
    o.ajoute("bouchon" + nom, m.matrice(R, np.asarray(b, float) - np.asarray(d, float) * enfonce), ("liege", M.liege, dict(graine=30 + graine)), vif=50)


def bague(o, c, d, r, larg, epais, matiere, nom, graine=0):
    t = np.linspace(0, TAU, 80, endpoint=False)
    anneau(o, np.stack([np.cos(t) * r, np.sin(t) * r, np.zeros_like(t)], 1) @ F.vers(d).T + np.asarray(c, float), larg, epais, matiere, nom, graine=graine, haut=d)


@recette("spring_tide", 13.5, az=6, el=13)
def spring_tide(o):
    """Élixir de Grande Marée : rare. Le col se couche comme une vague, et le liquide monte toujours de ce côté."""
    c = F.courbe([(0, 0.2, 5.2), (0, 0.5, 7.4), (0, 2.1, 9.7), (0, 4.4, 10.5), (0, 6.2, 9.6), (0, 6.9, 8.6)], 26)
    t = np.linspace(0, 1, 26)
    r = 2.5 * (1 - t) ** 1.5 + 0.98
    d = (c[-1] - c[-3]) / np.linalg.norm(c[-1] - c[-3])

    def dist(p):
        q = Q.ellipse(p, (0, 0, 3.7), (4.2, 4.55, 3.7))
        q = Q.union(q, Q.chaine(p, c, r), 0.9)
        q = Q.union(q, Q.tore((p - (c[-1] - d * 0.3)) @ F.vers(d), (0, 0, 0), 1.0, 0.36), 0.2)
        return Q.inter(q, 0.25 - p[..., 2], 0.5)

    def pente(p):
        y = p[..., 1]
        return (p[..., 2] - (5.0 + 0.62 * y + 0.055 * y * np.abs(y) + 0.10 * np.sin(y * 2.2) + 0.05 * np.sin(p[..., 0] * 3 + y))) * 0.8

    fiole_libre(o, dist, 0.25, 9.0, (-4.7, -5.0, 0.0), (4.7, 8.5, 12.4), dict(teinte=(0.10, 0.78, 0.68), absorbe=0.30, diffuse=0.08, vif=(0.05, 0.75, 0.62), lueur=0.07, fond=0.7), graine=70, ouvertures=[(c[-1] + d * 0.05, d, 1.35)], incline=pente)
    col_libre(o, c[-1], d, 1.0, graine=2, haut=1.55)
    # une crête d'écume suit la surface
    g = np.random.default_rng(4)
    b = []
    for _ in range(170 if F.fin() else 0):
        y = g.uniform(-3.6, 5.0)
        z = 5.0 + 0.62 * y + 0.055 * y * abs(y) + 0.10 * math.sin(y * 2.2)
        x = g.uniform(-3.4, 3.4)
        if dist(np.array([[x, y, z]]))[0] < -0.42:
            b.append(F.boule(float(g.uniform(0.05, 0.17)), centre=(x, y, z + g.uniform(-0.04, 0.12)), densite=0.35))
    o.ajoute("ecume", F.reunit(b) if b else None, ("ecume", M.verre, dict(teinte=(0.86, 0.98, 0.95), onde=0, sale=0)), clair=True, flotte=True)
    # la ferrure : une vague de cuivre verdi qui porte le col
    f = F.courbe([(0.0, -3.9, 0.12), (0.0, -4.95, 2.6), (0.0, -4.45, 5.6), (0.0, -2.55, 7.6), (0.0, -0.75, 9.3), (0.0, 1.35, 11.35), (0.0, 4.3, 12.0), (0.0, 6.0, 11.35), (0.0, 6.2, 10.6), (0.0, 5.6, 10.55)], 160)
    o.ajoute("ferrure", F.tube(f, lambda t: 0.34 * (1 - 0.55 * t ** 2), section=lambda a: 1 + 0.18 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.3) ** 2), aplati=1.5, haut=(1, 0, 0)), CU_VERT, vif=50)
    bague(o, c[15], c[16] - c[14], r[15] + 0.10, 0.60, 0.20, CU_VERT, "bague1", 3)
    bague(o, c[7], c[8] - c[6], r[7] + 0.12, 0.55, 0.20, CU_VERT, "bague2", 4)
    pied(o, 3.15, CU_VERT)
    ell = Paroi([(0, 0.0), (2.6, 0.5), (4.05, 2.6), (4.2, 3.7), (4.05, 4.8), (2.6, 6.8), (0, 7.4)])
    pastille(o, ell, 3.45, 0.0, 1.45, "elan", _sceau((0.52, 0.90, 0.78), (0.03, 0.16, 0.14), 70))


def pied(o, r, matiere, z=0.18, graine=5):
    """Pied annulaire de cuivre, jamais fermé."""
    t = np.linspace(math.radians(24), TAU - math.radians(8), 120)
    c = np.stack([r * np.cos(t + 2.4), r * np.sin(t + 2.4), np.full_like(t, z)], 1)
    m = F.tube(c, lambda x: 0.26 * (0.55 + 0.45 * np.minimum(1, np.minimum(x, 1 - x) * 14)), aplati=1.25)
    o.ajoute("pied", m, matiere, vif=50)


@recette("live_current", 14.0, az=8, el=13)
def live_current(o):
    """Élixir de Courant vif : rare. Le col fait un nœud, le liquide y tourne sans s'arrêter."""
    c = F.courbe([(0, 0.0, 5.6), (0.15, 0.1, 7.2), (0.75, 1.5, 8.6), (0.65, 2.55, 10.1), (0.0, 1.3, 11.5), (-0.75, -0.9, 11.1), (-0.85, -2.1, 9.6), (-0.35, -1.0, 8.3), (0.55, 0.35, 9.6), (0.35, 0.35, 11.6), (0.1, 0.15, 13.2)], 70)
    t = np.linspace(0, 1, 70)
    r = 0.62 + 1.7 * np.clip(1 - t / 0.13, 0, 1) ** 1.6
    d = np.array([0, 0, 1.0])

    def dist(p):
        q = Q.ellipse(p, (0, 0, 3.55), (4.05, 4.3, 3.55))
        q = Q.union(q, Q.chaine(p, c[:16], r[:16]), 0.8)
        q = np.minimum(q, Q.chaine(p, c[15:], r[15:]))
        q = Q.union(q, Q.tore(p, c[-1] - d * 0.25, 0.70, 0.30), 0.12)
        return Q.inter(q, 0.25 - p[..., 2], 0.5)

    fiole_libre(o, dist, 0.17, 12.4, (-4.5, -4.7, 0.0), (4.5, 4.7, 13.7), dict(teinte=(0.30, 0.66, 1.0), absorbe=0.20, diffuse=0.045, trouble=1.0, vif=(0.20, 0.55, 1.0), lueur=0.09, taille=1.1, fond=0.3, col=(7.4, 13.0)), graine=71, ouvertures=[(c[-1], d, 1.1)], pas=0.07)
    col_libre(o, c[-1] + [0, 0, 0.1], d, 0.72, graine=3, haut=1.3, enfonce=0.3)
    # trois graines des courants tournent dans la panse
    for k in range(3):
        a = k * TAU / 3 + 0.5
        s = np.linspace(0, 1.5, 40)
        q = np.stack([2.1 * np.cos(a + s) * (1 - 0.15 * s), 2.1 * np.sin(a + s) * (1 - 0.15 * s), 2.2 + 1.2 * k * 0.55 + 0.7 * s], 1)
        o.ajoute(f"trainee{k}", F.tube(q, lambda t: 0.10 * np.sin(np.pi * np.clip(t, 0.01, 1)) ** 0.7 + 0.004, n=6 if F.fin() else 3), ("courant", M.lumiere, dict(couleur=(0.10, 0.46, 1.0), coeur=(0.50, 0.82, 1.0), force=3.4)), flotte=True, vif=80)
    bague(o, c[13], c[14] - c[12], 0.98, 0.5, 0.18, CU_VERT, "bague1", 3)
    bague(o, c[-6], d, 0.86, 0.45, 0.16, CU_VERT, "bague2", 4)
    f = F.courbe([(0.2, -3.5, 0.1), (0.2, -4.75, 2.6), (0.1, -4.0, 5.5), (0.2, -1.9, 7.1), (0.1, -1.05, 7.55)], 120)
    o.ajoute("ferrure", F.tube(f, lambda t: 0.30 * (1 - 0.45 * t ** 2), section=lambda a: 1 + 0.18 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.3) ** 2), aplati=1.5, haut=(1, 0, 0)), CU_VERT, vif=50)
    pied(o, 3.0, CU_VERT)
    ell = Paroi([(0, 0.0), (2.5, 0.5), (3.9, 2.4), (4.05, 3.55), (3.9, 4.7), (2.5, 6.6), (0, 7.1)])
    pastille(o, ell, 3.35, 0.0, 1.42, "elan", _sceau((0.66, 0.84, 0.98), (0.05, 0.12, 0.24), 71))


def plaque(p, angle, z, larg, haut_, dessous, dessus, bombe=0.16):
    """Plaque de mue couchée sur la paroi `p` : bord haut à `dessous`, bec bas à `dessus`, anneaux de croissance décalés."""
    l0 = p.a_hauteur(z)

    def f(u, v):
        s = 2 * v - 1
        y = (0.5 - u) * haut_
        w = larg / 2 * np.clip(1 - np.abs(np.clip((u - 0.45) / 0.56, -0.62, 1)) ** 3.2, 0.015, 1) ** 0.55
        x = s * w
        h = dessous + (dessus - dessous) * u + bombe * (1 - np.abs(s) ** 2.2) * np.sin(np.pi * np.clip(u * 0.9 + 0.08, 0, 1)) ** 0.6
        if F.fin():
            r = np.hypot(x * 1.05, (y - 0.12 * haut_) * 1.1)
            h = h + 0.022 * np.sin(r * 11.0 + 0.7 * fbm(np.stack([x, y, x * 0 + angle], -1), 1.2, 2, 3)) * lisse(r, 0.15, 0.5) + 0.05 * np.exp(-(x / 0.10) ** 2) * lisse(u, 0.15, 0.5)
        ray = np.interp(l0 + y, p.l, p.p[:, 0])
        return p.point(angle + x / np.maximum(ray, 1.2), l0 + y, h)
    m = F.nappe(f, 46 if F.fin() else 5, 36 if F.fin() else 4)
    if ((m.normales()[:, :2] * m.v[:, :2]).sum(1)).mean() < 0:
        m.retourne()
    return F.epaissit(m, 0.15)


def corne(g, clair=(0.245, 0.205, 0.085), sombre=(0.026, 0.027, 0.018), graine=0, vert=0.0):
    """Écaille de mue : translucide au bord, flammée au milieu."""
    p = g.pos()
    v = g.bruit(p * (1, 1, 0.6), 1.3, 4, 0.6, 1.4, graine)
    f = g.bruit(p, 0.35, 4, 0.6, 0.6, graine + 2)
    c = g.mel(sombre, clair, (v * 0.8 + f * 0.25).lisse(0.42, 0.68))
    if vert:
        c = g.mel(c, (0.085, 0.140, 0.075), g.bruit(p, 1.8, 3, 0.5, 0, graine + 5).lisse(0.45, 0.65) * vert)
    c = g.mel(c, tuple(min(1, x * 1.6 + 0.05) for x in clair), M.usure(g, p, graine, 0.58, 0.18) * 0.8)
    k = M.crasse(g, p, graine, 0.46, 0.5)
    c = g.mel(c, tuple(x * 0.3 for x in sombre), k * 0.85)
    return dict(couleur=c, rug=0.26 + k * 0.4, relief=(f - 0.5) * 0.02, sss=0.35, sss_rayon=0.12, sss_teinte=(1.0, 0.5, 0.2), vernis=0.7, vernis_rug=0.12)


@recette("shell_brew", 12.5, az=16, el=14)
def shell_brew(o):
    """Élixir de Carapace : rare. La panse est gainée de plaques de mue qui se recouvrent."""
    ext = [(0, 0.45), (1.8, 0.2), (2.8, 0.05), (3.7, 0.5), (4.25, 2.0), (4.35, 3.7), (3.95, 5.4), (2.9, 6.8), (1.85, 7.65), (1.45, 8.4), (1.42, 9.2), (1.8, 9.45), (1.92, 9.75), (1.78, 10.05), (1.34, 10.1)]
    p = fiole(o, ext, 0.25, 6.6, dict(teinte=(0.92, 0.70, 0.26), absorbe=0.24, diffuse=0.10, vif=(0.95, 0.60, 0.12), lueur=0.06), graine=72)
    k = 0
    for rang, (z, n, l, h) in enumerate(((1.55, 8, 3.55, 3.1), (3.35, 9, 3.45, 3.1), (5.25, 8, 3.40, 3.0))):
        for i in range(n):
            a = TAU * (i + 0.5 * (rang % 2)) / n
            if rang == 2 and abs((a + math.pi) % TAU - math.pi) < 0.9:
                continue  # la fenêtre par où l'on voit le liquide
            o.ajoute(f"plaque{k}", plaque(p, a, z, l, h, 0.08, 0.56 + 0.04 * (i % 2)), ("mue", corne, dict(graine=1, vert=0.75)), vif=60)
            k += 1
    bouchon(o, 8.85, 1.08, 1.42, 1.9, graine=72)
    q = Paroi(ext, main_levee(72))
    cerclage(o, q, 8.05, 0.85, 0.20, graine=6, matiere=CU_VERT)
    pied(o, 3.2, CU_VERT, z=0.16)
    cordelette(o, q, 9.0, 0.13, tours=2, graine=19, noeud=-0.4, bouts=(1.4, 1.8))
    pastille(o, q, 5.55, 0.0, 1.30, "garde", _sceau((0.96, 0.62, 0.18), (0.22, 0.080, 0.012), 72))


@recette("titan_tear", 13.0, az=14, el=10)
def titan_tear(o):
    """Larme d'Oréa : épique. Une goutte de sève pétrifiée, tenue par un anneau d'ivoire rompu, une nervure de lumière dedans."""
    t = np.linspace(0, math.pi, 60)
    r = 3.65 * np.sin(t) * np.sin(t / 2) ** 1.15 * 1.18
    z = 5.6 + 4.9 * np.cos(t)
    pro = np.stack([r, z], 1)[::-1]
    pro[0, 0] = pro[-1, 0] = 0
    pan = lambda a: 1 + 0.02 * np.sin(2 * a + 0.5) + 0.012 * np.sin(5 * a)
    rel = lambda a, s, q, h: 0.10 * fbm(np.stack([q * np.cos(a), q * np.sin(a), h * 0.6], -1), 2.4, 3, 8)
    o.ajoute("larme", F.tour([(float(a), float(b)) for a, b in pro[::3]], section=pan, relief=rel), ("larme", larme_mat, dict(graine=4)), clair=True, vif=70)
    # la nervure : un tronc de lumière et ses rameaux, qui s'arrêtent avant le bord
    g = np.random.default_rng(6)
    tr = F.courbe([(0.0, 0.1, 1.5), (0.15, -0.25, 3.2), (-0.05, 0.2, 5.2), (0.1, -0.05, 7.4), (0.0, 0.05, 8.9)], 80)
    ram = [F.tube(tr, lambda x: 0.105 * (1 - 0.75 * x), n=8 if F.fin() else 3)]
    for i, (k, s, l) in enumerate(((12, 1, 1.7), (22, -1, 2.2), (33, 1, 2.1), (43, -1, 1.7), (54, 1, 1.0))):
        a = 0.5 * math.sin(i * 2.1)
        e = tr[k] + np.array([l * math.sin(a), s * l * math.cos(a), l * 0.95])
        ram.append(F.tube(F.courbe([tr[k], (tr[k] + e) / 2 + [0, 0, -0.18 * l], e], 30), lambda x: 0.065 * (1 - 0.85 * x), n=6 if F.fin() else 3))
    o.ajoute("nervure", F.reunit(ram), ("nervure_lumiere", M.lumiere, dict(couleur=(1.0, 0.36, 0.02), coeur=(1.0, 0.66, 0.20), force=3.6)), vif=80, flotte=True)
    # l'anneau d'ivoire, rompu en haut à droite, et ses trois griffes
    iv = ("ivoire", M.ivoire, dict(graine=3, lignes=0.6))
    a = np.linspace(math.radians(78), math.radians(78 + 316), 220)
    c = np.stack([np.zeros_like(a), 5.0 * np.cos(a), 5.35 + 5.0 * np.sin(a)], 1)
    o.ajoute("anneau", F.tube(c, lambda x: 0.52 * (0.45 + 0.55 * np.sin(np.pi * np.clip(x, 0.03, 0.97)) ** 0.5), section=F.carre(3.2), aplati=0.8, haut=(1, 0, 0)), iv, vif=50)
    for k, ang in enumerate((-90, 178, 20)):
        b = math.radians(ang)
        u = np.array([0, math.cos(b), math.sin(b)])
        q0 = np.array([0, 0, 5.35]) + u * 4.75
        rr = float(np.interp((np.array([0, 0, 5.35]) + u * 3.4)[2], z[::-1], r[::-1]))
        q1 = np.array([0.0, u[1] * (rr + 0.05), q0[2] * 0.35 + 0.65 * (5.35 + u[2] * 3.5)]) if k else np.array([0, 0, 0.85])
        c = F.courbe([q0, (q0 + q1) / 2 + np.array([0.35, 0, 0]), q1], 40)
        o.ajoute(f"griffe{k}", F.tube(c, lambda x: 0.34 * (1 - 0.6 * x)), iv, vif=60)
    for k, ang in enumerate((-52, 128, 232)):  # trois lignes de marée en cuivre poli, incrustées
        b = math.radians(ang)
        cc = np.array([0, 5.0 * math.cos(b), 5.35 + 5.0 * math.sin(b)])
        bague(o, cc, np.array([0, -math.sin(b), math.cos(b)]), 0.56, 0.42, 0.14, ("cuivre_poli", M.cuivre, dict(graine=2, oxy=0.25, use=1.0, rug=0.30)), f"maree{k}", k)
    lien = F.courbe([(0.0, 0.75, 10.45), (0.1, 0.2, 11.6), (0, -0.55, 12.5), (-0.1, -1.0, 11.6), (0.0, -0.75, 10.5)], 90)
    o.ajoute("lien", F.corde(lien, 0.15, poils=0.05, graine=8), ("corde_indigo", M.corde, dict(clair=(0.080, 0.105, 0.190), sombre=(0.022, 0.028, 0.060))))


def larme_mat(g, graine=0):
    """Sève pétrifiée : claire au bord, profonde au centre, avec des nuées prises dans la masse."""
    p = g.pos()
    v = g.bruit(p, 1.8, 5, 0.6, 1.8, graine)
    x = dict(teinte=(1.0, 0.50, 0.02), absorbe=v.lisse(0.36, 0.70) * 0.26 + 0.16, diffuse=v.lisse(0.52, 0.72) * 0.05 + 0.006, diffuse_teinte=(1.0, 0.70, 0.34), lueur=((1.0, 0.40, 0.025), v.lisse(0.42, 0.70) * 0.12 + 0.035))
    ge = g.bruit(p, 0.7, 5, 0.6, 0.4, graine + 3).lisse(0.60, 0.72)
    return dict(couleur=(1.0, 0.985, 0.96), rug=ge * 0.20 + 0.03, ior=1.50, relief=(g.bruit(p, 0.9, 3, 0.55, 0.3, graine + 1) - 0.5) * 0.05, volume=x, verre=True)


@recette("sela_dose", 14.0, az=34, el=30)
def sela_dose(o):
    """La Dose de Séla : épique. Trois fioles sœurs dans un écrin de cuivre. L'une est toujours vide."""
    cu = ("cuivre_ecrin", M.cuivre, dict(graine=12, oxy=0.35, martele=0.5, use=0.9))
    L, W, H = 13.0, 4.7, 2.3
    boite_ = lambda p, l, w: Q.pave(p, (0, 0, H / 2), (w, l, H), 0.7)
    creux = lambda p: Q.pave(p, (0, 0, H / 2 + 0.45), (W - 0.55, L - 0.55, H), 0.55)
    o.ajoute("ecrin", Q.volume(lambda p: Q.moins(boite_(p, L, W), creux(p), 0.05), (-W / 2 - 0.2, -L / 2 - 0.2, -0.2), (W / 2 + 0.2, L / 2 + 0.2, H + 0.2), pas=0.07), cu, vif=40)
    # garniture de feutre indigo, creusée de trois nids
    nids = [(-0.1, y) for y in (-3.95, 0.0, 3.95)]
    def feutre(p):
        d = Q.pave(p, (0, 0, 1.05), (W - 0.6, L - 0.6, 1.5), 0.3)
        for x, y in nids:
            d = Q.moins(d, Q.ellipse(p, (x, y, 2.35), (1.85, 1.85, 1.55)), 0.25)
        return d
    o.ajoute("feutre", Q.volume(feutre, (-W / 2, -L / 2, 0.1), (W / 2, L / 2, 2.2), pas=0.08, relief=lambda p: 0.03 * fbm(p, 0.4, 3, 2)), ("feutre_indigo", M.toile, dict(clair=(0.075, 0.095, 0.165), sombre=(0.020, 0.026, 0.055), maille=0.05, voile=0.9, graine=4)), vif=60)
    for k, (x, y) in enumerate(nids):
        ext = [(0, 0.95), (0.9, 0.90), (1.5, 1.35), (1.78, 2.4), (1.62, 3.5), (1.05, 4.45), (0.66, 5.0), (0.58, 5.5), (0.80, 5.68), (0.86, 5.88), (0.78, 6.05), (0.56, 6.08)]
        sec = main_levee(80 + k)
        plein = 3.75 if k != 2 else 1.22
        v, l, _ = verre_et_liquide(ext, 0.15, plein, 1.4)
        if not F.fin():
            with F.niveau("sculpture", F._etat["taille"]):
                pp, c = F.profil(ext)
            c = c.copy(); c[-1] = True
            v = (np.concatenate([pp, [[0.45, 6.06]]]), np.concatenate([c, [True]]))
        o.ajoute(f"verre{k}", F.tour(v, section=sec).bouge(x, y, 0), ("verre_sela", M.verre, dict(graine=80, onde=0.8, sale=0.4)), clair=True, vif=60)
        if k != 2:
            o.ajoute(f"liquide{k}", F.tour(l, section=sec).bouge(x, y, 0), ("dose", M.liquide, dict(teinte=(1.0, 0.44, 0.16), absorbe=0.42, diffuse=0.09, trouble=0.8, graine=81, zmin=1, zmax=3.7, fond=0.3, vif=(1.0, 0.40, 0.09), lueur=0.38, taille=0.9)), clair=True, flotte=True, vif=60)
        col_libre(o, (x, y, 6.02), np.array([0, 0, 1.0]), 0.62, nom=str(k), graine=k, haut=0.95, enfonce=0.28)
        pr = Paroi([(a + 0.0, b) for a, b in ext], sec)
        t = np.linspace(0, TAU * 2, 90)
        q = np.stack([np.cos(t) * 0.72 + x, np.sin(t) * 0.72 + y, 4.98 + t * 0.028], 1)
        ruban = ("fil_ivoire", M.corde, dict(clair=(0.72, 0.64, 0.50), sombre=(0.40, 0.32, 0.22)))
        o.ajoute(f"ruban{k}", F.corde(q, 0.10, poils=0.04, graine=k), ruban)
    # l'emblème d'ivoire : l'anneau rompu sur le devant de l'écrin
    face = Paroi([(W / 2, 0.1), (W / 2, 2.2)], lambda a: 1 / np.maximum(np.cos(a), 0.5))
    pastille(o, face, 1.12, 0.0, 0.92, "embleme", ("ivoire_marque", M.ivoire, dict(graine=5, lignes=0.2)), coule=False)
    for s in (-1, 1):
        for y in (2.6, 4.9):
            o.ajoute(f"clou{s}{y}", F.boule((0.10, 0.17, 0.17), centre=(W / 2 + 0.01, s * y, 1.12)), ("ivoire_marque", M.ivoire, dict(graine=5, lignes=0.2)))


@recette("mute_water", 12.5, az=24, el=13)
def mute_water(o):
    """Eau muette : peu commun. Un cône gainé de feutre, une clochette sans battant : rien ici ne sonne."""
    ext = [(0, 0.35), (2.5, 0.12), (3.75, 0.0), (4.55, 0.35), (4.65, 0.95), (4.15, 2.2), (3.15, 4.6), (2.1, 7.0), (1.5, 8.4), (1.26, 9.2), (1.24, 9.8), (1.58, 10.0), (1.70, 10.3), (1.55, 10.6), (1.2, 10.64)]
    p = fiole(o, ext, 0.24, 7.0, dict(teinte=(0.60, 0.66, 0.78), absorbe=0.20, diffuse=0.015, trouble=0.0, fond=0.0), graine=91, bulle=False)
    # la gaine de feutre, échancrée devant
    def f(u, v):
        a = v * TAU
        haut_ = 5.6 + 0.8 * np.cos(a - 0.05 + math.pi) - 1.9 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.55) ** 2) + 0.10 * np.sin(a * 5)
        z = 0.75 + u * (haut_ - 0.75)
        l = np.interp(z, zz, ll)
        return p.point(a, l, 0.17 + (0.05 * fbm(np.stack([np.cos(a) * 3, np.sin(a) * 3, z], -1), 1.0, 3, 4) if F.fin() else 0))
    zz = np.linspace(0.5, 9.0, 120)
    ll = np.array([p.a_hauteur(h) for h in zz])
    m = F.epaissit(F.nappe(f, 60 if F.fin() else 4, 260 if F.fin() else 14, ferme_v=True).retourne(), 0.26)
    o.ajoute("feutre", m, ("feutre_gris", M.toile, dict(clair=(0.27, 0.25, 0.30), sombre=(0.105, 0.095, 0.125), maille=0.045, voile=0.9, graine=6)), vif=80)
    if F.fin():  # surfil cousu au bord
        pts = []
        for i in range(46):
            a = TAU * i / 46
            e = [np.squeeze(f(np.array(u_), np.array(((a + da) % TAU) / TAU))) for u_, da in ((0.95, 0.0), (1.0, 0.03), (0.95, 0.06))]
            n_ = np.array([math.cos(a), math.sin(a), 0.3])
            o.ajoute(f"surfil{i}", F.tube(np.array([e[0] + n_ * 0.15, e[1] + n_ * 0.10 + [0, 0, 0.07], e[2] - n_ * 0.12]), 0.055, n=6), ("ficelle", M.corde, {}))
    bouchon(o, 9.35, 1.0, 1.30, 1.8, graine=93)
    cerclage(o, p, 1.0, 0.66, 0.34, graine=8, angle=2.4, matiere=("cuivre", M.cuivre, dict(graine=8, oxy=0.45)))
    cordelette(o, p, 8.9, 0.15, tours=3, graine=21, noeud=-0.75, bouts=(1.7, 0.0))
    # la clochette : on voit qu'il n'y a pas de battant
    cl = F.tour([(0.52, 0.0), (0.80, 0.02, "v"), (0.86, 0.10, "v"), (0.70, 0.45), (0.56, 0.95), (0.42, 1.30), (0.16, 1.46), (0, 1.48, "v"), (0, 1.36), (0.34, 1.20), (0.48, 0.85), (0.60, 0.40), (0.72, 0.06)])
    q = p.point(0.62, p.a_hauteur(6.6), 0.75)
    cl.tourne("y", -16).bouge(*(q - [0, 0, 0.75]))
    o.ajoute("clochette", cl, ("bronze", M.bronze, dict(graine=3, oxy=0.5)), vif=50)
    nu = p.point(-0.55, p.a_hauteur(8.9), 0.35)
    o.ajoute("fil_cloche", F.corde(F.courbe([p.point(0.1, p.a_hauteur(8.75), 0.30), p.point(0.45, p.a_hauteur(8.2), 0.35), q + [0, 0, 0.72]], 60), 0.10, poils=0.05, graine=4), ("ficelle", M.corde, {}))
    pastille(o, p, 3.3, 0.0, 1.15, "purge", _sceau((0.80, 0.78, 0.86), (0.15, 0.13, 0.20), 91))


# ---- la route : des instruments ------------------------------------------------------------------------------------
@recette("lamp_drops", 11.5, az=20, el=12, carte=0.09)
def lamp_drops(o):
    """Gouttes-lampes : peu commun. Une ampoule qu'on porte à la main, trois points de lumière s'y balancent."""
    ext = [(0, 0.0), (0.35, 0.05), (1.5, 0.45), (2.9, 1.7), (3.55, 3.4), (3.3, 5.1), (2.3, 6.5), (1.55, 7.1), (1.45, 7.7), (1.4, 7.75)]
    v, l, _ = verre_et_liquide(ext, 0.17, 1e9, 1.2)
    if not F.fin():
        v = ext
    o.ajoute("verre", F.tour(v, section=main_levee(100, 0.7)), ("verre_lampe", M.verre, dict(teinte=(0.97, 0.985, 0.96), graine=100, onde=0.9, sale=0.45)), clair=True, vif=60)
    p = Paroi(ext, main_levee(100, 0.7))
    for k, (x, y, z, r) in enumerate(((0.5, -1.15, 3.1, 0.52), (-0.3, 0.95, 4.0, 0.44), (0.55, 0.25, 2.1, 0.60))):
        c = F.courbe([(0.12 * x, 0.12 * y, 7.4), (0.5 * x, 0.5 * y, 5.8), (x, y, z + r)], 40)
        o.ajoute(f"fil{k}", F.tube(c, 0.035, n=6 if F.fin() else 3), ("fil_cuivre", M.cuivre, dict(oxy=0.1)), flotte=True)
        g = F.tour([(0, -r), (r * 0.62, -r * 0.78), (r * 0.80, -r * 0.18), (r * 0.52, r * 0.55), (0.06, r * 1.35), (0, r * 1.4)])
        o.ajoute(f"goutte{k}", g.bouge(x, y, z - 0.1), ("goutte_lampe", M.lumiere, dict(couleur=(0.10, 0.80, 0.42), coeur=(0.50, 1.0, 0.62), force=2.2)), flotte=True)
    cu = ("cuivre", M.cuivre, dict(graine=8, oxy=0.45))
    capot = F.tour([(1.30, 7.0), (1.72, 7.02, "v"), (1.80, 7.3), (1.62, 7.9), (1.20, 8.35), (0.55, 8.6), (0.42, 8.9), (0.42, 9.2, "v"), (0, 9.22)], relief=lambda t, s, r, z: 0.045 * np.cos(t * 12) * lisse(z, 7.3, 7.7) * lisse(z, 8.6, 8.2) + 0.015 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 3, 3))
    o.ajoute("capot", capot, cu, vif=50)
    a = np.linspace(math.radians(-62), math.radians(242), 120)
    c = np.stack([np.zeros_like(a), 1.05 * np.cos(a), 10.0 + 1.05 * np.sin(a)], 1)
    o.ajoute("anse", F.tube(c, lambda t: 0.17 * (0.7 + 0.3 * np.sin(np.pi * t))), cu, vif=60)
    cordelette(o, Paroi([(0.9, 7.6), (0.42, 8.9), (0.42, 9.2)]), 8.95, 0.11, tours=3, graine=4, noeud=0.5, bouts=(1.4, 1.9))
    pastille(o, p, 1.75, 0.0, 1.05, "route", _sceau((0.72, 0.95, 0.80), (0.06, 0.20, 0.13), 100))


@recette("way_back", 13.0, az=26, el=12, carte=0.12)
def way_back(o):
    """Sable du retour : peu commun. Un sablier dont le sable remonte."""
    haut_ = 11.2
    bo = ("bois_sablier", M.bois, dict(graine=5, cerne=0.22, huile=0.4))
    pl = lambda z, s: F.tour([(0, 0), (3.3, 0, "v"), (3.65, 0.22), (3.65, 0.62), (3.25, 0.95, "v"), (2.7, 1.0), (0, 1.0)], section=lambda a: 1 + 0.012 * np.sin(3 * a + s), relief=lambda t, q, r, h: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t) * 0.2, h], -1), 0.5, 3, 4)).taille((1, 1, s)).bouge(0, 0, z)
    o.ajoute("socle", pl(0.0, 1), bo, vif=45)
    o.ajoute("chapeau", pl(haut_, -1), bo, vif=45)
    v = [(0, 0.95), (1.7, 0.98), (2.45, 1.45), (2.65, 2.6), (2.15, 4.0), (0.95, 5.05), (0.42, 5.6), (0.95, 6.15), (2.15, 7.2), (2.65, 8.6), (2.45, 9.75), (1.7, 10.22), (0, 10.25)]
    o.ajoute("verre", F.tour(v, section=main_levee(110, 0.6)), ("verre_sablier", M.verre, dict(graine=110, onde=0.8, sale=0.6, teinte=(0.975, 0.99, 0.98))), clair=True, vif=60)
    sab = ("sable_ambre", C.poudre, dict(clair=(1.0, 0.62, 0.20), sombre=(0.62, 0.27, 0.050), graine=4, grain=0.085))
    # le sable est tassé en haut, contre le plafond, et forme un cône vers le bas
    o.ajoute("sable_haut", F.tour([(0, 6.55), (0.5, 7.0), (1.7, 7.75), (2.42, 8.1), (2.55, 8.6), (2.36, 9.62), (1.65, 10.08), (0, 10.1)], relief=lambda t, s, r, z: 0.06 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 4, 3) * (z < 8.1)), sab, flotte=True)
    o.ajoute("sable_bas", F.tour([(0, 1.12), (1.7, 1.12), (2.32, 1.5), (2.45, 1.95), (1.4, 2.35), (0, 2.75)], relief=lambda t, s, r, z: 0.06 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 4, 5) * (z > 1.95)), sab, flotte=True)
    o.ajoute("filet", F.tube(F.courbe([(0, 0, 2.6), (0.03, 0.02, 4.6), (0, 0, 5.6), (-0.02, 0.0, 6.7)], 80), lambda t: 0.13 - 0.05 * np.sin(np.pi * t) + 0.10 * lisse(t, 0.85, 1.0), n=8 if F.fin() else 4), ("sable_vif", M.lumiere, dict(couleur=(1.0, 0.34, 0.03), coeur=(1.0, 0.58, 0.16), force=1.6)), flotte=True)
    if F.fin():
        g = np.random.default_rng(8)
        gr = [F.boule(float(g.uniform(0.03, 0.06)), centre=(g.normal(0, 0.28) * (1 - abs(z - 5.6) / 3.4 * 0.2) * (0.35 + 0.35 * abs(z - 5.6)), g.normal(0, 0.28) * (0.35 + 0.35 * abs(z - 5.6)), z), densite=0.25) for z in g.uniform(2.6, 7.2, 90)]
        o.ajoute("grains", F.reunit(gr), sab, flotte=True)
    cu = ("cuivre", M.cuivre, dict(graine=8, oxy=0.45))
    for k in range(3):
        a = k * TAU / 3 + 0.95
        u = np.array([math.cos(a), math.sin(a), 0])
        o.ajoute(f"montant{k}", montant([u * 3.05 + [0, 0, 0.8], u * 3.30 + [0, 0, 3.4], u * 3.12 + [0, 0, 5.7], u * 3.30 + [0, 0, 7.9], u * 3.05 + [0, 0, haut_ - 0.8]], 0.62, 0.55), bo, vif=50)
        for z in (1.35, haut_ - 1.35):
            c = np.array([math.cos(a), math.sin(a), 0]) * 3.13 + [0, 0, z]
            t = np.linspace(0, TAU * 3, 90)
            q = np.stack([c[0] + 0.36 * np.cos(t), c[1] + 0.36 * np.sin(t), c[2] + (t / TAU - 1.5) * 0.17], 1)
            o.ajoute(f"lien{k}{z}", F.corde(q, 0.09, poils=0.06, graine=k), ("ficelle", M.corde, {}))
    t = np.linspace(0, TAU, 80, endpoint=False)
    anneau(o, np.stack([0.62 * np.cos(t), 0.62 * np.sin(t), np.full_like(t, 5.6)], 1), 0.55, 0.16, cu, "col", graine=2)
    pastille(o, Paroi([(2.6, 6.4), (2.62, 8.6), (2.5, 9.8)]), 8.35, 0.0, 0.98, "route", SCEAU)


@recette("finder_ink", 11.0, az=24, el=20)
def finder_ink(o):
    """Encre de piste : rare. Un encrier trapu, taillé à pans, une aiguille de cuivre flotte au-dessus."""
    ext = [(0, 0.35), (2.6, 0.12), (3.9, 0.0), (4.65, 0.45), (4.75, 1.4), (4.4, 2.9), (3.2, 3.9), (1.9, 4.35), (1.55, 4.75), (1.55, 5.2), (1.95, 5.4), (2.0, 5.7), (1.85, 5.9), (1.45, 5.92)]
    sec, mel = F.poly(6, 0.05, 0.0), lambda z: lisse(z, 4.3, 3.3)
    p = fiole(o, ext, 0.30, 3.75, dict(teinte=(0.20, 0.32, 0.62), absorbe=0.62, diffuse=0.02, trouble=0.8, vif=(0.25, 0.60, 1.0), lueur=0.10, fond=0.5, taille=0.8), graine=120, section=sec, melange=mel, verre=dict(teinte=(0.93, 0.965, 0.985), onde=0.3, sale=0.4))
    cu = CU_VERT
    t = np.linspace(0, TAU, 90, endpoint=False)
    anneau(o, np.stack([1.72 * np.cos(t), 1.72 * np.sin(t), np.full_like(t, 4.9)], 1), 0.5, 0.18, cu, "collier", graine=2)
    # l'arceau et son pivot
    a = np.linspace(math.radians(-14), math.radians(194), 160)
    c = np.stack([np.zeros_like(a), 2.3 * np.cos(a), 5.35 + 2.75 * np.sin(a)], 1)
    o.ajoute("arceau", F.tube(c, lambda x: 0.19 * (0.75 + 0.25 * np.sin(np.pi * x)), section=lambda q: 1 + 0.15 * np.exp(-(((q + math.pi) % TAU - math.pi) / 0.3) ** 2), haut=(1, 0, 0), aplati=1.5), cu, vif=50)
    o.ajoute("pivot", F.tour([(0, 7.0), (0.05, 7.05), (0.13, 7.35), (0.18, 7.85), (0.30, 8.0), (0.30, 8.2), (0, 8.25)]), cu, vif=60)
    # l'aiguille : une pointe pleine, une queue fendue
    s = np.linspace(-1, 1, 60)
    def ai(u, v):
        x = (u - 0.5) * 2
        w = np.where(x > 0, 0.46 * (1 - x) ** 0.8 + 0.01, 0.46 * (1 + 0.15 * x) * (1 - np.clip(-x - 0.55, 0, 1) * 0.6)) * np.minimum(1, (np.abs(x) + 0.35))
        y = (2 * v - 1) * w
        return np.stack([x * 2.9, y, 0.10 * (1 - np.abs(2 * v - 1)) + 0.0 * x], -1)
    m = F.epaissit(F.nappe(ai, 70 if F.fin() else 7, 21 if F.fin() else 3), 0.10)
    m.tourne("x", 52).tourne("y", -9).tourne("z", 62).bouge(0.35, 0, 6.85)
    o.ajoute("aiguille", m, ("cuivre_poli", M.cuivre, dict(graine=2, oxy=0.15, use=1.0, rug=0.26)), vif=40, flotte=True)
    o.ajoute("pointe", F.boule(0.17, centre=tuple(np.array([2.72, 0, 0.05]) @ F.rotation("y", -9).T @ F.rotation("z", 62).T + [0.35, 0, 6.85])), ("pointe_lueur", M.lumiere, dict(couleur=(0.08, 0.46, 1.0), coeur=(0.5, 0.82, 1.0), force=3.5)), flotte=True)
    pastille(o, Paroi([(4.70, 0.45), (4.75, 1.4), (4.4, 2.9)], lambda q: 0.868 / np.maximum(np.cos((q % (math.pi / 3)) - math.pi / 6), 0.8)), 1.85, math.pi / 6 - 0.02, 1.12, "route", _sceau((0.55, 0.74, 0.95), (0.03, 0.07, 0.18), 120))
