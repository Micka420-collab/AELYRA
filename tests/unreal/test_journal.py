"""Le journal tiré du rapport d'Unreal : rien n'y paraît réussi qui ne l'est pas."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.coordination import fiches
from tools.unreal import journal


def dit(message, type="Info", context=""):
    return {"event": {"type": type, "message": message, "context": context}, "filename": "C:\\Users\\quelqu'un\\Essai.cpp"}


def essai(nom, *entrees, state="Success", errors=0):
    return {"fullTestPath": nom, "state": state, "errors": errors, "warnings": 0, "entries": list(entrees)}


BON = {"succeeded": 1, "succeededWithWarnings": 1, "failed": 0, "notRun": 0, "inProcess": 0, "tests": [
    essai("Aelyra.Terrain", dit("LogLoad: C:\\Users\\quelqu'un\\Carte", context="log"), dit("esquive : 400 cm")),
    essai("Aelyra.Corps", dit("46 techniques : os à 0.00 cm près"))]}


class Journal(unittest.TestCase):
    def test_keeps_names_and_measures_only(self):
        j = journal.resume(BON, "1a2b3c4d")
        self.assertEqual((j["statut"], j["contrôles"], j["échecs"]), ("Réussi", ["Aelyra.Corps", "Aelyra.Terrain"], []))
        self.assertEqual(j["mesures"], ["Aelyra.Corps : 46 techniques : os à 0.00 cm près", "Aelyra.Terrain : esquive : 400 cm"])
        self.assertNotIn("quelqu'un", json.dumps(j, ensure_ascii=False))

    def test_names_no_folder_of_the_machine(self):
        faux = copy.deepcopy(BON)
        faux["tests"].append(essai("Aelyra.Mur", dit("faux ! [C:\\Users\\nom de famille\\jeu\\Mur.cpp(33)]", "Error"), dit("carte D:/Jean/a b/Quai.umap lue"), state="Fail", errors=1))
        j = journal.resume(faux, "1a2b3c4d")
        self.assertEqual(j["échecs"], [{"essai": "Aelyra.Mur", "dit": ["faux ! [Mur.cpp(33)]"]}])
        self.assertIn("Aelyra.Mur : carte Quai.umap lue", j["mesures"])
        for dite, gardee in {r"\\serveur\jean\x.uasset absent": "x.uasset absent", "/home/jean/y.json absent": "y.json absent", r"dans C:\Users\nom": "dans …",
                             r"de C:\Users\nom\ à D:\b\c.dll": "de … à c.dll", "/Game/Orea/SK_A.SK_A": "/Game/Orea/SK_A.SK_A",
                             "12/40 essais à 3.5 m/s, a:b/c": "12/40 essais à 3.5 m/s, a:b/c", "voir https://exemple.org/home/b": "voir https://exemple.org/home/b"}.items():
            self.assertEqual(journal.sans_chemin(dite), gardee)

    def test_never_says_success_for_less(self):
        def sans(**autre):
            return {**copy.deepcopy(BON), **autre}
        rates = [sans(tests=[]), sans(failed=1), sans(notRun=1), sans(inProcess=1), sans(succeeded=0),
                 sans(tests=[BON["tests"][0], essai("Aelyra.Corps", dit("lancé à 7 m", "Error"), state="Fail", errors=1)]),
                 sans(tests=[BON["tests"][0], essai("Aelyra.Corps", state="InProcess")]),
                 sans(tests=[BON["tests"][0], essai("Aelyra.Corps", dit("raté", "Error"), errors=1)])]
        for rapport in rates:
            self.assertEqual(journal.resume(rapport, "1a2b3c4d")["statut"], "Échoué", rapport)
        self.assertEqual(journal.resume(rates[5], "1a2b3c4d")["échecs"], [{"essai": "Aelyra.Corps", "dit": ["lancé à 7 m"]}])

    def test_refuses_doubles_and_loose_commits(self):
        with self.assertRaises(ValueError):
            journal.resume({**BON, "tests": BON["tests"] * 2}, "1a2b3c4d")
        for commit in ("", "main", "1a2b3c", "1A2B3C4D", "1a2b3c4d\n"):
            with self.assertRaises(ValueError):
                journal.resume(BON, commit)

    def test_the_production_state_reads_it(self):
        with tempfile.TemporaryDirectory() as lieu:
            racine = Path(lieu)
            (racine / "index.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(BON).encode())        # Unreal commence par une marque d'ordre
            self.assertEqual(journal.main([str(racine / "index.json"), str(racine / "logs/orea/Plugin-Aelyra.json"), "--commit", "1a2b3c4d"]), 0)
            texte, defaut = fiches.preuve({"moteur": "logs/orea/Plugin-Aelyra.json", "le": "2027-01-02"}, {}, racine)
            self.assertEqual(defaut, "")
            self.assertIn("2 contrôles", texte)
