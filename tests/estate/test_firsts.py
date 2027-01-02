"""Portes des donjons, présage, premières victoires : la gravure, l'égalité, l'héritage et ce que chacun reçoit."""
import unittest

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import REF, Rare
from tools.combat.bots import make
from tools.estate.world import Refused

D, E, F = "c:dan", "c:eve", "c:fay"
HOUSE, REGISTRY = "dg_absent_house", "dg_oath_registry"
RELIC, TITLE = "first_absent_house", "title_first_in"
MINUTE = 1 / 60


class FirstTest(Rare):
    def setUp(self):
        super().setUp()
        self.f = self.x.firsts
        self.classes = {A: "blade", B: "staff", C: "bow", D: "axe", E: "staff", F: "necromancer"}
        for who in (D, E, F):
            self.w.levels[who] = 20
            self.w.grant(who, 20000)
            self.w.apply(self.g.hunt.served, who)
        self.x.sheet = lambda who: make(REF, self.classes[who], 14, "rare")
        for who in self.classes:
            self.g.truces.enter(who, REF.dungeons[HOUSE]["zone_id"], confirmed=True)

    def photo(self):
        return super().photo() + tuple(repr(sorted(getattr(self.f, n).items(), key=repr)) for n in ("teams", "alone", "stones", "after", "won")) + (self.f.news, self.f.struck_out)

    def group(self, *who, dungeon=HOUSE):
        for p in who:
            self.g.truces.set_party(p, "p" + who[0] if len(who) > 1 else None)
        for p in who[1:]:
            self.do(p, "dungeon.ready", dungeon)
        return self.do(who[0], "dungeon.enter", dungeon, False)

    def fight(self, rid, seconds=60, won=True):
        got = self.w.apply(self.x.begin, rid, True)
        self.w.advance(seconds / 3600)
        return self.w.apply(self.x.settle, rid, got["fight"], won, seconds, {})

    def clear(self, *who, **kw):
        rid = self.group(*who, **kw)
        for _ in self.x.runs[rid].rooms:
            self.fight(rid)
        self.assertEqual(self.x.runs[rid].over, "cleared")
        return rid

    def dry(self, hours=73):
        self.w.advance(hours)
        return self.f.dry()

    def opened(self, *who):
        """Combien de portes chacun a ouvertes, d'après le titre « Ouvre la marche ». Pour tout le monde, c'est ce que dit la pierre."""
        for p in self.classes:
            self.assertEqual(sorted(self.g.evolution.done(p, "first")), self.f.honors(p), p)
        return [len(self.f.honors(p)) for p in who]

    # -- la gravure ----------------------------------------------------------
    def test_names_show_at_once_and_the_prize_comes_after_three_days(self):
        self.clear(A, B, C)
        stone = self.f.stone(HOUSE)
        self.assertEqual(([t["names"] for t in stone["teams"]], stone["sure"], stone["after"]), ([(A, B, C)], False, 0))
        self.assertEqual([(n["fact"], n["names"]) for n in self.f.news], [("dungeon.first", (A, B, C))])
        self.assertEqual(self.dry(70), [])
        self.assertEqual(self.w.born[RELIC], 0)
        self.assertEqual(self.dry(5), [HOUSE])
        self.assertTrue(self.f.stone(HOUSE)["sure"])
        for who in (A, B, C):
            self.assertEqual(self.w.count(who, RELIC), 1)
            self.assertEqual(self.f.honors(who), [HOUSE])
        self.assertEqual(self.dry(200), [])                # une seule fois, pour toujours
        self.assertEqual(self.w.born[RELIC], 3)
        self.assertEqual([n["fact"] for n in self.f.news], ["dungeon.first", "dungeon.engraved"])

    def test_the_second_team_is_counted_and_not_paid(self):
        self.clear(A, B, C)
        self.clear(D, E)
        self.dry()
        self.clear(F)
        self.assertEqual(self.f.teams, {})
        stone = self.f.stone(HOUSE)
        self.assertEqual((len(stone["teams"]), stone["after"], self.w.born[RELIC]), (1, 2, 3))
        self.assertEqual(sum(self.w.count(p, RELIC) for p in (D, E, F)), 0)
        self.assertEqual(stone["alone"], None)             # venue après la gravure : la première personne seule se joue aussi pendant les trois jours

    def test_the_last_blow_counts_not_the_message(self):
        """Le message de la seconde équipe arrive d'abord : c'est quand même la première qui a gagné."""
        one, two = self.group(A, B), self.group(D, E)
        for rid in (one, two):
            for _ in self.x.runs[rid].rooms[:-1]:
                self.fight(rid)
        first = self.w.apply(self.x.begin, one, True)      # commence maintenant, dure cinq minutes
        self.w.advance(2 * MINUTE)
        second = self.w.apply(self.x.begin, two, True)     # commence deux minutes plus tard, dure quatre minutes
        self.w.advance(10 * MINUTE)
        self.w.apply(self.x.settle, two, second["fight"], True, 240, {})
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["names"], (D, E))
        self.w.apply(self.x.settle, one, first["fight"], True, 300, {})
        self.assertEqual([t["names"] for t in self.f.stone(HOUSE)["teams"]], [(A, B)])
        self.dry()
        self.assertEqual([self.w.count(p, RELIC) for p in (A, B, D, E)], [1, 1, 0, 0])

    def test_two_teams_within_ten_seconds_are_both_first(self):
        for gap, both in ((9, True), (11, False)):
            with self.subTest(gap=gap):
                self.setUp()
                one, two = self.group(A, B), self.group(D, E)
                for rid in (one, two):
                    for _ in self.x.runs[rid].rooms[:-1]:
                        self.fight(rid)
                a, b = self.w.apply(self.x.begin, one, True), self.w.apply(self.x.begin, two, True)
                self.w.advance(1)
                self.w.apply(self.x.settle, two, b["fight"], True, 300 + gap, {})
                self.w.apply(self.x.settle, one, a["fight"], True, 300, {})
                self.assertEqual(len(self.f.stone(HOUSE)["teams"]), 1 + both)
                self.dry()
                self.assertEqual([self.w.count(p, RELIC) for p in (A, D)], [1, int(both)])
                self.assertEqual(self.opened(A, B, D, E), [1, 1, int(both), int(both)])

    def test_cancelling_one_of_two_first_teams_announces_no_one_again(self):
        one, two = self.group(A, B), self.group(D, E)
        for rid in (one, two):
            for _ in self.x.runs[rid].rooms[:-1]:
                self.fight(rid)
        a, b = self.w.apply(self.x.begin, one, True), self.w.apply(self.x.begin, two, True)
        self.w.advance(1)
        self.w.apply(self.x.settle, one, a["fight"], True, 300, {})
        self.w.apply(self.x.settle, two, b["fight"], True, 305, {})
        self.w.apply(self.f.annul, HOUSE, one, "vérifié à la main")
        self.assertEqual([n["names"] for n in self.f.news], [(A, B), (D, E)])

    def test_entering_a_dungeon_closes_an_open_barter(self):
        dungeon, door = next((d, z) for d in REF.dungeons.values() for z in d["entrance_zone_ids"] if z in self.g.cities.of_zone)
        for who in (A, B):
            self.g.truces.enter(who, door)
        self.give(A, "ore_fragment")
        self.do(A, "barter.invite", B)
        self.do(B, "barter.accept", A)
        self.do(A, "barter.offer", [["ore_fragment", 1]], 0)
        self.do(A, "dungeon.enter", dungeon["id"], False)
        self.assertEqual((self.g.barter.at, self.w.count(A, "ore_fragment")), ({}, 1))

    def test_a_long_fight_never_ends_in_the_future(self):
        rid = self.group(A, B)
        for _ in self.x.runs[rid].rooms[:-1]:
            self.fight(rid)
        got = self.w.apply(self.x.begin, rid, True)
        self.w.apply(self.x.settle, rid, got["fight"], True, 9000, {})
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["at"], self.w.now)

    def test_a_cancelled_victory_goes_to_the_next_team(self):
        rid = self.clear(A, B)
        self.clear(D, E)
        with self.assertRaises(Refused):
            self.w.apply(self.f.annul, HOUSE, rid, "")
        self.w.apply(self.f.annul, HOUSE, rid, "vérifié à la main")
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["names"], (D, E))
        self.assertEqual([n["names"] for n in self.f.news], [(A, B), (D, E)])
        self.dry()
        self.assertEqual([self.w.count(p, RELIC) for p in (A, D)], [0, 1])
        with self.assertRaises(Refused):                   # une fois sèche, une gravure ne bouge plus
            self.w.apply(self.f.annul, HOUSE, self.f.stones[HOUSE] and "d1", "trop tard")

    def test_everything_cancelled_leaves_an_empty_stone(self):
        rid = self.clear(A)
        self.assertEqual(self.f.stone(HOUSE)["alone"][1], A)
        self.w.apply(self.f.annul, HOUSE, rid, "vérifié à la main")
        stone = self.f.stone(HOUSE)
        self.assertEqual((stone["teams"], stone["alone"], stone["sure_at"]), ((), None, None))
        self.assertEqual(self.dry(), [])
        self.clear(B)
        self.assertEqual([t["names"] for t in self.f.stone(HOUSE)["teams"]], [(B,)])

    def test_the_first_person_alone_is_named_apart(self):
        self.clear(A, B)
        self.clear(D)
        self.clear(E)
        self.dry()
        self.assertEqual(self.f.stone(HOUSE)["alone"][1], D)
        self.assertEqual(self.w.count(D, RELIC), 0)

    # -- le titre qui va avec ----------------------------------------------------
    def test_the_title_comes_with_the_stone(self):
        self.clear(A, B, C)
        self.assertEqual(self.opened(A, B, C), [0, 0, 0], "la gravure n’est pas sèche")
        self.no(A, "title.wear", TITLE, text="pas à toi")
        self.w.advance(73)
        self.g.hourly()
        self.clear(D)
        self.dry()
        self.assertEqual(self.opened(A, B, C, D), [1, 1, 1, 0])
        self.do(A, "title.wear", TITLE)
        self.assertEqual(self.g.evolution.seen(A)["title"], TITLE)
        self.no(D, "title.wear", TITLE, text="pas à toi")

    def test_a_cancelled_victory_leaves_no_title(self):
        rid = self.clear(A, B)
        self.clear(D, E)
        self.w.apply(self.f.annul, HOUSE, rid, "vérifié à la main")
        self.dry()
        self.assertEqual(self.opened(A, B, D, E), [0, 0, 1, 1])
        self.no(A, "title.wear", TITLE, text="pas à toi")

    def test_a_stone_that_breaks_gives_no_title(self):
        """La gravure passe en entier, ou pas du tout : ni nom, ni relique, ni titre."""
        self.clear(A, B)
        self.w.advance(73)
        plain, before = self.f.prize, self.photo()

        def broken(d, who, class_id):
            if who == B:
                raise Refused("panne")
            return plain(d, who, class_id)
        self.f.prize = broken
        with self.assertRaises(Refused):
            self.f.dry()
        self.assertEqual(before, self.photo())
        self.assertEqual(self.opened(A, B), [0, 0])
        self.f.prize = plain
        self.f.dry()
        self.assertEqual(self.opened(A, B), [1, 1])

    # -- qui reçoit --------------------------------------------------------------
    def test_one_prize_per_person_whatever_the_number_of_characters(self):
        self.g.trails.account = lambda who: "p1" if who in (A, B) else who
        self.clear(A, B, C)
        self.dry()
        self.assertEqual(self.w.born[RELIC], 2)
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["names"], (A, B, C))

    def test_a_passenger_below_the_level_keeps_the_name_only(self):
        self.w.levels[C] = REF.dungeons[HOUSE]["recommended_level"] - 3
        self.clear(A, B, C)
        self.dry()
        self.assertEqual([self.w.count(p, RELIC) for p in (A, B, C)], [1, 1, 0])
        self.assertEqual(self.opened(C), [1])

    def test_someone_who_left_before_the_end_is_not_engraved(self):
        rid = self.group(A, B, C)
        self.fight(rid)
        self.do(C, "dungeon.leave")
        for _ in self.x.runs[rid].rooms[1:]:
            self.fight(rid)
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["names"], (A, B))

    def test_three_prizes_then_only_the_honour(self):
        self.w.apply(self.w.assign, self.f.won, A, 3)
        self.clear(A, B)
        self.dry()
        self.assertEqual([self.w.count(p, RELIC) for p in (A, B)], [0, 1])
        self.assertEqual(self.f.honors(A), [HOUSE])
        self.assertEqual(self.f.won, {A: 3, B: 1})             # chaque récompense compte, sinon la limite n'en serait pas une

    def test_the_hour_dries_the_stone(self):
        self.clear(A, B)
        self.w.advance(73)
        self.g.hourly()
        self.assertIn(HOUSE, self.f.stones)

    def test_the_story_version_never_engraves(self):
        for _ in range(REF.dungeons[HOUSE]["story_mode"]["after_failures"]):
            rid = self.group(A)
            self.fight(rid, won=False)
            self.do(A, "dungeon.leave")
        rid = self.do(A, "dungeon.enter", HOUSE, True)
        for _ in self.x.runs[rid].rooms:
            self.fight(rid)
        self.assertEqual((self.x.runs[rid].over, self.f.news, self.f.stone(HOUSE)["teams"]), ("cleared", (), ()))
        self.dry()
        self.assertEqual(self.opened(A), [0])

    def test_the_prize_is_nothing_the_boss_does_not_already_drop(self):
        for d in REF.dungeons:
            for class_id in REF.classes:
                relic, piece = self.f.prize(d, A, class_id)
                self.assertNotIn(relic, REF.equipment)     # la relique se montre, elle ne donne aucune force
                boss = REF.encounters(d)[-1]["spawn"][0]["creature_id"]
                self.assertIn(piece, {e["item_id"] for t in REF.loot_tables.values() if t["creature_id"] == boss for r in t["rolls"] for e in r["entries"]})
                self.assertIn(REF.equipment.get(piece, {}).get("class_id"), (None, class_id))
                self.assertIn(REF.items[piece]["rarity"], ("epic", "legendary"))

    def test_a_shared_guild_is_named(self):
        gid = self.do(A, "guild.create", "Les Quais")
        self.do(A, "guild.invite", B)
        self.do(B, "guild.accept", gid)
        self.clear(A, B)
        self.assertEqual(self.f.news[-1]["guild"], gid)
        self.assertEqual(self.f.stone(HOUSE)["teams"][0]["guild"], gid)

    # -- la porte ------------------------------------------------------------------
    def test_a_sealed_door_counts_everyone_and_an_open_door_no_one(self):
        zone = REF.dungeons[REGISTRY]["zone_id"]
        for who in (A, B):
            self.g.truces.enter(who, zone, confirmed=True)
        need = REF.dungeons[REGISTRY]["door"]["min_level"]
        self.w.levels[B] = need - 1
        self.g.truces.set_party(A, "p")
        self.g.truces.set_party(B, "p")
        self.do(B, "dungeon.ready", REGISTRY)
        self.no(A, "dungeon.enter", REGISTRY, False, text="niveau %d" % need)
        self.assertEqual(self.x.omen(A, REGISTRY)["barred"], [B])
        self.w.levels[B] = need
        self.do(A, "dungeon.enter", REGISTRY, False)
        self.w.levels[D] = 1
        self.assertEqual(self.x.omen(D, HOUSE)["barred"], [])
        self.do(D, "dungeon.enter", HOUSE, False)          # ouverte, et presque sûrement mortelle

    def test_the_story_does_not_open_a_sealed_door(self):
        self.g.truces.enter(A, REF.dungeons[REGISTRY]["zone_id"], confirmed=True)
        self.w.levels[A] = REF.dungeons[REGISTRY]["door"]["min_level"] - 1
        self.w.apply(self.w.assign, self.x.failures, (A, REGISTRY), 99)
        self.no(A, "dungeon.enter", REGISTRY, True, text="niveau")

    def test_the_omen_tells_the_danger_of_this_very_group(self):
        lone = self.x.omen(A, HOUSE)
        self.assertEqual((lone["missing"], [p["who"] for p in lone["party"]], lone["party"][0]["ready"], lone["open"]), (["healing"], [A], True, True))
        self.w.levels[A] = 5
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 4)
        self.w.levels[A] = 20
        for who in (A, B, C):
            self.g.truces.set_party(who, "p")
            self.w.levels[who] = REF.dungeons[HOUSE]["recommended_level"]
        together = self.x.omen(A, HOUSE)
        self.assertEqual((together["danger"], together["missing"], [p["ready"] for p in together["party"]]), (0, [], [True, False, False]))
        self.classes[B] = "bow"
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 3)    # sans personne pour soigner
        self.classes.update({A: "necromancer", B: "staff"})
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 2)    # sans personne pour protéger
        self.classes[A] = "axe"
        self.g.truces.set_party(C, None)
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 1)    # à deux
        for who in (A, B):
            self.w.levels[who] = 11
        self.g.truces.set_party(B, None)
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 4)    # une personne seule, tout juste au niveau
        self.w.levels[A] = 17
        self.assertEqual(self.x.omen(A, HOUSE)["danger"], 2)    # une personne seule, très forte
        with self.assertRaises(Refused):
            self.x.omen(A, "rien")

    def test_reading_the_omen_changes_nothing(self):
        before = self.photo()
        self.x.omen(A, HOUSE)
        self.assertEqual(before, self.photo())


if __name__ == "__main__":
    unittest.main()
