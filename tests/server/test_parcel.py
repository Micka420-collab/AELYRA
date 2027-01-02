"""Le paquet du jeu : le grand livre y trouve tout ce qu'il appelle, et rien de plus n'y entre."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from server.licences import accepted
from server.parcel import ROOT, needs

TRIAL = "tests/server/chaos.py"


class Parcel(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)

    def test_les_appels_se_suivent_meme_caches_dans_une_fonction(self):
        for name, text in {"a/__init__.py": "", "a/b.py": "import json\nfrom . import c\ndef f():\n    from ..z.y import x\n    import w\n", "a/c.py": "import a.b", "z/y/__init__.py": "x = 1",
                           "w.py": "", "a/dehors.py": "import q", "q.py": "", "json.txt": ""}.items():
            (self.d / name).parent.mkdir(parents=True, exist_ok=True)
            (self.d / name).write_text(text)
        self.assertEqual(needs("a/b.py", self.d), ["a/__init__.py", "a/b.py", "a/c.py", "w.py", "z/y/__init__.py"])

    def test_le_grand_livre_tourne_avec_le_seul_paquet(self):
        """Toutes les demandes, au hasard, dans un dossier qui ne contient que le paquet et l'essai lui-même."""
        here, trial = needs(), needs(TRIAL)
        self.assertEqual([f for f in trial if f not in here and not f.startswith("tests/")], [], "l'essai apporterait lui-même une règle oubliée")
        for f in {*here, *trial, "server/contract.json"}:
            (self.d / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, self.d / f)
        shutil.copytree(ROOT / "design/data", self.d / "design/data")
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        done = subprocess.run([sys.executable, "-s", "-m", "tests.server.chaos", "5", "1500"], cwd=self.d, env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:])

    def test_les_ateliers_restent_dehors(self):
        self.assertFalse([f for f in needs() if not f.endswith(".py") or "/tests/" in f or f.startswith("tests/") or Path(f).stem in ("check", "simulate", "measure", "pages", "art")])

    def test_une_regle_changee_rejoue_ces_essais(self):
        """Un dossier de règles absent de la série de GitHub changerait le jeu sans que personne n'essaie le serveur."""
        text = (ROOT / ".github/workflows/server-validation.yml").read_text("utf-8")
        for folder in {"/".join(f.split("/")[:2]) if f.startswith("tools/") else "server" for f in needs()}:
            self.assertEqual(text.count("      - %s/**\n" % folder), 2, folder)

    def test_une_licence_se_lit_ou_se_refuse(self):
        for text in ("MIT OR Apache-2.0", "MIT/Apache-2.0", "(MIT OR GPL-3.0) AND ISC", "GPL-3.0 OR (ISC AND MIT)", "Apache-2.0 WITH LLVM-exception"):
            self.assertTrue(accepted(text), text)
        for text in ("GPL-3.0", "MIT AND GPL-3.0", "", None, "MIT OR", "(MIT", "MIT)", "GPL-2.0 WITH Classpath-exception-2.0"):
            self.assertFalse(accepted(text), text)


if __name__ == "__main__":
    unittest.main()
