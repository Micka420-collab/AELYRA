"""Donner sa parole devant une porte : ce qui la tient, ce qui la rompt, et ce que personne ne peut contourner."""
import copy
import random
import unittest

from tests.diamonds.base import A, B, BREACH, C, D, E, F, HOUSE, REF, S, Diamonds, raw
from tools.combat.bots import build, make
from tools.combat.reference import RuleError
from tools.diamonds.catalog import Catalog
from tools.diamonds.desk import Desk
from tools.diamonds.vows import awake, clock, tempered

DAY = 24


class KeptTest(Diamonds):
    def test_a_kept_word_hardens_for_everyone(self):
        rid = self.swear("all_standing", A, B, C)
        self.assertEqual(self.x.runs[rid].oath, "all_standing")
        self.finish(rid)
        self.assertEqual([self.gems(p) for p in (A, B, C, D)], [(0, 0, 3)] * 3 + [(0, 0, 0)])
        self.w.advance(71)
        self.assertEqual(self.gems(A), (0, 0, 3))                 # elle sèche trois jours
        self.w.advance(1)
        self.assertEqual(self.gems(A), (3, 0, 0))
        (feat, row), = self.v_.feats.items()
        self.assertEqual((row["door"], row["word"], row["names"], row["count"], set(row["lots"])), (HOUSE, "all_standing", (A, B, C), 3, {A, B, C}))
        self.assertEqual(self.v_.engraving(feat), "Tous debout · La Maison de l’hôte")

    def test_the_birth_of_a_diamond_is_told_once(self):
        feat = self.keep("one_breath", A, B, C)
        fact, = self.v_.news
        self.assertEqual({k: fact[k] for k in ("fact", "feat", "door", "word", "names", "earned", "count", "engraving")},
                         {"fact": "diamond.born", "feat": feat, "door": HOUSE, "word": "one_breath", "names": (A, B, C), "earned": (A, B, C), "count": 2, "engraving": "D’un seul souffle · La Maison de l’hôte"})

    def test_without_a_word_nothing_is_earned(self):
        self.group(A, B, C)
        for p in (B, C):
            self.do(p, "dungeon.ready", HOUSE)
        self.finish(self.do(A, "dungeon.enter", HOUSE, False))
        self.assertEqual((self.p.lots, self.v_.given, self.v_.record, self.v_.full_at), ({}, {}, {}, {}))

    def test_the_game_keeps_doing_what_it_did(self):
        """Le comptoir s'ajoute à ce qui est déjà branché à l'entrée et à la fin d'un donjon, il ne le remplace pas."""
        seen = []
        self.x.entering, self.x.ended = (lambda who: seen.append(who)), lambda run: seen.append((run.id, run.over))
        self.d = Desk(self.g, Catalog(raw()))
        self.p, self.v_, self.s = self.d.purse, self.d.vows, self.d.showcase
        gold = self.w.gold[A]
        rid = self.swear("one_breath", A, B, C)
        self.assertEqual(seen, [A, B, C])
        self.finish(rid)
        self.assertEqual(seen[3:], [(rid, "cleared")])
        self.assertEqual(self.gems(A)[2], 2)
        self.assertGreater(self.w.gold[A], gold)
        self.assertEqual([t["names"] for t in self.x.firsts.stone(HOUSE)["teams"]], [(A, B, C)])


class BrokenTest(Diamonds):
    def lost(self, rid):
        self.assertEqual((self.p.lots, self.v_.given, self.v_.held), ({}, {}, {}))
        self.assertEqual(self.v_.reserve(A)[0], 2)                # la parole est donnée, tenue ou pas
        self.assertEqual(self.v_.record[A], (1, 0, 0))

    def test_one_defeat_breaks_the_breath(self):
        rid = self.swear("one_breath", A, B, C)
        self.fight(rid, won=False)
        self.assertFalse(self.d.watching(A)["parts"]["no_defeat"])
        self.finish(rid)
        self.assertEqual(self.x.runs[rid].over, "cleared")
        self.lost(rid)

    def test_one_fall_breaks_all_standing_even_if_someone_helps_up(self):
        rid = self.swear("all_standing", A, B, C)
        self.fight(rid, c_bo=(1, 0))
        self.finish(rid)
        self.lost(rid)

    def test_one_flask_breaks_closed_flasks(self):
        rid = self.swear("closed_flask", A, B, C)
        self.fight(rid)
        self.fight(rid, c_cy=(0, 1))
        self.finish(rid)
        self.lost(rid)

    def test_what_was_not_promised_does_not_count(self):
        rid = self.swear("closed_flask", A, B, C)
        self.fight(rid, won=False, seconds=3000, c_bo=(4, 0))
        self.finish(rid)
        self.assertEqual(self.gems(A), (0, 0, 1))

    def test_too_slow_is_broken_to_the_second(self):
        rooms = len(self.x.rooms(HOUSE))
        for seconds, kept in ((400 / rooms, 1), (400 / rooms + .01, 0)):
            self.w.advance(DAY)
            self.finish(self.swear("before_relief", A, B, C), seconds=seconds)
            self.assertEqual(len(self.v_.held), 3 * kept)
            if kept:
                feat = next(iter(self.v_.feats))
                self.w.apply(self.v_.annul, feat, "essai suivant")

    def test_a_defeat_also_takes_time(self):
        rid = self.swear("before_relief", A, B, C)
        self.fight(rid, won=False, seconds=390)
        self.finish(rid, seconds=5)
        self.lost(rid)

    def test_the_limit_follows_the_size_of_the_group(self):
        rooms = len(self.x.rooms(HOUSE))
        self.v_.w.now += 20 * 168                                 # les semaines passent, toutes les paroles sont ouvertes
        self.d.c.weeks = ((HOUSE, "late_guests"),)
        self.finish(self.swear("late_guests", A, B), seconds=600 / rooms)
        self.assertEqual(len(self.v_.held), 2)

    def test_leaving_breaks_it_for_everyone(self):
        for leave in (lambda: self.do(C, "dungeon.leave"), lambda: self.g.truces.enter(C, "orea_refuge")):
            self.w.advance(DAY)
            rid = self.swear("all_standing", A, B, C)
            self.fight(rid)
            leave()
            self.finish(rid)
            self.assertEqual((self.v_.held, self.p.lots, self.v_.given), ({}, {}, {}))
            self.g.truces.enter(C, REF.dungeons[HOUSE]["entrance_zone_ids"][0], confirmed=True)

    def test_three_defeats_or_everyone_gone_leaves_nothing_behind(self):
        rid = self.swear("closed_flask", A, B, C)
        for _ in range(3):
            self.fight(rid, won=False)
        self.assertEqual(self.x.runs[rid].over, "lost")
        self.assertIn(rid, self.v_.given)
        self.d.hourly()
        self.lost(rid)
        self.w.advance(DAY)
        for p in (A, B, C):                                       # le donjon les a rejetés : ils reviennent devant la porte
            self.g.hunt.worn.pop(p, None)
        self.waste("closed_flask", A, B, C)
        self.d.hourly()
        self.assertEqual((self.v_.given, self.v_.held, self.v_.record[A]), ({}, {}, (2, 0, 0)))

    def test_before_the_first_fight_begins_one_may_take_it_back(self):
        """Une erreur, ou quelqu'un qui disparaît dès l'entrée : sortir rend la parole à tout le monde."""
        self.swear("all_standing", A, B, C)
        self.do(C, "dungeon.leave")
        self.assertEqual(self.v_.reserve(A)[0], 2)
        for p in (A, B):
            self.do(p, "dungeon.leave")
        self.assertEqual([p["reserve"] for p in self.d.door(A, HOUSE)["party"]], [3, 3, 3])
        self.assertEqual((self.v_.given, self.v_.record[A]), ({}, (0, 0, 0)))

    def test_someone_without_a_word_left_may_enter_again_at_once(self):
        for word in ("one_breath", "all_standing"):
            self.waste(word, A, B, C)
        self.swear("closed_flask", A, B, C)
        for p in (A, B, C):
            self.do(p, "dungeon.leave")
        self.finish(self.swear("closed_flask", A, B, C))
        self.assertEqual((self.v_.reserve(A)[0], self.gems(A)[2]), (0, 1))

    def test_fleeing_the_first_fight_does_not_give_it_back(self):
        """Sinon on recommencerait le premier combat jusqu'à ce qu'il soit parfait."""
        rid = self.swear("alone", A)
        self.w.apply(self.x.begin, rid, True)
        self.g.truces.enter(A, "orea_refuge")
        self.assertEqual(self.x.runs[rid].over, "left")
        self.d.hourly()
        self.assertEqual((self.v_.given, self.v_.reserve(A)[0], self.v_.record[A]), ({}, 2, (1, 0, 0)))

    def test_a_lost_first_fight_does_not_give_it_back(self):
        rid = self.swear("all_standing", A, B, C)
        self.fight(rid, won=False)
        for p in (A, B, C):
            self.do(p, "dungeon.leave")
        self.d.hourly()
        self.lost(rid)

    def test_nobody_is_told_who_broke_it(self):
        rid = self.swear("word_of_honor", A, B, C)
        self.fight(rid, c_bo=(1, 2))
        seen = self.d.watching(A)
        self.assertEqual((seen["broken"], seen["parts"]), (True, {"together": True, "no_fall": False, "no_drink": False, "in_time": True}))
        self.assertNotIn(B, repr(seen))


class OutageTest(Diamonds):
    def test_a_broken_server_gives_the_word_back(self):
        for word in ("all_standing", "closed_flask", "before_relief"):
            self.w.advance(5 * DAY)
            rid = self.swear(word, A, B, C)
            self.assertEqual(self.v_.reserve(A)[0], 2)
            fight = self.w.apply(self.x.begin, rid, True)["fight"]
            self.w.apply(self.x.broken, rid, fight)
            self.assertIsNone(self.d.watching(A)["parts"][self.d.c.words[word]["parts"][0]])
            self.finish(rid)
            self.assertEqual((self.v_.reserve(A), self.v_.given, self.p.lots, self.v_.record[A]), ((3, None), {}, {}, (0, 0, 0)))

    def outage(self, rid):
        self.w.apply(self.x.broken, rid, self.w.apply(self.x.begin, rid, True)["fight"])

    def test_what_the_outage_did_not_hide_still_counts(self):
        rid = self.swear("one_breath", A, B, C)                   # une défaite se sait toujours
        self.outage(rid)
        self.finish(rid)
        self.assertEqual(self.gems(A), (0, 0, 2))

    def test_a_defeat_is_known_whatever_the_outage_hid(self):
        """Perdre un combat, c'est y tomber tous : aucune panne n'efface cela."""
        for word in ("one_breath", "all_standing", "word_of_honor"):
            self.w.advance(5 * DAY)
            rid = self.swear(word, A, B, C)
            self.outage(rid)
            self.fight(rid, won=False)
            self.finish(rid)
            self.assertEqual((self.p.lots, self.v_.reserve(A)[0]), ({}, 2), word)

    def test_in_doubt_the_word_comes_back(self):
        """La panne cache aussi ce qui s'était déjà mal passé. Mieux vaut rendre une parole de trop : elle ne vaut encore rien."""
        rid = self.swear("before_relief", A, B, C)
        self.fight(rid, seconds=500)
        self.assertIs(self.d.watching(A)["parts"]["in_time"], False)
        self.outage(rid)
        self.finish(rid)
        self.assertEqual((self.p.lots, self.v_.reserve(A)[0]), ({}, 3))

    def test_stopping_after_an_outage_gives_the_word_back(self):
        for word in ("all_standing", "one_breath"):
            rid = self.swear(word, A, B, C)
            self.fight(rid)
            self.outage(rid)
            for p in (A, B, C):
                self.do(p, "dungeon.leave")
            self.d.hourly()
            self.assertEqual(self.v_.reserve(A), (3, None), word)

    def test_an_outage_excuses_neither_three_defeats_nor_a_missing_friend(self):
        rid = self.swear("closed_flask", A, B, C)
        self.outage(rid)
        for _ in range(3):
            self.fight(rid, won=False)
        self.d.hourly()
        self.assertEqual((self.x.runs[rid].over, self.v_.reserve(A)[0]), ("lost", 2))
        rid = self.swear("closed_flask", A, B, C)
        self.outage(rid)
        self.do(C, "dungeon.leave")
        self.finish(rid)
        self.assertEqual((self.p.lots, self.v_.reserve(A)[0]), ({}, 1))

    def test_a_zone_server_that_says_nothing_earns_nothing(self):
        rid = self.swear("all_standing", A, B, C)
        self.fight(rid, c_ana=None)
        self.finish(rid)
        self.assertEqual((self.p.lots, self.v_.reserve(A)[0]), ({}, 3))


class DoorTest(Diamonds):
    def test_who_may_give_which_word(self):
        self.group(A, B, C)
        self.no(B, "dungeon.ready", HOUSE, "parole_inconnue", text="Personne ne peut jurer cela ici")
        self.no(B, "dungeon.ready", HOUSE, "against_all_odds", text="Personne ne peut jurer cela ici")      # pas encore sa semaine
        self.assertEqual(set(self.d.vows.offered(HOUSE)) & {"all_standing", "alone"}, {"all_standing", "alone"})

    def ready(self, word, *who):
        self.group(*who)
        for p in who[1:]:
            self.do(p, "dungeon.ready", HOUSE, word)
        return who[0], "dungeon.enter", HOUSE, False, word

    def test_the_door_must_have_been_finished_by_everyone(self):
        self.x.cleared[C] = frozenset()
        self.no(*self.ready("one_breath", A, B, C), text="Chacun doit déjà avoir fini ce donjon une fois")
        self.assertEqual(self.v_.reserve(A), (3, None))           # une entrée refusée ne coûte rien

    def test_the_right_number_of_people(self):
        self.no(*self.ready("empty_chair", A, B, C), text="Cette parole se donne à 2, pas à 3")
        self.no(*self.ready("empty_chair", A), text="Cette parole se donne à 2, pas à 1")
        self.no(*self.ready("alone", A, B), text="Cette parole se donne seul")
        self.finish(self.do(*self.ready("empty_chair", A, B)))
        self.finish(self.do(*self.ready("alone", C)))
        self.assertEqual([self.gems(p)[2] for p in (A, B, C)], [1, 1, 6])

    def test_more_people_do_not_make_it_easier(self):
        """À quatre là où l'on en attend trois, certaines paroles devenaient deux fois plus faciles."""
        self.no(*self.ready("one_breath", A, B, C, D), text="Cette parole se donne à 3 au plus, pas à 4")
        self.assertEqual(self.v_.reserve(A), (3, None))
        self.assertEqual(self.v_.bar("dg_thousand_names", "one_breath", ["c:%d" % n for n in range(7)]), "Cette parole se donne à 6 au plus, pas à 7")
        self.finish(self.do(*self.ready("one_breath", A, B)))     # moins nombreux que prévu : c'est permis, et plus dur
        self.assertEqual(self.gems(B)[2], 2)

    def test_the_door_gives_the_reason_of_the_refusal(self):
        """Ce que l'écran annonce est exactement ce que l'entrée répondrait."""
        self.keep("alone", A)
        self.x.cleared[E] = frozenset()
        for people in ((A,), (B,), (A, B), (A, B, C), (A, B, C, D), (B, E)):
            self.group(*people)
            shown = {x["id"]: x["bar"] for x in self.d.door(people[0], HOUSE)["words"]}
            for word, bar in shown.items():
                with self.subTest(people=people, word=word):
                    if bar:
                        self.no(*self.ready(word, *people), text=bar)
                    else:
                        self.w.apply(lambda: self.v_.allowed(HOUSE, word, people))
        self.assertIsNotNone(shown["one_breath"])

    def test_two_characters_of_one_person_are_one_person(self):
        self.g.trails.account = lambda who: "compte" if who in (A, B) else who
        self.no(*self.ready("one_breath", A, B, C), text="Une même personne ne compte pas deux fois")

    def test_once_per_person_and_per_door_whatever_the_character(self):
        self.g.trails.account = lambda who: "compte" if who in (A, D) else who
        self.keep("alone", A)
        self.no(*self.ready("alone", A), text="Tu as déjà tenu cette parole ici")
        self.no(*self.ready("alone", D), text="Tu as déjà tenu cette parole ici")
        self.assertEqual(self.gems(D), (6, 0, 0))                 # la même bourse, vue de l'autre personnage
        self.keep("alone", B)
        self.assertEqual(self.gems(B)[0], 6)

    def test_a_team_of_experts_cannot_carry_one_buyer(self):
        self.keep("one_breath", A, B, C)
        self.no(*self.ready("one_breath", A, B, D), text="Trop de personnes ici ont déjà tenu cette parole")
        self.keep("one_breath", A, D, E)                          # deux sur trois ont quelque chose à gagner : on peut aider
        self.assertEqual([self.gems(p)[0] for p in (A, D, E)], [2, 2, 2])
        self.assertEqual(self.v_.record[A], (2, 2, 1))

    def test_everyone_gives_the_same_word(self):
        self.group(A, B, C)
        self.do(B, "dungeon.ready", HOUSE, "one_breath")
        self.do(C, "dungeon.ready", HOUSE, "all_standing")
        for word in ("one_breath", "all_standing"):
            self.no(A, "dungeon.enter", HOUSE, False, word, text="Le groupe n’a pas juré la même chose")

    def test_the_raid_word_needs_its_six(self):
        door = "dg_thousand_names"
        self.keep("one_breath", A, B, C, D, E, F, door=door)
        self.assertEqual([self.gems(p)[0] for p in (A, F)], [2, 2])
        self.w.advance(DAY)
        self.keep("empty_chair", A, B, C, D, E, door=door)        # cinq sur les six prévus
        self.assertEqual(self.gems(A)[0], 3)


class ReserveTest(Diamonds):
    def test_one_word_a_day_kept_three_days(self):
        self.assertEqual(self.v_.reserve(A), (3, None))
        start = self.w.now
        for left in (2, 1, 0):
            self.waste("closed_flask", A, B, C)
            self.assertEqual(self.v_.reserve(A), (left, start + DAY))
        self.group(A, B, C)
        self.do(B, "dungeon.ready", HOUSE, "closed_flask")
        self.do(C, "dungeon.ready", HOUSE, "closed_flask")
        self.no(A, "dungeon.enter", HOUSE, False, "closed_flask", text="Quelqu’un ici n’a plus de parole à donner aujourd’hui")
        self.no(A, "dungeon.enter", BREACH, False, "alone")
        self.w.advance(DAY - S)
        self.assertEqual(self.v_.reserve(A)[0], 0)
        self.w.advance(S)
        self.assertEqual(self.v_.reserve(A), (1, start + 2 * DAY))
        self.w.advance(30 * DAY)                                  # on ne perd rien à ne pas venir, on ne stocke pas un mois non plus
        self.assertEqual(self.v_.reserve(A), (3, None))

    def test_alone_says_it_to_you(self):
        for _ in range(3):
            self.waste("alone", A)
        self.group(A)
        self.no(A, "dungeon.enter", HOUSE, False, "alone", text="Tu n’as plus de parole à donner aujourd’hui")

    def test_a_robot_gets_one_try_a_day_forever(self):
        """Un robot parfait, connecté jour et nuit, ne donne pas une parole de plus qu'une personne."""
        given = 0
        for hour in range(24 * 20):
            if self.v_.reserve(A)[0]:
                self.waste("alone", A)
                given += 1
            self.w.advance(1)
            self.d.hourly()
        self.assertEqual(given, 3 + 19)

    def test_the_next_word_is_announced_exactly(self):
        self.waste("alone", A)
        self.w.advance(5)
        self.waste("alone", A)
        n, at = self.v_.reserve(A)
        self.w.advance(at - self.w.now)
        self.assertEqual(self.v_.reserve(A)[0], n + 1)


class WeekTest(Diamonds):
    def test_the_page_of_words_tidies_first(self):
        """Une expédition quittée ne prévient personne. La page « Paroles » ne montre pourtant jamais une parole en cours pour rien."""
        for p in (A, B, C):
            self.assertEqual(self.d.words(p)["reserve"], 3)
        self.swear("one_breath", A, B, C)
        self.assertEqual((self.d.words(A)["reserve"], self.d.words(A)["given"]), (2, 1))
        for p in (A, B, C):
            self.do(p, "dungeon.leave")
        self.assertEqual(len(self.v_.given), 1)                   # personne ne l'a encore rangée
        seen = self.d.words(A)
        self.assertEqual((seen["reserve"], seen["given"], self.v_.given), (3, 0, {}))      # aucun combat commencé : elle est rendue

    def test_a_word_of_the_week_opens_and_never_leaves(self):
        door, word = self.d.c.weeks[0]
        self.assertIn(word, self.v_.offered(door))
        for at, (door, word) in enumerate(self.d.c.weeks):
            self.w.now = at * 168 - S
            self.assertNotIn(word, self.v_.offered(door)) if at else None
            self.w.now = at * 168
            self.assertIn(word, self.v_.offered(door))
        self.w.now = 5 * 52 * 168                                 # cinq ans plus tard, tout est encore là
        for door, word in self.d.c.weeks:
            self.assertIn(word, self.v_.offered(door))

    def test_a_word_kept_the_last_hour_still_counts_after(self):
        """Une parole donnée reste donnée : la semaine qui change pendant l'expédition n'y fait rien."""
        rid = self.swear("one_breath", A, B, C)
        self.w.advance(168)
        self.finish(rid)
        self.assertEqual(self.gems(A)[2], 2)


class StrengthTest(Diamonds):
    def test_gear_food_and_wards_change_nothing(self):
        level = REF.dungeons[HOUSE]["recommended_level"]
        rich = make(REF, "blade", 24, "legendary")
        poor = REF.character(**{**build(REF, "blade", 24, "legendary"), "gear": {"weapon": REF.classes["blade"]["starter_weapon"]}})
        fed = {**rich, "hp": rich["hp"] * 1.1, "power": rich["power"] * 1.1, "armor": rich["armor"] + 9, "speed": rich["speed"] * 1.2, "affinity_taken": {"fire": .5}, "critical": 1}
        self.assertEqual(tempered(REF, rich, level, .9), tempered(REF, fed, level, .9))
        self.assertEqual(tempered(REF, rich, level)["abilities"], tempered(REF, poor, level)["abilities"])      # ni l'effet d'une arme légendaire
        self.assertNotIn("critical", tempered(REF, fed, level))

    def test_a_weaker_person_stays_weaker(self):
        small = make(REF, "bow", 5, "common")
        out = tempered(REF, small, 18)
        self.assertEqual({k: out[k] for k in ("hp", "power", "speed", "armor", "level")}, {k: small[k] for k in ("hp", "power", "speed", "armor", "level")})

    def test_what_was_learned_stays(self):
        sheet = make(REF, "staff", 24, "common")
        out = tempered(REF, sheet, 20)
        self.assertEqual(out["abilities"], {a: x for a, x in sheet["abilities"].items() if a not in REF.abilities or REF.abilities[a]["min_level"] <= 20})
        low = tempered(REF, sheet, 1)
        self.assertLess(len(low["abilities"]), len(sheet["abilities"]))

    def test_only_legendary_effects_are_lifted(self):
        """Chaque arme légendaire, à chaque rang, avec chaque mutation : on garde ce que l'on a appris, on perd ce que l'arme ajoute."""
        rows = [(i, r["class_id"], r["legendary_effect"]["ability_id"]) for i, r in REF.equipment.items() if "legendary_effect" in r and r["slot"] == "weapon"]
        self.assertGreater(len(rows), 4)
        for weapon, class_id, a in rows:
            for rank in range(1, REF.combat["ranks"]["max"] + 1):
                for mutation in (None, *(m["id"] for m in REF.abilities[a]["mutations"] if rank >= REF.combat["ranks"]["mutation_ranks"][0])):
                    known = {"class_id": class_id, "level": 24, "ranks": {a: rank}, "mutations": {a: mutation} if mutation else {}}
                    armed, plain = REF.character(**known, gear={"weapon": weapon}), REF.character(**known)
                    self.assertNotEqual(armed["abilities"][a], plain["abilities"][a])
                    self.assertEqual(tempered(REF, armed, 24)["abilities"], plain["abilities"])

    def test_what_nobody_knows_yet_does_not_pass(self):
        """Un effet inventé demain, sur la personne ou sur une technique : il ne compte pas, et rien ne manque au combat."""
        for class_id in REF.classes:
            for pattern in (None, REF.trame.tree(class_id)["patterns"][0]["id"]):
                sheet = make(REF, class_id, 24, "legendary", pattern)
                a = next(iter(REF.classes[class_id]["abilities"]))
                odd = {**sheet, "critical": 1, "abilities": {**sheet["abilities"], a: {**sheet["abilities"][a], "poise": 999}, "ab_invented": {}}}
                if pattern:
                    odd["talents"] = {**sheet["talents"], "stats": {"power": 9}, "dealt": [{"when": None, "status": None, "value": 9}]}
                self.assertEqual(tempered(REF, odd, 18), tempered(REF, sheet, 18))

    def test_points_count_as_for_a_person_of_the_place(self):
        """Trente arbres conseillés, douze niveaux : la même fiche pour qui a le niveau du lieu et pour qui l'a dépassé, à arbre égal."""
        levels = sorted({d["recommended_level"] for d in REF.dungeons.values()} | {1, 2})
        for class_id in REF.classes:
            for row in REF.trame.tree(class_id)["patterns"]:
                veteran = make(REF, class_id, 24, "legendary", row["id"])
                for level in levels:
                    with self.subTest(row["id"], level=level):
                        ranks = awake(REF.trame, class_id, veteran["talents"]["code"], level)
                        REF.trame.check(class_id, level, ranks)               # un arbre permis à ce niveau
                        self.assertEqual(sum(ranks), REF.trame.points(level))
                        out, code = tempered(REF, veteran, level), REF.trame.encode(class_id, ranks)
                        here = REF.character(**{**build(REF, class_id, 24, "legendary"), "talents": code})
                        self.assertEqual(out, tempered(REF, here, level))
                        self.assertEqual(out.get("talents", {}).get("code", ""), code)
                        if level > 2:
                            self.assertNotEqual(out, tempered(REF, make(REF, class_id, 24, "legendary"), level))

    def test_whatever_the_tree_its_highest_points_sleep_first(self):
        rng = random.Random(58)
        for _ in range(150):
            class_id = rng.choice(sorted(REF.classes))
            nodes, most = REF.trame.tree(class_id)["nodes"], REF.trame.rules["ranks"]
            ranks = [0] * len(nodes)
            for _ in range(rng.randrange(24)):
                free = []
                for i, n in enumerate(nodes):
                    if ranks[i] < most[n["kind"]]:
                        ranks[i] += 1
                        try:
                            REF.trame.check(class_id, 24, ranks)
                            free.append(i)
                        except RuleError:
                            pass
                        ranks[i] -= 1
                if free:
                    ranks[rng.choice(free)] += 1
            code, before = REF.trame.encode(class_id, ranks), None
            for level in range(24, 0, -1):
                now = awake(REF.trame, class_id, code, level)
                REF.trame.check(class_id, level, now)
                self.assertTrue(all(a <= b for a, b in zip(now, before or ranks)))      # descendre n'en réveille aucun
                self.assertLessEqual(sum(now), REF.trame.points(level))
                before = now

    def test_the_fight_is_really_played_with_that_strength(self):
        rid = self.swear("one_breath", A, B, C)
        fight = self.w.apply(self.x.begin, rid)
        for uid, who in self.x.runs[rid].uids.items():
            want = tempered(REF, self.x.sheet(who), REF.dungeons[HOUSE]["recommended_level"], .9)
            self.assertEqual((fight.units[uid].hp_max, fight.units[uid].power), (want["hp"], want["power"]))
            self.assertLess(fight.units[uid].hp_max, self.x.sheet(who)["hp"])

    def test_without_a_word_everyone_keeps_their_strength(self):
        self.group(A)
        rid = self.do(A, "dungeon.enter", HOUSE, False)
        fight = self.w.apply(self.x.begin, rid)
        self.assertEqual([u.hp_max for u in fight.units.values() if u.kind == "player"], [self.x.sheet(A)["hp"]])


class JudgeTest(Diamonds):
    """Une personne reprend un diamant triché, et le rend si elle s'est trompée."""
    def test_taken_back_with_what_it_paid(self):
        feat = self.keep("alone", A)
        self.at_shop(A)
        self.ask(A, "gem.buy", "extra_chair", 5, 0)
        taken = self.w.apply(self.v_.annul, feat, "donjon fini en quatre secondes")
        self.assertEqual((taken, self.gems(A), self.s.owned, self.v_.held), ({A: ("extra_chair",)}, (0, 0, 0), {}, {}))
        self.assertEqual(self.v_.decisions, ((self.w.now, feat, "annulled", "donjon fini en quatre secondes"),))
        self.refused("Rien à décider ici", self.v_.annul, feat, "encore")

    def test_given_back_when_wrong(self):
        feat = self.keep("one_breath", A, B, C)
        self.w.apply(self.v_.annul, feat, "à vérifier")
        self.refused("Il faut une raison", self.v_.restore, feat, "  ")
        self.w.apply(self.v_.restore, feat, "vérifié, rien à reprocher")
        self.assertEqual([self.gems(p)[0] for p in (A, B, C)], [2, 2, 2])
        self.assertEqual(len(self.v_.held), 3)
        self.refused("Rien à décider ici", self.v_.restore, feat, "encore")

    def test_nobody_gets_it_twice(self):
        """Repris, puis tenu de nouveau pour de vrai, puis rendu : une seule fois reste une seule fois."""
        feat = self.keep("one_breath", A, B, C)
        self.w.apply(self.v_.annul, feat, "à vérifier")
        self.keep("one_breath", A, D, E)
        self.w.apply(self.v_.restore, feat, "vérifié")
        self.assertEqual([self.gems(p)[0] for p in (A, B, C)], [2, 2, 2])
        self.assertEqual(self.v_.feats[feat]["struck"], (A,))
        self.w.apply(self.v_.annul, feat, "pour B et C seulement")
        self.assertEqual([self.gems(p)[0] for p in (A, B, C)], [2, 0, 0])
        self.assertIn((A, HOUSE, "one_breath"), self.v_.held)     # A garde la parole tenue depuis
        second = self.v_.held[A, HOUSE, "one_breath"]
        for reason in ("x" * 201, None, 5):
            self.refused("Il faut une raison", self.v_.annul, second, reason)
        self.w.apply(self.v_.annul, second, "celle-là non plus")
        self.w.apply(self.v_.restore, feat, "finalement, la première était bonne")
        self.assertEqual([self.gems(p)[0] for p in (A, B, C)], [2, 2, 2])

    def test_a_decision_taken_during_a_run_does_not_pay_twice(self):
        feat = self.keep("alone", A)
        self.w.apply(self.v_.annul, feat, "à vérifier")
        rid = self.swear("alone", A)
        self.w.apply(self.v_.restore, feat, "vérifié")
        self.finish(rid)
        self.assertEqual((self.gems(A), len(self.v_.news), self.v_.record[A], self.v_.held[A, HOUSE, "alone"]), ((6, 0, 0), 1, (2, 2, 1), feat))

    def test_two_characters_at_once_are_paid_once(self):
        self.g.trails.account = lambda who: "compte" if who in (A, D) else who
        first, second = self.swear("alone", A), self.swear("alone", D)
        self.finish(first)
        self.finish(second)
        self.assertEqual((self.gems(A), self.gems(D), self.v_.record["compte"]), ((0, 0, 6), (0, 0, 6), (2, 2, 1)))

    def test_unknown_feats(self):
        self.refused("Rien à décider ici", self.v_.annul, "p999", "raison")
        self.refused("Rien à décider ici", self.v_.restore, "p999", "raison")


class WatchTest(Diamonds):
    def test_it_points_and_never_punishes(self):
        self.assertEqual(self.v_.watch(), [])
        self.v_.record.update({A: (30, 29, 0), B: (30, 10, 0), C: (40, 30, 25)})
        self.assertEqual([(x["account"], x["why"]) for x in self.v_.watch()], [(A, "regular"), (C, "carrier")])
        self.assertEqual(self.gems(A), (0, 0, 0))


class ClockTest(unittest.TestCase):
    def test_it_reads_like_a_person(self):
        self.assertEqual([clock(n) for n in (45, 60, 150, 600, 605)], ["45 s", "1 min", "2 min 30", "10 min", "10 min 05"])


if __name__ == "__main__":
    unittest.main()
