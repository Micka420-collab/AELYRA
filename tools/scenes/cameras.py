"""Les caméras d'une fiche de scène : où est l'œil, ce qu'il vise, son champ, à chaque instant.

Le cadre se règle sur les corps qui jouent : il part d'un visage, d'une main ou d'une corde, et monte avec un acteur plus grand.
Une seule courbe par plan, sans à-coup : elle passe par chaque clé, part et arrive doucement, et ne dépasse jamais.
Une main tient la caméra : elle respire d'un rien et reçoit le pas d'Oréa comme tout le monde. Quand Oréa s'arrête, elle aussi se fige.

Repère rendu : x est, y sud, z en haut, planches à zéro. Champ : horizontal, en degrés.
"""
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acteur import rz  # noqa: E402

MONDE = np.array([[1., 0, 0], [0, -1, 0], [0, 0, 1]])      # la fiche compte vers le nord
HAUT = np.array([0, 0, 1.])


def _pentes(t, v):
    m = np.zeros_like(v)
    for i in range(1, len(t) - 1):
        a, b = (v[i] - v[i - 1]) / (t[i] - t[i - 1]), (v[i + 1] - v[i]) / (t[i + 1] - t[i])
        m[i] = np.where(a * b > 0, 2 * a * b / np.where(a + b == 0, 1, a + b), 0)
    return m


def lire(cles, t, net=None):
    """Interpolation d'Hermite sans dépassement. cles : [[instant, valeurs…], …]. À « net », la caméra s'arrête d'un coup : elle arrive lancée, et repart de zéro."""
    k = np.array(cles, float)
    if net is not None:
        k = k[k[:, 0] <= net + 1e-9] if t < net else k[k[:, 0] >= net - 1e-9]
    x, v = k[:, 0], k[:, 1:]
    if len(x) == 1:
        return v[0]
    m = _pentes(x, v)
    if net is not None and t < net:
        m[-1] = (v[-1] - v[-2]) / (x[-1] - x[-2])
    i = int(np.clip(np.searchsorted(x, t, "right") - 1, 0, len(x) - 2))
    h = x[i + 1] - x[i]
    s = float(np.clip((t - x[i]) / h, 0, 1))
    return (2 * s**3 - 3 * s**2 + 1) * v[i] + (s**3 - 2 * s**2 + s) * h * m[i] + (3 * s**2 - 2 * s**3) * v[i + 1] + (s**3 - s**2) * h * m[i + 1]


class Cadreur:
    """sc : la scène (arrivee.Scene). corps : fonction nom du corps → acteur.Acteur."""

    def __init__(self, sc, corps):
        self.sc, self.corps, self._ancres = sc, corps, {}

    def plan(self, t):
        return next((p for p in self.sc.f["plans"] if p["de"] <= t < p["a"]), self.sc.f["plans"][-1])

    def ancre(self, nom, t):
        """(point, axes en colonnes) d'un repère de la fiche, d'un os d'un acteur ou d'un endroit d'une corde, pris à l'instant t."""
        if (nom, t) in self._ancres:
            return self._ancres[nom, t]
        sc = self.sc
        if nom.startswith("corde"):
            qui, s = nom.split("@")
            co = sc.cordes[qui.partition("_")[2] or sc.suivi]
            r = co.a_(float(s)), np.stack([co.a, co.cote, HAUT], 1)
        elif "." in nom:
            role, os_ = nom.split(".")
            role = next(c["nom"] for c in sc.f["cordes"] if c["voie"] == sc.suivi) if role == "guide" else role
            corps, f, _ = sc.roles[role]
            p, _ = f(t)
            _, x, _ = self.corps(corps).jouer(p)
            r = np.mean([x[o] for o in os_.split("+")], 0), rz(p["cap"])
        else:
            m = sc.r[nom.replace("bout_suivi", "bout_" + sc.suivi)]
            if nom in ("bout_suivi", "rambarde"):
                m = m * [1, 1, 0] + HAUT * (nom == "bout_suivi")
            r = m, MONDE
        self._ancres[nom, t] = r
        return r

    def __call__(self, t, plan=None):
        """(œil, visée, champ) à l'instant t."""
        sc, p = self.sc, plan or self.plan(t)
        quand = p.get("pose", (p["de"] + p["a"]) / 2)
        m, axes = self.ancre(p["repere"], quand)
        q = lire(p.get("camera_" + sc.suivi, p["camera"]), t, p.get("arret_net"))      # un plan sur « guide » peut avoir son cadre pour chacun des trois
        if p.get("tour"):
            ang, dist, haut, devant, droite, h, champ = q
            av, dr = np.array([-1., 0, 0]), np.array([0, -1., 0])       # le héros regarde l'ouest
            a = math.radians(ang)
            oeil = m + (av * math.cos(a) + dr * math.sin(a)) * dist + HAUT * haut
            vise = m + av * devant + dr * droite + HAUT * h
        else:
            m2, axes2 = self.ancre(p["vers"], quand) if "vers" in p else (m, axes)
            oeil, vise, champ = m + axes @ q[:3], m2 + axes2 @ q[3:6], q[6]
        if p.get("tient_a") == "mer":    # posée sur l'eau : c'est la ville qui monte et descend
            b = HAUT * float(sc.m.hauteur(t))
            oeil, vise = oeil - b, vise - b
        else:                            # à l'épaule : un souffle, et le pas d'Oréa avalé un peu tard
            f = sc.fin
            vie = 1. if t < f else max(0., 1 - (t - f) / .8) + .25 * min(1, max(0, (t - f - 9) / 6))
            loin = np.linalg.norm(vise - oeil)
            n = np.array([math.sin(t * 1.31) + .5 * math.sin(t * 2.17 + 1), math.sin(t * 1.07 + 2) + .5 * math.sin(t * 1.93), math.sin(t * 1.53 + 4)])
            k = sc.m.genoux(t, .22)
            oeil = oeil + n * .0035 * vie + [0, 0, -.018 * k * min(loin / 2, 1)]
            vise = vise + n[[1, 2, 0]] * .0022 * vie * loin + [0, 0, -.030 * k * min(loin / 3, 1.5)]
        return oeil, vise, float(champ)
