"""Sangles et boucles : ce qui tient une botte, une tôle ou un casque sur le corps.

Une sangle tendue ne suit pas les creux : elle passe droit d'une bosse à l'autre. Son trajet est donc l'enveloppe
convexe de ce qu'elle serre, relevée au lancer de rayons. Elle ne flotte pas et ne traverse rien.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import ConvexHull

from .bruits import cretes, fbm, lisse
from .maillage import Contour, Maillage, SurfaceGrille, courbe, tube_uv, unitaire
from .organiques import Exemplaires
from .pieces import Plaque

GRAINE = 26000
PAS_ANGLE = 240            # directions relevées autour d'un membre


def repere_axe(axe, devant):
    """Axe, direction de l'angle zéro et troisième direction, orthonormés."""
    a = unitaire(np.asarray(axe, float))
    d = np.asarray(devant, float)
    d = unitaire(d - (d @ a) * a)
    return a, d, np.cross(a, d)


def rayons_autour(tireur, origine, axe, devant, hauteurs, loin=40.0):
    """Distance de l'axe à la surface la plus au dehors, par direction et par hauteur (n, k). Zéro quand rien n'est touché.

    `hauteurs` : (n, k) centimètres le long de l'axe, n = nombre de directions réparties sur un tour.
    """
    a, d, c = repere_axe(axe, devant)
    h = np.asarray(hauteurs, float)
    phi = np.arange(len(h)) * 2 * math.pi / len(h)
    e = np.cos(phi)[:, None] * d + np.sin(phi)[:, None] * c
    o = np.asarray(origine, float) + h[..., None] * a + loin * e[:, None]
    t, _, l = tireur.tire(o.reshape(-1, 3), np.broadcast_to(-e[:, None], o.shape).reshape(-1, 3), 2 * loin)
    return np.where(t >= 0, np.maximum(loin - l, 0), 0).reshape(h.shape)


def tendu(r):
    """Rayon de l'enveloppe convexe d'un tour fermé, dans les mêmes directions."""
    n = len(r)
    phi = np.arange(n) * 2 * math.pi / n
    e = np.column_stack([np.cos(phi), np.sin(phi)])
    q = ConvexHull(e * np.maximum(r, 1e-3)[:, None]).equations
    p = e @ q[:, :2].T
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(p > 1e-9, -q[:, 2] / p, np.inf)
    return t.min(1)


class Trajet:
    """Trajet d'une sangle autour d'un axe : une surface réglée par la longueur parcourue (u) et le travers (v)."""

    def __init__(self, tireur, origine, axe, devant, hauteur, large, debut=0.0, fin=2 * math.pi, jeu=0.04, queue=0.0, saute=0.34, souple=2.0):
        """`hauteur(phi)` : centimètres le long de l'axe. `debut`, `fin` : angles. `queue` : longueur qui repasse
        par-dessus le départ, écartée de `saute`. `jeu` : air laissé entre la sangle et ce qu'elle serre.
        """
        o = np.asarray(origine, float)
        a, d, c = repere_axe(axe, devant)
        phi = np.arange(PAS_ANGLE) * 2 * math.pi / PAS_ANGLE
        m = large / 2 + 0.3
        vs = np.linspace(-m, m, 5)
        z = np.broadcast_to(np.asarray(hauteur(phi), float), phi.shape)
        r = rayons_autour(tireur, o, axe, devant, z[:, None] + vs[None])
        r = np.stack([tendu(gaussian_filter1d(x, 0.6, mode="wrap")) for x in r.T], 1)
        # le cuir ne prend pas la forme des petites bosses : on adoucit, sans jamais repasser dessous
        r = np.maximum(r, gaussian_filter1d(np.stack([gaussian_filter1d(x, souple, mode="wrap") for x in r.T], 1), 0.8, axis=1, mode="nearest")) + jeu
        tours = np.linspace(debut, fin, 721)
        lit = lambda table, x: np.interp(np.mod(x, 2 * math.pi), np.append(phi, 2 * math.pi), np.append(table, table[0]))
        point = lambda x, rr, zz: o + zz[:, None] * a + rr[:, None] * (np.cos(x)[:, None] * d + np.sin(x)[:, None] * c)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(point(tours, lit(r[:, 2], tours), lit(z, tours)), axis=0), axis=1))])
        self.longueur = float(s[-1])
        total = self.longueur + queue
        us = np.linspace(-0.6, total + 0.6, max(8, int((total + 1.2) / 0.3)))
        pente = (fin - debut) / self.longueur
        ph = np.interp(us, s, tours)
        ph = np.where(us > s[-1], fin + (us - s[-1]) * pente, np.where(us < 0, debut + us * pente, ph))
        # la queue monte sur le départ de la sangle, puis s'y pose
        ecart = saute * lisse(us, self.longueur - 1.6, self.longueur - 0.2) if queue else 0 * us
        g = np.stack([point(ph, lit(r[:, j], ph) + ecart, lit(z, ph) + vs[j]) for j in range(len(vs))], 1)
        self.total, self.large = total, large
        self.surface = SurfaceGrille(g, us[0], vs[0], us[1] - us[0], vs[1] - vs[0])
        _, _, _, n = self.surface.repere(np.array([self.longueur / 2]), np.zeros(1))
        x = np.interp(self.longueur / 2, us, ph)
        if n[0] @ (math.cos(x) * d + math.sin(x) * c) < 0:
            self.surface.signe = -1.0

    def repere(self, u, dessus=0.0):
        """Repère d'un objet posé sur la sangle : x le long, y en travers, z dehors."""
        p, su, _, n = self.surface.repere(np.array([float(u)]), np.zeros(1))
        z = n[0]
        x = unitaire(su[0] - (su[0] @ z) * z)
        return np.column_stack([x, np.cross(z, x), z]), p[0] + dessus * z


def relief_sangle(boucle, large, trous=(1.6, 3), passant=2.6, graine=0):
    """Cuir cousu au bord, percé après la boucle, avec un passant. `boucle` : abscisse de la boucle, ou None."""
    m = large / 2

    def f(u, v, d, s, p):
        bord = np.minimum(np.abs(np.abs(v) - m), d)
        sillon = np.exp(-((bord - 0.30) / 0.075) ** 2)
        fil = sillon * lisse(np.abs(np.mod(s, 0.62) - 0.31), 0.24, 0.19)
        rides = cretes(p, 0.9, 4, GRAINE + graine)
        # le cuir plie en travers, surtout près de la boucle
        travers = cretes(np.column_stack([u, v * 0.22, 0 * u]), 0.55, 3, GRAINE + 7 + graine)
        h = 0.022 * rides - 0.045 * sillon + 0.060 * fil + 0.03 * fbm(p, 2.2, 2, GRAINE + 3 + graine)
        masques = {"rides": rides, "couture": fil, "creux": 0.55 * sillon * (1 - fil)}
        if boucle is not None:
            x = u - boucle
            h = h - 0.035 * np.abs(travers) * np.exp(-(x / 3.2) ** 2)
            pas, nombre = trous
            k = np.round(x / pas)
            trou = lisse(np.hypot(x - k * pas, v), 0.17, 0.10) * (k >= 1) * (k <= nombre)
            bande = lisse(np.abs(x - passant), 0.42, 0.36)
            h = h * (1 - bande) + 0.11 * bande - 0.05 * np.exp(-((np.abs(x - passant) - 0.46) / 0.07) ** 2) - 0.16 * trou * (1 - bande)
            masques["creux"] = np.maximum(masques["creux"], np.maximum(trou * (1 - bande), np.exp(-((np.abs(x - passant) - 0.48) / 0.08) ** 2)))
            masques["couture"] = fil * (1 - bande)
        return h, masques
    return f


def sangle(nom, trajet: Trajet, queue=0.0, graine=0, matiere="cuir", epaisseur=0.30, boucle=None, pas=1.9, **kw) -> Plaque:
    """Bande de cuir le long d'un trajet ; avec une `queue`, son bout pointu repasse sur le départ."""
    l, m = trajet.total, trajet.large / 2
    n = max(6, int(l / 0.8))
    us = np.linspace(0.02, l - (1.3 if queue else 0.02), n)
    # un cuir usé n'a jamais deux bords parfaitement droits
    ondule = lambda x, k: 0.025 * np.sin(x * 0.9 + 1.7 * k + graine) + 0.018 * np.sin(x * 2.3 + k)
    bas = np.column_stack([us, -m + ondule(us, 0)])
    haut = np.column_stack([us[::-1], m + ondule(us[::-1], 1)])
    bout = np.array([(l - 0.62, -m * 0.72), (l - 0.12, -m * 0.24), (l - 0.12, m * 0.24), (l - 0.62, m * 0.72)]) if queue else np.zeros((0, 2))
    b = trajet.longueur if boucle is None and queue else boucle
    # `Plaque` coupe ses longs bords à deux fois `pas_bord`
    return Plaque(nom, trajet.surface, Contour(np.concatenate([bas, bout, haut])), matiere, relief_sangle(b, trajet.large, graine=graine),
                  epaisseur=epaisseur, arrondi=0.10, pas_bord=pas / 2, pas_int=60.0, tol_bord=0.07, levre=0.0, **kw)


class Boucles(Exemplaires):
    """Boucle à anneau rompu, la marque d'Oréa, traversée d'un ardillon : une seule modelée, posée sur toutes les sangles."""

    RAYON, FIL = 1.42, 0.21

    def __init__(self, nom="boucles", jeu="armure", densite=1.6):
        fin, bas = self._forme(28, 120, 20, False), self._forme(4, 10, 4, True)
        super().__init__(nom, "cuivre", Maillage(fin[0], fin[1]), bas[0], bas[1], bas[2][bas[1]], self._relief, jeu=jeu, densite=densite)

    @classmethod
    def _forme(cls, cotes, segs, barre, leger):
        r, f, cap, trou = cls.RAYON, cls.FIL, 0.62, 0.62
        a = np.linspace(cap + trou / 2, cap + 2 * math.pi - trou / 2, segs)
        x = np.linspace(-1, 1, segs)
        # les deux bouts de l'anneau s'épaississent en petites olives
        fil = f * (0.86 + 0.14 * np.cos(x * math.pi / 2) + 0.38 * np.exp(-((np.abs(x) - 0.965) / 0.05) ** 2))
        w = np.radians([45, 135, 225, 315])
        section = np.column_stack([np.cos(w), np.sin(w)]) * 1.16 if leger else None
        anneau = tube_uv(np.column_stack([r * np.cos(a), r * np.sin(a), np.zeros(segs)]), fil, cotes, haut0=(0, 0, 1), section=section)
        pts = np.array([(-r - 0.16, 0, 0.10), (-r * 0.55, 0, 0.34), (r * 0.5, 0, 0.36), (r + 0.42, 0, 0.27)])
        ra = np.array([0.20, 0.155, 0.150, 0.075])
        if leger:
            pts, ra = pts[[0, 1, 3]], ra[[0, 1, 3]] * 1.15
        else:
            c = courbe(pts, 0.05, ferme=False)
            ra = np.interp(np.linspace(0, 1, len(c)), np.linspace(0, 1, 4), ra)
            pts = c
        ardillon = tube_uv(pts, ra, barre, haut0=(0, 0, 1), section=section)
        v, t, uv, k, y = [], [], [], 0, 0.0
        for p, q, w_ in (anneau, ardillon):
            if leger:                                   # la face posée sur le cuir ne se voit jamais
                n = np.cross(p[q[:, 1]] - p[q[:, 0]], p[q[:, 2]] - p[q[:, 0]])
                q = q[unitaire(n)[:, 2] > -0.75]
            w_ = w_ - w_.min(0)
            v.append(p); t.append(q + k); uv.append(w_ + [0, y])
            k += len(p); y += w_[:, 1].max() + 0.5
        v, t, uv = np.concatenate(v), np.concatenate(t), np.concatenate(uv)
        u, i = np.unique(t, return_inverse=True)
        return v[u], i.reshape(-1, 3), uv[u]

    @staticmethod
    def _relief(p, n, att):
        piq = np.clip(cretes(p, 0.45, 4, GRAINE + 20), -1, 1)
        # l'ardillon a creusé l'anneau là où il s'appuie
        creuse = np.exp(-((p[:, 0] - Boucles.RAYON) / 0.25) ** 2 - (p[:, 1] / 0.20) ** 2)
        return 0.016 * piq + 0.020 * fbm(p, 1.1, 3, GRAINE + 21) - 0.03 * creuse, {"piqure": lisse(piq, 0.35, -0.35)}

    def pose(self, trajet: Trajet, poids: dict[str, float], u=None, dessus=0.36, miroir=False):
        """Pose une boucle à l'abscisse `u` ; `miroir` ajoute la même de l'autre côté du corps, os compris."""
        rot, o = trajet.repere(trajet.longueur if u is None else u, dessus)
        e = (trajet.large / 2 + 0.36) / self.RAYON
        self.ajoute(rot, o, poids, e)
        if miroir:
            m = np.diag([-1.0, 1.0, 1.0])
            self.ajoute(m @ rot @ np.diag([1.0, -1.0, 1.0]), m @ o, {autre_cote(k): x for k, x in poids.items()}, e)


def autre_cote(os: str) -> str:
    """Nom de l'os symétrique : `calf_l` devient `calf_r`."""
    return os[:-1] + {"l": "r", "r": "l"}[os[-1]] if os.endswith(("_l", "_r")) else os


__all__ = ["Boucles", "Trajet", "autre_cote", "rayons_autour", "relief_sangle", "sangle", "tendu"]
