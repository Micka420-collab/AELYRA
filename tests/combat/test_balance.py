"""Le banc d'équilibrage : des duels justes, une marge d'erreur honnête, et un réglage qui ne suit pas le hasard."""
from contextlib import redirect_stdout
from io import StringIO
import json
from statistics import mean
import unittest
from unittest import mock

from tools.combat import balance


def table(score):
    """Un tableau de duels où `score(a, b, n)` donne le résultat du n-ième."""
    out = {}
    for i, a in enumerate(balance.CLASSES):
        for b in balance.CLASSES[i + 1:]:
            rows = [score(a, b, n) for n in range(40)]
            out[a, b] = mean(rows), 60, 0, rows
    return out


class BalanceTest(unittest.TestCase):
    def test_two_duels_in_a_row_swap_who_plays_better(self):
        seen = []

        class Spy(balance.Bot):
            def __init__(self, fight, unit, skill, *rest, **more):
                seen.append((unit.stats["class_id"], skill, unit.x))
                super().__init__(fight, unit, skill, *rest, **more)

        with mock.patch.object(balance, "Bot", Spy):
            for seed in (6, 7):
                balance.duel(("blade", "bow", 10, "rare", .75, seed, 1.0, None))
        skills = [{key: skill for key, skill, _ in seen[i:i + 2]} for i in (0, 2)]
        self.assertNotEqual(skills[0]["blade"], skills[0]["bow"])
        self.assertEqual(skills[0], {"blade": skills[1]["bow"], "bow": skills[1]["blade"]})
        self.assertNotEqual(seen[0][0], seen[2][0], "les deux changent aussi de côté")

    def test_duels_of_one_draw_count_once_in_the_margin(self):
        # Une seule classe gagne ou perd, contre tout le monde à la fois : quatre adversaires n'apportent pas quatre mesures.
        def score(a, b, n):
            good = float(n // 2 % 2)
            return good if a == "blade" else .5
        wide = balance.margin(table(score))
        self.assertAlmostEqual(wide, 196 * (.25 * 20 / 19) ** .5 / 20 ** .5, places=6)
        self.assertEqual(balance.margin(table(lambda a, b, n: .5)), 0)

    def test_tuning_draws_new_duels_and_averages_the_last_settings(self):
        asked = []

        def fake(pool, runs, human, classes=None, seed=0):
            asked.append((seed, {c: dict(v) for c, v in classes.items()}))
            return {10: table(lambda a, b, n: .6 if a == "blade" else .5)}

        out = StringIO()
        with mock.patch.object(balance, "duels", fake), redirect_stdout(out):
            balance.fit(None, 72, 1.0, rounds=6)
        self.assertEqual([seed for seed, _ in asked], [72 * i for i in range(6)])
        told = json.loads(out.getvalue().strip().splitlines()[-1])
        late = [classes["blade"]["dealt"] for _, classes in asked[4:]]     # réglages nés des essais 4 et 5 ; celui du sixième n'est plus essayé
        self.assertLess(told["blade"]["dealt"], asked[0][1]["blade"]["dealt"], "une classe qui gagne trop doit frapper moins")
        self.assertLessEqual(told["blade"]["dealt"], round(max(late), 2))
        self.assertGreater(told["bow"]["dealt"], asked[0][1]["bow"]["dealt"], "et une classe qui perd trop, davantage")


if __name__ == "__main__":
    unittest.main()
