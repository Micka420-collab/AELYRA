"""Repas des joueurs : un seul actif, bonus plafonné, jamais de punition."""
from .world import need


class Kitchen:
    def __init__(self, world, truces):
        self.w, self.truces, self.r = world, truces, world.rules.food["rules"]
        self.active = {}                           # personnage -> (repas, heure de fin)
        self.near = lambda a, b, metres: False     # posé par le serveur de zone

    def effects(self, who):
        meal, until = self.active.get(who, (None, 0))
        return dict(self.w.rules.meals[meal]["effects"]) if meal and self.w.now < until else {}

    def eat(self, actor, item_id):
        """Mange. Un festin profite aussi aux équipiers proches qui n'ont rien mangé."""
        meal = self.w.rules.meals.get(item_id)
        need(meal is not None, "Cela ne se mange pas")
        need(self.w.now - self.truces.fighting.get(actor, -9) >= 10 / 3600, "Impossible en combat")
        self.w.move(actor, None, item_id, 1, "eat")
        end = self.w.now + meal["minutes"] / 60
        self.w.assign(self.active, actor, (item_id, end))
        fed, shared, party = [actor], meal.get("shared"), self.truces.party_of.get(actor)
        if shared and party is not None:
            for who in sorted(p for p, g in self.truces.party_of.items() if g == party and p != actor):
                if len(fed) < shared["portions"] and not self.effects(who) and self.near(actor, who, shared["radius_m"]):
                    self.w.assign(self.active, who, (item_id, end))
                    fed.append(who)
        return tuple(fed)

    def prepare(self, who, stats):
        """Applique le repas aux statistiques rendues par Reference.character."""
        cap, out = self.r["bonus_cap"], dict(stats)
        for key, bonus in self.effects(who).items():
            out[key] = out[key] * (1 + min(cap, bonus))
        return out
