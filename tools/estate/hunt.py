"""Chasse et usure : butin des créatures sauvages, bourse du jour et réparation.

L'or sauvage remplit une bourse quotidienne, puis se tarit. Une machine qui
chasse jour et nuit gagne donc le même or qu'une personne qui joue une heure.
Elle use aussi son équipement : hors d'usage, il ne rapporte plus d'or, et la
cueillette ralentit après quelques heures. Tout se règle dans `economy.json`.
"""
from math import ceil

from .world import need, whole


class Hunt:
    def __init__(self, world, ledger):
        self.w, self.ledger = world, ledger
        self.r, self.fix = world.rules.economy["wild"], world.rules.economy["repair"]
        self.today = {}                            # personnage -> (jour, or sauvage reçu, créatures vaincues)
        self.worn = {}                             # personnage -> heures d'usure
        self.week = {}                             # personnage -> (semaine, or sauvage reçu)
        self.services = {}                         # personnage -> dernière quête ou dernier donjon terminé
        self.picked = {}                           # personnage -> (jour, matières cueillies)
        self.crumbs = {}                           # fractions d'or gardées pour plus tard
        self.beaten = lambda who, creature_id: None        # posé par Game : une fois par personne qui a droit au butin

    def _day(self, who):
        day = int(self.w.now // 24)
        old = self.today.get(who, (day, 0, 0))
        return old if old[0] == day else (day, 0, 0)

    def purse(self, who):
        return int((self.r["purse_base_gold"] + self.r["purse_per_level_gold"] * self.w.levels.get(who, 1)) * self.welcome(who))

    def served(self, who):
        """Le serveur a constaté une quête ou un donjon terminé."""
        self.w.assign(self.services, who, self.w.now)

    def welcome(self, who):
        """Part des bourses ouverte : entière pour les nouveaux venus et pour qui a rendu service récemment."""
        r = self.w.rules.economy["neighbour"]
        known = self.w.levels.get(who, 1) < r["below_level"] or self.w.now - self.services.get(who, float("-inf")) <= r["days"] * 24
        return 1 if known else r["stranger_mult"]

    def left(self, who):
        """Or que la chasse peut encore rapporter aujourd'hui, dans la limite de la semaine."""
        week, got = self.week.get(who, (None, 0))
        room = self.purse(who) * self.r["purse_days_per_week"] - (got if week == int(self.w.now // 168) else 0)
        return max(0, min(self.purse(who) - self._day(who)[1], room))

    def slain(self, who, class_id, creature_id, instance, seconds=None, variant="base", age="adult"):
        """Le moteur a constaté la victoire : une créature paie une seule fois par personne, et use l'équipement.

        `seconds` : durée du combat pour cette personne, ou la durée habituelle si le serveur ne la connaît pas.
        `variant`, `age` : ceux que le serveur avait tirés pour cette créature."""
        seconds = self.fix["kill_s"] if seconds is None else seconds
        need(type(seconds) in (int, float) and 0 <= seconds < 86400, "Durée invalide")
        row = self.w.rules.creatures.get(creature_id)
        need(row is not None and row["disposition"] in ("hostile", "neutral", "boss"), "Créature inconnue")
        bonus = self.ledger.bonus(creature_id, variant, age)
        need(bonus is not None, "Créature inconnue")
        key = "w:%s" % instance
        if (key, who) in self.ledger.claims:
            return 0, ()
        gold, items = self.ledger.claim(key, who, creature_id, class_id, *bonus)
        self.beaten(who, creature_id)
        day, earned, kills = self._day(who)
        gold = self._pay(who, gold)
        if self.w.rng.at("kept|%s|%s" % (key, who)).next() >= self.share(who, kills):
            items = ()
        self.w.assign(self.today, who, (day, earned + gold, kills + 1))
        self.wear(who, seconds / 3600)             # après la paie : l'équipement qui a gagné ce combat compte encore
        for item_id, qty in items:
            self.w.move(None, who, item_id, qty, "wild")
        return gold, items

    def share(self, who, kills):
        """Part des matières gardées à la prochaine créature : fatigue de la journée et équipement hors d'usage."""
        return (1 if kills < self.r["materials_full_kills"] else self.r["after_kills_mult"]) * (1 if self.fit(who) else self.fix["worn_out_materials_mult"])

    def gather(self, who, item_id, qty):
        """Le serveur a constaté une cueillette. Au-delà de quelques heures, elle rend beaucoup moins."""
        r, today = self.w.rules.economy["gather"], int(self.w.now // 24)
        day, before = self.picked.get(who, (today, 0))
        before = before if day == today else 0
        full = min(whole(qty), max(0, r["full_per_day"] - before))
        got = full + int((qty - full) * r["after_mult"] + self.w.rng.next())
        self.w.assign(self.picked, who, (today, before + qty))
        if got:
            self.w.move(None, who, item_id, got, "gather")
        return got

    def _pay(self, who, gold):
        if not self.fit(who):
            gold = int(gold * self.fix["worn_out_gold_mult"])
        full = min(gold, self.left(who))
        crumb = self.crumbs.get(who, 0.0) + (gold - full) * self.r["after_purse_mult"]
        self.w.assign(self.crumbs, who, crumb - int(crumb))
        week, got = self.week.get(who, (None, 0))
        now = int(self.w.now // 168)
        self.w.assign(self.week, who, (now, (got if week == now else 0) + full))
        self.w.pay(None, who, full + int(crumb), "wild")
        return full + int(crumb)

    # -- usure ------------------------------------------------------------------
    def wear(self, who, hours, defeats=0):
        self.w.assign(self.worn, who, min(self.fix["worn_max_hours"], self.worn.get(who, 0.0) + hours + defeats * self.fix["defeat_hours"]))
        if defeats:
            self.w.fact(who, "fall", defeats)

    def fell(self, who):
        """Le serveur a constaté une défaite hors donjon."""
        self.wear(who, 0, 1)

    def bill(self, who):
        """Au moins une pièce dès qu'il y a quelque chose à réparer."""
        hours = self.worn.get(who, 0.0)
        return max(self.w.rules.economy["repair_fee_min_gold"], ceil(hours * self.fix["gold_per_level_hour"] * self.w.levels.get(who, 1) - 1e-9)) if hours > 0 else 0

    def fit(self, who):
        return self.worn.get(who, 0.0) < self.fix["blocked_after_hours"]

    def repair(self, actor):
        cost = self.bill(actor)
        need(cost > 0, "Rien à réparer")
        paid = min(cost, self.w.gold[actor])               # une bourse trop légère répare en partie
        need(paid > 0, "Il te faut au moins une pièce d’or")
        self.w.pay(actor, None, paid, "repair")
        self.w.assign(self.worn, actor, self.worn[actor] * (1 - paid / cost) if paid < cost else None)
        return paid
