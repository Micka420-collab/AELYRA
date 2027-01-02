import ast
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.combat.reference import Reference
from tools.estate.world import Rules
from tools.zone import ateliers, traces

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "tools" / "orea_01" / "runtime"
REALM = json.loads((ROOT / "design" / "data" / "realm.json").read_text("utf-8"))
FLAGS = "-std=c++17 -O1 -Wall -Wextra -Wshadow -Werror -fno-exceptions -fno-rtti -ffp-contract=off".split()


class Traces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, cls.rules = Reference.load(), Rules.load()
        cls.data = json.loads(traces.FILE.read_text("utf-8"))

    def test_la_version_python_rend_les_reponses_notees(self):
        self.assertEqual(traces.verify(self.ref, self.rules, self.data), [], "Après un changement voulu : python -m tools.zone.traces --write")

    def test_un_ecart_est_signale(self):
        data = copy.deepcopy(self.data)
        data["ledger"][0]["expect"][40] = "00000000"
        data["purse"][2]["expect"][7] += 1
        self.assertEqual(traces.verify(self.ref, self.rules, data), ["ledger, echanges", "purse, miettes"])

    def test_les_traces_couvrent_ce_qu_elles_promettent(self):
        claims = [c[2] for case in self.data["loot"] for c in case["claims"]]
        self.assertGreaterEqual(set(claims), set(self.ref.loot_by_creature))
        refused = {re.sub(r" : .*|[0-9a-f]{8}$", "", a[1:]) for a in self.data["ledger"][0]["expect"] if a.startswith("!")}
        self.assertEqual(refused, {"Objet inconnu", "Quantité invalide", "Or insuffisant", "Il manque"})
        self.assertIn(0, self.data["purse"][1]["expect"][-40:])      # bourse vide

    def test_le_moteur_cpp_rejoue_les_traces(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("g++ absent : le moteur de zone n'est pas vérifié ici")
        native = ROOT / "native"
        sources = [*(native / "combat" / (n + ".cpp") for n in ("combat", "reference", "talents")), native / "story" / "story.cpp",
                   *(native / "zone" / (n + ".cpp") for n in ("ledger", "loot", "craft", "library", "realm", "workshop", "falls", "trace_test"))]
        with tempfile.TemporaryDirectory() as folder:
            jobs = [subprocess.Popen([compiler, *FLAGS, "-I%s" % native, "-c", s, "-o", Path(folder) / (s.stem + ".o")], stderr=subprocess.PIPE, text=True) for s in sources]
            errors = [job.communicate()[1] for job in jobs]
            self.assertEqual([job.returncode for job in jobs], [0] * len(jobs), "\n".join(errors))
            program = Path(folder) / "trace_test"
            subprocess.run([compiler, *sorted(Path(folder).glob("*.o")), "-o", program], check=True)
            played = subprocess.run([program, ROOT / "design" / "data", traces.FILE, ateliers.FILE], capture_output=True, text=True)
            self.assertEqual(played.returncode, 0, played.stdout + played.stderr)


class Quai(unittest.TestCase):
    """Ce que le quai jouable en Python fixe déjà reste vrai dans les règles que lit le C++."""

    @classmethod
    def setUpClass(cls):
        cls.play = ast.parse((RUNTIME / "orea_play.py").read_text("utf-8"))
        cls.kinds = {k["id"]: k for k in REALM["interact"]["kinds"]}

    def function(self, name):
        return next(n for n in ast.walk(self.play) if isinstance(n, ast.FunctionDef) and n.name == name)

    def numbers(self, name):
        return {n.value for n in ast.walk(self.function(name)) if isinstance(n, ast.Constant) and type(n.value) in (int, float)}

    def test_portees_et_priorites(self):
        reach = {n.args[0].value: n.args[-1].value for n in ast.walk(self.function("focus"))
                 if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "consider"}
        ours = {"loot": "loot", "buy": "door", "store": "chest", "parler": "npc", "indice": "clue"}
        self.assertEqual({k: self.kinds[v]["radius_m"] for k, v in ours.items()}, {k: reach[k] for k in ours})
        # Le butin et les portes gardent la priorité sur les personnes et les indices.
        self.assertLess(max(self.kinds[k]["priority"] for k in ("loot", "door", "chest")), min(self.kinds[k]["priority"] for k in ("npc", "clue")))

    def test_portes_et_coffres(self):
        door = REALM["door"]
        rules = ast.parse((RUNTIME / "orea_rules.py").read_text("utf-8"))
        hinge = next(n for n in rules.body if isinstance(n, ast.FunctionDef) and n.name == "hinge")
        _, opening, back = ast.literal_eval(hinge.body[-1].value)       # la porte sans étiquette, celle que lit aussi le C++
        self.assertEqual((opening, back), (door["angle_deg"], door["hinge_m"] * 100))
        self.assertIn(door["swing_s"], self.numbers("animate"))
        self.assertIn(REALM["chest"]["open_s"], self.numbers("draw_loot"))

    def test_course_et_denivele(self):
        tree = ast.parse((RUNTIME / "orea_collection.py").read_text("utf-8"))
        course = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "COURSE")
        sprint = REALM["move"]["sprint"]
        self.assertEqual((sprint["default"], sprint["blade"], sprint["axe"]), (course["aube"], course["aube"], course["marees"]))
        voies = (RUNTIME / "orea_voies.py").read_text("utf-8")
        self.assertIn("abs(dz)<=%d" % round(REALM["reach"]["height_m"] * 100), voies)

    def test_techniques_des_voies(self):
        sys.path.insert(0, str(RUNTIME))
        try:
            from orea_voies import VOIES
        finally:
            sys.path.pop(0)
        ours = {v["quai_key"]: v for v in json.loads((ROOT / "design" / "data" / "classes.json").read_text("utf-8"))["voies"]}
        self.assertEqual(set(ours), set(VOIES))
        for name, voie in VOIES.items():
            with self.subTest(name):
                v, x, strike = ours[name], ours[name]["x"], ours[name]["l"]
                self.assertEqual((v["hero_name"], v["name"], v["speed_mult"], x["name"], x["cooldown_s"]), (voie.nom, voie.classe, voie.vitesse, voie.technique, voie.delai))
                self.assertEqual((strike["name"], strike["cooldown_s"], strike["range_m"], strike["power_pct"]),
                                 (voie.frappe, voie.recharge, voie.portee, voie.degats * 100))


if __name__ == "__main__":
    unittest.main()
