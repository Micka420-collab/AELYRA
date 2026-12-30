import re
import subprocess
import sys
import unittest
from pathlib import Path

from tools.interface import donnees, essai, fiche

ROOT = Path(__file__).resolve().parents[2]
TRIALS = ROOT / "native" / "interface" / "preview" / "essais"


class Fiches(unittest.TestCase):
    def test_sheets_are_up_to_date(self):
        run = subprocess.run([sys.executable, "-m", "tools.interface.fiche", "--check"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_every_screen_has_its_five_parts(self):
        stems = set(fiche.SCREENS)
        self.assertEqual(stems, set(donnees.SCREENS))
        self.assertEqual(stems, {p.stem for p in TRIALS.glob("*.js")})
        self.assertLessEqual(stems, set(essai.ORDER), "un écran absent de ORDER n'aurait pas de bouton dans la page")
        names = {fiche.load(s)["screen"] for s in stems}
        known = set(re.findall(r'^\s*\{"(\w+)", make<', (ROOT / "native/interface/screens.cpp").read_text("utf-8"), re.M))
        self.assertEqual(names, known)

    def test_texts_are_readable(self):
        """Aucun texte sous 14 points de maquette, aucun texte cliquable sous 28 points de haut."""
        self.assertGreaterEqual(min(t["size"] for t in fiche.TEXTS.values()), 14)
        for stem in fiche.SCREENS:
            for w, _ in fiche.walk(fiche.load(stem)["root"]):
                slot = w.get("slot", {})
                if w.get("hit") and "h" in slot and w["type"] != "EditableText":
                    self.assertGreaterEqual(min(slot["w"], slot["h"]), 28, f"{stem} : {w['name']}")

    def test_fixed_places_hold_a_line_at_the_largest_text(self):
        """À 130 %, une ligne posée à une place fixe y tient, à 5 points près : l'interligne ne porte pas d'encre."""
        for stem in ("inventaire", "journal"):
            sheet = fiche.load(stem)
            for w, _ in fiche.walk(sheet["root"]):
                if w["type"] == "TextBlock" and "h" in w.get("slot", {}):
                    size = fiche.TEXTS[w["font"]]["size"]
                    self.assertGreaterEqual(w["slot"]["h"] + 5, 1.361 * (size + .3 * min(size, 16)), f"{stem} : {w.get('name', w['text'])}")

    def test_inventory_is_whole_on_a_phone(self):
        """Téléphone droit, 440 points de large : chaque case, onglet et bouton tient entier sur une des pages."""
        source = (TRIALS / "inventaire.js").read_text("utf-8")
        starts = [int(x) for x in re.findall(r"\d+", re.search(r"pages: (\[\[.*?\]\])", source).group(1).replace("Sac 2", ""))]
        self.assertEqual(int(re.search(r"\? (\d) : -1", source).group(1)), len(starts) - 1, "toucher une case mène à la fiche, la dernière page")
        model = next(w for w, _ in fiche.walk(fiche.load("inventaire")["root"]) if w.get("name") == "Maquette")
        seen = 0
        for w in model["children"]:
            slot = w["slot"]
            if w.get("hit") and slot.get("w", 999) <= 440:
                self.assertTrue(any(x <= slot["x"] and slot["x"] + slot["w"] <= x + 440 for x in starts), w["name"])
                seen += 1
        self.assertGreater(seen, 60)

    def test_refusals_exist_in_the_reference(self):
        """Une raison de refus écrite dans une page d'essai doit être celle d'une vraie règle."""
        rules = "".join(p.read_text("utf-8") for d in ("tools/estate", "tools/combat", "tools/story", "native/zone") for p in (ROOT / d).glob("*.*") if p.suffix in (".py", ".cpp"))
        for path in TRIALS.glob("*.js"):
            for text in re.findall(r'return "([^"]+)"', path.read_text("utf-8")):
                self.assertIn(text, rules, f"{path.name} : raison inventée")


if __name__ == "__main__":
    unittest.main()
