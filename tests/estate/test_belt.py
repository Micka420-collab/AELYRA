"""Ceinture côté serveur : ce qui est bu est payé une fois, ce qui ne l'est pas revient, et rien ne marche là où il ne faut pas."""
import copy
import unittest
from unittest.mock import patch

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import REF, Rare
from tools.combat.bots import make
from tools.estate import check
from tools.estate.world import Refused, Rules

HOUSE = "dg_absent_house"
ROAD = next(z["id"] for z in RULES.zones.values() if z["risk"] == "frontier_pve")
DUEL = next(z["id"] for z in RULES.zones.values() if RULES.estate["truce"]["zone_rules"][z["risk"]] == "consent")


class BeltBase(Rare):
    def setUp(self):
        super().setUp()
        self.k = self.g.belt
        self.x.sheet = lambda who: make(REF, "axe", 14, "legendary")
        for who in (A, B, C):
            self.g.truces.enter(who, "silent_city")

    def pick(self, who, **slots):
        for slot, item_id in slots.items():
            self.give(who, (item_id, 1))
            self.do(who, "belt.pick", slot, item_id)

    def enter(self, *team):
        for who in team:
            self.g.truces.set_party(who, "duo")
        for who in team[1:]:
            self.do(who, "dungeon.ready", HOUSE)
        return self.do(team[0], "dungeon.enter", HOUSE, False)

    def fight(self, rid):
        f = self.w.apply(self.x.begin, rid)
        return f, {who: f.units[uid] for uid, who in self.x.runs[rid].uids.items()}

    def end(self, rid, f, won=True):
        for u in f.units.values():
            if (u.kind == "creature") == won:
                u.hp, u.alive = 0, False
        self.w.apply(self.x.settle, rid)

    def have(self, who, item_id):
        return self.w.count(who, item_id)


class RoomRuleTest(BeltBase):
    """La règle d'une salle arrive dans le combat, qu'il se joue ici ou sur un serveur de zone."""

    def begin(self, outside):
        first, zone = REF.dungeons["dg_underways"], REF.dungeons["dg_underways"]["zone_id"]
        for who in (A, B):
            self.g.truces.enter(who, zone)
            self.g.truces.set_party(who, "duo")
        self.do(B, "dungeon.ready", first["id"])
        rid = self.do(A, "dungeon.enter", first["id"], False)
        return first["encounters"][0]["rule"], self.w.apply(self.x.begin, rid, outside), self.x.runs[rid]

    def test_inside(self):
        rule, fight, run = self.begin(False)
        hp, power = REF.group_scaling("dg_underways", 2)
        self.assertEqual((fight.room.rule, fight.room.hp, fight.room.power), (rule, hp * run.rooms[0]["hp_mult"], power))
        beasts = [u for u in fight.units.values() if u.kind == "creature"]
        self.assertEqual({u.hp_max for u in beasts}, {REF.creature("ash_guard", hp_mult=hp * run.rooms[0]["hp_mult"])["hp"]})

    def test_outside_and_nobody_can_rewrite_it(self):
        rule, asked, run = self.begin(True)
        self.assertEqual(asked["rule"], rule)
        self.assertEqual(asked["hp_mult"], REF.group_scaling("dg_underways", 2)[0] * run.rooms[0]["hp_mult"])
        asked["rule"]["calls"]["max"] = 99
        self.assertEqual(run.rooms[0]["rule"]["calls"]["max"], 2)
        for w in run.rooms:
            self.assertEqual("rule" in w, w["id"] != "enc_under_ringers")

    def test_a_guard_called_by_noise_pays_nothing_more(self):
        rule, fight, run = self.begin(False)
        for _ in range(2):
            fight.add_creature(REF.creature("ash_guard"), 0, 0)
        for u in fight.units.values():
            if u.kind == "creature":
                u.hp, u.alive = 0, False
        with patch.object(type(self.x.ledger), "claim", autospec=True, side_effect=type(self.x.ledger).claim) as claim:
            self.w.apply(self.x.settle, run.id)
        self.assertEqual((run.index, claim.call_count), (1, 2 * sum(s["count"] for s in run.rooms[0]["spawn"])))


class DungeonBeltTest(BeltBase):
    def test_nothing_chosen_nothing_paid(self):
        self.give(A, ("heal_draught", 3))
        rid = self.enter(A)
        f, units = self.fight(rid)
        self.assertEqual((units[A].flask, units[A].potions, units[A].remedy), ("heal_draught", 1, None))
        units[A].hp = 1
        self.assertTrue(f.potion(units[A].uid)[0])
        self.end(rid, f)
        self.assertEqual(self.have(A, "heal_draught"), 3)

    def test_a_drunk_flask_is_gone_and_the_rest_comes_back(self):
        self.pick(A, flask="shell_brew", remedy="thaw_drops")
        rid = self.enter(A)
        for won in (False, True):
            f, units = self.fight(rid)
            self.assertEqual((self.have(A, "shell_brew"), self.have(A, "thaw_drops")), (0, 0))      # sorties du sac : invendables
            self.no(A, "market.sell_item", "shell_brew", 1, 10)
            self.end(rid, f, won)
            self.assertEqual((self.have(A, "shell_brew"), self.have(A, "thaw_drops")), (1, 1))
        f, units = self.fight(rid)
        self.assertTrue(f.potion(units[A].uid)[0])
        self.end(rid, f)
        self.assertEqual((self.have(A, "shell_brew"), self.have(A, "thaw_drops")), (0, 1))
        f, units = self.fight(rid)                         # plus rien dans le sac : on retrouve l'ordinaire
        self.assertEqual((units[A].flask, units[A].remedy), ("heal_draught", "thaw_drops"))
        self.end(rid, f)
        self.assertEqual(self.w.audit(), [])

    def test_a_remedy_drunk_is_paid(self):
        self.pick(A, remedy="thaw_drops")
        rid = self.enter(A)
        f, units = self.fight(rid)
        f._status(units[A], units[A], "slow", .3, 30)
        self.assertTrue(f.potion(units[A].uid, "thaw_drops")[0])
        self.end(rid, f)
        self.assertEqual(self.have(A, "thaw_drops"), 0)

    def test_running_away_spills_the_belt(self):
        self.pick(A, flask="shell_brew")
        self.pick(B, flask="shell_brew")
        rid = self.enter(A, B)
        f, _ = self.fight(rid)
        self.g.truces.enter(B, "orea_refuge")
        self.assertEqual(self.have(B, "shell_brew"), 0)
        self.end(rid, f)
        self.assertEqual((self.have(A, "shell_brew"), self.have(B, "shell_brew")), (1, 0))
        self.assertEqual([q for (holder, _), q in self.w.items.items() if holder.startswith("d:") and q], [])

    def test_running_away_with_the_dose_uses_it_up(self):
        self.pick(A, flask="shell_brew")
        self.pick(B, flask="sela_dose")
        rid = self.enter(A, B)
        f, units = self.fight(rid)
        self.assertEqual(units[B].flask, "sela_dose")
        self.g.truces.enter(B, "orea_refuge")
        self.end(rid, f)
        self.pick(A, flask="sela_dose")
        self.assertEqual(self.fight(rid)[1][A].flask, "heal_draught")

    def test_a_cancelled_journey_keeps_the_belt(self):
        self.pick(A, flask="shell_brew")
        self.pick(B, flask="shell_brew")
        rid = self.enter(A, B)
        f, units = self.fight(rid)

        def broken(who, zone):
            self.g.truces._enter(who, zone, False)
            raise OSError("panne")
        with self.assertRaises(OSError):
            self.w.apply(broken, B, "orea_refuge")
        self.assertEqual(self.x.runs[rid].belts, {A: {"flask": "shell_brew"}, B: {"flask": "shell_brew"}})
        self.end(rid, f)
        self.assertEqual((self.have(A, "shell_brew"), self.have(B, "shell_brew")), (1, 1))
        self.assertEqual(self.w.audit(), [])

    def test_everyone_runs_away(self):
        self.pick(A, flask="shell_brew")
        rid = self.enter(A)
        self.fight(rid)
        self.g.truces.enter(A, "orea_refuge")
        self.assertEqual((self.have(A, "shell_brew"), self.x.runs[rid].belts, self.x.runs[rid].over), (0, {}, "left"))
        self.assertEqual(self.w.audit(), [])

    def test_a_failed_start_gives_everything_back(self):
        self.pick(A, flask="shell_brew")
        rid = self.enter(A)

        def broken(who):
            raise OSError("fiche illisible")
        self.x.sheet, sheet = broken, self.x.sheet
        with self.assertRaises(OSError):
            self.w.apply(self.x.begin, rid)
        self.assertEqual((self.have(A, "shell_brew"), self.x.runs[rid].belts), (1, {}))
        self.x.sheet = sheet
        self.end(rid, self.fight(rid)[0])

    def test_one_tear_a_day(self):
        self.give(A, ("titan_tear", 5))
        self.do(A, "belt.pick", "flask", "titan_tear")
        self.x.falls.r = {**self.x.falls.r, "dungeon_breaths": 9}       # cet essai ne parle que de la larme
        rid = self.enter(A)
        f, units = self.fight(rid)
        self.end(rid, f, False)                            # pas bue : elle resservira tout de suite
        f, units = self.fight(rid)
        units[A].hp = 1
        self.assertTrue(f.potion(units[A].uid)[0])
        self.end(rid, f, False)
        self.assertEqual(self.have(A, "titan_tear"), 4)
        self.w.advance(23.9)
        f, units = self.fight(rid)
        self.assertEqual(units[A].flask, "heal_draught")
        self.end(rid, f, False)
        self.w.advance(.2)
        f, units = self.fight(rid)
        self.assertEqual(units[A].flask, "titan_tear")
        self.end(rid, f)

    def test_one_dose_a_dungeon(self):
        for who in (A, B):
            self.pick(who, flask="sela_dose")
        rid = self.enter(A, B)
        f, units = self.fight(rid)
        self.assertEqual([units[w].flask for w in (A, B)], ["sela_dose", "heal_draught"])
        f._die(units[B], None)
        units[B].x, units[B].y = units[A].x, units[A].y
        self.assertTrue(f.potion(units[A].uid, None, units[B].uid)[0])
        self.end(rid, f, False)
        self.assertEqual((self.have(A, "sela_dose"), self.have(B, "sela_dose")), (0, 1))
        f, units = self.fight(rid)
        self.assertEqual([units[w].flask for w in (A, B)], ["heal_draught", "heal_draught"])
        self.end(rid, f)

    def test_a_zone_server_reports_what_was_drunk(self):
        self.pick(A, flask="shell_brew", remedy="thaw_drops")
        rid = self.enter(A)
        first = self.w.apply(self.x.begin, rid, True)
        self.assertEqual(first["belts"], {A: {"flask": "shell_brew", "remedy": "thaw_drops"}})
        for bad in (None, {B: []}, {A: ["titan_tear"]}, {A: "shell_brew"}, [A], {A: [["shell_brew"]]}):
            with self.assertRaises((Refused, TypeError)):
                self.w.apply(self.x.settle, rid, first["fight"], True, 30, bad)
        self.assertEqual(self.x.runs[rid].fight, first["fight"])
        self.w.apply(self.x.settle, rid, first["fight"], True, 30, {A: ["shell_brew"]})
        self.assertEqual((self.have(A, "shell_brew"), self.have(A, "thaw_drops")), (0, 1))


class PickTest(BeltBase):
    def test_only_what_fits_and_what_you_own(self):
        self.no(A, "belt.pick", "flask", "shell_brew", text="pas")
        self.give(A, ("thaw_drops", 1), ("ward_sap", 1), ("rib_bread", 1))
        for slot, item_id in (("flask", "thaw_drops"), ("remedy", "ward_sap"), ("flask", "rib_bread"), ("flask", "rien")):
            self.no(A, "belt.pick", slot, item_id, text="ne va pas là")
        self.no(A, "belt.pick", "poche", "thaw_drops", text="Emplacement")
        self.do(A, "belt.pick", "remedy", "thaw_drops")
        self.do(A, "belt.pick", "remedy", None)
        self.do(A, "belt.pick", "flask", "heal_draught")
        self.assertEqual(self.k.picked, {})

    def test_each_thing_asks_its_level(self):
        """Ce que le marché annonce avant l'achat, le serveur le tient : ceinture, garde, route et repas."""
        things = [("belt.pick", (r["slot"],), i) for i, r in self.k.rows.items()] + [("belt.use", (), i) for i in (*self.k.r["wards"]["items"], *self.k.r["travel"])] + [("meal.eat", (), i) for i in RULES.meals]
        tested = 0
        for command, before, item_id in things:
            level = RULES.items[item_id]["min_level"]
            if level == 1:
                continue
            tested += 1
            self.give(A, (item_id, 1))
            self.w.levels[A] = level - 1
            self.no(A, command, *before, item_id, text="Il faut le niveau %d" % level)
            self.assertEqual((self.have(A, item_id), self.k.picked, self.g.kitchen.active), (1, {}, {}))
            self.w.levels[A] = level
            if item_id not in ("two_handle_cake", "extra_plate"):             # ceux-là demandent aussi quelqu'un
                self.do(A, command, *before, item_id)
                self.k.picked.clear()
                self.g.kitchen.active.clear()
        self.assertGreaterEqual(tested, 10)

    def test_a_guest_eats_at_any_level(self):
        """Le niveau est demandé à qui sert le plat, pas à ses invités."""
        dish = next(m["id"] for m in RULES.meals.values() if m.get("shared"))
        self.give(A, (dish, 1))
        for who in (A, B):
            self.g.truces.set_party(who, "p")
        self.g.kitchen.near = lambda a, b, m: True
        self.w.levels[B] = 1
        with patch.dict(RULES.items[dish], min_level=self.w.levels[A]):
            self.no(B, "meal.eat", dish, text="niveau")
            self.assertEqual(self.do(A, "meal.eat", dish), (A, B))

    def test_between_players_only_the_ordinary_flask(self):
        self.pick(A, flask="shell_brew", remedy="thaw_drops")
        self.g.truces.enter(A, DUEL, confirmed=True)
        self.assertEqual(self.k.carried(A), {"flask": None, "remedy": None})
        with self.assertRaises(Refused):
            self.w.apply(self.k.drank, A, "shell_brew")
        self.g.truces.enter(A, ROAD)
        self.assertEqual(self.k.carried(A), {"flask": "shell_brew", "remedy": "thaw_drops"})
        self.w.apply(self.k.drank, A, "shell_brew")
        self.assertEqual((self.have(A, "shell_brew"), self.k.carried(A)["flask"]), (0, None))

    def test_the_dose_stays_in_dungeons_and_the_tear_waits(self):
        self.g.truces.enter(A, ROAD)
        self.pick(A, flask="sela_dose")
        self.assertIsNone(self.k.carried(A)["flask"])
        self.give(A, ("titan_tear", 2))
        self.do(A, "belt.pick", "flask", "titan_tear")
        self.w.apply(self.k.drank, A, "titan_tear")
        self.assertIsNone(self.k.carried(A)["flask"])
        self.w.advance(24)
        self.assertEqual(self.k.carried(A)["flask"], "titan_tear")

    def test_nobody_stands_nowhere(self):
        self.g.truces.entered.clear()
        self.pick(A, flask="shell_brew")
        self.assertIsNone(self.k.carried(A)["flask"])


class RoadTest(BeltBase):
    def test_one_ward_for_twenty_minutes(self):
        self.g.truces.enter(A, ROAD)
        self.give(A, ("ward_echo", 1), ("ward_fire", 1))
        sheet = make(REF, "axe", 14, "legendary")
        self.assertEqual(self.k.prepare(A, sheet), sheet)
        self.do(A, "belt.use", "ward_echo")
        self.assertEqual(self.k.prepare(A, sheet)["affinity_taken"], {"echo": .92})
        self.do(A, "belt.use", "ward_fire")
        self.assertEqual(self.g.prepare(A, {**sheet, "affinity_taken": {"fire": .5, "sap": 2}})["affinity_taken"], {"fire": .46, "sap": 2})
        self.assertNotIn("affinity_taken", sheet)
        self.assertEqual((self.have(A, "ward_echo"), self.have(A, "ward_fire")), (0, 0))
        self.w.advance(20 / 60)
        self.assertEqual(self.k.prepare(A, sheet), sheet)

    def test_a_ward_sleeps_between_players_but_not_in_a_dungeon(self):
        self.give(A, ("ward_echo", 1))
        self.do(A, "belt.use", "ward_echo")
        self.g.truces.enter(A, DUEL, confirmed=True)
        sheet = make(REF, "axe", 14, "legendary")
        self.assertEqual(self.k.prepare(A, sheet), sheet)
        self.k.busy = lambda who: who == A                      # un donjon dont la porte est dans une zone dangereuse
        self.assertEqual(self.k.prepare(A, sheet)["affinity_taken"], {"echo": .92})

    def test_a_ward_softens_one_kind_of_blow(self):
        from tools.combat.engine import Combat
        self.g.truces.enter(A, ROAD)
        self.give(A, ("ward_echo", 1))
        self.do(A, "belt.use", "ward_echo")
        sheet, lost = make(REF, "axe", 14, "legendary"), {}
        for warded in (False, True):
            for affinity in ("echo", "fire"):
                f = Combat(REF, 3)
                p, c = f.add_player(self.k.prepare(A, sheet) if warded else sheet, 0, 0), f.add_creature(REF.creature("ash_maw"), 2, 0)
                lost[warded, affinity] = f._damage(c, p, 100, affinity)
        self.assertAlmostEqual(lost[True, "echo"], .92 * lost[False, "echo"])
        self.assertEqual(lost[True, "fire"], lost[False, "fire"])

    def test_meal_and_ward_add_up_once(self):
        self.g.truces.enter(A, ROAD)
        self.give(A, ("ward_echo", 1), ("warm_broth", 1))
        self.do(A, "belt.use", "ward_echo")
        self.do(A, "meal.eat", "warm_broth")
        sheet = make(REF, "axe", 14, "legendary")
        out = self.g.prepare(A, sheet)
        self.assertAlmostEqual(out["hp"], 1.03 * sheet["hp"])
        self.assertEqual(out["affinity_taken"], {"echo": .92})

    def test_refusals(self):
        self.give(A, ("ward_echo", 1), ("shell_brew", 1))
        self.no(A, "belt.use", "shell_brew", text="ne s’utilise pas")
        self.no(A, "belt.use", "lamp_drops", text="pas")
        self.g.truces.struck(A, None)
        self.no(A, "belt.use", "ward_echo", text="combat")
        self.assertEqual(self.have(A, "ward_echo"), 1)

    def test_light_and_ink_last_ten_minutes(self):
        self.give(A, ("lamp_drops", 1), ("finder_ink", 1))
        self.do(A, "belt.use", "lamp_drops")
        self.assertEqual((self.k.active(A, "lamp_drops"), self.k.active(A, "finder_ink")), (True, False))
        self.w.advance(10 / 60)
        self.assertFalse(self.k.active(A, "lamp_drops"))


class ReturnTest(BeltBase):
    def setUp(self):
        super().setUp()
        self.give(A, ("way_back", 3))
        self.g.truces.enter(A, "orea_refuge")
        self.g.truces.enter(A, ROAD)

    def test_back_to_the_last_refuge(self):
        self.do(A, "belt.use", "way_back")
        self.w.advance(9 / 3600)
        self.no(A, "belt.arrive", text="remonte")
        self.assertEqual(self.have(A, "way_back"), 3)
        self.w.advance(1 / 3600)
        self.assertEqual(self.do(A, "belt.arrive"), "orea_refuge")
        self.assertEqual(self.have(A, "way_back"), 2)
        self.no(A, "belt.arrive", text="retourné")
        self.no(A, "belt.use", "way_back", text="redescendu")
        self.g.truces.enter(A, "orea_refuge")
        self.w.advance(1)
        self.no(A, "belt.use", "way_back", text="déjà")

    def test_the_last_refuge_counts_on_arrival(self):
        """Un retour lancé avant d'entrer dans un donjon ne sort personne du donjon."""
        self.g.truces.enter(A, "silent_city")
        self.do(A, "belt.use", "way_back")
        self.enter(A)
        self.w.advance(10 / 3600)
        self.no(A, "belt.arrive", text="donjon")

    def test_moving_a_blow_or_a_border_stops_it(self):
        for stop, text in ((lambda: self.k.stirred(A), "retourné"), (lambda: self.g.truces.struck(None, A), "interrompu"), (lambda: self.g.truces.enter(A, "orea_quay"), "retourné")):
            self.do(A, "belt.use", "way_back")
            stop()
            self.w.advance(10 / 3600)
            self.no(A, "belt.arrive", text=text)
            self.g.truces.enter(A, ROAD)
        self.assertEqual(self.have(A, "way_back"), 3)

    def test_never_from_a_dangerous_place_or_a_dungeon(self):
        self.g.truces.enter(A, DUEL, confirmed=True)
        self.no(A, "belt.use", "way_back", text="entre joueurs")
        self.g.truces.enter(A, "silent_city")
        self.enter(A)
        self.no(A, "belt.use", "way_back", text="donjon")

    def test_no_refuge_yet(self):
        self.give(B, ("way_back", 1))
        self.k.refuge.clear()
        self.g.truces.enter(B, ROAD)
        self.no(B, "belt.use", "way_back", text="refuge")


class DoseTest(BeltBase):
    def test_one_a_week_after_her_chapter(self):
        offer = lambda chapter=6: self.w.apply(self.k.offer, A, chapter)
        for bad in (5, None, True, "6"):
            with self.assertRaises(Refused):
                offer(bad)
        drink = lambda: self.w.apply(self.w.move, A, None, "sela_dose", 1, "test")
        offer()
        drink()
        with self.assertRaises(Refused):
            offer()                                             # bue, mais la semaine n'est pas passée
        self.w.advance(168)
        offer()
        self.w.advance(168)
        with self.assertRaises(Refused):
            offer()                                             # la semaine est passée, mais elle est encore dans le sac
        drink()
        offer()
        self.assertEqual(self.have(A, "sela_dose"), 1)

    def test_it_is_never_sold(self):
        self.give(A, ("sela_dose", 1))
        self.no(A, "market.sell_item", "sela_dose", 1, 100)
        self.no(A, "market.buyback", "sela_dose", 1)
        self.assertNotIn("sela_dose", {r["output_item"] for r in RULES.recipes.values()})
        self.assertNotIn("sela_dose", {e["item_id"] for t in RULES.raw["loot_tables"]["records"] for roll in t["rolls"] for e in roll["entries"]})


class TableTest(BeltBase):
    def test_the_extra_plate_remembers_the_last_shared_dish(self):
        self.give(A, ("extra_plate", 2), ("vigil_feast", 1), ("storm_tea", 1))
        self.no(A, "meal.eat", "extra_plate", text="rien partagé")
        self.do(A, "meal.eat", "vigil_feast")                   # mangé seul : cela ne compte pas
        self.no(A, "meal.eat", "extra_plate", text="rien partagé")
        self.give(A, ("vigil_feast", 1))
        for who in (A, B):
            self.g.truces.set_party(who, "p")
        self.g.kitchen.near = lambda a, b, m: True
        self.assertEqual(self.do(A, "meal.eat", "vigil_feast"), (A, B))
        self.do(A, "meal.eat", "storm_tea")
        self.do(A, "meal.eat", "extra_plate")
        self.assertEqual(self.g.kitchen.effects(A), RULES.meals["vigil_feast"]["effects"])
        self.w.advance(.76)
        self.assertEqual(self.g.kitchen.effects(A), {})
        self.assertEqual(self.g.kitchen.last[B], "vigil_feast")

    def test_the_cake_takes_two_people(self):
        self.give(A, ("two_handle_cake", 1))
        self.no(A, "meal.eat", "two_handle_cake", text="deux")
        for who in (A, B):
            self.g.truces.set_party(who, "p")
        self.no(A, "meal.eat", "two_handle_cake", text="deux")      # trop loin
        self.g.kitchen.near = lambda a, b, m: True
        self.assertEqual(self.do(A, "meal.eat", "two_handle_cake"), (A, B))

    def test_a_shared_dish_stops_at_its_portions(self):
        self.give(A, ("two_slices", 1))
        for who in (A, B, C):
            self.g.truces.set_party(who, "p")
        self.g.kitchen.near = lambda a, b, m: True
        self.assertEqual(self.do(A, "meal.eat", "two_slices"), (A, B))

    def test_lamp_broth_gives_light(self):
        self.give(A, ("lamp_broth", 1), ("rib_bread", 1))
        self.assertFalse(self.g.kitchen.lit(A))
        self.do(A, "meal.eat", "lamp_broth")
        self.assertTrue(self.g.kitchen.lit(A))
        self.do(A, "meal.eat", "rib_bread")
        self.assertFalse(self.g.kitchen.lit(A))

    def test_no_new_dish_beats_the_old_ones(self):
        old = {"rib_bread", "field_ration", "warm_broth", "quay_stew", "keel_pie", "storm_tea", "vigil_feast"}
        best = {k: max(RULES.meals[i]["effects"].get(k, 0) for i in old) for k in ("hp", "armor", "speed", "power")}
        for m in RULES.meals.values():
            self.assertTrue(all(v <= best[k] for k, v in m["effects"].items()), m["id"])
            self.assertLessEqual(sum(m["effects"].values()), .09)
            self.assertTrue(m["effects"] or m.get("again"), m["id"])

    def test_every_recipe_can_be_made(self):
        found, stuck = check.obtainable(RULES)
        self.assertEqual(stuck, [])
        given = {i for i, r in RULES.items.items() if r["category"] in ("consumable", "feed", "ingredient", "resource", "material")} - found
        self.assertEqual(given, {"sela_dose"})                    # Soignerude la donne, elle-même

    def test_check_sees_an_ingredient_without_a_source(self):
        """Un prix de référence n'est pas une source : il faut que le port vende, ou que quelqu'un donne."""
        raw = copy.deepcopy(RULES.raw)
        raw["economy"]["shop"]["categories"].remove("ingredient")
        self.assertTrue(any("r_ash_loaf : recette impossible, il manque rib_flour" == p for p in check.problems(Rules(raw))))
        raw = copy.deepcopy(RULES.raw)
        for t in raw["loot_tables"]["records"]:
            t["rolls"] = [r for r in t["rolls"] if r["id"] != "pantry"]
        bad = check.problems(Rules(raw))
        for item_id in ("bell_honey", "lamp_petals"):
            self.assertTrue(any(item_id in p for p in bad), item_id)

    def test_the_port_sells_the_ordinary_larder_only(self):
        self.g.truces.enter(A, "orea_quay")
        self.w.grant(A, 50)
        self.do(A, "market.shop", "rib_flour", 3)
        self.assertEqual(self.have(A, "rib_flour"), 3)
        for item_id in ("bell_honey", "lamp_petals", "ore_fragment"):
            self.no(A, "market.shop", item_id, 1, text="pas")

    def test_no_recipe_makes_gold_at_the_counter(self):
        """Tout acheter au port puis revendre au comptoir perd toujours de l'or."""
        share, value = RULES.economy["supply"]["npc_buyback_max_fraction"], lambda i: RULES.items[i]["npc_reference_gold"]
        for r in RULES.recipes.values():
            if value(r["output_item"]) and all(value(x["item_id"]) for x in r["inputs"]):
                cost = sum(value(x["item_id"]) * x["qty"] for x in r["inputs"]) + r["fee_gold"]
                self.assertLess(share * value(r["output_item"]) * r["output_qty"], cost, r["id"])


if __name__ == "__main__":
    unittest.main()
