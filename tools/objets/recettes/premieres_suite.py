"""Reliques des premières victoires, suite : L'Ancre rouillée, le Haut-Fourneau, le Couloir des veilles, le Pont qui crie, le Phare et le Couloir d'en face."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .communs import TAU
from .forge import AMBRE, BRAISE, CORDE, CU, CU_V, NACRE, cabochon, lum
from .premieres import VUE, anneau_premier, fumee, suie


ROUGE = dict(couleur=(0.90, 0.014, 0.0), coeur=(1.0, 0.085, 0.002))


# ---- croûtes brisées qui tiennent sans toucher ---------------------------------------------------------------------------
def morceaux(m):
    """Numéro du morceau de chaque sommet, et le nombre de morceaux."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = np.concatenate([np.asarray(m.t).reshape(-1, 3), np.asarray(m.q)[:, :3].reshape(-1, 3), np.asarray(m.q)[:, [0, 2, 3]].reshape(-1, 3)]) if len(m.q) else np.asarray(m.t).reshape(-1, 3)
    n = len(m.v)
    a = coo_matrix((np.ones(2 * len(f)), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(n, n))
    k, l = connected_components(a, directed=False)
    return l, k


def ecarte(m, f):
    """Déplace chaque morceau d'un seul tenant : `f(centre)` rend son déplacement. Le même morceau bouge pareil à tous les niveaux."""
    l, k = morceaux(m)
    n = np.bincount(l, minlength=k)
    c = np.stack([np.bincount(l, m.v[:, i], k) / np.maximum(n, 1) for i in range(3)], 1)
    b = (np.array([m.v[l == i].min(0) for i in range(k)]) + np.array([m.v[l == i].max(0) for i in range(k)])) / 2 if k < 200 else c
    d = np.stack([f(q) for q in b])
    m.v += d[l]
    return m


def croute(o, nom, corps, bas, haut, matiere, taille=2.4, fente=0.12, creux=0.20, epais=0.42, graine=0, loin=None, pas=0.085, flotte=True):
    """Coque brisée autour d'un cœur : des plaques séparées par des fentes. L'attribut « chaud » monte sur la face tournée vers le cœur."""
    def f(p):
        d = corps(p)
        d1, d2, _ = cellules(p + 0.35 * np.stack([fbm(p, 1.6, 2, graine + i) for i in range(3)], -1), taille, graine + 5)
        return np.maximum(np.maximum(d - creux - epais, creux - d), (fente - (d2 - d1)) * taille * 0.55)

    def rl(p):
        return 0.045 * fbm(p, 0.8, 4, graine) - 0.08 * lisse(cretes(p, 1.1, 3, graine + 1), 0.72, 0.94)
    m = Q.volume(f, bas, haut, pas=pas, relief=rl)
    m.att["chaud"] = lisse(corps(m.v), creux + epais * 0.75, creux)
    if loin:
        ecarte(m, loin)
    o.ajoute(nom, m, matiere, vif=42, flotte=flotte)


def rouille_chaude(g, graine=0, force=1.0, clair=(0.27, 0.085, 0.026), sombre=(0.060, 0.022, 0.012), noir=(0.020, 0.013, 0.012)):
    """Croûte de rouille : écailles brunes et orange dehors, rouge de four dedans."""
    p = g.pos()
    c = M.patine(g, p, clair, sombre, graine, (1.8, 0.5, 0.14), 1.25)
    c = g.mel(c, noir, M.crasse(g, p, graine, 0.42, 0.45) * 0.85)
    c = g.mel(c, (0.42, 0.170, 0.060), M.usure(g, p, graine, 0.62, 0.2) * 0.7)
    e = g.att("chaud") * (0.55 + 0.45 * g.bruit(p, 0.7, 3, 0.55, 0, graine + 7).lisse(0.35, 0.65))
    return dict(couleur=g.mel(c, (0.05, 0.004, 0.0), e.lisse(0.2, 0.8)), rug=0.82, metal=0.15, relief=(g.bruit(p, 0.20, 5, 0.68, 0.2, graine + 3) - 0.5) * 0.07,
                lueur=g.mel((0.9, 0.020, 0.0), (1.0, 0.13, 0.003), e.lisse(0.5, 1.0)), force=e.lisse(0.12, 0.9) * force)


# ---- L'Ancre rouillée ---------------------------------------------------------------------------------------------------
@recette("first_rusted_anchor", 21.0, **dict(VUE, pose=[("x", 25), ("z", -18)]))
def first_rusted_anchor(o):
    """Clou du premier souffle. Un clou rouge, chaud, qui bat une fois toutes les huit secondes. La rouille s'écarte quand il bat."""
    demi = lambda z: np.interp(z, [-9.8, -9.2, -6.5, 0.0, 4.6], [0.02, 0.34, 0.98, 1.62, 2.00])
    n = 6.0
    super_ = lambda p: (np.abs(p[..., 0]) ** n + np.abs(p[..., 1]) ** n + 1e-9) ** (1 / n)

    def corps(p):
        z = p[..., 2]
        t = np.maximum((super_(p) - demi(z)) * 0.96, np.maximum(-9.6 - z, z - 5.4))
        r = (np.abs(p[..., 0]) ** 3.2 + np.abs(p[..., 1]) ** 3.2 + 1e-9) ** (1 / 3.2)
        tete = np.maximum((r - np.interp(z, [4.2, 4.9, 6.2, 7.4, 8.1], [2.2, 3.75, 3.95, 2.75, 1.2])) * 0.80, np.maximum(4.4 - z, z - 7.9))
        return Q.union(t, tete, 0.35)
    o.ajoute("coeur", Q.volume(lambda p: corps(p) + 0.05, (-4.6, -4.6, -10.2), (4.6, 4.6, 8.6), pas=0.13), lum("coeur_rouge", ROUGE, 6.5), vif=60)

    def loin(c):
        a = np.array([c[0], c[1], 0.0])
        a /= max(np.linalg.norm(a), 1e-6)
        q = 0.5 + 0.5 * math.sin(c[0] * 3.1 + c[1] * 5.3 + c[2] * 2.2)
        return a * (0.10 + 0.62 * q ** 2 * lisse(np.array(c[2]), -9.0, -3.0)) + np.array([0, 0, 0.55 * q if c[2] > 6.6 else 0.0])
    croute(o, "rouille", corps, (-5.4, -5.4, -10.6), (5.4, 5.4, 9.4), ("rouille_chaude", rouille_chaude, dict(graine=3, force=1.35)), taille=2.9, fente=0.115, creux=0.14, epais=0.46, graine=8, loin=loin)
    # trois miettes qui montent avec la chaleur
    g, l = np.random.default_rng(6), []
    for k, (y, z, s) in enumerate(((-3.1, 0.6, 0.34), (3.0, -2.2, 0.28), (2.7, 1.9, 0.20), (-2.6, -4.4, 0.22), (-3.6, 3.0, 0.18))):
        l.append(F.eclat(s, k + 2, 9).bouge(g.uniform(-0.5, 0.9), y, z))
    m = F.reunit(l)
    m.att["chaud"] = np.full(len(m.v), 0.30)
    o.ajoute("miettes", m, ("rouille_chaude", rouille_chaude, dict(graine=3, force=1.35)), vif=30, flotte=True)
    anneau_premier(o, (0, 0, -0.6), 8.3, lum("goutte_braise", BRAISE, 7.0), ouvre=58, penche=(0, -14, 8),
                   autres=[dict(piece="rouille", avec=["miettes"], centre=[0.0, 0.0, 0.0], axe=[0.0, 0.0, 1.0], genre="bat", tour_s=8.0)])


# ---- Le Haut-Fourneau muet -----------------------------------------------------------------------------------------------
def cendre(g, graine=0):
    p = g.pos()
    c = M.patine(g, p, (0.34, 0.32, 0.305), (0.13, 0.122, 0.118), graine, (1.4, 0.4, 0.1), 1.2)
    e = g.cellules(p, 0.55, "F1").lisse(0.10, 0.04) * g.bruit(p, 1.4, 2, 0.5, 0, graine + 2).lisse(0.50, 0.60)
    return dict(couleur=c, rug=0.97, relief=(g.bruit(p, 0.12, 4, 0.7, 0, graine) - 0.5) * 0.09, lueur=(1.0, 0.10, 0.0), force=e * 0.9)


@recette("first_mute_furnace", 19.0, **dict(VUE, az=20, pose=[("x", 7)]))
def first_mute_furnace(o):
    """Braise de la dernière équipe. Une braise dans une cage de fonte. Elle rougit quand un compagnon approche."""
    FO = ("fonte_four", suie, dict(graine=8, vif=1.0))
    ray = lambda z: 4.55 * np.sqrt(np.clip(1 - (z / 6.1) ** 2, 0, 1)) * (1 - 0.020 * z)
    # sept montants : la cage est ouverte devant, là où l'équipe se chauffait
    z = np.linspace(-4.7, 5.0, 90)
    for k in range(7):
        a = math.radians(66 + 38 * k)
        c = np.stack([ray(z) * math.cos(a), ray(z) * math.sin(a), z], 1)
        o.ajoute(f"montant{k}", F.tube(c, lambda t: 0.36 + 0.05 * np.cos(t * TAU), haut=(math.cos(a), math.sin(a), 0), section=F.carre(4.5), aplati=0.72), FO, vif=46)
    l = []
    for k in range(7):
        a = math.radians(66 + 38 * k)
        for zz in (-2.1, 2.5):
            r = ray(np.array(zz)) + 0.62
            l.append(F.boule((0.24, 0.30, 0.30), densite=0.6).matrice(F.vers((0, 0, 1)), (0, 0, 0)).tourne("z", math.degrees(a)).bouge(r * math.cos(a), r * math.sin(a), zz))
    o.ajoute("rivets", F.reunit(l), CU_V, vif=50)
    # deux cercles rompus, leurs bouts roulés
    for k, zz in enumerate((-2.1, 2.5)):
        r = ray(np.array(zz)) + 0.34
        t = np.radians(np.linspace(52, 308, 150))
        c = np.stack([r * np.cos(t), r * np.sin(t), 0 * t + zz], 1)
        vr = np.linspace(0, 1, 26)[1:]
        for s_ in (0, 1):                                        # volute
            e = c[0] if s_ == 0 else c[-1]
            d = (c[0] - c[1]) if s_ == 0 else (c[-1] - c[-2])
            d = d / np.linalg.norm(d)
            nn = np.array([e[0], e[1], 0]) / r
            w = np.array([e + d * 0.95 * math.sin(4.4 * u) * (1 - 0.45 * u) + nn * 0.95 * (1 - math.cos(4.4 * u)) * (1 - 0.45 * u) for u in vr])
            c = np.concatenate([w[::-1], c]) if s_ == 0 else np.concatenate([c, w])
        o.ajoute(f"cercle{k}", F.tube(c, lambda t: 0.27 * np.clip(np.minimum(t, 1 - t) * 30, 0.55, 1), haut=(0, 0, 1), section=F.carre(4.0), aplati=1.35), FO, vif=46)
    # la cuve : une coupe à grille, son lit de cendre
    rl = lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.0, 4, 3)
    o.ajoute("cuve", F.tour([(0, -6.5), (1.7, -6.5, "v"), (1.9, -6.1), (1.45, -5.75), (2.3, -5.35), (3.35, -4.55), (3.72, -3.55), (3.95, -3.45, "v"), (3.95, -3.10, "v"), (3.42, -3.10, "v"), (3.05, -4.2), (0, -4.6)], relief=rl), FO, vif=46)
    m = F.nappe(lambda u, v: np.stack([3.25 * v * np.cos(u * TAU), 3.25 * v * np.sin(u * TAU), -3.55 + 0.85 * (1 - v ** 2) + 0.22 * fbm(np.stack([3.25 * v * np.cos(u * TAU), 3.25 * v * np.sin(u * TAU), 0 * u], -1), 1.1, 4, 2) * (v < 0.97)], -1), 120 if F.fin() else 10, 46 if F.fin() else 3, ferme_u=True)
    o.ajoute("cendre", m, ("cendre", cendre, dict(graine=2)), vif=80)
    # la coiffe : un gueulard en petit, et l'anneau pour la porter
    o.ajoute("coiffe", F.tour([(2.25, 4.55, "v"), (2.62, 4.60), (2.62, 5.00, "v"), (2.1, 5.35), (1.35, 6.0), (1.05, 6.9), (1.32, 7.15, "v"), (1.32, 7.5, "v"), (0.84, 7.5, "v"), (0.80, 6.3), (1.4, 5.0)], ferme=True, relief=rl), FO, vif=46)
    t = np.linspace(0, TAU, 160, endpoint=False)
    o.ajoute("anse", F.tube(np.stack([0.10 * np.sin(2 * t), 1.65 * np.cos(t), 8.35 + 1.55 * np.sin(t)], 1), 0.25, ferme=True), CU_V, vif=60)
    # la braise : un cœur, des écailles noires, trois étincelles
    corps = lambda p: Q.union(Q.ellipse(p, (0, 0, 0.1), (1.75, 1.95, 2.15)), Q.ellipse(p, (0.3, 0.7, 0.9), (1.2, 1.2, 1.2)), 0.6)
    o.ajoute("braise", Q.volume(lambda p: corps(p), (-2.8, -2.8, -2.8), (2.8, 2.8, 3.0), pas=0.10), lum("coeur_braise", BRAISE, 9.0), vif=70, flotte=True)
    croute(o, "ecailles", corps, (-3.4, -3.4, -3.4), (3.4, 3.4, 3.6), ("scorie", rouille_chaude, dict(graine=5, force=1.4, clair=(0.060, 0.050, 0.048), sombre=(0.014, 0.012, 0.013))), taille=1.75, fente=0.17, creux=0.02, epais=0.32, graine=3, pas=0.07,
           loin=lambda c: np.asarray(c) * 0.05)
    l = []
    for k, (x, y, zz, s) in enumerate(((0.8, -1.2, 3.1, 0.16), (0.2, 0.7, 3.9, 0.12), (1.0, 1.9, 2.7, 0.11), (0.9, -2.3, 1.7, 0.09))):
        l.append(F.eclat(s, k, 8).bouge(x, y, zz))
    o.ajoute("etincelles", F.reunit(l), lum("etincelle", BRAISE, 9.0), vif=80, flotte=True)
    anneau_premier(o, (0, 0, 0.6), 8.5, lum("goutte_braise", BRAISE, 7.0), ouvre=38, penche=(0, -10, 0),
                   autres=[dict(piece="ecailles", avec=["braise", "etincelles"], centre=[0.0, 0.0, 0.1], axe=[0.0, 0.0, 1.0], genre="flotte", tour_s=14.0)])


# ---- Le Couloir des veilles ----------------------------------------------------------------------------------------------
def comptes(x, z, pas=1.02, groupe=1.62):
    """Bâtons de compte : quatre traits et une barre, en rangées. Renvoie (encre, rangée, groupe)."""
    r = np.floor(z / pas)
    h = z - (r + 0.5) * pas
    u = x + groupe * 0.5 * (r % 2)
    k = np.floor(u / groupe)
    w = u - (k + 0.5) * groupe
    e = 0.052
    t = np.max([np.exp(-((w - q - 0.03 * np.sin(k * 7 + r * 3 + i)) / e) ** 2) for i, q in enumerate((-0.44, -0.17, 0.10, 0.37))], axis=0) * lisse(np.abs(h), pas * 0.37, pas * 0.31)
    b = np.exp(-((h - 0.46 * w) / e) ** 2) * lisse(np.abs(w), 0.68, 0.62)
    return np.maximum(t, b), r, k


def acier_pale(g, graine=0):
    """Acier de veille : pâle comme un os de seiche, bleu dans les creux. L'attribut « grave » garde la dernière marque allumée."""
    s = M.metal(g, (0.150, 0.170, 0.195), (0.46, 0.50, 0.54), (0.90, 0.94, 0.97), None, graine, 0.0, 0.9, 0.0, 0.30, 0.8)
    e = g.att("grave")
    s["couleur"] = g.mel(s["couleur"], (0.030, 0.045, 0.075), e.lisse(0.15, 0.45))
    s["lueur"], s["force"] = g.mel((0.0, 0.22, 1.0), (0.06, 0.55, 1.0), e.lisse(0.75, 1.0)), e.lisse(0.62, 0.95) * 1.5
    return s


@recette("first_halmyre_gate", 24.0, **dict(VUE, pose=[("x", 36)]))
def first_halmyre_gate(o):
    """La quatre cent sixième lance. Une pointe de lance pâle, montée en broche. La nuit, elle regarde la mer."""
    PA = ("acier_pale", acier_pale, dict(graine=4))
    d = [(0.98, -3.2, 1), (0.98, -2.4), (1.75, -1.2), (2.72, 1.4), (2.62, 4.4), (1.75, 8.4), (0.72, 11.8)]
    b = P.trace([(0, 13.6, 1)] + [(x, z) for x, z in d[::-1][:-1]] + [(0.98, -3.2, 1), (-0.98, -3.2, 1)] + [(-x, z) for x, z in [q[:2] for q in d[1:]]], 0.08)
    axe = np.array([(0, -3.0), (0, 4.0), (0, 13.2)])
    ner = lambda x, z: 0.34 * np.exp(-(x / 0.42) ** 2) * lisse(z, 12.5, 6.0)
    ew = lambda x, z: comptes(x + 0.56 * 0, z)[0] * lisse(np.abs(x), 0.44, 0.58) * lisse(z, -0.6, 0.0) * lisse(z, 9.2, 8.4)

    def rl(x, z, d_, c):
        v = np.stack([x, 0 * x + c * 3, z], -1)
        return ner(x, z) + 0.010 * fbm(v, 1.0, 3, 4) - 0.075 * ew(x, z) * lisse(d_, 0.62, 0.78)
    m = P.plaque(b, lambda d_, x, z: 0.62 * np.clip(d_ / 2.3, 0, 1) ** 0.85 + 0.42 * lisse(z, 0.4, -2.8), aretes=[axe], relief=rl, tranche=0.0, pas=0.045 if F.fin() else None)
    if F.fin():
        x, z = m.v[:, 0], m.v[:, 2]
        k, r, q = comptes(x, z)
        k = k * lisse(np.abs(x), 0.44, 0.58) * lisse(z, -0.6, 0.0) * lisse(z, 9.2, 8.4) * lisse(P.Contour(b).distance(np.stack([x, z], 1)), 0.62, 0.78)
        m.att["grave"] = k * np.where((r == 4) & (x > 0), 1.0, 0.52)                 # la dernière marque du compte veille encore
    face = lambda q: q.deforme(lambda v: np.stack([-v[:, 1], v[:, 0], v[:, 2]], 1))
    o.ajoute("pointe", face(m), PA, vif=34)
    # la douille coupée, coiffée de cuivre, et l'œil bleu qui regarde la mer
    o.ajoute("douille", F.tour([(0.95, -2.2, "v"), (1.12, -2.9), (1.22, -6.4, "v"), (0, -6.5)], relief=lambda t, s, r, z: 0.025 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.9, 4, 7) + sum(0.09 * np.exp(-((z - q) / 0.10) ** 2) for q in (-3.3, -3.7, -5.6))), PA, vif=46)
    o.ajoute("coiffe", F.tour([(1.18, -5.9, "v"), (1.38, -6.0), (1.40, -6.7), (0.90, -7.15), (0, -7.25)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 9)), CU, vif=48)
    cabochon(o, (0.72, 0, -1.45), 0.86, lum("oeil_mer", dict(couleur=(0.0, 0.20, 0.95), coeur=(0.02, 0.60, 1.0)), 6.0), nom="oeil", vers=(1, 0, 0), monture=CU_V)
    # l'épingle de la broche, derrière la lame
    t = np.linspace(0, 3 * TAU, 120)
    o.ajoute("ressort", F.tube(np.stack([-1.35 + 0.42 * np.cos(t), np.linspace(-0.75, 0.75, 120), -5.0 + 0.42 * np.sin(t)], 1), 0.13), CU_V, vif=60)
    o.ajoute("epingle", F.tube(F.courbe([(-1.75, 0.75, -5.0), (-1.75, 1.6, -2.0), (-1.55, 3.0, 4.0), (-1.2, 3.7, 9.0), (-0.9, 3.9, 11.4)], 90), lambda t: 0.17 * (1 - 0.85 * t ** 3)), CU_V, vif=60)
    anneau_premier(o, (0, 0, 2.6), 8.7, lum("goutte_mer", dict(couleur=(0.0, 0.20, 0.95), coeur=(0.02, 0.60, 1.0)), 6.0), ouvre=22, penche=(0, -12, 0))


# ---- Le Pont qui crie ----------------------------------------------------------------------------------------------------
@recette("first_cut_bridge", 27.0, **dict(VUE, az=28, pose=[("x", -30)]))
def first_cut_bridge(o):
    """La planche intacte. Une planche sans une marque, portée dans le dos. Un filet de brouillard en tombe sans arrêt."""
    H, W, E = 11.6, 3.5, 0.95
    m = F.pave((2 * E, 2 * W, 2 * H), 0.42, relief=(lambda p, *a: 0.012 * fbm(p * (1, 1, 0.12), 0.8, 3, 3)) if F.fin() else None)
    o.ajoute("planche", m, ("bois_intact", M.bois, dict(clair=(0.56, 0.29, 0.100), sombre=(0.34, 0.150, 0.046), cerne=0.21, graine=6, use=0.0, huile=1.2, veine=0.60)), vif=40)
    # deux ligatures et les deux bretelles
    R = 0.36
    for k, z0 in enumerate((-6.6, 6.6)):
        l = []
        for j in range(3):
            t = np.linspace(0, TAU, 260, endpoint=False)
            q = 9.0
            rr = (np.abs(np.cos(t)) ** q + np.abs(np.sin(t)) ** q) ** (-1 / q)
            c = np.stack([(E + R * 0.92) * rr * np.cos(t), (W + R * 0.92) * rr * np.sin(t), z0 + (j - 1) * R * 1.98 + 0.10 * np.sin(t * 2 + j)], 1)
            l.append(F.corde(c, R, ferme=True, poils=0.10, graine=j + 5 * k))
        o.ajoute(f"ligature{k}", F.reunit(l), CORDE, vif=70)
    for k, s in enumerate((-1, 1)):
        c = F.courbe([(-1.0, s * 1.6, 7.2), (-2.6, s * 2.3, 6.6), (-5.0, s * 4.6, 2.5), (-5.0, s * 5.0, -2.0), (-2.8, s * 3.0, -6.2), (-1.0, s * 1.7, -7.0)], 220)
        o.ajoute(f"bretelle{k}", F.corde(c, 0.42, poils=0.12, graine=20 + k), CORDE, vif=70)
    # le brouillard : il coule du bord bas, tout droit vers le vide
    B = F.rotation("x", -30).T @ np.array([0, 0, -1.0])
    lat = F.rotation("x", -30).T @ np.array([0, 1.0, 0])
    av = np.array([1.0, 0, 0])
    for k, (a, b, h, ph, x0) in enumerate((((3.3, 9.0), (3.3, -1.5), 6.6, 0.4, 0.7), ((3.3, 1.5), (3.3, -9.5), 8.0, 2.3, 0.1), ((3.4, -7.0), (-3.0, -11.6), 7.2, 4.1, 0.6), ((3.3, 5.0), (3.4, -10.5), 5.2, 5.2, 1.1))):
        a, b = np.array([x0, *a]), np.array([x0, *b])

        def voile(u, v, a=a, b=b, h=h, ph=ph):
            p = a + (b - a) * u[..., None]
            e = 0.55 * np.sin(u * 9 + v * 4.5 + ph) * v ** 0.7 + 0.35 * np.sin(u * 21 + v * 7 + ph * 2) * v
            g_ = 0.7 * np.sin(v * 5.5 + u * 5 + ph) * v
            l_ = h * v * (0.72 + 0.28 * np.sin(u * 7.0 + ph * 1.7))
            return p + B * l_[..., None] + av * e[..., None] + lat * g_[..., None]
        m = F.nappe(voile, 170 if F.fin() else 8, 90 if F.fin() else 5)
        u, v = m.att["u"], m.att["v"]
        fil = 0.5 + 0.5 * np.sin(u * 19 + 3 * np.sin(u * 7 + ph) + v * 4.5)
        m.att["voile"] = np.sin(np.pi * u) ** 0.7 * lisse(v, 0, 0.10) * lisse(v, 1.0, 0.25) * (0.35 + 0.65 * fil)
        o.ajoute(f"brume{k}", m, ("brume", fumee, dict(teinte=(0.56, 0.66, 0.74))), vif=80, flotte=True)
    anneau_premier(o, (0, 0, 0.8), 9.6, lum("goutte_brume", NACRE, 6.0), ouvre=150, penche=(0, -12, 0))


# ---- Le Phare mort -------------------------------------------------------------------------------------------------------
def verre_phare(g, graine=0):
    """Verre de phare : vert d'eau dans l'épaisseur, une arête claire sur chaque prisme."""
    p = g.pos()
    a = g.att("prisme")
    s = dict(couleur=g.mel((0.36, 0.74, 0.68), (0.90, 0.99, 0.97), a), rug=0.035 + g.bruit(p, 1.4, 4, 0.6, 0.3, graine).lisse(0.55, 0.72) * 0.10, trans=0.86, ior=1.48, vernis=0.8, vernis_rug=0.03,
             relief=(g.bruit(p, 0.8, 2, 0.5, 0.2, graine + 2) - 0.5) * 0.010)
    n = g.att("chaleur")
    s["lueur"] = g.mel((0.30, 0.80, 0.86), (1.0, 0.42, 0.05), n)
    s["force"] = a * 0.50 + g.att("foyer") * 0.60
    return s


@recette("first_dead_beacon", 20.0, **dict(VUE, az=20, pose=[("x", 10), ("y", -8)]))
def first_dead_beacon(o):
    """Éclat qui dit vrai. Un morceau de lentille. Ce qu'il éclaire projette deux ombres, dont une ne ment pas."""
    b = [(-5.6, -5.9, 1), (-3.9, -6.9, 1), (0.6, -6.2, 1), (2.1, -7.3, 1), (4.9, -3.6, 1), (4.2, -0.6, 1), (5.7, 1.9, 1), (3.3, 5.0, 1), (1.7, 8.0, 1), (0.2, 5.9, 1), (-1.5, 7.0, 1), (-3.4, 5.2, 1), (-4.6, 1.0, 1), (-6.0, -2.0, 1)]
    b = P.trace(b, 0.09)
    c0, pas_ = np.array([-1.4, -1.6]), 1.42
    r = lambda x, z: np.hypot(x - c0[0], z - c0[1])

    def prof(x, z):
        """Le profil de Fresnel : un œil bombé, puis des prismes de plus en plus raides."""
        q = r(x, z)
        k = (q - 2.3) / pas_
        f = k - np.floor(k)
        return np.where(q < 2.3, 0.42 + 0.72 * (1 - (q / 2.3) ** 2), 0.42 + 0.66 * (1 - f) ** 0.85)
    cercles = []
    for k in range(7):
        q = 2.3 + pas_ * k
        t = np.linspace(0, TAU, 400)
        l = c0 + q * np.stack([np.cos(t), np.sin(t)], 1)
        i = P.Contour(b).distance(l) > 0.16
        if i.all():
            cercles.append(l)
            continue
        j = np.flatnonzero(~i)[0]
        l, i = np.roll(l[:-1], -j, 0), np.roll(i[:-1], -j)
        for s in np.split(np.arange(len(l)), np.flatnonzero(np.diff(i.astype(int))) + 1):
            if i[s[0]] and len(s) > 8:
                cercles.append(l[s])
    cote = lambda x, z, c: np.where(c < 0, prof(x, z), 0.30)
    m = P.plaque(b, lambda d, x, z: prof(x, z) * np.clip(d / 0.12, 0.35, 1), aretes=cercles, tranche=0.30, pas=0.055 if F.fin() else None)
    x, z = m.v[:, 0].copy(), m.v[:, 2].copy()
    dos = m.v[:, 1] > 0
    m.v[dos, 1] = np.minimum(m.v[dos, 1], 0.34)                                      # le dos de la lentille est plat
    k = (r(x, z) - 2.3) / pas_
    f = k - np.floor(k)
    d = P.Contour(b).distance(np.stack([x, z], 1))
    m.att["prisme"] = np.maximum(np.where((k > -0.03) & ~dos, np.maximum(lisse(f, 0.10, 0.0), 0.0), 0), lisse(d, 0.16, 0.02) * 0.8)
    p1, p2 = np.array([-2.6, -2.8]), np.array([1.9, 1.5])
    a1, a2 = np.exp(-((x - p1[0]) ** 2 + (z - p1[1]) ** 2) / 2.6), np.exp(-((x - p2[0]) ** 2 + (z - p2[1]) ** 2) / 2.2)
    m.att["foyer"], m.att["chaleur"] = np.maximum(a1, a2), a2 / (a1 + a2 + 1e-4)
    face = lambda q: q.deforme(lambda v: np.stack([-v[:, 1], v[:, 0], v[:, 2]], 1))
    o.ajoute("lentille", face(m), ("verre_phare", verre_phare, dict(graine=3)), vif=24)
    # deux lumières prises dans le verre : la blanche dit ce qu'on montre, l'ambrée dit ce qui est
    for n, q, c, f_ in (("blanche", p1, dict(couleur=(0.30, 0.75, 1.0), coeur=(0.80, 0.95, 1.0)), 6.5), ("ambree", p2, AMBRE, 8.0)):
        o.ajoute(n, F.boule((0.42, 0.62, 0.62), centre=(1.15, q[0], q[1]), densite=0.8), lum("lumiere_" + n, c, f_), vif=80, flotte=True)
    # un reste de monture : deux barreaux de bronze et leurs vis
    ax = F.courbe([(0.0, -5.95, 1.6), (0.0, -6.45, -1.9), (0.0, -6.25, -6.0), (0.0, -4.1, -7.45), (0.0, 0.5, -6.85), (0.0, 1.7, -7.5)], 200)
    q = F.tube(ax, lambda t: 0.62 * np.clip(np.minimum(t, 1 - t) * 24, 0.6, 1), haut=(1, 0, 0), section=F.carre(5.0), aplati=1.55)
    if F.fin():
        q.gonfle(0.03 * fbm(q.v, 0.8, 4, 3) - 0.07 * lisse(cretes(q.v, 1.2, 3, 4), 0.72, 0.94))
    o.ajoute("monture", q, CU_V, vif=46)
    v = []
    for i in (24, 74, 128, 172):
        v.append(F.tour([(0, 0.0), (0.40, 0.0, "v"), (0.40, 0.20), (0.22, 0.34), (0, 0.36)], n=18 if F.fin() else 6).matrice(F.vers((1, 0, 0)), ax[i] + [0.90, 0, 0]))
    o.ajoute("vis", F.reunit(v), ("bronze_vis", M.bronze, dict(graine=5, oxy=0.3)), vif=46)
    anneau_premier(o, (0, 0, 0.1), 9.0, lum("goutte_ambre", AMBRE, 6.0), ouvre=28, penche=(0, -12, 0))


# ---- Le Couloir d'en face --------------------------------------------------------------------------------------------------
@recette("first_breach", 21.0, **dict(VUE, az=28, pose=[("x", 4)]))
def first_breach(o):
    """Le heurtoir d'en face. Un heurtoir sans porte. Il frappe tout seul, trois fois, quand on arrive quelque part."""
    BR = ("bronze_heurtoir", M.metal, dict(sombre=(0.050, 0.034, 0.018), moyen=(0.185, 0.118, 0.048), poli=(0.66, 0.46, 0.21), oxyde=M.VERDET, graine=5, use=0.8, oxy=0.75, rug=0.36))
    # la platine : une conque ouverte, celle qui écoute derrière les portes
    def pl(u, v):
        a, q = u * TAU, v
        lob = 1 + 0.075 * np.abs(np.sin(a * 4.5)) ** 0.6 * q ** 2 - 0.055 * q ** 2
        r = 3.9 * q * lob
        x = 0.55 + 1.65 * (1 - q ** 2.2) - 0.55 * np.exp(-((q - 0.30) / 0.12) ** 2) + 0.20 * np.abs(np.sin(a * 4.5)) * q ** 1.5 * (1 - q) * 4
        return np.stack([x, r * np.sin(a), 4.1 + r * np.cos(a)], -1)
    m = F.nappe(pl, 260 if F.fin() else 18, 90 if F.fin() else 6, ferme_u=True)
    m = F.epaissit(m, 0.42)
    if F.fin():
        m.gonfle(0.022 * fbm(m.v, 0.9, 4, 3) - 0.06 * lisse(cretes(m.v, 1.5, 3, 4), 0.74, 0.95))
    o.ajoute("platine", m, BR, vif=44)
    # quatre clous qui ne tiennent plus rien : la porte est restée en face
    l = []
    for a in (38, 142, 218, 322):
        a = math.radians(a)
        q = np.array([0, 3.25 * math.sin(a), 4.1 + 3.25 * math.cos(a)])
        l.append(F.tour([(0, 0.62), (0.46, 0.46), (0.50, 0.22, "v"), (0.17, 0.18, "v"), (0.13, -1.7), (0, -2.0)], n=14 if F.fin() else 5).matrice(F.vers((1, 0, 0)), q + [0.75, 0, 0]))
    o.ajoute("clous", F.reunit(l), ("fer_clou", M.fer, dict(graine=4, rouille=0.5)), vif=46)
    # l'anneau traverse la platine sans la toucher, et porte sa boule de frappe
    t = np.linspace(0, TAU, 320, endpoint=False)
    R = 4.55
    c = np.stack([2.55 + 0.9 * np.cos(t) * 0 + 0.55 * np.sin(t / 2) ** 2, R * 0.90 * np.sin(t), 4.1 - R - 0.1 + R * np.cos(t)], 1)
    ep = lambda u: 0.52 + 0.38 * np.sin(np.pi * u) ** 3
    m = F.tube(c, ep, ferme=True, haut=(1, 0, 0))
    if F.fin():
        u = m.att["long"] / m.att["long"].max()
        m.gonfle(0.02 * fbm(m.v, 0.8, 4, 6) + 0.09 * np.maximum(np.exp(-((u - 0.30) / 0.010) ** 2), np.exp(-((u - 0.70) / 0.010) ** 2)) + 0.09 * np.maximum(np.exp(-((u - 0.335) / 0.007) ** 2), np.exp(-((u - 0.665) / 0.007) ** 2)))
    o.ajoute("anneau_frappe", m, BR, vif=50, flotte=True)
    zb = 4.1 - 2 * R - 0.1
    o.ajoute("boule", F.boule(1.38, relief=(lambda p: 0.05 * np.exp(-((np.abs(p[:, 2])) / 0.10) ** 2)) if F.fin() else None, centre=(3.1, 0, zb)), BR, vif=50, flotte=True)
    # trois coups : trois arcs, de plus en plus légers
    for k in range(3):
        rr, e = 2.35 + 1.15 * k, 0.17 - 0.035 * k
        l = []
        for s in (-1, 1):
            a = np.radians(np.linspace(-34 + 3 * k, 30 - 3 * k, 60)) + (0 if s > 0 else math.pi)
            l.append(F.tube(np.stack([0 * a + 3.1, rr * np.cos(a), zb + rr * np.sin(a) * (1 if s > 0 else -1) * -1], 1), lambda u, e=e: e * np.clip(np.sin(np.pi * u) * 1.6, 0.12, 1), n=None if F.fin() else 3))
        o.ajoute(f"coup{k}", F.reunit(l), lum(f"onde{k}", NACRE, 6.5 - 1.6 * k), vif=80, flotte=True)
    anneau_premier(o, (1.0, 0, -0.4), 9.2, lum("goutte_nacre", NACRE, 6.0), ouvre=52, penche=(0, -12, 0),
                   autres=[dict(piece="anneau_frappe", avec=["boule"], centre=[2.5, 0.0, 4.0], axe=[0.0, 1.0, 0.0], genre="frappe", tour_s=9.0)])
