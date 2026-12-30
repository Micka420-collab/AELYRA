"""Suites tirées au sort, rejouables par leur graine : après chaque geste l'audit est vide, et à la fin l'argent et les pièces tombent juste.

La boutique est comparée aux comptes du faux prestataire et à un plafond recalculé ici, pas à ses propres chiffres."""
from random import Random
from unittest import TestCase

from tools.shop.catalog import Catalog, Refused
from tools.shop.ledger import DAY
from tools.shop.payment import RANK, sign
from tools.shop.store import CLOSED, HELD, LIVE, WAITING, iso
from tests.shop.fake import Desk, ME, OPEN, OTHER, opened

KID, PEOPLE = "a:enfant", (ME, OTHER, "a:enfant")
ITEMS = tuple(OPEN.products) + tuple(OPEN.bundles) * 3
NEXT = {
    "Init": ("Approved", "Succeeded", "Succeeded", "Succeeded", "Failed"), "Approved": ("Succeeded", "Succeeded", "Failed"), "Failed": ("Succeeded",),
    "Succeeded": ("PartialRefund", "Refunded", "Chargedback", "RefundedSuspectedFraud"), "PartialRefund": ("PartialRefund", "Refunded"),
}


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
    def __init__(self, seed):
        self.r, self.d = Random(seed), Desk(seed=seed)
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
        rows = [row for row in self.p.rows.values() if row["state"] in NEXT and (row["order"] in young or self.r.random() < .01)]
        if not rows:                                                 # payer trop tard ou rembourser d'ailleurs reste rare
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

    def staff(self):
        waits = self.s.to_review()
        for order in (*waits["orders"], *waits["strays"]):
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
            for order in (*waits["orders"], *waits["strays"]):
                self.d.decide("accept" if order in self.s.strays or self.s.orders[order].phase != HELD or self.s.orders[order].received else "cancel", order)
            for row in self.s.refunds():
                self.s.notify(*self.p.seal(self.p.move(row["order"], "Refunded"), self.s.now))
        live = {o.id for o in self.s.orders.values() if o.phase == LIVE}
        kept = {order for order in self.p.rows if self.p.kept(order)}
        return [] if live == kept and all(self.p.kept(i) == self.s.orders[i].received - self.s.orders[i].refunded for i in live) and not self.s.refunds() else ["argent sans pièce : %s ; pièce sans argent : %s" % (kept - live, live - kept)]


class RandomTest(TestCase):
    def test_long_lives(self):
        total = {}
        for seed in range(1, 13):
            life = Life(seed)
            for n in range(500):
                life.step()
                self.assertEqual(life.check(), [], "graine %d, geste %d" % (seed, n))
            self.assertEqual(life.settle() + life.check(), [], "graine %d, fin" % seed)
            for name, count in life.counts.items():
                total[name] = total.get(name, 0) + count
        # Une suite où presque tout serait refusé ne prouverait rien.
        for name, _ in Life.STEPS:
            self.assertGreater(total.get(name, 0), 5, name)
        self.assertGreater(total["buy"], 300)
        self.assertGreater(total["deliver"], 200)
