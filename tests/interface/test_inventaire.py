import random
import unittest

from tests.interface import parite
from tools.interface import partie
from tools.interface.essais import inventaire


def state(p):
    g = p.game
    meal, until = g.kitchen.active.get(partie.ME, (None, 0))
    worn = {inventaire.worn("Yin")["weapon"], "keel_coat", "woven_boots"}
    bag = {i: n - (i in worn) for (who, i), n in sorted(g.world.items.items()) if who == partie.ME and n - (i in worn)}
    return {"or": g.world.gold[partie.ME], "sac": bag, "prix": g.hunt.bill(partie.ME), "repas": {"objet": meal, "fin": round(until * 3600)} if meal else None}


class Inventaire(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        dice = random.Random(5)
        meals = ["rib_bread", "quay_stew", "storm_tea", "warm_broth", "ore_fragment"]
        operations = [dice.choice((["meal.eat", dice.choice(meals)], ["gear.repair"], ["temps", dice.choice((60, 900, 3600))])) for _ in range(80)]
        self.assertGreater(parite.compare(self, "inventaire", operations, state), 10)

    def test_boosts_add_up(self):
        """Les chiffres affichés après un changement de pièce sont ceux de tools/combat."""
        ref, level = inventaire.reference(), 14
        for class_id in ("axe", "blade", "bow"):
            parts = inventaire.boosts(ref, class_id, level)
            weapon = ref.classes[class_id]["starter_weapon"]
            base = ref.character(class_id, level=level, gear={"weapon": weapon})
            for item, boost in parts.items():
                slot = ref.equipment[item]["slot"]
                now = ref.character(class_id, level=level, gear={"weapon": weapon, slot: item})
                self.assertAlmostEqual(base["hp"] + boost["hp"], now["hp"], 6)
                self.assertAlmostEqual(base["power"] + boost["power"] - (parts[weapon]["power"] if slot == "weapon" else 0), now["power"], 6)


if __name__ == "__main__":
    unittest.main()
