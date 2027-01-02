"""Mesures du tailleur : tours, hauteurs et axes, prises sur le corps posé."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import ConvexHull

from .corps import NB_CORPS
from .squelette import RANG, unitaire

TRONC = ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "clavicle_l", "clavicle_r", "thigh_l", "thigh_r", "calf_l", "calf_r")


class Mesures:
    """`v` : corps complet dans la pose de repos ; `w` : poids denses ; `repos` : articulations."""

    def __init__(self, v: np.ndarray, w: np.ndarray, repos: np.ndarray):
        self.v, self.w, self.repos = v[:NB_CORPS], w[:NB_CORPS], repos
        bras = sum(self.w[:, k] for n, k in RANG.items() if n.startswith(("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "prise")))
        self.tronc = self.v[bras < 0.5]
        self.membre = {c: self.v[(bras > 0.5) & (self.v[:, 0] * s > 0)] for c, s in (("l", 1), ("r", -1))}
        self.haut = float(self.v[:, 2].max())
        self._profils()

    def os(self, nom) -> np.ndarray:
        return self.repos[RANG[nom]]

    def _profils(self):
        """Enveloppe convexe du tronc à chaque centimètre : largeur, profondeur, centre, tour."""
        zs = np.arange(np.floor(self.tronc[:, 2].min()) + 2, self.os("neck_01")[2] + 6, 1.0)
        l = []
        for z in zs:
            p = self.tronc[np.abs(self.tronc[:, 2] - z) < 1.6][:, :2]
            if len(p) < 8:
                l.append([np.nan] * 5)
                continue
            p = np.concatenate([p, p * [-1, 1]])                     # le corps est symétrique, la mesure aussi
            h = ConvexHull(p)
            l.append([p[:, 0].max(), p[:, 1].min(), p[:, 1].max(), h.area, 0])
        l = np.array(l)
        for k in range(4):
            bon = np.isfinite(l[:, k])
            l[:, k] = gaussian_filter1d(np.interp(zs, zs[bon], l[bon, k]), 1.2)
        self.z, self.p = zs, l

    def tour(self, z) -> np.ndarray:
        return np.interp(z, self.z, self.p[:, 3])

    def section(self, z):
        """Demi-largeur, avant (y négatif) et arrière à la hauteur z."""
        return tuple(np.interp(z, self.z, self.p[:, k]) for k in range(3))

    def depart(self, z, dirs, large=7.5, profond=14.0) -> np.ndarray:
        """Rayon d'où partir pour chercher les vêtements du tronc depuis l'extérieur, sans rencontrer les bras."""
        a, yf, yb = self.section(z)
        a, b = a + large, 0.5 * (yb - yf) + profond
        return 1.0 / np.sqrt((dirs[:, 0] / a) ** 2 + (dirs[:, 1] / b) ** 2 + 1e-9)

    def milieu(self, z) -> np.ndarray:
        _, yf, yb = self.section(z)
        return np.array([0.0, 0.5 * (yf + yb), float(z)])

    def taille(self) -> float:
        """Hauteur de la taille : le tour le plus petit entre le bassin et la poitrine."""
        a, b = self.os("pelvis")[2] + 2, self.os("spine_03")[2] + 2
        m = (self.z > a) & (self.z < b)
        return float(self.z[m][np.argmin(self.p[m, 3])])

    def bras(self, cote: str):
        """Épaule, coude, poignet, et rayon du bras en haut, au coude et au poignet."""
        e, k, m = (self.os(f"{n}_{cote}") for n in ("upperarm", "lowerarm", "hand"))

        def rayon(a, b, t):
            c, d = a + (b - a) * t, unitaire(b - a)
            q = self.membre[cote] - c
            h = q @ d
            r = np.linalg.norm(q - h[:, None] * d, axis=1)
            s = r[(np.abs(h) < 1.5) & (r < 12)]
            return float(np.percentile(s, 90)) if len(s) else 4.0

        return e, k, m, (rayon(e, k, 0.45), rayon(e, k, 0.95), rayon(k, m, 0.95))

    def jambe(self, cote: str):
        h, g, f = (self.os(f"{n}_{cote}") for n in ("thigh", "calf", "foot"))
        return h, g, f

    def enfile(self, cote: str, points: np.ndarray):
        """Une botte ou une guêtre compte désormais dans la grosseur de la jambe."""
        self.porte = {**getattr(self, "porte", {}), cote: points}

    def rayon_jambe(self, cote: str, z: float) -> float:
        """Plus grand rayon de la jambe chaussée à la hauteur z, autour de son axe."""
        h, g, f = self.jambe(cote)
        a, b = (h, g) if z > g[2] else (g, f)
        t = (z - a[2]) / (b[2] - a[2])
        c = a + (b - a) * t
        s = 1 if cote == "l" else -1
        q = self.v[(np.abs(self.v[:, 2] - z) < 1.5) & (self.v[:, 0] * s > 0.5)]
        b = getattr(self, "porte", {}).get(cote)
        if b is not None:
            q = np.concatenate([q, b[np.abs(b[:, 2] - z) < 1.5]])
        q = q[np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]) < 16]
        return float(np.percentile(np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]), 92)) if len(q) else 6.0
