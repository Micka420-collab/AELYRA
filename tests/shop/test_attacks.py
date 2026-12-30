"""Ce qu'un tricheur essaierait : payer moins, payer une fois pour deux, garder la pièce et l'argent, agir pour un autre."""
import json

from tools.shop.catalog import Refused
from tools.shop.ledger import DAY
from tools.shop.payment import sign
from tools.shop.store import COMMANDS, HELD
from tests.shop.fake import BUY, Case, KEY, ME, OPEN, OTHER, RAW

SWORD, AXE, SET = "shop_stag_beetle_sword", "shop_horn_beetle_axe", "shop_set_kitemakers"
YES = [RAW["labels"]["waiver_now"], RAW["labels"]["waiver_lost"]]
THIEF = OTHER


class AttackTest(Case):
    def setUp(self):
        super().setUp()
        self.d.do("shop.cap", 10000, who=THIEF)

    def quoted(self, item, who=ME):
        q = self.d.do("shop.quote", item, who=who)
        return q["quote"], q["label"], q["terms"]

    # -- choisir son prix ---------------------------------------------------------
    def test_no_request_can_carry_a_price(self):
        """Dans la boutique, aucune demande n'accepte un nombre, sauf le choix d'un plafond parmi ceux proposés. Entre joueurs, ce sont des pièces d'or."""
        self.assertEqual({name for name, (_, form, *_) in COMMANDS.items() if "i" in form}, {"shop.cap", "resale.sell", "resale.buy"})
        quote, label, terms = self.quoted(SWORD)
        for args in ((quote, label, terms, 1), (quote, label, terms, [1]), (quote, label, terms, [], 1), (quote, label), (quote,), (SWORD, 1, "EUR"), (quote, label, terms, "1"), (quote, label, terms, ["x"] * 5)):
            self.no("shop.order", *args, text="mal formée")
        self.no("shop.quote", SWORD, 1, text="mal formée")
        self.no("shop.quote", [SWORD], text="mal formée")
        self.no("shop.quote", {"id": SWORD, "cents": 1}, text="mal formée")

    def test_only_the_listed_requests_exist(self):
        for command in ("shop.give", "shop.accept", "shop.cancel", "shop.facts", "shop.thaw", "facts", "accept", "_give", "store.facts", "wardrobe.enter", "resale.recall", "resale.tick", "resale.reserve", "resale.outcome", "resale.history", "", None, 5, ["shop.cap"], "shop.cap "):
            self.no(command, text="inconnue")
        public = {method for method, *_ in COMMANDS.values()}
        self.assertFalse(public & {"facts", "clock", "renew", "notify", "reconcile", "accept", "cancel", "thaw", "refunds", "to_review", "forget", "bill", "run", "apply", "wardrobe.enter", "resale.recall", "resale.freeze", "resale.tick", "resale.flush", "resale.history"})

    def test_odd_accounts(self):
        for who in ("", "a:", "moi", "a:moi\n", "a:" + "x" * 41, "a:é", None, 5, "c:moi", "a:moi a:autre"):
            for command, args in (("shop.browse", ()), ("shop.cap", (1000,))):
                self.refused(self.d.do, command, *args, who=who, text="Compte invalide")

    # -- agir pour un autre ---------------------------------------------------------
    def test_someone_else_s_quote_and_orders(self):
        quote, label, terms = self.quoted(SWORD)
        self.no("shop.order", quote, label, terms, who=THIEF, text="Devis inconnu")
        order = self.d.buy(SWORD)
        same = set()
        for command in ("shop.receipt", "shop.withdraw", "shop.confirm"):
            for number in (order, "1", "x"):                        # exister ou non : la réponse est la même
                with self.assertRaises(Refused) as caught:
                    self.d.do(command, number, who=THIEF)
                same.add(str(caught.exception))
        self.assertEqual(same, {"Commande inconnue"})
        self.assertEqual((self.s.looks(ME), self.s.orders[order].asked_at), ([SWORD], None))

    def test_a_stolen_key_does_nothing(self):
        key = "%d:achat" % (self.s.now // DAY)
        self.d.do("shop.quote", SWORD, key=key)
        self.assertEqual(self.d.do("shop.quote", SWORD, key=key, who=THIEF)["budget"]["spent_cents"], 0)
        self.assertNotEqual(self.s.quotes[ME].id, self.s.quotes[THIEF].id)

    # -- payer moins, ou pas ----------------------------------------------------------
    def test_a_cheap_payment_never_unlocks_a_dear_order(self):
        cheap, dear = self.d.order(SWORD), self.d.order(SET)
        event = {**self.d.provider.move(cheap, "Succeeded"), "order": dear}                # un vrai paiement de 4 €, présenté pour l'ensemble
        self.assertEqual(self.s.notify(*self.d.provider.seal(event, self.s.now)), "review")
        self.assertEqual((self.s.looks(ME), self.s.orders[dear].phase), ([], HELD))

    def test_a_homemade_payment(self):
        order = self.d.order(SWORD)
        event = {"event": "evt_maison_1", "order": order, "state": "Succeeded", "cents": 400, "refunded_cents": 0, "currency": "EUR"}
        body, stamp = json.dumps(event).encode(), str(self.s.now)
        for mark in (sign(b"\0" * 32, stamp, body), sign(KEY[::-1], stamp, body), sign(KEY, "", body), sign(KEY, stamp, b""), "0" * 64, ""):
            self.refused(self.s.notify, stamp, mark, body, text="ignature")
        self.assertEqual((self.s.looks(ME), self.s.events), ([], {}))

    def test_an_old_true_message(self):
        """Un message authentique, gardé puis renvoyé après un remboursement, ne redonne rien."""
        order = self.d.order(SWORD)
        saved = self.d.provider.seal(self.d.provider.move(order, "Succeeded"), self.s.now)
        self.s.notify(*saved)
        self.d.give_up(order)
        self.d.pay_back()
        self.assertEqual(self.s.notify(*saved), "seen")
        self.d.wait(301)
        self.refused(self.s.notify, *saved, text="trop ancienne")
        self.s.events.clear()                                        # même si la mémoire des messages était perdue
        event = json.loads(saved[2])
        self.assertEqual(self.s.notify(*self.d.provider.seal(event, self.s.now)), "ignored")
        self.assertEqual((self.s.looks(ME), self.s.refunds()), ([], []))

    def test_only_payment_gives_a_look(self):
        order = self.d.order(SWORD)
        self.s.wardrobe.enter(ME, "c:moi", "blade")
        for state in ("Approved", "Failed"):
            self.no("shop.wear", SWORD, text="pas à toi")
            self.d.tell(order, state)
        self.no("shop.wear", SWORD, text="pas à toi")
        self.assertEqual(self.s.looks(ME), [])

    # -- garder la pièce et l'argent ------------------------------------------------------
    def test_free_rental(self):
        """Acheter, porter, rendre, racheter : le second achat est définitif, et celui-là seul."""
        self.s.wardrobe.enter(ME, "c:moi", "blade")
        self.d.buy(SWORD)
        self.d.do("shop.wear", SWORD)
        self.d.give_up(next(iter(self.s.orders)))
        self.assertEqual(self.s.wardrobe.shown("c:moi"), {})
        again = self.d.buy(SWORD, waiver=YES)
        self.no("shop.withdraw", again, text="tout de suite")
        self.no("shop.quote", SWORD, text="Tu as déjà")

    def test_returning_one_piece_through_a_bundle(self):
        self.d.give_up(self.d.buy(SET))
        for item in OPEN.parts(SET):
            q = self.d.do("shop.quote", item)
            self.assertEqual((q["waiver"], q["legal"][2]), (YES, "Cet achat est définitif : tu as déjà rendu une de ces pièces."))

    def test_double_refund(self):
        order = self.d.buy(SWORD)
        self.d.give_up(order)
        for _ in range(3):
            self.d.do("shop.confirm", order)
        self.no("shop.withdraw", order, text="déjà close")
        self.assertEqual([r["cents"] for r in self.s.refunds()], [400])
        self.refused(self.d.decide, "cancel", order, text="Rien à annuler")
        self.d.pay_back()
        self.d.do("shop.confirm", order)
        self.assertEqual((self.s.refunds(), self.s.orders[order].refunded), ([], 400))

    def test_withdraw_then_contest(self):
        order = self.d.buy(SWORD)
        self.d.give_up(order)
        self.d.tell(order, "Chargedback")                            # la banque a déjà rendu l'argent : on ne le rend pas une seconde fois
        self.assertEqual((self.s.refunds(), list(self.s.to_review()["frozen"])), ([], [ME]))

    def test_paying_two_orders_for_one_piece(self):
        first = self.d.order(SWORD)
        self.d.wait(30 * 60)
        second = self.d.buy(SWORD)
        self.d.tell(first, "Succeeded")
        self.assertEqual((self.s.looks(ME), [(r["order"], r["cents"]) for r in self.s.refunds()]), ([SWORD], [(first, 400)]))
        self.d.pay_back()
        self.assertEqual(self.s.orders[second].phase, "live")

    # -- dépasser le plafond ------------------------------------------------------------------
    def test_many_small_orders_at_once(self):
        self.d.do("shop.cap", 1000)
        self.d.order(SWORD)
        self.d.order(AXE)
        self.no("shop.order", *self.quoted("shop_half_fathom_sword"), text="Il te reste 2 €")
        self.assertEqual(self.d.do("shop.browse")["budget"]["left_cents"], 200)

    def test_a_refund_that_is_only_promised_frees_nothing(self):
        self.d.do("shop.cap", 1000)
        for item in (SWORD, AXE):
            self.d.give_up(self.d.buy(item))
        self.no("shop.order", *self.quoted("shop_half_fathom_sword"), text="Il te reste 2 €")

    def test_changing_account_facts_is_not_a_request(self):
        kid = "a:enfant"
        self.no("shop.facts", True, who=kid, text="inconnue")
        self.assertFalse(self.d.do("shop.browse", who=kid)["open"])
        self.assertIsNone(self.s.accounts[kid].adult)

    # -- abîmer le serveur ------------------------------------------------------------------------
    def test_answers_are_copies(self):
        order = self.d.buy(SWORD)
        for answer in (self.d.do("shop.owned"), self.d.do("shop.receipt", order), self.d.do("shop.browse")):
            for value in answer.values():
                if type(value) in (list, dict):
                    value.clear()
        self.assertEqual(self.d.do("shop.owned")["looks"], [SWORD])
        self.assertEqual(self.d.do("shop.receipt", order)["seller"]["name"], "Vendeur d'essai")
        self.assertEqual(self.d.do("shop.browse")["cap_choices"], [1000, 2000, 5000, 10000])
        self.s.to_review()["strays"]["9"] = {}
        self.assertEqual(self.s.strays, {})

    def test_long_and_strange_texts(self):
        for command in ("shop.quote", "shop.receipt", "shop.withdraw", "shop.wear"):
            for text in ("", "x" * 121):
                self.no(command, text, text="mal formée")
            with self.assertRaises(Refused) as caught:
                self.d.do(command, "x" * 120)
            self.assertNotIn("mal formée", str(caught.exception))
        for text in ("\0", "shop_\u200b", "' OR 1=1", "../../x", "{}", "%s%s%s", "shop_stag_beetle_sword\n"):
            self.no("shop.quote", text)
            self.no("shop.receipt", text)
            self.no("shop.withdraw", text)

    def test_asking_without_end_costs_little_memory(self):
        for _ in range(200):
            self.d.do("shop.quote", SWORD)
        self.assertEqual((len(self.s.quotes), len(self.s.orders)), (1, 0))
        before = len(self.s.done[self.s.now // DAY][ME])
        for _ in range(50):
            self.d.do("shop.browse")
            self.d.do("shop.owned")
        self.assertEqual(len(self.s.done[self.s.now // DAY][ME]), before)                 # lire ne remplit rien

    def test_secrets_never_leave(self):
        order = self.d.buy(SWORD)
        seen = repr([self.d.do("shop.browse"), self.d.do("shop.owned"), self.d.do("shop.receipt", order), self.s.to_review(), self.s.refunds(), self.s.log, self.s.gate])
        for secret in (KEY.hex(), repr(KEY), "_keys"):
            self.assertNotIn(secret, seen)
        for private in ("parent_cap", "adult", "frozen"):
            self.assertNotIn(private, repr(self.d.do("shop.receipt", order)))

    def test_the_label_is_part_of_the_order(self):
        """Un client modifié ne peut pas faire croire à un achat fait par un autre bouton."""
        quote, _, terms = self.quoted(SWORD)
        self.no("shop.order", quote, "Continuer", terms, text="bouton")
        self.d.do("shop.order", quote, BUY, terms)
        self.assertEqual([row[-3:-1] for row in self.s.log if row[1] == "order"], [(BUY, terms)])
