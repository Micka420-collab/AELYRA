"""Des vies au hasard : serments, pannes, fuites, bons, contestations, rendus. À chaque pas, un second compte tenu à la main dit la même chose."""
from random import Random
import unittest

from tests.diamonds.base import A, B, BREACH, C, D, E, F, HOUSE, SHOP, Diamonds
from tools.estate.world import Refused

PEOPLE = (A, B, C, D, E, F)
DOORS = (HOUSE, BREACH, "dg_underways")
STEPS = 800


class Book:
    """Le second compte : quelques additions, écrites sans regarder comment la bourse s'y prend."""
    def __init__(self):
        self.earned, self.bought = dict.fromkeys(PEOPLE, 0), dict.fromkeys(PEOPLE, 0)
        self.objects = {}                          # (personne, objet) -> prix, part achetée

    def left(self, who):
        mine = [v for (p, _), v in self.objects.items() if p == who]
        return self.earned[who] - sum(price - bought for price, bought in mine), self.bought[who] - sum(bought for _, bought in mine)


class RandomTest(Diamonds):
    def life(self, seed):
        self.r, self.b, self.runs, self.vouchers, self.said, self.seen = Random(seed), Book(), [], {}, [], set()
        acts = [(8, self.a_word), (22, self.a_fight), (3, self.a_flight), (3, self.an_outage), (6, self.time), (5, self.a_purchase), (7, self.a_wish), (4, self.a_return), (3, self.a_replay), (1, self.a_withdrawal), (1, self.a_dispute), (1, self.a_verdict), (2, self.an_appeal), (1, self.housekeeping)]
        for _ in range(STEPS):
            act = self.r.choices([a for _, a in acts], [n for n, _ in acts])[0]
            before = self.photo()
            try:
                act()
                self.seen.add(act.__name__)
            except Refused:
                self.assertEqual(before, self.photo(), act.__name__)      # un refus ne laisse rien derrière lui
            self.assertEqual(self.d.audit(), [], act.__name__)
            for p in PEOPLE:
                earned, bought, drying = self.gems(p)
                self.assertEqual((earned + drying, bought), self.b.left(p), (act.__name__, p))
                self.assertLessEqual(self.v_.record.get(p, (0,))[0], 3 + self.w.now / 24 + 1e-6)      # une parole par jour, trois d'avance
            self.assertEqual({k: (x["price"], sum(n for lot, n in x["parts"] if self.p.lots[lot]["kind"] == "bought")) for k, x in self.s.owned.items()}, self.b.objects)
        self.assertEqual(self.w.audit(), [])

    def once(self, who, command, *args):
        """Une demande, gardée pour être rejouée plus tard."""
        self.n += 1
        key = "%d:v%d" % (self.w.now // 24, self.n)
        self.d.do(key, who, command, *args)
        self.said.append((key, who, command, args))

    def born(self):
        """Ce que la dernière fin de donjon a fait naître, lu dans ce que l'écran montre."""
        for news in self.v_.news[len(self.v_.news) - (len(self.v_.feats) - self.feats):] if len(self.v_.feats) > self.feats else ():
            for p in news["earned"]:
                self.b.earned[p] += news["count"]

    # -- ce qui peut arriver ---------------------------------------------------------------
    def a_word(self):
        who = self.r.sample(PEOPLE, self.r.choice((1, 2, 3, 3, 3)))
        if any(p in self.x.inside for p in who):
            return
        door = self.r.choice(DOORS)
        for p in who:
            self.g.truces.set_party(p, None)
        for p in who:
            self.g.truces.enter(p, self.x.ref.dungeons[door]["entrance_zone_ids"][0], confirmed=True)
            self.g.truces.set_party(p, "p" + who[0] if len(who) > 1 else None)
        word = self.r.choice(self.v_.offered(door))
        for p in who[1:]:
            self.do(p, "dungeon.ready", door, word)
        self.feats = len(self.v_.feats)
        before = self.photo()
        try:
            self.runs.append(self.do(who[0], "dungeon.enter", door, False, word))
        except Refused:
            self.assertEqual(before, self.photo())

    def live(self):
        self.runs = [rid for rid in self.runs if self.x.runs[rid].over is None]
        return self.r.choice(self.runs) if self.runs else None

    def a_fight(self):
        rid = self.live()
        if rid:
            self.feats, run = len(self.v_.feats), self.x.runs[rid]
            fight = self.w.apply(self.x.begin, rid, True)["fight"] if run.fight is None else run.fight
            clean = self.r.random() < .9
            tally = {p: (0, 0) if clean else (self.r.randint(0, 1), self.r.randint(0, 2)) for p in run.present} if self.r.random() < .97 else None
            self.w.apply(self.x.settle, rid, fight, self.r.random() < .93, self.r.choice((20, 50, 90, 200)), {}, tally, run.oath)
            self.born()

    def a_flight(self):
        rid = self.live()
        if rid:
            who = self.r.choice(sorted(self.x.runs[rid].present))
            if self.r.random() < .5:
                self.g.truces.enter(who, SHOP)
            else:
                self.do(who, "dungeon.leave")

    def an_outage(self):
        rid = self.live()
        if rid:
            run = self.x.runs[rid]
            self.w.apply(self.x.broken, rid, self.w.apply(self.x.begin, rid, True)["fight"] if run.fight is None else run.fight)

    def time(self):
        self.w.advance(self.r.choice((.2, 3, 20, 70)))

    def a_purchase(self):
        voucher = "bon-%d" % self.r.randint(1, 25)
        who, n = self.r.choice(PEOPLE), self.r.randint(1, 40)
        self.w.apply(self.p.credit, voucher, who, n)
        if voucher not in self.vouchers:
            self.vouchers[voucher] = [who, n]
            self.b.bought[who] += n

    def a_wish(self):
        who = self.r.choice(PEOPLE)
        earned, paid, _ = self.gems(who)
        near = [i for i, x in self.d.c.objects.items() if x["price"] <= earned + paid and (who, i) not in self.b.objects]
        i = self.r.choice(near if near and self.r.random() < .8 else list(self.d.c.objects))
        price = self.d.c.objects[i]["price"]
        if who not in self.x.inside:
            self.g.truces.enter(who, SHOP)
        bought = self.r.choice((max(0, price - earned), self.r.randint(max(0, price - earned), max(price - earned, min(price, paid), 0)), self.r.randint(0, price)))
        self.once(who, "gem.buy", i, price, bought, self.r.random() < .5)
        self.b.objects[who, i] = price, bought

    def a_return(self):
        if self.b.objects:
            who, i = self.r.choice(sorted(self.b.objects))
            self.once(who, "gem.return", i)
            del self.b.objects[who, i]

    def a_replay(self):
        if self.said:
            key, who, command, args = self.r.choice(self.said[-30:])
            self.d.do(key, who, command, *args)

    def a_withdrawal(self):
        if self.vouchers:
            voucher = self.r.choice(sorted(self.vouchers))
            first = self.p.vouchers[voucher]["back"] is None
            n = self.w.apply(self.p.recall, voucher)
            self.assertEqual(n, self.w.apply(self.p.recall, voucher))
            self.b.bought[self.vouchers[voucher][0]] -= n * first
            self.vouchers[voucher][1] -= n * first

    def a_dispute(self):
        if self.vouchers:
            voucher = self.r.choice(sorted(self.vouchers))
            who, n = self.vouchers[voucher]
            first = self.p.vouchers[voucher]["voided"] is None
            out = self.w.apply(self.p.void, voucher)
            self.assertEqual(out, self.w.apply(self.p.void, voucher))
            if first:
                self.b.bought[who] -= n
                self.assertEqual(out["struck"], n)
                for i in out["objects"]:
                    del self.b.objects[who, i]

    def a_verdict(self):
        if self.v_.feats:
            feat = self.r.choice(sorted(self.v_.feats))
            row = self.v_.feats[feat]
            for p, objects in self.w.apply(self.v_.annul, feat, "essai").items():
                self.b.earned[p] -= row["count"]
                for i in objects:
                    del self.b.objects[p, i]

    def an_appeal(self):
        annulled = [feat for feat, row in self.v_.feats.items() if row["struck"]]
        if annulled:
            feat = self.r.choice(sorted(annulled))
            struck = self.v_.feats[feat]["struck"]
            self.w.apply(self.v_.restore, feat, "essai")
            for p in set(struck) - set(self.v_.feats[feat]["struck"]):
                self.b.earned[p] += self.v_.feats[feat]["count"]

    def housekeeping(self):
        self.d.hourly()
        self.w.forget()

    def test_lives(self):
        """Trois vies, et tout ce qui peut arriver y est arrivé."""
        seen, gems, mine = set(), 0, {True: 0, False: 0}
        for seed in (1, 2, 3):
            with self.subTest(seed):
                if seed > 1:
                    self.setUp()
                self.life(seed)
                seen |= self.seen
                gems += len(self.v_.feats)
                for p, i in self.s.owned:
                    mine[self.s.deserved(p, i)] += 1
        self.assertGreaterEqual(len(seen), 14)
        self.assertGreater(gems, 15)                              # des diamants sont vraiment nés en route, et des objets mérités comme achetés sont restés
        self.assertGreater(min(mine.values()), 0)


if __name__ == "__main__":
    unittest.main()
