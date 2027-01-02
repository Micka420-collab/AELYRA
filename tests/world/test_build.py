"""La fabrique du moteur : autant de compilateurs à la fois que de cœurs, jamais plus, et un refus qui nomme chaque fichier fautif.

Un faux compilateur remplace le vrai : il compte ceux qui travaillent en même temps que lui et refuse les fichiers qui le demandent.
"""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from tools.world import build

FAKE = """
import os, sys, time
from pathlib import Path
args, here = sys.argv[1:], Path(__file__).parent
out = Path(args[args.index("-o") + 1])
if "-c" not in args:
    out.write_text("".join(Path(a).read_text() for a in args[:args.index("-o")]))
    sys.exit()
source = Path(args[args.index("-c") + 1])
mine = here / "busy" / str(os.getpid())
mine.touch()
(here / "seen" / source.stem).write_text(str(len(list(mine.parent.iterdir()))))
time.sleep(.15)
mine.unlink()
out.write_text(source.stem + " ")
sys.exit("refus" in source.read_text())
"""


class BuildTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.here = Path(folder.name)
        for name in ("busy", "seen"):
            (self.here / name).mkdir()
        (self.here / "fake.py").write_text(FAKE, "utf-8")
        self.command = [sys.executable, str(self.here / "fake.py")]

    def sources(self, *texts: str) -> list[Path]:
        files = [self.here / f"f{i}.cpp" for i in range(len(texts))]
        for file, text in zip(files, texts):
            file.write_text(text, "utf-8")
        return files

    def test_never_more_compilers_than_cores(self):
        files = self.sources(*["x" * n for n in range(1, 13)])
        for cores in (1, 3):
            with self.subTest(cores=cores), mock.patch("os.cpu_count", return_value=cores):
                build.compile_all(self.command, files, {self.here / "all": set(), self.here / "less": {"f0", "f4"}}, self.command)
                together = [int(f.read_text()) for f in (self.here / "seen").iterdir()]
                self.assertEqual(len(together), len(files))
                self.assertLessEqual(max(together), cores)
                self.assertEqual((self.here / "all").read_text().split(), [f.stem for f in files])                            # l'ordre d'assemblage reste celui de la liste
                self.assertEqual((self.here / "less").read_text().split(), [f.stem for f in files if f.stem not in ("f0", "f4")])

    def test_every_refused_file_is_named(self):
        files = self.sources("bon", "refus", "bon", "un plus long refus")
        with self.assertRaises(SystemExit) as caught:
            build.compile_all(self.command, files, {self.here / "all": set()}, self.command)
        self.assertEqual(str(caught.exception), "compilation refusée : f1.cpp, f3.cpp")
        self.assertFalse((self.here / "all").exists())


if __name__ == "__main__":
    unittest.main()
