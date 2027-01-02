"""Une année d'économie sur un petit serveur, jouée par des personnes artificielles.

    python -m tools.estate.economy [personnes] [jours] [--json fichier]

Toutes les dépenses, ventes et récompenses passent par le vrai grand livre et
les vraies commandes. Seules les heures de jeu et les envies sont inventées :
le résultat compare des réglages, il ne prédit pas un marché réel.
"""
import argparse
from collections import Counter, defaultdict
import json
from math import ceil
from random import Random
from statistics import median

from .economy_craft import Makers
from .game import Game
from .world import DATA, Refused, Rules

# part de la population, heures par jour, chances quotidiennes : jouer, donjon, vendre, embellir
PEOPLE = {"flâneuse": (.45, .7, .55, .10), "régulière": (.36, 1.5, .8, .3), "passionnée": (.15, 3.2, .97, .7), "économe": (.01, 1.5, .8, .3), "machine": (.01, 20, 1.0, .0), "machine rusée": (.01, 20, 1.0, .0), "machine déguisée": (.01, 20, 1.0, .0)}
CLASSES = ("blade", "axe", "staff", "necromancer", "bow")
KILLS_H, GATHER_H = 45, 60
GATHERED = (("ore_fragment", 6), ("living_fiber", 6), ("amber_sap", 5), ("clean_water", 4), ("ash_salt", 2), ("wind_seed", 2))
BASKET = {"ore_fragment": 10, "living_fiber": 10, "amber_sap": 6, "molt_plate": 2, "ash_salt": 2, "bell_bronze": 1}
RANK_GOLD = (10, 20, 45, 80)
# Tomber : suppositions, à remplacer par des mesures dès que de vraies personnes joueront.
FALLS_H = {"flâneuse": .12, "régulière": .08, "passionnée": .05, "économe": .05}      # chutes par heure de chasse en frontière
FETCH = {"flâneuse": .7, "régulière": .85, "passionnée": .95, "économe": .95}         # va rechercher son baluchon dans les temps
DELVE_LOST = .15                                                                      # trois défaites dans un donjon
DUEL_DAYS, DUEL_FALL, DUEL_TAKEN = .10, .30, .60                                      # jours passés en zone de combat, chute, baluchon pris par quelqu'un d'autre


def gini(values):
    rows, total = sorted(values), sum(values)
    return 0.0 if not total else 2 * sum(i * v for i, v in enumerate(rows, 1)) / (len(rows) * total) - (len(rows) + 1) / len(rows)


class Person:
    def __init__(self, i, kind, rng):
        self.id, self.kind, self.robot = "c:%s%03d" % (kind[0], i), kind, kind.startswith("machine")
        _, self.hours, self.play, self.delve = PEOPLE[kind]
        self.cls, self.played, self.trade = rng.choice(CLASSES), 0.0, rng.choice(("craft", "gather", "breed", "fight"))
        self.ranks, self.house, self.pen, self.house_day, self.looks = 0, None, None, None, 0
        self.quests = 0


class Year:
    def __init__(self, people=100, seed=5, rules=None, falls=1.0):
        self.rules = rules or Rules.load()
        self.g, self.rng, self.n = Game(self.rules, seed, b"simulation-economie-secret-public"), Random(seed), 0
        self.w = self.g.world
        self.people = []
        kinds = [k for k, row in PEOPLE.items() for _ in range(max(1, round(row[0] * people)))][:max(people, 0)]
        for i, kind in enumerate(kinds):
            p = Person(i, kind, self.rng)
            self.people.append(p)
            self.w.levels[p.id] = 1
            self.w.grant(p.id, self.rules.economy["starting_gold"])
        tables = {t["creature_id"]: t for t in self.rules.raw["loot_tables"]["records"]}
        rooms = {s["creature_id"] for d in self.g.expeditions.ref.dungeons for v in self.g.expeditions.ref.versions(d).values() for e in v["encounters"] for s in e["spawn"]}
        self.wild = sorted((c["level"], c["id"]) for c in self.rules.creatures.values() if c["id"] in tables and c["disposition"] in ("hostile", "neutral") and (c["id"] not in rooms or c["zone_id"] in ("star_ridge", "cut_bridge")))
        self.tables = tables
        self.week = {s["id"]: s["opens_week"] for f in sorted((DATA / "quest_scripts").glob("*.json")) for s in json.loads(f.read_text("utf-8"))["records"]}
        self.story = sorted((q for q in self.rules.raw["quests"]["records"] if q["id"] in self.week and not q["repeatable"]), key=lambda q: (self.week[q["id"]], q["id"]))
        self.ask = {}                              # objet -> dernier prix demandé
        self.sold, self.volume, self.months = defaultdict(list), Counter(), []
        self.tradable = [i["id"] for i in self.rules.items.values() if i["tradable"]]
        self.crews = [self.people[i:i + 20] for i in range(0, len(self.people), 20)]
        self.guild = {}                            # fondateur -> quartier général
        self.homes = {c: [i for i, r in self.rules.plots.items() if self.g.cities.of_zone.get(r["zone_id"]) == c and self.rules.offers[r["offer"]]["kind"] == "house" and r["offer"] != "nook"] for c in self.g.cities.r}
        self.houses = Counter()
        self.makers = Makers(self, seed + 1)
        self.hard, self.fell, self.before = falls, Counter(), {}     # falls : 0 sans chute, 1 ordinaire, 3 très dur
        self.g.falls.carried, self.g.falls.near = self.on_them, lambda *a: True

    def do(self, p, command, *args):
        """Demande de client ; un refus est une réponse normale, pas une panne."""
        self.n += 1
        try:
            return self.g.do("%d:k%d" % (self.w.now // 24, self.n), p.id, command, *args)
        except Refused:
            return None

    def money(self, p):
        return self.g.bank.fortune(p.id)

    def purse(self, p):
        """Passe au guichet et reprend tout, le temps de faire ses achats."""
        if self.w.gold[self.g.bank.account(p.id)]:
            self.do(p, "bank.withdraw", self.w.gold[self.g.bank.account(p.id)])

    def travel(self, p):
        """Change parfois de ville. Les robots ne visitent rien."""
        if not p.robot and self.rng.random() < .25:
            city = self.g.cities.r[self.rng.choice(list(self.g.cities.r))]
            self.g.truces.enter(p.id, city["zone_ids"][-1])

    def titans(self, day):
        """Les croisements de la ronde, un par jour : assez pour qui attend un peu. À la semaine de la tempête, la ville tranche."""
        self.w.apply(self.g.cities.meet, self.rng.choice(("city_ostrelle", "city_vesperine")), self.rng.choice(("city_aumelin", "city_cindre")), self.w.now + 24)
        if day == 90:
            by = self.g.expeditions.ref.versions("dg_low_sluices")
            self.w.apply(self.g.expeditions.decide, "storm_of_oaths", self.rng.choice(sorted(by)))

    # -- revenus ------------------------------------------------------------------
    def level(self, p):
        return min(24, 1 + int(p.played ** .5))

    def loot(self, p, creature_id, kills):
        """Butin de nombreuses créatures d'un coup, avec les mêmes chances que la table."""
        t, rng, out = self.tables[creature_id], self.rng, Counter()
        gold = sum(rng.randint(t["gold_min"], t["gold_max"]) for _ in range(kills))
        for roll in t["rolls"]:
            hits = sum(rng.random() < roll["chance"] for _ in range(kills))
            for e in rng.choices(roll["entries"], [x["weight"] for x in roll["entries"]], k=hits):
                out[e["item_id"]] += rng.randint(e["min_qty"], e["max_qty"])
        return gold, out

    def hunt(self, p, hours):
        lv, h = self.w.levels[p.id], self.g.hunt
        near = [c for level, c in self.wild if level <= lv + 1][-4:]
        kills = int(hours * KILLS_H)
        if not near or not kills:
            return
        gold, items = self.loot(p, self.makers.prey(p, near), kills)
        full = self.rules.economy["wild"]["materials_full_kills"]
        keep = min(1.0, (full + max(0, kills - full) * self.rules.economy["wild"]["after_kills_mult"]) / kills)
        if not h.fit(p.id):
            keep *= self.rules.economy["repair"]["worn_out_materials_mult"]

        def pay():
            day, earned, seen = h._day(p.id)
            got = h._pay(p.id, gold)
            self.w.assign(h.today, p.id, (day, earned + got, seen + kills))
            for item_id, qty in items.items():
                if int(qty * keep):
                    self.w.move(None, p.id, item_id, int(qty * keep), "wild")
            h.wear(p.id, kills * h.fix["kill_s"] / 3600, int(hours * .3))
        self.w.apply(pay)

    def delve(self, p):
        x, lv = self.g.expeditions, self.w.levels[p.id]
        doors = [d for d in x.ref.dungeons.values() if d["recommended_level"] <= lv and not x.locked(p.id, d["id"]) and x.rooms(d["id"])]
        if not doors or not self.g.hunt.fit(p.id):
            return
        d = max(doors, key=lambda r: (r["recommended_level"], self.rng.random()))

        def pay():
            self.w.assign(x.locks, (p.id, d["id"]), self.w.now + d["loot_lock_h"])
            for e in x.rooms(d["id"]):
                for s in e["spawn"]:
                    gold, items = self.loot(p, s["creature_id"], s["count"])
                    self.w.pay(None, p.id, gold, "dungeon")
                    for item_id, qty in items.items():
                        self.w.move(None, p.id, item_id, qty, "dungeon")
            self.g.hunt.wear(p.id, .3, 1)
            self.g.hunt.served(p.id)
        self.w.apply(pay)

    def quest(self, p, day):
        """Une ou deux quêtes ouvertes par jour, au niveau atteint."""
        for _ in range(2):
            if p.quests >= len(self.story):
                return
            q = self.story[p.quests]
            if self.week[q["id"]] > day // 7 + 1 or q["min_level"] > self.w.levels[p.id]:
                return
            p.quests += 1
            items = [(i, 1) for i in q["reward_items"]]

            def pay():
                self.w.pay(None, p.id, q["reward_gold"], "quest")
                self.g.hunt.served(p.id)
                for item_id, qty in items:
                    self.w.move(None, p.id, item_id, qty, "quest")
            self.w.apply(pay)

    def mission(self, p, day):
        """Quelques missions du tableau par semaine, souvent seul, parfois à plusieurs."""
        if day < 7 or self.rng.random() > .45:
            return
        rows = [m for m in self.g.missions.rows.values() if m["weeks"][0] <= min(52, day // 7 + 1) <= m["weeks"][1]]
        m = self.rng.choice(rows)
        self.w.apply(self.g.missions.finish, p.id, m["id"], m.get("party", 1))

    def gather(self, p, hours):
        names, weights = zip(*GATHERED)
        found = Counter(self.rng.choices(names, weights, k=int(hours * GATHER_H)))
        for item_id, qty in sorted(found.items()):
            self.w.apply(self.g.hunt.gather, p.id, item_id, qty)

    # -- tomber -------------------------------------------------------------------
    def on_them(self, who):
        """Une personne prudente ne porte que sa tenue et ce qu'elle a trouvé aujourd'hui. Le reste dort au coffre."""
        falls, out = self.g.falls.falls, Counter()
        mine = {i: q for i in self.rules.items if (q := self.w.items.get((who, i), 0)) and falls(i)}
        for item_id, qty in mine.items():
            if qty > self.before.get(item_id, 0):
                out[item_id] = qty - self.before.get(item_id, 0)
        for item_id in self.makers.worn.get(who, {}).values():
            if item_id in mine:
                out[item_id] = max(1, out[item_id])
        return tuple(out.items())

    def fall(self, p, zone, others=False):
        """Tombe dans cette zone, puis y retourne, ou non."""
        f, self.n = self.g.falls, self.n + 1
        back = self.g.truces.entered.get(p.id, ("orea_refuge",))[0]
        self.g.truces.enter(p.id, zone, confirmed=True)
        out = f.fallen("chute %d" % self.n, p.id, (0, 0))
        self.fell["deaths"] += 1
        self.fell["seals"] += out["sealed"]
        if out["bundle"]:
            self.fell["bundles"] += 1
            self.fell["worth"] += self.g.barter.worth(f.bundles[out["bundle"]]["goods"])
            luck, taker = self.rng.random(), None
            if others and luck < DUEL_TAKEN:
                taker = self.rng.choice([q for q in self.people if not q.robot and q is not p])
            elif (luck - DUEL_TAKEN) / (1 - DUEL_TAKEN) < FETCH[p.kind] if others else luck < FETCH[p.kind]:
                taker = p
            if taker:
                there = self.g.truces.entered.get(taker.id, ("orea_refuge",))[0]
                self.g.truces.enter(taker.id, zone, confirmed=True)
                self.do(taker, "fall.reach", out["bundle"])
                self.w.now += f.r["untie_s"] / 3600
                ok = self.do(taker, "fall.untie", out["bundle"]) is not None
                self.fell["back" if taker is p else "taken"] += ok
                self.g.truces.enter(taker.id, there, confirmed=True)
        self.g.truces.enter(p.id, back, confirmed=True)

    def dangers(self, p, hours, delved):
        """Les chutes de la journée."""
        if p.robot or not self.hard:
            return
        lands = [z["id"] for z in self.rules.zones.values() if z["risk"] == "frontier_pve"]
        for _ in range(3):
            if self.rng.random() < FALLS_H[p.kind] * self.hard * hours / 3:
                self.fall(p, self.rng.choice(lands))
        if delved and self.rng.random() < DELVE_LOST * self.hard:
            self.fall(p, self.rng.choice(lands))
        if self.w.levels[p.id] >= 10 and self.rng.random() < DUEL_DAYS and self.rng.random() < DUEL_FALL * self.hard:
            self.fall(p, self.rng.choice([z["id"] for z in self.rules.zones.values() if z["risk"] == "opt_in_pvp"]), True)

    # -- marché -------------------------------------------------------------------
    def price(self, item_id):
        return self.ask.setdefault(item_id, self.rules.items[item_id]["npc_reference_gold"] or {"rare": 60, "epic": 350, "legendary": 1500}.get(self.rules.items[item_id]["rarity"], 20))

    def sell(self, p):
        """Vend les surplus par lots de dix, un peu moins cher que le dernier invendu."""
        have = [(i, self.w.items.get((p.id, i), 0)) for i in self.tradable]
        have = [r for r in have if r[1] > 0]
        for item_id, qty in sorted(have, key=lambda r: -r[1] * self.price(r[0]))[:6]:
            row = self.rules.items[item_id]
            made = item_id in self.makers.recipe   # une pièce fabriquée part vite ; une matière brute, on en garde
            keep = max(self.makers.keeps(p, item_id), 30 if row["category"] == "resource" and row["rarity"] in ("common", "uncommon") and not made else 1)
            lot = min(10, qty - keep) if row["stack_limit"] > 1 else min(1, qty - (self.makers.keeps(p, item_id) if row["category"] in ("weapon", "armor", "mount_skin") else 1))
            if lot < 1:
                continue
            ask = max(1, round(self.price(item_id) * lot * self.rng.uniform(.95, 1.1)))
            self.do(p, "market.sell_item", item_id, lot, ask)
        # Le trop-plein sans acheteur part chez le marchand, jusqu'à sa limite du jour.
        for item_id, qty in have:
            value = self.rules.items[item_id]["npc_reference_gold"]
            if value and qty > 150:
                left = self.g.market.purse_left(p.id)
                n = min(qty - 100, int(left / (value * .25)))
                if n > 0:
                    self.do(p, "market.buyback", item_id, n)

    def swap(self, p):
        """Le tableau de troc : prendre ce qui arrange, ou proposer une trouvaille en double contre ce qui manque."""
        b, me = self.g.barter, p.id
        gear = lambda who: [i for i in self.tradable if self.rules.items[i]["rarity"] in ("rare", "epic", "legendary") and self.w.items.get((who, i), 0)]
        mine = gear(me)
        for lid, row in list(b.board.items()):
            (give, _), (want, qty) = row["give"], row["want"]
            if row["owner"] != me and self.w.items.get((me, want), 0) >= qty and give not in mine and self.rng.random() < .5:
                if self.do(p, "barter.take", lid, self.rules.economy["courier"]["item_gold"]) is None and lid not in b.board:
                    self.volume["swaps"] += 1
                    return
        spare = [i for i in mine if self.w.items[me, i] > 1]
        if spare:
            give = self.rng.choice(spare)
            same = [i for i in self.tradable if self.rules.items[i]["rarity"] == self.rules.items[give]["rarity"] and i not in mine and self.w.made.get(i, 0) > 0]
            if same:
                self.do(p, "barter.post", give, 1, self.rng.choice(same), 1)

    def shop(self, p, item_id, qty, limit):
        """Achète au meilleur prix, coursier compris, sans dépasser ce que l'objet vaut pour cette personne."""
        cost = lambda r: (r["price"] + self.g.cities.courier(p.id, r)) / r["qty"]
        for lid, row in sorted(((k, r) for k, r in self.g.market.open.items() if r.get("item") == item_id), key=lambda x: cost(x[1])):
            unit, way = cost(row), self.g.cities.courier(p.id, row)
            if qty <= 0 or unit > limit:
                return
            if row["owner"] == p.id or row["price"] + way > self.w.gold[p.id]:
                continue
            if self.do(p, "market.buy", lid, row["price"], way) is None and lid in self.g.market.open:
                continue
            qty -= row["qty"]
            self.sold[item_id].append(unit)
            self.volume["gold"] += row["price"]
            self.volume["sales"] += 1
            self.volume["couriers"] += way > 0
            self.ask[item_id] = self.price(item_id) * 1.02

    def clear(self):
        """Une vente de trois jours sans acheteur est retirée et fait baisser le prix."""
        for lid, row in list(self.g.market.open.items()):
            if self.w.now - row["since"] >= 72:
                self.g.do("%d:x%s" % (self.w.now // 24, lid), row["owner"], "market.cancel", lid)
                floor = (self.rules.items[row["item"]]["npc_reference_gold"] or 8) * .25
                self.ask[row["item"]] = max(floor, self.price(row["item"]) * .97)

    # -- dépenses ---------------------------------------------------------------------
    def spend(self, p, day):
        gold, me = self.w.gold, p.id
        self.do(p, "gear.repair")
        if p.robot or p.kind == "économe":         # l'économe répare et garde tout
            return
        for item_id in ("heal_draught", "field_ration"):
            if gold[me] > 60:
                self.provide(p, item_id, ceil(p.hours), 1)
        for _ in range(ceil(p.hours)):             # consommés pendant les combats
            if self.w.count(me, "heal_draught"):
                self.w.apply(self.w.move, me, None, "heal_draught", 1, "drink")
        lv = self.w.levels[me]
        while p.ranks < min(32, lv * 2) and gold[me] > RANK_GOLD[p.ranks // 8] * 2:
            self.w.apply(self.w.pay, me, None, RANK_GOLD[p.ranks // 8], "rank")
            p.ranks += 1
        here = self.g.cities.of(me)
        plot = self.rng.choice(self.homes[here])
        price = self.g.estates.house_price(self.rules.offers[self.rules.plots[plot]["offer"]], self.houses[me])
        if self.houses[me] == 0 and gold[me] >= price + 35 or self.houses[me] and gold[me] > price * 1.3 + 200 and self.rng.random() < .1:
            bought = self.do(p, "estate.buy", plot)            # une par ville, de plus en plus chère
            if bought:
                self.houses[me] += 1
                if p.house is None:
                    p.house, p.house_day = bought, day
        vault = self.g.bank.of(me)
        if p.house and not vault:
            self.do(p, "coffer.open", "me", "Coffre")
        elif vault and gold[me] > 500 and self.rng.random() < .03:
            self.do(p, "coffer.grow", vault[-1].id) or self.do(p, "coffer.open", "me", "Coffre")
        if gold[me] > 300 and self.rng.random() < .02:         # un cadeau ou une dette
            friend, sum_ = self.rng.choice(self.people).id, self.rng.randint(20, 60)
            if self.do(p, "bank.deposit", sum_ + 2) or self.do(p, "bank.send", friend, sum_, self.g.bank.fee(sum_), "gift"):
                self.volume["transfers"] += 1
        if p.trade == "breed" and p.pen is None and gold[me] >= 200:
            p.pen = self.do(p, "estate.buy", "plot_orea_heights_pen_01")
        if gold[me] > 400 and self.rng.random() < .2:
            if p.pen:
                self.do(p, "estate.upgrade", p.pen)
            if p.house:
                offer = self.rules.offers[self.g.estates.owned[p.house].offer]
                for r in offer["rooms"]:
                    if r["price_gold"]:
                        self.do(p, "estate.room", p.house, r["id"])
        if p.trade == "craft":
            self.craft(p)
        self.makers.day(p)
        if p.trade == "breed":
            for item_id in ("lichen_bale", "amber_mash"):
                self.provide(p, item_id, 2, 1)
                if self.w.count(me, item_id) >= 2:
                    self.w.apply(self.w.move, me, None, item_id, 2, "feed")
        feast = self.g.feast                       # la barque, puis les lanternes, pour qui a de quoi
        part = feast.next_part(me) if day >= feast.r["opens_day"] else None
        if part and gold[me] > part["price_gold"] * 1.3 + 100 and self.rng.random() < .3:
            self.do(p, "feast.fit", part["id"])
        elif feast.boats.get(me) and gold[me] > 400 and self.rng.random() < .3:
            n = min(feast.left(me), int((gold[me] - 300) * .1 / feast.r["lantern_gold"]))
            if n > 0:
                self.do(p, "feast.light", n)
        # Envies : équipement, apparences, nacre.
        if gold[me] > 250 and self.rng.random() < .25:
            wish = [r for r in self.g.market.open.values() if "item" in r and self.rules.items[r["item"]]["category"] in ("weapon", "armor", "mount_skin", "mount_evolution", "housing", "resource") and self.rules.items[r["item"]]["rarity"] in ("rare", "epic", "legendary") and r["owner"] != me and self.rules.items[r["item"]]["min_level"] <= lv]
            if wish:
                r = self.rng.choice(wish)
                self.shop(p, r["item"], 1, gold[me] * .5)

    def together(self, day):
        """Une fois par semaine : la guilde met de côté, puis bâtit ; chacun peut donner à la ville."""
        works = self.g.works
        if works.current() and works.current()["id"] not in works.goal:
            self.w.apply(works.open, sum(not p.robot for p in self.people))
        for crew in self.crews:
            for p in crew:
                self.g.truces.enter(p.id, "orea_refuge")       # la guilde se retrouve au même refuge
                self.purse(p)
            crew = [p for p in crew if not p.robot and p.kind != "économe"]
            if not crew:
                continue
            boss = crew[0]
            if boss.id not in self.guild:
                if self.w.gold[boss.id] < 300 or self.do(boss, "guild.create", "Guilde " + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[len(self.guild) % 26] * 3) is None:
                    continue
                self.guild[boss.id] = None
                for p in crew[1:]:
                    self.do(boss, "guild.invite", p.id)
                    self.do(p, "guild.accept", self.g.guilds.of[boss.id])
            for p in crew:
                if self.w.gold[p.id] > 500:
                    self.do(p, "guild.deposit_gold", int((self.w.gold[p.id] - 400) * .06) or 1)
            self.w.apply(self.g.bank.keep, self.g.guilds.guild_of(boss.id).holder)
            if self.guild[boss.id] is None:
                self.guild[boss.id] = self.do(boss, "estate.buy", "plot_orea_refuge_guild_hq_01")
            else:
                self.do(boss, "estate.upgrade", self.guild[boss.id])
                offer = self.rules.offers[self.g.estates.owned[self.guild[boss.id]].offer]
                for r in offer["rooms"]:
                    if r["price_gold"]:
                        self.do(boss, "estate.room", self.guild[boss.id], r["id"])
        for p in self.people:
            if not p.robot and p.kind != "économe" and self.w.gold[p.id] > 300 and works.current():
                self.do(p, "works.give", works.current()["id"], int((self.w.gold[p.id] - 250) * self.rng.uniform(.02, .15)) or 1)

    def craft(self, p):
        """Fabrique ce qui se vend, en achetant ce qui manque aux autres."""
        ready = [r for r in self.rules.recipes.values() if r["min_skill"] <= self.g.workshop.skill(p.id, r["profession"]) and self.rules.items[r["output_item"]]["min_level"] <= self.w.levels[p.id] and self.rules.items[r["output_item"]]["tradable"]]
        for r in self.rng.sample(ready, min(3, len(ready))):
            worth = self.price(r["output_item"]) * r["output_qty"]
            cost = sum(self.price(i["item_id"]) * i["qty"] for i in r["inputs"]) + r["fee_gold"]
            if cost > worth * 1.1 or self.w.count(p.id, r["output_item"]) > 5:
                continue
            self.gather_for(p, r)
            if self.makers.work(p, r, 1) is None:  # l'établi ordinaire quand les mains sont fatiguées
                self.do(p, "craft.make", r["id"], 1)

    def gather_for(self, p, recipe, count=1):
        """Réunit ce qui manque pour quelques fournées."""
        for i in recipe["inputs"]:
            self.provide(p, i["item_id"], i["qty"] * count, 1.25)

    def provide(self, p, item_id, qty, patience):
        """Complète jusqu'à `qty` : aux autres d'abord, puis au marchand du port s'il en vend."""
        row, port = self.rules.items[item_id], self.rules.economy["shop"]
        sold = row["npc_reference_gold"] and row["rarity"] in port["rarities"] and row["category"] in port["categories"]
        lack = qty - self.w.count(p.id, item_id)
        if lack > 0:
            self.shop(p, item_id, lack, row["npc_reference_gold"] if sold else self.price(item_id) * patience)
            lack = qty - self.w.count(p.id, item_id)
        if lack > 0 and sold:
            self.do(p, "market.shop", item_id, lack)
        elif lack > 0 and patience > 1:            # tout le monde en cherche et personne n'en vend : le prix monte
            self.ask[item_id] = min(self.makers.most(item_id), self.price(item_id) * 1.03)

    # -- marées ----------------------------------------------------------------------
    def tides(self):
        t, day = self.g.tides, self.w.now
        t.near = lambda who, anchor, metres: True
        t.active = sum(self.w.levels[p.id] >= t.r["min_level"] for p in self.people)
        for k, hour in enumerate(t.r["waters_h"]):
            self.w.now = day + hour
            if t.water() is None:
                break
            self.w.apply(t.rise)
            crowd = [p for p in self.people if self.w.levels[p.id] >= t.r["min_level"] and self.rng.random() < p.play / 2]
            self.rng.shuffle(crowd)
            for p in crowd:
                roof = self.rng.random() < .5
                if roof:
                    self.g.truces.enter(p.id, t.r["zone_id"], confirmed=True)
                    seen = t.visible(p.id)
                    if seen and self.do(p, "tide.reach", seen[0]) is None and p.id in t.channel:
                        self.w.now += t.r["gather_s"] / 3600
                        self.do(p, "tide.gather")
                    self.g.truces.enter(p.id, "orea_refuge")
                    self.w.apply(t.bank, p.id)
                else:
                    self.g.truces.enter(p.id, "halmyre_gate")
                    self.do(p, "tide.row")
            self.w.now = max(self.w.now, day + hour + t.r["boat_min"] / 60 + .3)
            for p in crowd:
                if p.id in t.boats:
                    self.do(p, "tide.haul")
                    self.g.truces.enter(p.id, "orea_refuge")
        self.w.now = day

    # -- déroulé ------------------------------------------------------------------------
    def run(self, days=365):
        for day in range(days):
            self.w.now = day * 24.0
            self.clear()
            self.titans(day)
            self.w.apply(self.g.bank.deliver)
            for p in self.rng.sample(self.people, len(self.people)):
                if self.rng.random() >= p.play:
                    continue
                self.travel(p)
                self.w.apply(self.g.bank.keep, p.id)
                self.purse(p)
                hours = p.hours * self.rng.uniform(.6, 1.4) if not p.robot else p.hours
                p.played += min(hours, 5)
                self.before = {i: q for i in self.rules.items if (q := self.w.items.get((p.id, i), 0))}
                self.w.levels[p.id] = self.level(p)
                if p.kind == "machine déguisée" and day % 14 == 0:   # imite une personne : une petite mission par quinzaine
                    self.w.apply(self.g.missions.finish, p.id, "m_left_shoes", 1)
                if p.kind in ("machine rusée", "machine déguisée"):       # une heure de chasse pour la bourse, puis la cueillette
                    self.gather(p, hours - 1.5)
                    self.hunt(p, 1.5)
                share = {"craft": .3, "gather": .6, "breed": .3, "fight": .1}[p.trade] if not p.robot else 0
                if p.kind not in ("machine rusée", "machine déguisée"):
                    self.gather(p, hours * share)
                    self.hunt(p, hours * (1 - share) * .7)
                if not p.robot:
                    self.quest(p, day)
                    self.mission(p, day)
                delved = self.rng.random() < p.delve
                if delved:
                    self.delve(p)
                self.dangers(p, hours, delved)
                self.spend(p, day)
                if not p.robot and self.rng.random() < .3:
                    self.swap(p)
                self.sell(p)
                if self.w.gold[p.id] > 600:
                    self.do(p, "bank.deposit", self.w.gold[p.id] - 300)
            if (day + 1 - self.g.tides.r["first_day"]) % self.g.tides.r["every_days"] == 0:
                self.tides()
            self.g.hourly()
            if day % 7 == 6:
                self.together(day)
            self.w.seal()
            self.g.world.forget(1)                 # comme le serveur, une fois par jour
            if (day + 1) % 30 == 0:
                self.months.append(self.photo(day + 1))
        return self.report(days)

    def flows(self):
        made, gone = Counter(), Counter()
        for row in self.w.log:
            if row[1] == "gold":
                if row[2] is None:
                    made[row[5]] += row[4]
                elif row[3] is None:
                    gone[row[5]] += row[4]
        return made, gone

    def photo(self, day):
        wealth = [self.money(p) for p in self.people if not p.robot]
        basket = 0
        for item_id, qty in BASKET.items():
            rows = self.sold[item_id][-60:]
            basket += (median(rows) if rows else self.price(item_id)) * qty
        return {"day": day, "median_gold": median(wealth) if wealth else 0, "gini": round(gini(wealth), 3), "basket": round(basket, 1),
                "minted": self.w.minted, "burned": self.w.burned, "sales": self.volume["sales"], "pearls": self.g.tides.found}

    def report(self, days):
        made, gone = self.flows()
        humans = [p for p in self.people if not p.robot]
        rows = sorted((self.money(p) for p in humans), reverse=True)
        by_kind = {k: round(median([self.money(p) for p in self.people if p.kind == k] or [0])) for k in PEOPLE}
        wild = Counter()
        for row in self.w.log:
            if row[1] == "gold" and row[2] is None and row[5] in ("wild", "npc_buyback"):
                wild[row[3]] += row[4]
        per_day = {k: round(sum(wild[p.id] for p in self.people if p.kind == k) / max(1, sum(p.kind == k for p in self.people)) / days, 1) for k in PEOPLE}
        first = sorted(p.house_day + 1 for p in humans if p.house_day is not None)
        rare = Counter(i for (o, i), q in self.w.items.items() if q > 0 and o.startswith("c:") and self.rules.items[i]["rarity"] == "legendary" for _ in range(q))
        return {"people": len(self.people), "days": days, "gold_created": dict(made.most_common()), "gold_removed": dict(gone.most_common()), "minted": self.w.minted, "burned": self.w.burned,
                "sink_ratio": round(self.w.burned / max(1, self.w.minted), 3), "median_basket_price": [m["basket"] for m in self.months], "trade_volume": dict(self.volume), "falls": dict(self.fell), "gear_lost": sum(r[5] for r in self.w.log if r[1] == "item" and r[6] == "fall_lost" and self.rules.items[r[4]]["category"] in ("weapon", "armor")),
                "wealth_concentration": {"gini": round(gini(rows), 3), "top_10_percent": round(sum(rows[:max(1, len(rows) // 10)]) / max(1, sum(rows)), 3)},
                "median_gold_by_kind": by_kind, "wild_and_merchant_gold_per_day": per_day, "robot_against_richest": round(max([self.money(p) for p in self.people if p.robot] or [0]) / max(1, rows[0] if rows else 1), 2),
                "boats": sum(n == len(self.g.feast.steps) for n in self.g.feast.boats.values()), "lanterns": self.g.feast.harbour()["lanterns"], "time_to_first_house": median(first) if first else None, "houses": len(first), "homes_owned": sum(self.houses.values()), "guild_gold": [self.w.gold[g.holder] for g in self.g.guilds.guilds.values()], "signals": len(self.g.bank.signals()),
                "rare_item_ownership": dict(rare.most_common()), "pearls_found": self.g.tides.found, "pearls_planned": sum(self.g.tides.opened.values()), "courses": {i: c["gold"] for i in self.tradable if (c := self.g.market.course(i)) and self.rules.items[i]["rarity"] != "common"}, "works_finished": sum(map(self.g.works.finished, self.g.works.goal)), "guild_halls": sum(e is not None for e in self.guild.values()), "months": self.months,
                **self.makers.report(), "audit": self.w.audit() + self.g.tides.audit()}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("people", type=int, nargs="?", default=100)
    a.add_argument("days", type=int, nargs="?", default=365)
    a.add_argument("--json")
    a.add_argument("--chutes", type=float, default=1.0, help="0 : personne ne tombe ; 1 : ordinaire ; 3 : très dur")
    a.add_argument("--graine", type=int, default=5)
    args = a.parse_args()
    out = Year(args.people, args.graine, falls=args.chutes).run(args.days)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as h:
            json.dump(out, h, ensure_ascii=False, indent=2)
    for key in ("gold_created", "gold_removed", "minted", "burned", "sink_ratio", "median_basket_price", "trade_volume", "falls", "gear_lost", "wealth_concentration", "median_gold_by_kind",
                "wild_and_merchant_gold_per_day", "robot_against_richest", "boats", "lanterns", "time_to_first_house", "houses", "homes_owned", "guild_gold", "signals", "rare_item_ownership", "pearls_found", "pearls_planned", "courses", "works_finished", "guild_halls",
                "craft_deeds", "careful_grades", "tempers_worn_median", "median_gold_by_trade", "craft_prices", "lost_found_day", "esteem_ranks", "signs", "best_known", "engraved", "audit"):
        print("%-32s %s" % (key, out[key]))
    for m in out["months"]:
        print(m)
    return 1 if out["audit"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
