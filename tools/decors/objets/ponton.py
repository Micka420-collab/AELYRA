"""Ce que montre l'image du ponton choisie par Micka : treuil, bitte de chêne, garde-corps, lanterne posée, filet, nasse.

Ici la forme porte le détail : les torons des cordages, les gerces du bois et les mailles du filet sont de vrais volumes.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

from ..catalogue import Produit, c_boite, c_cylindre, objet
from ..formes import AO, BORD, DEPOT, NEUF, Maille, courbe, grille, joint, masques, nettoie, unit
from ..bruits import lisse
from ..pieces import au_sol, empile, feu, rect
from ..terrain import bruit
from .. import usages
from ..usure import BOIS, TEMPS, coupe
from ..usure import cotes as cotes_de
from .filets import filet_pose


# ------------------------------------------------------------------------------------------------ formes communes
def peau(A, P, uv, zone, teinte=None, dehors=None) -> Maille:
    """Surface lisse sur une grille de points quelconque : normales tirées des triangles, tournées vers `dehors`."""
    pl, z, mat = A.zone(zone)
    nl, nc = P.shape[:2]
    v, t = P.reshape(-1, 3), grille(nl, nc)
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, t[:, k], f)
    n = unit(n)
    if dehors is not None and np.einsum("ij,ij->i", n, np.broadcast_to(dehors, P.shape).reshape(-1, 3)).sum() < 0:
        n, t = -n, t[:, ::-1]
    return nettoie(Maille(v.copy(), n, pl.uv(z.nom, uv[..., 0].ravel(), uv[..., 1].ravel()), masques(len(v), A.u() if teinte is None else teinte), t, np.full(len(t), mat), np.zeros(len(t), int)))


def soude_normales(mm) -> Maille:
    """Bandes voisines d'une même peau : les sommets confondus prennent la même normale, la couture disparaît."""
    m = joint(mm, False)
    _, i = np.unique(np.round(m.v, 6), axis=0, return_inverse=True)
    n = np.zeros((i.max() + 1, 3))
    np.add.at(n, i.ravel(), m.n)
    m.n[:] = unit(n[i.ravel()])
    return m


def fut(A, profil, fentes=9, zone="Bois:fut1", segments=54, teinte=None, creux=0.011, bosse=0.0035, rides=0, relief=0.0026, gorges=(), cote=None) -> Maille:
    """Tronc debout autour de Z, gercé pour de vrai : chaque fente est un creux qui s'ouvre, serpente et se referme.

    `rides` : le bois tendre que le sel a mangé entre les veines dures, en sillons fins qui commencent et finissent où ils veulent.
    `gorges` : (hauteur, profondeur, demi-largeur) de ce que les amarres ont scié, plus fort là où `cote(angle)` vaut 1 ; le fond en est lisse.
    """
    R = A.r
    q = np.asarray(profil, float)
    zg = [h + w * np.array([-1.35, -1.0, -0.94, -0.72, -0.36, 0, 0.36, 0.72, 0.94, 1.0, 1.35]) for h, _, w in gorges]
    if gorges:                                                                                          # des rangs de plus, juste là où la corde a mordu
        z = np.unique(np.round(np.concatenate([q[:, 1], *zg]), 5))
        dans = np.any([np.abs(z - h) < 1.35 * w for h, _, w in gorges], 0)
        propre = np.isin(z, np.round(np.concatenate(zg), 5))
        z = z[~dans | propre]
        q = np.column_stack([np.interp(z, q[:, 1], q[:, 0]), z])
    pl, zo, _ = A.zone(zone)
    bandes = max(1, round(2 * math.pi * q[:, 0].max() / zo.h))
    ph = R.uniform(0, 6.28, 6)
    f = [dict(a=(k + R.uniform(0.15, 0.85)) * 2 * math.pi / fentes, c=R.uniform(q[0, 1], q[-1, 1]), l=R.uniform(0.25, 0.75) * np.ptp(q[:, 1]), w=R.uniform(0.0028, 0.0062), p=creux * R.uniform(0.35, 1.0)) for k in range(fentes)]
    r0 = float(q[:, 0].mean())
    a = [np.linspace(0, 2 * math.pi, segments, endpoint=False), 2 * math.pi * np.arange(bandes + 1) / bandes]
    for x in f:
        a.append(x["a"] + np.array([-2.4, -1.0, -0.42, 0.0, 0.42, 1.0, 2.4]) * x["w"] / r0)
    if rides:
        pas = R.gamma(3.2, 1.0, rides) + 0.9
        ar = (np.cumsum(pas) / pas.sum() * 2 * math.pi + R.uniform(0, 6.28)) % (2 * math.pi)
        wr, pr = np.where(R.random(rides) < 0.22, R.uniform(0.0022, 0.0036, rides), R.uniform(0.0010, 0.0021, rides)), relief * np.clip(R.gamma(2.2, 0.42, rides), 0.25, 2.2)
        a = [np.concatenate([a[0][::3], a[1]]), *a[2:], *(ar[:, None] + np.array([-1.9, -0.8, 0.0, 0.8, 1.9]) * wr[:, None] / r0).T]
    a = np.concatenate(a)

    a = np.unique(np.round(a, 5))
    a = a[(a >= 0) & (a <= round(2 * math.pi, 5))]
    garde = np.concatenate([[True], np.diff(a) > (0.0009 if rides else 0.0022) / r0])
    for k in range(bandes + 1):                                                                         # la couture des bandes reste toujours là
        garde[np.argmin(np.abs(a - 2 * math.pi * k / bandes))] = True
    a = a[garde]
    z = q[:, 1]
    derive = 0.045 * np.sin(2.1 * z + ph[0]) + 0.018 * np.sin(6.3 * z + ph[1])                          # le fil du bois tourne un peu
    use, scie = np.zeros((len(q), len(a))), np.zeros((len(q), len(a)))
    for h, p, w in gorges:
        x = np.abs(z - h)[:, None] / w
        c = np.ones((1, len(a))) if cote is None else cote(a)[None]
        scie = np.maximum(scie, p * c * np.sqrt(np.clip(1 - x ** 2, 0, 1)) - 0.0011 * c * np.exp(-((x - 1.10) / 0.12) ** 2))        # lèvre : le bois refoulé fait un bourrelet
        use = np.maximum(use, np.clip(c * 2.2, 0, 1) * np.clip((1.12 - x) / 0.2, 0, 1))
    e = np.zeros((len(q), len(a)))
    for x in f:
        d = (a[None] - x["a"]) * r0 / x["w"]
        long = np.clip(1 - ((z - x["c"]) / (0.5 * x["l"])) ** 2, 0, 1)[:, None]
        e -= x["p"] * np.sqrt(long) * np.exp(-1.1 * d ** 2) - 0.0008 * long * np.exp(-1.4 * (np.abs(d) - 2.2) ** 2)
    c = np.cos(a)[None], np.sin(a)[None]
    e += bosse * (0.6 * np.sin(2 * a + ph[2] + 1.7 * z[:, None]) + 0.4 * np.sin(5 * a + ph[3] - 2.3 * z[:, None])) * np.clip(q[:, :1] / r0, 0, 1)
    if rides:
        o = np.argsort(ar)
        ar, wr, pr = ar[o], wr[o], pr[o]
        i = np.searchsorted(ar, a) % rides
        g = (i - 1) % rides
        ecart = lambda k: np.abs((a - ar[k] + math.pi) % (2 * math.pi) - math.pi) * r0
        vie = np.clip(0.45 + 0.55 * np.sin(z[:, None] * R.uniform(3, 9, rides) + R.uniform(0, 6.28, rides)) + 0.45 * np.sin(z[:, None] * R.uniform(14, 26, rides) + R.uniform(0, 6.28, rides)), 0, 1.25)
        creuse = np.maximum(pr[i] * vie[:, i] * np.exp(-(ecart(i) / wr[i]) ** 2), pr[g] * vie[:, g] * np.exp(-(ecart(g) / wr[g]) ** 2))
        entre = ecart(i) + ecart(g)
        dos = 0.16 * relief * np.clip(4 * ecart(i) * ecart(g) / np.maximum(entre, 1e-6) ** 2, 0, 1) * np.clip(entre / 0.010, 0, 1.3)                       # la veine dure reste en dos d'âne
        e += (dos[None] - creuse) * (1 - 0.90 * use)
    e -= scie
    r = np.clip(q[:, :1] + e, 0, None)
    penche = 0.010 * np.sin(a + ph[4])[None] * np.clip(np.minimum(z - z[0], z[-1] - z) / 0.20, 0, 1)[:, None] if gorges else np.zeros((len(q), len(a)))      # aucune amarre ne tire à plat
    b = a[None] + derive[:, None]
    P = np.stack([r * np.cos(b), r * np.sin(b), z[:, None] + penche], -1)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    u0, teinte = A.u(0, zo.l), A.u(0.25, 0.6) if teinte is None else teinte
    k = zo.h * bandes / (2 * math.pi * r0)
    mm = []
    for i in range(bandes):
        j = (a >= 2 * math.pi * i / bandes - 1e-4) & (a <= 2 * math.pi * (i + 1) / bandes + 1e-4)
        uv = np.stack([u0 + (s[:, None] + penche[:, j]) * k, np.broadcast_to(((a[j] * bandes / (2 * math.pi) - i).clip(0, 1) * zo.h)[None], (len(q), j.sum()))], -1)
        x = peau(A, P[:, j], uv, zone, teinte, np.stack([c[0][:, j].repeat(len(q), 0), c[1][:, j].repeat(len(q), 0), np.zeros((len(q), j.sum()))], -1))
        if rides:                                                                                       # le sel l'a mangé, personne ne l'a raboté : aucune arête à vif
            x = x.masque(NEUF, 1.0)
        if gorges:                                                                                      # lustré au fond, brut autour
            x = x.masque(DEPOT, 1.25 * usages.MAIN * use[:, j].ravel())
        mm.append(x)
    return soude_normales(mm)


def bois_debout(A, R, fleche=0.0, fentes=5, creux=0.010, teinte=0.3, ao=0.8, anneaux=15, segments=56) -> Maille:
    """Bout d'un tronc, face à +Z, le bord à z = 0 : des cernes, et des fentes de séchage. La plus longue part du coeur et s'ouvre à
    mi-chemin, une autre lui répond presque en face ; les petites restent près du coeur."""
    z = A.zone("Bois:bout_rond1")[1]
    a0 = A.u(0, 6.28)
    f = [dict(a=a0 + (0.0, math.pi + A.u(-0.45, 0.45))[k] if k < 2 else a0 + math.pi * A.u(0.25, 0.80) * (1 if k % 2 else -1), l=((0.90, 0.62)[k] if k < 2 else A.u(0.22, 0.48)) * R,
              w=((0.0040, 0.0028)[k] if k < 2 else A.u(0.0014, 0.0022)) * min(1.0, R / 0.12), p=creux * ((1.0, 0.7)[k] if k < 2 else A.u(0.25, 0.45)), s=A.u(0, 6.28)) for k in range(fentes)]
    a = [np.linspace(0, 2 * math.pi, segments, endpoint=False)]
    for x in f:
        a.append(x["a"] + np.array([-0.24, -0.11, -0.05, -0.022, -0.010, 0.0, 0.010, 0.022, 0.05, 0.11, 0.24]))
    a = np.unique(np.round(np.concatenate(a) % (2 * math.pi), 4))
    a = a[np.concatenate([[True], np.diff(a) > 0.004])]
    a = np.append(a, a[0] + 2 * math.pi)
    gros, plis = R > 0.15, 0.070 + 0.050 * np.arange(12)                                                 # au-delà, le bout peint serait étiré : ses cernes se replient vers le coeur, à leur vraie taille
    d = np.concatenate([[0.004 * R], R * np.linspace(0.05, 1.0, anneaux) ** 0.9])
    if gros:
        d = np.unique(np.concatenate([d, plis[plis < R]]))
        d = d[np.concatenate([[True], np.diff(d) > 0.0012]) | np.isin(d, plis)]
    d = d[:, None]
    dome = fleche * (1 - (d / R) ** 2)
    h = dome * np.ones_like(a)
    for x in f:
        serpente = x["a"] + 0.05 * np.sin(9 * d / R + x["s"]) * (d / R)
        ecart = np.abs((a[None] - serpente + math.pi) % (2 * math.pi) - math.pi) * d
        long = np.sin(math.pi * np.clip(d / x["l"], 0, 1) ** 0.75) ** 0.8
        h = h - x["p"] * long * np.exp(-(ecart / (x["w"] * (0.30 + 0.70 * long))) ** 2)
    P = np.stack([d * np.cos(a) - 0.258 * (R - d), d * np.sin(a) - 0.072 * (R - d), h], -1)              # le coeur est là où les cernes peints le mettent, jamais au milieu
    if gros:
        q = np.where(d <= plis[0], d, 0.020 + np.abs((d - 0.120 + 0.050) % 0.100 - 0.050))
        uv = np.stack([0.375 * z.l + q * np.cos(3 * a), 0.535 * z.h - q * np.sin(3 * a)], -1)
    else:
        uv = np.stack([(0.5 + 0.485 * P[..., 0] / R) * z.l, (0.5 - 0.485 * P[..., 1] / R) * z.h], -1)
    m = peau(A, P, uv, "Bois:bout_rond1", teinte, np.broadcast_to([0.0, 0.0, 1.0], P.shape))
    k = np.arange(0, len(m.v), len(a))                                                                   # la couture du tour : mêmes normales des deux côtés
    m.n[k] = m.n[k + len(a) - 1] = unit(m.n[k] + m.n[k + len(a) - 1])
    fond = np.clip((dome - h) / creux, 0, 1).ravel()
    return m.masque(AO, ao * (1 - 0.85 * fond)).masque(DEPOT, -np.clip(1.6 * fond, 0, 1))                  # la crasse des années est restée au fond des fentes


def polit(m: Maille, touche, reste=0.45, pas=0.045, tours=4) -> Maille:
    """Là où une corde frotte, le bois se polit et s'éclaircit. `touche(sommets)` : 1 au plus fort du frottement, 0 ailleurs.
    Les grandes faces n'ont de sommets que sur leurs bords : elles en reçoivent d'abord assez pour porter la trace."""
    for _ in range(tours):
        i, j = cotes_de(m)
        x = np.linspace(0, 1, 7)[:, None, None]
        vu = touche((m.v[i] * (1 - x) + m.v[j] * x).reshape(-1, 3)).reshape(7, -1).max(0) > 0.03
        c = vu & (np.linalg.norm(m.v[i] - m.v[j], axis=1) > pas)
        if not c.any():
            break
        m = coupe(m, i[c], j[c])
    t = touche(m.v)
    largeur = TEMPS[BOIS].largeur
    return m.masque(BORD, lambda v: np.where(t > 0.03, np.minimum(1.0, largeur * (reste + 2.2 * (1 - t))), 1.0))


def pied_plat(m: Maille, axe, z=0.0) -> Maille:
    """Coupe droite sur le sol : ce qui dépasse dessous remonte le long de la pièce."""
    d = unit(np.asarray(axe, float))
    b = m.v[:, 2] < z
    m.v[b] += ((z - m.v[b, 2]) / d[2])[:, None] * d
    return m


def ferrure(A, R, E, a0, demi, retour=0.105, ep=0.005, zone="Metal:tole_f1", teinte=None) -> Maille:
    """Fer plat plié à cheval sur une jante (axe Z, rayon R, largeur E) : il épouse son arrondi et se rabat sur les deux joues."""
    c = 0.010
    q = [(R - retour, E / 2), (R - retour + 0.002, E / 2), (R - c, E / 2), (R - 0.3 * c, E / 2 - 0.3 * c), (R, E / 2 - c)]
    q = np.array(q + [(R, 0.0)] + [(x, -y) for x, y in q[::-1]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    n = np.array([(0, 1), (0, 1), (0.25, 0.97), (0.71, 0.71), (0.97, 0.25)])
    n = np.vstack([n, [(1, 0)], n[::-1] * [1, -1]])
    b = np.concatenate([[-demi], np.linspace(-demi, demi, 7) * (1 - 0.002 / (demi * R)), [demi]])
    h = np.minimum(np.array([0, 1] + [1] * (len(q) - 4) + [1, 0])[:, None], np.array([0] + [1] * 7 + [0])[None]) * ep - 0.0006
    x, z = q[:, :1] + n[:, :1] * h, q[:, 1:] + n[:, 1:] * h
    a = a0 + b
    P = np.stack([x * np.cos(a), x * np.sin(a), np.broadcast_to(z, x.shape)], -1)
    u0 = A.u(0, 1.0)
    if 2 * demi * R + 0.024 < A.zone(zone)[1].h:
        uv = np.stack([np.broadcast_to(u0 + s[:, None], x.shape), np.broadcast_to(0.012 + (b + demi)[None] * R, x.shape)], -1)
    else:                                                       # longue bande : la tôle se couche dans l'autre sens, en miroir au milieu de la jante
        uv = np.stack([np.broadcast_to(u0 + (b + demi)[None] * R, x.shape), np.broadcast_to(0.010 + np.abs(s - s[-1] / 2)[:, None], x.shape)], -1)
    return peau(A, P, uv, zone, teinte, np.stack([n[:, :1] * np.cos(a), n[:, :1] * np.sin(a), np.broadcast_to(n[:, 1:], x.shape)], -1))


# --------------------------------------------------------------------------------------------------------- treuil
def enroulement(A, X, R0, r, tours, deuxieme, pas_=44):
    """Corde enroulée tour par tour de -X à +X, puis un second lit qui revient de travers ; elle finit devant, et pend."""
    p = 2.05 * r
    a1 = 2 * math.pi * tours
    a2 = a1 + 2 * math.pi * 0.60
    a3 = math.pi * (2 * round((a2 + 2 * math.pi * deuxieme) / (2 * math.pi)) + 1)
    a = np.linspace(math.pi * 0.5, a3, int(pas_ * (a3 - 0.5 * math.pi) / (2 * math.pi)))
    ph = A.r.uniform(0, 6.28, 6)
    x1 = -X + p * a / (2 * math.pi)
    xm = -X + p * tours
    k = np.clip(a - a2, 0, None) / (2 * math.pi)
    x = np.where(a < a1, x1, xm - p * 1.55 * k)                                                         # le second lit revient vite, en biais
    R = R0 + 0.95 * r + 1.72 * r * np.clip((a - a1) / (a2 - a1), 0, 1)
    s = (a > a2).astype(float)
    x = x + 0.10 * r * np.sin(0.371 * a + ph[0]) + 0.07 * r * np.sin(1.13 * a + ph[5]) + s * 0.25 * r * np.sin(0.173 * a + ph[1])
    R = R + 0.05 * r * np.sin(0.713 * a + ph[3]) + 0.03 * r * np.sin(2.31 * a + ph[4]) + s * 0.10 * r * np.sin(1.27 * a + ph[2])
    return np.column_stack([x, R * np.cos(a), R * np.sin(a)])


def bourrelet(A, R, e, large=0.012, segments=44) -> Maille:
    """Graisse chassée d'un palier, en bourrelet inégal autour de l'axe Z : épaisse en bas, presque rien en haut."""
    ph = A.r.uniform(0, 6.28, 4)
    m = A.tour([(R - 0.002, -large), (R + 0.45 * e, -0.75 * large), (R + e, 0.0), (R + 0.45 * e, 0.75 * large), (R - 0.002, large)], "Metal:tole_n1", segments, v=(0.1, 0.5), teinte=0.0).masque(NEUF, 1.0)
    def f(p):
        a = np.arctan2(p[:, 1], p[:, 0])
        h = np.hypot(p[:, 0], p[:, 1]) - R
        k = np.clip(0.75 + 0.45 * np.sin(a + ph[0]) + 0.35 * np.sin(3 * a + ph[1]) + 0.25 * np.sin(7 * a + ph[2]), 0.05, 2)
        q = (R + np.where(h > 0, h * k, h)) / (R + h)
        return p * np.column_stack([q, q, 0.6 + 0.4 * k])
    return m.deforme(f).masque(DEPOT, -1.0).masque(AO, 0.85)


@objet("treuil", "Treuil à cordage", "travail", "Haler les navires contre le quai ; grande silhouette au bord de l'eau.",
       ("joues épaisses en planches rayonnantes, jante cerclée de fers pliés à gros rivets", "chanvre à vrais torons, enroulé tour par tour, le bout effiloché qui pend", "treize dents au rochet : le treuil ne revient jamais en arrière"),
       ("axe couché entre deux chevalets, gardée : on lit la corde de loin", "tambour debout, écarté : c'est déjà le cabestan"), ("a",), 510000, 0.35)
def treuil(A, v):
    zc, Rj, xj, E, Rt = 0.845, 0.645, 0.500, 0.150, 0.338
    fer = "Metal:tole_f1"
    axe = lambda m: m.ry(90).deplace(z=zc)                                                              # un tour fait autour de Z se couche le long de X
    r = []

    def joue(s):
        q, n = [], 12
        for k in range(n):                                                                              # planches rayonnantes
            a = math.pi / n
            g = 0.0017
            b = np.linspace(a - g / 0.598, -a + g / 0.598, 5)
            c = [(0.190, -0.190 * math.tan(a) + g), *np.column_stack([0.598 * np.cos(b), 0.598 * np.sin(b)])[::-1], (0.190, 0.190 * math.tan(a) - g)]
            ph = A.u(0, 6.28)
            frotte = lambda p: (p[:, 2] < -E / 2 + 0.014) * np.exp(-((np.hypot(p[:, 0], p[:, 1]) - 0.452 - 0.012 * np.sin(5 * np.arctan2(p[:, 1], p[:, 0]) + ph)) / 0.040) ** 2)
            q.append(polit(A.plaque(np.array(c), E - 0.009 + A.u(-0.002, 0.002), A.choix("Bois:large1", "Bois:large2"), 0.006, teinte=A.u(0.0, 0.75)).rz(360 * k / n), frotte))          # la corde a frotté là
            if k % 2 == 0:
                e = math.radians(360 * k / n + A.u(-7, 7))
                q += [A.clou((0.530 * math.cos(e), 0.530 * math.sin(e), f * (E / 2 - 0.0045)), (0, 0, f), 0.0125, "f", segments=10) for f in (1, -1)]
        n = 6
        for k in range(n):                                                                              # jante : six morceaux de chêne courbe
            a = np.linspace(-math.pi / n + 0.0025, math.pi / n - 0.0025, 11)
            c = np.concatenate([np.column_stack([Rj * np.sin(a), Rj * np.cos(a)])[::-1], np.column_stack([0.5985 * np.sin(a), 0.5985 * np.cos(a)])])
            q.append(A.plaque(c, E, A.choix("Bois:large1", "Bois:large2"), 0.010, teinte=A.u(0.1, 0.8)).rz(360 * k / n + 13))
            e = math.radians(90 - (360 * (k + 0.5) / n + 13)) * -1 + math.pi
            demi, rabat = (0.168, 0.066) if k % 2 == 0 else (0.060, 0.080)                                  # une longue bande, puis une bride : elles couvrent les joints de la jante
            q.append(ferrure(A, Rj, E, e, demi / Rj, retour=rabat, ep=0.0034, teinte=A.u(0.0, 0.4)))
            for x in ((-0.120, 0.120) if k % 2 == 0 else (0.0,)):
                d = np.array([math.cos(e + x / Rj), math.sin(e + x / Rj), 0])
                q += [A.clou(d * (Rj - 0.55 * rabat) + [0, 0, f * (E / 2 + 0.0026)], (0, 0, f), 0.0130, "f", segments=14) for f in (1, -1)]
                q.append(A.clou(d * (Rj + 0.0022), d, 0.0130, "f", segments=14))
        q.append(A.tour([(0.180, -0.020), (0.600, -0.020), (0.600, 0.020), (0.180, 0.020)], "Bois:large2", 24, v=(0.1, 0.9)).masque(AO, 0.25))   # l'âme : aucun jour entre les planches
        q.append(A.tour([(0.120, E / 2 + 0.040), (0.172, E / 2 + 0.044), (0.198, E / 2 + 0.036), (0.216, E / 2 + 0.020), (0.222, E / 2 - 0.006)][::-1], fer, 40, v=(0.05, 0.9), teinte=0.0).masque(AO, 0.45))      # le moyeu de fer
        for k in range(6):
            b = math.radians(60 * k + 15)
            q.append(A.clou((0.158 * math.cos(b), 0.158 * math.sin(b), E / 2 + 0.0415), (0, 0, 1), 0.0135, "f", segments=6))
        return axe(joint(q).rx(0 if s > 0 else 180)).deplace(s * (xj + E / 2))
    r += [joue(-1), joue(1)]
    # axe : un tronc de chêne dans ses fourreaux de fer noir ; au bout, on voit ses cernes
    r.append(axe(A.tour([(0.125, 0.66), (0.1255, 0.80), (0.1245, 0.988), (0.121, 0.9955), (0.112, 0.9970), (0.1075, 0.9930), (0.1065, 0.974)], fer, 40, "miroir", teinte=0.0)).masque(AO, 0.35))
    r.append(axe(A.tour([(0.1065, -1.022), (0.1075, -1.041), (0.112, -1.045), (0.121, -1.0435), (0.1245, -1.036), (0.125, -0.66)], fer, 40, "miroir", teinte=0.0)).masque(AO, 0.35))
    r += [axe(bois_debout(A, 0.1072, 0.0045, 5, 0.012, teinte=0.45).deplace(z=0.9835)), axe(bois_debout(A, 0.1072, 0.0045, 5, 0.012, teinte=0.45).rx(180).deplace(z=-1.0315))]
    # croisillon : huit rayons plantés dans un moyeu de chêne cerclé
    x = x0_ = -0.945
    r.append(axe(A.tour([(0.120, -0.062), (0.176, -0.062), (0.186, -0.050), (0.186, 0.050), (0.176, 0.062), (0.120, 0.062)], "Bois:fut1", 32, v=(0.0, 1.0), repete=3)).deplace(x))
    r += [axe(A.cerclage(0.1865, x + d, 0.020, "Metal:feuillard_f1", 0.004, 32, angle=A.u(0, 360), rivets=1)) for d in (-0.037, 0.037)]
    for k in range(8):
        d = np.array([0, math.cos(math.radians(45 * k + 6)), math.sin(math.radians(45 * k + 6))])
        o = np.array([x, 0, zc])
        r.append(A.tube(courbe([o + 0.165 * d, o + 0.40 * d + [0.002, 0, 0], o + 0.795 * d], 0.10), np.array([0.0205, 0.0225, 0.0235, 0.0235, 0.0245, 0.0255, 0.0235]), "Bois:fut1", 12, bouts=0.5, tour=0.4, teinte=0.95 if k == 3 else A.u(0.2, 0.6)))
    # rochet à treize dents, vissé sur la joue, et son cliquet
    c = []
    for k in range(13):
        for e, d in ((0.000, 0.262), (0.010, 0.300), (0.055, 0.302), (0.250, 0.282), (0.440, 0.264)):
            c.append((d * math.cos(2 * math.pi * k / 13 + e), d * math.sin(2 * math.pi * k / 13 + e)))
    r.append(axe(A.plaque(np.array(c), 0.022, fer, 0.002, teinte=0.2)).deplace(-(xj + E + 0.0085)))
    # chevalets
    for s in (-1, 1):
        x = s * 0.760
        r.append(A.poutre((x, 0, -0.002), (x, 0, zc - 0.045), 0.165, 0.190, "equarri", 0.010, haut=(0, 1, 0), pas=0.3, teinte=A.u(0.1, 0.5)))
        for t in (-1, 1):
            a, b = np.array([x, t * 0.178, zc + 0.030]), np.array([x + s * 0.012, t * 0.690, -0.050])
            r.append(pied_plat(A.poutre(a, b, 0.122, 0.118, "equarri", 0.009, haut=(1, 0, 0), pas=0.3), a - b))
            r.append(A.poutre((-0.064, 0, 0), (0.064, 0, 0), 0.165, 0.078, "equarri", 0.008, haut=(0, 0, 1), pas=0.2).rx(t * -11).deplace(x, t * 0.196, zc + 0.062))                                          # coin de chêne qui cale l'axe
            r += [A.clou((x + s * 0.0655, t * (0.255 + 0.05 * j), zc - 0.075 - 0.055 * j), (s, 0, 0), 0.0115, "f", segments=8) for j in (0, 1)]
            r.append(A.planche(0.150, 0.052, 0.030, "brut", ebreche=1).rz(A.u(-3, 3)).deplace(x + s * 0.012, t * 0.785, 0.0155))                       # tasseau cloué au pont : la jambe ne recule pas
            r += [A.clou((x + s * 0.012 + j * 0.045, t * 0.785, 0.0305), (0, 0, 1), 0.0055, "f", segments=6) for j in (-1, 1)]
    o = np.array([-(xj + E + 0.0085), -0.430, zc - 0.150])
    r.append(A.prisme(rect(0.020, 0.044), courbe([o, o + [0, 0.085, 0.062], o + [0, 0.148, 0.090]], 0.05), fer, None, 0.004, haut=(1, 0, 0), teinte=0.3))
    r.append(A.tube([o + [-0.075, 0, 0], o + [0.018, 0, 0]], 0.0165, "Metal:jonc_f1", 10, bouts=True, haut=(0, 0, 1)))
    # la corde
    rc = 0.0268
    X = xj - rc * 1.01
    q = enroulement(A, X, Rt, rc, 2 * X / (2.05 * rc), 3)
    r.append(axe(A.tour([(Rt - 0.02, -xj - 0.004), (Rt, -xj), (Rt, xj), (Rt - 0.02, xj + 0.004)], "Bois:fut1", 30, v=(0.0, 1.0), repete=5)).masque(AO, 0.3))
    f = q[-1]
    fin = courbe([f, f + [0.004, -0.010, -0.11], f + [0.018, 0.006, -0.32], f + [0.012, -0.012, -0.545]], 0.03)
    p = np.concatenate([q, fin[1:]]) + [0, 0, zc]
    r.append(A.cable(p, rc, cotes=10, pas=0.32, bouts=(None, "effiloche"), teinte=0.55))
    sol = np.array([(-0.47, -1.010, rc), (-0.34, -1.085, rc), (-0.15, -1.110, rc), (0.04, -1.060, rc), (0.125, -0.960, rc), (0.085, -0.880, rc), (0.005, -0.900, rc)])
    r.append(au_sol(A.cable(courbe(sol, 0.02), rc * 0.96, bouts=("effiloche", "net"), teinte=0.35)))                                           # un bout oublié par terre
    tour_ = lambda x0, x1, R, n: np.array([(x, R * math.cos(b), zc + R * math.sin(b)) for x in (x0, x1) for b in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    corps = [tour_(s * xj, s * (xj + E), Rj + 0.006, 14) for s in (-1, 1)] + [tour_(-xj, xj, Rt + 2 * rc, 12), tour_(-1.046, -xj, 0.190, 10), tour_(xj, 1.005, 0.126, 10)]
    for s in (-1, 1):
        corps.append(np.array([(s * 0.766 + i * 0.070, y * t, z) for i in (-1, 1) for t in (-1, 1) for y, z in ((0.77, 0.0), (0.26, zc + 0.10))]))
    # l'usage : les paliers crachent leur graisse, les rayons brillent là où dix hommes les ont poussés
    m = joint(r + [bourrelet(A, 0.1262, e).ry(90).deplace(x, 0, zc) for x, e in ((-0.853, 0.0085), (0.853, 0.0105), (-0.672, 0.006), (0.672, 0.007))])
    for s in (-1, 1):
        m = usages.graisse(m, (s * 0.760, 0, zc), (1, 0, 0), 0.126, 0.150, graine=11 + s, coulures=4, chute=0.42)
    for k in range(8):
        d = np.array([0, math.cos(math.radians(45 * k + 6)), math.sin(math.radians(45 * k + 6))])
        m = usages.mains(m, [np.array([x0_, 0, zc]) + w * d for w in (0.56, 0.80)], 0.055, 1.35 if k == 3 else A.u(0.8, 1.15), graine=k)
    return Produit(m, corps, prises={"manoeuvre": [-0.945, -0.95, 0.0], "corde": [round(float(x), 3) for x in p[-1]]})


# ---------------------------------------------------------------------------------------------------------- bitte
@objet("bitte_bois", "Bitte de chêne", "amarrage", "Amarrer une barque ou tenir le bord du ponton ; premier plan des vues sur la mer.",
       ("fût gercé de haut en bas par le sel et le soleil", "tête en champignon, noircie et lustrée par cent ans de cordages", "trois tours de grosse aussière, le reste jeté en couronne"),
       ("fût d'un seul tronc à tête tournée, gardée", "pieu carré chanfreiné, écarté : c'est déjà le poteau du garde-corps"), ("nue", "amarree"), 170000, 0.75)
def bitte_bois(A, v):
    z = np.linspace(-0.004, 0.880, 34)
    R = lambda h: 0.198 - 0.012 * np.clip(h / 0.8, 0, 1) + 0.010 * np.exp(-np.clip(h, 0, None) / 0.05) + 0.040 * np.clip((h - 0.780) / 0.10, 0, 1) ** 2.2
    # cent ans d'amarres ont scié le chêne du côté du quai ; les gorges d'aujourd'hui sont sous la corde
    gorges = ((0.372, 0.0125, 0.021), (0.468, 0.0100, 0.024), (0.566, 0.0070, 0.022)) if v == "nue" else ((0.330, 0.0105, 0.021), (0.408, 0.0060, 0.020))
    tronc = fut(A, np.column_stack([R(z), z]), 13, teinte=0.25, creux=0.013, segments=132, rides=84, relief=0.0034, gorges=gorges, cote=lambda a: np.clip(0.30 + 0.70 * np.cos(a + math.radians(70)), 0, 1))
    r = [usages.sel(tronc, (0.25, 1.0, 0.0), (0.02, 0.86), 1.0, graine=5, laisse=0.10)]
    pr = courbe([(0.188, 0, 0.868), (0.206, 0, 0.872), (0.222, 0, 0.880), (0.244, 0, 0.894), (0.256, 0, 0.916), (0.2565, 0, 0.944), (0.250, 0, 0.974), (0.237, 0, 0.9965), (0.220, 0, 1.0115), (0.201, 0, 1.0205)], 0.0070)
    pr = np.vstack([pr, [(0.186, 0, 1.0170)]])                                                            # une seule forme tournée, du cou jusqu'au sommet ; elle passe sous la coupe
    tete = fut(A, pr[:, [0, 2]], 7, teinte=0.0, creux=0.006, bosse=0.0050, segments=72).masque(AO, 0.50)
    dessus = bois_debout(A, 0.2035, 0.030, 6, 0.015, teinte=0.0, ao=0.62, anneaux=20, segments=84).deplace(z=1.0200)                      # coupé en travers du tronc : des cernes, deux grandes fentes
    main = usages.mains(joint([tete, dessus]), [(0, 0, 0.93), (0, 0, 1.03)], 0.34, 1.20, graine=9, pas=0.022)                                # la main s'y pose, l'amarre passe par-dessus : brun noir, fermé, luisant
    bu = lisse(main.v[:, 2], 0.990, 1.022) * np.clip(0.66 + 0.5 * bruit(main.v[:, 0], main.v[:, 1], 0.11, 3, 12), 0, 1)        # le bois debout a bu la pluie et la graisse des aussières : le sommet est le plus noir, et mat
    c = main.c.copy()
    c[:, AO] *= 1 - 0.80 * bu
    c[:, DEPOT] = np.where(c[:, DEPOT] < -0.75, c[:, DEPOT], c[:, DEPOT] * (1 - 0.85 * bu))
    r.append(replace(main, c=c))
    corps = [c_cylindre(0, 0, 0, 0.200, 0.90), c_cylindre(0, 0, 0.88, 0.256, 0.165, 0.16)]
    if v == "amarree":
        c = 0.0365
        h = lambda q, a, d, z0: (d * math.cos(math.radians(a)), d * math.sin(math.radians(a)), z0)
        # elle monte du pont par la gauche, serre le fût trois fois, redescend à droite et finit en couronne
        entree = [(-0.47, -0.52, c), (-0.405, -0.43, c * 1.05), (-0.335, -0.335, 0.075), (-0.285, -0.245, 0.240), (-0.238, -0.165, 0.420)]
        p, _ = A.enroule(0.500, R, c, 3.05, [], [], depart=218, segments=40, serre=1.08, jeu=1.5)
        b = math.degrees(math.atan2(p[-1, 1], p[-1, 0]))
        d = [h(0, b + 22, 0.262, p[-1, 2] + 0.002), h(0, b + 50, 0.300, p[-1, 2] - 0.045), h(0, b + 68, 0.318, 0.46), h(0, b + 76, 0.326, 0.30), h(0, b + 80, 0.345, 0.15), h(0, b + 84, 0.395, 0.055)]
        # la couronne : un premier lit à plat, de l'extérieur vers l'intérieur, puis un second qui repart dans ses creux, de travers
        o, n = np.array([0.660, 0.060]), 4.10
        a = np.linspace(0, 2 * math.pi * n, 220)
        w = a / (2 * math.pi)
        a0 = math.atan2(d[-1][1] - o[1], d[-1][0] - o[0])
        rr = np.interp(w, [0, 1.0, 2.0, 2.5, 3.4, n], [0.290, 0.212, 0.135, 0.178, 0.262, 0.236]) * (1 + 0.022 * np.sin(2.37 * a + 2.0) + 0.015 * np.sin(3.9 * a))
        ox = np.interp(w, [0, 2.0, 2.6, 3.3, n], [0.0, 0.0, 0.030, 0.048, 0.020])
        oy = np.interp(w, [0, 2.0, 2.6, 3.3, n], [0.0, 0.0, -0.020, 0.030, 0.052])
        k = np.column_stack([o[0] + ox + rr * np.cos(a0 + 0.10 + a), o[1] + oy + 0.96 * rr * np.sin(a0 + 0.10 + a), np.full(len(a), c)])
        f = k[-1]
        t = unit(k[-1] - k[-3])
        q = [f + 0.10 * t, f + 0.20 * t + [0.05, -0.05, 0], f + 0.24 * t + [0.13, -0.16, 0]]
        chemin = courbe(np.vstack([entree, p[::6], p[-1:], d]), 0.022)
        suite = courbe(np.vstack([chemin[-1:], k[::4], q]), 0.022)
        p = np.vstack([chemin, suite[1:]])
        p = empile(p, c, len(chemin) - 4)
        r.append(au_sol(A.cable(p, c, bouts=("net", "effiloche"), teinte=0.72)))
        corps += [c_cylindre(o[0], o[1], 0, 0.31, 0.15)]
    return Produit(joint(r), corps, prises={"aussiere": [0.0, -0.21, 0.62]})


# ------------------------------------------------------------------------------------------------------- garde-corps
def pilier(A, x=0.0):
    """Poteau carré fort : trois cercles de laiton éteint, un col mouluré et un chapeau de fer noir."""
    l, r = 0.345, []
    r.append(A.poutre((x, 0, -0.002), (x, 0, 1.225), l, l, "equarri", 0.016, haut=(0, 1, 0), pas=0.20, teinte=A.u(0.15, 0.45)))
    c = rect(l, l) + [x, 0]
    for z, h in ((0.060, 0.042), (1.060, 0.040), (1.172, 0.040)):
        r.append(A.ceinture(c, z, h, "Metal:feuillard_c1", 0.005, rivets=(1, 2, 3)))
    r.append(A.plaque(rect(0.392, 0.392), 0.046, "Bois:equarri1", 0.010, teinte=0.2).deplace(x, 0, 1.248))
    r.append(A.plaque(rect(0.430, 0.430), 0.030, "Metal:tole_f1", 0.006, teinte=0.1).deplace(x, 0, 1.286))
    h, a, b = 0.048, 0.207, 0.150                                                                       # le chapeau : quatre pans et un plat où poser une lanterne
    for k in range(4):
        q = np.array([[[-a, -a, 0], [a, -a, 0]], [[-b, -b, h], [b, -b, h]]])
        P = np.array([[q[i, 0] + (q[i, 1] - q[i, 0]) * w for w in np.linspace(0, 1, 4)] for i in range(2)])
        uv = np.stack([P[..., 0] + 0.22 + 0.5 * k, np.array([[0.085] * 4, [0.012] * 4])], -1)
        r.append(peau(A, P, uv, "Metal:tole_f1", 0.1, np.array([0, -0.6, 0.8])).rz(90 * k).deplace(x, 0, 1.2990))
    r.append(A.plaque(rect(2 * b, 2 * b), 0.006, "Metal:tole_f1", 0.0025, teinte=0.1).deplace(x, 0, 1.3455))
    return joint(r)


@objet("garde_corps_chene", "Garde-corps de chêne", "travail", "Border le ponton sans cacher la mer ; une travée appelle la suivante.",
       ("piliers forts cerclés de laiton éteint, chapeau de fer noir", "deux lisses équarries, six barreaux qui les traversent et dépassent dessous", "chevilles de chêne à chaque croisement, jamais deux pareilles"),
       ("piliers et lisses, gardée", "cordages tendus, gardés pour les petits pontons"), ("travee", "filet", "pilier"), 110000, 0.55)
def garde_corps_chene(A, v):
    L = 4.10                                                                                             # l'écart des poteaux du quai d'Oréa, un tous les 4,10 m
    r, corps = [pilier(A)], [c_boite(0, 0, 0, 0.43, 0.43, 1.35)]
    if v == "pilier":
        return Produit(joint(r), corps, prises={"lanterne": [0, 0, 1.3485]})
    a, b = 0.165, L - 0.165
    zh, zb = 1.032, 0.520
    r.append(A.poutre((a, 0, zh), (b, 0, zh), 0.118, 0.136, "equarri", 0.010, haut=(0, 0, 1), pas=0.25, fleche=0.004, teinte=0.55))
    r.append(A.poutre((a, 0, zb), (b, 0, zb), 0.104, 0.120, "equarri", 0.009, haut=(0, 0, 1), pas=0.25, fleche=0.005, teinte=0.35))
    for k in range(6):
        x = L * (k + 1) / 7 + A.u(-0.012, 0.012)
        r.append(A.poutre((x + A.u(-0.003, 0.003), 0, zb - 0.060 - A.u(0.092, 0.118)), (x, 0, zh - 0.02), 0.074, 0.070, "equarri", 0.006, haut=(0, 1, 0), pas=0.3, teinte=A.u(0.1, 0.7)))
        r += [A.cheville((x + A.u(-0.006, 0.006), -e, z + A.u(-0.006, 0.006)), (0, -1, 0), 0.0105, A.u(0.003, 0.009)) for z, e in ((zh, 0.059), (zb, 0.052))]
    corps += [c_boite(L / 2, 0, zb - 0.06, L - 0.34, 0.12, zh + 0.068 - zb + 0.06)]
    if v == "filet":
        r.append(filet_pose(A, 1.62, 2.50, 1.34, (zh, 0.118, 0.136), (zb, 0.104, 0.120)))
    m = usages.mains(joint(r), [(0.55, -0.02, zh + 0.066), (L - 0.60, -0.02, zh + 0.066)], 0.060, 0.95, graine=3, pas=0.03)          # on s'y accoude ; près des poteaux, personne
    m = usages.sel(m, (0.1, 1.0, 0.15), (0.30, 1.10), 0.85, graine=8, pas=0.045)
    return Produit(m, corps, prises={"suivant": [L, 0, 0], "lanterne": [0, 0, 1.3485]})


# ------------------------------------------------------------------------------------------------------------ filet
# ------------------------------------------------------------------------------------------------------------ pont
@objet("lame_pont", "Lame de pont en chêne", "sol", "Le plancher du ponton, lame par lame ; coupée droite sur une solive, tous les soixante centimètres une paire de clous.",
       ("vingt-sept centimètres de large, jamais deux lames du même ton", "clous de fer dont la rouille a noirci le chêne autour d'eux", "une lame sur trois porte une maîtresse branche : un oeil ovale de vingt centimètres, ses cernes en relief, le fil qui s'écarte autour"),
       ("lames séparées posées en instances, gardées : aucun motif ne se répète", "dalle de plancher d'un seul tenant, écartée : on reconnaît la répétition à dix mètres"),
       ("longue_a", "longue_b", "longue_c", "longue_d", "longue_e", "moyenne_a", "moyenne_b", "courte"), 11000)
def lame_pont(A, v):
    """Dessus à z = 0, pivot au milieu de la lame ; longueurs 3,60, 2,40 et 1,20 m, à poser tous les 27,9 cm."""
    L, l, e = {"l": 3.60, "m": 2.40, "c": 1.20}[v[0]], 0.272, 0.050
    # teinte, puis crasse : trois lames viennent du passage, foncées par les semelles ; celles du bord ont blanchi au soleil
    teinte, crasse = {"longue_a": (0.05, 1.0), "longue_b": (0.45, 0.45), "longue_c": (0.95, 0.0), "longue_d": (0.25, 0.75), "longue_e": (0.72, 0.15), "moyenne_a": (0.12, 0.90), "moyenne_b": (0.60, 0.30), "courte": (0.35, 0.60)}[v]
    noueuse = v in ("longue_b", "longue_e", "moyenne_a")                                                  # débitées chacune ailleurs dans le tronc : deux noeuds ne tombent jamais côte à côte
    m = A.planche(L - 0.003, l, e, "brut", pas=0.20, ebreche=1.1, dessous=False, teinte=teinte, bande="Bois:large1" if noueuse else "Bois:large2").deplace(z=-e / 2)
    n = round(L / 0.60)
    clous = []
    for k in range(n + 1):
        x = -L / 2 + 0.60 * k + (0.026 if k == 0 else -0.026 if k == n else A.u(-0.006, 0.006))
        clous += [(x + A.u(-0.004, 0.004), s * l * A.u(0.30, 0.36), 0.0) for s in (-1, 1)]
    haut = m.v[m.n[:, 2] > 0.5]
    arbre, r = cKDTree(haut[:, :2]), [m]
    for x, y, _ in clous:                                                                                # mangée par la rouille, à peine enfoncée ou à peine levée : chaque tête a la sienne
        z = haut[arbre.query((x, y))[1], 2]
        r.append(A.clou((x, y, z + A.u(-0.0006, 0.0014)), (A.u(-0.08, 0.08), A.u(-0.08, 0.08), 1), 0.0086, "r", haut=0.20, segments=12).masque(NEUF, 1.0))
    return Produit(usages.semelles(joint(r), sum(map(ord, v)), crasse), [c_boite(0, 0, -e, L, l, e)], pendu=True)                                   # posée sur des solives : rien ne monte du sol jusqu'à elle


# ------------------------------------------------------------------------------------------------------- lanterne
@objet("lanterne_poteau", "Lanterne de pilier", "lumiere", "Éclairer le bord du ponton ; se pose sur le chapeau d'un pilier.",
       ("cage à six pans qui s'évase vers le toit, bronze noirci", "toit droit à six pans, boule au sommet polie par la main", "une vraie flamme de mèche derrière du vieux verre, suie au plafond"),
       ("sobre, à pans droits, gardée : elle suit l'image de référence", "toit creusé comme une vague, gardée pour les façades"), ("allumee", "eteinte"), 28000, 0.0)
def lanterne_poteau(A, v):
    n, allumee, br = 6, v == "allumee", "Metal:tole_n1"
    zb, zh, Rb, Rh = 0.088, 0.352, 0.104, 0.137                                                          # bas et haut des vitres, rayons aux coins
    R = lambda z: Rb + (Rh - Rb) * (z - zb) / (zh - zb)
    a = 2 * math.pi * np.arange(n + 1) / n                                                               # les coins : depuis le pont, on regarde une vitre, jamais un montant devant la flamme
    coin = np.column_stack([np.cos(a), np.sin(a)])
    r = [A.pans([(0.0, 0.0), (0.090, 0.0), (0.092, 0.013), (0.080, 0.020), (0.074, 0.030), (0.078, 0.041), (0.094, 0.050), (0.121, 0.056), (0.122, 0.071), (0.112, 0.078), (0.0, 0.078)], br, n, phase=0.0)]           # pied mouluré
    cadre = lambda z0, z1, e, s: A.pans([(R(z0) - e, z0), (R(z0) + s, z0), (R(z1) + s, z1), (R(z1) - e, z1), (R(z0) - e, z0)], br, n, 0.0015, phase=0.0)
    r += [cadre(0.0775, 0.0950, 0.013, 0.0045), cadre(0.3380, 0.3560, 0.013, 0.0045)]                     # cadres du bas et du haut
    for k in range(n):                                                                                  # montants, un fer carré sur chaque coin
        e = np.array([*coin[k], 0.0])
        r.append(A.prisme(rect(0.0125, 0.0125), [e * (R(z) - 0.0035) + [0, 0, z] for z in (0.078, 0.2, 0.354)], br, None, 0.0018, haut=e, teinte=A.u(0.2, 0.7)))
        # vitre : allumée, seule sa face du dedans existe, et l'on voit la flamme au travers ; éteinte, elle reflète le ciel
        P = np.array([[[*((coin[k] * (1 - w) + coin[k + 1] * w) * (R(z) - 0.007)), z] for w in (0.03, 0.5, 0.97)] for z in (0.090, 0.18, 0.27, 0.342)])
        N = np.broadcast_to(unit(np.cross(P[0, 2] - P[0, 0], P[3, 0] - P[0, 0])), P.shape)
        pl, zo, mat = A.zone("Terre:lueur1" if allumee else "Terre:vitre1")
        uv = np.array([[pl.uv(zo.nom, (0.04 + 0.92 * w) * zo.l, (0.97 - 0.94 * q) * zo.h) for w in ((1.0, 0.5, 0.0) if k % 2 else (0.0, 0.5, 1.0))] for q in (0.0, 0.357, 0.714, 1.0)])
        t, s = grille(4, 3), -1 if allumee else 1
        f = P.reshape(-1, 3)
        if (np.cross(f[t[0, 1]] - f[t[0, 0]], f[t[0, 2]] - f[t[0, 0]]) @ N[0, 0]) * s < 0:
            t = t[:, ::-1]
        r.append(Maille(f.copy(), (s * N).reshape(-1, 3).copy(), uv.reshape(-1, 2), masques(12, 0.5), t, np.full(len(t), mat), np.zeros(len(t), int)))
        # arêtier : un jonc sur chaque pli du toit
        r.append(A.tube([e * q + [0, 0, h] for q, h in ((0.1655, 0.3665), (0.100, 0.4455), (0.0335, 0.5175))], 0.0036, br, 6, bouts=0.5, haut=(-e[1], e[0], 0), tour=0.3, teinte=0.75))
    r.append(A.pans([(0.085, 0.3565), (0.166, 0.3525), (0.1695, 0.3560), (0.1680, 0.3640), (0.1000, 0.4440), (0.0330, 0.5160), (0.0330, 0.5230), (0.0, 0.5235)], br, n, teinte=0.55, phase=0.0))                             # toit : un bord fin, six pans droits
    r.append(A.tour([(0.0270, 0.5225), (0.0315, 0.5262), (0.0315, 0.5300), (0.0240, 0.5345), (0.0155, 0.5385), (0.0140, 0.5420)], br, 24, v=(0.1, 0.5), teinte=0.5))
    b = np.linspace(-1.02, math.pi / 2, 13)
    r.append(A.tour([(0.0268 * math.cos(x), 0.5645 + 0.0268 * math.sin(x)) for x in b], br, 26, v=(0.1, 0.8), teinte=0.95))                                                  # la boule
    # la porte de l'allumeur : deux charnières et un loquet
    k = int(A.r.integers(n))
    for j, zs in ((k, (0.145, 0.290)), ((k + 1) % n, (0.215,))):
        e = np.array([*coin[j], 0.0])
        t = np.array([-e[1], e[0], 0.0])
        for z in zs:
            o = e * (R(z) + 0.0065) + [0, 0, z]
            if len(zs) == 2:
                r.append(A.tube([o - [0, 0, 0.013], o + [0, 0, 0.013]], 0.0044, "Metal:jonc_c1", 8, bouts=0.6, haut=e, tour=0.3))
            else:
                r.append(A.tube(courbe([o - 0.022 * t, o + 0.003 * e, o + 0.015 * t + [0, 0, 0.001], o + 0.018 * t - [0, 0, 0.008]], 0.005), 0.0023, "Metal:jonc_c1", 7, bouts=True, haut=(0, 0, 1), tour=0.3))
    # le brûleur : une coupe à huile, son bec, la mèche
    r.append(A.tour([(0.0, 0.0780), (0.0330, 0.0780), (0.0420, 0.0810), (0.0440, 0.0865), (0.0405, 0.0925), (0.0260, 0.0975), (0.0140, 0.0995), (0.0105, 0.1020), (0.0105, 0.1130), (0.0080, 0.1140), (0.0, 0.1135)], "Metal:tole_n1", 26, v=(0.02, 0.9), teinte=0.1).masque(AO, 0.30).masque(DEPOT, -0.80))                    # l'huile et la suie l'ont noircie
    r.append(A.tube([(0, 0, 0.1120), (0.0012, 0, 0.1215)], 0.0050, "Etoffe:toron1", 8, bouts=True, tour=0.3, teinte=0.0).masque(AO, 0.10).masque(DEPOT, -1.0))          # mèche charbonnée
    m = joint(r)
    if allumee:                                                                                          # la flamme fume : suie en haut des cages, jamais en bas
        m = usages.depose(m, lambda p, n: usages.SUIE * np.clip((p[:, 2] - 0.285) / 0.075 + 0.5 * usages.taches(p, 7, (0.06, 0.02, 0.008)), 0, 1) * np.clip((0.420 - p[:, 2]) / 0.05, 0, 1) * np.clip((R(p[:, 2]) + 0.0015 - np.hypot(p[:, 0], p[:, 1])) / 0.006, 0, 1), 0.010)
        m = joint([m, A.flamme(0.078, 0.038).deplace(0, 0, 0.1165)])
    return Produit(m, [c_cylindre(0, 0, 0, 0.165, 0.53)], [feu([0, 0, 0.160], 0.55, 6.0)] if allumee else [])


# ---------------------------------------------------------------------------------------------------------- nasse
def brin(A, pts, rayon, zone, cotes=7, ferme=False, bouts=(False, False), haut=None, teinte=None) -> Maille:
    """Brin d'osier : lisse, un léger renflement à chaque oeil, les bouts taillés en biseau et pâles comme du bois frais."""
    p = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    g = np.broadcast_to(np.asarray(rayon, float), len(p)).copy()
    x = A.u(0.05, 0.16)
    while x < s[-1] - 0.02 and not ferme:
        g *= 1 + 0.14 * np.exp(-((s - x) / 0.0060) ** 2)
        x += A.u(0.11, 0.24)
    teinte = A.u(0.1, 1.0) if teinte is None else teinte
    r = [A.tube(p, g, zone, cotes, ferme=ferme, haut=haut, tour=1.0, teinte=teinte)]
    for i, j, taille in ((0, 1, bouts[0]), (-1, -2, bouts[1])):
        if taille:
            t = unit(p[i] - p[j])
            n = unit(t + 0.55 * unit(np.cross(t, [0.2, 0.3, 0.9])))                                     # le couteau passe de biais
            d = unit(np.cross(n, [0.3, 0.2, 0.9] if abs(n[2]) < 0.9 else [1.0, 0.1, 0]))
            r.append(A.disque(g[i] * 1.10, "Bois:bout_rond1", cotes + 1, teinte=1.0, rangs=[0.0, 1.0]).pose(np.column_stack([d, np.cross(n, d), n, p[i] + 0.0006 * t])))
    return joint(r, False)


@objet("nasse_dome", "Nasse en dôme", "peche", "Pêcher le crabe ; posée près d'une porte ou au pied d'un tas de bois.",
       ("cage d'osier à jour : montants et lisses croisés à la main", "pied fait d'une grosse tresse", "couvercle tressé en spirale et son anse"),
       ("dôme à jour, gardée", "cylindre couché, gardée pour le casier à crabes"), ("posee",), 84000, 0.12)
def nasse_dome(A, v):
    R = lambda z: np.interp(z, [0.0, 0.045, 0.13, 0.20, 0.27, 0.33, 0.38, 0.420, 0.445], [0.312, 0.318, 0.316, 0.303, 0.277, 0.240, 0.196, 0.152, 0.128])
    blond, brun, r, n = "Jardin:baguette1", "Jardin:baguette2", [], 26
    zone = lambda part: brun if A.r.random() < part else blond
    pos = lambda d, a, z: np.column_stack([d * np.cos(a), d * np.sin(a), np.broadcast_to(z, np.shape(a))])
    jeu, ru = A.r.normal(0, 1, (n, 3)), 0.0062 * A.r.uniform(0.86, 1.14, n)
    angle = lambda k, z: 2 * math.pi * (k + 0.10 * jeu[k % n, 0]) / n + 0.020 * np.sin(9 * z + jeu[k % n, 1])
    rayon = lambda k, z: R(z) + 0.0022 * np.sin(17 * z + 3 * jeu[k % n, 2])
    gros = lambda k, z: ru[k % n] * (1.10 - 0.55 * (z - 0.03))
    for k in range(n):                                                                                  # montants, un peu tordus
        z = np.linspace(0.030, 0.447, 26)
        r.append(brin(A, pos(rayon(k, z), angle(k, z), z), gros(k, z), zone(0.35), 8))
    groupes = [(0.080,), (0.128, 0.1385), (0.186,), (0.232, 0.2425), (0.288,), (0.332, 0.3425), (0.384, 0.3940, 0.4040, 0.4140)]
    sens, poses = 1, []
    for g, hauteurs in enumerate(groupes):                                                              # lisses : dessus, dessous, dessus… chacune touche chaque montant
        ph = A.r.uniform(0, 6.28, 2)
        for z0 in hauteurs:
            sens = -sens
            rl, k0 = 0.0052 * A.u(0.92, 1.08), int(A.r.integers(n))
            k = np.arange(k0, k0 + n + 3)                                                               # un tour, puis trois montants en double : c'est ainsi qu'un brin finit
            tour = np.clip((k - k0 - n + 0.5) / 1.2, 0, 1)
            a = 2 * math.pi * (k - k % n) / n + np.array([angle(int(i) % n, z0) for i in k])
            s = sens * np.where((k - k0) % 2, -1, 1)
            libre = z0 == hauteurs[-1]                                                                  # le bout se couche au-dessus du départ ; s'il n'y a pas la place, devant
            d = np.array([rayon(int(i), z0) + e * (gros(int(i), z0) + rl - 0.0005) for i, e in zip(k, s)]) + (0.0 if libre else 2.0 * rl) * tour
            z = z0 + 0.0028 * np.sin(3 * a + ph[0]) + 0.0014 * np.sin(8 * a + ph[1]) + (2.0 * rl if libre else 0.0) * tour
            bout = lambda i, f: (d[i] + f * s[i] * 0.004, a[i] + (1 if i else -1) * 0.055, z[i] + 0.002)
            q = np.vstack([bout(0, 1), np.column_stack([d, a, z]), bout(-1, 1)])
            t = np.linspace(q[0, 1], q[-1, 1], 5 * (n + 3))
            courbe_ = CubicSpline(q[:, 1], q[:, [0, 2]])
            poses.append((courbe_, q[0, 1], q[-1, 1], rl))
            c = courbe_(t)
            r.append(brin(A, pos(c[:, 0], t, c[:, 1]), rl, zone(0.30), 7, bouts=(True, True)))
    for i in range(6):                                                                                  # bordure torse du pied : six brins autour d'un cercle
        a = np.linspace(0, 2 * math.pi, 190, endpoint=False)
        b = 13 * a + i * math.pi / 3
        r.append(brin(A, pos(0.330 + 0.0150 * np.cos(b), a, 0.0240 + 0.0165 * np.sin(b)), 0.0074, zone(0.5), 7, ferme=True))
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    for i in (0, 1):                                                                                    # le col, tors lui aussi
        r.append(brin(A, pos(0.1305 + 0.0056 * np.cos(11 * a + i * math.pi), a, 0.4460 + 0.0056 * np.sin(11 * a + i * math.pi)), 0.0054, zone(0.3), 7, ferme=True))
    # le couvercle : huit brins en croix deviennent seize rayons, deux autres tournent en spirale serrée, l'un dessus, l'autre dessous
    h, rs, rw = lambda d: 0.4790 - 0.34 * np.asarray(d) ** 1.55, 0.0036, 0.0043
    for x in range(8):
        groupe, j = divmod(x, 4)
        d = np.concatenate([-np.linspace(0.158, 0.046, 6), np.linspace(-0.030, 0.030, 5), np.linspace(0.046, 0.158, 6)])
        e = math.radians(22.5) * (j - 1.5)
        part = np.clip((np.abs(d) - 0.022) / 0.030, 0, 1)
        q = np.column_stack([d * (1 - part) + np.sign(d) * part * np.abs(d) * math.cos(e), (j - 1.5) * 0.0076 * (1 - part) + part * np.abs(d) * math.sin(e), h(np.abs(d)) + (0.0068 if groupe else 0.0) * (1 - part)])
        if groupe:
            q = q[:, [1, 0, 2]] * [-1, 1, 1]
        r.append(brin(A, q, rs, zone(0.3), 6))
    tours = (0.1525 - 0.034) / (4.06 * rw)
    w = np.linspace(0, 2 * math.pi * tours, int(tours * 16 * 4))
    for s in (1, -1):
        d = 0.034 + 4.06 * rw * w / (2 * math.pi)
        t = w + (math.pi if s < 0 else 0.0)
        r.append(brin(A, pos(d, t, h(d) + s * (rs + rw - 0.0006) * np.sin(8 * t)), rw * A.u(0.94, 1.04), blond if s > 0 else brun, 6, bouts=(True, True)))
    a = np.linspace(0, 2 * math.pi, 110, endpoint=False)
    for i in range(3):
        b = 12 * a + i * 2 * math.pi / 3
        r.append(brin(A, pos(0.1605 + 0.0058 * np.cos(b), a, h(0.1605) + 0.0058 * np.sin(b)), 0.0047, zone(0.4), 6, ferme=True))
    t = np.linspace(-0.10, math.pi + 0.10, 30)                                                          # l'anse : trois brins tordus, piqués dans le tressage
    o = np.column_stack([0.062 * np.cos(t), 0 * t, 0.452 + 0.104 * np.abs(np.sin(t)) ** 0.8 * np.sign(np.sin(t))])
    for i in range(3):
        b = 5.5 * t + i * 2 * math.pi / 3
        r.append(brin(A, o + np.column_stack([0.0052 * np.cos(b) * np.cos(t), 0.0052 * np.sin(b), 0.0052 * np.cos(b) * np.sin(t)]), 0.0053, (blond, brun, blond)[i], 7, haut=(0, 1, 0)))
    for i in A.r.choice(len(poses), 9, replace=False):                                                  # là où un brin en a remplacé un autre : il double son voisin, et son bout taillé dépasse
        c, t0, t1, rl = poses[i]
        t = np.linspace(0, 0.44, 14) + A.u(t0 + 0.5, t1 - 1.2)
        x, k = c(t), A.choix(-1, 1)
        fuite = np.clip((t - t[9]) / (t[-1] - t[9]), 0, 1) ** 2
        r.append(brin(A, pos(x[:, 0] + 0.010 * fuite, t, x[:, 1] + k * (1.94 * rl + 0.004 * fuite)), rl * 0.95, zone(0.4), 6, bouts=(True, True)))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.358, 0.20, 0.31), c_cylindre(0, 0, 0.20, 0.31, 0.27, 0.14)])
