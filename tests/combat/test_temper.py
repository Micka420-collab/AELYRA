"""La trempe : ce qu'elle donne, ce qu'elle refuse, et ce qu'elle ne doit jamais dépasser."""
import copy
import unittest

from tools.combat import temper
from tools.combat.bots import build, make
from tools.combat.check import check
from tools.combat.reference import Reference, RuleError

REF = Reference.load()
EQ = REF.raw["equipment"]
RULES = EQ["temper"]


class TemperTest(unittest.TestCase):
    def test_reads_the_mark_and_nothing_else(self):
        self.assertEqual(temper.split("phoenix_saber_t2"), ("phoenix_saber", 2))
        for plain in ("phoenix_saber", "iron_suture_t0", "iron_suture_t", "_t1", "t1", "", "iron_suture_t10", "iron_suture_T1", "iron_suture_t1 ", None, 3, ["a_t1"]):
            self.assertEqual(temper.split(plain), (plain, 0))
        self.assertEqual(temper.split("iron_suture_t1_t1"), ("iron_suture_t1", 1))
        for base in REF.equipment:
            for tier in range(6):
                self.assertEqual(temper.split(temper.name(base, tier)), (base, tier))

    def test_every_tier_is_a_little_stronger_and_the_last_one_ends(self):
        for item_id, row in REF.equipment.items():
            item, cls = REF.items[item_id], row["class_id"] or "axe"
            wear = lambda tier: {"weapon": REF.classes[cls]["starter_weapon"], row["slot"]: temper.name(item_id, tier)}
            last = 0.0
            for tier in range(temper.most(RULES, item) + 1):
                s = REF.character(cls, None, item["min_level"], wear(tier))
                value = s["power"] if row["slot"] == "weapon" else s["hp"]
                self.assertGreater(value, last)
                last = value
            with self.assertRaisesRegex(RuleError, "Emplacement invalide"):
                REF.character(cls, None, item["min_level"], wear(temper.most(RULES, item) + 1))

    def test_a_tempered_piece_keeps_every_other_rule(self):
        with self.assertRaisesRegex(RuleError, "autre classe"):
            REF.character("blade", None, 9, {"weapon": "strata_axe_t1"})
        with self.assertRaisesRegex(RuleError, "Niveau insuffisant"):
            REF.character("blade", None, 5, {"weapon": "thirteenth_stitch_t5"})
        with self.assertRaisesRegex(RuleError, "Emplacement invalide"):
            REF.character("blade", None, 9, {"chest": "seam_cleaver_t1"})
        for wrong in ("iron_suture_t1_t1", "keel_plate_t1", "rien_t1", "_t1"):
            with self.assertRaisesRegex(RuleError, "Emplacement invalide"):
                REF.character("blade", None, 9, {"weapon": wrong})

    def test_a_legendary_keeps_its_effect(self):
        ability = REF.equipment["thirteenth_stitch"]["legendary_effect"]["ability_id"]
        plain, full = (REF.character("blade", None, 14, {"weapon": i}) for i in ("thirteenth_stitch", "thirteenth_stitch_t5"))
        self.assertEqual(plain["abilities"][ability], full["abilities"][ability])

    def test_a_full_set_stays_within_reach_of_a_bare_one(self):
        """Tout trempé à fond : moins de 8 % de puissance et de vie en plus. C'est la limite sur laquelle les donjons ont été réglés."""
        for cls in REF.classes:
            for level, rarity in ((3, "uncommon"), (8, "rare"), (12, "legendary"), (16, "epic"), (20, "legendary")):
                bare, full = make(REF, cls, level, rarity), make(REF, cls, level, rarity + "+5")
                for key in ("power", "hp"):
                    self.assertGreater(full[key], bare[key])
                    self.assertLess(full[key], bare[key] * 1.08, (cls, level, rarity, key))

    def test_records_are_the_same_item_with_a_price(self):
        rows = temper.records(EQ, REF.items)
        self.assertEqual(len(rows), sum(temper.most(RULES, REF.items[i]) for i in REF.equipment))
        self.assertFalse(set(rows) & set(REF.items))
        two = rows["phoenix_saber_t2"]
        self.assertEqual((two["name"], two["base"], two["tier"], two["rarity"]), (REF.items["phoenix_saber"]["name"] + ", 2 trempes", "phoenix_saber", 2, "uncommon"))
        self.assertEqual(rows["phoenix_saber_t1"]["name"], REF.items["phoenix_saber"]["name"] + ", 1 trempe")
        level = REF.equipment["phoenix_saber"]["item_level"]
        self.assertEqual(two["tempered_gold"], level * sum(RULES["gold_per_level"][:2]))
        self.assertEqual(two["npc_reference_gold"], REF.items["phoenix_saber"]["npc_reference_gold"] + two["tempered_gold"])
        for row in rows.values():
            base = REF.items[row["base"]]
            self.assertEqual(row["npc_reference_gold"] is None, base["npc_reference_gold"] is None)
            self.assertEqual({k: v for k, v in row.items() if k in base and k not in ("id", "name", "npc_reference_gold")}, {k: v for k, v in base.items() if k not in ("id", "name", "npc_reference_gold")})

    def test_bots_wear_what_the_rarity_allows(self):
        self.assertEqual(build(REF, "blade", 9, "epic+5")["gear"]["offhand"], "molt_shield_t3")
        self.assertEqual(build(REF, "blade", 9, "epic")["gear"], build(REF, "blade", 9, "epic+0")["gear"])

    def test_check_catches_faults(self):
        def broken(change):
            ref = Reference(copy.deepcopy(REF.raw), copy.deepcopy(REF.combat))
            change(ref)
            return check(ref)
        rules = lambda r: r.raw["equipment"]["temper"]
        self.assertEqual(broken(lambda r: None), [])
        for change in (lambda r: rules(r).update(per_tier=.03), lambda r: rules(r).update(per_tier=0), lambda r: rules(r)["max_tier"].update(common=5),
                       lambda r: rules(r)["max_tier"].pop("rare"), lambda r: rules(r)["max_tier"].update(mythic=1), lambda r: rules(r)["gold_per_level"].reverse(),
                       lambda r: rules(r)["gold_per_level"].pop(), lambda r: r.items.update(odd_t1={**r.items["keel_plate"], "id": "odd_t1"}),
                       # Une rareté qui rattrape la suivante : trempée à fond, la petite dépasserait la grande.
                       lambda r: r.equipment["phoenix_saber"].update(item_level=4) or r.equipment["seam_cleaver"].update(item_level=4)):
            self.assertTrue(broken(change))
