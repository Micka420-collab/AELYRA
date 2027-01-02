"""Les finitions : ce qui distingue une pièce d'artisan d'une forme simple, quand on la regarde de près.

Bandeaux repoussés, joncs, médaillons, plaques gravées, sangles bouclées, coutures à la main, surliures, œils
épissés, cales. Oréa a marché huit cents ans : tout ce qui pouvait glisser y est calé, sanglé ou rebordé.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from .formes import AO, BORD, MOUSSE, TEINTE, Maille, courbe, grille, joint, masques, nettoie, reperes, unit
from .pieces import Artisan, rect, rond

PERIODE = {"Metal:frise_c1": 26, "Metal:frise_c2": 100, "Bois:frise_b1": 26}        # motifs par longueur de bande


def repere(o, n, haut=(0.0, 0.0, 1.0)):
    """Repère d'une face vue de dehors : droite, haut, normale, origine."""
    n = unit(n)
    h = np.asarray(haut, float)
    if abs(h @ n) > 0.95 * np.linalg.norm(h):
        h = np.array([0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    x = unit(np.cross(h, n))
    return np.column_stack([x, np.cross(n, x), n, np.asarray(o, float)])


class Orneur(Artisan):

    # ---------------------------------------------------------------------------------------- métal repoussé et moulures

    def bandeau(self, z, R, zone="Metal:frise_c1", h=None, ep=0.0028, segments=None, jonc=0.0, conique=0.0, teinte=None) -> Maille:
        """Bande ornée autour d'un fût rond : le motif tombe juste au bouclage. `jonc` : rayon des deux moulures qui la bordent."""
        zn = self.zone(zone)[1]
        h = zn.h if h is None else h
        p = zn.l / PERIODE[zone]
        n = max(3, round(2 * math.pi * R * zn.h / h / p))
        s = segments or int(np.clip(round(2 * math.pi * R / 0.026), 16, 48))
        c, rr = 0.3 * ep, (lambda y: R - conique * y)
        t = self.u() if teinte is None else teinte
        pr = [(rr(-h / 2), -h / 2), (rr(-h / 2) + ep, -h / 2 + c), (rr(h / 2) + ep, h / 2 - c), (rr(h / 2), h / 2)]
        r = [self.tour(pr, zone, s, v=(1.0, 0.0), repete=n * p / zn.l, teinte=t).deplace(z=z)]
        if jonc:
            r += [self.filet(z + sg * (h / 2 + 0.62 * jonc), rr(sg * h / 2), jonc, segments=s, teinte=t) for sg in (-1, 1)]
        return joint(r, False)

    def filet(self, z, R, r, zone="Metal:jonc_c1", segments=24, teinte=None) -> Maille:
        """Jonc demi-rond autour d'un fût rond."""
        a = np.radians(np.linspace(-90, 90, 5))
        return self.tour([(R - 0.15 * r + r * math.cos(q), z + r * math.sin(q)) for q in a], zone, segments, v=(0.05, 0.45), teinte=teinte, angle=70)

    def bandeau_plat(self, a, b, l, dehors, zone="Metal:frise_c1", ep=0.003, rivets=0.0, sorte="c", teinte=None, bouts=True) -> Maille:
        """Bande ornée droite de a à b, face vers `dehors`. `rivets` : écart entre deux clous, 0 pour aucun."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        zn = self.zone(zone)[1]
        L = np.linalg.norm(b - a)
        x, n = (b - a) / L, unit(dehors)
        y = np.cross(n, x)
        f = zn.h / l
        p = zn.l / PERIODE.get(zone, 1)
        c = 0.35 * ep
        prof = np.array([(-l / 2, 0.0), (-l / 2, ep - c), (-l / 2 + c, ep), (l / 2 - c, ep), (l / 2, ep - c), (l / 2, 0.0)])
        nn = unit(np.array([(-1, 0), (-1, 0.5), (-0.4, 1), (0.4, 1), (1, 0.5), (1, 0)], float))
        k = max(2, round(L / 0.30) + 1)
        P = a + np.linspace(0, L, k)[:, None] * x
        v = zn.h * (0.5 - prof[:, 0] / l)
        u0 = round(self.u(0, 0.5) * PERIODE.get(zone, 1)) * p
        t = self.u() if teinte is None else teinte
        rep = lambda q: np.tile(q, (k, 1))
        r = [self.loft([(prof, nn, v, zone, f)], P, rep(y), rep(n), rep(x), np.linspace(0, L, k), u0=u0, teinte=t)]
        if bouts:
            for o, sg in ((a, -1), (b, 1)):
                r.append(self._bout(prof, nn, o, y, n, sg * x, 0.0006, zone, t))
        r = [joint(r, False)]
        if rivets:
            m = max(2, round(L / rivets) + 1)
            for s in np.linspace(0.5 * l, L - 0.5 * l, m) if L > 1.2 * l else [L / 2]:
                r.append(self.clou(a + s * x + ep * n, n, min(0.008, 0.16 * l), sorte))
        return joint(r)

    def bandeau_montant(self, contour, z, zone="Metal:frise_c1", h=None, ep=0.0035, saillie=0.0008, rivets=(), jonc=0.0, penche=0.0) -> Maille:
        """Bande ornée autour d'un montant à pans. Le motif garde sa taille et se raccorde dans l'angle arrière."""
        zn = self.zone(zone)[1]
        h = zn.h if h is None else h
        r = [self.ceinture(contour, z, h, zone, ep, saillie, rivets, penche=penche)]
        if jonc:
            r += [self.ceinture(contour, z + s * (h / 2 + 0.8 * jonc), 1.7 * jonc, "Metal:feuillard_c1", ep + 0.9 * jonc, saillie, (), penche=penche) for s in (-1, 1)]
        return joint(r)

    def medaillon(self, o, n, r, haut=(0, 0, 1), zone="Metal:medaillon_c1", bombe=0.10, rivets=4, segments=24, jonc=0.07) -> Maille:
        """Médaillon repoussé, cerné d'un jonc et tenu par quelques clous."""
        t = self.u()
        q = [self.disque(r, zone, segments, bombe=bombe * r, rangs=[0.0, 0.35, 0.68, 0.90, 1.0], teinte=t)]
        if jonc:
            a = np.linspace(0, 2 * math.pi, segments, endpoint=False)
            q.append(self.tube(np.column_stack([r * np.cos(a), r * np.sin(a), 0 * a + 0.2 * jonc * r]), jonc * r, "Metal:jonc_c1", 6, ferme=True, haut=(0, 0, 1), tour=0.6, teinte=t))
        for k in range(rivets):
            a = 2 * math.pi * (k + 0.5) / rivets
            q.append(self.clou([1.0 * r * math.cos(a), 1.0 * r * math.sin(a), 1.1 * jonc * r], [0, 0, 1], 0.075 * r + 0.0015, "c"))
        return joint(q).pose(repere(o, n, haut))

    def gravee(self, o, n, l=0.17, haut=(0, 0, 1), zone="Metal:plaque_c1", ep=0.0036, penche=0.0) -> Maille:
        """Plaque gravée tenue par quatre clous, coins abattus."""
        z = self.zone(zone)[1]
        h, c = l * z.h / z.l, 0.05 * l
        x, y = l / 2, h / 2
        q = [self.plaque([(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)], ep, zone, 0.0010, tranche="Metal:tole_c1", dos=False)]
        q += [self.clou([sx * (x - 0.055 * l), sy * (y - 0.055 * l), ep / 2], [0, 0, 1], 0.026 * l, "c") for sx in (-1, 1) for sy in (-1, 1)]
        return joint(q).rz(penche).deplace(z=ep / 2).pose(repere(o, n, haut))

    def charniere(self, o, n, haut=(0, 0, 1), L=0.20, l=0.046, sorte="f", clous=3) -> Maille:
        """Penture forgée : un nœud, puis une langue qui s'effile en pointe de vague."""
        z = f"Metal:tole_{sorte}1"
        t = np.linspace(0, 1, 9)
        w = l * (0.50 - 0.20 * t - 0.10 * np.sin(math.pi * t) ** 2)
        haut_, bas = np.column_stack([t * L, w]), np.column_stack([t * L, -w])
        pointe = [(L + 0.030, 0.55 * w[-1]), (L + 0.044, 0.010), (L + 0.026, 0.004), (L + 0.022, -0.35 * w[-1])]
        q = [self.plaque(np.concatenate([bas, np.array(pointe)[::-1], haut_[::-1]]), 0.005, z, 0.0014, dos=False).deplace(z=0.0025)]
        q.append(self.tube([(-0.004, -0.62 * l, 0.006), (-0.004, 0, 0.006), (-0.004, 0.62 * l, 0.006)], 0.0085, f"Metal:jonc_{sorte}1", 8, bouts=0.5, haut=(0, 0, 1)))
        q += [self.clou([x, 0, 0.005], [0, 0, 1], 0.0075, sorte) for x in np.linspace(0.18 * L, 0.88 * L, clous)]
        return joint(q).pose(repere(o, n, haut))

    def cornier(self, o, nx, ny, h=0.09, l=0.07, zone="Metal:feuillard_c2", ep=0.003, sorte="c") -> Maille:
        """Équerre de métal pliée sur l'arête d'une caisse : deux ailes, trois clous chacune. `o` : milieu de l'arête."""
        o, nx, ny = np.asarray(o, float), unit(nx), unit(ny)
        z = np.cross(nx, ny)
        c = 0.006
        p = np.array([o + ep * 0.2 * nx - l * ny, o + 0.2 * ep * nx - c * ny, o + 0.2 * ep * ny - c * nx, o + 0.2 * ep * ny - l * nx])
        d = np.array([nx, unit(nx + 0.4 * ny), unit(ny + 0.4 * nx), ny])
        q = [self.ruban(p, d, h, ep, zone)]
        for n, t in ((nx, ny), (ny, nx)):
            for a, b in ((0.35, 0.28), (0.35, -0.28), (0.80, 0.0)):
                q.append(self.clou(o - a * l * t + 1.2 * ep * n + b * h * z, n, 0.0068, sorte))
        return joint(q)

    # ---------------------------------------------------------------------------------------- cuir, fil et corde

    def sangle(self, pts, dehors, l=0.042, ep=0.0042, boucle=0.4, pend=0.10, trous=4, pas=0.035) -> Maille:
        """Sangle de cuir bouclée. `boucle` : place de la boucle le long du chemin ; `pend` : bout libre qui dépasse et retombe."""
        p = courbe(pts, pas)
        d = np.broadcast_to(np.asarray(dehors, float), p.shape)
        t = self.u()
        q = [self.ruban(p, d, l, ep, "Etoffe:cuir1", teinte=t)]
        if boucle is None:
            return joint(q)
        i = int(np.clip(round(boucle * (len(p) - 1)), 1, len(p) - 2))
        T = unit(p[i + 1] - p[i - 1])
        n = unit(d[i] - (d[i] @ T) * T)
        b = np.cross(T, n)
        o = p[i] + ep * n
        # boucle : un cadre forgé, son ardillon, un passant
        a, w = 0.62 * l, 0.40 * l
        cadre = [o + s * a * b + u * w * T + 0.0035 * n for s, u in ((-1, -1), (-1.04, 0), (-1, 1), (0, 1.12), (1, 1), (1.04, 0), (1, -1), (0, -1.08))]
        q.append(self.tube(courbe(cadre, 0.014, ferme=True), 0.0036, "Metal:jonc_c1", 6, ferme=True, haut=n, tour=0.5))
        q.append(self.tube([o - 1.0 * w * T + 0.004 * n, o - 0.1 * w * T + 0.0085 * n, o + 1.08 * w * T + 0.0066 * n], [0.0026, 0.0026, 0.0018], "Metal:jonc_c1", 5, bouts=True, haut=n, tour=0.4))
        g = o + 2.0 * l * T
        q.append(self.ruban([g - 0.52 * l * b - 0.002 * n, g - 0.52 * l * b + 0.0065 * n, g + 0.52 * l * b + 0.0065 * n, g + 0.52 * l * b - 0.002 * n], [-b, unit(n - 0.6 * b), unit(n + 0.6 * b), b], 0.012, 0.0024, "Etoffe:cuir1", teinte=t))
        # le bout libre passe dans la boucle et le passant, puis retombe
        bas = np.array([0, 0, -1.0]) if abs(T[2]) < 0.8 else T
        L = 2.6 * l
        f = [o + 0.2 * w * T + 0.0048 * n, o + 0.5 * L * T + 0.0040 * n, o + L * T + 0.0052 * n, o + (L + 0.45 * pend) * T + 0.012 * n + 0.10 * pend * bas, o + (L + 0.80 * pend) * T + 0.016 * n + 0.42 * pend * bas]
        c = courbe(f, 0.022)
        ech = np.ones(len(c)); ech[-1] = 0.45; ech[-2] = 0.92
        q.append(self._laniere(c, n, 0.90 * l, 0.0036, ech, t))
        for k in range(trous):
            x = o + (1.15 * w + 0.55 * l + 0.42 * l * k) * T + 0.0084 * n
            if k != 1:
                q.append(self.trou(x, n, 0.0026, zone="Metal:tole_f1"))
        return joint(q)

    def _laniere(self, p, dehors, l, ep, ech, teinte):
        """Bande de cuir dont la largeur varie : le bout d'une sangle s'effile."""
        t = unit(np.gradient(p, axis=0))
        n = np.broadcast_to(np.asarray(dehors, float), p.shape)
        n = unit(n - (n * t).sum(1, keepdims=True) * t)
        b = np.cross(t, n)
        c = 0.3 * ep
        prof = np.array([(-l / 2, 0), (-l / 2, ep - c), (-l / 2 + c, ep), (l / 2 - c, ep), (l / 2, ep - c), (l / 2, 0), (-l / 2, 0)])
        nn = unit(np.array([(-1, 0), (-1, 0.5), (-0.4, 1), (0.4, 1), (1, 0.5), (1, 0), (0, -1)], float))
        z = self.zone("Etoffe:cuir1")[1]
        s = np.linspace(0, np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), len(p))
        v = np.clip(0.5 + prof[:, 0] / l * 0.98, 0, 1) * z.h
        return self.loft([(prof[:6], nn[:6], v[:6], "Etoffe:cuir1", z.h / l), (prof[[5, 0]], np.array([(0, -1.0)] * 2), v[[5, 0]], "Etoffe:cuir1", z.h / l)], p, b, n, t, s, np.column_stack([ech, np.ones(len(p))]), teinte=teinte)

    def couture(self, pts, normale, pas=0.012, l=0.0078, r=0.0010, travers=0.0, zone="Etoffe:filin1", manque=0.05, teinte=None) -> Maille:
        """Points cousus à la main le long d'un chemin, jamais tout à fait pareils. `travers` : angle du point sur la ligne."""
        p = courbe(pts, pas)
        T = unit(np.gradient(p, axis=0))
        N = np.broadcast_to(np.asarray(normale, float), p.shape)
        N = unit(N - (N * T).sum(1, keepdims=True) * T)
        B = np.cross(N, T)
        q, t = [], self.u() if teinte is None else teinte
        for o, a, n, b in zip(p, T, N, B):
            if self.r.random() < manque:
                continue
            g = math.radians(travers + self.r.normal(0, 7))
            d = math.cos(g) * a + math.sin(g) * b
            L, o = l * self.u(0.86, 1.12), o + self.r.normal(0, 0.05 * pas) * b
            q.append(self.tube([o - 0.5 * L * d - 0.6 * r * n, o - 0.30 * L * d + 0.75 * r * n, o + 0.30 * L * d + 0.75 * r * n, o + 0.5 * L * d - 0.6 * r * n], r, zone, 4, haut=n, tour=0.35, teinte=t))
        return joint(q, False) if q else Maille.vide()

    def surliure(self, o, axe, R, L, zone="Etoffe:filin1", segments=10, teinte=None, ronde=0.0) -> Maille:
        """Ficelle serrée autour d'une corde ou d'un manche : un manchon dont les tours se lisent. `ronde` : ventre du manchon."""
        t = unit(axe)
        d = unit(np.cross(t, [0.2, 0.3, 0.9] if abs(t[2]) < 0.9 else [1.0, 0.1, 0]))
        h = np.cross(t, d)
        a = np.linspace(0, 2 * math.pi, segments + 1)
        e = np.cos(a)[:, None] * d + np.sin(a)[:, None] * h
        prof = [(-L / 2, 1.0), (-0.44 * L, 1.0 + 0.0016 / R), (0.44 * L, 1.0 + 0.0016 / R), (L / 2, 1.0)]
        pn, pv = (-0.8, -0.15, 0.15, 0.8), (0.0, 0.06, 0.94, 1.0)
        if ronde:                                                            # les tours du bout serrent plus que ceux du milieu
            x = np.array([-0.5, -0.46, -0.30, 0.0, 0.30, 0.46, 0.5])
            prof = [(q * L, 1.0 + 0.0016 / R + ronde * (1 - (2 * q) ** 2) - 1.1 * ronde * max(0.0, abs(q) - 0.42) / 0.08) for q in x]
            pn, pv = tuple(1.6 * ronde * q * 2 + (0.9 * np.sign(q) if abs(q) > 0.45 else 0) for q in x), tuple(x + 0.5)
        pl, z, mat = self.zone(zone)
        P = np.stack([np.asarray(o, float) + x * t + q * R * e for x, q in prof], 1)
        N = np.stack([unit(e + k * t) for k in pn], 1)
        n = max(1, round(L / z.h))
        u0 = self.u(0, z.l - 2 * math.pi * R * 1.1) if z.l > 7.0 * R else 0.0
        v = np.array(pv) * min(1.0, L / z.h) * z.h
        uv = pl.uv(z.nom, np.broadcast_to((u0 + a * R)[:, None], P.shape[:2]), np.broadcast_to(v[None], P.shape[:2]))
        tr = grille(*P.shape[:2])
        return nettoie(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(P.shape[0] * P.shape[1], self.u() if teinte is None else teinte), tr, np.full(len(tr), mat), np.zeros(len(tr), int)))

    def oeil(self, o, axe, r, D=0.05, normale=(0, 1, 0), zone="Etoffe:corde1", cotes=8) -> Maille:
        """Œil épissé au bout d'un cordage : la boucle, puis deux surliures. `o` : gorge de l'œil ; `axe` : direction où il s'ouvre."""
        t = unit(axe)
        n = unit(np.asarray(normale, float) - (np.asarray(normale, float) @ t) * t)
        b = np.cross(n, t)
        a = np.radians(np.linspace(-150, 150, 13))
        c = np.asarray(o, float) + (0.62 * D + 0.5 * r) * t
        p = c + 0.62 * D * np.cos(a)[:, None] * t + 0.50 * D * np.sin(a)[:, None] * b
        p = np.concatenate([[o - 1.2 * r * t - 0.55 * r * b], p, [o - 1.2 * r * t + 0.55 * r * b]])
        q = [self.tube(courbe(p, 1.1 * r), r, zone, cotes, haut=n)]
        q += [self.surliure(np.asarray(o, float) - x * t, t, k * r, 1.9 * r) for x, k in ((0.7 * r, 1.62), (3.6 * r, 1.30))]
        return joint(q, False)

    def noeud(self, o, axe, R, r, tours=2, zone="Etoffe:corde1", bout=0.08, cotes=7, sens=1) -> Maille:
        """Nœud serré autour d'une barre ou d'une autre corde : deux tours, le bout coincé dessous, qui dépasse."""
        t = unit(axe)
        d = unit(np.cross(t, [0.2, 0.3, 0.9] if abs(t[2]) < 0.9 else [1.0, 0.1, 0]))
        h = np.cross(t, d)
        n = int(12 * tours)
        a = np.linspace(0, 2 * math.pi * tours, n + 1) + self.u(0, 6.28)
        x = sens * 2.0 * r * (np.linspace(0, tours, n + 1) - tours / 2)
        p = np.asarray(o, float) + x[:, None] * t + (R + 0.9 * r) * (np.cos(a)[:, None] * d + np.sin(a)[:, None] * h)
        g = [p[-1], p[-1] + unit(p[-1] - p[-2]) * 1.6 * r + 0.6 * r * unit(p[-1] - o)]
        fin = g[-1] + bout * unit(unit(p[-1] - p[-2]) * 0.5 + np.array([0, 0, -1.0]) + 0.3 * unit(p[-1] - o))
        travers = np.asarray(o, float) + (R + 2.4 * r) * (math.cos(a[-1] - 0.5) * d + math.sin(a[-1] - 0.5) * h)      # le brin passe par-dessus ses propres tours
        brin = np.array([p[0] - unit(p[1] - p[0]) * 1.5 * r, travers - sens * 1.8 * r * t, travers + sens * 1.8 * r * t])
        return joint([self.tube(p, r, zone, cotes, haut=t), self.corde(np.array([g[0], g[1], fin]), r, zone, cotes), self.corde(brin, r, zone, cotes, bouts=False)], False)

    # ---------------------------------------------------------------------------------------- étoffe

    def toile(self, P, zones, u, pas=(2, 2), boucle=False, teinte=None, vent=None, dehors=None, garde=()) -> Maille:
        """Habille une grille calculée. Le modèle du jeu n'en garde qu'une ligne sur `pas`, mais prend l'ombrage de la grille fine.

        `garde` : colonnes à conserver quoi qu'il arrive (un ourlet, un lien) ; `dehors` : point que la face visible regarde de dos.
        """
        P, u = np.asarray(P, float), np.asarray(u, float)
        nl, nc = P.shape[:2]
        Q = np.concatenate([P[-2:-1], P, P[1:2]]) if boucle else P
        du = np.gradient(Q, axis=0)[1:-1] if boucle else np.gradient(Q, axis=0)
        N = unit(np.cross(du, np.gradient(P, axis=1)))
        i, j = np.arange(nl), np.arange(nc)
        if not self.fin:
            i = np.unique(np.concatenate([i[::pas[0]], i[-1:]]))
            j = np.unique(np.concatenate([j[::pas[1]], j[-1:], np.asarray(garde, int)]))
        b = np.linspace(0, len(j) - 1, len(zones) + 1).round().astype(int)
        m = self.nappe(P[np.ix_(i, j)], zones, u[i], b, teinte, None if vent is None else np.asarray(vent)[np.ix_(i, j)], boucle, N[np.ix_(i, j)])
        if dehors is not None and np.einsum("ij,ij->i", m.n, m.v - np.asarray(dehors, float)).mean() < 0:
            m = replace(m, n=-m.n, t=m.t[:, ::-1])
        return m

    def drap(self, c, axe, l, ep=0.0035, zone="Etoffe:indigo1", ourlet=0.011, teinte=None, onde=0.0, colonnes=None, bord=None) -> Maille:
        """Étoffe épaisse qui suit un chemin (plis, rouleau) : deux faces, une lisière, un ourlet plus épais à chaque bord.

        `c` : chemin (n, 3) de la mi-épaisseur ; `axe` : direction de la largeur `l` ; `bord(i)` : décalage de chaque ligne en largeur.
        """
        c, axe = np.asarray(c, float), unit(axe)
        t = unit(np.gradient(c, axis=0))
        n = unit(np.cross(t, axe))
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        lés = max(1, round(l / self.zone(zone)[1].h))
        k = max(2, round(l / 0.085)) if colonnes is None else colonnes
        k = colonnes or k
        y = np.unique(np.round(np.concatenate([[-l / 2, -l / 2 + ourlet, l / 2 - ourlet, l / 2], np.linspace(-l / 2, l / 2, k + 1), np.linspace(-l / 2, l / 2, lés + 1)]), 5))
        y = y[np.concatenate([[True], np.diff(y) > 0.0015])]
        y[-1] = l / 2
        e = 0.5 * ep * np.where((np.abs(y) > l / 2 - ourlet - 1e-4) & (ourlet > 0), 1.45, 1.0)
        ph = self.r.uniform(0, 6.28, 4)
        d = np.zeros(len(c)) if bord is None else np.asarray(bord, float)
        v = onde * (np.sin(9 * y[None] + 4 * s[:, None] + ph[0]) + 0.6 * np.sin(23 * y[None] - 7 * s[:, None] + ph[1]))
        base = c[:, None] + (y[None, :, None] + d[:, None, None]) * axe + v[..., None] * n[:, None]
        haut, bas = base + e[None, :, None] * n[:, None], base - e[None, :, None] * n[:, None]
        bornes = [int(np.argmin(np.abs(y - q))) for q in np.linspace(-l / 2, l / 2, lés + 1)]
        T = self.u() if teinte is None else teinte
        r = [self.nappe(haut, [zone] * lés, s, bornes, T), self.nappe(bas[:, ::-1], [zone] * lés, s, [len(y) - 1 - q for q in bornes[::-1]], T)]
        for a, b in ((haut[:, :1], bas[:, :1]), (bas[:, -1:], haut[:, -1:])):                       # la lisière, sur la tranche
            r.append(self.nappe(np.concatenate([a, b], 1), [zone], s, teinte=min(1.0, T + 0.25)))
        for q, g in ((0, -1), (-1, 1)):                                                               # les deux bouts du coupon
            o = np.stack([haut[q], bas[q]], 1)
            r.append(self.nappe(o if g < 0 else o[:, ::-1], [zone], y, teinte=min(1.0, T + 0.25)))
        return joint(r, False)

    @staticmethod
    def chemin_plie(p, n, ep, serre=1.22, gonfle=0.55, r=None, leger=False):
        """Chemin d'une étoffe pliée en accordéon : `n` épaisseurs de profondeur `p`, plus hautes aux plis qu'au milieu. Dans le plan (x, z)."""
        h, q = ep * serre, []
        for k in range(n):
            a, b = (-1, 1) if k % 2 == 0 else (1, -1)
            dx = 0.0 if r is None else float(r.normal(0, 0.0025))
            x = np.linspace(a, b, 3 if leger else 7)
            z = (k + 0.5) * h + gonfle * h * (k + 0.5) / n * 1.4 * np.abs(x) ** 3
            q += [(0.5 * (p - 2.2 * h) * w + dx, e) for w, e in zip(x, z)]
            if k < n - 1:                                                                             # le pli, rond, qui déborde
                z0, z1 = z[-1], (k + 1.5) * h + gonfle * h * (k + 1.5) / n * 1.4
                g = np.radians([-40, 40] if leger else [-60, -20, 20, 60])
                q += [(b * (0.5 * (p - 2.2 * h) + 1.05 * h * math.cos(w)) + dx, 0.5 * (z0 + z1) + 0.62 * (z1 - z0) * math.sin(w)) for w in g]
        return np.array(q)

    def pliee(self, l, p, n, ep=0.0036, zone="Etoffe:indigo1", tombe=0.006, teinte=None, galon=None, couture=True, leger=False) -> Maille:
        """Pièce d'étoffe pliée, posée à plat : largeur `l` suivant X, profondeur `p` suivant Y, plis devant et derrière.

        `leger` : pour le fond d'un rayon, quatre fois moins de triangles, même silhouette."""
        q = self.chemin_plie(p, n, ep, r=self.r, leger=leger)
        c = np.column_stack([0 * q[:, 0], q[:, 0], q[:, 1]])
        d = np.repeat(self.r.normal(0, 0.003, n), 5 if leger else 11)[:len(c)]
        T = self.u() if teinte is None else teinte
        r = [self.drap(c, (1, 0, 0), l, ep, zone, teinte=T, onde=0.0006, bord=d, colonnes=2 if leger else None, ourlet=0.0 if leger else 0.011)]
        H = float(q[:, 1].max()) + 0.8 * ep
        dessus = lambda x: [(x, y, H + 0.0004) for y in np.linspace(-0.46 * p, 0.46 * p, 5)]
        if galon:
            r.append(self.bande_brodee(dessus(-0.5 * l + 0.040), (0, 0, 1), 0.026, galon))
        if couture:
            r += [self.couture(dessus(s * (0.5 * l - 0.013)), (0, 0, 1), 0.0085, 0.0052, 0.00055, teinte=0.9) for s in (-1, 1)]
        m = joint(r, False)
        ph = self.u(0, 6.28)
        def f(v):                                                                                     # les coins retombent, le dessus n'est pas plan
            x, y = np.abs(v[:, 0]) / (l / 2), np.abs(v[:, 1]) / (p / 2)
            g = np.clip(v[:, 2] / max(H, 1e-6), 0, 1)
            return np.column_stack([v[:, 0], v[:, 1], v[:, 2] - g * tombe * (np.clip(x - 0.62, 0, 1) ** 2 + np.clip(y - 0.62, 0, 1) ** 2) * 3.2 + 0.0012 * g * np.sin(17 * v[:, 0] + 11 * v[:, 1] + ph)])
        return m.deforme(f)

    def bout_rouleau(self, l, R=0.045, zone="Etoffe:indigo1", tours=2.4, teinte=None) -> Maille:
        """Rouleau vu par son bout, sur un rayon : l'enroulement est devant (−Y), le corps file derrière. Cent triangles."""
        T = self.u(0.45, 0.95) if teinte is None else teinte
        a0, s = self.u(0, 6.28), self.choix(-1, 1)
        n = int(10 * tours)
        a = np.linspace(0, 2 * math.pi * tours, n) * s + a0
        pas = 0.70 * R / tours
        R_ = lambda k: R * 0.24 + pas * k
        k = np.linspace(0, tours, n)
        o = np.column_stack([np.cos(a), np.zeros(n), np.sin(a)])
        r = [self.tour([(R, 0.004), (R, l)], zone, 13, v=(0.05, 0.95), teinte=T).rx(-90).deplace(y=0.0)]
        r[0] = replace(r[0], v=r[0].v * [1, 1, 1])
        r.append(self.disque(0.985 * R, zone, 13, teinte=0.0).rx(90).deplace(0, 0.010, 0).masque(AO, 0.35))
        P = np.stack([o * (R_(k) - 0.36 * pas)[:, None], o * (R_(k) + 0.36 * pas)[:, None]], 1)
        P[..., 1] = 0.0022 * np.sin(2.2 * a)[:, None]
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, 1], axis=0), axis=1))])
        r.append(self.nappe(P, [zone], L, teinte=min(1.0, T + 0.2), normales=np.broadcast_to([0.0, -1.0, 0.0], P.shape)))
        return joint(r, False)

    def bande_brodee(self, pts, dehors, l=0.030, zone="Etoffe:broderie1", ep=0.0014, frange=0.0) -> Maille:
        """Galon brodé cousu sur une étoffe. Le motif garde sa taille ; il reprend au début quand la bande est longue."""
        pl, z, mat = self.zone(zone)
        p = np.asarray(pts, float)
        if len(p) < 3:
            p = courbe(p, 0.05)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        t = unit(np.gradient(p, axis=0))
        n = np.broadcast_to(np.asarray(dehors, float), p.shape)
        n = unit(n - (n * t).sum(1, keepdims=True) * t)
        b = np.cross(n, t)
        f = z.h / l
        u0 = self.u(0, z.l if z.file else max(0.0, z.l - s[-1] * f))
        P = np.stack([p + 0.5 * l * b, p + ep * n + 0.42 * l * b, p + ep * n - 0.42 * l * b, p - 0.5 * l * b], 1)
        N = np.stack([unit(n + 0.8 * b), n, n, unit(n - 0.8 * b)], 1)
        v = np.array([0.0, 0.08, 0.92, 1.0]) * z.h
        u = u0 + s * f if z.file else np.clip(u0 + s * f, 0, z.l)
        uv = pl.uv(z.nom, np.broadcast_to(u[:, None], P.shape[:2]), np.broadcast_to(v[None], P.shape[:2]))
        g = grille(len(p), 4)
        return nettoie(Maille(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), masques(4 * len(p), 0.7), g, np.full(len(g), mat), np.zeros(len(g), int)))

    def rouleau(self, l, R=0.045, tours=4.3, ep=0.0042, zone="Etoffe:indigo1", teinte=None, lien=True, galon=None, ame=True, leger=False) -> Maille:
        """Coupon roulé, posé au sol le long de X : la spirale se voit au bout, chaque tour un peu décalé."""
        n = int(tours * (9 if leger else 16))
        a = np.linspace(0, 2 * math.pi * tours, n)
        r0 = max(R - ep * 1.16 * tours, 0.006)
        d = r0 + ep * 1.16 * a / (2 * math.pi)
        d = d * (1 + 0.012 * np.sin(2 * a + self.u(0, 6)))
        d[-3:] += np.array([0.0002, 0.0012, 0.0030])                                                   # le bout du coupon rebique
        fi = self.u(1.0, 2.2)
        c = np.column_stack([0 * a, d * np.cos(a - a[-1] + fi), d * np.sin(a - a[-1] + fi)])
        ph = self.r.uniform(0, 6.28, 2)
        T = self.u() if teinte is None else teinte
        d_ = 0.0032 * np.sin(1.3 * a + ph[0]) + 0.0018 * np.sin(4.1 * a + ph[1])
        k = n if tours < 1.6 else n - int(n / tours) - 1                                               # dedans, seuls les bouts se voient
        q = [self.drap(c[max(0, k - 1):] if k < n else c, (1, 0, 0), l, ep, zone, teinte=T, onde=0.0005, bord=d_[max(0, k - 1):] if k < n else d_, colonnes=1 if leger else None, ourlet=0.0 if leger else 0.011)]
        if k < n:
            w = min(0.022, 0.2 * l)
            q += [self.drap(c[:k] + [s * (l - w) / 2, 0, 0], (1, 0, 0), w, ep, zone, teinte=T, bord=d_[:k], colonnes=1, ourlet=0.0) for s in (-1, 1)]
        if ame and r0 > 0.008:                                                                         # la planchette autour de laquelle il s'enroule
            q.append(self.tube([(-l / 2 - 0.022, 0, 0), (l / 2 + 0.018, 0, 0)], 0.80 * r0, "Bois:fut1", 8, bouts=0.25, haut=(0, 0, 1), tour=0.4))
        if galon:
            m = a > a[-1] - 2 * math.pi
            for x in (-0.5 * l + 0.05, 0.5 * l - 0.05):
                k = np.column_stack([np.full(m.sum(), x), c[m][:, 1:] * (1 + 0.55 * ep / d[m])[:, None]])
                q.append(self.bande_brodee(k, unit(k * [0, 1, 1]), 0.024, galon))
        if lien:
            for x in ((-0.24 * l, 0.27 * l) if l > 0.4 else (0.0,)):
                q.append(self.noeud((x + self.u(-0.01, 0.01), 0, 0), (1, 0, 0), R + 0.4 * ep, 0.0024, 2, "Etoffe:filin1", 0.045, 5))
        return joint(q, False).deplace(z=R + 0.6 * ep)

    def frange(self, a, b, h=0.05, n=20, r=0.0016, zone="Etoffe:filin1", noue=True) -> Maille:
        """Franges nouées au bord d'une étoffe, de a à b, qui pendent."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        t = unit(b - a)
        q, tt = [], self.u()
        for k in range(n):
            o = a + (b - a) * (k + 0.5) / n
            e = self.r.normal(0, 0.10, 3) * [1, 1, 0]
            L = h * self.u(0.8, 1.1)
            for s in (-1, 1):
                q.append(self.tube([o, o + s * 1.2 * r * t - [0, 0, 0.35 * L], o + s * 2.6 * r * t + e * L * 0.6 - [0, 0, 0.7 * L], o + s * 2.0 * r * t + e * L - [0, 0, L]], [r, r, r, 0.5 * r], zone, 4, haut=(0, 1, 0), tour=0.4, teinte=tt))
            if noue:
                q.append(self.surliure(o - [0, 0, 0.26 * L], (0, 0, 1), 2.1 * r, 0.12 * L, segments=6, teinte=tt))
        return joint(q, False)

    def faveur(self, o, n, L=0.30, l=0.028, zone="Etoffe:garance1", brins=2, noeud=True, vent=0.35) -> Maille:
        """Ruban noué : deux coques serrées et des brins qui pendent, chacun avec sa torsion. Il bouge au vent."""
        n = unit(n)
        o = np.asarray(o, float)
        d = unit(np.cross([0, 0, 1.0], n))
        q, t = [], self.u()
        for k in range(brins):
            s = (k - (brins - 1) / 2) * 2 / max(brins - 1, 1) if brins > 1 else 0.3
            H = L * self.u(0.75, 1.1)
            x = np.linspace(0, 1, 11)
            ph = self.r.uniform(0, 6.28, 3)
            c = o + np.outer(0.012 + 0.045 * np.sin(math.pi * x * 0.9) + 0.012 * np.sin(5 * x + ph[0]), n) + np.outer(s * (0.10 * L * x + 0.02 * np.sin(4 * x + ph[1])), d) - np.outer(H * x, [0, 0, 1.0])
            tw = 0.9 * np.sin(2.6 * x + ph[2]) * x
            b = np.cos(tw)[:, None] * d + np.sin(tw)[:, None] * n
            w = l * np.where(x < 0.12, 0.45 + 4.5 * x, 1.0)
            P = np.stack([c + (j * w[:, None]) * b for j in (-0.5, 0.0, 0.5)], 1)
            P[-1, 1] += [0, 0, 0.6 * l]                                                # bout taillé en queue d'aronde
            q.append(self.nappe(P, [zone], np.linspace(0, H, 11), teinte=t, vent=np.repeat((vent * x ** 1.4)[:, None], 3, 1)))
        if noeud:
            for s in (-1, 1):
                a = np.linspace(0, 2 * math.pi, 9)
                c = o + np.outer(0.010 + 0.016 * (1 - np.cos(a)) / 2, n) + np.outer(s * l * 1.15 * np.sin(a / 2), d) + np.outer(0.45 * l * np.sin(a), [0, 0, 1.0])
                P = np.stack([c - 0.42 * l * n * 0.7 + [0, 0, 0.0], c + 0.42 * l * n * 0.7], 1)
                q.append(self.nappe(P, [zone], np.linspace(0, 3 * l, 9), teinte=t))
            q.append(self.tube(courbe([o + 0.004 * n - 0.40 * l * d, o + 0.020 * n - 0.2 * l * d, o + 0.022 * n + 0.2 * l * d, o + 0.004 * n + 0.40 * l * d], 0.35 * l), 0.36 * l, zone, 7, haut=(0, 0, 1), bouts=True, tour=0.35, teinte=t))
        return joint(q, False)

    # ---------------------------------------------------------------------------------------- bois

    def cale(self, L=0.13, l=0.055, h=0.040, teinte=None) -> Maille:
        """Cale de bois posée au sol, pointe vers +X, la tête écrasée par la masse."""
        c = np.array([(-L / 2, 0.0), (L / 2, 0.0), (L / 2, 0.0035), (-0.42 * L, 0.93 * h), (-L / 2, h)])
        m = self.plaque(c, l, "Bois:" + self.choix("moyen1", "moyen3", "etroit1"), 0.0025, tranche="Bois:etroit2", teinte=teinte).rx(90)
        return m.deplace(y=0.0).deforme(lambda q: np.column_stack([q[:, 0], q[:, 1] * (1 + 0.10 * np.exp(-((q[:, 0] + L / 2) / 0.010) ** 2)), q[:, 2]]))

    def crosse(self, o, direction, vers, R=0.07, l=0.05, e=0.04, tours=1.35, sorte="equarri", fin=0.34, teinte=None, oeil=True) -> Maille:
        """Bout de pièce qui s'enroule comme une vague : la signature des charpentiers d'Oréa."""
        o, d = np.asarray(o, float), unit(direction)
        w = unit(np.asarray(vers, float) - (np.asarray(vers, float) @ d) * d)
        k = max(10, int((11 + 55 * min(R, 0.16)) * tours))
        a = np.linspace(0, 2 * math.pi * tours, k)
        x = a / a[-1]
        r = R * (1 - 0.74 * x ** 0.85)
        p = o + R * w - (r * np.cos(a))[:, None] * w + (r * np.sin(a))[:, None] * d
        ech = np.column_stack([1 - (1 - fin) * x, 1 - (1 - 0.72) * x])
        q = [self.prisme(rect(e, l), p, sorte, ech, 0.16 * min(l, e), haut=np.cross(d, w), teinte=teinte)]
        if oeil:
            q += [self.clou(o + R * w + s * 0.5 * l * 0.66 * np.cross(d, w), s * np.cross(d, w), 0.13 * R + 0.003, "c") for s in (-1, 1)]
        return joint(q)

    def cheville(self, o, n, r=0.0095, haut=0.004) -> Maille:
        """Cheville de bois qui dépasse un peu de l'assemblage."""
        return self.disque(r, "Bois:bout_rond2", 8, bombe=haut * 0.5, bord=haut, rangs=[0.0, 0.8, 1.0]).pose(repere(np.asarray(o, float) + haut * unit(n), n))

    # ---------------------------------------------------------------------------------------- pierre

    def bloc_sculpte(self, lx, ly, lz, h=None, arete=0.012, saillie=0.0095, cotes=(0, 1, 2, 3), **k) -> Maille:
        """Bloc dont les côtés portent une frise de vagues taillée dans la masse : le fond de la frise affleure la face du bloc."""
        zn = self.zone("Terre:frise_p1")[1]
        r = [self.bloc(lx, ly, lz, arete, **({"eclats": 0, "bossue": 0.35} | k))]
        h = min(0.66 * lz, zn.h) if h is None else h
        for s in cotes:
            L, P = (lx, ly) if s % 2 == 0 else (ly, lx)
            r.append(self.frise_pierre(L - 4.0 * arete, h, saillie).deplace(0, -P / 2, lz / 2).rz(90 * s))
        return joint(r)

    def frise_pierre(self, L, h=0.115, ep=0.0095) -> Maille:
        """Panneau de pierre taillée, face vers −Y, dos dans le plan Y = 0. Toujours un nombre entier de vagues."""
        pl, zn, mat = self.zone("Terre:frise_p1")
        p, c = zn.l / 9, 0.0022
        m = max(1, round(L * zn.h / h / p))
        n = math.ceil(m / 9)
        parts, r = [m // n + (1 if q < m % n else 0) for q in range(n)], []
        x0, t = -L / 2, self.u()
        for q in parts:
            x1 = x0 + L * q / m
            d = p * int(self.r.integers(0, 9 - q + 1))
            v = np.array([(x0, -ep, -h / 2), (x1, -ep, -h / 2), (x1, -ep, h / 2), (x0, -ep, h / 2)])
            uv = pl.uv(zn.nom, np.array([d, d + p * q, d + p * q, d]), np.array([zn.h, zn.h, 0, 0]))
            r.append(Maille(v, np.tile([0, -1.0, 0], (4, 1)), uv, masques(4, t), np.array([(0, 1, 2), (0, 2, 3)]), np.full(2, mat), np.zeros(2, int)))
            x0 = x1
        contour = np.array([(-L / 2, -h / 2), (L / 2, -h / 2), (L / 2, h / 2), (-L / 2, h / 2), (-L / 2, -h / 2)])
        b, z = "Terre:bloc2", self.zone("Terre:bloc2")[1]
        for a, e in zip(contour[:-1], contour[1:]):                                        # la tranche, une arête abattue
            g = unit(e - a)
            ne = np.array([g[1], -g[0]])
            O = np.array([[a[0], 0, a[1]], [e[0], 0, e[1]]], float)
            D, H = np.tile([ne[0], 0, ne[1]], (2, 1)), np.tile([0, -1.0, 0], (2, 1))
            pr = np.array([(c, 0.0), (c, ep - c), (0.0, ep)])
            r.append(self.loft([(pr, unit(np.array([(1, 0), (1, 0.5), (0.5, 1)], float)), np.array([0, ep, 1.3 * ep]) + self.u(0, z.h - 0.03), b)], O, D, H, np.tile([g[0], 0, g[1]], (2, 1)), np.array([0, np.linalg.norm(e - a)]), teinte=t))
        return joint(r, False)


__all__ = ["Orneur", "repere", "PERIODE"]
