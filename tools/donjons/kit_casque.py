"""Le casque du gardien : une bernique de fer, une fente, une braise qui veille. Personne dedans.

    - la coiffe est faite de treize lames laquées, rivées l'une sur l'autre, une par ronde ; la treizième n'a jamais reçu sa laque ;
    - le bord tombe comme celui d'une coquille ; un coup de hache l'a ouvert, à droite ;
    - le masque n'a qu'une fente. Derrière, un mur de braise dans sa grille ; dessus, une coiffe de cuir pour une tête qui n'est plus là ;
    - la nuque est articulée en trois lames ; les jugulaires pendent, l'une a perdu son bout.

Tout est écrit en parts de `H` puis mis à l'échelle. Origine en haut, à l'anneau qui le suspend ; la fente regarde -Y.
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .ferrures import Coup, anneau, base, bernique, brins, clou, couture, frappe, nappe, ourlet, touche
from .formes import Maille, _unite, accorde, alea, balayage, boite, courbe, normales, pose, tournage
from .kit_portes import maillon

FRONT = -np.pi / 2
LAMES, NUE = 13, 2                         # treize lames ; celle qui n'est pas laquée est à droite de la crête, vue de face
PAS = 2 * np.pi / LAMES
E_LAME = 0.0062                            # épaisseur d'une tôle, exagérée pour qu'on la lise d'en bas
FENTE_Z, FENTE_H, FENTE_A = 0.066, 0.046, 1.30      # milieu, demi-hauteur, demi-angle de la fente
ENTAILLE, ENTAILLE_L = FRONT + 0.74, 0.105          # le coup de hache dans le bord


def _lit(points):
    """(rayon, hauteur) le long d'un profil lissé, pour une abscisse de 0 à 1."""
    q = courbe([(r, 0.0, z) for r, z in points], 240)
    s = np.linspace(0, 1, 240)
    return lambda t: (np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 2]))


_COIFFE = _lit([(0.405, 0.300), (0.406, 0.36), (0.393, 0.50), (0.353, 0.64), (0.286, 0.765), (0.196, 0.865), (0.096, 0.925), (0.045, 0.946)])
_BORD = _lit([(0.388, 0.329), (0.440, 0.310), (0.500, 0.284), (0.560, 0.250), (0.615, 0.212), (0.662, 0.172)])
_MASQUE = _lit([(0.292, -0.312), (0.318, -0.262), (0.344, -0.180), (0.361, -0.080), (0.371, 0.020), (0.377, 0.120), (0.381, 0.220), (0.384, 0.325)])
_CUIR = _lit([(0.344, 0.285), (0.330, 0.400), (0.262, 0.520), (0.150, 0.590), (0.028, 0.606)])


def _par_z(profil):
    """Le même profil lu à une hauteur donnée."""
    t = np.linspace(0, 1, 400)
    r, z = profil(t)
    o = np.argsort(z)
    return lambda x: np.interp(x, z[o], r[o])


_R_MASQUE = _par_z(_MASQUE)


def _z_bord(r):
    t = np.linspace(0, 1, 400)
    rr, z = _BORD(t)
    return np.interp(r, rr, z)


def _autour(a):
    """Angle ramené entre -pi et pi, compté depuis le front."""
    return (np.asarray(a, float) - FRONT + np.pi) % (2 * np.pi) - np.pi


def _godron(phi):
    """Bombé d'une lame : creux au joint, plein au milieu."""
    return 0.021 * np.sin(np.pi * (np.asarray(phi, float) % 1.0)) ** 0.85


def _nez(a, z):
    """Le masque s'avance un peu devant, comme une étrave."""
    return 1 + 0.052 * np.exp(-(_autour(a) / 0.21) ** 2) * lisse(z, 0.34, 0.05)


def _r_masque(a, z):
    return _R_MASQUE(z) * _nez(a, z)


def _fente(a):
    """Bas et haut de la fente. Elle tombe un peu vers les tempes : un air fatigué, pas un sourire."""
    x = np.abs(_autour(a)) / FENTE_A
    m = FENTE_Z - 0.030 * x ** 2
    h = FENTE_H * np.sqrt(np.clip(1 - x ** 5, 0, 1))
    return m - h, m + h


MANQUE, MANQUE_L = 0.97, 0.150            # joue droite, en bas : un morceau est parti


def _bas_masque(a):
    x = _autour(a)
    v = np.clip(1 - ((x - MANQUE) / MANQUE_L) ** 2, 0, 1)
    return -0.306 + 0.040 * (x / 1.5) ** 2 + v ** 0.42 * (0.046 + 0.013 * np.sin(31 * x) + 0.008 * np.sin(67 * x + 1.0))


class Forge:
    """Un casque à l'échelle `H`, au niveau de détail `d`. Chaque méthode pose un morceau."""

    def __init__(self, H, d):
        self.H, self.d, self.m = H, d, Maille()
        self.r = alea("casque_geant", 13)
        p = lambda a, r, z: tuple(self.V(np.array([a]), np.array([r]), np.array([z]))[0])
        u = lambda a, z=0.0: (-np.cos(a), -np.sin(a), z)
        self.coups = (Coup(p(FRONT - 0.60, 0.385, 0.545), 0.120 * H, u(FRONT - 0.60, -0.35), 0.038 * H),
                      Coup(p(FRONT - 0.80, 0.355, -0.115), 0.098 * H, u(FRONT - 0.80, 0.10), 0.030 * H),
                      Coup(p(FRONT + 2.35, 0.390, 0.010), 0.090 * H, u(FRONT + 2.35), 0.024 * H)) if d < 2 else ()

    def V(self, a, r, z):
        """Cylindrique, en parts de H, vers les mètres."""
        return np.column_stack([r * np.cos(a), r * np.sin(a), np.asarray(z) - 1.0]) * self.H

    def pose_nappe(self, A, S, f, matiere, ton, creux, use, oeil=(0, 0, -0.55), vers=1, ferme=False, bosses=True, grain=0.0, cle=0):
        """f(a, s) -> (rayon, hauteur). `creux` et `use` : nombres ou fonctions de (a, s)."""
        a, s = (x.ravel() for x in np.meshgrid(A, S, indexing="ij"))
        r, z = f(a, s)
        P = self.V(a, r, z)
        if grain and self.d < 2:                            # la main du forgeron
            k = grain * self.H * volume(P, 0.20 * self.H, 2, 40 + cle)
            P = P + np.column_stack([np.cos(a), np.sin(a), 0 * a]) * k[:, None]
        g = np.broadcast_to(creux(a, s) if callable(creux) else creux, a.shape).astype(float)
        b = np.broadcast_to(use(a, s) if callable(use) else use, a.shape).astype(float)
        if bosses and self.coups:
            P, lev, cre = frappe(P, self.coups)
            g, b = np.maximum(g, 0.55 * cre * (1 - lev)), np.maximum(b, 0.80 * lev)
        c = np.column_stack([np.full(len(a), ton), np.clip(g, 0, 1), np.clip(b, 0, 1), 0 * a])
        nappe(self.m, P, len(A), len(S), matiere, c, np.asarray(oeil) * self.H, vers=vers, ferme=ferme, dec=tuple(self.r.uniform(0, 1, 2)))
        return P.reshape(len(A), len(S), 3)

    def borde(self, X, Y, bords, matiere="Fer", c=(0.5, 0.25, 0.80, 0)):
        """Ferme la tôle entre sa face X et son envers Y (colonnes, points) : g et d pour les deux bouts, b et h pour le bas et le haut."""
        loin = X.reshape(-1, 3).mean(0) * 0.5 + Y.reshape(-1, 3).mean(0) * 0.5
        for q in bords:
            x, y = {"g": (X[0], Y[0]), "d": (X[-1], Y[-1]), "b": (X[:, 0], Y[:, 0]), "h": (X[:, -1], Y[:, -1])}[q]
            couture(self.m, x, y, loin, matiere, c, (*c[:1], 0.9, 0.0, 0))

    def rive(self, a, z, r, matiere="Fer", ton=0.5, loin=0.9, vers=None):
        """Un rivet posé là où un rayon venu de dehors touche la tôle."""
        o = self.V(np.array([a]), np.array([loin]), np.array([z]))[0]
        q = touche(self.m, o, vers if vers is not None else (-np.cos(a), -np.sin(a), 0), ("Laque", "Fer", "Cuivre"), 2 * self.H)
        if q is not None:
            clou(self.m, q[0], q[1], r * self.H, self.d, matiere, ton)
        return q

    # ---- la coiffe -------------------------------------------------------------------------------------------------------------------------
    def coiffe(self):
        d, r = self.d, self.r
        if d >= 2:
            q = (0, 0, 4, 2)[d]
            A = FRONT + np.linspace(-0.5 * PAS, 2 * np.pi - 0.5 * PAS, LAMES * q + 1)
            f = lambda a, t: ((lambda x: (x[0] + _godron(_autour(a) / PAS + 0.5) * x[0] / 0.4, x[1]))(_COIFFE(t)))
            self.pose_nappe(A, np.linspace(0.05, 0.94, (0, 0, 7, 4)[d]), f, "Laque", 0.5, 0.05, lambda a, t: 0.35 * (np.abs(_autour(a) / PAS % 1 - 0.5) < 0.1), ferme=True)
            return
        F = np.array([-0.075, 0.0, 0.05, 0.12, 0.20, 0.29, 0.38, 0.47, 0.56, 0.65, 0.74, 0.82, 0.885, 0.93, 0.965, 0.995, 1.025, 1.045, 1.055]) if d == 0 else np.array([-0.075, 0.05, 0.25, 0.5, 0.75, 0.93, 1.04, 1.055])
        T = np.linspace(0.03, 0.93, (40, 15)[d])
        couvre = lambda p: E_LAME * lisse(p, 0.06, 0.90) * np.interp(p, [1.02, 1.045, 1.055], [1, 0.88, 0.55])
        self.rivets_ = []
        for k in range(LAMES):
            a0 = FRONT + (k - 0.5) * PAS
            tetes = np.linspace(0.13, 0.86, 7) + r.uniform(-0.012, 0.012, 7)
            coule = [(0.955, t, r.uniform(0.5, 1.0), r.uniform(0.05, 0.17)) for t in tetes] + [(r.uniform(0.2, 0.8), 0.92, r.uniform(0.4, 0.8), r.uniform(0.10, 0.26)) for _ in range(2)]
            nue = k == NUE

            def creux(a, t, a0=a0, coule=coule):
                p = (a - a0) / PAS
                g = 0.85 * lisse(p, 0.13, 0.05) + 0.55 * lisse(t, 0.13, 0.05) + 0.40 * lisse(t, 0.84, 0.92)
                for pr, tr, f, l in coule:                  # la rouille descend sous chaque rivet
                    g = np.maximum(g, f * np.exp(-((p - pr) / 0.050) ** 2) * np.exp(-np.clip(tr - t, 0, None) / l) * (t <= tr + 0.008))
                return g

            def use(a, t, a0=a0, k=k):
                p = (a - a0) / PAS
                n = volume(np.column_stack([np.cos(a), np.sin(a), t]) * 3.1, 0.35, 3, 60 + k)
                return np.where(p > 0.98, 0.95, 0.0) + (p <= 0.98) * lisse(p, 0.84, 0.985) * (0.42 + 0.9 * n) + 0.62 * lisse(t, 0.70, 0.93) * (0.5 + n)
            f = lambda a, t, a0=a0: ((lambda x, p: (x[0] + _godron(p) * x[0] / 0.4 + couvre(p), x[1]))(_COIFFE(t), (a - a0) / PAS))
            ton = r.uniform(0.38, 0.62)
            P = self.pose_nappe(a0 + F * PAS, T, f, "Fer" if nue else "Laque", ton, creux, use, grain=0.0038, cle=k)
            X = P[-1]                                       # la tranche de la lame, posée sur la suivante
            dedans = X - _unite(X * (1, 1, 0)) * 0.010 * self.H
            n = _unite(np.cross(np.gradient(X, axis=0), X * (1, 1, 0)))
            n = n * np.sign((n * np.column_stack([-np.sin(a0 + PAS) * np.ones(len(X)), np.cos(a0 + PAS) * np.ones(len(X)), 0 * X[:, 0]])).sum(1))[:, None]
            Q, i = np.concatenate([X, dedans]), np.arange(len(X) - 1)
            t = np.concatenate([np.stack([i, i + 1, i + len(X) + 1], 1), np.stack([i, i + len(X) + 1, i + len(X)], 1)])
            N = np.tile(n, (2, 1))
            self.m.ajoute(Q, accorde(Q, t, N), np.column_stack([Q[:, 2], np.repeat([0, 0.012], len(X))]), "Fer", n=N, c=np.repeat([(0.5, 0.25, 0.90, 0), (0.3, 1.0, 0.0, 0)], len(X), 0))
            if d == 0:
                for i, t in enumerate(tetes):
                    if (k, i) != (LAMES - 2, 3):            # il en manque un : le trou est resté
                        self.rivets_.append((a0 + 0.955 * PAS, t, 0.0100 - 0.0030 * t))

    def rivets(self):
        for a, t, r in self.rivets_ if self.d == 0 else ():
            x, z = _COIFFE(np.array([t]))
            e = 1e-3
            x1, z1 = _COIFFE(np.array([t + e]))
            n = np.array([(z1 - z)[0], (x - x1)[0]])
            n /= np.linalg.norm(n)                          # vers dehors, dans le plan (rayon, hauteur)
            o = self.V(np.array([a]), x + 0.25 * n[0], z + 0.25 * n[1])[0]
            q = touche(self.m, o, (-n[0] * np.cos(a), -n[0] * np.sin(a), -n[1]), ("Laque", "Fer"), self.H)
            if q is not None:
                clou(self.m, q[0], q[1], r * self.H, 0, "Fer", self.r.uniform(0.35, 0.65))

    def bandeau(self):
        """Le cercle de tête, en cuivre : treize gros rivets, et treize crans limés, un par tour de garde."""
        d, H, r = self.d, self.H, self.r
        n = LAMES * (12, 5, 3, 1)[d]
        A = FRONT + np.linspace(0, 2 * np.pi, n + 1)
        zb = _z_bord(0.4475) - 0.004
        prof = [(zb, 0.430), (zb, 0.4440), (zb + 0.006, 0.4490), (zb + 0.015, 0.4490), (zb + 0.021, 0.4415), (0.353, 0.4385), (0.359, 0.4455), (0.369, 0.4455), (0.3745, 0.4385), (0.3745, 0.404)]
        if d >= 2:
            prof = [prof[0], prof[1], prof[-2], prof[-1]]
        cran = lambda a: np.exp(-(((_autour(a) / PAS) % 1 - 0.5) * PAS / 0.017) ** 2) if d == 0 else 0 * a
        plis = ((0, 1), (1, 4), (4, 5), (5, 8), (8, 9)) if d < 2 else ((0, 1), (1, 2), (2, 3))      # les plis du métal gardent leur arête
        for i, (k0, k1) in enumerate(plis):
            oeil = (0, 0, {0: 5, len(plis) - 1: -5}.get(i, -0.6))      # la lèvre du bas regarde en bas, celle du haut regarde en haut
            R, Z = np.array([p[1] for p in prof[k0:k1 + 1]]), np.array([p[0] for p in prof[k0:k1 + 1]])
            haut = Z > 0.356
            f = lambda a, s, R=R, Z=Z: (np.interp(s, np.arange(len(R)), R) - 0.006 * cran(a) * (np.interp(s, np.arange(len(R)), Z) > 0.356), np.interp(s, np.arange(len(R)), Z) - 0.011 * cran(a) * (np.interp(s, np.arange(len(R)), Z) > 0.356))
            vif = 0.85 if k1 - k0 > 1 else 0.10
            self.pose_nappe(A, np.arange(len(R)), f, "Cuivre", 0.52, 0.70 if i in (0, len(plis) - 1) else 0.25, lambda a, s, v=vif: np.full(a.shape, v), oeil=oeil, ferme=True, bosses=False, grain=0.0018, cle=20 + i)
        if d < 2:
            for k in range(LAMES):
                self.rive(FRONT + k * PAS, (zb + 0.374) / 2 + 0.002, 0.0165, "Cuivre", 0.6)

    # ---- le bord -----------------------------------------------------------------------------------------------------------------------------
    def _bord(self, a, s, dessous=0.0):
        """Point du bord : s = 0 sous le bandeau, 1 à la rive. Vingt-six côtes de coquille ; l'entaille coupe et tord."""
        d = self.d
        e = (np.asarray(a) - ENTAILLE + np.pi) % (2 * np.pi) - np.pi
        v = np.clip(1 - np.abs(e) / ENTAILLE_L, 0, 1) if d < 3 else 0 * e
        rive = 0.660 + (0.0060 * np.cos(26 * (a - FRONT)) if d < 2 else 0.0) - 0.118 * v ** 0.75
        r = 0.388 + s * (rive - 0.388)
        w = lisse(r, 0.45, 0.66)
        z = _z_bord(r) + (0.0058 * np.cos(26 * (a - FRONT)) * w if d < 2 else 0.0)
        if d < 3:
            z = z - 0.030 * w * np.exp(-(e / 0.17) ** 2) + 0.026 * w * np.tanh(e / 0.035) * np.exp(-(e / 0.13) ** 2)
        return r, z - dessous * (0.0095 + 0.010 * lisse(r, 0.50, 0.40))

    def bord(self):
        d, H, r = self.d, self.H, self.r
        n = (208, 104, 26, 13)[d]
        A = np.linspace(0, 2 * np.pi, n + 1) + ENTAILLE
        if d < 3:                                           # des colonnes serrées autour de l'entaille, une juste au fond
            pres = ENTAILLE_L * np.array([0.25, 0.5, 0.75, 1.0, 1.35])
            A = np.unique(np.concatenate([A[(A > ENTAILLE + pres[-1] * 1.1) & (A < ENTAILLE + 2 * np.pi - pres[-1] * 1.1)], ENTAILLE + pres, ENTAILLE + 2 * np.pi - pres, [ENTAILLE, ENTAILLE + 2 * np.pi]]))
        S = np.linspace(0, 1, (13, 6, 3, 2)[d])
        pres_e = lambda a: np.exp(-((((a - ENTAILLE + np.pi) % (2 * np.pi) - np.pi) / 0.15) ** 2))

        def use(a, s):
            k = volume(np.column_stack([np.cos(a), np.sin(a), s]) * 2.3, 0.30, 3, 71)
            cote = np.cos(26 * (a - FRONT))
            return lisse(s, 0.80, 0.99) * (0.62 + 0.8 * k) + 0.55 * lisse(cote, 0.80, 1.0) * lisse(s, 0.45, 0.9) * (0.5 + k) + pres_e(a) * lisse(s, 0.5, 0.95) * 0.7
        creux = lambda a, s: 0.80 * lisse(s, 0.30, 0.17) + 0.30 * lisse(-np.cos(26 * (a - FRONT)), 0.6, 1.0) * lisse(s, 0.4, 0.8)
        haut = self.pose_nappe(A, S, lambda a, s: self._bord(a, s), "Laque", 0.46, creux, use, oeil=(0, 0, -6), ferme=True, bosses=False, grain=0.0022, cle=31)
        sous = self.pose_nappe(A, S[::2] if len(S) % 2 and d < 2 else S, lambda a, s: self._bord(a, s, 1.0), "Fer", 0.22, lambda a, s: 0.95 - 0.35 * s, lambda a, s: 0.55 * lisse(s, 0.9, 1.0), oeil=(0, 0, 6), ferme=True, bosses=False)
        a, b = haut[:, -1], sous[:, -1]                     # la tranche : fer nu
        k = len(a)
        i = np.arange(k - 1)
        P = np.concatenate([a, b])
        nn = _unite(a * (1, 1, 0) + 1e-9)
        t = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)])
        self.m.ajoute(P, accorde(P, t, np.tile(nn, (2, 1))), np.column_stack([np.tile(np.arange(k) * 0.05, 2), np.repeat([0, 0.02], k)]), "Fer", n=np.tile(nn, (2, 1)), c=np.tile((0.5, 0.2, 0.95, 0), (2 * k, 1)))
        # le fil de cuivre roulé sur la rive ; il s'arrête à l'entaille, ses deux bouts se sont relevés
        g = (A > ENTAILLE + ENTAILLE_L * 0.99) & (A < ENTAILLE + 2 * np.pi - ENTAILLE_L * 0.99) if d < 3 else np.ones(len(A), bool)
        q = (haut[g, -1] + sous[g, -1]) / 2 + _unite(haut[g, -1] * (1, 1, 0)) * 0.003 * H
        if d < 2:
            for bout, s in ((0, 1), (-1, -1)):
                u = _unite((q[bout] * (1, 1, 0))[None])[0]
                tg = _unite((q[bout] - q[bout + s])[None])[0]
                x = np.array([q[bout] + tg * 0.012 * H + (0, 0, 0.006 * H), q[bout] + tg * 0.020 * H + (0, 0, 0.020 * H) - u * 0.004 * H, q[bout] + tg * 0.013 * H + (0, 0, 0.032 * H) - u * 0.010 * H])
                q = np.vstack([x[::-1], q]) if s > 0 else np.vstack([q, x])
        ray = np.full(len(q), 0.0125 * H)
        if d < 2:
            ray[[0, -1]] = 0.006 * H
        ourlet(self.m, q, ray, "Cuivre", d, ferme=d == 3, c=(0.55, 0.15, 0.82, 0), haut=(0, 0, 1))
        if d == 0:                                          # dessous, les queues de rivets
            for k in range(LAMES):
                self.rive(FRONT + (k + 0.5) * PAS, 0.0, 0.009, "Fer", 0.4, 0.475, (0, 0, 1))

    # ---- le masque et la nuque ------------------------------------------------------------------------------------------------------------------
    def masque(self):
        d, H, r = self.d, self.H, self.r
        L = 1.50
        n = (124, 48, 18, 8)[d]
        x = np.linspace(-L, L, n + 1)
        if d < 3:
            x = np.unique(np.concatenate([x[np.abs(np.abs(x) - FENTE_A) > 0.6 * L / n], [-FENTE_A, FENTE_A]]))
        if d == 0:
            x = np.unique(np.concatenate([x[np.abs(x - MANQUE) > MANQUE_L * 1.12], MANQUE + MANQUE_L * np.linspace(-1.06, 1.06, 31)]))
        A = FRONT + x
        haut = lambda a, s: ((lambda z: (_r_masque(a, z), z))(_fente(a)[1] * (1 - s) + 0.318 * s))
        bas = lambda a, s: ((lambda z: (_r_masque(a, z), z))(_bas_masque(a) * (1 - s) + _fente(a)[0] * s))
        suie = lambda a, z: 0.95 * np.exp(-np.clip(z - _fente(a)[1], 0, None) / 0.050) * lisse(np.abs(_autour(a)), 1.25, 0.6)
        n_ = lambda a, z, g: volume(np.column_stack([np.cos(a), np.sin(a), z * 2]) * 2.7, 0.30, 3, g)
        creux_h = lambda a, s: np.maximum(suie(a, haut(a, s)[1]), 0.5 * lisse(haut(a, s)[1], 0.25, 0.31))
        use_h = lambda a, s: 0.9 * lisse(np.abs(_autour(a)), L - 0.05, L) + 0.75 * lisse(np.abs(_autour(a)), 0.10, 0.0) * (0.55 + n_(a, s, 81))

        def creux_b(a, s):
            z = bas(a, s)[1]
            g = 0.80 * np.exp(-np.clip(_fente(a)[0] - z, 0, None) / 0.020) + 0.45 * lisse(s, 0.12, 0.0)
            for x0, l, f in ((-0.95, 0.16, 0.9), (-0.28, 0.10, 0.6), (0.36, 0.22, 0.9), (1.02, 0.13, 0.7)):       # l'eau sort par la fente et pleure sur les joues
                g = np.maximum(g, f * np.exp(-((_autour(a) - x0 - 0.02 * np.sin(z * 30)) / 0.036) ** 2) * np.exp(-np.clip(_fente(a)[0] - z, 0, None) / l))
            return g
        use_b = lambda a, s: 0.9 * lisse(np.abs(_autour(a)), L - 0.05, L) + 0.85 * lisse(np.abs(_autour(a)), 0.085, 0.01) * (0.55 + n_(a, s, 82)) + lisse(s, 0.07, 0.0) * (0.55 + 0.8 * n_(a, s, 83))
        S1, S2 = np.linspace(0, 1, (18, 7, 3, 2)[d]), np.linspace(0, 1, (36, 13, 5, 3)[d])
        devant = (self.pose_nappe(A, S1, haut, "Laque", 0.44, creux_h, use_h, grain=0.0030, cle=51),
                  self.pose_nappe(A, S2, bas, "Laque", 0.44, creux_b, use_b, grain=0.0030, cle=51))
        if d < 3:                                           # l'envers, noir de suie
            e = 0.010                                       # assez mince pour finir dans le jonc du bord, et non contre lui
            for f, S, X in zip((haut, bas), (S1, S2), devant):
                Y = self.pose_nappe(A[::2] if d < 2 and len(A) % 2 else A, 0.018 * (f is bas) + (1 - 0.018 * (f is bas)) * (S[::2] if len(S) % 2 else np.linspace(0, 1, max(3, len(S) // 2))), lambda a, s, f=f: ((lambda q: (q[0] - e, q[1]))(f(a, s))), "Fer", 0.12, 1.0, 0.0, vers=-1)
                self.borde(X, Y, "gd")
        # la fente : un ourlet de cuivre noirci en haut, poli en bas
        k = (72, 30, 12, 6)[d]
        b = FRONT + np.linspace(-FENTE_A, FENTE_A, k + 1)
        zb, zh = _fente(b)
        z = np.concatenate([zh, zb[::-1][1:-1]])
        a = np.concatenate([b, b[::-1][1:-1]])
        q = self.V(a, _r_masque(a, z) + 0.001, z)
        if self.coups:
            q = frappe(q, self.coups)[0]
        su = np.concatenate([np.full(len(b), 0.75), np.full(len(b) - 2, 0.10)])
        cc = lambda l, an: np.stack([np.full((len(l), len(an)), 0.55), np.broadcast_to(np.append(su, su[0])[:, None], (len(l), len(an))), np.broadcast_to((0.90 - 0.75 * np.append(su, su[0]))[:, None], (len(l), len(an))), np.zeros((len(l), len(an)))], -1)
        balayage(self.m, q, 0.0130 * H, "Cuivre", cotes=(9, 6, 4, 3)[d], ferme=True, c=cc)
        # les bords du masque
        z = _bas_masque(A)
        q = self.V(A, _r_masque(A, z) - 0.004, z)
        q = frappe(q, self.coups)[0] if self.coups else q
        if d < 2:                                           # le jonc s'arrête là où le morceau est parti ; la tranche cassée reste nue
            for g in (x < MANQUE - 0.94 * MANQUE_L, x > MANQUE + 0.94 * MANQUE_L):
                ourlet(self.m, q[g], 0.0115 * H, "Fer", d, c=(0.45, 0.2, 0.85, 0), haut=(0, 0, 1))
            g = np.abs(x - MANQUE) <= 1.02 * MANQUE_L
            a, k = q[g] + _unite(q[g] * (1, 1, 0)) * 0.004 * H, int(g.sum())
            b_ = a - _unite(a * (1, 1, 0)) * 0.017 * H
            i = np.arange(k - 1)
            t = np.concatenate([np.stack([i, i + 1, i + k + 1], 1), np.stack([i, i + k + 1, i + k], 1)])
            N = np.tile((0, 0, -1.0), (2 * k, 1))
            self.m.ajoute(np.vstack([a, b_]), accorde(np.vstack([a, b_]), t, N), np.vstack([a, b_])[:, :2], "Fer", n=N, c=np.tile((0.5, 0.15, 0.9, 0), (2 * k, 1)))
        else:
            ourlet(self.m, q, 0.0115 * H, "Fer", d, c=(0.45, 0.2, 0.85, 0), haut=(0, 0, 1))
        if d < 2:
            for s in (-1, 1):
                a = np.full(12, FRONT + s * L)
                z = np.linspace(_bas_masque(a[:1])[0], 0.300, 12)
                ourlet(self.m, self.V(a, _r_masque(a, z) - 0.002, z), 0.0085 * H, "Fer", d, c=(0.45, 0.2, 0.85, 0), haut=(1, 0, 0))
            self.arete_de_nez()
            self.souffles()

    def arete_de_nez(self):
        """Sous la fente, une étrave de cuivre rivée ; au-dessus, elle rejoint la crête."""
        H, d = self.H, self.d
        for z0, z1 in ((-0.285, FENTE_Z - FENTE_H - 0.004), (FENTE_Z + FENTE_H + 0.004, 0.300)):
            z = np.linspace(z0, z1, 12 if d == 0 else 6)
            a = np.full(len(z), FRONT)
            q = self.V(a, _r_masque(a, z) + 0.002, z)
            w = 0.017 + 0.012 * np.cos(np.linspace(-np.pi, np.pi, len(z))) ** 2 * (np.abs(np.linspace(-1, 1, len(z))) > 0.5)
            balayage(self.m, q, np.column_stack([w * H, np.full(len(z), 0.0095 * H)]), "Cuivre", cotes=(8, 6)[d], haut=(1, 0, 0), c=(0.55, 0.15, 0.72, 0))
        if d == 0:
            for z in (-0.262, -0.140, 0.262):
                self.rive(FRONT, z, 0.0085, "Fer")

    def souffles(self):
        """Treize trous pour respirer, joue droite : trois vagues qui se décalent, la marque des ancriers. La braise se voit à travers."""
        H, r = self.H, alea("souffles")
        for j, n in enumerate((5, 4, 4)):
            for i in range(n):
                x = 0.34 + 0.155 * i + 0.075 * (j % 2) + 0.02 * j
                z = -0.068 - 0.052 * j + 0.0085 * np.sin(1.35 * i + 1.7 * j)
                a = FRONT + x
                o = self.V(np.array([a]), np.array([0.9]), np.array([z]))[0]
                q = touche(self.m, o, (-np.cos(a), -np.sin(a), 0), ("Laque",), 2 * H)
                if q is None:
                    continue
                M = np.eye(4)
                M[:3, :3], M[:3, 3] = base(q[1], (0, 0, 1)), q[0]
                un = Maille()
                t = np.linspace(0, 2 * np.pi, (12, 7)[self.d], endpoint=False)
                p = np.column_stack([np.cos(t), np.sin(t), 0 * t]) * 0.0102 * H + (0, 0, 0.0008 * H)
                un.ajoute(np.vstack([p, [0, 0, 0.0008 * H]]), [(i_, (i_ + 1) % len(t), len(t)) for i_ in range(len(t))], np.vstack([p, [0, 0, 0]])[:, :2] + r.uniform(0, 3, 2), "Braise",
                          n=np.tile((0, 0, 1.0), (len(t) + 1, 1)), c=np.vstack([np.tile((0.5, 1, 0, 0.0), (len(t), 1)), [(0.5, 1, 0, (0.95, 0.55, 0.30)[j])]]))
                anneau(un, (0, 0, 0.0010 * H), (0, 0, 1), 0.0118 * H, 0.0034 * H, self.d + (self.d == 0), "Cuivre", (0.6, 0.2, 0.9, 0))
                self.m.joint(un, M)

    def nuque(self):
        """Trois lames qui se recouvrent, comme la queue d'une langouste."""
        d, H = self.d, self.H
        x = np.linspace(1.56, 2 * np.pi - 1.56, (64, 26, 10, 5)[d] + 1)
        for i, (z1, z0, r1, r0) in enumerate(((0.318, 0.108, 0.386, 0.402), (0.142, -0.072, 0.379, 0.400), (-0.034, -0.262, 0.372, 0.408))):
            f = lambda a, s, z1=z1, z0=z0, r1=r1, r0=r0: ((lambda z: (r1 + (r0 - r1) * (1 - s) ** 2, z))(z0 + (z1 - z0) * s - 0.022 * np.cos(_autour(a) - np.pi) * (1 - s)))
            n_ = lambda a, s, i=i: volume(np.column_stack([np.cos(a), np.sin(a), s]) * 2.7, 0.30, 3, 90 + i)
            S = np.linspace(0, 1, (12, 6, 3, 2)[d])
            P = self.pose_nappe(FRONT + x, S, f, "Laque", (0.40, 0.55, 0.47)[i], lambda a, s: 0.75 * lisse(s, 0.80, 0.95) + 0.3 * lisse(s, 0.0, 0.1) * lisse(s, 0.3, 0.1), lambda a, s: lisse(s, 0.16, 0.02) * (0.6 + 0.9 * n_(a, s)), grain=0.0030, cle=55 + i)
            if d < 3:
                Y = self.pose_nappe((FRONT + x)[::2] if len(x) % 2 else FRONT + x, S[::2] if len(S) % 2 else S, lambda a, s, f=f: ((lambda q: (q[0] - 0.010, q[1]))(f(a, s))), "Fer", 0.15, 1.0, 0.0, vers=-1)
                self.borde(P, Y, "gdh")
            ourlet(self.m, P[:, 0], 0.0082 * H, "Cuivre", d, c=(0.55, 0.15, 0.85, 0), haut=(0, 0, 1))
            if d == 0:
                for u in np.linspace(1.74, 2 * np.pi - 1.74, 7):
                    self.rive(FRONT + u, z0 + 0.055 - 0.022 * np.cos(u - np.pi), 0.0078, "Cuivre", 0.6)

    def tempes(self):
        """Les deux pivots du masque : des berniques de cuivre, avec leur boulon."""
        H, d = self.H, self.d
        for s in (-1, 1):
            un = Maille()
            n = (39, 26, 13, 6)[d]
            tournage(un, np.array([(0.064, -0.012), (0.0655, 0.004), (0.058, 0.012), (0.038, 0.025), (0.020, 0.031), (0.0, 0.033)]) * H, "Cuivre", cotes=n, section=(lambda a: 1 + 0.045 * np.cos(13 * a)) if d < 3 else None, vif=1.1, c=(0.55, 0.20, 0.72, 0))
            if d < 2:
                clou(un, (0, 0, 0.0318 * H), (0, 0, 1), 0.017 * H, d, "Fer", 0.5)
            M = np.eye(4)
            M[:3, :3], M[:3, 3] = base((s, 0, 0.02), (0, 0, 1)), self.V(np.array([0.0]), np.array([0.392 * s]), np.array([0.205]))[0]
            self.m.joint(un, M)

    # ---- dedans ---------------------------------------------------------------------------------------------------------------------------------------
    def dedans(self):
        d, H = self.d, self.H
        lobes = 8
        n = (lobes * 8, lobes * 4, 12, 6)[d]
        A = np.linspace(0, 2 * np.pi, n + 1)
        pique = lambda a: np.abs(np.sin(lobes / 2 * a)) ** 0.6 if d < 2 else np.ones(np.shape(a))
        f = lambda a, s: ((lambda q: (q[0] * (0.955 + 0.045 * pique(a)), q[1] + 0.012 * pique(a) * np.sin(np.pi * s)))(_CUIR(s)))
        self.pose_nappe(A, np.linspace(0, 1, (12, 6, 4, 3)[d]), f, "Cuir", 0.40, lambda a, s: 0.35 + 0.60 * (pique(a) < 0.45) + 0.2 * s, lambda a, s: 0.45 * lisse(pique(a), 0.85, 1.0) * lisse(s, 0.6, 0.2), vers=-1, ferme=True, bosses=False)
        # le tour de cou de cuir, du bas des lames au bandeau
        x = np.linspace(1.42, 2 * np.pi - 1.42, (36, 16, 8, 4)[d] + 1)
        g = lambda a, s: (np.interp(s, [0, 0.35, 1], [0.322, 0.346, 0.346]) + 0.004 * np.sin(20 * a) * (d == 0), -0.232 + 0.530 * s)
        S = np.unique(np.append(np.linspace(0, 1, (10, 5, 3, 2)[d]), 0.35))      # les mêmes points des deux côtés, sinon l'endroit passe à travers l'envers
        Y = self.pose_nappe(FRONT + x, S, g, "Cuir", 0.35, lambda a, s: 0.75 - 0.3 * np.sin(10 * a) ** 2, 0.1, vers=-1, bosses=False)
        X = self.pose_nappe(FRONT + x, S, lambda a, s: ((lambda q: (q[0] + 0.004, q[1]))(g(a, s))), "Cuir", 0.35, 0.8, 0.0, vers=1, bosses=False)      # vu par les fentes des tempes
        self.borde(X, Y, "gdh", "Cuir", (0.45, 0.35, 0.50, 0))
        if d < 3:
            q = self.V(FRONT + x, 0 * x + 0.324, 0 * x - 0.232)
            ourlet(self.m, q, 0.0100 * H, "Cuir", d, c=(0.45, 0.2, 0.55, 0), haut=(0, 0, 1))
        self.braise()

    def braise(self):
        """Le mur de braise, à vingt centimètres derrière la fente : des boulets tassés contre une plaque, une grille basse les retient."""
        H, d, r = self.H, self.d, alea("braise_casque")
        L, R, z0, z1 = 1.18, 0.272, -0.030, 0.172
        a = FRONT + np.linspace(-L - 0.06, L + 0.06, (30, 14, 8, 5)[d])
        fond = lambda a, s: (0 * a + R - 0.036, z0 - 0.012 + (z1 - z0 + 0.030) * s)
        plaque = self.pose_nappe(a, np.linspace(0, 1, 3), fond, "Fer", 0.10, 1.0, 0.0, bosses=False)
        self.borde(plaque, self.pose_nappe(a, np.linspace(0, 1, 3), lambda a, s: ((lambda q: (q[0] - 0.008, q[1]))(fond(a, s))), "Fer", 0.10, 1.0, 0.0, vers=-1, bosses=False), "gdbh", c=(0.15, 0.8, 0.2, 0))
        chaud = lambda x, h: np.clip((1 - np.abs(x / (L + 0.10)) ** 2.2), 0, 1) * (0.45 + 0.75 * (1 - h) ** 0.7)
        # le lit : une surface qui couve, derrière et entre les boulets
        A, S = FRONT + np.linspace(-L, L, (76, 34, 14, 8)[d] + 1), np.linspace(0, 1, (13, 7, 4, 3)[d])
        aa, ss = (q.ravel() for q in np.meshgrid(A, S, indexing="ij"))
        rr = R - 0.012 + 0.018 * (1 - ss) + 0.010 * volume(np.column_stack([aa * 9, ss * 5, 0 * aa]), 1.0, 2, 5)
        P = self.V(aa, rr, z0 + (z1 - z0) * ss * (0.86 + 0.14 * np.cos(9 * aa) * np.cos(4 * aa)))
        k = volume(np.column_stack([aa * 9, ss * 5, 0 * aa]), 0.55, 3, 6)
        vif = chaud(_autour(aa), ss) * np.clip(0.75 + 1.1 * k, 0.12, 1.15)
        nappe(self.m, P, len(A), len(S), "Braise", np.column_stack([0 * aa + 0.5, 0 * aa, 0 * aa, np.clip(vif, 0, 1)]), (0, 0, (0.07 - 1) * H), tuile=1.0)
        self.borde(P.reshape(len(A), len(S), 3), plaque, "gdbh", c=(0.15, 0.9, 0.1, 0))      # le bac : la tôle revient devant les braises
        UV = []
        if d < 2:
            boule, faces = _boulet(1 if d == 0 else 0)
            pas = 0.047 if d == 0 else 0.085
            N, T, C, Q, base_ = [], [], [], [], 0
            for j in range(4 if d == 0 else 2):
                h = (j + 0.45) / (4 if d == 0 else 2) * (0.88 if d == 0 else 0.75)
                m_ = int(2 * L * R / pas)
                for i in range(m_):
                    x = -L + (i + 0.5 * (j % 2) + r.uniform(0.2, 0.8)) / m_ * 2 * L
                    if abs(x) > L or r.uniform() < 0.10:
                        continue
                    t = r.uniform(0.62, 1.12) * pas * 0.62 * (1.15 - 0.3 * h)
                    c = np.array([(R + 0.020 * (1 - h) + r.uniform(-0.005, 0.008)) * np.cos(FRONT + x), (R + 0.020 * (1 - h)) * np.sin(FRONT + x), z0 + (z1 - z0) * h - 1.0 + r.uniform(-0.006, 0.006)])
                    g = boule @ np.linalg.qr(r.normal(0, 1, (3, 3)))[0]
                    f = 1 + 0.42 * volume(g + r.uniform(0, 40, 3), 0.9, 2, 3)
                    p = g * f[:, None] * t * r.uniform(0.80, 1.2, 3)
                    dehors = np.array([np.cos(FRONT + x), np.sin(FRONT + x), 0.25])
                    croute = lisse(volume(g * 2.2 + 7.7 * i + j, 0.9, 2, 11), 0.10, -0.22)      # la croûte noire, fendue : la chaleur sort par les fentes
                    ombre = np.clip(0.75 - 0.55 * (g @ dehors) - 0.30 * g[:, 2], 0.10, 1.0)
                    Q.append((c + p) * self.H); N.append(g); T.append(faces + base_)
                    UV.append(np.column_stack([p @ (-np.sin(FRONT + x), np.cos(FRONT + x), 0), p[:, 2]]) * self.H + r.uniform(0, 3, 2))
                    C.append(np.column_stack([0 * ombre + 0.5, 0 * ombre, 0 * ombre, np.clip(chaud(x, h) * (0.12 + 0.75 * croute) * (0.20 + 1.0 * ombre), 0.0, 1)]))
                    base_ += len(g)
            Q, N, T, C = np.concatenate(Q), np.concatenate(N), np.concatenate(T), np.concatenate(C)
            T = accorde(Q, T, N)
            self.m.ajoute(Q, T, np.concatenate(UV), "Braise", n=normales(Q, T), c=C)
        # la grille : deux barres couchées, cinq montants, sous la ligne de la fente
        fer = (0.30, 0.55, 0.35, 0)
        for z, rr, e in ((z0 - 0.004, R + 0.044, 0.0085), (z0 + 0.034, R + 0.050, 0.0065)) if d < 3 else ():
            b = FRONT + np.linspace(-L - 0.05, L + 0.05, (34, 14, 6)[d])
            balayage(self.m, self.V(b, 0 * b + rr, 0 * b + z), e * H, "Fer", cotes=(7, 5, 3)[d], c=fer)
        if d < 2:
            for x in np.linspace(-L, L, 7):
                b = FRONT + x
                p = [(R - 0.034, z0 - 0.010), (R + 0.010, z0 - 0.016), (R + 0.046, z0 - 0.006), (R + 0.052, z0 + 0.044)]
                balayage(self.m, courbe(self.V(np.full(4, b), np.array([q[0] for q in p]), np.array([q[1] for q in p])), (9, 5)[d]), 0.0062 * H, "Fer", cotes=(6, 4)[d], c=fer)
            for s in (-1, 1):                               # deux pattes la tiennent au masque
                b = FRONT + s * (L + 0.03)
                r_ = float(_r_masque(np.array([b]), np.array([z1 + 0.012]))[0])
                balayage(self.m, courbe(self.V(np.array([b, b, b, b]), np.array([R - 0.038, 0.300, r_ - 0.030, r_ - 0.0085]), np.array([z1 - 0.01, z1 + 0.02, z1 + 0.014, z1 + 0.012])), 7), 0.0075 * H, "Fer", cotes=(6, 4)[d], c=fer)

    # ---- la crête, le sommet, les sangles ---------------------------------------------------------------------------------------------------------------
    def crete(self):
        """Une nervure d'avant en arrière ; deux cercles serrés, un à l'écart."""
        H, d = self.H, self.d
        n = (70, 26, 10, 6)[d]
        t = np.linspace(0.085, 0.915, n)
        r1, z1 = _COIFFE(t)
        av = self.V(np.full(n, FRONT), r1 + 0.030, z1)
        ar = self.V(np.full(n, FRONT + np.pi), r1 + 0.012 + E_LAME, z1)
        haut = self.V(np.array([FRONT, FRONT, FRONT]), np.array([0.050, 0.0, -0.050]), np.array([0.958, 0.966, 0.958]))
        q = np.vstack([av, haut, ar[::-1]])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        s /= s[-1]
        cercles = (0.092, 0.118, 0.176, 0.824, 0.882, 0.908)
        if d < 2:                                           # des rangs serrés là où un cercle étrangle la crête
            profil = np.array([-0.0088, -0.0074, -0.0062, -0.0030, 0.0030, 0.0062, 0.0074, 0.0088])
            x = np.unique(np.concatenate([np.linspace(0, 1, (110, 44)[d]), *[c + profil for c in cercles]]))
            q = np.stack([np.interp(x, s, q[:, i]) for i in range(3)], 1)
            s = x
        ht = np.interp(s, [0, 0.05, 0.30, 0.7, 0.95, 1], [0.016, 0.044, 0.040, 0.032, 0.030, 0.012])
        lg = np.interp(s, [0, 0.04, 0.5, 0.96, 1], [0.030, 0.0205, 0.0185, 0.0195, 0.024])
        if d < 2:
            b = sum(np.interp(np.abs(s - c), [0.0060, 0.0076], [1.0, 0.0]) for c in cercles)
            ht, lg = ht * (1 + 0.14 * b), lg * (1 + 0.40 * b)
        sec = lambda a: 1 / np.maximum(np.abs(np.cos(a)) + 0.75 * np.abs(np.sin(a)), 0.80)      # dos en arête adoucie
        balayage(self.m, q, np.column_stack([lg, ht]) * H, "Cuivre", cotes=(12, 8, 5, 4)[d], haut=(1, 0, 0), section=sec, c=(0.58, 0.12, 0.74, 0))
        if d < 2:
            self.rive(FRONT, 0.345, 0.012, "Fer")

    def sommet(self):
        H, d = self.H, self.d
        n = (39, 20, 10, 6)[d]
        tournage(self.m, (np.array([(0.110, 0.884), (0.1125, 0.900), (0.116, 0.910), (0.104, 0.926), (0.078, 0.948), (0.052, 0.960), (0.044, 0.974), (0.046, 0.984), (0.030, 0.990), (0.0, 0.991)]) - (0, 1.0)) * H, "Cuivre", cotes=n, vif=0.9, c=(0.58, 0.15, 0.70, 0),
                 section=(lambda a: 1 + 0.030 * np.cos(LAMES * a)) if d < 2 else None)
        if d == 0:
            for k in range(6):
                a = FRONT + np.pi * (k + 0.5) / 3
                q = touche(self.m, self.V(np.array([a]), np.array([0.088]), np.array([1.10]))[0], (0, 0, -1), ("Cuivre",), H)
                if q is not None:
                    clou(self.m, q[0], q[1], 0.0095 * H, 0, "Fer")
        self.m.joint(maillon(0.20 * H, 0.020 * H, d, matiere="Cuivre", large=0.9), pose(0, 0, -0.045 * H + 0.03))

    def sangles(self):
        if self.d > 2:
            return
        H = self.H
        gauche = [(0.408, -0.012, 0.150), (0.416, -0.018, 0.040), (0.420, -0.024, -0.120), (0.408, -0.030, -0.300), (0.392, -0.022, -0.470), (0.398, -0.012, -0.630)]
        droite = [(0.408, -0.012, 0.150), (0.418, -0.020, 0.030), (0.424, -0.030, -0.130), (0.412, -0.044, -0.270), (0.398, -0.062, -0.385)]
        for s, bout in ((-1, gauche), (1, droite)):
            q = courbe([(s * x * H, y * H, (z - 1.0) * H) for x, y, z in bout], (46, 20, 7)[self.d] if s < 0 else (32, 14, 5)[self.d])
            sangle(self.m, q, 0.066 * H, 0.0105 * H, (s, 0, 0), self.d, trous=(0.60, 0.665, 0.73, 0.795, 0.86) if s < 0 else (0.80,), boucle=s < 0, ronge=s > 0, graine=5 + s)
            if self.d < 2:                                  # la patte de cuivre qui la tient, deux rivets
                boite(self.m, (0.012 * H, 0.080 * H, 0.062 * H), "Cuivre", o=q[0] + (s * 0.006 * H, 0, -0.018 * H), biseau=0.004 * H, d=self.d, ton=0.55)
                for y in (-0.024, 0.024):
                    clou(self.m, q[0] + (s * 0.0118 * H, y * H, -0.018 * H), (s, 0, 0), 0.0095 * H, self.d, "Fer")

    def coquillages(self):
        """Il est resté longtemps sous l'eau : des berniques sur le bord, derrière, là où personne n'a frotté."""
        if self.d > 1:
            return
        H, r = self.H, alea("coquillages_casque")
        for _ in range(26 if self.d == 0 else 9):
            a, x = FRONT + np.pi + r.normal(0, 0.55), r.uniform(0.475, 0.635)
            q = touche(self.m, self.V(np.array([a]), np.array([x]), np.array([0.62]))[0], (0, 0, -1), ("Laque",), H)
            if q is None:
                continue
            bernique(self.m, q[0], q[1], H * r.uniform(0.009, 0.022), r, self.d)


def _boulet(n):
    """Un icosaèdre, coupé en plus petits triangles : de quoi modeler un boulet de braise."""
    f = (1 + 5 ** 0.5) / 2
    p = [(-1, f, 0), (1, f, 0), (-1, -f, 0), (1, -f, 0), (0, -1, f), (0, 1, f), (0, -1, -f), (0, 1, -f), (f, 0, -1), (f, 0, 1), (-f, 0, -1), (-f, 0, 1)]
    t = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    p = [np.array(x) / np.linalg.norm(x) for x in p]
    for _ in range(n):
        milieu, neuf = {}, []

        def au_milieu(i, j):
            c = (min(i, j), max(i, j))
            if c not in milieu:
                q = p[i] + p[j]
                milieu[c] = len(p)
                p.append(q / np.linalg.norm(q))
            return milieu[c]
        for i, j, k in t:
            a, b, c = au_milieu(i, j), au_milieu(j, k), au_milieu(k, i)
            neuf += [(i, a, c), (j, b, a), (k, c, b), (a, b, c)]
        t = neuf
    return np.array(p), np.array(t)


def sangle(m, q, large, epais, dehors, d=0, trous=(), boucle=False, ronge=False, graine=0):
    """Une sangle de cuir : une vraie épaisseur, deux coutures, des trous usés. `dehors` : le côté qu'on voit."""
    r = alea("sangle", graine)
    q = np.asarray(q, float)
    n = len(q)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    L = s[-1]
    tg = _unite(np.gradient(q, axis=0))
    w = _unite(np.asarray(dehors, float) - tg * (tg @ np.asarray(dehors, float))[:, None])     # épaisseur
    u = np.cross(tg, w)                                     # largeur
    tors = 0.10 * np.sin(2.6 * s / L + graine)
    u, w = u * np.cos(tors)[:, None] + w * np.sin(tors)[:, None], w * np.cos(tors)[:, None] - u * np.sin(tors)[:, None]
    lg = np.full(n, large / 2) * (1 + 0.030 * np.sin(9 * s / L + graine) * (d == 0))
    if ronge:                                               # le bout a été rongé : il s'amincit et se fend
        lg = lg * (1 - 0.28 * lisse(s / L, 0.86, 1.0))
    b, e = min(0.30 * epais, 0.006) if d < 2 else 0.0, epais / 2
    if d < 2:
        x = lambda l: [(-l + b, e), (0.0, e * 1.12), (l - b, e), (l, e - b), (l, -e + b), (l - b, -e), (0.0, -e * 1.05), (-l + b, -e), (-l, -e + b), (-l, e - b)]
    else:
        x = lambda l: [(-l, e), (l, e), (l, -e), (-l, -e)]
    prof = np.array([x(l) for l in lg])                     # n x k x 2
    k = prof.shape[1]
    P = q[:, None] + u[:, None] * prof[..., :1] + w[:, None] * prof[..., 1:]
    # quatre faces à arêtes franches : dessus, tranche, dessous, tranche
    faces = ((0, 1, 2), (2, 3, 4, 5), (5, 6, 7), (7, 8, 9, 0)) if d < 2 else ((0, 1), (1, 2), (2, 3), (3, 0))
    axe = q.mean(0)
    for f in faces:
        X = P[:, list(f)]
        i = (np.arange(n - 1)[:, None] * len(f) + np.arange(len(f) - 1)).ravel()
        t = np.concatenate([np.stack([i, i + len(f), i + len(f) + 1], 1), np.stack([i, i + len(f) + 1, i + 1], 1)])
        pl = X.reshape(-1, 3)
        centre = np.repeat(q, len(f), 0)
        nn = _unite(pl - centre)
        cote = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X[0], axis=0), axis=1))])
        dessus = len(f) == 3 if d < 2 else f in ((0, 1), (2, 3))
        t = accorde(pl, t, nn)
        c = np.zeros((n, len(f), 4))
        c[..., 0] = 0.46
        c[..., 1] = 0.12 if dessus else 0.45
        c[..., 2] = (0.55 if not dessus else 0.12)
        if dessus and d < 2:
            c[:, [0, -1], 2] = 0.55
        c[..., 1] = np.maximum(c[..., 1], 0.6 * lisse(s / L, 0.9, 1.0)[:, None] * ronge)
        m.ajoute(pl, t, np.stack([np.broadcast_to(cote, (n, len(f))), np.broadcast_to(s[:, None], (n, len(f)))], -1).reshape(-1, 2) / 0.5, "Cuir", n=normales(pl, t), c=c.reshape(-1, 4))
    for i, g in ((0, -1), (n - 1, 1)):                      # les deux bouts
        z = P[i]
        o = z.mean(0)
        tri = accorde(np.vstack([z, o]), [(j, (j + 1) % k, k) for j in range(k)], np.tile(tg[i] * g, (k + 1, 1)))
        m.ajoute(np.vstack([z, o]), tri, np.vstack([prof[i], [(0, 0)]]) / 0.5, "Cuir", n=np.tile(tg[i] * g, (k + 1, 1)), c=np.tile((0.7, 0.3, 0.7, 0), (k + 1, 1)))
    lit = lambda v: (np.array([np.interp(v * L, s, q[:, j]) for j in range(3)]), *(_unite(np.array([np.interp(v * L, s, a[:, j]) for j in range(3)])[None])[0] for a in (tg, u, w)))
    if d == 0:                                              # les coutures : un point tous les trois centimètres, de chaque côté, sur les deux faces
        pas = max(0.030, large * 0.20)
        pts = np.arange(pas, L * (0.93 if ronge else 0.985), pas)
        Q, T, N, bb = [], [], [], 0
        for v in pts:
            if r.uniform() < 0.05:
                continue
            o, t_, u_, w_ = lit(v / L)
            for a in (-1, 1):
                for f in (-1, 1):
                    c = o + u_ * a * (np.interp(v, s, lg) - 0.16 * large) + w_ * f * epais * 0.51
                    l, h, e_ = pas * 0.31, large * 0.020, epais * 0.13
                    z = np.array([c - t_ * l, c - t_ * l * 0.3 + u_ * h + w_ * f * e_, c - t_ * l * 0.3 - u_ * h + w_ * f * e_, c + t_ * l * 0.5 + u_ * h + w_ * f * e_, c + t_ * l * 0.5 - u_ * h + w_ * f * e_, c + t_ * l])
                    Q.append(z); N.append(np.tile(w_ * f, (6, 1))); T.append(np.array([(0, 1, 2), (1, 3, 4), (1, 4, 2), (3, 5, 4)]) + bb)
                    bb += 6
        Q, N, T = np.concatenate(Q), np.concatenate(N), np.concatenate(T)
        m.ajoute(Q, accorde(Q, T, N), Q[:, :2] * 2 + (0, 0.75), "Chanvre", n=N, c=np.tile((0.75, 0.05, 0.5, 0), (len(Q), 1)))
    if d < 2:
        for v in trous:                                     # chaque trou : un œillet de cuivre de chaque côté, le noir dedans
            o, t_, u_, w_ = lit(v)
            for f in (-1, 1):
                c, ray = o + w_ * f * epais * 0.56, large * 0.085
                a = np.linspace(0, 2 * np.pi, (12, 7)[d], endpoint=False)
                z = c + w_ * f * epais * 0.02 + np.outer(np.cos(a), u_) * ray + np.outer(np.sin(a), t_) * ray * 1.25
                tri = accorde(np.vstack([z, c]), [(j, (j + 1) % len(a), len(a)) for j in range(len(a))], np.tile(w_ * f, (len(a) + 1, 1)))
                m.ajoute(np.vstack([z, c]), tri, np.zeros((len(a) + 1, 2)), "Fer", n=np.tile(w_ * f, (len(a) + 1, 1)), c=np.tile((0.0, 1.0, 0, 0), (len(a) + 1, 1)))
                e_ = c + np.outer(np.cos(a), u_) * ray * 1.15 + np.outer(np.sin(a), t_) * ray * 1.40
                balayage(m, e_, large * 0.022, "Cuivre", cotes=(6, 4)[d], ferme=True, c=(0.6, 0.15, 0.88, 0))
    if boucle:                                              # la boucle, au bout : un cadre, un ardillon, un passant
        o, t_, u_, w_ = lit(1.0)
        l, h = large * 0.72, large * 0.62
        z = np.array([(-l, -0.10), (-l, 0.75), (-l * 0.7, 1.0), (l * 0.7, 1.0), (l, 0.75), (l, -0.10), (l * 0.7, -0.28), (-l * 0.7, -0.28)])
        p = np.array([o + u_ * a + t_ * b * h for a, b in z])
        p = np.vstack([(p[i] * (1 - f) + p[(i + 1) % 8] * f)[None] for i in range(8) for f in ((0, 0.5) if d == 0 else (0,))])
        balayage(m, p, large * 0.058, "Cuivre", cotes=(8, 6, 4)[d], ferme=True, haut=w_, c=(0.6, 0.12, 0.85, 0))
        if d < 2:
            balayage(m, courbe([o - t_ * h * 0.02 + w_ * epais * 0.6, o + t_ * h * 0.35 + w_ * epais * 1.3, o + t_ * h * 0.85 + w_ * large * 0.075, o + t_ * h * 1.06 + w_ * large * 0.055], 8), np.linspace(large * 0.042, large * 0.026, 8), "Fer", cotes=(7, 5)[d], c=(0.5, 0.15, 0.8, 0))
            o, t_, u_, w_ = lit(0.925)
            la, lb = large * 0.542, epais * 0.58 + large * 0.022      # il serre : un passant qui bâille ne tient rien
            p = np.array([o + u_ * a + w_ * b for a, b in ((-la, -lb), (-la, lb), (la, lb), (la, -lb))])
            p = np.vstack([(p[i] * (1 - f) + p[(i + 1) % 4] * f)[None] for i in range(4) for f in (0.04, 0.5, 0.96)])
            balayage(m, p, np.tile((large * 0.085, large * 0.022), (len(p), 1)), "Cuir", cotes=6, ferme=True, haut=t_, c=(0.4, 0.3, 0.5, 0))
    if ronge and d == 0:
        o, t_, u_, w_ = lit(1.0)
        k = 20
        dep = o + np.outer(r.uniform(-0.85, 0.85, k) * lg[-1], u_) + np.outer(r.uniform(-0.8, 0.8, k) * e, w_) - t_ * epais * 0.3
        sens = _unite(t_ + 0.35 * r.normal(0, 1, (k, 3)))
        brins(m, dep, sens, r.uniform(0.10, 0.42, k) * large, r.uniform(0.016, 0.060, k) * large, "Cuir", (0.0, 0.1, 0.4), 0, 0.5, (0.55, 0.2, 0.4, 0), 3, 0.5)
    return m


def casque_geant(h=1.7, d=0):
    """Le casque complet. `h` : hauteur de la coiffe et du bord ; avec le masque il descend à 1,31 `h`."""
    f = Forge(h, d)
    f.coiffe()
    f.rivets()
    f.bord()
    f.bandeau()
    f.masque()
    f.nuque()
    f.tempes()
    f.dedans()
    f.crete()
    f.sommet()
    f.sangles()
    f.coquillages()
    return f.m
