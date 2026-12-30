"""Ingrédients de cuisine, nourriture des bêtes et appâts."""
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
from .communs import Paroi, TAU, anneau, bouchon, cerclage, cordelette, pastille, verre_et_liquide
from .cuisine import MIEL, baie_mat, coulure, noeud, petale, petale_lampe
from .garnitures import champignon, monte, navet, oignon, place, sac, sardine
from .plats import BOIS_CLAIR, BOIS_SOMBRE, C_gres, CUIVRE_1, CUIVRE_VERT, bruit_doux, tas, verre_et_liquide_
from .table import cuillere, douves, herbes, linge, planche, recipient, surface, tourne_main

FICELLE = ("ficelle", M.corde, {})
LIN = dict(clair=(0.46, 0.40, 0.30), sombre=(0.20, 0.165, 0.115))


def feuille_simple(long, larg, creux=0.25, chute=0.25, ondule=0.0, graine=0, epais=0.05):
    def f(u, v):
        s = 2 * v - 1
        w = larg / 2 * np.sin(np.pi * np.clip(u, 0.01, 0.99) ** 0.8) ** 0.75 * (1 + ondule * np.sin(u * 30 + graine) * np.abs(s) * 0.3)
        return np.stack([s * w, u * long, creux * larg * np.abs(s) ** 1.4 * w / (larg / 2) - chute * long * u ** 2 + ondule * 0.05 * larg * np.sin(u * 22 + graine) * np.abs(s) ** 2], -1)
    return F.epaissit(F.nappe(f, 70 if F.fin() else 5, 40 if F.fin() else 4), epais)


@recette("amber_berry", 9.0, az=24, el=26)
def amber_berry(o):
    """Baie d'ambre : une grappe translucide, un pépin lumineux dans chaque baie."""
    g = np.random.default_rng(7)
    tige = F.courbe([(-3.9, 1.2, 4.6), (-2.4, 0.5, 4.5), (-0.4, 0, 3.6), (1.8, -0.4, 2.4), (3.2, -0.6, 1.5)], 80)
    bo = ("rameau", M.bois, dict(clair=(0.24, 0.13, 0.060), sombre=(0.085, 0.040, 0.020), sens="x", cerne=0.12))
    o.ajoute("rameau", F.tube(tige, lambda t: 0.20 * (1 - 0.55 * t)), bo, vif=60)
    pts = [(-0.9, -1.7, 1.55, 1.42), (-1.1, 1.5, 1.45, 1.40), (1.3, 0.1, 1.40, 1.50), (1.1, -2.7, 1.20, 1.22), (1.2, 2.6, 1.15, 1.18), (3.4, -1.4, 1.10, 1.15), (3.4, 1.4, 1.12, 1.12), (-2.6, -0.2, 1.25, 1.28), (0.4, -0.9, 3.55, 1.25), (0.5, 1.3, 3.45, 1.18), (2.6, 0.0, 3.05, 1.08), (-1.4, -0.2, 3.65, 1.10), (5.0, 0.1, 0.98, 0.98)]
    for k, (x, y, z, r) in enumerate(pts):
        c = np.array([x, y, z])
        b = F.boule((r, r, r * 0.97), relief=bruit_doux(0.03, 0.8, k))
        i = tige[np.argmin(np.linalg.norm(tige - c, axis=1))]
        d = (i - c) / np.linalg.norm(i - c)
        if F.fin():
            q = b.v @ d / r
            b.v += (0.16 * r * np.exp(-((q - 1) / 0.03) ** 2))[:, None] * -d
        o.ajoute(f"baie{k}", b.bouge(*c), ("baie_ambre", baie_mat, dict(graine=k % 4)), vif=80)
        p0, p1 = i, c + d * r * 0.94
        o.ajoute(f"queue{k}", F.tube(F.courbe([p0, (p0 + p1) / 2 + [0, 0, 0.12], p1], 14), lambda t: 0.085 + 0.09 * np.exp(-((t - 1) / 0.08) ** 2), n=None if F.fin() else 4), bo, vif=70)
        o.ajoute(f"pepin{k}", F.boule((0.11 * r, 0.11 * r, 0.20 * r), centre=tuple(c + np.array([0.55, -0.25, 0.42]) * r * 1.0)), ("pepin", M.lumiere, dict(couleur=(1.0, 0.62, 0.15), coeur=(1.0, 0.86, 0.45), force=2.2)), vif=80, flotte=True) if F.fin() and False else None
    for k, (a, l, x) in enumerate(((118, 4.6, -2.6), (205, 4.2, -2.9))):
        fe = feuille_simple(l, l * 0.52, ondule=1.0, graine=k).tourne("x", 14).tourne("z", a - 90).bouge(x, 0.6 - 0.2 * k, 4.5)
        o.ajoute(f"feuille{k}", fe, ("feuille_baie", M.feuille, dict(clair=(0.24, 0.32, 0.055), sombre=(0.055, 0.110, 0.018), luisant=0.4)), vif=80)


@recette("whistle_cap", 9.5, az=26, el=20)
def whistle_cap(o):
    """Champignon siffleur : deux chapeaux percés comme une flûte."""
    monte(o, "a", champignon(3.5, 5.0, 1, penche=6), place(-0.9, 1.4, 0.2, rx=6, rz=20))
    monte(o, "b", champignon(2.6, 3.4, 5, penche=10), place(1.9, -2.9, 0.15, rx=22, rz=-25))
    monte(o, "c", champignon(1.45, 2.0, 9, penche=12), place(2.9, 0.5, 0.05, rx=-10, rz=60))
    mo = F.tour([(0, -0.2), (3.9, -0.2, "v"), (3.8, 0.15), (2.6, 0.75), (0, 0.95)], section=lambda a: 1 + 0.10 * np.sin(2 * a + 1) + 0.07 * np.sin(5 * a), relief=lambda t, s, r, z: 0.30 * bosses(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.7, 4, 3) * (z > 0))
    o.ajoute("mousse", mo.bouge(0.3, -0.4, 0), ("mousse_verte", mousse_mat, dict(graine=3)), vif=60)


def mousse_mat(g, clair=(0.17, 0.24, 0.055), sombre=(0.030, 0.055, 0.014), graine=0):
    p = g.pos()
    f = g.cellules(p, 0.16).lisse(0.02, 0.22)
    c = g.mel(clair, sombre, f * 0.75 + (g.bruit(p, 0.9, 3, 0.5, 0, graine) - 0.5) * 0.7)
    c = g.mel(c, (0.48, 0.50, 0.16), (g.att("courb") - 0.5).lisse(0.05, 0.40) * 0.6)
    return dict(couleur=c, rug=0.92, relief=f * -0.07, sss=0.2, sss_rayon=0.1, voile=0.5)


@recette("quay_sardine", 15.0, az=26, el=36)
def quay_sardine(o):
    """Sardine du quai : deux poissons bleus liés d'un brin d'osier."""
    monte(o, "a", sardine(14.6, 0.16, 3), place(-1.7, 0.2, 1.45, rx=-52, rz=97))
    monte(o, "b", sardine(13.6, -0.12, 8), place(1.9, -0.5, 1.75, rx=-34, rz=84))
    osier = ("osier", M.corde, dict(clair=(0.42, 0.30, 0.125), sombre=(0.16, 0.095, 0.035), graine=2))
    for j in range(3):
        t = np.linspace(0, TAU, 160, endpoint=False)
        y = 0.6 + 0.34 * j
        c = np.stack([0.15 + 3.55 * np.cos(t) + 0.08 * np.sin(5 * t + j), y + 0.10 * np.sin(3 * t + j * 2) - 0.12 * np.sin(t), 1.72 + 1.62 * np.sin(t) + 0.12 * np.sin(2 * t)], 1)
        o.ajoute(f"lien{j}", F.tube(c, 0.15, ferme=True), osier, vif=70)
    for k, (dx, dy) in enumerate(((2.8, 2.9), (0.6, 3.6))):
        o.ajoute(f"bout{k}", F.tube(F.courbe([(0.2, 0.9, 3.45), (0.6 + 0.4 * dx, 0.9 + 0.35 * dy, 4.1), (0.4 + dx, 0.9 + dy * 0.85, 3.7)], 40), lambda t: 0.15 * (1 - 0.4 * t)), osier, vif=70)
        o.ajoute(f"feuille{k}", feuille_simple(1.9, 0.62, graine=k).tourne("x", -8).tourne("z", -35 + 30 * k).bouge(0.4 + dx * 0.8, 0.9 + dy * 0.72, 3.85), ("feuille_osier", M.feuille, dict(clair=(0.28, 0.36, 0.10), sombre=(0.075, 0.125, 0.030))), vif=80)


@recette("lauze_turnip", 11.0, az=22, el=22)
def lauze_turnip(o):
    """Navet de Lauze : un gros, un petit, encore un peu de terre."""
    monte(o, "a", navet(3.1, 2, 4), place(-0.6, 1.2, 3.1, rx=62, rz=-14))
    monte(o, "b", navet(2.1, 6, 3), place(2.3, -3.1, 2.05, rx=74, rz=22))
    g = np.random.default_rng(4)
    te = [F.eclat(float(g.uniform(0.10, 0.34)), int(k), 9).bouge(g.uniform(-2.5, 4.4), g.uniform(-5.6, 0.5), 0.12) for k in range(26 if F.fin() else 5)]
    o.ajoute("terre", F.reunit(te), ("terre", C.poudre, dict(clair=(0.15, 0.085, 0.045), sombre=(0.050, 0.026, 0.014), graine=3)), vif=40)


@recette("sluice_onion", 11.0, az=16, el=24)
def sluice_onion(o):
    """Oignon d'écluse : trois bulbes tressés par leurs feuilles sèches."""
    pos = ((0.9, -2.75, 2.25, 2.45, -24, -10), (1.2, 2.05, 2.35, 2.55, 22, -12), (-1.9, -0.4, 3.9, 2.25, 4, 20))
    for k, (x, y, z, r, rx, ry) in enumerate(pos):
        monte(o, f"o{k}", oignon(r, k + 2), place(x, y, z, rx=rx, ry=ry, rz=50 * k))
    sec = ("tige_seche", M.corde, dict(clair=(0.52, 0.38, 0.19), sombre=(0.20, 0.125, 0.052), graine=4, fil=9.0))
    axe = F.courbe([(0.1, -0.6, 6.0), (-0.2, -0.5, 7.3), (-0.2, 0.7, 8.4), (0.2, 2.6, 8.7), (0.7, 4.3, 7.9)], 160)
    T_, N_, B_ = F.reperes(axe)
    for k in range(3):
        s = np.linspace(0, 1, 160)
        ph = TAU * (k / 3 + s * 1.9)
        w = 0.52 * (1 - 0.35 * s)
        c = axe + (w * np.sin(ph))[:, None] * B_ + (0.55 * w * np.sin(2 * ph))[:, None] * N_
        x, y, z, r, rx, ry = pos[k]
        c0 = np.array([x, y, z]) + np.array([0.3 * math.sin(math.radians(ry)), -0.3 * math.sin(math.radians(rx)), 1]) * r * 1.55
        q = np.vstack([c0, c0 + (c0 - np.array([x, y, z])) * 0.30, c0 * 0.40 + c[40] * 0.60 + [0, 0, 0.55], c[58::14], c[-1:]])
        o.ajoute(f"brin{k}", F.tube(F.courbe(q, 220), lambda t: 0.36 * (1 - 0.35 * t), aplati=0.62), sec, vif=70)
    o.ajoute("lien", F.corde(np.stack([axe[-26, 0] + 0.62 * np.cos(np.linspace(0, TAU * 2, 90)), axe[-26, 1] + 0.62 * np.sin(np.linspace(0, TAU * 2, 90)), axe[-26, 2] + np.linspace(-0.2, 0.25, 90)], 1), 0.13, poils=0.05), FICELLE)
    g = np.random.default_rng(3)
    for k in range(5):
        d = g.normal(0, 0.55, 2)
        b = axe[-1]
        o.ajoute(f"meche{k}", F.tube(F.courbe([axe[-14], b + [0, 0, 0.1], b + [d[0], d[1], g.uniform(0.5, 1.3)]], 24), lambda t: 0.15 * (1 - 0.7 * t), aplati=0.4), sec, vif=70)


@recette("kelp_ribbon", 11.0, az=14, el=16)
def kelp_ribbon(o):
    """Ruban de varech : enroulé, noué sur lui-même, les bords froncés."""
    n = 3.35
    L = lambda u: 1.05 + 0.86 * u * n
    W = 4.6

    def f(u, v):
        s = 2 * v - 1
        a = u * n * TAU
        r = L(u)
        e = np.abs(s) ** 3
        ru = 0.20 * e * np.sin(a * 4.3 + 1.4 * np.sign(s)) * lisse(u, 0.1, 0.5) + 0.04 * np.sin(a * 2.1 + s * 2)
        x = s * W / 2 * (1 + 0.03 * np.sin(a * 1.3)) + 0.10 * e * np.cos(a * 4.3)
        return np.stack([x, (r + ru) * np.sin(a), 4.15 + (r + ru) * -np.cos(a)], -1)
    m = F.nappe(f, 900 if F.fin() else 46, 34 if F.fin() else 3)
    va = ("varech", varech_mat, dict(graine=3))
    o.ajoute("rouleau", F.epaissit(m, 0.16), va, vif=80)
    # le nœud : un brin du même ruban serre le rouleau et finit en deux pans
    t = np.linspace(0, TAU, 200, endpoint=False)
    R = L(1.0) + 0.42
    an = np.stack([-0.35 + 0.10 * np.sin(3 * t), R * np.sin(t), 4.15 - R * np.cos(t)], 1)
    o.ajoute("lien", F.tube(an, lambda s: 0.62 * (1 + 0.10 * np.sin(s * 40)), ferme=True, aplati=0.30, haut=(1, 0, 0)), va, vif=70)
    h = np.array([-0.2, -R * 0.62, 4.15 + R * 0.80])
    nd = Q.volume(lambda p: Q.ellipse(p, (0, 0, 0), (0.95, 0.80, 0.66)) + 0.10 * np.sin(p[..., 0] * 5 + p[..., 1] * 3), (-1.3, -1.2, -1.0), (1.3, 1.2, 1.0), pas=0.07)
    o.ajoute("noeud", nd.tourne("x", 36).bouge(*h), va, vif=70)
    for k, d in enumerate(((2.6, -1.9, 0.6), (-1.8, -3.0, 0.9))):
        d = np.array(d)
        c = F.courbe([h, h + d * 0.45 + [0, 0, 0.7], h + d * 0.95 + [0, 0, 0.1], h + d * 1.25 + [0, 0, -1.0]], 90)
        o.ajoute(f"pan{k}", F.tube(c, lambda t: 0.62 * (0.7 + 0.5 * np.sin(np.pi * np.clip(t, 0, 0.9))) * (1 + 0.12 * np.sin(t * 38)), aplati=0.20, haut=(0, 0, 1)), va, vif=70)


def varech_mat(g, graine=0, clair=(0.265, 0.235, 0.050), sombre=(0.060, 0.080, 0.022)):
    p = g.pos()
    n = g.bruit(p, 1.0, 4, 0.55, 0.6, graine)
    c = g.mel(sombre, clair, (n * 0.9 + (g.att("courb") - 0.5) * 1.0).borne(0.2, 0.85))
    b = g.cellules(p, 0.36).lisse(0.10, 0.06) * g.bruit(p, 0.8, 2, 0.5, 0, graine + 2).lisse(0.50, 0.60)
    c = g.mel(c, (0.34, 0.27, 0.075), b)
    sel = g.bruit(p, 0.7, 5, 0.65, 0.4, graine + 7).lisse(0.60, 0.72)
    c = g.mel(c, (0.55, 0.53, 0.46), sel * 0.45)
    return dict(couleur=c, rug=g.mel(0.42, 0.7, sel), relief=b * 0.05 + (n - 0.5) * 0.03, sss=0.35, sss_rayon=0.12, sss_teinte=(0.7, 1.0, 0.25), vernis=0.30, vernis_rug=0.26)


def toile_tampon(g, encre=(0.030, 0.045, 0.090), **k):
    """Toile marquée au tampon : l'encre prend sur les fils du dessus et manque dans les creux."""
    s = M.toile(g, **k)
    p = g.pos()
    m = g.att("motif") * (g.bruit(p, 0.16, 3, 0.6, 0, 5) * 0.8 + g.bruit(p, 1.4, 3, 0.5, 0, 6) * 0.7).lisse(0.42, 0.66)
    s["couleur"] = g.mel(s["couleur"], encre, m * 0.90)
    return s


def tampon(m, nom, z, taille, angle=0.0, axe=(1, 0, 0)):
    """Pose un motif à plat sur la face avant du maillage."""
    x = -m.v[:, 0] * math.sin(angle) + m.v[:, 1] * math.cos(angle)
    d = m.v[:, 0] * math.cos(angle) + m.v[:, 1] * math.sin(angle)
    m.att["motif"] = np.where(d > 0, lisse(lit(nom, x / taille, (m.v[:, 2] - z) / taille), 0.15, 0.7), 0.0)
    return m


@recette("rib_flour", 13.0, az=24, el=24)
def rib_flour(o):
    """Farine de Nervure : un sac de lin ouvert, une nervure au tampon, une pelle de bois dans la farine."""
    pr = [(0, 0.10), (2.9, 0.02), (4.35, 0.9), (4.7, 2.9), (4.45, 5.4), (4.05, 7.2), (4.15, 7.9), (4.75, 8.05), (5.0, 7.5), (4.85, 6.7), (4.6, 6.5)]

    def rel(t, s, r, z):
        x = np.stack([r * np.cos(t), r * np.sin(t), z], -1)
        k = np.exp(-((z - 7.4) / 1.6) ** 2)
        return 0.32 * cretes(x * (1, 1, 0.55), 3.0, 3, 4) + 0.16 * np.sin(t * 9 + 2 * np.sin(t * 2)) * k + 0.06 * fbm(x, 0.9, 4, 5)
    m = F.tour(pr, section=lambda a: 1 + 0.045 * np.sin(2 * a + 1) + 0.03 * np.sin(3 * a), relief=rel)
    o.ajoute("sac", tampon(m, "soin", 3.4, 2.3, 0.0), ("lin_tampon", toile_tampon, dict(graine=5, **LIN)), vif=60)
    fa = F.tour([(4.25, 7.35), (3.9, 7.75), (2.4, 8.9), (0.9, 9.6), (0, 9.7)], section=lambda a: 1 + 0.03 * np.sin(2 * a + 1), relief=lambda t, s, r, z: 0.22 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.5, 5, 7) - 0.12 * lisse(cretes(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.1, 3, 8), 0.65, 0.95))
    fm = ("farine", C.poudre, dict(clair=(0.92, 0.85, 0.72), sombre=(0.70, 0.58, 0.42), graine=2))
    o.ajoute("farine", fa, fm, vif=60)
    cuillere(o, (0.6, -0.4, 8.7), (-3.4, 4.8, 13.6), BOIS_CLAIR, larg=3.0, creux=1.1, haut=(0.8, 0.1, 0.5), courbe=0.2, nom="pelle")
    g = np.random.default_rng(8)
    ch = F.tour([(0, -0.1), (2.3, -0.1, "v"), (2.1, 0.12), (1.0, 0.45), (0, 0.55)], section=lambda a: 1 + 0.16 * np.sin(2 * a) + 0.08 * np.sin(5 * a), relief=lambda t, s, r, z: 0.12 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 5, 4) * (z > 0))
    o.ajoute("tas", ch.bouge(4.6, -2.4, 0), fm, vif=60)


@recette("bell_honey", 11.0, az=22, el=16, carte=0.55)
def bell_honey(o):
    """Miel de carillon : peu commun. Un pot en forme de cloche ; la cuillère à miel lui sert de battant."""
    ext = [(0, 0.35), (3.3, 0.10), (4.6, 0.0), (5.05, 0.35), (4.75, 1.0), (4.0, 2.2), (3.55, 4.0), (3.3, 5.8), (2.75, 7.1), (1.95, 7.8), (1.75, 8.3), (1.95, 8.7)]
    ve, li, ded = verre_et_liquide(ext, 0.26, 6.6, 1.0, 0.7)
    o.ajoute("verre", F.tour(ve, section=tourne_main(0.006, 4)), ("verre", M.verre, dict(teinte=(0.97, 0.98, 0.94), graine=4)), vif=70)
    o.ajoute("miel", F.tour(li, section=tourne_main(0.006, 4)), ("miel_pot", M.liquide, dict(teinte=(1.0, 0.50, 0.06), absorbe=0.20, diffuse=0.09, trouble=0.5, lueur=0.05, vif=(1.0, 0.60, 0.10), graine=5, zmin=0.3, zmax=6.6)), vif=70, clair=True)
    p = Paroi(ext[2:])
    cerclage(o, p, 5.35, 0.60, 0.15, graine=4, matiere=CUIVRE_1, angle=2.4)
    pastille(o, p, 2.75, 0.10, 1.30, "embleme", ("cire_miel", M.sceau, dict(clair=(1.0, 0.52, 0.09), sombre=(0.42, 0.10, 0.010), graine=4)))
    b = F.tour([(0, 8.0), (1.55, 8.0, "v"), (1.62, 8.9), (2.15, 9.0, "v"), (2.2, 9.3), (2.0, 9.6), (0.6, 9.8), (0.42, 10.4), (0.42, 12.0), (0.62, 12.3), (0.55, 12.8), (0, 13.0)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z * 0.3], -1), 0.5, 3, 2))
    o.ajoute("bouchon", b, ("bois_bouchon", M.bois, dict(clair=(0.34, 0.20, 0.090), sombre=(0.12, 0.060, 0.026), graine=5, cerne=0.18, huile=0.5)), vif=60)
    # la cuillère à miel posée devant
    pr = [(0, -2.0)]
    for k in range(6):
        z = -1.75 + 0.55 * k
        r = 1.05 * math.sqrt(max(0.15, 1 - ((z + 0.4) / 1.75) ** 2))
        pr += [(r * 0.62, z - 0.12), (r, z + 0.02), (r, z + 0.20), (r * 0.62, z + 0.33)]
    pr += [(0.30, 1.75), (0.26, 5.4), (0.36, 5.9), (0.22, 6.3), (0, 6.35)]
    d = F.tour(pr).tourne("x", 90 + 4).tourne("z", 22).bouge(4.7, -0.2, 1.0)
    o.ajoute("cuillere", d, ("bois_cuillere", M.bois, dict(clair=(0.40, 0.25, 0.115), sombre=(0.15, 0.080, 0.034), graine=8, sens="y", cerne=0.2)), vif=60)
    gm = Q.volume(lambda p: Q.union(Q.ellipse(p, (4.0, -2.1, 0.75), (1.35, 1.6, 0.85)), Q.ellipse(p, (4.4, -2.6, 0.12), (2.0, 1.7, 0.22)), 0.3) + 0.08 * fbm(p, 0.8, 3, 3), (1.8, -4.8, -0.2), (6.8, 0.0, 1.9), pas=0.08)
    o.ajoute("flaque", gm, MIEL, vif=80)


@recette("caravan_milk", 11.5, az=24, el=22)
def caravan_milk(o):
    """Lait de caravane : une cruche coiffée d'une feuille, et un gobelet déjà versé."""
    gr = ("gres_lait", C_gres, dict(graine=21, email=(0.40, 0.33, 0.235), clair=(0.72, 0.65, 0.52), limite=2.0, moucheté=0.6, craquele=0.5))
    ext = [(0, 0.45), (2.4, 0.4, "v"), (2.6, 0.0, "v"), (3.3, 0.0, "v"), (3.8, 0.7), (4.7, 2.9), (4.55, 5.2), (3.2, 7.3), (2.55, 8.4), (2.75, 9.7), (3.15, 10.3)]
    p, ded, sec = recipient(o, ext, 0.40, gr, None, None, graine=11, nom="cruche")
    c = F.courbe([(0, 2.6, 9.3), (0, 4.6, 9.9), (0, 6.2, 8.3), (0, 6.1, 5.8), (0, 4.4, 4.2)], 120)
    o.ajoute("anse", F.tube(c, lambda t: 0.48 + 0.14 * np.abs(2 * t - 1) ** 3, aplati=1.4, haut=(1, 0, 0)), gr, vif=60)
    # la coiffe de feuille : un disque qui retombe en plis autour du col
    def co(u, v):
        a = v * TAU
        l = u * (6.1 + 0.7 * np.sin(5 * a) + 0.4 * np.sin(2 * a + 1))
        r = np.minimum(l, 3.25) + 0.42 * np.maximum(0, l - 3.25) * (0.55 + 0.45 * np.sin(9 * a + 1))
        z = 10.55 - 0.05 * l + 0.10 * np.sin(4 * a) * (l / 3) - np.maximum(0, l - 3.15) * 0.90
        se = np.exp(-((z - 9.05) / 0.45) ** 2)
        r = r - 0.55 * se * (l > 3.2)
        return np.stack([r * np.cos(a), r * np.sin(a), z], -1)
    m = F.nappe(co, 110 if F.fin() else 8, 300 if F.fin() else 18, ferme_v=True)
    if m.normales()[:200, 2].sum() < 0:
        m.retourne()
    o.ajoute("coiffe", F.epaissit(m, 0.07), ("grande_feuille", grande_feuille, dict(graine=2)), vif=70)
    cordelette(o, Paroi([(3.0, 8.0), (3.05, 9.05), (3.1, 10.2)]), 9.05, 0.15, tours=2, graine=4)
    gb = [(0, 0.35), (1.3, 0.3, "v"), (1.4, 0.0, "v"), (1.75, 0.0, "v"), (1.95, 0.5), (2.2, 2.0), (2.35, 3.2)]
    v, _, dg = verre_et_liquide_(gb, 0.26)
    x, y = 5.0, -4.2
    o.ajoute("gobelet", F.tour(v, section=tourne_main(0.012, 7)).bouge(x, y, 0), gr, vif=60)
    lait = ("lait", M.uni, dict(couleur=(0.93, 0.89, 0.80), rug=0.12))
    o.ajoute("lait", surface(dg, 2.75, tourne_main(0.012, 7)).bouge(x, y, 0), ("lait", lait_mat, {}), vif=80)
    o.ajoute("goutte", coulure([(x + 2.18, y + 0.5, 3.18), (x + 2.38, y + 0.55, 2.9), (x + 2.30, y + 0.55, 2.0), (x + 2.18, y + 0.55, 1.35)], 0.17, 1), ("lait", lait_mat, {}), vif=80)


def lait_mat(g):
    p = g.pos()
    return dict(couleur=g.mel((0.88, 0.80, 0.66), (0.95, 0.91, 0.83), g.bruit(p, 0.7, 3, 0.5, 0, 2)), rug=0.14, sss=0.8, sss_rayon=0.3, sss_teinte=(1.0, 0.85, 0.65), vernis=0.7, vernis_rug=0.06)


def grande_feuille(g, graine=0):
    """Feuille large vue du dessus : nervures en rayons."""
    p = g.pos()
    v, u = g.att("v"), g.att("u")
    r = ((v * 14.0 + g.bruit(p, 1.8, 2, 0.5, 0, 3) * 0.5).frac() - 0.5).abs()
    ne = r.lisse(0.10, 0.02) * u.lisse(0.0, 0.10)
    s2 = (((u * 15.0 + r * 5.0).frac() - 0.5).abs()).lisse(0.14, 0.03) * 0.55
    c = g.mel((0.055, 0.110, 0.020), (0.23, 0.33, 0.065), g.bruit(p, 1.1, 4, 0.55, 0.5, graine).borne(0.2, 0.8))
    c = g.mel(c, (0.46, 0.50, 0.18), (ne + s2).min(1.0) * 0.55)
    c = g.mel(c, (0.33, 0.21, 0.065), u.lisse(0.86, 1.0) * 0.8 + g.bruit(p, 0.6, 4, 0.6, 0, graine + 5).lisse(0.63, 0.70) * 0.6)
    c = g.mel(c, (0.030, 0.045, 0.010), M.crasse(g, p, graine, 0.42, 0.5) * 0.7)
    return dict(couleur=c, rug=0.46, relief=ne * 0.05 + s2 * 0.03, sss=0.25, sss_rayon=0.1, sss_teinte=(0.6, 1.0, 0.2), vernis=0.3, vernis_rug=0.3)


@recette("stone_egg", 11.0, az=20, el=26)
def stone_egg(o):
    """Œuf de grimpeur : gros, moucheté comme une pierre, dans un nid de fibre."""
    e = F.tour([(0, -4.05), (1.6, -3.75), (3.0, -2.5), (3.55, -0.7), (3.25, 1.3), (2.2, 3.2), (0.9, 4.25), (0, 4.45)], relief=lambda t, s, r, z: 0.025 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.9, 4, 3))
    o.ajoute("oeuf", e.tourne("x", -13).tourne("y", 9).bouge(0, 0, 4.7), ("coquille_pierre", oeuf_mat, dict(graine=4)), vif=60)
    g = np.random.default_rng(5)
    n = 150 if F.fin() else 16
    br = []
    for k in range(n):
        a0 = g.uniform(0, TAU)
        l = g.uniform(1.1, 2.6)
        r0, z0 = g.uniform(3.3, 5.3), g.uniform(0.15, 2.7)
        r0 = max(r0, 3.05 + 0.55 * z0)
        t = np.linspace(0, 1, 12)
        a = a0 + l * t
        r = r0 + 0.55 * np.sin(t * math.pi + g.uniform(0, 6)) + (g.uniform(0, 1.0) * t ** 3 if k % 6 == 0 else 0)
        z = z0 + 0.45 * np.sin(t * 3 + g.uniform(0, 6))
        br.append(F.tube(np.stack([r * np.cos(a), r * np.sin(a), np.maximum(z, 0.12)], 1), g.uniform(0.07, 0.17), n=6 if F.fin() else 3))
    o.ajoute("nid", F.reunit(br), ("fibre_nid", M.corde, dict(clair=(0.38, 0.33, 0.150), sombre=(0.115, 0.090, 0.036), graine=5, fil=9.0)), vif=60)
    if F.fin() or True:
        fo = F.tour([(0, 0), (3.6, 0.0, "v"), (4.8, 0.5), (4.9, 1.6), (4.1, 2.2), (3.0, 1.4), (0, 0.8)], relief=lambda t, s, r, z: 0.24 * cretes(np.stack([r * np.cos(t) * 0.5, r * np.sin(t) * 0.5, z * 2.0], -1), 0.9, 4, 4))
        o.ajoute("fond", fo, ("fibre_nid", M.corde, dict(clair=(0.38, 0.33, 0.150), sombre=(0.115, 0.090, 0.036), graine=5, fil=9.0)), vif=60)
    for k, a in enumerate((0.7, 3.9, 5.2)):
        o.ajoute(f"plume{k}", feuille_simple(2.6, 0.9, creux=0.2, chute=0.05).tourne("x", 32).tourne("z", math.degrees(a) - 90 + 40).bouge(4.3 * math.cos(a), 4.3 * math.sin(a), 1.7), ("duvet_plume", M.uni, dict(couleur=(0.44, 0.40, 0.33), rug=0.85)), vif=80)


def oeuf_mat(g, graine=0):
    p = g.pos()
    c = g.mel((0.36, 0.40, 0.37), (0.64, 0.64, 0.56), g.bruit(p, 2.0, 4, 0.55, 0.5, graine).lisse(0.30, 0.70))
    for k, (e, s, t) in enumerate(((1.3, 0.24, (0.115, 0.095, 0.078)), (0.62, 0.20, (0.16, 0.115, 0.080)), (0.28, 0.17, (0.070, 0.058, 0.050)))):
        q = p + g.bruit3(p, 0.6, 3, graine + k) * 0.5 * e
        m = g.cellules(q, e).lisse(s + 0.03, s - 0.03) * g.cellules(q, e, sortie="Color").x.lisse(0.45, 0.50)
        c = g.mel(c, t, m * 0.85)
    c = g.mel(c, (0.060, 0.050, 0.040), M.crasse(g, p, graine, 0.45, 0.5) * 0.5)
    return dict(couleur=c, rug=0.52, relief=(g.bruit(p, 0.10, 3, 0.6, 0, graine) - 0.5) * 0.03, sss=0.15, sss_rayon=0.2, vernis=0.25, vernis_rug=0.3)


@recette("lamp_petals", 10.0, az=20, el=24)
def lamp_petals(o):
    """Pétales de lampe : peu communs. Trois pétales lumineux tenus par un anneau de cuivre."""
    for k, (a, l, w, t) in enumerate(((-34, 8.0, 4.4, 20), (30, 7.6, 4.2, 26), (-2, 9.0, 4.9, 40))):
        def f(u, v, l=l, w=w, k=k):
            s = 2 * v - 1
            b = w / 2 * np.sin(np.pi * np.clip(u, 0.0, 0.985) ** 0.92) ** 0.70 * (1 + 0.05 * np.sin(u * 17 + k) * np.abs(s) ** 3) + 0.24 * (1 - u) ** 4
            z = 0.62 * w / 4 * s ** 2 * np.sin(np.pi * u) + 0.10 * l * np.sin(np.pi * u * 0.9) - 0.16 * l * u ** 3 + 0.10 * np.sin(u * 14 + 2 * k) * np.abs(s) ** 3
            return np.stack([s * b, u * l, z], -1)
        m = F.epaissit(F.nappe(f, 130 if F.fin() else 7, 80 if F.fin() else 5), 0.07)
        m.tourne("x", 90 - t).tourne("z", 90).tourne("x", -a).bouge(0.3 * (k == 2) - 0.25, 0, 1.4)
        o.ajoute(f"petale{k}", m, ("grand_petale", petale_lampe, dict(couleur=(0.86, 0.26, 0.022), bord=(0.95, 0.52, 0.13), force=0.42)), vif=80)
    p = Paroi([(0.72, 0.5), (0.80, 1.4), (0.92, 2.4)])
    o.ajoute("coeur", F.tour([(0, 0), (0.55, 0.05), (0.70, 0.5), (0.74, 1.5), (0.6, 2.2), (0, 2.3)], section=tourne_main(0.03, 3)), ("tige_lampe", C.legume, dict(clair=(0.30, 0.36, 0.13), sombre=(0.095, 0.130, 0.038))), vif=60)
    cerclage(o, p, 1.35, 0.72, 0.20, graine=4, matiere=CUIVRE_1, angle=1.6)
    for k, (x, y, r) in enumerate(((1.5, 1.2, 0.36), (2.1, -1.5, 0.28), (1.0, 2.3, 0.20))):
        o.ajoute(f"grain{k}", F.boule(r, centre=(x, y, r * 0.95)), ("pollen", M.lumiere, dict(couleur=(1.0, 0.48, 0.07), coeur=(1.0, 0.80, 0.38), force=2.4)), vif=80, flotte=True)


# --- nourriture des bêtes ------------------------------------------------------------------------------------------

def grains(n, taille, tirage, graine=0, etire=(1.0, 0.55, 0.5)):
    """`tirage(g)` renvoie une position. Un grain est un petit fuseau orienté au hasard."""
    g = np.random.default_rng(graine)
    r = []
    for k in range(n):
        t = taille * g.uniform(0.75, 1.2)
        m = F.boule((t * etire[0], t * etire[1], t * etire[2]), densite=0.35 if F.fin() else 0.1)
        r.append(m.tourne("y", g.uniform(-50, 50)).tourne("z", g.uniform(0, 360)).bouge(*tirage(g)))
    return F.reunit(r)


def lichen_mat(g, graine=0, clair=(0.34, 0.43, 0.165), sombre=(0.080, 0.125, 0.040), bout=(0.62, 0.66, 0.36)):
    p = g.pos()
    n = g.bruit(p, 1.3, 4, 0.55, 0.4, graine)
    f = g.cellules(p + g.bruit3(p, 0.4, 2, graine) * 0.25, 0.42).lisse(0.05, 0.42)
    c = g.mel(clair, sombre, (f * 0.8 + (n - 0.5) * 0.7).borne(0, 1))
    c = g.mel(c, bout, (g.att("courb") - 0.5).lisse(0.02, 0.28) * 0.75)
    c = g.mel(c, (0.030, 0.040, 0.022), M.crasse(g, p, graine, 0.42, 0.45) * 0.85)
    return dict(couleur=c, rug=0.90, relief=f * -0.08, sss=0.25, sss_rayon=0.12, sss_teinte=(0.8, 1.0, 0.5), voile=0.4)


def frondes(n, tirage, taille=0.9, graine=0):
    """Petites frondes de lichen qui sortent de la masse. `tirage(g)` renvoie position et normale."""
    g = np.random.default_rng(graine)
    r = []
    for k in range(n):
        c, d = tirage(g)
        t = taille * g.uniform(0.6, 1.3)
        for j in range(3):
            q = d + g.normal(0, 0.55, 3)
            q /= np.linalg.norm(q)
            e = np.cross(q, g.normal(0, 1, 3))
            e /= np.linalg.norm(e)
            ch = F.courbe([c, c + q * t * 0.55 + e * t * 0.10, c + q * t * 0.9 + e * t * 0.45], 10)
            r.append(F.tube(ch, lambda s: 0.13 * t * (1 + 0.9 * np.sin(np.pi * np.clip(s * 1.05, 0, 1)) + 0.5 * s), n=6, aplati=0.45))
    return F.reunit(r)


@recette("amber_mash", 17.0, az=26, el=30)
def amber_mash(o):
    """Pâtée d'ambre : commune. Un seau de bois, une bouillie de grain liée à la sève."""
    ray = lambda z: 5.1 + 0.20 * np.asarray(z)
    bo = lambda k: (f"bois_seau{k}", M.bois, dict(graine=20 + k, cerne=0.30, clair=(0.21, 0.120, 0.058), sombre=(0.066, 0.034, 0.017)))
    douves(o, "seau", 12, ray, 8.6, 0.72, bo, pas=0.11, graine=2)
    o.ajoute("fond", F.tour([(0, 0.6), (4.7, 0.6, "v"), (4.7, 1.1, "v"), (0, 1.1)]), bo(0), vif=45)
    for z in (1.6, 6.5):
        t = np.linspace(0, TAU, 260, endpoint=False)
        o.ajoute(f"corde{z}", F.corde(np.stack([(ray(z) + 0.24) * np.cos(t), (ray(z) + 0.24) * np.sin(t), z + 0.06 * np.sin(4 * t)], 1), 0.27, ferme=True, poils=0.08, graine=int(z)), FICELLE)
    for s in (-1, 1):
        o.ajoute(f"oreille{s}", F.pave((1.5, 0.75, 3.2), 0.28, relief=bruit_doux(0.05, 0.6, 4)).bouge(0, s * 6.55, 8.7), bo(1), vif=50)
    a = np.linspace(math.radians(4), math.radians(176), 140)
    o.ajoute("anse", F.corde(np.stack([-4.6 * np.sin(a) * 0.75, 6.9 * np.cos(a), 9.6 + 4.4 * np.sin(a)], 1), 0.40, poils=0.10, graine=6), ("corde", M.corde, dict(graine=5)))
    dome = lambda r: 7.7 + 1.9 * np.clip(1 - (r / 6.0) ** 2, 0, 1)
    ma = F.tour([(5.95, 7.3), (5.6, 7.9), (4.2, 8.9), (2.0, 9.6), (0, 9.75)], relief=lambda t, s, r, z: 0.38 * bosses(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.1, 3, 3) + 0.10 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.5, 3, 4))
    o.ajoute("patee", ma, ("patee", patee_mat, dict(graine=4)), vif=70)

    def t_(g):
        r = 5.5 * math.sqrt(g.uniform(0, 1))
        a_ = g.uniform(0, TAU)
        return r * math.cos(a_), r * math.sin(a_), float(dome(r)) + 0.22
    o.ajoute("grains", grains(150 if F.fin() else 14, 0.44, t_, 5), ("grain_ble", C.beurre, dict(clair=(0.62, 0.33, 0.085), sombre=(0.27, 0.110, 0.022), graine=2)), vif=60)
    g = np.random.default_rng(11)
    for k in range(5):
        x, y, z = t_(g)
        o.ajoute(f"ambre{k}", F.eclat(g.uniform(0.55, 0.85), k, 16).bouge(x * 0.75, y * 0.75, float(dome(math.hypot(x, y) * 0.75)) + 0.30), ("ambre_morceau", baie_mat, dict(graine=k)), vif=60)
    o.ajoute("coulure", coulure([(5.6, -1.6, 8.2), (6.35, -1.85, 8.75), (6.95, -2.0, 8.1), (6.75, -1.95, 6.9), (6.6, -1.9, 5.7)], 0.30, 2), MIEL, vif=80)


def patee_mat(g, graine=0):
    p = g.pos()
    n = g.bruit(p, 0.9, 4, 0.6, 0.4, graine)
    c = g.mel((0.30, 0.105, 0.018), (0.80, 0.42, 0.095), (n + (g.att("courb") - 0.5) * 0.8).borne(0.2, 0.85))
    f = g.cellules(p, 0.36).lisse(0.05, 0.36)
    c = g.mel(c, (0.20, 0.070, 0.016), f * 0.5)
    c = g.mel(c, (0.060, 0.022, 0.008), M.crasse(g, p, graine, 0.40, 0.5) * 0.7)
    return dict(couleur=c, rug=0.24, relief=f * -0.06, sss=0.45, sss_rayon=0.25, sss_teinte=(1.0, 0.5, 0.15), vernis=0.9, vernis_rug=0.12)


@recette("lichen_bale", 20.0, az=30, el=24)
def lichen_bale(o):
    """Botte de lichen : commune. Un ballot serré par deux cordes."""
    dim = np.array([10.5, 16.0, 9.0])
    serre = lambda y: 1 - 0.15 * (np.exp(-((y - 3.7) / 0.95) ** 2) + np.exp(-((y + 3.7) / 0.95) ** 2))

    def f(p):
        k = serre(p[..., 1])
        q = np.stack([p[..., 0] / k, p[..., 1], (p[..., 2] - 4.6) / k], -1)
        return Q.pave(q, (0, 0, 0), dim, 1.9) * 0.85
    m = Q.volume(f, (-6.6, -9.2, -0.7), (6.6, 9.2, 10.6), pas=0.17, relief=lambda p: 0.55 * bosses(p, 1.5, 3, 4) + 0.30 * fbm(p, 0.7, 3, 5) - 0.2)
    o.ajoute("ballot", m, ("lichen", lichen_mat, dict(graine=3)), vif=60)

    def t_(g):
        a = int(g.integers(0, 6))
        s = 1 if a % 2 else -1
        q = np.array([g.uniform(-0.46, 0.46), g.uniform(-0.48, 0.48), g.uniform(-0.46, 0.46)])
        q[a // 2] = 0.5 * s
        if min(abs(abs(q[1] * dim[1]) - 3.7), 9) < 1.05:
            q[1] += 0.14 * (1 if q[1] * dim[1] > 0 and abs(q[1] * dim[1]) > 3.7 else -1) * (1 if q[1] > 0 else -1)
        c = q * dim
        c[0] *= serre(c[1])
        c[2] = c[2] * serre(c[1]) + 4.6
        d = np.zeros(3)
        d[a // 2] = s
        return c, d
    o.ajoute("frondes", frondes(620 if F.fin() else 0, t_, 1.15, 4), ("lichen_fronde", lichen_mat, dict(graine=6, clair=(0.42, 0.50, 0.21), sombre=(0.13, 0.19, 0.062))), vif=60) if F.fin() else None
    co = ("corde", M.corde, dict(graine=5))
    for k, y in enumerate((-3.7, 3.7)):
        t = np.linspace(0, TAU, 240, endpoint=False)
        c_, s_ = np.cos(t), np.sin(t)
        e = 0.86
        x = 5.25 * 0.98 * np.sign(c_) * np.abs(c_) ** (1 - 0.62)
        z = 4.5 * 1.0 * np.sign(s_) * np.abs(s_) ** (1 - 0.62)
        ch = F.reechantillonne(np.vstack([np.stack([x, y + 0.10 * np.sin(3 * t), 4.6 + z], 1)]), 240)
        o.ajoute(f"corde{k}", F.corde(ch, 0.46, ferme=True, poils=0.10, graine=k), co)
        noeud(o, np.array([5.55, y, 6.4]), 0.0, 0.50, co, f"noeud{k}")
        for j, d in enumerate(((0.9, 1.5, -2.6), (1.2, -1.2, -1.9))):
            o.ajoute(f"bout{k}{j}", F.corde(F.courbe([(5.6, y, 6.4), (6.5, y + d[1] * 0.4, 6.1), (6.7, y + d[1] * 0.8, 6.4 + d[2] * 0.6), (6.6, y + d[1], 6.4 + d[2])], 60), 0.32, poils=0.12, graine=k + j), co)


@recette("current_grain", 14.0, az=24, el=24)
def current_grain(o):
    """Grain des courants : peu commun. Un petit sac indigo cerclé de cuivre, un grain bleu qui roule."""
    m, p = sac(4.5, 10.6, 4, col=1.7)
    o.ajoute("sac", tampon(m, "elan", 3.7, 2.1), ("lin_indigo", toile_tampon, dict(graine=6, clair=(0.095, 0.135, 0.230), sombre=(0.022, 0.030, 0.062), encre=(0.62, 0.58, 0.46))), vif=60)
    q = Paroi([(2.35, 8.0), (2.30, 8.7), (2.40, 9.3)])
    cerclage(o, q, 8.62, 1.05, 0.26, graine=5, matiere=CUIVRE_1, angle=2.3)
    gm = ("grain_courant", grain_mat, dict(graine=3))

    def t_(g):
        r = 3.6 * math.sqrt(g.uniform(0, 1))
        a = g.uniform(0, TAU)
        h = 1.25 * max(0, 1 - (r / 3.3) ** 1.5)
        return 4.9 + 0.75 * r * math.cos(a), -2.6 + r * math.sin(a), 0.22 + h * g.uniform(0.6, 1.05)
    o.ajoute("tas", F.tour([(0, -0.1), (2.7, -0.1, "v"), (2.4, 0.18), (1.2, 0.85), (0, 1.15)], section=lambda a: 1 + 0.08 * np.sin(2 * a)).taille((0.75, 1.0, 1.0)).bouge(4.9, -2.6, 0), gm, vif=60)
    o.ajoute("grains", grains(260 if F.fin() else 12, 0.50, t_, 6, (1.0, 0.62, 0.58)), gm, vif=60)


def grain_mat(g, graine=0):
    p = g.pos()
    c = g.mel((0.075, 0.165, 0.225), (0.36, 0.56, 0.60), g.bruit(p, 0.9, 3, 0.5, 0, graine).lisse(0.25, 0.75))
    c = g.mel(c, (0.72, 0.66, 0.46), g.bruit(p, 0.5, 2, 0.5, 0, graine + 4).lisse(0.56, 0.64) * 0.75)
    c = g.mel(c, (0.020, 0.035, 0.050), M.crasse(g, p, graine, 0.42, 0.5) * 0.8)
    return dict(couleur=c, rug=0.34, sss=0.2, sss_rayon=0.08, vernis=0.5, vernis_rug=0.2)


@recette("hearth_feast", 34.0, az=24, el=30)
def hearth_feast(o):
    """Festin d'étable : rare. Une auge ronde de cuivre verdi, remplie comme un jour de fête."""
    ext = [(0, 1.5), (5.4, 1.4, "v"), (5.8, 0.3, "v"), (7.4, 0.0, "v"), (8.0, 0.9), (11.8, 3.4), (13.8, 6.4), (14.4, 7.6)]
    cu = ("cuivre_auge", M.cuivre, dict(graine=14, oxy=0.85, martele=1.0, use=0.9))
    v, _, ded = verre_et_liquide_(ext, 0.62)
    o.ajoute("auge", F.tour(v, section=tourne_main(0.008, 5), relief=lambda t, s, r, z: 0.05 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 2.2, 3, 3)), cu, vif=50)
    t = np.linspace(0, TAU, 500, endpoint=False)
    o.ajoute("bord", F.corde(np.stack([14.35 * np.cos(t), 14.35 * np.sin(t), np.full_like(t, 7.75)], 1), 0.62, brins=2, ferme=True), cu, vif=60)
    p = Paroi([(11.8, 3.4), (13.8, 6.4)])
    for s in (-1, 1):
        a = np.linspace(0, TAU, 160, endpoint=False)
        o.ajoute(f"anneau{s}", F.tube(np.stack([2.3 * np.cos(a) + 0.0, s * (14.75 + 0.35 * np.sin(a)), 4.9 + 2.3 * np.sin(a) - 0.6], 1), 0.42, ferme=True), cu, vif=60)
        o.ajoute(f"attache{s}", F.pave((2.1, 1.3, 1.6), 0.45).bouge(0, s * 13.95, 6.7), cu, vif=50)
    pastille(o, p, 4.7, 0.0, 1.75, "embleme", ("cuivre_poli", M.cuivre, dict(graine=3, oxy=0.35, use=1.0)), coule=False)
    dome = lambda r: 6.4 + 4.4 * np.clip(1 - (np.asarray(r) / 13.6) ** 2, 0, 1)
    fo = F.tour([(13.4, 6.0), (12.4, 7.0), (8.6, 9.0), (4.2, 10.4), (0, 10.8)], relief=lambda t, s, r, z: 0.60 * bosses(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.7, 3, 4) + 0.2 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 5))
    o.ajoute("lit", fo, ("lichen", lichen_mat, dict(graine=3)), vif=60)

    def t_(g):
        r = 12.6 * math.sqrt(g.uniform(0.02, 1))
        a_ = g.uniform(0, TAU)
        c = np.array([r * math.cos(a_), r * math.sin(a_), float(dome(r)) + 0.1])
        return c, np.array([math.cos(a_) * 0.5, math.sin(a_) * 0.5, 0.8])
    if F.fin():
        o.ajoute("frondes", frondes(360, t_, 1.7, 7), ("lichen_fronde", lichen_mat, dict(graine=6, clair=(0.42, 0.50, 0.21), sombre=(0.13, 0.19, 0.062))), vif=60)
    for k, (x, y, r, rx, rz) in enumerate(((6.4, -5.6, 2.9, 60, 20), (7.3, 3.2, 2.7, 80, -30), (-1.6, -8.2, 2.7, 66, 70), (0.4, 7.6, 2.8, 58, 200))):
        monte(o, f"navet{k}", navet(r, k + 1, 3), place(x, y, float(dome(math.hypot(x, y))) + r * 0.55, rx=rx, rz=rz))
    for k, (x, y, r) in enumerate(((2.2, 0.2, 2.6), (-3.6, 3.4, 2.4), (-4.2, -3.2, 2.2))):
        monte(o, f"champi{k}", champignon(r, r * 0.9, k + 4, penche=6), place(x, y, float(dome(math.hypot(x, y))) - 0.4, rx=8 * k, rz=70 * k))
    g = np.random.default_rng(9)
    b = []
    for (x, y) in ((8.8, -1.0), (3.6, -8.8), (3.2, 4.6), (4.6, 9.2), (9.6, 6.0), (-6.4, 0.4), (3.8, -2.8)):
        for _ in range(7):
            q = np.array([x, y]) + g.normal(0, 1.05, 2)
            b.append(F.boule(float(g.uniform(0.75, 1.05)), centre=(*q, float(dome(math.hypot(*q))) + g.uniform(0.5, 1.5)), densite=0.8))
    o.ajoute("baies", F.reunit(b), ("baie_ambre", baie_mat, dict(graine=2)), vif=80)

    def tg(g):
        r = 12.4 * math.sqrt(g.uniform(0, 1))
        a_ = g.uniform(0, TAU)
        return r * math.cos(a_), r * math.sin(a_), float(dome(r)) + g.uniform(0.3, 1.0)
    o.ajoute("grains", grains(420 if F.fin() else 16, 0.62, tg, 5), ("grain_ble2", C.beurre, dict(clair=(0.64, 0.36, 0.095), sombre=(0.28, 0.120, 0.026), graine=2)), vif=60)


def appat(o, cle, lueur=0.0):
    """Le corps commun des deux appâts : une boule de lichen et une larme d'ambre, dans un carré de lin noué."""
    b = lambda p: np.minimum(Q.ellipse(p, (0, 0, 3.2), (3.3, 3.3, 3.0)), Q.boule(p, (0, 0, 2.6), 2.9))
    m = Q.volume(b, (-4.4, -4.4, -0.6), (4.4, 4.4, 7.4), pas=0.11, relief=lambda p: 0.42 * bosses(p, 1.1, 3, 4) + 0.24 * fbm(p, 0.5, 3, 5) - 0.15)
    o.ajoute("lichen", m, ("lichen", lichen_mat, dict(graine=3)), vif=60)

    def t_(g):
        d = g.normal(0, 1, 3)
        d[2] = abs(d[2]) + 0.55
        d /= np.linalg.norm(d)
        return np.array([0, 0, 3.0]) + d * np.array([3.3, 3.3, 3.2]), d
    if F.fin():
        o.ajoute("frondes", frondes(230, t_, 0.95, 4), ("lichen_fronde", lichen_mat, dict(graine=6, clair=(0.42, 0.50, 0.21), sombre=(0.13, 0.19, 0.062))), vif=60)
    la = F.tour([(0, -1.5), (0.75, -1.25), (1.25, -0.45), (1.10, 0.45), (0.55, 1.35), (0.15, 2.0), (0, 2.1)])
    o.ajoute("ambre", la.tourne("y", 28).bouge(2.0, -0.7, 5.0), ("larme_ambre", baie_mat, dict(graine=2)) if not lueur else ("larme_vive", larme_vive, dict(graine=2, force=lueur)), vif=80)


def larme_vive(g, graine=0, force=1.0):
    s = baie_mat(g, graine)
    p = g.pos()
    v = g.bruit(p, 0.7, 3, 0.5, 0.6, graine).lisse(0.40, 0.62)
    s["lueur"], s["force"] = g.mel((1.0, 0.30, 0.02), (1.0, 0.66, 0.22), v), (v * 0.8 + 0.2) * force
    return s


def nouet(o, cle, matiere, graine=0, z=0.0):
    """Toile relevée autour de l'appât, serrée par une ficelle sous la boule."""
    def n(u, v):
        a = v * TAU
        c4 = np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a)))
        l = u * 7.6 / c4 ** 0.8
        t = np.clip(l / 3.4, 0, 1.6)
        e = np.maximum(0, l - 4.6)
        k = np.clip(l / 4.6, 0, 1)
        r = np.interp(k, (0, 0.3, 0.55, 0.78, 1.0), (0, 2.1, 3.45, 3.85, 3.45)) + 0.80 * e
        h = np.interp(k, (0, 0.3, 0.55, 0.78, 1.0), (0, 0.10, 0.75, 1.85, 2.9)) + 0.62 * e - 0.115 * e ** 2
        t = l / 4.6
        pl = 0.20 * np.sin(a * 11 + 1.6 * np.sin(a * 2 + graine)) * lisse(t, 0.35, 1.0) + 0.08 * np.sin(a * 23)
        r = r + pl * lisse(t, 0.2, 0.8)
        return np.stack([r * np.cos(a), r * np.sin(a), 0.12 + h + 0.3 * pl * (t > 1)], -1)
    m = F.nappe(n, 120 if F.fin() else 6, 420 if F.fin() else 22, ferme_v=True)
    if m.normales()[-50:, 2].sum() < 0:
        m.retourne()
    o.ajoute("toile", F.epaissit(m, 0.07), matiere, vif=70)
    t = np.linspace(0, TAU * 2.03, 320)
    r = 3.60 + 0.08 * np.sin(t * 5.5)
    o.ajoute("ficelle", F.corde(np.stack([r * np.cos(t + 0.2), r * np.sin(t + 0.2), 2.95 + 0.07 * t / TAU + 0.05 * np.sin(4 * t)], 1), 0.17, poils=0.07, graine=graine), FICELLE)


@recette("calm_lure", 11.0, az=22, el=47)
def calm_lure(o):
    """Appât tranquille : commun. Une boule de lichen et une larme d'ambre dans un carré de lin."""
    appat(o, "calm_lure")
    nouet(o, "calm_lure", ("lin_appat", M.toile, dict(graine=5, **LIN)), 2)


@recette("song_lure", 12.0, az=22, el=26)
def song_lure(o):
    """Appât chantant : rare. Le même appât, une clochette de cuivre verdi et une larme qui luit."""
    appat(o, "song_lure", 0.55)
    nouet(o, "song_lure", ("lin_indigo_appat", M.toile, dict(graine=7, clair=(0.095, 0.135, 0.230), sombre=(0.022, 0.030, 0.062))), 5)
    # l'arceau et la clochette
    a = np.linspace(math.radians(-6), math.radians(186), 160)
    c = np.stack([-0.6 * np.ones_like(a), 3.75 * np.cos(a), 2.6 + 7.3 * np.sin(a)], 1)
    o.ajoute("arceau", F.tube(c, 0.24, section=F.poly(6)), CUIVRE_VERT, vif=60)
    x, y, z = -0.6, 0.0, 9.55
    o.ajoute("fil", F.corde(np.array([(x, y, z + 0.5), (x + 0.1, y, z), (x + 0.15, y, z - 0.55)]), 0.10), FICELLE)
    cl = F.tour([(0, 0.0), (0.45, -0.02), (0.85, -0.35), (1.0, -1.1), (1.2, -1.8), (1.65, -2.25), (1.62, -2.42), (1.35, -2.30), (0.95, -1.7), (0.80, -1.0), (0.5, -0.35), (0, -0.25)][::-1], relief=lambda t, s, r, h: 0.04 * np.exp(-((h + 1.45) / 0.06) ** 2) + 0.03 * np.exp(-((h + 1.7) / 0.05) ** 2) + 0.015 * fbm(np.stack([r * np.cos(t), r * np.sin(t), h], -1), 0.5, 3, 3))
    o.ajoute("cloche", cl.tourne("y", -9).bouge(x + 0.15, y, z - 0.55), CUIVRE_VERT, vif=60)
    o.ajoute("battant", F.boule(0.36, centre=(x + 0.55, y, z - 3.0)), ("battant", M.lumiere, dict(couleur=(1.0, 0.45, 0.05), coeur=(1.0, 0.78, 0.35), force=2.4)), vif=70, flotte=True)
