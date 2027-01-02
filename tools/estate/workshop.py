"""Artisanat : une recette consomme, crée et facture en une seule fois."""
from .world import need, whole

BATCH_MAX = 50


class Workshop:
    def __init__(self, world):
        self.w = world
        self.made = {}                             # (personnage, métier) -> recettes réussies
        self.firsts = {}                           # exploit -> (personnage, heure) : gravé une fois, pour tout le monde
        self.extra = lambda who, recipe_id: 0      # posé par Game : pièces de plus par fournée, voir lost.py

    def skill(self, who, profession):
        """Niveau de métier : 1 au départ, puis un niveau à 5, 20, 45, 80 recettes."""
        return 1 + int((self.made.get((who, profession), 0) / 5) ** .5)

    def ready(self, who, recipe_id, count, most=BATCH_MAX):
        """La recette et ce qu'elle donne, si cette personne sait la faire."""
        recipe = self.w.rules.recipes.get(recipe_id)
        need(recipe is not None, "Recette inconnue")
        whole(count, 1, most)
        item = self.w.rules.items[recipe["output_item"]]
        need(self.skill(who, recipe["profession"]) >= recipe["min_skill"], "Ton métier n’est pas assez avancé")
        need(self.w.levels.get(who, 1) >= item["min_level"], "Niveau insuffisant pour cette recette")
        return recipe, item

    def yields(self, who, recipe):
        """Pièces par fournée, entre ces mains-là."""
        return recipe["output_qty"] + self.extra(who, recipe["id"])

    def craft(self, actor, recipe_id, count):
        recipe, item = self.ready(actor, recipe_id, count)
        self.spend(actor, recipe, count)
        self.w.move(None, actor, item["id"], self.yields(actor, recipe) * count, "craft")
        self.practise(actor, recipe, count)
        return item["id"]

    def spend(self, holder, recipe, count):
        """Consomme les matières et le coût d'atelier, où qu'ils soient rangés."""
        for row in recipe["inputs"]:
            self.w.move(holder, None, row["item_id"], row["qty"] * count, "craft")
        self.w.pay(holder, None, recipe["fee_gold"] * count, "craft_fee")

    def practise(self, who, recipe, count):
        """Qui a fait la pièce y gagne le métier, et la recette compte parmi celles qu'il a réussies : à l'établi, en ouvrage soigné ou sur commande."""
        key = (who, recipe["profession"])
        self.w.assign(self.made, key, self.made.get(key, 0) + count)
        self.w.fact(who, "recipe", recipe["id"])

    def engrave(self, feat, who):
        """Grave le premier nom, et seulement le premier. Vrai si c'est lui."""
        if feat in self.firsts:
            return False
        self.w.assign(self.firsts, feat, (who, self.w.now))
        return True
