import json
import random
import re
import unittest

from tests.interface import parite
from tools.estate.world import Refused
from tools.interface import donnees, partie
from tools.interface.ecrans import domaines as fiche
from tools.interface.essais import domaines
from tools.interface.fiche import walk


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
        p.give("Nérissane", int(value))
    elif what == "tresor":
        w.grant(g.guilds.guild_of(partie.ME).holder, int(value))
    elif what == "verrou":
        p.do("Nérissane", "bank.guard", True)
    elif what == "rang":
        g.guilds.guild_of(partie.ME).ranks[partie.ME] = value
    elif what == "animaux":
        for a in g.herd.animals.values():
            if a.owner == partie.ME:
                if a.pen:
                    w.apply(g.herd.settle_pen, a.pen)       # le temps passé a usé les objets, comme avec « animal.move »
                a.pen = None


class Domaines(unittest.TestCase):
    def replay(self, operations, setup=lambda p: None):
        """Joue la même suite des deux côtés, compare chaque raison et chaque état, et rend les raisons de refus."""
        p, reasons = partie.build(), []
        setup(p)
        for step, ((verb, *args), got) in enumerate(zip(operations, parite.replay("domaines", operations, setup=setup), strict=True)):
            reason = None
            if verb == "fait":
                fact(p, *args)
            else:
                try:
                    p.do("Nérissane", verb, *parite.typed(verb, args))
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
        fees = sorted({r["price_gold"] for o in rules.offers.values() for r in o.get("rooms", ())})
        for seed in range(6):
            dice = random.Random(seed)
            pick = dice.choice
            seen = lambda: pick([(), (), (), ("",), ("0",), (str(pick(prices)),), ("1e3",)])          # le prix lu à l'écran, facultatif
            cost = lambda: pick([(), (), (), ("",), (str(pick(fees)),), ("1e3",)])
            making = [lambda: ["estate.buy", pick(plots), *seen()]] * 7 + [lambda: ["estate.room", pick(ids), pick(rooms), *cost()]] * 5 + [lambda: ["estate.upgrade", pick(ids), *seen()]] * 3 + [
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

    def test_a_sale_gives_back_only_what_never_served(self):
        """Un enclos vendu rend ses objets encore neufs, et perd les autres ; les murs et les sols payés à part sont perdus. Les nombres donnés à l'écran sont ceux de la vente."""
        def setup(p):
            p.give("Nérissane", 900, [("pen_trough", 2), ("pen_chimes", 1)])
            p.do("Nérissane", "estate.upgrade", "e6")
            p.do("Nérissane", "pen.object", "e6", "pen_trough")
            p.game.world.advance(10)                            # les animaux de l'enclos s'en servent
            for item in ("pen_chimes", "pen_trough"):
                p.do("Nérissane", "pen.object", "e6", item)
            p.do("Nérissane", "estate.style", "e5", "main", "walls", "nacre")

        p = partie.build()
        worn = p.game.herd.objects_left("e6")                   # déjà en place, et déjà employés
        setup(p)
        w, before = p.game.world, dict(p.game.world.items)
        pen, house = (next(d for d in domaines.holdings(p.game, partie.ME) if d["id"] == e) for e in ("e6", "e5"))
        self.assertEqual((pen["objets"], pen["neufs"], house["finitions"], house["neufs"]), (worn + 3, 2, 1, 0))
        fact(p, "animaux")
        self.assertEqual(p.game.herd.objects_left("e6"), worn + 3)
        p.do("Nérissane", "estate.sell", "e6")
        back = {i: n - before.get((who, i), 0) for (who, i), n in w.items.items() if who == partie.ME and n != before.get((who, i), 0)}
        self.assertEqual(back, {"pen_trough": 1, "pen_chimes": 1})
        purse = w.gold[partie.ME]
        p.do("Nérissane", "estate.sell", "e5")
        self.assertEqual(w.gold[partie.ME] - purse, int(house["paye"] * w.rules.estate["refund_ratio"]))      # rien pour le mur de nacre
        self.replay([["fait", "animaux"], ["estate.sell", "e6"], ["estate.sell", "e5"]], setup)

    def test_the_trials_reach_every_rule(self):
        """Les épreuves de l'essai natif passent par chaque raison de ne pas acheter, et par les bords de la limite du jour."""
        rows = domaines.trials()
        seen = [r["raison"] for r in rows]
        for reason in ("", "Limite de retrait du jour atteinte", "Ton rang ne permet pas de dépenser le trésor", "Ton rang ne le permet pas", "Tu n’as pas ce droit ici", "Or insuffisant",
                       "Rends-toi d’abord dans cette ville", "Tu as déjà une maison dans cette ville", "Tu possèdes déjà ce type de domaine"):
            self.assertGreaterEqual(seen.count(reason), 5, reason)
        self.assertGreater(sum(r.get("reste") is not None for r in rows), 15)
        self.assertGreater(sum(r["raison"] == "" and r["depense"][0] < r["heure"] // 86400 and sum(r["depense"][1:]) > 0 for r in rows), 5, "dépense de la veille")
        self.assertIn(0, [r.get("reste") for r in rows], "jusqu'au dernier or")

    def test_a_locked_account_spends_no_guild_gold(self):
        """Compte verrouillé : le trésor de la guilde ne bouge plus, ma bourse si."""
        rules = partie.shared().game.world.rules
        loft = next(r for r in rules.offers[partie.shared().game.estates.owned["e5"].offer]["rooms"] if r["id"] == "loft")["price_gold"]
        said = self.replay([["fait", "tresor", 9000], ["fait", "or", 3000], ["fait", "verrou"], ["estate.buy", "plot_orea_refuge_guild_house_01"], ["estate.buy", "plot_orea_heights_guild_hq_01"], ["estate.upgrade", "e2"],
                            ["estate.room", "e5", "loft", str(loft + 1)], ["estate.room", "e5", "loft", str(loft)], ["estate.room", "e5", "loft", str(loft + 1)]])
        self.assertGreaterEqual(said.count("Ton compte est verrouillé"), 2)
        self.assertEqual(said[-2:], ["Le prix a changé", "Cette pièce existe déjà"])

    def test_only_visible_discounts_are_announced(self):
        """Une spécialité que l'arrondi laisse au prix ordinaire n'est pas montrée comme moins chère ; toutes les autres le sont."""
        rules = partie.shared().game.world.rules
        shown = {v["id"]: v["specialites"] for v in domaines.registry(rules)["villes"]}
        for city in rules.estate["cities"]:
            for item in city["specialties"]:
                p = partie.build()
                p.give("Nérissane", 5000)
                p.game.truces.enter(partie.ME, city["zone_ids"][0])
                price = p.do("Nérissane", "market.shop", item, 1)
                self.assertEqual(item in shown[city["id"]], price < rules.items[item]["npc_reference_gold"], item)
        self.assertNotIn("rib_bread", shown["city_vesperine"])

    def test_worn_objects_leave_their_place(self):
        """Un objet d'enclos usé ne compte plus, comme pour le serveur qui le retire à la pose suivante. Lire ne change rien."""
        p, pen = partie.build(), "e6"
        herd, count = p.game.herd, lambda: next(d["objets"] for d in domaines.holdings(p.game, partie.ME) if d["id"] == pen)
        most = p.game.world.rules.offers[p.game.estates.owned[pen].offer]["objects_max"]
        herd.pens[pen].objects = {}
        p.give("Nérissane", 0, [("pen_trough", most + 1)])
        for _ in range(most):
            p.do("Nérissane", "pen.object", pen, "pen_trough")
        self.assertEqual(count(), most)
        with self.assertRaises(Refused):
            p.do("Nérissane", "pen.object", pen, "pen_trough")
        life = p.game.world.rules.objects["pen_trough"]["life_h"]
        p.game.world.advance(life - 1)
        self.assertEqual(count(), most)
        p.game.world.advance(2)
        before = dict(herd.pens[pen].objects)
        self.assertEqual(count(), 0)
        self.assertEqual(herd.pens[pen].objects, before)
        p.do("Nérissane", "pen.object", pen, "pen_trough")
        self.assertEqual((count(), len(herd.pens[pen].objects)), (1, 1))
        fact(p, "animaux")                                      # un enclos vide ne les use pas
        p.game.world.advance(life + 1)
        self.assertEqual(count(), 1)

    def test_rails_reach_the_end(self):
        """La course des curseurs, écrite dans le C++, est celle de la fiche : hauteur du rail moins celle du curseur."""
        source = (parite.HERE.parents[1] / "native" / "interface" / "estates.h").read_text("utf-8")
        runs = {k: int(v) for k, v in re.findall(r"(k\w+Run) = (\d+)", source)}
        rails = {w["name"]: w["slot"]["h"] for w, _ in walk(fiche.build()["root"]) if w.get("name") in ("Rail", "RailAmis")}
        self.assertEqual(runs, {"kRailRun": rails["Rail"] - 60, "kPeopleRun": rails["RailAmis"] - 60})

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
