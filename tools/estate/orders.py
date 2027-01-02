"""Commandes entre joueurs : demander un objet, ou confier ses matières à quelqu'un du métier.

L'or, les matières et l'ouvrage fini attendent chez « m:id ». Celui qui livre est
donc payé à coup sûr, et celui qui commande ne perd rien si personne ne vient.
Ce qui est livré reste au comptoir de la ville : rien ne tombe tout seul dans un
sac qui peut se perdre.

Une commande ne sert pas à passer de l'or à quelqu'un. Le prix ne dépasse jamais
la valeur habituelle, une façon ne coûte jamais plus que l'objet, et tout ce qui
est payé au-dessus de la valeur compte avec les ventes du marché entre ces deux
personnes.

Une commande peut porter un nom : cette personne seule peut la livrer, le temps de
`first_look_h`. Après quoi elle s'ouvre à tout le monde, pour ne jamais rester coincée.
"""
from heapq import nsmallest

from ..combat import temper
from .world import Refused, need, whole


class Orders:
    def __init__(self, world, cities, market, workshop, signs):
        self.w, self.cities, self.market, self.workshop, self.signs, self.r = world, cities, market, workshop, signs, world.rules.crafts["orders"]
        self.open = {}                             # commande -> ligne
        self.mine = {}                             # compte -> ses commandes ouvertes
        self.makes = {r["output_item"]: r["profession"] for r in world.rules.recipes.values()}       # objet -> métier qui le fait
        self.account = lambda who: who             # posé par Game
        self.blocked = lambda a, b: False

    # -- commander --------------------------------------------------------------
    def dearest(self, item_id):
        """Prix le plus haut permis pour une pièce demandée."""
        return self.market.usual({"item": item_id, "qty": 1})

    def dearest_craft(self, recipe):
        """Salaire le plus haut permis pour une fournée : la valeur de ce qu'elle donne."""
        return self.market.usual({"item": recipe["output_item"], "qty": recipe["output_qty"]}) // self.market.r["market_hold"]["reference_mult"]

    def _post(self, actor, row, to, gold, goods=()):
        who, city = self.account(actor), self.cities.here(actor)
        need(len(self.mine.get(who, ())) < self.r["open_max"], "Tu as trop de commandes en cours")
        if to is not None:                         # même réponse pour tous les cas : un blocage ne se devine pas
            need(to in self.w.levels and self.account(to) != who and not self.blocked(actor, to), "Cette personne ne prend pas de commande")
            row = {**row, "to": to, "alone": self.w.now + self.r["first_look_h"]}
        self.w.pay(actor, None, self.market.r["market_listing_fee_gold"], "listing_fee")
        oid = self.w.serial("o")
        self.w.pay(actor, "m:" + oid, gold, "order")
        for item_id, qty in goods:
            self.w.move(actor, "m:" + oid, item_id, qty, "order")
        self.w.assign(self.open, oid, {**row, "owner": actor, "account": who, "city": city, "until": self.w.now + 24 * self.r["days"]})
        self.w.assign(self.mine, who, (*self.mine.get(who, ()), oid))
        return oid

    def seek(self, actor, item_id, qty, price, to=None):
        """Demande `qty` pièces à `price` chacune. L'or est mis de côté tout de suite. `to` : la personne choisie."""
        item = self.w.rules.items.get(item_id)
        need(item is not None and item["tradable"], "Cet objet ne se vend pas")
        whole(qty, 1, self.r["qty_max"])
        need(whole(price) <= self.dearest(item_id), "À ce prix-là, passe par le marché")
        return self._post(actor, {"item": item_id, "qty": qty, "price": price}, to, qty * price)

    def make(self, actor, recipe_id, count, reward, to=None):
        """Confie ses matières : `reward` paie chaque fournée, le coût d'atelier est mis de côté en plus."""
        recipe = self.w.rules.recipes.get(recipe_id)
        need(recipe is not None, "Recette inconnue")
        need(self.w.rules.items[recipe["output_item"]]["tradable"], "Cet objet ne se confie pas")
        whole(count, 1, 50)
        need(whole(reward, 0) <= self.dearest_craft(recipe), "Une façon ne se paie pas plus cher que l’objet")
        return self._post(actor, {"recipe": recipe_id, "qty": count, "price": reward}, to, (reward + recipe["fee_gold"]) * count, [(i["item_id"], i["qty"] * count) for i in recipe["inputs"]])

    # -- livrer -------------------------------------------------------------------
    def _row(self, oid):
        row = self.open.get(oid)
        need(row is not None, "Cette commande est terminée")
        return row

    def _courier(self, actor, row, courier, free=False):
        way = 0 if free and self.cities.here(actor) else self.cities.courier(actor, row)
        need(way <= courier or way == 0, "Un coursier demande %d pièces d’or depuis cette ville" % way)
        self.w.pay(actor, None, way, "courier")

    def awaits(self, who, row):
        """Cette commande attend-elle cette personne, quel que soit celui de ses personnages qui regarde ?"""
        return self.w.now < row.get("alone", 0) and self.account(row["to"]) == self.account(who)

    def _allowed(self, actor, row):
        """Cette personne peut-elle livrer cette commande ? Une façon demande le métier."""
        need(row["qty"] > 0 and self.w.now < row["until"], "Cette commande est terminée")
        need(row["account"] != self.account(actor), "C’est ta propre commande")
        need(self.w.now >= row.get("alone", 0) or self.awaits(actor, row), "Cette commande attend quelqu’un d’autre")
        if "recipe" in row:
            self.workshop.ready(actor, row["recipe"], 1)

    def fill(self, actor, oid, qty, price, courier=0):
        """Livre tout ou partie d'une commande, au prix que le joueur a vu."""
        row, holder = self._row(oid), "m:%s" % oid
        self._allowed(actor, row)
        need(row["price"] == price, "Le prix a changé")
        need(whole(qty) <= row["qty"], "On n’en demande pas autant")
        self._courier(actor, row, courier, self.signs.carried(actor))
        pair, gold = self.market.pair(row["owner"], actor), qty * price
        before = self.market.between(pair)
        if "item" in row:
            made, over = row["item"], self.market.over([{"item": row["item"], "qty": qty}], gold, before)
            self.w.move(actor, holder, made, qty, "order_goods")
            self.market.quote(made, row["price"], pair)
        else:
            recipe, item = self.workshop.ready(actor, row["recipe"], qty)
            made, over = item["id"], gold
            self.workshop.spend(holder, recipe, qty)
            self.w.move(None, holder, made, self.workshop.yields(actor, recipe) * qty, "craft")
            self.workshop.practise(actor, recipe["profession"], qty)
        self._settle(holder, row["owner"], actor, pair, before, made, gold, over)
        self.signs.note(actor, row["owner"], made, row["city"])
        self.w.assign(self.open, oid, {**row, "qty": row["qty"] - qty})

    def _settle(self, holder, buyer, seller, pair, before, made, gold, over):
        """Paie depuis la commande. Part du port, fatigue du marché et échanges entre deux personnes comptent comme pour une vente."""
        m = self.market
        need(sum(x[2] for x in before) + over <= m.r["market_hold"]["pair_free_gold"], "Vous avez beaucoup échangé cette semaine, tous les deux. Laisse cette commande à quelqu’un d’autre")
        fee = (gold * m.fee_bps(seller) + 9999) // 10000
        self.w.assign(m.concluded, seller, (int(self.w.now // 168), m.sales(seller) + 1))
        self.w.assign(m.traded, pair, (*before, (self.w.now, made, over, seller)))
        self.w.pay(holder, seller, gold - fee, "order_sale")
        self.w.pay(holder, None, fee, "market_fee")
        m.bank.sold(buyer, seller, gold)

    # -- reprendre ----------------------------------------------------------------
    def _own(self, actor, oid, courier):
        row = self._row(oid)
        need(row["owner"] == actor, "Cette commande n’est pas à toi")
        self._courier(actor, row, courier)
        return row

    def _empty(self, actor, oid, items):
        holder, got = "m:" + oid, {i: n for i in items if (n := self.w.count("m:" + oid, i))}
        for item_id, qty in got.items():
            self.w.move(holder, actor, item_id, qty, "order_taken")
        return got

    def _close(self, actor, oid, row):
        """Rend tout ce qui reste, matières et or compris, et referme la commande."""
        recipe = self.w.rules.recipes.get(row.get("recipe"))
        got = self._empty(actor, oid, [row["item"]] if recipe is None else [recipe["output_item"], *(i["item_id"] for i in recipe["inputs"])])
        self.w.pay("m:" + oid, actor, self.w.gold.get("m:" + oid, 0), "order_back")
        self.w.assign(self.open, oid, None)
        self.w.assign(self.mine, row["account"], tuple(x for x in self.mine[row["account"]] if x != oid) or None)
        return got

    def take(self, actor, oid, courier=0):
        """Prend ce qui est livré. Une commande remplie ou trop ancienne se referme et rend le reste."""
        row = self._own(actor, oid, courier)
        if row["qty"] == 0 or self.w.now >= row["until"]:
            return self._close(actor, oid, row)
        got = self._empty(actor, oid, [row["item"] if "item" in row else self.w.rules.recipes[row["recipe"]]["output_item"]])
        need(got, "Rien n’est encore arrivé")
        return got

    def cancel(self, actor, oid, courier=0):
        """Referme une commande avant la fin et reprend tout ce qui attend au comptoir."""
        return self._close(actor, oid, self._own(actor, oid, courier))

    def gold_of(self, who):
        """Or mis de côté par ce personnage : il compte dans sa fortune, comme celui de la banque."""
        return sum(self.w.gold.get("m:" + oid, 0) for oid in self.mine.get(self.account(who), ()) if self.open[oid]["owner"] == who)

    # -- lectures, pour les écrans --------------------------------------------------
    def _seen(self, oid, row):
        return {"id": oid, **{k: row[k] for k in ("item", "recipe", "qty", "price", "city", "until") if k in row}}

    def trade(self, row):
        """Métier qui peut servir cette commande, ou « goods » si ce qu'elle demande ne se fabrique pas."""
        return self.w.rules.recipes[row["recipe"]]["profession"] if "recipe" in row else self.makes.get(temper.split(row["item"])[0], "goods")

    def board(self, who, trade=None, page=0):
        """Une page des commandes des autres, toutes ou celles d'un métier : celles qui attendent cette personne d'abord, puis les plus pressées.

        Une page incomplète est la dernière. Savoir pourquoi on ne peut pas livrer demande de tout vérifier : on ne le fait que pour les lignes montrées."""
        mine, first = self.account(who), whole(page, 0) * self.r["board_rows"]
        rows = ((not self.awaits(who, row), row["until"], oid) for oid, row in self.open.items()
                if row["account"] != mine and row["qty"] and self.w.now < row["until"] and trade in (None, self.trade(row)))
        return [self._shown(who, oid, self.open[oid], not later) for later, _, oid in nsmallest(first + self.r["board_rows"], rows)[first:]]

    def _shown(self, who, oid, row, yours):
        try:
            why = self._allowed(who, row) or ""
        except Refused as no:
            why = str(no)
        return {**self._seen(oid, row), "yours": yours, "why": why}

    def ours(self, who):
        """Ses propres commandes, à qui elles sont adressées, et ce qui attend déjà au comptoir."""
        rows = [(oid, self.open[oid]) for oid in self.mine.get(self.account(who), ()) if self.open[oid]["owner"] == who]
        return [{**self._seen(oid, row), "to": row.get("to"), "alone": row.get("alone"), "arrived": self.w.count("m:" + oid, row["item"] if "item" in row else self.w.rules.recipes[row["recipe"]]["output_item"])} for oid, row in rows]
