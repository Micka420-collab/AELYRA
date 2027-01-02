"""Coupe des vêtements : un corps de mesure, des patrons autour du buste, des manches le long du bras, des coutures.

Repère « corps » : origine au sol entre les pieds, +X devant, +Y à la gauche du personnage, centimètres. Les articulations sont
celles du squelette du projet, bras un peu écartés. Le corps de mesure ne sert qu'à tailler : il n'est jamais livré.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import PchipInterpolator

from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import sculpte as Q
from ..atelier.bruits import fbm, lisse
from .communs import TAU

OS = dict(bassin=(2.3, 0, 95.9), poitrine=(3.7, 0, 121.9), haut=(0.5, 0, 141.1), cou=(-1.6, 0, 152.8), tete=(0.7, 0, 162.6), epaule=(-2.6, 19.0, 143.6), coude=(-1.9, 35.0, 120.9),
          poignet=(15.7, 47.8, 104.5), hanche=(2.6, 10.0, 93.5), genou=(2.6, 12.3, 50.3), cheville=(-1.0, 14.1, 8.2), pointe=(13.9, 15.8, 0.8))


def corps(p, bras=True, jambes=True, tete=True):
    """Distance au corps de mesure, négative dedans."""
    q = np.array(p, float)
    y = np.abs(q[..., 1])
    s = np.stack([q[..., 0], y, q[..., 2]], -1)
    d = Q.union(Q.ellipse(s, (1.0, 0, 96), (11.5, 17.0, 11.5)), Q.ellipse(s, (2.0, 0, 110), (10.0, 13.6, 14)), 4)
    d = Q.union(d, Q.ellipse(s, (1.4, 0, 127), (12.0, 16.2, 17)), 4)
    d = Q.union(d, Q.chaine(s, np.array([(-1.2, 0, 143.0), (-1.8, 9, 143.6), (-2.6, 17.5, 143.0)]), (7.6, 7.4, 6.6), 3), 4)
    d = Q.union(d, Q.chaine(s, np.array([(-1.6, 0, 148), (0.6, 0, 160)]), (6.2, 5.6), 1), 3)
    if tete:
        d = Q.union(d, Q.ellipse(s, (2.4, 0, 171), (9.8, 7.6, 11.6)), 2)
    if bras:
        d = Q.union(d, Q.chaine(s, np.array([OS["epaule"], OS["coude"], OS["poignet"]]), (6.2, 4.9, 3.3), 1), 2)
    if jambes:
        d = Q.union(d, Q.chaine(s, np.array([OS["hanche"], OS["genou"], OS["cheville"]]), (9.2, 6.2, 4.2), 1), 3)
        d = Q.union(d, Q.chaine(s, np.array([(-3.0, 13.8, 5.0), (9.0, 15.0, 4.2), (17.0, 16.0, 3.0)]), (4.6, 4.6, 3.0), 1), 1.5)
    return d


def cote(n):
    """Nombre de divisions au niveau courant, à partir de celui du premier niveau de jeu."""
    return max(1, int(round(n * {"L0": 1.0, "L1": 0.62, "L2": 0.38}.get(F._etat["niveau"].nom, 1.0))))


def _dehors(m, centre):
    """Oriente une nappe vers l'extérieur."""
    n = m.normales()
    return m.retourne() if ((m.v - centre(m.v)) * n).sum() < 0 else m


class Patron:
    """Surface autour du buste, décrite de haut en bas par des rangs (z, x du centre, rayon devant, rayon derrière, rayon de côté)."""

    def __init__(s, rangs, carre=2.35):
        r = np.asarray(rangs, float)
        l = np.r_[0, np.cumsum(np.hypot(np.diff(r[:, 0]), np.diff(r[:, 4])))]
        s.long, s.n = l[-1], carre
        s.f = PchipInterpolator(l / l[-1], r)
        t = np.linspace(0, 1, 800)
        s._z = (s.f(t)[:, 0], t)

    def v(s, z):
        """Place d'une hauteur le long du patron."""
        return np.interp(z, s._z[0][::-1], s._z[1][::-1])

    def _p(s, a, v):
        z, x, av, ar, co = np.moveaxis(s.f(np.clip(v, 0, 1)), -1, 0)
        c, q = np.cos(a), np.sin(a)
        r = (np.abs(c / np.where(c > 0, av, ar)) ** s.n + np.abs(q / co) ** s.n) ** (-1 / s.n)
        return np.stack([x + r * c, r * q, z], -1)

    def normale(s, a, v):
        e = 1e-3
        da = s._p(a + e, v) - s._p(a - e, v)
        dv = s._p(a, np.clip(v - e, 0, 1)) - s._p(a, np.clip(v + e, 0, 1))
        n = np.cross(da, dv)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def __call__(s, a, v, h=0.0):
        a, v = np.broadcast_arrays(np.asarray(a, float), np.asarray(v, float))
        return s._p(a, v) + s.normale(a, v) * np.asarray(h, float)[..., None] if np.any(h) else s._p(a, v)

    def centre(s, p):
        return np.stack([np.interp(p[:, 2], s._z[0][::-1], s.f(s._z[1])[::-1, 1]), 0 * p[:, 0], p[:, 2]], 1)


class Gaine:
    """Surface autour d'un chemin (bras, jambe) : `rayon(t, a)`, l'angle 0 tourné vers `dehors`."""

    def __init__(s, points, rayon, dehors=(0, 1, 1)):
        c = F.courbe(np.asarray(points, float), 400)
        t = np.gradient(c, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        h = np.asarray(dehors, float)
        n = h - (t @ h)[:, None] * t
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        s.c, s.t, s.n_, s.b = c, t, n, np.cross(t, n)
        s.r = rayon if callable(rayon) else (lambda u, a, f=PchipInterpolator(*np.asarray(rayon, float).T): f(np.clip(u, 0, 1)))
        s.long = float(F.longueur(c)[-1])
        s.u = np.linspace(0, 1, 400)

    def _lit(s, x, t):
        return np.stack([np.interp(t, s.u, x[:, k]) for k in range(3)], -1)

    def __call__(s, a, t, h=0.0):
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        d = s._lit(s.n_, t) * np.cos(a)[..., None] + s._lit(s.b, t) * np.sin(a)[..., None]
        return s._lit(s.c, t) + d * (s.r(t, a) + h)[..., None]

    def normale(s, a, t):
        e = 1e-3
        n = np.cross(s(a + e, t) - s(a - e, t), s(a, np.clip(t + e, 0, 1)) - s(a, np.clip(t - e, 0, 1)))
        d = s(a, t, 1.0) - s(a, t)
        n *= np.sign((n * d).sum(-1, keepdims=True))
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def centre(s, p):
        i = ((p[:, None, :] - s.c[None, ::8]) ** 2).sum(-1).argmin(1)
        return s.c[::8][i]


def pan(forme, a0, a1, v0, v1, dense, leger, h=0.0, ferme=False, epais=0.0):
    """Morceau de patron, angles en degrés. `v0` et `v1` peuvent varier avec l'angle, `h(a, v, i, j)` écarte l'étoffe du corps."""
    f_ = lambda b, a: b(a) if callable(b) else b

    def f(i, j):
        a = np.radians(a0 + (a1 - a0) * i)
        b, c = f_(v0, a), f_(v1, a)
        v = b + (c - b) * j
        return forme(a, v, h(a, v, i, j) if callable(h) else h)
    nu, nv = dense if F.fin() else (cote(leger[0]) + (0 if ferme else 1), cote(leger[1]) + 1)
    m = _dehors(F.nappe(f, max(nu, 3 if ferme else 2), nv, ferme_u=ferme), forme.centre)
    m.att["a"] = np.radians(a0 + (a1 - a0) * m.att["u"])
    return F.epaissit(m, epais) if epais else m


def ligne(forme, a, v, h=0.0, n=None):
    """Points et normales d'un tracé (angles en degrés) posé sur une forme."""
    a, v = np.broadcast_arrays(np.radians(np.asarray(a, float)), np.asarray(v, float))
    return forme(a, v, h), forme.normale(a, v)


def _pose_le_long(pts, nor, pas, decale=0.5):
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    k = max(1, int(l[-1] / pas))
    s = (np.arange(k) + decale) * l[-1] / k
    c = np.stack([np.interp(s, l, pts[:, j]) for j in range(3)], 1)
    n = np.stack([np.interp(s, l, nor[:, j]) for j in range(3)], 1)
    d = np.stack([np.interp(s + pas * 0.2, l, pts[:, j]) - np.interp(s - pas * 0.2, l, pts[:, j]) for j in range(3)], 1)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    n -= (n * d).sum(1, keepdims=True) * d
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return c, d, n


def points(pts, nor, pas=2.4, long=1.5, larg=0.42, haut=0.34, travers=0.0, graine=0):
    """Points de couture. `travers` : degrés entre le fil et la couture ; 90 donne une suture. Seulement dans la sculpture."""
    c, d, n = _pose_le_long(pts, nor, pas)
    g = np.random.default_rng(graine)
    b = F.boule((long / 2, larg / 2, haut / 2), densite=0.6)
    l = []
    for i in range(len(c)):
        a = math.radians(travers + g.normal(0, 4))
        x = d[i] * math.cos(a) + np.cross(n[i], d[i]) * math.sin(a)
        l.append(b.copie().matrice(np.stack([x, np.cross(n[i], x), n[i]], 1), c[i]))
    return F.reunit(l)


def clous(pts, nor, pas=5.0, r=0.7, haut=0.45, decale=0.5):
    """Rivets à tête bombée le long d'un tracé."""
    c, d, n = _pose_le_long(pts, nor, pas, decale)
    t = F.tour([(0, -0.25 * r), (r * 0.98, -0.25 * r), (r, 0, "v"), (r * 0.86, haut * 0.55), (r * 0.46, haut * 0.92), (0, haut)], n=None if F.fin() else 5)
    return F.reunit([t.copie().matrice(np.stack([d[i], np.cross(n[i], d[i]), n[i]], 1), c[i]) for i in range(len(c))])


def cordon(pts, r, brins=3, poils=0.0, ferme=False, pas=None):
    return F.corde(pts, r, brins=brins, poils=poils if F.fin() else 0, ferme=ferme, **({"pas": pas} if pas else {}))


def bras(cote_, rayon, debut=0.0, fin=1.0):
    """Gaine d'une manche, de la couture d'épaule au poignet."""
    s = cote_
    p = [(-1.4, s * 14.5, 145.2), (-2.4, s * 20.4, 141.8), (-3.0, s * 28.0, 131.0), (-2.0, s * 35.0, 121.0), (5.2, s * 40.6, 113.2), (14.6, s * 47.0, 105.3)]
    g = Gaine(p, rayon, dehors=(-0.25, s * 0.75, 0.62))
    return g


def plis_bras(t, a, force=1.0, graine=0, coude=0.56):
    """Plis d'une manche : serrés au coude côté intérieur, longs et doux ailleurs."""
    c = np.exp(-((t - coude) / 0.13) ** 2) * (0.55 - 0.45 * np.cos(a))
    p = np.stack([np.cos(a) * 1.3, np.sin(a) * 1.3, t * 9.0], -1)
    n = fbm(p, 1.6, 3, graine)
    w = np.sin(t * 92 + 1.3 * np.sin(a + 0.6) + 2.4 * n)
    l = np.sin(t * 34 + 2.2 * np.sin(a * 1.0 + 1.0 + graine) + 2.6 * n)
    return force * (0.95 * c * (1 - np.abs(w)) + 0.55 * (1 - np.abs(l)) * (0.35 + 0.65 * lisse(t, 0.30, 0.95)) + 0.35 * n)


def feutre(g, clair=(0.064, 0.080, 0.130), sombre=(0.021, 0.027, 0.052), graine=0, sale=0.6, bas=0.0, bouloche=1.0):
    """Feutre foulé, à la taille d'un vêtement : trois tailles de taches, duvet clair en lumière rasante, poussière en bas."""
    p = g.pos()
    c = M.patine(g, p, clair, sombre, graine, (13.0, 3.2, 0.7), 1.1)
    f = g.bruit(p, 0.55, 4, 0.7, 0.8, graine + 5)
    c = g.mel(c * 0.72, c * 1.22, f.lisse(0.30, 0.70))
    k = (g.att("occ") + (g.bruit(p, 2.2, 5, 0.65, 0.3, graine + 31) - 0.5) * 0.5).lisse(0.72, 0.25)
    c = g.mel(c, tuple(x * 0.30 for x in sombre), k * sale)
    w = (g.att("courb") + (g.bruit(p, 1.4, 5, 0.65, 0.2, graine + 47) - 0.5) * 0.35).lisse(0.54, 0.74)
    c = g.mel(c, tuple(min(1, x * 1.9 + 0.03) for x in clair), w * 0.45)
    if bas:
        t = (p.z + (g.bruit(p, 6.0, 5, 0.62, 0.4, graine + 9) - 0.5) * 34.0).lisse(bas, bas - 24.0)
        c = g.mel(c, (0.235, 0.185, 0.130), t * 0.62)
    c = g.mel(c, tuple(min(1, x * 2.2 + 0.05) for x in clair), g.rasant().lisse(0.45, 1.0) * 0.30)
    return dict(couleur=c, rug=0.94, relief=((f - 0.5) * 0.10 + (g.bruit(p, 0.22, 2, 0.6, 0.0, graine + 6) - 0.5) * 0.05) * bouloche, voile=0.35, voile_teinte=clair)
