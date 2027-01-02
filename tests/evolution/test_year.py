"""Des années entières de joueurs artificiels : tout doit pouvoir se gagner, et personne ne doit rester bloqué."""
import unittest
from unittest import mock

from tools.estate.world import Rules
from tools.evolution import check, simulate
from tools.evolution.simulate import EVERYTHING, PEOPLE, Life

DATA, RULES = check.load(), Rules.load()
OUTFITS, TITLES = ({row["id"]: row for row in rows} for rows in (DATA["outfits"]["records"], DATA["evolution"]["titles"]))
OTHER_VOIES = {"Kwang": "title_in_time", "Yin": "title_silence", "Voyageur": "title_last_corner"}
PEARL = "thirteenth_tide_pearl"


class Complete(Life):
    """Quelqu'un qui joue tous les jours et ne laisse rien de côté : aussi les chantiers, la barque, une piste, la couture et la mer."""

    def event(self):
        super().event()
        g, w, me = self.g, self.w, self.me
        if g.works.current():
            if g.works.current()["id"] not in g.works.goal:
                w.apply(g.works.open, 100)
            if (g.works.current()["id"], me) not in g.works.gifts:
                w.apply(g.works.give, me, g.works.current()["id"], RULES.economy["works"]["name_from_gold"])
        while w.now >= RULES.economy["feast"]["opens_day"] * 24 and g.feast.next_part(me):
            w.apply(g.feast.fit, me, g.feast.next_part(me)["id"])
        for uid, row in RULES.uniques.items():
            if self.day == row["open_day"] and not self.e.done(me, "trail"):
                w.apply(g.trails.announce, uid)
                for zone in row["trail_zone_ids"]:
                    w.apply(g.trails.follow, me, uid, zone)
                    w.now += RULES.rarities["rules"]["trail_step_min_h"] / 8      # la piste demande plusieurs jours : ici, seul compte le fait
                    g.trails.steps = {k: (n, -10 ** 6) for k, (n, _) in g.trails.steps.items()}
                w.now = (self.day - 1) * 24.0
        source = OUTFITS["outfit_lit_window"]["source"]
        if g.outfits.cannot_sew(me, "outfit_lit_window") is None:
            w.grant(me, 0, [(row["item_id"], row["qty"]) for row in source["items"]])
            w.apply(g.outfits.sew, me, "outfit_lit_window", source["gold"])
        if self.day in (320, 350):                 # deux marées de suite, trois donjons sans aide
            for door in ("dg_underways", "dg_memory_gallery", "dg_low_sluices"):
                self.finish(door, 1, True)
        if self.day == 300:
            w.apply(g.outfits.wear, me, "outfit_thousand", "inside")
            w.apply(g.outfits.fall, me), w.apply(g.outfits.lose, me, "outfit_thousand")

    def birth(self):
        """Une naissance tous les trente jours, chaque fois d'une autre famille : ce que l'élevage permet sans se presser, et sans hasard."""
        if self.day % 30 == 0 and self.spend("birth"):
            seen = self.e.done(self.me, "birth")
            new = [family for family in sorted(self.data["families"]) if family not in seen]
            if new:
                self.w.apply(self.e.fact, self.me, "birth", new[0])


def life(kind, seed=0, days=364, cls=Life, **more):
    with mock.patch.dict(PEOPLE, more):
        return cls(DATA, RULES, kind, seed).year(days)


def owned(one):
    return {outfit for _, outfit in one.g.outfits.owned}


class YearTest(unittest.TestCase):
    def test_everything_can_be_earned_in_one_year(self):
        for seed in range(2):
            one = life("complète", seed, cls=Complete, complète=(24, 1, 0, EVERYTHING | {"raid"}, 1, 1))
            self.assertEqual(owned(one), set(OUTFITS), "une tenue annoncée ne peut pas se gagner")
            missing = {t for t, row in TITLES.items() if not one.e.meets(one.me, row["source"])}
            self.assertEqual(missing, {title for voie, title in OTHER_VOIES.items() if voie != one.state.voie}, "seuls les titres des deux autres voies manquent")
            self.assertEqual((one.e.rank(one.me)["id"], len(one.e.done(one.me, "knot")), len(one.e.done(one.me, "patch")), one.e.level(one.me)), ("star", 13, 8, 24))
            self.assertTrue(all(any(row["looks"].values()) for row in one.g.outfits.page(one.me)), "une tenue gagnée sans aucune allure à porter")

    def test_the_second_year_opens_everything_but_the_first(self):
        """Qui arrive un an plus tard retrouve tout, sauf ce que la première année a gardé pour elle."""
        one = life("nouvelle venue", days=729, cls=Complete, **{"nouvelle venue": (24, 1, 365, EVERYTHING | {"raid"}, 1, 1)})
        self.assertEqual(set(OUTFITS) - owned(one), {o for o, row in OUTFITS.items() if row.get("first_year_only")})
        self.assertEqual(one.stuck, [])
        self.assertFalse(one.e.seen(one.me)["first_tide"])
        self.assertEqual({one.g.outfits.year(one.me, outfit) for outfit in owned(one)}, {2}, "l’année gagnée se lit sur la tenue")

    def test_nobody_is_ever_blocked(self):
        for kind, tries, mains in (("flâneuse", 3, 44), ("histoire seulement", 3, 44), ("régulière, arrivée au jour 200", 2, 44), ("passionnée", 1, 44)):
            for seed in range(tries):
                with self.subTest(kind, seed=seed):
                    one = life(kind, seed)
                    self.assertEqual(one.stuck, [])
                    self.assertEqual(sum(DATA["quests"][q]["mandatory"] for q in one.state.done), mains)
                    self.assertEqual(one.levels, sorted(one.levels), "un niveau ou une plaque a reculé")

    def test_a_machine_gets_a_body_and_no_story(self):
        one = life("robot de chasse")
        self.assertGreater(one.e.level(one.me), 15)
        self.assertEqual((one.e.rank(one.me)["id"], *(one.e.done(one.me, kind) for kind in ("feat", "knot", "patch")), owned(one), [t for t, row in TITLES.items() if one.e.meets(one.me, row["source"])]),
                         ("linen", frozenset(), frozenset(), frozenset(), set(), []))

    def test_who_was_there_from_the_start_shows(self):
        found = simulate.simulate(3, {k: PEOPLE[k] for k in ("régulière", "régulière, arrivée au jour 200")})
        old, new = found["régulière"], found["régulière, arrivée au jour 200"]
        self.assertLessEqual(abs(old["niveau"][-1] - new["niveau"][-1]), 2, "le niveau se rattrape")
        self.assertGreaterEqual(old["nœuds"], 2 * new["nœuds"], "l’ancienneté, non")
        self.assertGreater(old["tenues"], new["tenues"])


if __name__ == "__main__":
    unittest.main()
