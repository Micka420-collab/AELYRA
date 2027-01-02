"""Cheveux, sourcils, cils, yeux et dents CC0 de MakeHuman, ajustés au visage de chaque habitant.

Un fichier `.mhclo` attache chaque sommet de l'accessoire à trois sommets du corps, avec un décalage
à l'échelle de la tête : quand le visage change, l'accessoire suit.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Accessoire:
    nom: str
    f: np.ndarray          # quadrilatères (ou triangles répétant le dernier sommet)
    vt: np.ndarray
    fuv: np.ndarray
    sommets: np.ndarray    # (n, 3) indices dans le corps complet
    barres: np.ndarray     # (n, 3)
    decal: np.ndarray      # (n, 3)
    echelles: dict[str, tuple[int, int, float]]

    def pose(self, v: np.ndarray) -> np.ndarray:
        """Sommets de l'accessoire (repère de l'atelier, cm) pour un corps `v` (19 158 sommets)."""
        # le fichier parle dans le repère MakeHuman : x à gauche, y en haut, z devant
        m = np.column_stack([v[:, 0], v[:, 2], -v[:, 1]])
        ech = np.ones(3)
        for k, axe in enumerate("xyz"):
            if axe in self.echelles:
                a, b, d = self.echelles[axe]
                ech[k] = abs(m[a, k] - m[b, k]) / d
        p = (m[self.sommets] * self.barres[..., None]).sum(1) + self.decal * ech
        return np.column_stack([p[:, 0], -p[:, 2], p[:, 1]])


def _obj(chemin: Path):
    v, vt, f, fuv = [], [], [], []
    for ligne in chemin.read_text(encoding="utf-8", errors="replace").splitlines():
        t = ligne.split()
        if not t:
            continue
        if t[0] == "v":
            v.append([float(x) for x in t[1:4]])
        elif t[0] == "vt":
            vt.append([float(x) for x in t[1:3]])
        elif t[0] == "f":
            c = [s.split("/") for s in t[1:]]
            if len(c) not in (3, 4):
                raise ValueError(f"{chemin.name} : face à {len(c)} côtés")
            a, b = [int(s[0]) - 1 for s in c], [int(s[1]) - 1 for s in c]
            f.append(a + a[-1:] * (4 - len(a)))
            fuv.append(b + b[-1:] * (4 - len(b)))
    return np.asarray(v), np.asarray(vt), np.asarray(f, np.int64), np.asarray(fuv, np.int64)


def lire(mhclo: str | Path) -> Accessoire:
    mhclo = Path(mhclo)
    ech, obj, lignes, dedans = {}, None, [], False
    for ligne in mhclo.read_text(encoding="utf-8", errors="replace").splitlines():
        t = ligne.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] in ("x_scale", "y_scale", "z_scale"):
            ech[t[0][0]] = int(t[1]), int(t[2]), float(t[3])
        elif t[0] == "obj_file":
            obj = mhclo.parent / Path(t[1]).name            # jamais un chemin qui sort du dossier
        elif t[0] == "verts":
            dedans = True
        elif dedans and t[0].lstrip("-").isdigit():
            lignes.append([float(x) for x in t])
        elif dedans and t[0] == "delete_verts":
            break
    if obj is None or not lignes:
        raise ValueError(f"{mhclo.name} : fichier d'accessoire illisible")
    v, vt, f, fuv = _obj(obj)
    if len(v) != len(lignes):
        raise ValueError(f"{mhclo.name} : {len(lignes)} attaches pour {len(v)} sommets")
    s, b, d = np.zeros((len(v), 3), np.int64), np.zeros((len(v), 3)), np.zeros((len(v), 3))
    for i, l in enumerate(lignes):
        if len(l) == 1:
            s[i], b[i] = int(l[0]), (1, 0, 0)
        elif len(l) in (6, 9):
            s[i], b[i] = [int(x) for x in l[:3]], l[3:6]
            if len(l) == 9:
                d[i] = l[6:9]
        else:
            raise ValueError(f"{mhclo.name} : attache {i} illisible")
    return Accessoire(mhclo.stem, f, vt, fuv, s, b, d, ech)
