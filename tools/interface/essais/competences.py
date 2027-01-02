"""Compétences d'essai : l'arbre de l'école en main, posé selon un arbre conseillé, et celui d'une école portée auparavant.

Deux niveaux viennent d'être gagnés : leurs points attendent. Les règles sont celles de tools/combat/talents.py, que le serveur de
zone relit en C++ ; `parties` donne d'autres moments d'une vie, du premier niveau au dernier.
"""
from functools import lru_cache
import json

from tools.combat.talents import Trame
from tools.interface import partie
from tools.interface.essais.inventaire import CLASS
from tools.interface.trame import CENTRES, ECART, POINTS, place
from tools.story.data import DATA

ECRAN = "Competences"


def read(name):
    return json.loads((DATA / f"{name}.json").read_text("utf-8"))


@lru_cache(maxsize=1)
def rules():
    return Trame(read("talents"))


def neighbour(i, dx, dy):
    """Le point que l'œil attend au bout d'une flèche, d'après les seules places à l'écran ; le point lui-même s'il n'y a rien par là.

    À gauche et à droite, le suivant sur la même ligne. En haut et en bas, le plus proche presque en face ; sans personne en face, la
    rangée d'après, au plus près.
    """
    x, y = place(i)
    ahead = [(k, *place(k)) for k in range(POINTS) if (place(k)[0] - x) * dx + (place(k)[1] - y) * dy > 0]
    near = [p for p in ahead if p[2] == y] if dx else [p for p in ahead if abs(p[1] - x) < ECART * 1.5] or ahead
    return min(near, key=lambda p: (abs(p[2] - y), abs(p[1] - x), abs(p[1] - CENTRES[1])), default=(i,))[0]


def sewn(trame, class_id, level, advice=0):
    """Ce que l'arbre conseillé de ce rang donne à ce niveau."""
    return trame.follow(class_id, trame.tree(class_id)["patterns"][advice]["id"], level)


def build(places, voie):
    trame, level, mine = rules(), partie.shared().game.world.levels[partie.ME], CLASS[voie]
    schools = list(trame.trees)
    before = schools[(schools.index(mine) + 2) % len(schools)]
    moment = lambda at, trees: {"classe": mine, "niveau": at, "arbres": {c: code for c, code in trees.items() if code}}
    top = trame.rules["strata"][-1]["level"] + 4
    return {
        "trame": moment(level, {mine: sewn(trame, mine, level - 2), before: sewn(trame, before, level - 4, 2)}),
        "parties": {
            "premier": moment(1, {}),
            "deux": moment(trame.rules["strata"][0]["level"], {}),
            "plein": moment(level, {mine: sewn(trame, mine, level)}),
            "maitre": moment(top, {c: sewn(trame, c, top, i % 3) for i, c in enumerate(schools)}),
        },
        # Ce que chaque arbre conseillé donne à un niveau : l'écran doit trouver la même chose.
        "conseils": {c: {str(at): [sewn(trame, c, at, i) for i in range(len(tree["patterns"]))] for at in (1, 2, 5, 6, 13, 14, 20, 24, 60)} for c, tree in trame.trees.items()},
        # Ce que le serveur d'essai relit : les mêmes règles, et la place de chaque point.
        "regles": {"points": trame.rules["points_per_level"], "etages": trame.rules["strata"], "couture": trame.rules["seam"], "rangs": trame.rules["ranks"], "maitres": trame.rules["masters_max"],
                   "long": read("realm")["requests"]["arg_bytes_max"]},
        "voisins": {name: [neighbour(i, *way) for i in range(POINTS)] for name, way in (("haut", (0, -1)), ("bas", (0, 1)), ("gauche", (-1, 0)), ("droite", (1, 0)))},
        "arbres": {c: [[n["kind"], *(n["between"] if "between" in n else (n["branch"], n["stratum"]))] for n in t["nodes"]] for c, t in trame.trees.items()},
    }
