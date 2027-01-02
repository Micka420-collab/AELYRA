"""Assemblages : ce que les artisans d'Oréa savent faire avec du bois, du cuivre, des cordes et des toiles.

La grammaire du lieu est ici, pas dans les objets : un montant est une nervure, un couvercle est une écaille, un
cerclage ne se referme pas, et ce qui casse se recolle à la sève.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from scipy.interpolate import PchipInterpolator, make_interp_spline

from .formes import AO, Atelier, Maille, courbe, grille, joint, masques, nettoie, reperes, unit
from .volume import fond, peau, tige


def tessele(p):
    """Triangles d'un contour simple, sans trou, tourné dans le sens direct (découpe par oreilles)."""
    p = np.asarray(p, float)
    i, r = list(range(len(p))), []
    cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(i) > 3:
        meilleur = None
        for k in range(len(i)):
            a, b, c = i[k - 1], i[k], i[(k + 1) % len(i)]
            s = cr(p[a], p[b], p[c])
            if s <= 1e-14:
                continue
            q = p[[j for j in i if j not in (a, b, c)]]
            d = [np.sign(np.round((y[0] - x[0]) * (q[:, 1] - x[1]) - (y[1] - x[1]) * (q[:, 0] - x[0]), 14)) for x, y in ((p[a], p[b]), (p[b], p[c]), (p[c], p[a]))]
            if ((d[0] >= 0) & (d[1] >= 0) & (d[2] >= 0)).any():
                continue
            forme = s / max(np.linalg.norm(p[a] - p[c]), 1e-9) ** 2      # l'oreille la moins effilée d'abord
            if meilleur is None or forme > meilleur[0]:
                meilleur = (forme, k)
        if meilleur is None:
            raise ValueError("contour croisé ou tourné à l'envers")
        k = meilleur[1]
        r.append((i[k - 1], i[k], i[(k + 1) % len(i)]))
        del i[k]
    return np.array(r + [tuple(i)])


def rond(n, rx=1.0, ry=None, phase=0.0):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False) + phase
    return np.column_stack([rx * np.cos(a), (rx if ry is None else ry) * np.sin(a)])


def galbe(points, pas=0.03):
    """Profil adouci : une courbe qui passe par les points (rayon, hauteur)."""
    p = np.asarray(points, float)
    return [tuple(q) for q in courbe(np.column_stack([p, np.zeros(len(p))]), pas)[:, :2]]


def rect(l, h):
    return np.array([(-l / 2, -h / 2), (l / 2, -h / 2), (l / 2, h / 2), (-l / 2, h / 2)])


def contour_tranche(T, hauteurs, limite):
    """Enveloppe convexe de la tranche de triangles (k, 3, 3) à ces hauteurs ; None s'il n'y a rien à moins de `limite` de l'axe."""
    pts = []
    for z in hauteurs:
        d = T[..., 2] - z
        for i, j in ((0, 1), (1, 2), (2, 0)):
            c = d[:, i] * d[:, j] < 0
            if c.any():
                f = (d[c, i] / (d[c, i] - d[c, j]))[:, None]
                pts.append((T[c, i] + f * (T[c, j] - T[c, i]))[:, :2])
    if not pts:
        return None
    p = np.concatenate(pts)
    p = np.unique(np.round(p[np.hypot(*p.T) < limite], 4), axis=0)
    if len(p) < 3:
        return None
    def moitie(q):
        r = []
        for x in q:
            while len(r) > 1 and (r[-1][0] - r[-2][0]) * (x[1] - r[-2][1]) - (r[-1][1] - r[-2][1]) * (x[0] - r[-2][0]) <= 0:
                r.pop()
            r.append(x)
        return r[:-1]
    return np.array(moitie(p) + moitie(p[::-1]))


def offre(c, jeu, pas=45.0):
    """Section convexe `c` grossie de `jeu` : faces droites, angles ronds. Rend (centre, points du tour)."""
    c = np.asarray(c, float)
    garde = [True]
    while any(garde) and len(c) > 3:                                                                     # les angles presque plats ne comptent pas
        e = unit(np.roll(c, -1, 0) - c)
        v = np.degrees(np.arctan2(np.roll(e, 1, 0)[:, 0] * e[:, 1] - np.roll(e, 1, 0)[:, 1] * e[:, 0], (np.roll(e, 1, 0) * e).sum(1)))
        i = int(np.argmin(v))
        garde = [v[i] < 7.0]
        if garde[0]:
            c = np.delete(c, i, 0)
    e = unit(np.roll(c, -1, 0) - c)
    n = np.column_stack([e[:, 1], -e[:, 0]])
    r = []
    for i in range(len(c)):
        a, b = np.arctan2(*n[i - 1][::-1]), np.arctan2(*n[i][::-1])
        b = a + (b - a) % (2 * math.pi)
        k = max(1, int(math.ceil(math.degrees(b - a) / pas - 0.12)))
        r += [c[i] + jeu * np.array([math.cos(x), math.sin(x)]) for x in (np.linspace(a, b, k + 1) if k > 1 else [(a + b) / 2])]
    return c.mean(0), np.array(r)


def nervure_section(l, e):
    """Section d'un montant : une arête devant, un dos plat, comme une côte."""
    return np.array([(-0.68, 0.80), (-0.78, -0.42), (0.0, -1.0), (0.78, -0.42), (0.68, 0.80)]) * [l / 2, e / 2]


def marque(R, anneau=(-0.0185, 0.0, 0.0185), maree=(-0.0095, 0.0095), pas=0.030):
    """La marque du guet d'Oréa, comme sur le tabard des gardes, en traits à coudre ou à graver.

    Un anneau de rayon R, rompu en haut à droite, le morceau manquant glissé vers le dehors, à demi noyé sous trois
    lignes de marée qui se décalent et portent chacune une coupure. `anneau`, `maree` : écarts des rangs de fil.
    Renvoie des tracés (x, z), centrés sur l'anneau.
    """
    e, r = R / 8.3, []
    def arc(a0, a1, d):
        q = np.radians(np.linspace(a0, a1, max(4, round(math.radians(a1 - a0) * R / pas) + 1)))
        r.append(np.column_stack([(R + d) * np.sin(q), (R + d) * np.cos(q)]))
    for d in anneau:
        arc(-111, 38, d)
        arc(66, 111, d)
    for d in maree:
        arc(45, 61, 0.25 * R + d)
    for y0, x0, x1, ph in ((4.3, -9.6, 6.6, 0.0), (7.2, -5.4, 8.8, 0.9), (10.1, -7.0, 2.4, 1.8)):
        c = x0 + 0.68 * (x1 - x0)
        for u0, u1 in ((x0, c - 0.5), (c + 0.5, x1)):
            x = np.linspace(u0, u1, max(4, round((u1 - u0) * e / pas) + 1))
            r += [np.column_stack([x * e, d - (y0 + 0.45 * np.sin(x * 0.95 + ph)) * e]) for d in maree]
    return r


class Artisan(Atelier):

    # ---------------------------------------------------------------------------------------- bois et pièces droites

    def prisme(self, poly, pts, sorte="brut", ech=None, c=0.006, haut=(0, 1, 0), bouts=(True, True), teinte=None, faces=None) -> Maille:
        """Pièce de section constante ou effilée le long d'un chemin, arêtes arrondies. `sorte` : bois de `FACES`, ou « Planche:zone »."""
        q = np.asarray(poly, float)
        P = np.asarray(pts, float)
        _, H, T, _ = reperes(P, haut=haut)
        D = np.cross(H, T)
        k = len(q)
        e = unit(np.roll(q, -1, 0) - q)
        n = np.column_stack([e[:, 1], -e[:, 0]])
        lon = np.linalg.norm(np.roll(q, -1, 0) - q, axis=1)
        c = min(c, 0.35 * lon.min())
        av, ap = q - c * np.roll(e, 1, 0), q + c * e                                # points de part et d'autre de chaque coin
        coin = 0.5 * (av + ap) + 0.41 * (q - 0.5 * (av + ap))
        nc = unit(n + np.roll(n, 1, 0))
        pans = []
        for i in range(k):
            j = (i + 1) % k
            xy = np.array([coin[i], ap[i], av[j], coin[j]])
            nn = np.array([nc[i], n[i], n[i], nc[j]])
            zone = (faces[i] if faces else sorte)
            if zone is None:
                continue
            if ":" not in zone:
                zone = self.face_bois(lon[i], zone)
            z = self.zone(zone)[1]
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
            f = z.h / s[-1]
            if f > 1.7:                                                             # une face étroite prend une tranche de la bande
                d = self.u(0.0, max(0.0, 1.0 - 1.7 / f))
                v, f = (d + s / s[-1] * 1.7 / f) * z.h, 1.7
            else:
                v = s / s[-1] * z.h
            pans.append((xy, nn, v if self.r.random() < 0.5 else z.h - v, zone, max(f, 0.55)))
        lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = self.u() if teinte is None else teinte
        r = [self.loft(pans, P, D, H, T, lg, ech, teinte=t)]
        ex = np.ones((len(P), 2)) if ech is None else np.broadcast_to(np.asarray(ech, float).reshape(len(P), -1), (len(P), 2))
        anneau = np.concatenate([np.stack([av, coin, ap], 1).reshape(-1, 2)])
        na = np.stack([n[np.arange(k) - 1], nc, n], 1).reshape(-1, 2)
        for i, sg, oui in ((0, -1, bouts[0]), (-1, 1, bouts[1])):
            if oui:
                r.append(self._bout(anneau * ex[i], na, P[i], D[i], H[i], sg * T[i], min(c, 0.02), sorte if faces is None else next(f for f in faces if f), t))
        return joint(r, False)

    def _bout(self, a, na, o, D, H, T, c, sorte, teinte):
        """Ferme une section convexe : un rang d'arête puis le plat."""
        k = len(a)
        r = np.linalg.norm(a, axis=1).min()
        b = a - na * min(c, 0.3 * r)
        lx, ly = np.ptp(a, axis=0)
        if ":" in sorte:
            zone = sorte if not sorte.startswith("Bois:fut") else "Bois:bout_rond1"
        else:
            zone = "Bois:" + ("bout_carre1" if 0.55 < lx / ly < 1.8 else self.choix("bout_plat1", "bout_plat2"))
        pl, z, mat = self.zone(zone)
        monde = lambda q, d: o + q[:, :1] * D + q[:, 1:] * H + d * T
        v = np.concatenate([monde(a, 0), monde(b, c), monde(b, c), monde(np.zeros((1, 2)), c)])
        ne = na[:, :1] * D + na[:, 1:] * H
        n = np.concatenate([ne, unit(ne + 1.2 * T), np.repeat(T[None], k + 1, 0)])
        q = np.concatenate([a, b, b, np.zeros((1, 2))])
        q = (q - a.min(0)) / np.maximum(np.ptp(a, axis=0), 1e-9)
        if ly > lx and not z.file and z.l > 1.5 * z.h:
            q = q[:, ::-1]
        if z.file:
            u0 = self.u(0, z.l)
            uv = pl.uv(z.nom, u0 + q[:, 0] * lx, (0.1 + 0.8 * q[:, 1]) * min(z.h, 1.7 * ly))
        else:
            uv = pl.uv(z.nom, q[:, 0] * z.l, (1 - q[:, 1]) * z.h)
        i = np.arange(k)
        j = (i + 1) % k
        t = np.concatenate([np.column_stack([i, j, k + j]), np.column_stack([i, k + j, k + i]), np.column_stack([2 * k + i, 2 * k + j, np.full(k, 3 * k)])])
        return nettoie(Maille(v, n, uv, masques(len(v), teinte), t, np.full(len(t), mat), np.zeros(len(t), int)))

    def poutre(self, a, b, l, e, sorte="equarri", c=None, haut=None, pas=0.45, teinte=None, effile=1.0, fleche=0.0) -> Maille:
        """Pièce droite de a à b. `l` : largeur ; `e` : épaisseur suivant `haut` ; `fleche` : ventre vers le bas, sous la charge."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        n = max(2, round(L / pas) + 1)
        x = np.linspace(0, 1, n)
        p = a + x[:, None] * (b - a)
        p[:, 2] -= fleche * 4 * x * (1 - x)
        if haut is None:
            haut = (0, 0, 1) if abs((b - a)[2]) < 0.8 * L else (0, 1, 0)
        ech = np.column_stack([1 + (effile - 1) * x] * 2) if effile != 1.0 else None
        return self.prisme(rect(l, e), p, sorte, ech, c if c is not None else min(0.008, 0.12 * min(l, e)), haut, teinte=teinte)

    def nervure(self, h, l0, e0, l1=None, e1=None, chemin=None, sorte="equarri", pas=0.35, teinte=None, c=0.007) -> Maille:
        """Montant effilé, un peu courbe, arête devant. `chemin` : points de passage, pied d'abord."""
        l1, e1 = l0 * 0.68 if l1 is None else l1, e0 * 0.68 if e1 is None else e1
        p = courbe([(0, 0, 0), (0, 0.012 * h, 0.45 * h), (0, 0, h)] if chemin is None else chemin, pas)
        x = np.linspace(0, 1, len(p))
        g = x ** 0.85
        ech = np.column_stack([1 + (l1 / l0 - 1) * g, 1 + (e1 / e0 - 1) * g])
        return self.prisme(nervure_section(l0, e0), p, sorte, ech, c, (0, 1, 0), teinte=teinte)

    @staticmethod
    def coupe(chemin, l0, e0, l1, e1, pas=0.35):
        """Rend la fonction qui donne la section d'une nervure à une hauteur donnée : cerclages, clous et sève s'y posent."""
        p = courbe(chemin, 0.02)
        x = np.linspace(0, 1, len(p))
        fin = int(np.argmax(p[:, 2]))
        z, y, xx, g = p[:fin + 1, 2], p[:fin + 1, 1], p[:fin + 1, 0], (x ** 0.85)[:fin + 1]
        def f(h):
            k = np.interp(h, z, g)
            return nervure_section(l0 * (1 + (l1 / l0 - 1) * k), e0 * (1 + (e1 / e0 - 1) * k)) + [np.interp(h, z, xx), np.interp(h, z, y)]
        return f

    def pieu(self, h, r0, r1=None, cotes=12, zone="Bois:fut1", bombe=0.02, pas=0.4, chemin=None, teinte=None) -> Maille:
        """Tronc écorcé, planté debout. Le dessus porte ses cernes."""
        r1 = 0.9 * r0 if r1 is None else r1
        p = courbe([(0, 0, 0), (0, 0, h)] if chemin is None else chemin, pas)
        x = np.linspace(0, 1, len(p))
        r = r0 + (r1 - r0) * x + 0.012 * r0 * np.sin(5 * x + self.u(0, 6))
        r[-1] *= 0.93
        t = self.u() if teinte is None else teinte
        m = self.tube(p, r, zone, cotes, teinte=t)
        d = unit(p[-1] - p[-2])
        x_ = unit(np.cross([0, 1.0, 0], d))
        tete = self.disque(r[-1], "Bois:bout_rond1" if r[-1] > 0.07 else "Bois:bout_rond2", cotes, bombe=bombe, teinte=t).pose(np.column_stack([x_, np.cross(d, x_), d, p[-1]]))
        return joint([m, tete], False)

    def panneau(self, L, l, e=0.024, sorte="brut", lame=0.14, jeu=0.004, irregulier=0.012, **k) -> Maille:
        """Planches côte à côte, le long de X, dessus vers +Z, centré. Longueurs un peu inégales."""
        n = max(1, round(l / lame))
        w = self.r.uniform(0.8, 1.2, n)
        w = w / w.sum() * (l - jeu * (n - 1))
        y, r = -l / 2, []
        for i, x in enumerate(w):
            r.append(self.planche(L + self.u(-1, 1) * irregulier, x, e * self.u(0.92, 1.06), sorte if isinstance(sorte, str) else sorte[i % len(sorte)], **k)
                     .deplace(self.u(-0.5, 0.5) * irregulier, y + x / 2, self.u(-1, 1) * 0.0015))
            y += x + jeu
        return joint(r)

    def plaque(self, contour, ep, zone, c=0.004, tranche=None, dos=True, teinte=None, sens=0) -> Maille:
        """Planche ou tôle découpée suivant un contour, face vers +Z. `sens` = 1 : fil suivant Y."""
        p = np.asarray(contour, float)
        if 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
            p = p[::-1]
        k = len(p)
        e = unit(np.roll(p, -1, 0) - p)
        ne = np.column_stack([e[:, 1], -e[:, 0]])
        nv = unit(ne + np.roll(ne, 1, 0))
        d = np.maximum((nv * ne).sum(1, keepdims=True), 0.45)
        q = p - nv * c / d
        T = self.u() if teinte is None else teinte
        pl, z, mat = self.zone(zone)
        bas, haut = p.min(0), p.max(0)
        w = haut - bas
        def plan(xy, s):
            a, b = (xy - bas).T if not sens else (xy - bas)[:, ::-1].T
            la, lb = w if not sens else w[::-1]
            if z.file:
                f = min(z.h / lb, 1.6)                    # jamais plus large que la bande : sinon le fil se tasse au bord
                dv = max(0.0, z.h - lb * f)
                return pl.uv(z.nom, u0[s] + a * f, np.clip(z.h - (b * f + v0[s] * dv), 0, z.h))
            return pl.uv(z.nom, a / la * z.l, (1 - b / lb) * z.h)
        u0, v0 = [self.u(0, z.l), self.u(0, z.l)], [self.u(), self.u()]
        t = tessele(q)
        r = [Maille(np.column_stack([q, np.full(k, ep / 2)]), np.tile([0, 0, 1.0], (k, 1)), plan(q, 0), masques(k, T), t, np.full(len(t), mat), np.zeros(len(t), int))]
        if dos:
            r.append(Maille(np.column_stack([q, np.full(k, -ep / 2)]), np.tile([0, 0, -1.0], (k, 1)), plan(q, 1), masques(k, T), t[:, ::-1], np.full(len(t), mat), np.zeros(len(t), int)))
        # tranche : arête, chant, arête ; chaque coin vif garde ses deux normales
        pl2, z2, mat2 = self.zone(tranche or ("Bois:chant2" if zone.startswith("Bois") else zone))
        L = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
        s0 = np.concatenate([[0], np.cumsum(L)])
        vif = (ne * np.roll(ne, 1, 0)).sum(1) < 0.80
        v, n, uv, tr = [], [], [], []
        ub = self.u(0, z2.l)
        fz = min(1.6, z2.h / ep)
        for i in range(k):
            j = (i + 1) % k
            na, nb = (ne[i] if vif[i] else nv[i]), (ne[i] if vif[j] else nv[j])
            b0 = len(v)
            for g, (nn, s) in ((i, (na, s0[i])), (j, (nb, s0[i + 1]))):
                for pt, zz, nz, fv in ((q[g], ep / 2, 1.0, 0.0), (p[g], ep / 2 - c, 0.25, 0.12), (p[g], -ep / 2 + c, -0.25, 0.88), (q[g], -ep / 2, -1.0, 1.0)):
                    v.append([*pt, zz]); n.append([*(nn * (1 if abs(nz) < 0.9 else 0.8)), nz * (1 if abs(nz) > 0.9 else 1.0)])
                    uv.append(pl2.uv(z2.nom, (ub + s * fz) if z2.file else (pt[0] - bas[0]) / w[0] * z2.l, (0.5 + (fv - 0.5) * min(1.0, fz * ep / z2.h)) * z2.h if z2.file else (1 - (pt[1] - bas[1]) / w[1]) * z2.h))
            for h in range(3 if dos else 2):
                tr += [(b0 + h, b0 + h + 1, b0 + 4 + h + 1), (b0 + h, b0 + 4 + h + 1, b0 + 4 + h)]
        r.append(Maille(np.array(v), unit(n), np.array(uv), masques(len(v), T), np.array(tr), np.full(len(tr), mat2), np.zeros(len(tr), int)))
        return nettoie(joint(r, False))

    # ---------------------------------------------------------------------------------------- métal

    def ruban(self, pts, dehors, l, ep, zone, bouts=True, teinte=None) -> Maille:
        """Bande de métal qui suit un chemin. `dehors` : direction de sa face visible (une seule, ou une par point)."""
        p = np.asarray(pts, float)
        t = unit(np.gradient(p, axis=0)) if len(p) > 2 else np.repeat(unit(p[1] - p[0])[None], 2, 0)
        n = np.broadcast_to(np.asarray(dehors, float), p.shape)
        n = unit(n - (n * t).sum(1, keepdims=True) * t)
        b = np.cross(t, n)
        c = min(0.0018, 0.35 * ep)
        prof = np.array([(-l / 2, 0), (-l / 2, ep - c), (-l / 2 + c, ep), (l / 2 - c, ep), (l / 2, ep - c), (l / 2, 0)])
        nn = unit(np.array([(-1, 0), (-1, 0.5), (-0.5, 1), (0.5, 1), (1, 0.5), (1, 0)]))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        z = self.zone(zone)[1]
        lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        T = self.u() if teinte is None else teinte
        f = min(1.7, z.h / s[-1])
        d = 0.5 * (z.h - s[-1] * f)
        r = [self.loft([(prof, nn, d + s * f, zone, f)], p, b, n, t, lg, teinte=T)]
        if bouts:
            for i, sg in ((0, -1), (-1, 1)):
                r.append(self._bout(prof - [0, 0], nn, p[i], b[i], n[i], sg * t[i], 0.0008, zone, T))
        return joint(r, False)

    def ceinture(self, contour, z, h, zone, ep=0.004, saillie=0.001, rivets=(0,), sorte="c", penche=0.0) -> Maille:
        """Cercle de métal autour d'un montant qui n'est pas rond. `contour` : section du montant à cette hauteur."""
        q = np.asarray(contour, float)
        e = unit(np.roll(q, -1, 0) - q)
        ne = np.column_stack([e[:, 1], -e[:, 0]])
        off = saillie
        # deux points par coin, pour que le métal tourne au lieu de casser
        a = np.concatenate([[q[i] + off * ne[i - 1] - min(0.004, 0.2 * np.linalg.norm(q[i] - q[i - 1])) * e[i - 1], q[i] + off * ne[i] + min(0.004, 0.2 * np.linalg.norm(q[(i + 1) % len(q)] - q[i])) * e[i]] for i in range(len(q))])
        n = np.repeat(ne, 2, 0)
        n = np.roll(n, 1, 0)
        a, n = np.concatenate([a, a[:1]]), np.concatenate([n, n[:1]])
        n = unit(n + 0.05 * (np.roll(n, 1, 0) + np.roll(n, -1, 0)))
        c = min(0.0016, 0.35 * ep)
        prof = [(0, -h / 2), (ep - c, -h / 2), (ep, -h / 2 + c), (ep, h / 2 - c), (ep - c, h / 2), (0, h / 2)]
        pn = unit(np.array([(0, -1), (0.5, -1), (1, -0.5), (1, 0.5), (0.5, 1), (0, 1)], float))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.array(prof), axis=0), axis=1))])
        pl, zz, mat = self.zone(zone)
        orne = zone.split(":")[1].startswith("frise")
        f = zz.h / h if orne else min(1.7, zz.h / s[-1])
        lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
        P = np.stack([np.column_stack([a + d * n, np.full(len(a), z + y) + penche * a[:, 1]]) for d, y in prof], 1)
        N = np.stack([np.column_stack([x * n, np.full(len(a), y)]) for x, y in pn], 1)
        v = np.array([0.5 - y / h for _, y in prof]) * zz.h if orne else 0.5 * (zz.h - s[-1] * f) + s * f
        uv = pl.uv(zz.nom, np.broadcast_to((self.u(0, zz.l) + lg * f)[:, None], P.shape[:2]), np.broadcast_to(v[None], P.shape[:2]))
        t = grille(*P.shape[:2])
        r = [nettoie(Maille(P.reshape(-1, 3), unit(N.reshape(-1, 3)), uv.reshape(-1, 2), masques(P.shape[0] * P.shape[1], self.u()), t, np.full(len(t), mat), np.zeros(len(t), int)))]
        for i in rivets:
            j = (i + 1) % len(q)
            m = 0.5 * (q[i] + q[j]) + (off + ep) * ne[i]
            r.append(self.clou([*m, z + penche * m[1]], [*ne[i], 0], min(0.009, 0.22 * h), sorte))
        return joint(r)

    def trois_cercles(self, section, z, h=0.04, ecart=0.16, zone="Metal:feuillard_c1", ep=0.005, sens=1) -> Maille:
        """La marque d'Oréa : deux cercles serrés, un troisième à l'écart. `section(z)` rend le contour à la hauteur z."""
        r = []
        for k, dz in enumerate((0.0, 1.35 * h, 1.35 * h + ecart)):
            zz = z + sens * dz
            r.append(self.ceinture(section(zz), zz, h * (1.0 if k < 2 else 0.72), zone, ep, rivets=(1, 2) if k < 2 else (2,), penche=self.u(-0.03, 0.03)))
        return joint(r)

    def anneau(self, R, r, zone="Metal:jonc_c1", segments=20, cotes=7, ry=None, manque=0.0) -> Maille:
        """Anneau dans le plan XZ, centré. `manque` : part du tour laissée ouverte."""
        if manque:
            a = np.linspace(manque * math.pi, 2 * math.pi - manque * math.pi, segments) + math.pi / 2
            p = np.column_stack([R * np.cos(a), 0 * a, (R if ry is None else ry) * np.sin(a)])
            return self.tube(p, r, zone, cotes, haut=(0, 1, 0), bouts=True)
        a = np.linspace(0, 2 * math.pi, segments, endpoint=False)
        return self.tube(np.column_stack([R * np.cos(a), 0 * a, (R if ry is None else ry) * np.sin(a)]), r, zone, cotes, ferme=True, haut=(0, 1, 0))

    def chaine(self, pts, maillon=0.07, r=0.0065, zone="Metal:jonc_f1", cotes=5, coude=3) -> Maille:
        """Chaîne le long d'un chemin : un maillon sur deux est tourné d'un quart de tour."""
        p = courbe(pts, 0.01)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        pas = maillon - 2.3 * r
        n = max(1, int(s[-1] / pas))
        w = maillon * 0.33
        a = np.concatenate([np.linspace(-90, 90, coude + 1), np.linspace(90, 270, coude + 1)]) * math.pi / 180
        q = np.column_stack([np.where(np.cos(a) >= -1e-9, 1, -1) * (maillon / 2 - w) + w * np.cos(a), w * np.sin(a), 0 * a])
        q[coude + 1:, 0] = -(maillon / 2 - w) + w * np.cos(a[coude + 1:])
        m = self.tube(q, r, zone, cotes, ferme=True, haut=(0, 0, 1), tour=0.5)
        c = np.stack([np.interp((np.arange(n) + 0.5) * pas, s, p[:, k]) for k in range(3)], 1)
        D, H, T, _ = reperes(c if n > 1 else p[[0, -1]])
        R = []
        for i in range(n):
            b = math.radians(90 * (i % 2) + self.u(-14, 14) + 20)
            y = math.cos(b) * D[i] + math.sin(b) * H[i]
            R.append(m.pose(np.column_stack([T[i], y, np.cross(T[i], y), c[i]])).teinte(self.u()))
        return joint(R)

    def crochet(self, h=0.12, r=0.006, zone="Metal:jonc_f1", cotes=6) -> Maille:
        """Crochet en S pendu à l'origine, pointe vers −Y."""
        p = [(0, 0.012, -0.03 * h), (0, 0, 0), (0, -0.016, -0.05 * h), (0, 0, -0.32 * h), (0, 0.02, -0.72 * h), (0, 0, -0.98 * h), (0, -0.036, -0.90 * h), (0, -0.044, -0.70 * h)]
        q = courbe(p, 0.012)
        x = np.linspace(0, 1, len(q))
        return self.tube(q, r * (1 - 0.55 * np.clip((x - 0.85) / 0.15, 0, 1)), zone, cotes, bouts=True, haut=(1, 0, 0))

    def cloutage(self, pts, normale, r=0.009, sorte="f") -> Maille:
        return joint([self.clou(p, normale, r, sorte) for p in pts])

    # ---------------------------------------------------------------------------------------- cordages

    def corde(self, pts, r=0.012, zone="Etoffe:corde1", cotes=6, bouts=True, pas=None, relief=False, ferme=False, teinte=None) -> Maille:
        """Cordage. `relief` : les torons se voient aussi dans la silhouette (réservé aux gros bouts)."""
        p = courbe(pts, pas or max(0.02, 2.2 * r), ferme=ferme) if len(pts) < 200 else np.asarray(pts, float)
        if relief:
            p = courbe(pts, 0.62 * r, ferme=ferme)
            return self.tube(p, r, zone, max(cotes, 12), ferme=ferme, bouts=bouts, bosse=0.075, torsion=11, teinte=teinte)
        return self.tube(p, r, zone, cotes, ferme=ferme, bouts=bouts, teinte=teinte)

    def cable(self, pts, r=0.026, zone="Etoffe:toron1", torons=3, cotes=12, pas=0.26, bouts=("net", "effiloche"), tour=4.5, teinte=None, poils=85) -> Maille:
        """Gros cordage à torons modelés : chaque toron a sa propre forme, et le creux entre eux est un vrai creux.

        `tour` : longueur d'un tour de toron, en rayons ; `bouts` : « net », « effiloche » ou None pour chaque extrémité ;
        `poils` : fibres échappées par mètre.
        """
        p = np.asarray(pts, float)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        garde = np.concatenate([[True], np.diff(d) > 1e-6])
        d, p = d[garde], p[garde]
        pas, cotes, poils = pas / self.finesse ** 0.9, max(5, round(cotes * self.finesse ** 0.75)), poils * self.finesse
        x = np.linspace(0, d[-1], max(6, round(d[-1] / (pas * r)) + 1))
        p = PchipInterpolator(d, p)(x) if len(d) < 4 else make_interp_spline(d, p, 3)(x)          # une corde n'a pas de coins
        D, H, T, s = reperes(p)
        pl, z, mat = self.zone(zone)
        teinte = self.u(0.25, 0.8) if teinte is None else teinte
        phase = self.u(0, 6.28)
        rs, ec = 0.525 * r, 0.485 * r
        tours = max(1, round(2 * math.pi * rs / z.h))                                    # bandes de texture autour d'un toron
        k = max(3, round(cotes / tours))
        r_ = []
        for i in range(torons):
            b = phase + 2 * math.pi * (i / torons + s / (tour * r))
            e = np.cos(b)[:, None] * D + np.sin(b)[:, None] * H
            q = p + ec * e
            t = unit(np.gradient(q, axis=0))
            n = unit(e - np.einsum("ij,ij->i", e, t)[:, None] * t)
            m = np.cross(t, n)
            long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]) * z.h / (2 * math.pi * rs / tours)
            u0 = self.u(0, z.l)
            for j in range(tours):
                a = 2 * math.pi * (j + np.linspace(0, 1, k + 1)) / tours + math.pi / k
                N = np.cos(a)[None, :, None] * n[:, None] + np.sin(a)[None, :, None] * m[:, None]
                P = q[:, None] + rs * N
                uv = pl.uv(z.nom, np.broadcast_to((u0 + long)[:, None], P.shape[:2]), np.broadcast_to(np.linspace(0, 1, k + 1)[None] * z.h, P.shape[:2]))
                tr = grille(len(p), k + 1)
                g = np.cross(P.reshape(-1, 3)[tr[:, 1]] - P.reshape(-1, 3)[tr[:, 0]], P.reshape(-1, 3)[tr[:, 2]] - P.reshape(-1, 3)[tr[:, 0]])
                if (g * N.reshape(-1, 3)[tr].sum(1)).sum() < 0:
                    tr = tr[:, ::-1]
                r_.append(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(P.shape[0] * P.shape[1], teinte), tr, np.full(len(tr), mat), np.zeros(len(tr), int)))
        corps = joint(r_, False)
        r_ = [nettoie(corps)]
        if poils:
            r_.append(self._poils(p, D, H, T, r, s, round(poils * s[-1]), zone))
        for fin, o, sg, j in ((bouts[0], p[0], -1, 0), (bouts[1], p[-1], 1, -1)):
            if fin:
                r_.append(self._fin_cable(o, sg * T[j], D[j], H[j], r, rs, ec, [phase + 2 * math.pi * (i / torons + s[j] / (tour * r)) for i in range(torons)], fin == "effiloche", teinte))
        return joint(r_, False)

    def _poils(self, p, D, H, T, r, s, n, zone) -> Maille:
        """Fibres de chanvre échappées : un à trois centimètres, couchées dans le sens de la corde, la pointe qui se relève."""
        R = self.r
        if n <= 0:
            return Maille.vide()
        pl, z, mat = self.zone(zone)
        x = R.uniform(0, s[-1], n)
        o, d, h, t = (np.stack([np.interp(x, s, q[:, k]) for k in range(3)], 1) for q in (p, D, H, T))
        a = R.uniform(0, 2 * math.pi, n)[:, None]
        e, f = np.cos(a) * d + np.sin(a) * h, -np.sin(a) * d + np.cos(a) * h
        L = np.where(R.random(n) < 0.8, R.uniform(0.008, 0.019, n), R.uniform(0.019, 0.032, n))[:, None]
        sens = unit(R.choice([-1, 1], n)[:, None] * t + R.normal(0, 0.55, n)[:, None] * f + R.uniform(0.25, 1.05, n)[:, None] * e)
        plie = R.normal(0, 0.45, (n, 1)) * f + R.uniform(-0.25, 0.60, (n, 1)) * e + [0, 0, -0.22]
        u = np.array([0.0, 0.36, 0.72, 1.0])
        Q = (o + 0.93 * r * e)[:, None] + L[:, None] * (u[None, :, None] * sens[:, None] + 0.5 * (u ** 2)[None, :, None] * plie[:, None])
        larg = unit(np.cross(sens, e))
        w = R.uniform(0.00022, 0.00040, n)[:, None] * np.array([1.0, 0.9, 0.65, 0.18])[None]
        P = np.stack([Q - w[..., None] * larg[:, None], Q + w[..., None] * larg[:, None]], 2)
        N = np.broadcast_to(unit(np.cross(larg, sens))[:, None, None], P.shape)
        N = np.where(np.einsum("ijkl,il->ijk", N, e)[..., None] < 0, -N, N)
        v0, u0 = R.uniform(0.004, z.h - 0.004, n), R.uniform(0, z.l, n)
        uv = pl.uv(z.nom, u0[:, None, None] + (L * u[None])[..., None] * np.ones(2), v0[:, None, None] + np.array([-0.0006, 0.0006]) * np.ones((1, 4, 1)))
        tr = np.array([(2 * k, 2 * k + 1, 2 * k + 3) for k in range(3)] + [(2 * k, 2 * k + 3, 2 * k + 2) for k in range(3)])
        tr = (tr[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 3)
        return nettoie(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(8 * n, 0.95), tr, np.full(len(tr), mat), np.zeros(len(tr), int)), 1e-12)

    def _fin_cable(self, o, t, d, h, r, rs, ec, angles, effiloche, teinte) -> Maille:
        """Bout d'un gros cordage : une surliure de ficelle, puis les torons coupés net, ou leurs fils qui s'ouvrent."""
        r_ = [self.surliure(o - 0.9 * r * t, t, 1.035 * r, 1.5 * r, segments=18, teinte=teinte, ronde=0.10)]
        for b in angles:
            e = math.cos(b) * d + math.sin(b) * h
            q = o + ec * e
            if not effiloche:
                r_.append(self.disque(rs * 1.04, "Etoffe:bout_corde1", 14, bombe=0.72 * rs, rangs=[0.0, 0.35, 0.65, 0.88, 1.0], teinte=teinte).pose(np.column_stack([*self._plan(t), t, q - 0.10 * rs * t])))
                continue
            for k in range(6):                                                           # les fils se séparent, sèchent et se tordent
                a = self.u(0, 6.28)
                w = math.cos(a) * d + math.sin(a) * h
                x = q + rs * self.u(0.1, 0.75) * w
                l = r * self.u(2.2, 4.6)
                v = unit(t + 0.38 * e + 0.45 * w * self.u(0.2, 1.0))
                c = np.array([x - 0.4 * r * t, x + 0.25 * l * t, x + 0.25 * l * t + 0.40 * l * v, x + 0.25 * l * t + 0.72 * l * v + 0.10 * l * np.array([self.u(-1, 1), self.u(-1, 1), self.u(-1.2, 0.3)])])
                c = courbe(c, 0.22 * l)
                r_.append(self.tube(c, 0.20 * rs * np.linspace(1.15, 0.30, len(c)), "Etoffe:toron1", 4, tour=0.35, teinte=min(1.0, teinte + 0.15)))
        return joint(r_, False)

    @staticmethod
    def _plan(t):
        """Deux directions perpendiculaires à `t`, dans le bon sens."""
        a = unit(np.cross(t, [0.1, 0.2, 1.0] if abs(t[2]) < 0.9 else [1.0, 0.1, 0.0]))
        return a, np.cross(t, a)

    def tours(self, z, R, r=0.012, n=4, ry=None, zone="Etoffe:corde1", cotes=6, segments=14, serre=1.03, pente=0.0, bout=0.18, sens=1) -> Maille:
        """Tours de corde serrés autour d'un montant, le bout glissé dessous puis pendant."""
        k = int(n * segments)
        a = np.linspace(0, 2 * math.pi * n, k + 1) * sens + self.u(0, 6.28)
        rx, ry = R + 0.85 * r, (R if ry is None else ry) + 0.85 * r
        p = np.column_stack([rx * np.cos(a), ry * np.sin(a), z + 2 * r * serre * np.linspace(0, n, k + 1)])
        p[:, 2] += pente * p[:, 1] + 0.10 * r * np.sin(1.7 * a + self.u(0, 6))
        r_ = [self.tube(p, r, zone, cotes, haut=(0, 0, 1))]
        if bout:
            e = p[-1]
            d = unit(e * [1, 1, 0])
            t = unit(p[-1] - p[-2])
            r_.append(self.corde([p[-1], e + 0.03 * t + 0.6 * r * d, e + 0.045 * t + 1.6 * r * d - [0, 0, 0.3 * bout], e + 0.05 * t + 1.2 * r * d - [0, 0, bout]], r * 0.98, zone, cotes))
        return joint(r_, False)

    def ligature(self, sur, o, axe=(0, 0, 1), r=0.011, n=4, zone="Etoffe:corde1", cotes=6, bout=0.18, limite=0.16, serre=1.03, sens=1, teinte=None, saillie=0.0) -> Maille:
        """Tours de corde serrés autour de ce qui passe vraiment là : la corde suit la section de la pièce, angles compris.

        `sur` : maille ou liste de mailles déjà posées ; `o`, `axe` : milieu et direction de la ligature ; `limite` : rayon
        au-delà duquel une pièce n'est pas prise dedans.
        """
        sur = sur if isinstance(sur, Maille) else joint([m for m in sur if len(m.t)], False)
        o, W = np.asarray(o, float), unit(axe)
        U = unit(np.cross([0.0, 1.0, 0.0] if abs(W[1]) < 0.9 else [1.0, 0.0, 0.0], W))
        V = np.cross(W, U)
        q = (sur.v - o) @ np.stack([U, V, W], 1)
        pres = np.hypot(q[:, 0], q[:, 1]) < 6 * limite
        T = q[sur.t[pres[sur.t].any(1)]]
        h = 2 * r * serre * n
        c = contour_tranche(T, (-0.35 * h, 0.0, 0.35 * h), limite)
        if c is None:
            raise ValueError("aucune pièce à lier ici")
        k, tour = offre(c, 0.90 * r + saillie)
        # un tour complet, répété : les points tombent toujours aux mêmes angles, la corde reste droite sur les faces
        m = int(math.ceil(n * len(tour)))
        i0 = int(self.r.integers(len(tour)))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([tour, tour[:1]]), axis=0), axis=1))])
        i = i0 + np.arange(m + 1)
        a = (i // len(tour)) + s[i % len(tour)] / s[-1]
        xy = tour[i % len(tour)] * [1, 1]
        z = (a - a[0]) / (a[-1] - a[0]) * h - h / 2
        p = np.column_stack([xy, z])[:: sens]
        monde = lambda x: o + np.asarray(x, float) @ np.stack([U, V, W])
        w = monde(p)
        r_ = [self.tube(w, r, zone, cotes, haut=W, teinte=teinte)]
        if bout:
            e, t = w[-1], unit(w[-1] - w[-2])
            d = unit(e - o - ((e - o) @ W) * W)
            bas = np.array([0, 0, -1.0])
            r_.append(self.corde([e, e + 0.02 * t + 0.7 * r * d, e + 0.030 * t + 1.7 * r * d + 0.3 * bout * bas, e + 0.034 * t + 1.3 * r * d + bout * bas], r * 0.98, zone, cotes, teinte=teinte))
        return joint(r_, False)

    def enroule(self, z, R, r, n, sortie=(), entree=(), depart=0.0, serre=1.02, sens=1, segments=18, jeu=1.0, creux=0.10):
        """Chemin d'un seul cordage : il arrive, fait n tours serrés autour d'un montant, puis repart. Aucune couture.

        `R` : rayon du montant, une valeur ou une fonction de la hauteur ; `entree`, `sortie` : points avant et après les
        tours ; `jeu` : inégalité des tours. Renvoie (points, écrasement) à donner à `tube`.
        """
        k = max(8, int(n * segments))
        a = np.linspace(0, 2 * math.pi * n, k)
        t = a / (2 * math.pi)
        ph = self.r.uniform(0, 6.28, 5)
        h = z + 2 * r * serre * t + jeu * r * (0.10 * np.sin(1.00 * a + ph[0]) + 0.13 * np.sin(0.37 * a + ph[1]))       # jamais deux tours pareils
        f = R if callable(R) else (lambda x: np.full(np.shape(x), float(R)))
        d = f(h) + r * (1 - creux) + jeu * r * (0.035 * np.sin(2.3 * a + ph[2]) + 0.05 * np.sin(0.61 * a + ph[3]))
        b = math.radians(depart) + sens * a
        p = np.column_stack([d * np.cos(b), d * np.sin(b), h])
        plat = np.full(k, creux)
        for q, avant in ((np.asarray(entree, float).reshape(-1, 3), True), (np.asarray(sortie, float).reshape(-1, 3), False)):
            if len(q):
                pas = 1.15 * r
                bout = p[:4][::-1] if avant else p[-4:]                                    # la courbe reprend quatre points des tours : même tangente
                c = courbe(np.concatenate([bout[:1], bout[2:], q[::-1] if avant else q]), pas)
                d0 = np.linalg.norm(c - bout[-1], axis=1)
                c = c[int(np.argmin(d0[:max(8, int(8 * r / pas) + 8)])) + 1:]
                p, plat = (np.concatenate([c[::-1], p]), np.concatenate([np.zeros(len(c)), plat])) if avant else (np.concatenate([p, c]), np.concatenate([plat, np.zeros(len(c))]))
        return p, np.convolve(np.pad(plat, 3, mode="edge"), np.ones(7) / 7, "valid")

    def rivet(self, o, normale, r=0.015, sorte="c", collet=True, enfonce=0.0005) -> Maille:
        """Tête de rivet assise sur la pente, dans son collet sombre."""
        n = unit(normale)
        o = np.asarray(o, float) - enfonce * n
        d = unit(np.cross(n, [0.3, 0.2, 0.9] if abs(n[2]) < 0.9 else [1.0, 0.1, 0]))
        q = []
        if collet:
            c = self.disque(1.62 * r, "Metal:tete_c1" if sorte == "c" else "Metal:tete_f1", 10, bombe=0.10 * r, bord=0.12 * r, rangs=[0.0, 0.72, 1.0]).masque(AO, 0.42)
            q.append(c.pose(np.column_stack([d, np.cross(n, d), n, o])))
        q.append(self.clou(o + 0.10 * r * n, n, r, sorte, haut=0.72, segments=8))
        return joint(q, False)

    def trou(self, o, normale, r=0.012, prof=0.010, zone="Metal:tole_f1") -> Maille:
        """Le trou d'un rivet parti : un puits noir et son bord usé, posé juste au-dessus de la surface."""
        n = unit(normale)
        d = unit(np.cross(n, [0.3, 0.2, 0.9] if abs(n[2]) < 0.9 else [1.0, 0.1, 0]))
        m = self.disque(r, zone, 9, bombe=0.0, rangs=[0.0, 1.0]).masque(AO, 0.03)
        return m.pose(np.column_stack([d, np.cross(n, d), n, np.asarray(o, float) + 0.0006 * n]))

    def glene_plate(self, r0, n, r=0.014, queue=0.5, segments=22) -> Maille:
        """Cordage lové à plat sur le sol, en spirale serrée, le bout libre qui s'échappe."""
        k = int(n * segments)
        a = np.linspace(0, 2 * math.pi * n, k)
        d = r0 + 2.02 * r * a / (2 * math.pi)
        d = d + 0.10 * r * np.sin(3.1 * a) * np.linspace(0, 1, k)
        p = np.column_stack([d * np.cos(a), d * np.sin(a), np.full(k, r * 0.97)])
        t = unit(p[-1] - p[-2])
        o = unit(p[-1] * [1, 1, 0])
        fin = courbe([p[-1], p[-1] + 0.35 * queue * t + 0.03 * queue * o, p[-1] + 0.70 * queue * t + 0.30 * queue * o, p[-1] + 0.85 * queue * t + 0.62 * queue * o], 0.035)
        return self.cable(np.concatenate([p, fin[1:]]), r, bouts=("net", "effiloche"))

    def couronne(self, R, n, r, queue=0.42) -> np.ndarray:
        """Cordage jeté en couronne sur le pont : des lits qui vont vers le centre puis en reviennent, chacun un peu de travers."""
        a = np.linspace(0, 2 * math.pi * n, int(46 * n))
        w, ph = a / (2 * math.pi), self.r.uniform(0, 6.28, 6)
        m = max(1, int(0.40 * R / (2.06 * r)))
        lit = w / m
        rr = R - (1 - np.abs(lit % 2 - 1)) * m * 2.06 * r
        rr = rr * (1 + 0.020 * np.sin(2.37 * a + ph[0]) + 0.012 * np.sin(3.9 * a + ph[1]))
        d = 0.11 * R * np.clip(lit - 0.9, 0, 1.6)
        p = np.column_stack([d * np.cos(1.9 * lit + ph[2]) + rr * np.cos(a + ph[3]), d * np.sin(1.9 * lit + ph[2]) + 0.97 * rr * np.sin(a + ph[3]), np.full(len(a), r)])
        f, t = p[-1], unit(p[-1] - p[-3])
        o = unit(f * [1, 1, 0])
        p = courbe(np.vstack([p[::4], [f, f + 0.22 * queue * t + 0.10 * queue * o, f + 0.50 * queue * t + 0.45 * queue * o, f + 0.62 * queue * t + 0.85 * queue * o]]), 1.0 * r)
        return empile(p, r, int(0.3 * R / r), max(10, int(0.5 * R / r)))

    def glene_tas(self, R=0.26, n=11, r=0.016, zone="Etoffe:corde1", cotes=7, segments=18, hauteur=None) -> Maille:
        """Cordage jeté en couronne : des boucles inégales qui se chevauchent."""
        k = n * segments
        a = np.linspace(0, 2 * math.pi * n, k)
        t = a / (2 * math.pi)
        ph = self.r.uniform(0, 6.28, 6)
        R_ = R * (1 + 0.13 * np.sin(0.83 * a + ph[0]) * np.sin(0.21 * a + ph[1]) + 0.09 * np.sin(2.1 * t + ph[2]))
        cx, cy = 0.10 * R * np.sin(1.9 * t + ph[3]), 0.10 * R * np.cos(1.6 * t + ph[4])
        p = np.column_stack([cx + R_ * np.cos(a), cy + R_ * np.sin(a), np.zeros(k)])
        # chaque point se pose sur ce qui est déjà là
        z = np.full(k, r)
        for i in range(segments // 2, k):
            j = np.arange(0, i - segments // 2)
            d = np.linalg.norm(p[j, :2] - p[i, :2], axis=1)
            pres = d < 1.9 * r
            if pres.any():
                z[i] = max(z[i], float((z[j][pres] + np.sqrt(np.maximum((1.9 * r) ** 2 - d[pres] ** 2, 0))).max()))
        noyau = np.hanning(9)
        z = np.convolve(np.pad(z, 4, mode="edge"), noyau / noyau.sum(), "valid")
        p[:, 2] = np.minimum(z, hauteur) if hauteur else z
        e, tg = p[-1], unit(p[-1] - p[-2])
        o = unit(e * [1, 1, 0])
        fin = courbe([e, e + 0.10 * tg + 0.04 * o - [0, 0, 0.3 * (e[2] - r)], e + 0.20 * tg + 0.16 * o - [0, 0, e[2] - r], e + 0.24 * tg + 0.34 * o - [0, 0, e[2] - r]], 0.03)
        return self.tube(np.concatenate([p, fin[1:]]), r, zone, cotes, bouts=True, haut=(0, 0, 1))

    def echeveau(self, h=0.46, l=0.20, n=5, r=0.0135, zone="Etoffe:corde1", cotes=5, liens=2) -> Maille:
        """Glène suspendue à l'origine : des boucles longues, serrées au milieu par leur propre bout. Façade vers −Y."""
        r_ = []
        for i in range(n):
            f = i / max(n - 1, 1) - 0.5
            H, L = h * self.u(0.90, 1.05), l * self.u(0.80, 1.05)
            x, y = f * 1.7 * r * math.sqrt(n), -r * 1.2 * (i % 3) - r
            c = 0.44 * h
            q = [(x, y, -r), (x + 0.24 * L, y, -0.10 * H), (x * 0.6 + 0.16 * L, y - 0.4 * r, -c), (x + 0.50 * L, y, -0.80 * H), (x, y, -H), (x - 0.50 * L, y, -0.80 * H), (x * 0.6 - 0.16 * L, y - 0.4 * r, -c), (x - 0.24 * L, y, -0.10 * H)]
            r_.append(self.corde(q, r, zone, cotes, bouts=False, ferme=True, pas=0.052))
        a = np.linspace(0, 2 * math.pi * (liens + 2), 12 * (liens + 2) + 1)
        p = np.column_stack([(0.16 * l + 3.2 * r) * np.cos(a), -2.3 * r + 3.3 * r * np.sin(a), -0.44 * h + r * 2.0 * (a / (2 * math.pi) - 0.5 * (liens + 2))])
        return joint(r_ + [self.tube(p, r, zone, cotes, haut=(0, 0, 1), bouts=True)])

    # ---------------------------------------------------------------------------------------- écaille et sève

    def ecaille(self, R, zone="Terre:ecaille1", bombe=0.18, ep=0.05, lobes=6, creux=0.06, segments=24, dessous=True, ry=None, tourne=None) -> Maille:
        """Plaque de mue : un contour à pans arrondis, un dôme, une tranche épaisse. Bord posé à z = 0."""
        ph = self.u(0, 6.28) if tourne is None else tourne
        r = [self.disque(R, zone, segments, bombe=bombe * R, bord=0.0)]
        if dessous:
            r.append(self.tour([(0.0, 0.62 * bombe * R - ep * R), (0.55 * R, 0.55 * bombe * R - ep * R), (0.93 * R, -0.85 * ep * R), (0.985 * R, -0.55 * ep * R), (1.0 * R, 0.0)], "Metal:tole_c1" if zone.startswith("Metal") else "Terre:liege1", segments, v=(0.1, 0.9), angle=60))
        def f(v):
            a = np.arctan2(v[:, 1], v[:, 0])
            k = 1 - creux * (0.5 + 0.5 * np.cos(lobes * a + ph)) ** 0.7 + 0.018 * np.sin(2 * a + ph)
            return np.column_stack([v[:, 0] * k, v[:, 1] * k * (1 if ry is None else ry / R), v[:, 2]])
        return joint(r, False).deforme(f)

    def seve(self, pts, r=0.010, plat=0.55, normale=(0, -1, 0), goutte=None, fente="Bois:chant1") -> Maille:
        """Couture de sève : la fente s'ouvre, la résine la remplit, déborde à peine et s'est figée en une goutte."""
        p = courbe(pts, 0.016)
        n = len(p)
        N = np.broadcast_to(unit(np.asarray(normale, float)), (n, 3))
        ph = self.r.uniform(0, 6.28, 4)
        s = np.linspace(0, 1, n)
        w = unit(np.cross(N, np.gradient(p, axis=0)))
        p = p + w * (0.55 * r * np.sin(37 * s + ph[3]) + 0.35 * r * np.sign(np.sin(61 * s + ph[0])))[:, None]        # le bois se fend en escalier
        fin = np.clip(7 * np.minimum(s, 1 - s) + 0.10, 0, 1)
        ra = r * (0.62 + 0.26 * np.sin(23 * s + ph[0]) + 0.20 * np.sin(51 * s + ph[1])) * fin
        r_ = []
        if fente:                                                                                    # les lèvres sombres de la fente
            l = 1.55 * r * (0.80 + 0.25 * np.sin(29 * s + ph[2])) * np.clip(9 * np.minimum(s, 1 - s) + 0.05, 0, 1)
            P = np.stack([p - w * l[:, None], p + w * l[:, None]], 1) + 0.0009 * N[:, None]
            r_.append(self.nappe(P, [fente], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]), teinte=0.0, normales=np.broadcast_to(N[:, None], P.shape)).masque(AO, 0.0))
        r_.append(self.tube(p + N * 0.10 * r, np.maximum(ra, 0.10 * r), "Terre:seve1", 7, bouts=True, haut=normale, plat=plat, teinte=0.35))
        if goutte:
            i = int(goutte * (n - 1))
            r_.append(self.tour([(0.0, -2.6 * r), (0.62 * r, -2.2 * r), (0.72 * r, -1.6 * r), (0.40 * r, -0.6 * r), (0.22 * r, 0.4 * r)], "Terre:seve1", 7, v=(0.2, 0.6)).deplace(*(p[i] + N[i] * 0.5 * r)))
        return joint(r_, False)

    # ---------------------------------------------------------------------------------------- étoffe

    def tenture(self, P, zones, plat, vent=None, v=None, teinte=None) -> Maille:
        """Habille une grille de points tombée. `plat` : longueur de l'étoffe à plat."""
        return self.nappe(P, zones, np.linspace(0, plat, len(P)), v, teinte, vent)

    def ourlet(self, bord, r=0.006, zone="Etoffe:filin1", cotes=5) -> Maille:
        """Ralingue : la petite corde cousue au bord d'une toile."""
        return self.tube(np.asarray(bord, float), r, zone, cotes, bouts=True)

    # ---------------------------------------------------------------------------------------- lanterne

    def lanterne(self, h=0.36, R=0.105, cotes=6, anneau=True, allumee=True, pied=False) -> Maille:
        """Lanterne de sève : cage de fer noirci, toit à pans creusés comme une vague, une vraie flamme derrière la corne.

        Les vitres ne montrent que leur face du dedans : celle qui est devant l'œil disparaît, et l'on voit la flamme, sa
        chandelle et la lueur qu'elle pose sur les vitres d'en face. Le regard peut tourner autour, rien n'est peint à plat.
        """
        r = []
        zh, zb = -0.335 * h, -0.815 * h                             # haut et bas des vitres
        a = 2 * math.pi * (np.arange(cotes) + 0.5) / cotes
        coin = np.column_stack([np.cos(a), np.sin(a)])
        prof = lambda x: R * (0.775 + 0.225 * x + 0.030 * math.sin(math.pi * x))              # la cage s'ouvre vers le haut
        def anneaux(profil, zone, v0=0.02, creux=0.0, lisse=False):
            """Pans d'un contour à `cotes` côtés : [(rayon, z)] de bas en haut, une face franche par côté."""
            P = np.array([[[*(coin[k % cotes] * q), z] for k in range(cotes + 1)] for q, z in profil])
            pl, zo, mat = self.zone(zone)
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(profil), axis=0).T))])
            v, n, uv, t = [], [], [], []
            for k in range(cotes):
                du = self.u(0, max(zo.l - 2.6 * R, 0.01)) if not zo.file else self.u(0, 3)
                m = 3
                B = np.array([[P[i, k] + (P[i, k + 1] - P[i, k]) * j / (m - 1) - np.array([*(coin[k] + coin[(k + 1) % cotes]), 0]) * (0.5 * creux * profil[i][0] if j == 1 else 0) for j in range(m)] for i in range(len(profil))])
                N = unit(np.cross(np.gradient(B, axis=1), np.gradient(B, axis=0)))
                l = np.linalg.norm(B[:, :1] - B, axis=2)
                q = sum(len(x) for x in v)
                v.append(B.reshape(-1, 3)); n.append(N.reshape(-1, 3))
                uv.append(pl.uv(zone.split(":")[1], du + l.ravel(), v0 + np.repeat(np.clip(s[-1] - s, 0, zo.h - v0 - 0.002), m)))
                t.append(grille(len(profil), m) + q)
            v, n, uv, t = np.concatenate(v), np.concatenate(n), np.concatenate(uv), np.concatenate(t)
            return nettoie(Maille(v, n, uv, masques(len(v)), t, np.full(len(t), mat), np.arange(cotes).repeat(len(t) // cotes)))
        fer = "Metal:tole_n1"
        # vitres : la face du dedans seule, et ce que la flamme y pose
        zone = "Terre:lueur1" if allumee else "Terre:ecaille3"
        pl, z, mat = self.zone(zone)
        n = 4
        for k in range(cotes):
            x = np.linspace(0, 1, n)
            P = np.array([[[*((coin[k] * (1 - w) + coin[(k + 1) % cotes] * w) * prof(q) * 0.955), zb + (zh - zb) * q] for w in (0.0, 0.5, 1.0)] for q in x])
            P = P[:, ::-1]                                          # vue du dedans
            N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
            mu = self.r.random() < 0.5
            uv = np.array([[pl.uv(z.nom, (0.04 + 0.92 * (1 - w if mu else w)) * z.l, (0.03 + 0.94 * (1 - q)) * z.h) for w in (0.0, 0.5, 1.0)] for q in x])
            t = grille(n, 3)
            r.append(nettoie(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(3 * n), t, np.full(len(t), mat), np.zeros(len(t), int))))
        # cage : six fers plats sur les angles, doublés d'un jonc de cuivre, et en haut de chaque baie deux vagues qui se touchent
        for k in range(cotes):
            e = np.array([*coin[k], 0.0])
            p = np.array([[*(coin[k] * prof(q) * 1.0), zb + (zh - zb) * q] for q in np.linspace(-0.035, 1.035, 6)])
            r.append(self.ruban(p, e, 0.135 * R, 0.040 * R, fer))
            r.append(self.tube(p + 0.046 * R * e, 0.022 * R + 0.0006, fer, 5, haut=e, tour=0.4))
            b0, b1 = np.array([*coin[k], 0.0]), np.array([*coin[(k + 1) % cotes], 0.0])
            m = unit(b0 + b1)
            for s in (0, 1):
                f = lambda w, q: (b0 + (b1 - b0) * (w if s == 0 else 1 - w)) * prof(q) * 0.985 + [0, 0, zb + (zh - zb) * q]
                q = courbe([f(0.05, 0.66), f(0.10, 0.80), f(0.24, 0.905), f(0.40, 0.930), f(0.49, 0.880), f(0.445, 0.832), f(0.385, 0.832), f(0.375, 0.872)], 0.055 * R)
                r.append(self.tube(q, (0.026 * R + 0.0006) * np.linspace(1.0, 0.55, len(q)), fer, 5, bouts=0.6, haut=m, tour=0.3))
        # plateaux : deux cadres à pans, une torsade de cuivre entre deux gorges
        for z0, q, s in ((zb, prof(0.0), -1), (zh, prof(1.0), 1)):
            r.append(anneaux([(0.80 * q, z0 - 0.004 * h), (1.045 * q, z0 - 0.004 * h * s - 0.004 * h), (1.075 * q, z0 + 0.008 * h * s), (1.045 * q, z0 + 0.022 * h * s)][::s], fer) if s > 0 else anneaux([(1.045 * q, z0 - 0.026 * h), (1.085 * q, z0 - 0.014 * h), (1.050 * q, z0 + 0.002 * h), (0.80 * q, z0 + 0.004 * h)], fer))
            r.append(anneaux([(1.062 * q, z0 + 0.024 * h * s - (0.030 * h if s < 0 else 0)), (1.062 * q, z0 + 0.024 * h * s + (0.030 * h if s > 0 else 0))], "Metal:frise_c2", 0.0))
        # cul-de-lampe en trois degrés et sa goutte de cuivre, ou pied en doucine quand elle se pose sur un pilier
        q, z0 = prof(0.0), zb - 0.054 * h
        if pied:
            c = courbe([(0.66 * q, 0, z0 - 0.088 * h), (0.68 * q, 0, z0 - 0.066 * h), (0.88 * q, 0, z0 - 0.044 * h), (1.06 * q, 0, z0 - 0.022 * h), (1.13 * q, 0, z0 - 0.006 * h), (1.10 * q, 0, z0 + 0.002 * h)], 0.012 * h)
            r.append(anneaux([(x, z) for x, _, z in c] + [(0.94 * q, z0 + 0.005 * h)], fer))
            r.append(anneaux([(0.98 * q, z0 - 0.124 * h), (1.00 * q, z0 - 0.120 * h), (1.00 * q, z0 - 0.100 * h), (0.97 * q, z0 - 0.095 * h), (0.60 * q, z0 - 0.088 * h)], fer))
        else:
            r.append(anneaux([(0.12 * R, z0 - 0.072 * h), (0.34 * R, z0 - 0.058 * h), (0.52 * R, z0 - 0.036 * h), (0.88 * q, z0 - 0.018 * h), (1.10 * q, z0 - 0.008 * h), (1.10 * q, z0 + 0.002 * h), (0.94 * q, z0 + 0.005 * h)], fer))
        zg = z0 - 0.070 * h
        if not pied:
            r.append(self.tour([(0.0, zg - 0.040 * h), (0.050 * R, zg - 0.034 * h), (0.105 * R, zg - 0.020 * h), (0.075 * R, zg - 0.006 * h), (0.055 * R, zg + 0.002 * h), (0.150 * R, zg + 0.010 * h)], "Metal:tole_c1", 10, v=(0.1, 0.5)))
        # toit : six pans creusés, une arête de cuivre sur chacun, relevée en bec de vague
        z1 = zh + 0.052 * h
        toit = [(1.02 * R, z1 - 0.004 * h), (1.250 * R, z1 - 0.012 * h), (1.268 * R, z1 + 0.004 * h), (0.990 * R, z1 + 0.044 * h), (0.700 * R, z1 + 0.098 * h), (0.460 * R, z1 + 0.160 * h), (0.330 * R, z1 + 0.212 * h)]
        r.append(anneaux(toit[1:], fer, creux=0.055))
        r.append(anneaux([(0.80 * R, z1 - 0.004 * h), (1.250 * R, z1 - 0.012 * h)][::-1], fer))
        for k in range(cotes):
            e = np.array([*coin[k], 0.0])
            p = np.array([e * q * 1.004 + [0, 0, z + 0.004 * h] for q, z in toit[2:]][::-1] + [e * 1.330 * R + [0, 0, z1 + 0.002 * h], e * 1.392 * R + [0, 0, z1 + 0.012 * h], e * 1.420 * R + [0, 0, z1 + 0.032 * h], e * 1.392 * R + [0, 0, z1 + 0.046 * h], e * 1.372 * R + [0, 0, z1 + 0.036 * h]])
            p = courbe(p, 0.075 * R)
            r.append(self.tube(p, (0.030 * R + 0.0008) * np.interp(np.linspace(0, 1, len(p)), [0, 0.6, 0.8, 1.0], [0.85, 1.0, 0.9, 0.45]), fer, 5, bouts=0.7, haut=(-e[1], e[0], 0), tour=0.3))
        # cheminée percée, petit dôme, l'anneau
        z2 = z1 + 0.206 * h
        r.append(anneaux([(0.350 * R, z2 - 0.004 * h), (0.350 * R, z2 + 0.030 * h), (0.300 * R, z2 + 0.034 * h)], fer))
        r.append(anneaux([(0.300 * R, z2 + 0.040 * h), (0.455 * R, z2 + 0.036 * h), (0.430 * R, z2 + 0.048 * h), (0.200 * R, z2 + 0.074 * h), (0.070 * R, z2 + 0.086 * h)], fer))
        for k in range(cotes):
            m = unit(np.array([*(coin[k] + coin[(k + 1) % cotes]), 0.0]))
            r.append(self.trou(m * 0.350 * R * math.cos(math.pi / cotes) * 1.004 + [0, 0, z2 + 0.014 * h], m, 0.052 * R))
        if pied:                                                     # un bouton de bronze, poli par la main de l'allumeur
            b = np.linspace(-0.9, math.pi / 2, 9)
            r.append(self.tour([(0.090 * R, z2 + 0.080 * h), *[(0.165 * R * math.cos(x), z2 + 0.128 * h + 0.165 * R * math.sin(x)) for x in b]], fer, 16, v=(0.1, 0.7)))
        else:
            r.append(self.tour([(0.090 * R, z2 + 0.080 * h), (0.120 * R, z2 + 0.090 * h), (0.075 * R, z2 + 0.102 * h), (0.0, z2 + 0.106 * h)], "Metal:tole_c1", 9, v=(0.1, 0.4)))
        # la porte de l'allumeur : deux gonds et un loquet
        k = int(self.r.integers(cotes))
        for j, xs in ((k, (0.22, 0.60)), ((k + 1) % cotes, (0.44,))):
            e = np.array([*coin[j], 0.0])
            t = np.array([-e[1], e[0], 0.0])
            for x in xs:
                o = e * (prof(x) + 0.080 * R) + [0, 0, zb + (zh - zb) * x]
                if len(xs) == 2:
                    r.append(self.tube([o - [0, 0, 0.026 * h], o + [0, 0, 0.026 * h]], 0.0010 + 0.030 * R, "Metal:jonc_c1", 6, bouts=0.6, haut=e, tour=0.3))
                else:
                    r.append(self.tube(courbe([o - 0.20 * R * t, o + 0.02 * R * e, o + 0.13 * R * t + [0, 0, 0.004 * h], o + 0.16 * R * t - [0, 0, 0.022 * h]], 0.05 * R), 0.0008 + 0.013 * R, "Metal:jonc_c1", 5, bouts=True, haut=(0, 0, 1), tour=0.3))
        r.append(self.tour([(0.84 * prof(0.0), zb + 0.0035 * h), (0.0, zb + 0.0035 * h)], fer, 12, v=(0.1, 0.6)))                 # le fond de la cage
        # dedans : une coupelle, la chandelle d'ambre qui a coulé, la flamme
        r.append(self.tour([(0.0, zb + 0.005 * h), (0.40 * R, zb + 0.005 * h), (0.46 * R, zb + 0.010 * h), (0.52 * R, zb + 0.026 * h), (0.47 * R, zb + 0.024 * h), (0.40 * R, zb + 0.015 * h)], "Metal:tole_c1", 26, v=(0.1, 0.5)))
        hc = 0.125 * h
        ph = self.r.uniform(0, 6.28, 2)
        c = [(0.33 * R, zb + 0.012 * h), (0.295 * R, zb + 0.030 * h), (0.270 * R, zb + 0.6 * hc), (0.275 * R, zb + hc), (0.225 * R, zb + hc + 0.006 * h), (0.12 * R, zb + hc - 0.006 * h), (0.0, zb + hc - 0.008 * h)]
        c = self.tour(c, "Terre:lueur1" if allumee else "Terre:cire1", 22, v=(0.06, 0.50) if allumee else (0.0, 0.95))       # allumée, la cire luit : rousse au pied, claire près de la mèche
        r.append(c.deforme(lambda p: np.column_stack([p[:, :2] * (1 + 0.075 * np.sin(5 * np.arctan2(p[:, 1], p[:, 0]) + ph[0]) + 0.05 * np.sin(9 * np.arctan2(p[:, 1], p[:, 0]) + ph[1]))[:, None], p[:, 2]])))
        r.append(self.tube([(0, 0, zb + hc - 0.010 * h), (0.010 * R, 0, zb + hc + 0.022 * h)], 0.020 * R, fer, 5, bouts=True))
        if allumee:
            r.append(self.flamme(0.205 * h, 0.105 * h).deplace(0, 0, zb + hc + 0.004 * h))
        if anneau:
            r.append(self.anneau(0.052 * h, 0.0035 + 0.007 * h, fer, segments=14, cotes=6).deplace(z=-0.036 * h))
        return joint(r)

    def flamme(self, h=0.075, l=0.040, langues=2) -> Maille:
        """Une flamme de mèche : une grande langue qui ondule, d'autres plus courtes qui s'en arrachent, fondues en une seule peau."""
        a0, tiges, pas = self.u(0, 2 * math.pi), [], 0.046 * l
        profil = np.array([(0.0, 0.42), (0.09, 0.84), (0.20, 1.0), (0.33, 0.88), (0.47, 0.62), (0.62, 0.40), (0.78, 0.22), (0.91, 0.09), (1.0, 0.015)])
        for haut, large, part, cap in ((1.0, 0.37, 0.02, 0.0), (0.62, 0.225, 0.190, 2.2), (0.50, 0.190, 0.270, 4.3), (0.60, 0.165, 0.250, 5.5))[:langues]:
            s = np.linspace(0, 1, 17)
            cap, ph = a0 + cap + self.u(-0.25, 0.25), self.u(0, 6.28)
            e, t = np.array([math.cos(cap), math.sin(cap)]), np.array([-math.sin(cap), math.cos(cap)])
            loin = part * l * np.interp(s, (0, 0.25, 0.6, 1), (0.30, 1.0, 1.42, 1.05)) + 0.10 * l * s * np.sin(6.4 * s + ph)
            cote = 0.13 * l * s ** 1.2 * np.sin(5.6 * s + 2 * ph)
            tiges.append((np.column_stack([loin[:, None] * e + cote[:, None] * t, s * haut * h]), np.maximum(np.interp(s, *profil.T) * large * l, 0.75 * pas)))      # plus mince, la pointe passerait entre les mailles

        def champ(p):
            d = tige(p, *tiges[0])[0]
            for axe, rayons in tiges[1:]:
                d = fond(d, tige(p, axe, rayons)[0], 0.055 * l)
            return d

        def montee(p):                                              # la hauteur dans sa langue, fondue d'une langue à l'autre : lue sur l'axe, elle avancerait par paliers
            w = np.stack([np.exp(-tige(p, axe, rayons)[0] / (0.05 * l)) for axe, rayons in tiges])
            return (w * np.stack([np.clip(p[:, 2] / axe[-1, 2], 0, 1) for axe, _ in tiges])).sum(0) / w.sum(0)

        V, N, T = peau(champ, (-0.75 * l, -0.75 * l, -0.45 * l), (0.75 * l, 0.75 * l, 1.05 * h), pas)
        pl, z, mat = self.zone("Terre:flamme1")
        angle = np.arctan2(N[:, 1], N[:, 0]) / math.pi
        return Maille(V, N, pl.uv(z.nom, (0.5 + 0.42 * angle) * z.l, np.clip(0.985 - 0.97 * montee(V), 0.01, 0.99) * z.h), masques(len(V), 0.5), T, np.full(len(T), mat), np.zeros(len(T), int))

    def pans(self, profil, zone, cotes=6, biseau=0.0022, teinte=None, phase=0.5) -> Maille:
        """Solide à faces franches autour de Z : chaque arête, debout ou couchée, porte un vrai petit biseau qui accroche la lumière.

        `profil` : [(rayon au coin, z)], le dehors à droite du trait, donc de bas en haut pour une face extérieure. Deux
        segments presque alignés restent lisses, les autres se coupent net.
        """
        pl, zo, mat = self.zone(zone)
        w, tan = math.cos(math.pi / cotes), math.tan(math.pi / cotes)
        p = np.asarray(profil, float) * [w, 1.0]
        d = np.diff(p, axis=0)
        L = np.hypot(*d.T)
        p, d, L = np.vstack([p[:-1][L > 1e-7], p[-1:]]), d[L > 1e-7], L[L > 1e-7]
        e = d / L[:, None]
        n = np.column_stack([e[:, 1], -e[:, 0]])
        vif = np.append((e[:-1] * e[1:]).sum(1) < math.cos(math.radians(18)), False)
        bandes = []                                                 # (bas, haut, normale en bas, normale en haut, v en bas, longueur)
        for i in range(len(d)):
            c0 = min(biseau, 0.3 * L[i], 0.3 * L[i - 1]) if i and vif[i - 1] else 0.0
            c1 = min(biseau, 0.3 * L[i], 0.3 * L[i + 1]) if vif[i] else 0.0
            n0 = n[i] if not i or vif[i - 1] else unit(n[i] + n[i - 1])
            n1 = n[i] if i + 1 == len(d) or vif[i] else unit(n[i] + n[i + 1])
            l = L[i] - c0 - c1
            v0 = self.u(0.003, zo.h - 0.003 - l) if l < zo.h - 0.008 else 0.003
            bandes.append((p[i] + e[i] * c0, p[i + 1] - e[i] * c1, n0, n1, v0, min(l, zo.h - 0.006)))
            if c1:
                bandes.append((p[i + 1] - e[i] * c1, p[i + 1] + e[i + 1] * c1, n[i], n[i + 1], v0 + bandes[-1][5], 0.0015))
        V, N, UV, T, P = [], [], [], [], []
        u0 = self.r.uniform(0, 1, cotes) * (zo.l if zo.file else max(zo.l - 2.2 * np.abs(p[:, 0]).max() * tan, 0.0))
        for k in range(cotes):
            a, b = (2 * math.pi * (k + phase + 0.5 + s) / cotes for s in (0, 1))
            m0, m1 = np.array([math.cos(a), math.sin(a)]), np.array([math.cos(b), math.sin(b)])
            t0, t1 = np.array([-m0[1], m0[0]]), np.array([-m1[1], m1[0]])
            for q0, q1, na, nb, v0, lv in bandes:
                demi = np.maximum(np.array([q0[0], q1[0]]) * tan, 0.0)
                c = np.minimum(biseau, 0.3 * demi)
                gauche, droite = -(demi - c), demi - c
                for genre in ("face", "coin"):
                    x = np.empty((2, 2, 3)); y = np.empty((2, 2, 3)); uv = np.empty((2, 2, 2))
                    for i, (q, nn) in enumerate(((q0, na), (q1, nb))):
                        if genre == "face":
                            bouts = ((m0, t0, gauche[i], m0), (m0, t0, droite[i], m0))
                            us = (gauche[i], droite[i])
                        else:
                            bouts = ((m0, t0, droite[i], m0), (m1, t1, gauche[i], m1))
                            us = (droite[i], droite[i] + 2 * c[i])
                        for j, (mm, tt, s, mn) in enumerate(bouts):
                            x[i, j] = [*(mm * q[0] + tt * s), q[1]]
                            y[i, j] = [*(mn * nn[0]), nn[1]]
                            uv[i, j] = (u0[k] + demi.max() + us[j], v0 + i * lv)
                    T.append(np.array([[0, 1, 3], [0, 3, 2]]) + 4 * len(V))
                    V.append(x.reshape(-1, 3)); N.append(y.reshape(-1, 3)); UV.append(uv.reshape(-1, 2)); P += [0, 0]
        V, N, UV, T = (np.concatenate(x) for x in (V, N, UV, T))
        return nettoie(Maille(V, unit(N), pl.uv(zo.nom, UV[:, 0], UV[:, 1]), masques(len(V), self.u() if teinte is None else teinte), T, np.full(len(T), mat), np.array(P)))


def empile(p, r, depuis, portee=14) -> np.ndarray:
    """Un cordage jeté au sol : chaque point se pose sur ce qui est déjà là, sans jamais le traverser."""
    p = p.copy()
    k = len(p)
    for i in range(depuis, k):
        j = np.arange(0, max(0, i - portee))
        d = np.hypot(*(p[j, :2] - p[i, :2]).T)
        pres = d < 1.94 * r
        z = r
        if pres.any():
            z = max(z, float((p[j[pres], 2] + np.sqrt(np.clip((1.94 * r) ** 2 - d[pres] ** 2, 0, None))).max()))
        p[i, 2] = z
    n = np.array([0.07, 0.24, 0.38, 0.24, 0.07])
    for _ in range(3):                                                                                  # une grosse corde ne fait pas de marche
        x = np.convolve(np.pad(p[:, 2], 2, mode="edge"), n, mode="valid")
        p[depuis + 2:, 2] = np.maximum(x[depuis + 2:], r)
    return p


def au_sol(m: Maille, jeu=0.002) -> Maille:
    """Les poils et les fils défaits d'une corde posée se couchent sur le plancher au lieu de le traverser."""
    v = m.v.copy()
    bas = v[:, 2] < jeu
    v[bas, 2] = jeu * (0.3 + 0.7 * np.exp((v[bas, 2] - jeu) / (5 * jeu)))
    return replace(m, v=v)


def section_elliptique(rx, ry=None, n=16):
    return rond(n, rx, ry)


def feu(o, force=1.0, rayon=6.0, couleur=(1.0, 0.56, 0.20), sorte="seve"):
    """Lumière à poser dans le jeu, là où la lanterne luit."""
    return {"position": [round(float(x), 4) for x in o], "force": force, "rayon_m": rayon, "couleur": list(couleur), "sorte": sorte}


__all__ = [n for n in dir() if not n.startswith("__")]
