"""Des joueurs qui font n'importe quoi : des demandes plausibles, à moitié fausses ou absurdes, et des serveurs de zone qui délirent.

    python3 -m tests.server.chaos <graine> <demandes>
"""
from collections import Counter
import random
import sys

from server.ledger.books import COMMANDS, FACTS
from server.ledger.views import VIEWS
from tests.server.desk import RULES, Desk

LINKED = {RULES.rarities["tide"]["item_id"], RULES.rarities["tide"]["story_item"]}      # seule la mer en donne : le contrôle des marées le verrait
JUNK = [None, True, 1.5, -1, 0, 2 ** 62, -2 ** 62, "", "x" * 80, "c:" + "é" * 70, "c:a b", [], [1], {"a": 1}, "rien", "me"]
SLOTS = {                                          # commande -> de quoi remplir chaque argument
    "animal.tame": "family lure", "animal.name": "animal name", "animal.care": "animal", "animal.feed": "animal feed", "animal.collect": "animal", "animal.move": "animal pen",
    "animal.evolve": "animal branch", "animal.revert": "animal", "animal.equip": "animal gear", "animal.unequip": "animal slot", "animal.breed": "animal animal flag price", "animal.birth": "animal",
    "animal.stud": "animal price", "animal.release": "animal", "animal.dress": "animal skin", "animal.undress": "animal", "pen.object": "pen object",
    "estate.buy": "plot", "estate.upgrade": "estate", "estate.room": "estate room", "estate.sell": "estate", "estate.style": "estate room part style", "estate.furnish": "estate room layout",
    "estate.access": "estate access", "estate.friend": "estate person flag",
    "guild.create": "name", "guild.invite": "person", "guild.accept": "guild", "guild.leave": "", "guild.kick": "person", "guild.promote": "person rank", "guild.disband": "", "guild.deposit_gold": "gold",
    "guild.deposit_item": "item few", "guild.withdraw": "gold", "guild.take": "item few", "guild.exhibit": "bosses", "guild.ask": "gold", "guild.sign": "asked gold", "guild.refuse": "asked",
    "bank.deposit": "gold", "bank.withdraw": "gold", "bank.guard": "flag", "bank.send": "person gold fee motive", "bank.cancel": "sent",
    "coffer.open": "side name", "coffer.put": "coffer item few", "coffer.take": "coffer item few", "coffer.share": "coffer person right", "coffer.grow": "coffer", "coffer.close": "coffer",
    "truce.damage": "scope flag", "meal.eat": "meal", "market.sell_item": "item few gold", "market.sell_animal": "animal gold", "market.cancel": "listing", "market.buy": "listing price courier",
    "market.buyback": "item few", "market.shop": "item few", "craft.make": "recipe few", "dungeon.ready": "dungeon", "dungeon.enter": "dungeon flag", "dungeon.leave": "", "tide.reach": "nest", "tide.gather": "", "tide.row": "",
    "tide.haul": "", "works.give": "work gold", "gear.repair": "", "feast.fit": "part_boat", "feast.light": "few", "trail.claim": "unique", "voice.set": "flag flag", "voice.mute": "person flag",
    "voice.block": "person flag", "voice.talk": "mode canal", "voice.hush": "", "voice.report": "person lately canal", "belt.pick": "belt_slot belt_item", "belt.use": "belt_use", "belt.arrive": "",
    "barter.invite": "person", "barter.accept": "person", "barter.offer": "goods few", "barter.agree": "version", "barter.leave": "", "barter.refuse": "person", "barter.withdraw": "",
    "barter.post": "item few item few", "barter.take": "swap courier", "barter.cancel": "posted", "dungeon.unready": "", "fall.reach": "bundle", "fall.untie": "bundle",
    "flare.fire": "flare dungeon", "flare.welcome": "person", "flare.douse": "", "flare.answer": "call", "flare.hush": "", "flare.come": "",
    "forge.temper": "dipped gold", "forge.undo": "piece few", "work.start": "recipe few", "work.play": "gesture", "work.finish": "", "stall.swap": "offer few", "stall.gift": "city",
    "lost.try": "lost four", "lost.learn": "lost gold", "order.seek": "item few gold someone", "order.make": "recipe few gold someone", "order.fill": "wanted few gold courier",
    "order.take": "wanted courier", "order.cancel": "wanted courier", "home.show": "estate room shown", "home.name": "estate name", "home.sign": "estate mark", "home.erase": "estate person",
    "home.notch": "estate", "outfit.wear": "outfit allure", "outfit.remove": "", "outfit.open": "outfit", "outfit.sew": "outfit gold", "outfit.mend": "outfit gold", "outfit.tier": "plate",
    "title.wear": "title", "look.show": "field flag", "gem.buy": "gem gold gold flag", "gem.return": "gem",
}
assert set(COMMANDS) <= set(SLOTS), set(COMMANDS) - set(SLOTS)


class Chaos:
    def __init__(self, seed, people=5):
        self.d, self.rng = Desk(seed=seed), random.Random(seed)
        self.people, self.ok, self.broken = ["c:p%d" % n for n in range(people)], Counter(), {}
        self.d.join(*self.people, level=60, gold=3_000_000)
        self.stock()
        g, r = self.d.game, self.rng
        self.who = self.people[0]
        for who in self.people:                    # de quoi élever tout de suite : attendre qu'un animal grandisse prendrait des semaines
            for family in r.sample([f for f, x in RULES.families.items() if x["places"] <= 2], 2):
                for sex in "FM":
                    a = self.d.w.apply(g.herd.wild, family, who)
                    a.sex, a.xp, a.gauges = sex, 200_000, dict.fromkeys(a.gauges, 100.0)
        self.d.b.oaths = self.d.b.desk.c.open = True     # fermées pour l'instant dans le vrai jeu, mais leurs règles doivent tenir
        self.d.b.desk.c.objects = {i: {**x, "state": "approved"} for i, x in self.d.b.desk.c.objects.items()}
        for n, who in enumerate(self.people):      # un métier déjà appris, des diamants, et le plus souvent une maison
            self.d.w.apply(lambda who=who: [self.d.w.assign(g.workshop.made, (who, x["profession"]), 400) for x in RULES.recipes.values()])
            self.d.w.apply(self.d.b.desk.purse.credit, "essai-%d" % n, self.d.b.pseudonym(who), 100)
            if r.random() < .8:
                self.d.good(self.d.act(who, "estate.buy", [p for p, x in RULES.plots.items() if x["offer"] == "ember" and x["zone_id"] == "orea_quay"][0]))
        rooms = sorted({x["id"] for o in RULES.offers.values() for x in o.get("rooms", ())})
        last = lambda table: list(table)[-25:] or ["rien"]

        def mine(table):
            """Le plus souvent, quelque chose qui est à la personne ou à sa guilde ; parfois à quelqu'un d'autre."""
            holders = {self.who, "g:" + g.guilds.of.get(self.who, "?")}
            own = [k for k, x in table.items() if (x.get("owner", x.get("from")) if type(x) is dict else x.owner) in holders]
            return r.choice(own[-12:] if own and r.random() < .8 else last(table))
        asks = lambda: [x for y in g.guilds.guilds.values() for x in y.asked]
        layout = lambda: [[r.choice(list(RULES.furniture)), r.uniform(-3, 3), r.uniform(-3, 3), r.choice([0, 90, 33.3])] for _ in range(r.randrange(4))]
        self.pools = {
            "family": lambda: r.choice(list(RULES.families)), "lure": lambda: r.choice(list(RULES.lures)), "animal": lambda: mine(g.herd.animals), "name": lambda: r.choice(["Les Veilleurs", "Brume", "L’Éveil %d" % r.randrange(99)]),
            "feed": lambda: r.choice(list(RULES.feeds)), "pen": lambda: None if r.random() < .2 else mine({k: g.estates.owned[k] for k in g.herd.pens}), "branch": lambda: r.choice("ab"), "gear": lambda: r.choice(list(RULES.gear)),
            "slot": lambda: r.choice(sorted({x["slot"] for x in RULES.gear.values()})), "flag": lambda: r.random() < .5, "price": lambda: r.choice([None, 5, 50]), "skin": lambda: r.choice(list(RULES.skins)),
            "object": lambda: r.choice(list(RULES.objects)), "plot": lambda: r.choice(list(RULES.plots)), "estate": lambda: mine(g.estates.owned), "room": lambda: r.choice(rooms),
            "part": lambda: r.choice(["walls", "floors"]), "style": lambda: r.choice([x["id"] for k in ("walls", "floors") for x in RULES.estate["styles"][k]]), "layout": layout,
            "access": lambda: r.choice(RULES.estate["access"]), "person": lambda: r.choice(self.people), "guild": lambda: r.choice(last(g.guilds.guilds)), "rank": lambda: r.choice(list(RULES.ranks)),
            "gold": lambda: r.choice([1, 10, 100, 1000, 9000]), "few": lambda: r.choice([1, 2, 5, 30]), "item": lambda: r.choice(list(RULES.items)),
            "bosses": lambda: r.sample(["plate_breaker", "red_helm", "absent_host"], r.randrange(3)), "asked": lambda: r.choice(last(asks())),
            "fee": lambda: 0, "motive": lambda: r.choice(RULES.economy["bank"]["transfer"]["motives"]), "sent": lambda: mine(g.bank.pending), "side": lambda: r.choice(["me", "guild"]),
            "coffer": lambda: mine(g.bank.coffers), "right": lambda: r.choice([None, "look", "put", "take"]), "scope": lambda: r.choice(["party", "guild"]), "meal": lambda: r.choice(list(RULES.meals)),
            "listing": lambda: mine(g.market.open), "courier": lambda: 200, "recipe": lambda: r.choice(list(RULES.recipes)), "dungeon": lambda: r.choice(list(self.d.b.x.ref.dungeons)),
            "nest": lambda: r.choice(last(g.tides.nests)), "work": lambda: (g.works.current() or {"id": "rien"})["id"], "part_boat": lambda: r.choice(g.feast.steps), "unique": lambda: r.choice(list(RULES.uniques)),
            "mode": lambda: r.choice(list(g.voice.modes)), "canal": lambda: r.choice(g.voice.r["channels"]), "lately": lambda: self.d.now - r.choice([0, 5_000, 90_000, 500_000]),
            "belt_slot": lambda: r.choice(["flask", "remedy"]), "belt_item": lambda: r.choice([None, *g.belt.rows]),
            "goods": lambda: [[r.choice(list(RULES.items)), r.choice([1, 2, 5])] for _ in range(r.randrange(3))], "version": lambda: g.barter.tables.get(g.barter.at.get(self.who), {"version": 1})["version"],
            "swap": lambda: r.choice(last(g.barter.board)), "posted": lambda: mine(g.barter.board), "bundle": lambda: r.choice(last(g.falls.bundles)), "flare": lambda: r.choice(["distress_flare", "sun_flare"]), "call": lambda: r.choice(last(g.flares.calls)),
            "dipped": lambda: r.choice([x for x in RULES.items if "_t" in x and "_" in x] if r.random() < .3 else list(g.forge.gear)), "piece": lambda: r.choice(list(g.forge.gear)), "gesture": lambda: r.choice([x["id"] for x in g.careful.r["gestures"]]),
            "offer": lambda: r.choice(list(g.stalls.city_of)), "city": lambda: r.choice(list(g.cities.r)), "lost": lambda: r.choice(list(g.lost.rows)), "four": lambda: r.sample(r.choice(list(g.lost.rows.values()))["among"], 4),
            "someone": lambda: None if r.random() < .6 else r.choice(self.people), "wanted": lambda: mine(g.orders.open), "shown": lambda: [[r.choice(["wall", "mantel", "map", 0]), 0, x] for x in r.sample(g.keepsakes.proofs(self.who), min(1, len(g.keepsakes.proofs(self.who))))],
            "mark": lambda: r.choice(sorted(g.keepsakes.signs)), "outfit": lambda: r.choice(list(g.outfits.rows)), "allure": lambda: "plain", "plate": lambda: r.choice([p["id"] for p in g.evolution.r["plates"]]),
            "title": lambda: r.choice([None, *g.evolution.titles]), "field": lambda: r.choice(g.evolution.r["rules"]["may_hide"]), "gem": lambda: r.choice(list(self.d.b.desk.c.objects)),
            "belt_use": lambda: r.choice([*g.belt.r["wards"]["items"], *g.belt.r["travel"], *["way_back"] * 6]),
        }
        words = [*self.people, "ore_fragment", "ash_maw", "plate_breaker", "0:z1:a:1", *list(self.d.b.town.quests)[:20], *self.d.b.town.choices, *RULES.events, *RULES.uniques, *[m["id"] for m in RULES.raw["missions"]["records"][:9]]]
        self.values = {"s": lambda: r.choice([*words, *RULES.zones]), "w": lambda: r.choice(self.people), "i": lambda: r.choice([0, 1, 3, 40]), "b": lambda: r.random() < .5, "f": lambda: r.choice([0.0, .5, 3]),
                       "p": lambda: r.sample(self.people, r.randrange(1, 5)), "t": lambda: r.sample(words, 1), "v": lambda: [], "m": lambda: {r.choice(self.people): r.sample(words, 1)},
                       "P": lambda: [r.uniform(-900, 900), 0.0, r.uniform(-900, 900)], "T": lambda: {r.choice(self.people): [r.randrange(3), r.randrange(6)]}}

    def stock(self):
        """De quoi tout faire, et de nouveau après avoir tout perdu. Peu de sceaux : ils empêchent de laisser un baluchon."""
        for who in self.people:
            if self.d.w.count(who, "ore_fragment") < 50:
                self.d.w.grant(who, 0, [(i, 1 if i == RULES.falls["fall"]["seal_item"] else 400) for i in RULES.items if i not in LINKED])

    def bout(self, kind, who):
        """Un combat de l'expédition de cette personne, ou son issue."""
        g, r = self.d.game, self.rng
        run = g.expeditions.runs[g.expeditions.inside[who]]
        drunk = {p: [i for i in items.values() if r.random() < .5] for p, items in run.belts.items()}
        tally = {p: [r.randrange(3), 3 + r.randrange(4)] for p in sorted(run.fighters)}
        return [run.id] if kind == "fight" else [run.id, run.fight or "f1", r.random() < .6, 30.0, sorted(run.present), drunk, tally]

    def request(self):
        g, r = self.d.game, self.rng
        command = r.choice(list(COMMANDS))
        args = [self.pools[s]() for s in SLOTS[command].split()]
        room = [(e.id, x) for e in g.estates.owned.values() if e.owner == self.who for x in e.rooms]
        if command in ("estate.style", "estate.furnish") and room:
            args[:2] = r.choice(room)
        elif command == "estate.style":
            args[3] = r.choice(RULES.estate["styles"][args[2]])["id"]
        elif command == "guild.accept":
            args = [r.choice([x.id for x in g.guilds.guilds.values() if self.who in x.invites] or args)]
        elif command in ("guild.promote", "guild.kick") and self.who in g.guilds.of:
            args[0] = r.choice(list(g.guilds.guild_of(self.who).ranks))
        if command == "market.buy" and g.market.open:
            args[0] = r.choice(list(g.market.open))
            args[1] = g.market.open[args[0]]["price"]
        elif command == "animal.breed" and r.random() < .8:
            own = [a for a in g.herd.animals.values() if a.owner == self.who]
            pairs = [(a, b) for a in own for b in own if a.sex == "F" and b.sex == "M" and a.family == b.family and a.pen and a.pen == b.pen]
            if pairs:
                pair = r.choice(pairs)
                args = [pair[0].id, pair[1].id, args[2], None]
        elif command == "bank.send":
            args[2] = g.bank.fee(args[1])
        elif command == "guild.sign":
            args[1] = next((x.asked[args[0]]["gold"] for x in g.guilds.guilds.values() if args[0] in x.asked), 1)
        elif command == "feast.fit" and r.random() < .7:
            args[0] = (g.feast.next_part(self.who) or {"id": "rien"})["id"]
        return command, args

    def fact(self):
        g, r = self.d.game, self.rng
        kind = r.choice(list(FACTS))
        args = [self.values[c]() for c in FACTS[kind][0].replace("/", "")]
        if kind == "do":
            command = r.choice(sorted(self.d.b.attested))
            inner = [self.pools[s]() for s in SLOTS[command].split()]
            if command == "dungeon.enter":
                self.d.fact(self.who, "zone", r.choice(self.d.b.x.ref.dungeons[inner[0]]["entrance_zone_ids"]), True)
                inner[1] = r.random() < .1
            elif command.startswith("tide."):
                self.d.fact(self.who, "zone", RULES.rarities["tide"]["zone_id"], True)
                if command in ("tide.gather", "tide.haul"):
                    self.d.wait(seconds=700)
            elif command == "belt.arrive" and r.random() < .8:      # une ville, la route, puis le sablier
                for zone in ("orea_quay", "seed_fold"):
                    self.d.fact(self.who, "zone", zone, True)
                self.d.wait(seconds=11)
                self.d.fact(self.who, "do", "belt.use", ["way_back"])
                if r.random() < .3:
                    self.d.fact(self.who, "stirred")
                self.d.wait(seconds=11)
            spot = self.values["P"]()
            if command.startswith("fall.") and g.falls.bundles and r.random() < .9:      # là où il est resté, avec le temps qu'il faut
                inner = [r.choice([k for k, b in g.falls.bundles.items() if b["owner"] == self.who] or list(g.falls.bundles))]
                kind_, zone, at = g.falls.bundles[inner[0]]["place"]
                if kind_ == "zone":                # sinon il attend devant une salle de donjon
                    spot = at
                    self.d.fact(self.who, "zone", zone, True)
                if command == "fall.untie":
                    self.d.wait(seconds=11)
                    self.d.fact(self.who, "do", "fall.reach", inner, [], list(spot))
                    self.d.wait(seconds=9)
            args = [command, inner, r.sample(self.people, 2), list(spot)]
        elif kind == "zone":
            args = [r.choice(list(RULES.zones)), True]
        elif kind == "quest" and r.random() < .7:
            q = r.choice(list(self.d.b.town.quests))
            args = [q, 0 if self.d.b.town.scripts.get(q, {}).get("reward_variants") else -1]
        elif kind in ("ride", "lived"):
            args = [r.choice(list(g.herd.animals)[-20:] or ["rien"]), *([.5] if kind == "ride" else [r.choice(sorted({m["deed"] for m in RULES.marks.values()})), 1])]
        elif kind == "gather":
            args = [r.choice(list(RULES.items)), r.choice([1, 3, 40])]
            if args[0] in LINKED:
                args[0] = "ore_fragment"
        elif kind == "slain":
            args = [r.choice([c for c, x in RULES.creatures.items() if x["disposition"] in ("hostile", "neutral", "boss")]), "%d:z1:a:%d" % (self.d.day(), r.randrange(10 ** 6))]
            args += ["base", r.choice(list(self.d.b.x.ledger.ref.ages)), r.uniform(1, 90)][:r.randrange(4)]
        elif kind in ("vote", "prepare"):
            choice = r.choice(list(self.d.b.town.choices))
            args = [choice, *([r.choice(list(self.d.b.town.choices[choice]["ballot"]["options"]))] if kind == "vote" else [])]
        elif kind == "trail":
            uid = r.choice(list(RULES.uniques))
            args = [uid, r.choice(RULES.uniques[uid]["trail_zone_ids"])]
        elif kind == "victory":
            args = ["rencontre%d" % r.randrange(10 ** 6), "plate_breaker", [self.who, *r.sample([p for p in self.people if p != self.who], 2)], 80.0]
        elif kind in ("fight", "settle") and self.who in g.expeditions.inside:
            args = self.bout(kind, self.who)
        elif kind == "drank":
            args = [r.choice([i for i in g.belt.carried(self.who).values() if i] or list(g.belt.rows))]
        elif kind == "offer":
            args = [r.choice([2, 6, 40])]
        elif kind == "ruin":
            args = [r.choice(sorted(g.evolution.known["ruin"]))]
        elif kind == "sheet":
            args = [r.choice(list(self.d.b.x.ref.classes)), r.choice([12, 40, 60])]
        return kind, args

    def say(self, by_zone, who, name, *args):
        """Dit une demande ou un fait, et retient ce qui a réussi et ce qui a cassé."""
        d, errors = self.d, self.d.b.count["errors"]
        ok, result, _ = (d.fact if by_zone else d.act)(who, name, *args)
        self.ok[("fait " if by_zone else "") + name] += ok
        if by_zone and name == "do" and ok:
            self.ok[args[0]] += 1
        if d.b.count["errors"] > errors:
            why = next(row for kind, row in reversed(d.logs) if kind in ("panne", "message impossible"))
            self.broken.setdefault((name, why.get("error"), why.get("text", why.get("why", ""))[:120]), args)
        return result

    def scene(self):
        """Une suite à deux dont chaque geste peut manquer ou se dire deux fois : le hasard seul n'irait jamais au bout d'un troc."""
        d, g, r = self.d, self.d.game, self.rng
        a, b = r.sample(self.people, 2)
        act = lambda who, command, *args: lambda: self.say(False, who, command, *(x() if callable(x) else x for x in args))
        do = lambda who, command, *args: lambda: self.say(True, who, "do", command, [x() if callable(x) else x for x in args], [], [5, 0, 5])
        walk, wait = lambda who, zone: lambda: d.fact(who, "zone", zone, True), lambda s: lambda: d.wait(seconds=s)
        alone = lambda who: lambda: d.tell("party", who=who, party=0)
        team = lambda: [d.tell("party", who=who, party=9) for who in (a, b)]
        bout = lambda kind: lambda: a in g.expeditions.inside and self.say(True, a, kind, *self.bout(kind, a))
        rooms = [bout(kind) for _ in range(r.choice([2, 12])) for kind in ("fight", "settle")]
        version = lambda: g.barter.tables.get(g.barter.at.get(a), {"version": 1})["version"]
        last, swap = lambda table: lambda: (list(table) or ["rien"])[-1], lambda: (list(g.barter.board) or ["rien"])[-1]
        room = r.choice([x for x, row in self.d.b.x.ref.dungeons.items() if row["group_max"] > 1])
        oath = r.sample([*self.d.b.x.oaths(room)], min(1, len(self.d.b.x.oaths(room))))
        door, field = self.d.b.x.ref.dungeons[room]["entrance_zone_ids"][0], r.choice(["seed_fold", "suture_border"])
        city = r.choice(list(g.stalls.r["cities"]))
        there, piece, recipe = g.cities.r[city]["zone_ids"][0], r.choice([i for i in g.forge.gear if RULES.items[i]["min_level"] <= 60]), r.choice([x for x, row in RULES.recipes.items() if row["min_skill"] <= 3])
        goods = r.choice([i for i, row in RULES.items.items() if row["tradable"] and i not in LINKED and g.orders.dearest(i) >= 2])
        order, fee = last(g.orders.open), lambda: g.forge.step(a, piece)["fee"]
        smith, home = g.cities.r[g.forge.r["tiers"][0]["city"]]["zone_ids"][0], lambda: next((x.id for x in g.estates.owned.values() if x.owner == a and x.rooms), "rien")
        gesture, found, gem, outfit = self.pools["gesture"], r.choice(list(g.lost.rows.values())), r.choice(list(self.d.b.desk.c.objects.values())), r.choice([x for x in g.outfits.rows.values() if "when" not in x["looks"][0]])
        guild, asked = lambda: g.guilds.of.get(a, "rien"), lambda: (list(g.guilds.guilds[guild()].asked) if guild() in g.guilds.guilds else ["rien"])[-1:][0] if guild() != "rien" and g.guilds.guilds[guild()].asked else "rien"
        free = lambda who: lambda: who in g.guilds.of and [self.say(False, who, x) for x in ("guild.leave", "guild.disband")]
        steps = r.choice([
            [free(a), free(b), lambda: d.w.grant(a, 30_000, []), act(a, "guild.create", "Ordre %d" % r.randrange(10 ** 6)), act(a, "guild.invite", b), act(b, "guild.accept", guild), act(a, "guild.promote", b, r.choice(list(RULES.ranks)[:3])),
             act(a, "guild.deposit_gold", 9000), act(a, "guild.deposit_item", "ore_fragment", 5), wait(r.choice([1, 8 * 86400])), act(a, "guild.withdraw", 50), act(a, "guild.take", "ore_fragment", 1), act(a, "guild.ask", 6000),
             r.choice([act(b, "guild.sign", asked, 6000), act(b, "guild.refuse", asked)]), r.choice([act(b, "guild.leave"), act(a, "guild.kick", b), act(a, "guild.promote", b, "founder")])],
            [walk(a, there), act(a, "work.start", recipe, 1), *[act(a, "work.play", gesture) for _ in range(r.choice([0, 3, 14]))], act(a, "work.finish")],
            [walk(a, smith), act(a, "forge.temper", piece, fee), act(a, "forge.undo", piece + "_t1", 1)],
            [walk(a, g.cities.r[found["city"]]["zone_ids"][0]), *[act(a, "lost.try", found["id"], r.sample(found["among"], 4)) for _ in range(4)]],
            [walk(a, self.d.b.desk.c.place["zone_id"]), act(a, "gem.buy", gem["id"], gem["price"], 0 if gem["earned_only"] else gem["price"]), act(a, "gem.return", gem["id"])],
            [lambda: d.w.apply(g.outfits._give, a, outfit["id"]), wait(20), act(a, "outfit.wear", outfit["id"], outfit["looks"][0]["id"]), r.choice([act(a, "outfit.remove"), act(a, "outfit.open", outfit["id"])])],
            [walk(a, there), act(a, "stall.swap", lambda: r.choice(list(g.stalls.today(city))), 1), act(a, "stall.gift", city)],
            [walk(a, there), walk(b, there), act(a, "order.seek", goods, 3, 2, r.choice([None, b])), act(b, "order.fill", order, r.choice([1, 3]), 2, 0), r.choice([act(a, "order.take", order, 0), act(a, "order.cancel", order, 0)])],
            [walk(a, there), walk(b, there), act(a, "order.make", recipe, 1, 1), act(b, "order.fill", order, 1, 1, 0), act(a, "order.take", order, 0)],
            [walk(a, "orea_quay"), act(a, "estate.access", home, "public"), act(b, "home.sign", home, self.pools["mark"]), act(a, "home.show", home, "main", lambda: [["wall", 0, x] for x in g.keepsakes.proofs(a)[-1:]]), act(a, "home.notch", home), act(a, "home.erase", home, r.choice([a, b]))],
            [walk(a, "orea_quay"), walk(b, "orea_quay"), act(a, "barter.invite", b), r.choice([act(b, "barter.accept", a), act(b, "barter.accept", a), act(b, "barter.refuse", a)]), act(a, "barter.offer", self.pools["goods"], r.choice([0, 50])),
             act(b, "barter.offer", self.pools["goods"], 0), act(a, "barter.agree", version), r.choice([wait(1), act(a, "barter.withdraw")]), act(b, "barter.agree", version), act(a, "barter.leave")],
            [walk(a, "orea_quay"), walk(b, "orea_quay"), act(a, "barter.post", self.pools["item"], 1, self.pools["item"], 1), r.choice([act(b, "barter.take", swap, 200), act(a, "barter.cancel", swap)])],
            [alone(a), alone(b), walk(a, door), walk(b, "orea_quay"), act(a, "dungeon.ready", room), wait(11), act(a, "flare.fire", "sun_flare", room), act(b, "flare.answer", last(g.flares.calls)), r.choice([wait(1), act(b, "flare.hush")]),
             act(a, "flare.welcome", b), do(b, "flare.come"), walk(b, door), act(b, "dungeon.ready", room), r.choice([act(a, "flare.douse"), do(a, "dungeon.enter", room, False)]), wait(1900)],
            [walk(a, field), walk(b, field), lambda: self.say(True, a, "fell", [5, 0, 5]), wait(11), do(r.choice([a, a, b]), "fall.reach", last(g.falls.bundles)), wait(9), r.choice([wait(1), lambda: d.fact(a, "stirred")]),
             do(a, "fall.untie", last(g.falls.bundles)), do(b, "fall.untie", last(g.falls.bundles))],
            [team, walk(a, door), walk(b, door), act(a, "dungeon.ready", room), act(b, "dungeon.ready", room), wait(11), do(a, "dungeon.enter", room, False), *rooms, act(b, "dungeon.leave"), act(a, "dungeon.leave")],
            [team, walk(a, door), walk(b, door), act(b, "dungeon.ready", room, *oath), wait(11), do(a, "dungeon.enter", room, False, *oath), *rooms]])
        for one in steps:
            for _ in range(r.choice([0, 1, 1, 1, 1, 1, 1, 1, 1, 2])):
                one()

    def pages(self):
        """Chaque page, pour chaque personne, après tout ce désordre : aucune ne casse, et la plus longue tient dans un message."""
        d, g, longest = self.d, self.d.game, (0, "")
        size = lambda v: 1 + sum(size(x) for x in (v.values() if isinstance(v, dict) else v if isinstance(v, (list, tuple)) else ()))
        for who in self.people:
            homes, own = [e.id for e in g.estates.owned.values()][-6:], lambda table: [[k] for k in list(table)[-3:]]
            args = {"coffer": own(g.bank.coffers), "market": [["ore_fragment"]], "hall": own(g.guilds.guilds), "house": [[e, x] for e in homes for x in list(g.estates.owned[e].rooms)[:2]], "trail": own(RULES.uniques), "price": [["ore_fragment", 3]],
                    "falls": [["seed_fold"], ["suture_border"]], "door": own(d.b.x.ref.dungeons), "sign": [[p] for p in self.people], "person": [[p] for p in self.people], "work": own(RULES.recipes), "forge": own(g.forge.gear),
                    "front": [[e] for e in homes], "home": [[e] for e in homes], "oath": own(d.b.x.ref.dungeons)}
            for name in VIEWS:
                for row in args.get(name, [[]]):
                    errors = d.b.count["errors"]
                    ok, result, why = d.ask(who, name, *row)
                    if d.b.count["errors"] > errors:
                        self.broken["page", name, why] = row
                    longest = max(longest, (size(result), name))
        return longest

    def step(self, n):
        d, r = self.d, self.rng
        who, by_zone = r.choice(self.people), r.random() < .45
        self.who = who
        name, args = self.fact() if by_zone else self.request()
        if not by_zone and r.random() < .6 and d.game.cities.of(who) is None:
            d.fact(who, "zone", "orea_quay", True)
        if r.random() < .12 and args:
            args[r.randrange(len(args))] = r.choice(JUNK)
        if r.random() < .02:
            args = args[1:]
        self.say(by_zone, who, name, *args)
        if n % 25 == 0:
            self.stock()
        if n % 10 == 0:
            self.scene()
        if n % 20 == 0:
            trade, page, o = r.choice([None, "goods", *d.game.signs.trades]), r.randrange(2), d.game.orders
            if d.b.wanted.page(who, trade, page * o.r["board_rows"], o.r["board_rows"]) != o.board(who, trade, page):
                self.broken["commandes"] = (who, trade, page)        # notre rangement doit dire la même chose que la règle
            d.wait(r.random() * 5)
            d.tell("party", who=who, party=r.randrange(3))
            if r.random() < .2:
                d.place(who, "orea", out=True)
            elif who in d.b.x.inside:
                d.place(who, "dungeon", d.b.x.inside[who])
        if n % 300 == 0:                           # jusqu'à la prochaine basse mer, ou au prochain vote
            tide, day = RULES.rarities["tide"], d.w.now / 24
            tides = [tide["first_day"] - 1 + k * tide["every_days"] + tide["waters_h"][0] / 24 + .001 for k in range(tide["tides"])]
            votes = [RULES.events[c["event_id"]]["start_day"] - .5 for c in d.b.town.choices.values()]
            later = [x for x in (*tides, *votes) if x > day]
            d.wait((min(later) - day) * 24 if later else 0)


def main(seed, count):
    c = Chaos(seed)
    for n in range(count):
        c.step(n)
    d, longest = c.d, c.pages()
    print("graine", seed, "jour", d.day(), "réussies", sum(c.ok.values()), "sur", count, "audit", d.w.audit(), d.game.tides.audit(), "arrêt", repr(d.b.stopped), "page la plus longue", longest)
    print("  jamais réussies :", ", ".join(k for k in [*COMMANDS, *("fait " + f for f in FACTS)] if not c.ok[k]))
    for key, args in c.broken.items():
        print("  PANNE", key, repr(args)[:200])
    return not c.broken and not d.b.stopped and not d.w.audit()


if __name__ == "__main__":
    sys.exit(not main(int(sys.argv[1]), int(sys.argv[2])))
