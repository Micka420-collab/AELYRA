"""Trempe, démontage, ouvrage soigné, comptoirs, commandes et procédés perdus : règles et tentatives de triche."""
from copy import deepcopy
from itertools import permutations
import unittest

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import Rare
from tools.combat import temper
from tools.estate import craft_check, craft_odds
from tools.estate.game import Game
from tools.estate.world import Rules

W, S, T, L = RULES.crafts["work"], RULES.crafts["stalls"], RULES.crafts["temper"], RULES.crafts["lost"]
PLACE = {"city_orea": "orea_quay", "city_ostrelle": "ostrelle", "city_vesperine": "vesperine", "city_cindre": "cindre", "city_aumelin": "aumelin"}
SWORD = "phoenix_saber"


class Crafts(Rare):
    def setUp(self):
        super().setUp()
        self.forge, self.work, self.stalls, self.orders, self.lost, self.shop = self.g.forge, self.g.careful, self.g.stalls, self.g.orders, self.g.lost, self.g.workshop
        for who in (A, B, C):
            self.at(who, "city_orea")

    def at(self, who, city):
        self.g.truces.enter(who, PLACE[city])

    def master(self, who, trade, level=5):
        """Le métier au niveau voulu, sans passer par l'établi."""
        self.shop.made[(who, trade)] = 5 * (level - 1) ** 2
        self.assertEqual(self.shop.skill(who, trade), level)

    def stuff(self, who, step):
        self.give(who, *step["asks"].items())

    def temper(self, who, item_id):
        """Une trempe dans les règles, matières offertes."""
        step = self.forge.step(who, item_id)
        self.at(who, step["city"])
        step = self.forge.step(who, item_id)
        self.stuff(who, step)
        return self.do(who, "forge.temper", item_id, step["fee"])


class TemperTest(Crafts):
    def test_a_piece_grows_from_city_to_city(self):
        self.give(A, SWORD)
        item, gold = SWORD, self.w.gold[A]
        level = self.forge.gear[SWORD]["item_level"]
        for tier in range(1, temper.most(self.forge.law, RULES.items[SWORD]) + 1):
            step = self.forge.step(A, item)
            self.assertEqual((step["tier"], step["city"]), (tier, T["tiers"][tier - 1]["city"]))
            elsewhere = next(c for c in PLACE if c != step["city"])
            self.at(A, elsewhere)
            self.stuff(A, step)
            self.no(A, "forge.temper", item, step["fee"], text="Cette trempe se fait à")
            self.at(A, step["city"])
            self.no(A, "forge.temper", item, step["fee"] - 1, text="Le prix a changé")
            self.assertEqual(step["fee"], level * RULES.equipment["temper"]["gold_per_level"][tier - 1])
            new = self.do(A, "forge.temper", item, step["fee"])
            self.assertEqual((new, self.w.count(A, new), self.w.count(A, item)), ("%s_t%d" % (SWORD, tier), 1, 0))
            self.assertTrue(all(self.w.count(A, i) == 0 for i in step["asks"]))
            gold -= step["fee"]
            self.assertEqual(self.w.gold[A], gold)
            item = new
        self.give(A, *((t["component"], 1) for t in T["tiers"]), ("loose_thread", 99))
        for t in T["tiers"]:
            self.at(A, t["city"])
            self.no(A, "forge.temper", item, 0, text="ne supporte pas")

    def test_nothing_missing_is_forgiven(self):
        self.give(A, SWORD)
        step = self.forge.step(A, SWORD)
        for short in step["asks"]:
            for i, n in step["asks"].items():
                self.w.apply(self.w.move, None, A, i, n, "grant")
            self.w.apply(self.w.move, A, None, short, 1, "test")
            self.no(A, "forge.temper", SWORD, step["fee"], text="Il manque")
            for i in step["asks"]:
                if self.w.count(A, i):
                    self.w.apply(self.w.move, A, None, i, self.w.count(A, i), "test")
        self.stuff(A, step)
        self.w.apply(self.w.pay, A, None, self.w.gold[A] - step["fee"] + 1, "test")
        self.no(A, "forge.temper", SWORD, step["fee"], text="Or insuffisant")
        self.no(B, "forge.temper", SWORD, step["fee"])          # une pièce que l'on n'a pas
        for bad in ("ore_fragment", "heal_draught", "sap_dagger", "rien", SWORD + "_t9", SWORD + "_t0", "tide_bath_t1"):
            self.no(A, "forge.temper", bad, step["fee"], text="ne se trempe pas" if bad != SWORD + "_t9" else None)

    def test_the_boss_leaves_what_the_last_tempers_ask(self):
        asks = {}
        for e in RULES.equipment["records"]:
            for tier in range(temper.most(self.forge.law, RULES.items[e["id"]])):
                step = self.forge.step(A, temper.name(e["id"], tier))
                beats = {i: n for i, n in step["asks"].items() if i.startswith("beat_")}
                want = "beat_faint" if e["item_level"] <= 12 else "beat_deep" if e["item_level"] <= 16 else "beat_great"
                self.assertEqual(beats, {want: T["tiers"][tier]["beats"]} if T["tiers"][tier]["beats"] else {}, e["id"])
                asks.setdefault(want, set()).add(e["item_level"])
        self.assertEqual({k: max(v) for k, v in asks.items()}, {"beat_faint": 12, "beat_deep": 15, "beat_great": 19})

    def test_the_last_knot_is_tied_by_two(self):
        best = next(e["id"] for e in RULES.equipment["records"] if RULES.items[e["id"]]["rarity"] == "legendary")
        item = temper.name(best, 4)
        self.give(A, item)
        self.at(A, "city_aumelin")
        alone = self.forge.step(A, item)["fee"]
        self.g.truces.set_party(A, "p1")
        self.assertEqual(self.forge.step(A, item)["fee"], alone, "un groupe d'une personne")
        self.g.truces.set_party(B, "p1")
        self.assertEqual(self.forge.step(A, item)["fee"], alone, "l'ami est ailleurs")
        self.at(B, "city_aumelin")
        self.assertEqual(self.forge.step(A, item)["fee"], -(-alone // 2))
        self.forge.account = lambda who: "p:un"          # le second personnage de la même personne
        self.assertEqual(self.forge.step(A, item)["fee"], alone)
        self.forge.account = lambda who: who
        self.stuff(A, self.forge.step(A, item))
        self.no(A, "forge.temper", item, alone, text="Le prix a changé")
        self.assertNotIn("temper:" + best, self.shop.firsts)
        self.assertEqual(self.do(A, "forge.temper", item, -(-alone // 2)), temper.name(best, 5))
        self.assertEqual(self.shop.firsts["temper:" + best][0], A)
        self.give(B, item)
        self.stuff(B, self.forge.step(B, item))
        self.do(B, "forge.temper", item, self.forge.step(B, item)["fee"])
        self.assertEqual(self.shop.firsts["temper:" + best][0], A, "un seul nom est gravé, le premier")

    def test_undoing_gives_thread_never_more_than_was_put(self):
        for rarity, n in RULES.crafts["undo"]["threads"].items():
            base = next(e["id"] for e in RULES.equipment["records"] if RULES.items[e["id"]]["rarity"] == rarity and e["id"] not in self.forge.kept)
            put = 0
            for tier in range(temper.most(self.forge.law, RULES.items[base]) + 1):
                put += T["tiers"][tier - 1]["threads"] if tier else 0
                item, before = temper.name(base, tier), self.w.count(A, "loose_thread")
                self.give(A, (item, 2))
                got = self.do(A, "forge.undo", item, 2)
                self.assertEqual(got, 2 * (n + put // 2))
                self.assertEqual(self.w.count(A, "loose_thread") - before, got)
                self.assertTrue(put == 0 or got // 2 - n < put)
                self.no(A, "forge.undo", item, 1, text="Il manque")
        for kept in sorted(self.forge.kept):
            self.give(A, kept, temper.name(kept, 1))
            self.no(A, "forge.undo", kept, 1, text="Elle t’a vu commencer")
            self.no(A, "forge.undo", temper.name(kept, 1), 1, text="Elle t’a vu commencer")
        self.give(A, ("ore_fragment", 5))
        for bad in (("ore_fragment", 1), (SWORD, 0), (SWORD, -1), (SWORD, 51), ("rien", 1)):
            self.no(A, "forge.undo", *bad)

    def test_a_tempered_piece_lives_like_any_object(self):
        item = SWORD + "_t2"
        self.give(A, item)
        lid = self.do(A, "market.sell_item", item, 1, 300)
        self.do(B, "market.buy", lid, 300)
        box = self.do(B, "coffer.open", "me", "Le mien")
        self.do(B, "coffer.put", box, item, 1)
        self.assertEqual(self.w.count(B, item), 0)
        self.do(B, "coffer.take", box, item, 1)
        self.assertEqual(self.w.count(B, item), 1)
        plain, value = RULES.items[SWORD], RULES.items[item]
        self.assertEqual(value["npc_reference_gold"], plain["npc_reference_gold"] + sum(temper.fee(self.forge.law, self.forge.gear[SWORD]["item_level"], t) for t in (1, 2)))
        rare = next(i for i, x in RULES.items.items() if x.get("tier") == 3 and not x["npc_reference_gold"])
        usual = lambda i: self.g.market.usual({"item": i, "qty": 1})
        self.assertEqual(usual(rare) - usual(temper.split(rare)[0]), RULES.items[rare]["tempered_gold"] * RULES.economy["market_hold"]["reference_mult"])


class SkillTest(Crafts):
    def test_a_beginner_learns_at_the_fifth_recipe(self):
        """Personne ne commence avec une recette d'avance."""
        self.assertEqual([self.shop.skill(C, t) for t in self.g.signs.trades], [1] * 4)
        easy = next(r for r in RULES.recipes.values() if r["min_skill"] == 1)
        for n in range(1, 6):
            self.give(C, *((i["item_id"], i["qty"]) for i in easy["inputs"]))
            self.do(C, "craft.make", easy["id"], 1)
            self.assertEqual((self.shop.made[(C, easy["profession"])], self.shop.skill(C, easy["profession"])), (n, 1 + (n == 5)))


class CarefulTest(Crafts):
    def ready(self, who=A, recipe="r_tide_bath", count=1, level=5):
        r = RULES.recipes[recipe]
        self.master(who, r["profession"], max(level, r["min_skill"]))
        self.give(who, *((i["item_id"], i["qty"] * count) for i in r["inputs"]))
        return r

    def force(self, who=A, **state):
        self.work.open[who] = {**self.work.open[who], **state}

    def test_the_worst_work_is_an_ordinary_object(self):
        r = self.ready(count=3)
        self.do(A, "work.start", "r_tide_bath", 3)
        self.assertTrue(all(self.w.count(A, i["item_id"]) == 0 for i in r["inputs"]))
        self.no(A, "work.start", "r_tide_bath", 1, text="Finis d’abord")
        done = self.do(A, "work.finish")
        self.assertEqual((done["grade"], done["qty"], done["back"], done["first"]), ("plain", 3 * r["output_qty"], {}, False))
        self.assertEqual(self.w.count(A, "tide_bath"), 6)
        self.assertEqual(self.shop.made[(A, "alchemy")], 80 + 3, "même métier qu'à l'établi ordinaire")
        self.no(A, "work.finish", text="aucun ouvrage")
        self.no(A, "work.play", "shape", text="aucun ouvrage")

    def test_every_grade_gives_what_it_says(self):
        for rank, g in enumerate(W["grades"]):
            r = self.ready(count=10)
            made = self.shop.made[(A, "alchemy")]
            self.do(A, "work.start", "r_tide_bath", 10)
            self.force(form=W["form_by_skill"][0], care=g["care"])
            done = self.do(A, "work.finish")
            self.assertEqual((done["grade"], done["qty"]), (g["id"], 20))
            self.assertEqual(done["back"], {i["item_id"]: n for i in r["inputs"] if (n := i["qty"] * 10 * g["back_pct"] // 100)})
            for i in r["inputs"]:
                self.assertEqual(self.w.count(A, i["item_id"]), i["qty"] * 10 * g["back_pct"] // 100)
                self.w.apply(self.w.move, A, None, i["item_id"], self.w.count(A, i["item_id"]), "test") if self.w.count(A, i["item_id"]) else None
            self.assertEqual(self.shop.made[(A, "alchemy")] - made, 10 + g["practice"])
            self.assertEqual(done["first"], rank == 3)
        self.assertEqual(self.work.fame, {(A, "alchemy"): 1})
        self.assertEqual(self.shop.firsts["master:r_tide_bath"][0], A)
        self.ready(count=1)                         # beaucoup de soin, mais pas de forme : l'objet est ordinaire
        self.do(A, "work.start", "r_tide_bath", 1)
        self.force(form=W["form_by_skill"][0] - 1, care=99)
        self.assertEqual(self.do(A, "work.finish")["grade"], "plain")

    def test_a_master_weapon_comes_out_tempered(self):
        recipe = next(r["id"] for r in RULES.recipes.values() if r["output_item"] == SWORD)
        self.ready(recipe=recipe, count=2)
        self.no(A, "work.start", recipe, 2, text="une par une")
        self.do(A, "work.start", recipe, 1)
        self.force(form=99, care=99)
        before = {i["item_id"]: self.w.count(A, i["item_id"]) for i in RULES.recipes[recipe]["inputs"]}
        done = self.do(A, "work.finish")
        self.assertEqual((done["item"], done["qty"], done["back"]), (SWORD + "_t1", 1, {}))
        self.assertEqual(before, {i: self.w.count(A, i) for i in before}, "rien n'est rendu en plus")

    def test_pearls_never_come_back(self):
        """La nacre est comptée pour toute l'année : une main de maître n'en fabrique pas, elle n'en rend pas non plus."""
        pearl = RULES.rarities["tide"]["item_id"]
        recipe = next(r for r in RULES.recipes.values() if any(i["item_id"] == pearl and i["qty"] >= 4 for i in r["inputs"]))
        self.ready(recipe=recipe["id"])
        asked = {i["item_id"]: i["qty"] for i in recipe["inputs"]}
        self.w.born[pearl] = 0                     # données pour l'essai : la marée, elle, compte toujours les siennes
        self.do(A, "work.start", recipe["id"], 1)
        self.force(form=99, care=99)
        back = self.do(A, "work.finish")["back"]
        self.assertNotIn(pearl, back)
        self.assertEqual(back, {i: n // 4 for i, n in asked.items() if i != pearl and n >= 4})

    def test_gestures_follow_the_mood(self):
        self.ready()
        self.do(A, "work.start", "r_tide_bath", 1)
        self.force(hold=12, mood="supple", next="bright")
        o = self.do(A, "work.play", "shape")
        self.assertEqual((o["hold"], o["form"], o["care"], o["mood"], o["last"]), (11, 4, 0, "bright", "shape"))
        o = self.do(A, "work.play", "polish")
        self.assertEqual((o["form"], o["care"]), (4, 4))
        self.force(mood="calm")
        o = self.do(A, "work.play", "polish")
        self.assertEqual(o["care"], 4 + 2 - 1, "deux fois le même geste : la matière s'en lasse")
        o = self.do(A, "work.play", "rest")
        self.assertIn(o["next"], W["restful"])
        self.assertEqual(o["last"], "", "le repos efface la lassitude")
        o = self.do(A, "work.play", "sign")
        self.assertEqual((o["form"], o["care"], o["signed"]), (7, 7, True))
        self.no(A, "work.play", "sign", text="qu’une fois")
        self.no(A, "work.play", "voler", text="Geste inconnu")
        hold = o["hold"]
        for _ in range(hold - 1):
            self.assertNotIn("done", self.do(A, "work.play", "rest"))
        self.assertTrue(self.do(A, "work.play", "rest")["done"], "quand la tenue est à bout, l'ouvrage se pose tout seul")

    def test_each_trade_has_its_own_hand(self):
        for recipe, want in (("r_noon_wax", (0, 0, 0)), ("r_hold_cord", (1, 5, 1)), ("r_tight_ember", (1, 5, 0)), ("r_tide_bath", (1, 3, 2))):
            self.ready(recipe=recipe)
            self.do(A, "work.start", recipe, 1)
            self.force(hold=9, mood="supple", next="sulky")
            o = self.do(A, "work.play", "sign")
            self.assertEqual((9 - o["hold"], o["form"], o["care"]), want, recipe)
            if recipe == "r_noon_wax":
                self.assertTrue(o["mood"] in W["restful"] and o["next"] in W["restful"], "goûter chasse la mauvaise humeur")
            self.do(A, "work.finish")

    def test_the_hands_the_city_and_the_bench_give_time(self):
        r = RULES.recipes["r_tide_bath"]
        for level, want in ((1, 8), (3, 9), (5, 10)):
            self.master(A, "alchemy", level)
            self.at(A, "city_cindre")
            self.assertEqual(self.work.hold(A, r), want)
            self.at(A, "city_orea")
            self.assertEqual(self.work.hold(A, r), want + 1, "Oréa est la ville de l'alchimie")
        self.at(A, "city_aumelin")
        self.assertEqual(self.work.hold(A, r), 10, "seul, Aumelin n'aide pas")
        self.g.truces.set_party(A, "p1")
        self.g.truces.set_party(B, "p1")
        self.at(B, "city_aumelin")
        self.assertEqual(self.work.hold(A, r), 11, "à deux, Aumelin aide tous les métiers")
        self.at(A, "city_orea")
        home = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.give(A, "craft_bench")
        self.assertEqual(self.work.hold(A, r), 11, "un établi dans le sac ne sert à rien")
        self.do(A, "estate.furnish", home, RULES.offers["house_small" if "house_small" in RULES.offers else self.g.estates.owned[home].offer]["rooms"][0]["id"], [["craft_bench", 0.0, 0.0, 0]])
        self.assertEqual(self.work.hold(A, r), 12)
        self.at(B, "city_orea")
        self.assertEqual(self.work.hold(B, r), 9, "l'établi d'un autre ne compte pas")
        self.at(A, "city_ostrelle")
        self.assertEqual(self.work.hold(A, r), 10, "l'établi est resté à la maison")

    def test_eight_works_a_day_for_a_person_not_for_a_character(self):
        self.work.account = lambda who: "p:un" if who in (A, B) else who
        for n in range(W["per_day"]):
            who = (A, B)[n % 2]
            self.ready(who)
            self.do(who, "work.start", "r_tide_bath", 1)
            self.do(who, "work.finish")
        self.ready(A)
        self.no(A, "work.start", "r_tide_bath", 1, text="Tes mains ont assez travaillé")
        self.do(A, "craft.make", "r_tide_bath", 1)
        self.ready(C)
        self.do(C, "work.start", "r_tide_bath", 1)
        self.w.advance(24)
        self.ready(A)
        self.do(A, "work.start", "r_tide_bath", 1)

    def test_refusals_leave_no_trace(self):
        self.no(A, "work.start", "r_tide_bath", 1, text="Il manque")
        self.no(A, "work.start", "rien", 1, text="Recette inconnue")
        self.ready(level=1)
        for count in (0, -1, W["batch_max"] + 1):
            self.no(A, "work.start", "r_tide_bath", count)
        self.shop.made.clear()
        self.no(A, "work.start", "r_twin_knot", 1, text="Ton métier")
        self.g.truces.enter(A, "silent_city")
        self.no(A, "work.start", "r_tide_bath", 1, text="dans une ville")
        self.at(A, "city_orea")
        self.do(A, "work.start", "r_tide_bath", 1)
        self.g.truces.enter(A, "silent_city")
        for args in (("work.play", "shape"), ("work.finish",)):
            self.no(A, *args, text="dans une ville")

    def test_a_replayed_request_draws_nothing_new(self):
        """Redemander la même chose, avec la même clé, rend la même réponse : on ne relance pas les dés."""
        self.ready()
        first = self.g.do("0:un", A, "work.start", "r_tide_bath", 1)
        state = self.w.rng.state
        self.assertEqual(self.g.do("0:un", A, "work.start", "r_tide_bath", 1), first)
        self.assertEqual(self.w.rng.state, state)
        play = self.g.do("0:deux", A, "work.play", "rest")
        self.assertEqual(self.g.do("0:deux", A, "work.play", "rest"), play)

    def test_no_trade_is_the_poor_one(self):
        """Chances exactes, en jouant au mieux. Au début le chef-d'œuvre est un miracle ; avec tout pour soi, une affaire de main."""
        first = {t: craft_odds.odds(W, t, W["form_by_skill"][0], W["hold"]) for t in W["signatures"]}
        for trade, x in first.items():
            self.assertAlmostEqual(sum(x), 1)
            self.assertTrue(.005 < x[3] < .06 and x[0] < .2, (trade, x))
        points = [sum(w * p for w, p in zip(craft_odds.WORTH, x)) for x in first.values()]
        self.assertLess(max(points) / min(points), 1.15, "les quatre métiers se valent")


class StallTest(Crafts):
    def test_each_morning_has_its_own_swaps(self):
        days = [tuple(self.g.stalls.today(c)) for _ in range(12) for c in (self.w.advance(24), *PLACE)[1:]]
        self.assertGreater(len(set(days)), 40, "les jours se suivent sans se ressembler")
        again = Game(RULES, seed=99, secret=b"cle-de-test-sans-valeur-0123456789", ref=self.g.expeditions.ref if hasattr(self.g.expeditions, "ref") else None)
        again.world.now = self.w.now
        self.assertEqual([tuple(again.stalls.today(c)) for c in PLACE], [tuple(self.stalls.today(c)) for c in PLACE], "un serveur relancé propose la même chose")
        other = Game(RULES, seed=7, secret=b"un autre serveur, un autre monde !!", ref=None)
        other.world.now = self.w.now
        self.assertNotEqual([tuple(other.stalls.today(c)) for c in PLACE], [tuple(self.stalls.today(c)) for c in PLACE])
        for c in PLACE:
            rows = self.stalls.today(c).values()
            self.assertEqual((sum("esteem" not in r for r in rows), sum("esteem" in r for r in rows)), (3, 1))

    def test_the_counters_change_at_midnight_exactly(self):
        def at(hour):
            self.w.now = hour
            return [tuple(self.stalls.today(c)) for c in PLACE]
        for day in range(960, 1080, 24):
            self.assertEqual(at(day), at(day + 23.5))
            self.assertNotEqual(at(day), at(day + 24))

    def pick(self, city="city_orea", asked=False):
        return next(r for r in self.stalls.today(city).values() if ("esteem" in r) is asked)

    def test_swaps_are_counted_and_priced(self):
        row = self.pick()
        self.no(A, "stall.swap", row["id"], 1, text="Il manque")
        self.give(A, *((i, n * 5) for i, n in row["ask"].items()))
        gold = self.w.gold[A]
        self.do(A, "stall.swap", row["id"], 3)
        self.assertEqual({i: self.w.count(A, i) for i in (*row["ask"], *row["give"])}, {**{i: 2 * n for i, n in row["ask"].items()}, **{i: 3 * n for i, n in row["give"].items()}})
        self.assertEqual(self.w.gold[A], gold, "un comptoir ne touche pas à l'or")
        self.no(A, "stall.swap", row["id"], 2, text="assez troqué")
        self.do(A, "stall.swap", row["id"], 1)
        self.no(A, "stall.swap", row["id"], 1, text="assez troqué")
        absent = next(r["id"] for r in S["cities"]["city_orea"]["offers"] if r["id"] not in self.stalls.today("city_orea"))
        self.no(A, "stall.swap", absent, 1, text="pas proposé aujourd’hui")
        self.no(A, "stall.swap", self.pick("city_cindre")["id"], 1, text="n’est pas ici")
        for bad in (("rien", 1), (row["id"], 0), (row["id"], -3)):
            self.no(A, "stall.swap", *bad)
        self.w.advance(24)
        self.assertEqual(self.stalls.left(A, "city_orea"), S["swaps_per_day"])

    def test_titans_that_cross_share_their_stalls(self):
        row = self.pick("city_cindre")
        self.give(A, *row["ask"].items())
        self.no(A, "stall.swap", row["id"], 1, text="n’est pas ici")
        self.w.apply(self.g.cities.meet, "city_orea", "city_cindre", self.w.now + 2)
        self.do(A, "stall.swap", row["id"], 1)

    def test_a_person_is_known_not_her_characters(self):
        self.stalls.account = lambda who: "p:un" if who in (A, B) else who
        row = self.pick(asked=True)
        for who in (A, B):
            self.give(who, *((i, n * 9) for i, n in row["ask"].items()))
        self.do(A, "stall.swap", row["id"], 2)
        self.no(B, "stall.swap", row["id"], 2, text="assez pour aujourd’hui")
        self.do(B, "stall.swap", row["id"], 1)
        self.no(A, "stall.swap", row["id"], 1, text="assez pour aujourd’hui")
        self.assertEqual(self.stalls.esteem, {("p:un", "city_orea"): 3 * row["esteem"]})
        self.assertEqual(self.stalls.left(A, "city_orea"), S["swaps_per_day"], "répondre à une demande n'use pas les trocs")

    def test_esteem_opens_doors_one_by_one(self):
        city, npc_city = "city_orea", T["tiers"][0]["city"]
        self.assertEqual(npc_city, city)
        for esteem, rank, left, fee in ((0, 0, 4, 100), (39, 0, 4, 100), (40, 1, 6, 100), (160, 2, 6, 90), (400, 3, 6, 90)):
            self.stalls.esteem[(A, city)] = esteem
            self.assertEqual((self.stalls.rank(A, city), self.stalls.left(A, city), self.stalls.fee_pct(A, city)), (rank, left, fee))
            self.assertEqual(self.stalls.left(A, "city_cindre"), 4, "une ville n'en parle pas à une autre")
            if rank < 3:
                self.no(A, "stall.gift", city, text="pas encore assez")
        full = temper.fee(self.forge.law, self.forge.gear[SWORD]["item_level"], 1)
        self.assertEqual(self.forge.step(A, SWORD)["fee"], -(-full * 90 // 100))
        self.assertEqual(self.do(A, "stall.gift", city), "tide_bath")
        self.no(A, "stall.gift", city, text="semaine prochaine")
        self.no(A, "stall.gift", "city_cindre", text="n’est pas ici")
        self.no(A, "stall.gift", "rien", text="n’est pas ici")
        self.w.advance(168)
        self.do(A, "stall.gift", city)
        self.assertEqual(self.w.count(A, "tide_bath"), 2)


class OrderTest(Crafts):
    ITEM = "tide_bath"

    def test_an_item_order_waits_at_the_counter(self):
        gold = self.w.gold[A]
        oid = self.do(A, "order.seek", self.ITEM, 5, 14)
        self.assertEqual((self.w.gold[A], self.w.gold["m:" + oid]), (gold - 5 * 14 - 1, 70))
        self.assertEqual(self.g.bank.fortune(A), gold - 1, "l'or d'une commande compte toujours dans sa fortune")
        self.no(B, "order.fill", oid, 2, 14, text="Il manque")
        self.give(B, (self.ITEM, 9))
        self.no(B, "order.fill", oid, 2, 13, text="Le prix a changé")
        self.no(B, "order.fill", oid, 6, 14, text="pas autant")
        self.no(A, "order.fill", oid, 1, 14, text="ta propre commande")
        self.no(A, "order.take", oid, text="Rien n’est encore arrivé")
        sold = self.w.gold[B]
        self.do(B, "order.fill", oid, 2, 14)
        self.assertEqual(self.w.gold[B] - sold, 28 - 1, "la part du port, arrondie au-dessus")
        self.assertEqual((self.w.count(A, self.ITEM), self.w.count("m:" + oid, self.ITEM)), (0, 2), "rien ne tombe tout seul dans un sac")
        self.assertEqual(self.do(A, "order.take", oid), {self.ITEM: 2})
        self.do(B, "order.fill", oid, 3, 14)
        self.no(B, "order.fill", oid, 1, 14, text="terminée")
        self.assertEqual(self.do(A, "order.take", oid), {self.ITEM: 3})
        self.assertEqual((self.orders.open, self.orders.mine, self.w.gold["m:" + oid]), ({}, {}, 0))
        self.no(A, "order.take", oid, text="terminée")

    def test_giving_up_or_waiting_too_long_returns_everything(self):
        for late in (False, True):
            gold = self.w.gold[A]
            oid = self.do(A, "order.seek", self.ITEM, 4, 10)
            self.give(B, (self.ITEM, 4))
            self.do(B, "order.fill", oid, 1, 10)
            self.no(B, "order.cancel", oid, text="pas à toi")
            self.no(B, "order.take", oid, text="pas à toi")
            if late:
                self.w.advance(24 * RULES.crafts["orders"]["days"])
                self.no(B, "order.fill", oid, 1, 10, text="terminée")
            self.do(A, "order.take" if late else "order.cancel", oid)
            self.assertEqual(self.w.gold[A], gold - 10 - 1)
            self.assertEqual(self.w.gold["m:" + oid], 0)
        self.assertEqual(self.w.count(A, self.ITEM), 2)

    def test_a_commission_uses_the_customers_materials(self):
        r = RULES.recipes["r_tide_bath"]
        self.give(A, *((i["item_id"], i["qty"] * 3) for i in r["inputs"]))
        gold, paid = self.w.gold[A], self.w.gold[B]
        most = self.orders.dearest_craft(r)
        self.no(A, "order.make", "r_tide_bath", 3, most + 1, text="plus cher que l’objet")
        self.no(A, "order.make", "r_tide_bath", 4, 5, text="Il manque")
        oid = self.do(A, "order.make", "r_tide_bath", 3, 5)
        self.assertEqual(self.w.gold[A], gold - 1 - 3 * (5 + r["fee_gold"]))
        self.master(B, "alchemy", 3)
        self.do(B, "order.fill", oid, 2, 5)
        self.assertEqual(self.w.gold[B] - paid, 10 - 1)
        self.assertEqual(self.shop.made[(B, "alchemy")], 20 + 2, "c'est qui fabrique qui apprend")
        self.assertEqual(self.do(A, "order.take", oid), {"tide_bath": 4})
        back = self.do(A, "order.cancel", oid)
        self.assertEqual(back, {i["item_id"]: i["qty"] for i in r["inputs"]})
        self.assertEqual(self.w.gold[A], gold - 1 - 2 * (5 + r["fee_gold"]))

    def test_the_makers_hands_decide(self):
        r = RULES.recipes["r_twin_knot"]
        self.give(A, *((i["item_id"], i["qty"]) for i in r["inputs"]))
        oid = self.do(A, "order.make", "r_twin_knot", 1, 40)
        self.no(B, "order.fill", oid, 1, 40, text="Ton métier")
        self.master(B, "woodwork", 5)
        self.w.levels[B] = 1
        self.no(B, "order.fill", oid, 1, 40, text="Niveau insuffisant")
        self.w.levels[B] = 20
        self.lost.known[(B, "lost_knot")] = 0.0
        self.do(B, "order.fill", oid, 1, 40)
        self.assertEqual(self.do(A, "order.take", oid), {"twin_knot": r["output_qty"] + 1}, "un procédé perdu profite à qui commande")

    def test_gold_cannot_travel_in_an_order(self):
        """Ni prix fou, ni petits ruisseaux entre deux complices, ni second personnage."""
        ref, r = RULES.items["ore_fragment"]["npc_reference_gold"], RULES.economy["market_hold"]
        self.no(A, "order.seek", "ore_fragment", 1, ref * r["reference_mult"] + 1, text="passe par le marché")
        self.no(A, "order.seek", "ore_fragment", 1, 0)
        self.no(A, "order.seek", "ore_fragment", RULES.crafts["orders"]["qty_max"] + 1, 1)
        self.w.grant(A, 90000)
        self.give(B, ("ore_fragment", 900))
        got, price = 0, ref * r["reference_mult"]
        for _ in range(4):
            oid = self.do(A, "order.seek", "ore_fragment", 200, price)
            most = max((n for n in range(1, 201) if got + n * (price - ref) <= r["pair_free_gold"]), default=0)
            self.no(B, "order.fill", oid, most + 1, price, text="beaucoup échangé")
            if most:
                self.do(B, "order.fill", oid, most, price)
                got += most * (price - ref)
        self.assertLessEqual(got, r["pair_free_gold"])
        self.orders.account = self.g.bank.account_of = lambda who: "p:un" if who in (B, C) else who
        oid = self.do(C, "order.seek", "ore_fragment", 5, price)
        self.no(B, "order.fill", oid, 1, price, text="ta propre commande")

    def test_limits(self):
        for n in range(RULES.crafts["orders"]["open_max"]):
            last = self.do(A, "order.seek", self.ITEM, 1, 5)
        self.no(A, "order.seek", self.ITEM, 1, 5, text="trop de commandes")
        self.do(A, "order.cancel", last)
        self.do(A, "order.seek", self.ITEM, 1, 5)
        bound = next(i for i, x in RULES.items.items() if not x["tradable"])
        self.no(B, "order.seek", bound, 1, 1, text="ne se vend pas")
        self.no(B, "order.seek", "rien", 1, 1, text="ne se vend pas")
        self.no(B, "order.make", "rien", 1, 1, text="Recette inconnue")
        self.g.truces.enter(B, "silent_city")
        self.no(B, "order.seek", self.ITEM, 1, 5, text="dans une ville")

    def test_another_city_needs_a_courier(self):
        oid = self.do(A, "order.seek", self.ITEM, 2, 10)
        self.give(B, (self.ITEM, 2))
        self.at(B, "city_cindre")
        way = RULES.economy["courier"]["item_gold"]
        self.no(B, "order.fill", oid, 1, 10, text="Un coursier demande")
        gold = self.w.gold[B]
        self.do(B, "order.fill", oid, 1, 10, way)
        self.assertEqual(self.w.gold[B], gold + 10 - 1 - way)
        self.at(A, "city_cindre")
        self.no(A, "order.take", oid, text="Un coursier demande")
        self.assertEqual(self.do(A, "order.take", oid, way), {self.ITEM: 1})

    def test_orders_tire_the_market_like_sales(self):
        self.give(B, (self.ITEM, 1))
        self.do(B, "order.fill", self.do(A, "order.seek", self.ITEM, 1, 10), 1, 10)
        self.assertEqual(self.g.market.sales(B), 1)
        self.assertEqual(len(self.g.market.traded[(A, B)]), 1)

    def test_an_order_can_carry_a_name(self):
        """La personne choisie a de l'avance. Ensuite la commande s'ouvre à tout le monde : elle ne reste jamais coincée."""
        oid = self.do(A, "order.seek", self.ITEM, 2, 14, B)
        for who in (B, C):
            self.give(who, (self.ITEM, 2))
        self.no(C, "order.fill", oid, 1, 14, text="attend quelqu’un d’autre")
        self.assertEqual([(r["id"], r["yours"], r["why"]) for r in self.orders.board(B)], [(oid, True, "")])
        seen = self.orders.board(C)[0]
        self.assertEqual((seen["yours"], seen["why"]), (False, "Cette commande attend quelqu’un d’autre"))
        self.assertNotIn("to", seen, "le nom choisi ne regarde que les deux personnes")
        self.do(B, "order.fill", oid, 1, 14)
        self.assertEqual([(r["to"], r["qty"], r["arrived"]) for r in self.orders.ours(A)], [(B, 1, 1)])
        self.w.advance(RULES.crafts["orders"]["first_look_h"])
        self.assertEqual([(r["yours"], r["why"]) for r in self.orders.board(B) + self.orders.board(C)], [(False, "")] * 2)
        self.do(C, "order.fill", oid, 1, 14)
        self.assertEqual((self.orders.board(B), self.orders.board(A)), ([], []))

    def test_what_waits_for_you_comes_first(self):
        for_all = self.do(A, "order.seek", self.ITEM, 1, 14)
        self.w.advance(1)
        for_b = self.do(A, "order.seek", self.ITEM, 1, 14, B)
        self.assertEqual([x["id"] for x in self.orders.board(B)], [for_b, for_all], "sa commande d'abord, même moins pressée")
        self.assertEqual([x["id"] for x in self.orders.board(C)], [for_all, for_b])

    def test_the_same_words_for_every_impossible_name(self):
        """Inconnu, soi-même, son second personnage ou quelqu'un qui bloque : une seule réponse, pour qu'un blocage ne se devine pas."""
        self.orders.account = self.g.signs.account = lambda who: "p:un" if who in (A, "c:ada2") else who
        self.w.levels["c:ada2"] = 9
        self.do(B, "voice.block", A, True)
        for to in ("c:personne", A, "c:ada2", B):
            self.no(A, "order.seek", self.ITEM, 1, 5, to, text="ne prend pas de commande")
            self.no(A, "order.make", "r_tide_bath", 1, 5, to, text="ne prend pas de commande")
        self.no(A, "order.seek", self.ITEM, 1, 5, 12)
        self.do(A, "order.seek", self.ITEM, 1, 5, C)

    def test_the_board_says_why(self):
        r = RULES.recipes["r_twin_knot"]
        self.give(A, *((i["item_id"], i["qty"]) for i in r["inputs"]))
        craft = self.do(A, "order.make", "r_twin_knot", 1, 40)
        self.w.advance(1)
        item = self.do(A, "order.seek", self.ITEM, 1, 14)
        self.assertEqual([(x["id"], x["why"]) for x in self.orders.board(B)], [(craft, "Ton métier n’est pas assez avancé"), (item, "")], "la plus pressée d'abord")
        self.master(B, "woodwork", 5)
        self.assertEqual([x["why"] for x in self.orders.board(B)], ["", ""])
        self.w.advance(24 * RULES.crafts["orders"]["days"] - 1)
        self.assertEqual([x["id"] for x in self.orders.board(B)], [item], "une commande passée ne s'affiche plus")
        self.assertEqual(len(self.orders.ours(A)), 2, "mais elle attend toujours qu'on vienne la refermer")

    def test_the_board_turns_page_by_page(self):
        """Cent personnes peuvent commander le même jour : on lit une page, et on ne vérifie que ce qu'elle montre."""
        rows, each = RULES.crafts["orders"]["board_rows"], RULES.crafts["orders"]["open_max"]
        people, asked = ["c:client%d" % i for i in range(rows // each + 2)], ("tide_bath", "ore_fragment", "iron_suture_t1", "twin_knot", "noon_wax")
        for who in people:
            self.at(who, "city_orea")
            self.w.levels[who] = 20
            self.w.grant(who, 5000)
            for item in asked:
                self.w.advance(.5)
                self.do(who, "order.seek", item, 1, 1)
        seen, real = [], self.orders._allowed
        self.orders._allowed = lambda who, row: seen.append(row) or real(who, row)
        pages = [self.orders.board(B, None, n) for n in range(3)]
        self.assertEqual([len(x) for x in pages], [rows, 2 * each, 0])
        self.assertEqual(len(seen), rows + 2 * each, "une ligne montrée, une vérification")
        ids = [x["id"] for page in pages for x in page]
        self.assertEqual(ids, sorted(self.orders.open, key=lambda oid: (self.orders.open[oid]["until"], oid)), "tout, une seule fois, le plus pressé d'abord")
        trades = {item: self.orders.trade({"item": item}) for item in asked}
        self.assertEqual(trades, {"tide_bath": "alchemy", "ore_fragment": "goods", "iron_suture_t1": "forge", "twin_knot": "woodwork", "noon_wax": "cooking"})
        for trade in {*trades.values()}:
            mine = self.orders.board(B, trade) + self.orders.board(B, trade, 1)
            self.assertEqual({x["item"] for x in mine}, {i for i in asked if trades[i] == trade})
            self.assertEqual(len(mine), len(people) * sum(t == trade for t in trades.values()))
        self.assertEqual(self.orders.board(B, "rien"), [])
        first = {x["id"] for n in range(2) for x in self.orders.board(people[0], None, n)}
        self.assertEqual({*ids} - first, {*self.orders.mine[people[0]]}, "ses propres commandes se lisent ailleurs")
        for page in (-1, 1.0, "1", True):
            with self.assertRaises(ValueError):
                self.orders.board(B, None, page)
        r = RULES.recipes["r_twin_knot"]
        self.give(A, *((i["item_id"], i["qty"]) for i in r["inputs"]))
        made = self.do(A, "order.make", "r_twin_knot", 1, 40)
        self.assertIn(made, [x["id"] for x in self.orders.board(B, "woodwork")], "une façon se range avec les pièces de ce métier")

    def test_a_named_order_finds_every_character(self):
        """La personne choisie livre avec le personnage qu'elle veut : chacun voit que la commande l'attend, et personne d'autre n'apprend rien."""
        self.orders.account = lambda who: "p:deux" if who in (B, "c:bob2") else who
        self.at("c:bob2", "city_orea")
        self.w.levels["c:bob2"] = 20
        oid = self.do(A, "order.seek", self.ITEM, 1, 14, B)
        for who, yours in ((B, True), ("c:bob2", True), (C, False)):
            row = self.orders.board(who)[0]
            self.assertEqual((row["yours"], row["why"]), (yours, "" if yours else "Cette commande attend quelqu’un d’autre"), who)
        self.give("c:bob2", (self.ITEM, 1))
        self.do("c:bob2", "order.fill", oid, 1, 14)

    def test_a_delivered_order_feeds_the_going_price(self):
        """Ce que les gens paient vraiment se lit aussi dans les commandes, et se commander à soi-même ne dit rien."""
        people = ["c:crieur%d" % i for i in range(2 * RULES.economy["course"]["min_pairs"])]
        for who in people:
            self.at(who, "city_orea")
            self.w.levels[who] = 20
            self.w.grant(who, 500, [(self.ITEM, 1)])
        self.assertIsNone(self.g.market.course(self.ITEM))
        for buyer, seller in zip(people[::2], people[1::2]):
            self.do(seller, "order.fill", self.do(buyer, "order.seek", self.ITEM, 1, 17), 1, 17)
        self.assertEqual(self.g.market.course(self.ITEM)["gold"], 17)
        self.assertEqual(len(self.g.market.prices[self.ITEM]), len(people) // 2)
        self.g.market.quote(self.ITEM, 900, ("p:un", "p:un"))
        self.assertEqual(len(self.g.market.prices[self.ITEM]), len(people) // 2)

    def test_two_people_cannot_erase_the_prices_of_others(self):
        """Une ligne par paire de personnes : livrer pièce par pièce, ou se revendre la même dans les deux sens, ne chasse personne."""
        self.test_a_delivered_order_feeds_the_going_price()
        course, pairs, many = self.g.market.course(self.ITEM), len(self.g.market.prices[self.ITEM]), RULES.economy["course"]["keep"] + 5
        self.w.grant(A, 5000)
        self.give(B, (self.ITEM, many + 5))
        oid = self.do(A, "order.seek", self.ITEM, many, 15)
        for _ in range(many):
            self.do(B, "order.fill", oid, 1, 15)
        sale = self.do(B, "market.sell_item", self.ITEM, 1, 16)
        self.do(A, "market.buy", sale, 16)
        sale = self.do(A, "market.sell_item", self.ITEM, 1, 17)
        self.do(B, "market.buy", sale, 17)
        rows = self.g.market.prices[self.ITEM]
        self.assertEqual((len(rows), rows[-1][1:]), (pairs + 1, (17, B, A)), "leur dernier prix, et un seul")
        self.assertEqual((self.g.market.course(self.ITEM)["gold"], self.g.market.course(self.ITEM)["sales"]), (course["gold"], course["sales"] + 1))
        for n in range(many):
            self.w.apply(self.g.market.quote, self.ITEM, 20, ("p:%d" % n, "p:autre%d" % n))
        self.assertEqual(len(self.g.market.prices[self.ITEM]), RULES.economy["course"]["keep"], "et la liste ne grossit pas sans fin")

    def test_a_big_order_is_watched_like_a_big_sale(self):
        """Toujours le même client pour de grosses sommes : la banque le signale, que l'on passe par une vente ou par une commande."""
        item, ref = "ore_fragment", RULES.items["ore_fragment"]["npc_reference_gold"]
        most, often = RULES.crafts["orders"]["qty_max"], RULES.economy["bank"]["watch"]["dear_sales"]
        self.assertGreater(most * ref, RULES.economy["bank"]["transfer"]["long_above_gold"])
        self.w.grant(A, 20000)
        self.give(B, (item, most * often))
        for n in range(often):
            self.assertEqual(self.g.bank.signals(), [], "deux fois, ce peut être un bon client")
            self.do(B, "order.fill", self.do(A, "order.seek", item, most, ref), most, ref)
        self.assertEqual(self.g.bank.signals(), [{"who": B, "why": ["same_buyer"]}])

    def test_a_rare_piece_follows_the_rule_of_first_sales(self):
        """Comme au marché : deux pièces rares par semaine valent ce qu'elles valent, la troisième compte en entier."""
        hold = RULES.economy["market_hold"]
        rare = [i for i, r in RULES.items.items() if r["rarity"] == "legendary" and r["tradable"] and r["category"] in ("weapon", "armor") and not r["npc_reference_gold"] and not r.get("tier")][:hold["pair_first_sales"] + 1]
        self.w.grant(A, 200000)
        for n, item in enumerate(rare):
            self.give(B, item)
            price = self.orders.dearest(item)
            oid = self.do(A, "order.seek", item, 1, price)
            over = price - price // hold["reference_mult"]
            if n < hold["pair_first_sales"] or over <= hold["pair_free_gold"]:
                self.do(B, "order.fill", oid, 1, price)
                self.assertEqual(self.g.market.traded[(A, B)][-1][2], 0 if n < hold["pair_first_sales"] else over)
            else:
                self.no(B, "order.fill", oid, 1, price, text="beaucoup échangé")


class SignTest(Crafts):
    ITEM = "tide_bath"

    def setUp(self):
        super().setUp()
        self.signs = self.g.signs
        self.master(B, "alchemy", 3)

    def deliver(self, customer, maker=B, item=ITEM, price=14):
        self.give(maker, item)
        self.do(maker, "order.fill", self.do(customer, "order.seek", item, 1, price), 1, price)

    def crowd(self, n, level=20):
        """Des clients qui ne se connaissent pas."""
        new = ["c:client%d" % i for i in range(len(self.signs.met), len(self.signs.met) + n)]
        for who in new:
            self.at(who, "city_orea")
            self.w.levels[who] = level
            self.w.grant(who, 100)
        return new

    def test_a_customer_counts_once(self):
        self.deliver(A)
        self.deliver(A)
        self.assertEqual(self.signs.people, {B: 1})
        self.signs.account = lambda who: "p:un" if who in (A, C) else who
        self.signs.met = {(maker, self.signs.account(who)): at for (maker, who), at in self.signs.met.items()}
        self.deliver(C)
        self.assertEqual(self.signs.people, {B: 1}, "un second personnage n'est pas une seconde personne")

    def test_what_proves_nothing_does_not_count(self):
        young = self.crowd(1, RULES.crafts["signs"]["customer_level"] - 1)[0]
        self.deliver(young)
        self.deliver(A, item="ore_fragment", price=1)
        self.deliver(A, maker=C)
        self.deliver(A, item="noon_wax", price=20)
        self.assertEqual(self.signs.people, {}, "débutant, matière brute, revendeur, autre métier")
        self.master(B, "cooking", 2)
        self.deliver(A, item="noon_wax", price=20)
        self.assertEqual(self.signs.people, {B: 1})

    def test_ranks_give_what_they_say(self):
        ranks, per_day = RULES.crafts["signs"]["ranks"], W["per_day"]
        way, before = RULES.economy["courier"]["item_gold"], 0
        for r in ranks:
            for who in self.crowd(r["people"] - before - 1):
                self.deliver(who)
            self.assertNotEqual(self.signs.card(B)["rank"], r["name"])
            self.assertEqual(self.signs.card(B)["next"], r["people"])
            self.deliver(self.crowd(1)[0])
            before = r["people"]
            card = self.signs.card(B)
            self.assertEqual((card["people"], card["rank"], card["trades"]["alchemy"]), (before, r["name"], 3))
        self.assertIsNone(card["next"])
        self.assertEqual(self.work.left(B), per_day + 1)
        self.assertEqual(self.work.left(C), per_day)
        oid = self.do(A, "order.seek", self.ITEM, 2, 14)
        for who in (B, C):
            self.give(who, self.ITEM)
            self.at(who, "city_cindre")
        self.no(C, "order.fill", oid, 1, 14, text="Un coursier demande %d" % way)
        gold, fee = self.w.gold[B], (14 * self.g.market.fee_bps(B) + 9999) // 10000
        self.do(B, "order.fill", oid, 1, 14)
        self.assertEqual(self.w.gold[B], gold + 14 - fee, "les coursiers ne comptent plus le chemin")
        self.g.truces.enter(B, "silent_city")
        self.give(B, self.ITEM)
        self.no(B, "order.fill", oid, 1, 14, text="dans une ville")

    def test_one_more_work_a_day_and_no_more(self):
        self.signs.people[B] = RULES.crafts["signs"]["ranks"][1]["people"]
        r = RULES.recipes["r_tide_bath"]
        self.give(B, *((i["item_id"], i["qty"] * 20) for i in r["inputs"]))
        for n in range(W["per_day"] + 1, 0, -1):
            self.assertEqual(self.work.left(B), n)
            self.do(B, "work.start", "r_tide_bath", 1)
            self.do(B, "work.finish")
        self.no(B, "work.start", "r_tide_bath", 1, text="assez travaillé")
        self.w.advance(24)
        self.assertEqual(self.work.left(B), W["per_day"] + 1)

    def test_a_sign_hangs_where_one_delivered_last(self):
        first = RULES.crafts["signs"]["ranks"][0]["people"]
        self.master(C, "alchemy", 3)
        for who in self.crowd(first):
            self.deliver(who)
        for who in self.crowd(first - 1):
            self.deliver(who, maker=C)
        self.assertEqual([x["who"] for x in self.signs.board("city_orea")], [B], "pas encore d'enseigne pour qui a servi trop peu de gens")
        for who in self.crowd(2):
            self.deliver(who, maker=C)
        self.assertEqual([x["who"] for x in self.signs.board("city_orea")], [C, B], "les plus connues d'abord")
        for who in (A, B):
            self.at(who, "city_cindre")
        self.deliver(A)
        self.assertEqual([[x["who"] for x in self.signs.board(city)] for city in ("city_orea", "city_cindre")], [[C], [B]])
        self.assertEqual(self.signs.board("rien"), [])

    def test_a_card_never_links_two_characters(self):
        """Ni le compte de ses clients ni ses premières ne trahissent un autre personnage de la même personne."""
        self.signs.account = self.work.account = lambda who: "p:un" if who in (B, C) else who
        self.deliver(A)
        self.w.apply(self.shop.engrave, "master:r_tide_bath", B)
        self.work.fame[(B, "alchemy")] = 2
        self.assertEqual((self.signs.card(B)["firsts"], self.signs.card(B)["masters"]["alchemy"]), (["master:r_tide_bath"], 2))
        self.assertEqual((self.signs.card(C)["people"], self.signs.card(C)["firsts"], self.signs.card(C)["masters"]["alchemy"]), (0, [], 0))


class LostTest(Crafts):
    PID = "lost_tide"

    def setUp(self):
        super().setUp()
        self.master(A, "alchemy", 3)
        self.among = next(p["among"] for p in L["records"] if p["id"] == self.PID)
        for who in (A, B):
            self.give(who, *((i, 99) for i in self.among))

    def test_a_player_can_find_it_by_thinking(self):
        """Quelqu'un qui raisonne trouve toujours, en quelques jours, sans jamais voir la réponse."""
        left, tries = list(permutations(self.among, L["slots"])), 0
        while True:
            guess = left[len(left) // 2]
            if self.lost.left(A) == 0:
                self.no(A, "lost.try", self.PID, list(guess), text="demain")
                self.w.advance(24)
            said = self.do(A, "lost.try", self.PID, list(guess))
            tries += 1
            if said["found"]:
                break
            score = (said["placed"], said["strayed"])
            left = [x for x in left if x != guess and (sum(a == b for a, b in zip(guess, x)), len(set(guess) & set(x)) - sum(a == b for a, b in zip(guess, x))) == score]
            self.assertTrue(left, "la réponse reste toujours possible")
        self.assertLessEqual(tries, 9)
        self.assertTrue(said["first"])
        self.assertEqual(sum(99 - self.w.count(A, i) for i in self.among), tries * L["slots"], "chaque essai coûte ses quatre matières")
        self.no(A, "lost.try", self.PID, list(guess), text="Tu connais déjà")
        self.give(A, *((i["item_id"], i["qty"] * 2) for i in RULES.recipes["r_tide_bath"]["inputs"]))
        self.do(A, "craft.make", "r_tide_bath", 2)
        self.assertEqual(self.w.count(A, "tide_bath"), 2 * (RULES.recipes["r_tide_bath"]["output_qty"] + L["extra"]))
        self.assertEqual(self.shop.extra(A, "r_noon_wax"), 0)
        self.assertEqual(self.shop.extra(B, "r_tide_bath"), 0)

    def test_the_answer_belongs_to_the_world(self):
        answers = set()
        for n in range(6):
            g = Game(RULES, seed=1, secret=b"monde numero %d, assez long pour servir" % n)
            answers.add(tuple(g.lost._answer(self.PID)))
            self.assertEqual(len(set(g.lost._answer(self.PID))), L["slots"])
        self.assertGreater(len(answers), 4)
        shown = repr((self.lost.rows, self.lost.known, self.lost.notes, RULES.crafts))
        self.assertNotIn(repr(self.lost._answer(self.PID)), shown)

    def test_bad_guesses_are_refused_for_free(self):
        good = self.among[:4]
        for bad in ([], good[:3], [*good, self.among[4]], [good[0]] * 4, [*good[:3], "echo_shard"], [*good[:3], ["ash_salt", 1]]):
            self.no(A, "lost.try", self.PID, bad, text="quatre matières différentes")
        self.no(A, "lost.try", "rien", good, text="Procédé inconnu")
        self.no(B, "lost.try", self.PID, good, text="Ton métier")
        self.at(A, "city_cindre")
        self.no(A, "lost.try", self.PID, good, text="se cherche à Oréa")

    def test_three_tries_a_day_for_a_person(self):
        self.lost.account = lambda who: "p:un" if who in (A, B) else who
        self.master(B, "alchemy", 3)
        wrong = [x for x in permutations(self.among, 4) if list(x) != self.lost._answer(self.PID)][:4]
        self.do(A, "lost.try", self.PID, list(wrong[0]))
        self.do(B, "lost.try", self.PID, list(wrong[1]))
        self.do(A, "lost.try", self.PID, list(wrong[2]))
        for who in (A, B):
            self.no(who, "lost.try", self.PID, list(wrong[3]), text="demain")
        self.assertEqual(len(self.lost.notes[("p:un", self.PID)]), 3)

    def test_a_master_teaches_it_later(self):
        fee = self.lost.rows[self.PID]["fee_gold"]
        self.no(B, "lost.learn", self.PID, fee, text="Personne ici")
        self.assertTrue(self.do(A, "lost.try", self.PID, self.lost._answer(self.PID))["first"])
        self.w.advance(24 * L["teach_after_days"] - 1)
        self.no(B, "lost.learn", self.PID, fee, text="Personne ici")
        self.w.advance(1)
        self.no(B, "lost.learn", self.PID, fee - 1, text="Le prix a changé")
        gold = self.w.gold[B]
        self.do(B, "lost.learn", self.PID, fee)
        self.assertEqual((self.w.gold[B], self.shop.extra(B, "r_tide_bath")), (gold - fee, 1))
        self.no(B, "lost.learn", self.PID, fee, text="Tu connais déjà")
        self.assertEqual(self.shop.firsts["lost:" + self.PID][0], A)

    def test_a_deep_craft_needs_deep_hands(self):
        self.at(A, "city_aumelin")
        self.master(A, "woodwork", 4)
        among = next(p["among"] for p in L["records"] if p["id"] == "lost_knot")
        self.give(A, *((i, 9) for i in among))
        self.no(A, "lost.try", "lost_knot", list(among[:4]), text="Ton métier")
        self.master(A, "woodwork", 5)
        self.do(A, "lost.try", "lost_knot", list(among[:4]))


class CheckTest(unittest.TestCase):
    """Le vérificateur voit les fautes qu'une main pressée ferait dans les données."""

    def broken(self, change):
        raw = {**RULES.raw, **{k: deepcopy(RULES.raw[k]) for k in ("crafts", "recipes", "items", "loot_tables", "equipment")}}
        change(raw)
        return craft_check.problems(Rules(raw))

    def row(self, raw, name, rid):
        return next(r for r in raw[name]["records"] if r["id"] == rid)

    def test_data_is_clean(self):
        self.assertEqual(craft_check.problems(RULES), [])

    def test_words_and_numbers_agree(self):
        """Un texte dit « deux jours » : si le réglage change, le texte doit changer aussi."""
        law, c, hand = RULES.equipment["temper"], RULES.crafts, W["signatures"]
        for text, words, true in (
                (law["text"], "Deux pour cent de plus par trempe, dix au plus", (law["per_tier"], max(law["max_tier"].values())) == (.02, 5)),
                (T["text"], "Cinq trempes, cinq villes", len(T["tiers"]) == len(RULES.estate["cities"]) == 5),
                (T["tiers"][T["together"]["tier"] - 1]["text"], "le nœud coûte la moitié", T["together"]["fee_pct"] == 50),
                (hand["forge"]["text"], "Cinq de forme", hand["forge"]["form"] == 5),
                (hand["woodwork"]["text"], "de l’humeur à la fois, plus un de forme", hand["woodwork"]["mood"] and (hand["woodwork"]["form"], hand["woodwork"]["care"]) == (1, 0)),
                (hand["alchemy"]["text"], "Trois de forme, deux de soin", (hand["alchemy"]["form"], hand["alchemy"]["care"]) == (3, 2)),
                (hand["cooking"]["text"], "deviennent bonnes, sans perdre de temps", hand["cooking"]["fresh"] and hand["cooking"]["hold"] == 0),
                (S["text"], "Trois trocs par jour et une demande", (S["offers_per_day"], S["requests_per_day"]) == (3, 1)),
                (S["ranks"][0]["text"], "Deux trocs de plus par jour", S["ranks"][0]["swaps"] == 2),
                (S["ranks"][1]["text"], "un dixième de moins", S["ranks"][1]["fee_pct"] == 90),
                (c["orders"]["text"], "deux jours d’avance", c["orders"]["first_look_h"] == 48),
                (c["signs"]["ranks"][1]["text"], "un ouvrage soigné de plus par jour", c["signs"]["ranks"][1]["works"] == 1),
                (L["text"], "Quatre gestes, dans l’ordre, avec quatre matières sur huit", L["slots"] == 4 and {len(p["among"]) for p in L["records"]} == {8}),
                ("chaque fournée donne une pièce de plus", "une pièce de plus", L["extra"] == 1)):      # dit par la page jouable et par le guide
            with self.subTest(words):
                self.assertIn(words, text)
                self.assertTrue(true)

    def test_it_sees_each_mistake(self):
        def swap(raw, qty):
            raw["crafts"]["stalls"]["cities"]["city_orea"]["offers"][1]["give"]["keel_plate"] = qty
        mistakes = {
            "se revend au port plus cher": lambda raw: self.row(raw, "recipes", "r_tide_bath").update(output_qty=9),
            "le comptoir donnerait trop": lambda raw: swap(raw, 12),
            "un palier par ville": lambda raw: raw["crafts"]["temper"]["tiers"][1].update(city="city_orea"),
            "son maître n’habite pas": lambda raw: raw["crafts"]["temper"]["tiers"][1].update(npc="celeste"),
            "par plus d’une": lambda raw: self.row(raw, "recipes", "r_twin_knot").update(output_qty=1),
            "un battement vient toujours": lambda raw: next(t for t in raw["loot_tables"]["records"] if t["creature_id"] == "red_helm")["rolls"][0].update(chance=.5),
            "ne s’achète pas au port": lambda raw: self.row(raw, "items", "beat_deep").update(npc_reference_gold=10),
            "ne vient que d’une pièce défaite": lambda raw: self.row(raw, "recipes", "r_noon_wax").update(output_item="loose_thread"),
            "plus d’un quart": lambda raw: raw["crafts"]["work"]["grades"][3].update(back_pct=40),
            "une humeur ne fait jamais reculer": lambda raw: raw["crafts"]["work"]["moods"][3].update(form=0),
            "elle ne se rend pas": lambda raw: raw["crafts"]["work"].update(never_back=[]),
            "trop d’estime": lambda raw: raw["crafts"]["stalls"]["cities"]["city_orea"]["requests"][0].update(esteem=40),
            "s’achèterait au marchand": lambda raw: raw["crafts"]["stalls"]["cities"]["city_orea"]["requests"][0].update(ask={"heal_draught": 9}),
            "qui tient ce comptoir": lambda raw: raw["crafts"]["stalls"]["cities"]["city_orea"].update(npc="basile"),
            "gardent au moins la moitié du temps": lambda raw: raw["crafts"]["orders"].update(first_look_h=120),
            "un tableau qui se lit": lambda raw: raw["crafts"]["orders"].update(board_rows=5000),
            "jamais pour deux complices": lambda raw: raw["crafts"]["signs"]["ranks"][0].update(people=2),
            "des journées qui restent courtes": lambda raw: raw["crafts"]["signs"]["ranks"][1].update(works=5),
            "créé à l’instant ne prouve rien": lambda raw: raw["crafts"]["signs"].update(customer_level=1),
            "ni comme client ni comme artisan": lambda raw: raw["crafts"]["signs"].update(min_skill=1),
            "ne doit pas coûter moins que le chercher": lambda raw: raw["crafts"]["lost"]["records"][0].update(fee_gold=5),
            "des matières différentes": lambda raw: raw["crafts"]["lost"]["records"][0]["among"].__setitem__(0, "echo_shard"),
        }
        for text, change in mistakes.items():
            with self.subTest(text):
                self.assertTrue(any(text in x for x in self.broken(change)), self.broken(change))


if __name__ == "__main__":
    unittest.main()
