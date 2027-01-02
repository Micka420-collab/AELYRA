"""L'or de style : ce que rapporte la revente d'une pièce achetée en euros ne paie que de l'apparence et du décor.

Un essai par détour. La même demande est faite deux fois : avec l'or de style seul elle est refusée, avec de l'or ordinaire elle passe.
C'est donc bien l'or qui manquait, et rien d'autre. Le dernier essai joue au hasard toutes les commandes du jeu, celles qui viendront comprises.
"""
import ast
from collections import Counter
from itertools import count
from random import Random
import re
from unittest import skipUnless

from tests.estate import test_storm
from tools.estate.game import COMMANDS, Game
from tools.estate.world import Refused as GameRefused
from tools.shop.catalog import ROOT
from tools.shop.resale import KEPT, SOLD, UNDONE
from tools.shop.till import DECOR, Till
from tests.shop.fake import DAY, ME, OTHER, Stall, again, breaking
from tests.shop.test_resale import AXE, BELL, BOW, ResaleCase, SET, STAFF, SWORD, THIRD

BOOK, BASKET = "shop_headband_sword", "shop_eelpot_sword"
HOUSE, PEN = "plot_orea_quay_house_01", "plot_orea_heights_pen_01"
MINE, YOURS = "c:moi", "c:autre"


class StyleCase(ResaleCase):
    """ME a vendu une épée 1 500 or : il a 1 350 or de style, et plus un seul or ordinaire."""

    def setUp(self):
        super().setUp()
        self.g, self.w, self.till = self.d.game, self.d.w, self.d.till
        self.first = self.d.owns(SWORD)
        self.d.do("shop.cap", 10000, who=OTHER)
        self.second = self.d.buy(SET, OTHER)
        self.d.sell(SWORD, 1500)
        self.d.take(SWORD, 1500, THIRD)
        self.d.wait(days=31)
        self.broke()
        self.assertEqual((self.d.style(), self.d.gold()), (1350, 1350))

    def broke(self):
        for purse in (MINE, "b:" + MINE):
            self.w.apply(self.w.pay, purse, None, self.w.gold[purse], "essai")

    def leave(self, amount):
        """Ne laisse que cette somme dans le coffre : le reste est parti en finitions."""
        self.w.apply(self.till.decor, MINE, None, self.d.style() - amount, "estate_style")

    def rich(self, character=YOURS, gold=5000):
        self.w.grant(character, gold=gold)

    def needs(self, purse, gold, command, *args, text="Or insuffisant"):
        """Refusé avec l'or de style seul, refusé encore s'il manque un seul or ordinaire, puis accepté. Le coffre n'a rien payé, même pas une part."""
        self.broke()
        full = self.d.style()
        self.assertGreater(full, gold)
        for part in (0, gold - 1):
            self.w.grant(purse, gold=part)
            ledger = list(self.w.log)
            with self.assertRaises(GameRefused) as caught:
                self.d.play(command, *args)
            self.assertIn(text, str(caught.exception))
            self.assertEqual(self.w.log, ledger, "un refus ne laisse aucune trace")
        self.w.grant(purse, gold=1)
        out = self.d.play(command, *args)
        self.assertEqual((self.w.gold[purse], self.d.style()), (0, full))
        return out

    def home(self):
        """Une maison, payée en or ordinaire."""
        self.w.grant(MINE, gold=self.w.rules.offers["ember"]["price_gold"])
        return self.d.play("estate.buy", HOUSE)


class BypassTest(StyleCase):
    """Chaque façon connue de changer cet or en équipement, ou en or ordinaire."""

    def test_the_bank(self):
        self.assertEqual(self.g.bank.fortune(MINE), 0, "ce coffre n'est pas une fortune : il ne paie pas de frais de garde, et n'aide pas à cacher de l'or ordinaire, qui n'y entre pas")
        self.needs("b:" + MINE, 100, "bank.withdraw", 100)
        self.needs(MINE, 100, "bank.deposit", 100)
        fee = self.g.bank.fee(300)
        self.needs("b:" + MINE, 300 + fee, "bank.send", YOURS, 300, fee, "gift")

    def test_a_coffer(self):
        """Le premier coffre est offert ; les suivants, et leur place, se paient en jouant."""
        box = self.d.play("coffer.open", "me", "Réserve")
        r = self.g.bank.r["coffers"]
        self.needs(MINE, r["person_open_gold"][1], "coffer.open", "me", "Seconde réserve")
        self.needs(MINE, r["growth"][0]["price_gold"], "coffer.grow", box)

    def test_a_guild(self):
        """Ni pour la fonder, ni pour remplir son trésor, d'où il ressortirait ordinaire."""
        self.needs(MINE, self.g.guilds.r["create_gold"], "guild.create", "Les Marées")
        self.needs(MINE, 200, "guild.deposit_gold", 200)

    def test_the_market(self):
        """Acheter un objet à un complice, ou à n'importe qui, puis le revendre."""
        self.rich()
        item = next(i for i, row in self.w.rules.items.items() if row["tradable"] and row["category"] == "resource" and row["npc_reference_gold"])
        self.w.grant(YOURS, items=((item, 5),))
        sale = self.d.play("market.sell_item", item, 1, 40, character=YOURS)
        self.needs(MINE, 40, "market.buy", sale, 40)
        animal = self.w.apply(self.g.herd.wild, "caravan_beast", YOURS)
        sale = self.d.play("market.sell_animal", animal.id, 200, character=YOURS)
        self.needs(MINE, 200, "market.buy", sale, 200)

    def test_the_merchant(self):
        """Son prix peut bouger d'un achat à l'autre : on regarde ce qu'il a vraiment pris, et dans quelle bourse."""
        why = {}
        for item in self.w.rules.items:
            with self.assertRaises(GameRefused) as caught:
                self.d.play("market.shop", item, 20)
            why.setdefault(str(caught.exception), item)
        self.assertEqual(set(why), {"Or insuffisant", "Le marchand n’en a pas"})
        self.w.grant(MINE, gold=9999)
        price = self.d.play("market.shop", why["Or insuffisant"], 20)
        self.assertEqual((self.w.gold[MINE], self.d.style()), (9999 - price, 1350))

    def test_a_craft(self):
        recipe = min(self.w.rules.recipes.values(), key=lambda r: (r["min_skill"], r["fee_gold"], r["id"]))
        self.w.grant(MINE, items=[(row["item_id"], row["qty"] * 30) for row in recipe["inputs"]])
        self.needs(MINE, recipe["fee_gold"] * 30, "craft.make", recipe["id"], 30)

    def test_a_repair(self):
        """Une bourse trop légère répare en partie : le coffre de style ne complète pas."""
        self.w.apply(self.g.hunt.wear, MINE, 9)
        bill = self.g.hunt.bill(MINE)
        with self.assertRaisesRegex(GameRefused, "au moins une pièce d’or"):
            self.d.play("gear.repair")
        self.w.grant(MINE, gold=1)
        self.assertEqual((self.d.play("gear.repair"), self.d.style(), self.w.gold[MINE]), (1, 1350, 0))
        self.assertGreater(bill, 1)
        self.assertGreater(self.g.hunt.bill(MINE), 0)

    def test_a_house_its_rooms_and_a_pen(self):
        """Une maison se revend à moitié prix, et un enclos produit : les deux se gagnent en jouant."""
        offers = self.w.rules.offers
        home = self.needs(MINE, offers["ember"]["price_gold"], "estate.buy", HOUSE)
        loft = next(r for r in offers["ember"]["rooms"] if r["id"] == "loft")
        self.needs(MINE, loft["price_gold"], "estate.room", home, "loft")
        pen = self.needs(MINE, offers["pen_small"]["price_gold"], "estate.buy", PEN)
        self.needs(MINE, offers["pen_medium"]["price_gold"], "estate.upgrade", pen)

    @skipUnless("barter.offer" in COMMANDS, "le troc arrive avec la PR 42")
    def test_the_barter(self):
        """Poser de l'or sur la table, ou payer les frais d'une proposition au tableau."""
        item = next(i for i, row in self.w.rules.items.items() if row["tradable"] and row["category"] == "resource" and row["npc_reference_gold"])
        self.w.grant(YOURS, items=((item, 5),))
        self.d.play("barter.invite", YOURS)
        self.d.play("barter.accept", MINE, character=YOURS)
        self.needs(MINE, 300, "barter.offer", [], 300)
        self.d.play("barter.leave")
        self.assertEqual(self.w.gold[MINE], 300, "l'or posé revient tel qu'il était : ordinaire")

    def test_a_second_resale(self):
        """Ce que cet or paie se revend encore en or de style, autant de fois qu'on veut. Un paiement mêlé aussi."""
        self.d.sell(AXE, 1000, OTHER)
        self.d.take(AXE, 1000, ME)
        self.assertEqual((self.d.style(), self.x.sales["v2"].style), (350, 1000))
        self.d.wait(days=31)
        self.assertEqual((self.d.style(OTHER), self.w.gold["b:" + YOURS]), (900, 2000))
        self.d.sell(AXE, 1200)
        self.d.take(AXE, 1200, OTHER)                                # 900 or de style et 300 or du Comptoir
        self.assertEqual((self.x.sales["v3"].style, self.w.gold["b:" + YOURS]), (900, 1700))
        self.d.wait(days=7)
        self.assertEqual((self.d.style(), self.d.gold(), self.w.gold[MINE]), (350 + 1080, 350 + 1080, 0), "pas un or ordinaire, même pour la part que l'acheteur a payée au Comptoir")

    def test_a_purchase_undone(self):
        """Annuler ne change pas un or en l'autre, quel que soit le chemin : chaque part retourne d'où elle venait."""
        ways = (
            lambda: self.d.do("resale.recover", who=ME), lambda: self.d.do("resale.recover", who=OTHER),
            lambda: self.d.tell(self.second, "Chargedback"), lambda: self.d.decide("cancel", self.second),
        )
        for way in ways:
            self.setUp()
            self.w.grant("b:" + MINE, gold=200)
            self.d.sell(AXE, 1500, OTHER)
            row = self.d.take(AXE, 1500, ME)
            self.assertEqual((row["paid"], self.d.style(), self.w.gold["b:" + MINE]), ("1\u202f350 or de style et 150 or du Comptoir", 0, 50))
            way()
            self.d.wait(60)
            self.assertEqual((self.x.sales["v2"].phase, self.d.style(), self.w.gold["b:" + MINE], self.w.gold[MINE]), (UNDONE, 1350, 200, 0))
            self.assertEqual((self.d.style(OTHER), self.w.gold["b:" + YOURS]), (0, 2000), "le vendeur n'a rien reçu")
            self.assertNotIn(AXE, self.s.looks(ME))
            self.tearDown()

    def test_a_purchase_refused(self):
        """L'or est parti ailleurs entre le clic et le paiement : rien n'est pris, ni d'un côté ni de l'autre."""
        self.w.grant("b:" + MINE, gold=149)
        self.d.sell(AXE, 1500, OTHER)
        self.no("resale.buy", AXE, 1500, text="Il te manque 1 or au Comptoir")
        ref = "v9.essai"
        self.assertIsNone(self.till.take(ref, MINE, YOURS, 1500, self.second + ":" + AXE))
        self.assertEqual((self.d.style(), self.w.gold["b:" + MINE], self.till.escrow()), (1350, 149, {}))
        self.assertEqual(self.till.slips[ref][:7], ("refused", MINE, 1500, 0, YOURS, self.second + ":" + AXE, 0), "le bon garde ce qui a été demandé, et rien de payé")
        self.assertFalse(self.till.back(ref), "un refus ne rend rien")
        self.assertEqual(self.d.style(), 1350)

    def test_a_death(self):
        """Ce coffre n'est pas un sac : mourir n'en fait rien tomber, et personne ne peut le ramasser."""
        self.assertEqual({holder for holder, gold in self.w.gold.items() if gold and holder.startswith("o:")}, {"o:" + MINE})
        self.assertNotIn(MINE, [holder for holder, gold in self.w.gold.items() if gold])
        before = dict(self.w.gold), dict(self.w.items), self.s.looks(THIRD)
        if hasattr(self.g, "falls"):                                 # la mort arrive avec la PR 42 : zone où l'on se bat entre joueurs, rien dans les mains
            zone = next(z["id"] for z in self.w.rules.zones.values() if z["risk"] == "opt_in_pvp")
            for who in (MINE, "c:tiers"):
                self.g.truces.enter(who, zone, confirmed=True)
                self.assertIsNone(self.g.falls.fallen("mort de " + who, who, (0, 0))["bundle"])
        self.assertEqual((dict(self.w.gold), dict(self.w.items), self.s.looks(THIRD)), before)


class DecorTest(StyleCase):
    """Ce que cet or paie vraiment."""

    def test_a_finish(self):
        home, burned = self.home(), self.w.burned
        self.d.play("estate.style", home, "main", "walls", "nacre")
        self.assertEqual((self.d.style(), self.w.burned, self.till.spent), (1350 - 90, burned + 90, {"o:" + MINE: 90}))
        self.d.play("estate.style", home, "main", "walls", "nacre")
        self.assertEqual(self.d.style(), 1260, "la même finition ne se paie pas deux fois")
        with self.assertRaisesRegex(GameRefused, "Finition inconnue"):
            self.d.play("estate.style", home, "main", "walls", "or massif")
        self.assertEqual((self.d.style(), self.till.audit()), (1260, []))

    def test_a_finish_paid_half_and_half(self):
        """Le reste vient de l'or qu'il porte, comme avant. S'il en manque un, rien n'est pris, même dans le coffre."""
        home = self.home()
        self.leave(50)
        self.w.grant(MINE, gold=69)
        before = dict(self.w.gold), dict(self.till.spent)
        with self.assertRaisesRegex(GameRefused, "Or insuffisant"):
            self.d.play("estate.style", home, "main", "floors", "mosaic")
        self.assertEqual((self.w.gold, self.till.spent), before)
        self.w.grant(MINE, gold=1)
        self.d.play("estate.style", home, "main", "floors", "mosaic")
        self.assertEqual((self.d.style(), self.w.gold[MINE], self.g.estates.owned[home].rooms["main"]["floors"]), (0, 0, "mosaic"))

    def test_without_any_style_gold_nothing_changes_for_a_player(self):
        home = self.home()
        self.leave(0)
        self.w.grant(MINE, gold=100)
        self.d.play("estate.style", home, "main", "walls", "dawn")
        self.assertEqual((self.w.gold[MINE], self.d.style()), (80, 0))

    def test_a_finish_never_comes_back_as_gold(self):
        """La maison se revend à la moitié de ce qu'elle a coûté ; ses finitions, pour rien."""
        home = self.home()
        for part, style in (("walls", "nacre"), ("floors", "mosaic")):
            self.d.play("estate.style", home, "main", part, style)
        full = self.d.style()
        self.d.play("estate.sell", home)
        self.assertEqual((self.w.gold[MINE], self.d.style()), (int(self.w.rules.offers["ember"]["price_gold"] * self.w.rules.estate["refund_ratio"]), full))

    def test_only_a_decor_that_is_destroyed(self):
        """Un autre motif, ou un décor versé à quelqu'un, se paie en or ordinaire."""
        self.assertEqual(DECOR, ("estate_style",), "ajouter un motif ici demande un essai : la chose payée ne se revend pas, ne se rembourse pas et ne sert qu'à être vue")
        for target, why in ((None, "estate_buy"), (None, "estate_room"), (YOURS, "estate_style")):
            with self.assertRaisesRegex(GameRefused, "Or insuffisant"):
                self.w.apply(self.till.decor, MINE, target, 10, why)
        self.w.grant(MINE, gold=30)
        for target, why in ((None, "estate_buy"), (None, "estate_room"), (YOURS, "estate_style")):
            self.w.apply(self.till.decor, MINE, target, 10, why)
        self.assertEqual((self.d.style(), self.w.gold[MINE], self.w.gold[YOURS], self.till.spent), (1350, 0, 10, {}), "l'or ordinaire a tout payé, le coffre pas même 1 or")

    def test_a_look(self):
        """La boutique entre joueurs, avec ou sans or ordinaire, et l'écran dit comment le prix se paie."""
        self.d.sell(AXE, 300, OTHER)
        self.d.sell(BOW, 1500, OTHER)
        page = self.d.do("resale.browse")
        self.assertEqual((page["purse"], page["style"], page["purse_text"]), (1350, 1350, "1\u202f350 or de style"))
        offers = {row["id"]: (row["pays"], row["bar"]) for row in page["offers"]}
        self.assertEqual(offers, {AXE: ("300 or de style", None), BOW: ("1\u202f350 or de style et 150 or du Comptoir", "Il te manque 150 or au Comptoir")})
        self.assertEqual((self.d.take(AXE, 300, ME)["paid"], self.d.style(), self.s.looks(ME)), ("300 or de style", 1050, [AXE]))
        self.assertEqual(self.d.do("resale.browse", who=THIRD)["purse_text"], "500 or du Comptoir")
        self.w.apply(self.w.pay, "b:c:tiers", None, 500, "essai")
        self.assertEqual(self.d.do("resale.browse", who=THIRD)["purse_text"], "Rien au Comptoir")

    def test_every_fault_of_a_chest_is_named(self):
        """L'audit refait chaque coffre à partir des bons : un autre module qui y toucherait se verrait tout de suite."""
        fault = ["%s : or de style différent de ce qui a été gagné et dépensé"]
        for source, target, chest in (("o:" + MINE, MINE, "o:" + MINE), (None, "o:" + MINE, "o:" + MINE), (None, "o:c:inconnu", "o:c:inconnu")):
            self.w.apply(self.w.pay, source, target, 5, "essai")
            self.assertEqual(self.till.audit(), [text % chest for text in fault])
            self.assertEqual(self.s.audit(), self.till.audit(), "la boutique le dit aussi")
            self.w.apply(self.w.pay, target, source, 5, "essai")
            self.assertEqual(self.till.audit(), [])
        self.till.spent["o:" + MINE] = 3
        self.assertEqual(self.till.audit(), [text % ("o:" + MINE) for text in fault])
        self.till.spent.clear()

    def test_only_the_till_names_these_chests(self):
        """Aucun autre module n'écrit ces deux préfixes : il ne pourrait donc ni vider un coffre, ni le remplir."""
        named = {file.relative_to(ROOT).as_posix() for file in (ROOT / "tools").rglob("*.py") for node in ast.walk(ast.parse(file.read_text("utf-8")))
                 if isinstance(node, ast.Constant) and type(node.value) is str and re.match(r"[or]:(?!gz)", node.value)}
        self.assertEqual(named, {"tools/shop/till.py"})


class PeopleTest(ResaleCase):
    def test_all_the_characters_of_a_person_share_one_chest(self):
        """Il appartient à la personne, pas au personnage : en changer ne perd rien et ne contourne rien."""
        names = {"c:moi": "moi", "c:moi_bis": "moi"}
        self.d.game.trails.account = lambda who: names.get(who, who)
        self.d.owns(SWORD)
        self.d.sell(SWORD, 1000)
        self.d.take(SWORD, 1000)
        self.d.wait(days=7)
        self.d.w.levels["c:moi_bis"] = 30
        self.d.w.grant("b:c:moi_bis", gold=40)
        self.s.wardrobe.enter(ME, "c:moi_bis", "blade")
        self.assertEqual((self.d.style(), self.d.gold(), self.d.w.gold["o:moi"]), (900, 940, 900), "l'or de style est commun ; celui du Comptoir reste à chaque personnage")
        self.d.w.grant("c:moi_bis", gold=135)
        home = self.d.play("estate.buy", HOUSE, character="c:moi_bis")
        self.d.play("estate.style", home, "main", "walls", "nacre", character="c:moi_bis")
        self.assertEqual((self.d.w.gold["o:moi"], self.d.till.spent), (810, {"o:moi": 90}))
        for who in names:
            with self.assertRaisesRegex(GameRefused, "Or insuffisant"):
                self.d.play("bank.withdraw", self.d.w.gold["b:" + who] + 1, character=who)

    def test_two_accomplices_are_shown_to_a_person(self):
        """Le détour que la caisse ne peut pas fermer : vendre la pièce au plus bas ici, et se faire payer le reste ailleurs, en or ordinaire."""
        g, w = self.d.game, self.d.w
        self.d.owns(SWORD)
        self.d.sell(SWORD, 90)
        self.d.take(SWORD, 90)
        fee = g.bank.fee(400)
        for source, target in ((MINE, YOURS), ("c:tiers", MINE)):    # de l'or dans l'autre sens, ou venu de quelqu'un d'autre : rien à voir avec cette vente
            self.d.play("bank.send", target, 400, fee, "gift", character=source)
        self.d.wait(days=1)
        w.apply(g.bank.deliver)
        self.assertEqual(self.s.to_review()["gifts"], {})
        self.d.play("bank.send", MINE, 400, fee, "gift", character=YOURS)
        self.d.wait(days=1)
        w.apply(g.bank.deliver)
        self.assertEqual(self.s.to_review()["gifts"], {self.ref(): {"payer": YOURS, "payee": MINE, "gold": 90, "sent": 400, "over": 0}})
        self.d.wait(days=5)
        self.assertEqual((self.x.sales["v1"].phase, self.d.style()), (SOLD, 81), "un signal ne bloque rien")
        self.d.wait(days=30)
        self.assertEqual(self.s.to_review()["gifts"], {})

    def test_the_signal_counts_one_period_and_no_more(self):
        """Une vente et un envoi comptent jusqu'à la fin de la période, pas une heure de plus. Un achat refusé ne compte jamais."""
        bank, till = self.d.game.bank, self.d.till

        def send(gold, hours):
            self.d.play("bank.send", MINE, gold, bank.fee(gold), "gift", character=YOURS)
            self.d.wait(hours * 3600)
            self.d.w.apply(bank.deliver)

        def signal(days):
            return {ref: row["sent"] for ref, row in till.gifts(days).items()}
        copy = self.d.owns(SWORD) + ":" + SWORD
        self.d.sell(SWORD, 90)
        send(40, 24)                                                 # le premier envoi vers quelqu'un arrive le lendemain
        self.d.wait(12 * 3600)
        self.assertIsNone(till.take("v9.essai", YOURS, MINE, 10 ** 6, copy))
        self.d.take(SWORD, 90)
        self.d.wait(11 * 3600)
        self.assertEqual(signal(1), {self.ref(): 40}, "arrivé il y a vingt-trois heures")
        self.d.wait(3600)
        self.assertEqual((signal(1), signal(2)), ({}, {self.ref(): 40}), "arrivé il y a vingt-quatre heures")
        send(30, 1)
        self.d.wait(10 * 3600)
        self.assertEqual((signal(1), signal(2)), ({self.ref(): 30}, {self.ref(): 70}), "vendue il y a vingt-trois heures")
        self.d.wait(3600)
        self.assertEqual((signal(1), signal(2)), ({}, {self.ref(): 70}), "vendue il y a vingt-quatre heures")

    def test_accomplices_through_the_market(self):
        """Ou payer très cher un objet sans valeur : le marché du jeu le note déjà."""
        g, w = self.d.game, self.d.w
        self.d.owns(SWORD)
        self.d.sell(SWORD, 90)
        self.d.take(SWORD, 90)
        item = next(i for i, row in w.rules.items.items() if row["tradable"] and row["category"] == "resource" and row["npc_reference_gold"])
        w.grant(MINE, gold=100, items=((item, 1),))
        w.grant(YOURS, gold=900)
        sale = self.d.play("market.sell_item", item, 1, 900)
        self.d.play("market.buy", sale, 900, character=YOURS)
        row, = self.s.to_review()["gifts"].values()
        self.assertGreater(row["over"] + row["sent"], 800)
        self.d.wait(days=40)
        self.assertEqual(self.s.to_review()["gifts"], {})


class BreakdownTest(ResaleCase):
    """Une panne au milieu d'un paiement en deux ors : rien ne change de couleur."""

    def story(self, fails=None):
        """Deux achats mêlés, l'un conclu, l'autre annulé, et des finitions entre les deux. `fails` est le rang de l'écriture qui échoue."""
        d = Stall(seed=5)
        for who, piece in ((ME, SET), (OTHER, BOOK), (OTHER, BASKET)):
            d.do("shop.cap", 10000, who=who)
            d.buy(piece, who)
        d.join(THIRD, "c:tiers")
        d.w.grant(MINE, gold=300)
        home = d.play("estate.buy", HOUSE)
        d.wait(days=31)

        def wait(*pauses):
            for seconds in pauses:
                d.w.advance(seconds / 3600)
                again(d.store.clock, d.store.now + seconds)

        def ask(who, command, *args):
            return again(d.do, command, *args, who=who, key="%d:%s-%s-%s" % (d.store.now // DAY, who, command, args[0] if args else ""))

        def sell(who, piece, amount):
            ask(who, "resale.sell", piece, amount, amount - d.resale.fee(amount))

        def paint(part, style):
            again(d.play, "estate.style", home, "main", part, style, key="%d:%s" % (d.w.now // 24, style))
        with breaking(fails) as writes:
            sell(ME, SWORD, 1000)
            ask(THIRD, "resale.buy", SWORD, 1000)
            sell(OTHER, BOOK, 850)
            wait(7 * DAY, 60)                                        # 900 or de style ; une minute de plus, et ce qui est tombé en panne s'est refait
            paint("walls", "nacre")
            ask(ME, "resale.buy", BOOK, 850)                         # 810 et 40
            sell(ME, BELL, 700)
            ask(THIRD, "resale.buy", BELL, 700)
            wait(7 * DAY, 60)                                        # le vendeur du livre a 765 or de style, et moi 630
            sell(OTHER, BASKET, 600)
            paint("floors", "mosaic")
            ask(ME, "resale.buy", BASKET, 600)                       # 510 et 90
            wait(60)
            ask(ME, "resale.recover")
            wait(60)
            paint("walls", "dusk")
        return writes[0], {
            "looks": [d.store.looks(who) for who in (ME, OTHER, THIRD)], "gold": {holder: gold for holder, gold in d.w.gold.items() if gold}, "spent": d.till.spent,
            "slips": sorted((slip.state, slip.gold, slip.style, slip.net) for slip in d.till.slips.values()), "phases": {i: x.phase for i, x in d.resale.sales.items()},
            "audit": d.store.audit() + d.w.audit(), "wait": (d.resale.outbox, d.resale.stuck), "room": d.game.estates.owned[home].rooms["main"],
        }

    def test_a_breakdown_at_any_write(self):
        writes, clean = self.story()
        self.assertEqual((clean["audit"], clean["wait"], clean["spent"]), ([], ({}, {}), {"o:" + MINE: 230}))
        self.assertEqual(clean["slips"], [("back", 600, 510, 0), ("paid", 700, 0, 630), ("paid", 850, 810, 765), ("paid", 1000, 0, 900)])
        self.assertEqual(clean["gold"], {MINE: 165, "b:" + MINE: 2000 - 40, "b:" + YOURS: 2000, "b:c:tiers": 300, "o:" + MINE: 490, "o:" + YOURS: 765})
        self.assertGreater(writes, 100)
        for fails in range(1, writes + 1):
            self.assertEqual(self.story(fails)[1], clean, fails)


class StormTest(test_storm.StormTest):
    """Toutes les commandes du jeu, au hasard, chez cinq personnes dont le coffre de style est plein."""
    test_every_command_succeeds_and_nothing_is_created = None
    TIDES = (10, 11, 12, 13, 23, 24, 25, 26, 36, 37, 38, 39)        # jours de marée pendant la fête, trois années de suite

    def fill(self):
        """De vraies ventes : quelqu'un d'autre paie en or ordinaire, chacun est payé en or de style."""
        for who in test_storm.PEOPLE:
            if self.till.style(who) < 500:
                self.w.grant("b:c:client", gold=2000)
                ref = "v%d.essai" % next(self.number)
                self.assertEqual(self.till.take(ref, "c:client", who, 2000, "essai:" + ref), 0)
                self.till.pay(ref, 1800)

    def order(self, rng, who):
        """Les mêmes demandes, plus de finitions, et parfois le nom d'un coffre écrit à la place d'un autre nom."""
        homes, styles = [e.id for e in self.g.estates.owned.values() if e.owner == who and "main" in e.rooms], self.w.rules.estate["styles"]
        command, args = super().order(rng, who)
        if homes and rng.random() < .03:
            part = rng.choice(sorted(styles))
            return "estate.style", (rng.choice(homes), "main", part, rng.choice(styles[part])["id"])
        if rng.random() < .03:
            args = tuple("o:" + rng.choice(test_storm.PEOPLE) if type(a) is str and rng.random() < .5 else a for a in args)
        return command, args

    def attempt(self, who, command, args):
        """Fait la demande et rend ses lignes dans le grand livre de l'or, ou rien si elle est refusée."""
        mark = len(self.w.log)
        try:
            self.do(who, command, *args)
        except GameRefused:
            self.assertEqual(len(self.w.log), mark, command)
            return None
        return [row for row in self.w.log[mark:] if row[1] == "gold"]

    def someone(self, rng):
        """Qui agit. Un troc se conclut en quelques minutes : l'autre personne répond vite (le troc arrive avec la PR 42)."""
        barter = getattr(self.g, "barter", None)
        busy = [who for row in barter.tables.values() for who in row["sides"]] + [who for who, _ in barter.asked.values()] if barter else ()
        return rng.choice(busy if busy and rng.random() < .5 else test_storm.PEOPLE)

    def chests(self):
        return {holder: gold for holder, gold in self.w.gold.items() if holder.startswith("o:")}

    def test_every_command_of_the_game(self):
        """Chaque demande est faite sans un or ordinaire, puis avec. Le coffre paie les finitions, au prix exact ; partout ailleurs, il ne remplace rien."""
        rng, w, g = Random(4), self.w, self.g
        self.till, self.number, done, needed, decor = Till(g.bank, g.estates), count(1), Counter(), Counter(), Counter()
        self.peopled(rng)
        w.levels["c:client"] = 30
        for year, tide in enumerate(self.TIDES):
            w.now = max(w.now, (28 * tide - 1) * 24.0 - 100)
            self.crews()
            w.now = max(w.now, (28 * tide - 1) * 24.0)
            for step in range(6000):
                if step % 6 == 0:
                    self.moment(rng, step > 3000)
                if step % 100 == 0:
                    self.fill()
                who = self.someone(rng)
                command, args = self.order(rng, who)
                guild, before = g.guilds.guild_of(who), self.chests()
                purses = {purse: w.gold[purse] for purse in (who, "b:" + who, *([guild.holder] if guild else ()))}
                w.apply(lambda: [w.pay(purse, "y:" + purse, gold, "mis de côté") for purse, gold in purses.items()])
                alone = self.attempt(who, command, args)
                w.apply(lambda: [w.pay("y:" + purse, purse, gold, "rendu") for purse, gold in purses.items()])
                rows = self.attempt(who, command, args) if alone is None else alone
                done[command] += rows is not None
                if alone is None and any(row[2] in purses for row in rows or ()):
                    needed[command] += 1                             # refusée avec l'or de style seul, payée en or ordinaire
                touched = [row[2:] for row in rows or () if "o:" in (str(row[2])[:2], str(row[3])[:2])]
                if command == "estate.style" and touched:
                    price = next(s["price_gold"] for s in w.rules.estate["styles"][args[2]] if s["id"] == args[3])
                    self.assertEqual(touched, [("o:" + who, None, price, "estate_style")])
                    before["o:" + who] -= price
                    decor[args[3]] += 1
                else:
                    self.assertEqual(touched, [], command)
                self.assertEqual(self.chests(), before, command)
            self.assertEqual((w.audit(), self.till.audit()), ([], []))
            missing = {c for c in COMMANDS if not done[c]}
            if year >= 3 and not missing:                            # les demandes rares ont aussi eu leur chance
                break
        self.assertEqual(missing, set(), "chaque commande doit aussi réussir, sinon l'essai ne prouve rien")
        self.assertEqual(set(decor), {s["id"] for rows in w.rules.estate["styles"].values() for s in rows if s["price_gold"]})
        wanted = {"animal.breed", "bank.deposit", "bank.send", "bank.withdraw", "coffer.grow", "coffer.open", "craft.make", "estate.buy", "estate.room", "estate.upgrade", "feast.fit", "feast.light",
                  "gear.repair", "guild.create", "guild.deposit_gold", "guild.sign", "guild.withdraw", "market.buy", "market.sell_item", "market.shop"}
        self.assertEqual((wanted - set(needed), needed["estate.style"]), (set(), 0), "chacune a été refusée avec l'or de style seul, puis payée en or ordinaire")
