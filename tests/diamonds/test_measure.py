"""La mesure : des combats qui se rejouent à l'identique, où ni l'or ni l'équipement n'aident, et des calculs vérifiés à la main."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.diamonds.base import REAL
from tools.diamonds import measure
from tools.diamonds.catalog import DATA, Catalog, dump, strict_json

TRIO = ("blade", "staff", "bow")
WORDS = {w["id"]: w["parts"] for w in REAL["words"]}


def row(clear=True, defeats=0, falls=0, drinks=0, seconds=300, who="blade"):
    return {"clear": clear, "defeats": defeats, "falls": falls, "drinks": drinks, "seconds": seconds, "who": who}


class FightTest(unittest.TestCase):
    def play(self, people, seed=5, skill=.75, weight=.75):
        return measure.expedition(("dg_underways", TRIO, skill, False, seed, people, weight))

    def test_gold_and_gear_change_nothing(self):
        """Deux groupes, l'un couvert de légendaire, l'autre d'ordinaire, rejouent exactement le même donjon."""
        plain = self.play((24, "common"))
        self.assertEqual(plain, self.play((24, "legendary")))
        self.assertEqual(plain, self.play((24, "common")))        # et l'essai se rejoue à l'identique

    def test_a_weaker_place_is_harder(self):
        strong, weak = (sum(self.play((24, "common"), seed, weight=w)["falls"] for seed in (1, 2, 3)) for w in (1.0, .5))
        self.assertGreater(weak, strong)


class ArithmeticTest(unittest.TestCase):
    def rows(self, **sizes):
        return {size: {"expert": {"free": facts, "dry": facts}, "ordinaire": {"free": facts, "dry": facts}} for size, facts in sizes.items()}

    def test_a_word_counts_every_part(self):
        facts = [row(), row(defeats=1), row(falls=2), row(seconds=500), row(clear=False, defeats=3)]
        rows, limit = self.rows(full=facts, less=facts), {"full": 400, "less": 200}
        for word, kept in (("one_breath", 60), ("all_standing", 40), ("before_relief", 60), ("word_of_honor", 20), ("empty_chair", 80)):
            self.assertEqual(measure.rate(rows, "expert", WORDS[word], limit), kept, word)
        self.assertEqual(measure.rate({}, "expert", WORDS["alone"]), 0)

    def test_alone_one_comes_with_a_class_that_can(self):
        facts = [row(who="blade"), row(who="blade"), row(who="axe"), row(False, who="axe"), row(False, who="bow"), row(False, who="bow")]
        self.assertEqual(measure.rate(self.rows(one=facts), "expert", WORDS["alone"]), 75)

    def test_the_time_is_one_that_good_players_keep_four_times_in_ten(self):
        facts = [row(seconds=100 + 10 * n) for n in range(10)]
        self.assertEqual(measure.limits(self.rows(full=facts, less=facts)), {"full": 140, "less": 140})
        slow = [row(False)] * 7 + facts[:3]                       # trop peu de victoires : une heure, donc jamais une parole facile
        self.assertEqual(measure.limits(self.rows(full=slow, less=slow))["full"], 3600)
        self.assertEqual(measure.limits(self.rows(full=facts, less=slow)), {"full": 140, "less": 280})      # impossible à moins nombreux : le double, pas une heure

    def test_a_dungeon_with_several_versions_pays_like_the_easiest(self):
        hard, easy = ([row()] * n + [row(False, 3)] * (10 - n) for n in (2, 7))
        found = {"dg_x/a": self.rows(full=hard, less=hard, one=hard), "dg_x/b": self.rows(full=easy, less=easy, one=easy)}
        with patch.object(measure, "witness", return_value="0" * 12) as seen:
            sheet, = measure.doors(found, {"dg_x/a": .9, "dg_x/b": 1.0}, REAL["words"])
        self.assertEqual((sheet["id"], sheet["strength_percent"], sheet["success"]["one_breath"]), ("dg_x", 95, [70, 70]))
        seen.assert_called_once_with("dg_x", 95)                  # le témoin se joue à la force que les données gardent


class WitnessTest(unittest.TestCase):
    """Un donjon retouché rend ses mesures fausses : le témoin le dit, sans rien bloquer."""
    def test_it_changes_with_the_fights_and_only_then(self):
        before = measure.witness("dg_underways", 75)
        self.assertRegex(before, "^[0-9a-f]{12}$")
        self.assertEqual(measure.witness("dg_underways", 75), before)
        self.assertNotEqual(measure.witness("dg_underways", 80), before)
        real = measure.ref().group_scaling
        with patch.object(measure.ref(), "group_scaling", lambda *a: (real(*a)[0] * 1.02, real(*a)[1])):      # deux pour cent de vie en plus
            self.assertNotEqual(measure.witness("dg_underways", 75), before)
        self.assertEqual(measure.witness("dg_underways", 75), before)

    def test_every_version_of_a_dungeon_is_played(self):
        seen = []
        measure.witness("dg_low_sluices", 95, lambda f, jobs: seen.extend(jobs) or [{}])
        self.assertEqual(len({door for door, *_ in seen}), 4)
        self.assertEqual({skill for _, _, skill, *_ in seen}, set(measure.SKILLS.values()))

    def test_it_names_the_dungeons_to_measure_again(self):
        c = Catalog(REAL)
        with patch.object(measure, "witness", lambda d, strength, play: "f" * 12 if d == "dg_breach" else c.doors[d]["witness"]):
            self.assertEqual(measure.outdated(c), ["dg_breach"])


class DataTest(unittest.TestCase):
    def test_writing_keeps_texts_rules_and_prices(self):
        """Une nouvelle mesure ne touche ni aux textes, ni aux règles, ni aux prix."""
        facts = [row(falls=n % 2, drinks=n % 3, defeats=n % 2, seconds=200 + 20 * n) for n in range(10)]
        sizes = ArithmeticTest().rows(full=facts, less=facts, one=facts)
        doors = [d["id"] for d in REAL["doors"]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "diamonds.json"
            path.write_text(DATA.read_text("utf-8"), "utf-8")
            with patch.object(measure, "witness", return_value="0" * 12):
                measure.write({d: sizes for d in doors}, dict.fromkeys(doors, .9), 40, path)
            new = strict_json(path.read_text("utf-8"))
        self.assertEqual({k for k in REAL if REAL[k] != new[k]} - {"measured"}, {"doors", "weeks"})
        self.assertEqual((new["measured"]["runs"], new["doors"][0]["strength_percent"], dump(new)), (40, 90, dump(Catalog(new).raw)))

    def test_one_door_can_be_measured_again_alone(self):
        sizes = ArithmeticTest().rows(**dict.fromkeys(("full", "less", "one"), [row(falls=n % 2, seconds=200 + 20 * n) for n in range(10)]))
        with tempfile.TemporaryDirectory() as folder, patch.object(measure, "witness", return_value="0" * 12):
            path = Path(folder) / "diamonds.json"
            path.write_text(DATA.read_text("utf-8"), "utf-8")
            measure.write({"dg_breach": sizes}, {"dg_breach": .9}, 30, path)
            new = strict_json(path.read_text("utf-8"))
        self.assertEqual([d["id"] for d in new["doors"]], [d["id"] for d in REAL["doors"]])
        self.assertEqual([a["id"] for a, b in zip(REAL["doors"], new["doors"]) if a != b], ["dg_breach"])
        self.assertEqual(new["measured"]["runs"], 30)              # la page dit le plus petit nombre d'essais, jamais le plus flatteur

    def test_new_bands_only_need_a_new_calendar(self):
        raw = {**REAL, "bands": [{"least_percent": a, "diamonds": b} for a, b in ((60, 0), (30, 1), (5, 4), (0, 0))]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "diamonds.json"
            path.write_text(dump(raw), "utf-8")
            measure.write({}, {}, 0, path)
            new = strict_json(path.read_text("utf-8"))
        self.assertEqual({k for k in raw if raw[k] != new[k]}, {"weeks"})
        c = Catalog(new)
        self.assertTrue(all(c.pays[door].get(word) for door, word in c.weeks))

    def test_the_measure_is_the_one_the_data_tells(self):
        said = json.loads(DATA.read_text("utf-8"))["measured"]
        self.assertEqual(said["players"], "artificial")
        self.assertGreaterEqual(said["runs"], 20)


if __name__ == "__main__":
    unittest.main()
