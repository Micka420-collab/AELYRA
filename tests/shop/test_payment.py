"""Paiement : messages signés, états qui ne reculent pas, montants exacts, relevé quotidien."""
from itertools import permutations
import json
from unittest import TestCase

from tools.shop.catalog import Refused
from tools.shop.ledger import DAY
from tools.shop.payment import BODY_MAX, Gate, RANK, REVERSED, coherent, gaps, money, sign
from tools.shop.store import CLOSED, HELD
from tests.shop.fake import Case, KEY, ME, OTHER

SWORD, AXE, STAFF, SET = "shop_stag_beetle_sword", "shop_horn_beetle_axe", "shop_grasshopper_staff", "shop_set_kitemakers"
GOOD = {"event": "evt_00000001", "order": "42", "state": "Succeeded", "cents": 400, "refunded_cents": 0, "currency": "EUR"}
NOW = 1_800_000_000


class GateTest(TestCase):
    def setUp(self):
        self.gate = Gate(KEY)

    def read(self, body, stamp=str(NOW), key=KEY, now=NOW, signature=None, gate=None):
        body = body if type(body) is bytes else json.dumps(body).encode()
        return (gate or self.gate).read(stamp, signature or sign(key, stamp, body), body, now)

    def no(self, text, *args, **options):
        with self.assertRaisesRegex(Refused, text):
            self.read(*args, **options)

    def test_a_true_message_is_read(self):
        self.assertEqual(self.read(GOOD), GOOD)

    def test_nothing_can_be_altered(self):
        body, stamp = json.dumps(GOOD).encode(), str(NOW)
        mark = sign(KEY, stamp, body)
        for i in range(len(body)):
            self.no("Signature refusée", body[:i] + bytes([body[i] ^ 1]) + body[i + 1:], signature=mark)
        for i in range(64):
            self.no("Signature refusée", body, signature=mark[:i] + ("0" if mark[i] != "0" else "1") + mark[i + 1:])
        self.no("Signature refusée", body, stamp=str(NOW + 1), signature=mark)
        self.no("Signature refusée", body, key=bytes(range(8, 48)))
        self.no("Signature refusée", body + b" ", signature=mark)

    def test_signature_has_one_form(self):
        body = json.dumps(GOOD).encode()
        mark = sign(KEY, str(NOW), body)
        for bad in (mark.upper(), mark + "\n", " " + mark, mark[:-1], mark + "0", mark.encode(), None, 5, "é" * 64):
            with self.assertRaisesRegex(Refused, "mal formée"):
                self.gate.read(str(NOW), bad, body, NOW)
        for stamp in (NOW, str(NOW) + "\n", "+" + str(NOW), "", "1" * 13, "١٢٣", None, b"1", "-5"):
            with self.assertRaisesRegex(Refused, "mal formée"):
                self.gate.read(stamp, mark, body, NOW)

    def test_time_window(self):
        for late in (-300, 0, 300):
            self.assertEqual(self.read(GOOD, now=NOW + late), GOOD)
        for late in (-301, 301, 10 ** 8):
            self.no("trop ancienne", GOOD, now=NOW + late)

    def test_size_and_types(self):
        for body in (b"", b" " * (BODY_MAX + 1)):
            self.no("vide ou trop longue", body)
        text = json.dumps(GOOD)
        self.assertEqual(self.read((text + " " * (BODY_MAX - len(text))).encode()), GOOD)
        with self.assertRaisesRegex(Refused, "vide ou trop longue"):
            self.gate.read(str(NOW), "0" * 64, json.dumps(GOOD), NOW)

    def test_signed_nonsense_is_still_refused(self):
        text = json.dumps(GOOD)
        for body in (
            text.replace('"cents": 400', '"cents": 400, "cents": 1'), text.replace("400", "400.0"), text.replace("400", "4e2"), text.replace("400", "true"), text.replace("400", '"400"'),
            text.replace("400", "-400"), text.replace("400", "NaN"), text.replace("400", "9" * 30), text.replace("EUR", "eur"), text.replace("EUR", "EURO"), text.replace("Succeeded", "succeeded"),
            text.replace("42", "042"), text.replace("42", "-42"), text.replace("42", "4 2"), text.replace('"42"', "42"), text.replace("evt_00000001", "x"), text.replace("}", ', "look": "x"}'),
            text.replace('"currency": "EUR"', '"currency": null'), "[]", "null", "[" + text + "]", "{", "\ufeff" + text,
        ):
            self.no("", body.encode())
        self.no("clé inconnue", {**GOOD, "admin": True})
        for key in GOOD:
            self.no("clé absente", {k: v for k, v in GOOD.items() if k != key})

    def test_keys_must_be_strong_and_stay_secret(self):
        for bad in ((), (b"",), (KEY[:31],), (b"0" * 64,), (KEY.hex(),), (KEY, b"court"), (KEY, KEY[::-1], KEY)):
            with self.assertRaises(Refused):
                Gate(*bad)
        with self.assertRaises(Refused):
            Gate(bytes(range(11)) * 3)
        for fine in (bytes(range(32)), bytes(range(12)) * 3):
            Gate(fine)
        self.assertEqual((repr(self.gate), str(self.gate)), ("Gate(1)", "Gate(1)"))

    def test_two_keys_while_changing(self):
        new = bytes(range(60, 100))
        both = Gate(new, KEY)
        for key in (new, KEY):
            self.assertEqual(self.read(GOOD, key=key, gate=both), GOOD)
        self.no("Signature refusée", GOOD, key=KEY, gate=Gate(new))


class MoneyTest(TestCase):
    def test_what_each_state_means(self):
        for state in RANK:
            fact = {"state": state, "cents": 400, "refunded_cents": 400 if state in REVERSED else 100 if state == "PartialRefund" else 0}
            self.assertTrue(coherent(fact), state)
            for wrong in {0, 100, 400, 500} - {fact["refunded_cents"]}:
                self.assertEqual(coherent({**fact, "refunded_cents": wrong}), False, (state, wrong))
            self.assertEqual(money(fact), {"Init": (0, 0), "Approved": (0, 0), "Failed": (0, 0), "Succeeded": (400, 0), "PartialRefund": (400, 100)}.get(state, (400, 400)))
        self.assertEqual([coherent({"state": "PartialRefund", "cents": 400, "refunded_cents": back}) for back in (0, 1, 399, 400)], [False, True, True, False])


class StateTest(Case):
    def send(self, event):
        return self.s.notify(*self.d.provider.seal(event, self.s.now))

    def test_order_of_arrival_does_not_matter(self):
        """Mêmes événements, dans tous les ordres et en double : même fin."""
        for path in (("Approved", "Succeeded"), ("Approved", "Succeeded", "Refunded"), ("Approved", "Succeeded", "Chargedback"), ("Approved", "Failed"), ("Succeeded", "Refunded", "RefundedSuspectedFraud")):
            ends = set()
            for turn in permutations(range(len(path))):
                order = self.d.order(SWORD)
                events = [self.d.provider.move(order, state) for state in path]
                for i in (*turn, *turn):
                    self.send(events[i])
                o = self.s.orders[order]
                ends.add((o.phase, o.state, o.received, o.refunded, SWORD in self.s.looks(ME), o.due))
                if self.s._account(ME).frozen:
                    self.d.decide("thaw", ME)
                if o.phase != CLOSED:
                    self.d.decide("cancel", order)
                self.d.wait(days=1)
            self.assertEqual(len(ends), 1, (path, ends))

    def test_the_same_event_counts_once(self):
        order = self.d.order(SWORD)
        event = self.d.provider.move(order, "Succeeded")
        self.assertEqual([self.send(event) for _ in range(3)], ["applied", "seen", "seen"])
        self.refused(self.send, {**event, "state": "Refunded", "refunded_cents": 400}, text="autre contenu")
        before = self.s.head()
        self.assertEqual((self.send({**event, "event": "evt_autrement"}), self.s.head()), ("ignored", before))       # la même nouvelle sous un autre numéro
        new = self.d.order(AXE)
        before = self.s.head()
        self.assertEqual((self.d.tell(new, "Init"), self.s.head(), self.s.orders[new].heard_at), ("ignored", before, 0))                  # une transaction ouverte n'apprend rien
        self.assertEqual(self.s.looks(ME), [SWORD])

    def test_wrong_amount_or_currency_waits_for_someone(self):
        for changes in ({"cents": 100}, {"cents": 40000}, {"currency": "USD"}, {"refunded_cents": 5}):
            order = self.d.order(SWORD)
            self.assertEqual(self.d.tell(order, "Succeeded", **changes), "review")
            self.assertEqual((self.s.looks(ME), self.s.orders[order].phase, list(self.s.to_review()["orders"])), ([], HELD, [order]))
            self.assertIn("annonce", self.s.to_review()["orders"][order])
            self.no("shop.quote", SWORD, text="en cours")
            self.d.decide("cancel", order)
            self.assertEqual(sum(r["cents"] for r in self.s.refunds() if r["order"] == order), {100: 100, 40000: 40000}.get(changes.get("cents"), 0 if "currency" in changes else 400))
            self.d.wait(days=31)                                     # un mois neuf : l'argent retenu compte dans le plafond de celui-ci

    def test_a_person_may_accept_or_send_back(self):
        kept, back = self.d.order(SWORD), self.d.order(AXE)
        for order in (kept, back):
            self.d.tell(order, "Succeeded", cents=390)
        self.d.decide("accept", kept)
        self.d.decide("cancel", back)
        self.assertEqual((self.s.looks(ME), [(r["order"], r["cents"]) for r in self.s.refunds()], self.s.to_review()["orders"]), ([SWORD], [(back, 390)], {}))
        self.assertEqual(self.d.give_up(kept)["refund_cents"], 390)

    def test_nobody_can_accept_a_payment_that_never_came(self):
        order = self.d.order(SWORD)
        self.assertEqual(self.d.tell(order, "Approved", cents=1), "review")
        self.refused(self.d.decide, "accept", order, text="Aucun argent reçu")
        self.assertEqual(self.d.tell(order, "Succeeded", cents=400), "review")           # le bon montant arrive ensuite, mais le doute reste
        self.assertEqual(self.s.looks(ME), [])
        self.d.decide("accept", order)
        self.assertEqual(self.s.looks(ME), [SWORD])

    def test_unknown_order_is_kept_for_someone(self):
        self.assertEqual(self.send({**GOOD, "order": "42"}), "unknown")
        self.assertEqual(self.s.to_review()["strays"]["42"]["cents"], 400)
        self.assertEqual(self.s.looks(ME), [])

    def test_money_that_comes_too_late_goes_back(self):
        expired, dropped, failed = self.d.order(SWORD), self.d.order(AXE), self.d.order(STAFF)
        self.d.give_up(dropped)
        self.d.tell(failed, "Failed")
        self.d.wait(30 * 60)
        self.assertEqual(self.s.orders[expired].why, "expired")
        for order in (expired, dropped, failed):
            self.assertEqual(self.d.tell(order, "Succeeded"), "applied")
        self.assertEqual((self.s.looks(ME), sorted(r["cents"] for r in self.s.refunds())), ([], [400, 400, 400]))
        self.assertIn("4 € te sont rendus", self.d.do("shop.owned")["orders"][0]["status"])
        self.assertEqual((self.d.pay_back(), self.s.refunds()), (3, []))

    def test_the_refund_of_a_late_payment_has_its_own_deadline(self):
        order = self.d.order(SWORD)
        self.d.wait(30 * 60)
        self.d.wait(days=20)
        self.d.tell(order, "Succeeded")
        self.assertFalse(self.s.refunds()[0]["late"])
        self.d.wait(days=14, seconds=1)
        self.assertTrue(self.s.refunds()[0]["late"])

    def test_an_approval_leaves_time_to_collect(self):
        order = self.d.order(SWORD)
        self.d.wait(29 * 60)
        self.d.tell(order, "Approved")
        self.d.wait(29 * 60)
        self.d.tell(order, "Succeeded")
        self.assertEqual(self.s.looks(ME), [SWORD])
        other = self.d.order(AXE)
        self.d.tell(other, "Approved")
        self.d.wait(30 * 60)
        self.assertEqual(self.s.orders[other].why, "expired")

    def test_a_refund_made_elsewhere_takes_the_look_back(self):
        order = self.d.buy(SET)
        self.d.tell(order, "Refunded")
        self.assertEqual((self.s.looks(ME), self.s.refunds(), self.s.orders[order].why), ([], [], "refunded"))
        self.assertEqual(self.d.do("shop.browse")["budget"]["spent_cents"], 0)

    def test_partial_refunds_add_up(self):
        order = self.d.buy(SET)
        self.assertEqual(self.d.tell(order, "PartialRefund", refunded_cents=1000), "review")
        self.assertEqual((len(self.s.looks(ME)), self.s.orders[order].refunded), (10, 1000))      # ses pièces lui restent tant que personne n'a tranché
        self.d.decide("accept", order)
        self.d.tell(order, "PartialRefund", refunded_cents=1500)
        self.assertEqual((self.s.orders[order].refunded, self.d.do("shop.browse")["budget"]["spent_cents"]), (1500, 2400))
        self.assertEqual(self.d.give_up(order)["refund_cents"], 2400)
        self.assertTrue(self.s.refunds()[0]["review"])                                    # quelqu'un a déjà rendu une partie : on ne rembourse pas deux fois sans regarder
        self.d.decide("accept", order)
        self.d.tell(order, "PartialRefund", refunded_cents=1600)     # rendu en deux fois : l'accusé garde la somme promise
        self.assertEqual((self.d.do("shop.confirm", order)["refund_cents"], self.s.refunds()[0]["cents"]), (2400, 2300))
        self.d.decide("accept", order)
        self.assertEqual((self.d.pay_back(), self.s.refunds(), self.s.orders[order].refunded), (1, [], 3900))

    def test_a_refund_keeps_its_key_until_money_moves(self):
        """Redemandé toutes les heures, le même remboursement porte la même clé : le prestataire ne le paie qu'une fois."""
        order = self.d.buy(SWORD)
        self.d.give_up(order)
        first = self.s.refunds()
        self.d.wait(3600)
        self.assertEqual(self.s.refunds(), first)
        self.d.tell(order, "PartialRefund", refunded_cents=100)
        row = self.s.refunds()[0]
        self.assertEqual((row["cents"], row["key"] == first[0]["key"], order in row["key"]), (300, False, True))

    def test_alerts_add_up_and_never_repeat(self):
        order = self.d.buy(SWORD)
        for changes in ({"refunded_cents": 100}, {"refunded_cents": 200}, {"cents": 300, "refunded_cents": 250}, {"cents": 300, "refunded_cents": 260}):
            self.d.tell(order, "PartialRefund", **changes)
        self.assertEqual(self.s.to_review()["orders"][order].split(" ; "), [
            "remboursement partiel décidé hors de la boutique", "le prestataire annonce 300 EUR et 250 rendus", "le prestataire annonce 300 EUR et 260 rendus"])

    def test_a_contested_payment_takes_back_and_freezes(self):
        for state in ("Chargedback", "RefundedSuspectedFraud", "RefundedFriendlyFraud"):
            order, other = self.d.buy(SWORD), self.d.order(AXE)
            self.d.tell(order, state)
            self.assertEqual((self.s.looks(ME), self.s.to_review()["frozen"]), ([], {ME: order}))
            self.no("shop.quote", STAFF, text="contesté")
            self.assertEqual(self.d.tell(other, "Succeeded"), "review")                   # une commande déjà partie n'est pas livrée non plus
            self.assertEqual(self.s.looks(ME), [])
            self.d.decide("thaw", ME)
            self.d.decide("cancel", other)
            self.d.pay_back()
            self.d.wait(days=1)
        self.d.do("shop.cap", 1000, who=OTHER)
        self.d.buy(SWORD, OTHER)

    def test_contested_after_a_refund_is_shown_to_someone(self):
        order = self.d.buy(SWORD)
        self.d.give_up(order)
        self.d.pay_back()
        self.d.tell(order, "Chargedback")
        self.assertIn("déjà remboursée", self.s.to_review()["orders"][order])
        self.assertEqual(self.s.refunds(), [])

    def test_a_wrong_refund_message_never_pays_twice(self):
        order = self.d.buy(SWORD)
        self.d.tell(order, "Refunded", currency="USD")
        self.assertEqual(self.s.looks(ME), [])
        self.assertEqual([(r["cents"], bool(r["review"])) for r in self.s.refunds()], [(400, True)])
        self.assertEqual(self.d.pay_back(), 0)
        self.d.decide("write_off", order)                            # quelqu'un a vu que l'argent était bien revenu au joueur
        self.assertEqual((self.s.refunds(), self.s.orders[order].refunded, self.s.to_review()["orders"]), ([], 400, {}))
        self.refused(self.d.decide, "write_off", order, text="Rien à solder")


class ReportTest(Case):
    def daily(self, *orders, **options):
        return self.s.reconcile(options.get("report", self.d.provider.report(orders or None)), options.get("since", self.s.now - DAY), options.get("until", self.s.now + 1))

    def test_lost_messages_are_caught_up(self):
        orders = [self.d.order(i) for i in (SWORD, AXE, STAFF)]
        for order in orders:
            self.d.provider.move(order, "Succeeded")                 # aucun de ces messages n'est arrivé
        self.d.provider.move(orders[1], "Refunded")
        self.d.wait(60)
        self.assertEqual(self.daily(), [])
        self.assertEqual(self.s.looks(ME), sorted([SWORD, STAFF]))
        self.d.provider.move(orders[0], "Chargedback")
        self.assertEqual((self.daily(), self.s.looks(ME), list(self.s.to_review()["frozen"])), ([], [STAFF], [ME]))

    def test_gaps_are_shown_never_hidden(self):
        paid, other = self.d.buy(SWORD), self.d.buy(AXE)
        self.d.wait(60)
        self.assertEqual(self.daily(), [])
        self.assertEqual(self.daily(other), [(paid, "payée chez nous, absente du relevé")])
        self.assertEqual((self.s.looks(ME), list(self.s.to_review()["orders"])), (sorted([SWORD, AXE]), [paid]))
        rows = self.d.provider.report()
        rows[1].update(cents=300)
        self.assertEqual(self.daily(report=rows), [(other, "montant : 400 chez nous, 300 au relevé")])
        rows = self.d.provider.report() + [{**GOOD, "order": "7"}]
        rows[-1].pop("event")
        self.assertEqual(self.daily(report=rows), [("7", "inconnue chez nous")])
        self.assertIn("7", self.s.to_review()["strays"])

    def test_a_payment_the_provider_denies(self):
        order = self.d.buy(SWORD)
        self.d.wait(60)
        rows = self.d.provider.report()
        rows[0].update(state="Failed")
        self.assertEqual(self.daily(report=rows), [(order, "état : Succeeded chez nous, Failed au relevé")])
        self.assertIn(order, self.s.to_review()["orders"])

    def test_news_younger_than_the_report_wait_for_the_next(self):
        order = self.d.buy(SWORD)
        old, taken = self.d.provider.report(), self.s.now + 1
        self.d.wait(60)
        self.d.give_up(order)
        self.d.pay_back()
        self.assertEqual(self.daily(report=old, until=taken), [])
        self.assertEqual(self.daily(report=old, until=self.s.now), [])                    # apprise à la seconde du relevé : comparée demain
        self.assertEqual(self.daily(), [])

    def test_edges_of_the_period(self):
        order, made = self.d.buy(SWORD), self.s.now                  # commandée et payée à cet instant précis
        self.d.wait(60)
        gap = [(order, "payée chez nous, absente du relevé")]
        for since, until, found in ((made, made + 1, gap), (made + 1, made + 2, []), (made - 1, made, []), (made - 5, made + 5, gap)):
            self.assertEqual(self.daily(report=[], since=since, until=until), found, (since - made, until - made))

    def test_only_the_asked_period_is_compared(self):
        self.d.buy(SWORD)
        self.d.wait(days=3)
        self.assertEqual(self.daily(report=[]), [])
        self.assertEqual(len(self.daily(report=[], since=0)), 1)

    def test_a_broken_report_changes_nothing(self):
        order = self.d.order(SWORD)
        self.d.provider.move(order, "Succeeded")
        rows = self.d.provider.report()
        for bad in (rows * 2, [{**rows[0], "look": SWORD}], [{**rows[0], "cents": 4.0}], [{}], "relevé", tuple(rows), None):
            self.refused(self.s.reconcile, bad, 0, self.s.now + 1)
        for since, until in ((5, 5), (6, 5), (0.0, 5), ("0", 5)):
            self.refused(self.s.reconcile, rows, since, until, text="illisible")
        self.assertEqual(self.s.looks(ME), [])

    def test_comparison_alone(self):
        a = {k: v for k, v in GOOD.items() if k != "event"}
        self.assertEqual(gaps([a], [a]), [])
        self.assertEqual(gaps([{**a, "state": "Init"}], []), [])
        self.assertEqual([order for order, _ in gaps([{**a, "order": "10"}, {**a, "order": "9"}], [])], ["9", "10"])
        self.assertEqual(gaps([{**a, "refunded_cents": 100}], [{**a, "currency": "USD"}]), [("42", "remboursé : 100 chez nous, 0 au relevé"), ("42", "monnaie : EUR chez nous, USD au relevé")])
