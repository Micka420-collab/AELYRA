import copy
import json
import math
import random
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools.combat import traces
from tools.combat.bots import make
from tools.combat.check import check
from tools.combat.engine import MAX_INTENTS_PER_TICK, Combat, Rng
from tools.combat.loot import LootLedger, pick_variant
from tools.combat.reference import Reference, RuleError, apply_mods
from tools.combat.simulate import dungeon_run, fight

REF = Reference.load()
ROOT = Path(__file__).resolve().parents[2]


def run(fight, seconds):
    out = []
    for _ in range(round(seconds * 20)):
        out += fight.step()
    return out


def kinds(events, kind):
    return [e for e in events if e["kind"] == kind]


def stage(cls="blade", level=10, creature="ash_maw", at=2.0, voie=None, seed=1, **k):
    """Un joueur, une créature inerte. Rend (combat, joueur, créature)."""
    f = Combat(REF, seed)
    p = f.add_player(REF.character(cls, voie, level, **k), 0, 0)
    c = f.add_creature(REF.creature(creature), at, 0)
    c.stats["neutral"] = True
    c.stats["abilities"] = {}
    c.stats["speed"] = 0
    return f, p, c


def striker(attack, cast_s=1.0, power=100.0, **fields):
    """Fabrique une attaque simple pour isoler une règle."""
    ab = dict(id=attack, name=attack, range_m=6, cast_s=cast_s, cooldown_s=60, power_pct=power, shape={"type": "target"},
              telegraph="test", poise=0, effects=[], priority=1, interruptible=False, affinity=None, recover_s=.5, ground=True,
              resource_cost=0, gauge_gain=0, gauge_cost=0)
    ab.update(fields)
    return ab


def armed(fight, creature, ab):
    creature.stats["neutral"] = False
    creature.stats["abilities"] = {ab["id"]: ab}


class DataTest(unittest.TestCase):
    def test_data_is_consistent(self):
        self.assertEqual(check(REF), [])

    def test_every_dungeon_of_the_story_can_be_told(self):
        people = {n["id"] for n in json.loads((Path(__file__).resolve().parents[2] / "design/data/npcs.json").read_text("utf-8"))["records"]}
        for d in REF.dungeons.values():
            if d["group_min"] == 1:                             # le raid seul demande toujours du monde
                self.assertIsNotNone(d["story_mode"], d["id"])
                self.assertIn(d["story_mode"]["companion_npc_id"], people, d["id"])
        self.assertEqual([REF.dungeons[d]["story_mode"]["companion_npc_id"] for d in ("dg_underways", "dg_halmyre_gate")], ["brisequille", "ilevane"])

    def test_each_version_is_told_by_who_leads_its_quest(self):
        """Une ville qui a choisi autrement ne retrouve pas le compagnon d'une autre histoire."""
        here = Path(__file__).resolve().parents[2] / "design/data"
        quests = {q["id"]: q["npc_id"] for q in json.loads((here / "quests.json").read_text("utf-8"))["records"]}
        d = REF.dungeons["dg_low_sluices"]
        led = {"district_saved": d["story_mode"]["companion_npc_id"], **{k: v.get("companion_npc_id") for k, v in d["versions"]["others"].items()}}
        self.assertEqual(led, {"district_saved": quests["q_sluice_standing"], "district_moved": quests["q_sluice_terraces"],
                               "district_deep_port": quests["q_sluice_port"], "district_flooded": quests["q_sluice_roofs"]})

    def test_the_lightest_class_badly_equipped_ends_the_told_version(self):
        for dungeon, level in (("dg_underways", 3), ("dg_mute_furnace", 16), ("dg_halmyre_gate", 18)):
            d = REF.dungeons[dungeon]
            lost = 0
            for n, room in enumerate(d["encounters"]):
                while not fight([("bow", level, "common", .4)], [(s["creature_id"], s["count"]) for s in room["spawn"]], 11 + n + 100 * lost, d["arena_radius_m"],
                                d["story_mode"]["hp_mult"], d["story_mode"]["power_mult"], human=1.0)["win"]:
                    lost += 1
                    self.assertLess(lost, 8, room["id"])      # on recommence autant de fois qu’il le faut

    def test_check_catches_faults(self):
        def broken(change):
            ref = Reference(copy.deepcopy(REF.raw), copy.deepcopy(REF.combat))
            change(ref)
            return check(ref)
        self.assertTrue(broken(lambda r: r.abilities["ab_sword_1"]["effects"].append({"type": "teleport"})))
        self.assertTrue(broken(lambda r: r.creature_combat["forget_watcher"]["attacks"][0].update(cast_s=.1)))
        self.assertTrue(broken(lambda r: r.loot_tables["lt_ash_guard"]["rolls"][0]["entries"][0].update(item_id="heart_orea")))
        self.assertTrue(broken(lambda r: r.dungeons["dg_memory_gallery"].update(group_min=2)))
        self.assertTrue(broken(lambda r: r.abilities["ab_axe_4"]["mutations"][0]["mods"][0].update(path="shape.absent")))
        self.assertTrue(broken(lambda r: r.items["iron_suture"].update(npc_reference_gold=5000)))
        self.assertTrue(broken(lambda r: next(x for x in r.loot_tables["lt_forget_watcher"]["rolls"] if x["id"] == "skin").update(chance=.9)))
        self.assertTrue(broken(lambda r: r.loot_tables["lt_forget_watcher"].update(gold_max=28000)))

    def test_v03_seeds_kept(self):
        """Les neuf techniques v0.3 gardent leurs valeurs publiées."""
        seeds = {"ab_sword_1": (2.4, 0, 12, 1, 100), "ab_sword_2": (2.2, .2, 10, 6, 125), "ab_sword_3": (0, 0, 15, 8, 0),
                 "ab_bow_1": (18, .5, 8, 1, 90), "ab_bow_2": (14, .6, 14, 7, 70), "ab_bow_3": (12, .8, 20, 12, 130),
                 "ab_staff_1": (12, .4, 8, 1, 85), "ab_staff_2": (10, .7, 15, 8, 100), "ab_staff_3": (8, .8, 20, 12, 0)}
        for aid, want in seeds.items():
            a = REF.abilities[aid]
            self.assertEqual((a["range_m"], a["cast_s"], a["resource_cost"], a["cooldown_s"], a["power_pct"]), want, aid)

    def test_quay_voies_match_prototype(self):
        """Mêmes délais, portées et dégâts que orea_voies.py (un PV du quai vaut dix)."""
        want = {"kwang": (14, 4, 3, 7, 1.0), "yin": (6, 8, 2, 4, 1.15), "voyageur": (8, 5, 2, 5, 1.05)}
        for key, (dx, reach, hurt, dl, speed) in want.items():
            v = REF.voies[key]
            self.assertEqual((v["x"]["cooldown_s"], v["l"]["range_m"], v["l"]["cooldown_s"], v["speed_mult"]), (dx, reach, dl, speed))
            self.assertEqual(v["l"]["power_pct"] / 100 * REF.combat["base"]["power"] / REF.combat["quai_hp_scale"], hurt)
        self.assertEqual({v["quai_key"] for v in REF.voies.values()}, {"Kwang", "Yin", "Voyageur"})


class BuildTest(unittest.TestCase):
    def refuse(self, *a, **k):
        with self.assertRaises(RuleError):
            REF.character(*a, **k)

    def test_cheats_refused(self):
        self.refuse("paladin")
        self.refuse("blade", "Administrateur")
        self.refuse("blade", None, 0)
        self.refuse("blade", None, True)
        self.refuse("blade", None, 61)
        self.refuse("blade", None, 5, {"weapon": "strata_axe"})
        self.refuse("blade", None, 5, {"weapon": "thirteenth_stitch"})
        self.refuse("blade", None, 5, {"chest": "travel_cloak"})
        self.refuse("blade", None, 5, {"weapon": "iron_suture", "feet": "travel_cloak"})
        self.refuse("blade", None, 5, None, {"ab_axe_1": 2})
        self.refuse("blade", None, 5, None, {"ab_sword_8": 2})
        self.refuse("blade", None, 2, None, {"ab_sword_1": 5})
        self.refuse("blade", None, 9, None, {"ab_sword_1": 6})
        self.refuse("blade", None, 9, None, {"ab_sword_1": 2}, {"ab_sword_1": "ab_sword_1_a"})
        self.refuse("blade", None, 9, None, {"ab_sword_1": 3}, {"ab_sword_1": "ab_sword_2_a"})

    def test_ranks_and_mutations_improve_abilities(self):
        plain = REF.ability("ab_sword_1")
        self.assertAlmostEqual(REF.ability("ab_sword_1", 5)["power_pct"], plain["power_pct"] * 1.24)
        self.assertEqual(REF.ability("ab_sword_1", 3, "ab_sword_1_b")["resource_cost"], plain["resource_cost"] - 4)
        self.assertEqual(REF.abilities["ab_sword_1"]["power_pct"], 100)

    def test_every_rank_of_every_ability_is_worth_its_points(self):
        def strength(a):
            return [a["power_pct"], -a["cooldown_s"]] + [e.get(k, 0) for e in a["effects"] for k in ("pct", "damage_pct", "heal_pct", "value")]

        quicker = set()
        for key, raw in REF.abilities.items():
            rows = [REF.ability(key, rank) for rank in range(1, REF.combat["ranks"]["max"] + 1)]
            for low, high in zip(rows, rows[1:]):
                a, b = strength(low), strength(high)
                self.assertTrue(all(y >= x for x, y in zip(a, b)) and a != b, key)
            if rows[-1]["cooldown_s"] != raw["cooldown_s"]:
                quicker.add(key)
                self.assertAlmostEqual(rows[-1]["cooldown_s"], raw["cooldown_s"] / 1.24)
                self.assertEqual(rows[-1]["effects"], raw["effects"])
        self.assertEqual(quicker, {"ab_sword_3", "ab_axe_7", "ab_staff_4", "ab_bell_3", "ab_bell_4", "ab_bow_6"})

    def test_power_is_bounded(self):
        for cls in REF.classes:
            starter, best = make(REF, cls, 12, "common"), make(REF, cls, 12, "legendary")
            self.assertGreater(best["power"], starter["power"])
            self.assertLess(best["power"] / starter["power"], 2.7, cls)

    def test_unknown_mod_refused(self):
        with self.assertRaises(RuleError):
            apply_mods(REF.abilities["ab_sword_1"], [{"path": "power_pct", "op": "exec", "value": 1}])


class EngineTest(unittest.TestCase):
    def test_same_seed_same_fight(self):
        case = dict(traces.CASES[0], seconds=20)
        a, b = traces.record(REF, case), traces.record(REF, case)
        self.assertEqual(a["states"], b["states"])
        c = traces.record(REF, dict(case, seed=12))
        self.assertNotEqual(a["states"], c["states"])

    def test_reference_traces(self):
        data = json.loads(traces.FILE.read_text(encoding="utf-8"))
        self.assertEqual({t["id"] for t in data["traces"]}, {c["id"] for c in traces.CASES})
        for t in data["traces"]:
            self.assertTrue(traces.same(traces.replay(REF, t), traces.expected(t), data["tolerance"]), t["id"])

    def test_rng_known_values(self):
        """xorshift32 à graine 1 : suite publiée par Marsaglia, à retrouver en C++."""
        r = Rng(1)
        r.next()
        self.assertEqual(r.state, 270369)
        r.next()
        self.assertEqual(r.state, 67634689)

    def test_hostile_intents(self):
        f, p, c = stage()
        nan, inf = math.nan, math.inf
        for bad in ((nan, 0), (0, inf), ("1", 0), (True, 0), (None, None), (1e300, 0), ([1], 0)):
            self.assertFalse(f.move(p.uid, *bad)[0], bad)
            f.step()
        for uid in (c.uid, 99, "1", None, -1, True):
            self.assertFalse(f.cast(uid, "ab_sword_1", c.uid)[0])
        for args in (("ab_axe_1", c.uid), (None, c.uid), ("ab_sword_1", "2"), ("ab_sword_1", c.uid, (nan, 1)), ("ab_sword_1", None, [1]), ("ab_sword_5", 99)):
            f.step()
            self.assertFalse(f.cast(p.uid, *args)[0], args)
        self.assertEqual(c.hp, c.hp_max)

    def test_speed_is_capped_by_server(self):
        f, p, _ = stage(at=50)
        f.move(p.uid, 900, 0)
        run(f, 1)
        self.assertAlmostEqual(p.x, p.stats["speed"], places=6)

    def test_wish_never_exceeds_one(self):
        rng = random.Random(2)
        f, p, _ = stage(at=50)
        for n in range(2000):
            size = 10 ** rng.uniform(-3, 6)
            x, y = (size, -size) if n % 7 == 0 else (rng.uniform(-size, size), rng.uniform(-size, size))
            self.assertTrue(f.move(p.uid, x, y)[0])
            self.assertLessEqual(math.hypot(*p.wish), 1 + 1e-12)
            f.step()
        self.assertFalse(f.move(p.uid, 1e6 * 1.01, 0)[0])

    def test_who_left_never_comes_back(self):
        for fallen in (False, True):
            f, healer, _ = stage("staff", at=30)
            gone = f.add_player(REF.character("bow", None, 10), 3, 0)
            if fallen:
                f._die(gone, None)
            f.withdraw(gone.uid)
            healer.gauge = 5
            self.assertFalse(f.cast(healer.uid, "ab_staff_8", gone.uid)[0])
            self.assertEqual((gone.gone, gone.alive), (True, False))
            for ask in (lambda: f.move(gone.uid, 1, 0), lambda: f.dodge(gone.uid, 1, 0), lambda: f.potion(gone.uid), lambda: f.cast(gone.uid, "ab_bow_1", healer.uid)):
                self.assertFalse(ask()[0])

    def test_leaving_while_being_raised(self):
        f, healer, _ = stage("staff", at=30)
        gone = f.add_player(REF.character("bow", None, 10), 3, 0)
        f._die(gone, None)
        healer.gauge = 5
        self.assertTrue(f.cast(healer.uid, "ab_staff_8", gone.uid)[0])
        f.withdraw(gone.uid)
        self.assertEqual(kinds(run(f, 2), "revive"), [])
        self.assertFalse(gone.alive)

    def test_the_fallen_do_nothing(self):
        f, p, c = stage()
        f.add_player(REF.character("bow"), 1, 0)
        f._die(p, None)
        for ask in (lambda: f.move(p.uid, 1, 0), lambda: f.dodge(p.uid, 1, 0), lambda: f.potion(p.uid), lambda: f.cast(p.uid, "ab_sword_1", c.uid)):
            self.assertFalse(ask()[0])
        run(f, 1)
        self.assertEqual((p.x, p.y, c.hp), (0, 0, c.hp_max))

    def test_potion_is_used_up_and_waits(self):
        f, p, _ = stage()
        p.potions, p.hp = 2, 1
        self.assertTrue(f.potion(p.uid)[0])
        self.assertEqual(p.potions, 1)
        self.assertGreater(p.hp, 1)
        self.assertFalse(f.potion(p.uid)[0])
        run(f, 120)
        p.hp = 1
        self.assertTrue(f.potion(p.uid)[0])
        run(f, 120)
        p.hp = 1
        self.assertEqual((p.potions, f.potion(p.uid)[0], p.hp), (0, False, 1))

    def test_a_ground_ability_has_a_range(self):
        tried = 0
        for cls in REF.classes:
            for ab_id, ab in REF.character(cls, level=20)["abilities"].items():
                if ab["shape"]["type"] != "circle":
                    continue
                tried += 1
                for far, ok in ((ab["range_m"] - .5, True), (ab["range_m"] + 1.5, False)):
                    f, p, _ = stage(cls, level=20, at=50)
                    p.gauge = 5
                    self.assertEqual(f.cast(p.uid, ab_id, None, (far, 0))[0], ok, (ab_id, far))
        self.assertGreaterEqual(tried, 5)

    def test_no_leap_while_rooted(self):
        for ab_id in ("ab_sword_4", "ab_axe_4", "ab_bow_4", "ab_staff_4", "ab_bell_4"):
            f, p, c = stage(next(k for k in REF.classes if ab_id in REF.character(k, level=10)["abilities"]))
            f._status(c, p, "root", 1, 3)
            self.assertEqual(f.cast(p.uid, ab_id, c.uid, (2, 0)), (False, "entravé"))

    def test_only_a_few_requests_per_tick(self):
        f, p, _ = stage()
        self.assertLessEqual(MAX_INTENTS_PER_TICK, 10)
        self.assertEqual(sum(f.move(p.uid, 1, 0)[0] for _ in range(100)), MAX_INTENTS_PER_TICK)
        f.step()
        self.assertTrue(f.move(p.uid, 1, 0)[0])

    def test_lightning_jumps_to_two_neighbours(self):
        f, p, c = stage("bow", at=3)
        ally = f.add_player(REF.character("blade", None, 10), 0, 1)
        near = [f.add_creature(REF.creature("ash_maw"), 3 + n * .1, 1) for n in range(1, 5)]
        f._status(ally, c, "slow", .3, 5)
        f._accord(p, c, {"affinity": "storm"})
        self.assertEqual(kinds(f.step(), "accord")[0]["accord"], "acc_green_arc")
        self.assertEqual(sum(u.hp < u.hp_max for u in near), 2)

    def test_haste_is_capped(self):
        f, p, _ = stage()
        p.haste = 50
        self.assertEqual(f._haste(p), REF.combat["caps"]["haste"])
        self.assertLess(REF.combat["caps"]["haste"], 1)

    def test_shields_tire_in_a_long_duel(self):
        f, p, _ = stage()
        give = {"type": "shield", "pct": 100, "duration_s": 5}
        f._effect(p, None, give, [p], 0, False)
        fresh = p.shield
        p.duel_since, p.duel_last, p.shield = f.now - 600, f.now, 0
        f._effect(p, None, give, [p], 0, False)
        self.assertAlmostEqual(p.shield, fresh * REF.combat["versus"]["recovery"]["min"])

    def test_no_dodge_while_held(self):
        for kind in ("stun", "root"):
            f, p, c = stage()
            f._status(c, p, kind, 1, 2)
            self.assertTrue(p.has(kind))
            self.assertFalse(f.dodge(p.uid, 0, 1)[0])

    def test_a_shorter_stun_does_not_shorten_a_longer_one(self):
        f, p, c = stage()
        f._status(p, c, "stun", 1, 1.5)
        end = c.statuses["stun"].until
        f._status(p, c, "stun", 1, .4)
        self.assertGreaterEqual(c.statuses["stun"].until, end)

    def test_intent_flood(self):
        f, p, _ = stage()
        results = [f.move(p.uid, 1, 0)[0] for _ in range(50)]
        self.assertEqual(sum(results), MAX_INTENTS_PER_TICK)
        f.step()
        self.assertTrue(f.move(p.uid, 0, 0)[0])

    def test_cooldown_cost_range_and_sight(self):
        f, p, c = stage("bow", at=5)
        p.endurance = 5
        self.assertEqual(f.cast(p.uid, "ab_bow_1", c.uid), (False, "endurance"))
        p.endurance = 100
        c.x = 40
        self.assertEqual(f.cast(p.uid, "ab_bow_1", c.uid), (False, "hors de portée"))
        c.x = 5
        f.sees = lambda a, b: False
        self.assertEqual(f.cast(p.uid, "ab_bow_1", c.uid), (False, "cible masquée"))
        f.sees = lambda a, b: True
        self.assertTrue(f.cast(p.uid, "ab_bow_1", c.uid)[0])
        run(f, .9)
        self.assertEqual(p.endurance < 100, True)
        self.assertEqual(f.cast(p.uid, "ab_bow_1", c.uid), (False, "recharge"))
        self.assertEqual(f.cast(p.uid, "ab_bow_8", c.uid), (False, "jauge"))

    def test_cast_out_of_reach_costs_nothing(self):
        f, p, c = stage("bow", at=5)
        f.cast(p.uid, "ab_bow_1", c.uid)
        c.x, c.home = 60, (60, 0)
        events = run(f, .6)
        self.assertTrue(kinds(events, "fizzle"))
        self.assertEqual((p.endurance, p.gauge, c.hp), (100, 0, c.hp_max))

    def test_no_friendly_fire(self):
        f, p, c = stage("axe")
        ally = f.add_player(REF.character("bow"), 1, 0)
        self.assertFalse(f.cast(p.uid, "ab_axe_2", ally.uid)[0])
        f.cast(p.uid, "ab_axe_1", c.uid)
        run(f, .5)
        self.assertEqual(ally.hp, ally.hp_max)
        self.assertLess(c.hp, c.hp_max)

    def test_telegraph_can_be_walked_out(self):
        f, p, c = stage(level=1, at=3)
        armed(f, c, striker("slam", 1.0, shape={"type": "circle", "radius_m": 2}))
        f.step()
        f.move(p.uid, 0, 1)
        events = run(f, 1.2)
        self.assertTrue(kinds(events, "ability"))
        self.assertEqual(p.hp, p.hp_max)

    def test_dodge_avoids_and_costs(self):
        f, p, c = stage(level=1, at=3)
        armed(f, c, striker("hit", .6))
        run(f, .55)
        self.assertTrue(f.dodge(p.uid, 0, 1)[0])
        self.assertEqual(f.dodge(p.uid, 0, 1)[0], False)
        events = run(f, .3)
        self.assertTrue(kinds(events, "evade"))
        self.assertEqual(p.hp, p.hp_max)
        self.assertAlmostEqual(p.endurance, 75, delta=1)

    def test_guard_perfect_guard_and_riposte(self):
        def attempt(delay, facing=1):
            f, p, c = stage(at=2)
            armed(f, c, striker("hit", 1.0))
            f.step()
            self.assertEqual(f.cast(p.uid, "ab_sword_2", c.uid), (False, "garde nécessaire"))
            run(f, delay)
            f.cast(p.uid, "ab_sword_3", None, (5 * facing, 0))
            events = run(f, 1.25 - delay)
            return f, p, c, kinds(events, "guard")
        f, p, c, g = attempt(.85)
        self.assertTrue(g[0]["perfect"])
        self.assertEqual(p.hp, p.hp_max)
        self.assertGreater(c.poise, 0)
        run(f, .3)
        self.assertTrue(f.cast(p.uid, "ab_sword_2", c.uid)[0])
        self.assertTrue(kinds(run(f, .4), "ability")[0]["chained"])
        _, soft, _, g = attempt(.3)
        self.assertFalse(g[0]["perfect"])
        _, bare, _, g = attempt(.3, -1)
        self.assertEqual(g, [])
        self.assertGreater(soft.hp, bare.hp)
        self.assertLess(soft.hp, soft.hp_max)

    def test_interrupt(self):
        f, p, c = stage(at=2)
        armed(f, c, striker("spell", 2.0, shape={"type": "everyone"}, interruptible=True))
        run(f, .5)
        self.assertTrue(f.cast(p.uid, "ab_sword_5", c.uid)[0])
        events = run(f, 3)
        self.assertEqual(kinds(events, "interrupt")[0]["ability"], "spell")
        self.assertEqual(p.hp, p.hp_max)

    def test_unavoidable_ignores_dodge(self):
        f, p, c = stage(at=2)
        armed(f, c, striker("spell", .5, shape={"type": "everyone"}))
        run(f, .4)
        f.dodge(p.uid, 0, 1)
        run(f, .3)
        self.assertLess(p.hp, p.hp_max)

    def test_airborne_only_avoids_ground(self):
        for ground, unhurt in ((True, True), (False, False)):
            f, p, c = stage(at=2, voie="voyageur")
            armed(f, c, striker("hit", .5, ground=ground))
            run(f, .3)
            f.cast(p.uid, "ab_voie_voyageur_x")
            run(f, .4)
            self.assertEqual(p.hp == p.hp_max, unhurt)

    def test_stagger_window(self):
        f, p, c = stage("axe", at=2)
        c.poise = c.stats["poise_max"] - 1
        armed(f, c, striker("slow_hit", 2.0))
        f.step()
        f.cast(p.uid, "ab_axe_1", c.uid)
        events = run(f, 2.4)
        self.assertTrue(kinds(events, "stagger"))
        self.assertEqual(p.hp, p.hp_max)

    def test_boss_cannot_be_locked(self):
        f, p, _ = stage()
        boss = f.add_creature(REF.creature("forget_watcher"), 3, 0)
        f._status(p, boss, "stun", 1, 5)
        self.assertFalse(boss.has("stun"))
        self.assertGreater(boss.poise, 0)

    def test_control_diminishes(self):
        f, p, c = stage()
        spans = []
        for _ in range(4):
            f._status(p, c, "stun", 1, 1.0)
            spans.append(round(c.statuses["stun"].until - f.now, 3) if c.has("stun") else 0)
            c.statuses.clear()
        self.assertEqual(spans, [1.0, .5, .25, 0])

    def test_weaker_status_does_not_replace_stronger(self):
        f, p, c = stage()
        f._status(p, c, "slow", .5, 3)
        f._status(p, c, "slow", .2, 9)
        self.assertEqual(c.value("slow"), .5)

    def test_damage_over_time_total(self):
        """Huit secondes de Nom rayé font huit morsures, même renouvelé en cours."""
        f, p, c = stage("necromancer", at=5)
        c.hp = c.hp_max = 1e6
        f._status(p, c, "rot", 26, 8)
        self.assertEqual(len(kinds(run(f, 10), "damage")), 8)
        f._status(p, c, "rot", 26, 8)
        bites = kinds(run(f, 1.5), "damage")
        f._status(p, c, "rot", 26, 8)
        bites += kinds(run(f, 1.5), "damage")
        self.assertEqual(len(bites), 3)

    def test_necromancer_recalls_from_fallen(self):
        f, p, c = stage("necromancer", at=5)
        p.gauge = 5
        f.cast(p.uid, "ab_bell_3")
        run(f, 1)
        weak = [u for u in f.units.values() if u.kind == "summon"][0]
        f._die(c, p)
        run(f, 8)
        f.cast(p.uid, "ab_bell_3")
        run(f, 1)
        strong = [u for u in f.units.values() if u.kind == "summon"][1]
        self.assertAlmostEqual(strong.hp_max / weak.hp_max, 1.5)
        run(f, 8)
        f.cast(p.uid, "ab_bell_3")
        run(f, 1)
        self.assertEqual(sum(u.alive for u in f.units.values() if u.kind == "summon"), 2)
        run(f, 26)
        self.assertEqual(sum(u.alive for u in f.units.values() if u.kind == "summon"), 0)

    def test_revive(self):
        f, healer, _ = stage("staff", at=30)
        fallen = f.add_player(REF.character("bow", None, 10), 3, 0)
        f._die(fallen, None)
        self.assertFalse(f.cast(healer.uid, "ab_staff_2", fallen.uid)[0])
        healer.gauge = 5
        self.assertTrue(f.cast(healer.uid, "ab_staff_8", fallen.uid)[0])
        run(f, 1.3)
        self.assertTrue(fallen.alive)
        self.assertLess(fallen.hp, fallen.hp_max * .6 + REF.character("staff", None, 10)["power"] * 3)

    def test_accord_needs_two_players(self):
        f, p, c = stage("axe", at=2)
        mage = f.add_player(REF.character("staff", None, 10), 0, 2)
        f._status(mage, c, "fracture", .3, 9)
        f.cast(mage.uid, "ab_staff_1", c.uid)
        self.assertEqual(kinds(run(f, 1), "accord"), [])
        c.statuses.clear()
        f._status(p, c, "fracture", .3, 9)
        run(f, .5)
        f.cast(mage.uid, "ab_staff_1", c.uid)
        self.assertEqual(kinds(run(f, 1), "accord")[0]["accord"], "acc_broken_echo")

    def test_taunt_and_threat(self):
        f, bow, _ = stage("bow", at=40)
        tank = f.add_player(REF.character("blade", None, 10), 0, 4)
        c = f.add_creature(REF.creature("ash_maw"), 5, 0)
        c.threat = {bow.uid: 500.0}
        self.assertIs(f._choose_target(c), bow)
        f.cast(tank.uid, "ab_sword_7", c.uid)
        self.assertIs(f._choose_target(c), tank)
        run(f, 4.2)
        self.assertFalse(c.has("taunt"))

    def test_leash_resets(self):
        f = Combat(REF, 1)
        p = f.add_player(REF.character("bow", None, 5), 0, 0)
        c = f.add_creature(REF.creature("ash_guard"), 5, 0)
        f._damage(p, c, 20)
        c.x = 60
        events = f.step()
        self.assertTrue(kinds(events, "reset"))
        self.assertEqual((c.x, c.hp), (5, c.hp_max))

    def test_a_reset_sends_reinforcements_away(self):
        f = Combat(REF, 1)
        p = f.add_player(REF.character("bow", None, 10), 0, 0)
        p.hp = p.hp_max = 1e9
        b = f.add_creature(REF.creature("plate_breaker"), 3, 0)
        helpers = lambda: sum(u.alive and u.stats["creature_id"] == "seam_stalker" for u in f.units.values() if u.kind == "creature")
        for _ in range(4):
            b.hp = b.hp_max * .45
            run(f, 6)
            self.assertEqual(helpers(), 2)
            b.x = b.home[0] + 500
            self.assertTrue(kinds(f.step(), "reset"))
            self.assertEqual((helpers(), b.hp), (0, b.hp_max))

    def test_enrage_and_phases(self):
        f = Combat(REF, 1, arena=16)
        p = f.add_player(REF.character("blade", None, 10), 0, 0)
        p.hp = p.hp_max = 1e9
        b = f.add_creature(REF.creature("forget_watcher"), 3, 0)
        first = b.power
        b.hp = b.hp_max * .6
        events = run(f, 30)
        self.assertEqual([e["phase"] for e in kinds(events, "phase")], ["ph_watch_faces"])
        self.assertEqual(sum(u.stats["creature_id"] == "stray_mask" for u in f.units.values() if u.kind == "creature"), 2)
        self.assertEqual(kinds(run(f, 180), "enrage")[0]["stack"], 1)
        self.assertGreater(b.power, first * 1.1)

    def test_every_ability_runs_in_every_form(self):
        """Chaque technique, avec chaque mutation et enchaînement, s'exécute et rend un état sain."""
        count = 0
        for cls in REF.classes.values():
            for voie in REF.voies:
                stats = REF.character(cls["id"], voie, 12, {"weapon": cls["starter_weapon"]})
                for aid in stats["abilities"]:
                    forms = [None] + ([m["id"] for m in REF.abilities[aid]["mutations"]] if aid in REF.abilities else [])
                    if aid in REF.abilities and voie != "yin":
                        continue
                    for m in forms:
                        for chained in (False, True):
                            f, p, c = stage(cls["id"], 12, voie=voie)
                            friend = f.add_player(REF.character("bow", None, 5), 1, 1)
                            if m:
                                p.stats["abilities"][aid] = REF.ability(aid, 3, m)
                            ab = p.stats["abilities"][aid]
                            if chained:
                                for k in ab.get("combo", {}).get("after", ()):
                                    p.history[k] = 0
                            p.gauge, p.guarded_at, p.hp, friend.hp = 5, 0, p.hp_max / 2, 5
                            if ab.get("requires") == "echo":
                                f._summon(p, next(e for e in REF.abilities["ab_bell_3"]["effects"] if e["type"] == "summon"))
                            goal = friend if ab["shape"]["type"] == "ally" else c
                            ok, why = f.cast(p.uid, aid, goal.uid)
                            self.assertTrue(ok, (aid, m, why))
                            events = run(f, 12)
                            self.assertTrue([e for e in kinds(events, "ability") if e["ability"] == aid], (aid, m))
                            for u in f.units.values():
                                self.assertTrue(all(math.isfinite(v) for v in (u.x, u.y, u.hp, u.power, u.endurance)), aid)
                                self.assertTrue(0 <= u.hp <= u.hp_max + 1e-6, aid)
                                self.assertTrue(0 <= u.gauge <= 5 and 0 <= u.endurance <= 100, aid)
                            count += 1
        self.assertGreaterEqual(count, 240)


class LootTest(unittest.TestCase):
    def test_claim_is_idempotent_and_personal(self):
        a = LootLedger(REF, Rng(9))
        first = a.claim("k1", "mira", "forget_watcher", "blade")
        state = a.rng.state
        self.assertEqual(a.claim("k1", "mira", "forget_watcher", "blade"), first)
        self.assertEqual(a.rng.state, state)
        a.claim("k1", "joss", "forget_watcher", "bow")
        self.assertEqual(len(a.claims), 2)
        with self.assertRaises(RuleError):
            a.claim("k1", "mira", "ash_guard", "blade")
        with self.assertRaises(RuleError):
            a.claim("k2", "mira", "sylvarque", "blade")

    def test_pity_guarantees_epic(self):
        ledger = LootLedger(REF, Rng(3))
        epics = {i for i, r in REF.items.items() if r["rarity"] == "epic"}
        gap = worst = 0
        for n in range(6000):
            _, found = ledger.claim(n, "mira", "forget_watcher", "staff")
            gap = 0 if any(i in epics for i, _ in found) else gap + 1
            worst = max(worst, gap)
        self.assertEqual(worst, REF.loot_by_creature["forget_watcher"]["pity"]["after_failures"])

    def test_gold_and_quantities_stay_in_the_table(self):
        ledger = LootLedger(REF, Rng(12))
        for creature, table in REF.loot_by_creature.items():
            bounds = {}
            for roll in table["rolls"]:
                for e in roll["entries"]:
                    low, high = bounds.get(e["item_id"], (e["min_qty"], 0))
                    bounds[e["item_id"]] = (min(low, e["min_qty"]), high + e["max_qty"])      # deux tirages peuvent donner le même objet
            golds = set()
            for n in range(300):
                gold, found = ledger.claim((creature, n), "mira", creature, "axe")
                golds.add(gold)
                self.assertTrue(table["gold_min"] <= gold <= table["gold_max"], (creature, gold))
                for item, qty in found:
                    self.assertTrue(bounds[item][0] <= qty <= bounds[item][1], (creature, item, qty))
            if table["gold_max"] - table["gold_min"] < 40:
                self.assertEqual((min(golds), max(golds)), (table["gold_min"], table["gold_max"]), creature)

    def test_drops_follow_their_chances(self):
        """20 000 victoires : chaque tirage tombe aussi souvent que sa table l'annonce, garantie mise à part."""
        table, ledger, seen = REF.loot_by_creature["ash_guard"], LootLedger(REF, Rng(4)), {}
        self.assertNotIn("pity", table)
        for n in range(20000):
            for item, _ in ledger.claim(n, "mira", "ash_guard", "blade")[1]:
                seen[item] = seen.get(item, 0) + 1
        for roll in table["rolls"]:
            total = sum(e["weight"] for e in roll["entries"])
            for e in roll["entries"]:
                if e["item_id"] not in REF.equipment and sum(x["item_id"] == e["item_id"] for r in table["rolls"] for x in r["entries"]) == 1:
                    self.assertAlmostEqual(seen.get(e["item_id"], 0) / 20000, roll["chance"] * e["weight"] / total, delta=.012, msg=e["item_id"])

    def test_gear_often_suits_the_class(self):
        """Une pièce d'équipement sur le tirage « à sa classe » convient toujours ; sans lui, une sur cinq environ."""
        smart = REF.raw["loot_tables"]["rules"]["smart_loot_own_class"]
        weapons = {i: r["class_id"] for i, r in REF.equipment.items() if r["class_id"] is not None}
        own = total = 0
        ledger = LootLedger(REF, Rng(21))
        for n in range(6000):
            for item, _ in ledger.claim(n, "mira", "forget_watcher", "axe")[1]:
                if item in weapons:
                    own, total = own + (weapons[item] == "axe"), total + 1
        self.assertGreater(total, 300)
        self.assertGreater(own / total, .35, "préférence de %d %% perdue" % (100 * smart))

    def test_no_mythic_ever(self):
        ledger = LootLedger(REF, Rng(77))
        for n in range(4000):
            for creature in REF.loot_by_creature:
                for item, qty in ledger.claim((creature, n), "mira", creature, "axe")[1]:
                    self.assertNotEqual(REF.items[item]["rarity"], "mythic")
                    self.assertGreaterEqual(qty, 1)

    def test_variants_follow_weights(self):
        rng, seen = Rng(5), {}
        for _ in range(8000):
            v = pick_variant(REF, rng, "keel_crab")
            seen[v] = seen.get(v, 0) + 1
        self.assertAlmostEqual(seen["pearl"] / 8000, 4 / 122, delta=.01)


class VersusTest(unittest.TestCase):
    """Dégâts entre joueurs : interdits par défaut, décidés par le serveur seulement."""

    def pair(self, versus, cls="blade", seconds=4, level=10):
        f = Combat(REF, 3)
        a, b = f.add_player(REF.character(cls, level=level), 0, 0), f.add_player(REF.character("blade", level=level), 1.5, 0)
        f.versus = versus
        self.lowest = b.hp
        for _ in range(seconds * 20):
            for ability in a.stats["abilities"]:
                f.cast(a.uid, ability, b.uid, (b.x, b.y))
            f.step()
            self.lowest = min(self.lowest, b.hp)
        return f, a, b

    def test_allies_are_safe_by_default(self):
        for cls in REF.classes:
            _, a, b = self.pair(None, cls)
            self.assertEqual((a.hp, b.hp), (a.hp_max, b.hp_max), cls)

    def test_consent_opens_damage_for_every_class(self):
        for cls in REF.classes:
            _, a, b = self.pair(lambda x, y: True, cls, 10)
            self.assertLess(self.lowest, b.hp_max, cls)
            self.assertGreaterEqual(a.hp, a.hp_max * .99, cls)      # jamais contre soi-même, ni par ses invocations

    def test_rule_is_asked_again_for_each_blow(self):
        allowed = [True]
        f, a, b = self.pair(lambda x, y: allowed[0])
        allowed[0] = False
        run(f, 8)                                                   # les effets déjà posés s'éteignent
        hp = b.hp
        for _ in range(100):
            f.cast(a.uid, next(iter(a.stats["abilities"])), b.uid)
            f.step()
        self.assertGreaterEqual(b.hp, hp)

    def test_players_hurt_each_other_less_than_creatures(self):
        ref = copy.deepcopy(REF)
        ref.combat["versus"].update(damage=1, classes={})
        def dealt(r):
            f = Combat(r, 3)
            a, b = f.add_player(r.character("blade", level=10), 0, 0), f.add_player(r.character("blade", level=10), 1.5, 0)
            f.versus = lambda x, y: True
            f.cast(a.uid, next(iter(a.stats["abilities"])), b.uid)
            run(f, 2)
            return b.hp_max - b.hp
        rule = REF.combat["versus"]
        self.assertAlmostEqual(dealt(REF) / dealt(ref), rule["damage"] * rule["classes"]["blade"]["dealt"] * rule["classes"]["blade"]["taken"], places=3)


class DuelRulesTest(unittest.TestCase):
    """Réglages entre joueurs : jamais d'effet contre une créature, jamais d'aide à l'adversaire."""

    def two(self, cls="staff"):
        f = Combat(REF, 3, arena=16)
        a, b = f.add_player(REF.character(cls, level=20), 0, 0), f.add_player(REF.character("blade", level=20), 1.5, 0)
        f.versus = lambda x, y: True
        return f, a, b

    def test_healing_never_reaches_an_opponent(self):
        for healed in (False, True):
            f, a, b = self.two()
            f.friends = lambda x, y: healed
            b.hp, a.gauge = 50.0, 5
            self.assertTrue(f.cast(a.uid, "ab_staff_6", None, (b.x, b.y))[0])
            for _ in range(80):
                a.hp = a.hp_max
                f.step()
            self.assertEqual(b.hp > 50, healed)

    def test_healing_wears_out_in_a_long_duel_only(self):
        rule = REF.combat["versus"]["recovery"]
        f, a, b = self.two()
        self.assertEqual(f._recovery(a), 1)
        for second in range(120):
            f.tick = second * 20
            f._damage(b, a, .001)
            self.assertAlmostEqual(f._recovery(a), max(rule["min"], 1 - rule["loss_per_s"] * max(0, second - rule["after_s"])))
        f.tick += int(rule["forget_s"] * 20) + 1
        self.assertEqual(f._recovery(a), 1)
        crab = f.add_creature(REF.creature("keel_crab"), 3, 0)
        for second in range(120):
            f.tick += 20
            f._damage(crab, a, .001)
        self.assertEqual(f._recovery(a), 1, "contre les créatures, le soin ne faiblit jamais")

    def test_group_table(self):
        self.assertEqual(REF.group_scaling("dg_underways", 1), (1, 1), "seul : aucune aide, aucune aggravation")
        for dungeon in REF.dungeons.values():
            rows = [REF.group_scaling(dungeon["id"], n) for n in range(1, 11)]
            self.assertEqual(rows, sorted(rows))
        self.assertEqual(REF.group_scaling("dg_thousand_names", 4), (1, 1))

    def test_walls_stop_areas_when_the_host_says_so(self):
        for wall in (True, False):
            f = Combat(REF, 6)
            u, crab = f.add_player(REF.character("axe", level=10), 0, 0), f.add_creature(REF.creature("keel_crab"), 1.5, 0)
            f.reaches = lambda x, y, source, target: not wall or source is not u
            for _ in range(40):
                f.cast(u.uid, "ab_axe_1", crab.uid)
                f.step()
            self.assertEqual(crab.hp == crab.hp_max, wall)


class BalanceTest(unittest.TestCase):
    """Garde-fous larges : ils attrapent un réglage cassé, pas un écart fin."""

    def rate(self, pool, party, runs=20):
        classes = list(REF.classes)
        jobs = [([(classes[s % 5] if c == "X" else c, *rest) for c, *rest in party], "dg_memory_gallery", 500 + s) for s in range(runs)]
        return sum(o["clear"] for o in pool.map(dungeon_run, jobs, chunksize=2)) / runs

    def test_dungeon_intent(self):
        with ProcessPoolExecutor() as pool:
            trio = [(c, 8, "rare", .75) for c in ("blade", "staff", "bow")]
            self.assertGreaterEqual(self.rate(pool, trio), .85)
            self.assertLessEqual(self.rate(pool, [("X", 8, "rare", .75)]), .1)
            self.assertLessEqual(self.rate(pool, [("X", 10, "epic", .5)]), .25)
            self.assertGreaterEqual(self.rate(pool, [("X", 12, "legendary", .95)]), .7)


if __name__ == "__main__":
    unittest.main()
