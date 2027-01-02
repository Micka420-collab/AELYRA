"""L'enseigne : à quoi l'on reconnaît une personne de métier, et où la trouver.

La réputation se compte en personnes différentes, une seule fois chacune : livrer cent fois un
complice n'apprend rien à personne. Il faut savoir faire ce que l'on livre, et le livrer à
quelqu'un qui ne débute pas. Elle appartient au personnage ; ses clients se comptent par compte.
"""
from ..combat import temper


class Signs:
    def __init__(self, world, workshop, careful):
        self.w, self.workshop, self.careful, self.r = world, workshop, careful, world.rules.crafts["signs"]
        self.recipe = {r["output_item"]: r for r in world.rules.recipes.values()}
        self.trades = sorted({r["profession"] for r in self.recipe.values()})
        self.met = {}                              # (artisan, compte du client) -> heure de la première livraison
        self.people = {}                           # artisan -> personnes différentes servies
        self.hung = {}                             # artisan -> ville de sa dernière livraison : son enseigne y pend
        self.account = lambda who: who             # posé par Game

    def note(self, maker, customer, item_id, city):
        """Un ouvrage livré. Revendre, sans être du métier, ne compte pas."""
        recipe = self.recipe.get(temper.split(item_id)[0])
        if recipe is None or self.workshop.skill(maker, recipe["profession"]) < max(self.r["min_skill"], recipe["min_skill"]):
            return
        self.w.assign(self.hung, maker, city)
        key = maker, self.account(customer)
        if key not in self.met and self.w.levels.get(customer, 1) >= self.r["customer_level"]:
            self.w.assign(self.met, key, self.w.now)
            self.w.assign(self.people, maker, self.people.get(maker, 0) + 1)

    def ranks(self, who):
        """Rangs atteints, du premier au dernier."""
        n = self.people.get(who, 0)
        return [r for r in self.r["ranks"] if n >= r["people"]]

    def works(self, who):
        """Ouvrages soignés de plus par jour."""
        return sum(r.get("works", 0) for r in self.ranks(who))

    def carried(self, who):
        """Vrai si les coursiers ne comptent plus le chemin de ses livraisons."""
        return any(r.get("carried") for r in self.ranks(who))

    # -- lectures, pour les écrans ----------------------------------------------
    def card(self, who):
        """Ce que dit l'enseigne. Rien n'y relie deux personnages d'un même compte."""
        n, ranks = self.people.get(who, 0), self.ranks(who)
        return {"who": who, "people": n, "rank": ranks[-1]["name"] if ranks else "", "next": next((r["people"] for r in self.r["ranks"] if r["people"] > n), None),
                "trades": {t: self.workshop.skill(who, t) for t in self.trades}, "masters": {t: self.careful.fame.get((who, t), 0) for t in self.trades},
                "firsts": [feat for feat, (p, _) in self.workshop.firsts.items() if p == who]}

    def board(self, city):
        """Les enseignes pendues au comptoir de cette ville, les plus connues d'abord."""
        here = sorted((-self.people.get(who, 0), who) for who, at in self.hung.items() if at == city and self.ranks(who))
        return [self.card(who) for _, who in here[:self.r["board_max"]]]
