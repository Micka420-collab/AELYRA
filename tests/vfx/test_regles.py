"""Les effets et les gestes disent la vérité sur les règles : même incantation, et l'arme frappe quand le serveur compte le coup.

    python -m unittest tests.vfx.test_regles

Une technique dont la durée change dans design/data fait échouer cet essai tant que son geste et sa fiche ne sont pas recalés.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
VFX, DATA = ROOT / "design" / "vfx", ROOT / "design" / "data"
MARGIN = .08   # s : au-delà, l'œil voit que le coup et le contact ne vont pas ensemble
TRAVEL = .25   # s : un bond ou une ruée du serveur dure un quart de seconde, le coup tombe pendant ou à l'arrivée
STRIKES = ("lacher", "tintements", "corde_pincee", "envol", "cloche_etouffee")  # repères d'un geste où la technique part


def read(path):
    return json.loads(path.read_text("utf-8"))


def abilities():
    """Les techniques des classes et celles des voies."""
    found = {a["id"]: a for a in read(DATA / "abilities.json")["records"]}
    for path in read(DATA / "classes.json")["voies"]:
        found.update({path[k]["id"]: path[k] for k in ("x", "l")})
    return found


class Regles(unittest.TestCase):
    def test_chaque_fiche_suit_l_incantation_de_la_regle(self):
        known, seen = abilities(), 0
        for sheet in sorted((VFX / "fiches").glob("*.json")):
            for name, effect in read(sheet).get("effets", {}).items():
                if not name.startswith("ab_"):
                    continue
                with self.subTest(effet=name):
                    self.assertIn(name, known, "aucune technique de ce nom dans design/data")
                    cast = known[name]["cast_s"]
                    self.assertEqual(effect.get("incantation", 0), cast, "« incantation » doit valoir cast_s")
                    self.assertTrue(cast > 0 or 0 < effect.get("contact", 0) <= .15, "sans incantation, « contact » dit quand le coup touche : de 0 à 0,15 s")
                    seen += 1
        self.assertGreater(seen, 0)

    def test_chaque_geste_frappe_a_l_instant_de_la_regle(self):
        for name, ability in abilities().items():
            with self.subTest(geste=name):
                path = VFX / "gestes" / f"{name}.json"
                self.assertTrue(path.exists(), "geste absent")
                gesture = read(path)
                marks = gesture.get("reperes", {})
                windows = [tuple(w) for w in gesture.get("coupes", {}).values()]
                for key in STRIKES:
                    value = marks.get(key, [])
                    windows += [tuple(value)] if key == "envol" and value else [(v, v) for v in (value if isinstance(value, list) else [value])]
                self.assertTrue(windows, "ni coupe ni repère de frappe")
                cast = ability["cast_s"]
                moves = any(e["type"] in ("dash", "leap") for e in ability.get("effects", []))
                late = cast + MARGIN + (TRAVEL if moves else 0)
                self.assertTrue(any(a <= late and b >= cast - MARGIN for a, b in windows), f"la règle frappe à {cast} s, le geste à {windows}")
                last = gesture["cles"][-1]["t"]
                self.assertGreaterEqual(last, cast, "le geste finit avant le coup")


if __name__ == "__main__":
    unittest.main()
