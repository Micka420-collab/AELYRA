"""Données des diamants : une forme fermée, comparée clé par clé.

`design/data/diamonds.json` ne peut rien contenir d'autre que ce qui est écrit ici.
Un objet de la vitrine n'a donc aucune place où ranger une statistique, un bonus,
une date de fin ou un tirage au sort : ces clés n'existent pas, et toute clé
inconnue est refusée. Les règles qui protègent les joueurs sont des constantes :
les changer demande de changer ce fichier, et cela se voit à la relecture.
"""
import json
from pathlib import Path
import re
from types import MappingProxyType

from ..estate.world import Refused, need
from .vows import PARTS

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design" / "data" / "diamonds.json"
STATES = ("brief", "concept_review", "mesh_draft", "tech_review", "game_test", "approved")
KINDS = ("worn", "carried", "home")
NAME_MAX, TEXT_MAX, WORD_MAX, VOW_MAX, ENGRAVING_MAX, REFUSAL_MAX = 24, 84, 28, 120, 60, 70     # ce qui tient à l'écran, texte agrandi


# -- lecture -------------------------------------------------------------------------
def strict_json(text):
    """JSON sans surprise : ni clé en double, ni nombre à virgule, ni NaN."""
    def pairs(rows):
        need(len(dict(rows)) == len(rows), "clé en double")
        return dict(rows)

    def no(value):
        raise Refused("nombre refusé : " + value[:20])
    try:
        return json.loads(text, object_pairs_hook=pairs, parse_float=no, parse_constant=no)
    except Refused:
        raise
    except (ValueError, RecursionError) as error:
        raise Refused("JSON illisible") from error


def shape(value, form, where):
    """Compare une valeur à sa forme : dictionnaire fermé, liste, fonction qui répond oui ou non, ou constante. « ? » : facultatif."""
    if callable(form):
        need(form(value), where + " : valeur refusée")
    elif type(form) is dict:
        need(type(value) is dict, where + " : objet attendu")
        keys = {k.rstrip("?"): part for k, part in form.items()}
        extra, missing = sorted(set(value) - set(keys)), sorted({k for k in form if not k.endswith("?")} - set(value))
        need(not extra and not missing, "%s : clé inconnue ou absente « %s »" % (where, ", ".join(extra + missing)))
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


def between(low, high):
    return lambda v: type(v) is int and low <= v <= high


def table(key, part):
    """Dictionnaire dont les clés sont libres mais bien formées."""
    return lambda v: type(v) is dict and bool(v) and all(key(k) and part(x) for k, x in v.items())


ident = lambda v: type(v) is str and len(v) <= 40 and re.fullmatch(r"[a-z]+(_[a-z]+)*", v) is not None
flag = lambda v: type(v) is bool
percent = between(0, 100)


def short(longest):
    """Texte montré au joueur : ni caractère invisible, ni lettre d'un autre alphabet qui imiterait la nôtre."""
    return lambda v: type(v) is str and len(v) <= longest and v == " ".join(v.split()) and re.fullmatch(r"[0-9A-Za-zÀ-ÖØ-öø-ÿŒœ’«»,.;:!?()…%{}€· -]{2,}", v) is not None


# Ce qui protège les joueurs, et l'économie du jeu. Ces lignes ne se règlent pas dans les données : les changer demande de changer ce fichier.
RULES_THAT_PROTECT = {
    "power": "none", "random_draw": False, "expires": False, "price_can_rise": False, "limited_time": False, "giftable": False, "tradable": False, "to_gold": False,
    "lost_on_death": False, "owned_by": "account", "bundles": False, "sold_to": "adults", "price_shown_in_euros": True, "presence_reward": False,
}
SHAPE = {
    "schema_version": 1, "status": one_of("proposal_not_open", "open"), "open": flag, "motto": short(TEXT_MAX),
    "rules": {
        **RULES_THAT_PROTECT,
        "price_cents": between(50, 500), "voucher_max": between(10, 500), "dry_h": between(24, 168), "word_every_h": between(12, 48), "words_kept": between(1, 7),
        "least_new_percent": between(1, 100), "return_days": 14, "return_margin_days": between(2, 30), "watch_percent": between(50, 100), "news": between(5, 200),
    },
    "parts": [{"id": one_of(*PARTS), "text": short(VOW_MAX)}],
    "words": [{"id": ident, "name": short(WORD_MAX), "text": short(VOW_MAX), "parts": [one_of(*PARTS)], "weekly": flag}],
    "bands": [{"least_percent": percent, "diamonds": between(0, 9)}],
    "measured": {"by": "python -m tools.diamonds.measure --write", "on": lambda v: type(v) is str and re.fullmatch(r"20\d\d-[01]\d-[0-3]\d", v) is not None, "runs": between(20, 1000), "players": "artificial"},
    "doors": [{"id": ident, "strength_percent": between(50, 100), "in_time_s": {"full": between(30, 3600), "less": between(30, 3600)}, "success": table(ident, lambda v: type(v) is list and len(v) == 2 and all(map(percent, v))),
               "witness": lambda v: type(v) is str and re.fullmatch(r"[0-9a-f]{12}", v) is not None}],
    "weeks": [lambda v: type(v) is list and len(v) == 2 and all(map(ident, v))],
    "place": {"id": ident, "name": short(NAME_MAX), "zone_id": ident, "npc_id": lambda v: v is None or ident(v), "text": short(TEXT_MAX)},
    "objects": [{
        "id": ident, "name": short(NAME_MAX), "text": short(TEXT_MAX), "kind": one_of(*KINDS), "price": between(1, 60), "earned_only": flag, "state": one_of(*STATES),
        "does": short(200), "traits": [short(120)], "rejected": [short(160)], "source?": lambda v: type(v) is str and len(v) <= 120, "rights_review?": one_of("pending", "done"),
    }],
}


def reached(week, hours=10):
    """Niveau supposé d'une personne assidue (dix heures par semaine) à la fin de cette semaine, compté comme tools/estate/economy.py."""
    return min(24, 1 + int((hours * (week + 1)) ** .5))


def dump(raw):
    """Le fichier, toujours écrit de la même façon : une ligne par règle et par fiche, sauf les objets, que l'on relit à plusieurs."""
    line = lambda v: json.dumps(v, ensure_ascii=False)
    rows = []
    for key, value in raw.items():
        if key == "objects":
            body = "[\n" + ",\n".join("    " + json.dumps(x, ensure_ascii=False, indent=2).replace("\n", "\n    ") for x in value) + "\n  ]"
        elif type(value) is list:
            body = "[\n" + ",\n".join("    " + line(x) for x in value) + "\n  ]"
        elif key == "rules":
            body = "{\n" + ",\n".join("    %s: %s" % (line(k), line(v)) for k, v in value.items()) + "\n  }"
        else:
            body = line(value)
        rows.append("  %s: %s" % (line(key), body))
    return "{\n" + ",\n".join(rows) + "\n}\n"


class Catalog:
    """Données vérifiées, en lecture seule. Ce qu'une parole rapporte se déduit de sa difficulté mesurée, il ne s'écrit nulle part."""

    def __init__(self, raw):
        shape(raw, SHAPE, "diamonds")
        self.raw, self.rules, self.place, self.open = raw, MappingProxyType(raw["rules"]), raw["place"], raw["open"]
        self.words, self.doors, self.objects = ({x["id"]: x for x in raw[name]} for name in ("words", "doors", "objects"))
        for name in ("words", "doors", "objects", "parts"):
            need(len({x["id"] for x in raw[name]}) == len(raw[name]), name + " : identifiant en double")
        self.weeks = tuple(tuple(x) for x in raw["weeks"])
        self.pays = {door: {word: self.worth(row["success"][word]) for word in self.words if word in row["success"] and self.worth(row["success"][word])} for door, row in self.doors.items()}

    @classmethod
    def load(cls, path=DATA):
        return cls(strict_json(Path(path).read_text("utf-8")))

    def worth(self, success):
        """Diamants d'une parole, selon la réussite de très bons joueurs puis de joueurs ordinaires. Trop facile ou jamais réussie : zéro, elle n'est pas proposée."""
        expert, usual = success
        score = (expert + usual) // 2
        return next((b["diamonds"] for b in self.raw["bands"] if score >= b["least_percent"]), 0)

    def stock(self):
        """Diamants que le jeu peut donner à une personne en un an : par les paroles de toujours, puis par celles des semaines."""
        return sum(n for row in self.pays.values() for word, n in row.items() if not self.words[word]["weekly"]), sum(self.pays[door][word] for door, word in self.weeks)

    def on_sale(self, object_id):
        row = self.objects.get(object_id)
        return row is not None and self.open and row["state"] == "approved"
