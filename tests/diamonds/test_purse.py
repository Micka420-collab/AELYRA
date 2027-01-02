"""La bourse : d'où vient chaque diamant, et où il va. Aucun chemin n'en crée, n'en perd ni n'en change l'origine."""
import unittest

from tests.diamonds.base import A, B, C, Diamonds, raw
from tools.diamonds.catalog import Catalog
from tools.diamonds.purse import Purse


class VoucherTest(Diamonds):
    """La porte de la boutique : un bon par commande payée."""
    def credit(self, voucher="commande-1", who=A, n=7):
        return self.w.apply(self.p.credit, voucher, who, n)

    def test_a_paid_order_gives_exactly_its_diamonds_once(self):
        for _ in range(3):                                        # la banque répète volontiers son message
            self.assertEqual(self.credit(), 7)
        self.assertEqual(self.gems(A), (0, 7, 0))                 # tout de suite : ce qui est payé ne sèche pas
        self.refused("Ce bon dit déjà autre chose", self.p.credit, "commande-1", A, 8)
        self.refused("Ce bon dit déjà autre chose", self.p.credit, "commande-1", B, 7)

    def test_only_a_sound_order(self):
        most = self.d.c.rules["voucher_max"]
        for voucher, who, n, text in (("", A, 1, "Identifiant invalide"), ("a b", A, 1, "Identifiant invalide"), ("é", A, 1, "Identifiant invalide"), (None, A, 1, "Identifiant invalide"), ("bon\x07", A, 1, "Identifiant invalide"), ("x" * 81, A, 1, "Identifiant invalide"),
                                      ("bon", "", 1, "Identifiant invalide"), ("bon", A, 0, ""), ("bon", A, -3, ""), ("bon", A, 1.0, ""), ("bon", A, True, ""), ("bon", A, most + 1, "")):
            self.refused(text, self.p.credit, voucher, who, n)
        self.credit("bon", n=most)

    def test_changing_ones_mind_gives_back_what_is_left(self):
        self.credit(n=10)
        self.at_shop(A)
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.assertEqual((self.p.left("commande-1"), self.p.held("commande-1")), (4, {"chatty_kettle": 6}))
        for _ in range(2):
            self.assertEqual(self.w.apply(self.p.recall, "commande-1"), 4)
        self.assertEqual((self.gems(A), self.p.left("commande-1")), ((0, 0, 0), 0))
        self.refused("Bon inconnu", self.p.recall, "autre")
        self.refused("Bon inconnu", self.p.left, "autre")

    def test_give_the_object_back_first_and_everything_is_refunded(self):
        self.credit(n=6)
        self.at_shop(A)
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.ask(A, "gem.return", "chatty_kettle")
        self.assertEqual(self.w.apply(self.p.recall, "commande-1"), 6)

    def test_an_object_returned_after_the_refund_gives_diamonds_not_euros(self):
        """Le bon est fermé : ce qui revient ensuite reste des diamants, la boutique ne rembourse pas deux fois."""
        self.credit(n=10)
        self.at_shop(A)
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.w.apply(self.p.recall, "commande-1")
        self.ask(A, "gem.return", "chatty_kettle")
        self.assertEqual((self.gems(A), self.p.left("commande-1"), self.w.apply(self.p.recall, "commande-1")), ((0, 6, 0), 0, 4))

    def test_a_disputed_payment_takes_everything_it_paid(self):
        self.rich(A, earned=8)
        earned = self.gems(A)[0]
        self.credit(n=5)
        self.at_shop(A)
        self.ask(A, "gem.buy", "bottled_tide", 8, 3)              # cinq gagnés, trois achetés
        for _ in range(2):
            report = self.w.apply(self.p.void, "commande-1")
            self.assertEqual(report, {"account": A, "bought": 5, "struck": 5, "refunded": 0, "objects": ("bottled_tide",)})
        self.assertEqual((self.gems(A), self.s.owned), ((earned, 0, 0), {}))      # les diamants gagnés reviennent, intacts
        self.assertEqual(self.p.left("commande-1"), 0)

    def test_dispute_after_refund(self):
        self.credit(n=10)
        self.at_shop(A)
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.w.apply(self.p.recall, "commande-1")
        self.assertEqual(self.w.apply(self.p.void, "commande-1"), {"account": A, "bought": 10, "struck": 6, "refunded": 4, "objects": ("chatty_kettle",)})
        self.assertEqual(self.w.apply(self.p.recall, "commande-1"), 4)

    def test_refund_after_dispute_gives_nothing(self):
        self.credit(n=10)
        self.w.apply(self.p.void, "commande-1")
        self.assertEqual((self.p.left("commande-1"), self.w.apply(self.p.recall, "commande-1")), (0, 0))


class LotTest(Diamonds):
    def test_the_oldest_leave_first(self):
        for i, n in enumerate((2, 3, 4)):
            self.w.apply(self.p.credit, "bon-%d" % i, A, n)
            self.w.advance(1)
        self.at_shop(A)
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.assertEqual([self.p.left("bon-%d" % i) for i in range(3)], [0, 0, 3])
        self.assertEqual(self.p.held("bon-2"), {"chatty_kettle": 1})

    def test_nothing_that_still_dries_can_be_spent(self):
        self.keep("alone", A, dry=False)
        self.at_shop(A)
        self.never(A, "gem.buy", "extra_chair", 5, 0, text="Il te manque 5 diamants")
        self.w.advance(72)
        self.ask(A, "gem.buy", "extra_chair", 5, 0)
        self.assertEqual(self.gems(A), (1, 0, 0))

    def test_one_missing_says_one(self):
        self.w.apply(self.p.credit, "bon", A, 4)
        self.at_shop(A)
        self.never(A, "gem.buy", "extra_chair", 5, 5, text="Il te manque 1 diamant")

    def test_every_movement_is_written(self):
        before = len(self.w.log)
        self.w.apply(self.p.credit, "bon", A, 5)
        self.at_shop(A)
        self.ask(A, "gem.buy", "extra_chair", 5, 5)
        self.ask(A, "gem.return", "extra_chair")
        self.w.apply(self.p.recall, "bon")
        self.assertEqual([row[2] for row in self.w.log[before:] if row[1] == "diamond"], ["bought", "spent", "bought_object", "back", "returned", "refunded"])

    def test_gold_never_moves(self):
        gold = {p: self.w.gold[p] for p in (A, B, C)}
        minted, burned = self.w.minted, self.w.burned
        self.w.apply(self.p.credit, "bon", A, 40)
        self.at_shop(A)
        self.ask(A, "gem.buy", "vow_cape", 30, 30)
        self.ask(A, "gem.return", "vow_cape")
        self.w.apply(self.p.void, "bon")
        self.assertEqual((gold, minted, burned), ({p: self.w.gold[p] for p in (A, B, C)}, self.w.minted, self.w.burned))


class AuditTest(Diamonds):
    """Chaque invariant est vu quand on le casse à la main : un audit qui ne crie jamais ne prouve rien."""
    def setUp(self):
        super().setUp()
        self.keep("one_breath", A, B, C)
        self.w.apply(self.p.credit, "bon", A, 5)
        self.at_shop(A)
        self.ask(A, "gem.buy", "extra_chair", 5, 3)
        self.earned, self.bought = self.p.of[A]

    def sees(self, text, undo):
        found = self.d.audit()
        undo()
        self.assertTrue(any(text in x for x in found), (text, found))
        self.assertEqual(self.d.audit(), [])

    def change(self, lot, **new):
        old = self.p.lots[lot]
        self.p.lots[lot] = {**old, **new}
        return lambda: self.p.lots.__setitem__(lot, old)

    def test_diamonds_from_nowhere(self):
        self.sees("diamants créés ou perdus", self.change(self.bought, left=9))
        self.sees("diamants créés ou perdus", self.change(self.bought, count=4))
        self.sees("diamants créés ou perdus", self.change(self.bought, left=-1, refunded=3))
        old, self.p.paid_with = self.p.paid_with, lambda lot: {}  # un lot vide, que rien n'explique
        undo = self.change(self.bought, count=0, left=0)
        self.p.lots[self.earned] = {**self.p.lots[self.earned], "left": 2}
        found = self.d.audit()
        self.p.paid_with = old
        undo()
        self.p.lots[self.earned] = {**self.p.lots[self.earned], "left": 0}
        self.assertIn("diamants créés ou perdus : " + self.bought, found)

    def test_no_change_leaves_a_lot_in_the_red(self):
        for lot, delta in ((self.bought, {"left": -3}), (self.bought, {"left": 4}), (self.bought, {"refunded": -1}), (self.earned, {"struck": 3})):
            self.refused("Diamants insuffisants", self.p._change, lot, "essai", **delta)

    def test_refunded_diamonds_were_bought(self):
        undo = self.change(self.earned, refunded=1, count=3)
        self.sees("diamants gagnés remboursés en euros", undo)

    def test_lots_without_owner(self):
        old = self.p.of[A]
        self.p.of[A] = old[:1]
        self.sees("lot sans propriétaire", lambda: self.p.of.__setitem__(A, old))
        other = self.p.of[B]
        self.p.of[B] = (*other, self.bought)
        self.sees("lot rangé chez quelqu’un d’autre", lambda: self.p.of.__setitem__(B, other))
        self.sees("lot sans propriétaire", self.change(self.bought, kind="offert"))

    def test_bought_without_order(self):
        old = self.p.vouchers.pop("bon")
        self.sees("diamants achetés sans commande", lambda: self.p.vouchers.__setitem__("bon", old))
        self.p.vouchers["bon"] = {**old, "back": 1}
        self.sees("bon mal remboursé", lambda: self.p.vouchers.__setitem__("bon", old))
        self.sees("diamants achetés sans commande", self.change(self.bought, **{"from": "un autre bon"}))

    def test_earned_without_feat(self):
        self.sees("diamant gagné sans exploit", self.change(self.earned, **{"from": "p0"}))
        held = dict(self.v_.held)
        self.v_.held.pop((B, *next(iter(held))[1:]))
        self.sees("diamant sans parole tenue", lambda: self.v_.held.update(held))
        self.v_.held["c:zed", "dg_breach", "alone"] = next(iter(self.v_.feats))
        self.sees("parole tenue sans exploit", lambda: self.v_.held.pop(("c:zed", "dg_breach", "alone")))

    def test_more_words_than_allowed(self):
        old = self.v_.full_at[A]
        self.v_.full_at[A] = self.w.now + 73
        self.sees("plus de paroles données que permis", lambda: self.v_.full_at.__setitem__(A, old))

    def test_objects_badly_paid(self):
        key = (A, "extra_chair")
        old = self.s.owned[key]
        back = lambda: self.s.owned.__setitem__(key, old)
        self.s.owned[key] = {**old, "price": 4}
        self.sees("objet mal payé", back)
        self.s.owned[key] = {**old, "parts": old["parts"][:1]}
        self.sees("achats et lots ne disent pas la même chose", back)
        self.s.owned[key] = {**old, "parts": ((self.earned, 2), (self.bought, 4), (self.bought, -1))}
        self.sees("objet mal payé", back)
        for lot, new in ((self.bought, {"account": B}), (self.bought, {"struck": 1}), (self.earned, {"struck": 1})):
            self.sees("objet payé avec de mauvais diamants", self.change(lot, **new))
        rows = raw()
        next(x for x in rows["objects"] if x["id"] == "extra_chair")["earned_only"] = True
        old, self.s.c = self.s.c, Catalog(rows)                   # un objet qui ne se paie qu'en diamants gagnés, payé aussi en euros
        self.sees("objet payé avec de mauvais diamants", lambda: setattr(self.s, "c", old))


class AloneTest(Diamonds):
    def test_a_purse_without_a_showcase_still_works(self):
        p = Purse(self.w, {"dry_h": 72, "voucher_max": 100})
        self.w.apply(p.credit, "bon", A, 3)
        self.assertEqual((p.audit(), p.balance(A)["bought"], self.w.apply(p.void, "bon")["objects"]), ([], 3, ()))


if __name__ == "__main__":
    unittest.main()
