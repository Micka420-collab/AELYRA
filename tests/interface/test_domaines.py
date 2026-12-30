import json
import random
import unittest

from tests.interface import parite
from tools.estate.world import Refused
from tools.interface import donnees, partie
from tools.interface.ecrans import domaines as fiche
from tools.interface.essais import domaines


def state(p):
    g = p.game
    side = domaines.side(g, partie.ME)
    return {"or": g.world.gold[partie.ME], "tresor": side and [side["or"], side["depense"]], "sac": partie.purse(p)["sac"], "ville": g.cities.of(partie.ME), "domaines": domaines.holdings(g, partie.ME)}


def fact(p, what, value=None):
    """Ce que le serveur constate sans demande. La page d'essai le joue avec le même verbe, « fait »."""
    g, w = p.game, p.game.world
    if what == "aller":
        g.truces.enter(partie.ME, value or "flank_pastures")
    elif what == "or":
        p.give("Yin", int(value))
    elif what == "tresor":
        w.grant(g.guilds.guild_of(partie.ME).holder, int(value))
    elif what == "rang":
        g.guilds.guild_of(partie.ME).ranks[partie.ME] = value
    elif what == "animaux":
        for a in g.herd.animals.values():
            if a.owner == partie.ME:
                a.pen = None


class Domaines(unittest.TestCase):
    def replay(self, operations):
        """Joue la même suite des deux côtés, compare chaque raison et chaque état, et rend les raisons de refus."""
        p, reasons = partie.build(), []
        for step, ((verb, *args), got) in enumerate(zip(operations, parite.replay("domaines", operations), strict=True)):
            reason = None
            if verb == "fait":
                fact(p, *args)
            else:
                try:
                    p.do("Yin", verb, *parite.typed(verb, args))
                    reason = ""
                except Refused as e:
                    reason = str(e)
                    reasons.append(reason)
            self.assertEqual(reason, got["raison"], f"étape {step} : {verb} {args}")
            self.assertEqual(json.loads(json.dumps(state(p))), got["etat"], f"étape {step} : {verb} {args}")
        self.assertEqual(p.game.world.audit(), [])
        return reasons

    def test_same_rules_as_the_server(self):
        rules = partie.shared().game.world.rules
        plots, start = [*rules.plots, "plot_nulle_part"], partie.shared().game.world._serial
        ids = ["e2", "e4", "e5", "e6", "e999", *(f"e{start + n}" for n in range(1, 9))]
        rooms = sorted({r["id"] for o in rules.offers.values() for r in o.get("rooms", ())}) + ["toit"]
        prices = sorted({o["price_gold"] for o in rules.offers.values()})
        towns = [c["zone_ids"][0] for c in rules.estate["cities"]]
        for seed in range(6):
            dice = random.Random(seed)
            pick = dice.choice
            seen = lambda: pick([(), (), (), ("",), ("0",), (str(pick(prices)),), ("1e3",)])          # le prix lu à l'écran, facultatif
            making = [lambda: ["estate.buy", pick(plots), *seen()]] * 7 + [lambda: ["estate.room", pick(ids), pick(rooms)]] * 5 + [lambda: ["estate.upgrade", pick(ids), *seen()]] * 3 + [
                lambda: ["estate.sell", pick(ids)], lambda: ["estate.access", pick(ids), pick([*rules.estate["access"], "voisins"])],
                lambda: ["estate.friend", pick(ids), pick(["c:Taro", "c:Mirène", "c:Zoé", "c:Séléné", "Taro", "c:" + "a" * 79]), pick(["true", "false"])],
                lambda: ["fait", "aller", pick([*towns, ""])], lambda: ["fait", "aller", pick(towns)], lambda: ["fait", "or", pick([10, 400, 3000])], lambda: ["fait", "tresor", 900],
                lambda: ["fait", "rang", pick(["founder", "officer", "officer", "member", "recruit"])]]
            operations = [pick(making)() for _ in range(260)]
            operations.insert(120, ["fait", "animaux"])
            reasons = self.replay(operations)
            self.assertGreater(len(reasons), 60)
            self.assertLess(len(reasons), 240)

    def test_every_refusal_is_reached(self):
        """Une suite écrite à la main passe par chaque refus des commandes de cet écran, sauf « Tu n’as pas de guilde »."""
        shore, start = "plot_ostrelle_house_01", partie.shared().game.world._serial
        operations = [
            ["estate.buy", "plot_nulle_part"], ["estate.buy", shore], ["estate.buy", "plot_orea_quay_house_02"], ["estate.buy", "plot_orea_refuge_house_01"],
            ["estate.buy", "plot_orea_heights_guild_hq_01"], ["fait", "rang", "member"], ["estate.buy", "plot_orea_refuge_guild_house_01"], ["estate.upgrade", "e2"], ["estate.access", "e2", "public"],
            ["fait", "rang", "officer"], ["estate.sell", "e2"], ["fait", "tresor", 900], ["estate.buy", "plot_orea_refuge_guild_house_01", "1"], ["estate.buy", "plot_orea_refuge_guild_house_01"], ["estate.sell", "e4"], ["estate.sell", "e6"], ["fait", "animaux"], ["estate.sell", "e6"],
            ["estate.room", "e5", "loft"], ["estate.room", "e5", "loft"], ["estate.room", "e5", "garden"], ["estate.upgrade", "e5"], ["estate.upgrade", "e999"], ["estate.access", "e5", "voisins"],
            ["estate.friend", "e5", "Taro", "true"], ["fait", "aller", "ostrelle"], ["estate.buy", shore], ["estate.buy", "plot_ostrelle_house_02"], ["fait", "aller", "cindre"], ["estate.buy", "plot_cindre_house_02"],
            *(["estate.friend", "e5", f"c:Ami{n:03}", "true"] for n in range(100)), ["fait", "rang", "founder"], ["estate.sell", "e2"], ["estate.sell", "e5"], ["estate.upgrade", f"e{start + 1}"]]
        reasons = set(self.replay(operations))
        self.assertLessEqual({
            "Terrain inconnu", "Rends-toi d’abord dans cette ville", "Tu as déjà une maison dans cette ville", "Tu possèdes déjà ce type de domaine", "Ton rang ne le permet pas", "Tu n’as pas ce droit ici",
            "L’alcôve est à toi pour toujours", "Déplace d’abord les animaux", "Cette pièce existe déjà", "Pièce inconnue", "Ce domaine a déjà sa plus grande taille", "Domaine inconnu", "Choix inconnu",
            "Personnage inconnu", "Or insuffisant", "Ta liste est pleine", "Le prix a changé", "Limite de retrait du jour atteinte"}, reasons)

    def test_the_book_fits_the_screen(self):
        """Le registre réel tient dans les cases de la fiche : aucune pièce ni aucune ville n'est cachée sans défilement."""
        book = domaines.build(donnees.Places(), "Yin")["registre"]
        self.assertEqual(len(book["terrains"]), 37)
        self.assertLessEqual(len(book["villes"]) + 1, fiche.TOWNS)
        after = {o["suite_de"]: o["id"] for o in book["offres"] if o["suite_de"]}
        for o in book["offres"]:
            sizes, at = 0, o["id"]
            while at in after:
                sizes, at = sizes + 1, after[at]
            self.assertLessEqual(len(o["pieces"]) + sizes + (o["sorte"] == "pen"), fiche.LOTS, o["id"])
        for v in book["villes"]:
            self.assertLessEqual(len(v["specialites"]), fiche.SPECIALTIES)
            self.assertLessEqual(sum(t["ville"] == v["id"] for t in book["terrains"]), fiche.ROWS, v["nom"])


if __name__ == "__main__":
    unittest.main()
