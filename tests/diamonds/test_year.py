"""La simulation d'une année : elle passe par le vrai jeu, se rejoue à l'identique, et n'enrichit pas les robots."""
import unittest

from tools.diamonds.year import PEOPLE, Year, chance


class YearTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = Year(teams=6, seed=3).run(60)                     # `run` refuse un monde dont les comptes sont faux

    def test_it_can_be_played_again(self):
        self.assertEqual(Year(teams=6, seed=3).run(60).table(), self.y.table())

    def test_nobody_gives_more_than_a_word_a_day(self):
        for p in self.y.people:
            self.assertLessEqual(self.y.d.vows.record.get(p.id, (0,))[0], 60 + 3, p.kind)

    def test_everything_comes_from_words_kept(self):
        purse, vows = self.y.d.purse, self.y.d.vows
        self.assertGreater(len(vows.feats), 20)
        self.assertEqual({x["kind"] for x in purse.lots.values()}, {"earned"})
        self.assertEqual(sum(self.y.earned(p) for p in self.y.people), sum(row["count"] * len(row["lots"]) for row in vows.feats.values()))

    def test_the_chance_goes_through_what_was_measured(self):
        for success in ([60, 30], [90, 60], [14, 4]):
            self.assertAlmostEqual(chance(success, .95), success[0] / 100)
            self.assertAlmostEqual(chance(success, .75), success[1] / 100)
        self.assertTrue(0 < chance([0, 0], 1.0) < .05 < .9 < chance([100, 100], .5) < 1)

    def test_the_people_add_up(self):
        self.assertAlmostEqual(sum(share for share, *_ in PEOPLE.values()), 1)


if __name__ == "__main__":
    unittest.main()
