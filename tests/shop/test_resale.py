"""Revente entre joueurs : la boutique est reliée à une vraie partie, avec sa banque et son grand livre de l'or."""
from unittest.mock import patch

from tools.estate.world import World
from tools.shop.catalog import Catalog, Refused
from tools.shop.ledger import DAY, Ledger
from tools.shop.payment import Gate
from tools.shop.resale import Deed, KEPT, LIVE, OPEN as LISTED, SOLD, TAKEN, UNDONE, copy_of
from tools.shop.store import Store
from tests.shop.fake import Case, KEY, ME, OPEN, OTHER, SELLER, SHUT, START, Stall, opened

SWORD, AXE, STAFF, BELL, BOW = "shop_stag_beetle_sword", "shop_horn_beetle_axe", "shop_grasshopper_staff", "shop_bumblebee_bell", "shop_damselfly_bow"
OUTFIT, MOUNT, SET, PASSING = "shop_test_flight", "shop_bow_tail", "shop_set_kitemakers", "shop_mayfly_outfit"
THIRD = "a:tiers"


class ResaleCase(Case):
    """ME, adulte, a une boutique ouverte et 2 000 or au Comptoir ; OTHER et THIRD aussi."""
    desk = Stall

    def setUp(self):
        super().setUp()
        self.d.join(THIRD, "c:tiers")
        self.x = self.s.resale

    def tearDown(self):
        super().tearDown()
        self.assertEqual((self.d.w.audit(), self.x.outbox, self.x.stuck), ([], {}, {}))

    def copy(self, order, piece=SWORD):
        return copy_of(order, piece)

    def pages(self, who):
        return {name: self.d.do(name, who=who) for name in ("resale.browse", "resale.mine", "shop.owned")}


class TradeTest(ResaleCase):
    def test_from_listing_to_the_last_day(self):
        order = self.d.owns(SWORD)
        sale = self.d.sell(SWORD, 450)
        self.assertEqual((self.s.looks(ME), self.d.gold(ME)), ([], 2000), "une pièce en vente ne se porte plus")
        offer, = self.d.do("resale.browse", who=OTHER)["offers"]
        self.assertEqual((offer["id"], offer["gold"], offer["price"], offer["count"], offer["hands"], offer["made"], offer["owned"]), (SWORD, 450, "450 or", 1, 1, "1er janvier 2027", False))
        row = self.d.take(SWORD, 450)
        self.assertEqual((row["sale"], row["state"], row["price"], row["net"]), (sale, KEPT, "450 or", None))
        self.assertEqual((self.s.looks(OTHER), self.d.gold(OTHER), self.d.gold(ME), self.d.till.escrow()), ([SWORD], 1550, 2000, {"v1.1": 450}), "l'acheteur la porte tout de suite, l'or attend")
        self.assertEqual(self.d.do("shop.wear", SWORD, who=OTHER), {"weapon:blade": SWORD})
        self.d.wait(days=7, seconds=-1)
        self.assertEqual((self.x.sales[sale].phase, self.d.gold(ME)), (KEPT, 2000))
        self.d.wait(1)
        self.assertEqual((self.x.sales[sale].phase, self.d.gold(ME), self.d.w.burned, self.d.till.escrow()), (SOLD, 2405, 45, {}), "10 % détruits")
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.x.deeds[self.copy(order)].hands), ([], [SWORD], 2))
        self.assertEqual(self.x.history(self.copy(order)), [(START, ME), (self.s.now, OTHER)], "l'historique, pour l'équipe seulement")
        self.assertEqual((self.d.till.slips, self.d.game.bank.dear), ({"v1.1": ("paid", "c:autre", 0)}, {}))

    def test_a_dear_sale_is_watched_like_the_others(self):
        """La banque garde la trace des grosses ventes, pour voir deux personnes qui se passent toujours le même objet."""
        self.d.owns(SWORD)
        self.d.sell(SWORD, 1500)
        self.d.take(SWORD, 1500)
        self.d.wait(days=7)
        self.assertEqual(self.d.game.bank.dear, {"c:moi": ((self.d.w.now, "c:autre", 1500),)})

    def test_someone_without_a_coin_can_sell_but_not_buy(self):
        till = self.d.till
        self.d.w.levels["c:sans-or"] = 8
        self.assertEqual((till.purse("c:sans-or"), till.bar("c:sans-or"), till.bar("c:sans-or", 90)), (0, None, "Il te manque 90 or au Comptoir"))

    def test_the_first_owner_may_buy_it_again(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.no("shop.quote", SWORD, text="Tu as déjà cette pièce")
        self.d.take(SWORD)
        self.no("shop.quote", SWORD, text="Tu as déjà cette pièce")    # la vente peut encore être annulée : la pièce reviendrait
        self.d.wait(days=7)
        self.d.buy(SWORD)
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER)), ([SWORD], [SWORD]))

    def test_a_second_hand_copy_moves_on_the_same_way(self):
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=29)
        self.no("resale.sell", SWORD, 450, 405, who=OTHER, text="Cette pièce se revend à partir du")
        self.d.wait(days=1)                                          # trente jours après son achat, pas après la fin de l'attente
        self.d.sell(SWORD, 600, who=OTHER)
        self.assertEqual(self.d.do("resale.browse", who=THIRD)["offers"][0]["hands"], 2)
        self.d.take(SWORD, 600, who=THIRD)
        self.d.wait(days=7)
        self.assertEqual((self.x.deeds[self.copy(order)], self.s.looks(THIRD)), (Deed(THIRD, self.s.now - 7 * DAY, 3), [SWORD]))
        self.assertEqual(self.x.held, {THIRD: (self.copy(order),)})
        self.assertEqual([who for _, who in self.x.history(self.copy(order))], [ME, OTHER, THIRD])
        self.assertEqual((self.d.gold(ME), self.d.gold(OTHER), self.d.gold(THIRD)), (2405, 2000 - 450 + 540, 1400))

    def test_the_cheapest_then_the_oldest_and_never_mine(self):
        """L'acheteur dit une pièce et un prix. Il ne choisit pas son vendeur, et n'apprend pas qui il est."""
        for who, amount in ((ME, 500), (OTHER, 450), (THIRD, 450)):
            if who != ME:
                self.d.do("shop.cap", 10000, who=who)
            self.d.buy(SWORD, who)
        self.d.wait(days=31)
        sales = [self.d.sell(SWORD, amount, who) for who, amount in ((ME, 500), (OTHER, 450), (THIRD, 450))]
        offer, = self.d.do("resale.browse", who=OTHER)["offers"]
        self.assertEqual((offer["gold"], offer["count"], offer["owned"]), (450, 2, True))
        buyer = self.d.join("a:quatre", "c:quatre")
        self.assertEqual(self.d.do("resale.browse", who=buyer)["offers"][0]["count"], 3)
        self.no("resale.buy", SWORD, 500, who=buyer, text="Le prix a changé")
        self.assertEqual(self.d.take(SWORD, 450, buyer)["sale"], sales[1])
        self.assertEqual(self.d.take(SWORD, 450, self.d.join("a:cinq", "c:cinq"))["sale"], sales[2])
        self.assertEqual(self.d.take(SWORD, 500, self.d.join("a:six", "c:six"))["sale"], sales[0])
        self.no("resale.buy", SWORD, 500, who=self.d.join("a:sept", "c:sept"), text="Personne ne vend cette pièce")

    def test_nobody_learns_who_is_on_the_other_side(self):
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        said = [self.d.take(SWORD)]
        for days in (1, 6):
            self.d.wait(days=days)
            said += [self.pages(who) for who in (ME, OTHER, THIRD)]
        for word in (ME, OTHER, "c:moi", "c:autre", order + ":"):
            self.assertNotIn(word, repr(said))

    def test_a_listing_can_be_taken_back(self):
        self.d.owns(SWORD)
        sale = self.d.sell(SWORD)
        for who in (OTHER, THIRD):
            self.no("resale.cancel", sale, who=who, text="Vente inconnue")
        self.no("resale.cancel", "v9", text="Vente inconnue")
        self.assertEqual(self.d.do("resale.cancel", sale)["status"], "Retirée de la vente")
        self.assertEqual((self.s.looks(ME), self.x.board, self.x.away), ([SWORD], {}, {}))
        self.no("resale.cancel", sale, text="déjà conclue ou arrêtée")
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.no("resale.cancel", "v2", text="déjà conclue ou arrêtée")

    def test_what_each_side_reads(self):
        self.d.owns(SWORD)
        sale = self.d.sell(SWORD)

        def line(who):
            row, = self.d.do("resale.mine", who=who)["sales"]
            return row["role"], row["state"], row["status"], row["net"], row["until"]
        self.assertEqual(line(ME), ("seller", LISTED, "En vente", 405, None))
        self.d.take(SWORD)
        self.assertEqual(line(ME), ("seller", KEPT, "Vendue : 405 or arrivent le 9 février 2027", 405, "2027-02-08T00:00:00Z"))
        self.assertEqual(line(OTHER), ("buyer", KEPT, "À toi. La vente devient définitive le 9 février 2027", None, "2027-02-08T00:00:00Z"))
        self.d.wait(days=7)
        self.assertEqual((line(ME), line(OTHER)), (("seller", SOLD, "Vendue : 405 or reçus", 405, None), ("buyer", SOLD, "À toi", None, None)))
        self.assertEqual(self.d.do("resale.mine")["limits"], "Sur 30 jours : 1 vente sur 4, et 405 or sur 2\u202f000 or. Une pièce plus chère se vend seule.")
        self.assertEqual(self.d.do("shop.owned")["orders"][0]["resold"], ["Lucane"])
        self.assertEqual(self.d.do("resale.mine", who=THIRD)["sales"], [])
        self.assertEqual(self.x.sales[sale].phase, SOLD)

    def test_my_pieces_with_their_price_range_and_what_blocks_them(self):
        self.d.buy(SWORD)
        self.d.buy(OUTFIT)
        page = self.d.do("resale.mine")
        self.assertEqual([(p["id"], p["bar"], p["range"], p["low"], p["high"], p["usual"]) for p in page["pieces"]], [
            (SWORD, "Cette pièce se revend à partir du 1er février 2027", "De 90 or à 1\u202f500 or", 90, 1500, None),
            (OUTFIT, "Cette pièce se revend à partir du 1er février 2027", "De 200 or à 3\u202f000 or", 200, 3000, None)])
        self.assertEqual((page["open"], page["bar"], page["recover"], page["fee_percent"], page["protect_days"]), (True, None, False, 10, 7))
        self.d.wait(days=30)
        self.d.sell(SWORD)
        page = self.d.do("resale.mine")
        self.assertEqual([p["bar"] for p in page["pieces"]], ["Cette pièce est déjà en vente", None])
        self.assertTrue(page["recover"])


class RuleTest(ResaleCase):
    def test_thirty_days_to_the_second(self):
        self.d.buy(SWORD)
        self.d.wait(days=30, seconds=-1)
        self.no("resale.sell", SWORD, 450, 405, text="à partir du 1er février 2027")
        self.d.wait(1)
        self.d.sell(SWORD)

    def test_only_an_adult_sells_and_anyone_may_buy(self):
        self.d.owns(SWORD)
        for adult in (None, False):
            self.s.facts(ME, adult=adult, parent=True)
            self.no("resale.sell", SWORD, 450, 405, text="Vendre est réservé aux adultes")
            self.assertEqual(self.d.do("resale.mine")["pieces"][0]["bar"], "Vendre est réservé aux adultes")
        self.s.facts(ME, adult=True)
        self.d.sell(SWORD)
        self.s.facts(OTHER, adult=None)                              # l'or du jeu se gagne en jouant : un mineur peut le dépenser
        self.s.facts(ME, adult=None)
        self.assertEqual(self.d.do("resale.browse", who=OTHER)["offers"], [], "l'offre attend si l'âge du vendeur n'est plus établi")
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Personne ne vend")
        self.s.facts(ME, adult=True)
        self.d.take(SWORD)

    def test_only_what_i_own_and_only_once(self):
        self.no("resale.sell", SWORD, 450, 405, text="Cette pièce n’est pas à toi")
        self.d.owns(SWORD)
        for piece in (AXE, "shop_nothing", SET):
            self.no("resale.sell", piece, 450, 405, text="Cette pièce n’est pas à toi")
        self.no("resale.sell", SWORD, 450, 405, who=OTHER, text="Cette pièce n’est pas à toi")
        self.d.sell(SWORD)
        self.no("resale.sell", SWORD, 450, 405, text="déjà en vente")
        self.d.take(SWORD)
        self.no("resale.sell", SWORD, 450, 405, text="déjà en vente")
        self.no("resale.sell", SWORD, 450, 405, who=OTHER, text="Cette pièce n’est pas à toi")
        self.d.wait(days=7)
        self.no("resale.sell", SWORD, 450, 405, text="Cette pièce n’est pas à toi")

    def test_a_piece_on_sale_cannot_be_returned(self):
        """Rétractation : le délai est fini bien avant qu'une pièce puisse se vendre. Le refus reste écrit pour le jour où un réglage changerait."""
        self.assertGreater(self.s.rules["resale"]["hold_days"], self.s.rules["withdrawal_days"] + self.s.rules["withdrawal_margin_days"])
        order = self.d.owns(SWORD)
        with patch.object(self.s, "_until", lambda o: self.s.now + 1):
            self.d.sell(SWORD)
            self.no("shop.withdraw", order, text="Une pièce de cette commande est en vente, ou déjà revendue")
            self.d.take(SWORD)
            self.d.wait(days=7)
            self.no("shop.withdraw", order, text="Une pièce de cette commande est en vente, ou déjà revendue")

    def test_price_bounds_and_the_fee_shown(self):
        self.d.owns(SWORD)
        for amount in (89, 1501, 0, -5, 10 ** 9):
            self.no("resale.sell", SWORD, amount, amount, text="Pour cette pièce, le prix va de 90 or à 1\u202f500 or")
        for net in (406, 404, 450, 0):
            self.no("resale.sell", SWORD, 450, net, text="Les frais ont changé")
        self.assertEqual([self.x.fee(n) for n in (2, 90, 91, 100, 101, 1500)], [1, 9, 10, 10, 11, 150], "arrondis à l'or supérieur")
        self.d.sell(SWORD, 90)
        self.d.do("resale.cancel", "v1")
        self.d.sell(SWORD, 1500)

    def test_four_sales_a_month(self):
        self.d.buy(SET)
        self.d.wait(days=31)
        for n, piece in enumerate((SWORD, AXE, STAFF, BELL)):
            self.d.sell(piece, 100)
        self.no("resale.sell", BOW, 100, 90, text="Tu as déjà 4 ventes sur 30 jours")
        self.d.do("resale.cancel", "v4")                             # retirée : elle ne compte plus
        self.d.sell(BOW, 100)
        for piece in (SWORD, AXE, STAFF):
            self.d.take(piece, 100)
        self.no("resale.sell", BELL, 100, 90, text="Tu as déjà 4 ventes")
        self.d.wait(days=30, seconds=-1)
        self.no("resale.sell", BELL, 100, 90, text="Tu as déjà 4 ventes")
        self.d.wait(1)                                               # trente jours après l'achat des trois premières
        self.d.sell(BELL, 100)

    def test_two_thousand_gold_a_month_or_one_dearer_piece(self):
        """La limite qui garde la revente « un peu » payante : elle vaut pour l'or reçu, quel que soit l'argent dépensé."""
        self.d.buy(SET)
        self.d.wait(days=31)
        self.d.sell(OUTFIT, 3000)                                    # 2 700 or pour une seule pièce : permis
        self.no("resale.sell", SWORD, 90, 81, text="Avec tes autres ventes, cela ferait plus de 2\u202f000 or sur 30 jours")
        self.d.do("resale.cancel", "v1")
        self.d.sell(SWORD, 1500)                                     # 1 350
        self.no("resale.sell", AXE, 724, 651, text="plus de 2\u202f000 or")
        self.d.sell(AXE, 723)                                        # 650 de plus : 2 000 tout juste
        self.assertIn("2 ventes sur 4, et 2\u202f000 or sur 2\u202f000 or", self.d.do("resale.mine")["limits"])
        self.no("resale.sell", STAFF, 90, 81, text="plus de 2\u202f000 or")
        self.d.take(SWORD, 1500)
        self.d.wait(days=30)                                         # la première date de trente jours, l'autre est toujours en vente
        self.assertEqual(self.x._gains(ME), 650)
        self.d.sell(STAFF, 90)

    def test_eight_purchases_a_month(self):
        self.d.buy(SET)
        self.d.wait(days=31)
        with patch.dict(self.s.rules["resale"], purchases_max=2):
            self.assertEqual(self.d.do("resale.browse", who=OTHER)["left"], 2)
            for piece in (SWORD, AXE, STAFF):
                self.d.sell(piece, 100)
            self.d.take(SWORD, 100)
            self.d.take(AXE, 100)
            page = self.d.do("resale.browse", who=OTHER)
            self.assertEqual((page["left"], page["bar"]), (0, "Tu as déjà 2 achats sur 30 jours"))
            self.no("resale.buy", STAFF, 100, who=OTHER, text="Tu as déjà 2 achats sur 30 jours")
            self.d.wait(days=30)
            self.d.take(STAFF, 100)

    def test_the_buyer_pays_like_a_transfer(self):
        """Mêmes règles que l'envoi d'or : niveau, verrou, or au Comptoir et limite du jour."""
        self.d.owns(SWORD)
        self.d.sell(SWORD, 1500)
        w, bank = self.d.w, self.d.game.bank
        for change, text in (
            (lambda: w.levels.update({"c:autre": 7}), "La revente s’ouvre au niveau 8, comme les envois"),
            (lambda: w.levels.update({"c:autre": 24}), "Cet achat passe ta limite d’envoi : il te reste 1\u202f440 or aujourd’hui"),
            (lambda: w.levels.update({"c:autre": 25}) or bank.guarded.update({"c:autre": w.now + 1}), "Ton compte au Comptoir est verrouillé"),
            (lambda: bank.guarded.clear() or w.apply(w.pay, "b:c:autre", "c:autre", 501, "essai"), "Il te manque 1 or au Comptoir"),
        ):
            change()
            before = dict(w.gold)
            self.no("resale.buy", SWORD, 1500, who=OTHER, text=text)
            self.assertEqual(w.gold, before)
        w.apply(w.pay, "c:autre", "b:c:autre", 1, "essai")
        self.d.take(SWORD, 1500)
        self.assertEqual((bank.left("c:autre"), self.d.gold(OTHER)), (0, 0), "l'achat entier compte dans la limite d'envoi")

    def test_the_seller_needs_the_same_level_and_an_unlocked_account(self):
        self.d.owns(SWORD)
        self.d.w.levels["c:moi"] = 7
        self.no("resale.sell", SWORD, 450, 405, text="s’ouvre au niveau 8")
        self.d.w.levels["c:moi"] = 8
        self.d.game.bank.guarded["c:moi"] = self.d.w.now + 1
        self.no("resale.sell", SWORD, 450, 405, text="verrouillé")
        self.d.game.bank.guarded.clear()
        self.d.sell(SWORD)

    def test_not_in_a_fight_and_not_without_a_character(self):
        self.d.owns(SWORD)
        self.s.wardrobe.enter(ME, "c:moi", "blade", fighting=True)
        self.no("resale.sell", SWORD, 450, 405, text="Pas pendant un combat")
        self.s.wardrobe.enter(ME, "c:moi", "blade")
        self.d.sell(SWORD)
        self.no("resale.buy", SWORD, 450, who="a:nouveau", text="Entre d’abord en jeu")
        self.assertEqual(self.d.do("resale.browse", who="a:nouveau")["purse"], 0)
        self.s.wardrobe.enter(OTHER, "c:autre", "blade", fighting=True)
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Pas pendant un combat")

    def test_one_copy_of_each_piece_per_account(self):
        self.d.do("shop.cap", 10000, who=OTHER)
        self.d.buy(SWORD)
        self.d.buy(SWORD, OTHER)
        self.d.wait(days=31)
        self.d.sell(SWORD)
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Tu as déjà cette pièce")
        self.d.buy(AXE)
        self.d.wait(days=31)
        self.d.sell(AXE)
        order = self.d.order(AXE, OTHER)                             # commandée et pas encore payée : elle peut encore arriver
        self.no("resale.buy", AXE, 450, who=OTHER, text="ta commande est en cours")
        self.d.give_up(order, OTHER)
        self.d.take(AXE)
        self.no("shop.quote", AXE, who=OTHER, text="Tu as déjà cette pièce")

    def test_the_usual_price_is_the_middle_one_of_eight_sellers(self):
        amounts = (100, 110, 120, 130, 140, 150, 1400, 1500)
        sellers = [self.d.join("a:v%d" % n, "c:v%d" % n) for n in range(9)]
        for who in sellers:
            self.d.do("shop.cap", 10000, who=who)
            self.d.buy(SWORD, who)
        self.d.wait(days=31)
        for n, (who, amount) in enumerate(zip(sellers, amounts)):
            self.assertEqual((self.x.usual(SWORD), self.x.bounds(SWORD)), (None, (90, 1500)))
            self.d.sell(SWORD, amount, who)
            self.d.take(SWORD, amount, self.d.join("a:a%d" % n, "c:a%d" % n))
        self.d.wait(days=7, seconds=-1)
        self.assertIsNone(self.x.usual(SWORD), "une vente encore réversible ne compte pas")
        self.d.wait(1)
        self.assertEqual((self.x.usual(SWORD), self.x.bounds(SWORD)), (130, (43, 390)), "deux ventes hors de prix ne déplacent pas le prix du milieu")
        page = next(p for p in self.d.do("resale.mine", who=sellers[8])["pieces"])
        self.assertEqual((page["usual"], page["range"]), ("130 or", "De 43 or à 390 or"))
        self.no("resale.sell", SWORD, 391, 351, who=sellers[8], text="de 43 or à 390 or")
        self.d.sell(SWORD, 390, sellers[8])
        self.assertEqual(self.d.do("resale.browse", who=ME)["offers"][0]["usual"], "130 or")
        self.d.wait(days=23, seconds=-1)
        self.assertEqual(self.x.usual(SWORD), 130)
        self.d.wait(1)                                               # trente jours après l'achat : trop ancien pour dire un prix
        self.assertEqual((self.x.usual(SWORD), self.x.bounds(SWORD)), (None, (90, 1500)))

    def test_the_middle_price_of_an_odd_or_even_count(self):
        for amounts, usual in ((range(10, 100, 10), 50), (range(10, 90, 10), 40), (range(10, 80, 10), None)):
            self.x.past[SWORD] = tuple((self.s.now, a) for a in amounts)
            self.assertEqual(self.x.usual(SWORD), usual)
        self.x.past = {}

    def test_only_the_last_twenty_sales_say_the_price(self):
        rows = tuple((self.s.now, amount) for amount in [1000] * 20 + [100] * 20)
        self.x.past[SWORD] = rows[-20:]
        self.d.owns(SWORD)
        self.x.past[SWORD] = tuple((self.s.now, a) for _, a in rows[-20:])
        self.d.sell(SWORD, 300)
        self.d.take(SWORD, 300)
        self.d.wait(days=7)
        self.assertEqual((len(self.x.past[SWORD]), self.x.past[SWORD][-1][1]), (20, 300))
        self.x.past = {}

    def test_a_price_never_falls_so_low_that_fees_take_all(self):
        self.d.owns(SWORD)
        self.x.past[SWORD] = tuple((self.s.now, 2) for _ in range(8))
        self.assertEqual(self.x.bounds(SWORD), (2, 6))
        self.d.sell(SWORD, 2)
        self.d.take(SWORD, 2)
        self.assertEqual(self.s.audit(), [])
        self.d.wait(days=7)
        self.assertEqual((self.d.gold(ME), self.d.w.burned), (2001, 1))
        self.x.past = {}

    def test_malformed_requests(self):
        self.d.owns(SWORD)
        for args in ((), (SWORD,), (SWORD, 450), (SWORD, "450", 405), (SWORD, 450.0, 405), (SWORD, True, 405), (SWORD, 450, 405, 1), ([SWORD], 450, 405)):
            self.no("resale.sell", *args, text="mal formée")
        for args in ((), (SWORD,), (SWORD, None), (SWORD, 450, OTHER)):
            self.no("resale.buy", *args, text="mal formée", who=OTHER)
        self.no("resale.recover", 1, text="mal formée")


class ClosedTest(ResaleCase):
    def test_nothing_without_the_game(self):
        shop = Store(OPEN, START, Gate(KEY), SELLER)
        self.assertEqual((shop.resale.open, shop.resale.browse(ME)), (False, {"open": False, "text": "La revente n’est pas ouverte"}))
        self.assertEqual((shop.resale.mine(ME)["open"], shop.resale.mine(ME)["bar"], shop.audit()), (False, "La revente n’est pas ouverte", []))
        self.refused(shop.resale.sell, ME, SWORD, 450, 405, text="La revente n’est pas ouverte")

    def test_closing_stops_new_sales_and_finishes_the_others(self):
        self.d.buy(SET)
        self.d.wait(days=31)
        for piece in (SWORD, AXE, STAFF):
            self.d.sell(piece, 100)
        self.d.take(SWORD, 100)
        self.d.take(AXE, 100)
        self.s.renew(SHUT)
        self.assertEqual(self.d.do("resale.browse", who=OTHER), {"open": False, "text": "La revente n’est pas ouverte"})
        self.no("resale.sell", BELL, 100, 90, text="La revente n’est pas ouverte")
        self.no("resale.buy", STAFF, 100, who=OTHER, text="La revente n’est pas ouverte")
        self.d.do("resale.cancel", "v3")
        self.d.wait(days=7)
        self.assertEqual((self.d.gold(ME), self.s.looks(OTHER)), (2180, [AXE, SWORD]))


class ProtectTest(ResaleCase):
    def test_it_was_not_me_as_a_seller(self):
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=6)
        answer = self.d.do("resale.recover")
        self.assertEqual([row["status"] for row in answer["undone"]], ["Annulée : un des deux comptes a dit « Ce n’était pas moi »"])
        self.assertEqual(answer["text"], "Tu as annulé des ventes : la revente se rouvre le 10 mars 2027")
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.d.gold(ME), self.d.gold(OTHER), self.d.w.burned), ([SWORD], [], 2000, 2000, 0), "la pièce et l'or reviennent, sans frais")
        self.assertNotIn(self.copy(order), self.x.deeds)
        self.no("resale.sell", SWORD, 450, 405, text="Tu as annulé des ventes")
        self.no("resale.recover", text="Aucune vente ni aucun achat récent")
        self.d.wait(days=30, seconds=-1)
        self.no("resale.sell", SWORD, 450, 405, text="Tu as annulé des ventes")
        self.d.wait(1)
        self.d.sell(SWORD)

    def test_it_was_not_me_as_a_buyer(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.do("shop.wear", SWORD, who=OTHER)
        self.d.do("resale.recover", who=OTHER)
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.s.wardrobe.shown("c:autre"), self.d.gold(OTHER)), ([SWORD], [], {}, 2000))
        self.d.sell(SWORD)
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Tu as annulé des ventes")
        self.d.take(SWORD, who=THIRD)                                # le vendeur, lui, n'est pas puni

    def test_open_listings_come_back_too(self):
        self.d.buy(SET)
        self.d.wait(days=31)
        self.d.sell(SWORD)
        self.d.sell(AXE)
        self.d.take(SWORD)
        self.assertEqual(len(self.d.do("resale.recover")["undone"]), 2)
        self.assertEqual((self.x.board, self.x.away, self.x.kept, self.d.till.escrow()), ({}, {}, {}, {}))

    def test_a_concluded_sale_stays(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        for who in (ME, OTHER):
            self.no("resale.recover", who=who, text="Aucune vente ni aucun achat récent")
        self.assertFalse(self.d.do("resale.mine")["recover"])

    def test_each_use_closes_the_resale_twice_as_long(self):
        """Un secours, pas une façon d'emprunter une pièce sept jours pour rien."""
        self.d.owns(SWORD)
        days = []
        for _ in range(6):
            self.d.sell(SWORD)
            self.d.take(SWORD)
            self.d.do("resale.recover", who=OTHER)
            days.append((self.s.accounts[OTHER].resale_from - self.s.now) // DAY)
            self.d.wait(days=days[-1])
        self.assertEqual(days, [30, 60, 120, 240, 480, 480])

    def test_a_purchased_look_is_never_in_a_bag(self):
        """Mort et pillage : ce qui tombe est l'arme du jeu. L'apparence n'y est pas ; elle revient sur la prochaine arme de la même classe."""
        self.d.owns(SWORD)
        self.d.do("shop.wear", SWORD)
        w = self.d.w
        blade = next(i for i, item in sorted(w.rules.items.items()) if item.get("class") == "blade") if any("class" in item for item in w.rules.items.values()) else next(iter(w.rules.items))
        w.grant("c:moi", items=((blade, 1),))
        w.apply(w.move, "c:moi", "c:tiers", blade, 1, "essai")       # il meurt, un autre joueur ramasse son arme
        self.s.wardrobe.enter(ME, "c:moi", "axe")
        self.assertEqual((self.s.wardrobe.shown("c:moi"), self.s.wardrobe.shown("c:tiers"), self.s.looks(ME)), ({}, {}, [SWORD]))
        self.s.wardrobe.enter(ME, "c:moi", "blade")
        self.assertEqual(self.s.wardrobe.shown("c:moi"), {"weapon:blade": SWORD})
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.assertFalse([item for _, item in w.items if item.startswith("shop_")], "aucune pièce achetée n'entre dans le grand livre des objets")
        for piece in OPEN.products:
            with self.assertRaises(ValueError):
                w.apply(w.move, "c:autre", "c:tiers", piece, 1, "essai")


class DisputeTest(ResaleCase):
    """L'achat d'origine est remboursé ou contesté pendant que la pièce se revend."""

    def listed(self, *steps):
        order = self.d.owns(SWORD)
        self.d.buy(AXE)
        for step in steps:
            step()
        return order

    def test_while_it_is_on_sale(self):
        order = self.listed(lambda: self.d.sell(SWORD))
        self.d.tell(order, "Chargedback")
        self.assertEqual((self.s.looks(ME), self.x.sales["v1"].why, self.d.do("resale.browse", who=OTHER)["offers"]), ([AXE], "frozen", []))
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Personne ne vend cette pièce")

    def test_while_the_sale_can_still_be_undone(self):
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD))
        self.d.tell(order, "Refunded")
        row, = self.d.do("resale.mine", who=OTHER)["sales"]
        self.assertEqual((row["state"], row["status"]), (UNDONE, "Annulée : l’achat d’origine a été remboursé ou contesté"))
        self.d.wait(1)
        self.assertEqual((self.s.looks(OTHER), self.d.gold(OTHER), self.d.gold(ME), self.s.orders[order].review), ([], 2000, 2000, None))

    def test_after_it_was_concluded(self):
        """L'acheteur a payé de bonne foi : il garde la pièce. Une personne voit combien d'or le premier acheteur en a tiré."""
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD), lambda: self.d.wait(days=7))
        self.d.wait(days=70)
        self.s.forget()                                              # la vente est oubliée, le journal ne l'est pas
        self.assertEqual(self.x.sales, {})
        self.d.tell(order, "Chargedback")
        self.assertEqual((self.s.looks(OTHER), self.s.orders[order].review, self.s.accounts[ME].frozen), ([SWORD], "déjà revendue pour 405 or", order))
        self.d.decide("accept", order)
        self.d.decide("thaw", ME)

    def test_the_team_cancels_an_order_already_resold(self):
        """Annuler rend l'argent. Si la pièce a déjà rapporté de l'or, une personne doit le savoir avant que l'argent parte."""
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD), lambda: self.d.wait(days=7))
        self.d.decide("cancel", order)
        self.assertEqual(([row["review"] for row in self.s.refunds()], self.d.pay_back(), self.s.looks(OTHER)), (["déjà revendue pour 405 or"], 0, [SWORD]))
        self.d.decide("accept", order)
        self.assertEqual((self.d.pay_back(), self.s.refunds(), self.s.to_review()["orders"]), (1, [], {}))

    def test_a_bundle_partly_resold(self):
        order = self.d.buy(SET)
        self.d.wait(days=31)
        for piece in (SWORD, AXE, STAFF):
            self.d.sell(piece, 100)
        self.d.take(SWORD, 100)
        self.d.wait(days=7)
        self.d.take(AXE, 100)
        self.d.tell(order, "Refunded")
        self.x.flush()
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.d.gold(ME), self.d.gold(OTHER)), ([], [SWORD], 2090, 1900))
        self.assertEqual({x.id: x.phase for x in self.x.sales.values()}, {"v1": SOLD, "v2": UNDONE, "v3": UNDONE})
        self.assertEqual(self.s.orders[order].review, "déjà revendue pour 90 or")
        self.d.decide("accept", order)

    def test_a_copy_already_resold_is_nobody_else_s_problem(self):
        """La commande d'origine tombe pendant que le deuxième propriétaire revend : sa vente continue."""
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=30)
        self.d.sell(SWORD, 600, who=OTHER)
        self.d.take(SWORD, 600, who=THIRD)
        self.d.tell(order, "Chargedback")
        self.assertEqual(self.x.sales["v2"].phase, KEPT)
        self.d.wait(days=7)
        self.assertEqual((self.s.looks(THIRD), self.d.gold(OTHER), self.s.orders[order].review), ([SWORD], 2090, "déjà revendue pour 405 or"))
        self.d.decide("accept", order)
        self.d.decide("thaw", ME)

    def test_only_what_the_first_buyer_earned_is_told(self):
        order = self.d.owns(SWORD)
        for who, amount, buyer in ((ME, 450, OTHER), (OTHER, 600, THIRD)):
            self.d.sell(SWORD, amount, who)
            self.d.take(SWORD, amount, buyer)
            self.d.wait(days=30)
        self.d.tell(order, "Refunded")
        self.assertEqual((self.s.orders[order].review, self.s.looks(THIRD)), ("déjà revendue pour 405 or", [SWORD]))
        self.d.decide("accept", order)

    def test_the_gold_of_a_frozen_account_waits_for_a_person(self):
        self.d.buy(SET)
        other = self.d.buy("shop_headband_sword")
        self.d.wait(days=31)
        for piece in (SWORD, AXE):
            self.d.sell(piece, 100)
        self.d.take(SWORD, 100)
        self.d.tell(other, "Chargedback")                            # une autre commande que celle de la pièce vendue
        self.assertEqual((self.x.sales["v1"].phase, self.x.sales["v2"].why), (KEPT, "frozen"))
        self.d.wait(days=20)
        self.assertEqual((self.x.sales["v1"].phase, self.d.gold(ME), self.s.looks(OTHER)), (KEPT, 2000, [SWORD]), "l'acheteur garde la pièce, l'or attend")
        for command, args in (("resale.sell", (AXE, 100, 90)), ("resale.buy", (AXE, 100))):
            self.no(command, *args, text="Un paiement de ce compte est contesté")
        self.d.decide("thaw", ME)
        self.d.wait(1)
        self.assertEqual((self.x.sales["v1"].phase, self.d.gold(ME)), (SOLD, 2090))

    def test_a_piece_under_review_is_neither_sold_nor_concluded(self):
        order = self.d.owns(SWORD)
        self.d.tell(order, "PartialRefund", refunded_cents=100)
        self.no("resale.sell", SWORD, 450, 405, text="Une personne vérifie le paiement de cette pièce")
        self.d.decide("accept", order)
        self.d.sell(SWORD)
        self.d.tell(order, "PartialRefund", refunded_cents=200)
        self.assertEqual(self.d.do("resale.browse", who=OTHER)["offers"], [])
        self.no("resale.buy", SWORD, 450, who=OTHER, text="Personne ne vend")
        self.d.decide("accept", order)
        self.d.take(SWORD)
        self.d.tell(order, "PartialRefund", refunded_cents=300)
        self.d.wait(days=10)
        self.assertEqual(self.x.sales["v1"].phase, KEPT)
        self.d.decide("accept", order)
        self.d.wait(1)
        self.assertEqual(self.x.sales["v1"].phase, SOLD)

    def test_a_person_can_cancel_the_order(self):
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD))
        self.d.decide("cancel", order)
        self.x.flush()
        self.assertEqual((self.s.looks(OTHER), self.d.gold(OTHER), self.x.sales["v1"].why), ([], 2000, "order"))


class OnceTest(ResaleCase):
    """Une panne à n'importe quel moment : rien ne se perd et rien ne se fait deux fois."""

    def test_the_same_request_twice(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        key = "%d:achat" % (self.s.now // DAY)
        first = self.d.take(SWORD, key=key)
        self.assertEqual((self.d.take(SWORD, key=key), self.d.gold(OTHER), len(self.x.sales)), (first, 1550, 1))
        self.d.wait(days=1)
        self.d.do("resale.recover", who=OTHER)
        self.assertEqual(self.d.take(SWORD, key=key)["state"], UNDONE, "elle dit l'état du moment, elle n'achète pas de nouveau")
        self.assertEqual(self.d.gold(OTHER), 2000)

    def test_gold_spent_between_the_click_and_the_payment(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        key = "%d:achat" % (self.s.now // DAY)
        w, take = self.d.w, self.d.till.take

        def late(ref, who, amount):
            w.apply(w.pay, "b:" + who, "c:tiers", self.d.gold(OTHER), "essai")
            return take(ref, who, amount)
        with patch.object(self.d.till, "take", late):
            self.refused(self.d.take, SWORD, key=key, text="L’achat n’a pas abouti : rien n’a été payé")
        x = self.x.sales["v1"]
        self.assertEqual((x.phase, x.buyer, x.payer, x.since, x.until, self.s.looks(OTHER), self.x.of), (LISTED, None, None, None, None, [], {ME: ("v1",)}))
        self.refused(self.d.take, SWORD, key=key, text="L’achat n’a pas abouti")          # la même demande ne retente pas
        w.grant("b:c:autre", gold=450)
        self.assertEqual((self.d.take(SWORD)["state"], x.ref), (KEPT, "v1.2"), "un nouvel achat a sa propre référence")

    def story(self, fails=None):
        """Une histoire qui passe par tous les gestes : mise en vente, retrait, achat, achat refusé, annulation, contestation, fin des sept jours.

        `fails` est le rang de l'écriture qui échoue, dans la boutique ou dans le jeu. On redemande alors, avec la même clé."""
        d, count = Stall(seed=5), [0]

        def weak(real):
            def write(*args, **options):
                real(*args, **options)
                count[0] += 1
                if count[0] == fails:
                    raise MemoryError
            return write

        def again(action, *args, **options):
            for _ in range(3):
                try:
                    return action(*args, **options)
                except MemoryError:
                    pass
                except Refused as refusal:
                    return str(refusal)

        def ask(who, command, *args):
            return again(d.do, command, *args, who=who, key="%d:%s-%s" % (d.store.now // DAY, command, args[0] if args else ""))

        def wait(days, seconds=0):
            d.w.advance(days * 24 + seconds / 3600)
            again(d.store.clock, d.store.now + days * DAY + seconds)
        for who in (ME, THIRD):
            if who == THIRD:
                d.join(THIRD, "c:tiers", gold=350)
            d.do("shop.cap", 10000, who=who)
        first, second = d.buy(SET), d.buy("shop_headband_sword")
        wait(31)
        with patch.object(Ledger, "assign", weak(Ledger.assign)), patch.object(Ledger, "change", weak(Ledger.change)), patch.object(Ledger, "write", weak(Ledger.write)), \
                patch.object(World, "pay", weak(World.pay)), patch.object(World, "assign", weak(World.assign)):
            for piece, amount in ((SWORD, 450), (AXE, 300), (STAFF, 200), (BELL, 100)):
                ask(ME, "resale.sell", piece, amount, amount - d.resale.fee(amount))
            ask(ME, "resale.cancel", "v4")
            ask(OTHER, "resale.buy", SWORD, 450)
            ask(THIRD, "resale.buy", AXE, 300)
            take = d.till.take

            def poor(ref, who, amount):
                """L'or de cet acheteur est parti ailleurs juste avant de payer."""
                if who == "c:autre":
                    d.w.apply(d.w.pay, "b:" + who, "x:ailleurs", d.w.gold["b:" + who], "essai")
                return take(ref, who, amount)
            with patch.object(d.till, "take", poor):
                ask(OTHER, "resale.buy", STAFF, 200)
                again(d.resale.flush)
            again(d.w.apply, lambda: d.w.pay("x:ailleurs", "b:c:autre", d.w.gold["x:ailleurs"], "essai"))
            wait(0, 60)
            again(d.do, "resale.buy", STAFF, 200, who=OTHER, key="%d:encore" % (d.store.now // DAY))
            wait(1)
            ask(THIRD, "resale.recover")
            wait(6)
            again(d.store.notify, *d.provider.seal(d.provider.move(second, "Chargedback"), d.store.now))
            wait(0, 60)
            wait(0, 60)
        return count[0], {
            "looks": [d.store.looks(who) for who in (ME, OTHER, THIRD)], "gold": [d.gold(who) for who in (ME, OTHER, THIRD)], "burned": d.w.burned, "phases": {i: x.phase for i, x in d.resale.sales.items()},
            "audit": d.store.audit() + d.w.audit(), "wait": (d.resale.outbox, d.resale.stuck), "hands": {c: deed.hands for c, deed in d.resale.deeds.items()}, "frozen": d.store.accounts[ME].frozen, "first": d.store.orders[first].phase,
        }

    def test_a_breakdown_at_any_write_changes_nothing(self):
        """La même histoire, autant de fois qu'elle écrit : à chaque fois une autre écriture échoue. La fin est toujours la même."""
        writes, clean = self.story()
        whole = set(OPEN.parts(SET))
        self.assertEqual((clean["looks"], clean["gold"], clean["burned"]), ([sorted(whole - {SWORD, STAFF}), sorted([SWORD, STAFF]), []], [2000 + 405 + 180, 2000 - 650, 350], 65))
        self.assertEqual((clean["phases"], clean["audit"], clean["wait"]), ({"v1": SOLD, "v2": UNDONE, "v3": SOLD, "v4": UNDONE}, [], ({}, {})))
        self.assertGreater(writes, 100)
        for fails in range(1, writes + 1):
            self.assertEqual(self.story(fails)[1], clean, fails)

    def test_what_stays_blocked_is_shown_to_a_person(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        with patch.object(self.d.till, "take", side_effect=ConnectionError("coupé")):
            row = self.d.take(SWORD)
            self.assertEqual((row["state"], row["status"]), (TAKEN, "En cours d’achat"))
            self.assertEqual(self.s.to_review()["stuck"], {"v1.1": "take : ConnectionError('coupé')"})
            self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.s.audit()), ([], [], []), "elle n'est à personne tant qu'on ne sait pas si l'or a été pris")
            self.no("resale.cancel", "v1", text="déjà conclue ou arrêtée")
            self.no("resale.buy", SWORD, 450, who=THIRD, text="Personne ne vend")
        self.d.wait(60)
        self.assertEqual((self.s.to_review()["stuck"], self.s.looks(OTHER), self.d.gold(OTHER)), ({}, [SWORD], 1550))

    def test_undone_while_the_gold_is_being_fetched(self):
        for lost in (False, True):                                   # l'or a pu être pris, ou non : on ne le sait pas encore
            self.setUp()
            self.d.owns(SWORD)
            self.d.sell(SWORD)
            take = self.d.till.take

            def cut(*args):
                if lost:
                    take(*args)
                raise ConnectionError
            with patch.object(self.d.till, "take", cut):
                self.d.take(SWORD)
                self.d.do("resale.recover")
                self.assertEqual((self.x.sales["v1"].phase, self.s.looks(ME)), (UNDONE, [SWORD]))
                self.s.forget(30)
                self.assertIn("v1", self.x.sales, "tant qu'un geste attend, sa vente n'est pas oubliée")
            self.d.wait(60)
            self.assertEqual((self.d.gold(OTHER), self.s.looks(OTHER), self.d.till.slips["v1.1"][0]), (2000, [], "back"))
            self.tearDown()

    def test_the_till_answers_once(self):
        till, w = self.d.till, self.d.w
        self.assertTrue(till.take("v1.1", "c:autre", 450))
        self.assertTrue(till.take("v1.1", "c:autre", 450))
        self.assertEqual((till.escrow(), self.d.gold(OTHER)), ({"v1.1": 450}, 1550))
        self.assertTrue(till.pay("v1.1", "c:moi", 405) and till.pay("v1.1", "c:moi", 405))
        self.assertFalse(till.back("v1.1"))
        self.assertEqual((till.escrow(), self.d.gold(ME), self.d.gold(OTHER), w.burned), ({}, 2405, 1550, 45))
        self.assertFalse(till.take("v2.1", "c:autre", 5000))
        w.grant("b:c:autre", gold=9000)
        self.assertFalse(till.take("v2.1", "c:autre", 5000), "un refus reste un refus : la boutique a déjà remis la pièce en vente")
        self.assertFalse(till.pay("v2.1", "c:moi", 1) or till.back("v2.1"))
        self.assertTrue(till.take("v3.1", "c:autre", 100) and till.back("v3.1") and till.back("v3.1"))
        self.assertFalse(till.pay("v3.1", "c:moi", 90))
        self.assertEqual((till.escrow(), self.d.gold(OTHER), till.audit()), ({}, 1550 + 9000, []))
        till.slips["v3.1"] = ("taken", "c:autre", 100)
        self.assertEqual(till.audit(), ["v3.1 : or en attente différent de ce qui a été noté"])
        till.slips.clear()
        w.grant("r:v9.1", gold=5)
        self.assertEqual(till.audit(), ["v9.1 : or en attente différent de ce qui a été noté"])
        w.apply(w.pay, "r:v9.1", None, 5, "essai")


class UpkeepTest(ResaleCase):
    def test_old_sales_are_forgotten_and_owners_are_not(self):
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.d.wait(days=59)
        self.s.forget()
        self.assertEqual(len(self.x.sales), 1)
        self.d.wait(days=2)
        self.s.forget()
        self.assertEqual((self.x.sales, self.x.of, self.x.past, self.s.looks(OTHER), self.x.deeds[self.copy(order)].owner), ({}, {}, {}, [SWORD], OTHER))
        self.assertEqual([who for _, who in self.x.history(self.copy(order))], [ME, OTHER])
        self.d.sell(SWORD, 450, OTHER)
        self.assertEqual(list(self.x.sales), ["v2"], "un numéro de vente ne resert jamais")

    def test_what_still_counts_is_never_forgotten(self):
        """Même si on demande d'oublier plus vite que la période : les limites du mois et le prix habituel tiennent."""
        self.d.owns(SWORD)
        with patch.dict(self.s.rules["resale"], window_days=60):
            self.d.sell(SWORD)
            self.d.take(SWORD)
            self.d.wait(days=50)
            self.s.forget(30)
            self.assertEqual((len(self.x._recent(ME, "seller")), len(self.x.past[SWORD])), (1, 1))

    def test_a_resold_piece_cannot_vanish_from_the_range(self):
        """Une autre épée prend sa place dans l'atelier : permis seulement quand plus rien ne parle de l'ancienne."""
        new = Catalog(opened(lambda raw: [p.update(id="shop_new_sword", name="Autre") for p in raw["products"] if p["id"] == SWORD]))
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.tell(order, "Refunded")                               # plus personne ne l'a, mais « Mes ventes » la nomme encore
        self.d.wait(60)
        self.refused(self.s.renew, new, text=SWORD + " : déjà vendue")
        self.d.wait(days=61)
        self.s.forget()
        self.s.renew(new)
        self.assertEqual(self.d.do("resale.mine")["sales"], [])

    def test_a_copy_in_someone_s_hands_keeps_its_kind(self):
        new = Catalog(opened(lambda raw: [p.update(id="shop_new_sword", name="Autre") for p in raw["products"] if p["id"] == SWORD]))
        order = self.d.owns(SWORD)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.d.tell(order, "Refunded")
        self.d.decide("accept", order)
        self.d.wait(days=61)
        self.s.forget()
        self.refused(self.s.renew, new, text=SWORD + " : déjà vendue")
        self.assertEqual(self.s.looks(OTHER), [SWORD])

    def test_every_fault_is_named(self):
        """L'audit lui-même : chaque faute qu'il promet de voir est commise à la main."""
        self.d.buy(SET)
        self.d.do("shop.cap", 10000, who=THIRD)
        self.d.buy(SWORD, THIRD)
        self.d.buy(BELL, THIRD)
        self.d.wait(days=31)
        for piece in (SWORD, AXE, STAFF):
            self.d.sell(piece, 100)
        self.d.take(SWORD, 100)
        self.d.wait(days=7)
        self.d.take(AXE, 100)
        x, (copy, deed), order = self.x, next(iter(self.x.deeds.items())), next(iter(self.s.orders))
        kept, listed = x.sales["v2"], x.sales["v3"]

        def sees(text, table, changes):
            holder = table if type(table) is dict else table.__dict__
            saved = dict(holder)
            holder.update(changes)
            self.assertIn("revente : " + text, self.s.audit(), changes)
            holder.clear()
            holder.update(saved)
            self.assertEqual(self.s.audit(), [])
        sees("propriétaires différents du journal", x.deeds, {copy: Deed(THIRD, deed.at, deed.hands)})
        sees("propriétaires différents du journal", x.deeds, {copy: Deed(OTHER, deed.at, 3)})
        sees("propriétaires différents du journal", x.deeds, {order + ":" + BOW: Deed(OTHER, 0, 2)})
        sees("exemplaire jamais sorti de la boutique", x.deeds, {"1:" + BOW: Deed(OTHER, 0, 2)})
        for name, wrong in (("of", {THIRD: ("v1",)}), ("held", {THIRD: (copy,)}), ("board", {BOW: ((1, 9),)}), ("away", {order + ":" + BOW: "v9"}), ("kept", {"v9": True})):
            sees("index faux", getattr(x, name), wrong)
        sees("pièce vendue par un autre que son propriétaire", listed, {"copy": order + ":" + "shop_headband_sword"})
        sees("pièce vendue par un autre que son propriétaire", kept, {"copy": copy})
        sees("même pièce deux fois sur un compte", x.held, {THIRD: (copy,)})
        for changes in ({"fee": 0}, {"fee": 100}, {"buyer": OTHER}):
            sees("vente sans prix, sans frais ou sans acheteur", listed, changes)
        sees("vente sans prix, sans frais ou sans acheteur", kept, {"buyer": None})
        sees("or en attente différent des ventes", kept, {"gold": 101})
        self.d.w.grant("r:v7.1", gold=1)
        self.assertEqual(self.s.audit(), ["revente : or en attente différent des ventes", "v7.1 : or en attente différent de ce qui a été noté"])
        self.d.w.apply(self.d.w.pay, "r:v7.1", None, 1, "essai")


class PassingTest(ResaleCase):
    """Pièces de passage : du 1er janvier au 14 février 2027 dans cette boutique d'essai."""

    def ids(self):
        return {p["id"]: p["passing"] for p in self.d.do("shop.browse")["products"]}

    def test_they_come_and_go_on_the_day_that_was_said(self):
        text = "En vente jusqu’au 14 février 2027 inclus. Cette pièce ne reviendra pas à la boutique."
        self.assertEqual((self.ids()[PASSING], self.ids()[SWORD], len(self.ids())), (text, None, 66))
        end = OPEN.dates(PASSING)[1]
        self.assertEqual(end - START, 46 * DAY)                      # le 14 est fini partout sur Terre, même douze heures à l'ouest de Greenwich
        self.d.wait(seconds=end - self.s.now - 60)
        quote = self.d.do("shop.quote", PASSING)
        self.d.wait(60)
        self.no("shop.order", quote["quote"], quote["label"], quote["terms"], text="Cette pièce n’est pas en vente")
        self.no("shop.quote", PASSING, text="Cette pièce n’est pas en vente")
        self.assertEqual(len(self.ids()), 60)
        self.assertNotIn(PASSING, self.ids())

    def test_ordered_in_time_is_delivered(self):
        self.d.wait(seconds=OPEN.dates(PASSING)[1] - self.s.now - 60)
        order = self.d.order(PASSING)
        self.d.wait(120)
        self.d.tell(order, "Succeeded")
        self.assertEqual(self.s.looks(ME), [PASSING])

    def test_once_gone_only_players_sell_it(self):
        self.d.owns(PASSING)
        self.d.wait(days=20)
        self.d.sell(PASSING, 1200)
        self.no("shop.quote", PASSING, who=ME, text="Cette pièce n’est pas en vente")
        offer, = self.d.do("resale.browse", who=OTHER)["offers"]
        self.assertEqual((offer["name"], offer["price"]), ("Éphémère", "1\u202f200 or"))
        self.d.take(PASSING, 1200)
        self.d.wait(days=7)
        self.assertEqual((self.s.looks(OTHER), self.d.gold(ME)), ([PASSING], 3080))

    def test_never_in_a_bundle(self):
        self.assertNotIn(PASSING, OPEN.parts(SET))
        self.assertEqual(len(self.d.do("shop.quote", SET)["lines"]), 10)

    def test_announced_dates_never_move(self):
        def dated(first, last):
            return Catalog(opened(lambda raw: [p.update(passing={"from": first, "until": last}) for p in raw["products"] if p["id"] == PASSING]))
        for first, last in (("2027-01-01", "2027-03-31"), ("2027-01-01", "2027-02-01"), ("2028-01-01", "2028-02-14"), (None, None)):
            self.refused(self.s.renew, dated(first, last), text=PASSING + " : ses dates ont été annoncées")
        self.s.renew(SHUT)                                           # fermer la boutique ne permet pas de les changer non plus
        self.refused(self.s.renew, dated("2028-01-01", "2028-02-14"), text="ses dates ont été annoncées")
        self.s.renew(OPEN)
        later = Stall(dated("2027-06-01", "2027-06-30"))             # tant que la vente n'a pas commencé, la date se choisit encore
        self.assertNotIn(PASSING, {p["id"] for p in later.store.catalog.products.values() if later.store.catalog.on_sale(p["id"], later.store.now)})
        later.store.renew(dated("2027-07-01", "2027-07-31"))
        later.wait(seconds=later.store.catalog.dates(PASSING)[0] - later.store.now - 1)
        later.store.renew(dated("2027-07-02", "2027-07-31"))
        later.wait(days=1, seconds=1)
        self.refused(later.store.renew, dated("2027-07-03", "2027-07-31"), text="ses dates ont été annoncées")
