"""Lecture du squelette relevé dans Unreal et passage dans le repère de l'atelier.

Le relevé est un JSON produit par exporte_squelette.py dans l'éditeur Unreal. Il vient de contenus
d'Epic : il reste dans le dossier privé du projet et n'entre jamais dans le dépôt public.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MIROIR = np.diag([1.0, -1.0, 1.0])  # Unreal (main gauche) <-> atelier et Blender (main droite)


def matrice_quaternion(q) -> np.ndarray:
    x, y, z, w = np.asarray(q, dtype=np.float64) / np.linalg.norm(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


@dataclass
class Os:
    nom: str
    parent: str | None
    position: np.ndarray  # cm, repère de l'atelier
    rotation: np.ndarray  # colonnes = axes de l'os, repère de l'atelier


class Squelette:
    def __init__(self, chemin: str | Path):
        d = json.loads(Path(chemin).read_text())
        self.source = d["maillage"]
        self.os: dict[str, Os] = {}
        for o in d["os"]:
            g = o["global"]
            if max(abs(s - 1.0) for s in g["scale"]) > 1e-3:
                raise ValueError(f"os {o['nom']} : échelle inattendue {g['scale']}")
            r = matrice_quaternion(g["quat_xyzw"])
            parent = None if o["parent"] in (None, "None", "") else o["parent"]
            self.os[o["nom"]] = Os(o["nom"], parent, MIROIR @ np.asarray(g["loc"]), MIROIR @ r @ MIROIR)

    def __getitem__(self, nom: str) -> np.ndarray:
        return self.os[nom].position

    def rotation(self, nom: str) -> np.ndarray:
        return self.os[nom].rotation

    @property
    def noms(self) -> list[str]:
        return list(self.os)
