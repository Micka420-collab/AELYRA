"""Où part un coup, où finit un élan : lignes, bonds, sols, échos."""
import copy
import math
import unittest

from tests.combat.test_combat import REF, armed, kinds, run, stage, striker
from tools.combat.check import check
from tools.combat.engine import gap

LEAP, LINE, BURST, CALL = "ab_axe_4", "ab_bow_8", "ab_bell_7", "ab_bell_3"


def aside(f, unit, x, y, seconds):
    """Marche hors du moteur, comme un hôte qui tient lui-même la position."""
    n = round(seconds * 20)
    for _ in range(n):
        unit.x, unit.y = unit.x + x / n, unit.y + y / n
        f.step()


class LineTest(unittest.TestCase):
    def shoot(self, side=(0.0, 0.0), target=True, at=10.0, point=None):
        f, p, c = stage("bow", level=12, at=at)
        p.gauge = 5
        self.assertEqual(f.cast(p.uid, LINE, c.uid if target else None, point), (True, "ok"))
        aside(f, p, *side, .9)
        run(f, .2)
        return f, p, c

    def test_a_side_step_keeps_the_aim(self):
        for side in ((0, 1.87), (0, -4), (3, 3), (-2, 5)):
            _, _, c = self.shoot(side)
            self.assertLess(c.hp, c.hp_max, side)

    def test_it_aims_at_the_place_chosen_and_not_at_who_left_it(self):
        f, p, c = stage("bow", level=12, at=10)
        p.gauge = 5
        f.cast(p.uid, LINE, c.uid)
        c.y = 6.0
        run(f, 1.2)
        self.assertEqual(c.hp, c.hp_max)

    def test_arrived_on_the_place_the_first_direction_holds(self):
        for end in (10.0, 9.8, 10.3):
            f, p, c = stage("bow", level=12, at=14)
            p.gauge = 5
            f.cast(p.uid, LINE, None, (10, 0))
            aside(f, p, end, .2, .9)
            run(f, .2)
            self.assertLess(c.hp, c.hp_max, end)

    def test_a_target_wins_over_a_stray_place(self):
        _, _, c = self.shoot(point=(0.0, -10.0))
        self.assertLess(c.hp, c.hp_max)

    def test_a_creature_line_is_a_mark_on_the_ground(self):
        f, p, c = stage(at=5)
        armed(f, c, striker("line", 1.0, range_m=12, shape={"type": "line", "width_m": 1}))
        run(f, .2)
        self.assertTrue(c.action)
        drawn = c.action["dir"]
        c.y = 3.0                               # poussée de côté : la marque, elle, ne tourne pas
        p.x, p.y = 0.0, -2.0
        seen = []
        resolve = f._reach
        f._reach = lambda unit, action: seen.append(action["dir"]) or resolve(unit, action)
        run(f, 1.1)
        self.assertEqual(seen[0], drawn)


class RushTest(unittest.TestCase):
    def test_a_rush_covers_its_whole_way(self):
        rule = REF.combat["dodge"]
        for cls, ask, far in (("blade", lambda f, p: f.dodge(p.uid, 0, 1), rule["distance_m"]), ("blade", lambda f, p: f.cast(p.uid, "ab_sword_4", None, (0, 9)), 5)):
            f, p, _ = stage(cls, at=30)
            run(f, .1)
            self.assertEqual(ask(f, p), (True, "ok"))
            run(f, .6)
            self.assertAlmostEqual(math.hypot(p.x, p.y), far, 6)

    def test_a_knock_back_covers_its_whole_way(self):
        f, p, c = stage(at=2)
        armed(f, c, striker("push", .5, effects=[{"type": "knockback", "distance_m": 3}]))
        run(f, 1.5)
        self.assertAlmostEqual(p.x, -3, 6)


class LeapTest(unittest.TestCase):
    def leap(self, at=5.0, creature="ash_maw", **k):
        f, p, c = stage("axe", at=at, creature=creature, **k)
        self.assertEqual(f.cast(p.uid, LEAP, c.uid), (True, "ok"))
        return f, p, c

    def test_it_lands_against_the_target_and_never_inside(self):
        for creature in ("ash_maw", "plate_breaker", "keel_crab"):
            f, p, c = self.leap(creature=creature)
            run(f, .5)
            self.assertAlmostEqual(gap(p, c), p.radius + c.radius + .3, 6, creature)
            self.assertLess(c.hp, c.hp_max)

    def test_it_lands_on_the_place_chosen(self):
        f, p, c = stage("axe", at=5)
        f.cast(p.uid, LEAP, None, (3, 4))
        run(f, .5)
        self.assertEqual((round(p.x, 6), round(p.y, 6)), (3, 4))

    def test_the_blow_falls_with_the_leap(self):
        f, p, c = self.leap()
        before = p.endurance
        start = f.events[:]
        self.assertEqual([e["targets"] for e in kinds(start, "ability")], [[]])
        for _ in range(5):
            self.assertEqual(kinds(f.step(), "damage"), [])
            self.assertEqual((c.hp, c.poise, c.has("slow"), p.gauge), (c.hp_max, 0, False, 0))
        out = f.step()
        self.assertEqual([(e["ability"], e["targets"]) for e in kinds(out, "land")], [(LEAP, [c.uid])])
        self.assertTrue(kinds(out, "damage") and c.has("slow") and c.poise > 0 and p.gauge == 1)
        self.assertEqual((p.endurance, p.landing, p.dash), (before, None, None))

    def test_a_leap_of_no_length_still_falls_in_time(self):
        when = []
        for at in (1.0, 5.0):
            f, p, c = self.leap(at=at)
            while c.hp == c.hp_max and f.now < 2:
                f.step()
            when.append(f.now)
        self.assertEqual(when[0], when[1])
        self.assertLess(when[0], .31)

    def test_nothing_else_starts_before_it_lands(self):
        f, p, c = self.leap()
        while p.landing:
            self.assertEqual(f.cast(p.uid, "ab_axe_1", c.uid), (False, "occupé"))
            self.assertEqual(f.dodge(p.uid, 1, 0), (False, "entravé"))
            f.step()
        self.assertLess(c.hp, c.hp_max)

    def test_who_falls_in_the_air_does_not_strike(self):
        ways = {"mort": lambda f, p, c: f._die(p, c), "étourdi": lambda f, p, c: f._status(c, p, "stun", 1, 1), "projeté": lambda f, p, c: f._on_hit(c, p, striker("p", effects=[{"type": "knockback", "distance_m": 2}])),
                "sorti": lambda f, p, c: f.withdraw(p.uid)}
        for name, way in ways.items():
            f, p, c = self.leap()
            cost, ready = p.endurance, p.cooldowns[LEAP]
            run(f, .1)
            way(f, p, c)
            out = run(f, 1.0)
            self.assertEqual((c.hp, kinds(out, "land"), p.landing), (c.hp_max, [], None), name)
            self.assertLess(cost, REF.combat["endurance"]["max"])
            self.assertGreater(ready, f.now)

    def test_raised_again_it_does_not_fall_twice(self):
        f, p, c = self.leap()
        run(f, .1)
        f._die(p, c)
        f._raise(p, p, .5)
        self.assertEqual(kinds(run(f, 1.0), "land"), [])

    def test_it_strikes_where_it_really_ends(self):
        # Le bord de l'arène arrête le bond ; la cible, hors de portée de là, n'est pas touchée.
        for edge, hurt in ((1.0, False), (8.0, True)):
            f, p, c = stage("axe", at=6)
            f.cast(p.uid, LEAP, c.uid)
            f.arena = edge
            hp = c.hp
            for _ in range(8):
                c.x, c.y = 6.0, 0.0
                f.step()
            self.assertEqual(c.hp < hp, hurt, edge)

    def test_who_left_the_place_is_spared(self):
        f, p, c = self.leap()
        c.x, c.y = 5.0, 9.0
        run(f, .6)
        self.assertEqual(c.hp, c.hp_max)

    def test_it_falls_before_the_creatures_act(self):
        # Le coup abat la bête au pas même où son geste devait finir.
        for late, hurt in ((0, False), (-.05, True)):
            f, p, c = stage("axe", at=5)
            c.hp = 1.0
            f.cast(p.uid, LEAP, c.uid)
            armed(f, c, striker("hit", .3 + late, range_m=30, recover_s=5))
            c.stats["aggro"] = 50
            f._begin(c, "hit", p.uid, None)
            run(f, .5)
            self.assertEqual((p.hp < p.hp_max, c.alive), (hurt, False))

    def test_the_boost_is_spent_by_the_blow(self):
        f, p, c = self.leap()
        f._status(p, p, "empower", .5, 5)
        run(f, .2)
        self.assertTrue(p.has("empower"))
        run(f, .3)
        self.assertFalse(p.has("empower"))

    def test_without_the_key_nothing_changes(self):
        f, p, c = stage("axe", at=5)
        ab = p.stats["abilities"][LEAP] = copy.deepcopy(p.stats["abilities"][LEAP])
        for e in ab["effects"]:
            e.pop("lands", None)
        f.cast(p.uid, LEAP, c.uid)
        self.assertLess(c.hp, c.hp_max)
        self.assertIsNone(p.landing)

    def test_the_key_is_refused_elsewhere(self):
        for change in (lambda e: e.update(type="dash", distance_m=3), lambda e: e.update(lands="oui"), lambda e: e.update(lands=False)):
            ref = copy.deepcopy(REF)
            change(next(e for e in ref.abilities[LEAP]["effects"] if e["type"] == "leap"))
            self.assertTrue(check(ref))
        for shape in ({"type": "line", "width_m": 2}, {"type": "target"}):
            ref = copy.deepcopy(REF)
            ref.abilities[LEAP]["shape"] = shape
            self.assertTrue(check(ref))


class RequiresTest(unittest.TestCase):
    def test_an_unknown_condition_is_refused(self):
        for ab, value in (("ab_sword_2", "garde"), ("ab_bell_7", None), ("ab_bell_7", "recent_guard"), ("ab_bell_1", "echo"), ("ab_bell_1", "")):
            ref = copy.deepcopy(REF)
            ref.abilities[ab]["requires"] = value
            self.assertTrue(check(ref), (ab, value))


class GroundTest(unittest.TestCase):
    def test_in_the_air_no_ground_bites(self):
        zone = {"type": "zone", "radius_m": 20, "duration_s": 3, "tick_s": .5, "damage_pct": 50, "heal_pct": 0, "at": "self", "status": "slow", "status_value": .3, "status_duration_s": 1}
        for up in (False, True):
            f, p, c = stage(at=3)
            armed(f, c, striker("floor", .2, power=0, effects=[zone]))
            run(f, .4)
            p.hp = p.hp_max
            p.statuses.clear()
            if up:
                f._status(p, p, "airborne", 1, 1.0)
            run(f, .8)
            self.assertEqual((p.hp == p.hp_max, p.has("slow")), (up, not up))
        run(f, 1.0)
        self.assertLess(p.hp, p.hp_max)         # retombé, le sol mord de nouveau


class EchoTest(unittest.TestCase):
    def bell(self, echoes=1, **k):
        f, p, c = stage("necromancer", level=12, at=4, **k)
        for _ in range(echoes):
            f._summon(p, next(e for e in p.stats["abilities"][CALL]["effects"] if e["type"] == "summon"))
        return f, p, c, f._echoes(p)

    def test_no_echo_no_offering(self):
        f, p, c, _ = self.bell(0)
        before = p.endurance, dict(p.cooldowns)
        self.assertEqual(f.ready(p, BURST), "aucun écho")
        self.assertEqual(f.cast(p.uid, BURST), (False, "aucun écho"))
        self.assertEqual((p.endurance, p.cooldowns, p.action), (*before, None))
        other = f.add_player(REF.character("necromancer", None, 12), 1, 1)
        f._summon(other, next(e for e in p.stats["abilities"][CALL]["effects"] if e["type"] == "summon"))
        self.assertEqual(f.cast(p.uid, BURST), (False, "aucun écho"))       # ceux d'une autre personne ne comptent pas

    def test_an_echo_gone_during_the_gesture_costs_nothing(self):
        f, p, c, (echo,) = self.bell()
        before = p.endurance
        self.assertEqual(f.cast(p.uid, BURST), (True, "ok"))
        f._die(echo, None)
        out = run(f, .4)
        self.assertEqual((p.endurance, p.cooldowns.get(BURST), len(kinds(out, "fizzle"))), (before, None, 1))

    def test_bursts_stop_at_walls_and_floors(self):
        for wall in (False, True):
            f, p, c, (echo,) = self.bell()
            echo.stats["abilities"], echo.stats["speed"] = {}, 0
            echo.x, echo.y = 4.0, 2.5
            asked = []
            f.reaches = lambda x, y, source, target: asked.append((x, y, source.uid, target.uid)) or not wall
            f.cast(p.uid, BURST)
            run(f, .3)
            self.assertEqual(c.hp == c.hp_max, wall)
            self.assertIn((4.0, 2.5, echo.uid, c.uid), asked)
            self.assertFalse(echo.alive)

    def test_the_echo_nearest_its_end_gives_its_place(self):
        call = next(e for e in REF.character("necromancer", None, 12)["abilities"][CALL]["effects"] if e["type"] == "summon")
        for ends, gone in (((30, 20), 1), ((20, 30), 0), ((20, 20), 0)):
            f, p, _, pair = self.bell(call["max"])
            for echo, end in zip(pair, ends):
                echo.expires = end
            f._summon(p, call)
            self.assertEqual([e.alive for e in pair], [i != gone for i in range(2)])
            self.assertEqual(len(f._echoes(p)), call["max"])


if __name__ == "__main__":
    unittest.main()
