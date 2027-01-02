"""Ce que les fiches disent des objets, comparé aux règles : rien d'inventé, rien d'oublié, rien de gâché d'avance.

Les phrases sont écrites par tools/interface/catalogue.py. Ici, aucune n'est recopiée : un réglage du combat ou de l'économie
change les fiches sans casser ces essais, mais une règle nouvelle que personne ne décrit les fait échouer.
"""
import copy
import re
import unittest
from unittest import mock

from tools.combat import temper
from tools.estate import check
from tools.interface import catalogue, partie
from tools.interface.essais import marche
from tools.story.data import DATA, read, table

ITEMS = {row["id"]: row for row in catalogue.build()["items"]}
RECIPES, CREATURES = table("recipes"), table("creatures")
CRAFTS = read(DATA / "crafts.json")


def spoken(item_id):
    """Tout ce que la fiche écrit sous le nom de l'objet."""
    row = ITEMS[item_id]
    return " ".join([*(f"{a} {b}" for a, b in row["facts"]), row.get("text", "")]).replace("\u202f", " ").replace("\u00a0", " ")


def wanted():
    """Ce qu'un atelier peut demander : recettes, trempes, procédés perdus."""
    out = {i["item_id"] for r in RECIPES.values() for i in r["inputs"]} | {"loose_thread"}
    out |= {t["component"] for t in CRAFTS["temper"]["tiers"]} | {b["item"] for b in CRAFTS["temper"]["beats"]}
    return out | {i for r in CRAFTS["lost"]["records"] for i in r["among"]}


class Catalogue(unittest.TestCase):
    def test_everything_one_can_make_says_what_it_is_for(self):
        silent = [r["output_item"] for r in RECIPES.values() if not spoken(r["output_item"]).strip()]
        self.assertFalse(silent, "ces objets se fabriquent sans rien dire d'eux")
        legends = [r["id"] for r in read(DATA / "equipment.json")["records"] if "legendary_effect" in r]
        self.assertGreater(len(legends), 5)
        for item_id in legends:
            for tier in ("", "_t1", "_t5"):
                self.assertTrue(ITEMS[item_id + tier].get("text"), item_id + tier)

    def test_an_item_waits_for_its_use_only_while_it_has_none(self):
        """Le jour où une règle se sert d'un de ces objets, sa fiche ne doit plus dire qu'il ne sert à rien."""
        used = set(catalogue.facts()) | set(catalogue.belongings()) | set(catalogue.drinks(table("items"))) | {r["id"] for r in read(DATA / "equipment.json")["records"]} | wanted()
        self.assertFalse(used & set(catalogue.WAITING), "retirer ces lignes de WAITING")

    def test_vials_say_their_true_numbers(self):
        rules = read(DATA / "combat.json")["potion"]
        for row in rules["belt"]:
            said = spoken(row["id"])
            for e in row["effects"]:
                for key in ("ratio", "alone", "value"):
                    if key in e:
                        self.assertIn(f"{round(e[key] * 100)} %", said, row["id"])
                for key, unit in (("duration_s", "s"), ("radius_m", "m"), ("range_m", "m")):
                    if key in e:
                        self.assertIn(f"{e[key]} {unit}", said, row["id"])
                self.assertEqual(sum(ill in said for ill in catalogue.ILLS.values()), len(e.get("statuses", ())) if e["type"] == "cleanse" else 0, row["id"])
            self.assertIn("remède" if row["slot"] == "remedy" else "donjon" if rules["once"].get(row["id"], {}).get("per") == "run" else "fiole", said.lower())
            self.assertEqual("Sans effet" in said, row["id"] != rules["item_id"], "entre joueurs, une seule fiole agit")
        for item_id, element in rules["wards"]["items"].items():
            self.assertIn(f"{round(100 * (1 - rules['wards']['taken']))} %", spoken(item_id))
            self.assertIn(f"{rules['wards']['minutes']} min", spoken(item_id))
        self.assertEqual(len({spoken(i) for i in rules["wards"]["items"]}), len(rules["wards"]["items"]), "chaque garde a son affinité")

    def test_an_effect_nobody_described_stops_everything(self):
        """Une règle de combat nouvelle, sans mots pour elle, ne passe pas en silence."""
        real = read
        for spoil in (lambda b: b["potion"]["belt"][0]["effects"].append({"type": "turn_to_stone", "duration_s": 3}), lambda b: b["potion"]["belt"][-1]["effects"][0]["statuses"].append("dizzy")):
            def twisted(path, spoil=spoil):
                data = real(path)
                if path.name == "combat.json":
                    data = copy.deepcopy(data)
                    spoil(data)
                return data
            with mock.patch.object(catalogue, "read", twisted), self.assertRaises(KeyError):
                catalogue.drinks(table("items"))

    def test_molts_name_every_animal_they_can_change(self):
        rules, families = read(DATA / "mounts.json")["rules"]["evolution"], read(DATA / "mounts.json")["records"]
        for family in families:
            for form in family["forms"]:
                said = spoken(rules["items"][form["tier"] - 1].format(element=form["element"]))
                self.assertIn(family["name"], said)
                self.assertIn(str(rules["levels"][form["tier"] - 1]), said)

    def test_every_material_says_where_to_find_it(self):
        rules = partie.shared().game.world.rules
        found, blocked = check.obtainable(rules)
        self.assertFalse(blocked)
        self.assertFalse({i for i in wanted() if not ITEMS[i].get("origin")}, "l'atelier demande ces matières sans dire où elles sont")
        self.assertFalse({i for i, r in ITEMS.items() if "origin" in r and i not in found and i not in read(DATA / "world" / "finds.json")["nodes"] and "À cueillir" not in r["origin"]}, "ces fiches promettent une matière introuvable")

    def test_origins_tell_the_truth(self):
        drops, zones = {}, {v["name"]: k for k, v in table("zones").items()}
        for loot in read(DATA / "loot_tables.json")["records"]:
            for roll in loot["rolls"]:
                for e in roll["entries"]:
                    drops.setdefault(loot["creature_id"], set()).add(e["item_id"])
        by = {(c["name"], c["zone_id"]): c["id"] for c in CREATURES.values()}
        guards = {c["name"] for c in CREATURES.values() if c["disposition"] in ("boss", "raid")}
        sold = {row["objet"] for row in marche.shelf(partie.shared().game, partie.shared().game.world.rules.estate["cities"][0]["id"])}
        met = 0
        for item_id, row in ITEMS.items():
            lines = row.get("origin", "").split("\n")
            for line in lines:
                self.assertFalse([g for g in guards if g in line], f"{item_id} : un gardien de donjon reste une surprise")
                if line.startswith("À chercher sur"):
                    names = re.findall(r"(?:: |, | et )([^,()]+?) \(([^)]+)\)", line)
                    self.assertTrue(names, line)
                    for name, zone in names:
                        self.assertIn(item_id, drops[by[name, zones[zone]]], line)
                        met += 1
                if line.startswith("Se fabrique"):
                    self.assertIn(item_id, {r["output_item"] for r in RECIPES.values()})
            self.assertEqual("Se vend au port de chaque ville." in lines, bool(row.get("origin")) and item_id in sold, item_id)
        self.assertGreater(met, 40)

    def test_every_item_knows_its_recipe_and_its_uses(self):
        """De quoi passer de n'importe quel écran à l'atelier : la recette d'un objet, ce que l'on fabrique avec une matière."""
        self.assertEqual(len({r["output_item"] for r in RECIPES.values()}), len(RECIPES), "deux recettes pour un même objet : `made` n'en montrerait qu'une")
        for r in RECIPES.values():
            self.assertEqual(ITEMS[r["output_item"]]["made"], r["id"])
            for need in r["inputs"]:
                self.assertIn(r["output_item"], ITEMS[need["item_id"]]["serves"], r["id"])
        for item_id, row in ITEMS.items():
            if "made" in row:
                self.assertEqual(RECIPES[row["made"]]["output_item"], temper.split(item_id)[0], "une pièce trempée mène à la recette de la pièce")
            else:
                self.assertNotIn(temper.split(item_id)[0], {r["output_item"] for r in RECIPES.values()}, item_id)
            uses = [ITEMS[i] for i in row.get("serves", ())]
            self.assertEqual(len(uses), sum(any(need["item_id"] == item_id for need in r["inputs"]) for r in RECIPES.values()), item_id)
            self.assertEqual(uses, sorted(uses, key=lambda u: (RECIPES[u["made"]]["min_skill"], u["name"])), "du plus facile au plus difficile")

    def test_sentences_are_finished(self):
        for item_id, row in ITEMS.items():
            self.assertNotIn("\n", row.get("text", ""), item_id)
            for line in filter(None, [row.get("text"), *row.get("origin", "").split("\n")]):
                self.assertRegex(line, r"^[A-ZÀÉÊ].*[.!?»]$", item_id)
                self.assertFalse("  " in line or "'" in line or ".." in line or " ." in line, f"{item_id} : {line}")


if __name__ == "__main__":
    unittest.main()
