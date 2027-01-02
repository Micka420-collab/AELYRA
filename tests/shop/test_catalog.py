"""Gamme payante : le vrai fichier est fermé, sa forme l'est aussi, et rien n'y touche au jeu."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
from itertools import combinations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.combat.dice import Dice
from tools.estate.world import Refused as WorldRefused, Rules, World
from tools.shop.catalog import Catalog, DATA, FORBIDDEN, PROBES, Refused, plain, said, shows, strict_json, total
from tools.shop.check import DESIGN, main, problems
from tests.shop.fake import OPEN, RAW, START, opened


def nodes(value, where=()):
    """Tous les dictionnaires du fichier, avec leur chemin."""
    if type(value) is dict:
        yield where, value
    for key, part in value.items() if type(value) is dict else enumerate(value) if type(value) is list else ():
        yield from nodes(part, (*where, key))


def at(raw, where):
    for key in where:
        raw = raw[key]
    return raw


class RealFileTest(TestCase):
    def test_file_is_sound_and_closed(self):
        shop = Catalog.load()
        self.assertEqual(problems(shop), [])
        self.assertFalse(shop.open)
        self.assertFalse(any(shop.on_sale(i, START) for i in (*shop.products, *shop.bundles)))
        self.assertEqual((len(shop.products), len(shop.workshops), sum("passing" in p for p in shop.products.values())), (66, 6, 6))
        self.assertTrue(shop.missing)

    def test_file_is_written_one_way(self):
        self.assertEqual(DATA.read_text("utf-8"), json.dumps(RAW, ensure_ascii=False, indent=2) + "\n")

    def test_the_command_says_ok_or_what_is_wrong(self):
        def run(raw):
            out = io.StringIO()
            with patch.object(Catalog, "load", raw if callable(raw) else lambda: Catalog(raw)), patch("tools.shop.check.time", lambda: now), redirect_stdout(out):
                return main(), out.getvalue()
        now = START
        code, text = run(deepcopy(RAW))
        self.assertEqual((code, text), (0, "OK : 66 pièces dans 6 ateliers, dont 6 de passage, 6 ensembles, 0 pièces en vente, boutique fermée, %d conditions à remplir avant d’ouvrir.\n" % len(Catalog(RAW).missing)))
        self.assertIn("66 pièces en vente, boutique ouverte.", run(opened())[1])
        now = START - 1
        self.assertIn("60 pièces en vente, boutique ouverte.", run(opened())[1])
        raw = deepcopy(RAW)
        raw["workshops"][0]["zone_id"] = "nowhere"
        self.assertEqual(run(raw), (1, "ERREUR : binders : lieu inconnu\n"))
        raw["products"][0]["damage"] = 5
        self.assertEqual(run(raw), (1, "ERREUR : données illisibles : paid_shop.products[0] : clé inconnue « damage »\n"))
        self.assertEqual(run(lambda: strict_json("{"))[0], 1)

    def test_one_price_per_kind(self):
        prices = {k: {OPEN.price(i) for i, p in OPEN.products.items() if p["kind"] == k} for k in OPEN.kinds}
        self.assertEqual(prices, {"weapon": {400}, "outfit": {900}, "mount": {800}, "house": {300}, "effect": {300}})


class ShapeTest(TestCase):
    """La forme est fermée partout : ajouter, retirer ou déguiser une clé est refusé."""

    def broken(self, change):
        raw = deepcopy(RAW)
        change(raw)
        with self.assertRaises(Refused):
            Catalog(raw)

    def test_unknown_key_is_refused_everywhere(self):
        for where, _ in list(nodes(RAW)):
            with self.subTest(where=where):
                self.broken(lambda raw: at(raw, where).update(damage=1))

    def test_missing_key_is_refused_everywhere(self):
        kinds = {tuple("*" if type(k) is int else k for k in where) + tuple(sorted(node)): (where, node) for where, node in nodes(RAW)}
        for where, node in kinds.values():
            for key in node:
                if key not in ("with", "passing"):                   # les seules clés facultatives du fichier actuel
                    with self.subTest(where=where, key=key):
                        self.broken(lambda raw: at(raw, where).pop(key))

    def test_values_cannot_be_disguised(self):
        def put(*where, value):
            return lambda raw: at(raw, where[:-1]).__setitem__(where[-1], value)
        for change in (
            put("kinds", 0, "price_cents", value=400.0), put("kinds", 0, "price_cents", value=True), put("kinds", 0, "price_cents", value=-400), put("kinds", 0, "price_cents", value=0),
            put("kinds", 0, "price_cents", value=450), put("kinds", 0, "price_cents", value=200), put("kinds", 0, "price_cents", value="400"),
            put("open", value=0), put("open", value="false"), put("schema_version", value=True), put("status", value="ouverte"),
            put("rules", "random_draw", value=True), put("rules", "random_draw", value=0), put("rules", "power", value="some"), put("rules", "limited_time", value=True), put("rules", "limited_stock", value=True),
            put("rules", "countdown", value=True), put("rules", "passing_reissued", value=True), put("rules", "lost_on_death", value=True), put("rules", "looted_by_players", value=True), put("rules", "tradable", value=True),
            put("rules", "resale", "cash_out", value=True), put("rules", "resale", "currency", value="EUR"), put("rules", "resale", "sellers", value="everyone"), put("rules", "resale", "buyer_picks_seller", value=True),
            put("rules", "resale", "first_prices_gold", "weapon", value=[1500, 90]), put("rules", "resale", "first_prices_gold", "weapon", value=[90]), put("rules", "resale", "first_prices_gold", "weapon", value=[90.0, 1500]),
            put("rules", "resale", "first_prices_gold", "weapon", value=[9, 1500]), put("rules", "resale", "first_prices_gold", "weapon", value=[90, 100001]), put("rules", "resale", "first_prices_gold", "weapon", value=[90, 90]),
            put("labels", "passing", value="En vente un moment."), put("labels", "passing", value="Du %s au %s."),
            put("products", 60, "passing", value=None), put("products", 60, "passing", "from", value="01/04/2027"), put("products", 60, "passing", "until", value="2027-02-30"), put("products", 60, "passing", "until", value="20270430"),
            put("products", 60, "passing", "until", value=20270430), put("products", 60, "passing", "until", value="2027-04-30T00:00:00"),
            put("rules", "found_in_game", value=True), put("rules", "withdrawal_days", value=13), put("rules", "adult_age", value=16), put("rules", "bundle_percent", value=101),
            put("rules", "refund_max_days", value=15), put("rules", "cap_choices_cents", value=[]), put("rules", "currency", value="USD"),
            put("labels", "order", value="Acheter"), put("labels", "withdraw", value="Aide"), put("moments", 0, "in_combat", value=True),
            put("products", 0, "state", value="done"), put("products", 0, "id", value="headband_sword"), put("products", 0, "id", value="shop_Headband"), put("products", 0, "kind", value=["weapon"]),
            put("products", 0, "workshop", value="nobody"), put("products", 9, "moment", value="fight"), put("products", 0, "source", value="../secret"), put("products", 0, "source", value="/etc/passwd"), put("products", 0, "rights_review", value="yes"),
            put("products", 0, "retired", value=False), put("products", 0, "name", value="Tranche\u200bfile"), put("products", 0, "name", value="Tr\u0430nchefile"), put("products", 0, "name", value=" Tranchefile"),
            put("rules", value=None), put("rules", value=[]), put("products", value={}), put("products", value=[]), put("products", 0, value=None), put("products", 0, value="shop_headband_sword"),
            put("products", 1, "id", value="shop_headband_sword"), put("bundles", 0, "workshop", value="nobody"),
            put("products", 0, "name", value="T" * 25), put("products", 0, "look", value="T" * 85), put("products", 0, "detail", value="T" * 85), put("products", 0, "id", value="shop_" + "a" * 28),
            put("bundles", 0, "name", value="T" * 49), put("bundles", 0, "id", value="shop_set_" + "a" * 24),
        ):
            self.broken(change)

    def test_a_price_cannot_be_given_to_one_piece(self):
        for key in ("price", "price_cents", "discount", "rarity", "stock", "until", "power", "armor", "chance"):
            self.broken(lambda raw: raw["products"][0].update({key: 1}))

    def test_every_number_has_its_bounds(self):
        bounds = {
            "bundle_percent": (50, 100), "bundle_min_pieces": (2, 10), "quote_min": (5, 60), "order_min": (10, 120), "orders_per_day_max": (1, 50), "withdrawal_days": (14, 14),
            "withdrawal_margin_days": (4, 30), "refund_max_days": (1, 14), "adult_age": (18, 18), "cap_raise_delay_h": (24, 720), "minor_cap_max_cents": (100, 5000), "passing_days_min": (28, 365),
        }
        market = {
            "hold_days": (20, 180), "protect_days": (3, 30), "block_days": (7, 180), "fee_percent": (5, 30), "sales_max": (1, 10), "gold_max": (500, 50000), "purchases_max": (1, 30), "window_days": (20, 180),
            "usual_sales_min": (5, 50), "usual_sales_max": (10, 200), "spread": (2, 10),
        }
        self.assertEqual({k for k, v in RAW["rules"]["resale"].items() if type(v) is int}, set(market))
        for key, (low, high) in market.items():
            for value in (low, high):
                Catalog(opened(lambda raw: raw["rules"]["resale"].update({key: value})))
            for value in (low - 1, high + 1):
                self.broken(lambda raw: raw["rules"]["resale"].update({key: value}))
        self.assertEqual({k for k, v in RAW["rules"].items() if type(v) is int}, set(bounds))
        for key, (low, high) in bounds.items():
            step = 100 if key.endswith("cents") else 1
            for value in (low, high):
                Catalog(opened(lambda raw: raw["rules"].update({key: value})))
            for value in (low - step, high + step):
                self.broken(lambda raw: raw["rules"].update({key: value}))
        for value, fine in ((100, True), (20000, True), (0, False), (20100, False), (150, False)):
            change = lambda raw: raw["rules"].update(cap_choices_cents=[value])
            Catalog(opened(change)) if fine else self.broken(change)

    def test_strict_json(self):
        for text in ('{"a":1,"a":2}', '{"a":1.0}', '{"a":1e3}', '{"a":NaN}', '{"a":Infinity}', "[" * 100000, "{", "", b"\xff\xfe", b"\xef\xbb\xbf{}", "1" * 5000):
            with self.assertRaises(Refused):
                strict_json(text)
        self.assertEqual(strict_json(b'{"a": [1, true, null, "\xc3\xa9"]}'), {"a": [1, True, None, "é"]})


class FaultTest(TestCase):
    """Un fichier bien formé peut encore trahir les règles : chaque faute est nommée."""

    def says(self, text, change, start=RAW):
        raw = deepcopy(start)
        change(raw)
        found = Catalog(raw).faults
        self.assertTrue(any(text in x for x in found), "%s absent de %s" % (text, found))

    def test_opening_needs_everything(self):
        self.assertEqual(Catalog(opened()).faults, ())
        full = opened()
        for i, row in enumerate(full["before_opening"]):
            self.says("ouverte alors qu’il manque : " + row["id"], lambda raw: raw["before_opening"][i].update(done=False), full)
            raw = deepcopy(full)
            raw["before_opening"][i]["done"] = False
            self.assertFalse(any(Catalog(raw).on_sale(i, START) for i in OPEN.products), "même mal ouvert, rien ne se vend")
        self.says("conditions d’ouverture", lambda raw: raw["before_opening"].pop(), full)
        self.says("se contredisent", lambda raw: raw.update(status="proposal_not_for_sale"), full)
        self.says("brouillon", lambda raw: raw["rules"].update(terms_version="draft-2"), full)

    def test_only_an_approved_piece_is_sold(self):
        for state in ("brief", "concept_review", "mesh_draft", "tech_review", "game_test"):
            shop = Catalog(opened(lambda raw: raw["products"][0].update(state=state)))
            self.assertEqual([shop.on_sale(i, START) for i in ("shop_headband_sword", "shop_engraver_axe", "shop_set_binders", "shop_set_potters")], [False, True, False, True])
        shop = Catalog(opened(lambda raw: raw["products"][0].update(retired=True)))
        self.assertEqual([shop.on_sale(i, START) for i in ("shop_headband_sword", "shop_set_binders")], [False, True])
        self.assertNotIn("shop_headband_sword", shop.parts("shop_set_binders"))
        for left, sold in ((2, True), (1, False)):                   # un ensemble commence à deux pièces
            shop = Catalog(opened(lambda raw: [p.update(retired=True) for p in raw["products"][left:10]]))
            self.assertEqual(shop.on_sale("shop_set_binders", START), sold)

    def test_range_is_complete(self):
        self.says("il faut cinq armes", lambda raw: raw["products"].pop(3))
        self.says("n’a pas son arme", lambda raw: raw["products"][0].update({"class": "axe"}))
        self.says("un ensemble pour chacun", lambda raw: raw["bundles"].pop())
        self.says("une sorte de pièce manque", lambda raw: (raw["kinds"].pop(), [raw["products"].remove(p) for p in list(raw["products"]) if p["kind"] == "effect"]))
        self.says("nom en double : taille douce", lambda raw: raw["products"][0].update(name="taille douce"))

    def test_a_model_says_where_it_comes_from(self):
        sources = {"source": "tools/shop/catalog.py", "rights_review": "pending"}
        for state in ("mesh_draft", "tech_review", "game_test", "approved"):
            for missing in sources:
                self.says("d’où il vient", lambda raw: raw["products"][0].update({"state": state, **{k: v for k, v in sources.items() if k != missing}}))
        self.says("sans que ses droits", lambda raw: raw["products"][0].update(state="approved", **sources))
        for state in ("brief", "concept_review", "mesh_draft", "game_test"):
            raw = deepcopy(RAW)
            raw["products"][0].update(state=state, **sources if state in ("mesh_draft", "game_test") else {})
            self.assertEqual(Catalog(raw).faults, ())

    def test_caps_stay_useful_and_low_for_minors(self):
        self.says("plafonds", lambda raw: raw["rules"].update(cap_choices_cents=[500, 1000]))
        self.says("plafonds", lambda raw: raw["rules"].update(cap_choices_cents=[2000, 1000]))
        self.says("mineur", lambda raw: raw["rules"].update(minor_cap_max_cents=5000, cap_choices_cents=[1000, 5000]))
        self.says("mineur", lambda raw: raw["rules"].update(minor_cap_max_cents=500))
        for caps, minor in (([900, 5000], 900), ([1000, 5000, 10000], 5000)):                # justes limites
            self.assertEqual(Catalog(opened(lambda raw: raw["rules"].update(cap_choices_cents=caps, minor_cap_max_cents=minor))).faults, ())

    def test_the_whole_range_fits_in_one_account(self):
        with patch("tools.shop.catalog.LOOKS_MAX", len(RAW["products"])):
            self.assertEqual(Catalog(deepcopy(RAW)).faults, ())
        with patch("tools.shop.catalog.LOOKS_MAX", len(RAW["products"]) - 1):
            self.says("plus de pièces que le serveur de jeu n’en accepte", lambda raw: None)

    def test_a_piece_that_can_be_returned_is_never_resold(self):
        def rules(**changes):
            return lambda raw: raw["rules"]["resale"].update(changes)
        self.says("ne doit pas pouvoir se revendre", lambda raw: raw["rules"].update(withdrawal_margin_days=16))       # 14 + 16 : le trentième jour, on peut encore rendre
        self.says("compterait deux fois", rules(window_days=31))
        self.says("plus de ventes pour un prix habituel", rules(usual_sales_min=21))
        for fine in (lambda raw: raw["rules"].update(withdrawal_margin_days=15), rules(window_days=30), rules(usual_sales_min=20)):
            self.assertEqual(Catalog(opened(fine)).faults, ())

    def test_a_passing_piece_has_two_dates_and_stays_long_enough(self):
        def dates(first, last):
            return lambda raw: raw["products"][60].update(passing={"from": first, "until": last})
        for half in (("2027-01-01", None), (None, "2027-01-28")):
            self.says("shop_almanac : il faut les deux dates, ou aucune", dates(*half))
        self.says("shop_almanac : en vente moins de 28 jours", dates("2027-01-01", "2027-01-27"))
        self.says("shop_almanac : en vente moins de 28 jours", dates("2027-01-28", "2027-01-01"))
        for fine in (("2027-01-01", "2027-01-28"), ("2027-01-01", "2027-12-31"), (None, None)):
            self.assertEqual(Catalog(opened(dates(*fine))).faults, ())
        shop = Catalog(opened(dates(None, None)))                    # approuvée mais sans date : pas en vente
        self.assertFalse(shop.on_sale("shop_almanac", START))

    def test_words_that_sell_a_rank_or_a_fear(self):
        probes = {
            "un rang ou une ancienneté": "La marque des vétérans.", "un exploit": "Le trophée d’une victoire.", "une rareté": "Une lame légendaire.",
            "un manque ou une urgence": "Derniers exemplaires, dépêche-toi.", "un hasard": "Avec un peu de chance.", "une puissance": "Elle frappe plus fort.",
            "un rôle en combat": "Elle s’ouvre quand tu lances un sort.",
        }
        self.assertEqual(set(probes), set(FORBIDDEN))
        for what, sentence in probes.items():
            for key in ("look", "detail"):
                self.says(what, lambda raw: raw["products"][0].update({key: sentence}))
            self.says(what, lambda raw: raw["workshops"][0]["traits"].__setitem__(0, sentence))
        self.says("une rareté", lambda raw: raw["products"][0].update(id="shop_epic_sword"))
        for fine in ("Une étrange orange.", "Prairie Portée", "Le dernier maillon est neuf.", "Fil de soie", "Une page arrachée", "Reliure de voyage", "Un insecte sort de la manche."):
            self.assertFalse(any(said(fine, words.split("|")) for words in FORBIDDEN.values()), fine)

    def test_reserved_signs_are_never_for_sale(self):
        signs = {s["id"]: s for s in RAW["rules"]["reserved_signs"]}
        others = {
            "molt_plates": "Une épaule couverte de mues.", "glowing_thread": "On voit luire l’acier, et chaque fil brille.", "knotted_cord": "Trois nœuds sur la corde du fourreau.",
            "odd_button": "Des boutons de corne.", "titles": "Ton titre brodé.", "city_patches": "Six écussons d’étoffe descendent le long du bras.",
            "wet_steps": "Chaque pas laisse un rond qui s’élargit, même sur la pierre sèche.",
        }
        for i, sentence in (*PROBES.items(), *others.items()):
            self.assertTrue(shows(sentence, signs[i]), sentence)
            self.says("(%s)" % i, lambda raw: raw["products"][5].update(detail=sentence))
        for fine in ("Un fil de soie passe dans la corde de l’arc.", "Deux manches de soie peinte.", "Une pièce de grès, encore tiède.", "Des herbes se couchent sous tes pas."):
            self.assertFalse(any(shows(fine, s) for s in signs.values()), fine)
        self.says("signes réservés", lambda raw: raw["rules"]["reserved_signs"].pop())
        self.says("ne reconnaît plus", lambda raw: raw["rules"]["reserved_signs"][0].update(words=["écaille"]))

    def test_names_we_do_not_own(self):
        for name in ("Kwang", "YIN", "le voyageur", "Paragon"):
            self.says("à ne pas employer", lambda raw: raw["products"][0].update(look="La lame de %s." % name))


class BorderTest(TestCase):
    """La frontière avec le jeu : ce qui s'achète ne se gagne pas, et ne se trouve nulle part ailleurs."""

    def with_file(self, name, content):
        with TemporaryDirectory() as folder:
            data = Path(folder) / "data"
            data.mkdir()
            for file in ("zones.json", "classes.json", "name_origins.json"):
                (data / file).write_bytes((DESIGN / "data" / file).read_bytes())
            (data / name).write_text(json.dumps(content, ensure_ascii=False), "utf-8")
            return problems(Catalog(deepcopy(RAW)), Path(folder))

    def test_a_paid_piece_is_nowhere_else(self):
        self.assertEqual(self.with_file("loot.json", {"records": [{"item_id": "ore_fragment", "name": "Fragment"}]}), [])
        for content in ({"loot": ["shop_fog_bell"]}, {"shop_fog_bell": 3}, {"grant": "give:shop_fog_bell:1"}, {"recipe": {"output_item": "shop_set_potters"}}):
            self.assertTrue(any("cité dans une autre donnée" in x for x in self.with_file("loot.json", content)), content)
        for content in ({"name": "Lucane"}, {"title": "été pressé"}, {"names": ["LE  BOURDON"]}, {"label": "Les Relieurs"}):
            self.assertTrue(any("existe déjà" in x for x in self.with_file("names.json", content)), content)

    def test_the_signs_of_what_is_earned_are_the_same_on_both_sides(self):
        """L'histoire tient la liste de ce qui se gagne. Un signe ajouté ou retiré là-bas se voit ici, avant qu'une pièce ne le vende."""
        signs, fault = [{"id": s["id"]} for s in RAW["rules"]["reserved_signs"]], "les signes réservés ne sont pas ceux de « evolution.json »"
        self.assertEqual(self.with_file("evolution.json", {"signs": signs}), [])
        self.assertEqual(self.with_file("evolution.json", {"records": []}), [], "tant que l'histoire n'en dit rien, notre liste suffit")
        for other in (signs[1:], signs + [{"id": "silver_hair"}]):
            self.assertEqual(self.with_file("evolution.json", {"signs": other}), [fault])

    def test_names_of_people_stay_with_people(self):
        for name, text in (("Toumandre", "existe déjà"), ("Brisequille", "existe déjà"), ("Lame de Rivebrise", "se termine comme un nom de personnage"), ("Clairsonée", "se termine comme un nom de personnage")):
            raw = deepcopy(RAW)
            raw["products"][0].update(name=name)
            self.assertTrue(any(x.startswith("shop_headband_sword") and text in x for x in problems(Catalog(raw))), name)

    def test_places_and_classes_are_real(self):
        raw = deepcopy(RAW)
        raw["workshops"][0]["zone_id"] = "nowhere"
        self.assertIn("binders : lieu inconnu", problems(Catalog(raw)))
        raw = deepcopy(RAW)
        for p in raw["products"]:
            if p.get("class") == "bow":
                p["class"] = "spear"
        self.assertIn("les classes d’armes ne sont pas celles du jeu", problems(Catalog(raw)))
        raw = deepcopy(RAW)
        raw["products"][0].update(state="mesh_draft", source="tools/nowhere.py", rights_review="pending")
        self.assertIn("shop_headband_sword : « source » ne mène à rien", problems(Catalog(raw)))

    def test_the_game_ledger_does_not_know_paid_looks(self):
        """Une apparence n'est pas un objet : elle n'est dans aucun sac, ne passe pas par le marché et ne se perd pas à la mort."""
        world = World(Rules.load(), Dice(b"essai", "boutique"))
        for piece in (*OPEN.products, *OPEN.bundles):
            with self.assertRaises(WorldRefused):
                world.apply(world.move, None, "c:moi", piece, 1, "essai")


class PriceTest(TestCase):
    def test_bundle_is_never_dearer_and_always_round(self):
        parts = OPEN.parts("shop_set_binders")
        for size in range(len(parts) + 1):
            for taken in combinations(parts, size):
                left = [OPEN.price(i) for i in parts if i not in taken]
                if len(left) < 2:
                    with self.assertRaises(Refused):
                        OPEN.offer("shop_set_binders", set(taken), START)
                    continue
                offer = OPEN.offer("shop_set_binders", set(taken), START)
                self.assertEqual({i for i, _, _ in offer.lines}, set(parts) - set(taken))
                self.assertTrue(0 < offer.cents < sum(left) and offer.cents % 100 == 0 and offer.cents <= sum(left) * 85 / 100, offer)
        self.assertEqual(OPEN.offer("shop_set_binders", (), START).cents, 3900)
        self.assertEqual((total([400], 100), total([300, 300], 85), total([300, 400], 100)), (400, 500, 700))

    def test_same_price_for_everyone(self):
        self.assertEqual({OPEN.offer("shop_fog_bell", taken, START).cents for taken in ((), ("shop_half_fathom_sword",), OPEN.parts("shop_set_potters"))}, {400})

    def test_plain_names(self):
        self.assertEqual({plain(x) for x in ("Été Pressé", "ete-presse", "  ÉTÉ   PRESSÉ ")}, {"ete presse"})
        self.assertEqual(plain("L’Œil d’or"), "l oeil d or")
