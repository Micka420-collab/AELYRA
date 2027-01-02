"""Ce que les gens de l'année simulée font de leurs mains : s'habiller, tremper, démonter, soigner un ouvrage, troquer, commander, chercher.

Branché sur `economy.Year`. Comme là-bas, tout passe par les vraies commandes ; seules les envies sont inventées.
"""
from collections import Counter
from itertools import permutations
from math import ceil
from random import Random
from statistics import median

from ..combat import temper

STAPLES = (("heal_draught", 5), ("lichen_bale", 10), ("amber_mash", 10))      # objet, pièces par lot


class Makers:
    def __init__(self, year, seed):
        self.y, self.g, self.w, self.rules, self.rng = year, year.g, year.w, year.rules, Random(seed)
        self.forge, self.lost = self.g.forge, self.g.lost
        self.pieces = [i for i in self.rules.items if temper.split(i)[0] in self.forge.gear]
        self.worn = {}                             # personnage -> {emplacement: pièce portée}
        self.recipe = {r["output_item"]: r for r in self.rules.recipes.values()}
        self.parts = {t["component"] for t in self.rules.crafts["temper"]["tiers"]}
        self.guesses = {}                          # (personnage, procédé) -> réponses encore possibles
        self.did, self.grades, self.first_found = Counter(), Counter(), {}

        drops = lambda t: Counter({e["item_id"]: roll["chance"] * e["weight"] / sum(x["weight"] for x in roll["entries"]) * (e["min_qty"] + e["max_qty"]) / 2 for roll in t["rolls"] for e in roll["entries"]})
        self.drops = {c: drops(year.tables[c]) for _, c in year.wild}
        self.worthy = (None, [])                   # jour, créatures de la plus payante à la moins payante

    def prey(self, p, near):
        """Une fois sur deux, on chasse ce qui rapporte le plus au marché ce jour-là, parmi tout ce que l'on sait vaincre."""
        if self.rng.random() < .5:
            return self.y.rng.choice(near)
        day = int(self.w.now // 24)
        if self.worthy[0] != day:
            self.worthy = (day, sorted(self.y.wild, key=lambda x: -sum(q * self.y.price(i) for i, q in self.drops[x[1]].items())))
        return next(c for level, c in self.worthy[1] if level <= self.w.levels[p.id] + 1)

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
                    self.y.shop(p, need, lack, min(self.y.price(need) * 1.3, self.most(need)))
                    lack = qty - self.w.count(p.id, need)
                if lack > 0 and need not in self.recipe:       # fil ou battement : personne n'en vend, le prix monte
                    self.y.ask[need] = min(self.most(need), self.y.price(need) * 1.03)
                elif lack > 0 and not self.waits(p, need):
                    price = round(min(self.y.price(need) * 1.15, self.most(need)))
                    to = self.known(p, need, here)
                    if self.w.gold[p.id] > price * lack + 100 and self.y.do(p, "order.seek", need, lack, price, to):
                        self.did["commandes à une enseigne" if to else "commandes à tous"] += 1
            if self.g.cities.touching(here, step["city"]):
                new = self.y.do(p, "forge.temper", item, step["fee"])
                if new:
                    self.worn[p.id][slot] = new
                    self.did["trempe %d" % step["tier"]] += 1

    def known(self, p, item_id, city):
        """Une fois sur deux, on s'adresse à l'enseigne la plus connue de la ville, si elle est du bon métier."""
        r = self.recipe[item_id]
        return next((c["who"] for c in self.g.signs.board(city) if c["who"] != p.id and c["trades"][r["profession"]] >= r["min_skill"]), None) if self.rng.random() < .5 else None

    def most(self, item_id):
        """Au-delà de trois fois la valeur, chacun préfère attendre."""
        return 3 * (self.rules.items[item_id]["npc_reference_gold"] or 30)

    def waits(self, p, item_id):
        """Vrai si cette personne attend déjà cet objet, ou si elle a deux commandes en route."""
        mine = [self.g.orders.open[oid] for oid in self.g.orders.mine.get(self.g.orders.account(p.id), ())]
        return len(mine) > 1 or any(r.get("item") == item_id for r in mine)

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

    def knows(self, p, recipe):
        return self.g.workshop.skill(p.id, recipe["profession"]) >= recipe["min_skill"]

    def cost(self, p, recipe):
        """Ce qu'une pièce coûte à cette personne, aux prix du jour : elle fait elle-même les morceaux qu'elle sait faire."""
        own = lambda i: self.cost(p, self.recipe[i]) if i in self.parts and self.knows(p, self.recipe[i]) else float("inf")
        return (sum(min(self.y.price(i["item_id"]), own(i["item_id"])) * i["qty"] for i in recipe["inputs"]) + recipe["fee_gold"]) / recipe["output_qty"]

    def make(self, p, recipe, count):
        """Achète de quoi faire `count` fournées, morceaux compris, puis fabrique ce que le sac permet. Rend le nombre de fournées."""
        for i in recipe["inputs"]:
            lack, part = i["qty"] * count - self.w.count(p.id, i["item_id"]), self.recipe.get(i["item_id"])
            if lack > 0 and i["item_id"] in self.parts and self.knows(p, part) and self.cost(p, part) < self.y.price(i["item_id"]):
                self.make(p, part, ceil(lack / part["output_qty"]))
        self.y.gather_for(p, recipe, count)
        n = min(count, *(self.w.count(p.id, i["item_id"]) // i["qty"] for i in recipe["inputs"]), self.w.gold[p.id] // max(1, recipe["fee_gold"]))
        return n if n and self.y.do(p, "craft.make", recipe["id"], n) else 0

    def staples(self, p):
        """Ce que tout le monde boit et mange chaque jour : qui sait le faire le vend un peu moins cher que le port."""
        for item_id, lot in STAPLES:
            recipe, port = self.recipe[item_id], self.rules.items[item_id]["npc_reference_gold"]
            on_sale = sum(r["qty"] for r in self.g.market.open.values() if r.get("item") == item_id)
            if on_sale > len(self.y.people) or not self.knows(p, recipe) or self.cost(p, recipe) > port * .85:
                continue
            self.make(p, recipe, 20 // recipe["output_qty"])
            for _ in range(min(6, (self.w.count(p.id, item_id) - 4) // lot)):
                self.y.do(p, "market.sell_item", item_id, lot, round(port * lot * self.rng.uniform(.85, .97)))
                self.did["lots du quotidien"] += 1

    def answer(self, p):
        """Une personne de métier livre d'abord ce qui rapporte le plus, parmi ce qu'elle sait faire."""
        wanted, page = {}, 0
        while rows := self.g.orders.board(p.id, None, page):
            page += 1
            for row in rows:
                if "item" in row and not row["why"]:
                    wanted.setdefault(row["item"], []).append((-row["price"], row["id"]))
        gain = {i: -min(rows)[0] - self.cost(p, self.recipe[i]) for i, rows in wanted.items() if self.knows(p, self.recipe[i])}
        for item in sorted((i for i in gain if gain[i] > 0), key=lambda i: (-gain[i], i)):
            recipe, rows = self.recipe[item], sorted(wanted[item])
            lack = min(20, sum(self.g.orders.open[oid]["qty"] for _, oid in rows)) - self.w.count(p.id, item)
            if lack > 0:
                self.make(p, recipe, ceil(lack / recipe["output_qty"]))
            for price, oid in rows:
                n = min(self.g.orders.open[oid]["qty"], self.w.count(p.id, item))
                if n == 0:
                    break
                before = self.g.orders.open[oid]["qty"]
                self.y.do(p, "order.fill", oid, n, -price, self.g.cities.courier(p.id, self.g.orders.open[oid]))
                if self.g.orders.open[oid]["qty"] < before:       # servi : la prochaine fois, on offre un peu moins
                    self.did["livraisons"] += 1
                    self.y.ask[item] = max(self.cost(p, recipe) * 1.1, self.y.price(item) * .97)

    def collect(self, p):
        for oid in self.g.orders.mine.get(self.g.orders.account(p.id), ()):
            row = self.g.orders.open[oid]
            if self.w.count("m:" + oid, row["item"]) or row["qty"] == 0 or self.w.now >= row["until"]:
                if row["qty"] and self.w.now >= row["until"]:      # personne n'est venu : la prochaine fois, on offre un peu plus
                    self.y.ask[row["item"]] = min(self.most(row["item"]), self.y.price(row["item"]) * 1.05)
                self.y.do(p, "order.take", oid, self.g.cities.courier(p.id, row))

    # -- le comptoir ----------------------------------------------------------------------
    def stall(self, p):
        city = self.g.cities.of(p.id)
        for row in list(self.g.stalls.today(city).values()):
            if "esteem" in row and p.trade == "craft" and self.rng.random() < .5:       # la demande du jour se prépare
                for i, n in row["ask"].items():
                    recipe, lack = self.recipe[i], n - self.w.count(p.id, i)
                    if lack > 0 and self.knows(p, recipe) and self.cost(p, recipe) * lack < self.w.gold[p.id] * .1:
                        self.make(p, recipe, ceil(lack / recipe["output_qty"]))
            if all(self.w.count(p.id, i) >= n + (0 if "esteem" in row else 40) for i, n in row["ask"].items()) and self.y.do(p, "stall.swap", row["id"], 1):
                self.did["demandes" if "esteem" in row else "trocs"] += 1
        if self.g.stalls.rank(p.id, city) == len(self.g.stalls.r["ranks"]) and self.y.do(p, "stall.gift", city):
            self.did["présents"] += 1

    # -- les procédés perdus ------------------------------------------------------------------
    def seek(self, p):
        for pid, row in self.lost.rows.items():
            who = self.lost.account(p.id)
            recipe = self.recipe[row["makes"]]
            if (who, pid) in self.lost.known or not self.g.cities.touching(self.g.cities.of(p.id), row["city"]) or self.g.workshop.skill(p.id, recipe["profession"]) < max(self.lost.r["min_skill"], recipe["min_skill"]):
                continue
            if self.y.do(p, "lost.learn", pid, row["fee_gold"]) is None and (who, pid) in self.lost.known:
                self.did["leçons"] += 1
                continue
            left = self.guesses.setdefault((p.id, pid), list(permutations(row["among"], self.lost.r["slots"])))
            for _ in range(self.lost.left(p.id)):
                guess = self.rng.choice(left)
                for i in guess:
                    self.y.provide(p, i, 1, 1.5)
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
            self.staples(p)
            self.seek(p)

    def report(self):
        by_kind, by_trade = {}, {}
        for p in self.y.people:
            if not p.robot:
                by_kind.setdefault(p.kind, []).append(sum(temper.split(i)[1] for i in self.worn.get(p.id, {}).values()))
                by_trade.setdefault(p.trade, []).append(self.y.money(p))
        prices = {i: round(self.y.price(i), 1) for i in ("loose_thread", *(t["component"] for t in self.rules.crafts["temper"]["tiers"]), *(b["item"] for b in self.rules.crafts["temper"]["beats"]))}
        return {"craft_deeds": dict(self.did.most_common()), "careful_grades": dict(self.grades.most_common()), "tempers_worn_median": {k: median(v) for k, v in by_kind.items()}, "median_gold_by_trade": {k: median(v) for k, v in by_trade.items()}, "craft_prices": prices,
                "lost_found_day": self.first_found, "esteem_ranks": dict(Counter(self.g.stalls.rank(who, city) for who, city in self.g.stalls.esteem)),
                "signs": dict(Counter(self.g.signs.card(who)["rank"] or "aucune" for who in self.g.signs.hung)), "best_known": max(self.g.signs.people.values(), default=0), "engraved": len(self.g.workshop.firsts)}
