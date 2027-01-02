import random
import unittest
from pathlib import Path
from unittest import mock

from tests.interface import parite
from tools.estate.world import Refused
from tools.interface import fiche, partie
from tools.interface.essais import marche

ROAD = "star_ridge"


def state(p):
    g, now = p.game, marche.state(p.game)
    return {**{k: now[k] for k in ("or", "niveau", "sac", "ville", "conclues", "bourse", "ecurie", "etal", "metiers", "envoi")}, "attendues": partie.purse(p)["ventes"], "animaux": sorted(a["id"] for a in now["animaux"]),
            "ventes": [[lid, r.get("item") or r["animal"], r.get("qty", 1), r["price"], r["owner"][2:], r["city"], g.cities.courier(partie.ME, r) if now["ville"] else None, g.market.held(lid) if r["owner"] == partie.ME else g.market.held(lid, partie.ME)] for lid, r in g.market.open.items()]}


def voyage(p, zone):
    p.game.truces.enter(partie.ME, zone, True)


def croisement(p, other, hours):
    p.game.world.apply(p.game.cities.meet, p.game.cities.of(partie.ME), other, p.game.world.now + hours)


def acheteur(p, lid):
    row = p.game.market.open[lid]
    p.give("Vadim", row["price"])
    p.give("Vadim", 100)                                       # le coursier
    p.do("Vadim", "market.buy", lid, row["price"], p.game.cities.courier("c:Vadim", row))


def service(p):
    p.game.world.apply(p.game.hunt.served, partie.ME)


def mine(p):
    """Mes animaux qui ne sont pas en vente."""
    return [a for a in p.game.herd.animals.values() if a.owner == partie.ME and a.listed is None]


EVENTS = {"voyage": voyage, "croisement": croisement, "acheteur": acheteur, "service": service}


def random_day(seed, count):
    """Demandes tirées au hasard pendant qu'un monde témoin les joue : les prix, les ventes et les quantités sont ceux du moment."""
    p, dice, out = partie.build(), random.Random(seed), []
    g, w, me = p.game, p.game.world, partie.ME
    cities, items, recipes = list(g.cities.r), list(w.rules.items), list(w.rules.recipes)

    def few(most):
        return str(dice.choice((0, 1, 1, 2, 3, max(1, most), most + 1, -1)))

    def pick():
        sales, bag = g.market.open, [i for (who, i), n in w.items.items() if who == me and n]
        mine = [k for k, r in sales.items() if r["owner"] == me]
        lid = dice.choice(list(sales))
        thing = dice.choice(bag if dice.random() < .85 else items)
        have, at = w.count(me, thing), g.cities.of(me)
        roll = dice.random()
        if roll < .2:
            price, way = sales[lid]["price"], g.cities.courier(me, sales[lid]) if at else 0
            return ["market.buy", lid if dice.random() < .95 else "s999999", str(price + (dice.random() < .08)), str(way - (dice.random() < .15 and way > 0))]
        if roll < .38:
            return ["market.sell_item", thing, few(have), str(dice.choice((0, 1, 7, 40, 12345, 10 ** 9, 10 ** 9 + 1)))]
        if roll < .45:
            return ["market.sell_animal", dice.choice([a for a in g.herd.animals] + ["a999999"]), str(dice.choice((90, 700)))]
        if roll < .55:
            return ["market.cancel", dice.choice(mine) if mine and dice.random() < .8 else lid]
        if roll < .66:
            return ["market.shop", dice.choice([r["objet"] for r in marche.shelf(g, cities[0])]) if dice.random() < .9 else thing, dice.choice(("0", "1", "2", "12", "999", "1000"))]
        if roll < .76:
            return ["market.buyback", thing, few(have)]
        if roll < .9:
            return ["craft.make", dice.choice(recipes), dice.choice(("0", "1", "1", "1", "2", "5", "50", "51"))]
        if roll < .93:
            return ["voyage", dice.choice([c["zone_ids"][0] for c in g.cities.r.values()] + [ROAD])]
        if roll < .95 and at:
            return ["croisement", dice.choice([c for c in cities if c != at]), dice.choice((1.5, 30.5))]
        payable = [k for k in mine if "item" in sales[k] and g.market.held(k, "c:Vadim") <= g.bank.left("c:Vadim")]
        if roll < .97 and payable:
            return ["acheteur", dice.choice(payable)]
        return ["service"] if roll > .995 else ["temps", dice.choice((3600, 6 * 3600, 26 * 3600))]

    for _ in range(count):
        verb, *args = operation = pick()
        out.append(operation)
        if verb == "temps":
            w.advance(args[0] / 3600)
            w.apply(g.bank.deliver)
        elif verb in EVENTS:
            EVENTS[verb](p, *args)
        else:
            try:
                p.do("Nérissane", verb, *parite.typed(verb, args))
            except Refused:
                pass
    return out


class Marche(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        for seed in (1, 2, 3):
            with self.subTest(seed=seed):
                self.assertGreater(parite.compare(self, "marche", random_day(seed, 260), state, facts=EVENTS), 60)

    def test_a_tempered_piece_is_worth_what_the_masters_received(self):
        """Une arme sans prix de référence, trempée : la page et le serveur laissent passer la même somme avant de retenir l'or."""
        market, items = partie.shared().game.market, partie.shared().game.world.rules.items
        pieces = [max((i for i, r in items.items() if r.get("tier") == tier and not r["npc_reference_gold"] and r["min_level"] <= 14 and r["tradable"]), key=lambda i: items[i]["tempered_gold"]) for tier in (1, 4)]
        prices = [int(market.usual({"item": i, "qty": 1})) for i in pieces]
        self.assertGreater(prices[1], prices[0] + 100)
        steps = [["market.sell_item", i, "1", str(price + more)] for i, price in zip(pieces, prices) for more in (0, 37)]
        parite.compare(self, "marche", steps, state, setup=lambda p: p.give("Nérissane", 0, [(i, 2) for i in pieces]), facts=EVENTS)
        held = [row[-1] for row in parite.replay("marche", steps, setup=lambda p: p.give("Nérissane", 0, [(i, 2) for i in pieces]))[-1]["etat"]["ventes"][-4:]]
        self.assertEqual(held, [0, 37, 0, 37])

    def test_every_refusal_is_met(self):
        """Les trente ventes de la semaine, les vingt ventes ouvertes et la bourse vide sont vraiment atteintes."""
        many = [["market.sell_item", "ore_fragment", "1", "9"]] * 21
        lids = [f"s{partie.shared().game.world._serial + 1 + i}" for i in range(60)]
        week = [step for i in range(30) for step in (["market.sell_item", "heal_draught", "5", "100"], ["acheteur", lids[i]])]
        stocked = lambda p: p.give("Nérissane", 0, [("heal_draught", 150)])
        answers = parite.replay("marche", many)
        self.assertEqual([a["raison"] for a in answers[-3:]], ["Tu as trop de ventes en cours"] * 3)
        parite.compare(self, "marche", many, state, facts=EVENTS)
        parite.compare(self, "marche", week, state, setup=stocked, facts=EVENTS)
        sold = parite.replay("marche", week, setup=stocked)
        gains = [b["etat"]["or"] - a["etat"]["or"] for a, b in zip(sold[::2], sold[1::2])]
        self.assertEqual((gains[0], gains[-1]), (97, 80), "le port prend 3 %, puis 20 % après trente ventes")
        parite.compare(self, "marche", [["market.buyback", "ore_fragment", "6"]] * 9 + [["temps", 86400], ["market.buyback", "ore_fragment", "6"]] * 7, state, facts=EVENTS)

    def test_share_of_the_port_when_other_sales_go_first(self):
        """Seuils annoncés par Market::tired : ce que rend la dernière vente ouverte, selon ce qui est déjà conclu dans la semaine."""
        for sold, opened, last in ((28, 2, 97), (29, 1, 97), (29, 2, 80), (28, 3, 80)):
            with self.subTest(conclues=sold, ouvertes=opened):
                p = partie.build()
                g, gains = p.game, []
                g.market.concluded[partie.ME] = (int(g.world.now // 168), sold)
                p.give("Nérissane", 0, [("heal_draught", 5 * opened)])                      # un prix ordinaire : l’or arrive tout de suite
                for lid in [p.do("Nérissane", "market.sell_item", "heal_draught", 5, 100) for _ in range(opened)]:
                    before = g.world.gold[partie.ME]
                    acheteur(p, lid)
                    gains.append(g.world.gold[partie.ME] - before)
                self.assertEqual((gains[0], gains[-1]), (97, last))

    def test_texts_fit_at_the_largest_size(self):
        """À 130 %, une ligne garde ses jambages, et la colonne de droite pousse au lieu de se chevaucher."""
        columns = 0
        for w, path in fiche.walk(fiche.load("marche")["root"]):
            size, height = fiche.TEXTS[w["font"]]["size"] if "font" in w else 0, w.get("slot", {}).get("h")
            if w.get("overflow") == "ellipsis" and height and not w["name"].startswith("Dialogue"):
                self.assertGreater(height, (size + .3 * min(size, 16)) * 1.361 - 1.5, w["name"])
            if path and path[-1]["type"] == "VerticalBox" and {"Compte", "Raison"} <= {k.get("name") for k in path[-1]["children"]}:
                columns += w["name"] in ("Compte", "Raison") if "name" in w else 0
        self.assertEqual(columns, 2)

    def test_animals_that_do_not_sell_and_recipes_out_of_reach(self):
        """Un monde où Nérissane débute et où ses animaux attendent un petit, sont équipés ou l'ont suivie dans l'histoire."""
        real, me = partie.build, partie.ME

        def beginner():
            p = real()
            p.game.world.levels[me] = 1
            p.game.evolution.points.pop(me, None)          # sans ses points, sinon la première recette lui rend son niveau
            free, *held = [a for a in p.game.herd.animals.values() if a.owner == me and a.listed is None]
            held[0].pregnancy, held[1].gear, held[2].bound = {}, {r["slot"]: k for k, r in list(p.game.world.rules.gear.items())[:1]}, True
            return p
        beasts = [a["id"] for a in marche.animals(beginner().game)]
        steps = [["market.sell_animal", a, "120"] for a in beasts * 2] + [["market.cancel", "s999999"], ["craft.make", "r_inconnue", "1"]]
        steps += [["craft.make", r, "1"] for r in partie.shared().game.world.rules.recipes]
        world = beginner()
        with mock.patch.object(partie, "shared", lambda: world), mock.patch.object(partie, "build", beginner):
            parite.compare(self, "marche", steps, state, facts=EVENTS)
            answers = parite.replay("marche", steps)
        met = {a["raison"] for a in answers}
        self.assertEqual(answers[0]["etat"]["niveau"], 1)
        self.assertGreater(answers[-1]["etat"]["niveau"], 1, "chaque première recette rapporte des points, et la page suit le serveur")
        for reason in ("Attends d’abord la naissance", "Retire d’abord son équipement et son apparence", "Il t’a suivi dans l’histoire : il ne se vend pas", "Cet animal est en vente",
                       "Cette vente est terminée", "Recette inconnue", "Niveau insuffisant pour cette recette", "Ton métier n’est pas assez avancé"):
            self.assertIn(reason, met)

    def test_shelf_prices_are_those_of_the_port(self):
        for city in partie.shared().game.cities.r.values():
            p = partie.build()
            p.game.truces.enter(partie.ME, city["zone_ids"][0])
            shelf = {r["objet"]: r for r in marche.shelf(p.game, city["id"])}
            self.assertEqual({i for i, r in shelf.items() if r["specialite"]}, set(city["specialties"]) & set(shelf))
            for item in p.game.world.rules.items:
                try:
                    paid = p.do("Nérissane", "market.shop", item, 1)
                except Refused:
                    self.assertNotIn(item, shelf)
                else:
                    self.assertEqual(paid, shelf[item]["prix"], item)

    def test_limits_written_in_the_code_of_the_server(self):
        p, r = partie.build(), marche.rules(partie.shared().game)
        p.give("Nérissane", 10 ** 6, [("clean_water", 500), ("rib_bread", 500), ("ore_fragment", 100)])
        for verb, thing, most in (("market.shop", "clean_water", r["achat_max"]), ("craft.make", "r_ration", r["fabrique_max"])):
            p.do("Nérissane", verb, thing, most)
            with self.assertRaisesRegex(Refused, "Quantité invalide"):
                p.do("Nérissane", verb, thing, most + 1)
        with self.assertRaisesRegex(Refused, "Personne ne peut payer ce prix"):
            p.do("Nérissane", "market.sell_item", "ore_fragment", 1, r["montant_max"])
        with self.assertRaisesRegex(Refused, "Demande mal formée"):
            p.do("Nérissane", "market.sell_item", "ore_fragment", 1, r["montant_max"] + 1)

    def test_a_price_nobody_can_pay_is_refused_before_the_fee(self):
        """Le plus haut prix permis passe à une pièce près, pour un objet coté, un objet rare et un animal ; un refus ne prend pas les frais."""
        def rare(p):
            p.give("Nérissane", 50, [("cinder_core", 3), ("quay_map", 1)])
        p, seen = partie.build(), set()
        rare(p)
        m, w = p.game.market, p.game.world
        beast = next(a for a in p.game.herd.animals.values() if a.owner == partie.ME and a.pregnancy is None and not a.gear and a.skin is None and not a.bound)
        rows = [(("market.sell_item", "ore_fragment", "7"), {"item": "ore_fragment", "qty": 7}), (("market.sell_item", "cinder_core", "2"), {"item": "cinder_core", "qty": 2}), (("market.sell_animal", beast.id), {"animal": beast.id})]
        self.assertTrue(w.rules.items["ore_fragment"]["npc_reference_gold"])
        steps = [[*ask, str(m.highest(row) + more)] for ask, row in rows for more in (1, 0)]
        self.assertEqual(parite.compare(self, "marche", steps, state, setup=rare, facts=EVENTS, seen=seen), 3)
        self.assertEqual(seen, {"Personne ne peut payer ce prix"})

    def test_very_dear_sales(self):
        """Ce qui dépasse la valeur habituelle suit les règles d'un envoi, et l'or arrive au compte le lendemain."""
        def quiet(p):                                          # plus aucun envoi en route : seul l'or des ventes changera le compte
            p.game.world.advance(72)
            p.game.world.apply(p.game.bank.deliver)
            for who in ("Nérissane", "Vadim", "Jorne", "Ondine"):
                p.give(who, 60000, [("ore_fragment", 200)])
            p.do("Vadim", "market.sell_item", "ore_fragment", 1, 700)
            p.do("Vadim", "market.sell_item", "ore_fragment", 1, 800)
            for _ in range(3):
                p.do("Ondine", "market.sell_item", "ore_fragment", 20, 660)
        n, seen = partie.build().game.world._serial, set()
        play = lambda steps, setup=quiet: parite.compare(self, "marche", steps, state, setup=setup, facts=EVENTS, seen=seen)
        way = "8"
        self.assertEqual(play([["market.buy", f"s{n + 1}", "700", way], ["market.buy", f"s{n + 2}", "800"]]), 1, "la première entame la limite du jour, la deuxième la dépasse")
        self.assertEqual(play([["market.buy", f"s{n + k}", "660"] for k in (3, 4, 5)]), 0)
        sale = [["market.sell_item", "ore_fragment", "2", "700"], ["acheteur", f"s{n + 6}"], ["temps", 86399], ["temps", 1], ["temps", 7 * 86400]]
        self.assertEqual(play(sale), 0)
        paid = [row["compte"] for row in parite.replay("marche", sale, setup=quiet)]
        self.assertEqual([b - a for a, b in zip(paid, paid[1:])], [0, 0, 700 - 21, 0], "le prix moins la part du port, un jour après, une seule fois")
        self.assertIn("Ce qui dépasse la valeur habituelle passe ta limite d’envoi", seen)

        def young(p):
            quiet(p)
            p.game.world.levels[partie.ME] = 7
        play([["market.buy", f"s{n + 1}", "700", way]], young)
        self.assertIn("Un prix aussi haut s’ouvre au niveau 8, comme les envois", seen)

    def test_the_highest_ordinary_price_of_everything(self):
        """Chaque objet qui se vend, puis des animaux jusqu'au plafond : le prix habituel ne retient rien, une pièce de plus si."""
        ages, w, steps, held = (1, 2, 12, 40), partie.shared().game.world, [], []
        things = [i for i, row in w.rules.items.items() if row["tradable"]]

        def ready(p):
            p.give("Nérissane", 4000, [(i, 3) for i in things])
            for n, a in zip(ages, mine(p)[-len(ages):]):
                a.generation = n
        for verb, thing, *count in [("market.sell_item", i, n) for i in things for n in (1, 3)] + [("market.sell_animal", a.id) for a in mine(partie.shared())[-len(ages):]]:
            for over in (0, 1):
                steps += [[verb, thing, *map(str, count), over], ["market.cancel", f"s{w._serial + 1 + len(held)}"]]
                held.append(over)
        p = partie.build()
        ready(p)
        for step in steps[::2]:
            thing, count = step[1], [int(n) for n in step[2:-1]]
            step[-1] = str(step[-1] + p.game.market.usual({"item": thing, "qty": count[0]} if count else {"animal": thing}))
        self.assertEqual(parite.compare(self, "marche", steps, state, setup=ready), 0)
        rows = parite.replay("marche", steps, setup=ready)[::2]
        self.assertEqual([row["etat"]["ventes"][-1][-1] for row in rows], held)

    def test_buyer_level_announced_to_the_seller(self):
        """`temoins.niveaux`, que l'essai du code C++ compare à l'écran : à ce niveau l'achat passe, juste en dessous il est refusé, et 0 veut dire que personne ne peut payer : le port refuse alors la vente."""
        p, seen = partie.build(), set()
        g, w = p.game, p.game.world
        top = marche.rules(g)["envoi"]["niveau_max"]
        p.give("Nérissane", 10 ** 6)
        p.give("Vadim", 0, [("ore_fragment", 200)])

        def buy(over, level):
            w.levels[partie.ME] = level
            for book in (g.bank.sent, g.market.traded):
                book.clear()                                   # chaque achat est le premier de la semaine
            price = g.market.usual({"item": "ore_fragment", "qty": 1}) + over
            try:
                lid = p.do("Vadim", "market.sell_item", "ore_fragment", 1, price)
            except Refused as e:                               # hors de portée de tout le monde : la vente ne s'ouvre même pas
                self.assertEqual((str(e), dict(levels)[over]), ("Personne ne peut payer ce prix", 0))
                return False
            try:
                p.do("Nérissane", "market.buy", lid, price, 100)
            except Refused as e:
                p.do("Vadim", "market.cancel", lid)
                return seen.add(str(e))
            return True
        levels = marche.witnesses(g)["niveaux"]
        self.assertTrue({0, 8, 9, top} <= {level for _, level in levels})
        for over, level in levels:
            with self.subTest(surplus=over, niveau=level):
                self.assertTrue(buy(over, level) if level else not buy(over, top))
                self.assertFalse(buy(over, (level or top) - 1))
        self.assertEqual(seen, {"Ce qui dépasse la valeur habituelle passe ta limite d’envoi", "Un prix aussi haut s’ouvre au niveau 8, comme les envois"})

    def test_an_animal_waits_at_the_relay(self):
        """Il ne se vend pas, et aucun autre ne s'achète avant qu'il ait une place ; les objets, si."""
        def ready(p):
            mine(p)[0].away = True
        g, seen = partie.shared().game, set()
        beast = next(lid for lid, row in g.market.open.items() if "animal" in row)
        thing = next(lid for lid, row in g.market.open.items() if row.get("item") and row["owner"] != partie.ME and g.market.held(lid, partie.ME) == 0 and row["price"] < 300)
        away = mine(partie.shared())[0].id
        free = next(a["id"] for a in marche.animals(g) if a["id"] != away and not (a["attend"] or a["porte"] or a["lie"]))
        steps = [["market.sell_animal", away, "100"], ["market.sell_animal", free, "100"]]
        steps += [["market.buy", lid, str(g.market.open[lid]["price"]), "100"] for lid in (beast, thing)]
        self.assertEqual(parite.compare(self, "marche", steps, state, setup=ready, seen=seen), 2)
        self.assertEqual(seen, {"Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos", "Un animal t’attend au relais : accueille-le d’abord"})
        world = partie.build()
        self.assertFalse(marche.state(world.game)["relais"] or any(a["relais"] for a in marche.animals(world.game)))
        ready(world)
        self.assertTrue(marche.state(world.game)["relais"])
        self.assertEqual([a["relais"] for a in marche.animals(world.game)].count(True), 1)

    def test_refusals_told_before_with_the_words_of_the_server(self):
        """La raison qui éteint le bouton est celle que donnerait le serveur, mot pour mot."""
        root = Path(__file__).resolve().parents[2]
        screen, server = ((root / path).read_text("utf-8").replace("\\u00A0", " ") for path in ("native/interface/market.cpp", "tools/estate/market.py"))
        server += "".join((root / "tools" / "estate" / f"{name}.py").read_text("utf-8") for name in ("bank", "herd"))
        for words in ("Un animal t’attend au relais : accueille-le d’abord", "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos", "Un prix aussi haut s’ouvre au niveau ", ", comme les envois",
                      "Ce qui dépasse la valeur habituelle passe ta limite d’envoi", "Attends d’abord la naissance", "Retire d’abord son équipement et son apparence", "Il t’a suivi dans l’histoire : il ne se vend pas"):
            self.assertIn(words, server)
            self.assertIn(words, screen)

    def test_next_skill_level(self):
        """Le palier annoncé est bien le nombre de recettes qui ouvre le niveau suivant."""
        g = partie.build().game
        for done in (0, 4, 5, 19, 20, 44, 45, 80, 333):
            g.workshop.made[(partie.ME, "forge")] = done
            job = marche.crafts(g)["forge"]
            for made, level in ((job["palier"] - 1, job["niveau"]), (job["palier"], job["niveau"] + 1)):
                g.workshop.made[(partie.ME, "forge")] = made
                self.assertEqual(g.workshop.skill(partie.ME, "forge"), level)


if __name__ == "__main__":
    unittest.main()
