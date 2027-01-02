"""La marche d'Oréa : ses promesses, et l'accord de ses deux écritures, Python et C++.

    python -m unittest tests.scenes.test_pas
"""
import contextlib
import io
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools" / "scenes"))
import pas  # noqa: E402

DRAPEAUX = ["-std=c++17", "-Wall", "-Wextra", "-Wconversion", "-Wshadow", "-Werror", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off"]
MEMOIRE = ["-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]


class Marche(unittest.TestCase):
    def test_promesses(self):
        with contextlib.redirect_stdout(io.StringIO()):
            pas.verifier()

    def test_un_arret_entre_deux_pas_est_refuse(self):
        self.assertRaises(ValueError, pas.Marche, 81.)

    def test_python_et_cpp_disent_pareil(self):
        g = random.Random(813)
        demandes = []
        for i in range(4000):
            halt = g.choice([None, 0., 8., 80., 400.])
            pres = g.choice([0., halt or 80., 8. * g.randrange(60)])
            t = g.choice([g.uniform(0, 420), pres + g.uniform(-1, 11), pres, pres + g.choice([-1e-9, 1e-9, .1, -.35, .7, 10.])])
            demandes.append((halt, t, g.uniform(-190, -110), g.uniform(.05, 3), g.choice([0., .3, g.uniform(0, 2)]), g.uniform(.01, .5)))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "check"
            subprocess.run([os.environ.get("CXX", "g++"), *DRAPEAUX, *(MEMOIRE if os.environ.get("AELYRA_SCENES_MEMOIRE") else ["-O2"]), str(RACINE / "native" / "scenes" / "check.cpp"), "-o", str(p)], check=True)
            entree = "".join(" ".join(repr(math.nan if v is None else v) for v in q) + "\n" for q in demandes)
            sortie = subprocess.run([str(p)], input=entree, capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
        self.assertEqual(len(sortie), len(demandes))
        noms = ("age", "onde", "balance", "hauteur", "roulis", "genoux", "souffle", "rond", "force", "rond du bord", "force du bord")
        for (halt, t, x, longueur, retard, rayon), ligne in zip(demandes, sortie):
            m = pas.Marche(halt)
            attendu = (m.age(t), m.onde(x), m.balance(t, longueur), m.hauteur(t), m.roulis(t), m.genoux(t, retard), m.souffle(t), *pas.rond(retard, rayon, True), *pas.rond(retard, rayon, False))
            for nom, a, b in zip(noms, attendu, map(float, ligne.split())):
                self.assertAlmostEqual(a, b, delta=1e-9 * max(1, abs(a)), msg=f"{nom} à t={t!r}, arrêt={halt}")


if __name__ == "__main__":
    unittest.main()
