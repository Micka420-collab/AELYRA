"""L'Écho rend ce qu'on répète ; le Premier Coup ne cède qu'aux réponses."""
import unittest

from tools.combat.bots import build
from tools.combat.engine import Combat
from tools.combat.reference import Reference

REF = Reference.load()


def scene(boss, cls="blade", **kw):
    f = Combat(REF, 3, arena=17)
    u = f.add_player(REF.character(**build(REF, cls, 20, "legendary")), 0, 0)
    b = f.add_creature(REF.creature(boss, **kw), 2, 0)
    b.power = 0.0                                   # on observe le trait, pas les attaques
    return f, u, b


def strike(f, u, b, ability):
    u.cooldowns.clear()
    u.gauge, u.busy_until, u.action, u.endurance = 5, 0.0, None, 100.0
    ok, why = f.cast(u.uid, ability, b.uid, (b.x, b.y))[:2]
    assert ok, why
    seen = []
    for _ in range(30):
        seen += f.step()
    return seen


class EchoTest(unittest.TestCase):
    def echoes(self, seen):
        return [e for e in seen if e["kind"] == "echo"]

    def test_repeating_costs_and_varying_does_not(self):
        f, u, b = scene("beacon_echo")
        self.assertFalse(self.echoes(strike(f, u, b, "ab_sword_1")))
        full = u.hp
        self.assertTrue(self.echoes(strike(f, u, b, "ab_sword_1")))
        self.assertLess(u.hp, full)
        kept = u.hp
        self.assertFalse(self.echoes(strike(f, u, b, "ab_sword_6")))
        self.assertFalse(self.echoes(strike(f, u, b, "ab_sword_1")))
        self.assertGreaterEqual(u.hp, kept)

    def test_story_mode_softens_the_echo(self):
        full, soft = REF.creature("beacon_echo"), REF.creature("beacon_echo", power_mult=.2)
        self.assertAlmostEqual(soft["trait"]["ratio"], full["trait"]["ratio"] * .2)
        self.assertEqual(REF.creature("beacon_echo")["trait"], full["trait"], "les données ne bougent pas")


class DoorTest(unittest.TestCase):
    def test_force_never_works_and_makes_it_stronger(self):
        f, u, b = scene("first_knock")
        b.power = 100.0
        hp = b.hp
        for _ in range(12):
            u.hp = u.hp_max
            strike(f, u, b, "ab_sword_1")
        self.assertEqual(b.hp, hp)
        self.assertGreater(b.power, 100.0)
        for _ in range(200):
            b.stats["trait"] and f._trait(u, b, {"id": "x"}, 0)
        self.assertLessEqual(b.anger, b.stats["trait"]["anger_max"] * b.stats["trait"]["anger_per_hit"])

    def test_answering_soothes_then_ends_it(self):
        f, u, b = scene("first_knock")
        b.power = 1.0
        needed = b.stats["trait"]["answers"]
        call = next(a["id"] for a in b.stats["abilities"].values() if a["interruptible"])
        for i in range(needed):
            self.assertTrue(b.alive, "réponse %d" % i)
            for other in list(f.units.values()):
                if other is not u and other is not b:
                    f._die(other, u)
            b.action, b.busy_until, b.staggered_until = None, 0.0, 0.0
            b.cooldowns.clear()
            f._trait(u, b, {"id": "x"}, 0)
            self.assertTrue(f._begin(b, call, u.uid, None)[0])
            before = b.hp
            f._on_hit(u, b, u.stats["abilities"]["ab_sword_5"])
            self.assertAlmostEqual(before - b.hp, b.hp_max / needed)
            self.assertEqual(b.anger, 1.0)
            self.assertAlmostEqual(b.power, 1.0)
        self.assertFalse(b.alive)

    def test_other_bosses_are_unchanged(self):
        for cid, row in REF.creature_combat.items():
            if cid not in ("beacon_echo", "first_knock", "chain_warden", "drowned_choir"):
                self.assertIsNone(REF.creature(cid)["trait"], cid)


class ChainTest(unittest.TestCase):
    def test_each_name_called_takes_a_link_off(self):
        f, u, b = scene("chain_warden")
        rule, hit = b.stats["trait"], []
        self.assertEqual(b.links, rule["links"])
        for _ in range(rule["links"] + 2):
            b.action = {"id": "ca_warden_names", "ability": b.stats["abilities"]["ca_warden_names"], "start": 0, "end": 99}
            f._on_hit(u, b, u.stats["abilities"]["ab_sword_5"])
        self.assertEqual(b.links, 0)
        self.assertEqual([e["left"] for e in f.events if e["kind"] == "link"], list(range(rule["links"] - 1, -1, -1)))
        for links in (rule["links"], 0):
            b.links, b.staggered_until, f.rng.state, before = links, 0, 5, b.hp
            f._damage(u, b, 100)
            hit.append(before - b.hp)
        self.assertAlmostEqual(hit[0] / hit[1], 1 - rule["guard"] * rule["links"])


class ChoirTest(unittest.TestCase):
    def setUp(self):
        self.f, self.u, self.b = scene("drowned_choir")
        self.rule = self.b.stats["trait"]

    def run_for(self, seconds):
        self.b.busy_until, self.b.action = 1e9, None
        out = []
        for _ in range(round(seconds * 20)):
            out += self.f.step()
        return [e["kind"] if e["kind"] != "damage" else e["via"] for e in out]

    def test_every_hit_comes_back_twice(self):
        hit = {"shape": {"type": "cone"}, "power_pct": 100, "id": "x", "ground": False}
        self.b.power = 10.0
        self.f._strike(self.b, self.u, hit, 1)
        self.assertEqual(len(self.b.echoes), 2)
        self.assertEqual(self.run_for(self.rule["delay_s"] * 2 + .1).count("canon"), 2)
        self.assertEqual(self.b.echoes, [], "une reprise n’en crée pas d’autre")

    def test_a_dodge_avoids_the_repeat(self):
        self.b.echoes = [(0, self.u.uid, 50.0)]
        self.f._status(self.u, self.u, "invulnerable", 1, 5)
        self.assertNotIn("canon", self.run_for(.2))
        self.assertEqual(self.b.echoes, [])

    def test_only_a_silent_team_stops_it(self):
        ab = self.u.stats["abilities"]["ab_sword_1"]
        self.assertNotIn("hush", self.run_for(5), "se taire avant d’avoir commencé ne compte pas")
        for _ in range(4):
            self.f._trait(self.u, self.b, ab, 1)
            self.b.echoes = [(1e9, self.u.uid, 5.0)]
            self.assertNotIn("hush", self.run_for(self.rule["silence_s"] - .2))
        seen = self.run_for(.3)
        self.assertIn("hush", seen)
        self.assertIn("stagger", seen)
        self.assertEqual(self.b.echoes, [])
        self.f._trait(self.u, self.b, ab, 1)
        self.assertNotIn("hush", self.run_for(self.rule["silence_s"] + 1), "pas deux fois de suite")
        self.f._trait(self.u, self.b, ab, 1)
        self.f.tick += round(self.rule["every_s"] * 20)
        self.assertIn("hush", self.run_for(.1))


if __name__ == "__main__":
    unittest.main()
