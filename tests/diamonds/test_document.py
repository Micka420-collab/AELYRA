"""La page des diamants dit la même chose que les données et que le code : aucun chiffre n'y est recopié à la main."""
import re
import unittest

from tools.combat.reference import Reference
from tools.diamonds import pages
from tools.diamonds.catalog import DATA, RULES_THAT_PROTECT, ROOT, Catalog, strict_json
from tools.diamonds.desk import COMMANDS, Desk
from tools.diamonds.purse import Purse
from tools.diamonds.vows import Vows


class DocumentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text, cls.c, cls.ref = pages.PAGE.read_text("utf-8"), Catalog.load(), Reference.load()

    def test_its_tables_come_from_the_data(self):
        self.assertEqual(pages.rewrite(self.text, self.c, self.ref), self.text, "relance python -m tools.diamonds.pages --corrige")

    def test_a_changed_price_is_seen(self):
        raw = strict_json(DATA.read_text("utf-8"))
        raw["objects"][0]["price"] += 1
        self.assertNotEqual(pages.rewrite(self.text, Catalog(raw), self.ref, only=("objets",)), self.text)

    def test_a_lost_or_doubled_table_is_refused(self):
        mark = "<!-- fin:objets -->"
        for broken in (self.text.replace(mark, ""), self.text + "\n<!-- diamants:objets -->\n" + mark):
            with self.assertRaises(ValueError):
                pages.rewrite(broken, self.c, self.ref, only=())

    def test_prices_in_euros(self):
        self.assertEqual([pages.euros(x) for x in (100, 3000, 1250, 1205)], ["1 €", "30 €", "12,50 €", "12,05 €"])

    def test_what_it_promises_is_what_the_code_does(self):
        r, said = self.c.rules, " ".join(self.text.split())
        for words, true in (("Une parole par jour, trois gardées en réserve", (r["word_every_h"], r["words_kept"]) == (24, 3)), ("qui sèchent trois jours", r["dry_h"] == 72), ("Un diamant vaut 1 €", r["price_cents"] == 100),
                            ("Quatorze jours pour changer d'avis", r["return_days"] == 14), ("Quatorze objets", len(self.c.objects) == 14), ("Les quinze paroles", len(self.c.words) == 15), ("Les douze portes", len(self.c.doors) == 12),
                            ("La moitié du groupe au moins", r["least_new_percent"] == 50), ("la vitrine est fermée", not self.c.open), ("aucun des quatorze objets n'est modélisé", {x["state"] for x in self.c.objects.values()} == {"brief"}),
                            ("adultes seulement", RULES_THAT_PROTECT["sold_to"] == "adults")):
            self.assertIn(words, said)
            self.assertTrue(true, words + " : ce n'est plus vrai")

    def test_every_name_it_gives_exists(self):
        names = {**{c: 1 for c in COMMANDS}, **{"%s" % n: 1 for cls in (Desk, Purse, Vows) for n in dir(cls)}}
        for said in ("gem.buy", "gem.return", "hourly", "credit", "left", "held", "recall", "void", "annul", "restore", "watch", "audit", "bourse", "window", "words", "door", "watching"):
            self.assertIn("`%s" % said, self.text.replace("`desk.vows.", "`").replace("`desk.", "`"))
            self.assertIn(said, names)
        for said in ("sheets", "oath"):                              # ce que `begin` rend à un serveur de zone
            self.assertIn("`%s`" % said, self.text)
        for path in re.findall(r"\]\((?!https?:|#)([^)#]+)", self.text):
            self.assertTrue((pages.PAGE.parent / path).exists(), path)
        for path in re.findall(r"`((?:tools|design|tests)/[\w./]+)`", self.text):
            self.assertTrue((ROOT / path).exists(), path)


if __name__ == "__main__":
    unittest.main()
