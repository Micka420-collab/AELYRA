"""Règles qui protègent les joueurs : une par essai, vérifiée du côté du serveur."""
from collections import Counter
import hashlib
import hmac
from itertools import combinations
import json
from pathlib import Path
from random import Random
import unittest

from tests.estate.test_bank import BANK, City, ORE
from tests.estate.test_estate import A, B, C, RULES, Base
from tests.estate.test_rarity import KEY, PEARL, REF, Rare, SECOND
from tools.combat.bots import make
from tools.combat.dice import Dice
from tools.combat.engine import Combat
from tools.combat.loot import LootLedger
from tools.estate import check
from tools.estate.game import COMMANDS, Game
from tools.estate.guild import clean_name, folded
from tools.estate.rarity import draw_index
from tools.estate.voice import independent
from tools.estate.world import MAX_AMOUNT, Refused, Rules

D, E = "c:dan", "c:eve"
HOLD = RULES.economy["market_hold"]
ROOT = Path(__file__).resolve().parents[2]
AGE = BANK["guild_two_keys"]["rank_age_h"]
HARE = "fold_hare"


class ChanceTest(unittest.TestCase):
    """Le hasard qui a de la valeur ne se devine pas et ne se retente pas."""

    def test_two_servers_never_share_their_luck(self):
        draw = lambda g: [g.world.rng.next() for _ in range(4)]
        self.assertNotEqual(draw(Game(RULES, ref=REF)), draw(Game(RULES, ref=REF)))
        self.assertNotEqual(draw(Game(RULES, secret=KEY, ref=REF)), draw(Game(RULES, secret=KEY, ref=REF)), "même après un redémarrage")
        self.assertEqual(draw(Game(RULES, seed=1, ref=REF)), draw(Game(RULES, seed=1, ref=REF)), "une graine rend un essai rejouable")

    def test_draws_need_the_secret(self):
        a, b = Dice(b"a" * 32, "x"), Dice(b"b" * 32, "x")
        self.assertFalse(set(a.next() for _ in range(200)) & set(b.next() for _ in range(200)))
        self.assertNotEqual(Dice(b"a" * 32, "x").next(), Dice(b"a" * 32, "y").next())
        rows = [Dice(b"a" * 32, "z").at(i).next() for i in range(20000)]
        self.assertTrue(all(0 <= x < 1 for x in rows))
        for k in range(10):
            self.assertAlmostEqual(sum(k <= x * 10 < k + 1 for x in rows) / 20000, .1, delta=.01)

    def test_a_fight_tells_nothing_about_the_rest(self):
        """La graine donnée à un combat est petite, donc connue de qui insiste : elle ne doit mener à rien d'autre."""
        dice = Dice(b"a" * 32, "x")
        seeds = [dice.seed() for _ in range(300)]
        self.assertEqual(len(set(seeds)), 300)
        self.assertTrue(all(0 < s < 2 ** 32 for s in seeds))
        fight = Combat(REF, seeds[0])
        after = {fight.rng.next() for _ in range(5000)}
        self.assertFalse(after & {dice.next() for _ in range(5000)})

    def test_loot_belongs_to_the_encounter(self):
        """Attendre, perdre ou tirer autre chose avant ne change pas le butin d'une rencontre."""
        def loot(before):
            dice = Dice(b"a" * 32, "x")
            for _ in range(before):
                dice.next()
            return [LootLedger(REF, dice).claim("k%d" % i, A, "forget_watcher", "blade") for i in range(40)]
        self.assertEqual(loot(0), loot(17))
        self.assertGreater(len(set(loot(0))), 10)

    def test_rates_match_the_tables(self):
        """Vingt mille tirages par créature rendent les chances écrites dans les données."""
        for creature in ("tide_warden", "forget_watcher"):
            table, dice, seen, n = REF.loot_by_creature[creature], Dice(b"a" * 32, creature), Counter(), 20000
            gold = set()
            for i in range(n):
                got = LootLedger(REF, dice).claim(i, A, creature, "blade")      # registre neuf : la garantie ne joue pas
                gold.add(got[0])
                for item, qty in got[1]:
                    seen[item] += 1
                    rows = [e for r in table["rolls"] for e in r["entries"] if e["item_id"] == item]
                    self.assertTrue(any(e["min_qty"] <= qty <= e["max_qty"] for e in rows), item)
            self.assertEqual((min(gold), max(gold)), (table["gold_min"], table["gold_max"]))
            for roll in table["rolls"]:
                shared = [e["item_id"] for r in table["rolls"] if r is not roll for e in r["entries"]]
                if not any(e["item_id"] in shared for e in roll["entries"]):
                    self.assertAlmostEqual(sum(seen[e["item_id"]] for e in roll["entries"]) / n, roll["chance"], delta=.012, msg=(creature, roll["id"]))


class SettingsTest(unittest.TestCase):
    """Réglages acceptés le 30 décembre 2026. En changer un se décide : relancer les simulations, puis mettre cette page à jour."""

    def test_agreed_settings(self):
        r, e, v, b = RULES.rarities, RULES.economy, RULES.voice["rules"], RULES.breeding["rules"]
        t = RULES.estate["truce"]
        self.assertEqual([r["tide"][k] for k in ("per_person", "reveal_m", "boat_share", "boat_min", "gather_s", "min_level", "nests_base", "nests_per_active")], [3, 25, .35, 40, 8, 12, 12, .1])
        self.assertEqual([v[k] for k in ("reports_to_silence", "silence_h", "speakers_max", "reports_per_day", "report_window_s")], [5, 1, 12, 5, 120])
        self.assertEqual([t[k] for k in ("former_ally_s", "entry_protection_s", "entry_protection_every_s", "entry_protection_calm_s", "enable_delay_s")], [60, 15, 300, 60, 10])
        self.assertEqual([e["wild"][k] for k in ("purse_base_gold", "purse_per_level_gold", "purse_days_per_week")] + [e["works"]["max_share"], e["repair"]["gold_per_level_hour"], e["repair"]["kill_s"]], [8, 1, 5, .1, .9, 48])
        self.assertEqual([b["breed"][k] for k in ("mutation_chance", "mutation_up", "twin_chance", "kinship_max", "fee_gold", "cooldown_h")] + [b["marks"]["inherit_chance"], b["tame"]["attempts_per_day"]], [.06, .6, .06, .125, 6, 48, .3, 3])
        self.assertEqual([a["chance"] for a in RULES.mounts["rules"]["strains"]["awakenings"]] + [RULES.mounts["rules"]["strains"]["pollen_mult"]], [.1, .05, 2])
        self.assertEqual([RULES.estate["refund_ratio"], RULES.food["rules"]["bonus_cap"], r["rules"]["trail_h"], r["rules"]["trail_step_min_h"]], [.5, .08, 336, 6])
        for d in REF.dungeons.values():
            self.assertEqual((d["loot_lock_h"] >= 20, d["potions_per_encounter"] <= 2, d["story_mode"] is None or d["story_mode"]["after_failures"] == 2), (True, True, True), d["id"])


class ShapeTest(Base):
    def test_oversized_requests_are_refused_before_any_work(self):
        deep = []
        for _ in range(50000):
            deep = [deep]
        big = 10 ** 6000
        bad = (big, -big, MAX_AMOUNT + 1, deep, [deep], [[1, [2]]], [[1] * 9], ["x" * 81], [[big]], [None], [{}], [["x", b"y"]], ["a"] * 201)
        for command, (_, _, form) in COMMANDS.items():
            letters = form.replace("/", "")
            for value in bad:
                for at in range(len(letters)):
                    args = [{"s": "a", "o": None, "i": 1, "n": None, "b": True, "l": []}[c] for c in letters]
                    args[at] = value
                    with self.assertRaises(Refused):
                        self.do(A, command, *args)
        for key in ("9" * 5000 + ":a", "0:" + "x" * 5000, "", ":", "a:b"):
            with self.assertRaises(Refused):
                self.g.do(key, A, "guild.leave")

    def test_trophies_are_names(self):
        self.guild()
        self.do(A, "estate.buy", "plot_orea_refuge_guild_hq_01")
        for rows in ([[1]], [["x"]], ["inconnu"], [["a", "b"]]):
            self.no(A, "guild.exhibit", rows)


class NameTest(Base):
    def test_one_alphabet_per_name(self):
        for name in ("Les Veilleurs", "Œuvre d’Ys", "Équipe 7", "Стражи", "Φύλακες", "見張りの塔", "Đà Lạt"):
            self.assertEqual(clean_name(name), name)
        for name in ("L\u0435s Veilleurs", "Les V\u03b5illeurs", "Les\u200b Veilleurs", "\uff2ces Veilleurs", "Les Veilleurs\u00b2", "\u029fes Veilleurs", "Les Veilleurs\u0301\u0302\u0303", "777", "٣٣٣ abc",
                     "\u115f\u1160\u115f", "\u1160" * 24, "한글\u115f", "Les\u1160Veilleurs", "\u3164" * 4, "\uffa0" * 4):      # remplissages sans dessin
            with self.assertRaises(Refused, msg=name):
                clean_name(name)

    def test_look_alike_names_are_taken(self):
        self.assertEqual(len({folded(x) for x in ("Les Veilleurs", "LES VEILLEURS", "Lés-Veilleurs", "Les Vei11eurs", "Les VeiIIeurs")}), 1)
        self.assertEqual(folded("COCA"), folded("\u0421\u041e\u0421\u0410"))
        self.do(A, "guild.create", "Les Veilleurs")
        self.no(B, "guild.create", "Les VeiIIeurs", text="déjà pris")


class PenTest(Base):
    def herd(self):
        gid = self.guild(B, C)
        pid = self.do(A, "estate.buy", "plot_orea_heights_pen_02")
        for who in (B, C):
            self.do(A, "guild.promote", who, "officer")
        f, m = self.animal(B, sex="F"), self.animal(B, sex="M")
        for a in (f, m):
            self.do(B, "animal.move", a.id, pid)
        return gid, pid, f, m

    def test_leaving_the_guild_frees_its_pens(self):
        _, pid, f, m = self.herd()
        self.do(B, "guild.leave")
        self.assertEqual((self.h.inside(pid), f.away, m.away, f.owner), ([], True, True, B))
        for command, args in (("animal.care", (f.id,)), ("animal.breed", (f.id, m.id)), ("market.sell_animal", (f.id, 50)), ("animal.collect", (f.id,))):
            self.no(B, command, *args, text="relais")
        self.do(A, "estate.sell", pid)
        hungry, grown = dict(f.gauges), f.growth
        self.w.advance(400 * 24)
        self.do(B, "animal.move", f.id, None)              # il l'attendait, le temps ne s'y est pas écoulé
        self.assertEqual((f.away, f.gauges, f.growth), (False, hungry, grown))
        self.do(B, "animal.care", f.id)

    def test_waiting_animals_come_first(self):
        _, pid, f, m = self.herd()
        self.do(A, "guild.kick", B)
        self.give(B, "song_lure")
        self.no(B, "animal.tame", "lichen_veil", "song_lure", text="relais")
        other = self.animal(C)
        sale = self.do(C, "market.sell_animal", other.id, 50)
        self.no(B, "market.buy", sale, 50, text="relais")
        self.do(B, "animal.release", m.id)                 # on peut aussi lui rendre sa liberté
        self.do(B, "animal.move", f.id, None)
        self.do(B, "market.buy", sale, 50)

    def test_a_lower_rank_closes_the_pen_to_new_litters(self):
        _, pid, f, m = self.herd()
        self.do(A, "guild.promote", B, "recruit")
        if "pens" not in RULES.ranks["recruit"]["permissions"]:
            self.no(B, "animal.breed", f.id, m.id, text="n’est pas à toi")

    def test_looking_often_changes_nothing(self):
        """Une visite par heure ou une seule au bout d'un mois : même croissance, mêmes jauges, même récolte."""
        short = min(RULES.objects.values(), key=lambda row: row["life_h"])["id"]      # usé bien avant la fin du mois
        self.assertLess(RULES.objects[short]["life_h"], 720)
        for food, objects, item in ((60.0, 0, short), (100.0, 2, "pen_course"), (41.0, 1, "pen_course"), (90.0, 1, short)):
            seen = []
            for who, steps in ((A, 1), (B, 30), (C, 720)):
                pid = self.do(who, "estate.buy", "plot_orea_heights_pen_01")
                a = self.animal(who, family=HARE, ready=False)
                a.gauges["satiety"], a.growth = food, 0.0
                self.give(who, (item, 2))
                for _ in range(objects):
                    self.do(who, "pen.object", pid, item)
                self.do(who, "animal.move", a.id, pid)
                seen.append((a, steps, pid, self.w.now))
            for hour in range(1, 721):
                self.w.advance(1)
                for a, steps, *_ in seen:
                    if hour % (720 // steps) == 0:
                        self.w.apply(self.h.mine, a.owner, a.id)
            rows = [(a.growth, a.product, *a.gauges.values()) for a, *_ in seen]
            for other in rows[1:]:
                for x, y in zip(rows[0], other):
                    self.assertAlmostEqual(x, y, places=6)
            for a, *_, pid, _ in seen:
                self.do(a.owner, "animal.release", a.id)
                self.do(a.owner, "estate.sell", pid)

    def test_a_worn_object_stops_helping(self):
        """Un parcours usé ne sert plus : seules ses heures de vie comptent."""
        item, row = "pen_course", RULES.objects["pen_course"]
        slope = RULES.breeding["rules"]["gauges"][row["gauge"]]["per_h"]
        pid, a = self.pen(size=1), self.animal(ready=False)
        self.give(A, item)
        self.do(A, "pen.object", pid, item)
        self.do(A, "animal.move", a.id, pid)
        self.w.advance(row["life_h"] - 1)
        self.w.apply(self.h.mine, A, a.id)
        a.gauges[row["gauge"]] = 90.0
        self.w.advance(5)                                  # une heure avec, quatre sans
        self.w.apply(self.h.mine, A, a.id)
        self.assertAlmostEqual(a.gauges[row["gauge"]], min(100, 90 + slope + row["per_h"]) + 4 * slope)

    def test_the_register_matches_the_animals(self):
        """Le registre par enclos et par maître dit toujours la même chose qu'un parcours complet, annulations comprises."""
        rng, (gid, pid, *_) = Random(4), self.herd()
        self.give(A, ("song_lure", 60))
        for step in range(600):
            who, a = rng.choice((A, B, C)), rng.choice(list(self.h.animals.values()) or [None])
            command, args = rng.choice((("animal.move", (a.id, rng.choice((None, pid)))), ("animal.tame", ("caravan_beast", "song_lure")), ("animal.release", (a.id,)), ("market.sell_animal", (a.id, 5)),
                                        ("market.buy", (rng.choice(list(self.g.market.open) or ["s0"]), 5)), ("animal.care", (a.id,))))
            try:
                self.do(who, command, *args)
            except Refused:
                pass
            if rng.random() < .1:
                with self.assertRaises(ZeroDivisionError):
                    self.w.apply(self.half_done, a)
            self.w.advance(rng.choice((0, 0, 3)))
            if len(self.h.animals) < 4:
                self.animal(rng.choice((A, B, C)))
            for owner in (A, B, C, "g:" + gid):
                self.assertEqual({x.id for x in self.h.of(owner)}, {x.id for x in self.h.animals.values() if x.owner == owner})
            self.assertEqual({x.id for x in self.h.inside(pid)}, {x.id for x in self.h.animals.values() if x.pen == pid})

    def half_done(self, a):
        self.w.touch(a)
        a.owner, a.pen = C, None
        self.w.assign(self.h.animals, a.id, None)
        1 / 0

    def test_care_costs_the_same_on_a_full_server(self):
        """Un soin ne regarde que l'enclos de l'animal, quel que soit le nombre d'animaux du serveur."""
        a = self.animal()
        for i in range(3000):
            self.w.apply(self.h.wild, HARE, "c:p%d" % i)
        seen = []
        real = self.h.animals

        class Watched(dict):
            def values(self):
                seen.append("tous")
                return super().values()
        self.h.animals = Watched(real)
        self.do(A, "animal.care", a.id)
        self.do(A, "estate.buy", "plot_orea_heights_pen_01")
        self.do(A, "animal.move", a.id, next(iter(self.h.pens)))
        self.h.animals = real
        self.assertEqual(seen, [])


class LitterTest(Base):
    """Ce que coûte une portée, et à qui vont les petits."""

    def test_the_price_of_a_litter(self):
        cost, fee, pollen = RULES.breeding["rules"]["breed"]["cost"], RULES.breeding["rules"]["breed"]["fee_gold"], RULES.mounts["rules"]["strains"]["pollen_item"]
        self.assertEqual((cost["rest"], cost["spark"], fee), (40, 50, 6))
        _, f, m = self.couple()
        self.no(A, "animal.breed", f.id, m.id, True)
        self.give(A, (pollen, 2))
        gold, burned = self.w.gold[A], self.w.burned
        self.do(A, "animal.breed", f.id, m.id, True)
        self.assertEqual((gold - self.w.gold[A], self.w.burned - burned, self.w.count(A, pollen)), (fee, fee, 1))
        for a in (f, m):
            self.assertEqual((a.litters, a.gauges["rest"], a.gauges["spark"]), (1, 100 - cost["rest"], 100 - cost["spark"]))

    def test_a_male_for_sale_is_no_longer_offered(self):
        _, f, _ = self.couple()
        male = self.animal(B, sex="M")
        self.do(B, "animal.stud", male.id, 50)
        self.do(B, "market.sell_animal", male.id, 900)
        self.no(A, "animal.breed", f.id, male.id, False, 50, text="proposé")

    def test_the_young_belong_to_the_mothers_owner(self):
        """Dans un enclos de guilde, la personne qui accueille la naissance ne garde pas les petits."""
        gid = self.guild(B)
        self.do(A, "guild.promote", B, "member")
        pid = self.do(A, "estate.buy", "plot_flank_pastures_pen_03")
        f, m = self.animal("g:" + gid, sex="F"), self.animal("g:" + gid, sex="M")
        for a in (f, m):
            self.do(B, "animal.move", a.id, pid)
        self.w.advance(self.do(B, "animal.breed", f.id, m.id) - self.w.now + 1e-6)
        before = set(self.h.animals)
        self.do(B, "animal.birth", f.id)
        young = [self.h.animals[i] for i in set(self.h.animals) - before]
        self.assertTrue(young)
        self.assertEqual({a.owner for a in young}, {"g:" + gid})

    def test_going_back_to_the_first_skin_uses_it(self):
        a, item = self.animal(), RULES.mounts["rules"]["evolution"]["revert_item"]
        self.give(A, "molt_shard_stone", (item, 1))
        self.do(A, "animal.evolve", a.id, "a")
        self.do(A, "animal.revert", a.id)
        self.assertEqual(self.w.count(A, item), 0)


class FeastTest(Base):
    def test_a_feast_reaches_only_the_table(self):
        self.give(A, "vigil_feast")
        for who in (A, B, C):
            self.g.truces.set_party(who, "p1")
        radius = RULES.meals["vigil_feast"]["shared"]["radius_m"]
        far = {B: radius - 1, C: radius + 1}
        self.g.kitchen.near = lambda a, b, metres: far[b] <= metres
        self.assertEqual(self.do(A, "meal.eat", "vigil_feast"), (A, B))
        self.assertEqual(self.g.kitchen.effects(C), {})

    def test_no_meal_beats_the_cap(self):
        """Même une recette mal réglée ne donne pas plus que le plafond."""
        self.give(A, "warm_broth")
        self.do(A, "meal.eat", "warm_broth")
        self.g.kitchen.effects = lambda who: {"hp": 5}
        self.assertAlmostEqual(self.g.kitchen.prepare(A, {"hp": 100.0})["hp"], 100 * (1 + RULES.food["rules"]["bonus_cap"]))


class HomeTest(Base):
    def test_every_room_and_finish_is_paid_and_half_refunded(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_03")
        estate = self.g.estates.owned[e]
        room = next(r for r in RULES.offers[estate.offer]["rooms"] if r["id"] == "garden")
        style = next(x for x in RULES.estate["styles"]["floors"] if x["id"] == "mosaic")
        self.assertTrue(room["price_gold"] > 0 and style["price_gold"] > 0)
        paid, gold = estate.paid, self.w.gold[A]
        self.do(A, "estate.room", e, "garden")
        self.assertEqual((self.w.gold[A], estate.paid), (gold - room["price_gold"], paid + room["price_gold"]))
        self.do(A, "estate.style", e, "garden", "floors", "mosaic")
        self.do(A, "estate.style", e, "garden", "floors", "mosaic")       # déjà posé : rien à payer
        gold -= room["price_gold"] + style["price_gold"]
        self.assertEqual(self.w.gold[A], gold)
        self.do(A, "estate.sell", e)
        self.assertEqual(self.w.gold[A], gold + int((paid + room["price_gold"]) * RULES.estate["refund_ratio"]))

    def test_growing_a_pen_is_paid(self):
        e = self.do(A, "estate.buy", "plot_orea_heights_pen_01")
        estate = self.g.estates.owned[e]
        after = next(o for o in RULES.offers.values() if o.get("upgrade_from") == estate.offer)
        gold, paid = self.w.gold[A], estate.paid
        self.do(A, "estate.upgrade", e)
        self.assertEqual((self.w.gold[A], estate.paid, estate.offer), (gold - after["price_gold"], paid + after["price_gold"], after["id"]))

    def test_the_guest_list_is_bounded(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        most = RULES.estate["friends_max"]
        for n in range(most):
            self.do(A, "estate.friend", e, "c:ami%d" % n, True)
        self.no(A, "estate.friend", e, "c:ami%d" % most, True, text="pleine")

    def test_walls_see_the_rotation(self):
        """Une pièce longue tient le long du mur, pas en travers."""
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        room = RULES.offers[self.g.estates.owned[e].offer]["rooms"][0]
        item, piece = max(((i, f) for i, f in RULES.furniture.items() if not f["rug"]), key=lambda row: abs(row[1]["w"] - row[1]["d"]))
        self.assertGreater(abs(piece["w"] - piece["d"]), .5)
        self.give(A, item)
        flat, turned = (0, 90) if piece["w"] < piece["d"] else (90, 0)       # étroite dans la largeur, puis tournée
        x = room["width_m"] / 2 - min(piece["w"], piece["d"]) / 2 - .01
        self.do(A, "estate.furnish", e, "main", [[item, x, 0, flat]])
        self.no(A, "estate.furnish", e, "main", [[item, x, 0, turned]], text="mur")

    def test_a_home_open_to_the_guild(self):
        e = self.do(A, "estate.buy", "plot_orea_quay_house_01")
        self.do(A, "estate.access", e, "guild")
        enter = lambda who: self.g.estates.can_enter(who, e)
        self.assertEqual((enter(A), enter(B)), (True, False))              # sans guilde, personne d'autre
        self.guild(B)
        self.assertEqual((enter(B), enter(C)), (True, False))
        other = self.do(C, "guild.create", "Les Autres")
        self.assertIsNotNone(other)
        self.assertFalse(enter(C))


class LockTest(City):
    def test_a_locked_account_shares_nothing(self):
        vid = self.do(A, "coffer.open", "me", "Mon coffre")
        self.give(A, (ORE, 50))
        self.do(A, "coffer.put", vid, ORE, 50)
        self.do(A, "coffer.share", vid, B, "take")
        self.do(A, "bank.guard", True)
        self.no(A, "coffer.share", vid, C, "take", text="verrouillé")
        self.no(A, "coffer.grow", vid, text="verrouillé")
        self.no(A, "coffer.close", vid, text="verrouillé")
        self.no(B, "coffer.take", vid, ORE, 1, text="verrouillé")
        self.do(A, "coffer.share", vid, B, None)           # retirer un droit protège : toujours permis
        self.do(A, "bank.guard", False)
        self.w.advance(BANK["guard"]["release_h"] - 1)
        self.no(A, "coffer.share", vid, C, "take", text="verrouillé")
        self.w.advance(1)
        self.do(A, "coffer.share", vid, C, "take")

    def test_a_locked_account_moves_no_guild_gold(self):
        self.guild(B)
        self.do(A, "guild.deposit_gold", 4000)
        self.do(A, "bank.guard", True)
        for command, args in (("guild.withdraw", (10,)), ("guild.ask", (900,)), ("guild.take", (ORE, 1))):
            self.no(A, command, *args, text="verrouillé")


class GuildGoldTest(City):
    def setUp(self):
        super().setUp()
        self.gid = self.guild(B, C)
        self.do(A, "guild.deposit_gold", 15000)
        self.do(A, "guild.promote", B, "officer")
        self.w.advance(AGE)

    def test_the_rule_of_two_outlives_a_departure(self):
        self.no(A, "guild.withdraw", 5000, text="deuxième")
        self.do(A, "guild.promote", B, "member")
        self.no(A, "guild.withdraw", 5000, text="trois jours")
        self.no(A, "guild.disband")
        self.do(A, "guild.withdraw", 500)
        self.w.advance(AGE)
        self.do(A, "guild.withdraw", 5000)

    def test_a_new_rank_does_not_sign(self):
        self.do(A, "guild.promote", C, "officer")
        rid = self.do(A, "guild.ask", 5000)
        self.no(C, "guild.sign", rid, 5000)
        self.do(B, "guild.sign", rid, 5000)
        self.w.advance(AGE)
        rid = self.do(A, "guild.ask", 5000)
        self.do(C, "guild.sign", rid, 5000)

    def test_an_officer_takes_a_few_piles_a_day(self):
        g = self.gid
        self.w.grant(g.holder, 0, [(ORE, 90000)])
        pile, most = RULES.items[ORE]["stack_limit"], BANK["coffers"]["takes_per_day"]
        self.no(B, "guild.take", ORE, 90000, text="assez pris")
        self.do(B, "guild.take", ORE, pile * (most - 1))
        self.do(B, "guild.take", ORE, 1)
        self.no(B, "guild.take", ORE, 1, text="assez pris")
        self.w.advance(24)
        self.do(B, "guild.take", ORE, 1)
        self.do(A, "guild.take", ORE, pile * (most + 5))   # qui dirige la guilde n'a pas cette limite

    def test_a_new_guild_leader_waits_too(self):
        """Confier la guilde à quelqu'un ne lui ouvre pas le coffre le jour même."""
        self.do(A, "guild.promote", C, "founder")
        self.do(C, "guild.kick", B)
        self.do(C, "guild.kick", A)
        self.no(C, "guild.withdraw", 5000)
        self.no(C, "guild.ask", 5000, text="trop récent")
        self.w.apply(self.w.put, self.gid, "watched", 0.0)
        self.no(C, "guild.withdraw", 5000, text="trop récent")
        self.w.advance(AGE)
        self.no(C, "guild.ask", 5000, text="Personne d’autre")
        self.do(C, "guild.withdraw", 5000)

    def test_only_a_rank_with_the_right_spends(self):
        with self.assertRaises(Refused):
            self.w.apply(self.g.guilds.spend, C, self.gid, 1)

    def test_a_guild_closes_only_when_empty(self):
        for who in (B, C):
            self.do(A, "guild.kick", who)
        self.w.advance(AGE)
        beast = self.animal(self.gid.holder)
        self.no(A, "guild.disband", text="animaux")
        self.w.apply(self.w.assign, self.h.animals, beast.id, None)
        self.w.apply(self.w.assign, self.g.bank.routes, self.gid.holder, ("s1",))
        self.no(A, "guild.disband", text="en route")
        self.w.apply(self.w.assign, self.g.bank.routes, self.gid.holder, None)
        gold = self.w.gold[A] + self.w.gold[self.gid.holder]
        self.do(A, "guild.disband")
        self.assertEqual(self.w.gold[A], gold)

    def test_every_expense_counts_in_the_daily_limit(self):
        limit = RULES.ranks["officer"]["withdraw_per_day"]
        self.do(B, "coffer.open", "guild", "Coffre un")
        self.do(B, "coffer.open", "guild", "Coffre deux")         # 300 or : la journée est faite
        self.assertEqual(limit, 300)
        self.no(B, "coffer.open", "guild", "Coffre trois", text="Limite")
        self.no(B, "guild.withdraw", 1, text="Limite")
        self.no(B, "estate.buy", "plot_orea_refuge_guild_hq_01", text="Limite")
        self.do(A, "estate.buy", "plot_orea_refuge_guild_hq_01")
        self.w.advance(24)
        self.do(B, "guild.withdraw", limit)


class DearSaleTest(City):
    PRICE = 1500

    def sell(self, price, who=A):
        self.give(who, (ORE, 1))
        return self.do(who, "market.sell_item", ORE, 1, price)

    def test_an_ordinary_sale_is_paid_at_once(self):
        lid = self.sell(5)
        self.assertEqual(self.g.market.held(lid), 0)
        before = self.w.gold[A]
        self.do(B, "market.buy", lid, 5)
        self.assertGreater(self.w.gold[A], before)

    def test_a_very_dear_sale_follows_the_rules_of_a_transfer(self):
        lid = self.sell(self.PRICE)
        extra, before, total = self.g.market.held(lid), self.w.gold[A], sum(self.w.gold.values()) + self.w.burned
        self.assertGreater(extra, 1000)
        self.w.levels[B] = 1
        self.no(B, "market.buy", lid, self.PRICE, text="niveau 8")
        self.w.levels[B] = 20
        self.w.levels[C] = 8
        self.no(C, "market.buy", lid, self.PRICE, text="limite")
        self.w.levels[B] = 40
        room = self.b.left(B)
        self.do(B, "market.buy", lid, self.PRICE)
        self.assertEqual(self.b.left(B), room - extra)
        self.assertEqual(self.w.count(B, ORE), 1)
        self.assertEqual(self.w.gold[A], before)
        sid = self.b.routes[A][0]
        self.no(B, "bank.cancel", sid, text="conclu")
        self.w.apply(self.b.deliver)
        self.assertEqual(self.w.gold[self.b.account(A)], 0)
        self.w.advance(HOLD["delay_h"])
        self.w.apply(self.b.deliver)
        self.assertEqual(self.w.gold[self.b.account(A)], self.PRICE - self.PRICE * RULES.economy["market_fee_bps"] // 10000)
        self.assertEqual(sum(self.w.gold.values()) + self.w.burned, total)
        self.assertNotIn(A, self.b.routes)

    def test_the_team_sees_repeated_dear_sales(self):
        for _ in range(BANK["watch"]["dear_sales"]):
            lid = self.sell(600)
            self.do(B, "market.buy", lid, 600)
            self.w.advance(24)
            self.w.apply(self.b.deliver)
        self.assertEqual([row["who"] for row in self.b.signals() if "same_buyer" in row["why"]], [A])


class TinyGuildTest(City):
    def test_keeping_gold_in_a_tiny_guild_costs_the_same(self):
        def bill(inside):
            g = Game(RULES, seed=2, secret=KEY, ref=REF)
            w = g.world
            w.levels[A] = 20
            w.grant(A, 25000)
            g.do("0:a", A, "guild.create", "Seule")
            if inside:
                g.do("0:b", A, "guild.deposit_gold", inside)
                w.now = 1.0
            w.apply(g.bank.keep, A)
            w.advance(168)
            due = g.bank.custody_due(A)
            self.assertEqual(sum(g.bank.custody_due("g:" + x) for x in g.guilds.guilds), 0)
            self.assertEqual(w.apply(g.bank.keep, A), due)
            self.assertEqual(w.audit(), [])
            return due
        self.assertGreater(bill(0), 100)
        self.assertEqual(bill(0), bill(20000))


class PresenceTest(Rare):
    """Donjons : il faut y être, et l'avoir voulu."""

    def setUp(self):
        super().setUp()
        self.x.sheet = lambda who: make(REF, "axe", 14, "legendary")
        for who in (A, B, C):
            self.g.truces.enter(who, "silent_city")

    def pair(self):
        for who in (A, B):
            self.g.truces.set_party(who, "duo")
        self.do(B, "dungeon.ready", "dg_absent_house")
        return self.do(A, "dungeon.enter", "dg_absent_house", False)

    def win(self, rid):
        fight = self.w.apply(self.x.begin, rid)
        for u in fight.units.values():
            if u.kind == "creature":
                u.hp, u.alive = 0, False
        return self.w.apply(self.x.settle, rid)

    def test_leaving_the_zone_is_leaving_the_dungeon(self):
        rid = self.pair()
        self.assertEqual(set(self.win(rid)), {A, B})
        self.g.truces.enter(B, "orea_refuge")
        gold = self.w.gold[B]
        self.assertNotIn(B, self.x.inside)
        for _ in range(3):
            self.assertNotIn(B, self.win(rid))
        self.assertEqual((self.w.gold[B], self.x.cleared.get(B), self.x.runs[rid].over), (gold, None, "cleared"))
        self.assertIn("dg_absent_house", self.x.cleared[A])

    def test_leaving_in_the_middle_of_a_fight(self):
        rid = self.pair()
        fight = self.w.apply(self.x.begin, rid)
        uid = next(u for u, who in self.x.runs[rid].uids.items() if who == B)
        self.g.truces.enter(B, "silent_city")              # même zone : rien ne change
        self.assertIn(B, self.x.inside)
        self.g.truces.enter(B, "orea_refuge")
        self.assertFalse(fight.units[uid].alive)
        self.assertEqual(self.g.hunt.worn[B], RULES.economy["repair"]["defeat_hours"])
        self.g.truces.enter(A, "orea_refuge")
        run = self.x.runs[rid]
        self.assertEqual((run.over, run.fight), ("left", None))
        with self.assertRaises(Refused):
            self.w.apply(self.x.begin, rid)

    def test_nobody_is_taken_along_without_a_word(self):
        for who in (A, B):
            self.g.truces.set_party(who, "duo")
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="prête")
        self.do(B, "dungeon.ready", "dg_absent_house")
        self.g.truces.struck(None, B)
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="en combat")
        self.w.advance(6 / 60)
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="prête")     # l'accord a expiré
        self.do(B, "dungeon.ready", "dg_absent_house")
        self.g.truces.set_party(B, None)
        self.g.truces.set_party(B, "duo2")
        self.g.truces.set_party(A, "duo2")
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="prête")     # donné à un autre groupe
        self.do(B, "dungeon.ready", "dg_absent_house")
        self.do(A, "dungeon.enter", "dg_absent_house", False)
        self.do(B, "dungeon.leave")
        self.do(A, "dungeon.leave")
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="prête")     # un accord ne sert qu'une fois
        self.no(C, "dungeon.ready", "dg_absent_house", text="groupe")

    def test_a_failed_settlement_gives_the_loot_back(self):
        """Une erreur au milieu du règlement annule tout, registre compris : au second essai chacun touche son dû."""
        rid = self.pair()
        fight = self.w.apply(self.x.begin, rid)
        for u in fight.units.values():
            if u.kind == "creature":
                u.hp, u.alive = 0, False
        sheet, calls = self.x.sheet, []

        def broken(who):
            calls.append(who)
            if who == B:
                raise OSError("fiche illisible")
            return sheet(who)
        self.x.sheet, before = broken, self.photo()
        with self.assertRaises(OSError):
            self.w.apply(self.x.settle, rid)
        self.assertEqual(calls[:2], [A, B])
        self.assertEqual((self.photo(), self.x.ledger.claims, self.x.ledger.failures), (before, {}, {}))
        self.x.sheet = sheet
        self.assertEqual(set(self.w.apply(self.x.settle, rid)), {A, B})


class DoorTest(Rare):
    def test_every_door_of_the_map_opens(self):
        """La zone où la carte pose une porte est une zone où la règle laisse entrer."""
        places = [p for p in json.loads((ROOT / "design/data/world/orea.json").read_text("utf-8"))["places"] if p.get("dungeon")]
        self.assertGreaterEqual(len(places), 7)
        for n, place in enumerate(places):
            d, g = REF.dungeons[place["dungeon"]], Game(RULES, seed=n)
            team = ["c:p%d" % k for k in range(d["group_min"])]
            for who in team:
                g.world.levels[who] = 60
                g.truces.enter(who, place["zone"], confirmed=True)
                if len(team) > 1:
                    g.truces.set_party(who, "p")
            g.world.advance(1)
            for who in team[1:]:
                g.do("0:pret", who, "dungeon.ready", place["dungeon"])
            if "versions" in d:
                g.world.apply(g.expeditions.decide, d["versions"]["choice_id"], d["versions"]["default"])
            self.assertTrue(g.do("0:entre", team[0], "dungeon.enter", place["dungeon"], False), place["id"])


class SeaTest(Rare):
    def tide(self, k=0):
        self.w.now = 27 * 24.0 + 6 * k
        self.t.active = 1000
        self.w.apply(self.t.rise)

    def test_the_boat_waits_at_halmyre(self):
        self.tide()
        for zone in RULES.zones:
            self.g.truces.enter(A, zone, confirmed=True)
            if zone not in RULES.rarities["tide"]["boat_zone_ids"]:
                self.no(A, "tide.row", text="barque ici")
        self.g.truces.enter(A, "halmyre_gate")
        self.g.truces.struck(None, A)
        self.no(A, "tide.row", text="combat")
        self.w.advance(.01)
        self.do(A, "tide.row")
        self.w.advance(.7)
        self.g.truces.enter(A, "cindre")
        self.no(A, "tide.haul", text="barque ici")
        self.g.truces.enter(A, "halmyre_gate")
        self.x.inside[A] = "d1"
        self.no(A, "tide.haul", text="donjon")
        del self.x.inside[A]
        self.assertTrue(self.do(A, "tide.haul"))

    def test_limits_count_people_not_characters(self):
        self.g.trails.account = lambda who: "compte"
        for k in range(4):
            self.tide(k)
            for who in (A, B, C):
                self.g.truces.enter(who, "halmyre_gate")
                try:
                    self.do(who, "tide.row")
                except Refused:
                    pass
            self.w.advance(.7)
            for who in (A, B, C):
                try:
                    self.do(who, "tide.haul")
                except Refused:
                    pass
        self.assertEqual(sum(self.w.count(who, PEARL) for who in (A, B, C)), RULES.rarities["tide"]["per_person"])
        self.w.now = 0.0
        work = self.w.apply(self.g.works.open, 100)
        share = self.g.works.share(work)
        self.do(A, "works.give", work, share)
        self.no(B, "works.give", work, 1, text="autres")
        self.assertEqual(self.g.works.wall(work), [A])


class ArrivalTest(Base):
    PVP, OUT = "suture_border", "orea_refuge"

    def setUp(self):
        super().setUp()
        self.t = self.g.truces

    def test_protection_is_not_renewed_at_will(self):
        self.t.enter(A, self.PVP, True)
        self.w.advance(1)
        open_to_blows = 0
        for second in range(300):
            if second % 14 == 0:
                self.t.enter(B, self.OUT)
                self.t.enter(B, self.PVP, True)
            open_to_blows += self.t.may_hurt(A, B)
            self.w.advance(SECOND)
        self.assertEqual(open_to_blows, 300 - self.t.r["entry_protection_s"])
        self.t.struck(A, B)
        self.w.advance(1)
        self.t.enter(B, self.OUT)
        self.t.struck(A, B)
        self.t.enter(B, self.PVP, True)
        self.assertTrue(self.t.may_hurt(A, B), "arriver en plein combat ne protège pas")

    def test_confirming_again_protects_nobody(self):
        self.t.enter(B, self.PVP, True)
        self.w.advance(1)
        self.t.enter(A, self.PVP, True)
        self.w.advance(1)
        self.t.enter(B, self.PVP, True)                    # déjà sur place
        self.assertTrue(self.t.may_hurt(A, B))

    def test_a_parried_blow_is_still_a_blow(self):
        for kind in ("damage", "guard", "evade"):
            self.w.advance(1)
            self.t.watch([{"kind": kind, "uid": 2, "source": 1}], {1: A, 2: B})
            self.assertEqual((self.t.calm(A, 10), self.t.calm(B, 10)), (False, False), kind)
        self.w.advance(1)
        self.t.watch([{"kind": "damage", "uid": 1, "source": 1}, {"kind": "heal", "uid": 2, "source": 1}], {1: A, 2: B})
        self.assertTrue(self.t.calm(A, 10) and self.t.calm(B, 10))

    def test_both_sides_of_a_blow_are_fighting(self):
        self.give(B, "warm_broth")
        self.t.struck(A, B)
        self.no(B, "meal.eat", "warm_broth", text="combat")
        self.no(B, "truce.damage", "party", True, text="combat")
        self.w.advance(11 * SECOND)
        self.do(B, "meal.eat", "warm_broth")

    def test_blows_are_read_from_the_engine(self):
        ref = REF
        fight = Combat(ref, 1, arena=16)
        a = fight.add_player(ref.character("blade", level=5), 0, 0)
        beast = fight.add_creature(ref.creature("ash_maw"), 1.5, 0)
        first = next(iter(a.stats["abilities"]))
        for _ in range(100):
            fight.cast(a.uid, first, beast.uid)
            self.t.watch(fight.step(), {a.uid: A})
        self.assertFalse(self.t.calm(A, 10))
        self.assertTrue(self.t.calm(B, 10))
        self.assertEqual(set(self.t.fighting), {A})


class HearingTest(Rare):
    def hear(self, *people, zone="seed_fold", foes=False):
        for who in people:
            self.w.levels[who] = max(10, self.w.levels.get(who, 1))
            self.g.truces.enter(who, zone, confirmed=True)
            self.v.place[who] = ("z", 1.0, 1.0)
            self.do(who, "voice.set", True, foes)

    def test_opponents_need_both_to_agree_from_the_first_second(self):
        self.hear(A, B, zone="halmyre_roofs")
        self.do(A, "voice.talk", "speech")
        for _ in range(20):
            self.assertEqual((self.v.gain(A, B), self.v.mix(B)), (0, []))
            self.w.advance(SECOND)
        self.hear(B, zone="halmyre_gate")                  # de l'autre côté de la limite, c'est toujours un adversaire possible
        self.assertEqual(self.v.gain(A, B), 0)
        for who in (A, B):
            self.g.truces.set_party(who, "duo")
        self.assertEqual(self.v.gain(A, B), 1)

    def test_reports_have_a_daily_limit(self):
        many = ["c:voix%d" % n for n in range(self.v.r["reports_per_day"] + 1)]
        self.hear(A, *many)
        for who in many:
            self.do(who, "voice.talk", "speech")
        self.v.mix(A)
        for who in many[:-1]:
            self.do(A, "voice.report", who)
        self.no(A, "voice.report", many[-1], text="aujourd’hui")

    def test_an_unreadable_place_is_silence(self):
        self.hear(A, B)
        self.do(A, "voice.talk", "speech")
        for spot in ((float("nan"), 1.0), (float("inf"), 1.0), (1.0, float("-inf"))):
            self.v.place[B] = ("z", *spot)
            self.assertEqual((self.v.gain(A, B), self.v.mix(B)), (0, []))
        self.v.place[B] = ("z", 1.0, 1.0)
        self.assertEqual(self.v.mix(B), [(A, 1.0)])
        del self.v.place[B]
        self.assertEqual((self.v.mix(B), self.v.place.pop(A), self.v.place.cells), ([], ("z", 1.0, 1.0), {}))

    def test_neighbours_give_the_same_voices_as_everyone(self):
        """La grille ne change rien au résultat : comparée à un calcul complet, avec murs, blocages et instances."""
        rng, crowd = Random(9), ["c:v%d" % i for i in range(60)]
        self.hear(*crowd)
        self.v.walls = lambda a, b: (len(a) + len(b) + int(a[3:]) * int(b[3:])) % 3
        for turn in range(12):
            for who in crowd:
                self.v.place[who] = (rng.choice("zzy"), rng.uniform(-40, 40), rng.uniform(-40, 40))
                self.v.talking.pop(who, None)
                if rng.random() < .8:
                    self.v.talking[who] = (rng.choice(("whisper", "speech", "speech", "shout")), self.w.now - rng.choice((0, 9)) * SECOND)
                self.g.truces.enter(who, rng.choice(("seed_fold", "orea_refuge")))
            for who in crowd[:6]:
                self.v.blocked[who] = frozenset(rng.sample(crowd, 4))
            all_at_once = self.v.mixes(crowd)
            for who in crowd:
                full = sorted((-self.v.gain(s, who), s) for s in self.v.talking)
                full = [(-g, s) for g, s in full if g]
                got = self.v.mix(who)
                self.assertEqual(all_at_once[who], got)
                self.assertEqual([g for _, g in got], [g for g, _ in full][:self.v.r["speakers_max"]])
                self.assertTrue(all(self.v.gain(s, who) == g for s, g in got))

    def test_almost_nothing_is_nothing(self):
        """Quatre murs arrêtent tout, même tout près, et le bout de la portée ne coûte pas un paquet."""
        self.hear(A, B)
        self.g.truces.enter(A, "seed_fold")
        faintest = self.v.r["faintest"]
        for mode in self.v.modes.values():
            self.v.talking[A] = (mode["id"], self.w.now)
            reach, full = mode["range_m"], mode["full_m"]
            edge = reach - (reach - full) * faintest ** .5         # là où il reste juste cette part de la voix
            for far, walls, heard in ((0, 0, 1), (0, 3, 1), (0, 4, 0), (edge - .2, 0, 1), (edge + .01, 0, 0), (edge - .2, 1, 0)):
                with self.subTest(mode=mode["id"], far=far, walls=walls):
                    self.v.walls = lambda a, b, n=walls: n
                    self.v.place[A], self.v.place[B] = ("z", 0.0, 0.0), ("z", far, 0.0)
                    gain = self.v.gain(A, B)
                    self.assertEqual((gain > faintest, gain > 0), (bool(heard),) * 2)
                    self.assertEqual(self.v.mix(B), [(A, gain)] if heard else [])

    def test_far_away_people_are_not_even_looked_at(self):
        crowd = ["c:v%d" % i for i in range(300)]
        self.hear(*crowd)
        for i, who in enumerate(crowd):
            self.v.place[who] = ("z", 500.0 * i, 0.0)
            self.do(who, "voice.talk", "speech")
        looked, real = [], self.v._loud
        self.v._loud = lambda *row: looked.append(1) or real(*row)
        self.assertFalse(any(self.v.mixes(crowd).values()))
        self.assertLessEqual(len(looked), len(crowd), "chacun ne regarde que sa case et ses voisines")

    def test_old_voices_are_forgotten(self):
        """Deux minutes, pas plus : que l'on écoute encore, que l'on ait fermé sa voix, ou que l'on soit parti."""
        self.hear(A, B, C)
        for who in (B, C, "c:parti"):
            self.v.heard[who] = {"c:old%d" % i: 0.0 for i in range(500)}
        self.do(A, "voice.talk", "speech")
        self.v.mix(C)
        self.do(C, "voice.set", False, False)
        self.v.mix(C)
        self.do(C, "voice.report", A)                      # fermer sa voix n'empêche pas de signaler ce qu'on vient d'entendre
        self.do(A, "voice.hush")
        self.w.advance(1)
        for who in (B, C):
            self.v.mix(who)
            self.assertNotIn(who, self.v.heard)
        self.w.apply(self.v.forget)
        self.assertEqual(self.v.heard, {})

    def test_mute_and_block_follow_the_person(self):
        """Changer de personnage ne change rien à ce qu'on a coupé ou bloqué, des deux côtés."""
        mine, theirs = (A, "c:a2"), (B, "c:b2")
        self.g.trails.account = lambda who: "ana" if who in mine else "bob" if who in theirs else who
        self.hear(*mine, *theirs, C)
        for who in (*mine, *theirs, C):
            self.do(who, "voice.talk", "speech")
        heard = lambda who: {s for s, _ in self.v.mix(who)}
        all_five = {*mine, *theirs, C}
        self.do(A, "voice.mute", B, True)
        for who in all_five:
            self.assertEqual(heard(who), all_five - {who} - (set(theirs) if who in mine else set()), who)
        self.do("c:a2", "voice.mute", B, False)
        self.do("c:a2", "voice.block", "c:b2", True)
        for who in all_five:
            self.assertEqual(heard(who), all_five - {who} - set(theirs if who in mine else mine if who in theirs else ()), who)
        self.assertEqual(self.v.blocked, {"ana": {"c:b2"}}, "seul le personnage désigné est noté")
        self.w.grant(B, 5000)
        self.no(A, "voice.block", "c:a2", True, text="inconnue")

    def test_a_mark_put_on_oneself_by_mistake_comes_off(self):
        """On bloque un personnage jamais vu, puis on apprend que c'est le sien : la ligne doit pouvoir s'enlever."""
        known = {A: "ana"}
        self.g.trails.account = lambda who: known.get(who, who)
        for command in ("voice.mute", "voice.block"):
            self.do(A, command, "c:a2", True)
        known["c:a2"] = "ana"
        for command in ("voice.mute", "voice.block"):
            self.no(A, command, "c:a2", True, text="inconnue")
            self.do(A, command, "c:a2", False)
        self.assertEqual((self.v.muted, self.v.blocked), ({}, {}))

    def test_a_talkative_guild_leaves_room_for_neighbours(self):
        party, guild, near = (["c:%s%02d" % (k, i) for i in range(n)] for k, n in (("p", 3), ("g", 14), ("v", 6)))
        self.hear(A, *party, *guild, *near)
        for who in (A, *party):
            self.g.truces.set_party(who, "duo")
        self.g.guilds.of.update(dict.fromkeys((A, *guild), "g1"))
        for i, who in enumerate(near):
            self.v.place[who] = ("z", 1.0, 2.0 + i)
        for who, channel in (*((w, "guild") for w in guild), *((w, "party") for w in party), *((w, "near") for w in near)):
            self.do(who, "voice.talk", "speech", channel)
            self.w.advance(SECOND)
        self.assertEqual([s for s, _ in self.v.mix(A)], [*party, *guild[:5], *near[:4]])
        for who in guild:
            self.do(who, "voice.hush")
        self.assertEqual([s for s, _ in self.v.mix(A)], [*party, *near], "sans la guilde, toutes les places restantes sont aux voisins")

    def test_a_shout_stops_where_nobody_may_shout(self):
        self.hear(A, B)
        self.do(A, "voice.talk", "shout")
        self.assertEqual(self.v.gain(A, B), 1)
        self.g.truces.enter(A, "orea_refuge", confirmed=True)
        self.assertEqual((self.v.gain(A, B), self.v.mix(B)), (0, []))

    def test_every_unrelated_report_counts(self):
        """Comparé à un calcul complet, avec des groupes et des guildes au hasard."""
        rng, missed = Random(4), 0
        for _ in range(300):
            rows = [(i, frozenset((rng.choice("pg"), rng.randrange(5)) for _ in range(rng.randrange(4)))) for i in range(rng.randrange(1, 8))]
            apart = lambda some: all(a[1].isdisjoint(b[1]) for a, b in combinations(some, 2))
            got = independent(rows)
            self.assertTrue(apart(got))
            missed += max(n for n in range(len(rows) + 1) if any(map(apart, combinations(rows, n)))) - len(got)
        self.assertLessEqual(missed, 3)

    def reporters(self, n):
        people = ["c:r%d" % i for i in range(n)]
        self.hear(A, *people)
        self.do(A, "voice.talk", "speech")
        for who in people:
            self.v.mix(who)
        return people

    def test_one_person_is_one_report(self):
        people = self.reporters(5)
        self.g.trails.account = lambda who: who if who == A else "compte"
        self.assertFalse(self.do(people[0], "voice.report", A))
        for who in people[1:]:
            self.no(who, "voice.report", A, text="déjà")
        self.g.trails.account = lambda who: "le même"
        self.no(people[0], "voice.report", A, text="propre voix")

    def test_a_group_that_just_split_is_still_a_group(self):
        people = self.reporters(6)
        for who in people:
            self.g.truces.set_party(who, "meute")
        for who in people:
            self.g.truces.set_party(who, None)
        self.w.advance(2 / 60 - .001)
        self.assertEqual([self.do(who, "voice.report", A) for who in people], [False] * 6)

    def test_a_guild_counts_once(self):
        """Les membres d'une guilde, même partis dans la journée, valent un seul signalement."""
        people = self.reporters(6)
        self.w.grant(people[0], 5000)
        gid = self.w.apply(self.g.guilds.create, people[0], "La Meute")
        for who in people[1:]:
            self.w.apply(self.g.guilds.invite, people[0], who)
            self.w.apply(self.g.guilds.accept, who, gid)
        for who in people[4:]:
            self.w.apply(self.g.guilds.leave, who)
        self.assertEqual([self.do(who, "voice.report", A) for who in people], [False] * 6)

    def test_a_guild_counts_once_whoever_speaks_for_it(self):
        """Signaler sous un autre de ses personnages, libre de toute guilde, ne fait pas cinq voix d'une seule."""
        people = self.reporters(5)
        team = {who: ["c:main%d" % i, who] for i, who in enumerate(people)}
        owner = {p: who for who, folk in team.items() for p in folk}
        self.g.trails.account = lambda who: owner.get(who, who)
        for where, room in ((self.g.truces.party_of, "meute"), (self.g.guilds.of, "g1")):
            self.v.folk = lambda who: team.get(owner.get(who), (who,))
            where.update(dict.fromkeys((folk[0] for folk in team.values()), room))
            self.assertEqual([self.do(who, "voice.report", A) for who in people], [False] * 5, room)
            where.clear()
            self.v.reports.clear()
            self.v.filed.clear()
        # Sans rien en commun, avoir plusieurs personnages n'enlève la voix de personne.
        self.assertEqual([self.do(who, "voice.report", A) for who in people], [False] * 4 + [True])

    def test_the_same_people_cannot_undo_the_teams_decision(self):
        people = self.reporters(12)
        self.assertEqual([self.do(who, "voice.report", A) for who in people[:5]], [False] * 4 + [True])
        for _ in range(4):
            self.w.apply(self.v.decide, A, 0)
            self.w.apply(self.v.forget)
            self.do(A, "voice.talk", "speech")
            for who in people[:5]:
                self.v.mix(who)
                self.no(who, "voice.report", A, text="déjà")
            self.assertGreater(self.v.gain(A, people[0]), 0)
            self.w.advance(1 / 60)
        # Cinq autres personnes, si : la décision ne protège personne pour la suite.
        for who in people[5:]:
            self.v.mix(who)
        self.assertEqual([self.do(who, "voice.report", A) for who in people[5:10]], [False] * 4 + [True])
        self.w.advance(self.v.r["reports_window_h"] + .01)
        self.w.apply(self.v.forget)
        self.assertEqual((self.v.reports, self.v.reviewed, self.v.silenced), ({}, {}, {}))

    def test_a_shorter_silence_by_the_team_still_uses_up_the_reports(self):
        people = self.reporters(6)
        for who in people[:5]:
            self.do(who, "voice.report", A)
        self.w.apply(self.v.decide, A, .25)
        self.w.advance(.26)
        self.do(A, "voice.talk", "speech")
        self.v.mix(people[5])
        self.assertFalse(self.do(people[5], "voice.report", A))

    def test_old_reports_fade(self):
        people = self.reporters(5)
        self.assertEqual([self.do(who, "voice.report", A) for who in people[:4]], [False] * 4)
        self.w.advance(self.v.r["reports_window_h"] + .01)
        self.do(A, "voice.talk", "speech")
        self.v.mix(people[4])
        self.assertFalse(self.do(people[4], "voice.report", A))

    def test_a_silence_uses_up_its_reports(self):
        people = self.reporters(8)
        self.assertEqual([self.do(who, "voice.report", A) for who in people[:5]], [False] * 4 + [True])
        self.assertEqual(self.v.mix(people[6]), [])
        self.w.advance(self.v.r["silence_h"] + .01)
        self.do(A, "voice.talk", "speech")
        for who in people[5:]:
            self.v.mix(who)
            self.assertFalse(self.do(who, "voice.report", A), "une coupure demande cinq nouveaux signalements")
        self.assertGreater(self.v.gain(A, people[6]), 0)

    def test_what_no_longer_counts_is_erased(self):
        """Effacer une trace inutile ne change aucune réponse : ni les signalements déjà usés, ni une coupure en cours."""
        people = self.reporters(9)
        self.assertEqual([self.do(who, "voice.report", A) for who in people[:5]], [False] * 4 + [True])
        self.w.advance(self.v.r["silence_h"] + .01)
        self.w.apply(self.v.forget)
        self.do(A, "voice.talk", "speech")
        for who in people:
            self.v.mix(who)
        self.no(people[0], "voice.report", A, text="déjà")
        self.assertEqual([self.do(who, "voice.report", A) for who in people[5:]], [False] * 4, "les cinq premiers ne recomptent pas")
        self.w.apply(self.v.decide, B, 48)
        self.w.advance(self.v.r["reports_window_h"] + .01)
        self.w.apply(self.v.forget)
        self.assertEqual((self.v.reports, self.v.filed, set(self.v.silenced)), ({}, {}, {self.v.account(B)}))
        self.hear(B)
        self.no(B, "voice.talk", "speech", text="coupée")
        self.w.advance(24)
        self.w.apply(self.v.forget)
        self.assertEqual(self.v.silenced, {})
        self.do(B, "voice.talk", "speech")

    def test_a_silence_follows_the_person(self):
        people = self.reporters(5)
        self.g.trails.account = lambda who: "ana" if who in (A, B) else who
        for who in people:
            self.do(who, "voice.report", A)
        self.hear(B)
        self.no(B, "voice.talk", "speech", text="coupée")


class YearOneTest(Rare):
    """Marées, pistes, donjons, chasse : des règles que rien d'autre ne surveillait."""
    UID = "unique_old_tide"

    def tide(self, *people, active=1000):
        self.w.now = 27 * 24.0
        self.t.active = active
        for who in people:
            self.g.truces.enter(who, "halmyre_gate", confirmed=True)
        self.w.apply(self.t.rise)

    def test_the_tide_asks_for_a_level(self):
        self.tide(A, B)
        self.w.levels[A] = self.t.r["min_level"] - 1
        self.no(A, "tide.row", text="Niveau")
        self.w.levels[A] += 1
        self.do(A, "tide.row")

    def test_the_boat_stock_runs_out(self):
        crew = ["c:mer%d" % n for n in range(9)]
        for who in crew:
            self.w.levels[who] = 20
        self.tide(*crew, active=0)
        stock = self.t.stock[(1, 0)]
        self.assertTrue(0 < stock < len(crew))
        for who in crew:
            self.do(who, "tide.row")
        self.w.advance(self.t.r["boat_min"] / 60)
        self.assertEqual([self.do(who, "tide.haul") for who in crew], [True] * stock + [False] * (len(crew) - stock))
        self.assertEqual(self.t.stock[(1, 0)], 0)

    def test_each_server_has_its_own_nests(self):
        self.tide(A)
        other = Game(RULES, secret=b"x" * 32, ref=REF)
        other.world.now, other.tides.active = self.w.now, 1000
        other.world.apply(other.tides.rise)
        self.assertNotEqual([row[2] for row in self.t.nests.values()], [row[2] for row in other.tides.nests.values()])

    def trail(self, *people):
        tr = self.g.trails
        self.w.now = (RULES.uniques[self.UID]["open_day"] - 1) * 24.0
        self.w.apply(tr.announce, self.UID)
        for zone in RULES.uniques[self.UID]["trail_zone_ids"]:
            for who in people:
                self.w.apply(tr.follow, who, self.UID, zone)
            self.w.advance(6)
        self.w.advance(RULES.rarities["rules"]["trail_h"])
        return tr

    def test_the_draw_depends_on_everyone(self):
        """L'ordre d'arrivée ne compte pas ; la liste entière, si. Le calcul est refait ici sans le code du jeu."""
        tr = self.trail(C, A, B)
        proof = self.w.apply(tr.draw, self.UID)
        self.assertEqual(proof["entrants"], (A, B, C))
        key, people = bytes.fromhex(proof["secret"]), (A, B, C)
        def again(uid, names):
            digest = hashlib.sha256("\n".join(names).encode()).hexdigest()
            return int.from_bytes(hmac.new(key, ("draw|%s|%s|0" % (uid, digest)).encode(), hashlib.sha256).digest()[:8], "big") % len(names)
        self.assertEqual(proof["winner"], people[again(self.UID, people)])
        for n in range(20):
            self.assertEqual(draw_index(key, "essai%d" % n, people), again("essai%d" % n, people))

    def test_a_closed_trail_takes_nobody(self):
        tr = self.trail(A)
        with self.assertRaises(Refused):
            self.w.apply(tr.follow, B, self.UID, RULES.uniques[self.UID]["trail_zone_ids"][0])

    def test_a_unique_mount_has_no_young(self):
        self.w.apply(self.trail(A).draw, self.UID)
        aid = self.do(A, "trail.claim", self.UID)
        a = self.h.animals[aid]
        self.assertEqual(a.litters, RULES.families[a.family]["litters_max"])

    def dungeon(self, *people, level=14):
        self.x.sheet = lambda who: make(REF, "axe", level, "legendary")
        for who in people:
            self.w.levels[who] = 14
            self.g.truces.enter(who, "silent_city")
            if len(people) > 1:
                self.g.truces.set_party(who, "p")
        for who in people[1:]:
            self.do(who, "dungeon.ready", "dg_absent_house")

    def test_worn_gear_of_a_teammate_closes_the_door(self):
        self.dungeon(A, B)
        self.w.apply(self.g.hunt.wear, B, RULES.economy["repair"]["blocked_after_hours"] + 1)
        self.no(A, "dungeon.enter", "dg_absent_house", False, text="réparer")

    def test_a_party_too_large_stays_out(self):
        most = REF.dungeons["dg_absent_house"]["group_max"]
        team = ["c:t%d" % n for n in range(most + 1)]
        self.dungeon(*team)
        self.no(team[0], "dungeon.enter", "dg_absent_house", False, text="de 1 à %d" % most)

    def test_the_first_paid_room_uses_the_day(self):
        self.dungeon(A)
        rid = self.do(A, "dungeon.enter", "dg_absent_house", False)
        self.assertFalse(self.x.locked(A, "dg_absent_house"))
        fight = self.w.apply(self.x.begin, rid)
        for u in fight.units.values():
            if u.kind == "creature":
                u.hp, u.alive = 0, False
        self.w.apply(self.x.settle, rid)
        self.assertIsNone(self.x.runs[rid].over)
        self.assertTrue(self.x.locked(A, "dg_absent_house"))

    def test_story_mode_is_lighter(self):
        self.dungeon(A)
        mode = REF.dungeons["dg_absent_house"]["story_mode"]
        full = self.do(A, "dungeon.enter", "dg_absent_house", False)
        first = self.w.apply(self.x.begin, full, True)
        self.w.apply(self.x.settle, full, first["fight"], False, 10)
        second = self.w.apply(self.x.begin, full, True)
        self.w.apply(self.x.settle, full, second["fight"], False, 10)
        self.do(A, "dungeon.leave")
        told = self.w.apply(self.x.begin, self.do(A, "dungeon.enter", "dg_absent_house", True), True)
        self.assertEqual((first["hp_mult"], told["hp_mult"], told["power_mult"]), (1, mode["hp_mult"], mode["power_mult"]))

    def test_the_hunting_purse_has_a_week(self):
        purse, days = self.g.hunt.purse(A), RULES.economy["wild"]["purse_days_per_week"]
        self.w.now = 168.0 * 3
        got = []
        for day in range(8):
            start = self.w.gold[A]
            self.w.apply(self.g.hunt.served, A)
            for n in range(60):
                self.w.apply(self.g.hunt.slain, A, "blade", "forget_watcher", "j%d-%d" % (day, n), 0)
            got.append(self.w.gold[A] - start)
            self.w.advance(24)
        self.assertEqual(got, [purse] * days + [0] * (7 - days) + [purse])

    def test_an_old_voice_cannot_be_reported(self):
        for who in (A, B):
            self.g.truces.enter(who, "seed_fold")
            self.v.place[who] = ("seed_fold", 0.0, 0.0)
            self.do(who, "voice.set", True, False)
        self.do(A, "voice.talk", "speech")
        self.assertEqual(self.v.mix(B), [(A, 1.0)])
        self.v.place[B] = ("seed_fold", 500.0, 0.0)
        self.w.advance((self.v.r["report_window_s"] + 1) * SECOND)
        self.no(B, "voice.report", A, text="récemment")

    def test_the_silence_list_is_bounded(self):
        for n in range(500):
            self.do(A, "voice.mute", "c:x%d" % n, True)
        self.no(A, "voice.mute", "c:x500", True, text="pleine")
        self.do(A, "voice.mute", "c:x3", False)
        self.do(A, "voice.mute", "c:x500", True)


class WearTest(Rare):
    def test_hunting_wears_the_gear(self):
        h, fix = self.g.hunt, RULES.economy["repair"]
        self.w.apply(h.slain, A, "blade", "tide_warden", "a")
        self.assertAlmostEqual(h.worn[A], fix["kill_s"] / 3600)
        self.w.apply(h.slain, A, "blade", "tide_warden", "b", 90)
        self.assertAlmostEqual(h.worn[A], (fix["kill_s"] + 90) / 3600)
        self.w.apply(h.slain, A, "blade", "tide_warden", "b", 90)      # déjà comptée
        self.assertAlmostEqual(h.worn[A], (fix["kill_s"] + 90) / 3600)
        for bad in (-1, float("nan"), "3", True, 10 ** 9):
            with self.assertRaises(Refused):
                self.w.apply(h.slain, A, "blade", "tide_warden", "c", bad)
        self.w.apply(h.fell, A)
        self.assertAlmostEqual(h.worn[A], (fix["kill_s"] + 90) / 3600 + fix["defeat_hours"])
        for i in range(int(fix["blocked_after_hours"] * 3600 / fix["kill_s"]) + 1):
            self.w.apply(h.slain, A, "blade", "tide_warden", "n%d" % i)
        self.assertFalse(h.fit(A))
        self.assertEqual(self.w.apply(h.slain, A, "blade", "tide_warden", "z")[0], 0)


class TrailSecretTest(Rare):
    def test_a_published_key_opens_nothing_else(self):
        uniques = list(RULES.uniques)
        keys = {self.g.trails._key(u) for u in uniques}
        self.assertEqual(len(keys | {KEY}), len(uniques) + 1)


if __name__ == "__main__":
    unittest.main()
