"""Casse une règle à la fois, en mémoire, et dit si un essai s'en aperçoit.

    python -m tests.diamonds.broken_rules             toutes les règles
    python -m tests.diamonds.broken_rules vows.py     un seul fichier ; -v dit quel essai a vu chaque règle

Rien n'est écrit sur le disque : chaque essai tourne dans un processus à part, où un seul
fichier de `tools/diamonds` a changé. Une règle `need(...)` ou `ok(...)` y devient toujours
vraie ; une ligne d'un audit ne se plaint plus ; une somme de protections perd un de ses termes.
"""
import ast
import importlib.abc
import importlib.util
import os
from pathlib import Path
import signal
import sys
import unittest

import tools.estate.game                   # noqa: F401  chargé une fois pour tous les essais

FOLDER = Path(__file__).resolve().parents[2] / "tools" / "diamonds"
SUITES = {"catalog": ("catalog",), "check": ("catalog",), "purse": ("purse", "showcase", "attacks", "random"), "showcase": ("showcase", "purse", "attacks", "random"),
          "vows": ("vows", "purse", "attacks", "random"), "desk": ("attacks", "vows", "showcase", "purse"), "measure": ("measure", "catalog"), "year": ("year",)}


def breaks(source):
    """Chaque façon de casser ce fichier : (ligne, ce qui change, source cassée)."""
    lines = source.encode().splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))
    raw, out = source.encode(), []

    def swap(node, new, what):
        a, b = starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset
        out.append((node.lineno, "%s : %s" % (what, " ".join(raw[a:b].decode().split())[:100]), (raw[:a] + new.encode() + raw[b:]).decode()))

    def terms(node, what):
        """Dans « a et b », chaque moitié retirée seule : une règle à deux conditions en vaut deux."""
        if isinstance(node, ast.BoolOp):
            for part in node.values:
                swap(part, "True" if isinstance(node.op, ast.And) else "False", what)
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("need", "ok"):
            swap(node.args[0], "True", "règle retirée")
            terms(node.args[0], "moitié de règle retirée")
        if isinstance(node, ast.FunctionDef) and node.name == "audit":
            for test in (test for x in ast.walk(node) for test in ([x.test] if isinstance(x, ast.If) else x.ifs if isinstance(x, ast.comprehension) else ())):
                swap(test, "False", "audit muet")
                terms(test, "moitié d’audit muette")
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
    """Les essais de ce fichier, dans l'état cassé. Rend ce qui s'en est aperçu, ou rien."""
    sys.meta_path.insert(0, Swap("tools.diamonds." + file.stem, file, source))
    signal.alarm(60)
    try:
        for name in SUITES[file.stem]:
            with open(os.devnull, "w", encoding="utf-8") as quiet:
                result = unittest.TextTestRunner(stream=quiet, failfast=True).run(unittest.defaultTestLoader.loadTestsFromName("tests.diamonds.test_" + name))
            if not result.wasSuccessful():
                return str((result.failures + result.errors)[0][0])
    except Exception as error:
        return "refus au chargement (%s)" % type(error).__name__
    return ""


def together(rows, jobs):
    """Un processus par essai, plusieurs à la fois : rien ne passe de l'un à l'autre."""
    left, running = list(rows), {}
    while left or running:
        while left and len(running) < jobs:
            row = left.pop(0)
            read, write = os.pipe()
            child = os.fork()
            if not child:
                os.close(read)
                os.write(write, trial(row[0], row[3]).encode()[:500])
                os._exit(0)
            os.close(write)
            running[child] = row, read
        child, failed = os.wait()
        row, read = running.pop(child)
        with os.fdopen(read, "rb") as pipe:
            yield row, "sans fin" if failed else pipe.read().decode(errors="replace")


def main(args):
    names, jobs, missed = [a for a in args if a.endswith(".py")], os.cpu_count() or 1, 0
    files = [f for f in sorted(FOLDER.glob("*.py")) if f.stem in SUITES and (not names or f.name in names)]
    # Témoin : sans rien casser, tout doit passer. Sinon chaque règle paraîtrait remarquée.
    wrong = ["%s : %s" % (row[0].name, seen) for row, seen in together([(f, 0, "", f.read_text("utf-8")) for f in files], jobs) if seen]
    if wrong:
        print("Les essais échouent déjà sans rien casser :\n" + "\n".join(wrong))
        return 2
    rows = [(f, *row) for f in files for row in breaks(f.read_text("utf-8"))]
    for (file, line, what, _), seen in together(rows, jobs):
        if not seen:
            missed += 1
        if not seen or "-v" in args:
            print("%s  %s:%d  %s%s" % ("vu    " if seen else "NON VU", file.name, line, what, "  ->  " + seen if seen else ""), flush=True)
    print("%d règles cassées, %d non vues." % (len(rows), missed))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
