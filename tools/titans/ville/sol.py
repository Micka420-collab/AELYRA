# SPDX-License-Identifier: GPL-3.0-or-later
"""Le sol d'Ostrelle : rues bombées, places, jardins, et le Titan qui affleure sous le pavé.

    python -m tools.titans.ville.sol            # contrôle toutes les dalles d'actifs
    python -m tools.titans.ville.sol Sol_2_1    # une seule

La ville entière est un seul maillage plan : on y jette les lignes qui comptent (bords de chaussée, bordures, cercles du
cadran, lisières d'herbe, limites de dalles), une triangulation contrainte les respecte toutes, puis chaque triangle
demande au plan ce qu'il est. Les raccords sont donc exacts par construction, d'une matière à l'autre et d'une dalle à
l'autre. Par-dessus viennent les pierres posées une à une : bordures, trottoirs, seuils, traverses, pas japonais.

Repère : celui de la ville dans Blender (x vers la tête, y vers bâbord), sol à z = 0, terrasse à z = 12. Rien ne s'écarte
de plus de six centimètres du plan de marche : les collisions sont ces plans, exacts, et l'œil a le relief.
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np

from ..commun.actif import Actif, main
from ..commun.forge import Forge, lineaire, unitaire
from .rue_outils import LARGEURS, OS, TRAITS, reunir  # charge bpy, dont mathutils a besoin
from .sol_plan import BORDURE, CANIVEAU, ECART, FACADE, PLACE_R, PLAQUES, R_PLAQUE, RIVE, TAU, VOIES, distance_segment, plan, rectangle

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

NIVEAUX = 3
PAS_X, PAS_Y = 70.0, 76.0                    # taille d'une dalle d'actif
X0, Y0, NX, NY = -210.0, -152.0, 6, 4

# Teintes : elles se multiplient aux textures.
BLEU, BLEU_NUIT, IVOIRE = "#6F8FBF", "#4F6A95", "#FFF6E6"
EMAUX = {"ostrelle": "#3B4C9C", "cindre": "#D2552A", "vesperine": "#7A45A0", "aumelin": "#E58FA8"}
HAUT_RUE = 0.022                             # le milieu d'une rue, et toute place
LISIERE = (None, 0.20, 0.36)                 # de loin, la part de brun que les lisières donnent à l'herbe
VOIE_LOIN = "#C1BFC1"                        # de très loin, laiton et traverses fondus dans le pavé
# De loin, les matières rares d'une dalle passent sous une voisine, à couleur moyenne égale : autant d'appels de dessin en moins.
FONDUES = ({}, {"tuile": OS, "carapace": OS, "bois_sombre": "terre"}, {"tuile": OS, "carapace": OS, "laiton": OS, "dalle": OS})
MARTEL = 2.6                                 # le laiton du sol est martelé plus fin que celui des portes

# Le cadran de la Place de l'Heure, en mètres depuis la tour. Midi regarde la tête du Titan.
CADRAN = dict(tour=5.6, socle=6.9, filet=7.1, pointe=17.2, diagonale=14.6, creux=8.7, heures=(17.45, 20.25), bague=20.5,
              repos=24.35, lisere=24.6, voie=25.6, ronde_centre=(-1.9, 1.3), ronde_r=12.5, ronde_l=0.46)


# ------------------------------------------------------------------------------------------------ hasard et bruit
def bruit(P, maille, graine=0):
    """Bruit de valeur, de 0 à 1, le même à chaque appel."""
    q = np.asarray(P, float) / maille
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(a, b):
        x = (a * 73856093) ^ (b * 19349663) ^ (graine * 83492791 + 12345)
        x = (x ^ (x >> 13)) * 1274126177 & 0x7FFFFFFF
        return ((x ^ (x >> 16)) & 0xFFFF) / 65535.0
    a, b = i[..., 0], i[..., 1]
    u, v = f[..., 0], f[..., 1]
    return (h(a, b) * (1 - u) + h(a + 1, b) * u) * (1 - v) + (h(a, b + 1) * (1 - u) + h(a + 1, b + 1) * u) * v


def nuage(P, maille, graine=0):
    return 0.55 * bruit(P, maille, graine) + 0.30 * bruit(P, maille * 0.47, graine + 1) + 0.15 * bruit(P, maille * 0.21, graine + 2)


def doux(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def onde(P, l):
    """Le sol des jardins ondule de quelques centimètres dès qu'on s'écarte des bords. `l` : distance au bord le plus proche."""
    return 0.008 + doux(0.0, 2.0, l) * ((nuage(P, 7.0, 60) - 0.5) * 0.075 - 0.004)


def melanger(a, b, t):
    return lineaire(a) * (1 - np.asarray(t)[..., None]) + lineaire(b) * np.asarray(t)[..., None]


# ------------------------------------------------------------------------------------------------ hauteurs
def z_chaussee(dc):
    """Bombement : quatre centimètres du caniveau au milieu, qui se perd dès qu'on est à plus de 2,60 m du bord."""
    t = np.clip(-np.asarray(dc, float) / 2.6, 0, 1)
    return -0.02 + (HAUT_RUE + 0.02) * t * (2 - t)


def z_trottoir(dc):
    """Le trottoir descend d'un centimètre et demi vers les façades."""
    return 0.022 - 0.014 * np.clip((np.asarray(dc, float) - BORDURE) / (FACADE - BORDURE), 0, 1)


def z_bord(dc, ds=0.0):
    """Du caniveau au pied des façades."""
    dc = np.asarray(dc, float)
    creux = np.interp(dc, [0, CANIVEAU, CANIVEAU + 0.02, BORDURE], [-0.02, -0.036, -0.036, 0.022])
    return np.where(dc < BORDURE, creux, z_trottoir(dc))


# ------------------------------------------------------------------------------------------------ lignes
def raffiner(l, pas, ferme=False):
    """Coupe les segments plus longs que `pas`."""
    l = np.asarray(l, float)
    if ferme:
        l = np.vstack([l, l[:1]])
    out = []
    for a, b in zip(l[:-1], l[1:]):
        n = max(1, int(math.ceil(np.hypot(*(b - a)) / pas - 1e-6)))
        out.append(a + (b - a) * (np.arange(n) / n)[:, None])
    if not ferme:
        out.append(l[-1:])
    return np.vstack(out)


def couper_aux_dalles(l, ferme=False):
    """Ajoute un sommet partout où la ligne passe d'une dalle d'actif à la suivante : aucune face ne déborde chez la voisine."""
    l = np.asarray(l, float)
    q = np.vstack([l, l[:1]]) if ferme else l
    out = []
    for a, b in zip(q[:-1], q[1:]):
        t = [0.0]
        for i, o, pas in ((0, X0, PAS_X), (1, Y0, PAS_Y)):
            if abs(b[i] - a[i]) > 1e-9:
                u, v = sorted(((a[i] - o) / pas, (b[i] - o) / pas))
                t += [(o + k * pas - a[i]) / (b[i] - a[i]) for k in range(math.ceil(u), math.floor(v) + 1)]
        lon = float(np.hypot(*(b - a)))
        t = [0.0] + sorted(x for x in t[1:] if 0.05 < x * lon < lon - 0.05)                    # un sommet déjà sur la coupe n'est pas doublé
        out += [a + (b - a) * x for x in t]
    if not ferme:
        out.append(q[-1])
    return np.array(out)


def hors_plaques(l):
    """Les morceaux d'une ligne de rail qui restent hors des plaques tournantes, coupés au ras de leur cercle."""
    morceaux = [np.asarray(l, float)]
    for c in PLAQUES:
        suite = []
        for q in morceaux:
            a, u = q[:-1], np.diff(q, axis=0)
            A, B, C = np.sum(u * u, 1), np.sum((a - c) * u, 1), np.sum((a - c) ** 2, 1) - R_PLAQUE ** 2
            D = np.sqrt(np.maximum(B * B - A * C, 0))
            t = np.stack([(-B - D) / A, (-B + D) / A], 1)
            coupes = sorted(i + x for i in range(len(a)) if B[i] ** 2 > A[i] * C[i] for x in t[i] if 0 < x < 1)
            if not coupes:
                suite.append(q)
                continue
            s = [0.0, *coupes, float(len(a))]
            for s0, s1 in zip(s[:-1], s[1:]):
                x = np.array([s0, *(k for k in range(len(q)) if s0 < k < s1), s1])
                m = np.stack([np.interp(x, np.arange(len(q)), q[:, k]) for k in (0, 1)], 1)
                if np.hypot(*((m[0] + m[1]) / 2 - c)) > R_PLAQUE:
                    suite.append(m)
        morceaux = suite
    return morceaux


def cercle_pts(c, r, n, phase=0.0):
    a = np.arange(n) / n * TAU + phase
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)


def polaire(r, a):
    """Point du plan ; `a` en radians, 0 vers la tête, positif vers bâbord."""
    return np.stack(np.broadcast_arrays(np.asarray(r) * np.cos(a), np.asarray(r) * np.sin(a)), -1)


def dans_polygone(P, poly):
    """Pair-impair, vectorisé."""
    x, y = P[:, 0], P[:, 1]
    q = np.asarray(poly, float)
    a, b = q, np.roll(q, -1, axis=0)
    out = np.zeros(len(P), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        c = (y0 > y) != (y1 > y)
        if c.any():
            out[c] ^= x[c] < (x1 - x0) * (y[c] - y0) / (y1 - y0) + x0
    return out


class Trame:
    """Ce qu'on donne à la triangulation : des points et des lignes."""

    def __init__(self, pas):
        self.pas, self.P, self.E, self.n = pas, [], [], 0

    def ligne(self, l, ferme=False, pas=None):
        q = raffiner(l, pas or self.pas, ferme)
        k = len(q)
        if k < 2:
            return
        i = np.arange(k if ferme else k - 1)
        self.P.append(q)
        self.E.append(np.stack([self.n + i, self.n + (i + 1) % k], 1))
        self.n += k

    def semis(self, Q, ecart):
        """Ajoute des points libres, loin des lignes."""
        from scipy.spatial import cKDTree
        P, E = np.vstack(self.P), np.vstack(self.E)
        a, b = P[E[:, 0]], P[E[:, 1]]
        n = np.maximum(1, (np.hypot(*(b - a).T) / 0.5).astype(int))
        i = np.repeat(np.arange(len(E)), n + 1)
        t = (np.arange(len(i)) - np.repeat(np.concatenate([[0], np.cumsum(n + 1)[:-1]]), n + 1)) / n[i]
        d, _ = cKDTree(a[i] + (b[i] - a[i]) * t[:, None]).query(Q)
        Q = Q[d > ecart]
        self.P.append(Q)
        self.n += len(Q)

    def trianguler(self):
        P, E = np.vstack(self.P), np.vstack(self.E)
        r = delaunay_2d_cdt([Vector(p) for p in P], [tuple(map(int, e)) for e in E], [], 0, 5e-4, False)
        V = np.array([tuple(v) for v in r[0]], float)
        T = np.array([tuple(t) for t in r[2]], int)
        q = V[T]
        aire = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
        T[aire < 0] = T[aire < 0][:, ::-1]
        return V, T[np.abs(aire) > 1e-7]


# ------------------------------------------------------------------------------------------------ le relevé
class Releve:
    """Ce que le plan a de cher à calculer, gardé d'un niveau de détail à l'autre : champs de distance et contours."""

    def __init__(self):
        self.p = p = plan()
        self.pas = 0.5
        self.x0, self.y0 = -214.0, -156.0
        nx, ny = int(428 / self.pas) + 1, int(312 / self.pas) + 1
        X, Y = np.meshgrid(self.x0 + np.arange(nx) * self.pas, self.y0 + np.arange(ny) * self.pas, indexing="ij")
        self.G = np.stack([X, Y], -1)
        self.dc, self.ds, self.dr = p.chaussee(self.G), p.trottoir(self.G), p.rive(self.G)
        self.ds0 = p.trottoir(self.G, parvis=False)                            # le pied des façades, sans parvis ni allées
        self.coeur()
        self.libre_herbe = np.minimum.reduce([self.ds, self.dr - RIVE, self.mur - 2.5, self.corniche - 2.2, self.carre])     # à plat sous les carrés de potager
        self.bornes = self.poser_bornes()
        self.porches = self.ranger_facades()

    def ranger_facades(self):
        """Les façades d'une même rangée, mises bout à bout avec leurs venelles : (angle, avancée, début, fin). On pave derrière elles : une
        arcade, un porche, une entrée en retrait ne laissent pas voir la terre, et la venelle commence par un seuil de pavés."""
        out = []
        for h in sorted(self.p.maisons, key=lambda h: (round(math.degrees(h.angle) % 360, 1), round(float(h.seuil @ h.devant)), float(h.seuil @ h.droite))):
            o, s = float(h.seuil @ h.devant), float(h.seuil @ h.droite)
            r = out[-1] if out else None
            if r and abs(r[0] - h.angle) < 0.004 and abs(r[1] - o) < 0.06 and -0.5 < s - h.l / 2 - r[3] < 1.6:      # venelle de 1,40 m comprise
                r[3] = s + h.l / 2
            else:
                out.append([h.angle, o, s - h.l / 2, s + h.l / 2])
        return out

    def sous_facade(self, P):
        """Pour chaque point, la rangée qui l'abrite, ou -1."""
        k = np.full(len(P), -1)
        for i, (a, o, s0, s1) in enumerate(self.porches):
            s, n = P @ (math.cos(a), math.sin(a)), P @ (math.sin(a), -math.cos(a))
            k[(s > s0) & (s < s1) & (n < o + 0.4) & (n > o - PORCHE_P)] = i
        return k

    def a_decouvert(self, l, ferme):
        """Les morceaux d'une ligne de jardin que ne recouvrent ni les maisons, ni le pavé de leurs façades, ni un trottoir, ni la bande du bord."""
        q = np.vstack([l, l[:1]]) if ferme else l
        cache = (self.sous_facade(q) >= 0) | (self.en(self.maisons, q) < -0.3) | (self.en(self.ds, q) < -0.2) | (self.en(self.dr, q) < RIVE - 0.2)
        vu = np.concatenate([[False], ~(cache[:-1] & cache[1:]), [False]])
        out = [q[i:j + 1] for i, j in zip(np.flatnonzero(vu[1:] & ~vu[:-1]), np.flatnonzero(vu[:-1] & ~vu[1:]))]
        if ferme and len(out) > 1 and vu[1] and vu[-2]:
            out[0] = np.vstack([out.pop(), out[0][1:]])
        return out

    def poser_bornes(self):
        """Tous les vingt mètres de la Grande Ligne et de la rue du Ponton, sauf là où une rose, une côte ou une plaque tournante occupe déjà le sol."""
        p = self.p
        out = []
        for q in [(float(x), 0.0) for x in (*range(40, 200, 20), -40)] + [(0.0, -float(y)) for y in range(40, 150, 20)]:
            q = np.array(q)
            if min(np.hypot(*(q - c)) for c, _, _ in p.carrefours) < 3.2 or min(np.hypot(*(q - c)) for c in PLAQUES) < 6.2 or np.hypot(*(q - p.places[1][1])) < 15:
                continue
            if min(np.hypot(*(q - c)) for _, c, _ in p.cotes()) < 1.4:
                continue
            out.append(q)
        return out

    def contours(self, champ, niveau, tol=0.015):
        from skimage.measure import approximate_polygon, find_contours
        out = []
        for c in find_contours(champ, niveau):
            q = approximate_polygon(c, tol / self.pas)
            ferme = np.allclose(q[0], q[-1])
            q = q * self.pas + (self.x0, self.y0)
            if len(q) >= (4 if ferme else 2):
                out.append((q[:-1] if ferme else q, ferme))
        return out

    def fenetre(self, q, rx, ry=None):
        """Les cases du relevé à moins de (rx, ry) du point q."""
        i0, i1 = (int(np.clip(round((q[0] + s * rx - self.x0) / self.pas), 0, self.G.shape[0])) for s in (-1, 1))
        j0, j1 = (int(np.clip(round((q[1] + s * (ry or rx) - self.y0) / self.pas), 0, self.G.shape[1])) for s in (-1, 1))
        return slice(i0, i1 + 1), slice(j0, j1 + 1)

    def en(self, champ, P):
        """Lecture bilinéaire d'un champ."""
        from scipy.ndimage import map_coordinates
        q = (np.asarray(P, float) - (self.x0, self.y0)) / self.pas
        return map_coordinates(champ, [q[..., 0], q[..., 1]], order=1, mode="nearest")

    # ---------------------------------------------------------- cœurs d'îlot
    def coeur(self):
        """Jardins, sentiers et terre nue : où l'on marche, où l'on cultive, où l'herbe a gagné."""
        from scipy import ndimage
        from skimage.graph import MCP_Geometric
        p, G = self.p, self.G
        x0, x1, y0, y1 = p.terrasse
        mur = np.where((G[..., 0] > x1 - 1) & (np.abs(G[..., 1]) < y1 + 6) | (np.abs(G[..., 1]) > y1 - 1) & (G[..., 0] < x1 + 6),
                       np.hypot(np.maximum(G[..., 0] - x1, 0), np.maximum(np.abs(G[..., 1]) - y1, 0)), 99.0)
        self.mur = np.where(p.en_haut(G), 99.0, mur)                       # distance au pied du mur de la terrasse, vu d'en bas
        haut = p.en_haut(G)
        self.corniche = np.where(haut, np.minimum(x1 - G[..., 0], y1 - np.abs(G[..., 1])), 99.0)   # distance au bord de la terrasse, vu d'en haut
        maisons = np.full(G.shape[:2], 99.0)
        for h in p.maisons:
            w = self.fenetre(h.c, 11)
            maisons[w] = np.minimum(maisons[w], h.distance(G[w]))
        self.maisons = maisons
        terrains = np.min([t.distance(G) for t in p.terrains], 0)
        arbres = np.full(G.shape[:2], 99.0)
        for q, e in p.arbres:
            w = self.fenetre(q, 6)
            arbres[w] = np.minimum(arbres[w], np.hypot(G[w][..., 0] - q[0], G[w][..., 1] - q[1]) - 0.55 * e)
        self.arbres = arbres
        guichets = np.min([g.distance(G) for g in p.guichets], 0)
        rampe = p.dans_rampe(G, 1.0)
        dedans = (self.ds > 0) & (self.dr > RIVE) & (self.mur > 2.6) & (self.corniche > 2.3) & ~rampe
        self.dedans = dedans
        passe = dedans & (maisons > 0.28) & (terrains > 0.5) & (arbres > 0.35) & (guichets > 0.3)
        libre = ndimage.distance_transform_edt(np.pad(passe, 1))[1:-1, 1:-1] * self.pas
        self.libre = libre
        alea = np.random.default_rng(71)

        # Les clairières : le plus loin possible de tout, une tous les vingt-cinq mètres.
        centres = []
        c = np.where(libre > 1.7, libre + 0.8 * bruit(G, 9.0, 3), 0)
        while len(centres) < 64:
            k = np.unravel_index(np.argmax(c), c.shape)
            if c[k] <= 0:
                break
            centres.append(G[k].copy())
            w = self.fenetre(G[k], 26)
            c[w] = np.where(np.hypot(G[w][..., 0] - G[k][0], G[w][..., 1] - G[k][1]) < 26, 0, c[w])
        self.centres = centres

        # Les sentiers : de chaque clairière vers la rue ou la rive, par deux ou trois brèches bien séparées.
        cout = np.where(passe, 1 + 2.2 * np.exp(-libre / 0.8) + 0.5 * nuage(G, 5.0, 8), np.inf)
        seuil = ndimage.binary_dilation(dedans, iterations=1) & ~dedans & (self.dc > 0.3) & (self.dr > 1.0) & ~rampe
        cout[seuil] = 1.0
        self.sentiers = []
        for o in centres:
            i, j = np.round((o - (self.x0, self.y0)) / self.pas).astype(int)
            r = int(34 / self.pas)
            i0, j0 = max(0, i - r), max(0, j - r)
            bloc = cout[i0:i + r, j0:j + r]
            m = MCP_Geometric(bloc)
            loin, _ = m.find_costs([(i - i0, j - j0)])
            but = np.where(seuil[i0:i + r, j0:j + r], loin, np.inf)
            angles = []
            for _ in range(3 if libre[i, j] > 5.0 else 2):
                k = np.unravel_index(np.argmin(but), but.shape)
                if not np.isfinite(but[k]) or but[k] > 34 / self.pas * 1.6:
                    break
                ch = np.array(m.traceback(k), float)
                q = (ch + (i0, j0)) * self.pas + (self.x0, self.y0)
                self.sentiers.append(self._lisser(q))
                d = G[k[0] + i0, k[1] + j0] - o
                angles.append(math.atan2(d[1], d[0]))
                g = G[i0:i + r, j0:j + r] - o
                a = np.arctan2(g[..., 1], g[..., 0])
                but = np.where(np.abs((a - angles[-1] + math.pi) % TAU - math.pi) < 1.25, np.inf, but)
        # D'une clairière à sa voisine, quand rien ne les sépare.
        for u in range(len(centres)):
            for v in range(u + 1, len(centres)):
                a, b = centres[u], centres[v]
                l = np.hypot(*(b - a))
                if l < 27:
                    t = np.linspace(0, 1, 60)[:, None]
                    q = a + (b - a) * t
                    if (self.en(libre, q) > 0.7).all():
                        n = np.array([-(b - a)[1], (b - a)[0]]) / l
                        self.sentiers.append(q + n * np.sin(t * math.pi) * alea.uniform(-1, 1) * 0.6)
        pas = np.full(G.shape[:2], 99.0)
        if self.sentiers:
            from scipy.spatial import cKDTree
            tout = np.vstack([raffiner(s, 0.25) for s in self.sentiers])
            m = dedans
            pas[m] = cKDTree(tout).query(G[m], distance_upper_bound=6)[0]
            pas = np.where(np.isfinite(pas), pas, 99.0)
        self.pas_sentier = pas

        # Les carrés de potager : des rectangles à l'équerre de la grille, au bord des clairières.
        self.potagers = []
        pris = np.zeros(libre.shape, bool)
        for o in centres:
            for essai in range(40):
                if sum(np.hypot(*(o - q[0])) < 12 for q in self.potagers) >= 2:
                    break
                l, w = alea.uniform(3.2, 6.0), alea.uniform(2.4, 3.6)
                if alea.random() < 0.5:
                    l, w = w, l
                a = alea.uniform(0, TAU)
                q = o + np.array([math.cos(a), math.sin(a)]) * alea.uniform(2.6, 7.5)
                m = self.fenetre(q, l / 2 + 0.3, w / 2 + 0.3)
                if passe[m].size and passe[m].all() and not pris[m].any() and pas[m].min() > 0.75 and libre[m].min() > 0.45:
                    self.potagers.append((q, l, w))
                    pris[self.fenetre(q, l / 2 + 1.1, w / 2 + 1.1)] = True
        carre = np.full(libre.shape, 99.0)
        for q, l, w in self.potagers:
            m = self.fenetre(q, l / 2 + 4, w / 2 + 4)
            d = G[m] - q
            x, y = np.abs(d[..., 0]) - l / 2, np.abs(d[..., 1]) - w / 2
            carre[m] = np.minimum(carre[m], np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0))
        self.carre = carre

        # La terre nue : pied des murs, dessous des arbres, bords des sentiers et des carrés, plaques d'usure.
        n = nuage(G, 2.2, 21) - 0.5
        terre = np.maximum.reduce([1 - maisons / 0.75, 1 - (arbres + 0.1) / 1.25, 1 - pas / 0.95, 1 - carre / 0.55, 1.5 * (nuage(G, 11.0, 40) - 0.60) * 3.2])
        terre = np.where(terrains < 0.3, 0.2 + 1.2 * (nuage(G, 6.0, 44) - 0.45), terre)
        terre = np.where(maisons < 0, 1.0, terre + 0.9 * n)
        terre = ndimage.gaussian_filter(terre, 0.8)
        self.terre = np.where(dedans, terre, np.maximum(terre, 0.2))

    @staticmethod
    def _lisser(q):
        from scipy.ndimage import gaussian_filter1d
        if len(q) < 6:
            return q
        s = gaussian_filter1d(q, 3.0, axis=0, mode="nearest")
        s[0], s[-1] = q[0], q[-1]
        return s[:: max(1, len(s) // 40)] if len(s) > 80 else s


@lru_cache(maxsize=1)
def releve() -> Releve:
    return Releve()


# ------------------------------------------------------------------------------------------------ le dessin des places
def etoile_points():
    """Contour de la grande étoile et ses huit arêtes : les pointes de l'axe et de la traverse sont plus longues."""
    c = CADRAN
    pts, aretes = [], []
    for k in range(8):
        a = k * TAU / 8
        bout = polaire(c["pointe"] if k % 2 == 0 else c["diagonale"], a)
        pts += [bout, polaire(c["creux"], a + TAU / 16)]
        aretes.append((polaire(c["filet"], a), bout))
    return np.array(pts), aretes


def doigts():
    """La main du Parvis : quatre doigts et un pouce tendus vers le ponton, entre les deux voies. Rend des polygones."""
    out = []
    for (x0, y0), (x1, y1), w0, w1 in (((-1.62, -130.6), (-2.10, -137.2), 0.50, 0.33), ((-0.60, -131.15), (-0.74, -139.3), 0.55, 0.36), ((0.52, -131.2), (0.68, -139.6), 0.56, 0.37), ((1.56, -130.75), (2.02, -138.3), 0.53, 0.35), ((2.30, -127.6), (2.95, -131.2), 0.50, 0.32)):
        a, b = np.array([x0, y0]), np.array([x1, y1])
        d = unitaire(b - a)
        n = np.array([-d[1], d[0]])
        t = np.linspace(0, 1, 8)
        # Trois phalanges : le doigt se pince à chaque pli.
        w = (w0 + (w1 - w0) * t) * (1 - 0.20 * np.exp(-((t - 0.38) / 0.06) ** 2) - 0.18 * np.exp(-((t - 0.70) / 0.06) ** 2))
        axe = a + (b - a) * t[:, None] + n * (0.10 * np.sin(t * math.pi))[:, None] * np.sign(x1)
        bout = [b + (n * math.cos(k) + d * math.sin(k)) * w[-1] for k in np.linspace(0, math.pi, 7)[1:-1]]
        out.append(np.vstack([axe - n * w[:, None], np.array(bout[::-1]), (axe + n * w[:, None])[::-1]]))
    return out


VAGUES = tuple((r, 0.17 * (1 + 0.3 * k), 11 + 2 * k, 0.7 * k) for k, r in enumerate((4.9, 6.9, 9.1, 11.4)))     # rayon, creux, nombre, phase
VAGUE_C = np.array([0.6, -127.2])                                                                               # jamais au centre exact


def vague(k, a, bord):
    r, h, n, f = VAGUES[k]
    # Une vague penche : la crête roule vers l'avant.
    return r + h * np.sin(n * a + f + 0.55 * np.sin(n * a + f)) + bord * (0.16 + 0.06 * np.cos(n * a + f))


def houle(a, bord):
    """La frise de la Place de l'Heure : vingt-quatre vagues, une par heure du jour, entre l'anneau et les étals."""
    f = 24 * a + 0.6
    return 22.4 + 0.66 * np.sin(f + 0.5 * np.sin(f)) + bord * (0.21 + 0.11 * np.cos(f + 0.4))


# ------------------------------------------------------------------------------------------------ la pose
PORCHE_P = 4.4                                                                    # sur quelle profondeur on pave sous une façade
VIDE, CHAUSSEE, EAU, LIT, TROTTOIR, BANDE, PIED, HERBE, TERRE, PLACE, LAITON, BLEUE, NUIT, OSSEUX, ANNEAU, EMAIL, PORCHE = range(17)


class Paveur:
    """Pose le sol à un niveau de détail donné. Tout part dans une seule forge, découpée ensuite en dalles d'actifs."""

    def __init__(self, d: int):
        self.d, self.r = d, releve()
        self.p = self.r.p
        self.f = Forge("SM_AEL_OST_Sol", d, 29)
        self.alea = np.random.default_rng(907)
        self.base()
        if d < 2:
            self.dalles()
            self.bordures()
        self.voies()
        self.cadran()
        self.regle()
        self.carrefours()
        if d < 2:
            self.seuils()
            self.bornes()
            self.jardins()
            self.copistes()
        self.affleurements()
        self.nez()
        if d == 0:
            self.joints()
        self.redresser()
        reunir(self.f, FONDUES[d])

    def redresser(self):
        """Toute face tourne dans le sens de sa normale : le contour des filets et des chants dépend du sens de la ligne qu'ils suivent."""
        for i, (p, n, uv, c, m) in enumerate(self.f.lots):
            g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            if p.shape[1] > 3:
                g = g + sum(np.cross(p[:, k] - p[:, 0], p[:, k + 1] - p[:, 0]) for k in range(2, p.shape[1] - 1))
            s = np.sum(g * n.mean(1), 1) < 0
            if s.any():
                p, n, uv, c = (x.copy() for x in (p, n, uv, c))
                for x in (p, n, uv, c):
                    x[s] = x[s][:, ::-1]
                self.f.lots[i] = (p, n, uv, c, m)

    # -------------------------------------------------------------- outils de pose
    def zs(self, P):
        """Hauteur d'une chaussée ou d'une place au point P."""
        P = np.asarray(P, float)
        return z_chaussee(self.p.chaussee(P)) + self.p.z(P)

    def zb(self, P):
        """Hauteur d'un trottoir au point P."""
        P = np.asarray(P, float)
        return z_bord(self.p.chaussee(P), 0) + self.p.z(P)

    def plats(self, Q, z, teintes, matiere=OS, leve=0.004, sens=None, mousse=0.0, normale=None):
        """Des polygones posés à plat : Q[n, k, 2], z nombre, tableau [n] ou [n, k], ou fonction. `sens` : direction du fil, [n, 2]."""
        Q = np.asarray(Q, float)
        if not len(Q):
            return
        n, k = Q.shape[:2]
        aire = np.sum(Q[..., 0] * np.roll(Q[..., 1], -1, 1) - np.roll(Q[..., 0], -1, 1) * Q[..., 1], 1)
        Q = np.where((aire < 0)[:, None, None], Q[:, ::-1], Q)
        z = z(Q) if callable(z) else np.asarray(z, float)
        z = np.broadcast_to(z[:, None] if np.ndim(z) == 1 else z, (n, k)) + leve
        u = np.tile((1.0, 0.0), (n, 1)) if sens is None else unitaire(np.asarray(sens, float))
        v = np.stack([-u[:, 1], u[:, 0]], 1)
        d = Q - Q[:, :1]
        uv = np.stack([np.sum(d * u[:, None], -1), np.sum(d * v[:, None], -1)], -1) * (MARTEL if matiere == "laiton" else 1.0) + self.alea.uniform(0, 6, (n, 1, 2))
        self.f.matiere(matiere, mousse=mousse)
        t = np.broadcast_to(np.asarray(teintes, float).reshape(-1, 1, 3), (n, k, 3))
        N = np.broadcast_to((0.0, 0.0, 1.0) if normale is None else normale, (n, k, 3))
        self.f.poser(np.concatenate([Q, z[..., None]], 2), N, uv, teinte=t)
        self.f.matiere(matiere, mousse=0.0)

    def tons(self, n, couleur=IVOIRE, clair=(0.78, 0.98), chaud=0.05):
        """n teintes de pierre, jamais deux pareilles."""
        c = lineaire(couleur) * self.alea.uniform(*clair, (n, 1))
        k = self.alea.uniform(-chaud, chaud, (n, 1))
        return np.clip(c * (1 + k * np.array([1.0, 0.1, -1.4])), 0, 1)

    # -------------------------------------------------------------- le tapis
    def lignes(self):
        d, r, p = self.d, self.r, self.p
        t = Trame((3.6, 9.0, 24.0)[d])
        for k in ((0.0, 0.45), (0.0, 0.45), (0.30,))[d]:
            for l, ferme in r.contours(r.dc, k, (0.02, 0.05, 0.25)[d]):
                t.ligne(l, ferme)
        for k in ((-1.15, -2.6), (-2.6,), ())[d]:                       # le bombement ne dépend que de cette distance : ses courbes de niveau le rendent exact
            for l, ferme in r.contours(r.dc, k, (0.05, 0.12)[d]):
                t.ligne(l, ferme, pas=(5.0, 14.0)[d])
        for l, ferme in r.contours(r.ds, 0.0, (0.04, 0.08, 0.35)[d]):
            t.ligne(l, ferme, pas=(6.0, 12.0, 24.0)[d])
        t.ligne(p.contour, True, pas=(8.0, 12.0, 24.0)[d])
        for l, ferme in r.contours(r.dr, RIVE, (0.05, 0.05, 0.60)[d]):
            t.ligne(l, ferme, pas=(6.0, 12.0, 24.0)[d])
        x0, x1, y0, y1 = p.terrasse
        bout = 197.2                                                    # la terrasse s'arrête au contour
        long = (6.0, 12.0, 30.0)[d]
        t.ligne([(x1, y0), (x1, y1)], pas=long)
        for y in (y0, y1):
            t.ligne([(-bout, y), (x1, y)], pas=long)
            s = math.copysign(1, y)
            t.ligne([(-bout, y - s * 2.2), (x1 - 2.2, y - s * 2.2)], pas=long)
            if d < 2:
                t.ligne([(-196.0, y + s * 2.5), (x1 + 2.5, y + s * 2.5)], pas=long)
        t.ligne([(x1 - 2.2, y0 + 2.2), (x1 - 2.2, y1 - 2.2)], pas=long)
        if d < 2:
            t.ligne([(x1 + 2.5, y0 - 2.5), (x1 + 2.5, y1 + 2.5)], pas=long)
        for a, b, l, _ in p.rampes:
            t.ligne(np.array([(x1, a[1] - l / 2), (a[0], a[1] - l / 2), (a[0], a[1] + l / 2), (x1, a[1] + l / 2)]), pas=long)
        if d == 0:                                                      # le pavé change de sens sous le cassis, pas à côté
            for o, u, v, demi in self.bouches():
                q = o + u * np.linspace(-demi - 1.2, demi + 1.2, 25)[:, None]
                q = q[p.chaussee(q) < 0.10]
                if len(q) > 1 and np.hypot(*q.mean(0)) > PLACE_R + 1:
                    t.ligne(q[[0, -1]], pas=4.0)
        for i in range(NX + 1):
            t.ligne([(X0 + i * PAS_X, Y0), (X0 + i * PAS_X, Y0 + NY * PAS_Y)], pas=long)
        for j in range(NY + 1):
            t.ligne([(X0, Y0 + j * PAS_Y), (X0 + NX * PAS_X, Y0 + j * PAS_Y)], pas=long)
        self.lignes_places(t)
        # Les cœurs d'îlot
        if d < 2:
            for a, o, s0, s1 in r.porches:                              # le pavé passe sous les façades
                u, n = np.array([math.cos(a), math.sin(a)]), np.array([math.sin(a), -math.cos(a)])
                t.ligne([u * s0 + n * (o + 0.4), u * s0 + n * (o - PORCHE_P), u * s1 + n * (o - PORCHE_P), u * s1 + n * (o + 0.4)], pas=12.0)
            for niveau, tol, pas in (((0.5, 0.15, 2.6), (0.12, 0.38, 7.0)), ((0.5, 0.45, 9.0),))[d]:
                for l, ferme in r.contours(r.terre, niveau, tol):
                    for q in r.a_decouvert(raffiner(l, pas, ferme), ferme):
                        t.ligne(q, pas=pas)
            for q, l, w in r.potagers:
                t.ligne(rectangle(q, l, w, 0.0), True)
        # Le semis : serré au milieu du pavé, où la couleur varie ; large dans les jardins.
        for pas, ici in (((3.6, 0), (5.4, 1)), ((10.0, 0), (12.0, 1)), ((26.0, 0), (26.0, 1)))[d]:
            g = np.stack(np.meshgrid(np.arange(-210, 210, pas), np.arange(-150, 150, pas), indexing="ij"), -1).reshape(-1, 2)
            g = g + self.alea.uniform(-0.32, 0.32, g.shape) * pas
            g = g[(p.rive(g) > 0.5) & ((r.en(r.ds, g) > 0.2) & (r.en(r.maisons, g) > -0.4) if ici else (r.en(r.dc, g) < -2.7)) & (np.hypot(*g.T) > PLACE_R)]
            t.semis(g, pas * 0.28)
        return t

    def lignes_places(self, t):
        """Le dessin des trois places : tout ce qui doit être net."""
        d, p, c = self.d, self.p, CADRAN
        n = (180, 72, 36)[d]
        rayons = (c["tour"], c["socle"], c["filet"], c["pointe"], *c["heures"], c["bague"], c["repos"], c["lisere"], PLACE_R)
        for q in rayons if d < 2 else (c["tour"], c["pointe"], c["bague"], PLACE_R):
            t.ligne(cercle_pts((0, 0), q, n, TAU / n / 2), True)
        l = c["ronde_l"]
        for q in ((-l - 0.09, -l, l, l + 0.09), (-l, l), (-l, l))[d]:
            t.ligne(cercle_pts(c["ronde_centre"], c["ronde_r"] + q, n), True)
        pts, aretes = etoile_points()
        pas = (2.0, 6, 20)[d]
        t.ligne(pts, True, pas=pas)
        for a, b in aretes:
            t.ligne([a, b], pas=pas)
        if d < 2:                                                       # des creux de l'étoile partent huit rayons d'ombre
            for k in range(8):
                a = (k + 0.5) * TAU / 8
                t.ligne([polaire(c["creux"], a), polaire(c["pointe"], a)], pas=2.6)
        if d == 0:                                                      # un voussoir par minute
            for k in range(60):
                a = (k + 0.5) * TAU / 60
                t.ligne([polaire(c["heures"][0], a), polaire(c["heures"][1], a)])
        if d < 2:                                                       # et la houle
            a = np.arange(24 * (14, 6)[d]) / (24 * (14, 6)[d]) * TAU
            for s in (-1, 1):
                t.ligne(polaire(houle(a, s), a), True)
        for (_, q, rr), nom in zip(p.places[1:], ("main", "copistes")):
            t.ligne(cercle_pts(q, 0.93 * rr - 0.9, (96, 40, 20)[d]), True)
            if d < 2:
                t.ligne(cercle_pts(q, 0.93 * rr - 1.35, (96, 40, 20)[d]), True)
        if d < 2:
            a = np.arange((200, 64)[d]) / (200, 64)[d] * TAU
            for k in range(len(VAGUES)):
                for bord in (-1, 1):
                    t.ligne(VAGUE_C + polaire(vague(k, a, bord), a), True)
            for q in doigts():
                t.ligne(q, True)
            t.ligne(cercle_pts((0, -128), 2.55, (40, 16)[d]), True)
            t.ligne(cercle_pts((0, -128), 2.35, (40, 16)[d]), True)

    def classer(self, P):
        """La nature du sol en chaque point, et une sous-variante (facette d'étoile, arc de la Ronde, vague...)."""
        d, r, p, c = self.d, self.r, self.p, CADRAN
        dc, ds = p.chaussee(P), p.trottoir(P)
        dr = p.rive(P)
        x0, x1, y0, y1 = p.terrasse
        haut = p.en_haut(P)
        mur = np.where(haut, 99.0, np.where((P[:, 0] > x1) | (np.abs(P[:, 1]) > y1), np.hypot(np.maximum(P[:, 0] - x1, 0), np.maximum(np.abs(P[:, 1]) - y1, 0)), 99.0))
        corniche = np.where(haut, np.minimum(x1 - P[:, 0], y1 - np.abs(P[:, 1])), 99.0)
        k = np.full(len(P), HERBE)
        v = np.zeros(len(P), int)
        if d < 2:
            k[r.en(r.terre, P) > 0.5] = TERRE
            k[mur < 2.5] = PIED
            k[r.sous_facade(P) >= 0] = PORCHE
        k[(corniche < 2.2) | (dr < RIVE)] = BANDE
        k[ds < 0] = TROTTOIR
        if d < 2:
            k[dc < 0.45] = EAU
        k[dc < (0 if d < 2 else 0.30)] = CHAUSSEE
        rayon = np.hypot(P[:, 0], P[:, 1])
        for (_, q, rr), nom in zip(p.places[1:], ("main", "copistes")):
            m = np.hypot(*(P - q).T)
            R = 0.93 * rr - 0.9
            k[(m < R) & (dc < 0.02)] = PLACE
            if d < 2:
                k[(m < R) & (m > R - 0.45) & (dc < 0.02)] = OSSEUX
            if nom == "main" and d < 2:
                e = P - VAGUE_C
                a, m2 = np.arctan2(e[:, 1], e[:, 0]), np.hypot(*e.T)
                for i in range(len(VAGUES)):
                    s = (m2 > vague(i, a, -1)) & (m2 < vague(i, a, 1)) & (m < R - 0.45)
                    k[s], v[s] = BLEUE, i
                pres = m < R
                for i, poly in enumerate(doigts()):
                    s = np.zeros(len(P), bool)
                    s[pres] = dans_polygone(P[pres], poly)
                    k[s], v[s] = NUIT, -1 - i
                k[m < 2.55] = LAITON
                k[m < 2.35] = NUIT
        place = rayon < PLACE_R
        if place.any():
            k[place], v[place] = self.classer_place(P[place], rayon[place])
        k[(dr <= 0) | p.dans_rampe(P)] = VIDE
        return k, v

    def classer_place(self, q, m):
        """Le cadran, du bord vers la tour."""
        d, c = self.d, CADRAN
        a = np.arctan2(q[:, 1], q[:, 0])
        pli = (a + TAU / 16) % (TAU / 8) - TAU / 16                                      # écart à l'arête la plus proche
        branche = np.round((a - pli) / (TAU / 8)).astype(int) % 8
        k, v = np.full(len(q), PLACE), np.zeros(len(q), int)
        if d < 2:
            v[(m < c["pointe"]) & (pli > 0)] = 1                                         # une moitié de chaque creux dans l'ombre : l'étoile se détache
            s = m > c["lisere"]
            k[s] = CHAUSSEE
            k[(m > c["repos"]) & (m <= c["lisere"])] = OSSEUX
            v[m > c["bague"]] = 0
        if d < 2:
            s = (m > houle(a, -1)) & (m < houle(a, 1))
            k[s], v[s] = BLEUE, 200
        k[(m > c["pointe"]) & (m < c["bague"])] = LAITON if d < 2 else BLEUE
        s = (m > c["heures"][0]) & (m < c["heures"][1])
        k[s], v[s] = BLEUE, 100 + np.floor((a[s] / TAU + 0.5 / 60) % 1 * 60).astype(int)
        e = q - c["ronde_centre"]
        ecart = np.abs(np.hypot(*e.T) - c["ronde_r"])
        if d < 2:
            s = ecart < c["ronde_l"] + 0.09
            k[s], v[s] = LAITON, 0
        s = ecart < c["ronde_l"]
        ar = (np.degrees(np.arctan2(e[:, 1], e[:, 0])) - 20) % 360
        k[s], v[s] = EMAIL, (ar[s] // 90).astype(int)
        # L'étoile passe devant l'anneau de la Ronde.
        bout = np.where(branche % 2 == 0, c["pointe"], c["diagonale"])
        u, w = m * np.cos(pli), m * np.abs(np.sin(pli))
        cu, cw = c["creux"] * math.cos(TAU / 16), c["creux"] * math.sin(TAU / 16)
        s = (w < cw * (bout - u) / (bout - cu)) & (m > c["filet"]) & (m < c["pointe"])
        k[s], v[s] = np.where(pli[s] < 0, LAITON, NUIT), 1 + branche[s]
        s = m < c["filet"]
        k[s], v[s] = np.where(m[s] < c["socle"], NUIT, LAITON), 0
        k[m < c["tour"]] = VIDE
        return k, v

    def base(self):
        V, T = self.lignes().trianguler()
        C = V[T].mean(1)
        K, W = self.classer(C)
        garde = K != VIDE
        T, C, K, W = T[garde], C[garde], K[garde], W[garde]
        self.K = K
        Q = V[T]                                              # (n, 3, 2)
        haut = self.p.en_haut(C)
        p, r = self.p, self.r
        e = 0.02
        # Les distances ne se calculent qu'une fois par sommet, plus quatre voisins pour la pente.
        dc, terre = p.chaussee(V), r.en(r.terre, V)
        gx = (p.chaussee(V + (e, 0)) - p.chaussee(V - (e, 0))) / (2 * e)
        gy = (p.chaussee(V + (0, e)) - p.chaussee(V - (0, e))) / (2 * e)
        libre = r.en(r.libre_herbe, V)
        for k in np.unique(K):
            s = K == k
            t, c = T[s], C[s]
            P = Q[s]
            x = dc[t]
            if k in (CHAUSSEE, PLACE, LAITON, BLEUE, NUIT, OSSEUX, EMAIL):
                f = z_chaussee
            elif k == EAU:
                f = lambda y: -0.02 - 0.016 * np.clip(y / 0.40, 0, 1)
            elif k == TROTTOIR:
                f = z_trottoir
            else:
                f = None
            if f:
                z = f(x)
                pente = (f(x + 0.01) - f(x - 0.01)) / 0.02
                N = np.stack([-pente * gx[t], -pente * gy[t], np.ones_like(x)], -1)
            elif k in (HERBE, TERRE, PORCHE):
                l = libre[t]
                z = onde(P, l)
                N = np.stack([-(onde(P + (0.1, 0), l) - onde(P - (0.1, 0), l)) / 0.2, -(onde(P + (0, 0.1), l) - onde(P - (0, 0.1), l)) / 0.2, np.ones_like(l)], -1)
            else:
                z = np.full(x.shape, 0.008)
                N = np.broadcast_to((0.0, 0.0, 1.0), x.shape + (3,)).copy()
            self.poser_classe(int(k), P, z + np.where(haut[s], p.z_haut, 0.0)[:, None], unitaire(N), c, W[s], x, terre[t])

    def poser_classe(self, k, P, z, N, C, W, dc, terre):
        """Matière, fil de la texture et couleur de chaque nature de sol."""
        f, p, c = self.f, self.p, CADRAN
        P3 = np.concatenate([P, z[..., None]], 2)
        n = len(P)
        blanc = np.ones(P.shape[:2] + (3,))
        rayon = np.hypot(P[..., 0], P[..., 1])
        centre = np.hypot(*C.T) < PLACE_R

        def poser(matiere, uv, teinte, mousse=0.0):
            f.matiere(matiere)
            i = len(f.lots)
            f.poser(P3, N, uv, teinte=np.clip(teinte, 0, 1))
            if np.ndim(mousse):
                q, nn, u, col, m = f.lots[i]
                col[..., 3] = np.clip(mousse, 0, 1)

        def polaires(q, repete):
            """UV en anneau : `repete` textures par tour, sans couture ni étirement visible."""
            a = np.arctan2(P[..., 1] - q[1], P[..., 0] - q[0])
            a0 = np.arctan2(C[:, 1] - q[1], C[:, 0] - q[0])[:, None]
            a = a0 + (a - a0 + math.pi) % TAU - math.pi
            return a / TAU * repete, np.hypot(P[..., 0] - q[0], P[..., 1] - q[1])
        if k in (CHAUSSEE, EAU):
            u, v = self.fil(P, C)
            ring = centre
            if ring.any():
                a, m = polaires((0, 0), 40)
                u, v = np.where(ring[:, None], a * 4.0, u), np.where(ring[:, None], m, v)
            if k == EAU:                                                            # le fil d'eau : le même pavé, noirci et moussu
                t = 0.50 + 0.12 * nuage(P, 2.2, 6)
                teinte, mousse = blanc * t[..., None] * (0.86, 0.96, 0.92), 0.75 * np.ones(t.shape)
            else:
                usure = np.exp(-((np.abs(dc) - 2.0) / 1.1) ** 2)                    # le passage des roues et des pas polit la pierre
                milieu = doux(0, 1.3, -dc)
                if self.d:                                                          # de loin, la maille est plus large que ces dégradés : on pose leur moyenne
                    usure, milieu = np.full(dc.shape, 0.48), np.full(dc.shape, 0.86)
                t = 0.70 + 0.26 * nuage(P, 6.5, 5) + 0.12 * usure
                t = t * (0.62 + 0.38 * milieu)
                chaud = (nuage(P, 13.0, 9) - 0.5) * 0.24
                teinte = np.stack([t * (0.98 + chaud), t, t * (1.03 - chaud)], -1)
                mousse = 0.42 * (1 - milieu) + 0.10 * nuage(P, 5.0, 14)
            poser("pave", np.stack([u, v], -1), teinte, mousse)
        elif k == TROTTOIR:                                                         # le lit des dalles : du mortier et du sable
            t = (0.42, 0.50, 0.86)[self.d] + 0.08 * nuage(P, 2.6, 15)
            poser(OS, P, blanc * t[..., None] * lineaire("#F1E6D2"), 0.25 + 0.2 * doux(1.6, 2.3, dc))
        elif k == BANDE:
            t = (0.40, 0.46, 0.69)[self.d] + 0.08 * nuage(P, 2.6, 16)
            poser(OS, P, blanc * t[..., None] * ((1.0, 0.96, 0.88) if self.d < 2 else (1.0, 0.93, 0.78)), np.full(t.shape, 0.35))
        elif k == PIED:
            t = 0.55 + 0.16 * nuage(P, 3.0, 17)
            poser("pave", P, blanc * t[..., None], np.full(t.shape, 0.6))
        elif k == PORCHE:                                                           # le pavé des arcades : à l'abri, plus chaud et sans mousse
            a = np.array([q[0] for q in self.r.porches])[self.r.sous_facade(C)][:, None]
            t = 0.66 + 0.14 * nuage(P, 2.4, 18)
            uv = np.stack([P[..., 0] * np.cos(a) + P[..., 1] * np.sin(a), P[..., 1] * np.cos(a) - P[..., 0] * np.sin(a)], -1)
            poser("pave", uv, blanc * t[..., None] * (1.0, 0.94, 0.86), 0.06)
        elif k in (HERBE, TERRE):
            n1, n2 = nuage(P, 8.0, 31), nuage(P, 3.1, 33)
            # À la lisière, l'herbe et la terre se retrouvent sur la même couleur : le raccord n'a plus de trait.
            if k == HERBE:
                lisiere = (doux(0.02, 0.46, terre) if self.d == 0 else np.full(terre.shape, LISIERE[self.d]))[..., None]
                vert = melanger("#D5DEB6", "#F4EBC4", n1) * (0.70 + 0.34 * n2)[..., None]
                teinte = vert * (1 - lisiere) + np.array([0.74, 0.44, 0.60]) * (0.82 + 0.2 * n2)[..., None] * lisiere
                poser("herbe", P, teinte, 0.0)
            else:
                bord = 1 - doux(0.52, 1.0, terre)
                teinte = np.array([0.72, 0.86, 0.92]) * (0.72 + 0.36 * n2)[..., None] * (0.86 + 0.22 * n1)[..., None]
                teinte = teinte * (1 - bord[..., None]) + np.array([0.80, 1.0, 0.92]) * (0.82 + 0.2 * n2)[..., None] * bord[..., None]
                poser("terre", P, teinte, 0.75 * bord + 0.1)
        elif k == PLACE:
            t = 0.84 + 0.16 * nuage(P, 5.0, 50)
            teinte = blanc * t[..., None] * lineaire("#FBF3E4") * (0.90 if self.d == 2 else 1.0)      # de très loin, joints, bronze et houle s'y fondent
            uv = np.empty(P.shape)
            if centre.any():
                a, m = polaires((0, 0), 1)
                loin = (m.mean(1) > c["pointe"])[:, None]
                uv[centre] = np.stack([a * np.where(loin, 23 * 6.0, 13 * 6.0), m], -1)[centre]
                ombre = (W == 1) & centre
                teinte[ombre] *= lineaire("#C7CFDA") * 0.92
                large = centre & (rayon.mean(1) > c["bague"])                       # sous la houle, une pierre un peu plus chaude
                teinte[large] *= lineaire("#F7ECD9")
            for (_, q, rr), rep in zip(p.places[1:], (11, 14)):
                s = np.hypot(*(C - q).T) < rr
                a, m = polaires(q, 6.0 * rep)
                uv[s] = np.stack([a, m], -1)[s]
            poser("dalle", uv, teinte, 0.10 * nuage(P, 4.0, 52) + 0.25 * (1 - doux(0, 1.5, -dc)))
        elif k == BLEUE:
            a, m = polaires((0, 0), 1)
            uv = np.where(centre[:, None, None], np.stack([a * 6 * 3.0 * 6, m], -1), P)
            i = np.where((W >= 100) & (W < 200), W - 100, 0)                        # un voussoir par minute, chacun de sa pierre
            pierre = 0.80 + 0.22 * ((i * 7919) % 13) / 13
            pierre = np.where((W >= 100) & (W < 200) & (i % 5 == 0), 0.62, pierre)   # les heures, dans une pierre plus sombre
            if self.d:
                pierre = np.where((W >= 100) & (W < 200), 0.845, pierre)
            uv = uv + np.where((W >= 100) & (W < 200), i * 0.77, 0)[:, None, None]
            pierre = np.where(centre, np.where(W == 200, 0.96, pierre), 0.86 + 0.05 * W)
            poser(OS, uv, blanc * lineaire(BLEU) * (pierre[:, None] * (0.92 + 0.12 * nuage(P, 1.5, 53)))[..., None])
        elif k == NUIT:
            self.incliner(N, C, W)
            a, m = polaires((0, 0), 1)
            t = 0.86 + 0.16 * nuage(P, 1.7, 54)
            poser(OS, np.where(centre[:, None, None], np.stack([m, a * 36], -1), P), blanc * lineaire(BLEU_NUIT) * t[..., None] * np.where(W > 0, 1.12, 0.9)[:, None, None])
        elif k == LAITON:
            self.incliner(N, C, W)
            t = np.where(W > 0, 1.0, 0.92)[:, None] * (0.84 + 0.18 * nuage(P, 1.3, 55))
            a, m = polaires((0, 0), 1)
            poser("laiton", np.where((W > 0)[:, None, None], np.stack([m * 1.3, a * 21], -1) + (W * 0.37)[:, None, None], P * MARTEL), blanc * t[..., None] * lineaire("#F6E3BE"))
        elif k == EMAIL:
            t = np.array([lineaire(EMAUX[q]) for q in EMAUX])[W]
            poser("tuile", P, t[:, None] * (0.88 + 0.16 * nuage(P, 0.9, 56))[..., None])
        elif k == OSSEUX:
            t = 0.86 + 0.14 * nuage(P, 1.2, 57)
            poser(OS, P, blanc * t[..., None] * lineaire(IVOIRE))
        else:
            raise KeyError(k)

    def incliner(self, N, C, W):
        """Les pointes de l'étoile sont à peine bombées ; leurs normales, elles, penchent franchement : l'œil lit des facettes."""
        s = W > 0
        if not s.any():
            return
        a = (W[s] - 1) * TAU / 8
        n = np.stack([-np.sin(a), np.cos(a)], 1)
        cote = np.sign(np.sum(C[s] * n, 1))[:, None]
        q = unitaire(np.concatenate([n * cote * 0.20, np.ones((len(n), 1))], 1))
        N[s] = q[:, None]

    def fil(self, P, C):
        """UV d'une rue : U en travers, V le long, par la rue la plus large qui passe là."""
        p = self.p
        rang = sorted(range(len(p.toutes)), key=lambda i: -p.toutes[i].largeur)
        D = p.par_rue(C, [p.toutes[i] for i in rang])
        dedans = D < 0.03
        choix = np.where(dedans.any(0), dedans.argmax(0), D.argmin(0))
        u, v = np.zeros(P.shape[:2]), np.zeros(P.shape[:2])
        for j, i in enumerate(rang):
            s = choix == j
            if not s.any():
                continue
            seg = p.toutes[i].segments()
            q = np.argmin([distance_segment(C[s], a, b) for a, b in seg], 0)
            for g, (a, b) in enumerate(seg):
                w = np.flatnonzero(s)[q == g]
                if len(w):
                    d = (b - a) / np.hypot(*(b - a))
                    e = P[w] - a
                    v[w] = e @ d
                    u[w] = e @ np.array([-d[1], d[0]]) + 1.37 * i
        return u, v

    # -------------------------------------------------------------- trottoirs et bande de rive
    def dalles(self):
        """Les trottoirs, une dalle à la fois sur leur lit de mortier. On longe les façades ; aux coins, les dalles s'ouvrent en éventail."""
        p, d, r = self.p, self.d, self.r
        Q, S, H = [], [], []
        t = np.arange(0.0, 9.0, 0.05)
        for l, _ in r.contours(r.ds0, -0.02, (0.03, 0.12)[d]):
            if len(l) < 3 or np.hypot(*np.ptp(l, axis=0)) < 3:
                continue
            e = np.roll(l, -1, 0) - l
            lon = np.hypot(*e.T)
            u = e / lon[:, None]
            n = np.stack([-u[:, 1], u[:, 0]], 1)
            m = l + e / 2
            if np.median(r.en(r.ds0, m + n * 0.4) - r.en(r.ds0, m - n * 0.4)) > 0:
                n = -n
            tour = np.arctan2(u[:, 0] * np.roll(u, 1, 0)[:, 1] - u[:, 1] * np.roll(u, 1, 0)[:, 0], np.sum(u * np.roll(u, 1, 0), 1))   # au sommet i, entre l'arête i-1 et i
            nav = np.roll(n, 1, 0)
            ouvre = np.sum((n - nav) * (u + np.roll(u, 1, 0)), 1) > 0                 # les normales s'écartent : coin saillant de l'îlot
            franc = ouvre & (np.abs(tour) > 0.33)
            onglet = n + nav
            onglet = onglet / np.maximum(0.35, np.sum(onglet * n, 1))[:, None]        # au coin rentrant, les dalles se rejoignent sur l'onglet
            A = np.where(franc[:, None], n, onglet)                                   # direction au début de l'arête i
            B = np.where(np.roll(franc, -1)[:, None], n, np.roll(onglet, -1, 0))      # et à sa fin
            def portee(q, v):
                """Jusqu'où va la dalle, de la façade à la bordure."""
                D = r.en(r.dc, q[:, None] + v[:, None] * t[None, :, None])
                k = np.argmax(D < BORDURE + 0.01, 1)
                x = np.where(D[np.arange(len(q)), k] < BORDURE + 0.01, t[k], 0.0)
                return x
            for i in range(len(l)):
                if lon[i] < 0.05:
                    continue
                prof = float(np.median(portee(l[i] + e[i] * np.array([0.3, 0.5, 0.7])[:, None], np.tile(n[i], (3, 1)))))
                if prof < 0.3:
                    continue
                rangs = (0.0, 0.57, 1.0) if prof < 2.4 else tuple(np.linspace(0, 1, 1 + int(round(prof / 1.05))))
                if d:
                    rangs = (0.0, 1.0)
                for j, (f0, f1) in enumerate(zip(rangs[:-1], rangs[1:])):
                    k = max(1, int(round(lon[i] / ((1.45, 1.10)[j % 2] if d == 0 else 5.0))))
                    x = np.arange(k + 1) / k
                    if k > 2:
                        x[1:-1] += self.alea.uniform(-0.22, 0.22, k - 1) / k
                    v = np.tile(n[i], (k + 1, 1))
                    v[0], v[-1] = A[i], B[i]
                    q = l[i] + e[i] * x[:, None]
                    L = portee(q, v)[:, None]
                    ok = (L[:-1, 0] > 0.2) & (L[1:, 0] > 0.2)
                    z = np.stack([q[:-1] + v[:-1] * L[:-1] * f0, q[1:] + v[1:] * L[1:] * f0, q[1:] + v[1:] * L[1:] * f1, q[:-1] + v[:-1] * L[:-1] * f1], 1)
                    Q.append(z[ok]), S.append(np.tile(n[i], (int(ok.sum()), 1)))
                if franc[i]:                                                          # l'éventail
                    a0, a1 = math.atan2(nav[i][1], nav[i][0]), math.atan2(n[i][1], n[i][0])
                    da = (a1 - a0 + math.pi) % TAU - math.pi
                    k = max(1, int(math.ceil(abs(da) / (0.55 if d == 0 else 0.9))))
                    v = polaire(1.0, a0 + np.arange(k + 1) / k * da)
                    L = portee(np.tile(l[i], (k + 1, 1)), v)[:, None]
                    c = l[i]
                    Q.append(np.stack([np.tile(c, (k, 1)) + v[:-1] * 0.03, c + v[:-1] * L[:-1], c + v[1:] * L[1:], np.tile(c, (k, 1)) + v[1:] * 0.03], 1)), S.append(v[:-1])
        H = [np.full(len(q), 0.005) for q in Q]                                       # un millimètre sous la bordure : jamais deux faces dans le même plan
        # Les parvis des guichets et les allées qui y mènent passent sous les trottoirs : pas de coupe à faire.
        long = 1.25 if d == 0 else 4.0
        for c, l, w, a in p.parvis:
            u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            ni, nj = max(1, round(l / long)), max(1, round(w / 1.05)) if d == 0 else 1
            for j in range(nj):
                x = np.concatenate([[-l / 2], -l / 2 + (np.arange(1, ni) - 0.5 * (j % 2)) * l / ni, [l / 2]])
                y0, y1 = -w / 2 + j * w / nj, -w / 2 + (j + 1) * w / nj
                Q.append(np.array([[c + u * a_ + v * b_ for a_, b_ in ((x[i], y0), (x[i + 1], y0), (x[i + 1], y1), (x[i], y1))] for i in range(ni)]))
                S.append(np.tile(v, (ni, 1))), H.append(np.full(ni, 0.0035))
        for a, b, w in p.allees:
            lo = np.hypot(*(b - a))
            u = (b - a) / lo
            n = np.array([-u[1], u[0]])
            k = max(1, int(lo / (0.95 if d == 0 else 4.0)))
            for s, (y0, y1) in enumerate(((-w, -0.12), (-0.12, w)) if d == 0 else ((-w, w),)):
                x = np.concatenate([[0], (np.arange(1, k) + 0.4 * s) * lo / k, [lo]])
                Q.append(np.array([[a + u * a_ + n * b_ for a_, b_ in ((x[i], y0), (x[i + 1], y0), (x[i + 1], y1), (x[i], y1))] for i in range(k)]))
                S.append(np.tile(n, (k, 1))), H.append(np.full(k, 0.002))
        Q, S, H = np.concatenate(Q), np.concatenate(S), np.concatenate(H)
        plat = np.concatenate([Q, (Q + np.roll(Q, -1, 1)) / 2], 1).reshape(-1, 2)
        dc = p.chaussee(plat).reshape(len(Q), -1)
        haut = p.en_haut(plat).reshape(len(Q), -1)
        diag = Q[:, 2] - Q[:, 0], Q[:, 3] - Q[:, 1]
        aire = np.abs(diag[0][:, 0] * diag[1][:, 1] - diag[0][:, 1] * diag[1][:, 0]) / 2
        ok = (dc.min(1) > BORDURE - 0.10) & p.dans_ville(plat).reshape(len(Q), -1).all(1) & (aire > 0.05) & (haut.all(1) | ~haut.any(1))
        ok &= ~p.dans_rampe(plat, 0.02).reshape(len(Q), -1).any(1)
        Q, S, H = Q[ok], S[ok], H[ok]
        self.nb_dalles = len(Q)
        if d == 0:                                                                    # le joint : huit millimètres de chaque côté
            a, b = np.roll(Q, 1, 1) - Q, np.roll(Q, -1, 1) - Q
            la, lb = np.hypot(a[..., 0], a[..., 1])[..., None], np.hypot(b[..., 0], b[..., 1])[..., None]
            Q = Q + np.where(la > 0.12, a / np.maximum(la, 1e-6), 0) * 0.009 + np.where(lb > 0.12, b / np.maximum(lb, 1e-6), 0) * 0.009
        t = self.tons(len(Q), "#FBF1DF", (0.70, 0.98) if d == 0 else (0.78, 0.88))
        neuve = self.alea.random(len(Q)) < (0.06 if d == 0 else 0)                     # une dalle sur seize a été remplacée : pierre bleue
        t[neuve] = self.tons(int(neuve.sum()), "#A9BCD2", (0.80, 1.0))
        quart = self.alea.integers(0, 2, len(Q))[:, None]                              # et chacune a été posée dans son sens
        z = z_trottoir(p.chaussee(Q)) + p.z(Q) + H[:, None]                              # le coin qui touche la bordure reste à fleur : il ne suit pas son arrondi
        self.plats(Q, z, t, leve=0.0, sens=np.where(quart, S, np.stack([-S[:, 1], S[:, 0]], 1)))
        self.rive_dalles()

    def rive_dalles(self):
        """La bande de trois mètres le long du parapet, et le bord de la terrasse : deux rangs de grandes dalles."""
        p, d = self.p, self.d
        c = p.contour
        l = np.vstack([c, c[:1]])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(l, axis=0).T))])
        def en(x):
            x = x % s[-1]
            return np.stack([np.interp(x, s, l[:, 0]), np.interp(x, s, l[:, 1])], -1)
        Q, S = [], []
        pas = 1.9 if d == 0 else 6.0
        n = int(s[-1] / pas)
        for rang, (e0, e1) in enumerate(((0.05, 1.42), (1.45, 2.86)) if d == 0 else ((0.05, 2.9),)):
            for k in range(n):
                x0, x1 = (k + 0.5 * rang + 0.004) * s[-1] / n, (k + 1 + 0.5 * rang - 0.004) * s[-1] / n
                a, b = en(x0), en(x1)
                ta, tb = unitaire(en(x0 + 0.8) - en(x0 - 0.8)), unitaire(en(x1 + 0.8) - en(x1 - 0.8))
                na, nb = np.array([-ta[1], ta[0]]), np.array([-tb[1], tb[0]])
                Q.append(np.array([a + na * e0, b + nb * e0, b + nb * e1, a + na * e1])), S.append(ta)
        x0, x1, y0, y1 = p.terrasse
        # Le bord de la terrasse, côté ville puis sur les deux flancs.
        for rang, (e0, e1) in enumerate(((0.05, 1.05), (1.08, 2.14)) if d == 0 else ((0.05, 2.14),)):
            for k in range(int((y1 - y0) / pas)):
                a, b = y0 + (k + 0.5 * rang) * pas + 0.01, y0 + (k + 1 + 0.5 * rang) * pas - 0.01
                Q.append(np.array([(x1 - e0, a), (x1 - e0, b), (x1 - e1, b), (x1 - e1, a)])), S.append((0.0, 1.0))
            for y, sg in ((y0, 1), (y1, -1)):
                for k in range(int(94 / pas)):
                    a, b = x1 - (k + 0.5 * rang) * pas - 0.01 - 2.16, x1 - (k + 1 + 0.5 * rang) * pas + 0.01 - 2.16
                    Q.append(np.array([(a, y + sg * e0), (b, y + sg * e0), (b, y + sg * e1), (a, y + sg * e1)])), S.append((1.0, 0.0))
        Q, S = np.array(Q), np.array(S, float)
        plat = np.concatenate([Q, Q.mean(1, keepdims=True)], 1).reshape(-1, 2)
        g = lambda a: a.reshape(len(Q), -1)
        ok = (g(p.chaussee(plat)).min(1) > BORDURE) & (g(p.trottoir(plat)).min(1) > -0.02) & g(p.dans_ville(plat)).all(1)
        h = g(p.en_haut(plat))
        ok &= h.all(1) | ~h.any(1)                                             # jamais à cheval sur le mur de la terrasse
        mur = np.hypot(np.maximum(plat[:, 0] - x1, 0), np.maximum(np.abs(plat[:, 1]) - y1, 0))
        ok &= h.any(1) | (g(np.where((plat[:, 0] < x1), mur, 9)).min(1) > 0.05)
        c = Q.mean(1)
        rive = g(p.rive(plat)).max(1) < RIVE + 0.2
        cor = np.minimum(x1 - c[:, 0], y1 - np.abs(c[:, 1])) < 2.3
        ok &= ~(h.any(1) & rive & cor & (np.arange(len(Q)) >= n * (2 if d == 0 else 1)))   # au coin, la rive l'emporte
        Q, S = Q[ok], S[ok]
        t = self.tons(len(Q), "#F4EBDA", (0.66, 0.90))
        self.plats(Q, lambda q: 0.008 + p.z(q), t, leve=0.004, sens=S, mousse=0.15)

    # -------------------------------------------------------------- bordures
    def bordures(self):
        """Les bordures de pierre bleue, posées une à une le long du caniveau, l'arête arrondie par les roues."""
        d, r = self.d, self.r
        a, b, lignes = [], [], []
        for l, ferme in r.contours(r.dc, CANIVEAU + 0.10, 0.02 if d == 0 else 0.05):
            q = np.vstack([l, l[:1]]) if ferme else l
            lignes.append(raffiner(q, 6.0))
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            if s[-1] < 0.5:
                continue
            x, coupes = 0.0, [0.0]
            while x < s[-1]:
                x += self.alea.uniform(1.10, 1.60) if d == 0 else 5.0
                coupes.append(min(x, s[-1]))
            # Une pierre droite ne suit pas un coude : on coupe aux sommets de la courbe.
            coupes = sorted(set(coupes) | set(s.tolist()))
            garde = [coupes[0]]
            for x in coupes[1:]:
                if x - garde[-1] > (0.30 if d == 0 else 0.6):
                    garde.append(x)
            coupes = np.array(garde)
            en = lambda v: np.stack([np.interp(v, s, q[:, 0]), np.interp(v, s, q[:, 1])], 1)
            j = 0.006 if d == 0 else 0.0
            a.append(en(coupes[:-1] + j)), b.append(en(coupes[1:] - j))
        A, B = np.vstack(a), np.vstack(b)
        ok = self.p.dans_ville((A + B) / 2) & (np.hypot(*(B - A).T) > 0.05)
        A, B = A[ok], B[ok]
        e = 0.03
        def dehors(P):                                                         # du caniveau vers le trottoir
            g = np.stack([self.p.chaussee(P + (e, 0)) - self.p.chaussee(P - (e, 0)), self.p.chaussee(P + (0, e)) - self.p.chaussee(P - (0, e))], 1)
            return unitaire(g)
        na, nb = dehors(A), dehors(B)
        sens = np.sum(np.stack([-(B - A)[:, 1], (B - A)[:, 0]], 1) * (na + nb), 1) > 0     # vrai : le dehors est à gauche de A -> B
        A, B, na, nb = np.where(sens[:, None], A, B), np.where(sens[:, None], B, A), np.where(sens[:, None], na, nb), np.where(sens[:, None], nb, na)
        n = len(A)
        cote = self.p.z((A + B) / 2)
        dessus = 0.030 + (self.alea.uniform(-0.003, 0.004, n) if d == 0 else 0.0)
        jeu = self.alea.uniform(-0.004, 0.004, (n, 1)) if d == 0 else 0.0
        t = self.tons(n, "#93A7C0", (0.72, 1.0))
        clair = self.alea.random(n) < 0.12                                                 # quelques-unes en ivoire : on a réparé avec ce qu'on avait
        t[clair] = self.tons(int(clair.sum()), "#E9E0CF", (0.75, 0.95))
        def pt(P, m, o, z):
            return np.column_stack([P + m * (o + jeu), np.broadcast_to(z, n) + cote])
        lon = np.hypot(*(B - A).T)
        dec = self.alea.uniform(0, 3, (n, 2))
        up = np.tile((0.0, 0.0, 1.0), (n, 1))
        self.f.matiere(OS, mousse=0.25)
        for (o0, z0, n0, k0), (o1, z1, n1, k1), v0, v1 in (((-0.10, -0.040, 0.0, 0.50), (-0.094, dessus - 0.004, 0.75, 1.0), 0.0, 0.07), ((-0.094, dessus - 0.004, 0.75, 1.0), (0.108, dessus - 0.002, 1.0, 1.0), 0.07, 0.27)):
            Q = np.stack([pt(A, na, o0, z0), pt(B, nb, o0, z0), pt(B, nb, o1, z1), pt(A, na, o1, z1)], 1)
            nn = lambda m, h: unitaire(np.column_stack([-m, np.zeros(n)]) * (1 - h) + up * h)
            N = np.stack([nn(na, n0), nn(nb, n0), nn(nb, n1), nn(na, n1)], 1)
            uv = np.stack([np.stack([dec[:, 0], dec[:, 1] + v0], 1), np.stack([dec[:, 0] + lon, dec[:, 1] + v0], 1), np.stack([dec[:, 0] + lon, dec[:, 1] + v1], 1), np.stack([dec[:, 0], dec[:, 1] + v1], 1)], 1)
            T = np.stack([t * k0, t * k0, t * k1, t * k1], 1)
            self.f.poser(Q, N, uv, teinte=T)
        if d == 0:                                                                         # le mortier : derrière les joints ouverts, il ferme la marche entre le caniveau et le trottoir
            A, B = np.vstack([q[:-1] for q in lignes]), np.vstack([q[1:] for q in lignes])
            ok = self.p.dans_ville((A + B) / 2) & (np.hypot(*(B - A).T) > 1e-3)
            A, B = A[ok], B[ok]
            na, nb = dehors(A), dehors(B)
            gauche = np.sum(np.stack([-(B - A)[:, 1], (B - A)[:, 0]], 1) * (na + nb), 1) > 0
            A, B = np.where(gauche[:, None], A, B), np.where(gauche[:, None], B, A)
            z = self.p.z((A + B) / 2)
            Q = np.stack([np.column_stack([P, z + h]) for P, h in ((A, -0.045), (B, -0.045), (B, 0.0215), (A, 0.0215))], 1)
            N = np.repeat(unitaire(np.column_stack([(B - A)[:, 1], -(B - A)[:, 0], 0 * z]))[:, None], 4, 1)
            self.f.poser(Q, N, np.stack([Q[..., 0] + Q[..., 1], Q[..., 2]], -1), teinte=np.full((len(Q), 4, 3), 0.13))
        self.f.matiere(OS, mousse=0.0)

    # -------------------------------------------------------------- voies, seuils, carrefours, bornes
    def rails(self):
        """Les axes des voies : lignes de points, et si l'extrémité est libre."""
        R = CADRAN["voie"]
        out = []
        for signe, axe in ((1, "x"), (-1, "x"), (-1, "y")):                     # vers la tête, vers la queue, vers le ponton
            for v in VOIES:
                # Un congé de cinq mètres : la voie quitte la rue et prend l'anneau du bon côté.
                rho = 5.0
                cy = math.copysign(abs(v) + rho, v)
                cx = math.sqrt((R + rho) ** 2 - cy * cy)
                fin = {("x", 1): 192.0, ("x", -1): 70.0, ("y", -1): 150.0}[(axe, signe)]
                droite = [(cx, v), (fin, v)]
                a0 = -math.pi / 2 * math.copysign(1, v)                         # l'arc part du bas de son cercle...
                a1 = math.atan2(-cy, -cx)                                       # ...et finit au contact de l'anneau
                a1 = a0 - ((a0 - a1) % TAU) if v > 0 else a0 + ((a1 - a0) % TAU)
                n = (12, 6, 3)[self.d]
                arc = np.array([(cx + rho * math.cos(a), cy + rho * math.sin(a)) for a in np.linspace(a0, a1, n)])
                l = np.vstack([np.array(droite)[::-1], arc[1:]])
                l = l * (signe, 1) if axe == "x" else np.stack([l[:, 1], l[:, 0] * signe], 1)
                out.append((l, axe))
        return out

    def regle(self):
        """La Grande Ligne est une règle : une dalle par mètre au milieu de l'avenue, une bleue tous les cinq mètres, un nombre tous les vingt."""
        Q, T, S = [], [], []
        axes = [(np.array([1.0, 0.0]), 27.3, 181.4), (np.array([-1.0, 0.0]), 27.3, 64.2), (np.array([0.0, -1.0]), 27.3, 113.6)]
        evite = [(c, demi + 0.06) for c, demi, _ in self.p.carrefours] + [(c, 1.0) for c in self.r.bornes]
        evite += [(c, 0.74) for n, c, _ in self.p.cotes() if n.endswith("Avenue")]
        if self.d == 2:
            evite = []
        w = 0.36
        for u, a, b in axes:
            v = np.array([-u[1], u[0]])
            trous = sorted((float(c @ u) - r, float(c @ u) + r) for c, r in evite if abs(c @ v) < 0.5 and a < c @ u < b)
            x = a
            for t0, t1 in trous + [(b, b)]:                                  # entre deux médaillons, un tronçon d'un seul tenant
                if t0 - x > 0.6:
                    A, B = u * x, u * t0
                    if self.d == 0:
                        self.plats([np.array([A - v * (w + 0.05), B - v * (w + 0.05), B + v * (w + 0.05), A + v * (w + 0.05)])], self.zs, lineaire("#574E44"), leve=0.0025, sens=v[None])
                        for s in (-1, 1):
                            self.filet(np.array([A + v * s * (w + 0.075), B + v * s * (w + 0.075)]), 0.05, 0.008)
                    pas = (1, 5, 10)[self.d]
                    coupes = [x] + [m for m in range(int(math.ceil(x + 0.25)), int(t0 - 0.25) + 1) if m % pas == 0] + [t0]
                    for m0, m1 in zip(coupes[:-1], coupes[1:]):
                        e = 0.012 if self.d == 0 else 0.0
                        cinq = self.d == 0 and int(math.floor(m0 + 1e-6)) % 5 == 0
                        Q.append(np.array([u * (m0 + e) - v * w, u * (m1 - e) - v * w, u * (m1 - e) + v * w, u * (m0 + e) + v * w]))
                        T.append(lineaire("#8FA8C8" if cinq else "#F4EAD8") * (self.alea.uniform(0.78, 0.98) if self.d < 2 else 0.80)), S.append(v)
                x = max(x, t1)
        self.plats(np.array(Q), self.zs, np.array(T), leve=0.006, sens=np.array(S))
        self.nb_regle = len(Q)

    def filet(self, l, largeur, haut=0.010, matiere="laiton", teinte="#F6E3BE", leve=0.0, ferme=False, pas=11.0):
        """Un filet plat pris dans la pierre, le long d'une ligne."""
        l = raffiner(couper_aux_dalles(l, ferme), pas, ferme)
        if ferme:
            l = np.vstack([l, l[:1]])
        d = unitaire(np.diff(l, axis=0))
        n = np.stack([-d[:, 1], d[:, 0]], 1)
        na, nb = np.vstack([n[-1:] if ferme else n[:1], n]), np.vstack([n, n[:1] if ferme else n[-1:]])
        m = na + nb
        m = m / np.maximum(0.5, np.sum(m * na, 1))[:, None]
        z = self.zs(l) + leve
        def bord(o, h):
            return np.column_stack([l + m * o, z + h])
        f = self.f
        f.matiere(matiere)
        w = largeur / 2
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(l, axis=0).T))])
        bandes = [(-w - haut * 0.8, -0.002, -w, haut, -1), (-w, haut, w, haut, 0), (w, haut, w + haut * 0.8, -0.002, 1)] if self.d == 0 else [(-w, haut, w, haut, 0)]
        for o0, h0, o1, h1, c in bandes:
            a, b = bord(o0, h0), bord(o1, h1)
            Q = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)
            nn = unitaire(np.column_stack([n * c, np.full(len(n), 1.0)]))
            uv = np.stack([np.column_stack([s[:-1], np.full(len(n), o0)]), np.column_stack([s[1:], np.full(len(n), o0)]), np.column_stack([s[1:], np.full(len(n), o1)]), np.column_stack([s[:-1], np.full(len(n), o1)])], 1)
            f.poser(Q[:, ::-1], np.repeat(nn[:, None], 4, 1), uv[:, ::-1] * (MARTEL if matiere == "laiton" else 1.0), teinte=np.broadcast_to(lineaire(teinte) * (0.8 if c else 1.0), Q.shape))

    def voies(self):
        """Deux voies de laiton encastrées, leurs ornières, leurs traverses affleurantes, et les deux plaques tournantes."""
        R, d = CADRAN["voie"], self.d
        lignes = [(l, False) for l, _ in self.rails()] + [(cercle_pts((0, 0), R, (160, 72, 36)[d]), True)]
        for l, ferme in lignes:
            q = np.vstack([l, l[:1]]) if ferme else l
            t = unitaire(np.gradient(q, axis=0)) if len(q) > 2 else np.repeat(unitaire(q[1:] - q[:1]), 2, 0)
            m = np.stack([-t[:, 1], t[:, 0]], 1)
            if d == 2:                                                          # de très loin, une voie est une bande plus sombre
                self.filet(l, 1.86, 0.006, "pave", VOIE_LOIN, ferme=ferme, pas=26.0)
                continue
            for c in (-1, 1):
                rail, orniere = ((q + m * c * e)[: -1 if ferme else None] for e in (ECART / 2, ECART / 2 - 0.085))
                for bout in [rail] if ferme else hors_plaques(rail):
                    self.filet(bout, 0.085 if d == 0 else 0.10, 0.009 if d == 0 else 0.013, ferme=ferme)
                for bout in ([orniere] if ferme else hors_plaques(orniere)) if d == 0 else ():      # du côté de la roue, par-dessus les traverses
                    self.filet(bout, 0.05, 0.0075, OS, "#3C3733", ferme=ferme)
        if d < 2:
            self.traverses(lignes)
        for q in PLAQUES:
            self.plaque_tournante(q)

    def traverses(self, lignes):
        """Une traverse par mètre de voie. À l'aiguillage, celles de l'anneau s'allongent pour porter la branche qui s'en détache ;
        la branche ne retrouve les siennes qu'une fois dégagée."""
        R, d = CADRAN["voie"], self.d
        C, U, anneau = [], [], []
        for l, ferme in lignes:
            q = np.vstack([l, l[:1]]) if ferme else l
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            k = max(2, int(s[-1] / 1.0))
            x = (np.arange(k) + 0.5) * s[-1] / k
            en = lambda x: np.stack([np.interp(x, s, q[:, 0]), np.interp(x, s, q[:, 1])], 1)
            C.append(en(x)), U.append(unitaire(en(x + 0.05) - en(x - 0.05))), anneau.append(np.full(k, ferme))
        C, U, anneau = np.vstack(C), np.vstack(U), np.concatenate(anneau)
        ok = np.ones(len(C), bool)
        for q in PLAQUES:
            ok &= np.hypot(*(C - q).T) > R_PLAQUE + 0.25
        for nom, q, a in self.p.cotes():                                       # là où passe une côte, l'os fait la traverse
            e = C - q
            t = np.array([math.cos(a), math.sin(a)])
            ok &= (np.abs(e @ np.array([-t[1], t[0]])) > 0.62) | (np.abs(e @ t) > 9)
        C, U, anneau = C[ok], U[ok], anneau[ok]
        V = np.stack([-U[:, 1], U[:, 0]], 1)
        V = np.where((anneau & (np.sum(V * C, 1) < 0))[:, None], -V, V)          # sur l'anneau, V regarde dehors
        loin = np.full(len(C), 0.93)
        for l, _ in lignes[:-1]:
            q = raffiner(l, 0.05)
            r, a = np.hypot(*q.T), np.arctan2(q[:, 1], q[:, 0])
            q = r < R + 1.86                                                   # plus loin, deux voies ont chacune leurs traverses
            e = np.abs((np.arctan2(C[:, 1], C[:, 0])[:, None] - a[q] + math.pi) % TAU - math.pi) * R
            i = np.flatnonzero(anneau & (e.min(1) < 0.10))
            loin[i] = np.maximum(loin[i], r[q][e[i].argmin(1)] - R + 0.93)
        def bloc(i, y0, y1, w):
            return np.stack([C[i] + U[i] * a * w + V[i] * np.broadcast_to(y, len(i))[:, None] for a, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))], 1)
        def pose(Q):
            """Une traverse est droite, la rue bombée : elle porte par son milieu, sinon le pavé la perce."""
            z = self.zs(Q)
            return z + (self.zs(Q.mean(1)) - z.mean(1))[:, None]
        tout = np.arange(len(C))
        aiguille = tout[loin > 0.94]
        gene = se_touchent(bloc(tout, -0.95, 0.95, 0.17), np.concatenate([bloc(tout[anneau], -0.95, 0.95, 0.17), bloc(aiguille, 0.9, loin[aiguille] + 0.02, 0.17)]))
        tout = tout[anneau | ~gene]
        t = self.tons(len(C), "#C2CDC8", (0.72, 1.0))                            # le bois des voies a grisé
        for i, y0, y1 in ((tout, -0.93, 0.93), (aiguille, 0.93, loin[aiguille])):
            if d == 0:
                self.plats(bloc(i, y0, y1, 0.150), pose, lineaire("#4A423A"), leve=0.0015, sens=V[i])
                self.plats(bloc(i, y0 + 0.03 * (y0 < 0), y1 - 0.03, 0.125), pose, t[i], "bois_sombre", leve=0.004, sens=V[i])
            else:
                self.plats(bloc(i, y0, y1, 0.150), pose, t[i] * 0.88, "bois_sombre", leve=0.006, sens=V[i])

    def plaque_tournante(self, c):
        """Au bout de la ligne, on tourne les chariots à la main : un disque de bois cerclé de laiton."""
        d = self.d
        n = (72, 32, 16)[d]
        r = R_PLAQUE
        if d < 2:
            k = (24, 8)[d]
            y = np.linspace(-r + 0.03, r - 0.03, k + 1)
            def planches(jeu):
                y0, y1 = y[:-1] + jeu, y[1:] - jeu
                bords = [(np.sqrt(np.maximum(0, (r - 0.02) ** 2 - q * q)), q) for q in ((y0, y1) if d == 0 else (y0, (y0 + y1) / 2, y1))]
                return c + np.stack([np.stack(q, 1) for q in [(-bords[0][0], y0), *bords, *((-x, q) for x, q in bords[:0:-1])]], 1)
            if d == 0:                                                         # entre deux planches, on voit le noir de la fosse
                self.plats(planches(0.0), self.zs, lineaire("#2E2620"), leve=0.003)
            self.plats(planches(0.008 if d == 0 else 0.0), self.zs, self.tons(k, "#D8D6CC", (0.75, 1.0)), "bois_sombre", leve=0.006)
            anneau = cercle_pts(c, r, n)
            self.filet(anneau, 0.20, 0.014, ferme=True, pas=9)
            for q in VOIES:
                for s in (-1, 1):
                    y = q + s * ECART / 2
                    x = math.sqrt(r * r - y * y) - 0.05
                    self.filet(np.array([(c[0] - x, c[1] + y), (c[0] + x, c[1] + y)]), 0.085, 0.014, leve=0.002)
            if d == 0:
                self.petite_etoile(c, 1.75, 0.0, leve=0.010)
                a = np.arange(8) / 8 * TAU + 0.2
                for i in range(8):                                             # les trous où l'on engage la barre
                    self.plats([c + polaire(4.35, a[i]) + cercle_pts((0, 0), 0.09, 6)], self.zs, lineaire("#2A2624"), leve=0.009)
        else:
            self.filet(cercle_pts(c, r, n), 0.35, 0.014, ferme=True, pas=9)

    def petite_etoile(self, c, r, angle, leve=0.006, longue=1.25, clair="#FFE9BE", sombre="#A98A5E", creux=0.36):
        """Une rose à huit pointes, à plat, dont la première montre le chemin."""
        T, C = [], []
        for k in range(8):
            a = angle + k * TAU / 8
            l = r * (longue if k == 0 else 1.0 if k % 2 == 0 else 0.62)
            for s, t in ((-1, clair), (1, sombre)):
                T.append(c + np.array([(0.0, 0.0), polaire(l, a), polaire(r * creux, a + s * TAU / 16)])), C.append(lineaire(t))
        self.plats(np.array(T), self.zs, np.array(C), "laiton", leve=leve)

    def seuils(self):
        """Une grande pierre devant chaque porte, creusée par les pas, et le numéro de la maison en laiton."""
        p, d = self.p, self.d
        H = p.maisons
        S = np.array([h.seuil for h in H])
        F = np.array([h.devant for h in H])
        U = np.array([h.droite for h in H])
        t = np.arange(0.4, 2.0, 0.02)
        D = p.chaussee(S[:, None] + F[:, None] * t[None, :, None])
        prof = np.array([t[np.argmax(q < BORDURE + 0.02)] - 0.02 if (q < BORDURE + 0.02).any() else 1.75 for q in D])
        prof = np.minimum(prof, 1.80)
        w = 0.92
        def q(x, y):
            return S + U * np.reshape(x, (-1, 1)) + F * np.reshape(y, (-1, 1))
        n = len(H)
        ton = self.tons(n, "#FFF8EA", (0.86, 1.0))
        if d:
            self.plats(np.stack([q(-w, 0.0 * prof), q(-w, prof), q(w, prof), q(w, 0.0 * prof)], 1), self.zb, ton, leve=0.014, sens=U)
            return
        # La pierre suit la pente du trottoir. Au milieu, la foulée a perdu un centimètre et s'est éclaircie.
        z0, z1 = self.zb(S) + 0.024, self.zb(S + F * prof[:, None]) + 0.024
        xs, hs, ks = (-w, -0.36, 0.0, 0.36, w), (0.0, -0.002, -0.010, -0.002, 0.0), (0.92, 1.0, 1.08, 1.0, 0.92)
        for i in range(4):
            Q = np.stack([q(xs[i], 0 * prof), q(xs[i], prof), q(xs[i + 1], prof), q(xs[i + 1], 0 * prof)], 1)
            Z = np.stack([z0 + hs[i], z1 + hs[i], z1 + hs[i + 1], z0 + hs[i + 1]], 1)
            self.f.matiere(OS)
            T = np.clip(ton[:, None] * np.array([ks[i], ks[i], ks[i + 1], ks[i + 1]])[None, :, None], 0, 1)
            uv = np.stack([np.stack([0 * prof + xs[i], 0 * prof], 1), np.stack([0 * prof + xs[i], prof], 1), np.stack([0 * prof + xs[i + 1], prof], 1), np.stack([0 * prof + xs[i + 1], 0 * prof], 1)], 1) + self.alea.uniform(0, 3, (n, 1, 2))
            self.f.poser(np.concatenate([Q, Z[..., None]], 2), np.broadcast_to((0.0, 0.0, 1.0), Q.shape[:2] + (3,)), uv, teinte=T)
        # Les trois chants visibles, en biseau.
        b = 0.02
        for (xa, ya), (xb, yb) in (((-w, 0.0), (-w, 1.0)), ((-w, 1.0), (w, 1.0)), ((w, 1.0), (w, 0.0))):
            o = np.array([xa + xb, 0.0]) / 2 if xa == xb else np.array([0.0, 1.0])
            o = o / max(1e-9, abs(o).max()) * b
            A, B = q(xa, ya * prof), q(xb, yb * prof)
            A2, B2 = q(xa + o[0], ya * prof + o[1]), q(xb + o[0], yb * prof + o[1])
            za, zb = np.where(ya > 0.5, z1, z0), np.where(yb > 0.5, z1, z0)
            Z = np.stack([za, zb, zb - 0.026, za - 0.026], 1)
            Q = np.stack([A, B, B2, A2], 1)
            nn = unitaire(np.column_stack([U * o[0] / b + F * o[1] / b, np.full(n, 0.9)]))
            P3 = np.concatenate([Q, Z[..., None]], 2)
            g = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0])
            inv = np.sum(g * nn, 1) < 0
            P3[inv] = P3[inv][:, ::-1]
            self.f.matiere(OS)
            self.f.poser(P3, np.repeat(nn[:, None], 4, 1), P3[..., :2], teinte=np.repeat(ton[:, None] * 0.72, 4, 1))
        self.numeros(S + F * (prof - 0.27)[:, None], U, F, z0 + (z1 - z0) * (1 - 0.27 / prof))

    def numeros(self, C, U, F, z):
        """Pairs d'un côté, impairs de l'autre, comptés depuis la grand-place, comme dans toute ville qui se respecte."""
        p = self.p
        rue = p.par_rue(np.array([h.seuil for h in p.maisons]), p.rues).argmin(0)
        file = {}
        for i, h in enumerate(p.maisons):
            r = p.rues[rue[i]]
            a, b = min(r.segments(), key=lambda s: _dist(h.seuil, *s))
            u = unitaire(b - a)
            cote = np.sign(u[0] * (h.c - a)[1] - u[1] * (h.c - a)[0])
            k = next(j for j, s in enumerate(r.segments()) if s[0] is a or np.allclose(s[0], a))
            file.setdefault((rue[i], cote), []).append((k * 1000 + float((h.seuil - a) @ u), i))
        nombres = {}
        for (r, cote), l in file.items():
            for j, (_, i) in enumerate(sorted(l)):
                nombres[i] = 2 * j + (1 if cote > 0 else 2)
        self.nombres = nombres
        self.ecrire([(str(nombres[i]), C[i], -U[i], z[i] + 0.0025, 0.20) for i in range(len(C))])

    def ecrire(self, textes, matiere="laiton", teinte="#FFE3AE", graisse=0.15):
        """Des chiffres à plat. Chaque texte : (chaîne, centre, direction de lecture, z, hauteur)."""
        Q, Z = [], []
        for texte, c, u, z, h in textes:
            u = np.asarray(u, float)
            v = np.array([-u[1], u[0]])
            larg = [LARGEURS.get(k, 0.60) for k in texte]
            x = -(sum(larg) + 0.14 * (len(texte) - 1)) / 2
            for k, l in zip(texte, larg):
                for trait in TRAITS[k]:
                    if h < 0.3 and len(trait) > 7:                              # un numéro de porte se lit de près, mais il est petit
                        trait = trait[::2] + ([trait[-1]] if len(trait) % 2 == 0 else [])
                    q = np.asarray(trait, float) + (x, -0.5)
                    ferme = len(q) > 3 and np.allclose(q[0], q[-1])
                    d = unitaire(np.diff(q, axis=0))
                    n = np.stack([-d[:, 1], d[:, 0]], 1)
                    na, nb = np.vstack([n[-1:] if ferme else n[:1], n]), np.vstack([n, n[:1] if ferme else n[-1:]])
                    m = na + nb
                    m = m / np.maximum(0.6, np.sum(m * na, 1))[:, None] * graisse / 2
                    a, b = (q - m) * h, (q + m) * h
                    quad = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)
                    Q.append(c + quad[..., :1] * u + quad[..., 1:] * v), Z.append(np.full(len(quad), z))
                x += l + 0.14
        Q = np.vstack(Q)
        self.plats(Q, np.repeat(np.concatenate(Z)[:, None], 4, 1).reshape(len(Q), 4)[:, 0], lineaire(teinte), matiere, leve=0.0)

    def carrefours(self):
        """À chaque croisement, une rose dont la plus longue pointe montre la grand-place."""
        for c, demi, haute in self.p.carrefours:
            but = np.zeros(2) if not haute else np.array([-150.0, 0.0])
            a = math.atan2(*(but - c)[::-1])
            r = min(demi - 0.12, 1.9)
            if self.d == 0:                                                    # quatorze voussoirs autour d'un disque de pierre bleue
                m = 14
                def couronne(r0, r1, jeu):
                    a0, a1 = TAU * np.arange(m) / m + jeu, TAU * np.arange(1, m + 1) / m - jeu
                    return c + np.stack([np.stack([k * np.cos(t), k * np.sin(t)], 1) for k, t in ((r0, a0), (r1, a0), (r1, (a0 + a1) / 2), (r1, a1), (r0, a1), (r0, (a0 + a1) / 2))], 1)
                self.plats(couronne(r * 0.71, r, 0.0), self.zs, lineaire("#4A443C"), leve=0.002)              # le mortier, taillé comme la pierre qu'il porte
                self.plats(couronne(r * 0.74, r - 0.02, 0.012), self.zs, self.tons(m, IVOIRE, (0.80, 1.0)), leve=0.005)
                self.disque(c, r * 0.72, 28, BLEU, 0.005)
                self.filet(cercle_pts(c, r * 0.725, 28), 0.045, 0.009, ferme=True)
                self.petite_etoile(c, r * 0.52, a, leve=0.012, longue=1.72)
            elif self.d == 1:
                self.plats([cercle_pts(c, r, 14)], self.zs, lineaire(IVOIRE) * 0.80, leve=0.004)
                self.plats([cercle_pts(c, r * 0.735, 12)], self.zs, lineaire(BLEU), leve=0.008)
                self.petite_etoile(c, r * 0.52, a, leve=0.012, longue=1.72)
            else:
                self.plats([cercle_pts(c, r, 8)], self.zs, lineaire("#A9A8A2"), leve=0.010)      # au-dessus de la règle, qui passe d'un trait
        if self.d == 0:
            self.cassis()

    def disque(self, c, r, n, teinte, leve):
        """Un disque de pierre qui épouse le bombement : un éventail autour de son centre, et non d'un point du bord."""
        q = cercle_pts(c, r, n)
        self.plats(np.stack([np.tile(c, (n // 2, 1)), q[0::2], q[1::2], np.roll(q, -1, 0)[1::2]], 1), self.zs, lineaire(teinte), leve=leve)

    def bouches(self):
        """Où une rue débouche dans une plus large : milieu du seuil, sens du seuil, sens de la rue, demi-largeur."""
        out = []
        rues = sorted(self.p.toutes, key=lambda r: -r.largeur)
        for i, r in enumerate(rues):
            for s in rues[i + 1:]:
                if r.haute != s.haute:
                    continue
                for a, b in r.segments():
                    for c, d in s.segments():
                        u, v = unitaire(b - a), unitaire(d - c)
                        det = u[0] * v[1] - u[1] * v[0]
                        if abs(det) < 0.6:
                            continue
                        w = c - a
                        t, q = (w[0] * v[1] - w[1] * v[0]) / det, (w[0] * u[1] - w[1] * u[0]) / det
                        if not (-r.demi < t < np.hypot(*(b - a)) + r.demi):
                            continue
                        for sens in (-1, 1):
                            y = q + sens * (r.demi + CANIVEAU / 2) / abs(det)
                            if -0.5 < y < np.hypot(*(d - c)) + 0.5:
                                out.append((c + v * y, u, v, s.demi))
        return out

    def cassis(self):
        """Au débouché d'une rue plus étroite, une file de pierres prolonge le caniveau : le pavé peut changer de sens."""
        p = self.p
        Q, S = [], []
        for o, u, v, demi in self.bouches():
            m = max(3, int(round(2 * (demi + 0.3) / 0.62)))
            for k in range(m):
                e0, e1 = -demi - 0.3 + (k + 0.02) * 2 * (demi + 0.3) / m, -demi - 0.3 + (k + 0.98) * 2 * (demi + 0.3) / m
                Q.append(np.array([o + u * e0 - v * 0.16, o + u * e1 - v * 0.16, o + u * e1 + v * 0.16, o + u * e0 + v * 0.16])), S.append(u)
        for _, c, rr in p.places:                                              # et tout autour des places, à la bouche de chaque rue
            R = 0.93 * rr - 0.9
            m = int(TAU * R / 0.62)
            for k in range(m):
                a0, a1 = TAU * (k + 0.02) / m, TAU * (k + 0.98) / m
                Q.append(c + np.array([polaire(R + 0.02, a0), polaire(R + 0.02, a1), polaire(R + 0.34, a1), polaire(R + 0.34, a0)])), S.append(polaire(1.0, (a0 + a1) / 2 + math.pi / 2))
        Q, S = np.array(Q), np.array(S)
        plat = np.concatenate([Q, Q.mean(1, keepdims=True)], 1)
        ok = (p.chaussee(plat.reshape(-1, 2)).reshape(len(Q), -1).max(1) < 0.12) & p.dans_ville(Q.mean(1))
        for q, rr in ((k[1], 0.93 * k[2] - 0.9) for k in p.places):
            ok &= np.hypot(*(Q.mean(1) - q).T) > rr - 0.05
        c = Q.mean(1)                                                          # une voie de laiton l'interrompt
        ok &= np.min([np.abs(np.hypot(*c.T) - CADRAN["voie"])] + [distance_segment(c, a, b) for l, _ in self.rails() for a, b in zip(l[:-1], l[1:])], 0) > 1.25
        Q, S = Q[ok], S[ok]
        vus, garde = {}, []
        for i, c in enumerate(Q.mean(1)):                                       # pas deux pierres au même endroit
            k = tuple(np.round(c / 0.3).astype(int))
            if k not in vus:
                vus[k] = i
                garde.append(i)
        Q, S = Q[garde], S[garde]
        self.plats(Q, self.zs, self.tons(len(Q), "#CFD8E0", (0.70, 0.96)), leve=0.004, sens=S)

    def bornes(self):
        """Tous les vingt mètres, entre les deux voies : la distance à la Tour de l'Heure, en laiton sur pierre bleue."""
        n = 32 if self.d == 0 else 14
        textes = []
        for c in self.r.bornes:
            m = int(round(np.hypot(*c)))
            u = np.array([0.0, -1.0]) if c[0] > 1 else np.array([0.0, 1.0]) if c[0] < -1 else np.array([-1.0, 0.0])     # on les lit en s'éloignant de la tour
            v = np.array([-u[1], u[0]])
            self.plats([cercle_pts(c, 0.92, n)], self.zs, lineaire(BLEU), leve=0.005)
            self.filet(cercle_pts(c, 0.86, n), 0.055, 0.010, ferme=True)
            if self.d == 0:
                self.plats([cercle_pts(c + v * 0.52, 0.075, 8)], self.zs, lineaire("#FFE3AE"), "laiton", leve=0.008)
            textes.append((str(m), c - v * 0.08, u, float(self.zs(c)) + 0.0095, 0.60))
        if self.d == 0:
            self.ecrire(textes)
        self.nb_bornes = len(textes)

    # -------------------------------------------------------------- la Place de l'Heure
    def cadran(self):
        """Les douze heures, les soixante minutes, les quatre jalons de la Ronde et les rivets de l'étoile."""
        c, d = CADRAN, self.d
        r0, r1 = c["heures"]
        plaque = self.plaque_place()
        Q, T = [], []
        def barre(a, ra, rb, la, lb):
            u, v = polaire(1.0, a), polaire(1.0, a + math.pi / 2)
            return np.array([u * ra - v * la, u * ra + v * la, u * rb + v * lb, u * rb - v * lb])
        for k in range(60):
            a = -k * TAU / 60
            if k % 5 == 0 and d < 2:
                continue
            if d == 2:
                continue
            q = barre(a, r1 - (0.42 if d == 0 else 0.5), r1 - 0.10, 0.035, 0.05)
            if not plaque(q).any():
                Q.append(q)
        # Heures : grands chiffres de laiton, le pied tourné vers la tour comme sur tout cadran.
        romain = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
        bas, haut = r0 + 0.32, r1 - 0.62
        for h, texte in enumerate(romain):
            a = -h * TAU / 12
            u, v = polaire(1.0, a), polaire(1.0, a - math.pi / 2)             # v : sens de lecture
            if d == 2:
                Q.append(np.array([u * bas - v * 0.35, u * bas + v * 0.35, u * haut + v * 0.35, u * haut - v * 0.35]))
                continue
            larg = {"I": 0.33, "V": 0.88, "X": 0.92}
            total = sum(larg[k] for k in texte)
            x = -total / 2
            for k in texte:
                w = larg[k]
                if k == "I":
                    traits = [((w / 2, 0.0), (w / 2, 1.0), 0.085, 0.10)]
                elif k == "V":
                    traits = [((0.10, 1.0), (w / 2, 0.0), 0.10, 0.07), ((w - 0.10, 1.0), (w / 2, 0.0), 0.045, 0.04)]
                else:
                    traits = [((0.10, 1.0), (w - 0.10, 0.0), 0.10, 0.10), ((0.10, 0.0), (w - 0.10, 1.0), 0.042, 0.042)]
                for (xa, ya), (xb, yb), ea, eb in traits:
                    A, B = v * (x + xa) + u * (bas + (haut - bas) * ya), v * (x + xb) + u * (bas + (haut - bas) * yb)
                    Q.append(np.array([A - v * ea, A + v * ea, B + v * eb, B - v * eb]))
                x += w
            for e, s in ((bas, -1), (haut, 1)):                                 # empattements
                Q.append(np.array([v * (-total / 2 - 0.02) + u * e, v * (total / 2 + 0.02) + u * e, v * (total / 2 + 0.02) + u * (e + s * 0.075), v * (-total / 2 - 0.02) + u * (e + s * 0.075)]))
        self.barres(np.array(Q), 0.012 if d == 0 else 0.010)
        if d == 2:
            return
        # Les jalons de la Ronde : un médaillon par Titan, au milieu de son arc, et quatre agrafes entre les arcs.
        o = np.array(c["ronde_centre"])
        for k in range(4):
            a = math.radians(20 + 90 * k)
            u, v = polaire(1.0, a), polaire(1.0, a + math.pi / 2)
            m, e = o + u * c["ronde_r"], c["ronde_l"] + 0.09
            if not self.sous_etoile(m[None])[0]:
                self.barres(np.array([[m - u * e - v * 0.17, m + u * e - v * 0.17, m + u * e + v * 0.17, m - u * e + v * 0.17]]), 0.012)
            a += math.radians(45)
            m = o + polaire(c["ronde_r"], a)
            if self.sous_etoile(m[None])[0]:                                    # une pointe passe là : on glisse le jalon dans le creux voisin
                for pas in (8, -8, 14, -14, 20, -20):
                    m = o + polaire(c["ronde_r"], a + math.radians(pas))
                    if not self.sous_etoile(m + polaire(0.75, np.arange(8) / 8 * TAU)).any():
                        break
            n = 28 if d == 0 else 12
            self.plats([cercle_pts(m, 0.80, n)], HAUT_RUE, lineaire("#F6E3BE"), "laiton", leve=0.006)
            self.plats([cercle_pts(m, 0.68, n)], HAUT_RUE, lineaire(list(EMAUX.values())[k]) * 0.9, "tuile", leve=0.009)
            if d == 0:
                self.petite_etoile(m, 0.52, math.atan2(*m[::-1]) + math.pi, leve=0.012, longue=1.1)
        if d == 0:
            self.rivets()

    def joints(self):
        """L'appareil de la pierre bleue : un voussoir par minute, d'un bloc sous les heures, en trois pierres ailleurs ; et les dalles
        des pointes. Sans ses joints, l'anneau se lirait comme une peinture."""
        c, Q, plaque = CADRAN, [], self.plaque_place()
        r0, r1 = c["heures"]
        rm = r0 + 0.44 * (r1 - r0)

        def rayon(a, ra, rb, e=0.011):
            u, v = polaire(1.0, a), polaire(1.0, a + math.pi / 2)
            return np.array([u * ra - v * e, u * rb - v * e, u * rb + v * e, u * ra + v * e])
        for k in range(60):
            a, e = -k * TAU / 60, TAU / 120
            Q.append(rayon(a + e, r0, r1))
            if k % 5 == 0:
                continue
            Q.append(rayon(a, rm, r1 - 0.42))
            for x in (a - e, a):
                Q.append(np.array([polaire(rm - 0.011, x), polaire(rm + 0.011, x), polaire(rm + 0.011, x + e), polaire(rm - 0.011, x + e)]))
        Q = [q for q in Q if not plaque(q).any()]
        n = len(Q)
        cu, cw = c["creux"] * math.cos(TAU / 16), c["creux"] * math.sin(TAU / 16)
        for k in range(8):
            u, v = polaire(1.0, k * TAU / 8), polaire(1.0, k * TAU / 8 + math.pi / 2)      # le côté bleu
            bout = c["pointe"] if k % 2 == 0 else c["diagonale"]
            for x in np.arange(cu + 1.3, bout - 1.6, 2.0):
                w = cw * (bout - x) / (bout - cu)
                Q.append(np.array([u * x + v * 0.01, u * x + v * (w - 0.05), u * (x + 0.022) + v * (w - 0.05), u * (x + 0.022) + v * 0.01]))
        teintes = np.where((np.arange(len(Q)) < n)[:, None], lineaire("#3C4C66"), lineaire("#1C2740"))
        self.plats(np.array(Q), HAUT_RUE, teintes, leve=0.002)

    def sous_etoile(self, P, marge=0.0):
        k, w = self.classer(np.asarray(P, float))
        return (w > 0) & ((k == LAITON) | (k == NUIT))

    def barres(self, Q, haut):
        """De petites barres de laiton en léger relief : un dessus, quatre biseaux."""
        n = len(Q)
        c = Q.mean(1, keepdims=True)
        aire = np.sum(Q[..., 0] * np.roll(Q[..., 1], -1, 1) - np.roll(Q[..., 0], -1, 1) * Q[..., 1], 1)
        Q = np.where((aire < 0)[:, None, None], Q[:, ::-1], Q)
        self.plats(Q, self.zs, lineaire("#FFE9BE") * 1.0, "laiton", leve=haut)
        if self.d:
            return
        z = self.zs(Q)
        A, B = Q, np.roll(Q, -1, 1)
        e = B - A
        o = unitaire(np.stack([e[..., 1], -e[..., 0]], -1)) * 0.014
        P = np.stack([np.concatenate([A, (z + haut)[..., None]], 2), np.concatenate([A + o, z[..., None]], 2), np.concatenate([B + o, np.roll(z, -1, 1)[..., None]], 2), np.concatenate([B, (np.roll(z, -1, 1) + haut)[..., None]], 2)], 2).reshape(-1, 4, 3)
        nn = unitaire(np.concatenate([o / 0.014, np.full(o.shape[:2] + (1,), 0.9)], 2)).reshape(-1, 3)
        self.f.matiere("laiton")
        self.f.poser(P, np.repeat(nn[:, None], 4, 1), P[..., :2] * MARTEL, teinte=np.broadcast_to(lineaire("#C9A878"), P.shape))

    def rivets(self):
        """Les plaques de laiton de l'étoile : un joint tous les deux mètres et des rivets sur les bords."""
        c = CADRAN
        J, R = [], []
        for k in range(8):
            a = k * TAU / 8
            u, v = polaire(1.0, a), polaire(1.0, a - math.pi / 2)              # le côté laiton
            bout = c["pointe"] if k % 2 == 0 else c["diagonale"]
            cu, cw = c["creux"] * math.cos(TAU / 16), c["creux"] * math.sin(TAU / 16)
            large = lambda x: cw * (bout - x) / (bout - cu)
            for x in np.arange(cu + 0.7, bout - 1.2, 2.0):
                w = large(x)
                J.append(np.array([u * x + v * 0.02, u * (x + 0.02) + v * 0.02, u * (x + 0.02) + v * (w - 0.03), u * x + v * (w - 0.03)]))
                for s in (-0.14, 0.16):
                    for y in np.arange(0.22, w - 0.2, 0.62):
                        R.append(u * (x + s) + v * y)
            for x in np.arange(cu + 0.4, bout - 0.8, 0.66):
                R.append(u * x + v * 0.13), R.append(u * x + v * (large(x) - 0.13))
            # Un filet de laiton cerne la moitié bleue.
            q = polaire(c["creux"], a + TAU / 16)
            self.filet(np.array([q, u * bout]), 0.07, 0.009, leve=0.001)
        self.plats(np.array(J), HAUT_RUE, lineaire("#5A4126"), "laiton", leve=0.003)
        R = np.array(R)
        n = 6
        a = np.arange(n) / n * TAU
        cone = R[:, None] + np.stack([np.cos(a), np.sin(a)], 1) * 0.034
        P = np.stack([np.concatenate([cone, np.full(cone.shape[:2] + (1,), HAUT_RUE)], 2), np.concatenate([np.roll(cone, -1, 1), np.full(cone.shape[:2] + (1,), HAUT_RUE)], 2),
                      np.broadcast_to(np.concatenate([R, np.full((len(R), 1), HAUT_RUE + 0.012)], 1)[:, None], cone.shape[:2] + (3,))], 2).reshape(-1, 3, 3)
        o = np.concatenate([np.stack([np.cos(a), np.sin(a)], 1), np.full((n, 1), 0.9)], 1)
        N = np.stack([o, np.roll(o, -1, 0), np.tile((0, 0, 1.0), (n, 1))], 1)
        self.f.matiere("laiton")
        self.f.poser(P, unitaire(np.tile(N, (len(R), 1, 1))), P[..., :2], teinte=np.broadcast_to(lineaire("#FFE9BE"), P.shape))

    def plaque_place(self):
        """Là où une plaque du Titan perce la place, l'anneau des heures s'interrompt."""
        c, a, b, t = AFFLEURE_PLACE
        ca, sa = math.cos(t), math.sin(t)
        def dedans(P):
            e = np.asarray(P, float) - c
            x, y = e[..., 0] * ca + e[..., 1] * sa, -e[..., 0] * sa + e[..., 1] * ca
            return (x / (a + 0.25)) ** 2 + (y / (b + 0.25)) ** 2 < 1
        return dedans

    # -------------------------------------------------------------- jardins
    def jardins(self):
        """Pas japonais et carrés de potager."""
        r, d = self.r, self.d
        a = np.random.default_rng(313)
        C, taille = [], []
        for l in r.sentiers:
            q = raffiner(l, 0.2)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            if s[-1] < 1.2:
                continue
            x = np.arange(0.35, s[-1], 0.88)
            x = x + a.uniform(-0.09, 0.09, len(x))
            c = np.stack([np.interp(x, s, q[:, 0]), np.interp(x, s, q[:, 1])], 1)
            t = unitaire(np.gradient(q, axis=0))
            n = np.stack([np.interp(x, s, -t[:, 1]), np.interp(x, s, t[:, 0])], 1)
            C.append(c + n * (np.where(np.arange(len(x)) % 2, 0.10, -0.10) + a.uniform(-0.05, 0.05, len(x)))[:, None])
            taille.append(a.uniform(0.27, 0.36, len(x)))
        C, taille = np.vstack(C), np.concatenate(taille)
        ok = r.en(np.where(r.dedans, 1.0, 0.0), C) > 0.99
        ok &= r.en(r.maisons, C) > 0.05
        from scipy.spatial import cKDTree
        for i, j in sorted(cKDTree(C).query_pairs(0.70)):                       # deux sentiers se rejoignent : une seule pierre
            if ok[i] and ok[j]:
                ok[j] = False
        C, taille = C[ok], taille[ok]
        self.nb_pas = len(C)
        n = len(C)
        z = self.zh(C)
        k = 5 if d == 0 else 4
        ang = np.arange(k) / k * TAU + a.uniform(0, TAU, (n, 1)) + a.uniform(-0.24, 0.24, (n, k))
        ray = taille[:, None] * a.uniform(0.80, 1.16, (n, k))
        el = a.uniform(0.72, 1.0, (n, 1))
        R = np.stack([np.cos(ang) * ray, np.sin(ang) * ray * el], -1)
        haut = C[:, None] + R * 0.90
        t = self.tons(n, "#D9D3C6", (0.58, 0.88))
        bleue = a.random(n) < 0.22
        t[bleue] = self.tons(int(bleue.sum()), "#A7B4C2", (0.60, 0.9))
        self.plats(haut, z + 0.026, t, leve=0.0, mousse=0.35)
        if d == 0:
            pied = C[:, None] + R * 1.05
            P = np.stack([np.concatenate([haut, np.broadcast_to((z + 0.026)[:, None, None], (n, k, 1))], 2), np.concatenate([pied, np.broadcast_to((z - 0.012)[:, None, None], (n, k, 1))], 2),
                          np.concatenate([np.roll(pied, -1, 1), np.broadcast_to((z - 0.012)[:, None, None], (n, k, 1))], 2), np.concatenate([np.roll(haut, -1, 1), np.broadcast_to((z + 0.026)[:, None, None], (n, k, 1))], 2)], 2).reshape(-1, 4, 3)
            o = unitaire(np.concatenate([(R + np.roll(R, -1, 1)) / 2, np.full((n, k, 1), 0.16)], 2)).reshape(-1, 3)
            self.f.matiere(OS, mousse=0.6)
            self.f.poser(P, np.repeat(o[:, None], 4, 1), P[..., :2], teinte=np.repeat(np.repeat(t * 0.55, k, 0)[:, None], 4, 1))
            self.f.matiere(OS, mousse=0.0)
        self.potagers(a)

    def zh(self, P):
        """Hauteur de l'herbe au point P : la même formule que le tapis."""
        P = np.asarray(P, float)
        return onde(P, self.r.en(self.r.libre_herbe, P)) + self.p.z(P)

    def potagers(self, a):
        """Des planches cultivées : sillons levés, bordure de pierre basse."""
        d = self.d
        P, N, T, B, tb = [], [], [], [], []
        for c, l, w in self.r.potagers:
            z = float(self.zh(c[None])[0])
            long_x = l >= w
            L, W = (l, w) if long_x else (w, l)
            m = max(2, int(W / (0.66 if d == 0 else 1.6)))
            coul = np.array([0.66, 0.80, 0.86]) * a.uniform(0.70, 0.95)
            for i in range(m):
                y0, y1 = -W / 2 + 0.12 + (W - 0.24) * i / m, -W / 2 + 0.12 + (W - 0.24) * (i + 1) / m
                y = (y0 + y1) / 2
                for ya, yb, za, zb, ka, kb, s in ((y0, y, 0.004, 0.044, 0.62, 1.05, -1), (y, y1, 0.044, 0.004, 1.05, 0.62, 1)) if d == 0 else ((y0, y1, 0.026, 0.026, 0.9, 0.9, 0),):
                    x0, x1 = -L / 2 + 0.12, L / 2 - 0.12
                    q = np.array([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)])
                    nn = np.array([0, s * 0.32, 1.0])
                    if not long_x:
                        q, nn = np.stack([-q[:, 1], q[:, 0], q[:, 2]], 1), np.array([-nn[1], nn[0], nn[2]])
                    P.append(q + (*c, z)), N.append(np.tile(unitaire(nn), (4, 1))), T.append(coul * np.array([ka, ka, kb, kb])[:, None])
            for x0, y0, x1, y1 in ((-l / 2, -w / 2, l / 2, -w / 2), (l / 2, -w / 2, l / 2, w / 2), (l / 2, w / 2, -l / 2, w / 2), (-l / 2, w / 2, -l / 2, -w / 2)):
                k = max(1, int(np.hypot(x1 - x0, y1 - y0) / (0.85 if d == 0 else 9)))
                A, E = np.array([x0, y0]), np.array([x1 - x0, y1 - y0]) / k
                u = unitaire(E)
                v = np.array([-u[1], u[0]])
                for i in range(k):
                    j = 0.015 if d == 0 else 0
                    B.append(c + np.array([A + E * i + u * j - v * 0.02, A + E * (i + 1) - u * j - v * 0.02, A + E * (i + 1) - u * j + v * 0.12, A + E * i + u * j + v * 0.12])), tb.append(z)
        if P:
            self.f.matiere("terre")
            P = np.array(P)
            self.f.poser(P, np.array(N), P[..., :2], teinte=np.clip(np.array(T), 0, 1))
            self.plats(np.array(B), np.array(tb), self.tons(len(B), "#D9D2C2", (0.50, 0.80)), leve=0.047, mousse=0.4)
        self.nb_potagers = len(self.r.potagers)

    # -------------------------------------------------------------- la Cour des Copistes
    def copistes(self):
        """Des lignes d'écriture en arcs autour de la Salle des Copies. On perd un mot par nuit : les dernières lignes s'effacent."""
        a = np.random.default_rng(600)
        o, (_, c, rr) = np.array([-168.0, 0.0]), self.p.places[2]
        R = 0.93 * rr - 1.6
        Q, T = [], []
        for i, r in enumerate(np.arange(12.4, 34.5, 1.25)):
            reste = 1 - (i / 17.5) ** 1.6
            s, fin = -r * 1.35, r * 1.35
            while s < fin:
                mot = a.uniform(0.5, 1.9)
                garde = a.random() < reste
                if garde:
                    x = s
                    while x < s + mot:
                        l = a.uniform(0.10, 0.34)
                        h0, h1 = sorted(a.choice([0.0, 0.12, 0.30, 0.42], 2, replace=False))
                        t0, t1 = x / r, min(x + l, s + mot) / r
                        genre = a.random()
                        if genre < 0.5:                                         # un jambage
                            e = 0.035 / r
                            q = [polaire(r + h0, t0), polaire(r + h0, t0 + 2 * e), polaire(r + h1, t0 + 2 * e + 0.05 / r), polaire(r + h1, t0 + 0.05 / r)]
                        else:                                                   # une liaison
                            e = 0.032
                            q = [polaire(r + h0, t0), polaire(r + h0, t1), polaire(r + h0 + 2 * e, t1), polaire(r + h0 + 2 * e, t0)]
                        Q.append(o + np.array(q)), T.append(0.70 + 0.3 * a.random())
                        x += l * 0.72
                s += mot + 0.42
        Q, T = np.array(Q), np.array(T)
        m = Q.mean(1)
        ok = (np.hypot(*(m - c).T) < R) & (np.hypot(*(m - o).T) > 10.9)
        Q, T = Q[ok], T[ok]
        if self.d:
            Q, T = Q[::3], T[::3]
        self.plats(Q, self.zs, lineaire(BLEU_NUIT) * T[:, None] * 0.85, leve=0.004)

    # -------------------------------------------------------------- le Titan affleure
    def affleurements(self):
        from .sol_titan import poser_affleurements
        poser_affleurements(self)

    def nez(self):
        """La tranche du plateau et celle de la terrasse : une assise de pierre qui descend de quarante centimètres."""
        p, d = self.p, self.d
        x0, x1, y0, y1 = p.terrasse
        c = p.contour
        bords = []
        pas = (3.0, 9.0, 40.0)[d]
        for a, b in zip(c, np.roll(c, -1, 0)):
            bords.append((a, b, float(p.z((a + b) / 2 * 0.999))))
        x = -197.2
        for a, b in (((x1, y0), (x1, y1)), ((x, y0), (x1, y0)), ((x1, y1), (x, y1))):
            l = raffiner(np.array([a, b], float), pas)
            for u, v in zip(l[:-1], l[1:]):
                bords.append((u, v, p.z_haut))
        A, B, Z = np.array([b[0] for b in bords]), np.array([b[1] for b in bords]), np.array([b[2] for b in bords]) + 0.012
        n = unitaire(np.stack([(B - A)[:, 1], -(B - A)[:, 0]], 1))
        for lo, e, h in ((0.02, 0.0, 0.16), (0.16, -0.05, 0.42)) if d == 0 else ((0.0, 0.0, 0.42),):
            Q = np.stack([np.column_stack([A + n * e, Z - h]), np.column_stack([B + n * e, Z - h]), np.column_stack([B + n * e, Z - (lo if lo > 0.1 else 0)]), np.column_stack([A + n * e, Z - (lo if lo > 0.1 else 0)])], 1)
            self.f.matiere(OS)
            N = np.repeat(np.column_stack([n, np.zeros(len(n))])[:, None], 4, 1)
            s = np.hypot(*(B - A).T)
            uv = np.stack([np.column_stack([0 * s, Z - h]), np.column_stack([s, Z - h]), np.column_stack([s, Z - lo]), np.column_stack([0 * s, Z - lo])], 1)
            self.f.poser(Q, N, uv, teinte=np.repeat(self.tons(len(A), "#E9DFCD", (0.6, 0.85))[:, None], 4, 1))


def _dist(p, a, b):
    from .sol_plan import distance_segment
    return float(distance_segment(np.asarray(p, float)[None], a, b)[0])


def se_touchent(A, B):
    """Vrai pour chaque rectangle de A[n, 4, 2] qui en chevauche au moins un de B[m, 4, 2]."""
    libre = np.zeros((len(A), len(B)), bool)
    for cote in (0, 1):
        for k in (0, 1):
            u = unitaire(((A, B)[cote][:, k + 1] - (A, B)[cote][:, k]))
            a = np.einsum("nki,ni->nk", A, u)[:, None] if cote == 0 else np.einsum("nki,mi->nmk", A, u)
            b = np.einsum("mki,ni->nmk", B, u) if cote == 0 else np.einsum("mki,mi->mk", B, u)[None]
            libre |= (a.max(-1) < b.min(-1)) | (b.max(-1) < a.min(-1))
    return (~libre).any(1)


# La plaque de carapace qui perce la grand-place : centre, demi-axes, angle. Entre VII et VIII heures, sous les étals.
AFFLEURE_PLACE = (polaire(19.6, math.radians(135 + 0.0)), 3.1, 1.75, math.radians(135 + 90 + 14))


# ------------------------------------------------------------------------------------------------ découpe en actifs
@lru_cache(maxsize=NIVEAUX)
def ville(d: int) -> Paveur:
    return Paveur(d)


@lru_cache(maxsize=NIVEAUX)
def _parts(d: int) -> dict:
    """Range chaque face dans sa dalle d'actif."""
    f = ville(d).f
    out = {}
    for p, n, uv, c, m in f.lots:
        q = p.mean(1)
        i = np.clip(np.floor((q[:, 0] - X0) / PAS_X), 0, NX - 1).astype(int)
        j = np.clip(np.floor((q[:, 1] - Y0) / PAS_Y), 0, NY - 1).astype(int)
        cle = i * NY + j
        for k in np.unique(cle):
            s = cle == k
            out.setdefault((int(k) // NY, int(k) % NY), []).append((p[s], n[s], uv[s], c[s], m))
    return out


def dalle(i: int, j: int, d: int) -> Forge:
    """La dalle d'actif (i, j), dans le repère de la ville."""
    src = ville(d).f
    f = Forge(f"SM_AEL_OST_Sol_{i}_{j}", d)
    lots = _parts(d).get((i, j), [])
    utiles = sorted({l[4] for l in lots})
    f.noms = [src.noms[m] for m in utiles]
    f.lots = [(p, n, uv, c, utiles.index(m)) for p, n, uv, c, m in lots]
    f.volumes = [v.copy() for v in collisions(i, j)]
    return f


def _couper(poly, a, n):
    """Garde d'un polygone convexe la part où (p - a)·n <= 0."""
    out = []
    for p, q in zip(poly, np.roll(poly, -1, 0)):
        dp, dq = (p - a) @ n, (q - a) @ n
        if dp <= 0:
            out.append(p)
        if dp * dq < 0:
            out.append(p + (q - p) * dp / (dp - dq))
    return np.array(out)


@lru_cache(maxsize=None)
def collisions(i: int, j: int) -> tuple:
    """Le plan de marche : des plaques convexes dont le dessus est à z = 0 exactement, ou 12 sur la terrasse."""
    p = plan()
    x0, x1, y0, y1 = p.terrasse
    xs = sorted({X0 + i * PAS_X, X0 + (i + 1) * PAS_X} | {v for v in [x1] + [a[0] for a, *_ in p.rampes] if X0 + i * PAS_X < v < X0 + (i + 1) * PAS_X})
    ys = {Y0 + j * PAS_Y, Y0 + (j + 1) * PAS_Y} | {v for v in (y0, y1) if Y0 + j * PAS_Y < v < Y0 + (j + 1) * PAS_Y}
    for a, _, l, _ in p.rampes:
        ys |= {v for v in (a[1] - l / 2, a[1] + l / 2) if Y0 + j * PAS_Y < v < Y0 + (j + 1) * PAS_Y}
    ys = sorted(ys)
    out = []
    for xa, xb in zip(xs[:-1], xs[1:]):
        rangee = []
        for ya, yb in zip(ys[:-1], ys[1:]):
            c = np.array([(xa + xb) / 2, (ya + yb) / 2])
            if p.dans_rampe(c[None])[0]:
                rangee.append(None)
                continue
            rangee.append([ya, yb, float(p.z(c))])
        fondus = []
        for r in rangee:                                                        # deux plaques voisines de même hauteur n'en font qu'une
            if r and fondus and fondus[-1] and fondus[-1][2] == r[2] and abs(fondus[-1][1] - r[0]) < 1e-9:
                fondus[-1][1] = r[1]
            else:
                fondus.append(list(r) if r else None)
        for r in fondus:
            if not r:
                continue
            q = np.array([(xa, r[0]), (xb, r[0]), (xb, r[1]), (xa, r[1])])
            for a, b in zip(p.contour, np.roll(p.contour, -1, 0)):
                e = b - a
                q = _couper(q, a, np.array([e[1], -e[0]]))
                if len(q) < 3:
                    break
            if len(q) < 3:
                continue
            aire = 0.5 * abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
            if aire < 0.5:
                continue
            out.append(np.vstack([np.column_stack([q, np.full(len(q), r[2])]), np.column_stack([q, np.full(len(q), r[2] - 0.6)])]))
    return tuple(out)


def _pleines():
    """Les dalles d'actifs qui portent vraiment du sol, sans construire la ville."""
    p = plan()
    out = []
    for i in range(NX):
        for j in range(NY):
            if collisions(i, j):
                out.append((i, j))
    return out


CATALOGUE = {f"SM_AEL_OST_Sol_{i}_{j}": Actif(lambda d, i=i, j=j: dalle(i, j, d), budget=60000, lods=(0, 1, 2), ecrans=(1.0, 0.45, 0.12),
                                              note="sol de la ville, à poser à l'origine ; collisions planes, exactes") for i, j in _pleines()}


if __name__ == "__main__":
    raise SystemExit(main(CATALOGUE))
