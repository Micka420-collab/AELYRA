"""Troc : deux personnes face à face, ou une proposition laissée au tableau.

Ce qui est posé quitte vraiment son propriétaire et attend chez « x:id ». Un
échange se fait d'un bloc ou pas du tout, et toute offre qui change efface les
deux accords : on n'accepte jamais que ce que l'on a sous les yeux.

L'or posé dans un troc suit les règles du marché : au-dessus de la valeur
habituelle, toute la somme arrive comme un envoi, et ce qui dépasse compte entre
les deux mêmes personnes.
"""
from .world import need, whole


class Barter:
    def __init__(self, world, cities, market):
        self.w, self.cities, self.market, self.r = world, cities, market, world.rules.economy["barter"]
        self.asked = {}                            # qui invite -> (qui est invité, heure)
        self.tables = {}                           # troc en cours -> ce qui est posé et qui a dit oui
        self.at = {}                               # personnage -> troc en cours
        self.board = {}                            # proposition -> « je donne, je cherche »
        self.posted = {}                           # personnage -> propositions ouvertes
        self.gifts = {}                            # (compte qui donne, compte qui reçoit) -> (heure, valeur, qui reçoit)
        self.blocked = lambda a, b: False          # posé par Game

    # -- valeur ------------------------------------------------------------------
    def worth(self, goods):
        """Valeur de référence, pour les frais seulement : elle ne dit pas ce que vaut un objet rare entre deux personnes."""
        return sum(self.market.usual({"item": i, "qty": q}) for i, q in goods) // self.market.r["market_hold"]["reference_mult"]

    def fee(self, value):
        return (value * self.r["fee_bps"] + 9999) // 10000

    def _goods(self, goods):
        need(len(goods) <= self.r["lines_max"], "Trop d’objets à la fois")
        need(all(type(x) in (list, tuple) and len(x) == 2 and type(x[0]) is str for x in goods) and len({x[0] for x in goods}) == len(goods), "Demande mal formée")
        for item_id, qty in goods:
            whole(qty)
            need(item_id in self.w.rules.items and self.w.rules.items[item_id]["tradable"], "Cet objet ne s’échange pas")
        return tuple((i, q) for i, q in goods)

    # -- face à face ----------------------------------------------------------
    def _near(self, a, b):
        """Les deux dans la même ville. Même réponse pour une personne absente et pour une personne qui bloque l'autre."""
        need(b in self.w.levels and a != b and not self.blocked(a, b) and not self.cities.busy(b) and self.cities.here(a) == self.cities.of(b), "Cette personne n’est pas ici")

    def invite(self, actor, target):
        self._near(actor, target)
        need(actor not in self.at, "Termine d’abord ton troc en cours")
        self.w.assign(self.asked, actor, (target, self.w.now))

    def accept(self, actor, who):
        target, at = self.asked.get(who, (None, 0))
        need(target == actor and self.w.now - at <= self.r["invite_min"] / 60, "Cette invitation n’est plus valable")
        self._near(actor, who)
        need(actor not in self.at and who not in self.at, "Termine d’abord ton troc en cours")
        tid = self.w.serial("x")
        self.w.assign(self.asked, who, None)
        self.w.assign(self.tables, tid, {"sides": (who, actor), "goods": {who: (), actor: ()}, "gold": {who: 0, actor: 0}, "yes": (), "version": 1, "since": self.w.now})
        for one in (who, actor):
            self.w.assign(self.at, one, tid)
        return tid

    def refuse(self, actor, who):
        """Dit non à une invitation."""
        need(self.asked.get(who, (None,))[0] == actor, "Cette invitation n’est plus valable")
        self.w.assign(self.asked, who, None)

    def withdraw(self, actor):
        """Reprend son accord. Rien d'autre ne bouge : ce qui est posé reste posé."""
        tid, row, _ = self._table(actor)
        self.w.assign(self.tables, tid, {**row, "yes": tuple(p for p in row["yes"] if p != actor), "since": self.w.now})

    def _table(self, actor):
        tid = self.at.get(actor)
        need(tid is not None, "Aucun troc en cours")
        row = self.tables[tid]
        return tid, row, next(p for p in row["sides"] if p != actor)

    def offer(self, actor, goods, gold):
        """Pose toute son offre : elle remplace la précédente, et les deux accords tombent."""
        tid, row, other = self._table(actor)
        self._near(actor, other)
        goods = self._goods(goods)
        whole(gold, 0)
        need(gold == 0 or row["gold"][other] == 0, "Un seul côté met de l’or")
        self._back(tid, row, actor)
        for item_id, qty in goods:
            self.w.move(actor, "x:" + tid, item_id, qty, "barter_put")
        self.w.pay(actor, "x:" + tid, gold, "barter_put")
        self.w.assign(self.tables, tid, {**row, "goods": {**row["goods"], actor: goods}, "gold": {**row["gold"], actor: gold}, "yes": (), "version": row["version"] + 1, "since": self.w.now})
        return row["version"] + 1

    def _back(self, tid, row, who):
        for item_id, qty in row["goods"][who]:
            self.w.move("x:" + tid, who, item_id, qty, "barter_back")
        self.w.pay("x:" + tid, who, row["gold"][who], "barter_back")

    def costs(self, actor):
        """Ce que cette personne paiera si l'échange se fait, et l'or qui n'arrivera que le lendemain. À montrer avant l'accord.

        Dès qu'une part dépasse la valeur habituelle, toute la somme attend."""
        _, row, other = self._table(actor)
        goods, gold = row["goods"][other], row["gold"][other]
        late = gold and self.market.late(row["goods"][actor], gold, other, actor)
        return {"fee": self.fee(self.worth(goods)), "gold_fee": self.fee(gold), "late": gold - self.fee(gold) if late else 0}

    def agree(self, actor, version):
        """Accepte exactement ce que l'écran montre. Rend vrai quand l'échange est fait."""
        tid, row, other = self._table(actor)
        need(version == row["version"], "L’offre a changé")
        self._near(actor, other)
        need(any(row["goods"].values()), "Pose d’abord un objet : l’or seul passe par la banque")
        need(self.w.gold.get(actor, 0) >= self.costs(actor)["fee"], "Il te manque l’or des frais")
        if other not in row["yes"]:
            self.w.assign(self.tables, tid, {**row, "yes": (actor,), "since": self.w.now})
            return False
        need(self.w.gold.get(other, 0) >= self.costs(other)["fee"], "L’autre personne n’a plus l’or des frais")
        for one, two in ((actor, other), (other, actor)):
            goods, gold = row["goods"][one], row["gold"][one]
            for item_id, qty in goods:
                self.w.move("x:" + tid, two, item_id, qty, "barter")
            self.w.pay(two, None, self.fee(self.worth(goods)), "barter_fee")
            if gold:
                self.w.pay("x:" + tid, one, gold, "barter_back")
                self.market.settle(one, two, row["goods"][two], gold, self.fee(gold), "barter", not goods)
        self._gift(actor, other, self.worth(row["goods"][actor]) + row["gold"][actor], self.worth(row["goods"][other]) + row["gold"][other], row["gold"])
        self._close(tid, row)
        return True

    def _gift(self, a, b, given, got, gold=None):
        """Garde la trace des objets donnés pour presque rien : permis, mais une personne peut vouloir y regarder.

        Un prix fort payé en or n'est pas un cadeau d'objets : le marché le compte déjà."""
        if given < got:
            a, b, given, got = b, a, got, given
        if given == got or (gold and gold[a]):
            return
        pair, since = (self.market.bank.account_of(a), self.market.bank.account_of(b)), self.w.now - 24 * self.r["gift_days"]
        self.w.assign(self.gifts, pair, (*(x for x in self.gifts.get(pair, ()) if x[0] > since), (self.w.now, given - got, b)))

    def given(self):
        """Personne -> valeur reçue en troc sans contrepartie, d'une même personne, ces derniers jours."""
        out, since = {}, self.w.now - 24 * self.r["gift_days"]
        for rows in self.gifts.values():
            rows = [x for x in rows if x[0] > since]
            for who in {x[2] for x in rows}:
                out[who] = max(out.get(who, 0), sum(x[1] for x in rows))
        return out

    def _close(self, tid, row):
        self.w.assign(self.tables, tid, None)
        for one in row["sides"]:
            self.w.assign(self.at, one, None)

    def leave(self, actor):
        """Quitte la table. Chacun reprend ce qu'il a posé."""
        tid, row, _ = self._table(actor)
        self._clear(tid, row)

    def _clear(self, tid, row):
        for one in row["sides"]:
            self._back(tid, row, one)
        self._close(tid, row)

    def crossed(self, who):
        """Fait du serveur : cette personne change de zone, entre en donjon ou se déconnecte."""
        self.w.note(self.asked, who, None)
        if who in self.at:
            self.w.within(self.leave, who)

    # -- tableau -----------------------------------------------------------------
    def post(self, actor, item_id, qty, want, want_qty):
        """« Je donne ceci, je cherche cela. » La marchandise et les frais sont mis de côté."""
        city = self.cities.here(actor)
        need(item_id != want, "Demande autre chose que ce que tu donnes")
        give, want = self._goods([(item_id, qty)]), self._goods([(want, want_qty)])
        need(self.posted.get(actor, 0) < self.r["board_max"], "Tu as trop de propositions ouvertes")
        self.w.pay(actor, None, self.market.r["market_listing_fee_gold"], "listing_fee")
        lid, fee = self.w.serial("x"), self.fee(self.worth(want))
        self.w.move(actor, "x:" + lid, item_id, qty, "barter_put")
        self.w.pay(actor, "x:" + lid, fee, "barter_put")
        self.w.assign(self.board, lid, {"owner": actor, "city": city, "give": give[0], "want": want[0], "fee": fee, "since": self.w.now})
        self.w.assign(self.posted, actor, self.posted.get(actor, 0) + 1)
        return lid

    def _post(self, lid):
        row = self.board.get(lid)
        need(row is not None, "Cette proposition est terminée")
        return row

    def take(self, actor, lid, courier=0):
        """Donne ce qui est cherché, reçoit ce qui est offert. `courier` : le prix du transport lu à l'écran."""
        row = self._post(lid)
        need(row["owner"] != actor, "C’est ta propre proposition")
        need(not self.blocked(actor, row["owner"]), "Cette proposition est terminée")
        way = self.cities.courier(actor, row)
        need(way <= courier or way == 0, "Un coursier demande %d pièces d’or depuis cette ville" % way)
        self.w.pay(actor, None, way, "courier")
        self.w.pay(actor, None, self.fee(self.worth([row["give"]])), "barter_fee")
        self.w.move(actor, row["owner"], *row["want"], "barter")
        self.w.move("x:" + lid, actor, *row["give"], "barter")
        self.w.pay("x:" + lid, None, row["fee"], "barter_fee")
        self._gift(actor, row["owner"], self.worth([row["want"]]), self.worth([row["give"]]))
        self._unpost(lid, row)

    def _unpost(self, lid, row):
        self.w.assign(self.board, lid, None)
        self.w.assign(self.posted, row["owner"], self.posted[row["owner"]] - 1 or None)

    def cancel(self, actor, lid):
        row = self._post(lid)
        need(row["owner"] == actor, "Cette proposition n’est pas à toi")
        self._return(lid, row)

    def _return(self, lid, row):
        self.w.move("x:" + lid, row["owner"], *row["give"], "barter_back")
        self.w.pay("x:" + lid, row["owner"], row["fee"], "barter_back")
        self._unpost(lid, row)

    def sweep(self):
        """Fait du serveur, chaque heure ou plus souvent : ferme les tables oubliées, rend les propositions trop vieilles."""
        idle, old = self.r["idle_min"] / 60, 24 * self.r["board_days"]
        for tid, row in list(self.tables.items()):
            if self.w.now - row["since"] > idle:
                self.w.within(self._clear, tid, row)
        for lid, row in list(self.board.items()):
            if self.w.now - row["since"] >= old:
                self.w.within(self._return, lid, row)
        for who, (_, at) in list(self.asked.items()):
            if self.w.now - at > self.r["invite_min"] / 60:
                self.w.note(self.asked, who, None)
