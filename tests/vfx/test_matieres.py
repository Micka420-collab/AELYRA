"""Les matières et les formes partagées avec Unreal : chaque paire permise se compile, et une faute se voit.

    python -m unittest tests.vfx.test_matieres

Il faut Chrome ou Chromium. Sans navigateur l'essai est sauté, sauf si AELYRA_VFX_NAVIGATEUR=1 l'exige (GitHub).
"""
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/vfx"))
import verifier_matieres as V  # noqa: E402


@unittest.skipUnless(V.navigateur() or os.environ.get("AELYRA_VFX_NAVIGATEUR"), "aucun navigateur sur cette machine")
class Matieres(unittest.TestCase):
    def test_chaque_paire_se_compile(self):
        rendu = V.compiler()
        self.assertEqual(rendu["fautes"], [])
        self.assertEqual(rendu["gl"], 0)
        self.assertGreater(rendu["paires"], 200)

    def test_une_faute_dans_une_matiere_se_voit(self):
        def casser(donnees):
            donnees["hlsl"]["matieres"] = donnees["hlsl"]["matieres"].replace("return", "retrun", 1)
        self.assertTrue(V.compiler(retouche=casser)["fautes"])


if __name__ == "__main__":
    unittest.main()
