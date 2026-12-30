"""Artisanat : une recette consomme, crée et facture en une seule fois."""
from .world import need, whole


class Workshop:
    def __init__(self, world):
        self.w = world
        self.made = {}                             # (personnage, métier) -> recettes réussies

    def skill(self, who, profession):
        """Niveau de métier : 1 au départ, puis un niveau à 5, 20, 45, 80 recettes."""
        return 1 + int((self.made.get((who, profession), 0) / 5) ** .5)

    def craft(self, actor, recipe_id, count):
        recipe = self.w.rules.recipes.get(recipe_id)
        need(recipe is not None, "Recette inconnue")
        whole(count, 1, 50)
        item = self.w.rules.items[recipe["output_item"]]
        need(self.skill(actor, recipe["profession"]) >= recipe["min_skill"], "Ton métier n’est pas assez avancé")
        need(self.w.levels.get(actor, 1) >= item["min_level"], "Niveau insuffisant pour cette recette")
        for row in recipe["inputs"]:
            self.w.move(actor, None, row["item_id"], row["qty"] * count, "craft")
        self.w.pay(actor, None, recipe["fee_gold"] * count, "craft_fee")
        self.w.move(None, actor, item["id"], recipe["output_qty"] * count, "craft")
        key = (actor, recipe["profession"])
        self.w.assign(self.made, key, self.made.get(key, 0) + count)
        self.w.fact(actor, "recipe", recipe_id)
        return item["id"]
