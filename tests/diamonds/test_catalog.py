"""Les données : une forme fermée, et chaque règle du contrôle vue quand on la casse."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tests.diamonds.base import REAL, REF, raw
from tools.diamonds import check, measure
from tools.diamonds.catalog import DATA, RULES_THAT_PROTECT, SHAPE, Catalog, dump, shape, strict_json
from tools.estate.world import Refused


class RealDataTest(unittest.TestCase):
    def test_the_data_is_sound(self):
        self.assertEqual(check.problems(Catalog.load(), REF), [])

    def test_the_file_is_written_one_way_only(self):
        self.assertEqual(dump(REAL), DATA.read_text("utf-8"))
        self.assertEqual(strict_json(dump(REAL)), REAL)

    def test_nothing_is_on_sale_yet(self):
        c = Catalog.load()
        self.assertFalse(c.open)
        self.assertEqual([i for i in c.objects if c.on_sale(i)], [])

    def test_everything_in_the_window_can_be_earned_by_playing(self):
        c = Catalog.load()
        always = sum(n for d, row in c.pays.items() for i, n in row.items() if not c.words[i]["weekly"])
        weekly = sum(c.pays[d][i] for d, i in c.weeks)
        self.assertGreaterEqual(always + weekly, sum(x["price"] for x in c.objects.values()))

    def test_the_price_follows_the_difficulty(self):
        c = Catalog.load()
        for d, row in c.doors.items():
            for a, x in row["success"].items():
                for b, y in row["success"].items():
                    if sum(x) // 2 < sum(y) // 2 and c.pays[d].get(a) and c.pays[d].get(b):
                        self.assertGreaterEqual(c.pays[d][a], c.pays[d][b], (d, a, b))

    def test_no_object_gives_strength(self):
        """Forme fermée : il n'existe aucune clé où ranger un bonus."""
        self.assertEqual(set(SHAPE["objects"][0]), {"id", "name", "text", "kind", "price", "earned_only", "state", "does", "traits", "rejected", "source?", "rights_review?"})


class ShapeTest(unittest.TestCase):
    def refuses(self, change, text=""):
        rows = raw()
        change(rows)
        with self.assertRaises(Refused) as caught:
            Catalog(rows)
        self.assertIn(text, str(caught.exception))

    def test_rules_that_protect_players_are_not_settings(self):
        """Aucune de ces lignes ne se change dans les données : il faut changer le code, et cela se voit à la relecture."""
        other = {"power": "small", "owned_by": "character", "sold_to": "everyone"}
        for key, value in RULES_THAT_PROTECT.items():
            self.refuses(lambda r: r["rules"].update({key: other.get(key, not value)}), key)
            self.refuses(lambda r: r["rules"].pop(key), key)

    def test_unknown_keys_have_no_place(self):
        for change in (lambda r: r.update(bonus=1), lambda r: r["rules"].update(double_weekend=True), lambda r: r["objects"][0].update(stats={"hp": 5}), lambda r: r["objects"][0].update(until="2027-02-01"), lambda r: r["objects"][0].update(chance=5),
                       lambda r: r["words"][0].update(expires=True), lambda r: r["doors"][0].update(bonus=2), lambda r: r["place"].update(door="secret"), lambda r: r["bands"][0].update(gold=5)):
            self.refuses(change, "clé inconnue ou absente")

    def test_types_are_strict(self):
        for change in (lambda r: r.update(open=1), lambda r: r.update(schema_version=True), lambda r: r["rules"].update(dry_h=72.0), lambda r: r["rules"].update(words_kept=99), lambda r: r["rules"].update(return_days=13), lambda r: r["rules"].update(price_cents=0),
                       lambda r: r["objects"][0].update(price=0), lambda r: r["objects"][0].update(price="5"), lambda r: r["objects"][0].update(name="Un nom beaucoup trop long pour l’écran"), lambda r: r["objects"][0].update(name="Cape  double"),
                       lambda r: r["objects"][0].update(name="Сape"), lambda r: r["objects"][0].update(name="Ca\u200bpe"), lambda r: r["objects"][0].update(kind="weapon"), lambda r: r["objects"][0].update(state="done"), lambda r: r.update(words=[]), lambda r: r.update(words={}),
                       lambda r: r["words"][0].update(parts=["no_jump"]), lambda r: r["doors"][0].update(strength_percent=101), lambda r: r["doors"][0].update(success={}), lambda r: r["doors"][0]["success"].update(alone=[101, 5]), lambda r: r["doors"][0]["success"].update(alone=[5]),
                       lambda r: r["weeks"].append(["dg_breach"]), lambda r: r["measured"].update(players="real"), lambda r: r["measured"].update(on="hier"), lambda r: r["objects"][0].update(id="Cape"), lambda r: r["place"].update(npc_id=4)):
            self.refuses(change)

    def test_ids_are_unique(self):
        for table in ("words", "doors", "objects", "parts"):
            self.refuses(lambda r: r[table].append(copy.deepcopy(r[table][0])), "en double")

    def test_json_without_surprise(self):
        for text in ('{"a": 1, "a": 2}', '{"a": 1.5}', '{"a": NaN}', '{"a": 1e3}', "{", "[" * 100000):
            with self.assertRaises(Refused):
                strict_json(text)

    def test_a_shape_compares_everything(self):
        for value, form in (({"a": 1}, {"a": 2}), ({"a": 1}, {"a": True}), ([], [1]), ({}, {"a": 1}), ({"a": 1, "b": 1}, {"a": 1}), ("x", 1), ([1, 2], [1]), (5, {"a": 1}), (5, [1]), ({"a": 1}, [1]), ("x", [1])):
            with self.assertRaises(Refused):
                shape(value, form, "essai")
        shape({"a": 1}, {"a": 1, "b?": 2}, "essai")


class CheckTest(unittest.TestCase):
    """Le contrôle se contrôle : chaque faute, seule, est vue, et nommée."""
    def sees(self, change, text):
        rows = copy.deepcopy(REAL)
        change(rows)
        found = check.problems(Catalog(rows), REF)
        self.assertTrue(any(text in x for x in found), (text, found[:4]))

    def word(self, rows, word_id):
        return next(w for w in rows["words"] if w["id"] == word_id)

    def door(self, rows, door_id="dg_breach"):
        return next(d for d in rows["doors"] if d["id"] == door_id)

    def test_words(self):
        self.sees(lambda r: r["parts"].pop(), "un texte pour chaque partie")
        self.sees(lambda r: self.word(r, "fasting").update(parts=["no_defeat"]), "deux paroles demandent la même chose")
        self.sees(lambda r: self.word(r, "fasting").update(name="Tous  Debout !".replace("  ", " ")), "deux paroles portent le même nom")
        for parts in (["alone", "one_less"], ["no_fall", "no_fall"]):
            self.sees(lambda r: self.word(r, "alone").update(parts=parts), "parties en double ou contraires")
        self.sees(lambda r: self.word(r, "before_relief").update(text="Tous les combats, vite."), "le temps se dit dans le texte")
        self.sees(lambda r: self.word(r, "alone").update(text="En moins de {temps}."), "le temps se dit dans le texte")
        self.sees(lambda r: self.word(r, "before_relief").update(text="a" * 112 + " {temps}"), "texte trop long une fois le temps écrit")
        self.sees(lambda r: [d["success"].update(alone=[0, 0]) for d in r["doors"]], "aucune porte ne la propose")

    def test_bands(self):
        self.sees(lambda r: r["bands"].reverse(), "les paliers descendent")
        self.sees(lambda r: r["bands"].pop(), "les paliers descendent")
        self.sees(lambda r: r["bands"].insert(1, r["bands"].pop(2)), "les paliers descendent")
        self.sees(lambda r: r["bands"].insert(1, {"least_percent": 84, "diamonds": 0}), "ne rapporte rien")
        self.sees(lambda r: r["bands"][0].update(diamonds=1), "ne rapporte rien")
        self.sees(lambda r: r["bands"][2].update(diamonds=9), "plus c’est dur")

    def test_doors(self):
        self.sees(lambda r: r["doors"].pop(), "chaque donjon a sa porte")
        self.sees(lambda r: self.door(r).update(id="dg_nowhere"), "chaque donjon a sa porte")
        self.sees(lambda r: self.door(r)["success"].pop("alone"), "il manque la réussite")
        self.sees(lambda r: self.door(r)["success"].update(one_breath=[10, 60]), "plus facile aux joueurs ordinaires")
        self.sees(lambda r: self.word(r, "one_breath").update(name="D’un seul souffle et sans rire"[:28]) or self.word(r, "one_breath").update(name="Sans s’arrêter une seule fois"[:28]) or self.long_name(r), "gravure trop longue")
        self.sees(lambda r: self.door(r).update(success={w["id"]: [50, 30] if w["weekly"] else [0, 0] for w in r["words"]}), "aucune parole à donner avant que les semaines passent")

    def long_name(self, r):
        # Les noms de donjon les plus longs et un nom de parole à la limite ne tiennent plus sur la pierre.
        longest = max(REF.dungeons.values(), key=lambda d: len(d["name"]))["name"]
        check.ENGRAVING_MAX, self.keep = len("Sans s’arrêter une seule foi · " + longest) - 1, check.ENGRAVING_MAX
        self.addCleanup(lambda: setattr(check, "ENGRAVING_MAX", self.keep))

    def test_weeks(self):
        self.sees(lambda r: r["weeks"].pop(), "cinquante-deux semaines")
        self.sees(lambda r: r["weeks"].append(r["weeks"][0]), "cinquante-deux semaines")
        self.sees(lambda r: r["weeks"].__setitem__(3, ["dg_breach", "one_breath"]), "semaine 4 : rien à y gagner")
        self.sees(lambda r: r["weeks"].__setitem__(1, r["weeks"][0]), "cinquante-deux semaines")
        self.sees(lambda r: r["weeks"].__setitem__(3, ["dg_breach", "alone"]), "semaine 4 : rien à y gagner")
        self.sees(lambda r: r["weeks"].__setitem__(3, ["dg_nowhere", "fasting"]), "semaine 4 : rien à y gagner")
        self.sees(lambda r: r["weeks"].sort(), "encore la même porte")
        self.sees(lambda r: r["weeks"].reverse(), "semaine 1 : presque personne n’a encore le niveau")

    def test_place(self):
        self.sees(lambda r: r["place"].update(zone_id="silent_city"), "lieu sûr")
        self.sees(lambda r: r["place"].update(zone_id="nowhere"), "lieu sûr")
        self.sees(lambda r: r["place"].update(name="Vesperine"), "existe déjà dans")

    def test_objects(self):
        self.sees(lambda r: r["objects"][1].update(name=r["objects"][0]["name"]), "deux objets portent le même nom")
        self.sees(lambda r: r["objects"][0].update(name="Sceau de Renaissance"), "existe déjà dans items.json")
        self.sees(lambda r: r["objects"][0].update(id="rebirth_seal"), "existe déjà dans items.json")
        self.sees(lambda r: r["objects"][0].update(name="Cape Solbrise"), "se termine comme un nom de personnage")
        for text, what in (("Elle rend plus puissant.", "une puissance"), ("Un bonus de vitesse.", "une puissance"), ("Une surprise à chaque fois.", "un hasard"), ("Bientôt retirée.", "une urgence"), ("Une plaque de mue au col.", "molt_plates"),
                           ("Un fil qui brille la nuit.", "glowing_thread"), ("Une cordelette et trois nœuds.", "knotted_cord"), ("Un bouton en trop.", "odd_button"), ("Trois pièces cousues sur la manche.", "city_patches"),
                           ("Il laisse des pas mouillés.", "wet_steps"), ("Écrit sous ton nom.", "titles")):
            for key in ("text", "does"):
                self.sees(lambda r: r["objects"][0].update({key: text}), what)
        self.sees(lambda r: r["objects"][0].update(traits=["Un seul trait"]), "trois traits d’AELYRA")
        self.sees(lambda r: r["objects"][0].update(rejected=["Une seule piste"]), "deux pistes écartées")
        self.sees(lambda r: r["objects"][0].update(state="mesh_draft"), "il faut dire d’où il vient")
        self.sees(lambda r: r["objects"][0].update(state="mesh_draft", source="assets/nulle_part.blend", rights_review="pending"), "ne mène à rien")
        self.sees(lambda r: r["objects"][0].update(state="approved", source="docs/GDD.md", rights_review="pending"), "sans que ses droits aient été relus")

    def test_the_reserved_signs_are_those_of_the_game(self):
        """Un signe de plus, gagné en jeu, doit être interdit ici le jour même."""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(check.DESIGN / "data", Path(folder) / "data")
            for signs, seen in ((list(check.RESERVED), []), ([*check.RESERVED, "new_sign"], ["les signes réservés ne sont plus ceux de evolution.json"])):
                (Path(folder) / "data" / "evolution.json").write_text(json.dumps({"signs": [{"id": s} for s in signs]}), "utf-8")
                self.assertEqual(check.problems(Catalog.load(), REF, Path(folder)), seen)

    def test_a_finished_object_passes(self):
        """Le contrôle sait aussi dire oui : un modèle avec sa source, puis un objet relu dans une vitrine ouverte."""
        rows = copy.deepcopy(REAL)
        rows["objects"][0].update(state="mesh_draft", source="docs/GDD.md", rights_review="pending")
        self.assertEqual(check.problems(Catalog(rows), REF), [])
        rows["objects"][0].update(state="approved", rights_review="done")
        rows.update(open=True, status="open")
        self.assertEqual(check.problems(Catalog(rows), REF), [])

    def test_the_window(self):
        self.sees(lambda r: [x.update(price=60) for x in r["objects"]], "coûte plus que tous les diamants")
        self.sees(lambda r: r.update(open=True), "ouverte ou fermée, pas les deux")
        self.sees(lambda r: r.update(open=True, status="open"), "quelque chose à montrer")


class CalendarTest(unittest.TestCase):
    def setUp(self):
        self.c, self.levels = Catalog.load(), {d: row["recommended_level"] for d, row in REF.dungeons.items()}

    def test_it_is_always_the_same_calendar(self):
        self.assertEqual(measure.weeks(self.c.pays, REAL["words"], self.levels), REAL["weeks"])

    def test_the_year_climbs_with_the_players(self):
        """Les premières semaines se jouent aux premières portes ; les plus hautes attendent que les joueurs arrivent."""
        by = [self.levels[d] for d, _ in REAL["weeks"]]
        self.assertEqual(by[0], min(self.levels.values()))
        self.assertLessEqual(max(by[:8]), 10)
        self.assertGreaterEqual(by.index(max(self.levels.values())), 26)

    def test_no_door_and_no_word_takes_all_the_place(self):
        for at in (0, 1):
            times = [sum(x[at] == i for x in REAL["weeks"]) for i in {x[at] for x in REAL["weeks"]}]
            self.assertLessEqual(max(times), 9 if at == 0 else 8)
        self.assertEqual({d for d, _ in REAL["weeks"]}, set(self.levels))


if __name__ == "__main__":
    unittest.main()
