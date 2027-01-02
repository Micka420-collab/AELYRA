"""Chaque salle de donjon a sa règle : se taire, saluer, porter la lampe, s'écarter de la chaîne, tenir un rendez-vous."""
from copy import deepcopy
import unittest

from tools.combat.bots import build
from tools.combat.check import ROOMS, check, check_room
from tools.combat.engine import Combat
from tools.combat.reference import Reference
from tools.combat.traces import every_room

REF = Reference.load()
FIRST = [e["id"] for e in REF.dungeons["dg_underways"]["encounters"]]
RULES = {e["id"]: e.get("rule") for e in every_room(REF)}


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


class DateTest(unittest.TestCase):
    """Rendez-vous de la salle : annoncés, puis tenus à l'heure. Un seul tour par essai, sans créature qui gêne."""

    def room(self, rule, people=("blade", "staff", "bow"), at=(), power=1.0, **change):
        f, us, _ = scene(rule, people=people, foes=[("keel_crab", 15, 0)], power=power, **{"first_s": 4, "period_s": 20, "warn_s": 2, **change})
        f.units[len(us) + 1].stats.update(aggro=0, speed=0)
        for u, (x, y) in zip(us, at):
            u.x, u.y = float(x), float(y)
        return f, us

    def hurt(self, us):
        return [u.uid for u in us if u.hp < u.hp_max]

    def test_a_date_is_announced_then_kept(self):
        f, us = self.room("enc_house_kitchen", warn_s=2.5, period_s=6)
        seen = run(f, 11)
        self.assertEqual([(round(e["t"], 2), e["at"]) for e in kinds(seen, "haven")], [(1.5, 4), (7.5, 10)])
        self.assertEqual([round(e["t"], 2) for e in kinds(seen, "struck")], [4, 10])

    def test_a_haven_takes_only_so_many(self):
        f, us = self.room("enc_house_kitchen", spots=[[0, 0], [8, 0]], open=1, holds=2, radius_m=2, at=[(1, 0), (.5, 0), (0, 1.5)])
        seen = run(f, 4.1)
        self.assertEqual(kinds(seen, "haven")[0]["spots"], [[0, 0]])
        self.assertEqual((kinds(seen, "struck")[0]["targets"], self.hurt(us)), ([us[2].uid], [us[2].uid]))      # les deux plus proches du cœur passent
        self.assertAlmostEqual(us[2].hp_max - us[2].hp, f.room.rule["player_hp"] * us[2].hp_max, delta=.15 * us[2].hp_max)

    def test_havens_turn_and_nobody_fills_two(self):
        f, us = self.room("enc_house_kitchen", spots=[[0, 0], [1, 0], [9, 0]], open=2, holds=1, radius_m=2, at=[(0, 0), (2.5, 0), (-9, 0)], period_s=6)
        seen = run(f, 10.1)
        self.assertEqual([e["spots"] for e in kinds(seen, "haven")], [[[0, 0], [1, 0]], [[1, 0], [9, 0]]])
        self.assertEqual([e["targets"] for e in kinds(seen, "struck")], [[us[2].uid], [us[1].uid, us[2].uid]])

    def test_a_dodge_goes_through_a_date(self):
        f, us = self.room("enc_house_kitchen", spots=[[9, 9]], people=("blade",))
        run(f, 3.9)
        f.dodge(us[0].uid, 1, 0)
        seen = run(f, .2)
        self.assertEqual((len(kinds(seen, "struck")), us[0].hp), (1, us[0].hp_max))

    def test_near_then_apart(self):
        f, us = self.room("enc_reg_copies", modes=["near", "apart"], radius_m=4, at=[(0, 0), (4, 0), (-9, 0)], period_s=6)
        seen = run(f, 10.1)
        self.assertEqual([e["mode"] for e in kinds(seen, "gather")], ["near", "apart"])
        self.assertEqual([e["targets"] for e in kinds(seen, "struck")], [[us[2].uid], [us[0].uid, us[1].uid]])

    def test_alone_nobody_is_asked_to_gather(self):
        for people in (("blade",), ("blade", "staff")):
            f, us = self.room("enc_reg_copies", people=people)
            for u in us[1:]:
                f.withdraw(u.uid)
            self.assertFalse(kinds(run(f, 30), "gather"))
            self.assertFalse(self.hurt(us))

    def test_the_place_strikes_as_hard_as_the_beasts_of_a_larger_group(self):
        lost = []
        for power in (1.0, 1.2):
            f, (u,) = self.room("enc_house_kitchen", people=("blade",), spots=[[9, 9]], power=power)
            run(f, 4.1)
            lost.append(u.hp_max - u.hp)
        self.assertAlmostEqual(lost[1], 1.2 * lost[0])

    def test_staying_by_the_fallen_counts_but_they_drive_nobody_away(self):
        for mode, hit in (("near", []), ("apart", [])):
            f, us = self.room("enc_reg_copies", people=("blade", "staff"), modes=[mode], radius_m=4, at=[(0, 0), (1, 0)])
            f._die(us[1], us[0])
            self.assertEqual([e["targets"] for e in kinds(run(f, 4.1), "struck")], [hit], mode)
        f, us = self.room("enc_reg_copies", people=("blade", "staff", "bow"), modes=["near"], radius_m=4, at=[(0, 0), (1, 0), (9, 0)])
        f.withdraw(us[1].uid)                                  # partie, elle, ne compte plus
        self.assertEqual(kinds(run(f, 4.1), "struck")[0]["targets"], [us[0].uid, us[2].uid])

    def test_posts_kept_shake_the_beasts_and_posts_missed_hurt_everyone(self):
        spots = [[0, 6], [0, -6], [6, 0], [-6, 0]]
        for third, kept in (((6, 1), True), ((9, 0), False)):
            f, us = self.room("enc_furnace_pipes", spots=spots, radius_m=2, at=[(0, 6), (0, -5), third])
            crab, boss = f.units[4], f.add_creature(REF.creature("red_helm"), 0, 15)
            boss.stats.update(aggro=0, speed=0)
            seen = run(f, 4)
            self.assertEqual(kinds(seen, "posts")[0]["spots"], spots[:3])                 # autant de places que de personnes debout
            self.assertEqual((len(kinds(seen, "kept")), len(self.hurt(us))), (1, 0) if kept else (0, 3))
            self.assertEqual(crab.staggered_until > f.now, kept)
            self.assertEqual(boss.poise, f.room.rule["boss_poise"] if kept else 0)

    def test_one_person_cannot_hold_two_posts_and_alone_one_is_asked(self):
        f, us = self.room("enc_furnace_pipes", people=("blade",), at=[(10, 0)])
        seen = run(f, 4.1)
        self.assertEqual((len(kinds(seen, "posts")[0]["spots"]), len(kinds(seen, "kept"))), (1, 1))

    def test_a_named_sleeper_is_woken_by_someone_else(self):
        f, us = self.room("enc_house_rooms", warn_s=3, at=[(0, 0), (3, 0), (12, 0)])
        seen = run(f, 1.1)
        named = f.units[kinds(seen, "named")[0]["uid"]]
        self.assertIs(named, us[0])
        self.assertTrue(named.has("stun"))
        named.hp = .5 * named.hp_max
        self.assertEqual(f.salute(us[2].uid, named.uid), (False, "hors de portée"))
        us[2].x, us[2].y = 2.0, 0.0
        run(f, .1)
        self.assertEqual(f.salute(us[1].uid, us[2].uid)[1], "none")                       # ce n'est pas ce nom-là
        self.assertEqual(f.salute(us[2].uid, named.uid), (True, "answered"))
        self.assertFalse(named.has("stun"))
        self.assertAlmostEqual(named.hp, (.5 + f.room.rule["heal_hp"]) * named.hp_max)
        us[2].cooldowns.clear()
        run(f, .6)
        self.assertEqual(f.salute(us[2].uid, named.uid), (True, "none"))                  # une seule réponse suffit
        self.assertFalse(kinds(run(f, 4), "struck"))

    def test_an_unanswered_name_is_taken(self):
        f, us = self.room("enc_house_rooms")
        seen = run(f, 4.1)
        self.assertEqual([e["targets"] for e in kinds(seen, "struck")], [[us[0].uid]])
        self.assertEqual(f.room.named, None)

    def test_names_go_round_and_wait_for_someone_able_to_answer(self):
        f, us = self.room("enc_house_rooms", sleep=False, period_s=5, player_hp=.01)
        self.assertEqual([e["uid"] for e in kinds(run(f, 15), "named")], [u.uid for u in us])
        f._die(us[1], us[0])
        f._die(us[2], us[0])
        self.assertFalse(kinds(run(f, 15), "named"))

    def test_some_names_must_be_refused_by_their_owner(self):
        f, us = self.room("enc_house_hall", at=[(0, 0), (2, 0)], people=("blade", "staff"))
        run(f, 2.1)
        self.assertEqual(f.salute(us[1].uid, us[0].uid), (True, "none"))
        self.assertEqual(f.salute(us[0].uid, us[0].uid), (True, "answered"))
        g, (alone,) = self.room("enc_house_hall", people=("blade",))
        self.assertEqual(len(kinds(run(g, 4.1), "struck")), 1)                            # seul aussi, on répond de soi

    def test_people_are_only_greeted_where_names_are_called(self):
        f, (u, v), _ = scene(people=("blade", "staff"))
        self.assertEqual(f.salute(u.uid, v.uid), (False, "refusé"))

    def test_the_past_strikes_where_people_stood(self):
        f, us = self.room("enc_beacon_ramp", people=("blade", "staff"), first_s=6, ago_s=3, radius_m=2, at=[(0, 0), (6, 0)])
        seen = run(f, 2)
        us[0].x, us[1].x = 6.0, 12.0
        seen += run(f, 4.1)
        self.assertEqual([e["spots"] for e in kinds(seen, "replay")], [[(0, 0), (6, 0)]])
        self.assertEqual([e["targets"] for e in kinds(seen, "struck")], [[us[0].uid]])
        self.assertLess(len(f.room.seen), 2 * (3 + 1) + 2)                                # le lieu n'accumule pas les souvenirs


class LastingTest(unittest.TestCase):
    def room(self, rule, people=("blade",), foes=(("keel_crab", 15, 0),), **change):
        f, us, them = scene(rule, people=people, foes=foes, **change)
        for c in them:
            c.stats.update(aggro=0, speed=0)
        return f, us, them

    def test_the_current_carries_whoever_walks_and_spares_whoever_stands(self):
        gone = []
        for wish in ((0, 0), (0, 1)):
            f, (u,), (c,) = self.room("enc_sluice_throat", slack_s=2, flow_s=2, angles_deg=[0, 180], foes=[("keel_crab", 5, 0)])
            u.x, u.y = 0.0, -5.0
            f.move(u.uid, *wish)
            seen = run(f, 2)
            self.assertEqual((u.x, c.x), (f.room.rule["speed_mps"] * .05 * (f.room.rule["brace"] if wish == (0, 0) else 1), 5 + f.room.rule["speed_mps"] * .05))
            seen += run(f, 1.95)
            gone.append(u.x)
            self.assertAlmostEqual(c.x, 5 + 2 * f.room.rule["speed_mps"])
            x = c.x
            seen += run(f, 2.05)
            self.assertAlmostEqual(c.x, x - .05 * f.room.rule["speed_mps"])                # il repart dans l'autre sens
            self.assertEqual([(e["kind"], e["angle"]) for e in seen if e["kind"] in ("flow", "slack")], [("flow", 0), ("slack", 180), ("flow", 180)])
        self.assertAlmostEqual(gone[1], 2 * f.room.rule["speed_mps"])
        self.assertAlmostEqual(gone[0], gone[1] * f.room.rule["brace"])

    def test_the_wall_hurts_downstream_only_and_a_boss_stands_firm(self):
        f, (u, v), (b,) = self.room("enc_sluice_throat", people=("blade", "staff"), foes=[("red_helm", 0, 8)], slack_s=1, flow_s=4, angles_deg=[0])
        u.x, u.y, v.x, v.y = 15.0, 0.0, -15.0, 0.0
        run(f, 4.9)
        self.assertLess(u.hp, u.hp_max)
        self.assertEqual((v.hp, b.x), (v.hp_max, 0))
        self.assertLessEqual(u.x, 16)

    def test_walls_close_while_someone_writes_and_stop_when_struck(self):
        f, (u,), (pen, other) = self.room("enc_copyists", foes=[("erased_scribe", 0, 5), ("stray_mask", 0, -5)], wake_s=2, rate_mps=1, to_m=10)
        for c in (pen, other):
            c.cooldowns = {a["id"]: 999.0 for a in c.stats["abilities"].values()}
        u.x = -15.9
        seen = run(f, 2)
        self.assertAlmostEqual(f.room.radius, 14)
        self.assertAlmostEqual(u.x, -14)
        self.assertLess(u.hp, u.hp_max)
        f._damage(u, pen, 1)
        u.hp = u.hp_max
        seen += run(f, 1.9)
        self.assertAlmostEqual(f.room.radius, 14)
        self.assertEqual(u.hp, u.hp_max)
        f._damage(u, other, 1)                                # frapper les autres n'y change rien
        seen += run(f, 8)
        self.assertAlmostEqual(f.room.radius, 10)
        f._die(pen, u)
        seen += run(f, 1)
        self.assertAlmostEqual(f.room.radius, 12)
        seen += run(f, 5)
        self.assertAlmostEqual(f.room.radius, 16)
        self.assertEqual([e["state"] for e in kinds(seen, "wall")], ["closing", "held", "closing", "open"])

    def test_walls_need_to_be_known(self):
        for kind, fits in (("enc_copyists", False), ("enc_sluice_throat", False), ("enc_house_kitchen", True)):
            f = Combat(REF, 1)
            self.assertEqual((f.set_room(RULES[kind]), f.room is not None), (fits, fits))
            self.assertTrue(f.set_room(RULES[kind], hall=12))
            self.assertEqual(f.room.hall, 12)
        self.assertTrue(Combat(REF, 1).set_room(None))

    def test_too_many_blows_while_it_breathes_shake_everyone_once(self):
        f, us, foes = self.room("enc_anchor_scab", people=("blade", "staff"), foes=[("keel_crab", 5, 0), ("keel_crab", 5, 1)], calm_s=2, breath_s=4, blows=2)
        ab = us[0].stats["abilities"]["ab_sword_1"]
        def blow():
            for c in foes:                                    # un geste large ne compte qu'une fois
                f._strike(us[0], c, {**ab, "power_pct": 1}, 1)
        for c in foes:
            c.hp = c.hp_max = 1e9
        for _ in range(9):
            blow()
            f.step()
        seen = run(f, 1.6)
        self.assertEqual((kinds(seen, "breath")[0]["most"], f.room.blows), (4, 0))         # au calme, rien ne se compte
        for n in range(8):
            blow()
            self.assertEqual(f.room.shook, n >= 4, n)
            seen += f.step()
        self.assertEqual(len(kinds(seen, "quake")), 1)
        f.room.blows, f.room.shook = 0, False
        f._strike(us[0], us[1], {**ab, "power_pct": 1}, 1)
        self.assertEqual(f.room.blows, 0)                     # un coup entre joueurs n'ébranle rien
        self.assertEqual([e["targets"] for e in kinds(seen, "struck")], [[u.uid for u in us]])
        self.assertEqual((len(kinds(run(f, 4), "calm")), f.room.shook), (1, False))

    def test_the_flow_follows_who_ran_last_and_burns_what_it_touches(self):
        f, (u, v), (c, b) = self.room("enc_furnace_moulds", people=("blade", "staff"), foes=[("keel_crab", 0, 1), ("red_helm", 0, -2)], at=[0, 0], speed_mps=2, radius_m=2, creature_hp=.05)
        u.x, u.y, v.x, v.y = 10.0, 0.0, -10.0, 0.0
        seen = run(f, 1)
        self.assertEqual((f.room.x, f.room.runner), (0, None))                             # personne n'a couru
        self.assertAlmostEqual(c.hp, .95 * c.hp_max, delta=.02 * c.hp_max)             # deux morsures, moins l'armure
        self.assertEqual((b.hp, 0 in c.threat), (b.hp_max, False))
        f.dodge(u.uid, 1, 0)
        f.dodge(v.uid, -1, 0)
        seen += run(f, 2)
        self.assertEqual([e["uid"] for e in kinds(seen, "chase")], [u.uid, v.uid])
        self.assertAlmostEqual(f.room.x, -4)
        self.assertEqual(v.hp, v.hp_max)
        run(f, 6)
        self.assertLess(v.hp, v.hp_max)
        f.dodge(v.uid, 1, 0)
        self.assertFalse(kinds(run(f, .5), "chase"))           # la même personne : rien de neuf à dire
        c.x, c.y, c.kind, full = f.room.x, f.room.y, "summon", c.hp
        run(f, .5)
        self.assertEqual(c.hp, full)                          # une invocation n'a rien à craindre

    def test_a_leap_is_a_run(self):
        f, (u,), (c,) = self.room("enc_furnace_moulds", foes=[("keel_crab", 0, 0)])
        for kind in ("dash", "leap"):
            f.room.runner = None
            f._effect(u, {"point": (0.0, 0.0), "dir": (1.0, 0.0), "target": c.uid}, {"type": kind, "distance_m": 3}, [], 0, True)
            self.assertEqual(f.room.runner, u.uid, kind)
        f.room.runner = None
        f._effect(c, {"point": (0.0, 0.0), "dir": (1.0, 0.0), "target": u.uid}, {"type": "leap"}, [], 0, True)
        self.assertIsNone(f.room.runner)

    def test_a_refrain_comes_back_unless_one_breathes_or_changes(self):
        f, (u,), (c,) = self.room("enc_beacon_stairs", foes=[("keel_crab", 5, 0)], times=3, rest_s=2, ratio=.5, most_hp=.1)
        c.hp = c.hp_max = 1e9
        def blow(name="ab_sword_1", power=10):
            f._strike(u, c, {**u.stats["abilities"][name], "power_pct": power}, 1)
            return len(kinds(run(f, .5), "refrain"))
        self.assertEqual([blow() for _ in range(4)], [0, 0, 1, 1])
        self.assertEqual([blow(n) for n in ("ab_sword_2", "ab_sword_1", "ab_sword_1", "ab_sword_2", "ab_sword_1")], [0] * 5)
        u.hp = u.hp_max
        blow()
        run(f, 1.5)
        self.assertEqual(blow(), 0)                           # deux secondes sans frapper, et tout s'oublie
        blow()
        before = u.hp
        self.assertEqual(blow(power=1e6), 1)
        lost = before - u.hp
        self.assertGreater(lost, .05 * u.hp_max)              # jamais plus que le plafond, avant l'armure et l'aléa
        self.assertLess(lost, .12 * u.hp_max)


class DataTest(unittest.TestCase):
    def test_every_room_of_the_first_dungeon_has_its_own_play(self):
        self.assertEqual([RULES[e] and RULES[e]["type"] for e in FIRST], ["hush", None, "lamp", "sweep"])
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

    def unfair(self, where, **change):
        """Ce que dit la vérification d'une rencontre changée ainsi. `rule_` devant un nom : dans sa règle."""
        d, e = next((d, e) for d in REF.dungeons.values() for v in REF.versions(d["id"]).values() for e in v["encounters"] if e["id"] == where)
        e, said = deepcopy(e), []
        for key, value in change.items():
            (e["rule"] if key.startswith("rule_") else e)[key.removeprefix("rule_")] = value
        check_room(REF, d, e, lambda ok, line: ok or said.append(line))
        return said

    def test_every_kind_of_room_is_bounded(self):
        for where, key, value in (("enc_house_kitchen", "open", 1), ("enc_house_kitchen", "radius_m", 9), ("enc_house_kitchen", "spots", [[20, 0], [0, 0]]), ("enc_house_kitchen", "spots", []),
                                  ("enc_house_kitchen", "spots", [[2, 0], [0, 0]]), ("enc_house_kitchen", "first_s", 1), ("enc_house_kitchen", "period_s", 4), ("enc_gate_beds", "warn_s", 1.5),
                                  ("enc_reg_copies", "modes", ["sing"]), ("enc_reg_copies", "modes", []), ("enc_reg_copies", "radius_m", 12), ("enc_names_hall", "radius_m", 13),
                                  ("enc_furnace_pipes", "radius_m", .2), ("enc_furnace_pipes", "boss_poise", 900), ("enc_furnace_pipes", "player_hp", 0),
                                  ("enc_house_rooms", "who", "nobody"), ("enc_house_rooms", "who", "self"), ("enc_house_rooms", "heal_hp", .9), ("enc_house_rooms", "period_s", 2),
                                  ("enc_beacon_ramp", "ago_s", 30), ("enc_beacon_ramp", "radius_m", 12), ("enc_sluice_throat", "speed_mps", 6), ("enc_sluice_throat", "brace", 1),
                                  ("enc_sluice_throat", "slack_s", 0), ("enc_sluice_throat", "angles_deg", []), ("enc_sluice_throat", "edge_hp", .9), ("enc_copyists", "feeders", ["red_helm"]),
                                  ("enc_copyists", "feeders", []), ("enc_copyists", "to_m", 2), ("enc_copyists", "pinch_hp", .9), ("enc_anchor_scab", "blows", 0), ("enc_anchor_scab", "calm_s", 1),
                                  ("enc_furnace_moulds", "at", [30, 0]), ("enc_furnace_moulds", "speed_mps", 9), ("enc_furnace_moulds", "player_hp", .4), ("enc_furnace_moulds", "creature_hp", .9),
                                  ("enc_beacon_stairs", "times", 1), ("enc_beacon_stairs", "most_hp", .9), ("enc_beacon_stairs", "rest_s", 0), ("enc_beacon_stairs", "other", 1)):
            self.assertEqual(self.unfair(where), [], where)
            self.assertTrue(self.unfair(where, **{"rule_" + key: value}), (where, key, value))

    def test_only_ordinary_rooms_last_longer(self):
        self.assertTrue(self.unfair("enc_under_counter", hp_mult=2))
        for value in (0, .5, 7):
            self.assertTrue(self.unfair("enc_copyists", hp_mult=value))

    def test_every_dungeon_plays_with_the_place(self):
        """Dans chaque donjon, au moins deux règles différentes, et chaque sorte de règle sert quelque part."""
        used = set()
        for d in REF.dungeons.values():
            for v in REF.versions(d["id"]).values():
                rooms = [e["rule"]["type"] for e in v["encounters"] if e.get("rule")]
                self.assertGreaterEqual(len(set(rooms)), min(2, len(v["encounters"]) - 1), (d["id"], rooms))
                used.update(rooms)
        self.assertEqual(used, set(ROOMS))

    def test_the_check_sees_an_unfair_salute(self):
        for foe, attack, want in (("ash_guard", "ca_guard_slash", {"window_s": .5, "hold_s": 9}), ("ash_guard", "ca_guard_slash", {"window_s": .05, "hold_s": 1}),
                                  ("red_helm", "ca_counter_hands", {"beside_m": 3}), ("red_helm", "ca_counter_miss", {"beside_m": 30})):
            ref = deepcopy(REF)
            next(a for a in ref.creature_combat[foe]["attacks"] if a["id"] == attack)["salute"] = want
            self.assertTrue(any(attack in line for line in check(ref)), (attack, want))


if __name__ == "__main__":
    unittest.main()
