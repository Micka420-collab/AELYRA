"""Les objets du quai en fête : ce que les habitants tiennent, portent, et ce sur quoi ils s'assoient.

Chaque objet est une fonction sans hasard caché (la graine choisit la variante). Un objet tenu a son origine au milieu de
la prise, l'axe de la poignée en Z ; un meuble a la sienne au sol, au milieu. Centimètres, Z en haut.
Les mesures viennent des gestes : la caisse tombe entre les deux mains de `marche_porte`, le banc a la hauteur de `assis`.
"""
from __future__ import annotations

import numpy as np

from .solides import Objet, Solide, clou, corde, disque, finit, joint, planche, tige, tourne, _bosses
from .squelette import rot_axe

X, Y, Z = np.eye(3)


def tourne_de(axe, degres):
    return rot_axe(axe, np.radians(degres))


def courbe(points, n=40):
    """Courbe lisse qui passe par les points (Catmull-Rom), à pas régulier."""
    p = np.asarray(points, float)
    q = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    o = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, 24, endpoint=i == len(q) - 3)[:, None]
        a, b, c, d = q[i - 1:i + 3]
        o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    o = np.concatenate(o)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))])
    w = np.linspace(0, s[-1], n)
    return np.column_stack([np.interp(w, s, o[:, k]) for k in range(3)])


def _profil(points, pas=.35):
    """Arrondit une ligne brisée (rayon, hauteur) en points serrés."""
    p = np.asarray(points, float)
    c = courbe(np.column_stack([p[:, 0], np.zeros(len(p)), p[:, 1]]), max(int(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / pas), 8))
    return np.column_stack([np.maximum(c[:, 0], 1e-3), c[:, 2]])


# ---- boire et manger ----------------------------------------------------------------------------------------------
def gobelet(graine=0, plein=True) -> Objet:
    """Gobelet de grès à une anse. La couture de l'émail passe sous l'anse ; les doigts du potier sont restés dans la terre."""
    g = np.random.default_rng(90 + graine)
    z = np.linspace(.35, 8.35, 34)
    R = 3.05 + .68 * np.sin(np.clip((z - .2) / 7.2, 0, 1) * np.pi * .80) + .030 * _bosses(g, z, .55) + .018 * np.sin(z * 7.5)
    dehors = np.column_stack([R, z])
    pied = np.array([[1e-3, .28], [1.2, .27], [2.35, .25], [2.50, .05], [2.62, 0], [2.90, .02], [3.00, .14]])
    bord = np.array([[R[-1] - .01, 8.50], [R[-1] - .07, 8.62], [R[-1] - .17, 8.68], [R[-1] - .28, 8.62], [R[-1] - .36, 8.48]])
    zi = np.linspace(8.2, 1.2, 20)
    dedans = np.column_stack([np.interp(zi, z, R) - .42 - .10 * (8.2 - zi) / 7, zi])
    fond = np.array([[2.35, .85], [1.6, .72], [.8, .68], [1e-3, .67]])
    a0 = 25.6 * (graine % 4)
    corps = tourne(np.concatenate([dehors, bord[:3]]), 72, "gobelet", graine=graine, a0=a0, b0=0, phase=0)
    haut = dehors[:, 1].max()
    corps.uv[:, 1] = np.clip((haut + .32 - corps.v[:, 2]) * 1.12, .05, 9.9)          # la bande se lit du bord vers le pied
    corps.uv[:, 0] = a0 + np.repeat(np.arange(73), len(dehors) + 3) / 72 * 25.6
    base = tourne(np.concatenate([pied, dehors[:1]]), 72, "gobelet", graine=graine, a0=a0)
    base.uv[:, 1] = np.clip(9.2 + .18 * np.hypot(base.v[:, 0], base.v[:, 1]) / 3, 0, 9.9)
    creux = tourne(np.concatenate([bord[2:], dedans, fond]), 72, "gobelet", graine=graine, a0=a0 + 9)
    creux.uv[:, 1] = np.clip(1.15 + .22 * (8.7 - creux.v[:, 2]), .2, 2.8)
    creux.ton(.36)
    r = lambda h: float(np.interp(h, z, R))
    c = courbe([[-r(7.3) + .25, 0, 7.35], [-r(7.3) - .9, 0, 7.75], [-r(5) - 2.35, 0, 6.6], [-r(4) - 2.45, 0, 4.7], [-r(3) - 1.3, 0, 2.9], [-r(2.4) + .25, 0, 2.25]], 30)
    s = np.linspace(0, 1, 30)
    e = .47 + .34 * np.exp(-(s / .09) ** 2) + .30 * np.exp(-((1 - s) / .08) ** 2)
    anse = tige(c, e, 14, "gobelet", plat=.62, haut=(0, 1, 0), bouts=False, a0=a0 + 40, b0=0, graine=graine, use=.25 * np.sin(np.pi * s), profil=lambda p, t: 1 - .10 * np.cos(2 * p) ** 8)
    anse.uv[:, 1] = 2.0 + .35 * np.mod(anse.uv[:, 1], 3.0)
    o = [corps, base, creux, anse]
    if plein:
        o.append(disque(r(7.1) - .40, 7.1, "cidre", graine=graine, bord=.07))
    o = joint(*o).marque(lambda v: .30 * np.exp(-((v[:, 2] - 8.6) / .35) ** 2))
    o = o.pose(t=(0, 0, -4.4))
    return finit("Gobelet", o, portee=5.0, graine=graine, boites=[((0, 0, 0), (3.8, 3.8, 4.4))])


def _cuillere(L=17.5, graine=0) -> Solide:
    """Cuillère de bois taillée au couteau : facettes sur le manche, bord du cuilleron mangé par les dents."""
    g = np.random.default_rng(graine + 5)
    n, m = 30, 16
    u = np.linspace(0, 1, n)
    larg = np.where(u < .36, 2.05 * np.sqrt(np.clip(1 - ((u - .18) / .19) ** 2, 0, 1)), 0)
    larg = np.maximum(larg, np.interp(u, [0, .30, .40, .8, .97, 1], [.05, .55, .42, .48, .55, .25]))
    ep = np.interp(u, [0, .1, .3, .42, .8, 1], [.20, .30, .42, .50, .42, .25])
    a = np.linspace(0, 2 * np.pi, m + 1)
    x = (u - .18) * L
    creux = np.clip(1 - ((u - .18) / .165) ** 2, 0, 1)
    p = np.stack([np.broadcast_to(x, (m + 1, n)), np.cos(a)[:, None] * larg, np.sin(a)[:, None] * ep], -1)
    dessus = np.sin(a)[:, None] > 0
    w = np.clip(1 - (p[..., 1] / np.maximum(larg, .1)) ** 2, 0, 1)
    p[..., 2] -= np.where(dessus, 1.15 * creux * w + .0, .75 * creux * w) * (u < .40)
    p[..., 2] += .9 * np.sin(np.clip((u - .30) / .7, 0, 1) * np.pi * .9) + .03 * _bosses(g, u * L, 1.1)
    from .solides import grille
    o = grille(p[:, ::1], np.stack([p[..., 0] + 20 + 11 * graine, 2.5 + p[..., 1] + .5 * p[..., 2]], -1), "frene", .35 * (u > .5) + .2, .40, retourne=True)
    return o


def ecuelle(graine=0, plein=True) -> Objet:
    """Écuelle tournée dans un morceau de noyer, fendue un jour et recousue de trois agrafes de cuivre."""
    g = np.random.default_rng(40 + graine)
    dehors = _profil([[1e-3, .30], [2.6, .28], [3.2, .05], [3.7, .05], [3.9, .55], [5.4, 1.6], [6.6, 3.1], [7.15, 4.7], [7.22, 5.35]], .22)
    bord = np.array([[7.16, 5.52], [7.02, 5.60], [6.86, 5.56], [6.76, 5.42]])
    dedans = _profil([[6.72, 5.2], [6.5, 4.2], [5.7, 2.6], [4.1, 1.35], [2.0, .92], [1e-3, .85]], .25)
    d = dehors.copy()
    d[:, 0] += .022 * np.sin(d[:, 1] * 11 + graine) * (d[:, 1] > .6)
    bois = tourne(np.concatenate([d, bord, dedans]), 72, "noyer", "dessus", graine=graine + 1, ovale=.012, houle=.03, teinte=.52 - .05 * (graine % 3))
    bois.marque(lambda v: .45 * np.exp(-((v[:, 2] - 5.55) / .3) ** 2) + .22 * (np.hypot(v[:, 0], v[:, 1]) > 6.4))
    o = [bois]
    if graine % 2 == 0:
        a0 = g.uniform(.6, 2.2)
        for k, h in enumerate((4.9, 4.0, 3.1)):
            r = float(np.interp(h, dehors[:, 1], dehors[:, 0]))
            a = a0 + np.linspace(-.13, .13, 9) * (1 - .1 * k)
            c = np.column_stack([(r + .07 + .05 * np.cos(np.linspace(-1.5, 1.5, 9))) * np.cos(a), (r + .07) * np.sin(a), h + np.linspace(-.1, .1, 9)])
            c[0, :2] *= .965
            c[-1, :2] *= .965
            o.append(tige(c, .085, 7, "cuivre", plat=.7, graine=k, use=.5))
    if plein:
        o.append(disque(6.18, 3.75, "soupe", seg=56, bord=.10, graine=graine))
        R = tourne_de(Y, -24) @ tourne_de(X, 8)
        o.append(_cuillere(17.5, graine).pose(tourne_de(Z, 35 + 40 * graine) @ R, np.array([0, 0, 4.3]) + tourne_de(Z, 35 + 40 * graine) @ np.array([.8, 0, 0])))
    o = joint(*o).pose(t=(0, 0, -2.2))
    return finit("Ecuelle", o, portee=7.0, graine=graine, boites=[((0, 0, .6), (7.2, 7.2, 2.8))])


# ---- porter --------------------------------------------------------------------------------------------------------
def caisse(graine=0) -> Objet:
    """Caisse de quai : 56 × 40 × 34 cm, quatre montants, planches clouées, une poignée de corde à chaque bout."""
    g = np.random.default_rng(300 + graine)
    L, l, h, e = 56.0, 40.0, 34.0, 1.7
    o = []
    for sx in (-1, 1):                                          # montants dans les coins, dedans
        for sy in (-1, 1):
            o.append(planche(h - 1.0, 4.2, 3.4, "chene_etroit", graine=graine * 50 + 7 + 3 * sx + sy).pose(tourne_de(Y, 90), (sx * (L / 2 - e - 2.1), sy * (l / 2 - e - 1.8), h / 2)))
    haut = 0.6
    for r, hh in enumerate((10.6, 11.2, 10.4)):                 # trois rangs de planches, jointives à peu près
        z = haut + hh / 2
        for k, s in enumerate((-1, 1)):
            j = g.uniform(-.35, .35)
            o.append(planche(L + j, hh - g.uniform(.15, .6), e, graine=graine * 50 + 20 + r * 4 + k, usees=(1.3, .9, .9, 1.3)).pose(tourne_de(Z, g.normal() * .25) @ tourne_de(X, 90 * 1.0) @ np.eye(3), (j / 2, s * (l / 2 - e / 2), z)))
            b = planche(l - 2 * e - .1, hh - g.uniform(.15, .6), e, graine=graine * 50 + 22 + r * 4 + k, usees=(1.3, .9, .9, 1.3))
            o.append(b.pose(tourne_de(Z, 90) @ tourne_de(X, 90), (s * (L / 2 - e / 2), 0, z)))
            for sx in (-1, 1):                                  # deux clous par planche et par montant
                for dz in (-.27, .27):
                    p = np.array([sx * (L / 2 - 3.9 + g.normal() * .35), s * (l / 2), z + dz * hh + g.normal() * .3])
                    o.append(clou(p, [0, s, 0], g.uniform(.42, .55), .16, int(g.integers(1e6))))
                    q = np.array([s * (L / 2), sx * (l / 2 - 3.4 + g.normal() * .3), z + dz * hh + g.normal() * .3])
                    o.append(clou(q, [s, 0, 0], g.uniform(.42, .55), .16, int(g.integers(1e6))))
        haut += hh
    for k in range(4):                                          # le fond
        o.append(planche(L - 2 * e - .2, 9.0, 1.4, graine=graine * 50 + 60 + k).pose(t=(0, (k - 1.5) * 9.15, 1.4)))
    for s in (-1, 1):                                           # deux tasseaux sous la caisse, pour passer les doigts
        o.append(planche(l - .6, 3.6, 1.5, "chene_etroit", graine=graine * 50 + 70 + s).pose(tourne_de(Z, 90), (s * 20.0, 0, -.1)))
    for k in range(4):                                          # couvercle à claire-voie
        o.append(planche(L - .4 + g.uniform(-.3, .3), 8.9, 1.5, graine=graine * 50 + 80 + k, usees=(1.6, 1.6, .8, .8)).pose(tourne_de(Z, g.normal() * .4), (0, (k - 1.5) * 10.0, h + .35)))
        for sx in (-1, 1):
            o.append(clou((sx * (L / 2 - 1.3 + g.normal() * .15), (k - 1.5) * 10.0 + g.normal() * 1.4, h + 1.08), Z, .48, .16, int(g.integers(1e6))))
    for s in (-1, 1):                                           # poignées : la corde passe dans deux trous et se noue dedans
        x = s * (L / 2 + .2)
        c = courbe([[x - s * 2.6, -6.0, 23.6], [x + s * .6, -6.0, 23.4], [x + s * 2.6, -4.6, 21.9], [x + s * 3.3, 0, 21.2], [x + s * 2.6, 4.6, 21.9], [x + s * .6, 6.0, 23.4], [x - s * 2.6, 6.0, 23.6]], 60)
        o.append(corde(c, .92, graine=graine * 9 + s, use=.55 * np.ones(1)[0], teinte=.44))
        for y in (-6.0, 6.0):
            o.append(tourne([[.95, 0], [1.05, .18], [1.45, .22], [1.5, .10], [1.5, 0]], 16, "fer", graine=int(y) + 20).pose(tourne_de(Y, 90 * s), (s * L / 2, y, 23.5)))
    o = joint(*o).marque(lambda v: .30 * np.clip((v[:, 2] - h) / 1.0, 0, 1))
    return finit("Caisse", o.pose(t=(0, 0, .85)), rayons=32, portee=18, graine=graine, boites=[((0, 0, 18), (28, 20, 18))],
                 prises={"poignee_l": ((31.5, 0, 22.1), (0, 1, 0)), "poignee_r": ((-31.5, 0, 22.1), (0, 1, 0))})


# ---- s'asseoir ------------------------------------------------------------------------------------------------------
def _pied(haut, bas, r0, r1, graine, zone="chene_etroit") -> Solide:
    """Pied taillé à la plane : huit pans, plus fort en haut."""
    c = np.linspace(haut, bas, 12)
    g = np.random.default_rng(abs(graine))
    r = np.linspace(r0, r1, 12) * (1 + .03 * _bosses(g, np.arange(12.), 2))
    k = 8
    pans = lambda p, s: np.cos(np.pi / k) / np.cos(np.mod(p + .2, 2 * np.pi / k) - np.pi / k) * .5 + .5
    return tige(c, r, 32, zone, graine=graine, profil=pans, teinte=g.uniform(.4, .6))


def banc(graine=0) -> Objet:
    """Banc de quai : deux plateaux de chêne creusés par les assises, quatre pieds chassés à travers, leurs coins visibles."""
    g = np.random.default_rng(500 + graine)
    L, l, h, e = 150.0, 38.0, 44.0, 4.6
    def assise(p):
        x = p[..., 0]
        creuse = .55 * (np.exp(-((x + 36) / 21) ** 2) + np.exp(-((x - 36) / 21) ** 2)) * np.exp(-(p[..., 1] / 15) ** 2)
        q = p.copy()
        q[..., 2] -= creuse * (p[..., 2] > 0)
        return q
    o = []
    for k, s in enumerate((-1, 1)):
        q = planche(L + g.uniform(-.8, .8), l / 2 - .35, e, "chene", graine=graine * 20 + k, r=.55, usees=(1.8, .8, 1, 1.2) if s > 0 else (.8, 1.8, 1.2, 1), pas=2.4)
        q = q.pose(t=(0, s * l / 4, 0))
        q.v = assise(q.v)
        o.append(q.pose(t=(0, 0, h - e / 2)))
    for sx in (-1, 1):
        o.append(planche(l - 3, 8.0, 3.2, "chene", graine=graine * 20 + 5 + sx).pose(tourne_de(Z, 90), (sx * 55, 0, h - e - 1.6)))       # traverse sous l'assise
        for sy in (-1, 1):
            haut, bas = np.array([sx * 55, sy * 10.5, h - .15]), np.array([sx * 63, sy * 17.0, 0])
            o.append(_pied(haut, bas, 2.25, 1.75, graine * 20 + 9 + 2 * sx + sy))
            o.append(planche(4.1, .55, .5, "frene", "bout_rond", graine=graine + 3 * sx + sy, r=.08, pas=1.0).pose(tourne_de(Z, 90 + g.normal() * 8), (*haut[:2], h + .12)))
    c = np.linspace([-58.5, 0, 15], [58.5, 0, 15], 30)
    c[:, 2] += .6 * np.sin(np.linspace(0, np.pi, 30))
    for sx in (-1, 1):
        o.append(tige(np.linspace([sx * 60.2, -15, 15.2], [sx * 60.2, 15, 15.2], 10), 1.35, 20, "frene", graine=sx + 3, teinte=.45))
    o.append(tige(c, 1.5, 20, "frene", graine=graine + 2, teinte=.42, use=.35 * np.sin(np.linspace(0, np.pi, 30))))
    o = joint(*o).marque(lambda v: np.where(v[:, 2] > h - 1.6, .30 + .55 * np.exp(-((np.abs(v[:, 0]) - 36) / 24) ** 2), 0))
    return finit("Banc", o, sol=0.0, rayons=40, portee=30, graine=graine, boites=[((0, 0, h - 2.5), (75, 19, 2.5)), ((-58, 0, 20), (6, 17, 20)), ((58, 0, 20), (6, 17, 20))], prises={"assise_g": ((-36, 0, 43.4), (0, 0, 1)), "assise_d": ((36, 0, 43.4), (0, 0, 1))})


def tabouret(graine=0, h=44.0) -> Objet:
    """Tabouret à trois pieds ; celui d'Indélébelle a les pieds sciés (h = 33)."""
    R, e = 17.5, 3.8
    plat = _profil([[1e-3, -e], [R - 1.6, -e], [R - .5, -e + .35], [R, -e + 1.2], [R, -1.1], [R - .35, -.35], [R - 1.3, 0], [R - 4.5, -.18], [R * .45, -.75], [1e-3, -.85]], .55)
    dessus = tourne(plat, 84, "chene", "dessus", graine=graine, houle=.05, teinte=.5)
    o = [dessus.pose(t=(0, 0, h))]
    o[0].marque(lambda v: np.where(v[:, 2] > h - 1.3, .45 + .25 * (np.hypot(v[:, 0], v[:, 1]) > R - 2.0), 0))
    for k in range(3):
        a = 2 * np.pi * k / 3 + .3
        d = np.array([np.cos(a), np.sin(a), 0])
        haut, bas = d * 10.0 + Z * (h - .65), d * (10.0 + 6.5 * h / 44) + Z * 0
        o.append(_pied(haut, bas, 1.95, 1.5, graine * 7 + k, "frene"))
        o.append(planche(3.4, .5, .5, "chene_etroit", "bout_rond", graine=k, r=.07, pas=1.0).pose(tourne_de(Z, np.degrees(a) + 90), (*haut[:2], h - .50)))
    b = [np.array([np.cos(2 * np.pi * k / 3 + .3), np.sin(2 * np.pi * k / 3 + .3), 0]) * (10 + 6.5 * h / 44 * (1 - z / h)) + Z * z for k, z in ((0, h * .36), (1, h * .36), (2, h * .36))]
    for k in range(3):
        o.append(tige(np.linspace(b[k], b[(k + 1) % 3], 9), .95, 16, "frene", graine=k + 40, teinte=.45, use=.3 * (k == 0)))
    return finit("Tabouret" if h > 40 else "Tabouret_Bas", joint(*o), sol=0.0, rayons=40, portee=22, graine=graine, boites=[((0, 0, h / 2), (15, 15, h / 2))], prises={"assise": ((0, 0, h - .8), (0, 0, 1))})


OBJETS = {"Gobelet": lambda: gobelet(0), "Gobelet_B": lambda: gobelet(1), "Gobelet_C": lambda: gobelet(2), "Ecuelle": lambda: ecuelle(0), "Ecuelle_B": lambda: ecuelle(1), "Caisse": lambda: caisse(0), "Caisse_B": lambda: caisse(1),
          "Banc": lambda: banc(0), "Tabouret": lambda: tabouret(0), "Tabouret_Bas": lambda: tabouret(1, 33.0)}
