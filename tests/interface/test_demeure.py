import json
import random
import unittest

from tests.interface import parite
from tools.interface import partie
from tools.interface.essais import demeure


def state(p):
    g, w = p.game, p.game.world
    bag = lambda who: {i: n for (h, i), n in sorted(w.items.items()) if h == who and n}
    return {"or": w.gold[partie.ME], "sac": bag(partie.ME), "demeures": {
        e.id: {"caisse": w.gold[e.owner], "depense": spent(g, e), "sac": bag(e.owner) if e.owner.startswith("g:") else None,
               "salles": {r["id"]: [b["walls"], b["floors"], [list(row) for row in b["layout"]]] for r in w.rules.offers[e.offer]["rooms"] if (b := e.rooms.get(r["id"]))}}
        for e in demeure.homes(p)}}


def spent(g, e):
    return g.guilds.guilds[e.owner[2:]].withdrawn.get(partie.ME) if e.owner.startswith("g:") else None


class Demeure(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        dice, p = random.Random(17), partie.build()
        rules, homes = p.game.world.rules, demeure.homes(p)
        kinds, styles = sorted(rules.furniture), rules.estate["styles"]
        operations = []
        for _ in range(260):
            e = dice.choice(homes)
            rooms = rules.offers[e.offer]["rooms"]
            room = dice.choice(rooms)
            home, name = dice.choice((e.id, e.id, e.id, e.id, "e999")), dice.choice((room["id"],) * 9 + ("grenier",))
            verb = dice.choice(("furnish",) * 6 + ("style", "style", "room"))
            if verb == "style":
                part = dice.choice(("walls", "floors", "walls", "floors", "roof"))
                operations.append(["estate.style", home, name, part, dice.choice([s["id"] for s in styles.get(part, styles["walls"])] + ["gold"])])
                continue
            if verb == "room":
                operations.append(["estate.room", home, name, *dice.choice(((), (), ("",), (str(room["price_gold"]),), (str(room["price_gold"] + 1),)))])
                continue
            # Souvent des meubles possédés et bien rangés, parfois n'importe quoi.
            owned = [i for (who, i), n in p.game.world.items.items() if who == e.owner and n and i in rules.furniture]
            built = [r for r in e.rooms.values() for r in r["layout"]]
            source = [i for i, *_ in built] + owned if dice.random() < .75 else kinds
            layout = []
            for item in dice.sample(source, min(len(source), dice.choice((0, 1, 2, 3, 5)))):
                piece = rules.furniture[item]
                x, z = (room[k] / 2 * dice.uniform(-.92, .92) for k in ("width_m", "depth_m"))
                layout.append([item, dice.choice((round(x, 5), round(x * 16) / 16)), round(z, 4), dice.choice((0, 90, 180, 270, -45, round(dice.uniform(-500, 500), 4)))])
                if dice.random() < .1:
                    layout[-1][2] = room["depth_m"] / 2 - piece["d"] / 2 + dice.choice((0, .0004, .0006))
                    layout[-1][3] = 180
            if dice.random() < .06:
                layout.append(dice.choice((["fauteuil_roi", 0, 0, 0], ["astral_chair", None, 0, 0], ["astral_chair", 0, 0], ["astral_chair", 1000.5, 0, 0], ["astral_chair", True, 0, 0])))
            known = [json.dumps(e.rooms[room["id"]]["layout"])] if room["id"] in e.rooms and dice.random() < .15 else []       # l'aménagement du départ, souvent dépassé depuis
            operations.append(["estate.furnish", home, name, json.dumps(layout), *known])
            if dice.random() < .08:                                  # une rangée d'un mur à l'autre
                n = int(room["width_m"] / 1.05)
                operations.append(["estate.furnish", home, name, json.dumps([["salt_bookcase", (i - (n - 1) / 2) * 1.05, -room["depth_m"] / 2 + 1.25, 0] for i in range(n)])])
        operations.append(["estate.furnish", homes[0].id, "main", '[["fauteuil_roi",0,0,0]]'])
        seen = set()
        refused = parite.compare(self, "demeure", operations, state, seen=seen)
        self.assertFalse({"La salle a changé", "On ne pourrait plus entrer dans la pièce", "Demande mal formée", "Ce n’est pas un meuble"} - seen)
        self.assertGreater(refused, 60)
        self.assertGreater(len(operations) - refused, 40, "trop peu de demandes acceptées pour juger les effets")

    def test_the_work_of_someone_else_is_not_replaced(self):
        """L'aménagement d'où part le brouillon doit être encore en place, au millimètre près."""
        e = demeure.homes(partie.shared())[0]
        first, one, two = e.rooms["main"]["layout"], [["sun_rug", 0.5, 0.25, 0]], [["sun_rug", -0.5, 0.25, 90]]
        ask = lambda layout, *known: ["estate.furnish", e.id, "main", json.dumps(layout), *map(json.dumps, known)]
        seen = set()
        self.assertEqual(parite.compare(self, "demeure", [ask(one, first), ask(two, first), ask(two, []), ask(two, [["sun_rug", 0.501, 0.25, 0]]), ask(two, one), ask([], two), ask(one, two), ask(one, []), ask(two)], state, seen=seen), 4)
        self.assertEqual(seen, {"La salle a changé"})

    def test_a_guild_room_takes_from_the_treasury(self):
        """Bâtir chez la guilde demande le droit de retrait et entame la limite du jour, comme un retrait."""
        def build(rank, gold, locked=False):
            def setup(p):
                if locked:
                    p.do("Nérissane", "bank.guard", True)
                g = p.game.guilds.guild_of(partie.ME)
                next(e for e in p.game.estates.owned.values() if e.owner == g.holder and e.rooms).offer = "hq_bastion"     # deux salles à bâtir
                g.ranks[partie.ME] = rank
                p.game.world.gold[g.holder] = gold
            p, seen, rooms = partie.build(), set(), ["council", "forge"]
            e = next(e for e in demeure.homes(p) if e.owner.startswith("g:"))
            parite.compare(self, "demeure", [["estate.room", e.id, r] for r in rooms * 2] + [["temps", 86400]] + [["estate.room", e.id, r] for r in rooms], state, setup=setup, seen=seen)
            return seen
        self.assertIn("Tu n’as pas ce droit ici", build("recruit", 10 ** 6))
        self.assertEqual(build("founder", 10 ** 6, True), {"Ton compte est verrouillé"})
        ranks = {r["id"]: r for r in partie.shared().game.world.rules.estate["guild"]["ranks"]}
        limited = [i for i, r in ranks.items() if "build" in r["permissions"] and "withdraw" in r["permissions"] and r["withdraw_per_day"] is not None]
        for rank in limited:
            self.assertIn("Limite de retrait du jour atteinte", build(rank, 10 ** 6), rank)
        self.assertIn("Or insuffisant", build("founder", 10))
        self.assertEqual(build("founder", 10 ** 6), {"Cette pièce existe déjà"})

    def test_every_judged_layout_keeps_its_answer(self):
        """Les dispositions données aux essais natifs couvrent chaque refus de check_layout."""
        rows = demeure.trials(partie.shared())
        self.assertGreaterEqual(len(rows), 300)
        said = " | ".join(r.get("raison", "") for r in rows)
        for words in ("Trop de meubles", "illisible", "dépasse du mur", "touche un autre meuble", "touche la cheminée", "touche le poêle", "touche l’escalier", "bloque la porte", "On ne pourrait plus entrer dans la pièce"):
            self.assertIn(words, said)
        self.assertGreater(sum("range" in r for r in rows), 150)

    def test_every_offer_fits_the_screen(self):
        """L'écran montre quatre salles au plus ; une offre plus grande n'y tiendrait pas."""
        for offer in partie.shared().game.world.rules.offers.values():
            self.assertLessEqual(len(offer.get("rooms", ())), 4, offer["id"])


if __name__ == "__main__":
    unittest.main()
