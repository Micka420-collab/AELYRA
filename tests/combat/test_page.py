"""La page de la Trame et l'arène : ce qu'elles supposent des données reste vrai, sans compiler le moteur."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from native.arena import build
from tools.combat.reference import Reference

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "native/arena/trame.html").read_text("utf-8")


def block(name, end=";\n"):
    start = PAGE.index(f"const {name}=")
    return PAGE[start:PAGE.index(end, start)]


class TramePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = Reference.load()
        cls.trees = {t["class_id"]: t for t in json.loads((ROOT / "design/data/talents.json").read_text("utf-8"))["records"]}

    def test_every_class_has_its_weapon_cords_and_first_tree(self):
        for name in ("TINT", "CORD", "POSE", "PLAN", "FIRST"):
            keys = set(re.findall(r"[{,\n ](\w+):[\[{'#]", block(name)))
            self.assertLessEqual(set(self.trees), keys, name)
        for cls, tree in self.trees.items():
            first = re.search(rf"\b{cls}:'(\w+)'", block("FIRST")).group(1)
            self.assertIn(first, {p["id"] for p in tree["patterns"]})
            self.assertEqual(len(tree["branches"]), 3, "la page tend trois cordes")

    def test_every_class_shows_a_weapon_without_any_other_folder(self):
        rows = build.presets(self.ref)
        pictures = build.icons(self.ref, rows, None)
        for cls, kit in self.ref.classes.items():
            own = {kit["starter_weapon"], *(r["gear"].get("weapon") for r in rows[cls])}
            self.assertTrue(own & set(pictures), f"{cls} : aucune image dans docs/readme")

    def test_every_point_has_a_drawing(self):
        drawn = set(re.findall(r"(\w+):'", block("BYSTAT")))
        status = set(re.findall(r"(\w+):'", block("BYSTATUS")))
        deeds = {"shield", "heal", "damage", "gauge", "cooldown", "endurance", "poise", "zone", "status"}
        for tree in self.trees.values():
            for node in tree["nodes"]:
                effect = node["effects"][0]
                if effect["type"] == "stat":
                    self.assertIn(effect["stat"], drawn, node["id"])
                elif effect["type"] == "on":
                    self.assertIn(effect["do"][0]["type"], deeds, node["id"])
                    if effect["do"][0]["type"] == "status":
                        self.assertIn(effect["do"][0]["status"], status, node["id"])

    def test_opponents_exist_and_are_drawn(self):
        figures = build.figures()
        variants = {r["id"]: {v["id"] for v in r.get("variants", [])} for r in json.loads((ROOT / "design/data/creature_combat.json").read_text("utf-8"))["records"]}
        for foe in re.findall(r"'([a-z_]+(?::[a-z]+)?)'", block("FOES", "];\n")):
            creature, _, variant = foe.partition(":")
            self.assertIn(creature, self.ref.creatures)
            self.assertIn(f"\n {creature}(c,", figures)
            if variant:
                self.assertIn(variant, variants[creature])

    def test_shared_drawings_stop_before_the_arena(self):
        figures = build.figures()
        self.assertIn("function hero(", figures)
        self.assertIn("const BEAST={", figures)
        self.assertNotIn("drawUnit", figures)

    def test_pages_take_each_part_once_and_data_cannot_close_the_script(self):
        nasty = build.literal({"text": "</script><script>alert(1)</script>"})
        self.assertNotIn("<", nasty)
        self.assertEqual(json.loads(nasty)["text"], "</script><script>alert(1)</script>")
        parts = {"/*FIGURES*/": build.figures(), "/*ICONS*/{}": "{}", "/*ARENA*/''": "'arene.html'", "/*DATA*/null": nasty, "/*WASM*/": "AAAA"}
        page = build.fill("trame.html", parts)
        for mark in parts:
            self.assertNotIn(mark, page)
        with self.assertRaises(SystemExit):
            build.fill("arena.html", {"/*FIGURES*/": ""})

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_both_scripts_read_as_javascript(self):
        shared = {"/*DATA*/null": "{}", "/*WASM*/": "AAAA"}
        for name, parts in (("arena.html", shared), ("trame.html", {"/*FIGURES*/": build.figures(), "/*ICONS*/{}": "{}", "/*ARENA*/''": "''", **shared})):
            script = re.findall(r"<script[^>]*>(.*?)</script>", build.fill(name, parts), re.S)[-1]
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "page.mjs"
                path.write_text(script, "utf-8")
                run = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, f"{name}\n{run.stderr[-800:]}")


if __name__ == "__main__":
    unittest.main()
