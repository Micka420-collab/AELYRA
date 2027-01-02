"""Chaque salle du premier donjon a sa règle : se taire, saluer, porter la lampe, s'écarter de la chaîne."""
from copy import deepcopy
import unittest

from tools.combat.bots import build
from tools.combat.check import check
from tools.combat.engine import Combat
from tools.combat.reference import Reference

REF = Reference.load()
RULES = {e["id"]: e.get("rule") for e in REF.dungeons["dg_underways"]["encounters"]}


def scene(rule=None, people=("blade",), foes=(), hp=1.0, power=1.0, **change):
    """Combat en cercle. `foes` : (créature, x, y). Rend le combat, les joueurs et les créatures."""
    f = Combat(REF, 7, arena=16)
    f.set_room({**RULES[rule], **change} if rule else None, hp, power)
    us = [f.add_player(REF.character(**build(REF, c, 4, "uncommon")), -6, 2 * i) for i, c in enumerate(people)]
    return f, us, [f.add_creature(REF.creature(c), x, y) for c, x, y in foes]


def run(f, seconds, each=None):
    seen = []
    for _ in range(round(seconds * 20)):
        if each:
            each()
        seen += f.step()
    return seen


def kinds(seen, kind):
    return [e for e in seen if e["kind"] == kind]


def begin(f, foe, attack, target):
    """La créature commence ce geste, et rien d'autre ensuite."""
    foe.cooldowns = {a["id"]: 999.0 for a in foe.stats["abilities"].values()}
    foe.cooldowns[attack] = 0
    f.step()
    assert foe.action and foe.action["ability"]["id"] == attack, foe.action
    return foe.action


class SaluteTest(unittest.TestCase):
    def guard(self):
        f, (u,), (g,) = scene(foes=[("ash_guard", -4.4, 0)])
        return f, u, g

    def test_a_returned_salute_holds_the_blow_one_second_and_only_once(self):
        f, u, g = self.guard()
        end = begin(f, g, "ca_guard_slash", u)["end"]
        self.assertEqual(f.salute(u.uid, g.uid), (True, "held"))
        self.assertAlmostEqual(g.action["end"], end + 1)
        u.cooldowns.clear()
        u.busy_until = 0
        self.assertEqual(f.salute(u.uid, g.uid), (True, "none"))
        self.assertAlmostEqual(g.action["end"], end + 1)
        before = u.hp
        while f.now < end + .5:
            f.step()
        self.assertEqual(u.hp, before)
        run(f, 1)
        self.assertLess(u.hp, before)                          # il a seulement attendu

    def test_too_late_changes_nothing(self):
        f, u, g = self.guard()
        end = begin(f, g, "ca_guard_slash", u)["end"]
        run(f, .6)
        self.assertEqual(f.salute(u.uid, g.uid), (True, "none"))
        self.assertEqual(g.action["end"], end)

    def test_refusals(self):
        f, (u, v), (g, far) = scene(people=("blade", "staff"), foes=[("ash_guard", -4, 0), ("ash_guard", 12, 0)])
        for who in (v.uid, u.uid, 0, 99, None, "3", True):
            self.assertFalse(f.salute(u.uid, who)[0], who)
        self.assertEqual(f.salute(u.uid, far.uid), (False, "hors de portée"))
        self.assertFalse(f.salute(g.uid, far.uid)[0])
        run(f, .05)
        self.assertTrue(f.salute(u.uid, g.uid)[0])
        self.assertEqual(f.salute(u.uid, g.uid)[0], False)      # une à la fois
        run(f, .5)
        self.assertEqual(f.salute(u.uid, g.uid), (False, "recharge"))

    def test_the_red_helm_wants_someone_at_its_side(self):
        for x, y, answer in ((0, 2.5, "relieved"), (0, -2.5, "relieved"), (-2.5, 0, "none"), (2.5, 0, "none"), (0, 7, "none")):
            f, (u, v), (b,) = scene(people=("blade", "bow"), foes=[("red_helm", 0, 0)])
            u.x, u.y = -3.0, 0.0
            v.x, v.y = float(x), float(y)
            b.threat[u.uid] = 1000.0
            begin(f, b, "ca_counter_miss", u)
            b.action["dir"] = (-1.0, 0.0)
            v.x, v.y = float(x), float(y)
            self.assertEqual(f.salute(v.uid, b.uid)[1], answer, (x, y))
            self.assertEqual(b.action is None, answer == "relieved")
            if answer == "relieved":
                self.assertGreater(b.cooldowns["ca_counter_miss"], f.now + 10)


class HushTest(unittest.TestCase):
    def room(self, **kw):
        return scene("enc_under_stairs", foes=[("ash_guard", 15, 0)], **kw)

    def test_standing_still_is_never_heard(self):
        f, (u,), _ = self.room()
        u.hp = u.hp_max = 1e9
        seen = run(f, 40)
        self.assertFalse(kinds(seen, "heard"))
        self.assertEqual([round(e["t"]) for e in kinds(seen, "hush")], [5, 13, 21, 29, 37])
        self.assertEqual([e["duration"] for e in kinds(seen, "hush")], [3] * 5)
        self.assertEqual([round(e["t"]) for e in kinds(seen, "loud")], [8, 16, 24, 32, 40])

    def test_walking_calls_one_guard_per_silence_and_two_at_most(self):
        f, (u,), _ = self.room(hp=2.0)
        u.hp = u.hp_max = 1e9
        turn = lambda: f.move(u.uid, *((1, 0) if int(f.now / 2) % 2 else (-1, 0)))
        seen = run(f, 40, turn)
        self.assertEqual(len(kinds(seen, "heard")), 5)
        came = kinds(seen, "spawn")[1:]                        # le premier est celui de la rencontre
        self.assertEqual([e["creature"] for e in came], ["ash_guard"] * 2)
        born = f.units[came[0]["uid"]]
        self.assertEqual(born.hp_max, REF.creature("ash_guard", hp_mult=2.0)["hp"])
        self.assertIn(u.uid, born.threat)

    def test_the_first_instant_and_a_shove_do_not_count(self):
        f, (u,), _ = self.room()
        run(f, 4.9)
        f.move(u.uid, 1, 0)
        run(f, .8)                                            # on s'arrête dans le temps de réaction
        f.move(u.uid, 0, 0)
        self.assertFalse(kinds(run(f, 1), "heard"))
        u.shoved_until = f.now + .5
        f._dash(u, (1, 0), 5, .2)
        self.assertFalse(kinds(run(f, .5), "heard"))
        f._dash(u, (-1, 0), 5, .2)                             # une esquive voulue, elle, s'entend
        self.assertTrue(kinds(run(f, .5), "heard"))

    def test_steps_do_not_add_up_from_one_silence_to_the_next(self):
        f, (u,), _ = self.room()
        u.hp = u.hp_max = 1e9
        for start in (6, 14, 22):                              # deux mètres par silence, jamais trois
            run(f, start - f.now)
            f._dash(u, (1, 0), 2, .2)
            self.assertFalse(kinds(run(f, 1), "heard"), start)

    def test_a_blow_that_throws_you_is_remembered_as_such(self):
        f, (u,), (b,) = scene("enc_under_stairs", foes=[("red_helm", -4, 0)])
        f._on_hit(b, u, b.stats["abilities"]["ca_counter_slam"])
        self.assertIsNotNone(u.dash)
        self.assertGreater(u.shoved_until, f.now + .2)


class LampTest(unittest.TestCase):
    AT = [-6, 0]

    def room(self, people=("staff", "blade"), foes=(("link_crawler", -3, 0),), **kw):
        return scene("enc_under_links", people=people, foes=foes, at=self.AT, **kw)

    def test_the_carrier_heals_but_does_not_strike(self):
        f, (u, v), (c,) = self.room()
        self.assertEqual(f.carry(v.uid, False), (False, "mains vides"))
        self.assertEqual(f.carry(u.uid), (True, "ok"))
        self.assertEqual(f.carry(v.uid), (False, "déjà prise"))
        refused = {a["id"]: f.ready(u, a["id"]) == "mains prises" for a in u.stats["abilities"].values()}
        for ab in u.stats["abilities"].values():
            self.assertEqual(refused[ab["id"]], ab["shape"]["type"] not in ("ally", "allies_around", "self"), ab["id"])
        self.assertEqual(set(refused.values()), {True, False})
        self.assertIsNone(f.ready(v, "ab_sword_1"))
        self.assertEqual(f.carry(u.uid, False), (True, "ok"))
        self.assertNotIn("mains prises", [f.ready(u, a) for a in refused])

    def test_a_beast_left_alone_stops_and_a_struck_one_wakes(self):
        f, (u, v), (c,) = self.room()
        f.carry(u.uid)
        run(f, 3)
        self.assertEqual((c.action, c.x, u.hp, v.hp), (None, -3, u.hp_max, v.hp_max))
        f._damage(v, c, 1)
        self.assertTrue(kinds(run(f, 2), "cast"))

    def test_without_the_lamp_the_same_beast_attacks(self):
        f, people, (c,) = self.room()
        self.assertTrue(kinds(run(f, 3), "cast"))

    def test_blows_are_softer_in_the_light_but_never_those_of_a_boss(self):
        for creature, share in (("link_crawler", RULES["enc_under_links"]["soften"]), ("red_helm", 0)):
            f, (u, v), (c,) = self.room(foes=((creature, -3, 0),))
            plain = f._damage(c, v, 10, dot=True)
            f.carry(u.uid)
            self.assertAlmostEqual(f._damage(c, v, 10, dot=True), plain * (1 - share))
            c.x = 12.0                                        # hors de la lumière
            self.assertAlmostEqual(f._damage(c, v, 10, dot=True), plain)

    def test_it_falls_with_its_bearer_and_stays_there(self):
        for end in ("stun", "death", "leave"):
            f, (u, v), (c,) = self.room()
            f.carry(u.uid)
            u.x, u.y = -2.0, 3.0
            f.step()
            if end == "stun":
                f._status(c, u, "stun", 1, 1)
            elif end == "death":
                f._die(u, c)
            else:
                f.withdraw(u.uid)
            self.assertEqual([e["state"] for e in kinds(run(f, .1), "lamp")], ["dropped"], end)
            self.assertEqual((f.room.x, f.room.y, f.room.carrier), (-2.0, 3.0, None))
            v.x, v.y = -2.0, 2.0
            self.assertTrue(f.carry(v.uid)[0])

    def test_it_burns_only_when_held_and_goes_out_for_good(self):
        f, (u, v), (c,) = self.room(burn_s=10)
        c.x = 15.0
        u.hp = u.hp_max = v.hp = v.hp_max = 1e9
        run(f, 5)
        self.assertEqual(f.room.left, 10)
        f.carry(u.uid)
        seen = run(f, 11)
        self.assertEqual([e["state"] for e in kinds(seen, "lamp")], ["taken", "out"])
        self.assertEqual(f.carry(u.uid), (False, "éteinte"))

    def test_refusals(self):
        f, (u, v), _ = self.room()
        for on in (1, 0, None, "oui"):
            self.assertEqual(f.carry(u.uid, on), (False, "refusé"))
        for change in (dict(action={"ability": u.stats["abilities"]["ab_staff_1"]}), dict(dash=(1, 0, 9))):
            for key, value in change.items():
                setattr(u, key, value)
            self.assertEqual(f.carry(u.uid), (False, "occupé"))
            u.action = u.dash = None
        f._status(u, u, "stun", 1, 1)
        self.assertEqual(f.carry(u.uid), (False, "occupé"))
        u.statuses.clear()
        u.x = 5.0
        self.assertEqual(f.carry(u.uid), (False, "hors de portée"))
        self.assertEqual(f.carry(99), (False, "refusé"))
        g, (w,), _ = scene(foes=[("ash_guard", 15, 0)])
        self.assertEqual(g.carry(w.uid), (False, "rien à prendre"))


class ChainTest(unittest.TestCase):
    def room(self, people=("blade", "staff"), foes=(("red_helm", 0, 0),), **kw):
        f, us, them = scene("enc_under_counter", people=people, foes=foes, angles_deg=[0], **kw)
        for c in them:
            c.cooldowns = {a["id"]: 999.0 for a in c.stats["abilities"].values()}
        return f, us, them

    def test_it_is_announced_then_sweeps_whoever_stands_out(self):
        f, (u, v), (b,) = self.room()
        u.x, u.y, v.x, v.y = -8.0, 0.0, -8.0, 6.0
        b.stats["speed"] = 0
        full = b.hp
        seen = run(f, 27)
        self.assertEqual([round(e["t"], 2) for e in kinds(seen, "chain")], [10.5, 23.5])
        self.assertEqual([e["at"] for e in kinds(seen, "chain")], [13, 26])
        self.assertEqual([round(e["t"], 2) for e in kinds(seen, "sweep")], [13, 26])
        self.assertEqual([e["targets"] for e in kinds(seen, "sweep")], [[u.uid, b.uid]] * 2)
        self.assertEqual(v.hp, v.hp_max)
        self.assertTrue(u.alive)
        self.assertLess(u.hp, .9 * u.hp_max)
        self.assertEqual((b.hp, 0 in b.threat), (full, False))   # le boss perd l'équilibre, jamais de vie

    def test_it_turns_and_follows_the_size_of_the_group(self):
        lost = []
        for power in (1.0, 1.2):
            f, (u, v), (b,) = scene("enc_under_counter", people=("blade", "staff"), foes=[("red_helm", 15, 0)], angles_deg=[0, 90], power=power)
            b.stats["speed"], b.stats["aggro"] = 0, 0
            b.cooldowns = {a["id"]: 999.0 for a in b.stats["abilities"].values()}
            u.x, u.y, v.x, v.y = -8.0, 1.5 + .4, 0.0, 8.0      # le pied juste au bord de la bande
            seen = kinds(run(f, 27), "sweep")
            self.assertEqual([(e["angle"], e["targets"]) for e in seen], [(0, [u.uid, b.uid]), (90, [v.uid])])
            lost.append(u.hp_max - u.hp)
        self.assertAlmostEqual(lost[1], 1.2 * lost[0])

    def test_a_boss_drawn_onto_it_loses_its_gesture(self):
        f, (u, v), (b,) = self.room()
        b.stats["speed"] = 0
        b.poise, b.poise_hit = b.stats["poise_max"] - 10.0, 1e9
        self.assertEqual([e["uid"] for e in kinds(run(f, 13.1), "stagger")], [b.uid])

    def test_a_dodge_at_the_right_time_goes_through(self):
        f, (u, v), _ = self.room()
        u.x, u.y, v.x, v.y = -8.0, 0.0, -8.0, 6.0
        run(f, 12.9)
        self.assertTrue(f.dodge(u.uid, 1, 0)[0])
        seen = run(f, .2)
        self.assertNotIn(u.uid, kinds(seen, "sweep")[0]["targets"])
        self.assertEqual(u.hp, u.hp_max)

    def test_it_mows_beasts_too_and_never_kills_someone_unhurt(self):
        f, (u, v), (c,) = self.room(foes=(("link_crawler", 5, 0),), player_hp=.4, power=1.22)
        c.stats["speed"] = 0
        u.x, u.y, v.x, v.y = -8.0, 0.0, -8.0, 6.0
        before = c.hp
        run(f, 13.1)
        self.assertLess(c.hp, before)
        self.assertNotIn(0, c.threat)
        self.assertGreater(u.hp, .5 * u.hp_max)


class DataTest(unittest.TestCase):
    def test_every_room_of_the_first_dungeon_has_its_own_play(self):
        self.assertEqual([r and r["type"] for r in RULES.values()], ["hush", None, "lamp", "sweep"])
        ringers = next(e for e in REF.dungeons["dg_underways"]["encounters"] if e["id"] == "enc_under_ringers")
        self.assertIn("ash_guard", [s["creature_id"] for s in ringers["spawn"]])       # « Un garde salue avant de frapper »
        self.assertTrue(all("salute" in a for a in REF.creature_combat["ash_guard"]["attacks"]))

    def test_the_check_sees_an_unfair_room(self):
        for where, key, value in (("enc_under_stairs", "quiet_s", 30), ("enc_under_stairs", "steps_m", 0), ("enc_under_stairs", "calls", {"creature_id": "red_helm", "max": 2, "at": [5, 5]}),
                                  ("enc_under_stairs", "calls", {"creature_id": "ash_guard", "max": 9, "at": [5, 5]}), ("enc_under_stairs", "calls", {"creature_id": "ash_guard", "max": 2, "at": [20, 5]}),
                                  ("enc_under_links", "at", [18, 11]), ("enc_under_links", "soften", 1), ("enc_under_links", "burn_s", 0), ("enc_under_counter", "warn_s", .2),
                                  ("enc_under_counter", "player_hp", .9), ("enc_under_counter", "angles_deg", []), ("enc_under_counter", "boss_poise", 500), ("enc_under_counter", "type", "lava"),
                                  ("enc_under_counter", "extra", 1)):
            ref = deepcopy(REF)
            rule = next(e for e in ref.dungeons["dg_underways"]["encounters"] if e["id"] == where)["rule"]
            rule[key] = value
            self.assertTrue(any(where in line for line in check(ref)), (where, key, value))

    def test_the_check_sees_an_unfair_salute(self):
        for foe, attack, want in (("ash_guard", "ca_guard_slash", {"window_s": .5, "hold_s": 9}), ("ash_guard", "ca_guard_slash", {"window_s": .05, "hold_s": 1}),
                                  ("red_helm", "ca_counter_hands", {"beside_m": 3}), ("red_helm", "ca_counter_miss", {"beside_m": 30})):
            ref = deepcopy(REF)
            next(a for a in ref.creature_combat[foe]["attacks"] if a["id"] == attack)["salute"] = want
            self.assertTrue(any(attack in line for line in check(ref)), (attack, want))


if __name__ == "__main__":
    unittest.main()
