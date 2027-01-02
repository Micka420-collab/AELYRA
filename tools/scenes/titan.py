"""Oréa dans la scène d'arrivée : ce que sa tête fait à chaque instant, pour l'aperçu comme pour Unreal.

La tête et le cou suivent le pas d'un seul bloc, autour d'un point pris au ras de l'eau : le cou y plonge, rien ne se sépare.
Une chose si grande prend son temps : elle descend quand le pied se pose, remonte, et dérive d'un côté puis de l'autre. Après l'arrêt, plus rien.
L'œil s'ouvre une fois, lourdement : à mi-course il s'arrête, il reprend, et la paupière frissonne en butée. Il ne se refermera plus.

Repère de la scène : x est, y sud, z en haut, planches à zéro, en mètres. La fiche compte vers le nord, depuis la mer.
"""
import math

import numpy as np

from acteur import axe_angle, cloche, rampe


class Titan:
    def __init__(self, fiche, marche):
        self.f, self.m, self.fin, self.sol = fiche["titan"], marche, fiche["arret"], fiche["sol"]
        self.pivot = self.ici(self.f["pivot"])
        self.oeil = self.ici(self.f["paupiere"]["lieu"])
        a = math.radians(self.f["museau"])                         # degrés au sud de l'ouest
        self.devant = np.array([-math.cos(a), math.sin(a), 0])
        self.travers = np.array([-self.devant[1], self.devant[0], 0])

    def ici(self, p):
        """Des points de la fiche ou des pièces livrées, dans le repère de la scène."""
        return np.asarray(p, float) * [1, -1, 1] - [0, 0, self.sol]

    def pose(self, t):
        """(R, T) : un point p de la tête au repos va en R @ (p - pivot) + pivot + T."""
        reste = 1 - rampe(t, self.fin, self.fin + 4)
        age = self.m.age(t) if t < self.fin else self.fin % 8 + 8
        plonge = -cloche(age, .1, 2.1, 2.9, 7.6) * reste
        return axe_angle(self.travers, -self.f["tangue"] * plonge), np.array([0, self.f["derive"] * math.sin(math.pi * t / 8 + .6) * reste, self.f["plonge"] * plonge])

    def suit(self, p, t):
        R, T = self.pose(t)
        return (np.asarray(p, float) - self.pivot) @ R.T + self.pivot + T

    def ouvert(self, t):
        """De 0, fermé, à 1, ouvert."""
        a, b = self.f["paupiere"]["reveil"]
        u = (t - a) / (b - a)
        return .52 * rampe(u, 0, .38) - .03 * cloche(u, .38, .45, .49, .55) + .48 * rampe(u, .54, 1) - .05 * cloche(u, 1.1, 1.16, 1.18, 1.34)

    def paupiere(self, t):
        """La rotation propre de la paupière, autour du centre de l'œil. La fiche donne l'axe vu du nord en haut : ici y est retourné, le sens s'inverse."""
        q = self.f["paupiere"]
        return axe_angle(np.array(q["axe"], float) * [1, -1, 1], -q["fermee"] * (1 - self.ouvert(t)))
