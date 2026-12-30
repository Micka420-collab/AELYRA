"""Les effets d'attaque : toutes les fiches se chargent, chaque effet se joue du début à la fin à chaque qualité sans nombre
infini ni budget dépassé, et une fiche abîmée est refusée au lieu de planter.

    python -m unittest discover -s tests/vfx -t .
    AELYRA_VFX_MEMOIRE=1 python -m unittest …    le même essai sous contrôle mémoire (ASan et UBSan)
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
VFX, NATIVE = ROOT / "design" / "vfx", ROOT / "native" / "vfx"
FLAGS = ["-std=c++17", "-Wall", "-Wextra", "-Werror", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off"]
MEMORY = ["-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"]
SHEETS = [VFX / "fiches" / "communs.json"] + sorted(p for p in (VFX / "fiches").glob("*.json") if p.name != "communs.json")
scratch = program = None


def setUpModule():
    global scratch, program
    scratch = tempfile.TemporaryDirectory()
    program = Path(scratch.name) / "essai"
    subprocess.run(["g++", *FLAGS, *(MEMORY if os.environ.get("AELYRA_VFX_MEMOIRE") else ["-O2"]), *map(str, sorted(NATIVE.glob("*.cpp"))), "-o", str(program)], check=True)


def tearDownModule():
    scratch.cleanup()


def play(*options, sheets=SHEETS):
    return subprocess.run([str(program), str(VFX), *options, *map(str, sheets)], capture_output=True, text=True, timeout=300)


class Effets(unittest.TestCase):
    def refused(self, body: dict, reason: str):
        """Une fiche écrite de travers est refusée et le message dit pourquoi."""
        path = Path(scratch.name) / "fausse.json"
        path.write_text(json.dumps({"effets": {"faux": body}}, ensure_ascii=False), encoding="utf-8")
        result = play(sheets=[SHEETS[0], path])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(reason, result.stdout)

    def test_chaque_effet_se_joue_en_entier(self):
        result = play()
        self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-4000:])

    def test_une_fiche_abimee_ne_plante_jamais(self):
        result = play("--abime", "600")
        self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-4000:])

    def test_les_erreurs_sont_expliquees(self):
        layer = {"forme": "fil", "matiere": "fil", "ou": "pointe", "vie": 0.2, "jusqua": [1, 0, 0], "largeur": 0.1}
        self.refused({"coup": {"couches": [{**layer, "forme": "nimporte"}]}}, "nimporte")
        self.refused({"coup": {"couches": [{**layer, "largeurr": 1}]}}, "largeurr")
        self.refused({"coup": {"couches": [{**layer, "gain": "2*(t"}]}}, "faux")
        self.refused({"coup": {"couches": [{**layer, "gain": "inconnue+1"}]}}, "inconnue")
        self.refused({"coup": {"couches": [{**layer, "copies": 5000}]}}, "faux")
        self.refused({"coup": {"couches": [{"forme": "panneau", "matiere": "pierre", "ou": "pointe", "vie": 0.2}]}}, "ne va que sur un solide")
        self.refused({"coup": {"couches": [{**layer, "matiere": "dechirure"}]}}, "ne va que sur : arc")
        self.refused({"coup": {"couches": [{**layer, "matiere": "couture"}]}}, "se disputent une case")


if __name__ == "__main__":
    unittest.main()
