"""Troc et cours des objets : ce qui est posé, ce qui est accepté, ce qui revient, et l'or entre deux mêmes personnes."""
import unittest

from tests.estate.test_estate import A, B, C, RULES, Base, Refused

D, E, F, G_ = "c:dan", "c:eve", "c:fay", "c:gus"
RARE = [i["id"] for i in RULES.items.values() if i["tradable"] and i["rarity"] == "legendary"][:4]
PLAIN = next(i["id"] for i in RULES.items.values() if i["tradable"] and i["rarity"] == "common" and i["category"] == "material" and i["npc_reference_gold"])
BOUND = next(i["id"] for i in RULES.items.values() if not i["tradable"])
FOOD = next(i["id"] for i in RULES.items.values() if i["rarity"] == "common" and i["category"] == "consumable" and (i["npc_reference_gold"] or 0) >= 4 and all(i["id"] not in c["specialties"] for c in RULES.estate["cities"]))
MINUTE = 1 / 60


class BarterBase(Base):
    def setUp(self):
        super().setUp()
        self.b, self.m = self.g.barter, self.g.market
        for who in (D, E, F, G_):
            self.w.levels[who] = 20
            self.w.grant(who, 20000)
            self.w.apply(self.g.hunt.served, who)
        for who in (A, B, C, D):
            self.give(who, *RARE, (PLAIN, 40))

    def photo(self):
        table = lambda part, names: tuple(repr(sorted(getattr(part, n).items(), key=repr)) for n in names.split())
        return super().photo() + table(self.b, "asked tables at board posted gifts") + table(self.m, "prices swing callers traded") + (self.m.crowd,)

    def sit(self, a=A, b=B):
        self.do(a, "barter.invite", b)
        return self.do(b, "barter.accept", a)

    def swap(self, a, b, give, gold_b=0, get=()):
        """a donne `give`, b donne `get` et de l'or."""
        self.sit(a, b)
        self.do(a, "barter.offer", give, 0)
        v = self.do(b, "barter.offer", list(get), gold_b)
        self.assertFalse(self.do(a, "barter.agree", v))
        self.assertTrue(self.do(b, "barter.agree", v))


class TableTest(BarterBase):
    def test_a_fair_swap_moves_everything_at_once(self):
        gold = {p: self.w.gold[p] for p in (A, B)}
        tid = self.sit()
        self.do(A, "barter.offer", [[RARE[0], 1]], 0)
        v = self.do(B, "barter.offer", [[RARE[1], 1], [PLAIN, 5]], 0)
        self.assertEqual((self.w.count(A, RARE[0]), self.w.count("x:" + tid, RARE[0])), (0, 1))
        fees = {p: self.b.costs(p)["fee"] for p in (A, B)}
        self.assertGreater(min(fees.values()), 0)
        self.assertFalse(self.do(A, "barter.agree", v))
        self.assertTrue(self.do(B, "barter.agree", v))
        self.assertEqual([self.w.count(A, i) for i in (RARE[0], RARE[1], PLAIN)], [0, 2, 45])
        self.assertEqual([self.w.count(B, i) for i in (RARE[0], RARE[1], PLAIN)], [2, 0, 35])
        for p in (A, B):
            self.assertEqual(self.w.gold[p], gold[p] - fees[p])
        self.assertEqual((self.b.tables, self.b.at), ({}, {}))

    def test_a_changed_offer_cancels_both_agreements(self):
        self.sit()
        v = self.do(A, "barter.offer", [[RARE[0], 1]], 0)
        self.do(B, "barter.agree", v)
        self.do(A, "barter.offer", [[PLAIN, 1]], 0)            # l'objet rare est repris au dernier moment
        self.assertEqual([self.w.count(A, i) for i in (RARE[0], PLAIN)], [1, 39])       # la première offre est revenue
        self.no(B, "barter.agree", v, text="changé")
        self.assertFalse(self.do(A, "barter.agree", v + 1))
        self.assertEqual(self.b.tables[self.b.at[A]]["yes"], (A,))
        self.assertFalse(self.do(A, "barter.agree", v + 1))     # dire oui deux fois ne vaut pas deux personnes
        self.assertEqual(self.w.count(B, PLAIN), 40)

    def test_leaving_or_crossing_gives_everything_back(self):
        for way in ("leave", "cross", "idle", "dungeon"):
            with self.subTest(way=way):
                before = (self.w.gold[A], self.w.count(A, RARE[0]), self.w.gold[B])
                self.sit()
                self.do(A, "barter.offer", [[RARE[0], 1]], 0)
                self.do(B, "barter.offer", [], 500)
                if way == "leave":
                    self.do(B, "barter.leave")
                elif way == "cross":
                    self.g.truces.enter(A, "orea_refuge")
                elif way == "dungeon":
                    self.w.apply(self.g.expeditions.entering, B)
                else:
                    self.w.advance(9 * MINUTE)
                    self.b.sweep()
                    self.assertIn(A, self.b.at)
                    self.w.advance(2 * MINUTE)
                    self.b.sweep()
                self.assertEqual((self.w.gold[A], self.w.count(A, RARE[0]), self.w.gold[B]), before)
                self.assertEqual((self.b.tables, self.b.at), ({}, {}))

    def test_what_cannot_be_put_down(self):
        self.give(A, BOUND)
        self.sit()
        many = [i["id"] for i in RULES.items.values() if i["tradable"]][:9]
        self.give(A, *many)
        for goods in ([[BOUND, 1]], [["rien", 1]], [[PLAIN, 0]], [[PLAIN, -1]], [[PLAIN, 1.5]], [[PLAIN, 41]], [[PLAIN, 1], [PLAIN, 1]], [PLAIN], [[PLAIN]], [[1, 1]],
                      [[i, 1] for i in many]):
            self.no(A, "barter.offer", goods, 0)
        self.do(A, "barter.offer", [[i, 1] for i in many[:8]], 0)
        self.no(A, "barter.offer", [], -1)
        self.no(A, "barter.offer", [], 10 ** 8)
        self.do(A, "barter.offer", [], 5)
        self.no(B, "barter.offer", [], 5, text="Un seul côté")
        self.no(A, "barter.agree", 3, text="objet")             # l'or seul passe par la banque, avec ses limites

    def test_who_can_sit_down(self):
        self.no(A, "barter.invite", A)
        self.no(A, "barter.invite", "c:personne", text="pas ici")
        self.no(A, "barter.accept", B)
        self.do(A, "barter.invite", B)
        self.no(C, "barter.accept", A)
        self.w.advance(6 * MINUTE)
        self.no(B, "barter.accept", A, text="plus valable")
        self.do(C, "voice.block", A, True)
        self.no(A, "barter.invite", C, text="pas ici")          # la même réponse que pour une absence : un blocage ne se devine pas
        self.sit()
        self.no(A, "barter.invite", D)
        self.do(D, "barter.invite", A)
        self.no(A, "barter.accept", D, text="Termine")
        self.g.truces.enter(D, "silent_city")
        self.no(D, "barter.invite", E, text="ville")

    def test_nobody_agrees_without_the_gold_for_the_fee(self):
        self.sit()
        self.do(A, "barter.offer", [[RARE[0], 1]], 0)
        v = self.do(B, "barter.offer", [[PLAIN, 1]], 0)
        self.w.apply(self.w.pay, B, None, self.w.gold[B] - 1, "test")
        self.no(B, "barter.agree", v, text="frais")
        self.w.grant(B, 1000)
        self.do(B, "barter.agree", v)
        self.w.apply(self.w.pay, B, None, self.w.gold[B], "test")
        self.no(A, "barter.agree", v, text="frais")
        self.assertEqual(self.w.count(B, RARE[0]), 1)

    def test_an_answer_replayed_does_nothing_more(self):
        self.sit()
        v = self.do(A, "barter.offer", [[PLAIN, 3]], 0)
        self.do(A, "barter.agree", v)
        for _ in range(3):
            self.assertTrue(self.g.do("0:meme", B, "barter.agree", v))
        self.assertEqual(self.w.count(B, PLAIN), 43)

    def test_both_stay_in_the_same_city_to_the_end(self):
        away = next(z for c in RULES.estate["cities"][1:] for z in c["zone_ids"])
        self.do(A, "barter.invite", B)
        self.w.apply(self.w.assign, self.g.truces.entered, B, (away, 0))      # partie sans que la table l'apprenne : chaque geste vérifie lui-même
        self.no(A, "barter.invite", B, text="pas ici")
        self.no(B, "barter.accept", A, text="pas ici")
        self.g.truces.enter(B, "orea_refuge")
        self.sit()
        v = self.do(A, "barter.offer", [[PLAIN, 1]], 0)
        self.w.apply(self.w.assign, self.g.truces.entered, B, (away, 0))
        self.no(A, "barter.offer", [], 0, text="pas ici")
        self.no(A, "barter.agree", v, text="pas ici")

    def test_an_invitation_serves_once_and_can_be_refused(self):
        self.sit()
        self.do(A, "barter.leave")
        self.no(B, "barter.accept", A, text="plus valable")
        self.do(A, "barter.invite", B)
        self.no(C, "barter.refuse", A, text="plus valable")
        self.do(B, "barter.refuse", A)
        self.no(B, "barter.accept", A, text="plus valable")
        self.no(B, "barter.refuse", A, text="plus valable")

    def test_a_yes_can_be_taken_back(self):
        self.sit()
        v = self.do(A, "barter.offer", [[PLAIN, 1]], 0)
        self.do(A, "barter.agree", v)
        self.do(A, "barter.withdraw")
        self.assertFalse(self.do(B, "barter.agree", v))
        self.assertEqual((self.w.count(B, PLAIN), self.w.count(A, PLAIN)), (40, 39))
        self.assertTrue(self.do(A, "barter.agree", v))

    def test_quantities_and_gold_are_whole_numbers(self):
        self.sit()
        for goods, gold in (([[PLAIN, True]], 0), ([[PLAIN, "1"]], 0), ([[PLAIN, 0]], 0), ([[PLAIN, -1]], 0), ([], True), ([], 1.5), ([], -1)):
            self.no(A, "barter.offer", goods, gold)
            with self.assertRaises(Refused):                    # la même réponse sans le filtre des demandes
                self.w.apply(self.b.offer, A, goods, gold)

    def test_old_invitations_are_cleared(self):
        self.do(A, "barter.invite", B)
        self.b.sweep()
        self.assertIn(A, self.b.asked)
        self.w.advance(6 * MINUTE)
        self.do(C, "barter.invite", B)
        self.b.sweep()
        self.assertEqual(set(self.b.asked), {C})

    def test_the_hour_and_a_departure_tidy_everything(self):
        self.sit()
        self.do(A, "barter.offer", [[RARE[0], 1]], 0)
        self.g.absent(A)
        self.assertEqual((self.b.tables, self.b.at, self.w.count(A, RARE[0])), ({}, {}, 1))
        self.sit()
        self.do(A, "barter.offer", [[RARE[0], 1]], 0)
        self.w.advance(11 * MINUTE)
        self.g.hourly()
        self.assertEqual((self.b.tables, self.w.count(A, RARE[0])), ({}, 1))


class GoldTest(BarterBase):
    """L'or d'un troc compte comme celui d'une vente : on ne contourne rien en se tenant face à face."""

    def test_a_normal_price_arrives_now_less_the_fee(self):
        before = self.w.gold[A]
        self.swap(A, B, [[RARE[0], 1]], 3000)
        self.assertEqual(self.w.gold[A], before + 3000 - 90)
        self.assertEqual(len(self.g.bank.pending), 0)

    def test_an_absurd_price_waits_like_a_transfer(self):
        self.sit()
        self.do(A, "barter.offer", [[PLAIN, 1]], 0)
        v = self.do(B, "barter.offer", [], 900)
        usual = self.m.usual({"item": PLAIN, "qty": 1})
        self.assertEqual((self.b.costs(A)["late"], self.b.costs(B)["late"]), (900 - self.b.fee(900), 0))      # toute la somme attend, pas seulement ce qui dépasse
        before = self.w.gold[A]
        self.do(A, "barter.agree", v)
        self.do(B, "barter.agree", v)
        self.assertEqual(self.w.gold[A], before)
        self.assertEqual([r["gold"] for r in self.g.bank.pending.values()], [900 - 27])
        self.w.advance(25)
        self.w.apply(self.g.bank.deliver)
        self.assertEqual(self.w.gold["b:" + A], 873)

    def test_the_gold_put_down_can_be_all_one_has(self):
        fee = self.b.fee(self.b.worth([(RARE[0], 1)]))
        self.w.apply(self.w.pay, B, None, self.w.gold[B] - 200 - fee, "test")
        self.swap(A, B, [[RARE[0], 1]], 200)
        self.assertEqual((self.w.gold[B], self.w.count(B, RARE[0])), (0, 2))

    def test_market_and_barter_share_the_same_weekly_count(self):
        for item in RARE[:2]:                                    # deux premières ventes rares, au marché puis de la main à la main
            if item == RARE[0]:
                lid = self.do(A, "market.sell_item", item, 1, 3000)
                self.do(B, "market.buy", lid, 3000)
            else:
                self.swap(A, B, [[item, 1]], 3000)
        self.assertEqual(len(self.g.bank.pending), 0)
        self.swap(A, B, [[RARE[2], 1]], 4000)                    # la troisième ne passe plus pour une trouvaille
        self.assertEqual(len(self.g.bank.pending), 1)

    def test_several_finds_at_once_take_several_places(self):
        self.swap(A, B, [[i, 1] for i in RARE[:3]], 6600)
        self.assertEqual(len(self.g.bank.pending), 1)
        self.assertEqual(sum(x[2] for x in self.m.between(self.m.pair(B, A))), 6600 - self.b.worth([(i, 1) for i in RARE[:3]]))

    def test_gifts_of_goods_are_allowed_and_seen(self):
        self.swap(A, B, [[RARE[0], 1]])
        self.assertEqual(self.g.bank.signals(), [])
        self.swap(A, B, [[RARE[1], 1]], get=[[PLAIN, 1]])
        self.assertEqual(self.g.bank.signals(), [{"who": B, "why": ["one_way_barter"]}])
        self.w.advance(24 * 8)
        self.assertEqual(self.g.bank.signals(), [])

    def test_a_fair_swap_or_a_dear_sale_is_not_a_gift(self):
        self.swap(A, B, [[RARE[0], 1]], get=[[RARE[1], 1]])
        self.swap(A, B, [[RARE[2], 1]], 6000)
        self.assertEqual(self.b.given(), {})


class BoardTest(BarterBase):
    def test_a_proposal_is_taken_once(self):
        gold = self.w.gold[A]
        lid = self.do(A, "barter.post", RARE[0], 1, RARE[1], 1)
        fee = self.b.board[lid]["fee"]
        self.assertEqual((self.w.gold[A], self.w.count(A, RARE[0])), (gold - 1 - fee, 0))
        self.no(A, "barter.take", lid)
        before = self.w.gold[B]
        self.do(B, "barter.take", lid)
        self.assertEqual([self.w.count(A, i) for i in RARE[:2]], [0, 2])
        self.assertEqual([self.w.count(B, i) for i in RARE[:2]], [2, 0])
        self.assertEqual((self.w.gold[A], self.w.gold[B], self.w.gold["x:" + lid]), (gold - 1 - fee, before - fee, 0))
        self.no(C, "barter.take", lid, text="terminée")
        self.assertEqual(self.b.posted, {})

    def test_from_another_city_a_courier_is_paid(self):
        lid = self.do(A, "barter.post", RARE[0], 1, RARE[1], 1)
        other = next(z for c in RULES.estate["cities"][1:] for z in c["zone_ids"])
        self.g.truces.enter(B, other, confirmed=True)
        self.no(B, "barter.take", lid, text="coursier")
        way, gold = RULES.economy["courier"]["item_gold"], self.w.gold[B]
        self.do(B, "barter.take", lid, way)
        self.assertEqual(self.w.gold[B], gold - way - self.b.fee(self.b.worth([(RARE[0], 1)])))

    def test_a_gift_through_the_board_is_seen(self):
        self.do(B, "barter.take", self.do(A, "barter.post", RARE[0], 1, PLAIN, 1))
        self.assertEqual(self.b.given(), {B: self.b.worth([(RARE[0], 1)]) - self.b.worth([(PLAIN, 1)])})

    def test_cancelled_or_too_old_it_comes_back_whole(self):
        for late in (False, True):
            gold = self.w.gold[A]
            lid = self.do(A, "barter.post", RARE[0], 1, RARE[1], 1)
            self.no(B, "barter.cancel", lid)
            if late:
                self.w.advance(24 * 14 - 1)
                self.b.sweep()
                self.assertIn(lid, self.b.board)
                self.w.advance(1)
                self.b.sweep()
            else:
                self.do(A, "barter.cancel", lid)
            self.assertEqual((self.w.gold[A], self.w.count(A, RARE[0]), self.b.board), (gold - 1, 1, {}))

    def test_what_the_board_refuses(self):
        self.give(A, BOUND)
        self.no(A, "barter.post", RARE[0], 1, RARE[0], 1)
        self.no(A, "barter.post", BOUND, 1, RARE[0], 1)
        self.no(A, "barter.post", RARE[0], 1, BOUND, 1)
        self.no(A, "barter.post", RARE[0], 2, RARE[1], 1)
        for qty in (0, -1, True, 1.5):                          # ce que l'on cherche n'est pas encore là : rien d'autre ne vérifierait ce nombre
            with self.assertRaises(Refused):
                self.w.apply(self.b.post, A, RARE[0], 1, RARE[1], qty)
        for _ in range(10):
            last = self.do(A, "barter.post", PLAIN, 1, RARE[1], 1)
        self.no(A, "barter.post", PLAIN, 1, RARE[1], 1, text="trop de propositions")
        self.w.apply(self.w.move, C, None, RARE[1], 1, "test")
        self.no(C, "barter.take", last)
        self.do(B, "voice.block", A, True)
        self.no(B, "barter.take", last, text="terminée")


class CourseTest(BarterBase):
    def sale(self, seller, buyer, price, item=RARE[0]):
        self.give(seller, item)
        self.do(buyer, "market.buy", self.do(seller, "market.sell_item", item, 1, price), price)

    def test_no_price_without_enough_different_people(self):
        for _ in range(3):
            self.sale(A, B, 1900)
        self.assertIsNone(self.m.course(RARE[0]))               # plusieurs ventes, mais une seule paire
        self.sale(B, A, 1900)
        self.assertEqual(len({frozenset(x[2:]) for x in self.m.prices[RARE[0]]}), 1)
        for buyer in (C, D, E, F):
            self.sale(A, buyer, 1000)
        self.assertIsNone(self.m.course(RARE[0]))               # cinq paires, mais deux personnes qui vendent
        self.sale(C, D, 1200)
        self.sale(D, E, 1400)
        self.assertEqual(self.m.course(RARE[0]), {"gold": 1000, "sales": 7, "trend": None})

    def test_gold_added_to_an_object_says_no_price(self):
        for a, b in ((A, B), (B, C), (C, D), (D, A), (A, C), (B, D)):
            self.give(a, RARE[0])
            self.give(b, RARE[1])
            self.swap(a, b, [[RARE[0], 1]], 1, [[RARE[1], 1]])
        self.assertEqual(([self.m.course(i) for i in RARE[:2]], self.m.prices), ([None, None], {}))

    def test_two_characters_of_one_person_set_no_price(self):
        self.g.trails.account = lambda who: "p1"
        self.sale(A, B, 1000)
        self.assertEqual(self.m.prices, {})

    def test_a_flood_does_not_lower_the_shop_nor_a_lack_raise_the_buyback(self):
        home = self.g.cities.home
        shop, back = self.m.shop_price(home, FOOD, 100), self.m.buyback_price(FOOD, 100)
        self.w.apply(self.w.assign, self.m.swing, FOOD, (self.w.now, -1))
        self.assertEqual(self.m.shop_price(home, FOOD, 100), shop)
        self.w.apply(self.w.assign, self.m.swing, FOOD, (self.w.now, 1))
        self.assertEqual(self.m.buyback_price(FOOD, 100), back)

    def test_the_price_follows_people(self):
        pairs = [(A, B), (B, C), (C, D), (D, E), (E, F), (F, G_)]
        for a, b in pairs[:3]:
            self.sale(a, b, 1000)
        self.w.advance(24 * 10)
        for a, b in pairs[3:]:
            self.sale(a, b, 1500)
        self.assertEqual(self.m.course(RARE[0]), {"gold": 1250, "sales": 6, "trend": .5})
        self.w.advance(24 * 25)
        self.assertIsNone(self.m.course(RARE[0]))               # un vieux prix ne dit plus rien

    def test_the_port_pays_less_when_flooded_and_forgets(self):
        base = self.m.buyback_price(PLAIN, 40)
        self.give(A, (PLAIN, 400))
        few = next(n for n in range(40, 0, -1) if self.m.buyback_price(PLAIN, n) <= self.m.purse_left(A))
        for _ in range(5):                                      # une personne qui vend tous les jours ne fait presque rien bouger
            self.do(A, "market.buyback", PLAIN, few)
            self.w.advance(24)
        self.assertLess(self.m.push(PLAIN), 0.0001)
        self.assertGreater(self.m.push(PLAIN), -.05)
        self.w.advance(168)
        r = RULES.economy["port_swing"]
        self.w.apply(self.w.assign, self.m.swing, PLAIN, (self.w.now, -1))
        low = self.m.buyback_price(PLAIN, 40)
        self.assertLess(low, base)
        self.assertGreaterEqual(low, int(base * (1 - r["fall_max"])))
        few = self.m.buyback_price(PLAIN, 10)
        self.assertLessEqual(few, self.m.purse_left(A))
        self.no(A, "market.buyback", PLAIN, 10, few + 1, text="changé")
        self.do(A, "market.buyback", PLAIN, 10, few)
        self.assertEqual(self.m.push(PLAIN), -1)
        self.w.advance(84)
        self.assertAlmostEqual(self.m.push(PLAIN), -.5)
        self.w.advance(85)
        self.assertEqual((self.m.push(PLAIN), self.m.buyback_price(PLAIN, 40)), (0, base))

    def test_selling_to_the_port_pushes_its_price_down(self):
        self.do(A, "market.buyback", PLAIN, 10)
        self.assertLess(self.m.push(PLAIN), 0)

    def test_the_port_charges_more_when_emptied_never_above_a_quarter(self):
        base = self.m.shop_price("orea", FOOD, 10) if "orea" in self.g.cities.r else self.m.shop_price(self.g.cities.home, FOOD, 10)
        for who in (A, B):
            for _ in range(4):
                self.do(who, "market.shop", FOOD, 200)
        top = self.m.shop_price(self.g.cities.home, FOOD, 10)
        self.assertGreater(top, base)
        self.assertLessEqual(top, base * 1.25 + 1)
        self.no(A, "market.shop", FOOD, 10, top - 1, text="changé")
        self.assertEqual(self.do(A, "market.shop", FOOD, 10, top), top)
        self.assertLessEqual(self.m.buyback_price(FOOD, 10), base / 4)       # le port ne rachète jamais plus cher parce qu'il vend cher

    def test_a_crowd_moves_the_price_less(self):
        self.do(A, "market.shop", FOOD, 50)
        lone = self.m.push(FOOD)
        self.w.apply(self.w.put, self.m, "crowd", (int(self.w.now // 168), 200, 0))
        self.w.apply(self.w.assign, self.m.swing, FOOD, None)
        self.do(A, "market.shop", FOOD, 50)
        self.assertAlmostEqual(self.m.push(FOOD), lone / 10)

    def test_a_person_counts_once_a_week_whatever_the_characters(self):
        self.g.trails.account = lambda who: "p1" if who in (A, B) else who
        for who in (A, B, A, C):
            self.do(who, "market.shop", FOOD, 1)
        self.assertEqual(self.m.crowd[1:], (2, 0))
        self.w.advance(168)
        self.do(A, "market.shop", FOOD, 1)
        self.assertEqual(self.m.crowd[1:], (1, 2))
        self.w.advance(168 * 3)
        self.do(A, "market.shop", FOOD, 1)
        self.assertEqual(self.m.crowd[1:], (1, 0))


if __name__ == "__main__":
    unittest.main()
