import random
import re
import unittest
from pathlib import Path

from tests.interface import parite
from tools.combat import temper
from tools.estate.world import Refused
from tools.interface import fiche, partie
from tools.interface.essais import atelier

ROAD = "star_ridge"
ME = partie.ME


def voyage(p, zone):
    p.game.truces.enter(ME, zone, True)


def croisement(p, other, hours):
    p.game.world.apply(p.game.cities.meet, p.game.cities.of(ME), other, p.game.world.now + hours)


def ami(p, here):
    """Quelqu'un du groupe attend devant le dernier maître, ou en repart."""
    last = p.game.forge.r["tiers"][p.game.forge.r["together"]["tier"] - 1]["city"]
    p.game.truces.enter("c:Taro", p.game.cities.r[last]["zone_ids"][0] if here else ROAD, True)


def caisse(p, n):
    r = p.game.world.rules
    c, rows = r.crafts, {i["item_id"] for x in r.recipes.values() for i in x["inputs"]}
    p.give("Nérissane", 0, [(i, n) for i in sorted(rows | {t["component"] for t in c["temper"]["tiers"]} | {b["item"] for b in c["temper"]["beats"]} | {"loose_thread"} | {i for x in c["lost"]["records"] for i in x["among"]})])


def metier(p, trade, n):
    p.game.world.apply(p.game.world.assign, p.game.workshop.made, (ME, trade), n)


EVENTS = {"voyage": voyage, "croisement": croisement, "ami": ami, "caisse": caisse, "metier": metier}


def state(p):
    return atelier.state(p.game)


def stocked(p):
    caisse(p, 30)


def beginner(p):
    """Des mains pleines et peu d'expérience : beaucoup de recettes se refusent encore."""
    stocked(p)
    p.game.world.levels[ME] = 3
    p.game.evolution.points.pop(ME, None)                      # sans ses points, sinon la première recette lui rend son niveau
    for trade in ("alchemy", "cooking", "forge", "woodwork"):
        metier(p, trade, 50)


def tired(p):
    """Une fin de journée : plus d'ouvrage ni d'essai avant demain."""
    stocked(p)
    g, today = p.game, int(p.game.world.now // 24)
    g.world.apply(lambda: (g.world.assign(g.careful.days, g.careful.account(ME), (today, g.careful.r["per_day"] + g.signs.works(ME))), g.world.assign(g.lost.days, g.lost.account(ME), (today, g.lost.r["tries_per_day"]))))


def random_days(seed, count, setup):
    """Demandes tirées au hasard pendant qu'un monde témoin les joue : les pièces, les prix et l'ouvrage sont ceux du moment."""
    p, dice, out = partie.build(), random.Random(seed), []
    setup(p)
    g, w = p.game, p.game.world
    zones, recipes, lost = [c["zone_ids"][0] for c in g.cities.r.values()], list(w.rules.recipes), list(g.lost.rows)
    trades = ("alchemy", "cooking", "forge", "woodwork")

    def pick():
        bag = [i for (who, i), n in w.items.items() if who == ME and n]
        gear = [i for i in bag if temper.split(i)[0] in g.forge.gear]
        roll = dice.random()
        if dice.random() < .04:                                # des demandes qu'aucun écran n'envoie
            return dice.choice((["craft.make", "r_nothing", "1"], ["work.start", "r_nothing", "1"], ["lost.try", "lost_nothing", atelier.text(["clean_water"])], ["lost.learn", "lost_nothing", "80"], ["work.play", "sign"], ["work.finish"],
                                ["forge.undo", dice.choice(sorted(g.forge.kept)), "1"], ["forge.undo", "ore_fragment", "1"], ["forge.temper", "ore_fragment", "10"]))
        if work := g.careful.view(ME):                         # un ouvrage ouvert se mène le plus souvent jusqu'au bout
            if roll < .7:
                return ["work.play", dice.choice(("shape", "polish", "shape", "polish", "rest", "sign", "dance")) if dice.random() < .5 else atelier.steady(g, work)]
            if roll < .74:
                return ["work.finish"]
        if roll < .3:
            able = [r for r in recipes if not atelier.asked(g, g.workshop.craft, ME, r, 1)[1]]
            return [dice.choice(("craft.make", "work.start", "work.start")), dice.choice(able if able and dice.random() < .8 else recipes), dice.choice(("0", "1", "1", "1", "1", "3", "10", "11", "50", "51"))]
        if roll < .55 and gear:
            piece = dice.choice(gear if dice.random() < .95 else bag)
            try:
                fee = g.forge.step(ME, piece)["fee"]
            except Refused:
                fee = 12
            return ["forge.temper", piece, str(fee + (dice.random() < .05))]
        if roll < .62 and gear:
            return ["forge.undo", dice.choice(gear), dice.choice(("0", "1", "1", "1", "2", "51"))]
        if roll < .78:
            pid = next((x for x in lost if g.lost.rows[x]["city"] == g.cities.of(ME)), lost[0]) if dice.random() < .8 else dice.choice(lost)
            row = g.lost.rows[pid]
            if dice.random() < .2:
                return ["lost.learn", pid, str(row["fee_gold"] - (dice.random() < .2))]
            order = g.lost._answer(pid) if dice.random() < .2 else dice.sample(row["among"], 4) if dice.random() < .9 else ["clean_water"] * dice.choice((3, 4, 5))
            return ["lost.try", pid, atelier.text(order)]
        if roll < .86:
            return ["voyage", dice.choice((*zones, *zones, ROAD))]
        if roll < .88 and g.cities.of(ME):
            return ["croisement", dice.choice([c for c in g.cities.r if c != g.cities.of(ME)]), dice.choice((1.5, 30.5))]
        if roll < .9:
            return ["ami", dice.random() < .5]
        if roll < .93:
            return ["caisse", dice.choice((1, 12))]
        if roll < .96:
            return ["metier", dice.choice(trades), dice.choice((0, 4, 5, 20, 45, 80, 130))]
        return ["temps", dice.choice((3600, 6 * 3600, 26 * 3600, 8 * 86400))]

    for _ in range(count):
        verb, *args = operation = pick()
        out.append(operation)
        if verb == "temps":
            w.advance(args[0] / 3600)
        elif verb in EVENTS:
            EVENTS[verb](p, *args)
        else:
            try:
                p.do("Nérissane", verb, *parite.typed(verb, args))
            except Refused:
                pass
    return out


def refusals():
    """Toutes les raisons de refus écrites dans les règles de l'artisanat, lues dans leurs fichiers. Ce qui se complète à l'exécution s'arrête au dernier mot fixe."""
    folder, found = Path(atelier.__file__).resolve().parents[2] / "estate", set()
    for name in ("workshop", "forge", "careful", "lost"):
        for text in re.findall(r'need\(.*, "([^"]+)"', (folder / f"{name}.py").read_text("utf-8")):
            found.add(text)
    return found


class Atelier(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        seen, steps = set(), 0
        for seed in range(1, 7):
            setup = (beginner, stocked, tired)[seed % 3]
            with self.subTest(seed=seed):
                steps += parite.compare(self, "atelier", random_days(seed, 320, setup), state, facts=EVENTS, seen=seen, setup=setup)
        self.assertGreater(steps, 400)
        for reason in refusals() - {"Impossible depuis un donjon"}:
            self.assertTrue(any(s.startswith(reason) for s in seen), f"jamais rencontré : {reason}")

    def test_the_witnesses_meet_every_refusal(self):
        """Les essais natifs ne valent que par ce que les mondes témoins montrent."""
        w = atelier.witnesses()
        met = {reason for world in w["mondes"] for *_, reason in world["demandes"]}
        for reason in refusals():
            self.assertTrue(any(s.startswith(reason) for s in met), f"jamais rencontré : {reason}")
        self.assertEqual({out["grade"] for _, out, _ in w["ouvrages"]}, {"plain", "careful", "signed", "master"})
        self.assertGreater(len(w["ouvrages"]), 150)

    def test_texts_fit_at_the_largest_size(self):
        """À 130 %, une ligne que l'on coupe au bout garde ses jambages."""
        seen = 0
        for w, _ in fiche.walk(fiche.load("atelier")["root"]):
            size, height = fiche.TEXTS[w["font"]]["size"] if "font" in w else 0, w.get("slot", {}).get("h")
            if w.get("overflow") == "ellipsis" and height and not w["name"].startswith("Dialogue"):
                self.assertGreater(height, (size + .3 * min(size, 16)) * 1.361 - 1.5, w["name"])
                seen += 1
        self.assertGreater(seen, 60)


if __name__ == "__main__":
    unittest.main()
