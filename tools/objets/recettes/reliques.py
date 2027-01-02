"""Reliques gagnées en jeu : le sceau qui sauve une fois, le charme des courants, et le Cœur d'Oréa, seul au monde."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import TAU
from .forge import AMBRE, CORDE, CU, CU_V, IV, ambre_clair, lum, nacre_mat
from .outils import VENT

OR = ("or_relique", M.orfevre, dict(graine=7))


# ---- sceau ------------------------------------------------------------------------------------------------------------
@recette("rebirth_seal", 11.0, az=-14, el=12, budget=5000)
def rebirth_seal(o):
    """Sceau de Renaissance : légendaire. « Il empêche qu'on vous prenne tout d'un seul coup. Une fois. »

    Un anneau de nacre à treize écailles : douze tiennent, la treizième est partie. Un seul fil d'or enjambe la brèche. Au milieu,
    une goutte de sève flotte ; quand le sceau sert, elle prend la place de l'écaille manquante."""
    C = np.array([0.0, 0.0, 5.4])
    R, trou = 3.35, math.radians(52)                     # la brèche s'ouvre en haut à droite
    q = TAU / 13

    def ecart(a):
        return (a - trou + math.pi) % TAU - math.pi

    def corps(p):
        r, a = np.hypot(p[..., 1], p[..., 2]), np.arctan2(p[..., 2], p[..., 1])
        d = np.hypot((r - R) / 1.30, p[..., 0] / 0.78)
        t = (np.power(np.abs((r - R) / 1.30) ** 2.6 + np.abs(p[..., 0] / 0.78) ** 2.6, 1 / 2.6) - 1) * 0.78
        b = (q * 0.56 - np.abs(ecart(a))) * r
        return Q.moins(t, -b, 0.10) + 0 * d
    m = Q.volume(corps, (-1.2, -5, -5), (1.2, 5, 5), pas=0.050 if F.fin() else None)
    if F.fin():
        r, a = np.hypot(m.v[:, 1], m.v[:, 2]), np.arctan2(m.v[:, 2], m.v[:, 1])
        u = ecart(a) / q
        k = np.abs(u - np.round(u))                      # 0 au milieu d'une écaille
        w = (r - R) / 1.30
        bord = 0.5 - np.hypot(k, 0) - 0.10 * (w + 0.3) ** 2
        joint = np.exp(-(bord * q * R / 0.10) ** 2)
        cerne = np.abs(np.sin((np.hypot(k * 2.2, (w + 1.0) * 0.8)) * 13.0))
        face = lisse(np.abs(m.v[:, 0]), 0.30, 0.55)
        m.gonfle(face * (0.16 * (1 - (2 * k) ** 2) - 0.20 * joint - 0.035 * cerne ** 6) + 0.010 * fbm(m.v, 0.5, 3, 4))
        m.att["bout"] = lisse(np.abs(ecart(a)) - q * 0.56, 0.055, 0.02)
    o.ajoute("anneau", m.bouge(*C), ("nacre_sceau", nacre_mat, dict(graine=5, a=(0.62, 0.76, 0.77), b=(0.92, 0.70, 0.68))), vif=40)
    # sertissures d'or aux deux lèvres de la brèche, et le fil qui les tient ensemble
    for s in (-1, 1):
        a = trou + s * (q * 0.56 + 0.055)
        t = np.linspace(0, TAU, 80, endpoint=False)
        d, n = np.array([0, math.cos(a), math.sin(a)]), np.array([0, -math.sin(a), math.cos(a)])
        e = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.8, np.sign(np.sin(t)) * np.abs(np.sin(t)) ** 0.8
        c = C + d * R + e[0][:, None] * d * 1.38 + e[1][:, None] * np.array([1.0, 0, 0]) * 0.88
        o.ajoute(f"serti{s}", F.tube(c, 0.17, ferme=True), OR, vif=60)
    f = lambda x: C + np.array([x[0], x[1] * math.cos(x[2]), x[1] * math.sin(x[2])])
    fil = F.courbe([f((0.95, R + 0.15, trou - q * 0.95)), f((1.02, R + 0.15, trou - q * 0.62)), f((0.55, R + 0.10, trou - q * 0.25)), f((0.60, R + 0.2, trou + q * 0.05)), f((0.50, R + 0.05, trou + q * 0.35)), f((1.02, R + 0.1, trou + q * 0.62)), f((0.95, R - 0.1, trou + q * 0.95))], 160)
    o.ajoute("fil", F.tube(fil, 0.085), OR, vif=80)
    t = np.linspace(0, TAU, 70, endpoint=False)
    n = np.stack([(0.24 + 0.10 * np.cos(3 * t)) * np.cos(2 * t), (0.24 + 0.10 * np.cos(3 * t)) * np.sin(2 * t), 0.15 * np.sin(3 * t)], 1)
    o.ajoute("noeud", F.tube(n, 0.085, ferme=True).matrice(F.vers(fil[84] - fil[76]), fil[80]), OR, vif=80)
    # la goutte : une graine vrillée, un germe roulé dedans
    def goutte(p):
        z = p[..., 2]
        h = np.clip((z + 1.55) / 3.5, 0, 1)
        r = 1.18 * np.sin(np.pi * h ** 0.80) ** 0.85
        a = np.arctan2(p[..., 1], p[..., 0]) + z * 0.62
        return (np.hypot(p[..., 0], p[..., 1]) - r * (1 + 0.055 * np.cos(5 * a))) * 0.62
    g = Q.volume(goutte, (-1.6, -1.6, -1.7), (1.6, 1.6, 2.1), pas=0.036 if F.fin() else None)
    if F.fin():
        x, z = g.v[:, 1], g.v[:, 2] + 0.10
        r, a = np.hypot(x, z), np.arctan2(z, x)
        sp = np.abs((np.log(np.maximum(r, 0.03) / 0.16) / 0.30 - a) / TAU % 1 - 0.5) * 2
        g.att["germe"] = lisse(sp, 0.42, 0.10) * lisse(r, 0.86, 0.74) * (g.v[:, 0] > 0.2)
        g.gonfle(-0.055 * g.att["germe"])
    o.ajoute("goutte", g.bouge(*C), ("seve_vive", seve_vive, dict(graine=4)), vif=60, flotte=True)
    # trois lignes de marée : elles naissent de part et d'autre de la brèche et font le tour
    for k in range(3):
        r = 5.02 + 0.40 * k
        a = np.linspace(trou + 0.42 + 0.22 * k, trou + TAU - 0.42 - 0.34 * k, 320)
        o.ajoute(f"maree{k}", F.tube(np.stack([0 * a, (r + 0.07 * np.sin(a * 3 + 1.4 * k)) * np.cos(a), (r + 0.07 * np.sin(a * 3 + 1.4 * k)) * np.sin(a)], 1) + C, lambda u, k=k: (0.120 - 0.022 * k) * np.sin(np.pi * np.clip(u, 0.01, 0.99)) ** 0.30), OR, vif=70, flotte=True)
    c = [float(x) for x in C]
    o.reperes = dict(foyer=tuple(c), lueur=AMBRE["couleur"], axe_flottant=dict(pieces=[
        dict(piece="goutte", centre=c, axe=[0, 0, 1], genre="flotte", tour_s=5.0), dict(piece="maree0", avec=["maree1", "maree2"], centre=c, axe=[1, 0, 0], genre="tourne", tour_s=39.0)]))


def seve_vive(g, graine=0):
    """Sève de Titan encore chaude : plus claire au cœur, le germe luit."""
    r = ambre_clair(g, graine=graine, clair=(1.0, 0.44, 0.06), sombre=(0.62, 0.14, 0.010), nuage=0.6)
    b = g.rasant().lisse(0.05, 0.75)
    e = g.att("germe")
    r["lueur"] = g.mel(g.mel((1.0, 0.36, 0.02), (0.90, 0.10, 0.002), b), (1.0, 0.62, 0.12), e)
    r["force"] = (1 - b) * 0.75 + 0.18 + e * 1.1
    return r


# ---- charme -----------------------------------------------------------------------------------------------------------
@recette("wind_charm", 17.0, az=22, el=8)
def wind_charm(o):
    """Charme des Courants : rare. Un anneau ouvert, une hélice qui tourne sans vent, trois tubes qui penchent, et un fanion qui flotte
    toujours du même côté : celui d'où vient l'orage."""
    C = np.array([0.0, -0.6, 10.6])
    R = 4.4
    a = np.linspace(math.radians(118), math.radians(118 + 322), 260)
    an = np.stack([0 * a, R * np.cos(a), R * np.sin(a)], 1) + C
    m = F.tube(an, lambda u: 0.52 * (1 - 0.55 * np.abs(2 * u - 1) ** 6) * (1 + (0.10 * np.cos(u * TAU * 21) if F.fin() else 0)), aplati=0.8, haut=(1, 0, 0))
    o.ajoute("anneau", m, CU_V, vif=50)
    for k, s in ((0, -1), (-1, 1)):                      # les deux bouts s'enroulent en crosse
        d = an[1] - an[0] if k == 0 else an[-2] - an[-1]
        d = d / np.linalg.norm(d)
        n = (C - an[k]) / R
        t = np.linspace(0, 4.4, 60)
        r = 0.95 * np.exp(-0.30 * t)
        q = an[k] - n * 0.95 + (n * np.cos(t)[:, None] - d * np.sin(t)[:, None]) * r[:, None]
        o.ajoute(f"crosse{k}", F.tube(q, lambda u: 0.27 * (1 - 0.55 * u)), CU_V, vif=60)
    # l'hélice : une lame qui vrille autour de son axe, un filet de lumière sur la tranche
    H = 3.35

    def lame(u, v):
        z = (v - 0.5) * 2 * H
        w = 2.35 * np.sin(np.pi * np.clip(v, 0.0, 1.0)) ** 0.75 + 0.05
        t = v * TAU * 1.35 + 0.5
        x = (2 * u - 1) * w
        return np.stack([x * np.cos(t), x * np.sin(t), z], -1)
    h = F.nappe(lame, 90 if F.fin() else 2, 300 if F.fin() else 14)
    if F.fin():
        x = h.att["u"] * 2 - 1
        h.gonfle(0.05 * np.abs(np.sin(x * 9.0)) + 0.03 * fbm(h.v, 0.9, 4, 3))
    o.ajoute("helice", F.epaissit(h, 0.12).bouge(*C), ("cuivre_helice", M.cuivre, dict(graine=9, oxy=0.75, use=0.9)), vif=50, flotte=True)
    v = np.linspace(0.03, 0.97, 200)
    for k, u in enumerate((0.0, 1.0)):
        o.ajoute(f"filet{k}", F.tube(lame(np.full(200, u), v) + C, lambda s: 0.085 * np.sin(np.pi * np.clip(s, 0.02, 0.98)) ** 0.4), lum("filet_vent", VENT, 1.5), vif=80, flotte=True)
    o.ajoute("axe", F.tube(np.array([[0, 0, -R], [0, 0, R]]) + C, 0.10), CU_V, vif=60)
    for s in (-1, 1):
        o.ajoute(f"pivot{s}", F.boule((0.30, 0.30, 0.36), centre=tuple(C + [0, 0, s * (H + 0.15)])), CU_V, vif=60)
    # trois tubes de longueurs différentes, tous penchés par le même courant
    g = np.random.default_rng(3)
    for k, (y, L, r) in enumerate(((-3.0, 3.9, 0.46), (-0.7, 5.0, 0.52), (1.7, 3.2, 0.42))):
        d = np.array([0.10 * (k - 1), 0.30 + 0.05 * k, -1.0])
        d /= np.linalg.norm(d)
        p0 = np.array([0.0, C[1] + y + 0.6, C[2] - math.sqrt(max(R ** 2 - (y + 0.6) ** 2, 0.1)) - 0.35])
        p1 = p0 + d * 1.15
        o.ajoute(f"fil{k}", F.corde(np.stack([p0, (p0 + p1) / 2 + [0.05, 0, 0], p1]), 0.10, poils=0.03), CORDE, vif=70)
        t = F.tour([(0, 0.1), (r * 0.6, 0.0), (r, 0.22, "v"), (r, L, "v"), (r * 0.80, L, "v"), (r * 0.78, 0.5), (0, 0.45)], relief=lambda t_, s, q, z, r=r, L=L: (0.045 * np.exp(-((z - 0.75) / 0.07) ** 2) + 0.045 * np.exp(-((z - L + 0.35) / 0.07) ** 2) + 0.012 * fbm(np.stack([q * np.cos(t_), q * np.sin(t_), z], -1), 0.5, 3, k)) * (q > r * 0.9))
        o.ajoute(f"tube{k}", t.matrice(F.vers(d), p1), CU_V if k != 1 else CU, vif=40)
        o.ajoute(f"oeillet{k}", F.tube(np.stack([0 * (w := np.linspace(0, TAU, 40, endpoint=False)), 0.20 * np.cos(w), 0.20 * np.sin(w)], 1) + p1, 0.07, ferme=True), CU_V, vif=60)
    # le fanion : il flotte à l'horizontale, bord pâle, trois plis qui courent
    def fanion(u, v):
        x = u * 8.4
        h = (v - 0.5) * (2.7 - 1.35 * u) * (1 + 0.05 * np.sin(u * 17))
        y = C[1] + 2.6 + x * 0.97
        z = C[2] + R - 0.25 + h - 0.26 * x * 0.30 + 0.42 * np.sin(u * 7.2 + 0.4) * u ** 0.6 + 0.10 * np.sin(u * 15 + v * 2)
        return np.stack([0.75 * np.sin(u * 9.4 + v * 0.9 + 0.3) * u ** 0.7 + 0.22 * np.sin(u * 19 + v * 2.6), y, z], -1)
    f = F.nappe(fanion, 420 if F.fin() else 12, 130 if F.fin() else 3)
    if F.fin():                                          # le bout s'effiloche
        u, w = f.att["u"], f.att["v"]
        k = lisse(u, 0.80, 1.0) * (0.5 + 0.5 * fbm(np.stack([w * 9, 0 * w, 0 * w], -1), 0.6, 3, 5))
        f.v[:, 1] -= 1.7 * k * lisse(u, 0.80, 1.0)
    o.ajoute("fanion", F.epaissit(f, 0.05 if F.fin() else 0.09), ("toile_fanion", fanion_mat, dict(graine=6)), vif=70, flotte=True)
    t = np.linspace(0, TAU, 40)
    o.ajoute("lien_fanion", F.reunit([F.corde(np.stack([0.62 * np.cos(t), C[1] + 2.55 + 0.32 * np.sin(t), 0 * t + C[2] + 3.62 + e], 1), 0.12, poils=0.04) for e in (0.0, 0.26)]), CORDE, vif=70)
    c = [float(x) for x in C]
    o.reperes = dict(foyer=tuple(c), lueur=VENT["couleur"], axe_flottant=dict(pieces=[dict(piece="helice", avec=["filet0", "filet1"], centre=c, axe=[0, 0, 1], genre="tourne", tour_s=4.0)]))


def fanion_mat(g, graine=0):
    r = M.toile(g, clair=(0.052, 0.115, 0.190), sombre=(0.014, 0.030, 0.062), graine=graine, sale=0.5)
    v, u, p = g.att("v"), g.att("u"), g.pos()
    b = (v - 0.5).abs().lisse(0.385, 0.41)
    r["couleur"] = g.mel(r["couleur"], (0.62, 0.55, 0.40), b * 0.92)
    s = ((u * 26.0).sin() * 0.16 + 0.0)
    onde = ((v - 0.5) * 5.0 - s).abs().lisse(0.16, 0.08) * u.lisse(0.06, 0.10) * u.lisse(0.80, 0.72)
    r["couleur"] = g.mel(r["couleur"], (0.62, 0.55, 0.40), onde * 0.9)
    return r


# ---- le Cœur ----------------------------------------------------------------------------------------------------------
COEUR = np.array([0.0, 0.0, 9.2])


def forme_coeur(p):
    """Un vrai cœur, pas un dessin de cœur : deux ventricules, deux oreillettes, la pointe de côté."""
    q = p - COEUR
    a = Q.ellipse(q, (0.0, 0.55, -0.4), (3.15, 3.35, 4.35))
    b = Q.ellipse(q, (0.75, -1.65, 0.0), (2.75, 2.65, 3.55))
    c = Q.cone(q, (0.1, 0.5, -2.0), (0.35, 1.35, -5.6), 2.35, 0.55)
    d = Q.ellipse(q, (-0.35, 2.15, 3.15), (2.0, 1.95, 1.65))
    e = Q.ellipse(q, (0.15, -2.35, 3.00), (1.95, 1.85, 1.65))
    return Q.union(Q.union(Q.union(a, b, 0.7), c, 1.1), Q.union(d, e, 0.6), 0.7)


def surface(points, k=0.0):
    """Ramène des points sur la peau du cœur, `k` centimètres au-dessus."""
    p = np.asarray(points, float).copy()
    for _ in range(24):
        d = forme_coeur(p)
        g = np.stack([forme_coeur(p + np.eye(3)[j] * 0.02) - forme_coeur(p - np.eye(3)[j] * 0.02) for j in range(3)], 1) / 0.04
        p = p - (d - k)[:, None] * g / np.maximum((g ** 2).sum(1, keepdims=True), 1e-6) * 0.9
    return p


@recette("heart_orea", 23.0, az=14, el=14, budget=5000)
def heart_orea(o):
    """Le Cœur d'Oréa : mythique, seul au monde. Un cœur de sève prise en ambre, réparé à l'or, encore tiède.

    Une ville minuscule a poussé dans l'aorte coupée, fenêtres allumées : tout le jeu tient dans la main. Rien ne porte le cœur ;
    les cinq éclats de sa coque s'ouvrent autour comme une fleur, sans le toucher, et une lumière bat dans les fentes."""
    def relief(p):
        q = p - COEUR
        a = np.arctan2(q[..., 1], q[..., 0])
        fib = np.sin((a * 2.2 + q[..., 2] * 0.85 + 0.9 * fbm(p, 3.0, 3, 5)) * 7.0)        # fibres en spirale, comme un muscle
        return 0.050 * fib + 0.10 * fbm(p, 1.7, 4, 6)
    m = Q.volume(forme_coeur, (-4.6, -5.6, 2.2), (4.6, 5.4, 15.6), pas=0.085 if F.fin() else None, relief=relief if F.fin() else None)
    if F.fin():
        d1, d2, _ = cellules(m.v * (1, 1, 0.80) + 0.5 * np.stack([fbm(m.v, 1.6, 3, 11 + k) for k in range(3)], 1), 3.0, 21)
        f = np.exp(-((d2 - d1) / 0.050) ** 2)
        f = f * lisse(fbm(m.v, 3.6, 2, 9), -0.30, 0.10)
        m.att["fente"] = f
        m.att["autour"] = np.exp(-((d2 - d1) / 0.20) ** 2) * lisse(fbm(m.v, 3.6, 2, 9), -0.30, 0.10)
        m.gonfle(-0.10 * f)
    o.ajoute("coeur", m, ("coeur_ambre", coeur_mat, dict(graine=5)), vif=60)
    # couture d'or : trois coronaires qui descendent en se divisant
    g = np.random.default_rng(12)
    br = [([(2.6, 0.3, 12.0), (3.2, -0.2, 10.0), (3.1, 0.4, 7.8), (2.2, 1.1, 5.4), (1.0, 1.5, 3.9)], 0.185), ([(3.1, -0.3, 9.6), (3.2, -1.6, 8.0), (2.4, -2.4, 6.4)], 0.125), ([(3.1, 0.4, 7.9), (2.8, 1.9, 6.9), (1.6, 2.9, 5.9)], 0.120),
          ([(2.0, 2.4, 11.6), (1.9, 3.3, 10.0), (1.3, 3.7, 8.4)], 0.110), ([(2.2, -3.0, 11.2), (1.7, -4.0, 9.8), (1.1, -4.0, 8.0)], 0.110), ([(2.4, 1.0, 5.9), (1.8, 0.0, 4.9), (1.0, -0.2, 4.2)], 0.090),
          ([(-2.6, 0.2, 11.6), (-3.2, 0.6, 9.4), (-2.6, 0.9, 6.6), (-1.0, 1.4, 4.4)], 0.17), ([(-3.1, 0.5, 9.0), (-2.4, -2.0, 7.8), (-1.2, -3.2, 7.0)], 0.115)]
    for k, (pts, r) in enumerate(br):
        c = surface(F.courbe(pts, 90), 0.02)
        o.ajoute(f"or{k}", F.tube(c, lambda t, r=r, k=k: r * (1 - 0.72 * t) * (1 + 0.16 * np.sin(t * 31 + k)), n=None if F.fin() else 3), OR, vif=70)
    # l'aorte coupée est un rempart : une ville a poussé dedans
    os_ = ("ivoire_vaisseau", M.ivoire, dict(graine=12, clair=(0.80, 0.68, 0.52), sombre=(0.36, 0.215, 0.120)))
    ax = np.array([0.15, 0.35])
    m = F.tour([(1.62, 0.0), (1.42, 0.8), (1.45, 1.6), (1.72, 2.5), (1.98, 3.0, "v"), (1.80, 3.06, "v"), (1.62, 2.72), (0, 2.66)], relief=lambda t, s_, r, z: (0.045 * np.sin(z * 7.5 + 0.5 * np.sin(3 * t)) + 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.9, 4, 3)) * (r > 1.3) * (z < 2.8))
    o.ajoute("rempart", m.bouge(ax[0], ax[1], 12.0), os_, vif=45)
    t = np.linspace(0, TAU, 90, endpoint=False)
    o.ajoute("couronne", F.tube(np.stack([ax[0] + 1.90 * np.cos(t), ax[1] + 1.90 * np.sin(t), 15.05 + 0.05 * np.sin(5 * t)], 1), 0.135, ferme=True), OR, vif=70)
    murs, domes, fleches = [], [], []
    for k, (r, an_, R, h) in enumerate(((0.0, 0.0, 0.62, 2.55), (1.12, 0.15, 0.42, 1.45), (1.14, 1.35, 0.40, 1.95), (1.16, 2.55, 0.44, 1.25), (1.12, 3.75, 0.38, 2.10), (1.14, 5.0, 0.43, 1.60))):
        c = (ax[0] + r * math.cos(an_), ax[1] + r * math.sin(an_), 14.55)
        m = F.tour([(R * 1.12, 0.0), (R * 0.98, 0.25), (R * 0.90, h * 0.92), (R * 1.16, h, "v"), (0, h, "v")], n=None if F.fin() else 6)
        if F.fin():                                      # des fenêtres allumées, deux étages
            q, z = np.arctan2(m.v[:, 1], m.v[:, 0]), m.v[:, 2]
            f = np.zeros(len(q))
            for e, z0 in enumerate((h * 0.42, h * 0.74)):
                u = (q / TAU * 6 + 0.5 * e + 0.17 * k) % 1 - 0.5
                f = np.maximum(f, lisse(np.maximum(np.abs(u) * TAU / 6 * R / 0.085, np.abs(z - z0) / 0.16), 1.12, 0.88))
            m.att["fenetre"] = f * (np.hypot(m.v[:, 0], m.v[:, 1]) > R * 0.8)
            m.gonfle(-0.04 * m.att["fenetre"])
        murs.append(m.bouge(*c))
        d = F.tour([(R * 1.20, h, "v"), (R * 1.24, h + 0.09), (R * 1.10, h + 0.40 * R), (R * 0.76, h + 0.86 * R), (R * 0.30, h + 1.18 * R), (0.0, h + 1.28 * R)], n=None if F.fin() else 6, relief=lambda t_, s_, r_, z, R=R: 0.022 * np.cos(10 * t_) * (r_ > R * 0.35))
        domes.append(d.bouge(*c))
        z = c[2] + h + 1.22 * R
        fleches.append(F.tube(np.array([[c[0], c[1], z], [c[0], c[1], z + 0.55 + 0.35 * R]]), lambda u: 0.070 * (1 - 0.8 * u) + 0.012, n=None if F.fin() else 3))
        fleches.append(F.boule(0.095, centre=(c[0], c[1], z + 0.16), densite=0.5))
    o.ajoute("murs", F.reunit(murs), ("murs_ville", murs_mat, dict(graine=3)), vif=50)
    o.ajoute("domes", F.reunit(domes), CU_V, vif=50)
    o.ajoute("fleches", F.reunit(fleches), OR, vif=60)
    # trois autres vaisseaux repartent en branches, comme un corail
    troncs = [((1.35, -1.15, 11.9), (2.25, -1.35, 13.4), (1.75, -2.6, 14.9), (0.9, -3.9, 15.4), 0.82), ((-0.6, 2.3, 12.2), (-0.4, 3.1, 13.8), (0.1, 3.7, 15.0), (0.2, 4.4, 16.1), 0.66), ((-1.3, -1.9, 12.2), (-1.8, -2.3, 14.0), (-2.0, -2.0, 15.8), (-1.8, -2.4, 17.2), 0.58)]
    for k, (a, b, c_, d, r) in enumerate(troncs):
        c = F.courbe([a, b, c_, d], 120)
        v = F.tube(c, lambda t, r=r: r * (1 - 0.50 * t) * (1 + 0.10 * np.exp(-((t - 0.10) / 0.06) ** 2)))
        if F.fin():
            v.gonfle(0.04 * np.sin(v.att["long"] * 5.0 + 0.6 * np.sin(v.att["tour"] * 3)) + 0.05 * fbm(v.v, 0.9, 4, k))
        o.ajoute(f"vaisseau{k}", v, os_, vif=50)
        f_ = (c[-1] - c[-8]) / np.linalg.norm(c[-1] - c[-8])
        l, l2 = [], []
        for j in range(4):                               # un rameau par quart de tour, qui remonte vers la lumière
            w = np.cross(f_, [1.0, 0.2, 0.1])
            w /= np.linalg.norm(w)
            t = TAU * j / 4 + 0.7 * k
            n = w * math.cos(t) + np.cross(f_, w) * math.sin(t)
            i = 116 - 15 * j
            L = (1.75 - 0.10 * j) * (0.75 + 0.5 * r)
            u = F.courbe([c[i], c[i] + n * 0.42 * L + f_ * 0.12 * L + [0, 0, 0.06 * L], c[i] + n * 0.72 * L + f_ * 0.20 * L + [0, 0, 0.42 * L], c[i] + n * 0.78 * L + f_ * 0.26 * L + [0, 0, 0.88 * L]], 50)
            l.append(F.tube(u, lambda t, r=r: r * 0.42 * (1 - 0.86 * t) + 0.012, n=None if F.fin() else 4))
            l2.append(F.tube(u[38:] + 0.0, lambda t, r=r: (r * 0.42 * (1 - 0.86 * (38 + 12 * t) / 50) + 0.012) * (1.22 - 0.95 * t), n=None if F.fin() else 3))
            if F.fin() or F.ecart() < 0.2:               # une brindille par rameau
                h = np.cross(f_, n)
                q = F.courbe([u[20], u[20] + (h - 0.4 * n) * 0.22 * L + [0, 0, 0.10 * L], u[20] + (h - 0.4 * n) * 0.32 * L + [0, 0, 0.42 * L]], 30)
                l.append(F.tube(q, lambda t, r=r: r * 0.24 * (1 - 0.88 * t) + 0.010, n=None if F.fin() else 3))
        o.ajoute(f"rameaux{k}", F.reunit(l), os_, vif=50)
        o.ajoute(f"bourgeons{k}", F.reunit(l2), OR, vif=60)
    # la coque : cinq éclats de nacre ouverts comme une fleur, bordés d'or, qui ne touchent rien
    na = ("nacre_coque", coque_mat, dict(graine=4))
    eclats = ((180, 47, 52, 1.0), (106, 34, 34, 0.9), (-106, 34, 40, 0.9), (41, 29, -12, 0.75), (-41, 29, -20, 0.75))
    mobiles = []
    for k, (az, larg, haut, ouvre) in enumerate(eclats):
        def coque(u, v, az=az, larg=larg, haut=haut, ouvre=ouvre, k=k):
            c = 2 * u - 1
            casse = 0.10 * np.sin(c * 5.0 + k) + 0.07 * np.sin(c * 11.0 + 2 * k) - 0.16 * c ** 2
            t = v * (1 + casse * lisse(v, 0.55, 1.0))
            th = np.radians(-74 + (haut + 74) * t)
            w = np.radians(larg) * (0.30 + 0.70 * np.sin(np.pi * np.clip(0.10 + 0.62 * t, 0, 1)) ** 0.8) / np.maximum(np.cos(th), 0.45) * 0.86
            ph = math.radians(az) + c * w * (1 + 0.05 * np.sin(t * 9 + 3 * k + c))
            f = 1 + 0.17 * ouvre * np.clip(t, 0, 2) ** 2.6
            return np.stack([COEUR[0] - 0.1 + 5.5 * f * np.cos(th) * np.cos(ph), 6.2 * f * np.cos(th) * np.sin(ph), COEUR[2] - 0.6 + 7.2 * np.sin(th)], -1)
        m = F.nappe(coque, 200 if F.fin() else 6, 240 if F.fin() else 7)
        u, v = m.att["u"], m.att["v"]
        if F.fin():
            c = 2 * u - 1
            m.att["bord"] = np.minimum(np.minimum(u, 1 - u) * 1.6, np.minimum(v * 1.6, (1 - v) * 1.9)) + 0.010 * fbm(m.v, 0.8, 3, k)
            m.gonfle(0.085 * np.abs(np.cos(c * 11.0)) ** 0.7 * lisse(v, 0.02, 0.25) + 0.055 * np.abs(np.sin(v * 24.0 + 0.8 * c ** 2 + 0.4 * fbm(m.v, 2.0, 2, k))) ** 3 + 0.02 * fbm(m.v, 0.8, 4, 7 + k))
        a = math.radians(az)
        o.ajoute(f"eclat{k}", F.epaissit(m, 0.26), na, vif=50, flotte=True)
        mobiles.append(dict(piece=f"eclat{k}", centre=[float(COEUR[0] + 2.0 * math.cos(a)), float(2.0 * math.sin(a)), 2.4], axe=[-math.sin(a), math.cos(a), 0.0], genre="bat", tour_s=8.0))
    # la treizième marée : trois cercles rompus, d'or, qui n'ont pas le même axe
    for k, (r, rx, rz, a0, a1) in enumerate(((7.7, 72, 12, 0.5, 5.6), (8.2, 72, 12, 1.0, 6.1), (8.7, 72, 12, 0.2, 5.2))):
        a = np.linspace(a0, a1, 320)
        c = np.stack([r * np.cos(a), r * np.sin(a), 0.22 * np.sin(a * 3 + 1.4 * k)], 1) @ F.rotation("y", 20).T @ F.rotation("x", rz).T + COEUR + [0, 0, -0.6]
        o.ajoute(f"maree{k}", F.tube(c, lambda u, k=k: (0.115 - 0.018 * k) * np.sin(np.pi * np.clip(u, 0.01, 0.99)) ** 0.3), OR, vif=70, flotte=True)
    c = [float(x) for x in COEUR]
    o.reperes = dict(foyer=tuple(c), lueur=AMBRE["couleur"], axe_flottant=dict(pieces=mobiles + [dict(piece="maree0", avec=["maree1", "maree2"], centre=c, axe=[0.33, -0.2, 0.92], genre="tourne", tour_s=52.0)]))


def murs_mat(g, graine=0):
    r = M.ivoire(g, graine=graine, clair=(0.78, 0.66, 0.50), sombre=(0.34, 0.21, 0.12))
    f = g.att("fenetre")
    r["couleur"] = g.mel(r["couleur"], (0.20, 0.07, 0.02), f)
    r["lueur"], r["force"] = (1.0, 0.42, 0.06), f * 1.7
    return r


def coque_mat(g, graine=0):
    """Nacre cassée puis réparée : un filet d'or court sur chaque bord."""
    r = nacre_mat(g, graine=graine, a=(0.60, 0.76, 0.76), b=(0.95, 0.74, 0.70))
    b = g.att("bord").lisse(0.085, 0.060)
    n = g.bruit(g.pos(), 2.0, 3, 0.5, 0.0, graine).lisse(0.2, 0.8)
    r["couleur"] = g.mel(r["couleur"], g.mel((0.74, 0.50, 0.20), (0.92, 0.72, 0.38), n), b)
    r["metal"] = b
    r["rug"] = g.mel(r["rug"], 0.26, b)
    r["relief"] = r["relief"] + b * 0.03
    return r


def coeur_mat(g, graine=0):
    """Ambre profond, sombre au bord, vivant dedans ; la lumière ne sort que par les fentes."""
    r = ambre_clair(g, graine=graine, clair=(0.82, 0.250, 0.026), sombre=(0.30, 0.045, 0.006), nuage=0.8)
    p = g.pos()
    b = g.rasant().lisse(0.0, 0.8)
    f, a = g.att("fente"), g.att("autour")
    n = g.bruit(p, 2.6, 4, 0.55, 0.6, graine + 3)
    r["couleur"] = g.mel(r["couleur"], (0.140, 0.022, 0.010), (M.crasse(g, p, graine, 0.55, 0.5) * 0.8 + b * 0.35).borne(0, 0.92))
    r["lueur"] = g.mel(g.mel((0.85, 0.055, 0.0), (1.0, 0.20, 0.008), n.lisse(0.35, 0.65)), (1.0, 0.50, 0.07), f)
    r["force"] = f * 1.9 + a * 0.34 + (1 - b) * n.lisse(0.45, 0.75) * 0.20
    r["rug"] = 0.24
    return r
