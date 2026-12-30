"""Chasse, usure, marchand, grands travaux et simulation d'une année."""
import unittest

from tools.estate.economy import Year, gini
from tools.estate.world import Refused
from tests.estate.test_rarity import A, B, C, RULES, Rare


class HuntTest(Rare):
    def test_a_creature_pays_once_per_person(self):
        go = lambda who: self.w.apply(self.g.hunt.slain, who, "blade", "tide_warden", "i1")
        gold, items = go(A)
        self.assertGreaterEqual(gold, 8)
        self.assertEqual(go(A), (0, ()))
        self.assertGreaterEqual(go(B)[0], 8)

    def test_a_machine_does_not_get_rich(self):
        h, start = self.g.hunt, self.w.gold[A]
        for i in range(2000):
            self.w.apply(h.slain, A, "blade", "tide_warden", "m%d" % i, 0)       # combats instantanés : l'usure a son propre essai
        gained = self.w.gold[A] - start
        self.assertEqual(gained, h.purse(A))
        kept = self.w.count(A, "bell_bronze")
        for i in range(400):
            self.w.apply(h.slain, B, "blade", "tide_warden", "n%d" % i, 0)
        self.assertLess(kept, self.w.count(B, "bell_bronze") * 3, "les matières se raréfient aussi")
        self.w.advance(24)
        before = self.w.gold[A]
        self.w.apply(h.slain, A, "blade", "tide_warden", "demain")
        self.assertGreaterEqual(self.w.gold[A] - before, 8)

    def test_wear_and_repair(self):
        self.no(A, "gear.repair", text="Rien")
        self.w.apply(self.g.hunt.wear, A, .001)
        self.assertEqual(self.do(A, "gear.repair"), 1)
        self.w.apply(self.g.hunt.wear, A, 9.0, 4)
        self.assertEqual(self.g.hunt.bill(A), 180)
        self.g.truces.enter(A, "silent_city")
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="réparer")
        self.do(A, "gear.repair")
        self.do(A, "dungeon.enter", "dg_absent_house", False)

    def test_merchant_sells_the_ordinary_only(self):
        self.assertEqual(self.do(A, "market.shop", "heal_draught", 3), 33, "spécialité d’Oréa")
        self.g.truces.enter(A, "cindre")
        self.assertEqual(self.do(A, "market.shop", "heal_draught", 3), 36)
        for item in ("molt_heart_fire", "echo_shard", "thirteenth_tide_pearl", "skin_struck", "phoenix_saber", "nope"):
            self.no(A, "market.shop", item, 1, text="n’en a pas")
        for bad in (0, -5, 1000, True):
            self.no(A, "market.shop", "heal_draught", bad)

    def test_buying_then_selling_back_always_loses(self):
        for item in RULES.items.values():
            if item["npc_reference_gold"] and item["rarity"] == "common":
                self.assertLess(item["npc_reference_gold"] * RULES.economy["supply"]["npc_buyback_max_fraction"], item["npc_reference_gold"] * RULES.economy["shop"]["price_mult"])


class WorksTest(Rare):
    def test_city_changes_without_selling_anything(self):
        work = self.w.apply(self.g.works.open, 5)
        goal = self.g.works.goal[work]
        rule = RULES.economy["works"]
        self.assertEqual(goal, int(rule["goal_per_active_gold"] * rule["projects"][0]["goal_mult"] * rule["active_min"]))
        share = int(goal * rule["small_max_share"])
        self.no(A, "works.give", work, goal, text="Laisse")
        self.assertEqual(self.do(A, "works.give", work, share), share)
        self.no(A, "works.give", work, 1, text="Laisse")
        self.do(B, "works.give", work, 24)                 # sous le seuil du mur
        self.assertEqual(self.g.works.wall(work), [A], "un nom, jamais un montant")
        for i in range(4):
            who = "c:w%d" % i
            self.w.grant(who, 1000)
            last = self.do(who, "works.give", work, share)
        self.assertEqual(last, share - 24, "on ne prend que ce qui manque")
        self.assertTrue(self.g.works.finished(work))
        self.no(C, "works.give", work, 10, text="terminé")
        with self.assertRaises(Refused):
            self.w.apply(self.g.works.open, 5)

    def test_a_big_server_asks_for_more_hands(self):
        work, rule = self.w.apply(self.g.works.open, 100), RULES.economy["works"]
        self.assertEqual(self.g.works.share(work), int(self.g.works.goal[work] * rule["max_share"]))
        self.assertLess(rule["max_share"], rule["small_max_share"])

    def test_wrong_month_or_amount(self):
        work = self.w.apply(self.g.works.open, 100)
        for bad in (0, -10, True):
            self.no(A, "works.give", work, bad)
        self.no(A, "works.give", "work_boats", 10, text="pas ouvert")
        self.w.now = 31 * 24.0
        self.no(A, "works.give", work, 10, text="pas ouvert")
        self.w.now = 366 * 24.0
        self.assertIsNone(self.g.works.current())

    def test_twelve_projects_for_twelve_months(self):
        rows = RULES.economy["works"]["projects"]
        self.assertEqual([p["month"] for p in rows], list(range(1, 13)))
        self.assertTrue(all(p["zone_id"] in RULES.zones for p in rows))


class YearTest(unittest.TestCase):
    def test_an_empty_or_lonely_server_holds(self):
        self.assertEqual(Year(0).run(35)["audit"], [])
        self.assertEqual(Year(1).run(35)["audit"], [])

    def test_a_small_server_stays_healthy(self):
        out = Year(40, seed=3).run(60)
        self.assertEqual(out["audit"], [])
        self.assertEqual(out["minted"] - out["burned"], sum(out["gold_created"].values()) - sum(out["gold_removed"].values()))
        self.assertGreater(out["sink_ratio"], .6)
        self.assertLessEqual(out["pearls_found"], out["pearls_planned"])
        self.assertLess(out["time_to_first_house"], 40)
        self.assertEqual(out, Year(40, seed=3).run(60), "même graine, même année")

    def test_gini(self):
        self.assertEqual(gini([5, 5, 5, 5]), 0)
        self.assertAlmostEqual(gini([0, 0, 0, 10]), .75)


if __name__ == "__main__":
    unittest.main()
