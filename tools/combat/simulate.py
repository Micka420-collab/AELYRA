"""Simulations d'équilibrage : duels, donjon et butin.

    python -m tools.combat.simulate            # tableau complet
    python -m tools.combat.simulate --runs 40  # plus rapide
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from statistics import mean, median

from .bots import Bot, make
from .engine import Combat, Rng
from .loot import LootLedger
from .reference import Reference

LIMIT_S = 480
REF = None


def ref():
    global REF
    REF = REF or Reference.load()
    return REF


def fight(party, spawns, seed, arena=16, hp_mult=1.0, power_mult=1.0, limit=LIMIT_S, human=0.0, team=True, rule=None):
    """party : liste de (classe, niveau, rareté, adresse)."""
    r = ref()
    f = Combat(r, seed, arena=arena)
    f.set_room(rule, hp_mult, power_mult)
    bots = []
    for i, (cls, level, rarity, skill) in enumerate(party):
        u = f.add_player(make(r, cls, level, rarity), -9, (i - (len(party) - 1) / 2) * 2)
        bots.append(Bot(f, u, skill, seed + i, human=human, team=team))
    n = 0
    for creature_id, count in spawns:
        for _ in range(count):
            n += 1
            name, _, age = creature_id.partition("/")          # « keel_crab/doyen » : un âge précis
            f.add_creature(r.creature(name, age=age or "adult", hp_mult=hp_mult, power_mult=power_mult), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
    while f.outcome() is None and f.now < limit:
        for b in bots:
            b.think()
        f.step()
    return {"win": f.outcome() == "victory", "time": f.now, "deaths": sum(not b.u.alive for b in bots),
            "hp": mean(max(0, b.u.hp) / b.u.hp_max for b in bots), "dealt": {b.cls: b.u.dealt / max(1, f.now) for b in bots}}


def dungeon_run(args):
    """Un donjon entier. `tries` : nombre de défaites permises plus une, avec retour au dernier point de passage."""
    party, dungeon_id, seed, human, tries, team = (*args, 0.0, 1, True)[:6] if len(args) == 3 else (*args, *(1, True)[len(args) - 4:])
    dungeon_id, _, outcome = dungeon_id.partition("/")         # « dg_low_sluices/district_moved » : une version précise
    d, rooms = ref().dungeons[dungeon_id], ref().encounters(dungeon_id, outcome or None)
    hp, power = ref().group_scaling(dungeon_id, len(party))
    total, cleared, i, start, lost = 0.0, 0, 0, 0, 0
    while i < len(rooms):
        enc = rooms[i]
        if enc["checkpoint"]:
            start = i
        out = fight(party, [(s["creature_id"], s["count"]) for s in enc["spawn"]], seed * 101 + i + lost * 7001, d["arena_radius_m"],
                    hp * enc.get("hp_mult", 1), power, human=human, team=team, rule=enc.get("rule"))
        total += out["time"]
        if not out["win"] and lost + 1 < tries:
            lost, i = lost + 1, start
            continue
        if not out["win"]:
            return {"clear": False, "stopped_at": enc["id"], "cleared": cleared, "time": total}
        i += 1
        cleared = max(cleared, i)
    return {"clear": True, "stopped_at": None, "cleared": cleared, "time": total}


def duel_run(args):
    cls, level, rarity, skill, creature, seed = args
    return fight([(cls, level, rarity, skill)], [(creature, 1)], seed, limit=120)


TRIO = ("blade", "staff", "bow")
PARTIES = [
    ("Seul, niveau 8 rare", [("X", 8, "rare")]),
    ("Seul, niveau 10 épique", [("X", 10, "epic")]),
    ("Seul, niveau 12 légendaire", [("X", 12, "legendary")]),
    ("Duo épée et bâton, niveau 8 rare", [("blade", 8, "rare"), ("staff", 8, "rare")]),
    ("Trio épée, bâton, arc, niveau 8 rare", [(c, 8, "rare") for c in TRIO]),
    ("Trio hache, bâton, nécromancien, niveau 8 rare", [(c, 8, "rare") for c in ("axe", "staff", "necromancer")]),
    ("Trio sans soigneur, niveau 8 rare", [(c, 8, "rare") for c in ("blade", "axe", "bow")]),
    ("Trio peu équipé, niveau 6", [(c, 6, "uncommon") for c in TRIO]),
    ("Quatuor, niveau 8 rare", [(c, 8, "rare") for c in ("blade", "staff", "bow", "necromancer")]),
]


def dungeon_table(pool, runs, skills=(.5, .75, .95)):
    rows = []
    for name, base in PARTIES:
        for skill in skills:
            jobs = []
            for s in range(runs):
                classes = list(ref().classes)
                jobs.append(([(classes[s % 5] if c == "X" else c, lv, rar, skill) for c, lv, rar in base], "dg_memory_gallery", s + 1))
            out = list(pool.map(dungeon_run, jobs, chunksize=2))
            stops = {}
            for o in out:
                if o["stopped_at"]:
                    stops[o["stopped_at"]] = stops.get(o["stopped_at"], 0) + 1
            by_class = {}
            if base[0][0] == "X":
                for s, o in enumerate(out):
                    by_class.setdefault(list(ref().classes)[s % 5], []).append(o["clear"])
            rows.append({"party": name, "skill": skill, "clear": mean(o["clear"] for o in out),
                         "minutes": round(median(o["time"] for o in out if o["clear"]) / 60, 1) if any(o["clear"] for o in out) else None,
                         "stops": stops, "by_class": {k: round(mean(v), 2) for k, v in by_class.items()}})
    return rows


DUELS = [("keel_crab", 1, "common"), ("suture_mite", 2, "common"), ("ash_guard", 3, "uncommon"), ("drowned_ringer", 4, "uncommon"),
         ("strata_burrower", 5, "uncommon"), ("ash_maw", 6, "rare")]


def duel_table(pool, runs, skill=.6):
    rows = []
    for creature, level, rarity in DUELS:
        for cls in ref().classes:
            out = list(pool.map(duel_run, [(cls, level, rarity, skill, creature, s + 1) for s in range(runs)], chunksize=4))
            rows.append({"creature": creature, "level": level, "class": cls, "win": mean(o["win"] for o in out),
                         "seconds": round(median(o["time"] for o in out), 1), "hp_left": round(mean(o["hp"] for o in out), 2)})
    return rows


def loot_table(kills=20000):
    r = ref()
    rows = []
    for creature_id in r.loot_by_creature:
        ledger, seen, gold = LootLedger(r, Rng(4242)), {}, 0
        for n in range(kills):
            g, found = ledger.claim(n, "sim", creature_id, "blade")
            gold += g
            for item_id, _ in found:
                rarity = r.items[item_id]["rarity"]
                if item_id in r.equipment:
                    seen[rarity] = seen.get(rarity, 0) + 1
        rows.append({"creature": creature_id, "gold": round(gold / kills, 2), "gear": {k: round(v / kills, 4) for k, v in sorted(seen.items())}})
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=100)
    p.add_argument("--json")
    p.add_argument("--only", choices=("duels", "dungeon", "loot"))
    a = p.parse_args()
    out = {"runs": a.runs}
    with ProcessPoolExecutor() as pool:
        if a.only in (None, "duels"):
            out["duels"] = duel_table(pool, a.runs)
            for r in out["duels"]:
                print("{creature:16} n{level:<2} {class:12} {win:5.0%} {seconds:6.1f}s  PV {hp_left:.0%}".format(**r))
        if a.only in (None, "dungeon"):
            out["dungeon"] = dungeon_table(pool, a.runs)
            for r in out["dungeon"]:
                print("{party:48} {skill:.2f} {clear:5.0%} {time:>8} {stops} {by_class}".format(time="-" if r["minutes"] is None else f"{r['minutes']:.1f} min", **r))
        if a.only in (None, "loot"):
            out["loot"] = loot_table()
            for r in out["loot"]:
                print(r)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as h:
            json.dump(out, h, ensure_ascii=False, indent=2)
            h.write("\n")


if __name__ == "__main__":
    main()
