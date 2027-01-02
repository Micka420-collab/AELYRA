"""Les lettres des porteurs : une seule partie du jeu range quelque chose sous chacune.

Deux parties écrites le même jour avaient pris la même lettre : l'or des commandes se lisait comme celui de la boutique. Ces essais lisent le code.
"""
import ast
from pathlib import Path
import re
import unittest

from tools.estate.world import HOLDERS, reserved

ROOT = Path(__file__).resolve().parents[2]
OPEN = {letter for letter, (_, writers) in HOLDERS.items() if not writers}         # un personnage et une guilde se nomment partout
# Des clés de tirage du butin, qui ressemblent à un porteur mais n'en sont pas un : rien n'est jamais rangé sous ces noms.
CLAIMS = {("tools/estate/hunt.py", "w:%s"), ("tools/zone/traces.py", "w:%d"), ("tools/zone/traces.py", "p:%s:%d")}


def named(source):
    """Chaque texte du genre « x: » auquel ce code ajoute un nom, ou qu'il cherche au début d'un porteur."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            part = node.left
        elif isinstance(node, ast.JoinedStr):
            part = node.values[0] if node.values else None
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "startswith":
            part = node.args[0]
        else:
            continue
        for leaf in ast.walk(part) if part is not None else ():
            if isinstance(leaf, ast.Constant) and type(leaf.value) is str and re.match(r"[a-z]:", leaf.value):
                yield leaf.value


def strangers(uses):
    """Les lettres prises sans être réservées, ou réservées à quelqu'un d'autre."""
    return sorted({(path, text) for path, text in uses if text[0] not in OPEN and path not in HOLDERS.get(text[0], ("", ()))[1] and (path, text) not in CLAIMS})


def code(root):
    """Tous les porteurs écrits dans tools/, avec leur fichier."""
    return [(path.relative_to(root).as_posix(), text) for path in sorted((root / "tools").rglob("*.py")) if "tests" not in path.parts for text in named(path.read_text("utf-8"))]


class HolderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.uses = code(ROOT)

    def test_a_letter_is_taken_once(self):
        with self.assertRaisesRegex(ValueError, "« o » désigne déjà une commande"):
            reserved(("o", "une commande", "a.py"), ("g", "une guilde"), ("o", "un coffre", "b.py"))
        self.assertTrue(all(re.fullmatch("[a-z]", letter) and what for letter, (what, _) in HOLDERS.items()))

    def test_the_code_keeps_to_the_table(self):
        self.assertEqual(strangers(self.uses), [], "réserve une lettre libre dans HOLDERS, tools/estate/world.py")

    def test_every_letter_serves(self):
        """Une ligne oubliée dans la table bloquerait une lettre pour rien, et cacherait qu'une partie a changé de lettre."""
        used = {(text[0], path) for path, text in self.uses if (path, text) not in CLAIMS}
        zone = ROOT / "native/zone/realm.h"
        used |= {(letter, "native/zone/realm.h") for letter in re.findall(r'return "([a-z]):" \+ key;', zone.read_text("utf-8"))}
        self.assertEqual({(letter, path) for letter, (_, writers) in HOLDERS.items() for path in writers} - used, set())
        self.assertEqual({letter for letter, path in used if path.startswith("native/")} - set(HOLDERS), set())
        for letter, path in used:
            if path.startswith("native/") and letter not in OPEN:
                self.assertIn(path, HOLDERS[letter][1], "le moteur de zone et le serveur de référence rangent la même chose sous la même lettre")

    def test_a_borrowed_letter_is_seen(self):
        """Les trois façons d'écrire un porteur, et celle d'en lire un, sont vues."""
        for source in ('chest = "o:" + who', 'chest = "o:%s" % who', 'chest = f"o:{who}"', 'mine = [h for h in gold if h.startswith("o:")]', 'chest = "z:" + who', 'h.startswith(("o:", "c:"))'):
            self.assertEqual(len(strangers([("tools/estate/new.py", text) for text in named(source)])), 1, source)
        for source in ('who = "c:" + name', 'guild = h.startswith("g:")', 'text = "note : " + who', 'path = "Z:" + name'):
            self.assertEqual(strangers([("tools/estate/new.py", text) for text in named(source)]), [], source)
        self.assertEqual(strangers([("tools/shop/till.py", "o:")]), [])


if __name__ == "__main__":
    unittest.main()
