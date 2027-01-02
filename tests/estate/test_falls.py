"""Tomber : ce qui reste sur soi, ce qui reste à terre, qui peut le reprendre, et ce qu'une ruse ne donne pas."""
import copy
import unittest
from unittest import mock

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import REF, Rare
from tools.combat.bots import make
from tools.estate import check
from tools.estate.world import Refused, Rules

HOUSE = "dg_absent_house"
WILD, DUEL, TOWN = "silent_city", "suture_border", "orea_refuge"
SWORD, SEAL = "phoenix_saber", "rebirth_seal"
S = 1 / 3600


class FallBase(Rare):
    def setUp(self):
        super().setUp()
        self.f = self.g.falls
        self.f.near = lambda who, place, metres: True
        self.x.sheet = lambda who: make(REF, "blade", 14, "rare")
        for who in (A, B, C):
            self.g.truces.enter(who, TOWN)
            self.w.levels[who] = 14
        self.n_death = 0

    def go(self, zone, *who):
        for p in who or (A,):
            self.g.truces.enter(p, zone, confirmed=True)

    def die(self, who=A, spot=(3, 4)):
        self.n_death += 1
        return self.f.fallen("mort %d" % self.n_death, who, spot)

    def untie(self, who, bid, wait=8):
        self.do(who, "fall.reach", bid)
        self.w.advance(wait * S)
        return self.do(who, "fall.untie", bid)

    def have(self, who, item_id=SWORD):
        return self.w.count(who, item_id)


class FallTest(FallBase):
    def test_a_frontier_fall_leaves_the_bag_and_keeps_the_rest(self):
        self.give(A, SWORD, ("ore_fragment", 7))
        gold, level = self.w.gold[A], self.w.levels[A]
        self.go(WILD)
        out = self.die()
        self.assertEqual((out["wake"], out["sealed"], self.have(A), self.have(A, "ore_fragment")), (TOWN, False, 0, 0))
        self.assertEqual((self.w.gold[A], self.w.levels[A]), (gold, level))
        self.assertGreater(self.g.hunt.worn[A], 0)
        (bundle,) = self.f.of(A)
        self.assertEqual((bundle["place"], dict(bundle["goods"]), bundle["others"]), (("zone", WILD, (3, 4)), {SWORD: 1, "ore_fragment": 7}, False))
        self.assertEqual(self.w.audit(), [])
        self.untie(A, out["bundle"])
        self.assertEqual((self.have(A), self.have(A, "ore_fragment"), self.f.of(A), self.w.audit()), (1, 7, [], []))

    def test_nobody_else_can_take_it_in_a_frontier(self):
        self.give(A, SWORD)
        self.go(WILD, A, B)
        bid = self.die()["bundle"]
        self.no(B, "fall.reach", bid)
        self.no(B, "fall.untie", bid)

    def test_what_sleeps_in_a_coffer_is_safe(self):
        self.give(A, (SWORD, 2))
        box = self.do(A, "coffer.open", "me", "Coffre")
        self.do(A, "coffer.put", box, SWORD, 1)
        self.go(WILD)
        self.die()
        self.go(TOWN)
        self.do(A, "coffer.take", box, SWORD, 1)
        self.assertEqual(self.have(A), 1)

    def test_what_never_falls(self):
        starter = REF.starter_gear("blade")["weapon"]
        safe = [starter, starter + "_t2", "first_absent_house", "quay_map", next(i for i, r in RULES.items.items() if r["category"] == "mount_skin" and r["risk_policy"] != "carried_at_risk")]
        won = next(i for i, r in RULES.items.items() if r["category"] == "mount_skin" and r["risk_policy"] == "carried_at_risk")
        self.give(A, *safe, won)
        self.go(WILD)
        self.die()
        self.assertEqual([self.have(A, i) for i in safe], [1] * 5)       # la tenue du premier jour reste, même trempée
        self.assertEqual(self.have(A, won), 0)                     # une apparence gagnée en jeu se perd, décision du 30 décembre
        self.assertFalse(any(RULES.items[i]["risk_policy"] == "protected" and self.f.falls(i) for i in RULES.items))

    def test_beginners_lose_nothing_except_where_players_fight(self):
        self.give(A, SWORD)
        self.w.levels[A] = 7
        self.go(WILD)
        self.assertEqual((self.f.risk(A, WILD)["young"], self.f.risk(A, WILD)["loses"]), (True, False))
        self.assertIsNone(self.die()["bundle"])
        self.w.levels[A] = 8
        self.assertIsNotNone(self.die()["bundle"])
        self.w.levels[B] = 1
        self.give(B, SWORD)
        self.go(DUEL, B)
        self.assertIsNotNone(self.die(B)["bundle"])

    def test_no_loss_in_a_town_or_an_arena(self):
        self.give(A, SWORD)
        for zone in (TOWN, "echo_arena"):
            self.go(zone)
            self.assertIsNone(self.die()["bundle"])
        self.assertEqual(self.have(A), 1)

    def test_the_seal_breaks_once_and_only_when_it_saves_something(self):
        self.give(A, (SEAL, 1))
        self.go(WILD)
        self.assertEqual(self.f.carried(A), ((SEAL, 1),))
        self.give(A, SWORD, (SEAL, 1))
        for left in (1, 0):
            self.assertEqual((self.die()["sealed"], self.have(A), self.have(A, SEAL)), (True, 1, left))
        self.assertEqual((self.die()["sealed"], self.have(A)), (False, 0))

    def test_the_same_death_counts_once(self):
        self.give(A, SWORD, (SEAL, 1))
        self.go(WILD)
        first = self.f.fallen("m", A, (0, 0))
        self.assertEqual(self.f.fallen("m", A, (0, 0)), first)
        self.assertEqual((self.have(A), len(self.f.bundles)), (1, 0))
        for bad in ("", 3, None, "x" * 81):
            with self.assertRaises(Refused):
                self.f.fallen(bad, A, (0, 0))
        self.w.advance(25)
        self.f.sweep()
        self.assertEqual(self.f.seen, {})

    def test_a_second_fall_keeps_the_first_bundle_and_a_fourth_loses_it(self):
        self.go(WILD)
        ids = []
        for _ in range(4):
            self.give(A, SWORD)
            ids.append(self.die()["bundle"])
        self.assertEqual([b["id"] for b in self.f.of(A)], ids[1:])
        self.assertEqual((self.w.made[SWORD], self.w.audit()), (3, []))
        self.no(A, "fall.reach", ids[0])

    def test_the_number_of_bundles_is_a_setting(self):
        self.go(WILD)
        for most in (1, 4, 5):
            with self.subTest(most=most):
                for k in list(self.f.bundles):
                    self.w.apply(self.f._gone, k)
                seen = []
                with mock.patch.dict(self.f.r, open_max=most):
                    for _ in range(7):
                        self.give(A, SWORD)
                        self.die()
                        seen.append(len(self.f.of(A)))
                self.assertEqual(seen, [min(n, most) for n in range(1, 8)])

    def test_malformed_numbers_zones_and_calls(self):
        self.go(WILD)
        for bad in (None, 3, "", "m" * 81, ["a"]):
            with self.assertRaises(Refused):
                self.f.fallen(bad, A, (0, 0))
        with self.assertRaises(Refused):
            self.f.risk(A, "nulle part")
        self.assertEqual(self.f.seen, {})

    def test_the_hour_and_a_departure_tidy_the_bundles(self):
        self.give(A, SWORD)
        self.go(WILD)
        bid = self.die()["bundle"]
        self.do(A, "fall.reach", bid)
        self.g.absent(A)
        self.w.advance(9 * S)
        self.no(A, "fall.untie", bid)                      # partir du jeu lâche le nœud
        self.w.advance(73)
        self.g.hourly()
        self.assertEqual(self.f.bundles, {})

    def test_time_runs_out(self):
        self.give(A, SWORD, "heart_orea")
        self.go(WILD)
        bid = self.die()["bundle"]
        self.w.advance(71.9)
        self.f.sweep()
        self.assertIn(bid, self.f.bundles)
        self.w.advance(.2)
        self.no(A, "fall.reach", bid)                      # avant même le rangement
        self.assertEqual(self.f.of(A), [])
        self.f.sweep()
        self.assertEqual((self.have(A), self.have(A, "heart_orea"), self.f.bundles, self.w.audit()), (0, 1, {}, []))

    def test_untying_takes_time_and_a_blow_stops_it(self):
        self.give(A, SWORD)
        self.go(WILD)
        bid = self.die()["bundle"]
        self.no(A, "fall.untie", bid)
        self.do(A, "fall.reach", bid)
        self.w.advance(7 * S)
        self.no(A, "fall.untie", bid)
        self.g.truces.struck(None, A)
        self.w.advance(2 * S)
        self.no(A, "fall.untie", bid)
        self.no(A, "fall.reach", bid)
        self.w.advance(10 * S)
        self.do(A, "fall.reach", bid)
        self.f.stirred(A)
        self.w.advance(9 * S)
        self.no(A, "fall.untie", bid)
        self.untie(A, bid)

    def test_one_must_be_there(self):
        self.give(A, SWORD)
        self.go(WILD)
        bid = self.die()["bundle"]
        asked = []
        self.f.near = lambda *a: asked.append(a) or False
        self.no(A, "fall.reach", bid)
        self.assertEqual(asked, [(A, ("zone", WILD, (3, 4)), 3)])
        self.f.near = lambda *a: True
        self.do(A, "fall.reach", bid)
        self.w.advance(9 * S)
        self.go("ash_ravine")
        self.no(A, "fall.untie", bid)

    def test_a_crash_or_a_refusal_changes_nothing(self):
        self.give(A, SWORD)
        self.go(WILD)
        before, move = self.photo(), self.w.move
        self.w.move = lambda s, t, i, q, why: move(s, t, i, q, why) if t is None or not t.startswith("k:") else self.fail_now()
        with self.assertRaises(RuntimeError):
            self.die()
        self.w.move = move
        self.assertEqual(self.photo(), before)

    def fail_now(self):
        raise RuntimeError("coupure")


    def test_a_thing_tied_to_a_person_stays(self):
        row = RULES.items[SWORD]
        self.assertTrue(self.f.falls(SWORD))
        for change in ({"tradable": False}, {"risk_policy": "protected"}):
            with mock.patch.dict(row, change):
                self.assertFalse(self.f.falls(SWORD))

    def test_one_wakes_at_the_last_refuge(self):
        self.give(A, SWORD)
        self.g.truces.enter(A, "halmyre")
        self.go(WILD)
        self.assertEqual(self.die()["wake"], self.g.belt.refuge[A])
        self.assertNotEqual(self.g.belt.refuge[A], TOWN)
        self.assertEqual(self.f.fallen("mort 1", A, 0)["wake"], self.g.belt.refuge[A])
        self.f.sweep()                                     # la même mort, redite une heure plus tard, ne reprend toujours rien
        self.give(A, SWORD)
        self.w.advance(1)
        self.f.sweep()
        self.f.fallen("mort 1", A, 0)
        self.assertEqual(self.have(A), 1)

    def test_from_another_zone_or_from_a_dungeon_one_cannot_reach(self):
        self.give(A, SWORD)
        self.go(WILD)
        bid = self.die()["bundle"]
        self.go("ash_ravine")
        self.no(A, "fall.reach", bid)
        self.go(WILD)
        self.do(A, "dungeon.enter", HOUSE, False)
        self.no(A, "fall.reach", bid)


class DuelTest(FallBase):
    def test_the_first_to_untie_takes_everything(self):
        self.give(A, SWORD, ("ore_fragment", 5))
        self.go(DUEL, A, B, C)
        out = self.die()
        self.assertTrue(self.f.of(A)[0]["others"])
        for who in (B, C):
            self.do(who, "fall.reach", out["bundle"])
        self.w.advance(9 * S)
        self.do(C, "fall.untie", out["bundle"])
        self.no(B, "fall.untie", out["bundle"])
        self.assertEqual((self.have(C), self.have(C, "ore_fragment"), self.have(A), self.w.audit()), (1, 5, 0, []))

    def test_what_a_friend_picks_up_again_and_again_can_be_seen(self):
        dear = next(i for i, r in RULES.items.items() if r["rarity"] == "legendary" and r["category"] == "weapon")
        self.go(DUEL, A, B)
        for _ in range(2):
            self.assertEqual(self.g.bank.signals(), [])
            self.give(A, dear)
            self.untie(B, self.die()["bundle"])
        self.assertIn({"who": B, "why": ["one_way_barter"]}, self.g.bank.signals())

    def test_taking_back_your_own_is_no_gift(self):
        dear = next(i for i, r in RULES.items.items() if r["rarity"] == "legendary" and r["category"] == "weapon")
        self.go(DUEL)
        self.give(A, dear)
        for _ in range(3):
            self.untie(A, self.die()["bundle"])
        self.assertEqual(self.g.bank.signals(), [])

    def test_it_waits_a_day_there(self):
        self.give(A, SWORD)
        self.go(DUEL, A, B)
        bid = self.die()["bundle"]
        self.w.advance(24)
        self.no(B, "fall.reach", bid)

    def test_leaving_the_game_does_not_leave_the_fight(self):
        self.go(DUEL, A, B)
        self.assertEqual(self.g.absent(A), 0)
        self.g.truces.struck(B, A)
        self.assertAlmostEqual(self.g.absent(A), 20 * S)
        self.w.advance(15 * S)
        self.assertAlmostEqual(self.g.absent(A), 5 * S)
        self.w.advance(6 * S)
        self.assertEqual(self.g.absent(A), 0)
        self.go(TOWN)
        self.g.truces.struck(None, A)
        self.assertEqual(self.g.absent(A), 0)

    def test_the_warning_says_what_is_at_stake(self):
        self.give(A, SWORD, SEAL)
        risk = self.f.risk(A, DUEL)
        self.assertEqual((risk["loses"], risk["others"], risk["keep_h"], risk["seals"], risk["young"]), (True, True, 24, 1, False))
        self.assertEqual(risk["worth"], self.g.barter.worth(self.f.carried(A)))
        self.assertGreater(risk["worth"], 0)
        self.assertEqual((self.f.risk(A, TOWN)["loses"], self.f.risk(A, TOWN)["goods"]), (False, ()))


class OutfitTest(FallBase):
    """Une tenue gagnée tombe avec le reste. Elle revient à son propriétaire, ou se perd ; elle ne change jamais de personne."""
    def setUp(self):
        super().setUp()
        self.on, self.calls = {A: "tenue"}, []
        test = self

        class Outfits:
            worn = staticmethod(lambda who: test.on.get(who))
            fall = staticmethod(lambda who: test.on.pop(who, None))
            recover = staticmethod(lambda who, outfit: test.calls.append(("recover", who, outfit)))
            lose = staticmethod(lambda who, outfit: test.calls.append(("lose", who, outfit)))
        self.f.outfits = Outfits

    def test_alone_it_is_enough_for_a_bundle(self):
        self.go(WILD)
        self.assertEqual((self.f.risk(A, WILD)["loses"], self.f.risk(A, WILD)["outfit"], self.f.risk(A, TOWN)["outfit"]), (True, "tenue", None))
        bid = self.die()["bundle"]
        self.assertEqual((self.f.of(A)[0]["outfit"], self.on), ("tenue", {}))
        self.untie(A, bid)
        self.assertEqual(self.calls, [("recover", A, "tenue")])

    def test_another_hand_or_time_loses_it(self):
        self.go(DUEL, A, B)
        self.untie(B, self.die()["bundle"])
        self.assertEqual(self.calls, [("lose", A, "tenue")])
        self.on[A] = "autre"
        self.die()
        self.w.advance(25)
        self.f.sweep()
        self.assertEqual(self.calls[1:], [("lose", A, "autre")])

    def test_safe_places_and_the_seal_keep_it(self):
        self.go(TOWN)
        self.die()
        self.go(WILD)
        self.give(A, SEAL)
        self.assertTrue(self.die()["sealed"])
        self.assertEqual((self.on, self.calls), ({A: "tenue"}, []))


class WardrobeTest(FallBase):
    """Les mêmes chutes avec la vraie armoire : ce que tient le baluchon et ce que dit l'armoire vont toujours ensemble."""
    OUTFIT = "outfit_thousand"

    def setUp(self):
        super().setUp()
        self.o = self.g.outfits
        self.w.within(self.o._give, A, self.OUTFIT)
        self.do(A, "outfit.wear", self.OUTFIT, "inside")

    def where(self):
        """Ce que porte A, l'état de sa tenue, et à qui sont les tenues que tiennent les baluchons."""
        return self.o.worn(A), self.o.state(A, self.OUTFIT), [(b["owner"], b["outfit"]) for b in self.f.bundles.values()]

    def test_ones_own_bundle_gives_it_back_whole(self):
        self.go(WILD)
        bid = self.die()["bundle"]
        self.assertEqual(self.where(), (None, "fallen", [(A, self.OUTFIT)]))
        self.no(A, "outfit.wear", self.OUTFIT, "inside")
        self.untie(A, bid)
        self.assertEqual(self.where(), (None, None, []))
        self.w.advance(1)
        self.do(A, "outfit.wear", self.OUTFIT, "inside")
        self.assertEqual(self.where(), (self.OUTFIT, None, []))

    def test_another_hand_leaves_it_to_be_sewn_and_wins_nothing(self):
        self.go(DUEL, A, B)
        self.untie(B, self.die()["bundle"])
        self.assertEqual(self.where(), (None, "lost", []))
        self.assertEqual([who for who, outfit in self.o.owned], [A])

    def test_time_leaves_it_to_be_sewn(self):
        self.go(WILD)
        self.die()
        self.w.advance(RULES.falls["fall"]["zones"]["frontier_pve"]["keep_h"] + 1)
        self.f.sweep()
        self.assertEqual(self.where(), (None, "lost", []))

    def test_a_seal_keeps_it_on(self):
        self.go(WILD)
        self.give(A, SEAL)
        self.assertTrue(self.die()["sealed"])
        self.assertEqual(self.where(), (self.OUTFIT, None, []))


class HookTest(FallBase):
    """Les deux accroches de l'expérience : une fois par victoire, et tout revient si la suite échoue."""
    def test_a_creature_counts_once(self):
        seen = []
        self.g.hunt.beaten = lambda who, creature_id: seen.append((who, creature_id))
        for _ in range(2):
            self.w.apply(self.g.hunt.slain, A, "blade", "ash_guard", "camp 1")
        self.assertEqual(seen, [(A, "ash_guard")])

    def test_the_age_and_the_look_change_the_pay(self):
        slain = lambda n, **kw: self.w.apply(self.g.hunt.slain, A, "blade", kw.get("creature", "ash_maw"), n, None, kw.get("variant", "base"), kw.get("age", "adult"))
        gold = {}
        for age in ("young", "adult", "doyen"):
            self.w.advance(24 * 7)                         # la bourse se remplit : on repart à neuf
            self.w.apply(self.g.hunt.served, A)
            gold[age] = sum(slain("%s %d" % (age, i), age=age)[0] for i in range(2))
        self.assertTrue(gold["young"] < gold["adult"] < gold["doyen"], gold)
        for wrong in ({"age": "?"}, {"variant": "?"}, {"age": None}, {"creature": "oath_clerk", "age": "doyen"}):
            with self.assertRaises(Refused):
                slain("faux", **wrong)

    def test_a_dungeon_ends_once_or_not_at_all(self):
        self.go(WILD)
        rid = self.do(A, "dungeon.enter", HOUSE, False)
        run, seen = self.x.runs[rid], []
        self.x.ended = lambda r: seen.append((r.id, r.over, set(r.present), r.defeats, HOUSE in self.x.cleared.get(A, ())))
        while run.index < len(run.rooms) - 1:
            self.w.apply(self.x.settle, rid, self.w.apply(self.x.begin, rid, True)["fight"], True, 60, {})
        self.assertEqual(seen, [])
        plain = lambda: [{k: v for k, v in x.items() if v != 0} if type(x) is dict else x for x in self.photo()]     # un compteur revenu à zéro n'est pas un reste
        got, before = self.w.apply(self.x.begin, rid, True), plain()
        keep, self.x.ended = self.x.ended, lambda r: 1 / 0
        with self.assertRaises(ZeroDivisionError):
            self.w.apply(self.x.settle, rid, got["fight"], True, 60, {})
        self.assertEqual(plain(), before)
        self.x.ended = keep
        self.w.apply(self.x.settle, rid, got["fight"], True, 60, {})
        self.assertEqual(seen, [(rid, "cleared", {A}, 0, True)])


class TallyTest(FallBase):
    """Ce qu'une expédition sait de ses chutes et de ses fioles : exact, ou rien."""
    def setUp(self):
        super().setUp()
        self.go(WILD)
        self.rid = self.do(A, "dungeon.enter", HOUSE, False)
        self.run_ = self.x.runs[self.rid]

    def outside(self, **k):
        got = self.w.apply(self.x.begin, self.rid, True)
        return self.w.apply(lambda: self.x.settle(self.rid, got["fight"], True, 60, {}, **k))

    def test_the_engine_counts_falls_and_drinks(self):
        for n in (1, 2):                                          # une défaite, puis une autre : cela s'additionne
            f = self.w.apply(self.x.begin, self.rid)
            me = next(f.units[u] for u in self.run_.uids)
            me.hp = 1
            self.assertTrue(f.potion(me.uid)[0])                  # l'Infusion gratuite compte aussi
            f._die(me, None)
            f._die(me, None)                                      # déjà à terre
            f._raise(me, me, .5)
            f._die(me, None)
            self.w.apply(self.x.settle, self.rid)
            self.assertEqual((self.run_.fallen, self.run_.drunk), ({A: 2 * n}, {A: n}))

    def test_a_zone_server_says_it_or_nobody_knows(self):
        self.outside(tally={A: [1, 2]})
        self.outside(tally={A: [0, 1]})
        self.assertEqual((self.run_.fallen, self.run_.drunk), ({A: 1}, {A: 3}))
        self.outside()
        self.outside(tally={A: [0, 0]})                           # une seule salle sans réponse, et le compte est perdu
        self.assertEqual((self.run_.fallen, self.run_.drunk), (None, None))

    def test_a_wrong_tally_is_refused_whole(self):
        for bad in ({}, {B: [0, 0]}, {A: [0, 0], B: [0, 0]}, {A: [0]}, {A: [-1, 0]}, {A: [0, 1.0]}, {A: [True, 0]}, {A: [0, 10000]}, [A], {A: "00"}):
            with self.assertRaises(Refused):
                self.outside(tally=bad)
            self.run_.fight = None
        self.assertEqual((self.run_.index, self.run_.fallen), (0, {}))
        self.w.grant(A, 0, [("thaw_drops", 1)])
        self.do(A, "belt.pick", "remedy", "thaw_drops")
        got = self.w.apply(self.x.begin, self.rid, True)
        with self.assertRaises(Refused):                          # un objet bu, mais aucune fiole au compte
            self.w.apply(self.x.settle, self.rid, got["fight"], True, 60, {A: ["thaw_drops"]}, {A: [0, 0]})
        self.w.apply(self.x.settle, self.rid, got["fight"], True, 60, {A: ["thaw_drops"]}, {A: [0, 1]})

    def test_the_length_of_the_fights_is_exact_or_unknown(self):
        def fight(won, seconds):
            got = self.w.apply(self.x.begin, self.rid, True)
            return self.w.apply(self.x.settle, self.rid, got["fight"], won, seconds, {})
        fight(True, 40)
        fight(False, 25.5)                                        # une défaite a duré, elle aussi
        self.assertEqual((self.run_.fought, self.run_.defeats), (65.5, 1))
        got = self.w.apply(self.x.begin, self.rid, True)
        for bad in (-1, 86400, "60", None):                       # une issue refusée ne compte pas
            with self.assertRaises(Refused):
                self.w.apply(self.x.settle, self.rid, got["fight"], True, bad, {})
        self.assertEqual(self.run_.fought, 65.5)
        self.w.apply(self.x.broken, self.rid, got["fight"])       # une panne, et personne ne le sait plus jusqu'à la sortie
        self.assertIsNone(self.run_.fought)
        fight(True, 30)
        self.assertIsNone(self.run_.fought)
        self.do(A, "dungeon.leave")
        self.assertEqual(self.x.runs[self.do(A, "dungeon.enter", HOUSE, False)].fought, 0)

    def test_a_fight_counts_as_soon_as_it_begins(self):
        """Fuir ou perdre le serveur ne l'efface pas : on sait toujours si quelqu'un s'est déjà battu ici."""
        self.assertEqual(self.run_.begun, 0)
        self.outside()
        got = self.w.apply(self.x.begin, self.rid, True)
        with self.assertRaises(Refused):                          # déjà un combat en cours
            self.w.apply(self.x.begin, self.rid, True)
        self.assertEqual(self.run_.begun, 2)
        self.w.apply(self.x.broken, self.rid, got["fight"])
        self.w.apply(self.x.begin, self.rid)
        self.g.truces.enter(A, "orea_refuge")
        self.assertEqual((self.run_.begun, self.run_.over, self.run_.index), (3, "left", 1))

    def test_the_engine_clock_is_the_length_of_the_fight(self):
        f = self.w.apply(self.x.begin, self.rid)
        for _ in range(50):
            f.step()
        for u in self.run_.uids:
            f.units[u].hp, f.units[u].alive = 0, False
        self.w.apply(self.x.settle, self.rid)
        self.assertEqual(self.run_.fought, f.now)
        self.assertGreater(f.now, 2)

    def test_who_leaves_during_the_fight_does_not_hold_the_others(self):
        self.do(A, "dungeon.leave")
        self.go(WILD, B)
        for who in (A, B):
            self.g.truces.set_party(who, "g")
        for tally, fallen in (({A: [0, 1], B: [2, 1]}, {A: 0, B: 2}), ({A: [0, 1]}, {A: 0}), (None, None)):
            with self.subTest(tally=tally):
                self.go(WILD, A, B)
                for who in (A, B):
                    self.give(who, "thaw_drops")
                    self.do(who, "belt.pick", "remedy", "thaw_drops")
                self.do(B, "dungeon.ready", HOUSE)
                rid = self.do(A, "dungeon.enter", HOUSE, False)
                got = self.w.apply(self.x.begin, rid, True)
                self.assertEqual(set(got["belts"]), {A, B})
                self.go(TOWN, B)
                end = lambda drunk, tally: self.w.apply(self.x.settle, rid, got["fight"], True, 60, drunk, tally)
                for bad in ({C: []}, {A: ["rien"]}, {B: 3}):
                    with self.assertRaises(Refused):
                        end(bad, tally)
                with self.assertRaises(Refused):
                    end({}, {A: [0, 1], C: [0, 0]})
                with self.assertRaises(Refused):
                    end({}, {B: [0, 1]})
                end({B: ["thaw_drops"]}, tally)
                run = self.x.runs[rid]
                self.assertEqual((run.fight, run.index, run.fallen, self.w.audit()), (None, 1, fallen, []))
                self.do(A, "dungeon.leave")

    def test_the_run_can_change_how_strong_we_are(self):
        self.x.temper = lambda run, stats: {**stats, "hp": 7} if run is self.run_ else stats
        f = self.w.apply(self.x.begin, self.rid)
        self.assertEqual([f.units[u].hp_max for u in self.run_.uids], [7])
        self.w.apply(self.x.broken, self.rid)
        got = self.w.apply(self.x.begin, self.rid, True)           # un serveur de zone reçoit les mêmes fiches, et le serment à rendre
        self.assertEqual(([s["hp"] for s in got["sheets"].values()], got["oath"]), ([7], None))


class BrokenTest(FallBase):
    """Un serveur de zone s'arrête en plein combat : personne ne perd rien, et personne n'y gagne."""
    def setUp(self):
        super().setUp()
        self.go(WILD)
        self.w.grant(A, 0, [("thaw_drops", 1)])
        self.do(A, "belt.pick", "remedy", "thaw_drops")
        self.rid = self.do(A, "dungeon.enter", HOUSE, False)
        self.run_ = self.x.runs[self.rid]

    def test_the_belt_comes_back_and_the_room_is_played_again(self):
        for outside in (True, False):
            before = (self.run_.index, self.run_.defeats, dict(self.x.failures), dict(self.w.gold))
            got = self.w.apply(self.x.begin, self.rid, outside)
            self.assertEqual(self.w.count(A, "thaw_drops"), 0)
            lost = got["fight"] if outside else None
            if outside:
                with self.assertRaises(Refused):
                    self.w.apply(self.x.broken, self.rid, "f:other")
            self.w.apply(self.x.broken, self.rid, lost)
            self.assertEqual(self.w.count(A, "thaw_drops"), 1)
            self.assertEqual((self.run_.index, self.run_.defeats, dict(self.x.failures), dict(self.w.gold)), before)
            self.assertIsNone(self.run_.fallen)                   # ce qui s'y est passé, personne ne le sait
            for call, args in ((self.x.broken, (self.rid, lost)), (self.x.settle, (self.rid, lost, True, 60, {}))):       # une seule fois, et le serveur qui revient n'a plus la parole
                with self.assertRaises(Refused):
                    self.w.apply(call, *args)
        self.assertEqual(self.w.audit(), [])
        self.do(A, "dungeon.leave")                               # on peut repartir


class OathTest(FallBase):
    """Un serment ne lie que ceux qui ont dit oui à celui-là."""
    def setUp(self):
        super().setUp()
        self.go(WILD, A, B, C)
        for p in (A, B, C):
            self.g.truces.set_party(p, "g")

    def test_nobody_swears_what_the_door_does_not_offer(self):
        self.assertEqual(self.x.omen(A, HOUSE)["oaths"], ())
        self.no(B, "dungeon.ready", HOUSE, "dry", text="Personne ne peut jurer cela ici")
        self.no(A, "dungeon.enter", HOUSE, False, "dry", text="Personne ne peut jurer cela ici")
        self.x.oaths = lambda dungeon_id: ("dry",) if dungeon_id == HOUSE else ()
        self.no(B, "dungeon.ready", HOUSE, "alone", text="Personne ne peut jurer cela ici")
        self.no(B, "dungeon.ready", "dg_oath_registry", "dry", text="Personne ne peut jurer cela ici")
        self.no(A, "dungeon.enter", HOUSE, True, "dry", text="Personne ne peut jurer cela ici")       # pas en mode récit

    def test_everyone_swears_the_same_thing(self):
        self.x.oaths = lambda dungeon_id: ("dry", "whole")
        self.do(B, "dungeon.ready", HOUSE, "dry")
        for said in ((), ("whole",)):
            self.do(C, "dungeon.ready", HOUSE, *said)
            for oath in ((), ("dry",), ("whole",)):
                self.no(A, "dungeon.enter", HOUSE, False, *oath, text="Le groupe n’a pas juré la même chose")
        self.do(C, "dungeon.ready", HOUSE, "dry")
        self.assertEqual([p["oath"] for p in self.x.omen(A, HOUSE)["party"]], [None, "dry", "dry"])
        for oath in ((), ("whole",)):                             # on ne change pas le serment des autres, et on ne l'enlève pas
            self.no(A, "dungeon.enter", HOUSE, False, *oath, text="Le groupe n’a pas juré la même chose")
        self.assertEqual(self.x.runs[self.do(A, "dungeon.enter", HOUSE, False, "dry")].oath, "dry")

    def test_an_old_word_is_worth_nothing(self):
        self.x.oaths = lambda dungeon_id: ("dry",)
        self.do(B, "dungeon.ready", HOUSE, "dry")
        self.do(C, "dungeon.ready", HOUSE, "dry")
        self.w.advance(5 / 60)
        self.assertEqual([p["oath"] for p in self.x.omen(A, HOUSE)["party"]], [None] * 3)
        self.no(A, "dungeon.enter", HOUSE, False, "dry", text="Chaque personne du groupe doit se dire prête")

    def test_without_an_oath_nothing_changes(self):
        for p in (B, C):
            self.do(p, "dungeon.ready", HOUSE)
        self.assertIsNone(self.x.runs[self.do(A, "dungeon.enter", HOUSE, False)].oath)


class DungeonFallTest(FallBase):
    def setUp(self):
        super().setUp()
        self.go(WILD, A, B, C)

    def enter(self, *team, story=False):
        for p in team:
            self.g.truces.set_party(p, "g" if len(team) > 1 else None)
        for p in team[1:]:
            self.do(p, "dungeon.ready", HOUSE)
        return self.do(team[0], "dungeon.enter", HOUSE, story)

    def fight(self, rid, won):
        got = self.w.apply(self.x.begin, rid, True)
        self.w.advance(60 * S)
        return self.w.apply(self.x.settle, rid, got["fight"], won, 60, {})

    def test_three_defeats_and_the_dungeon_throws_you_out(self):
        self.give(A, SWORD)
        self.give(B, SWORD)
        rid = self.enter(A, B)
        self.fight(rid, True)
        for left in (2, 1):
            self.fight(rid, False)
            self.assertEqual((self.have(A), self.x.runs[rid].over, self.x.runs[rid].defeats), (1, None, 3 - left))
        while self.x.runs[rid].index < 1:                  # reprise au point de passage : on refait la première salle
            self.fight(rid, True)
        self.fight(rid, False)
        self.assertEqual((self.x.runs[rid].over, self.x.inside, self.have(A), self.have(B)), ("lost", {}, 0, 0))
        self.assertEqual([b["place"] for b in self.f.of(A)], [("room", HOUSE, 1)])
        with self.assertRaises(Refused):
            self.w.apply(self.x.begin, rid)
        self.assertEqual(self.w.audit(), [])

    def test_a_defeat_goes_back_to_the_last_checkpoint(self):
        rid = self.enter(A)
        run = self.x.runs[rid]
        run.rooms = [{**r, "checkpoint": n == 1} for n, r in enumerate(run.rooms)]
        for _ in range(2):
            self.fight(rid, True)
        self.assertEqual(run.index, 2)
        self.fight(rid, False)
        self.assertEqual(run.index, 1)

    def lost(self, room=1):
        self.give(A, SWORD)
        rid = self.enter(A)
        for _ in range(3):
            while self.x.runs[rid].index < room:
                self.fight(rid, True)
            self.fight(rid, False)
        return self.f.of(A)[0]["id"]

    def test_one_must_walk_back_to_the_room(self):
        bid = self.lost()
        self.no(A, "fall.reach", bid)                      # devant la porte, on ne ramasse rien
        rid = self.enter(A)
        self.no(A, "fall.reach", bid)
        self.fight(rid, True)
        self.untie(A, bid)
        self.assertEqual(self.have(A), 1)

    def test_the_same_room_of_another_dungeon_is_not_the_place(self):
        bid = self.lost(0)
        self.w.apply(self.w.assign, self.f.bundles, bid, {**self.f.bundles[bid], "place": ("room", "dg_dead_beacon", 0)})
        self.enter(A)
        self.no(A, "fall.reach", bid)

    def test_inside_a_dungeon_it_stays_yours_even_where_players_fight(self):
        self.give(A, SWORD)
        self.w.apply(self.f.defeated, [A], "dg_halmyre_gate", DUEL, 0)
        self.assertFalse(self.f.of(A)[0]["others"])

    def test_not_during_the_next_fight(self):
        bid = self.lost(0)
        rid = self.enter(A)
        self.do(A, "fall.reach", bid)
        self.w.advance(9 * S)
        self.w.apply(self.x.begin, rid, True)
        self.no(A, "fall.untie", bid)

    def test_leaving_in_time_keeps_everything(self):
        self.give(A, SWORD)
        rid = self.enter(A)
        self.fight(rid, False)
        self.fight(rid, False)
        self.do(A, "dungeon.leave")
        self.assertEqual((self.have(A), self.f.bundles), (1, {}))

    def test_running_away_in_the_middle_of_a_fight_is_a_fall(self):
        self.give(A, SWORD)
        self.give(B, SWORD)
        rid = self.enter(A, B)
        self.w.apply(self.x.begin, rid, True)
        self.go("amber_paths", B)
        self.assertEqual((self.have(A), self.have(B)), (1, 0))
        self.assertEqual(self.f.of(B)[0]["place"], ("room", HOUSE, 0))

    def test_the_story_mode_takes_nothing(self):
        self.give(A, SWORD)
        self.w.now += 1
        self.x.failures[(A, HOUSE)] = 9
        rid = self.enter(A, story=True)
        for _ in range(5):
            self.fight(rid, False)
        self.assertEqual((self.have(A), self.x.runs[rid].over), (1, None))

    def test_the_belt_falls_with_the_rest(self):
        self.give(A, "shell_brew")
        self.do(A, "belt.pick", "flask", "shell_brew")
        rid = self.enter(A)
        for _ in range(3):
            self.fight(rid, False)
        self.assertEqual((dict(self.f.of(A)[0]["goods"]), self.w.audit()), ({"shell_brew": 1}, []))

    def test_the_server_never_calls_the_wrong_door(self):
        self.enter(A)
        with self.assertRaises(Refused):
            self.die()

    def test_the_door_tells_the_stakes(self):
        self.give(A, SWORD)
        omen = self.x.omen(A, HOUSE)
        self.assertEqual((omen["breaths"], omen["risk"]["loses"], omen["warning"]), (3, True, REF.raw["dungeons"]["danger"][omen["danger"]]))

    def test_one_can_take_back_a_yes(self):
        self.g.truces.set_party(A, "g")
        self.g.truces.set_party(B, "g")
        self.do(B, "dungeon.ready", HOUSE)
        self.do(B, "dungeon.unready")
        self.no(A, "dungeon.enter", HOUSE, False)


class FlareTest(FallBase):
    def setUp(self):
        super().setUp()
        self.s = self.g.flares
        self.go(WILD)
        self.give(A, ("distress_flare", 2), ("sun_flare", 2))

    def fire(self, item="sun_flare", who=A):
        return self.do(who, "flare.fire", item, HOUSE)

    def test_a_call_needs_a_real_flare_and_a_real_dungeon(self):
        self.no(A, "flare.fire", SWORD, HOUSE, text="mal formée")
        self.no(A, "flare.fire", "sun_flare", "dg_nowhere", text="mal formée")
        self.go(WILD, B)
        self.no(B, "flare.fire", "sun_flare", HOUSE, text="Tu n’en as pas")

    def test_a_call_answered_makes_a_group(self):
        qid = self.fire()
        self.assertEqual(self.have(A, "sun_flare"), 1)
        (seen,) = self.s.sky(B)
        self.assertEqual((seen["id"], seen["who"], seen["dungeon"], seen["size"], seen["seats"], seen["carries"], seen["paid"], seen["led"]), (qid, A, HOUSE, 1, 3, True, True, 0))
        self.assertEqual((seen["danger"], seen["missing"]), self.x.danger(HOUSE, [A]))
        self.no(A, "flare.welcome", B)
        self.do(B, "flare.answer", qid)
        self.no(B, "flare.come")
        party = self.do(A, "flare.welcome", B)
        self.assertEqual((self.g.truces.party_of[A], self.g.truces.party_of[B]), (party, party))
        self.assertEqual((self.do(B, "flare.come"), self.w.audit(), self.w.count("q:" + qid, "sun_flare")), (WILD, [], 0))
        self.no(B, "flare.come")                           # une fois par demi-heure
        self.go(WILD, B)
        self.do(B, "dungeon.ready", HOUSE)
        rid = self.do(A, "dungeon.enter", HOUSE, False)
        self.assertEqual((set(self.x.runs[rid].members), self.s.calls, self.s.by, self.s.said), ({A, B}, {}, {}, {}))

    def test_the_small_flare_shows_the_way_and_carries_nobody(self):
        qid = self.fire("distress_flare")
        self.assertFalse(self.s.sky(B)[0]["carries"])
        self.go("star_ridge", C)
        self.assertEqual(self.s.sky(C), [])
        self.no(C, "flare.answer", qid)
        self.do(B, "flare.answer", qid)
        self.do(A, "flare.welcome", B)
        self.no(B, "flare.come")

    def test_unanswered_it_falls_back_in_the_hand(self):
        self.fire()
        self.w.advance(21 / 60)
        self.assertEqual(self.s.sky(B), [])
        self.s.sweep()
        self.assertEqual((self.have(A, "sun_flare"), self.s.calls, self.w.audit()), (2, {}, []))
        self.no(A, "flare.fire", "sun_flare", HOUSE)       # le ciel doit se vider
        self.w.advance(.2)
        self.fire()

    def test_a_used_flare_never_comes_back(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.do(A, "flare.welcome", B)
        self.do(A, "flare.douse")
        self.assertEqual((self.have(A, "sun_flare"), self.w.made["sun_flare"]), (1, 1))

    def test_never_as_a_bait_where_players_fight(self):
        self.give(B, "sun_flare")
        self.go("halmyre_roofs", B)
        with self.assertRaises(Refused) as e:
            self.do(B, "flare.fire", "sun_flare", "dg_halmyre_gate")
        self.assertIn("entre joueurs", str(e.exception))
        qid = self.fire()
        self.do(B, "flare.answer", qid)                    # on peut répondre, mais pas s'enfuir par la lumière
        self.do(A, "flare.welcome", B)
        self.no(B, "flare.come")
        self.go(TOWN, B)
        self.g.truces.struck(None, B)
        self.no(B, "flare.come")

    def test_the_call_ends_when_the_caller_leaves(self):
        for way in (lambda: self.go(TOWN), lambda: self.g.absent(A)):
            self.go(WILD)
            self.fire()
            way()
            self.assertEqual((self.s.calls, self.have(A, "sun_flare")), ({}, 2))
            self.w.advance(1)

    def test_where_and_what(self):
        self.no(A, "flare.fire", "sun_flare", "dg_dead_beacon")
        self.no(A, "flare.fire", "ore_fragment", HOUSE)
        self.no(B, "flare.fire", "sun_flare", HOUSE)
        self.go(WILD, B)
        self.no(B, "flare.fire", "sun_flare", HOUSE)       # pas de fusée dans son sac
        self.g.truces.struck(None, A)
        self.no(A, "flare.fire", "sun_flare", HOUSE)

    def test_one_call_a_group_and_no_room_no_call(self):
        self.go(WILD, B)
        self.give(B, "sun_flare")
        for p in (A, B):
            self.g.truces.set_party(p, "g")
        self.fire()
        self.no(B, "flare.fire", "sun_flare", HOUSE)
        self.do(A, "flare.douse")
        self.w.advance(1)
        for p in ("c:dan", "c:eve"):
            self.w.levels[p] = 14
            self.g.truces.set_party(p, "g")
        self.no(A, "flare.fire", "sun_flare", HOUSE)

    def test_blocked_people_see_nothing(self):
        qid = self.fire()
        self.do(A, "voice.block", B, True)
        self.assertEqual(self.s.sky(B), [])
        self.no(B, "flare.answer", qid)

    def test_a_sealed_door_is_told_before(self):
        self.go("oath_registry")
        qid = self.do(A, "flare.fire", "sun_flare", "dg_oath_registry")
        self.w.levels[B] = 12
        self.assertTrue(self.s.sky(B)[0]["barred"])
        self.no(B, "flare.answer", qid)
        self.w.levels[B] = 13
        self.do(B, "flare.answer", qid)

    def call(self, *friends):
        qid = self.fire()
        for p in friends:
            self.do(p, "flare.answer", qid)
            self.do(A, "flare.welcome", p)
            self.go(WILD, p)
            self.do(p, "dungeon.ready", HOUSE)
        return self.do(A, "dungeon.enter", HOUSE, False)

    def clear(self, rid):
        while self.x.runs[rid].over is None:
            got = self.w.apply(self.x.begin, rid, True)
            self.w.apply(self.x.settle, rid, got["fight"], True, 60, {})

    def test_helping_is_remembered_once_per_person(self):
        for _ in range(2):
            self.clear(self.call(B))
            self.assertEqual(self.s.thanks(B), {"rescues": 1, "title": "La main tendue"})
            for p in (A, B):
                self.g.truces.set_party(p, None)
            self.go(TOWN, B)
            self.give(A, "sun_flare")
            self.w.advance(1)
        self.assertEqual((self.s.thanks(A), self.s.kept[A]), ({"rescues": 0, "title": None}, (2, 0)))

    def test_abandoning_ones_rescuers_shows_on_the_next_call(self):
        self.call(B)
        self.do(A, "dungeon.leave")
        self.do(B, "dungeon.leave")
        self.assertEqual((self.s.kept[A], self.s.runs), ((1, 1), {}))
        for p in (A, B):
            self.g.truces.set_party(p, None)
        self.w.advance(1)
        self.fire()
        self.assertEqual((self.s.sky(C)[0]["led"], self.s.sky(C)[0]["abandoned"]), (1, 1))

    def test_leaving_after_them_is_no_fault(self):
        self.call(B)
        self.do(B, "dungeon.leave")
        self.do(A, "dungeon.leave")
        self.assertNotIn(A, self.s.kept)

    def test_two_characters_of_one_account_thank_nobody(self):
        self.g.trails.account = lambda who: "a:1"
        self.clear(self.call(B))
        self.assertEqual(self.s.thanks(B)["rescues"], 0)

    def test_two_friends_burn_one_flare(self):
        qid = self.fire()
        for p in (B, C):
            self.do(p, "flare.answer", qid)
            self.do(A, "flare.welcome", p)
        self.assertEqual((self.have(A, "sun_flare"), self.w.made["sun_flare"], self.s.calls[qid]["friends"]), (1, 1, (B, C)))
        self.do(A, "flare.douse")
        self.assertEqual((self.s.said, self.w.audit()), ({}, []))

    def test_time_over_nobody_joins(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.w.advance(21 / 60)
        self.no(A, "flare.welcome", B)
        self.no(C, "flare.answer", qid)

    def test_not_for_a_door_that_would_not_open(self):
        self.go("halmyre_quays" if "halmyre_quays" in RULES.zones else TOWN)
        ref = self.x.ref.dungeons
        shut = next(d for d in ref if self.x.rooms(d) is None)
        with mock.patch.dict(ref[shut], {"entrance_zone_ids": [WILD]}):
            self.go(WILD)
            self.no(A, "flare.fire", "sun_flare", shut)
        self.go("oath_registry")
        self.w.levels[A] = 12
        self.no(A, "flare.fire", "sun_flare", "dg_oath_registry")
        self.assertEqual(self.have(A, "sun_flare"), 2)

    def test_two_characters_of_one_account_share_the_wait(self):
        self.g.trails.account = lambda who: "a:1"
        self.fire()
        self.do(A, "flare.douse")
        self.go(WILD, B)
        self.give(B, "sun_flare")
        self.no(B, "flare.fire", "sun_flare", HOUSE)

    def test_welcome_only_who_answered_and_is_still_free(self):
        qid = self.fire()
        self.no(A, "flare.welcome", C)                     # n'a rien demandé : ne se retrouve pas dans un groupe
        self.do(B, "flare.answer", qid)
        self.g.truces.set_party(B, "ailleurs")
        self.no(A, "flare.welcome", B)
        self.g.truces.set_party(B, None)
        self.do(B, "voice.block", A, True)
        self.no(A, "flare.welcome", B)
        self.do(B, "voice.block", A, False)
        self.do(A, "flare.welcome", B)

    def test_who_cannot_answer(self):
        qid = self.fire()
        self.go(WILD, B, C)
        self.give(B, "sun_flare")
        self.do(B, "flare.fire", "sun_flare", HOUSE)
        self.no(B, "flare.answer", qid)                    # appelle déjà
        self.do(C, "dungeon.enter", HOUSE, False)
        self.no(C, "flare.answer", qid)                    # est dans un donjon
        self.no(C, "flare.fire", "sun_flare", HOUSE)
        self.give(C, "sun_flare")
        self.no(C, "flare.fire", "sun_flare", HOUSE)
        self.g.truces.set_party("c:dan", "autre")
        self.go(TOWN, "c:dan")
        self.no("c:dan", "flare.answer", qid)              # a déjà un groupe
        self.g.truces.set_party("c:dan", None)
        self.do("c:dan", "flare.answer", qid)

    def test_no_more_answers_than_useful(self):
        qid = self.fire()
        crowd = ["c:p%02d" % i for i in range(13)]
        self.go(TOWN, *crowd)
        for p in crowd[:12]:
            self.do(p, "flare.answer", qid)
        self.no(crowd[12], "flare.answer", qid)
        self.do(crowd[0], "flare.hush")
        for p in crowd[1:4]:
            self.do(A, "flare.welcome", p)
        self.no(crowd[12], "flare.answer", qid)            # plus de place dans le groupe
        self.no(A, "flare.welcome", crowd[4])

    def test_one_answer_at_a_time(self):
        first = self.fire()
        self.go(WILD, C)
        self.give(C, "sun_flare")
        second = self.do(C, "flare.fire", "sun_flare", HOUSE)
        self.do(B, "flare.answer", first)
        self.do(B, "flare.answer", second)
        self.assertEqual((self.s.calls[first]["answers"], self.s.calls[second]["answers"]), ((), (B,)))

    def test_the_light_carries_only_who_is_expected_and_far(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.do(C, "flare.answer", qid)
        party = self.do(A, "flare.welcome", B)
        self.g.truces.set_party(C, party)                  # dans le groupe, mais pas accueilli par la fusée
        self.no(C, "flare.come")
        self.go(WILD, B)
        self.no(B, "flare.come")                           # déjà là

    def test_moving_inside_the_zone_keeps_the_call(self):
        self.fire()
        self.g.truces.enter(A, WILD, confirmed=True)
        self.assertEqual(len(self.s.calls), 1)

    def test_who_leaves_the_game_leaves_the_list(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.g.absent(B)
        self.assertEqual((self.s.calls[qid]["answers"], self.s.said), ((), {}))

    def test_only_who_came_in_and_stayed_is_thanked(self):
        qid = self.fire()
        for p in (B, C):
            self.do(p, "flare.answer", qid)
            self.do(A, "flare.welcome", p)
        self.go(WILD, B)
        self.g.truces.set_party(C, None)                   # accueilli, puis reparti avant l'entrée
        self.do(B, "dungeon.ready", HOUSE)
        rid = self.do(A, "dungeon.enter", HOUSE, False)
        self.assertEqual(self.s.runs[rid], (A, (B,)))
        self.do(B, "dungeon.leave")
        self.clear(rid)
        self.assertEqual((self.s.thanks(B)["rescues"], self.s.thanks(C)["rescues"], self.s.kept[A]), (0, 0, (1, 0)))

    def test_nobody_came_nothing_to_remember(self):
        self.fire()
        self.clear(self.do(A, "dungeon.enter", HOUSE, False))
        self.assertEqual((self.s.runs, self.s.kept), ({}, {}))

    def test_a_defeat_together_is_no_rescue_and_no_fault(self):
        rid = self.call(B)
        for _ in range(3):
            got = self.w.apply(self.x.begin, rid, True)
            self.w.apply(self.x.settle, rid, got["fight"], False, 60, {})
        self.assertEqual((self.x.runs[rid].over, self.s.thanks(B)["rescues"], self.s.kept[A]), ("lost", 0, (1, 0)))

    def test_going_in_with_others_takes_back_the_answer(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.go(WILD, B)
        self.do(B, "dungeon.enter", HOUSE, False)
        self.assertEqual((self.s.calls[qid]["answers"], self.s.said), ((), {}))

    def test_hushing_takes_back_an_answer(self):
        qid = self.fire()
        self.do(B, "flare.answer", qid)
        self.do(B, "flare.hush")
        self.assertEqual(self.s.calls[qid]["answers"], ())
        self.no(A, "flare.welcome", B)


class DataTest(unittest.TestCase):
    def test_the_two_flares_are_found_not_sold(self):
        shop = RULES.economy["shop"]
        drops = {e["item_id"]: t["creature_id"] for t in RULES.raw["loot_tables"]["records"] for r in t["rolls"] for e in r["entries"]}
        for item_id in RULES.falls["flare"]["tubes"]:
            self.assertIn(item_id, drops)
            self.assertNotIn(RULES.items[item_id]["rarity"], shop["rarities"])

    def test_check_sees_broken_rules(self):
        def broken(change):
            raw = copy.deepcopy(RULES.raw)
            change(raw["falls"])
            return check.problems(Rules(raw))
        self.assertEqual(broken(lambda r: None), [])
        for change in (lambda r: r["fall"]["zones"].update(safe={"from_level": 1, "keep_h": 24, "others": False}), lambda r: r["fall"]["zones"].pop("opt_in_pvp"),
                       lambda r: r["fall"]["zones"]["frontier_pve"].update(others=True), lambda r: r["fall"].update(dungeon_breaths=1), lambda r: r["fall"].update(returns_when_lost=[]),
                       lambda r: r["fall"].update(seal_item="?"), lambda r: r["flare"]["tubes"].update(ore_nugget={"seen": "all", "carries": True}), lambda r: r["flare"].update(minutes=90),
                       lambda r: r["flare"]["thanks"][0].update(gold=5)):
            self.assertTrue(broken(change))


class TrameFallTest(FallBase):
    def test_no_fall_takes_a_skill_point(self):
        """Tomber coûte des objets. Le niveau reste, donc les points aussi : les trente arbres conseillés restent permis et valent autant."""
        level = self.w.levels[A]
        trees = [(c, REF.trame.follow(c, p["id"], level)) for c in REF.classes for p in REF.trame.tree(c)["patterns"]]
        sheets = lambda: [REF.character(c, "kwang", self.w.levels[A], talents=code) for c, code in trees]
        before, bare = sheets(), {c: REF.character(c, "kwang", level) for c in REF.classes}
        self.assertEqual((len(trees), REF.trame.points(level)), (30, level - 1))
        for zone in (WILD, DUEL):
            self.go(zone)
            for _ in range(5):  # un baluchon de trop à chaque fois : le plus ancien est perdu pour de bon
                self.give(A, SWORD)
                self.assertIsNotNone(self.die()["bundle"])
                self.assertEqual((self.have(A), self.w.levels[A], REF.trame.points(self.w.levels[A])), (0, level, level - 1))
        self.assertEqual(sheets(), before)
        for (c, _), sheet in zip(trees, before):
            self.assertNotEqual({k: sheet[k] for k in ("hp", "power", "abilities")}, {k: bare[c][k] for k in ("hp", "power", "abilities")}, c)


if __name__ == "__main__":
    unittest.main()
