"""Les huit emblèmes des guichets d'Ostrelle, en volume : ceux de l'atlas des enseignes, sortis de leur cadre.

Chacun tient dans un cube d'un mètre, debout sur l'origine, et regarde -y. On les pose avec `f.repere(p, echelle=h)` : à
vingt centimètres au bout d'un poteau, à deux mètres sur le toit d'un guichet. `q` dit la finesse : 1 pour un grand, 0 pour
un petit. Le guichet, son poteau et son enseigne montrent ainsi la même chose, et on le reconnaît sans savoir lire.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, lineaire, lisser, unitaire
from .rue_outils import CREME, FACE, INDIGO, IVOIRE, OS, TAU, fin

VAGUE_BLEUE = "#5B86A8"


def _n(q, petit, grand):
    return int(round(petit + (grand - petit) * q))


def cle(f: Forge, q=1.0, matiere="laiton"):
    """La clé des logements : sa tête est une petite maison, sa fenêtre un trou de serrure."""
    d = f.detail
    with fin(f, 1.6):
        f.matiere(matiere)
        t = [(-0.17, 0.56), (0.17, 0.56), (0.17, 0.76), (0.245, 0.745), (0.0, 1.0), (-0.245, 0.745), (-0.17, 0.76)]
        rond = [(0.088 * math.cos(a), 0.70 + 0.088 * math.sin(a)) for a in np.arange(_n(q, 6, 14)) / _n(q, 6, 14) * TAU]
        f.prisme(t, -0.045, 0.045, 0.012 if q > 0.5 else 0, base=FACE, trous=[rond] if d < 2 else [])
        f.tube([(0, 0, 0.0), (0, 0, 0.57)], 0.036, _n(q, 5, 9))
        f.prisme([(0.02, 0.06), (0.17, 0.06), (0.17, 0.12), (0.125, 0.12), (0.125, 0.155), (0.17, 0.155), (0.17, 0.225), (0.02, 0.225)] if d < 2 else [(0.02, 0.06), (0.17, 0.06), (0.17, 0.225), (0.02, 0.225)], -0.022, 0.022, 0.006 if q > 0.5 else 0, base=FACE)
        if d < 2:
            f.tour([(0.036, 0.515), (0.066, 0.525), (0.066, 0.548), (0.036, 0.56)], _n(q, 6, 12))
            f.tour([(0.036, 0.465), (0.056, 0.472), (0.056, 0.490), (0.036, 0.498)], _n(q, 6, 12))
            f.tour([(0, -0.02), (0.030, 0.0), (0.050, 0.018), (0.036, 0.036)], _n(q, 5, 9))
    if q > 0.5 and d < 2:                                                        # la fenêtre allumée
        f.matiere("verre_chaud")
        f.prisme(rond, -0.012, 0.012, base=FACE, sans=("cotes",))
        f.matiere(matiere)
        for a in (0, 90):
            with f.repere((0, 0, 0.70)):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                f.poutre((-0.09 * c, 0, -0.09 * s), (0.09 * c, 0, 0.09 * s), 0.014, 0.05 if a == 0 else 0.014, 0, dessus=(0, 1, 0) if a else (0, 0, 1))


def coquille(f: Forge, q=1.0, tours=2.3, teintes=("#FFF3DC", "#C98F6E"), z=0.0, lueur=False):
    """Le nautile de la banque : une spirale qui grandit, rayée comme une vraie coquille, et sa bouche de nacre. `lueur` : une
    lampe au fond de la bouche."""
    d = f.detail
    if d >= 2:                                                                   # de loin : une lentille pleine et son cornet
        m = 10 if d == 2 else 6
        f.matiere(OS)
        f._teinte = lineaire(teintes[0]) * 0.72 + lineaire(teintes[1]) * 0.28
        f.tour([(0, -0.150), (0.22, -0.125), (0.315, 0.0), (0.22, 0.125), (0, 0.150)], round(m * (1 + 0.75 * d) + 0.01), (-0.02, 0, 0.50), base=FACE, seuil=80)
        if d == 2:                                                               # un quartier sur trois est rayé
            P, N, U, C, k = f.lots[-1]
            C = C.copy()
            C[..., :3] = np.where(((np.arange(len(P)) % m) % 3 == 1)[:, None, None], lineaire(teintes[1]), lineaire(teintes[0]))
            f.lots[-1] = (P, N, U, C, k)
        f.matiere(OS, teintes[0])
        f.tube([(0.02, 0, 0.22), (0.20, 0, 0.235), (0.375, 0, 0.32)], [0.17, 0.19, 0.20], 12 if d == 2 else 8, haut=(0, 1, 0), bouts=True)
        return
    n = max(8, int(_n(q, 16, 58) / (1 + 0.8 * d)))
    a = np.linspace(-tours * TAU, 0, n)
    r = 0.315 * np.exp(0.178 * a)                                                # rayon de l'axe
    e = 0.60 * r                                                                 # rayon du tube
    c = np.array([0.50 * 0.02, 0, 0.445])
    ang = a - 0.55                                                               # la bouche s'ouvre en bas à droite
    p = np.stack([c[0] + r * np.cos(ang), 0 * a, c[2] + r * np.sin(ang)], 1)
    ca, cb = lineaire(teintes[0]), lineaire(teintes[1])

    def raies(P):
        x, zz = P[:, 0] - c[0], P[:, 2] - c[2]
        return np.ones((len(P), 3))
    f.matiere(OS, teintes[0])
    debut = len(f.lots)
    f.tube(p, np.stack([e, e * 1.08], 1), max(4, _n(q, 6, 12) - 2 * d), haut=(0, 1, 0), bouts=False)
    # Les raies : une couleur par anneau, large près de la bouche, serrée au cœur ; la dernière loge reste blanche.
    for i in range(debut, len(f.lots)):
        P, N, U, C, m = f.lots[i]
        m0 = len(P) // max(1, n - 1)
        if m0 * (n - 1) == len(P):
            k = np.repeat(np.arange(n - 1), m0)
            raye = ((k % 3) == 1) & (k < (n - 1) * 0.86)
            C = C.copy()
            C[..., :3] = np.where(raye[:, None, None], cb * 0.98, C[..., :3])
            f.lots[i] = (P, N, U, C, m)
    # La bouche : une lèvre évasée, et la nacre au fond.
    t = unitaire(p[-1] - p[-2])
    u = unitaire(np.cross((0, 1.0, 0), t))
    b = np.stack([u, np.cross(t, u), t], 1)
    if d < 2:
        f.matiere(OS, IVOIRE)
        f.tour([(e[-1] * 0.98, 0), (e[-1] * 1.12, 0.035), (e[-1] * 1.16, 0.050), (e[-1] * 1.08, 0.056), (e[-1] * 0.92, 0.030)], _n(q, 8, 18), p[-1], base=b, seuil=70)
        f.matiere("tuile", "#F6D9D2")
        f.tour([(e[-1] * 0.94, 0.034), (e[-1] * 0.55, 0.010)] + ([] if lueur else [(0, -0.002)]), _n(q, 8, 18), p[-1], base=b, seuil=90)
        if lueur:
            f.matiere("verre_chaud", "#FFD9C4")
            f.tour([(e[-1] * 0.56, 0.0095), (0, 0.004)], _n(q, 8, 18), p[-1], base=b, seuil=90)
        f.matiere("laiton")                                                      # l'ombilic, un bouton de laiton de chaque côté
        for s in (-1, 1):
            f.tour([(0.050, 0), (0.044, 0.022), (0, 0.034)], _n(q, 5, 10), (c[0], s * 0.03, c[2]), base=FACE if s < 0 else np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]]))
    else:
        f.matiere(OS, IVOIRE)
        f.tour([(e[-1], 0), (0, 0.01)], 8, p[-1], base=b)


def theiere(f: Forge, q=1.0, teinte="#F4EBDC", bande=INDIGO, prise=None):
    """La théière de l'auberge : ventre de faïence, frise de vagues, bec et anse de laiton. La vapeur sort du bec."""
    d = f.detail
    n = _n(q, 9, 26)
    f.matiere("tuile", teinte)
    ventre = [(0.20, 0.0), (0.225, 0.02), (0.20, 0.05), (0.30, 0.13), (0.355, 0.24), (0.360, 0.33), (0.31, 0.44), (0.215, 0.515), (0.185, 0.535)]
    f.tour(ventre if d < 2 else [ventre[0], ventre[4], ventre[6], (0.18, 0.54), (0, 0.55)], n, seuil=70)
    if d < 2:
        f.matiere("tuile", bande)
        f.tour([(0.3645, 0.262), (0.3655, 0.275), (0.3645, 0.288)], n)           # deux filets bleus
        f.tour([(0.331, 0.418), (0.322, 0.430), (0.313, 0.442)], n)
        if d == 0:                                                               # la frise de vagues, peinte sur le ventre
            m = _n(q, 6, 9)
            trait = lisser(np.array([(-0.08, 0.02), (0.14, 0.06), (0.34, 0.40), (0.52, 0.84), (0.74, 0.92), (0.88, 0.66), (0.78, 0.40), (0.60, 0.46), (0.62, 0.64)]), _n(q, 9, 16))
            g = np.gradient(trait, axis=0)
            nn = unitaire(np.stack([-g[:, 1], g[:, 0]], 1))
            e = np.interp(np.linspace(0, 1, len(trait)), [0, 0.35, 1], [0.05, 0.10, 0.035])[:, None]
            rr = lambda z: np.interp(z, [0.24, 0.33, 0.44], [0.355, 0.360, 0.31]) + 0.0045
            for k in range(m):
                bords = []
                for c in (-1, 1):
                    w = trait + nn * e * c * 0.5
                    t, z = (k + w[:, 0] * 0.95) * TAU / m, 0.298 + w[:, 1] * 0.110
                    bords.append(np.stack([rr(z) * np.cos(t), rr(z) * np.sin(t), z], 1))
                A, B = bords
                P = np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1)
                f.poser(P, unitaire(P * (1, 1, 0.1)), P[..., :2])
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.185, 0.530), (0.205, 0.540), (0.205, 0.556), (0.180, 0.566)], n)
            f.tour([(0.030, 0.655), (0.055, 0.668), (0.062, 0.695), (0.045, 0.725), (0, 0.735)], _n(q, 6, 12), seuil=80)
        f.matiere("tuile", teinte)
        f.tour([(0.182, 0.560), (0.165, 0.605), (0.095, 0.645), (0.028, 0.658)], n, seuil=70)
    with fin(f, 1.8):
        f.matiere("laiton")
        bec = [(0.30, 0, 0.17), (0.40, 0, 0.215), (0.475, 0, 0.35), (0.525, 0, 0.485), (0.590, 0, 0.560)]
        f.tube(bec, [(0.085, 0.085), (0.066, 0.066), (0.046, 0.046), (0.034, 0.034), (0.040, 0.040)], _n(q, 6, 10), lisse=_n(q, 8, 18), haut=(0, 1, 0))
        t = np.linspace(-0.10, math.pi + 0.10, max(5, int(_n(q, 9, 22) / (1 + d))))
        f.tube(np.stack([0.275 * np.cos(t), 0 * t, 0.56 + 0.40 * np.sin(t)], 1), np.stack([0.018 + 0.010 * np.sin(t), 0.030 + 0.006 * np.sin(t)], 1), _n(q, 5, 8), haut=(0, 1, 0), bouts=False)
        if d < 2:
            for s in (-1, 1):
                f.tour([(0.044, -0.018), (0.044, 0.018)], _n(q, 6, 10), (0.262 * s, 0, 0.535), base=FACE)
                f.tour([(0, -0.028), (0.044, -0.018)], _n(q, 6, 10), (0.262 * s, 0, 0.535), base=FACE)
                f.tour([(0.044, 0.018), (0, 0.028)], _n(q, 6, 10), (0.262 * s, 0, 0.535), base=FACE)
    if prise:
        f.prise(prise, (0.600, 0, 0.585))


def tresse(f: Forge, q=1.0, teintes=(CREME, "#C99A45", VAGUE_BLEUE), brins=3, noeuds=5, etoile=True):
    """La tresse des guildes : trois cordons qui se tiennent sans jamais se confondre, autour de l'étoile."""
    d = f.detail
    n = max(14, int(_n(q, 40, 108) / (1 + 0.9 * d)))
    R, r = 0.395, 0.062
    a = np.arange(n + 1) / n * TAU
    if d >= 2:
        f.matiere("toile", CREME)
        b = np.arange(9 if d == 2 else 7) / (8 if d == 2 else 6) * TAU
        f.tube(np.stack([R * np.cos(b), 0 * b, 0.5 + R * np.sin(b)], 1), [(0.075, 0.060)] * len(b), section=kit.CARRE, haut=(0, 1, 0), bouts=False)
        return
    for j in range(brins):
        w = a * noeuds + TAU * j / brins
        rr = R + r * np.sin(w)
        y = 0.052 * np.sin(2 * w)
        f.matiere("toile", teintes[j % len(teintes)])
        f.tube(np.stack([rr * np.cos(a), y, 0.5 + rr * np.sin(a)], 1), [(0.054, 0.040)] * len(a), _n(q, 4, 7), haut=(0, 1, 0), bouts=False)
    if etoile:
        with fin(f, 1.8):
            kit.etoile(f, (0, 0, 0.5), 0.245, relief=0.047)
            kit.etoile(f, (0, 0, 0.5), 0.245, relief=0.047, base=np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]]))
        if d == 0 and q > 0.5:
            f.matiere("laiton")
            for k in range(4):                                                   # quatre fils la tiennent
                t = TAU * k / 4 + TAU / 8
                f.tube([(0.10 * math.cos(t), 0, 0.5 + 0.10 * math.sin(t)), (0.345 * math.cos(t), 0, 0.5 + 0.345 * math.sin(t))], 0.006, 4, bouts=False)


def balance(f: Forge, q=1.0, l=1.0, incline=6.0, plein=True, fleau=0.80, hauteur=0.36):
    """La balance du marché : un fléau en vague, deux plateaux de laiton. `l` : écart des plateaux."""
    d = f.detail
    e, s0 = l / 2, math.sin(math.radians(incline))
    bout = lambda s: np.array([s * e, 0, fleau + 0.02 - s * s0 * e])
    with fin(f, 1.6):
        f.matiere("laiton")
        f.tube([(0, 0, 0.0), (0, 0, fleau * 0.6), (0, 0, fleau + 0.06)], [0.030, 0.022, 0.016], _n(q, 5, 9))
        x = np.linspace(-1, 1, max(5, int(_n(q, 9, 25) / (1 + d))))
        z = fleau + 0.055 * (1 - np.abs(x)) + 0.045 * np.sin(np.abs(x) * math.pi * 0.9) - x * s0 * e + 0.02
        f.tube(np.stack([x * e, 0 * x, z], 1), np.stack([0.014 + 0.012 * (1 - np.abs(x)), 0.022 + 0.020 * (1 - np.abs(x))], 1), _n(q, 4, 7), haut=(0, 0, 1))
        if d < 2:
            f.tour([(0, -0.02), (0.045, 0.0), (0.045, 0.02), (0, 0.04)], _n(q, 6, 10), (0, 0.012, fleau + 0.06), base=FACE)
            if q > 0.5:
                kit.etoile(f, (0, 0, fleau + 0.17), 0.10, relief=0.02)
                kit.etoile(f, (0, 0, fleau + 0.17), 0.10, relief=0.02, base=np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]]))
    for s in (-1, 1):
        b = bout(s)
        c = b - (0, 0, hauteur)
        rp = 0.155 * (0.8 + 0.2 * l)
        f.matiere("laiton")
        f.tour([(0, -0.045), (rp * 0.62, -0.032), (rp, 0.0), (rp * 1.05, 0.008), (rp * 0.96, 0.010), (0, -0.018)] if d < 2 else [(0, -0.04), (rp, 0), (0, 0.004)], _n(q, 8, 18), c, seuil=60)
        if d < 2:
            f.matiere("laiton", "#C9A070")
            for k in range(3):
                t = TAU * k / 3 + 0.5
                f.tube([b, c + (rp * math.cos(t), rp * math.sin(t), 0.004)], 0.004 + 0.002 * q, 3, bouts=False)
        if plein:
            if s < 0:                                                            # à gauche, des pains de laiton empilés
                f.matiere("laiton", "#FFE9C0")
                for k, (px, m) in enumerate(((-0.055, 3), (0.050, 2))) if d < 2 else ():
                    for j in range(m):
                        f.boite(c + (px, 0, 0.010 + 0.030 * j), (0.090, 0.060, 0.026), 0.006 if q > 0.5 else 0, sans=())
            else:                                                                # à droite, la bourse de jade
                f.matiere("jade")
                f.tour([(0.050, -0.005), (0.078, 0.030), (0.066, 0.078), (0.026, 0.108), (0.042, 0.126), (0, 0.130)] if d < 2 else [(0.07, 0), (0.03, 0.11), (0, 0.12)], _n(q, 6, 12), c, seuil=80)
    return bout(-1) - (0, 0, hauteur), bout(1) - (0, 0, hauteur)


def cor(f: Forge, q=1.0):
    """Le cor des courriers : un tour de laiton, un pavillon, un cordon indigo."""
    d = f.detail
    with fin(f, 1.8):
        f.matiere("laiton")
        n = max(8, int(_n(q, 14, 40) / (1 + d)))
        a = np.linspace(-0.55 * math.pi, 1.78 * math.pi, n)
        r = 0.27 + 0.0 * a
        p = np.stack([-0.05 + r * np.cos(a), 0.035 * np.linspace(-1, 1, n), 0.40 + r * np.sin(a)], 1)
        bec = np.array([[-0.46, -0.06, 0.10], [-0.26, -0.050, 0.115]])
        pav = lisser(np.array([p[-1], [0.300, 0.045, 0.205], [0.395, 0.045, 0.330], [0.455, 0.045, 0.480], [0.500, 0.045, 0.640]]), max(4, _n(q, 6, 12) // (1 + d)))[1:]
        q0 = np.vstack([bec, p, pav])
        e = np.concatenate([[0.030, 0.020], np.linspace(0.022, 0.046, n), 0.046 + 0.146 * np.linspace(0, 1, len(pav) + 1)[1:] ** 2.4])
        f.tube(q0, e, _n(q, 6, 12), haut=(0, 1, 0), bouts=d > 0)
        t = unitaire(q0[-1] - q0[-2])
        u = unitaire(np.cross((0, 1.0, 0), t))
        b = np.stack([u, np.cross(t, u), t], 1)
        f.tour([(0.186, -0.004), (0.200, 0.008), (0.186, 0.018), (0.10, -0.05), (0, -0.10)], _n(q, 8, 18), q0[-1], base=b, seuil=70)
    if d < 2:
        f.matiere("toile", INDIGO)
        f.tube([(-0.30, -0.03, 0.52), (-0.16, -0.075, 0.33), (0.02, -0.075, 0.30), (0.17, 0.0, 0.46)], 0.018, 5, lisse=_n(q, 6, 14), bouts=False)
        f.tour([(0.050, -0.26), (0.036, -0.10), (0.012, -0.05), (0.028, -0.02), (0, 0.0)], 7, (-0.06, -0.08, 0.31))


def ailes(f: Forge, q=1.0, envergure=1.0, plumes=6, teintes=(IVOIRE, "#F3E3C2")):
    """Les ailes de la lettre : des plumes d'os, longues au bord, courtes au cœur. Elles s'ouvrent de part et d'autre de l'origine."""
    d = f.detail
    m = plumes if d == 0 else max(3, plumes // 2)
    for s in (-1, 1):
        for k in range(m):
            t = k / max(1, m - 1)
            a = math.radians(74 - 66 * t)                                        # de presque droite à presque couchée
            lon = envergure * 0.5 * (0.62 + 0.38 * math.sin(math.pi * (0.35 + 0.5 * t)))
            o = np.array([s * 0.05 * envergure, 0.012 * k, -0.10 * envergure * t])
            u = np.array([s * math.cos(a), 0, math.sin(a)])
            v = np.array([-u[2] * s, 0, u[0] * s])                               # le côté creux de la plume
            p = [o, o + u * lon * 0.45 + v * lon * 0.05, o + u * lon * 0.85 + v * lon * 0.02, o + u * lon - v * lon * 0.07]
            f.matiere(OS, teintes[k % 2])
            f.tube(p, [(0.030 * envergure, 0.016 * envergure), (0.052 * envergure, 0.014 * envergure), (0.036 * envergure, 0.010 * envergure), (0.006, 0.004)], 6 if q > 0.5 else 4,
                   lisse=_n(q, 5, 10), haut=(0, 1, 0))


def _siege(u, v, k=1.0, bas=0.0, e=0.0, pince=0.42):
    """La surface d'une selle : u du pommeau au troussequin, v d'un quartier à l'autre."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    t = (v - 0.5) * math.pi * 1.02
    plein = np.clip(t, -math.pi / 2, math.pi / 2)
    tombe = np.clip((np.abs(t) - 0.9) / 0.7025, 0, 1)                            # 0 sur le siège, 1 au bas du quartier ; jamais tout à fait plat, sinon la normale se perd
    x = (u - 0.5) * 0.92 * k * (1 - pince * tombe ** 1.3) - 0.05 * tombe
    w = 0.20 + 0.06 * np.cos((u - 0.5) * math.pi)
    creux = (0.10 + 0.17 * u) * np.abs(2 * u - 1) ** 2.2                         # le troussequin monte plus haut que le pommeau
    chute = tombe * (0.46 + bas) * (1 - 0.30 * np.abs(2 * u - 1) ** 2.5)
    return x, -(w + e) * np.sin(plein), 0.62 + creux * np.maximum(0.0, np.cos(t)) ** 0.6 + (0.11 + e) * np.cos(plein) - chute


def selle(f: Forge, q=1.0, teinte="#8A4A34", tapis=INDIGO):
    """La selle de l'écurie : un siège creusé, deux quartiers qui tombent, l'étrier. Large d'un mètre en x, le pommeau à gauche."""
    d = f.detail
    if d >= 2:                                                                   # de loin : une seule nappe, le cuir et le tapis par la couleur
        nu, nv = (5, 8) if d == 2 else (3, 4)
        u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
        P = np.stack(np.broadcast_arrays(*_siege(u, v, 1.04, 0.08, 0.0, 0.10)), -1)
        c = lambda a: np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], 2).reshape(-1, 4, 3)
        i, j = (k.ravel() for k in np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij"))
        m = np.minimum(j, nv - 1 - j)
        cuir = (m >= nv // 2 - 1) | (np.abs(i - (nu - 1) / 2) < (nu - 1) / 2 * m / (nv / 2 - 1) + 0.6 * (m > 0) + 0.1)
        Q = c(P)
        N = unitaire(np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]))
        bas = N[:, 2] < -0.2
        Q[bas], N[bas] = Q[bas][:, ::-1], -N[bas]
        T = np.where(cuir[:, None], lineaire(teinte), lineaire(tapis))[:, None].repeat(4, 1)
        N = N[:, None].repeat(4, 1)
        f.matiere("toile")
        f.poser(Q, N, Q[..., :2], teinte=T)
        f.poser(Q[:, [0, 3, 2, 1]], -N, Q[:, [0, 3, 2, 1], :2], teinte=T * 0.6)       # la même diagonale que l'endroit, sinon l'envers perce
        return
    nu, nv = (_n(q, 6, 14), _n(q, 6, 12))
    f.matiere("toile", teinte)
    f.nappe(_siege, nu, nv, epaisseur=0.022 if d == 0 else 0, recto_verso=d > 0)
    f.matiere("toile", tapis)
    f.nappe(lambda u, v: _siege(u, v, 1.06, 0.10, -0.030, 0.06), nu, nv, epaisseur=0.012 if d == 0 else 0, recto_verso=d > 0)
    with fin(f, 1.8):
        f.matiere("laiton")
        f.tour([(0.045, 0), (0.038, 0.05), (0.058, 0.09), (0.040, 0.125), (0, 0.135)], _n(q, 6, 12), (-0.44, 0, 0.80))
        for s in (-1, 1):                                                        # les étriers, au bout de leur sangle
            f.tube([(-0.05 + 0.055 * math.cos(t), s * 0.278, 0.03 + 0.055 * math.sin(t)) for t in np.linspace(-0.3, math.pi + 0.3, _n(q, 6, 11))] + [(-0.105, s * 0.278, 0.0)], 0.010, 5, bouts=False)
            f.boite((-0.05, s * 0.278, 0.006), (0.12, 0.05, 0.014), 0)
    f.matiere("toile", "#5E3527")
    for s in (-1, 1):                                                            # la sangle suit le quartier, puis tombe droit
        def sangle(u, v, s=s):
            w = np.maximum(0.0, 0.21 * v - 0.02)
            x, y, z = _siege(0.449 + 0 * u, w if s > 0 else 1 - w, e=0.010)
            return x * 0 - 0.05 + (u - 0.5) * 0.040, y + s * 0.020, np.where(v < 0.08, 0.082, z)
        f.nappe(sangle, 1, _n(q, 5, 9), recto_verso=True)
    if d == 0:                                                                   # la boucle qui la retient
        f.matiere("laiton")
        for s in (-1, 1):
            x, y, z = _siege(0.449, 0.185 if s > 0 else 0.815, e=0.012)
            f.boite((-0.05, float(y) + s * 0.018, float(z)), (0.058, 0.014, 0.030), 0, fil="x")


def barque(f: Forge, q=1.0, lanternes=True):
    """Le Reviens-Vite en petit : coque de bois à proue enroulée, un mât, et ses vergues de lanternes."""
    d = f.detail
    m = _n(q, 5, 10)

    def coque(u, v, s=1):
        x = (u - 0.5) * 0.92
        w = 0.135 * np.maximum(0.02, 1 - np.abs(2 * u - 1) ** 2.4)
        fond = 0.03 + 0.10 * np.abs(2 * u - 1) ** 2.6
        bord = 0.17 + 0.10 * np.abs(2 * u - 1) ** 2.2
        return x, s * w * np.sin(v * math.pi / 2) ** 0.75, fond + (bord - fond) * (1 - np.cos(v * math.pi / 2)) ** 0.8
    f.matiere("bois_sombre", "#FFFFFF")
    f.nappe(lambda u, v: coque(1 - u, v, 1), 2 * m, _n(q, 3, 5), recto_verso=True)
    f.nappe(lambda u, v: coque(u, v, -1), 2 * m, _n(q, 3, 5), recto_verso=True)
    with fin(f, 1.8):
        f.matiere("laiton")
        for s in (-1, 1):
            t = np.linspace(0, 1, 2 * m if d == 0 else m)
            f.tube(np.stack(coque(t, 1.0, s), 1), 0.012, 4, bouts=False)
        t = np.linspace(0, 1, _n(q, 9, 18))                                      # la proue s'enroule comme une vague
        a = -0.6 + t * 5.2
        r = 0.085 * (1 - 0.72 * t)
        f.tube(np.vstack([[(0.43, 0, 0.16), (0.475, 0, 0.27)], np.stack([0.42 + r * np.cos(a), 0 * t, 0.33 + r * np.sin(a)], 1)]), np.concatenate([[0.026, 0.024], np.linspace(0.022, 0.008, len(t))]), _n(q, 4, 6), haut=(0, 1, 0))
    f.matiere("bois_sombre")
    f.tube([(0, 0, 0.06), (0, 0, 1.0)], [0.018, 0.008], _n(q, 4, 7))
    if d < 2:
        for z, w in ((0.44, 0.34), (0.64, 0.26), (0.82, 0.17)):
            f.tube([(-w, 0, z - 0.03), (0, 0, z + 0.03), (w, 0, z - 0.03)], [0.007, 0.012, 0.007], 4, lisse=6)
            if lanternes:
                for x in (-w * 0.92, w * 0.92) if z < 0.8 else (0.12,):
                    f.matiere("verre_chaud")
                    f.tour([(0, -0.105), (0.026, -0.095), (0.032, -0.055), (0.016, -0.030), (0, -0.02)], 6, (x, 0, z - 0.02), facettes=True)
                    f.matiere("bois_sombre")
        f.matiere("toile", "#C9503C")
        f.poser([[(0.0, 0, 0.995), (0.0, 0, 0.935), (0.17, 0.02, 0.965)]], [[(0, -1.0, 0)] * 3], [[(0, 0), (0, 0.1), (0.2, 0.05)]])


EMBLEMES = {"courrier": cor, "reviens_vite": barque, "banque": coquille, "logement": cle, "guilde": tresse, "marche": balance, "auberge": theiere, "ecurie": selle}
