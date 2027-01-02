"""Bâtons du Tisseur d'échos. Pied à 76 cm sous la prise, tête à 90 cm au-dessus, seconde main 36 cm plus haut."""
from __future__ import annotations

import math
from functools import partial

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .communs import TAU
from .epees import PENCHE, _loin
from .forge import ACIER, AMBRE, BLEU, CORDE, CU, CU_V, CUIR_BLEU, CUIR_NOIR, FER, IV, NACRE, VIOLET, collier, corail, fusee, ligature, lum, nacre_mat, queue, raccourci, reperes, virole
from .forge import manche as manche_

TETE = 57.0
Z = raccourci(TETE)
VUE = dict(az=-70, el=12, pose=[("y", 33), PENCHE], trapu=0.23, force=1.05)
OR = ("or_pale", M.orfevre, dict(graine=5))
NOIR = ("bois_noir", M.bois, dict(graine=4, clair=(0.095, 0.064, 0.045), sombre=(0.028, 0.017, 0.012)))
PRISES = ((-8.0, 8.0), (29.0, 43.0))
hampe = partial(manche_, Z=Z, bas=-73.0, r=1.42, prises=PRISES)


def fin_baton(o, foyer=(0, 0, 90), **k):
    reperes(o, pied_bas=(0, 0, -76), main_gauche=(0, 0, 36), foyer=foyer, **k)


def branche(pts, r0, r1, n=160, noeuds=0.10, graine=0, bout=0.6):
    """Bois rond et noueux qui suit une courbe et s'amincit."""
    c = F.courbe(np.asarray(pts, float), n if F.fin() else 26)
    g = np.random.default_rng(graine)
    no = g.uniform(0.08, 0.92, 5)
    r = lambda t: (r0 + (r1 - r0) * t) * (1 + noeuds * sum(np.exp(-((t - k) / 0.022) ** 2) for k in no)) * np.clip((1 - t) * 14 + bout, 0, 1) ** 0.5
    m = F.tube(c, r)
    if F.fin():
        m.gonfle(0.055 * fbm(m.v * (1, 1, 0.4), 0.8, 4, graine) - 0.07 * lisse(cretes(m.v * (1, 1, 0.22), 0.8, 3, graine + 1), 0.66, 0.90))
    return m


# ---- commun ---------------------------------------------------------------------------------------------------------
@recette("echo_staff", 176.0, **VUE)
def echo_staff(o):
    """Bâton d'Écho : commun. Une nervure d'Oréa qui se dédouble ; entre ses deux doigts, un éclat qui répète tout bas."""
    bois = ("bois_nervure", M.bois, dict(graine=9, clair=(0.33, 0.215, 0.118), sombre=(0.115, 0.062, 0.032)))
    hampe(o, haut=60.0, r=1.55, graine=21, matiere=bois, pied=FER, rel=None)
    o.ajoute("doigt_a", branche([(0.0, 0, 55.0), (-2.2, 0.3, 61.5), (-6.4, 0.2, 69.0), (-7.8, -0.4, 78.5), (-5.6, -0.3, 87.5), (-1.6, 0.2, 93.5), (1.6, 0.4, 94.6)], 1.60, 0.55, graine=3), bois, vif=50)
    o.ajoute("doigt_b", branche([(0.2, 0, 55.0), (2.6, -0.3, 62.0), (6.2, -0.2, 68.2), (7.2, 0.3, 76.0), (5.8, 0.6, 82.6), (6.8, 0.8, 87.0)], 1.45, 0.50, graine=5), bois, vif=50)
    o.ajoute("rejet", branche([(-7.4, -0.3, 73.5), (-9.8, 0.4, 77.5), (-10.8, 0.6, 81.8)], 0.66, 0.26, 60, graine=6), bois, vif=50)
    # l'éclat, mat, retenu par trois tours de corde
    from .ressources import cristal, echo_mat
    e = cristal(3.7, 17.5, 6, 4, 0.30)
    o.ajoute("eclat", e.tourne("y", 5).bouge(-0.6, 0, 65.0), ("echo_eteint", echo_mat, dict(graine=3, force=0.10)), vif=12)
    for k, (z, x0, x1) in enumerate(((68.6, -6.6, 6.4), (71.4, -7.3, 6.9), (77.6, -7.9, 7.1))):
        t = np.linspace(0, TAU, 160)
        # la corde passe derrière un doigt, devant l'éclat, derrière l'autre
        c = np.stack([(x0 + x1) / 2 + (x1 - x0) / 2 * 1.14 * np.cos(t), 3.0 * np.sin(t) * (0.55 + 0.45 * np.cos(t) ** 2) * (1.15 if k != 2 else 1.0), z + 0.9 * np.sin(t + k) * (1 if k % 2 else -1)], 1)
        o.ajoute(f"corde{k}", F.corde(c, 0.36, poils=0.10, graine=k), CORDE, vif=70)
    for k, dy in enumerate((-0.6, 0.7)):
        o.ajoute(f"bout{k}", F.corde(F.courbe([(7.4, -1.4, 71.6), (9.2, -1.9 + dy, 70.2), (9.7, -1.8 + dy, 66.0), (9.3 + dy, -1.6, 62.0 + k)], 60), 0.30, poils=0.14, graine=k + 7), CORDE, vif=70)
    fin_baton(o, foyer=(0, 0, 76))


# ---- peu commun ------------------------------------------------------------------------------------------------------
def _corail(graine=2, niveaux=4):
    """Buisson de corail en éventail : chaque branche se partage en deux ou trois, le bout reste rond."""
    g = np.random.default_rng(graine)
    br = []

    def pousse(p, d, L, r, n):
        d = d / np.linalg.norm(d)
        q = p + d * L * 0.5 + g.normal(0, 0.05, 3) * L
        b = p + d * L + np.array([0, 0, 0.10 * L])
        br.append((np.array([p, q, b]), r, r * (0.80 if n else 0.92), n))
        if n:
            k = 3 if n >= niveaux - 1 else 2
            for j in range(k):
                a = (j - (k - 1) / 2) * (0.92 if k == 2 else 0.74) + g.normal(0, 0.13)
                c, s = math.cos(a), math.sin(a)
                e = np.array([d[0] * c + d[2] * s, d[1] * 0.6 + g.normal(0, 0.17), -d[0] * s + d[2] * c])
                pousse(b, e, L * g.uniform(0.70, 0.86), r * 0.76, n - 1)
    pousse(np.array([0, 0, 57.0]), np.array([0.05, 0, 1.0]), 10.0, 2.05, niveaux)
    return br


@recette("coral_staff", 176.0, **VUE)
def coral_staff(o):
    """Bâton de Corail sourd : peu commun. Un corail qui n'arrête pas de chanter, emmailloté de feutre pour que les voisins dorment."""
    hampe(o, haut=61.0, graine=22, matiere=("bois_flotte", M.bois, dict(graine=6, clair=(0.245, 0.205, 0.165), sombre=(0.090, 0.070, 0.055))), prise=("corde", None), pied=CU)
    br = _corail()
    if F.fin():
        def f(p):
            d = np.full(p.shape[:-1], 1e9)
            for l, a, b, n in br:
                d = Q.union(d, Q.chaine(p, l, (a, (a + b) / 2, b), 0.4), 0.55 * a)
            return d
        P_ = np.concatenate([b[0] for b in br])
        m = Q.volume(f, P_.min(0) - 2.4, P_.max(0) + 2.4, pas=0.24, relief=lambda p: 0.10 * fbm(p, 0.9, 4, 3) - 0.05 * lisse(cellules(p, 0.62, 4)[0], 0.22, 0.08))
        dmin = np.full(len(m.v), 1e9)
        for l, a, b, n in br:
            if n == 0:
                dmin = np.minimum(dmin, np.linalg.norm(m.v - l[-1], axis=1))
        m.att["bout"] = np.clip(1.25 - dmin / 2.4, 0, 1)
    else:
        l = []
        for q, a, b, n in br:
            if n or F.ecart() < 0.2:
                l.append(F.tube(F.courbe(np.vstack([q[:1] - (q[1] - q[0]) * 0.15, q[1:]]), 8), lambda t, a=a, b=b: (a + (b - a) * t) * (np.clip((1 - t) * 5 + 0.45, 0, 1) if n == 0 else 1.0), n=max(3, 6 - (4 - n))))
        m = F.reunit(l)
        m.att["bout"] = np.zeros(len(m.v))
    o.ajoute("corail", m, ("corail", corail, dict(graine=3)), vif=60)
    # le feutre, enroulé puis noué ; un pan pend
    feutre = ("feutre_sourd", M.toile, dict(clair=(0.150, 0.190, 0.250), sombre=(0.045, 0.058, 0.088), maille=0.16, graine=5, voile=1.0, sale=0.4))

    def bande_(u, v):
        s = v * TAU * 3.1
        z = 56.5 + 11.0 * v + (u - 0.5) * 5.4
        r = 2.55 + 1.9 * lisse(z, 60, 69) + 0.34 * v + 0.22 * np.sin(s * 2.3 + u * 4) + 0.35 * np.abs(u - 0.5) ** 2 * 4 * 0.3
        return np.stack([r * 1.05 * np.cos(s), r * 0.95 * np.sin(s), z], -1)
    o.ajoute("feutre", F.epaissit(F.nappe(bande_, 40 if F.fin() else 2, 520 if F.fin() else 22), 0.28), feutre, vif=60)

    def pan(u, v):
        x = 3.7 + 2.4 * v + 0.9 * np.sin(v * 3.0 + 0.5) + (u - 0.5) * 4.6 * (0.55 + 0.45 * v)
        return np.stack([x, -2.6 - 1.3 * np.sin(v * 2.4) + 0.55 * np.sin(u * 6 + v * 3), 66.0 - 15.0 * v + 0.6 * np.sin(u * 5)], -1)
    o.ajoute("pan", F.epaissit(F.nappe(pan, 60 if F.fin() else 3, 160 if F.fin() else 6), 0.26), feutre, vif=60)
    collier(o, 56.0, 2.2, 2.5, 2.3, 0.45, CU, "cercle", 3)
    collier(o, 66.6, 1.5, 4.5, 4.1, 0.42, CU, "cercle_haut", 5)
    fin_baton(o, foyer=(0, 0, 86))


# ---- rare ---------------------------------------------------------------------------------------------------------------
@recette("choir_staff", 180.0, **VUE)
def choir_staff(o):
    """Bâton du Chœur : rare. Cinq tuyaux de cuivre verdi, cinq voix. La plus haute n'est pas la plus juste."""
    hampe(o, haut=60.5, graine=23, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=CU_V)
    tuy = ("cuivre_tuyau", M.cuivre, dict(graine=8, oxy=0.95, use=0.9))
    haut = (87.0, 95.5, 103.0, 92.0, 83.0)
    for k, h in enumerate(haut):
        x = (k - 2) * 4.55
        y = -0.55 * (1 - ((k - 2) / 2) ** 2) + 0.35
        r = 1.98 - 0.08 * abs(k - 2)
        z0 = 69.5
        ext = [(0.62, 0.0, "v"), (r * 0.98, 4.6, "v"), (r, 4.9), (r, h - z0 - 1.5), (r * 1.10, h - z0 - 1.2, "v"), (r * 1.12, h - z0 - 0.3, "v"), (r * 0.98, h - z0, "v"), (r * 0.80, h - z0 - 0.4), (r * 0.78, h - z0 - 5.0, "v"), (0, h - z0 - 5.2)]
        rel = lambda t, s, rr, z, k=k: 0.035 * fbm(np.stack([rr * np.cos(t), rr * np.sin(t), z], -1), 1.4, 4, 30 + k) - 0.55 * lisse(np.abs(((t + math.pi / 2 + math.pi) % TAU) - math.pi), 0.62, 0.50) * lisse(z, 5.0, 5.5) * lisse(z, 7.6, 6.9) * (rr > 0.9 * r)
        m = F.tour(ext, relief=rel)
        o.ajoute(f"tuyau{k}", m.bouge(x, y, z0), tuy, vif=50)
        # la lèvre et le souffle qui luit derrière
        a = np.linspace(-math.pi / 2 - 0.60, -math.pi / 2 + 0.60, 40)
        for zz, e in ((z0 + 7.75, 0.24), (z0 + 5.05, 0.20)):
            o.ajoute(f"levre{k}{int(zz * 10)}", F.tube(np.stack([x + r * 1.03 * np.cos(a), y + r * 1.03 * np.sin(a), 0 * a + zz], 1), lambda t, e=e: e * (1 - 0.6 * np.abs(2 * t - 1) ** 3)), tuy, vif=60)
        o.ajoute(f"souffle{k}", F.tube(np.stack([x + r * 0.92 * np.cos(a * 0.82 - 0.283), y + r * 0.92 * np.sin(a * 0.82 - 0.283), 0 * a + z0 + 6.35], 1), 0.52, aplati=1.7, haut=(0, 0, 1)), lum("souffle", VERT_DOUX, 3.4), vif=80)
        # le pied du tuyau rejoint la hampe
        o.ajoute(f"pied{k}", F.tube(F.courbe([(0.55 * (k - 2) * 0.7, 0.2, 59.0), (x * 0.42, y * 0.6, 64.0), (x * 0.92, y, 67.4), (x, y, 70.4)], 50), lambda t: 0.62 + 0.10 * np.sin(np.pi * t)), tuy, vif=60)
    # deux bandes tiennent le rang
    for k, (z, e) in enumerate(((72.3, 0.62), (80.9, 0.50))):
        t = np.linspace(0, TAU, 220, endpoint=False)
        s = (np.abs(np.cos(t)) ** 6 + np.abs(np.sin(t)) ** 6) ** (-1 / 6)
        c = np.stack([11.35 * s * np.cos(t), 2.55 * s * np.sin(t) - 0.45 * (1 - np.clip(np.abs(11.35 * s * np.cos(t)) / 11, 0, 1) ** 2), z + 0 * t], 1)
        o.ajoute(f"bande{k}", F.tube(c, e, ferme=True, aplati=0.45, haut=(0, 0, 1), section=F.carre(4)), CU_V, vif=50)
    collier(o, 60.0, 3.2, 2.3, 2.1, 0.55, CU_V, "douille", 3)
    virole(o, 56.6, 0.9, 1.55, 0.86, 0.36, CU_V, "jonc", 2)
    fin_baton(o, foyer=(0, 0, 90), lueur=VERT_DOUX["couleur"])


VERT_DOUX = dict(couleur=(0.10, 0.80, 0.62), coeur=(0.50, 1.0, 0.86))


@recette("lamp_staff", 180.0, **dict(VUE, pose=[("y", 26), PENCHE]))
def lamp_staff(o):
    """Bâton des Lampes : rare. Trois lampes basses à la crosse. Les gens de la Galerie en éteignaient une par absent."""
    # la hampe et sa crosse ne font qu'une pièce de bois
    hampe(o, haut=58.0, graine=24, matiere=NOIR, prise=("cuir", CUIR_NOIR), pied=CU_V)
    cr = F.courbe([(0, 0, 55.0), (-0.6, 0, 66.0), (-1.6, 0, 78.0), (0.2, 0, 90.0), (6.6, 0, 98.6), (15.4, 0, 99.0), (21.6, 0, 92.6), (20.6, 0, 86.4), (16.6, 0, 86.2), (15.4, 0, 90.2)], 300)
    m = F.tube(cr, lambda t: 1.95 - 1.05 * t ** 1.2, haut=(0, 1, 0), aplati=1.08)
    if F.fin():
        m.gonfle(0.05 * fbm(m.v, 1.0, 4, 3) - 0.06 * lisse(cretes(m.v, 1.1, 3, 4), 0.68, 0.90))
    o.ajoute("crosse", m, NOIR, vif=50)
    # une veine de cuivre verdi court sur le dos de la crosse
    T_, N_, B_ = F.reperes(cr, haut=(0, 1, 0))
    dos = cr - np.cross(T_, [0, 1.0, 0]) * (1.95 - 1.05 * np.linspace(0, 1, 300)[:, None] ** 1.2) * 0.93
    o.ajoute("veine", F.tube(dos[14:-24:2], lambda t: 0.42 * np.clip(np.minimum(t, 1 - t) * 12, 0.2, 1) ** 0.5), CU_V, vif=60)
    verre_ = ("verre_lampe", M.verre, dict(teinte=(0.99, 0.95, 0.88), onde=0.3, sale=0.3, graine=5))
    for k, (u, L, s) in enumerate(((0.560, 4.0, 1.38), (0.735, 9.0, 1.62), (0.985, 7.0, 1.24))):
        p = cr[int(u * 299)] - [0, 0, 1.0]
        pend = np.array([p[0], p[1], p[2] - L])
        avant = len(o.pieces)
        # anneau, chaîne
        n = max(2, int(L / 1.55))
        ma = []
        for j in range(n):
            t = np.linspace(0, TAU, 60, endpoint=False)
            z = p[2] - (j + 0.5) * L / n
            ma.append(F.tube(np.stack([0.42 * np.cos(t), 0 * t, (L / n * 0.66) * np.sin(t)], 1), 0.15, ferme=True, haut=(0, 1, 0), n=None if F.fin() else 3).tourne("z", 90 * (j % 2)).bouge(p[0], p[1], z))
        o.ajoute(f"chaine{k}", F.reunit(ma), CU_V, vif=60)
        # la lampe : toit, trois montants, coupelle, verre, flamme
        toit = F.tour([(0, 0.9), (0.45, 0.8), (0.6, 0.1), (2.1, -1.1), (2.45, -1.5, "v"), (2.3, -1.75, "v"), (0, -1.5)], relief=lambda t, s_, r, z: 0.10 * np.cos(6 * t) * (r > 1.2))
        coup = F.tour([(0, -7.3), (0.5, -7.2), (0.7, -6.6), (1.9, -6.2), (2.2, -5.6, "v"), (2.05, -5.4, "v"), (0, -5.5)])
        o.ajoute(f"toit{k}", toit.taille(s).bouge(*pend), CU_V, vif=40)
        o.ajoute(f"coupelle{k}", coup.taille(s).bouge(*pend), CU_V, vif=40)
        mo = []
        for j in range(3):
            a = TAU * (j + 0.25) / 3
            c = F.courbe([(1.95 * math.cos(a), 1.95 * math.sin(a), -1.5), (2.45 * math.cos(a), 2.45 * math.sin(a), -3.5), (1.95 * math.cos(a), 1.95 * math.sin(a), -5.6)], 40)
            mo.append(F.tube(c, 0.24, n=None if F.fin() else 3))
        o.ajoute(f"montants{k}", F.reunit(mo).taille(s).bouge(*pend), CU_V, vif=60)
        dehors_ = [(0.0, -5.3), (1.35, -5.2), (1.85, -3.6), (1.45, -1.9)]
        v = F.tour(dehors_ + ([(1.30, -1.9), (1.68, -3.6), (1.22, -5.05), (0, -5.12)] if F.fin() else []))
        o.ajoute(f"verre{k}", v.taille(s).bouge(*pend), verre_, vif=60, flotte=True)
        fl = F.tour([(0, -5.1), (0.95, -4.7), (1.22, -3.9), (0.80, -2.8), (0, -1.8)])
        o.ajoute(f"flamme{k}", fl.taille(s).bouge(*pend), lum("flamme_basse", AMBRE, 11.0 if k != 2 else 7.0), vif=80, flotte=True)
        if F.icone():                                  # l'image penche le bâton : les lampes, elles, pendent droit
            for q in o.pieces[avant:]:
                q.m.tourne("y", -26, p)
    collier(o, 57.0, 2.6, 2.15, 2.0, 0.5, CU_V, "douille", 4)
    fin_baton(o, foyer=(12, 0, 78), lueur=AMBRE["couleur"])


# ---- épique --------------------------------------------------------------------------------------------------------------
@recette("tidal_memory", 178.0, **VUE)
def tidal_memory(o):
    """Mémoire des Marées : épique. Une coquille de nacre qui n'a jamais rendu son eau. Quand on l'incline, la marée descend dedans."""
    hampe(o, haut=61.0, graine=25, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=IV)
    cx, cz = 0.5, 80.5
    tours, a0 = 2.55, 0.85
    th1 = tours * TAU
    b = math.log(11.0 / a0) / th1
    phase = -0.62                                     # l'ouverture regarde en haut à droite
    R = lambda t: a0 * np.exp(b * t)

    def coq(u, v):
        t = v * th1
        r = R(t)
        k = 0.575 * r                                 # la spire touche la précédente
        a = u * TAU
        sect = 1 + 0.035 * np.cos(a * 2)
        rr = r + k * np.cos(a) * sect
        an = t + phase - th1
        return np.stack([cx + rr * np.cos(an), 0.86 * k * np.sin(a) * sect, cz + rr * np.sin(an)], -1)
    m = F.nappe(coq, 90 if F.fin() else (9 if F.ecart() < 0.2 else 6), 620 if F.fin() else (34 if F.ecart() < 0.2 else 20), ferme_u=True)
    if F.fin():
        n = m.normales()
        t = m.att["v"] * th1
        m.v += n * (0.085 * np.sin(t * 24) * np.clip(t / 9, 0.1, 1) + 0.10 * fbm(m.v, 1.6, 4, 5))[:, None]
    if (m.normales()[:, 1] * m.v[:, 1]).mean() < 0:
        m.retourne()
    m.att["tour_"] = m.att["v"] * tours
    o.ajoute("coquille", m, ("nacre_coquille", _coquille, dict(graine=6)), vif=60)
    # l'eau, retenue à l'ouverture
    an = phase
    rb, kb = R(th1), 0.575 * R(th1)
    t = np.linspace(0, TAU, 90 if F.fin() else 10, endpoint=False)
    c0 = np.array([cx + rb * math.cos(an), 0, cz + rb * math.sin(an)])
    e1, e3 = np.array([math.cos(an), 0, math.sin(an)]), np.array([-math.sin(an), 0, math.cos(an)])
    prof = F.tour([(0, 1.25), (kb * 0.55, 1.0), (kb * 0.86, 0.35, "v"), (kb * 0.80, -2.6), (0, -3.4)], section=lambda a: 1 / np.sqrt(np.cos(a) ** 2 + (np.sin(a) / 0.86) ** 2), relief=lambda a, s, r, z: 0.16 * np.sin(r * 2.1 + 0.6) * (z > 0.3))
    RM = np.stack([e1, [0, 1.0, 0], e3], 1)
    if np.linalg.det(RM) < 0:
        RM = np.stack([e1, [0, -1.0, 0], e3], 1)
    o.ajoute("eau", prof.matrice(RM, c0), ("eau_gardee", _eau, dict(graine=4)), vif=70, flotte=True)
    # lèvre d'ivoire autour de l'ouverture
    l = np.stack([(kb * 1.03) * np.cos(t), 0.86 * kb * 1.03 * np.sin(t), 0 * t], 1) @ RM.T + c0
    o.ajoute("levre", F.tube(l, 0.62, ferme=True), IV, vif=60)
    # griffes d'ivoire et anneau rompu
    for k, (x, y) in enumerate(((-4.6, 2.1), (-4.6, -2.1), (4.4, 2.0), (4.4, -2.0))):
        q = F.courbe([(0.16 * x, 0.4 * y, 58.0), (0.75 * x, 0.95 * y, 62.6), (1.15 * x, 1.55 * y, 68.2), (1.02 * x, 1.75 * y, 73.2 - 0.6 * (x > 0))], 60)
        o.ajoute(f"griffe{k}", F.tube(q, lambda t: 0.92 * (1 - 0.80 * t ** 1.4)), IV, vif=60)
    a = np.linspace(math.radians(-58), math.radians(222), 260)
    o.ajoute("anneau", F.tube(np.stack([cx + 17.4 * np.cos(a), 0 * a, cz + 17.4 * np.sin(a)], 1), lambda t: 0.74 * np.clip(np.minimum(t, 1 - t) * 26, 0.45, 1) ** 0.6, haut=(0, 1, 0), aplati=0.8), CU_V, vif=60)
    for k, d in enumerate((-58, 222)):
        p = np.array([cx + 17.4 * math.cos(math.radians(d)), 0, cz + 17.4 * math.sin(math.radians(d))])
        o.ajoute(f"embout{k}", F.boule((1.05, 1.05, 1.05), centre=p), IV, vif=60)
    for k, d in enumerate((-40, 204)):
        p = np.array([cx + 17.0 * math.cos(math.radians(d)), 0, cz + 17.0 * math.sin(math.radians(d))])
        o.ajoute(f"bras{k}", F.tube(F.courbe([(0.4 if d < 0 else -0.4, 0, 60.0), (p[0] * 0.55, 0, 62.4), p], 50), lambda t: 0.80 - 0.30 * t), CU_V, vif=60)
    collier(o, 59.0, 3.0, 2.3, 2.1, 0.6, IV, "douille", 3)
    fin_baton(o, foyer=tuple(c0), lueur=BLEU["couleur"])


def _coquille(g, graine=0):
    """Nacre de nautile : irisée au bord, zébrée d'indigo comme une carte des marées."""
    p = g.pos()
    r = nacre_mat(g, graine, a=(0.36, 0.44, 0.47), b=(0.50, 0.38, 0.42), lignes=1.4)
    t, u = g.att("tour_"), g.att("u")
    n = g.bruit3(p, 2.6, 3, graine + 3)
    bas = (u * 6.2832).cos()                                  # 1 sur le dos de la spire, -1 au creux
    z = ((t * 6.2832 * 6.0 + n.x * 1.5 + bas * 1.5).sin() * 0.5 + 0.5).lisse(0.50, 0.64) * bas.lisse(-0.75, 0.10) * t.lisse(2.45, 1.90) * t.lisse(0.25, 0.6)
    r["couleur"] = g.mel(r["couleur"], g.mel((0.018, 0.048, 0.090), (0.040, 0.120, 0.150), n.y + 0.5), z * 0.92)
    r["rug"] = 0.16
    return r


def _eau(g, graine=0):
    p = g.pos()
    v = g.bruit(p, 2.0, 4, 0.55, 0.8, graine)
    k = g.cellules(p + g.bruit3(p, 1.5, 2, graine) * 0.8, 1.7, "DISTANCE_TO_EDGE").lisse(0.16, 0.02)
    c = g.mel((0.004, 0.060, 0.190), (0.030, 0.26, 0.52), v)
    return dict(couleur=c, rug=0.04, lueur=g.mel(c, (0.30, 0.78, 1.0), k * 0.75), force=1.7, relief=(v - 0.5) * 0.12, vernis=1.0, vernis_rug=0.03)


@recette("struck_sentence", 184.0, **dict(VUE, trapu=0.15))
def struck_sentence(o):
    """La Phrase rayée : épique. Une plume géante ; sur sa lame d'ivoire, le Greffier a rayé la même phrase tous les soirs."""
    hampe(o, haut=60.5, graine=26, matiere=NOIR, prise=("cuir", CUIR_NOIR), pied=IV)
    # la plume : deux becs séparés par une fente, un œil
    pts = [(-3.0, 60, 1), (-3.8, 66), (-8.6, 72.8), (-9.9, 81.0), (-7.0, 91.0), (-2.6, 101.0), (0.0, 109.0, 1), (2.6, 101.0), (7.0, 91.0), (9.9, 81.0), (8.6, 72.8), (3.8, 66), (3.0, 60, 1)]
    oeil = [(0 + 1.35 * math.cos(t), 86.2 + 1.9 * math.sin(t)) for t in np.linspace(0, TAU, 16, endpoint=False)]
    fente = np.stack([0 * np.linspace(0, 1, 40), np.linspace(88.2, 108.6, 40)], 1)
    c = P.Contour(P.trace(pts, 0.14), P.trace(oeil, 0.12))
    cr = lambda x, z: -0.055 * x ** 2 * lisse(z, 108, 92)               # la plume est creusée comme une vraie
    h = lambda d, x, z: 0.72 * np.clip(d / 0.9, 0, 1) ** 0.8 * (1 - 0.35 * lisse(z, 84, 108))
    m = P.plaque(c, h, lignes=(0.9, 1.5), aretes=(fente,), relief=lambda x, z, d, k: -0.55 * np.exp(-(x / 0.13) ** 2) * lisse(z, 87.6, 88.6) + 0.10 * np.exp(-((d - 2.3) / 0.16) ** 2) + P.battu(3, 1.8, 0.015, 0.003)(x, z, d, k), fond=lambda x, z: -cr(x, z) * 0.55)
    o.ajoute("plume", m, ("acier_plume", ACIER()[1], dict(graine=71, fil=1.7, rouille=0.0, use=0.5, plat=((0.030, 0.026, 0.052), (0.105, 0.092, 0.150)), vif=(0.74, 0.70, 0.80))), vif=26)
    # la tablette d'ivoire, sur les deux faces, et ses lignes rayées
    li = [(75.2, 6.2), (77.7, 7.0), (80.2, 7.3), (82.7, 6.9)]
    for f in (-1, 1):
        t = P.plaque(P.trace([(-6.4, 73.0, 1), (-7.7, 78.5), (-6.8, 84.6, 1), (-3.1, 83.7), (0, 82.9), (3.1, 83.7), (6.8, 84.6, 1), (7.7, 78.5), (6.4, 73.0, 1), (0, 72.2)], 0.14), lambda d, x, z: 0.46 * np.clip(d / 0.4, 0, 1) ** 0.6, lignes=(0.4,),
                     relief=lambda x, z, d, k: sum(-0.13 * np.exp(-((z - zz - 0.10 * np.sin(x * 5 + zz)) / 0.34) ** 4) * (np.sin(x * 4.3 + zz * 7) + 0.55 * np.sin(x * 9.7 + zz) > -0.35) * (np.abs(x) < w - 0.7) for zz, w in li) * (d > 0.5), fond=lambda x, z, f=f: f * 1.02 + 0 * x - cr(x, z) * 0.55)
        o.ajoute(f"tablette{f}", t, ("ivoire_ecrit", _ecrit, dict(graine=4)), vif=40)
        for k, (zz, w) in enumerate(li):
            x = np.linspace(-w + 0.4, w - 0.4 - (1.6 if k == 3 else 0), 50)
            y = f * (1.02 + 0.46 + 0.10) - cr(x, zz) * 0.55
            q = np.stack([x, y, zz + 0.10 * np.sin(x * 1.7 + k) + 0.05 * x], 1)
            # la rature est une barre d'encre ; la lumière passe dessous, comme si le mot insistait
            o.ajoute(f"rature{f}{k}", F.tube(q, lambda t: 0.52 * np.clip(np.minimum(t, 1 - t) * 12, 0.25, 1), aplati=0.45, haut=(0, 0, 1)), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.08)), vif=80)
            o.ajoute(f"dessous{f}{k}", F.tube(q[2:-2] + [0, -f * 0.04, -0.66], lambda t: 0.24 * np.clip(np.minimum(t, 1 - t) * 9, 0.12, 1), aplati=0.6, haut=(0, 0, 1)), lum("rature", VIOLET, 6.4), vif=80)
    # une goutte d'encre pend au bec, sans tomber
    o.ajoute("goutte", F.tour([(0, 0), (0.85, 0.6), (1.0, 1.5), (0.55, 2.8), (0, 4.2)][::1]).tourne("x", 180).bouge(0, 0, 116.0), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.08)), vif=70, flotte=True)
    # monture d'ivoire et bague
    queue(o, 57.4, 66.4, 3.6, 0.72, IV, "monture", profil=[(0.42, 0.0, "v"), (0.70, 0.02), (0.76, 0.22), (0.58, 0.36), (0.66, 0.52), (1.0, 0.78), (1.02, 0.98, "v"), (0, 1.0)])
    virole(o, 56.4, 1.2, 1.5, 0.84, 0.42, CU_V, "bague", 3)
    fin_baton(o, foyer=(0, 0, 79), lueur=VIOLET["couleur"])


def _ecrit(g, graine=0):
    r = M.ivoire(g, graine, clair=(0.66, 0.62, 0.54), sombre=(0.36, 0.32, 0.26))
    k = g.att("occ").lisse(0.80, 0.55) * g.att("d").lisse(0.35, 0.6)
    r["couleur"] = g.mel(r["couleur"], (0.030, 0.022, 0.030), k * 0.95)
    return r


# ---- légendaire --------------------------------------------------------------------------------------------------------
@recette("eight_centuries", 184.0, **dict(VUE, el=17))
def eight_centuries(o):
    """Huit Siècles : légendaire. Un anneau par siècle sans arrêt. Ils tournent encore, chacun à sa vitesse, autour d'un fil de lumière."""
    hampe(o, haut=58.0, graine=27, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=OR)
    ray = (5.2, 7.9, 10.0, 11.2, 11.0, 9.6, 7.3, 4.6)
    mats = [("siecle_pierre", M.fer, dict(graine=2, rouille=0.0)), ("siecle_rouille", M.fer, dict(graine=5, rouille=1.0)), ("siecle_vert", M.cuivre, dict(graine=6, oxy=1.15)), ("siecle_cuivre", M.cuivre, dict(graine=8, oxy=0.15)),
            ("siecle_bois", M.bois, dict(graine=9, clair=(0.26, 0.150, 0.075), sombre=(0.085, 0.042, 0.021))), ("siecle_ivoire", M.ivoire, dict(graine=3)), ("siecle_nacre", nacre_mat, dict(graine=6)), OR]
    g = np.random.default_rng(12)
    axes_ = []
    for k, (r, mt) in enumerate(zip(ray, mats)):
        z = 66.0 + 4.55 * k
        t = np.linspace(0, TAU, 260, endpoint=False)
        w = 1.12 - 0.05 * abs(k - 3.5)
        c = np.stack([r * np.cos(t), r * np.sin(t), 0 * t], 1)
        m = F.tube(c, w, ferme=True, section=F.carre(4.5), aplati=0.42, haut=(0, 0, 1), n=None if F.fin() else 4)
        if F.fin():
            an = np.arctan2(m.v[:, 1], m.v[:, 0])
            q = np.stack([np.cos(an) * r, np.sin(an) * r, m.v[:, 2] * 1.0], 1)
            m.gonfle(0.05 * fbm(m.v, 1.0, 4, k) - (0.16 - 0.018 * k) * lisse(cretes(m.v, 1.6, 4, k + 9), 0.60, 0.88) - 0.09 * (np.abs(np.sin(an * (9 + k))) < 0.06) * (np.abs(m.v[:, 2]) < w))
        a, b = g.uniform(-15, 15), g.uniform(-11, 11)
        o.ajoute(f"siecle{k}", m.tourne("x", a).tourne("y", b).bouge(0, 0, z), mt, vif=50, flotte=True)
        axes_.append(dict(piece=f"siecle{k}", centre=[0, 0, round(z, 2)], axe=[0, 0, 1], tour_s=round(9 + 3.7 * k, 1)))
    o.ajoute("fil", F.tube(np.stack([0 * np.linspace(0, 1, 60), 0 * np.linspace(0, 1, 60), np.linspace(60.5, 103.0, 60)], 1), lambda t: 0.62 * np.clip(np.minimum(t * 5, (1 - t) * 1.6), 0.06, 1) ** 0.8), lum("fil_siecles", AMBRE, 4.2), vif=80, flotte=True)
    # trois doigts d'or pâle, trois lignes de marée
    for k in range(3):
        a = TAU * (k + 0.30) / 3
        d = np.array([math.cos(a), math.sin(a), 0])
        q = F.courbe([d * 0.9 + [0, 0, 54.0], d * 2.2 + [0, 0, 57.4], d * 3.4 + [0, 0, 60.0], d * 2.6 + [0, 0, 63.2]], 50)
        o.ajoute(f"doigt{k}", F.tube(q, lambda t: 0.95 * (1 - 0.72 * t)), OR, vif=60)
        collier(o, 55.6 - 1.75 * k, 1.05 - 0.2 * k, 2.0 - 0.07 * k, 1.85 - 0.06 * k, 0.36, OR, f"maree{k}", k + 4)
    fin_baton(o, foyer=(0, 0, 82), lueur=AMBRE["couleur"], axe_flottant=dict(pieces=axes_))


def plume_oie(L, W, creux=0.9, graine=0, entailles=3):
    """Plume à écrire : barbes en deux moitiés, entaillées, autour d'un tuyau taillé. Debout, le tuyau en bas, face vers -y."""
    g = np.random.default_rng(graine)
    n = 90
    s = np.linspace(0, 1, n)
    prof = lambda s, k: W / 2 * k * np.sin(np.pi * np.clip(s, 0, 1) ** 0.62) ** 0.62 * (1 - 0.28 * s)
    g0, d0 = prof(s, 0.72), prof(s, 1.18)
    for q, k in ((g0, 0), (d0, 1)):
        for c in g.uniform(0.22, 0.88, entailles):
            i = int(c * n)
            for j in range(i, min(n, i + 5)):
                q[j] *= 0.42 + 0.13 * (j - i)
    b = np.concatenate([np.stack([d0, s * L], 1), np.stack([-g0, s * L], 1)[::-1]])
    b = b[np.concatenate([[True], np.linalg.norm(np.diff(b, axis=0), axis=1) > 1e-3])]
    m = P.plaque(P.Contour(F.reechantillonne(np.column_stack([np.vstack([b, b[:1]]), np.zeros(len(b) + 1)]), max(60, int(3.0 * L / 0.16)))[:-1, :2]), lambda d, x, z: 0.10 * np.clip(d / 0.3, 0, 1) + 0.045, aretes=(np.stack([0 * s[4:-4], s[4:-4] * L], 1),),
                 relief=lambda x, z, d, k: 0.030 * np.sin((z - np.abs(x) * 1.15) * 13.0) - 0.05 * lisse(cretes(np.stack([x * 0.2, 0 * x, z - np.abs(x) * 1.15], -1), 0.9, 2, graine), 0.80, 0.95), tranche=0.05)
    m.deforme(lambda v: v + np.stack([0 * v[:, 0], 0.30 * np.abs(v[:, 0]) ** 1.25 * 0.8, 0 * v[:, 0]], 1))
    t = F.tube(np.stack([0 * s, 0 * s - 0.02, -0.34 * L + s * 1.30 * L], 1), lambda u: 0.34 * (1 - 0.80 * u) * np.clip(u * 9 + 0.12, 0, 1), n=None if F.fin() else 4)
    f = lambda v: v + np.stack([0 * v[:, 0], creux * ((v[:, 2] + 0.34 * L) / L) ** 2, 0 * v[:, 0]], 1)
    return m.deforme(f), t.deforme(f)


def barbes(g, graine=0, clair=(0.70, 0.67, 0.60), sombre=(0.30, 0.27, 0.23), rayures=0.0):
    p = g.pos()
    v = g.bruit(p, 1.2, 4, 0.6, 0.2, graine)
    c = g.mel(sombre, clair, (v * 0.8 + g.att("occ") * 0.45 - 0.05).borne(0, 1))
    if rayures:
        c = g.mel(c, tuple(x * 0.35 for x in sombre), ((g.att("d") * 0.0 + g.bruit(p * (0.3, 0.3, 1.4), 1.8, 3, 0.5, 0, graine + 2)).lisse(0.50, 0.60)) * rayures)
    return dict(couleur=c, rug=0.62, sss=0.10, sss_rayon=0.06, voile=0.35, voile_teinte=clair)


@recette("ninth_hand", 184.0, **dict(VUE, el=14))
def ninth_hand(o):
    """Neuvième Écriture : légendaire. Huit plumes, les huit écritures de l'an un. La neuvième est une plume d'enfant, et elle écrit toujours."""
    hampe(o, haut=60.0, graine=28, matiere=NOIR, prise=("cuir", CUIR_BLEU), pied=OR)
    tons = (((0.66, 0.63, 0.57), (0.30, 0.27, 0.23), 0.0), ((0.215, 0.125, 0.066), (0.064, 0.034, 0.020), 0.5), ((0.120, 0.130, 0.160), (0.030, 0.034, 0.048), 0.0), ((0.50, 0.42, 0.30), (0.20, 0.145, 0.085), 0.7),
            ((0.090, 0.155, 0.170), (0.022, 0.044, 0.056), 0.0), ((0.60, 0.55, 0.47), (0.25, 0.20, 0.16), 0.8), ((0.300, 0.110, 0.055), (0.085, 0.028, 0.016), 0.0), ((0.36, 0.36, 0.38), (0.12, 0.12, 0.135), 0.4))
    for k, (cl, so, ra) in enumerate(tons):
        # un éventail en deux rangs : chaque plume se voit entière, de face comme de dos
        inc = -56.0 + 16.0 * k
        L = 27.5 - 0.0016 * inc ** 2 - 1.4 * (k % 2)
        pl, tu = plume_oie(L, 7.0, 2.6 if k % 2 else 3.6, graine=k, entailles=2 + k % 3)
        for n, m, mt in (("barbes", pl, (f"barbes{k}", barbes, dict(graine=k, clair=cl, sombre=so, rayures=ra))), ("tuyau", tu, ("tuyau_plume", M.ivoire, dict(graine=5, clair=(0.60, 0.52, 0.38), sombre=(0.30, 0.235, 0.15))))):
            m = m.tourne("z", 180 if inc < 0 else 0) if n == "barbes" and inc < 0 else m
            if n == "barbes" and inc < 0:
                m.v[:, 1] *= -1
                m.retourne()
            m = m.tourne("x", 7.0 if k % 2 else -9.0).bouge(0, 1.5 if k % 2 else -0.7, 9.0).tourne("y", inc).bouge(0, 0, 63.4)
            o.ajoute(f"{n}{k}", m, mt, vif=50)
    # l'encrier : une coupe d'or pâle à huit trous, trois lignes de marée
    o.ajoute("encrier", F.tour([(0, 58.0), (1.9, 58.0, "v"), (2.0, 59.6), (3.0, 60.8), (5.0, 62.2), (5.7, 64.2), (5.2, 66.0), (5.35, 66.5, "v"), (4.8, 66.7, "v"), (4.4, 65.6), (0, 65.2)], relief=lambda t, s, r, z: -0.10 * np.exp(-(((z - 63.0 - 0.28 * np.sin(3 * t)) % 1.05 - 0.5) / 0.13) ** 2) * (z > 61.8) * (z < 65.4) * (r > 4.4)), OR, vif=40)
    o.ajoute("encre", F.tour([(0, 65.55), (4.6, 65.5, "v"), (4.6, 65.2), (0, 65.0)]), ("encre_noire", M.uni, dict(couleur=(0.016, 0.012, 0.030), rug=0.06)), vif=60, flotte=True)
    for k in range(3):
        collier(o, 56.8 - 1.75 * k, 1.05 - 0.2 * k, 2.0 - 0.07 * k, 1.85 - 0.06 * k, 0.36, OR, f"maree{k}", k + 4)
    # la neuvième, petite, droite, qui flotte et qui éclaire
    pl, tu = plume_oie(15.0, 4.9, 1.2, graine=31, entailles=1)
    for n, m in (("neuvieme", pl), ("neuvieme_tuyau", tu)):
        o.ajoute(n, m.tourne("y", 7).bouge(-0.6, -6.6, 77.0), lum("neuvieme", AMBRE, 1.9) if n == "neuvieme" else lum("neuvieme_tuyau", AMBRE, 4.2), vif=50, flotte=True)
    q = F.courbe([(-1.3, -6.5, 71.6), (0.5, -6.6, 70.4), (-1.6, -6.0, 69.2), (0.8, -5.0, 68.4), (-0.6, -3.6, 67.6), (0.2, -2.0, 66.4)], 90)
    o.ajoute("trait", F.tube(q, lambda t: 0.26 * (1 - 0.7 * t)), lum("trait_vif", AMBRE, 3.0), vif=80, flotte=True)
    fin_baton(o, foyer=(0, -6.6, 84), lueur=AMBRE["couleur"], axe_flottant=dict(piece="neuvieme", avec=["neuvieme_tuyau"], centre=[0, -6.6, 84], axe=[0, 0, 1], genre="flotte"))
