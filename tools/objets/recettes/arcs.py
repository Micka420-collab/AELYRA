"""Arcs de l'Archer des Courants. 160 cm d'une pointe à l'autre, tenus de la main gauche, flèche vers +X, corde 22 cm derrière."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .batons import NOIR, OR
from .communs import TAU
from .epees import PENCHE
from .forge import ACIER, AMBRE, BLEU, BRAISE, CU, CU_V, CUIR_BLEU, CUIR_NOIR, CUIR_ROUX, IV, NACRE_FIL, VERT, cordon_croise, fusee, lum, ovale, reperes, surliure, virole

VUE = dict(az=-72, el=8, pose=[("y", -43), PENCHE], trapu=0.60, force=1.05)
XC = -22.0                      # la corde au repos
LIN = ("corde_arc", M.corde, dict(clair=(0.62, 0.55, 0.42), sombre=(0.33, 0.27, 0.19), graine=3))


def B(z):
    """Hauteur réelle le long de l'arc ; l'icône la raccourcit, sans amincir les branches."""
    return F.long(z)


def G(k=1.45):
    """Grosseur : les branches s'épaississent un peu sur l'icône."""
    return k if F.icone() else 1.0


def ligne(pts, s=1, n=None, y=0.0):
    """Courbe d'une branche. `pts` : (x, z) ou (x, z, y), du manche vers la pointe ; `s` = -1 pour la branche du bas."""
    q = np.array([(p[0], (p[2] if len(p) > 2 else 0.0) + y, s * B(p[1])) for p in pts], float)
    return F.courbe(q, n or 260)                      # le tube se simplifie lui-même aux niveaux du jeu


def poignee(o, genre="cuir", matiere=None, r=1.5, graine=0, h=6.6, nom="prise"):
    fusee(o, B(-h), B(h), r * G(1.36), genre, matiere, graine=graine, nom=nom, galbe=0.12, pas=1.5, k=0.84)


def corde(o, haut=(XC, 79.0), bas=(XC, -79.0), matiere=LIN, r=0.17, noeuds=True, lueur=None):
    """Corde au repos, livrée à part : les gestes la tirent par son milieu."""
    r = r * G(2.0)
    a, b = np.array([haut[0], 0, B(haut[1])]), np.array([bas[0], 0, B(bas[1])])
    m = np.array([XC, 0, 0.0])                                  # un anneau de points au milieu : c'est là que la corde plie
    o.ajoute("corde", F.reunit([F.tube(np.linspace(p, q, 20), r, n=None if F.fin() else 4, bouts=False) for p, q in ((a, m), (m, b))]), lueur or matiere, vif=70, flotte=True)
    if noeuds:
        l = []
        for p, s in ((a, -1), (b, 1)):
            z = np.linspace(0, TAU * 6, 400 if F.fin() else 30)
            l.append(F.tube(np.stack([p[0] + (r + 0.10) * np.cos(z), (r + 0.10) * np.sin(z), p[2] + s * (0.5 + 4.2 * G(1.0) * z / z[-1])], 1), 0.13 * G(1.4), n=None if F.fin() else 3) if F.fin() else F.tube(np.array([[p[0], 0, p[2] + s * 0.5], [p[0], 0, p[2] + s * 4.7]]), r + 0.14, n=4))
        o.ajoute("fourreau", F.reunit(l), CUIR_ROUX, vif=60, flotte=True)
    reperes(o, corde_haut=(haut[0], 0, haut[1]), corde_bas=(bas[0], 0, bas[1]), corde_milieu=(XC, 0, 0))


def fin_arc(o, foyer=(0, 0, 0), **k):
    reperes(o, foyer=foyer, main_gauche=(0, 0, 0), fleche=(1.0, 0, 0), **k)


FORME = [(0.4, 5.0), (3.0, 16.0), (4.2, 28.0), (1.8, 43.0), (-6.4, 58.0), (-15.8, 69.0), (-22.0, 76.5), (-22.6, 80.0)]


def bout(o, s, matiere, x=XC, z=80.0, r=0.95, nom="bout"):
    """Embout où se noue la corde."""
    o.ajoute(f"{nom}{s}", F.boule((r * G(1.2) * 1.1, r * G(1.2) * 0.9, r * G(1.2) * 1.3), centre=(x - 0.2, 0, s * B(z - 1.2))), matiere, vif=60)


# ---- commun ---------------------------------------------------------------------------------------------------------
NERVURE = [(0.2, 4.4), (1.5, 10.0), (3.4, 19.0), (4.1, 29.0), (2.2, 43.0), (-4.6, 57.0), (-13.0, 67.6), (-18.9, 73.6), (-21.0, 77.6), (-21.0, 79.8), (-19.7, 81.9)]
MOUSSE = ("fil_mousse", M.soie, dict(graine=16, clair=(0.185, 0.290, 0.066), sombre=(0.040, 0.068, 0.016), reflet=0.2))


class Branche:
    """Une branche de l'arc : une lame large comme une feuille de saule. `s` : 1 en haut, -1 en bas."""

    def __init__(b, s):
        from scipy.interpolate import PchipInterpolator
        b.s, b.c = s, ligne(NERVURE, s, 400)
        b.long = F.longueur(b.c)
        b.L = b.long[-1]
        k = G(1.25)
        b.demi = PchipInterpolator([0, 0.045, 0.10, 0.28, 0.55, 0.85, 1], [0.90 * k, 0.95 * k, 0.90 * k, 0.66 * k, 0.58 * k, 0.47 * k, 0.34 * k])       # demi-épaisseur
        b.large = PchipInterpolator([0, 0.045, 0.10, 0.28, 0.50, 0.78, 0.92, 1], [0.95 * k, 1.12 * k, 1.58 * k, 2.35 * k, 2.05 * k, 1.25 * k, 0.78 * k, 0.40 * k])

    def centre(b, x):
        return np.stack([np.interp(x, b.long, b.c[:, k]) for k in range(3)], -1)

    def dos(b, x):
        """Direction du dos de l'arc, celui que voit la cible."""
        t = b.centre(np.asarray(x) + 0.2) - b.centre(np.asarray(x) - 0.2)
        t /= np.linalg.norm(t, axis=-1, keepdims=True)
        return np.stack([t[..., 2] * b.s, 0 * t[..., 0], -t[..., 0] * b.s], -1)

    def anneau(b, x, a, plus=0.0):
        """Point sur la section à l'abscisse x et à l'angle a (0 : le côté, 90 : le dos)."""
        k = F.carre(3.2)(a)
        u = x / b.L
        return b.centre(x) + b.dos(x) * ((b.demi(u) + plus) * k * np.sin(a))[:, None] + np.array([0, 1, 0]) * ((b.large(u) + plus) * k * np.cos(a))[:, None]


def _veines(s, y, W, L, graine):
    """Dessin d'une feuille : une côte, des nervures qui partent en biais vers la pointe, et un fin réseau entre elles."""
    u, ay = np.clip(s / L, 0, 1), np.abs(y)
    pas = 3.5 * (1 - 0.42 * u)
    rang = -np.log(1 - 0.42 * u) * L / (0.42 * 3.5) - (ay * 0.95 + 0.17 * ay ** 2) / pas + 0.5 * (y > 0) + 0.07 * fbm(np.stack([s * 0.2, y * 0.5, 0 * s], -1), 1.0, 3, graine)
    e = np.abs(rang - np.round(rang)) * pas * 0.72
    bord = np.clip(1 - 0.62 * ay / np.maximum(W, 0.1), 0, 1)
    cote = np.exp(-(y / (0.25 * (1 - 0.65 * u) + 0.06)) ** 2) * (1 - 0.55 * u)
    second = np.exp(-(e / (0.085 * bord + 0.025)) ** 2) * bord
    d1, d2, _ = cellules(np.stack([s, y, 0 * s], -1), 0.72, graine + 3)
    return cote, second, lisse(d2 - d1, 0.15, 0.02) * (1 - second) * (1 - cote)


def _lame_nervure(b, graine):
    """La branche : bombée de veines sur le dos, et sur ses flancs les lames collées l'une sur l'autre."""
    n = 260 if F.fin() else 10
    rayon = lambda u: b.demi(u)
    m = F.tube(b.centre(np.linspace(0, b.L, 1500 if F.fin() else 260)), rayon, n=n, haut=(0, 1, 0), section=F.carre(3.2), tol=0.05)
    s = m.att["long"]
    u = s / b.L
    m.v[:, 1] *= b.large(u) / b.demi(u)
    co = ((m.v - b.centre(s)) * b.dos(s)).sum(1) / b.demi(u)
    m.att.update(couche=co, s=s + (0 if b.s > 0 else 200), vy=m.v[:, 1] / b.large(u))
    if F.fin():
        W = b.large(u)
        cote, second, tiers = _veines(s, m.v[:, 1], W, b.L, graine)
        dos, plat = lisse(co, 0.55, 0.92), lisse(np.abs(m.v[:, 1]) / W, 0.985, 0.90)
        nerf = np.maximum(np.maximum(cote, 0.75 * second), 0.22 * tiers) * dos * plat
        h = (0.20 * cote + 0.105 * second + 0.030 * tiers) * dos * plat - 0.05 * dos * plat * (1 - nerf)
        h = h + 0.030 * fbm(m.v * (1, 1, 0.25), 0.7, 4, graine) - 0.05 * lisse(cretes(m.v * (1, 1, 0.10), 0.6, 3, graine + 1), 0.72, 0.92) * (1 - dos)
        flanc = lisse(np.abs(m.v[:, 1]) / W, 0.80, 0.95)
        onde = co + 0.05 * np.sin(s * 0.21 + graine) + 0.03 * np.sin(s * 0.57)
        h = h - 0.035 * flanc * sum(np.exp(-((onde - a) / 0.035) ** 2) for a in (-0.50, -0.06, 0.10, 0.54))
        ouvre = (np.exp(-((u - 0.60) / 0.05) ** 2) if b.s < 0 else 0 * u) * np.exp(-((onde - 0.10) / 0.05) ** 2) * flanc         # la colle a lâché, en bas
        m.att.update(nerf=nerf, ouvre=ouvre)
        m.gonfle(h - 0.16 * ouvre)
    return m


def nervure_mat(g, graine=0):
    """Nervure de titan refendue en lames. Le dos garde la peau de la feuille, ses veines blondies par la main ; les flancs montrent
    les lames : une blonde, un fil vert, une couleur de miel, et la corne du ventre."""
    p, s = g.pos(), g.att("s")
    co, ne, vy = g.att("couche"), g.att("nerf"), g.att("vy")
    fibre = g.bruit(g.xyz(s * 0.045, vy * 2.0, co * 0.9), 0.055, 3, 0.68, 0, graine)
    grand = g.bruit(g.xyz(s * 0.45, vy * 1.8, co), 1.7, 4, 0.58, 0.5, graine + 1)
    x = co + (g.bruit(g.xyz(s * 0.16, 0.0, 0.0), 1.0, 2, 0.5, 0, graine + 2) - 0.5) * 0.10
    ton = lambda a, b: g.mel(a, b, (fibre * 0.75 + grand * 0.60 - 0.18).borne(0.02, 0.98))
    c = ton((0.030, 0.022, 0.012), (0.150, 0.098, 0.044))                                              # le ventre, en corne
    c = g.mel(c, ton((0.165, 0.110, 0.054), (0.430, 0.315, 0.170)), x.lisse(-0.515, -0.485))
    c = g.mel(c, ton((0.022, 0.040, 0.010), (0.085, 0.140, 0.036)), x.lisse(-0.070, -0.050))
    c = g.mel(c, ton((0.105, 0.058, 0.022), (0.320, 0.200, 0.088)), x.lisse(0.090, 0.110))
    peau = g.mel((0.019, 0.025, 0.004), (0.110, 0.114, 0.016), (grand * 1.25 - 0.20 + (fibre - 0.5) * 0.35).borne(0.02, 0.98))
    peau = g.mel(peau, (0.135, 0.072, 0.024), g.bruit(p, 2.3, 4, 0.6, 0.5, graine + 5).lisse(0.47, 0.62) * 0.70)            # des taches d'automne
    peau = g.mel(peau, g.mel((0.180, 0.135, 0.058), (0.450, 0.355, 0.180), fibre), ne.lisse(0.12, 0.60) * 0.90)
    c = g.mel(c, peau, x.lisse(0.525, 0.560))
    colle = 0.0
    for a in (-0.50, -0.06, 0.10, 0.54):
        colle = (x - a).abs().lisse(0.030, 0.012) + colle
    cote = vy.abs().lisse(0.80, 0.95)
    c = g.mel(c, (0.020, 0.014, 0.008), (colle * cote * 0.65).borne(0, 0.65))
    c = g.mel(c, (0.006, 0.005, 0.004), g.att("ouvre").borne(0, 1) * 0.95)
    us, sa = M.usure(g, p, graine, 0.60, 0.16), M.crasse(g, p, graine + 7, 0.37, 0.55)
    c = g.mel(c, c * 1.5 + (0.03, 0.024, 0.014), us * 0.45)
    c = g.mel(c, c * (0.34, 0.30, 0.24), sa * 0.75)
    dos = x.lisse(0.525, 0.560)
    return dict(couleur=c, rug=(0.52 + fibre * 0.16 - us * 0.12 + sa * 0.15 + dos * (0.26 - ne * 0.24)).borne(0.2, 1), relief=fibre * 0.012, vernis=(1 - dos) * 0.16, vernis_rug=0.35)


def corne_mat(g, graine=0):
    """Corne polie par la corde : fibres brunes et blondes, presque translucide à la pointe."""
    p = g.pos()
    f = g.bruit(p * (1.6, 1.6, 0.30), 0.55, 4, 0.62, 0.6, graine)
    fin_ = g.bruit(p * (1, 1, 0.07), 0.07, 3, 0.66, 0, graine + 1)
    c = g.mel((0.020, 0.013, 0.008), (0.330, 0.215, 0.098), (f * 1.9 - 0.62 + (fin_ - 0.5) * 0.45).borne(0.02, 0.95))
    c = g.mel(c, c * (0.35, 0.30, 0.26), M.crasse(g, p, graine, 0.45, 0.5) * 0.7)
    return dict(couleur=c, rug=0.30 + fin_ * 0.14, relief=fin_ * 0.008, sss=0.12, sss_rayon=0.15, sss_teinte=(0.9, 0.55, 0.25), vernis=0.35, vernis_rug=0.15)


def _lien(o, b, x0, x1, nom, matiere=MOUSSE, fil=0.105, graine=0):
    """Ligature autour d'une branche plate. Au jeu, un manchon."""
    fil = fil * G(1.35)
    if not F.fin():
        q = np.array([0, 1 / 3, 2 / 3, 1])
        x, e = np.array([x0, x0 + fil, x1 - fil, x1]), np.array([-0.06, fil * 1.15, fil * 1.15, -0.06])
        m = F.nappe(lambda U, V: b.anneau(np.interp(V, q, x).ravel(), U.ravel() * TAU, np.interp(V, q, e).ravel()).reshape(*U.shape, 3), 10, 4, ferme_u=True)
        if (m.normales() * (m.v - b.centre(np.array([(x0 + x1) / 2])))).sum() < 0:
            m.retourne()
        o.ajoute(nom, m, matiere, vif=60)
        return
    tours = max(2, round((x1 - x0) / (fil * 1.9)))
    t = np.linspace(0, TAU * tours, tours * 90)
    o.ajoute(nom, F.corde(b.anneau(x0 + fil + (x1 - x0 - 2 * fil) * t / t[-1], t, fil * 0.85), fil, 2, poils=0.03, graine=graine), matiere, vif=60)


def _samare(graine=0):
    """Graine ailée : elle tourne au bout du fil et dit d'où vient le vent. La graine est à l'origine, l'aile part vers -z."""
    def aile(U, V):
        v = V ** 0.9
        larg = 0.62 * np.sin(np.pi * np.clip(0.10 + 0.84 * v, 0, 1)) ** 0.7
        return np.stack([0.50 * v ** 2 + (U - 0.35) * larg * 1.5, 0.16 * np.sin(v * 2.6 + U), -0.15 - 3.1 * v + 0.22 * (U - 0.5)], -1)
    nu, nv = (70, 190) if F.fin() else (3, 5)
    m = F.nappe(aile, nu, nv)
    if F.fin():
        U, V = (q.ravel() for q in np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij"))
        d = np.abs(((U * 2.6 + V * 3.4) * 3.2) % 1.0 - 0.5)
        m.att["nerf"] = np.maximum(lisse(d, 0.13, 0.03) * (1 - U) ** 0.4, lisse(U, 0.10, 0.02))
        m.gonfle(0.028 * m.att["nerf"])
    return F.reunit([F.epaissit(m, 0.05 if F.fin() else 0.07), F.boule((0.34, 0.24, 0.46)).bouge(0.05, 0, 0.10)])


def samare_mat(g, graine=0):
    p, ne = g.pos(), g.att("nerf")
    n = g.bruit(p, 0.6, 4, 0.6, 0.3, graine)
    c = g.mel((0.155, 0.110, 0.044), (0.430, 0.330, 0.165), (n * 1.3 - 0.2).borne(0, 1))
    c = g.mel(c, (0.125, 0.150, 0.040), g.bruit(p, 1.3, 3, 0.5, 0.3, graine + 2).lisse(0.46, 0.62) * 0.7)
    return dict(couleur=g.mel(c, (0.090, 0.056, 0.024), ne * 0.7), rug=0.55, relief=ne * 0.01, sss=0.10, sss_rayon=0.05)


@recette("rib_bow", 162.0, budget=8000, **dict(VUE, az=-50, el=10))
def rib_bow(o):
    """Arc des Nervures : commun. Une nervure de titan refendue en lames et recollée. Le dos garde le dessin de la feuille ; la flèche se
    pose sur un coussin de mousse, et une graine ailée, au bout d'un fil, dit d'où vient le vent."""
    nerv = ("nervure", nervure_mat, dict(graine=9))
    corne = ("corne", corne_mat, dict(graine=11))
    br = {s: Branche(s) for s in (1, -1)}
    for s, b in br.items():
        o.ajoute(f"branche{s}", _lame_nervure(b, 5 + s), nerv, vif=50)
        _lien(o, b, b.L * 0.045, b.L * 0.085, f"ligature{s}0", graine=s + 1)
        _lien(o, b, b.L * 0.845, b.L * 0.872, f"ligature{s}1", graine=s + 3)
        # la poupée de corne : elle coiffe la pointe, et la corde se loge dans sa rainure
        x = np.linspace(b.L * 0.930, b.L * 1.0, 60)
        c = np.concatenate([b.centre(x), b.centre(np.array([b.L])) + np.linspace(0.05, 1, 12)[:, None] * (b.centre(np.array([b.L])) - b.centre(np.array([b.L - 1.2]))) * 0.9])
        k = G(1.25)
        m = F.tube(c, lambda t: k * np.interp(t, [0, 0.05, 0.28, 0.44, 0.50, 0.56, 0.75, 1.0], [0.40, 0.58, 0.64, 0.60, 0.46, 0.60, 0.44, 0.07]), n=None if F.fin() else 8, haut=(0, 1, 0), tol=0.05)
        m.v[:, 1] *= 1.22
        o.ajoute(f"bout{s}", m, corne, vif=50)
    _lien(o, br[-1], br[-1].L * 0.585, br[-1].L * 0.615, "ligature_reprise", graine=9)
    # la poignée : bois plein sous le cuir, cordon de nacre
    for s in (1, -1):
        m = F.tour([(0, 0), (1.15 * G(1.25), 0, "v"), (1.25 * G(1.25), B(5.0)), (1.02 * G(1.25), B(7.4), "v"), (0, B(7.4))], section=ovale(0.92))
        o.ajoute(f"talon{s}", m if s > 0 else m.tourne("x", 180), nerv, vif=50)
    cordon_croise(o, B(-6.2), B(6.2), 1.46 * G(1.30), k=0.90, graine=6, paires=False, fil=0.165 * G(1.2))
    for s in (1, -1):
        z = sorted((s * B(5.9), s * B(6.9)))
        surliure(o, z[0], z[1], 1.63 * G(1.27), 0.90, MOUSSE, f"surliure{s}", fil=0.11 * G(1.3), graine=s + 1)
    # le repose-flèche : un coussin de mousse vivante, du côté de la main
    g = np.random.default_rng(4)
    cm, rm = np.array([0.55, -1.45 * G(1.15), B(7.7)]), np.array([1.25, 0.62, 0.66]) * G(1.15)
    co = F.boule(tuple(rm))
    co.gonfle((0.10 if F.fin() else 0.16) * fbm(co.v, 0.5, 4, 5))
    if F.fin():
        brins = [co]
        for _ in range(900):
            d = g.normal(size=3)
            d /= np.linalg.norm(d)
            p = d * rm
            n = d / rm
            n = n / np.linalg.norm(n) + g.normal(0, 0.35, 3)
            l = g.uniform(0.14, 0.34)
            t = F.tube(np.array([p - n * 0.05, p + n * l * 0.6, p + n * l + g.normal(0, 0.05, 3)]), lambda x: 0.034 * (1 - 0.7 * x), n=4)
            t.att["bout"] = t.att["long"] / 0.3
            brins.append(t)
        co = F.reunit(brins)
    else:
        brins = [co]                                                        # une trentaine de brins suffisent à casser le contour
        for _ in range(34):
            d = g.normal(size=3)
            d /= np.linalg.norm(d)
            n = d / rm / np.linalg.norm(d / rm)
            brins.append(F.tube(np.array([d * rm * 0.95, d * rm * 0.95 + n * g.uniform(0.22, 0.42) + g.normal(0, 0.07, 3)]), lambda x: 0.075 * (1 - 0.9 * x), n=3, bouts=False))
        co = F.reunit(brins)
    o.ajoute("mousse", co.bouge(*cm), ("mousse", M.mousse, dict(graine=3)), vif=70)
    # la corde de nacre, droite et tendue, avec sa gaine de fil au milieu et une boucle à chaque poupée
    r = 0.155 * G(1.9)
    h = {s: np.array([XC, 0, s * B(77.6)]) for s in (1, -1)}
    mi = np.array([XC, 0, 0.0])
    if F.fin():
        o.ajoute("corde", F.corde(np.linspace(h[-1], h[1], 900), r, 3, pas=1.15), NACRE_FIL, vif=70, flotte=True)
    else:
        o.ajoute("corde", F.reunit([F.tube(np.linspace(p, q, 8), r, n=5, bouts=False) for p, q in ((h[-1], mi), (mi, h[1]))]), NACRE_FIL, vif=70, flotte=True)
    fo = []
    for s in (1, -1):                                                       # la boucle passe derrière la pointe, et se loge dans la rainure
        b = br[s]
        xa = b.L * 0.930 + 0.5 * (b.L * 0.07 + 1.1)
        ce, do = b.centre(np.array([xa]))[0], b.dos(np.array([xa]))[0]
        k = G(1.25)
        q = np.concatenate([[h[s]], [ce - do * 0.62 * k + (0, 0.50 * k, -0.25 * s)], [ce + (0, 0.66 * k, 0)], [ce + do * 0.56 * k], [ce + (0, -0.66 * k, 0)], [ce - do * 0.62 * k + (0, -0.50 * k, -0.25 * s)], [h[s]]])
        fo.append(F.corde(F.courbe(q, 90), r * 0.72, 3) if F.fin() else F.tube(F.courbe(q, 40), r * 0.80, n=4, tol=0.07))
        z = np.array([h[s][2] - s * 4.2 * G(0.9), h[s][2] + s * 0.1])
        fo.append(_gaine(z.min(), z.max(), r))
    fo.append(_gaine(-4.6 * G(0.8), 4.6 * G(0.8), r, milieu=True))
    o.ajoute("fourreau", F.reunit(fo), MOUSSE, vif=60, flotte=True)
    reperes(o, corde_haut=(XC, 0, 77.6), corde_bas=(XC, 0, -77.6), corde_milieu=(XC, 0, 0))
    # le fil de vent
    b = br[1]
    xn = b.L * 0.585
    _lien(o, b, xn - 0.32, xn + 0.32, "noeud_vent", graine=4)
    p0 = b.centre(np.array([xn]))[0] - b.dos(np.array([xn]))[0] * (b.demi(0.585) + 0.10)      # côté corde : sous lui, la branche s'écarte et le fil pend dans le vide
    c = F.courbe([p0, p0 + (-0.9, 0.1, -0.7), p0 + (-1.3, 0.3, -3.2), p0 + (-1.5, 0.0, -7.0), p0 + (-1.5, 0.2, -10.5)], 80)
    o.ajoute("fil_vent", F.corde(c, 0.055 * G(1.9), 2) if F.fin() else F.tube(c, 0.065 * G(1.9), n=3, tol=0.08), MOUSSE, vif=70, flotte=True)
    o.ajoute("samare", _samare().taille(G(1.35)).tourne("z", -35).tourne("y", 14).bouge(*(c[-1] + (0, 0, -0.35))), ("samare", samare_mat, dict(graine=2)), vif=60, flotte=True)
    fin_arc(o, axe_flottant=dict(pieces=[dict(piece="fil_vent", avec=["samare"], centre=[float(x) for x in p0], axe=[0, 1, 0], genre="balance")]))


def _gaine(z0, z1, r, milieu=False, fil=0.075):
    """Fil enroulé qui protège la corde. Au milieu, là où la flèche s'encoche, un point de repère plus gros."""
    fil = fil * G(1.6)
    if F.fin():
        tours = int((z1 - z0) / (fil * 1.9))
        t = np.linspace(0, TAU * tours, tours * 26)
        k = r + fil * 0.85 + (0.06 * np.exp(-((t / t[-1] - 0.56) / 0.035) ** 2) if milieu else 0)
        return F.corde(np.stack([XC + k * np.cos(t), k * np.sin(t), z0 + (z1 - z0) * t / t[-1]], 1), fil, 2)
    z = np.array([z0, 0.0, z1]) if milieu else np.array([z0, z1])
    return F.tube(np.stack([np.full(len(z), XC), 0 * z, z], 1), r + fil * 1.1, n=5, tol=1e-6)


# ---- peu commun ------------------------------------------------------------------------------------------------------
def penne(L, W, graine=0, cour=0.0):
    """Penne de goéland, à plat dans le plan (x, z), le tuyau à l'origine, la pointe vers +z."""
    s = np.linspace(0, 1, 50)
    d = W * 0.62 * np.sin(np.pi * np.clip(0.05 + s * 0.95, 0, 1) ** 0.55) ** 0.6
    g = W * 0.38 * np.sin(np.pi * np.clip(0.05 + s * 0.95, 0, 1) ** 0.62) ** 0.6
    b = np.concatenate([np.stack([d, s * L], 1), np.stack([-g, s * L], 1)[::-1][1:-1]])
    m = P.plaque(P.Contour(F.reechantillonne(np.column_stack([np.vstack([b, b[:1]]), np.zeros(len(b) + 1)]), max(50, int(2.4 * L / 0.18)))[:-1, :2]), lambda d_, x, z: 0.16 * np.clip(d_ / 0.4, 0, 1) + 0.05, tranche=0.06, aretes=(np.stack([0 * s[3:-3], s[3:-3] * L], 1),),
                 relief=lambda x, z, d_, k: 0.035 * np.sin((z - np.abs(x) * 1.1) * 9.0) + 0.16 * np.exp(-(x / 0.16) ** 2))
    m.att["bout"] = np.clip(m.v[:, 2] / L, 0, 1)
    if cour:
        m.deforme(lambda v: v + np.stack([cour * (v[:, 2] / L) ** 2, 0 * v[:, 0], 0 * v[:, 0]], 1))
    return m


def goeland(g, graine=0):
    """Blanc, gris bleu vers le bout, puis noir avec une tache claire."""
    p, b = g.pos(), g.att("bout")
    n = (g.bruit(p, 0.9, 4, 0.6, 0.2, graine) - 0.5) * 0.16
    c = g.mel((0.70, 0.71, 0.70), (0.235, 0.270, 0.315), (b + n).lisse(0.14, 0.50))
    c = g.mel(c, (0.020, 0.021, 0.026), (b + n).lisse(0.66, 0.72))
    c = g.mel(c, (0.66, 0.66, 0.64), (b + n).lisse(0.86, 0.885) * (b + n).lisse(0.955, 0.93))
    c = g.mel(c, (0.03, 0.03, 0.04), M.crasse(g, p, graine, 0.40, 0.5) * 0.7)
    return dict(couleur=c, rug=0.55, sss=0.08, sss_rayon=0.06, voile=0.3)


@recette("gull_bow", 164.0, **VUE)
def gull_bow(o):
    """Arc des Goélands : peu commun. Deux ailes ouvertes. Quand on lâche la corde, il crie."""
    os_ = ("os_aile", M.bois, dict(graine=11, clair=(0.30, 0.235, 0.165), sombre=(0.105, 0.075, 0.050)))
    f = [(0.4, 5.0), (4.0, 14.0), (6.6, 26.0), (3.4, 41.0), (-5.6, 56.0), (-15.6, 68.0), (-22.0, 76.5), (-22.8, 80.0)]
    for s in (1, -1):
        c = ligne(f, s)
        o.ajoute(f"branche{s}", F.tube(c, lambda t: G() * (1.55 - 0.95 * t ** 1.2), haut=(0, 1, 0), aplati=1.1), os_, vif=50)
        pl = []
        n = 8
        for k in range(n):
            u = 0.15 + 0.66 * k / (n - 1)
            i = int(u * (len(c) - 1))
            t = c[min(len(c) - 1, i + 2)] - c[max(0, i - 2)]
            t /= np.linalg.norm(t)
            dos = np.array([t[2] * s, 0, -t[0] * s])
            L = (14.0 + 11.5 * math.sin(math.pi * (0.15 + 0.75 * k / (n - 1)))) * (0.86 if F.icone() else 1.0)
            m = penne(L, 5.2 * G(1.25), k, cour=-1.4)
            # le plan de la plume suit la branche et s'écarte vers l'avant
            v = t * math.cos(math.radians(24)) + dos * math.sin(math.radians(24))
            w = np.array([v[2], 0, -v[0]]) * s
            R = np.stack([w, np.array([0, 1.0 * s, 0]), v], 1)
            if np.linalg.det(R) < 0:
                R[:, 1] *= -1
            pl.append(m.matrice(R, c[i] + dos * 0.5 * G() + [0, (0.34 * (k % 3) - 0.34) * 1.0, 0]))
        o.ajoute(f"plumes{s}", F.reunit(pl), ("plume_goeland", goeland, dict(graine=3)), vif=50)
        # petites couvertures à la base
        g = np.random.default_rng(5 + s)
        co = []
        for k in range(16 if F.fin() else 5):
            u = 0.10 + 0.62 * k / (15 if F.fin() else 4)
            i = int(u * (len(c) - 1))
            t = c[min(len(c) - 1, i + 2)] - c[max(0, i - 2)]
            t /= np.linalg.norm(t)
            dos = np.array([t[2] * s, 0, -t[0] * s])
            m = penne(6.4 * G(1.1), 3.6 * G(1.25), 20 + k)
            m.att["bout"] = m.att["bout"] * 0.42
            v = t * 0.93 + dos * 0.36
            v /= np.linalg.norm(v)
            w = np.array([v[2], 0, -v[0]]) * s
            f_ = -1 if k % 2 else 1
            R = np.stack([w, np.cross(v, w), v], 1)
            co.append(m.matrice(R, c[i] + dos * 0.2 + [0, f_ * 1.05 * G(1.2) + g.normal(0, 0.05), 0]))
        o.ajoute(f"couvertures{s}", F.reunit(co), ("plume_goeland", goeland, dict(graine=3)), vif=50)
        bout(o, s, CU, r=0.85, x=XC - 0.4)
        virole(o, s * B(8.6), 1.3 * G(1.2), 1.75 * G(1.2), 0.86, 0.42 * G(1.2), CU, f"cercle{s}", 3 + s)
    poignee(o, "cuir", CUIR_NOIR, r=1.55, graine=5)
    corde(o)
    fin_arc(o)


# ---- rare ---------------------------------------------------------------------------------------------------------------
def membrane(g, graine=0, clair=(0.10, 0.42, 0.42), sombre=(0.014, 0.090, 0.115)):
    p = g.pos()
    v = g.bruit(p, 2.4, 5, 0.6, 0.6, graine)
    ve = g.cellules(p + g.bruit3(p, 1.6, 3, graine) * 1.0, 2.6, "DISTANCE_TO_EDGE").lisse(0.10, 0.02)
    c = g.mel(sombre, clair, v)
    c = g.mel(c, tuple(x * 0.35 for x in sombre), ve * 0.7)
    return dict(couleur=c, rug=0.24, sss=0.55, sss_rayon=0.30, sss_teinte=clair, relief=ve * 0.03 + (v - 0.5) * 0.04, vernis=0.5, vernis_rug=0.15, lueur=c, force=0.35)


@recette("current_bow", 164.0, **VUE)
def current_bow(o):
    """Arc de Grand Courant : rare. Trois filets d'eau qui se croisent sans se mélanger ; une peau de vent tendue entre deux."""
    for s in (1, -1):
        base = [(0.4, 5.0), (3.2, 15.0), (5.6, 27.0), (3.2, 42.0), (-5.4, 57.0), (-15.4, 69.0), (-22.0, 76.5), (-22.8, 80.0)]
        c = ligne(base, s)
        t = np.linspace(0, 1, len(c))
        T_, N_, B_ = F.reperes(c, haut=(0, 1, 0))
        T1 = np.gradient(c, axis=0)
        T1 /= np.linalg.norm(T1, axis=1)[:, None]
        dos = np.stack([T1[:, 2] * s, 0 * t, -T1[:, 0] * s], 1)
        w = 4.4 * np.sin(np.pi * np.clip(t * 1.02, 0, 1)) ** 0.9
        brins = []
        for k, (ph, mt, r) in enumerate(((0.0, NOIR, 1.20), (TAU / 3, CU_V, 0.92), (2 * TAU / 3, CU_V, 0.78))):
            a = ph + t * TAU * 1.15 * s
            q = c + dos * (w * np.cos(a) * G(1.1))[:, None] + np.array([0, 1, 0]) * (1.25 * np.sin(np.pi * t) * np.sin(a))[:, None]
            brins.append(q)
            o.ajoute(f"filet{s}{k}", F.tube(q, lambda u, r=r: G() * r * (1.0 - 0.52 * u) * np.clip(0.5 + u * 8, 0, 1), haut=(0, 1, 0), aplati=1.25), mt, vif=60)

        def peau(u, v, s=s):
            x = v * (len(c) - 1)
            i = np.arange(len(c))
            f0 = np.stack([np.interp(x, i, brins[1][:, d]) for d in range(3)], -1)
            f1 = np.stack([np.interp(x, i, brins[2][:, d]) for d in range(3)], -1)
            q = f0 * (1 - u[..., None]) + f1 * u[..., None]
            q[..., 1] += 0.5 * np.sin(np.pi * u) * np.sin(v * 9)
            return q
        m = F.nappe(peau, 30 if F.fin() else 2, 200 if F.fin() else 12)
        o.ajoute(f"peau{s}", F.epaissit(m, 0.10), ("peau_vent", membrane, dict(graine=4)), vif=50)
        # le fil de lumière court avec le filet de bois
        q = c + dos * (w * np.cos(t * TAU * 1.15 * s + 0.30) * G(1.1))[:, None] + np.array([0, 1, 0]) * (-1.15 * G(1.2) * (1 - 0.4 * t) + 1.25 * np.sin(np.pi * t) * np.sin(t * TAU * 1.15 * s))[:, None]
        o.ajoute(f"courant{s}", F.tube(q[int(0.10 * len(q)):int(0.88 * len(q))], lambda u: 0.34 * G(1.3) * np.clip(np.minimum(u, 1 - u) * 9, 0.08, 1)), lum("courant", VERT, 3.0), vif=80)
        bout(o, s, CU_V, r=0.85, x=XC - 0.4)
        virole(o, s * B(8.4), 1.4 * G(1.2), 1.75 * G(1.2), 0.86, 0.45 * G(1.2), CU_V, f"cercle{s}", 3 + s)
    poignee(o, "cuir", CUIR_BLEU, r=1.55, graine=6)
    corde(o)
    fin_arc(o, foyer=(4.0, 0, 0), lueur=VERT["couleur"])


@recette("flue_bow", 164.0, **VUE)
def flue_bow(o):
    """Arc de Tirage : rare. Des sections de cheminée emboîtées. L'air monte dedans, et la corde n'a presque rien à faire."""
    tole = ("tole_tirage", M.fer, dict(graine=12, rouille=0.45, use=0.9))
    f = [(0.4, 5.0), (3.6, 15.0), (4.8, 28.0), (1.6, 43.0), (-6.8, 58.0), (-16.0, 69.0), (-22.0, 76.5), (-22.8, 80.0)]
    for s in (1, -1):
        c = ligne(f, s, 400)
        L = F.longueur(c)
        L /= L[-1]
        T1 = np.gradient(c, axis=0)
        T1 /= np.linalg.norm(T1, axis=1)[:, None]
        cu = [0.02, 0.24, 0.45, 0.65, 0.83, 0.985]
        for k, (a, b) in enumerate(zip(cu[:-1], cu[1:])):
            i, j = np.searchsorted(L, a), np.searchsorted(L, b)
            q = c[i:j + 1]
            r0, r1 = G() * (2.05 - 1.25 * a), G() * (2.05 - 1.25 * b) * 0.84
            # la tôle garde des fentes d'aération sur le dos
            nq = F.reechantillonne(q, 150 if F.fin() else 5)
            m = F.tube(nq, lambda t, r0=r0, r1=r1: r0 + (r1 - r0) * t, haut=(0, 1, 0), tol=0.4 if not F.fin() else None)
            fe = []
            u0 = (0.34, 0.54, 0.74) if k < 2 else (0.40, 0.66)
            if F.fin():
                t = m.att["long"] / m.att["long"].max()
                d = np.stack([np.cos(m.att["tour"]), np.sin(m.att["tour"])], 1)
                creux = 0
                for w in u0:
                    creux = creux + np.exp(-((t - w) * (b - a) * 82 / 0.95) ** 4) * lisse(np.abs(d[:, 1]), 0.55, 0.75)
                m.gonfle(0.05 * fbm(m.v, 1.1, 4, k) - 0.42 * np.clip(creux, 0, 1) - 0.05 * lisse(cretes(m.v, 1.4, 3, k), 0.70, 0.92))
            o.ajoute(f"tuyau{s}{k}", m, tole, vif=40)
            if k < 4:
                for w in u0:
                    p = q[int(w * (len(q) - 1))]
                    t = T1[i + int(w * (len(q) - 1))]
                    r = r0 + (r1 - r0) * w
                    dos = np.array([t[2], 0, -t[0]])
                    for y in (-1, 1):
                        a_ = np.linspace(-0.62, 0.62, 16)
                        fe.append(F.tube(p + r * 0.93 * (np.cos(a_)[:, None] * np.array([0, y, 0]) + np.sin(a_)[:, None] * dos), 0.52 * G(1.2) * (1.0 - 0.13 * k), n=None if F.fin() else 3))
                o.ajoute(f"feu{s}{k}", F.reunit(fe), lum("feu_tirage", BRAISE, 4.6 - 0.7 * k), vif=80)
            # collier de cuivre verdi à chaque emboîtement
            p, t = c[i], T1[i]
            an = np.linspace(0, TAU, 80, endpoint=False)
            dos = np.array([t[2], 0, -t[0]])
            o.ajoute(f"collier{s}{k}", F.tube(p + (r0 * 1.06) * (np.cos(an)[:, None] * dos + np.sin(an)[:, None] * np.array([0, 1.0, 0])), 0.46 * G(1.15), ferme=True, haut=t), CU_V, vif=60)
        # la cheminée du bout, évasée
        o.ajoute(f"mitre{s}", F.tour([(0, -1.0), (0.8, -0.9, "v"), (0.95, 0.2), (1.5, 0.9, "v"), (1.3, 1.0, "v"), (0, 0.6)]).taille(G(1.25)).tourne("x", 0 if s > 0 else 180).tourne("y", -8 * s).bouge(XC - 0.4, 0, s * B(79.0)), CU_V, vif=40)
    poignee(o, "cuir", CUIR_NOIR, r=1.60, graine=7)
    corde(o, haut=(XC, 78.0), bas=(XC, -78.0))
    fin_arc(o, foyer=(4.6, 0, 26), lueur=BRAISE["couleur"])


# ---- épique --------------------------------------------------------------------------------------------------------------
@recette("squall_bow", 164.0, **VUE)
def squall_bow(o):
    """Arc de Bourrasque : épique. L'ivoire a pris le pli du vent. Tout ce qui dépasse est couché du même côté."""
    f = [(0.4, 5.0), (4.4, 14.0), (7.0, 26.0), (3.8, 41.0), (-5.4, 56.0), (-15.6, 68.0), (-22.0, 76.5), (-22.8, 80.0)]
    for s in (1, -1):
        c = ligne(f, s)
        m = F.tube(c, lambda t: G() * (1.85 - 1.12 * t ** 1.15), haut=(0, 1, 0), aplati=1.05, section=F.carre(2.6))
        o.ajoute(f"branche{s}", m, IV, vif=50)
        t = np.linspace(0, 1, len(c))
        T1 = np.gradient(c, axis=0)
        T1 /= np.linalg.norm(T1, axis=1)[:, None]
        dos = np.stack([T1[:, 2] * s, 0 * t, -T1[:, 0] * s], 1)
        # lames de vent : elles partent du dos et filent toutes vers le haut de l'arc, dessus comme dessous
        for k, (u, L, W) in enumerate(((0.16, 19.0, 4.6), (0.30, 23.0, 5.2), (0.44, 21.0, 4.8), (0.58, 17.0, 4.0), (0.72, 12.5, 3.2))):
            i = int(u * (len(c) - 1))
            L = L * (0.80 if F.icone() else 1.0) * (1.0 if s > 0 else 0.86)
            W = W * G(1.15)
            q = np.linspace(0, 1, 40)
            haut_, bas_ = W * 0.70 * (1 - q) ** 0.75 * (q * 14).clip(0, 1) ** 0.6, -W * 0.30 * (1 - q) ** 1.3 * (q * 14).clip(0, 1) ** 0.6
            cour = lambda q: -0.16 * L * q ** 2
            b = np.concatenate([np.stack([q * L, haut_ + cour(q)], 1), np.stack([q * L, bas_ + cour(q)], 1)[::-1][1:-1]])
            pl = P.plaque(P.Contour(F.reechantillonne(np.column_stack([np.vstack([b, b[:1]]), np.zeros(len(b) + 1)]), max(40, int(2.3 * L / 0.16)))[:-1, :2]), lambda d, x, z: 0.52 * np.clip(d / 0.9, 0, 1) ** 0.8, lignes=(0.7,), relief=lambda x, z, d, k: 0.05 * np.sin(z * 7.0 - x * 0.7) * (d > 0.5))
            # x de la lame suit le vent, z s'écarte du dos
            v = np.array([0.42, 0, 0.907]) if s > 0 else np.array([0.62, 0, 0.785])
            v = v * 0.55 + dos[i] * 0.45 + T1[i] * 0.30 * s
            v /= np.linalg.norm(v)
            w = np.array([-v[2], 0, v[0]])
            R = np.stack([v, np.cross(w, v), w], 1)
            o.ajoute(f"lame{s}{k}", pl.matrice(R, c[i] + dos[i] * 0.6 * G() + [0, 0.35 * (1 if k % 2 else -1), 0]), IV if k % 2 else ("acier_vent", ACIER()[1], dict(graine=8, fil=0.7, rouille=0.0, use=0.4, plat=((0.030, 0.040, 0.060), (0.095, 0.115, 0.150)), vif=(0.50, 0.55, 0.62))), vif=26)
        # la bourrasque : un trait bleu creusé dans la branche
        for y in (-1, 1):
            q = c + np.array([0, 1, 0]) * (y * G() * (1.85 - 1.12 * t ** 1.15) * 1.00)[:, None]
            o.ajoute(f"trait{s}{y}", F.tube(q[int(0.07 * len(q)):int(0.90 * len(q))], lambda u: 0.58 * G(1.3) * np.clip(np.minimum(u * 9, (1 - u) * 2.4), 0.06, 1), haut=(0, 1, 0), aplati=0.50), lum("bourrasque", BLEU, 5.4), vif=80)
        virole(o, s * B(8.6), 1.5 * G(1.2), 1.85 * G(1.2), 0.86, 0.48 * G(1.2), CU_V, f"cercle{s}", 3 + s)
        bout(o, s, CU_V, r=0.90, x=XC - 0.4)
    poignee(o, "cuir", CUIR_BLEU, r=1.58, graine=8)
    corde(o, matiere=("corde_pale", M.corde, dict(clair=(0.74, 0.74, 0.72), sombre=(0.44, 0.46, 0.50), graine=3)))
    fin_arc(o, foyer=(6.6, 0, 24), lueur=BLEU["couleur"])


@recette("beacon_bow", 164.0, **VUE)
def beacon_bow(o):
    """Arc du Phare mort : épique. La lentille du phare de Cindre, remontée dans un arc. Dedans, une clarté qui ne guide plus personne."""
    f = [(3.4, 12.0), (6.2, 24.0), (4.6, 38.0), (-3.0, 53.0), (-13.4, 66.0), (-21.0, 75.0), (-22.8, 80.0)]
    k = G(1.42)
    R = 5.6 * k
    p0 = np.array([3.0, 0.0, B(23.0) if F.icone() else B(20.0)])
    for s in (1, -1):
        c = ligne(f, s)
        if s > 0:                               # la branche haute part de la monture de la lentille, jamais devant le verre
            c = c[np.linalg.norm(c - p0, axis=1) > R + 0.2]
            c = c[c[:, 2] > p0[2]]
            c = F.reechantillonne(c, 160)
        t = np.linspace(0, 1, len(c))
        T1 = np.gradient(c, axis=0)
        T1 /= np.linalg.norm(T1, axis=1)[:, None]
        dos = np.stack([T1[:, 2] * s, 0 * t, -T1[:, 0] * s], 1)
        # deux longerons et leurs croisillons, comme la galerie d'un phare ; ils se rejoignent aux deux bouts
        w = (3.3 * (1 - t) ** 0.8 * np.clip(t * 5.0 + 0.10, 0, 1) ** 0.7 + 0.25) * G(1.1)
        a, b = c + dos * w[:, None], c - dos * w[:, None]
        o.ajoute(f"longeron_a{s}", F.tube(a, lambda u: G() * (1.02 - 0.52 * u), haut=(0, 1, 0)), IV, vif=60)
        o.ajoute(f"longeron_b{s}", F.tube(b, lambda u: G() * (0.90 - 0.45 * u), haut=(0, 1, 0)), CU_V, vif=60)
        cr = []
        n = 7 if F.fin() or F.ecart() < 0.2 else 4
        for i_ in range(n):
            i, j = int((0.11 + 0.75 * i_ / n) * (len(c) - 1)), int((0.11 + 0.75 * (i_ + 1) / n) * (len(c) - 1))
            for p, q in (((a, i), (b, j)), ((b, i), (a, j))):
                cr.append(F.tube(np.linspace(p[0][p[1]], q[0][q[1]], 12), G(1.3) * (0.40 - 0.020 * i_), n=None if F.fin() else 3))
        o.ajoute(f"croisillons{s}", F.reunit(cr), CU_V, vif=60)
        bout(o, s, IV, r=0.90, x=XC - 0.4)
        # bras qui portent la poignée : en haut jusqu'à la monture, en bas jusqu'à la branche
        fin_ = (p0[0] - 0.2, 0, p0[2] - R) if s > 0 else tuple(c[4])
        o.ajoute(f"bras{s}", F.tube(F.courbe([(0.0, 0, s * B(6.0)), (0.5, 0, s * B(8.6)), fin_], 40), lambda u: G(1.2) * 1.55, haut=(0, 1, 0)), IV, vif=60)
    # la lentille à échelons occupe la fenêtre de tir, au-dessus de la main ; son œil est ouvert, la clarté y tient seule
    ec = [(1.75, 0.95), (2.60, 1.45), (2.64, 0.85), (3.45, 1.20), (3.49, 0.66), (4.30, 1.00), (4.34, 0.50), (5.05, 0.80), (5.10, 0.0)]
    pr = [(r_ * k, -h * k, "v") for r_, h in ec] + [(r_ * k, h * k, "v") for r_, h in reversed(ec[:-1])]
    if not F.fin():
        pr = [(1.75 * k, -1.0 * k, "v"), (5.05 * k, -0.5 * k, "v"), (5.05 * k, 0.5 * k, "v"), (1.75 * k, 1.0 * k, "v")]
    m = F.tour([*pr, pr[0]], n=None if F.fin() else 12)
    o.ajoute("lentille", m.matrice(F.vers((0, -1, 0)), p0), ("verre_phare", M.verre, dict(teinte=(1.0, 0.90, 0.72), onde=0.3, sale=0.35, graine=6)), vif=20)
    o.ajoute("oeillet", F.tube(np.stack([p0[0] + 1.72 * k * np.cos(np.linspace(0, TAU, 80, endpoint=False)), np.zeros(80), p0[2] + 1.72 * k * np.sin(np.linspace(0, TAU, 80, endpoint=False))], 1), 0.30 * k, ferme=True, haut=(0, 1, 0)), CU_V, vif=60)
    o.ajoute("lanterne", F.boule((1.10 * k, 0.9 * k, 1.10 * k), centre=p0), lum("phare", AMBRE, 6.0), vif=80, flotte=True)
    t = np.linspace(0, TAU, 200, endpoint=False)
    o.ajoute("monture", F.tube(np.stack([p0[0] + R * np.cos(t), 0 * t, p0[2] + R * np.sin(t)], 1), 0.86 * k, ferme=True, haut=(0, 1, 0), aplati=1.5), CU_V, vif=60)
    o.ajoute("rivets", F.reunit([F.boule(0.36 * k, centre=(p0[0] + R * math.cos(a), y * 1.22 * k, p0[2] + R * math.sin(a)), densite=0.5) for a in np.linspace(0, TAU, 12, endpoint=False) for y in (-1, 1)] if F.fin() else []), IV, vif=60)
    poignee(o, "cuir", CUIR_NOIR, r=1.58, graine=9)
    corde(o)
    fin_arc(o, foyer=(3.0, 0, 20.0), lueur=AMBRE["couleur"])


# ---- légendaire --------------------------------------------------------------------------------------------------------
@recette("skyline_thread", 164.0, **VUE)
def skyline_thread(o):
    """Fil d'Horizon : légendaire. Le ciel d'un côté, la mer de l'autre. Les deux branches ne se touchent pas : seule la ligne d'horizon les tient."""
    f = [(4.6, 11.5), (7.4, 22.0), (6.4, 36.0), (-0.6, 51.5), (-11.4, 65.0), (-19.6, 73.5), (-23.0, 80.0)]
    for s in (1, -1):
        # croissant plat : large au milieu, effilé aux deux bouts
        c = ligne(f, s, 200)[:, [0, 2]]
        t = np.linspace(0, 1, 200)
        d = np.gradient(c, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        n = np.stack([d[:, 1], -d[:, 0]], 1) * s
        w = G(1.45) * (0.32 + 4.3 * np.sin(np.pi * t ** 0.72) ** 0.95)
        b = np.concatenate([c + n * (w * 0.62)[:, None], (c - n * (w * 0.38)[:, None])[::-1]])
        b = F.reechantillonne(np.column_stack([np.vstack([b, b[:1]]), np.zeros(len(b) + 1)]), 900 if F.fin() else 260)[:-1, :2]
        m = P.plaque(P.Contour(b), lambda d_, x, z: 1.25 * np.clip(d_ / 1.5, 0, 1) ** 0.75, lignes=(1.0,), relief=lambda x, z, d_, k: P.battu(6, 1.6, 0.012, 0.004)(x, z, d_, k))
        m.att["haut"] = np.full(len(m.v), 1.0 if s > 0 else 0.0)
        m.att["bout"] = np.clip(np.abs(m.v[:, 2]) / B(80.0), 0, 1)
        o.ajoute(f"branche{s}", m, ("ciel_et_mer", _ciel, dict(graine=5)), vif=30)
        # trois lignes de marée en or pâle, qui s'arrêtent l'une après l'autre
        for k, e in enumerate((0.40, 0.29, 0.18)):
            i, j = int((0.10 + 0.05 * k) * 199), int((0.90 - 0.13 * k) * 199)
            for y in (-1, 1):
                q = np.stack([c[i:j, 0] + n[i:j, 0] * w[i:j] * e, 0 * t[i:j], c[i:j, 1] + n[i:j, 1] * w[i:j] * e], 1)
                dd = np.minimum(1.25, 1.25 * np.clip(P.Contour(b).distance(q[:, [0, 2]]) / 1.5, 0, 1) ** 0.75)
                q[:, 1] = y * dd * 1.0
                o.ajoute(f"maree{s}{k}{y}", F.tube(q, lambda u: 0.13 * G(1.15) * np.clip(np.minimum(u, 1 - u) * 14, 0.2, 1), n=None if F.fin() else 3), OR, vif=60)
        # griffe d'or qui finit chaque branche, face à la poignée
        p = np.array([f[0][0], 0, s * B(f[0][1])])
        o.ajoute(f"griffe{s}", F.tube(F.courbe([p + [1.4, 0, s * 4.6], p + [0.5, 0, s * 1.0], p + [-1.1, 0, -s * 1.3], p + [-3.0, 0, -s * 1.5]], 50), lambda u: G(1.2) * 1.15 * (1 - 0.72 * u), haut=(0, 1, 0)), OR, vif=60)
        bout(o, s, OR, r=0.80, x=XC - 0.6)
        # la lumière qui tient l'écart
        o.ajoute(f"lien{s}", F.tube(F.courbe([(0.2, 0, s * B(7.4)), (1.4, 0, s * B(9.6)), (3.9, 0, s * B(12.4)), (5.6, 0, s * B(17.5))], 60), lambda u: 0.55 * G(1.2) * np.sin(np.pi * np.clip(0.08 + u * 0.86, 0, 1)) ** 0.7), lum("horizon", AMBRE, 4.6), vif=80, flotte=True)
    poignee(o, "cuir", CUIR_BLEU, r=1.52, graine=10, h=6.0)
    for s in (1, -1):
        virole(o, s * B(6.2), 1.2 * G(1.3), 1.55 * G(1.2), 0.86, 0.45 * G(1.2), OR, f"bague{s}", 3 + s)
    corde(o, r=0.14, noeuds=False, lueur=lum("horizon", AMBRE, 4.6))
    fin_arc(o, foyer=(XC, 0, 0), lueur=AMBRE["couleur"])


def _ciel(g, graine=0):
    """Émail : la branche du haut passe de l'aube à la nuit, celle du bas du rivage au large."""
    p, b, h = g.pos(), g.att("bout"), g.att("haut")
    n = (g.bruit(p, 3.0, 4, 0.6, 0.6, graine) - 0.5) * 0.30
    ciel = g.rampe((b + n).borne(0, 1), [(0.0, (0.95, 0.46, 0.20)), (0.22, (0.72, 0.24, 0.20)), (0.42, (0.24, 0.12, 0.27)), (0.66, (0.040, 0.050, 0.150)), (1.0, (0.012, 0.018, 0.055))])
    mer = g.rampe((b + n).borne(0, 1), [(0.0, (0.74, 0.60, 0.34)), (0.20, (0.13, 0.42, 0.38)), (0.48, (0.020, 0.170, 0.215)), (0.78, (0.010, 0.060, 0.115)), (1.0, (0.006, 0.022, 0.050))])
    c = g.mel(mer, ciel, h)
    et = g.cellules(p, 0.95, "F1").lisse(0.075, 0.045) * h * b.lisse(0.45, 0.65)
    va = ((p.z * 1.4 + g.bruit3(p, 2.0, 3, graine + 2).x * 3.0).sin()).lisse(0.86, 0.97) * (1.0 - h)
    c = g.mel(c, (0.92, 0.88, 0.76), (et + va * 0.35).borne(0, 1))
    m = g.att("d").lisse(1.05, 0.85)
    c = g.mel(c, (0.72, 0.56, 0.30), m)
    return dict(couleur=c, rug=g.mel(0.14, 0.24, m), metal=m, vernis=1.0 - m, vernis_rug=0.05, lueur=c * et, force=1.4)


@recette("last_glow", 164.0, **VUE)
def last_glow(o):
    """Dernière Lueur : légendaire. Deux mèches de phare brûlées jusqu'au bout. Au bout, justement, il en reste."""
    f = [(0.6, 6.0), (4.0, 15.0), (6.0, 27.0), (3.4, 42.0), (-5.2, 57.0), (-15.4, 69.0), (-21.8, 76.5), (-23.0, 80.0)]
    for s in (1, -1):
        c = ligne(f, s, 420 if F.fin() else 24)
        t = np.linspace(0, 1, len(c))
        # la mèche : trois torons, brûlés de plus en plus loin
        T_, N_, B_ = F.reperes(c, haut=(0, 1, 0))
        r = G() * (1.95 - 0.95 * t ** 1.2)
        if F.fin():
            to = []
            for k in range(3):
                a = TAU * k / 3 + t * TAU * 7.5 * s
                q = c + (r * 0.52)[:, None] * (np.cos(a)[:, None] * N_ + np.sin(a)[:, None] * B_)
                m = F.tube(q, lambda u: G() * (1.95 - 0.95 * u ** 1.2) * 0.60)
                m.gonfle(0.09 * np.sin(m.att["tour"] * 9 + m.att["long"] * 2.6) + 0.10 * fbm(m.v, 0.7, 4, k))
                m.att["brule"] = m.att["long"] / m.att["long"].max()
                to.append(m)
            m = F.reunit(to)
        else:
            m = F.tube(c, lambda u: G() * (1.95 - 0.95 * u ** 1.2) * 1.05, n=6 if F.ecart() < 0.2 else 4)
            m.att["brule"] = m.att["long"] / m.att["long"].max()
        o.ajoute(f"meche{s}", m, ("meche_brulee", _meche, dict(graine=4)), vif=60)
        # la lueur : braise au bout, puis une flamme qui n'y touche plus
        p = c[-1]
        o.ajoute(f"braise{s}", F.boule((1.35 * G(1.25), 1.25 * G(1.25), 1.7 * G(1.25)), centre=p, relief=(lambda n: 0.10 * fbm(n, 0.4, 3, 2)) if F.fin() else None), lum("derniere_lueur", BRAISE, 4.6), vif=80)
        fl = F.tour([(0, 0.0), (0.85, 0.9), (1.15, 2.0), (0.80, 3.6), (0.30, 5.2), (0, 6.4)]).taille(G(1.25))
        v = np.array([-0.30, 0, 0.95 * s])
        o.ajoute(f"flamme{s}", fl.matrice(F.vers(v), p + v * 2.9 * G(1.2)), lum("flamme_libre", AMBRE, 4.2), vif=80, flotte=True)
        # coulures de cire claire et trois lignes d'or à la naissance de la branche
        for k in range(3):
            i = int((0.10 + 0.055 * k) * (len(c) - 1))
            an = np.linspace(0, TAU, 90, endpoint=False)
            o.ajoute(f"maree{s}{k}", F.tube(c[i] + (r[i] * 1.16) * (np.cos(an)[:, None] * N_[i] + np.sin(an)[:, None] * B_[i]), (0.44 - 0.07 * k) * G(1.2), ferme=True, haut=T_[i]), OR, vif=60)
    # la poignée est une bougie : cire d'abeille, coulée sur les torons
    g = np.random.default_rng(3)
    def cire(p):
        k = G(1.2)
        d = Q.cylindre(p, (0, 0, 0), 1.72 * k, B(7.6) * 2, 0.6)
        for j in range(9):
            a, z, L = TAU * j / 9 + 0.2, (B(8.0) - 0.6) * (1 if j % 2 else -1), g0[j]
            q = np.array([(1.55 * k * math.cos(a), 1.55 * k * math.sin(a), z), (1.62 * k * math.cos(a), 1.62 * k * math.sin(a), z - math.copysign(L, z))])
            d = Q.union(d, Q.chaine(p, q, (0.42 * k, 0.34 * k), 0.0), 0.35)
        return d
    g0 = g.uniform(1.2, 4.6, 9) * (0.6 if F.icone() else 1.0)
    if F.fin():
        m = Q.volume(cire, (-2.9, -2.9, -B(9.6) - 0.6), (2.9, 2.9, B(9.6) + 0.6), pas=0.10, relief=lambda p: 0.03 * fbm(p, 0.9, 3, 3))
    else:
        m = F.tour([(0, -B(8.4)), (1.8, -B(8.4), "v"), (1.72, 0), (1.8, B(8.4), "v"), (0, B(8.4))])
    o.ajoute("cire", m, ("cire_abeille", M.cire, dict(clair=(0.74, 0.52, 0.24), sombre=(0.42, 0.24, 0.085), graine=3, rug=0.36)), vif=60)
    corde(o, r=0.14, noeuds=False, lueur=lum("flamme_libre", AMBRE, 3.2))
    fin_arc(o, foyer=(-23.0, 0, 82.0), lueur=BRAISE["couleur"], axe_flottant=dict(pieces=[dict(piece=f"flamme{s}", centre=[-23.0, 0, 82.0 * s], axe=[0, 0, 1], genre="flamme") for s in (1, -1)]))


def _meche(g, graine=0):
    """Coton de mèche : cru près de la main, roussi, puis charbon, puis braise."""
    p = g.pos()
    b = g.att("brule") + (g.bruit(p, 1.4, 5, 0.6, 0.3, graine) - 0.5) * 0.22
    v = g.bruit(p, 0.30, 4, 0.65, 0.2, graine + 1)
    c = g.rampe(b.borne(0, 1), [(0.0, (0.50, 0.42, 0.29)), (0.22, (0.40, 0.30, 0.17)), (0.40, (0.150, 0.078, 0.036)), (0.55, (0.022, 0.017, 0.016)), (1.0, (0.012, 0.010, 0.010))])
    c = c * (0.55 + v * 0.9)
    f = g.cellules(p + g.bruit3(p, 0.9, 3, graine) * 0.5, 0.95, "DISTANCE_TO_EDGE").lisse(0.13, 0.02) * b.lisse(0.62, 0.95)
    c = g.mel(c, (0.004, 0.004, 0.005), M.crasse(g, p, graine, 0.42, 0.45) * 0.85)
    return dict(couleur=c, rug=0.88, relief=(v - 0.5) * 0.06, lueur=g.mel((1.0, 0.10, 0.006), (1.0, 0.42, 0.07), f) * f, force=3.4)
