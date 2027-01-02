"""Filets : ceux qu'on jette sur un tonneau, sur une lisse ou sur la table de celui qui les répare.

Le filet tombe pour de vrai (`drape.maille`), puis chaque côté de maille devient un fil et chaque croisement un nœud.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from .. import drape, usages
from ..catalogue import Produit, c_boite, objet
from ..formes import VENT, Maille, courbe, joint, masques, nettoie, unit
from ..pieces import rect


def noue(A, P, aretes, r=0.0026, noeud=0.0058, teinte=0.5, vent=None, noeuds=None) -> Maille:
    """Filet noué : un petit fil par côté de maille et un nœud à chaque croisement, en vraies formes.

    `noeuds` : combien de points, les premiers, portent un nœud ; les autres sont de simples plis du fil.
    """
    pl, z, mat = A.zone("Etoffe:filin1")
    a, b = P[aretes[:, 0]], P[aretes[:, 1]]
    d = b - a
    l = np.linalg.norm(d, axis=1)
    t = d / np.maximum(l, 1e-9)[:, None]
    g = np.where(np.abs(t[:, 1:2]) < 0.8, [[0, 1.0, 0]], [[1.0, 0, 0]])
    e = unit(np.cross(t, g))
    f = np.cross(t, e)
    n, k = len(aretes), 3
    w = 2 * np.pi * np.arange(k + 1) / k + A.r.uniform(0, 2 * np.pi, (n, 1))               # chaque fil tourné à sa façon : deux brins serrés ne scintillent pas
    N = np.cos(w)[..., None] * e[:, None] + np.sin(w)[..., None] * f[:, None]
    R = r * A.r.uniform(0.86, 1.14, (n, 1, 1))
    u0 = A.r.uniform(0, z.l - 0.1, n)
    V, NN, UV = [], [], []
    for q, du in ((a, 0 * l), (b, l)):
        V.append(q[:, None] + R * N)
        NN.append(N)
        UV.append(np.stack([np.broadcast_to((u0 + 1.6 * du)[:, None], (n, k + 1)), np.broadcast_to(np.linspace(0, 0.33, k + 1)[None] * z.h, (n, k + 1))], -1))
    V, NN, UV = (np.stack(x, 1).reshape(-1, x[0].shape[-1]) for x in (V, NN, UV))
    c = np.arange(k)
    T = np.concatenate([np.column_stack([c, c + 1, c + k + 2]), np.column_stack([c, c + k + 2, c + k + 1])])
    T = (T[None] + (2 * (k + 1) * np.arange(n))[:, None, None]).reshape(-1, 3)
    s = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]])                # nœuds : huit petites faces
    m = len(P)
    gros = np.where(np.arange(m) < (m if noeuds is None else noeuds), noeud, 1.25 * r)[:, None, None]
    K = (P[:, None] + gros * s[None] * A.r.uniform(0.75, 1.15, (m, 1, 3))).reshape(-1, 3)
    o = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    TK = (o[None] + (6 * np.arange(m))[:, None, None]).reshape(-1, 3) + len(V)
    uk = A.r.uniform(0, z.l - 0.1, m)[:, None] + 0.004 * s[None, :, 0]
    V, NN = np.vstack([V, K]), np.vstack([NN, np.tile(s, (m, 1))])
    UV = np.vstack([UV, np.stack([np.broadcast_to(uk, (m, 6)), 0.5 * z.h + 0.004 * np.broadcast_to(s[None, :, 1] + s[None, :, 2], (m, 6))], -1).reshape(-1, 2)])
    T = np.vstack([T, TK])
    h = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    faux = (h * NN[T].sum(1)).sum(1) < 0
    T[faux] = T[faux][:, ::-1]
    q = nettoie(Maille(V, unit(NN), pl.uv(z.nom, UV[:, 0], UV[:, 1]), masques(len(V), teinte), T, np.full(len(T), mat), np.zeros(len(T), int)))
    return q if vent is None else q.masque(VENT, vent)


def reseau(l, h, c=0.050, serre=0.78):
    """Nappe de filet à plat : nœuds en quinconce, côtés de maille de longueur `c`. Rend (points, côtés, rangées)."""
    w = 2 * c * math.sin(math.radians(45)) * serre
    d = math.sqrt(c ** 2 - (w / 2) ** 2)
    nc, nl = max(2, round(l / w)), max(2, round(h / d))
    i, j = np.meshgrid(np.arange(nl + 1), np.arange(nc + 1), indexing="ij")
    P = np.stack([(j + 0.5 * (i % 2)) * w - l / 2, i * d - h / 2, 0 * i], -1).reshape(-1, 3).astype(float)
    k = lambda a, b: a * (nc + 1) + b
    e = []
    for a in range(nl):
        for b in range(nc + 1):
            e.append((k(a, b), k(a + 1, b)))
            o = b + (1 if a % 2 else -1)
            if 0 <= o <= nc:
                e.append((k(a, b), k(a + 1, o)))
    return P, np.array(e), i.ravel()


def filet_tombe(A, plat, e, rang, P, volumes, tenus=None, lache=False, bords=(0, -1), flotteurs=7, souffle=0.20, pas=1300, epais=0.0055, frott=0.62) -> Maille:
    """Laisse tomber le filet `plat` depuis la position `P`, puis le noue, le borde de ralingues et y enfile des flotteurs de liège.

    Chaque côté de maille peut plier en son milieu : le fil épouse l'arête au lieu de la traverser. `bords` : rangées bordées ;
    la dernière porte les flotteurs. `souffle` : combien bouge au vent ce qui pend loin de tout.
    """
    n, c = len(P), np.linalg.norm(plat[e[0, 0]] - plat[e[0, 1]])
    k = n + np.arange(len(e))
    Q = np.vstack([P, (P[e[:, 0]] + P[e[:, 1]]) / 2])
    tours = [np.flatnonzero(rang == (rang.max() if b < 0 else b)) for b in bords]
    large = np.linalg.norm(plat[tours[0][0]] - plat[tours[0][1]])
    corde = np.vstack([np.column_stack([t[:-1], t[1:]]) for t in tours])                                  # la ralingue ne s'allonge pas, et se courbe sans se casser
    liens = np.vstack([np.column_stack([e[:, 0], k]), np.column_stack([k, e[:, 1]]), corde])
    lache = np.r_[np.tile(np.broadcast_to(lache, len(e)), 2), np.ones(len(corde), bool)]
    poses = np.linspace(3, len(tours[-1]) - 4, flotteurs).astype(int) + A.r.integers(-1, 2, flotteurs)     # un flotteur pèse plus que tous les noeuds voisins : il tire ses mailles en losanges
    masses = np.ones(len(Q))
    masses[np.concatenate(tours)] = 1.6
    masses[tours[-1][poses]] = 4.0
    Q = drape.maille(Q, liens, np.r_[np.full(2 * len(e), c / 2), np.full(len(corde), large)], tenus, volumes, pas=pas, epais=epais, frott=frott, amorti=0.975, lache=lache,
                     cordes=(np.vstack([np.column_stack([t[:-2], t[2:]]) for t in tours]), 1.85 * large), tenue=1.5, masses=masses)
    Q += A.r.normal(0, 0.0011, Q.shape)                                                                  # deux fils ne sont jamais exactement au même endroit
    libre = souffle * np.clip((drape.ecart(Q, volumes) - 0.02) / 0.15, 0, 1) ** 1.2
    if tenus is not None:
        libre *= np.clip(cKDTree(Q[tenus]).query(Q)[0] / 0.25, 0, 1)
    arbre = cKDTree(Q)

    def vent(x):
        l, i = arbre.query(x, 3)
        p = 1 / np.maximum(l, 1e-5)
        return (libre[i] * p).sum(1) / p.sum(1)

    a, m, b = Q[e[:, 0]], Q[k], Q[e[:, 1]]
    droit = (unit(m - a) * unit(b - m)).sum(1) > math.cos(math.radians(16))                               # un fil tendu n'a pas besoin de son milieu
    garde = np.concatenate([np.arange(n), k[~droit]])
    place = np.full(len(Q), -1)
    place[garde] = np.arange(len(garde))
    fils = np.vstack([e[droit], np.column_stack([e[~droit, 0], k[~droit]]), np.column_stack([k[~droit], e[~droit, 1]])])
    r = [noue(A, Q[garde], place[fils], vent=vent, noeuds=n)]
    r += [A.cable(Q[t], 0.0050, cotes=5, pas=1.0, bouts=("net", "net"), teinte=0.6, poils=30).masque(VENT, vent) for t in tours]
    t = tours[-1]
    for i in poses:
        x = unit(Q[t[i + 1]] - Q[t[i - 1]])
        y = unit(np.cross([0, 0, 1.0], x))
        m = liege(A)
        f = np.hypot(m.v[:, 0], m.v[:, 1]).max()
        o = Q[t[i]] + [0, 0, max(0.0, f + 0.001 - Q[t[i], 2]) if Q[t[i], 2] < 0.05 else 0.0]
        r.append(m.pose(np.column_stack([y, np.cross(x, y), x, o])).masque(VENT, float(vent(Q[t[i]][None])[0])))
    return joint(r)


def liege(A) -> Maille:
    """Flotteur de liège enfilé sur Z. Il a cogné la coque cent fois : ses bords s'émiettent, un ou deux éclats sont partis."""
    f, g = A.u(0.027, 0.032), A.u(0.019, 0.023)
    demi = [(f, 0.0), (f, 0.45 * g), (f - 0.0012, g - 0.0042), (f - 0.0042, g - 0.0010), (f - 0.0085, g), (0.5 * f, g), (0.0052, g)]
    m = A.tour([(r, -z) for r, z in demi[:0:-1]] + demi, "Terre:liege1", 30, v=(0.05, 0.95), teinte=A.u(0.1, 0.9))
    graine, eclats = int(A.r.integers(1 << 30)), [(A.u(0, 6.28), A.choix(-1, 1), A.u(0.006, 0.011), A.u(0.0020, 0.0042)) for _ in range(int(A.r.integers(1, 4)))]
    def ronge(p):
        r, a, s = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 1], p[:, 0]), np.sign(p[:, 2])
        bord = np.clip(1 - np.hypot(f - r, g - np.abs(p[:, 2])) / 0.0095, 0, 1)
        k = 0.0009 + 0.0021 * np.clip(usages.taches(p, graine, (0.017, 0.0075, 0.0038)) + 0.15, 0, 1)
        for a0, cote, large, creux in eclats:
            k = np.maximum(k, creux * (s == cote) * np.clip(1.6 - np.abs((a - a0 + math.pi) % (2 * math.pi) - math.pi) * f / large, 0, 1))
        return np.column_stack([p[:, :2] * (1 - 0.72 * k * bord / np.maximum(r, 1e-6))[:, None], p[:, 2] - 0.72 * s * k * bord])
    return m.deforme(ronge)


def filet_pose(A, x, l, h, haute, basse) -> Maille:
    """Filet jeté en travers d'une lisse : il pend des deux côtés, plus long devant (-Y). `haute`, `basse` : (z, largeur, hauteur) des lisses."""
    R, (z, e, ep) = A.r, haute
    plat, cotes, rang = reseau(l, h, 0.050, 0.80)
    k = math.radians(-19)                                                                                # jeté de travers : un coin traîne presque au sol, l'autre reste court
    u, t = math.cos(k) * plat[:, 0] - math.sin(k) * plat[:, 1], math.sin(k) * plat[:, 0] + math.cos(k) * plat[:, 1] - 0.10 * h
    dessus, ph = z + ep / 2 + 0.0055, R.uniform(0, 6.28, 6)                                              # t : 0 sur la lisse, négatif devant
    long = np.linspace(-0.6 * l, 0.6 * l, 240)
    serre = np.cumsum(np.interp(np.linspace(0, 1, 240), [0, 0.18, 0.36, 0.52, 0.74, 1], [0.80, 0.34, 0.76, 0.36, 0.80, 0.48])) * (long[1] - long[0])      # ici en paquets, là étalé
    x0 = np.interp(u, long, serre - serre[120])
    plis = np.sin(2 * math.pi * u / 0.36 + ph[0] + 0.9 * np.sin(1.9 * t + ph[1]))
    loin = np.clip(np.abs(t) - e / 2, 0, None)
    P = np.column_stack([x0 + 0.10 * loin * np.sin(3.1 * u + ph[2]), np.clip(t, -e / 2, e / 2) + np.sign(t) * (0.012 + 0.16 * loin + 0.035 * np.clip(loin / 0.2, 0, 1) * (1 + plis)), dessus + 0.02 * (1 + plis) - 0.93 * loin])
    P += R.normal(0, 0.003, P.shape)
    ligne = np.flatnonzero(np.abs(t) < 0.026)
    ligne = ligne[np.argsort(u[ligne])][::3]                                                             # accrochées aux échardes du dessus : entre elles, il fait des plis
    P[ligne, 1], P[ligne, 2] = R.uniform(-0.4, 0.4, len(ligne)) * e, dessus
    lisses = [drape.boite((0, 0, q[0]), (6.0, q[1] / 2, q[2] / 2), 0.010) for q in (haute, basse)]
    return filet_tombe(A, plat, cotes, rang, P, [*lisses, drape.plan(0.0)], ligne, bords=(-1, 0), flotteurs=7, souffle=0.12, pas=1200).deplace(x)


@objet("filet_jete", "Filet jeté", "peche", "Filet mis à sécher là où il y avait de la place ; se pose au pied du tonneau, sur le même point.",
       ("mailles nouées une à une, chaque nœud et chaque pli du fil modelés", "ralingue de chanvre au bord, flotteurs de liège usés par l'eau", "tombé de son vrai poids : il garde les paquets du jet"),
       ("jeté sur un tonneau, gardée : on devine les douves dessous", "pendu au mur : c'est filet_mural"), ("tonneau",), 96000, 0.0)
def filet_jete(A, v):
    haut, bout, ventre, creux, R = 0.900, 0.252, 0.306, 0.100, A.r                                       # le tonneau de la Maison Sauge
    plat, e, rang = reseau(2.05, 1.95, 0.050, 0.80)
    x0, y0, ph = plat[:, 0], plat[:, 1], R.uniform(0, 6.28, 6)
    pli = 0.5 + 0.5 * np.sin(2 * math.pi * x0 / 0.34 + ph[0] + 0.9 * np.sin(2.1 * y0 + ph[1]))
    x, y = 0.60 * x0 + 0.06 * np.sin(2.3 * y0 + ph[2]), 0.80 * y0 + 0.06 * np.sin(3.4 * x0 + ph[3])
    k = math.radians(34)                                                                                 # jeté de travers : un coin descend jusqu'au sol, l'autre reste court
    P = np.column_stack([math.cos(k) * x - math.sin(k) * y - 0.07, math.sin(k) * x + math.cos(k) * y - 0.15, haut + 0.03 + 0.14 * pli + 0.03 * np.sin(5.0 * y0 + ph[4])])
    P += R.normal(0, 0.003, P.shape)
    l = np.hypot(P[:, 0], P[:, 1])
    tenus = np.flatnonzero((np.abs(l - bout + 0.012) < 0.022) & (P[:, 1] > -0.09))                       # mailles prises sur la tranche des douves
    P[tenus, :2] *= ((bout - 0.012) / l[tenus])[:, None]
    P[tenus, 2] = haut + 0.0055
    bords = (0, -1) if P[rang == rang.max(), 1].mean() < P[rang == 0, 1].mean() else (-1, 0)
    m = filet_tombe(A, plat, e, rang, P, [drape.tonneau((0, 0, 0), haut, bout, ventre, creux), drape.plan(0.0)], tenus, bords=bords)
    return Produit(m, [])                                                                                # le tonneau porte déjà la collision


@objet("table_ramendeur", "Table de ramendeur", "peche", "Réparer les filets : le filet pend de la planche, la navette attend dans la maille.",
       ("chêne équarri, madriers du plateau creusés par l'usage", "filet noué à la planche de tête, qui passe le bord et finit par terre", "navette chargée, pelote et jauge laissées en plein travail"),
       ("table et planche de tête, gardée : elle suit la droite de la maison de référence", "simple banc, écarté : le filet n'y pend pas"), ("a",), 110000, 0.15)
def table_ramendeur(A, v):
    L, P, H, R, r = 1.30, 0.500, 0.745, A.r, []
    y = -P / 2
    for l in (0.182, 0.150, 0.168):                                                                      # trois madriers, jamais tout à fait au même niveau
        r.append(A.planche(L + A.u(-0.025, 0.02), l - 0.005, 0.056, "brut", ebreche=2.0, pas=0.16, teinte=A.u(0.15, 0.7)).deplace(A.u(-0.008, 0.008), y + l / 2, H - 0.028 + A.u(-0.002, 0.0015)))
        y += l
    # il coupe toujours au même endroit, devant lui ; la navette pique un peu plus loin, et ses manches ont arrondi le chant
    traits = []
    for k in range(38):
        a, l = math.radians(A.u(58, 118) if k % 6 else A.u(-25, 35)), A.u(0.018, 0.070) * (1.5 if k % 7 == 3 else 1.0)                  # le tranchant vers lui, en travers du fil
        o, d = np.array([-0.365 + 0.058 * R.normal(), -0.190 + 0.021 * R.normal(), H]), np.array([math.cos(a), math.sin(a), 0]) * l / 2
        traits.append((o - d, o + d, A.u(0.0010, 0.0019), A.u(0.0010, 0.0028)))
    for k in range(40):
        o = np.array([-0.415 + 0.045 * R.normal(), -0.125 + 0.030 * R.normal(), H])
        traits.append((o, o + [0.0014, 0, 0], A.u(0.0011, 0.0017), A.u(0.0016, 0.0032)))
    plateau = usages.arrondi(joint(r), (-0.64, -P / 2 + 0.0025, H), (0.08, -P / 2 + 0.0025, H), (0, 0, 1.0), (0, -1.0, 0), 0.017, graine=4)
    r = [usages.mains(usages.entailles(plateau, traits), [(-0.50, -0.222, H), (-0.14, -0.222, H)], 0.060, 1.0, graine=9)]
    X, Y = L / 2 - 0.085, P / 2 - 0.060
    for sx in (-1, 1):
        for sy in (-1, 1):
            tete = (sx, sy) == (-1, -1)
            x, y = (-L / 2 - 0.046, -Y) if tete else (sx * X, sy * Y)
            z = H + 0.026 if tete else H - 0.056
            r.append(A.poutre((x, y, -0.002), (x, y, z), 0.092, 0.092, "equarri", 0.008, haut=(0, 1, 0), pas=0.22, teinte=A.u(0.1, 0.6)))
            if tete:                                                                                     # le pied d'angle dépasse, cerclé pour ne pas fendre
                r.append(A.ceinture(rect(0.092, 0.092) + [x, y], H - 0.014, 0.034, "Metal:feuillard_f1", 0.0032, rivets=(0, 3)))
    for sy in (-1, 1):
        r.append(A.poutre((-L / 2 - 0.01, sy * Y, H - 0.112), (X, sy * Y, H - 0.112), 0.044, 0.108, "equarri", 0.006, haut=(0, 0, 1), pas=0.25, fleche=0.003, teinte=A.u(0.2, 0.6)))
        r.append(A.poutre((-L / 2 - 0.01, sy * Y, 0.190), (X, sy * Y, 0.190), 0.044, 0.072, "equarri", 0.006, haut=(0, 0, 1), pas=0.25, teinte=A.u(0.2, 0.6)))
    for k in range(3):
        r.append(A.planche(2 * X - 0.10, 0.128, 0.022, "brut", ebreche=1.5, pas=0.2).deplace(A.u(-0.01, 0.01), -0.137 + 0.137 * k, 0.2375))
    r += [A.poutre((x, -Y, 0.206), (x, Y, 0.206), 0.046, 0.042, "equarri", 0.004, haut=(0, 0, 1), pas=0.5) for x in (-0.40, 0.38)]                  # traverses : elles portent l'étagère
    r += [A.cheville((x, -Y - 0.022, H - 0.112 + A.u(-0.012, 0.012)), (0, -1, 0), 0.0105, A.u(0.003, 0.008)) for x in (-X + 0.02, X - 0.02)]
    # la planche de tête : deux fois plus haute que la table, ronde en haut, une cheville pour y nouer le filet
    b, xt, yt, zt = 0.118, -0.500, P / 2 + 0.034, 1.420
    a = np.linspace(0, math.pi, 15)
    c = np.vstack([[(-b, 0), (b, 0)], np.column_stack([b * np.cos(a), zt - b + b * np.sin(a)])])
    r.append(A.plaque(c, 0.056, "Bois:large2", 0.009, teinte=0.35, sens=1).rx(90).deplace(xt, yt, 0))
    o = np.array([xt + 0.010, yt - 0.028, 1.285])
    r.append(A.tube([o + [0, 0.02, -0.004], o + [0, -0.060, 0.012], o + [0, -0.118, 0.030]], np.array([0.0150, 0.0145, 0.0165]), "Bois:fut1", 10, bouts=0.5, tour=0.3, teinte=0.9))
    # le filet : froncé sur la cheville, il traverse la table en plis, passe le bord en quatre paquets et pend de travers
    haut_ = 1.66
    plat, e, rang = reseau(1.75, haut_, 0.050, 0.80)
    s, t, ph = plat[:, 0] / 1.75, plat[:, 1] / haut_ + 0.5, R.uniform(0, 6.28, 6)
    bord = 0.600 + 0.17 * (s + 0.5) + 0.022 * np.sin(9 * s + ph[2])                                      # il pend plus bas à gauche qu'à droite
    fronces, serre = np.array([-0.40, -0.135, 0.165, 0.43]), 0.046                                       # où le bord le retient, en part de sa largeur
    grille_ = np.linspace(-0.5, 0.5, 400)
    dense = 1 - 0.90 * np.exp(-((grille_[:, None] - fronces) / (1.25 * serre)) ** 2).max(1)              # en paquets là, étalé entre
    place = np.cumsum(dense) / dense.sum()
    x_bord = np.interp(s, grille_, -0.190 + 0.770 * place)
    u = np.clip(t / bord, 0, 1)
    bt = np.array([0.0, 0.30, 0.70, 1.0])
    chemin = np.array([o + [0.0, -0.062, -0.012], (-0.34, 0.02, 1.08), (-0.02, -0.07, 0.88), (0.195, -P / 2 - 0.004, H + 0.010)])
    C = np.column_stack([np.interp(u, bt, chemin[:, i]) for i in range(3)])
    large = np.interp(u, bt, [0.030, 0.26, 0.56, 0.770])
    plis = 2 * math.pi * s * 4.5 + ph[0] + 0.8 * np.sin(4 * t + ph[1])
    Q = C + np.column_stack([large * s, -0.20 * large * s * (1 - u), 0 * s]) + (0.045 * np.sin(plis) * np.interp(u, [0, 0.15, 0.7, 1], [0.15, 1, 1, 0.2]))[:, None] * np.array([0.1, -0.75, 0.66])
    Q[:, 0] += (x_bord - chemin[-1, 0] - large * s) * np.clip((u - 0.70) / 0.30, 0, 1)
    sous = np.clip(t - bord, 0, None) * haut_                                                            # ce qui a passé le bord : chaque paquet fait un pli rond en descendant
    creux = np.abs(s[:, None] - fronces).min(1)
    Q[:, 1] -= 0.030 * np.clip(sous / 0.06, 0, 1) + (0.10 * np.clip(creux / 0.14, 0, 1) + 0.022 * np.sin(2.1 * plis)) * np.clip(sous / 0.30, 0, 1)
    Q[:, 2] -= 0.98 * sous + 0.045 * np.clip(sous / 0.05, 0, 1)
    Q += R.normal(0, 0.002, Q.shape)
    tenus = np.flatnonzero(t < 0.035)
    pas_ = 1.0 / rang.max()
    prises = np.flatnonzero((np.abs(t - bord) < 0.62 * pas_) & (creux < serre))                          # accrochées aux échardes du bord ; entre elles, il pend en guirlande
    Q[prises, 1], Q[prises, 2] = -P / 2 - 0.0035 - 0.009 * R.random(len(prises)), H + 0.0035 + 0.010 * R.random(len(prises))
    Q[tenus] = o + np.column_stack([0.021 * np.sin(7 * s[tenus]), -0.060 - 0.012 * t[tenus] / 0.035 + 0.004 * np.cos(11 * s[tenus]), 0.004 + 0.021 * np.cos(7 * s[tenus])])
    bois = [drape.boite((0, 0, H - 0.028), (L / 2, P / 2, 0.028), 0.006), drape.boite((0, -Y, H - 0.112), (L / 2, 0.022, 0.054), 0.006), drape.boite((0, -Y, 0.190), (L / 2, 0.022, 0.036), 0.006),
            drape.boite((X, -Y, H / 2), (0.046, 0.046, H / 2), 0.008), drape.boite((xt, yt, zt / 2), (b, 0.028, zt / 2), 0.008), drape.plan(0.0)]
    r.append(filet_tombe(A, plat, e, rang, Q, bois, np.r_[tenus, prises], lache=(t < bord)[e[:, 0]], bords=(-1,), flotteurs=6, souffle=0.16, pas=1500))
    r.append(A.surliure(o + [0.004, -0.072, -0.004], (0.10, -0.25, -1.0), 0.0235, 0.034, segments=14, teinte=0.3))
    # en plein travail : la navette est restée dans la maille, son fil court à la pelote
    z = H + 0.003
    n = [A.plaque([(-0.100, -0.011), (0.060, -0.0125), (0.098, -0.003), (0.100, 0.0), (0.098, 0.003), (0.060, 0.0125), (-0.100, 0.011), (-0.088, 0.0)], 0.0045, "Bois:chant1", 0.0012, teinte=0.9)]
    n += [A.tube([(-0.088, w, 0.0036), (-0.030, 0.9 * w, 0.0044), (0.030, 0.8 * w, 0.0040)], 0.0013, "Etoffe:filin1", 5, bouts=True) for w in (-0.0066, -0.0033, 0.0, 0.0033, 0.0066)]
    r.append(joint(n).rz(28).deplace(-0.300, -0.085, z + 0.006))
    p = np.array([0.455, 0.120, z + 0.040])
    boule = [A.tour([(0.038 * math.cos(x), 0.038 * math.sin(x)) for x in np.linspace(-math.pi / 2, math.pi / 2, 9)], "Etoffe:filin1", 16, v=(0.1, 0.9))]
    w = np.linspace(0, 2 * math.pi, 21)[:-1]
    for _ in range(20):
        d = A.u(-0.55, 0.55)
        q = np.column_stack([np.cos(w) * math.cos(d), np.sin(w) * math.cos(d), np.full(20, math.sin(d))]) * 0.0392
        boule.append(A.tube(q, 0.0017, "Etoffe:filin1", 5, ferme=True).rx(A.u(0, 180)).rz(A.u(0, 360)))
    r.append(joint(boule).deplace(*p))
    fil = courbe([p + [-0.038, -0.006, -0.030], p + [-0.075, -0.015, -0.0385], (0.24, 0.155, z), (0.02, 0.105, z), (-0.13, 0.135, z), (-0.235, 0.040, z), (-0.215, -0.040, z + 0.004)], 0.02)
    r.append(A.tube(fil, 0.0013, "Etoffe:filin1", 5, bouts=True, haut=(0, 0, 1)))
    r.append(A.plaque(rect(0.088, 0.050), 0.007, "Bois:chant1", 0.0015, teinte=0.75).rz(-17).deplace(0.300, 0.060, z + 0.0035))                 # la jauge : elle donne la taille des mailles
    for x, y, a in ((-0.545, -0.110, 15), (-0.490, -0.165, 70)):
        m = liege(A)
        r.append(m.deplace(z=-float(m.v[:, 2].min())).rz(a).deplace(x, y, z - 0.002))
    for _ in range(7):                                                                                   # bouts de fil coupés
        a, l = A.u(0, 6.28), A.u(0.015, 0.035)
        q = np.array([A.u(-0.50, 0.55), A.u(-0.20, 0.20), z])
        r.append(A.tube(courbe([q, q + [l * math.cos(a), l * math.sin(a), 0], q + [1.7 * l * math.cos(a + 0.7), 1.7 * l * math.sin(a + 0.7), 0.001]], 0.006), 0.0012, "Etoffe:filin1", 4, bouts=True, haut=(0, 0, 1)))
    return Produit(joint(r), [c_boite(-0.02, 0, 0, L + 0.10, P, H), c_boite(xt, yt, 0, 0.24, 0.06, zt), c_boite(0.30, -0.33, 0, 0.75, 0.16, 0.62)])
