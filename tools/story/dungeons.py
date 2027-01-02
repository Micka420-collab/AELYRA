"""Histoire des donjons : qui attend au fond, et ce qu'une équipe entend en y retournant.

La difficulté, les combats et le butin vivent dans `dungeons.json`, sur les mêmes identifiants `dg_`.
Chaque rencontre de cette table porte un champ `room`, l'identifiant de la salle où elle se joue.
"""
import re

from .data import StoryError
from .engine import matches
from .explore import check, check_replayed, revisits

PHASES = ("enter", "half", "end")
ECHOES = 4
NUMBERS = {"une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5}
FALLS = re.compile(rf"\b({'|'.join(NUMBERS)}) (?:chutes?|défaites?|échecs?|fois)\b")
BESIDE = re.compile(r"avec toi|t’accompagne|avec l’aide de")


def here(rows, state, world):
    return [r for r in rows if matches(r["when"], state, world)]


def echo(dungeon, week):
    """Le détail qui change chaque semaine."""
    return dungeon["echoes"][(week - dungeon["opens_week"]) % len(dungeon["echoes"])]


def visit(dungeon, state, world, party=1):
    """Tout ce qu'une équipe traverse et entend. Fonction pure : même équipe, même semaine, même récit."""
    if type(party) is not int or party < 1:
        raise StoryError("Équipe invalide")
    if world.week < dungeon["opens_week"] or not state.done & set(dungeon["story_quests"]):
        raise StoryError("Donjon pas encore ouvert")
    (boss,), (secret,) = (here(dungeon[part], state, world) for part in ("bosses", "secrets"))
    return {"offer": dungeon["solo" if party == 1 else "group"], "echo": echo(dungeon, world.week),
            "rooms": {r["id"]: [x["text"] for x in here(r["dialogue"], state, world)] for r in here(dungeon["rooms"], state, world)},
            "boss": boss["id"], "secret": secret["word"],
            **{phase: [x["text"] for x in here(boss[phase], state, world)] for phase in PHASES}}


def check_rescue(data, quest_id, dungeon_id):
    """Ce que la ligne de secours promet, le mode récit de `dungeons.json` le fait : même compagnon, après autant de défaites."""
    text, rule = data["scripts"][quest_id]["fallback"], data["fights"][dungeon_id]["story_mode"]
    after, beside = {NUMBERS[n] for n in FALLS.findall(text)}, BESIDE.search(text)
    check(rule or not after and not beside, f"{quest_id} : promet un secours que {dungeon_id} n'a pas")
    check(not after or after == {rule["after_failures"]}, f'{quest_id} : secours promis après {sorted(after)} défaites, le mode récit s\'ouvre après {rule and rule["after_failures"]}')
    name = rule and data["npcs"][rule["companion_npc_id"]]["name"]
    check(not beside or name.split()[0] in text, f"{quest_id} : le mode récit vient avec {name}, pas avec quelqu'un d'autre")


def check_dungeons(data, graph, closing):
    scripts = data["scripts"]
    played = {s["dungeon_id"]: (q, s) for q, script in scripts.items() for s in script["steps"] if s["dungeon_id"]}
    check(set(played) == set(data["dungeons"]), f'Donjon sans quête ou sans histoire : {sorted(set(played) ^ set(data["dungeons"]))}')
    for name, dungeon in data["dungeons"].items():
        quests = dungeon["story_quests"]
        check(quests and set(quests) <= set(scripts), f"{name} : quête d'histoire inconnue")
        check(any(s["dungeon_id"] == name for q in quests for s in scripts[q]["steps"]), f"{name} : sa quête n'y mène pas")
        check({scripts[q]["opens_week"] for q in quests} == {dungeon["opens_week"]}, f"{name} : ne s'ouvre pas avec sa quête")
        for quest_id in quests:
            check_rescue(data, quest_id, name)
        check(name.startswith("dg_") and dungeon["zone_id"] in data["zones"], f"{name} : identifiant ou zone")
        check(dungeon["npc_id"] in data["npcs"], f"{name} : PNJ inconnu")
        check(name in data["fights"] and data["fights"][name]["name"] == dungeon["title"], f"{name} : absent de dungeons.json, ou sous un autre nom")
        for boss in dungeon["bosses"]:
            fight = data["creatures"].get(boss["id"])
            check(fight and fight["name"] == (boss["quest_name"] or boss["name"]), f'{name} : {boss["id"]} sans fiche, ou sous un autre nom')
            check(boss["quest_name"] != boss["name"], f'{name} : {boss["id"]}, deux fois le même nom')
        quest_id, step = played[name]
        check(step["kind"] != "dungeon" or step["foe_id"] in {b["id"] for b in dungeon["bosses"]}, f"{quest_id} : autre boss que {name}")
        check(len(set(dungeon["echoes"])) == len(dungeon["echoes"]) == ECHOES, f"{name} : il faut {ECHOES} échos différents")
        check(len({s["word"] for s in dungeon["secrets"]}) == 1, f"{name} : le mot caché dépend d'un choix")

        sure = set.intersection(*(graph.before[q] | {q} for q in quests))

        def places(whens, where=name):
            return revisits(graph, closing, where, dungeon["opens_week"], sure, whens)
        seen = set()
        for state, world in places([r["when"] for part in ("rooms", "bosses", "secrets") for r in dungeon[part]]):
            rooms, bosses, secrets = (here(dungeon[part], state, world) for part in ("rooms", "bosses", "secrets"))
            check(len(rooms) >= 3 and len(bosses) == 1, f"{name} : trois salles au moins et un seul boss, {world.outcomes}")
            check(len(secrets) == 1 and secrets[0]["room_id"] in {r["id"] for r in rooms}, f"{name} : mot caché introuvable, {world.outcomes}")
            seen |= {r["id"] for r in rooms + bosses}
        check(seen == {r["id"] for r in dungeon["rooms"] + dungeon["bosses"]}, f"{name} : salle ou boss que personne ne voit")
        for room in dungeon["rooms"]:
            check_replayed(places, f'{name}.{room["id"]}', room["when"], room["dialogue"])
        for boss in dungeon["bosses"]:
            for phase in PHASES:
                check_replayed(places, f'{name}.{boss["id"]}.{phase}', boss["when"], boss[phase])
        speakers = {x["speaker"] for r in dungeon["rooms"] for x in r["dialogue"]} | {
            x["speaker"] for b in dungeon["bosses"] for phase in PHASES for x in b[phase]}
        check(speakers <= {"narrator", *data["npcs"]}, f"{name} : locuteur inconnu")
