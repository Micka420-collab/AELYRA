"""Outils : ce qu'on emporte partout. Gourde, trousse à recoudre, harnais de vol."""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from ..atelier.motifs import lit
from .communs import Paroi, TAU, anneau, bouchon, cordelette
from .forge import CORDE, CU_V, CUIR_NOIR, CUIR_ROUX, FER, IV, acier, ambre_clair, cuir, lum
from .potions import corne

FIL_LIN = ("fil_lin", M.corde, dict(graine=4, clair=(0.60, 0.50, 0.34), sombre=(0.26, 0.19, 0.11)))
VENT = dict(couleur=(0.02, 0.55, 0.62), coeur=(0.25, 0.95, 0.90))


# ---- gourde -----------------------------------------------------------------------------------------------------------
def ecaille_mat(g, graine=0, clair=(0.46, 0.255, 0.085), sombre=(0.085, 0.036, 0.016)):
    """Plaque de mue : brune au bord, ambrée au milieu, avec ses cernes de croissance."""
    r = corne(g, clair=clair, sombre=sombre, graine=graine)
    c = g.att("cerne")
    r["couleur"] = g.mel(r["couleur"], tuple(x * 0.45 for x in sombre), c.lisse(0.45, 0.95) * 0.75)
    r["couleur"] = g.mel(r["couleur"], (0.62, 0.42, 0.20), g.att("bosse").lisse(0.55, 1.0) * 0.45)
    r["rug"] = r["rug"] + c * 0.22
    return r


@recette("molt_canteen", 25.0, az=30, el=10, pose=[("x", -9)])
def molt_canteen(o):
    """Gourde de Mue : commune. Deux plaques tombées du Titan, cousues dos à dos sur un jonc de cuir ; un bouchon de bois tenu par sa ficelle."""
    C, R = np.array([0.0, 0.0, 8.2]), 7.3
    tour_ = lambda a: R * (1 + 0.030 * np.cos(6 * a + 0.5) + 0.012 * np.cos(2 * a + 1.0))

    def corps(p):
        q = p - C
        r, a = np.hypot(q[..., 1], q[..., 2]), np.arctan2(q[..., 2], q[..., 1])
        k = np.clip(r / tour_(a), 0, 1.2)
        h = 0.35 + 3.05 * np.clip(1 - k ** 2.5, 0, 1) ** 0.72
        return np.maximum((np.abs(q[..., 0]) - h) * 0.72, r - tour_(a))

    def cernes(p):
        q = p - C
        r, a = np.hypot(q[..., 1], q[..., 2]), np.arctan2(q[..., 2], q[..., 1])
        k = r / tour_(a) + 0.020 * fbm(p, 2.6, 3, 5)
        c = np.abs(((k * 7.0) % 1.0) - 0.5) * 2
        return np.clip((c - 0.62) / 0.38, 0, 1) * lisse(k, 0.16, 0.30) * lisse(k, 1.0, 0.94), k, a
    m = Q.volume(corps, (-4, -8.2, 0.2), (4, 8.2, 16.2), pas=0.085 if F.fin() else None)
    c, k, a = cernes(m.v)
    m.att["cerne"], m.att["bosse"] = c, np.clip(1 - k, 0, 1)
    if F.fin():
        q = m.v - C
        ray = np.sin(a * 46 + 1.5 * fbm(m.v, 1.6, 3, 6)) * lisse(k, 0.25, 0.7)
        ecl = lisse(cellules(m.v, 1.9, 7)[0], 0.10, 0.0) * 0
        m.gonfle(-0.110 * c + 0.016 * ray + 0.05 * fbm(m.v, 1.1, 4, 8) + 0.10 * lisse(k, 0.17, 0.12) - 0.06 * lisse(cretes(m.v, 2.8, 4, 9), 0.78, 0.92) + ecl)
    o.ajoute("ecailles", m, ("ecaille_mue", ecaille_mat, dict(graine=5)), vif=45)
    # le jonc de cuir pris entre les deux plaques, et la couture qui le traverse
    t = np.linspace(0, TAU, 240, endpoint=False)
    ch = np.stack([0 * t, (tour_(t) + 0.10) * np.cos(t), 8.2 + (tour_(t) + 0.10) * np.sin(t)], 1)
    j = F.tube(ch, 0.62, ferme=True, haut=(1, 0, 0), aplati=1.0)
    if F.fin():
        j.gonfle(0.05 * fbm(j.v, 0.9, 4, 3) - 0.04 * np.abs(np.sin(j.att["long"] * 2.4)))
    o.ajoute("jonc", j, cuir("cuir_gourde", (0.165, 0.080, 0.042), (0.046, 0.021, 0.013)), vif=50)
    pts = []
    n = 34
    for i in range(n if F.fin() or F.ecart() < 0.2 else 0):
        b = TAU * (i + 0.5) / n
        if abs((b - math.pi / 2 + math.pi) % TAU - math.pi) < 0.30:
            continue
        s = 0.055
        q = [(1.42, tour_(b) - 1.35, b - s), (1.05, tour_(b) - 0.40, b - s * 0.5), (0.62, tour_(b) + 0.62, b), (-0.62, tour_(b) + 0.62, b + s * 0.4), (-1.05, tour_(b) - 0.40, b + s), (-1.42, tour_(b) - 1.35, b + s)]
        c = np.array([(x, r * math.cos(w), 8.2 + r * math.sin(w)) for x, r, w in q])
        pts.append(F.tube(F.courbe(c, 30), 0.125, n=None if F.fin() else 3, tol=None if F.fin() else 0.3))
    if pts:
        o.ajoute("points", F.reunit(pts), FIL_LIN, vif=70)
    # goulot de bois et sa ficelle
    bois = ("bois_gourde", M.bois, dict(graine=6, clair=(0.300, 0.170, 0.080), sombre=(0.095, 0.047, 0.022)))
    gl = [(0, 14.7), (2.15, 14.7), (1.95, 15.8), (1.62, 17.0), (1.52, 18.6), (1.72, 19.1), (1.80, 19.6, "v"), (1.30, 19.7, "v"), (1.12, 19.0), (0, 18.9)]
    o.ajoute("goulot", F.tour(gl, relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z * 0.25], -1), 0.8, 4, 3)), bois, vif=45)
    q = Paroi([(2.15, 14.7), (1.95, 15.8), (1.62, 17.0), (1.52, 18.6)])
    cordelette(o, q, 16.9, 0.23, tours=4, graine=5, noeud=0.7, bouts=(2.0, 2.6), matiere=CORDE)
    o.ajoute("bouchon", F.tour([(0, 18.2), (1.05, 18.3), (1.18, 19.9), (1.55, 20.0, "v"), (1.80, 20.6), (1.62, 21.4), (0.85, 21.8), (0, 21.85)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z * 0.3], -1), 0.7, 4, 9)).tourne("y", 2), ("bois_bouchon", M.bois, dict(graine=2, clair=(0.215, 0.112, 0.052), sombre=(0.065, 0.031, 0.016))), vif=45)
    o.ajoute("retenue", F.corde(F.courbe([(0.2, 1.75, 20.7), (0.6, 2.9, 20.4), (0.9, 3.1, 18.4), (0.5, 2.1, 17.0)], 70), 0.13, poils=0.06), CORDE, vif=70)
    # deux passants et la courroie, qui retombe devant
    for s in (-1, 1):
        o.ajoute(f"passant{s}", F.tube(F.courbe([(0.9, s * 6.0, 13.2), (0.55, s * 7.4, 14.3), (0, s * 7.9, 14.7), (-0.55, s * 7.4, 14.3), (-0.9, s * 6.0, 13.2)], 60), 0.70, section=F.carre(4), aplati=0.28, haut=(0, s * 0.7, 0.7)), CUIR_NOIR, vif=50)
    c = F.courbe([(0.25, -7.55, 14.7), (0.4, -8.3, 16.8), (0.2, -7.4, 20.4), (-1.6, -3.4, 23.2), (-2.4, 0.6, 23.7), (-1.5, 4.8, 22.6), (0.2, 7.9, 19.4), (0.4, 8.4, 16.6), (0.25, 7.55, 14.7)], 260)
    b = F.tube(c, 0.80, section=F.carre(4), aplati=0.24, haut=(1, 0, 0.0))
    if F.fin():
        b.gonfle(0.03 * fbm(b.v, 0.9, 4, 12))
    o.ajoute("courroie", b, CUIR_ROUX, vif=50)
    o.reperes = dict(foyer=(0.0, 0.0, 21.8))


# ---- trousse ----------------------------------------------------------------------------------------------------------
@recette("repair_kit", 21.0, az=26, el=22, pose=[("x", -7)])
def repair_kit(o):
    """Trousse de Suture : commune. Un cuir roulé, tout ce qu'il faut pour recoudre une lame ou une botte qui dépasse."""
    H, tours, r0, pas = 12.6, 3.15, 1.05, 0.88
    fin_, L = TAU * tours, 0

    def spirale(a):
        return r0 + pas * a / TAU

    def roule(u, v, d=0.0):
        a = u * fin_
        r = spirale(a) + d + 0.05 * np.sin(a * 5 + v * 4)
        leve = lisse(u, 0.955, 1.0)                    # le dernier bord bâille
        r = r + 0.75 * leve ** 2
        z = v * (H + 0.45 * np.sin(a * 1.3) + 0.25 * np.sin(a * 2.7 + 1)) + 0.05
        return np.stack([r * np.cos(a - fin_ + 0.45), r * np.sin(a - fin_ + 0.45), z], -1)
    m = F.nappe(roule, 1100 if F.fin() else (34 if F.ecart() < 0.2 else 20), 150 if F.fin() else 2)
    u, v = m.att["u"], m.att["v"]
    m = F.epaissit(m, 0.26)
    if F.fin():
        m.gonfle(0.05 * fbm(m.v, 1.3, 4, 3) - 0.05 * lisse(cretes(m.v, 2.0, 4, 5), 0.72, 0.9))
    o.ajoute("cuir", m, cuir("cuir_trousse", (0.275, 0.125, 0.052), (0.078, 0.031, 0.015), graine=5), vif=45)
    R = float(spirale(fin_))
    # la couture qui borde le rabat
    if F.fin() or F.ecart() < 0.2:
        l = []
        for k in range(15):
            z = 0.7 + k * (H - 1.4) / 14
            q = np.array([roule(np.array(x), np.array(z / H), 0.20) for x in (0.957, 0.966, 0.975)])
            q[:, 2] += np.array([-0.16, 0, 0.16])
            l.append(F.tube(q, 0.085, n=None if F.fin() else 3))
        o.ajoute("ourlet", F.reunit(l), FIL_LIN, vif=70)
    # deux liens et leur cheville d'os
    paroi = Paroi([(R + 0.10, -1), (R + 0.10, H + 1)])
    for k, z in enumerate((3.4, 8.9)):
        cordelette(o, paroi, z, 0.24, tours=3, graine=3 + k, nom=f"lien{k}", noeud=0.55 + 0.35 * k, bouts=(2.4 - 0.6 * k, 3.0), matiere=CORDE)
    o.ajoute("cheville", F.tube(F.courbe([(R + 0.75, -0.6, 8.0), (R + 1.1, 0.6, 8.9), (R + 0.70, 2.0, 10.0)], 50), lambda t: 0.36 * (1 - 0.55 * np.abs(2 * t - 1) ** 2.5)).tourne("z", 34), IV, vif=60)
    # le marteau : tête à panne, manche de frêne
    mt = lambda q: q.tourne("x", 7).tourne("y", 5).bouge(-0.1, -0.7, 0)
    o.ajoute("manche", mt(F.tour([(0, 2.0), (0.62, 2.0), (0.68, 9), (0.52, 15.0), (0.60, 18.9, "v"), (0, 18.95)], relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z * 0.2], -1), 0.6, 4, 2))), ("bois_marteau", M.bois, dict(graine=8, clair=(0.36, 0.225, 0.115), sombre=(0.130, 0.070, 0.034))), vif=45)

    def tete(p):
        q = p - np.array([0, 0, 17.4])
        y = q[..., 1]
        h = np.where(y > 0, 0.98 - 0.02 * y, 0.98 + 0.26 * np.minimum(y, 0))      # d'un côté la table, de l'autre la panne
        e = np.maximum(np.maximum(np.abs(q[..., 0]) - 0.92, np.abs(q[..., 2]) - np.maximum(h, 0.10)), np.maximum(y - 2.75, -y - 3.35))
        tb = Q.cylindre(q, (0, 2.55, 0), 1.14, 0.42, 0.10, 1)
        return Q.union(e, tb, 0.18)
    t = Q.volume(tete, (-1.6, -3.8, 15.9), (1.6, 3.4, 18.9), pas=0.055 if F.fin() else None, relief=(lambda p: 0.030 * fbm(p, 0.8, 4, 3)) if F.fin() else None)
    o.ajoute("tete", mt(t), ("fer_marteau", M.fer, dict(graine=5, rouille=0.35)), vif=40)
    # l'aiguille courbe, son chas, et le fil qui en part
    a = np.linspace(-0.35, 2.55, 160)
    ag = np.stack([1.75 + 0.0 * a, 1.2 + 3.0 * np.cos(a), 13.9 + 3.9 * np.sin(a)], 1)
    ag = np.concatenate([[(1.55, 3.3, 6.0)], ag])
    ag = F.courbe(ag[[0, 1, 30, 60, 90, 120, 160]], 220)
    o.ajoute("aiguille", F.tube(ag, lambda s: 0.27 * np.clip((1 - s) * 7.5, 0.05, 1) ** 0.7 * np.clip(0.6 + s * 6, 0.6, 1), aplati=0.8), ("acier_aiguille", acier, dict(graine=9, rouille=0.0, vif=(0.62, 0.63, 0.66), plat=((0.12, 0.12, 0.135), (0.28, 0.28, 0.30)))), vif=60)
    # la bobine : deux flasques de bois, et le fil clair
    bo = lambda q: q.tourne("x", -16).tourne("y", 8).bouge(0.4, -3.2, 12.0)
    o.ajoute("bobine", bo(F.tour([(0, 0), (1.15, 0, "v"), (1.25, 0.35, "v"), (0.62, 0.55), (0.62, 4.0), (1.25, 4.2, "v"), (1.15, 4.55, "v"), (0.35, 4.6, "v"), (0, 4.2)])), ("bois_bobine", M.bois, dict(graine=3, clair=(0.27, 0.140, 0.062), sombre=(0.085, 0.040, 0.019))), vif=45)
    o.ajoute("fil", bo(F.tour([(0.5, 0.5), (1.02, 0.6), (1.10, 2.2), (1.0, 3.95), (0.5, 4.05)], relief=lambda t, s, r, z: 0.075 * np.abs(np.sin(z * 21 + 0.5 * np.sin(t)))) if F.fin() else F.tour([(0.5, 0.5), (1.05, 0.6), (1.05, 3.95), (0.5, 4.05)])), FIL_LIN, vif=60)
    # le bâton de sève qui colle ce que le fil ne tient pas
    se = Q.volume(lambda p: Q.union(Q.chaine(p, [(0, 0, 4), (0, 0, 15.6)], [0.72, 0.68], 0.0), Q.boule(p, (0.15, 0.05, 15.7), 0.80), 0.35), (-1.3, -1.3, 3), (1.3, 1.3, 17), pas=0.06 if F.fin() else None, relief=(lambda p: 0.06 * fbm(p, 0.7, 3, 5)) if F.fin() else None)
    o.ajoute("seve", se.tourne("x", -13).tourne("y", -6).bouge(-1.2, 0.7, 0.6), ("seve_baton", ambre_clair, dict(graine=4, clair=(0.95, 0.42, 0.06), sombre=(0.50, 0.13, 0.012))), vif=60)
    o.reperes = {}


# ---- harnais ----------------------------------------------------------------------------------------------------------
def voile_mat(g, graine=0):
    """Membrane de fibre vivante : mince, plus claire où la lumière la traverse, veinée depuis chaque nervure."""
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    n = g.bruit(p, 3.2, 5, 0.6, 0.6, graine)
    c = g.mel((0.115, 0.052, 0.030), (0.40, 0.215, 0.105), (n * 0.9 + v * 0.25 - 0.10).borne(0, 1))
    ve = g.att("veine").lisse(0.35, 1.0)
    c = g.mel(c, (0.070, 0.026, 0.018), ve * 0.75)
    c = g.mel(c, (0.030, 0.016, 0.014), M.crasse(g, p, graine, 0.40, 0.5) * 0.7)
    c = g.mel(c, (0.55, 0.36, 0.20), v.lisse(0.965, 0.99) * 0.7)
    return dict(couleur=c, rug=0.62 - ve * 0.12, relief=(n - 0.5) * 0.03 + ve * 0.02, sss=0.30, sss_rayon=0.5, sss_teinte=(1.0, 0.45, 0.22), voile=0.2)


@recette("glider_harness", 52.0, az=16, el=8)
def glider_harness(o):
    """Harnais de Vol Plané : rare. Deux ailes repliées de fibre vivante sur des os de mue ; deux graines de vent les gonflent dès qu'on saute."""
    Z = 27.0
    os_ = ("os_mue", M.ivoire, dict(graine=8, clair=(0.66, 0.565, 0.42), sombre=(0.270, 0.190, 0.115)))
    # doigts de l'aile, du plus haut au plus bas : attache, coude, bout
    doigts = [[(-2.0, 3.0, 30.0), (-3.6, 9.5, 42.0), (-3.0, 17.5, 50.5), (-1.2, 25.0, 51.0)],
              [(-2.0, 3.2, 29.0), (-4.2, 11.0, 35.5), (-4.4, 18.0, 36.6), (-3.2, 24.2, 33.0)],
              [(-2.0, 3.2, 27.5), (-4.4, 10.0, 27.6), (-4.8, 15.6, 23.4), (-4.0, 19.8, 15.6)],
              [(-2.0, 3.0, 26.0), (-4.0, 7.2, 20.8), (-4.4, 10.0, 13.0), (-3.8, 11.6, 3.2)]]
    N = 120
    for s in (-1, 1):
        k = np.array([1, s, 1.0])
        L = [F.courbe(np.array(d) * k, N) for d in doigts]
        for i, c in enumerate(L):
            r0 = 0.92 if i == 0 else 0.56
            m = F.tube(c, lambda t, r0=r0: r0 * (1 - 0.72 * t) * (1 + 0.38 * np.exp(-((t - 0.36) / 0.035) ** 2) + 0.5 * np.exp(-(t / 0.03) ** 2)))
            if F.fin():
                m.gonfle(0.035 * fbm(m.v * (1, 0.4, 0.4), 0.8, 4, i) - 0.05 * lisse(cretes(m.v, 2.0, 3, 5 + i), 0.80, 0.93))
            o.ajoute(f"os{s}{i}", m, os_, vif=50)
        g = F.courbe([L[0][60], L[0][60] + np.array([0.6, 0.2 * s, 2.2]), L[0][60] + np.array([1.8, -0.9 * s, 3.9])], 40)
        o.ajoute(f"griffe{s}", F.tube(g, lambda t: 0.55 * (1 - 0.92 * t)), os_, vif=60)
        # membranes : tendues entre deux doigts, creusées au bord, un peu molles au milieu
        for i in range(3):
            A, B = L[i], L[i + 1]

            def membrane(u, v, A=A, B=B, i=i):
                w = np.clip(v * (1 - (0.30 - 0.03 * i) * np.sin(np.pi * u) ** 0.8), 0, 1) * (N - 1)
                a, b = (np.stack([np.interp(w, np.arange(N), q[:, j]) for j in range(3)], -1) for q in (A, B))
                p = a + (b - a) * u[..., None]
                creux = np.sin(np.pi * u) * v
                pli = np.sin(u * np.pi * 5 + v * 2.0 + i) * np.sin(np.pi * u) * (0.35 + 0.65 * v)
                p[..., 0] += -2.3 * creux + 0.42 * pli
                return p
            m = F.nappe(membrane, 260 if F.fin() else (6 if F.ecart() < 0.2 else 3), 260 if F.fin() else (6 if F.ecart() < 0.2 else 3))
            u, v = m.att["u"], m.att["v"]
            q = np.abs(((u * 6 + 0.35 * np.sin(v * 5 + i)) % 1) - 0.5) * 2
            m.att["veine"] = np.clip((q - 0.90) / 0.10, 0, 1) * lisse(v, 0.98, 0.80) + np.clip((np.abs(((v * 7 + u * 2.2) % 1) - 0.5) * 2 - 0.94) / 0.06, 0, 1) * 0.6
            if F.fin():
                m.gonfle(0.06 * m.att["veine"] + 0.05 * fbm(m.v, 1.8, 4, 7 + i))
            m = F.epaissit(m, 0.10 if F.fin() else 0.16)
            o.ajoute(f"voile{s}{i}", m, ("voile_vivante", voile_mat, dict(graine=4)), vif=60)
        # l'épaule : une plaque de mue, et la graine de vent serrée dessous
        pl = Q.volume(lambda p: np.maximum(Q.ellipse(p, (0, 0, 0), (2.5, 4.3, 5.4)), -Q.ellipse(p, (-1.1, 0, -0.5), (2.5, 4.0, 5.2))), (-2.8, -4.6, -5.8), (2.8, 4.6, 5.8), pas=0.10 if F.fin() else None)
        k_ = np.hypot(pl.v[:, 1] / 4.3, pl.v[:, 2] / 5.4)
        pl.att["cerne"], pl.att["bosse"] = np.clip((np.abs(((k_ * 5) % 1) - 0.5) * 2 - 0.62) / 0.38, 0, 1) * lisse(k_, 0.2, 0.35), np.clip(1 - k_, 0, 1)
        if F.fin():
            pl.gonfle(-0.13 * pl.att["cerne"] + 0.05 * fbm(pl.v, 1.4, 4, 9))
        o.ajoute(f"plaque{s}", pl.tourne("x", -26 * s).bouge(1.0, 6.1 * s, 34.6), ("ecaille_mue", ecaille_mat, dict(graine=5)), vif=45)
        gr = F.tour([(0, -2.6), (0.8, -2.2), (1.55, -0.6), (1.45, 0.9), (0.7, 2.2), (0, 2.7)], relief=lambda t, q, r, z: 0.16 * np.cos(5 * t + z * 0.9) * (r > 0.3))
        o.ajoute(f"graine{s}", gr.tourne("x", 28 * s).bouge(2.6, 6.6 * s, 26.6), ("graine_vent", graine_mat, dict(graine=3)), vif=50)
        o.ajoute(f"lien_graine{s}", F.reunit([F.corde(np.stack([2.6 + 1.75 * np.cos(t), 6.6 * s + 1.7 * np.sin(t), 26.6 + e + 0.25 * np.sin(t) * s], 1), 0.17, poils=0.04) for e in (-0.8, 0.9) for t in [np.linspace(0, TAU, 60)]]), CORDE, vif=70)
        # bretelle : de la boucle à l'épaule, puis sous le bras jusqu'à la ceinture
        c = F.courbe([(1.8, 1.6 * s, Z + 2.6), (4.2, 4.8 * s, 34.5), (5.0, 7.0 * s, 31.0), (4.8, 7.4 * s, 22.0), (3.6, 5.2 * s, 13.6), (2.2, 2.4 * s, 11.2)], 200)
        b = F.tube(c, 1.18, section=F.carre(4), aplati=0.24, haut=(1, 0, 0.1))
        if F.fin():
            b.gonfle(0.035 * fbm(b.v, 1.0, 4, 11))
        o.ajoute(f"bretelle{s}", b, cuir("cuir_harnais", (0.150, 0.072, 0.040), (0.042, 0.019, 0.012), graine=6), vif=50)
        if F.fin() or F.ecart() < 0.2:
            l = []
            for j in range(12, 190, 9):
                t_ = c[min(j + 4, 199)] - c[j - 4]
                t_ /= np.linalg.norm(t_)
                n_ = np.cross(t_, [1, 0, 0.1])
                n_ /= np.linalg.norm(n_)
                for e in (-0.86, 0.86) if F.fin() else (0.86,):
                    l.append(F.tube(np.stack([c[j] + n_ * e - t_ * 0.32 + [0.33, 0, 0], c[j] + n_ * e + [0.38, 0, 0], c[j] + n_ * e + t_ * 0.32 + [0.33, 0, 0]]), 0.085, n=None if F.fin() else 3))
            if F.fin():
                o.ajoute(f"piqure{s}", F.reunit(l), FIL_LIN, vif=70)
    # ceinture et sa patte
    t = np.linspace(-1.15, 1.15, 120)
    o.ajoute("ceinture", F.tube(np.stack([1.2 + 2.6 * np.cos(t) - 0.6, 8.6 * np.sin(t), 11.2 + 0.7 * np.cos(t * 2)], 1), 1.25, section=F.carre(4), aplati=0.24, haut=(1, 0, 0)), cuir("cuir_harnais", (0.150, 0.072, 0.040), (0.042, 0.019, 0.012), graine=6), vif=50)
    # la boucle : cuivre verdi, une spirale de vent, un fil de lumière dans le creux
    def spire(y, z):
        r, a = np.hypot(y, z), np.arctan2(z, y)
        return np.abs((np.log(np.maximum(r, 0.05) / 0.55) / 0.235 - a) / TAU % 1.0 - 0.5) * 2, r
    bc = F.tour([(0, 0), (3.6, 0, "v"), (4.0, 0.35), (3.9, 0.85, "v"), (3.35, 1.0), (3.1, 0.78, "v"), (0, 0.95)], relief=lambda t, s, r, z: (0.34 * lisse(spire(r * np.cos(t), r * np.sin(t))[0], 0.55, 0.15) * (r < 2.9) * (z > 0.5) - 0.08 * (np.cos(18 * t) > 0.6) * (r > 3.4)) if F.fin() else 0 * r)
    o.ajoute("boucle", bc.matrice(np.array([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]]), (2.0, 0, Z)), CU_V, vif=40)
    a = np.linspace(0.6, 0.6 + TAU * 1.12, 220)
    r = 0.55 * np.exp(0.235 * (a + math.pi) - 0.235 * 1.0) * 0.80
    o.ajoute("souffle", F.tube(np.stack([3.02 + 0 * a, r * np.cos(a), Z + r * np.sin(a)], 1), lambda u: 0.13 * np.sin(np.pi * np.clip(u, 0.03, 0.97)) ** 0.5), lum("souffle_vent", VENT, 1.6), vif=80)
    for s in (-1, 1):
        o.ajoute(f"moyeu{s}", F.tour([(0, -1.0), (1.5, -1.0, "v"), (1.85, -0.4), (1.85, 0.4), (1.5, 1.0, "v"), (0, 1.0)]).tourne("y", 90).bouge(-1.4, 2.9 * s, 28.2), CU_V, vif=40)
    o.ajoute("dos", F.pave((1.0, 5.6, 9.0), 0.4).bouge(-0.7, 0, 27.0), cuir("cuir_harnais", (0.150, 0.072, 0.040), (0.042, 0.019, 0.012), graine=6), vif=45)
    o.reperes = dict(foyer=(3.0, 0.0, Z), lueur=VENT["couleur"])


def graine_mat(g, graine=0):
    """Graine de vent : coque verte et sèche, une lueur sourde dans ses sillons."""
    r = corne(g, clair=(0.215, 0.300, 0.165), sombre=(0.038, 0.062, 0.040), graine=graine)
    p = g.pos()
    r["lueur"], r["force"] = VENT["couleur"], M.crasse(g, p, graine, 0.66, 0.4) * 0.55
    return r
