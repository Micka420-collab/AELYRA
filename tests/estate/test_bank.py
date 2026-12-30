"""Comptoir des Marées et villes des titans : droits, envois, frais, coffres, coursiers et tentatives de triche."""
from collections import Counter
from random import Random
from unittest.mock import patch

from tools.estate import world
from tools.estate.world import Refused
from tests.estate.test_rarity import A, B, C, REF, RULES, Rare

BANK = RULES.economy["bank"]
D, E = "c:dan", "c:eva"
ORE = "ore_fragment"


class City(Rare):
    def setUp(self):
        super().setUp()
        self.b = self.g.bank
        for who in (D, E):
            self.w.levels[who] = 20

    def go(self, who, zone):
        self.g.truces.enter(who, zone, confirmed=True)

    def guild(self, *members):
        gid = self.do(A, "guild.create", "Quai Nord")
        for who in members:
            self.do(A, "guild.invite", who)
            self.do(who, "guild.accept", gid)
        return self.g.guilds.guilds[gid]

    def refused(self, action, *args):
        with self.assertRaises(Refused):
            self.w.apply(action, *args)


class AccountTest(City):
    def test_money_moves_and_never_appears(self):
        total = sum(self.w.gold.values())
        self.do(A, "bank.deposit", 5000)
        self.do(A, "bank.withdraw", 1200)
        self.assertEqual((self.w.gold[A], self.w.gold[self.b.account(A)]), (16200, 3800))
        self.no(A, "bank.withdraw", 3801, text="insuffisant")
        for bad in (0, -5, True, 1.5, 10 ** 10):
            self.no(A, "bank.deposit", bad)
            self.no(A, "bank.withdraw", bad)
        self.assertEqual(sum(self.w.gold.values()), total)

    def test_counter_is_in_a_city(self):
        self.go(A, "silent_city")
        for command, args in (("bank.deposit", (1,)), ("bank.withdraw", (1,)), ("bank.send", (B, 10, 1, "gift")), ("coffer.open", ("me", "Coffre"))):
            self.no(A, command, *args, text="ville")

    def test_replayed_request_pays_once(self):
        for _ in range(3):
            self.g.do("0:clé", A, "bank.deposit", 100)
        self.assertEqual(self.w.gold[self.b.account(A)], 100)
        with self.assertRaises(Refused):
            self.g.do("0:clé", A, "bank.deposit", 200)

    def test_guard_shuts_now_and_opens_tomorrow(self):
        self.do(A, "bank.deposit", 1000)
        vid = self.do(A, "coffer.open", "me", "Coffre")
        self.give(A, (ORE, 5))
        self.do(A, "coffer.put", vid, ORE, 5)
        self.no(A, "bank.guard", False, text="déjà")
        self.do(A, "bank.guard", True)
        for command, args in (("bank.withdraw", (1,)), ("bank.send", (B, 10, 1, "gift")), ("coffer.take", (vid, ORE, 1))):
            self.no(A, command, *args, text="verrouillé")
        self.do(A, "bank.deposit", 10)                              # déposer reste possible
        self.do(A, "bank.guard", False)
        self.no(A, "bank.withdraw", 1, text="verrouillé")
        self.w.advance(BANK["guard"]["release_h"] - .1)
        self.no(A, "bank.withdraw", 1, text="verrouillé")
        self.do(A, "bank.guard", True)                              # la vraie personne revient à temps
        self.w.advance(48)
        self.no(A, "bank.withdraw", 1, text="verrouillé")
        self.do(A, "bank.guard", False)
        self.w.advance(BANK["guard"]["release_h"])
        self.do(A, "bank.withdraw", 1)


class TransferTest(City):
    def setUp(self):
        super().setUp()
        self.do(A, "bank.deposit", 10000)

    def arrive(self, hours=24):
        self.w.advance(hours)
        return self.w.apply(self.b.deliver)

    def test_arrives_later_once_and_burns_the_fee(self):
        burned = self.w.burned
        sid = self.do(A, "bank.send", B, 100, 3, "gift")
        self.assertEqual((self.w.gold[self.b.account(A)], self.w.gold["t:" + sid]), (9897, 103))
        self.assertEqual(self.arrive(23), [])                        # premier envoi vers cette personne : un jour
        self.assertEqual(self.arrive(1), [sid])
        self.assertEqual(self.arrive(0), [])
        self.assertEqual((self.w.gold[self.b.account(B)], self.w.gold[B], self.w.burned - burned), (100, 20000, 3))
        self.no(A, "bank.cancel", sid, text="arrivé")
        again = self.do(A, "bank.send", B, 100, 3, "gift")
        self.assertEqual(self.arrive(1), [again], "une personne connue reçoit en une heure")
        self.do(A, "bank.send", B, BANK["transfer"]["long_above_gold"] + 1, 16, "debt")
        self.assertEqual(self.arrive(2), [], "un gros envoi attend toujours")

    def test_cancel_gives_everything_back(self):
        sid = self.do(A, "bank.send", B, 100, 3, "gift")
        self.no(B, "bank.cancel", sid)
        self.do(A, "bank.cancel", sid)
        self.assertEqual(self.w.gold[self.b.account(A)], 10000)
        self.no(A, "bank.cancel", sid)
        self.assertEqual(self.arrive(), [])
        sid = self.do(A, "bank.send", B, 100, 3, "gift")
        self.w.advance(24)
        self.no(A, "bank.cancel", sid, text="arrivé")                 # l'heure est passée, même si le serveur n'a pas encore remis

    def test_refusals_never_reveal_a_block(self):
        texts = set()
        self.do(B, "voice.block", A, True)
        for target in (B, "c:personne", A, "g:1", "b:" + C):
            with self.assertRaises(Refused) as caught:
                self.do(A, "bank.send", target, 10, 1, "gift")
            texts.add(str(caught.exception))
        self.assertEqual(texts, {"Destinataire introuvable"})

    def test_price_shown_level_reason_and_limits(self):
        self.no(A, "bank.send", B, 100, 2, "gift", text="frais")
        self.no(A, "bank.send", B, 100, 3, "vente contre euros", text="Motif")
        self.no(A, "bank.send", B, -100, -3, "gift")
        self.w.levels[A] = 7
        self.no(A, "bank.send", B, 10, 1, "gift", text="niveau")
        self.w.levels[A] = 10
        limit = 10 * BANK["transfer"]["daily_per_level_gold"]
        self.no(A, "bank.send", B, limit + 1, self.b.fee(limit + 1), "gift", text="Limite")
        sid = self.do(A, "bank.send", B, limit, self.b.fee(limit), "gift")
        self.do(A, "bank.cancel", sid)
        self.no(A, "bank.send", B, 1, 1, "gift", text="Limite")       # annuler ne rouvre pas la limite
        for _ in range(BANK["transfer"]["days_per_week"] - 1):
            self.w.advance(24)
            self.do(A, "bank.send", B, limit, self.b.fee(limit), "gift")
        self.w.advance(24)
        self.assertEqual(self.b.left(A), 0, "la semaine a aussi sa limite")

    def test_splitting_never_saves_a_fee(self):
        for gold in range(1, 400):
            self.assertLessEqual(self.b.fee(gold), sum(self.b.fee(part) for part in (gold // 2, gold - gold // 2) if part))
        self.assertGreaterEqual(BANK["transfer"]["fee_bps"], RULES.economy["market_fee_bps"], "un envoi ne coûte jamais moins qu’une vente")

    def test_queue_is_bounded(self):
        for _ in range(BANK["transfer"]["pending_max"]):
            self.do(A, "bank.send", B, 1, 1, "gift")
        self.no(A, "bank.send", B, 1, 1, "gift", text="route")

    def test_signals_point_and_never_punish(self):
        self.w.grant(self.b.account(D), 50000)
        for i in range(BANK["watch"]["senders"]):
            who = "c:mule%d" % i
            self.w.levels[who] = 9
            self.w.grant(self.b.account(who), 1000)
            self.do(who, "bank.send", D, 300, 9, "gift")
        self.arrive()
        self.do(D, "bank.send", E, 1200, 36, "gift")
        rows = {r["who"]: r["why"] for r in self.b.signals()}
        self.assertEqual(set(rows), {D})
        self.assertLessEqual({"many_senders", "young_senders"}, set(rows[D]))
        self.do(D, "bank.withdraw", 10)
        self.w.advance(24 * BANK["watch"]["days"] + 1)
        self.assertEqual(self.b.signals(), [])

    def test_statement_shows_only_mine(self):
        self.do(B, "bank.deposit", 777)
        self.do(A, "bank.send", B, 100, 3, "gift")
        self.arrive()
        self.assertEqual([(r["gold"], r["why"]) for r in self.b.statement(A)], [(-103, "transfer_out"), (10000, "bank_deposit")])
        self.assertEqual([(r["gold"], r["why"]) for r in self.b.statement(B)], [(100, "transfer_in"), (777, "bank_deposit")])
        self.assertFalse(any("c:" in repr(r) for r in self.b.statement(B)))


class CustodyTest(City):
    def test_free_below_threshold_then_gentle(self):
        for gold, due in ((0, 0), (2000, 0), (3000, 10), (5000, 30), (15000, 230), (20000, 380)):
            self.w.gold[D], self.w.minted = gold, self.w.minted + gold - self.w.gold[D]
            self.assertEqual(self.b.custody_due(D), due)

    def test_hiding_gold_elsewhere_changes_nothing(self):
        due = self.b.custody_due(A)
        self.do(A, "bank.deposit", 15000)
        self.assertEqual(self.b.custody_due(A), due)
        self.do(A, "bank.send", B, 1000, 30, "gift")
        self.assertEqual(self.b.custody_due(A), due)

    def test_absence_costs_nothing(self):
        self.assertEqual(self.w.apply(self.b.keep, A), 0)               # première semaine connue
        self.w.advance(168 * 20)
        due = self.b.custody_due(A)
        self.assertEqual(self.w.apply(self.b.keep, A), due, "une seule semaine, après vingt d’absence")
        self.assertEqual(self.w.apply(self.b.keep, A), 0)
        self.assertGreater(self.w.gold[A], 19000)

    def test_guild_threshold_grows_with_its_members(self):
        g = self.guild(B, C)
        self.do(A, "guild.deposit_gold", 7000)
        free = BANK["custody"]["guild"][0]["above_gold"] + 3 * BANK["custody"]["guild_free_per_member_gold"]
        self.assertEqual(self.b.custody_due(g.holder), (7000 - free) // 100)
        self.w.apply(self.b.keep, g.holder)
        self.w.advance(168)
        self.assertEqual(self.w.apply(self.b.keep, g.holder), (7000 - free) // 100)


class CofferTest(City):
    def setUp(self):
        super().setUp()
        self.give(A, (ORE, 500), "lisane_pearl")
        self.vid = self.do(A, "coffer.open", "me", "Réserve")

    def test_rights_step_by_step(self):
        put, take = ("coffer.put", self.vid, ORE, 5), ("coffer.take", self.vid, ORE, 5)
        self.do(A, *put)
        self.give(B, (ORE, 20))
        for right, can in ((None, ()), ("look", ()), ("put", (put,)), ("take", (put, take))):
            if right:
                self.do(A, "coffer.share", self.vid, B, right)
                self.assertIn(ORE, self.b.content(B, self.vid))
            else:
                self.refused(self.b.content, B, self.vid)
            for order in (put, take):
                self.do(B, *order) if order in can else self.no(B, *order, text="accès")
        for command, args in (("coffer.share", (C, "take")), ("coffer.grow", ()), ("coffer.close", ())):
            self.no(B, command, self.vid, *args, text="accès")
        self.do(A, "coffer.share", self.vid, B, None)
        self.no(B, *take, text="accès")

    def test_borrowing_has_a_daily_limit(self):
        self.do(A, "coffer.share", self.vid, B, "take")
        self.w.grant(self.b.coffers[self.vid].holder, 0, [(ORE, RULES.items[ORE]["stack_limit"] * 40)])
        full = BANK["coffers"]["takes_per_day"]
        self.no(B, "coffer.take", self.vid, ORE, RULES.items[ORE]["stack_limit"] * (full + 1), text="assez")
        self.do(B, "coffer.take", self.vid, ORE, RULES.items[ORE]["stack_limit"] * full)
        self.no(B, "coffer.take", self.vid, ORE, 1, text="assez")
        self.do(A, "coffer.take", self.vid, ORE, RULES.items[ORE]["stack_limit"] * 2)     # chez soi, aucune limite
        self.w.advance(24)
        self.do(B, "coffer.take", self.vid, ORE, 1)

    def test_bound_items_stay_with_their_owner(self):
        self.do(A, "coffer.put", self.vid, "lisane_pearl", 1)
        self.do(A, "coffer.share", self.vid, B, "take")
        self.no(B, "coffer.take", self.vid, "lisane_pearl", 1, text="lié")
        self.do(A, "coffer.take", self.vid, "lisane_pearl", 1)
        self.guild()
        shared = self.do(A, "coffer.open", "guild", "Commun")
        self.no(A, "coffer.put", shared, "lisane_pearl", 1, text="lié")

    def test_size_price_and_closing(self):
        size, item = BANK["coffers"]["stacks"], RULES.items[ORE]["stack_limit"]
        self.give(A, (ORE, item * (size + 1)))
        self.do(A, "coffer.put", self.vid, ORE, item * size)
        self.no(A, "coffer.put", self.vid, ORE, 1, text="plein")
        self.no(A, "coffer.close", self.vid, text="Vide")
        gold = self.w.gold[A]
        self.assertEqual(self.do(A, "coffer.grow", self.vid), 80)
        self.assertEqual(gold - self.w.gold[A], 60)
        self.do(A, "coffer.put", self.vid, ORE, 1)
        for _ in range(3):
            self.do(A, "coffer.grow", self.vid)
        self.no(A, "coffer.grow", self.vid, text="plus grande")
        self.do(A, "coffer.open", "me", "Deux")
        self.do(A, "coffer.open", "me", "Trois")
        self.no(A, "coffer.open", "me", "Quatre", text="tous")

    def test_ledger_names_who_took_what(self):
        self.do(A, "coffer.put", self.vid, ORE, 5)
        self.do(A, "coffer.share", self.vid, B, "take")
        self.do(B, "coffer.take", self.vid, ORE, 2)
        self.assertEqual([(r["who"], r["qty"]) for r in self.b.ledger(A, self.vid)], [(B, -2), (A, 5)])
        self.refused(self.b.ledger, C, self.vid)


class GuildBankTest(City):
    def test_two_people_for_a_big_withdrawal(self):
        g = self.guild(B, C)
        self.do(A, "guild.deposit_gold", 9000)
        self.do(A, "guild.withdraw", 600)                            # personne ne peut signer : le fondateur reste libre
        self.w.advance(24)
        for who in (B, C):
            self.do(A, "guild.promote", who, "officer")
        self.no(B, "guild.ask", 4000, text="trop récent")
        self.w.advance(BANK["guild_two_keys"]["rank_age_h"])
        self.do(A, "guild.withdraw", 500)
        self.no(A, "guild.withdraw", 1, text="deuxième")
        rid = self.do(B, "guild.ask", 4000)
        self.no(B, "guild.sign", rid, 4000, text="autre personne")
        self.no(C, "guild.sign", rid, 4000, text="sans limite")       # deux officiers ne suffisent pas
        self.no(A, "guild.sign", rid, 3000, text="montant")
        self.do(A, "guild.sign", rid, 4000)
        self.assertEqual((self.w.gold[g.holder], self.w.gold[B]), (3900, 24000))
        self.no(A, "guild.sign", rid, 4000, text="valable")

    def test_demoted_or_late_requests_die(self):
        self.guild(B, C)
        self.do(A, "guild.deposit_gold", 9000)
        self.do(A, "guild.promote", B, "officer")
        self.w.advance(BANK["guild_two_keys"]["rank_age_h"])
        rid = self.do(B, "guild.ask", 1000)
        self.no(B, "guild.ask", 1000, text="en attente")
        self.do(A, "guild.promote", B, "member")
        self.no(A, "guild.sign", rid, 1000, text="plus ce droit")
        self.do(A, "guild.promote", B, "officer")
        self.no(A, "guild.sign", rid, 1000, text="plus ce droit")      # rendu, le rang doit mûrir de nouveau
        self.w.advance(BANK["guild_two_keys"]["expires_h"] + 1)
        self.no(A, "guild.sign", rid, 1000, text="valable")
        rid = self.do(B, "guild.ask", 1000)
        self.do(A, "guild.refuse", rid)
        self.no(C, "guild.ask", 10, text="rang")

    def test_guild_coffer_follows_ranks(self):
        g = self.guild(B)
        vid = self.do(A, "coffer.open", "guild", "Commun")
        self.give(B, (ORE, 10))
        self.do(B, "coffer.put", vid, ORE, 10)                        # une recrue dépose
        self.no(B, "coffer.take", vid, ORE, 1, text="accès")
        self.no(C, "coffer.put", vid, ORE, 1, text="accès")
        self.do(A, "coffer.share", vid, "recruit", "take")
        self.do(B, "coffer.take", vid, ORE, 1)
        self.do(B, "guild.leave")
        self.no(B, "coffer.take", vid, ORE, 1, text="accès")
        self.no(A, "guild.disband", text="coffres")
        self.do(A, "coffer.take", vid, ORE, 9)
        self.do(A, "coffer.close", vid)
        self.do(A, "guild.disband")
        self.assertNotIn(g.id, self.g.guilds.guilds)


    def test_growing_a_guild_coffer_counts_like_any_expense(self):
        g = self.guild(B)
        self.do(A, "guild.promote", B, "officer")
        self.do(A, "guild.deposit_gold", 9000)
        vid = self.do(A, "coffer.open", "guild", "Commun")
        before = self.w.gold[g.holder]
        with patch.dict(self.w.rules.ranks["officer"], permissions=[*self.w.rules.ranks["officer"]["permissions"], "promote"]):
            limit = self.w.rules.ranks["officer"]["withdraw_per_day"]
            self.do(B, "coffer.grow", vid)                            # 60 puis 180 : la limite du jour s'entame
            self.do(B, "coffer.grow", vid)
            self.no(B, "coffer.grow", vid, text="Limite")
            self.assertEqual(before - self.w.gold[g.holder], 240)
            self.no(B, "guild.withdraw", limit - 239, text="Limite")
            self.do(B, "guild.withdraw", limit - 240)
        with patch.dict(self.w.rules.ranks["officer"], permissions=["promote"]):       # diriger sans droit de retrait
            self.w.advance(24)
            self.no(B, "coffer.grow", vid, text="trésor")
        self.do(A, "coffer.grow", vid)                                # le fondateur n'a pas de limite

    def test_a_locked_account_spends_no_guild_gold(self):
        g = self.guild(B)
        self.do(A, "guild.deposit_gold", 9000)
        vid = self.do(A, "coffer.open", "guild", "Commun")
        self.do(A, "bank.guard", True)
        before = self.w.gold[g.holder]
        for action, *args in (("coffer.open", "guild", "Deux"), ("coffer.open", "me", "Deux"), ("coffer.grow", vid), ("estate.buy", "plot_orea_refuge_guild_hq_01"), ("guild.withdraw", 10)):
            self.no(A, action, *args, text="verrouillé")
        self.assertEqual(self.w.gold[g.holder], before)

    def test_the_signer_learns_whose_account_is_locked(self):
        self.guild(B)
        self.do(A, "guild.deposit_gold", 9000)
        self.do(A, "guild.promote", B, "officer")
        self.w.advance(BANK["guild_two_keys"]["rank_age_h"])
        rid = self.do(B, "guild.ask", 1000)
        self.do(B, "bank.guard", True)
        self.no(A, "guild.sign", rid, 1000, text="Son compte")
        self.do(A, "bank.guard", True)
        self.no(A, "guild.sign", rid, 1000, text="Ton compte")

    def test_an_officer_can_build_alone(self):
        self.guild(B)
        self.do(A, "guild.deposit_gold", 9000)
        self.do(A, "guild.promote", B, "officer")
        eid = self.do(A, "estate.buy", "plot_orea_refuge_guild_house_01")
        e = self.g.estates.owned[eid]
        room = min((r for r in RULES.offers[e.offer]["rooms"] if r["id"] not in e.rooms), key=lambda r: r["price_gold"])
        self.no(B, "estate.room", eid, room["id"], room["price_gold"] - 1, text="prix")
        self.no(B, "estate.room", eid, room["id"], str(room["price_gold"]), text="mal formée")
        self.do(B, "estate.room", eid, room["id"], room["price_gold"])
        self.assertIn(room["id"], e.rooms)

    def test_a_price_nobody_can_pay_is_refused_before_the_fee(self):
        self.give(A, (ORE, 5))
        market = self.g.market
        top = market.highest({"item": ORE, "qty": 5})
        gold = self.w.gold[A]
        self.no(A, "market.sell_item", ORE, 5, top + 1, text="Personne")
        self.assertEqual(self.w.gold[A], gold)
        lid = self.do(A, "market.sell_item", ORE, 5, top)
        buyer = D
        self.w.levels[buyer] = RULES.economy["market_hold"]["level_max"]
        self.w.grant(buyer, top)
        self.do(buyer, "market.buy", lid, top)                        # le plus haut niveau, lui, le peut
        self.assertEqual(self.w.items[(buyer, ORE)], 5)

class LedgerTest(City):
    def test_old_requests_are_forgotten_but_never_replayed(self):
        gold = self.w.gold[A]
        self.assertIsNone(self.g.do("0:a", A, "bank.deposit", 100))
        self.w.run("sans-date", A, self.b.deposit, 10)
        for early in ("2:x", "999999999:x"):
            with self.assertRaises(Refused):
                self.g.do(early, A, "bank.deposit", 1)
        self.w.advance(24 * 10)
        self.assertEqual(self.w.forget(3), 1)
        with self.assertRaises(Refused):
            self.g.do("0:a", A, "bank.deposit", 100)
        self.w.run("sans-date", A, self.b.deposit, 10)     # entrée interne : connue pour toujours, rejouée sans effet
        self.assertIsNone(self.g.do("10:a", A, "bank.deposit", 1))
        self.assertEqual(self.w.gold[A], gold - 111)

    def test_a_client_must_date_its_requests(self):
        gold = self.w.gold[A]
        for key in ("sans-date", "", ":a", "hier:a", "-1:a", "1.5:a", "²:a", "٣:a", " 0:a", None, 7, b"0:a"):
            with self.subTest(key=key), self.assertRaisesRegex(Refused, "sans date"):
                self.g.do(key, A, "bank.deposit", 1)
        self.assertEqual((self.w.gold[A], self.w.done), (gold, {}))

    def test_a_client_cannot_fill_the_memory(self):
        with patch.object(world, "MAX_REQUESTS", 20):
            for i in range(20):
                self.g.do("0:%d" % i, A, "bank.deposit", 1)
            with self.assertRaisesRegex(Refused, "Trop de demandes"):
                self.g.do("0:20", A, "bank.deposit", 1)
            self.g.do("0:3", A, "bank.deposit", 1)          # rejouer reste permis, et sans effet
            self.g.do("0:20", B, "bank.deposit", 1)         # la limite d'une personne ne gêne pas les autres
            self.assertEqual(self.w.gold[self.b.account(A)], 20)
            for day in range(1, 40):
                self.w.advance(24)
                self.w.forget()
                for i in range(20):
                    self.g.do("%d:%d" % (day, i), A, "bank.deposit", 1)
                self.assertLessEqual(sum(len(k) for who in self.w.done.values() for k in who.values()), 81)
        self.assertEqual({len(p) for who in self.w.done.values() for k in who.values() for p, _ in k.values()}, {32})
        self.assertEqual(self.w.audit(), [])

    def test_the_journal_moves_to_an_archive(self):
        self.do(A, "bank.deposit", 100)
        self.w.seal()
        self.w.advance(24 * 40)
        self.do(A, "bank.withdraw", 50)
        paper = self.w.archive(30)
        self.assertTrue(paper["rows"] and self.w.verify(paper))
        self.assertEqual([row["gold"] for row in self.b.statement(A)], [-50])
        self.assertEqual(self.w.audit(), [])
        self.assertFalse(self.w.verify(paper, "autre"))
        paper["rows"][0] = (0.0, "gold", None, A, 1, "grant")
        self.assertFalse(self.w.verify(paper))
        self.assertEqual(self.w.archive(30)["rows"], [])

    def test_a_rewritten_past_is_seen(self):
        self.do(A, "bank.deposit", 100)
        first = self.w.seal()
        self.assertEqual(self.w.seal(), first, "rien de neuf, même empreinte")
        self.do(A, "bank.withdraw", 50)
        self.assertNotEqual(self.w.seal(), first)
        self.assertEqual(self.w.audit(), [])
        kept, self.w.log[0] = self.w.log[0], (0.0, "gold", None, A, 1, "grant")
        self.assertIn("journal modifié après coup", self.w.audit())
        self.w.log[0] = kept

    def test_a_copied_item_is_seen(self):
        self.give(A, (ORE, 3))
        self.w.items[(B, ORE)] += 1
        self.assertIn("objet doublé ou perdu : " + ORE, self.w.audit())
        self.w.items[(B, ORE)] -= 1

    def test_storm_of_random_requests(self):
        """Des milliers de demandes prises au hasard, dont des doublons et des montants absurdes : rien ne se crée, rien ne se perd."""
        rng, people = Random(11), (A, B, C, D, E)
        self.guild(B, C)
        self.do(A, "guild.promote", B, "officer")
        for who in people:
            self.give(who, (ORE, 400), ("living_fiber", 200))
        gold, items = sum(self.w.gold.values()) + self.w.burned, sum(self.w.items.values())
        done, tried, last = Counter(), set(), None
        papers = []
        for i in range(6000):
            who, vaults = rng.choice(people), list(self.b.coffers) or ["v0"]
            n = rng.choice((1, 3, 40, 500, 5000, 0, -7, True, 10 ** 12))
            vid, item, other = rng.choice(vaults), rng.choice((ORE, "living_fiber", "rien")), rng.choice(people)
            orders = [("bank.deposit", n), ("bank.withdraw", n), ("bank.send", other, n, self.b.fee(n) if type(n) is int and 0 < n < 10 ** 9 else 1, "gift"), ("bank.cancel", rng.choice(list(self.b.pending) or ["t0"])),
                      ("bank.guard", rng.random() < .05), ("coffer.open", rng.choice(("me", "guild")), "Coffre"), ("coffer.put", vid, item, n), ("coffer.put", vid, item, n), ("coffer.take", vid, item, n),
                      ("coffer.share", vid, rng.choice((other, "recruit", "member")), rng.choice(("look", "put", "take", None))), ("coffer.grow", vid), ("coffer.close", vid),
                      ("guild.deposit_gold", n), ("guild.withdraw", n), ("guild.ask", n), ("guild.deposit_item", item, n), ("guild.take", item, n),
                      ("market.sell_item", item, n, rng.choice((5, 700))), ("market.cancel", rng.choice(list(self.g.market.open) or ["s0"])),
                      ("market.buy", (lid := rng.choice(list(self.g.market.open) or ["s0"])), self.g.market.open.get(lid, {"price": 5})["price"])]
            key, order = ("%d:r%d" % (self.w.now // 24, i), (who, *rng.choice(orders)))
            if last and rng.random() < .1:
                key, order = last
            tried.add(order[1])
            try:
                self.g.do(key, *order)
                done[order[1]] += 1
            except Refused:
                pass
            last = key, order
            if i % 40 == 0:
                self.w.advance(rng.choice((1, 6, 30)))
                self.w.apply(self.b.deliver)
                self.w.apply(self.b.keep, who)
                self.w.seal()
                self.w.forget()
            if i % 500 == 0:
                self.assertEqual(self.w.audit(), [])
                papers.append(self.w.archive(10))
        last = ""
        for paper in papers:                       # les archives se suivent, et le journal reprend à la dernière
            self.assertTrue(self.w.verify(paper, last))
            last = paper["seals"][-1][1]
        self.assertEqual(self.w.seals[0], (0, last))
        self.assertGreater(sum(len(p["rows"]) for p in papers), 100)
        for owner in [*people, *("g:" + gid for gid in self.g.guilds.guilds)]:
            self.assertEqual(self.g.market.listed.get(owner, 0), sum(row["owner"] == owner for row in self.g.market.open.values()))
            self.assertEqual(set(self.b.routes.get(owner, ())), {sid for sid, row in self.b.pending.items() if row["to" if row["motive"] == "sale" else "from"] == owner})
        self.assertTrue(any(r[1] == "gold" and r[5] == "market_hold" for p in papers for r in p["rows"]), "aucune vente tenue")
        self.assertEqual(tried, set(done), "chaque sorte de demande doit aussi réussir, sinon l’essai ne prouve rien")
        self.assertEqual(sum(self.w.gold.values()) + self.w.burned, gold)
        self.assertEqual(sum(self.w.items.values()), items)
        self.assertTrue(all(sum(row["from"] == who and row["motive"] != "sale" for row in self.b.pending.values()) <= BANK["transfer"]["pending_max"] for who in people))


class TitanCityTest(City):
    def test_one_board_and_a_courier_that_says_its_price(self):
        self.give(A, (ORE, 10))
        lid = self.do(A, "market.sell_item", ORE, 10, 50)
        self.go(B, "cindre")
        self.no(B, "market.buy", lid, 50, text="4 pièces")
        self.no(B, "market.buy", lid, 50, 3, text="4 pièces")
        gold = self.w.gold[B]
        self.do(B, "market.buy", lid, 50, 4)
        self.assertEqual(gold - self.w.gold[B], 54)

    def test_no_courier_on_the_spot_or_when_titans_meet(self):
        self.give(A, (ORE, 20))
        first, second = (self.do(A, "market.sell_item", ORE, 10, 50) for _ in range(2))
        gold = self.w.gold[C]
        self.do(C, "market.buy", first, 50, 99)
        self.assertEqual(gold - self.w.gold[C], 50, "sur place, rien n’est pris même si l’on accepte plus")
        self.go(B, "ostrelle")
        self.w.apply(self.g.cities.meet, "city_ostrelle", "city_orea", self.w.now + 1)
        self.assertEqual(self.g.cities.courier(B, self.g.market.open[second]), 0)
        self.w.advance(1)
        self.assertEqual(self.g.cities.courier(B, self.g.market.open[second]), 4)
        for bad in (("city_orea", "city_orea", self.w.now + 1), ("city_orea", "ailleurs", self.w.now + 1), ("city_orea", "city_cindre", self.w.now - 1), ("city_orea", "city_cindre", True)):
            self.refused(self.g.cities.meet, *bad)

    def test_changing_city_opens_no_new_purse(self):
        self.give(A, (ORE, 5000))
        self.do(A, "market.buyback", ORE, self.g.market.purse_left(A) * 4 // 3)
        for zone in ("ostrelle", "cindre", "vesperine"):
            self.go(A, zone)
            self.no(A, "market.buyback", ORE, 8, text="aujourd’hui")

    def test_a_home_in_each_city_costs_more_and_is_never_lost(self):
        paid, eids = [], []
        for city in RULES.estate["cities"]:
            self.go(A, city["zone_ids"][0])
            plot = next(p for p in RULES.plots.values() if p["zone_id"] in city["zone_ids"] and p["type"] == "house" and p["offer"] != "nook")
            gold = self.w.gold[A]
            eids.append(self.do(A, "estate.buy", plot["id"]))
            paid.append((gold - self.w.gold[A]) / RULES.offers[plot["offer"]]["price_gold"])
            self.no(A, "estate.buy", plot["id"], text="déjà une maison dans cette ville")
        self.assertEqual(paid, RULES.estate["extra_house_mult"])
        self.w.advance(24 * 400)
        self.assertTrue(all(self.g.estates.owned[e].owner == A for e in eids))

    def test_a_plot_is_bought_on_board(self):
        self.no(A, "estate.buy", "plot_cindre_house_01", text="dans cette ville")
        self.go(A, "silent_city")
        self.no(A, "estate.buy", "plot_orea_quay_house_01", text="dans cette ville")

    def test_every_city_offers_the_same_services(self):
        for city in RULES.estate["cities"]:
            kinds = {p["type"] for p in RULES.plots.values() if p["zone_id"] in city["zone_ids"]}
            self.assertLessEqual({"house", "guild_house", "guild_hq", "pen"}, kinds, city["id"])
            self.assertEqual(len(city["specialties"]), 3)
            for zone in city["zone_ids"]:
                self.assertFalse(RULES.zones[zone]["pvp_consent"], "une ville est toujours sûre")


class RulesOfTheYearTest(City):
    """Réglages de l'or : bourses, usure, missions, barque et donjon à quatre versions."""

    def test_strangers_get_a_small_purse(self):
        full = self.g.hunt.purse(A)
        self.w.advance(24 * RULES.economy["neighbour"]["days"] + 1)
        self.assertEqual(self.g.hunt.purse(A), int(full * RULES.economy["neighbour"]["stranger_mult"]))
        self.w.apply(self.g.missions.finish, A, "m_left_shoes", 1)
        self.assertEqual(self.g.hunt.purse(A), full)

    def test_worn_gear_earns_no_gold_and_repairs_in_part(self):
        self.w.apply(self.g.hunt.wear, D, 99)
        self.assertEqual(self.g.hunt.worn[D], RULES.economy["repair"]["worn_max_hours"])
        self.assertEqual(self.w.apply(self.g.hunt.slain, D, "blade", "tide_warden", "x")[0], 0)
        self.no(D, "gear.repair", text="une pièce")
        self.w.grant(D, 40)
        self.do(D, "gear.repair")
        self.assertEqual(self.w.gold[D], 0)
        self.assertLess(0, self.g.hunt.worn[D])
        self.assertLess(self.g.hunt.worn[D], RULES.economy["repair"]["worn_max_hours"])

    def test_picking_all_day_tires(self):
        rule = RULES.economy["gather"]
        self.assertEqual(self.w.apply(self.g.hunt.gather, A, ORE, rule["full_per_day"]), rule["full_per_day"])
        self.assertLessEqual(self.w.apply(self.g.hunt.gather, A, ORE, 100), 11)
        self.w.advance(24)
        self.assertEqual(self.w.apply(self.g.hunt.gather, A, ORE, 100), 100)

    def test_a_shop_of_a_thousand_sales_pays_more(self):
        rule = RULES.economy["market_fatigue"]
        self.g.market.concluded[A] = (int(self.w.now // 168), rule["sales_per_week"] - 1)
        self.give(A, (ORE, 20))
        for gained in (97, 80):
            lid = self.do(A, "market.sell_item", ORE, 10, 100)
            before = self.w.gold[A]
            self.do(B, "market.buy", lid, 100)
            self.assertEqual(self.w.gold[A] - before, gained)
        self.w.advance(168)
        self.assertEqual(self.g.market.fee_bps(A), RULES.economy["market_fee_bps"])

    def test_missions_pay_three_times_a_week(self):
        r = RULES.raw["missions"]["rules"]
        solo = [m for m in RULES.raw["missions"]["records"] if m.get("party", 1) == 1]
        team = next(m for m in RULES.raw["missions"]["records"] if m.get("party", 1) == 4)
        self.refused(self.g.missions.finish, A, team["id"], 3)
        finish = lambda m, n=1: self.w.apply(self.g.missions.finish, A, m["id"], n)
        self.assertEqual([finish(solo[0], 4), finish(solo[0]), finish(solo[1]), finish(team, 4), finish(solo[2])], [r["gold"]["1"], 0, r["gold"]["1"], r["gold"]["4"], 0])
        self.w.advance(168)
        self.assertEqual(finish(solo[0]), r["gold"]["1"])

    def test_the_boat_is_built_in_order(self):
        rule = RULES.economy["feast"]
        self.no(A, "feast.fit", "boat_hull", text="pas encore")
        self.w.advance(rule["opens_day"] * 24)
        self.no(A, "feast.light", 1, text="coque")
        self.no(A, "feast.fit", "boat_sail", text="autre moment")
        gold = self.w.gold[A]
        for part in rule["parts"]:
            self.do(A, "feast.fit", part["id"])
        self.assertEqual(gold - self.w.gold[A], sum(p["price_gold"] for p in rule["parts"]))
        self.no(A, "feast.fit", "boat_name", text="prête")
        self.do(A, "feast.light", rule["lanterns_per_week"])
        self.no(A, "feast.light", 1, text="semaine")
        for bad in (0, -1, True):
            self.no(A, "feast.light", bad)
        self.w.advance(168)
        self.do(A, "feast.light", 1)
        self.assertNotIn("gold", repr(self.g.feast.harbour()))

    def test_the_vote_opens_one_door_only(self):
        self.x.sheet = lambda who: None
        self.go(A, "low_sluices")
        self.no(A, "dungeon.enter", "dg_low_sluices", False, text="pas encore décidé")
        self.refused(self.x.decide, "storm_of_oaths", "ailleurs")
        self.w.apply(self.x.decide, "storm_of_oaths", "district_flooded")
        self.refused(self.x.decide, "storm_of_oaths", "district_saved")
        rid = self.do(A, "dungeon.enter", "dg_low_sluices", False)
        self.assertEqual(self.x.runs[rid].rooms[-1]["spawn"][0]["creature_id"], "drowned_choir")

    def test_story_rooms_and_fights_tell_the_same_place(self):
        import json
        from tools.estate.world import DATA
        stories = {d["id"]: d for d in json.loads((DATA / "dungeon_stories.json").read_text("utf-8"))["records"]}
        self.assertEqual(set(stories), set(REF.dungeons))
        for did, story in stories.items():
            for outcome, version in REF.versions(did).items():
                rooms = [r["id"] for r in story["rooms"] if outcome is None or r["when"].get("outcome") == [outcome]]
                order = [rooms.index(e["room"]) for e in version["encounters"]]
                self.assertEqual(order, sorted(order), did)
                self.assertEqual(order[-1], len(rooms) - 1, did + " : le boss attend au fond")
                bosses = [b["id"] for b in story["bosses"] if outcome is None or b["when"].get("outcome") == [outcome]]
                self.assertEqual(bosses, [version["encounters"][-1]["spawn"][0]["creature_id"]], did)


if __name__ == "__main__":
    import unittest
    unittest.main()
