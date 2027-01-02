"""Donjons, nacre, apparences, montures uniques, artisanat et voix : règles et tentatives de triche."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

from tools.combat.bots import Bot, make
from tools.combat.reference import Reference
from tools.estate.game import Game
from tools.estate.rarity import fair_index, verify
from tools.estate.voice import independent
from tools.estate.world import Refused
from tests.estate.test_estate import A, B, C, RULES, Base

REF = Reference.load()
KEY = b"cle-de-test-sans-valeur-0123456789"
PEARL = "thirteenth_tide_pearl"
SECOND = 1 / 3600


class Rare(Base):
    def setUp(self):
        super().setUp()
        self.g = Game(RULES, seed=7, secret=KEY, ref=REF)
        self.w, self.h = self.g.world, self.g.herd
        for who in (A, B, C):
            self.w.levels[who] = 20
            self.w.grant(who, 20000)
            self.w.apply(self.g.hunt.served, who)
        self.x, self.t, self.v = self.g.expeditions, self.g.tides, self.g.voice

    def tearDown(self):
        super().tearDown()
        self.assertEqual(self.t.audit(), [])

    def photo(self):
        table = lambda o, *names: tuple(repr(sorted(getattr(o, n).items(), key=repr)) for n in names)
        return super().photo() + table(self.t, "nests", "stock", "taken", "channel", "boats", "told") + table(self.x, "inside", "locks", "failures") + \
            table(self.g.trails, "steps", "entrants", "published") + table(self.g.workshop, "made", "firsts") + table(self.g.market, "bought_back", "traded") + table(self.v, "on", "foes", "talking", "muted", "reports") + \
            table(self.g.careful, "open", "days", "fame") + table(self.g.stalls, "esteem", "used", "gifts") + table(self.g.orders, "open", "mine") + table(self.g.signs, "met", "people", "hung") + table(self.g.lost, "known", "days", "notes")


class DungeonTest(Rare):
    def setUp(self):
        super().setUp()
        self.level = 14
        self.x.sheet = lambda who: make(REF, "axe", self.level, "legendary")
        for who in (A, B, C):
            self.g.truces.enter(who, "silent_city")

    def play(self, rid, skill=.95):
        fight = self.w.apply(self.x.begin, rid)
        bots = [Bot(fight, fight.units[uid], skill, uid) for uid in self.x.runs[rid].uids]
        while fight.outcome() is None:
            for b in bots:
                b.think()
            fight.step()
        return self.w.apply(self.x.settle, rid)

    def lose(self, rid):
        fight = self.w.apply(self.x.begin, rid)
        for uid in self.x.runs[rid].uids:
            fight.units[uid].hp, fight.units[uid].alive = 0, False
        self.assertEqual(fight.outcome(), "defeat")
        return self.w.apply(self.x.settle, rid)

    def test_a_fight_played_by_a_zone_server(self):
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        first = self.w.apply(self.x.begin, rid, True)
        room = self.x.ref.encounters("dg_absent_house")[0]
        self.assertEqual((first["players"], first["hp_mult"], bool(first["spawn"])), ([A], room["hp_mult"], True))
        for bad in ((), ("autre", True, 60), (first["fight"], 1, 60), (first["fight"], True, -1), (first["fight"], None, None)):
            with self.assertRaises(Refused):
                self.w.apply(self.x.settle, rid, *bad)
        self.no(A, "dungeon.leave")
        self.assertEqual(self.w.apply(self.x.settle, rid, first["fight"], False, 30), {})
        second = self.w.apply(self.x.begin, rid, True)
        self.assertEqual(second["encounter"], first["encounter"])
        with self.assertRaises(Refused):               # l'issue du premier essai arrive en retard
            self.w.apply(self.x.settle, rid, first["fight"], True, 60)
        self.assertIn(A, self.w.apply(self.x.settle, rid, second["fight"], True, 60))
        with self.assertRaises(Refused):
            self.w.apply(self.x.settle, rid, second["fight"], True, 60)

    def test_solo_run_pays_once_a_day(self):
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        before = self.w.gold[A]
        for _ in range(4):
            self.play(rid)
        self.assertEqual(self.x.runs[rid].over, "cleared")
        self.assertGreater(self.w.gold[A], before)
        self.assertIn("dg_absent_house", self.x.cleared[A])
        again, gold = self.do(A, "dungeon.enter", "dg_absent_house", False), self.w.gold[A]
        self.play(again)
        self.assertEqual(self.w.gold[A], gold, "une seconde visite le même jour aide, mais ne paie pas")
        self.do(A, "dungeon.leave")
        self.w.advance(20)
        self.play(self.do(A, "dungeon.enter", "dg_absent_house", False))
        self.assertGreater(self.w.gold[A], gold)

    def test_a_replayed_room_pays_nothing(self):
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        self.play(rid)
        self.lose(rid)
        self.assertEqual(self.x.runs[rid].index, 1, "la défaite ramène au dernier point de reprise")
        run = self.x.runs[rid]
        run.index = 0                              # même si une salle payée était rejouée
        gold, log = self.w.gold[A], len(self.w.log)
        self.play(rid)
        self.assertEqual((self.w.gold[A], len(self.w.log)), (gold, log))

    def test_no_victory_without_the_engine(self):
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        with self.assertRaises(Refused):
            self.w.apply(self.x.settle, rid)
        self.w.apply(self.x.begin, rid)
        with self.assertRaises(Refused):
            self.w.apply(self.x.settle, rid)       # combat en cours
        with self.assertRaises(Refused):
            self.w.apply(self.x.begin, rid)        # deux combats à la fois
        self.no(A, "dungeon.leave", text="combat")
        self.no(A, "dungeon.settle", rid, text="inconnue")

    def test_entry_rules(self):
        self.no(A, "dungeon.enter", "dg_oath_registry", False, text="entrée")
        self.no(A, "dungeon.enter", "nope", False)
        self.no(A, "dungeon.enter", "dg_absent_house", True, text="2 échecs")
        self.do(A, "dungeon.enter", "dg_absent_house", False)
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="déjà")
        for who in (B, C):
            self.g.truces.set_party(who, "p1")
        self.g.truces.enter(C, "orea_refuge")
        self.no(B, "dungeon.enter", "dg_absent_house", False, text="devant l’entrée")

    def test_raid_refuses_a_lone_player(self):
        self.g.truces.enter(A, "memory_gallery")
        self.no(A, "dungeon.enter", "dg_thousand_names", False, text="de 4 à 8")

    def test_story_mode_opens_after_two_defeats_and_gives_no_loot(self):
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        self.lose(rid)
        self.lose(rid)
        self.do(A, "dungeon.leave")
        gold = self.w.gold[A]
        self.level = 12
        story = self.do(A, "dungeon.enter", "dg_absent_house", True)
        for _ in range(4):
            self.play(story, .75)
        self.assertEqual(self.x.recited[A], {"dg_absent_house"})
        self.assertNotIn(A, self.x.cleared)
        self.assertEqual(self.w.gold[A], gold)
        self.assertFalse(self.x.locked(A, "dg_absent_house"), "l’histoire ne prend pas la récompense du jour")

    def test_leaving_does_not_weaken_the_fight(self):
        party = ["c:p%d" % i for i in range(4)]
        for who in party:
            self.w.levels[who] = 14
            self.g.truces.enter(who, "silent_city")
            self.g.truces.set_party(who, "p4")
            self.do(who, "dungeon.ready", "dg_absent_house")
        rid = self.do(party[0], "dungeon.enter", "dg_absent_house", False)
        full = self.w.apply(self.x.begin, rid)
        hp = max(u.hp_max for u in full.units.values() if u.kind != "player")
        self.x.runs[rid].fight = None
        self.do(party[3], "dungeon.leave")
        less = self.w.apply(self.x.begin, rid)
        self.assertEqual(max(u.hp_max for u in less.units.values() if u.kind != "player"), hp)

    def test_every_story_dungeon_exists(self):
        import json
        from tools.estate.world import DATA
        for path in sorted((DATA / "quest_scripts").glob("*.json")):
            for quest in json.loads(path.read_text("utf-8"))["records"]:
                for step in quest["steps"]:
                    if step.get("dungeon_id"):
                        d = REF.dungeons[step["dungeon_id"]]
                        self.assertEqual(d["zone_id"], step["zone_id"], step["dungeon_id"])
                        if step["kind"] == "dungeon":        # « fight » est une autre scène au même endroit
                            self.assertIn(step["foe_id"], {v["encounters"][-1]["spawn"][0]["creature_id"] for v in REF.versions(d["id"]).values()}, step["dungeon_id"])
                    if step.get("foe_id"):
                        self.assertIn(step["foe_id"], RULES.creatures)


class TideTest(Rare):
    def setUp(self):
        super().setUp()
        self.spots = {A: 0, B: 0, C: 0}
        self.t.near = lambda who, anchor, metres: self.spots.get(who) in (anchor, "all")
        self.t.active = 1000

    def tide(self, n=1, hour=0):
        self.w.now = (28 * n - 1) * 24 + hour
        for who in (A, B, C):
            self.g.truces.enter(who, "halmyre_roofs", confirmed=True)
        self.w.apply(self.t.rise)

    def pick(self, who, token=None):
        token = token or self.t.visible(who)[0]
        self.do(who, "tide.reach", token)
        self.w.advance(self.t.r["gather_s"] * SECOND)
        self.do(who, "tide.gather")

    def test_thirteen_tides_then_never_again(self):
        days = set()
        for hour in range(0, 3 * 365 * 24, 1):
            self.w.now = float(hour)
            if self.t.water():
                days.add((hour // 24 + 1, self.t.water()[0]))
        self.assertEqual([n for _, n in sorted(days)], list(range(1, 14)))
        self.assertEqual(max(days)[0], 364)
        self.w.now = 0.0

    def test_supply_is_fixed_and_shared_with_the_boat(self):
        total = 0
        for k, hour in enumerate(self.t.r["waters_h"]):
            self.tide(1, hour)
            now = (1, k)
            nests = [r for r in self.t.nests.values() if r[:2] == now]
            self.assertEqual(len(nests) + self.t.stock[now], self.t.opened[now])
            total += self.t.opened[now]
            self.t.active = 1000
            count = len(self.t.nests)
            self.w.apply(self.t.rise)
            self.assertEqual(len(self.t.nests), count, "ouvrir deux fois ne crée rien")
        self.assertEqual(total, 12 + 100)

    def test_three_per_tide_whatever_the_path(self):
        self.tide()
        self.spots[A] = "all"
        for _ in range(2):
            self.pick(A)
        self.do(A, "tide.row")
        self.no(A, "tide.haul", text="temps")
        self.w.advance(40 / 60)
        self.assertTrue(self.do(A, "tide.haul"))
        self.no(A, "tide.row", text="assez")
        self.no(A, "tide.reach", self.t.visible(A)[0], text="assez")
        self.assertEqual((self.w.count("p:ana", PEARL), self.w.count(A, PEARL)), (2, 1))

    def test_client_sees_only_near_nests_and_cannot_guess(self):
        self.tide()
        token, row = next(iter(self.t.nests.items()))
        self.spots[A] = (row[2] + 1) % 96
        self.no(A, "tide.reach", token, text="pas de nacre ici")
        self.no(A, "tide.reach", "0" * 32, text="pas de nacre ici")
        self.spots[A] = row[2]
        self.assertIn(token, self.t.visible(A))
        self.g.truces.enter(A, "orea_refuge")
        self.assertEqual(self.t.visible(A), [])
        other = Game(RULES, secret=b"x" * 32, ref=REF)
        other.world.now, other.tides.active = self.w.now, 1000
        other.world.apply(other.tides.rise)
        self.assertFalse(set(other.tides.nests) & set(self.t.nests))

    def test_two_people_one_nest(self):
        self.tide()
        token, row = next(iter(self.t.nests.items()))
        self.spots.update({A: row[2], B: row[2]})
        self.do(A, "tide.reach", token)
        self.do(B, "tide.reach", token)
        self.no(A, "tide.gather", text="décrochée")
        self.w.advance(8 * SECOND)
        self.do(A, "tide.gather")
        self.no(B, "tide.gather", text="plus de nacre")

    def test_a_blow_interrupts(self):
        self.tide()
        self.spots[A] = "all"
        self.do(A, "tide.reach", self.t.visible(A)[0])
        self.w.advance(4 * SECOND)
        self.g.truces.struck(A)
        self.w.advance(4 * SECOND)
        self.no(A, "tide.gather", text="interrompu")
        self.no(A, "tide.reach", self.t.visible(A)[0], text="combat")

    def test_pouch_is_lost_only_to_a_consenting_enemy(self):
        self.tide()
        self.spots[A] = "all"
        self.pick(A)
        self.pick(A)
        with self.assertRaises(Refused):
            self.w.apply(self.t.bank, A)           # pas à l'abri sur les toits
        self.w.advance(1)
        self.assertTrue(self.g.truces.may_hurt(B, A))
        self.w.apply(self.t.defeated, A, B)
        self.assertEqual((self.w.count("p:ana", PEARL), self.w.count("p:bo", PEARL)), (1, 1))
        for who in (A, B):
            self.g.truces.set_party(who, "duo")
        self.w.apply(self.t.defeated, A, B)        # un allié ne peut pas la prendre
        self.assertEqual((self.w.count("p:ana", PEARL), self.w.count("p:bo", PEARL)), (0, 1))
        self.g.truces.enter(B, "orea_refuge")
        self.assertEqual(self.w.apply(self.t.bank, B), 1)
        self.assertEqual(self.w.count(B, PEARL), 1)

    def test_year_two_has_none(self):
        self.w.now = (28 * 14 - 1) * 24
        with self.assertRaises(Refused):
            self.w.apply(self.t.rise)
        self.no(A, "tide.row", text="haute")
        with self.assertRaises(Refused):
            self.w.apply(self.t.lisane, A)

    def test_story_pearls_stay_bound(self):
        self.w.apply(self.t.lisane, A)
        with self.assertRaises(Refused):
            self.w.apply(self.t.lisane, A)
        self.no(A, "market.sell_item", "lisane_pearl", 1, 500, text="ne se vend pas")
        self.give(A, ("amber_sap", 6), ("clean_water", 3))
        self.do(A, "craft.make", "r_skin_pearl_lamp", 1)
        self.no(A, "market.sell_item", "skin_pearl_lamp", 1, 500, text="ne se vend pas")

    def test_pearls_are_traded_not_bought_from_merchants(self):
        self.no(A, "market.buyback", PEARL, 1, text="marchand")
        self.tide()
        self.do(A, "tide.row")
        self.w.advance(1)
        self.do(A, "tide.haul")
        self.no(A, "market.sell_item", PEARL, 1, 900, text="dans une ville")
        self.g.truces.enter(A, "orea_refuge")
        sale = self.do(A, "market.sell_item", PEARL, 1, 900)
        self.g.truces.enter(B, "orea_refuge")
        self.do(B, "market.buy", sale, 900)
        self.assertEqual(self.w.count(B, PEARL), 1)


class LookTest(Rare):
    def test_a_look_changes_no_statistic(self):
        a = self.animal(family="star_lynx")
        before = self.h.ride_stats(a)
        self.give(A, "skin_struck", "skin_yesterday")
        self.do(A, "animal.dress", a.id, "skin_struck")
        self.assertEqual(self.h.ride_stats(a), before)
        self.do(A, "animal.dress", a.id, "skin_yesterday")
        self.assertEqual((a.skin, self.w.count(A, "skin_struck"), self.w.count(A, "skin_yesterday")), ("skin_yesterday", 1, 0))
        self.no(A, "market.sell_animal", a.id, 100, text="apparence")
        self.do(A, "animal.undress", a.id)
        self.do(A, "market.sell_animal", a.id, 100)

    def test_wrong_species_or_missing_look(self):
        a = self.animal(family="caravan_beast")
        self.give(A, "skin_struck")
        self.no(A, "animal.dress", a.id, "skin_struck", text="ne lui va pas")
        self.no(A, "animal.dress", a.id, "skin_sunday", text="Il manque")
        self.no(B, "animal.dress", a.id, "skin_sunday", text="pas à toi")

    def test_event_look_needs_three_days_and_returns_every_year(self):
        go = lambda who, e: self.w.apply(self.g.wardrobe.attended, who, e)
        self.w.now = 0.0
        self.assertIsNone(go(A, "e_13"))
        self.assertIsNone(go(A, "e_13"), "deux passages le même jour comptent une fois")
        self.w.advance(24)
        go(A, "e_13")
        self.w.advance(24)
        self.assertEqual(go(A, "e_13"), "skin_first_feast")
        self.no(A, "market.sell_item", "skin_first_feast", 1, 10, text="ne se vend pas")
        for start, event, skin in ((365, "e_13", None), (365 + 152, "e_06", "skin_lantern_night")):
            self.w.now = start * 24.0
            for day in range(3):
                got = go(B, event)
                self.w.advance(24)
            self.assertEqual(got, skin)
        with self.assertRaises(Refused):
            go(B, "e_12")

    def test_story_mounts_never_feed_the_market(self):
        for reward in RULES.story_mounts:
            for who in (A, B, C):
                if self.h._room(who) >= 2:
                    aid = self.w.apply(self.g.wardrobe.story_mount, who, reward)
                    break
            a = self.h.animals[aid]
            self.assertTrue(a.bound and self.h.adult(a) and self.h.certificate(aid)["bound"])
            self.no(who, "market.sell_animal", aid, 100, text="ne se vend pas")
            with self.assertRaises(Refused):
                self.w.apply(self.g.wardrobe.story_mount, who, reward)
        special = {q["special_reward"] for q in RULES.raw["quests"]["records"] if (q.get("special_reward") or "").startswith("mount_")}
        self.assertLessEqual(special, set(RULES.story_mounts), "une récompense de quête n’a pas de monture")

    def test_young_of_a_story_mount_stay_bound(self):
        plot = next(p for p in RULES.plots.values() if p["type"] == "pen" and RULES.offers[p["offer"]].get("owner") != "guild")
        pen = self.do(A, "estate.buy", plot["id"])
        m, f = self.animal(family="cinder_ram", sex="F"), self.h.animals[self.w.apply(self.g.wardrobe.story_mount, A, "mount_cinder_ram_first")]
        f.sex, f.xp, f.gauges = "M", 100000, {k: 100.0 for k in f.gauges}
        self.no(A, "animal.stud", f.id, 50, text="saillies")
        for a in (m, f):
            self.do(A, "animal.move", a.id, pen)
        self.do(A, "animal.breed", m.id, f.id)
        m.pen = f.pen = None
        young = m.pregnancy[1]
        self.assertTrue(all(y["bound"] for y in young))


class OpenTest(unittest.TestCase):
    """Ce qui s'ouvre à une date ne mène que là où l'histoire a déjà conduit les gens."""
    def level(self, day):
        rows = json.loads((Path(__file__).resolve().parents[2] / "design/data/chapters.json").read_text("utf-8"))["records"]
        return max(r["levels"][1] for r in rows if r["weeks"][0] <= (day + 6) // 7)

    def test_a_trail_never_runs_ahead_of_the_story(self):
        for u in RULES.uniques.values():
            for zone in u["trail_zone_ids"]:
                self.assertLessEqual(RULES.zones[zone]["min_level"], self.level(u["open_day"]), (u["id"], zone))
        self.assertGreaterEqual(RULES.uniques["unique_half_turn"]["open_day"], 7 * 49 + 1)    # la Lisière s'ouvre en semaine 50

    def test_the_boat_leaves_from_a_quay_open_to_everyone(self):
        quays = [RULES.zones[z] for z in RULES.rarities["tide"]["boat_zone_ids"]]
        self.assertTrue(any(z["risk"] == "safe" and z["min_level"] <= 12 for z in quays))


class TrailTest(Rare):
    UID = "unique_old_tide"

    def setUp(self):
        super().setUp()
        self.tr = self.g.trails
        self.w.now = (RULES.uniques[self.UID]["open_day"] - 1) * 24.0
        self.commit = self.w.apply(self.tr.announce, self.UID)

    def finish(self, *people):
        for zone in RULES.uniques[self.UID]["trail_zone_ids"]:
            for who in people:
                self.w.apply(self.tr.follow, who, self.UID, zone)
            self.w.advance(6)

    def test_draw_can_be_checked_by_anyone(self):
        self.finish(A, B, C)
        with self.assertRaises(Refused):
            self.w.apply(self.tr.draw, self.UID)    # pas avant la fin
        self.assertNotIn("secret", self.tr.published[self.UID])
        self.w.advance(RULES.rarities["rules"]["trail_h"])
        proof = self.w.apply(self.tr.draw, self.UID)
        self.assertEqual(proof["commitment"], self.commit)
        self.assertTrue(verify(self.UID, proof))
        others = [w for w in (A, B, C) if w != proof["winner"]]
        self.assertFalse(verify(self.UID, {**proof, "winner": others[0]}))
        self.assertFalse(verify(self.UID, {**proof, "entrants": tuple(sorted(others))}))
        self.assertFalse(verify(self.UID, {**proof, "secret": hashlib.sha256(b"autre").hexdigest()}))
        with self.assertRaises(Refused):
            self.w.apply(self.tr.draw, self.UID)    # un seul tirage
        self.no(others[0], "trail.claim", self.UID, text="quelqu’un d’autre")
        aid = self.do(proof["winner"], "trail.claim", self.UID)
        self.no(proof["winner"], "trail.claim", self.UID, text="déjà avec toi")
        self.no(proof["winner"], "animal.release", aid, text="reste avec toi")
        self.no(proof["winner"], "market.sell_animal", aid, 9999, text="ne se vend pas")
        self.assertEqual(self.w.count(others[0], RULES.uniques[self.UID]["skin_id"]), 1, "tout le monde garde l’empreinte")

    def test_one_entry_per_account(self):
        self.tr.account = lambda who: "compte1" if who in (A, B) else who
        self.finish(A)
        with self.assertRaises(Refused):
            self.w.apply(self.tr.follow, B, self.UID, RULES.uniques[self.UID]["trail_zone_ids"][0])
        self.assertEqual(self.tr.entrants[self.UID], {"compte1": A})

    def test_no_shortcut(self):
        zones = RULES.uniques[self.UID]["trail_zone_ids"]
        for zone in ("silent_city", zones[1]):
            with self.assertRaises(Refused):
                self.w.apply(self.tr.follow, A, self.UID, zone)
        self.w.apply(self.tr.follow, A, self.UID, zones[0])
        with self.assertRaises(Refused):
            self.w.apply(self.tr.follow, A, self.UID, zones[1])    # six heures entre deux traces
        with self.assertRaises(Refused):
            self.w.apply(self.tr.announce, "unique_half_turn")     # pas encore ouverte

    def test_draw_is_fair_and_empty_draw_is_clean(self):
        seen = Counter(fair_index(KEY, "essai|%d" % i, 7) for i in range(14000))
        self.assertTrue(all(abs(n - 2000) < 200 for n in seen.values()), seen)
        self.w.advance(RULES.rarities["rules"]["trail_h"])
        proof = self.w.apply(self.tr.draw, self.UID)
        self.assertIsNone(proof["winner"])
        self.assertTrue(verify(self.UID, proof))
        self.no(A, "trail.claim", self.UID)


class WorkshopTest(Rare):
    def test_craft_is_all_or_nothing(self):
        self.give(A, ("living_fiber", 100), ("ore_fragment", 7))
        self.no(A, "craft.make", "r_craft_bench", 1, text="métier")
        self.g.workshop.made[(A, "woodwork")] = 5
        self.no(A, "craft.make", "r_craft_bench", 1, text="Il manque")
        self.give(A, "ore_fragment")
        gold = self.w.gold[A]
        self.do(A, "craft.make", "r_craft_bench", 1)
        self.assertEqual((self.w.count(A, "craft_bench"), self.w.count(A, "ore_fragment"), gold - self.w.gold[A]), (1, 0, 10))
        for bad in (0, -1, 51, True, 1.0):
            self.no(A, "craft.make", "r_craft_bench", bad)

    def test_merchant_purse_empties(self):
        self.w.levels[A] = 10
        self.give(A, ("ore_fragment", 99999))
        purse = self.g.market.daily_purse(A)
        self.assertEqual(purse, 15)
        self.do(A, "market.buyback", "ore_fragment", purse * 4 // 3)
        self.no(A, "market.buyback", "ore_fragment", 4, text="aujourd’hui")
        self.w.advance(24)
        self.do(A, "market.buyback", "ore_fragment", 4)


class VoiceTest(Rare):
    def setUp(self):
        super().setUp()
        for i, who in enumerate((A, B, C)):
            self.g.truces.enter(who, "seed_fold")
            self.v.place[who] = ("seed_fold", 3.0 * i, 0.0)

    def test_silent_until_both_agree(self):
        self.no(A, "voice.talk", "speech", text="Active")
        self.do(A, "voice.set", True, False)
        self.do(A, "voice.talk", "speech")
        self.assertEqual(self.v.gain(A, B), 0)
        self.do(B, "voice.set", True, False)
        self.assertEqual(self.v.gain(A, B), 1)
        self.assertEqual(self.v.mix(C), [])
        self.do(B, "voice.set", False, False)
        self.assertEqual(self.v.gain(A, B), 0)

    def open(self, *people, foes=False):
        for who in people:
            self.do(who, "voice.set", True, foes)

    def test_distance_walls_and_instances(self):
        self.open(A, B)
        self.do(A, "voice.talk", "speech")
        last = 1.1
        for x in (1, 5, 9, 13, 15.9):
            self.v.place[B] = ("seed_fold", float(x), 0.0)
            now = self.v.gain(A, B)
            self.assertTrue(0 < now <= last, x)
            last = now
        self.v.place[B] = ("seed_fold", 16.0, 0.0)
        self.assertEqual(self.v.gain(A, B), 0)
        self.v.place[B] = ("e5", 1.0, 0.0)
        self.assertEqual(self.v.gain(A, B), 0, "une autre instance n’entend rien")
        self.v.place[B] = ("seed_fold", 1.0, 0.0)
        self.v.walls = lambda a, b: 2
        self.assertLess(self.v.gain(A, B), .15)

    def test_mute_is_mine_and_block_is_both(self):
        self.open(A, B)
        for who in (A, B):
            self.do(who, "voice.talk", "speech")
        self.do(B, "voice.mute", A, True)
        self.assertEqual((self.v.gain(A, B), self.v.gain(B, A)), (0, 1))
        self.do(B, "voice.mute", A, False)
        self.do(B, "voice.block", A, True)
        self.assertEqual((self.v.gain(A, B), self.v.gain(B, A)), (0, 0))

    def test_enemies_need_both_to_agree(self):
        for who in (A, B):
            self.g.truces.enter(who, "echo_arena", confirmed=True)
        self.w.advance(1)
        self.open(A, foes=True)
        self.open(B)
        self.do(A, "voice.talk", "speech")
        self.assertEqual(self.v.gain(A, B), 0)
        self.open(B, foes=True)
        self.assertEqual(self.v.gain(A, B), 1)

    def test_shout_is_rare_and_short(self):
        self.open(A, B)
        self.v.place[B] = ("seed_fold", 25.0, 0.0)
        self.do(A, "voice.talk", "speech")
        self.assertEqual(self.v.gain(A, B), 0)
        self.do(A, "voice.talk", "shout")
        self.assertGreater(self.v.gain(A, B), 0)
        self.w.advance(6 * SECOND)
        self.assertEqual(self.v.gain(A, B), 0)
        self.no(A, "voice.talk", "shout", text="souffle")
        self.g.truces.enter(A, "orea_refuge")
        self.no(A, "voice.talk", "shout", text="ne crie pas ici")

    def test_crowd_keeps_the_nearest_voices(self):
        crowd = ["c:v%02d" % i for i in range(30)]
        self.open(A)
        for i, who in enumerate(crowd):
            self.w.levels[who] = 10
            self.g.truces.enter(who, "seed_fold")
            self.v.place[who] = ("seed_fold", 0.0, 4.5 + i * .3)
            self.open(who)
            self.do(who, "voice.talk", "speech")
        self.assertEqual([s for s, _ in self.v.mix(A)], crowd[:12])

    def test_reports_need_unrelated_people_who_heard(self):
        people = ["c:r%d" % i for i in range(9)]
        self.open(A)
        for who in people:
            self.w.levels[who] = 10
            self.g.truces.enter(who, "seed_fold")
            self.v.place[who] = ("seed_fold", 1.0, 1.0)
            self.open(who)
        self.no(B, "voice.report", A, text="entendue")
        self.do(A, "voice.talk", "speech")
        for who in people:
            self.v.mix(who)
        for who in people[:5]:
            self.g.truces.set_party(who, "meute")
        for who in people[:5]:
            self.assertFalse(self.do(who, "voice.report", A), "un groupe entier compte pour une voix")
        self.no(people[0], "voice.report", A, text="déjà")
        for who in people[5:8]:
            self.assertFalse(self.do(who, "voice.report", A))
        self.assertTrue(self.do(people[8], "voice.report", A))
        self.assertEqual(self.v.gain(A, B), 0)
        self.no(A, "voice.talk", "speech", text="coupée")
        self.w.advance(1.01)
        self.do(A, "voice.talk", "speech")
        self.assertEqual(len(independent(self.v.reports[A])), 5)

    def test_new_characters_wait(self):
        self.w.levels["c:new"] = 4
        self.no("c:new", "voice.set", True, False, text="niveau 5")


class SecretTest(unittest.TestCase):
    def test_short_secret_is_refused_and_default_is_random(self):
        with self.assertRaises(Refused):
            Game(RULES, secret=b"court", ref=REF)
        self.assertNotEqual(Game(RULES, ref=REF).tides.secret, Game(RULES, ref=REF).tides.secret)


if __name__ == "__main__":
    unittest.main()
