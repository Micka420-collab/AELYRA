import json
import random
import unittest
from collections import Counter

from tests.interface import parite
from tools.estate.game import COMMANDS
from tools.estate.world import Refused
from tools.interface import partie
from tools.interface.essais import banque

ME, CITY = partie.ME, {"city_orea": "orea_quay", "city_cindre": "cindre", None: "silent_city"}
WAITS = (41, 733, 1511, 5003, 20011, 40009, 95027)          # secondes, jamais un compte rond : aucune échéance ne tombe pile entre deux calculs


def coffer(name):
    """Identifiant d'un coffre de la partie commune : il change dès que cette partie gagne une vente ou un meuble."""
    return next(k for k, c in partie.shared().game.bank.coffers.items() if c.name == name)


def go(p, city):
    p.game.world.apply(p.game.truces.enter, ME, CITY[city], True)


def keep(p):
    p.game.world.apply(p.game.bank.keep, ME)


FACTS = {"garder": keep, "ville": go}


def draw(p, dice):
    """Une demande au hasard, tirée de l'état du moment, souvent bonne, souvent refusée."""
    g, w, b = p.game, p.game.world, p.game.bank
    mine, purse, account = list(b.coffers), w.gold[ME], w.gold[b.account(ME)]
    held = [i for (who, i), n in w.items.items() if who == ME and n]
    def sum_of(top): return str(dice.choice((0, -5, 1, 7, max(1, top // 3), top, top + 1, 10 ** 10)))
    def item(): return dice.choice(held)
    def someone(): return "c:" + dice.choice(("Bastorin", "Mirène", "Taro", "Vadim", "Séléné", "Écume", "Jorne", "Nérissane", "bastorin", "Personne", ""))
    kind = dice.choice(("temps", "temps", "deposit", "deposit", "withdraw", "send", "send", "send", "cancel", "guard", "open", "put", "put", "put", "take", "take", "take", "share", "share", "grow", "close", "ville", "garder"))
    vid = dice.choice(mine + ["v0"])
    if kind == "temps":
        return ["temps", dice.choice(WAITS)]
    if kind == "garder":
        return ["garder"]
    if kind == "ville":
        return ["ville", dice.choice(("city_orea", "city_orea", "city_orea", "city_cindre", None))]
    if kind == "deposit":
        return ["bank.deposit", sum_of(purse)]
    if kind == "withdraw":
        return ["bank.withdraw", sum_of(account)]
    if kind == "guard":
        return ["bank.guard", dice.choice(("false", "false", "true"))]
    if kind == "send":
        gold = dice.choice((0, 1, 20, 60, 90, 501, b.left(ME), b.left(ME) + 1, account))
        return ["bank.send", someone(), str(gold), str(b.fee(gold) + dice.choice((0, 0, 0, 0, 1)) if gold else 0), dice.choice(("gift", "debt", "guild_help", "bribe") if dice.random() < .3 else ("gift",))]
    if kind == "cancel":
        return ["bank.cancel", dice.choice([*b.routes.get(ME, ()), *b.pending, "t1"])]
    if kind == "open":
        return ["coffer.open", dice.choice(("me", "me", "guild", "autre")), dice.choice(("Cale sèche", "L’Écrin de Nérissane", "ab", " Cale", "Deux  mots", "Prix$", "1234", "Un nom beaucoup trop long pour lui", "Cаle")), *dice.choice(((), (), ("",), ("100",), ("0",)))]
    if kind == "put":
        return ["coffer.put", vid, item(), str(dice.choice((0, 1, 5, 60, 400, w.items[(ME, item())])))]
    if kind == "take":
        c = b.coffers.get(vid)
        inside = [i for (who, i), n in w.items.items() if c and who == c.holder and n] or ["ore_fragment"]
        one = dice.choice(inside)
        return ["coffer.take", vid, one, str(dice.choice((0, 1, 2, w.items.get(("v:" + vid, one), 0), 900)))]
    if kind == "share":
        return ["coffer.share", vid, dice.choice((someone(), "officer", "member")), dice.choice(("", "look", "put", "take", "own"))]
    return ["coffer." + kind, vid]


def play(seed, count):
    """Tire les demandes en les jouant sur un monde à part, pour qu'elles visent de vrais coffres et de vrais envois."""
    p, dice, out = partie.build(), random.Random(seed), []
    for _ in range(count):
        verb, *args = op = draw(p, dice)
        out.append(op)
        if verb == "temps":
            p.game.world.advance(args[0] / 3600)
            p.game.world.apply(p.game.bank.deliver)
        elif verb in FACTS:
            FACTS[verb](p, *args)
        else:
            try:
                p.do("Nérissane", verb, *parite.typed(verb, args))
            except Refused:
                pass
    return out


class Banque(unittest.TestCase):
    def test_same_rules_as_the_server(self):
        verbs = Counter()
        for seed in range(6):
            operations = play(seed, 260)
            verbs.update(o[0] for o in operations)
            self.assertGreater(parite.compare(self, "banque", operations, banque.state, facts=FACTS), 60)
        self.assertLessEqual({k for k in COMMANDS if k.startswith(("bank.", "coffer."))}, set(verbs))

    def test_every_refusal_is_reached(self):
        """Les raisons de tools/estate/bank.py que l'écran doit savoir montrer sont toutes rencontrées, mot pour mot."""
        seen = set()

        class Spy(unittest.TestCase):
            def assertEqual(self, a, b, msg=None):
                if type(a) is str and a:
                    seen.add(a)
                super().assertEqual(a, b, msg)
        mine, common, shown = map(coffer, ("Réserve du quai", "Coffre commun", "Vitrine de Mirène"))
        far = [["bank.withdraw", "99999"], ["bank.guard", "true"], ["bank.withdraw", "5"], ["coffer.take", mine, "ore_fragment", "1"], ["bank.guard", "true"], ["bank.guard", "false"], ["bank.withdraw", "5"], ["temps", 86413], ["bank.withdraw", "5"],
               ["bank.send", "c:Vadim", "10", "1", "gift"], ["bank.send", "c:Personne", "10", "1", "gift"], ["bank.send", "c:Bastorin", "10", "9", "gift"], ["bank.send", "c:Bastorin", "841", "26", "gift"],
               *[["bank.send", "c:Bastorin", "5", "1", "gift"]] * 11, ["bank.cancel", "t1"],
               ["coffer.open", "me", "Cale"], ["coffer.open", "me", "Soute"], ["coffer.open", "me", "Pont"], ["coffer.open", "me", "Mât"], ["coffer.open", "guild", "x"],
               ["coffer.put", common, "quay_map", "1"], ["coffer.put", shown, "ore_fragment", "1"], ["coffer.close", mine], ["coffer.share", mine, "c:Personne", "look"], ["ville", None], ["bank.deposit", "5"]]
        parite.compare(Spy(), "banque", far, banque.state, facts=FACTS)
        for text in ("Ton compte est verrouillé", "C’est déjà fait", "Destinataire introuvable", "Les frais ont changé", "Limite d’envoi atteinte", "Trop d’envois en route", "Cet envoi est déjà arrivé", "Or insuffisant",
                     "Nom invalide", "Cet objet est lié à toi", "Tu n’as pas accès à ce coffre", "Vide d’abord ce coffre", "Personnage introuvable", "Il faut être dans une ville"):
            self.assertIn(text, seen)

    def test_limits_of_a_coffer(self):
        """Coffre plein, plus grande taille, trop d'invités, assez pris : les quatre bornes, atteintes par de vraies demandes."""
        def rich(p):
            p.give("Nérissane", 9000, [("ore_fragment", 60000)])
        mine = coffer("Réserve du quai")
        fill = [["coffer.put", mine, "ore_fragment", str(n)] for n in (1000, 4000, 50000)] + [["coffer.grow", mine]] * 5
        guests = [["coffer.share", mine, "c:" + n, "look"] for n in partie.LEVELS if n != "Nérissane"]
        takes = [["coffer.take", coffer("Cale de Taro"), "ore_fragment", "1"]] * 21
        p, answers = partie.build(), []
        rich(p)
        for verb, *args in [*fill, *guests, *takes]:
            try:
                p.do("Nérissane", verb, *parite.typed(verb, args))
                answers.append("")
            except Refused as e:
                answers.append(str(e))
        for text in ("Ce coffre est plein", "Ce coffre a déjà sa plus grande taille", "Trop de personnes ont accès à ce coffre", "Tu as assez pris dans ce coffre aujourd’hui"):
            self.assertIn(text, answers)
        self.assertEqual(parite.compare(self, "banque", [*fill, *guests, *takes], banque.state, setup=rich, facts=FACTS), sum(map(bool, answers)))

    def test_dear_sales_on_their_way(self):
        """Vendeuse, l'or d'une vente très chère arrive le lendemain ; acheteuse, elle ne se reprend pas. Tout compte dans les frais de garde."""
        n, seen = partie.build().game.world._serial, set()

        def sales(p):
            for who in ("Nérissane", "Vadim"):
                p.give(who, 90000, [("ore_fragment", 5)])
            for seller, buyer in (("Nérissane", "Vadim"), ("Vadim", "Nérissane")):
                lid = p.do(seller, "market.sell_item", "ore_fragment", 1, 600)
                p.do(buyer, "market.buy", lid, 600)
        steps = [["bank.cancel", f"t{n + 4}"], ["bank.cancel", f"t{n + 2}"], ["temps", 86399], ["bank.cancel", f"t{n + 4}"], ["temps", 1], ["bank.cancel", f"t{n + 4}"], ["temps", 604800], ["garder"]]
        parite.compare(self, "banque", steps, banque.state, setup=sales, facts=FACTS, seen=seen)
        self.assertEqual(seen, {"Cet achat est conclu", "Cet envoi est déjà arrivé"})

        p = partie.build()
        before = banque.state(p)
        sales(p)
        state = banque.state(p)
        self.assertEqual([(v["de"], v["arrivee"] - round(p.game.world.now * 3600)) for v in state["ventes"]], [("Vadim", 86400)])
        self.assertEqual(state["recus"], before["recus"], "une vente encore en route n'est pas dite reçue")
        self.assertEqual(state["garde"]["fortune"], state["or"] + state["compte"] + state["ventes"][0]["or"] + sum(r["or"] + r["frais"] for r in state["route"]))

    def test_prices_seen_and_locks(self):
        """Prix lu à l'écran, verrou d'une autre personne, limite du trésor, et trésor d'une guilde presque vide."""
        mine, taro, seen = coffer("Réserve du quai"), coffer("Cale de Taro"), set()

        def setup(p):
            p.give("Nérissane", 9000)
            p.do("Taro", "bank.guard", True)
            p.game.world.grant(p.game.guilds.guild_of(ME).holder, 5000)
        rows = partie.shared().game.world.rules.economy["bank"]["coffers"]
        size = rows["growth"][0]["price_gold"]
        steps = [["coffer.take", taro, "ore_fragment", "1"], ["coffer.grow", mine, str(size - 1)], ["coffer.grow", mine, str(size)], ["coffer.grow", mine, ""], ["coffer.open", "me", "Cale", "1"],
                 ["coffer.open", "me", "Cаle"], *[["coffer.open", "guild", name] for name in ("Cale haute", "Cale basse", "Soute", "Grand pont")], ["bank.guard", "true"], ["coffer.grow", mine], ["coffer.close", mine],
                 ["coffer.share", mine, "c:Bastorin", "look"], ["coffer.share", mine, "c:Taro", ""], ["coffer.open", "me", "Cаle"], ["coffer.open", "guild", "x"], ["coffer.open", "autre", "Cale"]]
        parite.compare(self, "banque", steps, banque.state, setup=setup, facts=FACTS, seen=seen)
        self.assertLessEqual({"Le compte de son propriétaire est verrouillé", "Le prix a changé", "Limite de retrait du jour atteinte", "Ton compte est verrouillé", "Nom invalide : un seul alphabet par nom"}, seen)

        def chief(rights):                                     # agrandir un coffre de guilde : même droit et même limite du jour que l'ouvrir
            def setup(p):
                p.game.world.grant(p.game.guilds.guild_of(ME).holder, 9000)
                p.game.world.rules.ranks["officer"]["permissions"] = rights
            return setup
        common = ["coffer.grow", coffer("Coffre commun")]
        for rights, said in ((["promote", "build", "withdraw"], "Limite de retrait du jour atteinte"), (["promote", "build"], "Ton rang ne permet pas de dépenser le trésor")):
            with self.subTest(said):
                seen = set()
                parite.compare(self, "banque", [*[common] * 4, ["temps", 86400], common], banque.state, setup=chief(rights), facts=FACTS, seen=seen)
                self.assertEqual(seen, {said})

        def alone(p):                                          # Nérissane dirige une guilde de deux personnes : son trésor compte avec son or
            p.give("Nérissane", 60000)
            p.game.world.apply(p.game.guilds._remove, p.game.guilds.guild_of(ME), ME)
            p.do("Nérissane", "guild.create", "Les Voiles")
            p.do("Nérissane", "guild.deposit_gold", 40000)
        p = partie.build()
        alone(p)
        self.assertGreater(banque.state(p)["garde"]["fortune"], 60000)
        self.assertEqual((banque.state(p)["garde"]["tresor"], banque.state(partie.build())["garde"]["tresor"]), (40000, 0))
        self.assertEqual(parite.compare(self, "banque", [["temps", 604800], ["garder"], ["bank.withdraw", "5"], ["temps", 604800], ["garder"]], banque.state, setup=alone, facts=FACTS), 0)

        def selling(p):                                        # et la guilde vient de vendre très cher : cet or-là compte aussi, en route puis arrivé
            alone(p)
            p.game.world.apply(p.game.bank.hold, "c:Halcyon", p.game.guilds.guild_of(ME).holder, 700, 100)
        selling(p := partie.build())
        self.assertEqual(banque.state(p)["garde"]["tresor"], 40700)
        self.assertEqual(parite.compare(self, "banque", [["bank.deposit", "5"], ["temps", 86401], ["bank.deposit", "5"], ["temps", 604800], ["garder"]], banque.state, setup=selling, facts=FACTS), 0)

    def test_a_hidden_coffer_still_counts(self):
        """Le prix d'un coffre de guilde suit tous ceux de la guilde, même ceux que ce rang ne voit pas."""
        def hide(p):
            founder = next(who for who, rank in p.game.guilds.guild_of(ME).ranks.items() if rank == "founder")
            p.do(founder[2:], "coffer.share", coffer("Coffre commun"), "officer", None)
        p = partie.build()
        hide(p)
        seen = banque.state(p)
        self.assertEqual((seen["guilde"]["coffres"], [c for c in seen["coffres"] if c["qui"] == "guilde"]), (1, []))
        opening, seen = [["coffer.open", "guild", "Cale haute", "0"], ["coffer.open", "guild", "Cale haute", "300"], ["coffer.open", "guild", "Soute", "900"]], set()
        self.assertEqual(parite.compare(self, "banque", opening, banque.state, setup=hide, seen=seen), 2, "le deuxième coffre coûte 300, pas rien")
        self.assertEqual(seen, {"Le prix a changé", "Limite de retrait du jour atteinte"})

    def test_lock_of_an_owner(self):
        """Le verrou d'une autre personne n'est lu que par qui peut prendre dans son coffre : à lui seul le serveur le dirait."""
        p = partie.build()
        locks = lambda: {c["nom"]: c["verrou"] for c in banque.state(p)["coffres"]}
        self.assertEqual(locks(), {"Réserve du quai": None, "Coffre commun": None, "Cale de Taro": {"ferme": False, "ouverture": 0}, "Vitrine de Mirène": None})
        for name in ("Taro", "Mirène"):
            p.do(name, "bank.guard", True)
        self.assertEqual((locks()["Cale de Taro"], locks()["Vitrine de Mirène"]), ({"ferme": True, "ouverture": 0}, None))
        p.do("Taro", "bank.guard", False)
        self.assertEqual(locks()["Cale de Taro"], {"ferme": False, "ouverture": round((p.game.world.now + 24) * 3600)})

    def test_witnesses_cover_the_rules(self):
        """Les réponses que l'essai natif compare à l'écran passent par chaque refus, et par assez de demandes acceptées."""
        seen = {kind: Counter(row[-1] for row in rows) for kind, rows in banque.witnesses().items()}
        reasons = {"tresor": ("Ton rang ne le permet pas", "Tu as déjà tous tes coffres", "Ton rang ne permet pas de dépenser le trésor", "Limite de retrait du jour atteinte", "Or insuffisant"),
                   "regler": ("Ton compte est verrouillé", "Ce coffre a déjà sa plus grande taille", "Or insuffisant", "Vide d’abord ce coffre"),
                   "envoi": ("Les envois s’ouvrent au niveau 8", "Limite d’envoi atteinte", "Trop d’envois en route", "Or insuffisant")}
        for kind, all_ in reasons.items():
            self.assertEqual(set(seen[kind]), {"", *all_})
            self.assertGreaterEqual(min(seen[kind].values()), 5, kind)
            self.assertGreaterEqual(seen[kind][""], 40, kind)

    def test_nothing_of_the_server_reaches_the_screen(self):
        """Un blocage ou un envoi que l'on ne doit pas voir n'est jamais dans ce que lit l'écran."""
        data = banque.build(None, "Yin")
        self.assertIn("Vadim", data["serveur"]["bloques"])
        self.assertNotIn("Vadim", json.dumps([data["regles"], data["etat"]], ensure_ascii=False))
        self.assertTrue(data["serveur"]["attendus"])
        for due in data["serveur"]["attendus"]:
            self.assertNotIn(due["id"], json.dumps(data["etat"]))


if __name__ == "__main__":
    unittest.main()
