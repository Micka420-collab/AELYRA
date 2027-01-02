"""Squelette et pattes des bêtes à carapace : crabes, larves, araignées.

Repère de l'atelier : centimètres, Z en haut, main droite, la bête regarde vers +X et sa droite est vers -Y.
Chaque os a son X vers l'articulation suivante, son Z vers le dos et son Y à gauche. Une pose est un dictionnaire
nom d'os -> matrice globale 4x4, une animation est une liste de poses à 30 images par seconde.
"""
from __future__ import annotations

import math

import numpy as np

from personnages.maillage import unitaire
from personnages.poses import matrice
from personnages.squelette import Os

from . import sculpture as S

CADENCE = 30
HAUT = np.array([0.0, 0.0, 1.0])


def repere(x, dos=HAUT) -> np.ndarray:
    """Axes d'un os : X donné, Z au plus près de `dos`."""
    x = unitaire(np.asarray(x, float))
    z = np.asarray(dos, float)
    z = unitaire(z - (z @ x) * x)
    return np.column_stack([x, np.cross(z, x), z])


def tour(axe, degres) -> np.ndarray:
    a = unitaire(np.asarray(axe, float))
    t = math.radians(degres)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


class Ossature:
    """Squelette écrit à la main. Même contrat que `personnages.squelette.Squelette` : noms, os, position, rotation."""

    def __init__(self, source: str):
        self.source = source
        self.os: dict[str, Os] = {}

    def ajoute(self, nom, parent, position, rotation=None):
        if nom in self.os:
            raise ValueError(f"os {nom} déjà posé")
        if parent is not None and parent not in self.os:
            raise ValueError(f"os {nom} : son parent {parent} doit venir avant lui")
        r = np.eye(3) if rotation is None else np.asarray(rotation, float)
        if abs(np.linalg.det(r) - 1) > 1e-9 or np.abs(r @ r.T - np.eye(3)).max() > 1e-9:
            raise ValueError(f"os {nom} : les axes ne forment pas une rotation")
        self.os[nom] = Os(nom, parent, np.asarray(position, float), r)
        return self

    def __getitem__(self, nom):
        return self.os[nom].position

    def rotation(self, nom):
        return self.os[nom].rotation

    @property
    def noms(self):
        return list(self.os)

    def matrice(self, nom):
        return matrice(self.rotation(nom), self[nom])

    def locale(self, nom):
        """Place de l'os dans le repère de son parent."""
        p = self.os[nom].parent
        m = self.matrice(nom)
        return m if p is None else np.linalg.inv(self.matrice(p)) @ m


def emboiture(d, creux, levre=0.22, k=0.35):
    """Ouvre le bout d'un segment pour l'articulation suivante. Un ourlet suit tout le bord, comme chez un vrai crustacé."""
    return S.retire(d - levre * np.exp(-((creux - 0.75) / 0.42) ** 2), creux, k)


def plie(hanche, pied, longs, inclinaison) -> tuple[list[np.ndarray], list[np.ndarray], float]:
    """Pose une patte à trois os dans le plan vertical qui passe par la hanche et le pied, genou en haut.

    `inclinaison` est l'angle de l'ongle avec la verticale, en degrés, pointe vers le dehors si positif.
    Renvoie (rotations, origines des trois os puis bout, manque) ; `manque` est la distance, en cm, qui sépare
    le bout du pied demandé quand la patte est trop courte : zéro si le pied est atteint.
    """
    h, f = np.asarray(hanche, float), np.asarray(pied, float)
    l1, l2, l3 = longs
    e = np.array([f[0] - h[0], f[1] - h[1], 0.0])
    portee = np.linalg.norm(e)
    e = e / portee if portee > 1e-6 else np.array([1.0, 0, 0])
    r, z = portee, f[2] - h[2]
    borne = (l1 + l2) * 0.999
    t = math.radians(inclinaison)
    # trop loin : l'ongle s'incline vers le dehors jusqu'à ce que la cheville revienne à portée
    for _ in range(60):
        a, b = r - l3 * math.sin(t), z + l3 * math.cos(t)
        if math.hypot(a, b) <= borne or t > math.radians(88):
            break
        t += math.radians(1.5)
    d = math.hypot(a, b)
    k = min(1.0, borne / d)
    a, b, dd = a * k, b * k, max(min(d, borne), abs(l1 - l2) * 1.001)
    c = (l1 * l1 + dd * dd - l2 * l2) / (2 * l1 * dd)
    g = math.atan2(b, a) + math.acos(max(-1.0, min(1.0, c)))
    genou = np.array([l1 * math.cos(g), l1 * math.sin(g)])
    chev = np.array([a, b])
    bout = chev + l3 * np.array([math.sin(t), -math.cos(t)])
    monde = lambda q: h + q[0] * e + q[1] * HAUT
    pts = [h, monde(genou), monde(chev), monde(bout)]
    rot = [_os_de_patte(e, unitaire(q - p)) for p, q in zip(pts, pts[1:])]
    return rot, pts, float(np.linalg.norm(pts[3] - f))


def _os_de_patte(e, x):
    s = x @ HAUT
    z = unitaire(-s * e + (x @ e) * HAUT)                            # reste du côté du dos même quand l'os plonge
    return np.column_stack([x, np.cross(z, x), z])


def angles_patte(rot) -> np.ndarray:
    """(cap, puis pente de chaque os) en degrés, pour des os rendus par `plie`. Une pente continue de tourner au-delà de la verticale."""
    y = rot[0][:, 1]                                                 # à gauche de la patte, dans le plan horizontal
    e = np.array([y[1], -y[0], 0.0])
    pentes = [math.degrees(math.atan2(r[2, 0], r[:, 0] @ e)) for r in rot]
    return np.array([math.degrees(math.atan2(e[1], e[0])), *pentes])


def patte(hanche, angles, longs) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """L'inverse : pose une patte d'après son cap et la pente de chaque os. Sert quand le pied ne touche plus rien."""
    cap = math.radians(angles[0])
    e = np.array([math.cos(cap), math.sin(cap), 0.0])
    rot, pts = [], [np.asarray(hanche, float)]
    for a, l in zip(angles[1:], longs):
        a = math.radians(a)
        x = math.cos(a) * e + math.sin(a) * HAUT
        rot.append(_os_de_patte(e, x))
        pts.append(pts[-1] + l * x)
    return rot, pts
