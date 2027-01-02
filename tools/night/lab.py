"""Le banc d'essai de la nuit : des joueurs artificiels contre les meutes de design/data/night.json, au niveau de chaque lieu.

    python -m tools.night.lab                  # le tableau de docs/production/NUIT.md, en une minute environ
    python -m tools.night.lab --zones          # zone par zone
    python -m tools.night.lab --skill 0.5      # des débutants
    python -m tools.night.lab --sans-arbre     # des personnages qui n'ont placé aucun point de Trame
    python -m tools.night.lab --elder 1.8:1.15 # une bête de la meute porte en plus cette vie et cette puissance
    python -m tools.night.lab --coups          # le plus gros coup possible dans chaque zone, calculé et non joué

Ce sont des programmes qui jouent, pas des personnes : ces taux comparent des réglages entre eux, ils ne promettent rien.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from statistics import mean, median

from tools.combat import balance
from tools.combat.bots import Bot, make
from tools.combat.engine import Combat
from tools.combat.simulate import ref

from .rules import MOST, ROOT, Night

CLASSES = ("blade", "axe", "staff", "necromancer", "bow")
PARTIES = {"seul": None, "duo": ("blade", "staff"), "trio": ("blade", "staff", "bow")}
COLUMNS = (("une", "seul"), ("meute", "seul"), ("meute", "duo"), ("meute", "trio"))
DAY_PACK = 3          # de jour, un camp de la carte compte trois bêtes en moyenne
TOP_LEVEL = 22        # aucun contenu du jeu ne dépasse ce niveau
LIMIT_S = 240


@lru_cache
def night():
    return Night()


@lru_cache
def zones():
    return {z["id"]: z for z in json.loads((ROOT / "design/data/zones.json").read_text("utf-8"))["records"]}


@lru_cache
def grounds():
    """Trois niveaux par zone qui a une meute : près de l'entrée, au milieu, au fond."""
    rows = zones()
    out = {}
    for name, z in night().zones.items():
        if z["pack"]:
            lo, hi = rows[name]["min_level"], min(TOP_LEVEL, rows[name]["max_level"])
            out[name] = tuple(round(lo + (hi - lo) * k / 6) for k in (1, 3, 5))
    return out


def gear(level):
    return "common" if level < 3 else "uncommon" if level < 6 else "rare" if level < 10 else "epic"


def beast(creature, level, moons, elder=(1, 1)):
    """La bête telle que le serveur la met dehors : Realm::vigor et Realm::mold dans native/zone/realm.cpp."""
    v = night().vigor(moons)
    power = max(1, min(v["power"], night().fair["power_max"] / ref().answer(level)[1]))
    stats = dict(ref().creature(creature, level=level, hp_mult=v["hp"] * elder[0], power_mult=power * elder[1]))
    stats["abilities"] = {k: {**a, "cooldown_s": a["cooldown_s"] * v["pause"]} for k, a in stats["abilities"].items()}
    return stats


def heaviest(zone, moons):
    """Le pire coup d'une bête de cette zone contre quelqu'un debout, du niveau du lieu : sa part d'une vie entière, puis d'où il vient.

    C'est le calcul du moteur au tirage le plus haut, à chaque niveau de la zone et pour chaque classe. Aucune partie n'est jouée.
    Ces personnes n'ont posé aucun point : un arbre ne fait que les rendre plus solides."""
    worst = (0.0,)
    for level in range(zones()[zone]["min_level"], zones()[zone]["max_level"] + 1):
        people = [(cls, make(ref(), cls, level, gear(level))) for cls in CLASSES]
        for creature in sorted(set(night().zones[zone]["pack"])):
            stats = beast(creature, level, moons)
            for name, ability in stats["abilities"].items():
                blow = stats["power"] * ability["power_pct"] / 100 * (1 + ref().combat["variance"])
                worst = max([worst, *((blow * 100 / (100 + who["armor"]) / who["hp"], level, creature, name, cls) for cls, who in people)])
    return worst


def fight(classes, level, skill, pack, moons, seed, elder=None, human=1.0):
    """(victoire, durée, plus gros coup reçu en part d'une vie entière)"""
    f = Combat(ref(), seed, arena=22)
    bots = []
    for i, (cls, tree) in enumerate(zip(classes, balance.sewn(classes))):  # les créatures grandissent avec les arbres : sans le sien, un robot vaut moins qu'une personne
        who = f.add_player(make(ref(), cls, level, gear(level), tree), -9, (i - (len(classes) - 1) / 2) * 2)
        bots.append(Bot(f, who, skill, seed + i, human=human))
    for n, creature in enumerate(pack, 1):
        f.add_creature(beast(creature, level, moons, elder if elder and n == 1 else (1, 1)), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
    biggest = 0.0
    while f.outcome() is None and f.now < LIMIT_S:
        for b in bots:
            b.think()
        for e in f.step():
            if e["kind"] == "damage" and (u := f.units.get(e["uid"])) and u.kind == "player":
                biggest = max(biggest, e["amount"] / u.hp_max)
    return f.outcome() == "victory", f.now, biggest


def play(job):
    (moons, foes, party, zone, _), level, skill, pack, seed, elder = job
    return job[0], fight(PARTIES[party] or (CLASSES[seed % len(CLASSES)],), level, skill, pack, moons, seed, elder)


def jobs(moons, runs, skill, elder=None):
    for zone, levels in grounds().items():
        row = night().zones[zone]
        if moons > row.get("most", MOST):
            continue
        pack = row["pack"][:night().levels[moons]["beasts"] or DAY_PACK]
        for s in range(runs):
            level, seed = levels[s % 3], s * 13 + 1
            for foes, party in COLUMNS:
                who = (pack[s % len(pack)],) if foes == "une" else pack
                yield (moons, foes, party, zone, s), level, skill, who, seed, elder


def measure(runs, skill, elder=None, moons=range(MOST + 1)):
    rows = defaultdict(list)
    todo = [job for m in moons for job in jobs(m, runs, skill, elder)]
    with ProcessPoolExecutor(initializer=balance.start, initargs=(balance.SEWN,)) as pool:
        for (m, foes, party, zone, _), result in pool.map(play, todo, chunksize=8):
            rows[m, foes, party, zone].append(result)
            rows[m, foes, party, "*"].append(result)
    return rows


def cell(results):
    won = [r[1] for r in results if r[0]]
    return f"{100 * mean(r[0] for r in results):.0f} %" + (f", {median(won):.0f} s" if won else "")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", type=int, default=15, help="parties par zone et par case")
    p.add_argument("--skill", type=float, default=.75, help="adresse, de 0 à 1")
    p.add_argument("--elder", help="vie:puissance en plus pour la première bête de la meute")
    p.add_argument("--zones", action="store_true")
    p.add_argument("--coups", action="store_true")
    p.add_argument("--sans-arbre", action="store_true", help="personnages sans aucun point de Trame")
    a = p.parse_args()
    balance.start(not a.sans_arbre)
    if a.coups:
        for moons in range(1, MOST + 1):
            for zone in (z for z in grounds() if moons <= night().zones[z].get("most", MOST)):
                share, level, creature, ability, cls = heaviest(zone, moons)
                print(f"{moons} lune(s), {zone} : {100 * share:.0f} % d'une vie, {ability} ({creature}, niveau {level}) sur {cls}")
        return
    rows = measure(a.runs, a.skill, tuple(map(float, a.elder.split(":"))) if a.elder else None)
    print(f"adresse {a.skill:.2f}, {a.runs} parties par zone et par case" + (f", une bête {a.elder} dans la meute" if a.elder else ""))
    for zone in ("*", *(grounds() if a.zones else ())):
        print(f"\n{'toutes les zones' if zone == '*' else zone}\n| | seul, une bête | seul, la meute | à deux | à trois | plus gros coup |\n|---|---|---|---|---|---|")
        for m in range(MOST + 1):
            cells = [rows[m, *c, zone] for c in COLUMNS]
            if all(cells):
                beasts = night().levels[m]["beasts"] or DAY_PACK
                print(f"| {('jour', 'une lune', 'deux lunes', 'trois lunes')[m]}, {beasts} bêtes | " + " | ".join(map(cell, cells)) + f" | {100 * max(r[2] for c in cells for r in c):.0f} % |")


if __name__ == "__main__":
    main()
