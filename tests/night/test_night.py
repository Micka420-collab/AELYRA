"""Ce que la nuit promet aux gens, vérifié par le calcul. Les parties jouées sur la vraie carte sont dans orea_night.cpp."""
import json
import unittest

from tools.night.lab import beast, grounds, heaviest, night
from tools.night.rules import MOST, ROOT


class Promises(unittest.TestCase):
    def test_no_night_blow_takes_half_a_life(self):
        """Aucun coup de nuit ne prend plus de la moitié de la vie d'une personne en pleine santé, au niveau du lieu."""
        for zone in grounds():
            for moons in range(1, 1 + night().zones[zone].get("most", MOST)):
                with self.subTest(zone=zone, moons=moons):
                    share, *where = heaviest(zone, moons)
                    self.assertGreater(share, .1, "le calcul ne trouve aucun vrai coup")
                    self.assertLessEqual(share, .5, where)

    def test_the_warning_stays_as_long_as_by_day(self):
        """La nuit raccourcit l'attente entre deux attaques, jamais le temps que l'on a pour voir venir un coup."""
        for zone in grounds():
            for creature in set(night().zones[zone]["pack"]):
                day = beast(creature, 10, 0)["abilities"]
                for moons in range(1, MOST + 1):
                    for name, ability in beast(creature, 10, moons)["abilities"].items():
                        self.assertEqual(ability["cast_s"], day[name]["cast_s"], name)
                        self.assertLess(ability["cooldown_s"], day[name]["cooldown_s"], name)

    def test_every_dangerous_zone_open_to_the_sky_has_an_answer(self):
        """Chaque zone dangereuse est soit dans la nuit, soit couverte : en ajouter une au jeu oblige à choisir."""
        data = json.loads((ROOT / "design/data/night.json").read_text("utf-8"))
        known = {z["zone_id"] for z in data["zones"]} | set(data["sheltered"])
        for zone in json.loads((ROOT / "design/data/zones.json").read_text("utf-8"))["records"]:
            with self.subTest(zone=zone["id"]):
                self.assertEqual(zone["risk"] in ("frontier_pve", "opt_in_pvp"), zone["id"] in known)


if __name__ == "__main__":
    unittest.main()
