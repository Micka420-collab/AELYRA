import random
import unittest

from tests.interface import parite
from tools.combat import temper
from tools.interface import partie
from tools.interface.essais import inventaire


def state(p):
    g, worn = p.game, inventaire.worn("Yin")
    meal, until = g.kitchen.active.get(partie.ME, (None, 0))
    bag = {i: n - (i in worn.values()) for (who, i), n in sorted(g.world.items.items()) if who == partie.ME and n - (i in worn.values())}
    now = inventaire.reference().character("axe", "yin", g.world.levels[partie.ME], worn)
    return {"or": g.world.gold[partie.ME], "sac": bag, "prix": g.hunt.bill(partie.ME), "repas": {"objet": meal, "fin": round(until * 3600)} if meal else None,
            "tenue": worn, "chiffres": {k: round(now[k], 6) for k in ("hp", "power", "armor", "speed")}}


class Inventaire(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        dice = random.Random(5)
        meals = ["rib_bread", "quay_stew", "storm_tea", "warm_broth", "ore_fragment"]
        operations = [dice.choice((["meal.eat", dice.choice(meals)], ["gear.repair"], ["temps", dice.choice((60, 900, 3600))])) for _ in range(80)]
        self.assertGreater(parite.compare(self, "inventaire", operations, state), 10)

    def test_wearing_follows_the_combat_rules(self):
        """Équiper et retirer : mêmes refus et mêmes chiffres que tools/combat, y compris quand l'arme change la classe."""
        ref, dice, p = inventaire.reference(), random.Random(9), partie.shared()
        level, gear, class_id = p.game.world.levels[partie.ME], inventaire.worn("Yin"), "axe"
        bag = {i: n - (i in gear.values()) for (who, i), n in p.game.world.items.items() if who == partie.ME and n - (i in gear.values())}
        pieces = sorted(i for i in bag if temper.split(i)[0] in ref.equipment) + sorted(gear.values())
        self.assertIn("tide_axe_t2", pieces)               # une pièce trempée se porte comme une autre
        operations = [["equip", dice.choice(pieces)] if dice.random() < .85 else ["unequip", dice.choice(("chest", "feet", "weapon"))] for _ in range(400)]
        operations += [["equip", i] for i in pieces if bag.get(i, 0) > 1 for _ in range(4)]      # le second exemplaire d'une pièce portée
        steps, classes, accepted, twice = parite.replay("inventaire", operations), set(), 0, 0
        for (verb, what), step in zip(operations, steps):
            before = dict(gear)
            if verb == "unequip":
                if what not in gear:
                    continue                                       # l'écran ne le propose pas
                gear.pop(what)
                want = class_id
            else:
                if not bag.get(what):
                    self.assertEqual(step["raison"], f"Il manque : {p.game.world.rules.items[what]['name']}")
                    continue
                row = ref.equipment[temper.split(what)[0]]
                if gear.get(row["slot"]) == what:
                    self.assertEqual(step["raison"], "Cette pièce est déjà portée")      # native/zone/realm.cpp ; tools/combat ne voit que la tenue finale
                    twice += 1
                    continue
                gear[row["slot"]] = what
                want = row["class_id"] if row["slot"] == "weapon" else class_id
                if want != class_id:
                    gear = {s: i for s, i in gear.items() if ref.equipment[temper.split(i)[0]]["class_id"] in (None, want)}
            try:
                now = ref.character(want, "yin", level, gear)
            except ValueError as why:
                self.assertEqual(step["raison"], str(why))
                gear = before
                continue
            self.assertEqual(step["raison"], "", (verb, what))
            for i in before.values():
                bag[i] = bag.get(i, 0) + 1
            for i in gear.values():
                bag[i] -= 1
            class_id, accepted = want, accepted + 1
            classes.add(want)
            self.assertEqual(step["etat"]["tenue"], gear)
            self.assertEqual(step["etat"]["sac"], {i: n for i, n in bag.items() if n} | {i: n for i, n in step["etat"]["sac"].items() if i not in bag})
            for key in ("hp", "power", "armor", "speed"):
                self.assertAlmostEqual(step["etat"]["chiffres"][key], now[key], 3, (verb, what, key))
        self.assertGreater(accepted, 60)
        self.assertGreater(twice, 5, "aucun second exemplaire essayé")
        self.assertGreaterEqual(len(classes), 3)


if __name__ == "__main__":
    unittest.main()
