"""Le fret qui attend sur le pont, tel que le montrent les images de référence : caisses à croix de bois, paniers d'osier.

Chaque objet porte une seule trace forte, et l'on doit pouvoir dire qui l'a faite : sur une caisse, le crochet des
dockers mord toujours le même bord, celui où ils s'assoient ensuite.
"""
from __future__ import annotations

import math

import numpy as np

from .. import usages
from ..catalogue import Produit, c_boite, objet
from ..formes import AO, MOUSSE, joint, unit
from ..pieces import marque

CAISSES = {                                 # largeur, profondeur, hauteur, échelle des bois
    "haute": (0.62, 0.62, 0.98, 1.0), "basse": (0.96, 0.60, 0.50, 1.0),
    "grande": (1.13, 1.13, 1.034, 1.30), "petite": (0.69, 0.69, 0.63, 1.05)}


def pan(A, W, H, g, montant, z0, croix, neuve=None, nue=False):
    """Un côté de caisse, face vers −Y, le nu des montants à y = 0 : planches debout prises en rainure entre deux traverses, puis la croix."""
    r, hr, er, retrait = [], 0.066 * g, 0.034 * g, 0.022 * g
    a = W / 2 - montant                                                         # demi-largeur du jour entre les montants
    for z in (z0 + hr / 2, H - hr / 2):
        r.append(A.poutre((-a - 0.004, 0.002 + er / 2, z), (a + 0.004, 0.002 + er / 2, z), hr * A.u(0.95, 1.05), er, "equarri", 0.0035, haut=(0, -1, 0), pas=0.20))
    n = max(3, round(2 * a / (0.118 * g)))
    l = A.r.uniform(0.80, 1.20, n)
    l, x = l / l.sum() * (2 * a + 0.010 - 0.0035 * (n - 1)), -a - 0.005
    bas, haut, lieux = z0 + 0.012, H - 0.012, []
    for i, w in enumerate(l):
        p = A.planche(haut - bas, w, 0.018 * g, "brut", ebreche=0.8, dessous=False, teinte=0.97 if i == neuve else A.u(0.10, 0.62), pas=0.12)
        r.append(p.ry(-90).rz(90).deplace(x + w / 2, retrait + 0.009 * g + A.u(-0.0012, 0.0012), (bas + haut) / 2))
        lieux.append(x + w / 2)
        x += w + 0.0035
    zb, zt = z0 + hr, H - hr
    tetes = []
    if croix:
        b, e = 0.050 * g, 0.0155 * g
        for k, s in enumerate((1, -1)[:croix]):                                 # la seconde latte passe sous la première, entaillée à mi-bois
            d = unit(np.array([2 * a * s, 0, zt - zb]))
            p, q = np.array([-a * s, 0, zb]) - 0.030 * g * d, np.array([a * s, 0, zt]) + 0.030 * g * d
            f = retrait - (e if k == 0 else 0.915 * e)                          # la face visible de la latte
            r.append(A.poutre(p + [0, f + e / 2, 0], q + [0, f + e / 2, 0], b * A.u(0.94, 1.06), e, "brut", 0.0028, haut=(0, -1, 0), pas=0.16, teinte=A.u(0.05, 0.45)))
            c = np.array([-d[2], 0, d[0]])                                      # en travers de la latte
            for i, xl in enumerate(lieux):                                      # un clou par planche, jamais dans l'axe : la latte fendrait
                t = (xl + a * s) / d[0]
                o = np.array([-a * s, 0, zb]) + t * d + (0.011 * g * (-1) ** i + A.u(-0.003, 0.003)) * c
                if zb + 0.012 < o[2] < zt - 0.012 and not (k and abs(o[0]) < 0.045 * g):
                    tetes.append((o + [0, f, 0], k))
    sans = int(A.r.integers(len(tetes))) if tetes and nue else -1
    for i, (o, k) in enumerate(tetes):
        r.append(A.trou(o, (0, -1, 0), 0.0032 * g) if i == sans else A.clou(o, (0, -1, 0), 0.0058 * g, "r"))
    for x in (-a - montant / 2, a + montant / 2):                               # les traverses tiennent aux montants par deux clous, l'un plus enfoncé
        for z in (z0 + hr / 2, H - hr / 2):
            r += [A.clou((x + A.u(-0.006, 0.006), 0.0004, z + dz * g + A.u(-0.004, 0.004)), (0, -1, 0), 0.0062 * g, "r") for dz in (-0.016, 0.016)]
    return r


def equerre(A, L, P, z, sx, sy, g, h=0.050):
    """Fer plat plié sur un angle : un rivet de chaque côté, près du bout, l'autre tout contre l'arête."""
    l, e, x, y = 0.088 * g, 0.0032, sx * L / 2, sy * P / 2
    p = np.array([[x - sx * l, y, z], [x - sx * 0.5 * l, y, z], [x - sx * 0.007, y, z], [x - sx * 0.0012, y - sy * 0.0012, z], [x, y - sy * 0.007, z], [x, y - sy * 0.5 * l, z], [x, y - sy * l, z]])
    d = np.array([[0, sy, 0], [0, sy, 0], [0, sy, 0], [sx, sy, 0], [sx, 0, 0], [sx, 0, 0], [sx, 0, 0]], float)
    if sx * sy > 0:                                                             # la face du ruban dépend du sens de marche
        p, d = p[::-1], d[::-1]
    r = [A.ruban(p, unit(d), h, e, "Metal:feuillard_f1")]
    for t in (0.24, 0.80):
        r.append(A.clou((x - sx * t * l, y + sy * e, z + A.u(-0.006, 0.006)), (0, sy, 0), 0.0074 * g, "f", segments=8))
        r.append(A.clou((x + sx * e, y - sy * t * l, z + A.u(-0.006, 0.006)), (sx, 0, 0), 0.0074 * g, "f", segments=8))
    return r


@objet("caisse_armee", "Caisse armée", "stockage", "Marchandise lourde en transit ; on s'y assoit, on y grimpe, elle bouche un passage.",
       ("croix de bois prise dans un cadre, les planches en retrait derrière", "fers pliés aux quatre coins du haut, rouillés sous leurs rivets", "le bord du devant mordu par les crochets, puis poli par ceux qui s'y assoient"),
       ("croix de Saint-André, gardée : c'est celle des images de référence", "planches couchées et montants dehors : déjà prises par la caisse de quai"), tuple(CAISSES), 80000, 0.22)
def caisse_armee(A, v):
    L, P, H, g = CAISSES[v]
    el, montant, z0 = 0.026 * g, 0.060 * g, 0.030 * g
    h, r = H - el, []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (L - montant) / 2, sy * (P - montant) / 2
            r.append(A.poutre((x, y, A.u(0, 0.002)), (x, y, h + 0.002), montant, montant, "equarri", 0.0045, haut=(0, -1, 0), pas=0.18))
            r += equerre(A, L, P, h - 0.033 * g, sx, sy, g)
            if v == "grande":
                r += equerre(A, L, P, z0 + 0.033 * g, sx, sy, g)
    croix = 1 if v == "basse" else 2
    r += [q.deplace(y=-P / 2) for q in pan(A, L, h, g, montant, z0, croix, neuve=1, nue=True)]
    r += [q.rz(180).deplace(y=P / 2) for q in pan(A, L, h, g, montant, z0, croix)]
    r += [q.rz(90).deplace(x=L / 2) for q in pan(A, P, h, g, montant, z0, 0)]
    r += [q.rz(-90).deplace(x=-L / 2) for q in pan(A, P, h, g, montant, z0, 0)]
    k = 0.045 * g                                                               # derrière les joints, il fait noir
    r.append(A.poutre((-L / 2 + k, 0, z0 + (h - z0) / 2), (L / 2 - k, 0, z0 + (h - z0) / 2), P - 2 * k, h - z0 - 0.004, "brut", 0.001, pas=9).masque(AO, 0.04))
    bord = 0.017 * g
    r.append(A.panneau(L + 2 * bord, P + 2 * bord, el, "brut", 0.165 * g, 0.004, 0.006, ebreche=1.2).deplace(z=H - el / 2))
    for x in (-L / 2 + montant / 2, L / 2 - montant / 2):                       # couvercle cloué ; un clou à demi arraché s'est couché
        for y in np.linspace(-P / 2 + 0.035 * g, P / 2 - 0.035 * g, max(3, round(P / (0.165 * g)) + 1)):
            r.append(A.clou((x + A.u(-0.008, 0.008), y + A.u(-0.012, 0.012), H), (0, 0, 1), 0.0064 * g, "r"))
    o, t = np.array([0.31 * L, 0.22 * P, H]), math.radians(A.u(0, 360))
    d = np.array([math.cos(t), math.sin(t), 0])
    r.append(A.tube([o - [0, 0, 0.004], o + [0, 0, 0.007], o + 0.006 * d + [0, 0, 0.0125], o + 0.019 * d + [0, 0, 0.0135]], 0.0021, "Metal:jonc_f1", 6))
    r.append(A.clou(o + 0.019 * d + [0, 0, 0.0135], d + [0, 0, 0.08], 0.0056, "r"))
    if v in ("haute", "grande"):                                                # Oréa marche : rien ne reste en place sans sa cale
        r += [A.cale(0.13, 0.052, 0.036).rz(90 + A.u(-5, 5)).deplace(s * (L / 2 - 0.55 * montant), -P / 2 - 0.060, 0) for s in (-1, 1)]
    m = joint(r)
    avant = -P / 2 - bord
    m = usages.arrondi(m, (-0.34 * L, avant, H), (0.31 * L, avant, H), (0, -1, 0), (0, 0, 1), 0.0095 * g, graine=5)
    m = usages.mains(m, [(-0.27 * L, avant + 0.02, H), (0.24 * L, avant + 0.02, H)], 0.060, 0.85, graine=7)
    crocs = []
    for _ in range({"haute": 5, "basse": 6, "grande": 8, "petite": 4}[v]):       # le crochet entre de biais et tire vers soi
        x, y = A.r.normal(0.03 * L, 0.13 * L), avant + A.u(0.010, 0.030)
        l, t = A.u(0.016, 0.034), A.u(-0.35, 0.35)
        crocs.append(((x, y + l, H), (x + l * math.sin(t), y - 0.004, H), A.u(0.0022, 0.0036), A.u(0.0035, 0.0060)))
    m = usages.entailles(m, crocs, (0, 0, 1))
    m = usages.trace(m, [np.column_stack([np.full(len(q), L / 2 - 0.022 * g), q[:, 0], q[:, 1] + 0.56 * H]) for q in marque(0.085 * g)], (1, 0, 0), 0.0036, 0.42, graine=11)
    z, x0 = H - el - 0.034 * g, -0.20 * L
    lignes = [[(x0 + 0.021 * i, -P / 2, z - 0.017), (x0 + 0.021 * i + A.u(0.001, 0.006), -P / 2, z + 0.016)] for i in range(4)] + [[(x0 - 0.012, -P / 2, z - 0.008), (x0 + 0.080, -P / 2, z + 0.009)]]
    m = usages.trace(m, lignes, (0, -1, 0), 0.0026, 0.35, graine=13, craie=True)          # quatre traits et une barre : on a compté
    dos = lambda q: np.clip(1.25 - q[:, 2] / 0.15 + 0.5 * usages.taches(q, 17, (0.11, 0.04, 0.015)), 0, 1) * np.clip(0.30 + 1.1 * q[:, 1] / P, 0, 1)
    m = usages.empreint(m, MOUSSE, lambda q, n: 0.75 * dos(q) * (np.abs(n[:, 2]) < 0.9), 0.02, 0.10)
    return Produit(m, [c_boite(0, 0, 0, L + 2 * bord, P + 2 * bord, H)])
