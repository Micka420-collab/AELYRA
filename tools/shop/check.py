"""Vérifie la boutique payante et ses frontières avec le jeu : python -m tools.shop.check"""
from functools import lru_cache
import json
import sys
from time import time

from .catalog import Catalog, ROOT, Refused, plain

DESIGN = ROOT / "design"


@lru_cache(maxsize=2)
def elsewhere(design=DESIGN):
    """Tout ce que disent les autres données : leur texte brut, et chaque clé ou valeur prise en entier."""
    raw, strings, tables = [], set(), {}

    def walk(value):
        if type(value) is str:
            strings.add(plain(value))
        elif type(value) is dict:
            for key, part in value.items():
                strings.add(plain(key))
                walk(part)
        elif type(value) is list:
            for part in value:
                walk(part)
    for file in sorted(design.rglob("*.json")):
        if file.name != "paid_shop.json":
            raw.append(file.read_text("utf-8"))
            table = tables[file.relative_to(design).as_posix()] = json.loads(raw[-1])
            walk(table)
    return "\n".join(raw), strings, tables


def problems(catalog, design=DESIGN):
    """Fautes du catalogue lui-même, puis tout ce qui le ferait toucher au jeu. Vide si tout va bien."""
    bad = list(catalog.faults)

    def ok(cond, text):
        if not cond:
            bad.append(text)

    text, strings, tables = elsewhere(design)
    zones, classes = ({r["id"] for r in tables[t]["records"]} for t in ("data/zones.json", "data/classes.json"))
    ok({p["class"] for p in catalog.products.values() if "class" in p} == classes, "les classes d’armes ne sont pas celles du jeu")
    for w in catalog.workshops.values():
        ok(w["zone_id"] in zones, w["id"] + " : lieu inconnu")
    # Une pièce payante n'est ni un butin, ni une récompense, ni une recette, ni une marchandise : son nom et son identifiant ne servent nulle part ailleurs.
    for row in (*catalog.products.values(), *catalog.bundles.values()):
        ok(row["id"] not in text, row["id"] + " : cité dans une autre donnée du jeu")
    # Les noms des habitants, ceux qui ont été écartés et les finales de leurs familles restent aux personnages.
    endings = tuple(plain(family["ending"]) for family in tables["data/name_origins.json"]["rules"]["families"])
    for row in (*catalog.products.values(), *catalog.workshops.values(), *catalog.bundles.values()):
        ok(plain(row["name"]) not in strings, "%s : « %s » existe déjà dans le jeu" % (row["id"], row["name"]))
        ok(not any(word.endswith(endings) for word in plain(row["name"]).split()), "%s : « %s » se termine comme un nom de personnage" % (row["id"], row["name"]))
    # Les signes de ce qui se gagne s'écrivent avec l'histoire : un signe ajouté là-bas doit l'être ici, sinon il pourrait se vendre.
    earned = {sign["id"] for sign in tables.get("data/evolution.json", {}).get("signs", ())}
    ok(not earned or earned == {sign["id"] for sign in catalog.rules["reserved_signs"]}, "les signes réservés ne sont pas ceux de « evolution.json »")
    for p in catalog.products.values():
        ok("source" not in p or (ROOT / p["source"]).exists(), p["id"] + " : « source » ne mène à rien")
    return bad


def main():
    try:
        catalog = Catalog.load()
        bad = problems(catalog)
    except (Refused, KeyError, OSError, ValueError) as error:
        bad = ["données illisibles : %s" % (error or repr(error))]
    if bad:
        print("\n".join("ERREUR : " + x for x in bad))
        return 1
    door = "boutique ouverte" if catalog.open else "boutique fermée, %d conditions à remplir avant d’ouvrir" % len(catalog.missing)
    now = int(time())
    print("OK : %d pièces dans %d ateliers, dont %d de passage, %d ensembles, %d pièces en vente, %s." % (
        len(catalog.products), len(catalog.workshops), sum("passing" in p for p in catalog.products.values()), len(catalog.bundles), sum(catalog.on_sale(i, now) for i in catalog.products), door))
    return 0


if __name__ == "__main__":
    sys.exit(main())
