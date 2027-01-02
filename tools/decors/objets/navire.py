"""Les embarcations du quai."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, objet
from ..formes import courbe, joint, unit
from ..pieces import nervure_section, rect


class Coque:
    """Forme d'une barque à deux pointes : demi-largeur, quille et bord en fonction de la position s de -1 (poupe) à 1 (proue)."""

    def __init__(self, L=3.5, B=1.26, H=0.50, virures=6, rondeur=2.5):
        """`virures` : planches par côté ; `rondeur` : 2,5 pour une barque fine, 6 pour un chaland presque carré."""
        self.L, self.B, self.H, self.virures, self.rondeur = L, B, H, virures, rondeur

    def largeur(self, s):
        return self.B / 2 * np.clip(1 - np.abs(s) ** self.rondeur, 0, 1) ** 0.82 * (1 - 0.06 * s)

    def quille(self, s):
        return 0.055 + 0.13 * np.abs(s) ** 4.0

    def bord(self, s):
        return self.H + 0.20 * s ** 2 + 0.05 * s + 0.05 * np.clip(s, 0, 1) ** 3

    def point(self, s, g):
        """Point de la carène ; g va de 0 (quille) à 1 (plat-bord)."""
        s, g = np.broadcast_arrays(np.asarray(s, float), np.asarray(g, float))
        w = 0.85 * np.abs(s) ** 1.6
        t = g * math.pi / 2
        y = self.largeur(s) * ((1 - w) * np.sin(t) ** 0.88 + w * g)
        z = self.quille(s) + (self.bord(s) - self.quille(s)) * ((1 - w) * (1 - np.cos(t)) ** 1.05 + w * g)
        return np.stack([s * self.L / 2 * (1 - 0.035 * (1 - g) * np.abs(s) ** 3), y, z], -1)

    def normale(self, s, g):
        e = 1e-3
        a = self.point(np.clip(s + e, -0.999, 0.999), g) - self.point(np.clip(s - e, -0.999, 0.999), g)
        b = self.point(s, np.clip(g + e, 0, 1)) - self.point(s, np.clip(g - e, 0, 1))
        n = unit(np.cross(b, a))
        return np.where(n[..., 1:2] < 0, -n, n)


def virure(A, C, k, cote, sorte, ep=0.021, n=23):
    """Une virure de bordé à clin : elle recouvre celle du dessous et sa rive basse fait une ombre."""
    s = np.sin(np.linspace(-1, 1, n) * math.pi / 2) * 0.996
    g = np.linspace(k / C.virures - (0.022 if k else 0.0), (k + 1) / C.virures, 4)
    S, G = np.meshgrid(s, g, indexing="ij")
    P, N = C.point(S, G), C.normale(S, G)
    f = np.linspace(1, 0, 4)[None, :, None] * (1.0 if k else 0.0) * np.clip((1 - np.abs(S[..., None])) / 0.12, 0, 1)      # les abouts rentrent dans la râblure
    dedans, dehors = P + N * ep * f, P + N * ep * (1 + f)
    if cote < 0:
        dedans, dehors = dedans * [1, -1, 1], dehors * [1, -1, 1]
    larg = max(0.15, 0.78 * math.hypot(C.B / 2, C.H) / C.virures * 1.25)
    zone = A.face_bois(larg, sorte)
    u = s * C.L / 2
    T = A.u()
    m = [_peau(A, dehors, zone, u, T, cote), _peau(A, dedans, A.face_bois(larg, "brut"), u, T, -cote)]
    bas = np.stack([dehors[:, 0], dedans[:, 0]], 1)
    m.append(_peau(A, bas, "Bois:chant1", u, T, 0, bas=True))
    return joint(m, False)


def _peau(A, P, zone, u, teinte, cote, bas=False):
    """Une face de bordage, tournée du bon côté."""
    from dataclasses import replace
    m = A.nappe(P, [zone], u, teinte=teinte)
    voulu = np.array([0, 0, -1.0]) if bas else np.array([0, float(cote), -0.25 * abs(cote)])
    if (m.n @ voulu).mean() < 0:
        m = replace(m, n=-m.n, t=m.t[:, ::-1])
    return m


def coque(A, C, interieur=True):
    r = []
    for cote in (-1, 1):
        for k in range(C.virures):
            sorte = "indigo" if k == C.virures - 1 else "ivoire" if k == C.virures - 2 else "brut"
            m = virure(A, C, k, cote, sorte)
            r.append(m.masque(0, 0.62) if k < 3 else m)                       # le bas a bu le goudron
    # quille, étrave et étambot : une seule côte qui remonte aux deux bouts
    s = np.linspace(-0.93, 0.93, 9)
    q = C.point(s, 0.0) * [1, 0, 1] - [0, 0, 0.018]
    r.append(A.prisme(rect(0.052, 0.075), q, "equarri", None, 0.007, haut=(0, 0, 1)))
    L, b = C.L, float(C.bord(1.0))
    e = courbe([(L / 2 * 0.90, 0, float(C.quille(0.90)) - 0.030), (L / 2 * 0.968, 0, 0.30), (L / 2 * 1.004, 0, b), (L / 2 * 1.050, 0, b + 0.22), (L / 2 * 1.030, 0, b + 0.40), (L / 2 * 0.985, 0, b + 0.43)], 0.12)
    k = np.linspace(0, 1, len(e))
    r.append(A.prisme(nervure_section(0.075, 0.105), e, "equarri", np.column_stack([np.interp(k, [0, 0.6, 1], [0.9, 1.0, 0.55]), np.interp(k, [0, 0.6, 1], [0.9, 1.05, 0.50])]), 0.007, haut=(1, 0, 0)))
    b2 = float(C.bord(-1.0))
    f = courbe([(-L / 2 * 0.90, 0, float(C.quille(-0.90)) - 0.030), (-L / 2 * 0.968, 0, 0.28), (-L / 2 * 1.000, 0, b2), (-L / 2 * 1.022, 0, b2 + 0.13)], 0.12)
    r.append(A.prisme(nervure_section(0.070, 0.095), f, "equarri", np.column_stack([np.linspace(1.0, 0.85, len(f))] * 2), 0.007, haut=(-1, 0, 0)))
    # plat-bord et liston
    s = np.sin(np.linspace(-1, 1, 21) * math.pi / 2) * 0.975
    for cote in (-1, 1):
        p = C.point(s, 1.0) * [1, cote, 1]
        r.append(A.prisme(rect(0.062, 0.026), p + [0, 0, 0.012], "equarri", None, 0.005, haut=(0, 0, 1), teinte=0.6))
        p = C.point(s, 0.955) + C.normale(s, np.full(21, 0.955)) * 0.026
        r.append(A.prisme(rect(0.026, 0.030), p * [1, cote, 1], "ivoire", None, 0.004, haut=(0, 0, 1)))
    if interieur:
        for x in (-0.74, -0.46, -0.17, 0.13, 0.42, 0.70):                      # membrures
            g = np.linspace(-1, 1, 15)
            p = np.array([C.point(x, abs(a)) * [1, np.sign(a) or 1, 1] for a in g])
            n = np.array([C.normale(np.array(x), np.array(max(abs(a), 0.02))) * [1, np.sign(a) or 1, 1] for a in g])
            r.append(A.prisme(rect(0.036, 0.030), p - n * 0.013 + [0, 0, 0.002], "equarri", None, 0.004, haut=(0, 0, 1), bouts=(False, False)))
        for y in (-0.21, -0.07, 0.07, 0.21):                                   # plancher
            r.append(A.planche(1.95 - 1.2 * abs(y), 0.128, 0.018, "brut").deplace(0.02, y, 0.118 + 0.05 * abs(y)))
        for x, g in ((-1.02, 0.66), (-0.12, 0.62), (0.82, 0.68)):              # bancs
            q = C.point(2 * x / L, g)
            r.append(A.planche(2 * q[1] - 0.01, 0.215, 0.030, "brut", 0.006).rz(90).deplace(x, 0, q[2]))
            for cote in (-1, 1):
                bas, mi = (C.point(2 * x / L, h) - C.normale(np.array(2 * x / L), np.array(h)) * 0.024 for h in (g - 0.17, g - 0.05))
                r.append(A.prisme(nervure_section(0.032, 0.040), courbe([(x, cote * (q[1] - 0.15), q[2] - 0.018), mi * [1, cote, 1] - [0, cote * 0.02, 0], bas * [1, cote, 1]], 0.09), "equarri", None, 0.003, haut=(1, 0, 0)))
    return r


@objet("barque", "Barque de quai", "navires", "Traverser le bassin, décharger un navire ; se loue au passeur.",
       ("deux pointes et une étrave qui s'enroule comme une côte", "une écaille de mue clouée à la proue : l'œil de la barque", "une fente du bordé recollée à la sève"),
       ("barque à clin à deux pointes, gardée", "bac plat, gardé pour les bassins d'écluse"), ("a", "retournee"), 49000, 0.30, recit="chapitre 1 : une rame porte le nom « Odrel »")
def barque(A, v):
    C = Coque()
    r = coque(A, C)
    for cote in (-1, 1):          # l'œil : une petite écaille de chaque côté de la proue
        p, n = C.point(0.80, 0.80) * [1, cote, 1], C.normale(np.array(0.80), np.array(0.80)) * [1, cote, 1]
        w = unit(np.cross([0, 0, 1.0], n))
        r.append(A.ecaille(0.078, "Terre:ecaille2", bombe=0.22, ep=0.10, segments=14, lobes=5, dessous=False).pose(np.column_stack([w, np.cross(n, w), n, p + n * 0.024])))
        r.append(A.clou(p + n * 0.043, n, 0.009, "c"))
    q = [C.point(s, g) + C.normale(np.array(s), np.array(g)) * 0.030 for s, g in ((-0.42, 0.56), (-0.33, 0.545), (-0.25, 0.575), (-0.15, 0.552), (-0.08, 0.565))]
    r.append(A.seve([a * [1, -1, 1] for a in q], 0.0115, normale=(0, -0.8, -0.6), goutte=0.4))
    if v == "retournee":          # la coque à l'envers, posée sur deux billots pour être calfatée
        m = joint(r).rx(180)
        m = m.deplace(0, 0, -m.v[:, 2].min() - 0.31)
        r = [m.rx(3), *(A.prisme(rect(0.16, 0.18), [(x, -0.62, 0.09), (x, 0.62, 0.09)], "equarri", None, 0.01, haut=(0, 0, 1)) for x in (-1.0, 0.95))]
        m = joint(r)
        return Produit(m.deplace(z=-m.v[:, 2].min()), [c_boite(0, 0, 0, 2.6, 1.15, 0.72), c_boite(1.5, 0, 0.18, 0.5, 0.6, 0.45), c_boite(-1.5, 0, 0.18, 0.5, 0.6, 0.45)], humide=0.55)
    # tolets de cuivre et leurs estropes
    for cote in (-1, 1):
        for x in (-0.44, 0.52):
            p = C.point(2 * x / C.L, 1.0) * [1, cote, 1]
            for d in (-0.045, 0.045):
                r.append(A.tour([(0.010, -0.03), (0.0105, 0.080), (0.014, 0.088), (0.013, 0.102), (0.0, 0.106)], "Metal:jonc_c1", 7, v=(0.1, 0.9)).deplace(p[0] + d, p[1], p[2] + 0.024))
    # deux rames couchées, un écopoir, l'amarre lovée à l'avant
    for y, a, d in ((-0.17, 2.0, 0.05), (0.20, -1.2, -0.06)):
        m = [A.tube(courbe([(-1.25, 0, 0), (0, 0, 0.006), (0.55, 0, 0)], 0.35), np.linspace(0.021, 0.024, len(courbe([(-1.25, 0, 0), (0, 0, 0.006), (0.55, 0, 0)], 0.35))), "Bois:fut1", 7, bouts=True, tour=0.4)]
        m.append(A.plaque([(0.52, 0.016), (0.60, 0.056), (0.80, 0.072), (1.05, 0.058), (1.18, 0.018), (1.18, -0.02), (1.04, -0.058), (0.80, -0.066), (0.60, -0.050), (0.52, -0.016)], 0.019, "Bois:peint1", 0.005))
        r.append(joint(m).rz(a).deplace(d, y, 0.405))
    r.append(A.ecaille(0.115, "Terre:ecaille1", bombe=-0.42, ep=0.10, segments=16, lobes=5).rz(40).deplace(-0.55, 0.10, 0.19))
    r.append(A.glene_plate(0.045, 4, 0.0125, cotes=6, queue=0.0, segments=18).deplace(1.22, 0.02, 0.405))
    r.append(A.corde([(1.24, 0.16, 0.42), (1.45, 0.08, 0.56), (1.66, 0.0, 0.80), (1.80, -0.02, 0.86), (1.86, 0.0, 0.80)], 0.0125, "Etoffe:corde1", 6))
    r.append(A.ligature(r, (L_etrave(C), 0, float(C.bord(1.0)) + 0.13), r=0.0125, n=3, bout=0.1, limite=0.11))
    return Produit(joint(r), [c_boite(0, 0, 0.04, 2.5, 1.10, 0.16), c_boite(0, -0.56, 0.18, 2.4, 0.12, 0.40), c_boite(0, 0.56, 0.18, 2.4, 0.12, 0.40), c_boite(1.45, 0, 0.12, 0.66, 0.52, 0.60), c_boite(-1.45, 0, 0.12, 0.66, 0.52, 0.55), c_barre((1.80, 0, 0.7), (1.78, 0, 1.2), 0.06)],
                   prises={"amarre": [1.86, 0.0, 0.86], "assise_1": [-1.02, 0, 0.40], "assise_2": [-0.12, 0, 0.36], "assise_3": [0.82, 0, 0.40], "gravure": [0.2, -0.17, 0.43]})


def L_etrave(C):
    return C.L / 2 * 1.045
