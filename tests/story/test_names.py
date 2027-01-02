"""Aucun ancien nom ne s'affiche plus, et aucun nom n'entre sans origine ni sens."""
import ast
import unittest

from tests.story.test_story import DATA, Erreurs
from tools.story import names, texts
from tools.story.data import ROOT, VOIES

QUAI = ROOT / "tools" / "orea_01" / "runtime"
ROLES = {*VOIES, "Sylve"}  # clés du quai, que la carte et les animations lisent


def origin(d, i):
    return next(r for r in d["origins"]["records"] if r["id"] == i)


class Noms(Erreurs):
    def rename(self, d, i, name):
        origin(d, i)["name"] = d["npcs"][i]["name"] = name

    def test_chaque_faute_est_vue(self):
        self.each([
            (lambda d: d["npcs"].update(inconnu={**d["npcs"]["maelys"], "id": "inconnu", "name": "Quelquun"}), "sans origine"),
            (lambda d: d["npcs"]["maelys"].update(name="Relisane"), "différent d'une table à l'autre"),
            (lambda d: d["voies"]["Yin"].update(hero_name="Volte"), "n'a pas le même nom que sa fiche"),
            (lambda d: origin(d, "mount_cliff_mounter_first").update(name="Trotte"), "différent d'une table à l'autre"),
            (lambda d: self.rename(d, "maelys", "Tombejour"), "existe déjà ailleurs"),
            (lambda d: self.rename(d, "maelys", "Pépielle"), "portent le même"),
            (lambda d: self.rename(d, "maelys", "Coudrebrise"), "réservée à les danseuses du vent"),
            (lambda d: self.rename(d, "alizee", "Tairevent"), "réservée à les danseuses du vent"),
            (lambda d: self.rename(d, "mahe", "Vadrouille"), "la règle du genre ne le lirait plus"),
            (lambda d: origin(d, "alva").update(meaning=""), "incomplète"),
            (lambda d: d["origins"]["records"].append({**origin(d, "alva"), "id": "autre", "kind": "mention", "name": "Personne-ici"}), "cités nulle part"),
            (lambda d: d["shown"].update({"quests.json": ("Va voir Maëlys au refuge.",)}), "ancien nom reste dans quests.json"),
            (lambda d: d["shown"].update({"quests.json": ("« MIREL ! » crie quelqu’un.",)}), "ancien nom reste dans quests.json")])

    def test_les_mots_courants_restent_permis(self):
        old = names.forgotten(DATA["origins"])
        for text in ("Nacre changeante", "Une plume tombe. Plume à trois encres", "Marche encore.", "le voyageur", "Kaëlle", "Racinore des Hauts-Fonds", "Un caillou. Caillou."):
            self.assertIsNone(old.search(text), text)
        for text in ("Orsane", "Tiberon Lasc", "chez Néria,", "d’Ysmée", "ORVEN", "Kwang et Yin"):
            self.assertIsNotNone(old.search(text), text)

    def test_les_cles_de_voie_ne_sont_pas_des_textes(self):
        self.assertEqual([*names.shown({"when": {"voie": ["Kwang"]}, "quai_key": "Yin", "text": "Bonjour", "rows": [{"name": "Relisène"}]})], ["Bonjour", "Relisène"])

    def test_la_regle_du_genre_lit_le_nouveau_nom(self):
        self.assertIsNotNone(texts.NEUTRAL_SEEN.search(f"{texts.NEUTRAL} est assis sur la malle."))

    def test_le_quai_affiche_les_memes_noms(self):
        """Les textes du prototype : ni ancien nom, ni nom que les tables ne connaissent pas."""
        old = names.forgotten(DATA["origins"])
        for path in sorted(QUAI.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text("utf-8"))):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value not in ROLES and not node.value.startswith("/Game/"):
                    self.assertIsNone(old.search(node.value), f"{path.name}:{node.lineno}")
        rows = next(ast.literal_eval(n.value) for n in ast.parse((QUAI / "orea_veille.py").read_text("utf-8")).body
                    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "NOMS")
        self.assertLessEqual({name.split(", ")[0] for name in rows.values()}, {n["name"] for n in DATA["npcs"].values()})


if __name__ == "__main__":
    unittest.main()
