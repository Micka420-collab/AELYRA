"""Le grand livre en service : chaque chose une seule fois, rien de travers, rien qui grossit sans fin."""
import random
import unittest

from server.ledger.books import COMMANDS, FACTS, HOUR
from server.ledger.views import VIEWS
from server.wire import Bad
from tools.estate.bank import Bank
from tools.estate.world import World
from tests.server.chaos import Chaos
from tests.server.desk import CONTRACT, OPENED, RULES, Desk

A, B, C, D = "c:ada", "c:bao", "c:cleo", "c:dino"


class Once(unittest.TestCase):
    """Une demande ou un fait renvoyé rend la même réponse et ne refait rien."""

    def setUp(self):
        self.d = Desk()
        self.d.join(A, B, gold=1000)

    def test_demande_renvoyee(self):
        d = self.d
        first = d.act(A, "bank.deposit", 300, key="0:clé".replace("é", "e"))
        self.assertEqual(first, (True, None, ""))
        self.assertEqual(d.act(A, "bank.deposit", 300, key="0:cle"), first)
        self.assertEqual(d.w.gold["b:" + A], 300)
        ok, _, why = d.act(A, "bank.deposit", 400, key="0:cle")
        self.assertFalse(ok)
        self.assertIn("Clé déjà utilisée", why)
        self.assertTrue(d.act(B, "bank.deposit", 5, key="0:cle")[0], "la clé d'une autre personne ne gêne pas")

    def test_demande_refusee_pour_chaque_defaut(self):
        d, before = self.d, dict(self.d.w.gold)
        for n, (key, command, *args) in enumerate([("sans-date", "bank.deposit", 1), ("0:a", "bank.steal", 1), ("0:a", "world.grant", A, 9), ("0:a", "bank.deposit"), ("0:a", "bank.deposit", 1, 2),
                                    ("0:a", "bank.deposit", True), ("0:a", "bank.deposit", 1.5), ("0:a", "bank.deposit", -5), ("0:a", "bank.deposit", 10 ** 12), ("0:a", "bank.deposit", None),
                                    ("0:a", "bank.deposit", [1]), ("0:a", "bank.deposit", {"gold": 1}), ("5:a", "bank.deposit", 1), ("0:a", "bank.withdraw", 1)]):
            ok, result, why = d.act(A, command, *args, key=key + str(n))
            self.assertFalse(ok, (key, command, args))
            self.assertTrue(result is None and why and "Erreur interne" not in why, why)
        self.assertEqual((dict(d.w.gold), d.b.count["errors"]), (before | {"b:" + A: 0}, 0))

    def test_un_refus_ne_change_plus(self):
        """La copie d'une demande refusée peut arriver quand elle passerait : la personne a déjà lu « refusé », donc rien ne se fait."""
        d = self.d
        poor = d.act(A, "bank.withdraw", 50, key="0:tôt".replace("ô", "o"))
        self.assertFalse(poor[0])
        d.good(d.act(A, "bank.deposit", 300))
        self.assertEqual(d.act(A, "bank.withdraw", 50, key="0:tot"), poor)
        self.assertTrue(d.act(A, "bank.withdraw", 50, key="0:tard")[0], "une nouvelle demande passe")
        away = d.act(B, "bank.deposit", 1, key="0:loin", recall=True)
        self.assertEqual((away, d.act(B, "bank.deposit", 1, key="0:loin")), ((False, None, "Entre d’abord dans le monde."),) * 2)
        self.assertEqual(d.act(A, "bank.withdraw", 50, key="0:tard", recall=True), (True, None, ""), "déjà faite : elle le redit, même de loin")
        for n in range(200):
            d.act(B, "bank.withdraw", 9, key="0:%d" % n)
        self.assertEqual((len(d.b.turned[B]), d.w.gold["b:" + A]), (64, 250))
        d.tell("place", who=B, region="", run="")
        d.wait(hours=25)
        self.assertNotIn(B, d.b.turned)

    def test_fait_renvoye(self):
        d = self.d
        id = d.id()
        first = d.fact(A, "gather", "ore_fragment", 3, id=id)
        self.assertTrue(first[0], first)
        self.assertEqual(d.fact(A, "gather", "ore_fragment", 3, id=id), first)
        had = d.w.count(A, "ore_fragment")
        self.assertEqual(had, first[1])
        d.good(d.fact(A, "gather", "ore_fragment", 1))
        had = d.w.count(A, "ore_fragment")
        # Un numéro plus ancien a forcément déjà reçu sa réponse : il ne refait rien non plus.
        self.assertEqual(d.fact(A, "gather", "ore_fragment", 3, id=id), (True, None, ""))
        self.assertEqual((d.w.count(A, "ore_fragment"), d.b.count["again"]), (had, 2))
        # Un autre serveur, ou le même après un redémarrage, compte de son côté.
        self.assertTrue(d.fact(A, "gather", "ore_fragment", 1, id="0:f:z2:abc:1")[0])
        self.assertTrue(d.fact(A, "gather", "ore_fragment", 1, id="0:f:z1:abd:1")[0])

    def test_fait_refuse_pour_chaque_defaut(self):
        d = self.d
        for id in ["", "x", "0:f:z1:abc", "0:f:z1:abc:!", "0:f:z1:abc:", "-1:f:z1:abc:9", "+0:f:z1:abc:9", "9:f:z1:abc:9", "0:g:z1:abc:9", "0:f:z1:abc:9:9", "٣:f:z1:abc:9"]:
            self.assertEqual(d.fact(A, "gather", "ore_fragment", 1, id=id), (False, None, "Fait sans date valable"), id)
        for kind, *args in [("inconnu",), ("gather",), ("gather", "ore_fragment"), ("gather", "ore_fragment", "3"), ("gather", "rien", 3), ("gather", "ore_fragment", -1), ("struck",), ("struck", 1), ("fell", 1),
                            ("sheet", "blade", 0), ("sheet", "chef", 9), ("zone", "nulle_part", True), ("slain", "ash_maw", "sans-date"), ("slain", "rien", "0:x"), ("slain", "ash_maw", "0:x", -1.0), ("slain", "ash_maw", "0:x", 86400.0), ("quest", "rien"),
                            ("do", "bank.deposit", [5]), ("do", "meal.eat", [5]), ("ride", "a1", 99.0), ("settle", "d1", "f1", True, 9.0, [A])]:
            ok, _, why = d.fact(A, kind, *args)
            self.assertTrue(not ok and why and "Erreur interne" not in why, (kind, args, why))
        self.assertEqual((d.b.count["errors"], d.w.audit()), (0, []))

    def test_une_panne_ne_laisse_pas_de_trace(self):
        d = self.d
        move, d.w.move = d.w.move, lambda *a: (_ for _ in ()).throw(ZeroDivisionError("détail interne"))
        before = (dict(d.w.gold), len(d.w.log), d.w.minted)
        self.assertEqual(d.fact(A, "gather", "ore_fragment", 1), (False, None, "Erreur interne. Rien n’a changé."))
        self.assertTrue(any(name == "alarm" and "ZeroDivisionError" in m["text"] and "détail" not in m["text"] for name, m in d.last))
        self.assertEqual(before, (dict(d.w.gold), len(d.w.log), d.w.minted))
        self.assertTrue(any(kind == "fait perdu" and row["args"] == ["ore_fragment", 1] for kind, row in d.logs), "l'équipe peut le rendre à la main")
        d.w.move = move
        self.assertTrue(d.fact(A, "gather", "ore_fragment", 1)[0])

    def test_autre_version_du_contrat(self):
        with self.assertRaises(Bad):
            self.d.tell("hello", contract=CONTRACT.hash ^ 1, server_ms=OPENED, opened_ms=OPENED)

    def test_ce_qui_ne_passe_que_par_une_zone(self):
        """Le Royaume refuse déjà ces commandes à un joueur ; la zone les transmet avec le fait « do »."""
        d = self.d
        d.join(A, zone="memory_gallery")
        id = d.id()
        ok, run, _ = d.fact(A, "do", "dungeon.enter", ["dg_memory_gallery", False], id=id)
        self.assertTrue(ok)
        self.assertEqual([m for name, m in d.last if name == "run"], [{"run": run, "dungeon": "dg_memory_gallery", "members": [A], "fresh": True}])
        self.assertEqual(d.fact(A, "do", "dungeon.enter", ["dg_memory_gallery", False], id=id), (True, run, ""))
        self.assertFalse(d.fact(A, "do", "dungeon.enter", ["dg_memory_gallery", False])[0])
        self.assertFalse(any(name == "run" for name, _ in d.last), "un refus n'annonce rien")
        self.assertEqual(len(d.b.x.runs), 1)


class Pay(unittest.TestCase):
    def setUp(self):
        self.d = Desk()
        self.d.join(A, B)

    def test_creature_payee_une_fois_par_personne(self):
        d = self.d
        got = [d.good(d.fact(who, "slain", "ash_maw", "0:z1:abc:77"))["gold"] for who in (A, B)]
        self.assertTrue(all(g > 0 for g in got), got)
        self.assertEqual(d.good(d.fact(A, "slain", "ash_maw", "0:z1:abc:77")), {"gold": 0, "items": []})
        self.assertEqual(d.good(d.fact(A, "slain", "ash_maw", "0:z1:abc:77", id="0:f:z9:zzz:1"))["gold"], 0, "même créature, dite par un autre serveur")
        self.assertEqual((d.w.gold[A], d.w.gold[B]), tuple(got))

    def test_un_combat_use_et_occupe(self):
        d, hunt = self.d, self.d.game.hunt
        d.good(d.fact(A, "slain", "ash_maw", "0:z1:abc:1", 36.0))
        self.assertAlmostEqual(hunt.worn[A], .01, msg="la durée dite par la zone")
        d.good(d.fact(B, "slain", "ash_maw", "0:z1:abc:1"))
        self.assertAlmostEqual(hunt.worn[B], hunt.fix["kill_s"] / 3600, msg="sinon la durée habituelle")
        d.good(d.fact(B, "fell"))
        self.assertAlmostEqual(hunt.worn[B], hunt.fix["kill_s"] / 3600 + hunt.fix["defeat_hours"])
        d.join(C, zone="memory_gallery")
        for gave in (True, False):
            d.good(d.fact(C, "struck", gave))
            self.assertEqual(d.fact(C, "do", "dungeon.enter", ["dg_memory_gallery", False])[2], "Impossible en combat")
            self.assertEqual(d.act(C, "truce.damage", "party", True)[2], "Impossible en combat")
            d.wait(seconds=11)
        d.good(d.fact(C, "do", "dungeon.enter", ["dg_memory_gallery", False]))

    def test_recompense_de_quete_une_fois_dans_la_vie(self):
        """Un dossier revenu en arrière après une panne peut finir deux fois la même quête, pas être payé deux fois."""
        d, script = self.d, self.d.b.town.scripts
        for quest in ("q_first", next(q for q, s in script.items() if s.get("reward_variants"))):
            variants = script.get(quest, {}).get("reward_variants") or []
            args = [quest, 0] if variants else [quest]
            first = d.good(d.fact(A, "quest", *args))
            self.assertEqual(first["gold"], d.b.town.quests[quest]["reward_gold"])
            before = (d.w.gold[A], len(d.w.log), dict(d.b.town.counters))
            again = [quest, len(variants) - 1] if variants else [quest]
            d.wait(24 * 9)                          # même bien après l'oubli des demandes ordinaires
            self.assertEqual(d.good(d.fact(A, "quest", *again)), first)
            self.assertEqual((d.w.gold[A], len(d.w.log), dict(d.b.town.counters)), before)
            self.assertFalse(d.fact(B, "quest", quest, 99)[0])
            self.assertEqual(d.good(d.fact(B, "quest", *args)), first)

    def test_choix_de_quete_et_compteurs_de_la_ville(self):
        d = self.d
        quest, step, option = next((q, s, o) for q, r in d.b.town.scripts.items() for s in r["steps"] for o in s.get("options") or () if o.get("world"))
        args = [quest, 0 if d.b.town.scripts[quest].get("reward_variants") else -1]
        before = dict(d.b.town.counters)
        self.assertFalse(d.fact(A, "quest", *args, ["option_inventée"])[0])
        if len(step["options"]) > 1:
            self.assertFalse(d.fact(A, "quest", *args, [o["id"] for o in step["options"][:2]])[0], "une option par étape")
        self.assertEqual(d.b.town.counters, before)
        d.good(d.fact(A, "quest", *args, [option["id"]]))
        for key, delta in option["world"].items():
            if before[key] + delta <= d.b.town.bounds[key][1]:
                self.assertGreaterEqual(d.b.town.counters[key], min(before[key], before[key] + delta))
        self.assertNotEqual(d.b.town.counters, before)
        self.assertEqual([m["value"]["counters"] for name, m in d.last if name == "world" and m["topic"] == "story"][-1:], [d.b.town.counters])

    def test_personne_ne_joue_sans_fiche(self):
        d = Desk()
        d.tell("online", who=D, name="Dino", account="x")
        self.assertEqual(d.fact(D, "slain", "ash_maw", "0:z1:abc:1")[2], "La zone n’a pas encore présenté ce personnage")


class Dungeon(unittest.TestCase):
    ROOM = "dg_memory_gallery"

    def setUp(self):
        self.d = d = Desk()
        d.join(A, B, C, level=40, zone="memory_gallery")
        for who in (A, B, C):
            d.tell("party", who=who, party=7)
        d.agree(self.ROOM, B, C)
        self.run_ = d.good(d.fact(A, "do", "dungeon.enter", [self.ROOM, False]))
        self.run = d.b.x.runs[self.run_]
        for who in (A, B, C):
            d.tell("place", who=who, region="dungeon", run=self.run_)

    def fight(self, who=A):
        return self.d.good(self.d.fact(who, "fight", self.run_))

    def settle(self, fight, won, present, seconds=60.0, who=A):
        return self.d.fact(who, "settle", self.run_, fight, won, seconds, list(present))

    def test_expedition_entiere(self):
        d, rooms = self.d, len(self.run.rooms)
        spawn = self.fight()
        self.assertTrue(spawn["players"] == [A, B, C] and spawn["spawn"] and spawn["hp_mult"] > 1)
        lost = d.good(self.settle(spawn["fight"], False, (A, B, C)))
        self.assertEqual((lost["over"], lost["next"], lost["loot"]), (None, 0, {}))
        for n in range(rooms):
            f = self.fight()["fight"]
            self.assertFalse(self.settle("f1", True, (A, B, C))[0], "le numéro d'un autre combat")
            got = d.good(self.settle(f, True, (A, B, C)))
            self.assertFalse(self.settle(f, True, (A, B, C))[0], "un combat ne se règle qu'une fois")
            self.assertEqual(got["over"], "cleared" if n + 1 == rooms else None)
            self.assertEqual(set(got["loot"]), {A, B, C})
        self.assertEqual([m for name, m in d.seen if name == "over"], [{"run": self.run_}])
        self.assertEqual(d.b.x.inside, {})
        self.assertEqual(d.w.audit(), [])
        self.assertIn(self.ROOM, d.good(d.ask(A, "me"))["locks"])

    def test_absent_pas_paye_mais_toujours_du_voyage(self):
        d, f = self.d, self.fight()["fight"]
        got = d.good(self.settle(f, True, (A, B)))
        self.assertEqual(set(got["loot"]), {A, B})
        self.assertEqual((self.run.present, d.w.gold[C]), (frozenset((A, B, C)), 0))
        got = d.good(self.settle(self.fight(C)["fight"], True, (A, B, C)))
        self.assertIn(C, got["loot"])
        self.assertFalse(self.settle(self.fight()["fight"], True, (B, C))[0], "qui rapporte doit y être")

    def test_sortie_a_pied_pendant_un_combat(self):
        d, f = self.d, self.fight()["fight"]
        d.tell("place", who=C, region="orea", run="")
        self.assertNotIn(C, self.run.present, "les autres se battent encore, sans lui")
        self.assertGreater(d.game.hunt.worn[C], 0, "partir en plein combat s'use comme une défaite")
        got = d.good(self.settle(f, True, (A, B)))
        self.assertEqual((set(got["loot"]), self.run.present, d.b.x.inside.get(C)), ({A, B}, frozenset((A, B)), None))
        f = self.fight()["fight"]
        for who in (A, B):
            d.tell("place", who=who, region="orea", run="")
        self.assertEqual((self.run.over, d.b.x.inside, d.b.live), ("left", {}, set()))
        self.assertFalse(self.settle(f, True, (A, B))[0])
        self.assertEqual([m for name, m in d.seen if name == "over"], [{"run": self.run_}])

    def test_changer_de_zone_quitte_le_donjon(self):
        """La zone peut le dire avant le Royaume : la salle doit se refermer quand même."""
        d = self.d
        for who in (A, B, C):
            self.assertFalse(any(name == "over" for name, _ in d.seen))
            d.good(d.fact(who, "zone", "orea_quay", True))
        self.assertEqual([m for name, m in d.seen if name == "over"], [{"run": self.run_}])
        self.assertEqual((self.run.over, d.b.live), ("left", set()))

    def test_panne_du_serveur_de_zone(self):
        """La personne n'est plus nulle part, puis revient : elle est toujours de l'expédition, et le combat recommence."""
        d, f = self.d, self.fight()["fight"]
        for who in (A, B, C):
            d.tell("place", who=who, region="", run="")
        self.assertEqual(self.run.present, frozenset((A, B, C)))
        for who in (A, B, C):
            d.tell("place", who=who, region="dungeon", run=self.run_)
        again = self.fight(B)
        self.assertNotEqual(again["fight"], f)
        self.assertFalse(self.settle(f, True, (A, B, C))[0], "l'issue du combat perdu arrive trop tard")
        self.assertTrue(self.settle(again["fight"], True, (A, B, C))[0])

    def test_butin_rendu_si_la_suite_echoue(self):
        d, f, loot = self.d, self.fight()["fight"], self.d.b.x.ledger
        pay, calls = d.w.pay, []

        def broken(*a):
            calls.append(a)
            if len(calls) == 3:
                raise RuntimeError("coupure au milieu du partage")
            return pay(*a)
        before = (dict(loot.claims), dict(loot.failures), d.w.rng.state)
        d.w.pay = broken
        self.assertFalse(self.settle(f, True, (A, B, C))[0])
        d.w.pay = pay
        self.assertEqual(before, (dict(loot.claims), dict(loot.failures), d.w.rng.state))
        got = d.good(self.settle(f, True, (A, B, C)))
        self.assertTrue(set(got["loot"]) == {A, B, C} and all(row["gold"] > 0 for row in got["loot"].values()))
        self.assertEqual(d.w.audit(), [])

    def test_reprise_du_lien(self):
        d = self.d
        d.seen.clear()
        d.hello()
        self.assertIn(("run", {"run": self.run_, "dungeon": self.ROOM, "members": [A, B, C], "fresh": False}), d.seen)
        for who in (A, B, C):
            d.tell("place", who=who, region="dungeon", run=self.run_)
            d.tell("place", who=who, region="orea", run="")
        d.seen.clear()
        d.hello()
        self.assertEqual([m for name, m in d.seen if name in ("run", "over")], [{"run": self.run_}], "la fin est redite")


class Drinks(unittest.TestCase):
    """Repas, fioles et sablier : la zone demande ce qu'une personne porte, et rapporte ce qui a été bu."""
    FLASK, REMEDY = "sap_balm", "ash_antidote"

    def setUp(self):
        self.d = d = Desk()
        d.join(A, B, level=40, zone="memory_gallery")
        for who in (A, B):
            d.tell("party", who=who, party=7)
            d.w.grant(who, 0, [(self.FLASK, 1), (self.REMEDY, 1)])
        d.good(d.act(A, "belt.pick", "flask", self.FLASK))
        d.good(d.act(A, "belt.pick", "remedy", self.REMEDY))

    def bag(self, who=A):
        return [self.d.w.count(who, i) for i in (self.FLASK, self.REMEDY)]

    def delve(self):
        d = self.d
        d.agree("dg_memory_gallery", B)
        rid = d.good(d.fact(A, "do", "dungeon.enter", ["dg_memory_gallery", False]))
        return rid, d.good(d.fact(A, "fight", rid))

    def test_en_donjon_ce_qui_est_bu_disparait_et_le_reste_revient(self):
        d = self.d
        rid, fight = self.delve()
        self.assertEqual((fight["belts"], self.bag()), ({A: {"flask": self.FLASK, "remedy": self.REMEDY}}, [0, 0]))
        late = [rid, fight["fight"], True, 30.0, [A, B]]
        self.assertEqual(d.fact(A, "settle", *late)[2], "Il manque ce qui a été bu")
        for lie in ({B: [self.FLASK]}, {A: ["titan_tear"]}, {"c:x": []}, {A: self.FLASK}, [A]):
            self.assertFalse(d.fact(A, "settle", *late, lie)[0], lie)
        d.good(d.fact(A, "settle", *late, {A: [self.FLASK]}))
        self.assertEqual((self.bag(), self.bag(B), d.w.audit()), ([0, 1], [1, 1], []))

    def test_le_serveur_tombe_en_plein_combat_rien_n_est_perdu(self):
        d = self.d
        rid, first = self.delve()
        for _ in range(3):                         # le combat recommence ailleurs : les mêmes fioles, pas des fioles de plus
            again = d.good(d.fact(B, "fight", rid))
            self.assertEqual((again["belts"], self.bag()), (first["belts"], [0, 0]))
        d.good(d.fact(A, "settle", rid, again["fight"], False, 9.0, [A, B], {}))
        self.assertEqual((self.bag(), d.w.audit()), ([1, 1], []))

    def test_repas_et_garde_en_facteurs(self):
        d = self.d
        d.join(A, level=40, zone="orea_quay")
        meal = next(m for m in RULES.meals.values() if m.get("effects") and not m.get("shared"))
        d.w.grant(A, 0, [(meal["id"], 1), ("ward_fire", 1)])
        self.assertEqual(d.good(d.fact(A, "belt")), {"flask": self.FLASK, "remedy": self.REMEDY, "effects": {}})
        d.good(d.fact(A, "do", "meal.eat", [meal["id"]]))
        d.good(d.fact(A, "do", "belt.use", ["ward_fire"]))
        got = d.good(d.fact(A, "belt"))["effects"]
        stats = {**{k: 200.0 for k in meal["effects"]}, "affinity_taken": {"fire": .5, "frost": 1.1}}
        want = d.game.prepare(A, stats)
        self.assertEqual({k: stats[k] * got[k] for k in meal["effects"]}, {k: want[k] for k in meal["effects"]})
        self.assertEqual({a: v * got["affinity_taken"].get(a, 1) for a, v in stats["affinity_taken"].items()}, want["affinity_taken"])
        d.join(A, level=40, zone="memory_gallery")
        rid, fight = self.delve()
        self.assertEqual((set(fight["effects"]), fight["effects"][A], fight["effects"][B]), ({A, B}, got, {}))

    def test_hors_donjon(self):
        d = self.d
        d.good(d.fact(A, "drank", self.FLASK))
        self.assertEqual((self.bag(), d.good(d.fact(A, "belt"))["flask"]), ([0, 1], None))
        self.assertFalse(d.fact(A, "drank", self.FLASK)[0], "elle n'en a plus")
        d.good(d.fact(A, "zone", "suture_border", True))
        self.assertEqual(d.good(d.fact(A, "belt"))["remedy"], None, "entre joueurs, la ceinture reste fermée")

    def test_sablier(self):
        """Dix secondes sans bouger ni se battre, puis le serveur pose la personne au dernier refuge traversé."""
        d = self.d
        d.w.grant(A, 0, [("way_back", 2)])
        for zone in ("orea_quay", "memory_gallery"):
            d.good(d.fact(A, "zone", zone, True))
        for spoil in (lambda: d.good(d.fact(A, "stirred")), lambda: d.good(d.fact(A, "struck", False)), None):
            d.good(d.fact(A, "do", "belt.use", ["way_back"]))
            self.assertFalse(d.fact(A, "do", "belt.arrive", [])[0], "trop tôt")
            spoil and spoil()
            d.wait(seconds=11)
            answer = d.fact(A, "do", "belt.arrive", [])
            self.assertEqual(answer[:2], (True, "orea_quay") if spoil is None else (False, None))
            d.wait(seconds=11)
        self.assertEqual(d.w.count(A, "way_back"), 1)


class City(unittest.TestCase):
    def test_vote_de_la_ville(self):
        d = Desk()
        choice = d.b.town.choices["storm_of_oaths"]
        event = RULES.events[choice["event_id"]]
        people = ["c:v%d" % n for n in range(12)]
        d.join(*people, level=20)
        self.assertEqual(d.fact(people[0], "vote", "storm_of_oaths", "vote_hold")[2], "Ce vote n’est pas ouvert")
        d.wait(24 * (event["start_day"] - 1) - 0.5 - d.w.now)
        self.assertFalse(d.fact(people[0], "vote", "storm_of_oaths", "vote_hold")[0])
        d.wait(1)
        self.assertFalse(d.fact(people[0], "vote", "storm_of_oaths", "vote_rien")[0])
        for n, who in enumerate(people):
            for _ in range(choice["contribution_cap"] + 3):
                d.good(d.fact(who, "prepare", "storm_of_oaths"))
            d.good(d.fact(who, "vote", "storm_of_oaths", "vote_hold"))
            if n < 8:
                d.good(d.fact(who, "vote", "storm_of_oaths", "vote_ask"))     # on peut changer d'avis
        self.assertEqual(set(d.b.town.efforts["storm_of_oaths"].values()), {choice["contribution_cap"]})
        d.join(A, zone="low_sluices", level=40)
        self.assertIn("La ville n’a pas encore décidé", d.fact(A, "do", "dungeon.enter", ["dg_low_sluices", False])[2])
        d.wait(24 * 8)
        self.assertEqual(d.b.x.outcomes, {"storm_of_oaths": next(o["outcome"] for o in choice["options"] if o["id"] == "ask_titan")})
        self.assertFalse(d.fact(people[0], "vote", "storm_of_oaths", "vote_open")[0], "clos")
        d.good(d.fact(A, "zone", "low_sluices", True))
        self.assertTrue(d.fact(A, "do", "dungeon.enter", ["dg_low_sluices", False])[0])
        self.assertEqual(d.good(d.ask(A, "town"))["story"]["outcomes"], d.b.x.outcomes)

    def test_croisements_de_la_carte(self):
        """Les marchés de deux villes se touchent exactement pendant les croisements calculés par la carte."""
        d = Desk()
        meetings = [m for m in d.b.ronde.meetings(d.now / 1000, d.now / 1000 + 86400)][:6]
        self.assertGreater(len(meetings), 3)
        for m in meetings:
            for at, want in ((m.start - 5, False), (m.start + 5, True), (m.end - 5, True), (m.end + 5, False)):
                if at * 1000 > d.now:
                    d.now = int(at * 1000)
                    d.tell("clock", server_ms=d.now)
                    self.assertEqual(d.game.cities.touching(m.a, m.b), want, (m, at))

    def test_calendrier_de_l_annee(self):
        """Marées, pistes et chantiers s'ouvrent seuls. Une année entière, au pas d'une heure."""
        d = Desk()
        d.join(*("c:h%d" % n for n in range(30)), level=30)
        for _ in range(365 * 8):
            d.wait(3)
        g = d.game
        self.assertEqual(d.b.stopped, "")
        self.assertEqual(d.b.count["errors"], 0, d.logs[-3:])
        self.assertEqual(len(g.works.goal), 12)
        self.assertEqual({n for n, _ in g.tides.opened}, set(range(1, g.tides.r["tides"] + 1)))
        self.assertEqual({uid for uid, p in g.trails.published.items() if "secret" in p}, set(RULES.uniques))
        self.assertEqual(set(d.b.x.outcomes), set(d.b.town.choices))
        self.assertLess(len(d.w.log), 5000)

    def test_piste_un_seul_tirage_par_compte(self):
        d, uid = Desk(), next(iter(RULES.uniques))
        row = RULES.uniques[uid]
        d.wait(24 * (row["open_day"] - 1))
        for who, account in ((A, "un"), (B, "un"), (C, "deux")):
            d.join(who)
            d.tell("online", who=who, name=who[2:].title(), account=account)
        for zone in row["trail_zone_ids"]:
            for who in (A, C):
                d.good(d.fact(who, "trail", uid, zone))
            d.wait(RULES.rarities["rules"]["trail_step_min_h"])
        self.assertFalse(d.fact(B, "trail", uid, row["trail_zone_ids"][0])[0], "même compte")
        d.wait(24 * 40)
        proof = d.game.trails.published[uid]
        self.assertEqual(len(proof["entrants"]), 2)
        self.assertTrue(all(e.startswith("a:") and "un" not in e and "deux" not in e for e in proof["entrants"]), "un compte ne se publie pas")
        winner = A if proof["winner"] == d.good(d.ask(A, "me"))["account"] else C
        self.assertTrue(d.fact(winner, "do", "trail.claim", [uid])[0])
        self.assertFalse(d.fact(A if winner == C else C, "do", "trail.claim", [uid])[0])

    def test_festin_partage_avec_les_seuls_voisins(self):
        d = Desk()
        d.join(A, B, C, D)
        meal = next(m for m in RULES.meals.values() if m.get("shared"))
        for who in (A, B, C):
            d.tell("party", who=who, party=3)
        d.w.grant(A, 0, [(meal["id"], 2)])
        # La zone cite aussi une personne d'un autre groupe : la règle du repas l'écarte.
        self.assertEqual(d.good(d.fact(A, "do", "meal.eat", [meal["id"]], [B, D])), [A, B])
        self.assertIsNone(d.b.near, "la distance ne vaut que pour cette commande")


class Read(unittest.TestCase):
    def setUp(self):
        self.d = Desk()
        self.d.join(A, B, C, gold=50_000)

    def test_chaque_page_repond(self):
        d = self.d
        d.good(d.act(A, "guild.create", "Les Veilleurs"))
        eid = d.good(d.act(A, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "nook")))
        room = next(iter(d.game.estates.owned[eid].rooms))
        vid = d.good(d.act(A, "coffer.open", "me", "Le mien"))
        args = {"coffer": [vid], "market": ["ore_fragment"], "hall": [d.game.guilds.of[A]], "house": [eid, room]}
        for name in VIEWS:
            ok, result, why = d.ask(A, name, *args.get(name, ()))
            self.assertTrue(ok and result is not None, (name, why))
        self.assertEqual(d.b.count["errors"], 0)
        for name, *bad in [("rien",), ("market",), ("market", 3), ("market", "ore_fragment", -1), ("market", "ore_fragment", 10 ** 9), ("animals", "x"), ("me", 1), ("hall", "g9"), ("coffer", "v9")]:
            ok, _, why = d.ask(A, name, *bad)
            self.assertTrue(not ok and "Erreur interne" not in why, (name, bad, why))

    def test_rien_sur_les_autres(self):
        """Ni compte, ni coffre, ni maison fermée, ni montant de quelqu'un d'autre."""
        d = self.d
        vid = d.good(d.act(A, "coffer.open", "me", "Secret"))
        eid = d.good(d.act(A, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "nook")))
        room = next(iter(d.game.estates.owned[eid].rooms))
        self.assertFalse(d.ask(B, "coffer", vid)[0])
        self.assertEqual(d.good(d.ask(B, "bank"))["coffers"], [])
        self.assertFalse(d.ask(B, "house", eid, room)[0])
        self.assertFalse(d.ask(B, "guild")[0])
        d.good(d.act(A, "estate.access", eid, "public"))
        self.assertTrue(d.ask(B, "house", eid, room)[0])
        d.good(d.act(A, "coffer.share", vid, B, "look"))
        self.assertTrue(d.ask(B, "coffer", vid)[0])
        self.assertFalse(d.act(B, "coffer.take", vid, "ore_fragment", 1)[0])
        d.good(d.act(A, "coffer.share", vid, B, None))
        self.assertFalse(d.ask(B, "coffer", vid)[0])
        work = d.game.works.current()["id"]
        d.good(d.act(A, "works.give", work, d.game.works.share(work)))
        text = repr(d.good(d.ask(B, "town")))
        self.assertNotIn(A, text)

    def test_suivi_du_marche_et_des_releves(self):
        """Les index donnent exactement ce qu'une lecture complète donnerait, même après l'archivage du journal."""
        d, rng = self.d, random.Random(3)
        people, items, coffers = (A, B, C), ("ore_fragment", "iron_suture", "ash_antidote"), {}
        for who in people:
            d.w.grant(who, 200_000, [(i, 500) for i in items])
            coffers[who] = d.good(d.act(who, "coffer.open", "me", "Coffre"))
        for n in range(1500):
            who, item = rng.choice(people), rng.choice(items)
            rows = list(d.game.market.open.items())
            kind = rng.randrange(8)
            if kind < 2:
                d.act(who, "market.sell_item", item, rng.randint(1, 9), rng.randint(5, 60))
            elif kind < 4 and rows:
                lid, row = rng.choice(rows)
                d.act(who, "market.buy", lid, row["price"], 50)
            elif kind == 4 and rows:
                d.act(who, "market.cancel", rng.choice(rows)[0])
            elif kind == 5:
                d.act(who, "bank.deposit" if rng.random() < .6 else "bank.withdraw", rng.randint(1, 90))
            elif kind == 6:
                d.act(who, "coffer.put" if rng.random() < .6 else "coffer.take", coffers[who], item, rng.randint(1, 5))
            else:
                d.wait(rng.random() * 9)
            if n % 150 == 0:
                d.ask(who, "bank")
        self.assertGreater(d.day(), 25)
        d.wait(24 * 8)
        self.assertGreater(d.b.follower.at, 0)
        for item in items:
            want = sorted((row["price"] / row["qty"], lid) for lid, row in d.game.market.open.items() if row.get("item") == item)
            got, page = [], 0
            while rows := d.good(d.ask(A, "market", item, page))["rows"]:
                got, page = got + rows, page + 1
            self.assertEqual([r["id"] for r in got], [lid for _, lid in want])
        for who in people:
            self.assertEqual({r["id"] for r in d.good(d.ask(who, "market.mine"))["rows"]}, {lid for lid, r in d.game.market.open.items() if r["owner"] == who})
            moves = [(m["at_ms"], m["gold"], m["why"]) for m in d.good(d.ask(who, "bank"))["moves"]]
            want = [(d.b._ms(r["at"]), r["gold"], r["why"]) for r in Bank.statement(d.game.bank, who)]
            self.assertEqual(moves[:len(want)], want)
            self.assertEqual(len(moves), 50)
            seen = [(m["at_ms"], m["item"], m["qty"]) for m in d.good(d.ask(who, "coffer", coffers[who]))["moves"]]
            want = [(d.b._ms(r["at"]), r["item"], r["qty"]) for r in d.game.bank.ledger(who, coffers[who])]
            self.assertEqual(seen[:len(want)], want)
        self.assertEqual(d.w.audit(), [])


class Guard(unittest.TestCase):
    def test_arret_au_moindre_ecart(self):
        """De l'or apparu sans écriture : plus rien ne s'écrit, l'équipe est prévenue, les faits attendent dans les zones."""
        for spoil in (lambda w: w.gold.__setitem__(A, w.gold[A] + 1), lambda w: w.items.__setitem__((A, "ore_fragment"), 9), lambda w: w.log.__setitem__(0, (*w.log[0][:-1], "autre"))):
            d = Desk()
            d.join(A, gold=100)
            for _ in range(3):
                d.wait(0.2)
            self.assertEqual(d.b.stopped, "")
            spoil(d.w)
            for _ in range(6):
                d.wait(0.2)
            self.assertTrue(d.b.stopped)
            self.assertEqual(sum(name == "alarm" for name, _ in d.seen), 1)
            gold = dict(d.w.gold)
            self.assertIn("Le comptoir est fermé", d.act(A, "bank.deposit", 1)[2])
            self.assertEqual(d.tell("fact", n=1, id=d.id(), who=A, kind="gather", args=["ore_fragment", 1]), [], "sans réponse, la zone garde le fait")
            self.assertTrue(d.ask(A, "me")[0], "lire reste possible")
            self.assertEqual(dict(d.w.gold), gold)

    def test_memoire_bornee(self):
        """Soixante jours d'activité : ce qui ne sert plus s'oublie."""
        d = Desk()
        d.join(A, B, level=40, zone="memory_gallery")
        sizes = []
        for day in range(60):
            for n in range(20):
                d.fact(A, "slain", "ash_maw", "%d:z1:abc:%d" % (d.day(), n))
                d.act(A, "bank.deposit", 1)
            d.good(d.fact(A, "zone", "memory_gallery", True))
            run = d.fact(A, "do", "dungeon.enter", ["dg_memory_gallery", False])
            if run[0]:
                d.good(d.act(A, "dungeon.leave"))
            for _ in range(24):
                d.wait(1)
            sizes.append((len(d.b.x.ledger.claims), sum(map(len, d.b.noted.values())), len(d.b.x.runs), sum(len(k) for a in d.w.done.values() for k in a.values()), len(d.w.log)))
        self.assertTrue(all(late <= early * 1.2 + 5 for early, late in zip(sizes[34], sizes[59])), (sizes[34], sizes[59]))
        self.assertEqual((d.b.stopped, d.b.count["errors"]), ("", 0))

    def test_demandes_absurdes(self):
        """Des milliers de demandes au hasard : refusées avec une phrase, ou faites. Aucune panne, aucun objet doublé."""
        d, rng = Desk(), random.Random(11)
        people = (A, B, C, D)
        d.join(*people, gold=30_000, level=40)
        for who in people:
            d.w.grant(who, 0, [(i, 5) for i in RULES.items if i not in (RULES.rarities["tide"]["item_id"], RULES.rarities["tide"]["story_item"])])
        words = [*people, "c:" + "é" * 70, "c:a b", "me", "guild", "party", "public", "take", "own", "", "x" * 80, "ore_fragment", "gift", "a", "b", "hall", "walls", *list(RULES.families)[:3], *list(RULES.plots)[:4],
                 *list(RULES.recipes)[:3], *list(RULES.meals)[:2], *list(RULES.lures)[:2], *list(RULES.feeds)[:3], *list(RULES.offers)[:2], *RULES.ranks]
        numbers = [0, 1, 2, 7, 50, 999, -1, 10 ** 9, 2 ** 62, -2 ** 62]
        broken = {}
        for n in range(6000):
            known = [*d.game.herd.animals, *d.game.market.open, *d.game.bank.coffers, *d.game.estates.owned, *d.game.guilds.guilds, *d.game.bank.pending]
            pick = {"s": lambda: rng.choice(known if known and rng.random() < .6 else words), "i": lambda: rng.choice(numbers), "b": lambda: rng.random() < .5,
                    "o": lambda: rng.choice([None, *words]), "n": lambda: rng.choice([None, *numbers]),
                    "l": lambda: [rng.choice([[rng.choice(words), rng.choice([0, 1.5, -3, 1e300]), 0, 90], rng.choice(words), [], [1, 2, 3, 4]]) for _ in range(rng.randrange(4))]}
            command = rng.choice(list(COMMANDS))
            letters = COMMANDS[command][2].replace("/", "")
            who = rng.choice(people)
            args = [pick[c]() if rng.random() < .97 else rng.choice([None, 1.5, [], {"a": 1}, True, "x"]) for c in letters]
            errors = d.b.count["errors"]
            d.act(who, command, *args)
            if d.b.count["errors"] > errors:
                broken.setdefault((command, d.logs[-1][1]["error"]), args)
            if n % 40 == 0:
                d.wait(rng.random() * 3)
        self.assertEqual(broken, {})
        self.assertEqual((d.w.audit(), d.b.stopped), ([], ""))

    def test_faits_absurdes(self):
        """Un serveur de zone défaillant peut dire n'importe quoi : refusé, sans panne."""
        d, rng = Desk(), random.Random(12)
        people = (A, B, C, D)
        d.join(*people, level=40)
        words = [*people, "", "ore_fragment", "ash_maw", "plate_breaker", "0:z1:a:1", "x" * 80, *list(RULES.zones)[:6], *list(d.b.town.quests)[:6], *d.b.town.choices]
        values = {"s": lambda: rng.choice(words), "w": lambda: rng.choice(people), "i": lambda: rng.choice([0, 1, 3, -2, 10 ** 9]), "b": lambda: rng.random() < .5,
                  "f": lambda: rng.choice([0.0, 0.5, 3, 1e5]), "p": lambda: rng.sample(people, rng.randrange(5)), "t": lambda: rng.sample(words, 2), "v": lambda: [rng.choice(words)] * rng.randrange(3),
                  "m": lambda: {rng.choice([*people, "c:a b", "x"]): rng.choice([[], rng.sample(words, 2)])}}
        for n in range(5000):
            kind = rng.choice(list(FACTS))
            args = [values[c]() if rng.random() < .95 else rng.choice([None, [], {}, -1.5, "x"]) for c in FACTS[kind][0].replace("/", "")]
            errors = d.b.count["errors"]
            d.fact(rng.choice(people), kind, *args)
            self.assertEqual(d.b.count["errors"], errors, (kind, args, d.logs[-2:]))
            if n % 60 == 0:
                d.wait(rng.random() * 9)
        self.assertEqual((d.w.audit(), d.b.stopped), ([], ""))

    def test_joueurs_qui_font_n_importe_quoi(self):
        """Des demandes plausibles, à moitié fausses ou absurdes, sur plus d'une année de jeu. Voir chaos.py pour des essais plus longs."""
        c = Chaos(1)
        for n in range(3000):
            c.step(n)
        self.assertEqual((c.broken, c.d.w.audit(), c.d.game.tides.audit(), c.d.b.stopped), ({}, [], [], ""))
        self.assertGreater(sum(c.ok.values()), 600)

    def test_dates_des_cles(self):
        self.assertIsNone(World.day_of("x:1"))
        self.assertEqual(World.day_of("12:7f3a"), 12)


class Voices(unittest.TestCase):
    """Ce que le grand livre tient de la voix : réglages, silences, signalements. Jamais un son, jamais qui a entendu qui."""

    def setUp(self):
        self.d = Desk()
        self.crowd = ["c:t%d" % n for n in range(12)]
        self.d.join(A, B, C, D, *self.crowd)
        self.d.tell("online", who="c:ada2", name="Ada bis", account="compte de " + A)
        self.d.seen.clear()

    def shut(self, who):
        """La dernière chose dite au Royaume sur la voix de cette personne."""
        rows = [m for name, m in self.d.seen if name == "shut" and m["who"] == who]
        return rows[-1] if rows else None

    def alarms(self):
        rows = [m["text"] for name, m in self.d.seen if name == "alarm"]
        self.d.seen.clear()
        return rows

    def report(self, who, speaker=A, ago=10_000, **more):
        return self.d.act(who, "voice.report", speaker, self.d.now - ago, **more)

    def test_reglages_dits_au_royaume(self):
        d = self.d
        d.good(d.act(A, "voice.set", True, True))
        d.good(d.act(A, "voice.mute", B, True))
        d.good(d.act(A, "voice.block", C, True))
        want = {"who": A, "muted": ["compte de " + B], "blocked": ["compte de " + C], "voice": True, "foes": True, "silent_ms": 0}
        self.assertEqual(self.shut(A), want)
        d.seen.clear()
        d.tell("online", who=A, name="Ada", account="compte de " + A)
        self.assertEqual(self.shut(A), want, "redit à chaque arrivée")
        d.good(d.act(A, "voice.set", False, True))
        self.assertEqual(self.shut(A), want | {"voice": False, "foes": False}, "fermer la voix retire aussi l’accord donné aux adversaires")
        self.assertEqual(self.shut(B), None, "la personne coupée n’en sait rien")

    def test_couper_et_bloquer_valent_de_compte_a_compte(self):
        d, pair, page = self.d, (A, "c:ada2"), lambda who: d.good(d.ask(who, "voice"))
        d.good(d.act(B, "voice.mute", A, True))
        self.assertEqual((self.shut(B)["muted"], page(B)["muted"]), (["compte de " + A], [[A, "Ada"]]), "le Royaume reçoit le compte, B ne voit que le personnage désigné")
        d.good(d.act(B, "voice.mute", "c:ada2", True))
        self.assertEqual(self.shut(B)["muted"], ["compte de " + A], "deux personnages, un seul compte")
        d.good(d.act("c:ada2", "voice.block", C, True))
        for who in pair:
            self.assertEqual((self.shut(who)["blocked"], page(who)["blocked"]), (["compte de " + C], [[C, "Cleo"]]), who)
        self.assertEqual([d.game.voice.blocks(*two) for who in pair for two in ((who, C), (C, who), (who, B))], [True, True, False] * 2)
        d.good(d.act(A, "voice.block", C, False))
        self.assertEqual([self.shut(who)["blocked"] for who in pair], [[], []], "l’un défait ce que l’autre a fait")
        self.assertEqual(d.act(A, "voice.mute", "c:ada2", True), (False, None, "Personne inconnue"), "personne ne se coupe soi-même")

    def test_une_personne_bloquee_sans_connaitre_son_compte_l_est_des_qu_elle_arrive(self):
        d = self.d
        d.good(d.act(B, "voice.block", "c:tard", True))
        self.assertEqual(self.shut(B)["blocked"], [])
        for account in ("compte de c:tard", "autre compte"):
            d.tell("online", who="c:tard", name="Tardive", account=account)
            self.assertEqual(self.shut(B)["blocked"], [account])
            d.seen.clear()
            d.tell("online", who="c:tard", name="Tardive", account=account)
            self.assertIsNone(self.shut(B), "rien de neuf, rien à redire")

    def test_cinq_inconnus_coupent_une_heure_et_l_equipe_est_prevenue_une_fois(self):
        d = self.d
        for who in self.crowd[:4]:
            self.assertEqual(self.report(who), (True, True, ""))
            self.assertEqual((self.alarms(), d.game.voice.silenced), ([], {}))
        self.assertEqual(self.report(self.crowd[4], key="0:cinq"), (True, True, ""), "le cinquième n’apprend pas qu’il est le cinquième")
        for who in (A, "c:ada2"):
            self.assertEqual(self.shut(who)["silent_ms"], d.now + HOUR, "tous les personnages du compte")
        said = self.alarms()
        self.assertEqual(len(said), 1)
        self.assertIn("Une personne doit relire", said[0])
        self.assertFalse(any(who in said[0] for who in self.crowd), "l’alarme ne dit pas qui a signalé")
        again = d.act(self.crowd[4], "voice.report", A, d.now - 10_000, key="0:cinq")
        self.assertEqual((again, self.alarms()), ((True, False, ""), []), "la même demande renvoyée ne compte pas deux fois")
        self.assertEqual(d.game.voice.heard, {}, "personne ne garde la liste de qui a entendu qui")
        self.assertEqual((d.w.audit(), d.b.count["errors"]), ([], 0))

    def test_une_guilde_ne_compte_qu_une_fois_meme_sous_ses_autres_personnages(self):
        d = self.d
        for who in self.crowd[:5]:
            main = who.replace("c:", "c:main-")
            d.tell("online", who=main, name=main[2:], account="compte de " + who)
            d.game.guilds.of[main] = "g1"
            self.assertEqual(self.report(who), (True, True, ""))
        self.assertEqual((d.game.voice.silenced, self.alarms(), d.b.count["errors"]), ({}, [], 0))

    def test_sans_recu_valable_rien_ne_compte(self):
        d = self.d
        far = (False, None, "Tu ne l’as pas entendue récemment")
        self.assertEqual(self.report(B, recall=True, key="0:faux"), far, "le Royaume n’a pas reconnu le reçu")
        self.assertEqual(self.report(B, key="0:faux"), far, "un refus ne change plus")
        self.assertEqual(self.report(B, ago=121_000), far, "deux minutes, pas plus")
        ahead = self.report(B, ago=-3_000)
        self.assertEqual(ahead, (True, True, ""), "l’heure du relais avance un peu sur la nôtre : ce n’est pas une fraude")
        for args in [(), (A,), (None, 0), (A, "hier"), (A, True), (A, 1.5), (A, -1), (A, 2 ** 62), (A, -2 ** 62), ("personne", d.now), ("", d.now), ([], d.now), (A, d.now, "near"), (C, d.now, 1, 2, 3)]:
            ok, _, why = d.act(C, "voice.report", *args)
            self.assertTrue(ok or why and "Erreur interne" not in why, (args, why))
        self.assertEqual((d.game.voice.heard, d.game.voice.silenced, d.b.count["errors"]), ({}, {}, 0))

    def test_une_personne_de_l_equipe_decide(self):
        d = self.d
        for who in self.crowd[:5]:
            self.report(who)
        self.alarms()
        d.tell("quiet", who=A, hours=0)
        self.assertEqual([self.shut(who)["silent_ms"] for who in (A, "c:ada2")], [0, 0])
        self.assertEqual(self.alarms(), ["Voix de c:ada : rendue."])
        self.assertEqual(self.report(self.crowd[5]), (True, True, ""))
        self.assertEqual((d.game.voice.silenced, self.alarms()), ({}, []), "les signalements relus ne recoupent pas la voix qu’on vient de rendre")
        for who in self.crowd[:5]:
            self.assertEqual(self.report(who), (False, None, "Tu l’as déjà signalée"), "et les mêmes personnes ne recommencent pas")
        d.tell("quiet", who="c:ada2", hours=48)
        self.assertEqual([self.shut(who)["silent_ms"] for who in (A, "c:ada2")], [d.now + 48 * HOUR] * 2)
        self.assertIn("48 h", self.alarms()[0])
        d.tell("quiet", who=A, hours=9999)
        self.assertIn("hors des limites", self.alarms()[0])
        self.assertEqual(list(d.game.voice.silenced.values()), [d.w.now + 48], "rien n’a changé")
        d.tell("quiet", who="c:inconnue", hours=1)
        self.assertIn("inconnu", self.alarms()[0])
        self.assertEqual((d.w.audit(), d.b.count["errors"]), ([], 0))

    def test_les_signalements_s_effacent_d_eux_memes(self):
        d, v = self.d, self.d.game.voice
        for who in self.crowd[:5]:
            self.report(who)
        self.assertEqual((len(v.reports), len(v.filed), len(v.silenced)), (1, 5, 1))
        for _ in range(3):
            d.wait(hours=24)
        self.assertEqual((v.reports, v.filed, v.silenced, d.b.count["errors"]), ({}, {}, {}, 0))

    def test_ma_page_de_voix_ne_montre_que_moi(self):
        d = self.d
        empty = {"on": False, "foes": False, "level": RULES.voice["rules"]["new_character_level"], "muted": [], "blocked": [], "silent_ms": 0}
        self.assertEqual(d.good(d.ask(A, "voice")), empty, "coupée par défaut")
        d.good(d.act(A, "voice.set", True, False))
        d.good(d.act(A, "voice.mute", B, True))
        d.good(d.act(A, "voice.block", C, True))
        self.assertEqual(d.good(d.ask(A, "voice")), empty | {"on": True, "muted": [[B, "Bao"]], "blocked": [[C, "Cleo"]]})
        self.assertEqual([d.good(d.ask(who, "voice")) for who in (B, C)], [empty] * 2, "ni la personne coupée ni la personne bloquée ne l’apprend")
        d.tell("quiet", who=A, hours=2)
        self.assertEqual(d.good(d.ask(A, "voice"))["silent_ms"], d.now + 2 * HOUR)
        d.wait(hours=3)
        self.assertEqual(d.good(d.ask(A, "voice"))["silent_ms"], 0)


if __name__ == "__main__":
    unittest.main()
