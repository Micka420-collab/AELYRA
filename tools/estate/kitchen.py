"""Repas des joueurs : un seul actif, bonus plafonné, jamais de punition."""
from .world import need


class Kitchen:
    def __init__(self, world, truces):
        self.w, self.truces, self.r = world, truces, world.rules.food["rules"]
        self.active = {}                           # personnage -> (repas, heure de fin)
        self.last = {}                             # personnage -> dernier plat mangé avec quelqu'un
        self.near = lambda a, b, metres: False     # posé par le serveur de zone

    def effects(self, who):
        meal, until = self.active.get(who, (None, 0))
        return dict(self.w.rules.meals[meal]["effects"]) if meal and self.w.now < until else {}

    def lit(self, who):
        """Vrai si le repas actif éclaire autour de soi."""
        meal, until = self.active.get(who, (None, 0))
        return self.w.now < until and bool(self.w.rules.meals[meal].get("light"))

    def _around(self, actor, metres):
        party = self.truces.party_of.get(actor)
        return [] if party is None else sorted(p for p, g in self.truces.party_of.items() if g == party and p != actor and self.near(actor, p, metres))

    def eat(self, actor, item_id):
        """Mange. Un festin profite aussi aux équipiers proches qui n'ont rien mangé."""
        meal = self.w.rules.meals.get(item_id)
        need(meal is not None, "Cela ne se mange pas")
        self.w.grown(actor, item_id)               # celui qui sert ; à sa table, chacun est invité
        need(self.truces.calm(actor, 10), "Impossible en combat")
        shared, dish = meal.get("shared"), item_id
        if meal.get("again"):                      # l'assiette de plus : on retrouve le goût du dernier plat partagé
            dish = self.last.get(actor)
            need(dish is not None, "Tu n’as encore rien partagé avec personne")
        around = self._around(actor, shared["radius_m"]) if shared else []
        need(1 + len(around) >= meal.get("hands", 1), "Il faut être deux pour le poser")
        self.w.move(actor, None, item_id, 1, "eat")
        end = self.w.now + meal["minutes"] / 60
        fed = [actor]
        for who in around:
            if len(fed) < shared["portions"] and not self.effects(who):
                fed.append(who)
        for who in fed:
            self.w.assign(self.active, who, (dish, end))
            if len(fed) > 1:
                self.w.assign(self.last, who, item_id)
        return tuple(fed)

    def prepare(self, who, stats):
        """Applique le repas aux statistiques rendues par Reference.character."""
        cap, out = self.r["bonus_cap"], dict(stats)
        for key, bonus in self.effects(who).items():
            out[key] = out[key] * (1 + min(cap, bonus))
        return out
