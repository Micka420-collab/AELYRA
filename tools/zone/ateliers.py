"""Traces de l'atelier pour le moteur de zone en C++ (native/zone/workshop.cpp).

Recettes, démontage, trempe et ouvrage soigné existent deux fois : en Python, où ils
ont été réglés (tools/estate), et en C++, où le jeu les exécute. Une trace garde une
longue suite de demandes, bonnes ou mauvaises, et pour chacune la réponse de la version
Python suivie d'une empreinte de tout ce qui a pu changer : sacs, métiers, ouvrage en
cours, jour, premiers noms. native/zone/trace_test.cpp doit rendre les mêmes.

    python -m tools.zone.ateliers           # vérifie
    python -m tools.zone.ateliers --write   # régénère après un changement voulu
"""
import argparse
import json
import random
import zlib
from itertools import zip_longest
from pathlib import Path

from ..combat import temper
from ..combat.engine import Rng
from ..combat.reference import Reference
from ..estate.careful import GESTURES, Careful, gesture
from ..estate.forge import Forge
from ..estate.workshop import BATCH_MAX, Workshop
from ..estate.world import DATA, Refused, Rules, World

FILE = Path(__file__).resolve().parents[2] / "tests" / "zone" / "ateliers.json"
WHO = ("c:alix", "c:brune", "c:cleo")


class Street:
    """Des villes sans distance : chacun est là où l'essai le pose, sans groupe ni meubles à lui."""
    party_of = {}

    def __init__(self, rules):
        self.r, self.at = {c["id"]: c for c in rules.estate["cities"]}, None

    def here(self, who):
        return self.at

    def touching(self, a, b):
        return a == b

    def furnished(self, who, city, furniture):
        return False


class Bench:
    """Les trois modules de tools/estate, seuls : ni marché, ni estime, ni procédés perdus."""

    def __init__(self, ref, rules, case):
        self.w, self.street = World(rules, Rng(case["seed"])), Street(rules)
        self.shop = Workshop(self.w)
        self.forge = Forge(self.w, self.street, self.street, self.shop, {i for c in ref.classes for i in ref.starter_gear(c).values()})
        self.work = Careful(self.w, self.shop, self.street, self.street, self.forge)
        self.verbs = {"craft.make": self.shop.craft, "forge.undo": self.forge.undo, "forge.temper": self.forge.temper, "work.start": self.work.start, "work.play": self.work.play, "work.finish": self.work.finish}
        for who, start in zip(WHO, case["people"]):
            self.w.levels[who] = start["level"]
            self.shop.made.update({(who, trade): n for trade, n in start["made"].items()})
            self.w.apply(self._arrive, who, start)

    def _arrive(self, who, start):
        self.w.pay(None, who, start["gold"], "trace")
        for item_id, qty in start["bag"].items():
            self.w.move(None, who, item_id, qty, "trace")

    def ask(self, hours, who, city, verb, *args):
        self.w.now, self.street.at = hours, city
        try:
            said = self.w.apply(self.verbs[verb], WHO[who], *args)
        except Refused as error:
            return "!" + str(error)
        if type(said) is dict:
            return said["grade"] if "done" in said else "work"
        return said if type(said) is str else "loose_thread"

    def state(self):
        """Tout ce qu'une demande a pu changer, une ligne par fait, dans l'ordre de l'alphabet."""
        table = {"m:" + o["id"]: "m:" + who[2:] for who, o in self.work.open.items()}
        rows = ["%s=%d" % row for row in self.w.gold.items() if row[1]]
        rows += ["%s/%s=%d" % (table.get(holder, holder), item_id, qty) for (holder, item_id), qty in self.w.items.items() if qty]
        rows += ["%s made %s %d" % (*key, n) for key, n in self.shop.made.items() if n]
        rows += ["%s fame %s %d" % (*key, n) for key, n in self.work.fame.items()]
        rows += ["%s day %d %d" % (who, *day) for who, day in self.work.days.items()]
        rows += ["%s work %s*%d %d/%d/%d/%d %s>%s %s %d" % (who, *(o[k] for k in ("recipe", "count", "need", "hold", "form", "care", "mood", "next", "last", "signed"))) for who, o in self.work.open.items()]
        rows += ["first %s %s" % (feat, who) for feat, (who, _) in self.shop.firsts.items()]
        return "|".join(sorted(rows))


def play(ref, rules, data):
    for case in data["cases"]:
        bench, case["expect"] = Bench(ref, rules, case), []
        for hours, who, town, verb, *args in case["asks"]:
            answer = bench.ask(hours, who, data["towns"][town][0], verb, *args)
            bad = bench.w.audit()
            if bad:
                raise SystemExit("Le grand livre de référence est faux : " + ", ".join(bad))
            case["expect"].append("%s %08x" % (answer, zlib.crc32(bench.state().encode())))
    return data


# -- écrire des demandes ---------------------------------------------------------

def person(rules, level, skill, gold, bag):
    """`skill` : le niveau de métier, le même partout."""
    return dict(level=level, made={t: 5 * (skill - 1) ** 2 for t in sorted(rules.crafts["work"]["signatures"])}, gold=gold, bag=bag)


def plenty(rules, qty):
    """De quoi tout faire : chaque matière de chaque recette et de chaque trempe."""
    c = rules.crafts["temper"]
    return dict.fromkeys(sorted({x["item_id"] for r in rules.recipes.values() for x in r["inputs"]} | {t["component"] for t in c["tiers"]} | {b["item"] for b in c["beats"]} | {"loose_thread"}), qty)


def everything(ref, rules, towns):
    """Chaque recette une fois, chaque pièce jusqu'à sa dernière trempe, puis défaite."""
    gear = [e["id"] for e in rules.equipment["records"] if e["id"] in rules.items]
    case = dict(id="tout", seed=3, people=[person(rules, 24, 5, 10 ** 7, {**plenty(rules, 5000), **dict.fromkeys(gear, 1)})], asks=[])
    bench, asks, at = Bench(ref, rules, case), case["asks"], {t[0]: n for n, t in enumerate(towns)}
    for recipe_id in sorted(rules.recipes):
        asks.append([0, 0, 0, "craft.make", recipe_id, 1])
    for base in gear:
        item = base
        for _ in range(temper.most(rules.equipment["temper"], rules.items[base])):
            step = bench.forge.step(WHO[0], item)
            asks.append([0, 0, at[step["city"]], "forge.temper", item, step["fee"]])
            item = step["item"]
        asks.append([0, 0, 0, "forge.undo", item, 1])
    return case


def refusals(ref, rules, towns):
    """Chaque refus une fois, exprès : les parties au hasard qui suivent peuvent en oublier un."""
    made, law = {r["id"]: rules.items[r["output_item"]] for r in rules.recipes.values()}, rules.equipment["temper"]
    gear = {e["id"] for e in rules.equipment["records"]}
    pick = lambda good: next(i for i in sorted(made) if good(rules.recipes[i]["min_skill"], made[i]))
    hard, high = pick(lambda skill, item: skill > 1), pick(lambda skill, item: item["min_level"] > 1)
    piece, pile = pick(lambda skill, item: item["id"] in gear), pick(lambda skill, item: item["stack_limit"] > 1)
    axe, kept = made[piece]["id"], ref.starter_gear("blade")["weapon"]
    last = temper.name(axe, temper.most(law, rules.items[axe]))
    poor, rich = person(rules, 1, 5, 1, {**plenty(rules, 60), axe: 1}), person(rules, 24, 5, 10 ** 5, {**plenty(rules, 60), axe: 1, last: 1, kept: 1})
    case = dict(id="refus", seed=5, people=[poor, rich, person(rules, 24, 1, 10 ** 5, plenty(rules, 60))], asks=[])
    step, asks = Bench(ref, rules, case).forge.step(WHO[0], axe), case["asks"]
    here = next(n for n, t in enumerate(towns) if t[0] == step["city"])
    there = (here + 1) % len(towns)
    for who, town, *ask in (
            (0, 0, "craft.make", "r_nobody", 1), (0, 0, "craft.make", pile, 0), (2, 0, "craft.make", hard, 1), (0, 0, "craft.make", high, 1), (0, 0, "craft.make", pile, BATCH_MAX),
            (0, here, "forge.temper", "loose_thread", 1), (1, here, "forge.temper", last, 1), (0, there, "forge.temper", axe, step["fee"]), (0, here, "forge.temper", axe, step["fee"] - 1), (0, here, "forge.temper", axe, step["fee"]),
            (1, 0, "forge.undo", "loose_thread", 1), (1, 0, "forge.undo", kept, 1), (1, 0, "forge.undo", axe, 2),
            (1, 0, "work.play", "shape"), (1, 0, "work.finish"), (1, 0, "work.start", piece, 2), (1, 0, "work.start", piece, 1), (1, 0, "work.start", pile, 1),
            (1, 0, "work.play", "dance"), (1, 0, "work.play", "sign"), (1, 0, "work.play", "sign"), (1, 0, "work.finish"),
            *((1, 0, *ask) for _ in range(rules.crafts["work"]["per_day"] - 1) for ask in (("work.start", pile, 1), ("work.finish",))), (1, 0, "work.start", pile, 1)):
        asks.append([0, who, town, *ask])
    return case


class Visitor:
    """Quelqu'un qui demande tantôt juste, tantôt n'importe quoi, en regardant ce qu'il a sous les mains."""

    def __init__(self, ref, rules, towns, case):
        self.rng, self.rules, self.case = random.Random(case["seed"]), rules, case
        self.at = {t[0]: n for n, t in enumerate(towns)}
        self.bench = Bench(ref, rules, case)
        self.pieces = [e["id"] for e in rules.equipment["records"] if e["id"] in rules.items]

    def piece(self, who):
        mine = [i for (holder, i), n in self.bench.w.items.items() if holder == WHO[who] and n and temper.split(i)[0] in self.pieces]
        return self.rng.choice(mine) if mine and self.rng.random() < .85 else self.rng.choice([*self.pieces[:6], "loose_thread", "tide_axe_t9", "nobody", ""])

    def recipe(self, who):
        """Une recette à sa portée, le plus souvent."""
        able = [r for r in sorted(self.rules.recipes) if self._ready(WHO[who], r)]
        return self.rng.choice(able) if able and self.rng.random() < .85 else self.rng.choice((self.rng.choice(sorted(self.rules.recipes)), "r_nobody", ""))

    def _ready(self, who, recipe_id):
        try:
            return self.bench.shop.ready(who, recipe_id, 1)
        except Refused:
            return None

    def hand(self, o):
        """Le geste le plus utile à cet instant, sauf une fois sur huit."""
        if self.rng.random() < .12:
            return self.rng.choice((*GESTURES, "dance"))
        work, trade = self.bench.work, self.rules.recipes[o["recipe"]]["profession"]
        now, top = (o["hold"], o["form"], o["care"], work.moods[o["mood"]], o["last"], o["signed"]), work.r["grades"][-1]["care"]

        def worth(act):
            _, form, care, *_, good = gesture(work.r, trade, now, act)
            return 2.6 * (min(form, o["need"]) - min(o["form"], o["need"])) + min(care, top) - min(o["care"], top) + 1.8 * good
        return max((g for g in GESTURES if g != "sign" or not o["signed"]), key=worth)

    def idea(self, who):
        rng, o = self.rng, self.bench.work.open.get(WHO[who])
        town = rng.randrange(len(self.at))
        if o and rng.random() < .88:
            return (town, "work.finish") if rng.random() < .03 else (town, "work.play", self.hand(o))
        verb = rng.choices(("craft.make", "forge.undo", "forge.temper", "work.start", "work.play", "work.finish"), (20, 12, 28, 34, 3, 3))[0]
        count = rng.choice((1, 1, 1, 2, 3, 5, 10)) if rng.random() < .9 else rng.choice((0, -1, 11, BATCH_MAX, BATCH_MAX + 1, 10 ** 9))
        if verb == "craft.make":
            return town, verb, self.recipe(who), count
        if verb == "forge.undo":
            return town, verb, self.piece(who), rng.choice((1, 1, 1, count))
        if verb == "work.start":
            return town, verb, self.recipe(who), rng.choice((1, 1, count))
        if verb == "work.play":
            return town, verb, rng.choice(GESTURES)
        if verb == "work.finish":
            return town, verb
        item = self.piece(who)
        try:
            step = self.bench.forge.step(WHO[who], item)
        except Refused:
            return town, verb, item, 1
        return self.at[step["city"]] if rng.random() < .85 else town, verb, item, step["fee"] if rng.random() < .9 else step["fee"] + rng.choice((-1, 1, 1000))

    def stroll(self, length, patience):
        hours = 0
        for _ in range(length):
            who = self.rng.randrange(len(self.case["people"]))
            hours = round(hours + self.rng.choice(patience), 2)
            town, *ask = self.idea(who)
            self.bench.ask(hours, who, list(self.at)[town], *ask)
            self.case["asks"].append([hours, who, town, *ask])
        return self.case


def record(ref, rules):
    zones = {r["id"]: r["zone_id"] for r in json.loads((DATA / "npcs.json").read_text("utf-8"))["records"]}
    towns = [[t["city"], zones[t["npc"]], t["npc"]] for t in rules.crafts["temper"]["tiers"]]      # ville, zone et personne qui trempe
    gear = [e["id"] for e in rules.equipment["records"] if e["id"] in rules.items]
    master = person(rules, 24, 5, 10 ** 6, {**plenty(rules, 600), **dict.fromkeys(gear, 2)})
    learner = person(rules, 24, 3, 10 ** 5, {**plenty(rules, 200), **dict.fromkeys(gear, 1)})
    novice = person(rules, 4, 5, 90, {**plenty(rules, 9), "iron_suture": 2, "tide_axe": 1, "woven_boots": 2, "phoenix_saber": 1})
    arrival = person(rules, 24, 1, 10 ** 4, plenty(rules, 60))
    cases = [refusals(ref, rules, towns), everything(ref, rules, towns)]
    for name, seed, people, length, patience in (("maitre", 11, [master], 700, (0, 0, .1, .2, 1, 3)), ("trois", 23, [learner, novice, arrival], 900, (0, 0, .1, .5, 2)), ("fatigue", 37, [master], 260, (0,))):
        cases.append(Visitor(ref, rules, towns, dict(id=name, seed=seed, people=people, asks=[])).stroll(length, patience))
    return play(ref, rules, dict(towns=towns, cases=cases))


def verify(ref, rules, data):
    """Liste des écarts, vide si la version Python rend encore les mêmes réponses."""
    fresh = play(ref, rules, json.loads(json.dumps(data)))
    first = lambda old, new: next((n for n, (a, b) in enumerate(zip_longest(old["expect"], new["expect"]), 1) if a != b), 0)
    return ["%s, demande %d" % (old["id"], n) for old, new in zip(data["cases"], fresh["cases"]) if (n := first(old, new))]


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
        raise SystemExit("Traces différentes : %s. Après un changement voulu : python -m tools.zone.ateliers --write" % " ; ".join(bad))
    print("OK : %d demandes à l'atelier rejouées à l'identique." % sum(len(c["expect"]) for c in data["cases"]))


if __name__ == "__main__":
    main()
