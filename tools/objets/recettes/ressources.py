"""Ressources ramassées et matières données par les bêtes.

L'attache dit la rareté, comme sur le reste : rien pour le commun, un anneau de cuivre pour le peu commun, du cuivre
verdi pour le rare, une partie qui flotte pour le légendaire.
"""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cellules, cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import Paroi, TAU, anneau, cerclage, cordelette, montant, verre_et_liquide
from .cuisine import baie_mat, coulure, nacre, petale
from .garnitures import place
from .ingredients import feuille_simple, grains
from .plats import BOIS_SOMBRE, C_gres, CUIVRE_1, CUIVRE_VERT, bruit_doux, verre_et_liquide_
from .potions import AMBRE, braise_mat, corne
from .table import tourne_main

FICELLE = ("ficelle", M.corde, {})
MEMOIRE = dict(couleur=(0.52, 0.34, 1.0), coeur=(0.86, 0.76, 1.0))


def boucle(o, nom, centre, rayon, normale=(1, 0, 0), matiere=CUIVRE_1, r=0.20, phase=0.4):
    """Anneau de fil : deux bouts qui se croisent, jamais fermés tout à fait."""
    t = np.linspace(0, TAU * 1.10, 150)
    k = rayon * (1 + 0.05 * (t / TAU))
    c = np.stack([k * np.cos(t + phase), k * np.sin(t + phase), 0.30 * rayon * (t / TAU - 0.55) * 0.9], 1)
    R = F.vers(np.asarray(normale, float))
    m = F.tube(c @ R.T + np.asarray(centre, float), lambda s: r * (1 - 0.35 * np.exp(-(np.minimum(s, 1 - s) / 0.02) ** 2)))
    return o.ajoute(nom, m, matiere, vif=70)


def feuillete(etages, faces=8, rayon=3.6, graine=0, allonge=(1, 1), jeu=0.30):
    """Bloc de couches : un même contour cassé, décalé un peu à chaque couche. Renvoie la distance."""
    g = np.random.default_rng(graine)
    a = np.sort(g.uniform(0, TAU, faces) * 0.35 + np.arange(faces) * TAU / faces)
    n = np.stack([np.cos(a), np.sin(a)], 1)
    d = rayon * g.uniform(0.78, 1.10, faces)
    zs = np.concatenate([[0], np.cumsum(etages)])
    o_ = g.uniform(-jeu, jeu, (len(etages), faces))
    pente = g.uniform(-0.16, 0.10, faces)

    def f(p):
        z = p[..., 2]
        k = np.clip(np.searchsorted(zs, z, side="right") - 1, 0, len(etages) - 1)
        x, y = p[..., 0] / allonge[0], p[..., 1] / allonge[1]
        r = np.full(x.shape, -1e9)
        for i in range(faces):
            r = np.maximum(r, x * n[i, 0] + y * n[i, 1] - d[i] - o_[k, i] - pente[i] * (z - zs[-1] / 2))
        joint = np.min(np.abs(z[..., None] - zs[1:-1]), -1) if len(etages) > 1 else 9.0
        r = r + 0.16 * np.exp(-(joint / 0.085) ** 2)
        return Q.inter(r, np.maximum(-z, z - zs[-1]), 0.10)
    return f, zs


def strate_mat(g, zs=(0, 1), graine=0):
    """Roche d'Oréa : bandes sombres et ocre, un fil de sève prise entre deux couches."""
    p = g.pos()
    q = p.z + (g.bruit(p * (1, 1, 0.3), 1.6, 3, 0.5, 0, graine) - 0.5) * 0.35
    H = zs[-1]
    t = q / H
    c = g.rampe(t.borne(0, 1), [(0.0, (0.060, 0.056, 0.058)), (0.17, (0.115, 0.098, 0.088)), (0.19, (0.200, 0.128, 0.075)), (0.36, (0.150, 0.092, 0.056)), (0.38, (0.072, 0.070, 0.074)), (0.58, (0.110, 0.104, 0.102)), (0.60, (0.245, 0.175, 0.110)), (0.75, (0.180, 0.118, 0.074)), (0.77, (0.066, 0.062, 0.064)), (1.0, (0.125, 0.112, 0.104))])
    c = g.mel(c, tuple(x for x in (0.045, 0.040, 0.040)), g.bruit(p, 0.5, 5, 0.62, 0.3, graine + 1).lisse(0.52, 0.72) * 0.6)
    c = g.mel(c, (0.36, 0.32, 0.27), M.usure(g, p, graine, 0.60, 0.18) * 0.75)
    v = g.bruit(p, 0.8, 4, 0.6, 0, graine + 4).lisse(0.58, 0.68) * (g.normale().z).lisse(0.2, 0.7)
    c = g.mel(c, (0.105, 0.200, 0.150), v * 0.55)
    c = g.mel(c, (0.016, 0.014, 0.015), M.crasse(g, p, graine, 0.42, 0.45) * 0.9)
    return dict(couleur=c, rug=0.80, relief=(g.bruit(p, 0.16, 5, 0.68, 0.2, graine) - 0.5) * 0.09)


@recette("ore_fragment", 9.0, az=28, el=22)
def ore_fragment(o):
    """Fragment de Strate : commun. Des couches décalées, un fil de sève prise dans la pierre."""
    ta = lambda p: 0.13 * fbm(p, 0.9, 5, 3) - 0.16 * lisse(cretes(p * (1, 1, 0.5), 1.4, 4, 4), 0.55, 0.9)
    et = [1.15, 0.85, 1.35, 0.55, 1.25, 0.95]
    f, zs = feuillete(et, 8, 3.5, 5, (0.86, 1.12), 0.36)
    a = Q.volume(f, (-6.4, -7.6, -0.3), (6.4, 7.6, zs[-1] + 0.3), pas=0.09, relief=ta)
    pl = place(-0.8, 0.5, 0.35, rx=11, ry=-13, rz=18)
    o.ajoute("bloc", pl(a), ("strate", strate_mat, dict(zs=tuple(zs), graine=3)), vif=30)
    # la sève prise entre deux couches : un bourrelet qui dépasse
    s = Q.volume(lambda p: Q.inter(f(p) - 0.20 - 0.22 * fbm(p, 1.1, 3, 8), np.abs(p[..., 2] - 3.65) - 0.24, 0.16), (-6.6, -7.8, 3.0), (6.6, 7.8, 4.3), pas=0.08)
    o.ajoute("seve", place(-0.8, 0.5, 0.35, rx=11, ry=-13, rz=18)(s), ("seve_prise", baie_mat, dict(graine=3)), vif=60)
    f2, z2 = feuillete([0.8, 0.55, 0.9, 0.5], 7, 1.75, 9, (0.9, 1.25), 0.22)
    b = Q.volume(f2, (-3.4, -4.4, -0.3), (3.4, 4.4, z2[-1] + 0.3), pas=0.07, relief=lambda p: 0.09 * fbm(p, 0.8, 5, 6) - 0.11 * lisse(cretes(p * (1, 1, 0.5), 1.0, 4, 7), 0.55, 0.9))
    o.ajoute("eclat", b.tourne("x", -62).tourne("z", 26).bouge(3.5, -2.6, 1.55), ("strate2", strate_mat, dict(zs=tuple(z2), graine=8)), vif=30)
    g = np.random.default_rng(4)
    o.ajoute("miettes", F.reunit([F.eclat(float(g.uniform(0.12, 0.42)), int(k), 9).bouge(g.uniform(1.6, 5.2), g.uniform(-5.0, 3.6), 0.15) for k in range(16 if F.fin() else 4)]), ("strate2", strate_mat, dict(zs=tuple(z2), graine=8)), vif=30)


@recette("living_fiber", 12.0, az=38, el=40)
def living_fiber(o):
    """Fibre de Nervure : commune. Un écheveau torsadé qui repousse encore à un bout."""
    g = np.random.default_rng(3)
    n = 190 if F.fin() else 9
    t = np.linspace(0, TAU, 150 if F.fin() else 22, endpoint=False)
    axe = np.stack([2.35 * np.sin(2 * t), 4.3 * np.cos(t), 2.0 + 0.85 * np.sin(2 * t + 1.57) * np.cos(t)], 1)
    T_, N_, B_ = F.reperes(axe, ferme=True)
    pince = 1 - 0.60 * np.exp(-(axe[:, 1] / 0.85) ** 2)
    br = []
    for k in range(n):
        r = 1.55 * math.sqrt(g.uniform(0, 1))
        a = g.uniform(0, TAU)
        tw = a + 2 * t + 0.35 * np.sin(3 * t + g.uniform(0, 6))
        rr = r * pince * (1 + 0.10 * np.sin(5 * t + g.uniform(0, 6)))
        c = axe + (rr * np.cos(tw))[:, None] * N_ + (rr * np.sin(tw))[:, None] * B_
        br.append(F.tube(c, g.uniform(0.085, 0.15) if F.fin() else 0.42, n=6 if F.fin() else 4, ferme=True))
    fm = ("fibre", M.corde, dict(clair=(0.46, 0.50, 0.215), sombre=(0.115, 0.150, 0.050), graine=4, fil=8.0, sale=0.3))
    o.ajoute("fibres", F.reunit(br), fm, vif=60)
    s = np.linspace(0, TAU * 5, 420 if F.fin() else 60)
    o.ajoute("tour", F.tube(np.stack([1.32 * np.cos(s), -0.95 + 1.9 * s / s[-1] + 0.05 * np.sin(s), 2.0 + 1.25 * np.sin(s)], 1), 0.21, n=None if F.fin() else 4), ("fibre_lien", M.corde, dict(clair=(0.34, 0.27, 0.120), sombre=(0.110, 0.078, 0.032), graine=2, fil=8.0)), vif=60)
    for k, (y, d) in enumerate(((5.0, (1.0, 1.9, 1.9)), (4.4, (2.3, 0.9, 1.3)), (-5.0, (0.9, -1.7, 1.7)))):
        p0 = np.array([0.5, y, 1.9])
        d = np.array(d)
        o.ajoute(f"pousse{k}", F.tube(F.courbe([p0, p0 + d * 0.5 + [0, 0, 0.4], p0 + d], 30), lambda q: 0.11 * (1 - 0.4 * q)), fm, vif=60)
        for j, s_ in enumerate((-1, 1)):
            fe = feuille_simple(1.45, 0.72, graine=j).tourne("x", 25).tourne("z", math.degrees(math.atan2(d[1], d[0])) - 90 + 38 * s_).bouge(*(p0 + d * 0.96))
            o.ajoute(f"feuille{k}{j}", fe, ("jeune_feuille", M.feuille, dict(clair=(0.36, 0.50, 0.095), sombre=(0.115, 0.215, 0.030), luisant=0.4)), vif=80)


def ecorce_mat(g, graine=0, clair=(0.20, 0.120, 0.066), sombre=(0.040, 0.022, 0.014)):
    p = g.pos()
    q = p * (1, 1, 0.22)
    f = g.bruit(q, 0.8, 5, 0.62, 0.7, graine)
    c = g.mel(sombre, clair, (f * 0.8 + (g.att("courb") - 0.5) * 1.0 + 0.05).borne(0.15, 0.9))
    c = g.mel(c, (0.20, 0.25, 0.120), g.bruit(p, 1.1, 5, 0.62, 0.3, graine + 3).lisse(0.60, 0.70) * 0.55)
    c = g.mel(c, (0.012, 0.007, 0.005), M.crasse(g, p, graine, 0.45, 0.45) * 0.9)
    return dict(couleur=c, rug=0.88, relief=(f - 0.5) * 0.14)


@recette("amber_sap", 10.0, az=22, el=16, carte=0.5)
def amber_sap(o):
    """Sève ambrée : commune. Une larme épaisse encore accrochée à son écorce."""
    def ec(u, v):
        s = 2 * v - 1
        w = 2.9 * (1 - 0.35 * np.abs(2 * u - 1) ** 3) * (1 + 0.10 * np.sin(u * 13) + 0.08 * np.sin(u * 29 + 2))
        z = 0.2 + u * 9.6 + 0.35 * np.sin(s * 5 + 1) * (np.abs(u - 0.5) > 0.42)
        return np.stack([-1.5 - 0.95 * s ** 2 + 0.25 * np.sin(u * 3), s * w, z], -1)
    n = F.nappe(ec, 190 if F.fin() else 6, 130 if F.fin() else 6)
    if n.normales()[:, 0].sum() < 0:
        n.retourne()
    b = F.epaissit(n, 0.75)
    if F.fin():
        b = Q._arrondi(b, 2)
        b.gonfle(lambda p: 0.42 * (cretes(p * (1, 1, 0.20), 1.1, 4, 4) - 0.5) + 0.10 * fbm(p, 0.5, 4, 5))
    o.ajoute("ecorce", b, ("ecorce", ecorce_mat, dict(graine=3)), vif=40)
    def seve(p):
        d = Q.ellipse(p, (0.15, 0.1, 3.6), (1.75, 2.25, 2.75))
        d = Q.union(d, Q.chaine(p, np.array([(-0.9, 0.3, 9.3), (-0.75, 0.2, 7.8), (-0.35, 0.05, 6.1), (0.1, 0.1, 4.6)]), (0.52, 0.62, 0.95, 1.5), 0.5), 0.9)
        d = Q.union(d, Q.chaine(p, np.array([(-0.8, -1.9, 7.2), (-0.7, -1.8, 5.9), (-0.55, -1.75, 5.2)]), (0.34, 0.36, 0.55), 0.3), 0.35)
        d = Q.union(d, Q.chaine(p, np.array([(0.5, 0.15, 1.6), (0.55, 0.15, 0.7), (0.55, 0.15, 0.42)]), (0.65, 0.36, 0.42), 0.4), 0.5)
        return d
    m = Q.volume(seve, (-2.6, -3.0, -0.1), (2.6, 3.0, 10.3), pas=0.075, relief=lambda p: 0.03 * fbm(p, 1.4, 3, 3))
    o.ajoute("seve", m, ("seve_brute", M.liquide, dict(teinte=(1.0, 0.47, 0.030), absorbe=0.34, diffuse=0.045, trouble=0.9, lueur=0.10, vif=(1.0, 0.42, 0.02), graine=6, zmin=0.3, zmax=9.5, fond=0.3, ior=1.45)), vif=60, clair=True)
    g = np.random.default_rng(5)
    o.ajoute("graines", F.reunit([F.boule((0.13, 0.20, 0.10)).tourne("z", g.uniform(0, 180)).bouge(g.uniform(-0.3, 0.9), g.uniform(-1.1, 1.2), g.uniform(2.2, 5.6)) for _ in range(7)]), ("graine_prise", M.uni, dict(couleur=(0.05, 0.018, 0.006), rug=0.4)), flotte=True)


def ecaille(larg, haut_, bombe=0.9, graine=0, epais=0.42, encoche=None):
    """Grande plaque de mue à plat : bord en sept pans doux, anneaux de croissance décentrés."""
    pan = lambda a: (1 / np.maximum(np.cos((a + 0.2) % (TAU / 7) - TAU / 14), 0.1)) ** 0.75

    def f(u, v):
        a = v * TAU
        k = pan(a) * (1 + 0.03 * np.sin(3 * a + graine))
        if encoche is not None:
            k = k * (1 - 0.30 * np.exp(-(((a - encoche + math.pi) % TAU - math.pi) / 0.13) ** 2) * lisse(u, 0.55, 1.0))
        y, x = u * k * larg / 2 * np.cos(a), u * k * haut_ / 2 * np.sin(a)
        e = np.hypot(x + 0.12 * haut_, y * 1.05) / k ** 0.5
        h = bombe * (1 - (u ** 2.1))
        if F.fin():
            an = np.sin(e * 5.6 + 0.8 * fbm(np.stack([x, y, 0 * x + graine], -1), 1.6, 2, 3))
            h = h + 0.10 * np.sign(an) * np.abs(an) ** 0.6 * lisse(e, 0.3, 1.0) + 0.05 * fbm(np.stack([x, y, 0 * x], -1), 0.5, 4, graine) - 0.10 * np.exp(-((u - 0.90) / 0.03) ** 2)
        return np.stack([h, y, x], -1)
    m = F.nappe(f, 150 if F.fin() else 4, 420 if F.fin() else 14, ferme_v=True)
    if m.normales()[:, 0].sum() < 0:
        m.retourne()
    m.att["dedans"] = np.zeros(len(m.v))
    return F.epaissit(m, epais)


@recette("molt_plate", 11.0, az=26, el=16)
def molt_plate(o):
    """Plaque de Mue : peu commune. Deux écailles enfilées sur un anneau de cuivre."""
    ma = ("mue", corne, dict(clair=(0.36, 0.235, 0.075), sombre=(0.040, 0.034, 0.020), graine=5, vert=0.7))
    o.ajoute("grande", ecaille(9.2, 9.8, 1.25, 2, 0.45, encoche=1.95).tourne("y", -14).bouge(0.4, 0.6, 5.1), ma, vif=45)
    o.ajoute("petite", ecaille(6.6, 7.0, 0.9, 5, 0.40).tourne("x", 14).tourne("y", -20).tourne("z", -10).bouge(2.4, -2.6, 3.7), ("mue2", corne, dict(clair=(0.44, 0.290, 0.095), sombre=(0.060, 0.046, 0.024), graine=9, vert=0.4)), vif=45)
    boucle(o, "anneau", (0.35, -2.0, 7.9), 1.45, (0.55, 0.75, 0.25), CUIVRE_1, 0.24)


def cristal(larg, haut_, faces=6, graine=0, pointe=0.32, ecrase=0.78):
    """Prisme à facettes posé sur Z, pointe taillée de biais."""
    g = np.random.default_rng(graine)
    a = np.arange(faces) * TAU / faces + g.uniform(-0.16, 0.16, faces)
    r = larg / 2 * g.uniform(0.88, 1.10, faces)
    b = np.stack([r * np.cos(a) * ecrase, r * np.sin(a), np.zeros(faces)], 1)
    h1 = haut_ * (1 - pointe) + haut_ * 0.10 * g.uniform(-1, 1, faces)
    m = b * (1.05, 1.05, 1) + np.stack([0 * a, 0 * a, h1], 1)
    s = np.array([[g.uniform(-0.12, 0.12) * larg, g.uniform(-0.12, 0.12) * larg, haut_]])
    return F.depuis_enveloppe(np.vstack([b * 0.82, b + [0, 0, haut_ * 0.12], m, s]), 0.035 * larg if F.fin() else 0.0)


def echo_mat(g, graine=0, clair=(0.44, 0.36, 0.66), sombre=(0.085, 0.066, 0.155), force=0.5, trans=0.55):
    """Cristal gris violet : des voiles parallèles répètent le bord vers l'intérieur."""
    p = g.pos()
    v = g.bruit(p, 1.3, 4, 0.55, 0.7, graine)
    r = g.rasant()
    b = ((p.z * 1.15 + p.y * 0.5 + v * 1.6) * 2.1).sin().lisse(0.72, 0.98)
    c = g.mel(sombre, clair, (v * 0.7 + r * 0.55).borne(0.1, 0.95))
    c = g.mel(c, (0.82, 0.76, 0.95), M.usure(g, p, graine, 0.58, 0.16) * 0.8)
    return dict(couleur=c, rug=0.10, trans=trans, ior=1.45, relief=(g.bruit(p, 0.4, 3, 0.5, 0.2, graine + 2) - 0.5) * 0.02, sss=0.2, sss_rayon=0.2, sss_teinte=(0.6, 0.5, 1.0), vernis=0.6, vernis_rug=0.05, lueur=(0.55, 0.38, 1.0), force=b * force + 0.02)


@recette("echo_shard", 10.5, az=20, el=14)
def echo_shard(o):
    """Éclat d'Écho : rare. La même forme répétée trois fois, chaque fois plus petite, tenue par une griffe verdie."""
    for k, (s, y, x, inc, fo) in enumerate(((1.0, -0.4, 0.0, -3, 0.45), (0.72, 2.35, 0.75, 13, 0.65), (0.50, 4.1, 1.35, 25, 0.9))):
        m = cristal(3.7, 9.6, 6, 4, 0.34).taille(s)
        if F.fin():
            m = m
        o.ajoute(f"cristal{k}", m.tourne("x", -inc).bouge(x, y - 1.2, 0.55), (f"echo{k}", echo_mat, dict(graine=3, force=fo)), vif=12)
        t = np.linspace(0.12, 0.80, 40)
        ax = np.stack([0 * t + 0.10, 0.18 * np.sin(t * 9), 9.6 * t], 1) * s
        o.ajoute(f"fil{k}", F.tube(ax @ F.rotation("x", -inc).T + [x, y - 1.2, 0.55], lambda q, s=s: 0.055 * (0.4 + np.sin(np.pi * q)) * (0.6 + 0.4 * s)), ("fil_echo", M.lumiere, dict(**MEMOIRE, force=3.2)), flotte=True)
    a = np.linspace(-0.4, TAU - 0.9, 200)
    o.ajoute("bague", F.tube(np.stack([0.5 + 1.95 * np.cos(a), 0.3 + 3.35 * np.sin(a), 0.75 + 0.10 * np.sin(3 * a)], 1), 0.34, section=F.poly(6)), CUIVRE_VERT, vif=50)
    for k, (an, h) in enumerate(((-1.35, 3.2), (0.10, 2.4), (1.2, 2.0), (2.6, 3.0), (3.9, 3.3))):
        c = np.array([0.5 + 1.95 * math.cos(an), 0.3 + 3.35 * math.sin(an), 0.75])
        d = np.array([0.5, 0.3 - 0.6 * (an < 0 or an > 3), 0]) - c * (1, 1, 0)
        o.ajoute(f"griffe{k}", montant([c + [0, 0, -0.75] - d * 0.04, c + [0, 0, 0.6] - d * 0.10, c + d * 0.05 + [0, 0, h * 0.7], c + d * 0.22 + [0, 0, h]], 0.62, 0.42, 40), CUIVRE_VERT, vif=50)


@recette("ash_salt", 9.5, az=30, el=26)
def ash_salt(o):
    """Sel des Cendres : peu commun. Des cubes en escalier, creusés de l'intérieur, dans une coupelle cerclée de cuivre."""
    def tremie(p, a, s=0.26):
        q = np.abs(p)
        d = Q.pave(p, (0, 0, 0), (2 * a, 2 * a, 2 * a), 0.05)
        for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
            r = np.maximum(q[..., j], q[..., k])
            m = np.floor(np.clip(a - r, 0, a) / s - 0.35)
            prof = np.clip(m, 0, 5) * s * 0.85
            d = np.maximum(d, np.where(prof > 0, q[..., i] - (a - prof), -9))
        return d
    se = ("sel_cendre", sel_mat, dict(graine=3))
    pos = ((0.2, -0.3, 3.1, 1.75, 24, 16, 20), (1.7, 1.9, 2.35, 1.25, -20, 28, 50), (1.5, -2.2, 2.2, 1.15, 34, -14, 10), (-1.7, 1.6, 2.6, 1.30, -10, -26, 70), (-1.5, -2.0, 2.5, 1.05, 18, 30, 40), (0.5, 0.9, 5.0, 0.95, 30, 38, 15), (2.9, 0.1, 1.9, 0.80, 12, 20, 65))
    for k, (x, y, z, a, rx, ry, rz) in enumerate(pos):
        m = Q.volume(lambda p, a=a: tremie(p, a), (-a - 0.15,) * 3, (a + 0.15,) * 3, pas=0.055, relief=lambda p: 0.02 * fbm(p, 0.7, 3, k)) if F.fin() else F.pave((2 * a,) * 3, 0.0)
        o.ajoute(f"cube{k}", place(x, y, z, rx, ry, rz)(m), se, vif=20)
    v, _, d = verre_et_liquide_([(0, 0.4), (1.9, 0.35, "v"), (2.1, 0.0, "v"), (2.7, 0.0, "v"), (3.0, 0.4), (4.3, 1.2), (4.7, 2.0)], 0.32)
    o.ajoute("coupelle", F.tour(v, section=tourne_main(0.014, 4)), ("gres_cendre", C_gres, dict(graine=23, email=(0.045, 0.045, 0.050), clair=(0.145, 0.140, 0.140), limite=None)), vif=50)
    t = np.linspace(0.2, TAU - 0.10, 260)
    o.ajoute("cercle", F.tube(np.stack([4.68 * np.cos(t), 4.68 * np.sin(t), np.full_like(t, 2.02)], 1), 0.24), CUIVRE_1, vif=60)
    ce = F.tour([(4.3, 1.75), (3.6, 1.95), (2.0, 2.3), (0, 2.5)], relief=lambda t, s, r, z: 0.24 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.9, 5, 3))
    o.ajoute("cendre", ce, ("cendre_grise", C.poudre, dict(clair=(0.36, 0.34, 0.33), sombre=(0.11, 0.105, 0.10), graine=2, grain=0.12)), vif=50)
    g = np.random.default_rng(6)
    o.ajoute("grains", F.reunit([F.pave((q := g.uniform(0.18, 0.42), q, q), 0.02).tourne("x", g.uniform(0, 90)).tourne("z", g.uniform(0, 90)).bouge(3.7 * math.cos(b := g.uniform(0, TAU)) * (w := math.sqrt(g.uniform(0.2, 1))), 3.7 * math.sin(b) * w, 2.45 - 0.15 * w) for _ in range(40 if F.fin() else 5)]), se, vif=20)


def sel_mat(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 1.1, 4, 0.6, 0.6, graine)
    c = g.mel((0.42, 0.40, 0.41), (0.90, 0.89, 0.87), (v * 0.7 + (g.att("courb") - 0.5) * 0.9 + 0.12).borne(0.1, 1.0))
    c = g.mel(c, (0.060, 0.056, 0.060), g.bruit(p, 0.45, 5, 0.65, 0.4, graine + 3).lisse(0.60, 0.72) * 0.75)
    c = g.mel(c, (0.12, 0.115, 0.125), M.crasse(g, p, graine, 0.50, 0.5) * 0.85)
    return dict(couleur=c, rug=0.24, sss=0.5, sss_rayon=0.25, sss_teinte=(0.9, 0.85, 0.8), vernis=0.5, vernis_rug=0.10, relief=(v - 0.5) * 0.02)


@recette("wind_seed", 13.0, az=20, el=22)
def wind_seed(o):
    """Graine des Courants : peu commune. Une aile en hélice, une graine lourde, un anneau de cuivre au col."""
    def aile(u, v):
        a = 0.2 + u * 3.9
        w = (0.55 * (1 - u ** 5) + 3.9 * np.sin(np.pi * np.clip(u, 0, 1) ** 0.8) ** 0.8) * (1 + 0.05 * np.sin(u * 46) * v ** 4)
        z = 3.0 + 9.4 * u + 0.35 * v * np.sin(a)
        r = v * w
        return np.stack([r * np.cos(a) - 0.25 * np.sin(a) * v ** 2, r * np.sin(a), z - 1.0 * v ** 2], -1)
    m = F.nappe(aile, 260 if F.fin() else 16, 70 if F.fin() else 4)
    o.ajoute("aile", F.epaissit(m, 0.06), ("aile_graine", aile_mat, dict(graine=3)), vif=80)
    ne = F.courbe([(0, 0, 2.4), (0.05, 0, 5.5), (0, 0.05, 9.0), (0.04, 0, 12.6)], 80)
    o.ajoute("nervure", F.tube(ne, lambda t: 0.26 * (1 - 0.75 * t)), ("nervure_graine", M.bois, dict(clair=(0.30, 0.22, 0.110), sombre=(0.110, 0.070, 0.032), graine=2)), vif=60)
    g = F.tour([(0, -1.9), (0.75, -1.6), (1.65, -0.5), (1.85, 0.6), (1.35, 1.8), (0.55, 2.7), (0.35, 3.1), (0, 3.15)], relief=lambda t, s, r, z: 0.10 * np.abs(np.sin(t * 4 + 0.6 * z)) ** 0.6 * lisse(r, 0.3, 1.0) + 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.6, 4, 3))
    o.ajoute("graine", g, ("graine_courant", graine_mat, dict(graine=4)), vif=60)
    boucle(o, "anneau", (0, 0, 2.55), 0.92, (0.12, 0.10, 1), CUIVRE_1, 0.21)
    # couchée sur le flanc, comme elle retombe
    R = F.rotation("x", -58)
    for p in o.pieces:
        p.m.matrice(R, (0, -3.6, 2.05))


def aile_mat(g, graine=0):
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    n = ((u * 34.0 - v * 5.5 + g.bruit(p, 1.4, 2, 0.5, 0, graine) * 1.2).frac() - 0.5).abs().lisse(0.13, 0.03)
    c = g.mel((0.52, 0.64, 0.60), (0.80, 0.80, 0.66), v)
    c = g.mel(c, (0.20, 0.34, 0.35), n * 0.75)
    c = g.mel(c, (0.35, 0.22, 0.10), v.lisse(0.88, 1.0) * 0.7 + v.lisse(0.10, 0.0) * 0.5)
    return dict(couleur=c, rug=0.34, trans=0.25, sss=0.35, sss_rayon=0.12, sss_teinte=(0.7, 0.95, 0.85), relief=n * 0.025, film=320.0, vernis=0.3, vernis_rug=0.2)


def graine_mat(g, graine=0):
    p = g.pos()
    v = g.bruit(p * (1, 1, 0.35), 0.7, 4, 0.6, 0.5, graine)
    c = g.mel((0.022, 0.075, 0.088), (0.120, 0.290, 0.300), (v * 0.8 + (g.att("courb") - 0.5) * 0.8).borne(0.1, 0.9))
    c = g.mel(c, (0.50, 0.44, 0.27), M.usure(g, p, graine, 0.60, 0.2) * 0.7)
    c = g.mel(c, (0.010, 0.020, 0.024), M.crasse(g, p, graine, 0.42, 0.5) * 0.85)
    return dict(couleur=c, rug=0.30, relief=(v - 0.5) * 0.03, vernis=0.6, vernis_rug=0.12)


@recette("memory_thread", 9.0, az=24, el=18)
def memory_thread(o):
    """Fil de Mémoire : rare. Une bobine de cuivre verdi ; le bout du fil monte tout seul et finit en boucle."""
    for s in (0, 1):
        z = 6.4 * s
        o.ajoute(f"joue{s}", F.tour([(0, z), (2.9, z, "v"), (3.05, z + 0.15), (3.05, z + 0.45), (2.7, z + 0.62), (1.1, z + 0.70), (0, z + 0.70)] if s == 0 else [(0, z), (1.1, z), (2.7, z + 0.08), (3.05, z + 0.25), (3.05, z + 0.55), (2.9, z + 0.70, "v"), (0, z + 0.70)], relief=lambda t, q, r, h: 0.06 * np.cos(t * 16) * lisse(r, 2.4, 2.9)), CUIVRE_VERT, vif=50)
    o.ajoute("ame", F.tour([(0, 0.5), (1.0, 0.5, "v"), (1.0, 6.6, "v"), (0, 6.6)]), BOIS_SOMBRE, vif=40)
    fi = ("fil_bobine", fil_mat, {})
    pas = 0.215
    for k, r in enumerate((1.55, 1.95, 2.28)):
        n = int((5.5 - 0.35 * k) / pas)
        t = np.linspace(0, TAU * n, 46 * n if F.fin() else 0)
        if F.fin():
            c = np.stack([(r + 0.03 * np.sin(t * 0.37)) * np.cos(t + k), (r + 0.03 * np.sin(t * 0.37)) * np.sin(t + k), 0.85 + 0.17 * k + pas * t / TAU + 0.05 * np.sin(t * 0.23 + k)], 1)
            o.ajoute(f"fil{k}", F.tube(c, 0.125, n=8), fi, vif=60)
    if not F.fin():
        o.ajoute("fil", F.tour([(2.0, 0.8), (2.35, 1.2), (2.35, 5.9), (2.0, 6.3)]), fi, vif=60)
    c = F.courbe([(0.6, -2.35, 5.0), (1.9, -3.3, 5.6), (1.7, -3.6, 7.6), (0.2, -2.0, 9.2), (-0.1, 0.3, 9.0), (0.5, 0.6, 7.95), (0.9, -0.6, 8.1), (0.4, -0.2, 9.9), (0.0, 1.9, 10.6)], 260)
    o.ajoute("bout", F.tube(c, lambda t: 0.125 * (1 - 0.55 * t)), ("fil_libre", M.lumiere, dict(**MEMOIRE, force=2.6)), vif=60, flotte=True)


def fil_mat(g):
    """Fil enroulé : satin clair, la lumière reste au fond, entre les tours."""
    p = g.pos()
    f = (g.att("angle") * 9.0 + p.z * 30.0).sin() * 0.5 + 0.5
    v = g.bruit(p, 1.5, 3, 0.5, 0, 3)
    c = g.mel((0.40, 0.33, 0.62), (0.84, 0.80, 0.94), (f * 0.5 + v * 0.6).borne(0.1, 0.95))
    k = M.crasse(g, p, 3, 0.50, 0.5)
    return dict(couleur=c, rug=0.34, vernis=0.4, vernis_rug=0.2, lueur=(0.50, 0.32, 1.0), force=k * 0.85 + 0.05, relief=f * 0.008)


@recette("keel_plate", 11.0, az=28, el=20)
def keel_plate(o):
    """Plaque de quille : commune. Une tôle de coque cintrée, sa ligne de rivets, trois balanes."""
    def bord(u, v):
        return 0.55 * fbm(np.stack([u * 9, v * 9, 0 * u], -1), 2.2, 4, 5)

    def f(u, v):
        s, t = 2 * u - 1, 2 * v - 1
        y = t * 5.0 + 0.45 * np.sin(s * 4 + 1) * np.abs(t) ** 6 + bord(u, v) * np.abs(t) ** 8
        z = s * 3.9 + bord(v, u) * np.abs(s) ** 8 * (1 + 1.6 * (s > 0))
        x = 1.5 - 1.5 * (np.abs(s + 0.1)) ** 2 - 0.35 * t ** 2
        return np.stack([x, y, z], -1)
    n = F.nappe(f, 200 if F.fin() else 5, 240 if F.fin() else 6)
    if n.normales()[:, 0].sum() < 0:
        n.retourne()
    m = F.epaissit(n, 0.42)
    fe = ("tole", M.fer, dict(graine=6, rouille=0.75, martele=0.7, use=0.9))
    if F.fin():
        m = Q._arrondi(m, 2)
        m.gonfle(lambda p: 0.05 * fbm(p, 1.2, 4, 3) - 0.10 * lisse(fbm(p, 0.9, 4, 8), 0.12, 0.35))
    pl = lambda q: q.tourne("y", -20).bouge(0, 0, 4.0)
    o.ajoute("tole", pl(m), fe, vif=35)
    X = lambda y, z: 1.5 - 1.5 * abs(z / 3.9 + 0.1) ** 2 - 0.35 * (y / 5.0) ** 2
    for k in range(6):
        y = -4.0 + 1.62 * k
        o.ajoute(f"rivet{k}", pl(F.tour([(0, 0.42), (0.28, 0.36), (0.44, 0.12), (0.46, -0.12)]).tourne("y", 90 + 0).bouge(X(y, 2.5) + 0.02, y, 2.5)), ("rivet", M.fer, dict(graine=8, rouille=0.4)), vif=60)
    li = F.pave((0.30, 9.2, 0.85), 0.08, relief=bruit_doux(0.04, 0.7, 4))
    li.v[:, 0] += -0.35 * (li.v[:, 1] / 5.0) ** 2
    o.ajoute("lisse", pl(li.bouge(X(0, 1.25) + 0.06, 0, 1.15)), ("tole2", M.fer, dict(graine=9, rouille=0.5)), vif=35)
    g = np.random.default_rng(3)
    for k, (y, z, r) in enumerate(((2.6, -1.4, 0.85), (3.6, -0.5, 0.62), (1.7, -2.3, 0.55), (3.3, -2.3, 0.70), (-3.4, -2.2, 0.50))):
        b = F.tour([(r * 1.05, -0.1), (r * 0.95, 0.15 * r), (r * 0.66, 0.85 * r), (r * 0.52, 0.98 * r), (r * 0.40, 0.85 * r), (r * 0.30, 0.45 * r), (0, 0.35 * r)], section=lambda a, k=k: 1 + 0.07 * np.sin(6 * a + k), relief=lambda t, s, q, h, r=r: 0.10 * r * np.abs(np.sin(t * 6)) ** 0.7 * (h > 0.1 * r))
        o.ajoute(f"balane{k}", pl(b.tourne("y", 90).bouge(X(y, z) - 0.02, y, z)), ("balane", M.ivoire, dict(clair=(0.62, 0.58, 0.48), sombre=(0.26, 0.22, 0.17), graine=k)), vif=60)


@recette("cinder_core", 8.5, az=24, el=16)
def cinder_core(o):
    """Braise de garde : peu commune. Une braise ronde dans une petite cage de cuivre : le veilleur la porte dans la poche."""
    n = F.boule(2.75, relief=lambda p: 0.22 * bosses(p, 1.1, 3, 4) - 0.20 * lisse(cellules_bord(p, 1.35, 4), 0.16, 0.0) + 0.05 * fbm(p, 0.4, 4, 5))
    o.ajoute("braise", n.bouge(0, 0, 3.4), ("braise_coeur", braise_mat, dict(graine=2, force=5.0)), vif=40)
    for k in range(4):
        a = 0.45 + k * TAU / 4
        u = np.array([math.cos(a), math.sin(a), 0])
        o.ajoute(f"cote{k}", montant([u * 1.0 + [0, 0, 0.25], u * 2.75 + [0, 0, 1.3], u * 3.25 + [0, 0, 3.4], u * 2.6 + [0, 0, 5.5], u * 0.55 + [0, 0, 6.75]], 0.72, 0.36, 90), CUIVRE_1, vif=50)
    o.ajoute("pied", F.tour([(0, 0), (1.35, 0, "v"), (1.5, 0.2), (1.2, 0.55), (0.6, 0.7), (0, 0.7)]), CUIVRE_1, vif=50)
    o.ajoute("chapeau", F.tour([(0, 6.45), (0.95, 6.5), (1.10, 6.8), (0.7, 7.15), (0.3, 7.35), (0, 7.35)]), CUIVRE_1, vif=50)
    t = np.linspace(0, TAU, 90, endpoint=False)
    o.ajoute("anneau", F.tube(np.stack([0.1 * np.sin(t), 0.85 * np.cos(t), 8.1 + 0.85 * np.sin(t)], 1), 0.18, ferme=True), CUIVRE_1, vif=60)
    a = np.linspace(0.3, TAU - 0.1, 220)
    o.ajoute("ceinture", F.tube(np.stack([3.30 * np.cos(a), 3.30 * np.sin(a), 3.4 + 0.05 * np.sin(4 * a)], 1), 0.19), CUIVRE_1, vif=60)


def cellules_bord(p, ech, graine):
    a, b, _ = cellules(p, ech, graine)
    return b - a


@recette("bell_bronze", 10.5, az=26, el=18)
def bell_bronze(o):
    """Bronze de cloche : peu commun. Un éclat de cloche avec sa lèvre, une frise, la cassure encore vive."""
    from scipy.interpolate import PchipInterpolator as P
    z_ = np.array([0, 0.6, 1.6, 3.2, 5.2, 7.2, 8.6])
    fr = P(z_, np.array([7.2, 6.9, 6.2, 5.55, 5.15, 4.95, 4.80]))
    fe = P(z_, np.array([1.15, 1.25, 0.95, 0.70, 0.62, 0.60, 0.60]))

    def lame(cote):
        def f(u, v):
            t = 2 * v - 1
            z0 = u * 8.4
            ha = 8.4 - 1.5 * np.abs(np.sin(t * 2.4 + 0.7)) - 0.8 * np.abs(((t * 3.1) % 1) - 0.5) - 1.0 * (t > 0.35) * (t - 0.35) * 3
            z = u * ha
            a = t * (0.62 - 0.012 * z + 0.05 * np.sin(z * 1.9) + 0.035 * np.sign(np.sin(z * 4.3 + 1)) * np.abs(t) ** 4)
            r = fr(z) - (fe(z) if cote else 0)
            if F.fin() and not cote:
                r = r + 0.13 * (np.exp(-((z - 2.35) / 0.10) ** 2) + np.exp(-((z - 4.55) / 0.10) ** 2) + np.exp(-((z - 1.05) / 0.08) ** 2))
                r = r + 0.17 * lit("elan", (a * 5.7) / 0.95 + 1.9 * np.round(-a * 5.7 / 1.9), (z - 3.45) / 0.85) * (np.abs(z - 3.45) < 0.85)
            return np.stack([r * np.cos(a) - 5.2, r * np.sin(a), z], -1)
        return f
    nu, nv = (220, 220) if F.fin() else (6, 6)
    e, i = F.nappe(lame(0), nu, nv), F.nappe(lame(1), nu, nv)
    if e.normales()[:, 0].sum() < 0:
        e.retourne()
    if i.normales()[:, 0].sum() > 0:
        i.retourne()
    # tranche : on relie les deux peaux par leur contour
    def tr(u, v):
        s = u * 4
        k = np.floor(np.clip(s, 0, 3.9999))
        w = s - k
        uu = np.select([k == 0, k == 1, k == 2, k == 3], [w, 1 + 0 * w, 1 - w, 0 * w])
        vv = np.select([k == 0, k == 1, k == 2, k == 3], [0 * w, w, 1 + 0 * w, 1 - w])
        a_, b_ = lame(0)(uu, vv), lame(1)(uu, vv)
        q = a_ + (b_ - a_) * v[..., None]
        if F.fin():
            q = q + (0.10 * fbm(q, 0.5, 4, 3) * np.sin(np.pi * v))[..., None] * np.array([0.2, 0.7, 0.7])
        return q
    c = F.nappe(tr, 700 if F.fin() else 16, 16 if F.fin() else 2)
    ce = c.v.mean(0)
    if ((c.v - ce) * c.normales()).sum() < 0:
        c.retourne()
    pl = lambda m: m.tourne("y", -13).tourne("x", 9).bouge(0.2, 0, 0.5)
    br = ("bronze_cloche", M.bronze, dict(graine=5, oxy=0.55))
    o.ajoute("peau", pl(e), br, vif=40)
    o.ajoute("dos", pl(i), br, vif=40)
    o.ajoute("cassure", pl(c), ("bronze_vif", M.metal, dict(sombre=(0.20, 0.105, 0.030), moyen=(0.56, 0.33, 0.105), poli=(0.90, 0.60, 0.25), graine=3, use=1.0, oxy=0.0, rug=0.34)), vif=40)
    boucle(o, "anneau", (1.6, 3.0, 6.3), 1.15, (0.35, 1.0, 0.1), CUIVRE_1, 0.20)


@recette("mask_fragment", 11.0, az=8, el=8)
def mask_fragment(o):
    """Éclat de masque : rare. Une moitié de visage de plâtre, l'œil fermé, agrafée de cuivre verdi."""
    def face(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        d = Q.ellipse(p, (0, 0, 0), (3.1, 3.9, 5.4))
        d = Q.union(d, Q.ellipse(p, (1.6, 0, -3.3), (1.6, 2.2, 1.9)), 1.2)
        d = Q.union(d, Q.chaine(p, np.array([(2.75, 0, 1.5), (3.45, 0, 0.2), (3.95, 0, -0.75)]), (0.42, 0.50, 0.66), 0.5), 0.55)
        for s in (-1, 1):
            d = Q.union(d, Q.boule(p, (3.05, s * 0.62, -0.85), 0.46), 0.35)
            d = Q.union(d, Q.chaine(p, np.array([(3.0, s * 0.55, 1.9), (2.85, s * 1.7, 2.25), (1.95, s * 2.9, 1.7)]), (0.34, 0.42, 0.25), 0.4), 0.6)
            d = -Q.union(-d, -Q.ellipse(p, (3.55, s * 1.72, 1.0), (0.95, 1.18, 0.62)), 0.35) if False else Q.moins(d, Q.ellipse(p, (3.35, s * 1.72, 1.05), (0.75, 1.15, 0.72)), 0.45)
            d = Q.union(d, Q.ellipse(p, (2.05, s * 1.72, 0.88), (0.70, 0.98, 0.60)), 0.20)
            d = Q.union(d, Q.ellipse(p, (1.75, s * 2.05, -0.95), (0.95, 1.10, 0.85)), 0.8)
        d = Q.union(d, Q.ellipse(p, (2.85, 0, -2.45), (0.62, 1.25, 0.34)), 0.30)
        d = Q.union(d, Q.ellipse(p, (2.75, 0, -3.02), (0.62, 0.98, 0.36)), 0.30)
        d = Q.moins(d, Q.chaine(p, np.array([(3.45, -1.25, -2.62), (3.62, 0, -2.74), (3.45, 1.25, -2.62)]), (0.05, 0.08, 0.05)), 0.10)
        return d

    def cass(p):
        z = p[..., 2]
        l = 0.75 + 0.42 * np.sin(z * 1.25 + 0.8) + 0.45 * (np.abs(((z * 0.42) % 1) - 0.5) * 2 - 0.5) + 0.10 * np.sin(z * 5.1)
        return p[..., 1] - l

    def coque(p):
        d = face(p)
        d = np.maximum(d, -(d + 0.52))
        d = np.maximum(d, -p[..., 0] + 0.15)
        return Q.inter(d, cass(p), 0.05)
    def rl(p):
        r = 0.02 * fbm(p, 0.7, 4, 3)
        for s in (-1, 1):  # la paupière close : un trait et des cils
            y, z = p[:, 1] - s * 1.72, p[:, 2] - 0.62 + 0.20 * ((p[:, 1] - s * 1.72) / 0.95) ** 2 * -1
            r = r - 0.13 * np.exp(-(z / 0.055) ** 2) * lisse(np.abs(y), 1.0, 0.8) * (p[:, 0] > 1)
        f = cellules_bord(p + 0.3 * fbm(p, 0.8, 2, 4)[:, None], 2.6, 9)
        return r - 0.10 * lisse(f, 0.035, 0.0) * lisse(fbm(p, 2.6, 2, 6), -0.05, 0.2)
    m = Q.volume(coque, (-0.2, -4.4, -5.9), (5.0, 2.6, 5.9), pas=0.075, relief=rl)
    pl = lambda q: q.tourne("y", -9).tourne("x", -7).tourne("z", 14).bouge(-1.2, 0.8, 5.9)
    o.ajoute("masque", pl(m), ("platre", platre_mat, dict(graine=3)), vif=40)
    for k, z in enumerate((3.55, -1.55, -4.0)):
        y = 0.9 * (-1 if k != 1 else -1)
        a = np.array([[0, y - 0.85, z + 0.15], [0, y + 0.35, z - 0.10]])
        xs = []
        for q in a:
            r = np.linspace(0, 5, 400)
            pt = np.stack([r, np.full(400, q[1]), np.full(400, q[2])], -1)
            i = np.where(face(pt) < 0)[0]
            xs.append(r[i[-1]] if len(i) else 2.5)
        p0, p1 = np.array([xs[0], a[0, 1], a[0, 2]]), np.array([xs[1], a[1, 1], a[1, 2]])
        c = F.courbe([p0 - [0.25, 0, 0], p0 + [0.16, 0, 0], (p0 + p1) / 2 + [0.26, 0, 0], p1 + [0.16, 0, 0], p1 - [0.25, 0, 0]], 40)
        o.ajoute(f"agrafe{k}", pl(F.tube(c, 0.17, section=F.carre(3))), CUIVRE_VERT, vif=60)


def platre_mat(g, graine=0, clair=(0.80, 0.76, 0.68), sombre=(0.40, 0.355, 0.30)):
    p = g.pos()
    c = M.patine(g, p, clair, sombre, graine, (2.6, 0.8, 0.2), 0.75)
    f = g.cellules(p + g.bruit3(p, 0.8, 3, graine) * 0.35, 1.5, "DISTANCE_TO_EDGE").lisse(0.022, 0.0) * g.bruit(p, 2.0, 2, 0.5, 0, graine + 2).lisse(0.40, 0.60)
    c = g.mel(c, (0.13, 0.095, 0.075), f * 0.85)
    c = g.mel(c, (0.30, 0.235, 0.165), g.bruit(p, 1.4, 5, 0.6, 0.6, graine + 5).lisse(0.56, 0.72) * 0.6)
    c = g.mel(c, (0.060, 0.042, 0.032), M.crasse(g, p, graine, 0.44, 0.5) * 0.85)
    c = g.mel(c, tuple(min(1, x * 1.12) for x in clair), M.usure(g, p, graine, 0.62, 0.2) * 0.6)
    return dict(couleur=c, rug=0.72, relief=(g.bruit(p, 0.12, 4, 0.65, 0, graine) - 0.5) * 0.025 - f * 0.03, sss=0.15, sss_rayon=0.15)


@recette("jade_shard", 9.0, az=24, el=16)
def jade_shard(o):
    """Éclat de jade : peu commun. Une aiguille verte gravée d'un anneau rompu, prise dans un fil de cuivre."""
    pr = [(1.35, 0.0), (2.35, 1.2), (2.55, 3.4), (1.95, 6.6), (1.05, 9.2), (0.25, 10.6)]
    z_, r_ = np.array([p[1] for p in pr]), np.array([p[0] for p in pr])
    ar = lambda p: p
    g_ = np.random.default_rng(8)
    a = np.array([0.05, 1.15, 2.05, 3.05, 4.1, 5.2])
    n = np.stack([np.cos(a), np.sin(a)], 1)
    k_ = np.array([0.72, 1.0, 0.95, 0.74, 1.0, 0.96])

    def f(p):
        r = np.interp(p[..., 2], z_, r_)
        d = np.max(np.stack([p[..., 0] * n[i, 0] + p[..., 1] * n[i, 1] - r * k_[i] for i in range(6)], -1), -1)
        d = np.maximum(d, -p[..., 2] - 0.4 * p[..., 1] * 0.3)
        d = np.maximum(d, (p[..., 2] - 10.6 + p[..., 1] * 0.8) * 0.75)
        return d
    def rl(p):
        r = 0.02 * fbm(p, 0.9, 4, 3) - 0.05 * lisse(cretes(p, 1.6, 3, 6), 0.62, 0.92)
        y, z = p[:, 1] / 1.25, (p[:, 2] - 4.2) / 1.25
        return r - 0.17 * lisse(lit("embleme", y, z), 0.15, 0.6) * (p[:, 0] > 0.6)
    m = Q.volume(f, (-2.9, -2.9, -0.5), (2.9, 2.9, 11.0), pas=0.065, relief=rl)
    pl = lambda q: q.tourne("x", 16).bouge(0, 1.3, 0.75)
    o.ajoute("jade", pl(m), ("jade", jade_mat, dict(graine=3)), vif=18)
    s = np.linspace(0, TAU * 2.6, 300)
    z = 7.1 + 0.42 * s / TAU
    r = np.interp(z, z_, r_) * 0.99 + 0.15
    o.ajoute("fil", pl(F.tube(np.stack([r * 0.80 * np.cos(s), r * np.sin(s), z], 1), 0.15)), CUIVRE_1, vif=60)
    boucle(o, "anneau", tuple(_pt((0, -0.2, 10.4), 16, 1.3, 0.75)), 0.80, (1, 0.1, 0), CUIVRE_1, 0.17)
    e = cristal(1.9, 3.9, 5, 3, 0.4).tourne("x", 78).tourne("z", 28).bouge(2.6, -1.4, 0.85)
    o.ajoute("eclat", e, ("jade2", jade_mat, dict(graine=7)), vif=18)


def _pt(p, rx, dy, dz):
    return F.rotation("x", rx) @ np.array(p, float) + np.array([0, dy, dz])


def jade_mat(g, graine=0, clair=(0.27, 0.52, 0.30), sombre=(0.030, 0.150, 0.085)):
    p = g.pos()
    v = g.bruit(p, 1.6, 5, 0.6, 1.4, graine)
    c = g.mel(sombre, clair, (v * 0.95 + g.rasant() * 0.35 - 0.05).borne(0.05, 0.95))
    c = g.mel(c, (0.72, 0.80, 0.62), g.bruit(p, 1.0, 5, 0.62, 0.9, graine + 3).lisse(0.58, 0.72) * 0.55)
    c = g.mel(c, (0.80, 0.88, 0.70), M.usure(g, p, graine, 0.60, 0.15) * 0.55)
    c = g.mel(c, (0.012, 0.050, 0.030), M.crasse(g, p, graine, 0.44, 0.5) * 0.85)
    return dict(couleur=c, rug=0.17, sss=0.55, sss_rayon=0.30, sss_teinte=(0.35, 1.0, 0.45), vernis=0.7, vernis_rug=0.06, relief=(v - 0.5) * 0.02)


@recette("struck_ink", 9.0, az=16, el=34)
def struck_ink(o):
    """Encre rayée : rare. Un pain d'encre séchée, une phrase en relief, un trait profond qui la barre."""
    R, H = 4.1, 1.7
    f = lambda p: Q.inter(np.hypot(p[..., 0], p[..., 1]) - R * (1 + 0.012 * np.sin(5 * np.arctan2(p[..., 1], p[..., 0]))), np.abs(p[..., 2]) - H / 2, 0.32)
    g_ = np.random.default_rng(4)
    lignes = []
    for k, x in enumerate((-1.9, -0.95, 0.0, 0.95, 1.9)):
        y, L = -math.sqrt(max(0, 3.1 ** 2 - x ** 2)), math.sqrt(max(0, 3.1 ** 2 - x ** 2))
        while y < L - 0.4:
            l = g_.uniform(0.5, 1.3)
            lignes.append((x, y, min(y + l, L)))
            y += l + 0.28

    def rl(p):
        x, y = p[:, 0], p[:, 1]
        h = p[:, 2] > H / 2 - 0.25
        r = 0.03 * fbm(p, 0.8, 4, 3)
        mo = np.zeros(len(x))
        for cx, y0, y1 in lignes:
            on = 0.10 * np.sin((y - y0) * 11 + cx)
            mo = np.maximum(mo, lisse(np.abs(x - cx - on), 0.19, 0.10) * lisse(y, y0 - 0.05, y0 + 0.06) * lisse(y, y1 + 0.05, y1 - 0.06))
        t = np.abs((x * 0.80 + y * 0.42) + 0.10 * np.sin(y * 2.1))
        barre = lisse(t, 0.34, 0.12)
        bourr = np.exp(-((t - 0.44) / 0.09) ** 2)
        return r + h * (0.13 * mo * (1 - barre) - 0.40 * barre + 0.10 * bourr) - 0.10 * h * np.exp(-((np.hypot(x, y) - 3.55) / 0.10) ** 2)
    m = Q.volume(f, (-4.5, -4.5, -1.1), (4.5, 4.5, 1.1), pas=0.065, relief=rl)
    x, y = m.v[:, 0], m.v[:, 1]
    m.att["barre"] = lisse(np.abs(x * 0.80 + y * 0.42 + 0.10 * np.sin(y * 2.1)), 0.30, 0.10) * (m.v[:, 2] > 0.2)
    pl = lambda q: q.tourne("y", 22).bouge(0, 0, 2.55)
    o.ajoute("pain", pl(m), ("encre_pain", encre_mat, dict(graine=3)), vif=40)
    t = np.linspace(0.35, TAU - 0.15, 300)
    o.ajoute("jonc", pl(F.tube(np.stack([4.18 * np.cos(t), 4.18 * np.sin(t), 0.05 * np.sin(3 * t)], 1), 0.34, section=F.poly(6))), CUIVRE_VERT, vif=50)
    for s in (-1, 1):
        o.ajoute(f"pied{s}", montant([(-3.4, s * 2.6, 0.05), (-3.5, s * 2.4, 1.8), (-3.3, s * 2.2, 3.7)], 0.6, 0.4, 30), CUIVRE_VERT, vif=50)


def encre_mat(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 1.2, 4, 0.6, 0.6, graine)
    c = g.mel((0.006, 0.007, 0.016), (0.035, 0.040, 0.085), (v * 0.7 + (g.att("courb") - 0.5) * 1.0).borne(0.05, 0.95))
    c = g.mel(c, (0.30, 0.31, 0.42), M.usure(g, p, graine, 0.60, 0.16) * 0.7)
    b = g.att("barre")
    c = g.mel(c, (0.30, 0.26, 0.46), b * 0.8)
    f = g.bruit(p, 0.5, 4, 0.6, 0, graine + 4).lisse(0.42, 0.66)
    return dict(couleur=c, rug=0.26, film=260.0, vernis=0.5, vernis_rug=0.12, relief=(v - 0.5) * 0.02, lueur=(0.42, 0.28, 1.0), force=b * f * 1.3)


@recette("thirteenth_tide_pearl", 13.0, az=12, el=10)
def thirteenth_tide_pearl(o):
    """Nacre de la treizième marée : légendaire. Une spirale ouverte, douze chambres, et la treizième qui flotte à côté."""
    A, b = 0.62, 0.158
    t1 = TAU * 2.42

    def champs(y, z):
        r = np.hypot(y, z) + 1e-9
        th = np.arctan2(z, y)
        s = (np.log(r / A) / b - th) / TAU
        n = np.ceil(s)
        w = s - n + 1  # 0 sur la paroi intérieure, 1 sur la paroi extérieure
        T = th + TAU * n
        l = r * (1 - math.exp(-b * TAU))
        return r, T, w, l

    def coquille(p, T0, T1, creux=True):
        y, z = p[..., 1], p[..., 2]
        r, T, w, l = champs(y, z)
        # une seule spire passe par chaque point du plan ; on borne l'angle total
        d = np.maximum((T - T1) * r, (T0 - T) * r)
        haut = l * 0.62 * np.sqrt(np.clip(1 - (2 * w - 1) ** 2 * 0.92, 0, 1))
        dos = -p[..., 0] - haut
        pas_ = (t1 - 3.2) / 12
        c = T + 0.42 * (1 - (2 * w - 1) ** 2) * (1 if creux else 1)
        k = (c - 3.2) / pas_
        cl = np.abs(k - np.round(k)) * pas_ * r
        mur = np.minimum(np.minimum(w, 1 - w) * l, np.where((k > -0.5), cl, 9))
        prof = haut * 0.80 * lisse(mur, 0.05, 0.42 * 1.0)
        av = p[..., 0] + prof
        return np.maximum(np.maximum(d, dos), av)
    na = ("nacre_spirale", nacre_spirale, {})
    lim = A * math.exp(b * (t1 + 0.01)) + 0.4
    m = Q.volume(lambda p: coquille(p, 0.4, t1), (-3.4, -lim, -lim), (0.15, lim, lim), pas=0.062, relief=lambda p: 0.012 * fbm(p, 0.5, 3, 3))
    m.att["face"] = lisse(m.normales()[:, 0], -0.2, 0.15)
    pl = lambda q: q.tourne("x", 28).tourne("z", 0).bouge(0, -0.5, 6.4)
    o.ajoute("spirale", pl(m), na, vif=60)
    # la treizième chambre
    n2 = Q.volume(lambda p: coquille(p, t1 + 0.06, t1 + 0.62), (-3.8, -lim * 1.15, -lim * 1.15), (0.15, lim * 1.15, lim * 1.15), pas=0.062)
    n2.att["face"] = lisse(n2.normales()[:, 0], -0.2, 0.15)
    a = t1 + 0.3
    dep = np.array([0.7, math.cos(a + 0.9) * 1.15, math.sin(a + 0.9) * 1.15])
    n2.bouge(*dep)
    ce = (n2.v.min(0) + n2.v.max(0)) / 2
    o.ajoute("treizieme", pl(n2), na, vif=60, flotte=True)
    perle = F.boule(0.85, centre=tuple(ce + [0.75, 0, 0]))
    o.ajoute("perle", pl(perle), ("perle_marine", M.lumiere, dict(couleur=(0.30, 0.72, 0.85), coeur=(0.80, 0.95, 1.0), force=1.9)), vif=80, flotte=True)
    # trois lignes de marée, en orfèvrerie, qui suivent la spire
    for k, (w, e) in enumerate(((0.985, 0.11), (0.86, 0.07), (0.74, 0.05))):
        T = np.linspace(t1 - TAU * 0.92 + 0.5 * k, t1 - 0.05 - 0.10 * k, 260)
        r1 = A * np.exp(b * T)
        r0 = A * np.exp(b * (T - TAU))
        r = r0 + (r1 - r0) * w
        l = r * (1 - math.exp(-b * TAU))
        c = np.stack([np.full_like(T, 0.06) if k == 0 else -0.02 + 0 * T, r * np.cos(T), r * np.sin(T)], 1)
        if k == 0:
            o.ajoute(f"maree{k}", pl(F.tube(c, lambda t: e * np.sin(np.pi * np.clip(t, 0.02, 0.98)) ** 0.4)), ("or_maree", M.orfevre, dict(graine=3)), vif=70)
    for k in range(3):
        R = lim * (1.02 + 0.075 * k)
        T = np.linspace(-2.75 + 0.22 * k, -0.95 + 0.30 * k, 160)
        c = np.stack([-0.7 + 0 * T, R * np.cos(T), R * np.sin(T)], 1)
        o.ajoute(f"onde{k}", F.tube(c, lambda t, k=k: (0.10 - 0.02 * k) * np.sin(np.pi * np.clip(t, 0.01, 0.99)) ** 0.6).bouge(0, -0.5, 6.4), ("or_maree", M.orfevre, dict(graine=3)), vif=70, flotte=True)


def nacre_spirale(g):
    """Nacre : reflets bleu vert et rose dans les chambres, dos brun rayé comme une vraie coquille."""
    p = g.pos()
    f = g.att("face")
    v = g.bruit(p, 1.6, 4, 0.55, 0.8, 3)
    inte = g.mel((0.50, 0.66, 0.68), (0.84, 0.72, 0.74), v.lisse(0.32, 0.66))
    inte = g.mel(inte, (0.045, 0.110, 0.130), M.crasse(g, p, 3, 0.60, 0.6) * 0.75)
    inte = g.mel(inte, (0.92, 0.90, 0.84), M.usure(g, p, 3, 0.60, 0.2) * 0.7)
    ext = g.mel((0.115, 0.075, 0.052), (0.62, 0.52, 0.42), ((p.long() * 5.0 + v * 4.0).sin() * 0.5 + 0.5))
    return dict(couleur=g.mel(ext, inte, f), rug=g.mel(0.35, 0.15, f), film=v * 260.0 + 300.0, metal=f * 0.22, sss=0.25, sss_rayon=0.15, sss_teinte=(0.8, 0.9, 1.0), vernis=0.9, vernis_rug=0.06, relief=(v - 0.5) * 0.02,
                lueur=(0.16, 0.62, 0.78), force=M.crasse(g, p, 3, 0.62, 0.5) * f * 0.42)


@recette("lisane_pearl", 11.0, az=20, el=20)
def lisane_pearl(o):
    """Nacre de Lisane : légendaire. Deux valves posées comme deux tasses ; entre elles, une perle qui bat."""
    def valve(u, v):
        a = v * TAU
        k = 1 + 0.035 * np.cos(13 * a) * u ** 3 - 0.10 * np.cos(a) * u
        r = u * 4.3 * k
        z = 2.35 * u ** 2.1 + 0.12 * np.cos(13 * a) * u ** 4
        return np.stack([r * np.cos(a), r * np.sin(a), z], -1)
    n = F.nappe(valve, 120 if F.fin() else 6, 416 if F.fin() else 20, ferme_v=True)
    if n.normales()[:, 2].sum() > 0:
        n.retourne()
    c = len(n.v)
    m = F.epaissit(n, 0.30)
    m.att["dedans"] = np.concatenate([np.zeros(c), np.ones(len(m.v) - c)])
    na = ("nacre_tasse", nacre, dict(dehors=(0.150, 0.115, 0.135)))
    o.ajoute("tasse_bas", m.copie().tourne("y", 9).bouge(0, 0, 1.0), na, vif=70)
    o.ajoute("tasse_haut", m.copie().tourne("x", 180).tourne("y", -32).bouge(-0.9, 0, 8.35), na, vif=70, flotte=True)
    o.ajoute("perle", F.boule(1.55, centre=(0.45, 0, 4.35)), ("perle_lisane", perle_mat, {}), vif=90, flotte=True)
    for k in range(3):
        t = np.linspace(-1.9 + 0.2 * k, 1.9 - 0.35 * k, 200)
        R = 2.35 + 0.62 * k
        o.ajoute(f"battement{k}", F.tube(np.stack([0.45 + R * np.cos(t), R * np.sin(t), 4.35 - 0.10 * k + 0 * t], 1), lambda q, k=k: (0.095 - 0.022 * k) * np.sin(np.pi * np.clip(q, 0.01, 0.99)) ** 0.5), ("or_maree", M.orfevre, dict(graine=3)), vif=70, flotte=True)
    p = F.tour([(0, 0), (1.9, 0.0, "v"), (2.05, 0.2), (1.35, 0.55), (1.0, 1.0), (1.25, 1.35), (0, 1.4)], relief=lambda t, s, r, z: 0.03 * np.cos(t * 13) * lisse(r, 1.4, 1.9))
    o.ajoute("pied", p, ("or_maree", M.orfevre, dict(graine=3)), vif=60)


def perle_mat(g):
    p = g.pos()
    v = g.bruit(p, 0.9, 3, 0.5, 0.8, 2)
    r = g.rasant()
    c = g.mel((0.86, 0.72, 0.76), (0.90, 0.88, 0.82), v)
    return dict(couleur=c, rug=0.10, sss=0.6, sss_rayon=0.4, sss_teinte=(1.0, 0.8, 0.8), film=380.0, vernis=1.0, vernis_rug=0.03, lueur=(1.0, 0.60, 0.52), force=r.lisse(0.65, 0.0) * 0.75)


@recette("rust_crust", 9.5, az=26, el=26)
def rust_crust(o):
    """Croûte de rouille : peu commune. Des feuilles de rouille qui se décollent en copeaux."""
    ro = ("rouille", rouille_mat, dict(graine=3))
    for k, (L, W, c, x, y, z, rx, ry, rz, h) in enumerate(((8.6, 6.4, 0.8, 0, 0, 1.0, 0, 6, 12, 0.55), (7.4, 5.6, 1.6, 0.2, 0.6, 1.7, 4, 3, -14, 0.40), (6.0, 4.9, 2.6, 0.5, -0.7, 2.3, -4, 5, 28, 0.32), (4.6, 3.8, 3.4, 0.2, 0.7, 2.9, 6, -3, -34, 0.26))):
        def f(u, v, L=L, W=W, c=c, k=k):
            a = v * TAU
            r = u * (1 + 0.13 * np.sin(3 * a + k) + 0.09 * np.sin(5 * a + 2 * k) + 0.07 * np.abs(((a * 1.9 + k) % 1) - 0.5))
            y_, x_ = r * L / 2 * np.cos(a), r * W / 2 * np.sin(a)
            e = np.clip((np.abs(y_) / (L / 2) - 0.35) / 0.65, 0, 1.2)
            return np.stack([x_, y_ * (1 - 0.06 * c * e ** 2), 0.62 * c * e ** 2.2 * (0.75 + 0.25 * np.sign(y_)) + 0.10 * np.sin(x_ * 1.7 + k)], -1)
        n = F.nappe(f, 110 if F.fin() else 4, 320 if F.fin() else 14, ferme_v=True)
        if n.normales()[:, 2].sum() < 0:
            n.retourne()
        m = F.epaissit(n, h)
        if F.fin():
            m = Q._arrondi(m, 1)
            m.gonfle(lambda p: 0.10 * fbm(p, 0.6, 5, k) - 0.16 * lisse(fbm(p, 1.0, 4, k + 7), 0.05, 0.30) + 0.05 * bosses(p, 0.5, 3, k))
        o.ajoute(f"feuille{k}", place(x, y, z, rx, ry, rz)(m), ro, vif=40)
    boucle(o, "anneau", (2.7, 2.2, 2.3), 1.35, (0.75, 0.85, 0.30), CUIVRE_1, 0.22)
    g = np.random.default_rng(5)
    o.ajoute("eclats", F.reunit([F.eclat(float(g.uniform(0.14, 0.42)), int(k), 9, (1.3, 1.0, 0.4)).bouge(g.uniform(1.0, 5.4), g.uniform(-5.0, 5.0), 0.14) for k in range(26 if F.fin() else 5)]), ro, vif=30)


def rouille_mat(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 1.2, 5, 0.62, 0.5, graine)
    w = g.bruit(p, 0.35, 5, 0.66, 0.2, graine + 2)
    t = v * 0.6 + w * 0.35 + (g.att("courb") - 0.5) * 0.7
    c = g.rampe(t.borne(0.15, 0.9), [(0.15, (0.040, 0.014, 0.010)), (0.38, (0.145, 0.040, 0.016)), (0.56, (0.36, 0.105, 0.022)), (0.72, (0.60, 0.235, 0.048)), (0.9, (0.72, 0.42, 0.150))])
    c = g.mel(c, (0.105, 0.215, 0.165), g.bruit(p, 0.9, 4, 0.6, 0, graine + 6).lisse(0.62, 0.70) * 0.6)
    c = g.mel(c, (0.018, 0.008, 0.007), M.crasse(g, p, graine, 0.44, 0.45) * 0.9)
    return dict(couleur=c, rug=0.93, relief=(w - 0.5) * 0.12)


@recette("furnace_glass", 9.5, az=24, el=16, carte=0.5)
def furnace_glass(o):
    """Verre de fourneau : peu commun. Une goutte de verre vert sombre qui garde la chaleur au centre."""
    def f(p):
        d = Q.ellipse(p, (0, 0, 3.6), (2.9, 3.4, 2.7))
        d = Q.union(d, Q.ellipse(p, (0.3, 1.5, 5.2), (1.6, 1.8, 1.7)), 0.9)
        d = Q.union(d, Q.chaine(p, np.array([(0.2, 2.2, 6.2), (0.3, 3.1, 7.8), (0.2, 3.3, 9.6)]), (0.95, 0.42, 0.20), 0.5), 0.8)
        for k, (y, x, z) in enumerate(((-2.4, 0.7, 0.9), (-0.9, 1.6, 0.35), (1.2, 1.5, 0.75), (2.5, 0.2, 0.55))):
            d = Q.union(d, Q.chaine(p, np.array([(x * 0.9, y * 0.95, 2.6), (x, y, z + 0.6), (x, y, z)]), (0.75, 0.30, 0.40), 0.4), 0.55)
        return d
    m = Q.volume(f, (-3.5, -4.0, -0.4), (3.5, 4.3, 10.2), pas=0.085, relief=lambda p: 0.10 * fbm(p, 1.6, 3, 4) - 0.05 * lisse(cretes(p, 2.0, 3, 5), 0.6, 0.9))
    o.ajoute("verre", m, ("verre_fourneau", M.liquide, dict(teinte=(0.20, 0.52, 0.30), absorbe=0.50, diffuse=0.02, trouble=0.5, graine=4, zmin=0.2, zmax=8, ior=1.52)), vif=60, clair=True)
    c = Q.volume(lambda p: Q.union(Q.ellipse(p, (0.2, 0, 3.5), (1.35, 1.7, 1.25)), Q.ellipse(p, (0.3, 1.3, 4.9), (0.7, 0.85, 0.8)), 0.6) + 0.35 * fbm(p, 0.9, 4, 3), (-2.2, -2.6, 1.5), (2.4, 3.0, 6.6), pas=0.09)
    o.ajoute("chaud", c, ("coeur_chaud", M.lumiere, dict(couleur=(1.0, 0.18, 0.012), coeur=(1.0, 0.55, 0.10), force=4.2)), flotte=True)
    g = np.random.default_rng(7)
    o.ajoute("bulles", F.reunit([F.boule(float(g.uniform(0.08, 0.24)), centre=(g.uniform(-1.6, 2.2), g.uniform(-2.4, 2.4), g.uniform(2.0, 5.8)), densite=0.5) for _ in range(18)]), ("bulle", M.verre, dict(teinte=(1, 1, 1))), flotte=True)
    t = np.linspace(0.25, TAU - 0.12, 260)
    o.ajoute("cercle", F.tube(np.stack([3.02 * np.cos(t), 3.52 * np.sin(t), 2.95 + 0.10 * np.sin(2 * t)], 1), 0.30, aplati=1.5), CUIVRE_1, vif=60)


@recette("beacon_wick", 11.0, az=24, el=24)
def beacon_wick(o):
    """Mèche de phare : rare. Une grosse tresse lovée, le bout encore rouge, pincée dans du cuivre verdi."""
    t = np.linspace(0, 1, 700 if F.fin() else 60)
    a = TAU * 2.35 * t
    r = 4.4 - 1.5 * t
    z = 0.85 + 2.3 * t
    sp = np.stack([r * np.cos(a), r * np.sin(a), z], 1)
    fin_ = F.courbe([sp[-1], sp[-1] + [-1.2, 1.4, 1.5], (0.2, 1.2, 5.6), (0.8, -0.2, 7.4), (0.5, -0.9, 9.2)], 260 if F.fin() else 14)
    ax = np.vstack([sp, fin_[3:]])
    ax = F.reechantillonne(ax, 1000 if F.fin() else 60)
    L = F.longueur(ax)[-1] if np.ndim(F.longueur(ax)) else F.longueur(ax)
    T_, N_, B_ = F.reperes(ax)
    s = np.linspace(0, 1, len(ax))
    me = ("meche_phare", meche_mat, dict(graine=3))
    n = 5 if F.fin() else 1
    for k in range(n):
        ph = TAU * (k / n + s * L / 3.4)
        c = ax + (0.52 * np.sin(ph))[:, None] * N_ + (0.30 * np.sin(2 * ph))[:, None] * B_ if F.fin() else ax
        m = F.tube(c, 0.42 if F.fin() else 0.80, n=10 if F.fin() else 6)
        m.att["bout"] = lisse(m.v[:, 2], 7.0, 8.9) * lisse(np.hypot(m.v[:, 0] - 0.5, m.v[:, 1] + 0.8), 1.8, 1.0)
        o.ajoute(f"brin{k}", m, me, vif=60)
    q = Paroi([(1.1, 0), (1.12, 1.3)])
    c = ax[int(len(ax) * 0.905)]
    d = T_[int(len(ax) * 0.905)]
    v = F.tour([(1.02, -0.62), (1.22, -0.60, "v"), (1.30, -0.35), (1.18, 0.0), (1.30, 0.35), (1.22, 0.60, "v"), (1.02, 0.62)], relief=lambda t, s, r, z: 0.04 * np.cos(t * 12))
    o.ajoute("pince", v.matrice(F.vers(d), c), CUIVRE_VERT, vif=50)
    b = F.courbe([c + [0.2, -1.2, 0], c + [0.4, -2.2, 0.2], c + [0.6, -3.0, -0.8], c + [0.5, -2.7, -1.9]], 60)
    o.ajoute("languette", F.tube(b, lambda t: 0.30 * (1 - 0.3 * t), section=F.poly(6)), CUIVRE_VERT, vif=60)
    g = np.random.default_rng(4)
    e = ax[-1]
    o.ajoute("etincelles", F.reunit([F.boule(float(g.uniform(0.05, 0.11)), centre=tuple(e + np.array([g.normal(0, 0.6), g.normal(0, 0.8), g.uniform(0.3, 2.2)]))) for _ in range(9)]), ("etincelle", M.lumiere, dict(couleur=(1.0, 0.36, 0.03), coeur=(1.0, 0.7, 0.25), force=4.0)), flotte=True)


def meche_mat(g, graine=0):
    s = M.corde(g, clair=(0.62, 0.52, 0.36), sombre=(0.26, 0.195, 0.115), graine=graine, fil=16.0)
    p = g.pos()
    b = g.att("bout") + (g.bruit(p, 0.7, 4, 0.6, 0.3, graine) - 0.5) * 0.35
    n = b.lisse(0.10, 0.42)
    s["couleur"] = g.mel(s["couleur"], (0.014, 0.011, 0.010), n)
    r = b.lisse(0.72, 0.98) * g.bruit(p, 0.35, 4, 0.6, 0, graine + 3).lisse(0.30, 0.62)
    s["lueur"], s["force"] = g.mel((1.0, 0.10, 0.006), (1.0, 0.45, 0.07), r), r * 4.0
    return s


@recette("empty_plate", 15.0, az=0, el=58)
def empty_plate(o):
    """Assiette vide : peu commune. Un grès simple, recollé à la sève, cerclé de cuivre."""
    s = [(0, 0.35), (2.8, 0.32, "v"), (3.0, 0.0, "v"), (3.8, 0.0, "v"), (4.2, 0.30), (6.2, 0.9), (7.2, 1.55)]
    v, _, _ = verre_et_liquide_(s, 0.36)
    fe = [np.array(q) for q in ([(-7.4, 1.6), (-4.2, 0.9), (-1.0, 1.3), (1.4, -0.4), (4.2, -0.9), (7.4, -2.6)], [(1.4, -0.4), (1.0, -3.2), (2.4, -5.6), (2.2, -7.4)], [(-1.0, 1.3), (-0.2, 4.4), (-1.4, 7.4)])]

    def rel(t, q, r, z):
        x = np.stack([r * np.cos(t), r * np.sin(t)], -1)
        k = np.zeros(r.shape)
        for c in fe:
            c = F.courbe(np.column_stack([c, np.zeros(len(c))]), 240)[:, :2]
            d = np.full(r.shape, 9.0)
            for i in range(0, 239, 1):
                d = np.minimum(d, np.hypot(x[..., 0] - c[i, 0], x[..., 1] - c[i, 1]))
            k = np.maximum(k, np.exp(-(d / 0.10) ** 2))
        return 0.02 * fbm(np.stack([x[..., 0], x[..., 1], z], -1), 1.4, 3, 3) + 0.06 * k
    m = F.tour(v, section=tourne_main(0.008, 6), relief=rel if F.fin() else None)
    x = m.v[:, :2]
    k = np.zeros(len(x))
    for c in fe:
        c = F.courbe(np.column_stack([c, np.zeros(len(c))]), 240)[:, :2]
        d = np.min(np.stack([np.hypot(x[:, 0] - q[0], x[:, 1] - q[1]) for q in c[::2]]), 0)
        k = np.maximum(k, lisse(d, 0.22, 0.13))
    m.att["joint"] = k
    o.ajoute("assiette", m, ("gres_recolle", gres_recolle, dict(graine=25)), vif=60)
    t = np.linspace(0.1, TAU - 0.14, 300)
    o.ajoute("cercle", F.tube(np.stack([7.18 * np.cos(t + 2.2), 7.18 * np.sin(t + 2.2), np.full_like(t, 1.58)], 1), 0.26), CUIVRE_1, vif=60)


def gres_recolle(g, graine=0):
    s = M.gres(g, email=(0.185, 0.175, 0.150), clair=(0.46, 0.435, 0.375), graine=graine, limite=None, craquele=0.4, moucheté=1.0)
    p = g.pos()
    j = g.att("joint")
    a = baie_mat(g, 3)
    s["couleur"] = g.mel(s["couleur"], a["couleur"], j)
    s["lueur"], s["force"] = (1.0, 0.34, 0.02), j * 0.30
    return s


# --- matières des bêtes --------------------------------------------------------------------------------------------

def meches(n, racine, bout, r, graine=0, frise=0.25, cotes=5, points=18, ecart=0.7):
    """Touffe de poils : `racine(g)` et `bout(g, p)` donnent les deux extrémités."""
    g = np.random.default_rng(graine)
    l = []
    for _ in range(n):
        a = np.asarray(racine(g), float)
        b = np.asarray(bout(g, a), float)
        m1 = a + (b - a) * 0.35 + np.array([0, 0, 0.25]) * np.linalg.norm(b - a) * 0.3
        m2 = a + (b - a) * 0.75 + g.normal(0, 0.10, 3) * np.linalg.norm(b - a)
        c = F.courbe([a, m1, m2, b], points)
        d = np.linalg.norm(b - a)
        s = np.linspace(0, 1, points)
        e = np.cross(b - a, g.normal(0, 1, 3))
        e /= max(1e-6, np.linalg.norm(e))
        c = c + (frise * np.sin(s * g.uniform(8, 13) + g.uniform(0, 6)) * s * (1 - 0.3 * s))[:, None] * e
        l.append(F.tube(c, lambda t: r * (0.55 + 0.75 * np.sin(np.pi * np.clip(t * 0.9 + 0.08, 0, 1))) * (1 - 0.75 * t ** 4), n=cotes))
    return F.reunit(l)


def poil_mat(g, clair=(0.34, 0.175, 0.080), sombre=(0.085, 0.036, 0.017), bout=(0.56, 0.36, 0.19), graine=0):
    p = g.pos()
    t = g.att("t")
    v = g.bruit(p, 0.55, 4, 0.6, 0.3, graine)
    c = g.mel(sombre, clair, (v * 0.9 + (g.att("courb") - 0.5) * 0.5).borne(0.1, 0.95))
    c = g.mel(c, bout, t.lisse(0.45, 1.0) * 0.6)
    c = g.mel(c, tuple(x * 0.25 for x in sombre), M.crasse(g, p, graine, 0.42, 0.5) * 0.85)
    return dict(couleur=c, rug=0.55, sss=0.15, sss_rayon=0.08, voile=0.6, voile_teinte=bout)


@recette("caravan_hide_tuft", 11.0, az=22, el=16)
def caravan_hide_tuft(o):
    """Touffe de caravane : commune. Des mèches de laine rousse, épaisses, qui bouclent au bout ; un brin de corde les tient."""
    g = np.random.default_rng(7)
    rousse = ("laine_rousse", poil_mat, dict(graine=2, clair=(0.40, 0.205, 0.092), sombre=(0.115, 0.048, 0.022), bout=(0.66, 0.44, 0.24)))
    fibre = lambda t: 1 + 0.085 * np.cos(9 * t) + 0.05 * np.cos(17 * t + 1.0)

    def meche(p0, d, lat, L, r, dx, boucle=1.0):
        q = [p0, p0 + d * L * 0.34 + [dx * 0.5, 0, 0], p0 + d * L * 0.68 + [dx * 0.95, 0, 0] - lat * 0.15, p0 + d * L * 0.95 + [dx * 1.15, 0, 0] + lat * 0.55 * boucle,
             p0 + d * L * 0.93 + [dx * 1.35, 0, 0] + lat * 1.55 * boucle, p0 + d * L * 0.76 + [dx * 1.30, 0, 0] + lat * 1.62 * boucle, p0 + d * L * 0.74 + [dx * 1.2, 0, 0] + lat * 1.05 * boucle]
        c = F.courbe(np.array(q), 110 if F.fin() else 9)
        s = np.linspace(0, 1, len(c))
        if F.fin():
            c = c + (0.09 * np.sin(s * 34 + g.uniform(0, 6)) * s)[:, None] * np.array([1.0, 0, 0]) + (0.08 * np.sin(s * 29 + g.uniform(0, 6)) * s)[:, None] * lat
        ep = lambda t: r * (0.46 + 0.62 * np.sin(np.pi * np.clip(t * 0.80 + 0.10, 0, 1))) * (1 - 0.86 * t ** 3.2)
        return F.tube(c, ep, n=44 if F.fin() else 4, section=fibre if F.fin() else None, vrille=g.uniform(1.4, 2.4) * (1 if lat[1] > 0 else -1) if F.fin() else 0.0)
    l = []
    for couche, (n, L0, x0, r) in enumerate(((13, 6.6, -1.35, 0.80), (12, 7.6, 0.0, 0.86), (11, 5.9, 1.35, 0.84))):
        n = n if F.fin() else 4
        for k in range(n):
            an = (2 * (k + 0.5) / n - 1) * (1.52 - 0.10 * couche) + g.normal(0, 0.07)
            d = np.array([0.0, math.sin(an), math.cos(an)])
            lat = np.array([0.0, math.cos(an), -math.sin(an)]) * (1 if an + g.normal(0, 0.12) >= 0 else -1)
            l.append(meche(np.array([x0 * 0.35, 0.70 * math.sin(an), 2.1]), d, lat, L0 - 1.0 * abs(an) + g.uniform(-0.45, 0.55), r * g.uniform(0.86, 1.10), x0 + g.normal(0, 0.25), g.uniform(0.75, 1.1)))
    o.ajoute("laine", F.reunit(l), rousse, vif=70)
    # les racines, évasées sous le lien
    l = []
    for k in range(20 if F.fin() else 6):
        a = TAU * k / (20 if F.fin() else 6) + g.uniform(-0.1, 0.1)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        c = F.courbe([d * 0.75 + [0, 0, 2.2], d * 1.0 + [0, 0, 1.4], d * (1.9 + g.uniform(-0.2, 0.3)) + [0, 0, 0.45], d * (2.6 + g.uniform(-0.3, 0.4)) + [0, 0, 0.12]], 40)
        l.append(F.tube(c, lambda t: 0.62 * (1 - 0.72 * t ** 2), n=30 if F.fin() else 4, section=fibre if F.fin() else None, vrille=0.8 if F.fin() else 0.0))
    o.ajoute("racines", F.reunit(l), ("laine_racine", poil_mat, dict(graine=5, clair=(0.27, 0.130, 0.058), sombre=(0.070, 0.030, 0.015), bout=(0.40, 0.235, 0.120))), vif=70)
    s = np.linspace(0, TAU * 3.1, 380)
    o.ajoute("lien", F.corde(np.stack([1.55 * np.cos(s), 1.72 * np.sin(s), 1.62 + 1.05 * s / s[-1] + 0.05 * np.sin(s * 2)], 1), 0.24, poils=0.09, graine=2), FICELLE)
    for k, d in enumerate(((1.0, 1.5, -1.4), (1.2, -0.9, -1.6))):
        o.ajoute(f"bout{k}", F.corde(F.courbe([(1.45, 0.2, 2.3), (2.3, 0.2 + d[1] * 0.5, 2.1), (2.4, 0.2 + d[1], 1.3), (2.6, 0.2 + d[1] * 1.3, 2.3 + d[2])], 70), 0.18, poils=0.12, graine=k), FICELLE)


@recette("glider_down", 11.5, az=20, el=22)
def glider_down(o):
    """Duvet de griffon : peu commun. Un bouquet de duvet pâle et une rémige, serrés dans un cercle de cuivre."""
    bl = ("duvet", poil_mat, dict(clair=(0.78, 0.74, 0.66), sombre=(0.42, 0.38, 0.33), bout=(0.93, 0.90, 0.84), graine=3))
    g0 = np.random.default_rng(5)
    for k in range(7 if F.fin() else 4):
        a = -1.25 + 2.5 * k / (6 if F.fin() else 3)
        L = 7.2 - 1.6 * abs(a) + g0.uniform(-0.4, 0.4)
        d = np.array([0.35 + 0.35 * math.cos(3 * a), math.sin(a), math.cos(a) * 0.95])
        d /= np.linalg.norm(d)
        p0 = np.array([0.2, 0.25 * a, 2.1])
        ax = F.courbe([p0, p0 + d * L * 0.5 + [0, 0, 0.25], p0 + d * L + np.array([0.3, 0.5 * math.sin(a), -0.5])], 90)
        if F.fin():
            l = []
            for j in range(12, 88):
                s = j / 89
                w = 1.9 * math.sin(math.pi * min(1, s * 1.04)) ** 0.6 * (1 - 0.25 * s)
                t = ax[min(89, j + 1)] - ax[j - 1]
                t /= np.linalg.norm(t)
                for q in range(9):
                    b = g0.uniform(0, TAU)
                    e1 = np.cross(t, [1, 0, 0]); e1 /= np.linalg.norm(e1)
                    e2 = np.cross(t, e1)
                    n = e1 * math.cos(b) + e2 * math.sin(b) * 0.65
                    c = F.courbe([ax[j], ax[j] + n * w * 0.55 + t * w * 0.25, ax[j] + n * w * g0.uniform(0.8, 1.1) + t * w * g0.uniform(0.35, 0.8) + g0.normal(0, 0.10, 3)], 8)
                    l.append(F.tube(c, lambda u: 0.036 * (1 - 0.6 * u), n=3))
            o.ajoute(f"plume{k}", F.reunit(l), bl, vif=80)
        else:
            m = feuille_simple(L, 3.0, creux=0.35, chute=0.06, epais=0.5)
            R = F.vers(d)
            o.ajoute(f"plume{k}", m.matrice(np.stack([np.cross(d, [1, 0, 0]) / np.linalg.norm(np.cross(d, [1, 0, 0])), d, np.array([1, 0, 0]) - d * d[0]], 1), p0), bl, vif=60)
        o.ajoute(f"rachis{k}", F.tube(ax, lambda t: 0.085 * (1 - 0.7 * t), n=None if F.fin() else 3), ("rachis", M.ivoire, dict(clair=(0.72, 0.66, 0.54), sombre=(0.40, 0.34, 0.25))), vif=70)
    # la rémige : grande plume rayée
    def rem(u, v):
        s = 2 * v - 1
        w = (0.62 if True else 1) * np.where(s > 0, 1.35, 0.85) * np.sin(np.pi * np.clip(0.06 + u * 0.92, 0, 1) ** 0.75) ** 0.55
        w = w * (1 - 0.22 * (np.abs(((u * 7.3) % 1) - 0.5) < 0.035) * np.abs(s) ** 2)
        y = s * w * 1.25
        z = u * 8.4
        return np.stack([-0.35 + 0.30 * np.abs(s) ** 1.6 * w - 0.7 * u ** 2, y + 1.0 * u ** 2, z + 0.75 * np.abs(s) * w], -1)
    m = F.epaissit(F.nappe(rem, 220 if F.fin() else 8, 70 if F.fin() else 4), 0.05)
    o.ajoute("remige", m.tourne("x", -20).bouge(1.35, 1.0, 2.6), ("remige", remige_mat, {}), vif=80)
    o.ajoute("tuyau", F.tube(F.courbe([(1.0, 0.2, 0.0), (1.05, 0.55, 1.6), (1.32, 1.05, 2.9), (0.75, 5.0, 10.2)], 80), lambda t: 0.17 * (1 - 0.72 * t)), ("rachis", M.ivoire, dict(clair=(0.72, 0.66, 0.54), sombre=(0.40, 0.34, 0.25))), vif=70)
    q = Paroi([(1.05, 0.9), (1.10, 1.9), (1.25, 2.8)])
    o.ajoute("pied", F.tour([(0, 0.2), (0.75, 0.2), (0.95, 1.2), (1.05, 2.4), (0, 2.6)], relief=lambda t, s, r, z: 0.10 * np.sin(t * 15) * lisse(r, 0.4, 0.8)), ("rachis", M.ivoire, dict(clair=(0.72, 0.66, 0.54), sombre=(0.40, 0.34, 0.25))), vif=60)
    cerclage(o, q, 1.75, 1.05, 0.24, graine=4, matiere=CUIVRE_1, angle=1.9)


def remige_mat(g):
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    b = ((v - 0.5).abs() * 60.0 + u * 210.0).sin() * 0.5 + 0.5
    c = g.mel((0.105, 0.085, 0.070), (0.34, 0.285, 0.225), b * 0.45 + g.bruit(p, 0.8, 3, 0.5, 0, 2) * 0.5)
    r = ((u * 5.2 + (v - 0.5).abs() * 1.1).frac() - 0.5).abs().lisse(0.14, 0.09)
    c = g.mel(c, (0.70, 0.63, 0.50), r * 0.85)
    c = g.mel(c, (0.80, 0.74, 0.62), (v - 0.5).abs().lisse(0.03, 0.0))
    return dict(couleur=c, rug=0.55, relief=b * 0.010, voile=0.3)
