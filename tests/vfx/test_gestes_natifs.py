"""Le moteur de gestes du jeu (native/gesture) rend les mêmes poses que tools/vfx/gestes.py, qui sert à écrire les fiches."""
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/vfx"))
import gestes  # noqa: E402
import numpy as np  # noqa: E402

FLAGS = ["-std=c++17", "-O1", "-Wall", "-Wextra", "-Wshadow", "-Werror", "-fno-exceptions", "-ffp-contract=off", "-Inative"]


@unittest.skipUnless(shutil.which("g++"), "g++ absent")
class GestesNatifs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.program = str(Path(cls.folder.name) / "gestes")
        sources = [f"native/gesture/{name}.cpp" for name in ("gesture", "gait", "gesture_test")]
        subprocess.run(["g++", *FLAGS, *sources, "-o", cls.program], cwd=ROOT, check=True)

    def compare(self, size):
        squelette, fiches, dice = gestes.lire_squelette(), gestes.lire_fiches(), random.Random(3)
        corps = gestes.Corps({k: np.array(v) * size for k, v in squelette["repos"].items()})
        asked = [(nom, round(dice.uniform(0, f["cles"][-1]["t"]), 4)) for nom, f in fiches.items() for _ in range(6)]
        told = subprocess.run([self.program, "design/vfx", "pose", str(size)], cwd=ROOT, check=True, capture_output=True, text=True, input="".join(f"{n} {t}\n" for n, t in asked)).stdout.splitlines()
        self.assertEqual(len(told), len(asked))
        for (nom, t), line in zip(asked, told):
            f = fiches[nom]
            r, x, prise, lame, bras, _ = corps.poser(gestes.lire(gestes.melanger(f["cles"]), t), squelette["armes"][f.get("arme", "epee")])
            want = [prise, lame, bras]
            for os_ in squelette["repos"]:
                want += [x[os_], x[os_] + r[os_] @ np.array([.1, .2, .3])]
            # Même ordre des os que l'énumération Joint.
            got = np.array(line.split(), float)
            gap = np.abs(got - np.concatenate(want))
            where = int(gap.argmax()) // 3
            part = (["prise", "lame", "avant-bras"] + [f"{o}{s}" for o in squelette["repos"] for s in ("", " (sens)")])[where]
            self.assertLess(gap.max(), 2e-4, f"{nom} à {t} s, taille {size} : {part} s'écarte de {gap.max():.4f} m")

    def test_meme_corps(self):
        self.compare(1)

    def test_corps_plus_petit(self):
        self.compare(.85)


if __name__ == "__main__":
    unittest.main()
