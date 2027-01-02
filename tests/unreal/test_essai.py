import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tools.unreal import essai as tool
from tools.unreal.pack_plugin import ROOT, PackError

TRIAL = ROOT / "engine/Aelyra/Plugins/Aelyra/Source/AelyraRuntime/Private/AelyraTrial.cpp"


def report(**change):
    times = {"mediane": 11.0, "p95": 14.0, "p99": 19.5, "pire": 40.0}
    out = {"carte": "L_Quai", "ecole": "blade", "fin": "fini", "secondes": 80, "prises": 0, "vue": [1920, 1080], "images": {"nombre": 5000, "valable": True},
           "images_ms": {k: times for k in ("image", "jeu", "dessin", "carte_graphique")},
           "corps": {"pas": 90, "pied_pose_glisse_cm": .3, "images_ou_il_glisse_de_plus_d_un_cm": 0, "oeil_cm_par_image": 12},
           "duels": [{"contre": "Garde de cendre", "gagne": True, "secondes": 9, "coups": 8, "esquives": 1, "coups_recus": 1, "vie": [80, 120]}],
           "techniques": [{"technique": "ab_sword_1", "fois": 3}],
           "carte_sous_les_lieux": [{"lieu": "PlayerStart", "position_m": [-151, -2.2, 79], "regard_deg": 0},
                                    {"lieu": "duel_quay_1", "position_m": [-112.4, 12.5, 78.1], "sol": True, "ecart_au_sol_cm": 2, "navigation": True},
                                    {"lieu": "duel_quay_2", "position_m": [-82, 19.7, 78.1], "sol": True, "ecart_au_sol_cm": 1, "navigation": False}],
           "arrets": [{"camp": "duel_quay_3", "position_m": [-60, 25, 78], "raison": "route fermée"}]}
    out.update(change)
    return out


class Essai(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name) / "Orea"
        self.project.mkdir()
        (self.project / "Orea.uproject").write_text("{}")

    def run_main(self, *words):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["essai", str(self.project), *words]), redirect_stdout(out):
            tool.main()
        return out.getvalue()

    def write(self, school, mode, row):
        file = tool.folder(self.project, school) / (mode + ".json")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(row), "utf-8")
        return file

    def test_the_line_opens_the_game_and_nothing_else(self):
        line = tool.command("C:/Epic Games/UE_5.9", self.project, "/Game/Orea/L_Quai", "axe", "images", 2)
        self.assertIn('"/Game/Orea/L_Quai?game=/Script/AelyraRuntime.AelyraGameMode?Class=axe?Voie=Kwang" -game ', line)
        # Unreal coupe au premier espace si les guillemets entourent tout l'argument.
        self.assertTrue(line.endswith('-ExecCmds="aelyra.essai images duels=2 quitter"'), line)
        self.assertNotIn("images", tool.command("C:/UE", self.project, "/Game/Orea/L_Quai", "axe", "mesures"))

    def test_strange_words_never_reach_the_line(self):
        for level in ("L_Quai", '/Game/L" -ExecCmds="quit', "/Game/../L", ""):
            with self.assertRaises(PackError, msg=level):
                tool.command("C:/UE", self.project, level, "axe", "mesures")
        with self.assertRaises(PackError):
            tool.command("C:/UE", self.project, "/Game/L", "storm", "mesures")

    def test_schools_and_ways_are_those_of_the_data(self):
        data = json.loads((ROOT / "design/data/classes.json").read_text("utf-8"))
        self.assertEqual(set(tool.SCHOOLS), {r["id"] for r in data["records"]})
        self.assertEqual(set(tool.SCHOOLS.values()), {v["quai_key"] for v in data["voies"]})

    def test_it_reads_every_word_the_game_writes(self):
        code = TRIAL.read_text("utf-8")
        self.assertIn('TEXT("aelyra.essai")', code)
        def keys(row):
            for k, v in row.items():
                yield k
                for one in v if isinstance(v, list) else [v]:
                    if isinstance(one, dict):
                        yield from keys(one)
        for key in set(keys(report())):
            self.assertRegex(code, r'\\"%s\\"|TEXT\("%s"\)' % (key, key))

    def test_a_game_that_wrote_nothing_is_not_taken_for_a_success(self):
        old = self.write("blade", "mesures", report())
        with mock.patch.object(tool, "play", return_value=(None, 600)), mock.patch.object(tool, "editor_open", return_value=False):
            said = self.run_main("--moteur", "C:/UE", "--carte", "/Game/L", "--ecoles", "blade", "--passages", "mesures")
        self.assertIn("blade, mesures : rien d'écrit, arrêté", said)
        self.assertNotIn("duels gagnés", said)
        self.assertFalse(old.exists())

    def test_it_says_what_was_seen_and_where_the_map_falls_short(self):
        def fake(line):
            self.write("blade", "mesures", report())
            return 0, 90
        with mock.patch.object(tool, "play", side_effect=fake), mock.patch.object(tool, "editor_open", return_value=False):
            said = self.run_main("--moteur", "C:/UE", "--carte", "/Game/L", "--ecoles", "blade", "--passages", "mesures")
        self.assertIn("blade : 1 duels gagnés sur 1, 1 techniques montrées, fin : fini", said)
        self.assertIn("19.5 au 99e centile", said)
        self.assertIn("route fermée", said)
        self.assertIn("duel_quay_2", said)
        self.assertNotIn("duel_quay_1", said)                # celui-là n'a rien à redire
        self.assertEqual(said.splitlines()[1:], self.run_main("--lire").splitlines())

    def test_it_leaves_an_open_editor_alone(self):
        with mock.patch.object(tool, "play") as play, mock.patch.object(tool, "editor_open", return_value=True), self.assertRaises(SystemExit):
            self.run_main("--moteur", "C:/UE", "--carte", "/Game/L")
        play.assert_not_called()

    def test_it_stops_only_the_game_it_opened(self):
        began = [sys.executable, "-c", "import time; time.sleep(30)"]
        code, spent = tool.play(began, .3)
        self.assertIsNone(code)
        self.assertLess(spent, 10)
        self.assertEqual(tool.play([sys.executable, "-c", "raise SystemExit(3)"])[0], 3)


if __name__ == "__main__":
    unittest.main()
