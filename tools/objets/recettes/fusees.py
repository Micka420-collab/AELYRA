"""Fusées de détresse, à tirer d'une main. La ficelle est en bas, l'étoile en haut : on sait par où la tenir sans lumière."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .communs import Paroi, TAU, anneau, cerclage
from .forge import CORDE, CU, CU_V, CUIR_ROUX, lum

SOLEIL = dict(couleur=(1.0, 0.20, 0.004), coeur=(1.0, 0.46, 0.035))
VUE = dict(az=24, el=12, pose=[("x", -24), ("y", 8)], force=1.05)


def repli(a):
    return (a + math.pi) % TAU - math.pi


def rayons(x, y, branches, base=0.22):
    """Étoile peinte : chaque branche (angle, longueur) est une pointe fine. Renvoie la distance au bord, positive dedans.

    Une distance se lit sans marche d'escalier entre deux sommets ; un oui ou un non, si."""
    r = np.full(np.shape(x), -9.0)
    for a, l in branches:
        u, w = x * math.cos(a) + y * math.sin(a), np.abs(-x * math.sin(a) + y * math.cos(a))
        r = np.maximum(r, np.minimum(base * np.clip(1 - u / l, -2, 1) - w, u + 0.05))
    return r


def carton(g, fond=((0.018, 0.030, 0.088), (0.046, 0.078, 0.200)), peinture=(0.80, 0.74, 0.58), graine=0):
    """Carton roulé, trempé dans une cire teintée. L'attribut « peint » porte la distance au dessin, l'usure montre le carton brun."""
    p = g.pos()
    c = M.patine(g, p, fond[1], fond[0], graine, (3.2, 0.8, 0.2), 0.9)
    pe = g.att("peint").lisse(-0.014, 0.014) * g.bruit(p, 0.20, 4, 0.6, 0, graine + 2).lisse(0.26, 0.42, 0.25, 1.0)
    c = g.mel(c, peinture, pe)
    u = M.usure(g, p, graine, 0.62, 0.22)
    c = g.mel(c, (0.30, 0.175, 0.085), u * 0.85)
    c = g.mel(c, (0.012, 0.010, 0.012), M.crasse(g, p, graine, 0.45, 0.45) * 0.75)
    return dict(couleur=c, rug=(g.bruit(p, 0.7, 4, 0.6, 0, graine + 4) * 0.22 + 0.27) + u * 0.35, vernis=0.35, vernis_rug=0.22,
                relief=(g.bruit(p, 0.10, 3, 0.6, 0, graine + 5) - 0.5) * 0.012 + pe * 0.010)


def pli_papier(g, graine=0):
    p = g.pos()
    c = M.patine(g, p, (0.62, 0.53, 0.38), (0.36, 0.28, 0.18), graine, (1.8, 0.5, 0.15), 0.9)
    c = g.mel(c, (0.100, 0.062, 0.036), M.crasse(g, p, graine, 0.50, 0.5) * 0.85)
    c = g.mel(c, (0.80, 0.72, 0.56), M.usure(g, p, graine, 0.62, 0.2) * 0.6)
    return dict(couleur=c, rug=0.62, relief=(g.bruit(p, 0.09, 4, 0.65, 0, graine) - 0.5) * 0.014, sss=0.25, sss_rayon=0.12)


@recette("distress_flare", 22.0, **VUE)
def distress_flare(o):
    """Pousse-étoile : peu commun. Un carton ciré bleu nuit, une ficelle, et une étoile qui sait déjà où est le haut."""
    R, H = 2.25, 12.0
    ext = [(0, 0), (R * 0.99, 0.0, "v"), (R, 0.5), (R * 1.01, 6.0), (R, H - 0.4), (R * 0.985, H, "v"), (0, H)]
    helice = lambda t, z: np.abs(((z / 6.2 - t / TAU) % 1) - 0.5)
    corps = F.tour(ext, relief=lambda t, s, r, z: (r > R * 0.9) * (0.045 * lisse(helice(t, z), 0.455, 0.485) * -1.0 + 0.030 * fbm(np.stack([R * np.cos(t), R * np.sin(t), z * 0.6], -1), 1.6, 3, 4))
                   - 0.10 * (r > R * 0.9) * np.exp(-(((repli(t - 1.0)) * R / 0.9) ** 2 + ((z - 3.6) / 0.7) ** 2)))
    if F.fin():
        t, z = corps.att["angle"], corps.v[:, 2]
        x, y = repli(t) * R, z - 7.0
        et = rayons(x, y, [(math.pi / 2, 3.5), (-math.pi / 2, 2.0), (0, 1.85), (math.pi, 1.85), (math.pi / 4, 1.05), (3 * math.pi / 4, 1.05), (-math.pi / 4, 0.85), (-3 * math.pi / 4, 0.85)], 0.30)
        et = np.maximum(et, 0.52 - np.hypot(x, y))
        for k, (l, d) in enumerate(((0.75, 2.25), (0.45, 3.25), (0.22, 3.95))):          # la traînée : trois traits qui s'essoufflent
            et = np.maximum(et, np.minimum(0.115 - 0.015 * k - np.abs(x), l / 2 - np.abs(y + d + l / 2 - 0.2)))
        for k in range(3):                                                                 # trois marées en bas, tout autour
            et = np.maximum(et, 0.070 - np.abs(z - 0.85 - 0.46 * k - 0.11 * np.sin(t * 6 + k * 1.1)))
        corps.att["peint"] = np.where(np.hypot(corps.v[:, 0], corps.v[:, 1]) > R * 0.9, np.clip(et, -0.4, 0.4), -0.4)
    o.ajoute("tube", corps, ("carton_nuit", carton, dict(graine=3)), vif=50)
    p = Paroi(ext)
    cerclage(o, p, H - 1.25, 0.95, 0.15, graine=2, matiere=CU, ouvert=10, angle=1.9)
    # la coiffe de papier plissé, serrée par un fil : elle s'ouvre en corolle

    def plis(U, V):
        a = U * TAU
        c = np.cos(a * 13 + 0.6 * np.sin(a * 2))
        r = np.interp(V, [0, 0.30, 0.44, 0.55, 0.78, 1.0], [R * 1.045, R * 1.03, 0.98, 0.98, 1.95, 2.72])
        z = np.interp(V, [0, 0.30, 0.44, 0.55, 0.78, 1.0], [H - 0.5, H + 0.35, H + 1.35, H + 1.75, H + 2.95, H + 3.55])
        k = np.interp(V, [0, 0.20, 0.44, 0.55, 1.0], [0.0, 0.03, 0.18, 0.18, 0.235])
        r = r * (1 + k * c) + 0.10 * np.sin(a * 3 + 1.0) * V ** 2
        z = z + 0.34 * np.sin(a * 2 + 0.4) * V ** 3 + 0.18 * c * lisse(V, 0.6, 1.0)
        return np.stack([r * np.cos(a), r * np.sin(a), z], -1)
    nu = 520 if F.fin() else 26
    m = F.nappe(plis, nu, 90 if F.fin() else 6, ferme_u=True)
    o.ajoute("coiffe", F.epaissit(m, 0.07), ("papier_cire", pli_papier, dict(graine=2)), vif=70)
    t = np.linspace(0, TAU * 3, 300 if F.fin() else 14)
    if F.fin():
        o.ajoute("fil", F.corde(np.stack([1.17 * np.cos(t), 1.17 * np.sin(t), H + 1.32 + 0.46 * t / t[-1]], 1), 0.125, poils=0.04), CORDE, vif=70)
    else:
        o.ajoute("fil", F.tour([(1.05, H + 1.25, "v"), (1.30, H + 1.32), (1.30, H + 1.76), (1.05, H + 1.84, "v")], ferme=True), CORDE, vif=70)
    # bouchon de bois et sa ficelle à tirer
    o.ajoute("culot", F.tour([(0, -1.35), (1.05, -1.35), (1.42, -1.10, "v"), (1.72, 0.2, "v"), (0, 0.2)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.7, 3, 2)),
             ("bois_culot", M.bois, dict(graine=6, clair=(0.34, 0.205, 0.100), sombre=(0.120, 0.066, 0.032))), vif=50)
    c = F.courbe([(0, 0, -1.1), (0.15, 0.05, -2.2), (0.25, 0.9, -3.5), (0.2, 2.3, -3.7), (0.35, 3.5, -2.6), (0.5, 4.35, -1.2)], 120)
    o.ajoute("ficelle", F.corde(c, 0.20, poils=0.06), CORDE, vif=70)
    b = F.tour([(0, -1.0), (0.46, -0.95), (0.62, -0.55), (0.40, 0), (0.62, 0.55), (0.46, 0.95), (0, 1.0)]).matrice(F.vers((0.15, 0.62, -0.42)), c[-1] + [0, 0.1, 0.1])
    o.ajoute("olive", b, ("bois_olive", M.bois, dict(graine=9, clair=(0.42, 0.26, 0.13), sombre=(0.16, 0.088, 0.042))), vif=50)


def laiton(g, graine=0, oxy=0.35):
    """Laiton de marine : jaune sourd, brun dans les creux, une pointe de vert-de-gris. L'attribut « poli » porte la gravure."""
    s = M.metal(g, (0.120, 0.066, 0.018), (0.42, 0.250, 0.066), (0.86, 0.62, 0.26), M.VERDET, graine, 0.0, 0.85, oxy, 0.34)
    k = g.att("poli") * 0.9
    s["couleur"], s["rug"] = g.mel(s["couleur"], (0.98, 0.72, 0.30), k), g.mel(s["rug"], 0.22, k)
    return s


@recette("sun_flare", 25.0, **VUE)
def sun_flare(o):
    """Pousse-soleil : rare. Laiton épais, soleil gravé, cire dorée. La bouche est encore chaude de la dernière fois."""
    LA = ("laiton", laiton, dict(graine=4))
    ext = [(0, 0), (2.35, 0.0, "v"), (2.45, 0.5), (2.48, 5.6), (2.62, 9.0), (2.85, 13.0), (3.05, 15.2, "v"), (3.42, 15.5, "v"), (3.46, 16.3, "v"), (3.05, 16.5, "v"), (2.62, 16.2), (2.55, 14.6, "v"), (0, 14.6)]
    zs, rs = 11.0, 2.72

    def grave(t, z):
        x, y = repli(t) * rs, z - zs
        d, a = np.hypot(x, y), np.arctan2(y, x)
        disque = lisse(d, 1.10, 1.02) - 0.75 * np.exp(-((d - 0.72) / 0.07) ** 2)
        k = a / (TAU / 12)
        i = np.round(k)
        ec = (k - i) * TAU / 12 * d + 0.10 * np.sin((d - 1.2) * 6.0) * (i % 2)
        bout = 2.55 - 0.62 * (i % 2)
        ray = lisse(0.24 * np.clip((bout - d) / 1.15, 0, 1) - np.abs(ec), -0.02, 0.03) * lisse(d, 1.24, 1.30) * (d < bout)
        return np.clip(disque + ray, 0, 1)

    def rel(t, s, r, z):
        q = np.stack([r * np.cos(t), r * np.sin(t), z], -1)
        dehors_ = (r > 2.3) & (z < 15.1) & (z > 0.2)
        return 0.022 * fbm(q, 1.1, 4, 5) - 0.05 * lisse(cretes(q, 1.3, 3, 6), 0.74, 0.94) + 0.10 * grave(t, z) * dehors_ + 0.09 * np.exp(-((np.abs(z - zs) - 3.05) / 0.11) ** 2) * dehors_
    m = F.tour(ext, relief=rel)
    if F.fin():
        m.att["poli"] = grave(m.att["angle"], m.v[:, 2]) * (np.hypot(m.v[:, 0], m.v[:, 1]) > 2.3) * (m.v[:, 2] < 15)
    o.ajoute("canon", m, LA, vif=42)
    p = Paroi(ext[:7])
    cerclage(o, p, 6.9, 0.85, 0.20, graine=3, nom="cercle0", matiere=CU_V, ouvert=8, angle=2.1)
    cerclage(o, p, 1.15, 1.10, 0.22, graine=5, nom="cercle1", matiere=CU_V, ouvert=8, angle=2.6)
    # poignée de cuir roulé
    def prise(t, s, r, z):
        k = ((z / 0.92 + t / TAU) % 1)
        return 0.10 * np.sin(np.pi * k) ** 0.5 - 0.10
    o.ajoute("poignee", F.tour([(2.40, 1.75, "v"), (2.78, 1.85, "v"), (2.84, 4.1), (2.80, 6.35, "v"), (2.42, 6.45, "v")], relief=prise), CUIR_ROUX, vif=60)
    # le soleil attend dans la bouche : une croûte de cire craquelée, et le feu qui se voit entre les plaques
    def fissures(q):
        d1, d2, _ = cellules(q + 0.35 * fbm(q, 1.0, 2, 3)[:, None], 1.75, 5)
        return d2 - d1
    boule = F.boule((2.55, 2.55, 2.45), centre=(0, 0, 16.6), densite=1.6)
    if F.fin():
        e = fissures(boule.v)
        boule.gonfle(0.16 * lisse(e, 0.02, 0.34) + 0.05 * fbm(boule.v, 0.7, 3, 8) - 0.10)
        boule.att["chaud"] = lisse(e, 0.24, 0.03)
    o.ajoute("soleil", boule, ("croute_solaire", cire_chaude, dict(graine=2)), vif=60)

    def bourrelet(t, s, r, z):
        q = np.stack([r * np.cos(t), r * np.sin(t), z], -1)
        return 0.16 * fbm(q, 1.3, 3, 8) + 0.10 * np.sin(t * 5 + 1.0) * (z > 16.3)
    o.ajoute("cire", F.tour([(2.45, 16.0), (2.95, 16.15), (3.42, 16.42), (3.36, 16.95), (2.90, 17.30), (2.50, 17.10)], relief=bourrelet, ferme=True), ("cire_coulee", cire_chaude, dict(graine=5)), vif=60)
    g = np.random.default_rng(11)
    l = []
    for k, a in enumerate((-0.52, 0.35, 1.25, 2.4, 3.6, 4.7)):
        h = (2.9, 1.5, 3.4, 1.9, 2.6, 1.4)[k]
        z = np.linspace(0, 1, 60)
        rr = np.interp(z * h, [0, 0.35, 0.9, 1.3, 4], [3.0, 3.44, 3.50, 3.12, 2.92])
        aa = a + 0.05 * np.sin(z * 5 + k)
        c = np.stack([rr * np.cos(aa), rr * np.sin(aa), 16.62 - z * h], 1)
        l.append(F.tube(c, lambda s, k=k: 0.24 + 0.15 * np.exp(-((s - 0.93) / 0.07) ** 2) + 0.12 * np.exp(-(s / 0.10) ** 2), n=None if F.fin() else 5))
    o.ajoute("coulures", F.reunit(l), ("cire_coulee", cire_chaude, dict(graine=5)), vif=60)
    # culot, anneau de tirage et chaînette
    o.ajoute("culot", F.tour([(0, -1.25), (0.9, -1.2), (1.75, -0.85), (2.30, -0.15, "v"), (2.30, 0.1, "v"), (0, 0.1)]), CU_V, vif=45)
    n, ch = 5, []
    for j in range(n):
        t = np.linspace(0, TAU, 60, endpoint=False)
        ch.append(F.tube(np.stack([0.36 * np.cos(t), 0 * t, 0.52 * np.sin(t)], 1), 0.115, ferme=True, haut=(0, 1, 0), n=None if F.fin() else 3).tourne("z", 90 * (j % 2)).tourne("x", 10 * j).bouge(0, 0.10 + 0.15 * j * j * 0.55, -1.55 - 0.80 * j + 0.05 * j * j))
    o.ajoute("chaine", F.reunit(ch), CU_V, vif=60)
    t = np.linspace(0, TAU, 160, endpoint=False)
    o.ajoute("tirette", F.tube(np.stack([0.15 * np.sin(t * 2), 1.15 * np.cos(t), 1.15 * np.sin(t)], 1), 0.21, ferme=True).bouge(0.1, 1.55, -5.55), LA, vif=60)


def cire_chaude(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 0.9, 4, 0.55, 0.6, graine)
    c = g.mel((0.40, 0.135, 0.010), (0.90, 0.46, 0.055), v.lisse(0.32, 0.66))
    c = g.mel(c, (0.10, 0.040, 0.012), M.crasse(g, p, graine, 0.42, 0.5) * 0.6)
    ch = g.att("chaud")
    return dict(couleur=g.mel(c, (0.20, 0.03, 0.0), ch), rug=0.26, sss=0.6, sss_rayon=0.30, sss_teinte=(1.0, 0.42, 0.10), vernis=0.7, vernis_rug=0.12,
                relief=(g.bruit(p, 0.45, 2, 0.5, 0, graine + 1) - 0.5) * 0.02, lueur=g.mel((1.0, 0.16, 0.002), (1.0, 0.48, 0.05), ch.lisse(0.45, 1.0)), force=ch * 1.25)
