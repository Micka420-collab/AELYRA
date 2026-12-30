"""Casse une règle à la fois, en mémoire, et dit si le contrôle ou les tests s'en aperçoivent.

    python -m tests.shop.broken_rules            toutes les règles
    python -m tests.shop.broken_rules 2/4        la deuxième part sur quatre
    python -m tests.shop.broken_rules --fine     aussi chaque comparaison, « et », « ou », « non » et nombre : à lire, car
                                                 certains de ces changements ne changent rien (taille d'un message, d'une mémoire)

Rien n'est écrit sur le disque : chaque essai tourne dans un processus à part, l'un
après l'autre, où un seul fichier de `tools/shop` a changé. Une règle `need(...)` ou
`ok(...)`, ou un invariant de l'audit, y devient « toujours vrai ».
"""
import ast
import importlib.abc
import importlib.util
import os
from pathlib import Path
import signal
import sys
import unittest

import tools.estate.world                  # noqa: F401  chargé une fois pour tous les essais

SHOP = Path(__file__).resolve().parents[2] / "tools" / "shop"
SUITES = {"catalog": ("catalog", "attacks", "store"), "check": ("catalog",)}       # les autres fichiers ne changent rien au catalogue
SERVER = ("payment", "attacks", "store", "random")                                 # les plus rapides d'abord
SWAPS = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">", ast.Eq: "!=", ast.NotEq: "==", ast.In: "not in", ast.NotIn: "in", ast.Is: "is not", ast.IsNot: "is"}
NAMES = dict(zip(SWAPS, ("<", "<=", ">", ">=", "==", "!=", "in", "not in", "is", "is not")))


def cut(source, node):
    """Début et fin d'un morceau de code, en octets."""
    lines = source.encode().splitlines(keepends=True)
    return sum(map(len, lines[:node.lineno - 1])) + node.col_offset, sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset


def breaks(file, fine):
    """Chaque façon de casser ce fichier : (ligne, ce qui change, source cassée)."""
    source = file.read_text("utf-8")
    raw, tree, out = source.encode(), ast.parse(source), []

    def swap(node, new, what):
        a, b = cut(source, node)
        out.append((node.lineno, "%s : %s" % (what, raw[a:b].decode().replace("\n", " ")[:90]), (raw[:a] + new.encode() + raw[b:]).decode()))

    def part(node):
        a, b = cut(source, node)
        return "(" + raw[a:b].decode() + ")"
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("need", "ok"):
            swap(node.args[0], "True", "règle retirée")
        if isinstance(node, ast.FunctionDef) and node.name == "audit":
            for table in (n.value for n in ast.walk(node) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict) and len(n.value.keys) > 5):
                for value in table.values:
                    swap(value, "True", "invariant retiré")
        if not fine or id(node) in docs:
            continue
        if isinstance(node, ast.Compare):
            terms = [node.left, *node.comparators]
            for i, op in enumerate(node.ops):
                text = part(terms[0])
                for j, other in enumerate(node.ops):
                    text += " " + (SWAPS if i == j else NAMES)[type(other)] + " " + part(terms[j + 1])
                swap(node, "(" + text + ")", "comparaison %d inversée" % (i + 1))
        elif isinstance(node, ast.BoolOp):
            swap(node, "(" + (" or " if isinstance(node.op, ast.And) else " and ").join(map(part, node.values)) + ")", "« et » et « ou » échangés")
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            swap(node, part(node.operand), "« non » retiré")
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            swap(node, str(node.value + 1), "nombre changé")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("min", "max"):
            swap(node.func, "max" if node.func.id == "min" else "min", "min et max échangés")
    return out


class Swap(importlib.abc.MetaPathFinder, importlib.abc.SourceLoader):
    """Donne la source cassée à la place du fichier."""

    def __init__(self, name, file, source):
        self.name, self.file, self.source = name, str(file), source

    def find_spec(self, name, path, target=None):
        return importlib.util.spec_from_file_location(name, self.file, loader=self) if name == self.name else None

    def get_filename(self, name):
        return self.file

    def get_data(self, path):
        return self.source.encode()


def trial(file, source):
    """Contrôle puis tests, dans l'état cassé. Rend ce qui s'en est aperçu, ou rien."""
    sys.meta_path.insert(0, Swap("tools.shop." + file.stem, file, source))
    signal.alarm(50)
    try:
        if file.stem in SUITES:
            from tools.shop.catalog import Catalog
            from tools.shop.check import problems
            if problems(Catalog.load()):
                return "contrôle"
        for name in SUITES.get(file.stem, SERVER):
            result = unittest.TextTestRunner(stream=open(os.devnull, "w"), failfast=True).run(unittest.defaultTestLoader.loadTestsFromName("tests.shop.test_" + name))
            if not result.wasSuccessful():
                return "test %s" % (result.failures + result.errors)[0][0]
    except Exception as error:
        return "refus au chargement (%s)" % type(error).__name__
    return ""


def alone(file, source):
    """Un processus par essai : rien ne passe de l'un à l'autre."""
    read, write = os.pipe()
    child = os.fork()
    if not child:
        os.close(read)
        os.write(write, trial(file, source).encode()[:500])
        os._exit(0)
    os.close(write)
    with os.fdopen(read, "rb") as pipe:
        seen = pipe.read().decode(errors="replace")
    return "sans fin" if os.waitpid(child, 0)[1] else seen


def main(args):
    fine = "--fine" in args
    part, parts = map(int, next((a for a in args if "/" in a), "1/1").split("/"))
    rows = [(file, *row) for file in sorted(SHOP.glob("*.py")) for row in breaks(file, fine)]
    rows, missed = rows[part - 1::parts], []
    for file, line, what, source in rows:
        seen = alone(file, source)
        if not seen:
            missed.append((file.name, line, what))
            print("NON VU  %s:%d  %s" % missed[-1], flush=True)
        elif "-v" in args:
            print("vu      %s:%d  %s  ->  %s" % (file.name, line, what, seen), flush=True)
    print("%d règles cassées, %d non vues." % (len(rows), len(missed)))
    return 1 if missed and not fine else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
