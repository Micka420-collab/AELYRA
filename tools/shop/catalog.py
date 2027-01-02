"""Catalogue de la boutique : des apparences, une forme fermée, un prix par sorte de pièce.

`design/data/paid_shop.json` est comparé, clé par clé, à la forme écrite ici. Une
clé inconnue est refusée : une pièce payante ne peut recevoir ni statistique, ni
prix à elle, ni tirage au sort, même par erreur. `on_sale` répond non tant que la
boutique n'est pas ouverte, que la pièce n'est pas approuvée et, pour une pièce de
passage, hors de ses dates.
"""
from collections import Counter, namedtuple
from datetime import date, timezone, datetime
from functools import cached_property, lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design" / "data" / "paid_shop.json"
DAY = 86400
EURO = 100
PRICE_MIN = 300                            # en dessous, les frais fixes d'un paiement et la TVA mangent le prix
STATES = ("brief", "concept_review", "mesh_draft", "tech_review", "game_test", "approved")
PER_WORKSHOP = {"weapon": 5, "outfit": 1, "mount": 1, "house": 2, "effect": 1}
WORKSHOPS = 6
NAME_MAX, SET_MAX, TEXT_MAX = 24, 48, 84   # ce qui tient à l'écran : nom d'une pièce, nom d'un ensemble, texte d'une carte
ID_MAX = 32                                # ce qui tient dans un message du serveur de jeu, en octets
LOOKS_MAX = 500                            # apparences que le serveur de jeu accepte par compte : la gamme entière doit y tenir
BEFORE_OPENING = ("owner_agreement", "seller", "terms", "mediator", "vat", "payment", "withdrawal_button", "ages", "rating", "accounts", "rights")

# Ce qu'une pièce payante ne dit jamais d'elle-même.
FORBIDDEN = {
    "un rang ou une ancienneté": "rang|rangs|rank|grade|grades|niveau|niveaux|level|palier|paliers|prestige|élite|vétéran|vétérans|veteran|ancienneté|pionnier|pionniers|fondateur|fondateurs|founder|champion|champions|classement|première heure",
    "un exploit": "exploit|exploits|trophée|trophées|trophy|médaille|médailles|victoire|victoires|vainqueur|vainqueurs|récompense|récompenses|reward|insigne|insignes|mérite|mérites|mérité|gagner|gagne|gagné",
    "une rareté": "rare|rares|rareté|épique|épiques|epic|légendaire|légendaires|legendary|mythique|mythiques|mythic|unique|uniques|exceptionnel|exceptionnelle|exceptionnels|exceptionnelles|collector|exclusif|exclusifs|exclusive|exclusives|exclusivité",
    "un manque ou une urgence": "stock|stocks|édition limitée|série limitée|temps limité|durée limitée|limited|offre|offres|promo|promos|promotion|promotions|solde|soldes|rabais|derniers exemplaires|dernière chance|dernier jour|derniers jours|bientôt|vite|dépêche toi|aujourd’hui seulement|profite|profitez|ne rate pas|plus jamais",
    "un hasard": "chance|chances|hasard|tirage|tirages|loterie|aléatoire|surprise|surprises|probabilité|probabilités|loot|lucky|gemme|gemmes|jeton|jetons|crédits",
    "une puissance": "puissance|puissant|puissante|puissants|puissantes|power|dégât|dégâts|damage|vitesse|speed|rapide|rapides|bonus|avantage|avantages|critique|critiques|de portée|longue portée|portée accrue|soin|soins|heal|protection|protège|protègent|armure|armor|résistance|défense|attaque|attaques|statistique|statistiques|plus fort|plus forte|plus loin|imbattable|invincible",
    "un rôle en combat": "combat|combats|combattre|bataille|batailles|un sort|tes sorts|des sorts|les sorts|sortilège|sortilèges|incantation|ennemi|ennemis|adversaire|adversaires|cible|cibles|riposte|ripostes|donjon|donjons|raid|raids|boss",
}
BANNED_NAMES = "kwang|yin|voyageur|paragon"           # noms de travail et marques qui ne nous appartiennent pas

# Une phrase que chaque signe réservé doit savoir reconnaître : le contrôle se contrôle lui-même.
PROBES = {
    "molt_plates": "Des plaques de mue couvrent les épaules.",
    "glowing_thread": "Un fil lumineux court dans les coutures.",
    "knotted_cord": "Une cordelette à nœuds pend à la ceinture.",
    "odd_button": "Un bouton dépareillé en trop.",
    "city_patches": "De petites pièces cousues en rang sur la manche gauche.",
    "wet_steps": "Des pas mouillés derrière toi, loin de l’eau.",
    "titles": "Un titre s’affiche sous le nom.",
}

Offer = namedtuple("Offer", "item name lines percent cents")      # lines : (pièce, nom, prix seule)


class Refused(ValueError):
    """Demande refusée. Le message peut être montré au joueur."""


def need(ok, text):
    if not ok:
        raise Refused(text)


# -- lecture ----------------------------------------------------------------
def strict_json(text):
    """JSON sans surprise : ni clé en double, ni nombre à virgule, ni NaN. Deux programmes y lisent la même chose."""
    def pairs(rows):
        need(len(dict(rows)) == len(rows), "clé en double")
        return dict(rows)

    def no(value):
        raise Refused("nombre refusé : " + value[:20])
    try:
        return json.loads(text.decode("utf-8") if type(text) is bytes else text, object_pairs_hook=pairs, parse_float=no, parse_constant=no)
    except Refused:
        raise
    except (ValueError, RecursionError) as error:
        raise Refused("JSON illisible") from error


def shape(value, form, where):
    """Compare une valeur à sa forme : dictionnaire fermé, liste, fonction, ou constante à respecter telle quelle.

    Une clé suivie de « ? » est facultative. Une fonction répond oui, non, ou rend la forme qui convient à cette valeur."""
    if callable(form):
        form = form(value)
        if type(form) is not dict:
            return need(form, where + " : valeur refusée")
    if type(form) is dict:
        need(type(value) is dict, where + " : objet attendu")
        keys = {k.rstrip("?"): v for k, v in form.items()}
        extra, missing = sorted(set(value) - set(keys)), sorted({k for k in form if not k.endswith("?")} - set(value))
        need(not extra, "%s : clé inconnue « %s »" % (where, ", ".join(map(str, extra))))
        need(not missing, "%s : clé absente « %s »" % (where, ", ".join(missing)))
        for key, part in value.items():
            shape(part, keys[key], where + "." + key)
    elif type(form) is list:
        need(type(value) is list and value, where + " : liste attendue")
        for i, part in enumerate(value):
            shape(part, form[0], "%s[%d]" % (where, i))
    else:
        need(type(value) is type(form) and value == form, "%s : doit rester %r" % (where, form))


def one_of(*values):
    return lambda v: type(v) is str and v in values


def between(low, high, step=1):
    return lambda v: type(v) is int and low <= v <= high and v % step == 0


def matches(pattern, longest=80):
    rule = re.compile(pattern)
    return lambda v: type(v) is str and len(v) <= longest and rule.fullmatch(v) is not None


# Texte montré au joueur : ni caractère invisible, ni lettre d'un autre alphabet qui imiterait la nôtre.
letters = matches(r"[0-9A-Za-zÀ-ÖØ-öø-ÿŒœ’«»,.;:!?()…% /-]{2,}", 300)


def phrase(value):
    return letters(value) and value == " ".join(value.split())


def short(longest):
    return lambda v: phrase(v) and len(v) <= longest


ident, flag = matches(r"[a-z]+(_[a-z]+)*"), lambda v: type(v) is bool
price, color, path = between(PRICE_MIN, 5000, EURO), matches(r"#[0-9A-F]{6}"), matches(r"[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*(\.[a-z0-9]+)?", 120)


def day(value):
    """Date écrite « 2027-04-30 », ou rien tant qu'elle n'est pas choisie."""
    try:
        return value is None or type(value) is str and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def pair(low, high):
    return lambda v: type(v) is list and len(v) == 2 and all(type(x) is int for x in v) and low <= v[0] < v[1] <= high


def product(row):
    """Forme d'une pièce, selon sa sorte. Prix, statistique, rareté, quantité : ces clés n'existent pas."""
    kind = row.get("kind") if type(row) is dict else None
    return {
        "id": matches(r"shop(_[a-z]+)+", ID_MAX), "workshop": ident, "kind": one_of(*PER_WORKSHOP), "name": short(NAME_MAX), "look": short(TEXT_MAX), "detail": short(TEXT_MAX),
        "state": one_of(*STATES), "source?": path, "rights_review?": one_of("pending", "done"), "retired?": True, "passing?": {"from": day, "until": day},
        **({"class": ident} if kind == "weapon" else {"moment": ident} if kind == "effect" else {}),
    }


SHAPE = {
    "schema_version": 1, "status": one_of("proposal_not_for_sale", "for_sale"), "open": flag,
    "rules": {
        "power": "none", "found_in_game": False, "tradable": "resale_only", "giftable": False, "lost_on_death": False, "looted_by_players": False,
        "owned_by": "account", "kept_if_retired": True, "origin_shown": True, "base_look_option": True, "effects_in_combat": False,
        "currency": "EUR", "vat_included": True, "same_price_for_everyone": True, "virtual_currency": False, "random_draw": False,
        "limited_time": "passing_pieces_only", "passing_days_min": between(28, 365), "passing_reissued": False, "countdown": False,
        "limited_stock": False, "promotions": False, "solicitation": "never",
        "bundle_percent": between(50, 100), "bundle_min_pieces": between(2, 10), "terms_version": phrase,
        "quote_min": between(5, 60), "order_min": between(10, 120), "orders_per_day_max": between(1, 50),
        "withdrawal_days": 14, "withdrawal_margin_days": between(4, 30), "refund_max_days": between(1, 14), "rebuy_needs_waiver": True,
        "adult_age": 18, "spending_off_by_default": True, "cap_choices_cents": [between(EURO, 20000, EURO)],
        "cap_raise_delay_h": between(24, 720), "minor_cap_max_cents": between(EURO, 5000, EURO),
        # Revente entre joueurs : de l'or du jeu, jamais de l'argent. Le vendeur reçoit un or à part, qui ne paie que de l'apparence et du décor :
        # choix du propriétaire du projet, 2 janvier 2027. Il remplace celui du 30 décembre 2026, où cet or payait tout.
        "resale": {
            "currency": "gold", "cash_out": False, "proceeds": "style_gold", "sellers": "adults", "buyer_picks_seller": False,
            "hold_days": between(20, 180), "protect_days": between(3, 30), "block_days": between(7, 180), "fee_percent": between(5, 30),
            "sales_max": between(1, 10), "gold_max": between(500, 50000), "purchases_max": between(1, 30), "window_days": between(20, 180),
            "usual_sales_min": between(5, 50), "usual_sales_max": between(10, 200), "spread": between(2, 10),
            "first_prices_gold": {kind: pair(10, 100000) for kind in PER_WORKSHOP}, "text": phrase,
        },
        "reserved_signs": [{"id": ident, "means": ident, "text": phrase, "words": [phrase], "with?": [phrase]}], "text": phrase,
    },
    "labels": {
        "order": "Commande avec obligation de paiement", "withdraw": "Renoncer au contrat ici", "withdraw_confirm": "Confirmer la rétractation",
        "waiver_now": phrase, "waiver_lost": phrase, "origin": phrase, "closed": phrase, "passing": matches(r"[^%]*%s[^%]*", 120),
    },
    "kinds": [{"id": one_of(*PER_WORKSHOP), "name": phrase, "price_cents": price, "text": phrase}],
    "moments": [{"id": ident, "name": phrase, "in_combat": False}],
    "before_opening": [{"id": one_of(*BEFORE_OPENING), "done": flag, "text": phrase}],
    "workshops": [{
        "id": ident, "name": phrase, "zone_id": ident, "craft": phrase, "pitch": phrase, "mark": phrase,
        "palette": {"main": color, "trim": color, "accent": color, "metal": color}, "materials": [phrase], "traits": [phrase], "rejected": [phrase],
    }],
    "products": [product],
    "bundles": [{"id": matches(r"shop_set_[a-z]+", ID_MAX), "name": short(SET_MAX), "workshop": ident}],
}


# -- mots ---------------------------------------------------------------------
@lru_cache(maxsize=4096)
def plain(text):
    """Minuscules, sans accents ni ponctuation : « Été Pressé » et « ete-presse » sont le même nom."""
    flat = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe").replace("æ", "ae"))
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in flat if not unicodedata.combining(c))))


@lru_cache(maxsize=256)
def _any_of(words):
    return re.compile(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(map(plain, words)))


def said(text, words):
    """Mots ou suites de mots présents en entier : « rang » ne se lit pas dans « étrange »."""
    return _any_of(tuple(words)).findall(plain(text))


def shows(text, sign):
    """Vrai si ce texte décrit un signe réservé à ce qui se gagne en jeu."""
    return bool(said(text, sign["words"])) and ("with" not in sign or bool(said(text, sign["with"])))


def midnight(text):
    return int(datetime.combine(date.fromisoformat(text), datetime.min.time(), timezone.utc).timestamp())


def total(prices, percent):
    """Remise d'ensemble arrondie à l'euro inférieur : jamais plus que la somme des pièces."""
    return sum(prices) if percent == 100 else sum(prices) * percent // 100 // EURO * EURO


# -- catalogue ------------------------------------------------------------------
class Catalog:
    """Gamme lue une fois, partagée en lecture seule."""

    def __init__(self, raw):
        shape(raw, SHAPE, "paid_shop")
        self.raw, self.rules, self.labels = raw, raw["rules"], raw["labels"]
        for table in ("kinds", "moments", "before_opening", "workshops", "products", "bundles"):
            rows = {r["id"]: r for r in raw[table]}
            need(len(rows) == len(raw[table]), table + " : identifiant en double")
            setattr(self, table, rows)
        for p in self.products.values():
            need(p["workshop"] in self.workshops and p["kind"] in self.kinds and p.get("moment") in (None, *self.moments), p["id"] + " : atelier, sorte ou moment inconnu")
        need(all(b["workshop"] in self.workshops for b in self.bundles.values()), "ensemble sans atelier")
        self.mark = sha256(json.dumps(raw, ensure_ascii=False, sort_keys=True).encode()).hexdigest()      # le journal dit quelle gamme était en place
        self.missing = [i for i in BEFORE_OPENING if not self.before_opening.get(i, {}).get("done")]
        self.open = raw["open"] and not self.missing

    @classmethod
    def load(cls, file=DATA):
        return cls(strict_json(Path(file).read_bytes()))

    def price(self, product_id):
        return self.kinds[self.products[product_id]["kind"]]["price_cents"]

    def parts(self, bundle_id):
        """Pièces d'un ensemble. Une pièce retirée n'en fait plus partie ; une pièce de passage se vend toujours seule."""
        return tuple(i for i, p in self.products.items() if p["workshop"] == self.bundles[bundle_id]["workshop"] and not p.get("retired") and "passing" not in p)

    def dates(self, item):
        """Ouverture et fermeture d'une pièce de passage, ou rien si elle n'en est pas une ou n'a pas encore ses dates.

        Elle ferme quand son dernier jour est fini partout sur Terre : la date écrite est vraie dans tous les fuseaux horaires."""
        p = self.products[item].get("passing")
        return (midnight(p["from"]), midnight(p["until"]) + 2 * DAY) if p and p["from"] and p["until"] else None

    def on_sale(self, item, now):
        """Fermé par défaut : boutique ouverte, toutes les conditions remplies, pièce approuvée, pas retirée et, si elle est de passage, entre ses deux dates."""
        if item in self.bundles:
            return len(self.parts(item)) >= self.rules["bundle_min_pieces"] and all(self.on_sale(i, now) for i in self.parts(item))
        p, dates = self.products[item], self.dates(item)
        return self.open and p["state"] == "approved" and not p.get("retired", False) and ("passing" not in p or dates is not None and dates[0] <= now < dates[1])

    def offer(self, item, taken, now):
        """Ce que contient une demande et ce qu'elle coûte, pour quelqu'un qui a déjà `taken`. Aucun prix ne vient d'ailleurs."""
        need(item in self.products or item in self.bundles, "Pièce inconnue")
        need(self.on_sale(item, now), "Cette pièce n’est pas en vente")
        if item in self.products:
            need(item not in taken, "Tu as déjà cette pièce, ou ta commande est en cours")
            name, pieces, percent = self.products[item]["name"], (item,), 100
        else:
            name, pieces, percent = self.bundles[item]["name"], tuple(i for i in self.parts(item) if i not in taken), self.rules["bundle_percent"]
            need(len(pieces) >= self.rules["bundle_min_pieces"], "Il te manque trop peu de pièces de cet atelier : prends-les une par une")
        lines = tuple((i, self.products[i]["name"], self.price(i)) for i in pieces)
        return Offer(item, name, lines, percent, total([c for _, _, c in lines], percent))

    @cached_property
    def faults(self):
        """Tout ce qui, dans ce fichier seul, trahirait les règles. Vide si tout va bien ; sinon le serveur ne démarre pas."""
        bad, raw, rules = [], self.raw, self.rules

        def ok(cond, text):
            if not cond:
                bad.append(text)

        ok(tuple(self.before_opening) == BEFORE_OPENING, "la liste des conditions d’ouverture a changé")
        ok(not raw["open"] or not self.missing, "boutique ouverte alors qu’il manque : " + ", ".join(self.missing))
        ok(raw["open"] == (raw["status"] == "for_sale"), "« open » et « status » se contredisent")
        ok(not raw["open"] or not rules["terms_version"].startswith("draft"), "boutique ouverte avec des conditions de vente au brouillon")

        caps, prices = rules["cap_choices_cents"], [k["price_cents"] for k in self.kinds.values()]
        ok(set(self.kinds) == set(PER_WORKSHOP), "une sorte de pièce manque")
        ok(caps == sorted(set(caps)) and caps[0] >= max(prices), "plafonds : croissants, et le plus petit doit suffire pour une pièce")
        ok(caps[0] <= rules["minor_cap_max_cents"] < caps[-1], "le plafond d’un mineur doit rester le plus bas")

        ok(len(self.workshops) == WORKSHOPS and {b["workshop"]: i for i, b in self.bundles.items()} == {w: "shop_set_" + w for w in self.workshops}, "%d ateliers, et un ensemble pour chacun" % WORKSHOPS)
        classes = {p["class"] for p in self.products.values() if "class" in p}
        for w in self.workshops:
            rows = [p for p in self.products.values() if p["workshop"] == w and "passing" not in p]
            ok(Counter(p["kind"] for p in rows) == PER_WORKSHOP, w + " : il faut cinq armes, une tenue, une monture, deux objets et un effet")
            ok({p.get("class") for p in rows if p["kind"] == "weapon"} == classes, w + " : une classe n’a pas son arme")
        ok(len(self.products) <= LOOKS_MAX, "plus de pièces que le serveur de jeu n’en accepte par compte")
        for i, p in self.products.items():
            when = p.get("passing") or {"from": None, "until": None}
            ok((when["from"] is None) == (when["until"] is None), i + " : il faut les deux dates, ou aucune")
            dates = self.dates(i)
            ok(not dates or dates[1] - dates[0] > rules["passing_days_min"] * DAY, "%s : en vente moins de %d jours" % (i, rules["passing_days_min"]))
        r = rules["resale"]
        ok(r["hold_days"] > rules["withdrawal_days"] + rules["withdrawal_margin_days"], "revente : une pièce que l’on peut encore rendre ne doit pas pouvoir se revendre")
        ok(r["window_days"] <= r["hold_days"], "revente : un même compte compterait deux fois dans le prix habituel d’une pièce")
        ok(r["usual_sales_min"] <= r["usual_sales_max"], "revente : il faut plus de ventes pour un prix habituel qu’on n’en garde")

        names = Counter(plain(r["name"]) for r in (*self.products.values(), *self.workshops.values(), *self.bundles.values()))
        ok(max(names.values()) == 1, "nom en double : " + ", ".join(n for n, k in names.items() if k > 1))

        signs = {s["id"]: s for s in rules["reserved_signs"]}
        ok(set(signs) == set(PROBES), "la liste des signes réservés a changé")
        for i, sentence in PROBES.items():
            ok(i in signs and shows(sentence, signs[i]), i + " : le contrôle ne reconnaît plus ce signe")
        for row in (*self.products.values(), *self.workshops.values(), *self.bundles.values()):
            texts = [row[k] for k in ("id", "name", "look", "detail", "craft", "pitch", "mark") if k in row] + row.get("materials", []) + row.get("traits", [])
            for what, words in FORBIDDEN.items():
                found = [w for t in texts for w in said(t, words.split("|"))]
                ok(not found, "%s : promet %s (« %s »)" % (row["id"], what, ", ".join(found)))
            for s in signs.values():
                ok(not any(shows(t, s) for t in texts), "%s : porte un signe réservé à ce qui se gagne en jeu (%s)" % (row["id"], s["id"]))
        found = said(json.dumps(raw, ensure_ascii=False), BANNED_NAMES.split("|"))
        ok(not found, "nom à ne pas employer : " + ", ".join(found))
        for p in self.products.values():
            ok(STATES.index(p["state"]) < STATES.index("mesh_draft") or {"source", "rights_review"} <= set(p), p["id"] + " : un modèle existe, il faut dire d’où il vient (« source ») et où en est la relecture de ses droits (« rights_review »)")
            ok(p["state"] != "approved" or p.get("rights_review") == "done", p["id"] + " : approuvée sans que ses droits aient été relus")
        return tuple(bad)
