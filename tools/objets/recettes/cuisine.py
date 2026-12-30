"""Plats et boissons nouveaux, retenus par « Concevoir combat, élevage et guildes »."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier import vivres as C
from ..atelier.bruits import bosses, cellules, cretes, fbm, lisse
from .communs import Paroi, TAU, anneau, bouchon, cerclage, cordelette, montant, pastille, verre_et_liquide
from .garnitures import bougie, champignon, monte, navet, oignon, place, sardine, tranche
from .plats import BOIS_CLAIR, BOIS_SOMBRE, C_gres, CAROTTE, CHAIR, CUIVRE_1, CUIVRE_VERT, NAVET, bruit_doux, de, rondelle, tas, verre_et_liquide_
from .table import cuillere, herbes, linge, miche, planche, recipient, surface, tourne_main

MIEL = ("miel", C.miel, dict(graine=3))
SIROP = ("sirop_brun", C.miel, dict(graine=5, clair=(0.42, 0.095, 0.007), sombre=(0.120, 0.020, 0.002)))
FER = ("fer", M.fer, dict(graine=4, rouille=0.25))
FICELLE = ("ficelle", M.corde, {})


def assiette(o, r, matiere, h=1.7, nom="assiette", section=None, relief=None, z=0.0, epais=0.36):
    s = [(0, 0.35), (0.42 * r, 0.32, "v"), (0.44 * r, 0.0, "v"), (0.56 * r, 0.0, "v"), (0.62 * r, 0.30), (0.88 * r, 0.62 * h), (r, h)]
    v, _, ded = verre_et_liquide_(s, epais)
    m = F.tour(v, section=section or tourne_main(0.006, int(r)), relief=relief).bouge(0, 0, z)
    o.ajoute(nom, m, matiere, vif=60)
    return ded


def coulure(points, r, graine=0, bosse=0.12):
    """Filet de miel ou de sirop posé sur une surface : un cordon aplati, plus gros au bout."""
    c = F.courbe(points, 120)
    m = F.tube(c, lambda t: r * (0.75 + 0.25 * np.sin(t * 9 + graine) + 0.55 * np.exp(-((t - 0.97) / 0.06) ** 2)), aplati=1.0)
    return m


@recette("two_slices", 17.0, az=28, el=38)
def two_slices(o):
    """Les deux tartines : communes. Deux tranches côte à côte, le miel de carillon coule de l'une vers l'autre."""
    monte(o, "t1", tranche(9.6, 8.0, 1.7, 3), place(0.7, -2.6, 1.05, rz=78))
    monte(o, "t2", tranche(9.2, 7.8, 1.6, 8), place(-0.6, 3.1, 2.15, rx=-15, rz=97))
    def nappage(cx, cy, cz, a, b, g, inc):
        def f(p):
            q = (p - np.array([cx, cy, cz])) @ F.rotation("x", inc)
            t = np.arctan2(q[..., 1] / b, q[..., 0] / a)
            k = 1 + 0.10 * np.sin(2 * t + g) + 0.09 * np.sin(3 * t + 2 * g) + 0.06 * np.sin(5 * t + g)
            z = q[..., 2] - 0.05 * np.sin(q[..., 0] * 1.3 + g) * np.cos(q[..., 1] * 1.1)
            return Q.ellipse(np.stack([q[..., 0] / k, q[..., 1] / k, z], -1), (0, 0, 0), (a, b, 0.42))
        return Q.volume(f, (cx - a * 1.3 - 0.3, cy - b * 1.3 - 0.3, cz - 1.1), (cx + a * 1.3 + 0.3, cy + b * 1.3 + 0.3, cz + 1.1), pas=0.07)
    o.ajoute("miel1", nappage(0.7, -2.7, 1.86, 3.0, 2.7, 4, 0), MIEL, vif=80)
    o.ajoute("miel2", nappage(-0.7, 3.0, 2.98, 2.9, 2.6, 9, -15), MIEL, vif=80)
    for k, pts in enumerate((((-0.6, 1.6, 2.55), (-0.2, 0.2, 2.25), (0.2, -0.6, 1.95), (0.5, -1.6, 1.98)), ((2.9, -3.0, 1.95), (4.2, -3.1, 1.80), (4.55, -3.2, 1.1), (4.6, -3.2, 0.35)), ((1.6, -5.0, 1.9), (1.9, -6.2, 1.7), (2.0, -6.6, 0.9), (2.0, -6.65, 0.45)))):
        o.ajoute(f"coulure{k}", coulure(pts, 0.30, k), MIEL, vif=80)
    pile = lambda p: np.minimum(Q.pave(p, (0.7, -2.6, 1.05), (8.4, 9.6, 1.8), 0.5), Q.pave(p, (-0.6, 3.1, 1.6), (8.0, 9.2, 2.2), 0.5))
    linge(o, "two_slices", (19, 17), pile, centre=(0.1, 0.1), angle=97, z=0.05, serre=0.8, froisse=0.5, graine=4, matiere=("torchon", M.toile, dict(clair=(0.52, 0.47, 0.37), graine=6, rayures=((0.030, 0.050, 0.110), 2.1, 0.42))))


@recette("grilled_sardines", 19.0, az=26, el=38)
def grilled_sardines(o):
    """Sardines du quai : communes. Trois sardines grillées sur une tuile encore chaude."""
    def tuile(u, v):
        s = 2 * v - 1
        return np.stack([(u - 0.5) * (15.5 + 0.8 * s), s * 6.6, 2.0 - 2.1 * np.abs(s) ** 2.0 + 0.0 * u], -1)
    n = F.nappe(tuile, 160 if F.fin() else 3, 130 if F.fin() else 7)
    if n.normales()[len(n.v) // 2, 2] < 0:
        n.retourne()
    t = F.epaissit(n, 0.85)
    if F.fin():
        t = Q._arrondi(t, 4)
        t.gonfle(lambda p: 0.10 * fbm(p, 1.6, 4, 3) - 0.13 * lisse(cretes(p, 1.8, 4, 5), 0.55, 0.85))
    t.tourne("z", 90)
    o.ajoute("tuile", t, ("terre_cuite", terre_cuite, dict(graine=4)), vif=50)
    for k, (x, rx, ry, rz, c) in enumerate(((-3.6, -26, 1, 84, 0.10), (0.1, 74, 0, 96, -0.14), (3.8, 34, 0, 88, 0.12))):
        monte(o, f"s{k}", sardine(14.5, c, k, grille=0.85), place(x, 0.2 * k, 2.95 if k == 1 else 2.35, rx=rx, ry=0, rz=rz))
    g = np.random.default_rng(4)
    herbes(o, [(g.uniform(-5, 5), g.uniform(-6, 6), 3.9 - 0.05 * abs(x_)) for x_ in range(16 if F.fin() else 4)], taille=0.55, graine=3)
    if F.fin():
        gr = [F.pave((s := g.uniform(0.10, 0.24), s, s), 0.02).tourne("x", g.uniform(0, 90)).tourne("z", g.uniform(0, 90)).bouge(x := g.uniform(-4.8, 4.8), g.uniform(-6, 6), 3.7 - 0.045 * x * x) for _ in range(60)]
        o.ajoute("sel", F.reunit(gr), ("sel", M.uni, dict(couleur=(0.85, 0.84, 0.80), rug=0.25)), vif=20)


def terre_cuite(g, clair=(0.46, 0.170, 0.075), sombre=(0.19, 0.062, 0.030), graine=0):
    p = g.pos()
    c = M.patine(g, p, clair, sombre, graine, (3.0, 0.8, 0.2), 1.0)
    c = g.mel(c, (0.030, 0.022, 0.020), g.bruit(p, 2.4, 4, 0.6, 0.6, graine + 3).lisse(0.50, 0.72) * 0.75)
    c = g.mel(c, tuple(min(1, x * 1.5 + 0.04) for x in clair), M.usure(g, p, graine, 0.60, 0.2) * 0.6)
    c = g.mel(c, tuple(x * 0.3 for x in sombre), M.crasse(g, p, graine, 0.40, 0.5) * 0.7)
    return dict(couleur=c, rug=0.84, relief=(g.bruit(p, 0.10, 4, 0.7, 0, graine) - 0.5) * 0.035)


@recette("tide_crepes", 19.0, az=30, el=40)
def tide_crepes(o):
    """Crêpes aux deux cuillères : peu communes. Un prénom presque bien écrit au sirop, et toujours deux cuillères."""
    assiette(o, 8.8, ("gres_creme", C_gres, dict(graine=12, email=(0.36, 0.30, 0.215), clair=(0.66, 0.60, 0.48), craquele=0.8, moucheté=0.5)))
    g = np.random.default_rng(2)
    z = 0.95
    for k in range(7):
        r = 6.0 + g.uniform(-0.35, 0.35)
        dx, dy = g.uniform(-0.35, 0.35, 2)
        ph = g.uniform(0, 6)
        def f(u, v, r=r, ph=ph, k=k):
            a = v * TAU
            q = u * r * (1 + 0.03 * np.sin(3 * a + ph) + 0.02 * np.sin(5 * a + 2 * ph))
            return np.stack([q * np.cos(a), q * np.sin(a), 0.10 * np.sin(2 * a + ph) * u ** 3 + 0.10 * np.sin(5 * a + ph) * u ** 6 - 0.28 * u ** 7], -1)
        m = F.nappe(f, 70 if F.fin() else 4, 220 if F.fin() else 14, ferme_v=True)
        if m.normales()[len(m.v) // 2, 2] < 0:
            m.retourne()
        m = F.epaissit(m, 0.24)
        if F.fin():
            m.gonfle(lambda p: 0.035 * fbm(p, 0.7, 4, 5 + k))
        o.ajoute(f"crepe{k}", m.bouge(dx, dy, z), (f"crepe{k % 3}", C.crepe, dict(graine=k % 3, cuit=0.42 if k < 6 else 0.34)), vif=70)
        z += 0.36
    # le prénom au sirop : une écriture d'enfant, le dernier trait manque
    e = np.array([(-3.9, 0.3), (-3.4, 1.7), (-2.9, 0.1), (-2.3, 1.6), (-1.8, -0.1), (-1.2, 0.2), (-1.0, 1.0), (-0.8, 0.0), (-0.2, 0.1), (0.1, 1.0), (0.6, 0.9), (0.5, 0.0), (1.2, 0.0), (1.6, 0.9), (1.1, 1.0), (1.2, 0.0), (2.0, 0.0), (2.4, 1.9), (2.5, 0.0), (3.2, 0.2)])
    c = F.courbe(np.column_stack([-e[:, 1] * 1.35 + 0.8, e[:, 0] * 1.12, np.full(len(e), z - 0.12)]), 300)
    if F.fin():
        c[:, 2] += 0.03 * np.sin(np.arange(300) * 0.3)
    o.ajoute("prenom", F.tube(c, lambda t: 0.25 + 0.06 * np.sin(t * 40) + 0.12 * np.exp(-((t - 1) / 0.02) ** 2)), SIROP, vif=80)
    o.ajoute("coulure", coulure([(3.0, 3.4, z - 0.12), (4.3, 4.1, z - 0.18), (5.1, 4.6, z - 0.7), (5.4, 4.8, 1.3)], 0.30, 2), SIROP, vif=80)
    for k, y in enumerate((0, 1)):
        cuillere(o, (7.7 + 1.5 * k, -5.6 + 4.2 * k, 1.75 + 0.1 * k), (6.4 + 3.4 * k, 8.4 + 1.9 * k, 2.3), ("cuivre_cuillere", M.cuivre, dict(graine=5 + k, oxy=0.15, use=1.0, rug=0.28)), nom=f"cuillere{k}", larg=2.9, creux=0.55, epais=0.15, courbe=0.35, bout=0.4)
    cer = Paroi([(8.55, 1.42), (8.80, 1.72)])
    t = np.linspace(0.1, TAU - 0.12, 260)
    o.ajoute("filet", F.tube(np.stack([8.75 * np.cos(t + 1), 8.75 * np.sin(t + 1), np.full_like(t, 1.70)], 1), 0.17), CUIVRE_1, vif=60)


@recette("clock_biscuit", 16.0, az=8, el=52)
def clock_biscuit(o):
    """Biscuit-horloge : commun. Douze parts, une aiguille de caramel, et la part de midi déjà croquée."""
    R, H = 7.0, 1.5
    def f(p):
        r, a = np.hypot(p[..., 0], p[..., 1]), np.arctan2(p[..., 1], p[..., 0])
        d = Q.inter(r - R * (1 + 0.012 * np.sin(3 * a + 1)), np.abs(p[..., 2] - H / 2) - H / 2, 0.45)
        d = np.minimum(d, 99)
        # croqué à midi : trois coups de dents
        for q, w in (((-7.3, 0.9), 1.35), ((-7.5, -0.7), 1.25), ((-6.4, 0.1), 1.05)):
            d = Q.moins(d, np.hypot(p[..., 0] - q[0], p[..., 1] - q[1]) - w, 0.10)
        return d
    m = Q.volume(f, (-R - 0.4, -R - 0.4, -0.3), (R + 0.4, R + 0.4, H + 0.4), pas=0.085)
    x, y, z = m.v.T
    r, a = np.hypot(x, y), np.arctan2(y, x)
    haut = lisse(m.normales()[:, 2], 0.3, 0.7)
    s = np.abs((a / (TAU / 12)) % 1 - 0.5) * 2  # 1 sur les traits
    trait = np.exp(-((1 - s) * r * TAU / 24 / 0.13) ** 2) * lisse(r, 2.0, 2.4) * lisse(r, 6.6, 6.3)
    rond = np.exp(-((r - 2.05) / 0.16) ** 2) + np.exp(-((r - 5.35) / 0.10) ** 2) * 0.7
    pts = np.zeros(len(x))
    for k in range(12):
        t = TAU * (k + 0.0) / 12
        pts = np.maximum(pts, np.exp(-(np.hypot(x - 6.05 * math.cos(t), y - 6.05 * math.sin(t)) / 0.23) ** 4))
    if F.fin():
        m.gonfle(haut * (-0.20 * trait - 0.14 * rond - 0.22 * pts) + 0.06 * fbm(m.v, 1.3, 4, 3))
    m.att["ouvert"] = np.clip(lisse(np.minimum(np.hypot(x + 7.3, y - 0.9) - 1.35, np.minimum(np.hypot(x + 7.5, y + 0.7) - 1.25, np.hypot(x + 6.4, y - 0.1) - 1.05)), 0.10, 0.0), 0, 1)
    Q.boite(m)
    o.ajoute("biscuit", m.bouge(0, 0, 0.05), ("biscuit_horloge", C.croute, dict(graine=6, z=(-0.5, 3.2), cuit=0.34, farine=0.05, cloques=0.8, pale=(0.76, 0.46, 0.19), dore=(0.60, 0.265, 0.062), brun=(0.27, 0.085, 0.017))), vif=60)
    # l'aiguille de caramel, sur six heures douze
    for k, (ang, l, w) in enumerate(((math.radians(6), 3.7, 0.42), (math.radians(72), 5.0, 0.32))):
        d = np.array([math.cos(ang), math.sin(ang), 0])
        c = F.courbe([-d * 0.8 + [0, 0, H + 0.12], d * 0.4 * l + [0, 0, H + 0.20], d * l + [0, 0, H + 0.10]], 60)
        o.ajoute(f"aiguille{k}", F.tube(c, lambda t, w=w: w * (1.0 - 0.45 * t) * (1 + 0.4 * np.exp(-((t - 0.95) / 0.05) ** 2)), aplati=1.5), ("caramel", M.sirop, dict(clair=(0.72, 0.17, 0.012), sombre=(0.24, 0.036, 0.003), graine=4)), vif=70)
    car = ("caramel", M.sirop, dict(clair=(0.72, 0.17, 0.012), sombre=(0.24, 0.036, 0.003), graine=4))
    for k in range(12):
        t = TAU * k / 12
        if k != 6:
            q = 0.50 if k % 3 == 0 else 0.34
            o.ajoute(f"heure{k}", F.boule((q, q, 0.26), centre=(6.05 * math.cos(t), 6.05 * math.sin(t), H + 0.02)), car, vif=70)
    o.ajoute("moyeu", F.boule((0.62, 0.62, 0.36), centre=(0, 0, H + 0.16)), ("caramel", M.sirop, dict(clair=(0.72, 0.17, 0.012), sombre=(0.24, 0.036, 0.003), graine=4)), vif=70)
    planche(o, (17.5, 15.2, 0.9), z=0.0, coins=7.0, graine=9, trou=False, matiere=BOIS_SOMBRE)
    g = np.random.default_rng(6)
    if F.fin():
        mi = [F.eclat(float(g.uniform(0.08, 0.26)), int(k), 9).bouge(-6.9 + g.normal(0, 0.7), g.normal(0, 1.3), 0.12) for k in range(38)]
        o.ajoute("miettes", F.reunit(mi), ("miette", C.croute, dict(graine=2, z=(-3, 3), cuit=0.12, farine=0)), vif=30)


@recette("six_twelve_box", 19.0, az=30, el=16)
def six_twelve_box(o):
    """Gamelle de six heures douze : peu commune. Trois boîtes empilées, une horloge gravée, une seule heure cochée."""
    etain = ("fer_blanc", M.metal, dict(sombre=(0.115, 0.115, 0.112), moyen=(0.36, 0.35, 0.33), poli=(0.70, 0.68, 0.64), oxyde=None, graine=5, martele=0.0, use=0.9, oxy=0.0, rug=0.38))
    R, h = 5.4, 3.9
    z = 0.0
    for k in range(3):
        pr = [(0, z), (R - 0.5, z, "v"), (R - 0.12, z + 0.25), (R, z + 0.8), (R, z + h - 0.75), (R + 0.24, z + h - 0.55), (R + 0.24, z + h - 0.12), (R - 0.05, z + h, "v"), (0, z + h)]
        def rel(t, s, r, zz, z=z, k=k):
            x = np.stack([r * np.cos(t), r * np.sin(t), zz], -1)
            b = 0.05 * fbm(x, 2.0, 3, 5 + k) - 0.10 * np.exp(-(np.hypot((t - 0.9 - 2 * k) * 5, zz - z - 1.8) / 0.9) ** 2)
            return b
        o.ajoute(f"boite{k}", F.tour(pr, section=lambda a: 1 + 0.004 * np.sin(2 * a + k), relief=rel), etain, vif=45)
        z += h + 0.06
    cou = [(R + 0.30, z - 0.2, "v"), (R + 0.34, z + 0.35), (R - 0.4, z + 0.85), (2.2, z + 1.35), (0.9, z + 1.55), (0.85, z + 1.9), (1.15, z + 2.2), (0.8, z + 2.6), (0, z + 2.65)]
    o.ajoute("couvercle", F.tour([(0, z - 0.2), *cou], relief=lambda t, s, r, zz: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), zz], -1), 1.5, 3, 9)), etain, vif=45)
    # l'arceau de cuivre qui tient la pile, et la bride basse
    c = F.courbe([(0, -5.95, 1.2), (0, -6.05, 6.0), (0, -5.95, 11.6), (0, -4.7, 14.6), (0, -1.6, 16.2), (0, 1.6, 16.2), (0, 4.7, 14.6), (0, 5.95, 11.6), (0, 6.05, 6.0), (0, 5.95, 1.2)], 260)
    o.ajoute("arceau", F.tube(c, lambda t: 0.40, section=lambda a: 1 + 0.14 * np.exp(-(((a + math.pi) % TAU - math.pi) / 0.3) ** 2), aplati=1.5, haut=(1, 0, 0)), CUIVRE_1, vif=50)
    p = Paroi([(R + 0.02, 0.2), (R + 0.02, 12)])
    cerclage(o, p, 1.35, 0.9, 0.34, graine=5, matiere=CUIVRE_1, angle=2.6)
    o.ajoute("poignee", F.tour([(0.62, -2.6), (0.78, -1.2), (0.74, 1.2), (0.62, 2.6)], relief=lambda t, s, r, zz: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), zz * 0.2], -1), 0.4, 3, 2)).tourne("x", 90).bouge(0, 0, 16.25), ("bois_poignee", M.bois, dict(sens="y", graine=3, cerne=0.2)), vif=50)
    # le cadran : douze encoches, une seule cochée de cuivre
    f = 5.95
    q = Paroi([(R + 0.03, 4.0), (R + 0.03, 8.0)])
    a = np.linspace(0, TAU, 200, endpoint=False)
    c = q.point(np.cos(a) * 1.72 / R, 1.95 + np.sin(a) * 1.72, 0.05)
    o.ajoute("cadran", F.tube(c, 0.13, ferme=True), ("laiton", M.bronze, dict(graine=4, oxy=0.2)), vif=60)
    for k in range(12):
        t = TAU * k / 12
        r0, r1 = (0.98, 1.42) if k != 9 else (0.72, 1.48)
        c = q.point(np.linspace(math.cos(t) * r0, math.cos(t) * r1, 8) / R, 1.95 + np.linspace(math.sin(t) * r0, math.sin(t) * r1, 8), 0.05)
        o.ajoute(f"heure{k}", F.tube(c, 0.075 if k != 9 else 0.17), ("laiton", M.bronze, dict(graine=4, oxy=0.2)) if k != 9 else ("coche", M.sirop, dict(clair=(1.0, 0.40, 0.04), sombre=(0.55, 0.12, 0.01), lueur=0.4)), vif=60)


@recette("queue_soup", 24.0, az=30, el=30)
def queue_soup(o):
    """Soupe de la file : peu commune. Une marmite, une louche à très long manche, quatre bols emboîtés : chacun son tour."""
    noir = ("fonte", M.fer, dict(graine=6, rouille=0.15, martele=0.0, rug=0.55))
    ext = [(0, 0.9), (3.6, 1.0), (5.8, 1.9), (7.1, 4.2), (7.2, 6.2), (6.6, 8.0), (6.45, 8.6), (7.0, 9.1)]
    p, ded, sec = recipient(o, ext, 0.5, noir, 7.3, ("soupe", C.bouillon, dict(clair=(0.74, 0.50, 0.20), sombre=(0.34, 0.17, 0.045), graine=5, trouble=0.9, ech=0.5, yeux=0.6)), houle=0.14, graine=9)
    for k in range(3):
        a = k * TAU / 3 + 0.5
        u = np.array([math.cos(a), math.sin(a), 0])
        o.ajoute(f"pied{k}", F.tube(F.courbe([u * 4.0 + [0, 0, 1.9], u * 5.0 + [0, 0, 1.0], u * 5.5 + [0, 0, 0.0]], 40), lambda t: 0.75 - 0.25 * t), noir, vif=60)
    cerclage(o, p, 5.4, 0.8, 0.18, graine=7, matiere=CUIVRE_1, angle=2.8)
    a = np.linspace(math.radians(8), math.radians(172), 160)
    o.ajoute("anse", F.tube(np.stack([-6.9 * np.cos(a) * 0.35 - 2.6 * np.sin(a), 6.75 * np.cos(a), 8.3 + 3.4 * np.sin(a)], 1), 0.33), noir, vif=60)
    g = np.random.default_rng(3)
    tas(o, "oignons", 5, lambda q: F.tour([(0.62, -0.16), (0.88, -0.16, "v"), (0.92, 0), (0.88, 0.16, "v"), (0.62, 0.16, "v"), (0.60, 0), (0.62, -0.16)]), ("oignon_cuit", C.beurre, dict(clair=(0.92, 0.80, 0.52), sombre=(0.70, 0.46, 0.20))), 4.4, 7.4, 5, 2.0)
    tas(o, "navets", 5, de((1.3, 1.2, 1.1), 4), NAVET, 4.6, 7.35, 15, 1.9)
    for k, (x, y) in enumerate(((2.6, 1.0), (-0.6, -2.4), (1.2, 3.4))):
        monte(o, f"champi{k}", champignon(1.25, 1.5, k, penche=0), place(x, y, 6.75, rx=20 * k, rz=60 * k))
    cuillere(o, (0.6, -1.0, 6.4), (-9.0, 6.5, 24.0), BOIS_CLAIR, larg=3.4, creux=1.0, haut=(0.9, 0.1, 0.4), courbe=0.3, nom="louche")
    # quatre bols emboîtés
    gr = ("gres_bol2", C_gres, dict(graine=14, email=(0.12, 0.075, 0.045), clair=(0.36, 0.25, 0.155), limite=None))
    for k in range(4):
        e = [(0, 0.4), (1.5, 0.35, "v"), (1.6, 0.0, "v"), (2.1, 0.0, "v"), (2.4, 0.5), (3.5, 1.6), (3.9, 3.0)]
        v, _, _ = verre_et_liquide_(e, 0.28)
        o.ajoute(f"bol{k}", F.tour(v, section=tourne_main(0.012, k)).tourne("x", (-2, 3, -3, 5)[k]).tourne("y", (2, -3, 1, 4)[k]).bouge(4.4, 9.6, 0.02 + 1.12 * k), gr, vif=60)


@recette("ash_loaf", 17.0, az=26, el=32)
def ash_loaf(o):
    """Pain sous la cendre : commun. Une boule noire fendue en croix, la mie dorée fume encore."""
    R = 6.4
    seg = [((-5.0, 0.2), (5.2, -0.1), 1.15), ((0.1, -4.8), (-0.1, 4.9), 1.0)]
    miche(o, (13.4, 13.0, 9.6), seg, 1.0, z=0.4, graine=12, levee=0.85, fosse=1.0, relief=0.16, matiere=("croute_cendre", croute_cendre, dict(graine=5)))
    g = np.random.default_rng(5)
    cendre = F.tour([(0, -0.2), (8.2, -0.2, "v"), (7.9, 0.1), (6.4, 0.55), (3, 0.6), (0, 0.6)], section=lambda a: 1 + 0.07 * np.sin(2 * a + 1) + 0.05 * np.sin(5 * a) + 0.03 * np.sin(9 * a), relief=lambda t, s, r, z: 0.22 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.5, 5, 3) * (z > 0))
    o.ajoute("cendre", cendre, ("cendre_grise", C.poudre, dict(clair=(0.46, 0.44, 0.42), sombre=(0.17, 0.16, 0.155), graine=2, grain=0.12)), vif=60)
    from .potions import braise_mat
    for k in range(9 if F.fin() else 5):
        a = g.uniform(-1.9, 2.6)
        r = g.uniform(6.2, 7.4)
        o.ajoute(f"charbon{k}", F.eclat(g.uniform(0.5, 0.95), k, 16, (1.2, 0.8, 0.7)).tourne("z", g.uniform(0, 360)).bouge(r * math.cos(a), r * math.sin(a), 0.65), ("braise_foyer", braise_mat, dict(graine=k % 3, force=2.6)), vif=30)


def croute_cendre(g, graine=0):
    s = C.croute(g, cuit=0.62, farine=0.42, graine=graine, z=(0.4, 9.6), dore=(0.20, 0.080, 0.026), brun=(0.055, 0.026, 0.014), noir=(0.012, 0.009, 0.008), pale=(0.95, 0.60, 0.215), ton=(0.52, 0.50, 0.48), cloques=0.7)
    o = g.att("ouvert")
    s["lueur"], s["force"] = (1.0, 0.42, 0.08), o * 0.07
    return s


@recette("forge_skewers", 22.0, az=30, el=34)
def forge_skewers(o):
    """Brochettes de forge : peu communes. Trois brochettes posées sur un fer encore rouge."""
    from .potions import braise_mat
    # le gril : un cadre de fer, cinq barreaux rouges au milieu
    for s in (-1, 1):
        o.ajoute(f"rail{s}", F.pave((1.0, 17.5, 0.9), 0.15, relief=bruit_doux(0.05, 1.0, 3)).bouge(s * 6.0, 0, 1.6), ("fer_gril", M.fer, dict(graine=4, rouille=0.2)), vif=40)
        for y in (-7.2, 7.2):
            o.ajoute(f"patte{s}{y}", F.pave((0.8, 0.8, 1.9), 0.12).bouge(s * 6.0, y, 0.6), ("fer_gril", M.fer, dict(graine=4, rouille=0.2)), vif=40)
    for k in range(8):
        o.ajoute(f"barreau{k}", F.tube(np.array([(-6.3, -7.0 + 2 * k, 2.0), (0, -7.0 + 2 * k, 1.95), (6.3, -7.0 + 2 * k, 2.0)]), 0.30), ("fer_rouge", fer_rouge, dict(graine=2)), vif=60)
    cu = CUIVRE_1
    for i, x in enumerate((-3.3, 0.0, 3.3)):
        y0 = -0.4 + 0.5 * i
        c = F.courbe([(x, y0 - 10.4, 3.35), (x + 0.1, y0, 3.30), (x, y0 + 9.4, 3.4)], 60)
        o.ajoute(f"broche{i}", F.tube(c, lambda t: 0.17 * (1 - 0.9 * lisse(t, 0.94, 1.0))), ("fer_broche", M.fer, dict(graine=5, rouille=0.1)), vif=60)
        a = np.linspace(0, TAU * 0.92, 60)
        o.ajoute(f"boucle{i}", F.tube(np.stack([x + 0.62 * np.sin(a), y0 - 11.0 + 0.62 * np.cos(a), np.full_like(a, 3.35)], 1), 0.16), cu, vif=60)
        y = y0 - 7.6
        g = np.random.default_rng(20 + i)
        for k in range(7):
            j = (k + i) % 3
            if j == 0:
                m = de((2.7, 2.1, 2.3), 5, 0.16)(g).tourne("y", g.uniform(-25, 25)).bouge(x, y, 3.35)
                o.ajoute(f"m{i}{k}", m, ("poisson_grille", C.viande, dict(clair=(0.62, 0.215, 0.050), sombre=(0.225, 0.055, 0.012), graine=3, jus=0.9, grille=1.25, fil=(1, 1, 0.2))), vif=50)
                y += 2.35
            elif j == 1:
                for d in range(3):
                    e = F.tour([(0.15, -0.14), (1.42 - 0.14 * d, -0.12, "v"), (1.50 - 0.14 * d, 0.0), (1.42 - 0.14 * d, 0.14, "v"), (0.15, 0.10), (0.15, -0.14)], section=lambda a_: 1 + 0.06 * np.sin(2 * a_ + d), relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.6, 3, d))
                    e.v[:, 2] += 0.12 * (np.hypot(e.v[:, 0], e.v[:, 1]) / 1.4) ** 2
                    o.ajoute(f"m{i}{k}{d}", e.tourne("x", -90 + g.uniform(-9, 9)).bouge(x, y - 0.65 + 0.40 * d, 3.35), ("oignon_grille", C.legume, dict(clair=(0.62, 0.22, 0.24), sombre=(0.27, 0.040, 0.085), graine=d, roti=0.55, luisant=0.8)), vif=60)
                y += 1.75
            else:
                monte(o, f"m{i}{k}", champignon(1.55, 1.3, k, penche=0, clair=(0.42, 0.165, 0.050), sombre=(0.150, 0.050, 0.018)), place(x + 0.0, y + 0.6, 3.35, rx=80, rz=g.uniform(-12, 12)))
                y += 2.1
    g = np.random.default_rng(9)
    br = [F.eclat(g.uniform(0.5, 1.0), 40 + k, 14, (1.2, 0.9, 0.7)).bouge(g.uniform(-4.6, 4.6), g.uniform(-6.6, 6.6), 0.35) for k in range(34 if F.fin() else 12)]
    o.ajoute("braises", F.reunit(br), ("braise_foyer", braise_mat, dict(graine=1, force=2.6)), vif=30)


def fer_rouge(g, graine=0):
    s = M.fer(g, graine, 0.0, 0.2)
    p = g.pos()
    m = p.x.abs().lisse(5.4, 1.5) * g.bruit(p, 1.6, 3, 0.5, 0, graine).lisse(0.25, 0.65)
    s["lueur"], s["force"] = g.mel((0.65, 0.030, 0.003), (1.0, 0.24, 0.022), m.lisse(0.4, 1.0)), m * 2.4
    return s


@recette("one_hand_pasty", 18.0, az=28, el=34)
def one_hand_pasty(o):
    """Chausson d'une main : commun. Sa poignée de pâte tressée laisse l'autre main libre."""
    def f(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        r = np.hypot(x * 1.0, y / 1.45)
        dedans = np.maximum(r - 5.3, -x - 0.35)
        h = 2.9 * np.clip(1 - (np.clip(r / 5.3, 0, 1)) ** 2.4, 0, 1) ** 0.7 * lisse(x, -0.4, 1.4) ** 0.5
        d = np.maximum(dedans * 0.8, z - 0.55 - h)
        return Q.inter(d, -z, 0.3)
    m = Q.volume(f, (-0.9, -8.2, -0.2), (5.8, 8.2, 4.2), pas=0.10)
    x, y, z = m.v.T
    haut = lisse(m.normales()[:, 2], 0.2, 0.6)
    a = np.arctan2(y / 1.45, x)
    r = np.hypot(x, y / 1.45)
    if F.fin():
        pince = np.exp(-((r - 4.85) / 0.42) ** 2) * (0.5 + 0.5 * np.cos(a * 30))
        fente = np.maximum.reduce([np.exp(-(((y - 1.9 * k) * 0.95 + (x - 2.4) * 0.35) / 0.15) ** 2) * lisse(np.abs(x - 2.4), 1.0, 0.7) for k in (-1, 0, 1)])
        m.gonfle(haut * (-0.32 * pince - 0.40 * fente) + 0.05 * fbm(m.v, 1.3, 4, 5))
        m.att["ouvert"] = fente * haut * 0.8
    Q.boite(m)
    dor = ("croute_chausson", C.croute, dict(graine=8, z=(0, 4.4), cuit=0.40, farine=0.10, lustre=0.7, cloques=0.6))
    o.ajoute("chausson", m, dor, vif=60)
    # la poignée : trois boudins tressés
    t = np.linspace(0, 1, 260)
    axe = F.courbe([(-0.3, -5.4, 0.9), (-3.0, -4.4, 1.6), (-4.4, 0, 2.0), (-3.0, 4.4, 1.6), (-0.3, 5.4, 0.9)], 260)
    T_, N_, B_ = F.reperes(axe)
    for k in range(3):
        ph = TAU * (k / 3 + t * 3.6)
        c = axe + (0.62 * np.sin(ph))[:, None] * B_ + (0.34 * np.sin(2 * ph))[:, None] * N_
        b = F.tube(c, lambda s: 0.62 * (0.82 + 0.18 * np.sin(np.pi * s)))
        if F.fin():
            b.gonfle(lambda p: 0.05 * fbm(p, 0.9, 4, k))
        o.ajoute(f"tresse{k}", b, dor, vif=70)
    pile = lambda p: np.minimum(f(p), 9)
    linge(o, "one_hand_pasty", (15.0, 18.5), lambda p: Q.pave(p, (0.6, 0, 1.3), (10.5, 14.5, 2.3), 1.0), centre=(0.4, 0), angle=4, z=0.06, serre=0.8, froisse=0.6, graine=8, matiere=("papier_marche", M.papier, dict(clair=(0.62, 0.48, 0.30), sombre=(0.34, 0.23, 0.115), graine=5, vieux=0.4)))


@recette("eleven_knot_cheese", 19.0, az=22, el=30)
def eleven_knot_cheese(o):
    """Fromage aux onze nœuds : peu commun. Une corde à onze nœuds tient la meule ; un quartier est ouvert."""
    R, H = 7.2, 6.0
    a0, a1 = math.radians(-8), math.radians(48)

    def meule(p):
        r = np.hypot(p[..., 0], p[..., 1])
        return Q.inter(r - R - 0.35 * np.sin(np.clip(p[..., 2] / H, 0, 1) * math.pi), np.abs(p[..., 2] - H / 2) - H / 2, 0.9)

    def part(p):
        d0 = p[..., 0] * math.sin(a0) - p[..., 1] * math.cos(a0)
        d1 = -p[..., 0] * math.sin(a1) + p[..., 1] * math.cos(a1)
        return np.maximum(d0, d1)
    pa = Q.volume(lambda p: np.maximum(meule(p) + 0.32, -part(p)), (-8, -8, -0.1), (8, 8, H + 0.1), pas=0.11)
    if F.fin():
        c1, _, k_ = cellules(pa.v + 0.3 * fbm(pa.v, 1.5, 2, 3)[:, None], 1.7, 4)
        t = lisse(c1, 0.36, 0.20) * (k_ > 0.45) * lisse(part(pa.v), 0.12, 0.0)
        pa.gonfle(-0.42 * t + 0.03 * fbm(pa.v, 0.6, 4, 2))
    o.ajoute("pate", pa, ("pate_fromage", C.fromage, dict(graine=4, clair=(0.84, 0.50, 0.125), sombre=(0.56, 0.255, 0.045))), vif=45)
    cr = Q.volume(lambda p: np.maximum(np.maximum(meule(p), -(meule(p) + 0.36)), -part(p)), (-8, -8, -0.3), (8, 8, H + 0.3), pas=0.11, relief=lambda p: 0.05 * fbm(p, 1.6, 4, 5) - 0.09 * lisse(cretes(p, 1.4, 4, 6), 0.55, 0.85))
    o.ajoute("croute", cr, ("croute_fromage", croute_fromage, dict(graine=3)), vif=50)
    # le quartier sorti, posé devant
    q = Q.volume(lambda p: np.maximum(meule(p), part(p) + 0.1), (-0.5, -2.0, -0.1), (8, 8, H + 0.1), pas=0.10)
    if F.fin():
        q.gonfle(lambda p: 0.03 * fbm(p, 0.6, 4, 7))
    # corde : onze nœuds
    co = ("corde_onze", M.corde, dict(graine=3))
    t = np.linspace(a1 + 0.10, TAU + a0 - 0.10, 300)
    n = 0
    for z in (1.55, 4.45):
        c = np.stack([(R + 0.60) * np.cos(t), (R + 0.60) * np.sin(t), z + 0.10 * np.sin(5 * t)], 1)
        o.ajoute(f"corde{z}", F.corde(c, 0.30, poils=0.06, graine=int(z)), co)
        for k in range(6 if z < 2 else 5):
            a = t[0] + (k + 0.5) / (6 if z < 2 else 5) * (t[-1] - t[0])
            noeud(o, np.array([(R + 0.78) * math.cos(a), (R + 0.78) * math.sin(a), z + 0.10 * math.sin(5 * a)]), a, 0.30, co, f"noeud{n}")
            n += 1
    planche(o, (17.5, 17.0, 1.1), z=-0.02, coins=7.8, graine=6, trou=False, matiere=BOIS_SOMBRE)
    p = Paroi([(R + 0.2, 0.2), (R + 0.36, 3.0), (R + 0.2, 5.8)])
    b0, b1 = a1 + 0.05, TAU + a0 - 0.05
    def bande(u_, v_):
        w = u_ * 2 - 1
        return p.point(b0 + v_ * (b1 - b0), 2.8 + w * 0.42, 0.06 + (0.35 + 0.65 * np.sqrt(np.clip(1 - np.abs(w) ** 3.5, 0, 1))) * 0.14)
    m = F.nappe(bande, 22 if F.fin() else 3, 420 if F.fin() else 20)
    if ((m.normales()[:, :2] * m.v[:, :2]).sum(1)).mean() < 0:
        m.retourne()
    o.ajoute("cerclage", m, CUIVRE_1, vif=50)


def noeud(o, c, angle, r, matiere, nom):
    """Nœud simple sur une corde qui tourne autour de Z."""
    t = np.linspace(0, TAU, 120, endpoint=False)
    l = np.stack([0.55 * np.sin(2 * t) + 0.35 * np.cos(t), 1.45 * np.cos(t) * (1 - 0.35 * np.cos(2 * t)) * 0.75, 1.25 * np.sin(t) + 0.35 * np.sin(3 * t)], 1) * r * 1.05
    m = F.corde(l @ F.rotation("z", math.degrees(angle)).T + c, r * 0.86, ferme=True, poils=0.05) if F.fin() else F.boule((1.15 * r, 1.7 * r, 1.6 * r)).tourne("z", math.degrees(angle)).bouge(*c)
    o.ajoute(nom, m, matiere)


def croute_fromage(g, graine=0):
    p = g.pos()
    c = M.patine(g, p, (0.47, 0.235, 0.072), (0.19, 0.080, 0.026), graine, (2.6, 0.8, 0.2), 1.1)
    f = g.bruit(p, 1.3, 5, 0.65, 0.5, graine + 3).lisse(0.50, 0.70)
    c = g.mel(c, (0.62, 0.53, 0.40), f * 0.42)
    c = g.mel(c, (0.17, 0.20, 0.13), g.bruit(p, 0.8, 5, 0.65, 0.4, graine + 6).lisse(0.60, 0.72) * 0.6)
    c = g.mel(c, (0.075, 0.036, 0.016), M.crasse(g, p, graine, 0.42, 0.5) * 0.75)
    return dict(couleur=c, rug=0.82, relief=(g.bruit(p, 0.14, 4, 0.7, 0, graine) - 0.5) * 0.05, sss=0.10, sss_rayon=0.1)


@recette("two_handle_cake", 25.0, az=20, el=27)
def two_handle_cake(o):
    """Gâteau à deux poignées : rare. Il faut être deux pour le poser, et la bougie est déjà allumée."""
    v, _, _ = verre_et_liquide_([(0, 0.6), (6.0, 0.55, "v"), (6.2, 0.0, "v"), (7.3, 0.0, "v"), (7.7, 0.5), (9.4, 1.0), (9.9, 1.5)], 0.40)
    cu = ("cuivre_plat", M.cuivre, dict(graine=12, oxy=0.75, martele=0.8, use=0.9))
    o.ajoute("plateau", F.tour(v, relief=lambda t, s, r, z: 0.07 * np.cos(t * 28) * lisse(r, 8.8, 9.7)), cu, vif=50)
    for s in (-1, 1):
        c = F.courbe([(2.4, s * 9.3, 1.25), (2.6, s * 11.6, 2.6), (0.9, s * 12.9, 3.7), (-0.9, s * 12.9, 3.7), (-2.6, s * 11.6, 2.6), (-2.4, s * 9.3, 1.25)], 100)
        o.ajoute(f"poignee{s}", F.tube(c, lambda t: 0.50 + 0.20 * np.abs(2 * t - 1) ** 4), cu, vif=60)
        o.ajoute(f"manchon{s}", F.corde(F.courbe([(1.5, s * 12.62, 3.45), (0, s * 13.0, 3.75), (-1.5, s * 12.62, 3.45)], 60), 0.62, brins=4, poils=0.04), ("corde_indigo", M.corde, dict(clair=(0.080, 0.105, 0.190), sombre=(0.022, 0.028, 0.060))))
    gen = lambda k: ("genoise", C.mie, dict(clair=(0.80, 0.46, 0.17), sombre=(0.42, 0.18, 0.045), graine=k, trous=0.22))
    creme = ("creme", C.beurre, dict(clair=(0.95, 0.86, 0.68), sombre=(0.84, 0.66, 0.42), graine=3))
    z = 0.95
    for k, R in enumerate((7.4, 6.9, 6.4)):
        o.ajoute(f"genoise{k}", F.tour([(0, z), (R - 0.15, z, "v"), (R, z + 0.2), (R + 0.03, z + 1.3), (R - 0.15, z + 1.9, "v"), (0, z + 1.9)], relief=lambda t, s, r, h, k=k: 0.09 * fbm(np.stack([r * np.cos(t), r * np.sin(t), h], -1), 0.7, 4, k)), gen(k), vif=60)
        z += 1.75
        R2 = R + 0.10 if k < 2 else R + 0.25
        o.ajoute(f"creme{k}", F.tour([(0, z), (R2 - 0.3, z - 0.05, "v"), (R2 + 0.12, z + 0.25), (R2 - 0.1, z + 0.72), (R2 - 0.8, z + 0.85), (0, z + 0.80)], section=lambda a, k=k: 1 + 0.012 * np.sin(7 * a + k) + 0.010 * np.sin(11 * a), relief=lambda t, s, r, h, k=k: 0.10 * bosses(np.stack([r * np.cos(t), r * np.sin(t), h], -1), 1.6, 3, k)), creme, vif=80)
        z += 0.72
    # glaçage au miel qui coule, en huit parts
    R = 6.55
    zt = z
    ang = np.arange(8) * TAU / 8 + 0.2
    def nap(u, v):
        a = v * TAU
        L = R + 0.55 + 1.6 * np.exp(-(((np.abs((a[..., None] - ang + math.pi) % TAU - math.pi)) / 0.17) ** 2.4)).max(-1) + 0.35 * np.sin(3 * a + 1)
        l = u * L
        r = np.minimum(l, R) + 0.30 * (1 - np.exp(-np.maximum(0, l - R)))
        h = zt + 0.10 - np.maximum(0, l - R)
        e = 0.17 * np.sqrt(np.clip((L - l) / 0.35, 0, 1)) + 0.10 * np.exp(-((L - l - 0.3) / 0.25) ** 2) * (L > R + 0.9)
        return np.stack([(r + e * (l > R)) * np.cos(a), (r + e * (l > R)) * np.sin(a), h + e * (l <= R)], -1)
    m = F.nappe(nap, 150 if F.fin() else 7, 360 if F.fin() else 24, ferme_v=True)
    if m.normales()[:200, 2].sum() < 0:
        m.retourne()
    o.ajoute("glacage", m, MIEL, vif=80)
    g = np.random.default_rng(3)
    for k in range(8):
        a = ang[k] + TAU / 16
        o.ajoute(f"baie{k}", F.boule(0.78, relief=bruit_doux(0.03, 0.5, k)).bouge(4.9 * math.cos(a), 4.9 * math.sin(a), zt + 0.75), ("baie_ambre", baie_mat, dict(graine=k)), vif=80)
        o.ajoute(f"choux{k}", F.tour([(0, 0), (0.75, 0.0), (0.86, 0.3), (0.55, 0.7), (0.15, 1.1), (0, 1.2)], section=lambda t: 1 + 0.13 * np.cos(5 * t)).bouge(4.9 * math.cos(ang[k]), 4.9 * math.sin(ang[k]), zt + 0.05), creme, vif=70)
    monte(o, "bougie", bougie(0.95, 4.2, 2, force=6.0), place(0, 0, zt + 0.05))


def baie_mat(g, graine=0, clair=(0.95, 0.30, 0.018), sombre=(0.42, 0.060, 0.004)):
    """Baie d'ambre : translucide, un pépin lumineux au cœur."""
    p = g.pos()
    r = g.rasant()
    v = g.bruit(p, 0.7, 3, 0.5, 0.3, graine)
    c = g.mel(sombre, clair, (v * 0.6 + r * 0.7 - 0.1).lisse(0.15, 0.85))
    return dict(couleur=c, rug=0.12, sss=0.55, sss_rayon=0.16, sss_teinte=(1.0, 0.40, 0.08), vernis=1.0, vernis_rug=0.04, lueur=g.mel((1.0, 0.22, 0.01), (1.0, 0.50, 0.08), r.lisse(0.6, 0.0)), force=r.lisse(0.45, 0.0) * 0.30, relief=(v - 0.5) * 0.02)


@recette("kelp_cake", 14.0, az=30, el=30)
def kelp_cake(o):
    """Gâteau d'algue : commun. Une part verte et brillante, une cuillère, une ombrelle de papier. C'est salé."""
    planche(o, (13.5, 12.0, 0.8), z=0.0, coins=5.6, graine=12, trou=False, matiere=BOIS_CLAIR)
    a = math.radians(26)
    def part(p):
        x, y, z = p[..., 0] + 4.8, p[..., 1], p[..., 2]
        d = np.maximum(-x * math.sin(a) + y * math.cos(a), -x * math.sin(a) - y * math.cos(a))
        d = Q.inter(d, np.hypot(x, y) - 9.6, 0.4)
        return Q.inter(d, np.abs(z - 2.1) - 2.0, 0.28)
    m = Q.volume(part, (-5.2, -4.8, -0.1), (5.4, 4.8, 4.5), pas=0.085)
    if F.fin():
        z = m.v[:, 2]
        cou = np.exp(-((z - 1.45) / 0.07) ** 2) + np.exp(-((z - 2.75) / 0.07) ** 2)
        m.gonfle(0.05 * fbm(m.v, 0.8, 4, 3) - 0.08 * cou)
    o.ajoute("part", m, ("gateau_algue", algue_gateau, dict(graine=2)), vif=50)
    dessus = Q.volume(lambda p: Q.inter(part(p) - 0.10, 3.95 - p[..., 2], 0.05) + 0.10 * fbm(p * (1, 1, 0.3), 1.4, 3, 6), (-5.4, -5.0, 3.6), (5.6, 5.0, 4.7), pas=0.085)
    o.ajoute("glacage", dessus, ("glacage_algue", M.sirop, dict(clair=(0.155, 0.33, 0.055), sombre=(0.022, 0.090, 0.014), graine=4)), vif=80)
    # l'ombrelle de papier
    s0, s1 = np.array([1.6, 0.6, 4.0]), np.array([0.6, 2.6, 8.9])
    d = (s1 - s0) / np.linalg.norm(s1 - s0)
    o.ajoute("pique", F.tube(np.array([s0 - d * 0.8, (s0 + s1) / 2, s1 + d * 0.35]), 0.075), ("bois_pique", M.bois, dict(clair=(0.46, 0.30, 0.15), sombre=(0.22, 0.125, 0.055))), vif=60)
    def omb(u, v):
        t = v * TAU
        pli = np.abs(((v * 12) % 1) - 0.5) * 2
        r = u * 2.7 * (1 - 0.05 * (1 - pli))
        return np.stack([r * np.cos(t), r * np.sin(t), 0.95 * (1 - u ** 1.5) + 0.10 * u * pli], -1)
    b = F.nappe(omb, 40 if F.fin() else 3, 288 if F.fin() else 12, ferme_v=True)
    if b.normales()[:, 2].sum() < 0:
        b.retourne()
    o.ajoute("ombrelle", F.epaissit(b, 0.035).matrice(F.vers(d), s1 - d * 0.7), ("papier_ombrelle", papier_ombrelle, {}), vif=60)
    cuillere(o, (3.3, -5.1, 0.35), (-6.0, -6.2, 0.75), ("bois_clair", M.bois, dict(clair=(0.30, 0.175, 0.080), sombre=(0.105, 0.054, 0.024), graine=6, sens="x", cerne=0.30, huile=0.4)), larg=2.1, creux=0.4, epais=0.2, courbe=0.3)
    g = np.random.default_rng(2)
    if F.fin():
        o.ajoute("sel", F.reunit([F.pave((q := g.uniform(0.10, 0.22), q, q), 0.02).tourne("x", g.uniform(0, 90)).bouge(g.uniform(-2.4, 4.0), g.uniform(-1.8, 1.8), 4.40) for _ in range(46)]), ("sel", M.uni, dict(couleur=(0.85, 0.84, 0.80), rug=0.25)), vif=20)


def algue_gateau(g, graine=0):
    p = g.pos()
    c = M.patine(g, p, (0.235, 0.330, 0.085), (0.070, 0.150, 0.034), graine, (1.8, 0.5, 0.12), 1.0)
    t = (((p.z - 1.45).abs()).lisse(0.10, 0.03) + ((p.z - 2.75).abs()).lisse(0.10, 0.03)).min(1.0)
    c = g.mel(c, (0.86, 0.80, 0.62), t)
    a = g.cellules(p + g.bruit3(p, 0.8, 2, graine) * 0.3, 0.20).lisse(0.05, 0.30)
    c = g.mel(tuple(x for x in (0.045, 0.110, 0.022)), c, a * 0.6 + 0.4)
    f = g.bruit(p * (1, 1, 6), 0.5, 3, 0.6, 0.3, graine + 5).lisse(0.62, 0.68)
    c = g.mel(c, (0.018, 0.055, 0.020), f * 0.8)
    return dict(couleur=c, rug=0.62, relief=a * 0.03, sss=0.3, sss_rayon=0.15, sss_teinte=(0.6, 1.0, 0.3))


def papier_ombrelle(g):
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    c = g.mel((0.72, 0.20, 0.085), (0.90, 0.78, 0.55), ((v * 6.0).frac() - 0.5).abs().lisse(0.24, 0.26))
    c = g.mel(c, (0.13, 0.045, 0.028), (u - 0.90).abs().lisse(0.035, 0.02))
    return dict(couleur=c, rug=0.8, sss=0.4, sss_rayon=0.1)


@recette("lamp_broth", 15.5, az=28, el=36, carte=0.1)
def lamp_broth(o):
    """Bouillon de lampes : rare. Un bol taillé dans une coquille, de petites lampes flottent dans le bouillon."""
    def coquille(u, v):
        a = v * TAU
        r = 6.7 * (0.16 + 0.84 * u ** 0.62) * (1 + 0.030 * np.cos(a * 18) * u ** 2 + 0.05 * np.cos(a) + 0.03 * np.sin(2 * a))
        z = 0.55 + 5.6 * u ** 1.75 + 0.16 * np.cos(a * 18) * u ** 5
        return np.stack([r * np.cos(a), r * np.sin(a), z], -1)
    m = F.nappe(coquille, 120 if F.fin() else 8, 480 if F.fin() else 26, ferme_v=True)
    if (m.normales()[:, :2] * m.v[:, :2]).sum() < 0:
        m.retourne()
    n = len(m.v)
    b = F.epaissit(m, 0.36)
    b.att["dedans"] = np.concatenate([np.zeros(n), np.ones(n)])
    if F.fin():
        b.gonfle(lambda p: 0.03 * fbm(p, 1.2, 3, 4))
    fond = F.tour([(0, 0.40), (1.5, 0.45), (1.6, 0.9), (0, 0.85)])
    o.ajoute("fond", fond, ("nacre", nacre, {}), vif=70)
    o.ajoute("coquille", b, ("nacre", nacre, {}), vif=70)
    ped = F.tour([(1.7, 0.0), (3.1, 0.0, "v"), (3.2, 0.3), (2.3, 0.75), (1.9, 1.2), (1.6, 1.1)])
    o.ajoute("pied", ped, CUIVRE_VERT, vif=50)
    t = np.linspace(0, TAU, 480, endpoint=False)
    r = coquille(np.full_like(t, 1.0), t / TAU)
    anneau(o, r + [0, 0, 0.05], 0.36, 0.52, CUIVRE_VERT, "bord", graine=3)
    rr = lambda a: np.linalg.norm(coquille(np.full_like(a, 0.80), a / TAU)[..., :2], axis=-1) / 5.6
    s = F.tour([(5.55, 4.32), (5.3, 4.22), (3.0, 4.20), (0, 4.20)], section=rr)
    o.ajoute("bouillon", s, ("bouillon_lampes", C.bouillon, dict(clair=(0.16, 0.46, 0.34), sombre=(0.018, 0.105, 0.085), graine=5, yeux=0.7)), vif=80)
    g = np.random.default_rng(12)
    lum = ("lampe_petale", petale_lampe, {})
    for k, (x, y, s_) in enumerate(((1.6, -2.4, 1.15), (-1.2, 1.2, 1.3), (2.6, 2.1, 1.0), (-2.2, -2.2, 0.9))):
        for i in range(5):
            f = petale(1.25 * s_, 0.95 * s_).tourne("x", 38).bouge(0, 0.18 * s_, 0).tourne("z", 72 * i + 20 * k).bouge(x, y, 4.28)
            o.ajoute(f"petale{k}{i}", f, lum, vif=80, flotte=True)
        o.ajoute(f"coeur{k}", F.boule(0.24 * s_, centre=(x, y, 4.62)), ("coeur_lampe", M.lumiere, dict(couleur=(1.0, 0.62, 0.12), coeur=(1.0, 0.86, 0.45), force=4.0)), flotte=True)
    for k, (a, r0) in enumerate(((2.3, 3.9), (5.4, 3.6), (0.5, 4.3))):
        c = F.courbe([(r0 * math.cos(a + d) , r0 * math.sin(a + d), 4.30 + 0.05 * math.sin(d * 9)) for d in np.linspace(-0.55, 0.55, 9)], 80)
        o.ajoute(f"algue{k}", F.tube(c, lambda t: 0.34 * np.sin(np.pi * np.clip(t, 0.03, 0.97)) ** 0.5, aplati=0.18, vrille=0.4), ("algue", C.legume, dict(clair=(0.10, 0.22, 0.055), sombre=(0.025, 0.075, 0.020), luisant=1.0)), vif=70)


def petale(long, larg, creux=0.35):
    def f(u, v):
        s = 2 * v - 1
        w = larg / 2 * np.sin(np.pi * np.clip(u, 0.02, 0.985) ** 0.85) ** 0.65
        return np.stack([s * w, u * long, creux * larg * s ** 2 * w / (larg / 2) + 0.12 * long * u ** 2], -1)
    return F.epaissit(F.nappe(f, 40 if F.fin() else 4, 24 if F.fin() else 3), 0.035)


def petale_lampe(g, couleur=(0.95, 0.52, 0.10), bord=(1.0, 0.80, 0.42), force=0.85):
    """Pétale de fleur-lampe : la lumière vient de la base et suit les veines."""
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    ve = ((v - 0.5) * (1.4 - u) * 26.0).sin().abs().lisse(0.25, 0.0)
    c = g.mel(couleur, bord, u)
    l = u.lisse(1.0, 0.05) * 0.75 + 0.25
    return dict(couleur=c, rug=0.5, sss=0.6, sss_rayon=0.15, sss_teinte=(1.0, 0.6, 0.25), lueur=g.mel((1.0, 0.40, 0.045), (1.0, 0.74, 0.30), ve * 0.7 + u.lisse(0.5, 0.0) * 0.3), force=(l + ve * 0.5) * force, relief=ve * 0.012)


def nacre(g, dehors=(0.20, 0.16, 0.13)):
    p = g.pos()
    d = g.att("dedans")
    s = ((p.z * 5.0 + g.bruit(p, 0.8, 3, 0.5, 0, 2) * 3.0)).sin() * 0.5 + 0.5
    ext = g.mel(dehors, (0.52, 0.44, 0.36), (s * 0.5 + g.bruit(p, 1.0, 4, 0.6, 0.3, 3) * 0.6).borne(0.2, 0.9))
    ext = g.mel(ext, (0.055, 0.040, 0.030), M.crasse(g, p, 2, 0.45, 0.5) * 0.8)
    inte = g.mel((0.60, 0.66, 0.66), (0.80, 0.70, 0.72), g.bruit(p, 1.8, 3, 0.5, 0.8, 5).lisse(0.35, 0.65))
    return dict(couleur=g.mel(ext, inte, d), rug=g.mel(0.55, 0.16, d), relief=s * 0.03 * (1.0 - d), vernis=g.mel(0.2, 0.9, d), vernis_rug=0.08, film=d * 430.0, metal=d * 0.25, sss=0.2, sss_rayon=0.15)


@recette("extra_plate", 21.0, az=26, el=38)
def extra_plate(o):
    """L'assiette de plus : rare. Une assiette parfaite, servie pour qui n'est pas encore là."""
    assiette(o, 9.4, ("porcelaine", C_gres, dict(graine=15, email=(0.62, 0.62, 0.58), clair=(0.84, 0.83, 0.78), craquele=0.15, moucheté=0.0)), h=1.6)
    t = np.linspace(0.12, TAU - 0.16, 300)
    for r, z, e in ((9.28, 1.56, 0.20), (8.3, 1.12, 0.09)):
        o.ajoute(f"filet{r}", F.tube(np.stack([r * np.cos(t + 0.6), r * np.sin(t + 0.6), np.full_like(t, z + 0.08)], 1), e), CUIVRE_VERT, vif=60)
    s = F.tour([(4.6, 0.45), (4.75, 0.62), (4.3, 0.95), (2.6, 1.55), (0, 1.75)], section=lambda a: 1 + 0.06 * np.sin(2 * a) + 0.05 * np.sin(5 * a + 1), relief=lambda q, l, r, z: 0.12 * fbm(np.stack([r * np.cos(q), r * np.sin(q), z], -1), 0.9, 4, 3))
    o.ajoute("sauce", s, ("ragout", C.bouillon, dict(clair=(0.62, 0.165, 0.030), sombre=(0.21, 0.040, 0.008), graine=4, trouble=0.8, ech=0.5)), vif=80)
    dome = lambda x, y: 1.85 - 0.045 * (x * x + y * y)
    tas(o, "poisson", 4, de((2.4, 1.8, 1.3), 7, 0.16), CHAIR, 2.7, dome, 31, 2.2)
    tas(o, "navets", 4, de((1.4, 1.3, 1.2), 8), NAVET, 3.2, dome, 42, 1.9)
    tas(o, "racines", 3, rondelle(0.9, 0.5, 3), CAROTTE, 3.2, dome, 53, 2.0)
    g = np.random.default_rng(4)
    herbes(o, [(x, y, dome(x, y) + 0.7) for x, y in (g.uniform(-2.8, 2.8, 2) for _ in range(13 if F.fin() else 4))], taille=0.5, graine=6)
    # une serviette nouée d'un fil de mémoire, et la cuillère de l'absent
    cuillere(o, (0.6, 5.2, 1.35), (6.9, 12.6, 2.3), ("cuivre_cuillere", M.cuivre, dict(graine=5, oxy=0.35, use=1.0, rug=0.28)), larg=2.9, creux=0.6, epais=0.17, courbe=0.35, bout=0.4)
    se = Q.volume(lambda p: Q.pave(p, (0, 0, 0.55), (9.0, 3.1 + 0 * 1, 0.9), 0.42) + 0.16 * np.sin(p[..., 1] * 3.0 + 0.6 * np.sin(p[..., 0])) * lisse(np.abs(p[..., 0]), 0.4, 3.0) + 0.45 * np.exp(-(p[..., 0] / 0.7) ** 2) * 0.5, (-5.0, -2.1, -0.1), (5.0, 2.1, 1.5), pas=0.08)
    pl = place(4.6, -7.3, 1.22, rz=57, rx=0)
    o.ajoute("serviette", pl(se), ("lin_serviette", M.toile, dict(clair=(0.62, 0.57, 0.46), graine=7, rayures=((0.050, 0.135, 0.105), 1.5, 0.10))), vif=70)
    a = np.linspace(0, TAU * 2.2, 160)
    f = np.stack([-0.2 + a * 0.06, 1.35 * np.cos(a), 0.60 + 0.52 * np.sin(a)], 1)
    o.ajoute("fil", pl(F.tube(f, 0.085)), ("fil_memoire", M.lumiere, dict(couleur=(0.62, 0.46, 1.0), coeur=(0.88, 0.80, 1.0), force=2.2)), vif=80)


@recette("lauze_roast", 20.0, az=30, el=36)
def lauze_roast(o):
    """Navets rôtis de Lauze : communs. Un plat de terre, et une bouchée déjà prise par une bête."""
    ov = lambda a: 1 / np.sqrt((np.cos(a) / 0.70) ** 2 + np.sin(a) ** 2)
    ext = [(0, 0.35), (6.6, 0.1), (7.6, 0.0), (8.6, 0.6), (9.1, 2.2), (9.35, 3.0)]
    terre = ("terre_plat", C_gres, dict(graine=17, email=(0.090, 0.034, 0.016), clair=(0.30, 0.125, 0.055), limite=1.1))
    mur, _, ded = verre_et_liquide(ext, 0.45, 1e9, 1.2, 0.8)
    o.ajoute("plat", F.tour(mur, section=ov), terre, vif=60)
    for s in (-1, 1):
        c = F.courbe([(1.6, s * 9.0, 2.3), (1.3, s * 10.3, 2.7), (-1.3, s * 10.3, 2.7), (-1.6, s * 9.0, 2.3)], 60)
        o.ajoute(f"oreille{s}", F.tube(c, lambda t: 0.50 + 0.2 * np.abs(2 * t - 1) ** 3, aplati=1.3), terre, vif=60)
    o.ajoute("jus", F.tour([(8.35, 0.95), (8.0, 0.85), (0, 0.85)], section=ov), ("jus_miel", C.bouillon, dict(clair=(0.52, 0.17, 0.020), sombre=(0.17, 0.040, 0.005), graine=7)), vif=80)
    g = np.random.default_rng(5)
    for k, (x, y, r, rx, rz) in enumerate(((2.3, -5.4, 2.15, 62, 20), (-2.4, -4.6, 2.3, 84, 200), (2.5, 0.2, 2.35, 70, 300), (-2.3, 1.2, 2.2, 100, 110), (2.2, 5.6, 2.2, 75, 60), (-2.0, 6.0, 2.0, 60, 160))):
        n = navet(r, k, 1 if k in (1, 4) else 0, roti=0.85)
        if k == 2:  # croqué : on enlève la bouchée au maillage dense, la chair est posée dessous
            m = n[0][1]
        monte(o, f"n{k}", n, place(x, y, 0.75 + r * 0.82, rx=rx, rz=rz))
    herbes(o, [(g.uniform(-4, 4), g.uniform(-7, 7), 3.2 + g.uniform(-0.6, 0.6)) for _ in range(30 if F.fin() else 8)], taille=0.8, graine=7, couleur=((0.15, 0.22, 0.05), (0.05, 0.085, 0.018)))


@recette("amber_cider", 14.0, az=34, el=20)
def amber_cider(o):
    """Cidre d'ambre : commun. Une chope de bois à douves ; la treizième encoche manque."""
    n = 13
    bo = ("bois_chope", M.bois, dict(graine=8, cerne=0.26, huile=0.6))
    H = 10.6
    for k in range(n):
        a0, a1 = TAU * k / n, TAU * (k + 1) / n
        def f(p, a0=a0, a1=a1, k=k):
            r = np.hypot(p[..., 0], p[..., 1])
            z = p[..., 2]
            ray = 4.75 - 0.075 * z + 0.16 * np.sin(np.clip(z / H, 0, 1) * math.pi)
            d = Q.inter(r - ray, ray - 0.78 - r, 0.10)
            am = (a0 + a1) / 2
            x, y = p[..., 0] * math.cos(am) + p[..., 1] * math.sin(am), -p[..., 0] * math.sin(am) + p[..., 1] * math.cos(am)
            w = math.tan((a1 - a0) / 2) * x - 0.025
            d = Q.inter(d, np.abs(y) - w, 0.16)
            haut = H + 0.10 * math.sin(k * 2.4)
            d = Q.inter(d, np.maximum(-z, z - haut), 0.18)
            if k != 0:
                en = Q.pave(np.stack([x - ray, y, z], -1), (0, 0, H - 1.0), (0.5, 0.75, 0.42), 0.08)
                d = Q.moins(d, en, 0.05)
            return d
        am = (a0 + a1) / 2
        c = 4.4 * np.array([math.cos(am), math.sin(am)])
        m = Q.volume(f, (c[0] - 1.9, c[1] - 1.9, -0.2), (c[0] + 1.9, c[1] + 1.9, H + 0.4), pas=0.095, relief=lambda p, k=k: 0.05 * fbm(p * (1, 1, 0.12), 0.45, 4, k) - 0.05 * lisse(cretes(p * (1, 1, 0.1), 0.7, 3, k + 2), 0.60, 0.9))
        o.ajoute(f"douve{k}", m, (f"bois_chope{k % 4}", M.bois, dict(graine=8 + k % 4, cerne=0.26, huile=0.6)), vif=45)
    o.ajoute("fond", F.tour([(0, 0.6), (4.3, 0.6, "v"), (4.3, 1.2, "v"), (0, 1.2)]), bo, vif=45)
    osier = ("osier", M.corde, dict(clair=(0.42, 0.27, 0.125), sombre=(0.15, 0.080, 0.032), graine=2))
    for z in (1.9, 8.0):
        r = 4.75 - 0.075 * z + 0.16 * math.sin(z / H * math.pi) + 0.18
        for j in range(3):
            t = np.linspace(0, TAU, 260, endpoint=False)
            c = np.stack([(r + 0.06 * np.sin(9 * t + j * 2.1)) * np.cos(t), (r + 0.06 * np.sin(9 * t + j * 2.1)) * np.sin(t), z + (j - 1) * 0.34 + 0.10 * np.sin(9 * t + j * 2.1)], 1)
            o.ajoute(f"cercle{z}{j}", F.tube(c, 0.21, ferme=True), osier, vif=70)
    c = F.courbe([(0, 4.35, 8.7), (0, 6.6, 9.5), (0, 7.9, 8.0), (0, 7.7, 5.2), (0, 6.3, 3.2), (0, 4.5, 2.6)], 160)
    an = F.tube(c, lambda t: 0.66 + 0.18 * np.abs(2 * t - 1) ** 3, section=F.carre(3.4), aplati=0.8)
    if F.fin():
        an.gonfle(lambda p: 0.05 * fbm(p, 0.7, 4, 3))
    o.ajoute("anse", an, bo, vif=50)
    # mousse
    def mousse(p):
        r = np.hypot(p[..., 0], p[..., 1])
        d = Q.ellipse(p, (0, 0, 10.0), (3.75, 3.75, 1.9))
        d = np.minimum(d, Q.ellipse(p, (2.9, 2.2, 9.6), (1.7, 1.6, 1.15)))
        return d
    m = Q.volume(mousse, (-4.6, -4.6, 7.9), (4.9, 4.6, 12.4), pas=0.09, relief=lambda p: 0.30 * bosses(p, 1.1, 3, 3))
    o.ajoute("mousse", m, ("mousse", ecume_mat, {}), vif=80)
    b = []
    g = np.random.default_rng(5)
    o.ajoute("goutte", coulure([(4.05, -1.6, 10.9), (4.55, -1.8, 10.6), (4.72, -1.85, 9.2), (4.80, -1.85, 7.6)], 0.30, 1), ("mousse", ecume_mat, {}), vif=80)


def ecume_mat(g):
    p = g.pos()
    d = g.cellules(p, 0.26).lisse(0.05, 0.36)
    d2 = g.cellules(p, 0.11).lisse(0.05, 0.36)
    c = g.mel((0.74, 0.50, 0.24), (0.96, 0.88, 0.72), (d * 0.6 + d2 * 0.4))
    return dict(couleur=c, rug=0.42, relief=d * 0.07 + d2 * 0.02, sss=0.7, sss_rayon=0.35, sss_teinte=(1.0, 0.75, 0.45), vernis=0.4, vernis_rug=0.15)


@recette("arrival_tea", 21.0, az=18, el=26)
def arrival_tea(o):
    """Thé pour qui arrive : peu commun. Une théière à deux becs, deux tasses, une seule est pleine."""
    ge = ("gres_the", C_gres, dict(graine=19, email=(0.055, 0.095, 0.060), clair=(0.205, 0.285, 0.170), limite=1.2, moucheté=0.8))
    def th(p):
        d = Q.ellipse(p, (0, 0, 4.4), (4.9, 4.9, 4.2))
        for s in (-1, 1):
            d = Q.union(d, Q.chaine(p, np.array([(0, s * 3.8, 3.4), (0, s * 6.2, 4.6), (0, s * 7.2, 6.6), (0, s * 8.2, 7.6)]), (1.35, 0.85, 0.58, 0.46), 0.3), 0.7)
        d = Q.inter(d, 0.25 - p[..., 2], 0.4)
        for s in (-1, 1):
            d = Q.moins(d, Q.cone(p, (0, s * 7.4, 6.85), (0, s * 8.6, 8.0), 0.30, 0.34), 0.06)
        return d
    o.ajoute("theiere", Q.volume(th, (-5.4, -9.2, 0), (5.4, 9.2, 9.2), pas=0.12, relief=lambda p: 0.03 * fbm(p, 2.0, 3, 3) + 0.025 * np.sin(p[:, 2] * 5.0) * (np.abs(p[:, 1]) < 5)), ge, vif=60)
    o.ajoute("couvercle", F.tour([(0, 7.9), (2.75, 7.95, "v"), (2.85, 8.25), (2.2, 8.9), (0.9, 9.35), (0.55, 9.6), (0.60, 9.9), (0.95, 10.3), (0.75, 10.8), (0, 10.95)], relief=lambda t, s, r, z: 0.02 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 3)), ge, vif=60)
    a = np.linspace(math.radians(18), math.radians(162), 140)
    c = np.stack([4.1 * np.cos(a), 0 * a, 7.0 + 6.0 * np.sin(a)], 1)
    c = np.stack([c[:, 0], 0 * a, c[:, 2]], 1)
    o.ajoute("anse", F.tube(c, lambda t: 0.34 + 0.10 * np.sin(np.pi * t)), CUIVRE_1, vif=60)
    o.ajoute("manchon", F.corde(c[45:95], 0.52, brins=4, poils=0.04), FICELLE)
    p = Paroi([(4.4, 2.2), (4.9, 4.4), (4.5, 6.2)])
    cerclage(o, p, 2.6, 0.62, 0.16, graine=8, matiere=CUIVRE_1, angle=2.0)
    for k, (x, y) in enumerate(((6.6, -5.0), (6.6, 5.0))):
        e = [(0, 0.35), (1.2, 0.3, "v"), (1.3, 0.0, "v"), (1.65, 0.0, "v"), (1.9, 0.4), (2.5, 1.5), (2.7, 3.2), (2.75, 3.7)]
        v, _, ded = verre_et_liquide_(e, 0.24)
        o.ajoute(f"tasse{k}", F.tour(v, section=tourne_main(0.014, k + 3)).bouge(x, y, 0), ge, vif=60)
        if k == 0:
            o.ajoute("the", surface(ded, 3.0, tourne_main(0.014, 3)).bouge(x, y, 0), ("the_fleur", C.bouillon, dict(clair=(0.92, 0.50, 0.10), sombre=(0.46, 0.155, 0.014), graine=2, yeux=0.2)), vif=80)
            f = petale(1.2, 0.8).tourne("z", 40).bouge(x - 0.3, y - 0.4, 3.02)
            o.ajoute("petale", f, ("lampe_petale", petale_lampe, dict(force=0.5)), vif=80)
