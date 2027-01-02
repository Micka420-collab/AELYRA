"""Traces de référence pour le moteur de zone en C++ (native/zone).

Le butin, le grand livre, la bourse de chasse et l'expérience existent en Python, où ils ont
été réglés, et en C++, où le jeu les exécute. Une trace garde des demandes et
la réponse de la version Python ; trace_test.cpp doit rendre les mêmes.

    python -m tools.zone.traces           # vérifie
    python -m tools.zone.traces --write   # régénère après un changement voulu
"""
import argparse
import json
import random
import zlib
from pathlib import Path
from types import SimpleNamespace

from ..combat.dice import Dice
from ..combat.engine import Rng
from ..combat.loot import LootLedger, pick_age, pick_variant
from ..combat import temper
from ..combat.reference import Reference, RuleError
from ..estate.evolution import Evolution
from ..estate.falls import SECOND, Falls
from ..estate.hunt import Hunt
from ..estate.world import MAX_AMOUNT, Refused, Rules, World

FILE = Path(__file__).resolve().parents[2] / "tests" / "zone" / "traces.json"
WHO = ("c:alix", "c:brune", "c:cyan")
HOLDERS = ("", "c:alix", "c:brune", "b:c:alix", "v:alix", "w:brune")
PURSE = {"after": "after_purse_mult", "days": "purse_days_per_week"}      # réglages qu'une trace peut changer


def write_loot(loot):
    gold, items = loot
    return ";".join([str(gold), *("%s*%d" % row for row in items)])


# -- butin ---------------------------------------------------------------------

def play_loot(ref, case):
    """Un seul générateur du début à la fin : un tirage de trop se voit sur tout ce qui suit."""
    rng = Rng(case["seed"])
    book, out = LootLedger(ref, rng), []
    for instance, who, creature, class_id, mult, *gold in case["claims"]:
        try:
            out.append(write_loot(book.claim(instance, who, creature, class_id, mult, *gold)))
        except RuleError as error:
            out.append("!" + str(error))
    return out, [pick_variant(ref, rng, c) for c in case["variants"]] + [pick_age(ref, rng, c, level, dict(*w)) for c, level, *w in case.get("ages", ())]


def loot_cases(ref, rng):
    creatures, classes = sorted(ref.loot_by_creature), sorted(ref.classes)
    hunts = []
    for n, creature in enumerate(creatures):
        for i in range(8):
            hunts.append(["w:%d" % (n * 8 + i), rng.choice(WHO), creature, rng.choice(classes), rng.choice((1, 1, 1.5, 3, .5))])
    rng.shuffle(hunts)
    # Rejouer une demande, réclamer la même bête pour une autre créature, se dire d'une classe ou d'une espèce qui n'existe pas.
    first = hunts[0]
    hunts += [first, [first[0], first[1], next(c for c in creatures if c != first[2]), first[3], 1], ["w:x", WHO[0], creatures[0], "bard", 1], ["w:y", WHO[0], "nobody", classes[0], 1]]
    # La chance protégée : la même personne insiste sur chaque table qui en a une.
    guarded = [c for c in creatures if ref.loot_by_creature[c].get("pity")]
    stubborn = [["p:%s:%d" % (c, i), WHO[i % 2], c, classes[i % len(classes)], 1] for c in guarded for i in range(24)]
    variants = [c for c in sorted(ref.creature_combat) for _ in range(6)]
    ages = [[c, level] for c in sorted(ref.creatures) for level in (0, 1, 2, 9) for _ in range(3)]
    ages += [[c, level, w] for c in sorted(ref.creatures) for level in (0, 9) for w in ([["elder", 60], ["doyen", 9]], [["adult", 0], ["young", 0]])]      # une nuit, puis un lieu sans jeunes
    old = [["w:%d" % i, WHO[0], c, classes[0], a["loot_mult"], a["gold_mult"]] for i, (c, a) in enumerate((c, a) for c in creatures[:12] for a in ref.ages.values())]
    return [dict(id="chasse", seed=7, claims=hunts, variants=variants), dict(id="âges", seed=12, claims=old, variants=[], ages=ages), dict(id="malchance", seed=41, claims=stubborn, variants=[])]


# -- grand livre -----------------------------------------------------------------

SECRET = b"traces de zone, rien a cacher ici"          # des essais rejouables : aucun vrai secret de serveur


def holdings(world):
    rows = ["%s=%d" % row for row in sorted(world.gold.items()) if row[1]]
    rows += ["%s/%s=%d" % (*key, qty) for key, qty in sorted(world.items.items()) if qty]
    return "|".join([*rows, "+%d" % (world.minted - world.burned)])


def play_ledger(rules, case):
    world, out = World(rules, Dice(SECRET, "traces de zone")), []
    for moves in case["moves"]:
        def act(rows=moves):
            for source, target, item, amount in rows:
                if item:
                    world.move(source or None, target or None, item, amount, "trace")
                else:
                    world.pay(source or None, target or None, amount, "trace")
        try:
            world.apply(act)
            answer = ""
        except Refused as error:
            answer = "!" + str(error)
        bad = world.audit()
        if bad:
            raise SystemExit("Le grand livre de référence est faux : " + ", ".join(bad))
        out.append("%s%08x" % (answer, zlib.crc32(holdings(world).encode())))
    return out


def ledger_cases(rules, rng):
    items = rng.sample(sorted(rules.items), 5) + ["not_an_item"]
    amounts = (0, 1, 1, 2, 3, 5, 8, 40, 250, MAX_AMOUNT, MAX_AMOUNT + 1, -1)

    def move():
        item = rng.choice(("", "", *items))
        amount = rng.choice(amounts) if rng.random() < .3 else rng.randint(1, 30)
        source = "" if rng.random() < .4 else rng.choice(HOLDERS)      # le monde donne souvent : sans cela tout serait refusé
        return [source, rng.choice(HOLDERS), item, amount]
    return [dict(id="echanges", moves=[[move() for _ in range(rng.choice((1, 1, 2, 3, 5)))] for _ in range(600)])]


# -- bourse de chasse ------------------------------------------------------------

class Drawn:
    """Butin imposé : seule la bourse est à l'essai."""
    claims = {}

    def __init__(self, creature):
        self.creature, self.gold = creature, 0

    def bonus(self, *_):
        return 1, 1

    def claim(self, *_):
        return self.gold, ()


def play_purse(rules, case):
    wild = rules.raw["economy"]["wild"]
    kept = dict(wild)
    wild.update({PURSE[k]: v for k, v in case["rules"].items()})
    try:
        world = World(rules, Dice(SECRET, "traces de zone"))
        prey = Drawn(next(k for k, r in sorted(rules.creatures.items()) if r["disposition"] == "hostile"))
        hunt, out = Hunt(world, prey), []
        for n, (hours, level, served, gold) in enumerate(case["kills"]):
            world.now, world.levels["c:alix"], prey.gold = hours, level, gold
            if served:
                world.apply(hunt.served, "c:alix")
            out.append(world.apply(hunt.slain, "c:alix", "blade", prey.creature, str(n))[0])
        return out
    finally:
        wild.clear()
        wild.update(kept)


def purse_cases(rng):
    def year(served, gold):
        hours, level, kills = 0., 1, []
        for _ in range(260):
            hours += rng.choice((.25, .25, .5, 3, 9, 26, 70 if served else 30))
            level = min(20, level + (rng.random() < .1))
            kills.append([hours, level, rng.random() < served, rng.randint(0, gold)])
        return kills
    return [dict(id="habitue", rules={}, kills=year(.05, 9)), dict(id="inconnu", rules={}, kills=year(0, 9)),
            dict(id="miettes", rules={"after": .35, "days": 3}, kills=year(.05, 40))]


# -- expérience -----------------------------------------------------------------

FACTS = {"main": "quest", "side": "quest", "raid": "dungeon"}             # gain -> fait, quand leurs noms diffèrent


def play_growth(ref, rules, case):
    """Une vie : ce qu'une personne fait, heure par heure. Rend ses points et son niveau après chaque fait."""
    world = World(rules, Dice(SECRET, "traces de zone"))
    life, out = Evolution(world, SimpleNamespace(entered={}), None, ref), []
    world.levels["c:alix"] = case["level"]
    for hours, kind, what, _ in case["facts"]:
        world.now = hours
        if kind == "creature":
            life.creature("c:alix", what)
        else:
            world.within(life.fact, "c:alix", FACTS.get(kind, kind), what)
        out.append("%d %d" % (life.points_of("c:alix"), life.level("c:alix")))
    return out


def growth_cases(ref, rules, rng):
    quests = [(("side", "main")[q["mandatory"]], q["id"], 0) for q in rules.raw["quests"]["records"]]
    beasts = [("creature", k, r["level"]) for k, r in sorted(rules.creatures.items()) if r["disposition"] == "hostile"]
    runs = [(kind, k, d["recommended_level"]) for k, d in sorted(ref.dungeons.items()) for kind in (("dungeon", "raid")[d["group_min"] > 1], "recited")]
    firsts = [("recipe", k, 0) for k in sorted(rules.recipes)] + [(kind, "%s_%d" % (kind, n), 0) for kind in ("mission", "event", "trail", "birth") for n in range(6)]

    def life(picks, steps):
        hours, facts = 0., []
        for _ in range(steps):
            hours += rng.choice((.05, .05, .25, 1, 7, 20))
            facts.append([hours, *rng.choice(rng.choice(picks))])
        return facts
    hunt = [[n * .01 + 24 * (n // 130), *rng.choice(beasts[:6])] for n in range(390)]      # trois jours au-delà du plafond
    return [dict(id="histoire", level=1, facts=[[n * 5., *row] for n, row in enumerate(quests)]), dict(id="chasse", level=1, facts=hunt),
            dict(id="vie", level=1, facts=life((quests, beasts, beasts, runs, firsts), 420)), dict(id="arrivee au niveau 20", level=20, facts=life((beasts, runs, firsts), 260))]


# -- chutes -----------------------------------------------------------------------

def play_falls(ref, rules, case):
    """Deux personnes qui reçoivent, tombent, dénouent et attendent. Rend, après chaque fait, les baluchons à terre et l'empreinte de tout ce qu'elles ont."""
    world = World(rules, Dice(SECRET, "traces de zone"))
    truces = SimpleNamespace(entered={}, fighting={}, calm=lambda who, seconds: True)
    falls, out = Falls(world, truces, SimpleNamespace(refuge={})), []
    falls.near = lambda who, place, metres: True
    starters = {i for c in ref.classes for i in ref.starter_gear(c).values()}
    falls.kept = {i for i in rules.items if temper.split(i)[0] in starters}
    for n, (kind, who, what, count) in enumerate(case["facts"]):
        said = ""
        if kind == "give":
            world.within(world.move, None, who, what, count, "trace")
        elif kind == "level":
            world.levels[who] = count
        elif kind == "fall":
            truces.entered[who] = (what,)
            falls.fallen("mort %d" % n, who, "là")
        elif kind == "wait":
            world.now += count
            falls.sweep()
        elif falls.bundles:
            bid = list(falls.bundles)[count % len(falls.bundles)]
            truces.entered[who] = (falls.bundles[bid]["place"][1],)
            try:
                world.within(falls.reach, who, bid)
                world.now += falls.r["untie_s"] * SECOND
                world.within(falls.untie, who, bid)
            except Refused:
                said = "!"
        bags = [",".join("%s*%d" % (i, q) for i in sorted(rules.items) if (q := world.count(p, i))) for p in WHO[:2]]
        left = [",".join("%s*%d" % row for row in sorted(b["goods"])) for b in falls.bundles.values()]
        out.append("%s%d %08x" % (said, len(left), zlib.crc32(("%s|%s" % ("|".join(bags), ";".join(left))).encode())))
    assert not world.audit()
    return out


def falls_cases(rules, rng):
    zones = {}
    for z in rules.zones.values():
        zones.setdefault(z["risk"], z["id"])
    seal, rare = rules.falls["fall"]["seal_item"], [i for i, r in sorted(rules.items.items()) if r["rarity"] in rules.falls["fall"]["returns_when_lost"]]

    def life(level, steps):
        facts = [["level", who, "", level] for who in WHO[:2]]
        for _ in range(steps):
            kind, who = rng.choice(("give", "give", "give", "fall", "fall", "untie", "wait")), rng.choice(WHO[:2])
            what = {"give": rng.choice([rng.choice(sorted(rules.items))] * 5 + [rng.choice(rare)] * 2 + [seal]), "fall": rng.choice(sorted(zones.values()))}.get(kind, "")
            facts.append([kind, who, what, {"wait": rng.choice((1, 23, 47, 80))}.get(kind, 1 if what == seal else rng.randint(1, 3))])
        return facts
    return [dict(id="avant le niveau 8", level=7, facts=life(7, 120)), dict(id="aguerris", level=20, facts=life(20, 400))]


# -- ensemble ----------------------------------------------------------------------

def play(ref, rules, data):
    for case in data["loot"]:
        case["expect"], case["drawn"] = play_loot(ref, case)
    for case in data["ledger"]:
        case["expect"] = play_ledger(rules, case)
    for case in data["purse"]:
        case["expect"] = play_purse(rules, case)
    for case in data["growth"]:
        case["expect"] = play_growth(ref, rules, case)
    for case in data["falls"]:
        case["expect"] = play_falls(ref, rules, case)
    return data


def record(ref, rules, seed=1):
    rng = random.Random(seed)
    return play(ref, rules, dict(loot=loot_cases(ref, rng), ledger=ledger_cases(rules, rng), purse=purse_cases(rng), growth=growth_cases(ref, rules, rng), falls=falls_cases(rules, random.Random(seed + 1))))


def verify(ref, rules, data):
    """Liste des écarts, vide si la version Python rend encore les mêmes réponses."""
    fresh = play(ref, rules, json.loads(json.dumps(data)))
    return ["%s, %s" % (kind, old["id"]) for kind in data for old, new in zip(data[kind], fresh[kind]) if old != new]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    ref, rules = Reference.load(), Rules.load()
    if a.write:
        data = record(ref, rules)
        FILE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"id":', '\n{"id":') + "\n", encoding="utf-8")
        return print("Traces écrites :", FILE.name, FILE.stat().st_size, "octets")
    data = json.loads(FILE.read_text(encoding="utf-8"))
    if bad := verify(ref, rules, data):
        raise SystemExit("Traces différentes : %s. Après un changement voulu : python -m tools.zone.traces --write" % " ; ".join(bad))
    print("OK : %d butins, %d échanges, %d chasses, %d faits et %d chutes rejoués à l'identique." % tuple(sum(len(c["expect"]) for c in data[k]) for k in ("loot", "ledger", "purse", "growth", "falls")))


if __name__ == "__main__":
    main()
