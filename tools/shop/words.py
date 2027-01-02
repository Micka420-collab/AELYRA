"""Heures, prix et dates tels que l'écran les montre : il n'a rien à calculer ni à arrondir."""
from datetime import datetime, timezone

from .catalog import DAY

MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def iso(at):
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def euros(cents):
    return "%d €" % (cents // 100) if cents % 100 == 0 else "%d,%02d €" % divmod(cents, 100)


def price(cents):
    return euros(cents) + " TTC"


def number(amount):
    return format(amount, ",").replace(",", "\u202f")


def gold(amount):
    return number(amount) + " or"


def style(amount):
    """L'or qu'un vendeur reçoit : il ne paie que de l'apparence et du décor, l'écran ne doit donc jamais le montrer comme de l'or ordinaire."""
    return number(amount) + " or de style"


def parts(of_style, of_bank):
    """Comment un achat est payé : « 300 or de style et 200 or du Comptoir »."""
    return " et ".join(([style(of_style)] if of_style else []) + ([gold(of_bank) + " du Comptoir"] if of_bank else []))


def many(count, name):
    """« 1 vente », « 2 ventes »."""
    return "%d %s%s" % (count, name, "s" if count > 1 else "")


def spell(at):
    day = datetime.fromtimestamp(at, timezone.utc)
    return "%s %s %d" % ("1er" if day.day == 1 else day.day, MONTHS[day.month - 1], day.year)


def last_day(until):
    """Dernier jour écrit en toutes lettres. Il est fini partout sur Terre quand le serveur ferme : la phrase est vraie dans tous les fuseaux."""
    return spell(until - 2 * DAY)


def first_day(at):
    """Premier jour écrit en toutes lettres : même là où ce jour commence le plus tôt, quatorze heures avant l'heure universelle, l'attente est finie."""
    return spell(at + 14 * 3600 + DAY - 1)
