"""Ce que les gens de l'année simulée font de leurs mains : s'habiller, tremper, démonter, soigner un ouvrage, troquer, commander, chercher.

Branché sur `economy.Year`. Comme là-bas, tout passe par les vraies commandes ; seules les envies sont inventées.
"""
from collections import Counter
from itertools import permutations
from random import Random
from statistics import median

from ..combat import temper


class Makers:
    def __init__(self, year, seed):
        self.y, self.g, self.w, self.rules, self.rng = year, year.g, year.w, year.rules, Random(seed)
        self.forge, self.lost = self.g.forge, self.g.lost
        self.pieces = [i for i in self.rules.items if temper.split(i)[0] in self.forge.gear]
        self.worn = {}                             # personnage -> {emplacement: pièce portée}
        self.recipe = {r["output_item"]: r for r in self.rules.recipes.values()}
        self.guesses = {}                          # (personnage, procédé) -> réponses encore possibles
        self.did, self.grades, self.first_found = Counter(), Counter(), {}

    # -- porter ---------------------------------------------------------------------
    def strength(self, item_id):
        base, tier = temper.split(item_id)
        return self.forge.gear[base]["item_level"] * self.rules.equipment["rarity_mult"][self.rules.items[base]["rarity"]] * temper.gain(self.forge.law, tier)

    def outfit(self, p):
        """Chacun porte ce qu'il a de mieux."""
        worn, level = {}, self.w.levels[p.id]
        for i in self.pieces:
            if self.w.items.get((p.id, i), 0) > 0 and self.rules.items[i]["min_level"] <= level:
                e = self.forge.gear[temper.split(i)[0]]
                if e["class_id"] in (None, p.cls) and (e["slot"] not in worn or self.strength(i) > self.strength(worn[e["slot"]])):
                    worn[e["slot"]] = i
        self.worn[p.id] = worn

    def keeps(self, p, item_id):
        """Pièces que cette personne ne met pas en vente : ce qu'elle porte, et de quoi tremper."""
        kept = item_id in self.worn.get(p.id, {}).values()
        if item_id == "loose_thread":
            return 25
        return 3 if item_id.startswith("beat_") else int(kept)

    # -- la forge ---------------------------------------------------------------------
    def undo(self, p):
        """Démonte ce qui vaut plus en fil qu'en vitrine, ou tout ce qui traîne quand le fil manque."""
        thread = self.y.price("loose_thread")
        for i in self.pieces:
            spare = self.w.items.get((p.id, i), 0) - self.keeps(p, i)
            if spare > 0 and temper.split(i)[0] not in self.forge.kept:
                short = self.w.count(p.id, "loose_thread") < 12
                if self.y.price(i) * (.35 if short else .8) < self.forge.threads(i) * thread and self.y.do(p, "forge.undo", i, spare):
                    self.did["démontées"] += spare

    def temper(self, p):
        for slot, item in sorted(self.worn[p.id].items(), key=lambda x: x[0] != "weapon"):
            base, tier = temper.split(item)
            if tier >= temper.most(self.forge.law, self.rules.items[base]):
                continue
            step, here = self.forge.step(p.id, item), self.g.cities.of(p.id)
            if self.w.gold[p.id] < step["fee"] + 80:
                continue
            for need, qty in step["asks"].items():
                lack = qty - self.w.count(p.id, need)
                if lack > 0:
                    self.y.shop(p, need, lack, self.y.price(need) * 1.3)
                    lack = qty - self.w.count(p.id, need)
                if lack > 0 and need in self.recipe and len(self.g.orders.mine.get(self.g.orders.account(p.id), ())) < 2:
                    price = min(self.g.orders.dearest(need), round(self.y.price(need) * 1.15))
                    if self.w.gold[p.id] > price * lack + 100 and self.y.do(p, "order.seek", need, lack, price):
                        self.did["commandes"] += 1
            if self.g.cities.touching(here, step["city"]):
                new = self.y.do(p, "forge.temper", item, step["fee"])
                if new:
                    self.worn[p.id][slot] = new
                    self.did["trempe %d" % step["tier"]] += 1

    # -- l'établi -----------------------------------------------------------------------
    @staticmethod
    def hand(o, trade):
        """Lit l'humeur comme n'importe qui : façonner si elle est souple, soigner si elle est claire, attendre si elle boude."""
        short = o["form"] < o["need"]
        if not o["signed"] and o["hold"] <= 3:
            return "sign"
        if o["mood"] == "bright" or not short and o["mood"] != "sulky":
            return "polish"
        return "rest" if o["mood"] == "sulky" and o["hold"] > 2 else "shape" if short else "polish"

    def work(self, p, recipe, count):
        o = self.y.do(p, "work.start", recipe["id"], count)
        while o and "done" not in o:
            o = self.y.do(p, "work.play", self.hand(o, recipe["profession"]))
        if o:
            self.grades[o["grade"]] += 1
        return o

    def answer(self, p):
        """Une personne de métier livre les commandes qu'elle sait honorer."""
        for oid, row in sorted(self.g.orders.open.items(), key=lambda x: -x[1]["price"])[:12]:
            if "item" not in row or row["qty"] == 0 or row["owner"] == p.id:
                continue
            recipe = self.recipe[row["item"]]
            if self.w.count(p.id, row["item"]) < row["qty"] and self.g.workshop.skill(p.id, recipe["profession"]) >= recipe["min_skill"]:
                self.y.gather_for(p, recipe)
                self.y.do(p, "craft.make", recipe["id"], 1)
            n = min(row["qty"], self.w.count(p.id, row["item"]))
            if n and self.y.do(p, "order.fill", oid, n, row["price"], self.g.cities.courier(p.id, row)) is None and oid in self.g.orders.open and self.g.orders.open[oid]["qty"] < row["qty"]:
                self.did["livraisons"] += 1

    def collect(self, p):
        for oid in self.g.orders.mine.get(self.g.orders.account(p.id), ()):
            row = self.g.orders.open[oid]
            if self.w.count("o:" + oid, row["item"]) or row["qty"] == 0 or self.w.now >= row["until"]:
                self.y.do(p, "order.take", oid, self.g.cities.courier(p.id, row))

    # -- le comptoir ----------------------------------------------------------------------
    def stall(self, p):
        city = self.g.cities.of(p.id)
        for row in list(self.g.stalls.today(city).values()):
            if all(self.w.count(p.id, i) >= n + (0 if "esteem" in row else 40) for i, n in row["ask"].items()) and self.y.do(p, "stall.swap", row["id"], 1):
                self.did["demandes" if "esteem" in row else "trocs"] += 1
        if self.y.do(p, "stall.gift", city):
            self.did["présents"] += 1

    # -- les procédés perdus ------------------------------------------------------------------
    def seek(self, p):
        for pid, row in self.lost.rows.items():
            who = self.lost.account(p.id)
            if (who, pid) in self.lost.known or not self.g.cities.touching(self.g.cities.of(p.id), row["city"]):
                continue
            if self.y.do(p, "lost.learn", pid, row["fee_gold"]) is None and (who, pid) in self.lost.known:
                self.did["leçons"] += 1
                continue
            left = self.guesses.setdefault((p.id, pid), list(permutations(row["among"], self.lost.r["slots"])))
            for _ in range(self.lost.left(p.id)):
                guess = self.rng.choice(left)
                for i in guess:
                    if not self.w.count(p.id, i):
                        self.y.shop(p, i, 1, self.y.price(i) * 1.5)
                said = self.y.do(p, "lost.try", pid, list(guess))
                if said is None:
                    break
                self.did["essais"] += 1
                if said["found"]:
                    self.first_found.setdefault(pid, int(self.w.now // 24) + 1)
                    break
                same = lambda x: sum(a == b for a, b in zip(guess, x))
                self.guesses[(p.id, pid)] = left = [x for x in left if x != guess and same(x) == said["placed"] and len(set(guess) & set(x)) - same(x) == said["strayed"]]

    # -- la journée ------------------------------------------------------------------------------
    def day(self, p):
        self.collect(p)
        self.outfit(p)
        if p.robot or p.kind == "économe":
            return
        self.undo(p)
        self.temper(p)
        self.stall(p)
        if p.trade == "craft":
            self.answer(p)
            self.seek(p)

    def report(self):
        by_kind = {}
        for p in self.y.people:
            if not p.robot:
                by_kind.setdefault(p.kind, []).append(sum(temper.split(i)[1] for i in self.worn.get(p.id, {}).values()))
        prices = {i: round(self.y.price(i), 1) for i in ("loose_thread", *(t["component"] for t in self.rules.crafts["temper"]["tiers"]), *(b["item"] for b in self.rules.crafts["temper"]["beats"]))}
        return {"craft_deeds": dict(self.did.most_common()), "careful_grades": dict(self.grades.most_common()), "tempers_worn_median": {k: median(v) for k, v in by_kind.items()}, "craft_prices": prices,
                "lost_found_day": self.first_found, "esteem_ranks": dict(Counter(self.g.stalls.rank(who, city) for who, city in self.g.stalls.esteem)), "engraved": len(self.g.workshop.firsts)}
