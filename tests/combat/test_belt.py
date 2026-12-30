"""Fioles et remèdes de la ceinture : chaque effet, chaque refus, et rien de bu pour rien."""
import copy
import unittest

from tests.combat.test_combat import REF, kinds, run, stage
from tools.combat.check import check
from tools.combat.engine import Combat

RULE = REF.combat["potion"]
ROWS = {r["id"]: r for r in RULE["belt"]}


def belted(flask=None, remedy=None, mates=0, **k):
    f, p, c = stage(**k)
    p.flask, p.remedy, p.remedies = flask or RULE["item_id"], remedy, RULE["remedies_per_encounter"] if remedy else 0
    p.potions = 1
    return (f, p, c, *(f.add_player(p.stats, 0, 1 + i) for i in range(mates)))


class FlaskTest(unittest.TestCase):
    def test_the_ordinary_flask_has_not_changed(self):
        f, p, _ = belted()
        p.hp = 1
        self.assertEqual(f.potion(p.uid), (True, "ok"))
        self.assertAlmostEqual(p.hp, 1 + .3 * p.hp_max)
        self.assertEqual((ROWS["heal_draught"]["effects"][0]["ratio"], RULE["cooldown_s"]), (RULE["heal_ratio"], 45))

    def test_only_what_is_on_the_belt_can_be_drunk(self):
        f, p, _ = belted("sap_balm", "thaw_drops")
        p.hp = 1
        for other in ("heal_draught", "titan_tear", "suture_powder", "rien", ""):
            self.assertEqual(f.potion(p.uid, other), (False, "pas à la ceinture"))
        for bad in (("sap_balm", "2"), (3, None), (["sap_balm"], None), ("sap_balm", True)):
            self.assertEqual(f.potion(p.uid, *bad), (False, "refusé"))
        self.assertEqual((p.hp, p.potions, p.remedies), (1, 1, 1))

    def test_an_unknown_flask_does_nothing(self):
        f, p, _ = belted("fiole_inventee")
        p.hp = 1
        self.assertEqual(f.potion(p.uid), (False, "pas à la ceinture"))

    def test_balm_heals_slowly_and_more(self):
        f, p, _ = belted("sap_balm")
        p.hp = 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertEqual(p.hp, 1)
        run(f, 6.5)
        self.assertAlmostEqual(p.hp, 1 + .18 * p.hp_max, delta=.031 * p.hp_max)
        run(f, 8)
        self.assertAlmostEqual(p.hp, 1 + .36 * p.hp_max, delta=1e-6 * p.hp_max)

    def test_two_mouths_heal_two_people(self):
        f, p, _, near, far = belted("twin_draught", mates=2)
        far.x = 6.5
        for u in (p, near, far):
            u.hp = 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertAlmostEqual(p.hp, 1 + .25 * p.hp_max)
        self.assertAlmostEqual(near.hp, 1 + .25 * near.hp_max)
        self.assertEqual((far.hp, near.potions), (1, 1))
        f, p, _, far = belted("twin_draught", mates=1)
        far.x, p.hp, far.hp = 6.5, 1, 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertEqual((round(p.hp - 1, 6), far.hp), (round(.15 * p.hp_max, 6), 1), "trop loin pour la seconde bouche")
        f, p, _, near = belted("twin_draught", mates=1)
        p.hp = 1                                        # l'autre n'est pas blessé : une demi-fiole
        self.assertTrue(f.potion(p.uid)[0])
        self.assertAlmostEqual(p.hp, 1 + .15 * p.hp_max)

    def test_two_mouths_can_serve_only_the_other(self):
        f, p, _, near = belted("twin_draught", mates=1)
        self.assertEqual(f.potion(p.uid), (False, "vitalité au maximum"))
        near.hp = 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertGreater(near.hp, 1)

    def test_two_mouths_never_serve_an_opponent(self):
        f, p, _, near = belted("twin_draught", mates=1)
        f.versus = lambda a, b: True
        p.hp = near.hp = 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertEqual(near.hp, 1)

    def test_the_great_tide_lands_once(self):
        def hits(flask):
            f, p, c = belted(flask, creature="ash_maw", at=1.6)
            c.hp = c.hp_max = 1e6
            if flask:
                self.assertTrue(f.potion(p.uid)[0])
            else:
                f._accept(p.uid)
            out = []
            for _ in range(2):
                f.cast(p.uid, "ab_sword_1", c.uid)
                out += [e["amount"] for e in kinds(run(f, 3), "damage")]
            return out
        plain, tide = hits(None), hits("spring_tide")
        self.assertAlmostEqual(tide[0], 2 * plain[0], delta=.05)
        self.assertAlmostEqual(tide[1], plain[1], delta=.05)

    def test_the_quick_current_passes(self):
        f, p, _ = belted("live_current")
        f.potion(p.uid)
        self.assertEqual((p.value("haste"), p.value("speed")), (.15, .15))
        run(f, 15.1)
        self.assertEqual((p.value("haste"), p.value("speed")), (0, 0))

    def test_the_shell_absorbs_then_goes(self):
        f, p, _ = belted("shell_brew")
        self.assertTrue(f.potion(p.uid)[0])                # utile même en pleine santé
        self.assertAlmostEqual(p.shield, .25 * p.hp_max)
        self.assertAlmostEqual(p.shield_until, 15)
        p.shield, p.potions, p.potion_ready = 1e5, 1, 0
        f.potion(p.uid)
        self.assertEqual(p.shield, 1e5)                      # un bouclier plus épais reste

    def test_the_tear_heals_and_cleans(self):
        f, p, c = belted("titan_tear")
        self.assertFalse(f.potion(p.uid)[0])
        f._status(c, p, "rot", 5, 30)
        self.assertTrue(f.potion(p.uid)[0])                # un mal suffit pour qu'elle serve
        self.assertFalse(p.has("rot"))
        p.hp, p.potions, p.potion_ready = 1, 1, 0
        self.assertTrue(f.potion(p.uid)[0])
        self.assertAlmostEqual(p.hp, 1 + .6 * p.hp_max)

    def test_the_dose_raises_someone(self):
        f, p, c, near = belted("sela_dose", mates=1)
        for who in (None, near.uid, c.uid, p.uid, 99):
            self.assertEqual(f.potion(p.uid, None, who), (False, "cible invalide"))
        f._die(near, c)
        near.x, near.y = 0, 3.1
        self.assertEqual(f.potion(p.uid, None, near.uid), (False, "hors de portée"))
        self.assertEqual(p.potions, 1)
        near.y = 2.9
        self.assertTrue(f.potion(p.uid, None, near.uid)[0])
        self.assertTrue(near.alive)
        self.assertAlmostEqual(near.hp, .4 * near.hp_max)
        self.assertEqual(p.potions, 0)

    def test_someone_raised_starts_clean(self):
        """Ni mal, ni geste, ni élan d'avant la chute ; l'équipe voit qui a bu et qui se relève."""
        f, p, c, near = belted("sela_dose", mates=1)
        f._die(near, c)
        f._status(c, p, "rot", 5, 30)
        near.statuses, near.action, near.dash, near.busy_until = dict(p.statuses), {"id": "x"}, {"dx": 1}, 99
        f.events.clear()
        self.assertTrue(f.potion(p.uid, None, near.uid)[0])
        self.assertFalse(near.has("rot"))
        self.assertEqual((near.action, near.dash, near.busy_until), (None, None, f.now))
        self.assertEqual([(e["kind"], e["uid"], e.get("item"), e.get("by")) for e in f.events], [("drink", p.uid, "sela_dose", None), ("revive", near.uid, None, p.uid)])

    def test_the_dose_never_raises_an_opponent(self):
        f, p, _, foe = belted("sela_dose", mates=1)
        f.versus, foe.alive, foe.hp = lambda a, b: True, False, 0
        f.friends = lambda a, b: False
        self.assertEqual(f.potion(p.uid, None, foe.uid), (False, "cible invalide"))
        self.assertEqual((p.potions, foe.alive), (1, False))

    def test_the_shell_thins_in_a_long_duel(self):
        f, p, _ = belted("shell_brew")
        p.duel_last, p.duel_since = f.now, f.now - 1000
        self.assertTrue(f.potion(p.uid)[0])
        self.assertAlmostEqual(p.shield, .25 * p.hp_max * REF.combat["versus"]["recovery"]["min"])

    def test_the_dose_never_calls_back_who_left(self):
        f, p, _, near = belted("sela_dose", mates=1)
        f.withdraw(near.uid)
        self.assertEqual(f.potion(p.uid, None, near.uid), (False, "cible invalide"))


class RemedyTest(unittest.TestCase):
    def test_each_remedy_cures_its_own_ills(self):
        cured = {"ash_antidote": {"rot", "burn"}, "suture_powder": {"bleed", "fracture"}, "thaw_drops": {"slow", "root"}, "mute_water": {"weaken", "vulnerable"}}
        self.assertEqual({i for i, r in ROWS.items() if r["slot"] == "remedy"}, set(cured))
        for item_id, ills in cured.items():
            f, p, c = belted(None, item_id)
            self.assertEqual(f.potion(p.uid, item_id), (False, "rien à soigner"))
            self.assertEqual(p.remedies, 1)
            everything = set().union(*cured.values())
            for k in everything:
                f._status(c, p, k, .1, 30)
            self.assertTrue(f.potion(p.uid, item_id)[0])
            self.assertEqual(set(p.statuses), everything - ills)
            self.assertEqual((p.remedies, p.potions), (0, 1))

    def test_flask_and_remedy_wait_apart(self):
        f, p, c = belted("shell_brew", "thaw_drops")
        f._status(c, p, "slow", .3, 30)
        self.assertTrue(f.potion(p.uid)[0])
        self.assertTrue(f.potion(p.uid, "thaw_drops")[0])
        f._status(c, p, "slow", .3, 30)
        p.remedies = p.potions = 1
        self.assertEqual((f.potion(p.uid)[1], f.potion(p.uid, "thaw_drops")[1]), ("recharge", "recharge"))
        run(f, 45.1)
        f._status(c, p, "slow", .3, 30)
        self.assertTrue(f.potion(p.uid, "thaw_drops")[0])

    def test_nothing_cures_a_stun(self):
        f, p, c = belted("titan_tear", "thaw_drops")
        f._status(c, p, "stun", 1, 5)
        self.assertEqual((f.potion(p.uid)[0], f.potion(p.uid, "thaw_drops")[0]), (False, False))

    def test_no_remedy_without_choosing_one(self):
        f = Combat(REF, 1)
        p = f.add_player(REF.character("blade", None, 5), 0, 0)
        self.assertEqual((p.flask, p.remedy, p.remedies), ("heal_draught", None, 0))


class BeltDataTest(unittest.TestCase):
    def test_check_sees_broken_belts(self):
        def broken(change):
            ref = copy.copy(REF)
            ref.combat = copy.deepcopy(REF.combat)
            change(ref.combat["potion"])
            return check(ref) != []
        row = lambda p, i: next(r for r in p["belt"] if r["id"] == i)
        self.assertFalse(broken(lambda p: None))
        for change in (lambda p: row(p, "sap_balm")["effects"][0].update(ratio=.9), lambda p: row(p, "shell_brew")["effects"][0].update(ratio=.9),
                       lambda p: row(p, "live_current")["effects"][0].update(value=.5), lambda p: row(p, "live_current")["effects"][0].update(status="invulnerable"),
                       lambda p: row(p, "thaw_drops")["effects"][0]["statuses"].append("stun"), lambda p: row(p, "thaw_drops").update(id="fiole"),
                       lambda p: row(p, "thaw_drops").update(slot="poche"), lambda p: p["belt"].append(row(p, "thaw_drops")), lambda p: p["wards"].update(taken=.5),
                       lambda p: p["wards"]["items"].update(ward_sap="stone"), lambda p: p["wards"]["items"].pop("ward_echo"), lambda p: p["once"].pop("sela_dose"),
                       lambda p: row(p, "titan_tear")["effects"][1].update(type="inconnu"), lambda p: p.update(item_id="sap_balm"), lambda p: p["travel"].update(sable={"minutes": 5})):
            self.assertTrue(broken(change))


if __name__ == "__main__":
    unittest.main()
