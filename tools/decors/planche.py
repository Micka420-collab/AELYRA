"""Planche de matière : une image partagée où chaque objet du lot vient prendre ses surfaces.

Une planche est découpée en bandes horizontales. Une bande qui « file » se répète sur toute la longueur : une poutre
de deux mètres et une latte de vingt centimètres y prennent le même bois, à la même finesse. Une bande peut aussi
être un rayon de pièces uniques posées côte à côte (bouts de bois, rivets, emblèmes).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .bruits import Toile, lisse

MARGE = 0.004  # mètres peints au-delà d'une pièce, pour que les textures réduites ne bavent pas


@dataclass(frozen=True)
class Zone:
    """Rectangle d'une planche, en mètres de matière. `file` : la zone se répète selon u."""
    nom: str
    x: float
    y: float
    l: float
    h: float
    file: bool = True


@dataclass
class Champs:
    """Ce qu'un peintre rend pour sa zone : relief en mètres, couleurs linéaires, rugosité, métal.

    `alpha` : opacité sur la planche Etoffe, lueur sur les trois autres.
    """
    relief: np.ndarray
    couleur: np.ndarray
    rugosite: np.ndarray
    metal: np.ndarray | float = 0.0
    alpha: np.ndarray | float = 1.0
    ombre: np.ndarray | None = None


@dataclass
class Planche:
    nom: str
    cote: float                 # mètres représentés par le côté de l'image
    zones: dict = field(default_factory=dict)
    _y: float = 0.0
    _rayon: tuple | None = None

    def bande(self, nom: str, h: float) -> Zone:
        """Réserve une bande qui file sur toute la longueur."""
        self._ferme()
        z = Zone(nom, 0.0, self._y, self.cote, h)
        return self._pose(z, h + 2 * MARGE)

    def piece(self, nom: str, l: float, h: float) -> Zone:
        """Réserve une pièce unique dans le rayon en cours ; ouvre un rayon neuf quand celui-ci est plein."""
        if self._rayon is None or self._rayon[0] + l + 2 * MARGE > self.cote + 1e-9:
            self._ferme()
            self._rayon = (0.0, 0.0)
        x, haut = self._rayon
        z = Zone(nom, x + MARGE, self._y + MARGE, l, h, False)
        self._rayon = (x + l + 2 * MARGE, max(haut, h + 2 * MARGE))
        if self._y + self._rayon[1] > self.cote + 1e-9:
            raise ValueError(f"planche {self.nom} pleine à la pièce {nom}")
        self.zones[nom] = z
        return z

    def _ferme(self):
        if self._rayon is not None:
            self._y += self._rayon[1]
            self._rayon = None

    def _pose(self, z: Zone, occupe: float) -> Zone:
        z = Zone(z.nom, z.x, z.y + MARGE, z.l, z.h, z.file)
        self._y += occupe
        if self._y > self.cote + 1e-9:
            raise ValueError(f"planche {self.nom} pleine à la bande {z.nom} ({self._y:.3f} m pour {self.cote} m)")
        if z.nom in self.zones:
            raise ValueError(f"zone déjà prise : {z.nom}")
        self.zones[z.nom] = z
        return z

    @property
    def reste(self) -> float:
        return self.cote - self._y - (self._rayon[1] if self._rayon else 0.0)

    def toile(self, nom: str, taille: int, graine: int, ferme_v=False) -> Toile:
        """Surface à peindre pour une zone, marge comprise en haut et en bas (et sur les côtés d'une pièce)."""
        z = self.zones[nom]
        d = taille / self.cote
        l = z.l if z.file else z.l + 2 * MARGE
        t = Toile(l, z.h + 2 * MARGE if not ferme_v else z.h, d, ferme_v, graine)
        t.y = t.y - (0.0 if ferme_v else MARGE)
        if not z.file:
            t.x = t.x - MARGE
        t.largeur, t.longueur = z.h, z.l
        return t

    def uv(self, nom: str, x, y):
        """UV (origine en bas à gauche, comme Blender) d'un point donné en mètres dans la zone."""
        z = self.zones[nom]
        return np.stack([(z.x + np.asarray(x, float)) / self.cote, 1.0 - (z.y + np.asarray(y, float)) / self.cote], -1)


def bord_de(t: Toile):
    """Distance signée au bord long de la zone (négative dans la marge)."""
    return np.minimum(t.y, t.largeur - t.y)


def bord_piece(t: Toile):
    return np.minimum(np.minimum(t.x, t.longueur - t.x), bord_de(t))
