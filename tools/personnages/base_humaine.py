"""Corps humain libre de droits (CC0) recalé sur le squelette du jeu.

Source : maillage de base et cibles de morphologie MakeHuman / MPFB2, publiés en CC0 1.0.
On les prend dans le paquet PyPI « anny » 0.6.2 (dossier anny/data/mpfb2, avec son LICENSE.md).
Rien de ces données n'est recopié dans le dépôt : voir README.md pour les télécharger.

Repère de travail de l'atelier : centimètres, Z vers le haut, le personnage regarde vers -Y
et sa main gauche est du côté +X (convention de Blender). Unreal inverse seulement l'axe Y.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np

NB_CORPS = 13380  # au-delà : vêtements d'aide, yeux, dents, cubes d'articulation


class BaseHumaine:
    def __init__(self, dossier: str | Path):
        self.dossier = Path(dossier)
        licence = (self.dossier / "LICENSE.md").read_text(encoding="utf-8", errors="replace")
        if "CC0" not in licence:
            raise RuntimeError("licence CC0 introuvable à côté des données : on s'arrête")
        self._lire_obj(self.dossier / "3dobjs" / "base.obj")
        rig = json.loads((self.dossier / "rigs/standard/rig.game_engine.json").read_text())
        self.rig = rig.get("bones", rig)
        poids = json.loads((self.dossier / "rigs/standard/weights.game_engine.json").read_text())
        self.poids = poids["weights"]

    def _lire_obj(self, chemin: Path) -> None:
        v, vt, faces, uvs, groupes, groupe = [], [], [], [], {}, ""
        for ligne in chemin.read_text(encoding="utf-8", errors="replace").splitlines():
            t = ligne.split()
            if not t:
                continue
            if t[0] == "v":
                v.append([float(x) for x in t[1:4]])
            elif t[0] == "vt":
                vt.append([float(x) for x in t[1:3]])
            elif t[0] in ("g", "o"):
                groupe = t[1] if len(t) > 1 else ""
            elif t[0] == "f":
                c = [s.split("/") for s in t[1:]]
                if len(c) != 4:
                    raise ValueError("le maillage de base ne doit contenir que des quadrilatères")
                groupes.setdefault(groupe, []).append(len(faces))
                faces.append([int(s[0]) - 1 for s in c])
                uvs.append([int(s[1]) - 1 for s in c])
        self.v_source = np.asarray(v, dtype=np.float64)
        self.vt = np.asarray(vt, dtype=np.float64)
        self.f = np.asarray(faces, dtype=np.int32)
        self.fuv = np.asarray(uvs, dtype=np.int32)
        self.groupes = {k: np.asarray(x) for k, x in groupes.items()}

    # ---- morphologie ---------------------------------------------------------------------
    def cible(self, nom: str) -> tuple[np.ndarray, np.ndarray]:
        chemin = self.dossier / "targets" / (nom + ".target.gz")
        idx, dep = [], []
        with gzip.open(chemin, "rt", encoding="utf-8", errors="replace") as fichier:
            for ligne in fichier:
                t = ligne.split()
                if len(t) == 4 and not ligne.startswith("#"):
                    idx.append(int(t[0]))
                    dep.append([float(x) for x in t[1:]])
        return np.asarray(idx, dtype=np.int64), np.asarray(dep, dtype=np.float64).reshape(-1, 3)

    def morphologie(self, reglages: dict[str, float]) -> np.ndarray:
        """Sommets (cm, repère de l'atelier) après application des cibles pondérées."""
        v = self.v_source.copy()
        for nom, force in reglages.items():
            idx, dep = self.cible(nom)
            np.add.at(v, idx, dep * force)
        # source : décimètres, Y vers le haut, regard vers +Z
        return np.column_stack([v[:, 0], -v[:, 2], v[:, 1]]) * 10.0

    def articulations(self, v: np.ndarray) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        """Tête et queue de chaque os du squelette MakeHuman, recalculées sur la morphologie."""
        cubes = {}

        def point(d):
            if d["strategy"] == "CUBE":
                nom = d["cube_name"]
                if nom not in cubes:
                    cubes[nom] = v[np.unique(self.f[self.groupes[nom]])].mean(0)
                return cubes[nom]
            return v[d["vertex_indices"]].mean(0)

        return {n: (point(b["head"]), point(b["tail"])) for n, b in self.rig.items()}

    def matrice_poids(self) -> tuple[list[str], np.ndarray]:
        noms = list(self.poids)
        w = np.zeros((len(self.v_source), len(noms)))
        for k, n in enumerate(noms):
            for i, p in self.poids[n]:
                w[int(i), k] = p
        s = w.sum(1, keepdims=True)
        return noms, np.divide(w, s, out=np.zeros_like(w), where=s > 0)
