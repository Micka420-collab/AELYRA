"""Ce qu'un client, un robot, un faux message ou un fichier trafiqué essaierait. Rien ne passe, et rien ne reste."""
import ast
from pathlib import Path
import unittest

from tests.diamonds.base import A, B, C, D, E, HOUSE, Diamonds
from tools.diamonds.desk import COMMANDS
from tools.diamonds.purse import Purse
from tools.estate import game
from tools.estate.world import Refused

FILES = sorted((Path(__file__).resolve().parents[2] / "tools" / "diamonds").glob("*.py"))


class ClientTest(Diamonds):
    def setUp(self):
        super().setUp()
        self.w.apply(self.p.credit, "bon", A, 20)
        self.at_shop(A, B)

    def test_a_client_has_two_words_to_say(self):
        self.assertEqual(set(COMMANDS), {"gem.buy", "gem.return"})
        for command in ("gem.credit", "gem.earn", "gem.recall", "gem.void", "gem.annul", "gem.restore", "gem.give", "gem.sell", "purse.credit", "credit", "gem.buy ", "GEM.BUY", "gem.buy.__class__", "", None, 7, ("gem.buy",), ["gem.buy"], b"gem.buy"):
            self.never(A, command, "bon-2", A, 50, text="Action inconnue")
        self.assertFalse(any(name.startswith("gem") for name in game.COMMANDS))

    def test_badly_made_demands(self):
        for args in ((), ("extra_chair",), ("extra_chair", 5), ("extra_chair", 5, 5, False, 1), ("extra_chair", "5", 5), ("extra_chair", 5.0, 5), ("extra_chair", True, 5), ("extra_chair", 5, None), ("extra_chair", 5, 5, 1), (["extra_chair"], 5, 5), (None, 5, 5),
                     ("x" * 81, 5, 5), ("extra_chair", 10 ** 30, 5), ("extra_chair", float("nan"), 5)):
            self.never(A, "gem.buy", *args, text="Demande mal formée")
        for args in ((), ("extra_chair", 1), ({"id": "extra_chair"},)):
            self.never(A, "gem.return", *args, text="Demande mal formée")
        self.assertEqual(self.gems(A), (0, 20, 0))

    def test_the_same_demand_twice_pays_once(self):
        key = "%d:une-fois" % (self.w.now // 24)
        for _ in range(3):
            self.d.do(key, A, "gem.buy", "extra_chair", 5, 5)
        self.assertEqual(self.gems(A), (0, 15, 0))
        with self.assertRaises(Refused):                          # la même clé pour autre chose
            self.d.do(key, A, "gem.buy", "chatty_kettle", 6, 6)
        with self.assertRaises(Refused):
            self.d.do(key, A, "gem.return", "extra_chair")
        self.w.advance(24 * 6)
        self.w.forget()
        with self.assertRaises(Refused):                          # oubliée, donc refusée, jamais rejouée
            self.d.do(key, A, "gem.buy", "extra_chair", 5, 5)
        self.assertEqual(self.gems(A), (0, 15, 0))

    def test_a_door_that_does_not_exist(self):
        for door in ("dg_nowhere", "", None):
            with self.assertRaises(Refused) as caught:
                self.d.door(A, door)
            self.assertEqual(str(caught.exception), "Donjon inconnu")

    def test_undated_keys_and_false_people(self):
        for key in ("sans-date", "", None, 5, "x:1", "-1:a"):
            with self.assertRaises(Refused):
                self.d.do(key, A, "gem.buy", "extra_chair", 5, 5)
        for who in ("g:guilde", "ana", "", None):
            with self.assertRaises(Refused):
                self.d.do("0:k", who, "gem.buy", "extra_chair", 5, 5)

    def test_the_last_diamonds_are_spent_once(self):
        self.ask(A, "gem.buy", "first_day_mirror", 14, 14)
        self.never(A, "gem.buy", "bottled_tide", 8, 8, text="Il te manque 2 diamants")
        self.ask(A, "gem.buy", "chatty_kettle", 6, 6)
        self.never(A, "gem.buy", "extra_chair", 5, 5, text="Il te manque 5 diamants")

    def test_nobody_spends_or_returns_for_another(self):
        self.never(B, "gem.buy", "extra_chair", 5, 5, text="Il te manque 5 diamants")
        self.ask(A, "gem.buy", "extra_chair", 5, 5)
        self.never(B, "gem.return", "extra_chair", text="Tu n’as pas cet objet")

    def test_two_characters_share_one_purse_not_two(self):
        self.g.trails.account = lambda who: A if who in (A, B) else who
        self.ask(B, "gem.buy", "first_day_mirror", 14, 14)
        self.never(A, "gem.buy", "first_day_mirror", 14, 6, text="Tu l’as déjà")
        self.never(A, "gem.buy", "bottled_tide", 8, 8, text="Il te manque 2 diamants")

    def test_a_failure_in_the_middle_leaves_nothing(self):
        """Une panne après le paiement et avant la remise : tout revient."""
        before, assign = self.photo(), self.w.assign

        def broken(table, key, value):
            if table is self.s.with_lot:
                raise MemoryError
            assign(table, key, value)
        self.w.assign = broken
        with self.assertRaises(MemoryError):
            self.ask(A, "gem.buy", "extra_chair", 5, 5)
        self.w.assign = assign
        self.assertEqual(before, self.photo())


class ServerTest(Diamonds):
    def test_a_victory_cannot_be_announced(self):
        """Un client nomme une parole et c'est tout : l'issue vient du moteur, ou d'un serveur de zone avec le numéro du combat."""
        rid = self.swear("all_standing", A, B, C)
        fight = self.w.apply(self.x.begin, rid, True)["fight"]
        rows = {p: (0, 0) for p in (A, B, C)}
        for args in ((fight + "0", True, 60, {}, rows), (fight, 1, 60, {}, rows), (fight, True, -1, {}, rows), (fight, True, 60, {}, {A: (0, 0)}), (fight, True, 60, {}, {**rows, D: (0, 0)})):
            self.refused("Issue invalide", self.x.settle, rid, *args, "all_standing")
        self.w.apply(self.x.settle, rid, fight, True, 60, {}, rows, self.x.runs[rid].oath)
        self.refused("", self.x.settle, rid, fight, True, 60, {}, rows, self.x.runs[rid].oath)      # une issue ne sert qu'une fois
        self.finish(rid)
        self.assertEqual(self.gems(A)[2], 3)

    def test_a_zone_server_cannot_forget_the_word(self):
        """Il reçoit des fiches déjà ramenées à la force du lieu, et doit rendre la parole : l'oublier se voit au premier combat."""
        rid = self.swear("all_standing", A, B, C)
        got, rows = self.w.apply(self.x.begin, rid, True), {p: (0, 0) for p in (A, B, C)}
        self.assertEqual((got["oath"], list(got["sheets"])), ("all_standing", [A, B, C]))
        for who, sheet in got["sheets"].items():
            self.assertEqual(sheet, self.d.temper(self.x.runs[rid], self.x.sheet(who)))
            self.assertLess(sheet["hp"], self.x.sheet(who)["hp"])
        self.refused("sans la parole", self.x.settle, rid, got["fight"], True, 60, {}, rows)
        self.refused("pas la parole", self.x.settle, rid, got["fight"], True, 60, {}, rows, "one_breath")
        self.assertEqual(self.x.runs[rid].index, 0)
        self.w.apply(self.x.settle, rid, got["fight"], True, 60, {}, rows, "all_standing")
        self.assertEqual(self.x.runs[rid].index, 1)

    def test_without_a_word_a_zone_server_has_nothing_to_give_back(self):
        self.group(A)
        rid = self.do(A, "dungeon.enter", HOUSE, False)
        got = self.w.apply(self.x.begin, rid, True)
        self.assertEqual((got["oath"], got["sheets"]), (None, {A: self.x.sheet(A)}))
        self.refused("pas la parole", self.x.settle, rid, got["fight"], True, 60, {}, None, "all_standing")
        self.w.apply(self.x.settle, rid, got["fight"], True, 60, {})
        self.assertEqual(self.x.runs[rid].index, 1)

    def test_the_end_of_a_dungeon_is_told_once(self):
        rid = self.swear("all_standing", A, B, C)
        run = self.finish(rid)
        for _ in range(3):
            self.w.apply(self.v_.ended, run)
            self.d.hourly()
        self.assertEqual((self.gems(A), self.v_.reserve(A)[0], len(self.v_.news)), ((0, 0, 3), 2, 1))

    def test_if_the_diamond_cannot_be_born_the_dungeon_is_not_finished(self):
        """Récompense du donjon et diamant naissent dans la même opération : jamais l'un sans l'autre."""
        rid = self.swear("one_breath", A, B, C)
        rooms = len(self.x.runs[rid].rooms)
        for _ in range(rooms - 1):
            self.fight(rid)
        fight = self.w.apply(self.x.begin, rid, True)["fight"]
        keep, self.p.earn = self.p.earn, lambda *a: 1 / 0
        plain = lambda: [{k: v for k, v in x.items() if v != 0} if type(x) is dict else x for x in self.photo()]
        before = plain()
        rows = {p: (0, 0) for p in (A, B, C)}
        with self.assertRaises(ZeroDivisionError):
            self.w.apply(self.x.settle, rid, fight, True, 60, {}, rows, self.x.runs[rid].oath)
        self.assertEqual(plain(), before)
        self.p.earn = keep
        self.w.apply(self.x.settle, rid, fight, True, 60, {}, rows, self.x.runs[rid].oath)
        self.assertEqual(self.gems(A)[2], 2)

    def test_story_mode_gives_no_word(self):
        self.x.failures[A, HOUSE] = 99
        self.group(A)
        self.no(A, "dungeon.enter", HOUSE, True, "alone", text="Personne ne peut jurer cela ici")

    def test_a_rented_team_earns_nothing_for_itself(self):
        """Deux personnes qui l'ont déjà, pour un acheteur : la parole ne se donne même pas."""
        self.keep("one_breath", A, B, C)
        self.group(A, B, E)
        for p in (B, E):
            self.do(p, "dungeon.ready", HOUSE, "one_breath")
        self.no(A, "dungeon.enter", HOUSE, False, "one_breath", text="Trop de personnes ici ont déjà tenu cette parole")


class CodeTest(unittest.TestCase):
    """Ce que le code ne sait pas faire, personne ne peut le lui faire faire."""
    def calls(self, on):
        """Noms des méthodes appelées sur `self.w`, `self.g`… dans tout le dossier."""
        out = {}
        for file in FILES:
            for node in ast.walk(ast.parse(file.read_text("utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == on:
                    out.setdefault(node.func.attr, set()).add(file.name)
        return out

    def test_diamonds_never_touch_gold_or_items(self):
        used = {name for name, files in self.calls("w").items() if files - {"year.py"}}
        self.assertEqual(used, {"apply", "assign", "day_of", "log", "now", "put", "run", "serial", "within"} & used)
        self.assertFalse(used & {"pay", "move", "grant", "after", "count"})

    def test_no_way_to_give_a_diamond_to_someone(self):
        """Aucune méthode de la bourse ne nomme deux comptes."""
        for name in (n for n in dir(Purse) if not n.startswith("__")):
            code = getattr(getattr(Purse, name), "__code__", None)
            names = code.co_varnames[:code.co_argcount] if code else ()
            self.assertLessEqual(sum(n in ("account", "target", "to", "other", "friend", "who") for n in names), 1, name)

    def test_diamonds_are_born_in_two_places_only(self):
        found = []
        for file in FILES:
            for node in ast.walk(ast.parse(file.read_text("utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("_open", "earn", "credit"):
                    found.append((file.name, node.func.attr))
        self.assertEqual(sorted(found), [("purse.py", "_open"), ("purse.py", "_open"), ("vows.py", "earn")])

    def test_no_clock_no_network_no_file_written(self):
        """L'heure vient du monde, et le hasard n'existe pas ici."""
        served = set()
        for file in FILES:
            if 'if __name__ == "__main__":' in file.read_text("utf-8"):       # outil qu'une personne lance, jamais le serveur
                continue
            names = {n.name.split(".")[0] for x in ast.walk(ast.parse(file.read_text("utf-8"))) if isinstance(x, ast.Import) for n in x.names} | \
                    {(x.module or "").split(".")[0] for x in ast.walk(ast.parse(file.read_text("utf-8"))) if isinstance(x, ast.ImportFrom) and not x.level}
            self.assertLessEqual(names, {"collections", "json", "pathlib", "re", "types", "math", ""}, file.name)
            self.assertNotIn("random", file.read_text("utf-8").replace("random_draw", ""))
            served.add(file.stem)
        self.assertEqual(served, {"__init__", "catalog", "purse", "vows", "showcase", "desk"})

    def test_refusals_fit_on_the_screen(self):
        from tools.diamonds.catalog import REFUSAL_MAX
        for file in (f for f in FILES if f.name in ("purse.py", "vows.py", "showcase.py", "desk.py")):
            for node in ast.walk(ast.parse(file.read_text("utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "need":
                    for text in (n.value for n in ast.walk(node.args[1]) if isinstance(n, ast.Constant) and type(n.value) is str):
                        self.assertLessEqual(len(text), REFUSAL_MAX, text)
                        self.assertNotIn("'", text)


if __name__ == "__main__":
    unittest.main()
