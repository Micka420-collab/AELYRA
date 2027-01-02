import json
import random
import re
import unittest
from pathlib import Path

from tests.interface import parite
from tools.interface import partie
from tools.interface.essais import montures

ROOT = Path(__file__).resolve().parents[2]
GAUGES = ("satiety", "rest", "trust", "spark")


def tidy(v):
    return int(v * 1e4 + .5) / 1e4


def state(p):
    """Ce que rend `releve` côté page : les bêtes que l'écran montre, leurs enclos, et le hasard du serveur."""
    g, w = p.game, p.game.world
    shown = montures.yours(g) + [a for a in g.herd.animals.values() if a.id in STUDS]
    return {"or": w.gold[partie.ME], "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == partie.ME and n}, "tirage": w.rng.state, "serie": w._serial,
            "animaux": {a.id: [a.name, a.sex, list(a.coat), {k: list(v) for k, v in a.genes.items()}, a.marks, [tidy(a.gauges[k]) for k in GAUGES], tidy(a.growth), a.xp, a.form, a.gear, a.skin, a.pen, a.away, a.litters, tidy(a.ready),
                               tidy(a.pregnancy[0]) if a.pregnancy else None, list(a.cared), tidy(a.product), a.stud, list(a.parents), a.generation, tidy(a.inbreeding), a.ancestral, a.bound] for a in shown},
            "enclos": {i: [tidy(pen.at), g.world.rules.offers[g.estates.owned[i].offer]["places"] - g.herd._pen_room(i), [[n, item, tidy(life)] for n, (item, life) in pen.objects.items()]]
                       for i, pen in g.herd.pens.items() if g.estates.owned[i].owner == partie.ME or i in PENS}}


START = partie.shared().game
PENS = [i for i in START.herd.pens if START.estates.owned[i].owner == partie.ME]
STUDS = [a.id for a in montures.studs(START)]


class Montures(unittest.TestCase):
    """La page d'essai joue le serveur : mêmes raisons, même état, mêmes tirages que tools/estate/herd.py."""

    @classmethod
    def setUpClass(cls):
        h, r = START.herd, START.world.rules
        cls.mine, cls.pens = [a.id for a in montures.yours(START)], PENS
        cls.items = {"feed": [*r.feeds, "ore_fragment"], "gear": [*r.gear, "ore_fragment"], "skin": ["skin_sunday", "skin_links", "ore_fragment"], "thing": [*r.objects, "ore_fragment"]}
        cls.price = {a.id: a.stud for a in montures.studs(START)}

    def chance(self, dice, ids):
        """Une demande au hasard, souvent absurde."""
        a, pick = dice.choice(ids), dice.choice
        return pick((
            lambda: ["animal.care", a], lambda: ["animal.care", a], lambda: ["animal.feed", a, pick(self.items["feed"])], lambda: ["animal.feed", a, pick(self.items["feed"])], lambda: ["animal.collect", a],
            lambda: ["animal.move", a, pick([*self.pens, *self.pens, "", "e999"])], lambda: ["animal.evolve", a, pick("ab")], lambda: ["animal.revert", a], lambda: ["animal.equip", a, pick(self.items["gear"])],
            lambda: ["animal.unequip", a, pick(("saddle", "bags", "charm"))], lambda: ["animal.dress", a, pick(self.items["skin"])], lambda: ["animal.undress", a],
            lambda: ["animal.stud", a, pick(("", "35", "1", "1000000000", "0", "2000000000"))], lambda: ["animal.name", a, pick(("Écume", "Œil-de-Nuit", "L’Ami 2", "x", "a  b", "Bad*", "1234", "Un nom beaucoup trop long pour lui"))],
            lambda: ["pen.object", pick([*self.pens, "e999"]), pick(self.items["thing"])], lambda: ["animal.birth", a], lambda: self.pair(dice, ids), lambda: self.pair(dice, ids), lambda: self.pair(dice, ids),
            lambda: ["animal.release", a] if dice.random() < .2 else ["animal.care", a]))()

    def pair(self, dice, ids):
        father = dice.choice([*ids, *STUDS])
        price = str(self.price[father]) if father in self.price and dice.random() < .8 else dice.choice(("", "", "40", "41"))
        return ["animal.breed", dice.choice(ids), father, dice.choice(("false", "false", "true")), price]

    def test_same_rules_as_the_server(self):
        for seed in range(4):
            dice = random.Random(seed)
            ids = [*self.mine, *STUDS, "a99999"]
            operations = [["temps", dice.choice((60, 1800, 3600, 7200, 40000, 86400))] if dice.random() < .16 else self.chance(dice, ids) for _ in range(260)]
            with self.subTest(graine=seed):
                self.assertGreater(parite.compare(self, "montures", operations, state), 90)

    def test_waiting_at_the_relay_and_locked_out(self):
        """Nérissane a quitté une guilde : deux de ses animaux attendent au relais. Et un rang retiré lui ferme un enclos où elle en a d'autres."""
        away = [a.id for a in montures.yours(START) if a.pen == self.pens[0]][:2] + [a.id for a in montures.yours(START) if a.pen is None][:1]

        def apart(p):
            def change():
                for aid in away:
                    a = p.game.herd.mine(partie.ME, aid)
                    a.pen, a.stud, a.away = None, None, True
                e = p.game.estates.owned[self.pens[1]]
                p.game.world.put(e, "owner", "g:ailleurs")
            p.game.world.apply(change)
        seen = set()
        for seed in range(2):
            dice = random.Random(100 + seed)
            ids = [*self.mine, *away, *away, *STUDS]
            operations = [["temps", dice.choice((3600, 40000, 86400))] if dice.random() < .12 else self.chance(dice, ids) for _ in range(260)]
            with self.subTest(graine=seed):
                self.assertGreater(parite.compare(self, "montures", operations, state, setup=apart, seen=seen), 90)
        self.assertLessEqual({"Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos", "Cet enclos n’est pas à toi"}, seen)

    def test_from_litter_to_litter(self):
        """Une vie d'éleveur : soins, couples, naissances, mues. Le hasard du serveur suit pas à pas celui de la page."""
        h = START.herd
        females = [a for a in montures.yours(START) if a.sex == "F"]
        operations = []
        for day in range(16):
            operations += [["temps", 43200]]
            for a in montures.yours(START):
                operations += [["animal.care", a.id]] * 3 + [["animal.feed", a.id, h.family(a)["diet"][0]], ["animal.feed", a.id, h.family(a)["diet"][-1]], ["animal.collect", a.id]]
            for a in females:
                operations += [["animal.birth", a.id]]
                operations += [["animal.breed", a.id, f.id, "true" if day < 6 else "false", str(f.stud) if f.id in self.price else ""] for f in [*montures.yours(START), *montures.studs(START)] if f.sex == "M" and f.family == a.family]
            operations += [["animal.evolve", a.id, "ab"[day % 2]] for a in montures.yours(START)]
        # De quoi vivre longtemps, donné aux deux mondes.
        bag = {"amber_mash": 400, "lichen_bale": 400, "current_grain": 400, "lineage_pollen": 9, **{f"molt_{k}_{e}": 3 for k in ("shard", "heart") for e in ("sap", "stone", "frost", "fire", "storm", "echo")}}
        answers = self.live(operations, bag, 6000)
        self.assertGreaterEqual(answers["animal.breed"], 3)
        self.assertGreaterEqual(answers["animal.birth"], 3)
        self.assertGreaterEqual(answers["animal.evolve"], 2)
        self.assertGreaterEqual(answers["animal.collect"], 5)

    def live(self, operations, bag, gold):
        """Même comparaison, avec un sac bien rempli des deux côtés. Rend le nombre de demandes acceptées par verbe."""
        def fill(p):
            w = p.game.world
            for item, n in bag.items():
                w.apply(w.move, None, partie.ME, item, n, "essai")
            w.apply(w.pay, None, partie.ME, gold, "essai")
        done = {}

        def count(verb, args):
            done[verb] = done.get(verb, 0)
            return parite.typed(verb, args)
        refused = parite.compare(self, "montures", operations, state, typed=count, setup=fill)
        answers = parite.replay("montures", operations, setup=fill)
        for (verb, *_), got in zip(operations, answers):
            if got["raison"] == "":
                done[verb] += 1
        self.assertGreater(refused, 100)
        return done

    def test_page_reasons_exist_in_the_reference(self):
        rules = "".join((ROOT / "tools" / "estate" / f"{n}.py").read_text("utf-8") for n in ("herd", "world", "guild"))
        page = (ROOT / "native/interface/preview/essais/montures.js").read_text("utf-8")
        reasons = re.findall(r'exige\(.*?, "([^"]+)"\);', page)
        self.assertGreater(len(reasons), 30)
        for text in reasons:
            self.assertIn(text, rules)

    def test_every_reason_of_the_screen_was_heard_from_the_server(self):
        """Chaque refus que l'écran sait prévoir est sorti au moins une fois du serveur de référence, dans un essai que le C++ rejoue."""
        source = (ROOT / "native/interface/herd.cpp").read_text("utf-8")
        foretold = source[source.index("constexpr const char* kWaiting"):source.index("bool read_beast")]
        reasons = {r for r in re.findall(r'"([^"]*)"', foretold) if r[:1].isupper()}
        trials = montures.trials(START)
        parts = [trials, *trials["situations"]]
        heard = {said for part in parts for *_, said in part["gestes"]} | {said for part in parts for c in part["couples"] for said in c["why"]} | {said for *_, said in trials["relais"]["gestes"]}
        self.assertGreater(len(reasons), 40)
        self.assertEqual([], sorted(r for r in reasons if not any(said.startswith(r) for said in heard)))
        self.assertTrue(any(re.match(r"\S+ insuffisant : \d+ sur \d+$", said) for said in heard))

    def test_trials_leave_the_world_untouched(self):
        p = partie.build()
        before = json.dumps(state(p), sort_keys=True)
        montures.trials(p.game)
        self.assertEqual(before, json.dumps(state(p), sort_keys=True))
        self.assertFalse(p.game.world.audit())

    def test_unborn_young_stay_secret(self):
        """L'écran reçoit l'heure d'une naissance, jamais le nombre des petits ni leur robe."""
        data = montures.build(None, "Yin")
        self.assertTrue(data["serveur"]["a_naitre"])
        waiting = [a for a in data["etat"]["betes"] if a["due"] is not None]
        self.assertTrue(waiting)
        self.assertNotIn("a_naitre", json.dumps(data["etat"]))
        page = (ROOT / "native/interface/preview/essais/montures.js").read_text("utf-8")
        self.assertNotIn('feed("serveur"', page)


if __name__ == "__main__":
    unittest.main()
