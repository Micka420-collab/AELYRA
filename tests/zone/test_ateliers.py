import ast
import copy
import json
import unittest
from pathlib import Path

from tools.combat import temper
from tools.combat.reference import Reference
from tools.estate import careful, forge, workshop
from tools.estate.world import Rules
from tools.zone import ateliers


def refusals():
    """Chaque texte que l'atelier de référence peut refuser, lu dans son code, jusqu'au premier mot qui change."""
    def head(node):
        return head(node.left) if isinstance(node, ast.BinOp) else node.value

    calls = (n for m in (workshop, forge, careful) for n in ast.walk(ast.parse(Path(m.__file__).read_text("utf-8"))) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "need")
    return {head(n.args[1]) for n in calls} | {"Quantité invalide", "Or insuffisant", "Il manque : "}


class Ateliers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, cls.rules = Reference.load(), Rules.load()
        cls.data = json.loads(ateliers.FILE.read_text("utf-8"))
        cls.played = [(ask, expect.rpartition(" ")[0]) for case in cls.data["cases"] for ask, expect in zip(case["asks"], case["expect"], strict=True)]

    def won(self, verb):
        return {(ask[4], answer) for ask, answer in self.played if ask[3] == verb and answer[0] != "!"}

    def test_la_version_python_rend_les_reponses_notees(self):
        self.assertEqual(ateliers.verify(self.ref, self.rules, self.data), [], "Après un changement voulu : python -m tools.zone.ateliers --write")

    def test_un_ecart_est_signale(self):
        data = copy.deepcopy(self.data)
        data["cases"][2]["expect"][40] = "work 00000000"
        data["cases"][4]["expect"].pop()
        self.assertEqual(ateliers.verify(self.ref, self.rules, data), ["maitre, demande 41", "fatigue, demande %d" % len(data["cases"][4]["asks"])])

    def test_une_regle_changee_se_voit(self):
        """Chaque réglage de crafts.json que le C++ relit : le bouger d'un cran change au moins une réponse."""
        def nudge(table, key, by=1):
            return lambda c: table(c).__setitem__(key, table(c)[key] + by)

        changes = {
            "fils d'une trempe": nudge(lambda c: c["temper"]["tiers"][2], "threads"),
            "battements d'une trempe": nudge(lambda c: c["temper"]["tiers"][4], "beats"),
            "niveau d'un battement": nudge(lambda c: c["temper"]["beats"][0], "item_level", -1),
            "fils rendus": nudge(lambda c: c["undo"]["threads"], "epic"),
            "part de trempe rendue": nudge(lambda c: c["undo"], "tempered_back_pct", -10),
            "ouvrages par jour": nudge(lambda c: c["work"], "per_day"),
            "fournées": nudge(lambda c: c["work"], "batch_max", -1),
            "gestes": nudge(lambda c: c["work"], "hold"),
            "gestes du métier": nudge(lambda c: c["work"]["hold_at_skill"], 0),
            "forme à atteindre": nudge(lambda c: c["work"]["form_by_skill"], 0, 9),
            "lassitude": nudge(lambda c: c["work"], "again"),
            "hasard des humeurs": nudge(lambda c: c["work"]["moods"][3], "weight"),
            "soin d'une humeur": nudge(lambda c: c["work"]["moods"][1], "care"),
            "geste du bois": nudge(lambda c: c["work"]["signatures"]["woodwork"], "form"),
            "soin d'un rang": nudge(lambda c: c["work"]["grades"][1], "care"),
            "matières rendues": nudge(lambda c: c["work"]["grades"][2], "back_pct", 9),
            "recettes apprises": nudge(lambda c: c["work"]["grades"][3], "practice"),
            "métier d'une ville": lambda c: c["work"]["cities"].update(city_cindre="cooking"),
        }
        kept = self.rules.crafts
        try:
            for what, change in changes.items():
                with self.subTest(what):
                    self.rules.crafts = copy.deepcopy(kept)
                    change(self.rules.crafts)
                    self.assertTrue(ateliers.verify(self.ref, self.rules, self.data))
        finally:
            self.rules.crafts = kept

    def test_les_traces_couvrent_ce_qu_elles_promettent(self):
        said = {answer[1:] for _, answer in self.played if answer[0] == "!"}
        meant = {e[1:] for e in self.data["cases"][0]["expect"] if e[0] == "!"}
        self.assertEqual([text for text in sorted(refusals()) if not any(s.startswith(text) for s in meant)], [], "un refus que la première partie ne joue pas")
        self.assertEqual([s for s in sorted(said) if not any(s.startswith(text) for text in refusals())], [], "un refus inconnu")
        gear = {e["id"] for e in self.rules.equipment["records"] if e["id"] in self.rules.items}
        most = {i: temper.most(self.rules.equipment["temper"], self.rules.items[i]) for i in gear}
        self.assertEqual({recipe for recipe, _ in self.won("craft.make")}, set(self.rules.recipes))
        self.assertGreaterEqual({item for _, item in self.won("forge.temper")}, {"%s_t%d" % (i, t) for i in gear for t in range(1, most[i] + 1)})
        starters = {i for c in self.ref.classes for i in self.ref.starter_gear(c).values()}
        self.assertGreaterEqual({temper.split(item)[0] for item, _ in self.won("forge.undo")}, gear - starters)
        trades = set(self.rules.crafts["work"]["signatures"])
        self.assertEqual({self.rules.recipes[r]["profession"] for r, _ in self.won("work.start")}, trades)
        answers = {answer for ask, answer in self.played if ask[3] in ("work.play", "work.finish")}
        self.assertGreaterEqual(answers, {g["id"] for g in self.rules.crafts["work"]["grades"]})
        self.assertGreaterEqual({ask[4] for ask, _ in self.played if ask[3] == "work.play"}, set(careful.GESTURES))
        self.assertEqual({ask[2] for ask, _ in self.played}, set(range(len(self.data["towns"]))), "chaque ville")


if __name__ == "__main__":
    unittest.main()
