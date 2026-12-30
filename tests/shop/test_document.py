"""Le document dit la même chose que le code : gamme, prix, demandes, refus, étapes et réglages."""
from fractions import Fraction
import json
from unittest import TestCase

from tools.shop.catalog import Catalog, ROOT, STATES
from tools.shop.ledger import MAX_REQUESTS
from tools.shop.payment import RANK, TOLERANCE_S
from tools.shop.store import COMMANDS, DECISIONS, euros

SHOP, RULES = Catalog.load(), Catalog.load().rules
WORDS = {3: "trois", 5: "cinq", 6: "six", 10: "dix", 11: "onze", 14: "quatorze", 30: "trente", 60: "soixante", 300: "trois cents"}
WEAPONS = {"Épée": "blade", "Hache": "axe", "Bâton": "staff", "Cloche": "necromancer", "Arc": "bow"}
OTHERS = {"Tenue": "outfit", "Monture": "mount", "Maison": "house", "Effet": "effect"}


def flat(text):
    return text.replace("’", "'")


TEXT = flat((ROOT / "docs" / "production" / "BOUTIQUE.md").read_text("utf-8"))
CODE = flat("".join(file.read_text("utf-8") for file in (ROOT / "tools" / "shop").glob("*.py")))


def table(title):
    """Tableau dont la première ligne contient ce titre : en-têtes, puis lignes."""
    lines = TEXT.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("|") and title in line)
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[start:lines.index("", start)]]
    return rows[0], rows[2:]


class DocumentTest(TestCase):
    def test_the_range(self):
        head, rows = table("Les Relieurs")
        cells = {row[0]: dict(zip(head, row)) for row in rows}
        zones = {z["id"]: z["name"] for z in json.loads((ROOT / "design" / "data" / "zones.json").read_text("utf-8"))["records"]}
        self.assertEqual((set(head) - {""}, set(cells)), ({flat(w["name"]) for w in SHOP.workshops.values()}, {"Lieu", "Métier", *WEAPONS, *OTHERS}))
        for w in SHOP.workshops.values():
            name, pieces = flat(w["name"]), [p for p in SHOP.products.values() if p["workshop"] == w["id"]]
            self.assertEqual((cells["Lieu"][name], cells["Métier"][name]), (flat(zones[w["zone_id"]]), flat(w["craft"])))
            for label in (*WEAPONS, *OTHERS):
                wanted = {flat(p["name"]) for p in pieces if p.get("class") == WEAPONS.get(label) and p["kind"] == OTHERS.get(label, "weapon")}
                self.assertEqual(set(cells[label][name].split(" · ")), wanted, (name, label))

    def test_the_prices(self):
        def left(cents):
            """Ce qui reste après une TVA de 20 % et des frais de carte de 1,5 % et 0,25 €."""
            return euros(int(cents * Fraction(5, 6) - cents * Fraction(15, 1000) - 25 + Fraction(1, 2)))
        rows = {row[0]: row[1:3] for row in table("Reste, environ")[1]}
        whole = SHOP.parts("shop_set_binders")
        sold, alone = sum(map(SHOP.price, whole)) * RULES["bundle_percent"] // 10000 * 100, sum(map(SHOP.price, whole))
        wanted = {flat(k["name"]): [euros(k["price_cents"]), left(k["price_cents"])] for k in SHOP.kinds.values()}
        self.assertEqual(rows, {**wanted, "Atelier entier": ["%s au lieu de %s" % (euros(sold), euros(alone)), left(sold)]})
        self.assertIn("coûte %d %% de moins" % (100 - RULES["bundle_percent"]), TEXT)

    def test_the_requests_and_their_refusals(self):
        rows = {row[0].strip("`"): row for row in table("Refus à prévoir")[1]}
        self.assertEqual(set(rows), set(COMMANDS))
        for name, row in rows.items():
            for refusal in row[3].split(" · "):
                self.assertTrue(refusal == "aucun" or refusal in CODE, (name, refusal))

    def test_the_steps_and_the_words_of_the_provider(self):
        self.assertEqual([row[0].strip("`") for row in table("Ce qui est fait")[1]], list(STATES))
        for word in (*RANK, *DECISIONS):
            self.assertIn("`%s`" % word, TEXT)
        for label in ("order", "withdraw", "withdraw_confirm", "origin"):
            self.assertIn("« %s »" % flat(SHOP.labels[label]), TEXT)
        self.assertEqual(len(table("Ce qu'il dit")[1]), len(RULES["reserved_signs"]))

    def test_the_settings_and_the_numbers(self):
        fixed = {"withdrawal_days", "adult_age"}                     # fixés par la loi et par nous : ils ne se règlent pas
        numbers = {k for k, v in RULES.items() if type(v) is int}
        self.assertEqual({row[1].strip("`") for row in table("Bornes")[1]}, (numbers - fixed) | {"price_cents", "cap_choices_cents", "terms_version"})
        caps = [str(c // 100) for c in RULES["cap_choices_cents"]]
        for sentence in (
            "%s apparences" % WORDS[len(SHOP.products)], "%s ateliers de dix pièces" % WORDS[len(SHOP.workshops)], "les %s conditions" % WORDS[len(SHOP.before_opening)],
            "%s ou %s €. le baisser agit tout de suite. le relever attend %s jours" % (", ".join(caps[:-1]), caps[-1], WORDS[RULES["cap_raise_delay_h"] // 24]),
            "%s par mois au plus" % euros(RULES["minor_cap_max_cents"]), "%s jours, plus %s de marge" % (WORDS[RULES["withdrawal_days"]], WORDS[RULES["withdrawal_margin_days"]]),
            "l'argent revient sous %s jours" % WORDS[RULES["refund_max_days"]], "valable %s minutes" % WORDS[RULES["quote_min"]], "dans les %s minutes" % WORDS[RULES["order_min"]],
            "%s demandes par compte et par jour" % WORDS[MAX_REQUESTS], "valable %s minutes, comptée une seule fois" % WORDS[TOLERANCE_S // 60],
        ):
            self.assertIn(sentence, TEXT.lower())
