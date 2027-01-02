"""Ce que montre l'image du ponton choisie par Micka : treuil, bitte de chêne, garde-corps, lanterne posée, filet, nasse.

Ici la forme porte le détail : les torons des cordages, les gerces du bois et les mailles du filet sont de vrais volumes.
"""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import AO, VENT, Maille, courbe, grille, joint, masques, nettoie, unit
from ..pieces import empile, feu, rect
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


def fut(A, profil, fentes=9, zone="Bois:fut1", segments=54, teinte=None, creux=0.011, bosse=0.0035, fil=0.0) -> Maille:
    """Tronc debout autour de Z, gercé pour de vrai : chaque fente est un creux qui s'ouvre, serpente et se referme."""
    R = A.r
    q = np.asarray(profil, float)
    pl, zo, _ = A.zone(zone)
    bandes = max(1, round(2 * math.pi * q[:, 0].max() / zo.h))
    ph = R.uniform(0, 6.28, 6)
    f = [dict(a=(k + R.uniform(0.15, 0.85)) * 2 * math.pi / fentes, c=R.uniform(q[0, 1], q[-1, 1]), l=R.uniform(0.25, 0.75) * np.ptp(q[:, 1]), w=R.uniform(0.0028, 0.0062), p=creux * R.uniform(0.35, 1.0)) for k in range(fentes)]
    r0 = float(q[:, 0].mean())
    a = [np.linspace(0, 2 * math.pi, segments, endpoint=False), 2 * math.pi * np.arange(bandes + 1) / bandes]
    for x in f:
        a.append(x["a"] + np.array([-2.4, -1.0, -0.42, 0.0, 0.42, 1.0, 2.4]) * x["w"] / r0)
    a = np.unique(np.round(np.concatenate(a), 5))
    a = a[(a >= 0) & (a <= round(2 * math.pi, 5))]
    garde = np.concatenate([[True], np.diff(a) > 0.0022 / r0])
    for k in range(bandes + 1):                                                                         # la couture des bandes reste toujours là
        garde[np.argmin(np.abs(a - 2 * math.pi * k / bandes))] = True
    a = a[garde]
    z = q[:, 1]
    derive = 0.045 * np.sin(2.1 * z + ph[0]) + 0.018 * np.sin(6.3 * z + ph[1])                          # le fil du bois tourne un peu
    e = np.zeros((len(q), len(a)))
    for x in f:
        d = (a[None] - x["a"]) * r0 / x["w"]
        long = np.clip(1 - ((z - x["c"]) / (0.5 * x["l"])) ** 2, 0, 1)[:, None]
        e -= x["p"] * np.sqrt(long) * np.exp(-1.1 * d ** 2) - 0.0008 * long * np.exp(-1.4 * (np.abs(d) - 2.2) ** 2)
    c = np.cos(a)[None], np.sin(a)[None]
    e += bosse * (0.6 * np.sin(2 * a + ph[2] + 1.7 * z[:, None]) + 0.4 * np.sin(5 * a + ph[3] - 2.3 * z[:, None])) * np.clip(q[:, :1] / r0, 0, 1)
    if fil:                                                                                             # le fil du bois, creusé par le sel : côtes fines et irrégulières
        for k, w in ((23, 0.45), (37, 0.35), (53, 0.20)):
            e += fil * w * np.sin(k * a[None] + A.r.uniform(0, 6.28) + 1.3 * np.sin(1.9 * z[:, None] + A.r.uniform(0, 6.28)))
    r = np.clip(q[:, :1] + e, 0, None)
    b = a[None] + derive[:, None]
    P = np.stack([r * np.cos(b), r * np.sin(b), np.broadcast_to(z[:, None], r.shape)], -1)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    u0, teinte = A.u(0, zo.l), A.u(0.25, 0.6) if teinte is None else teinte
    k = zo.h * bandes / (2 * math.pi * r0)
    mm = []
    for i in range(bandes):
        j = (a >= 2 * math.pi * i / bandes - 1e-4) & (a <= 2 * math.pi * (i + 1) / bandes + 1e-4)
        uv = np.stack([np.broadcast_to((u0 + s * k)[:, None], (len(q), j.sum())), np.broadcast_to(((a[j] * bandes / (2 * math.pi) - i).clip(0, 1) * zo.h)[None], (len(q), j.sum()))], -1)
        mm.append(peau(A, P[:, j], uv, zone, teinte, np.stack([c[0][:, j].repeat(len(q), 0), c[1][:, j].repeat(len(q), 0), np.zeros((len(q), j.sum()))], -1)))
    return soude_normales(mm)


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


@objet("treuil", "Treuil à cordage", "travail", "Haler les navires contre le quai ; grande silhouette au bord de l'eau.",
       ("joues épaisses en planches rayonnantes, jante cerclée de fers pliés à gros rivets", "chanvre à vrais torons, enroulé tour par tour, le bout effiloché qui pend", "treize dents au rochet : le treuil ne revient jamais en arrière"),
       ("axe couché entre deux chevalets, gardée : on lit la corde de loin", "tambour debout, écarté : c'est déjà le cabestan"), ("a",), 90000, 0.35)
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
            q.append(A.plaque(np.array(c), E - 0.009 + A.u(-0.002, 0.002), A.choix("Bois:large1", "Bois:large2"), 0.006, teinte=A.u(0.0, 0.75)).rz(360 * k / n))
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
    # axe : un gros fût de fer noir, martelé
    r.append(axe(A.tour([(0.125, 0.66), (0.1255, 0.80), (0.1245, 0.985), (0.117, 1.000), (0.100, 1.006), (0.0, 1.003)], fer, 36, "miroir", teinte=0.0)).masque(AO, 0.35))
    r.append(axe(A.tour([(0.0, -1.046), (0.100, -1.048), (0.117, -1.042), (0.1245, -1.028), (0.125, -0.66)], fer, 36, "miroir", teinte=0.0)).masque(AO, 0.35))
    # croisillon : huit rayons plantés dans un moyeu de chêne cerclé
    x = -0.945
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
    r.append(A.cable(p, rc, bouts=(None, "effiloche"), teinte=0.55))
    sol = np.array([(-0.47, -1.010, rc), (-0.34, -1.085, rc), (-0.15, -1.110, rc), (0.04, -1.060, rc), (0.125, -0.960, rc), (0.085, -0.880, rc), (0.005, -0.900, rc)])
    r.append(A.cable(courbe(sol, 0.02), rc * 0.96, bouts=("effiloche", "net"), teinte=0.35))                                                   # un bout oublié par terre
    tour_ = lambda x0, x1, R, n: np.array([(x, R * math.cos(b), zc + R * math.sin(b)) for x in (x0, x1) for b in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    corps = [tour_(s * xj, s * (xj + E), Rj + 0.006, 14) for s in (-1, 1)] + [tour_(-xj, xj, Rt + 2 * rc, 12), tour_(-1.046, -xj, 0.190, 10), tour_(xj, 1.005, 0.126, 10)]
    for s in (-1, 1):
        corps.append(np.array([(s * 0.766 + i * 0.070, y * t, z) for i in (-1, 1) for t in (-1, 1) for y, z in ((0.77, 0.0), (0.26, zc + 0.10))]))
    return Produit(joint(r), corps, prises={"manoeuvre": [-0.945, -0.95, 0.0], "corde": [round(float(x), 3) for x in p[-1]]})


# ---------------------------------------------------------------------------------------------------------- bitte
@objet("bitte_bois", "Bitte de chêne", "amarrage", "Amarrer une barque ou tenir le bord du ponton ; premier plan des vues sur la mer.",
       ("fût gercé de haut en bas par le sel et le soleil", "tête en champignon, noircie et lustrée par cent ans de cordages", "trois tours de grosse aussière, le reste jeté en couronne"),
       ("fût d'un seul tronc à tête tournée, gardée", "pieu carré chanfreiné, écarté : c'est déjà le poteau du garde-corps"), ("nue", "amarree"), 60000, 0.75)
def bitte_bois(A, v):
    z = np.linspace(-0.004, 0.880, 34)
    R = lambda h: 0.198 - 0.012 * np.clip(h / 0.8, 0, 1) + 0.010 * np.exp(-np.clip(h, 0, None) / 0.05) + 0.040 * np.clip((h - 0.780) / 0.10, 0, 1) ** 2.2
    r = [fut(A, np.column_stack([R(z), z]), 13, teinte=0.25, creux=0.013, segments=132, fil=0.0030)]
    pr = courbe([(0.206, 0, 0.872), (0.222, 0, 0.880), (0.244, 0, 0.894), (0.256, 0, 0.916), (0.256, 0, 0.948), (0.244, 0, 0.984), (0.218, 0, 1.016), (0.180, 0, 1.036), (0.140, 0, 1.044)], 0.0075)
    tete = fut(A, pr[:, [0, 2]], 7, teinte=0.0, creux=0.006, bosse=0.0050, segments=72).masque(AO, 0.50)
    r += [tete, A.disque(0.1425, "Bois:bout_rond1", 40, bombe=0.008, teinte=0.05, rangs=[0.0, 0.35, 0.7, 1.0]).masque(AO, 0.50).deplace(z=1.0415)]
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
        r.append(A.cable(p, c, bouts=("net", "effiloche"), teinte=0.72))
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
       ("piliers et lisses, gardée", "cordages tendus, gardés pour les petits pontons"), ("travee", "filet", "pilier"), 56000, 0.55)
def garde_corps_chene(A, v):
    L = 3.70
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
    return Produit(joint(r), corps, prises={"suivant": [L, 0, 0], "lanterne": [0, 0, 1.3485]})


# ------------------------------------------------------------------------------------------------------------ filet
# ------------------------------------------------------------------------------------------------------- lanterne
@objet("lanterne_poteau", "Lanterne de pilier", "lumiere", "Éclairer le bord du ponton ; se pose sur le chapeau d'un pilier.",
       ("cage à six pans qui s'évase vers le toit, bronze noirci", "toit droit à six pans, boule au sommet polie par la main", "une vraie flamme de mèche derrière du vieux verre, suie au plafond"),
       ("sobre, à pans droits, gardée : elle suit l'image de référence", "toit creusé comme une vague, gardée pour les façades"), ("allumee", "eteinte"), 9000, 0.0)
def lanterne_poteau(A, v):
    n, allumee, br = 6, v == "allumee", "Metal:tole_n1"
    zb, zh, Rb, Rh = 0.088, 0.352, 0.104, 0.137                                                          # bas et haut des vitres, rayons aux coins
    R = lambda z: Rb + (Rh - Rb) * (z - zb) / (zh - zb)
    a = 2 * math.pi * (np.arange(n + 1) + 0.5) / n                                                       # les coins de `pans`
    coin = np.column_stack([np.cos(a), np.sin(a)])
    r = [A.pans([(0.0, 0.0), (0.090, 0.0), (0.092, 0.013), (0.080, 0.020), (0.074, 0.030), (0.078, 0.041), (0.094, 0.050), (0.121, 0.056), (0.122, 0.071), (0.112, 0.078), (0.0, 0.078)], br, n)]           # pied mouluré
    cadre = lambda z0, z1, e, s: A.pans([(R(z0) - e, z0), (R(z0) + s, z0), (R(z1) + s, z1), (R(z1) - e, z1), (R(z0) - e, z0)], br, n, 0.0015)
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
    r.append(A.pans([(0.085, 0.3565), (0.166, 0.3525), (0.1695, 0.3560), (0.1680, 0.3640), (0.1000, 0.4440), (0.0330, 0.5160), (0.0330, 0.5230), (0.0, 0.5235)], br, n, teinte=0.55))                             # toit : un bord fin, six pans droits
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
    r.append(A.tour([(0.0, 0.0780), (0.044, 0.0780), (0.0560, 0.0815), (0.0585, 0.0880), (0.0540, 0.0950), (0.0380, 0.1005), (0.0230, 0.1020), (0.0190, 0.1040), (0.0190, 0.1110), (0.0125, 0.1125), (0.0, 0.1120)], "Metal:tole_c1", 26, v=(0.02, 0.8), teinte=0.3).masque(AO, 0.75))
    r.append(A.tube([(0, 0, 0.1105), (0.0015, 0, 0.1240)], 0.0075, "Etoffe:toron1", 8, bouts=True, tour=0.3, teinte=0.0).masque(AO, 0.25))
    if allumee:
        r.append(A.flamme(0.114, 0.058).deplace(0, 0, 0.1180))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.165, 0.53)], [feu([0, 0, 0.185], 0.55, 6.0)] if allumee else [])


# ---------------------------------------------------------------------------------------------------------- nasse
@objet("nasse_dome", "Nasse en dôme", "peche", "Pêcher le crabe ; posée près d'une porte ou au pied d'un tas de bois.",
       ("cage d'osier à jour : montants et lisses croisés à la main", "pied fait d'une grosse tresse", "couvercle tressé en spirale et son anse"),
       ("dôme à jour, gardée", "cylindre couché, gardée pour le casier à crabes"), ("posee",), 48000, 0.12)
def nasse_dome(A, v):
    R = lambda z: np.interp(z, [0.0, 0.045, 0.13, 0.20, 0.27, 0.33, 0.38, 0.420, 0.445], [0.312, 0.318, 0.316, 0.303, 0.277, 0.240, 0.196, 0.152, 0.128])
    osier, r, n = "Etoffe:toron1", [], 26
    jeu = A.r.normal(0, 1, (n, 3))
    lisses = [0.082, 0.128, 0.139, 0.186, 0.232, 0.243, 0.288, 0.332, 0.343, 0.384, 0.395, 0.406, 0.417]
    for k in range(n):                                                                                  # montants, un peu tordus, un sur neuf refendu et plus clair
        z = np.linspace(0.030, 0.447, 24)
        a = 2 * math.pi * (k + 0.10 * jeu[k, 0]) / n + 0.020 * np.sin(9 * z + jeu[k, 1])
        d = R(z) + 0.0022 * np.sin(17 * z + 3 * jeu[k, 2])
        r.append(A.tube(np.column_stack([d * np.cos(a), d * np.sin(a), z]), np.linspace(0.0066, 0.0050, 24) * A.u(0.88, 1.12), osier, 7, tour=0.45, teinte=0.1 if k % 9 == 4 else A.u(0.45, 1.0)))
    for i, z0 in enumerate(lisses):                                                                     # lisses : dessus, dessous, dessus…
        a = np.linspace(0, 2 * math.pi, 6 * n, endpoint=False)
        s = 1 if i % 2 else -1
        d = R(z0) + s * 0.0076 * np.cos(n * a / 2) + 0.0008 * np.sin(5 * a + i)
        r.append(A.tube(np.column_stack([d * np.cos(a), d * np.sin(a), z0 + 0.0030 * np.sin(3 * a + 2.1 * i) + 0.0016 * np.sin(11 * a + i)]), 0.0052 * A.u(0.9, 1.1), osier, 7, ferme=True, tour=0.40, teinte=A.u(0.35, 0.95)))
    for i in range(4):                                                                                  # la grosse tresse du pied
        a = np.linspace(0, 2 * math.pi, 150, endpoint=False)
        b = 17 * a + i * math.pi / 2
        d, z = 0.334 + 0.0170 * np.cos(b), 0.0285 + 0.0160 * np.sin(b)
        r.append(A.tube(np.column_stack([d * np.cos(a), d * np.sin(a), z]), 0.0112, osier, 8, ferme=True, tour=0.55, teinte=A.u(0.4, 0.9)))
    w = np.linspace(0, 2 * math.pi * 9.0, 9 * 44)                                                        # couvercle : deux brins lancés en spirale autour de quatorze rayons
    for s in (0, 1):
        d = 0.012 + (0.152 - 0.012) * (w / w[-1]) ** 0.96
        z = 0.474 - 0.34 * d ** 1.55 + 0.0042 * np.cos(7 * w + s * math.pi) * np.clip(d / 0.05, 0.2, 1)
        r.append(A.tube(np.column_stack([d * np.cos(w + s * math.pi), d * np.sin(w + s * math.pi), z]), 0.0046, osier, 6, bouts=True, tour=0.35, teinte=0.55 + 0.25 * s))
    for k in range(14):
        a, d = 2 * math.pi * k / 14, np.linspace(0.006, 0.157, 6)
        r.append(A.tube(np.column_stack([d * math.cos(a), d * math.sin(a), 0.4735 - 0.34 * d ** 1.55]), 0.0038, osier, 6, bouts=True, tour=0.30, teinte=0.5))
    t = np.linspace(0, math.pi, 26)                                                                     # l'anse : trois brins tordus
    o = np.column_stack([0.060 * np.cos(t), 0 * t, 0.455 + 0.098 * np.sin(t) ** 0.8])
    for i in range(3):
        b = 5.5 * t + i * 2 * math.pi / 3
        r.append(A.tube(o + np.column_stack([0.0050 * np.cos(b) * np.cos(t), 0.0050 * np.sin(b), 0.0050 * np.cos(b) * np.sin(t)]), 0.0054, osier, 7, bouts=True, tour=0.40, teinte=0.75, haut=(0, 1, 0)))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.358, 0.20, 0.31), c_cylindre(0, 0, 0.20, 0.31, 0.27, 0.14)])
