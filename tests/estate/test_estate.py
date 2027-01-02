"""Élevage, domaines, guildes, repas, marché et trêves : règles et tentatives de triche."""
import copy
from pathlib import Path
import random
import unittest

from tools.combat.engine import Combat
from tools.combat.reference import Reference
from tools.estate import check
from tools.estate.page.build import build
from tools.estate.game import COMMANDS, Game
from tools.estate.world import Refused, Rules

RULES = Rules.load()
A, B, C = "c:ana", "c:bo", "c:cy"


class Base(unittest.TestCase):
    def setUp(self):
        self.g = Game(RULES, seed=7)
        self.w, self.h, self.n = self.g.world, self.g.herd, 0
        for who in (A, B, C):
            self.w.levels[who] = 20
            self.w.grant(who, 20000)
            self.w.apply(self.g.hunt.served, who)       # des gens du quartier, pas des inconnus

    def tearDown(self):
        self.assertEqual(self.w.audit(), [])

    def do(self, who, command, *args):
        self.n += 1
        return self.g.do("%d:k%d" % (self.w.now // 24, self.n), who, command, *args)

    def no(self, who, command, *args, text=None):
        """La demande est refusée et ne laisse aucune trace."""
        before = self.photo()
        with self.assertRaises(Refused) as caught:
            self.do(who, command, *args)
        self.assertEqual(before, self.photo(), command)
        if text:
            self.assertIn(text, str(caught.exception))

    def photo(self):
        def deep(o):
            return {k: copy.deepcopy(v) for k, v in o.__dict__.items()}
        return (dict((k, v) for k, v in self.w.gold.items() if v), dict((k, v) for k, v in self.w.items.items() if v), self.w.minted, self.w.burned, len(self.w.log),
                self.w.rng.state, dict(self.g.expeditions.ledger.claims), dict(self.g.expeditions.ledger.failures), {k: deep(a) for k, a in self.h.animals.items()}, {k: deep(p) for k, p in self.h.pens.items()},
                {k: deep(e) for k, e in self.g.estates.owned.items()}, {k: deep(x) for k, x in self.g.guilds.guilds.items()}, dict(self.g.guilds.of), copy.deepcopy(self.g.market.open), dict(self.w.made), dict(self.w.born),
                {k: deep(c) for k, c in self.g.bank.coffers.items()}, *(repr(sorted(getattr(part, name).items(), key=repr)) for part, names in (
                    (self.g.bank, "pending routes sent known arrivals dear guarded kept"), (self.g.feast, "boats lanterns"), (self.g.missions, "paid"), (self.g.cities, "met"),
                    (self.g.market, "concluded bought_back listed prices swing callers"), (self.g.barter, "asked tables at board posted gifts"), (self.g.hunt, "today worn"), (self.g.falls, "bundles hands seen"), (self.g.flares, "calls by said fired came runs kept helped"), (self.g.truces, "party_of"),
                    (self.g.expeditions, "outcomes"), (self.w, "levels"),
                    (self.g.evolution, "points opened deeds tally patches days knots doors solo crowns whorls drawn title_on tier_on hidden played"), (self.g.outfits, "owned trouble on fresh mended")) for name in names.split()))

    def give(self, who, *items):
        self.w.grant(who, 0, [(i, 1) if type(i) is str else i for i in items])

    def animal(self, owner=A, family="caravan_beast", sex=None, coat=None, gene=5, ready=True):
        a = self.w.apply(self.h.wild, family, owner)
        a.sex = sex or a.sex
        if coat:
            a.coat = tuple("%s_s%d" % (family, i) for i in coat)
        a.genes = {k: (gene, gene) for k in a.genes}
        if ready:
            a.gauges = {k: 100.0 for k in a.gauges}
            a.xp = 100000
        return a

    def pen(self, who=A, size=3):
        pid = self.do(who, "estate.buy", "plot_orea_heights_pen_01")
        for _ in range(size - 1):
            self.do(who, "estate.upgrade", pid)
        return pid

    def couple(self, coat_f=(1, 1), coat_m=(1, 1), who=A, **kw):
        pid = self.pen(who)
        f, m = self.animal(who, sex="F", coat=coat_f, **kw), self.animal(who, sex="M", coat=coat_m, **kw)
        for a in (f, m):
            self.do(who, "animal.move", a.id, pid)
        return pid, f, m

    def guild(self, *members, gold=30000):
        gid = self.do(A, "guild.create", "Les Marées")
        for who in members:
            self.do(A, "guild.invite", who)
            self.do(who, "guild.accept", gid)
        self.w.grant("g:" + gid, gold)
        return gid


class DataTest(unittest.TestCase):
    def test_data_is_sound(self):
        self.assertEqual(check.problems(RULES), [])

    def test_as_many_mounts_as_the_reference(self):
        mounts = [f for f in RULES.families.values() if f["role"] == "mount"]
        self.assertEqual(sum(len(check.varieties(f)) for f in mounts), 252)

    def test_check_sees_broken_data(self):
        def broken(change):
            raw = copy.deepcopy(RULES.raw)
            change(raw)
            return check.problems(Rules(raw))
        self.assertTrue(broken(lambda r: r["mounts"]["records"][0]["strains"][4].update(wild_weight=3)))
        self.assertTrue(broken(lambda r: r["mounts"]["records"][0]["forms"][0].update(element="or")))
        self.assertTrue(broken(lambda r: r["food"]["meals"][0]["effects"].update(hp=.5)))
        self.assertTrue(broken(lambda r: r["estate"]["truce"]["zone_rules"].update(safe="consent")))
        self.assertTrue(broken(lambda r: r["estate_plots"]["records"][0].update(zone_id="suture_border")))
        self.assertTrue(broken(lambda r: next(x for x in r["estate"]["guild"]["ranks"] if x["id"] == "officer").update(withdraw_per_day=399)))
        self.assertTrue(broken(lambda r: r["economy"]["market_hold"].update(level_max=59)))


    def test_page_is_built_from_the_data(self):
        page = build()
        self.assertNotIn("/*DATA*/", page)
        self.assertNotIn("/*CREATURES*/", page)
        drawn = (Path(__file__).resolve().parents[2] / "tools/estate/page/creatures.js").read_text("utf-8")
        for family in RULES.families:
            self.assertIn("\n  %s: () => ({" % family, drawn)


class LedgerTest(Base):
    def test_same_key_runs_once(self):
        self.give(A, ("amber_mash", 5))
        a = self.animal(ready=False)
        for _ in range(3):
            self.g.do("0:double", A, "animal.feed", a.id, "amber_mash")
        self.assertEqual(self.w.count(A, "amber_mash"), 4)
        with self.assertRaises(Refused):
            self.g.do("0:double", A, "animal.care", a.id)

    def test_key_belongs_to_its_actor(self):
        self.g.do("0:k", A, "guild.create", "Les Marées")
        self.g.do("0:k", B, "guild.create", "Les Vents")
        self.assertEqual(len(self.g.guilds.guilds), 2)

    def test_hostile_shapes_are_refused(self):
        a = self.animal()
        bad = (None, True, 1.5, -1, 0, "", "x" * 500, [], {}, float("nan"), float("inf"), 10 ** 30, a.id, "s1", "g:guild1", "__class__")
        rng = random.Random(1)
        for command, (_, _, form) in COMMANDS.items():
            for _ in range(60):
                args = [rng.choice(bad) for _ in range(rng.choice((len(form.replace("/", "")), rng.randint(0, 5))))]
                try:
                    self.do(A, command, *args)
                except Refused:
                    pass
        for command in ("grant", "world.grant", "animal.rode", "__init__", None, 3):
            self.no(A, command)
        for who in ("g:guild1", "s:s1", "", None, 4):
            with self.assertRaises(Refused):
                self.g.do("0:z", who, "guild.leave")

    def test_random_play_never_creates_wealth(self):
        """Des milliers d'actions au hasard : or et objets restent exacts, aucune erreur interne."""
        rng = random.Random(5)
        stock = [i for i in ("amber_mash", "lichen_bale", "song_lure", "pen_course", "table_coral", "sun_rug", "saddle_woven", "molt_shard_stone", "first_skin", "vigil_feast")]
        for who in (A, B, C):
            self.give(who, *((i, 40) for i in stock))
            self.do(who, "estate.buy", "plot_orea_heights_pen_01")
        words = lambda: [rng.choice(stock), *self.h.animals, *self.g.estates.owned, *self.g.market.open, *RULES.plots, *self.g.guilds.guilds, A, B, C, "a", "b", "main", "officer", "public", "party", "guild", "caravan_beast"]
        near = {"animal": lambda: self.h.animals, "pen": lambda: [e for e in self.g.estates.owned], "estate": lambda: [*self.g.estates.owned, *RULES.plots], "market": lambda: [*self.g.market.open, *stock, *self.h.animals], "meal": lambda: ["vigil_feast"]}
        done = 0
        for step in range(6000):
            command = rng.choice(list(COMMANDS))
            pick = {"s": lambda: rng.choice(words()), "o": lambda: rng.choice([None, *self.g.estates.owned]), "i": lambda: rng.choice((1, 2, 5, 50, 300)), "n": lambda: rng.choice((None, 5)),
                    "b": lambda: rng.random() < .5, "l": lambda: [[rng.choice(stock), rng.uniform(-4, 4), rng.uniform(-3, 3), rng.uniform(0, 360)] for _ in range(rng.randint(0, 3))]}
            before = self.photo() if step % 20 == 0 else None
            who, args = rng.choice((A, B, C)), [pick[c]() for c in COMMANDS[command][2].replace("/", "")]
            close = list(near.get(command.split(".")[0], dict)())
            if close and args and rng.random() < .8:
                args[0] = rng.choice(close)
            if command == "market.buy" and args[0] in self.g.market.open:
                args[1] = self.g.market.open[args[0]]["price"]
            try:
                self.do(who, command, *args)
                done += 1
            except Refused:
                if before:
                    self.assertEqual(before, self.photo())
            if step % 10 == 0:
                self.w.advance(rng.choice((0, 1, 9)))
            if step % 100 == 0:
                self.assertEqual(self.w.audit(), [])
                for item in stock:      # tout objet du monde se retrouve dans le journal
                    held = sum(n for (_, i), n in self.w.items.items() if i == item)
                    flow = sum((r[5] if r[2] is None else 0) - (r[5] if r[3] is None else 0) for r in self.w.log if r[1] == "item" and r[4] == item)
                    self.assertEqual(held, flow)
        self.assertGreater(done, 300)


class HerdTest(Base):
    def test_taming_costs_a_lure_and_three_tries_a_day(self):
        self.give(A, ("song_lure", 9))
        for _ in range(3):
            self.do(A, "animal.tame", "lichen_veil", "song_lure")
        self.assertEqual(self.w.count(A, "song_lure"), 6)
        self.no(A, "animal.tame", "lichen_veil", "song_lure", text="méfient")
        self.w.advance(24)
        self.do(A, "animal.tame", "lichen_veil", "song_lure")

    def test_level_comes_from_the_server(self):
        self.give(A, "song_lure")
        self.w.levels[A] = 14
        self.no(A, "animal.tame", "star_lynx", "song_lure", text="Niveau")

    def test_wild_animals_never_carry_awakened_strains(self):
        for _ in range(300):
            a = self.w.apply(self.h.wild, "fold_hare", A)
            self.assertFalse({"fold_hare_s5", "fold_hare_s6"} & set(a.coat))
            self.assertTrue(all(1 <= x <= 5 for pair in a.genes.values() for x in pair))

    def test_care_limit_and_trust(self):
        a = self.animal(ready=False)
        for _ in range(3):
            self.do(A, "animal.care", a.id)
        self.no(A, "animal.care", a.id, text="assez de soins")
        self.assertEqual(a.gauges["trust"], 37)

    def test_neglect_slows_but_never_harms(self):
        a = self.animal(ready=False)
        a.growth, xp = 0.0, a.xp
        self.w.advance(24 * 365)
        self.do(A, "animal.care", a.id)
        self.assertGreaterEqual(a.gauges["satiety"], 20)
        self.assertGreaterEqual(a.gauges["trust"], 10)
        self.assertTrue(self.h.adult(a))
        self.assertGreater(a.xp, xp)

    def test_growth_is_halved_when_hungry(self):
        fed, hungry = self.animal(ready=False), self.animal(ready=False)
        for a, s in ((fed, 100.0), (hungry, 30.0)):
            a.growth, a.gauges["satiety"] = 0.0, s
        self.w.advance(10)
        for a in (fed, hungry):
            self.do(A, "animal.care", a.id)
        self.assertAlmostEqual(fed.growth, 10)
        self.assertAlmostEqual(hungry.growth, 5)

    def test_diet_and_foreign_animals(self):
        a = self.animal(family="current_glider", ready=False)
        self.give(A, "amber_mash", "hearth_feast")
        self.give(B, "hearth_feast")
        self.no(A, "animal.feed", a.id, "amber_mash", text="régime")
        self.no(B, "animal.feed", a.id, "hearth_feast", text="pas à toi")
        self.no(B, "animal.release", a.id)
        self.do(A, "animal.feed", a.id, "hearth_feast")

    def test_products_wait_in_the_pen_up_to_three(self):
        pid = self.pen()
        a = self.animal()
        self.do(A, "animal.move", a.id, pid)
        self.no(A, "animal.collect", a.id)
        self.w.advance(24 * 60)
        self.assertEqual(self.do(A, "animal.collect", a.id), 3)
        self.assertEqual(self.w.count(A, "caravan_hide_tuft"), 3)
        self.no(A, "animal.collect", a.id)

    def test_pen_objects_wear_out_only_when_used(self):
        pid = self.pen(size=1)
        self.give(A, ("pen_course", 3))
        self.do(A, "pen.object", pid, "pen_course")
        self.do(A, "pen.object", pid, "pen_course")
        self.no(A, "pen.object", pid, "pen_course", text="plus de place")
        self.w.advance(400)                                    # enclos vide : aucune usure
        a = self.animal(ready=False)
        self.do(A, "animal.move", a.id, pid)
        self.w.advance(20)
        self.do(A, "animal.care", a.id)
        self.assertAlmostEqual(a.gauges["spark"], (2 * .9 - .2) * 20 + 2)
        self.w.advance(500)
        self.do(A, "pen.object", pid, "pen_course")            # les deux premiers sont usés

    def test_pen_and_stable_capacity(self):
        pid = self.pen(size=1)
        four = [self.animal() for _ in range(3)]
        self.do(A, "animal.move", four[0].id, pid)
        self.do(A, "animal.move", four[1].id, pid)
        self.no(A, "animal.move", four[2].id, pid, text="plein")
        self.animal(), self.animal()
        self.no(A, "animal.move", four[0].id, None, text="pleine")
        self.no(B, "animal.move", four[0].id, pid)

    def test_riding(self):
        a = self.animal()
        self.w.apply(self.h.rode, A, a.id, 2)
        self.assertEqual(a.gauges["rest"], 76)
        with self.assertRaises(Refused):
            self.w.apply(self.h.rode, B, a.id, 1)
        for bad in (0, -1, 13, float("nan"), "2", True):
            with self.assertRaises(Refused):
                self.w.apply(self.h.rode, A, a.id, bad)
        a.gauges["trust"] = 10.0
        with self.assertRaises(Refused):
            self.w.apply(self.h.rode, A, a.id, 1)

    def test_companion_follows_but_is_not_ridden(self):
        a = self.animal(family="sap_moth")
        self.assertIsNone(self.h.ride_stats(a))
        self.w.apply(self.h.rode, A, a.id, 1)
        with self.assertRaises(Refused):
            self.w.apply(self.h.can_ride, A, a.id)

    def test_marks_come_from_deeds(self):
        a = self.animal()
        got = [self.w.apply(self.h.lived, a.id, "storm_crossed") for _ in range(6)]
        self.assertEqual(got, [None] * 4 + ["mk_storm", None])
        self.w.apply(self.h.rode, A, a.id, 1)
        self.assertAlmostEqual(a.gauges["rest"], 100 - 12 * .9)


class EvolutionTest(Base):
    def test_two_stages_with_objects(self):
        a = self.animal()
        self.no(A, "animal.evolve", a.id, "a", text="Il manque")
        self.give(A, ("molt_shard_stone", 1), ("molt_heart_stone", 1), "molt_heart_sap", "first_skin")
        plain = self.h.ride_stats(a)["cargo_slots"]
        self.assertEqual(self.do(A, "animal.evolve", a.id, "a"), "caravan_beast_a1")
        self.no(A, "animal.evolve", a.id, "b", text="autre voie")
        self.assertEqual(self.do(A, "animal.evolve", a.id, "a"), "caravan_beast_a2")
        self.no(A, "animal.evolve", a.id, "a", text="achevé")
        self.assertGreater(self.h.ride_stats(a)["cargo_slots"], plain)
        xp = a.xp
        self.do(A, "animal.revert", a.id)
        self.assertEqual((a.form, a.xp), (None, xp))

    def test_level_and_trust_are_needed(self):
        a = self.animal()
        self.give(A, ("molt_shard_stone", 2))
        a.xp = 4 * 15 ** 2 - 1
        self.no(A, "animal.evolve", a.id, "a", text="niveau 15")
        a.xp += 1
        a.gauges["trust"] = 79.0
        self.no(A, "animal.evolve", a.id, "a", text="confiance")
        a.gauges["trust"], a.growth = 80.0, 0.0
        self.no(A, "animal.evolve", a.id, "a", text="jeune")

    def test_evolved_parents_ease_the_way(self):
        _, f, m = self.couple()
        for a in (f, m):
            a.form = "caravan_beast_a2"
        self.w.advance(self.do(A, "animal.breed", f.id, m.id) - self.w.now)
        young = self.h.animals[self.do(A, "animal.birth", f.id)[0]]
        self.assertEqual((young.form, young.ancestral), (None, "a"))
        young.growth, young.xp, young.gauges["trust"] = 500.0, 400, 90.0
        self.give(A, "molt_shard_stone", "molt_shard_sap")
        self.no(A, "animal.evolve", young.id, "b", text="niveau 15")
        self.do(A, "animal.evolve", young.id, "a")

    def test_gear_swaps_without_loss(self):
        a = self.animal()
        self.give(A, "saddle_woven", "saddle_wind", "amber_mash")
        before = self.h.ride_stats(a)["speed_mult"]
        self.do(A, "animal.equip", a.id, "saddle_woven")
        self.do(A, "animal.equip", a.id, "saddle_wind")
        self.assertEqual((self.w.count(A, "saddle_woven"), self.w.count(A, "saddle_wind")), (1, 0))
        self.assertGreater(self.h.ride_stats(a)["speed_mult"], before)
        self.no(A, "animal.equip", a.id, "amber_mash")
        self.no(A, "animal.release", a.id, text="équipement")
        self.do(A, "animal.unequip", a.id, "saddle")
        self.assertEqual(self.w.count(A, "saddle_wind"), 1)

    def test_travel_bonus_is_capped(self):
        a = self.animal(gene=10)
        a.form = "caravan_beast_a2"
        a.gear = {"bags": "bags_archive"}
        self.assertEqual(self.h.ride_stats(a)["cargo_slots"], int(12 * 1.35))
        self.assertNotIn("power", self.h.ride_stats(a))


class BreedingTest(Base):
    def born(self, f, m, *extra):
        self.w.advance(self.do(A, "animal.breed", f.id, m.id, *extra) - self.w.now)
        return [self.h.animals[i] for i in self.do(A, "animal.birth", f.id)]

    def test_pure_parents_give_a_blend(self):
        _, f, m = self.couple((1, 1), (2, 2))
        y = self.born(f, m)[0]
        self.assertEqual(sorted(y.coat), ["caravan_beast_s1", "caravan_beast_s2"])
        self.assertEqual(self.h.robe(y)["name"], "Sable et Brique")
        self.assertEqual((y.generation, y.parents, y.owner, self.h.level(y), self.h.adult(y)), (2, (f.id, m.id), A, 1, False))
        self.assertTrue(all(4 <= x <= 6 for pair in y.genes.values() for x in pair))

    def test_mendel_and_awakening_rates(self):
        """Sur 4000 conceptions, les proportions suivent les règles annoncées."""
        _, f, m = self.couple((1, 2), (1, 2))
        kids = [self.w.apply(self.h._conceive, f, m, 0, False) for _ in range(4000)]
        pure = sum(k["coat"][0] == k["coat"][1] for k in kids) / 4000
        self.assertAlmostEqual(pure, .5, delta=.03)
        self.assertFalse(any("caravan_beast_s5" in k["coat"] for k in kids))
        f.coat, m.coat = ("caravan_beast_s1",) * 2, ("caravan_beast_s3",) * 2
        for pollen, rate in ((False, .1), (True, .2)):
            kids = [self.w.apply(self.h._conceive, f, m, 0, pollen) for _ in range(4000)]
            self.assertAlmostEqual(sum("caravan_beast_s5" in k["coat"] for k in kids) / 4000, rate, delta=.02)

    def test_conditions(self):
        pid, f, m = self.couple()
        self.no(A, "animal.breed", m.id, f.id, text="femelle")
        self.no(A, "animal.breed", f.id, f.id)
        self.no(B, "animal.breed", f.id, m.id)
        for key in ("satiety", "rest", "trust", "spark"):
            f.gauges[key] = 5.0
            self.no(A, "animal.breed", f.id, m.id, text="insuffisant")
            f.gauges[key] = 100.0
        f.xp = 0
        self.no(A, "animal.breed", f.id, m.id, text="niveau 5")
        f.xp = 1000
        self.do(A, "animal.move", m.id, None)
        self.no(A, "animal.breed", f.id, m.id, text="enclos")
        self.do(A, "animal.move", m.id, pid)
        self.do(A, "animal.breed", f.id, m.id)
        self.no(A, "animal.breed", f.id, m.id, text="attend déjà")
        self.no(A, "animal.birth", f.id, text="heure")
        self.no(A, "market.sell_animal", f.id, 100, text="naissance")
        self.no(A, "animal.release", f.id)

    def test_litters_are_limited(self):
        _, f, m = self.couple()
        for _ in range(5):
            for y in self.born(f, m):
                self.do(A, "animal.release", y.id)
            for a in (f, m):
                a.gauges = {k: 100.0 for k in a.gauges}
            self.w.advance(48)
            for a in (f, m):
                self.h.w.apply(self.h.settle_pen, f.pen)
                a.gauges = {k: 100.0 for k in a.gauges}
        self.no(A, "animal.breed", f.id, m.id, text="portées")

    def test_close_kin_are_refused_even_after_release(self):
        _, f, m = self.couple()
        y = self.born(f, m)[0]
        self.assertAlmostEqual(self.h.kinship(y.id, f.id), .25)
        self.assertAlmostEqual(self.h.kinship(f.id, f.id), .5)
        self.assertEqual(self.h.kinship(f.id, m.id), 0)
        z = self.w.apply(lambda: self.h._new("caravan_beast", A, f.coat, f.genes, (f.id, m.id)))
        self.assertAlmostEqual(self.h.kinship(y.id, z.id), .25)
        half = self.w.apply(lambda: self.h._new("caravan_beast", A, f.coat, f.genes, (f.id, None)))
        self.assertAlmostEqual(self.h.kinship(y.id, half.id), .125)
        f.pregnancy = None
        self.do(A, "animal.release", f.id)
        self.assertAlmostEqual(self.h.kinship(y.id, z.id), .25)
        y.sex, y.growth, y.xp, y.gauges = "F", 999.0, 9999, {k: 100.0 for k in y.gauges}
        m.gauges = {k: 100.0 for k in m.gauges}
        self.w.advance(48)
        self.no(A, "animal.breed", y.id, m.id, text="trop proches")

    def test_birth_waits_for_room(self):
        pid, f, m = self.couple()
        others = [self.animal() for _ in range(5)]
        for a in others[:5]:
            self.do(A, "animal.move", a.id, pid)
        end = self.do(A, "animal.breed", f.id, m.id)
        self.w.advance(end - self.w.now)
        self.no(A, "animal.birth", f.id, text="place")
        for a in others:
            self.do(A, "animal.release", a.id)
        self.assertTrue(self.do(A, "animal.birth", f.id))

    def test_replayed_request_gives_the_same_young(self):
        """Redemander la même portée ne permet pas de retirer au sort."""
        _, f, m = self.couple()
        first = self.g.do("0:litter", A, "animal.breed", f.id, m.id)
        young = f.pregnancy
        self.assertEqual(self.g.do("0:litter", A, "animal.breed", f.id, m.id), first)
        self.assertIs(f.pregnancy, young)

    def test_stud_contract(self):
        _, f, _ = self.couple()
        male = self.animal(B, sex="M")
        self.no(A, "animal.breed", f.id, male.id, False, 50, text="proposé")
        self.do(B, "animal.stud", male.id, 50)
        self.no(A, "animal.breed", f.id, male.id, False, 1, text="prix")
        self.no(A, "animal.breed", f.id, male.id)
        gold = self.w.gold[B]
        self.do(A, "animal.breed", f.id, male.id, False, 50)
        self.assertEqual(self.w.gold[B], gold + 50)
        self.assertEqual((male.litters, male.owner), (1, B))
        self.assertEqual(f.pregnancy[1][0]["parents"], (f.id, male.id))


class EstateTest(Base):
    def test_buying_rules(self):
        nook = self.do(A, "estate.buy", "plot_orea_refuge_house_01")
        home = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.assertEqual(self.w.gold[A], 20000 - 135)
        self.no(A, "estate.buy", "plot_orea_quay_house_02", text="déjà")
        self.no(A, "estate.sell", nook)
        self.no(B, "estate.sell", home)
        self.no(A, "estate.buy", "plot_orea_heights_guild_hq_01", text="guilde")
        self.w.gold[B], self.w.burned = 0, self.w.burned + 20000
        self.no(B, "estate.buy", "plot_orea_quay_house_01", text="Or insuffisant")
        self.do(B, "estate.buy", "plot_orea_refuge_house_01")            # une base pour chacun, sans or

    def test_furnish_moves_items_exactly(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.give(A, ("table_coral", 2), "sun_rug")
        self.do(A, "estate.furnish", e, "main", [["table_coral", 0, 0, 30], ["sun_rug", 0, 0, 0]])
        self.assertEqual((self.w.count(A, "table_coral"), self.w.count(A, "sun_rug")), (1, 0))
        self.do(A, "estate.furnish", e, "main", [["table_coral", 1, 1, 0], ["table_coral", -2, 1, 0]])
        self.assertEqual((self.w.count(A, "table_coral"), self.w.count(A, "sun_rug")), (0, 1))
        self.no(A, "estate.furnish", e, "main", [["table_coral", x, 1, 0] for x in (-3, 0, 3)], text="Il manque")
        self.do(A, "estate.sell", e)
        self.assertEqual(self.w.count(A, "table_coral"), 2)
        self.assertEqual(self.w.gold[A], 20000 - 135 + 67)

    def test_furnish_keeps_the_work_of_someone_else(self):
        """Le brouillon part d'un aménagement ; si une autre personne l'a changé, rien n'est remplacé et rien ne bouge."""
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.give(A, ("table_coral", 2), "sun_rug")
        self.do(A, "estate.furnish", e, "main", [["sun_rug", 0, 0, 0]], [])
        seen, bag = [["sun_rug", 0, 0, 0]], self.w.count(A, "table_coral")
        self.do(A, "estate.furnish", e, "main", [["sun_rug", .5, 0, 0]], seen)
        self.no(A, "estate.furnish", e, "main", [["sun_rug", 0, 0, 0], ["table_coral", 1, 1, 0]], seen, text="La salle a changé")
        self.no(A, "estate.furnish", e, "main", [], ["sun_rug"], text="La salle a changé")
        self.no(A, "estate.furnish", e, "main", [], [["sun_rug", {}]], text="mal formée")
        self.assertEqual((self.w.count(A, "table_coral"), [*map(tuple, self.g.estates.owned[e].rooms["main"]["layout"])]), (bag, [("sun_rug", .5, 0, 0)]))
        self.do(A, "estate.furnish", e, "main", [["table_coral", 1, 1, 0]], [["sun_rug", .5, 0, 0]])
        self.do(A, "estate.furnish", e, "main", [])                                     # sans « seen », comme avant

    def test_layout_refusals(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.give(A, ("table_coral", 30), ("sun_rug", 5))
        for layout, text in (([["table_coral", 4.4, 0, 0]], "mur"), ([["table_coral", 0, 0, 0], ["table_coral", .5, .2, 45]], "touche"),
                             ([["table_coral", 0, -3.3, 0]], "porte"), ([["amber_mash", 0, 0, 0]], "meuble"), ([["table_coral", float("nan"), 0, 0]], "illisible"),
                             ([["table_coral", True, 0, 0]], "mal formée"), ([["table_coral", 0, 0]], "illisible"), ([[["x"], 0, 0, 0]], "mal formée"), ([["table_coral", 10 ** 400, 0, 0]], "mal formée"), ([["table_coral", 5000, 0, 0]], "illisible"), ([["table_coral", 0, 0, 0]] * 13, "Trop")):
            self.no(A, "estate.furnish", e, "main", layout, text=text)
        self.no(A, "estate.furnish", e, "loft", [], text="construite")
        self.do(A, "estate.furnish", e, "main", [["sun_rug", 0, -3.1, 0]])     # un tapis peut couvrir l'entrée

    def test_what_the_walls_hold(self):
        """On ne pose rien dans la cheminée, le poêle ni l'escalier, pas même un tapis ; ils ne comptent pas dans la limite."""
        e = self.do(A, "estate.buy", "plot_orea_quay_house_02")
        self.give(A, ("table_coral", 30), ("sun_rug", 5))
        room = next(r for r in RULES.offers["sage"]["rooms"] if r["id"] == "main")
        for name, x, z, w, d in room["fixed"]:
            for item in ("table_coral", "sun_rug"):
                self.no(A, "estate.furnish", e, "main", [[item, max(-3.9, min(3.9, x)), max(-3.2, min(3.2, z)), 0]], text="touche " + name)
        name, x, z, w, d = room["fixed"][1]
        self.do(A, "estate.furnish", e, "main", [["table_coral", round(x + w / 2 + .52, 3), z, 0]])      # au ras du poêle
        self.no(A, "estate.furnish", e, "main", [["table_coral", round(x + w / 2 + .51, 3), z, 0]], text="touche le poêle")
        self.assertEqual(room["furniture_max"], 12)

    def test_a_bad_fixed_volume_is_seen(self):
        for row, text in ((["cheminée", 0, 0, 1, 1], "illisible"), (["la cheminée", 0, 0, 0, 1], "illisible"), (["la cheminée", 4.5, 0, 1, 1], "sort de la pièce"), (["la cheminée", 0, -3.3, 1, 1], "bouche la porte"),
                          (["le comptoir", 0, -2, 9.6, .5], "on n’y entre pas")):
            raw = copy.deepcopy(RULES.raw)
            next(r for h in raw["estate"]["houses"] if h["id"] == "sage" for r in h["rooms"] if r["id"] == "main")["fixed"] = [row]
            said = check.problems(Rules(raw))
            self.assertTrue(any(text in line for line in said), (row, said))

    def test_no_more_fixed_volumes_than_the_screen_takes(self):
        raw = copy.deepcopy(RULES.raw)
        room = next(r for h in raw["estate"]["houses"] if h["id"] == "sage" for r in h["rooms"] if r["id"] == "main")
        room["fixed"] = [["la cheminée", -4, 3, .1, .1]] * 16
        self.assertFalse([p for p in check.problems(Rules(raw)) if "volumes fixes" in p])
        room["fixed"] *= 2
        self.assertTrue([p for p in check.problems(Rules(raw)) if "trop de volumes fixes" in p])

    def test_growing_a_house_never_drops_a_wall_on_the_furniture(self):
        raw = copy.deepcopy(RULES.raw)
        rows = [o for kind in raw["estate"].values() if isinstance(kind, list) for o in kind if isinstance(o, dict) and o.get("rooms")]
        after = next(o for o in rows if o.get("upgrade_from"))
        before = next(o for o in rows if o["id"] == after["upgrade_from"])
        room = after["rooms"][0]
        room["fixed"] = [["la cheminée", -room["width_m"] / 2 + 1, room["depth_m"] / 2 - 1, .5, .5]]
        said = [p for p in check.problems(Rules(raw)) if "agrandir poserait" in p]
        self.assertEqual(len(said), 1, said)
        next(r for r in before["rooms"] if r["id"] == room["id"])["fixed"] = room["fixed"]
        self.assertFalse([p for p in check.problems(Rules(raw)) if "agrandir poserait" in p])

    def test_an_angle_rounds_the_same_everywhere(self):
        """Arrondi d'abord, tour ensuite : c'est l'ordre de l'écran."""
        from tools.estate.housing import angle
        for yaw, want in ((-88.4515, 271.549 if round(-88.4515, 3) == -88.451 else 271.548), (-.0004, 0), (360, 0), (359.9996, 0), (-90, 270), (725.25, 5.25)):
            self.assertEqual(angle(yaw), want, yaw)
            self.assertEqual(angle(angle(yaw)), angle(yaw))

    def test_rooms_styles_and_access(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_03")
        self.do(A, "estate.room", e, "garden")
        self.no(A, "estate.room", e, "garden")
        self.do(A, "estate.style", e, "garden", "floors", "mosaic")
        self.no(A, "estate.style", e, "garden", "layout", "mosaic")
        self.no(B, "estate.style", e, "garden", "floors", "slate")
        enter = lambda who: self.g.estates.can_enter(who, e)
        self.assertEqual((enter(A), enter(B)), (True, False))
        self.do(A, "estate.friend", e, B, True)
        self.do(A, "estate.access", e, "friends")
        self.assertEqual((enter(B), enter(C)), (True, False))
        self.do(A, "estate.friend", e, B, False)
        self.assertFalse(enter(B))
        self.do(A, "estate.access", e, "public")
        self.assertTrue(enter(C))
        self.assertFalse(self.g.estates.can_enter(C, "nulle part"))

    def test_pen_with_animals_is_not_sold(self):
        pid = self.pen(size=1)
        a = self.animal()
        self.do(A, "animal.move", a.id, pid)
        self.no(A, "estate.sell", pid, text="animaux")
        self.do(A, "animal.move", a.id, None)
        self.do(A, "estate.sell", pid)


class GuildTest(Base):
    def test_names(self):
        self.guild()
        for name in ("LES MAREES", "les-marées", "ab", "x" * 25, " Vent", "Vent  fort", "<b>Vent</b>", "Vent\u202e", "123"):
            self.no(B, "guild.create", name)

    def test_ranks_and_treasury(self):
        gid = self.guild(B, C, gold=1000)
        self.no(B, "guild.withdraw", 1)
        self.no(B, "guild.kick", A)
        self.no(B, "guild.promote", B, "founder")
        self.do(A, "guild.promote", B, "officer")
        self.do(B, "guild.withdraw", 200)
        self.no(B, "guild.withdraw", 201, text="Limite")
        self.do(B, "guild.withdraw", 200)
        self.w.advance(24)
        self.do(B, "guild.withdraw", 400)
        self.no(B, "guild.kick", A)
        self.do(B, "guild.kick", C)
        self.no(C, "guild.deposit_gold", 5)
        self.no(A, "guild.leave", text="Transmets")
        self.do(A, "guild.promote", B, "founder")
        self.assertEqual(self.g.guilds.guilds[gid].ranks, {A: "officer", B: "founder"})
        self.do(A, "guild.leave")
        self.no(B, "guild.disband", text="trois jours")
        self.w.advance(72)
        self.do(B, "guild.disband")
        self.assertEqual(self.w.gold["g:" + gid], 0)

    def test_invitation_expires_and_capacity(self):
        gid = self.do(A, "guild.create", "Les Marées")
        self.no(B, "guild.accept", gid)
        self.do(A, "guild.invite", B)
        self.w.advance(73)
        self.no(B, "guild.accept", gid)

    def test_bound_items_do_not_change_hands_through_the_chest(self):
        self.guild(B)
        bound = next(i for i, r in RULES.items.items() if not r["tradable"])
        self.give(A, bound)
        self.no(A, "guild.deposit_item", bound, 1, text="lié")
        self.no(A, "market.sell_item", bound, 1, 5)

    def test_headquarters_and_trophies(self):
        gid = self.guild(B)
        won = lambda enc, who, s=300: self.w.apply(self.g.guilds.record_victory, enc, "forget_watcher", who, s)
        self.assertEqual(won("r1", [A, B]), gid)
        self.assertIsNone(won("r2", [A, C]))                    # moitié exactement : pas une victoire de guilde
        with self.assertRaises(Refused):
            won("r1", [A, B])
        won("r3", [A, B, C], 200)
        self.no(A, "guild.exhibit", ["forget_watcher"], text="quartier général")
        hq = self.do(A, "estate.buy", "plot_flank_pastures_guild_hq_01")
        self.no(A, "guild.exhibit", ["thousand_faces"], text="inconnue")
        self.no(A, "guild.exhibit", ["forget_watcher"] * 2)
        self.no(B, "guild.exhibit", ["forget_watcher"], text="rang")
        self.do(A, "guild.exhibit", ["forget_watcher"])
        row = self.g.guilds.hall(gid)[0]
        self.assertEqual((row["count"], row["best_s"], row["party"]), (2, 200, (A, B)))
        self.do(A, "estate.upgrade", hq)
        self.assertEqual(self.g.guilds.hall(gid)[0]["boss"], "forget_watcher")
        self.assertEqual(self.g.guilds.capacity(self.g.guilds.guilds[gid]), 80)
        self.do(A, "estate.sell", hq)
        self.assertEqual(self.g.guilds.hall(gid), [])
        self.assertIn("forget_watcher", self.g.guilds.guilds[gid].victories)

    def test_guild_animals_cannot_be_taken_home(self):
        gid = self.guild(B)
        self.do(A, "guild.promote", B, "member")
        pid = self.do(A, "estate.buy", "plot_flank_pastures_pen_03")
        mine = self.pen(B)
        a = self.animal("g:" + gid)
        self.do(B, "animal.move", a.id, pid)
        self.do(B, "animal.care", a.id)
        for args in (("animal.move", a.id, None), ("animal.move", a.id, mine), ("animal.release", a.id), ("market.sell_animal", a.id, 1), ("animal.stud", a.id, 1)):
            self.no(B, *args)
        self.no(C, "animal.care", a.id)
        self.give(B, "saddle_woven")
        self.do(B, "animal.equip", a.id, "saddle_woven")
        self.do(B, "animal.unequip", a.id, "saddle")
        self.assertEqual(self.w.count("g:" + gid, "saddle_woven"), 1)
        self.no(A, "guild.disband")


class MarketTest(Base):
    def test_item_sale(self):
        self.give(A, ("caravan_hide_tuft", 10))
        lid = self.do(A, "market.sell_item", "caravan_hide_tuft", 10, 50)
        self.assertEqual(self.w.count(A, "caravan_hide_tuft"), 0)
        self.no(A, "market.buy", lid, 50)
        self.no(B, "market.buy", lid, 49, text="prix")
        self.no(B, "market.cancel", lid)
        self.do(B, "market.buy", lid, 50)
        self.no(C, "market.buy", lid, 50, text="terminée")
        self.no(A, "market.cancel", lid)
        self.assertEqual((self.w.count(B, "caravan_hide_tuft"), self.w.gold[A], self.w.gold[B]), (10, 20000 - 1 + 48, 20000 - 50))
        for qty, price in ((0, 5), (-3, 5), (1, 0), (1, -5), (1, 10 ** 12)):
            self.no(A, "market.sell_item", "caravan_hide_tuft", qty, price)

    def test_animal_sale_freezes_time(self):
        a = self.animal(ready=False)
        a.growth = 0.0
        lid = self.do(A, "market.sell_animal", a.id, 300)
        for command in (("animal.care", a.id), ("animal.release", a.id), ("market.sell_animal", a.id, 1)):
            self.no(A, *command, text="vente")
        self.w.advance(500)
        shown = self.h.certificate(a.id)
        self.do(B, "market.buy", lid, 300)
        self.assertEqual(self.h.certificate(a.id), shown)
        self.assertEqual(a.owner, B)
        self.do(B, "animal.care", a.id)
        self.no(A, "animal.care", a.id)
        self.assertLess(a.growth, 1)

    def test_buyer_needs_room_and_loses_nothing(self):
        a = self.animal()
        lid = self.do(A, "market.sell_animal", a.id, 300)
        for _ in range(3):
            self.animal(B)
        self.no(B, "market.buy", lid, 300, text="pleine")
        self.do(A, "market.cancel", lid)
        self.assertEqual((a.owner, a.listed), (A, None))

    def test_merchant_pays_at_most_a_quarter(self):
        self.give(A, ("caravan_hide_tuft", 9), "molt_plate")
        self.no(A, "market.buyback", "caravan_hide_tuft", 1)
        self.assertEqual(self.do(A, "market.buyback", "caravan_hide_tuft", 8), 6)

    def test_no_recipe_prints_gold_through_the_merchant(self):
        """Fabriquer puis revendre au marchand ne doit pas rapporter plus que revendre les matières."""
        quarter = RULES.economy["supply"]["npc_buyback_max_fraction"]
        price = lambda i: (RULES.items[i]["npc_reference_gold"] or 0) * quarter
        ours = {*RULES.feeds, *RULES.lures, *RULES.objects, *RULES.gear, *RULES.furniture, *(i for i in RULES.items if i.startswith("molt_")), "first_skin", "lineage_pollen"}
        for r in RULES.recipes.values():
            if r["output_item"] in ours:
                gain = price(r["output_item"]) * r["output_qty"] - r["fee_gold"] - sum(price(i["item_id"]) * i["qty"] for i in r["inputs"])
                self.assertLessEqual(gain, 10, r["id"])


class KitchenTest(Base):
    def test_one_meal_and_bounded_effect(self):
        self.give(A, "warm_broth", "storm_tea")
        ref = Reference.load()
        base = ref.character("blade", level=5)
        self.assertEqual(self.g.kitchen.prepare(A, base), base)
        self.do(A, "meal.eat", "warm_broth")
        self.assertAlmostEqual(self.g.kitchen.prepare(A, base)["hp"], base["hp"] * 1.03)
        self.do(A, "meal.eat", "storm_tea")
        self.assertEqual(self.g.kitchen.prepare(A, base)["hp"], base["hp"])
        self.w.advance(1)
        self.assertEqual(self.g.kitchen.effects(A), {})

    def test_feast_is_shared_with_near_party(self):
        self.give(A, "vigil_feast")
        self.give(B, "storm_tea")
        for who in (A, B, C):
            self.g.truces.set_party(who, "p1")
        self.g.kitchen.near = lambda a, b, m: True
        self.do(B, "meal.eat", "storm_tea")
        self.assertEqual(self.do(A, "meal.eat", "vigil_feast"), (A, C))
        self.assertIn("speed", self.g.kitchen.effects(B))            # son propre repas n'est pas remplacé

    def test_not_in_combat(self):
        self.give(A, "warm_broth")
        self.g.truces.struck(A)
        self.no(A, "meal.eat", "warm_broth", text="combat")


class TruceTest(Base):
    def setUp(self):
        super().setUp()
        self.t = self.g.truces

    def arena(self, *who, zone="suture_border"):
        for w in who:
            self.t.enter(w, zone, True)
        self.w.advance(20 / 3600)

    def test_never_outside_dangerous_zones(self):
        for zone, row in RULES.zones.items():
            self.arena(A, B, zone=zone)
            self.assertEqual(self.t.may_hurt(A, B), row["risk"] in ("opt_in_pvp", "arena"), zone)

    def test_dangerous_zone_asks_for_confirmation(self):
        for flag in (False, None, 1, "oui"):
            with self.assertRaises(Refused):
                self.t.enter(A, "suture_border", flag)
        self.assertFalse(self.t.may_hurt(A, B))

    def test_party_and_guild_need_everyone_to_agree(self):
        self.guild(B)
        for who in (A, B):
            self.t.set_party(who, "p")
        self.arena(A, B)
        steps = [(A, "party"), (B, "party"), (A, "guild"), (B, "guild")]
        for i, (who, scope) in enumerate(steps):
            self.assertFalse(self.t.may_hurt(A, B))
            self.do(who, "truce.damage", scope, True)
            self.w.advance(11 / 3600)
        self.assertTrue(self.t.may_hurt(A, B) and self.t.may_hurt(B, A))
        self.do(B, "truce.damage", "guild", False)                  # la protection revient tout de suite
        self.assertFalse(self.t.may_hurt(A, B))

    def test_opening_takes_ten_seconds_out_of_combat(self):
        self.t.struck(A)
        self.no(A, "truce.damage", "party", True, text="combat")
        self.w.advance(11 / 3600)
        for who in (A, B):
            self.t.set_party(who, "p")
        self.arena(A, B)
        self.do(A, "truce.damage", "party", True)
        self.do(B, "truce.damage", "party", True)
        self.assertFalse(self.t.may_hurt(A, B))
        self.w.advance(10 / 3600)
        self.assertTrue(self.t.may_hurt(A, B))

    def test_no_backstab_by_leaving(self):
        self.guild(B)
        self.arena(A, B)
        self.do(B, "guild.leave")
        self.assertFalse(self.t.may_hurt(A, B) or self.t.may_hurt(B, A))
        self.w.advance(61 / 3600)
        self.assertTrue(self.t.may_hurt(A, B))
        for who in (A, B, C):
            self.t.set_party(who, "p")
        self.t.set_party(A, None)
        self.t.set_party(B, "q")
        self.assertFalse(self.t.may_hurt(A, B))
        self.arena(C)
        self.assertFalse(self.t.may_hurt(A, C))

    def test_arrival_protection_ends_when_you_strike(self):
        self.t.enter(A, "suture_border", True)
        self.t.enter(B, "suture_border", True)
        self.assertFalse(self.t.may_hurt(A, B))
        self.w.advance(16 / 3600)
        self.assertTrue(self.t.may_hurt(A, B))
        self.w.advance(self.t.r["entry_protection_every_s"] / 3600)
        self.t.enter(B, "orea_refuge")
        self.t.enter(B, "suture_border", True)
        self.assertFalse(self.t.may_hurt(A, B))
        self.t.struck(None, B)
        self.assertFalse(self.t.may_hurt(A, B), "recevoir un coup ne retire pas la protection")
        self.t.struck(B, A)
        self.assertTrue(self.t.may_hurt(A, B))

    def test_combat_engine_obeys(self):
        """De bout en bout : le moteur de combat ne blesse un coéquipier qu'après accord des deux."""
        ref = Reference.load()
        for agreed in (False, True):
            for who in (A, B):
                self.t.set_party(who, "p")
                self.do(who, "truce.damage", "party", agreed)
            self.arena(A, B)
            fight = Combat(ref, 1, arena=16)
            a, b = (fight.add_player(ref.character("blade", level=5), x, 0) for x in (0, 1.5))
            self.t.bind(fight, {a.uid: A, b.uid: B})
            first = next(iter(a.stats["abilities"]))
            for _ in range(60):
                fight.cast(a.uid, first, b.uid)
                fight.step()
            self.assertEqual(b.hp < b.hp_max, agreed)


if __name__ == "__main__":
    unittest.main()
