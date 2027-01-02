"""Revente entre joueurs : la boutique est reliée à une vraie partie, avec sa banque et son grand livre de l'or."""
from copy import deepcopy
from unittest.mock import patch

from tools.shop.catalog import Catalog
from tools.shop.ledger import DAY
from tools.shop.payment import Gate
from tools.shop.resale import Deed, KEPT, LIVE, OPEN as LISTED, SOLD, TAKEN, UNDONE, copy_of
from tools.shop.store import Store
from tools.shop.till import PAID, Slip
from tests.shop.fake import Case, KEY, ME, OPEN, OTHER, SELLER, SHUT, START, Stall, again, breaking, opened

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

    def ref(self, sale="v1"):
        """Bon du dernier achat de cette vente : son numéro est tiré au hasard."""
        return self.x.sales[sale].ref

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
        self.assertEqual((self.s.looks(OTHER), self.d.gold(OTHER), self.d.gold(ME), self.d.till.escrow()), ([SWORD], 1550, 2000, {self.ref(): 450}), "l'acheteur la porte tout de suite, l'or attend")
        self.assertEqual(self.d.do("shop.wear", SWORD, who=OTHER), {"weapon:blade": SWORD})
        self.d.wait(days=7, seconds=-1)
        self.assertEqual((self.x.sales[sale].phase, self.d.gold(ME)), (KEPT, 2000))
        self.d.wait(1)
        self.assertEqual((self.x.sales[sale].phase, self.d.gold(ME), self.d.w.burned, self.d.till.escrow()), (SOLD, 2405, 45, {}), "10 % détruits")
        self.assertEqual((self.d.style(ME), self.d.style(OTHER), self.d.w.gold["b:c:moi"]), (405, 0, 2000), "le vendeur est payé en or de style, même si l'acheteur a payé en or ordinaire")
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.x.deeds[self.copy(order)].hands), ([], [SWORD], 2))
        self.assertEqual(self.x.history(self.copy(order)), [(START, ME), (self.s.now, OTHER)], "l'historique, pour l'équipe seulement")
        self.assertEqual(self.d.till.slips, {self.ref(): Slip(PAID, "c:autre", 450, 0, "c:moi", self.copy(order), 405, 31 * 24.0)})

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
        self.assertEqual([self.d.style(who) for who in (ME, OTHER, THIRD)], [405, 540, 0], "revendre une pièce payée en or ordinaire donne aussi de l'or de style")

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
            return row["role"], row["state"], row["status"], row["net"], row["gain"], row["paid"], row["until"]
        self.assertEqual(line(ME), ("seller", LISTED, "En vente", 405, "405 or de style", None, None))
        self.d.take(SWORD)
        self.assertEqual(line(ME), ("seller", KEPT, "Vendue : 405 or de style arrivent le 9 février 2027", 405, "405 or de style", None, "2027-02-08T00:00:00Z"))
        self.assertEqual(line(OTHER), ("buyer", KEPT, "À toi. La vente devient définitive le 9 février 2027", None, None, "450 or du Comptoir", "2027-02-08T00:00:00Z"))
        self.d.wait(days=7)
        self.assertEqual((line(ME), line(OTHER)), (("seller", SOLD, "Vendue : 405 or de style reçus", 405, "405 or de style", None, None), ("buyer", SOLD, "Achat conclu", None, None, "450 or du Comptoir", None)))
        page = self.d.do("resale.mine")
        self.assertEqual(page["limits"], "Sur 30 jours : 1 vente sur 4, et 405 or de style sur 2\u202f000. Une pièce plus chère se vend seule.")
        self.assertEqual((page["style"], page["style_text"], self.d.do("resale.mine", who=THIRD)["style_text"]), (405, "405 or de style", "0 or de style"))
        for who in (ME, OTHER):
            self.assertIn("contre de l’or de style. Cet or paie des apparences et du décor, jamais de l’équipement", self.d.do("resale.mine", who=who)["text"], "dit avant de vendre comme avant d'acheter")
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
        """Elle vaut pour l'or reçu, quel que soit l'argent dépensé : personne ne vide le marché des apparences avec sa carte."""
        self.d.buy(SET)
        self.d.wait(days=31)
        self.d.sell(OUTFIT, 3000)                                    # 2 700 or pour une seule pièce : permis
        self.no("resale.sell", SWORD, 90, 81, text="Avec tes autres ventes, cela ferait plus de 2\u202f000 or de style sur 30 jours")
        self.d.do("resale.cancel", "v1")
        self.d.sell(SWORD, 1500)                                     # 1 350
        self.no("resale.sell", AXE, 724, 651, text="plus de 2\u202f000 or")
        self.d.sell(AXE, 723)                                        # 650 de plus : 2 000 tout juste
        self.assertIn("2 ventes sur 4, et 2\u202f000 or de style sur 2\u202f000.", self.d.do("resale.mine")["limits"])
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

    def test_what_a_buyer_needs(self):
        """Le niveau et le verrou d'un envoi d'or, et de quoi payer."""
        self.d.owns(SWORD)
        self.d.sell(SWORD, 1500)
        w, bank = self.d.w, self.d.game.bank
        for change, text in (
            (lambda: w.levels.update({"c:autre": 7}), "La revente s’ouvre au niveau 8, comme les envois"),
            (lambda: w.levels.update({"c:autre": 8}) or bank.guarded.update({"c:autre": w.now + 1}), "Ton compte au Comptoir est verrouillé"),
            (lambda: bank.guarded.clear() or w.apply(w.pay, "b:c:autre", "c:autre", 501, "essai"), "Il te manque 1 or au Comptoir"),
        ):
            change()
            before = dict(w.gold)
            self.assertEqual(self.d.do("resale.browse", who=OTHER)["offers"][0]["bar"], text, "l'écran le dit avant l'essai")
            self.no("resale.buy", SWORD, 1500, who=OTHER, text=text)
            self.assertEqual(w.gold, before)
        w.apply(w.pay, "c:autre", "b:c:autre", 1, "essai")
        self.assertIsNone(self.d.do("resale.browse", who=OTHER)["offers"][0]["bar"])
        self.d.take(SWORD, 1500)
        self.assertEqual(self.d.gold(OTHER), 0)

    def test_every_price_allowed_can_be_paid(self):
        """Au premier niveau de la revente, sans limite du jour : sinon une pièce attendrait un acheteur impossible."""
        self.d.buy(SET)
        self.d.wait(days=31)
        buyer = self.d.join("a:petit", "c:petit", level=8, gold=100000)
        left = self.d.game.bank.left("c:petit")
        kinds = set()
        for piece in OPEN.parts(SET):
            kind, (_, high) = OPEN.products[piece]["kind"], self.x.bounds(piece)
            if kind not in kinds:
                kinds.add(kind)
                self.d.sell(piece, high)
                self.assertEqual(self.d.take(piece, high, buyer)["state"], KEPT)
                self.d.wait(days=31)
        self.assertEqual((kinds, self.d.game.bank.left("c:petit"), left), (set(self.s.rules["resale"]["first_prices_gold"]), 480, 480), "un achat n'entame pas la limite d'envoi")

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
        page = self.d.do("resale.browse", who="a:nouveau")
        self.assertEqual((page["purse"], page["style"], page["purse_text"]), (None, None, "Entre en jeu pour voir ton or"), "hors du jeu, la boutique ne sait pas : elle ne dit pas zéro")
        self.assertEqual([(row["pays"], row["bar"]) for row in page["offers"]], [(None, None)])
        page = self.d.do("resale.mine", who="a:nouveau")
        self.assertEqual((page["style"], page["style_text"]), (None, "Entre en jeu pour voir ton or de style"))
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
        self.assertEqual((shop.resale.mine(ME)["open"], shop.resale.mine(ME)["bar"], shop.resale.mine(ME)["style"], shop.audit()), (False, "La revente n’est pas ouverte", None, []))
        shop.wardrobe.enter(ME, "c:moi", "blade")
        self.assertIsNone(shop.resale.mine(ME)["style"], "en jeu, mais sans caisse")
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
        self.assertEqual((self.s.looks(OTHER), self.s.orders[order].review, self.s.accounts[ME].frozen), ([SWORD], "déjà revendue pour 405 or de style", order))
        self.d.decide("accept", order)
        self.d.decide("thaw", ME)

    def test_the_team_cancels_an_order_already_resold(self):
        """Annuler rend l'argent. Si la pièce a déjà rapporté de l'or, une personne doit le savoir avant que l'argent parte."""
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD), lambda: self.d.wait(days=7))
        self.d.decide("cancel", order)
        self.assertEqual(([row["review"] for row in self.s.refunds()], self.d.pay_back(), self.s.looks(OTHER)), (["déjà revendue pour 405 or de style"], 0, [SWORD]))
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
        self.assertEqual(self.s.orders[order].review, "déjà revendue pour 90 or de style")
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
        self.assertEqual((self.s.looks(THIRD), self.d.gold(OTHER), self.s.orders[order].review), ([SWORD], 2090, "déjà revendue pour 405 or de style"))
        self.d.decide("accept", order)
        self.d.decide("thaw", ME)

    def test_only_what_the_first_buyer_earned_is_told(self):
        order = self.d.owns(SWORD)
        for who, amount, buyer in ((ME, 450, OTHER), (OTHER, 600, THIRD)):
            self.d.sell(SWORD, amount, who)
            self.d.take(SWORD, amount, buyer)
            self.d.wait(days=30)
        self.d.tell(order, "Refunded")
        self.assertEqual((self.s.orders[order].review, self.s.looks(THIRD)), ("déjà revendue pour 405 or de style", [SWORD]))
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

    def test_someone_who_sold_to_himself_with_a_stolen_card(self):
        """La règle laisse la pièce à l'acheteur. Une personne qui a lu l'histoire peut décider autrement ; l'or, lui, ne bouge pas."""
        order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD), lambda: self.d.wait(days=7))
        copy = self.copy(order)
        self.refused(self.d.decide, "seize", copy, text="Cet exemplaire ne se reprend pas")     # l'achat d'origine tient toujours
        self.d.tell(order, "Chargedback")
        self.d.decide("accept", order)
        self.refused(self.d.decide, "seize", order + ":" + AXE, text="Cet exemplaire ne se reprend pas")
        self.assertEqual(self.s.looks(OTHER), [SWORD])
        gold = dict(self.d.w.gold)
        self.d.decide("seize", copy)
        self.assertEqual((self.s.looks(OTHER), self.s.looks(ME), self.d.w.gold), ([], [AXE], gold))
        self.assertEqual([who for _, who in self.x.history(copy)], [ME, OTHER, None])
        self.assertEqual([row["status"] for who in (ME, OTHER) for row in self.d.do("resale.mine", who=who)["sales"]], ["Vendue : 405 or de style reçus", "Reprise : l’achat d’origine de cette pièce a été annulé"])
        self.refused(self.d.decide, "seize", copy, text="Cet exemplaire ne se reprend pas")
        self.assertEqual(self.s.log[-1][2:5], (copy, "seize", "support"))
        self.d.decide("thaw", ME)
        self.d.do("shop.cap", 10000, who=OTHER)
        self.d.buy(SWORD, OTHER)                                     # il peut l'acheter lui-même, à la boutique
        self.assertEqual(self.s.looks(OTHER), [SWORD])

    def test_taken_back_while_its_new_owner_sells_it(self):
        for bought in (False, True):
            self.setUp()
            order = self.listed(lambda: self.d.sell(SWORD), lambda: self.d.take(SWORD), lambda: self.d.wait(days=31), lambda: self.d.sell(SWORD, 600, OTHER))
            if bought:
                self.d.take(SWORD, 600, THIRD)
            self.d.tell(order, "Refunded")
            self.d.decide("accept", order)
            self.d.decide("seize", self.copy(order))
            self.assertEqual([self.s.looks(who) for who in (ME, OTHER, THIRD)], [[AXE], [], []])
            self.assertEqual((self.x.sales["v2"].phase, self.x.sales["v2"].why, self.d.gold(THIRD), self.d.gold(OTHER)), (UNDONE, "order", 2000, 1550), "le troisième retrouve son or")
            self.tearDown()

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

        def late(ref, who, *rest):
            w.apply(w.pay, "b:" + who, "c:tiers", self.d.gold(OTHER), "essai")
            return take(ref, who, *rest)
        with patch.object(self.d.till, "take", late):
            self.refused(self.d.take, SWORD, key=key, text="L’achat n’a pas abouti : rien n’a été payé")
        x, first = self.x.sales["v1"], self.ref()
        self.assertEqual((x.phase, x.buyer, x.payer, x.since, x.until, x.style, self.s.looks(OTHER), self.x.of), (LISTED, None, None, None, None, None, [], {ME: ("v1",)}))
        self.refused(self.d.take, SWORD, key=key, text="L’achat n’a pas abouti")          # la même demande ne retente pas
        w.grant("b:c:autre", gold=450)
        self.assertEqual(self.d.take(SWORD)["state"], KEPT)
        self.assertEqual([slip.state for slip in self.d.till.slips.values()], ["refused", "taken"])
        self.assertEqual(list(self.d.till.slips), [first, self.ref()], "un nouvel achat a son propre bon")

    def story(self, fails=None):
        """Une histoire qui passe par tous les gestes : mise en vente, retrait, achat, achat refusé, annulation, contestation, fin des sept jours.

        `fails` est le rang de l'écriture qui échoue, dans la boutique ou dans le jeu. On redemande alors, avec la même clé."""
        d = Stall(seed=5)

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
        with breaking(fails) as count:
            for piece, amount in ((SWORD, 450), (AXE, 300), (STAFF, 200), (BELL, 100)):
                ask(ME, "resale.sell", piece, amount, amount - d.resale.fee(amount))
            ask(ME, "resale.cancel", "v4")
            ask(OTHER, "resale.buy", SWORD, 450)
            ask(THIRD, "resale.buy", AXE, 300)
            take = d.till.take

            def poor(ref, who, *rest):
                """L'or de cet acheteur est parti ailleurs juste avant de payer."""
                if who == "c:autre":
                    d.w.apply(d.w.pay, "b:" + who, "x:ailleurs", d.w.gold["b:" + who], "essai")
                return take(ref, who, *rest)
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
            "style": [d.style(who) for who in (ME, OTHER, THIRD)], "slips": sorted(slip.state for slip in d.till.slips.values()),
            "audit": d.store.audit() + d.w.audit(), "wait": (d.resale.outbox, d.resale.stuck), "hands": {c: deed.hands for c, deed in d.resale.deeds.items()}, "frozen": d.store.accounts[ME].frozen, "first": d.store.orders[first].phase,
        }

    def test_a_breakdown_at_any_write_changes_nothing(self):
        """La même histoire, autant de fois qu'elle écrit : à chaque fois une autre écriture échoue. La fin est toujours la même."""
        writes, clean = self.story()
        whole = set(OPEN.parts(SET))
        self.assertEqual((clean["looks"], clean["gold"], clean["burned"]), ([sorted(whole - {SWORD, STAFF}), sorted([SWORD, STAFF]), []], [2000 + 405 + 180, 2000 - 650, 350], 65))
        self.assertEqual((clean["phases"], clean["audit"], clean["wait"]), ({"v1": SOLD, "v2": UNDONE, "v3": SOLD, "v4": UNDONE}, [], ({}, {})))
        self.assertEqual((clean["style"], clean["slips"]), ([405 + 180, 0, 0], ["back", "paid", "paid", "refused"]), "l'histoire passe par les quatre fins d'un bon")
        self.assertGreater(writes, 100)
        for fails in range(1, writes + 1):
            self.assertEqual(self.story(fails)[1], clean, fails)

    def test_what_stays_blocked_is_shown_to_a_person(self):
        self.d.owns(SWORD)
        self.d.sell(SWORD)
        with patch.object(self.d.till, "take", side_effect=ConnectionError("coupé")):
            row = self.d.take(SWORD)
            self.assertEqual((row["state"], row["status"]), (TAKEN, "En cours d’achat"))
            self.assertEqual(self.s.to_review()["stuck"], {self.ref(): "take : ConnectionError('coupé')"})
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
            self.assertEqual((self.d.gold(OTHER), self.s.looks(OTHER), self.d.till.slips[self.ref()].state), (2000, [], "back"))
            self.tearDown()

    def test_the_till_answers_once(self):
        till, w, rest = self.d.till, self.d.w, ("c:autre", "c:moi")
        copy = "commande:" + SWORD
        self.assertEqual([till.take("v1.a", *rest, 450, copy) for _ in range(2)], [0, 0], "la part payée en or de style : rien ici, mais ce n'est pas un refus")
        self.assertEqual((till.escrow(), self.d.gold(OTHER)), ({"v1.a": 450}, 1550))
        self.assertTrue(till.pay("v1.a", 405) and till.pay("v1.a", 405))
        self.assertFalse(till.back("v1.a"))
        self.assertEqual((till.escrow(), self.d.style(ME), self.d.gold(ME), self.d.gold(OTHER), w.burned), ({}, 405, 2405, 1550, 45))
        self.assertIsNone(till.take("v2.a", *rest, 5000, copy))
        w.grant("b:c:autre", gold=9000)
        self.assertIsNone(till.take("v2.a", *rest, 5000, copy), "un refus reste un refus : la boutique a déjà remis la pièce en vente")
        self.assertFalse(till.pay("v2.a", 1) or till.back("v2.a"))
        self.assertEqual([till.take("v3.a", *rest, 100, copy), till.back("v3.a"), till.back("v3.a")], [0, True, True])
        self.assertFalse(till.pay("v3.a", 90))
        self.assertEqual((till.escrow(), self.d.gold(OTHER), till.audit()), ({}, 1550 + 9000, []))
        with self.assertRaises(KeyError):                            # un geste sur un bon que le jeu n'a jamais vu : une personne le verra, au lieu d'un oui
            till.pay("v9.a", 1)
        till.slips["v3.a"] = till.slips["v3.a"]._replace(state="taken")
        self.assertEqual(till.audit(), ["v3.a : or en attente différent de ce qui a été noté"])
        till.slips.clear()
        w.apply(w.pay, "o:c:moi", None, 405, "essai")
        w.grant("r:v9.a", gold=5)
        self.assertEqual(till.audit(), ["v9.a : or en attente différent de ce qui a été noté"])
        w.apply(w.pay, "r:v9.a", None, 5, "essai")

    def test_a_slip_never_pays_for_another_purchase(self):
        """Même si la boutique donnait deux fois le même numéro, le jeu compare l'acheteur, le vendeur, le prix et l'exemplaire."""
        till, w = self.d.till, self.d.w
        for ref, amount in (("v1.a", 450), ("v2.a", 9999)):          # un bon payé, puis un bon refusé
            facts = ("c:autre", "c:moi", amount, "commande:" + SWORD)
            till.take(ref, *facts)
            before = dict(w.gold), dict(till.slips)
            for i, other in enumerate(("c:tiers", "c:tiers", amount - 1, "commande:" + AXE)):
                with self.assertRaisesRegex(RuntimeError, "ce bon a déjà servi à un autre achat"):
                    till.take(ref, *facts[:i], other, *facts[i + 1:])
            self.assertEqual((w.gold, till.slips), before)
        till.back("v1.a")
        till.slips.clear()

    def back_alone(self, old):
        """La boutique revient à cette copie ; le jeu, lui, garde tout ce qui s'est passé depuis."""
        now = self.s.now
        self.d.store = self.s = old
        self.d.resale = self.x = old.resale
        old.clock(now)

    def snapshot(self):
        return deepcopy(self.s, {id(self.d.till): self.d.till})

    def test_the_shop_goes_back_alone_after_a_sale(self):
        """Les numéros de vente repartent, pas les bons : une autre pièce vendue sous le même numéro se paie vraiment."""
        for piece in (SWORD, AXE):
            self.d.buy(piece)
        self.d.wait(days=31)
        old = self.snapshot()
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=8)
        lost = self.ref()
        self.back_alone(old)
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER), self.d.style(ME), self.d.gold(OTHER)), (sorted([SWORD, AXE]), [], 405, 1550))
        self.assertEqual(self.s.audit(), ["revente : achat payé dans le jeu et inconnu ici"])
        self.assertEqual(self.s.to_review()["slips"], {lost: self.d.till.slips[lost]._asdict()}, "une personne lit qui a payé quoi, et combien")
        self.assertEqual(self.d.sell(AXE, 500), "v1")
        self.assertEqual(self.d.take(AXE, 500)["state"], KEPT)
        self.assertNotEqual(self.ref(), lost)
        self.assertEqual((self.s.looks(OTHER), self.d.gold(OTHER), self.d.till.escrow()), ([AXE], 1550 - 500, {self.ref(): 500}))
        self.d.wait(days=7)
        self.assertEqual((self.d.style(ME), self.d.gold(OTHER)), (405 + 450, 1050))
        self.d.decide("accept", lost)
        self.assertEqual((self.s.to_review()["slips"], self.d.style(ME), self.d.gold(OTHER)), ({}, 855, 1050), "l'or déjà versé ne bouge plus tout seul")
        self.assertEqual(self.s.audit(), [])
        self.refused(self.d.decide, "accept", lost, text="Rien à vérifier")

    def test_the_shop_goes_back_alone_while_gold_waits(self):
        """L'or d'un acheteur attend un achat que la boutique a oublié : une personne le lui rend, chaque part d'où elle venait."""
        self.d.owns(SWORD)
        self.d.wait(days=1)
        old = self.snapshot()
        self.d.sell(SWORD)
        self.d.take(SWORD)
        lost = self.ref()
        self.back_alone(old)
        self.assertEqual((self.d.gold(OTHER), self.s.looks(ME)), (1550, [SWORD]))
        self.assertEqual(self.s.audit(), ["revente : or en attente différent des ventes", "revente : achat payé dans le jeu et inconnu ici"])
        self.d.decide("accept", lost)
        self.assertEqual((self.d.gold(OTHER), self.d.till.escrow(), self.d.till.slips[lost].state, self.s.audit()), (2000, {}, "back", []))


class GameBackTest(ResaleCase):
    """Le serveur du jeu tombe et repart d'une copie vieille de quelques heures ; la boutique, qui tient de vrais euros, n'a rien perdu.

    Sans `replay`, l'acheteur aurait la pièce et son or, et le vendeur n'aurait rien."""
    LATE, UNPAID = "revente : or en attente différent des ventes", "revente : vente conclue que le jeu n'a pas payée"

    def setUp(self):
        super().setUp()
        self.order = self.d.owns(SWORD)
        self.old = self.d.copy_game()
        self.d.wait(3600)

    def books(self):
        return dict(self.d.w.gold), dict(self.d.till.slips), len(self.d.w.log), len(self.s.log)

    def purses(self):
        return self.d.style(ME), self.d.gold(OTHER), self.d.till.escrow()

    def test_nothing_forgotten_nothing_done(self):
        """Un démarrage ordinaire : chaque sorte de vente est là, et aucun des deux livres ne bouge."""
        self.d.do("shop.cap", 10000, who=OTHER)
        for piece in (AXE, STAFF, BOW):
            self.d.buy(piece, OTHER)
        self.d.wait(days=31)
        for who, piece, amount in ((ME, SWORD, 450), (OTHER, AXE, 200), (OTHER, STAFF, 90), (OTHER, BOW, 90)):
            self.d.sell(piece, amount, who)
        self.d.take(SWORD)
        self.d.take(AXE, 200, THIRD)
        self.d.wait(days=6)
        self.d.do("resale.recover", who=THIRD)
        self.d.wait(days=1)
        take, w = self.d.till.take, self.d.w

        def late(ref, payer, *rest):
            w.apply(w.pay, "b:" + payer, None, w.gold["b:" + payer], "essai")
            return take(ref, payer, *rest)
        self.d.join("a:dernier", "c:dernier")
        with patch.object(self.d.till, "take", late):
            self.refused(self.d.take, BOW, 90, "a:dernier", text="L’achat n’a pas abouti")
        w.grant("b:c:dernier", gold=90)
        self.d.take(STAFF, 90, "a:dernier")
        self.assertEqual([x.phase for x in self.x.sales.values()], [SOLD, UNDONE, KEPT, LISTED])
        self.assertEqual(sorted(slip.state for slip in self.d.till.slips.values()), ["back", "paid", "refused", "taken"])
        before = self.books()
        self.x.replay()
        self.assertEqual(self.books(), before)
        self.d.restart_game(self.d.copy_game())
        self.assertEqual(self.books(), before)

    def test_a_purchase_the_game_forgot(self):
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.restart_game(self.old, replay=False)
        self.assertEqual((self.purses(), self.s.looks(OTHER), self.s.audit()), ((0, 2000, {}), [SWORD], [self.LATE]), "la pièce sans avoir payé : il faut le voir")
        self.x.replay()
        self.assertEqual((self.purses(), self.s.looks(OTHER), self.s.audit()), ((0, 1550, {self.ref(): 450}), [SWORD], []))
        self.d.wait(days=7)
        self.assertEqual((self.purses(), self.x.sales["v1"].phase), ((405, 1550, {}), SOLD))

    def test_a_sale_the_game_had_not_paid_yet(self):
        self.d.sell(SWORD)
        self.d.take(SWORD)
        old = self.d.copy_game()
        self.d.wait(days=7)
        self.d.restart_game(old, replay=False)
        self.assertEqual((self.purses(), self.s.audit()), ((0, 1550, {self.ref(): 450}), [self.LATE, self.UNPAID]))
        self.x.replay()
        self.assertEqual((self.purses(), self.s.audit()), ((405, 1550, {}), []))

    def test_a_whole_sale_the_game_forgot(self):
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.d.restart_game(self.old, replay=False)
        self.assertEqual((self.purses(), self.s.audit()), ((0, 2000, {}), [self.UNPAID]))
        self.x.replay()
        self.assertEqual((self.purses(), self.s.looks(OTHER), self.s.audit()), ((405, 1550, {}), [SWORD], []))

    def test_a_purchase_undone_that_the_game_still_holds(self):
        self.d.sell(SWORD)
        self.d.take(SWORD)
        old = self.d.copy_game()
        self.d.do("resale.recover", who=OTHER)
        self.d.restart_game(old, replay=False)
        self.assertEqual((self.purses(), self.s.audit()), ((0, 1550, {self.ref(): 450}), [self.LATE]))
        self.x.replay()
        self.assertEqual((self.purses(), self.s.looks(ME), self.s.audit()), ((0, 2000, {}), [SWORD], []))

    def test_the_gold_is_no_longer_there(self):
        """Dans cette copie, l'acheteur n'avait pas encore l'or. Tant que la vente est réversible, chacun garde ce qu'il avait avant elle."""
        self.d.w.apply(self.d.w.pay, "b:c:autre", None, 1600, "essai")
        old = self.d.copy_game()
        self.d.w.grant("b:c:autre", gold=1600)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.restart_game(old)
        self.assertEqual((self.purses(), self.s.looks(ME), self.s.looks(OTHER), self.s.audit(), self.x.stuck), ((0, 400, {}), [SWORD], [], [], {}))
        self.assertEqual([row["status"] for who in (ME, OTHER) for row in self.d.do("resale.mine", who=who)["sales"]], ["Annulée : une panne du jeu a effacé cet achat, et son prix n’y était plus"] * 2)
        self.d.wait(days=8)
        self.assertEqual((self.x.sales["v1"].phase, self.purses()), (UNDONE, (0, 400, {})))
        self.d.sell(SWORD, 300)
        self.assertEqual(self.d.take(SWORD, 300)["state"], KEPT, "le vendeur peut la remettre en vente")

    def test_a_finished_sale_without_its_gold_waits_for_a_person(self):
        """La pièce est déjà à l'acheteur pour de bon : rien ne se défait tout seul. Une personne lit, puis solde."""
        self.d.w.apply(self.d.w.pay, "b:c:autre", None, 1600, "essai")
        old = self.d.copy_game()
        self.d.w.grant("b:c:autre", gold=1600)
        self.d.sell(SWORD)
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.d.restart_game(old)
        blocked = {self.ref(): "take : RuntimeError('le jeu n’a plus l’or de cette vente conclue')"}
        self.assertEqual((self.s.to_review()["stuck"], self.s.looks(OTHER), self.purses()), (blocked, [SWORD], (0, 400, {})))
        self.d.w.grant("b:c:autre", gold=1600)
        self.d.wait(60)
        self.assertEqual(self.s.to_review()["stuck"], blocked, "un refus reste un refus : l'or gagné depuis n'est pas pris des jours plus tard")
        self.d.decide("write_off", self.ref())
        self.assertEqual((self.s.to_review()["stuck"], self.x.outbox, self.s.audit(), self.purses()), ({}, {}, [], (0, 2000, {})))
        self.refused(self.d.decide, "write_off", self.ref(), text="Rien à solder")

    def test_no_one_gives_up_while_the_game_holds_gold(self):
        self.d.sell(SWORD)
        self.d.take(SWORD)
        with patch.object(self.d.till, "pay", side_effect=ConnectionError):
            self.d.wait(days=7)
            self.assertIn(self.ref(), self.s.to_review()["stuck"])
            self.refused(self.d.decide, "write_off", self.ref(), text="Rien à solder")
        self.d.wait(60)
        self.assertEqual(self.purses(), (405, 1550, {}))

    def test_the_gold_of_a_sale_paid_the_next_one(self):
        """Redemandés dans le désordre, le second achat serait refusé : l'or de la première vente n'y serait pas encore."""
        self.d.do("shop.cap", 10000, who=OTHER)
        self.d.buy(AXE, OTHER)
        self.d.w.apply(self.d.w.pay, "b:c:moi", None, 2000, "essai")
        self.d.wait(days=31)
        self.d.sell(AXE, 400, OTHER)                                 # mise en vente la première, achetée la dernière
        self.d.sell(SWORD)
        old = self.d.copy_game()
        self.d.take(SWORD)
        self.d.wait(days=7)
        self.assertEqual(self.d.take(AXE, 400, ME)["paid"], "400 or de style")
        for copy in (old, self.d.copy_game()):
            self.d.restart_game(copy)
            self.assertEqual((self.purses(), self.s.looks(ME), self.s.audit()), ((5, 1550, {self.ref("v1"): 400}), [AXE], []))
        self.d.wait(days=7)
        self.assertEqual((self.d.style(OTHER), self.s.audit()), (360, []))

    def test_what_was_waiting_when_the_game_fell(self):
        """La boutique avait demandé un versement, ou un retour, quand le jeu est tombé. Il ne sait plus de quel achat elle parle."""
        for gesture, ends, purses, owner in (("pay", lambda: self.d.wait(days=7), (405, 1550, {}), OTHER), ("back", lambda: self.d.do("resale.recover", who=OTHER), (0, 2000, {}), ME)):
            self.setUp()
            self.d.sell(SWORD)
            self.d.take(SWORD)
            with patch.object(self.d.till, gesture, side_effect=ConnectionError):
                ends()
                self.assertEqual(list(self.x.outbox), [self.ref()])
            self.d.restart_game(self.old)
            self.assertEqual((self.purses(), self.s.looks(owner), self.x.outbox, self.x.stuck, self.s.audit()), (purses, [SWORD], {}, {}, []))
            self.tearDown()

    def test_while_the_gold_is_being_fetched(self):
        """La demande attend encore : elle repart telle quelle, même si la vente a été arrêtée entre-temps."""
        for stops, purses, owner in ((False, (0, 1550, 450), OTHER), (True, (0, 2000, None), ME)):
            self.setUp()
            self.d.sell(SWORD)
            with patch.object(self.d.till, "take", side_effect=ConnectionError):
                self.d.take(SWORD)
                if stops:
                    self.d.do("resale.recover")
            self.d.restart_game(self.old)
            self.assertEqual(((self.d.style(ME), self.d.gold(OTHER), self.d.till.escrow().get(self.ref())), self.s.looks(owner), self.s.audit()), (purses, [SWORD], []))
            self.tearDown()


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
        ref = next(iter(self.d.till.slips))
        sees("achat payé dans le jeu et inconnu ici", self.d.till.slips, {"v9.a": self.d.till.slips[ref]._replace(gold=0, style=0, net=0)})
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
