"""Les tableaux de la page des diamants, tirés des données : personne ne recopie un chiffre à la main.

    python -m tools.diamonds.pages                # dit ce qui n'est plus vrai dans docs/production/DIAMANTS.md
    python -m tools.diamonds.pages --corrige      # réécrit les tableaux

Chaque tableau se trouve entre deux commentaires que GitHub ne montre pas.
"""
import argparse
import re
import sys

from ..combat.reference import Reference
from .catalog import ROOT, Catalog
from .vows import clock
from .year import MARKS, PEOPLE, Year

PAGE = ROOT / "docs" / "production" / "DIAMANTS.md"
PLACES = {"worn": "Sur soi", "carried": "Avec soi", "home": "Chez soi"}


def grid(head, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in (head, ["---"] * len(head), *rows))


def span(values, unit=""):
    low, high = min(values), max(values)
    return "%d%s" % (low, unit) if low == high else "%d à %d%s" % (low, high, unit)


def words(c, ref):
    rows = []
    for i, w in c.words.items():
        doors = [d for d in c.pays if c.pays[d].get(i) and (not w["weekly"] or (d, i) in c.weeks)]
        good, usual = zip(*(c.doors[d]["success"][i] for d in doors))
        rows.append(("**%s**" % w["name"], w["text"].replace("{temps}", "N minutes"), "Une semaine" if w["weekly"] else "Toujours", len(doors), span([c.pays[d][i] for d in doors]), span(good, " %"), span(usual, " %")))
    return grid(("Parole", "Ce que l'on promet", "Proposée", "Portes", "Diamants", "Tenue par de très bons joueurs", "Par des joueurs ordinaires"), rows)


def doors(c, ref):
    rows = []
    for d, row in sorted(c.doors.items(), key=lambda x: (ref.dungeons[x[0]]["recommended_level"], x[0])):
        t = row["in_time_s"]
        weekly = sum(c.pays[x][w] for x, w in c.weeks if x == d)
        rows.append((ref.dungeons[d]["name"], ref.dungeons[d]["recommended_level"], ref.dungeons[d]["group_target"], "%d %%" % row["strength_percent"], clock(t["full"]), clock(t["less"]),
                     sum(n for w, n in c.pays[d].items() if not c.words[w]["weekly"]), weekly))
    rows.append(("**Total**", "", "", "", "", "", "**%d**" % sum(x[6] for x in rows), "**%d**" % sum(x[7] for x in rows)))
    return grid(("Donjon", "Niveau", "Groupe", "Force laissée", "Temps, au complet", "Temps, à un de moins", "Diamants, toujours", "Diamants, au fil de l'année"), rows)


def euros(cents):
    return ("%d €" % (cents // 100) if cents % 100 == 0 else "%d,%02d €" % divmod(cents, 100))


def objects(c, ref):
    return grid(("Objet", "Où", "Diamants", "En euros", "Ce que l'on lit dans la vitrine"),
                [("**%s**" % x["name"], PLACES[x["kind"]], x["price"], euros(x["price"] * c.rules["price_cents"]), x["text"]) for x in sorted(c.objects.values(), key=lambda x: (-x["price"], x["id"]))])


def bands(c, ref):
    rows, above = [], None
    for b in c.raw["bands"]:
        rows.append(("%d %% et plus" % b["least_percent"] if above is None else "%d à %d %%" % (b["least_percent"], above - 1) if b["least_percent"] else "Moins de %d %%" % above, b["diamonds"] or "Rien : la parole n'est pas proposée"))
        above = b["least_percent"]
    return grid(("Réussite moyenne mesurée", "Diamants par personne"), rows)


def year(c, ref):
    table = Year(teams=40, seed=3, catalog=c).run(365).table()
    hours = {k: ("%.1f h, %d jours sur 100" % (row[2], 100 * row[3])).replace(".0 h", " h").replace(".", ",") for k, row in PEOPLE.items()}
    return grid(("Joueur simulé", "Joue", *("Jour %d" % m for m in MARKS), "Premier objet", "Objets en un an", "Paroles données", "Tenues"),
                [("**%s**" % k.capitalize(), hours[k], *(round(r["diamonds"][m]) for m in MARKS), "jour %d" % r["first_object_day"], round(r["objects"][365]), round(r["given"]), round(r["kept"])) for k, r in table.items()])


TABLES = {"paroles": words, "portes": doors, "objets": objects, "paliers": bands, "annee": year}


def rewrite(text, c=None, ref=None, only=None):
    """Le même texte, avec ses tableaux à jour."""
    c, ref = c or Catalog.load(), ref or Reference.load()
    for name, make in TABLES.items():
        mark = re.compile(r"(<!-- diamants:%s\b[^>]*-->\n)(?:.*?\n)?(<!-- fin:%s -->)" % (name, name), re.S)
        if len(mark.findall(text)) != 1:
            raise ValueError("il faut un tableau « %s », et un seul" % name)
        if only is None or name in only:
            made = make(c, ref)
            text = mark.sub(lambda m: m[1] + made + "\n" + m[2], text)
    return text


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--corrige", action="store_true")
    a = p.parse_args()
    old = PAGE.read_text("utf-8")
    new = rewrite(old)
    if a.corrige:
        PAGE.write_text(new, "utf-8")
    elif new != old:
        gone = [line for line in old.splitlines() if line not in new.splitlines()]
        print("\n".join("PLUS VRAI : " + line for line in gone))
        return 1
    print("OK : %s dit la même chose que les données." % PAGE.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
