# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa | Maison Sauge 07. Voir une pièce seule : python essai.py TEXTURES module:fonction [sortie.jpg] [distance] [--gris]

La fonction rend une Toile, ou un dictionnaire de Toiles posées côte à côte. Rendu Blender, pas une image du jeu."""
import importlib
import sys
import time

import numpy as np

import atelier


def main(a):
    gris = "--gris" in a
    a = [x for x in a if x != "--gris"]
    textures, quoi = a[:2]
    sortie = a[2] if len(a) > 2 else "essai.jpg"
    loin = float(a[3]) if len(a) > 3 else 1.
    module, _, fonction = quoi.partition(":")
    atelier.table_rase()
    t0 = time.time()
    fait = getattr(importlib.import_module(module), fonction)()
    fait = fait if isinstance(fait, dict) else {fait.nom: fait}
    M = atelier.Matieres(textures)
    x, bas, haut = 0, [], []
    for nom, t in fait.items():
        P = t.tout()[0]
        b, h = P.min(0), P.max(0)
        o = atelier.objet(t, M, ombre=atelier.ombres([(t, np.eye(3), (0, 0, 0))], max(.01, (h - b).max() / 90))[0])
        o.location = (x - b[0], -(b[1] + h[1]) / 2, -b[2] if b[2] < -.02 else 0)
        print(f"{nom}: {t.triangles} triangles, taille {np.round(h - b, 3)}, bas {b[2]:.3f}, {len(t.creux)} collisions")
        bas.append((x, -(h - b)[1] / 2, 0)), haut.append((x + (h - b)[0], (h - b)[1] / 2, h[2] - min(0, b[2])))
        x += (h - b)[0] + max(.12, .15 * (h - b)[0])
    b, h = np.min(bas, 0), np.max(haut, 0)
    c, r = (b + h) / 2, np.linalg.norm(h - b) / 2
    atelier.sol_essai(0)
    atelier.jour(azimut=235, hauteur=34)
    d = np.array([.42, -1, .42])
    oeil = c + d / np.linalg.norm(d) * r * 3.1 * loin
    print("fabrique", round(time.time() - t0, 1), "s")
    atelier.rendu(sortie, oeil, c, 50, (1200, 800), 40, gris=gris)
    print("total", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1:])
