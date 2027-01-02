"""Boutique : plafonds, âges, achats, rétractations, garde-robe et décisions d'une personne."""
from copy import deepcopy
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

from tools.shop.catalog import Catalog, Refused
from tools.shop.ledger import DAY, Ledger, MAX_REQUESTS
from tools.shop.payment import AMOUNT_MAX, Gate
from tools.shop.store import CLOSED, LIVE, Store, WAITING
from tools.shop.words import euros, first_day, gold, iso, last_day, many
from tests.shop.fake import BUY, Case, Desk, KEY, ME, OPEN, OTHER, RAW, SELLER, SHUT, START, opened

SWORD, AXE, STAFF, BELL, BOW, VEST = ("shop_stag_beetle_sword", "shop_horn_beetle_axe", "shop_grasshopper_staff", "shop_bumblebee_bell", "shop_damselfly_bow", "shop_test_flight")
SET, PARTS = "shop_set_kitemakers", OPEN.parts("shop_set_kitemakers")
YES = [RAW["labels"]["waiver_now"], RAW["labels"]["waiver_lost"]]


class ClosedTest(TestCase):
    def test_the_real_shop_sells_nothing(self):
        d = Desk(Catalog(deepcopy(RAW)))
        self.assertEqual(d.do("shop.browse"), {"open": False, "text": "La boutique est fermée."})
        for command, args in (("shop.cap", (1000,)), ("shop.quote", (SWORD,)), ("shop.order", ("1", BUY, "draft-1"))):
            with self.assertRaisesRegex(Refused, "fermée"):
                d.do(command, *args)
        self.assertEqual((d.store.orders, d.store.looks(ME), d.store.audit()), ({}, [], []))

    def test_opening_also_needs_a_seller_and_a_payment_key(self):
        for missing in ("gate", "seller"):
            d = Desk(**{missing: None})
            self.assertFalse(d.do("shop.browse")["open"])
        with self.assertRaisesRegex(Refused, "Aucun prestataire"):
            Desk(gate=None).store.notify("1", "0" * 64, b"{}")
        with self.assertRaisesRegex(Refused, "Catalogue refusé"):
            Store(Catalog(opened(lambda raw: raw["before_opening"][0].update(done=False))), START, Gate(KEY), SELLER)
        for size, fine in ((2, False), (3, True), (200, True), (201, False)):
            if fine:
                self.assertTrue(Store(OPEN, START, Gate(KEY), {**SELLER, "name": "x" * size}).open)
            else:
                with self.assertRaises(Refused):
                    Store(OPEN, START, Gate(KEY), {**SELLER, "name": "x" * size})
        for bad in ({**SELLER, "name": "Vendeur\nd'essai"}, {**SELLER, "iban": "FR76"}, {k: v for k, v in SELLER.items() if k != "mediator"}, {**SELLER, "name": ""}):
            with self.assertRaises(Refused):
                Store(OPEN, START, Gate(KEY), bad)

    def test_what_was_bought_survives_closing(self):
        d = Desk()
        d.do("shop.cap", 5000)
        order, late = d.buy(SWORD), d.buy(AXE)
        d.store.renew(SHUT)
        with self.assertRaisesRegex(Refused, "fermée"):
            d.do("shop.quote", STAFF)
        d.store.wardrobe.enter(ME, "c:moi", "blade")
        self.assertEqual(d.do("shop.wear", SWORD), {"weapon:blade": SWORD})
        self.assertEqual(d.do("shop.receipt", order)["cents"], 400)
        self.assertEqual(d.give_up(late)["refund_cents"], 400)
        self.assertEqual((d.pay_back(), d.do("shop.cap", 0)["cap_cents"], d.store.audit()), (1, 0, []))


class CapTest(Case):
    def test_nothing_is_spent_before_a_cap_is_chosen(self):
        self.no("shop.quote", SWORD, who=OTHER, text="Choisis d’abord")
        self.assertEqual(self.d.do("shop.browse", who=OTHER)["budget"]["limit_cents"], 0)
        for bad in (1, 999, 1001, 20000, -1000, True, 1000.0, "1000", None):
            self.no("shop.cap", bad, who=OTHER)
        self.assertEqual(self.d.do("shop.cap", 1000, who=OTHER)["left_cents"], 1000)
        self.d.buy(SWORD, OTHER)

    def test_lower_now_raise_later(self):
        self.d.do("shop.cap", 1000)
        self.assertEqual(self.d.do("shop.cap", 5000)["cap_cents"], 1000)
        self.d.buy(VEST)
        self.no("shop.order", *self.quoted(AXE), text="Il te reste 1 €")
        self.d.wait(72 * 3600 - 1)
        self.no("shop.order", *self.quoted(AXE), text="Il te reste 1 €")
        self.d.wait(1)
        budget = self.d.do("shop.browse")["budget"]
        self.assertEqual((budget["cap_cents"], budget["left_cents"], budget["raise_at"]), (5000, 4100, None))
        self.d.buy(AXE)

    def quoted(self, item, who=ME):
        q = self.d.do("shop.quote", item, who=who)
        return q["quote"], q["label"], q["terms"]

    def test_going_through_zero_does_not_skip_the_wait(self):
        self.d.do("shop.cap", 0)
        self.no("shop.quote", SWORD, text="Choisis d’abord")
        budget = self.d.do("shop.cap", 10000)
        self.assertEqual((budget["cap_cents"], budget["raise_cents"]), (0, 10000))
        self.no("shop.quote", SWORD)
        self.d.wait(days=3)
        self.d.buy(SWORD)

    def test_choosing_the_same_amount_asks_for_nothing(self):
        self.d.do("shop.cap", 1000)
        self.assertEqual(self.d.do("shop.cap", 1000)["raise_at"], None)
        self.d.buy(VEST)
        self.assertEqual(self.d.do("shop.cap", 0)["left_cents"], 0)                       # déjà au-dessus : il ne reste rien, jamais moins que rien
        self.d.do("shop.cap", 0, who="a:inconnu")                    # se fermer la boutique est toujours permis

    def test_lowering_forgets_a_pending_raise(self):
        self.d.do("shop.cap", 1000)
        self.d.do("shop.cap", 10000)
        self.d.wait(days=2)
        self.d.do("shop.cap", 5000)                                  # nouvelle demande, nouveau délai
        self.d.wait(days=2)
        self.assertEqual(self.d.do("shop.browse")["budget"]["cap_cents"], 1000)
        self.d.do("shop.cap", 1000)
        self.d.wait(days=30)
        self.assertEqual(self.d.do("shop.browse")["budget"]["cap_cents"], 1000)

    def test_month_counts_what_is_paid_and_what_is_pending(self):
        self.d.do("shop.cap", 1000)
        waiting = self.d.order(SWORD)
        paid = self.d.buy(AXE)
        self.no("shop.order", *self.quoted(STAFF), text="Il te reste 2 €")
        self.d.wait(30 * 60)                                         # la première n'est pas payée à temps : sa place se libère
        self.assertEqual(self.s.orders[waiting].phase, CLOSED)
        self.d.buy(STAFF)
        self.d.give_up(paid)
        self.no("shop.order", *self.quoted(BELL), text="Il te reste 2 €")       # l'argent n'est pas encore revenu
        self.d.pay_back()
        self.d.buy(BELL)
        self.assertEqual(self.d.do("shop.browse")["budget"]["left_cents"], 200)

    def test_each_calendar_month_starts_again(self):
        self.d.do("shop.cap", 1000)
        self.d.wait(days=30, seconds=DAY - 60)                       # 31 janvier, 23 h 59
        self.d.buy(VEST)
        self.no("shop.order", *self.quoted(SWORD), text="Il te reste 1 €")
        last = self.quoted(SWORD)
        self.d.wait(60)                                              # 1er février
        self.d.do("shop.order", *last)
        self.assertEqual(self.d.do("shop.browse")["budget"]["left_cents"], 600)

    def test_an_order_stays_in_the_month_it_was_made(self):
        self.d.do("shop.cap", 1000)
        self.d.wait(days=30, seconds=DAY - 60)
        order = self.d.order(VEST)
        self.d.wait(120)
        self.d.tell(order, "Succeeded")
        self.assertEqual((self.s.looks(ME), self.d.do("shop.browse")["budget"]["left_cents"]), ([VEST], 1000))


class AgeTest(Case):
    def test_unknown_age_is_a_minor(self):
        for facts in ({}, {"adult": False}):
            self.s.facts("a:enfant", **facts)
            self.assertEqual(self.d.do("shop.browse", who="a:enfant"), {"open": False, "text": "La boutique demande l’accord d’un parent"})
            self.no("shop.cap", 1000, who="a:enfant", text="accord d’un parent")
            self.no("shop.quote", SWORD, who="a:enfant", text="accord d’un parent")
        self.no("shop.quote", SWORD, who="a:inconnu", text="accord d’un parent")
        self.s.facts("a:enfant", parent=True)
        self.assertEqual(self.d.do("shop.browse", who="a:enfant")["cap_choices"], [1000, 2000])
        self.no("shop.cap", 5000, who="a:enfant", text="jusqu’à 30 €")

    def test_the_highest_cap_of_a_minor_is_a_choice(self):
        d = Desk(Catalog(opened(lambda raw: raw["rules"].update(minor_cap_max_cents=2000))))
        d.store.facts("a:enfant", parent=True)
        self.assertEqual(d.do("shop.browse", who="a:enfant")["cap_choices"], [1000, 2000])
        self.assertEqual(d.do("shop.cap", 2000, who="a:enfant")["limit_cents"], 2000)

    def test_the_parent_has_the_last_word(self):
        kid = "a:enfant"
        self.s.facts(kid, adult=False, parent=True, parent_cap=800)
        self.assertEqual(self.d.do("shop.cap", 2000, who=kid)["limit_cents"], 800)
        self.d.buy(SWORD, kid)
        self.d.buy(AXE, kid)
        q = self.d.do("shop.quote", BOW, who=kid)
        self.no("shop.order", q["quote"], q["label"], q["terms"], who=kid, text="Il te reste 0 €")
        self.s.facts(kid, adult=False, parent=True, parent_cap=0)
        self.no("shop.quote", BOW, who=kid, text="Un parent a fermé")
        self.s.facts(kid, adult=False)
        self.no("shop.order", q["quote"], q["label"], q["terms"], who=kid, text="accord d’un parent")
        self.assertEqual(self.s.looks(kid), sorted([SWORD, AXE]))    # ce qui est acheté reste

    def test_minor_ceiling_holds_whatever_the_parent_says(self):
        kid = "a:enfant"
        self.d.do("shop.cap", 10000, who=OTHER)
        for who, facts in ((kid, {"adult": None}), (OTHER, {"adult": False})):              # le second était cru adulte
            self.s.facts(who, parent=True, parent_cap=50000, **facts)
            if who == kid:
                self.d.do("shop.cap", 2000, who=who)
            self.assertEqual(self.d.do("shop.browse", who=who)["budget"]["limit_cents"], 2000 if who == kid else 3000)

    def test_the_order_says_who_could_decide_and_the_journal_does_not(self):
        self.s.facts("a:enfant", parent=True, parent_cap=800)
        self.d.do("shop.cap", 1000, who="a:enfant")
        self.assertEqual([self.s.orders[i].allowed_by for i in (self.d.buy(SWORD), self.d.buy(SWORD, "a:enfant"))], ["adult", "parent"])
        self.assertFalse([row for row in self.s.log if "parent" in row or "adult" in row or row[1] == "facts"])

    def test_facts_are_checked(self):
        for bad in ({"adult": 1}, {"adult": "oui"}, {"parent": 1}, {"parent_cap": -1}, {"parent_cap": True}, {"parent_cap": 10.0}):
            self.refused(self.s.facts, ME, **bad)
        self.refused(self.s.facts, "moi", adult=True)
        for cap in (0, AMOUNT_MAX):
            self.s.facts(ME, parent=True, parent_cap=cap)
            self.assertEqual(self.s.accounts[ME].parent_cap, cap)
        self.refused(self.s.facts, ME, parent=True, parent_cap=AMOUNT_MAX + 1)


class BuyTest(Case):
    def test_from_quote_to_look(self):
        q = self.d.do("shop.quote", SWORD)
        self.assertEqual((q["cents"], q["currency"], q["vat_included"], q["label"], q["terms"], q["waiver"], q["withdrawal_days"], q["seller"]), (400, "EUR", True, BUY, "essai 1", [], 14, SELLER))
        o = self.d.do("shop.order", q["quote"], q["label"], q["terms"])
        self.assertEqual((self.s.looks(ME), self.s.orders[o["order"]].phase), ([], WAITING))
        bill = self.s.bill(o["order"])
        self.assertEqual((bill["cents"], bill["currency"], bill["item"]), (400, "EUR", SWORD))
        self.d.provider.start(bill)
        self.d.tell(o["order"], "Approved")
        self.assertEqual(self.s.looks(ME), [])
        self.d.tell(o["order"], "Succeeded")
        self.assertEqual((self.s.looks(ME), self.s.looks(OTHER)), ([SWORD], []))
        self.refused(self.s.bill, o["order"], text="n’attend pas")

    def test_receipt_says_everything(self):
        order = self.d.buy(SET)
        r = self.d.do("shop.receipt", order)
        self.assertEqual((r["cents"], r["label"], r["terms"], r["seller"], r["paid_at"], r["waiver"], r["status"]), (3900, BUY, "essai 1", SELLER, "2027-01-01T00:00:00Z", [], "Payée"))
        self.assertEqual({row["id"]: row["cents"] for row in r["lines"]}, {i: OPEN.price(i) for i in PARTS})
        self.assertEqual(r["withdraw_before"], "2027-01-21T00:00:00Z")
        self.no("shop.receipt", order, who=OTHER, text="Commande inconnue")

    def test_quote_lasts_ten_minutes_and_serves_once(self):
        q = self.d.do("shop.quote", SWORD)
        self.d.wait(599)
        self.d.do("shop.order", q["quote"], q["label"], q["terms"])
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="Devis inconnu")
        q = self.d.do("shop.quote", AXE)
        self.d.wait(600)
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="expiré")
        first, second = self.d.do("shop.quote", AXE), self.d.do("shop.quote", BOW)
        self.no("shop.order", first["quote"], first["label"], first["terms"], text="Devis inconnu")
        self.assertEqual(len(self.s.quotes), 1)
        self.d.do("shop.order", second["quote"], second["label"], second["terms"])

    def test_a_new_catalogue_cancels_quotes(self):
        q = self.d.do("shop.quote", SWORD)
        self.s.renew(Catalog(opened(lambda raw: raw["kinds"][0].update(price_cents=500))))
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="Devis inconnu")
        self.assertEqual(self.d.do("shop.quote", SWORD)["cents"], 500)

    def test_a_stale_quote_is_never_honoured(self):
        """Même si un devis survivait à un changement de gamme, le prix serait refait à la commande."""
        q = self.d.do("shop.quote", SWORD)
        self.s.catalog = Catalog(opened(lambda raw: raw["kinds"][0].update(price_cents=500)))
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="n’est plus juste")

    def test_button_and_terms_are_the_ones_shown(self):
        q = self.d.do("shop.quote", SWORD)
        for label in ("Acheter", "commande avec obligation de paiement", BUY + " "):
            self.no("shop.order", q["quote"], label, q["terms"], text="bouton")
        for terms in ("draft-1", "essai 2"):
            self.no("shop.order", q["quote"], q["label"], terms, text="conditions de vente")
        o = self.d.do("shop.order", q["quote"], q["label"], q["terms"])["order"]
        self.assertEqual((self.s.orders[o].label, self.s.orders[o].terms), (BUY, "essai 1"))

    def test_never_twice(self):
        self.d.order(SWORD)
        self.no("shop.quote", SWORD, text="commande est en cours")
        self.d.buy(AXE)
        self.no("shop.quote", AXE, text="Tu as déjà")
        self.no("shop.quote", "shop_nothing", text="inconnue")
        self.d.do("shop.cap", 1000, who=OTHER)
        self.d.buy(SWORD, OTHER)                                     # une autre personne le peut

    def test_bundle_charges_only_what_is_missing(self):
        self.d.buy(SWORD)
        self.d.order(VEST)
        q = self.d.do("shop.quote", SET)
        self.assertEqual({row["id"] for row in q["lines"]}, set(PARTS) - {SWORD, VEST})
        self.assertEqual((sum(row["cents"] for row in q["lines"]), q["cents"]), (3300, 2800))
        order = self.d.do("shop.order", q["quote"], q["label"], q["terms"])["order"]
        self.d.provider.start(self.s.bill(order))
        self.d.tell(order, "Succeeded")
        self.assertEqual(set(self.s.looks(ME)), set(PARTS) - {VEST})
        self.no("shop.quote", SET, text="une par une")

    def test_a_bundle_is_offered_down_to_two_pieces(self):
        self.s.renew(Catalog(opened(lambda raw: [p.update(retired=True) for p in raw["products"] if p["id"] in PARTS[2:]])))

        def offered():
            return SET in {b["id"] for b in self.d.do("shop.browse")["bundles"]}
        self.assertTrue(offered())
        self.d.buy(PARTS[0])
        self.assertFalse(offered())

    def test_a_quoted_bundle_follows_what_was_bought_since(self):
        q = self.d.do("shop.quote", SET)
        kept = self.s.quotes[ME]
        self.d.buy(SWORD)
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="Devis inconnu")
        self.s.quotes[ME] = kept                                     # même s'il avait survécu à l'autre devis
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="n’est plus juste")

    def test_ten_orders_a_day(self):
        items = [i for i, p in OPEN.products.items() if p["kind"] in ("house", "effect", "weapon")]
        for item in items[:10]:
            self.d.order(item)
            self.d.wait(30 * 60)
        self.no("shop.order", *self.quoted(items[10]), text="Trop de commandes")
        self.d.wait(days=1)
        self.d.order(items[10])

    def quoted(self, item):
        q = self.d.do("shop.quote", item)
        return q["quote"], q["label"], q["terms"]

    def test_order_numbers_are_random_and_new(self):
        values, sizes = iter([5, 0, 7, 9, 7, 7, 8]), set()           # devis, zéro refusé, commande ; devis, déjà pris deux fois, commande
        with patch.object(self.s, "_bits", lambda n: sizes.add(n) or next(values)):
            self.assertEqual([self.d.order(SWORD), self.d.order(AXE)], ["7", "8"])
        self.assertEqual(sizes, {64})                                # la taille que Steam accepte
        real = Store(OPEN)._bits                                     # sans rien préciser, le tirage est celui du système
        many = {str(real(64)) for _ in range(200)}
        self.assertEqual(len(many), 200)
        self.assertGreater(max(map(int, many)), 2 ** 60)

    def test_browse_shows_what_is_mine_and_what_is_left(self):
        self.d.buy(SWORD)
        page = self.d.do("shop.browse")
        self.assertEqual((len(page["products"]), len(page["bundles"])), (66, 6))
        self.assertEqual([[p["id"] for p in page["products"] if p[k]] for k in ("owned", "pending", "worn")], [[SWORD], [], []])
        bundle = next(b for b in page["bundles"] if b["id"] == SET)
        self.assertEqual((bundle["cents"], bundle["price"], set(bundle["pieces"])), (3500, "35 € TTC", set(PARTS) - {SWORD}))
        self.assertEqual(page["budget"]["spent_cents"], 400)

    def test_the_screen_has_nothing_to_compute(self):
        self.s.wardrobe.enter(ME, "c:moi", "blade")
        self.d.buy(SWORD)
        self.d.order(AXE)
        self.d.do("shop.wear", SWORD)
        rows = {p["id"]: p for p in self.d.do("shop.browse")["products"]}
        self.assertEqual([(rows[i]["owned"], rows[i]["pending"], rows[i]["worn"], rows[i]["class"], rows[i]["price"]) for i in (SWORD, AXE, STAFF, VEST)],
                         [(True, False, True, "blade", "4 € TTC"), (False, True, False, "axe", "4 € TTC"), (False, False, False, "staff", "4 € TTC"), (False, False, False, None, "9 € TTC")])
        self.s.wardrobe.enter(ME, "c:autre", "blade")                # un autre personnage du compte ne porte pas la même chose
        self.assertFalse(any(p["worn"] for p in self.d.do("shop.browse")["products"]))
        q = self.d.do("shop.quote", SET)
        self.assertEqual((q["price"], {row["price"] for row in q["lines"]}), ("32 € TTC", {"3 € TTC", "4 € TTC", "8 € TTC", "9 € TTC"}))
        self.assertEqual(q["legal"], ["Prix total, TVA comprise : 32 €.", "Vendu par Vendeur d'essai, 1 rue de l'Essai, 00000 Nulle-Part. Contact : essai@example.invalid. Médiateur : https://example.invalid.",
                                      "Tu as 14 jours pour changer d’avis, même après avoir porté la pièce."])

    def test_my_purchases_are_written_in_words(self):
        order, waiting = self.d.buy(SWORD), self.d.order(AXE)
        rows = {r["order"]: r for r in self.d.do("shop.owned")["orders"]}
        self.assertEqual([rows[order][k] for k in ("price", "state", "status", "withdraw", "withdraw_asked", "withdraw_before", "withdraw_text")],
                         ["4 € TTC", "live", "Payée", "Renoncer au contrat ici", False, "2027-01-21T00:00:00Z", "Tu peux changer d’avis jusqu’au 19 janvier 2027 inclus."])
        self.assertEqual([rows[waiting][k] for k in ("state", "withdraw", "withdraw_before", "withdraw_text")], ["waiting", "Renoncer au contrat ici", None, None])
        self.d.do("shop.withdraw", order)
        self.assertTrue(self.d.do("shop.owned")["orders"][0]["withdraw_asked"])
        self.d.do("shop.confirm", order)
        row = self.d.do("shop.owned")["orders"][0]
        self.assertEqual([row[k] for k in ("state", "status", "withdraw", "withdraw_asked", "withdraw_text")], ["withdrawn", "Tu y as renoncé ; 4 € te sont rendus", None, False, None])

    def test_the_first_day_is_true_in_every_time_zone(self):
        """L'attente est finie dès ce jour-là, même où il commence le plus tôt : quatorze heures avant l'heure universelle."""
        dawn = START + 10 * 3600                                     # le 2 janvier commence aux îles de la Ligne
        self.assertEqual([first_day(dawn + s) for s in (-DAY, -1, 0, 1)], ["1er janvier 2027", "2 janvier 2027", "2 janvier 2027", "3 janvier 2027"])

    def test_numbers_are_written_as_people_read_them(self):
        self.assertEqual([gold(n) for n in (0, 1, 999, 1000, 1234567)], ["0 or", "1 or", "999 or", "1\u202f000 or", "1\u202f234\u202f567 or"])
        self.assertEqual([many(n, "vente") for n in (0, 1, 2, 30)], ["0 vente", "1 vente", "2 ventes", "30 ventes"])
        self.assertEqual([euros(n) for n in (0, 5, 99, 100, 451, 1200)], ["0 €", "0,05 €", "0,99 €", "1 €", "4,51 €", "12 €"])

    def test_the_last_day_is_true_in_every_time_zone(self):
        self.assertEqual([last_day(START + days * DAY) for days in (2, 3, 33, 61, 214)], ["1er janvier 2027", "2 janvier 2027", "1er février 2027", "1er mars 2027", "1er août 2027"])
        for hour in range(24):
            d = Desk(now=START + hour * 3600)
            d.do("shop.cap", 1000)
            order = d.buy(SWORD)
            until = d.store._until(d.store.orders[order])
            for zone in range(-12, 15):                              # le jour écrit est fini là-bas avant que le serveur ferme
                day = datetime.fromtimestamp(until - 1 + zone * 3600, timezone.utc)
                written = datetime.fromtimestamp(until - 2 * DAY, timezone.utc)
                self.assertGreater(day.date(), written.date(), (hour, zone))
            self.assertGreaterEqual(until - 2 * DAY - d.store.now, 17 * DAY)        # et il laisse plus que les quatorze jours de la loi


class WithdrawTest(Case):
    def setUp(self):
        super().setUp()
        self.s.wardrobe.enter(ME, "c:moi", "blade")

    def test_two_steps_then_the_look_is_gone(self):
        order = self.d.buy(SWORD)
        self.d.do("shop.wear", SWORD)
        self.no("shop.confirm", order, text="Renoncer au contrat ici")
        first = self.d.do("shop.withdraw", order)
        self.assertEqual((first["confirm"], first["refund_cents"], self.s.looks(ME)), ("Confirmer la rétractation", 400, [SWORD]))
        self.d.wait(3600)
        ack = self.d.do("shop.confirm", order)
        self.assertEqual((ack["at"], ack["refund_cents"], ack["refund_before"], ack["pieces"]), ("2027-01-01T01:00:00Z", 400, "2027-01-15T01:00:00Z", ["Lucane"]))
        self.assertEqual((self.s.looks(ME), self.s.wardrobe.shown("c:moi")), ([], {}))
        self.d.wait(60)
        self.assertEqual(self.d.do("shop.confirm", order), ack)      # la demander encore rend le même accusé
        self.d.pay_back()
        self.assertEqual(self.d.do("shop.confirm", order), ack)
        self.assertEqual(self.s.refunds(), [])
        self.assertEqual(self.d.do("shop.receipt", order)["withdrawn_at"], "2027-01-01T01:00:00Z")

    def test_the_window_covers_the_law_and_ends(self):
        order = self.d.buy(SWORD)
        self.d.wait(days=14, seconds=DAY - 1)                        # dernier instant du quatorzième jour
        self.assertEqual(self.d.do("shop.owned")["orders"][0]["withdraw"], "Renoncer au contrat ici")
        self.d.wait(days=5)
        self.d.do("shop.withdraw", order)
        self.d.wait(1)
        self.no("shop.confirm", order, text="délai")
        self.no("shop.withdraw", order, text="délai")
        self.assertIsNone(self.d.do("shop.owned")["orders"][0]["withdraw"])
        self.assertEqual(self.s.looks(ME), [SWORD])

    def test_my_purchases_say_until_when(self):
        self.d.buy(SWORD)
        self.d.order(AXE)
        rows = {row["name"]: (row["status"], row["withdraw"], row["withdraw_before"]) for row in self.d.do("shop.owned")["orders"]}
        self.assertEqual(rows, {"Lucane": ("Payée", "Renoncer au contrat ici", "2027-01-21T00:00:00Z"), "Dynaste": ("En attente du paiement", "Renoncer au contrat ici", None)})

    def test_the_window_starts_when_the_piece_is_given(self):
        order = self.d.order(SWORD)
        self.d.tell(order, "Succeeded", cents=399)
        self.d.wait(days=40)                                         # retenue tout ce temps, elle peut toujours être rendue
        self.assertIsNone(self.s._bar(self.s.orders[order]))
        self.d.decide("accept", order)
        self.d.wait(days=19)
        self.assertEqual(self.d.give_up(order)["refund_cents"], 399)

    def test_a_whole_bundle_comes_back_at_once(self):
        order = self.d.buy(SET)
        self.assertEqual(self.d.give_up(order)["refund_cents"], 3900)
        self.assertEqual(self.s.looks(ME), [])

    def test_buying_again_needs_an_express_waiver(self):
        self.d.give_up(self.d.buy(SWORD))
        self.d.pay_back()
        q = self.d.do("shop.quote", SWORD)
        self.assertEqual((q["waiver"], q["withdrawal_days"]), (YES, 0))                  # dit avant d'acheter, pas après
        for given in ([], YES[:1], YES[::-1], ["oui", "oui"], YES * 2):
            self.no("shop.order", q["quote"], q["label"], q["terms"], given, text="accords")
        self.no("shop.order", q["quote"], q["label"], q["terms"], text="accords")
        order = self.d.buy(SWORD, waiver=YES)
        self.no("shop.withdraw", order, text="tout de suite")
        self.no("shop.confirm", order, text="tout de suite")
        r = self.d.do("shop.receipt", order)
        self.assertEqual((r["waiver"], r["withdraw_before"]), (YES, None))
        self.assertEqual(self.d.do("shop.owned")["orders"][-1]["withdraw"], None)

    def test_a_first_purchase_never_asks_nor_takes_a_waiver(self):
        q = self.d.do("shop.quote", SWORD)
        self.no("shop.order", q["quote"], q["label"], q["terms"], YES, text="accords")
        self.d.give_up(self.d.buy(SWORD))
        self.assertEqual(self.d.do("shop.quote", AXE)["waiver"], [])                      # une autre pièce garde son délai
        self.assertEqual(self.d.do("shop.quote", SET)["waiver"], YES)                    # un ensemble qui contient la pièce rendue, non
        self.d.do("shop.cap", 10000, who=OTHER)
        self.assertEqual(self.d.do("shop.quote", SWORD, who=OTHER)["waiver"], [])

    def test_an_unpaid_order_can_be_dropped(self):
        order = self.d.order(SWORD)
        self.assertEqual(self.d.give_up(order)["refund_cents"], 0)
        self.assertEqual((self.s.orders[order].phase, self.s.refunds()), (CLOSED, []))
        self.assertEqual(self.d.do("shop.quote", SWORD)["waiver"], [])                   # rien n'a été reçu : le droit reste entier

    def test_refund_has_a_deadline(self):
        order = self.d.buy(SWORD)
        self.d.give_up(order)
        self.assertEqual([(r["cents"], r["late"]) for r in self.s.refunds()], [(400, False)])
        self.d.wait(days=14)
        self.assertFalse(self.s.refunds()[0]["late"])
        self.d.wait(1)
        self.assertTrue(self.s.refunds()[0]["late"])
        self.assertIn("4 € te sont rendus", self.d.do("shop.owned")["orders"][0]["status"])
        self.d.pay_back()
        self.assertEqual((self.s.refunds(), self.s.orders[order].refunded, self.s.orders[order].why), ([], 400, "withdrawn"))


class WearTest(Case):
    def setUp(self):
        super().setUp()
        self.w = self.s.wardrobe
        self.d.buy(SET)
        self.w.enter(ME, "c:moi", "blade")

    def test_only_out_of_combat(self):
        self.w.enter(ME, "c:moi", "blade", fighting=True)
        self.no("shop.wear", SWORD, text="combat")
        self.w.enter(ME, "c:moi", "blade")
        self.d.do("shop.wear", SWORD)
        self.w.enter(ME, "c:moi", "blade", fighting=True)
        self.assertEqual(self.w.shown("c:moi"), {"weapon:blade": SWORD})                  # elle reste portée, elle ne change plus
        self.no("shop.remove", SWORD, text="combat")
        self.w.enter(ME, "c:moi", "blade")
        self.assertEqual(self.d.do("shop.remove", SWORD), {})
        self.no("shop.remove", SWORD, text="ne portes pas")

    def test_own_piece_for_the_weapon_in_hand(self):
        self.no("shop.wear", AXE, text="autre arme")
        self.no("shop.wear", "shop_first_firing_sword", text="pas à toi")
        self.no("shop.wear", "shop_nothing", text="pas à toi")
        self.no("shop.wear", "shop_kite_ceiling", text="maison")
        self.no("shop.wear", SWORD, who=OTHER, text="Entre d’abord")
        self.d.do("shop.wear", SWORD)
        self.w.enter(ME, "c:moi", "axe")
        self.assertEqual(self.w.shown("c:moi"), {})
        self.assertEqual(self.d.do("shop.wear", AXE), {"weapon:axe": AXE})
        self.w.enter(ME, "c:moi", "blade")
        self.assertEqual(self.w.shown("c:moi"), {"weapon:blade": SWORD})                  # chaque arme garde son choix

    def test_one_piece_per_place(self):
        self.d.do("shop.cap", 10000)
        self.d.buy("shop_headband_sword")
        for piece in (SWORD, VEST, "shop_bow_tail", "shop_fair_wind", "shop_headband_sword"):
            self.d.do("shop.wear", piece)
        self.assertEqual(self.w.shown("c:moi"), {"weapon:blade": "shop_headband_sword", "outfit": VEST, "mount": "shop_bow_tail", "effect:dismiss_mount": "shop_fair_wind"})

    def test_effects_rest_during_a_fight(self):
        self.d.do("shop.wear", "shop_fair_wind")
        self.w.enter(OTHER, "c:autre", "axe")
        for viewer in (ME, OTHER, "a:absent"):
            self.assertEqual((self.w.effect(viewer, "c:moi", "dismiss_mount"), self.w.effect(viewer, "c:moi", "step")), ("shop_fair_wind", None))
        self.w.enter(OTHER, "c:autre", "axe", fighting=True)         # un passant ne lance pas d'effets sous les yeux de quelqu'un qui se bat
        self.assertEqual([self.w.effect(viewer, "c:moi", "dismiss_mount") for viewer in (ME, OTHER)], ["shop_fair_wind", None])
        self.w.enter(OTHER, "c:autre", "axe")
        self.d.do("shop.base_looks", True, who=OTHER)
        self.assertEqual([self.w.effect(viewer, "c:moi", "dismiss_mount") for viewer in (ME, OTHER)], ["shop_fair_wind", None])
        self.w.enter(ME, "c:moi", "blade", fighting=True)
        self.assertIsNone(self.w.effect(ME, "c:moi", "dismiss_mount"))

    def test_others_see_where_it_comes_from_or_nothing(self):
        self.d.do("shop.wear", SWORD)
        self.assertEqual(self.w.seen(OTHER, "c:moi"), [{"slot": "weapon:blade", "look": SWORD, "name": "Lucane", "origin": "Vient de la boutique"}])
        self.d.do("shop.base_looks", True, who=OTHER)
        self.assertEqual((self.w.seen(OTHER, "c:moi"), len(self.w.seen(ME, "c:moi"))), ([], 1))
        self.d.do("shop.base_looks", False, who=OTHER)
        self.assertEqual(len(self.w.seen(OTHER, "c:moi")), 1)

    def test_the_game_server_gets_names_only(self):
        self.assertEqual(self.s.looks(ME), sorted(PARTS))
        self.assertTrue(all(type(x) is str for x in self.s.looks(ME)))
        self.assertEqual(self.s.looks("a:personne"), [])
        self.assertFalse({"orders", "accounts", "store"} & set(self.w.__dict__))

    def test_a_retired_piece_stays_with_its_owner(self):
        def retire(raw):
            next(p for p in raw["products"] if p["id"] == SWORD)["retired"] = True
        self.s.renew(Catalog(opened(retire)))
        self.d.do("shop.wear", SWORD)
        self.assertIn(SWORD, self.s.looks(ME))
        self.d.do("shop.cap", 5000, who=OTHER)
        self.no("shop.quote", SWORD, who=OTHER, text="pas en vente")
        self.assertEqual(len(self.d.do("shop.quote", SET, who=OTHER)["lines"]), 9)


class StaffTest(Case):
    """Décisions d'une personne et changements de gamme."""

    def test_a_sold_piece_cannot_vanish(self):
        self.d.buy(SWORD)

        def swap(raw, change):
            change(next(p for p in raw["products"] if p["id"] == SWORD))
        for change in (lambda p: p.update(id="shop_other_sword"), lambda p: p.update({"class": "axe"})):
            raw = opened(lambda r: swap(r, change))
            for p in raw["products"]:
                if p["id"] == AXE and "shop_other_sword" not in {x["id"] for x in raw["products"]}:
                    p["class"] = "blade"
            self.refused(self.s.renew, Catalog(raw), text="déjà vendue")
        self.refused(self.s.renew, Catalog(opened(lambda r: r["bundles"].pop())), text="Catalogue refusé")
        self.assertEqual(self.s.catalog, OPEN)

    def test_cancel_gives_everything_back(self):
        order = self.d.buy(SWORD)
        self.d.wait(days=200)                                        # un défaut, ou l'achat d'un mineur : sans limite de quatorze jours
        self.d.decide("cancel", order)
        self.assertEqual((self.s.looks(ME), self.s.refunds()[0]["cents"]), ([], 400))
        self.refused(self.d.decide, "cancel", order, text="Rien à annuler")
        self.d.pay_back()
        self.assertEqual(self.d.do("shop.quote", SWORD)["waiver"], [])                   # ce n'était pas une rétractation

    def test_a_decision_is_signed_and_explained(self):
        order = self.d.buy(SWORD)
        for args in (("", "cancel", order, "défaut"), ("support", "cancel", order, ""), ("support", "give", order, "cadeau"), ("support", "_cancel", order, "défaut"), (None, "cancel", order, "défaut"), ("support", ["cancel"], order, "défaut")):
            self.refused(self.s.decide, *args, text="Décision")
        self.assertEqual(self.s.looks(ME), [SWORD])
        self.s.decide("support", "cancel", order, "modèle troué")
        self.assertEqual(self.s.log[-1][1:], ("decide", order, "cancel", "support", "modèle troué"))

    def test_nothing_is_settled_or_written_off_without_reason(self):
        order = self.d.buy(SWORD)
        self.refused(self.d.decide, "write_off", order, text="Rien à solder")
        self.refused(self.d.decide, "write_off", "12", text="Rien à solder")
        self.d.give_up(order)
        self.refused(self.d.decide, "write_off", order, text="Rien à solder")            # dû, mais rien de douteux : l'argent repart
        self.assertEqual(self.d.pay_back(), 1)

    def test_nothing_to_accept_or_thaw_without_reason(self):
        order = self.d.buy(SWORD)
        self.refused(self.d.decide, "accept", order, text="Rien à vérifier")
        self.refused(self.d.decide, "accept", "12", text="Rien à vérifier")
        self.refused(self.d.decide, "thaw", ME, text="pas suspendu")

    def test_old_requests_are_forgotten_not_replayed(self):
        paid, unpaid, failed = self.d.buy(SWORD), self.d.order(AXE), self.d.order(STAFF)
        self.d.tell(failed, "Failed")
        self.d.do("shop.cap", 5000, key="%d:vieille" % (self.s.now // DAY))
        self.d.wait(30 * 60)
        self.d.wait(days=59)
        self.s.forget()
        self.assertEqual((len(self.s.orders), len(self.s.events)), (3, 2))
        self.d.wait(days=2)
        self.refused(self.s.forget, 29, text="Trop tôt")
        self.s.forget()
        self.assertEqual((set(self.s.orders), self.s.by_account, self.s.done, self.s.events), ({paid}, {ME: (paid,)}, {}, {}))
        self.refused(self.d.do, "shop.cap", 5000, key="%d:vieille" % (START // DAY), text="ancienne")
        self.assertEqual((self.s.looks(ME), self.s.audit(), unpaid in self.s.orders), ([SWORD], [], False))
        self.assertEqual(self.d.tell(unpaid, "Succeeded"), "unknown")                     # l'argent, lui, n'est pas perdu : une personne le voit
        self.assertEqual(list(self.s.to_review()["strays"]), [unpaid])
        self.d.decide("accept", unpaid)
        self.assertEqual(self.s.to_review(), {"orders": {}, "strays": {}, "frozen": {}, "stuck": {}, "slips": {}, "gifts": {}})

    def test_the_last_day_is_whole(self):
        failed = self.d.order(STAFF)
        self.d.tell(failed, "Failed")
        for days, left in ((60, ({failed}, 1)), (0, (set(), 0))):    # au soixantième jour tout juste, puis une seconde plus tard
            self.d.wait(1 if not days else 0, days=days)
            self.s.forget()
            self.assertEqual((set(self.s.orders), len(self.s.events)), left)

    def test_three_days_of_requests_are_remembered(self):
        self.d.do("shop.cap", 5000)
        first = self.d.do("shop.quote", SWORD, key="%d:devis" % (START // DAY))
        self.d.wait(days=3)
        self.s.forget(30)
        self.assertEqual(self.d.do("shop.quote", SWORD, key="%d:devis" % (START // DAY)), first)
        self.d.do("shop.cap", 5000, key="%d:neuve" % (START // DAY))
        self.d.wait(days=1)
        self.s.forget()
        for key in ("devis", "neuve"):
            self.refused(self.d.do, "shop.quote", SWORD, key="%d:%s" % (START // DAY, key), text="ancienne")


class AuditTest(Case):
    """L'audit lui-même : chaque faute qu'il promet de voir est commise à la main."""

    def test_every_fault_is_named(self):
        live, waiting, held, closed = self.d.buy(SWORD), self.d.order(AXE), self.d.order(STAFF), self.d.order(BELL)
        self.d.tell(held, "Succeeded", cents=1)
        self.d.give_up(closed)
        faults = (
            ("prix faux", live, {"cents": 500}), ("prix faux", live, {"cents": 0, "lines": ()}), ("argent différent du journal", live, {"received": 500}), ("argent différent du journal", live, {"refunded": 1}),
            ("pièces différentes du journal", live, {"phase": CLOSED}), ("pièces différentes du journal", closed, {"phase": LIVE}),
            ("pièces données sans paiement", live, {"state": "Approved"}), ("pièces données sans paiement", live, {"received": 0}), ("pièces données sans paiement", live, {"refunded": 400}), ("pièces données sans paiement", live, {"received": 399}),
            ("hors délai ou déjà payée", waiting, {"expires": self.s.now}), ("hors délai ou déjà payée", waiting, {"received": 1}), ("hors délai ou déjà payée", waiting, {"state": "Succeeded"}),
            ("retenue sans raison", held, {"review": None}), ("close sans motif", closed, {"why": None}), ("close sans motif", closed, {"why": "oubliée"}), ("close sans motif", closed, {"closed_at": None}),
            ("close sans motif", live, {"why": "withdrawn", "closed_at": 5}), ("plafond dépassé", live, {"limit": 399}), ("pièce achetée deux fois", waiting, {"lines": ((SWORD, "Lucane", 400),)}),
            ("rétractation perdu sans accord", live, {"waiver": tuple(YES)}), ("rétractation perdu sans accord", live, {"waiver": tuple(YES[:1])}),
            ("accord absents", live, {"label": ""}), ("accord absents", live, {"terms": ""}), ("accord absents", live, {"allowed_by": "personne"}),
        )
        for text, order, values in faults:
            o = self.s.orders[order]
            saved = dict(o.__dict__)
            o.__dict__.update(values)
            self.assertTrue(any(x.startswith(order) and text in x for x in self.s.audit()), (text, values, self.s.audit()))
            o.__dict__.update(saved)
            self.assertEqual(self.s.audit(), [])
        def lose():
            kept = dict(self.s.orders)
            del self.s.orders[live]
            self.assertEqual(set(self.s.audit()), {live + " : argent ou pièces sans commande", "index des commandes faux"})
            self.s.orders = kept
        lose()
        self.d.give_up(live)                                         # reste l'argent, sans la pièce
        lose()
        self.s.by_account[OTHER] = (live,)                           # les achats de quelqu'un, rangés chez un autre
        self.assertEqual(self.s.audit(), ["index des commandes faux"])
        del self.s.by_account[OTHER]


class LedgerTest(Case):
    def test_same_key_same_result(self):
        key = "%d:devis" % (self.s.now // DAY)
        first = self.d.do("shop.quote", SWORD, key=key)
        first["cents"] = 1                                           # le client peut abîmer sa copie, pas la nôtre
        again = self.d.do("shop.quote", SWORD, key=key)
        self.assertEqual((again["cents"], again["quote"]), (400, first["quote"]))
        self.refused(self.d.do, "shop.quote", AXE, key=key, text="autre demande")
        self.d.do("shop.cap", 10000, who=OTHER, key=key)             # la même clé chez quelqu'un d'autre n'a rien à voir

    def test_a_replayed_order_is_one_order(self):
        q, key = self.d.do("shop.quote", SWORD), "%d:achat" % (self.s.now // DAY)
        orders = {self.d.do("shop.order", q["quote"], q["label"], q["terms"], key=key)["order"] for _ in range(5)}
        self.assertEqual((len(orders), len(self.s.orders)), (1, 1))

    def test_keys_are_dated_and_counted(self):
        today = self.s.now // DAY
        for key in ("", "clé", "12", ":a", "%d:" % today, "%d:a b" % today, "%d:a\n" % today, "-1:a", "%d:" % today + "a" * 61, "1234567:a", None, 5, "²:a"):
            with self.assertRaises(Refused):
                self.s.do(key, ME, "shop.cap", 10000)
        self.refused(self.d.do, "shop.cap", 10000, key="%d:a" % (today + 2), text="futur")
        self.d.do("shop.cap", 10000, key="%d:a" % (today + 1))
        for i in range(MAX_REQUESTS - 1):
            self.d.do("shop.cap", 10000, key="%d:b%d" % (today + 1, i))
        self.refused(self.d.do, "shop.cap", 10000, key="%d:trop" % (today + 1), text="Trop de demandes")

    def crash(self, method, count, action, *args, **options):
        """Tout s'arrête juste après la énième écriture : l'état doit être celui d'avant."""
        def state():
            return deepcopy([getattr(self.s, name) for name in ("log", "marks", "done", "accounts", "quotes", "orders", "by_account", "events", "strays")])
        real, left, before = getattr(self.s, method), [count], state()

        def write(*a, **o):
            real(*a, **o)
            left[0] -= 1
            if not left[0]:
                raise MemoryError
        with patch.object(self.s, method, write), self.assertRaises(MemoryError):
            action(*args, **options)
        self.assertEqual(state(), before, (method, count))

    def test_a_crash_leaves_no_trace(self):
        q = self.d.do("shop.quote", SWORD)
        for method, count in (("assign", 1), ("assign", 2), ("assign", 3), ("write", 1)):
            self.crash(method, count, self.d.do, "shop.order", q["quote"], q["label"], q["terms"], key="%d:panne" % (self.s.now // DAY))
        order = self.d.order(SWORD)
        paid = self.d.provider.seal(self.d.provider.move(order, "Succeeded"), self.s.now)
        for method, count in (("assign", 1), ("change", 1), ("write", 1), ("_give", 1), ("change", 2), ("write", 2)):
            self.crash(method, count, self.s.notify, *paid)
        self.assertEqual((self.s.notify(*paid), self.s.looks(ME)), ("applied", [SWORD]))
        self.d.do("shop.withdraw", order)
        for method, count in (("change", 1), ("write", 1), ("change", 2), ("write", 2)):
            self.crash(method, count, self.d.do, "shop.confirm", order)
        self.assertEqual(self.d.do("shop.confirm", order)["refund_cents"], 400)

    def test_no_change_outside_a_transaction(self):
        for action in (lambda: self.s.change(self.s, now=5), lambda: self.s.assign(self.s.orders, "1", None), lambda: self.s.write("give", "1", (SWORD,))):
            with self.assertRaises(RuntimeError):
                action()
        with self.assertRaises(RuntimeError):
            self.s.apply(self.s.apply, print)

    def test_the_past_cannot_be_rewritten(self):
        self.d.buy(SWORD)
        head = self.s.head()
        self.d.buy(AXE)
        self.assertTrue(self.s.follows(head) and self.s.follows((0, "")) and self.s.follows(self.s.head()))
        row, marks = self.s.log[3], list(self.s.marks)
        self.s.log[3] = (*row[:-1], "autre")
        self.assertIn("journal modifié après coup", self.s.audit())
        last = ""                                                    # même en refaisant toute la chaîne, la copie gardée ailleurs ne correspond plus
        self.s.marks[:] = [last := Ledger._chain(last, r) for r in self.s.log]
        self.assertTrue(self.s.sealed())
        self.assertFalse(self.s.follows(head))
        self.s.log[3], self.s.marks[:] = row, marks
        self.assertFalse(self.s.follows((len(marks) + 1, marks[-1])))

    def test_time_only_goes_forward(self):
        self.s.clock(self.s.now)
        for bad in (self.s.now - 1, float(self.s.now), True, 2 ** 37, None):
            self.refused(self.s.clock, bad)
        self.refused(Ledger, -1)

    def test_amounts_are_readable(self):
        self.assertEqual([euros(c) for c in (0, 5, 400, 405, 450, 3900)], ["0 €", "0,05 €", "4 €", "4,05 €", "4,50 €", "39 €"])

    def test_dates_are_universal(self):
        self.assertEqual((iso(START), iso(0)), ("2027-01-01T00:00:00Z", "1970-01-01T00:00:00Z"))
