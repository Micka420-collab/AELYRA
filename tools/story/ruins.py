"""Ruines : une chronique de quarante jours, à reconstituer dans le désordre.

Chaque stèle raconte un jour. Une seule pierre reste vide : les derniers jours reviennent dans une quête.
Les pierres ne disent jamais le mot que l'histoire cache, car celles qui le disaient ont été effacées.
"""
from .data import VOIES, StoryError
from .engine import matches
from .explore import check

OPENING = {"aubree": "Jour {day}. ", "clervie": "Jour d’ombre {day}. "}


def explore(ruin, state):
    """Ce qu'un personnage lit et trouve. Chaque voie remarque des détails que les autres ne voient pas."""
    return {"stele": ruin["stele"], "heart": ruin["heart"], "told": ruin["told"][0],
            "sense": [x["text"] for x in ruin["sense"] if matches(x["when"], state)]}


def last_days(data):
    """Textes des jours que seule la quête finale rend."""
    rules = data["ruin_rules"]
    steps = data["scripts"].get(rules["quest"], {"steps": []})["steps"]
    return [x["text"].strip("« »") for s in steps if s["id"] == rules["step"] for x in s["dialogue"]]


def notebook(data, found, done=frozenset()):
    """Carnet du personnage : une page par jour, vide tant qu'elle n'est pas lue."""
    rules, ruins = data["ruin_rules"], data["ruins"]
    if not set(found) <= set(ruins):
        raise StoryError("Ruine inconnue")
    pages = dict.fromkeys(range(1, rules["days"] + 1))
    pages |= {ruins[i]["day"]: ruins[i]["stele"] for i in found if ruins[i]["day"]}
    if rules["quest"] in done:
        last = last_days(data)
        pages |= {rules["days"] - len(last) + n: text for n, text in enumerate(last, 1)}
    return pages


def honor(data, found, done=frozenset()):
    """Titre de qui a lu tous les jours, ou None."""
    return data["ruin_rules"]["honor"] if all(notebook(data, found, done).values()) else None


def check_ruins(data):
    rules, ruins, seen = data["ruin_rules"], data["ruins"], []
    lost = {n["npc_id"] for n in data["names"].values()}
    days = sorted(r["day"] for r in ruins.values() if r["day"])
    check(days == list(range(1, rules["days"] - len(last_days(data)) + 1)), "Ruines : un jour manque, ou revient deux fois")
    check(len(ruins) == len(days) + 1, "Ruines : une seule pierre doit rester vide")
    check(all(notebook(data, ruins, {rules["quest"]}).values()), "Ruines : le carnet ne peut pas se remplir")
    for name, r in ruins.items():
        check(r["zone_id"] in data["zones"] and r["by"] in rules["marks"], f"{name} : lieu ou main inconnus")
        check(not r["day"] or r["stele"].startswith(OPENING[r["by"]].format(day=r["day"])), f"{name} : la stèle n'annonce pas son jour")
        check(len(r["told"]) == 1 and r["told"][0]["speaker"] in set(data["npcs"]) - lost and not r["told"][0]["when"],
              f"{name} : une seule personne en parle, et tout le monde la connaît")
        check(all(x["speaker"] == "narrator" and len((x["when"] or {}).get("voie", ())) == len(x["when"] or ()) == 1 for x in r["sense"]),
              f"{name} : un détail se réserve à une seule voie")
        seen += [v for x in r["sense"] for v in x["when"]["voie"]]
        said = " ".join([r["stele"], r["heart"], *(x["text"] for x in r["told"] + r["sense"])]).lower()
        check(rules["unsaid"].lower() not in said, f'{name} : dit le mot que les pierres taisent, « {rules["unsaid"]} »')
    check(len({seen.count(v) for v in VOIES}) == 1, "Ruines : une voie remarque plus de choses que les autres")
