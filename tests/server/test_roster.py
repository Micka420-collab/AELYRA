"""Les personnages d'un compte : créer, lister, choisir, supprimer, et ce qui arrive quand le grand livre ou le Royaume oublie."""
from hashlib import sha256
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

from server.ledger import __main__ as program
from server.ledger.roster import Words
from server.wire import Bad
from tests.server.desk import CONTRACT, OPENED, RULES, Desk
from tools.estate.world import DATA
from tools.look.name import flaw, skeleton, tidy

NAMES = json.loads((Path(__file__).parents[1] / "look" / "names.json").read_text("utf-8"))
SCHOOLS, VOIES = ("blade", "axe", "staff", "necromancer", "bow"), ("kwang", "yin", "voyageur")


class Heroes(unittest.TestCase):
    def setUp(self):
        self.d = Desk()

    def make(self, account, name, school="blade", voie="kwang", look="", **more):
        return self.d.deed(account, "hero.create", name, school, voie, look, **more)

    def born(self, account, name, *rest):
        return self.d.good(self.make(account, name, *rest))["hero"]

    def code(self, answer):
        ok, result, why = answer
        self.assertFalse(ok)
        self.assertTrue(why and "Erreur interne" not in why, why)
        return result["code"]

    def listed(self, account):
        return [h["name"] for h in self.d.good(self.d.ask("@" + account, "heroes"))["heroes"]]

    def pick(self, account, who):
        self.d.n += 1
        out = self.d.tell("pick", n=self.d.n, account=account, who=who)
        return self.d.did(out)[0], [m for name, m in out if name == "hero"]

    def test_quinze_departs(self):
        """Chaque école avec chaque voie : le choix du corps et celui de la voie ne dépendent pas l'un de l'autre."""
        d = self.d
        for i, (school, voie) in enumerate((s, v) for s in SCHOOLS for v in VOIES):
            hero = self.born("compte %d" % (i // 5), "Héros" + "abcdefghkmpqrst"[i], school, voie)
            self.assertEqual({**hero, "id": ""}, {"id": "", "name": "Héros" + "abcdefghkmpqrst"[i], "hero": school, "school": school, "voie": voie, "level": 1, "look": "", "zone": ""})
            self.assertRegex(hero["id"], r"^c:[a-z2-7]{16}$")
            ok, told = self.pick("compte %d" % (i // 5), hero["id"])
            card, seen = told[0]["hero"], told[0]["hero"]["seen"]
            self.assertEqual((ok, {**card, "seen": None}), (True, {"name": hero["name"], "body": school, "school": school, "voie": voie, "look": b"", "level": 1, "seen": None}))
            self.assertEqual((seen["rank"], seen["guild"], "level" in seen, "name" in seen), ("linen", None, False, False), "au départ, tout le monde porte du lin")
            # De là jusqu'au combat : la fiche de la zone, puis la bourse, comme pour tout le monde.
            d.tell("online", who=hero["id"])
            d.place(hero["id"], "orea")
            d.good(d.fact(hero["id"], "sheet", school, 1))
            d.good(d.fact(hero["id"], "zone", "orea_quay", True))
            self.assertEqual(d.good(d.ask(hero["id"], "me"))["level"], 1)
        self.assertEqual([h["zone"] for h in d.good(d.ask("@compte 0", "heroes"))["heroes"]], ["orea_quay"] * 5)
        self.assertEqual((d.b.count["errors"], d.good(d.ask("@compte 0", "heroes"))["kept"]), (0, False), "rien n'est encore sauvegardé")

    def test_la_regle_du_pseudo_est_celle_de_l_ecran(self):
        """Les mêmes cas que l'écran rejoue en C++ : même nom retenu, même refus."""
        codes = {"short": "short", "long": "long", "": None}
        seen = set()
        for row in NAMES:
            ok, result, why = self.d.ask("@a", "hero.name", row["name"][:128])
            self.assertEqual((tidy(row["name"]), flaw(row["tidy"])), (row["tidy"], row["flaw"]))
            if row["flaw"]:
                self.assertEqual(result["code"], codes.get(row["flaw"], "letters"), row)
            else:
                self.assertTrue(result == {"name": row["tidy"]} if ok else result["code"] == "reserved", (row, why))
                seen.add(row["skeleton"])
        self.assertGreater(len(seen), 60)

    def test_un_nom_une_seule_personne(self):
        """Deux comptes demandent le même nom : le premier l'a, même contre un sosie. Regarder un nom ne le réserve pas."""
        d = self.d
        for account in ("a", "b"):
            self.assertEqual(d.good(d.ask("@" + account, "hero.name", "nérissane")), {"name": "Nérissane"})
        self.assertEqual(self.born("b", "nérissane")["name"], "Nérissane")
        for twin in ("Nérissane", "NERISSANE", "Ne\u0301rissane", "Neris-sane", "Nerissane", "N'erissane"):
            self.assertEqual(self.code(self.make("a", twin)), "taken", twin)
            self.assertEqual(self.code(d.ask("@a", "hero.name", twin)), "taken", twin)
        self.born("a", "Il1a")
        self.assertEqual(self.code(self.make("b", "Lila")), "taken", "I, l et 1 se confondent")
        self.born("a", "Mornel")
        self.assertEqual(self.code(self.make("b", "Momel")), "taken", "« rn » se lit « m »")

    def test_noms_gardes_et_noms_refuses(self):
        words = Words(DATA, json.loads((DATA / "heroes.json").read_text("utf-8"))["reserved"], ["# commentaire", "", "vilain  # au milieu", "=sot"])
        for name in ("Toumandre", "toumandré", "Kwàng", "Relisène", "Adm1n", "Admin Léa", "xAdmin", "MJ Paul", "Maître du jeu", "Aelyra", "Équipe Une", "Oréa"):
            self.assertTrue(words.reserved(tidy(name)) or name == "Kwàng", name)
        for name in ("Nérissane", "Badminton", "Mjolnir", "Modeste", "Lise", "Gardien", "Paulin"):
            self.assertFalse(words.reserved(tidy(name)), name)
        self.assertEqual([words.refused(tidy(n)) for n in ("Vilaine", "Le V1lain", "Sot", "Sot Paul", "Soterne", "Paul")], [True, True, True, True, False, False])
        self.assertEqual(self.code(self.make("a", "Toumandre")), "reserved")
        d = Desk(refused=["vilain"])
        self.assertEqual(d.deed("a", "hero.create", "Vilaine", "blade", "yin", "")[1], {"code": "refused"})

    def test_ce_qui_ne_va_pas_est_dit_par_un_code(self):
        for want, args in {"school": ("Nérissane", "gun", "kwang", ""), "voie": ("Nérissane", "blade", "feu", ""), "look": ("Nérissane", "blade", "kwang", "zz"), "short": ("Né",), "long": ("N" * 21,),
                           "letters": ("N_rissane",)}.items():
            self.assertEqual(self.code(self.make("a", *args)), want)
        for bad in ("00", "01", "0", "0100", "ff" * 64, "é", " "):
            self.assertEqual(self.code(self.make("a", "Nérissane", "blade", "kwang", bad)), "look", bad)
        self.assertEqual(self.listed("a"), [])

    def test_une_demande_mal_formee_ne_fait_rien(self):
        d = self.d
        for account, command, *args in [("a", "hero.create"), ("a", "hero.create", "Nérissane"), ("a", "hero.create", 1, "blade", "yin", ""), ("a", "hero.create", "x" * 129, "blade", "yin", ""), ("a", "hero.delete", "c:x"),
                                        ("a", "hero.steal", "c:x"), ("a", "bank.deposit", 1), ("a", "guild.create", "Ordre")]:
            ok, result, why = d.deed(account, command, *args)
            self.assertTrue(not ok and result is None and why in ("Demande mal formée", "Action inconnue"), (command, why))
        d.join("c:ada")
        for command, *args in (("hero.create", "Nérissane", "blade", "yin", ""), ("hero.delete", "c:ada", "Ada")):
            self.assertEqual(d.act("c:ada", command, *args)[2], "Action inconnue", "un personnage ne parle pas au nom de son compte")
        for view in ("heroes", "hero.name"):
            self.assertEqual(d.ask("c:ada", view)[2], "Page inconnue")
        for view in ("me", "bank", "market.mine"):
            self.assertEqual(d.ask("@a", view)[2], "Page inconnue")
        self.assertFalse(d.deed("a", "hero.create", "Nérissane", "blade", "yin", "", key="sans-date")[0])

    def test_une_creation_renvoyee_ne_cree_qu_une_fois(self):
        first = self.make("a", "Nérissane", key="0:x")
        self.assertEqual(self.make("a", "Nérissane", key="0:x"), first)
        self.assertEqual(self.listed("a"), ["Nérissane"])
        self.assertIn("Clé déjà utilisée", self.make("a", "Autrenom", key="0:x")[2])
        self.assertTrue(self.make("b", "Autrenom", key="0:x")[0], "la clé d'un autre compte ne gêne pas")
        refused = self.make("b", "Nérissane", key="0:y")
        self.d.good(self.d.deed("a", "hero.delete", first[1]["hero"]["id"], "Nérissane"))
        self.assertEqual(self.make("b", "Nérissane", key="0:y"), refused, "un refus ne change plus")

    def test_cinq_personnages_et_un_rythme(self):
        ids = [self.born("a", "Héros" + c)["id"] for c in "abcde"]
        self.assertEqual(self.code(self.make("a", "Hérosf")), "full")
        for i, c in zip(ids, "abc"):
            self.d.good(self.d.deed("a", "hero.delete", i, "Héros" + c))
        for c in "fgh":
            self.born("a", "Héros" + c)
        self.d.good(self.d.deed("a", "hero.delete", ids[3], "Hérosd"))
        self.assertEqual(self.code(self.make("a", "Hérosi")), "slow", "huit créations par jour")
        self.d.wait(hours=24)
        self.born("a", "Hérosi")
        self.assertEqual(self.listed("a"), ["Hérose", "Hérosf", "Hérosg", "Hérosh", "Hérosi"])

    def test_choisir_ne_donne_que_les_siens(self):
        who = self.born("a", "Nérissane")["id"]
        self.assertEqual([self.pick(x, y)[0] for x, y in (("a", who), ("b", who), ("a", "c:inconnu"), ("", who))], [True, False, False, False])

    def test_supprimer(self):
        d, hero = self.d, self.born("a", "Nérissane")
        who = hero["id"]
        for account, name, want in (("b", "Nérissane", "gone"), ("a", "Nerissane", "name"), ("a", "", "name")):
            self.assertEqual(self.code(d.deed(account, "hero.delete", who, name)), want)
        self.assertTrue(d.deed("a", "hero.delete", who, " nérissane ", key="0:z")[0], "retapé comme à la création")
        self.assertIn(("erased", {"who": who}), d.seen)
        self.assertTrue(d.deed("a", "hero.delete", who, " nérissane ", key="0:z")[0], "renvoyée, elle dit encore oui")
        self.assertEqual((self.listed("a"), self.pick("a", who)[0], self.code(d.deed("a", "hero.delete", who, "Nérissane"))), ([], False, "gone"))
        # Le nom lui reste gardé une semaine, à lui seul.
        self.assertEqual(self.code(self.make("b", "Nérissane")), "taken")
        self.assertNotEqual(self.born("a", "Nérissane")["id"], who, "même nom, autre personnage")
        self.d.good(d.deed("a", "hero.delete", self.d.b.roster.of["a"][0], "Nérissane"))
        d.wait(hours=24 * 7 + 1)
        self.born("b", "Nérissane")
        self.assertEqual(d.b.count["errors"], 0)

    def test_ce_qui_retient_un_personnage(self):
        """Ce qui le lie à d'autres se règle en jeu d'abord : une guilde, une maison, une vente, de l'or en route, une monture unique."""
        d, g = self.d, self.d.game
        who, friend = self.born("a", "Nérissane")["id"], self.born("b", "Paulin")["id"]
        for p in (who, friend):
            d.tell("online", who=p)
            d.place(p, "orea")
            d.w.levels[p] = 30
            d.good(d.fact(p, "sheet", "blade", 30))
            d.good(d.fact(p, "zone", "orea_quay", True))
            d.w.grant(p, 90_000, [("ore_fragment", 5)])

        def gone():
            ok, result, why = d.deed("a", "hero.delete", who, "Nérissane")
            return why if not ok and result == {"code": "busy"} else ok
        self.assertIn("encore dans le monde", gone())
        d.place(who)
        d.good(d.act(who, "guild.create", "Ordre des vents"))
        self.assertIn("la tête de ta guilde", gone())
        d.good(d.act(who, "guild.invite", friend))
        d.good(d.act(friend, "guild.accept", g.guilds.of[who]))
        d.good(d.act(who, "guild.promote", friend, "founder"))
        self.assertIn("Quitte d’abord ta guilde", gone())
        d.good(d.act(who, "guild.leave"))
        plot = next(p for p, r in RULES.plots.items() if r["offer"] != "nook" and RULES.offers[r["offer"]]["kind"] != "hall" and RULES.zones[r["zone_id"]]["id"] == "orea_quay")
        try:
            house = d.good(d.act(who, "estate.buy", plot))
        except AssertionError:
            house = None                           # aucun terrain à ce prix sur le quai : la suite se suffit
        if house:
            self.assertIn("maisons", gone())
            d.good(d.act(who, "estate.sell", house))
        lid = d.good(d.act(who, "market.sell_item", "ore_fragment", 1, 5))
        self.assertIn("ventes", gone())
        d.good(d.act(who, "market.cancel", lid))
        d.good(d.act(friend, "bank.deposit", 5000))
        sid = d.good(d.act(friend, "bank.send", who, 100, g.bank.fee(100), "gift"))
        self.assertIn("en route", gone())
        d.good(d.act(friend, "bank.cancel", sid))
        mount = d.w.apply(g.herd.follow, who, "silt_otter", ("silt_otter_s1",) * 2, "Loutre")
        mount.unique = "unique_old_tide"
        self.assertIn("monture", gone())
        mount.unique = None
        d.place(who, "orea")
        d.good(d.fact(who, "zone", "orea_quay", True))
        other = next(i for i, row in RULES.items.items() if row["tradable"] and i != "ore_fragment")
        lid = d.good(d.act(who, "barter.post", "ore_fragment", 1, other, 1))
        d.place(who)
        self.assertIn("tableau de troc", gone())
        d.place(who, "orea")
        d.good(d.fact(who, "zone", "orea_quay", True))
        d.good(d.act(who, "barter.cancel", lid))
        # Un objet unique au monde, sur lui puis dans un coffre, puis dans un baluchon.
        d.w.grant(who, 0, [("heart_orea", 1)])
        vid = d.good(d.act(who, "coffer.open", "me", "Le mien"))
        d.good(d.act(who, "coffer.put", vid, "heart_orea", 1))
        d.place(who)
        self.assertIn("le monde ne reverra pas", gone())
        d.place(who, "orea")
        d.good(d.fact(who, "zone", "seed_fold", True))
        d.w.apply(d.w.move, "v:" + vid, who, "heart_orea", 1, "essai")
        bundle = d.good(d.fact(who, "fell", [1, 0, 1]))["bundle"]
        self.assertEqual(d.w.count("k:" + bundle, "heart_orea"), 1)
        d.place(who)
        self.assertIn("le monde ne reverra pas", gone())
        d.w.apply(d.w.move, "k:" + bundle, friend, "heart_orea", 1, "essai")
        d.game.falls.bundles[bundle] = {**d.game.falls.bundles[bundle], "goods": tuple(x for x in d.game.falls.bundles[bundle]["goods"] if x[0] != "heart_orea")}
        # Une première victoire qui sèche encore lui doit une relique.
        row = {"at": d.w.now, "run": "r1", "names": (who, friend), "minutes": 9.0, "guild": None, "heirs": ((friend, "blade"),)}
        d.b.x.firsts.teams["dg_memory_gallery"] = ({**row, "heirs": ((who, "blade"),)},)
        self.assertIn("sèche encore", gone())
        d.b.x.firsts.teams["dg_memory_gallery"] = (row,)
        self.assertIs(gone(), True)
        self.assertEqual((d.w.audit(), d.b.sums(), g.falls.bundles), ([], [], {}), "son baluchon part avec lui")
        self.assertEqual([t["names"] for t in d.good(d.ask(friend, "door", "dg_memory_gallery"))["stone"]["teams"]], [["Nérissane", "Paulin"]], "la stèle garde son nom")
        self.assertEqual(d.b.roster.name(who), "")
        # Première personne à l'avoir fini seule : même chose, même si aucune équipe ne la cite.
        alone = self.born("c", "Ysoline")["id"]
        d.b.x.firsts.alone["dg_memory_gallery"] = (d.w.now, alone)
        d.good(d.deed("c", "hero.delete", alone, "Ysoline"))
        self.assertEqual(d.good(d.ask(friend, "door", "dg_memory_gallery"))["stone"]["alone"]["name"], "Ysoline")

    def test_tout_ce_qui_etait_a_lui_disparait_avec_lui(self):
        """L'or, le sac, la banque, les coffres, les animaux et l'alcôve. Les comptes tombent juste, et plus personne ne peut lui écrire."""
        d, g, w = self.d, self.d.game, self.d.w
        who, friend = self.born("a", "Nérissane")["id"], self.born("b", "Paulin")["id"]
        for p in (who, friend):
            d.tell("online", who=p)
            d.place(p, "orea")
            d.w.levels[p] = 30
            d.good(d.fact(p, "sheet", "staff", 30))
            d.good(d.fact(p, "zone", "orea_quay", True))
            w.grant(p, 20_000, [("ore_fragment", 50)])
        before = (w.gold[friend], dict(g.herd.animals), dict(g.bank.coffers), dict(g.estates.owned), {k: v for k, v in w.items.items() if k[0] == friend})
        d.good(d.act(who, "bank.deposit", 3000))
        vid = d.good(d.act(who, "coffer.open", "me", "Le mien"))
        d.good(d.act(who, "coffer.put", vid, "ore_fragment", 20))
        d.good(d.act(who, "coffer.share", vid, friend, "take"))
        d.good(d.act(who, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "nook")))
        w.apply(g.herd.follow, who, "silt_otter", ("silt_otter_s1",) * 2, "Loutre")
        d.place(who)
        # Une panne au milieu : rien ne disparaît à moitié.
        full = (dict(w.gold), dict(w.items), set(g.herd.animals), set(g.bank.coffers), set(g.estates.owned), dict(d.b.roster.cards))
        with mock.patch.object(d.b, "days", None):
            self.assertIn("Erreur interne", d.deed("a", "hero.delete", who, "Nérissane")[2])
        self.assertEqual(full, (dict(w.gold), dict(w.items), set(g.herd.animals), set(g.bank.coffers), set(g.estates.owned), dict(d.b.roster.cards)))
        d.good(d.deed("a", "hero.delete", who, "Nérissane"))
        self.assertEqual(before, (w.gold[friend], dict(g.herd.animals), dict(g.bank.coffers), dict(g.estates.owned), {k: v for k, v in w.items.items() if k[0] == friend}))
        self.assertEqual(sum(n for (holder, _), n in w.items.items() if holder in (who, "v:" + vid)) + w.gold[who] + w.gold["b:" + who], 0)
        self.assertEqual((w.audit(), d.b.sums(), g.herd.of(who)), ([], [], []))
        d.good(d.act(friend, "bank.deposit", 500))
        self.assertIn("introuvable", d.act(friend, "bank.send", who, 100, g.bank.fee(100), "gift")[2])

    def test_changer_d_arme_garde_la_personne(self):
        """L'école de la fiche suit l'arme, et la voie suit celle qu'on a prise ; le corps et le nom, jamais. Le Royaume l'apprend une fois."""
        d, who = self.d, self.born("a", "Nérissane", "staff", "yin")["id"]
        d.tell("online", who=who)
        d.good(d.fact(who, "sheet", "staff", 1))
        self.assertFalse(any(name == "hero" for name, _ in d.last))
        d.good(d.fact(who, "sheet", "bow", 4))
        told = [m for name, m in d.last if name == "hero"]
        self.assertEqual([(m["who"], m["account"], {k: v for k, v in m["hero"].items() if k != "seen"}) for m in told], [(who, "a", {"name": "Nérissane", "body": "staff", "school": "bow", "voie": "yin", "look": b"", "level": 1})])
        self.assertEqual({k: self.d.good(d.ask("@a", "heroes"))["heroes"][0][k] for k in ("hero", "school", "voie", "level")}, {"hero": "staff", "school": "bow", "voie": "yin", "level": 1}, "la zone dit 4, le livre garde 1")
        d.good(d.fact(who, "sheet", "bow", 1, "yin"))
        self.assertFalse(any(name == "hero" for name, _ in d.last))
        d.good(d.fact(who, "sheet", "bow", 1, "kwang"))
        self.assertEqual([(m["hero"]["body"], m["hero"]["school"], m["hero"]["voie"]) for name, m in d.last if name == "hero"], [("staff", "bow", "kwang")])
        self.assertFalse(d.fact(who, "sheet", "bow", 5, "Kwang")[0], "l'identifiant, pas le nom de l'histoire")
        self.assertEqual(d.good(d.ask("@a", "heroes"))["heroes"][0]["voie"], "kwang")

    def test_le_livre_redemarre(self):
        """Il ne connaît plus personne : le Royaume lui redit ses personnages, et leurs noms restent pris."""
        d = Desk()
        d.known("c:nerissane", "a")
        self.assertEqual((self_listed(d, "a"), d.deed("b", "hero.create", "Nerissane", "blade", "yin", "")[1]), (["Nerissane"], {"code": "taken"}))
        # Son jeu n'est pas encore revenu : le compte manque. Personne ne peut prendre ce personnage, et le nom tient quand même.
        d.known("c:paulin", "")
        self.assertEqual((d.b.roster.owner["c:paulin"], d.deed("b", "hero.create", "Paulin", "blade", "yin", "")[1]), ("", {"code": "taken"}))
        for account in ("b", ""):
            d.n += 1
            self.assertFalse(d.did(d.tell("pick", n=d.n, account=account, who="c:paulin"))[0])
        d.known("c:paulin", "c")
        self.assertEqual(self_listed(d, "c"), ["Paulin"])
        d.known("c:paulin", "d")
        self.assertEqual((d.b.roster.owner["c:paulin"], self_listed(d, "d")), ("c", []), "un compte déjà su ne change pas")
        self.assertEqual(d.b.w.levels.get("c:paulin"), 1, "on peut lui écrire")

    def test_notre_fiche_fait_foi(self):
        d, who = self.d, self.born("a", "Nérissane")["id"]
        self.pick("a", who)
        card = [m for name, m in d.seen if name == "hero"][-1]["hero"]
        self.assertEqual(d.tell("known", who=who, account="a", hero=card), [], "rien à corriger")
        for wrong in ({"level": 9}, {"seen": None}, {"seen": {**card["seen"], "rank": "gold"}}):
            self.assertEqual(d.tell("known", who=who, account="a", hero={**card, **wrong}), [("hero", {"who": who, "account": "a", "hero": card})], wrong)
        out = d.tell("known", who=who, account="", hero={**card, "school": "axe"})
        self.assertEqual(out, [("hero", {"who": who, "account": "a", "hero": card})])
        d.good(d.deed("a", "hero.delete", who, "Nérissane"))
        self.assertEqual(d.tell("known", who=who, account="a", hero=card), [("erased", {"who": who})], "supprimé : il ne revient pas par le Royaume")

    def test_deux_porteurs_du_meme_nom(self):
        """Le livre a tout oublié, et quelqu'un a pris le nom avant que l'ancien porteur soit redit : on garde les deux, et l'équipe le sait."""
        d = self.d
        self.born("b", "Nerissane")
        out = d.known("c:nerissane", "a")
        self.assertEqual([name for name, _ in out], ["alarm", "hero"])
        self.assertEqual(self_listed(d, "a"), ["Nerissane"])
        self.assertEqual(d.b.roster.names[skeleton("Nerissane")], d.b.roster.of["b"][0])

    def test_le_menage(self):
        d, r = self.d, self.d.b.roster
        d.good(d.deed("a", "hero.delete", self.born("a", "Nérissane")["id"], "Nérissane"))
        d.wait(hours=24 * 4)
        self.assertEqual((r.gone, r.made, len(r.names)), ({}, {}, 1))
        d.wait(hours=24 * 4)
        self.assertEqual(r.names, {})

    def test_un_an_de_creations_au_hasard(self):
        """Comptes, noms et suppressions au hasard, comparés à un modèle écrit autrement."""
        d, rng = self.d, random.Random(4)
        names, accounts, mine, kept = ["Héros" + c for c in "abcdefghijkm"], "abcdef", {}, {}
        for _ in range(3000):
            account, name = rng.choice(accounts), rng.choice(names)
            owned = [n for n, (a, _) in mine.items() if a == account]
            if rng.random() < .6:
                ok, result, _ = self.make(account, rng.choice([name, name.upper(), name.replace("é", "e")]))
                holder = kept.get(name, ("", 0))
                free = name not in mine and (holder[0] == account or holder[1] <= d.w.now)
                if ok:
                    self.assertTrue(free and len(owned) < 5, name)
                    mine[name] = (account, result["hero"]["id"])
                else:
                    self.assertIn(result["code"], {"full"} if len(owned) == 5 else {"slow"} if free else {"slow", "taken"})
            elif name in mine:
                owner, who = mine[name]
                ok, result, _ = d.deed(account, "hero.delete", who, d.b.roster.name(who))
                self.assertEqual(ok, owner == account)
                if ok:
                    del mine[name]
                    kept[name] = (account, d.w.now + 24 * 7)
            if rng.random() < .1:
                d.wait(hours=rng.random() * 20)
        for account in accounts:
            self.assertEqual({h["id"] for h in d.good(d.ask("@" + account, "heroes"))["heroes"]}, {who for a, who in mine.values() if a == account})
        self.assertEqual((d.b.count["errors"], d.w.audit()), (0, []))


def self_listed(d, account):
    return [h["name"] for h in d.good(d.ask("@" + account, "heroes"))["heroes"]]


class Lives(unittest.TestCase):
    """Un seul livre tient la banque. Qui vient de naître, qui attend, qui revient."""

    def hello(self, b, ms, birth, opened=OPENED):
        b.drain()
        b.hear("hello", {"contract": CONTRACT.hash, "server_ms": ms, "opened_ms": opened, "birth": birth})
        return [CONTRACT.decode("ledger_up", raw) for raw in b.drain()][0][1]

    def book(self, **more):
        d = Desk()                                 # seulement pour ses règles déjà lues
        return type(d.b)(CONTRACT, RULES, 5, b"s" * 32, **more)

    def test_numero_de_naissance(self):
        noted = []
        b = self.book(past=[3, 4], born=noted.append)
        self.assertEqual(self.hello(b, OPENED + 5, 77), {"contract": CONTRACT.hash, "boot": 77, "past": [3, 4]})
        self.assertEqual(self.hello(b, OPENED + 9, 80)["boot"], 77, "il garde le sien d'un lien à l'autre")
        b.hear("away", {"why": "un autre tient la banque"})
        self.assertEqual(self.hello(b, OPENED + 20, 90), {"contract": CONTRACT.hash, "boot": 90, "past": [3, 4, 77]}, "jamais servi : un numéro plus récent")
        b.hear("online", {"who": "c:ada"})
        b.hear("away", {"why": "un autre tient la banque"})
        self.assertEqual((self.hello(b, OPENED + 30, 99)["boot"], noted), (90, [77, 90]), "il sait des choses : il garde son numéro")

    def test_ce_qui_attend_ne_fait_rien(self):
        b = self.book()
        self.hello(b, OPENED + 10 ** 10, 1)
        self.hello(b, 2 * OPENED + 50, 1, opened=2 * OPENED)
        b.hear("clock", {"server_ms": 2 * OPENED + 3_600_000})
        self.assertEqual(([CONTRACT.decode("ledger_up", raw)[0] for raw in b.drain()], b.w.log, b.topics), (["beat"], [], {}), "un battement, et rien d'écrit")
        self.assertEqual(b.w.now, 1.0, "l'heure du Royaume qui parle, pas celle d'un autre")
        b.hear("online", {"who": "c:ada"})
        b.hear("clock", {"server_ms": 2 * OPENED + 3_600_000})
        self.assertIn("story", b.topics)
        with self.assertRaises(Bad):
            self.hello(b, OPENED + 50, 1)

    def test_rien_ne_reprend_un_nom_d_avant(self):
        """Un livre qui redémarre ne redonne pas le nom d'une vente ou d'un donjon encore ouvert ailleurs."""
        first, second = self.book(), self.book()
        self.hello(first, OPENED + 1000, 1)
        names = {first.w.serial("d") for _ in range(500)}
        self.hello(second, OPENED + 2000, 2)
        self.assertFalse(names & {second.w.serial("d") for _ in range(500)})

    def test_les_groupes_viennent_du_royaume(self):
        """Parti du groupe pendant que le lien était coupé : au retour, seuls les groupes redits comptent."""
        d = Desk()
        d.join("c:ada", "c:bao")
        for who in ("c:ada", "c:bao"):
            d.tell("party", who=who, party=7)
        d.hello()
        d.tell("party", who="c:ada", party=7)
        self.assertEqual(d.game.truces.party_of, {"c:ada": 7})

    def test_un_seul_livre_par_dossier(self):
        with tempfile.TemporaryDirectory() as folder:
            one = program.Births(Path(folder))
            self.assertEqual(one.past, [])
            for n in range(20):
                one.note(n)
            with self.assertRaises(SystemExit):
                program.Births(Path(folder))
            one.file.close()                       # mort : le verrou tombe avec lui
            two = program.Births(Path(folder))
            self.assertEqual(two.past, list(range(4, 20)))
            two.file.close()
            with mock.patch.object(program, "machine", lambda: "une autre machine"):
                clone = program.Births(Path(folder))
                self.assertEqual(clone.past, [], "un dossier copié ailleurs ne prouve la mort de personne")
                clone.note(50)
                clone.file.close()
            back = program.Births(Path(folder))
            self.assertEqual(back.past, [])
            back.file.close()
            self.assertEqual((Path(folder) / "books.births").stat().st_mode & 0o777, 0o600)

    def test_la_machine_se_reconnait(self):
        self.assertEqual(len(program.machine()), 32)
        known = Path("/etc/machine-id").exists() and Path("/etc/machine-id").read_text().strip()
        self.assertEqual(program.machine() == program.machine(), bool(known), "sans identifiant du système, on ne jure de rien")


class Long(unittest.TestCase):
    """Ce qui ne doit ni se perdre, ni grossir."""

    def test_monture_d_histoire_ecurie_pleine(self):
        """La quête est payée tout de suite ; la monture attend une place, sans se perdre et sans venir deux fois."""
        d, who = Desk(), "c:ada"
        d.join(who)
        herd, mount = d.game.herd, next(iter(RULES.story_mounts.values()))
        quest = next(q for q in d.b.town.quests.values() if q["special_reward"] in RULES.story_mounts)
        script = d.b.town.scripts.get(quest["id"], {})
        args = (quest["id"], 0 if script.get("reward_variants") else -1, [s["options"][0]["id"] for s in script.get("steps", ()) if s.get("options")])
        while herd._room(who) >= 1:
            d.w.apply(herd.follow, who, mount["family"], mount["coat"], "Compagnon")
        mine = {a.id for a in herd.of(who)}
        found = d.good(d.fact(who, "quest", *args))
        self.assertEqual((found["mount"], d.w.gold[who]), (None, quest["reward_gold"]))
        self.assertEqual(d.good(d.ask(who, "animals"))["waiting"], [quest["special_reward"]])
        d.tell("online", who=who)
        self.assertEqual({a.id for a in herd.of(who)}, mine, "toujours pas de place")
        d.good(d.fact(who, "quest", *args))
        self.assertEqual(d.w.gold[who], quest["reward_gold"], "payée une fois")
        d.good(d.act(who, "animal.release", min(mine)))
        self.assertEqual((len({a.id for a in herd.of(who)} - mine), d.good(d.ask(who, "animals"))["waiting"]), (1, []))
        d.tell("online", who=who)
        self.assertEqual(len(herd.of(who)), len(mine), "une seule fois")

    def test_piste_a_cinq_mille(self):
        """Le tirage se dit au monde quel que soit le nombre de participants, et sa liste se relit page par page."""
        d, uid = Desk(), next(iter(RULES.uniques))
        t, row = d.game.trails, RULES.uniques[uid]
        d.wait(24 * (row["open_day"] - 1) + 1)
        d.b.roster.owner["c:ada"] = "a"
        t.entrants[uid] = {"a:%020x" % i: "c:p%d" % i for i in range(5000)}
        d.seen.clear()
        d.wait(RULES.rarities["rules"]["trail_h"] + 1)
        told = [m["value"] for name, m in d.seen if name == "world" and m["topic"] == "trails:" + uid]
        self.assertEqual((len(told), told[-1]["count"], told[-1]["winner"]), (1, 5000, t.published[uid]["winner"]))
        names = [n for page in range(26) for n in d.good(d.ask("c:ada", "trail", uid, page))["entrants"]]
        self.assertEqual((names, sha256("\n".join(names).encode()).hexdigest()), (list(t.published[uid]["entrants"]), told[-1]["entrants_sha256"]))
        self.assertFalse(any(kind == "message impossible" for kind, _ in d.logs))

    def test_une_valeur_impossible_ne_se_redit_pas_chaque_seconde(self):
        d = Desk()
        for _ in range(3):
            d.b._topic("trop", list(range(5000)))
        self.assertEqual(sum(kind == "message impossible" for kind, _ in d.logs), 1)
        d.b._topic("trop", [1])
        self.assertEqual(d.b.topics["trop"], [1])

    def test_une_demande_trop_ancienne_dit_qu_on_ne_sait_plus(self):
        d = Desk()
        d.join("c:ada", gold=1000)
        d.good(d.act("c:ada", "bank.deposit", 300, key="0:abc"))
        d.wait(hours=24 * 4)
        ok, _, why = d.act("c:ada", "bank.deposit", 300, key="0:abc")
        self.assertTrue(not ok and "trop ancienne" in why and "Vérifie ton sac" in why, why)
        self.assertEqual(d.w.gold["b:c:ada"], 300)

    def test_les_prises_d_un_donjon_oublie_s_oublient(self):
        d, people = Desk(), ("c:ada", "c:bao")
        d.join(*people, level=60, zone="memory_gallery")
        for who in people:
            d.tell("party", who=who, party=7)
        d.agree("dg_memory_gallery", "c:bao")
        rid = d.good(d.fact("c:ada", "do", "dungeon.enter", ["dg_memory_gallery", False]))
        while d.b.x.runs[rid].over is None:
            f = d.good(d.fact("c:ada", "fight", rid))["fight"]
            d.good(d.fact("c:ada", "settle", rid, f, True, 60.0, list(people)))
        d.place("c:ada", "dungeon", rid)
        self.assertTrue(d.b.x.ledger.claims)
        for _ in range(5):
            d.wait(hours=24)
        self.assertEqual((d.b.x.ledger.claims, d.b.fights, d.b.shown, d.b.visited, d.b.member), ({}, {}, {}, set(), {}))

    def test_les_origines_gardees_sont_bornees(self):
        d = Desk()
        d.join("c:ada")
        for n in range(100):
            here = d.id(zone="ici")
            for id in (here, d.id(zone="z%d" % n), here):
                d.good(d.fact("c:ada", "gather", "ore_fragment", 1, id=id))
        self.assertEqual((len(d.b.noted["c:ada"]), d.b.count["again"], d.w.count("c:ada", "ore_fragment")), (64, 100, 200), "celui qui parle encore n'est pas oublié")


if __name__ == "__main__":
    unittest.main()
