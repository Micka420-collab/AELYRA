"""Suites de la relecture du 30 décembre 2026 : une vérification par règle."""
from unittest import mock
import unittest

from tests.estate.test_bank import BANK, City, ORE
from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import REF, Rare
from tests.estate.test_rules_hold import AGE, HARE, HOLD
from tools.combat.bots import make
from tools.combat.dice import Dice
from tools.estate.housing import way_in
from tools.estate.world import Refused

FREE = HOLD["pair_free_gold"]
MULT = HOLD["reference_mult"]
WORTH = RULES.items[ORE]["npc_reference_gold"]
RARE = next(i["id"] for i in RULES.items.values() if i["tradable"] and not i["npc_reference_gold"] and i["rarity"] == "epic")
D = "c:dan"


class SaleBase(City):
    def setUp(self):
        super().setUp()
        for who in (A, B, C):
            self.w.grant(who, 200000)
            self.w.levels[who] = 20

    def sale(self, seller, buyer, item_id, qty, price):
        """Pose une vente et la conclut. Rend l'or qui arrivera plus tard."""
        self.give(seller, (item_id, qty))
        lid = self.do(seller, "market.sell_item", item_id, qty, price)
        late = self.g.market.held(lid, buyer)
        self.do(buyer, "market.buy", lid, price)
        return late

    def why(self, who):
        return next((row["why"] for row in self.b.signals() if row["who"] == who), [])


class PairTest(SaleBase):
    def test_twenty_sales_between_friends_pass(self):
        for _ in range(20):
            self.assertEqual(self.sale(A, B, ORE, 10, 10 * WORTH * 3), 0)
        self.assertEqual(self.b.signals(), [])

    def test_what_exceeds_the_value_adds_up(self):
        price, paid = 50 * WORTH * MULT, 0
        over = price - 50 * WORTH
        while not (late := self.sale(A, B, ORE, 50, price)):
            paid += over
            self.assertLess(paid, 2000)
        self.assertEqual(late, min(over, paid + over - FREE))
        self.assertIn("same_pair", self.why(A))
        self.assertEqual(self.b.pending[self.b.routes[A][0]]["motive"], "sale")
        self.w.levels[B] = 100
        self.assertEqual(self.sale(A, B, ORE, 50, price), over, "jamais plus que ce que cette vente dépasse")
        self.assertEqual(self.sale(A, C, ORE, 50, price), 0, "une autre personne ne paie pas pour celle-là")
        self.assertEqual(self.sale(B, A, ORE, 50, price), 0, "l’autre sens se compte à part")

    def test_one_large_sale_is_judged_on_value(self):
        self.w.levels[B] = 100
        qty = 2 * FREE // (WORTH * (MULT - 1))
        price = qty * WORTH * MULT
        self.assertEqual(self.sale(A, B, ORE, qty, price), price - qty * WORTH - FREE)

    def test_selling_below_the_value_gives_no_credit(self):
        for _ in range(5):
            self.sale(A, B, ORE, 100, 1)
        self.assertEqual(sum(x[2] for x in self.g.market.between((B, A))), 0)

    def test_a_week_later_the_count_starts_again(self):
        price = 50 * WORTH * MULT
        while not self.sale(A, B, ORE, 50, price):
            pass
        self.w.advance(24 * HOLD["pair_days"])
        self.assertEqual(self.sale(A, B, ORE, 50, price), 0)
        self.assertNotIn("same_pair", self.why(A))
        self.assertEqual(len(self.g.market.traded[B, A]), 1, "les vieilles ventes ne restent pas en mémoire")

    def test_a_rare_find_sells_once_at_its_price(self):
        usual = HOLD["rarity_gold"]["epic"]
        self.assertEqual(self.sale(A, B, RARE, 1, usual), 0)
        self.assertNotIn("same_pair", self.why(A))
        self.assertEqual(self.sale(A, B, RARE, 1, 1500), 0)
        self.w.levels[B] = 100
        self.assertEqual(self.sale(A, B, RARE, 1, usual), min(usual - usual // MULT, 1500 - usual // MULT + usual - usual // MULT - FREE))

    def test_two_finds_a_week_then_the_rest_counts(self):
        finds = [i["id"] for i in RULES.items.values() if i["tradable"] and not i["npc_reference_gold"] and i["rarity"] == "epic"][:3]
        self.assertEqual(len(finds), 3)
        self.w.levels[B] = 100
        usual = HOLD["rarity_gold"]["epic"]
        self.sale(A, B, ORE, 1, WORTH)                     # un objet coté ne prend pas la place d'une trouvaille
        self.assertEqual([self.sale(A, B, i, 1, usual) for i in finds], [0, 0, usual - usual // MULT - FREE])
        self.assertEqual(self.sale(C, B, finds[2], 1, usual), 0, "une autre personne a droit à ses deux trouvailles")
        self.w.advance(24 * HOLD["pair_days"])
        self.assertEqual(self.sale(A, B, finds[2], 1, usual), 0)

    def test_characters_of_one_account_count_as_one_person(self):
        self.w.levels[C] = 100
        self.g.trails.account = lambda who: {B: "compte", C: "compte"}.get(who, who)
        price = 50 * WORTH * MULT
        while not self.sale(A, B, ORE, 50, price):
            pass
        self.assertGreater(self.sale(A, C, ORE, 50, price), 0)

    def test_a_guild_counts_as_who_leads_it(self):
        g = self.guild(C)
        self.assertEqual(self.g.market.pair(B, g.holder), (B, A))

    def test_the_same_animal_again_counts(self):
        a = self.animal(A)
        most = HOLD["animal_gold"]
        for seller, buyer, price, counted in ((A, B, most, 0), (B, A, 1, 0), (A, B, most, most - most // MULT)):
            self.do(buyer, "market.buy", self.do(seller, "market.sell_animal", a.id, price), price)
            self.assertEqual(self.g.market.between((buyer, seller))[-1][2], counted)

    def test_a_refused_purchase_leaves_no_trace(self):
        self.w.levels[B] = 1
        self.give(A, (ORE, 1))
        lid = self.do(A, "market.sell_item", ORE, 1, 3000)
        self.no(B, "market.buy", lid, 3000, text="niveau 8")
        self.assertEqual(self.g.market.traded, {})


class DearTest(SaleBase):
    def test_the_team_knows_before_the_gold_arrives(self):
        """Une vente tenue venue d'un jeune personnage se lit dans les signaux le jour même."""
        self.w.levels[B] = BANK["watch"]["young_below_level"] - 1
        with mock.patch.dict(BANK["watch"], young_gold=400):
            late = self.sale(A, B, ORE, 1, 500 + WORTH * MULT)
            self.assertEqual(late, 500)
            self.assertIn("young_senders", self.why(A))
        self.assertIn(A, self.b.routes)

    def test_the_usual_price_is_exact(self):
        for item_id, usual in ((ORE, WORTH * MULT), (RARE, HOLD["rarity_gold"]["epic"])):
            self.give(A, (item_id, 6))
            for qty in (1, 2):
                for more in (0, 1):
                    self.assertEqual(self.g.market.held(self.do(A, "market.sell_item", item_id, qty, usual * qty + more)), more)

    def test_the_usual_price_of_an_animal_stops_growing(self):
        a = self.animal(A)
        for generation, usual in ((1, HOLD["animal_gold"]), (2, HOLD["animal_gold"] + HOLD["animal_per_generation_gold"]), (10 ** 6, HOLD["animal_max_gold"])):
            a.generation = generation
            price = usual + 3000
            lid = self.do(A, "market.sell_animal", a.id, price)
            self.assertEqual(self.g.market.held(lid), 3000)
            self.do(A, "market.cancel", lid)

    def test_a_guild_is_paid_in_its_treasury(self):
        g = self.guild(C)
        a = self.animal(g.holder)
        self.w.levels[B] = 100
        self.do(B, "market.buy", self.do(A, "market.sell_animal", a.id, 3000), 3000)
        before = self.w.gold[g.holder]
        self.w.advance(HOLD["delay_h"])
        self.w.apply(self.b.deliver)
        self.assertEqual(self.w.gold[g.holder] - before, 3000 - 3000 * RULES.economy["market_fee_bps"] // 10000)
        self.assertEqual(self.w.gold[self.b.account(g.holder)], 0)


class KeysTest(City):
    def setUp(self):
        super().setUp()
        self.gid = self.guild(B, C)
        self.do(A, "guild.deposit_gold", 15000)
        self.do(A, "guild.promote", B, "officer")
        self.w.advance(AGE)

    def test_two_characters_are_not_two_people(self):
        self.g.trails.account = lambda who: {A: "compte", B: "compte"}.get(who, who)
        self.no(A, "guild.ask", 5000, text="Personne d’autre")
        self.do(A, "guild.promote", C, "officer")
        self.w.advance(AGE)
        rid = self.do(A, "guild.ask", 5000)
        self.no(B, "guild.sign", rid, 5000, text="autre personne")
        self.do(C, "guild.sign", rid, 5000)

    def test_a_lock_also_stops_a_pending_request(self):
        rid = self.do(A, "guild.ask", 5000)
        self.do(A, "bank.guard", True)
        self.no(B, "guild.sign", rid, 5000, text="verrouillé")
        self.assertEqual(self.w.gold[self.gid.holder], 15000)

    def test_building_needs_the_right_to_spend(self):
        rank = {**RULES.ranks["officer"], "permissions": [p for p in RULES.ranks["officer"]["permissions"] if p != "withdraw"]}
        with mock.patch.dict(RULES.ranks, officer=rank):
            self.assertIn("build", rank["permissions"])
            self.no(B, "coffer.open", "guild", "Coffre un", text="dépenser le trésor")

    def test_an_invitation_goes_to_someone(self):
        self.no(A, "guild.invite", "c:personne", text="introuvable")


class DungeonDoorTest(Rare):
    HERE, OTHER = "dg_underways", "dg_absent_house"

    def setUp(self):
        super().setUp()
        self.x.sheet = lambda who: make(REF, "axe", 14, "legendary")
        for who in (A, B):
            self.g.truces.set_party(who, "p")
            self.g.truces.enter(who, "orea_quay")

    def test_the_town_stays_outside(self):
        self.guild(B)
        self.do(A, "guild.deposit_gold", 100)
        self.give(A, (ORE, 20))
        vid = self.do(A, "coffer.open", "me", "Sac")
        self.do(B, "dungeon.ready", self.HERE)
        self.do(A, "dungeon.enter", self.HERE, False)
        for command, args in (("bank.deposit", (1,)), ("bank.withdraw", (1,)), ("bank.send", (B, 10, 1, "gift")), ("coffer.put", (vid, ORE, 1)), ("coffer.open", ("me", "Deux")), ("market.shop", ("clean_water", 1)),
                              ("market.sell_item", (ORE, 1, 5)), ("market.buyback", (ORE, 9)), ("estate.buy", ("plot_orea_quay_house_01",)),
                              ("guild.deposit_gold", (1,)), ("guild.deposit_item", (ORE, 1)), ("guild.withdraw", (1,)), ("guild.take", (ORE, 1))):
            self.no(A, command, *args, text="depuis un donjon")
        self.do(A, "dungeon.leave")
        self.do(A, "coffer.put", vid, ORE, 1)

    def test_being_ready_for_one_door_opens_no_other(self):
        self.do(B, "dungeon.ready", self.OTHER)
        self.no(A, "dungeon.enter", self.HERE, False, text="prête")

    def test_a_cancelled_journey_changes_nothing_in_the_fight(self):
        self.do(B, "dungeon.ready", self.HERE)
        rid = self.do(A, "dungeon.enter", self.HERE, False)
        f = self.w.apply(self.x.begin, rid)
        uid = next(u for u, who in self.x.runs[rid].uids.items() if who == B)

        def broken(who, zone):
            self.g.truces._enter(who, zone, False)
            raise OSError("panne")
        with self.assertRaises(OSError):
            self.w.apply(broken, B, "silent_city")
        self.assertTrue(f.units[uid].alive and not f.units[uid].gone)
        self.assertEqual((self.x.inside[B], self.x.runs[rid].present), (rid, {A, B}))
        self.g.truces.enter(B, "silent_city")
        self.assertTrue(f.units[uid].gone)
        self.assertNotIn(B, self.x.inside)


class SeenPriceTest(City):
    def test_a_price_read_on_screen_is_the_price_paid(self):
        vid = self.do(A, "coffer.open", "me", "Premier", 0)
        step = BANK["coffers"]["growth"]
        self.do(A, "coffer.grow", vid, step[0]["price_gold"])
        self.no(A, "coffer.grow", vid, step[0]["price_gold"], text="prix a changé")
        self.no(A, "coffer.open", "me", "Deux", 0, text="prix a changé")
        self.do(A, "coffer.grow", vid)                     # sans prix : comme avant
        small = next(o for o in RULES.offers.values() if o["id"] == "pen_small")["price_gold"]
        plot = "plot_orea_heights_pen_01"
        self.go(A, "orea_heights")
        self.no(A, "estate.buy", plot, small - 1, text="prix a changé")
        pen = self.do(A, "estate.buy", plot, small)
        self.no(A, "estate.upgrade", pen, 1, text="prix a changé")
        self.do(A, "estate.upgrade", pen, next(o for o in RULES.offers.values() if o.get("upgrade_from") == "pen_small")["price_gold"])

    def test_every_specialty_is_cheaper_at_home(self):
        for city in RULES.estate["cities"]:
            for item_id in city["specialties"]:
                self.w.grant(A, 500)
                self.go(A, city["zone_ids"][0])
                here = self.do(A, "market.shop", item_id, 1)
                self.go(A, next(c for c in RULES.estate["cities"] if c is not city and item_id not in c["specialties"])["zone_ids"][0])
                self.assertLess(here, self.do(A, "market.shop", item_id, 1), item_id)


class PenTest(Rare):
    def setUp(self):
        super().setUp()
        self.g.truces.enter(A, "orea_heights")
        self.pen = self.do(A, "estate.buy", "plot_orea_heights_pen_01")
        self.give(A, ("pen_shelter", 1), ("pen_trough", 1))

    def test_the_screen_counts_what_still_serves(self):
        life = RULES.objects["pen_trough"]["life_h"]
        for item_id in ("pen_trough", "pen_shelter"):
            self.do(A, "pen.object", self.pen, item_id)
        self.w.advance(2 * life)
        self.assertEqual(self.h.objects_left(self.pen), 2, "un enclos vide n’use rien")
        a = self.animal(A)
        self.do(A, "animal.move", a.id, self.pen)
        self.w.advance(life - 1)
        self.assertEqual(self.h.objects_left(self.pen), 2)
        self.w.advance(1)
        before = dict(self.h.pens[self.pen].objects)
        self.assertEqual(self.h.objects_left(self.pen), 1)
        self.assertEqual(self.h.pens[self.pen].objects, before, "lire ne change rien")
        self.w.apply(self.h.settle_pen, self.pen)
        self.assertEqual(self.h.objects_left(self.pen), 1)

    def test_selling_a_pen_returns_what_never_served(self):
        self.do(A, "pen.object", self.pen, "pen_trough")
        a = self.animal(A)
        self.do(A, "animal.move", a.id, self.pen)
        self.w.advance(1)
        self.do(A, "animal.move", a.id, None)
        self.do(A, "pen.object", self.pen, "pen_shelter")
        self.do(A, "estate.sell", self.pen)
        self.assertEqual((self.w.count(A, "pen_shelter"), self.w.count(A, "pen_trough")), (1, 0))
        self.assertEqual(self.w.audit(), [])


class RoomTest(City):
    def test_one_can_always_walk_in(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        room = next(r for r in RULES.offers[self.g.estates.owned[e].offer]["rooms"] if r["id"] == "main")
        self.give(A, ("salt_bookcase", 12), ("table_coral", 1))
        z = -room["depth_m"] / 2 + 1.25
        wall = [["salt_bookcase", x, z, 0] for x in (-.53, .53)]
        side = [["salt_bookcase", s * 1.1, z - .725, 90] for s in (-1, 1)]
        self.no(A, "estate.furnish", e, "main", wall + side, text="entrer")
        self.do(A, "estate.furnish", e, "main", wall)      # on passe de chaque côté
        n = int(room["width_m"] / 1.05)
        self.no(A, "estate.furnish", e, "main", [["salt_bookcase", (i - (n - 1) / 2) * 1.05, z, 0] for i in range(n)], text="entrer")

    def test_a_slanted_piece_is_measured_as_it_stands(self):
        from tools.estate.housing import corners
        door = RULES.estate["door"]
        for yaw in range(0, 180, 15):
            self.assertTrue(way_in(4, 4, door, [corners(0, 1, 5, .4, yaw)]), yaw)
        self.assertFalse(way_in(4, 4, door, [corners(0, -2, 8, .4, 0)]))
        self.assertFalse(way_in(4, 4, door, [corners(-2, -2, 5.2, .4, 20), corners(2, -2, 5.2, .4, -20)]))
        self.assertTrue(way_in(4, 4, door, []))


class DiceTest(unittest.TestCase):
    def test_the_highest_draw_stays_below_one(self):
        with mock.patch("tools.combat.dice.hmac.new") as new:
            new.return_value.digest.return_value = b"\xff" * 32
            top = Dice(b"a" * 32, "x").next()
        self.assertLess(top, 1)
        self.assertEqual(int(top * 1000), 999)

    def test_a_list_has_a_limit(self):
        from tools.estate.game import CHECKS
        self.assertEqual([CHECKS["l"](["a"] * n) for n in (0, 200, 201)], [True, True, False])

    def test_a_later_step_waits_for_success(self):
        from tools.estate.game import Game
        w, seen = Game(RULES, seed=1, ref=REF).world, []

        def work(fail):
            w.after(lambda: seen.append(w._undo))
            if fail:
                raise Refused("non")
        with self.assertRaises(Refused):
            w.apply(work, True)
        self.assertEqual(seen, [])
        w.apply(work, False)
        self.assertEqual(seen, [None])
        with self.assertRaises(RuntimeError):
            w.after(print)


if __name__ == "__main__":
    unittest.main()
