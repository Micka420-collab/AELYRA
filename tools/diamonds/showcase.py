"""Vitrine : les objets rares que l'on paie en diamants, une fois chacun, pour toujours.

Rien ne s'y tire au sort, rien n'y disparaît, aucun prix n'y monte. Un objet est à
l'allure ou à la maison de quelqu'un : il ne rend ni plus fort, ni plus rapide, ni
plus riche. Il reste au compte, même à la mort, et ne se change jamais en or.

Payé seulement avec des diamants gagnés, il est « Mérité » et garde la gravure des
paroles qui l'ont payé. Sinon il est « Acheté ». Cela ne se choisit pas : chaque
achat sait de quels lots il vient.
"""
from ..estate.world import need, whole


class Showcase:
    def __init__(self, world, truces, purse, catalog):
        self.w, self.truces, self.purse, self.c, self.r = world, truces, purse, catalog, catalog.rules
        self.account = lambda who: who             # posés par Desk
        self.busy = lambda who: False
        self.engraving = lambda feat: ""
        self.owned = {}                            # (compte, objet) -> heure, prix, parts exactes, définitif ou non
        self.returned = {}                         # compte -> objets rendus une fois : les reprendre est définitif
        self.with_lot = {}                         # lot -> achats encore possédés qu'il a payés : (compte, objet)
        purse.undo_purchases, purse.paid_with = self.undo, self.paid_with

    # -- demandes du client -----------------------------------------------------------
    def near(self, who):
        """Vrai devant l'établi. On regarde la vitrine de partout, on n'y achète que sur place."""
        return self.truces.entered.get(who, (None,))[0] == self.c.place["zone_id"] and not self.busy(who)

    def buy(self, actor, object_id, price, bought, final=False):
        """Achète au prix lu à l'écran. `bought` : combien de diamants achetés en euros y passent, les autres sont gagnés.
        `final` : la personne sait qu'un objet déjà rendu une fois ne se rendra plus."""
        need(self.c.on_sale(object_id), "Cet objet n’est pas encore en vitrine")
        row, account = self.c.objects[object_id], self.account(actor)
        need(self.near(actor), "Il faut être devant la vitrine")
        need(price == row["price"], "Le prix a changé, regarde-le de nouveau")
        need((account, object_id) not in self.owned, "Tu l’as déjà")
        need(final or object_id not in self.returned.get(account, ()), "Tu l’as déjà rendu une fois : cette fois, c’est pour de bon")
        whole(bought, 0, price)
        need(bought == 0 or not row["earned_only"], "Cet objet ne se paie qu’en diamants gagnés")
        parts = (*self.purse.take(account, "earned", price - bought), *self.purse.take(account, "bought", bought))
        self.w.assign(self.owned, (account, object_id), {"at": self.w.now, "price": price, "parts": parts, "final": object_id in self.returned.get(account, ())})
        for lot, _ in parts:
            self.w.assign(self.with_lot, lot, (*self.with_lot.get(lot, ()), (account, object_id)))
        self.w.log.append((self.w.now, "diamond", "bought_object", account, object_id, price))

    def give_back(self, actor, object_id):
        """Rend un objet pendant quatorze jours : chaque diamant revient d'où il venait."""
        account = self.account(actor)
        row = self.owned.get((account, object_id))
        need(row is not None, "Tu n’as pas cet objet")
        need(self.returnable(row), "Il est trop tard pour le rendre" if not row["final"] else "Tu l’as repris pour de bon")
        self._remove(account, object_id, "returned")
        self.w.assign(self.returned, account, self.returned.get(account, frozenset()) | {object_id})

    # -- faits du serveur ---------------------------------------------------------------
    def _remove(self, account, object_id, why):
        row = self.owned[account, object_id]
        self.w.assign(self.owned, (account, object_id), None)
        for lot, _ in row["parts"]:
            self.w.assign(self.with_lot, lot, tuple(x for x in self.with_lot[lot] if x != (account, object_id)) or None)
        self.purse.put_back(row["parts"])
        self.w.log.append((self.w.now, "diamond", why, account, object_id, row["price"]))

    def undo(self, lot):
        """Défait tous les achats qu'un lot repris avait payés, même en partie. Les autres diamants retournent dans leurs lots."""
        gone = self.with_lot.get(lot, ())
        for account, object_id in gone:
            self._remove(account, object_id, "taken_back")
        return tuple(object_id for _, object_id in gone)

    # -- lecture ------------------------------------------------------------------------
    def paid_with(self, lot):
        return {object_id: sum(n for x, n in self.owned[account, object_id]["parts"] if x == lot) for account, object_id in self.with_lot.get(lot, ())}

    def returnable(self, row):
        """La marge n'est pas annoncée : elle couvre une panne ou un message en retard."""
        return not row["final"] and self.w.now < row["at"] + 24 * (self.r["return_days"] + self.r["return_margin_days"])

    def deserved(self, account, object_id):
        return all(self.purse.lots[lot]["kind"] == "earned" for lot, _ in self.owned[account, object_id]["parts"])

    def engravings(self, account, object_id):
        """Paroles qui ont payé cet objet. Un objet acheté en euros n'en a pas, même en partie : la gravure ne se vend pas."""
        if not self.deserved(account, object_id):
            return ()
        return tuple(dict.fromkeys(self.engraving(self.purse.lots[lot]["from"]) for lot, _ in self.owned[account, object_id]["parts"]))

    def audit(self):
        """Invariants de la vitrine. Vide si tout est juste."""
        bad, seen = [], {}
        for (account, object_id), row in self.owned.items():
            if sum(n for _, n in row["parts"]) != row["price"] or any(n < 1 for _, n in row["parts"]):
                bad.append("objet mal payé : " + object_id)
            for lot, _ in row["parts"]:
                seen.setdefault(lot, set()).add((account, object_id))
                x = self.purse.lots[lot]
                if x["account"] != account or x["struck"] or x["kind"] == "bought" and self.c.objects[object_id]["earned_only"]:
                    bad.append("objet payé avec de mauvais diamants : " + object_id)
        if {lot: set(rows) for lot, rows in self.with_lot.items()} != seen:
            bad.append("achats et lots ne disent pas la même chose")
        return bad
