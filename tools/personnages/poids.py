"""Poids de peau : chaque pièce dit à quels os elle tient, au plus quatre os par sommet."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .bruits import lisse
from .corps import CorpsRecale

INFLUENCES = 4


class Peau:
    """Reprend les poids du corps recalé et les prête aux pièces voisines."""

    def __init__(self, corps: CorpsRecale):
        self.noms = sorted(corps.poids)
        n = len(corps.v)
        self.w = np.column_stack([corps.poids[k][:n] for k in self.noms])
        self.v = corps.v
        utile = self.w.sum(1) > 0.5
        self.v, self.w = self.v[utile], self.w[utile]
        self.arbre = cKDTree(self.v)

    def pres_de(self, p, k=14, portee=1.0) -> dict[str, np.ndarray]:
        """Moyenne des poids des sommets du corps les plus proches."""
        d, i = self.arbre.query(np.asarray(p, float), k=k)
        a = np.exp(-((d - d[:, :1]) / portee) ** 2) + 1e-9
        w = (self.w[i] * a[..., None]).sum(1) / a.sum(1)[:, None]
        return {n: w[:, j] for j, n in enumerate(self.noms) if (w[:, j] > 1e-4).any()}


def constant(**os):
    """Mélange fixe : la pièce reste rigide."""
    os = {k: float(v) for k, v in os.items()}

    def f(p):
        return {k: np.full(len(p), v) for k, v in os.items()}
    return f


CUIRASSE = dict(spine_03=0.25, spine_04=0.45, spine_05=0.30)


def baudrier(p):
    """Chaîne et sangle : liées à la cuirasse en haut, au bassin près de la ceinture."""
    t = lisse(p[:, 2], 101.5, 113.0)
    r = {k: v * t for k, v in CUIRASSE.items()}
    r["pelvis"] = 1 - t
    return r


def pan(p):
    """Jupe et tabard : bassin à la ceinture, puis cuisses, partagées selon le côté.

    Réglé sur treize instants de l'attente, de la marche et de la course du jeu : la part du tissu
    traversée par une jambe passe de 17 % au pire à 6 %, sans étirer davantage le milieu du pan.
    """
    bas = lisse(p[:, 2], 103.0, 84.0)
    g = lisse(p[:, 0], -13.0, 13.0)
    genou = 0.15 * lisse(p[:, 2], 62.0, 46.0)
    return {"pelvis": 1 - bas, "thigh_l": bas * g * (1 - genou), "thigh_r": bas * (1 - g) * (1 - genou),
            "calf_l": bas * g * genou, "calf_r": bas * (1 - g) * genou}


def ruban(p):
    """Le ruban suit la tête en haut, et le dos plus bas : il traîne au lieu de fouetter."""
    t = lisse(p[:, 2], 163.0, 140.0)
    return {"head": 1 - 0.85 * t, "spine_05": 0.85 * t}


def limite(poids: dict[str, np.ndarray], n: int, noms_os: list[str]):
    """Garde les quatre plus forts, remet la somme à 1. Renvoie (indices (n, 4), poids (n, 4))."""
    inconnus = set(poids) - set(noms_os)
    if inconnus:
        raise KeyError(f"os absents du squelette : {sorted(inconnus)}")
    m = np.zeros((n, len(noms_os)))
    for k, w in poids.items():
        m[:, noms_os.index(k)] += w
    i = np.argsort(-m, axis=1)[:, :INFLUENCES]
    w = np.take_along_axis(m, i, 1)
    w[w < 0.01] = 0
    s = w.sum(1)
    if (s < 0.5).any():
        raise ValueError(f"{(s < 0.5).sum()} sommets sans os")
    return i, w / s[:, None]
