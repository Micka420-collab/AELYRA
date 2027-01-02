"""Évolution visible, côté serveur : chaque règle, puis chaque façon de tricher."""
import unittest

from tests.estate.test_estate import A, B, C, RULES, Base
from tools.estate.expedition import Run
from tools.estate.game import COMMANDS
from tools.estate.world import Refused
from tools.evolution import check, rules as R
from tools.story.engine import State, World as Tale

DATA = check.load()
E, X, O = (RULES.raw[name] for name in ("evolution", "experience", "outfits"))
GAIN = {g["id"]: g["points"] for g in X["gains"]}
PLATE = {p["id"]: p for p in E["plates"]}
PLATES = list(PLATE)
FLOOR = {row["quest_id"]: row["points"] for row in X["lift"]}
FEAT = {f["id"]: f["source"] for f in E["feats"]}
TITLE = {t["id"]: t["source"] for t in E["titles"]}
OUTFIT = {o["id"]: o for o in O["records"]}
ELEVEN = E["rules"]["groups"]["eleven"]
RAID, SEWN = "dg_thousand_names", "outfit_lit_window"
VOTES = [row["id"] for row in RULES.raw["server_choices"]["records"]]
ISSUE = {option["outcome"]: row["id"] for row in RULES.raw["server_choices"]["records"] for option in row["options"]} | {row[k]: row["id"] for row in RULES.raw["server_choices"]["records"] for k in ("empty_outcome", "unready_outcome", "tie_outcome")}
GROW, TIDE = E["rules"]["grow_days"], E["knots"]["tide_days"]


class Body(Base):
    """Des personnes neuves : `Base` met tout le monde au niveau 20, ici chacun repart de rien."""

    def setUp(self):
        super().setUp()
        self.e, self.o = self.g.evolution, self.g.outfits
        self.w.levels.clear()

    def fact(self, kind, *what, who=A):
        for one in what:
            self.w.within(self.e.fact, who, kind, one)

    def won(self, dungeon, *members, gone=(), story=False, defeats=0, hours=1.0):
        """Un donjon vaincu, tel que `Expeditions.ended` le rend."""
        run = Run("d0", dungeon, members or (A,), story, self.w.now - hours, (), "silent_city")
        run.present, run.defeats = run.present - set(gone), defeats
        self.e.run(run)

    def day(self, n=1):
        self.w.advance(24 * n)

    def gained(self, kind, what, who=A):
        before = self.e.points_of(who)
        self.fact(kind, what, who=who)
        return self.e.points_of(who) - before

    def hunted(self, creature, times=1, who=A):
        before = self.e.points_of(who)
        for _ in range(times):
            self.e.creature(who, creature)
        return self.e.points_of(who) - before

    def climb(self, level, who=A, more=0):
        """Exactement les points de ce niveau, et quelques-uns de plus ou de moins."""
        self.w.apply(self.e._climb, who, R.needed(X, level) - self.e.points_of(who) + more)

    def grown(self, who=A, level=24):
        """Niveau atteint par le jeu, et toutes ses plaques entières."""
        self.climb(level, who)
        self.day(GROW * len(PLATES))

    def refused(self, action, *args, text=None):
        before = self.photo()
        with self.assertRaises(Refused) as caught:
            self.w.apply(action, *args)
        self.assertEqual(before, self.photo())
        if text:
            self.assertIn(text, str(caught.exception))


class PointsTest(Body):
    FACTS = {"main": ("quest", "q_first"), "side": ("quest", "q_explore"), "dungeon": ("dungeon", "dg_memory_gallery"), "raid": ("dungeon", RAID), "recited": ("recited", "dg_low_sluices"),
             "mission": ("mission", "m_warm_pipe"), "event": ("event", "e_03:64"), "crossing": ("crossing", "x1"), "ruin": ("ruin", "r1"), "recipe": ("recipe", "c1"), "birth": ("birth", "b1"), "trail": ("trail", "t1")}

    def test_every_gain_pays_what_the_table_says(self):
        self.assertEqual(set(self.FACTS) | {"creature"}, set(GAIN))
        again = {"dungeon": 60}
        later = {"dungeon": 60, "raid": 240, "mission": 40}
        for gain, fact in self.FACTS.items():
            with self.subTest(gain):
                self.assertEqual(self.gained(*fact), GAIN[gain])
                self.assertEqual(self.gained(*fact), again.get(gain, 0), "le même fait, le même jour")
        self.day(7)
        for gain, fact in self.FACTS.items():
            with self.subTest(gain):
                self.assertEqual(self.gained(*fact), later.get(gain, 0), "le même fait, une semaine plus tard")
        self.assertEqual(self.hunted("ash_guard", who=B), GAIN["creature"])

    def test_the_curve_opens_levels(self):
        for level in range(2, 25):
            self.climb(level, more=-1)
            self.assertEqual(self.e.level(A), level - 1)
            self.climb(level)
            self.assertEqual(self.e.level(A), level)
        self.assertEqual((self.gained("quest", "q_first"), self.e.level(A), self.e.points[A]), (0, 24, 52900), "le surplus ne se garde pas")

    def test_a_day_of_hunting_has_an_end(self):
        self.assertEqual(self.hunted("ash_guard", 130), 100)
        self.day()
        self.assertEqual(self.hunted("ash_guard", 130), 100)

    def test_a_beast_far_below_pays_nothing(self):
        level = RULES.creatures["ash_guard"]["level"]
        self.w.levels[A], self.w.levels[B] = level + 6, level + 7
        self.assertEqual((self.hunted("ash_guard"), self.hunted("ash_guard", who=B)), (1, 0))
        with self.assertRaises(Refused):
            self.e.creature(A, "rien")

    def test_dungeons_pay_three_times_a_day_but_a_first_victory_always(self):
        self.assertEqual([self.gained("dungeon", d) for d in ELEVEN[:5]], [120] * 5)
        self.assertEqual([self.gained("dungeon", d) for d in ELEVEN[:5]], [0] * 5)
        self.day()
        self.assertEqual([self.gained("dungeon", d) for d in ELEVEN[:5]], [60, 60, 60, 0, 0])
        self.assertEqual(self.gained("dungeon", ELEVEN[5]), 120)

    def test_a_dungeon_far_below_pays_only_once(self):
        easy, level = "dg_underways", self.g.expeditions.ref.dungeons["dg_underways"]["recommended_level"]
        self.w.levels[A], self.w.levels[B] = level + 7, level + 6
        self.assertEqual([self.gained("dungeon", easy) for _ in range(2)], [120, 0])
        self.assertEqual([self.gained("dungeon", easy, B) for _ in range(2)], [120, 60])

    def test_the_raid_pays_once_a_day(self):
        self.assertEqual([self.gained("dungeon", RAID) for _ in range(3)], [480, 0, 0])
        self.day()
        self.assertEqual([self.gained("dungeon", RAID) for _ in range(2)], [240, 0])
        self.assertEqual(self.gained("dungeon", "dg_memory_gallery"), 120, "le raid a sa propre limite")

    def test_three_missions_a_week_all_different(self):
        self.assertEqual([self.gained("mission", m) for m in ("m1", "m1", "m2", "m3", "m4")], [40, 0, 40, 40, 0])
        self.day(6)
        self.assertEqual(self.gained("mission", "m4"), 0)
        self.day(.999)
        self.assertEqual(self.gained("mission", "m4"), 0)
        self.day(.001)
        self.assertEqual([self.gained("mission", m) for m in ("m1", "m1")], [40, 0])

    def test_a_recited_dungeon_never_pays_after_a_real_victory(self):
        self.fact("dungeon", "dg_low_sluices")
        self.assertEqual(self.gained("recited", "dg_low_sluices"), 0)
        self.assertEqual(self.gained("recited", "dg_memory_gallery"), 60)
        self.assertEqual(self.gained("dungeon", "dg_memory_gallery"), 120, "le finir pour de vrai ensuite compte en entier")

    def test_the_story_carries(self):
        """Une quête principale porte au moins au niveau de la suivante, sans rien ajouter à qui est déjà plus haut."""
        for quest, floor in FLOOR.items():
            self.e.points.clear(), self.e.deeds.clear(), self.w.levels.clear(), self.e.opened.clear()
            self.fact("quest", quest)
            self.assertEqual(self.e.points[A], max(floor, GAIN["main"]), quest)
            self.w.levels[B] = 23
            self.assertEqual(self.gained("quest", quest, B), GAIN["main"], quest)
        self.assertGreater(max(FLOOR.values()), GAIN["main"])

    def test_a_level_given_by_the_server_counts(self):
        self.w.levels[A] = 20
        self.assertEqual(self.e.points_of(A), R.needed(X, 20))
        self.fact("quest", "q_first")
        self.assertEqual((self.e.points[A], self.e.level(A)), (R.needed(X, 20) + 300, 20))
        self.w.levels[B] = 30                                 # plus haut que l'année un : le serveur ne reprend rien
        self.fact("quest", "q_first", who=B)
        self.assertEqual((self.e.points[B], self.e.level(B), self.e.opened), (R.needed(X, 24), 30, {}))

    def test_nothing_ever_goes_down(self):
        self.grown(level=17)
        self.fact("dungeon", *ELEVEN)
        self.won("dg_oath_registry")
        before = self.e.seen(A)
        for _ in range(60):
            self.w.apply(self.g.hunt.fell, A)
        self.assertEqual(self.e.deeds[(A, "fall")], 60)
        self.assertEqual(self.e.seen(A), before)

    def test_only_known_facts_are_told(self):
        for kind, what in (("quest", "rien"), ("vote", "q_first"), ("ruin", "x"), ("crossing", ""), ("dungeon", "dg_underways"), ("fall", 1), ("rien", "q_first")):
            self.refused(self.e.tell, A, kind, what, text="Fait inconnu")
        self.e.tell(A, "quest", "q_first")
        self.assertEqual(self.e.points_of(A), 300)


class PlatesTest(Body):
    def test_one_plate_grows_at_a_time(self):
        self.climb(10)
        self.assertEqual(self.e.plates(A), (0, 0.0))
        self.day(3.5)
        self.assertEqual(self.e.plates(A), (0, .5))
        self.day(3.5)
        self.assertEqual(self.e.plates(A), (1, 0.0))
        self.day(14)
        self.assertEqual(self.e.plates(A), (3, None))
        self.day(30)
        self.climb(13)
        self.assertEqual(self.e.plates(A), (3, 0.0), "la suivante pousse depuis son ouverture, pas depuis la précédente")

    def test_plates_open_at_their_level(self):
        for plate in E["plates"]:
            self.climb(plate["level"], more=-1)
            before = len(self.e.opened.get(A, ()))
            self.climb(plate["level"])
            self.assertEqual((before, len(self.e.opened[A])), (PLATES.index(plate["id"]), PLATES.index(plate["id"]) + 1))
        self.assertEqual(self.e.whorls[A], next(iter(self.e.drawn)))

    def test_a_body_set_by_hand_has_its_plates(self):
        """Un personnage que le serveur crée au niveau 20 : ses plaques comptent depuis l'ouverture."""
        self.w.levels[A] = 20
        self.assertEqual(self.e.plates(A), (0, 0.0))
        self.day(GROW * 7)
        self.assertEqual((self.e.plates(A), self.e.tier(A)), ((7, None), "plate_ileane"))
        self.fact("quest", "q_first")
        self.assertNotIn(A, self.e.opened, "aucune plaque de plus sans niveau de plus")
        self.climb(22)
        self.assertEqual(self.e.opened[A], (0.0,) * 7 + (self.w.now,))

    def test_no_two_ninth_plates_are_alike(self):
        self.grown()
        first, plan = self.e.whorls[A], self.w.rng.at
        # Le tirage de B tombe d'abord sur le dessin de A : le serveur en tire un autre.
        fixed = type("Fixed", (), {"next": lambda _: (first + .5) / 2 ** 24})()
        self.w.rng.at = lambda label: fixed if label == "whorl|%s|0" % B else plan(label)
        self.addCleanup(lambda: self.w.rng.__dict__.pop("at", None))
        self.grown(B)
        self.assertNotEqual(self.e.whorls[B], first)
        self.assertEqual(self.e.drawn, {first: A, self.e.whorls[B]: B})
        self.assertLess(max(self.e.drawn), 2 ** 24)

    def test_the_ninth_plate_is_drawn_once(self):
        self.grown()
        mine = self.e.whorls[A]
        self.fact("quest", "q_first")
        self.assertEqual((self.e.whorls[A], len(self.e.drawn)), (mine, 1))

    def test_choosing_a_tier(self):
        self.no(A, "outfit.tier", "plate_orea", text="pas encore poussé")
        self.grown(level=10)
        self.no(A, "outfit.tier", "plate_cindre", text="pas encore poussé")
        self.no(A, "outfit.tier", "plate_rien", text="pas encore poussé")
        self.assertEqual((self.e.tier(A), self.e.seen(A)["stage"]), ("plate_ostrelle", "stage_worn"))
        self.do(A, "outfit.tier", "plate_orea")
        seen = self.e.seen(A)
        self.assertEqual((seen["tier"], list(seen["plates"]), seen["stage"], seen["level"]), ("plate_orea", ["plate_orea"], "stage_new", 10), "le niveau, lui, ne se cache pas")
        self.grown(level=13)
        self.assertEqual(self.e.tier(A), "plate_orea", "le choix tient quand une plaque de plus pousse")
        self.do(A, "outfit.tier", "plate_cindre")
        self.assertEqual(self.e.tier_on, {})
        self.grown(level=16)
        self.assertEqual(self.e.tier(A), "plate_vesperine", "montrer la plus haute, c’est montrer aussi les suivantes")

    def test_what_grows_is_seen_growing(self):
        self.climb(6)
        looks = []
        for _ in range(5):
            looks.append(self.e.seen(A)["plates"])
            self.day(3.5)
        buds = [row["id"] for row in E["rules"]["growth"]]
        self.assertEqual(looks, [{"plate_orea": buds[0]}, {"plate_orea": buds[1]}, {"plate_orea": buds[2], "plate_aumelin": buds[0]}, {"plate_orea": buds[2], "plate_aumelin": buds[1]}, {"plate_orea": buds[2], "plate_aumelin": buds[2]}])

    def test_the_drawing_follows_its_plate(self):
        self.climb(24)
        self.assertEqual(self.e.seen(A)["whorl"], self.e.whorls[A])
        self.do(A, "outfit.tier", "plate_halmyre")
        self.assertIsNone(self.e.seen(A)["whorl"], "une plaque que l’on ne montre pas ne laisse pas son dessin")


class ThreadTest(Body):
    def test_each_feat_has_its_proof(self):
        proofs = {
            "feat_first": lambda: self.won("dg_underways", A, B, defeats=1), "feat_five": lambda: [self.won(d, A, B, defeats=1) for d in ELEVEN[:5]],
            "feat_eleven": lambda: [self.won(d, A, B, defeats=1) for d in ELEVEN], "feat_unbroken": lambda: [self.won(d, A, B) for d in ELEVEN[:3]],
            "feat_alone": lambda: self.won("dg_underways", defeats=1), "feat_raid": lambda: self.won(RAID, A, B, C, *("c:p%d" % i for i in range(4)), defeats=1),
            **{f: (lambda d=s["ids"][0]: self.won(d, defeats=1)) for f, s in FEAT.items() if s["kind"] == "alone" and f != "feat_alone"},
            "feat_six": lambda: self.won(RAID, A, B, C, "c:d", "c:e", "c:f", defeats=1)}
        self.assertEqual(set(proofs), set(FEAT))
        for feat, prove in proofs.items():
            with self.subTest(feat):
                self.e.deeds.clear()
                self.assertNotIn(feat, self.e.done(A, "feat"))
                prove()
                self.assertIn(feat, self.e.done(A, "feat"))

    def test_almost_is_not_enough(self):
        for d in ELEVEN[:4]:
            self.won(d, A, B, defeats=1)
        self.won(ELEVEN[4], A, B, gone=[A])                   # partie avant la fin
        self.won(ELEVEN[5], story=True)                       # mode récit
        self.won(RAID, A, B, C, *("c:p%d" % i for i in range(4)), defeats=1)      # à sept
        self.assertEqual(self.e.done(A, "feat"), {"feat_first", "feat_raid"})
        self.assertEqual(self.e.done(A, "alone"), frozenset())
        self.assertEqual(self.e.done(A, "recited"), {ELEVEN[5]})
        self.assertIn(ELEVEN[4], self.e.done(B, "dungeon"))

    def test_the_raid_is_not_one_of_the_eleven(self):
        self.won(RAID, A, B, C, "c:d")
        self.assertEqual(self.e.done(A, "feat"), {"feat_raid", "feat_six"})

    def test_a_group_that_melts_away_is_still_a_group(self):
        self.won("dg_underways", A, B, C, gone=[B, C])
        self.assertEqual(self.e.done(A, "alone"), frozenset())

    def test_a_finished_dungeon_never_says_who_was_first(self):
        """C'est la stèle qui le dit, trois jours plus tard : `tests/estate/test_firsts.py`."""
        self.won("dg_underways", A, B)
        self.assertEqual([self.e.done(who, "first") for who in (A, B)], [frozenset()] * 2)
        self.assertFalse(self.e.meets(A, TITLE["title_first_in"]))

    def test_the_thread_lights_up_by_steps(self):
        seen = []
        for n, (feat, source) in enumerate(FEAT.items()):
            self.e.deeds.clear()
            wanted = list(FEAT.items())[:n]
            self.e.done, plain = (lambda who, kind, ids=frozenset(f for f, _ in wanted): ids if kind == "feat" else frozenset()), self.e.done
            seen.append(self.e.rank(A)["id"])
            self.e.done = plain
        want = {row["feats"]: row["id"] for row in E["ranks"]}
        self.assertEqual([seen[n] for n in want if n < 12], [want[n] for n in want if n < 12])
        self.assertEqual([seen[n - 1] for n in want if n], [r["id"] for r in E["ranks"][:-1]], "un exploit de moins, un rang de moins")


class SeaTest(Body):
    """« Pleine mer » : qui a fini sans aide le plus de donjons différents pendant la marée."""

    def tide(self):
        self.day(TIDE - self.w.now / 24 % TIDE)

    def test_the_most_doors_then_the_least_time(self):
        for d in ELEVEN[:3]:
            self.won(d, A, hours=2.0)
            self.won(d, B, hours=1.0)
            self.won(d, C, hours=3.0)
        self.won(ELEVEN[3], C, hours=3.0)
        self.assertIsNone(self.e.holder(), "la marée en cours n’a pas encore choisi")
        self.tide()
        self.assertEqual(self.e.holder(), C)
        for d in ELEVEN[:3]:
            self.won(d, A, hours=2.0)
            self.won(d, B, hours=1.0)
        self.won(ELEVEN[0], A, hours=.1)
        self.won(ELEVEN[0], A, hours=5.0)                     # le meilleur temps compte, pas le dernier
        self.won(ELEVEN[1], A, hours=.1)
        self.tide()
        self.assertEqual(self.e.winner(2), A, "0,1 + 0,1 + 2 heures, contre 3")
        for d, hours in zip(ELEVEN, (.1, .1, 2.0)):
            self.assertAlmostEqual(self.e.solo[(2, A)][d], hours)

    def test_two_doors_are_not_enough(self):
        for d in ELEVEN[:2]:
            self.won(d)
            self.won(d)
        self.won(ELEVEN[2], A, B)
        self.won(ELEVEN[3], story=True)
        self.tide()
        self.assertIsNone(self.e.holder())

    def test_the_title_passes_on(self):
        for d in ELEVEN[:3]:
            self.won(d)
        self.no(A, "title.wear", "title_high_sea_past", text="pas à toi")      # la marée n'est pas finie
        self.tide()
        self.assertTrue(self.e.seen(A)["high_sea"])
        self.do(A, "title.wear", "title_high_sea")
        self.no(B, "title.wear", "title_high_sea", text="pas à toi")
        self.no(B, "title.wear", "title_high_sea_past", text="pas à toi")
        self.assertEqual(self.e.title(A), "title_high_sea")
        self.tide()
        self.assertFalse(self.e.seen(A)["high_sea"])
        self.assertEqual(self.e.title(A), "title_high_sea_past", "qui a tenu la mer garde le souvenir")
        self.no(A, "title.wear", "title_high_sea", text="pas à toi")
        self.do(A, "title.wear", "title_high_sea_past")

    def test_the_daily_turn_engraves_and_forgets(self):
        for d in ELEVEN[:3]:
            self.won(d)
        self.won(ELEVEN[0], B)
        self.e.turn()
        self.assertEqual(self.e.crowns, {})
        self.tide()
        self.won(ELEVEN[0], C)
        for _ in range(2):
            self.e.turn()
            self.assertEqual((self.e.crowns, set(self.e.solo)), ({1: A}, {(2, C)}))
        self.assertEqual((self.e.holder(), self.e.done(A, "champion")), (A, {"1"}))
        self.tide()
        self.e.turn()
        self.assertEqual((self.e.crowns, self.e.holder(), self.e.done(C, "champion")), ({1: A, 2: ""}, None, frozenset()))

    def test_an_engraved_tide_never_changes(self):
        for d in ELEVEN[:3]:
            self.won(d)
        self.tide()
        self.e.turn()
        self.w.apply(self.w.assign, self.e.solo, (1, B), dict.fromkeys(ELEVEN, .1))
        self.e.turn()
        self.assertEqual(self.e.winner(1), A)


class KnotsTest(Body):
    def live(self, days=3, who=A, kind="ruin"):
        for _ in range(days):
            self.k = getattr(self, "k", 0) + 1
            self.fact(kind, "r%d" % self.k, who=who)
            self.day()

    def test_three_days_tie_a_knot(self):
        self.live(1)
        for _ in range(5):
            self.fact("ruin", "une")
            self.w.advance(1)
        self.live(1)
        self.assertEqual(self.e.knots, {}, "six fois le même jour, c’est un jour")
        self.live(1)
        self.assertEqual((self.e.knots, self.e.days, self.e.age(A)["id"]), ({A: (1,)}, {}, "age_first"))
        self.live(3)
        self.assertEqual(self.e.knots, {A: (1,)}, "un seul nœud par marée")

    def test_a_missed_tide_never_comes_back(self):
        self.live(2)
        self.assertEqual(self.e.page(A)["age"]["days"], 2)
        self.day(TIDE)
        self.assertEqual(self.e.page(A)["age"]["days"], 0)
        self.live(1)
        self.assertEqual(self.e.knots, {}, "les jours d’une marée ne passent pas à la suivante")
        self.live(2)
        self.assertEqual(self.e.knots, {A: (2,)})
        self.assertFalse(self.e.seen(A)["first_tide"])

    def test_waiting_or_hunting_is_not_living(self):
        for _ in range(10):
            self.hunted("ash_guard", 20)
            self.w.apply(self.g.hunt.fell, A)
            self.fact("recipe", "c%d" % self.w.now)
            self.day()
        self.assertEqual((self.e.knots, self.e.days, self.e.patches), ({}, {}, {}))

    def test_seniority_belongs_to_the_person(self):
        """Un second personnage du même compte porte les nœuds de la personne, et ne les fait pas venir plus vite."""
        self.g.trails.account = lambda who: "compte" if who in (A, B) else who
        for who in (A, B):
            self.fact("ruin", "r1", who=who)
        self.assertEqual(self.e.days, {"compte": (1, frozenset({0}))})
        self.day()
        self.live(2)
        self.assertEqual([self.e.seen(who)["knots"] for who in (A, B, C)], [1, 1, 0])

    def test_ages(self):
        want = {row["knots"]: row["id"] for row in E["ages"]}
        for n in range(27):
            self.e.knots[A] = tuple(range(1, n + 1))
            self.assertEqual(self.e.age(A)["id"], want[max(k for k in want if k <= n)])
            self.assertEqual(self.e.seen(A)["first_tide"], n > 0)


class PatchesTest(Body):
    def test_cities_in_the_order_of_the_journey(self):
        self.fact("ruin", "r0")                               # sans avoir bougé, on est au port
        for zone, patch in (("aumelin", "patch_aumelin"), ("cindre_wound", "patch_cindre"), ("cindre", "patch_cindre"), ("suture_border", None), ("silent_city", "patch_tessane")):
            self.g.truces.enter(A, zone, confirmed=True)
            before = self.e.patches.get(A, ())
            self.fact("mission", "m1")
            self.assertEqual([p for p in self.e.patches[A] if p not in before], [patch] if patch and patch not in before else [])
        self.assertEqual(self.e.patches[A], ("patch_orea", "patch_aumelin", "patch_cindre", "patch_tessane"))

    def test_walking_through_sews_nothing(self):
        for zone in ("aumelin", "ostrelle", "vesperine"):
            self.g.truces.enter(A, zone)
            self.hunted("ash_guard")
            self.fact("recipe", zone)
        self.assertEqual(self.e.patches, {})

    def test_ileane_is_reached_by_its_quest(self):
        self.fact("quest", "q_council")
        self.assertEqual(self.e.patches[A], ("patch_orea", "patch_ileane"))

    def test_every_zone_of_a_city_counts(self):
        for row in E["patches"]["records"]:
            for zone in row["source"]["ids"] if row["source"]["kind"] == "city" else ():
                self.e.patches.clear()
                self.g.truces.enter(A, zone, confirmed=True)
                self.fact("ruin", "r")
                self.assertEqual(self.e.patches[A], (row["id"],), zone)


class TitlesTest(Body):
    def test_every_title_must_be_earned(self):
        """Refusé la veille, accepté dès que la preuve est complète."""
        many = lambda kind, n: [self.fact(kind, "%s%d" % (kind, i)) for i in range(n)]
        every = {**{f: s for f, s in FEAT.items()}}
        feat = lambda f: many_feats(f)

        def many_feats(f):
            s = every[f]
            for d in (ELEVEN if s["ids"] == "eleven" else s["ids"])[:s["count"]]:
                self.fact(s["kind"], d)
        for title, source in TITLE.items():
            with self.subTest(title):
                self.e.deeds.clear(), self.e.knots.clear(), self.e.patches.clear(), self.e.solo.clear(), self.e.title_on.clear()
                self.no(A, "title.wear", title, text="pas à toi")
                kind, ids, count = source["kind"], source["ids"], source["count"]
                if kind == "feat":
                    for f in list(FEAT) if ids == "all" else ids:
                        feat(f)
                elif kind == "plate":
                    self.grown()
                elif kind in ("holder", "champion"):
                    self.e.solo[(self.e.tide(), A)] = dict.fromkeys(ELEVEN, 1.0)
                    self.day(TIDE)
                elif kind == "knot":
                    self.e.knots[A] = tuple(range(1, count + 1))
                elif kind == "patch":
                    self.e.patches[A] = tuple(p["id"] for p in E["patches"]["records"])
                elif kind == "fall":
                    self.fact(kind, count)
                elif ids == "all":
                    many(kind, count)
                else:
                    self.fact(kind, *ids)
                self.do(A, "title.wear", title)
                self.assertEqual(self.e.seen(A)["title"], title)
                self.do(A, "title.wear", None)
                self.assertIsNone(self.e.seen(A)["title"])
        self.no(A, "title.wear", "title_rien", text="pas à toi")

    def test_what_may_be_hidden(self):
        self.w.levels[B] = 1
        self.guild(B)
        self.fact("quest", "q_doors")
        self.do(A, "title.wear", "title_knocks")
        self.e.knots[A] = (1, 2, 3)
        shown = self.e.seen(A)
        self.assertEqual((shown["title"], shown["age"], shown["knots"], shown["first_tide"], shown["guild"]), ("title_knocks", "age_three", 3, True, "Les Marées"))
        for field in E["rules"]["may_hide"]:
            self.do(A, "look.show", field, False)
        blank = self.e.seen(A)
        self.assertEqual((blank["title"], blank["age"], blank["knots"], blank["first_tide"], blank["guild"]), (None, None, 0, False, None))
        self.assertEqual({k: v for k, v in blank.items() if k not in ("title", "age", "knots", "first_tide", "guild")}, {k: v for k, v in shown.items() if k not in ("title", "age", "knots", "first_tide", "guild")})
        for field in E["rules"]["may_hide"]:
            self.do(A, "look.show", field, True)
        self.assertEqual((self.e.seen(A), self.e.hidden), (shown, {}))
        for field in (*E["rules"]["always_seen"], "rien"):
            self.no(A, "look.show", field, False, text="se voit toujours")


class ShownTest(Body):
    PUBLIC = {"name", "level", "rank", "tier", "stage", "plates", "notches", "whorl", "patches", "high_sea", "outfit", "look", "year", "stitches", "title", "guild", "age", "knots", "first_tide"}

    def test_others_see_this_and_nothing_more(self):
        self.assertEqual(self.e.seen(A), {"name": "ana", "level": 1, "rank": "linen", "tier": None, "stage": "stage_new", "plates": {}, "notches": 0, "whorl": None, "patches": (), "high_sea": False,
                                          "outfit": None, "look": None, "year": None, "stitches": 0, "title": None, "guild": None, "age": "age_shore", "knots": 0, "first_tide": False})
        self.assertEqual(set(self.e.seen(A)), self.PUBLIC)

    def test_gold_place_and_progress_stay_private(self):
        self.grown(level=11)
        before = self.e.seen(A)
        self.w.grant(A, 5000, [("living_fiber", 9)])
        self.g.truces.enter(A, "aumelin")
        self.hunted("song_eater" if "song_eater" in RULES.creatures else "ash_guard", 5)
        self.fact("recipe", "c1")
        self.fact("vote", VOTES[0])
        self.assertEqual({**self.e.seen(A), "outfit": None}, {**before, "outfit": None})

    def test_the_page_says_what_is_missing(self):
        page = self.e.page(A)
        self.assertEqual((page["level"], page["points"], page["rank"], page["hidden"]), (1, {"have": 0, "need": 100}, {"id": "linen", "have": 0, "next": {"id": "copper", "need": 2}}, []))
        self.assertEqual(page["age"], {"id": "age_shore", "have": 0, "next": {"id": "age_first", "need": 1}, "tied": False, "days": 0, "days_needed": 3, "ends_at": 28 * 24})
        self.assertEqual({(t["reached"], t["worn"], t["share"], t["ends_at"]) for t in page["tiers"]}, {(False, False, 0, None)})
        self.climb(10, B)
        self.day(1.75)
        self.assertEqual([(t["share"], t["ends_at"]) for t in self.e.page(B)["tiers"][:4]], [(.25, 7 * 24.0), (0, 14 * 24.0), (0, 21 * 24.0), (0, None)], "les autres attendent leur tour")
        self.assertEqual(([f["id"] for f in page["feats"]], [t["id"] for t in page["titles"]], [t["id"] for t in page["tiers"]]), (list(FEAT), list(TITLE), PLATES))
        self.climb(6, more=50)
        self.day(8.75)
        self.fact("dungeon", *ELEVEN[:6])
        self.do(A, "title.wear", "title_low_ceiling")
        self.do(A, "look.show", "guild", False)
        page = self.e.page(A)
        self.assertEqual(page["points"], {"have": 50 + 6 * 120, "need": 1100})
        self.assertEqual([(t["reached"], t["worn"], t["share"], t["ends_at"]) for t in page["tiers"][:3]], [(True, False, 1, None), (True, True, .25, 15.75 * 24), (False, False, 0, None)])
        self.assertEqual([(f["have"], f["need"], f["reached"]) for f in page["feats"][:3]], [(1, 1, True), (5, 5, True), (6, 11, False)])
        self.assertEqual(page["rank"], {"id": "copper", "have": 2, "next": {"id": "amber", "need": 4}})
        self.assertEqual([t["id"] for t in page["titles"] if t["worn"]], ["title_low_ceiling"])
        self.assertEqual([t["id"] for t in page["titles"] if t["owned"]], ["title_low_ceiling", "title_creaking_step"])
        self.assertEqual((page["age"]["days"], page["hidden"]), (1, ["guild"]))

    def test_the_page_at_the_end_of_the_road(self):
        self.grown()
        self.e.knots[A] = tuple(range(1, 27))
        self.fact("dungeon", *ELEVEN, RAID), self.fact("alone", *ELEVEN), self.fact("unbroken", *ELEVEN), self.fact("six", RAID)
        page = self.e.page(A)
        self.assertEqual((page["points"], page["rank"], page["age"]["next"]), (None, {"id": "star", "have": 12, "next": None}, None))
        self.assertTrue(all(t["share"] == 1 for t in page["tiers"]))
        self.assertEqual(self.e.seen(A)["notches"], 8, "une encoche par Titan : la neuvième plaque n’est à aucun")

    def test_small_scenes_play_once(self):
        self.assertEqual(self.e.moments(A), ([], (0, 0, 0)))
        self.climb(6)
        self.day(7)
        self.assertEqual(self.e.moments(A), (["moment_plate"], (1, 0, 0)))
        self.day(7)
        self.fact("dungeon", *ELEVEN[:5])
        self.e.knots[A] = (1,)
        scenes, now = self.e.moments(A)
        self.assertEqual((scenes, now), (["moment_plate", "moment_thread", "moment_knot"], (2, 1, 1)), "deux plaques d’un coup, une seule scène")
        self.assertEqual(self.e.moments(A)[0], scenes, "une scène interrompue se rejoue")
        self.e.witness(A, now)
        self.assertEqual(self.e.moments(A)[0], [])
        self.e.knots[A] = (1, 2)
        self.assertEqual(self.e.moments(A), (["moment_knot"], (2, 1, 2)))
        self.e.witness(A, (2, 0, 2))
        self.assertEqual(self.e.moments(A)[0], ["moment_thread"])
        self.e.witness(A, (7, 1, 2))
        self.grown(level=22)
        self.assertEqual(self.e.moments(A), (["moment_plate"], (8, 1, 2)))
        self.e.witness(A, (2, 1, 2))
        self.grown()
        self.assertEqual(self.e.moments(A)[0], ["moment_plate", "moment_own"], "la neuvième a sa propre scène")
        self.e.witness(A, (8, 1, 2))
        self.assertEqual(self.e.moments(A)[0], ["moment_own"])
        self.e.witness(A, self.e.moments(A)[1])
        self.assertEqual(self.e.moments(A)[0], [])
        self.assertEqual({"moment_plate", "moment_own", "moment_thread", "moment_knot"}, {m["id"] for m in E["moments"]})


class OutfitsTest(Body):
    def own(self, outfit, who=A):
        source = OUTFIT[outfit]["source"]
        self.fact(source["kind"], *(VOTES if source["ids"] == "all" else source["ids"][:source["count"]]), who=who)
        self.assertIn((who, outfit), self.o.owned)

    def coat(self, *flags, who=A):
        """Le manteau de l'année un, et un choix qui en ouvre une allure."""
        self.own("outfit_year_one_coat", who)
        self.o.story = lambda _: (State("Kwang", flags=frozenset(flags or ("coat_out",))), Tale())

    def row(self, outfit, who=A):
        return next(r for r in self.o.page(who) if r["id"] == outfit)

    def test_given_when_the_proof_is_complete(self):
        for n, day in enumerate((64, 64, 65, 66)):
            self.fact("event", "e_03:%d" % day)
            self.assertEqual((A, "outfit_thirteen") in self.o.owned, n == 3)
        first = self.o.owned[(A, "outfit_thirteen")]
        self.day()
        self.fact("event", "e_03:67")
        self.assertEqual(self.o.owned[(A, "outfit_thirteen")], first, "gagnée une fois")
        self.fact("event", "e_04:90", "e_04:91", "e_05:120")
        self.assertEqual([o for _, o in self.o.owned], ["outfit_thirteen"], "les jours de deux fêtes ne s’ajoutent pas")

    def test_the_first_year_closes(self):
        for outfit, row in OUTFIT.items():
            self.w.now = 365 * 24.0 - .01
            self.assertFalse(self.o.closed(outfit))
            self.w.now = 365 * 24.0
            self.assertEqual(self.o.closed(outfit), bool(row.get("first_year_only")), outfit)
        self.fact("vote", *VOTES)
        self.fact("work", *("w%d" % i for i in range(6)))
        self.assertEqual(self.o.owned, {})
        self.assertTrue(self.row("outfit_storm_night")["closed"])
        self.w.apply(self.w.assign, self.o.owned, (A, "outfit_storm_night"), 0.0)
        self.assertFalse(self.row("outfit_storm_night")["closed"], "qui l’a gagnée à temps la garde")
        self.own("outfit_year_one_coat")
        self.assertEqual(self.row("outfit_year_one_coat")["year"], 2, "l’année où on l’a gagnée se lit dessus")

    def test_wearing(self):
        self.no(A, "outfit.wear", "outfit_rien", "out", text="inconnue")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="pas encore à toi")
        self.coat()
        self.no(B, "outfit.wear", "outfit_year_one_coat", "out", text="pas encore à toi")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "ailleurs", text="Allure inconnue")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "in", text="suit un autre choix que le tien")
        self.assertIn("outfit_year_one_coat", self.o.fresh[A])
        self.do(A, "outfit.wear", "outfit_year_one_coat", "out")
        self.assertEqual((self.o.worn(A), self.o.worn(B), self.o.fresh), ("outfit_year_one_coat", None, {}))
        self.assertEqual({k: self.e.seen(A)[k] for k in ("outfit", "look", "year", "stitches")}, {"outfit": "outfit_year_one_coat", "look": "out", "year": 1, "stitches": 0})
        self.do(A, "outfit.remove")
        self.assertIsNone(self.e.seen(A)["outfit"])
        self.no(A, "outfit.remove", text="ne portes aucune tenue")

    def test_every_look_follows_the_story(self):
        """Chaque allure s'ouvre sur son choix, et sur aucun autre."""
        for outfit, row in OUTFIT.items():
            for look in row["looks"]:
                when = look.get("when") or {}
                flags, outcome = frozenset(when.get("flag", ())), when.get("outcome", ())
                self.o.story = lambda _: (State("Yin", flags=flags), Tale(52, tuple((ISSUE[o], o) for o in outcome)))
                opened = {k for k, v in self.row(outfit)["looks"].items() if v}
                self.assertEqual(opened, {look["id"]}, outfit)
                self.o.story = lambda _: (State("Yin"), Tale(52))
                self.assertEqual(self.row(outfit)["looks"][look["id"]], not when, outfit)
        self.own("outfit_address")
        self.no(A, "outfit.wear", "outfit_address", "cindre", text="Avoir une adresse à Cindre.")

    def test_no_changing_clothes_in_a_fight(self):
        self.coat()
        self.g.truces.struck(A, None)
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="combat")
        self.w.advance(O["rules"]["calm_s"] / 3600)
        self.do(A, "outfit.wear", "outfit_year_one_coat", "out")
        self.g.truces.struck(None, A)
        self.no(A, "outfit.remove", text="combat")             # la ranger juste avant de tomber serait trop facile

    def test_falling_leaves_it_behind(self):
        self.assertIsNone(self.o.fall(A), "sans tenue, rien ne tombe")
        self.coat()
        self.own("outfit_first_watch")
        self.do(A, "outfit.wear", "outfit_year_one_coat", "out")
        self.assertEqual(self.o.fall(A), "outfit_year_one_coat")
        self.assertEqual((self.o.worn(A), self.o.trouble), (None, {(A, "outfit_year_one_coat"): "fallen"}), "celles de l’armoire restent à l’abri")
        self.assertIsNone(self.o.fall(A), "tomber deux fois ne laisse rien de plus")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="baluchon")
        self.no(A, "outfit.mend", "outfit_year_one_coat", 160, text="rien à recoudre")
        self.assertFalse(self.o.recover(B, "outfit_year_one_coat"), "le baluchon d’un autre ne rend rien")
        self.assertEqual(self.row("outfit_year_one_coat")["state"], "fallen")
        self.assertTrue(self.o.recover(A, "outfit_year_one_coat"))
        self.assertEqual((self.o.worn(A), self.o.trouble), (None, {}), "elle revient dans l’armoire, sans être remise d’office")
        self.assertFalse(self.o.recover(A, "outfit_year_one_coat"))
        self.assertIs(self.o.lose(A, "outfit_year_one_coat"), False, "un baluchon déjà rendu ne se perd plus")
        self.assertNotIn((A, "outfit_lost"), self.e.deeds)
        self.do(A, "outfit.wear", "outfit_year_one_coat", "out")

    def lost(self, outfit="outfit_year_one_coat", look="out"):
        self.do(A, "outfit.wear", outfit, look)
        self.o.fall(A)
        self.assertTrue(self.o.lose(A, outfit))

    def test_lost_then_sewn_again(self):
        self.coat()
        self.lost()
        self.assertEqual(self.e.deeds[(A, "outfit_lost")], {"outfit_year_one_coat"})
        self.assertFalse(self.o.lose(A, "outfit_year_one_coat"))
        self.assertFalse(self.o.recover(A, "outfit_year_one_coat"), "perdue, c’est perdu : le baluchon n’existe plus")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="Faufiline peut la recoudre")
        self.assertEqual(self.row("outfit_year_one_coat")["mend"], {"gold": 160, "days": 5, "refusal": None})
        for price in (0, 159, 161, -160):
            self.no(A, "outfit.mend", "outfit_year_one_coat", price, text="plus le prix")
        self.g.truces.enter(A, "aumelin")
        self.no(A, "outfit.mend", "outfit_year_one_coat", 160, text="port d’Oréa")
        self.assertEqual(self.row("outfit_year_one_coat")["mend"]["refusal"], "Faufiline coud au port d’Oréa")
        self.g.truces.enter(A, "orea_quay")
        self.g.expeditions.inside[A] = "d1"
        self.no(A, "outfit.mend", "outfit_year_one_coat", 160, text="port d’Oréa")
        del self.g.expeditions.inside[A]
        gold, burned = self.w.gold[A], self.w.burned
        self.do(A, "outfit.mend", "outfit_year_one_coat", 160)
        self.assertEqual((gold - self.w.gold[A], self.w.burned - burned), (160, 160), "l’or quitte le jeu")
        self.no(A, "outfit.mend", "outfit_year_one_coat", 160, text="rien à recoudre")
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="pas fini")
        row = self.row("outfit_year_one_coat")
        self.assertEqual((row["state"], row["until"], row["mend"]), ("sewing", 5 * 24.0, None))
        self.day(4.99)
        self.no(A, "outfit.wear", "outfit_year_one_coat", "out", text="pas fini")
        self.day(.01)
        self.do(A, "outfit.wear", "outfit_year_one_coat", "out")
        self.assertEqual((self.e.seen(A)["stitches"], self.row("outfit_year_one_coat")["state"]), (1, None))

    def test_the_price_of_a_stitch_follows_rarity(self):
        self.o.story = lambda _: (State("Kwang", flags=frozenset({"relay_watch"})), Tale(52, ((VOTES[0], "district_saved"),)))
        for outfit, look, gold, days in (("outfit_storm_night", "saved", 40, 2), ("outfit_first_watch", "door", 80, 3)):
            self.own(outfit)
            self.lost(outfit, look)
            self.do(A, "outfit.mend", outfit, gold)
            self.assertEqual(self.o.trouble[(A, outfit)], self.w.now + days * 24)

    def test_stitches_are_counted_up_to_five(self):
        self.coat()
        for n in range(1, 8):
            self.lost()
            self.do(A, "outfit.mend", "outfit_year_one_coat", 160)
            self.day(5)
            self.assertEqual(self.o.stitches(A, "outfit_year_one_coat"), min(n, 5))

    def test_no_gold_no_thread(self):
        self.coat()
        self.lost()
        self.w.apply(self.w.pay, A, None, self.w.gold[A] - 159, "essai")
        self.no(A, "outfit.mend", "outfit_year_one_coat", 160, text="insuffisant")

    def test_sewing_the_window(self):
        source = OUTFIT[SEWN]["source"]
        pay = lambda gold=source["gold"]: (A, "outfit.sew", SEWN, gold)
        self.no(A, "outfit.sew", "outfit_thirteen", 200, text="elle se gagne")
        self.no(A, "outfit.sew", "outfit_rien", 200, text="elle se gagne")
        self.no(*pay(), text="Termine d’abord")
        self.assertEqual(self.row(SEWN)["sew"]["refusal"], "Termine d’abord « %s »" % self.e.quests[source["quest"]]["title"])
        self.fact("quest", source["quest"])
        self.no(*pay(), text="Il manque")
        self.g.world.born["thirteenth_tide_pearl"] = self.g.tides.found = 0
        self.give(A, *((row["item_id"], row["qty"]) for row in source["items"][1:]), ("thirteenth_tide_pearl", 12))
        self.no(*pay(), text="Il manque")
        self.give(A, ("thirteenth_tide_pearl", 1))
        self.no(*pay(199), text="plus le prix")
        self.g.truces.enter(A, "cindre")
        self.no(*pay(), text="port d’Oréa")
        self.g.truces.enter(A, "orea_quay")
        row = self.row(SEWN)
        self.assertEqual((row["sew"], row["have"], row["need"]), ({"gold": 200, "items": source["items"], "refusal": None}, 0, 1))
        gold = self.w.gold[A]
        self.do(*pay())
        self.assertEqual((gold - self.w.gold[A], [self.w.count(A, row["item_id"]) for row in source["items"]]), (200, [0, 0, 0]))
        row = self.row(SEWN)
        self.assertEqual((row["sew"], row["have"], row["need"]), (None, 1, 1))
        self.no(*pay(), text="déjà dans ton armoire")
        self.do(A, "outfit.wear", SEWN, "street")

    def test_opening_the_wardrobe(self):
        self.no(A, "outfit.open", "outfit_first_watch", text="pas encore à toi")
        self.own("outfit_first_watch")
        self.own("outfit_year_one_coat")
        self.assertTrue(self.row("outfit_first_watch")["fresh"])
        self.do(A, "outfit.open", "outfit_first_watch")
        self.assertEqual((self.row("outfit_first_watch")["fresh"], self.row("outfit_year_one_coat")["fresh"]), (False, True))

    def test_the_wardrobe_page(self):
        page = {r["id"]: r for r in self.o.page(A)}
        self.assertEqual(list(page), list(OUTFIT))
        self.assertEqual({o for o, r in page.items() if r["known"]}, set(), "au premier jour, l’armoire ne dévoile rien")
        for day, week in ((34, 5), (1, 6)):
            self.day(day)
            self.assertEqual({r["id"] for r in self.o.page(A) if r["known"]}, {o for o, r in OUTFIT.items() if r["opens_week"] <= week})
        self.fact("dungeon", *ELEVEN[:7])
        self.fact("dungeon", RAID)
        row = self.row("outfit_twelve")
        self.assertEqual((row["have"], row["need"], row["owned"], row["ends_at"], row["year"]), (8, 12, False, None, None))
        self.assertEqual((self.row("outfit_wall")["ends_at"], self.row("outfit_wall")["closed"]), (365 * 24, False))
        self.fact("work", *("w%d" % i for i in range(6)))
        self.assertIsNone(self.row("outfit_wall")["ends_at"], "une fois gagnée, plus rien ne presse")
        row = self.row("outfit_thousand")
        self.assertEqual((row["owned"], row["known"], row["have"], row["need"], row["year"], row["worn"]), (True, True, 1, 1, 1, None), "une tenue gagnée se montre, même avant sa semaine")
        self.do(A, "outfit.wear", "outfit_thousand", "inside")
        self.assertEqual({r["id"]: r["worn"] for r in self.o.page(A) if r["worn"]}, {"outfit_thousand": "inside"})


class CheatTest(Body):
    def test_a_client_asks_for_eight_things_and_no_more(self):
        """Aucune demande ne donne des points, un exploit, une plaque ou une tenue : tout le reste est constaté par le serveur."""
        self.assertEqual({method for part, method, _ in COMMANDS.values() if part in ("evolution", "outfits")}, {"wear_tier", "wear_title", "show", "wear", "remove", "open", "sew", "mend"})
        for command in ("evolution.fact", "evolution.tell", "outfit.recover", "outfit.fall", "outfit.lose", "level.set"):
            self.no(A, command, "quest", "q_first", text="Action inconnue")

    def test_an_outfit_is_not_a_thing(self):
        """Rien à vendre, à donner, à ranger ni à voler : une tenue n'est pas un objet."""
        self.fact("quest", "q_star_skin")
        gid = self.guild()
        for outfit in OUTFIT:
            self.assertNotIn(outfit, RULES.items)
        for command, *args in (("market.sell_item", "outfit_year_one_coat", 1, 100), ("guild.deposit_item", "outfit_year_one_coat", 1), ("estate.furnish", "e0", "main", [["outfit_year_one_coat", 0, 0, 0]])):
            self.no(A, command, *args)
        self.assertEqual(self.w.count("g:" + gid, "outfit_year_one_coat"), 0)

    def test_the_same_request_counts_once(self):
        recipe = min(RULES.recipes.values(), key=lambda r: (r["min_skill"], RULES.items[r["output_item"]]["min_level"], r["id"]))
        self.w.levels[A] = 20
        self.give(A, *((row["item_id"], row["qty"] * 3) for row in recipe["inputs"]))
        before = self.e.points_of(A)
        for _ in range(3):
            self.g.do("0:encore", A, "craft.make", recipe["id"], 1)
        self.assertEqual(self.e.points_of(A) - before, GAIN["recipe"])
        self.do(A, "craft.make", recipe["id"], 1)
        self.assertEqual(self.e.points_of(A) - before, GAIN["recipe"], "une recette déjà réussie n’apprend plus rien")

    def test_a_reward_that_fails_leaves_nothing(self):
        """La récompense d'un groupe passe en entier, ou pas du tout."""
        heard = self.e.heard

        def broken(who, kind):
            heard(who, kind)
            if who == B:
                raise Refused("panne")
        self.e.heard = broken
        before = self.photo()
        with self.assertRaises(Refused):
            self.won("dg_underways", A, B)
        self.assertEqual(before, self.photo())
        self.e.heard = heard
        self.won("dg_underways", A, B)
        self.assertEqual(self.e.done(A, "dungeon"), {"dg_underways"})

    def test_a_fall_that_fails_leaves_the_outfit_on(self):
        self.fact("dungeon", RAID)
        self.do(A, "outfit.wear", "outfit_thousand", "inside")

        def bundle():
            self.o.fall(A)
            raise Refused("panne")
        self.refused(bundle, text="panne")
        self.assertEqual(self.o.worn(A), "outfit_thousand")

    def test_the_server_sees_every_kind_of_fact(self):
        """Chaque sorte de fait que citent les tables est vraiment constatée par le serveur, avec les identifiants des tables."""
        self.w.levels.update({A: 20, B: 20})
        g, w = self.g, self.w
        for kind, table in (("quest", "quests"), ("vote", "server_choices"), ("ruin", "ruins"), ("crossing", "crossings")):
            self.e.tell(A, kind, RULES.raw[table]["records"][0]["id"])
        w.apply(g.missions.finish, A, RULES.raw["missions"]["records"][0]["id"], 4)
        w.apply(g.wardrobe.attended, A, "e_13")
        recipe = min(RULES.recipes.values(), key=lambda r: (r["min_skill"], r["id"]))
        self.give(A, *((row["item_id"], row["qty"]) for row in recipe["inputs"]))
        self.do(A, "craft.make", recipe["id"], 1)
        self.w.advance(self.do(A, "animal.breed", *(a.id for a in self.couple()[1:])) - self.w.now)
        self.do(A, "animal.birth", next(i for i, a in self.h.animals.items() if a.pregnancy))
        w.apply(g.works.open, 100)
        self.do(A, "works.give", g.works.current()["id"], RULES.economy["works"]["name_from_gold"])
        uid, row = next(iter(RULES.uniques.items()))
        w.now = max(w.now, (row["open_day"] - 1) * 24.0)
        w.apply(g.trails.announce, uid)
        for zone in row["trail_zone_ids"]:
            w.apply(g.trails.follow, A, uid, zone)
            w.advance(RULES.rarities["rules"]["trail_step_min_h"])
        w.now = max(w.now, RULES.economy["feast"]["opens_day"] * 24.0)
        while g.feast.next_part(A):
            self.do(A, "feast.fit", g.feast.next_part(A)["id"])
        self.won("dg_underways"), self.won("dg_memory_gallery", story=True), self.won(RAID, A, B, C, "c:d")
        stones = g.expeditions.firsts
        w.apply(stones.record, Run("d1", "dg_underways", (A,), False, w.now - 1, (), "silent_city"), w.now, {A: "blade"})
        w.advance(stones.r["dry_h"])
        self.assertEqual(stones.dry(), ["dg_underways"])
        w.apply(g.hunt.fell, A)
        self.do(A, "outfit.wear", "outfit_thousand", "inside")
        self.o.fall(A), self.o.lose(A, "outfit_thousand")
        known = check.facts(DATA)
        derived = {"feat", "plate", "patch", "knot", "holder", "champion"}
        self.assertEqual({kind for who, kind in self.e.deeds if who == A}, set(known) - derived)
        for (who, kind), done in self.e.deeds.items():
            if known[kind] is not None:
                self.assertLessEqual({one.partition(":")[0] for one in done}, known[kind], kind)
        used = {row["source"]["kind"] for row in (*E["feats"], *E["titles"], *O["records"])} - {"sewn"}
        self.assertLessEqual(used, set(known), "une tenue ou un titre attend un fait que rien ne constate")

    def test_the_real_dungeon_run_fits(self):
        """Les champs que lit `run` existent sur une vraie expédition, sauf les défaites, que le fil du combat ajoute."""
        self.assertLessEqual({"dungeon", "members", "present", "story", "at"}, set(Run("d", "dg_underways", (A,), False, 0.0, (), "z").__dict__))
        self.assertEqual((self.g.expeditions.ended, self.g.hunt.beaten), (self.e.run, self.e.creature))


if __name__ == "__main__":
    unittest.main()
