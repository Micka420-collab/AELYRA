"""Oréa | Maison Sauge 07. Le jardin du seuil : sauges, fougère, lavande, églantine, lierre qui pousse, pots, bac de fenêtre et petit matériel.

Les feuilles sont de la vraie matière, percées et mordues par endroits. Dans les plantes, `use` est le poids du vent (0 au pied, 1 au bout).
Mètres, Z vers le haut, l'avant regarde -Y. Aucun appel à Blender ici."""
import math
from functools import lru_cache
from math import atan2, cos, pi, sin

import numpy as np

import corps
from formes import bloc, cheville, clou, corde, courbe, planche, poutre, spirale, tube
from toile import TAU, Toile, bruit, nuage, repere, tourne, unit, vec
from traces import Peau

SOMBRE = "Suie"


# -- feuilles et fleurs --------------------------------------------------------------
@lru_cache(maxsize=512)
def _trame(n, m, trou):
    """Faces d'un limbe de n pas sur m points de large. `trou` : face retirée, une chenille est passée."""
    i, j = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(m - 1), indexing="ij"))
    f = np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], 1)
    return f if trou < 0 else np.delete(f, trou, 0)


def lame(t, p, direction, normale, long, large, matiere, forme, n=5, m=3, creux=.2, retombe=.3, frise=0., dents=0., use=(0., .2), sale=0., alea=None, ronge=0., coeur=0., epais=0., borne=None, biais=0.):
    """Feuille ou pétale : nervure creusée, limbe qui se cambre sur un arc vrai, bord ondulé ou denté, trous et morsures."""
    h = t.h
    R = repere(direction, normale)
    s = np.linspace(0, 1, n + 1)
    c = np.linspace(-1, 1, m)
    demi = np.maximum(np.interp(s, np.linspace(0, 1, len(forme)), forme), .035) * large / 2
    if dents:
        demi = demi * (1 + dents * np.where(np.arange(n + 1) % 2, 1, -1) * (s > .15) * (s < .97))
    trou = -1
    D = np.repeat(demi[:, None], m, 1)
    if ronge and n > 3:
        if h() < ronge:                                            # morsure au bord
            i, cote = int(h(1.5, n - .6)), 0 if h() < .5 else m - 1
            D[i, cote] *= h(.25, .6)
        if m > 3 and h() < ronge * .8:                             # trou en plein limbe
            trou = int(h(1.3, n - 1.05)) * (m - 1) + int(h(.5, m - 1.5))
    x = D * c
    a = retombe * 2 * s
    dl = long / n
    y = np.concatenate([[0], np.cumsum(np.cos((a[1:] + a[:-1]) / 2) * dl)])
    z = -np.concatenate([[0], np.cumsum(np.sin((a[1:] + a[:-1]) / 2) * dl)])
    bord = np.abs(c)
    Z = z[:, None] + creux * np.abs(x)
    if frise:
        ph, ph2 = h(0, TAU), h(0, TAU)
        Z = Z + frise * large * (np.sin(s * 9 + ph)[:, None] * (c > 0) + np.sin(s * 8 + ph2)[:, None] * (c < 0)) * bord
    if m > 3:
        Z = Z + large * .035 * np.sin(s * 23 + 1)[:, None] * (bord > 0) * (bord < 1)
    Y = np.repeat(y[:, None], m, 1)
    if coeur:
        Y = Y - coeur * long * (1 - bord) * np.clip((s - .6) / .4, 0, 1)[:, None]
    if biais:
        x = x + (biais * long * s ** 2)[:, None]
    M = vec(p) - x.reshape(-1, 1) * R[0] + Z.reshape(-1, 1) * R[1] + Y.reshape(-1, 1) * R[2]
    f = _trame(n, m, trou)
    uv = np.stack([.5 + (x / max(large, 1e-4) * .92), np.repeat(s[:, None], m, 1)], -1).reshape(-1, 2)
    w = np.repeat(use[0] + (use[1] - use[0]) * s, m)
    alea = h() if alea is None else alea
    if borne is not None:
        M = borne(M)
    if epais:
        k = len(M)
        M = np.concatenate([M, M - R[1] * epais])
        tour_ = np.concatenate([np.arange(m), np.arange(2 * m - 1, k, m), np.arange(k - 2, k - m - 1, -1), np.arange(k - 2 * m, 0, -m)])
        suite = np.roll(tour_, -1)
        f = np.concatenate([f, f[:, ::-1] + k, np.stack([tour_, tour_ + k, suite + k, suite], 1)])
        uv, w = np.tile(uv, (2, 1)) * vec(large, long), np.tile(w, 2)
    return t.pose(M, f, uv[f], matiere, w, sale, alea)


def tige(t, ligne, r, matiere="Tige", cotes=5, use=(0., .5), sale=0., bouts=(False, True)):
    """Tige dont le poids du vent monte le long de la ligne."""
    n = len(ligne)
    return tube(t, ligne, r, matiere, cotes, bouts, use=np.repeat(np.linspace(*use, n), cotes), sale=sale)


def pose_gabarit(t, G, p, R, taille, matieres, use=(0., .2), sale=0., alea=None, borne=None):
    """Petite forme toute faite (fleur, feuille lobée) : points, faces à trois côtés, lectures, rang de matière, poids."""
    P, F, U, K, W = G
    M = vec(p) + (P * taille) @ np.asarray(R)
    if borne is not None:
        M = borne(M)
    return t.pose(M, F, U[F], [matieres[k] for k in K], use[0] + (use[1] - use[0]) * W, sale, alea)


class _Gabarit:
    """Assemble des bandes et des anneaux en triangles."""

    def __init__(self):
        self.P, self.F, self.U, self.K, self.n = [], [], [], [], 0

    def grille(self, A, k=0, ferme=False):
        A = np.asarray(A, float)
        r, c = A.shape[:2]
        for i in range(r - 1):
            for j in range(c if ferme else c - 1):
                a, b = self.n + i * c + j, self.n + i * c + (j + 1) % c
                self.F += [(a, b, b + c), (a, b + c, a + c)]
                self.K += [k, k]
        self.P.append(A.reshape(-1, 3))
        u, v = np.meshgrid(np.linspace(.2, .8, c), np.linspace(.05, .95, r))
        self.U.append(np.stack([u, v], -1).reshape(-1, 2))
        self.n += r * c
        return self

    def rend(self):
        P = np.concatenate(self.P)
        return P, np.array(self.F), np.concatenate(self.U), self.K, np.clip(P[:, 2] / max(P[:, 2].max(), 1e-6), 0, 1)


@lru_cache(maxsize=None)
def _fleur_sauge(ouverte):
    """Fleur à deux lèvres : casque bombé dessus, tablier à trois lobes dessous, calice à cinq dents. Axe +z, dessus +y."""
    g = _Gabarit()
    a = np.arange(5) * TAU / 5 + .3
    rond = lambda r, z, dy=0.: np.stack([np.cos(a) * r, np.sin(a) * r + dy, np.full(5, z)], 1)
    dent = rond(.27, .50)
    dent[:, 2] += .07 * np.array([1, -1, 1, -1, 1])
    g.grille([rond(.11, .02), dent], 1, True)
    if ouverte:
        g.grille([rond(.10, .28), rond(.14, .58, .02)], 0, True)
        g.grille([[(.15, .09, .55), (0, .17, .55), (-.15, .09, .55)], [(.17, .20, .78), (0, .33, .80), (-.17, .20, .78)], [(.08, .20, 1.02), (0, .30, 1.06), (-.08, .20, 1.02)]], 0)
        g.grille([[(.14, -.04, .55), (0, -.13, .55), (-.14, -.04, .55)], [(.26, -.16, .80), (0, -.20, .84), (-.26, -.16, .80)], [(.20, -.36, .92), (0, -.42, .96), (-.20, -.36, .92)]], 0)
    else:
        g.grille([rond(.16, .34), rond(.03, .76)], 0, True)
    return g.rend()


@lru_cache(maxsize=None)
def _marguerite(petales, rangs):
    g = _Gabarit()
    for r in range(rangs):
        for i in range(petales):
            a = (i + .5 * r) * TAU / petales + .11 * sin(i * 7.3 + r)
            l, w, z = (1 - .22 * r) * (1 + .07 * sin(i * 3.7)), 2.5 / petales, .03 + .1 * r
            e, k = vec(cos(a), sin(a), 0), vec(-sin(a), cos(a), 0)
            k = -k
            g.grille([[e * .2 - k * w * .25 + vec(0, 0, z), e * .2 + k * w * .25 + vec(0, 0, z)],
                      [e * .68 * l - k * w * .5 + vec(0, 0, z + .17), e * .68 * l + k * w * .5 + vec(0, 0, z + .13)],
                      [e * l - k * w * .22 + vec(0, 0, z + .08 - .05 * sin(i * 5)), e * l + k * w * .22 + vec(0, 0, z + .06)]], 0)
    a = np.arange(7) * TAU / 7
    c = lambda r, z: np.stack([np.cos(a) * r, np.sin(a) * r, np.full(7, z)], 1)
    g.grille([c(.27, .03), c(.25, .16), c(.03, .22)], 1, True)
    g.grille([c(.03, -.16), c(.17, -.05), c(.25, .05)], 2, True)
    return g.rend()


def marguerite(t, p, d, r, petale="FleurNacre", coeur="FleurAmbre", petales=12, rangs=1, use=(.6, .8)):
    R = repere(d, vec(cos(t.h(0, TAU)), sin(t.h(0, TAU)), .2))
    return pose_gabarit(t, _marguerite(petales, rangs), p, R, r, (petale, coeur, "Tige"), use)


# -- sauge -----------------------------------------------------------------------------
F_SAUGE = (.10, .12, .50, .86, 1., .94, .74, .44, .05)
F_TENDRE = (.16, .6, .95, 1., .8, .45, .05)
F_ETROITE = (.35, .8, 1., .9, .6, .08)


def _horiz(a, z=0.):
    return vec(cos(a), sin(a), z)


def epi(t, p, d, long, use=(.6, 1.), etages=6, taille=.0235, fane=0.):
    """Épi de sauge : verticilles serrés vers le haut, fleurs ouvertes en bas, boutons en haut."""
    h = t.h
    d = unit(d)
    cote = unit(np.cross(d, vec(h(-1, 1), h(-1, 1), .1)))
    s = np.linspace(0, 1, 6)
    L = vec(p) + d * (s * long)[:, None] + cote * (np.sin(s * 2.4) * long * h(-.07, .07))[:, None]
    tige(t, L, np.linspace(.0016, .0008, 6), "Herbe" if fane < .5 else "FeuilleMorte", 4, use)
    for e in range(etages):
        k = .12 + .86 * (e / max(1, etages - 1)) ** .82
        c = np.array([np.interp(k, s, L[:, i]) for i in range(3)])
        w = use[0] + (use[1] - use[0]) * k
        T = repere(d, cote)
        grand = taille * (1.08 - .55 * k)
        nb = 6 if k < .55 else 5 if k < .9 else 4
        a0 = h(0, TAU)
        for i in range(nb):
            a = a0 + i * TAU / nb + h(-.22, .22)
            o = cos(a) * T[0] + sin(a) * T[1]
            v = unit(o + d * (.45 + .9 * k) + vec(0, 0, h(-.1, .15)))
            ouvert = h() < (1.15 - k * 1.05) * (1 - fane)
            pose_gabarit(t, _fleur_sauge(ouvert), c - o * .0006, repere(v, d), grand * h(.85, 1.15), ("FleurSauge", "Tige" if h() < .55 else "FleurSauge"), (w, min(1, w + .04)), sale=.55 * fane, alea=h(.7, 1.))
        if k < .6:
            for q in (0, pi):
                o = cos(a0 + q + .6) * T[0] + sin(a0 + q + .6) * T[1]
                lame(t, c, o + d * .35, d, taille * .9, taille * .5, "SaugeTendre", F_TENDRE, 3, 3, .3, .4, use=(w, w + .03))


def rameau_sauge(t, L, r, feuilles, grand, use, tendre=.3, ronge=.12, cotes=5, vieux=0.):
    """Rameau feuillé : paires opposées, croisées d'un nœud à l'autre, plus petites et plus claires vers le bout."""
    h = t.h
    n = len(L)
    n2 = (n - 1) // 2
    tube(t, L, r, ["TigeBois" if i < n2 else "Herbe" for i in range(n - 1) for _ in range(cotes)], cotes, (False, False), use=np.repeat(np.linspace(*use, n), cotes))
    pas = np.concatenate([[0], np.cumsum(np.linalg.norm(L[1:] - L[:-1], axis=1))])
    pas = pas / pas[-1]
    tourne_ = h(0, TAU)
    for e in range(feuilles):
        k = .16 + .84 * (e / max(1, feuilles - 1)) ** .88
        c = np.array([np.interp(k, pas, L[:, i]) for i in range(3)])
        j = min(n - 2, int(np.searchsorted(pas, k, "right") - 1))
        d = unit(L[j + 1] - L[j])
        T = repere(d)
        w = use[0] + (use[1] - use[0]) * k
        a0 = tourne_ + e * pi / 2 + h(-.25, .25)
        taille = grand * (1.05 - .62 * max(0, k - .35) / .65) * (.72 if k < .25 else 1)
        bout = k > .74
        for q in (0, pi):
            if k < .3 and h() < .3:
                continue                                           # les feuilles du bas sont déjà tombées
            o = cos(a0 + q) * T[0] + sin(a0 + q) * T[1]
            l = taille * h(.78, 1.18)
            fane = k < .45 and h() < .07 + vieux
            v = o * (1.15 - .55 * k) + d * (.28 + .85 * k ** 2) + vec(0, 0, -.55 if fane else .12)
            gros = l > .034
            lame(t, c - o * r[-1] * .2, v, d * .8 + vec(0, 0, .75), l, l * h(.36, .47), "FeuilleMorte" if fane else "SaugeTendre" if bout and h() < .35 + tendre else "Sauge",
                 F_SAUGE if not bout else F_TENDRE, 6 if gros else 4, 5 if gros else 3, h(.18, .42), h(.15, .5) + (.5 if fane else 0), .035, .045 if gros else 0, (w, min(1, w + .13)), h(.35, .6) if fane else h(0, .25) * (1 - k), ronge=0 if bout else ronge)
            if .2 < k < .8 and h() < .72:                          # jeune pousse à l'aisselle
                for z in (-.5, .5):
                    lame(t, c, o * .8 + d * 1.0 + np.cross(d, o) * z * 1.3, d + o * .3, l * h(.34, .52), l * .17, "SaugeTendre" if h() < .6 else "Sauge", F_TENDRE, 3, 3, .35, h(0, .4), use=(w, min(1, w + .08)), ronge=0)


def touffe_sauge(t, o=(0, 0, 0), rayon=.26, haut=.34, pieds=5, rameaux=3, grand=.062, epis=7, epi_long=.17, etages=6, feuilles=8, penche=None, tendre=.3, bas=-.02):
    """Sous-arbrisseau : souche ligneuse tordue, rameaux qui s'en élèvent, feuilles croisées, épis au-dessus."""
    h = t.h
    o = vec(o)
    bouts = []
    base = h(0, TAU)
    for b in range(pieds):
        a = base + (b + h(-.25, .25)) * TAU / pieds
        e = rayon * h(.16, .3)
        depart = o + _horiz(a) * .010 + vec(0, 0, bas)
        coude = o + _horiz(a) * e + vec(0, 0, haut * h(.10, .17))
        B = courbe([depart, o + _horiz(a + h(-.4, .4)) * e * .5 + vec(0, 0, haut * .045), coude], 4)
        tige(t, B, np.linspace(.0065, .0042, len(B)) * (rayon / .26) ** .5, "TigeBois", 7, (0, .08), .25)
        for q in range(rameaux):
            b2 = a + (q - (rameaux - 1) / 2) * h(.55, .95) + h(-.2, .2)
            centre = q % 2 == 1 or rameaux == 1
            port = rayon * (h(.28, .55) if centre else h(.66, .95))
            z = haut * (h(.86, 1.04) if centre else h(.52, .82))
            if penche is not None:
                b2, port = b2, port
            fin = o + _horiz(b2) * port + vec(0, 0, z)
            if penche is not None:
                fin = fin + vec(penche)
            milieu = coude * .45 + fin * .55 + _horiz(b2) * port * .22 - vec(0, 0, z * .10)
            L = courbe([coude, milieu, fin], 5)
            rameau_sauge(t, L, np.linspace(.0030, .0013, len(L)), feuilles + (q % 2), grand * h(.85, 1.1), (.08, .55), tendre)
            bouts.append((fin, unit(L[-1] - L[-3]), z + h(-.05, .05)))
    bouts.sort(key=lambda x: -x[2])
    for i, (p, d, _) in enumerate(bouts):
        if i < epis:
            epi(t, p - d * .004, unit(d * .6 + vec(h(-.1, .1), h(-.1, .1), 1)), epi_long * h(.72, 1.12), (.55, 1), etages if i % 3 else etages + 1, fane=.8 if i == epis - 1 else 0.)
    return bouts


def SaugeA():
    t = Toile("SaugeA", 701)
    touffe_sauge(t, rayon=.26, haut=.33, pieds=6, rameaux=4, grand=.074, epis=8, epi_long=.19, etages=8, feuilles=8)
    return t


def SaugeB():
    """Sauge officinale : toute en feuilles, basse et large, deux épis à peine."""
    t = Toile("SaugeB", 719)
    touffe_sauge(t, rayon=.285, haut=.29, pieds=7, rameaux=4, grand=.080, epis=3, epi_long=.12, etages=6, feuilles=8, tendre=.15)
    return t


def SaugeC():
    """Sauge en pleine fleur, haute et étroite."""
    t = Toile("SaugeC", 733)
    touffe_sauge(t, rayon=.225, haut=.37, pieds=6, rameaux=4, grand=.068, epis=10, epi_long=.235, etages=9, feuilles=8, tendre=.4)
    return t


# -- autres plantes -----------------------------------------------------------------------
@lru_cache(maxsize=None)
def _penne(dents):
    """Demi-largeurs d'une penne de fougère : lobes profonds, pointe fine."""
    v = []
    for i in range(dents * 2 + 1):
        s = i / (dents * 2)
        v.append((1 - .8 * s ** 1.5) * (1. if i % 2 else .42))
    v[0], v[-1] = .2, .05
    return tuple(v)


def fronde(t, o, az, long, large, paires, leve=1.25, tombe=1.9, matiere="Lierre", sale=0., vrille=0.):
    h = t.h
    n = 15
    s = np.linspace(0, 1, n + 1)
    pente = leve - tombe * s ** 1.35
    cap = az + vrille * s ** 2
    pas = long / n
    d = np.stack([np.cos(pente) * np.cos(cap), np.cos(pente) * np.sin(cap), np.sin(pente)], 1)
    L = vec(o) + np.concatenate([[vec(0, 0, 0)], np.cumsum((d[1:] + d[:-1]) / 2 * pas, 0)])
    tige(t, L, np.linspace(.0024, .0006, n + 1), "Tige" if matiere != "FeuilleMorte" else matiere, 4, (0, .95))
    for i in range(paires):
        k = .13 + .85 * i / (paires - 1)
        c = np.array([np.interp(k, s, L[:, q]) for q in range(3)])
        v = unit(np.array([np.interp(k, s, d[:, q]) for q in range(3)]))
        lat = unit(np.cross(v, vec(0, 0, 1)))
        dessus = np.cross(lat, v)
        l = large * (min(1, (k - .04) / .24) ** .7) * (1 - max(0, (k - .3) / .72) ** 1.5) * .5 + .008
        dents = 6 if l > .07 else 5 if l > .045 else 4 if l > .025 else 2
        for q in (-1, 1):
            if h() < .02:
                continue
            ll = l * h(.9, 1.08)
            lame(t, c, lat * q + v * (.28 + .5 * k) + dessus * .10, dessus, ll, ll * .30 + .004, matiere, _penne(dents), dents * 2, 3, .22, h(.12, .32), .02, use=(.9 * k, min(1, .9 * k + .12)), sale=sale + h(0, .15))


def crosse(t, o, az, haut):
    """Jeune fronde encore enroulée."""
    a = _horiz(az)
    L = courbe([vec(o), vec(o) + vec(0, 0, haut * .5) + a * .006, vec(o) + vec(0, 0, haut * .9) + a * .012], 5)
    S = spirale(L[-1] + a * .017, (-a, vec(0, 0, 1)), .017, .003, 0, TAU * 1.6, 20)
    M = np.concatenate([L[:-1], S])
    tige(t, M, np.linspace(.0032, .0016, len(M)), "LierreJeune", 6, (0, .5))
    for i in range(6, len(M) - 2):
        for q in (-1, 1):
            n = unit(np.cross(M[i + 1] - M[i], np.cross(a, vec(0, 0, 1))))
            lame(t, M[i], n * .8 + np.cross(a, vec(0, 0, 1)) * q, vec(0, 0, 1), .009, .006, "LierreJeune", F_TENDRE, 2, 3, .3, .6, use=(.3, .5))


def Fougere():
    t = Toile("Fougere", 809)
    h = t.h
    tube(t, [(0, 0, -.02), (.002, 0, .006), (0, .003, .016)], [.026, .022, .012], "TigeBois", 9, use=0., sale=.5)
    for i in range(11):
        a = i * 2.399 + h(-.2, .2)
        long = h(.30, .43) * (1 if i < 8 else .78)
        fronde(t, _horiz(a) * .012 + vec(0, 0, .004), a, long, h(.15, .19), 17, (h(.72, .95) if i % 2 else h(1.1, 1.35)) if i < 8 else 1.45, (h(1.15, 1.45) if i % 2 else h(1.6, 2.1)) if i < 8 else 1., "Lierre" if i < 7 else "LierreJeune", vrille=h(-.35, .35))
    fronde(t, (.01, -.012, .008), 4.1, .30, .13, 13, .35, .75, "FeuilleMorte", .2, .4)          # la fronde de l'an passé
    for i in range(3):
        crosse(t, _horiz(i * 2.1 + .4) * .010 + vec(0, 0, .02), i * 2.1 + 1, h(.09, .17))
    return t


def brin_lavande(t, o, az, port, haut, epi_long, use=(0., 1.), sale=0.):
    h = t.h
    fin = vec(o) + _horiz(az) * port + vec(0, 0, haut)
    L = courbe([vec(o), vec(o) * .4 + fin * .6 + vec(0, 0, haut * .12) - _horiz(az) * port * .12, fin], 3)
    d = unit(L[-1] - L[-2])
    L = np.concatenate([L, [fin + d * epi_long]])
    tige(t, L, np.linspace(.0012, .0007, len(L)), "Sauge", 3, use, sale)
    T = repere(d)
    nb = 7
    for e in range(nb):
        k = 0 if e == 0 else .34 + .66 * (e - 1) / (nb - 2)
        c = fin + d * epi_long * k
        g = .0128 * (1.1 - .45 * k) * (.7 if e == 0 else 1)
        a0 = e * .5 + h(0, 1)
        for i in range(5 if k < .95 else 3):
            o2 = cos(a0 + i * TAU / 5) * T[0] + sin(a0 + i * TAU / 5) * T[1]
            lame(t, c, o2 + d * 1.1, d, g * h(.9, 1.3), g * .78, "FleurSauge", (.5, 1., .5), 2, 2, 0., -.35, use=(use[1] * .95, use[1]), sale=sale, alea=h(.3, 1))


def touffe_lavande(t, o=(0, 0, 0), rayon=.2, haut=.24, brins=78, feuillage=70, bas=-.015):
    h = t.h
    o = vec(o)
    branches = []
    for b in range(7):
        a = b * TAU / 7 + h(-.3, .3)
        L = courbe([o + _horiz(a) * .006 + vec(0, 0, bas), o + _horiz(a) * rayon * .2 + vec(0, 0, haut * .12), o + _horiz(a) * rayon * h(.32, .5) + vec(0, 0, haut * h(.24, .34))], 4)
        tige(t, L, np.linspace(.0055, .003, len(L)), "TigeBois", 6, (0, .05), .3)
        branches.append(L)
    for i in range(feuillage):
        L = branches[i % 7]
        q = L[int(h(3, len(L) - .01))]
        a = math.atan2(*(q - o)[1::-1]) + h(-1.3, 1.3)
        long = haut * h(.36, .66)
        d = unit(_horiz(a) * h(.1, 1.05) + vec(0, 0, 1))
        M = np.stack([q, q + d * long * .5, q + d * long + _horiz(a) * long * .1])
        tige(t, M, [.0016, .0012, .0008], "Tige", 4, (.05, .35))
        T = repere(d)
        for e in range(6):
            k = .2 + .8 * e / 5
            a0 = e * pi / 2 + i
            for s in (0, pi):
                c = q + d * long * k
                v = (cos(a0 + s) * T[0] + sin(a0 + s) * T[1]) * (1 - .5 * k) + d * (.7 + .5 * k)
                lame(t, c, v, d, h(.026, .042) * (1.1 - .3 * k), .0050, "Sauge" if h() < .8 else "SaugeTendre", F_ETROITE, 2, 2, 0., h(-.1, .35), use=(.05 + .3 * k, .1 + .36 * k), sale=h(0, .3) * (1 - k))
    for i in range(brins):
        L = branches[i % 7]
        a = i * 2.399 + h(-.2, .2)
        k = (i + .5) / brins
        port = rayon * (k ** .6) * h(.78, 1.0)
        q = L[-1] if i % 3 else L[-3]
        vise = o + _horiz(a) * port
        d = vise - vec(q[0], q[1], 0) + 0
        brin_lavande(t, q, math.atan2(d[1], d[0]), float(np.hypot(d[0], d[1])), haut * (1.36 - .58 * k ** 1.6) * h(.84, 1.05) - q[2] + o[2], h(.054, .084), (.06, 1.))


def Lavande():
    t = Toile("Lavande", 821)
    touffe_lavande(t, rayon=.235, haut=.30)
    return t


def rose_simple(t, p, d, r, use):
    """Églantine : cinq pétales en cœur, couronne d'étamines, sépales."""
    h = t.h
    d = unit(d)
    T = repere(d, vec(.2, .1, 1))
    ouvre = h(.1, .5)
    a0 = h(0, TAU)
    for i in range(5):
        a = a0 + i * TAU / 5 + h(-.08, .08)
        o = cos(a) * T[0] + sin(a) * T[1]
        lame(t, p + o * r * .05 + d * .0007 * (i % 2), o + d * ouvre, d, r, r * h(.98, 1.1), "FleurNacre", (.30, .74, 1., 1.04, .86), 4, 5, .14, h(-.18, .16), .015, use=use, alea=h(.5, .95), coeur=.14)
        lame(t, p - d * .0015, o * .9 - d * .25 + np.cross(d, o) * .7, d, r * .55, r * .16, "Tige", F_ETROITE, 2, 3, .3, .2, use=use)
    for i in range(13):
        a = i * 2.399
        o = (cos(a) * T[0] + sin(a) * T[1]) * (.25 + .75 * ((i + 1) / 16) ** .5)
        lame(t, p, o * .6 + d, o, r * h(.27, .36), r * .06, "FleurAmbre", (.3, .25, .9, 1.), 3, 2, .2, .1, use=use, alea=h(.5, 1))
    tube(t, [p - d * r * .22, p - d * r * .08, p + d * r * .1], [r * .05, r * .13, r * .07], "Tige", 6, use=use[0])


def feuille_rosier(t, p, d, dessus, long, folioles, matiere, use):
    d = unit(d)
    lat = unit(np.cross(d, dessus))
    s = np.linspace(0, 1, 4)
    L = vec(p) + d * (s * long)[:, None] - vec(0, 0, 1) * (s ** 2 * long * .18)[:, None]
    tige(t, L, np.linspace(.0009, .0005, 4), "Tige", 3, use)
    w = use[1]
    for i in range(folioles // 2):
        c = L[1] * (1 - i * .9 / max(1, folioles // 2 - 1)) + L[3] * (i * .9 / max(1, folioles // 2 - 1)) if folioles > 3 else L[2]
        for q in (-1, 1):
            l = long * t.h(.36, .46)
            lame(t, c, lat * q + d * .45, dessus, l, l * .6, matiere, (.1, .75, 1., .85, .5, .05), 4, 3, .25, t.h(.1, .35), 0., .09, (w, min(1, w + .06)), t.h(0, .2), ronge=.10)
    l = long * .5
    lame(t, L[-1], d - vec(0, 0, .2), dessus, l, l * .62, matiere, (.1, .75, 1., .85, .5, .05), 5, 3, .25, .25, 0., .09, (w, min(1, w + .08)))


def Eglantine():
    t = Toile("Eglantine", 839)
    h = t.h
    fleurs = 0
    for b in range(7):
        a = b * TAU / 7 + h(-.25, .25)
        long, port = h(.42, .62), h(.13, .24)
        L = courbe([_horiz(a) * .022 + vec(0, 0, -.02), _horiz(a) * (.022 + port * .55) + vec(0, 0, long * .42), _horiz(a + .15) * port * .75 + vec(0, 0, long * .9), _horiz(a + .2) * port * 1.25 + vec(0, 0, long * h(.84, .99))], 5)
        tige(t, L, np.linspace(.0052, .0016, len(L)), "TigeBois" if b < 5 else "Tige", 7, (0, .6), .15)
        tube(t, [_horiz(a) * .022 + vec(0, 0, -.02), _horiz(a) * .008 + vec(0, 0, -.004), _horiz(a + 2.6) * .010 + vec(0, 0, -.016)], [.008, .009, .006], "TigeBois", 6, use=0., sale=.5)
        for i in range(1, len(L) - 1):
            k = i / (len(L) - 1)
            d = unit(L[i + 1] - L[i])
            T = repere(d)
            for _ in range(1 + i % 2):                                # aiguillons crochus
                q = h(0, TAU)
                o = cos(q) * T[0] + sin(q) * T[1]
                lame(t, L[i] + d * h(0, .02) + o * .002, o - d * .35, d, .0065, .0045, "TigeBois", (1., .5, .05), 2, 3, .8, .3, use=(k * .6, k * .6))
            for j in range(2 if i > 3 and i % 3 else 1):
                q = i * 2.4 + j * pi + h(-.4, .4)
                o = cos(q) * T[0] + sin(q) * T[1]
                if i > 5 and h() < .55:                               # petit rameau latéral, souvent fleuri
                    long2 = h(.05, .11)
                    M = np.stack([L[i], L[i] + (o * .8 + d * .5) * long2 * .55, L[i] + (o * .8 + d * .5 + vec(0, 0, .45)) * long2])
                    tige(t, M, [.0016, .0013, .0011], "Tige", 5, (.55 * k, .8 * k + .1))
                    w = .8 * k + .1
                    v = unit(M[2] - M[1])
                    feuille_rosier(t, M[1], np.cross(v, vec(0, 0, 1)) * h.signe() + v * .4 + vec(0, 0, .2), vec(0, 0, 1), h(.055, .075), 5, "LierreJeune", (w - .1, w))
                    feuille_rosier(t, M[2] - v * .004, o + vec(0, 0, -.1), vec(0, 0, 1), h(.05, .07), 5, "LierreJeune", (w, w))
                    sort = h()
                    if sort < .62 and fleurs < 17:
                        rose_simple(t, M[2] + v * .003, v + vec(0, 0, .5) + o * .5, h(.027, .034), (w, min(1, w + .05)))
                        fleurs += 1
                    elif sort < .85:                                  # bouton
                        for s in range(4):
                            lame(t, M[2], v + .18 * _horiz(s * pi / 2), _horiz(s * pi / 2), .016, .011, "FleurNacre" if s % 2 else "Tige", (.5, 1., .7, .1), 3, 3, .5, -.1, use=(w, w))
                    else:                                             # cynorhodon de l'an passé
                        tube(t, [M[2] - v * .001, M[2] + v * .006, M[2] + v * .013, M[2] + v * .016], [.002, .0062, .005, .002], "FleurAmbre", 8, use=w, sale=.5)
                else:
                    feuille_rosier(t, L[i], o + d * .35 + vec(0, 0, .1), vec(0, 0, 1) + d * .2, h(.065, .095), 7 if h() < .25 else 5, "Lierre" if k < .7 else "LierreJeune", (.55 * k, .6 * k + .1))
    return t


def brin_herbe(t, o, a, long, large, tombe, matiere="Herbe", n=5):
    h = t.h
    lame(t, o, _horiz(a, h(1.6, 4.)), _horiz(a, .2) * -1 + vec(0, 0, .3), long, large, matiere, (.75, 1., .95, .8, .5, .05), n, 3, .35, tombe, 0., 0., (0, min(1, long * 3.)), h(0, .2), biais=h(-.12, .12))


def Herbes():
    """Herbes folles du pied des murs : graminées, épis, plantain, pâquerettes."""
    t = Toile("Herbes", 853)
    h = t.h
    souches = [(-.19, .01), (-.10, -.025), (.0, .015), (.08, -.02), (.17, .012), (-.145, .025), (.045, .022), (-.05, .018)]
    for i, (x, y) in enumerate(souches):
        tube(t, [(x, y, -.015), (x, y, .012)], [.014, .007], "Tige", 7, use=0., sale=.7)
        fort = (1., .8, 1.25, .85, .95, .75, 1.05, .9)[i]
        for _ in range(int(30 * fort)):
            a = h(0, TAU)
            o = vec(x, y, 0) + _horiz(a) * h(.001, .010)
            brin_herbe(t, o, a, h(.09, .27) * fort, h(.0032, .006), h(.15, .85), "Herbe" if h() < .86 else "FeuilleMorte" if h() < .5 else "LierreJeune")
    for i in range(9):                                                # épis de graminée
        x, y = souches[i % 5]
        a, long = h(0, TAU), h(.24, .36)
        d = unit(_horiz(a) * h(.12, .4) + vec(0, 0, 1))
        L = np.stack([vec(x, y, 0) + d * long * s + _horiz(a) * .05 * s ** 3 for s in np.linspace(0, 1, 6)])
        tige(t, L, np.linspace(.0011, .0005, 6), "Herbe", 4, (0, .9))
        for e in range(11):
            k = .62 + .38 * e / 10
            c = np.array([np.interp(k, np.linspace(0, 1, 6), L[:, q]) for q in range(3)])
            o = _horiz(e * 2.4)
            lame(t, c, o * .45 + d, o, h(.010, .015), .0036, "Herbe" if i % 3 else "FeuilleMorte", (.4, 1., .6, .05), 3, 3, .6, .15, use=(k, min(1, k + .05)))
    for x, y in ((-.14, -.045), (.13, -.05)):                          # rosettes de plantain
        for i in range(8):
            a = i * 2.399
            lame(t, (x, y, .002), _horiz(a, .55), (0, 0, 1), h(.05, .085), h(.022, .03), "LierreJeune" if i % 2 else "Herbe", (.2, .3, .8, 1., .9, .55, .06), 6, 5, .2, h(.3, .6), .03, use=(0, .15), ronge=.3)
        tube(t, [(x, y, -.012), (x, y, .006)], .006, "Tige", 6, use=0., sale=.6)
    for i in range(5):
        x, y = souches[(i * 2) % 5]
        a = h(0, TAU)
        p = vec(x, y, 0) + _horiz(a) * .006
        fin = p + _horiz(a) * h(.02, .05) + vec(0, -.02, h(.07, .14))
        L = courbe([p, p * .4 + fin * .6 + vec(0, 0, .015), fin], 3)
        tige(t, L, .0009, "Tige", 4, (0, .5))
        marguerite(t, fin, unit(fin - p) + vec(0, -.5, .4), h(.010, .014), use=(.5, .55))
    for q in t.P:                                                     # le mur est derrière, à y = 0.07 : les brins s'y couchent
        q[:, 1] = np.where(q[:, 1] > .03, .03 + (q[:, 1] - .03) * .13, q[:, 1])
    return t


def coussin_mousse(t, c, rx, ry, haut, touffes, capsules=5, na=28, nr=9, feuilles=4):
    """Coussin : dôme bosselé, hérissé de petites étoiles de feuilles, quelques capsules sur leur soie."""
    h = t.h
    g = int(h(0, 1e5))
    a, r = np.meshgrid(np.arange(na) * TAU / na, np.linspace(0, 1, nr + 1)[1:])

    def surface(x, y):
        q = np.stack([x, y, x * 0], -1)
        bord = 1 + .24 * nuage(np.stack([np.cos(np.arctan2(y, x)), np.sin(np.arctan2(y, x)), x * 0 + 2], -1), 1.6, g, 2)
        d2 = (x / rx / bord) ** 2 + (y / ry / bord) ** 2
        return haut * np.clip(1 - d2, -.25, 1) ** 1. * (1 + .5 * nuage(q, 26, g + 2, 2)) + .006 * nuage(q, 60, g + 3, 2) * (d2 < 1.1) - .002, d2
    X, Y = np.cos(a) * r * rx * 1.05, np.sin(a) * r * ry * 1.05
    Z = surface(X, Y)[0]
    P = np.concatenate([np.stack([X, Y, Z], -1).reshape(-1, 3), [[0, 0, surface(np.zeros(1), np.zeros(1))[0][0]]]])
    f = []
    for i in range(na):
        j = (i + 1) % na
        f.append((nr * na, i, j, -1))
        f += [(k * na + i, (k + 1) * na + i, (k + 1) * na + j, k * na + j) for k in range(nr - 1)]
    f = np.array(f)
    uv = P[:, :2] * 4 + .3
    t.pose(P + vec(c), f, uv[np.where(f < 0, f[:, :1], f)], "Mousse", 0., .35 + .2 * nuage(P, 30, g, 2), .5)
    rang = np.arange(touffes)
    q = ((rang + .5) / touffes) ** .5
    ou = np.stack([np.cos(rang * 2.399) * q * rx * .98, np.sin(rang * 2.399) * q * ry * .98], 1)
    for (x, y), z, d2 in zip(ou, *surface(ou[:, 0], ou[:, 1])):
        if d2 > 1:
            continue
        n = unit(vec(x / rx ** 2, y / ry ** 2, .9 / haut))
        p = vec(c) + vec(x, y, z - .0015)
        pousse = h(.006, .011)
        b = h(0, TAU)
        neuf = h()
        for k in range(feuilles):
            o = _horiz(b + k * TAU / feuilles)
            lame(t, p, n * h(.9, 1.5) + o * .8, n, pousse, pousse * .42, "Mousse" if neuf < .82 else "LierreJeune", (.6, 1., .1), 2, 2, 0., h(-.2, .5), use=(0, .12), alea=.5 + .5 * neuf * h(.8, 1), sale=h(0, .10))
    for i in range(capsules):
        a_, q = h(0, TAU), h(.1, .7)
        x, y = cos(a_) * q * rx, sin(a_) * q * ry
        p = vec(c) + vec(x, y, surface(np.array([x]), np.array([y]))[0][0])
        o = _horiz(h(0, TAU))
        l = h(.018, .03)
        L = np.stack([p, p + vec(0, 0, l * .7), p + vec(0, 0, l) + o * .003, p + vec(0, 0, l - .001) + o * .007])
        tige(t, L, [.0004, .0004, .0013, .0006], "FeuilleMorte", 4, (0, .5))


def MousseA():
    t = Toile("MousseA", 857)
    coussin_mousse(t, (0, 0, 0), .075, .062, .034, 330, 6)
    return t


def MousseB():
    """Mousse couchée le long d'un joint : trois coussins soudés."""
    t = Toile("MousseB", 859)
    coussin_mousse(t, (-.062, .004, 0), .052, .034, .022, 170, 3)
    coussin_mousse(t, (.012, -.004, 0), .058, .040, .030, 210, 4)
    coussin_mousse(t, (.084, .003, 0), .038, .027, .017, 110, 2)
    return t


def MoussesToit():
    """Les coussins qui ourlent la couverture : serrés là où l'eau s'attarde (rives, égouts, noues), rares en plein pan, plus nombreux sur les versants de gauche, qui voient moins le soleil."""
    t = Toile("MoussesToit", 861)
    h = t.h
    peau = Peau(corps.Ardoises())
    for pan, R, o, graine in ((corps.LONGUE, np.eye(3), vec(0, 0, 0), 3), (corps.TRAVERSE, corps.QUART, vec(0, corps.CROISEE, 0), 8)):
        longue = pan is corps.LONGUE
        y0, y1 = pan.y0 - (.125 if longue else 0), pan.y1 + .125
        lieux = []
        for sens in (-1, 1):
            plein = 1.35 if sens < 0 else 1.
            for y, n in ([(y0, 1)] if longue else []) + [(y1, -1)]:                                # les rives
                s = h(.15, .5)
                while s < pan.long - .05:
                    lieux.append((sens, s, y + n * h(.030, .085), h(.030, .062), h(.022, .038), h(.012, .024)))
                    if h() < .45:
                        lieux.append((sens, s + h(.04, .09), y + n * h(.06, .17), h(.016, .030), h(.014, .024), h(.007, .013)))
                    s += h(.10, .62) / plein * (1.25 - .5 * s / pan.long)
            y = y0 + .1
            while y < y1 - .05:                                                                # les égouts
                lieux.append((sens, pan.long - h(.015, .075), y, h(.020, .036), h(.034, .078), h(.010, .020)))
                y += h(.12, .85) / plein
            for _ in range(int(16 * plein)):                                                      # en plein pan, dans un joint
                lieux.append((sens, h(.35, .95) * pan.long, h(y0 + .2, y1 - .2), h(.012, .028), h(.012, .022), h(.006, .011)))
        for sens, s, y, rx, ry, haut in lieux:
            (x, z), d, n = pan.pente(s, sens)
            p, N, D = R @ vec(x, y, z) + o, R @ vec(n[0], 0, n[1]), R @ vec(d[0], 0, d[1])
            p = p + vec(0, 0, float(corps.bourrelet(p[0], p[1])))
            qui, loin = peau.touche((p + N * .16)[None], N, .26)
            if qui[0] < 0 or .16 - loin[0] < .02:                                             # pas d'ardoise dessous : rien ne pousse
                continue
            s_ = Toile("s", int(h(0, 1e6)))
            coussin_mousse(s_, (0, 0, 0), rx, ry, haut, int(14 + 9000 * rx * ry), 0, 14, 4, 3)
            t.coud(s_, np.stack([D, np.cross(N, D), N], 1), p + N * (.16 - float(loin[0]) - .004))
    return t


def MoussesPierre():
    """La mousse du bas : au fond des marches là où l'on ne pose pas le pied, dans les joints de la pierre, et au pied du soubassement où l'eau rejaillit."""
    t = Toile("MoussesPierre", 863)
    h = t.h
    sol = Peau(corps.Marches())
    haut = vec(0, 0, 1)

    def pousse(x, y, z, rx, ry, epais, a=0.):
        """Un coussin sur la pierre qui se trouve vraiment là, à trois centimètres près."""
        qui, loin = sol.touche(vec(x, y, z + .05)[None], haut, .09)
        if qui[0] < 0 or loin[0] < .012:
            return
        s = Toile("s", int(h(0, 1e6)))
        coussin_mousse(s, (0, 0, 0), rx, ry, epais, int(14 + 9000 * rx * ry), 0, 14, 4, 3)
        t.coud(s, tourne(haut, a), vec(x, y, z + .05 - float(loin[0]) - .003))
    marche = -corps.SOL / 3
    for i in range(3):                                            # le coin du fond ; le milieu reste usé, on y passe
        z, y = -marche * (i + 1), -.37 - .34 * i
        demi = (2.74 + .36 * i) / 2
        for s in (-1, 1):
            x = h(.34, .50)
            while x < demi - .03:
                rx = h(.026, .074) * (.45 + .75 * x / demi)
                if i < 2:
                    pousse(s * x, y - h(.006, .022), z, rx, h(.016, .034), h(.012, .030))
                elif h() < .8:                                    # et le pied de la première marche, sur les planches
                    t_ = Toile("s", int(h(0, 1e6)))
                    coussin_mousse(t_, (0, 0, 0), rx, h(.014, .028), h(.012, .026), int(14 + 200 * rx), 0, 14, 4, 3)
                    t.coud(t_, np.eye(3), vec(s * x, y - .024 - h(.0, .010), corps.SOL - .002))
                x += h(.04, .20) * (1.6 - x / demi)
        if i == 2:
            continue
        # Les joints : la pierre y disparaît sous le regard.
        X = np.arange(-demi + .05, demi - .05, .004)
        for dy in np.arange(.05, .31, .045):
            o = np.stack([X, 0 * X + y - dy, 0 * X + z + .05], 1)
            qui, loin = sol.touche(o, haut, .09)
            creux = (qui < 0) | (loin > .085)
            for x in X[1:][creux[1:] & ~creux[:-1]]:
                if h() < .55 + .5 * abs(x) / demi:
                    s_ = Toile("s", int(h(0, 1e6)))
                    coussin_mousse(s_, (0, 0, 0), h(.008, .015), h(.018, .036), h(.007, .015), 18, 0, 12, 4, 3)
                    t.coud(s_, np.eye(3), vec(x + .004, y - dy + h(-.01, .01), z - .006))
    # Le pied du soubassement, sur les planches : serré à l'ombre et dans les angles, interrompu ailleurs.
    dehors, M, P = .36, corps.M, corps.P
    tours = [((-M - dehors, -dehors), (-1.60, -dehors), (0, -1), 1.), ((1.60, -dehors), (M - .16, -dehors), (0, -1), .85),
             ((-M - dehors, P + dehors), (-M - dehors, .15), (-1, 0), 1.2), ((M + dehors, .15), (M + dehors, P + dehors), (1, 0), .8)]
    for a, b, n, dru in tours:
        a, b, n = (np.array(q, float) for q in (a, b, n))
        long = np.linalg.norm(b - a)
        d = (b - a) / long
        s = h(.05, .3)
        while s < long - .04:
            bande = .5 + .5 * sin(s * 1.9 + M * a[0]) * sin(s * .83)
            rx, ry = h(.026, .085) * (.5 + .7 * bande), h(.018, .038)
            q = a + d * s + n * h(.004, .016)
            s_ = Toile("s", int(h(0, 1e6)))
            coussin_mousse(s_, (0, 0, 0), rx, ry, h(.012, .034), int(14 + 9000 * rx * ry), 0, 14, 4, 3)
            t.coud(s_, tourne(haut, atan2(d[1], d[0]) + h(-.15, .15)), vec(q[0], q[1], corps.SOL - .002))
            s += h(.05, .55) / dru * (1.5 - bande)
    return t


# Feuille lobée : angle depuis la pointe, rayon. Une nervure par lobe, sinus et épaules entre les deux.
def _lobee(lobes, dents, graine):
    """Contour lobé cousu autour du pétiole : chaque lobe plie le long de sa nervure. +y pointe, +x droite, +z dessus.

    lobes : [(angle, rayon, demi-largeur angulaire de l'épaule, rayon de l'épaule)] de gauche à droite ; dents : pointes en plus (érable)."""
    from toile import Hasard
    h = Hasard(graine)
    pol = lambda a, r: vec(sin(a) * r, cos(a) * r)
    P2, Z, F = [vec(0, 0)], [0.], []

    def pt(q, z):
        P2.append(q), Z.append(z)
        return len(P2) - 1
    n = len(lobes)
    sinus = []
    a0, r0 = lobes[0][:2]
    fond = pt(vec(0, -.07), .0)
    sinus.append(pt(pol(a0 - .62, r0 * .72), .05))
    for i in range(n - 1):
        (a, r, w, e), (b, q, w2, e2) = lobes[i], lobes[i + 1]
        k = r / (r + q)
        sinus.append(pt(pol(a * (1 - k) + b * k, min(e, e2) * (.74 if not dents else .5) * h(.9, 1.06)), .055))
    aN, rN = lobes[-1][:2]
    sinus.append(pt(pol(aN + .62, rN * .72), .05))
    for i, (a, r, w, e) in enumerate(lobes):
        a, r = a + h(-.05, .05), r * h(.93, 1.06)
        m, b = pt(pol(a, r * .52), -.012), pt(pol(a, r), -.02)
        s0, s1 = sinus[i], sinus[i + 1]
        if dents:                                                     # érable : deux dents par épaule
            g1, g2, g3 = pt(pol(a - w * .75, e * .84), .03), pt(pol(a - w * 1.25, e * 1.08), .02), pt(pol(a - w * .42, e * 1.18), .03)
            d1, d2, d3 = pt(pol(a + w * .75, e * .84), .03), pt(pol(a + w * 1.25, e * 1.08), .02), pt(pol(a + w * .42, e * 1.18), .03)
            F += [(0, s0, m), (s0, g1, m), (s0, g2, g1), (g1, g3, m), (g3, b, m), (b, d3, m), (d3, d1, m), (d1, s1, m), (d1, d2, s1), (s1, 0, m)]
        else:
            g, d = pt(pol(a - w, e), .04), pt(pol(a + w, e), .04)
            F += [(0, s0, m), (s0, g, m), (g, b, m), (b, d, m), (d, s1, m), (s1, 0, m)]
    F += [(0, fond, sinus[0]), (0, sinus[-1], fond)]
    P2, F = np.array(P2), np.array(F)
    # Toutes les faces regardent +z.
    A, B, C = (P2[F[:, i]] for i in range(3))
    sens = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
    F[sens < 0] = F[sens < 0][:, ::-1]
    large = np.ptp(P2[:, 0])
    U = np.stack([.5 + P2[:, 0] / large * .9, (P2[:, 1] - P2[:, 1].min()) / np.ptp(P2[:, 1])], 1)
    return P2, np.array(Z), F, U


@lru_cache(maxsize=None)
def _lierre(i):
    if i < 5:                                                         # cinq lobes, lierre de mur
        return _lobee([(-1.95, .50, .36, .38), (-.95, .74, .27, .50), (0, 1., .27, .64), (.95, .74, .27, .50), (1.95, .50, .36, .38)], False, 31 + i)
    if i < 8:                                                         # trois lobes
        return _lobee([(-1.12, .66, .40, .46), (0, 1., .33, .62), (1.12, .66, .40, .46)], False, 31 + i)
    return _lobee([(-1.35, .52, .5, .47), (0, 1., .55, .66), (1.35, .52, .5, .47)], False, 31 + i)      # presque un cœur


@lru_cache(maxsize=None)
def _erable(i):
    return _lobee([(-2.05, .55, .30, .36), (-1.0, .86, .30, .54), (0, 1., .30, .62), (1.0, .86, .30, .54), (2.05, .55, .30, .36)], True, 61 + i)


def feuille_lobee(t, G, tenue, base, direction, normale, taille, matiere, use=(0., .2), cambre=.2, tulipe=0., sale=0., alea=None, borne=None, r=.0008, tige_="Tige", elargi=1.):
    """Feuille lobée et son pétiole, d'un seul tenant. `tenue` : point d'attache sur la tige ; `base` : naissance du limbe."""
    P2, Z, F, U = G
    R = repere(direction, normale)
    q = P2 * taille * vec(elargi, 1)
    z = Z * taille - cambre * np.sign(q[:, 1]) * q[:, 1] ** 2 / taille + tulipe * q[:, 0] ** 2 / taille
    M = vec(base) - q[:, :1] * R[0] + z[:, None] * R[1] + q[:, 1:] * R[2]
    tenue, base = vec(tenue), vec(base)
    d = base - tenue
    l = np.linalg.norm(d)
    ligne = np.stack([tenue, tenue + d * .55 + R[1] * l * .10 + vec(0, 0, l * .10), base - R[1] * r])
    T = repere(d + 1e-9, R[1])
    a = np.arange(3) * TAU / 3
    an = (np.cos(a)[:, None] * T[0] + np.sin(a)[:, None] * T[1]) * r
    C = (ligne[:, None] + an[None] * vec(1.3, 1., .9)[:, None, None]).reshape(-1, 3)
    k = len(M)
    f2 = [(k + i * 3 + j, k + i * 3 + (j + 1) % 3, k + (i + 1) * 3 + (j + 1) % 3, k + (i + 1) * 3 + j) for i in range(2) for j in range(3)]
    f2 = np.array(f2)
    f2 = np.concatenate([f2[:, :3], f2[:, (0, 2, 3)]])
    M = np.concatenate([M, C])
    if borne is not None:
        M = borne(M)
    U = np.concatenate([U, np.stack([np.tile([.1, .2, .3], 3), np.repeat([.1, .3, .5], 3)], 1)])
    loin = np.concatenate([.5 + .5 * np.linalg.norm(P2, axis=1), np.repeat([0, .25, .5], 3)])
    F = np.concatenate([F, f2])
    mats = [matiere] * (len(F) - len(f2)) + [tige_] * len(f2)
    return t.pose(M, F, U[F], mats, use[0] + (use[1] - use[0]) * np.clip(loin, 0, 1), sale, alea)


def FeuillesMortes():
    """Une douzaine de feuilles tombées : érables de la rue, sauge, charme. Chacune repose au sol par deux ou trois pointes."""
    t = Toile("FeuillesMortes", 877)
    h = t.h
    for i in range(13):
        q = ((i + .6) / 13) ** .5 * .46
        x, y, a = cos(i * 2.399 + .4) * q, sin(i * 2.399 + .4) * q * .9, h(0, TAU)
        d = _horiz(a)
        mat = "FeuilleMorte" if h() < .8 else "FleurAmbre"
        if i % 4 == 3:
            l = h(.05, .075)
            lame(t, (x, y, .006), d, _horiz(a + 1.5, 3), l, l * .5, mat, (.06, .08, .6, .95, 1., .8, .45, .05), 8, 5, h(.25, .6), h(-.45, -.1), .05, .05, (0, .5), h(0, .3), ronge=.5)
        else:
            l = h(.042, .066)
            dos = h() < .3
            n = vec(h(-.15, .15), h(-.15, .15), -1 if dos else 1)
            base = vec(x, y, .0)
            feuille_lobee(t, _erable(i % 5), base - d * l * h(.7, 1.) + vec(0, 0, .0), base, d, n, l, mat, (0, .5), h(.05, .35) * (-1 if not dos else 1), h(.1, .5) * (1 if not dos else -1), h(0, .35), tige_="TigeBois", r=.0009)
        P = t.P[-1]
        P[:, 2] += .0012 - P[:, 2].min()
    return t


# -- lierre -----------------------------------------------------------------------------------
STADES = ((.29, .13), (.98, .34), (1.75, .54), (2.50, .68), (3.21, .75))      # hauteur et demi-largeur de la ramure


def _portee(x, z, s):
    """Vrai là où le lierre du stade s peut aller : silhouette en flammes, resserrée au pied."""
    H, W = STADES[s]
    k = np.clip(z / H, 0, 1)
    forme = np.interp(k, (0, .12, .35, .62, .82, 1), (.42, .55, .86, 1., .78, .22))
    dec = .16 * bruit(np.stack([z * 2.1, x * 0 + s * 0, x * 0 + np.sign(x)], -1), 1., 5)
    haut = H * (1 - .20 * np.abs(bruit(np.stack([x * 3.1, x * 0 + 7, x * 0], -1), 1., 9)) * (s > 0))
    return (np.abs(x - .05 * np.sin(z * 2.2) * W) < W * (forme + dec)) & (z < haut)


@lru_cache(maxsize=1)
def _pousse():
    """Croissance commune à tous les stades : des bourgeons qui vont vers la place libre. Les nœuds d'un stade précèdent ceux du suivant."""
    from toile import Hasard
    h = Hasard(907)
    A = []
    G = {}
    for _ in range(9000):                                             # places libres, jamais à moins de 6 cm l'une de l'autre
        q = vec(h(-.82, .82), h(.05, 3.23))
        c = (int(q[0] // .062), int(q[1] // .062))
        if any(np.hypot(*(q - v)) < .062 for i in (-1, 0, 1) for j in (-1, 0, 1) for v in G.get((c[0] + i, c[1] + j), ())):
            continue
        G.setdefault(c, []).append(q)
        A.append(q)
    A = np.array(A)
    stade = np.full(len(A), 9)
    for s in range(4, -1, -1):
        stade[_portee(A[:, 0], A[:, 1], s)] = s
    A, stade = A[stade < 9], stade[stade < 9]
    N = [vec(-.045, -.03), vec(.012, -.03), vec(.062, -.03)]
    pere, ne = [-1, -1, -1], [0., 0., 0.]
    loin = np.full(len(A), 9.)
    pres = np.zeros(len(A), int)
    libre = np.ones(len(A), bool)

    def compte(i):
        d = np.linalg.norm(A - N[i], axis=1)
        m = d < loin
        loin[m], pres[m] = d[m], i
        libre[loin < .05] = False
    for i in range(3):
        compte(i)
    PAS = .034
    for s in range(5):
        debut, tour_ = len(N), 0
        tours = []
        while tour_ < 260:
            actif = libre & (stade <= s) & (loin < (.34 if s else .5))
            if not actif.any():
                break
            neufs = []
            for i in np.unique(pres[actif]):
                moi = actif & (pres == i)
                v = unit(A[moi] - N[i]).mean(0)
                q = N[i] + PAS * unit(unit(v + 1e-9) + vec(h(-.28, .28), .30 + h(-.15, .15)))
                if min(np.hypot(*(q - N[j])) for j in range(max(0, 0), len(N))) < PAS * .55 or abs(q[0]) > .79:
                    libre[moi & (loin < .11)] = False
                    if not (moi & libre).any():
                        continue
                    plus = np.flatnonzero(moi & libre)[0]
                    q = N[i] + PAS * unit(A[plus] - N[i])
                    libre[plus] = False
                neufs.append((i, q))
            for i, q in neufs:
                N.append(q), pere.append(int(i)), ne.append(0.)
                tours.append(tour_)
                compte(len(N) - 1)
            tour_ += 1
        for k, r in enumerate(tours):
            ne[debut + k] = s - 1 + (r + 1) / (tour_ + 1)
    return np.array(N), np.array(pere), np.array(ne)


@lru_cache(maxsize=1)
def _feuillage():
    """Feuilles du lierre adulte, chacune avec son nœud et sa date : un stade n'en montre que les premières."""
    from toile import Hasard
    h = Hasard(911)
    N, pere, ne = _pousse()
    out, place = [], {}
    for i in np.argsort(ne, kind="stable"):
        if pere[i] < 0 or N[i][1] < .02:
            continue
        v = unit(N[i] - N[pere[i]])
        for j in range(2):
            cote = (1 if (i + j) % 2 else -1)
            dv = vec(v[1] * cote, -v[0] * cote)
            l = h(.020, .060)
            b = N[i] + dv * l * .7 + vec(h(-.012, .012), h(-.004, .02))
            c = (int(b[0] // .05), int(b[1] // .05))
            serre = sum(np.hypot(*(b - q)) < .031 for a in (-1, 0, 1) for k in (-1, 0, 1) for q in place.get((c[0] + a, c[1] + k), ()))
            if serre > (1 if j == 0 or (i * 5) % 3 == 0 else 0):
                continue
            place.setdefault(c, []).append(b)
            out.append(dict(n=int(i), base=b, sort=h(.022, .088), cote=cote, taille=h(.036, .064), forme=int(h(0, 9.99)), penche=h(-.5, .5), leve=h(-.1, .55), tourne=h(-.35, .35), alea=h(), sale=h(0, .35), age=float(ne[i]) + h(0, .25) * (j == 1), fane=h() < .007, cambre=h(.08, .42)))
    return out


def motte(t, c, rx, ry, haut, mur=True, matiere="Terre", cailloux=7):
    """Petite butte de terre, coupée net par le mur si besoin."""
    h = t.h
    g = int(h(0, 1e5))
    na, nr = (22, 9) if mur else (34, 9)
    a = np.linspace(pi, TAU, na + 1) if mur else np.linspace(0, TAU, na + 1)
    r = np.linspace(0, 1, nr + 1)
    R_, A_ = np.meshgrid(r, a, indexing="ij")
    bord = 1 + .14 * nuage(np.stack([np.cos(A_), np.sin(A_), A_ * 0], -1), 2, g, 2)
    X, Y = np.cos(A_) * R_ * rx * bord, np.sin(A_) * R_ * ry * bord
    Z = haut * (1 - R_ ** 2) ** .8 + .008 * nuage(np.stack([X, Y, X * 0], -1), 34, g, 3) * (1 - R_ ** 4) * 1.5 - .012 * R_ ** 6
    P = np.stack([X, Y, Z], -1)
    t.peau((P + vec(c))[:, ::-1], matiere, ferme=False, use=.2, sale=.15, u=np.linspace(0, rx * 2.6, na + 1), v=r * ry)
    for _ in range(cailloux):
        a_, q = h(pi * 1.06, TAU * .97) if mur else h(0, TAU), h(.3, .88)
        p = vec(c) + vec(cos(a_) * q * rx, sin(a_) * q * ry, haut * (1 - q * q) ** .8 - .002)
        bloc(t, p, (h(.010, .024), h(.010, .020), h(.008, .013)), "CalcaireUse", tourne((0, 0, 1), h(0, 6)), .005, .003, .002, .5, .4, .3)


def Lierre(stade=4):
    """Lierre de mur. Le plan du mur est y = 0 ; chaque stade contient le précédent, à la même place, en plus vieux."""
    t = Toile(f"Lierre{stade}", 921)
    h = t.h
    N, pere, ne = _pousse()
    vu = ne <= stade + 1e-9
    k = int(vu.sum())
    enfants = [[] for _ in range(k)]
    for i in range(k):
        if pere[i] >= 0:
            enfants[pere[i]].append(i)
    bouts = np.zeros(k)
    for i in range(k - 1, -1, -1):
        bouts[i] = max(1, sum(bouts[j] for j in enfants[i]))
    age = stade - ne[:k]
    r = .00125 * np.clip(bouts, 1, None) ** .47 * (1 + .22 * np.clip(age, 0, 4))
    r = np.minimum(r, .0135)
    hauteur = np.zeros(k)                                             # nombre de nœuds jusqu'au bourgeon le plus proche, vers le haut
    for i in range(k - 1, -1, -1):
        hauteur[i] = 1 + max((hauteur[j] for j in enfants[i]), default=-1)
    W = np.stack([N[:k, 0] * 7, N[:k, 1] * 7, N[:k, 0] * 0], 1)
    P = np.stack([N[:k, 0] + .012 * bruit(W, 1, 3), -(r * .9 + .002 + .004 * (1 + bruit(W, 2.3, 4))) - .009 * np.clip(2 - hauteur, 0, 2) * (N[:k, 1] > .05), N[:k, 1] + .009 * bruit(W, 1, 5)], 1)
    sol = N[:k, 1] < .06
    P[sol, 1] -= .018
    motte(t, (0, 0, -.004), .19, .125, .042)
    # Tuteur du premier printemps, resté en place.
    tige(t, [(.004, -.040, -.03), (.000, -.026, .16), (-.004, -.012, .335)], [.0042, .0040, .0034], "TigeBois", 7, (0, 0), .2)
    a = np.linspace(0, TAU * 1.8, 20)
    tube(t, np.stack([.000 + np.cos(a) * .0062, -.0235 + np.sin(a) * .0062, .172 + a * .0006], 1), .0011, "Corde", 5)
    depart = [(i, -1) for i in range(3)]
    while depart:
        i, p = depart.pop()
        ligne = [p, i] if p >= 0 else [i]
        while enfants[ligne[-1]]:
            suite = sorted(enfants[ligne[-1]], key=lambda j: (-bouts[j], j))
            depart += [(j, ligne[-1]) for j in suite[1:]]
            ligne.append(suite[0])
        if len(ligne) < 2:
            continue
        L, R = P[ligne], r[ligne].copy()
        if p >= 0:
            R[0] = R[1]
        R[-1] *= .6
        gros = R.max()
        c = 8 if gros > .006 else 6 if gros > .0026 else 4
        nœud = R * (1 + .10 * np.sin(np.arange(len(R)) * 2.1))
        ecorce = [("TigeBois" if (R[q] + R[q + 1]) / 2 > .0019 else "Tige") for q in range(len(R) - 1)]
        vent = np.repeat(np.clip(.05 * np.clip(3 - hauteur[ligne], 0, 3), 0, .15), c)
        tube(t, L, nœud, [m for m in ecorce for _ in range(c)], c, (False, False), use=vent, sale=.12)
        for q in ligne[1:]:                                           # crampons : le lierre mord le mur
            if r[q] > .0022 and (q * 7) % 5 < 2:
                for z in (-1, 1):
                    b = P[q] + vec(z * r[q] * .5, 0, 0)
                    lame(t, b, vec(z * .9, .5, h(-.3, .3)), (0, -1, 0), r[q] + .007, .0022, "TigeBois", (1., .6, .2), 2, 2, 0, -.3, use=(0, 0), sale=.3, borne=lambda M: np.minimum(M, vec(9, -.0004, 9)))
    mur = lambda M: np.minimum(M, vec(9, -.0025, 9))
    for f in _feuillage():
        i = f["n"]
        if i >= k or f["age"] > stade:
            continue
        vie = stade - f["age"]
        if r[i] > .0052 and (i * 13 + f["forme"]) % 10 < 6 + 3 * (r[i] > .008):
            continue                                                  # le vieux bois se dégarnit
        mur_ = min(1., .42 + 1.1 * vie) * (.80 if hauteur[i] < 2 else 1)
        jeune = vie < .34 and hauteur[i] < 7
        taille = f["taille"] * mur_ * (1.1 if i % 11 == 0 else 1)
        sort = f["sort"] * (.35 + .65 * mur_)
        q = P[i] + vec(0, 0, 0)
        base = vec(q[0] + (f["base"][0] - N[i][0]) * mur_, min(q[1] - .008, -sort), q[2] + (f["base"][1] - N[i][1]) * mur_ + .01)
        d = vec(f["cote"] * .62 + f["penche"] * .8, -.10 - .25 * f["leve"], -1 + .35 * f["leve"])
        n = vec(f["tourne"] + .18 * f["cote"], -1, .30 + .4 * f["leve"])
        mat = "FeuilleMorte" if f["fane"] and vie > 1 else "LierreJeune" if jeune else "Lierre"
        feuille_lobee(t, _lierre(f["forme"]), q, base, d, n, taille, mat, (.05, .55 if hauteur[i] > 2 else .8), f["cambre"], -.12 + .25 * f["leve"], f["sale"] * min(1, vie * .5) + (.35 if mat == "FeuilleMorte" else 0), f["alea"], mur, .0007 + .0003 * mur_, elargi=.92 + .2 * f["alea"])
    return t


def guirlande(t, points, grand=.04, pas=.028, borne=None, use=(0., 1.), jeune=.4):
    """Lierre qui retombe : tige souple et feuilles alternées."""
    h = t.h
    L = courbe(points, 6)
    tige(t, L, np.linspace(.0021, .0009, len(L)), "Tige", 5, use)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(L[1:] - L[:-1], axis=1))])
    n = max(3, int(s[-1] / pas))
    for i in range(1, n + 1):
        k = i / n
        c = np.array([np.interp(k * s[-1], s, L[:, q]) for q in range(3)])
        cote = 1 if i % 2 else -1
        w = use[0] + (use[1] - use[0]) * k
        taille = grand * (1.1 - .6 * k) * h(.8, 1.15)
        base = c + vec(cote * h(.012, .03), -h(.008, .03), h(-.006, .012))
        feuille_lobee(t, _lierre(int(h(0, 7.99))), c, base, vec(cote * .6 + h(-.3, .3), -.25, -1), vec(cote * .25 + h(-.2, .2), -1, .45), taille, "LierreJeune" if k > 1 - jeune * h(.6, 1.2) else "Lierre", (w, min(1, w + .12)), h(.1, .4), 0., h(0, .2), None, borne)


# -- bois cintré, fer, poterie -------------------------------------------------------------------
def douelles(t, rayon, z0, z1, n, e, matiere="Chene", nz=9, sale=None, graine_bosse=.0016, courte=None):
    """Tonnellerie : douves inégales, rives abattues, joints vrais. rayon(z) : rayon dehors."""
    h = t.h
    parts = np.cumsum([0] + [h(.8, 1.22) for _ in range(n)])
    parts = parts / parts[-1] * TAU
    for i in range(n):
        a0, a1 = parts[i], parts[i + 1]
        haut = z1 + h(-.003, .003) - (courte[1] if courte and courte[0] == i else 0)
        zs = np.linspace(z0, haut, nz)
        zs = np.concatenate([[z0, z0 + .004], zs[1:-1], [haut - .006, haut]])
        A, U, S = [], [], []
        g, b = .0008, .0032
        bosse = h(-1, 1) * graine_bosse
        for j, z in enumerate(zs):
            r = rayon(z)
            fin = j in (0, len(zs) - 1)
            ro = r + bosse + .0008 * sin(z * 31 + i) - (.004 if fin else 0)
            ri = r - e + (.003 if fin else 0)
            ang = [a0 + g / r, a0 + (g + b) / r, (a0 * 2 + a1) / 3, (a0 + 2 * a1) / 3, a1 - (g + b) / r, a1 - g / r, a1 - g / r, (a0 + a1) / 2, a0 + g / r]
            ray = [ro - .0022, ro, ro + .0006, ro + .0006, ro, ro - .0022, ri, ri, ri]
            A.append([(cos(a) * q, sin(a) * q, z) for a, q in zip(ang, ray)])
            fort = .85 if fin or j in (1, len(zs) - 2) else .45
            U.append([fort * .8, fort * 1.1, .16, .16, fort * 1.1, fort * .8, .1, .1, .1])
            s = sale(z, (a0 + a1) / 2) if sale else 0.
            S.append([min(1, s + .45), s, s, s, s, min(1, s + .45), min(1, s + .3), min(1, s + .3), min(1, s + .3)])
        t.peau(np.array(A), matiere, bout="BoisBout", use=np.array(U).ravel(), sale=np.array(S).ravel())
    return parts


def cercle(t, rayon, z, haut=.034, e=.0032, matiere="Fer", cotes=48, rivets=2, a0=0., rouille=.25):
    """Cercle de fer posé à chaud : il suit la pente des douves, ses bouts se recouvrent sous deux rivets."""
    g = int(t.h(0, 1e5))

    def bande(a, plus, e):
        A = []
        for q in a:
            d = vec(cos(q), sin(q), 0)
            o = z + .0016 * sin(q * 2 + g) + .0012 * sin(q * 5)
            r0, r1 = rayon(o - haut / 2) + plus, rayon(o + haut / 2) + plus
            c = e * .4
            A.append([d * (r0 - .0025) + vec(0, 0, o - haut / 2), d * (r0 + e - c) + vec(0, 0, o - haut / 2), d * (r0 + e) + vec(0, 0, o - haut / 2 + c * 1.5), d * (r1 + e) + vec(0, 0, o + haut / 2 - c * 1.5), d * (r1 + e - c) + vec(0, 0, o + haut / 2), d * (r1 - .0025) + vec(0, 0, o + haut / 2)])
        return np.array(A)[:, ::-1]
    A = bande(np.linspace(0, TAU, cotes + 1), .0006, e)
    bord = np.tile([.2, .9, .6, .6, .9, .2], cotes + 1) * .8
    t.peau(A, matiere, bouts=(False, False), use=bord, sale=rouille * np.clip(.7 + 1.5 * nuage(A.reshape(-1, 3), 9, g, 3), 0, 1.6))
    l = .075 / rayon(z)
    B = bande(np.linspace(a0 - l / 2, a0 + l / 2, 6), .0006 + e * .85, e)
    t.peau(B, matiere, use=np.tile([.2, .9, .6, .6, .9, .2], 6) * .9, sale=rouille)
    for i in range(rivets):
        a = a0 + (i - (rivets - 1) / 2) * l * .5
        clou(t, vec(cos(a), sin(a), 0) * (rayon(z) + 2 * e) + vec(0, 0, z), (cos(a), sin(a), 0), .0065, matiere)


def etoile(t, c, normale, haut, r, e=.005, matiere="Laiton", sale=.3):
    """Étoile de compas à huit branches, en relief à facettes."""
    R = repere(normale, haut)
    a = np.arange(16) * TAU / 16 + TAU / 4
    rr = np.where(np.arange(16) % 4 == 0, r, np.where(np.arange(16) % 4 == 2, r * .58, r * .25))
    plat = np.stack([np.cos(a) * rr, np.sin(a) * rr], 1)
    creux = np.arange(16) % 2 == 1
    P = np.concatenate([np.c_[plat, np.full(16, -.002)], np.c_[plat, np.where(creux, e * .28, e * .32)], [[0, 0, e]]])
    i, j = np.arange(16), (np.arange(16) + 1) % 16
    f = np.concatenate([np.stack([i, j, j + 16, i + 16], 1), np.stack([i + 16, j + 16, np.full(16, 32), -np.ones(16, int)], 1)])
    uv = P[:, :2] + .3
    return t.pose(vec(c) + P @ R, f, uv[np.where(f < 0, f[:, :1], f)], matiere, np.r_[np.full(16, .2), np.full(16, .7), .9], sale, lisse=False)


def potier(t, profil, matiere, cotes=44, eclats=(), use=None, sale=None, tors=None, ondule=.006, centre=(0, 0, 0)):
    """Pot tourné à la main : profil dehors puis dedans, éclats au bord. Le premier point ferme le pied."""
    P = np.asarray(profil, float)
    g = int(t.h(0, 1e5))
    a = np.arange(cotes) * TAU / cotes
    A = np.stack([P[:, :1] * np.cos(a), P[:, :1] * np.sin(a), np.repeat(P[:, 1:], cotes, 1)], 2)
    A[..., :2] *= 1 + ondule * nuage(A * vec(1, 1, .6), 5, g, 2)[..., None]
    top = P[:, 1].max()
    U = np.full(A.shape[:2], .2) + .25 * nuage(A, 9, g + 1, 3)
    S = np.zeros(A.shape[:2])
    if tors is not None:
        A = tors(A, a)
    for q, large, prof in eclats:
        d = np.abs(np.angle(np.exp(1j * (a - q)))) / large
        k = np.clip(1 - d ** 2, 0, 1)[None] * np.clip((A[..., 2] - (top - prof * 1.5)) / (prof * 1.5), 0, 1)
        k = k * (1 + .35 * np.sin(a * 23 + q)[None])
        A[..., 2] -= prof * k
        U = np.maximum(U, np.clip(k * 2.4, 0, 1))
    bord = A[..., 2] > top - .004
    U = np.where(bord, np.maximum(U, .55), U)
    if use is not None:
        U = np.maximum(U, use(A))
    if sale is not None:
        S = np.clip(sale(A), 0, 1)
    pas = np.concatenate([[0], np.cumsum(np.linalg.norm(P[1:] - P[:-1], axis=1))])
    fin = P[-1, 0] > 1e-6
    t.peau(A + vec(centre), matiere, u=np.arange(cotes + 1) * P[:, 0].max() * TAU / cotes, v=pas, bouts=(True, fin), use=U.ravel(), sale=S.ravel())
    return A


def croute(t, rayon, z0, z1, hauteur, matiere, na=96, nz=26, use=.1, sale=0., centre=(0, 0, 0)):
    """Dépôt ou glaçure : une peau qui passe sous la surface là où `hauteur` est négative ; le contour est donc naturel."""
    a = np.arange(na) * TAU / na
    z = np.linspace(z0, z1, nz)
    A, Z = np.meshgrid(a, z)
    R = np.array([rayon(q) for q in z])[:, None]
    X = np.stack([np.cos(A) * R, np.sin(A) * R, Z], -1)
    d = hauteur(A, Z, X)
    P = np.stack([np.cos(A) * (R + d), np.sin(A) * (R + d), Z], -1).reshape(-1, 3)
    i, j = (q.ravel() for q in np.meshgrid(np.arange(nz - 1), np.arange(na), indexing="ij"))
    f = np.stack([i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j], 1)
    ok = (d.ravel()[f] > 0).any(1)
    f = f[ok]
    if not len(f):
        return t
    vus, inv = np.unique(f, return_inverse=True)
    rm = rayon((z0 + z1) / 2)
    uu = np.stack([j, j + 1, j + 1, j], 1)[ok] * TAU / na * rm
    vv = np.stack([z[i], z[i], z[i + 1], z[i + 1]], 1)[ok]
    return t.pose(P[vus] + vec(centre), inv.reshape(f.shape), np.stack([uu, vv], -1), matiere, use, sale)


def rayon_de(profil, sommet):
    """Rayon dehors d'un profil, lu en hauteur, jusqu'au point `sommet`."""
    P = np.asarray(profil[:sommet], float)
    o = np.argsort(P[:, 1], kind="stable")
    return lambda z: float(np.interp(z, P[o, 1], P[o, 0]))


def terre_ronde(t, c, r, haut=.012, debris=5, cotes=26):
    """Terre d'un pot, plus basse au bord, avec quelques mottes et graviers."""
    h = t.h
    g = int(h(0, 1e5))
    a = np.arange(cotes) * TAU / cotes
    k = np.linspace(1, 0.04, 8)
    A = np.stack([np.stack([np.cos(a) * r * q, np.sin(a) * r * q, a * 0], 1) for q in k])
    A[..., 2] = haut * (1 - k[:, None] ** 3) + .010 * nuage(A, 38, g, 3) * np.clip(1.4 - k[:, None], 0, 1) * 1.4
    t.peau(A + vec(c), "Terre", use=.25, sale=.2, bouts=(False, True))
    for _ in range(debris):
        b, q = h(0, TAU), h(.2, .85) * r
        bloc(t, vec(c) + vec(cos(b) * q, sin(b) * q, haut * .8), (h(.008, .018), h(.008, .016), h(.006, .011)), "Terre" if h() < .6 else "CalcaireUse", tourne((0, 0, 1), h(0, 6)), .004, .002, .001, .5, .4, .2)


# -- pots ------------------------------------------------------------------------------------------
P_A = [(.098, 0), (.102, .004), (.108, .05), (.121, .13), (.132, .205), (.135, .226), (.149, .231), (.153, .238), (.156, .275), (.155, .291), (.150, .298), (.142, .300), (.135, .296), (.131, .27), (.125, .21), (.112, .12), (.096, .03), (.02, .024)]
P_B = [(.085, 0), (.090, .004), (.092, .020), (.104, .07), (.132, .15), (.150, .225), (.152, .285), (.139, .345), (.116, .385), (.107, .400), (.110, .412), (.124, .421), (.130, .428), (.127, .435), (.118, .436), (.106, .425), (.097, .402), (.108, .375), (.135, .30), (.136, .20), (.110, .09), (.03, .03)]
P_C = [(.116, 0), (.122, .004), (.124, .016), (.116, .026), (.137, .06), (.168, .125), (.188, .195), (.193, .215), (.207, .222), (.211, .232), (.208, .243), (.199, .249), (.186, .246), (.178, .225), (.160, .13), (.130, .05), (.03, .038)]


def _calcaire(t, A, rang0, rang1, centre=(0, 0, 0), seuil=.10, large=1, maille=.0050, sale=.42):
    """Voile laissé par l'eau d'arrosage : il remonte du pied. Il est tendu sur les facettes mêmes du pot, à un demi-millimètre."""
    g = int(t.h(0, 1e5))
    k = A.shape[1]
    lignes = []
    for i in range(rang0, rang1):
        n = max(1, int(np.ceil(np.linalg.norm(A[i + 1, 0] - A[i, 0]) / maille)))
        lignes += [A[i] + (A[i + 1] - A[i]) * q / n for q in range(n)]
    B = np.array(lignes + [A[rang1]])
    B = np.stack([B * (1 - q / large) + np.roll(B, -1, 1) * q / large for q in range(large)], 2).reshape(len(B), k * large, 3)
    z = (B[..., 2] - B[0, 0, 2]) / max(1e-6, B[-1, 0, 2] - B[0, 0, 2])
    v = nuage(B * vec(1, 1, .5), 15, g, 4) + .55 * nuage(B, 95, g + 7, 2) - seuil - .55 * z
    d = np.clip(v * .0016, -.0009, .00055)
    P = (B * (1 + d / np.hypot(B[..., 0], B[..., 1]))[..., None]).reshape(-1, 3)
    m = k * large
    i, j = (q.ravel() for q in np.meshgrid(np.arange(len(B) - 1), np.arange(m), indexing="ij"))
    F = np.stack([i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j], 1)
    ok = (d.ravel()[F] > 0).any(1)
    F = F[ok]
    vus, inv = np.unique(F, return_inverse=True)
    u = np.stack([j, j + 1, j + 1, j], 1)[ok] * TAU / m * .13
    return t.pose(P[vus] + vec(centre), inv.reshape(F.shape), np.stack([u, P[F][..., 2]], -1), "Enduit", .1, sale)


def _pot_a(t, c=(0, 0, 0), terre=.262):
    h = t.h
    c = vec(c)

    def doigts(A, a):                                                 # cordon pincé au pouce, sous la lèvre
        k = np.exp(-((A[..., 2] - .256) / .013) ** 2) * (np.hypot(A[..., 0], A[..., 1]) > .145)
        A[..., :2] *= 1 + (.030 * np.abs(np.sin(a * 13)) ** .7)[None, :, None] * k[..., None] - .012 * k[..., None]
        return A
    fin = [P_A[i] for i in range(len(P_A))]
    fin[7:9] = [(.153, .238), (.154, .247), (.155, .256), (.155, .266), (.156, .277)]
    A = potier(t, fin, "TerreCuite", 78, [(4.2, .20, .017), (1.1, .12, .010), (5.5, .07, .006)], sale=lambda A: .5 * np.clip(1 - A[..., 2] / .05, 0, 1) + .35 * (np.abs(A[..., 2] - .228) < .004), tors=doigts, centre=c)
    R = rayon_de(P_A, 6)
    _calcaire(t, A, 1, 4, c)
    # Trois filets tracés au peigne pendant que le pot tournait.
    for z in (.150, .158, .166):
        b = np.linspace(0, TAU, 49)[:-1]
        tube(t, np.stack([np.cos(b) * (R(z) + .0002), np.sin(b) * (R(z) + .0002), z + .0012 * np.sin(b * 3 + z * 90)], 1) + c, .0015, "TerreCuite", 5, ferme=True, use=.55, sale=.2)
    terre_ronde(t, c + vec(0, 0, terre), .1265)
    return .262


def _pot_b(t, c=(0, 0, 0), terre=.398):
    h = t.h
    c = vec(c)
    potier(t, P_B, "TerreCuite", 52, [(3.9, .16, .012)], sale=lambda A: .6 * np.clip(1 - A[..., 2] / .03, 0, 1), centre=c)
    R = rayon_de(P_B, 13)
    g = int(h(0, 1e5))

    def glacure(A, Z, X):                                             # le vert coule en larmes et s'arrête avant le pied
        larme = np.stack([np.cos(A) * 2.4, np.sin(A) * 2.4, A * 0], -1)
        bas = .070 + .034 * nuage(larme, 1.5, g, 2) - .030 * np.clip(nuage(larme, 3.4, g + 3, 2) * 3 - .5, 0, 1)
        return np.clip((Z - bas) * .16, -.004, .0017) + .0009 * np.exp(-((Z - bas - .012) / .007) ** 2)
    croute(t, R, .012, .4275, glacure, "Gres", 88, 38, .12, 0., c)
    # Lèvre émaillée, éclatée au même endroit que la terre.
    a = np.arange(52) * TAU / 52
    e = np.clip(1 - (np.abs(np.angle(np.exp(1j * (a - 3.9)))) / .20) ** 2, 0, 1) * .016
    L = np.array([[(cos(q) * r, sin(q) * r, z - k) for q, k in zip(a, e)] for r, z in ((.1315, .427), (.1290, .4365), (.1185, .4378), (.1045, .4262), (.0960, .404))])
    t.peau(L + c, "Gres", bouts=(False, False), use=.35, sale=.05)
    for s in (-1, 1):                                                 # deux anses collées à la barbotine, avec leur pastille au pouce
        L = courbe([(s * .112, 0, .382), (s * .158, 0, .392), (s * .186, 0, .345), (s * .176, 0, .285), (s * .150, 0, .262)], 6)
        tube(t, L + c, np.interp(np.linspace(0, 1, len(L)), (0, .15, .8, 1), (1.25, 1, .95, 1.5)), "Gres", plat=(.026, .013), haut=(0, 0, 1), use=.55)
        bloc(t, c + vec(s * .1515, 0, .257), (.012, .032, .026), "Gres", None, .0055, .0, .001, .5, .4)
    terre_ronde(t, c + vec(0, 0, terre), .0985, .008, 3)
    return terre


def _pot_c(t, c=(0, 0, 0), terre=.212):
    """Jatte large, fendue un hiver et recousue de trois agrafes de fer."""
    h = t.h
    c = vec(c)
    A = potier(t, P_C, "TerreCuite", 64, [(5.05, .10, .011), (2.2, .16, .008)], sale=lambda A: .6 * np.clip(1 - A[..., 2] / .035, 0, 1) + .3 * (np.abs(A[..., 2] - .219) < .005), centre=c)
    R = rayon_de(P_C, 8)
    g = int(h(0, 1e5))

    def engobe(A, Z, X):                                              # lait de terre claire versé du haut
        bas = .150 + .020 * np.sin(A * 9 + 2 * np.sin(A * 2)) + .020 * nuage(np.stack([np.cos(A) * 3, np.sin(A) * 3, A * 0], -1), 1.6, g, 2)
        return np.clip((Z - bas) * .14, -.004, .0012) + .0008 * nuage(X, 40, g, 2)
    croute(t, R, .09, .2135, engobe, "Faience", 128, 30, .3, .05, c)
    for z, n in ((.082, 15), (.090, 15)):                              # deux vagues tracées à l'ébauchoir
        b = np.linspace(0, TAU, 121)[:-1]
        zz = z + .006 * np.sin(b * n)
        tube(t, np.stack([np.cos(b) * (np.array([R(q) for q in zz]) + .0003), np.sin(b) * (np.array([R(q) for q in zz]) + .0003), zz], 1) + c, .0015, "TerreCuite", 4, ferme=True, use=.6, sale=.25)
    fis = []
    for i, z in enumerate(np.linspace(.236, .05, 13)):
        q = 5.05 + .035 * sin(i * 1.9) + .012 * i * .5
        r_ = R(z) if z < .215 else .2085
        fis.append(vec(cos(q) * (r_ + .0011), sin(q) * (r_ + .0011), z))
    tube(t, np.array(fis) + c, np.linspace(.0013, .0005, 13), SOMBRE, 5, use=0., sale=1)
    for i in (2, 5, 8):
        p = fis[i]
        q = math.atan2(p[1], p[0])
        k = vec(-sin(q), cos(q), .12)
        o = vec(cos(q), sin(q), 0)
        W = [p - k * .019 - o * .006, p - k * .018 + o * .0022, p - k * .009 + o * .0034, p + k * .009 + o * .0034, p + k * .018 + o * .0022, p + k * .019 - o * .006]
        tube(t, np.array(W) + c, .0021, "Fer", 7, use=.6, sale=.35)
    _calcaire(t, A, 1, 5, c, .05)
    terre_ronde(t, c + vec(0, 0, terre), .172, .010, 7, 34)
    return terre


def PotA():
    t = Toile("PotA", 941)
    _pot_a(t)
    t.volume((0, 0, .15), (.27, .27, .30))
    return t.ancre("terre", (0, 0, .270))


def PotB():
    t = Toile("PotB", 947)
    _pot_b(t)
    t.volume((0, 0, .218), (.27, .27, .436))
    return t.ancre("terre", (0, 0, .404))


def PotC():
    t = Toile("PotC", 953)
    _pot_c(t)
    t.volume((0, 0, .125), (.36, .36, .25))
    return t.ancre("terre", (0, 0, .220))


def PotPlanteA():
    """Le pot au cordon, avec sa lavande."""
    t = Toile("PotPlanteA", 967)
    _pot_a(t)
    touffe_lavande(t, (0, 0, .268), .19, .25, 52, 46, -.018)
    coussin = Toile("m", 3)
    coussin_mousse(coussin, (0, 0, 0), .026, .020, .010, 46, 1)
    t.coud(coussin, None, (-.072, -.072, .262))
    t.volume((0, 0, .15), (.27, .27, .30))
    return t


def PotPlanteB():
    """La jatte recousue : jeune sauge, pâquerettes et un brin de lierre qui déborde."""
    t = Toile("PotPlanteB", 971)
    h = t.h
    _pot_c(t)
    touffe_sauge(t, (.02, .03, .218), .16, .21, 5, 3, .056, 5, .14, 6, 6, tendre=.5)
    for i in range(7):
        a = 3.6 + i * .42
        p = _horiz(a) * h(.10, .14) + vec(0, 0, .212)
        for k in range(4):
            lame(t, p, _horiz(k * 1.6 + i, .8), (0, 0, 1), h(.03, .045), .013, "Herbe", (.2, .4, .9, 1., .6, .1), 4, 3, .2, .5, 0, .08, (0, .25))
        fin = p + _horiz(a + h(-.4, .4)) * h(.02, .05) + vec(0, 0, h(.06, .11))
        tige(t, courbe([p - vec(0, 0, .01), p * .5 + fin * .5 + vec(0, 0, .012), fin], 3), .0010, "Tige", 4, (0, .6))
        marguerite(t, fin, _horiz(a) * .6 + vec(0, 0, 1), h(.013, .018), use=(.6, .7))
    dehors = lambda M: M
    for a, l in ((4.15, .17), (5.5, .11), (2.75, .13)):
        o = _horiz(a)
        b = _horiz(a + .12)
        guirlande(t, [o * .11 + vec(0, 0, .21), o * .165 + vec(0, 0, .250), o * .214 + vec(0, 0, .256), b * .226 + vec(0, 0, .215), b * .222 + vec(0, 0, .225 - l)], .032, .021, dehors, (0, .9))
    t.volume((0, 0, .125), (.36, .36, .25))
    return t


# -- bac de fenêtre ----------------------------------------------------------------------------------
def _bac(t, sale_bas=.4):
    h = t.h
    L, l, H, e = 1.30, .30, .28, .022
    for y, ep in ((-l / 2 + e / 2 + .004, e), (l / 2 - e / 2 - .002, e)):   # faces : deux planches à joint ouvert
        z = .006
        for w in ((.128, .132) if y < 0 else (.131, .129)):
            planche(t, (-L / 2 + .012, y, z + w / 2), (L / 2 - .012, y, z + w / 2), w, ep, "Charpente", (0, -1 if y < 0 else 1, 0), .6, .16, .0035, .55, .10)
            z += w + .003
    for x in (-L / 2 + .012 + e / 2 + .016, L / 2 - .012 - e / 2 - .016):   # bouts, pris entre les faces
        planche(t, (x, -l / 2 + e + .002, .136), (x, l / 2 - e, .136), .250, e, "Charpente", (1 if x > 0 else -1, 0, 0), .6, .1, .0035, .5, .2)
    for y in (-.075, .005, .083):                                           # fond à claire-voie, l'eau s'écoule
        planche(t, (-L / 2 + .03, y, .018), (L / 2 - .03, y, .018), .074, .018, "Solive", (0, 0, 1), .5, .3, .003, .2, .6)
    for sx in (-1, 1):                                                       # tasseaux d'angle
        for sy in (-1, 1):
            poutre(t, (sx * (L / 2 - .075), sy * (l / 2 - .040), .010), (sx * (L / 2 - .075), sy * (l / 2 - .040), .252), .030, .030, "Solive", (0, 1, 0), .003, .5, fente=False, sale=.4)
    zr = .2715                                                               # listel chevillé, onglets aux coins
    for y in (-l / 2 + .018, l / 2 - .019):
        planche(t, (-L / 2, y, zr), (L / 2, y, zr), .036 if y < 0 else .034, .017, "Chene", (0, 0, 1), .8, .12, .004, .9, .05)
    for s in (-1, 1):
        planche(t, (s * (L / 2 - .020), -l / 2 + .0355, zr), (s * (L / 2 - .020), l / 2 - .0355, zr), .038, .0165, "Chene", (0, 0, 1), .8, .1, .004, .8, .05)
    for x in (-.60, -.31, .03, .33, .61):
        cheville(t, (x, -l / 2 + .018, zr + .0085), (0, 0, 1), .0052, .003)
    for sx in (-1, 1):                                                       # équerres d'angle en fer plat, clouées
        for z in (.060, .205):
            x, y = sx * (L / 2 - .0105), -l / 2 + .0015
            ligne = [(sx * (L / 2 - .125), y, z), (sx * (L / 2 - .03), y, z), (x - sx * .003, y, z), (x, y + .003, z), (x, y + .03, z), (x, -l / 2 + .12, z)]
            tube(t, ligne, 1., "Fer", plat=(.024, .0034), haut=(0, -1, 0), use=.6, sale=.3)
            for q in (.050, .100):
                clou(t, (sx * (L / 2 - q), y - .0018, z), (0, -1, 0), .0058)
            clou(t, (x + sx * .0018, -l / 2 + .085, z), (sx, 0, 0), .0058)
    etoile(t, (0, -l / 2 + .0035, .138), (0, -1, 0), (0, 0, 1), .052, .0065)
    for a in (0, pi):
        clou(t, (cos(a) * .024, -l / 2 + .0005, .138), (0, -1, 0), .003, "Laiton")
    for x in (-.44, .44):                                                    # équerres forgées sous le bac, scellées au mur
        m = l / 2 - .004
        tube(t, [(x, m, -.262), (x, m, -.20), (x, m, -.02), (x, m - .004, -.007), (x, m - .014, -.0036), (x, 0, -.0036), (x, -.13, -.0036), (x, -.148, -.003), (x, -.1535, .004), (x, -.1545, .020), (x, -.1560, .036)], 1., "Fer", plat=(.030, .0068), haut=(0, -1, 0), use=.55, sale=.3)
        lame(t, (x, -.1545, .030), (0, -.18, 1), (0, -1, .1), .062, .034, "Fer", (.3, .55, .9, 1., .85, .5, .06), 7, 3, -.18, -.25, 0., .05, (.5, .9), .15, epais=.0028)        # la feuille de sauge du forgeron
        B = courbe([(x, m - .002, -.235), (x, m - .022, -.205), (x, .060, -.120), (x, -.025, -.060), (x, -.085, -.040)], 6)
        V = spirale((x, -.085, -.022), ((0, 0, -1), (0, -1, 0)), .018, .005, 0, TAU * 1.35, 22)
        B = np.concatenate([B[:-1], V])
        tube(t, B, np.interp(np.linspace(0, 1, len(B)), (0, .5, 1), (1., 1., .62)), "Fer", plat=(.018, .0075), haut=(0, -1, 0), use=.6, sale=.3)
        V = spirale((x, m - .024, -.235), ((0, 1, 0), (0, 0, -1)), .0205, .005, 0, TAU * 1.2, 18)
        tube(t, V, np.linspace(1, .6, 18), "Fer", plat=(.018, .0065), haut=(0, 1, 0), use=.6, sale=.3)
        for z in (-.060, -.185):
            clou(t, (x, m - .004, z), (0, -1, 0), .0085)
        clou(t, (x, .05, -.0075), (0, 0, -1), .007)
        tube(t, [(x, .068, -.104), (x, .068, -.134)], 1., "Fer", plat=(.026, .018), haut=(0, 1, 0), use=.5, sale=.4)        # bague
    # Terre.
    g = int(h(0, 1e5))
    nx, ny = 60, 13
    X, Y = np.meshgrid(np.linspace(-.602, .602, nx), np.linspace(-.124, .127, ny))
    q = np.stack([X, Y, X * 0], -1)
    Z = .232 + .014 * nuage(q, 9, g, 2) + .010 * nuage(q, 34, g + 1, 3) - .014 * np.clip(np.abs(Y) / .125, 0, 1) ** 6
    t.peau(np.stack([X, Y, Z], -1), "Terre", ferme=False, use=.25, sale=.2)
    for _ in range(9):
        bloc(t, (h(-.56, .56), h(-.09, .09), .237), (h(.01, .02), h(.01, .018), h(.008, .012)), "Terre" if h() < .5 else "CalcaireUse", tourne((0, 0, 1), h(0, 6)), .004, .002, .001, .5, .4, .2)
    t.volume((0, 0, .14), (L, l, .28))


def Jardiniere():
    t = Toile("Jardiniere", 977)
    _bac(t)
    for i, x in enumerate((-.42, 0., .42)):
        t.ancre(f"plant{i}", (x, .0, .236))
    return t


def paquerettes(t, o, large, haut, n, devant=True, r=(.017, .024)):
    """Touffe de marguerites blanches, tiges grêles et feuilles en spatule."""
    h = t.h
    o = vec(o)
    for i in range(n):
        a = h(pi, TAU) if devant else h(0, TAU)
        d = h(0, 1) ** .5
        p = o + vec(cos(a) * d * large[0] * .5, sin(a) * d * large[1] * .4, 0)
        fin = o + vec(cos(a) * d * large[0], sin(a) * d * large[1], haut * (h(.72, 1.) - .32 * d * d))
        L = courbe([p, p * .5 + fin * .5 + vec(0, 0, haut * .14), fin], 3)
        tige(t, L, .0013, "Tige", 4, (0, .6))
        for k in range(5):
            lame(t, L[k % 3], _horiz(k * 2.4 + i, .7), (0, 0, 1), h(.034, .056), .014, "Herbe" if k % 2 else "LierreJeune", (.2, .5, .8, 1., .7, .1), 4, 3, .2, .45, 0, 0, (.1, .4))
        marguerite(t, fin, vec(cos(a) * .5, sin(a) * .5 - (.35 if devant else 0), 1), h(*r), "FleurNacre", "FleurAmbre", 12, 1, (.6, .7))


def JardinierePlantee():
    """Le bac en fleurs : lavande au fond, marguerites devant, lierre qui retombe, un brin presque jusqu'au sol."""
    t = Toile("JardinierePlantee", 977)
    _bac(t)
    for x, r, z in ((-.54, .17, .27), (-.33, .18, .31), (-.12, .18, .29), (.09, .18, .30), (.30, .18, .32), (.51, .17, .27)):
        s = Toile("s", 980 + int(x * 100))
        touffe_lavande(s, (0, 0, 0), r, z, 58, 40)
        for q in s.P:                                                           # serrées entre le mur et la rue : resserrées, jamais écrasées
            q[:, 1] *= np.where(q[:, 1] > 0, .46, .80)
        t.coud(s, None, (x, .035, .236))
    for x, n in ((-.56, 9), (-.42, 12), (-.22, 11), (-.02, 11), (.18, 11), (.40, 15), (.56, 12)):
        paquerettes(t, (x, -.055, .228), (.15, .13), .22 + .07 * (x > .1), n + 6 * (x > .1), r=(.019, .027))
    devant = lambda M: np.where((M[:, 2:3] < .285) & (M[:, 1:2] > -.1555), np.c_[M[:, 0], np.full(len(M), -.1555), M[:, 2]], M) if M[:, 1].mean() < -.150 else M
    for x, l, dx in ((-.64, .36, -.02), (-.58, .52, .02), (-.50, .28, .03), (-.34, .12, -.03), (-.02, .13, .03), (.16, .24, .03), (.24, .52, .02), (.30, .82, .02), (.36, 1.0, -.02), (.43, .74, .02), (.50, .40, -.03), (.63, .18, -.02)):
        k = np.linspace(.0, 1, max(3, int(l / .16)))[1:]
        guirlande(t, [(x, -.07, .225), (x + dx * .3, -.125, .288), (x + dx * .5, -.166, .283), (x + dx * .8, -.178, .22)] + [(x + dx * (.8 + q) + .012 * sin(q * 9 + x * 20), -.180, .22 - l * q) for q in k], .066, .027, devant, (0, 1))
    return t


def _jarre(t, cotes=64):
    """Jarre de terre ventrue, lèvre roulée, deux filets à l'épaule, tachée de calcaire."""
    fin = [(0, .004), (.118, .0), (.128, .008), (.140, .050), (.172, .130), (.196, .215), (.200, .275), (.186, .335), (.160, .382), (.150, .402), (.160, .416), (.172, .428), (.174, .440), (.164, .450), (.146, .448), (.138, .434), (.136, .405), (.150, .370), (.0, .366)]
    t_ = potier(t, fin, "TerreCuite", cotes, [(2.2, .14, .011), (5.1, .10, .008)], sale=lambda A: .55 * np.clip(1 - A[..., 2] / .10, 0, 1) + .30 * np.exp(-((A[..., 2] - .40) / .012) ** 2))
    for z, r in ((.318, .1925), (.330, .1885)):
        b = np.linspace(0, TAU, 57)[:-1]
        tube(t, np.stack([np.cos(b) * r, np.sin(b) * r, z + .0014 * np.sin(b * 3 + z * 70)], 1), .0026, "TerreCuite", 5, ferme=True, use=.6, sale=.2)
    terre_ronde(t, vec(0, 0, .404), .132)
    t.volume((0, 0, .225), (.33, .33, .45))
    return t_


def JarreLavande():
    """La grande jarre du seuil : lavande haute et quelques marguerites."""
    t = Toile("JarreLavande", 991)
    _jarre(t)
    touffe_lavande(t, (0, 0, .410), .31, .46, 124, 96)
    paquerettes(t, (0, -.03, .405), (.20, .20), .20, 22, False, (.019, .026))
    return t


def JarreFleurs():
    """La même jarre, débordante de marguerites, avec trois brins de lavande et du lierre au bord."""
    t = Toile("JarreFleurs", 993)
    _jarre(t)
    paquerettes(t, (0, 0, .405), (.30, .30), .36, 84, False, (.021, .032))
    touffe_lavande(t, (.02, .07, .410), .20, .50, 46, 36)
    for a, l in ((4.15, .26), (5.5, .18), (2.75, .15)):
        o, b = _horiz(a), _horiz(a + .12)
        guirlande(t, [o * .11 + vec(0, 0, .41), o * .165 + vec(0, 0, .470), o * .200 + vec(0, 0, .450), b * .222 + vec(0, 0, .36), b * .224 + vec(0, 0, .41 - l)], .036, .023, None, (0, .9))
    return t


def LierrePoteau():
    """Lierre mené en colonne le long d'un poteau : le même plant, resserré, avec moins de feuilles mais larges comme la main."""
    source = Lierre(3)
    t = Toile("LierrePoteau", 923)
    h = t.h
    serre = lambda x: .29 * np.tanh(x / .52)
    k = depart = 0
    for p, f, l, c, g in zip(source.P, source.F, source.T, source.C, source.G):
        mats = source.M[k:k + len(f)]
        k, depart, debut = k + len(f), depart + len(p), depart
        if set(mats) & {"Lierre", "LierreJeune", "FeuilleMorte"}:
            if h() < .79:                                                # peu de feuilles : on suit le bois des tiges jusqu'au toit
                continue
            if h() < .2:
                mats = ["LierreJeune" if q == "Lierre" else q for q in mats]
            m = p.mean(0)
            p = m + (p - m) * h(1.25, 1.75)                              # la feuille grandit et glisse, sans se déformer
            p[:, 0] += serre(m[0]) - m[0]
            p[:, 1] = np.minimum(p[:, 1] - h(0, .035), -.004)
        else:
            p = p.copy()
            p[:, 0] = serre(p[:, 0])
        t.P.append(p), t.F.append(np.where(f >= 0, f - debut + t.n, -1)), t.T.append(l), t.C.append(c), t.G.append(g)
        t.M += mats
        t.n += len(p)
    t.creux, t.ancres = source.creux, source.ancres
    return t


def Grimpante():
    """Rosier blanc mené sous la rive gauche : il monte de l'égout vers le corbeau, puis retombe sur le porche.

    Origine au coin gauche de la sablière. Le mur est en y = 0, la plante monte vers +X."""
    t = Toile("Grimpante", 997)
    h = t.h
    mur = lambda M: np.minimum(M, vec(9, -.004, 9))
    maitre = [(0, -.03, .02), (.35, -.05, .22), (.70, -.04, .36), (1.05, -.06, .62), (1.45, -.05, .90), (1.80, -.07, 1.24), (2.15, -.05, 1.52), (2.50, -.07, 1.80), (2.80, -.06, 2.02)]
    bas = [(.50, -.04, .28), (.95, -.06, .26), (1.40, -.05, .20), (1.85, -.07, .16), (2.35, -.08, .14), (2.85, -.10, .22)]
    for L0, r in ((maitre, .010), (bas, .007)):
        L = courbe(L0, 8)
        tige(t, L, np.linspace(r, .003, len(L)), "TigeBois", 7, (0, .05), .2)
        for i in range(3, len(L) - 1, 2):
            for _ in range(4 if r > .008 else 3):
                a = h(-2.6, -.4) if h() < .66 else h(.3, 2.8)
                l = h(.16, .40) * (.55 + .45 * min(1, i / 9))
                d = vec(cos(a), 0, sin(a))
                q = L[i]
                guirlande(t, [q, q + d * l * .4 + vec(0, -h(.03, .09), .03), q + d * l * .8 + vec(0, -h(.04, .12), .0), q + d * l + vec(0, -h(.03, .10), -.05)], h(.072, .100), .044, mur, (.05, .7), .34)
                if h() < .42:
                    c = q + d * l * h(.45, .95) + vec(0, -h(.10, .15), h(-.02, .03))
                    for k in range(int(h(2, 5.99))):                            # bouquets serrés, devant les feuilles
                        p = c + vec(h(-.065, .065), h(-.05, -.01), h(-.055, .055))
                        tige(t, [q + d * l * .5, c * .6 + p * .4 + vec(0, .03, 0), p], .0014, "Tige", 4, (.1, .7))
                        rose_simple(t, p, vec(h(-.5, .5), -1, h(-.1, .6)), h(.022, .035), (.6, .8))
    return t


# -- petit matériel --------------------------------------------------------------------------------------
def Tonneau():
    """Tonneau d'eau de pluie : dix-huit douves, quatre cercles rivetés, cannelle de bois, eau sombre où flotte une feuille."""
    t = Toile("Tonneau", 983)
    h = t.h
    H = .90
    R = lambda z: .252 + .054 * (1 - ((z - H / 2) / (H / 2)) ** 2)
    sale = lambda z, a: .75 * max(0, 1 - z / .10) + .35 * max(0, 1 - (H - z) / .05) + .25 * max(0, sin(a * 3 + 1)) * max(0, 1 - z / .5)
    douelles(t, R, .0, H, 18, .024, "Chene", 11, sale, courte=(13, .009))
    for i, (z, w) in enumerate(((.060, .040), (.245, .034), (.655, .034), (.840, .040))):
        cercle(t, R, z, w, .0034, "Fer", 56, 2, 4.2 + .9 * i, .55 if i < 1 else .35)
    b = np.arange(30) * TAU / 30
    fond = lambda z, r: np.stack([np.cos(b) * r, np.sin(b) * r, np.full(30, z)], 1)
    t.peau([fond(.05, .25), fond(.07, .25)], "Solive", use=.1, sale=.8)
    t.peau([fond(.70, .2715), fond(.735, .2640)], SOMBRE, use=0., sale=1., bouts=(False, True))
    x = np.linspace(.2640, .02, 6)                                              # l'eau, son ménisque contre le bois
    A = np.stack([fond(.760 + (.0022 if k == 0 else 0), r) for k, r in enumerate(x)])
    A[..., 2] += .0007 * np.sin(A[..., 0] * 40) * (np.hypot(A[..., 0], A[..., 1]) < .24)
    t.peau(A, "Verre", bouts=(False, True), use=.1, sale=.35)
    feuille_lobee(t, _erable(1), (.075, -.085, .7635), (.045, -.05, .7625), (-.6, 1, 0), (0, 0, 1), .05, "FeuilleMorte", (0, 0), .02, .05)
    feuille_lobee(t, _erable(3), (-.10, .04, .7635), (-.11, .07, .7625), (-.5, .7, 0), (0, 0, 1), .04, "FleurAmbre", (0, 0), .02, .05, .3)
    a = -pi / 2 + .28                                                             # cannelle, et la coulure qu'elle laisse
    o = vec(cos(a), sin(a), 0)
    p = o * (R(.155) - .004) + vec(0, 0, .155)
    tube(t, [p, p + o * .004, p + o * .006, p + o * .034, p + o * .038, p + o * .058, p + o * .060], [.021, .021, .0165, .0155, .019, .0175, .014], "Porte", 14, use=.6, sale=.3)
    tube(t, [p + o * .046 + vec(0, 0, -.026), p + o * .046 + vec(0, 0, -.010)], [.0075, .0085], "Porte", 10, use=.5)
    tube(t, [p + o * .046 + vec(0, 0, .012), p + o * .046 + vec(0, 0, .030), p + o * .046 + vec(0, 0, .034)], [.0055, .0065, .004], "Porte", 9, use=.7)
    tube(t, [p + o * .046 + vec(0, 0, .032) - vec(-o[1], o[0], 0) * .021, p + o * .046 + vec(0, 0, .032) + vec(-o[1], o[0], 0) * .021], .0058, "Porte", 9, use=.8)
    m = -pi / 2 - .32                                                             # pièce de bois clouée sur une douve percée
    q = vec(cos(m), sin(m), 0)
    planche(t, q * (R(.43) + .004) + vec(0, 0, .385), q * (R(.50) + .004) + vec(0, 0, .535), .058, .012, "Solive", q, .9, .08, .003, .7)
    for s, z in ((-1, .398), (1, .402), (-1, .521), (1, .517)):
        clou(t, q * (R(z) + .0105) + vec(-q[1], q[0], 0) * .019 * s + vec(0, 0, z), q, .0052)
    mousse = Toile("m", 5)
    coussin_mousse(mousse, (0, 0, 0), .040, .022, .012, 70, 0)
    for a in (3.75, 5.6):
        c = vec(cos(a), sin(a), 0) * .258
        t.coud(mousse, tourne((0, 0, 1), a + pi / 2), c)
    t.volume((0, 0, .45), (.44, .44, .90)), t.volume((0, 0, .45), (.44, .44, .90), pi / 4)
    return t.ancre("eau", (0, 0, .762))


def Seau():
    t = Toile("Seau", 991)
    H = .285
    R = lambda z: .112 + .030 * z / H
    douelles(t, R, 0., H, 13, .014, "Chene", 5, lambda z, a: .7 * max(0, 1 - z / .05) + .2, .001)
    cercle(t, R, .045, .020, .0024, "Fer", 40, 1, 1.0)
    cercle(t, R, .215, .020, .0024, "Fer", 40, 1, 4.4)
    b = np.arange(24) * TAU / 24
    rond = lambda z, r: np.stack([np.cos(b) * r, np.sin(b) * r, np.full(24, z)], 1)
    t.peau([rond(.012, .100), rond(.028, .104)], "Solive", use=.1, sale=.75)
    for s in (-1, 1):                                                             # oreilles de fer, rivées, avec leur œil
        r = R(.25) + .0035
        tube(t, [(s * (R(.190) + .0025), 0, .186), (s * (R(.215) + .0052), 0, .212), (s * r, 0, .262), (s * (r + .003), 0, .300)], 1., "Fer", plat=(.026, .0036), haut=(1, 0, 0), use=.55, sale=.3)
        a = np.linspace(0, TAU, 13)[:-1]
        tube(t, np.stack([np.full(12, s * (r + .0032)), np.cos(a) * .0105, .310 + np.sin(a) * .0105], 1), .0032, "Fer", 7, ferme=True, use=.7)
        for z in (.240, .272):
            clou(t, (s * (R(z) + .0052), 0, z), (s, 0, 0), .0048)
    q = math.radians(38)                                                         # l'anse est retombée vers l'avant
    piv = vec(0, 0, .310)
    a = np.linspace(0, pi, 25)
    plat = lambda u, v: piv + np.outer(u, vec(1, 0, 0)) + np.outer(v, vec(0, -cos(q), sin(q)))
    x = R(.25) + .0070
    L = plat(np.cos(a) * x, np.sin(a) * .150)
    L = np.concatenate([[piv + vec(x - .010, 0, -.001)], L, [piv + vec(-x + .010, 0, -.001)]])
    tube(t, L, .0036, "Fer", 8, use=.5, sale=.2)
    m = plat(np.cos(a[9:16]) * x, np.sin(a[9:16]) * .150)
    tube(t, m, [.0075, .0108, .0118, .0112, .0118, .0105, .0072], "ChenePatine", 12, bout="BoisBout", use=.9)
    t.volume((0, 0, .145), (.25, .25, .29))
    return t.ancre("eau", (0, 0, .20))


def Arrosoir():
    """Arrosoir de cuivre martelé, à long col, pomme percée, soudure refaite."""
    t = Toile("Arrosoir", 997)
    h = t.h
    c = vec(-.085, 0, 0)
    n = 48
    prof = [(.100, 0), (.106, .002), (.1085, .007), (.106, .012), (.1035, .016), (.1045, .06), (.1050, .12), (.1040, .18), (.1015, .215), (.1020, .220), (.1050, .224), (.1020, .229), (.096, .236), (.088, .243), (.0865, .250), (.0890, .254), (.0860, .257), (.0830, .252), (.0840, .243), (.0985, .215), (.1010, .12), (.1000, .018), (.02, .014)]
    g = int(h(0, 1e5))

    def coups(A, a):                                                           # facettes du marteau, deux bosses de chute
        q = A * vec(1, 1, 1)
        A[..., :2] *= 1 + (.010 * nuage(q, 26, g, 2) * (np.abs(A[..., 2] - .115) < .09))[..., None]
        for b, z, r, f in ((4.5, .075, .034, .008), (5.6, .165, .022, .005)):
            m = vec(cos(b) * .104, sin(b) * .104, z)
            d = np.linalg.norm(A - m, axis=-1)
            A[..., :2] *= 1 - (f / .104 * np.exp(-(d / r) ** 2))[..., None] * 1.
        return A
    dense = []
    for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
        k = max(1, int(abs(z1 - z0) / .014)) if r0 > .1025 and r1 > .1005 else 1
        dense += [(r0 + (r1 - r0) * i / k, z0 + (z1 - z0) * i / k) for i in range(k)]
    vert = lambda A: .75 * np.clip(1 - np.abs(A[..., 2] - .016) / .010, 0, 1) + .55 * np.clip(1 - np.abs(A[..., 2] - .221) / .006, 0, 1) + .55 * np.clip(nuage(A, 11, g + 3, 3) * 1.6 - .15, 0, 1)
    potier(t, dense + [prof[-1]], "Cuivre", n, (), use=lambda A: np.clip(.5 * nuage(A, 30, g, 2) + .25, 0, 1), sale=vert, tors=coups, ondule=.002, centre=c)
    # Demi-couvercle bombé, bord roulé.
    a = np.linspace(-pi / 2, pi / 2, 21)
    C = np.array([[(cos(q) * r, sin(q) * r, z) for q in a] for r, z in ((.0865, .2535), (.070, .2605), (.045, .2655), (.012, .2675))])
    t.peau(C + c, "Cuivre", ferme=False, use=.4, sale=.1), t.peau((C - vec(0, 0, .0015) + c)[:, ::-1], "Cuivre", ferme=False, use=.1, sale=.4)
    tube(t, np.array([(.0, y, .2670 - .014 * (abs(y) / .0865) ** 2.2) for y in np.linspace(-.0865, .0865, 13)]) + c, .0026, "Cuivre", 7, use=.8)
    # Agrafure du corps, derrière.
    tube(t, np.array([(-.1040, 0, z) for z in (.018, .06, .12, .18, .214)]) + c, 1., "Cuivre", plat=(.012, .0030), haut=(1, 0, 0), use=.8, sale=.35)
    # Col, soudé bas, cravate de laiton et pomme.
    L = courbe([(.090, 0, .050), (.122, 0, .062), (.180, 0, .125), (.240, 0, .205), (.292, 0, .262)], 6) + c
    k = np.linspace(0, 1, len(L))
    tube(t, L, np.interp(k, (0, .12, .5, 1), (.026, .0215, .0145, .0105)), "Cuivre", 16, use=.35, sale=np.repeat(np.clip(1 - k * 7, 0, 1) * .8, 16))
    tube(t, courbe([(.104, -.0, .195), (.150, 0, .168), (.196, 0, .150)], 5) + c, .0042, "Laiton", 8, use=.5, sale=.3)
    d = unit(L[-1] - L[-2])
    T = repere(d)
    b = np.arange(20) * TAU / 20
    rond = lambda r, s: L[-1] + d * s + np.outer(np.cos(b) * r, T[0]) + np.outer(np.sin(b) * r, T[1])
    t.peau([rond(.0125, -.006), rond(.0135, 0), rond(.0125, .006)], "Laiton", use=.6, sale=.25)
    t.peau([rond(.0108, .002), rond(.016, .016), rond(.033, .046), rond(.0355, .049), rond(.0355, .053), rond(.033, .055), rond(.022, .0595), rond(.008, .062)], "Cuivre", use=.5, sale=.15, bouts=(False, True))
    for r, m in ((.006, 5), (.014, 10), (.0215, 15), (.0285, 20)):
        for i in range(m):
            q = i * TAU / m + r * 90
            p = L[-1] + d * (.0622 - 6.2 * r * r) + cos(q) * r * T[0] + sin(q) * r * T[1]
            tube(t, [p - d * .001, p + d * .0004], .00115, SOMBRE, 5, use=0, sale=1)
    # Grande anse, de la lèvre au bas du dos, et renfort au pouce.
    A = courbe([(.020, 0, .262), (-.005, 0, .315), (-.070, 0, .338), (-.140, 0, .300), (-.168, 0, .215), (-.145, 0, .120), (-.103, 0, .085)], 6) + c
    tube(t, A, np.interp(np.linspace(0, 1, len(A)), (0, .12, .5, .9, 1), (1.5, 1, 1.05, 1, 1.4)), "Cuivre", plat=(.022, .0085), haut=(1, 0, 0), use=.75, sale=.05)
    for p, o in (((-.1045, .0055, .088), (-1, 0, 0)), ((-.1045, -.0055, .078), (-1, 0, 0))):
        clou(t, vec(p) + c - vec(.004, 0, 0), o, .0045, "Laiton")
    etoile(t, c + vec(0, -.1064, .125), (0, -1, 0), (0, 0, 1), .025, .0040, "Laiton", .2)
    t.volume((-.085, 0, .13), (.20, .20, .26))
    return t


def _latte_fendue(t, x0, x1, y, z0, z1, e, normale):
    """Planche fendue au clou : la fente part du bout et meurt au milieu ; un éclat manque au bord."""
    h = t.h
    g = int(h(0, 1e5))
    x = np.linspace(x0, x1, 15)
    k = (x - x0) / (x1 - x0)
    fil = z0 + (z1 - z0) * (.56 - .10 * k) + .004 * nuage(x[:, None], 16, g, 3)
    ouvre = .0045 * np.clip(1 - k / .78, 0, 1) ** .8 + .00015
    bas, haut = np.full(15, z0), np.full(15, z1)
    haut = haut - .020 * np.exp(-((k - .18) / .07) ** 2)
    for b, a in ((bas, fil - ouvre), (fil + ouvre, haut)):
        c = .002
        o = y + normale * .003 * np.clip(1 - k / .6, 0, 1) * (1 if b is bas else -.3)
        A = np.stack([np.stack([x, o + dy, z], 1) for dy, z in ((-e / 2, b + c), (-e / 2, a - c), (-e / 2 + c, a), (e / 2 - c, a), (e / 2, a - c), (e / 2, b + c), (e / 2 - c, b), (-e / 2 + c, b))], 1)[:, ::-1]
        t.peau(A, "Solive", bout="BoisBout", use=np.tile([.6, .6, .7, .7, .6, .6, .5, .5], 15), sale=.1)


def Caisse():
    """Caisse de quai : planches clouées sur tasseaux, une fendue, poignées de corde, marque au fer."""
    t = Toile("Caisse", 1009)
    h = t.h
    L, l, H, e = .62, .46, .42, .016
    for sx in (-1, 1):
        for sy in (-1, 1):
            poutre(t, (sx * (L / 2 - e - .020), sy * (l / 2 - e - .020), .016), (sx * (L / 2 - e - .020), sy * (l / 2 - e - .020), H - .012), .038, .038, "Charpente", (0, 1, 0), .003, .5, fente=False, sale=.15)
    hs = ((.018, .142), (.152, .276), (.286, .416))
    for s in (-1, 1):
        for i, (a, b) in enumerate(hs):
            y = s * (l / 2 - e / 2)
            if s < 0 and i == 1:
                _latte_fendue(t, -L / 2 + .002, L / 2 - .001, y, a, b, e, -1)
            else:
                planche(t, (-L / 2 + h(.0, .003), y, (a + b) / 2), (L / 2 - h(0, .003), y, (a + b) / 2), b - a, e, "Solive" if (i + s) % 3 else "Charpente", (0, s, 0), .9, .1, .0025, .65, .15 if i else .35)
            for sx in (-1, 1):
                for z in (a + .03, b - .03):
                    clou(t, (sx * (L / 2 - e - .020) + h(-.006, .006), s * (l / 2 + .0005), z + h(-.006, .006)), (0, s, 0), .0055)
        for i, (a, b) in enumerate(hs):                                          # bouts, entre les grandes faces
            x = s * (L / 2 - e / 2 - .001)
            planche(t, (x, -l / 2 + e + .001, (a + b) / 2), (x, l / 2 - e - .001, (a + b) / 2), b - a, e, "Solive", (s, 0, 0), .9, .1, .0025, .6, .15 if i else .35)
            for sy in (-1, 1):
                for z in (a + .035, b - .035):
                    clou(t, (s * (L / 2 - .0005), sy * (l / 2 - e - .020) + h(-.005, .005), z), (s, 0, 0), .0055)
        x = s * (L / 2 + .0)                                                     # poignée de corde, nouée dedans
        corde(t, courbe([(x - s * .030, -.075, .346), (x - s * .004, -.073, .348), (x + s * .013, -.060, .338), (x + s * .017, 0, .302), (x + s * .013, .060, .338), (x - s * .004, .073, .348), (x - s * .030, .075, .346)], 6), .0085, tours=26)
        for sy in (-1, 1):
            bloc(t, (x - s * .034, sy * .075, .346), (.022, .026, .026), "Corde", None, .010, 0, .002, .5, .3)
    for i in range(4):
        y = -l / 2 + e + .052 + i * (l - 2 * e - .104) / 3
        planche(t, (-L / 2 + e + .002, y, .011), (L / 2 - e - .002, y, .011), .098, .015, "Solive", (0, 0, 1), .8, .2, .0025, .3, .4)
    for y in (-l / 2 + .05, l / 2 - .05):                                         # patins
        planche(t, (-L / 2 + .03, y, .006), (L / 2 - .03, y, .006), .045, .012, "Charpente", (0, 0, 1), .8, .2, .0025, .4, .7)
    # Marque au fer : étoile de compas brûlée, à peine en creux. Les traits sont posés dans le bois.
    o = vec(-.150, -l / 2 - .0002, .351)
    for i in range(8):
        a, r = i * TAU / 8, .036 if i % 2 == 0 else .021
        q = o + vec(cos(a), 0, sin(a)) * r
        d = vec(-sin(a), 0, cos(a)) * .0042
        m = o + vec(cos(a), 0, sin(a)) * r * .28
        t.pose([o, m + d, q, m - d], [(0, 1, 2, 3), (3, 2, 1, 0)], np.zeros((2, 4, 2)) + np.array([[0, 0], [.01, 0], [.01, .03], [0, .03]]), SOMBRE, .1, .6, lisse=False)
    t.volume((0, 0, .21), (L, l, H))
    return t


def Corbeille():
    """Corbeille d'osier : fond croisé, montants impairs, un brin continu qui passe devant puis derrière, torche et anses tordues."""
    t = Toile("Corbeille", 1013)
    h = t.h
    n = 25                                                                          # impair : le brin alterne de lui-même
    H = .285
    R = lambda z: .150 + .062 * (1 - (1 - min(1, max(0, z) / H)) ** 1.7)
    for i in range(n):                                                              # montants : du fond à la bordure
        a = (i + h(-.06, .06)) * TAU / n
        o = _horiz(a)
        pts = [o * .03 + vec(0, 0, .014), o * .10 + vec(0, 0, .013), o * (R(0) - .010) + vec(0, 0, .014), o * (R(.012) + .001) + vec(0, 0, .028)]
        pts += [o * R(z) + _horiz(a + pi / 2) * .002 * sin(z * 40 + i) + vec(0, 0, z) for z in np.linspace(.06, H, 6)]
        tube(t, pts, np.linspace(.0036, .0026, len(pts)), "Osier", 6, use=.3, sale=.15)
    pas, rb = 2 * n, .0031
    fond = 15                                                                       # fond tissé en spirale
    s = np.arange(fond * n + 1)
    a = s * TAU / n
    k = s / (fond * n)
    r = .034 + (.146 - .034) * k
    tube(t, np.stack([np.cos(a) * r, np.sin(a) * r, .0135 + .0052 * np.where(s % 2, 1, -1)], 1), .0036, "Osier", 4, use=.25, sale=.35)
    tours = 27                                                                      # paroi, trois brins de teintes voisines
    bornes = (0, 9, 10.5, 18, 19.5, tours)
    for b in range(5):
        s = np.arange(int(bornes[b] * pas), int(bornes[b + 1] * pas) + 3)
        a = s * TAU / pas
        z = .030 + (H - .045) * s / (tours * pas) + .0012 * np.sin(a * .37) + .0009 * np.sin(a * 3.1)
        dehors = np.where(s % 2, 0, np.where((s // 2) % 2, 1, -1))
        rr = np.array([R(q) for q in z]) + .0047 * dehors
        tube(t, np.stack([np.cos(a) * rr, np.sin(a) * rr, z], 1), rb * (1.15 if b % 2 else 1.5), "Buche" if b % 2 else "Osier", 4, use=.45 if b % 2 == 0 else .1, sale=.08 + .25 * (b == 0))
    for z0, r0, e in ((H + .002, R(H), .0068), (.018, R(.005) + .002, .0060)):       # torches du bord et du pied
        for q in range(3):
            a = np.linspace(0, TAU, 91)[:-1]
            b = a * 15 + q * TAU / 3
            tube(t, np.stack([np.cos(a) * (r0 + e * np.cos(b)), np.sin(a) * (r0 + e * np.cos(b)), z0 + e * .9 * np.sin(b)], 1), .0042, "Osier", 5, ferme=True, use=.65, sale=.12)
    for sgn in (-1, 1):                                                             # anses
        for q in range(2):
            b = np.linspace(-.36, .36, 21)
            k = np.linspace(0, 1, 21)
            arc = np.sin(k * pi) ** .7
            tors = k * TAU * 3.5 + q * pi
            a = b + (0 if sgn > 0 else pi)
            rr = R(H) + .004 + .012 * arc + .0042 * np.cos(tors)
            tube(t, np.stack([np.cos(a) * rr, np.sin(a) * rr, H - .030 * (1 - arc) + .058 * arc + .0042 * np.sin(tors)], 1), .0044, "Osier", 6, use=.85)
    for i in range(5):                                                              # bouts de brins coupés en sifflet, qui dépassent
        a, z = i * 2.6 + .5, .06 + .042 * i
        p = _horiz(a) * (R(z) + .002) + vec(0, 0, z)
        tube(t, [p, p + _horiz(a + .6) * .018 + vec(0, 0, .004)], [.0024, .0018], "Osier", 5, use=.6)
    t.volume((0, 0, .145), (.34, .34, .29)), t.volume((0, 0, .145), (.34, .34, .29), pi / 4)
    return t.ancre("fond", (0, 0, .022))


def HerbesSechees():
    """Bâton de noisetier pendu par deux cordelettes à un crochet : sauge, lavande, immortelles et menthe, tête en bas. Origine : le crochet, en haut."""
    t = Toile("HerbesSechees", 1019)
    h = t.h
    tube(t, [(0, 0, .0), (0, 0, -.022), (0, 0, -.030), (.010, 0, -.046), (.0, 0, -.058), (-.011, 0, -.050), (-.013, 0, -.040)], [.0036, .0036, .0034, .0034, .0034, .0032, .0022], "Fer", 8, use=.5, sale=.3)
    zb = -.205
    S = np.linspace(-.33, .33, 9)
    baton = np.stack([S, .006 * np.sin(S * 9), zb + .007 * np.sin(S * 7 + 1) - .010 * (1 - (S / .33) ** 2)], 1)
    tube(t, baton, .0095 + .0012 * np.sin(np.arange(9) * 2.3), "TigeBois", 10, bout="BoisBout", use=0., sale=.15)
    au = lambda x: np.array([np.interp(x, S, baton[:, i]) for i in range(3)])
    for s in (-1, 1):
        b = au(s * .27)
        corde(t, courbe([(s * .002, 0, -.0565), (s * .09, .002, -.108), b + vec(-s * .010, 0, .012)], 5), .0032, tours=44, cotes=4)
        a = np.linspace(0, TAU * 2.4, 26)
        tube(t, np.stack([b[0] + (a - a.mean()) * .0009, b[1] + np.cos(a) * .0112, b[2] + np.sin(a) * .0112], 1), .0021, "Corde", 5)
    for i, (x, sorte, long) in enumerate(((-.235, "sauge", .30), (-.085, "lavande", .33), (.075, "immortelle", .27), (.225, "sauge2", .31))):
        b = au(x)
        noeud = b + vec(0, -.002, -.052)
        for q in range(2):                                                          # le lien fait le tour du bâton, puis de la botte
            a = np.linspace(0, TAU, 14)
            tube(t, np.stack([b[0] + np.full(14, .004 * (q - .5)), b[1] + np.cos(a) * .0110, b[2] - .0155 + np.sin(a) * .0265], 1), .0016, "Corde", 5)
        for q in range(4):
            a = np.arange(14) * TAU / 14
            tube(t, noeud + np.stack([np.cos(a) * .0135, np.sin(a) * .0125, .008 - q * .0042 + .001 * np.sin(a * 2)], 1), .0022, "Corde", 5, ferme=True, use=.3)
        tiges = 14 if sorte != "lavande" else 22
        for k in range(tiges):
            a, q = k * 2.399, ((k + .5) / tiges) ** .5
            o = _horiz(a)
            haut = noeud + o * .0105 * q + vec(0, 0, h(.026, .046))
            col = noeud + o * .0098 * q
            l = long * h(.78, 1.04)
            fin = noeud + o * q * h(.045, .075) + vec(0, 0, -l)
            L = courbe([haut, col, col * .5 + fin * .5 + o * q * .010, fin], 3)
            tige(t, L, np.linspace(.0015, .0008, len(L)), "FeuilleMorte" if k % 4 == 0 else "Tige", 4, (0, .7), .25)
            d = unit(L[-1] - L[-3])
            if sorte == "lavande":
                T = repere(d)
                for e in range(6):
                    for g in range(4):
                        v = cos(g * pi / 2 + e) * T[0] + sin(g * pi / 2 + e) * T[1]
                        lame(t, fin - d * (.046 - e * .0085), v + d * 1.2, d, .0095, .0058, "FleurSauge", (.5, 1., .4), 2, 2, 0., 0., use=(.6, .7), sale=h(.15, .5), alea=h(.1, .7))
            elif sorte == "immortelle":
                if k % 3 < 2:
                    for g in range(2):
                        p = fin + _horiz(a + g * 2) * .010 * g - d * .012 * g
                        tige(t, [fin - d * .03, p], .0007, "Tige", 3, (.6, .7))
                        pose_gabarit(t, _marguerite(9, 2), p, repere(d + o * .4, o + 1e-3), h(.014, .019), ("FleurAmbre", "FeuilleMorte", "Tige"), (.6, .7), h(.1, .4), h())
                for e in range(4):
                    lame(t, L[-2 - e] if e < 3 else L[3], o * .6 + d * .8, o, .030, .0045, "Sauge", F_ETROITE, 2, 3, .4, .5, use=(.3, .5), sale=.4)
            else:
                for e in range(6):
                    c = L[2 + int(e * (len(L) - 3) / 5)]
                    for g in (0, pi):
                        v = _horiz(a + e * 1.57 + g)
                        ll = h(.044, .068) * (.7 + .3 * (e < 5))
                        mort = h() < (.16 if sorte == "sauge" else .35)
                        lame(t, c, v * .62 + d * .9, v - d * .5, ll, ll * h(.28, .40), "FeuilleMorte" if mort else "Sauge" if sorte == "sauge" else "Herbe", F_SAUGE, 4, 3, h(.4, .9), h(-.3, .5), .08, use=(.2 + .1 * e, .35 + .1 * e), sale=h(.1, .4) + .35 * mort, ronge=.1)
                if sorte == "sauge" and k % 5 == 0:
                    epi(t, fin - d * .004, d, .080, (.7, .85), 5, .017, fane=.75)
    return t


def _polygone(c, autres, boite):
    """Cellule de Voronoï de c, découpée dans une boîte."""
    x0, x1, z0, z1 = boite
    poly = [vec(x0, z0), vec(x1, z0), vec(x1, z1), vec(x0, z1)]
    for o in autres:
        m, n = (c + o) / 2, o - c
        out = []
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            da, db = np.dot(a - m, n), np.dot(b - m, n)
            if da <= 0:
                out.append(a)
            if da * db < 0:
                out.append(a + (b - a) * da / (da - db))
        poly = out
        if len(poly) < 3:
            break
    return poly


def _buche(t, poly, y0, y1, coeur, rond):
    """Bûche fendue : écorce loin du cœur, faces claires du fendoir ailleurs, cernes centrés sur le cœur au bout."""
    h = t.h
    P = np.array(poly)
    c = P.mean(0)
    P = c + (P - c) * (1 - .0032 / max(.01, np.abs(P - c).max()))
    for _ in range(2 if rond else 1):                                               # coins adoucis
        Q = np.roll(P, -1, 0)
        k = .25 if rond else .10
        P = np.stack([P * (1 - k) + Q * k, P * k + Q * (1 - k)], 1).reshape(-1, 2)
    d = np.linalg.norm(P - coeur, axis=1)
    while len(P) > 12:
        i = int(np.argmin(np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)))
        P, d = np.delete(P, i, 0), np.delete(d, i)
    n = len(P)
    ecorce = d > max(d.max() * .74, .028)
    ys = np.array([0, .004, .25, .5, .75, .996, 1]) * (y1 - y0) + y0
    g = int(h(0, 1e5))
    cintre = h(-.003, .003)
    A = np.zeros((7, n, 3))
    for i, y in enumerate(ys):
        q = c + (P - c) * (.955 if i in (0, 6) else 1)
        A[i] = np.c_[q[:, 0], np.full(n, y), q[:, 1] + cintre * sin(pi * i / 6)]
    dehors = unit(np.c_[P - c, np.zeros(n)])[:, (0, 2, 1)]
    bosse = nuage(A * vec(1, .35, 1), 42, g, 3) * np.where(ecorce, .0042, .0022)
    A += dehors * (bosse - .0012)[..., None]
    deux = ecorce & np.roll(ecorce, -1)
    mats = ["Buche" if deux[j] else "Solive" for _ in range(6) for j in range(n)]
    use = np.where(ecorce, .15, .35)[None].repeat(7, 0) + np.array([.3, .3, 0, 0, 0, .3, .3])[:, None]
    A = A[:, ::-1]
    t.peau(A, [mats[i * n + (n - 2 - j) % n] for i in range(6) for j in range(n)], bouts=(False, False), use=use[:, ::-1].ravel(), sale=.08 + .2 * ecorce[::-1][None].repeat(7, 0).ravel())
    for fin, sens in ((0, 1), (6, -1)):                                              # bois de bout
        tour_ = A[fin]
        m = tour_.mean(0)
        pts = np.concatenate([tour_, (tour_ + m) / 2 + vec(0, sens * .0008, 0), [m]])
        uv = (pts[:, (0, 2)] - coeur) * vec(1, 1) + .25
        i, j = np.arange(n), (np.arange(n) + 1) % n
        f = np.concatenate([np.stack([i, j, j + n, i + n], 1), np.stack([i + n, j + n, np.full(n, 2 * n), -np.ones(n, int)], 1)])
        if sens > 0:
            f = np.concatenate([f[:n, ::-1], f[n:][:, (1, 0, 2, 3)]])
        t.pose(pts, f, uv[np.where(f < 0, f[:, :1], f)], "BoisBout", .2, h(0, .3), lisse=False)


def Buches():
    """Tas de bois fendu, rangé entre quatre piquets sur deux longrines."""
    t = Toile("Buches", 1021)
    h = t.h
    x1, z0, z1 = .500, .050, .612
    for y in (-.11, .11):
        poutre(t, (-.545, y, .025), (.545, y, .025), .055, .050, "Charpente", (0, 0, 1), .006, 1.2, fente=False, sale=.5)
    for sx in (-1, 1):
        for y in (-.11, .11):
            poutre(t, (sx * .5245, y, .0), (sx * (.5245 + .002), y, .60 + h(-.03, .018)), .042, .038, "Charpente", (0, 1, 0), .005, 1.2, fente=False, sale=.2)
    graines = []
    for r in range(5):
        for k in range(9 + r % 2):
            graines.append(vec(-.5 + (k + .5 * (1 - r % 2) + h(-.20, .20)) * .111, z0 + (r + .5 + h(-.20, .20)) * .1125))
    graines = [q for q in graines if abs(q[0]) < .52]
    for i, c in enumerate(graines):
        dessus = c[1] > z1 - .10
        if dessus and (abs(c[0]) > .40 or i % 5 == 1):
            continue                                                                # le dessus du tas est entamé
        P = _polygone(c, [o for j, o in enumerate(graines) if j != i], (-x1, x1, z0, z1))
        if len(P) < 3:
            continue
        m = np.mean(P, 0)
        sort = h()
        morceaux = []
        if sort < .30:                                                               # rondin entier
            morceaux.append((P, m + vec(h(-.008, .008), h(-.008, .008)), True))
        else:                                                                        # fendu en deux ou en trois
            parts = 2 if sort < .74 else 3
            a0 = h(0, TAU)
            for q in range(parts):
                a, b = a0 + q * TAU / parts, a0 + (q + 1) * TAU / parts
                poly = [v for v in P]
                for ang, s in ((a, 1), (b, -1)):
                    n = vec(-sin(ang), cos(ang)) * s
                    out = []
                    for u in range(len(poly)):
                        v, w = poly[u], poly[(u + 1) % len(poly)]
                        dv, dw = np.dot(v - m, n), np.dot(w - m, n)
                        if dv >= 0:
                            out.append(v)
                        if dv * dw < 0:
                            out.append(v + (w - v) * dv / (dv - dw))
                    poly = out
                    if parts == 2:
                        break
                if len(poly) >= 3:
                    morceaux.append((poly, m + unit(np.mean(poly, 0) - m) * h(-.045, .004), False))
        for poly, coeur, rond in morceaux:
            y = h(-.016, .016)
            _buche(t, poly, -.180 + y, .180 + h(-.012, .012), coeur, rond or dessus)
    for i in range(7):                                                                # éclats et écorces tombés devant
        p = vec(h(-.42, .42), -h(.165, .195), .004)
        a = h(0, TAU)
        planche(t, p, p + _horiz(a) * h(.03, .07), h(.010, .02), .005, "Solive" if i % 2 else "Buche", (0, 0, 1), .9, .03, .0015, .3, .2)
    t.volume((0, 0, .30), (1.10, .38, .60))
    return t


def Balai():
    """Balai de branches : manche écorcé, brins de bouleau serrés par trois liens d'osier, usé d'un côté."""
    t = Toile("Balai", 1031)
    h = t.h
    M = courbe([(0, 0, .36), (.006, .002, .60), (-.006, 0, .92), (.004, -.002, 1.36)], 6)
    k = np.linspace(0, 1, len(M))
    tube(t, M, .0135 - .001 * k + .0007 * np.sin(k * 31), "ChenePatine", 12, bout="BoisBout", use=np.repeat(.25 + .7 * np.exp(-((k - .62) / .16) ** 2) + .5 * np.exp(-((k - .93) / .06) ** 2), 12).clip(0, 1))
    for z, a in ((.66, 1.), (.88, 3.6), (1.12, 5.3)):                                   # nœuds du bois, ébranchés au couteau
        q = np.array([np.interp(z, M[:, 2], M[:, i]) for i in range(3)])
        tube(t, [q + _horiz(a) * .009, q + _horiz(a, .2) * .0155], [.0065, .0045], "ChenePatine", 8, bout="BoisBout", use=.7)
    corde(t, courbe([(.010, 0, 1.318), (.030, .002, 1.345), (.034, 0, 1.385), (.012, .002, 1.405), (-.018, 0, 1.385), (-.020, -.002, 1.345), (-.008, 0, 1.318)], 5), .0032, tours=60, cotes=4)
    for q in range(3):
        a = np.arange(14) * TAU / 14
        tube(t, np.stack([np.cos(a) * .0140 + .0035, np.sin(a) * .0140 - .0015, 1.314 + .0052 * q + a * 0], 1), .0026, "Corde", 5, ferme=True)
    n = 62
    for i in range(n):
        a, q = i * 2.399, ((i + .5) / n) ** .5
        o = _horiz(a)
        haut = o * (.013 + .019 * q) + vec(0, 0, h(.47, .55))
        col = o * (.013 + .017 * q) + vec(0, 0, .41)
        lien = o * (.006 + .026 * q) + vec(0, 0, .33)
        usure = .035 * max(0, cos(a)) * q
        bout = o * vec(1.25, .62, 0) * q * h(.10, .135) + vec(.022, 0, .002 + usure + h(0, .012) * (i % 4 > 0))
        L = courbe([haut, col, lien, lien * .5 + bout * .5 + o * .012 * q + vec(h(-.01, .01), h(-.01, .01), 0), bout], 3)
        tige(t, L, np.linspace(.0037, .0013, len(L)) * h(.8, 1.15), "TigeBois", 4, (0, .25), h(0, .3))
        for e in range(2):                                                                # brindilles
            j = 7 + 2 * e
            b = a + h(-1, 1)
            p = L[j]
            f = p * .25 + vec(bout[0], bout[1], 0) * .75 + _horiz(b) * h(.012, .035) + vec(0, 0, max(.002, L[j][2] * h(.1, .4)))
            tige(t, [p, p * .5 + f * .5 + _horiz(b) * .008, f], [.0012, .0009, .0005], "TigeBois", 4, (.1, .35), h(0, .3))
    for z, r, tours in ((.425, .0335, 3), (.372, .0345, 3), (.318, .0365, 3)):
        a = np.linspace(0, TAU * tours, 20 * tours)
        tube(t, np.stack([np.cos(a) * r, np.sin(a) * r, z + a * .00095], 1), .0030, "Osier", 6, use=.5, sale=.1)
        tube(t, [(r * .9, -.010, z + .002), (r + .004, .002, z + .012), (r + .010, .012, z + .030)], [.0028, .0028, .0016], "Osier", 6, use=.6)
    t.volume((0, 0, .68), (.06, .06, 1.36))
    return t


def Lierre0():
    return Lierre(0)


def Lierre1():
    return Lierre(1)


def Lierre2():
    return Lierre(2)


def Lierre3():
    return Lierre(3)


def Lierre4():
    return Lierre(4)


PIECES = {f.__name__: f for f in (
    SaugeA, SaugeB, SaugeC, Fougere, Lavande, Eglantine, Herbes, MousseA, MousseB, MoussesToit, MoussesPierre, FeuillesMortes, Jardiniere, JardinierePlantee,
    PotA, PotB, PotC, PotPlanteA, PotPlanteB, JarreLavande, JarreFleurs, LierrePoteau, Grimpante, Lierre0, Lierre1, Lierre2, Lierre3, Lierre4,
    Tonneau, Seau, Arrosoir, Caisse, Corbeille, HerbesSechees, Buches, Balai)}


def tout():
    return {n: f() for n, f in PIECES.items()}
