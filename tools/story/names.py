"""Noms d'AELYRA : chacun est inventé pour le jeu, et `design/data/name_origins.json` dit ce qu'il veut dire.

La table sert à la traduction, qui doit refaire chaque jeu de mots, et à ne jamais reprendre un nom déjà porté ailleurs.
Les identifiants gardent les anciens noms : ils ne s'affichent pas, et d'autres systèmes les lisent.
"""
import re

from . import texts
from .data import DATA, VOIES, read
from .explore import check

KEYS = ("voie", "quai_key")  # une voie y est une clé, qui garde l'ancien nom
KINDS = ("hero", "npc", "mention", "mount")


def shown(value):
    """Toutes les chaînes d'une table, sauf les clés de voie."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        yield from (x for k, v in value.items() if k not in KEYS for x in shown(v))
    elif isinstance(value, list):
        yield from (x for v in value for x in shown(v))


def everything():
    """Les chaînes de chaque fichier de design/data, sauf la table des noms elle-même."""
    return {path.relative_to(DATA).as_posix(): tuple(shown(read(path))) for path in sorted(DATA.rglob("*.json")) if path.name != "name_origins.json"}


def words(name):
    return {w for w in name.split() if w[0].isupper()}


def forgotten(origins):
    """Reconnaît un ancien nom, même en capitales, sauf les mots courants et ceux que le nouveau nom garde."""
    old = set().union(*(words(r["was"]) - words(r["name"]) for r in origins["records"])) - set(origins["rules"]["common_words"])
    return re.compile(rf"(?<![\w-])(?:{'|'.join(sorted({x for w in old for x in (w, w.upper())}))})(?![\w-])")


def check_origins(data):
    origins, rules, npcs = data["origins"], data["origins"]["rules"], data["npcs"]
    rows = {r["id"]: r for r in origins["records"]}
    check(len(rows) == len(origins["records"]) and all(r["kind"] in KINDS and r["name"] and r["meaning"] for r in rows.values()), "Noms : ligne en double ou incomplète")
    check(npcs["mahe"]["name"] == texts.NEUTRAL, f"Noms : {texts.NEUTRAL} a changé de nom, la règle du genre ne le lirait plus")
    check(set(data["heroes"]) == set(VOIES), "Noms : chaque voie a son héros")
    mounts = {m["id"]: m["name"] for m in data["mounts"]}
    for kind, names in (("hero", data["heroes"]), ("npc", {i: n["name"] for i, n in npcs.items() if i not in rules["titles"]}),
                        ("mount", {i: mounts.get(i) for i, r in rows.items() if r["kind"] == "mount"})):
        ours = {i: r["name"] for i, r in rows.items() if r["kind"] == kind}
        check(ours == names, f"Noms : sans origine, ou différent d'une table à l'autre, {sorted(set(ours.items()) ^ set(names.items()), key=str)[:4]}")
    names, taken = [r["name"] for r in rows.values()], {t["name"].lower() for t in origins["taken"]}
    check(len(set(names)) == len(names), "Noms : deux personnages portent le même")
    for i, row in rows.items():
        check(not taken & {w.lower() for w in words(row["name"])}, f'Noms : {row["name"]} existe déjà ailleurs')
        for family in rules["families"]:
            check(row["name"].split()[0].endswith(family["ending"]) == (i in family["members"]),
                  f'Noms : {row["name"]}, la finale -{family["ending"]} est réservée à {family["people"]}')
    old, said = forgotten(origins), data["shown"]
    for table, strings in said.items():
        for text in strings:
            check(not old.search(text), f"Noms : un ancien nom reste dans {table}, « {text[:60]} »")
    said = "\n".join(text for strings in said.values() for text in strings)
    check(not (lost := [r["name"] for r in rows.values() if r["name"] not in said]), f"Noms : cités nulle part, {lost}")
    return len(rows)
