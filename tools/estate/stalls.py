"""Les halles des titans : à chaque ville son comptoir, ses trocs du jour et sa demande du matin.

Un comptoir échange des matières contre des matières, jamais contre de l'or, et
reçoit toujours plus qu'il ne donne. Les trocs du jour sont tirés avec le secret
du serveur : on voit ceux d'aujourd'hui, personne ne connaît ceux de demain.
Répondre à une demande fait monter l'estime, comptée par compte et par ville.
"""
from ..combat.dice import Dice
from .world import need, whole


class Stalls:
    def __init__(self, world, cities, secret):
        self.w, self.cities, self.r, self.secret = world, cities, world.rules.crafts["stalls"], secret
        self.component = {t["city"]: t["component"] for t in world.rules.crafts["temper"]["tiers"]}
        self.city_of = {r["id"]: city for city, c in self.r["cities"].items() for r in (*c["offers"], *c["requests"])}
        self.esteem = {}                           # (compte, ville) -> estime
        self.used = {}                             # compte -> (jour, trocs faits, ((demande, fois), ...))
        self.gifts = {}                            # (compte, ville) -> semaine du dernier présent
        self.account = lambda who: who             # posé par Game
        self._drawn = (None, {})                   # jour -> tirages déjà calculés

    def today(self, city):
        """Trocs et demandes du jour dans cette ville. Le tirage ne dépend que du secret, de la ville et du jour."""
        day = int(self.w.now // 24)
        if self._drawn[0] != day:
            self._drawn = (day, {})
        found = self._drawn[1].get(city)
        if found is None:
            dice, c = Dice(self.secret, "stall|%s|%d" % (city, day)), self.r["cities"][city]
            pick = lambda rows, n: [rows.pop(int(dice.next() * len(rows))) for _ in range(min(n, len(rows)))]
            found = self._drawn[1][city] = {r["id"]: r for r in (*pick(list(c["offers"]), self.r["offers_per_day"]), *pick(list(c["requests"]), self.r["requests_per_day"]))}
        return found

    # -- estime ---------------------------------------------------------------
    def rank(self, who, city):
        """Nombre de rangs atteints dans cette ville."""
        have = self.esteem.get((self.account(who), city), 0)
        return sum(have >= r["esteem"] for r in self.r["ranks"])

    def _best(self, who, city, key, default):
        return next((r[key] for r in reversed(self.r["ranks"][:self.rank(who, city)]) if key in r), default)

    def fee_pct(self, who, city):
        """Part de ses tarifs que demande le maître de cette ville."""
        return self._best(who, city, "fee_pct", 100)

    def left(self, who, city):
        """Trocs encore permis aujourd'hui à ce comptoir."""
        return max(0, self.r["swaps_per_day"] + self._best(who, city, "swaps", 0) - self._today(self.account(who))[0])

    def _today(self, account):
        day, done, helped = self.used.get(account, (None, 0, ()))
        return (done, dict(helped)) if day == int(self.w.now // 24) else (0, {})

    # -- échanger ---------------------------------------------------------------
    def _city(self, actor, city):
        need(city in self.r["cities"] and self.cities.touching(self.cities.here(actor), city), "Ce comptoir n’est pas ici")
        return city

    def swap(self, actor, offer_id, times):
        """Troque, ou répond à la demande du jour."""
        city = self._city(actor, self.city_of.get(offer_id))
        row = self.today(city).get(offer_id)
        need(row is not None, "Ce troc n’est pas proposé aujourd’hui")
        who = self.account(actor)
        done, helped = self._today(who)
        whole(times, 1, 99)
        if "esteem" in row:
            need(helped.get(offer_id, 0) + times <= self.r["times_per_request"], "C’est gentil, mais on en a assez pour aujourd’hui")
            helped[offer_id] = helped.get(offer_id, 0) + times
            self.w.assign(self.esteem, (who, city), self.esteem.get((who, city), 0) + row["esteem"] * times)
        else:
            need(times <= self.left(actor, city), "Le comptoir a assez troqué avec toi aujourd’hui")
            done += times
        for item_id, qty in row["ask"].items():
            self.w.move(actor, None, item_id, qty * times, "stall")
        for item_id, qty in row["give"].items():
            self.w.move(None, actor, item_id, qty * times, "stall")
        self.w.assign(self.used, who, (int(self.w.now // 24), done, tuple(sorted(helped.items()))))
        return dict(row["give"])

    def gift(self, actor, city):
        """La pièce de la ville, offerte une fois par semaine à qui est de la maison."""
        self._city(actor, city)
        need(self._best(actor, city, "gift", False), "On ne te connaît pas encore assez pour ça")
        key, week = (self.account(actor), city), int(self.w.now // 168)
        need(self.gifts.get(key) != week, "Reviens la semaine prochaine")
        self.w.assign(self.gifts, key, week)
        self.w.move(None, actor, self.component[city], 1, "stall_gift")
        return self.component[city]
