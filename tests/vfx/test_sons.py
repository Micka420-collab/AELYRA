"""Les sons d'attaque : chaque recette donne un son sain, toujours le même, et chaque prise réelle a ses droits écrits.

    pip install numpy scipy
    python -m unittest tests.vfx.test_sons

Les prises ne sont pas dans le dépôt : ici les recettes sortent avec leurs seules couches calculées.
"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import wave

os.environ.pop("AELYRA_SONS", None)
RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools/vfx"))
import numpy as np  # noqa: E402
import sons  # noqa: E402

LIBRES = {"CC0-1.0", "PDM-1.0", "CC-BY-3.0", "CC-BY-4.0"}
FICHES = [json.loads(f.read_text("utf-8")) for f in (RACINE / "design/vfx/fiches").glob("*.json")]


def cites(noeud):
    """Tous les sons nommés par les fiches d'effets."""
    if isinstance(noeud, dict):
        if isinstance(noeud.get("son"), str):
            yield noeud["son"]
        for v in noeud.values():
            yield from cites(v)
    elif isinstance(noeud, list):
        for v in noeud:
            yield from cites(v)


class Sons(unittest.TestCase):
    def test_fiches_recettes_et_effets_vont_ensemble(self):
        fiche = set(sons.lire_fiche()["sons"])
        self.assertEqual(fiche, set(sons.RECETTES))
        self.assertEqual(set(cites(FICHES)) - fiche, set(), "sons joués par un effet mais absents de sons.json")

    def test_chaque_son_est_sain_et_ne_depend_pas_du_hasard(self):
        for nom, f in sons.lire_fiche()["sons"].items():
            with self.subTest(nom):
                x = sons.fabriquer(nom)
                self.assertTrue(np.isfinite(x).all())
                self.assertTrue(.6 < np.abs(x).max() <= .895, "la crête, mesurée entre les échantillons, vise 0,89")
                self.assertLess(abs(x.mean()), .01, "courant continu")
                self.assertAlmostEqual(len(x) / sons.SR, f["duree"], delta=.5 * f["duree"] + .05)
        self.assertTrue(np.array_equal(sons.fabriquer("ab_sword_1_impact"), sons.fabriquer("ab_sword_1_impact")))

    def test_chaque_prise_dit_d_ou_elle_vient(self):
        for nom, p in json.loads(sons.PRISES.read_text("utf-8"))["prises"].items():
            with self.subTest(nom):
                self.assertIn(p["licence"], LIBRES)
                self.assertIn(p.get("licence_actuelle", p["licence"]), LIBRES)
                if p["licence"] == "CC0-1.0" and "archive.org" in p["page"] and "sow-blacksmith" in p["page"]:
                    self.assertTrue(p["preuve_cc0"].startswith("https://"), "l'archive dit « domaine public » : le CC0 se prouve sur une autre page")
                self.assertTrue(p["auteur"] and p["titre"] and p["page"].startswith("https://"))
                self.assertRegex(p["empreinte"], re.compile(r"^[0-9a-f]{64}$"))
                self.assertIsInstance(p["ecoutee"], bool)

    def test_une_prise_echangee_est_refusee(self):
        with tempfile.TemporaryDirectory() as d:
            for nom in json.loads(sons.PRISES.read_text("utf-8"))["prises"]:
                with wave.open(f"{d}/{nom}.wav", "wb") as f:
                    f.setnchannels(1), f.setsampwidth(2), f.setframerate(sons.SR), f.writeframes(bytes(200))
            banque, sons.BANQUE = sons.BANQUE, d
            sons.lire_prises.cache_clear()
            try:
                with self.assertRaises(SystemExit):
                    sons.lire_prises()
            finally:
                sons.BANQUE = banque
                sons.lire_prises.cache_clear()


if __name__ == "__main__":
    unittest.main()
