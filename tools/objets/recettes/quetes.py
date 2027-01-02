"""Objets de quête : une lanterne qui éclaire ce qu'on a oublié, un plan annoté, un dessin d'enfant et un relevé à la craie."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier.bruits import cretes, fbm, lisse
from ..atelier.dessin import Dessin
from ..atelier.motifs import lit
from .communs import Paroi, TAU, cordelette
from .forge import CORDE, CU, CU_V, cuir, lum

MEMOIRE = dict(couleur=(0.30, 0.07, 1.0), coeur=(0.62, 0.40, 1.0))
VERT_DE_GRIS = ("cuivre_oublie", M.cuivre, dict(graine=6, oxy=1.9, use=0.45))


# ---- papiers ----------------------------------------------------------------------------------------------------------
def feuille_dessinee(g, couleurs=(), craie=0.0, graine=0, **k):
    """Papier et ses traits. `couleurs` : (attribut, couleur, présence). `craie` : le grain du papier mange le trait."""
    p = g.pos()
    r = M.papier(g, graine=graine, **k)
    fin = g.bruit(p, 0.045, 3, 0.7, 0, graine + 21)
    use = g.bruit(p, 1.3, 3, 0.55, 0.3, graine + 22)
    for i, (nom, c, force) in enumerate(couleurs):
        e = g.att(nom).lisse(0.018, -0.018)
        manque = (fin + (use - 0.5) * 0.5).lisse(0.28 + 0.24 * craie, 0.46 + 0.22 * craie)
        r["couleur"] = g.mel(r["couleur"], c, e * manque * force)
        r["rug"] = g.mel(r["rug"], 0.92, e)
    return r


def deroule(L, plat, r0, serre, n=2400):
    """Coupe d'une feuille qui a gardé la mémoire de son rouleau : plate au milieu, enroulée aux deux bouts. Renvoie s, x, h."""
    s = np.linspace(0, L / 2, n)
    k = np.where(s > plat, 1 / np.maximum(r0 - serre * (s - plat), 0.35), 0.0) * lisse(s, plat, plat + 1.2)
    a = np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2 * np.diff(s))])
    x = np.concatenate([[0], np.cumsum(np.cos((a[1:] + a[:-1]) / 2) * np.diff(s))])
    h = np.concatenate([[0], np.cumsum(np.sin((a[1:] + a[:-1]) / 2) * np.diff(s))])
    return s, x, h


def feuille(o, nom, larg, haut, forme, matiere, dessin=None, ronge=0.10, epais=0.035, plis=(), graine=0, finesse=0.045, nj=(9, 4)):
    """Feuille de `larg` × `haut` centimètres. `forme(x, y)` la place dans l'espace ; `plis` : (axe, position, profondeur)."""
    fin = F.fin()
    nu, nv = (int(larg / finesse), int(haut / finesse)) if fin else (nj[0] if F.ecart() < 0.2 else max(3, nj[0] // 2), nj[1] if F.ecart() < 0.2 else 2)

    def f(u, v):
        x, y = (u - 0.5) * larg, (v - 0.5) * haut
        if fin and ronge:                              # bords mangés
            x = x * (1 - ronge / larg * (1 + fbm(np.stack([y, 0 * y + 7.1, np.sign(x)], -1), 0.7, 4, graine)) * lisse(np.abs(u - 0.5), 0.40, 0.5))
            y = y * (1 - ronge / haut * (1 + fbm(np.stack([x, 0 * x + 3.3, np.sign(y) * 2], -1), 0.7, 4, graine + 1)) * lisse(np.abs(v - 0.5), 0.40, 0.5))
        return forme(x, y)
    m = F.nappe(f, nu, nv)
    x, y = (m.att["u"] - 0.5) * larg, (m.att["v"] - 0.5) * haut
    if fin:
        h = 0.030 * fbm(np.stack([x, y, 0 * x + graine], -1), 3.2, 4, graine + 2) + 0.012 * fbm(np.stack([x, y, 0 * x], -1), 0.6, 3, graine + 3)
        for a, c, d in plis:
            q = (x if a == "x" else y) - c + 0.03 * fbm(np.stack([x, y, 0 * x + 5], -1), 1.5, 3, graine + 4)
            h = h + d * np.exp(-(q / 0.10) ** 2) - d * 0.35 * np.exp(-(q / 0.45) ** 2)
        m.gonfle(h)
        if dessin is not None:
            dessin.pose(m, x, y)
    m = F.epaissit(m, epais if fin else max(epais, 0.10))
    return o.ajoute(nom, m, matiere, vif=70)


# ---- la lanterne ------------------------------------------------------------------------------------------------------
@recette("memory_lantern", 30.0, az=24, el=10, carte=0.10)
def memory_lantern(o):
    """Lanterne des Souvenirs : rare. Elle n'éclaire pas les murs, elle éclaire ce qu'on a oublié d'y voir. Autour de la flamme
    tournent des bandes de papier : des noms, que seule cette lumière rend lisibles."""
    n = 7
    # pied et chapeau de cuivre verdi, tournés
    o.ajoute("pied", F.tour([(0, 0.0), (5.3, 0.0, "v"), (5.7, 0.5), (5.3, 1.05, "v"), (4.5, 1.25), (4.1, 1.9), (4.55, 2.5, "v"), (4.2, 2.85, "v"), (0, 2.7)], relief=lambda t, s, r, z: 0.10 * np.cos(14 * t) * (r > 4.9) * (z < 1.1)), VERT_DE_GRIS, vif=40)
    perce = lambda t, z: lit("sap", ((t * 7 / TAU) % 1 - 0.5) * 2.6, (z - 20.35) / 0.95) * (np.abs(z - 20.35) < 0.95)
    o.ajoute("chapeau", F.tour([(0, 18.2), (3.7, 18.2, "v"), (4.5, 18.5), (4.55, 19.0, "v"), (4.0, 19.3), (3.35, 20.4), (2.2, 21.5), (1.25, 22.1, "v"), (1.45, 22.6), (0.95, 23.2, "v"), (0, 23.3)],
                               relief=lambda t, s, r, z: -0.20 * perce(t, z) * (r > 2.0) + 0.10 * np.cos(14 * t) * (r > 4.2)), VERT_DE_GRIS, vif=40)
    # nervures : comme des côtes, plus épaisses en bas, un éperon à mi-hauteur
    for k in range(n):
        a = TAU * (k + 0.5) / n
        d = np.array([math.cos(a), math.sin(a), 0])
        c = F.courbe([d * 4.35 + [0, 0, 2.3], d * 6.0 + [0, 0, 5.0], d * 6.75 + [0, 0, 8.6], d * 6.0 + [0, 0, 13.0], d * 4.4 + [0, 0, 16.7], d * 3.7 + [0, 0, 18.7]], 160)
        o.ajoute(f"cote{k}", F.tube(c, lambda t: 0.50 * (1 - 0.42 * t) * (1 + 0.30 * np.exp(-((t - 0.40) / 0.05) ** 2)), aplati=0.72, haut=tuple(d)), VERT_DE_GRIS, vif=50)
        e = F.courbe([d * 6.7 + [0, 0, 8.1], d * 7.55 + [0, 0, 8.9], d * 7.95 + [0, 0, 10.1]], 40)
        o.ajoute(f"eperon{k}", F.tube(e, lambda t: 0.30 * (1 - 0.85 * t)), VERT_DE_GRIS, vif=60)
    # verre soufflé, avec son pied et son col pris dans le cuivre
    p = [(0, 2.9), (2.6, 2.9, "v"), (4.0, 4.0), (5.15, 6.6), (5.35, 9.0), (4.75, 12.6), (3.5, 16.0), (3.0, 18.0, "v"), (2.75, 18.0, "v"), (3.25, 15.9), (4.48, 12.5), (5.07, 9.0), (4.87, 6.7), (3.8, 4.35), (2.5, 3.3), (0, 3.25)]
    o.ajoute("verre", F.tour(p, relief=lambda t, s, r, z: 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 2.4, 3, 6)), ("verre_memoire", M.verre, dict(teinte=(0.955, 0.945, 0.985), graine=4)), vif=40)
    # la flamme : droite, sans fumée
    o.ajoute("meche", F.tube(np.array([[0, 0, 3.0], [0.05, 0, 4.0], [0, 0.05, 5.0]]), 0.34), VERT_DE_GRIS, vif=60)
    fl = F.tour([(0, 4.6), (1.15, 5.2), (1.95, 6.7), (1.85, 8.5), (1.05, 11.0), (0.40, 13.2), (0, 14.6)], relief=lambda t, s, r, z: 0.10 * np.cos(3 * t + z * 0.9) * lisse(z, 5.0, 7.0))
    fl.deforme(lambda q: q + np.stack([0.18 * np.sin(q[:, 2] * 0.8), 0.22 * np.sin(q[:, 2] * 0.65 + 1), 0 * q[:, 2]], 1))
    o.ajoute("flamme", fl, lum("flamme_memoire", MEMOIRE, 2.6), vif=80, flotte=True)
    # les noms : des bandes de papier en orbite dans le verre, et trois qui sont déjà sorties
    g = np.random.default_rng(5)
    for k, (r, a, z, L, inc, dehors) in enumerate(((3.7, 0.95, 7.6, 4.8, 16, 0), (3.6, 2.4, 9.6, 4.4, -16, 0), (3.6, 4.2, 6.6, 4.4, 10, 0), (2.8, 5.7, 12.4, 4.0, -22, 0), (8.6, 0.95, 12.6, 4.2, 26, 1), (8.4, -0.72, 6.0, 3.8, -30, 1), (6.6, 0.35, 19.6, 3.3, 38, 1))):
        l = 1.02 if dehors else 0.92
        i = math.radians(inc)

        def bande(u, v, r=r, a=a, z=z, L=L, l=l, i=i, k=k):
            s, h = (v - 0.5) * L, (u - 0.5) * l
            t = a + (s * math.cos(i) - h * math.sin(i)) / r
            q = r + 0.28 * np.sin(v * 5.0 + k) + 0.10 * np.sin(v * 11 + 2 * k)
            return np.stack([q * np.cos(t), q * np.sin(t), z + s * math.sin(i) + h * math.cos(i) + 0.16 * np.sin(v * 4 + k)], -1)
        m = F.nappe(bande, 26 if F.fin() else 1 + 1, 150 if F.fin() else 6)
        x, y = (m.att["v"] - 0.5) * L, (m.att["u"] - 0.5) * l
        if F.fin():
            d = Dessin(0.02, 11 + k, gras=1.5)
            t = np.linspace(-L / 2 + 0.45, L / 2 - 0.45 - 0.3 * (k % 2), 400)
            d.trait("nom", np.stack([t, 0.17 * np.sin(t * 9.5 + k) * (0.6 + 0.4 * np.sin(t * 3.1 + 2 * k)) + 0.06 * np.sin(t * 21)], 1), 0.115, leve=0.12)
            d.pose(m, x, y)
        o.ajoute(f"nom{k}", F.epaissit(m, 0.035 if F.fin() else 0.08), ("bande_nom", bande_mat, dict(graine=3)), vif=80, flotte=True)
    # anse articulée et sangle de prise
    for s in (-1, 1):
        o.ajoute(f"oreille{s}", F.tour([(0, -0.5), (0.72, -0.5, "v"), (0.80, 0.0), (0.72, 0.5, "v"), (0, 0.5)]).tourne("x", 90).bouge(0, s * 4.45, 19.0), VERT_DE_GRIS, vif=40)
    t = np.linspace(-0.12, math.pi + 0.12, 160)
    a = np.stack([0.5 * np.sin(t), 4.75 * np.cos(t), 19.2 + 7.9 * np.sin(t)], 1)
    o.ajoute("anse", F.tube(a, lambda u: 0.31 + 0.05 * np.cos(u * 40)), VERT_DE_GRIS, vif=60)
    k = np.abs(t - math.pi / 2) < 0.52
    o.ajoute("poignee", F.tube(a[k], lambda u: 0.62 * np.clip(np.minimum(u, 1 - u) * 14, 0.6, 1) + (0.05 * np.abs(np.sin(u * 52)) if F.fin() else 0)), cuir("cuir_lanterne", (0.110, 0.062, 0.050), (0.030, 0.017, 0.015)), vif=60)
    o.reperes = dict(foyer=(0.0, 0.0, 7.5), lueur=MEMOIRE["couleur"], axe_flottant=dict(pieces=[
        dict(piece="nom0", avec=[f"nom{k}" for k in range(1, 7)], centre=[0, 0, 9.0], axe=[0, 0, 1], genre="tourne", tour_s=18.0),
        dict(piece="flamme", centre=[0, 0, 5.0], axe=[0, 0, 1], genre="flotte", tour_s=2.4)]))


def bande_mat(g, graine=0):
    """Papier clair ; l'écriture ne se voit que parce que la flamme la traverse."""
    r = M.papier(g, graine=graine, clair=(0.78, 0.72, 0.66), sombre=(0.44, 0.36, 0.32), vieux=0.5)
    e = g.att("nom").lisse(0.018, -0.018)
    r["couleur"] = g.mel(r["couleur"], (0.10, 0.03, 0.30), e)
    r["lueur"], r["force"] = MEMOIRE["couleur"], e * 1.9 + 0.16
    return r


# ---- le plan ----------------------------------------------------------------------------------------------------------
def plan_du_quai():
    """Le quai vu d'en haut : la digue, trois appontements, des coques à l'amarre, les marches qui comptent la marée, et six trappes en rouge."""
    d = Dessin(0.035, 4, gras=1.75)
    # le bord du quai, doublé, et ses pavés
    bord = [(-10.8, 1.6), (-7.2, 1.9), (-6.6, 1.2), (-2.4, 1.0), (-1.8, 1.7), (3.4, 1.5), (4.0, 0.8), (8.2, 1.0), (10.9, 1.9)]
    d.trait("encre", bord, 0.13)
    d.trait("encre", [(x, y + 0.42) for x, y in bord], 0.05)
    for x in np.arange(-10.4, 10.6, 0.9):
        y = np.interp(x, [p[0] for p in bord], [p[1] for p in bord])
        d.trait("encre", [(x, y + 0.05), (x + 0.08, y + 0.40)], 0.045)
    # entrepôts et ruelles
    for x, y, w, h in ((-9.8, 3.0, 2.6, 2.3), (-6.6, 2.9, 1.9, 3.4), (-4.1, 2.5, 3.0, 1.8), (-3.9, 4.8, 2.1, 1.9), (-0.4, 3.0, 2.2, 3.5), (2.5, 2.7, 2.8, 2.0), (2.7, 5.2, 1.9, 1.6), (6.0, 2.6, 3.4, 2.7), (6.3, 5.8, 2.6, 1.0)):
        q = [(x, y), (x + w, y + 0.1), (x + w - 0.1, y + h), (x + 0.05, y + h - 0.12)]
        d.trait("encre", q, 0.075, ferme=True)
        d.trait("encre", [(x, y + h / 2), (x + w, y + h / 2 + 0.04)], 0.04)
        d.hachures("encre", [(x + 0.1, y + 0.1), (x + w - 0.1, y + 0.1), (x + w - 0.1, y + h / 2), (x + 0.1, y + h / 2)], 0.20, 52, 0.032)
    # appontements, pieux, coques
    for x, l in ((-7.9, 6.6), (-0.9, 7.6), (5.9, 6.1)):
        d.trait("encre", [(x, 1.1), (x + 0.1, 1.1 - l), (x + 1.15, 1.1 - l), (x + 1.15, 1.0)], 0.085)
        for y in np.arange(0.6, 1.4 - l, -0.42):
            d.trait("encre", [(x + 0.06, y), (x + 1.12, y + 0.03)], 0.035)
        for y in np.arange(0.2, 1.3 - l, -1.7):
            for s in (-0.16, 1.32):
                d.cercle("encre", (x + s, y), 0.13, 0.05)
    for x, y, a, L in ((-5.2, -2.2, 86, 3.4), (-10.0, -2.9, 92, 2.8), (2.3, -2.6, 95, 3.9), (4.3, -3.9, 88, 2.5), (8.8, -2.6, 84, 3.2)):
        t = np.linspace(0, TAU, 60, endpoint=False)
        q = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.8 * L / 2, np.sin(t) * L * 0.17 * (1 + 0.25 * np.cos(t))], 1)
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        r = lambda p: np.stack([x + p[:, 0] * c - p[:, 1] * s, y + p[:, 0] * s + p[:, 1] * c], 1)
        d.trait("encre", r(q), 0.075, ferme=True)
        d.trait("encre", r(q * 0.68), 0.04, ferme=True)
        d.trait("encre", r(np.array([[-L * 0.42, 0], [L * 0.44, 0]])), 0.05)
    # la mer : treize lignes, et les marches de marée
    for k in range(13):
        y = -4.1 - 0.30 * k * (1 + 0.03 * k)
        t = np.linspace(-11.4 + 0.2 * (k % 3), 11.4 - 0.3 * (k % 2), 300)
        if y > -8.2:
            d.trait("encre", np.stack([t, y + 0.10 * np.sin(t * 1.9 + k * 1.3)], 1), 0.036, leve=0.42 + 0.02 * k, main=0.02)
    # boussole d'Aelyra : pas de nord, un sens de marche
    c = np.array([-8.9, -6.4])
    d.cercle("encre", c, 1.25, 0.07).cercle("encre", c, 0.95, 0.035)
    d.trait("encre", [c + [-0.75, -0.5], c + [0.95, 0.55]], 0.10).trait("encre", [c + [0.95, 0.55], c + [0.30, 0.62]], 0.08).trait("encre", [c + [0.95, 0.55], c + [0.72, -0.05]], 0.08)
    for a in np.linspace(0, TAU, 13, endpoint=False):
        d.trait("encre", [c + 1.25 * np.array([math.cos(a), math.sin(a)]), c + 1.46 * np.array([math.cos(a), math.sin(a)])], 0.045)
    # des mots en boucles, sans une lettre
    for x, y, L in ((6.7, -6.6, 3.6), (6.7, -7.15, 2.7), (-9.7, 6.5, 3.4), (-9.7, 5.95, 2.2)):
        t = np.linspace(0, L, 200)
        d.trait("encre", np.stack([x + t, y + 0.13 * np.sin(t * 10.5) * (0.6 + 0.4 * np.sin(t * 2.3 + x))], 1), 0.05, leve=0.10, main=0.02)
    # les trappes que le gardien du quai n'est pas censé connaître
    for k, (x, y) in enumerate(((-7.4, -3.2), (-2.6, 3.4), (0.75, 5.2), (-0.35, -4.9), (7.4, 4.0), (6.45, -2.4))):
        q = 0.58
        d.trait("rouge", [(x - q, y - q), (x + q, y - q), (x + q, y + q), (x - q, y + q)], 0.120, ferme=True)
        d.trait("rouge", [(x - q, y - q), (x + q, y + q)], 0.09).trait("rouge", [(x - q, y + q), (x + q, y - q)], 0.09)
    d.trait("rouge", [(-6.8, -3.1), (-4.2, 0.9), (-2.7, 2.8)], 0.07, courbe=True, leve=0.30)
    d.trait("rouge", [(-0.1, -4.3), (0.2, 0.8), (0.7, 4.5)], 0.07, courbe=True, leve=0.30)
    d.cercle("rouge", (6.5, -2.4), 1.25, 0.09, 0.3, TAU + 0.6)
    return d


@recette("quay_map", 27.0, az=8, el=52, pose=[("z", -14)])
def quay_map(o):
    """Plan du quai : commun. Encre brune, et six croix rouges ajoutées plus tard : des trappes que le gardien n'est pas censé connaître."""
    L, H = 27.0, 17.6
    s, x, h = deroule(L, 8.2, 1.85, 0.16)

    def forme(a, b):
        y = np.sign(a) * np.interp(np.abs(a), s, x)
        z = np.interp(np.abs(a), s, h)
        r = 1 + 0.05 * b / H * np.sign(a)                # un bout roulé plus serré que l'autre
        return np.stack([-b, y, 0.12 + z * r + 0.10 * np.sin(a * 0.45 + b * 0.2) + 0.55 * lisse(b, 6.4, 9.2) * np.exp(-((a - 6.4) / 2.2) ** 2)], -1)
    feuille(o, "plan", L, H, forme, ("papier_plan", feuille_dessinee, dict(graine=5, clair=(0.70, 0.575, 0.385), sombre=(0.36, 0.245, 0.125), couleurs=(("encre", (0.030, 0.015, 0.011), 0.97), ("rouge", (0.50, 0.018, 0.010), 0.97)), craie=-0.45)),
            plan_du_quai() if F.fin() else None, ronge=0.42, plis=(("x", -4.6, -0.05), ("x", 4.4, 0.05), ("y", 0.0, -0.05)), graine=3, nj=(22, 4))
    # la ficelle qui le tenait roulé, encore passée autour d'un bout
    r = float(np.max(h)) / 2
    y0 = float(x[np.argmax(h)]) if True else 0
    t = np.linspace(0, TAU * 2.1, 220)
    yc = float(np.interp(8.2 + 1.85 * math.pi / 2, s, x)) - 0.35
    c = np.stack([-3.2 + 0.42 * t / TAU, -yc + (r + 0.28) * np.cos(t + 0.6), 0.15 + r + (r + 0.24) * np.sin(t + 0.6)], 1)
    c[:, 2] = np.maximum(c[:, 2], 0.22)
    o.ajoute("ficelle", F.corde(c, 0.22, poils=0.08), CORDE, vif=70)
    b = c[-1]
    for k, q in enumerate(([b, b + [0.6, 1.4, 0.1], b + [2.4, 2.4, -0.6], b + [4.6, 1.8, -1.0]], [c[0], c[0] + [-1.0, 1.4, -0.2], c[0] + [-2.4, 3.0, -1.4], c[0] + [-1.6, 4.6, -1.9]])):
        q = np.array(q, float)
        q[:, 2] = np.maximum(q[:, 2], 0.30)
        o.ajoute(f"ficelle_bout{k}", F.corde(F.courbe(q, 90), 0.20, poils=0.08), CORDE, vif=70)


# ---- le dessin d'enfant -----------------------------------------------------------------------------------------------
def dessin_enfant():
    """Une ville à coupoles sous des lignes ondulées, des gens aux fenêtres. Treize vagues, comptées avec les doigts."""
    d = Dessin(0.10, 8, gras=1.75)
    # la ville : cinq coupoles de travers
    sol = -5.6
    maisons = ((-6.2, 2.5, 3.0), (-3.4, 2.7, 4.3), (-0.3, 3.3, 5.3), (3.2, 2.6, 3.7), (6.1, 2.3, 2.7))
    for k, (x, w, h) in enumerate(maisons):
        t = np.linspace(0, math.pi, 30)
        dome = [(x + w / 2 * math.cos(a), sol + h * 0.60 + (h * 0.40 + 0.25) * math.sin(a)) for a in t]
        d.trait("noir", [(x + w / 2, sol), *dome, (x - w / 2, sol)], 0.13, ferme=True)
        d.hachures("ocre", [(x + w / 2 - 0.1, sol + h * 0.60), *dome[1:-1], (x - w / 2 + 0.1, sol + h * 0.60)], 0.20, 62 + 9 * k, 0.15, deborde=0.12)
        d.trait("noir", [(x, sol + h + 0.2), (x + 0.05, sol + h + 0.75)], 0.12)
        d.cercle("ocre", (x + 0.05, sol + h + 0.92), 0.17, 0.14)
        # des gens aux fenêtres : un carré, une tête, deux bras levés
        for j, (fx, fy) in enumerate(((-0.55, 0.9), (0.55, 1.0), (0.0, 2.2))[: 2 + (h > 4)]):
            a, b, q = x + fx * w / 2.8, sol + fy * h / 4.4 + 0.25, 0.42
            d.trait("noir", [(a - q, b - q), (a + q, b - q * 0.9), (a + q * 0.9, b + q), (a - q, b + q * 0.95)], 0.075, ferme=True)
            d.cercle("rouge", (a, b + 0.06), 0.13, 0.13)
            d.trait("rouge", [(a - 0.26, b + 0.16), (a, b - 0.16), (a + 0.26, b + 0.18)], 0.075)
    # treize vagues au-dessus de la ville : elles descendent en s'écartant
    for k in range(13):
        y = 6.6 - 0.54 * k + 0.06 * math.sin(k * 2.1)
        n = 6 + (k * 5) % 4
        t = np.linspace(-8.3 + 0.35 * math.sin(k * 1.7), 8.2 + 0.4 * math.cos(k * 2.3), 260)
        d.trait("bleu", np.stack([t, y + (0.15 + 0.05 * math.sin(k)) * np.sin(t * TAU * n / 16.5 + k * 0.9)], 1), 0.15 if k < 12 else 0.24, main=0.06)
    # et lui, devant, plus grand que les maisons
    d.cercle("rouge", (7.4, -1.7), 0.42, 0.14).trait("rouge", [(7.4, -2.1), (7.35, -3.6), (6.9, -4.9)], 0.15).trait("rouge", [(7.35, -3.6), (7.9, -4.9)], 0.15).trait("rouge", [(6.5, -2.2), (7.4, -2.7), (8.2, -2.0)], 0.14)
    return d


def pince_cuivre(o, p, larg=3.2, nom="pince", matiere=CU):
    """Pince de cuivre pliée sur le bord d'une feuille : la marque du peu commun. `p` : le milieu du bord, feuille face à +X, haut vers +Z."""
    c = np.array([(0.34, -1.35), (0.50, -0.8), (0.30, 0.0), (0.42, 0.55), (0.0, 0.86), (-0.42, 0.55), (-0.30, 0.0), (-0.50, -0.8), (-0.34, -1.35)])
    q = F.courbe(np.column_stack([c[:, 0], 0 * c[:, 0], c[:, 1]]), 90)
    m = F.nappe(lambda u, v: np.stack([np.interp(v * 89, np.arange(90), q[:, 0]), (u - 0.5) * larg * (1 - 0.10 * np.cos(v * TAU)), np.interp(v * 89, np.arange(90), q[:, 2])], -1), 60 if F.fin() else 1 + 1, 160 if F.fin() else 9)
    m = F.epaissit(m, 0.16)
    if F.fin():
        m.gonfle(0.020 * fbm(m.v, 0.8, 4, 3))
    o.ajoute(nom, m.bouge(*p), matiere, vif=50)
    for s in (-1, 1):
        o.ajoute(f"{nom}_rivet{s}", F.boule((0.14, 0.26, 0.26), centre=(p[0] + 0.50, p[1] + s * larg * 0.30, p[2] - 0.72)), matiere, vif=70)


@recette("tide_drawing", 19.0, az=16, el=12, pose=[("y", -12), ("x", 6)])
def tide_drawing(o):
    """Dessin de Ricochel : peu commun. À la craie grasse : une ville sous l'eau, des gens aux fenêtres, et treize vagues par-dessus."""
    L, H = 18.4, 15.0

    def forme(a, b):
        c = 0.0125 * a ** 2 + 0.55 * lisse(a + b, 11.5, 16.5) * 2.4 - 0.9 * lisse(-a - b, 11.0, 16.0) + 0.14 * np.sin(b * 0.7 + a * 0.3)
        return np.stack([c, a, b + H / 2 + 0.3], -1)
    feuille(o, "feuille", L, H, forme, ("papier_enfant", feuille_dessinee, dict(graine=9, craie=0.10, clair=(0.80, 0.725, 0.575), sombre=(0.50, 0.40, 0.27), vieux=0.45,
            couleurs=(("bleu", (0.006, 0.075, 0.420), 0.97), ("ocre", (0.700, 0.200, 0.012), 0.95), ("noir", (0.018, 0.016, 0.022), 0.95), ("rouge", (0.600, 0.022, 0.012), 0.97)))),
            dessin_enfant() if F.fin() else None, ronge=0.22, plis=(("x", 0.15, -0.075), ("y", -0.1, 0.075)), graine=6, nj=(8, 6))
    pince_cuivre(o, (0.10, 0.0, H + 0.15), 4.2)


# ---- le relevé --------------------------------------------------------------------------------------------------------
def releve(x, y):
    """Ce que la craie a accroché : un maillon plus grand que la feuille, huit entailles, et un sceau tout neuf. Entre 0 et 1."""
    # le maillon : deux ovales, vu de biais
    c, s = math.cos(0.42), math.sin(0.42)
    a, b = x * c + y * s, -x * s + y * c + 0.4
    q = np.hypot(a / 6.0, b / 9.4)
    d = np.abs(q - 0.78) * 7.4
    anneau = lisse(d, 1.75, 1.45)
    bord = np.exp(-((d - 1.60) / 0.20) ** 2)
    martele = 0.5 + 0.5 * fbm(np.stack([x, y, 0 * x], -1), 0.75, 3, 4)
    t = np.arctan2(b / 9.4, a / 6.0)
    ent = np.zeros_like(x)
    for k in range(8):                                  # huit entailles, une par siècle
        u = ((t - (2.35 + 0.17 * k) + math.pi) % TAU - math.pi) * 7.0
        ent = np.maximum(ent, np.exp(-(u / 0.13) ** 2) * (d < 1.05))
    # le sceau de la chancellerie, frais, posé par-dessus
    X, Y = x - 1.9, y + 4.35
    r = np.hypot(X, Y)
    sceau = np.maximum(lisse(np.abs(r - 2.35), 0.16, 0.08), lisse(np.abs(r - 1.98), 0.09, 0.04))
    sceau = np.maximum(sceau, lit("embleme", X / 1.72, Y / 1.72) * (r < 1.8))
    libre = lisse(r, 2.45, 2.75)
    v = (anneau * (0.42 + 0.30 * martele) + bord * 0.75) * libre
    v = v * (1 - 0.95 * ent * libre) + sceau
    return np.clip(v, 0, 1)


def craie_mat(g, graine=0):
    """Papier bleu nuit frotté à la craie : les coups vont tous dans le même sens, le grain du papier reste."""
    p = g.pos()
    r = M.papier(g, graine=graine, clair=(0.046, 0.066, 0.108), sombre=(0.016, 0.023, 0.043), vieux=0.35)
    a, b = g.att("fx"), g.att("fy")
    fin = g.bruit(p, 0.040, 3, 0.7, 0, graine + 21)
    coups = ((a * 0.66 + b * 0.75 + (g.bruit(p, 0.9, 3, 0.5, 0, graine + 3) - 0.5) * 0.55) * 17.0).sin() * 0.5 + 0.5
    plage = g.att("plage")
    k = (g.att("craie") * 1.05 + plage * 0.16 + (coups - 0.5) * 0.34 + (fin - 0.5) * 0.85 - 0.18).lisse(0.22, 0.62)
    r["couleur"] = g.mel(r["couleur"], (0.80, 0.80, 0.77), k * plage.lisse(0.0, 0.35) * 0.94)
    r["rug"] = 0.9
    return r


@recette("anchor_rubbing", 21.0, az=14, el=12, pose=[("y", -10), ("x", -7)])
def anchor_rubbing(o):
    """Relevé de l'Ancre : peu commun. Un maillon frotté à la craie sur du papier sombre : huit entailles, et un sceau bien trop récent."""
    L, H = 14.6, 20.0

    def forme(a, b):
        t = lisse(-b, 7.0, 10.0)
        c = 0.018 * a ** 2 + 0.10 * np.sin(b * 0.5 + 1) + 1.9 * t ** 2 + 0.8 * lisse(a - b * 0.25, 7.2, 10.2)
        return np.stack([c, a, b + H / 2 + 0.3 + 0.7 * t ** 2], -1)
    m = feuille(o, "feuille", L, H, forme, ("papier_craie", craie_mat, dict(graine=12)), None, ronge=0.26, plis=(("y", 3.4, -0.05), ("y", -3.2, 0.05)), graine=9, nj=(6, 9), finesse=0.050)
    p = o.pieces[-1].m
    if F.fin():
        x, y = (p.att["u"] - 0.5) * L, (p.att["v"] - 0.5) * H
        p.att["craie"], p.att["fx"], p.att["fy"] = releve(x, y), x, y
        b = fbm(np.stack([x, y, 0 * x + 2], -1), 2.2, 4, 7)
        p.att["plage"] = lisse(np.maximum(np.abs(x) / 6.4, np.abs(y) / 9.1) + 0.10 * b, 1.0, 0.82)
    pince_cuivre(o, (0.12, 0.0, H + 0.12), 3.6)
