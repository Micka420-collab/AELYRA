"""Traces de la nuit : des questions et les réponses de la version Python, que native/night/trace_test.cpp doit rendre aussi.

    python -m tools.night.traces           # vérifie
    python -m tools.night.traces --write   # régénère après un changement voulu
"""
import argparse
import copy
import json
import random

from .rules import DAY, HOUR, MOST, ROOT, Loop, Night, NightError

FILE = ROOT / "tests" / "night" / "traces.json"
# Une valeur changée dans la table, et rien d'autre : les deux versions doivent la refuser.
SPOILED = [
    ("schema_version", 2), ("world_seed", 0), ("world_seed", 8.5), ("world_seed", "813"), ("world_seed", None),
    ("watches.0.from_h", 24), ("watches.2.from_h", 20), ("watches.2.from_h", 11), ("watches.3.from_h", 21), ("watches.5.from_h", 13), ("watches.4.id", "late"), ("watches.1.name", ""), ("watches.1.line", None),
    ("moods.0.weight", -1), ("moods.0.weight", 1.5), ("moods.1.levels.1", 4), ("moods.1.levels.1", 1.5), ("moods.1.levels.0", True), ("moods", []),
    ("levels.0.hp", 0.5), ("levels.2.power", 1.95), ("levels.1.hp", 1.4), ("levels.1.power", 1.5), ("levels.1.pause", 0.95), ("levels.2.pause", 0.2), ("levels.1.senses", 1.1), ("levels.2.loot", 9), ("levels.1.loot", 1.2), ("levels.1.packs_pct", 30), ("levels.2.packs_pct", 101), ("levels.2.beasts", 4), ("levels.1.beasts", 4.5), ("levels.0.hp", None), ("levels", []),
    ("fair.power_max", 0.5), ("fair.loot_max", None), ("pack.pace_mps", 0), ("pack.pace_mps", None), ("pack.wait_m", 0), ("pack.call_m", -1), ("pack.call_s", 11), ("pack.shy_m", None), ("pack.seen_m", None), ("pack.seen_m", 39), ("pack.leash_keep_m", "3"),
    ("pack.formation_m", [[0, 0], [1, 1]]), ("pack.formation_m.0", [0]), ("pack.formation_m.0", [0, 31]),
    ("zones", []), ("zones.1.zone_id", "seed_fold"), ("zones.1.zone_id", ""), ("zones.0.most", 0), ("zones.0.most", 4), ("zones.7.always", "feast"), ("zones.1.pack", ["ash_maw"]), ("sheltered.0", "ash_ravine"), ("sheltered.1", "orea_underways"),
]


def spoil(data, path, value):
    data = copy.deepcopy(data)
    *way, last = [int(k) if k.isdigit() else k for k in path.split(".")]
    at = data
    for key in way:
        at = at[key]
    if value is None:
        del at[last]
    else:
        at[last] = value
    return data


def refuses(data):
    try:
        Night(data)
    except NightError:
        return True
    return False


def questions(night, rng):
    zones = [*night.zones, *night.sheltered, "orea_quay", "echo_arena", "nowhere"]
    edges = [h * HOUR + d for h in range(24) for d in (-1, 0, 1)]
    far = [rng.randrange(-5 * DAY, 2_000_000_000_000) for _ in range(40)]
    keys = ["night_%s_%02d" % (z, i) for z in ("ash_ravine", "breach") for i in range(9)]
    square = [[0, 0, 4], [120, 0, 5], [120, 0, 5], [130, 90, 9], [-10, 80, 2], [0, 0, 4]]
    return {
        "times": [*edges, *far],
        "prowling": [[rng.choice((night.seed, 1, 99)), rng.choice(zones), rng.randrange(0, 400 * DAY)] for _ in range(260)]
        + [[night.seed, z, d * DAY + h * HOUR] for z in night.zones for d in range(3) for h in (20, 21, 23, 27, 29)],
        "ranks": [[rng.choice((night.seed, 7)), rng.randrange(-3, 5000), rng.sample(keys, rng.randint(1, 9))] for _ in range(24)],
        "loops": [[night.seed, rng.randrange(0, 5000), rng.choice(keys), shape, [0, 1, rng.uniform(0, 480), rng.uniform(0, 480), -7.5, 1e5]]
                  for shape in (square, square[:3], [[3, 4, 5]], []) for _ in range(6)],
        "sight": [[aggro, leash, level] for aggro in (0, 8, 15, 28.5, 40) for leash in (0, 30, 35) for level in range(-1, MOST + 2)],
        "loot": [[rare, level] for rare in (1, 1.6, 4, 6, 12) for level in range(-1, MOST + 2)],
        "spoiled": [[path, value] for path, value in SPOILED],
    }


def answer(night, ask):
    out = {"times": [[night.watch(t), night.next(t), night.night_of(t), night.nightfall(night.night_of(t))] for t in ask["times"]]}
    out["prowling"] = [[night.prowling(zone, t, seed), night.mood(seed, zone, night.night_of(t))] for seed, zone, t in ask["prowling"]]
    out["ranks"] = []
    for seed, day, keys in ask["ranks"]:
        ranks = night.ranks(seed, day, keys)
        out["ranks"].append([ranks, [sum(night.out(level, r, len(keys)) for r in ranks) for level in range(MOST + 1)]])
    out["loops"] = []
    for seed, day, key, points, seconds in ask["loops"]:
        loop = Loop(points)
        rows = []
        for s in seconds:
            way = night.way(seed, day, key, loop.length)
            rows.append([*night.pack_at(seed, day, key, loop, s), *night.station(loop, way, s, 1), *night.station(loop, way, s, 11)])
        out["loops"].append([loop.length, rows])
    out["loot"] = [night.loot(rare, level) for rare, level in ask["loot"]]
    out["sight"] = [night.sight(*row) for row in ask["sight"]]
    out["spoiled"] = [refuses(spoil(night.data, path, value)) for path, value in ask["spoiled"]]
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write, night = parser.parse_args().write, Night()
    if write:
        ask = questions(night, random.Random(813))
        rows = {"note": "Produit par python -m tools.night.traces --write. Ne pas corriger à la main.", "ask": ask, "answer": answer(night, ask)}
        FILE.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    rows = json.loads(FILE.read_text("utf-8"))
    if answer(night, rows["ask"]) != rows["answer"]:
        raise SystemExit("La nuit a changé : relis le changement, puis python -m tools.night.traces --write")
    if not all(rows["answer"]["spoiled"]):
        raise SystemExit("Une table abîmée passe : %s" % [p for p, ok in zip(rows["ask"]["spoiled"], rows["answer"]["spoiled"]) if not ok])
    print("Nuit : %d réponses identiques, %d tables abîmées refusées." % (sum(len(v) for v in rows["answer"].values()), len(rows["answer"]["spoiled"])))


if __name__ == "__main__":
    main()
