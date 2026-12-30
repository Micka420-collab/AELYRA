"""Marché : objets et animaux entre joueurs, avec séquestre.

Ce qui est en vente quitte vraiment le vendeur. Une vente ne peut donc ni
échouer faute de marchandise, ni livrer deux fois.
"""
from .world import need, whole

LISTINGS_MAX = 20


class Market:
    def __init__(self, world, guilds, herd):
        self.w, self.guilds, self.herd, self.r = world, guilds, herd, world.rules.economy
        self.open = {}

    def _list(self, owner, payer, row):
        need(sum(x["owner"] == owner for x in self.open.values()) < LISTINGS_MAX, "Tu as trop de ventes en cours")
        whole(row["price"])
        self.w.pay(payer, None, self.r["market_listing_fee_gold"], "listing_fee")
        lid = self.w.serial("s")
        self.w.assign(self.open, lid, {**row, "owner": owner, "since": self.w.now})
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
        need(not a.gear, "Retire d’abord son équipement")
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
        self.w.assign(self.open, lid, None)

    def cancel(self, actor, lid):
        row = self._row(lid)
        need(row["owner"] == actor or (row["owner"].startswith("g:") and self.guilds.allowed(actor, "promote", row["owner"][2:])), "Cette vente n’est pas à toi")
        self._deliver(lid, row, row["owner"])

    def buy(self, actor, lid, price):
        """Achète au prix que le joueur a vu ; s'il a changé, rien ne se passe."""
        row = self._row(lid)
        need(row["owner"] != actor, "C’est ta propre vente")
        need(row["price"] == price, "Le prix a changé")
        fee = (price * self.r["market_fee_bps"] + 9999) // 10000
        self.w.pay(actor, row["owner"], price - fee, "market_sale")
        self.w.pay(actor, None, fee, "market_fee")
        self._deliver(lid, row, actor)

    def buyback(self, actor, item_id, qty):
        """Vente à un marchand du port, à prix bas : un filet, pas un métier."""
        item = self.w.rules.items.get(item_id)
        need(item is not None and item["tradable"] and item["npc_reference_gold"], "Le marchand n’en veut pas")
        total = int(item["npc_reference_gold"] * whole(qty) * self.r["supply"]["npc_buyback_max_fraction"])
        need(total >= 1, "Il en faut davantage pour une pièce d’or")
        self.w.move(actor, None, item_id, qty, "npc_buyback")
        self.w.pay(None, actor, total, "npc_buyback")
        return total
