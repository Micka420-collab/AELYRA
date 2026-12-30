"""Plats et boissons. Toujours posés à plat sur un support : c'est ce qui les distingue d'une fiole."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cretes, fbm, lisse
from .communs import Paroi, TAU, cerclage, cordelette
from .table import cuillere, entailles, herbes, linge, miche, planche, recipient, surface, tourne_main

LIN_ECRU = ("lin_ecru", M.toile, dict(graine=2, rayures=((0.105, 0.030, 0.024), 4.2, 0.10)))
BOIS_CLAIR = ("bois_clair", M.bois, dict(clair=(0.30, 0.175, 0.080), sombre=(0.105, 0.054, 0.024), graine=6, sens="x", cerne=0.30, huile=0.4))
BOIS_SOMBRE = ("bois_sombre", M.bois, dict(graine=5, sens="x", cerne=0.30, huile=0.5))
CUIVRE_1 = ("cuivre", M.cuivre, dict(graine=3, oxy=0.45))
CUIVRE_VERT = ("cuivre_vert", M.cuivre, dict(graine=8, oxy=0.85))
NAVET = ("navet_cuit", C.legume, dict(clair=(0.92, 0.72, 0.36), sombre=(0.66, 0.40, 0.14), graine=3, rayures=0.3, luisant=0.8, roti=0.35))
CAROTTE = ("racine_rouge", C.legume, dict(clair=(0.90, 0.25, 0.030), sombre=(0.52, 0.10, 0.012), graine=4, rayures=0.4, luisant=0.8, roti=0.15))
CHAIR = ("chair_poisson", C.fromage, dict(clair=(0.93, 0.80, 0.64), sombre=(0.70, 0.46, 0.28), graine=5))


def bruit_doux(k, ech, graine):
    return lambda p: k * fbm(p, ech, 4, graine)


def tas(o, nom, n, fabrique, matiere, rayon, z, graine=0, serre=1.0):
    """Morceaux posés au hasard dans un plat rond, sans se recouvrir trop."""
    g = np.random.default_rng(graine)
    pos = F.seme(n, graine, lambda q: rayon * q.uniform(0, 1) ** 0.5 * np.array([math.cos(a := q.uniform(0, TAU)), math.sin(a)]), distance=serre)
    r = []
    for x, y in pos:
        m = fabrique(g)
        m.tourne("x", g.uniform(-22, 22)).tourne("y", g.uniform(-22, 22)).tourne("z", g.uniform(0, 360)).bouge(x, y, z(x, y) if callable(z) else z + g.uniform(-0.1, 0.15))
        r.append(m)
    return o.ajoute(nom, F.reunit(r), matiere, vif=50)


def de(cote, graine, k=0.10):
    """Morceau coupé au couteau : un pavé de travers, arêtes douces."""
    return lambda g: F.pave(np.array(cote) * g.uniform(0.8, 1.2, 3), 0.22 * min(cote), relief=bruit_doux(k * min(cote), 0.8 * min(cote), graine + int(g.integers(50))))


def rondelle(r, e, graine):
    return lambda g: F.tour([(0, 0), (r * 0.94, 0, "v"), (r, 0.12 * e), (r, 0.88 * e), (r * 0.94, e, "v"), (0, e)], section=lambda a, s=g.uniform(0, 6): 1 + 0.05 * np.sin(2 * a + s) + 0.03 * np.sin(3 * a + 2 * s), relief=lambda t, s, q, z: 0.03 * fbm(np.stack([q * np.cos(t), q * np.sin(t), z], -1), 0.6, 3, graine) - 0.035 * np.exp(-((q - 0.55 * r) / 0.05) ** 2) * (z > 0.5 * e)).bouge(0, 0, -e / 2)


def moule(ouverture=34, long=4.6, graine=0):
    """Moule ouverte : deux valves. L'attribut `dedans` marque la nacre."""
    def valve(s):
        def f(u, v):
            t = np.clip(u, 0, 1)
            w = 0.245 * long * np.sin(np.pi * t ** 0.62) ** 0.62
            a = (v - 0.5) * math.pi
            prof = 0.17 * long * np.sin(np.pi * t ** 0.7) ** 0.6
            x = (t - 0.5) * long
            y = w * np.sin(a) + 0.10 * long * t ** 2
            z = prof * np.cos(a)
            if F.fin():
                z = z + 0.022 * np.sin(t * 60) * np.cos(a) ** 0.5
            return np.stack([x, y, z], -1)
        m = F.nappe(f, 60 if F.fin() else 6, 36 if F.fin() else 5)
        n = len(m.v)
        k = F.epaissit(m, 0.10)
        haut = m.normales()[n // 2, 2] > 0
        k.att["dedans"] = np.concatenate([np.zeros(n), np.ones(n)]) if haut else np.concatenate([np.ones(n), np.zeros(n)])
        k.tourne("y", 0)
        return k.tourne("x", 0).tourne("y", -s * ouverture / 2, (-long / 2, 0, 0)) if s > 0 else k.taille((1, 1, -1)).tourne("y", ouverture / 2, (-long / 2, 0, 0))
    return F.reunit([valve(1), valve(-1)])


@recette("warm_broth", 17.0, az=30, el=33)
def warm_broth(o):
    """Bouillon d'Ambre : peu commun. Un bol de grès cerclé d'un cuivre, une feuille de nervurier infuse encore."""
    ext = [(0, 0.55), (2.5, 0.5, "v"), (2.65, 0.0, "v"), (3.5, 0.0, "v"), (3.75, 0.65), (5.4, 1.7), (6.7, 3.6), (7.05, 5.4), (7.10, 6.2)]
    p, ded, sec = recipient(o, ext, 0.42, ("gres_bol", C_gres, dict(graine=3, limite=1.9)), 4.95, ("bouillon_ambre", C.bouillon, dict(clair=(0.80, 0.245, 0.018), sombre=(0.27, 0.052, 0.004), graine=2, yeux=0.75)), houle=0.05, graine=3)
    cerclage(o, p, 4.15, 0.60, 0.15, graine=4, matiere=CUIVRE_1, angle=2.9)
    g = np.random.default_rng(3)
    tas(o, "racines", 5, rondelle(1.05, 0.42, 3), CAROTTE, 4.3, 4.95, 12, 2.3)
    tas(o, "navets", 4, de((1.35, 1.2, 1.1), 5), NAVET, 4.4, 4.92, 21, 2.4)
    from .potions import feuille_nervurier
    f = feuille_nervurier(5.4, 1.35, 0.05, 0.22).tourne("z", 128).bouge(0.4, -0.3, 5.02)
    o.ajoute("feuille", f, ("laurier", M.feuille, dict(clair=(0.20, 0.27, 0.035), sombre=(0.055, 0.095, 0.012), luisant=0.8)), vif=80)
    herbes(o, [(4.5 * math.sqrt(g.uniform()) * math.cos(a), 4.5 * math.sqrt(g.uniform()) * math.sin(a), 5.05) for a in g.uniform(0, TAU, 14 if F.fin() else 6)], taille=0.42, graine=5)
    cuillere(o, (-1.6, 2.9, 4.4), (3.4, 11.4, 9.6), BOIS_CLAIR, larg=3.6, creux=0.8, haut=(0.25, -0.5, 1), courbe=0.7)


def C_gres(g, graine=0, limite=None, email=(0.030, 0.085, 0.095), clair=(0.12, 0.24, 0.24), engobe=None, **k):
    """Grès émaillé. `engobe` : couleur posée là où l'attribut `motif` vaut 1."""
    s = M.gres(g, email=email, clair=clair, limite=limite, graine=graine, **k)
    if engobe:
        p = g.pos()
        m = (g.att("motif") + (g.bruit(p, 0.25, 4, 0.65, 0, graine + 40) - 0.5) * 0.5).lisse(0.42, 0.58)
        s["couleur"] = g.mel(s["couleur"], g.mel(tuple(x * 0.7 for x in engobe), engobe, g.bruit(p, 0.7, 4, 0.6, 0, graine + 41)), m)
    return s


@recette("quay_stew", 19.0, az=30, el=32)
def quay_stew(o):
    """Ragoût du quai : commun. Une cocotte de terre à deux oreilles, du poisson, des moules, du navet."""
    ext = [(0, 0.35), (3.6, 0.1), (4.7, 0.0), (5.9, 0.6), (7.2, 2.4), (7.45, 4.2), (7.05, 5.8), (7.0, 6.3), (7.35, 6.85)]
    terre = ("terre_noire", C_gres, dict(graine=7, email=(0.050, 0.024, 0.014), clair=(0.155, 0.070, 0.036), limite=1.5))
    p, ded, sec = recipient(o, ext, 0.5, terre, 5.55, ("ragout", C.bouillon, dict(clair=(0.62, 0.165, 0.030), sombre=(0.21, 0.040, 0.008), graine=4, trouble=0.8, ech=0.5)), houle=0.22, graine=6, bombe=0.35)
    for s in (-1, 1):
        c = F.courbe([(1.9, s * 6.9, 4.7), (1.5, s * 8.6, 5.25), (0, s * 9.25, 5.45), (-1.5, s * 8.6, 5.25), (-1.9, s * 6.9, 4.7)], 80)
        o.ajoute(f"oreille{s}", F.tube(c, lambda t: 0.55 + 0.25 * np.abs(2 * t - 1) ** 3, aplati=1.35), terre, vif=60)
    dome = lambda x, y: 5.75 + 0.35 * (1 - (x * x + y * y) / 36)
    tas(o, "poisson", 6, de((2.5, 1.9, 1.4), 7, 0.16), CHAIR, 4.7, dome, 33, 2.6)
    tas(o, "navets", 6, de((1.5, 1.4, 1.3), 8), NAVET, 5.2, dome, 44, 2.2)
    tas(o, "racines", 4, rondelle(1.0, 0.55, 3), CAROTTE, 5.0, dome, 57, 2.4)
    for k, (x, y, a, r) in enumerate(((2.9, -2.4, 40, -30), (-1.6, -3.4, 160, 25), (1.2, 3.6, -70, -20))):
        m = moule(38, 4.7).tourne("x", r).tourne("y", -30).tourne("z", a).bouge(x, y, 6.75)
        o.ajoute(f"moule{k}", m, ("moule", C.coque, dict(graine=k)), vif=60)
        o.ajoute(f"chair{k}", F.boule((1.15, 0.62, 0.42), relief=bruit_doux(0.10, 0.6, k)).tourne("x", r).tourne("y", -30).tourne("z", a).bouge(x + 0.1, y, 6.72), ("chair_moule", C.beurre, dict(clair=(0.92, 0.50, 0.13), sombre=(0.62, 0.24, 0.040))), vif=60)
    g = np.random.default_rng(8)
    herbes(o, [(x, y, dome(x, y) + 0.75) for x, y in (g.uniform(-4, 4, 2) for _ in range(20 if F.fin() else 6))], taille=0.5, graine=6)
    cuillere(o, (-1.0, 0.6, 4.6), (-7.6, 6.8, 13.6), BOIS_CLAIR, larg=4.0, creux=0.9, haut=(0.8, 0.3, 0.6), courbe=0.5)


@recette("keel_pie", 22.0, az=20, el=33)
def keel_pie(o):
    """Tourte de quille : peu commun. Le décor de pâte dessine une quille et ses membrures ; une part est déjà partie."""
    R, H = 8.6, 5.6
    a0, a1 = math.radians(-2), math.radians(46)

    def dehors(p):
        r = np.hypot(p[..., 0], p[..., 1])
        a = np.arctan2(p[..., 1], p[..., 0])
        cote = r - (R - 0.9 + 0.17 * p[..., 2])
        dome = p[..., 2] - (H + 1.05 * np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1)))
        d = Q.inter(Q.inter(cote, dome, 0.5), -p[..., 2], 0.35)
        # le bord pincé, comme une corde
        t = Q.longueur(np.stack([r - (R + 0.05), (p[..., 2] - H - 0.05) * 1.15], -1)) - (0.72 + 0.20 * np.sin(a * 26 + (r - R) * 1.6))
        return Q.union(d, t * 0.8, 0.25)

    def part(p, m=0.0):  # négatif dans la part manquante
        x, y = p[..., 0] + 0.35, p[..., 1] + 0.15
        d0 = -(x * math.sin(a0) * -1 + y * math.cos(a0))
        d1 = x * math.sin(a1) * -1 + y * math.cos(a1)
        return np.maximum(d0, d1) + m

    dedans = lambda p: Q.inter(dehors(p) + 0.75, 0.62 - p[..., 2], 0.3)
    croute = Q.volume(lambda p: np.maximum(np.maximum(dehors(p), -dedans(p)), -part(p)), (-R - 1.2, -R - 1.2, -0.2), (R + 1.2, R + 1.2, H + 2.2), pas=0.115)
    x, y, z = croute.v.T
    n = croute.normales()
    haut = lisse(n[:, 2], 0.25, 0.6) * (np.hypot(x, y) < R - 0.7) * (z > H - 0.4) * (dehors(croute.v) > -0.15)
    # quille et membrures en pâte rapportée
    u = x * math.cos(0.42) - y * math.sin(0.42)
    w = x * math.sin(0.42) + y * math.cos(0.42)
    deco = np.exp(-((w) / 0.42) ** 6) * (np.abs(u) < 6.6)
    for k in range(6):
        u0 = -5.4 + k * 2.15
        for s in (-1, 1):
            if k == 5 and s > 0:
                continue
            c = u - (u0 + 0.10 * w * s * np.abs(w) * 0.9)
            deco = np.maximum(deco, np.exp(-(c / 0.30) ** 6) * (s * w > 0) * (np.hypot(x, y) < R - 1.25))
    croute.gonfle(0.42 * deco * haut + (0.07 * fbm(croute.v, 1.4, 4, 5) if F.fin() else 0))
    Q.boite(croute)
    croute.att["ouvert"] = np.clip(lisse(part(croute.v), 0.10, 0.0) * lisse(dehors(croute.v), -0.04, -0.16), 0, 1)
    o.ajoute("croute", croute, ("croute_tourte", C.croute, dict(graine=7, z=(0, 7.5), cuit=0.42, farine=0.05, lustre=0.75, cloques=0.5)), vif=60)
    def farce(p):
        d = np.maximum(dedans(p) - 0.03, -part(p, -0.10 + 0.0))
        return d
    f = Q.volume(farce, (-R, -R, 0.2), (R, R, H + 1.5), pas=0.12)
    if F.fin():
        g = lisse(part(f.v), 0.35, 0.0)
        c1, c2, idc = cellules_(f.v, 1.25, 4)
        f.gonfle(g * (0.34 * (0.55 - c1) + 0.10 * fbm(f.v, 0.5, 3, 4)))
        f.att["morceau"], f.att["bord"] = idc, np.clip((c2 - c1) * 3.2, 0, 1)
    o.ajoute("farce", f, ("farce", farce_mat, dict(graine=2)), vif=60)
    cercle = Paroi([(R - 0.88, 0.1), (R - 0.35, 3.2)])
    b0, b1 = a1 + 0.06, TAU + a0 - 0.06
    def bande(u_, v_):
        a = b0 + v_ * (b1 - b0)
        q = u_ * 2 - 1
        return cercle.point(a, 1.55 + q * 0.85, 0.10 + (0.35 + 0.65 * np.sqrt(np.clip(1 - np.abs(q) ** 3.5, 0, 1))) * 0.20)
    m = F.nappe(bande, 26 if F.fin() else 3, 420 if F.fin() else 22)
    if ((m.normales()[:, :2] * m.v[:, :2]).sum(1)).mean() < 0:
        m.retourne()
    o.ajoute("cerclage", m, CUIVRE_1, vif=50)
    planche(o, (22.5, 19.5, 1.3), z=-0.02, coins=8.5, graine=5, trou=False, matiere=BOIS_SOMBRE)


def cellules_(p, ech, graine):
    from ..atelier.bruits import cellules
    return cellules(p, ech, graine)


def farce_mat(g, graine=0):
    """Farce de poisson, de navet et de racine dans une sauce épaisse."""
    p = g.pos()
    i, b = g.att("morceau"), g.att("bord")
    c = g.rampe(i, [(0.0, (0.94, 0.80, 0.62)), (0.34, (0.92, 0.68, 0.32)), (0.36, (0.80, 0.22, 0.030)), (0.55, (0.82, 0.26, 0.035)), (0.57, (0.95, 0.84, 0.68)), (0.84, (0.93, 0.76, 0.50)), (0.86, (0.24, 0.36, 0.06)), (1.0, (0.20, 0.32, 0.05))], "CONSTANT")
    c = c * g.bruit(p, 0.35, 4, 0.6, 0, graine).borne(0.25, 0.75, 0.62, 1.12)
    sauce = g.mel((0.60, 0.30, 0.085), (0.88, 0.62, 0.28), g.bruit(p, 0.6, 4, 0.6, 0, graine + 2).lisse(0.35, 0.65))
    c = g.mel(sauce, c, b.lisse(0.10, 0.55))
    c = g.mel(c, (0.16, 0.055, 0.014), M.crasse(g, p, graine, 0.36, 0.5) * 0.6)
    return dict(couleur=c, rug=0.30, relief=(g.bruit(p, 0.12, 3, 0.6, 0, graine) - 0.5) * 0.03, sss=0.45, sss_rayon=0.2, sss_teinte=(1.0, 0.55, 0.28), vernis=0.8, vernis_rug=0.10)


@recette("storm_tea", 13.5, az=34, el=24)
def storm_tea(o):
    """Thé d'orage : peu commun. Une tasse haute à anse, l'éclair de lait ne se mélange jamais."""
    bleu = ("gres_orage", C_gres, dict(graine=9, email=(0.018, 0.026, 0.062), clair=(0.085, 0.120, 0.235), limite=2.2, moucheté=0.7, engobe=(0.70, 0.76, 0.86)))
    s_ = [(0, 0.35), (2.6, 0.30, "v"), (2.7, 0.0, "v"), (3.3, 0.0, "v"), (3.7, 0.45), (5.6, 1.05), (6.4, 1.75)]
    sv, _, _ = verre_et_liquide_(s_, 0.34)
    o.ajoute("soucoupe", F.tour(sv, section=tourne_main(graine=2)), bleu, vif=60)
    ext = [(0, 0.95), (1.9, 0.90, "v"), (2.0, 0.62, "v"), (2.6, 0.62, "v"), (2.85, 1.05), (3.5, 2.6), (3.85, 5.2), (3.95, 7.6), (4.12, 8.3)]
    p, ded, sec = recipient(o, ext, 0.34, bleu, 7.2, ("the_orage", the_mat, dict(graine=4)), section=tourne_main(0.010, 4), graine=8)
    t = o.pieces[-2].m
    t.att["motif"] = lisse(eclair_relief(np.arctan2(t.v[:, 1], t.v[:, 0]) - 0.35, t.v[:, 2]), 0.2, 0.8) * (np.hypot(t.v[:, 0], t.v[:, 1]) > np.interp(t.v[:, 2], ded[:, 1], ded[:, 0]) + 0.15)
    # l'anse : une oreille verticale
    c = F.courbe([(0, 3.72, 6.9), (0, 5.0, 7.5), (0, 6.35, 6.7), (0, 6.35, 5.0), (0, 5.2, 3.6), (0, 3.45, 2.9)], 120)
    m = F.tube(c, lambda t: 0.46 + 0.16 * np.abs(2 * t - 1) ** 3, section=lambda a: 1 + 0.12 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.35) ** 2), aplati=1.35, haut=(1, 0, 0))
    o.ajoute("anse", m, bleu, vif=60)
    cerclage(o, p, 2.75, 0.55, 0.14, graine=6, matiere=CUIVRE_1, angle=2.9)
    from .potions import feuille_nervurier
    o.ajoute("biscuit", F.tour([(0, 0), (1.45, 0, "v"), (1.55, 0.2), (1.45, 0.42, "v"), (0, 0.46)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.4, 3, 2) - 0.05 * np.exp(-((r - 1.05) / 0.07) ** 2) * (z > 0.3)).tourne("x", -16).tourne("z", 30).bouge(4.35, -2.55, 1.72), ("biscuit", C.croute, dict(graine=3, z=(1.2, 2.6), farine=0.25, cuit=0.30)), vif=60)


def eclair_relief(t, z):
    from ..atelier.motifs import lit
    a = (t + math.pi) % TAU - math.pi
    return lit("storm", a * 3.8 / 2.25, (z - 5.45) / 2.25)


def verre_et_liquide_(ext, e):
    from .communs import verre_et_liquide
    return verre_et_liquide(ext, e, 1e9, 1.2, 0.8)


def the_mat(g, graine=0):
    """Thé d'un bleu d'encre, traversé d'un éclair de lait."""
    p = g.pos()
    v = g.bruit(p, 1.6, 4, 0.55, 1.0, graine)
    c = g.mel((0.012, 0.018, 0.075), (0.050, 0.085, 0.260), v.lisse(0.35, 0.68))
    q = p + g.bruit3(p, 1.1, 3, graine) * 1.3
    z = ((q.x * 0.9 + (((q.y * 0.9).frac() - 0.5).abs() - 0.25) * 1.5)).abs()
    e = z.lisse(0.17, 0.05) * p.long().lisse(8.3, 7.6)
    c = g.mel(c, (0.74, 0.80, 0.95), e)
    m = g.cellules(p, 0.55).lisse(0.10, 0.06) * g.bruit(p, 1.0, 2, 0.5, 0, 3).lisse(0.55, 0.62)
    c = g.mel(c, (0.45, 0.60, 0.95), m * 0.7)
    return dict(couleur=c, rug=0.05, relief=m * 0.02, sss=0.4, sss_rayon=0.25, sss_teinte=(0.4, 0.55, 1.0), vernis=1.0, vernis_rug=0.02, lueur=(0.35, 0.50, 1.0), force=e * 0.12)


@recette("field_ration", 19.0, az=30, el=33)
def field_ration(o):
    """Ration des Veilleurs : commune. Deux galettes ficelées, une bande de viande séchée, un coin de fromage, dans une toile cirée."""
    def galette(z, r, gr):
        n = 5
        def f(p):
            d = Q.pave(p, (0, 0, z), (7.4, 7.4, 1.35), 0.42)
            return d + 0.05 * np.sin(p[..., 0] * 1.3 + gr)
        m = Q.volume(f, (-4, -4, z - 1), (4, 4, z + 1), pas=0.085)
        x, y = m.v[:, 0], m.v[:, 1]
        trous = np.zeros(len(x))
        for i in range(n):
            for j in range(n):
                trous = np.maximum(trous, np.exp(-(((x - (i - 2) * 1.32) ** 2 + (y - (j - 2) * 1.32) ** 2) / 0.030)))
        m.gonfle((0.06 * fbm(m.v, 0.9, 4, gr) - 0.26 * trous * (np.abs(m.v[:, 2] - z) > 0.4)) if F.fin() else 0 * x)
        Q.boite(m)
        return m.tourne("z", r)
    bis = ("galette", C.croute, dict(graine=9, z=(-1.5, 6), farine=0.30, cuit=0.26, cloques=0.8))
    for k, (z, r) in enumerate(((0.95, 8), (2.35, -5), (3.75, 3))):
        o.ajoute(f"galette{k}", galette(z, r, k).bouge(-1.4, -1.2, 0), bis, vif=60)
    # ficelle en croix
    for k, ax in enumerate((0, 1)):
        d = 3.86
        t = [(-d, 0.25), (-d, 2.4), (-d, 4.35), (-d + 0.7, 4.62), (0, 4.60), (d - 0.7, 4.62), (d, 4.35), (d, 2.4), (d, 0.25)]
        c = np.array([(a, 0.12 * math.sin(a), z) if ax == 0 else (0.15 * math.sin(a), a, z + 0.05) for a, z in t]) + [-1.4, -1.2, 0]
        o.ajoute(f"ficelle{k}", F.corde(F.courbe(c, 220), 0.15, poils=0.08, graine=k), ("ficelle", M.corde, {}))
    b = 0.15
    for k, s in enumerate((-1, 1)):
        bo = F.courbe([(-1.4, -1.2, 4.75), (-1.0, -1.2 + s * 0.9, 5.25), (-0.5, -1.2 + s * 1.7, 5.05), (-0.7, -1.2 + s * 1.5, 4.80), (-1.3, -1.2 + s * 0.2, 4.85)], 80)
        o.ajoute(f"boucle{k}", F.corde(bo, b, poils=0.08, graine=5 + k), ("ficelle", M.corde, {}))
        o.ajoute(f"bout{k}", F.corde(F.courbe([(-1.4, -1.2, 4.85), (-0.2, -1.2 + s * 0.6, 4.95), (0.9, -1.2 + s * 1.3, 4.80), (1.5, -1.2 + s * 1.5, 4.70)], 70), b, poils=0.12, graine=8 + k), ("ficelle", M.corde, {}))
    # viande séchée : deux lanières torses
    for k, (x, y, a, l) in enumerate(((4.1, -0.6, 82, 7.4), (5.1, -1.2, 97, 6.4))):
        def f(u, v, k=k, l=l):
            s = 2 * v - 1
            w = 0.95 * (1 + 0.16 * np.sin(u * 9 + k)) * np.minimum(1, 6 * np.minimum(u, 1 - u) + 0.35)
            tw = 0.75 * np.sin(u * 3.6 + k)
            return np.stack([(u - 0.5) * l, s * w * np.cos(tw), 0.75 + 0.35 * np.sin(u * 5 + 2 * k) + s * w * np.sin(tw) + 0.12 * np.sin(s * 7 + u * 5)], -1)
        m = F.epaissit(F.nappe(f, 130 if F.fin() else 9, 40 if F.fin() else 4), 0.34)
        if F.fin():
            m.gonfle(lambda p: 0.10 * cretes(p * (0.22, 1, 1), 0.8, 3, 4 + k))
        o.ajoute(f"viande{k}", m.tourne("z", a).bouge(x, y, 0.15 + 0.35 * k), ("viande_sechee", C.viande, dict(clair=(0.34, 0.065, 0.034), sombre=(0.080, 0.015, 0.010), graine=k, jus=0.55, fil=(0.10, 1, 1) if k else (1, 0.10, 1))), vif=70)
    # coin de fromage
    pr = np.array([[0, 0], [5.2, 1.35], [5.2, -1.35]])
    def fr(p):
        d = np.full(p.shape[:-1], -9.0)
        for i in range(3):
            a, c = pr[i], pr[(i + 1) % 3]
            n = np.array([c[1] - a[1], -(c[0] - a[0])]) / np.hypot(*(c - a))
            if n @ (pr.mean(0) - a) > 0:
                n = -n
            d = np.maximum(d, (p[..., 0] - a[0]) * n[0] + (p[..., 1] - a[1]) * n[1])
        return Q.inter(d, np.abs(p[..., 2] - 1.35) - 1.25, 0.22)
    m = Q.volume(fr, (-0.4, -1.8, -0.1), (5.6, 1.8, 2.9), pas=0.07, relief=lambda p: 0.04 * fbm(p, 0.7, 4, 3) - 0.05 * lisse(cretes(p, 0.8, 3, 4), 0.6, 0.9))
    o.ajoute("fromage", m.tourne("z", 165).bouge(2.6, 4.6, 0.12), ("fromage", C.fromage, dict(graine=2)), vif=40)
    pile = lambda p: np.minimum(Q.pave(p, (-1.4, -1.2, 2.3), (7.6, 7.6, 4.3), 0.4), np.minimum(Q.pave(p, (4.5, -0.8, 0.8), (3.0, 7.0, 1.6), 0.4), Q.pave(p, (0.2, 5.3, 1.2), (5.4, 2.9, 2.4), 0.5)))
    linge(o, "field_ration", (17.5, 16.0), pile, centre=(0.6, 0.6), angle=10, z=0.06, serre=0.9, froisse=0.6, graine=6, pas=360, matiere=("toile_ciree", M.toile, dict(clair=(0.215, 0.170, 0.085), sombre=(0.080, 0.058, 0.028), graine=5, maille=0.085, voile=0.1)))


@recette("vigil_feast", 38.0, az=22, el=33)
def vigil_feast(o):
    """Banquet de la veille : rare. Un grand plat de cuivre verdi, une volaille rôtie, la bougie qu'on laisse pour ceux qui rentrent."""
    ov = lambda a: 1 / np.sqrt((np.cos(a) / 0.72) ** 2 + np.sin(a) ** 2)
    s_ = [(0, 0.55), (9.5, 0.50, "v"), (9.8, 0.0, "v"), (11.4, 0.0, "v"), (12.0, 0.5), (14.6, 1.5), (16.2, 2.0), (16.6, 2.3)]
    v, _, _ = verre_et_liquide_(s_, 0.42)
    cu = ("cuivre_plat", M.cuivre, dict(graine=12, oxy=0.75, martele=0.9, use=0.9))
    o.ajoute("plat", F.tour(v, section=ov, relief=lambda t, s, r, z: 0.09 * np.cos(t * 36) * lisse(r, 14.8, 16.2) + 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.6, 3, 4)), cu, vif=50)
    for s in (-1, 1):
        c = F.courbe([(2.6, s * 15.7, 1.9), (2.5, s * 17.8, 3.0), (0, s * 19.0, 3.5), (-2.5, s * 17.8, 3.0), (-2.6, s * 15.7, 1.9)], 90)
        o.ajoute(f"anse{s}", F.tube(c, lambda t: 0.46 + 0.22 * np.abs(2 * t - 1) ** 4), cu, vif=60)
    # la volaille
    def corps(p):
        d = Q.ellipse(p, (0, 0, 5.0), (5.0, 7.0, 4.1))
        d = Q.union(d, Q.ellipse(p, (0.4, -2.2, 6.6), (3.7, 4.3, 3.1)), 1.6)
        for s in (-1, 1):
            d = Q.union(d, Q.chaine(p, np.array([(s * 3.3, 3.2, 4.6), (s * 4.6, 5.6, 4.4), (s * 2.3, 9.0, 6.2)]), (2.3, 1.75, 0.72), 0.4), 0.45)
            d = np.minimum(d, Q.union(Q.boule(p, (s * 2.25 - 0.25, 9.6, 6.5), 0.62), Q.boule(p, (s * 2.25 + 0.35, 9.7, 6.75), 0.55), 0.2))
            d = Q.union(d, Q.chaine(p, np.array([(s * 4.0, -3.6, 5.6), (s * 5.6, -1.6, 4.5), (s * 4.7, 0.9, 4.3)]), (1.35, 1.05, 0.62), 0.3), 0.30)
        return Q.inter(d, 1.0 - p[..., 2], 0.4)
    m = Q.volume(corps, (-7.6, -8.0, 0.7), (7.6, 11.2, 10.6), pas=0.155, relief=lambda p: 0.10 * fbm(p, 1.6, 4, 3) - 0.05 * lisse(cretes(p, 0.8, 3, 5), 0.62, 0.9))
    m.tourne("z", 14).bouge(-1.2, -2.6, 0)
    o.ajoute("volaille", m, ("rotie", rotie_mat, dict(graine=3)), vif=70)
    # os de pilon entourés d'un papier ? non : une ficelle de cuisine
    # garniture : petits navets rôtis, baies d'ambre, herbes, pain
    g = np.random.default_rng(6)
    for k, a in enumerate(np.radians([-62, -38, -14, 12, 118, 141, 166, 192, 214])):
        r = 10.6 * float(ov(np.array([a]))[0]) + 0.5
        t = g.uniform(1.25, 1.6)
        n = F.tour([(0, -t * 0.95), (0.18 * t, -t * 0.80), (t * 0.80, -t * 0.42), (t, 0.05 * t), (t * 0.78, t * 0.62), (0.22 * t, t * 0.80), (0.12 * t, t * 1.02), (0, t * 1.05)], relief=lambda q, s, rr, z: 0.05 * fbm(np.stack([rr * np.cos(q), rr * np.sin(q), z], -1), 0.8, 3, 3))
        n.tourne("x", g.uniform(35, 100)).tourne("z", g.uniform(0, 360)).bouge(r * math.cos(a), r * math.sin(a), 1.65 + 0.8 * t)
        o.ajoute(f"navet{k}", n, ("navet_roti", C.legume, dict(clair=(0.80, 0.50, 0.24), sombre=(0.36, 0.105, 0.115), graine=3, roti=0.75, luisant=0.9)), vif=60)
    ba = []
    for a in np.radians([-50, -26, 28, 48, 60, 128, 152, 178, 236]):
        for _ in range(3):
            r = (10.8 + g.uniform(-0.8, 1.6)) * float(ov(np.array([a]))[0])
            q = a + g.uniform(-0.07, 0.07)
            ba.append(F.boule(float(g.uniform(0.52, 0.74)), centre=(r * math.cos(q), r * math.sin(q), 2.35 + g.uniform(0, 0.8)), densite=0.8))
    o.ajoute("baies", F.reunit(ba), ("baie_ambre", M.sirop, dict(graine=3, clair=(1.0, 0.40, 0.045), sombre=(0.50, 0.085, 0.006), rug=0.10)), vif=80)
    herbes(o, [(r * math.cos(a) * 0.72, r * math.sin(a), 2.2 + g.uniform(0, 1.0)) for r, a in ((g.uniform(9.5, 13.2), g.uniform(0, TAU)) for _ in range(70 if F.fin() else 14))], taille=1.5, graine=9, couleur=((0.13, 0.24, 0.035), (0.035, 0.085, 0.012)))
    # la bougie
    bz = np.array([3.6, 11.0])
    ci = F.tour([(0, 1.0), (1.45, 1.0, "v"), (1.45, 5.6), (1.32, 6.6), (1.05, 6.55), (0.6, 6.15), (0, 6.05)], relief=lambda t, s, r, z: 0.22 * np.maximum(0, np.sin(t * 3 + 1) * np.sin(t * 5)) ** 0.8 * lisse(z, 2.0 + 2.2 * (np.sin(t * 2) + 1), 6.4) * (r > 1.1) + 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 3))
    o.ajoute("bougie", ci.bouge(*bz, 0.4), ("cire_ivoire", M.cire, dict(clair=(0.86, 0.72, 0.48), sombre=(0.60, 0.42, 0.22), graine=3)), vif=70)
    o.ajoute("meche", F.tube(F.courbe([(*bz, 6.3), (bz[0] + 0.05, bz[1], 6.9), (bz[0] + 0.18, bz[1] + 0.05, 7.3)], 30), 0.09), ("meche", M.uni, dict(couleur=(0.012, 0.010, 0.009), rug=0.9)))
    fl = F.tour([(0, 0), (0.34, 0.30), (0.46, 0.80), (0.30, 1.50), (0.10, 2.25), (0, 2.5)])
    fl.v[:, 0] += 0.10 * np.sin(fl.v[:, 2] * 1.4)
    o.ajoute("flamme", fl.bouge(bz[0] + 0.15, bz[1] + 0.03, 6.95), ("flamme", M.lumiere, dict(couleur=(1.0, 0.36, 0.03), coeur=(1.0, 0.74, 0.30), force=5.0)), vif=80, flotte=True)
    s = [((-2.3, 0.0), (2.3, 0.0), 1.0)]
    for x, y, a in ((7.2, -9.2, 25),):
        from .table import entailles as _e
        pain = miche(o, (6.6, 4.9, 3.9), s, 0.42, z=1.6, nom="petit_pain", graine=8, levee=0.28, fosse=0.24, pas=0.10, matiere=("croute_petite", C.croute, dict(graine=5, z=(1.6, 5.6), cuit=0.46, farine=0.35)))
        pain.m.tourne("z", a).bouge(x, y, 0)


def rotie_mat(g, graine=0):
    """Peau rôtie : dorée dans les creux, laquée et brune sur les bosses, quelques éclats d'herbes."""
    p = g.pos()
    n = g.bruit(p, 2.6, 4, 0.55, 0.4, graine) * 0.6 + g.bruit(p, 0.6, 5, 0.62, 0.2, graine + 1) * 0.4
    t = (n - 0.5) * 1.3 + (g.att("courb") - 0.5) * 1.1 + p.z.borne(1.0, 9.5) * 0.35 + 0.30
    c = g.rampe(t.borne(0, 1.1), [(0.0, (0.72, 0.36, 0.105)), (0.35, (0.52, 0.175, 0.030)), (0.65, (0.24, 0.058, 0.011)), (1.0, (0.050, 0.013, 0.006))])
    pores = g.cellules(p + g.bruit3(p, 0.4, 2, graine) * 0.1, 0.30).lisse(0.14, 0.05)
    c = g.mel(c, (0.14, 0.036, 0.009), pores * 0.45)
    h = g.cellules(p, 0.55, sortie="Color").x.lisse(0.90, 0.93) * g.cellules(p, 0.55).lisse(0.17, 0.12)
    c = g.mel(c, (0.055, 0.085, 0.014), h * 0.9)
    c = g.mel(c, (0.030, 0.010, 0.005), M.crasse(g, p, graine, 0.40, 0.5) * 0.7)
    return dict(couleur=c, rug=0.30, relief=pores * -0.035 + h * 0.03 + (n - 0.5) * 0.02, sss=0.30, sss_rayon=0.18, sss_teinte=(1.0, 0.42, 0.18), vernis=0.9, vernis_rug=0.13)


@recette("rib_bread", 24.0, az=32, el=34)
def rib_bread(o):
    """Pain de Nervure : l'entaille dessine une feuille, et la nervure s'arrête avant le bord."""
    s = [((-8.0, 0.25), (6.6, -0.1), 1.0)]
    for k, x in enumerate((-6.2, -3.4, -0.6, 2.2)):
        l = (2.5, 3.3, 3.2, 2.5)[k]
        s.append(((x, 0.75), (x + l * 0.75, 0.75 + l), 0.80))
        if k != 2:
            s.append(((x + 0.5, -0.65), (x + 0.5 + l * 0.75, -0.65 - l), 0.80))
    miche(o, (21.0, 11.5, 8.6), s, 0.78, z=0.35, graine=4, levee=0.55, fosse=0.50, matiere=("croute_nervure", C.croute, dict(graine=4, z=(0.3, 8.6), cuit=0.52, farine=0.50)))
    pain = lambda p: Q.ellipse(p, (0, 0, 3.3), (10.6, 5.9, 3.15))
    linge(o, "rib_bread", (22.5, 15.5), pain, angle=9, z=0.10, serre=0.55, froisse=0.7, matiere=LIN_ECRU, graine=3, pas=380)
