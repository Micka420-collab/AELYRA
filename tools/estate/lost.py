"""Procédés perdus : quatre matières, dans l'ordre, que chaque monde a oubliées à sa façon.

La réponse se calcule avec le secret du serveur : elle n'est écrite dans aucune
donnée et change d'un monde à l'autre. On essaie, on apprend combien de matières
sont à leur place et combien sont mal placées. Le premier nom reste gravé. Trente
jours plus tard, un maître l'enseigne à qui préfère payer que chercher.
"""
from ..combat.dice import Dice
from .world import need


class Lost:
    def __init__(self, world, cities, workshop, secret):
        self.w, self.cities, self.workshop, self.secret, self.r = world, cities, workshop, secret, world.rules.crafts["lost"]
        tiers = {t["tier"]: t for t in world.rules.crafts["temper"]["tiers"]}
        self.rows = {p["id"]: {**p, "city": tiers[p["tier"]]["city"], "makes": tiers[p["tier"]]["component"]} for p in self.r["records"]}
        self.by_recipe = {r["id"]: p["id"] for p in self.rows.values() for r in world.rules.recipes.values() if r["output_item"] == p["makes"]}
        self.known = {}                            # (compte, procédé) -> heure
        self.days = {}                             # compte -> (jour, essais)
        self.notes = {}                            # (compte, procédé) -> derniers essais : ((matières), bien placées, mal placées)
        self.account = lambda who: who             # posé par Game
        workshop.extra = self.extra

    def _answer(self, process_id):
        """Reste au serveur : aucune vue ne la rend."""
        dice, rows = Dice(self.secret, "lost|" + process_id), list(self.rows[process_id]["among"])
        return [rows.pop(int(dice.next() * len(rows))) for _ in range(self.r["slots"])]

    def extra(self, who, recipe_id):
        """Pièces de plus par fournée pour qui connaît le procédé."""
        return self.r["extra"] if (self.account(who), self.by_recipe.get(recipe_id)) in self.known else 0

    def left(self, who):
        day, n = self.days.get(self.account(who), (None, 0))
        return self.r["tries_per_day"] - (n if day == int(self.w.now // 24) else 0)

    def _row(self, actor, process_id):
        row = self.rows.get(process_id)
        need(row is not None, "Procédé inconnu")
        need(self.cities.touching(self.cities.here(actor), row["city"]), "Ce procédé se cherche à " + self.cities.r[row["city"]]["name"])
        need((self.account(actor), process_id) not in self.known, "Tu connais déjà ce procédé")
        return row

    def attempt(self, actor, process_id, order):
        """Un essai consomme une pièce de chaque matière, bonne ou mauvaise."""
        row, who = self._row(actor, process_id), self.account(actor)
        need(len(order) == self.r["slots"] == len({x for x in order if type(x) is str}) and set(order) <= set(row["among"]), "Il faut quatre matières différentes, prises dans la liste")
        recipe = next(r for r in self.w.rules.recipes.values() if r["output_item"] == row["makes"])
        need(self.workshop.skill(actor, recipe["profession"]) >= max(self.r["min_skill"], recipe["min_skill"]), "Ton métier n’est pas assez avancé")
        need(self.left(actor) > 0, "Laisse reposer : tu y verras plus clair demain")
        for item_id in order:
            self.w.move(actor, None, item_id, 1, "lost_try")
        self.w.assign(self.days, who, (int(self.w.now // 24), self.r["tries_per_day"] - self.left(actor) + 1))
        answer = self._answer(process_id)
        placed = sum(a == b for a, b in zip(order, answer))
        strayed, found = len(set(order) & set(answer)) - placed, placed == self.r["slots"]
        self.w.assign(self.notes, (who, process_id), (*self.notes.get((who, process_id), ()), (tuple(order), placed, strayed))[-self.r["kept"]:])
        if found:
            self.w.assign(self.known, (who, process_id), self.w.now)
        return {"placed": placed, "strayed": strayed, "found": found, "first": found and self.workshop.engrave("lost:" + process_id, actor)}

    def learn(self, actor, process_id, fee):
        """Apprend le procédé auprès du maître, trente jours après la première découverte."""
        row, first = self._row(actor, process_id), self.workshop.firsts.get("lost:" + process_id)
        need(first is not None and self.w.now >= first[1] + self.r["teach_after_days"] * 24, "Personne ici ne peut encore l’enseigner")
        need(fee == row["fee_gold"], "Le prix a changé")
        self.w.pay(actor, None, fee, "lost_lesson")
        self.w.assign(self.known, (self.account(actor), process_id), self.w.now)
