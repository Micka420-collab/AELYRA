# SPDX-License-Identifier: GPL-3.0-or-later
"""Pièces d'un personnage : chaque pièce sait produire une version dense, une version légère et son détail au pixel.

Zones d'une pièce : 0 = face visible, 1 = chant et lèvre intérieure, 2 = revers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .bruits import cretes, fbm, lisse
from .maillage import Contour, Maillage, Surface, croix2, fusionne, reechantillonne, simplifie, unitaire


@dataclass
class Leger:
    """Version légère : un sommet par (position, normale, UV). `ilot` numérote les îlots d'UV."""
    v: np.ndarray
    n: np.ndarray
    t: np.ndarray
    param: np.ndarray   # (u, v) de la surface, ou (abscisse, travers) pour un chant
    plan: np.ndarray    # position dans l'îlot d'UV, en centimètres
    zone: np.ndarray
    ilot: np.ndarray

    def decale(self, dv, di):
        return Leger(self.v, self.n, self.t + dv, self.param, self.plan, self.zone, self.ilot + di)


def assemble(morceaux: list[Leger]) -> Leger:
    r, dv, di = [], 0, 0
    for m in morceaux:
        r.append(m.decale(dv, di))
        dv += len(m.v)
        di += int(m.ilot.max()) + 1
    return Leger(*[np.concatenate([getattr(m, k) for m in r]) for k in ("v", "n", "t", "param", "plan", "zone", "ilot")])


class Piece:
    def __init__(self, nom, matiere, jeu="armure", densite=1.0, poids=None):
        self.nom, self.matiere, self.jeu, self.densite, self.poids = nom, matiere, jeu, densite, poids

    def rivets(self):
        """Têtes de rivets, en 3D : les coulures de rouille partent de là."""
        return None


class Miroir(Piece):
    """Copie d'une pièce par symétrie : elle partage les mêmes pixels, donc aucune texture en plus."""

    def __init__(self, nom, source: Piece, point, normale):
        super().__init__(nom, source.matiere, source.jeu, source.densite)
        self.source, self.point, self.normale = source, np.asarray(point, float), unitaire(np.asarray(normale, float))

    def _reflet(self, v, o):
        return v - 2 * ((v - o) @ self.normale)[:, None] * self.normale

    def dense(self, pas=0.15) -> Maillage:
        m = self.source.dense(pas)
        return Maillage(self._reflet(m.v, self.point), m.t[:, ::-1], m.att)

    def applique(self, l: Leger) -> Leger:
        return Leger(self._reflet(l.v, self.point), self._reflet(l.n, np.zeros(3)), l.t[:, ::-1], l.param, l.plan, l.zone, l.ilot)

    def leger(self, qualite=1.0) -> Leger:
        return self.applique(self.source.leger(qualite))


class Plaque(Piece):
    """Tôle, cuir ou étoffe découpée dans une surface paramétrée selon un contour libre."""

    def __init__(self, nom, surface: Surface, contour: Contour, matiere, relief=None, epaisseur=0.35, arrondi=0.14,
                 pas_bord=2.2, pas_int=3.2, tol_bord=0.10, revers="levre", levre=1.4, macro=None, **kw):
        super().__init__(nom, matiere, **kw)
        self.surface, self.contour, self.relief = surface, contour, relief
        self.epaisseur, self.arrondi, self.revers, self.levre = epaisseur, arrondi, revers, levre
        self.pas_bord, self.pas_int, self.tol_bord = pas_bord, pas_int, tol_bord
        self.macro = macro  # relief ample (u, v, d) repris aussi par la version légère

    # ---- relief ----------------------------------------------------------------------------
    def _hauteur(self, u, v):
        d, _, s = self.contour.distance(u, v)
        h = np.zeros(len(d))
        if self.macro is not None:
            h = h + self.macro(u, v, d)
        masques = {}
        if self.relief is not None:
            p = self.surface.P(u, v)
            hr, masques = self.relief(u, v, d, s, p)
            h = h + hr
        r = self.arrondi
        x = np.clip(d, 0, r)
        h = h - (r - np.sqrt(np.maximum(r * r - (r - x) ** 2, 0)))
        return h, d, s, masques

    def rivets(self):
        c = getattr(self.relief, "centres", None)
        return None if c is None or len(c) == 0 else self.surface.P(c[:, 0], c[:, 1])

    def releve(self, l: Leger, tri, bar):
        """Pour chaque pixel : position vraie, normale lisse, masques, et normales déjà définitives (chants)."""
        t = l.t[tri]
        zone = l.zone[t[:, 0]]
        par = (l.param[t] * bar[..., None]).sum(1)
        P, N = np.zeros((len(t), 3)), np.zeros((len(t), 3))
        masques: dict[str, np.ndarray] = {}

        def verse(m, i):
            for k, x in m.items():
                masques.setdefault(k, np.zeros(len(t)))[i] = x
        i = np.nonzero(zone == 0)[0]
        if len(i):
            u, v = par[i, 0], par[i, 1]
            p, _, _, n = self.surface.repere(u, v)
            h, d, s, m = self._hauteur(u, v)
            P[i], N[i] = p + n * (self.epaisseur / 2 + h)[:, None], n
            verse({**m, "d": np.maximum(d, 0), "s": s}, i)
        i = np.nonzero(zone == 2)[0]
        if len(i):
            u, v = par[i, 0], par[i, 1]
            p, _, _, n = self.surface.repere(u, v)
            d, _, s = self.contour.distance(u, v)
            bosse = 0.05 * fbm(p, 1.4, 3, 17)
            P[i], N[i] = p - n * (self.epaisseur / 2 + bosse)[:, None], -n
            verse({"d": np.maximum(d, 0), "s": s}, i)
        i = np.nonzero(zone == 1)[0]
        if len(i):
            P[i] = (l.v[t[i]] * bar[i, :, None]).sum(1)
            n = unitaire((l.n[t[i]] * bar[i, :, None]).sum(1))
            # direction de la face visible : à l'opposé du sens de l'épaisseur
            face = -unitaire(derivee(l.v, l.param[:, 1], l.param[:, 0], l.t)[tri[i]])
            w, e = par[i, 1], self.epaisseur
            r = max(1e-3, min(self.arrondi, e * 0.45))
            ext = (w <= e * 1.001)
            haut, bas = lisse(w, r, 0.0) * ext, lisse(w, e - r, e) * ext
            ondule = 0.22 * cretes(P[i], 0.5, 3, 23)
            tangent = unitaire(np.cross(n, face))
            N[i] = unitaire(n + haut[:, None] * face - 0.8 * bas[:, None] * face + (ondule * ext)[:, None] * tangent)
            verse({"d": np.zeros(len(i)), "s": par[i, 0], "travers": w}, i)
        return P, N, masques, zone == 1

    # ---- version dense -----------------------------------------------------------------------
    def dense(self, pas=0.15) -> Maillage:
        (u0, v0), (u1, v1) = self.contour.boite
        nu, nv = max(3, int((u1 - u0) / pas) + 2), max(3, int((v1 - v0) / pas) + 2)
        uu, vv = np.meshgrid(np.linspace(u0, u1, nu), np.linspace(v0, v1, nv), indexing="ij")
        u, v = uu.ravel(), vv.ravel()
        d, proche, _ = self.contour.distance(u, v)
        i = np.arange(nu * nv).reshape(nu, nv)
        q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        dedans = d > 1e-6
        q = q[dedans[q].any(1)]
        dehors = ~dedans
        u = np.where(dehors, proche[:, 0], u)
        v = np.where(dehors, proche[:, 1], v)
        util = np.unique(q)
        rang = np.full(nu * nv, -1)
        rang[util] = np.arange(len(util))
        q, u, v = rang[q], u[util], v[util]
        h, d, s, m = self._hauteur(u, v)
        p, _, _, n = self.surface.repere(u, v)
        dessus = p + n * (self.epaisseur / 2 + h)[:, None]
        dessous = p - n * (self.epaisseur / 2)
        sens = [0, 1, 2, 3] if self.surface.signe > 0 else [0, 3, 2, 1]
        q = q[:, sens]
        k = len(u)
        t = [q[:, [0, 1, 2]], q[:, [0, 2, 3]], k + q[:, [0, 2, 1]], k + q[:, [0, 3, 2]]]
        ar = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
        cle = np.sort(ar, 1) @ np.array([k, 1])
        _, inv, nb = np.unique(cle, return_inverse=True, return_counts=True)
        bord = ar[nb[inv] == 1]
        a, b = bord[:, 0], bord[:, 1]
        t += [np.column_stack([b, a, k + a]), np.column_stack([b, k + a, k + b])]
        zone = np.concatenate([np.zeros(k), np.full(k, 2)])
        att = {"uv": np.tile(np.column_stack([u, v]), (2, 1)), "zone": zone}
        for nom, x in m.items():
            att[nom] = np.concatenate([x, np.zeros(k)])
        att["d"], att["h"] = np.concatenate([d, d]), np.concatenate([h, np.zeros(k)])
        return Maillage(np.concatenate([dessus, dessous]), np.concatenate(t), att).nettoie()

    # ---- version légère ------------------------------------------------------------------------
    def leger(self, qualite=1.0) -> Leger:
        """`qualite` 1 = niveau de détail 0. Plus petit = moins de triangles."""
        import bpy  # noqa: F401  (le module mathutils arrive avec lui)
        from mathutils import Vector
        from mathutils.geometry import delaunay_2d_cdt
        tol, pb, pi = self.tol_bord / qualite, self.pas_bord / qualite, self.pas_int / qualite
        boucles = []
        for b in self.contour.boucles:
            c = simplifie(reechantillonne(b, 0.12), tol)
            boucles.append(_coupe_longs(c, pb * 2.0))
        pts, aretes = [], []
        for c in boucles:
            k = len(pts)
            pts += list(c)
            aretes += [(k + i, k + (i + 1) % len(c)) for i in range(len(c))]
        (u0, v0), (u1, v1) = self.contour.boite
        nu, nv = max(1, round((u1 - u0) / pi)), max(1, round((v1 - v0) / pi))
        gu, gv = np.meshgrid(u0 + (np.arange(nu) + 0.5) * (u1 - u0) / nu, v0 + (np.arange(nv) + 0.5) * (v1 - v0) / nv, indexing="ij")
        g = np.column_stack([gu.ravel(), gv.ravel()])
        d, _, _ = self.contour.distance(g[:, 0], g[:, 1])
        g = g[d > 0.42 * pi]
        pts += list(g)
        co, _, faces, _, _, _ = delaunay_2d_cdt([Vector(map(float, p)) for p in pts], aretes, [], 0, 1e-5)
        co = np.array([tuple(c) for c in co])
        t = np.array(faces, dtype=np.int64)
        cen = co[t].mean(1)
        dc, _, _ = self.contour.distance(cen[:, 0], cen[:, 1])
        t = t[dc > 1e-4]
        aire = croix2(co[t[:, 1]] - co[t[:, 0]], co[t[:, 2]] - co[t[:, 0]])
        t = np.where(aire[:, None] > 0, t, t[:, ::-1])
        t = t[np.abs(aire) > 1e-4]
        if self.surface.signe < 0:
            t = t[:, ::-1]
        morceaux = [self._face(co, t, 0)]
        for c in boucles if self.revers != "aucun" else ():
            morceaux.append(self._chant(c))
        if self.revers == "plein":
            morceaux.append(self._face(co, t[:, ::-1], 2))
        return assemble(morceaux)

    def _face(self, uv, t, zone) -> Leger:
        util = np.unique(t)
        rang = np.full(len(uv), -1)
        rang[util] = np.arange(len(util))
        uv, t = uv[util], rang[t]
        p, _, _, n = self.surface.repere(uv[:, 0], uv[:, 1])
        if zone == 0:
            d, _, _ = self.contour.distance(uv[:, 0], uv[:, 1])
            h = self.macro(uv[:, 0], uv[:, 1], d) if self.macro is not None else 0.0
            p = p + n * np.broadcast_to(self.epaisseur / 2 + h, len(p))[:, None]
            plan = uv * [1, 1]
            if self.macro is not None:
                n = Maillage(p, t).normales()
        else:
            p, n = p - n * self.epaisseur / 2, -n
            plan = uv * [-1, 1]
        if self.surface.signe < 0:
            plan = plan * [-1, 1]
        k = len(uv)
        return Leger(p, n, t, uv, plan, np.full(k, zone), np.zeros(k, int))

    def _chant(self, c) -> Leger:
        """Ruban qui ferme l'épaisseur puis rentre sous la plaque sur `levre` centimètres."""
        c = np.concatenate([c, c[:1]])
        k = len(c)
        l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        tg = unitaire(np.roll(c[:-1], -1, axis=0) - np.roll(c[:-1], 1, axis=0))
        tg = np.concatenate([tg, tg[:1]])
        interieur = np.column_stack([-tg[:, 1], tg[:, 0]])  # contour extérieur dans le sens direct, trous à l'inverse
        p, su, sv, n = self.surface.repere(c[:, 0], c[:, 1])
        dehors = -unitaire(interieur[:, :1] * unitaire(su) + interieur[:, 1:] * unitaire(sv))
        dn = self.macro(c[:, 0], c[:, 1], np.zeros(k)) if self.macro is not None else np.zeros(k)
        haut = p + n * (self.epaisseur / 2 + dn)[:, None]
        bas = p - n * self.epaisseur / 2
        rangs, normales, travers = [haut, bas], [dehors, dehors], [0.0, self.epaisseur]
        if self.revers == "levre" and self.levre > 0:
            ci = c + interieur * self.levre
            pi_, _, _, ni = self.surface.repere(ci[:, 0], ci[:, 1])
            rangs += [bas, pi_ - ni * self.epaisseur / 2]
            normales += [-n, -ni]
            travers += [self.epaisseur, self.epaisseur + self.levre]
        v, nn, par, t = [], [], [], []
        for r in range(0, len(rangs), 2):
            b = sum(len(x) for x in v)
            v += [rangs[r], rangs[r + 1]]
            nn += [normales[r], normales[r + 1]]
            par += [np.column_stack([l, np.full(k, travers[r])]), np.column_stack([l, np.full(k, travers[r + 1])])]
            i = np.arange(k - 1)
            q = np.column_stack([b + i, b + k + i, b + k + i + 1, b + i + 1])
            t += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
        v, nn, par, t = map(np.concatenate, (v, nn, par, t))
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        faux = (fn * nn[t].sum(1)).sum(1) < 0
        t[faux] = t[faux][:, ::-1]
        # l'îlot suit le ruban ; on le retourne si besoin pour garder une orientation d'UV constante
        plan = par.copy()
        a = croix2(plan[t[:, 1]] - plan[t[:, 0]], plan[t[:, 2]] - plan[t[:, 0]]).sum()
        if a < 0:
            plan[:, 1] *= -1
        m = len(v)
        return coupe_ruban(Leger(v, nn, t, par, plan, np.ones(m, int), np.zeros(m, int)))


def derivee(v, a, b, t):
    """dP/da par triangle, pour des coordonnées (a, b) portées par les sommets."""
    e1, e2 = v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]
    a1, a2, b1, b2 = a[t[:, 1]] - a[t[:, 0]], a[t[:, 2]] - a[t[:, 0]], b[t[:, 1]] - b[t[:, 0]], b[t[:, 2]] - b[t[:, 0]]
    det = a1 * b2 - a2 * b1
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    return (e1 * b2[:, None] - e2 * b1[:, None]) / det[:, None]


def coupe_ruban(l: Leger, longueur=26.0) -> Leger:
    """Coupe un long ruban d'UV en tronçons qui se glissent dans les creux de l'image."""
    x = l.plan[:, 0]
    total = np.ptp(x)
    if total <= longueur * 1.3:
        return l
    n = int(round(total / longueur))
    bloc = np.minimum(((x[l.t].min(1) - x.min()) / total * n + 1e-6).astype(int), n - 1)
    cle = l.t.ravel() * n + np.repeat(bloc, 3)
    u, inv = np.unique(cle, return_inverse=True)
    i = u // n
    return Leger(l.v[i], l.n[i], inv.reshape(-1, 3), l.param[i], l.plan[i], l.zone[i], u % n)


def _coupe_longs(c, maxi):
    r = []
    for a, b in zip(c, np.roll(c, -1, axis=0)):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / maxi)))
        r += [a + (b - a) * i / k for i in range(k)]
    return np.array(r)


__all__ = ["Leger", "Miroir", "Piece", "Plaque", "assemble", "fusionne", "lisse"]
