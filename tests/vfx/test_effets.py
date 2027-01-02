"""Les effets d'attaque : toutes les fiches se chargent, chaque effet se joue du début à la fin à chaque qualité sans nombre
infini ni budget dépassé, et une fiche abîmée est refusée au lieu de planter. Le même programme tient les promesses du moteur :
trois éclats par seconde au plus, une zone de danger jamais retirée, un son joué une seule fois, un ordre stable en foule.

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
    def refused(self, body: dict, reason: str, **sheet):
        """Une fiche écrite de travers est refusée et le message dit pourquoi."""
        path = Path(scratch.name) / "fausse.json"
        path.write_text(json.dumps({"effets": {"faux": body}, **sheet}, ensure_ascii=False), encoding="utf-8")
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
        self.refused({"coup": {"couches": [{**layer, "teinte": [1, 0, 9]}]}}, "entre 0 et 1")
        for wild in (200000, -1e300, "9e5", "3000*200"):
            self.refused({"coup": {"couches": [{**layer, "largeur": wild}]}}, "démesurée" if wild != "9e5" else "faux")
        self.refused({"coup": {"couches": [{"forme": "panneau", "matiere": "pierre", "ou": "pointe", "vie": 0.2}]}}, "ne va que sur un solide")
        self.refused({"coup": {"couches": [{**layer, "matiere": "dechirure"}]}}, "ne va que sur : arc")
        self.refused({"coup": {"couches": [{**layer, "matiere": "couture"}]}}, "se disputent une case")
        arc = {"forme": "arc", "matiere": "sillage", "ou": "coupe", "vie": 0.2}
        self.refused({"geste_nom": "ab_axe_8", "geste": {"couches": [{**arc, "coupe": "chutte"}]}}, "coupe inconnue « chutte »")
        self.refused({"geste_nom": "ab_axe_8", "geste": {"couches": [{**arc, "coupe": 2}]}}, "coupe absente")

    def test_aucune_faute_ne_passe_en_silence(self):
        layer = {"forme": "panneau", "matiere": "lueur", "ou": "buste", "vie": 0.2}
        hit = {"coup": {"couches": [layer]}}
        self.refused(hit, "clé inconnue « efets »", efets={})
        self.refused(hit, "clé inconnue « lampess »", modeles={"m": {"lampess": []}})
        self.refused({"coup": {"couches": [{"modele": "m", "avec": {"tailel": 2}}]}}, "« tailel » ne sert à rien", modeles={"m": {"couches": [{**layer, "rayon": "taille"}]}})
        self.refused({"coup": {"couches": layer}}, "attend une liste")
        self.refused({"coup": {"lampes": [{"ou": "coupe", "coupe": 7}]}}, "coupe absente")
        self.refused({"coup": {"sons": [{"son": "x", "ou": "coupe"}]}}, "coupe absente")
        self.refused({"coup": {"couches": [{**layer, "opacite": "ct"}]}}, "coupe absente")
        for start in ("u+a", "t*.5", "q*.1", "f"):
            self.refused({"coup": {"couches": [{**layer, "de": start}]}}, "ne peut pas dépendre de")
        self.refused({"coup": {"couches": [{**layer, "vie": "a"}]}}, "ne peut pas dépendre de")
        self.refused({"coup": {"couches": [{**layer, "ordre": "5"}]}}, "attend un nombre")
        self.refused({"coup": {"couches": [{**layer, "role": "eclat", "copies": 4, "de": "i*.2"}]}}, "plus de trois éclats en une seconde")

    def test_des_modeles_emboites_ne_remplissent_pas_la_memoire(self):
        """Soixante fois soixante fois soixante couches dans quelques lignes : refusé tout de suite."""
        layer = {"forme": "panneau", "matiere": "lueur"}
        models = {"m0": {"couches": [layer] * 60}, **{f"m{k}": {"lampes": [{}], "couches": [{"modele": f"m{k - 1}"}] * 60} for k in range(1, 4)}}
        self.refused({"coup": {"couches": [{"modele": "m3"}] * 60}}, "trop de", modeles=models)


if __name__ == "__main__":
    unittest.main()
