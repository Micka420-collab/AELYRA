"""L'établi et la boutique dans la même partie : deux trésors dans un seul grand livre, et aucun ne touche à l'autre.

L'or de style n'achète que de l'apparence. Un artisan, une trempe, une commande ou un procédé se paient donc en or ordinaire, et l'or qui attend
chez une commande ne passe jamais pour de l'or de style.
"""
from tests.shop.test_style import MINE, StyleCase, YOURS
from tools.combat import temper
from tools.estate.world import Refused

SWORD, BREW = "phoenix_saber", "r_tide_bath"


class CraftTest(StyleCase):
    """ME a 1 350 or de style, plus un seul or ordinaire, et un métier de maître. L'autre est riche."""

    def setUp(self):
        super().setUp()
        self.rules = self.w.rules
        for who in (MINE, YOURS):
            self.w.levels[who] = 30
            self.g.truces.enter(who, "orea_quay")
            for trade in ("alchemy", "cooking", "forge", "woodwork"):
                self.g.workshop.made[(who, trade)] = 80
        self.rich()
        self.chests = self.style_gold()

    def style_gold(self):
        return {holder: gold for holder, gold in self.w.gold.items() if holder.startswith("o:") and gold}

    def give(self, who, *rows):
        self.w.grant(who, items=rows)

    def inputs(self, who, recipe, count=1):
        self.give(who, *((i["item_id"], i["qty"] * count) for i in self.rules.recipes[recipe]["inputs"]))

    def act(self, who, command, *args):
        """Une demande, puis toutes les preuves : le grand livre, la caisse et la boutique."""
        out = self.d.play(command, *args, character=who)
        self.assertEqual((self.w.audit(), self.till.audit(), self.s.audit()), ([], [], []), command)
        self.assertEqual(self.style_gold(), self.chests, command)
        return out

    def test_what_waits_on_the_bench_is_not_style_gold(self):
        """Une commande d'objet, une commande de façon et un ouvrage soigné, du premier or mis de côté au dernier rendu."""
        item = self.rules.recipes[BREW]["output_item"]
        self.give(MINE, (item, 3))
        wanted = self.act(YOURS, "order.seek", item, 5, 14)
        self.assertEqual(self.w.gold["m:" + wanted], 70)
        self.act(MINE, "order.fill", wanted, 3, 14)
        self.act(YOURS, "order.take", wanted)
        self.inputs(YOURS, BREW, 2)
        made = self.act(YOURS, "order.make", BREW, 2, 3)
        self.act(MINE, "order.fill", made, 1, 3)
        for order in (made, wanted):
            self.act(YOURS, "order.cancel", order)
            self.assertEqual(self.w.gold["m:" + order], 0)
        self.inputs(MINE, BREW)
        self.w.grant(MINE, gold=self.rules.recipes[BREW]["fee_gold"])
        self.act(MINE, "work.start", BREW, 1)
        self.act(MINE, "work.play", "rest")
        self.act(MINE, "work.finish")
        self.assertEqual({holder for holder, n in [*self.w.gold.items(), *((h, n) for (h, _), n in self.w.items.items())] if n and holder.startswith("m:")}, set())

    def test_style_gold_pays_no_craft(self):
        """Chaque geste payant de l'établi : refusé avec l'or de style seul, refusé encore à un or près, puis payé en or ordinaire."""
        fee, listing = self.rules.recipes[BREW]["fee_gold"], self.rules.economy["market_listing_fee_gold"]
        self.assertGreater(fee, 0)
        self.inputs(MINE, BREW, 4)
        self.needs(MINE, fee, "craft.make", BREW, 1)
        self.needs(MINE, fee, "work.start", BREW, 1)
        self.d.play("work.finish")
        self.needs(MINE, listing + 3 * 14, "order.seek", "tide_bath", 3, 14)
        self.needs(MINE, listing + fee + 3, "order.make", BREW, 1, 3)
        self.give(MINE, (SWORD, 1))
        step = self.g.forge.step(MINE, SWORD)
        self.give(MINE, *step["asks"].items())
        self.assertEqual(self.needs(MINE, step["fee"], "forge.temper", SWORD, step["fee"]), temper.name(SWORD, 1))
        self.g.workshop.firsts["lost:lost_tide"] = ("c:zoe", self.w.now - 24 * self.rules.crafts["lost"]["teach_after_days"])
        fee = self.g.lost.rows["lost_tide"]["fee_gold"]
        self.needs(MINE, fee, "lost.learn", "lost_tide", fee)

    def test_a_courier_is_paid_in_plain_gold(self):
        """Livrer et reprendre de loin se paient aussi. Ni l'or de style ni la somme qui attend n'aident à payer le coursier."""
        item, way = "tide_bath", self.rules.economy["courier"]["item_gold"]
        for who in (MINE, YOURS):
            self.give(who, (item, 2))
        far = self.d.play("order.seek", item, 2, 14, character=YOURS)
        self.g.truces.enter(MINE, "cindre")
        for gold in (0, way - 1):
            self.w.grant(MINE, gold=gold)
            with self.assertRaisesRegex(Refused, "Or insuffisant"):
                self.d.play("order.fill", far, 1, 14, way)
        self.w.grant(MINE, gold=1)
        self.act(MINE, "order.fill", far, 1, 14, way)
        self.assertEqual(self.w.gold[MINE], 14 - 1, "le coursier est payé avant la vente, et la part du port après")
        self.g.truces.enter(MINE, "orea_quay")
        self.w.grant(MINE, gold=100)
        mine = self.d.play("order.seek", item, 1, 14)
        self.act(YOURS, "order.fill", mine, 1, 14)
        self.g.truces.enter(MINE, "cindre")
        self.needs(MINE, way, "order.take", mine, way)
