"""Âges des créatures sauvages : jeune, adulte, de longue date, d'avant les villes."""
import copy
from collections import Counter
import unittest

from tools.combat import check
from tools.combat.engine import Rng
from tools.combat.loot import LootLedger, pick_age
from tools.combat.reference import Reference, RuleError
from tools.combat.simulate import fight

REF = Reference.load()


class AgeTest(unittest.TestCase):
    def test_the_adult_is_unchanged(self):
        for creature_id, row in REF.creature_combat.items():
            s = REF.creature(creature_id)
            self.assertEqual((s["age"], s["size"], s["name"], s["radius"], s["speed"], s["poise_max"]), ("adult", 1, REF.creatures[creature_id]["name"], row["radius_m"], row["speed_mps"], row["poise_max"]))
            self.assertEqual(s["abilities"], {a["id"]: a for a in row["attacks"]})

    def test_size_moves_the_body_and_the_mark_on_the_ground(self):
        for creature_id, row in REF.creature_combat.items():
            if row["boss"]:
                continue
            old = REF.creature(creature_id, age="doyen")
            self.assertAlmostEqual(old["radius"], row["radius_m"] * 1.8)
            for a in row["attacks"]:
                mine = old["abilities"][a["id"]]
                self.assertAlmostEqual(mine["range_m"], a["range_m"] * (1.8 if a["range_m"] <= 6 else 1))
                self.assertAlmostEqual(mine["cast_s"], a["cast_s"] * 1.25)
                for key in ("width_m", "radius_m"):
                    if key in a["shape"]:
                        self.assertAlmostEqual(mine["shape"][key], a["shape"][key] * 1.8)
        self.assertEqual(REF.creature("ash_guard")["abilities"]["ca_guard_slash"]["range_m"], 2.4)     # la donnée d'origine n'a pas bougé

    def test_age_and_rare_look_combine(self):
        base, pearl = REF.creature("keel_crab"), REF.creature("keel_crab", "pearl", age="doyen")
        look = next(v for v in REF.creature_combat["keel_crab"]["variants"] if v["id"] == "pearl")
        grow = REF.curve(3) / REF.curve(1)
        self.assertAlmostEqual(pearl["hp"], base["hp"] * look["hp_mult"] * 14 * grow)
        self.assertEqual((pearl["level"], pearl["name"]), (3, look["name"] + " d’avant les villes"))
        self.assertEqual((REF.creature("keel_crab", age="young")["level"], REF.creature("keel_crab", age="young")["name"]), (1, "Jeune Crabe de quille"))

    def test_a_boss_has_no_age(self):
        for age in ("young", "elder", "doyen", "?", None):
            with self.assertRaises(RuleError):
                REF.creature("oath_clerk", age=age)
        with self.assertRaises(RuleError):
            REF.creature("keel_crab", age="?")
        rng = Rng(3)
        self.assertEqual({pick_age(REF, rng, "oath_clerk") for _ in range(400)}, {"adult"})

    def test_draw_follows_the_weights_and_spares_beginners(self):
        rng = Rng(9)
        seen = Counter(pick_age(REF, rng, "ash_maw") for _ in range(20000))
        for age, share in (("young", .22), ("adult", .62), ("elder", .15), ("doyen", .01)):
            self.assertAlmostEqual(seen[age] / 20000, share, delta=.012)
        self.assertNotIn("doyen", {pick_age(REF, rng, "suture_mite") for _ in range(4000)})            # hostile, niveau 2
        self.assertIn("doyen", {pick_age(REF, rng, "suture_mite", 3) for _ in range(4000)})
        self.assertIn("doyen", {pick_age(REF, rng, "keel_crab") for _ in range(4000)})                 # niveau 1, mais il n'attaque pas le premier
        self.assertIn("doyen", {pick_age(REF, rng, "sylvarque") for _ in range(4000)})                 # paisible : l'âge n'est que son apparence

    def test_a_night_changes_the_weights_and_nothing_else(self):
        rng = Rng(9)
        seen = Counter(pick_age(REF, rng, "ash_maw", None, {"elder": 78}) for _ in range(20000))        # 22, 62, 78, 1
        self.assertAlmostEqual(seen["elder"] / 20000, 78 / 163, delta=.012)
        self.assertAlmostEqual(seen["young"] / 20000, 22 / 163, delta=.012)
        only = {"young": 0, "adult": 0, "elder": 0}
        self.assertEqual({pick_age(REF, rng, "ash_maw", None, only) for _ in range(400)}, {"doyen"})
        self.assertEqual({pick_age(REF, rng, "suture_mite", None, only) for _ in range(400)}, {"adult"})       # aucun âge possible : adulte, et jamais un doyen chez les débutants
        self.assertEqual({pick_age(REF, rng, "oath_clerk", 60, only) for _ in range(50)}, {"adult"})
        a, b = Rng(4), Rng(4)                                                                     # un tirage, pas plus
        pick_age(REF, a, "ash_maw", None, only), pick_age(REF, b, "ash_maw")
        self.assertEqual(a.next(), b.next())

    def test_dungeons_stay_measured(self):
        """Aucune rencontre de donjon ne demande un âge."""
        for d in REF.dungeons:
            for row in REF.versions(d).values():
                self.assertTrue(all(set(s) == {"creature_id", "count"} for e in row["encounters"] for s in e["spawn"]))

    def test_loot_follows_and_never_passes_one_draw_a_line(self):
        def many(age):
            ledger, gold, items = LootLedger(REF, Rng(5)), 0, 0
            for i in range(3000):
                g, found = ledger.claim(i, "c:a", "ash_maw", "blade", age["loot_mult"], age["gold_mult"])
                self.assertLessEqual(len(found), len(REF.loot_by_creature["ash_maw"]["rolls"]))
                gold, items = gold + g, items + len(found)
            return gold, items
        out = {k: many(a) for k, a in REF.ages.items()}
        self.assertTrue(out["young"][0] < out["adult"][0] < out["elder"][0] < out["doyen"][0])
        self.assertTrue(out["young"][1] < out["adult"][1] < out["elder"][1] < out["doyen"][1])
        self.assertAlmostEqual(out["doyen"][0] / out["adult"][0], 10, delta=.5)

    def test_a_doyen_is_for_two(self):
        alone = [fight([(c, 8, "rare", .75)], [("ash_maw/doyen", 1)], s, human=1.0)["win"] for s, c in enumerate(("blade", "axe", "staff", "necromancer", "bow") * 2)]
        both = [fight([("blade", 6, "uncommon", .75), ("staff", 6, "uncommon", .75)], [("ash_maw/doyen", 1)], s, human=1.0)["win"] for s in range(8)]
        self.assertGreaterEqual(sum(both), 7)
        self.assertLess(sum(alone), 10)

    def test_check_sees_broken_ages(self):
        def broken(i, **change):
            raw = copy.deepcopy(REF.raw)
            raw["creature_combat"]["ages"]["records"][i].update(change)
            return check.check(Reference(raw, REF.combat))
        self.assertFalse(broken(1))
        for i, change in ((1, {"hp_mult": 1.1}), (0, {"size": 1.2}), (2, {"loot_mult": 5}), (3, {"power_mult": 9}), (0, {"name": "Jeune"}), (3, {"cast_mult": .5}), (0, {"weight": 0})):
            self.assertTrue(broken(i, **change), change)


if __name__ == "__main__":
    unittest.main()
