"""Collisions simples : pour chaque module, quelques volumes convexes.

Les mêmes volumes servent trois fois : la preuve du parcours marche dessus, l'export les écrit en UCX, Unreal les reçoit.
Il n'y a donc pas deux vérités. Repères et cotes sont ceux des modules (mètres, sol à z = 0, intérieur vers -Y).

Ce qui ne retient personne n'a pas de volume : toiles, lampes, clefs, nervures, dômes d'arène.
"""
from __future__ import annotations

import numpy as np

from . import kit as K, kit_arene as A, kit_chaine as H, kit_equipe as E, kit_etendards as Q, kit_garnison as W, kit_portes as P, kit_recit as R, kit_seuil as Z, kit_traces as X, kit_vie as V
from .enveloppe import Roche
from .formes import pose

R2 = K.RIVE


# ---- briques ------------------------------------------------------------------------------------------------------------
def pave(x0, x1, y0, y1, z0, z1):
    return np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)


def prisme(poly, z0, z1):
    """Colonne verticale sur un polygone du plan XY."""
    p = np.asarray(poly, float)
    return np.concatenate([np.column_stack([p, np.full(len(p), z)]) for z in (z0, z1)])


def tranche_y(poly, y0, y1):
    """Polygone du plan XZ, épais de y0 à y1."""
    p = np.asarray(poly, float)
    return np.concatenate([np.column_stack([p[:, 0], np.full(len(p), y), p[:, 1]]) for y in (y0, y1)])


def fut(rayon, z0, z1, x=0.0, y=0.0, n=8):
    a = (np.arange(n) + 0.5) * 2 * np.pi / n
    return prisme(np.column_stack([x + rayon * np.cos(a), y + rayon * np.sin(a)]), z0, z1)


# ---- le jeu de construction ------------------------------------------------------------------------------------------------
def sol(v=0):
    return [pave(-R2, R2, -R2, R2, -0.5, 0.0)]


def volee(k, h=0.17, v=0):
    """Une rampe qui passe par le milieu des marches : la capsule monte sans à-coups, les pieds se posent sur les marches."""
    if k == 0:
        return sol()
    g, t = K.CASE / k, k * h
    return [np.array([(x, y, z) for x in (-R2, R2) for y, z in ((-R2, -0.5), (-R2, h / 2), (R2 - g / 2, t), (R2, t), (R2, -0.5))])]


def tournant(k, h=0.17, v=0, droite=True):
    if k == 0:
        return sol()
    s = 1 if droite else -1
    return [prisme(p * (s, 1), -0.5, (i + 1) * h) for i, p in enumerate(K.secteurs(k))]


def mur(genre, v=0):
    zs, a = K.GABARIT[genre]
    haut = zs + a + 0.25 + (K.MONTEE_MAX if genre == K.RAMPE else 0)
    base = {K.PIECE: 2.30, K.COULOIR: 2.10, K.RAMPE: 2.10}[genre]
    return [pave(-R2, R2, -0.07, 0.5, -0.6, base), pave(-R2, R2, 0.12, 0.5, base, haut), pave(-R2, R2, -0.16, 0.1, -0.6, 0.45)]      # le corps, le haut en retrait, la plinthe de grosses pierres


def mur_craie():
    return mur(K.PIECE) + [pave(-1.80, 1.80, -0.18, 0.1, 0.42, 2.90)]


def cote(genre, v=0):
    return [fut(0.34, -0.5, K.GABARIT[genre][0] + 0.18, y=-0.06)]


def _coins(zs, a):
    """Retombées d'une voûte, pour la caméra et les projectiles : un volume par coin, caché derrière les nervures."""
    r = []
    t = 0.5
    zt = zs + a * (1 - t ** K.GALBE)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = [(R2, R2, zs + 0.10), (R2, R2 * t, zt), (R2 * t, R2, zt), (R2, R2, zs + a), (R2, R2 * t, zs + a), (R2 * t, R2, zs + a)]
            r.append(np.array([(sx * x, sy * y, z) for x, y, z in b]))
    return r


def voute(genre, v=0):
    zs, a = K.GABARIT[genre]
    return [pave(-R2, R2, -R2, R2, zs + a, zs + a + 0.35)] + _coins(zs, a)


def voute_percee():
    zs, a = K.GABARIT[K.PIECE]
    f = R.FUT
    return [pave(-R2, R2, s * f if s > 0 else -R2, R2 if s > 0 else -f, zs + a, zs + a + 0.35) for s in (-1, 1)] + \
           [pave(s * f if s > 0 else -R2, R2 if s > 0 else -f, -f, f, zs + a, zs + a + 0.35) for s in (-1, 1)] + _coins(zs, a)


def arc_couloir(v=0):
    return [fut(0.29, -0.5, K.GABARIT[K.COULOIR][0], x=g * 1.90) for g in (-1, 1)]


def pilier(long=False, v=0):
    return [fut(0.40, -0.6, K.GABARIT[K.COULOIR][0] + (K.MONTEE_MAX if long else 0) + 0.3)]


def tympan(v=0):
    zs, a = K.GABARIT[K.COULOIR]
    t = 0.5
    r = [pave(-R2, R2, -0.05, 0.12, zs + a, zs + a + K.MONTEE_MAX)]
    for g in (-1, 1):
        r.append(tranche_y([(g * R2, zs + 0.1), (g * R2 * t, zs + a * (1 - t ** K.GALBE)), (g * R2 * t, zs + a), (g * R2, zs + a)], -0.05, 0.12))
    return r


def rebord(chute=2.5, v=0):
    return [pave(-R2, R2, -0.30, 0.05, -chute - 0.3, -0.02)] + [fut(0.08, -0.05, 1.02, x=g * 1.69, y=-0.11, n=6) for g in (-1, 1)]


def gravats(v=0, rayon=0.9, n=14):
    return [fut(rayon * 0.75, -0.1, 0.24)]


# ---- passages -------------------------------------------------------------------------------------------------------------------
def _arc(x):
    return float(P.hauteur_porte(x))


def chambranle(v=0, secret=False):
    d, cle = P.DEMI, P.NAISSANCE + P.FLECHE
    haut = sum(K.GABARIT[K.PIECE]) + 0.25
    y0, y1 = (-0.02 if secret else -P.AVANT), P.EPAIS
    r = [pave(-R2, R2, y0, y1, cle, haut)]
    for g in (-1, 1):
        r.append(pave(*sorted((g * d, g * R2)), y0, y1, -0.5, cle))
        r.append(tranche_y([(g * d, P.NAISSANCE), (g * d, cle), (g * 1.2, cle), (g * 1.2, _arc(1.2))], y0, y1))
        r.append(tranche_y([(g * 1.2, _arc(1.2)), (g * 1.2, cle), (g * 0.6, cle), (g * 0.6, _arc(0.6))], y0, y1))
        if not secret:                                       # les défenses et leurs sabots
            r.append(pave(*sorted((g * 1.60, g * R2)), -0.34, 0.0, -0.5, 3.2))
    return r


def _vantail(x0, x1, e, decal=0.0):
    x = np.linspace(x0, x1, 7)
    h = np.array([_arc(min(abs(u + decal), P.DEMI - 0.02)) for u in x]) - 0.02
    return tranche_y(np.concatenate([[(x0, 0.0), (x1, 0.0)], np.column_stack([x, h])[::-1]]), -e, e)


def battant(gauche=True):
    g = 1 if gauche else -1
    m = _vantail(0.02, P.DEMI - 0.012, 0.06, -P.DEMI)
    m[:, 0] *= g
    return [m]


def herse():
    return [_vantail(-P.DEMI + 0.02, P.DEMI - 0.02, 0.06)]


def rideau():
    return [_vantail(-P.DEMI + 0.02, P.DEMI - 0.02, 0.10) * (1, 2.0, 1) + (0, -0.10, 0)]      # les chaînes et le sceau avancent de 30 cm vers la salle


def plaque_secrete():
    return [_vantail(-P.DEMI + 0.02, P.DEMI - 0.02, 0.12)]


# ---- arènes ----------------------------------------------------------------------------------------------------------------------------
def sol_arene(cases, v=0, portees=(), matiere=None):
    a = np.radians(np.linspace(0, A.SECTEUR, 4))
    rm = (A.rayon_mur(cases) + 0.12) / np.cos(np.radians(A.SECTEUR / 6))
    return [prisme(np.concatenate([[(0.0, 0.0)], np.column_stack([rm * np.cos(a), rm * np.sin(a)])]), -0.5, 0.0)]


def mur_perce(cases, boss=True, v=0, tirage=0, x=0.0):
    return mur_arene(cases, boss, v)


def mur_blanchi(cases=9):
    return mur_arene(cases, True, 0)


def banniere_pliee():
    return [pave(-0.24, 0.24, -0.19, 0.19, 0.0, 0.62)]


def ecubier():
    return [pave(-0.66, 0.66, -0.30, 0.05, -0.05, 0.96)]


def chaumard():
    return [pave(-0.80, 0.80, -0.22, 0.64, -0.25, 1.06)]


def mur_arene(cases, boss=False, v=0, tirage=0):
    zn, l = A.gabarit(cases, boss)[0], A.TRAVEE / 2
    base = (3.4 if boss else 2.9) + (0.5, 0.9, -1.4, 0.3)[v] + (0.3 if v == 2 else -0.3)
    r = [pave(-l, l, -0.08, 0.5, -0.6, base), pave(-l, l, 0.10, 0.5, base, zn + 0.3), pave(-l, l, -0.19, 0.1, -0.6, 0.52)]
    if v == 1:                                              # l'appui de la niche
        r.append(pave(-0.76, 0.76, -0.23, 0.1, 0.84, 1.00))
    if v == 3:                                              # les rouleaux de corde, pendus en rang
        r.append(pave(-1.22, 1.29, -0.19, 0.1, 1.63, 2.31))
    if v == 2:
        r.append(pave(-0.95, 1.35, -0.28, 0.1, -0.1, 0.38))
    return r


def cote_arene(cases, boss=False, v=0):
    g, large = A._gabarit_cote(boss)
    if not boss:
        return [fut(g * 1.22, -0.6, A.gabarit(cases, boss)[0], y=0.08)]
    a = (np.arange(10) + 0.5) * 2 * np.pi / 10
    return [prisme(np.column_stack([large * 1.14 * np.cos(a), 0.08 + g * 1.20 * np.sin(a)]), -0.6, A.gabarit(cases, boss)[0])]


def embrasure(cases, boss=False, decalage=0):
    o, rm, dem = decalage * K.CASE, A.rayon_mur(cases), cases * K.CASE / 2
    y = lambda x: float(A.anneau_y(cases, o, x))
    zn = A.gabarit(cases, boss)[0]
    zs, a = K.GABARIT[K.COULOIR]
    creux = min(y(-R2), y(R2), y(0))
    r = [pave(-R2, R2, creux - 0.2, 0.0, -0.5, 0.0), pave(-R2, R2, creux - 0.02, 0.0, zs + a, zn + 0.3)]
    t = 0.5
    for g in (-1, 1):
        r.append(prisme([(g * R2, y(g * R2) - 0.06), (g * A.LARGE, y(g * A.LARGE) - 0.06), (g * A.LARGE, 0.05), (g * R2, 0.05)], -0.6, zn + 0.3))
        r.append(tranche_y([(g * R2, zs + 0.1), (g * R2 * t, zs + a * (1 - t ** K.GALBE)), (g * R2 * t, zs + a), (g * R2, zs + a)], creux - 0.02, 0.0))
        n = np.array([g * 2.24 + o, y(g * 2.24) + dem])      # la défense et son sabot, posés sur l'anneau
        q = np.array([g * 2.24, y(g * 2.24)]) - 0.16 * n / rm
        r.append(fut(0.27, -0.5, 3.4, *q))
    return r


def baie(cases, v=0, passage=None):
    l, zn = A.TRAVEE / 2, A.gabarit(cases, True)[0]
    os_ = [fut(0.15, 0.9, zn - 0.4, x=g * A.TRAVEE * 0.18, y=0.24, n=6) for g in (-1, 1)] if v == 0 else []
    return [pave(-l, l, -0.10, 0.55, -0.6, 0.95), pave(-l, l, 0.10, 0.5, zn - 0.45, zn + 0.3)] + os_


# ---- pièces du récit ------------------------------------------------------------------------------------------------------------------------
def puits_echelle():
    r = [pave(-0.34, 0.34, R.FUT - 0.40, R.FUT - 0.28, 0.0, 11.55)]
    a = np.arange(8) * np.pi / 4
    for t in a:
        c, s, e = np.cos(t), np.sin(t), (R.FUT + 0.05) * np.tan(np.pi / 8)
        q = [(R.FUT + 0.05, -e), (R.FUT + 0.35, -e), (R.FUT + 0.35, e), (R.FUT + 0.05, e)]
        r.append(prisme([(c * x - s * y, s * x + c * y) for x, y in q], K.GABARIT[K.PIECE][0] + 1.3, 11.7))
    return r


def table():
    r = [pave(-4.70, 4.70, -0.53, 0.53, 0.68, 0.87)]
    r += [pave(x - 0.09, x + 0.09, -0.47, 0.47, 0.0, 0.70) for x in np.linspace(-4.0, 4.0, 5)]
    r += [pave(-4.65, 4.65, *sorted((g * 0.86, g * 1.18)), 0.0, 0.49) for g in (-1, 1)]
    r.append(pave(4.50, 4.58, -0.31, 0.31, 0.86, 1.18))
    return r


def margelle(v=0):
    return [pave(-R2, R2, -0.34, 0.09, -0.15, 0.98)]


def paroi_puits(v=0, haut=False):
    return [] if haut else [pave(-R2, R2, -0.6, -0.08, -26.0, -0.15)]


def colonne(v=0):
    return [fut(0.38, -0.5, K.GABARIT[K.PIECE][0] + 0.3)]


def grande_chaine(n=15, v=0):
    return [fut(1.46, -11.0, 11.0)]


def foyer():
    return [fut(0.58, -0.02, 1.02)]


def socle():
    return [fut(0.60, 0.0, 0.29), fut(0.47, 0.28, 1.03)]


def levier_socle():
    return [pave(-0.42, 0.42, -0.32, 0.32, 0.0, 0.24), pave(-0.28, 0.28, -0.20, 0.20, 0.22, 0.78)]


def cabine():
    y0, y1, l = P.EPAIS - 0.75, P.EPAIS + 2.55, 1.40
    r = [pave(-l - 0.1, l + 0.1, y0, y1, -0.4, 0.0), pave(-l - 0.1, l + 0.1, y1 - 0.12, y1 + 0.2, 0.0, 3.7), pave(-l - 0.1, l + 0.1, P.EPAIS, y1 + 0.2, 3.6, 4.0)]
    return r + [pave(*sorted((g * (l - 0.06), g * (l + 0.35))), P.EPAIS, y1 + 0.2, 0.0, 3.7) for g in (-1, 1)]


def coffre():
    return [pave(-0.58, 0.58, -0.34, 0.34, 0.0, 0.58), tranche_x([(-0.33, 0.55), (0.33, 0.55), (0.24, 0.76), (-0.24, 0.76)], -0.56, 0.56)]


def tranche_x(poly, x0, x1):
    p = np.asarray(poly, float)
    return np.concatenate([np.column_stack([np.full(len(p), x), p]) for x in (x0, x1)])


def pieu_casque(v=0):
    return [pave(-0.17, 0.17, -0.40, 0.0, 0.0, 1.84)]


def tableau_releve():
    return [pave(-1.07, 1.07, -0.27, 0.0, 0.0, 2.35)]


def gong():
    a = (np.arange(8) + 0.5) * np.pi / 4
    return [tranche_y(np.column_stack([1.12 * np.cos(a), 1.12 * np.sin(a)]), -0.24, 0.0)]


def atre():
    return [pave(-1.36, 1.36, -1.06, 0.0, -0.02, 0.22), pave(-1.24, -0.80, -0.80, 0.0, 0.2, 1.62), pave(0.80, 1.24, -0.80, 0.0, 0.2, 1.62), pave(-0.82, 0.82, -0.72, 0.0, 0.2, 1.08),
            pave(-1.31, 1.31, -0.84, 0.0, 1.59, 2.10), pave(-1.48, 1.48, -1.09, -0.8, 1.60, 1.88), np.concatenate([np.array([(u, v, 2.05) for u in (-1.2, 1.2) for v in (-0.75, 0.0)]), np.array([(u, v, 4.05) for u in (-0.3, 0.3) for v in (-0.28, 0.0)])]),
            fut(0.15, -0.05, 1.0, x=-1.40, y=-0.84, n=6), fut(0.15, -0.05, 1.0, x=1.40, y=-0.84, n=6)]


# ---- la salle du gardien ----------------------------------------------------------------------------------------------------------------------
def tube(points, rayons, n=6):
    """Volumes convexes bout à bout le long d'un chemin : une côte, un bras d'ancre, un maillon. `rayons` : un nombre, (n,), ou (n, 2) : selon Y, puis en travers."""
    p = np.asarray(points, float)
    e = np.asarray(rayons, float)
    e = np.broadcast_to(e if e.ndim == 2 else e.reshape(-1, 1), (len(p), 2))
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    u = np.cross(t, (0.0, 1.0, 0.0) if np.abs(t[:, 1]).max() < 0.95 else (0.0, 0.0, 1.0))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(t, u)
    a = np.arange(n) * 2 * np.pi / n
    c = p[:, None] + np.cos(a)[None, :, None] * u[:, None] * e[:, None, 1:] + np.sin(a)[None, :, None] * v[:, None] * e[:, None, :1]
    return [np.concatenate([c[i], c[i + 1]]) for i in range(len(p) - 1)]


def ancre_murale():
    k, g = E.ANCRE_E, pose(E.ANCRE_X, E.ANCRE_Y, 0.35, roulis=-E.PENCHE)
    y = -0.46
    a = np.radians(np.linspace(-90 - 62, -90 + 62, 5))
    r = tube([(0, y, 1.1 * k), (0, y, 5.6 * k)], 0.34 * k) + tube(np.column_stack([2.05 * k * np.cos(a), 0 * a + y, 2.95 * k + 2.05 * k * np.sin(a)]), 0.36 * k)
    r.append(pave(-1.75 * k, 1.75 * k, y - 0.26 * k, y + 0.14 * k, 4.75 * k, 5.15 * k))
    return [q @ g[:3, :3].T + g[:3, 3] for q in r] + [pave(-0.60, -0.26, -1.01, 0.0, 0.50, 1.19), pave(0.62, 0.94, -1.01, 0.0, 0.58, 1.26)]      # et ses deux corbeaux d'os


def reglement():
    return [pave(-1.02, 1.02, -0.20, 0.0, 1.10, 2.18), pave(0.20, 0.84, -0.47, -0.12, 0.0, 0.23)]


def lit_de_veille():
    return [pave(-1.00, 1.00, -0.95, 0.0, 0.0, 0.62), pave(-1.02, -0.90, -0.95, 0.0, 0.0, 0.90), pave(0.16, 0.44, -1.17, -0.90, 0.0, 0.38), pave(-0.52, 0.18, -0.30, 0.0, 1.33, 1.50), fut(0.21, 0.55, 0.90, x=-0.72, y=-0.62)]      # le casque, sur l'oreiller


def atelier_chaine():
    return [fut(0.35, 0.0, 0.66, x=0.12, y=-0.60), fut(0.20, 0.0, 0.36, x=0.80, y=-0.67), pave(-1.05, -0.28, -1.03, -0.20, 0.0, 0.20), pave(0.86, 1.13, -0.48, 0.0, 0.0, 1.50), pave(-0.98, 0.62, -0.26, 0.0, 1.0, 1.66)]


def ratelier():
    return [pave(-1.05, 1.05, -0.56, 0.0, 0.0, 2.30)]


def pied_de_mur(v=0):
    return [pave(-0.95, 0.95, -0.76, 0.0, -0.1, 0.24)]


def table_seule():
    return [pave(-0.53, 0.53, -0.33, 0.33, 0.0, 0.77), pave(-0.23, 0.36, -0.87, -0.38, 0.0, 0.48)]


# ---- l'entrée ------------------------------------------------------------------------------------------------------------------------------------
def socle_seuil(phrases=(), secteurs=12):
    """Une rampe par secteur, au milieu des marches, et le plateau autour du puits. Le puits est fermé par un volume du jeu."""
    r = []
    e = 1 / np.cos(np.pi / secteurs)
    for i in range(secteurs):
        a = np.array([i, i + 1]) * 2 * np.pi / secteurs
        u = np.column_stack([np.cos(a), np.sin(a)])
        coin = lambda rr, z: np.column_stack([u * rr, np.full(2, z)])
        r.append(np.concatenate([coin(rr, z) for rr, z in ((Z.R_PUITS + 0.02, -0.6), (Z.R_HAUT * e, -0.6), (Z.R_HAUT * e, Z.HAUT), (Z.R_PUITS + 0.02, Z.HAUT))]))
        r.append(np.concatenate([coin(rr, z) for rr, z in ((Z.R_HAUT * e, -0.6), (5.03 * e, -0.6), (5.03 * e, 0.09), (Z.R_HAUT * e, Z.HAUT))]))
    return r


def cote_geante(s):
    """L'os est plus étroit qu'il n'est profond ; son pied de cuivre déborde."""
    q = np.array(Z.axe_cote(s))
    gros = np.array([(0.76, 0.60), (0.69, 0.57), (0.66, 0.55), (0.57, 0.48), (0.46, 0.38), (0.35, 0.29), (0.27, 0.22), (0.18, 0.15)])
    pied = Z._sur_la_cote(s, z=0.02)[0]
    return tube(q, gros) + [fut(0.70, -0.1, 0.34, pied[0], pied[1], n=10)]


def stele_seuil():
    bord = Z._bord_de_stele()[0][::120] * 1.02
    return [tranche_y(bord + (0, Z.STELE_Z), Z.STELE_Y - 0.10, Z.STELE_Y + 0.62)]


def pied_de_stele():
    return [pave(-l / 2, l / 2, Z.STELE_Y + y0, Z.STELE_Y + y1, z0, z1) for z0, z1, l, y0, y1, _ in Z.SOCLE_STELE]


def griffes():
    return [fut(0.26, 0.10, 2.12, s * 2.42, 4.16, n=6) for s in (-1, 1)]


def niche_seuil(phrase=""):
    return [pave(-0.60, 0.60, Z.STELE_Y + 0.58, Z.STELE_Y + 0.94, 0.86, 2.48)]


def puits_seuil(n=12):
    """La margelle, en douze morceaux, et les deux mains courantes de l'échelle."""
    a = np.linspace(0, 2 * np.pi, n + 1)
    e = 1 / np.cos(np.pi / n)
    bord = [prisme([(r * np.cos(t), r * np.sin(t)) for r in (1.54, 1.90 * e) for t in (u, v)], 0.60, 0.87) for u, v in zip(a, a[1:])]
    return bord + [pave(s * 0.36 - 0.05, s * 0.36 + 0.05, 1.93, 2.39, 0.70, 1.59) for s in (-1, 1)]


def vantail_seuil(cote=0):
    """Demi-lune d'un bord à l'autre de sa charnière."""
    t = np.linspace(-np.pi / 2, np.pi / 2, 7)
    return [prisme(np.column_stack([-Z.GONDS[1] + 1.67 * np.cos(t), 1.67 * np.sin(t)]), -0.06, 0.06)]


def gonds_seuil():
    return [pave(*sorted((s * 1.66, s * 1.86)), *sorted((g * 0.20, g * 0.50)), 0.72, 0.95) for s in (-1, 1) for g in (-1, 1)]


def retenues_seuil():
    """Deux chaînes tendues : on ne passe pas au travers."""
    p = np.concatenate([x[0] for x in Z.retenues(3).lots])
    return [p[np.sign(p[:, 0]) == s][::7] for s in (-1, 1)]


def veilleuse_seuil(rang=0):
    """Le pied et l'os, jusqu'où sa crosse sort de portée, et la corde tendue de la crosse à son taquet."""
    corde = np.array([(x, y, z) for x in (-0.03, 0.03) for y, z in ((-0.05, 0.95), (0.06, 0.95), (0.50, 2.45), (-0.05, 2.45))])
    return [fut(0.19, -0.35, 0.34, n=6), fut(0.135, 0.34, 2.40, y=-0.10, n=6), corde]


def lampe_seuil(*_):
    """La lampe pend à hauteur de tête : elle arrête, le jeu la fait balancer."""
    return [fut(0.17, -0.74, -0.06, n=6)]


def pieu_seuil(v=0):
    return [fut(0.09, -0.35, 1.20, n=6), fut(0.25, 1.16, 1.50)]


def pieu_nu_seuil():
    return [fut(0.10, -0.35, 1.50, n=6)]


def banc_seuil():
    return [pave(-1.46, 1.46, -0.17, 0.17, -0.1, 0.465), fut(0.30, -0.3, 0.50, -1.16, 0.0, n=6), fut(0.30, -0.3, 0.50, 1.18, 0.0, n=6)]


TABLE = {K.sol: sol, K.volee: volee, K.tournant: tournant, K.mur: mur, K.cote: cote, K.voute: voute, K.arc_couloir: arc_couloir, K.rebord: rebord, K.gravats: gravats,
         P.chambranle: chambranle, P.battant: battant, P.herse: herse, P.rideau: rideau, P.pilier: pilier, P.tympan: tympan,
         A.sol_arene: sol_arene, A.mur_arene: mur_arene, A.cote_arene: cote_arene, A.embrasure: embrasure, A.baie: baie,
         W.reglement: reglement, W.lit_de_veille: lit_de_veille, W.atelier_chaine: atelier_chaine, W.ratelier: ratelier, W.pied_de_mur: pied_de_mur, W.table_seule: table_seule,
         H.mur_perce: mur_perce, H.ecubier: ecubier, H.chaumard: chaumard, Q.mur_blanchi: mur_blanchi, Q.banniere_pliee: banniere_pliee,
         R.voute_percee: voute_percee, R.puits_echelle: puits_echelle, R.table: table, R.mur_craie: mur_craie, R.margelle: margelle, R.paroi_puits: paroi_puits, R.colonne: colonne,
         R.grande_chaine: grande_chaine, R.foyer: foyer, R.socle: socle, R.levier_socle: levier_socle, R.cabine: cabine, R.plaque_secrete: plaque_secrete, R.coffre: coffre,
         R.pieu_casque: pieu_casque, W.tableau_releve: tableau_releve, R.gong: gong, R.atre: atre, E.ancre_murale: ancre_murale,
         Z.socle: socle_seuil, Z.cote_geante: cote_geante, Z.stele: stele_seuil, Z.pied_de_stele: pied_de_stele, Z.griffes: griffes, Z.niche: niche_seuil, Z.puits: puits_seuil, Z.vantail: vantail_seuil,
         Z.gonds: gonds_seuil, Z.retenues: retenues_seuil, Z.veilleuse: veilleuse_seuil, Z.veilleuse_lampe: lampe_seuil, Z.pieu: pieu_seuil, Z.pieu_nu: pieu_nu_seuil, Z.banc_maillon: banc_seuil}
# dit en toutes lettres : rien n'est oublié, ces modules-là ne retiennent personne
SANS = {K.clef: "au-dessus des têtes", K.nervure: "au-dessus des têtes", K.applique: "au-dessus des têtes", K.lampe_seve: "au-dessus des têtes",
        A.medaillon: "à fleur de sol, porté par le sol de l'arène", A.fuseau: "dôme, hors d'atteinte", A.oculus: "dôme, hors d'atteinte", A.corniche_gouffre: "décor lointain, derrière une barrière", A.gouffre: "décor lointain, derrière une barrière",
        Q.etendards: "toile, au-dessus des têtes", Q.place_vide: "au-dessus des têtes", Q.garcettes: "toile, au-dessus des têtes", Q.etendard_treize: "toile, au-dessus des têtes", Q.banniere_guet: "toile, au-dessus des têtes",
        R.tenture: "toile", R.capes: "toile", R.lampe_table: "petit objet mobile", W.jeton_treize: "un jeton pendu au tableau", A.chaine_gouffre: "décor lointain, derrière une barrière", R.eau_puits: "eau, sous une barrière", R.levier_bras: "pièce mobile fine", R.mot_si: "papier", R.chaines_pendantes: "au-dessus des têtes",
        H.caniveau: "à fleur de sol, porté par le sol de l'arène", H.chaine_garde: "au repos sous le plan de marche ; quand elle fauche, la règle du combat repousse le joueur",
        E.cadran: "à fleur de sol, porté par le sol de l'arène", E.poste: "à fleur de sol, porté par le sol de l'arène", E.poste_lueur: "à fleur de sol, porté par le sol de l'arène",
        X.traces: "marques sur la pierre", X.dalle_de_faction: "huit millimètres, hors du disque de combat : on marche dessus",
        E.lanterne_geante: "au-dessus des têtes", E.enseigne_casque: "au-dessus des têtes", Z.gardien_enseigne: "au-dessus des têtes", Z.croisee: "au-dessus des têtes", Z.vergue: "au-dessus des têtes", Z.banniere: "toile, au-dessus des têtes",
        Z.marche_gravee: "portée par la rampe du socle", Z.pierre_de_seuil: "portée par le plateau", Z.ardoise: "portée par la stèle", Z.plaque_seul: "portée par la stèle", Z.offrandes: "petits objets, contre la stèle",
        Z.sifflet: "relique, derrière la stèle", Z.stele_noms: "gravure, pour les images seulement", Z.plaque_nom: "gravure, pour les images seulement", Z.mousses: "mousse",
        V.cascade: "eau, derrière une barrière", V.jour: "ciel, hors d'atteinte", V.mousse_pend: "mousse", V.mousse_touffe: "mousse"}


def coques(module):
    """Volumes convexes d'un module, dans son repère. La roche est derrière les murs : personne ne la touche."""
    f, args, options = module.fabrique, module.args, module.options
    while f in (H.ouvre, X.polit):                          # fendu par la rigole, poli par les pas : on marche dessus comme si de rien n'était
        f, args, options = args[0], args[1:], {k: v for k, v in options.items() if k not in ("angle", "couronnes")}
    if isinstance(f, Roche) or f in SANS:
        return []
    return TABLE[f](*args, **options)


def faces(points):
    """Plans extérieurs d'une coque : lignes (a, b, c, d) avec a x + b y + c z + d <= 0 dedans, sans doublons."""
    from scipy.spatial import ConvexHull
    e = ConvexHull(points).equations
    return np.unique(np.round(e, 6), axis=0)


def triangles(points):
    """Maillage fermé d'une coque, triangles tournés vers l'extérieur : c'est ce que l'export écrit en UCX."""
    from scipy.spatial import ConvexHull
    h = ConvexHull(points)
    p, t = h.points, h.simplices.copy()
    n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    f = (n * h.equations[:, :3]).sum(1) < 0
    t[f] = t[f][:, ::-1]
    garde = np.unique(t)
    return p[garde], np.searchsorted(garde, t)
