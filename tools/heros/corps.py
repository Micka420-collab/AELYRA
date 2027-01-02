"""Les deux corps des héros, `a` et `b`, sur le squelette du jeu, et la tête mesurée posée dessus.

Le corps vient de la base CC0 de MakeHuman, la tête du modèle ICT. Ils se chevauchent sous le col : une tenue
en couvre toujours la jonction.
"""
from __future__ import annotations

import numpy as np

from personnages.corps import CorpsRecale, partage

from .visage import lisse

M = "macrodetails/"
MORPHOLOGIES = {
    "a": {M + "caucasian-male-young": .55, M + "african-male-young": .25, M + "asian-male-young": .20,
          M + "universal-male-young-averagemuscle-averageweight": .45, M + "universal-male-young-maxmuscle-averageweight": .55,
          "torso/torso-vshape-incr": .25, "torso/torso-muscle-dorsi-incr": .2, "stomach/stomach-tone-incr": .5,
          "arms/l-lowerarm-muscle-incr": .25, "arms/r-lowerarm-muscle-incr": .35,
          "legs/l-lowerleg-muscle-incr": .3, "legs/r-lowerleg-muscle-incr": .3},
    "b": {M + "caucasian-female-young": .55, M + "african-female-young": .25, M + "asian-female-young": .20,
          M + "universal-female-young-averagemuscle-averageweight": .55, M + "universal-female-young-maxmuscle-averageweight": .45,
          "stomach/stomach-tone-incr": .5, "arms/l-lowerarm-muscle-incr": .2, "arms/r-lowerarm-muscle-incr": .2},
}
CARRURE = {"a": 1.0, "b": .93}


class CorpsHeros(CorpsRecale):
    """Le corps d'un héros : sommets en centimètres, pose de référence du jeu, poids sur ses os."""

    def __init__(self, base, squelette, nom="a", en_plus=None):
        r = dict(MORPHOLOGIES[nom])
        for k, x in (en_plus or {}).items():
            r[k] = r.get(k, 0) + x
        super().__init__(base, squelette, r, CARRURE[nom])
        self.nom = nom
        g = base.groupes
        self.yeux = np.array([self.v_tout[np.unique(base.f[g[f"joint-{c}-eye"]])].mean(0) for c in "lr"])

    def pose_tete(self, visage, w, echelle=1.0, avance=0.0, monte=0.0):
        """Place la tête mesurée : ses yeux prennent la place de ceux du corps."""
        (a, b), _ = ((21451, 22221), 0)
        (c, d), _ = ((23021, 23791), 0)
        yeux = np.array([visage.v0[a:b].mean(0), visage.v0[c:d].mean(0)])
        self.echelle_tete = echelle
        # le modèle mesuré regarde droit devant : on garde son port de tête
        self.translation = self.yeux.mean(0) * [0, 1, 1] + [0, -avance, monte] - yeux.mean(0) * [0, 1, 1] * echelle
        return np.asarray(w, float) * echelle + self.translation

    def raccorde(self, visage, w):
        """Le bas du cou mesuré s'évase : il prend, en descendant, la forme du cou du corps et passe dans un col."""
        from personnages.rayons import Tireur
        from scipy.ndimage import gaussian_filter, map_coordinates

        bas, haut = self.sq["neck_01"], self.sq["head"]
        ax = lambda z: np.column_stack([0 * z, np.interp(z, [bas[2] - 8, bas[2], haut[2]], [bas[1] + .8, bas[1], haut[1]]), z])
        A, Z = np.radians(np.arange(0, 360, 5.0)), np.arange(148.0, 156.1, .5)
        a, z = (x.ravel() for x in np.meshgrid(A, Z, indexing="ij"))
        d = np.column_stack([np.sin(a), -np.cos(a), 0 * a])
        T = Tireur(self.v, self.f)
        i, _, r = T.tire(ax(z) + d * 16.0, -d)
        R = gaussian_filter(np.where(i < 0, 7.0, 16.0 - r).reshape(len(A), len(Z)), (1.5, 1.5), mode=("wrap", "nearest"))
        p = np.array(w, float)
        k = np.flatnonzero(p[:, 2] < 161)
        k = k[k < 11248]  # ni la bouche, ni les yeux
        q = p[k] - ax(p[k, 2])
        an, rr = np.arctan2(q[:, 0], -q[:, 1]), np.hypot(q[:, 0], q[:, 1])
        rb = map_coordinates(np.vstack([R, R[:1]]), [np.mod(an, 2 * np.pi) / np.radians(5), (p[k, 2] - Z[0]) / .5], order=1, mode="nearest") + .06
        derriere = lisse(np.abs(an), np.radians(62), np.radians(98))
        g = derriere * lisse(p[k, 2], 160.0, 155.5) + (1 - derriere) * lisse(p[k, 2], 156.2, 153.6) * (rr < 9.5)
        n = rr + (rb - rr) * g
        p[k] = ax(p[k, 2]) + q * (n / np.maximum(rr, 1e-6))[:, None]
        return p

    def poids_tete(self, p):
        """Poids de la tête et du cou selon la hauteur ; la base rejoint les épaules."""
        m = self.sq
        noms = ("spine_05", "neck_01", "neck_02", "head")
        z = [m[n][2] for n in noms]
        # le cou penche : on mesure le long de sa pente
        bas, haut = m["neck_01"], m["head"]
        axe = (haut - bas) / np.linalg.norm(haut - bas)
        s = (p - bas) @ axe
        zs = np.array([(m[n] - bas) @ axe for n in noms])
        zs[0] = min(zs[0], -6.0)
        r = dict(zip(noms, partage(s, zs, .45)))
        # le crâne et la mâchoire suivent la tête d'un bloc
        bloc = lisse(p[:, 2], haut[2] - 1.5, haut[2] + 2.0)
        bloc = np.maximum(bloc, lisse(-(p[:, 1] - haut[1]), 6.0, 9.5) * lisse(p[:, 2], haut[2] - 5.5, haut[2] - 3.0))
        for n in noms:
            r[n] = r[n] * (1 - bloc) + (bloc if n == "head" else 0)
        large = lisse(np.abs(p[:, 0]), 7.5, 13.0) * (1 - lisse(p[:, 2], z[1] + 1, z[1] + 7))
        for c, g in (("l", p[:, 0] > 0), ("r", p[:, 0] <= 0)):
            k = large * g * .6
            for n in noms:
                r[n] = r[n] * (1 - k)
            r[f"clavicle_{c}"] = k
        return r
