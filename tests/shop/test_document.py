"""Le document dit la même chose que le code : gamme, prix, demandes, refus, étapes, revente, réglages et leurs bornes."""
from fractions import Fraction
import json
import re
from unittest import TestCase

from tools.shop.catalog import Catalog, ROOT, SHAPE, STATES
from tools.shop.ledger import MAX_REQUESTS
from tools.shop.payment import RANK, TOLERANCE_S
from tools.shop.store import COMMANDS, DECISIONS
from tools.shop.words import euros, gold, last_day, style
from tests.shop import test_style
from tests.shop.fake import GAME_RULES, OPEN

SHOP, RULES = Catalog.load(), Catalog.load().rules
RESALE = RULES["resale"]
WORDS = {3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 10: "dix", 11: "onze", 14: "quatorze", 28: "vingt-huit", 30: "trente", 66: "soixante-six", 300: "trois cents"}
WEAPONS = {"Épée": "blade", "Hache": "axe", "Bâton": "staff", "Cloche": "necromancer", "Arc": "bow"}
OTHERS = {"Tenue": "outfit", "Monture": "mount", "Maison": "house", "Effet": "effect"}


def flat(text):
    return text.replace("’", "'").replace("\u202f", " ")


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
        self.assertEqual((set(head) - {""}, set(cells)), ({flat(w["name"]) for w in SHOP.workshops.values()}, {"Lieu", "Métier", *WEAPONS, *OTHERS, "De passage"}))
        kinds = {v: k.lower() for k, v in {**WEAPONS, **OTHERS}.items()}
        for w in SHOP.workshops.values():
            name, pieces = flat(w["name"]), [p for p in SHOP.products.values() if p["workshop"] == w["id"] and "passing" not in p]
            self.assertEqual((cells["Lieu"][name], cells["Métier"][name]), (flat(zones[w["zone_id"]]), flat(w["craft"])))
            passing, = [p for p in SHOP.products.values() if p["workshop"] == w["id"] and "passing" in p]
            self.assertEqual(cells["De passage"][name], "%s (%s)" % (flat(passing["name"]), kinds[passing.get("class", passing["kind"])]))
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
            for refusal in row[3].split(" · "):                      # « … » remplace un nombre ou une date
                self.assertTrue(refusal == "aucun" or re.search('[^"]*'.join(map(re.escape, refusal.split("…"))), CODE), (name, refusal))
        reads = sorted(name for name, row in COMMANDS.items() if not row[2])
        self.assertEqual(sorted(re.findall(r"`([a-z.]+)`", re.search(r"Les %s lectures \((.*?)\)" % WORDS[len(reads)], TEXT)[1])), reads)

    def test_the_steps_and_the_words_of_the_provider(self):
        self.assertEqual([row[0].strip("`") for row in table("Ce qui est fait")[1]], list(STATES))
        for word in (*RANK, *DECISIONS):
            self.assertIn("`%s`" % word, TEXT)
        for label in ("order", "withdraw", "withdraw_confirm", "origin"):
            self.assertIn("« %s »" % flat(SHOP.labels[label]), TEXT)
        self.assertEqual(len(table("Ce qu'il dit")[1]), len(RULES["reserved_signs"]))
        for sentence in ("### %s signes qui ne s'achètent pas" % WORDS[len(RULES["reserved_signs"])].capitalize(), "ces %s signes sur chaque modèle" % WORDS[len(RULES["reserved_signs"])]):
            self.assertIn(sentence, TEXT)

    def test_every_bypass_has_its_test(self):
        """Le tableau des détours cite des essais qui existent, et aucun essai de détour n'y manque."""
        written = {name for case in vars(test_style).values() if isinstance(case, type) and case.__module__ == test_style.__name__ for name in dir(case) if name.startswith("test_")}
        named = {row[2].strip("`") for row in table("Détour")[1]}
        self.assertLessEqual(named, written)
        self.assertLessEqual({name for name in vars(test_style.BypassTest) if name.startswith("test_")}, named)

    def test_the_settings_and_the_numbers(self):
        fixed = {"withdrawal_days", "adult_age"}                     # fixés par la loi et par nous : ils ne se règlent pas
        numbers = {k for k, v in RULES.items() if type(v) is int} | {"resale." + k for k, v in RESALE.items() if type(v) is int}
        self.assertEqual({row[1].strip("`") for row in table("Bornes")[1]}, (numbers - fixed) | {"price_cents", "cap_choices_cents", "terms_version", "resale.first_prices_gold"})
        caps = [str(c // 100) for c in RULES["cap_choices_cents"]]
        for sentence in (
            "%s apparences" % WORDS[len(SHOP.products)], "%s ateliers de dix pièces" % WORDS[len(SHOP.workshops)], "les %s conditions" % WORDS[len(SHOP.before_opening)],
            "%s ou %s €. le baisser agit tout de suite. le relever attend %s jours" % (", ".join(caps[:-1]), caps[-1], WORDS[RULES["cap_raise_delay_h"] // 24]),
            "%s par mois au plus" % euros(RULES["minor_cap_max_cents"]), "%s jours, plus %s de marge" % (WORDS[RULES["withdrawal_days"]], WORDS[RULES["withdrawal_margin_days"]]),
            "l'argent revient sous %s jours" % WORDS[RULES["refund_max_days"]], "valable %s minutes" % WORDS[RULES["quote_min"]], "dans les %s minutes" % WORDS[RULES["order_min"]],
            "%s demandes par compte et par jour" % WORDS[MAX_REQUESTS], "valable %s minutes, comptée une seule fois" % WORDS[TOLERANCE_S // 60],
            "%s jours de vente au moins" % WORDS[RULES["passing_days_min"]], flat(SHOP.labels["passing"] % last_day(OPEN.dates("shop_almanac")[1])).lower(),
        ):
            self.assertIn(sentence, TEXT.lower())

    def test_the_bounds_are_those_of_the_code(self):
        """Les deux nombres écrits passent, et le suivant de chaque côté est refusé."""
        for _, key, text in table("Bornes")[1]:
            key, cents = key.strip("`"), "€" in text
            if key == "terms_version":
                continue
            low, high = (int(n.replace(" ", "")) for n in re.match(r"de (\d+) à (\d+(?: \d{3})*)", text).groups())
            rule = SHAPE["kinds"][0][key] if key == "price_cents" else SHAPE["rules"]["resale"][key[7:]] if key.startswith("resale.") else SHAPE["rules"][key]
            if key == "resale.first_prices_gold":
                fits = [rule["weapon"]([a, b]) for a, b in ((low, high), (low - 1, high), (low, high + 1))]
            else:
                rule, unit = rule[0] if type(rule) is list else rule, 100 if cents else 1
                fits = [rule(low * unit) and rule(high * unit), rule((low - 1) * unit), rule((high + 1) * unit)]
            self.assertEqual(fits, [True, False, False], key)

    def test_the_resale(self):
        first, days = {k: "de %s à %s" % (format(low, ",").replace(",", " "), flat(gold(high))) for k, (low, high) in RESALE["first_prices_gold"].items()}, "%d jours" % RESALE["window_days"]
        self.assertEqual((first["outfit"], first["house"], RESALE["spread"]), (first["mount"], first["effect"], 3))
        rows = {row[0]: row[1] for row in table("Raison")[1]}
        level = GAME_RULES.economy["bank"]["transfer"]["min_level"]
        starts = {
            "Avant de revendre": "%d jours, que la pièce vienne" % RESALE["hold_days"], "Vendre": "Un adulte, au niveau %d ou plus" % level, "Acheter": "Tout le monde dès le niveau %d" % level,
            "Ventes": "%d sur %s" % (RESALE["sales_max"], days), "Or reçu": "%s sur %s. Une pièce plus chère se vend seule" % (flat(style(RESALE["gold_max"])), days), "Achats": "%d sur %s" % (RESALE["purchases_max"], days),
            "Premiers prix": "Arme : %s. Tenue ou monture : %s. Maison ou effet : %s" % (first["weapon"], first["outfit"], first["house"]),
            "Prix habituel": "Du tiers au triple du prix du milieu, dès %d ventes conclues en %s. Les %d dernières comptent" % (RESALE["usual_sales_min"], days, RESALE["usual_sales_max"]),
            "Frais": "%d %%, détruits" % RESALE["fee_percent"], "Protection": "%d jours pendant lesquels tout peut être annulé" % RESALE["protect_days"],
        }
        self.assertEqual(set(rows), set(starts))
        for name, start in starts.items():
            self.assertTrue(rows[name].startswith(start), (name, rows[name]))
        for sentence in ("%s jours plus tard, la pièce est à lui" % WORDS[RESALE["protect_days"]].capitalize(), "se ferme alors %d jours, et deux fois plus longtemps" % RESALE["block_days"],
                         "%s armes, soit %s" % (WORDS[RESALE["sales_max"]].capitalize(), euros(RESALE["sales_max"] * SHOP.kinds["weapon"]["price_cents"]))):
            self.assertIn(sentence, TEXT)
