"""Les vrais programmes ensemble, un mauvais jour : on en tue un en pleine partie, puis on compte.

Royaume, grand livre et serveurs de zone tournent pour de vrai sur cette machine. Les joueurs sont simulés, et l'hôte de zone est
celui du banc d'essai, sans Unreal. Les délais sont raccourcis : un bail dure six secondes au lieu d'une minute.
Rien n'est construit ici : voir server/README.md.
"""
import itertools
import json
import math
import os
import signal
import subprocess
import time
import unittest

from tests.server.rig import BIN, PLAY, ROOT, ZONE, Game, Rig, name
from tests.server.till import GIFT

SHORT = tuple(('"%s": %d' % (name, usual), '"%s": %d' % (name, here)) for name, usual, here in (
    ("lease", 60000, 6000), ("zone_silence", 15000, 3000), ("lease_margin", 5000, 500), ("linger", 10000, 1500), ("linger_fight", 30000, 3000)))
MISSING = [str(p) for p in (BIN / "aelyra-realmd", ZONE) if not p.exists()]
LEFT, RIGHT = ("orea", "furrow", "lauze", "silence", "ostrelle", "vesperine"), ("halmyre", "cindre", "aumelin", "dungeon")


@unittest.skipIf(MISSING, "à construire d'abord, voir server/README.md : " + ", ".join(MISSING))
class Whole(unittest.TestCase):
    change, hands_in, zones, faulty, level = SHORT, None, {"z1": {}, "z2": {}}, False, 20

    def setUp(self):
        self.people, self.dead = [], set()
        self.rig = r = Rig(change=self.change, hands_in=self.hands_in)
        self.addCleanup(r.close)
        r.add_ledger(program="tests.server.till", args=[self.level])
        for name, how in self.zones.items():
            r.add_zone(name, **{"beasts": 90, **how})
        r.start("realm", "livre", *self.zones)
        self.opened()

    def opened(self):
        self.rig.until(lambda: self.rig.health() == "ouvert")

    def join(self, n, **how):
        p = self.rig.player(n)
        self.people.append(p)
        p.enter(**how)
        return p

    def kill(self, name):
        self.rig.kill(name)
        self.dead.add(name)

    def host(self, p):
        """Le serveur de zone qui fait vivre cette personne."""
        return next(z for z in self.zones if '"port":%d' % p.game.seat["port"] in self.rig.log(z))

    def around(self):
        """Personnes dans le monde, selon le Royaume."""
        return sum(v for name, v in self.rig.measures().items() if name.startswith("aelyra_people"))

    def first_quest(self, g, part=slice(None)):
        for x, y, *asks in ((3, 1.5, ("use", "npc_tovan"), ("accept", "q_first")), (5.2, -1.6, ("use", "chest_refuge")), (3.2, 1.2, ("use", "npc_tovan"), ("answer", "q_first", "origin", "guard")))[part]:
            g.walk_to(x, y, .4)
            time.sleep(1.2)                          # le coffre se referme quand on s'en éloigne
            for ask in asks:
                self.assertEqual(g.ask(*ask)[0::2], (True, ""), ask)

    def page(self, p, want):
        """Sa page, dès qu'elle montre ce que l'on attend. On ne la demande pas plus vite qu'un vrai jeu."""
        for _ in range(40):
            page = p.ask("me")[1]
            if page and want(page):
                return page
            time.sleep(.3)
        raise AssertionError(page)

    def sheet(self, p):
        """Ce que le serveur de zone sait d'elle : classe, voie, niveau, créatures vaincues."""
        school, voie, level, kills = p.game.ask("fiche")[1]
        return (school, voie, level), int(kills)

    def tearDown(self):
        """Chacun s'en va, tout s'arrête proprement, puis on compte : rien de dû, rien de compté deux fois, aucun défaut."""
        r = self.rig
        for p in self.people:
            p.close()
        time.sleep(1.2)                              # les mesures du Royaume se refont chaque seconde
        r.until(lambda: self.around() == 0)
        resets = r.measures()["aelyra_resets_total"]
        ledgers = [name for name in r.running if name != "realm" and name not in self.zones]
        codes = {name: r.stop(name) for name in (*(z for z in self.zones if z in r.running), *ledgers, "realm")}
        self.assertEqual(codes, dict.fromkeys(codes, 0))
        ends, books = [row for z in self.zones for row in r.rows(z, "fin")], r.rows(ledgers[-1], "mesure")[-1]
        self.assertEqual([row["text"] for z in self.zones for row in r.rows(z, "défaut")], [])
        self.assertEqual([(e["owed"], e["players"]) for e in ends], [(0, 0)] * len(ends))
        self.assertEqual(([r.rows(name, "fin")[-1]["audit"] for name in ledgers], books["errors"]), ([[]] * len(ledgers), 0))
        if not self.faulty:
            self.assertEqual(resets, 0, "un serveur s'est tu assez longtemps pour que son lien soit repris")
        if not self.dead - {"realm"}:                # un programme tué n'a pas rendu ses comptes
            self.assertEqual(sum(e["facts"] for e in ends), books["facts"], "chaque fait compte une fois")


class Day(Whole):
    """Une journée ordinaire."""

    def test_une_partie_entiere(self):
        p = self.join(1, school="axe")
        g = p.game
        self.assertEqual(g.at["region"], "orea")
        g.fight(90, until=lambda g: self.sheet(p)[1] >= 2)
        who, kills = self.sheet(p)
        self.assertGreaterEqual(kills, 2)
        page = self.page(p, lambda page: page["gold"] > GIFT or page["items"])
        self.assertEqual(p.act("bank.deposit", 5)[0], True)
        self.assertEqual(p.ask("me")[1]["bank"], 5)

        self.assertIsNone(p.travel("jetty"))
        self.assertEqual((p.game.at["region"], self.sheet(p)[0]), ("furrow", who))
        self.assertGreaterEqual(self.sheet(p)[1], kills, "les créatures vaincues en chemin comptent aussi")
        self.page(p, lambda page: page["city"] is None)
        self.assertEqual(p.act("bank.deposit", 5), (False, None, "Il faut être dans une ville"))
        self.assertIsNone(p.travel("jetty"))
        self.assertGreaterEqual(p.ask("me")[1]["gold"], page["gold"] - 5)

        last = self.sheet(p)
        p.send("leave")
        self.assertEqual(p.hear("closed")["why"], "bye")
        p.game.close()
        time.sleep(1.2)
        self.rig.until(lambda: self.around() == 0)
        p.back(self.rig).enter()
        self.assertEqual((p.game.at["region"], self.sheet(p)[0]), ("orea", who))
        self.assertGreaterEqual(self.sheet(p)[1], last[1])

    def test_les_quinze_departs(self):
        """Cinq écoles d'armes, trois voies. Chacun entre tel qu'il s'est choisi, change d'arme et de voie hors combat, et passe une porte
        avec. Le corps choisi le premier jour ne change jamais."""
        design = ROOT / "design" / "data" / "classes.json"
        data = json.loads(design.read_text("utf-8"))
        arms, voies = {c["id"]: c["starter_weapon"] for c in data["records"]}, {v["id"]: v["quai_key"] for v in data["voies"]}
        schools, ways, people = list(arms), list(voies), []
        self.assertEqual((len(schools), len(ways)), (5, 3))
        for n, (school, voie) in enumerate(itertools.product(schools, ways)):
            p = self.join(n + 1, school=school, voie=voie)
            people.append((p, school, voie))
            self.assertEqual(self.sheet(p), ((school, voie, "20"), 0))
        shown = lambda p: [{k: h[k] for k in ("id", "name", "hero", "school", "voie", "level")} for h in p.ask("heroes")[1]["heroes"]]
        for p, school, voie in people:
            self.rig.until(lambda: shown(p)[0]["level"] == 20)
            self.assertEqual(shown(p), [{"id": p.who, "name": name(p.number), "hero": school, "school": school, "voie": voie, "level": 20}])
        for p, school, voie in people:
            other, way = schools[(schools.index(school) + 1) % 5], ways[(ways.index(voie) + 1) % 3]
            self.assertEqual(p.game.ask("equip", arms[other])[0::2], (True, ""))
            self.assertEqual(p.game.ask("voie", voies[way])[0::2], (True, ""))
            p.now = {"id": p.who, "name": name(p.number), "hero": school, "school": other, "voie": way, "level": 20}
        for p, *_ in people:
            self.rig.until(lambda: time.sleep(.3) or shown(p) == [p.now])
        for p, *_ in people[::4]:
            self.assertIsNone(p.travel("jetty"))
            self.assertEqual((self.sheet(p), shown(p)), (((p.now["school"], p.now["voie"], "20"), 0), [p.now]))

    def test_une_quete_payee_une_fois(self):
        """La première quête, parlée et choisie devant le serveur de zone : le grand livre la paie quand elle finit, une seule fois."""
        p = self.join(1)
        g, item = p.game, "molt_canteen"
        self.assertNotIn(item, p.ask("me")[1]["items"])
        self.first_quest(g)
        self.assertEqual(self.page(p, lambda page: item in page["items"])["items"][item], 1)
        self.assertFalse(g.ask("answer", "q_first", "origin", "guard")[0])
        self.assertIsNone(p.travel("jetty"))
        self.assertEqual(p.ask("me")[1]["items"][item], 1)

    def test_une_quete_commencee_ailleurs(self):
        """L'étape en cours suit d'un serveur à l'autre, même si celui où tout a commencé meurt. Les blessures et les recharges, que
        le repos efface en chemin, se mesurent dans tests/net/dossier_test.cpp."""
        p = self.join(1)
        first = self.host(p)
        self.first_quest(p.game, slice(2))            # acceptée, et le coffre ouvert
        self.assertIsNone(p.travel("road_halmyre"))
        self.assertNotEqual(self.host(p), first)
        self.kill(first)
        self.rig.until(lambda: p.travel("road_halmyre") is None)  # une autre Oréa s'ouvre quand le bail du mort est fini
        self.assertEqual(p.game.at["region"], "orea")
        self.first_quest(p.game, slice(2, None))      # elle la rend à un Tovan qui ne l'a jamais vue
        self.page(p, lambda page: "molt_canteen" in page["items"])
        self.assertFalse(p.game.ask("accept", "q_first")[0], "finie une fois pour toutes")

    def test_ce_qu_un_client_malhonnete_peut_tenter(self):
        r, honest, thief = self.rig, self.join(1), self.join(2)
        g = honest.game
        self.assertEqual(g.ask("door", "jetty")[2], "Trop loin de la porte.")
        self.assertFalse(g.ask("door", "lift_cindre")[0], "une porte d'une autre région")
        self.assertFalse(g.ask("door", "hand:cindre")[0])
        # Le ticket d'un autre, vu passer ou deviné, ne sert à rien : ni sans sa clé, ni une seconde fois.
        with self.assertRaisesRegex(AssertionError, "Ticket"):
            Game({**g.seat, "key": bytes(32)})
        g.up("move", seq=1, dx=0, dy=0, sprint=False)
        spy = thief.game.sock
        spy.send(g.hello)
        r.until(lambda: thief.game.pump() or thief.game.out)
        self.assertIn("Ticket", thief.game.out)
        # Le jeton d'une autre connexion, depuis une autre adresse, ne parle pas pour elle.
        for _ in range(5):
            spy.send(PLAY.encode("play_up", "bye", {"token": g.at["token"]}))
        time.sleep(.3)
        self.assertTrue(g.ask("fiche")[0])
        # Ce qui dépend d'un lieu ne passe que par le serveur de zone ; ce qui n'est pas dans la liste n'existe pas.
        for command, *args in (("dungeon.enter", "dg_memory_gallery", False), ("tide.reach", "x"), ("world.grant", thief.who, 5), ("bank.keep", thief.who), ("", )):
            ok, result, why = thief.act(command, *args)
            self.assertEqual((ok, result, bool(why)), (False, None, True), command)
        for args in ((-5,), (10 ** 12,), ("5",), (True,), (), (5, 5), (5.5,)):
            self.assertFalse(thief.act("bank.deposit", *args)[0], args)
        self.assertEqual(thief.ask("me")[1]["gold"], GIFT)
        self.assertEqual(thief.ask("guild", "g:1")[0], False)
        # Trop de demandes : la connexion se ferme, le voisin ne sent rien.
        for _ in range(120):
            thief.send("ask", n=1, view="me", args=[])
        self.assertEqual(thief.hear("closed")["why"], "flood")
        self.assertTrue(honest.act("bank.deposit", 1)[0])
        thief.back(r)

    def test_une_zone_se_vide_avant_sa_mise_a_jour(self):
        r, p = self.rig, self.join(1)
        first = p.game.seat["port"]
        who = self.sheet(p)
        self.assertIn("jeton refusé", r.http("/vidage", {"zone": "z1", "on": True}, token="0" * 64))
        zone = next(z for z in self.zones if '"port":%d' % first in r.log(z))
        r.http("/vidage", {"zone": zone, "on": True})
        r.until(lambda: p.game.pump() or p.game.out is not None)
        p.follow()
        self.assertNotEqual(p.game.seat["port"], first)
        self.assertEqual(self.sheet(p), who)
        self.assertEqual(r.stop(zone), 0)            # plus personne dedans : on peut la remplacer sans déranger qui que ce soit
        self.assertEqual(r.rows(zone, "fin")[-1]["players"], 0)
        self.assertTrue(p.act("bank.deposit", 1)[0])
        r.start(zone)
        r.until(lambda: len(r.rows(zone, "relié")) == 2)


class Rise(Whole):
    """Le niveau se gagne au grand livre ; les serveurs de zone l'apprennent, et les autres joueurs le voient."""
    level = 1

    def test_la_premiere_quete_fait_monter(self):
        p, q = self.join(1), self.join(2)
        level = lambda p: self.sheet(p)[0][2]
        self.assertEqual((level(p), level(q)), ("1", "1"))
        look = lambda: q.game.ask("regard", p.game.at["id"])[1]
        before = look()
        self.assertEqual((before["name"], before["level"], before["seen"]["age"]), (name(1), 1, "age_shore"))
        self.first_quest(p.game)
        self.assertEqual(p.hear("news", kind="level")["value"], {"level": 2, "from": 1})
        self.rig.until(lambda: level(p) == "2")
        self.assertEqual((look()["level"], level(q)), (2, "1"), "sans quitter le monde, et seulement elle")
        # Ce qu'elle choisit de cacher disparaît aussi des yeux des autres.
        self.assertTrue(p.act("look.show", "seniority", False)[0])
        self.rig.until(lambda: look()["seen"]["age"] is None)
        # Sur un autre serveur, puis après la perte du grand livre, elle garde son niveau. L'autre repart de sa fiche aussi.
        old = self.host(p)
        self.assertIsNone(p.travel("road_halmyre"))
        self.assertNotEqual(self.host(p), old)
        self.assertEqual(level(p), "2")
        self.kill("livre")
        self.rig.start("livre")
        self.opened()
        self.assertEqual(self.page(p, lambda page: page["level"] == 2)["level"], 2)
        self.assertEqual(p.ask("heroes")[1]["heroes"][0]["level"], 2)


class Deep(Whole):
    """Un donjon à quatre, de l'accord de chacun au dernier butin."""
    zones, level = {"z1": {"beasts": 0}}, 60
    ROOM = "dg_underways"                            # s'ouvre aussi depuis le quai

    def enter(self, p):
        return p.game.ask("do", "dungeon.enter", [self.ROOM, False])

    def test_un_donjon_a_quatre(self):
        r, team = self.rig, {p.who: p for p in (self.join(n, school=c) for n, c in ((1, "axe"), (2, "blade"), (3, "bow"), (4, "staff")))}
        lead, *others = team.values()
        for who in list(team)[1:]:
            lead.party("invite", who)
            team[who].hear("invited", who=lead.who)
            team[who].party("accept", lead.who)
        for p in team.values():
            r.until(lambda p=p: len(p.hear("party")["members"]) == 4)
        r.until(lambda: time.sleep(.2) or self.enter(lead)[2] == "Chaque personne du groupe doit se dire prête")
        for p in others:
            self.assertTrue(p.act("dungeon.ready", self.ROOM)[0])
        self.assertTrue(self.enter(lead)[0])
        # Le Royaume va chercher tout le groupe, et chacun arrive dans la même salle.
        self.assertEqual({(p.follow().at["region"], p.game.at["run"] != "") for p in team.values()}, {("dungeon", True)})
        self.assertEqual(len({p.game.at["run"] for p in team.values()}), 1)
        ends, start = [], time.monotonic()
        while not ends or ends[-1]["over"] is None:
            self.assertLess(time.monotonic() - start, 90, ends)
            for p in team.values():
                p.game.fight(.1)
                self.assertIsNone(p.game.out)
            told = lead.game.told.pop(0, None)
            if told and told[1] and "over" in told[1]:
                ends.append(told[1])
        self.assertEqual((ends[-1]["over"], r.rows("z1", "défaut")), ("cleared", []))
        for who, p in team.items():
            won = sum(e["loot"][who]["gold"] for e in ends if who in e["loot"])
            page = self.page(p, lambda page: page["dungeon"] is None)
            self.assertTrue(won)
            self.assertEqual((page["gold"], list(page["locks"])), (GIFT + won, [self.ROOM]), "payé une fois, puis verrouillé")
            self.assertIsNone(p.travel("exit"))
            self.assertEqual(p.game.at["region"], "orea")
        for p in others:
            self.assertTrue(p.act("dungeon.ready", self.ROOM)[0])
        r.until(lambda: time.sleep(.2) or self.enter(lead)[0])
        for p in team.values():
            p.follow()
            self.assertIsNone(p.travel("exit"))      # sortir à pied avant le combat : la salle se referme
        self.page(lead, lambda page: page["dungeon"] is None)


class Falls(Whole):
    """Tomber loin de la ville : ce qu'on portait reste là-bas, et l'on se réveille à son refuge."""
    zones, level = {"z1": {}}, 8

    def setUp(self):
        super().setUp()
        self.p = p = self.join(1)
        self.item, price = next(iter(p.ask("port")[1]["shop"].items()))
        self.assertEqual(p.act("market.shop", self.item, 1, price)[0::2], (True, ""))
        self.gold = GIFT - price

    def lie_down(self, x, y, near=3):
        """Attire une bête jusqu'ici, puis se laisse faire. Rend l'endroit de la chute."""
        g, end = self.p.game, time.monotonic() + 90
        while g.state is None or g.state["hp"]:
            self.assertLess(time.monotonic(), end, g.state)
            g.pump()
            if g.state and not g.state["fighting"]:
                g.fight(20, until=lambda g: g.state["fighting"])
            elif g.state:
                dx, dy = x - g.state["x"], y - g.state["y"]
                g.move(*((dx, dy) if math.hypot(dx, dy) > near else (0, 0)))
        g.move(0, 0)
        return g.state["x"], g.state["y"]

    def give_up(self):
        """On ne renonce pas à l'instant : quelqu'un peut encore relever."""
        g = self.p.game
        self.assertEqual(g.ask("rise")[2], "Encore un instant.")
        self.rig.until(lambda: time.sleep(.3) or g.ask("rise")[0])

    def waiting(self, zone):
        return self.p.ask("falls", zone)[1]["waiting"]

    def untie(self, bundle):
        """Dénouer prend huit secondes sans bouger."""
        g, (x, y, _) = self.p.game, bundle["spot"]
        g.walk_to(x, y, 1)
        self.assertEqual(g.ask("do", "fall.untie", [bundle["id"]])[2], "Commence par dénouer")
        self.rig.until(lambda: time.sleep(.5) or g.ask("do", "fall.reach", [bundle["id"]])[0], 30)
        g.walk_to(x + 2, y, .5)
        time.sleep(8)
        self.assertEqual(g.ask("do", "fall.untie", [bundle["id"]])[2], "Commence par dénouer", "bouger lâche le nœud")
        self.assertTrue(g.ask("do", "fall.reach", [bundle["id"]])[0])
        time.sleep(4)
        self.assertFalse(g.ask("do", "fall.untie", [bundle["id"]])[0], "pas avant huit secondes")
        time.sleep(4.2)
        self.assertEqual(g.ask("do", "fall.untie", [bundle["id"]])[0::2], (True, ""))

    def back_again(self):
        """Le baluchon repris, tout est là, une seule fois, et l'or n'a jamais bougé."""
        page = self.page(self.p, lambda page: self.item in page["items"])
        self.assertEqual((page["items"][self.item], page["gold"]), (1, self.gold))

    def test_mourir_loin_puis_revenir(self):
        """Tomber dans une autre région : un autre serveur pourrait tenir le refuge, on y est conduit par le Royaume."""
        p = self.p
        self.assertIsNone(p.travel("road_silence"))
        door = next(d for d in p.game.at["doors"] if d["id"] == "road_silence")
        x, y = self.lie_down(door["x"], door["y"])
        self.give_up()
        p.follow()
        self.assertEqual(p.game.at["region"], "orea")
        self.rig.until(lambda: p.game.pump() or p.game.state and p.game.state["hp"])
        page = self.page(p, lambda page: page["city"] is not None)
        self.assertEqual((page["items"], page["gold"], page["refuge"]), ({}, self.gold, "orea_quay"), "l'or reste, le reste attend sur place")
        bundle, = self.waiting("silent_city")
        self.assertEqual((bundle["zone"], bundle["goods"]), ("silent_city", {self.item: 1}))
        self.assertLess(math.hypot(bundle["spot"][0] - x, bundle["spot"][1] - y), 1)
        self.assertIsNone(p.travel("road_silence"))
        self.untie(bundle)
        self.back_again()
        self.assertEqual(self.waiting("silent_city"), [])

    def test_tomber_pres_de_son_refuge(self):
        """Tomber dans la région de son refuge : le même serveur y remet debout, avec un autre corps."""
        p = self.p
        self.assertIsNone(p.travel("road_halmyre"))
        g, body = p.game, p.game.at["id"]
        g.walk_to(95, 0, 4)
        self.lie_down(95, 0, 1000)
        self.give_up()
        self.rig.until(lambda: g.pump() or g.at["id"] != body)
        self.assertIsNone(g.out)
        self.rig.until(lambda: g.pump() or g.state["hp"] and math.hypot(g.state["x"], g.state["y"]) < 3)
        self.assertEqual((self.page(p, lambda page: page["items"] == {})["refuge"], len(self.waiting("halmyre_gate"))), ("halmyre", 1))

    def test_quitter_a_terre(self):
        """Fermer son jeu une fois tombé n'évite rien : le baluchon reste là-bas, et l'on reprend au refuge."""
        p = self.p
        self.assertIsNone(p.travel("road_silence"))
        door = next(d for d in p.game.at["doors"] if d["id"] == "road_silence")
        self.lie_down(door["x"], door["y"])
        p.send("leave")
        self.assertEqual(p.hear("closed")["why"], "bye")
        p.game.close()
        time.sleep(1.2)
        self.rig.until(lambda: self.around() == 0)
        p.back(self.rig).enter()
        self.assertEqual((p.game.at["region"], len(self.waiting("silent_city"))), ("orea", 1))
        self.assertEqual(self.page(p, lambda page: page["city"] is not None)["items"], {})


class Titans(Whole):
    """Deux villes en marche se croisent : on passe de l'une à l'autre, d'un serveur à l'autre."""
    hands_in, zones = 14, {"z1": {"regions": LEFT}, "z2": {"regions": RIGHT}}

    def test_la_main_tendue(self):
        r, p = self.rig, self.join(1)
        opens = time.monotonic() + self.hands_in
        who = self.sheet(p)
        self.assertIsNone(p.travel("boat_ostrelle"))
        self.assertEqual((p.game.at["region"], self.host(p)), ("ostrelle", "z1"))
        no = p.travel("hand:cindre")
        self.assertLess(time.monotonic(), opens, "essai trop lent : la main était déjà tendue")
        self.assertEqual(no, "La main n’est pas tendue vers Cindre en ce moment.")
        r.until(lambda: p.travel("hand:cindre") is None)
        self.assertEqual((p.game.at["region"], self.host(p), self.sheet(p)), ("cindre", "z2", who))
        self.assertIsNone(p.travel("hand:ostrelle"), "le passage marche dans les deux sens")
        self.assertEqual(self.host(p), "z1")


class Crash(Whole):
    """Un programme meurt, se fige ou perd son fil. Personne n'est en double, et ce qui est payé l'est une fois."""
    zones, faulty = {"z1": {"cable": True}, "z2": {"cable": True}}, True

    def test_le_royaume_meurt(self):
        r, people = self.rig, [self.join(n) for n in (1, 2, 3)]
        before = [self.sheet(p) for p in people]
        keys = [[p.fire("bank.deposit", 1) for _ in range(12)] for p in people]
        self.kill("realm")
        # Le monde continue sans lui : on marche, on se bat. Seules les portes et la banque attendent.
        g = people[0].game
        tick = g.state["tick"]
        self.assertIn(people[0].game.ask("door", "lift_cindre")[2], ("Le passage est fermé un instant. Réessaie.",))
        g.fight(2)
        self.assertGreater(g.state["tick"], tick + 30)
        r.start("realm")
        for p in people:
            p.back(r)
        for p, mine, (who, kills) in zip(people, keys, before):
            self.assertEqual(p.answers(mine), [(True, None, "")] * 12)
            self.assertEqual(self.page(p, lambda page: page["bank"])["bank"], 12, "ni perdue ni faite deux fois")
            self.assertEqual(self.sheet(p)[0], who)
            self.assertGreaterEqual(self.sheet(p)[1], kills)
        self.opened()
        self.assertIsNone(people[1].travel("jetty"))

    def test_un_serveur_de_zone_meurt(self):
        r, p, q = self.rig, self.join(1, school="axe"), self.join(2, school="bow")
        p.game.fight(90, until=lambda g: self.sheet(p)[1] >= 2)
        had, sheets, old = self.page(p, lambda page: page["gold"] > GIFT or page["items"]), [self.sheet(x)[0] for x in (p, q)], self.host(p)
        self.kill(old)
        for x in (p, q):
            x.follow(40)
        self.assertNotIn(old, (self.host(p), self.host(q)))
        self.assertEqual([self.sheet(x)[0] for x in (p, q)], sheets)
        now = p.ask("me")[1]
        # Une bête de plus a pu tomber entre la page lue et la mort du serveur : rien ne manque, et rien n'a doublé.
        more = now["gold"] - had["gold"], sum(now["items"].values()) - sum(had["items"].values())
        self.assertTrue(all(now["items"].get(i, 0) >= n for i, n in had["items"].items()), "le butin est au grand livre, pas sur le serveur mort")
        self.assertTrue(0 <= min(more) and max(more) <= 3, f"{had} puis {now}")
        r.start(old)
        r.until(lambda: len(r.rows(old, "relié")) == 2)
        self.assertIsNone(p.travel("jetty"))

    def test_un_serveur_s_arrete_avec_du_monde(self):
        """Arrêté proprement en pleine chasse : chacun continue ailleurs tout de suite, avec ce qu'il vient de faire."""
        r, people = self.rig, [self.join(n) for n in (1, 2, 3, 4)]
        for p in people:
            p.game.fight(90, until=lambda g: self.sheet(p)[1] >= 1)
        sheets, old = [self.sheet(p) for p in people], self.host(people[0])
        moved = [p for p in people if self.host(p) == old]
        start = time.monotonic()
        self.assertEqual(r.stop(old), 0)
        for p in moved:
            p.follow(10)
        self.assertLess(time.monotonic() - start, 5, "personne n'attend la fin d'un bail")
        for p, (who, kills) in zip(people, sheets):
            self.assertNotEqual(self.host(p), old)
            self.assertEqual(self.sheet(p)[0], who)
            self.assertGreaterEqual(self.sheet(p)[1], kills)
        self.assertEqual([r.rows(old, "fin")[-1][k] for k in ("owed", "players")], [0, 0])

    def test_un_serveur_mort_puis_releve_aussitot(self):
        """Relancé tout de suite, il prouve que le précédent est mort : personne n'attend la fin du bail."""
        r, p = self.rig, self.join(1)
        who, old = self.sheet(p), self.host(p)
        # Un second programme du même nom ne démarre pas tant que le premier vit.
        twin = subprocess.run(list(map(str, r.how[old])), cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(twin.returncode, 1)
        self.assertIn("un autre serveur porte déjà ce nom", twin.stdout + twin.stderr)
        self.assertTrue(p.game.ask("fiche")[0])
        self.kill(old)
        start = time.monotonic()
        r.start(old)
        p.follow(20)
        self.assertLess(time.monotonic() - start, 4, "un bail dure six secondes")
        self.assertEqual(self.sheet(p)[0], who[0])
        r.until(lambda: self.around() == 1)

    def test_un_serveur_fige_se_reveille(self):
        """Figé plus longtemps que son bail, puis réveillé : il ne doit plus faire vivre personne."""
        r, p = self.rig, self.join(1)
        who, old = self.sheet(p), self.host(p)
        time.sleep(.5)
        pid, start = r.running[old].pid, time.monotonic()
        os.kill(pid, signal.SIGSTOP)
        try:
            p.follow(40)
            self.assertGreater(time.monotonic() - start, 5, "personne ne prend sa place avant la fin de son bail")
            self.assertNotEqual(self.host(p), old)
        finally:
            os.kill(pid, signal.SIGCONT)
        r.until(lambda: len(r.rows(old, "relié")) == 2)
        time.sleep(1)
        self.assertEqual(self.sheet(p), who)
        self.assertEqual(self.around(), 1)

    def test_un_serveur_perd_son_fil(self):
        """Il tourne encore mais n'entend plus personne : il se vide de lui-même avant que quiconque soit replacé ailleurs."""
        r, p = self.rig, self.join(1)
        who, old, g = self.sheet(p), self.host(p), p.game
        time.sleep(.5)
        r.cables[old].whole = False
        start = time.monotonic()
        while g.out is None:
            self.assertLess(time.monotonic() - start, 20)
            g.move(0, 0)
            g.pump()
            self.assertIsNone(p.take("seat"), "déjà replacé alors que son premier corps vit encore")
        left = time.monotonic() - start
        self.assertGreater(left, 4)
        p.follow(20)
        self.assertGreater(time.monotonic() - start, left)
        self.assertNotEqual(self.host(p), old)
        r.cables[old].whole = True
        r.until(lambda: len(r.rows(old, "relié")) == 2)
        self.assertEqual(self.sheet(p), who)

    def test_le_grand_livre_meurt(self):
        """Rien n'est encore gardé sur disque : l'économie repart de zéro. Mais la chasse continue, et chacun est présenté de nouveau."""
        r, p = self.rig, self.join(1)
        self.assertTrue(p.act("bank.deposit", 3)[0])
        self.kill("livre")
        key = p.fire("bank.deposit", 4)
        p.game.fight(3)
        self.assertIn("grand livre n’est pas relié", r.health())
        self.assertEqual(p.ask("me")[2], "Le grand livre ne répond pas. Réessaie.")
        r.start("livre")
        self.assertEqual(p.answers([key]), [(True, None, "")])
        page = self.page(p, lambda page: page["level"] == 20)
        self.assertEqual((page["bank"], page["city"] is not None), (4, True))
        self.assertIsNone(p.travel("jetty"))

    def test_deux_grands_livres(self):
        """Un second grand livre sur une autre machine : il ne prend jamais la banque à celui qui la tient, seulement quand il se tait."""
        r, p = self.rig, self.join(1)
        self.assertTrue(p.act("bank.deposit", 3)[0])
        r.add_ledger("livre2", "tests.server.till", apart=True, args=[self.level])
        r.start("livre2")
        r.until(lambda: r.rows("livre2", "renvoyé"))
        self.assertEqual((r.health(), p.ask("me")[1]["bank"]), ("ouvert", 3))
        self.kill("livre")
        start = time.monotonic()
        r.until(lambda: "grand livre n’est pas relié" in r.health())
        self.opened()
        self.assertGreater(time.monotonic() - start, 5, "le silence du premier doit durer plus qu'un bail")
        self.assertEqual(self.page(p, lambda page: page["level"] == 20)["bank"], 0, "sans sauvegarde, l'économie repart de zéro")
        self.assertTrue(p.act("bank.deposit", 5)[0])
        r.start("livre")
        r.until(lambda: r.rows("livre", "renvoyé"))
        time.sleep(1)
        self.assertEqual((r.health(), p.ask("me")[1]["bank"]), ("ouvert", 5), "le premier, revenu, attend son tour")

    def test_coupure_de_courant(self):
        """Tout meurt d'un coup. Sans sauvegarde, on recommence ; mais tout redémarre, et vite."""
        r, p = self.rig, self.join(1)
        for name in ("realm", "livre", *self.zones):
            self.kill(name)
        r.start(*self.zones, "livre", "realm")
        start = time.monotonic()
        self.opened()
        self.assertLess(time.monotonic() - start, 10, "personne n'attend un serveur déjà revenu")
        p.back(r)
        self.assertEqual(p.hear("refused", what="enter")["why"], "Ce personnage n’existe plus.")
        p.who = None
        p.enter()
        self.assertTrue(p.act("bank.deposit", 1)[0])
