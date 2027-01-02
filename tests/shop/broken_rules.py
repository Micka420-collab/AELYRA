"""Casse une règle à la fois, en mémoire, et dit si le contrôle ou les tests s'en aperçoivent.

    python -m tests.shop.broken_rules            toutes les règles
    python -m tests.shop.broken_rules 2/4        la deuxième part sur quatre
    python -m tests.shop.broken_rules till.py    un seul fichier
    python -m tests.shop.broken_rules --fine     aussi chaque comparaison, « et », « ou », « non » et nombre : à lire, car
                                                 certains de ces changements ne changent rien (taille d'un message, d'une mémoire)

Rien n'est écrit sur le disque : chaque essai tourne dans un processus à part, où un
seul fichier de `tools/shop` a changé. Une règle `need(...)` ou `ok(...)`, ou un
invariant de l'audit, y devient « toujours vrai » ; une raison de refuser, dans une
fonction `..._bar`, n'arrive plus jamais.

Un témoin passe d'abord, sans rien casser. Il donne aussi la vitesse de la machine :
un essai n'est dit « sans fin » qu'après trois fois le temps du témoin le plus lent.
Avec un délai fixe, une machine lente échouerait dès le témoin, ou compterait comme
remarquée une règle que personne n'a vue.
"""
import ast
import importlib.abc
import importlib.util
import os
from pathlib import Path
import signal
import sys
import time
import unittest

import tools.estate.game                   # noqa: F401  chargé une fois pour tous les essais

SHOP = Path(__file__).resolve().parents[2] / "tools" / "shop"
SUITES = {"catalog": ("catalog", "attacks", "store", "resale"), "check": ("catalog",), "resale": ("resale", "style", "random"), "till": ("style", "resale", "random")}
SERVER = ("payment", "attacks", "resale", "store", "style", "random")              # les plus rapides d'abord ; aucun ne regarde le contrôle du catalogue
WITNESS = 300                                                                     # secondes laissées au témoin, sur la machine la plus lente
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
        if isinstance(node, ast.FunctionDef) and node.name.endswith("bar"):
            for reason in (n for n in ast.walk(node) if isinstance(n, (ast.If, ast.IfExp))):
                swap(reason.test, "False", "raison de refuser retirée")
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


def trial(file, source, limit):
    """Contrôle puis tests, dans l'état cassé. Rend ce qui s'en est aperçu, ou rien."""
    sys.meta_path.insert(0, Swap("tools.shop." + file.stem, file, source))
    signal.alarm(limit)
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


def together(rows, jobs, limit):
    """Un processus par essai, plusieurs à la fois : rien ne passe de l'un à l'autre. Rend chaque règle, ce qui s'en est aperçu et en combien de secondes."""
    left, running = list(rows), {}
    while left or running:
        while left and len(running) < jobs:
            row = left.pop(0)
            read, write = os.pipe()
            child = os.fork()
            if not child:
                os.close(read)
                os.write(write, trial(row[0], row[3], limit).encode()[:500])
                os._exit(0)
            os.close(write)
            running[child] = row, read, time.monotonic()
        child, failed = os.wait()
        row, read, start = running.pop(child)
        with os.fdopen(read, "rb") as pipe:
            yield row, "sans fin" if failed else pipe.read().decode(errors="replace"), time.monotonic() - start


def main(args):
    fine, names = "--fine" in args, [a for a in args if a.endswith(".py")]
    part, parts = map(int, next((a for a in args if "/" in a), "1/1").split("/"))
    rows = [(file, *row) for file in sorted(SHOP.glob("*.py")) if not names or file.name in names for row in breaks(file, fine)]
    rows, missed, jobs = rows[part - 1::parts], [], os.cpu_count() or 1
    # Témoin : sans rien casser, tout doit passer. Sinon chaque règle paraîtrait remarquée.
    control = list(together([(file, 0, "", file.read_text("utf-8")) for file in sorted({row[0] for row in rows})], jobs, WITNESS))
    wrong = ["%s : %s" % (row[0].name, seen) for row, seen, _ in control if seen]
    if wrong:
        print("Les essais échouent déjà sans rien casser :\n" + "\n".join(wrong))
        return 2
    limit = max(30, int(3 * max((spent for _, _, spent in control), default=0)) + 1)
    print("Témoin passé ; un essai est dit sans fin après %d s." % limit, flush=True)
    for (file, line, what, _), seen, _ in together(rows, jobs, limit):
        if not seen:
            missed.append((file.name, line, what))
            print("NON VU  %s:%d  %s" % missed[-1], flush=True)
        elif "-v" in args:
            print("vu      %s:%d  %s  ->  %s" % (file.name, line, what, seen), flush=True)
    print("%d règles cassées, %d non vues." % (len(rows), len(missed)))
    return 1 if missed and not fine else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
