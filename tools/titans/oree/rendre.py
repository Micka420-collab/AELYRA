"""Rendu de contrôle depuis le Pont coupé, par Cycles, et comparaison avec l'image du README.

    python -m tools.titans.oree.rendre SORTIE [large|tete] [echantillons] [soleil : contre|cote]

La caméra est celle que la carte a retrouvée : œil (1280 ; 1290 ; 107), horizon à la ligne 285 d'une image de 1500 × 500, focale 681 points.
Un rendu Blender n'est pas une capture du jeu.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

from tools.titans import rendu as R
from .lieux import ici

OEIL, AVANT, DROITE = np.array((1280., 1290., 107.)), np.array((.1866, -.9824, 0.)), np.array((-.9824, -.1866, 0.))
D = ici("")


def lots(quoi=("peau", "oeil", "mousse")):
    out = []
    if "peau" in quoi:
        z = np.load(D + "livre.npz")
        for p, nom in enumerate(("Tete", "Cou")):
            q = z["pl"] == p
            F = z["F"][q]
            k, i = np.unique(F, return_inverse=True)
            out.append({"nom": nom, "P": z["M"][k], "T": i.reshape(-1, 3), "N": z["N"][F], "UV": z["UV"][q], "cartes": [D + f"{nom}_{c}.png" for c in ("BC", "N", "ORM")]})
    for nom, f in (("oeil", "Oeil"), ("mousse", "Mousse")):
        if nom in quoi:
            z = np.load(D + nom + ".npz")
            out.append({"nom": nom, "P": z["P"], "T": z["T"], "N": z["N"], "UV": z["UV"], "cartes": [D + f"{f}_{c}.png" for c in ("BC", "N", "ORM")],
                        **({"clair": z["C"][:, 0], "translucide": .45} if nom == "mousse" else {"eclat": D + "Oeil_eclat.png", "force": .55})})
    if "vie" in quoi:
        z = np.load(D + "vie.npz")
        out.append({"nom": "vie", "P": z["P"], "T": z["T"], "N": z["N"], "UV": z["UV"], "cartes": [D + f"Vie_{c}.png" for c in ("BC", "N", "ORM")], "clair": z["C"][:, 0], "translucide": .25})
    if "sol" in quoi:
        out.append(sol())
    for f in sys.argv[5:]:                                               # pièces de plus : npz qui portent le nom de leurs cartes
        if f in ("vie", "sol", "nu"):
            continue
        z = np.load(f, allow_pickle=True)
        out.append({"nom": f, **{k: z[k] for k in ("P", "T", "N", "UV")}, "cartes": [str(c) for c in z["cartes"]]})
    return out


def sol():
    """Le sol de la carte, pour voir la pièce dans son décor : une teinte par nature de terrain."""
    from tools.titans.corps.patine import teinte
    from . import socle
    z = np.load(socle.CARTE + "SM_Oree_Sol.npz")
    noms = {"herbe": "#5E6B2C", "terre": "#6B5844", "roche": "#77706A", "carapace": "#857C72", "sable": "#A3916F", "vase": "#4E4A40", "cendre": "#5A5654", "pave": "#8E867A"}
    k = np.argmax(np.stack([z[n] for n in noms], 1), 1)
    bc = np.repeat(np.repeat(np.stack([teinte(c) for c in noms.values()])[None], 8, 0), 8, 1)
    n, orm = np.zeros_like(bc), np.zeros_like(bc)
    n[:], orm[:] = (.5, .5, 1), (1, .9, 0)
    for s, a in (("BC", bc), ("N", n), ("ORM", orm)):
        Image.fromarray((a * 255 + .5).astype(np.uint8)).save(D + f"Sol_{s}.png")
    F = z["F"]
    c = np.median(k[F], axis=1).astype(int)
    u = np.stack([np.repeat(((c + .5) / 8)[:, None], 3, 1), np.full((len(F), 3), .5)], 2)
    return {"nom": "sol", "P": z["V"].astype(np.float32), "T": F, "N": z["normale"][F], "UV": u, "cartes": [D + f"Sol_{s}.png" for s in ("BC", "N", "ORM")]}


def vers(px, py):
    """Direction du monde d'un point de l'image de 1500 × 500."""
    d = AVANT + DROITE * (px - 750) / 681 + np.array((0, 0, 1.)) * (285 - py) / 681
    return d / np.linalg.norm(d)


if __name__ == "__main__":
    sortie, cadre = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "tete")
    ech, lum = int(sys.argv[3]) if len(sys.argv) > 3 else 16, sys.argv[4] if len(sys.argv) > 4 else "cote"
    soleil = {"contre": (13.2, 266.4), "cote": (20.0, 28.0)}[lum]
    a, b, c, d = {"tete": (700, 110, 1130, 400), "large": (560, 95, 1420, 400), "oeil": (835, 130, 935, 200)}[cadre]
    v = vers((a + b * 0 + c) / 2, (b + d) / 2)
    larg = 2 * math.tan(math.acos(np.clip(vers(a, (b + d) / 2) @ vers(c, (b + d) / 2), -1, 1)) / 2) * 1.02
    taille = {"tete": (1290, 870), "large": (1500, 532), "oeil": (900, 630)}[cadre]
    taille = tuple(int(v * float(os.environ.get("TAILLE", "1"))) for v in taille)
    coul, lieu, o, s = R.rendre(lots((("peau", "oeil", "mousse") if "nu" not in sys.argv[5:] else ("peau", "oeil")) + tuple(a for a in sys.argv[5:] if a in ("vie", "sol"))), "/tmp/_r", OEIL, OEIL + 1000 * v, 36 / larg, taille, soleil, ech, force_ciel=.60, force_soleil=5.0)
    np.savez(sortie + ".npz", c=coul.astype(np.float16), lieu=lieu.astype(np.float32), o=o, vers=s)
    im = R.developper(R.brumer(coul, lieu, o, vers=s, pres=1 / 9000, sol=1 / 2600, epaisseur=26.0, clair=.75), exposition=-.75, chaleur=.10, contraste=1.12)
    Image.fromarray(im).save(sortie + ".png")
    print(sortie, im.shape)
