"""Traces de référence pour le portage en C++.

Chaque trace contient la composition, toutes les intentions envoyées et l'état
attendu à chaque seconde. Un portage est conforme s'il rejoue les intentions et
retrouve ces états, à la tolérance indiquée près.

    python -m tools.combat.traces           # vérifie
    python -m tools.combat.traces --write   # régénère après un changement voulu
"""
import argparse
import json
from pathlib import Path

from .bots import Bot, build
from .engine import Combat
from .reference import Reference

FILE = Path(__file__).resolve().parents[2] / "tests" / "combat" / "traces.json"
CASES = [
    dict(id="trio_archivist", seed=11, arena=16, seconds=60, skill=.75,
         party=[("blade", 8, "rare"), ("staff", 8, "rare"), ("bow", 8, "rare")], spawn=[("faceless_archivist", 1)]),
    dict(id="duo_watcher", seed=23, arena=16, seconds=60, skill=.9,
         party=[("axe", 12, "legendary"), ("necromancer", 12, "legendary")], spawn=[("forget_watcher", 1)]),
    dict(id="quay_starters", seed=5, arena=None, seconds=20, skill=.5,
         party=[(c, 1, "common") for c in ("blade", "axe", "staff", "necromancer", "bow")], spawn=[("keel_crab", 2), ("suture_mite", 3)]),
    # Dégâts entre coéquipiers activés : chacun pour soi.
    dict(id="allies_duel", seed=31, arena=12, seconds=40, skill=.7, versus="all",
         party=[(c, 10, "epic") for c in ("blade", "axe", "staff", "necromancer", "bow")], spawn=[]),
    # Boss du second palier : repousse, sol brûlant, boss immobile.
    dict(id="knot_heals", seed=21, arena=16, seconds=45, skill=.5,
         party=[(c, 16, "epic") for c in ("blade", "staff", "bow")], spawn=[("rust_knot", 1)]),
    dict(id="furnace_floor", seed=33, arena=17, seconds=45, skill=.75,
         party=[("axe", 18, "legendary"), ("necromancer", 18, "legendary")], spawn=[("furnace_foreman", 1), ("cast_hound", 1)]),
    # Deux boss à trait : l'un rend ce qu'on répète, l'autre ne cède qu'aux réponses.
    dict(id="echo_returns", seed=8, arena=18, seconds=45, skill=.55,
         party=[("staff", 20, "legendary"), ("bow", 20, "legendary")], spawn=[("beacon_echo", 1)]),
    dict(id="door_answers", seed=14, arena=17, seconds=75, skill=.9,
         party=[("blade", 20, "legendary"), ("staff", 20, "legendary"), ("axe", 20, "legendary")], spawn=[("first_knock", 1)]),
    # Une chaîne qui perd ses maillons quand on la coupe ; un chœur qui se reprend, et que le silence arrête.
    dict(id="chain_links", seed=19, arena=16, seconds=50, skill=.8,
         party=[("blade", 11, "epic"), ("staff", 11, "epic"), ("bow", 11, "epic")], spawn=[("chain_warden", 1), ("half_name", 1)]),
    dict(id="choir_hush", seed=27, arena=16, seconds=50, skill=.8,
         party=[("axe", 11, "epic"), ("staff", 11, "epic"), ("necromancer", 11, "epic")], spawn=[("drowned_choir", 1), ("stray_verse", 1)]),
]
OPS = ("move", "cast", "dodge", "potion")


def setup(ref, case):
    builds = case.get("builds") or [build(ref, *p) for p in case["party"]]
    fight = Combat(ref, case["seed"], arena=case["arena"])
    if case.get("versus") == "all":
        fight.versus = lambda a, b: True
    units = [fight.add_player(ref.character(**b), -6, i * 2) for i, b in enumerate(builds)]
    n = 0
    for creature_id, count in case["spawn"]:
        for _ in range(count):
            fight.add_creature(ref.creature(creature_id), 3, n * 2)
            n += 1
    return fight, units


def record(ref, case):
    fight, units = setup(ref, case)
    log = []
    for op in OPS:
        def wrapped(*args, _op=op, _fn=getattr(fight, op)):
            log.append([fight.tick, _op, [list(a) if type(a) is tuple else a for a in args]])
            return _fn(*args)
        setattr(fight, op, wrapped)
    bots = [Bot(fight, u, case["skill"], case["seed"] + i, duel="versus" in case) for i, u in enumerate(units)]
    states = []
    for _ in range(case["seconds"] * 20):
        for b in bots:
            b.think()
        fight.step()
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    return {**case, "party": [list(p) for p in case["party"]], "builds": [build(ref, *p) for p in case["party"]], "spawn": [list(s) for s in case["spawn"]], "intents": log, "states": states}


def replay(ref, trace):
    fight, _ = setup(ref, trace)
    states, i, log = [], 0, trace["intents"]
    for _ in range(trace["seconds"] * 20):
        while i < len(log) and log[i][0] == fight.tick:
            getattr(fight, log[i][1])(*log[i][2])
            i += 1
        fight.step()
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    return states


def same(a, b, tolerance=.002):
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(same(x, y, tolerance) for x, y in zip(a, b))
    if type(a) is float or type(b) is float:
        return abs(a - b) <= tolerance
    return a == b


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    ref = Reference.load()
    if a.write:
        rows = [record(ref, c) for c in CASES]
        FILE.write_text(json.dumps({"tolerance": .002, "traces": rows}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("Traces écrites :", FILE.name, FILE.stat().st_size, "octets")
        return
    data = json.loads(FILE.read_text(encoding="utf-8"))
    bad = [t["id"] for t in data["traces"] if not same(replay(ref, t), t["states"], data["tolerance"])]
    if bad:
        raise SystemExit("Traces différentes : " + ", ".join(bad))
    print("OK : %d traces rejouées à l'identique." % len(data["traces"]))


if __name__ == "__main__":
    main()
