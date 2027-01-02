"""Formes : des pièces réelles (planche, cordage, cerclage, étoffe) assemblées en objets.

Repère de travail : mètres, Z vers le haut, la façade d'un objet regarde vers −Y, l'origine est au sol, au centre.
Chaque sommet porte cinq masques utiles au jeu : occlusion, mousse et algue, teinte de la pièce, souplesse au vent, et
distance en mètres à l'arête vive la plus proche (un mètre quand rien ne s'use).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

MATIERES = ("Bois", "Metal", "Etoffe", "Terre", "Vivant", "Jardin")
AO, MOUSSE, TEINTE, VENT, BORD, NEUF, HASARD, BAT, DEPOT = range(9)   # HASARD et BAT ne servent qu'aux plantes ; DEPOT : ce que l'usage a laissé, de −1 (graisse noire) à 1 (sel blanc), −0,35 pour le poli des mains


def resserre(m: "Maille", centres, rayons, pas, tours=6) -> "Maille":
    """Coupe les arêtes plus longues que `pas` autour de chaque centre ; `rayons` : (x, y, z) de chaque zone. Plus loin, les mailles s'élargissent."""
    from .usure import cotes, coupe
    q, r = np.asarray(centres, float).reshape(-1, 3), np.asarray(rayons, float).reshape(-1, 3)
    for _ in range(tours):
        i, j = cotes(m)
        x = np.linspace(0, 1, 7)[:, None, None]
        p = m.v[i] * (1 - x) + m.v[j] * x                                        # le long de l'arête : elle peut passer sur un centre sans s'y arrêter
        loin = np.full(len(i), np.inf)
        for o, s in zip(q, r):
            loin = np.minimum(loin, (np.abs((p - o) / s)).max(-1).min(0))
        c = np.linalg.norm(m.v[i] - m.v[j], axis=1) > pas * np.where(loin < 1, 1.0, np.where(loin < 2.2, 2.6, 1e9))
        if not c.any():
            break
        m = coupe(m, i[c], j[c])
    return m


def unit(a, axe=-1):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=axe, keepdims=True), 1e-12)


@dataclass
class Maille:
    v: np.ndarray            # sommets (n, 3)
    n: np.ndarray            # normales (n, 3)
    uv: np.ndarray           # (n, 2)
    c: np.ndarray            # masques (n, 9)
    t: np.ndarray            # triangles (m, 3)
    m: np.ndarray            # matière de chaque triangle
    p: np.ndarray            # pièce de chaque triangle : sert aux niveaux de détail et aux collisions

    @staticmethod
    def vide():
        z = lambda *f: np.zeros(f)
        return Maille(z(0, 3), z(0, 3), z(0, 2), z(0, 9), np.zeros((0, 3), int), np.zeros(0, int), np.zeros(0, int))

    def __add__(self, b: "Maille") -> "Maille":
        return joint([self, b])

    def deplace(self, x=0.0, y=0.0, z=0.0):
        return replace(self, v=self.v + [x, y, z])

    def tourne(self, axe, degres, centre=(0, 0, 0)):
        r = rotation(axe, degres)
        c = np.asarray(centre, float)
        return replace(self, v=(self.v - c) @ r.T + c, n=self.n @ r.T)

    def rx(self, d, centre=(0, 0, 0)): return self.tourne((1, 0, 0), d, centre)
    def ry(self, d, centre=(0, 0, 0)): return self.tourne((0, 1, 0), d, centre)
    def rz(self, d, centre=(0, 0, 0)): return self.tourne((0, 0, 1), d, centre)

    def echelle(self, sx, sy=None, sz=None):
        s = np.array([sx, sx if sy is None else sy, sx if sz is None else sz], float)
        t = self.t[:, ::-1] if np.prod(s) < 0 else self.t
        return replace(self, v=self.v * s, n=unit(self.n / s), t=t)

    def pose(self, repere):
        """Place la pièce dans un repère (3, 4) : colonnes x, y, z puis origine."""
        r = np.asarray(repere, float)
        return replace(self, v=self.v @ r[:, :3].T + r[:, 3], n=unit(self.n @ r[:, :3].T))

    def deforme(self, f, eps=1e-4):
        """Applique une déformation continue ; les normales suivent par différences finies."""
        v = f(self.v)
        j = np.stack([(f(self.v + e) - f(self.v - e)) / (2 * eps) for e in np.eye(3) * eps], -1)
        cof = np.stack([np.cross(j[:, :, 1], j[:, :, 2]), np.cross(j[:, :, 2], j[:, :, 0]), np.cross(j[:, :, 0], j[:, :, 1])], -1)
        return replace(self, v=v, n=unit(np.einsum("nij,nj->ni", cof, self.n)))

    def masque(self, canal, valeur):
        c = self.c.copy()
        c[:, canal] = valeur(self.v) if callable(valeur) else valeur
        return replace(self, c=c)

    def teinte(self, x): return self.masque(TEINTE, x)

    def piece(self, k: int):
        return replace(self, p=np.full(len(self.t), k))

    def garde(self, triangles) -> "Maille":
        t = self.t[triangles]
        u, inv = np.unique(t, return_inverse=True)
        return Maille(self.v[u], self.n[u], self.uv[u], self.c[u], inv.reshape(-1, 3), self.m[triangles], self.p[triangles])

    def boite(self):
        return self.v.min(0), self.v.max(0)

    @property
    def aires(self):
        a, b, c = self.v[self.t].transpose(1, 0, 2)
        return 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def joint(pieces, distinctes=True) -> Maille:
    """Assemble des pièces. Chacune garde son numéro propre."""
    pieces = [q for q in pieces if q is not None and len(q.t)]
    if not pieces:
        return Maille.vide()
    dv, dp, t, p = 0, 0, [], []
    for q in pieces:
        t.append(q.t + dv)
        p.append(q.p + dp)
        dv += len(q.v)
        if distinctes:
            dp += int(q.p.max()) + 1
    return Maille(np.concatenate([q.v for q in pieces]), np.concatenate([q.n for q in pieces]), np.concatenate([q.uv for q in pieces]),
                  np.concatenate([q.c for q in pieces]), np.concatenate(t), np.concatenate([q.m for q in pieces]), np.concatenate(p))


def rotation(axe, degres):
    a = unit(axe)
    t = math.radians(degres)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


def masques(n, teinte=0.5):
    return np.tile([1.0, 0.0, teinte, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0], (n, 1))


def nettoie(m: Maille, aire=1e-10) -> Maille:
    """Retire les triangles sans surface et tourne chaque triangle du côté de ses normales."""
    a, b, c = m.v[m.t].transpose(1, 0, 2)
    g = np.cross(b - a, c - a)
    ok = np.linalg.norm(g, axis=1) > 2 * aire
    t, g = m.t[ok], g[ok]
    envers = np.einsum("ij,ij->i", g, m.n[t].sum(1)) < 0
    t = np.where(envers[:, None], t[:, ::-1], t)
    return replace(m, t=t, m=m.m[ok], p=m.p[ok])


def pente(valeurs, s):
    """Variation le long d'une abscisse, même si deux points tombent au même endroit."""
    return np.gradient(valeurs, s + np.arange(len(s)) * 1e-7, axis=0)


def grille(nl, nc, ferme_l=False, ferme_c=False):
    """Triangles d'une grille de nl lignes sur nc colonnes, une diagonale sur deux retournée."""
    i, j = np.meshgrid(np.arange(nl if ferme_l else nl - 1), np.arange(nc if ferme_c else nc - 1), indexing="ij")
    a, b = i * nc + j, i * nc + (j + 1) % nc
    c, d = ((i + 1) % nl) * nc + j, ((i + 1) % nl) * nc + (j + 1) % nc
    pair = ((i + j) % 2 == 0)[..., None, None]
    t = np.where(pair, np.stack([np.stack([a, b, d], -1), np.stack([a, d, c], -1)], -2), np.stack([np.stack([a, b, c], -1), np.stack([b, d, c], -1)], -2))
    return t.reshape(-1, 3)


# ------------------------------------------------------------------------------------------------ chemins

def courbe(points, pas=0.05, ferme=False, tension=0.5):
    """Courbe de Catmull-Rom centripète passant par les points, rééchantillonnée à pas régulier."""
    p = np.asarray(points, float)
    if len(p) == 2 and not ferme:
        n = max(2, round(np.linalg.norm(p[1] - p[0]) / pas) + 1)
        return p[0] + np.linspace(0, 1, n)[:, None] * (p[1] - p[0])
    q = np.concatenate([p[-1:], p, p[:2]]) if ferme else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    r = []
    for k in range(len(p) if ferme else len(p) - 1):
        a, b, c, d = q[k:k + 4]
        t1 = np.linalg.norm(b - a) ** tension + 1e-9
        t2 = t1 + np.linalg.norm(c - b) ** tension + 1e-9
        t3 = t2 + np.linalg.norm(d - c) ** tension + 1e-9
        t = np.linspace(t1, t2, 24, endpoint=False)[:, None]
        A1, A2, A3 = (t1 - t) / t1 * a + t / t1 * b, (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c, (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
        B1, B2 = (t2 - t) / t2 * A1 + t / t2 * A2, (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
        r.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    r = np.concatenate(r + [p[:1] if ferme else p[-1:]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(r, axis=0), axis=1))])
    n = max(3 if ferme else 2, round(s[-1] / pas) + 1)
    x = np.linspace(0, s[-1], n)
    e = np.stack([np.interp(x, s, r[:, k]) for k in range(3)], 1)
    return e[:-1] if ferme else e


def reperes(pts, ferme=False, haut=None):
    """Repères transportés le long d'un chemin, sans torsion parasite : (droite, haut, tangente), et longueurs cumulées."""
    p = np.asarray(pts, float)
    d = np.roll(p, -1, 0) - np.roll(p, 1, 0) if ferme else np.gradient(p, axis=0)
    t = unit(d)
    h = np.asarray(haut, float) if haut is not None else np.array([0, 0, 1.0])
    if abs(h @ t[0]) > 0.95 * np.linalg.norm(h):
        h = np.array([0, 1.0, 0]) if abs(t[0][1]) < 0.9 else np.array([1.0, 0, 0])
    u = unit(h - (h @ t[0]) * t[0])
    us = [u]
    for i in range(1, len(p)):
        v = us[-1] - (us[-1] @ t[i]) * t[i]
        us.append(v / max(np.linalg.norm(v), 1e-12))
    us = np.array(us)
    if ferme:           # la torsion qui reste au bouclage se répartit sur tout le tour
        v = unit(us[-1] - (us[-1] @ t[0]) * t[0])
        a = math.atan2(np.cross(v, us[0]) @ t[0], v @ us[0])
        s = np.linspace(0, 1, len(p), endpoint=False)
        r = np.cross(t, us)
        us = np.cos(a * s)[:, None] * us + np.sin(a * s)[:, None] * r
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    return np.cross(us, t) * -1.0, us, t, s


# ------------------------------------------------------------------------------------------------ atelier

class Atelier:
    """Donne aux pièces leurs matières : quelle planche, quelle bande, à quel endroit. Tirages reproductibles."""

    def __init__(self, planches: dict, graine: int, fin=False):
        """`fin` : garder toute la finesse des étoffes calculées, pour la version haute. Les tirages restent les mêmes."""
        self.pl, self.r, self.fin = planches, np.random.default_rng(graine), fin
        self.finesse = 1.0                                                       # moins de 1 pour une échoppe entière : mêmes formes, des mailles plus larges

    def zone(self, nom):
        """« Bois:moyen1 » → (planche, zone, indice de matière)."""
        a, b = nom.split(":")
        return self.pl[a], self.pl[a].zones[b], MATIERES.index(a)

    def choix(self, *noms):
        return noms[int(self.r.integers(len(noms)))]

    def u(self, a=0.0, b=1.0):
        return float(self.r.uniform(a, b))

    # ---- pièces

    def loft(self, pans, O, D, H, T, u, ech=None, u0=None, teinte=None) -> Maille:
        """Fait filer une section le long d'un chemin. `pans` : [(xy, normales, v en mètres, zone)]."""
        r = []
        M = len(O)
        ech = np.ones((M, 2)) if ech is None else np.broadcast_to(np.asarray(ech, float).reshape(M, -1), (M, 2))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(O, axis=0), axis=1))])
        ouvre = pente(ech, s) if M > 1 else np.zeros((M, 2))
        for xy, nn, v, zone, *rep in pans:
            pl, z, mat = self.zone(zone)
            k = len(xy)
            xy, nn = np.asarray(xy, float), np.asarray(nn, float)
            P = O[:, None] + (xy[None, :, :1] * ech[:, None, :1]) * D[:, None] + (xy[None, :, 1:] * ech[:, None, 1:]) * H[:, None]
            pe = (xy[None] * nn[None] * ouvre[:, None]).sum(-1)[..., None]
            N = unit(nn[None, :, :1] / ech[:, None, :1] * D[:, None] + nn[None, :, 1:] / ech[:, None, 1:] * H[:, None] - pe * T[:, None])
            a = (self.u(0, z.l) if u0 is None else u0) if z.file else 0.0
            f = rep[0] if rep else 1.0
            uv = pl.uv(z.nom, np.broadcast_to((a + np.asarray(u) * f)[:, None], (M, k)), np.broadcast_to(np.asarray(v)[None], (M, k)))
            r.append(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(M * k, 0.5 if teinte is None else teinte), grille(M, k), np.full(2 * (M - 1) * (k - 1), mat), np.zeros(2 * (M - 1) * (k - 1), int)))
        return nettoie(joint(r, False))

    FACES = {"brut": ("large1", "large2", "moyen1", "moyen2", "moyen3", "moyen4", "etroit1", "etroit2", "etroit3"),
             "equarri": ("equarri1", "equarri2"), "indigo": ("peint1",), "ivoire": ("peint2",)}

    def face_bois(self, largeur, sorte="brut"):
        """Bande dont la largeur peinte est la plus proche de celle demandée, au hasard parmi les ex aequo."""
        noms = self.FACES[sorte]
        z = self.pl["Bois"].zones
        e = np.array([abs(math.log(z[n].h / largeur)) for n in noms])
        bons = [n for n, x in zip(noms, e) if x < e.min() + 0.16]
        return "Bois:" + bons[int(self.r.integers(len(bons)))]

    def planche(self, L, l, e, sorte="brut", arete=None, ondule=1.0, bouts=True, ebreche=1, dessous=True, teinte=None, pas=0.22, bande=None) -> Maille:
        """Planche le long de X, dessus vers +Z, centrée. Arêtes abattues, bords vivants, quelques éclats. `bande` : la zone de bois du dessus, sinon au hasard."""
        R = self.r
        a, b = l / 2, e / 2
        c = min(arete if arete is not None else 0.0045 + 0.03 * e, 0.42 * e, 0.3 * l)
        xs = list(np.linspace(-L / 2 + c, L / 2 - c, max(2, round(L / pas) + 1)))
        coups = []
        for _ in range(round(R.poisson(ebreche * L) * min(1.0, 0.25 + 0.75 * self.finesse)) if ebreche else 0):
            x0, lar = R.uniform(-0.46, 0.46) * L, R.uniform(0.012, 0.035)
            coups.append((x0, lar, R.choice([-1, 1]), R.choice([-1, 1]), R.uniform(0.35, 1.0) * min(0.016, 0.35 * e)))
        xs = np.unique(np.clip(np.round(xs, 5), -L / 2 + c, L / 2 - c))
        xs = xs[np.concatenate([[True], np.diff(xs) > 0.004])]
        xs[-1] = L / 2 - c
        O = np.zeros((len(xs), 3))
        O[:, 0] = xs
        D, H, T = (np.tile(q, (len(xs), 1)) for q in ((0.0, 1, 0), (0.0, 0, 1), (1.0, 0, 0)))
        zf, zd, z1, z2 = bande or self.face_bois(l, sorte), self.face_bois(l, "brut" if sorte in ("indigo", "ivoire") else sorte), *(f"Bois:chant{1 + int(R.integers(3))}" for _ in range(2))
        if e > 0.075:      # une poutre a quatre vraies faces
            z1, z2 = self.face_bois(e, sorte), self.face_bois(e, sorte)
        larg = 2 * (a - c) + 2 * c * math.sqrt(2)
        def pan(zone, dessus):
            h = self.zone(zone)[1].h
            f = h / larg
            v = np.array([0, c * math.sqrt(2), larg / 2, larg - c * math.sqrt(2), larg]) * f
            s = 1 if dessus else -1
            xy = np.array([(-a, b - c), (-a + c, b), (0, b), (a - c, b), (a, b - c)]) * [s, s]
            nn = np.array([(-1, 0), (0, 1), (0, 1), (0, 1), (1, 0)]) * [s, s]
            return xy, nn, v if R.random() < 0.5 else h - v, zone, f
        def cote(zone, s):
            h = self.zone(zone)[1].h
            f = h / (2 * (b - c))
            return np.array([(s * a, b - c), (s * a, -b + c)]), np.array([(s, 0), (s, 0)]), np.array([0, h]), zone, min(f, 1.6)
        pans = [pan(zf, True), cote(z1, 1), cote(z2, -1)] + ([pan(zd, False)] if dessous else [])
        u = (xs + L / 2) * (1 if R.random() < 0.5 else -1)
        m = self.loft(pans, O, D, H, T, u)
        ph = R.uniform(0, 6.28, 8)
        if coups:                                                                # le bois ne cède qu'autour du coup : il faut assez de points pour le montrer là, et là seulement
            m = resserre(m, [(x0, sy * a, sz * b) for x0, _, sy, sz, _ in coups], [(1.9 * lar, 3.0 * p + c, 3.0 * p + c) for _, lar, _, _, p in coups], 0.0075 / self.finesse)
        m = replace(m, uv=m.uv + [ph[6] / 6.28, 0])                              # débitée ailleurs dans le tronc : deux planches n'ont jamais leurs noeuds au même endroit
        if bouts:
            m = joint([m, *(self._bout_rect(a, b, c, L, s) for s in (-1, 1))], False)
        # ondulations du bord, vrille et creux : aucune planche du port n'est droite
        g = ondule
        def f(q):
            x, y, z = q.T
            k = 1 + g * (0.0035 / max(a, 0.03)) * (np.sin(5.1 * x + ph[0]) + 0.6 * np.sin(13 * x + ph[1])) * 0.5
            ep = 1 + g * 0.030 * np.sin(4.3 * x + ph[2])
            y2, z2 = y * k, z * ep
            for i, (x0, lar, sy, sz, p) in enumerate(coups):                     # éclat : franc d'un côté, filant dans le fil de l'autre ; son fond est fait de fibres arrachées
                q = (x - x0) / (lar * np.where((x > x0) == (i % 2 == 0), 1.5, 0.62))
                fond = 1 + 0.22 * np.sin(310 * y + ph[i % 6]) * np.sin(240 * z + ph[(i + 1) % 6]) + 0.16 * np.sin(620 * y + 190 * x + ph[(i + 2) % 6])
                w = np.exp(-q ** 4) * np.clip(1 - np.abs(y - sy * a) / (2.2 * p + c), 0, 1) * np.clip(1 - np.abs(z - sz * b) / (1.6 * p + c), 0, 1) ** 0.7 * fond
                y2 = y2 - sy * p * w
                z2 = z2 - sz * 0.60 * p * w
            vr = g * 0.020 * (x / max(L, 0.4)) * math.sin(ph[3])
            z2 = z2 + vr * y2 + g * 0.0016 * np.sin(2.2 * x + ph[4]) * min(1.0, L) + g * 0.05 * math.sin(ph[5]) * (y ** 2 - a * a / 3)
            return np.stack([x, y2, z2], 1)
        m = m.deforme(f)
        m = m.teinte(R.random() if teinte is None else teinte)
        return self._sale_bouts(m, L)

    def _sale_bouts(self, m, L):
        """Un bout de bois boit l'eau : il est plus sombre sur trois centimètres."""
        c = m.c.copy()
        d = L / 2 - np.abs(m.v[:, 0])
        c[:, AO] *= 1 - 0.20 * np.clip(1 - d / 0.035, 0, 1)
        return replace(m, c=c)

    def _bout_rect(self, a, b, c, L, s):
        """Bout d'une planche : quatre petits pans d'arête, puis le bois de bout."""
        pl, z, mat = self.zone("Bois:" + ("bout_carre1" if b > 0.55 * a else self.choix("bout_plat1", "bout_plat2")))
        x0, x1 = s * (L / 2 - c), s * L / 2
        ext = np.array([(-a, b - c), (-a + c, b), (a - c, b), (a, b - c), (a, -b + c), (a - c, -b), (-a + c, -b), (-a, -b + c)])
        i = np.array([(-a + c, b - c), (-a + c, b - c), (a - c, b - c), (a - c, b - c), (a - c, -b + c), (a - c, -b + c), (-a + c, -b + c), (-a + c, -b + c)])
        ne = np.array([(-1, 0), (0, 1), (0, 1), (1, 0), (1, 0), (0, -1), (0, -1), (-1, 0)], float)
        v = np.concatenate([np.column_stack([np.full(8, x0), ext]), np.column_stack([np.full(8, x1), i])])
        n = np.concatenate([np.column_stack([np.zeros(8), ne]), np.tile([s, 0.0, 0.0], (8, 1))])
        q = v[:, 1:]
        uv = pl.uv(z.nom, (0.5 + 0.5 * q[:, 0] / a) * z.l, (0.5 - 0.5 * q[:, 1] / b) * z.h)
        t = np.array([(k, (k + 1) % 8, 8 + (k + 1) % 8) for k in range(8)] + [(k, 8 + (k + 1) % 8, 8 + k) for k in range(8)] + [(8, 10, 12), (8, 12, 14)])
        return nettoie(Maille(v, n, uv, masques(16), t, np.full(len(t), mat), np.zeros(len(t), int)))

    def tube(self, pts, rayon, zone, cotes=8, ferme=False, haut=None, bouts=False, tour=1.0, teinte=None, torsion=0.0, bosse=0.0, u0=None, torons=4, plat=None) -> Maille:
        """Tige, anneau ou cordage le long d'un chemin.

        `bosse` : relief des `torons` dans la silhouette (0 = lisse) ; `plat` : part d'écrasement, une seule ou une par
        point, dans la direction perpendiculaire à `haut` (une corde serrée contre un montant s'y couche).
        """
        p = np.asarray(pts, float)
        D, H, T, s = reperes(p, ferme, haut)
        rayon = np.broadcast_to(np.asarray(rayon, float), len(p)).copy()
        if ferme:
            p, D, H, T, rayon = (np.concatenate([q, q[:1]]) for q in (p, D, H, T, rayon))
            s = np.concatenate([s, [s[-1] + np.linalg.norm(p[-1] - p[-2])]])
        pl, z, mat = self.zone(zone)
        k = 2 * math.pi * float(rayon.mean()) / (z.h * tour)                 # échelle : le tour du tube couvre toute la bande
        u = s / k
        if ferme:
            u = u * max(1, round(u[-1] / z.l * 12)) / 12 * z.l / u[-1] if z.file else u
        a = np.linspace(0, 2 * math.pi, cotes + 1)
        ca, sa = np.cos(a), np.sin(a)
        base = self.u(0, z.l) if u0 is None else u0
        r = np.repeat(rayon[:, None], cotes + 1, 1)
        if bosse:        # les torons de la silhouette suivent ceux de la texture
            r = r * (1 - bosse * np.cos(torons * a[None] + 2 * math.pi * torons * torsion * ((base + u) / z.l)[:, None]))
        k1 = np.broadcast_to(np.asarray(0.0 if plat is None else plat, float), len(rayon) - bool(ferme))
        k1 = 1 - (np.concatenate([k1, k1[:1]]) if ferme else k1)[:, None, None]
        k2 = k1 ** -0.6
        P = p[:, None] + r[..., None] * (ca[None, :, None] * k1 * D[:, None] + sa[None, :, None] * k2 * H[:, None])
        dr = pente(rayon, s)
        N = unit(ca[None, :, None] / k1 * D[:, None] + sa[None, :, None] / k2 * H[:, None] - dr[:, None, None] * T[:, None])
        uv = pl.uv(z.nom, np.broadcast_to((base + u)[:, None], r.shape), np.broadcast_to((1 - a / (2 * math.pi))[None] * z.h * tour, r.shape))
        n = len(p)
        m = Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(r.size, self.u() if teinte is None else teinte), grille(n, cotes + 1), np.full(2 * (n - 1) * cotes, mat), np.zeros(2 * (n - 1) * cotes, int))
        if bouts and not ferme and zone.startswith(("Etoffe:corde", "Etoffe:filin")) and rayon.min() >= 0.0065:
            m = joint([m, *(self._bout_corde(p[i], sg * T[i], D[i], H[i], rayon[i], cotes, zone, float(m.c[0, TEINTE])) for i, sg in ((0, -1), (-1, 1)))], False)
        elif bouts and not ferme:
            m = joint([m, *(self._calotte(p[i], sg * T[i], D[i], H[i], rayon[i], cotes, uv[i], mat, bouts) for i, sg in ((0, -1), (-1, 1)))], False)
        return nettoie(m)

    def _bout_corde(self, o, t, d, h, r, cotes, zone, teinte) -> Maille:
        """Bout de cordage : une surliure de ficelle, puis les torons qui s'ouvrent et leur coupe."""
        a = np.linspace(0, 2 * math.pi, cotes + 1)
        e = np.cos(a)[:, None] * d + np.sin(a)[:, None] * h
        L = 1.7 * r
        r_ = []
        def anneaux(prof, nom, autour):
            pl, z, mat = self.zone(nom)
            k = len(prof)
            P = np.stack([o + x * t + q * r * e for x, q in prof], 1)
            pq = np.array([(x, q * r) for x, q in prof])
            g = np.gradient(pq, axis=0)
            N = unit(np.stack([e * gx - t * gr for gx, gr in g], 1))
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pq, axis=0), axis=1))])
            f = z.h / (2 * math.pi * r)
            u0 = self.u(0, z.l - 0.2)
            if autour:                                                      # la ficelle tourne autour : sa longueur suit le tour
                uv = pl.uv(z.nom, np.broadcast_to((u0 + a * 1.08 * r)[:, None], P.shape[:2]), np.broadcast_to(np.clip(s / s[-1], 0, 1)[None] * z.h, P.shape[:2]))
            else:
                uv = pl.uv(z.nom, np.broadcast_to((u0 + s * f)[None], P.shape[:2]), np.broadcast_to((1 - a / (2 * math.pi))[:, None] * z.h, P.shape[:2]))
            tr = grille(*P.shape[:2])
            m = Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(P.shape[0] * k, teinte), tr, np.full(len(tr), mat), np.zeros(len(tr), int))
            g_ = np.cross(m.v[tr[:, 1]] - m.v[tr[:, 0]], m.v[tr[:, 2]] - m.v[tr[:, 0]])
            return m if (g_ * m.n[tr].sum(1)).sum() > 0 else replace(m, t=tr[:, ::-1])
        r_.append(anneaux([(-L, 1.0), (-0.92 * L, 1.12), (-0.08 * L, 1.12), (0.0, 0.98)], "Etoffe:filin1", True))
        ev = self.u(1.10, 1.24)
        r_.append(anneaux([(-0.02 * L, 0.96), (0.45 * r, 1.06), (1.15 * r, ev)], zone, False))
        coupe = self.disque(r * ev * 0.995, "Etoffe:bout_corde2" if zone.endswith("corde3") else "Etoffe:bout_corde1", cotes, bombe=0.32 * r, rangs=[0.0, 0.6, 1.0], teinte=teinte)
        dd = d if np.cross(d, h) @ t > 0 else -d
        r_.append(coupe.pose(np.column_stack([dd, np.cross(t, dd), t, o + 1.13 * r * t])))
        return joint(r_, False)

    def _calotte(self, o, t, d, h, r, cotes, uv, mat, forme):
        """Bout bombé d'une tige : une couronne et une pointe ronde."""
        a = np.linspace(0, 2 * math.pi, cotes + 1)
        e = np.cos(a)[:, None] * d + np.sin(a)[:, None] * h
        g = 0.55 if forme is True else float(forme)
        v = np.concatenate([o + r * e, o + 0.72 * r * e + 0.70 * g * r * t, (o + g * r * t)[None]])
        n = np.concatenate([e, unit(0.7 * e + 0.7 * t), t[None]])
        k = cotes + 1
        centre = uv.mean(0)
        q = np.concatenate([uv, uv * [1, 1] + [0.002, 0], centre[None] + [0.004, 0]])
        tr = [(i, i + 1, k + i) for i in range(cotes)] + [(i + 1, k + i + 1, k + i) for i in range(cotes)] + [(k + i, k + i + 1, 2 * k) for i in range(cotes)]
        return Maille(v, n, q, masques(len(v)), np.array(tr), np.full(len(tr), mat), np.zeros(len(tr), int))

    def tour(self, profil, zone, segments=24, v=(0.0, 1.0), repete=None, angle=42.0, teinte=None, arc=(0.0, 360.0)) -> Maille:
        """Pièce tournée autour de Z. `profil` : points (rayon, z) dans l'ordre ; `v` : part de la bande qu'ils couvrent, ou "miroir"."""
        q = np.asarray(profil, float)
        pl, z, mat = self.zone(zone)
        q = q[np.concatenate([[True], np.linalg.norm(np.diff(q, axis=0), axis=1) > 1e-7])]
        plis = 1
        if v == "miroir":
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
            plis = max(1, round(s[-1] / (1.1 * z.h)))
            x = [k * s[-1] / plis for k in range(1, plis)]
            x = np.array([c for c in x if np.abs(s - c).min() > 1e-4])
            i = np.argsort(np.concatenate([s, x]), kind="stable")
            q = np.concatenate([q, np.column_stack([np.interp(x, s, q[:, 0]), np.interp(x, s, q[:, 1])])])[i] if len(x) else q
        d = np.diff(q, axis=0)
        lon = np.linalg.norm(d, axis=1)
        nf = np.column_stack([d[:, 1], -d[:, 0]]) / lon[:, None]
        s = np.concatenate([[0], np.cumsum(lon)])
        pts, nor, ss, cou = [], [], [], []
        for i in range(len(q)):
            if i == 0 or i == len(q) - 1:
                f = nf[0] if i == 0 else nf[-1]
                pts.append(q[i]); nor.append(f); ss.append(s[i]); cou.append(False)
            elif nf[i - 1] @ nf[i] < math.cos(math.radians(angle)):
                pts += [q[i], q[i]]; nor += [nf[i - 1], nf[i]]; ss += [s[i], s[i]]; cou += [True, False]
            else:
                pts.append(q[i]); nor.append(unit(nf[i - 1] * lon[i - 1] ** 0.5 + nf[i] * lon[i] ** 0.5)); ss.append(s[i]); cou.append(False)
        pts, nor, ss = np.array(pts), np.array(nor), np.array(ss)
        a = np.radians(np.linspace(arc[0], arc[1], segments + 1))
        rm = max(float(np.average(np.abs(q[:-1, 0] + q[1:, 0]) / 2, weights=lon)), 1e-3)
        part = abs(arc[1] - arc[0]) / 360
        if repete is None:       # autant de répétitions qu'il en faut pour garder la finesse
            f = plis * z.h / s[-1] if v == "miroir" else (abs(v[1] - v[0]) * z.h) / s[-1]
            tours = 2 * math.pi * rm * part * f / z.l
            repete = tours if z.file else max(1, round(tours))
        if z.file:
            uu = self.u(0, z.l) + a / (a[-1] - a[0]) * repete * z.l
        else:
            from .planche import MARGE
            uu = (np.arange(segments + 1) / segments * repete)
        k = len(pts)
        P = np.stack([pts[None, :, 0] * np.cos(a)[:, None], pts[None, :, 0] * np.sin(a)[:, None], np.broadcast_to(pts[:, 1], (len(a), k))], -1)
        N = np.stack([nor[None, :, 0] * np.cos(a)[:, None], nor[None, :, 0] * np.sin(a)[:, None], np.broadcast_to(nor[:, 1], (len(a), k))], -1)
        if v == "miroir":
            w = ss / s[-1] * plis
            vv = np.abs((w + 1) % 2 - 1) * z.h
        else:
            vv = (v[0] + (v[1] - v[0]) * ss / s[-1]) * z.h
        if z.file:
            uv = pl.uv(z.nom, np.broadcast_to(uu[:, None], P.shape[:2]), np.broadcast_to(vv[None], P.shape[:2]))
            blocs = [(P, N, uv)]
        else:                    # une pièce qui se referme : on recoupe à chaque tour de texture
            blocs, seg = [], segments // int(repete)
            for b in range(int(repete)):
                i = slice(b * seg, (b + 1) * seg + 1)
                x = np.linspace(-MARGE, z.l + MARGE, seg + 1)
                blocs.append((P[i], N[i], pl.uv(z.nom, np.broadcast_to(x[:, None], (seg + 1, k)), np.broadcast_to(vv[None], (seg + 1, k)))))
        r = []
        garde = ~np.array(cou)[:-1]
        for P_, N_, uv_ in blocs:
            n = len(P_)
            t = grille(n, k)
            col = np.tile(np.repeat(np.arange(k - 1), 2), n - 1)
            t = t[garde[col]]
            r.append(Maille(P_.reshape(-1, 3), N_.reshape(-1, 3), uv_.reshape(-1, 2), masques(n * k, self.u() if teinte is None else teinte), t, np.full(len(t), mat), np.zeros(len(t), int)))
        return nettoie(joint(r, False))

    def disque(self, r, zone, segments=20, bombe=0.0, bord=0.0, teinte=None, forme=None, rangs=None) -> Maille:
        """Disque face à +Z, avec ses UV à plat. `bombe` : flèche du dôme ; `forme(angle)` : contour en part du rayon."""
        pl, z, mat = self.zone(zone)
        a = np.linspace(0, 2 * math.pi, segments, endpoint=False)
        f = np.ones(segments) if forme is None else np.asarray(forme(a))
        rangs = rangs or ([0.0, 0.4, 0.72, 0.93, 1.0] if bombe else [0.0, 1.0])
        v, n, uv = [np.zeros((1, 3)) + [0, 0, bombe]], [np.array([[0, 0, 1.0]])], [np.array([[0.5, 0.5]])]
        for q in rangs[1:]:
            h = bombe * math.sqrt(max(0.0, 1 - q * q)) if q < 1 else -bord
            e = np.stack([np.cos(a) * f, np.sin(a) * f], 1)
            v.append(np.column_stack([q * r * e, np.full(segments, h)]))
            penche = bombe * q / max(math.sqrt(max(1e-3, 1 - q * q)), 0.25) / r if bombe else 0.0
            n.append(unit(np.column_stack([penche * e, np.ones(segments)])))
            uv.append(0.5 + 0.5 * q * e * [1, -1])
        v, n, uv = np.concatenate(v), np.concatenate(n), np.concatenate(uv)
        t = [(0, 1 + k, 1 + (k + 1) % segments) for k in range(segments)]
        for q in range(len(rangs) - 2):
            i0, i1 = 1 + q * segments, 1 + (q + 1) * segments
            for k in range(segments):
                l = (k + 1) % segments
                t += [(i0 + k, i1 + k, i1 + l), (i0 + k, i1 + l, i0 + l)]
        return nettoie(Maille(v, n, pl.uv(z.nom, uv[:, 0] * z.l, uv[:, 1] * z.h), masques(len(v), self.u() if teinte is None else teinte), np.array(t), np.full(len(t), mat), np.zeros(len(t), int)))

    def clou(self, o, normale, r=0.011, sorte="f", haut=None, segments=6) -> Maille:
        """Tête de clou forgée, posée sur une surface."""
        n = unit(normale)
        d = unit(np.cross(n, [0.3, 0.2, 0.9] if abs(n[2]) < 0.9 else [1.0, 0.1, 0]))
        m = self.disque(r * self.u(0.88, 1.12), f"Metal:tete_{sorte}{1 + int(self.r.integers(2))}", segments, bombe=r * (0.42 if haut is None else haut), bord=0.35 * r, rangs=[0.0, 0.66, 1.0])
        return m.rz(self.u(0, 360)).pose(np.column_stack([d, np.cross(n, d), n, np.asarray(o, float)]))

    def cerclage(self, rayon, z, h, zone, ep=0.004, segments=24, ouvert=9.0, angle=0.0, rivets=1, sorte="c", conique=0.0) -> Maille:
        """Cercle de métal rivé qui ne se referme pas tout à fait : ses deux bouts se chevauchent, décalés."""
        def ruban(a0, a1, r, dz, seg):
            c = min(0.0016, 0.3 * ep)
            rr = lambda zz: r - conique * zz
            pr = [(rr(-h / 2) - ep, -h / 2), (rr(-h / 2) - c, -h / 2), (rr(-h / 2), -h / 2 + c), (rr(h / 2), h / 2 - c), (rr(h / 2) - c, h / 2), (rr(h / 2) - ep, h / 2)]
            return self.tour(pr, zone, seg, arc=(a0, a1)).deplace(z=z + dz)
        r = [ruban(angle, angle + 360 - ouvert * 0.2, rayon + ep, 0, segments)]
        if ouvert:
            r.append(ruban(angle - ouvert, angle + 0.8 * ouvert, rayon + 1.9 * ep, 0.10 * h * self.u(-1, 1), 3))
            for k in range(rivets):
                a = math.radians(angle + ouvert * (0.35 - 0.8 * k / max(rivets - 1, 1) if rivets > 1 else 0.0))
                o = np.array([math.cos(a), math.sin(a), 0])
                r.append(self.clou(o * (rayon + 1.9 * ep) + [0, 0, z], o, min(0.2 * h, 0.009), sorte))
        return joint(r)

    def nappe(self, P, zones, u, v=None, teinte=None, vent=None, boucle=False, normales=None) -> Maille:
        """Étoffe posée sur une grille de points (longueur, largeur, 3).

        `zones` : une matière par lé, dans la largeur ; `u` : abscisse en mètres des lignes ; `v` : bornes des lés en colonnes ;
        `boucle` : la dernière ligne rejoint la première ; `normales` : celles d'une grille plus fine, si on les a.
        """
        P = np.asarray(P, float)
        nl, nc = P.shape[:2]
        du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
        N = unit(np.cross(du, dv))
        if boucle:                      # la couture se referme sans arête
            N[0] = N[-1] = unit(N[0] + N[-1])
        if normales is not None:
            N = np.asarray(normales, float)
        bornes = np.linspace(0, nc - 1, len(zones) + 1).round().astype(int) if v is None else v
        r, depart = [], self.u()
        for k, zone in enumerate(zones):
            pl, z, mat = self.zone(zone)
            i0, i1 = bornes[k], bornes[k + 1]
            n = i1 - i0 + 1
            larg = float(np.linalg.norm(np.diff(P[:, i0:i1 + 1], axis=1), axis=2).sum(1).mean())
            f = z.h / larg if z.file else 1.0
            if boucle and z.file:       # l'étoffe fait le tour : la texture doit retomber sur elle-même
                t = abs(u[-1] - u[0]) * f / z.l
                f *= max(1, round(t)) / t
            uu = (depart * z.l if z.file else 0.0) + np.asarray(u) * f
            uv = pl.uv(z.nom, np.broadcast_to(uu[:, None], (nl, n)), np.broadcast_to((np.linspace(0, 1, n) * z.h)[None], (nl, n)))
            c = masques(nl * n, self.u() if teinte is None else teinte)
            if vent is not None:
                c[:, VENT] = np.asarray(vent)[:, i0:i1 + 1].ravel()
            r.append(nettoie(Maille(P[:, i0:i1 + 1].reshape(-1, 3), N[:, i0:i1 + 1].reshape(-1, 3), uv.reshape(-1, 2), c, grille(nl, n), np.full(2 * (nl - 1) * (n - 1), mat), np.zeros(2 * (nl - 1) * (n - 1), int))))
        return joint(r, False)

    def bloc(self, lx, ly, lz, arete=0.012, matiere=None, bossue=1.0, pas=0.14, teinte=None, dessous=False, eclats=None, dessus="Terre:bloc1", cotes="Terre:bloc2") -> Maille:
        """Pierre taillée posée au sol, le dessus dressé au ciseau, les côtés fendus. La texture garde sa vraie taille.

        Chaque face va jusqu'au milieu de ses arêtes arrondies : les six se rejoignent sans trou. `eclats` : nombre
        d'angles cassés net ; `matiere` : une seule matière pour toutes les faces.
        """
        from .matieres import FERMES
        R = self.r
        h = np.array([lx, ly, lz]) / 2
        c = min(arete, 0.4 * h.min())
        grand = h.min() > 0.03
        coups = []                                                       # arêtes du dessus mordues, avec leurs propres sommets
        if grand and pas < 0.9:
            for _ in range(int(R.integers(2, 5))):
                ax = int(R.integers(2))
                coups.append((ax, R.uniform(-0.8, 0.8) * h[ax], R.choice([-1, 1]), R.uniform(0.018, 0.045), R.uniform(0.5, 1.0) * min(0.013, 0.16 * h[2])))
        rangs = []
        for ax, q in enumerate(h):
            x = [-q, -q + c, q - c, q, *np.linspace(-q + c, q - c, max(1, round(2 * q / pas)) + 1)]
            for a_, x0, _, w, _ in coups:
                if a_ == ax:
                    x += [e for e in (x0 - w, x0 - 0.25 * w, x0 + 0.45 * w, x0 + 1.2 * w) if abs(e) < q - 1.5 * c]
            x = np.unique(np.round(x, 5))
            rangs.append(x[np.concatenate([[True], np.diff(x) > 0.3 * c])])
            rangs[-1][-1] = q
        r = []
        for ax in range(3):
            for s in (-1, 1):
                if ax == 2 and s < 0 and not dessous:
                    continue
                i, j = [(1, 2), (0, 2), (0, 1)][ax]
                a, b = h[i], h[j]
                nom = matiere or (dessus if ax == 2 and s > 0 else cotes)
                pl, z, mat = self.zone(nom)
                libre = z.nom in FERMES                              # la bande se referme aussi dans la largeur : on y glisse où l'on veut
                v0 = self.u(0, z.h)
                if libre and 2 * b < z.h:
                    v0 = self.u(0, z.h - 2 * b)                          # assez petite pour éviter la couture
                rj = rangs[j]
                coupes = [k * z.h - b - v0 for k in range(-1, int((2 * b + v0) / z.h) + 2)] if libre else []
                coupes = [q for q in coupes if -b + 1e-4 < q < b - 1e-4]
                bornes = [-b, *coupes, b]
                u0, sens = self.u(0, z.l), R.choice([-1, 1])
                for y0, y1 in zip(bornes[:-1], bornes[1:]):
                    y = np.concatenate([[y0], rj[(rj > y0 + 1e-3) & (rj < y1 - 1e-3)], [y1]])
                    X, Y = np.meshgrid(rangs[i], y, indexing="ij")
                    bx, by = np.abs(X) > a - c / 2, np.abs(Y) > b - c / 2
                    k = np.where(bx & by, 0.42, np.where(bx | by, 0.29, 0.0)) * c      # milieu de l'arrondi, ou du coin
                    P = np.zeros((*X.shape, 3))
                    P[..., i], P[..., j], P[..., ax] = X - np.sign(X) * bx * k, Y - np.sign(Y) * by * k, s * (h[ax] - k)
                    N = np.zeros_like(P)
                    N[..., ax] = s
                    N[..., i] += np.sign(X) * bx
                    N[..., j] += np.sign(Y) * by
                    if libre:
                        w = Y + b + v0
                        w = w - z.h * np.floor((0.5 * (y0 + y1) + b + v0) / z.h)
                        uv = pl.uv(z.nom, u0 + sens * (X + a), z.h - w if sens > 0 else w)
                    else:
                        f = z.h / (2 * b)
                        uv = pl.uv(z.nom, u0 + (X + a) * min(f, 1.7), (0.5 - 0.5 * Y / b) * z.h)
                    t = grille(*X.shape)
                    r.append(Maille(P.reshape(-1, 3), unit(N.reshape(-1, 3)), uv.reshape(-1, 2), masques(X.size), t, np.full(len(t), mat), np.zeros(len(t), int)))
        m = nettoie(joint(r, False))
        ph = R.uniform(0, 6.28, 6)
        def g(q):
            d = np.zeros((len(q), 3))
            for ax, x0, cote, w, prof in coups:                          # le bord recule et s'affaisse, d'un coup d'un côté, en pente de l'autre
                o = 1 - ax
                x = q[:, ax] - x0
                f = np.where(x < 0, np.clip(1 + x / w, 0, 1), np.clip(1 - x / (1.2 * w), 0, 1)) ** 0.8
                e = np.clip(1 - (h[o] - q[:, o] * cote) / (2.2 * prof + c), 0, 1) * np.clip(1 - (h[2] - q[:, 2]) / (2.6 * prof + c), 0, 1)
                d[:, o] -= cote * prof * f * e
                d[:, 2] -= 0.75 * prof * f * e
            w = 0.006 * bossue * (np.sin(9 * q[:, 0] + ph[0]) + np.sin(11 * q[:, 1] + ph[1]) + np.sin(8 * q[:, 2] + ph[2])) / 3
            return q * (1 + w[:, None] / np.maximum(np.linalg.norm(q, axis=1), 0.03)[:, None]) + d
        m = m.deforme(g)
        n = (int(R.integers(1, 3)) if grand else 0) if eclats is None else eclats
        for k in R.permutation(4)[:n]:                                    # angles cassés net : un plan de travers, une cassure fraîche
            s = np.array([1 if k & 1 else -1, 1 if k & 2 else -1, 1.0])
            t = R.uniform(0.030, 0.085, 3) * min(1.0, h.min() / 0.09)
            coin = m.v[np.argmax(m.v @ s)]
            m = self.tranche(m, coin - [s[0] * t[0], 0, 0], unit(s / t), matiere or cotes)
        return m.deplace(z=lz / 2).teinte(self.u() if teinte is None else teinte)

    def tranche(self, m, o, n, zone, creuse=0.10) -> Maille:
        """Enlève ce qui dépasse d'un plan et referme par une cassure à peine creuse : l'éclat franc d'une pierre."""
        o, n = np.asarray(o, float), unit(np.asarray(n, float))
        d = (m.v - o) @ n
        dehors = d > 1e-7
        nb = dehors[m.t].sum(1)
        if not nb.any():
            return m
        garde = m.t[nb == 0]
        V, N, U, C, T, M, Pi = [m.v], [m.n], [m.uv], [m.c], [garde], [m.m[nb == 0]], [m.p[nb == 0]]
        k, bords, connus = len(m.v), [], {}
        def pt(a, b):
            nonlocal k
            q = (min(a, b), max(a, b))
            if q not in connus:
                a_, b_ = q
                f = d[a_] / (d[a_] - d[b_])
                x = lambda c: (c[a_] + (c[b_] - c[a_]) * f)[None]
                V.append(x(m.v)); N.append(unit(x(m.n))); U.append(x(m.uv)); C.append(x(m.c))
                connus[q] = k
                k += 1
            return connus[q]
        for i in np.where((nb > 0) & (nb < 3))[0]:
            tri = m.t[i]
            pol, bord = [], []
            for a, b in zip(tri, np.roll(tri, -1)):
                if not dehors[a]:
                    pol.append(a)
                if dehors[a] != dehors[b]:
                    q = pt(a, b)
                    pol.append(q)
                    bord.append((q, bool(dehors[b])))
            T.append(np.array([(pol[0], pol[j], pol[j + 1]) for j in range(1, len(pol) - 1)]))
            M.append(np.full(len(pol) - 2, m.m[i])); Pi.append(np.full(len(pol) - 2, m.p[i]))
            s = next(q for q, sort in bord if sort)
            e = next(q for q, sort in bord if not sort)
            bords.append((s, e))
        v, S = np.concatenate(V), np.array(bords)
        de, a_ = v[S[:, 1]], v[S[:, 0]]                                     # la coupe tourne dans l'autre sens que le morceau qui reste
        reste = np.linalg.norm(a_ - de, axis=1) > 1e-7
        pl, z, mat = self.zone(zone)
        e1 = unit(np.cross(n, [0.2, 0.1, 1.0] if abs(n[2]) < 0.9 else [1.0, 0.2, 0]))
        e2 = np.cross(n, e1)
        while reste.any():                                                 # de proche en proche : deux faces voisines n'ont pas toujours leurs points au même endroit
            i = int(np.argmax(reste))
            x, depart = [de[i]], de[i]
            while True:
                reste[i] = False
                w = np.where(reste, np.linalg.norm(de - a_[i], axis=1), np.inf)
                j = int(np.argmin(w))
                fin = np.linalg.norm(depart - a_[i]) <= min(w[j], 0.006) or w[j] > 0.006
                if (np.linalg.norm(depart - a_[i]) if fin else w[j]) > 4e-5:
                    x.append(a_[i])
                if fin:
                    break
                i = j
                x.append(de[i])
            if len(x) < 3:
                continue
            x = np.array(x)
            c = x.mean(0)
            ray = float(np.linalg.norm(x - c, axis=1).mean())
            anneau, coeur = c + 0.55 * (x - c) - creuse * 0.8 * ray * n, c - creuse * ray * n + 0.12 * ray * e1
            w = np.concatenate([x, anneau, coeur[None]])
            L = len(x)
            nn = np.concatenate([unit(n + 0.30 * unit(c - x)), unit(n + 0.12 * unit(c - x)), n[None]])
            uv = pl.uv(z.nom, self.u(0.05, z.l - 0.05) + (w - c) @ e1, 0.5 * z.h + (w - c) @ e2)
            j = np.arange(L)
            j1 = (j + 1) % L
            t = np.concatenate([np.stack([j, j1, L + j1], 1), np.stack([j, L + j1, L + j], 1), np.stack([L + j, L + j1, np.full(L, 2 * L)], 1)])
            t = t if np.cross(x[1] - x[0], c - x[0]) @ n > 0 else t[:, ::-1]
            V.append(w); N.append(nn); U.append(uv); C.append(masques(len(w), float(m.c[:, TEINTE].mean())))
            T.append(t + k); M.append(np.full(len(t), mat)); Pi.append(np.full(len(t), m.p[0]))
            k += len(w)
        return nettoie(Maille(np.concatenate(V), np.concatenate(N), np.concatenate(U), np.concatenate(C), np.concatenate(T).astype(m.t.dtype), np.concatenate(M), np.concatenate(Pi)))
