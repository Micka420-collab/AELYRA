"""Un monde déjà peuplé, puis des milliers de demandes au hasard : chaque commande doit réussir, et rien ne doit se créer ni se perdre."""
from collections import Counter
from random import Random
import unittest

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import PEARL, REF, Rare
from tools.combat.bots import make
from tools.estate.game import COMMANDS
from tools.estate.world import Refused
from tools.story.engine import State, World as Tale

D, E = "c:dan", "c:eve"
PEOPLE = (A, B, C, D, E)
FLASKS, REMEDIES = ([r["id"] for r in REF.combat["potion"]["belt"] if r["slot"] == slot] for slot in ("flask", "remedy"))
ROAD = next(z["id"] for z in RULES.zones.values() if z["risk"] == "frontier_pve")


class StormTest(Rare):
    def peopled(self, rng):
        g, w = self.g, self.w
        self.stock = [i for i in RULES.items if RULES.items[i]["category"] != "quest" and i != RULES.rarities["tide"]["item_id"]]
        for who in PEOPLE:
            w.levels[who] = 30
            w.grant(who, 60000)
            w.apply(g.hunt.served, who)
            self.give(who, *((i, 2 if i == "rebirth_seal" else 60) for i in self.stock))
            g.voice.place[who] = ("z", rng.uniform(0, 6), rng.uniform(0, 6))
        self.x.sheet = lambda who: make(REF, "axe", 14, "legendary")
        g.kitchen.near = g.tides.near = g.falls.near = lambda *_: True
        self.deaths = 0
        g.tides.active = 1000
        for who in PEOPLE:
            pen = self.do(who, "estate.buy", "plot_orea_heights_pen_01")
            self.do(who, "estate.upgrade", pen)
            self.do(who, "estate.upgrade", pen)
            self.do(who, "estate.buy", "plot_orea_quay_house_01")
            for sex in "FM":
                for a in (self.animal(who, sex=sex), self.animal(who, sex=sex, family="fold_hare", ready=False)):
                    if a.family == "caravan_beast":
                        self.do(who, "animal.move", a.id, pen)
            for quest in ("q_pearl_hunt", "q_relay", "q_rhyme"):
                g.evolution.tell(who, "quest", quest)
            w.grant(who, 0, [(PEARL, 13)])             # des nacres d'une marée d'avant, que le compte des marées connaît
        g.tides.found = g.tides.opened[(0, 0)] = 13 * len(PEOPLE)
        g.outfits.story = lambda who: (State("Voyageur", flags=frozenset({"relay_watch"})), Tale())
        for who in PEOPLE:                                     # des gens de métier, connus du comptoir ; un procédé retrouvé jadis s'enseigne
            g.workshop.made.update({(who, trade): 80 for trade in ("alchemy", "cooking", "forge", "woodwork")})
            g.stalls.esteem[(who, "city_orea")] = 400
        g.workshop.firsts["lost:lost_tide"] = ("c:zoe", 0.0)
        uid = next(iter(RULES.uniques))
        w.now = (RULES.uniques[uid]["open_day"] - 1) * 24.0
        w.apply(g.trails.announce, uid)
        for i, zone in enumerate(RULES.uniques[uid]["trail_zone_ids"]):
            w.now += 24
            w.apply(g.trails.follow, C, uid, zone)
        w.now += 336
        w.apply(g.trails.draw, uid)

    def crews(self):
        """Deux guildes complètes : le hasard finit toujours par les défaire."""
        g, w = self.g, self.w
        for boss, first, *others in (("chaos_warden", A, B, C), ("tide_warden", D, E)):
            mine = g.guilds.guild_of(first)
            gid = mine.id if mine else self.do(first, "guild.create", "Quai %d %s" % (self.n, first[2:]))
            guild = g.guilds.guilds[gid]
            for who in others:
                if who not in g.guilds.of and guild.ranks[first] == "founder":
                    self.do(first, "guild.invite", who)
                    self.do(who, "guild.accept", gid)
                    self.do(first, "guild.promote", who, "officer")
            w.grant("g:" + gid, 20000, [(i, 30) for i in self.stock[:40]])
            g.truces.enter(first, "orea_refuge")
            w.apply(w.assign, g.bank.guarded, first, None)             # le hasard a pu verrouiller son compte
            if guild.hq is None and guild.ranks[first] == "founder":
                self.do(first, "estate.buy", "plot_orea_refuge_guild_hq_01")
            guild.victories[boss] = {"count": 1}
        g.lost.known.clear()                       # chacun a de nouveau quelque chose à chercher
        for who in PEOPLE:
            w.grant(who, 20000)

    def moment(self, rng, fast):
        """Faits du serveur, qu'aucun client ne demande."""
        g, w = self.g, self.w
        for who in PEOPLE:
            if rng.random() < .3:
                sea = ("halmyre_roofs", "halmyre_gate") * 3 if g.tides.water() else ()
                g.truces.enter(who, rng.choice(("orea_refuge", "orea_refuge", "orea_quay", "orea_heights", ROAD, "silent_city", "silent_city", *sea)), confirmed=True)
            if rng.random() < .1:
                w.apply(g.hunt.wear, who, rng.random())
            if rng.random() < .01 and who in g.truces.entered and who not in g.expeditions.inside:
                self.deaths += 1
                if g.falls.fallen("mort %d" % self.deaths, who, (0, 0))["bundle"]:
                    self.give(who, *((i, 5) for i in self.stock if i != "rebirth_seal"))        # de quoi continuer l'essai
            if rng.random() < .03:
                g.truces.struck(who, rng.choice([None, *(p for p in PEOPLE if p != who)]))
        if rng.random() < .2:
            who = rng.choice(PEOPLE)
            g.truces.set_party(who, rng.choice((None, "p1", "p2")))
        for speaker in PEOPLE:
            g.voice.mix(speaker)
        for a in list(self.h.animals.values()):
            if rng.random() < .1:
                self.w.apply(self.fresh, a)
        w.advance(rng.choice((0, 1, 3, 9)) if fast else rng.choice((0, .003, .03, .15)))
        if not fast and g.tides.water() is None:
            w.advance(6 - w.now % 6)               # la prochaine basse mer
        if g.tides.water() is not None:
            w.apply(g.tides.rise)
        if g.works.current() and g.works.current()["id"] not in g.works.goal:
            w.apply(g.works.open, 100)
        w.apply(g.bank.deliver)
        g.hourly()

    def fresh(self, a):
        self.w.touch(a)
        self.h.settle(a)
        a.gauges = {k: 90.0 for k in a.gauges}
        a.xp = 100000
        a.growth = max(a.growth, 1000.0)

    def order(self, rng, who):
        """Une demande plausible, la bonne une fois sur deux environ."""
        g, w, h = self.g, self.w, self.h
        any_ = lambda rows, other="rien": rng.choice(list(rows) or [other])
        command = rng.choice(list(COMMANDS))
        if command in ("guild.disband", "guild.leave", "guild.kick") and rng.random() < .8:
            command = "guild.withdraw"             # sinon plus personne n'a de guilde au bout d'un instant
        if who not in g.guilds.of and rng.random() < .1:
            command = rng.choice(("guild.accept", "guild.accept", "guild.create"))
        table = g.barter.tables.get(g.barter.at.get(who))
        waiting = [c for c, on in (("belt.arrive", who in g.belt.leaving), ("bank.cancel", any(row["from"] == who for row in g.bank.pending.values())), ("work.play", who in g.careful.open), ("dungeon.leave", who in g.expeditions.inside), ("tide.reach", who not in g.tides.channel and g.tides.visible(who)), ("flare.douse", who in g.flares.by), ("tide.gather", g.tides.water() and g.tides.channel.get(who, ("",))[0] in g.tides.nests), ("tide.haul", g.tides.water() and g.tides.boats.get(who, ())[:2] == g.tides.water()),
                                   ("barter.accept", any(x[0] == who for x in g.barter.asked.values())), ("barter.offer" if table and not table["goods"].get(who) else rng.choice(("barter.agree", "barter.agree", "barter.offer", "barter.leave")), table),
                                   (rng.choice(("guild.sign", "guild.sign", "guild.refuse")), g.guilds.guild_of(who) and g.guilds.guild_of(who).asked)) if on]
        if waiting and rng.random() < (.9 if any(c.startswith("barter") for c in waiting) else .25):
            command = rng.choice(waiting)          # finir ce qui est commencé
        here = g.truces.entered.get(who, (None,))[0]
        lying = [k for k, b in g.falls.bundles.items() if (b["others"] or b["owner"] == who) and b["place"][1] == here]
        call = g.flares.calls.get(g.flares.by.get(who), {"answers": ()})
        hot = [c for c, on in (("fall.untie", who in g.falls.hands), ("fall.reach", lying and who not in g.falls.hands), ("flare.welcome", call["answers"]), ("barter.withdraw", table and who in table["yes"]),
                               ("barter.refuse", rng.random() < .3 and any(x[0] == who for x in g.barter.asked.values())), ("flare.fire", here == "silent_city" and rng.random() < .1), ("flare.answer", g.truces.party_of.get(who) is None and who not in g.flares.said and g.flares.sky(who)), ("flare.come", any(who in c["friends"] for c in g.flares.calls.values()))) if on]
        if hot and rng.random() < .7:
            command = rng.choice(hot)
        mine = [a for a in h.animals.values() if a.owner == who]
        animal = any_(a.id for a in mine)
        a = h.animals.get(animal)
        homes = [e for e in g.estates.owned.values() if e.owner == who or g.guilds.guild_of(who) and e.owner == g.guilds.guild_of(who).holder]
        home = any_(homes, None)
        rooms = [r["id"] for r in RULES.offers[home.offer].get("rooms", ())] if home else []
        pen = any_(e.id for e in homes if e.id in h.pens)
        guild = g.guilds.guild_of(who)
        mate = any_(p for p in PEOPLE if p != who)
        alone = any_((p for p in PEOPLE if p not in g.guilds.of), mate)
        members = any_((p for p in guild.ranks if p != who) if guild else (), mate)
        n = rng.choice((1, 2, 5, 40, 300, 900))
        item = rng.choice(self.stock)
        boxes = [c for c in g.bank.coffers.values() if c.owner == who or guild and c.owner == guild.holder]
        box = any_(boxes, None)
        sale = any_(g.market.open)
        price = g.market.open.get(sale, {"price": 7})["price"]
        swap, near = any_(g.barter.board), any_((p for p in PEOPLE if p != who and g.barter.asked.get(p, ("",))[0] == who), mate)
        female = any_((x.id for x in mine if x.sex == "F" and x.pen), animal)
        male = any_((x.id for x in h.animals.values() if x.id != female and x.sex == "M" and female in h.animals and x.family == h.animals[female].family and x.pen == h.animals[female].pen), animal)
        stud = h.animals[male].stud if male in h.animals and h.animals[male].owner != who else None
        seen = g.tides.visible(who)
        part = g.feast.next_part(who)
        at = g.cities.of(who) or "city_orea"
        ready = [i for i in self.stock if i in g.forge.gear or RULES.items[i].get("tier")]
        fit = [(i, step["fee"]) for i in rng.sample(ready, 12) if RULES.items[i].get("tier", 0) < g.forge.law["max_tier"][RULES.items[i]["rarity"]] and (step := g.forge.step(who, i))["city"] == at] if command == "forge.temper" else ()
        ordered = any_((o for o, row in g.orders.open.items() if row["owner"] != who and row["qty"] and self.able(who, row)) if command == "order.fill" else (o for o, row in g.orders.open.items() if row["owner"] == who))
        fallen = any_(lying)
        layout = [["table_coral", rng.uniform(-2, 2), rng.uniform(-1, 2), 0]] * rng.randint(0, 1)
        asked = any_(((r, row) for r, row in guild.asked.items()) if guild else (), ("r0", {"gold": 5}))
        house = any_((e for e in homes if e.rooms), None)
        street = any_((e.id for e in g.estates.owned.values() if e.rooms and g.estates.can_enter(who, e.id)), "e0")
        souvenirs = [[place, rng.randrange(room), rng.choice(g.keepsakes.proofs(who) or ["rien"])] for place, (_, room) in (g.keepsakes.places(house, "main") if house else {}).items() if rng.random() < .3]
        outfit = any_(o for p, o in g.outfits.owned if p == who)
        torn = any_((o for p, o in g.outfits.trouble if p == who and g.outfits.state(p, o) == "lost"), outfit)
        mend = lambda o: g.outfits.r["mend"]["gold"][g.outfits.rows[o]["rarity"]] if o in g.outfits.rows else 40
        args = {
            "animal.tame": lambda: ("caravan_beast", "song_lure"), "animal.name": lambda: (animal, "Petit Quai"), "animal.feed": lambda: (animal, any_(h.family(a)["diet"]) if a else "rien"),
            "animal.move": lambda: (animal, rng.choice((None, pen))), "animal.evolve": lambda: (animal, rng.choice("ab")), "animal.equip": lambda: (animal, rng.choice(list(RULES.gear))),
            "animal.unequip": lambda: (animal, rng.choice(("saddle", "bags"))), "animal.breed": lambda: (female, male, rng.random() < .5, stud), "animal.birth": lambda: (any_((x.id for x in mine if x.pregnancy), female),),
            "animal.stud": lambda: (any_((x.id for x in mine if x.sex == "M"), animal), rng.choice((None, 30))), "pen.object": lambda: (pen, rng.choice(list(RULES.objects))),
            "estate.buy": lambda: (rng.choice(list(RULES.plots)),), "estate.room": lambda: (home and home.id or "e0", any_(r for r in rooms if r not in home.rooms) if home else "rien"), "estate.style": lambda: (home and home.id or "e0", "main", "walls", rng.choice(("dawn", "lime"))),
            "estate.furnish": lambda: (home and home.id or "e0", "main", layout), "estate.access": lambda: (home and home.id or "e0", rng.choice(RULES.estate["access"])), "estate.friend": lambda: (home and home.id or "e0", mate, rng.random() < .5),
            "home.show": lambda: (house.id if house else "e0", "main", souvenirs), "home.name": lambda: (house.id if house else "e0", rng.choice(("Le Repos", "Chez nous", None))),
            "home.sign": lambda: (street, rng.choice(list(g.keepsakes.signs))), "home.notch": lambda: (street,), "home.erase": lambda: (house.id if house else "e0", rng.choice(PEOPLE)),
            "guild.create": lambda: (rng.choice(("Les Vents", "Les Rames", "La Jetée")),), "guild.invite": lambda: (alone,), "guild.accept": lambda: (any_(x for x, y in g.guilds.guilds.items() if who in y.invites),),
            "guild.kick": lambda: (members,), "guild.promote": lambda: (members, rng.choice(("member", "officer", "officer", "recruit"))), "guild.deposit_gold": lambda: (n,), "guild.deposit_item": lambda: (item, 1),
            "guild.withdraw": lambda: (n,), "guild.take": lambda: (self.stock[rng.randint(0, 39)], 1), "guild.exhibit": lambda: (list(guild.victories)[:rng.randint(0, 1)] if guild else [],), "guild.ask": lambda: (n,),
            "guild.sign": lambda: (asked[0], asked[1]["gold"]), "guild.refuse": lambda: (asked[0],), "bank.guard": lambda: (rng.random() < .1,), "bank.send": lambda: (mate, n, g.bank.fee(n), "gift"),
            "bank.cancel": lambda: (any_(r for r, row in g.bank.pending.items() if row["from"] == who),), "coffer.open": lambda: (rng.choice(("me", "guild")), "Réserve"),
            "coffer.put": lambda: (box and box.id or "v0", item, 1), "coffer.take": lambda: (box and box.id or "v0", any_(i for (v, i), q in w.items.items() if box and v == "v:" + box.id and q) if box else "rien", 1),
            "coffer.share": lambda: (box and box.id or "v0", mate, rng.choice(("look", "put", "take", None))), "truce.damage": lambda: (rng.choice(("party", "guild")), rng.random() < .5),
            "belt.pick": lambda: rng.choice((("flask", rng.choice(FLASKS)), ("remedy", rng.choice(REMEDIES)), ("flask", None))), "belt.use": lambda: (rng.choice(("ward_echo", "lamp_drops", "way_back", "way_back")),),
            "meal.eat": lambda: (rng.choice(list(RULES.meals)),), "market.sell_item": lambda: (item, 1, rng.choice((40, 90, 4000))), "market.sell_animal": lambda: (animal, 200),
            "market.cancel": lambda: (any_(x for x, row in g.market.open.items() if row["owner"] == who),), "market.buy": lambda: (sale, price, self.way(who, sale)),
            "market.buyback": lambda: (item, 1), "barter.invite": lambda: (mate,), "barter.accept": lambda: (near,), "barter.offer": lambda: ([[item, 1]], rng.choice((0, 0, 40, 2500))),
            "barter.agree": lambda: (table["version"] - (rng.random() < .1) if table else 1,), "barter.post": lambda: (item, 1, rng.choice(self.stock), 1),
            "barter.take": lambda: (swap, self.way(who, swap, g.barter.board)), "barter.cancel": lambda: (any_(x for x, row in g.barter.board.items() if row["owner"] == who),), "craft.make": lambda: (rng.choice(list(RULES.recipes)), 1), "animal.dress": lambda: (animal, rng.choice(list(RULES.skins))),
            "dungeon.ready": lambda: ("dg_absent_house",), "dungeon.enter": lambda: ("dg_absent_house", False), "tide.reach": lambda: (any_(seen),),
            "barter.refuse": lambda: (near,), "fall.reach": lambda: (fallen,), "fall.untie": lambda: (g.falls.hands.get(who, (fallen,))[0],), "flare.fire": lambda: (rng.choice(("distress_flare", "sun_flare", "sun_flare")), "dg_absent_house"),
            "flare.welcome": lambda: (any_(call["answers"], mate),), "flare.answer": lambda: (any_(x["id"] for x in g.flares.sky(who)),),
            "works.give": lambda: ((g.works.current() or {"id": "rien"})["id"], 5), "market.shop": lambda: (item, 1), "feast.fit": lambda: (part["id"] if part else "rien",), "feast.light": lambda: (1,),
            "trail.claim": lambda: (next(iter(RULES.uniques)),), "voice.set": lambda: (rng.random() < .8, rng.random() < .7), "voice.mute": lambda: (mate, rng.random() < .2), "voice.block": lambda: (mate, rng.random() < .1),
            "forge.temper": lambda: any_(fit, ("rien", 1)), "forge.undo": lambda: (rng.choice(ready), 1), "work.start": lambda: (rng.choice(list(RULES.recipes)), 1), "work.play": lambda: (rng.choice(("shape", "polish", "rest", "sign")),),
            "stall.swap": lambda: (rng.choice(list(g.stalls.today(at))), 1), "stall.gift": lambda: (at,), "lost.try": lambda: ("lost_tide", rng.sample(g.lost.rows["lost_tide"]["among"], 4)), "lost.learn": lambda: ("lost_tide", g.lost.rows["lost_tide"]["fee_gold"]),
            "order.seek": lambda: (item, rng.choice((1, 3)), rng.choice((2, 30, 5000)), rng.choice((None, None, mate, who))), "order.make": lambda: (rng.choice(list(RULES.recipes)), rng.choice((1, 2)), rng.choice((0, 3, 900)), rng.choice((None, None, mate))),
            "order.fill": lambda: (ordered, 1, g.orders.open.get(ordered, {"price": 1})["price"], 4), "order.take": lambda: (ordered, 4), "order.cancel": lambda: (ordered, 4),
            "outfit.wear": lambda: (outfit, any_(x["id"] for x in g.outfits.rows[outfit]["looks"]) if outfit in g.outfits.rows else "rien"), "outfit.open": lambda: (outfit,),
            "outfit.sew": lambda: ("outfit_lit_window", rng.choice((200, 200, 150))), "outfit.mend": lambda: (torn, mend(torn)), "outfit.tier": lambda: (rng.choice(g.evolution.r["plates"])["id"],),
            "title.wear": lambda: (rng.choice((None, *g.evolution.titles)),), "look.show": lambda: (rng.choice(("title", "seniority", "guild", "level")), rng.random() < .5),
            "voice.talk": lambda: (rng.choice(("speech", "whisper", "shout")),), "voice.report": lambda: (any_(g.voice.heard.get(who, ()), mate),),
        }.get(command)
        if args is None:
            letters = COMMANDS[command][2]
            args = lambda: {"": (), "i": (n,), "s": (animal,)}[letters]
        if command in ("estate.upgrade", "estate.sell"):
            args = lambda: (home.id if home else "e0",)
        if command in ("coffer.grow", "coffer.close"):
            args = lambda: (box.id if box else "v0",)
        return command, args()

    def able(self, who, row):
        """A de quoi livrer cette commande : l'objet, ou le métier."""
        return self.w.count(who, row["item"]) > 0 if "item" in row else True

    def way(self, who, sale, table=None):
        row = (self.g.market.open if table is None else table).get(sale)
        try:
            return self.g.cities.courier(who, row) if row else 0
        except Refused:
            return 0

    def test_every_command_succeeds_and_nothing_is_created(self):
        """Une seule année peut manquer de chance : on en rejoue d'autres jusqu'à ce que chaque commande ait réussi au moins une fois."""
        done, tried, proofs, self.fallen = Counter(), Counter(), set(), 0
        for seed in range(3, 11):
            if seed > 3:
                self.setUp()
            self.year(Random(seed), done, tried, proofs)
            if all(done[c] for c in COMMANDS):
                break
        self.assertEqual({c: tried[c] for c in COMMANDS if not done[c]}, {}, "chaque commande doit aussi réussir, sinon l’essai ne prouve rien")
        self.assertEqual(proofs, {("craft.make", "recipe"), ("work.play", "recipe"), ("work.finish", "recipe"), ("order.fill", "recipe"), ("animal.birth", "birth"), ("works.give", "work"), ("feast.fit", "boat")}, "aucune autre demande ne fait avancer un personnage : ni or, ni vente, ni don")
        self.assertGreater(self.fallen, 0, "aucune tenue n’est jamais tombée, l’essai ne prouve rien pour elles")
        self.assertGreater(sum(done.values()), 3000)
        self.assertGreater(sum(done[c] >= 10 for c in COMMANDS), 60)

    def orphans(self):
        """Ce qui attend sous une lettre que plus rien ne connaît : de l'or ou des objets que personne ne reverra."""
        g, w = self.g, self.w
        waiting = {"m": {*g.orders.open, *(o["id"] for o in g.careful.open.values())}, "s": {*g.market.open}, "x": {*g.barter.tables, *g.barter.board}, "t": {*g.bank.pending},
                   "v": {*g.bank.coffers}, "k": {*g.falls.bundles}, "q": {*g.flares.calls}, "d": {*g.expeditions.runs}, "g": {*g.guilds.guilds}}
        held = {holder for holder, n in w.gold.items() if n} | {holder for (holder, _), n in w.items.items() if n}
        return sorted(h for h in held if h[2:] not in waiting.get(h[0], {h[2:]}))

    def year(self, rng, done, tried, proofs):
        asked = [None]
        self.peopled(rng)
        fact = self.w.fact

        def told(who, kind, what):
            if asked[0]:
                proofs.add((asked[0], kind))
            fact(who, kind, what)
        self.w.fact = told
        for tide in (10, 11, 12, 13):                      # jours de marée, pendant la fête : une journée lente, puis des semaines rapides
            self.w.now = max(self.w.now, (28 * tide - 1) * 24.0 - 100)
            self.crews()
            self.w.now = max(self.w.now, (28 * tide - 1) * 24.0)
            for step in range(6000):
                if step % 6 == 0:
                    self.moment(rng, step > 3000)
                who = rng.choice(PEOPLE)
                busy = [p for row in self.g.barter.tables.values() for p in row["sides"]] + [p for p, _ in self.g.barter.asked.values()]
                if busy and rng.random() < .8:             # un troc se conclut en quelques minutes : l'autre personne répond vite
                    who = rng.choice(busy)
                command, args = self.order(rng, who)
                before = self.photo() if step % 60 == 0 else None
                tried[command] += 1
                asked[0] = command
                try:
                    self.do(who, command, *args)
                    done[command] += 1
                except Refused:
                    if before is not None:
                        self.assertEqual(before, self.photo(), command)
                        self.assertEqual(self.orphans(), [], command)
                asked[0] = None
                lying = sorted((b["owner"], b["outfit"]) for b in self.g.falls.bundles.values() if b["outfit"])
                self.assertEqual(lying, sorted(k for k, state in self.g.outfits.trouble.items() if state == "fallen"), "une tenue à terre est dans un baluchon, et dans un seul : " + command)
                self.fallen += len(lying)
            self.assertEqual((self.w.audit(), self.orphans()), ([], []))


if __name__ == "__main__":
    unittest.main()
