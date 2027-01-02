import random
import re
import unittest
from collections import Counter
from pathlib import Path

from tests.interface import parite
from tools.interface import partie
from tools.interface.essais import guilde

ROOT = Path(__file__).resolve().parents[2]


# Ce que le serveur constate sans qu'on le demande, sous le nom que la page lui donne.
FACTS = {
    "arriver": lambda g, who, zone: g.truces.enter(who, zone, confirmed=True),
    "frapper": lambda g, who: g.truces.struck(who),
    "marcher": lambda g, who, x, y: g.voice.place.update({who: ("orea_quay", float(x), float(y))}),
}


def typed(verb, args):
    """Le même texte pour tout le monde, faits du serveur compris."""
    verb = verb.split()[-1]
    return args if verb in FACTS else parite.typed(verb, args)


def others(p):
    """« @Ondine guild.invite » : la même demande, faite par une autre personne."""
    do = p.do

    def by_name(who, verb, *args):
        if verb.startswith("@"):
            who, verb = verb[1:].rsplit(" ", 1)
        return FACTS[verb](p.game, f"c:{who}", *args) if verb in FACTS else do(who, verb, *args)
    p.do = by_name


class Guilde(unittest.TestCase):
    def play(self, operations, setup=others, seen=None):
        return parite.compare(self, "guilde", operations, guilde.view, typed=typed, setup=setup, seen=seen)

    def test_treasury_and_ranks(self):
        """Rangs, trésor, coffre et trophées, au hasard, Nérissane passant d'un rang à l'autre."""
        p = partie.shared()
        own = next(iter(p.game.guilds.guilds.values()))
        asks, victories = list(own.asked), list(own.victories)
        dice = random.Random(3)
        who = ["c:Ondine", "c:Taro", "c:Halcyon", "c:Bastorin", "c:Mirène", "c:Vadim", "c:Nérissane", "Taro", "c:Inconnue"]
        items = ["ore_fragment", "jade_shard", "amber_sap", "thirteenth_stitch", "rib_bread", "inconnu"]
        gold = ["1", "40", "200", "300", "501", "900", "1200", "9000", "0", "-5", "2000000000"]
        ids = [*asks, *(f"ask{p.game.world._serial + n}" for n in range(1, 9)), "ask0"]

        def one():
            mine = [["guild.invite", dice.choice(who)], ["guild.kick", dice.choice(who)], ["guild.promote", dice.choice(who), dice.choice(["officer", "member", "recruit", "roi"])],
                    ["guild.accept", own.id], ["guild.disband"], ["guild.exhibit", *dice.sample([*victories, "slope_mother"], dice.randrange(4))], ["guild.create", "Autre Nom"],
                    *[["guild.deposit_gold", dice.choice(gold)], ["guild.withdraw", dice.choice(gold)], ["guild.ask", dice.choice(gold)], ["guild.refuse", dice.choice(ids)],
                      ["guild.deposit_item", dice.choice(items), dice.choice(("1", "3", "60", "0"))], ["guild.take", dice.choice(items[:3]), dice.choice(("1", "2", "60", "-1"))], ["guild.sign", dice.choice(ids), dice.choice(["900", "1200", "501"])]] * 3,
                    ["temps", dice.choice((7, 7000, 70000, 140000))]]
            theirs = [["@Ondine guild.promote", "c:Nérissane", dice.choice(["officer", "officer", "officer", "member", "founder"])], ["@Nérissane guild.promote", "c:Ondine", "founder"], ["@Halcyon guild.ask", dice.choice(gold)],
                      ["@Ondine guild.sign", dice.choice(ids), dice.choice(["900", "501"])], ["@Ondine guild.invite", "c:Nérissane"], ["@Taro guild.deposit_gold", "40"]]
            return dice.choice(mine if dice.random() < .8 else theirs)
        self.assertGreater(self.play([one() for _ in range(260)]), 60)

    def test_a_life_without_and_with_a_guild(self):
        """Quitter, fonder, inviter, transmettre, dissoudre : chaque chemin dans l'ordre, avec ses refus."""
        own = next(iter(partie.shared().game.guilds.guilds.values()))
        n = partie.shared().game.world._serial
        refused = self.play([
            ["guild.create", "Trop Tôt"], ["guild.leave"], ["guild.leave"], ["guild.deposit_gold", "5"], ["guild.accept", own.id],
            *[["guild.create", name] for name in ("ab", "Un  Vide", " Bord", "123", "Nom!", "x" * 25, "les lanternes du QUAI", "Lès Lanternes-du’Quai")],
            ["@Ondine guild.invite", "c:Nérissane"], ["temps", 700], ["@Vadim guild.create", "Les Gens du Flanc"], ["@Vadim guild.invite", "c:Nérissane"], ["guild.accept", "guild0"], ["guild.accept", f"guild{n + 1}"],
            ["guild.accept", own.id], ["guild.withdraw", "5"], ["guild.leave"], ["guild.accept", f"guild{n + 1}"], ["@Ondine guild.invite", "c:Nérissane"], ["temps", 260000], ["guild.accept", own.id],
            ["guild.create", "Vent d’Est"], ["guild.create", "Encore Une"], ["guild.exhibit"], ["guild.invite", "c:Écume"], ["guild.invite", "c:Ondine"], ["@Écume guild.accept", f"guild{n + 2}"], ["guild.disband"], ["guild.leave"],
            ["guild.deposit_gold", "700"], ["guild.withdraw", "600"], ["guild.deposit_item", "amber_sap", "7"], ["guild.promote", "c:Écume", "founder"], ["guild.promote", "c:Écume", "member"], ["guild.withdraw", "200"],
            ["guild.ask", "80"], ["@Écume guild.sign", f"ask{n + 3}", "80"], ["@Écume guild.promote", "c:Nérissane", "founder"], ["guild.kick", "c:Écume"], ["guild.ask", "50"], ["guild.disband"], ["guild.disband"], ["guild.create", "Vent d’Est"],
        ])
        self.assertGreater(refused, 20)

    def test_two_keys_of_the_treasury(self):
        """Un rang neuf ne signe pas, la règle survit trois jours à qui signait, et l'or d'une vente en route retient la guilde."""
        start, day = partie.shared().game.world._serial, 86400

        def rich(p):
            others(p)
            for who in ("Nérissane", "Écume", "Jorne"):
                p.give(who, 5000)
        own, ask, seen = f"guild{start + 1}", lambda n: f"ask{start + n}", set()
        self.play([
            ["guild.leave"], *[["guild.create", name] for name in ("Lantеrnes", "Лантерны двa", "ʟanternes", "Les ①", "١٢٣", "Les Ianternes du Quai", "\u115f\u1160\u115f", "한글\u1160", "Les Voiles")],
            ["guild.deposit_gold", "2400"], *[row for name in ("Écume", "Jorne") for row in (["guild.invite", f"c:{name}"], [f"@{name} guild.accept", own])],
            ["@Écume guild.withdraw", "10"], ["guild.promote", "c:Écume", "officer"], ["guild.promote", "c:Jorne", "officer"],
            ["@Écume guild.ask", "300"], ["@Écume guild.withdraw", "200"], ["@Écume guild.withdraw", "101"], ["guild.withdraw", "501"], ["temps", 2 * day], ["@Écume guild.ask", "300"], ["guild.ask", "501"], ["temps", day - 1], ["@Écume guild.ask", "300"], ["temps", 1],
            ["@Écume guild.ask", "300"], ["@Jorne guild.sign", ask(2), "300"], ["guild.withdraw", "501"], ["guild.sign", ask(2), "300"], ["guild.ask", "600"], ["@Écume guild.sign", ask(3), "600"], ["guild.promote", "c:Jorne", "member"], ["guild.promote", "c:Écume", "founder"], ["guild.withdraw", "501"],
            ["@Écume guild.promote", "c:Nérissane", "founder"], ["guild.kick", "c:Jorne"], ["guild.kick", "c:Écume"], ["guild.withdraw", "300"], ["guild.withdraw", "201"], ["guild.disband"], ["temps", 3 * day - 1], ["guild.withdraw", "501"], ["guild.disband"], ["temps", 1], ["guild.withdraw", "501"], ["guild.disband"],
        ], rich, seen)
        self.assertLessEqual({"Nom invalide : un seul alphabet par nom", "Nom invalide", "Ce nom est déjà pris", "Ton rang est trop récent pour une telle somme", "Limite de retrait du jour atteinte", "Demande l’accord d’une deuxième personne",
                              "Une personne qui signait vient de partir : attends trois jours", "Une personne qui signait vient de partir : au-delà de cette somme, attends trois jours", "Il faut l’accord d’une autre personne, dont une sans limite de retrait"}, seen)

    def test_lock_and_chest(self):
        """Compte verrouillé : rien ne sort. Officier : un nombre de piles par jour, pas plus."""
        def locked(p):
            others(p)
            p.do("Nérissane", "bank.guard", True)
        seen, one = set(), [["guild.take", "ore_fragment", "1"]]
        self.play([["guild.withdraw", "5"], ["guild.ask", "5"], *one, ["guild.sign", next(iter(self.own().asked)), "900"], ["guild.deposit_gold", "5"]], locked, seen)
        self.assertEqual(seen, {"Ton compte est verrouillé"})
        self.play([["guild.deposit_item", "ore_fragment", "9"], ["@Nérissane guild.promote", "c:Ondine", "founder"], ["@Ondine guild.promote", "c:Nérissane", "officer"], *one * 22, ["temps", 86400], *one], seen=seen)
        self.assertIn("Tu as assez pris dans ce coffre aujourd’hui", seen)

        def opening(p):
            locked(p)
            p.do("Nérissane", "bank.guard", False)
        self.assertEqual(self.play([["temps", 86399], ["guild.withdraw", "5"], *one, ["temps", 1], ["guild.withdraw", "5"], *one], opening), 2)

    def test_judged_guilds_meet_every_rule(self):
        """Les guildes jugées pour l'essai natif passent assez souvent par chaque raison du trésor et du coffre."""
        rules = partie.shared().game.world.rules
        said = [x["reponses"] for x in guilde.trials(rules)]
        count = Counter(reason for r in said for reason in (r["retirer"][1], r["demander"], *r["signer"], r["prendre"][1], r["dissoudre"]))
        for reason in ("", "Ton compte est verrouillé", "Limite de retrait du jour atteinte", "Demande l’accord d’une deuxième personne", "Ton rang est trop récent pour une telle somme", "Personne d’autre ne peut signer pour l’instant",
                       "Tu as déjà une demande en attente", "Cette personne n’a plus ce droit", "Il faut l’accord d’une autre personne, dont une sans limite de retrait", "Tu as assez pris dans ce coffre aujourd’hui", "L’or d’une vente est encore en route",
                       "Une personne qui signait vient de partir : attends trois jours", "Une personne qui signait vient de partir : au-delà de cette somme, attends trois jours"):
            self.assertGreater(count[reason], 1, reason)
        self.assertGreater(len({r["retirer"][0] for r in said}), 10)

    @staticmethod
    def own():
        return next(iter(partie.shared().game.guilds.guilds.values()))

    def test_truce_and_voice(self):
        dice = random.Random(11)
        who = ["c:Ondine", "c:Taro", "c:Écume", "c:Vadim", "c:Jorne", "c:Aliénor des Digues", "c:Nérissane", "Taro", "c:Inconnue"]
        flag, names = ("true", "false"), ("Ondine", "Taro", "Écume", "Jorne", "Vadim")

        def one():
            mine = [["truce.damage", dice.choice(("party", "guild", "raid")), dice.choice(flag)], ["voice.set", dice.choice(("true", "true", "true", "false")), dice.choice(flag)],
                    *[[f"voice.{verb}", dice.choice(who), dice.choice(("false", "false", "true"))] for verb in ("mute", "block")], *[["voice.report", dice.choice(who)]] * 2,
                    ["voice.talk", dice.choice(("whisper", "speech", "shout", "chant"))], ["voice.hush"], ["temps", dice.choice((7, 7, 14, 49, 91, 40000))]]
            name = dice.choice(names)
            theirs = [[f"@{name} voice.talk", dice.choice(("whisper", "speech", "shout"))], [f"@{name} voice.talk", "speech"], [f"@{name} voice.hush"], [f"@{name} truce.damage", dice.choice(("party", "guild")), dice.choice(flag)],
                      [f"@{name} marcher", dice.choice(("0", "3.5", "11")), dice.choice(("-2", "6.25", "20"))], [f"@{name} voice.block", "c:Nérissane", dice.choice(("false", "false", "true"))], [f"@{name} voice.set", dice.choice(("true", "true", "false")), dice.choice(flag)]]
            return dice.choice(mine if dice.random() < .6 else theirs)
        self.assertGreater(self.play([one() for _ in range(260)]), 40)

    def test_a_voice_at_the_end_of_its_reach(self):
        """Presque rien vaut rien : la page cesse de montrer une voix au même pas que la règle."""
        near = [["@Nérissane marcher", "0", "0"], ["@Ondine voice.set", "true", "false"], ["voice.set", "true", "false"], ["@Ondine voice.talk", "speech"]]
        self.play(near + [["@Ondine marcher", str(x / 10), "0"] for x in range(95, 125)])

    def test_real_blows(self):
        """À la frontière, chaque coup dépend des deux choix, du temps d'arrivée, du dernier coup et des liens."""
        dice = random.Random(23)
        names = ("Nérissane", "Ondine", "Taro", "Écume")

        def one():
            name = dice.choice(names)
            return dice.choice([[f"@{name} truce.damage", dice.choice(("party", "guild")), dice.choice(("true", "true", "false"))]] * 4 + [[f"@{name} arriver", dice.choice(("suture_border",) * 3 + ("orea_quay",))], [f"@{name} frapper"],
                               [f"@{name} voice.talk", dice.choice(("speech", "shout"))], ["voice.set", "true", dice.choice(("true", "false"))]] + [["temps", dice.choice((7, 14, 21))]] * 3)
        start = [[f"@{name} arriver", "suture_border"] for name in names] + [["voice.set", "true", "false"], ["temps", 21]]
        hurt = []
        state = lambda p: hurt.append(sum(m["blesse"] for m in guilde.team(p.game, partie.ME)["membres"])) or guilde.view(p)
        parite.compare(self, "guilde", start + [one() for _ in range(220)] + [["guild.leave"], ["temps", 7], ["temps", 70]], state, typed=typed, setup=others)
        self.assertGreater(sum(n > 0 for n in hurt), 10)

    def test_a_shout_stops_at_the_door_of_a_safe_place(self):
        """Entendu dehors, le même cri se tait dès que la personne entre dans un lieu sûr, sans attendre sa fin."""
        both = lambda zone: [[f"@{name} arriver", zone] for name in ("Nérissane", "Ondine")]
        heard = []
        state = lambda p: heard.append("c:Ondine" in dict(p.game.voice.mix(partie.ME))) or guilde.view(p)
        parite.compare(self, "guilde", [["voice.set", "true", "true"], ["@Ondine voice.set", "true", "true"], *both("suture_border"), ["temps", 1], ["@Ondine voice.talk", "shout"], ["temps", 1], *both("orea_quay")],
                       state, typed=typed, setup=others)
        self.assertEqual(heard[-4:], [True, True, True, False])

    def test_reasons_are_the_server_s(self):
        """Chaque raison de refus de la page existe, mot pour mot, dans tools/estate."""
        page = (ROOT / "native/interface/preview/essais/guilde.js").read_text(encoding="utf8")
        rules = "".join(f.read_text(encoding="utf8") for f in (ROOT / "tools/estate").glob("*.py"))
        reasons = set(re.findall(r'faut\((?:[^"`\n]|"[^"\n]*"(?!\)))*?["`]([^"`$\n]{8,}?)(?:["`]|\$)\)?', page)) | set(re.findall(r', ["`]([A-ZÀ-Ý][^"`$\n]{7,})(?:["`]\)|\$)', page))
        self.assertGreater(len(reasons), 30)
        self.assertEqual([r for r in sorted(reasons) if r[0].isupper() and r not in rules], [])


if __name__ == "__main__":
    unittest.main()
