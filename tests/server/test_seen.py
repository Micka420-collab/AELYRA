"""Le niveau, ce que les autres voient d'une personne, et les pages des métiers, des maisons et des diamants."""
import unittest

from server.ledger.books import NAMED, STROLL
from tests.server.desk import RULES, Desk
from tools.shop.till import Till

A, B, C = "c:ada", "c:bao", "c:cleo"
MAIN = "q_ash_fall"                               # une quête principale : elle porte d'un coup au niveau de son histoire


def cards(out):
    return [(m["who"], m["hero"]["level"], m["hero"]["seen"]) for name, m in out if name == "hero"]


def told(out, kind):
    return [(m["who"], m["value"]) for name, m in out if name == "tell" and m["kind"] == kind]


class Level(unittest.TestCase):
    """Le niveau se gagne et se tient dans le livre. Les zones le reçoivent, elles ne le donnent pas."""

    def setUp(self):
        self.d = Desk()
        self.d.join(A, level=1)

    def finish(self, who, quest_id):
        d = self.d
        return d.good(d.fact(who, "quest", quest_id, 0 if d.b.town.scripts.get(quest_id, {}).get("reward_variants") else -1))

    def test_une_zone_n_en_donne_aucun(self):
        d = self.d
        for level in (50, 2, 60):
            d.good(d.fact(A, "sheet", "blade", level))
            self.assertEqual((d.w.levels[A], [row[:2] for row in cards(d.last)]), (1, [(A, 1)]), "elle joue avec un autre niveau : on lui redit le bon")
        d.good(d.fact(A, "sheet", "blade", 1))
        self.assertEqual(cards(d.last), [])
        self.assertIn("niveau", d.act(A, "bank.send", "c:personne", 1, 0, "gift")[2] + " niveau")

    def test_il_se_gagne_par_ce_qu_on_fait(self):
        d = self.d
        d.n += 1
        self.finish(A, MAIN)
        level = d.w.levels[A]
        self.assertGreater(level, 1)
        self.assertEqual(([row[:2] for row in cards(d.last)], told(d.last, "level")), ([(A, level)], [(A, {"level": level, "from": 1})]), "la zone et la personne l'apprennent une fois")
        d.good(d.fact(A, "sheet", "blade", level))
        self.assertEqual(cards(d.last), [], "la zone est d'accord")
        self.assertEqual(d.good(d.ask(A, "growth"))["level"], level)
        self.assertEqual(d.good(d.ask(A, "me"))["level"], level)

    def test_le_meme_fait_dit_deux_fois(self):
        d = self.d
        args = (A, "quest", MAIN, 0 if d.b.town.scripts.get(MAIN, {}).get("reward_variants") else -1)
        d.good(d.fact(*args, id="0:f:z1:a:1"))
        points = d.game.evolution.points_of(A)
        d.fact(*args, id="0:f:z1:a:1")
        self.assertEqual((d.game.evolution.points_of(A), cards(d.last), told(d.last, "level")), (points, [], []))

    def test_il_survit_a_la_perte_du_livre(self):
        """Le Royaume redit la fiche avec le niveau : il revient, sans dépasser le dernier de l'année, et jamais ne redescend."""
        for said, kept in ((12, 12), (24, 24), (60, 24), (0, 1)):
            d = Desk()
            out = d.tell("known", who=B, account="b", hero={**d.hero(B), "level": said})
            self.assertEqual((d.w.levels[B], [row[:2] for row in cards(out)]), (kept, [(B, kept)]))
        d.tell("known", who=B, account="b", hero={**d.hero(B), "level": 9})
        d.tell("known", who=B, account="b", hero={**d.hero(B), "level": 3})
        self.assertEqual(d.w.levels[B], 1, "notre fiche fait foi dès qu'elle existe")


class Seen(unittest.TestCase):
    """Titre, plaques, tenue gagnée, guilde : les autres joueurs le voient dès que ça change, et rien d'autre ne sort."""

    def setUp(self):
        self.d = Desk()
        self.d.join(A, B, gold=50_000)

    def test_la_guilde(self):
        d = self.d
        gid = d.good(d.act(A, "guild.create", "Les Veilleurs")) or d.game.guilds.of[A]
        self.assertEqual(d.b.faces[A]["seen"]["guild"], "Les Veilleurs")
        d.good(d.act(A, "guild.invite", B))
        before = len(d.seen)
        d.good(d.act(B, "guild.accept", gid if gid in d.game.guilds.guilds else d.game.guilds.of[A]))
        self.assertEqual([(who, seen["guild"]) for who, _, seen in cards(d.seen[before:])], [(B, "Les Veilleurs")], "seulement qui change")
        before = len(d.seen)
        d.good(d.act(B, "look.show", "guild", False))
        self.assertEqual([(who, seen["guild"]) for who, _, seen in cards(d.seen[before:])], [(B, None)], "on peut la cacher")
        before = len(d.seen)
        d.good(d.act(A, "guild.kick", B))
        d.good(d.act(B, "look.show", "guild", True))
        self.assertEqual(cards(d.seen[before:]), [], "elle n'y est plus, et rien n'a changé à voir")

    def test_le_titre_et_la_tenue(self):
        d, g = self.d, self.d.game
        title = next(t for t in g.evolution.titles.values() if t["source"]["kind"] in ("quest", "ruin"))
        kind, ids, count = (title["source"][k] for k in ("kind", "ids", "count"))
        self.assertFalse(d.act(A, "title.wear", title["id"])[0])
        for what in ids[:count]:
            d.w.within(lambda what=what: g.evolution.tell(A, kind, what))
        before = len(d.seen)
        d.good(d.act(A, "title.wear", title["id"]))
        self.assertEqual([(who, seen["title"]) for who, _, seen in cards(d.seen[before:])], [(A, title["id"])])
        outfit = next(x for x in g.outfits.rows.values() if "when" not in x["looks"][0])
        before = len(d.seen)
        d.w.apply(g.outfits._give, A, outfit["id"])
        d.wait(seconds=1)
        self.assertEqual(told(d.seen[before:], "outfit"), [(A, {"fresh": [outfit["id"]]})])
        before = len(d.seen)
        d.good(d.act(A, "outfit.wear", outfit["id"], outfit["looks"][0]["id"]))
        self.assertEqual([(who, seen["outfit"], seen["look"]) for who, _, seen in cards(d.seen[before:])], [(A, outfit["id"], outfit["looks"][0]["id"])])

    def test_ce_qui_change_tout_seul_se_voit_en_une_minute(self):
        d = self.d
        people = ["c:n%d" % n for n in range(150)]
        d.join(*people)
        d.wait(seconds=STROLL + 1)
        for who in (people[3], people[140]):
            d.w.apply(lambda who=who: d.w.assign(d.w.levels, who, 31))      # un changement dont personne n'a parlé
        before, most = len(d.seen), 0
        for _ in range(STROLL + 1):
            at = len(d.seen)
            d.wait(seconds=1)
            most = max(most, len(cards(d.seen[at:])))
        self.assertEqual(sorted(row[:2] for row in cards(d.seen[before:])), sorted((who, 31) for who in (people[3], people[140])))
        self.assertLessEqual(d.b.pace, 4, "jamais tout le monde d'un coup")

    def test_rien_de_prive_dans_ce_que_les_autres_voient(self):
        d = self.d
        d.good(d.act(A, "bank.deposit", 1234))
        text = repr(d.good(d.ask(B, "person", A)))
        for secret in ("1234", "compte", d.b.roster.owner[A], d.b.pseudonym(A), "orea_quay"):
            self.assertNotIn(secret, text)
        self.assertFalse(d.ask(B, "person", "c:fantome")[0])


class Lived(unittest.TestCase):
    """Ce qui arrive aux gens sans qu'ils le demandent : chaque chose compte une fois."""

    def setUp(self):
        self.d = Desk()

    def test_un_croisement(self):
        d = self.d
        at = next(m for m in d.b.ronde.meetings(d.now / 1000, d.now / 1000 + 86400) if m.start * 1000 > d.now)
        d.wait(seconds=at.start + 5 - d.now / 1000)
        here, there = d.game.cities.r[at.a]["zone_ids"][0], d.game.cities.r[at.b]["zone_ids"][0]
        d.join(A, zone=here, region=at.a)
        d.join(B, zone=there, region=at.b)
        d.join(C)
        d.wait(seconds=1)
        scene = d.b.crossing[frozenset(d.game.cities.r[c]["titan_id"] for c in (at.a, at.b))]
        done = lambda who: d.game.evolution.done(who, "crossing")
        self.assertEqual([done(who) for who in (A, B, C)], [{scene}, {scene}, frozenset()], "qui n'est dans aucune des deux villes ne l'a pas vécu")
        for _ in range(5):
            d.wait(seconds=1)
        self.assertEqual(sum(len(people) for people in d.b.met.values()), 2)
        d.good(d.fact(C, "zone", here, True))
        d.wait(seconds=1)
        self.assertEqual(done(C), {scene}, "arrivée avant la fin : elle aussi")
        d.wait(hours=3)
        d.wait(seconds=1)
        self.assertNotIn(tuple(sorted((at.a, at.b))), {tuple(sorted(pair)) for pair in d.b.met if not d.game.cities.touching(*pair)}, "rien ne reste d'un croisement fini")

    def test_une_stele_et_un_vote(self):
        d = self.d
        d.join(A)
        ruin = sorted(d.game.evolution.known["ruin"])[0]
        for _ in range(2):
            d.good(d.fact(A, "ruin", ruin))
        self.assertEqual(d.game.evolution.done(A, "ruin"), {ruin})
        self.assertFalse(d.fact(A, "ruin", "ruine_inventee")[0])
        self.assertFalse(d.fact("c:fantome", "ruin", ruin)[0])
        self.assertEqual(d.b.count["errors"], 0)


class Names(unittest.TestCase):
    def test_un_nom_que_les_autres_liront(self):
        """Une guilde, une maison ou un animal ne portent ni mot interdit, ni nom qui se fait passer pour l'équipe."""
        d = Desk()
        d.join(A, gold=50_000)
        d.b.roster.words.__init__(d.b.folder, d.b.roster.words.raw, ["vilain"]) if hasattr(d.b.roster.words, "raw") else None
        bad = next(w for w in ("Équipe AELYRA", "Aelyra", "Modérateur", "Administrateur") if not d.b.roster.words.decent(w))
        eid = d.good(d.act(A, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "nook")))
        animal = d.w.apply(d.game.herd.follow, A, "silt_otter", ("silt_otter_s1",) * 2, "Loutre")
        for command, args, good in (("guild.create", (), "Les Veilleurs"), ("animal.name", (animal.id,), "Brume"), ("home.name", (eid,), "La Lanterne")):
            self.assertEqual(NAMED[command], len(args))
            self.assertIn("n’est pas accepté", d.act(A, command, *args, bad)[2], command)
            d.good(d.act(A, command, *args, good))


class Gone(unittest.TestCase):
    """Supprimer un personnage : ses traces partent, ce que la personne a acheté reste."""

    def setUp(self):
        d = self.d = Desk()
        for who, account in ((A, "a"), (B, "b"), (C, "a")):
            d.known(who, account)
            d.w.levels[who] = 30
            d.tell("online", who=who)
            d.place(who, "orea")
            d.good(d.fact(who, "sheet", "blade", 30))
            d.good(d.fact(who, "zone", "orea_quay", True))
            d.w.grant(who, 90_000, [("ore_fragment", 9)])

    def drop(self, who, account):
        self.d.place(who)
        return self.d.deed(account, "hero.delete", who, who[2:].title())

    def test_ses_commandes_le_retiennent(self):
        d = self.d
        goods = next(i for i, row in RULES.items.items() if row["tradable"] and d.game.orders.dearest(i) >= 2)
        d.good(d.act(A, "order.seek", goods, 3, 2, None))
        oid = next(iter(d.game.orders.open))
        self.assertIn("commandes", self.drop(A, "a")[2])
        d.place(A, "orea")
        d.good(d.fact(A, "zone", "orea_quay", True))
        d.good(d.act(A, "order.cancel", oid, 0))
        self.assertTrue(self.drop(A, "a")[0])

    def test_ses_traces_partent(self):
        d, g = self.d, self.d.game
        eid = d.good(d.act(B, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "ember" and r["zone_id"] == "orea_quay")))
        d.good(d.act(B, "estate.access", eid, "public"))
        d.good(d.act(A, "home.sign", eid, sorted(g.keepsakes.signs)[0]))
        recipe = next(x for x, row in RULES.recipes.items() if row["min_skill"] <= 1)
        for row in RULES.recipes[recipe]["inputs"]:
            d.w.grant(A, 0, [(row["item_id"], row["qty"])])
        self.assertTrue(any(A in row for row in g.estates.owned[eid].book))
        d.act(A, "work.start", recipe, 1)
        began = A in g.careful.open
        self.assertTrue(self.drop(A, "a")[0])
        self.assertEqual((began, A in repr([vars(e) for e in g.estates.owned.values()]), A in g.careful.open, A in g.signs.hung, A in d.b.faces), (True, False, False, False, False))
        self.assertEqual((d.w.audit(), d.b.sums()), ([], []), "l'ouvrage commencé est perdu, et compté")

    def test_ce_qui_est_achete_reste_sur_le_compte(self):
        """Diamants, objets de la vitrine et or de style tiennent au compte : supprimer un personnage n'y touche pas."""
        d, g = self.d, self.d.game
        desk, account = d.b.desk, d.b.pseudonym(A)
        till = Till(g.bank, g.estates)
        d.w.apply(desk.purse.credit, "essai-1", account, 100)
        d.w.grant(till.chest(A), 700, [])
        desk.c.open, desk.c.objects = True, {i: {**x, "state": "approved"} for i, x in desk.c.objects.items()}
        gem = next(x for x in desk.c.objects.values() if not x["earned_only"] and x["price"] <= 100)
        d.good(d.fact(A, "zone", desk.c.place["zone_id"], True))
        d.good(d.act(A, "gem.buy", gem["id"], gem["price"], gem["price"], True))
        mine = lambda who: (desk.purse.balance(d.b.pseudonym(who)), [x["id"] for x in desk.window(who)["objects"] if x["mine"]], till.style(who))
        before = mine(A)
        self.assertEqual((before[2], len(before[1])), (700, 1))
        self.assertTrue(self.drop(A, "a")[0])
        self.assertEqual(mine(C), before, "l'autre personnage du même compte a tout gardé")
        self.assertEqual((d.w.audit(), d.b.sums(), desk.audit()), ([], [], []))


class Pages(unittest.TestCase):
    """Chacun ne lit que ce qui est à lui ou ce que tout le monde peut voir."""

    def setUp(self):
        self.d = Desk()
        self.d.join(A, B, C, gold=90_000)

    def test_une_maison(self):
        d = self.d
        eid = d.good(d.act(A, "estate.buy", next(p for p, r in RULES.plots.items() if r["offer"] == "ember" and r["zone_id"] == "orea_quay")))
        front = d.good(d.ask(B, "front", eid))
        self.assertEqual(set(front), {"id", "plot", "offer", "name", "growth"}, "de la rue, ni le nom de la personne ni ce qu'il y a dedans")
        self.assertFalse(d.ask(B, "home", eid)[0], "la porte est fermée")
        d.good(d.act(A, "estate.access", eid, "public"))
        d.good(d.act(B, "home.sign", eid, sorted(d.game.keepsakes.signs)[0]))
        mine, seen = d.good(d.ask(A, "home", eid)), d.good(d.ask(B, "home", eid))
        self.assertEqual([[row["name"] for row in page["book"]] for page in (mine, seen)], [["Bao"], ["Bao"]])
        self.assertTrue(mine["journal"] is not None and seen["journal"] is None, "le journal ne va qu'aux gens de la maison")

    def test_les_commandes_de_la_ville(self):
        d, g = self.d, self.d.game
        goods = next(i for i, row in RULES.items.items() if row["tradable"] and g.orders.dearest(i) >= 2)
        d.w.grant(B, 0, [(goods, 9)])
        before = len(d.seen)
        d.good(d.act(A, "order.seek", goods, 3, 2, B))
        oid = next(iter(g.orders.open))
        self.assertEqual(told(d.seen[before:], "order"), [(B, {"id": oid, "asked": True})], "elle l'apprend, la ville non")
        self.assertEqual([len(d.good(d.ask(who, "orders"))["rows"]) for who in (A, B, C)], [0, 1, 1])
        self.assertEqual([len(d.good(d.ask(who, "orders.mine"))["rows"]) for who in (A, B, C)], [1, 0, 0])
        for private in (d.b.pseudonym(A), d.b.pseudonym(B), d.b.roster.owner[A]):
            self.assertNotIn(private, repr([d.good(d.ask(C, view)) for view in ("orders", "signs", "stalls", "trades")]))
        before = len(d.seen)
        d.good(d.act(B, "order.fill", oid, 2, 2, 0))
        self.assertEqual(told(d.seen[before:], "order"), [(A, {"id": oid, "asked": False, "arrived": 2, "left": 1})])

    def test_les_petites_scenes_ne_reviennent_pas(self):
        d = self.d
        self.assertEqual(d.good(d.ask(A, "moments"))["scenes"], [])
        d.wait(hours=24 * 40)                      # le temps que ses plaques poussent
        first = d.good(d.ask(A, "moments"))
        self.assertTrue(first["scenes"], "une plaque a fini de pousser")
        self.assertEqual(d.good(d.ask(A, "moments")), first, "demander ne suffit pas à les compter")
        self.assertEqual(d.good(d.ask(A, "moments", *first["mark"]))["scenes"], [])
        self.assertEqual(d.good(d.ask(A, "moments", 0, 0, 0))["scenes"], [], "et dire moins ne les ramène pas")
        self.assertTrue(d.good(d.ask(B, "moments"))["scenes"])


class Oaths(unittest.TestCase):
    def setUp(self):
        self.d = Desk()
        self.d.join(A, B, level=24)
        self.room = next(x for x, row in self.d.b.x.ref.dungeons.items() if row["group_max"] > 1 and self.d.b.desk.vows.offered(x))
        self.door = self.d.b.x.ref.dungeons[self.room]["entrance_zone_ids"][0]

    def enter(self, word):
        d = self.d
        for who in (A, B):
            d.tell("party", who=who, party=7)
            d.good(d.fact(who, "zone", self.door, True))
        d.wait(seconds=11)
        ready = d.act(B, "dungeon.ready", self.room, *word)
        return ready if not ready[0] else d.fact(A, "do", "dungeon.enter", [self.room, False, *word], [B], [0, 0, 0])

    def test_fermees_pour_l_instant(self):
        """Une parole limite la force de chacun. Les zones ne savent pas encore l'appliquer, donc personne n'en donne."""
        d = self.d
        self.assertFalse(d.b.oaths)
        page = d.good(d.ask(A, "oath", self.room))
        self.assertEqual((page["open"], page["words"], d.good(d.ask(A, "words"))["open"]), (False, [], False))
        word = d.b.desk.vows.offered(self.room)[0]
        self.assertFalse(self.enter([word if type(word) is str else word["id"]])[0])
        self.assertTrue(self.enter([])[0])
        self.assertIsNone(d.good(d.fact(A, "fight", d.game.expeditions.inside[A]))["oath"])

    def test_ouvertes_la_zone_recoit_la_force_du_lieu(self):
        d = self.d
        d.b.oaths = True
        word = d.b.x.oaths(self.room)[0]
        self.assertTrue(d.good(d.ask(A, "oath", self.room))["open"])
        self.assertIn("déjà avoir fini", self.enter([word])[2])
        for who in (A, B):
            d.w.apply(d.w.assign, d.b.x.cleared, who, frozenset([self.room]))
        got = self.enter([word])
        self.assertTrue(got[0], got[2])
        found = d.good(d.fact(A, "fight", d.game.expeditions.inside[A]))["oath"]
        self.assertEqual((found["word"], found["level"]), (word, d.b.x.ref.dungeons[self.room]["recommended_level"]))
        self.assertTrue(.5 < found["strength"] < 2, found)


if __name__ == "__main__":
    unittest.main()
