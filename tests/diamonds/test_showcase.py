"""La vitrine : payer le prix lu, rendre ce qui ne plaît pas, et dire d'un objet s'il est mérité ou acheté."""
import unittest

from tests.diamonds.base import A, B, BREACH, C, HOUSE, S, SHOP, Diamonds, raw
from tools.diamonds.catalog import Catalog
from tools.diamonds.desk import Desk
from tools.estate.game import COMMANDS
from tools.estate.world import Refused

CHAIR, KETTLE, CAPE = "extra_chair", "chatty_kettle", "vow_cape"


class Window(Diamonds):
    def setUp(self):
        super().setUp()
        self.w.apply(self.p.credit, "bon", A, 60)
        self.keep("alone", A)
        self.at_shop(A)


class BuyTest(Window):
    def test_the_price_read_is_the_price_paid(self):
        for price in (4, 6, 0):
            self.never(A, "gem.buy", CHAIR, price, 0, text="Le prix a changé, regarde-le de nouveau")
        self.ask(A, "gem.buy", CHAIR, 5, 0)
        self.assertEqual(self.gems(A), (1, 60, 0))
        self.never(A, "gem.buy", CHAIR, 5, 5, text="Tu l’as déjà")

    def test_the_person_chooses_which_diamonds(self):
        """Rien ne puise en silence dans les diamants payés en euros."""
        self.never(A, "gem.buy", KETTLE, 6, -1)
        self.never(A, "gem.buy", KETTLE, 6, 7)
        self.never(A, "gem.buy", CAPE, 30, 0, text="Il te manque 24 diamants")
        self.ask(A, "gem.buy", KETTLE, 6, 2)
        self.assertEqual(self.gems(A), (2, 58, 0))

    def test_only_on_the_spot_and_out_of_trouble(self):
        self.g.truces.enter(A, "orea_refuge")
        self.never(A, "gem.buy", CHAIR, 5, 0, text="Il faut être devant la vitrine")
        self.assertEqual(self.d.window(A)["bar"], "Il faut être devant la vitrine")      # on la regarde quand même
        self.at_shop(A)
        self.assertIsNone(self.d.window(A)["bar"])
        self.x.inside[A] = "d1"
        self.never(A, "gem.buy", CHAIR, 5, 0, text="Il faut être devant la vitrine")
        del self.x.inside[A]

    def test_unknown_or_unfinished_objects(self):
        self.never(A, "gem.buy", "couronne", 5, 0, text="Cet objet n’est pas encore en vitrine")
        for change in (lambda r: r["objects"][0].update(state="game_test"), lambda r: r.update(open=False, status="proposal_not_open")):
            rows = raw()
            change(rows)
            self.d.showcase.c = Catalog(rows)
            self.never(A, "gem.buy", rows["objects"][0]["id"], rows["objects"][0]["price"], 30, text="Cet objet n’est pas encore en vitrine")

    def test_an_object_can_refuse_bought_diamonds(self):
        """Un seul réglage par objet, si un jour certains ne doivent plus s'acheter en euros."""
        rows = raw()
        next(x for x in rows["objects"] if x["id"] == CHAIR)["earned_only"] = True
        self.d.showcase.c = self.d.c = Catalog(rows)
        self.never(A, "gem.buy", CHAIR, 5, 1, text="Cet objet ne se paie qu’en diamants gagnés")
        row = next(x for x in self.d.window(A)["objects"] if x["id"] == CHAIR)
        self.assertEqual((row["earned_only"], row["pay"]), (True, {"earned": 5, "bought": 0, "missing": 0}))
        self.ask(A, "gem.buy", CHAIR, 5, 0)


class MeritTest(Window):
    def mine(self, who, object_id):
        return next(x["mine"] for x in self.d.window(who)["objects"] if x["id"] == object_id)

    def test_deserved_objects_keep_their_engraving(self):
        self.ask(A, "gem.buy", CHAIR, 5, 0)
        mine = self.mine(A, CHAIR)
        self.assertEqual((mine["label"], mine["engravings"]), ("Mérité", ("En solitaire · La Maison de l’hôte",)))

    def test_one_bought_diamond_is_enough_to_say_bought(self):
        self.ask(A, "gem.buy", CHAIR, 5, 1)
        self.assertEqual({k: self.mine(A, CHAIR)[k] for k in ("label", "engravings")}, {"label": "Acheté", "engravings": ()})

    def test_each_word_is_named_once(self):
        self.w.advance(24)
        self.keep("alone", A, door=BREACH)
        self.at_shop(A)
        self.ask(A, "gem.buy", "first_day_mirror", 14, 2)
        self.ask(A, "gem.return", "first_day_mirror")
        self.ask(A, "gem.buy", "yesterday_pane", 12, 0)
        self.assertEqual(self.mine(A, "yesterday_pane")["engravings"], ("En solitaire · La Maison de l’hôte", "En solitaire · Le Couloir d’en face"))


class ReturnTest(Window):
    def test_fourteen_days_to_change_ones_mind(self):
        self.ask(A, "gem.buy", KETTLE, 6, 2)
        self.w.advance(14 * 24)
        self.ask(A, "gem.return", KETTLE)
        self.assertEqual((self.gems(A), self.s.owned), ((6, 60, 0), {}))       # quatre gagnés et deux achetés, chacun chez soi
        self.never(A, "gem.return", KETTLE, text="Tu n’as pas cet objet")

    def test_the_margin_is_not_promised_but_it_exists(self):
        self.ask(A, "gem.buy", KETTLE, 6, 0)
        row = lambda: next(x["mine"]["return_in_s"] for x in self.d.window(A)["objects"] if x["id"] == KETTLE)
        self.assertEqual(row(), 14 * 86400)
        self.w.advance(14 * 24 + 1)
        self.assertEqual(row(), 0)
        self.w.advance(4 * 24 - 1 - S)
        self.assertEqual(row(), 0)
        self.w.advance(S)
        self.assertIsNone(row())
        self.never(A, "gem.return", KETTLE, text="Il est trop tard pour le rendre")

    def test_taking_it_again_is_for_good_and_said_before(self):
        """Essayer, rendre, reprendre sans fin changerait la vitrine en location."""
        self.ask(A, "gem.buy", KETTLE, 6, 0)
        self.ask(A, "gem.return", KETTLE)
        self.assertTrue(next(x["final"] for x in self.d.window(A)["objects"] if x["id"] == KETTLE))
        for args in ((KETTLE, 6, 0), (KETTLE, 6, 0, False)):
            self.never(A, "gem.buy", *args, text="Tu l’as déjà rendu une fois : cette fois, c’est pour de bon")
        self.ask(A, "gem.buy", KETTLE, 6, 0, True)
        self.assertIsNone(next(x["mine"]["return_in_s"] for x in self.d.window(A)["objects"] if x["id"] == KETTLE))
        self.never(A, "gem.return", KETTLE, text="Tu l’as repris pour de bon")

    def test_no_box_to_tick_the_first_time(self):
        """Qui coche « pour de bon » dès la première fois garde quand même ses quatorze jours."""
        self.ask(A, "gem.buy", KETTLE, 6, 0, True)
        self.ask(A, "gem.return", KETTLE)

    def test_nobody_returns_for_someone_else(self):
        self.ask(A, "gem.buy", KETTLE, 6, 0)
        self.at_shop(B)
        self.never(B, "gem.return", KETTLE, text="Tu n’as pas cet objet")


class KeptTest(Window):
    def test_an_object_survives_death_and_follows_the_account(self):
        self.ask(A, "gem.buy", CHAIR, 5, 0)
        self.g.truces.enter(A, "silent_city", confirmed=True)
        self.g.falls.near = lambda who, place, metres: True
        self.g.falls.fallen("mort-1", A, (1, 2))
        self.assertIn((A, CHAIR), self.s.owned)
        self.assertEqual(self.gems(A), (1, 60, 0))
        self.g.trails.account = lambda who: A if who in (A, B) else who
        self.assertEqual(next(x["mine"]["label"] for x in self.d.window(B)["objects"] if x["id"] == CHAIR), "Mérité")
        self.at_shop(B)
        self.never(B, "gem.buy", CHAIR, 5, 0, text="Tu l’as déjà")

    def test_no_door_of_the_game_takes_it(self):
        """Troc, marché, marchand, guilde, puis chaque commande du jeu, avec l'objet partout où un nom se met.

        S'il en sortait de l'or ou un objet qui se vend, un diamant acheté en euros finirait en équipement."""
        self.ask(A, "gem.buy", CHAIR, 5, 0)
        self.at_shop(B)
        self.do(A, "barter.invite", B)
        self.do(B, "barter.accept", A)
        self.no(A, "barter.offer", [[CHAIR, 1]], 0, text="Cet objet ne s’échange pas")
        self.do(A, "barter.leave")
        self.do(A, "guild.create", "Les Chaises")
        self.no(A, "guild.deposit_item", CHAIR, 1, text="Cet objet est lié à toi")
        self.no(A, "market.sell_item", CHAIR, 1, 10, text="Cet objet ne se vend pas")
        self.no(A, "market.buyback", CHAIR, 1, text="Le marchand n’en veut pas")
        gold, fill, tried = self.w.gold[A], {"s": B, "o": B, "i": 1, "n": 1, "b": True, "l": [[CHAIR, 1]]}, 0
        for command, (_, _, form) in COMMANDS.items():
            letters = form.replace("/", "")
            for at in (at for at, letter in enumerate(letters) if letter in "sol"):
                try:
                    self.do(A, command, *(CHAIR if here == at and letter != "l" else fill[letter] for here, letter in enumerate(letters)))
                except Refused:
                    pass
                tried += 1
                self.assertIn((A, CHAIR), self.s.owned, command)
                self.assertLessEqual(self.w.gold[A], gold, command)
                self.assertFalse(any(item == CHAIR for _, item in self.w.items), command)
        self.assertGreater(tried, 90)


class ScreenTest(Window):
    def test_every_price_is_also_in_euros(self):
        seen = self.d.window(A)
        self.assertEqual([x["cents"] for x in seen["objects"]], [x["price"] * self.d.c.rules["price_cents"] for x in seen["objects"]])
        cape = next(x for x in seen["objects"] if x["id"] == CAPE)
        self.assertEqual(cape["pay"], {"earned": 6, "bought": 24, "missing": 0})
        self.assertEqual(next(x for x in self.d.window(B)["objects"] if x["id"] == CAPE)["pay"], {"earned": 0, "bought": 0, "missing": 30})     # au diamant près, jamais un paquet

    def test_the_purse_tells_where_each_diamond_comes_from(self):
        self.w.advance(24)
        self.keep("one_breath", A, B, C, dry=False)
        seen = self.d.bourse(A)
        self.assertEqual((seen["earned"], seen["bought"], seen["drying"]), (6, 60, [{"count": 2, "in_s": 72 * 3600}]))
        self.assertEqual([(g["kind"], g["engraving"], g["names"]) for g in seen["gems"]],
                         [("bought", None, ()), ("earned", "En solitaire · La Maison de l’hôte", (A,)), ("earned", "D’un seul souffle · La Maison de l’hôte", (A, B, C))])

    def test_the_page_of_words_keeps_the_secrets_of_closed_doors(self):
        self.x.cleared[A] = frozenset({HOUSE})
        seen = self.d.words(A)
        self.assertEqual((seen["reserve"], seen["most"], seen["given"], seen["kept"], seen["for_others"]), (3, 3, 1, 1, 0))
        for row in seen["words"]:
            known = row["door"] == HOUSE
            self.assertEqual(row["door_name"], "La Maison de l’hôte" if known else "Une porte que tu n’as pas encore passée")
            self.assertIn(row["door"], (HOUSE, None))
        kept = next(x for x in seen["words"] if x["held"])
        self.assertEqual((kept["word"], kept["names"], kept["at"]), ("alone", (A,), self.v_.feats[kept["held"]]["at"]))

    def test_the_door_says_what_can_be_promised(self):
        self.group(A, B)
        seen = self.d.door(A, HOUSE)
        alone = next(x for x in seen["words"] if x["id"] == "alone")
        self.assertEqual((alone["diamonds"], alone["held_by"]), (6, [A]))
        self.assertEqual({x["id"]: x["bar"] for x in seen["words"] if x["id"] in ("alone", "empty_chair", "one_breath")}, {"alone": "Cette parole se donne seul", "empty_chair": None, "one_breath": None})
        self.assertEqual(next(x["text"] for x in seen["words"] if x["id"] == "before_relief"), "Tous les combats en moins de 10 min. La marche ne compte pas.")
        self.assertEqual([(p["who"], p["has_finished"]) for p in seen["party"]], [(A, True), (B, True)])
        self.assertEqual(self.d.door(C, HOUSE)["party"][0]["reserve"], 3)

    def test_watching_during_the_run(self):
        self.assertIsNone(self.d.watching(A))
        self.w.advance(24)
        rid = self.swear("before_relief", A, B, C)
        self.fight(rid, seconds=150)
        seen = self.d.watching(B)
        self.assertEqual((seen["text"], seen["parts"], seen["broken"], seen["fight_s_left"]), ("Tous les combats en moins de 6 min 40. La marche ne compte pas.", {"together": True, "in_time": True}, False, 250))
        self.fight(rid, seconds=300)
        self.assertEqual((self.d.watching(B)["broken"], self.d.watching(B)["fight_s_left"]), (True, 0))


class SecondShopTest(Diamonds):
    def test_the_real_showcase_is_closed(self):
        """Avec les vraies données, rien n'est en vente : aucun objet n'est encore dessiné."""
        d = Desk(self.g)
        self.assertFalse(d.window(A)["open"])
        self.assertFalse(any(x["on_sale"] for x in d.window(A)["objects"]))


if __name__ == "__main__":
    unittest.main()
