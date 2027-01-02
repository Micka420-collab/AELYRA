"""Où part un coup, où finit un élan."""
import math
import unittest

from tests.combat.test_combat import REF, armed, run, stage, striker


class RushTest(unittest.TestCase):
    def test_a_rush_covers_its_whole_way(self):
        rule = REF.combat["dodge"]
        for cls, ask, far in (("blade", lambda f, p: f.dodge(p.uid, 0, 1), rule["distance_m"]), ("blade", lambda f, p: f.cast(p.uid, "ab_sword_4", None, (0, 9)), 5)):
            f, p, _ = stage(cls, at=30)
            run(f, .1)
            self.assertEqual(ask(f, p), (True, "ok"))
            run(f, .6)
            self.assertAlmostEqual(math.hypot(p.x, p.y), far, 6)

    def test_a_knock_back_covers_its_whole_way(self):
        f, p, c = stage(at=2)
        armed(f, c, striker("push", .5, effects=[{"type": "knockback", "distance_m": 3}]))
        run(f, 1.5)
        self.assertAlmostEqual(p.x, -3, 6)


if __name__ == "__main__":
    unittest.main()
