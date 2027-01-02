"""La maison se souvient : preuves, exposition, livre d'or, encoches, façade et journal."""
import copy
import json
from random import Random
import unittest

from tests.estate.test_estate import A, B, C, RULES
from tests.estate.test_rarity import REF, Rare
from tools.combat.bots import make
from tools.estate import check
from tools.estate.game import COMMANDS
from tools.estate.housing import angle
from tools.estate.keepsakes import CLOSED, carry, fits
from tools.estate.world import Refused, Rules

DATA = RULES.raw["keepsakes"]
MAP = DATA["map_proof"]
SAGE, NOOK, MIST, PEN = "plot_orea_quay_house_02", "plot_orea_refuge_house_01", "plot_orea_quay_house_03", "plot_orea_heights_pen_01"
GUILD_HOUSE, GUILD_HQ = "plot_orea_refuge_guild_house_01", "plot_orea_refuge_guild_hq_01"
SIGNS = [s["id"] for s in DATA["guestbook"]["signs"]]
BOSS, OTHER_BOSS = "forget_watcher", "faceless_archivist"
ZONES = ("amber_paths", "seed_fold", "ash_ravine", "memory_gallery", "star_ridge", "lauze_valley", "titan_furrow", "orea_heights", "orea_refuge", "orea_quay")
SUPPORTS = DATA["supports"]


class Home(Rare):
    def setUp(self):
        super().setUp()
        self.k = self.g.keepsakes

    def photo(self):
        return super().photo() + (repr(sorted((who, sorted(rows.items())) for who, rows in self.k.noted.items())),)

    def house(self, who=A, plot=SAGE, access=None):
        eid = self.do(who, "estate.buy", plot)
        if access:
            self.do(who, "estate.access", eid, access)
        return eid

    def at(self, eid):
        return self.g.estates.owned[eid]

    def walk(self, who=A, zones=ZONES):
        """Passe par ces zones et finit en ville. Rend les preuves gagnées."""
        for zone in zones:
            self.g.truces.enter(who, zone)
            self.w.advance(1)
        return ["zone:" + z for z in zones]

    def win(self, enc, boss, *party):
        return self.w.apply(self.g.guilds.record_victory, enc, boss, list(party), 300)

    def rows(self, eid, room="main"):
        return [row[:3] for row in self.at(eid).shown.get(room, ())]

    def closed(self, who, eid):
        with self.assertRaises(Refused) as caught:
            self.k.showcase(who, eid)
        self.assertEqual(str(caught.exception), CLOSED)


class ProofTest(Home):
    def test_a_first_visit_is_noted_once(self):
        self.assertEqual(self.k.proofs(A), [])
        self.w.advance(5)
        self.g.truces.enter(A, "amber_paths")
        self.w.advance(5)
        self.g.truces.enter(A, "seed_fold")
        self.g.truces.enter(A, "amber_paths")
        self.assertEqual(self.k.facts(A), {"zone:amber_paths": 5.0, "zone:seed_fold": 10.0})
        self.assertEqual(self.k.proofs(B), [])
        before = self.photo()
        with self.assertRaises(Refused):
            self.g.truces.enter(A, "suture_border")        # entrée non confirmée : pas entrée
        self.assertEqual(self.photo(), before)

    def test_a_failed_arrival_notes_nothing(self):
        before = self.photo()

        def broken(who, zone):
            raise OSError("panne")
        self.g.truces.moved = lambda who, zone: (self.g._crossed(who, zone), broken(who, zone))
        with self.assertRaises(OSError):
            self.g.truces.enter(A, "amber_paths")
        self.assertEqual((self.photo(), self.k.proofs(A)), (before, []))

    def clear(self, rid):
        while self.x.runs[rid].over is None:
            fight = self.w.apply(self.x.begin, rid)
            for u in fight.units.values():
                if u.kind == "creature":
                    u.hp, u.alive = 0, False
            self.w.apply(self.x.settle, rid)

    def test_a_dungeon_counts_but_not_its_story_mode(self):
        self.x.sheet = lambda who: make(REF, "axe", 14, "legendary")
        for who in (A, B):
            self.g.truces.enter(who, "silent_city")
        self.x.failures[(B, "dg_absent_house")] = 2
        self.clear(self.do(B, "dungeon.enter", "dg_absent_house", True))
        self.assertEqual((self.x.recited[B], self.k.proofs(B)), ({"dg_absent_house"}, ["zone:silent_city"]))
        self.clear(self.do(A, "dungeon.enter", "dg_absent_house", False))
        self.assertEqual(self.k.proofs(A), ["dungeon:dg_absent_house", "zone:silent_city"])

    def test_a_guild_victory_belongs_to_those_who_were_there(self):
        gid = self.guild(B)
        self.assertEqual(self.win("r1", BOSS, A, B, C), gid)
        self.win("r2", OTHER_BOSS, A, B)
        both = ["boss:" + OTHER_BOSS, "boss:" + BOSS]
        self.assertEqual([self.k.proofs(who) for who in (A, B, C)], [both, both, both[1:]])
        self.do(B, "guild.leave")
        self.assertEqual(self.k.proofs(B), both)
        at = self.k.facts(C)["boss:" + BOSS]
        self.w.advance(200)
        self.do(A, "guild.withdraw", 500)
        self.do(A, "guild.disband")                        # les relevés disparaissent, pas les souvenirs
        self.assertEqual([self.k.proofs(who) for who in (A, B, C)], [both, both, both[1:]])
        self.assertEqual(self.k.facts(C)["boss:" + BOSS], at)

    def test_every_victory_counts_for_those_who_were_there(self):
        """Le relevé de la guilde ne garde que le premier groupe ; qui gagne plus tard a aussi sa preuve, à son heure."""
        gid = self.guild(B, C)
        self.assertEqual(self.win("r1", BOSS, A, C), gid)
        self.w.advance(5)
        self.assertEqual(self.win("r2", BOSS, A, B), gid)
        row = self.g.guilds.guilds[gid].victories[BOSS]
        self.assertEqual((row["count"], row["party"]), (2, (A, C)))
        proof = "boss:" + BOSS
        self.assertEqual([self.k.facts(who) for who in (A, B, C)], [{proof: 0.0}, {proof: 5.0}, {proof: 0.0}])
        self.do(B, "home.show", self.house(B), "main", [["wall", 0, proof]])
        self.assertIsNone(self.win("r3", OTHER_BOSS, B, "c:dan", "c:eve"), "sans majorité, aucune guilde n’a gagné")
        self.assertNotIn("boss:" + OTHER_BOSS, self.k.proofs(B))

    def test_a_species_stays_known_after_the_animal_has_gone(self):
        a = self.animal(A, "fold_hare")
        self.assertEqual(self.k.proofs(A), ["family:fold_hare"])
        self.w.advance(3)
        self.do(B, "market.buy", self.do(A, "market.sell_animal", a.id, 50), 50)
        self.assertEqual((self.k.facts(A), self.k.facts(B)), ({"family:fold_hare": 0.0}, {"family:fold_hare": 3.0}))
        self.do(B, "animal.release", a.id)
        self.assertEqual(self.k.proofs(B), ["family:fold_hare"])
        self.guild()
        self.animal("g:" + self.g.guilds.of[A], "caravan_beast")
        self.assertEqual(self.k.proofs(A), ["family:fold_hare"])
        self.assertEqual(set(self.k.noted), {A, B})

    def test_trails_and_unique_mounts(self):
        uid, tr = "unique_old_tide", self.g.trails
        self.w.now = (RULES.uniques[uid]["open_day"] - 1) * 24.0
        self.w.apply(tr.announce, uid)
        for zone in RULES.uniques[uid]["trail_zone_ids"]:
            self.w.apply(tr.follow, A, uid, zone)
            self.w.advance(6)
        self.w.advance(RULES.rarities["rules"]["trail_h"])
        self.assertEqual(self.k.proofs(A), ["trail:" + uid])
        self.w.apply(tr.draw, uid)
        self.do(A, "trail.claim", uid)
        self.assertEqual(self.k.proofs(A), ["family:" + RULES.uniques[uid]["family"], "trail:" + uid, "unique:" + uid])
        self.assertEqual(self.k.proofs(B), [])

    def test_a_reference_out_of_the_data_is_never_given(self):
        self.g.truces.enter(A, "amber_paths")
        self.x.cleared[A] = frozenset({"dg_disparu", "dg_underways"})
        self.k.noted[A].update({"zone:nulle_part": 1.0, "family:licorne": 1.0, "boss:fantome": 1.0, "secret:x": 1.0, "zone": 1.0})                    # des données qui ont changé depuis
        gid = self.guild()
        self.g.guilds.guilds[gid].victories["fantome"] = {"first": 1.0, "party": (A,), "count": 1, "best_s": 9}
        self.assertEqual(self.k.proofs(A), ["dungeon:dg_underways", "zone:amber_paths"])
        self.g.truces.enter(A, "orea_quay")
        hall = self.house(plot=GUILD_HOUSE)
        for ghost in ("boss:fantome", "zone:nulle_part", "zone", "secret:x"):
            self.no(A, "home.show", hall, "main", [["wall", 0, ghost]], text="pas à toi")

    def test_no_request_creates_a_proof(self):
        """Seul le serveur constate : les commandes de la maison laissent les preuves de tout le monde telles quelles."""
        self.walk()
        self.guild(B)
        self.win("r1", BOSS, A)
        eid = self.house(access="public")
        before = [self.k.facts(who) for who in (A, B, C)]
        self.do(A, "home.show", eid, "main", [["wall", 0, "zone:amber_paths"], ["map", 0, MAP]])
        self.do(C, "home.sign", eid, SIGNS[0])
        self.do(A, "home.notch", eid)
        self.do(A, "home.name", eid, "Le Repos")
        self.do(A, "home.erase", eid, C)
        self.do(A, "estate.sell", eid)
        self.assertEqual([self.k.facts(who) for who in (A, B, C)], before)

    def test_memory_is_bounded_by_the_data(self):
        rng = Random(2)
        for _ in range(600):
            self.g.truces.enter(A, rng.choice(list(RULES.zones)), confirmed=True)
        self.assertLessEqual(len(self.k.noted[A]), len(RULES.zones))


class ShowTest(Home):
    def setUp(self):
        super().setUp()
        self.small = self.walk()
        self.gid = self.guild(B)
        self.win("r1", BOSS, A, B)
        self.win("r2", OTHER_BOSS, A, B)
        self.big = "boss:" + BOSS
        self.e = self.house()

    def test_the_sage_house_holds_what_was_promised(self):
        self.assertEqual(self.k.places(self.at(self.e), "main"), {"mantel": ("small", 3), "wall": ("large", 4), "map": ("map", 1)})
        self.assertEqual(DATA["fixtures"]["sage"]["main"]["doorframe"], 1)
        s = self.small
        rows = [["mantel", 0, s[0]], ["mantel", 2, s[1]], ["wall", 3, self.big], ["wall", 0, s[2]], ["map", 0, MAP]]
        self.do(A, "home.show", self.e, "main", rows)
        self.assertEqual(self.rows(self.e), [tuple(r) for r in rows])
        self.do(A, "home.show", self.e, "main", rows[:1])              # la liste remplace tout
        self.assertEqual(self.rows(self.e), [("mantel", 0, s[0])])
        self.do(A, "home.show", self.e, "main", [])
        self.assertEqual(self.at(self.e).shown, {})

    def test_even_the_free_nook_shows_something(self):
        nook = self.house(plot=NOOK)
        self.do(A, "home.show", nook, "main", [["wall", 0, self.big], ["wall", 1, self.small[0]], ["map", 0, MAP]])

    def test_refusals(self):
        s, e = self.small, self.e
        for rows, text in (([["mantel", 0, self.big]], "tient pas"), ([["mantel", 3, s[0]]], "cet endroit"), ([["wall", -1, s[0]]], "cet endroit"), ([["toit", 0, s[0]]], "cet endroit"),
                           ([["doorframe", 0, s[0]]], "cet endroit"), ([[0, 0, s[0]]], "cet endroit"), ([["wall", 0, s[0]], ["wall", 0, s[1]]], "même place"), ([["wall", 0, s[0]], ["wall", 1, s[0]]], "déjà exposé"),
                           ([["wall", 0, "zone:halmyre"]], "pas à toi"), ([["wall", 0, "dungeon:dg_underways"]], "pas à toi"), ([["wall", 0, "boss:inconnu"]], "pas à toi"), ([["wall", 0, "x"]], "pas à toi"),
                           ([["map", 0, s[0]]], "tient pas"), ([["wall", 0, MAP]], "tient pas"), ([["mantel", 0, MAP]], "tient pas"),
                           (["wall"], "illisible"), ([[]], "illisible"), ([["wall", 0]], "illisible"), ([["wall", 0, s[0], 1]], "illisible"), ([[0.0, 0, s[0]]], "illisible"), ([["wall", 0.0, s[0]]], "illisible"),
                           ([["wall", float("nan"), s[0]]], "illisible"), ([[float("inf"), 0, s[0]]], "illisible"), ([["wall", 0, 5]], "illisible"), ([["wall", "0", s[0]]], "illisible"),
                           ([["wall", True, s[0]]], "mal formée"), ([[True, 0, s[0]]], "mal formée"), ([[["wall"], 0, s[0]]], "mal formée"), ([["wall", None, s[0]]], "mal formée"), ([["wall", 10 ** 30, s[0]]], "mal formée")):
            self.no(A, "home.show", e, "main", rows, text=text)
            self.no(A, "home.show", e, "main", [["wall", 3, s[4]], *rows])         # une seule mauvaise ligne refuse tout
        self.no(A, "home.show", e, "loft", [], text="construite")
        self.no(A, "home.show", "e999", "main", [], text="inconnu")
        self.no(B, "home.show", e, "main", [], text="droit")
        pen = self.house(plot=PEN)
        for command, args in (("home.show", ("main", [])), ("home.name", ("Le Repos",)), ("home.erase", (B,))):
            self.no(A, command, pen, *args, text="enclos")

    def test_booleans_never_pass_for_ranks_inside_either(self):
        self.give(A, "trophy_plinth")
        self.do(A, "estate.furnish", self.e, "main", [["trophy_plinth", 0, 0, 0]])
        for row in ((False, 0, self.small[0]), (0, False, self.small[0])):
            with self.assertRaises(Refused):
                self.w.apply(self.k.show, A, self.e, "main", [row])

    def test_a_bad_request_is_refused_before_any_proof_is_read(self):
        """Un refus n'est pas compté dans les demandes du jour : il doit rester bon marché."""
        def read(who):
            raise AssertionError("les preuves ne devaient pas être lues")
        self.k.facts = read
        for rows, text in ((["x"], "illisible"), ([["wall", 0]], "illisible"), ([["toit", 0, self.small[0]]], "cet endroit"), ([["wall", 9, self.small[0]]], "cet endroit"),
                           ([["wall", 0, self.small[0]], ["wall", 0, self.small[1]]], "même place"), ([["wall", 0, self.small[0]], "x"], "illisible")):
            self.no(A, "home.show", self.e, "main", rows, text=text)
        self.do(A, "home.show", self.e, "main", [])            # tout décrocher ne demande aucune preuve

    def test_proofs_never_walk_through_other_peoples_records(self):
        class Sealed(dict):
            def _walk(self, *_):
                raise AssertionError("parcours de toutes les lignes")
            __iter__ = keys = values = items = _walk
        want, uid = self.k.proofs(A), "unique_old_tide"
        self.g.guilds.guilds = Sealed(self.g.guilds.guilds)
        self.g.trails.entrants[uid] = Sealed({A: A, B: B})
        self.assertEqual(self.k.proofs(A), sorted([*want, "trail:" + uid]))
        self.assertNotIn("trail:" + uid, self.k.proofs(C))
        self.do(A, "home.show", self.e, "main", [["wall", 0, self.big], ["wall", 1, "trail:" + uid]])
        with self.assertRaises(Refused):
            self.do(A, "home.show", self.e, "main", [["wall", 0, "x"]])

    def test_furniture_carries_what_it_can(self):
        self.give(A, "trophy_plinth", "salt_bookcase", "table_coral", "astral_chair")
        self.do(A, "estate.furnish", self.e, "main", [["astral_chair", 3, 3, 0], ["trophy_plinth", 0, 0, 0], ["salt_bookcase", -3, 3, 0], ["table_coral", -3, 0, 0]])
        s = self.small
        rows = [[1, 0, self.big], *([2, i, s[i]] for i in range(4)), [3, 0, s[4]], [3, 1, s[5]]]
        self.do(A, "home.show", self.e, "main", rows)
        for bad in ([0, 0, s[6]], [1, 1, s[6]], [2, 4, s[6]], [3, 2, s[6]], [4, 0, s[6]], [-1, 0, s[6]], [2, 0, self.big], [3, 0, "boss:" + OTHER_BOSS]):
            self.no(A, "home.show", self.e, "main", [bad])

    def test_a_proof_hangs_once_per_house(self):
        self.do(A, "estate.room", self.e, "loft")
        self.give(A, "trophy_plinth")
        self.do(A, "estate.furnish", self.e, "loft", [["trophy_plinth", 0, 1, 0]])
        self.do(A, "home.show", self.e, "main", [["wall", 0, self.big]])
        self.no(A, "home.show", self.e, "loft", [[0, 0, self.big]], text="déjà exposé")
        self.do(A, "home.show", self.e, "main", [["wall", 1, self.big]])           # la déplacer dans sa pièce reste permis
        self.do(A, "home.show", self.e, "main", [])
        self.do(A, "home.show", self.e, "loft", [[0, 0, self.big]])
        nook = self.house(plot=NOOK)
        self.do(A, "home.show", nook, "main", [["wall", 0, self.big]])             # une autre maison, un autre mur

    def test_selling_clears_the_walls_not_the_memories(self):
        proofs = self.k.proofs(A)
        self.do(A, "home.show", self.e, "main", [["wall", 0, self.big]])
        self.do(A, "home.name", self.e, "Le Repos")
        self.do(A, "estate.sell", self.e)
        self.assertEqual(self.k.proofs(A), proofs)
        again = self.house()
        e = self.at(again)
        self.assertEqual((e.name, e.shown, e.book, e.notches, [m[0] for m in e.journal]), (None, {}, (), (), ["settled"]))

    def test_moving_furniture_keeps_what_it_carries(self):
        self.give(A, ("trophy_plinth", 3), ("salt_bookcase", 1))
        plinth = lambda x: ["trophy_plinth", x, 1, 0]
        case, s = ["salt_bookcase", 0, 3, 0], self.small
        furnish = lambda *rows: self.do(A, "estate.furnish", self.e, "main", list(rows))
        furnish(plinth(-2), case, plinth(2))
        self.do(A, "home.show", self.e, "main", [["wall", 0, s[0]], [0, 0, self.big], [1, 3, s[1]], [2, 0, "boss:" + OTHER_BOSS]])
        self.assertIsNone(furnish(plinth(2), case, plinth(0)), "la réponse de la demande ne change pas")
        # Le socle de droite n'a pas bougé : il garde le sien. L'autre, déplacé, reprend ce que portait l'ancien.
        self.assertEqual(self.rows(self.e), [("wall", 0, s[0]), (2, 0, self.big), (1, 3, s[1]), (0, 0, "boss:" + OTHER_BOSS)])
        furnish(plinth(2), plinth(0))
        self.assertEqual(self.rows(self.e), [("wall", 0, s[0]), (1, 0, self.big), (0, 0, "boss:" + OTHER_BOSS)], "sans bibliothèque, son souvenir est rangé")
        self.no(A, "estate.furnish", self.e, "main", [plinth(2), plinth(2)], text="touche")
        self.assertEqual(len(self.rows(self.e)), 3)
        furnish()
        self.assertEqual(self.rows(self.e), [("wall", 0, s[0])])
        self.assertIn("boss:" + BOSS, self.k.proofs(A))

    def test_furniture_sent_back_as_read_has_not_moved(self):
        """L'écran renvoie les angles lus au serveur : ils doivent être reconnus, même quand l'angle demandé était négatif."""
        self.give(A, ("trophy_plinth", 2))
        for yaw in (-32.09, -127.98, 30, -.0004):
            self.do(A, "estate.furnish", self.e, "main", [["trophy_plinth", -2, 1, yaw], ["trophy_plinth", 2, 1, yaw]])
            self.do(A, "home.show", self.e, "main", [[0, 0, self.small[0]], [1, 0, self.small[1]]])
            layout = json.loads(json.dumps(self.at(self.e).rooms["main"]["layout"]))
            self.do(A, "estate.furnish", self.e, "main", layout[::-1])
            self.assertEqual(self.rows(self.e), [(1, 0, self.small[0]), (0, 0, self.small[1])], yaw)
            self.assertEqual([list(row) for row in self.at(self.e).rooms["main"]["layout"]], layout[::-1])
            self.do(A, "estate.furnish", self.e, "main", layout[1:])
            self.assertEqual(self.rows(self.e), [(0, 0, self.small[1])], yaw)

    def test_nudging_every_plinth_moves_no_trophy(self):
        self.give(A, ("trophy_plinth", 3))
        plinths = lambda *xs: self.do(A, "estate.furnish", self.e, "main", [["trophy_plinth", x, 1, 0] for x in xs])
        plinths(-2, 2)
        self.do(A, "home.show", self.e, "main", [[1, 0, self.big]])
        plinths(-1.9, 2.1)
        self.assertEqual(self.rows(self.e), [(1, 0, self.big)], "le trophée reste sur le socle de droite")
        plinths(-2, 0, 2)
        self.assertEqual(self.rows(self.e), [(1, 0, self.big)], "un socle de plus ne change rien")
        plinths(2.1)
        self.assertEqual(self.rows(self.e), [(0, 0, self.big)], "un seul socle reste : il prend le trophée, pas le vide")

    def test_a_failed_furnishing_moves_nothing(self):
        self.give(A, "trophy_plinth")
        self.do(A, "estate.furnish", self.e, "main", [["trophy_plinth", 0, 0, 0]])
        self.do(A, "home.show", self.e, "main", [[0, 0, self.big]])
        self.no(A, "estate.furnish", self.e, "main", [["trophy_plinth", 1, 0, 0], ["trophy_plinth", 2, 0, 0]], text="Il manque")
        before, real = self.photo(), self.at(self.e)
        with self.assertRaises(ZeroDivisionError):
            self.w.apply(lambda: (self.g.estates.furnish(A, self.e, "main", []), self.k.rename(A, self.e, "Trop tôt"), self.k.notch(A, self.e), 1 / 0))
        self.assertEqual((self.photo(), self.at(self.e) is real), (before, True))


class CarryTest(unittest.TestCase):
    """L'appariement des meubles, sans serveur : ce que l'écran devra refaire à l'identique."""

    def test_fits(self):
        self.assertEqual([(h, s) for h in ("small", "large", "map") for s in ("small", "large", "map") if fits(h, s)], [("small", "small"), ("large", "small"), ("large", "large"), ("map", "map")])

    def test_an_angle_read_back_is_the_same_angle(self):
        for n in range(-180000, 360001, 7):
            one = angle(n / 1000)
            self.assertTrue(0 <= one < 360 and angle(one) == one and angle(one - 360) == one, n)

    def test_written_cases(self):
        p, q, t, u, v = (("trophy_plinth", x, 0.0, 0.0) for x in (0.0, 1.0, 2.0, 3.0, 4.0))
        case = ("salt_bookcase", 0.0, 3.0, 0.0)
        for old, new, rows, want in (
                ((p, q), (q, p), ((0, 0, "a"), (1, 0, "b")), ((1, 0, "a"), (0, 0, "b"))),                          # même place, autre rang
                ((p, q), (t, u), ((1, 0, "b"),), ((1, 0, "b"),)),                                                   # tout bouge, même nombre : le premier va au premier, même vide
                ((p, q), (t, u, v), ((1, 0, "b"),), ((1, 0, "b"),)),
                ((p, q, t), (q, u, v), ((2, 0, "c"),), ((2, 0, "c"),)),                                              # q n'a pas bougé ; p vide va à u, t à v
                ((p, q), (t,), ((1, 0, "b"),), ((0, 0, "b"),)),                                                     # le socle vide ne prend pas la place du plein
                ((p, q, t), (u, v), ((1, 0, "b"), (2, 0, "c")), ((0, 0, "b"), (1, 0, "c"))),                        # un de moins : le vide s'efface, l'ordre reste
                ((p, q, t), (u, v), ((2, 0, "c"),), ((1, 0, "c"),)),                                                # un de moins, deux vides : un seul s'efface
                ((p, q), (t,), ((0, 0, "a"), (1, 0, "b")), ((0, 0, "a"),)),                                         # deux pour un : le premier passe
                ((p, q), (q,), ((0, 0, "a"),), ()),                                                                 # q n'a pas bougé : il reste vide
                ((p,), (case,), ((0, 0, "a"), ("wall", 1, "b")), (("wall", 1, "b"),)),                              # un autre meuble ne reprend rien
                ((), (p,), (), ()), ((p,), (), (), ()),
                ((case,), (("salt_bookcase", 1.0, 3.0, 90.0),), ((0, 3, "a"), (0, 1, "b")), ((0, 3, "a"), (0, 1, "b")))):
            self.assertEqual(carry(old, new, rows), want)

    def test_nothing_is_doubled_nor_lost_without_cause(self):
        rng, kinds, moved, stayed, dropped = Random(11), [*SUPPORTS, "astral_chair"], 0, 0, 0
        for _ in range(4000):
            spot = lambda item: (item, rng.randrange(6) / 2, rng.randrange(6) / 2, rng.choice((0.0, 90.0)))
            old = tuple(dict.fromkeys(spot(rng.choice(kinds)) for _ in range(rng.randrange(9))))
            new = [row if rng.random() < .5 else spot(row[0]) for row in old if rng.random() < .85] + [spot(rng.choice(kinds)) for _ in range(rng.randrange(3))]
            new = list(dict.fromkeys(new))
            rng.shuffle(new)
            new = tuple(new)
            slots = [("wall", 0), ("mantel", 1), *((i, r) for i, row in enumerate(old) if row[0] in SUPPORTS for r in range(SUPPORTS[row[0]]["places"]))]
            rows = tuple((*slot, "p%d" % n, None) for n, slot in enumerate(rng.sample(slots, rng.randint(0, len(slots)))))
            out = carry(old, new, rows)
            self.assertEqual(out, carry(old, new, rows))
            names, was = [r[2] for r in out], {r[2]: r for r in rows}
            self.assertEqual(len(set(names)), len(names), "jamais doublé")
            self.assertEqual(len({r[:2] for r in out}), len(out), "jamais deux à la même place")
            self.assertEqual(names, [r[2] for r in rows if r[2] in names], "l'ordre des lignes reste")
            for place, rank, name, rest in out:
                before = was[name]
                self.assertEqual((rank, rest), (before[1], before[3]))
                if type(place) is str:
                    self.assertEqual(place, before[0])
                    continue
                self.assertEqual(new[place][0], old[before[0]][0], "jamais sur un autre type de meuble")
                if old[before[0]] in new:
                    self.assertEqual(new[place], old[before[0]], "un meuble resté en place garde ce qu'il porte")
                    stayed += 1
                else:
                    self.assertNotIn(new[place], old, "un meuble resté en place ne reçoit rien")
                    moved += 1
            self.assertEqual({r for r in rows if type(r[0]) is str}, {r for r in out if type(r[0]) is str})
            count = lambda layout, item: sum(row[0] == item for row in layout)
            for row in rows:
                if type(row[0]) is int and count(new, old[row[0]][0]) >= count(old, old[row[0]][0]):
                    self.assertIn(row[2], names, "rien ne se perd si le nombre de supports ne baisse pas")
            dropped += len(rows) - len(out)
            free = lambda here, there: [i for i, row in enumerate(here) if row not in there]
            for item in SUPPORTS:
                olds, news = ([i for i in free(*pair) if pair[0][i][0] == item] for pair in ((old, new), (new, old)))
                went = {was[name][0]: place for place, _, name, _ in out if type(place) is int and was[name][0] in olds}
                self.assertEqual([went[i] for i in sorted(went)], sorted(went.values()), "les meubles déplacés gardent leur ordre")
                if len(news) >= len(olds):
                    self.assertEqual(went, {i: j for i, j in zip(olds, news) if i in went}, "le premier va au premier, le deuxième au deuxième")
                else:
                    self.assertEqual(len(went), min(len(news), len({r[0] for r in rows} & set(olds))), "aucun meuble vide tant qu'une charge attend")
        self.assertGreater(min(moved, stayed, dropped), 1000, "l'essai doit voir les trois cas")


class GuildHomeTest(Home):
    def setUp(self):
        super().setUp()
        self.gid = self.guild(B, C)
        self.do(A, "guild.promote", B, "officer")
        self.do(A, "guild.promote", C, "member")
        self.e = self.house(plot=GUILD_HOUSE)
        self.walk(B)
        self.walk(C, ZONES[:3])

    def test_victories_are_the_guilds_and_the_rest_is_lent(self):
        self.win("r1", BOSS, A, B)
        self.g.guilds.guilds[self.gid].victories[BOSS]["party"] = (A, B)
        self.do(C, "home.show", self.e, "main", [["wall", 0, "boss:" + BOSS], ["wall", 1, "zone:seed_fold"], ["map", 0, MAP]])      # C n'y était pas : la victoire est commune
        self.assertEqual([(r[2], r[3]) for r in self.at(self.e).shown["main"]], [("boss:" + BOSS, None), ("zone:seed_fold", C), (MAP, C)])
        self.assertEqual(self.k.showcase(A, self.e)["map"]["zones"], sorted(ZONES[:3]))
        # B range la pièce : ce que C a prêté reste à C, et B ajoute le sien.
        self.do(B, "home.show", self.e, "main", [["wall", 5, "zone:seed_fold"], ["wall", 0, "boss:" + BOSS], ["mantel", 0, "zone:star_ridge"], ["map", 0, MAP]])
        self.assertEqual([r[3] for r in self.at(self.e).shown["main"]], [C, None, B, C])
        self.no(C, "home.show", self.e, "main", [["wall", 0, "zone:lauze_valley"]], text="pas à toi")
        self.do(A, "guild.promote", C, "recruit")
        self.no(C, "home.show", self.e, "main", [], text="droit")

    def test_a_personal_victory_does_not_hang_at_another_guilds(self):
        self.do(C, "guild.leave")
        other = self.do(C, "guild.create", "Les Vents")
        self.assertEqual(self.win("r5", BOSS, C), other)
        self.g.truces.enter(C, "orea_quay")
        self.w.grant("g:" + other, 2000)
        mine = self.do(C, "estate.buy", GUILD_HOUSE)
        self.do(C, "home.show", mine, "main", [["wall", 0, "boss:" + BOSS]])
        self.win("r6", OTHER_BOSS, C)
        self.no(A, "home.show", self.e, "main", [["wall", 0, "boss:" + BOSS]], text="pas à toi")
        home = self.house(C, SAGE)
        self.do(C, "home.show", home, "main", [["wall", 0, "boss:" + BOSS]])      # chez soi, c'est sa propre participation

    def test_helping_another_guild_gives_no_trophy_to_ones_own(self):
        self.w.grant("c:dan", 5000)
        other = self.do("c:dan", "guild.create", "Les Vents")
        self.w.levels["c:eve"] = 20
        self.do("c:dan", "guild.invite", "c:eve")
        self.do("c:eve", "guild.accept", other)
        self.assertEqual(self.win("r8", BOSS, "c:dan", "c:eve", B), other)
        self.assertIn("boss:" + BOSS, self.k.proofs(B))
        self.no(B, "home.show", self.e, "main", [["wall", 0, "boss:" + BOSS]], text="pas à toi")

    def test_erasing_a_name_takes_down_what_was_lent(self):
        self.do(C, "home.show", self.e, "main", [["wall", 0, "zone:seed_fold"]])
        self.do(B, "home.show", self.e, "main", [["wall", 0, "zone:seed_fold"], ["wall", 1, "zone:star_ridge"]])
        self.no(C, "home.erase", self.e, B, text="droit")
        self.do(B, "home.erase", self.e, C)
        self.assertEqual(self.rows(self.e), [("wall", 1, "zone:star_ridge")])
        self.assertNotIn(C, repr(self.k.showcase(A, self.e)))
        self.do(B, "home.show", self.e, "main", [["wall", 2, "zone:star_ridge"]])
        self.assertEqual([m[0] for m in self.at(self.e).journal], ["settled"], "le premier souvenir ne se réinvente pas")

    def test_an_accident_half_way_leaves_no_trace(self):
        """Chaque geste est annulable jusqu'au bout, même quand l'erreur vient après lui."""
        self.do(A, "estate.access", self.e, "public")
        self.do(C, "home.show", self.e, "main", [["wall", 0, "zone:seed_fold"]])
        self.do("c:dan", "home.sign", self.e, SIGNS[0])
        self.do(C, "home.notch", self.e)
        self.win("r1", BOSS, A, B, C)
        for act, args in ((self.k.sign, ("c:eve", self.e, SIGNS[1])), (self.k.sign, ("c:dan", self.e, SIGNS[1])), (self.k.notch, (B, self.e)), (self.k.erase, (A, self.e, C)), (self.k.erase, ("c:dan", self.e, "c:dan")),
                          (self.k.show, (B, self.e, "main", [])), (self.k.rename, (A, self.e, "Le Repos")), (self.g.guilds.leave, (C,)), (self.g.estates.sell, (A, self.e))):
            before = self.photo()
            with self.assertRaises(ZeroDivisionError):
                self.w.apply(lambda: (act(*args), 1 / 0))
            self.assertEqual(self.photo(), before, act.__name__)

    def test_leaving_the_guild_takes_ones_memories_along(self):
        self.win("r1", BOSS, A, B, C)
        for how in ("leave", "kick"):
            self.e = self.e if how == "leave" else self.house(plot=GUILD_HQ)
            rows = [["wall", 0, "zone:seed_fold"], ["map", 0, MAP]]
            self.do(C, "home.show", self.e, "main", rows)
            self.do(B, "home.show", self.e, "main", [*rows, ["wall", 1, "zone:star_ridge"], ["wall", 2, "boss:" + BOSS]])
            self.assertEqual(self.at(self.e).journal[-1][0::2], ("shown", C))
            self.do(C, "home.notch", self.e)
            self.do(C, "guild.leave") if how == "leave" else self.do(B, "guild.kick", C)
            self.assertEqual(self.rows(self.e), [("wall", 1, "zone:star_ridge"), ("wall", 2, "boss:" + BOSS)])
            self.assertNotIn("shown", [m[0] for m in self.at(self.e).journal])
            self.assertEqual([n[0] for n in self.at(self.e).notches], [C], "il a grandi ici")
            self.assertIn("zone:seed_fold", self.k.proofs(C))
            self.do(C, "home.erase", self.e, C)                # la porte est fermée, mais son nom reste à lui
            self.no(C, "home.erase", self.e, C, text="rien à effacer")
            self.do(B, "home.show", self.e, "main", [])
            self.w.advance(10)
            self.do(B, "home.show", self.e, "main", [["wall", 1, "zone:star_ridge"]])
            self.assertNotIn("shown", [m[0] for m in self.at(self.e).journal], "le prêt suivant n’est pas le premier")
            self.do(A, "guild.invite", C)
            self.do(C, "guild.accept", self.gid)
            self.do(A, "guild.promote", C, "member")

    def test_growing_the_headquarters_keeps_the_walls(self):
        hq = self.house(plot=GUILD_HQ)
        self.do(B, "home.show", hq, "main", [["wall", 5, "zone:star_ridge"], ["map", 0, MAP]])
        self.do(A, "estate.upgrade", hq)
        self.assertEqual(self.rows(hq), [("wall", 5, "zone:star_ridge"), ("map", 0, MAP)])
        self.do(B, "home.show", hq, "main", [["wall", 9, "zone:star_ridge"]])

    def test_a_block_with_anyone_who_builds_closes_the_guild_book(self):
        self.do(A, "estate.access", self.e, "public")
        visitor = "c:dan"
        self.no(C, "home.sign", self.e, SIGNS[0], text="chez toi")
        self.do(visitor, "home.sign", self.e, SIGNS[0])
        self.do(C, "voice.block", visitor, True)               # un simple membre ne ferme pas le livre de tous
        self.do(visitor, "home.sign", self.e, SIGNS[1])
        self.assertEqual(self.k.showcase(visitor, self.e)["owner"], "g:" + self.gid)
        self.do(B, "voice.block", visitor, True)
        self.no(visitor, "home.sign", self.e, SIGNS[2], text=CLOSED)
        self.closed(visitor, self.e)
        self.do(B, "voice.block", A, True)                     # entre gens de la maison, un blocage ne ferme rien
        self.do(A, "home.notch", self.e)
        self.assertIsNotNone(self.k.showcase(A, self.e)["journal"])

    def test_the_guild_book_is_not_signed_by_a_members_other_self(self):
        self.do(A, "estate.access", self.e, "public")
        self.g.trails.account = lambda who: {"c:dan": C}.get(who, who)
        self.no("c:dan", "home.sign", self.e, SIGNS[0], text="chez toi")
        self.do("c:eve", "home.sign", self.e, SIGNS[0])


class VisitTest(Home):
    def setUp(self):
        super().setUp()
        self.small = self.walk()
        self.e = self.house()

    def test_every_closed_door_answers_the_same(self):
        pen = self.house(plot=PEN, access="public")
        self.do(A, "home.show", self.e, "main", [["wall", 0, self.small[0]]])
        for access in ("private", "friends", "guild"):
            self.do(A, "estate.access", self.e, access)
            self.closed(B, self.e)
            self.no(B, "home.sign", self.e, SIGNS[0], text=CLOSED)
            self.no(B, "home.notch", self.e, text=CLOSED)
        for eid in (pen, "e999", "", None):
            self.closed(B, eid)
        self.do(A, "estate.friend", self.e, B, True)
        self.do(A, "estate.access", self.e, "friends")
        self.assertEqual(self.k.showcase(B, self.e)["owner"], A)
        self.closed(C, self.e)

    def test_a_visitor_sees_the_walls_and_nothing_else(self):
        self.give(A, "sun_rug", "trophy_plinth")
        self.do(A, "estate.access", self.e, "public")
        self.do(A, "home.show", self.e, "main", [["wall", 2, self.small[0]]])
        self.do(A, "home.name", self.e, "Le Repos")
        seen = self.k.showcase(B, self.e)
        self.assertEqual(set(seen), {"id", "offer", "name", "owner", "guild", "growth", "rooms", "map", "book", "notches", "journal"})
        self.assertEqual(seen["rooms"], {"main": [{"place": "wall", "rank": 2, "proof": "zone:amber_paths", "by": None, "at": 0.0, "name": RULES.zones["amber_paths"]["name"], "kind": "zone", "size": "small"}]})
        self.assertEqual((seen["name"], seen["map"], seen["journal"]), ("Le Repos", None, None))
        text = json.dumps(seen)
        for hidden in ("gold", "sun_rug", "trophy_plinth", "paid", "friends", *self.small[1:]):
            self.assertNotIn(hidden, text)
        self.assertEqual([m["kind"] for m in self.k.showcase(A, self.e)["journal"]], ["settled", "shown"])
        seen["book"].append("x")                               # une copie : la maison ne bouge pas
        seen["rooms"]["main"].clear()
        self.assertEqual((self.at(self.e).book, len(self.rows(self.e))), ((), 1))

    def test_the_map_gives_totals_only_once_hung(self):
        self.do(A, "estate.access", self.e, "public")
        self.assertIsNone(self.k.showcase(B, self.e)["map"])
        self.do(A, "home.show", self.e, "main", [["map", 0, MAP]])
        chart = self.k.showcase(B, self.e)["map"]
        self.assertEqual(chart["zones"], sorted(ZONES))
        found = {r["id"]: (r["found"], r["total"]) for r in chart["regions"]}
        self.assertEqual(found, {"orea_town": (3, 6), "orea_back": (5, 10), "furrow_lands": (2, 3)})
        self.assertEqual(sum(n for n, _ in found.values()), len(ZONES))
        self.g.truces.enter(A, "ostrelle")                     # la carte vit : elle suit les pas de son propriétaire
        self.assertIn("ostrelle", self.k.showcase(B, self.e)["map"]["zones"])

    def test_naming_the_house(self):
        self.do(A, "home.name", self.e, "Le Repos d’Ana")
        self.assertEqual(self.at(self.e).name, "Le Repos d’Ana")
        for name in ("ab", "x" * 25, " Repos", "<b>Repos</b>", "Rep\u043es", "123", "", "\u115f\u1160\u115f", "\u1160" * 24):
            self.no(A, "home.name", self.e, name)
        self.no(B, "home.name", self.e, "Chez Bo", text="droit")
        other = self.house(B, NOOK)
        self.do(B, "home.name", other, "Le Repos d’Ana")       # deux maisons peuvent porter le même nom
        self.do(A, "home.name", self.e, None)
        self.assertIsNone(self.at(self.e).name)

    def test_the_guest_book(self):
        self.do(A, "estate.access", self.e, "public")
        self.no(A, "home.sign", self.e, SIGNS[0], text="chez toi")
        self.no(B, "home.sign", self.e, "un texte libre", text="Signe inconnu")
        self.do(B, "home.sign", self.e, SIGNS[0])
        self.w.advance(1)
        self.do(C, "home.sign", self.e, SIGNS[1])
        self.w.advance(1)
        self.do(B, "home.sign", self.e, SIGNS[2])
        self.assertEqual([r[:2] for r in self.at(self.e).book], [(C, SIGNS[1]), (B, SIGNS[2])], "un seul signe par visiteur")
        most = DATA["guestbook"]["max"]
        for n in range(most - 1):
            self.do("c:passant%d" % n, "home.sign", self.e, SIGNS[n % 8])
        book = self.k.showcase(C, self.e)["book"]
        self.assertEqual((len(book), book[0]["who"], book[-1]["who"]), (most, B, "c:passant%d" % (most - 2)), "le plus ancien s’efface")

    def test_a_blocked_visitor_cannot_sign(self):
        self.do(A, "estate.access", self.e, "public")
        self.do(A, "voice.block", B, True)
        self.do(C, "voice.block", A, True)
        for who in (B, C):
            self.no(who, "home.sign", self.e, SIGNS[0], text=CLOSED)
        self.do(A, "voice.block", B, False)
        self.do(B, "home.sign", self.e, SIGNS[0])
        self.do(A, "estate.friend", self.e, C, True)
        self.no(C, "home.notch", self.e, text=CLOSED)

    def test_a_block_cannot_be_guessed(self):
        """Maison ouverte à tous ou aux amis : une personne bloquée lit partout la réponse d'une maison privée, et rien ne se met plus à jour pour elle."""
        def answers(who):
            out = []
            for act, args in ((self.k.sign, (who, self.e, SIGNS[0])), (self.k.notch, (who, self.e)), (self.k.showcase, (who, self.e))):
                with self.assertRaises(Refused) as caught:
                    self.w.apply(act, *args)
                out.append(str(caught.exception))
            return out, self.g.estates.can_enter(who, self.e)
        self.do(A, "home.show", self.e, "main", [["map", 0, MAP]])
        self.do(A, "estate.friend", self.e, B, True)
        private = answers(B)
        self.assertEqual(private, ([CLOSED] * 3, False))
        for access in ("friends", "public"):
            self.do(A, "estate.access", self.e, access)
            self.assertIn("amber_paths", self.k.showcase(B, self.e)["map"]["zones"])
            for one, other in ((A, B), (B, A)):
                self.do(one, "voice.block", other, True)
                self.assertEqual(answers(B), private)
                self.assertEqual(self.k.showcase(A, self.e)["owner"], A)
                self.do(one, "voice.block", other, False)
            self.assertTrue(self.g.estates.can_enter(B, self.e))
        self.do(B, "home.sign", self.e, SIGNS[0])
        self.do(A, "voice.block", B, True)
        self.do(B, "home.erase", self.e, B)                    # son nom reste à lui

    def test_one_person_signs_once_whatever_the_character(self):
        """Trente personnages d'un même compte ne chassent pas les vraies signatures."""
        others = ["c:bo%d" % n for n in range(DATA["guestbook"]["max"])]
        mine = ["c:ana%d" % n for n in range(DATA["growth"]["lively_from"])]
        self.g.trails.account = lambda who: {**dict.fromkeys(others, B), **dict.fromkeys(mine, A)}.get(who, who)
        self.do(A, "estate.access", self.e, "public")
        for who in mine:
            self.no(who, "home.sign", self.e, SIGNS[0], text="chez toi")
        self.assertEqual(self.k.growth(self.e), 0)
        self.do(C, "home.sign", self.e, SIGNS[1])
        self.do(B, "home.sign", self.e, SIGNS[0])
        for who in others:
            self.no(who, "home.sign", self.e, SIGNS[2], text="Un autre de tes personnages")
        self.do(B, "home.sign", self.e, SIGNS[3])              # le même personnage change toujours son signe
        self.assertEqual([row[:2] for row in self.at(self.e).book], [(C, SIGNS[1]), (B, SIGNS[3])])
        self.do(B, "home.erase", self.e, B)
        self.do(others[0], "home.sign", self.e, SIGNS[2])
        self.assertNotIn("compte", repr(vars(self.at(self.e))))

    def test_erasing_a_name(self):
        self.do(A, "estate.access", self.e, "public")
        self.do(A, "estate.friend", self.e, B, True)
        for who in (B, C):
            self.do(who, "home.sign", self.e, SIGNS[0])
        self.do(B, "home.notch", self.e)                       # niveau 20 : rond, donc au journal
        self.assertEqual([m[0] for m in self.at(self.e).journal], ["settled", "signed", "notch"])
        self.no(C, "home.erase", self.e, B, text="droit")
        self.no(A, "home.erase", self.e, "c:personne", text="rien à effacer")
        self.no(A, "home.erase", self.e, "settled", text="Personnage inconnu")
        self.do(A, "estate.access", self.e, "private")
        self.do(C, "home.erase", self.e, C)
        self.do(A, "home.erase", self.e, B)
        e = self.at(self.e)
        self.assertEqual((e.book, e.notches, [m[0] for m in e.journal]), ((), (), ["settled"]))
        self.assertNotIn(B, repr(vars(e)).replace(repr(e.friends), ""))
        self.no(B, "home.erase", "e999", B, text="rien à effacer")

    def test_the_first_signature_is_only_once(self):
        self.do(A, "estate.access", self.e, "public")
        for who in (B, C):
            self.do(who, "home.sign", self.e, SIGNS[0])
        self.do(B, "home.erase", self.e, B)
        self.do("c:dan", "home.sign", self.e, SIGNS[0])
        self.assertEqual([m[0] for m in self.at(self.e).journal], ["settled"], "la première signature a été effacée, la troisième n’en prend pas la place")

    def test_an_empty_book_does_not_make_a_new_first_signature(self):
        self.do(A, "estate.access", self.e, "public")
        self.do(B, "home.sign", self.e, SIGNS[0])
        self.do(A, "home.erase", self.e, B)
        self.assertEqual(self.at(self.e).book, ())
        self.w.advance(240)
        self.do(C, "home.sign", self.e, SIGNS[1])
        self.assertEqual([m["kind"] for m in self.k.journal(self.e)], ["settled"])
        self.assertNotIn(B, repr(vars(self.at(self.e))), "rien ne garde le nom effacé")

    def test_notches_tell_who_grew_up_here(self):
        self.no(B, "home.notch", self.e, text=CLOSED)
        self.do(A, "estate.access", self.e, "public")
        self.no(B, "home.notch", self.e, text="amis")
        self.do(A, "estate.friend", self.e, B, True)
        r = DATA["notches"]
        for level in (3, 4, 5, 6):
            self.w.levels[B] = level
            self.assertEqual(self.do(B, "home.notch", self.e), level)
            self.no(B, "home.notch", self.e, text="déjà gravé")
            self.w.advance(24)
        self.assertEqual([n[1] for n in self.at(self.e).notches], [3, 4, 6], "les premières restent, la dernière se remplace")
        for n in range(r["per_home"] // r["per_person"] - 1):
            friend = "c:ami%d" % n
            self.do(A, "estate.friend", self.e, friend, True)
            for level in (1, 2, 3):
                self.w.levels[friend] = level
                self.do(friend, "home.notch", self.e)
        self.assertEqual(len(self.at(self.e).notches), r["per_home"])
        self.no(A, "home.notch", self.e, text="plus de place")
        self.w.levels[B] = 7
        self.do(B, "home.notch", self.e)                       # remplacer la sienne ne demande pas de place
        self.assertEqual([(n["who"], n["level"]) for n in self.k.showcase(C, self.e)["notches"] if n["who"] == B], [(B, 3), (B, 4), (B, 7)])
        self.do(A, "home.erase", self.e, B)
        self.do(A, "home.notch", self.e)


class TimeTest(Home):
    def test_the_plant_grows_and_never_shrinks_by_absence(self):
        self.w.advance(1000)
        e, days, seen = self.house(), DATA["growth"]["days"], []
        for day in range(days[-1] * 4 + 1):
            seen.append(self.k.growth(e))
            self.assertEqual(seen[-1], sum(day >= d for d in days) - 1, day)
            for _ in range(10):
                self.w.advance(2.4)                            # personne ne joue
        self.assertEqual(seen, sorted(seen))
        self.assertEqual((seen[0], seen[-1]), (0, 4))

    def test_a_day_is_a_day_however_it_is_counted(self):
        self.w.advance(1000)
        e, start = self.house(), self.w.now
        for _ in range(720):
            self.w.advance(.1)
        self.assertLess(self.w.now - start, 72, "trois jours, à un arrondi près")
        self.assertEqual(self.k.growth(e), 1)

    def test_signatures_and_notches_do_not_add_up(self):
        e, n = self.house(access="public"), DATA["growth"]["lively_from"] - 1
        for i in range(n):
            who = "c:ami%d" % i
            self.do(who, "home.sign", e, SIGNS[i])
            self.do(A, "estate.friend", e, who, True)
            self.do(who, "home.notch", e)
        self.assertEqual(self.k.growth(e), 0)

    def test_a_visited_house_is_one_stage_ahead_at_most(self):
        e, need = self.house(access="public"), DATA["growth"]["lively_from"]
        for n in range(need):
            self.assertEqual(self.k.growth(e), 0)
            self.do("c:passant%d" % n, "home.sign", e, SIGNS[0])
        self.assertEqual(self.k.growth(e), 1)
        for n in range(need):
            who = "c:ami%d" % n
            self.do(A, "estate.friend", e, who, True)
            self.do(who, "home.notch", e)
        self.assertEqual(self.k.growth(e), 1, "signatures et encoches n’avancent qu’une fois")
        self.w.advance(24 * 3)
        self.assertEqual(self.k.growth(e), 2)
        self.w.advance(24 * 900)
        self.assertEqual(self.k.growth(e), 4)
        for n in range(need):
            self.do(A, "home.erase", e, "c:passant%d" % n)
        self.assertEqual(self.k.growth(e), 4)
        for eid in ("e999", self.house(plot=PEN)):
            with self.assertRaises(Refused):
                self.k.growth(eid)

    def test_the_journal_keeps_the_first_evening(self):
        self.w.advance(7)
        self.walk(zones=("seed_fold", "orea_quay"))
        e = self.house(plot=MIST, access="public")
        start = self.w.now
        for room in ("loft", "garden"):
            self.do(A, "estate.room", e, room)
        for _ in range(2):
            self.do(A, "home.show", e, "main", [["wall", 0, "zone:seed_fold"]])
            self.do(A, "home.show", e, "main", [])
        self.do(B, "home.sign", e, SIGNS[3])
        self.do(C, "home.sign", e, SIGNS[4])
        self.w.levels[A] = 21
        self.do(A, "home.notch", e)                            # 21 n'est pas un niveau rond
        rows = self.k.journal(e)
        self.assertEqual([(m["kind"], m["who"], m["ref"]) for m in rows],
                         [("settled", None, None), ("room", None, "loft"), ("room", None, "garden"), ("shown", None, "zone:seed_fold"), ("signed", B, SIGNS[3])])
        self.assertEqual(rows[0]["at"], start)
        for n in range(20):
            friend = "c:ami%d" % n
            self.do(A, "estate.friend", e, friend, True)
            self.w.levels[friend] = 10 * (1 + n % 6)
            self.do(friend, "home.notch", e)
        rows = self.k.journal(e)
        self.assertEqual(len(rows), DATA["journal"]["max"])
        self.assertEqual([m["kind"] for m in rows[:5]], ["settled", "room", "room", "shown", "signed"])
        self.assertEqual([m["who"] for m in rows[5:]], ["c:ami%d" % n for n in range(13, 20)], "les plus vieilles encoches cèdent leur ligne")
        self.do(A, "estate.room", e, "workshop")               # même pleine, la page garde une pièce bâtie
        self.assertEqual([m["kind"] for m in self.k.journal(e)].count("room"), 3)
        for who in {m["who"] for m in self.k.journal(e)} - {None}:
            self.do(A, "home.erase", e, who)
        self.assertEqual({m["who"] for m in self.k.journal(e)}, {None})
        self.do(A, "estate.sell", e)
        with self.assertRaises(Refused):
            self.k.journal(e)


class SafetyTest(Home):
    def test_shapes(self):
        self.assertEqual({c: COMMANDS[c][2] for c in COMMANDS if c.startswith("home.")}, {"home.show": "ssl", "home.name": "so", "home.sign": "ss", "home.erase": "ss", "home.notch": "s"})

    def test_a_request_replayed_gives_the_same_answer(self):
        e = self.house()
        self.assertEqual([self.g.do("0:deux", A, "home.notch", e) for _ in range(3)], [20] * 3)
        self.assertEqual(len(self.at(e).notches), 1)

    def test_nothing_here_moves_gold_items_or_luck(self):
        """Ni avantage, ni achat : le grand livre et le hasard ne bougent pas."""
        self.walk()
        e = self.house(access="public")
        before = (len(self.w.log), self.w.minted, self.w.burned, self.w.rng.state)
        self.do(A, "home.show", e, "main", [["wall", 0, "zone:seed_fold"], ["map", 0, MAP]])
        self.do(A, "home.name", e, "Le Repos")
        self.do(B, "home.sign", e, SIGNS[0])
        self.do(A, "home.notch", e)
        self.do(A, "home.erase", e, B)
        self.assertEqual((len(self.w.log), self.w.minted, self.w.burned, self.w.rng.state), before)

    def test_random_requests_are_done_or_refused(self):
        """Des milliers de demandes au hasard, souvent absurdes : jamais d'erreur interne, jamais de trace d'un refus."""
        rng, D = Random(9), "c:dan"
        people = (A, B, C, D)
        self.w.levels[D] = 9
        self.w.grant(D, 20000)
        self.guild(B, C)
        self.do(A, "guild.promote", B, "officer")
        self.win("r1", BOSS, A, B)
        pieces = (*SUPPORTS, "astral_chair")
        for who in people:
            self.give(who, *((i, 8) for i in pieces))
            self.walk(who, rng.sample(ZONES, 6) + ["orea_quay"])
            self.house(who, access="public")
        self.w.grant(self.g.guilds.guild_of(A).holder, 0, [(i, 8) for i in pieces])
        hall = self.house(plot=GUILD_HOUSE, access="public")
        self.house(plot=PEN)
        junk = (None, True, False, 0, -1, 3, 10 ** 30, 1.5, float("nan"), float("inf"), "", "x", "x" * 90, [], ["wall"], {}, "map", A, "g:guild1", "zone:", ":", "boss:" + BOSS, MAP)
        done = dict.fromkeys(("home.show", "home.name", "home.sign", "home.erase", "home.notch", "estate.furnish", "estate.sell"), 0)
        for step in range(5000):
            who, homes = rng.choice(people), [e for e in self.g.estates.owned.values()]
            e = rng.choice(homes)
            places = list(self.k.places(e, "main").items()) if e.rooms else [("wall", ("large", 2))]
            proofs = [*self.k.proofs(who), MAP, "zone:halmyre"]
            rows = [[place, rng.randrange(-1 if rng.random() < .1 else 0, n + (rng.random() < .1)), rng.choice(proofs) if holds != "map" else MAP] for place, (holds, n) in rng.sample(places, min(len(places), rng.randint(0, 4)))]
            layout = [[rng.choice(pieces), rng.randint(-3, 3), rng.randint(-1, 3), rng.choice((0, 90))] for _ in range(rng.randint(0, 3))]
            command = rng.choice(("home.show",) * 4 + ("home.sign",) * 2 + ("home.notch", "home.name", "home.erase", "estate.furnish", "estate.furnish", "estate.friend", "estate.access", "voice.block", "guild.leave", "estate.sell"))
            args = {"home.show": (e.id, "main", rows), "home.sign": (e.id, rng.choice(SIGNS)), "home.notch": (e.id,), "home.name": (e.id, rng.choice(("Le Repos", None, "x"))), "home.erase": (e.id, rng.choice(people)),
                    "estate.furnish": (e.id, "main", layout), "estate.friend": (e.id, rng.choice(people), rng.random() < .8), "estate.access": (e.id, rng.choice(("public", "public", "friends", "private"))),
                    "voice.block": (rng.choice(people), rng.random() < .3), "guild.leave": (), "estate.sell": (e.id,)}[command]
            if command in ("guild.leave", "estate.sell") and rng.random() < .9:
                continue
            if args and rng.random() < .15:
                args = list(args)
                args[rng.randrange(len(args))] = rng.choice((rng.choice(junk), [[rng.choice(junk) for _ in range(rng.randint(0, 4))]]))
            before = self.photo() if step % 10 == 0 else None
            try:
                self.do(who, command, *args)
                if command in done:
                    done[command] += 1
            except Refused:
                if before is not None:
                    self.assertEqual(before, self.photo(), command)
            if step % 7 == 0:
                self.w.advance(rng.choice((0, 1, 30)))
                self.w.levels[who] = min(60, self.w.levels[who] + 1)
            if step % 300 == 0:
                for one in people:
                    if one not in self.g.guilds.of and self.g.guilds.guilds and one != A:
                        self.do(A, "guild.invite", one)
                        self.do(one, "guild.accept", self.g.guilds.of[A])
                        self.do(A, "guild.promote", one, "officer")
                    if not any(x.owner == one and x.offer == "sage" for x in self.g.estates.owned.values()):
                        self.house(one, access="public")
                if hall not in self.g.estates.owned:
                    hall = self.house(plot=GUILD_HOUSE, access="public")
            if step % 20 == 0:
                self.sound()
        self.sound()
        self.assertGreater(min(done.values()), 5, done)

    def sound(self):
        """Ce qui doit toujours être vrai d'une maison."""
        for e in self.g.estates.owned.values():
            hung = [row for rows in e.shown.values() for row in rows]
            self.assertEqual(len({row[2] for row in hung}), len(hung))
            for room, rows in e.shown.items():
                places = self.k.places(e, room)
                self.assertEqual(len({row[:2] for row in rows}), len(rows))
                for place, rank, proof, by, _ in rows:
                    holds, n = places[place]
                    self.assertTrue(0 <= rank < n and fits(holds, self.k.label(proof)["size"]))
                    lender = by or e.owner
                    self.assertTrue(proof == MAP or (proof in self.k.facts(lender) if lender.startswith("c:") else proof[5:] in self.g.guilds.guilds[lender[2:]].victories))
                    self.assertTrue(by is None or self.g.guilds.of.get(by) == e.owner[2:])
            self.assertLessEqual(len(e.book), DATA["guestbook"]["max"])
            self.assertEqual(len({row[0] for row in e.book}), len(e.book))
            self.assertLessEqual(len(e.notches), DATA["notches"]["per_home"])
            self.assertTrue(all(sum(n[0] == who for n in e.notches) <= DATA["notches"]["per_person"] for who in {n[0] for n in e.notches}))
            self.assertLessEqual(len(e.journal), DATA["journal"]["max"])
            self.assertEqual(e.journal[0][0], "settled")
            if e.rooms:
                self.assertIn(self.k.growth(e.id), range(5))
                json.dumps(self.k.showcase(e.owner if e.owner.startswith("c:") else next(iter(self.g.guilds.guilds[e.owner[2:]].ranks)), e.id), allow_nan=False)


class KeepsakeDataTest(unittest.TestCase):
    def test_every_house_can_show_something_from_the_first_evening(self):
        homes = {o["id"] for o in RULES.offers.values() if o.get("rooms")}
        self.assertEqual(set(DATA["fixtures"]), homes)
        for offer in homes:
            self.assertGreaterEqual(DATA["fixtures"][offer]["main"]["wall"], 1, offer)
        self.assertEqual(DATA["fixtures"]["sage"], {"main": {"mantel": 3, "wall": 4, "map": 1, "doorframe": 1}})
        self.assertEqual({i: (s["holds"], s["places"]) for i, s in SUPPORTS.items()}, {"trophy_plinth": ("large", 1), "salt_bookcase": ("small", 4), "table_coral": ("small", 2)})

    def test_every_source_has_its_kind(self):
        self.assertEqual({k["id"]: (k["size"], k["group"]) for k in DATA["kinds"]},
                         {"dungeon": ("small", "trophy"), "boss": ("large", "trophy"), "unique": ("large", "trophy"), "trail": ("small", "discovery"), "family": ("small", "discovery"), "zone": ("small", "discovery")})

    def test_check_sees_broken_keepsakes(self):
        def broken(change):
            raw = copy.deepcopy(RULES.raw)
            change(raw["keepsakes"])
            return check.problems(Rules(raw))
        self.assertEqual(broken(lambda k: None), [])
        for change in (lambda k: k["supports"].update(trone={"holds": "large", "places": 1}), lambda k: k["supports"].update(sun_rug={"holds": "small", "places": 1}), lambda k: k["supports"]["table_coral"].update(places=0),
                       lambda k: k["fixtures"].pop("nook"), lambda k: k["fixtures"].update(chateau={"main": {"wall": 1, "doorframe": 1}}), lambda k: k["fixtures"].update(pen_small={"main": {"wall": 1, "doorframe": 1}}),
                       lambda k: k["fixtures"]["sage"].update(grenier={"wall": 1}), lambda k: k["fixtures"]["nook"]["main"].update(plafond=1), lambda k: k["fixtures"]["nook"].update(main={"doorframe": 1}), lambda k: k["fixtures"]["sage"]["main"].update(map=2),
                       lambda k: k["fixtures"]["sage"]["main"].pop("doorframe"), lambda k: k["fixtures"]["hq_hall"]["main"].update(wall=5), lambda k: k["fixtures"]["hq_bastion"]["main"].pop("mantel"),
                       lambda k: k["kinds"].pop(), lambda k: k["kinds"][0].update(size="huge"), lambda k: k["kinds"][0].update(power=3), lambda k: k["kinds"].append({"id": "gold", "name": "Or", "size": "small", "group": "trophy"}),
                       lambda k: k["regions"][0]["zone_ids"].pop(), lambda k: k["regions"][0]["zone_ids"].append("amber_paths"), lambda k: k["regions"][0]["zone_ids"].append("atlantide"),
                       lambda k: k["guestbook"]["signs"].pop(), lambda k: k["guestbook"]["signs"][0].update(name=k["guestbook"]["signs"][1]["name"]), lambda k: k["guestbook"].update(max=0),
                       lambda k: k["growth"].update(days=[0, 3, 3, 30, 90]), lambda k: k["growth"].update(days=[1, 3, 10, 30, 90]), lambda k: k["journal"].update(max=5), lambda k: k["notches"].update(per_person=99)):
            self.assertTrue(broken(change))


if __name__ == "__main__":
    unittest.main()
