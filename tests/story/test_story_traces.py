import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.story import traces
from tools.story.data import DATA, ROOT, table
from tools.story.engine import Story

FILE = json.loads(traces.FILE.read_text(encoding="utf-8"))
STORY, CHOICES = Story.load(), table("server_choices")
# Textes que le serveur renvoie au joueur : les deux moteurs doivent les écrire à l'identique.
REFUS = {"Quête inconnue", "Quête déjà terminée", "Quête déjà commencée", "Étape précédente manquante", "Niveau insuffisant", "Quête pas encore ouverte",
         "Le serveur n'a pas encore tranché", "Cette quête suit un autre choix", "Quête non commencée", "Quête en pause : elle appartient à une autre voie",
         "Étape déjà franchie ou pas encore atteinte", "Étape refermée : le monde a changé", "Action déjà comptée ou pas encore attendue", "Équipe trop petite",
         "Choix indisponible", "Cette étape n'attend aucun choix", "Voie ou conviction inconnue"}
VOTES = {"Compte en double", "Compte invalide", "Population invalide", "Option inconnue", "Préparation invalide"}
FLAGS = "-std=c++17 -O1 -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror -fno-exceptions -fno-rtti".split()


class Traces(unittest.TestCase):
    def test_le_moteur_python_rend_les_reponses_notees(self):
        self.assertEqual(traces.verify(STORY, CHOICES, FILE), [], "Après un changement voulu : python -m tools.story.traces --write")

    def test_chaque_refus_apparait(self):
        logs = [row for source in (FILE, *FILE["tales"]) for t in source["traces"] for row in t["log"]]
        self.assertEqual({row[-1][1:] for row in logs if row[-1].startswith("!")}, REFUS)
        self.assertEqual({v["expect"][1:] for v in FILE["votes"] if isinstance(v["expect"], str)}, VOTES)
        self.assertEqual({v["expect"]["reason"] for v in FILE["votes"] if isinstance(v["expect"], dict)}, {"empty", "unready", "tie", "majority"})

    def test_un_ecart_est_signale(self):
        trace = copy.deepcopy(FILE["traces"][0])
        trace["log"][5][-1] = "00000000"
        self.assertIn(" n° 6 ", traces.replay(STORY, trace, set()))
        trace = {**FILE["traces"][0], "end": ""}
        self.assertIn("état final", traces.replay(STORY, trace, set()))

    def test_corriger_une_replique_ne_change_pas_les_traces(self):
        scripts = copy.deepcopy(dict(STORY.scripts))
        for script in scripts.values():
            script["summary"] += "."
            for step in script["steps"]:
                step["objective"] += "."
                for line in step["dialogue"]:
                    line["text"] += "."
        self.assertIsNone(traces.replay(Story(STORY.quests, scripts), FILE["traces"][0], set()))


class Portage(unittest.TestCase):
    def test_le_portage_cpp_rejoue_les_traces(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("g++ absent : le portage C++ des quêtes n'est pas vérifié ici")
        with tempfile.TemporaryDirectory() as folder:
            program, native = Path(folder) / "story_test", ROOT / "native"
            sources = [native / "story" / name for name in ("story.cpp", "story_test.cpp")]
            built = subprocess.run([compiler, *FLAGS, f"-I{native}", *sources, "-o", program], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            played = subprocess.run([program, DATA, traces.FILE], capture_output=True, text=True)
            self.assertEqual(played.returncode, 0, played.stdout + played.stderr)


if __name__ == "__main__":
    unittest.main()
