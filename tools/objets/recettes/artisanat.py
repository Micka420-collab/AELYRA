"""Matières de l'artisanat et des trempes : ce qui reste d'une arme démontée, ce qui sert à la recoudre, et les battements des boss."""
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
from .forge import AMBRE, BRAISE, CU, CU_V, FER, NACRE, lum
from .premieres import suie
from .premieres_suite import croute, rouille_chaude

LAINE = lambda nom, c, graine=0: (nom, M.corde, dict(clair=c, sombre=tuple(x * 0.36 for x in c), graine=graine, sale=0.4))


def tresse(c, r, **k):
    """Corde tressée pour la sculpture, simple tube pour le jeu."""
    return F.corde(c, r, **k)


# ---- le fil des armes démontées -------------------------------------------------------------------------------------------
def pelote(R, tours, graine, n=2600, bosse=0.16):
    """Un fil enroulé en boule : le plan de l'enroulement tourne peu à peu."""
    g = np.random.default_rng(graine)
    t = np.linspace(0, 1, n)
    a = t * tours * TAU
    f = g.uniform(0, TAU, 6)
    i, j = 1.2 * np.sin(t * TAU * 3.1 + f[0]) + 0.9 * np.sin(t * TAU * 7.3 + f[1]), t * TAU * g.uniform(3.5, 5.5) + f[2]
    r = R + bosse * (np.sin(t * TAU * 9.7 + f[3]) * 0.6 + np.sin(a * 2 + f[4]) * 0.4)
    x, y, z = np.cos(a), np.sin(a), 0 * a
    y, z = y * np.cos(i) - z * np.sin(i), y * np.sin(i) + z * np.cos(i)
    x, y = x * np.cos(j) - y * np.sin(j), x * np.sin(j) + y * np.cos(j)
    return np.stack([x, y, z], 1) * r[:, None]


@recette("loose_thread", 9.0, az=24, el=16)
def loose_thread(o):
    """Fil décousu : des fils dépareillés, laine et métal, roulés en pelote. Un bout s'est relevé tout seul."""
    R = 2.55
    fils = [("laine_ecrue", (0.60, 0.50, 0.34), 0.125, 17, 3), ("laine_rouille", (0.42, 0.070, 0.030), 0.120, 11, 8), ("laine_indigo", (0.058, 0.088, 0.175), 0.115, 10, 13)]
    o.ajoute("pelote", F.boule(R - (0.12 if F.fin() else 0.0), relief=(lambda p: 0.10 * fbm(p, 1.2, 3, 2)) if F.fin() else None), LAINE("laine_coeur", (0.30, 0.23, 0.15), 4), vif=80)
    if F.fin():
        for k, (nom, c, r, t, g) in enumerate(fils):
            o.ajoute(nom, F.tube(pelote(R + 0.05 * k, t, g), r, n=7), LAINE(nom, c, g), vif=80)
        o.ajoute("fil_fer", F.tube(pelote(R + 0.16, 6, 21, 1600, 0.08), 0.050, n=6), ("acier_fil", M.uni, dict(couleur=(0.56, 0.55, 0.53), rug=0.24, metal=1.0)), vif=80)
        g, l = np.random.default_rng(4), []                     # des brins qui dépassent
        for k in range(60):
            d = g.normal(size=3)
            d /= np.linalg.norm(d)
            e = np.cross(d, g.normal(size=3))
            l.append(F.tube(F.courbe([d * R, d * (R + 0.25) + e * 0.12, d * (R + g.uniform(0.3, 0.6)) + e * g.uniform(0.2, 0.7)], 9), lambda u: 0.022 * (1 - 0.6 * u), n=4))
        o.ajoute("brins", F.reunit(l), LAINE("laine_brin", (0.50, 0.40, 0.27), 6), vif=80)
    n = lambda k: None if F.fin() else k
    # le bout qui se relève, et sa petite tête curieuse
    c = F.courbe([(0.7, 0.5, 2.1), (1.0, 1.1, 2.9), (0.5, 0.7, 4.0), (0.1, -0.6, 4.9), (0.3, -0.5, 6.2), (0.5, 0.6, 6.7), (0.8, 1.15, 6.1), (0.7, 0.9, 5.5)], 200)
    o.ajoute("bout", F.tube(c, lambda u: 0.165 * (1 - 0.25 * u), n=n(4)), LAINE("laine_rouille", fils[1][1], 8), vif=80)
    c2 = c + np.stack([0.20 * np.cos(np.linspace(0, 26, 200)), 0.20 * np.sin(np.linspace(0, 26, 200)), 0 * c[:, 0]], 1)
    o.ajoute("bout_fer", F.tube(c2[:158], 0.050, n=n(3)), ("acier_fil", M.uni, dict(couleur=(0.56, 0.55, 0.53), rug=0.24, metal=1.0)), vif=80)
    c = F.courbe([(0.6, 2.2, -0.9), (0.9, 3.2, -1.9), (1.3, 4.0, -2.45), (2.0, 4.7, -2.40), (2.9, 4.4, -2.45), (3.2, 3.6, -2.42)], 120)
    o.ajoute("traine", F.tube(c, 0.125, n=n(4)), LAINE("laine_indigo", fils[2][1], 13), vif=80)


# ---- le bain de marée -----------------------------------------------------------------------------------------------------
def eau_mer(g, graine=0):
    """Eau de mer debout : sombre au fond, claire là où la vague s'amincit, l'écume sur la crête."""
    p = g.pos()
    e, h = g.att("ecume"), g.att("haut")
    n = g.bruit(p, 1.3, 4, 0.55, 0.6, graine).lisse(0.35, 0.68)
    c = g.mel((0.004, 0.060, 0.085), (0.020, 0.230, 0.250), h * 0.75 + n * 0.25)
    c = g.mel(c, (0.10, 0.42, 0.40), (h * 1.3 - 0.45).borne(0, 1) * 0.8)
    m = (e + (g.bruit(p, 0.55, 5, 0.68, 0.4, graine + 3) - 0.5) * 0.9).lisse(0.46, 0.66)
    b = g.cellules(p, 0.34, "F1").lisse(0.20, 0.05) * 0.25
    c = g.mel(c, (0.86, 0.92, 0.90), (m + b * m).borne(0, 1))
    return dict(couleur=c, rug=g.mel(0.05, 0.62, m), vernis=1.0, vernis_rug=0.03, sss=0.35, sss_rayon=0.9, sss_teinte=(0.10, 0.75, 0.80), relief=(g.bruit(p * (1, 1, 0.5), 0.9, 3, 0.55, 0.4, graine + 1) - 0.5) * 0.10 + m * 0.05)


@recette("tide_bath", 29.0, az=30, el=26)
def tide_bath(o):
    """Bain de marée : une bassine de cuivre plate. L'eau de mer y monte d'un seul côté, à l'heure de la marée du dehors."""
    CUI = ("cuivre_bassine", M.cuivre, dict(graine=5, oxy=0.55, martele=1.5))
    rl = lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 2.6, 3, 5)
    o.ajoute("bassine", F.tour([(0, 0.0), (8.6, 0.0), (9.5, 0.30), (10.9, 2.0), (11.9, 4.2), (12.5, 4.35), (12.75, 4.75), (12.45, 5.15), (11.95, 5.05), (11.45, 4.35), (10.4, 2.1), (9.1, 0.75), (8.3, 0.55), (0, 0.55)], relief=rl, n=None if F.fin() else 22), CUI, vif=48)
    # deux anses en anneau et leurs pattes rivées
    for k, s in enumerate((-1, 1)):
        t = np.linspace(0, TAU, 120, endpoint=False)
        a = np.stack([1.75 * np.cos(t), 0 * t, 1.45 * np.sin(t)], 1) @ F.rotation("x", s * 24).T
        o.ajoute(f"anse{k}", F.tube(a + [0, s * 13.0, 2.7], 0.30, ferme=True, n=None if F.fin() else 5), CU_V, vif=60)
        o.ajoute(f"patte{k}", F.pave((2.3, 0.7, 1.4), 0.24).tourne("x", s * -22).bouge(0, s * 12.1, 3.8), CU, vif=48)
        o.ajoute(f"rivet{k}", F.reunit([F.boule((0.26, 0.20, 0.26), densite=0.6).bouge(x, s * 12.55, 3.85) for x in (-0.72, 0.72)]), CU_V, vif=60)
    # l'eau : une seule masse, plus haute d'un côté, qui se penche sans tomber
    th0 = math.radians(118)
    A = 9.8

    def h(p):
        r, a = np.hypot(p[..., 0], p[..., 1]) / 10.6, np.arctan2(p[..., 1], p[..., 0])
        d = np.abs((a - th0 + np.pi) % TAU - np.pi)
        s = np.exp(-(d / 0.98) ** 2)
        return 2.75 + A * s * np.clip(r, 0, 1.15) ** 2.6 - 0.55 * (1 - s) * np.clip(r, 0, 1) + 0.16 * np.sin(p[..., 0] * 0.9 + p[..., 1] * 0.6) + 0.10 * np.sin(p[..., 1] * 1.7 - p[..., 0] * 0.8), s, r

    def f(p):
        H, s, r = h(p)
        bord = np.interp(p[..., 2], [0.55, 2.1, 4.35, 12.0], [9.0, 10.4, 11.35, 11.6])
        return np.maximum(np.maximum((np.hypot(p[..., 0], p[..., 1]) - bord) * 0.9, 0.7 - p[..., 2]), (p[..., 2] - H) * 0.62)
    m = Q.volume(f, (-12.2, -12.2, 0.4), (12.2, 12.2, 13.8), pas=0.20 if F.fin() else None, relief=lambda p: 0.10 * fbm(p, 1.7, 4, 6) - 0.10 * lisse(cretes(p * [1, 1, 0.4], 2.0, 3, 7), 0.70, 0.95))
    H, s, r = h(m.v)
    k = np.clip((m.v[:, 2] - 3.6) / A, 0, 1)
    m.att["haut"] = np.clip((m.v[:, 2] - 1.5) / (A + 0.5), 0, 1)
    m.att["ecume"] = lisse(m.v[:, 2] - H, -1.0, -0.1) * lisse(k, 0.30, 0.85) + 0.35 * np.exp(-((r - 1.02) / 0.05) ** 2) * (np.abs(m.v[:, 2] - H) < 0.3)
    dedans = np.array([-math.cos(th0), -math.sin(th0), 0.0])
    m.v += dedans * (4.6 * k ** 2.0)[:, None] + np.array([0, 0, -1.7]) * (k ** 3.2)[:, None]        # la crête se penche vers l'intérieur
    o.ajoute("eau", m, ("eau_mer", eau_mer, dict(graine=4)), vif=70)
    g, l = np.random.default_rng(7), []
    for i in range(13):
        e = g.uniform(0.12, 0.34)
        q = np.array([math.cos(th0), math.sin(th0), 0]) * g.uniform(3.0, 7.5) + [g.uniform(-3, 3), g.uniform(-2.0, 2.0), g.uniform(9.6, 13.2)]
        l.append(F.boule((e, e, e * 1.25), centre=q, densite=0.5))
    m = F.reunit(l)
    m.att["haut"], m.att["ecume"] = np.full(len(m.v), 0.9), np.full(len(m.v), 0.15)
    o.ajoute("gouttes", m, ("eau_mer", eau_mer, dict(graine=4)), vif=80, flotte=True)


# ---- la cire de midi --------------------------------------------------------------------------------------------------------
@recette("noon_wax", 9.6, az=26, el=14, pose=[("y", 58), ("z", -4)])
def noon_wax(o):
    """Cire de midi : un pain de cire dorée, frappé d'un cadran sans aiguille. Elle ne ramollit qu'à midi juste."""
    CI = ("cire_midi", M.cire, dict(clair=(0.93, 0.56, 0.060), sombre=(0.52, 0.215, 0.012), graine=5, rug=0.26))
    R, H = 4.15, 1.12

    def dessus(x, y):
        """Le coup de sceau : un cadran creux, douze coins, un trou où il n'y a jamais eu d'aiguille."""
        r, a = np.hypot(x, y), np.arctan2(y, x)
        k = np.round(a / (TAU / 12))
        d = a - k * TAU / 12
        w = r * np.sin(d)
        gros = (k.astype(int) % 3) == 0
        coin = lisse(np.abs(w), np.where(gros, 0.26, 0.15) * np.clip((r - 1.55) / 1.1, 0.25, 1) + 0.05, np.where(gros, 0.26, 0.15) * np.clip((r - 1.55) / 1.1, 0.25, 1) - 0.03) * lisse(r, np.where(gros, 1.55, 2.05), np.where(gros, 1.65, 2.15)) * lisse(r, 2.92, 2.82)
        z = -0.34 * lisse(r, 3.30, 3.12) + 0.27 * coin - 0.14 * np.exp(-((r - 3.02) / 0.055) ** 2)
        z = z + 0.22 * lisse(r, 0.92, 0.80) - 0.42 * lisse(r, 0.36, 0.26)
        ray = np.maximum(np.cos(a * 12), 0) ** 6 * lisse(r, 0.98, 1.05) * lisse(r, 1.46, 1.34)
        return z + 0.10 * ray + 0.10 * np.exp(-((r - 3.42) / 0.10) ** 2)
    m = F.tour([(0, -H), (R - 0.55, -H), (R - 0.12, -H + 0.18), (R, -H + 0.60), (R + 0.03, H - 0.52), (R - 0.14, H - 0.14), (R - 0.50, H), (0, H)], n=None if F.fin() else 24)
    if F.fin():
        x, y, z = m.v.T
        h = lisse(z, H - 0.30, H - 0.05)
        m = Q.volume(lambda p: np.maximum(np.hypot(np.maximum(np.hypot(p[..., 0], p[..., 1]) - (R - 0.45), 0), np.maximum(np.abs(p[..., 2]) - (H - 0.45), 0)) - 0.45, p[..., 2] - H - np.where(np.hypot(p[..., 0], p[..., 1]) < R - 0.4, dessus(p[..., 0], p[..., 1]) - 0.0, 0.2)),
                     (-4.6, -4.6, -1.5), (4.6, 4.6, 1.6), pas=0.055, relief=lambda p: 0.022 * fbm(p, 1.1, 4, 3) - 0.035 * lisse(cretes(p, 1.6, 3, 5), 0.78, 0.96))
    o.ajoute("pain", m, CI, vif=50)
    # le cerclage de cuivre, et la cire qui l'a déjà passé
    o.ajoute("cercle", F.tour([(R + 0.02, -0.42, "v"), (R + 0.24, -0.38), (R + 0.24, 0.26), (R + 0.02, 0.30, "v")], ferme=True, n=None if F.fin() else 24, relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 5)), CU, vif=46)
    l = []
    g = np.random.default_rng(3)
    for a, h in ((-0.55, 1.35), (-0.25, 0.85), (0.35, 1.65), (0.62, 1.05), (1.75, 1.2), (3.4, 1.4), (4.4, 0.9)):
        q = np.array([[math.cos(a), math.sin(a), 0]])
        z = np.linspace(H - 0.35, H - 0.45 - h, 26)
        c = q * (R + np.interp(np.linspace(0, 1, 26), [0, 0.35, 1], [0.0, 0.26, 0.27]))[:, None] + np.stack([0 * z, 0 * z, z], 1)
        l.append(F.tube(c, lambda u, e=g.uniform(0.17, 0.25): e * (0.75 + 0.55 * u ** 3) * np.clip((1 - u) * 6 + 0.35, 0, 1), haut=(0, 0, 1), n=None if F.fin() else 5))
    o.ajoute("coulures", F.reunit(l), CI, vif=60)
    # un copeau levé au couteau : c'est ainsi qu'on s'en sert
    t = np.linspace(0, 1, 90)
    a = 0.4 + 7.4 * t
    rr = 0.82 - 0.50 * t
    c = np.stack([rr * np.cos(a), 0 * a, rr * np.sin(a)], 1)
    n = F.nappe(lambda u, v: np.stack([(0.82 - 0.50 * v) * np.cos(0.4 + 7.4 * v), (u - 0.5) * (1.55 + 0.1 * np.sin(v * 30)) * (1 - 0.3 * v), (0.82 - 0.50 * v) * np.sin(0.4 + 7.4 * v)], -1), 24 if F.fin() else 2, 90 if F.fin() else 12)
    o.ajoute("copeau", F.epaissit(n, 0.10).tourne("z", 28).bouge(-0.2, 4.15, 1.75), CI, vif=60)


# ---- la corde qui tient -------------------------------------------------------------------------------------------------------
def noeud_simple(r, c, d, tourne=0.0):
    """Un nœud d'arrêt serré autour d'un point, dans la direction `d`."""
    t = np.linspace(0, TAU, 90, endpoint=False)
    q = np.stack([(1.32 + 0.52 * np.cos(3 * t)) * np.cos(2 * t), (1.32 + 0.52 * np.cos(3 * t)) * np.sin(2 * t), 0.86 * np.sin(3 * t)], 1) * r
    return F.corde(q, r * 0.92, ferme=True, poils=0.0, graine=3).tourne("z", tourne).matrice(F.vers(d), c) if F.fin() else F.boule((r * 2.25, r * 2.25, r * 1.55), densite=0.45).matrice(F.vers(d), c)


@recette("hold_cord", 26.0, az=24, el=16)
def hold_cord(o):
    """Corde qui tient : un rouleau de corde à onze nœuds, debout tout seul. Un nœud par personne qu'elle n'a pas lâchée."""
    CO = ("chanvre", M.corde, dict(clair=(0.50, 0.36, 0.19), sombre=(0.175, 0.105, 0.050), graine=4))
    r = 0.60
    t = np.linspace(0, 1, 620)
    a = 0.6 + t * TAU * 2.75
    rr = 6.4 - 0.55 * np.floor(t * 2.75) * 0 - 1.7 * t
    bas = np.stack([rr * np.cos(a), rr * np.sin(a), r + 1.12 * np.clip(t * 2.75 - 0.92, 0, 9) + 0.10 * np.sin(a * 3)], 1)
    f = bas[-1]
    haut = F.courbe([bas[-14], f, f + [-1.6, 1.8, 1.0], (0.6, 0.9, 5.2), (0.1, -0.4, 8.6), (-0.2, 0.7, 12.4), (0.2, -0.6, 16.4), (0.3, 0.4, 20.0), (0.2, 1.8, 22.2), (0.3, 3.3, 21.6)], 520)
    c = np.concatenate([bas[:-14], haut])
    c = F.reechantillonne(c, 900 if F.fin() else 60)
    o.ajoute("corde", F.corde(c, r, poils=0.12, graine=7), CO, vif=70)
    s = F.longueur(c)
    s = s / s[-1]
    l = []
    debout = np.flatnonzero((c[:, 2] > 3.6) & (np.hypot(c[:, 0], c[:, 1]) < 3.0))
    rangs = [int(np.searchsorted(s, u)) for u in (0.045, 0.165, 0.285, 0.405)] + [int(debout[np.argmin(np.abs(c[debout, 2] - z))]) for z in (4.6, 7.2, 9.8, 12.4, 15.0, 17.6, 20.2)]
    for k, i in enumerate(rangs):                                       # onze, pas un de plus
        d = c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]
        l.append(noeud_simple(r, c[i], d, 40 * k))
    o.ajoute("noeuds", F.reunit(l), ("chanvre_noeud", M.corde, dict(clair=(0.56, 0.41, 0.225), sombre=(0.20, 0.125, 0.060), graine=9)), vif=70)
    d = c[-1] - c[-4]
    o.ajoute("embout", F.tour([(0, -0.5), (0.74, -0.5, "v"), (0.80, -0.2), (0.72, 0.9), (0.80, 1.2, "v"), (0.45, 1.55), (0, 1.62)], n=None if F.fin() else 8).matrice(F.vers(d), c[-1]), CU, vif=48)


# ---- la braise serrée -------------------------------------------------------------------------------------------------------------
@recette("tight_ember", 15.0, az=26, el=14, force=1.05)
def tight_ember(o):
    """Braise serrée : une braise prise dans un petit étau de fonte. Plus on serre, plus elle éclaire."""
    FO = ("fonte_etau", suie, dict(graine=12, vif=1.0))
    b = P.trace([(-6.0, -4.6, 1), (4.6, -4.6, 1), (4.9, -3.9), (4.9, 1.9), (4.4, 2.6, 1), (2.9, 2.6, 1), (2.6, 1.9), (2.6, -1.5), (1.9, -2.45), (-2.1, -2.45), (-2.9, -1.6), (-2.75, 2.6), (-3.1, 3.4, 1), (-5.2, 3.4, 1), (-5.5, 2.2), (-5.3, -1.4), (-6.0, -3.2)], 0.09)
    m = P.plaque(b, lambda d, x, z: 0.55 + 0.62 * np.clip(d / 0.42, 0, 1) ** 0.6, tranche=0.75, relief=lambda x, z, d, c: 0.03 * fbm(np.stack([x, 0 * x + c * 3, z], -1), 1.0, 4, 5) - 0.12 * np.exp(-((d - 0.62) / 0.07) ** 2) * lisse(d, 0.4, 0.55))
    o.ajoute("etau", m.deforme(lambda v: np.stack([-v[:, 1], v[:, 0], v[:, 2]], 1)), FO, vif=44)
    # la semelle et ses deux boulons
    o.ajoute("semelle", F.pave((5.0, 9.6, 0.95), 0.26, relief=(lambda p, *a: 0.03 * fbm(p, 0.9, 4, 7)) if F.fin() else None).bouge(0, -0.6, -4.9), FO, vif=46)
    o.ajoute("boulons", F.reunit([F.tour([(0, 0.0), (0.62, 0.0, "v"), (0.62, 0.32, "v"), (0.40, 0.46), (0, 0.50)], section=F.poly(6), n=None if F.fin() else 6).bouge(1.55, y, -4.42) for y in (-4.3, 3.1)]), CU_V, vif=40)
    # la vis, son filet, sa barre
    def filet(t, s, r, z):
        return 0.125 * (np.abs(((z / 0.52 - t / TAU) % 1) - 0.5) * 2 - 0.5) * (r > 0.3)
    o.ajoute("vis", F.tour([(0, -0.6), (0.60, -0.6, "v"), (0.60, 5.6, "v"), (0, 5.6)], relief=filet, n=None if F.fin() else 7).matrice(F.vers((0, 1, 0)), (0, 2.1, 0.2)), ("acier_vis", M.metal, dict(sombre=(0.030, 0.029, 0.030), moyen=(0.13, 0.125, 0.120), poli=(0.52, 0.50, 0.47), graine=5, use=0.9, oxy=0.0, rug=0.34)), vif=50)
    o.ajoute("tete_vis", F.tour([(0, 0.0), (0.95, 0.0, "v"), (1.10, 0.3), (1.10, 1.2), (0.85, 1.6), (0, 1.75)], n=None if F.fin() else 10).matrice(F.vers((0, 1, 0)), (0, 7.4, 0.2)), CU_V, vif=48)
    o.ajoute("barre", F.reunit([F.tube(np.array([[0.4, 8.15, -2.7], [0.0, 8.15, 0.2], [-0.4, 8.15, 3.1]]), 0.26, n=None if F.fin() else 5), F.boule(0.50, centre=(0.4, 8.15, -2.75), densite=0.6), F.boule(0.50, centre=(-0.4, 8.15, 3.15), densite=0.6)]), CU_V, vif=60)
    for k, (y, s) in enumerate(((-2.35, 1), (1.95, -1))):
        o.ajoute(f"mors{k}", F.tour([(0, 0), (1.55, 0.0, "v"), (1.62, 0.25), (1.5, 0.62, "v"), (0, 0.55)], n=None if F.fin() else 12, relief=lambda t, s_, r, z: 0.05 * np.sin(r * 14) * (z > 0.4)).matrice(F.vers((0, s, 0)), (0, y - s * 0.35, 0.2)), CU_V, vif=48)
    # la braise, écrasée entre les mors : elle s'ouvre
    corps = lambda p: Q.union(Q.ellipse(p, (0, -0.15, 0.25), (1.95, 1.75, 2.15)), Q.ellipse(p, (0.25, -0.1, 1.5), (1.2, 1.2, 1.3)), 0.5)
    o.ajoute("coeur", Q.volume(corps, (-2.6, -2.4, -2.6), (2.6, 2.4, 3.4), pas=0.10 if F.fin() else None), lum("coeur_braise", BRAISE, 8.0), vif=70)
    croute(o, "ecailles", corps, (-3.2, -2.35, -3.0), (3.2, 2.1, 4.0), ("scorie", rouille_chaude, dict(graine=6, force=1.35, clair=(0.070, 0.056, 0.052), sombre=(0.016, 0.013, 0.014))), taille=1.65, fente=0.16, creux=0.02, epais=0.36, graine=12, pas=0.075,
           loin=lambda c: np.array([c[0] * 0.10, 0.0, max(c[2] - 0.6, 0) * 0.16]))
    g, l = np.random.default_rng(2), []
    for k in range(7):
        l.append(F.eclat(g.uniform(0.08, 0.17), k, 8).bouge(g.uniform(-0.4, 1.0), g.uniform(-1.4, 1.2), g.uniform(3.6, 6.4)))
    o.ajoute("etincelles", F.reunit(l), lum("etincelle", BRAISE, 9.0), vif=80, flotte=True)


# ---- le nœud jumeau ---------------------------------------------------------------------------------------------------------------
@recette("twin_knot", 17.0, az=16, el=8)
def twin_knot(o):
    """Nœud jumeau : une corde claire, une corde sombre, un seul nœud. Deux boucles à gauche, comme deux noms sur la même ligne."""
    r = 0.62
    CL = ("corde_claire", M.corde, dict(clair=(0.74, 0.62, 0.42), sombre=(0.36, 0.25, 0.13), graine=3))
    SO = ("corde_sombre", M.corde, dict(clair=(0.080, 0.066, 0.090), sombre=(0.020, 0.016, 0.026), graine=8))
    # (x, y, z) : x sort vers la vue ; chaque corde passe dessus puis dessous
    claire = [(0.2, 9.0, 4.1), (0.4, 6.4, 3.5), (0.5, 3.6, 1.6), (0.95, 1.6, 0.55), (0.2, -0.4, 0.75), (-0.5, -2.6, 2.1), (-0.2, -5.4, 4.6), (0.2, -7.9, 4.9), (0.4, -8.6, 2.9), (0.4, -6.2, 1.35), (0.7, -3.0, 0.75), (1.0, -0.6, -0.55), (0.6, 1.0, -1.75), (-0.8, 1.9, -0.9), (-1.0, 1.3, 1.0), (0.1, 0.55, 2.0), (1.15, 0.15, 1.05), (1.2, 0.35, -0.8), (0.1, 0.9, -2.2)]
    sombre = [(0.2, 9.2, -3.7), (0.4, 6.6, -3.2), (0.4, 3.8, -1.7), (0.2, 1.8, -0.55), (0.7, -0.4, -0.75), (0.3, -2.7, -1.9), (0.0, -5.6, -4.4), (0.2, -8.1, -4.5), (0.4, -8.7, -2.4), (0.2, -6.2, -1.2), (-0.3, -3.0, -0.75), (-0.6, -0.8, 0.5), (0.1, -0.9, 1.75), (1.2, -0.75, 0.85), (1.25, -0.7, -0.85), (0.2, -0.75, -1.95), (-0.9, -0.8, -0.9)]
    for nom, pts, mat, g in (("claire", claire, CL, 3), ("sombre", sombre, SO, 9)):
        c = F.reechantillonne(F.courbe(pts, 700), 700 if F.fin() else 46)
        o.ajoute(nom, F.corde(c, r, poils=0.10, graine=g), mat, vif=70)
        d = c[0] - c[4]
        o.ajoute("embout_" + nom, F.tour([(0.62, -0.9, "v"), (0.80, -0.85), (0.72, -0.2), (0.72, 0.7), (0.84, 0.95, "v"), (0.5, 1.35), (0, 1.5)], n=None if F.fin() else 8).matrice(F.vers(d), c[0]), CU_V, vif=48)
    # un seul fil de lumière, qui passe par les deux
    t = np.linspace(0, 1, 260)
    q = np.stack([1.62 * np.cos(t * TAU * 2.5) * (1 + 0.0 * t) + 0.25, -0.1 + 1.5 * (t - 0.5), 2.05 * np.sin(t * TAU * 2.5)], 1)
    o.ajoute("fil", F.tube(q, 0.085, n=None if F.fin() else 3), lum("fil_jumeau", NACRE, 5.0), vif=80)


# ---- les battements des boss ----------------------------------------------------------------------------------------------------------
def coeur(p, k=1.0):
    """Un cœur d'organe, à peine redressé : deux lobes, une pointe tournée, le départ de deux vaisseaux."""
    q = p / k
    d = Q.union(Q.ellipse(q, (0.15, -1.15, 1.05), (1.55, 1.62, 1.75)), Q.ellipse(q, (0.0, 1.20, 1.20), (1.45, 1.55, 1.65)), 0.55)
    d = Q.union(d, Q.chaine(q, np.array([(0.1, 0.0, 0.2), (0.15, 0.15, -1.6), (0.1, 0.55, -3.15)]), (2.05, 1.45, 0.42), 0.4), 0.7)
    a = Q.chaine(q, np.array([(-0.1, -0.35, 2.0), (-0.1, -0.15, 3.3), (0.0, 0.75, 4.15), (0.1, 1.75, 3.95)]), (0.78, 0.66, 0.60, 0.56), 0.3)
    b = Q.chaine(q, np.array([(-0.3, 0.75, 2.2), (-0.45, 1.6, 3.0), (-0.5, 2.5, 3.2)]), (0.58, 0.50, 0.46), 0.3)
    c = Q.chaine(q, np.array([(-0.2, -1.3, 2.3), (-0.25, -1.75, 3.2), (-0.3, -2.0, 3.9)]), (0.52, 0.44, 0.40), 0.3)
    d = Q.union(Q.union(Q.union(d, a, 0.45), b, 0.40), c, 0.40)
    for t, u, r in (((0.0, 0.75, 4.15), (0.1, 2.1, 3.88), 0.33), ((-0.45, 1.6, 3.0), (-0.52, 2.85, 3.26), 0.27), ((-0.25, -1.75, 3.2), (-0.32, -2.1, 4.2), 0.22)):    # vaisseaux ouverts
        d = Q.moins(d, Q.cone(q, np.array(t), np.array(u), r, r), 0.08)
    # le sillon entre les deux chambres
    s = Q.chaine(q, np.array([(1.75, 0.05, 2.1), (2.15, 0.20, 0.6), (1.85, 0.35, -1.0), (1.0, 0.55, -2.5)]), (0.16, 0.20, 0.17, 0.10), 0.2)
    return Q.moins(d, s, 0.35) * k


def nid(o, R, z, nom, matieres, n=30, ep=0.10, graine=0):
    """Un nid de fils : des anneaux lâches, jamais fermés, dont les bouts dépassent."""
    g = np.random.default_rng(graine)
    par = [[] for _ in matieres]
    n = n if F.fin() else max(6, n // 3)
    for k in range(n):
        a0, L = g.uniform(0, TAU), g.uniform(2.6, 5.6)
        t = np.linspace(0, 1, 60 if F.fin() else 10)
        a = a0 + L * t
        r = R * (g.uniform(0.74, 1.06) + 0.06 * np.sin(a * 2 + k)) * (1 + 0.16 * np.clip(np.abs(t - 0.5) * 2 - 0.72, 0, 1) * 3)
        h = z + g.uniform(-0.55, 0.65) * R * 0.30 + 0.12 * R * np.sin(a * 1.5 + g.uniform(0, 6)) + 0.12 * R * np.clip(np.abs(t - 0.5) * 2 - 0.75, 0, 1) * 4
        c = np.stack([r * np.cos(a), r * np.sin(a), h], 1)
        par[k % len(matieres)].append(F.tube(c, ep * g.uniform(0.7, 1.35) * (1 if F.fin() else 1.7), n=7 if F.fin() else 3))
    for i, (l, m) in enumerate(zip(par, matieres)):
        o.ajoute(f"{nom}{i}", F.reunit(l), m, vif=80)


def ondes(o, n, R, z, c, force=6.0, pas=1.12, penche=-13):
    """Un, deux ou trois anneaux de lumière : on compte la force du battement sans lire."""
    for k in range(n):
        r = R + pas * k
        t = np.linspace(0, TAU, 200, endpoint=False)
        e = 0.105 - 0.016 * k
        o.ajoute(f"onde{k}", F.tube(np.stack([r * np.cos(t), r * np.sin(t), z + 0 * t], 1), e, ferme=True, n=None if F.fin() else 3).tourne("y", penche * -1, (0, 0, z)), lum(f"onde{k}", c, force - 1.1 * k), vif=80, flotte=True)


HERBE = ("fil_chanvre", M.corde, dict(clair=(0.40, 0.29, 0.155), sombre=(0.13, 0.082, 0.040), graine=6))
FILC = ("fil_cuivre", M.metal, dict(sombre=M.CUIVRE[0], moyen=M.CUIVRE[1], poli=M.CUIVRE[2], graine=6, use=0.7, oxy=0.0, rug=0.34))


@recette("beat_faint", 9.5, az=22, el=16)
def beat_faint(o):
    """Battement faible : un petit cœur de rouille, encore tiède. Un seul anneau."""
    k = 0.86
    f = lambda p: coeur(p, k)
    fente = lambda p: cellules(p + 0.3 * fbm(p, 1.3, 2, 3)[..., None], 1.9, 4)
    m = Q.volume(f, (-2.6, -3.2, -3.4), (2.6, 3.2, 4.6), pas=0.062 if F.fin() else None, relief=lambda p: 0.05 * fbm(p, 0.7, 4, 3) - 0.10 * lisse(cretes(p, 0.9, 3, 4), 0.70, 0.94) - 0.11 * lisse(fente(p)[1] - fente(p)[0], 0.055, 0.0))
    d1, d2, _ = fente(m.v)
    m.att["chaud"] = lisse(d2 - d1, 0.050, 0.008) * lisse(m.v[:, 2], 2.2, 0.6)
    o.ajoute("coeur", m, ("rouille_coeur", rouille_chaude, dict(graine=4, force=1.15)), vif=50)
    nid(o, 2.75, -2.35, "nid", (HERBE, LAINE("laine_indigo", (0.058, 0.088, 0.175), 5)), 30, 0.085, 3)
    ondes(o, 1, 4.1, 0.1, BRAISE, 6.0)


@recette("beat_deep", 11.5, az=22, el=16, force=1.05)
def beat_deep(o):
    """Battement sourd : un cœur de bronze, cousu de braise. Deux anneaux."""
    BR = ("bronze_coeur", bronze_cousu, dict(graine=5))
    m = Q.volume(coeur, (-3.0, -3.6, -3.9), (3.0, 3.6, 5.2), pas=0.070 if F.fin() else None, relief=lambda p: 0.030 * fbm(p, 1.0, 4, 6) - 0.09 * couture(p) - 0.05 * lisse(cretes(p, 1.6, 3, 9), 0.76, 0.95))
    m.att["chaud"] = lisse(couture(m.v), 0.35, 0.85)
    o.ajoute("coeur", m, BR, vif=50)
    # agrafes de cuivre par-dessus la couture
    l = []
    for t in np.linspace(0.06, 0.94, 7):
        q = SILLON(t)
        d = SILLON(min(t + 0.02, 1.0)) - SILLON(max(t - 0.02, 0.0))
        d /= np.linalg.norm(d)
        n = np.array([1.0, 0, 0]) - d * d[0]
        n /= np.linalg.norm(n)
        c = np.cross(n, d)
        q = q + n * 0.20
        l.append(F.tube(F.courbe([q - c * 0.62 - n * 0.34, q - c * 0.50 + n * 0.10, q + n * 0.22, q + c * 0.50 + n * 0.10, q + c * 0.62 - n * 0.34], 26), 0.105, n=None if F.fin() else 3))
    o.ajoute("agrafes", F.reunit(l), CU_V, vif=60)
    nid(o, 3.2, -2.75, "nid", (FILC, HERBE), 34, 0.090, 5)
    ondes(o, 2, 4.6, 0.1, AMBRE, 6.5)


def SILLON(t):
    """Le chemin de la couture sur le devant du cœur."""
    p = np.array([(1.45, -0.10, 2.35), (1.72, 0.12, 1.2), (1.80, 0.25, 0.0), (1.55, 0.40, -1.2), (0.95, 0.60, -2.6)])
    x = np.clip(t, 0, 1) * (len(p) - 1)
    i = int(min(math.floor(x), len(p) - 2))
    return p[i] + (p[i + 1] - p[i]) * (x - i)


def couture(p):
    c = np.array([SILLON(t) for t in np.linspace(0, 1, 40)])
    from scipy.spatial import cKDTree
    d, _ = cKDTree(c).query(p)
    return np.exp(-((d / 0.20) ** 2))


def fente_devant(p, larg=0.15):
    """La fente restée ouverte, vue de face : la profondeur ne compte pas, seulement le chemin."""
    from scipy.spatial import cKDTree
    c = np.array([SILLON(t) for t in np.linspace(0.02, 0.90, 60)])[:, 1:]
    q = np.stack([p[..., 1] + 0.10 * np.sin(p[..., 2] * 5.3) + 0.05 * np.sin(p[..., 2] * 13.0), p[..., 2]], -1)
    d, i = cKDTree(c).query(q.reshape(-1, 2))
    w = larg * np.sin(np.pi * np.clip((i + 2) / 63, 0, 1)) ** 0.7
    return (lisse(d, w + 0.05, w - 0.02)).reshape(p.shape[:-1]) * (p[..., 0] > 0.2)


def bronze_cousu(g, graine=0, force=1.3):
    s = M.metal(g, (0.060, 0.036, 0.016), (0.235, 0.140, 0.052), (0.74, 0.50, 0.23), M.VERDET, graine, 0.55, 0.85, 0.62, 0.34)
    e = g.att("chaud")
    s["couleur"] = g.mel(s["couleur"], (0.05, 0.006, 0.0), e.lisse(0.2, 0.7))
    s["metal"] = g.mel(s["metal"], 0.0, e.lisse(0.2, 0.7))
    s["lueur"], s["force"] = g.mel((1.0, 0.09, 0.0), (1.0, 0.36, 0.02), e.lisse(0.5, 1.0)), e.lisse(0.20, 0.85) * force
    return s


def os_dore(g, graine=0):
    """Vieil os : miel dans les creux, clair sur les bosses, et une lumière de nacre au fond de la seule fente restée ouverte."""
    s = M.ivoire(g, graine=graine, clair=(0.56, 0.44, 0.28), sombre=(0.255, 0.165, 0.085), lignes=0.8)
    e = g.att("chaud")
    s["couleur"] = g.mel(s["couleur"], (0.02, 0.08, 0.12), e.lisse(0.2, 0.7))
    s["lueur"], s["force"] = g.mel((0.02, 0.42, 0.90), (0.30, 0.80, 1.0), e.lisse(0.5, 1.0)), e.lisse(0.15, 0.85) * 1.45
    return s


@recette("beat_great", 14.5, az=22, el=14, force=1.05)
def beat_great(o):
    """Grand battement : un cœur d'os, ressoudé à l'or partout où il s'est fendu, sauf une fois. Trois anneaux."""
    k = 1.14
    OR_ = ("or_battement", M.orfevre, dict(graine=6))
    f = lambda p: coeur(p, k)
    jeu = lambda p: cellules(p + 0.35 * np.stack([fbm(p, 1.7, 2, 5 + i) for i in range(3)], -1), 2.7, 11)
    veine = lambda p: (lambda d1, d2, _: (d2 - d1) * 2.7 * 0.55)(*jeu(p))
    m = Q.volume(f, (-3.6, -4.4, -4.8), (3.6, 4.4, 6.0), pas=0.078 if F.fin() else None, relief=lambda p: 0.030 * fbm(p, 1.1, 4, 6) - 0.06 * lisse(cretes(p, 1.4, 3, 9), 0.76, 0.95) - 0.34 * fente_devant(p / k))
    m.att["chaud"] = fente_devant(m.v / k, 0.16)
    o.ajoute("os", m, ("os_battement", os_dore, dict(graine=5)), vif=44)
    # l'or coulé dans les fentes : il déborde un peu, comme une soudure
    if F.fin():
        o.ajoute("soudure", Q.volume(lambda p: np.maximum(np.maximum(np.abs(f(p) + 0.03) - 0.105, veine(p) + 0.05 * fbm(p, 0.6, 3, 2) - 0.105), fente_devant(p / k, 0.24) - 0.5), (-3.6, -4.4, -4.8), (3.6, 4.4, 6.0), pas=0.060), OR_, vif=60)
    # trois viroles d'orfèvre tiennent les vaisseaux
    l = []
    for c, d, r in (((0.06, 1.55, 4.02), (0.12, 1.0, -0.18), 0.62), ((-0.48, 2.25, 3.13), (-0.05, 1.0, 0.18), 0.52), ((-0.28, -1.92, 3.62), (-0.05, -0.32, 0.95), 0.47)):
        t = np.linspace(0, TAU, 60, endpoint=False)
        for e in (0.0, 0.26):
            q = np.stack([r * np.cos(t), r * np.sin(t), 0 * t + e], 1) @ F.vers(d).T + np.array(c)
            l.append(F.tube(q * k, 0.135, ferme=True, n=None if F.fin() else 3))
    o.ajoute("viroles", F.reunit(l), OR_, vif=60)
    nid(o, 3.7, -4.95, "nid", (OR_, ("fil_ivoire", M.corde, dict(clair=(0.62, 0.52, 0.36), sombre=(0.28, 0.20, 0.11), graine=4))), 38, 0.095, 9)
    ondes(o, 3, 5.0, 0.0, NACRE, 6.5, 1.0)
