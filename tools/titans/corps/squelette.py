"""Le squelette d'un Titan, tiré de design/data/world/ronde.json : le même qui sert à sculpter, à habiller et à marcher.

Repère de Blender : x vers la tête, y vers bâbord, z vers le haut, origine au sol sous le centre de la grand-place.
Le plan et la Ronde ont leur y vers tribord : c'est ici, et nulle part ailleurs, qu'on retourne le signe.

La pose de repos est celle du milieu de l'appui : chaque pied à l'aplomb de sa hanche, enfoncé dans son empreinte.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[3]
RONDE = json.loads((RACINE / "design/data/world/ronde.json").read_text())


@dataclass(frozen=True)
class Os:
    nom: str
    parent: str | None
    tete: tuple            # articulation
    queue: tuple           # bout de l'os
    rayon: float = 20.0    # portée de la chair autour de l'os, pour la peau


@dataclass(frozen=True)
class Jambe:
    nom: str               # avant_g, avant_d, milieu_g...
    x: float
    y: float               # hanche, bâbord positif
    z: float
    cuisse: float
    tibia: float
    cheville: float
    genou: int             # sens du genou : +1 vers la tête, -1 vers la queue
    piste: float           # décalage latéral de l'empreinte, bâbord positif
    rayon: float
    enfonce: float
    appui: float
    decalage: float        # part de foulée


def marcheur(ident: str) -> dict:
    return next(w for w in RONDE["walkers"] if w["id"] in (ident, f"titan_{ident}"))


def jambes(ident: str) -> list[Jambe]:
    w = marcheur(ident)
    n = len(w["hips"])
    rangs = {2: ("avant", "arriere"), 3: ("avant", "milieu", "arriere")}[n]
    out = []
    for rang, h in zip(rangs, w["hips"]):
        for cote, s in (("g", 1), ("d", -1)):
            t = next(t for t in w["tracks"] if (-t["lateral_m"] > 0) == (s > 0))
            out.append(Jambe(f"{rang}_{cote}", h["strides"] * w["stride_m"], s * h["y_m"], h["z_m"], h["thigh_m"], h["shank_m"], h["ankle_m"],
                             h["knee"], -t["lateral_m"], t["radius_m"], t["depth_m"], t["stance"], t["offset"]))
    return out


def plier(hanche, cheville, a, b, sens) -> np.ndarray:
    """Le genou d'une jambe à deux os. `sens` : direction, en vecteur, vers laquelle il pointe."""
    h, c = np.asarray(hanche, float), np.asarray(cheville, float)
    d = c - h
    lo = min(np.linalg.norm(d), (a + b) * 0.9995)
    u = d / np.linalg.norm(d)
    p = (a * a - b * b + lo * lo) / (2 * lo)
    v = np.asarray(sens, float) - u * np.dot(sens, u)
    v /= np.linalg.norm(v)
    return h + u * p + v * math.sqrt(max(0.0, a * a - p * p))


def squelette(ident: str = "ostrelle") -> list[Os]:
    """La liste des os, parents d'abord."""
    f = FORMES[ident]
    pont = marcheur(ident)["deck_m"]
    os_ = [Os("racine", None, (0, 0, 0), (0, 0, 60), 0), Os("dos", "racine", (0, 0, pont - 80), (120, 0, pont - 80), 150)]

    def chaine(nom, parent, points, rayons):
        for k in range(len(points) - 1):
            os_.append(Os(f"{nom}_{k + 1}", parent if k == 0 else f"{nom}_{k}", tuple(points[k]), tuple(points[k + 1]), rayons[k]))
    chaine("cou", "dos", f["cou"], f["cou_r"])
    os_.append(Os("tete", f"cou_{len(f['cou']) - 1}", tuple(f["cou"][-1]), tuple(f["museau"]), 50))
    os_.append(Os("machoire", "tete", tuple(f["machoire"][0]), tuple(f["machoire"][1]), 30))
    chaine("queue", "dos", f["queue"], f["queue_r"])
    chaine("cloche", f["cloche_porte"], f["cloche"], [20] * (len(f["cloche"]) - 1))
    for j in jambes(ident):
        hanche = np.array([j.x, j.y, j.z])
        cheville = np.array([j.x, j.piste, j.cheville - j.enfonce])
        genou = plier(hanche, cheville, j.cuisse, j.tibia, (j.genou, 0, 0))
        sole = np.array([j.x, j.piste, -j.enfonce])
        os_ += [Os(f"cuisse_{j.nom}", "dos", tuple(hanche), tuple(genou), 66), Os(f"tibia_{j.nom}", f"cuisse_{j.nom}", tuple(genou), tuple(cheville), 58),
                Os(f"pied_{j.nom}", f"tibia_{j.nom}", tuple(cheville), tuple(sole), 60), Os(f"griffes_{j.nom}", f"pied_{j.nom}", tuple(sole + (18, 0, 8)), tuple(sole + (j.rayon + 6, 0, 2)), 20)]
    return os_


# Ce que la Ronde ne fixe pas : le cou, la tête, la queue et la cloche. C'est la silhouette de chacun.
FORMES = {
    "ostrelle": {
        "cou": [(470, 0, 332), (506, 0, 330), (542, 0, 334), (576, 0, 344), (608, 0, 356), (640, 0, 367), (668, 0, 376)], "cou_r": [84, 78, 72, 66, 60, 56],
        "museau": (802, 0, 340), "machoire": [(676, 0, 350), (790, 0, 324)],
        "queue": [(-470, 0, 338), (-512, 0, 336), (-552, 0, 328), (-590, 0, 316), (-626, 0, 301), (-660, 0, 284), (-692, 0, 266), (-726, 0, 248), (-760, 0, 234)],
        "queue_r": [70, 62, 54, 46, 38, 30, 23, 17],
        "cloche_porte": "cou_4", "cloche": [(604, 0, 300), (604, 0, 282), (604, 0, 232)],
    },
}


if __name__ == "__main__":
    for o in squelette():
        print(f"{o.nom:20s} {str(o.parent):18s} {[round(float(x), 1) for x in o.tete]} -> {[round(float(x), 1) for x in o.queue]}  r {o.rayon}")
