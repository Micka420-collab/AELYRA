"""Les vrais programmes ensemble, un mauvais jour : on en tue un en pleine partie, puis on compte.

Royaume, grand livre et serveurs de zone tournent pour de vrai sur cette machine. Les joueurs sont simulés, et l'hôte de zone est
celui du banc d'essai, sans Unreal. Les délais sont raccourcis : un bail dure six secondes au lieu d'une minute.
Rien n'est construit ici : voir server/README.md.
"""
import os
import signal
import time
import unittest

from tests.server.rig import BIN, PLAY, ZONE, Game, Rig
from tests.server.till import GIFT

SHORT = tuple(('"%s": %d' % (name, usual), '"%s": %d' % (name, here)) for name, usual, here in (
    ("lease", 60000, 6000), ("zone_silence", 15000, 3000), ("lease_margin", 5000, 500), ("linger", 10000, 1500), ("linger_fight", 30000, 3000)))
MISSING = [str(p) for p in (BIN / "aelyra-realmd", ZONE) if not p.exists()]
LEFT, RIGHT = ("orea", "furrow", "lauze", "silence", "ostrelle", "vesperine"), ("halmyre", "cindre", "aumelin", "dungeon")


@unittest.skipIf(MISSING, "à construire d'abord, voir server/README.md : " + ", ".join(MISSING))
class Whole(unittest.TestCase):
    change, hands_in, zones = SHORT, None, {"z1": {}, "z2": {}}

    def setUp(self):
        self.people, self.dead = [], set()
        self.rig = r = Rig(change=self.change, hands_in=self.hands_in)
        self.addCleanup(r.close)
        r.add_ledger(program="tests.server.till")
        for name, how in self.zones.items():
            r.add_zone(name, **{"level": 20, "beasts": 90, **how})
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
        class_id, voie, level, kills = p.game.ask("fiche")[1]
        return (class_id, voie, level), int(kills)

    def tearDown(self):
        """Chacun s'en va, tout s'arrête proprement, puis on compte : rien de dû, rien de compté deux fois, aucun défaut."""
        r = self.rig
        for p in self.people:
            p.close()
        time.sleep(1.2)                              # les mesures du Royaume se refont chaque seconde
        r.until(lambda: self.around() == 0)
        ledgers = [name for name in r.running if name != "realm" and name not in self.zones]
        codes = {name: r.stop(name) for name in (*(z for z in self.zones if z in r.running), *ledgers, "realm")}
        self.assertEqual(codes, dict.fromkeys(codes, 0))
        ends, books = [row for z in self.zones for row in r.rows(z, "fin")], r.rows(ledgers[-1], "mesure")[-1]
        self.assertEqual([row["text"] for z in self.zones for row in r.rows(z, "défaut")], [])
        self.assertEqual([(e["owed"], e["players"]) for e in ends], [(0, 0)] * len(ends))
        self.assertEqual(([r.rows(name, "fin")[-1]["audit"] for name in ledgers], books["errors"]), ([[]] * len(ledgers), 0))
        if not self.dead - {"realm"}:                # un programme tué n'a pas rendu ses comptes
            self.assertEqual(sum(e["facts"] for e in ends), books["facts"], "chaque fait compte une fois")


class Day(Whole):
    """Une journée ordinaire."""

    def test_une_partie_entiere(self):
        p = self.join(1, class_id="axe")
        g = p.game
        self.assertEqual(g.at["region"], "orea")
        g.fight(40, until=lambda g: self.sheet(p)[1] >= 2)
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
        p.back(self.rig).enter(class_id="staff")     # le dossier gardé l'emporte sur ce que le client prétend
        self.assertEqual((p.game.at["region"], self.sheet(p)[0]), ("orea", who))
        self.assertGreaterEqual(self.sheet(p)[1], last[1])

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
        for command, *args in (("dungeon.enter", "dg_memory_gallery", False), ("tide.reach", "x"), ("world.grant", "c:p1", 5), ("bank.keep", "c:p1"), ("", )):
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


class Deep(Whole):
    """Un donjon à quatre, de l'accord de chacun au dernier butin."""
    zones = {"z1": {"level": 60, "beasts": 0}}
    ROOM = "dg_underways"                            # s'ouvre aussi depuis le quai

    def enter(self, p):
        return p.game.ask("do", "dungeon.enter", [self.ROOM, False])

    def test_un_donjon_a_quatre(self):
        r, team = self.rig, {"c:p%d" % n: self.join(n, class_id=c) for n, c in ((1, "axe"), (2, "blade"), (3, "bow"), (4, "staff"))}
        lead, *others = team.values()
        for who in list(team)[1:]:
            lead.party("invite", who)
            team[who].hear("invited", who="c:p1")
            team[who].party("accept", "c:p1")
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
                p.send("ping", t=0)                  # un jeu ouvert parle aussi au Royaume, même en plein combat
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
    zones = {"z1": {"cable": True}, "z2": {"cable": True}}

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
        r, p, q = self.rig, self.join(1, class_id="axe"), self.join(2, class_id="bow")
        p.game.fight(40, until=lambda g: self.sheet(p)[1] >= 2)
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
        self.assertIn("grand livre false", r.health())
        self.assertEqual(p.ask("me")[2], "Le grand livre ne répond pas. Réessaie.")
        r.start("livre")
        self.assertEqual(p.answers([key]), [(True, None, "")])
        page = self.page(p, lambda page: page["level"] == 20)
        self.assertEqual((page["bank"], page["city"] is not None), (4, True))
        self.assertIsNone(p.travel("jetty"))

    def test_deux_grands_livres(self):
        r, p = self.rig, self.join(1)
        self.assertTrue(p.act("bank.deposit", 3)[0])
        r.add_ledger("livre2", "tests.server.till")
        r.start("livre2")
        self.assertIn("plus récent", r.until(lambda: r.rows("livre", "renvoyé"))[-1]["why"])
        self.opened()
        self.assertEqual(p.ask("me")[1]["bank"], 0, "une seule banque, la dernière ouverte")
        self.assertTrue(p.act("bank.deposit", 5)[0])
        self.kill("livre2")
        r.until(lambda: "grand livre false" in r.health())
        time.sleep(2)
        self.assertIn("grand livre false", r.health(), "le vieux ne reprend pas la banque quand le bon tombe")
        r.start("livre2")
        self.opened()
        self.assertTrue(p.act("bank.deposit", 1)[0])

    def test_coupure_de_courant(self):
        """Tout meurt d'un coup. Sans sauvegarde, on recommence ; mais tout redémarre, et vite."""
        r, p = self.rig, self.join(1)
        for name in ("realm", "livre", *self.zones):
            self.kill(name)
        r.start(*self.zones, "livre", "realm")
        start = time.monotonic()
        self.opened()
        self.assertLess(time.monotonic() - start, 10, "personne n'attend un serveur déjà revenu")
        p.back(r).enter()
        self.assertTrue(p.act("bank.deposit", 1)[0])
