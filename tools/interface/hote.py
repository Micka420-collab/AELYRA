"""Cas de comparaison pour native/interface/host : ce que le C++ doit rendre à partir des mêmes états.

    python -m tools.interface.hote SORTIE.json

Les lignes attendues viennent de tools/story et de tools/combat, comme les données de la page d'essai.
"""
import json
import sys

from tools.interface import parcours, partie
from tools.interface.essais import inventaire

EVERY = 23          # un état sur 23 : assez pour croiser chaque chapitre, et rester sous quelques secondes


def stories():
    cases = []
    for voie in ("Yin", "Kwang", "Voyageur"):
        count = 0

        def watch(state, world, rows):
            nonlocal count
            count += 1
            if count % EVERY == 1:
                cases.append({"voie": state.voie, "lean": state.lean, "level": state.level, "flags": sorted(state.flags), "done": sorted(state.done),
                              "active": {q: [p.step, p.count] for q, p in state.active}, "week": world.week, "outcomes": dict(world.outcomes), "rows": list(rows.values())})
        parcours.play(voie, watch=watch)
    return cases


def bodies():
    ref, cases = inventaire.reference(), []
    for class_id, own in ref.classes.items():
        for level in (1, 2, 14, ref.combat["base"]["level_max"]):
            gear = {"weapon": own["starter_weapon"], **inventaire.WORN} if level > 1 else {"weapon": own["starter_weapon"]}
            try:
                ref.character(class_id, "yin", level, gear)
            except ValueError:
                gear = {"weapon": own["starter_weapon"]}
            trees = [None] + [ref.trame.follow(class_id, p["id"], level) for p in ref.trame.tree(class_id)["patterns"]] * (level == 14)
            for tree in trees:
                now = ref.character(class_id, "yin", level, gear, talents=tree)
                cases.append({"class": class_id, "voie": "yin", "level": level, "gear": gear, "talents": tree or "", "figures": {k: now[k] for k in ("hp", "power", "armor", "speed")},
                              "boosts": inventaire.body(ref, class_id, "yin", level, tree)["apports"]})
    return cases


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump({"stories": stories(), "bodies": bodies()}, f, ensure_ascii=False)
