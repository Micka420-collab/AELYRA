"""Suites tirées au sort, rejouables par leur graine : après chaque geste l'audit est vide, et à la fin l'argent et les pièces tombent juste.

La boutique est comparée aux comptes du faux prestataire, au grand livre du jeu et à des limites recalculées ici, pas à ses propres chiffres."""
from collections import Counter
from random import Random
import re
from unittest import TestCase
from unittest.mock import patch

from tools.estate.world import Refused as GameRefused
from tools.shop.catalog import Catalog, Refused
from tools.shop.ledger import DAY
from tools.shop.payment import RANK, sign
from tools.shop.store import CLOSED, HELD, LIVE, WAITING, iso
from tests.shop.fake import Desk, GAME_RULES, ME, OPEN, OTHER, Stall, opened

KID, PEOPLE = "a:enfant", (ME, OTHER, "a:enfant")
ITEMS = tuple(OPEN.products) + tuple(OPEN.bundles) * 3
NEXT = {
    "Init": ("Approved", "Succeeded", "Succeeded", "Succeeded", "Failed"), "Approved": ("Succeeded", "Succeeded", "Failed"), "Failed": ("Succeeded",),
    "Succeeded": ("PartialRefund", "Refunded", "Chargedback", "RefundedSuspectedFraud"), "PartialRefund": ("PartialRefund", "Refunded"),
}


def ordinary(paid):
    """Part d'un achat payée au Comptoir, relue dans la phrase que l'acheteur a sous les yeux."""
    found = re.search("([\\d\u202f]+) or du Comptoir$", paid)
    return int(found[1].replace("\u202f", "")) if found else 0


class Limits:
    """Plafond d'un compte, écrit une seconde fois et plus simplement, pour ne pas croire la boutique sur parole."""

    def __init__(self):
        self.cap, self.later, self.adult, self.parent, self.parent_cap = None, None, None, False, None

    def now(self, t):
        return self.later[0] if self.later and t >= self.later[1] else self.cap or 0

    def choose(self, cents, t):
        current = self.now(t)
        first = self.cap is None
        self.cap, self.later = (cents, None) if first or cents <= current else (current, (cents, t + 72 * 3600))

    def limit(self, t):
        return self.now(t) if self.adult else min(self.now(t), 3000, 3000 if self.parent_cap is None else self.parent_cap) if self.parent else 0


class Life:
    desk, late = Desk, .01                                           # part des paiements déjà réglés qui bougent encore : remboursés ailleurs, contestés

    def __init__(self, seed):
        self.r, self.d = Random(seed), self.desk(seed=seed)
        self.s, self.p, self.mail = self.d.store, self.d.provider, []
        self.limits, self.counts = {who: Limits() for who in PEOPLE}, {}
        for who, facts in ((ME, {"adult": True}), (OTHER, {"adult": True}), (KID, {"parent": True, "parent_cap": 1500})):
            self.learn(who, **facts)
            self.cap(who, self.r.choice((2000, 10000)) if who != KID else 2000)

    def learn(self, who, adult=None, parent=False, parent_cap=None):
        self.s.facts(who, adult, parent, parent_cap)
        x = self.limits[who]
        x.adult, x.parent, x.parent_cap = adult, parent, parent_cap

    def cap(self, who, cents):
        self.d.do("shop.cap", cents, who=who)
        self.limits[who].choose(cents, self.s.now)

    # -- gestes ------------------------------------------------------------------------
    def some(self, *phases):
        found = [o for o in self.s.orders.values() if o.phase in phases]
        return self.r.choice(found) if found else None

    def buy(self):
        who = self.r.choice(PEOPLE)
        q = self.d.do("shop.quote", self.r.choice(ITEMS), who=who)
        if self.r.random() < .1:
            self.d.wait(self.r.choice((60, 600)))
        order = self.d.do("shop.order", q["quote"], q["label"], q["terms"], q["waiver"], who=who)["order"]
        self.p.start(self.s.bill(order))
        made = [o for o in self.s.orders.values() if o.account == who and o.month == iso(self.s.now)[:7]]
        spent = sum(o.cents if o.phase == WAITING else self.p.kept(o.id) if o.phase in (LIVE, HELD) else 0 for o in made)
        assert spent <= self.limits[who].limit(self.s.now), "plafond dépassé"

    def pay(self):
        young = {o.id for o in self.s.orders.values() if o.phase == WAITING}
        rows = [row for row in self.p.rows.values() if row["state"] in NEXT and (row["order"] in young or self.r.random() < self.late)]
        if not rows:
            return False
        row = self.r.choice(rows)
        state, changes = self.r.choice(NEXT[row["state"]]), {}
        if state == "PartialRefund":
            if row["cents"] - row["refunded_cents"] < 2:
                return False
            changes = {"refunded_cents": self.r.randrange(row["refunded_cents"] + 1, row["cents"])}
        elif state == "Succeeded" and self.r.random() < .06:
            changes = {"cents": self.r.randrange(1, row["cents"])}      # paiement incomplet
        event = self.p.move(row["order"], state, **changes)
        self.mail += [event] * self.r.choice((0, 1, 1, 1, 1, 2))      # perdu, livré ou livré deux fois

    def deliver(self):
        if not self.mail:
            return False
        event = self.mail.pop(self.r.randrange(len(self.mail)))
        self.s.notify(*self.p.seal(event, self.s.now + self.r.randint(-300, 300)))

    def forge(self):
        """Message inventé, abîmé ou périmé : toujours refusé, sans rien changer."""
        o, before = self.some(WAITING, LIVE, HELD, CLOSED), self.s.head()
        if not o:
            return False
        event = {"event": "evt_faux_%d" % self.r.randrange(10 ** 6), "order": o.id, "state": "Succeeded", "cents": o.cents, "refunded_cents": 0, "currency": "EUR"}
        stamp, mark, body = self.p.seal(event, self.s.now - 301 if self.r.random() < .3 else self.s.now)
        if stamp == str(self.s.now):
            stamp, mark, body = self.r.choice(((stamp, sign(bytes(range(40, 80)), stamp, body), body), (stamp, mark, body.replace(b"Succeeded", b"Refunded")), (str(self.s.now + 1), mark, body)))
        try:
            self.s.notify(stamp, mark, body)
        except Refused:
            assert self.s.head() == before
            return
        raise AssertionError("message forgé accepté")

    def leave(self):
        o = self.some(WAITING, LIVE, HELD)
        if not o:
            return False
        self.d.do(self.r.choice(("shop.withdraw", "shop.confirm", "shop.confirm")), o.id, who=o.account)

    def refund(self):
        for row in self.s.refunds():
            if not row["review"] and self.r.random() < .7 and self.p.rows[row["order"]]["state"] in ("Succeeded", "PartialRefund"):
                self.mail += [self.p.move(row["order"], "Refunded")] * self.r.choice((0, 1, 2))

    def dress(self):
        who = self.r.choice(PEOPLE)
        self.s.wardrobe.enter(who, "c:" + who[2:], self.r.choice(("blade", "axe", "staff", "necromancer", "bow")), self.r.random() < .3)
        self.d.do(self.r.choice(("shop.wear", "shop.wear", "shop.remove")), self.r.choice(self.s.looks(who) or ITEMS), who=who)

    def stray(self, order):
        """Paiement pour une commande que la boutique a oubliée : une personne rend l'argent chez le prestataire, puis classe la ligne."""
        if self.p.kept(order):
            self.p.move(order, "Refunded")
        self.d.decide("accept", order)

    def staff(self):
        waits = self.s.to_review()
        for order in waits["strays"]:
            self.stray(order)
        for order in waits["orders"]:
            if self.r.random() < .5:
                self.d.decide("cancel" if self.r.random() < .4 and order in self.s.orders and self.s.orders[order].phase != CLOSED else "accept", order)
        for who in waits["frozen"]:
            if self.r.random() < .5:
                self.d.decide("thaw", who)

    def report(self):
        self.s.reconcile(self.p.report(), 0, self.s.now + 1)

    def time(self):
        self.d.wait(self.r.choices((60, 300, 1800, 6 * 3600, DAY, 4 * DAY), (12, 6, 3, 2, 3, 1))[0])
        if self.r.random() < .1:
            self.s.forget()

    def people(self):
        who = self.r.choice(PEOPLE)
        if self.r.random() < .6:
            self.cap(who, self.r.choice((0, 1000, 2000, 5000, 10000)))
        elif who == KID:
            self.learn(KID, self.r.choice((None, False, False, True)), self.r.random() < .8, self.r.choice((None, 0, 800, 1500, 50000)))

    def range(self):
        """La gamme change : une pièce est retirée, ou toutes reviennent."""
        gone = self.r.sample(range(60), 2) if self.r.random() < .5 else ()
        self.s.renew(Catalog(opened(lambda raw: [raw["products"][i].update(retired=True) for i in gone])))

    STEPS = (("buy", 28), ("pay", 22), ("deliver", 22), ("leave", 8), ("refund", 5), ("dress", 8), ("staff", 3), ("report", 1), ("time", 12), ("people", 4), ("forge", 5), ("range", .3))

    def step(self):
        name = self.r.choices([n for n, _ in self.STEPS], [w for _, w in self.STEPS])[0]
        try:
            if getattr(self, name)() is False:                       # rien à faire pour ce geste
                return
        except Refused:
            name = "refus"
        self.counts[name] = self.counts.get(name, 0) + 1

    # -- preuves -------------------------------------------------------------------------------
    def check(self):
        bad = self.s.audit()
        for who in PEOPLE:
            looks = self.s.looks(who)
            shown = set(self.s.wardrobe.shown("c:" + who[2:]).values())
            bad += [] if len(set(looks)) == len(looks) and shown <= set(looks) else [who + " : pièce en double, ou montrée sans être possédée"]
        for o in self.s.orders.values():
            if o.phase == LIVE and RANK[self.p.rows[o.id]["state"]] < RANK["Succeeded"]:
                bad.append(o.id + " : pièce donnée, le prestataire n'a rien reçu")
        return bad

    def settle(self):
        """Tout finit par arriver : messages, relevé, décisions et remboursements. L'argent gardé est alors celui des pièces gardées."""
        self.d.wait(days=1)
        self.r.shuffle(self.mail)
        while self.mail:
            self.deliver()
        self.report()
        for _ in range(3):
            waits = self.s.to_review()
            for order in waits["strays"]:
                self.stray(order)
            for order in waits["orders"]:
                self.d.decide("accept" if self.s.orders[order].phase != HELD or self.s.orders[order].received else "cancel", order)
            for row in self.s.refunds():
                self.s.notify(*self.p.seal(self.p.move(row["order"], "Refunded"), self.s.now))
        live = {o.id for o in self.s.orders.values() if o.phase == LIVE}
        kept = {order for order in self.p.rows if self.p.kept(order)}
        return [] if live == kept and all(self.p.kept(i) == self.s.orders[i].received - self.s.orders[i].refunded for i in live) and not self.s.refunds() else ["argent sans pièce : %s ; pièce sans argent : %s" % (kept - live, live - kept)]


class Trade(Life):
    """La même vie, reliée à une vraie partie : les joueurs se revendent leurs pièces, et le jeu tombe parfois en panne au moment de payer."""
    desk, late = Stall, .03

    def __init__(self, seed):
        super().__init__(seed)
        self.d.join(KID, "c:enfant", adult=None)
        self.learn(KID, None, True, 1500)
        for who in (ME, OTHER):
            self.cap(who, 10000)
        self.start = {who: self.d.gold(who) for who in PEOPLE}       # or ordinaire au Comptoir
        self.rows = {who: {} for who in PEOPLE}                      # ce que chaque joueur a lu de ses ventes, la dernière fois
        self.homes, self.decor, self.odd = {}, dict.fromkeys(PEOPLE, 0), []     # une maison chacun, ce qu'y ont coûté ses finitions, et ce qui n'aurait pas dû arriver
        for who in PEOPLE:
            self.d.w.grant("c:" + who[2:], gold=GAME_RULES.offers["ember"]["price_gold"])
            self.homes[who] = self.d.play("estate.buy", "plot_orea_quay_house_01", character="c:" + who[2:])
        self.ends, self.void = {}, set()                             # comment chaque vente a fini ; celles dont une panne du jeu a effacé l'or pour de bon

    def buy(self):
        """Presque tous les achats aboutissent aussitôt : c'est la suite qu'on éprouve ici."""
        super().buy()
        order = next(reversed(self.p.rows))
        if self.r.random() < .85:
            self.s.notify(*self.p.seal(self.p.move(order, "Succeeded"), self.s.now))

    def dress(self):
        """Un combat finit par finir : sinon plus personne ne vendrait rien."""
        try:
            return super().dress()
        finally:
            for who in PEOPLE:
                self.s.wardrobe.enter(who, "c:" + who[2:], self.r.choice(("blade", "axe")), self.r.random() < .1)

    def time(self):
        self.d.wait(self.r.choices((60, 1800, DAY, 5 * DAY, 13 * DAY), (6, 4, 4, 4, 2))[0])
        if self.r.random() < .1:
            self.s.forget(self.r.choice((30, 60)))

    def weak(self):
        """Une fois sur cinq, le jeu ne répond pas : avant d'avoir fait le geste, ou juste après."""
        real, before = self.d.till._once, self.r.random() < .5

        def once(*args):
            if before:
                raise ConnectionError
            real(*args)
            raise ConnectionError
        return patch.object(self.d.till, "_once", once if self.r.random() < .2 else real)

    def list(self):
        who = self.r.choice(PEOPLE)
        rows = [p for p in self.d.do("resale.mine", who=who)["pieces"] if not p["bar"]]
        if not rows:
            return False
        piece = self.r.choice(rows)
        self.d.sell(piece["id"], self.r.randint(piece["low"], min(piece["high"], piece["low"] * 8)), who)

    def trade(self):
        who = self.r.choice(PEOPLE)
        rows = [p for p in self.d.do("resale.browse", who=who).get("offers", ()) if not p["owned"]]
        if not rows:
            return False
        both = [p for p in rows if " et " in p["pays"]]              # un prix à payer dans les deux ors est rare : il passe plus souvent devant
        offer = self.r.choice(both if both and self.r.random() < .7 else rows)
        with self.weak():
            row = self.d.take(offer["id"], offer["gold"], who)
        if " et " in (row["paid"] or ""):
            self.counts["mixed"] = self.counts.get("mixed", 0) + 1

    def drop(self):
        rows = [x for x in self.s.resale.sales.values() if x.phase == "open"]
        if not rows:
            return False
        x = self.r.choice(rows)
        self.d.do("resale.cancel", x.id, who=x.seller)

    def rescue(self):
        with self.weak():
            self.d.do("resale.recover", who=self.r.choice(PEOPLE))

    def paint(self):
        """Une finition, chez soi. Personne ne porte d'or sur soi : seul l'or de style peut la payer."""
        who = self.r.choice(PEOPLE)
        part = self.r.choice(("walls", "floors"))
        row, rooms = self.r.choice(GAME_RULES.estate["styles"][part]), self.d.game.estates.owned[self.homes[who]].rooms
        new, rich = rooms["main"][part] != row["id"], self.d.style(who) >= row["price_gold"]
        try:
            self.d.play("estate.style", self.homes[who], "main", part, row["id"], character="c:" + who[2:])
        except GameRefused:
            return False if new and not rich else self.odd.append(who + " : finition refusée à tort")
        if new and not rich:
            self.odd.append(who + " : finition donnée sans or")
        self.decor[who] += new * row["price_gold"]

    wage = 300

    def earn(self):
        who = self.r.choice(PEOPLE)
        self.d.w.grant("b:c:" + who[2:], gold=self.wage)
        self.start[who] += self.wage

    STEPS = (("buy", 14), ("pay", 12), ("deliver", 12), ("leave", 3), ("refund", 2), ("dress", 4), ("staff", 4), ("report", .5), ("time", 16), ("people", 1), ("forge", 1), ("range", .6),
             ("list", 16), ("trade", 14), ("drop", 1), ("rescue", .8), ("earn", 5), ("paint", 3))

    def check(self):
        bad, x, now = super().check() + self.d.w.audit() + self.odd, self.s.resale, self.s.now
        self.ends.update((s.id, s.why or s.phase) for s in x.sales.values())
        for who in PEOPLE:
            for row in self.d.do("resale.mine", who=who)["sales"]:
                self.rows[who][row["sale"], row["role"]] = row
            for key in {k for k in self.rows[who] if k[1] == "buyer"} - {(s, "buyer") for s in x.of.get(who, ()) if x.sales[s].buyer == who}:
                if self.rows[who][key]["state"] == "taken":          # achat refusé par le jeu : la ligne disparaît, rien n'a été payé
                    del self.rows[who][key]
        paid = {row["sale"]: row["at"] for who in PEOPLE for (_, role), row in self.rows[who].items() if role == "buyer" and row["state"] != "undone"}
        for who in PEOPLE:
            sold = [row for (sale, role), row in self.rows[who].items() if role == "seller" and row["state"] == "sold" and sale not in self.void]
            bought = [(row["gold"], ordinary(row["paid"])) for (sale, role), row in self.rows[who].items() if role == "buyer" and row["state"] in ("kept", "sold") and sale not in self.void]
            style, bank = self.d.style(who), sum(part for _, part in bought)
            if not x.outbox and self.d.gold(who) - style != self.start[who] - bank:
                bad.append(who + " : son or ordinaire n'est pas celui du début, moins ce que ses achats en ont pris")
            if not x.outbox and style != sum(row["net"] for row in sold) - sum(gold - part for gold, part in bought) - self.decor[who]:
                bad.append(who + " : son or de style n'est pas celui de ses ventes, moins ses achats et ses finitions")
            fresh = [row["net"] for (sale, role), row in self.rows[who].items() if role == "seller" and row["state"] in ("open", "taken", "kept", "sold") and (sale not in paid or paid[sale] > iso(now - 30 * DAY))]
            if len(fresh) > 4 or sum(fresh) > 2000 and len(fresh) > 1:
                bad.append(who + " : a vendu plus que la limite du mois")
        # Chaque exemplaire est chez une personne ou en vente, et nulle part ailleurs. Celui d'une commande remboursée ne reste qu'à un acheteur de bonne foi.
        made = Counter(piece for o in self.s.orders.values() if o.phase == LIVE for piece in o.pieces)
        made.update(piece for order, piece in (copy.split(":") for copy in x.deeds) if self.s.orders[order].phase == CLOSED)
        seen = Counter(piece for who in PEOPLE for piece in self.s.looks(who))
        seen.update(s.piece for s in x.sales.values() if s.phase in ("open", "taken"))
        return bad + ([] if made == seen else ["exemplaires donnés, puis retrouvés : %s, %s" % (made - seen, seen - made)])

    def settle(self):
        bad = super().settle()
        for who in self.s.to_review()["frozen"]:
            self.d.decide("thaw", who)
        self.d.wait(days=8)
        x = self.s.resale
        for end in self.ends.values():
            self.counts[end] = self.counts.get(end, 0) + 1
        return bad + ([] if not (x.outbox or x.stuck or x.kept or self.d.till.escrow()) else ["il reste de l'or ou des gestes en attente"])


class Crash(Trade):
    """La même vie encore, où le serveur du jeu tombe et repart seul d'une copie vieille de quelques heures ou de quelques jours."""

    wage = 800

    def __init__(self, seed):
        super().__init__(seed)
        self.copies = []
        self.save()

    def save(self):
        self.copies = [*self.copies[-3:], (self.s.now, self.d.copy_game(), dict(self.start), dict(self.decor))]

    def spend(self):
        """Il dépense ailleurs presque tout ce qu'il a au Comptoir : une copie faite maintenant ne pourra pas payer un achat plus ancien."""
        who = self.r.choice(PEOPLE)
        amount = self.d.w.gold["b:c:" + who[2:]] * 9 // 10
        self.d.w.apply(self.d.w.pay, "b:c:" + who[2:], None, amount, "essai")
        self.start[who] -= amount

    def crash(self):
        """L'or gagné ou dépensé depuis la copie est perdu, comme tout le reste du jeu. Les ventes, elles, se refont."""
        rows = [copy for copy in self.copies if copy[0] > self.s.now - 25 * DAY]
        if not rows:
            return False
        _, game, start, decor = rows[0] if self.r.random() < .5 else self.r.choice(rows)      # souvent la plus vieille : elle a oublié des ventes entières
        self.d.restart_game(game, replay=False)
        self.start, self.decor = dict(start), dict(decor)
        self.copies = self.copies[:self.copies.index(next(copy for copy in self.copies if copy[1] is game)) + 1]
        for _ in range(3):                                           # le jeu peut encore tomber pendant qu'on lui redemande
            with self.weak():
                self.s.resale.replay()
        self.s.resale.replay()
        for ref in self.s.to_review()["stuck"]:
            self.d.decide("write_off", ref)
            self.void.add(ref.partition(".")[0])
        self.odd += self.s.resale.audit() + ["%s attend encore" % ref for ref in self.s.resale.outbox]

    STEPS = (("buy", 14), ("refund", 1), ("time", 22), ("list", 24), ("trade", 34), ("rescue", 2), ("earn", 10), ("spend", 5), ("paint", 3), ("save", 6), ("crash", 6))

    def settle(self):
        bad = super().settle()
        self.counts["void"] = len(self.void)
        return bad


class RandomTest(TestCase):
    def lives(self, kind, seeds, steps):
        total = {}
        for seed in range(1, seeds + 1):
            life = kind(seed)
            for n in range(steps):
                life.step()
                self.assertEqual(life.check(), [], "graine %d, geste %d" % (seed, n))
            self.assertEqual(life.settle() + life.check(), [], "graine %d, fin" % seed)
            for name, count in life.counts.items():
                total[name] = total.get(name, 0) + count
        # Une suite où presque tout serait refusé ne prouverait rien.
        for name, _ in kind.STEPS:
            self.assertGreater(total.get(name, 0), 5, name)
        return total

    def test_long_lives(self):
        total = self.lives(Life, 12, 500)
        self.assertGreater(total["buy"], 300)
        self.assertGreater(total["deliver"], 200)

    def test_long_lives_with_resale(self):
        total = self.lives(Trade, 10, 500)
        self.assertGreater(total["trade"], 80)
        self.assertGreater(total["mixed"], 3, "des achats payés dans les deux ors à la fois")
        for end in ("sold", "cancelled", "stolen", "order", "frozen"):
            self.assertGreater(total.get(end, 0), 3, end)

    def test_long_lives_with_a_game_that_falls(self):
        total = self.lives(Crash, 6, 500)
        for end, least in (("sold", 20), ("stolen", 5), ("lost", 0)):        # refaites ; annulées ; sans or pour les refaire
            self.assertGreater(total.get(end, 0), least, end)
