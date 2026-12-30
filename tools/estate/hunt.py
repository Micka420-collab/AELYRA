"""Chasse et usure : butin des créatures sauvages, bourse du jour et réparation.

L'or sauvage remplit une bourse quotidienne, puis se tarit. Une machine qui
chasse jour et nuit gagne donc le même or qu'une personne qui joue une heure.
"""
from math import ceil

from .world import need


class Hunt:
    def __init__(self, world, ledger):
        self.w, self.ledger = world, ledger
        self.r, self.fix = world.rules.economy["wild"], world.rules.economy["repair"]
        self.today = {}                            # personnage -> (jour, or sauvage reçu, créatures vaincues)
        self.worn = {}                             # personnage -> heures d'usure
        self.crumbs = {}                           # fractions d'or gardées pour plus tard

    def _day(self, who):
        day = int(self.w.now // 24)
        old = self.today.get(who, (day, 0, 0))
        return old if old[0] == day else (day, 0, 0)

    def purse(self, who):
        return int(self.r["purse_base_gold"] + self.r["purse_per_level_gold"] * self.w.levels.get(who, 1))

    def slain(self, who, class_id, creature_id, instance):
        """Le moteur a constaté la victoire : une créature paie une seule fois par personne."""
        row = self.w.rules.creatures.get(creature_id)
        need(row is not None and row["disposition"] in ("hostile", "neutral", "boss"), "Créature inconnue")
        key = "w:%s" % instance
        if (key, who) in self.ledger.claims:
            return 0, ()
        gold, items = self.ledger.claim(key, who, creature_id, class_id)
        day, earned, kills = self._day(who)
        gold = self._pay(who, gold, earned)
        if kills >= self.r["materials_full_kills"] and self.w.rng.next() >= self.r["after_kills_mult"]:
            items = ()
        self.w.assign(self.today, who, (day, earned + gold, kills + 1))
        for item_id, qty in items:
            self.w.move(None, who, item_id, qty, "wild")
        return gold, items

    def _pay(self, who, gold, earned):
        full = min(gold, max(0, self.purse(who) - earned))
        crumb = self.crumbs.get(who, 0.0) + (gold - full) * self.r["after_purse_mult"]
        self.w.assign(self.crumbs, who, crumb - int(crumb))
        self.w.pay(None, who, full + int(crumb), "wild")
        return full + int(crumb)

    # -- usure ------------------------------------------------------------------
    def wear(self, who, hours, defeats=0):
        self.w.assign(self.worn, who, self.worn.get(who, 0.0) + hours + defeats * self.fix["defeat_hours"])

    def bill(self, who):
        """Au moins une pièce dès qu'il y a quelque chose à réparer."""
        hours = self.worn.get(who, 0.0)
        return max(self.w.rules.economy["repair_fee_min_gold"], ceil(hours * self.fix["gold_per_level_hour"] * self.w.levels.get(who, 1) - 1e-9)) if hours > 0 else 0

    def fit(self, who):
        return self.worn.get(who, 0.0) < self.fix["blocked_after_hours"]

    def repair(self, actor):
        cost = self.bill(actor)
        need(cost > 0, "Rien à réparer")
        self.w.pay(actor, None, cost, "repair")
        self.w.assign(self.worn, actor, None)
        return cost
