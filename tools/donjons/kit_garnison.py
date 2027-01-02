"""La garnison : ce que douze gardes ont laissé contre les murs, et ce qu'ils ont préparé pour un treizième qui n'est pas venu.

    - l'ordre du compte : une ardoise qui dessine, vus d'en haut, les quatre gestes du Casque rouge ; qui la lit sait déjà où se mettre ;
    - l'atelier de la chaîne : une vertèbre pour enclume, le maillon resté ouvert ;
    - le lit du treizième : la couverture rouge du chef pliée en quatre, des bottes et un casque que personne n'a portés ;
    - le râtelier : des gaffes de garde, deux places vides ;
    - la table d'un seul, derrière la porte qu'il défend.

Repère des murs : origine au pied du mur, au milieu de la travée, la pièce vers -Y. Rien ne dépasse 1,05 m devant le mur : le rond du combat reste libre.
"""
from __future__ import annotations

from functools import lru_cache as cache

import numpy as np

from . import lettres as L
from .bruits import lisse, volume
from .ferrures import Coup, anneau, boulon, chainette, clou, corde, frappe, nappe, ourlet
from .etoffe import ROMAIN
from .formes import Maille, _unite, accorde, alea, balayage, bloc, boite, courbe, plan, pose, tournage
from .kit import gravats
from .kit_portes import maillon

MUR_Y = -0.125                                             # le nu de la première assise, la plus avancée du mur : ce qui pose au sol recule jusque-là
MUR_H = -0.084                                             # plus haut que 35 cm, ce que la maçonnerie avance au plus : ce qui pend ou s'accroche part de là
FIN = 0.42                                                 # le fil du bois d'un meuble est plus serré que celui d'une poutre


# ---- petites fabrications ------------------------------------------------------------------------------------------------------------------
def _trait(points, large, ferme=False, fin=3):
    """Le contour d'un trait de pinceau de largeur `large`, bouts ronds."""
    from shapely.geometry import LinearRing, LineString
    g = (LinearRing(points) if ferme else LineString(points)).buffer(large / 2, quad_segs=fin)
    return [np.array(r.coords)[:-1] for r in (g.exterior, *g.interiors)]


def _arc(c, r, a0, a1, n=24):
    """Un arc, en degrés comptés depuis le haut, positifs vers la droite."""
    a = np.radians(np.linspace(a0, a1, n))
    return np.column_stack([c[0] + r * np.sin(a), c[1] + r * np.cos(a)])


def galette(m, l, w, e, place, matiere, d=0, n=(30, 14, 7, 4), ton=0.5, bosses=0.0, graine=0, dos=True, angle=8):
    """Une étoffe rembourrée ou pliée : un rectangle aux bords ronds, d'épaisseur `e`, posé à l'origine. `bosses` : relief en mètres."""
    k = n[d]
    u = np.sin(np.linspace(-1, 1, k) * np.pi / 2) if d < 2 else np.linspace(-1, 1, k)
    X, Y = np.meshgrid(u, u)
    q = np.maximum(np.abs(X), np.abs(Y)) ** angle
    for haut in (1, -1) if dos else (1,):
        x, y = X * l / 2, Y * w / 2
        z = e / 2 + haut * e / 2 * np.sqrt(np.clip(1 - q, 0, 1))
        if bosses and haut > 0:
            z = z + bosses * (1 - q) * volume(np.column_stack([x.ravel(), y.ravel(), 0 * x.ravel() + graine]), 0.22, 3, 7).reshape(k, k)
        p = np.column_stack([x.ravel(), y.ravel(), z.ravel()])
        i = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel()
        t = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)])
        g = np.stack(np.gradient(p.reshape(k, k, 3), axis=(0, 1)), 0)
        nn = _unite(np.cross(g[1], g[0]).reshape(-1, 3))
        nn *= np.where(nn[:, 2:] * haut < 0, -1, 1)
        c = np.column_stack([np.full(k * k, ton), np.clip(0.06 + 0.55 * q.ravel() - 4 * bosses * (z.ravel() - z.max()), 0, 1) * 0.9, np.full(k * k, 0.15), np.zeros(k * k)])
        t = accorde(p, t, nn)
        p = (place[:3, :3] @ p.T).T + place[:3, 3]
        m.ajoute(p, t, np.column_stack([x.ravel(), y.ravel()]) / 0.4 + 0.31 * graine, matiere, n=nn @ np.linalg.inv(place[:3, :3]), c=c)
    return m


@cache(maxsize=32)
def casque_garde(etat=0, d=0):
    """Le casque de tous les gardes : une bernique de fer laquée, un cercle de cuivre, un anneau pour le pendre. 0 neuf, 1 porté, 2 enfoncé et ébréché.
    Origine au sol, posé sur son bord ; 36 cm de haut avec l'anneau, le front vers -Y."""
    m, r = Maille(), alea("casque_garde", etat)
    n, k = ((89, 30), (45, 14), (23, 8), (12, 6))[d]
    kc = k * 3 // 5
    a = np.linspace(0, 2 * np.pi, n)
    dos = 0.5 + 0.5 * np.sin(a)                             # 1 derrière, 0 devant
    R, zb, H = 0.148 + 0.012 * dos, 0.088 - 0.020 * dos, 0.205
    long = 0.074 + 0.022 * dos + (0.0035 * np.abs(np.cos(11 * a)) ** 0.7 if d < 2 else 0)
    if etat:
        long = long - 0.010 * etat * np.clip(volume(np.column_stack([np.cos(a), np.sin(a), 0 * a + etat]), 0.35, 3, 2), 0, 1)
    if etat == 2:
        long = long - 0.042 * np.clip(1 - (np.angle(np.exp(1j * (a - 5.4))) / 0.24) ** 2, 0, 1)
    pente = np.radians(30 + 8 * np.cos(2 * a))
    P, W = np.zeros((n, k, 3)), np.zeros((n, k))
    for j in range(k):
        if j < kc:                                          # la calotte, du sommet au bandeau
            x = (j / (kc - 1)) ** 0.85
            rr, z, s = R * x, zb + H * (1 - x ** 1.9) ** 0.93, x
        else:
            x = (j - kc + 1) / (k - kc)
            rr, z, s = R + 0.004 + np.cos(pente) * long * x, zb - np.sin(pente) * long * x + 0.010 * x ** 3, 1 + x
        P[:, j] = np.column_stack([rr * np.cos(a), rr * np.sin(a) + 0.022 * (1 - min(s, 1)) ** 1.2, z * np.ones(n)])
        W[:, j] = s
    flute = (0.40 - np.abs(np.cos(11 * a)) ** 0.7)[:, None] * lisse(W, 0.15, 0.50) * (1 - 0.8 * np.exp(-((W - 1) / 0.07) ** 2))
    nn = _unite(np.cross(np.gradient(P, axis=1).reshape(-1, 3), np.gradient(P, axis=0).reshape(-1, 3))).reshape(n, k, 3)
    nn *= np.sign((nn * (P - (0, 0, 0.05))).sum(-1, keepdims=True)) + 1e-9
    nn[:, 0] = (0, 0, 1)
    nn[0] = nn[-1] = _unite(nn[0] + nn[-1])
    if d < 2:
        P = P - nn * (0.0052 * flute)[..., None]
    lev = cre = np.zeros(n * k)
    if etat:
        coups = [Coup((0.10, -0.10, 0.22), 0.055, (-0.7, 0.6, -0.35), 0.016 * etat)] + ([Coup((-0.13, 0.03, 0.16), 0.050, (0.95, -0.2, -0.25), 0.020), Coup((0.02, -0.145, 0.15), 0.035, (0, 1, -0.2), 0.011)] if etat == 2 else [])
        q, lev, cre = frappe(P.reshape(-1, 3), coups)
        P = q.reshape(n, k, 3)
        P[-1] = P[0]
    bord = np.exp(-((W - 2) / 0.13) ** 2)
    use = (0.05, 0.35, 0.55)[etat]
    c = np.column_stack([np.full(n * k, (0.62, 0.48, 0.40)[etat]), np.clip(0.55 * flute.clip(0) + 0.5 * cre.reshape(n, k) + 0.35 * np.exp(-((W - 1) / 0.05) ** 2), 0, 1).ravel(), np.clip(use * (0.25 + 0.9 * (-flute).clip(0) * 1.6 + bord) + lev.reshape(n, k), 0, 1).ravel(), np.zeros(n * k)])
    nappe(m, P, n, k, "Laque", c, (0, 0, 0.10), ferme=True)
    Q = P - nn * 0.0032
    nappe(m, Q, n, k, "Fer", np.tile((0.30, 0.55, 0.05, 0), (n * k, 1)), (0, 0, 0.10), ferme=True, vers=-1)
    ourlet(m, P[:-1, -1], 0.0036, "Fer", d, ferme=True, c=(0.5, 0.1, 0.3 + use, 0))
    j = kc - 1
    cer = P[:-1, j] + nn[:-1, j] * (0.0015, 0.0034, 0.0040, 0.0050)[d]
    balayage(m, cer, np.tile((0.0125, 0.0026), (len(cer), 1)), "Cuivre", cotes=(8, 8, 4, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.55, 0.15, 0.7, 0))
    if d < 2:
        for i in range(11):
            b = int(round((i + 0.5) / 11 * (n - 1)))
            clou(m, P[b, j] + nn[b, j] * 0.0038, nn[b, j], 0.0062, d, "Cuivre", 0.7)
    h = P[0, 0]
    tournage(m, [(0.017, -0.004), (0.016, 0.004), (0.007, 0.009), (0.006, 0.018), (0.0, 0.020)], "Cuivre", cotes=(12, 8, 5, 4)[d], o=tuple(h), c=(0.5, 0.2, 0.6, 0))
    anneau(m, h + (0, 0, 0.030), (1, 0.2, 0), 0.0155, 0.0032, d, "Cuivre")
    if d < 2:                                               # la jugulaire, rentrée dessous ou qui dépasse
        q = courbe([(0.142, 0.0, 0.075), (0.16, -0.04, 0.030), (0.14, -0.13, 0.008), (0.10, -0.24, 0.005), (0.02, -0.285, 0.005)] if etat != 1 else [(-0.142, 0.0, 0.075), (-0.15, -0.06, 0.030), (-0.10, -0.16, 0.006), (-0.02, -0.25, 0.005), (0.08, -0.27, 0.005)], (26, 12)[d])
        balayage(m, q, np.tile((0.0022, 0.0085), (len(q), 1)), "Cuir", cotes=(6, 4)[d], haut=(0, 0, 1), c=(0.45, 0.2, 0.3, 0))
    return m


@cache(maxsize=16)
def botte(cote=1, neuve=True, d=0):
    """Une botte de garde, cuir graissé, semelle cloutée. Le bout vers -Y ; origine sous le talon."""
    m, r = Maille(), alea("botte", cote, neuve)
    P = np.array([(0, -0.212, 0.040, 0.030, 0.022), (0, -0.196, 0.043, 0.042, 0.033), (0, -0.150, 0.049, 0.050, 0.040), (0, -0.095, 0.060, 0.047, 0.050), (0, -0.045, 0.084, 0.042, 0.062), (0, -0.008, 0.125, 0.043, 0.060),
                  (0, 0.006, 0.180, 0.050, 0.058), (0, 0.010, 0.250, 0.058, 0.064), (0, 0.006, 0.330, 0.063, 0.068), (0, 0.006, 0.372, 0.064, 0.069)])
    k = (30, 14, 8, 5)[d]
    t = np.linspace(0, 1, len(P))
    q = courbe(P[:, :3], k)
    q[:, 0] += cote * 0.010 * np.sin(np.linspace(0, np.pi, k))      # un pied droit et un pied gauche
    ray = np.column_stack([np.interp(np.linspace(0, 1, k), t, P[:, 4]), np.interp(np.linspace(0, 1, k), t, P[:, 3])])
    plis = lambda l, a: 1 + 0.050 * np.sin(l * 210 + 0.8 * np.sin(a)) * np.exp(-((l - 0.30) / 0.060) ** 2) + 0.020 * np.sin(l * 70 + 3 * np.sin(a)) + 0.012 * np.sin(l * 31 + 2 * a)
    balayage(m, q, ray, "Cuir", cotes=(20, 12, 7, 5)[d], haut=(0, -0.7, 0.7), relief=plis if d == 0 else None, bouts=True, c=(0.42 if neuve else 0.30, 0.10, 0.15 if neuve else 0.5, 0))
    if d < 2:                                               # le revers : on voit dedans
        n = (21, 13)[d]
        a = np.linspace(0, 2 * np.pi, n)
        h = q[-1]
        G = np.stack([np.column_stack([h[0] + x * 0.063 * np.cos(a), h[1] + x * 0.068 * np.sin(a), np.full(n, z)]) for x, z in ((1.05, h[2] - 0.040), (1.07, h[2] + 0.004), (0.92, h[2] + 0.007), (0.86, h[2] - 0.02), (0.80, h[2] - 0.15), (0.0, h[2] - 0.17))], 1)
        nappe(m, G[:, :3], n, 3, "Cuir", np.tile((0.55, 0.15, 0.4, 0), (3 * n, 1)), (h[0], h[1], h[2] - 0.05), ferme=True)
        nappe(m, G[:, 2:], n, 4, "Cuir", np.tile([(0.45, 0.3, 0.3, 0), (0.2, 0.7, 0, 0), (0.05, 1.0, 0, 0), (0.05, 1.0, 0, 0)], (n, 1)), (h[0], h[1], h[2] - 0.05), ferme=True, vers=-1)
        for z, y, e in ((0.118, -0.006, 0.066), (0.292, 0.008, 0.073)):      # deux sangles
            b = np.linspace(0, 2 * np.pi, (24, 12)[d], endpoint=False)
            s = np.column_stack([(e * 0.86) * np.cos(b), y + e * np.sin(b), np.full(len(b), z) + 0.010 * np.sin(b)])
            balayage(m, s, np.tile((0.011, 0.0028), (len(b), 1)), "Cuir", cotes=4, ferme=True, haut=(0, 0, 1), c=(0.25, 0.2, 0.5, 0))
            boite(m, (0.006, 0.026, 0.028), "Cuivre", o=(cote * e * 0.86, y - 0.01, z), biseau=0.002, d=d, ton=0.6)
    s = np.array([(0.030, 0.045), (0.036, 0.0), (0.030, -0.06), (0.044, -0.12), (0.048, -0.17), (0.036, -0.220), (0.0, -0.238), (-0.036, -0.220), (-0.048, -0.17), (-0.044, -0.12), (-0.030, -0.06), (-0.036, 0.0), (-0.030, 0.045), (0.0, 0.054)])
    bloc(m, s[::-1] if ((s[:, 0] * np.roll(s[:, 1], -1) - np.roll(s[:, 0], -1) * s[:, 1]).sum() < 0) else s, plan((cote * 0.004, 0, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0.014, "Cuir", r, joint=0.0, biseau=0.003, fond=0.0, d=max(d, 1), ton=0.12)
    boite(m, (0.070, 0.066, 0.024), "Cuir", o=(0, 0.018, 0.013), biseau=0.004, d=d, ton=0.12)
    return m


def _planche(m, a, b, large, epais, r, d, ton=0.5, matiere="Bois"):
    """Une planche de `a` à `b`, à plat, de chant selon Z."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = (b - a) / np.linalg.norm(b - a)
    g = np.eye(4)
    v = _unite(np.cross((0, 0, 1.0), u)[None])[0]
    g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = u, v, np.cross(u, v), (a + b) / 2
    return boite(m, (np.linalg.norm(b - a), epais, large), matiere, biseau=min(epais, large) * 0.18, d=d, r=r, fil=0, ton=ton, mat4=g, tuile=FIN if matiere == "Bois" else None)


# ---- l'ordre du compte ---------------------------------------------------------------------------------------------------------------------
COMPTE = ("UN", "DEUX", "TROIS", "RELÈVE ?")
ARDOISE_L, ARDOISE_H, ARDOISE_Z = 1.96, 1.02, 1.64           # largeur, hauteur, milieu
DESSIN_Y, GRAND = -0.075, 1.38                               # le milieu des dessins, et leur grossissement


def _vu_d_en_haut(c, r=0.030):
    """Un casque vu du ciel : son bord, sa calotte, ses côtes."""
    t = [_trait(_arc(c, r, 0, 360, 29)[:-1], 0.0075, True), _trait(_arc(c, r * 0.42, 0, 360, 17)[:-1], 0.006, True)]
    return t + [_trait(np.array([_arc(c, r * 0.55, a, a, 1)[0], _arc(c, r * 0.86, a, a, 1)[0]]), 0.0045) for a in range(20, 380, 40)]


def _gestes():
    """Les quatre dessins : (au milieu de quelle colonne, les contours). Les formes sont celles que le jeu trace au sol."""
    k = ARDOISE_L / 4
    y = -0.075
    porte = lambda x: [_trait([(x - 0.085, y - 0.155), (x + 0.085, y - 0.155)], 0.014), _trait([(x - 0.085, y - 0.155), (x - 0.085, y - 0.130)], 0.010), _trait([(x + 0.085, y - 0.155), (x + 0.085, y - 0.130)], 0.010)]
    r = []
    x = -1.5 * k                                            # un : un fauchage large, devant
    r.append([*porte(x), *_vu_d_en_haut((x, y - 0.06)), *[_trait(_arc((x, y - 0.06), e, -70, 70), w) for e, w in ((0.075, 0.006), (0.110, 0.008), (0.150, 0.016))], _trait([_arc((x, y - 0.06), 0.052, -70, -70, 1)[0], _arc((x, y - 0.06), 0.150, -70, -70, 1)[0]], 0.006), _trait([_arc((x, y - 0.06), 0.052, 70, 70, 1)[0], _arc((x, y - 0.06), 0.150, 70, 70, 1)[0]], 0.006)])
    x = -0.5 * k                                            # deux : une chaîne, droit devant
    r.append([*porte(x), *_vu_d_en_haut((x, y - 0.06)), *[_trait([(x + s * 0.036, y - 0.025), (x + s * 0.036, y + 0.162)], 0.007) for s in (-1, 1)], *[_trait(np.column_stack([x + 0.013 * np.cos(np.linspace(0, 2 * np.pi, 15)[:-1]), y + 0.008 + i * 0.043 + 0.027 * np.sin(np.linspace(0, 2 * np.pi, 15)[:-1])]), 0.0065, True) for i in range(4)]])
    x = 0.5 * k                                             # trois : tout autour de lui
    r.append([*porte(x), *_vu_d_en_haut((x, y)), *[_trait(_arc((x, y), e, 0, 360, 41)[:-1], w, True) for e, w in ((0.062, 0.006), (0.090, 0.008), (0.122, 0.016))]])
    x = 1.5 * k                                             # relève ? : on se met à son côté, ni devant ni derrière
    r.append([*porte(x), *_vu_d_en_haut((x - 0.055, y - 0.03)), *_vu_d_en_haut((x + 0.055, y - 0.03)), _trait(_arc((x - 0.055, y - 0.03), 0.075, -38, 38, 15), 0.006), _trait(_arc((x + 0.055, y - 0.03), 0.075, -38, 38, 15), 0.006), _trait([(x - 0.012, y + 0.085), (x, y + 0.100), (x + 0.012, y + 0.085)], 0.007)])
    return r


def vecu(m, graine=0, sol=True):
    """La vie passée dessus : gras et poussière par plaques, tons inégaux, et l'eau du sol qui remonte dans les pieds."""
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
        c = np.array(c, float)
        fort = 0.45 if mat in ("Toile", "Garance", "Laque", "Ardoise") else 1.0
        c[:, 0] = np.clip(c[:, 0] + fort * 0.20 * volume(p + graine, 0.45, 2, 21), 0, 1)
        c[:, 1] = np.clip(c[:, 1] + fort * (0.26 * np.clip(volume(p + graine, 0.16, 3, 22), 0, 1) + (0.55 * np.exp(-np.clip(p[:, 2], 0, 9) / 0.09) if sol else 0)), 0, 1)
        m.lots[i] = (p, n, uv, c, t, mat)
    return m


def reglement(d=0):
    """L'ordre du compte, à hauteur d'yeux près de la porte : les quatre gestes du gardien, dessinés vus d'en haut, dans leur ordre.
    Les doigts de huit siècles de garde ont poli l'ardoise là où l'on répond à la relève."""
    m, r = Maille(), alea("reglement")
    l, h, z = ARDOISE_L, ARDOISE_H, ARDOISE_Z
    c = plan((0, MUR_H - 0.012, z))
    q = np.array([(-l / 2, -h / 2 + 0.03), (-l / 2 + 0.05, -h / 2), (l / 2 - 0.21, -h / 2), (l / 2 - 0.05, -h / 2 + 0.115), (l / 2, -h / 2 + 0.17), (l / 2, h / 2 - 0.02), (l / 2 - 0.03, h / 2), (-l / 2 + 0.02, h / 2), (-l / 2, h / 2 - 0.03)])
    bloc(m, q, c, 0.046, "Ardoise", r, joint=0.0, biseau=0.006, fond=-0.004, d=d, ton=0.28, tourne=0.0)
    for i, (p, n, uv, co, t, mat) in enumerate(m.lots):     # le poli des doigts : trois taches qui se touchent sous le dernier geste, une plus légère sous le premier
        u, v = p[:, 0], p[:, 2] - z
        doigts = sum(f * np.exp(-((u - x) ** 2 / (0.13 * e) ** 2 + (v - y) ** 2 / (0.085 * e) ** 2)) for x, y, e, f in ((0.66, -0.115, 1.2, 1.0), (0.80, -0.14, 1.0, 0.9), (-0.74, -0.10, 1.2, 0.45), (0.25, -0.10, 1.0, 0.3)))
        co = np.array(co, float)
        co[:, 0] = np.clip(co[:, 0] + 0.55 * doigts, 0, 1)
        co[:, 1] *= 1 - 0.8 * doigts.clip(0, 1)
        m.lots[i] = (p, n, uv, co, t, mat)
    face = plan((0, MUR_H - 0.012 - 0.0470, z))
    encre, pale = (0.95, 0.0, 0.15, 0), (0.62, 0.05, 0.1, 0)
    pose_ = dict(fond=-0.008 if d == 0 else None, d=min(d, 1))
    if d < 3:
        L.texte(m, "ORDRE DU COMPTE", face, 0.092, L.TITRE, 0.0034, "Os", encre, d, espace=0.10, y=0.330)
    if d < 2:
        t = L.largeur("ORDRE DU COMPTE", L.TITRE, 0.092, 0.10) / 2 + 0.035
        for s in (-1, 1):
            L.releve(m, _trait([(s * t, 0.376), (s * (l / 2 - 0.055), 0.376)], 0.007), face, 0.0030, "Os", pale, **pose_)
        for i, dessins in enumerate(_gestes()):
            x = (i - 1.5) * l / 4
            L.texte(m, COMPTE[i], face, 0.050, L.GRAS, 0.0030, "Os", encre, d, espace=0.06, x=x, y=0.215)
            for t in dessins:
                t = [(a - (x, DESSIN_Y)) * GRAND + (x, DESSIN_Y + 0.015) for a in t]
                L.releve(m, t, face, 0.0030, "Os", encre if i == 3 else (0.80, 0.03, 0.15, 0), **pose_)
            if i:
                L.releve(m, _trait([(x - l / 8, 0.25), (x - l / 8, -0.24)], 0.0045), face, 0.0026, "Os", pale, **pose_)
        L.texte(m, "À la relève, on se tient à son côté. Ni devant, ni derrière.", face, 0.046, L.ITALIQUE, 0.0028, "Os", encre, d, espace=0.03, y=-0.375)
    for s in (-1, 1):                                       # quatre griffes de cuivre la tiennent ; en bas, elles portent
        for v, e in ((h / 2 - 0.10, 1), (-h / 2 + 0.15 + 0.10 * (s > 0), -1)):
            x0 = s * (l / 2)
            zz = z + v
            e_ = 0.007
            k = (14, 8, 5, 4)[d]
            # elle sort d'un joint du mur, passe sous la tranche et revient mordre la face
            g = courbe([(x0 + s * 0.062, 0.05, zz), (x0 + s * 0.056, MUR_H + 0.055, zz), (x0 + s * 0.040, MUR_H - 0.006, zz), (x0 + s * 0.018, MUR_H - 0.040, zz), (x0 + s * 0.004, MUR_H - 0.0665, zz), (x0 - s * 0.050, MUR_H - 0.0665, zz)], k)
            balayage(m, g, np.tile((0.028, e_), (k, 1)), "Cuivre", cotes=(8, 6, 4, 4)[d], haut=(0, 0, 1), c=(0.5, 0.15, 0.7, 0))
            if d < 2:                                       # un rivet à tête ronde, que les manches ont poli
                clou(m, (x0 - s * 0.030, MUR_H - 0.0665 - e_, zz), (0, -1, 0), 0.0085, d, "Cuivre")
    if d < 2:                                               # un tabouret de lecture : une marche, pour les plus petits
        boite(m, (0.62, 0.24, 0.05), "Bois", o=(0.52, MUR_Y - 0.21, 0.205), biseau=0.010, d=d, r=r, fil=0, ton=0.45)
        for x in (0.28, 0.76):
            boite(m, (0.05, 0.22, 0.18), "Bois", o=(x, MUR_Y - 0.21, 0.09), biseau=0.008, d=d, r=r, fil=1, ton=0.38)
    return m


# ---- le tableau de la relève ---------------------------------------------------------------------------------------------------------------
JETON = 0.070                                               # rayon d'un jeton
TABLEAU = (1.06, 2.20)                                      # demi-largeur entre les deux côtes, hauteur du bandeau
RANGS = ((1.90, 7), (1.45, 6))                              # hauteur des crochets, nombre par rang
PAS_JETON = 0.285
DEVISE = "En partant, retourne ton jeton. En rentrant, aussi."


def _crochets():
    """(numéro, x, hauteur) des treize crochets, de gauche à droite et de haut en bas."""
    return [(1 + sum(k for _, k in RANGS[:j]) + i, (i - (n - 1) / 2) * PAS_JETON, z) for j, (z, n) in enumerate(RANGS) for i in range(n)]


def jeton(place, d=0, matiere="Cuivre", graine=0, neuf=False):
    """Un jeton de ronde, 14 cm de cuivre. `place` : là où son anneau porte sur le crochet. On le voit de dos : martelé, bordé, et les tours
    de garde cochés à la pointe par paquets de treize. `neuf` : de face, son numéro et la place d'un nom que personne n'a gravé."""
    m, r = Maille(), alea("jeton", graine, neuf)
    un, R = Maille(), JETON
    f = r.uniform(0, 6.28, 3)
    bosse = lambda a: 1 + 0.008 * np.sin(3 * a + f[0]) + 0.005 * np.sin(7 * a + f[1])
    ton = r.uniform(0.02, 0.34) if not neuf else 0.66
    tournage(un, np.array([(0.0, -0.0030), (R - 0.004, -0.0030), (R, -0.0012), (R + 0.0006, 0.0018), (R - 0.0012, 0.0046), (R - 0.0062, 0.0050), (R - 0.0092, 0.0030), (0.55 * R, 0.0026), (0.0, 0.0032)]), matiere,
             cotes=(36, 16, 9, 6)[d], section=bosse if d < 2 else None, c=(ton, 0.62 if not neuf else 0.10, 0.22 if not neuf else 0.80, 0))
    va = r.uniform(0, 1, 2)
    un.lots = [(p, n, p[:, :2] / 0.42 + va, c, t, q) for p, n, uv, c, t, q in un.lots]      # à plat : enroulée, la matière faisait une fleur au milieu du disque
    anneau(un, (0, R + 0.0088, 0.0010), (0, 0, 1), 0.0118, 0.0036, d, matiere, c=(ton, 0.05, 0.95, 0))      # la bélière, brasée sur le bord
    face = lambda q: np.column_stack([q[:, 0], q[:, 1], q[:, 2] + 0.0029])
    if d < 2 and neuf:
        L.texte(un, "XIII", face, 0.034, L.TITRE, 0.0008, "Fer", (0.10, 0.4, 0.10, 0), d, espace=0.06, y=0.014)      # niellé : noir sur le cuivre neuf
        L.releve(un, [np.array([(-0.040, -0.030), (0.040, -0.030), (0.040, -0.0282), (-0.040, -0.0282)])], face, 0.0006, "Fer", (0.10, 0.4, 0.10, 0), fond=0.0, d=d)
    elif d == 0:                                            # les coches : cinq siècles de tours, ou quelques semaines
        traits, y = [], 0.040
        for _ in range(int(r.integers(2, 6))):
            demi = np.sqrt(max(0.0, 0.055 ** 2 - y ** 2))
            x = -demi
            while x < demi - 0.006 and len(traits) < 90:
                traits.append(((x + r.normal(0, 0.0004), y - 0.0055), (x + r.normal(0.0008, 0.0006), y + 0.0055 + r.normal(0, 0.0008))))
                x += 0.0042 if len(traits) % 13 else 0.0105
            y -= 0.0185
        P, T = [], []
        for a, b in traits:
            a, b = np.array(a), np.array(b)
            n = np.array([b[1] - a[1], a[0] - b[0]]) / np.linalg.norm(b - a) * 0.00055
            T += [(len(P), len(P) + 1, len(P) + 2), (len(P), len(P) + 2, len(P) + 3)]
            P += [a - n, b - n * 0.5, b + n * 0.5, a + n]
        P = np.column_stack([P, np.full(len(P), 0.00042)])
        q = face(P)
        nn = np.tile((0, 0, 1.0), (len(q), 1))
        un.ajoute(q, accorde(q, T, nn), P[:, :2] * 3, matiere, n=nn, c=np.tile((0.95, 0.0, 1.0, 0), (len(q), 1)))
    m.joint(un, place @ pose(0, 0, -R - 0.0170, 0, 90))      # il pend : le haut de la bélière repose sur le crochet
    return m


def _bois_du_tableau(m, r, d):
    """Deux os pour montants, cinq planches, un bandeau. Rend, pour une hauteur, le nu du bois (Y)."""
    demi, haut = TABLEAU
    axe = lambda z: np.interp(z, [0, haut + 0.14], [MUR_Y - 0.065, MUR_H - 0.048])      # les montants penchent vers le mur
    for s in (-1, 1):
        z = np.linspace(0, haut + 0.14, (26, 12, 6, 4)[d])
        f = z / z[-1]
        balayage(m, np.column_stack([s * (demi - 0.14 - 0.02 * np.sin(np.pi * f)), axe(z), z]), np.interp(f, [0, 0.05, 0.45, 0.92, 1], [0.060, 0.046, 0.036, 0.042, 0.052]), "Os", cotes=(16, 9, 6, 4)[d], haut=(0, 1, 0), c=(0.52, 0.18, 0.40, 0))
    nu = lambda z: float(axe(z)) - 0.033
    e = 0.030
    planches = [1.265 + 0.212 * i for i in range(5)]
    for i, z in enumerate(planches + [haut]):
        fronton = i == len(planches)
        h, ep = (0.196, 0.046) if fronton else (0.207, e)
        y = nu(z) - ep / 2
        a, b = -demi + r.uniform(0, 0.014), demi - r.uniform(0, 0.014)
        _planche(m, (a, y, z), (b, y, z), h, ep, r, d, r.uniform(0.30, 0.62) if not fronton else 0.42)
        if d < 2:
            for s in (-1, 1):
                for w in (-0.055, 0.055):                   # deux clous par montant, jamais tout à fait alignés
                    clou(m, (s * (demi - 0.15) + r.normal(0, 0.006), y - ep / 2, z + w + r.normal(0, 0.005)), (0, -1, 0), 0.0105, d)
    return lambda z: nu(min(planches, key=lambda q: abs(q - z))) - e, nu(haut) - 0.046


def tableau_releve(d=0):
    """Le tableau de la relève : treize crochets, douze jetons retournés. Douze sont partis et personne n'est revenu remettre le sien à l'endroit.
    Le treizième crochet est nu, et le bois en dessous a été poli par une main qui venait voir."""
    m, r = Maille(), alea("releve")
    nu, fronton = _bois_du_tableau(m, r, d)
    encre = (0.90, 0.02, 0.25, 0)
    if d < 3:
        L.texte(m, DEVISE, plan((0, fronton, TABLEAU[1])), 0.052, L.ITALIQUE, 0.0026, "Os", encre, d, espace=0.035)
    for n, x, z in _crochets():
        y = nu(z)
        k = (11, 6, 4, 3)[d]
        if d < 3:                                           # le crochet, forgé d'une seule tige : une rosace aplatie, un bec relevé
            tournage(un := Maille(), [(0.0, 0.0), (0.0165, 0.0), (0.0175, 0.0015), (0.0120, 0.0042), (0.0, 0.0050)], "Fer", cotes=(14, 8, 5)[d], c=(0.5, 0.25, 0.5, 0))
            m.joint(un, pose(x, y + 0.0004, z + 0.016, 0, 90))
        q = courbe([(x, y + 0.006, z + 0.016), (x, y - 0.014, z + 0.010), (x, y - 0.034, z), (x, y - 0.049, z + 0.006), (x + 0.001, y - 0.054, z + 0.026), (x + 0.001, y - 0.048, z + 0.036)], k)
        balayage(m, q, np.interp(np.linspace(0, 1, k), [0, 0.45, 0.8, 1], [0.0060, 0.0052, 0.0044, 0.0026]), "Fer", cotes=(9, 6, 4, 3)[d], c=(0.5, 0.10, 0.85, 0))
        if d < 2:
            L.texte(m, ROMAIN[n], plan((x, y, z + 0.066)), 0.030, L.TITRE, 0.0020, "Os", encre, d, espace=0.05)
        if n < 13:
            m.joint(jeton(pose(x, y - 0.034, z - 0.0046, r.uniform(-9, 9), 0, r.uniform(-2.5, 2.5)), d, "Fer" if n == 12 else "Cuivre", graine=n))
    # la tablette : une craie au bout de sa ficelle, et la place du jeton neuf
    z0, y0 = 1.145, nu(1.265)
    _planche(m, (-0.80, y0 - 0.030, z0), (0.80, y0 - 0.030, z0), 0.022, 0.105, r, d, 0.50)
    if d < 3:
        for x in (-0.62, 0.62):
            balayage(m, courbe([(x, y0 + 0.012, z0 - 0.120), (x, y0 - 0.018, z0 - 0.075), (x, y0 - 0.062, z0 - 0.010)], (9, 6, 4)[d]), 0.0095, "Os", cotes=(9, 6, 4)[d], c=(0.5, 0.2, 0.3, 0))
    if d < 2:
        balayage(m, [(-0.560, y0 - 0.050, z0 + 0.0205), (-0.498, y0 - 0.044, z0 + 0.0200)], np.array([0.0092, 0.0068]), "Craie", cotes=(10, 6)[d], c=(0.9, 0.0, 0.2, 0))
        corde(m, [(-0.700, y0 - 0.002, z0 + 0.088), (-0.660, y0 - 0.022, z0 + 0.018), (-0.610, y0 - 0.062, z0 + 0.0135), (-0.575, y0 - 0.040, z0 + 0.0135), (-0.548, y0 - 0.049, z0 + 0.0300)], 0.0022, 1, graine=7)
        clou(m, (-0.700, y0, z0 + 0.092), (0, -1, 0), 0.0075, d)
    return vecu(m, 4)


def jeton_treize(pendu=False, d=0):
    """Le jeton du treizième. Avant la relève, il attend à plat sur la tablette, jamais porté ; après, il pend à son crochet, à l'endroit."""
    nu, _ = _bois_du_tableau(Maille(), alea("releve"), 3)
    n, x, z = _crochets()[-1]
    if pendu:
        return jeton(pose(x, nu(z) - 0.034, z - 0.0046, 3.0, 0, 1.0), d, "Cuivre", neuf=True)
    return jeton(pose(0.36, nu(1.265) - 0.078 + JETON + 0.017 - 0.030, 1.145 + 0.011 + 0.0032, 14) @ pose(0, 0, 0, 0, -90), d, "Cuivre", neuf=True)


# ---- l'atelier de la chaîne ------------------------------------------------------------------------------------------------------------------
def vertebre(m, place, d=0, graine=0, e=1.0):
    """Une vertèbre du petit Titan échoué, debout sur sa face : un corps en bobine, deux ailes plates, une crête vers l'arrière. 52 cm de haut."""
    un, r = Maille(), alea("vertebre", graine)
    f = r.uniform(0, 6.28, 4)
    tournage(un, [(0.0, 0.004), (0.20, 0.0), (0.285, 0.004), (0.318, 0.022), (0.322, 0.062), (0.300, 0.110), (0.262, 0.175), (0.244, 0.262), (0.256, 0.345), (0.292, 0.415), (0.317, 0.462), (0.315, 0.500), (0.285, 0.519), (0.20, 0.522), (0.0, 0.516)], "Os", cotes=(56, 24, 13, 8)[d],
             section=lambda a: 1 + 0.050 * np.cos(2 * a + 0.2) + 0.022 * np.sin(3 * a + f[0]) + 0.014 * np.sin(7 * a + f[1]), c=(0.55, 0.15, 0.35, 0))
    if d < 3:                                               # les ailes : plates, larges au bout, un peu tombantes ; derrière, la crête et son trou
        k = (20, 9, 5)[d]
        t = np.linspace(0, 1, k)
        for s in (-1, 1):
            q = courbe([(s * 0.19, 0.05, 0.275), (s * 0.34, 0.09, 0.290), (s * 0.49, 0.15, 0.255), (s * 0.58, 0.19, 0.220)], k)
            balayage(un, q, np.column_stack([np.interp(t, [0, 0.35, 0.8, 0.95, 1], [0.118, 0.080, 0.108, 0.098, 0.055]), np.interp(t, [0, 0.35, 0.8, 0.95, 1], [0.070, 0.030, 0.021, 0.018, 0.010])]), "Os", cotes=(22, 11, 7)[d], haut=(0, 0, 1),
                     relief=(lambda l, a: 1 + 0.06 * np.sin(l * 23 + 2 * np.cos(a)) + 0.03 * np.sin(l * 61 + 3 * a)) if d == 0 else None, c=(0.55, 0.15, 0.35, 0))
        q = courbe([(0, 0.20, 0.270), (0.01, 0.36, 0.300), (0.015, 0.47, 0.330)], k)
        balayage(un, q, np.column_stack([np.interp(t, [0, 0.5, 0.9, 1], [0.105, 0.085, 0.100, 0.06]), np.interp(t, [0, 0.5, 0.9, 1], [0.085, 0.032, 0.026, 0.012])]), "Os", cotes=(20, 10, 6)[d], haut=(0, 0, 1), c=(0.55, 0.2, 0.3, 0))
    if d == 0:
        un.deforme(lambda p: p + 0.0075 * np.column_stack([volume(p + 7 * i, 0.075, 3, 5) for i in range(3)]) * lisse(p[:, 2:], 0.006, 0.05) * lisse(p[:, 2:], 0.516, 0.47))
    for i, (p, n, uv, c, t, mat) in enumerate(un.lots):     # noircie par le feu en haut, grasse à la taille, l'os clair sur les arêtes
        c = np.array(c, float)
        taille = np.exp(-((p[:, 2] - 0.26) / 0.13) ** 2)
        feu = lisse(p[:, 2], 0.40, 0.52) * (0.65 + 0.5 * volume(p, 0.10, 2, 9))
        c[:, 0] = np.clip(c[:, 0] + 0.25 * volume(p, 0.20, 2, 3) - 0.45 * feu, 0, 1)
        c[:, 1] = np.clip(c[:, 1] + 0.40 * taille + 0.45 * np.exp(-p[:, 2] / 0.05) + 0.40 * feu, 0, 1)
        un.lots[i] = (p, n, uv, c, t, mat)
    return m.joint(un, place @ pose(e=(e, e, e)))


def marteau(m, place, d=0, long=0.46, tete=0.16):
    """Un marteau de forge : le manche le long de X, la tête au bout, à plat."""
    un = Maille()
    k = (12, 7, 4, 3)[d]
    x = np.linspace(-long * 0.62, long * 0.38, k)
    balayage(un, np.column_stack([x, 0 * x, 0 * x]), np.column_stack([np.interp(x, [-long * 0.62, -long * 0.4, 0, long * 0.38], [0.020, 0.0165, 0.0150, 0.0155]), np.interp(x, [-long * 0.62, -long * 0.4, 0, long * 0.38], [0.0155, 0.0125, 0.0115, 0.012])]), "Bois", cotes=(10, 7, 5, 4)[d], tuile=FIN, c=(0.5, 0.1, 0.6, 0))
    y = np.linspace(-tete / 2, tete / 2, (11, 7, 4, 3)[d])
    f = np.abs(y) / (tete / 2)
    balayage(un, np.column_stack([np.full(len(y), long * 0.33), y, 0 * y]), 0.027 + 0.006 * f ** 3 - 0.003 * (f > 0.98), "Fer", cotes=8 if d < 2 else 4, haut=(0, 0, 1), c=(0.5, 0.1, 0.55, 0))
    return m.joint(un, place)


def tenaille(m, place, d=0, ouvre=9.0):
    """Une pince de forge, les mors vers le bas, l'axe à l'origine."""
    un = Maille()
    for s in (-1, 1):
        q = courbe([(s * 0.010, 0, -0.145), (s * 0.034, 0, -0.095), (s * 0.024, 0, -0.035), (0, 0, 0.0), (-s * 0.026, 0, 0.10), (-s * 0.034, 0, 0.30), (-s * 0.030, 0, 0.46)], (20, 11, 6, 4)[d])
        g = Maille()
        balayage(g, q, np.interp(np.linspace(0, 1, len(q)), [0, 0.15, 0.35, 0.5, 1], [0.011, 0.013, 0.014, 0.0095, 0.0075]), "Fer", cotes=(8, 6, 4, 3)[d], c=(0.45, 0.2, 0.5, 0))
        un.joint(g, pose(0, s * 0.010, 0, roulis=-s * ouvre / 2))
    boulon(un, (0, -0.022, 0), (0, 0.022, 0), 0.008, max(d, 1))
    return m.joint(un, place)


def seau(m, place, d=0, eau=True, graine=0):
    """Un seau à douelles cerclé de cuivre, 30 cm. L'eau de trempe y est encore, avec sa pellicule de suie."""
    un, r = Maille(), alea("seau", graine)
    n = 12 if d < 2 else 8
    for i in range(n):
        a = (i + 0.5) / n * 2 * np.pi
        w = 2 * 0.155 * np.tan(np.pi / n) * 0.985
        h = 0.310 + r.uniform(0, 0.008) + 0.052 * (i % (n // 2) == 0)      # deux douelles plus hautes, percées pour l'anse
        g = pose(0.150 * np.cos(a), 0.150 * np.sin(a), 0.155, np.degrees(a) + 90, 6)
        boite(un, (w, 0.016, h), "Bois", o=(0, 0, h / 2 - 0.155), biseau=0.003, d=d, r=r, fil=2, tuile=FIN, ton=r.uniform(0.25, 0.6), mat4=g)
    ecart = lambda a: np.cos((a * n / (2 * np.pi) % 1 - 0.5) * 2 * np.pi / n)      # le cercle suit les pans des douelles, sans jour
    for z in (0.055, 0.245):
        a = np.linspace(0, 2 * np.pi, (48, 24, 16, 8)[d], endpoint=False)
        e = (0.150 + (z - 0.155) * np.tan(np.radians(6)) + 0.0080 / np.cos(np.radians(6)) + 0.0024) / ecart(a)
        balayage(un, np.column_stack([e * np.cos(a), e * np.sin(a), 0 * a + z]), np.tile((0.013, 0.0030), (len(a), 1)), "Cuivre", cotes=(6, 5, 4, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.45, 0.2, 0.55, 0))
    tournage(un, [(0.145, 0.012), (0.0, 0.012)], "Bois", cotes=(20, 12, 8, 6)[d], c=(0.2, 0.7, 0, 0))
    if eau:
        tournage(un, [(0.157, 0.222), (0.0, 0.222)], "Ardoise", cotes=(24, 14, 8, 6)[d], c=(0.0, 1.0, 0, 0))
    if d < 3:                                               # l'anse de corde : un noeud derrière chaque oreille, et elle retombe sur le bord
        b = np.pi / n
        u, v = np.array([np.cos(b), np.sin(b), 0]), np.array([np.sin(b), -np.cos(b), 0])
        pts = [u * 0.196 + (0, 0, 0.334), u * 0.172 + (0, 0, 0.336), u * 0.130 + v * 0.045 + (0, 0, 0.345), u * 0.080 + v * 0.138 + (0, 0, 0.329), v * 0.172 + (0, 0, 0.3215)]
        pts += [p - 2 * u * (p @ u) for p in pts[-2::-1]]
        corde(un, pts, 0.0085, d, graine=graine)
        for s in (-1, 1):
            tournage(k_ := Maille(), [(0.0, -0.016), (0.013, -0.012), (0.0175, 0.0), (0.013, 0.012), (0.0, 0.016)], "Chanvre", cotes=(12, 8, 6)[d], vif=99, c=(0.45, 0.35, 0.3, 0))
            un.joint(k_, pose(*(s * u * 0.190 + (0, 0, 0.334)), np.degrees(b), 0, 90))
    return m.joint(un, place)


def _maillon_ouvert(d):
    """Le treizième maillon : son fer n'a jamais été refermé. Couché à plat, X dans sa longueur."""
    from .kit_chaine import FER, LIEN
    m = Maille()
    ry, rx = LIEN / 2 - FER, LIEN * 0.58 / 2 - FER
    a = np.linspace(0.20, 2 * np.pi - 0.30, (40, 24, 12, 8)[d]) + np.pi / 2 + 0.55
    q = np.column_stack([np.sign(np.sin(a)) * (ry - rx) + rx * np.sin(a), rx * np.cos(a), 0 * a])
    q[0] += (0.010, 0.030, 0.035); q[1] += (0.005, 0.015, 0.016)      # un bout relevé au marteau
    f = np.linspace(0, 1, len(q))
    ray = FER * (1 - 0.30 * np.exp(-(f / 0.05) ** 2) - 0.26 * np.exp(-((1 - f) / 0.05) ** 2))
    balayage(m, q, ray, "Fer", cotes=(14, 9, 6, 4)[d], haut=(0, 0, 1), c=(0.35, 0.15, 0.45, 0))
    return m


def atelier_chaine(d=0):
    """On refermait ici les maillons que la chaîne ouvrait. Le dernier attend sur l'enclume : il fallait être deux pour le tenir."""
    m, r = Maille(), alea("atelier")
    e0 = pose(0.12, -0.60, 0, 14)
    vertebre(m, e0, d)
    g = e0 @ pose(0, 0, 0.515)                              # la table de fer, coiffée sur l'os, et sa corne
    boite(m, (0.40, 0.27, 0.060), "Fer", biseau=0.012, d=d, ton=0.40, mat4=g @ pose(0.0, 0, 0.026))
    k = (14, 8, 5, 4)[d]
    x = np.linspace(0.18, 0.46, k)
    balayage(m, (g[:3, :3] @ np.column_stack([x, 0 * x, 0.026 + 0.018 * ((x - 0.18) / 0.28) ** 2]).T).T + g[:3, 3], np.interp(x, [0.18, 0.24, 0.40, 0.46], [0.030, 0.052, 0.024, 0.006]), "Fer", cotes=(12, 8, 6, 4)[d], haut=(0, 0, 1), c=(0.45, 0.1, 0.75, 0))
    if d < 2:
        for a in range(4):                                  # quatre agrafes de cuivre dans l'os
            b = np.radians(45 + 90 * a)
            p = g @ [0.17 * np.sign(np.cos(b)), 0.118 * np.sign(np.sin(b)), 0, 1]
            clou(m, p[:3] + (0, 0, 0.055), (0, 0, 1), 0.013, d, "Cuivre")
    z = 0.515 + 0.056
    from .kit_chaine import FER, LIEN, PAS
    m.joint(_maillon_ouvert(d), e0 @ pose(-0.05, -0.01, z + FER, 186))
    marteau(m, e0 @ pose(0.10, -0.085, z + 2 * FER + 0.028, 118, -2), d, 0.52, 0.17)
    # la chaîne réparée, lovée au sol contre le mur : chaque maillon passe dans le précédent
    q = courbe([(-0.42, -0.92, 0), (-0.72, -0.96, 0), (-0.98, -0.76, 0), (-0.92, -0.46, 0), (-0.62, -0.36, 0), (-0.38, -0.44, 0)], 200)
    _chaine_au_sol(m, q, d, r)
    # les outils au mur : deux cales de chêne chassées dans les joints portent la planche
    for x in (-0.90, 0.54):
        boite(m, (0.075, 0.155, 0.235), "Bois", o=(x, MUR_H + 0.0755, 1.56), biseau=0.007, d=d, r=r, fil=2, ton=0.34, tuile=FIN)
    _planche(m, (-0.98, MUR_H - 0.020, 1.56), (0.62, MUR_H - 0.020, 1.56), 0.15, 0.036, r, d, 0.42)
    if d < 2:
        for x in (-0.93, 0.57):
            for s in (-0.045, 0.045):
                clou(m, (x, MUR_H - 0.038, 1.56 + s), (0, -1, 0), 0.011, d)
    fond, pied = 1.535, 0.0065                              # l'axe du fer au creux d'un crochet, et son demi-calibre
    croc = lambda x: balayage(m, courbe([(x, MUR_H - 0.030, 1.545), (x, MUR_H - 0.085, fond), (x, MUR_H - 0.100, 1.575)], (9, 6, 4, 3)[d]), pied, "Fer", cotes=(7, 5, 4, 3)[d], c=(0.4, 0.2, 0.6, 0))
    for x in (-0.80, -0.14, 0.18, 0.45):
        croc(x)
    tenaille(m, pose(-0.80, MUR_H - 0.090, fond + 0.047, 0, 0, 180), d)      # à cheval sur son crochet, les mors en l'air
    zt = 1.562                                              # la masse : sa tête porte sur deux chevilles, le manche pend entre elles
    for s in (-1, 1):
        balayage(m, [(-0.47 + s * 0.047, y, zt - 0.0283 - 0.0078 + (MUR_H - 0.094 - y) * 0.09) for y in (MUR_H - 0.030, MUR_H - 0.085, MUR_H - 0.138)], np.array([0.0080, 0.0078, 0.0072]), "Fer", cotes=(8, 6, 4, 3)[d], c=(0.4, 0.2, 0.7, 0))
    marteau(m, pose(-0.47, MUR_H - 0.094, zt - 0.145, 90, 0, -90), d, 0.44, 0.15)
    if d < 3:                                               # un ciseau à froid à son anneau, un anneau de rechange ; le dernier crochet est nu
        za = fond + pied + 0.0045 - 0.020                   # le fer de l'anneau repose au creux du crochet
        anneau(m, (-0.14, MUR_H - 0.086, za), (0, 1, 0), 0.020, 0.0045, d)
        q = [(-0.14, MUR_H - 0.086, za - 0.020 + 0.016), (-0.14, MUR_H - 0.086, za - 0.30), (-0.14, MUR_H - 0.086, za - 0.335)]
        balayage(m, q, np.array([(0.012, 0.012), (0.011, 0.011), (0.020, 0.0025)]), "Fer", cotes=(8, 6, 4)[d], haut=(0, 1, 0), c=(0.5, 0.15, 0.6, 0))
        anneau(m, (0.18, MUR_H - 0.090, 1.545 - 0.078), (0, 1, 0.1), 0.085, 0.0125, d, c=(0.5, 0.1, 0.5, 0))
    seau(m, pose(0.80, -0.67, 0, 20), d)
    for i in range((5, 4, 2, 1)[d]):                        # des barres de fer, appuyées au mur
        x = 0.86 + 0.045 * i
        balayage(m, [(x + 0.03, -0.44 + 0.03 * (i % 2), 0.012), (x + 0.05 * np.sin(i * 2.1), MUR_H - 0.016, 1.38 + 0.12 * np.cos(i * 1.7))], 0.0135, "Fer", cotes=(7, 5, 4, 3)[d], c=(0.35 + 0.1 * (i % 3), 0.3, 0.2, 0))
    return vecu(m, 1)


def _chaine_au_sol(m, q, d, r, e=1.0):
    """Une chaîne posée par terre le long de `q` : un maillon à plat, le suivant appuyé dessus, sur la tranche, chacun pris dans ses voisins."""
    from .kit_chaine import FER, LIEN, PAS
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    ou = lambda t: np.array([np.interp(t, s, q[:, k]) for k in range(3)])
    demi = LIEN * 0.58 / 2 * e
    for i in range(int(s[-1] / (PAS * e))):
        a, b = ou(i * PAS * e), ou((i + 1) * PAS * e)
        cap = np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0]))
        c = (a + b) / 2
        incl = 38 if i % 2 else -38                         # ni à plat ni debout : ils se couchent l'un contre l'autre
        z = FER * e + (demi - FER * e) * np.sin(np.radians(38))
        g = pose(c[0], c[1], c[2] + z, cap) @ pose(0, 0, 0, 0, incl) @ pose(0, 0, 0, 0, 0, 90)
        un = Maille().joint(maillon(LIEN * e, FER * e, d, etai=False, large=0.58, ton=r.uniform(0.3, 0.6)), g)
        m.joint(un)
    return m


# ---- le lit du treizième ------------------------------------------------------------------------------------------------------------------------
LIT_L, LIT_W, LIT_Z = 1.96, 0.74, 0.40


def lit_de_veille(d=0):
    """Un lit fait au carré pour quelqu'un qui n'est jamais venu : la couverture rouge du chef, un casque neuf sur l'oreiller, des bottes neuves dessous."""
    m, r = Maille(), alea("lit")
    l, w, z = LIT_L, LIT_W, LIT_Z
    y0 = MUR_Y - 0.06 - w / 2
    b = Maille()
    for sx in (-1, 1):
        for sy in (-1, 1):                                  # quatre os courts pour pieds, les deux de tête plus hauts
            h = 0.86 if sx < 0 else 0.50
            q = courbe([(sx * (l / 2 - 0.04) + sx * 0.030, sy * (w / 2 - 0.035), 0.0), (sx * (l / 2 - 0.045), sy * (w / 2 - 0.04), 0.20), (sx * (l / 2 - 0.035), sy * (w / 2 - 0.036), h)], (16, 8, 5, 3)[d])
            f = np.linspace(0, 1, len(q))
            balayage(b, q, np.interp(f, [0, 0.10, 0.5, 0.9, 1], [0.040, 0.030, 0.026, 0.030, 0.037]), "Os", cotes=(12, 8, 5, 4)[d], c=(0.55, 0.15, 0.45, 0))
    for s in (-1, 1):
        _planche(b, (-l / 2 + 0.03, s * (w / 2 - 0.022), z - 0.05), (l / 2 - 0.03, s * (w / 2 - 0.022), z - 0.05), 0.10, 0.034, r, d, r.uniform(0.35, 0.55))
        _planche(b, (s * (l / 2 - 0.040), -w / 2 + 0.05, z - 0.05), (s * (l / 2 - 0.040), w / 2 - 0.05, z - 0.05), 0.09, 0.030, r, d, 0.40)
    for h in (0.60, 0.74):                                  # la tête de lit
        _planche(b, (-l / 2 + 0.036, -w / 2 + 0.02, h), (-l / 2 + 0.036, w / 2 - 0.02, h), 0.115, 0.026, r, d, r.uniform(0.35, 0.6))
    if d == 0:                                              # le fond en corde, lacé autour des longerons
        for x in np.linspace(-l / 2 + 0.13, l / 2 - 0.13, 9):
            corde(b, [(x, -w / 2 + 0.004, z - 0.045), (x, -w / 2 + 0.035, z + 0.006), (x, 0, z - 0.012), (x, w / 2 - 0.035, z + 0.006), (x, w / 2 - 0.004, z - 0.045)], 0.008, 1, graine=int(x * 97) % 50)
    galette(b, l - 0.10, w - 0.045, 0.115, pose(0.0, 0, z - 0.004), "Toile", d, (44, 18, 8, 5), 0.66, 0.010, 1, angle=14)
    if d == 0:                                              # les capitons du matelas, et le passepoil
        a = np.linspace(0, 2 * np.pi, 90, endpoint=False)
        cc = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.16
        ss = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.16
        ourlet(b, np.column_stack([(l - 0.102) / 2 * cc, (w - 0.047) / 2 * ss, np.full(90, z + 0.0535)]), 0.0042, "Toile", 1, ferme=True, c=(0.9, 0.1, 0.3, 0))
    zm = z + 0.108
    for k in range((4, 4, 2, 1)[d]):                        # la couverture de laine rouge, pliée en quatre, les bords au cordeau
        e = (0.026, 0.026, 0.052, 0.104)[d]
        galette(b, 0.50 - 0.003 * k, 0.56 - 0.004 * k, e, pose(0.62 + 0.002 * k, 0.0, zm + k * e * 0.985, 0.6 * (k % 2)), "Garance", d, (26, 12, 6, 4), 0.58 - 0.05 * (k % 2), 0.002, 11 + k, angle=18)
    if d < 2:                                               # la patte à son nom : on n'a jamais su lequel y broder
        boite(b, (0.10, 0.045, 0.004), "Chanvre", o=(0.62, -0.18, zm + 0.1045), biseau=0.001, d=d, ton=0.85)
    galette(b, 0.34, 0.54, 0.105, pose(-0.72, 0, zm - 0.008, 0, 0, 3), "Toile", d, (26, 12, 6, 4), 0.86, 0.007, 3, angle=5)
    b.joint(casque_garde(0, d), pose(-0.73, 0.0, zm + 0.070, 8, 3))
    m.joint(b, pose(0, y0, 0))
    for s in (-1, 1):                                       # les bottes, talons joints, au cordeau sous le bord
        m.joint(botte(s, True, d), pose(0.30 + s * 0.068, MUR_Y - 0.06 - w - 0.02, 0, 0))
    # au-dessus : une tablette, une timbale retournée, une chandelle jamais allumée
    _planche(m, (-0.52, MUR_H - 0.085, 1.36), (0.18, MUR_H - 0.085, 1.36), 0.030, 0.17, r, d, 0.5)
    for x in (-0.42, 0.08):
        q = courbe([(x, MUR_H + 0.11, 1.10), (x, MUR_H - 0.05, 1.17), (x, MUR_H - 0.13, 1.30), (x, MUR_H - 0.155, 1.346)], (12, 7, 4, 3)[d])
        balayage(m, q, np.linspace(0.021, 0.014, len(q)), "Os", cotes=(10, 7, 5, 4)[d], c=(0.5, 0.2, 0.3, 0))
    if d < 3:
        timbale(m, pose(-0.36, MUR_H - 0.085, 1.375), d, retournee=True)
        chandelle(m, pose(0.02, MUR_H - 0.090, 1.375), d, neuve=True)
    ardoise_veilles(m, pose(0.58, MUR_H - 0.016, 1.52, 0, 0, -2.5), d)
    return vecu(m, 2)


def timbale(m, place, d=0, retournee=False, cuivre=False):
    """Une timbale de fer-blanc, 8 cm."""
    un = Maille()
    tournage(un, [(0.0, 0.002), (0.030, 0.002), (0.033, 0.006), (0.036, 0.045), (0.040, 0.078), (0.0418, 0.081), (0.0400, 0.083), (0.0375, 0.078), (0.0335, 0.045), (0.030, 0.008), (0.0, 0.008)], "Cuivre" if cuivre else "Fer", cotes=(22, 14, 8, 6)[d], c=(0.75, 0.15, 0.6, 0))
    a = np.radians(np.linspace(-80, 80, (12, 7, 4, 3)[d]))
    balayage(un, np.column_stack([0.036 + 0.026 * np.cos(a), 0 * a, 0.042 + 0.024 * np.sin(a)]), np.tile((0.0018, 0.006), (len(a), 1)), "Cuivre" if cuivre else "Fer", cotes=(6, 4, 4, 3)[d], haut=(1, 0, 0), c=(0.7, 0.2, 0.6, 0))
    return m.joint(un, place @ (pose(0, 0, 0.084, 40, 180) if retournee else pose(0, 0, 0, 30)))


def timbale_pendue(m, o, d=0, graine=0):
    """Une timbale pendue par son anse à un crochet planté en `o`, devant un montant qui regarde -Y. L'anse porte sur le fer, et le ventre ne touche pas le montant."""
    o, r = np.asarray(o, float), 0.0037
    balayage(m, [o + (0, 0.022, 0), o + (0, -0.018, 0.0), o + (0, -0.052, 0.0), o + (0, -0.0605, 0.0050), o + (0, -0.0625, 0.0170)], [1.15 * r, 1.1 * r, r, 0.95 * r, 0.7 * r], "Fer", cotes=(8, 5, 4, 3)[d], c=(0.5, 0.3, 0.6, 0))
    clou(m, o, (0, -1, 0), 0.0095, d)                       # la collerette du crochet, martelée contre l'os
    G = np.eye(4)
    G[:3, 0], G[:3, 1], G[:3, 2] = (0, 0, 1), (0, -1, 0), (1, 0, 0)      # couchée sur le côté, l'anse en haut
    G[:3, 3] = o + (-0.042, -0.0465, r - 0.0602)            # 0,0602 : le dessous de l'anse, compté depuis l'axe de la timbale
    return timbale(m, G @ pose(lacet=-30), d)


def chandelle(m, place, d=0, neuve=False):
    """Un bout de chandelle dans sa soucoupe de coquille."""
    un, r = Maille(), alea("chandelle", neuve)
    tournage(un, [(0.0, 0.0), (0.030, 0.0), (0.052, 0.012), (0.058, 0.020), (0.055, 0.021), (0.030, 0.006), (0.0, 0.005)], "Ecaille", cotes=(20, 12, 8, 6)[d], section=lambda a: 1 + 0.04 * np.cos(9 * a), c=(0.7, 0.2, 0.4, 0))
    h = 0.115 if neuve else 0.050
    tournage(un, [(0.0165, 0.004), (0.016, 0.02), (0.0155, h - 0.004), (0.012, h), (0.004, h - (0.001 if neuve else 0.006)), (0.0, h - (0.001 if neuve else 0.007))], "Os", cotes=(14, 9, 6, 5)[d], c=(0.95, 0.0, 0.1, 0))
    balayage(un, [(0, 0, h - 0.008), (0.001, 0, h + 0.006), (0.004, 0, h + 0.013)], 0.0013, "Chanvre" if neuve else "Fer", cotes=4, c=(0.7 if neuve else 0.0, 0.1, 0, 0))
    return m.joint(un, place)


def ardoise_veilles(m, place, d=0):
    """La petite ardoise du lit : on y a compté les nuits par paquets de treize. Les dernières sont d'une seule main."""
    un, r = Maille(), alea("veilles")
    l, h = 0.46, 0.36
    boite(un, (l, 0.014, h), "Ardoise", o=(0, 0.002, 0), biseau=0.002, d=d, ton=0.25)
    for s in (-1, 1):
        _planche(un, (-l / 2 - 0.018, 0.0, s * (h / 2)), (l / 2 + 0.018, 0.0, s * (h / 2)), 0.030, 0.024, r, d, 0.5)
        boite(un, (0.030, 0.022, h - 0.02), "Bois", o=(s * l / 2, 0.0, 0), biseau=0.004, tuile=FIN, d=d, r=r, fil=2, ton=0.45)
    if d < 2:
        face = plan((0, -0.0052, 0))
        traits = []
        for j in range(4):
            x = -0.195
            z = 0.118 - j * 0.073
            for i in range((3, 3, 3, 2)[j]):
                for t in range(13 if (j, i) != (3, 1) else 7):
                    x += 0.0068
                    traits.append([(x + r.normal(0, 0.0008), z - 0.022 + r.normal(0, 0.002)), (x + r.normal(0.002, 0.0015), z + 0.022 + r.normal(0, 0.002))])
                if (j, i) != (3, 1):
                    traits.append([(x - 0.088, z - 0.014 + r.normal(0, 0.003)), (x + 0.004, z + 0.013 + r.normal(0, 0.003))])
                x += 0.030
        for t in traits:
            a, b = np.array(t[0]), np.array(t[1])
            n = np.array([b[1] - a[1], a[0] - b[0]])
            n = n / np.linalg.norm(n) * 0.0012
            q = np.column_stack([[a - n, a + n, b + n * 0.7, b - n * 0.7], np.full(4, 0.0006)])
            p = face(q)
            un.ajoute(p, accorde(p, [(0, 1, 2), (0, 2, 3)], np.tile((0, -1.0, 0), (4, 1))), q[:, :2], "Os", n=np.tile((0, -1.0, 0), (4, 1)), c=np.tile((0.85, 0, 0, 0), (4, 1)))
        corde(un, [(-0.10, 0.0, h / 2), (-0.012, 0.004, h / 2 + 0.075), (0.012, 0.004, h / 2 + 0.075), (0.10, 0.0, h / 2)], 0.0035, d, graine=3)
        clou(un, (0, 0.004, h / 2 + 0.070), (0, -1, 0), 0.008, d)
        balayage(un, [(0, 0.002, h / 2 + 0.070), (0, 0.150, h / 2 + 0.066)], 0.0042, "Fer", cotes=(7, 4)[d], c=(0.4, 0.3, 0.4, 0))      # la tige, chassée dans un joint
    return m.joint(un, place)


# ---- le râtelier --------------------------------------------------------------------------------------------------------------------------------
def gaffe(m, place, d=0, graine=0, casse=False):
    """La gaffe de garde : une hampe de 2,20 m, une pointe, un croc pour tirer à soi, une garde en coquille. Le pied à l'origine, la pointe vers +Z."""
    un, r = Maille(), alea("gaffe", graine)
    h = 1.86 if not casse else 1.18
    k = (18, 9, 5, 3)[d]
    z = np.linspace(0, h, k)
    f = r.uniform(0, 6, 2)
    balayage(un, np.column_stack([0.004 * np.sin(z * 2 + f[0]), 0.004 * np.sin(z * 1.7 + f[1]), z]), np.interp(z, [0, 0.1, 0.9, h], [0.0185, 0.0175, 0.0165, 0.0165]), "Bois", cotes=(10, 7, 5, 4)[d], tuile=FIN, c=(r.uniform(0.3, 0.6), 0.1, 0.5, 0))
    tournage(un, [(0.0, -0.004), (0.014, 0.0), (0.0225, 0.025), (0.0215, 0.075), (0.018, 0.082)], "Cuivre", cotes=(12, 8, 6, 4)[d], c=(0.5, 0.2, 0.6, 0))
    if d < 2:                                               # la prise, cordée là où la main a servi
        b = np.linspace(0, 1, 90 if d == 0 else 40)
        t = (13, 8)[d]
        balayage(un, np.column_stack([0.0195 * np.cos(b * t * 2 * np.pi), 0.0195 * np.sin(b * t * 2 * np.pi), 0.88 + 0.16 * b]), 0.0062 if d == 0 else 0.009, "Chanvre", cotes=(5, 4)[d], c=(0.35, 0.3, 0.4, 0))
    if casse:                                               # cassée net : des échardes
        for i in range((5, 3, 2, 1)[d]):
            a = i * 1.3
            balayage(un, [(0.009 * np.cos(a), 0.009 * np.sin(a), h - 0.02), (0.012 * np.cos(a), 0.012 * np.sin(a), h + 0.05 + 0.045 * r.random())], np.array([0.0075, 0.0012]), "Bois", cotes=4, c=(0.85, 0.05, 0.3, 0))
        return m.joint(un, place)
    tournage(un, [(0.0175, h - 0.10), (0.0225, h - 0.095), (0.0230, h - 0.01), (0.060, h - 0.004), (0.066, h + 0.006), (0.058, h + 0.014), (0.022, h + 0.032), (0.017, h + 0.05)], "Cuivre", cotes=(20, 12, 8, 5)[d], section=(lambda a: 1 + 0.05 * np.cos(11 * a)) if d == 0 else None, c=(0.55, 0.15, 0.6, 0))
    b = np.linspace(0, 1, (12, 7, 4, 3)[d])                 # la pointe : une feuille de fer à quatre pans
    balayage(un, np.column_stack([0 * b, 0 * b, h + 0.03 + 0.34 * b]), np.column_stack([np.interp(b, [0, 0.25, 0.45, 1], [0.012, 0.013, 0.024, 0.0012]), np.interp(b, [0, 0.25, 0.45, 1], [0.012, 0.011, 0.0075, 0.0010])]), "Fer", cotes=4, haut=(1, 0, 0), c=(0.45, 0.1, 0.8, 0))
    a = np.linspace(0, 1, (16, 9, 5, 4)[d])                 # le croc
    q = courbe([(0.0, 0, h + 0.055), (0.050, 0, h + 0.085), (0.120, 0, h + 0.070), (0.150, 0, h + 0.010), (0.128, 0, h - 0.050), (0.098, 0, h - 0.060)], len(a))
    balayage(un, q, np.column_stack([np.interp(a, [0, 0.5, 1], [0.0135, 0.0115, 0.002]), np.interp(a, [0, 0.5, 1], [0.0105, 0.0070, 0.002])]), "Fer", cotes=(8, 6, 4, 3)[d], haut=(0, 1, 0), c=(0.45, 0.15, 0.75, 0))
    return m.joint(un, place)


def ratelier(d=0):
    """Sept places pour sept gaffes. Quatre sont là, une est cassée ; deux sont parties un soir et le bois a pâli où elles reposaient."""
    m, r = Maille(), alea("ratelier")
    for z, y in ((0.50, 0.26), (1.52, 0.20)):
        _planche(m, (-1.02, MUR_Y - y + 0.03, z), (1.02, MUR_Y - y + 0.03, z), 0.10, 0.055, r, d, 0.42)
    for s in (-1, 1):                                       # deux montants d'os scellés au mur
        q = courbe([(s * 0.93, MUR_Y - 0.17, 0.0), (s * 0.95, MUR_Y - 0.135, 0.55), (s * 0.94, MUR_Y - 0.105, 1.20), (s * 0.90, MUR_Y - 0.085, 1.78)], (22, 11, 6, 4)[d])
        f = np.linspace(0, 1, len(q))
        balayage(m, q, np.column_stack([np.interp(f, [0, 0.08, 0.5, 0.92, 1], [0.062, 0.048, 0.040, 0.044, 0.052])] * 2) * (1, 0.85), "Os", cotes=(14, 9, 6, 4)[d], haut=(0, 1, 0), c=(0.55, 0.15, 0.4, 0))
        if d < 3:
            for z, y in ((0.50, 0.26), (1.52, 0.20)):
                boulon(m, (s * 0.94, MUR_Y - y - 0.004, z), (s * 0.94, MUR_Y - y + 0.10, z), 0.011, max(d, 1))
    _planche(m, (-1.00, MUR_Y - 0.30, 0.035), (1.00, MUR_Y - 0.30, 0.035), 0.07, 0.18, r, d, 0.35)
    for i in range(7):
        x = (i - 3) * 0.265
        for z, y in ((0.50, 0.26), (1.52, 0.20)):           # chaque place a deux chevilles de cuivre
            if d < 3:
                for s in (-1, 1):
                    balayage(m, [(x + s * 0.034, MUR_Y - y, z), (x + s * 0.036, MUR_Y - y - 0.075, z + 0.010)], 0.0080, "Cuivre", cotes=(7, 5, 4)[d], c=(0.5, 0.15, 0.75, 0))
        if i in (2, 5):                                     # les deux qui manquent
            continue
        casse = i == 4
        bas, haut = np.array([x, MUR_Y - 0.305, 0.076]), np.array([x, MUR_Y - 0.226, 1.52])
        u = _unite((haut - bas)[None])[0]
        g = np.eye(4)
        cap = np.radians(r.uniform(-30, 30) + (180 if i in (0, 3) else 0))
        v = _unite(np.cross(u, (-np.sin(cap), np.cos(cap), 0.0))[None])[0]
        g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = v, np.cross(u, v), u, bas
        gaffe(m, g, d, i, casse)
    return vecu(m, 3)


# ---- derrière la porte qu'il défend ------------------------------------------------------------------------------------------------------------
def bol(m, place, d=0, plein=False):
    """Un bol de terre vernissée, ébréché."""
    un = Maille()
    tournage(un, [(0.0, 0.0), (0.036, 0.0), (0.038, 0.010), (0.046, 0.014), (0.076, 0.045), (0.086, 0.068), (0.0885, 0.071), (0.084, 0.0715), (0.071, 0.046), (0.040, 0.020), (0.0, 0.016)], "Ecaille", cotes=(28, 16, 10, 7)[d], c=(0.72, 0.12, 0.4, 0))
    if plein:
        tournage(un, [(0.066, 0.041), (0.0, 0.044)], "Strate", cotes=(20, 12, 8, 6)[d], c=(0.35, 0.3, 0, 0))
    return m.joint(un, place)


def table_seule(d=0):
    """Un couvert, un seul, mis chaque soir en face de la porte. Origine au sol, au milieu ; on s'assoit du côté -Y."""
    from .kit_etendards import tabouret
    m, r = Maille(), alea("table_seule")
    for i in range(3):
        _planche(m, (-0.50 + r.uniform(-0.02, 0.01), -0.205 + i * 0.205, 0.735), (0.50 + r.uniform(-0.01, 0.02), -0.205 + i * 0.205, 0.735), 0.036, 0.200, r, d, r.uniform(0.35, 0.62))
    for x in (-0.36, 0.36):
        _planche(m, (x, -0.28, 0.690), (x, 0.28, 0.690), 0.055, 0.060, r, d, 0.4)
        for s in (-1, 1):
            q = courbe([(x * 1.16, s * 0.285, 0.0), (x * 1.04, s * 0.255, 0.36), (x, s * 0.235, 0.668)], (14, 8, 5, 3)[d])
            balayage(m, q, np.interp(np.linspace(0, 1, len(q)), [0, 0.12, 0.5, 1], [0.033, 0.024, 0.022, 0.032]), "Os", cotes=(11, 8, 5, 4)[d], c=(0.55, 0.15, 0.4, 0))
    z = 0.7535
    bol(m, pose(0.0, -0.13, z, 20), d, plein=True)
    timbale(m, pose(0.19, 0.02, z, 120), d, cuivre=True)
    chandelle(m, pose(-0.26, 0.10, z), d)
    if d < 2:
        galette(m, 0.15, 0.10, 0.012, pose(-0.17, -0.15, z - 0.001, 6), "Toile", d, (14, 8, 5, 4), 0.8, 0.0, 5, angle=10)
        q = courbe([(0.125, -0.24, z + 0.004), (0.128, -0.14, z + 0.004), (0.130, -0.075, z + 0.009), (0.131, -0.050, z + 0.007)], (14, 8)[d])
        balayage(m, q, np.column_stack([np.interp(np.linspace(0, 1, len(q)), [0, 0.6, 0.85, 1], [0.0025, 0.0022, 0.0035, 0.002]), np.interp(np.linspace(0, 1, len(q)), [0, 0.6, 0.74, 0.9, 1], [0.0055, 0.0035, 0.016, 0.015, 0.003])]), "Cuivre", cotes=6, haut=(0, 0, 1), c=(0.6, 0.1, 0.7, 0))
    t = Maille()
    tabouret(t, d)
    m.joint(t, pose(0.06, -0.62, 0, 11))
    return vecu(m, 4)


# ---- au pied des murs ------------------------------------------------------------------------------------------------------------------------------
def pied_de_mur(v=0, d=0):
    """Ce que le balai n'a jamais pris, dans les cinquante derniers centimètres avant le mur. 0 : pierres et casque. 1 : cordage et coquilles. 2 : gamelles et os. 3 : maillons cassés."""
    from .kit_vie import mousse_touffe
    m, r = Maille(), alea("pied_de_mur", v)
    m.joint(gravats(20 + v, d, 0.50, (9, 5, 6, 7)[v]), pose(r.uniform(-0.45, 0.45), -0.36, 0, e=(1.5, 0.42, 0.75)))
    if d < 3:
        m.joint(mousse_touffe(v % 3, d), pose(r.uniform(-0.8, 0.8), -0.20, -0.01, r.uniform(0, 360), e=(0.8, 0.45, 0.8)))
    if v == 0:
        m.joint(casque_garde(2, d), pose(0.62, -0.50, 0.018, 200, 16, 6))
    elif v == 1:
        a = np.linspace(0, 6.2 * np.pi, (120, 60, 24, 14)[d])
        e = 0.155 + 0.010 * np.sin(a * 0.31) + 0.0032 * a
        q = np.column_stack([-0.55 + e * np.cos(a), -0.52 + e * 0.9 * np.sin(a), 0.020 + 0.0062 * a + 0.006 * np.sin(a * 2.3)])
        corde(m, q, 0.0185, d, graine=8)
    elif v == 2:
        bol(m, pose(-0.50, -0.55, 0.030, 0, 24, 9), d)
        timbale(m, pose(-0.26, -0.62, 0.036, 60, 90), d)
        for i in range((4, 3, 1, 0)[d]):
            x, y = 0.15 + 0.16 * i, -0.50 - 0.05 * (i % 2)
            cp = r.uniform(0, np.pi)
            u = np.array([np.cos(cp), np.sin(cp), 0]) * 0.075
            balayage(m, courbe([(x, y, 0.011) - u, (x, y, 0.016), (x, y, 0.011) + u], 7), np.array([0.013, 0.009, 0.007, 0.0065, 0.007, 0.009, 0.013]), "Os", cotes=(8, 6, 5)[d], c=(0.75, 0.15, 0.3, 0))
    else:
        from .kit_chaine import FER
        m.joint(_maillon_ouvert(d), pose(-0.38, -0.56, FER, 34))
        m.joint(maillon(0.56, FER, d, large=0.58, ton=0.3), pose(0.46, -0.58, FER, -22) @ pose(0, 0, 0, 0, 0, 90) @ pose(0, 0, 0, 90))
    return m
