"""Plantes : une feuille qui ploie sous son poids, un pétale, une fleur, une touffe.

Tout est en vraie forme, sans transparence découpée. Une feuille est un ruban élastique : il ne plie que sur son plat,
se tord, et porte son propre poids. C'est ce poids qui fait l'arc, la pointe qui pend et la feuille qui se couche.

Chaque sommet dit au vent ce qu'il doit faire : souplesse (0 au pied, 1 à la pointe), hasard de la tige, battement du bord.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import PchipInterpolator

from .formes import BAT, HASARD, VENT, Maille, grille, joint, masques, nettoie, reperes, unit

RANGS = 17                       # points le long d'une feuille


def _lisse(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def trace(points):
    """Courbe douce qui passe par des points (abscisse, valeur), sans jamais les dépasser."""
    x, y = zip(*points)
    return PchipInterpolator(x, y)


def _vit(m: Maille, souple, hasard, bat) -> Maille:
    m.c[:, VENT], m.c[:, HASARD], m.c[:, BAT] = np.clip(souple, 0, 1), hasard, np.clip(bat, 0, 1)
    return m


# ------------------------------------------------------------------------------------------------ feuilles

def ploie(cap, leve, roule, poids, courbure=None, tours=140):
    """Rubans encastrés au pied, à l'équilibre sous leur poids. Longueur 1, sens du ciel +Z.

    `cap`, `leve`, `roule` : direction au pied et rotation du plat autour d'elle (0 : le plat regarde le ciel, 90 : de chant),
    en degrés ; `poids` : poids propre rapporté à la raideur, de 0,5 (un glaive) à 10 (une lanière) ; `courbure` : courbure
    naturelle (n, RANGS), positive vers l'extérieur. Rend les points, les largeurs et les normales (n, RANGS, 3).
    """
    cap, leve, roule = (np.radians(np.atleast_1d(np.asarray(q, float))) for q in (cap, leve, roule))
    n, K = len(cap), RANGS
    poids = np.broadcast_to(np.asarray(poids, float), n)
    s = np.linspace(0, 1, K)
    ds = s[1]
    T0 = np.stack([np.cos(leve) * np.cos(cap), np.cos(leve) * np.sin(cap), np.sin(leve)], 1)
    W0 = np.stack([-np.sin(cap), np.cos(cap), np.zeros(n)], 1)
    N0 = np.cross(T0, W0)
    W0 = np.cos(roule)[:, None] * W0 + np.sin(roule)[:, None] * N0
    raide = (1 - 0.86 * s) ** 1.35 + 0.03                                # la feuille s'amincit vers la pointe
    lourd = np.clip(1.15 - 0.95 * s ** 3, 0.1, 1.15)
    k0 = np.zeros((n, K)) if courbure is None else np.asarray(courbure, float)
    k, tor = k0.copy(), np.zeros((n, K))

    def tourne(v, axe, a):
        c, q = np.cos(a)[:, None], np.sin(a)[:, None]
        return v * c + np.cross(axe, v) * q + axe * (axe * v).sum(1)[:, None] * (1 - c)

    def place():
        P, T, W = np.zeros((n, K, 3)), np.zeros((n, K, 3)), np.zeros((n, K, 3))
        T[:, 0], W[:, 0] = T0, W0
        for i in range(1, K):
            w = 0.5 * (k[:, i] + k[:, i - 1])[:, None] * W[:, i - 1] + 0.5 * (tor[:, i] + tor[:, i - 1])[:, None] * T[:, i - 1]
            a = np.linalg.norm(w, axis=1)
            axe = w / np.maximum(a, 1e-9)[:, None]
            T[:, i], W[:, i] = unit(tourne(T[:, i - 1], axe, a * ds)), unit(tourne(W[:, i - 1], axe, a * ds))
            P[:, i] = P[:, i - 1] + 0.5 * ds * (T[:, i] + T[:, i - 1])
        return P, T, W

    for _ in range(tours):
        P, T, W = place()
        # moment, en chaque point, du poids de tout ce qui vient après lui
        reste = np.cumsum((lourd * ds)[::-1])[::-1]
        bras = np.cumsum((P * (lourd * ds)[None, :, None])[:, ::-1], axis=1)[:, ::-1] - P * reste[None, :, None]
        M = np.cross(bras, [0.0, 0.0, -1.0]) * poids[:, None, None]
        k += 0.16 * (np.clip(k0 + (M * W).sum(2) / raide, -14, 14) - k)
        tor += 0.16 * (np.clip(0.7 * (M * T).sum(2) / raide, -7, 7) - tor)
    P, T, W = place()
    return P, W, np.cross(T, W)


GLAIVE = trace([(0, 0.78), (0.10, 0.90), (0.28, 1.0), (0.55, 0.96), (0.75, 0.74), (0.90, 0.40), (1.0, 0.03)])
LANIERE = trace([(0, 0.62), (0.12, 0.74), (0.35, 0.97), (0.50, 1.0), (0.72, 0.84), (0.90, 0.46), (1.0, 0.03)])
BRIN = trace([(0, 0.90), (0.3, 1.0), (0.6, 0.72), (0.85, 0.36), (1.0, 0.06)])


def feuille(A, P, W, N, L, l, zone, contour=LANIERE, gouttiere=0.0, colonnes=5, pied=(0, 0, 0), souple=1.0, onde=0.0) -> Maille:
    """Ruban posé sur une ligne de `ploie`. `gouttiere` : degrés dont chaque moitié se relève au pied (moins vers la pointe)."""
    s, x = np.linspace(0, 1, len(P)), np.linspace(-1, 1, colonnes)
    w = 0.5 * l * np.maximum(contour(s), 0.03)
    a = np.radians(gouttiere) * (1 - 0.72 * s)
    dos = 0.10 if not gouttiere else 0.0                                   # une feuille plate est un peu bombée
    f = A.u(0, 6.28)
    vague = onde * np.sin(2 * np.pi * 2.3 * s + f) * _lisse(s, 0.1, 0.5)
    Q = (np.asarray(pied, float) + L * P[:, None]
         + (w * np.cos(a))[:, None, None] * x[None, :, None] * W[:, None]
         + (w[:, None] * (np.sin(a)[:, None] * np.abs(x) + dos * (1 - x * x)) + vague[:, None] * x * np.abs(x))[..., None] * N[:, None])
    z = A.zone(zone)[1]
    m = A.nappe(Q, [zone], s * z.l, teinte=A.u())
    S, X = np.meshgrid(s, x, indexing="ij")
    return _vit(m, (souple * S ** 1.5).ravel(), A.u(), (0.55 * np.abs(X) * S ** 0.8).ravel())


def bouquet(A, brins, contour, gouttiere, zones, colonnes=5, sol=0.0, onde=0.0015) -> list:
    """Feuilles d'une touffe. `brins` : (pied, cap, levée, roulis, longueur, largeur, poids, âge de 0 à 1, cassure ou None)."""
    if not brins:
        return []
    n = len(brins)
    k0 = np.zeros((n, RANGS))
    s = np.linspace(0, 1, RANGS)
    for i, b in enumerate(brins):
        k0[i] = 0.35 * np.sin(2 * np.pi * (A.u(0.7, 1.5) * s + A.u())) * s
        if b[8] is not None:                                               # feuille cassée : un pli net, le bout retombe
            k0[i] += 5.5 * b[8][1] * np.exp(-((s - b[8][0]) / 0.045) ** 2)
    pieds, longs = np.array([b[0] for b in brins], float), np.array([b[4] for b in brins])
    leve, poids = np.array([b[2] for b in brins], float), np.array([b[6] for b in brins], float)
    for _ in range(9):                                                     # une feuille qui entrerait dans la terre se tient un peu mieux
        P, W, N = ploie([b[1] for b in brins], leve, [b[3] for b in brins], poids, k0)
        bas = (pieds[:, 2] + (longs[:, None] * P[..., 2])[:, 3:].min(1)) < sol + 0.005
        if not bas.any():
            break
        poids, leve = np.where(bas, poids * 0.74, poids), np.where(bas, np.minimum(leve + 3.0, 88), leve)
        k0[bas] *= 0.7
    r = []
    for i, b in enumerate(brins):
        zone = zones[int(np.clip(b[7] * len(zones), 0, len(zones) - 1))]
        r.append(feuille(A, P[i], W[i], N[i], b[4], b[5], zone, contour, gouttiere, colonnes, b[0], souple=min(1.0, 0.45 + 1.1 * b[4]), onde=onde))
    return r


# ------------------------------------------------------------------------------------------------ fleurs, autour de +Z

def petale(A, zone, L, l, angles, contour, cuve=0.0, frise=0.0, ondes=3.0, rangs=10, colonnes=6, depart=0.002, hausse=0.0, teinte=None) -> Maille:
    """Pétale tourné vers +X. `angles` : écart à l'axe de la fleur, de l'attache à la pointe ; `cuve` : creux en part de la largeur."""
    u, x = np.linspace(0, 1, rangs), np.linspace(-1, 1, colonnes)
    a = np.radians(angles(u))
    d = np.stack([np.sin(a), np.zeros(rangs), np.cos(a)], 1)
    pas = 0.5 * (d[1:] + d[:-1]) / (rangs - 1)
    O = np.concatenate([[[0, 0, 0]], np.cumsum(pas, 0)]) * L + [depart, 0, hausse]
    nn = np.stack([-np.cos(a), np.zeros(rangs), np.sin(a)], 1)              # le dedans de la fleur
    w = 0.5 * l * np.maximum(contour(u), 0.03)
    creux_ = cuve * 0.5 * l * contour(u)
    f = A.u(0, 6.28)
    bord = frise * np.sin(2 * np.pi * ondes * u[:, None] + f + 0.9 * np.sign(x)) * np.abs(x) ** 1.6 * _lisse(u, 0.22, 0.60)[:, None]
    Q = O[:, None] + (w[:, None] * x)[..., None] * np.array([0, 1.0, 0]) + (creux_[:, None] * x * x + bord)[..., None] * nn[:, None]
    z = A.zone(zone)[1]
    m = A.nappe(Q, [zone], u * z.l, teinte=A.u() if teinte is None else teinte)
    U, X = np.meshgrid(u, x, indexing="ij")
    m.c[:, BAT] = (U ** 1.2 * (0.45 + 0.55 * np.abs(X))).ravel()
    return m


def fuseau(A, pts, rayons, zone, cotes=8, teinte=None) -> Maille:
    """Bouton, ovaire, capsule : la zone entière couvre la pièce, du pied à la pointe ; elle se referme sur sa hauteur."""
    p, r = np.asarray(pts, float), np.asarray(rayons, float)
    D, H, T, s = reperes(p)
    a = np.linspace(0, 2 * math.pi, cotes + 1)
    e = np.cos(a)[None, :, None] * D[:, None] + np.sin(a)[None, :, None] * H[:, None]
    dr = np.gradient(r, s)
    pl, z, mat = A.zone(zone)
    uv = pl.uv(z.nom, np.broadcast_to((s / s[-1] * z.l)[:, None], (len(p), cotes + 1)), np.broadcast_to((a / (2 * math.pi) * z.h)[None], (len(p), cotes + 1)))
    t = grille(len(p), cotes + 1)
    m = Maille((p[:, None] + r[:, None, None] * e).reshape(-1, 3), unit(e - dr[:, None, None] * T[:, None]).reshape(-1, 3), uv.reshape(-1, 2),
               masques(len(p) * (cotes + 1), A.u() if teinte is None else teinte), t, np.full(len(t), mat), np.zeros(len(t), int))
    return nettoie(m)


def dresse(m: Maille, o, axe, roule=0.0) -> Maille:
    """Pose une pièce faite autour de +Z sur un axe quelconque."""
    z = unit(np.asarray(axe, float))
    x = unit(np.cross([0, 1.0, 0] if abs(z[1]) < 0.9 else [1.0, 0, 0], z))
    return m.rz(roule).pose(np.column_stack([x, np.cross(z, x), z, np.asarray(o, float)]))


SEPALE = trace([(0, 0.24), (0.14, 0.27), (0.30, 0.36), (0.46, 0.70), (0.64, 0.98), (0.80, 0.97), (0.92, 0.70), (1.0, 0.16)])
DRESSE = trace([(0, 0.16), (0.18, 0.30), (0.42, 0.78), (0.62, 1.0), (0.80, 0.90), (0.93, 0.56), (1.0, 0.12)])
LANGUE = trace([(0, 0.42), (0.40, 0.62), (0.72, 1.0), (0.90, 0.86), (1.0, 0.40)])
TEPALE = trace([(0, 0.20), (0.20, 0.42), (0.48, 0.96), (0.62, 1.0), (0.82, 0.78), (0.94, 0.42), (1.0, 0.07)])
GAINE = trace([(0, 0.95), (0.35, 1.0), (0.75, 0.66), (1.0, 0.06)])


def iris(A, ouvre=1.0, taille=1.0) -> Maille:
    """Fleur d'iris : trois pétales qui tombent, trois qui se dressent, trois langues sur les barbes. Aucun n'a le même port."""
    k, r = taille, []
    for i in range(3):
        g = A.u(-7, 7)
        bas = trace([(0, 40 + 8 * ouvre), (0.25, 48 + 18 * ouvre), (0.45, 58 + 44 * ouvre), (0.70, 72 + 66 * ouvre + g), (1, 78 + 84 * ouvre + 1.6 * g)])
        r.append(petale(A, f"Jardin:sepale{A.choix(1, 2)}", 0.088 * k, 0.060 * k * A.u(0.92, 1.08), bas, SEPALE, -0.16, 0.0034 * k, A.u(2.4, 3.4), 20, 11, 0.0030 * k).rz(120 * i + A.u(-5, 5)))
        langue = trace([(0, 44 + 8 * ouvre), (0.5, 56 + 14 * ouvre), (1, 34 + 18 * ouvre)])
        r.append(petale(A, "Jardin:crete1", 0.036 * k, 0.021 * k, langue, LANGUE, -0.34, 0.0010, 1.5, 12, 7, 0.0020 * k, 0.0035 * k).rz(120 * i))
        g = A.u(-9, 9)
        haut = trace([(0, 34), (0.28, 26 + 6 * ouvre), (0.60, 6 + g), (1, -40 + 1.5 * g)])
        r.append(petale(A, f"Jardin:petale{A.choix(1, 2)}", 0.080 * k, 0.056 * k * A.u(0.92, 1.08), haut, DRESSE, 0.34, 0.0030 * k, A.u(2.2, 3.2), 18, 11, 0.0022 * k).rz(60 + 120 * i + A.u(-6, 6)))
    return joint(r)


def lis(A, ouvre=1.0, taille=1.0) -> Maille:
    """Lis des quais : trois tépales larges, trois étroits derrière eux, six étamines."""
    k, r = taille, []
    for i in range(6):
        large = i % 2 == 0
        g = A.u(-8, 8)
        ang = trace([(0, 16), (0.22, 24 + 20 * ouvre), (0.48, 30 + 42 * ouvre), (0.76, 34 + 54 * ouvre + g), (1, 36 + 68 * ouvre + 1.8 * g)])
        r.append(petale(A, f"Jardin:tepale{A.choix(1, 2, 3)}", (0.064 if large else 0.066) * k * A.u(0.94, 1.05), (0.036 if large else 0.025) * k, ang, TEPALE, 0.20, (0.0034 if large else 0.0018) * k,
                        A.u(2.3, 3.6), 16, 9, 0.0022 * k, 0.0 if large else -0.0016 * k).rz(60 * i + A.u(-4, 4)))
    for i in range(6):
        ang = trace([(0, 8), (0.5, 16 + 14 * ouvre), (1, 24 + 22 * ouvre + A.u(-8, 8))])
        r.append(petale(A, "Jardin:etamine1", 0.040 * k, 0.0030 * k, ang, trace([(0, 0.5), (0.76, 0.42), (0.82, 1.0), (0.95, 0.95), (1, 0.3)]), 0.0, 0.0, 1, 8, 3, 0.0014 * k).rz(60 * i + 30 + A.u(-9, 9)))
    return joint(r)


def fanee(A, zone, taille=1.0) -> Maille:
    """Fleur passée : les pétales pendent, collés et tordus."""
    r = []
    for i in range(5):
        a = A.u(128, 158)
        r.append(petale(A, zone, 0.050 * taille * A.u(0.75, 1.15), 0.026 * taille * A.u(0.7, 1.1), trace([(0, 46), (0.25, a - 20), (1, a + 18)]), DRESSE, A.u(0.4, 0.9), 0.0042, A.u(2, 4), 12, 7, 0.0015).rz(72 * i + A.u(-22, 22)))
    return joint(r)


def bouton(A, zone, L=0.050, r=0.0080) -> Maille:
    """Bouton roulé sur lui-même, à peine penché."""
    s = np.linspace(0, 1, 9)
    q = A.u(-0.10, 0.10)
    pts = np.stack([q * L * s ** 2, np.zeros(9), L * s], 1)
    return _vit(fuseau(A, pts, r * trace([(0, 0.42), (0.20, 0.82), (0.42, 1.0), (0.68, 0.74), (0.88, 0.36), (1, 0.04)])(s), zone, 8), 0, 0, 0)


def gaine(A, L=0.040, l=0.022) -> Maille:
    """Spathe : une feuille courte enroulée à la base d'une fleur, qui a séché en papier."""
    return petale(A, "Jardin:spathe1", L, l, trace([(0, 4), (0.5, 10), (1, A.u(14, 34))]), GAINE, 0.95, 0.0006, 2, 6, 6, 0.0026)


def _pousse(m: Maille, souple, hasard, plus=0.0) -> Maille:
    """Ce qui tient au bout d'une tige bouge avec elle, d'un bloc ; ses bords battent en plus."""
    m.c[:, VENT] = np.clip(souple + plus * m.c[:, BAT], 0, 1)
    m.c[:, HASARD] = hasard
    return m


def hampe(A, pied, H, rayon, penche, cap, zone, fleurs, cotes=7, arc=0.10) -> Maille:
    """Tige à fleurs. `fleurs` : (part de la hauteur, écart à la tige en degrés, longueur du pédicelle, genre, ouverture, taille)."""
    hasard, c = A.u(), math.radians(cap)
    s = np.linspace(0, 1, 15)
    d = np.array([math.cos(c), math.sin(c), 0])
    lat = np.array([-d[1], d[0], 0])
    a = np.radians(penche) * s ** 1.3
    onde = 0.006 * np.sin(2 * np.pi * (1.3 * s + A.u())) * s
    pts = np.asarray(pied, float) + H * (np.sin(a) * (0.35 + 0.65 * s) + arc * s ** 3 * math.sin(math.radians(penche)))[:, None] * d + onde[:, None] * lat + (H * s * np.cos(0.6 * a))[:, None] * [0, 0, 1.0]
    r = [_tige(A, pts, rayon * (1 - 0.34 * s), zone, cotes, s, hasard)]
    _, _, T, _ = reperes(pts)
    souple = lambda q: 0.85 * np.clip(q, 0, 1) ** 1.7
    for i, (ou, ecart, long, genre, ouvre, taille) in enumerate(fleurs):
        o = np.array([np.interp(ou, s, pts[:, k]) for k in range(3)])
        t = unit(np.array([np.interp(ou, s, T[:, k]) for k in range(3)]))
        b = A.u(0, 360) if ou < 0.999 else cap + A.u(-50, 50)
        q = unit(np.cross(np.cross(t, [math.cos(math.radians(b)), math.sin(math.radians(b)), 0.0]), t))
        e = math.radians(ecart)
        axe = math.cos(e) * t + math.sin(e) * q
        f = souple(ou)
        if long > 0:                                                       # le pédicelle part de la tige, puis se redresse
            x = np.linspace(0, 1, 6)[:, None]
            fin = unit(axe + [0, 0, 0.7])
            p = o + long * (x * axe + 0.5 * x * x * (fin - axe))
            r.append(_tige(A, p, rayon * 0.62 * (1 - 0.15 * x[:, 0]), zone, max(5, cotes - 1), np.full(6, 1.0), hasard, f))
            o, axe = p[-1], unit(p[-1] - p[-2])
        else:
            axe = unit(axe)
        iris_ = genre.startswith("iris")
        ov = 0.020 * taille                                                # l'ovaire, renflé sous la fleur
        x = np.linspace(0, 1, 6)
        gros = 0.0050 if iris_ else 0.0042
        r.append(_pousse(fuseau(A, o + (x * ov)[:, None] * axe, taille * gros * np.array([0.62, 0.95, 1.05, 1.0, 0.85, 0.72]), "Jardin:tige2", 7), f, hasard))
        som = o + ov * axe
        tour = A.u(0, 360)
        nom = genre.split("_")[-1]
        if nom == "ouverte":
            fl = iris(A, ouvre, taille) if iris_ else lis(A, ouvre, taille)
        elif nom == "fanee":
            fl = fanee(A, "Jardin:fane1" if iris_ else "Jardin:fane2", taille)
        else:
            fl = bouton(A, "Jardin:bouton1" if iris_ else "Jardin:bouton2", 0.052 * taille * ouvre, (0.0092 if iris_ else 0.0075) * taille * (0.6 + 0.4 * ouvre))
        r.append(_pousse(dresse(fl, som - 0.0015 * axe, axe, tour), f, hasard, 0.10))
        if iris_ or A.u() < 0.5:
            for k in range(2 if iris_ else 1):
                r.append(_pousse(dresse(gaine(A, (0.050 if iris_ else 0.028) * taille, (0.026 if iris_ else 0.017) * taille), o - 0.010 * taille * axe, axe, tour + 180 * k), f, hasard, 0.05))
    return joint(r)


def _tige(A, pts, rayons, zone, cotes, s, hasard, souple=None) -> Maille:
    m = A.tube(pts, rayons, zone, cotes, teinte=A.u())
    k = len(m.v) // len(pts)
    v = 0.85 * np.clip(s, 0, 1) ** 1.7 if souple is None else np.full(len(pts), souple)
    return _vit(m, np.repeat(v, k), hasard, 0.0)


def epi(A, pied, H, penche, cap) -> Maille:
    """Une herbe montée en graine : un fil qui ploie sous son épi, les épillets de part et d'autre, serrés vers la pointe."""
    hasard, c = A.u(), math.radians(cap)
    s = np.linspace(0, 1, 11)
    a = np.radians(penche) * (0.5 * s + 1.9 * s ** 3)
    pts = np.asarray(pied, float) + np.concatenate([[[0, 0, 0]], np.cumsum(0.5 * (np.sin(a[1:]) + np.sin(a[:-1]))[:, None] * [math.cos(c), math.sin(c), 0] + 0.5 * (np.cos(a[1:]) + np.cos(a[:-1]))[:, None] * [0, 0, 1.0], 0)]) * H / 10
    r = [_tige(A, pts, 0.0011 * (1 - 0.55 * s), "Jardin:tige2", 5, s, hasard)]
    T, n = unit(np.gradient(pts, axis=0)), 15
    for k in range(n):
        q = 0.66 + 0.335 * (k / (n - 1)) ** 0.85
        o, t = (np.array([np.interp(q, s, x[:, i]) for i in range(3)]) for x in (pts, T))
        b = math.radians(180 * (k % 2) + A.u(-35, 35))
        e = unit(np.cross(t, [math.cos(c), math.sin(c), 0.2]))
        axe = unit(t + (0.42 - 0.24 * k / n) * (math.cos(b) * e + math.sin(b) * np.cross(t, e)))
        x = np.linspace(0, 1, 5)
        r.append(_pousse(fuseau(A, o + (x * A.u(0.0052, 0.0078))[:, None] * axe, 0.00105 * np.array([0.35, 1.0, 0.95, 0.55, 0.12]), "Jardin:paille1", 4), 0.85 * q ** 1.7, hasard, 0.06))
    return joint(r)


# ------------------------------------------------------------------------------------------------ touffes

VERTES = ("Jardin:lame1", "Jardin:lame4", "Jardin:lame2", "Jardin:lame3")
LANIERES = ("Jardin:lis1", "Jardin:lis1", "Jardin:lis2")
PAILLE = ("Jardin:paille1",)
HERBES = ("Jardin:paille1", "Jardin:brin2", "Jardin:lis2", "Jardin:lis1", "Jardin:lis1")


def eventail(A, o, plan, n, L, l, ouvert=34.0) -> list:
    """Éventail d'iris : des glaives emboîtés par le pied, tous dans le même plan, les plus vieux en dehors."""
    r = []
    c, s = math.cos(math.radians(plan)), math.sin(math.radians(plan))
    for k in range(n):
        q = 2 * (k + 0.5) / n - 1                                          # -1 et 1 : les feuilles du dehors
        q = q + A.u(-0.10, 0.10)
        vieux = abs(q)
        long = L * (1.0 - 0.34 * vieux ** 1.5) * A.u(0.88, 1.08)
        lev = 88 - ouvert * vieux ** 1.2 * A.u(0.85, 1.15)
        cote = 1 if q > 0 else -1
        pied = np.asarray(o, float) + np.array([c, s, 0]) * q * 0.016 + [A.u(-0.003, 0.003), A.u(-0.003, 0.003), -0.012]
        casse = (A.u(0.45, 0.68), A.u(0.5, 1.0)) if A.u() < 0.10 else None
        r.append((pied, plan + (0 if cote > 0 else 180), lev, 90 * A.choix(-1, 1) + A.u(-16, 16), long, l * A.u(0.86, 1.10), A.u(0.9, 2.3) * (long / 0.5) ** 2,
                  np.clip(0.9 * vieux + A.u(-0.25, 0.20), 0, 0.999), casse))
    return r


def fontaine(A, o, plan, n, L, l, poids=11.0, leve=(56, 86)) -> list:
    """Lanières sur deux rangs opposés, qui s'ouvrent en fontaine."""
    r = []
    for k in range(n):
        q = (k + 0.5) / n                                                  # 0 : la plus vieille, en bas et en dehors
        cote = 180 * (k % 2)
        long = L * (0.72 + 0.36 * math.sin(math.pi * min(1.0, 0.25 + 0.8 * q))) * A.u(0.86, 1.10)
        cap = plan + cote + A.u(-24, 24)
        pied = np.asarray(o, float) + 0.007 * (1 - q) * np.array([math.cos(math.radians(cap)), math.sin(math.radians(cap)), 0]) + [A.u(-0.003, 0.003), A.u(-0.003, 0.003), -0.012]
        casse = (A.u(0.40, 0.65), A.u(0.4, 0.9)) if A.u() < 0.07 else None
        r.append((pied, cap, leve[0] + (leve[1] - leve[0]) * q ** 0.8 + A.u(-5, 5), A.u(-14, 14), long, l * A.u(0.85, 1.12), poids * A.u(0.65, 1.35) * (long / 0.45) ** 2,
                  np.clip(1.05 * (1 - q) + A.u(-0.5, 0.12), 0, 0.999), casse))
    return r


def vieilles(A, o, n, L) -> list:
    """Feuilles de l'an passé, couchées au pied de la touffe."""
    return [(np.asarray(o, float) + [A.u(-0.02, 0.02), A.u(-0.02, 0.02), 0.002], A.u(0, 360), A.u(16, 40), A.u(-40, 40), L * A.u(0.45, 0.85), A.u(0.011, 0.018), A.u(5, 9), 0.0,
             (A.u(0.2, 0.5), A.u(0.1, 0.5))) for _ in range(n)]
