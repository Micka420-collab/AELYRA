"""Marché : objets et animaux entre joueurs, avec séquestre.

Le tableau est commun à toutes les villes des titans. Chaque vente reste dans la
ville où elle a été posée : l'acheter d'ailleurs demande un coursier.

Ce qui est en vente quitte vraiment le vendeur. Une vente ne peut donc ni
échouer faute de marchandise, ni livrer deux fois.
"""
from statistics import median

from .world import need, whole

LISTINGS_MAX = 20


class Market:
    def __init__(self, world, guilds, herd, cities):
        self.w, self.guilds, self.herd, self.cities, self.r = world, guilds, herd, cities, world.rules.economy
        self.open = {}
        self.listed = {}                            # vendeur -> nombre de ventes ouvertes
        self.concluded = {}                        # vendeur -> (semaine, ventes conclues)
        self.bought_back = {}                      # personnage -> (jour, or reçu, semaine, or reçu dans la semaine)
        self.welcome = lambda who: 1               # part de la bourse ouverte, voir hunt.py
        self.traded = {}                           # (compte qui paie, compte qui vend) -> (heure, ce qui a été vendu, or au-dessus de la valeur, vendeur)
        self.prices = {}                           # objet -> ventes récentes (heure, prix d'un seul, compte qui paie, compte qui vend)
        self.swing = {}                            # objet -> (heure, poussée) : de -1, le port en déborde, à +1, il n'en a presque plus
        self.callers = {}                          # compte -> dernière semaine où il a commercé avec le port
        self.crowd = (0, 0, 0)                     # semaine, comptes venus cette semaine, comptes venus la semaine d'avant
        self.bank = None                           # posé par Game : tient l'or des ventes très chères

    def _list(self, owner, payer, row):
        city = self.cities.here(payer)
        need(self.listed.get(owner, 0) < LISTINGS_MAX, "Tu as trop de ventes en cours")
        need(whole(row["price"]) <= self.highest(row), "Personne ne peut payer ce prix")
        self.w.pay(payer, None, self.r["market_listing_fee_gold"], "listing_fee")
        lid = self.w.serial("s")
        self.w.assign(self.open, lid, {**row, "owner": owner, "city": city, "since": self.w.now})
        self.w.assign(self.listed, owner, self.listed.get(owner, 0) + 1)
        return lid

    def sell_item(self, actor, item_id, qty, price):
        need(item_id in self.w.rules.items and self.w.rules.items[item_id]["tradable"], "Cet objet ne se vend pas")
        lid = self._list(actor, actor, {"item": item_id, "qty": whole(qty), "price": price})
        self.w.move(actor, "s:" + lid, item_id, qty, "listing")
        return lid

    def sell_animal(self, actor, aid, price):
        """Met un animal en vente. Un animal de guilde demande l'accord du fondateur."""
        a = self.herd.mine(actor, aid, "promote")
        need(a.pregnancy is None, "Attends d’abord la naissance")
        need(not a.gear and a.skin is None, "Retire d’abord son équipement et son apparence")
        need(not a.bound, "Il t’a suivi dans l’histoire : il ne se vend pas")
        lid = self._list(a.owner, actor, {"animal": aid, "price": price})
        a.listed, a.pen, a.stud = lid, None, None
        return lid

    def _row(self, lid):
        row = self.open.get(lid)
        need(row is not None, "Cette vente est terminée")
        return row

    def _deliver(self, lid, row, target):
        if "item" in row:
            self.w.move("s:" + lid, target, row["item"], row["qty"], "delivery")
        else:
            a = self.herd.animals[row["animal"]]
            need(target.startswith("g:") or self.herd._room(target) >= self.herd.family(a)["places"], "Ton écurie est pleine")
            self.w.touch(a)
            a.owner, a.listed, a.at = target, None, self.w.now      # le temps s'est arrêté pendant la vente
            self.herd.gained(target, a.family)
        self.w.assign(self.open, lid, None)
        self.w.assign(self.listed, row["owner"], self.listed[row["owner"]] - 1 or None)

    def cancel(self, actor, lid):
        row = self._row(lid)
        need(row["owner"] == actor or (row["owner"].startswith("g:") and self.guilds.allowed(actor, "promote", row["owner"][2:])), "Cette vente n’est pas à toi")
        self._deliver(lid, row, row["owner"])

    def sales(self, owner):
        """Ventes conclues cette semaine par ce vendeur."""
        week, n = self.concluded.get(owner, (None, 0))
        return n if week == int(self.w.now // 168) else 0

    def fee_bps(self, owner):
        """Part prise sur la prochaine vente, à montrer au vendeur : elle monte avec le nombre de ventes, jamais avec le prix."""
        r = self.r["market_fatigue"]
        return self.r["market_fee_bps"] if self.sales(owner) < r["sales_per_week"] else r["after_fee_bps"]

    def usual(self, row):
        """Prix le plus haut qui reste ordinaire pour cette vente. Au-delà, l'or arrive comme un gros envoi."""
        r = self.r["market_hold"]
        if "item" in row:
            item = self.w.rules.items[row["item"]]
            # Une pièce sans prix vaut sa rareté, plus l'or versé aux maîtres qui l'ont trempée.
            return row["qty"] * (item["npc_reference_gold"] * r["reference_mult"] if item["npc_reference_gold"] else r["rarity_gold"][item["rarity"]] + item.get("tempered_gold", 0) * r["reference_mult"])
        return min(r["animal_max_gold"], r["animal_gold"] + r["animal_per_generation_gold"] * (self.herd.animals[row["animal"]].generation - 1))

    def highest(self, row):
        """Prix le plus haut qu'une personne puisse payer : l'ordinaire, plus tout ce que le plus haut niveau peut envoyer en un jour."""
        return self.usual(row) + self.r["market_hold"]["level_max"] * self.r["bank"]["transfer"]["daily_per_level_gold"]

    def pair(self, buyer, owner):
        """Les deux personnes derrière une vente. Derrière une guilde, celle qui la dirige."""
        if owner.startswith("g:"):
            owner = next(p for p, rank in self.guilds.guilds[owner[2:]].ranks.items() if rank == "founder")
        return self.bank.account_of(buyer), self.bank.account_of(owner)

    def between(self, pair):
        """Ventes récentes d'une personne à une autre."""
        since = self.w.now - 24 * self.r["market_hold"]["pair_days"]
        return tuple(x for x in self.traded.get(pair, ()) if x[0] > since)

    def _rare(self, kind):
        """Le port ne donne pas de prix au rare ni aux animaux."""
        return not (kind in self.w.rules.items and self.w.rules.items[kind]["npc_reference_gold"])

    def over(self, rows, price, before):
        """Or versé au-dessus de la valeur de ce qui est vendu, tel qu'il compte entre deux personnes.

        La première vente d'une chose rare vaut ce qu'elle vaut, pour les deux premières de la semaine."""
        found = {x[1] for x in before if self._rare(x[1])}
        fresh = {k for k in map(self._kind, rows) if self._rare(k)} - found
        if fresh and len(found | fresh) <= self.r["market_hold"]["pair_first_sales"]:
            return 0
        return max(0, price - sum(map(self.usual, rows)) // self.r["market_hold"]["reference_mult"])

    @staticmethod
    def _kind(row):
        return row.get("item") or row["animal"]

    def _late(self, rows, price, pair):
        """Part du prix qui arrive comme un envoi : ce qui dépasse l'ordinaire, ou ce que ces deux personnes se sont déjà versé."""
        before = self.between(pair)
        over = self.over(rows, price, before)
        return max(0, price - sum(map(self.usual, rows)), min(over, sum(x[2] for x in before) + over - self.r["market_hold"]["pair_free_gold"]))

    def late(self, goods, price, payer, payee):
        """La même chose pour des objets échangés de la main à la main."""
        return self._late([{"item": i, "qty": q} for i, q in goods], price, self.pair(payer, payee))

    def settle(self, payer, payee, goods, price, fee, why, alone=True):
        """L'or d'un troc : mêmes règles que celui d'une vente. `alone` : rien d'autre que cet or n'a payé ces objets."""
        self._pay(payer, payee, [{"item": i, "qty": q} for i, q in goods], price, fee, why, why + "_fee", alone)

    def _pay(self, payer, payee, rows, price, fee, why, fee_why, alone=True):
        pair = self.pair(payer, payee)
        extra, before = self._late(rows, price, pair), self.between(pair)
        over = self.over(rows, price, before)
        # Chaque chose rare prend sa place parmi les premières ventes de la semaine ; l'or, lui, n'est compté qu'une fois.
        noted = [(self.w.now, kind, over if n == 0 else 0, payee) for n, kind in enumerate(map(self._kind, rows))]
        self.w.assign(self.traded, pair, (*before, *noted))
        if extra:
            self.bank.hold(payer, payee, price - fee, extra)
        else:
            self.w.pay(payer, payee, price - fee, why)
        self.bank.sold(payer, payee, price)
        self.w.pay(payer, None, fee, fee_why)
        if alone and len(rows) == 1 and "item" in rows[0]:
            self.quote(rows[0]["item"], price / rows[0]["qty"], pair)

    def quote(self, item_id, unit, pair):
        """Retient le prix payé pour un exemplaire, à une vente ou à une commande livrée.

        Deux mêmes personnes n'ont qu'une ligne, la dernière : à deux, on ne chasse pas les prix de tous les autres."""
        if pair[0] != pair[1]:
            others = (x for x in self.prices.get(item_id, ()) if {*x[2:]} != {*pair})
            self.w.assign(self.prices, item_id, (*others, (self.w.now, unit, *pair))[-self.r["course"]["keep"]:])

    def course(self, item_id):
        """Ce que les gens paient vraiment pour un exemplaire, ou None s'il n'y a pas assez de ventes pour le dire.

        Deux mêmes personnes ne comptent qu'une fois, dans un sens comme dans l'autre : se revendre dix fois un objet ne fait pas son prix."""
        r, now = self.r["course"], self.w.now
        votes = {frozenset(x[2:]): x for x in self.prices.get(item_id, ()) if x[0] > now - 24 * r["days"]}
        if len(votes) < r["min_pairs"] or len({x[3] for x in votes.values()}) < r["min_sellers"]:
            return None
        new = [x[1] for x in votes.values() if x[0] > now - 24 * r["recent_days"]]
        old = [x[1] for x in votes.values() if x[0] <= now - 24 * r["recent_days"]]
        trend = round(median(new) / median(old) - 1, 2) if min(len(new), len(old)) >= r["trend_pairs"] else None
        return {"gold": round(median(x[1] for x in votes.values()), 1), "sales": len(votes), "trend": trend}

    def held(self, lid, buyer=None):
        """Ce qui arrivera comme un envoi : à montrer avant de vendre ou d'acheter. Zéro : rien de spécial.

        Avec l'acheteur, compte aussi ce que ces deux personnes ont déjà échangé cette semaine."""
        row = self._row(lid)
        if buyer is None:
            return max(0, row["price"] - self.usual(row))
        return self._late([row], row["price"], self.pair(buyer, row["owner"]))

    def buy(self, actor, lid, price, courier=0):
        """Achète au prix que le joueur a vu, coursier compris ; s'il a changé, rien ne se passe."""
        row = self._row(lid)
        need(row["owner"] != actor, "C’est ta propre vente")
        need(row["price"] == price, "Le prix a changé")
        need("item" in row or not self.herd.waiting(actor), "Un animal t’attend au relais : accueille-le d’abord")
        way = self.cities.courier(actor, row)
        need(way <= courier or way == 0, "Un coursier demande %d pièces d’or depuis cette ville" % way)
        if way:
            self.w.pay(actor, None, way, "courier")
        week, sales = int(self.w.now // 168), self.sales(row["owner"])
        fee = (price * self.fee_bps(row["owner"]) + 9999) // 10000
        self.w.assign(self.concluded, row["owner"], (week, sales + 1))
        self._pay(actor, row["owner"], [row], price, fee, "market_sale", "market_fee")
        self._deliver(lid, row, actor)

    # -- le port ------------------------------------------------------------------
    def push(self, item_id):
        """Ce que le port ressent pour cet objet, de -1 (il en déborde) à +1 (il n'en a presque plus). Il oublie en une semaine."""
        at, push = self.swing.get(item_id, (self.w.now, 0))
        left = max(0, abs(push) - (self.w.now - at) / self.r["port_swing"]["recover_h"])
        return left if push > 0 else -left

    def _called(self, actor):
        """Compte une fois par semaine chaque personne qui commerce avec le port, puis rend la foule du moment."""
        week, who = int(self.w.now // 168), self.bank.account_of(actor)
        at, new, old = self.crowd if self.crowd[0] == week else (week, 0, self.crowd[1] if self.crowd[0] == week - 1 else 0)
        if self.callers.get(who) != week:
            self.w.assign(self.callers, who, week)
            new += 1
        self.w.put(self, "crowd", (at, new, old))
        return max(self.r["port_swing"]["active_min"], new, old)

    def _sway(self, actor, item_id, qty):
        """Une foule nombreuse fait moins bouger les prix à elle seule qu'un petit port : une personne ne peut pas les tenir."""
        r = self.r["port_swing"]
        push = self.push(item_id) + qty * self.w.rules.items[item_id]["npc_reference_gold"] / (r["person_worth"] * self._called(actor))
        self.w.assign(self.swing, item_id, (self.w.now, max(-1, min(1, push))))

    def shop_price(self, city_id, item_id, qty):
        item, r, city = self.w.rules.items.get(item_id), self.r["shop"], self.cities.r[city_id]
        need(item is not None and item["npc_reference_gold"] and item["rarity"] in r["rarities"] and item["category"] in r["categories"], "Le marchand n’en a pas")
        one = max(1, int(item["npc_reference_gold"] * (r["specialty_mult"] if item_id in city["specialties"] else r["price_mult"]) + .5))
        return int(one * whole(qty, 1, 999) * (1 + self.r["port_swing"]["rise_max"] * max(0, self.push(item_id))) + .5)

    def buyback_price(self, item_id, qty):
        item = self.w.rules.items.get(item_id)
        need(item is not None and item["tradable"] and item["npc_reference_gold"], "Le marchand n’en veut pas")
        return int(item["npc_reference_gold"] * whole(qty) * self.r["supply"]["npc_buyback_max_fraction"] * (1 + self.r["port_swing"]["fall_max"] * min(0, self.push(item_id))) + 1e-9)

    def shop(self, actor, item_id, qty, seen=None):
        """Achète l'ordinaire au marchand du port. Le rare ne s'y trouve jamais. `seen` : le prix lu à l'écran."""
        total = self.shop_price(self.cities.here(actor), item_id, qty)
        need(seen is None or total <= seen, "Le prix a changé")
        self._sway(actor, item_id, qty)
        self.w.pay(actor, None, total, "npc_shop")
        self.w.move(None, actor, item_id, qty, "npc_shop")
        return total

    def daily_purse(self, who):
        """Or qu'un marchand accepte de verser à une personne en un jour."""
        r = self.r["supply"]
        return int((r["npc_buyback_daily_base_gold"] + r["npc_buyback_daily_per_level_gold"] * self.w.levels.get(who, 1)) * self.welcome(who))

    def purse_left(self, who):
        """Ce qu'il lui reste à recevoir aujourd'hui, dans la limite de la semaine."""
        day, week = int(self.w.now // 24), int(self.w.now // 168)
        d, spent, k, total = self.bought_back.get(who, (day, 0, week, 0))
        full = self.daily_purse(who)
        return max(0, min(full - (spent if d == day else 0), full * self.r["supply"]["npc_buyback_days_per_week"] - (total if k == week else 0)))

    def buyback(self, actor, item_id, qty, seen=None):
        """Vente à un marchand du port, à prix bas : un filet, pas un métier."""
        self.cities.here(actor)                    # la bourse suit la personne : changer de ville n'en ouvre pas une autre
        total = self.buyback_price(item_id, qty)
        need(seen is None or total >= seen, "Le prix a changé")
        need(total >= 1, "Il en faut davantage pour une pièce d’or")
        need(total <= self.purse_left(actor), "Le marchand n’a plus d’or pour toi aujourd’hui")
        today, now = int(self.w.now // 24), int(self.w.now // 168)
        day, spent, week, got = self.bought_back.get(actor, (today, 0, now, 0))
        self.w.assign(self.bought_back, actor, (today, (spent if day == today else 0) + total, now, (got if week == now else 0) + total))
        self._sway(actor, item_id, -qty)
        self.w.move(actor, None, item_id, qty, "npc_buyback")
        self.w.pay(None, actor, total, "npc_buyback")
        return total
