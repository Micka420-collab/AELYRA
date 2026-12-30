"""Titans : qui marche, ce que l'on sait de chaque cité, et ce qui se dit quand deux d'entre elles se rencontrent.

Rien n'est tiré au hasard et rien n'est écrit : la scène qui se joue dépend du monde et de ce que les personnes
présentes ont déjà entendu. Quand il ne reste rien de neuf, on se tait : un silence vaut mieux qu'une redite.

Deux villes se rencontrent de trois façons : « mole », une ville s'arrête au bout de la jetée d'Oréa ; « hand », deux
villes s'arrêtent face à face ; « trace », deux villes suivent la même piste, ne se voient jamais, et se laissent des
choses à la halte. Une scène de trace appartient donc à une seule des deux villes, `at`.
"""
import re
from itertools import combinations

from . import texts
from .data import VOIES, WEEKS
from .engine import State, World, matches
from .explore import check, world_at

KINDS = {"ring": "Sur Le Sillon", "still": "Arrêtée", "lying": "Couchée", "sunken": "Sous la mer", "surface": "À fleur d’eau",
         "offshore": "Au large"}
MEET = {"mole", "hand", "trace"}
AFTER_VISIT = ("people", "custom", "market", "home", "ferry")
ANYONE = State(voie=VOIES[0])
LAST_CHAPTER = WEEKS - 9  # chaque paire doit encore avoir quelque chose à dire dans les dix dernières semaines


def card(titan, done, rules, world):
    """Fiche qui se remplit : de loin d'abord, la ville après une visite, le mot et le secret quand l'histoire les rend.

    None tant que personne n'en parle : une fiche vide révélerait déjà qu'il y a quelque chose à trouver.
    La marche du moment peut en réécrire une partie : une ville guérie ne tousse plus, une ville couchée n'a plus de file.
    """
    if titan["seen"] and titan["seen"] not in done:
        return None
    known = ["name", "far", "gait"]
    known += AFTER_VISIT if titan["visit"] in done else ()
    known += ["word"] if rules["word_quest"] in done else ()
    known += ["secret"] if titan["unveil"] in done else ()
    today = titan | {key: text for key, text in walk(titan, world).items() if key in titan and text}
    return {key: today[key] for key in known if today[key]}


def now(rows, world):
    """Ce qui vaut cette semaine, dans ce monde-là."""
    return [r for r in rows if r["weeks"][0] <= world.week <= r["weeks"][1] and matches(r["when"], ANYONE, world)]


def walk(titan, world):
    """Où elle est et comment elle va, selon la semaine et ce que le serveur a décidé."""
    return now(titan["walk"], world)[0]


def walkers(titans, world):
    return [i for i, titan in titans.items() if walk(titan, world)["kind"] == "ring"]


def key(crossing, scene):
    return f'{crossing["id"]}.{scene["id"]}'


def open_scenes(crossing, world, at=None):
    """Scènes que ce monde permet, dans l'ordre. `at` limite une trace à la ville qui se tient à la halte."""
    return [s for s in now(crossing["scenes"], world) if at is None or s["at"] in (None, at)]


def scene(crossing, world, heard, at=None):
    """Première scène qu'au moins une personne présente n'a pas entendue, ou None : alors on se tait.

    `heard` donne, pour chaque personne présente, les clés des scènes déjà entendues.
    """
    heard = [frozenset(h) for h in heard]
    return next((s for s in open_scenes(crossing, world, at) if any(key(crossing, s) not in h for h in heard)), None)


def honor(crossing, world, heard):
    """Titre de qui a suivi deux villes jusqu'à leur dernière scène. Ce qui s'est joué avant son arrivée ne compte pas."""
    done = world.week >= max(s["weeks"][0] for s in crossing["scenes"])
    return crossing["honor"] if done and scene(crossing, world, [heard]) is None else None


def words(rows):
    return " ".join(re.findall(r"\w+", " ".join(rows).lower()))


def check_cards(data, graph):
    titans, rules, scripts = data["titans"], data["titan_rules"], data["scripts"]
    lost, hidden = {n["npc_id"] for n in data["names"].values()}, rules["hidden_name"]
    check(sorted(t["order"] for t in titans.values()) == list(range(1, len(titans) + 1)), "Titans : ordre du serment")
    check(rules["still"] in titans and rules["word_quest"] in scripts and hidden["quest"] in scripts, "Titans : règles inconnues")
    oath = words(t["word"] for t in sorted(titans.values(), key=lambda t: t["order"]))
    check(oath in words(line["text"] for _, line in texts.lines(scripts[rules["word_quest"]])), f"Titans : les huit noms ne forment pas le serment, {oath}")
    for name, t in titans.items():
        check(t["zone_id"] is None or t["zone_id"] in data["zones"], f"{name} : zone inconnue")
        crew = {t["npc_id"], *t["crew"]}
        check(crew <= set(data["npcs"]) and not crew & lost, f"{name} : équipage inconnu, ou que tout le monde a oublié")
        path = [q for q in (t["seen"], t["visit"], t["unveil"]) if q]
        check(all(q in scripts and not scripts[q]["when"] for q in path), f"{name} : fiche fermée à certains")
        check([graph.week(q) for q in path] == sorted(graph.week(q) for q in path), f"{name} : le secret passe avant la visite")
        check(t["walk"] and all(row["kind"] in KINDS and set(row["when"] or ()) <= {"outcome", "undecided"} for row in t["walk"]),
              f"{name} : marche inconnue, ou qui dépend d'une seule personne")
        check(all(t[k] for row in t["walk"] for k in row if k in t and row[k]), f"{name} : une marche réécrit ce que la fiche ne dit pas")
        early = ["text", "far", "gait"] if not t["seen"] else []
        early += AFTER_VISIT if graph.week(t["visit"]) <= graph.week(hidden["quest"]) else ()
        check(not any(hidden["word"] in (row.get(k) or "") for row in (t, *t["walk"]) for k in early), f'{name} : dit trop tôt « {hidden["word"]} »')
    for label, text in rules["terms"].items():
        texts.check_text(f"titans.terms.{label}", text, data["lexicon"]["tokens"], 48)


def check_walks(data, worlds):
    """Oréa reste arrêtée et quatre autres marchent. Un vote peut en coucher une, jamais deux."""
    titans, rules = data["titans"], data["titan_rules"]
    start = walkers(titans, World(week=1))
    check(len(start) == rules["walkers"] and rules["still"] not in start, f'Titans : il en faut {rules["walkers"]} qui marchent, sans compter Oréa')
    for name in start:
        zone = data["zones"][titans[name]["zone_id"]]
        check(zone["risk"] == "safe" and zone["min_level"] == 1 and titans[name]["ferry"], f"{name} : ville fermée à certains, ou sans barque")
    check(not any(t["ferry"] for i, t in titans.items() if i not in start), "Titans : une barque sans ville qui marche")
    for world in worlds:
        for name, t in titans.items():
            found = len(now(t["walk"], world))
            check(found == 1, f"{name} : {found} marches à la fois, semaine {world.week}, {world.outcomes}")
        left = walkers(titans, world)
        check(set(left) <= set(start) and len(left) >= rules["walkers"] - 1, f"Titans : {len(left)} marchent encore, {world.outcomes}")
        check(walk(titans[rules["still"]], world)["kind"] == "still", "Oréa s'est remise en marche")
    return start


def check_crossings(data, graph, closing, start):
    titans, rules, crossings = data["titans"], data["titan_rules"], data["crossings"]
    pairs = [frozenset(c["titans"]) for c in crossings.values()]
    check(sorted(map(sorted, pairs)) == sorted(map(sorted, combinations([rules["still"], *start], 2))), "Croisements : une paire manque ou revient")
    shared = [t for c in crossings.values() if c["meet"] == "trace" for t in c["titans"]]
    check(sorted(shared) == sorted(start), "Croisements : chaque ville qui marche suit exactement une autre ville")
    oath = {words([t["word"]]) for t in titans.values()}
    for name, c in crossings.items():
        a, b = c["titans"]
        check(c["meet"] in MEET and (c["meet"] == "mole") == (rules["still"] in c["titans"]), f"{name} : façon de se rencontrer")
        check((c["stop"] is None) == (c["meet"] == "hand") and c["stop"] in (None, *rules["terms"]), f"{name} : arrêt inconnu")
        ids, opens = [s["id"] for s in c["scenes"]], [s["weeks"][0] for s in c["scenes"]]
        check(len(set(ids)) == len(ids) and opens == sorted(opens), f"{name} : scènes en double ou dans le désordre")
        crew = {i: {titans[i]["npc_id"], *titans[i]["crew"]} for i in (a, b)}
        heard = set()
        for s in c["scenes"]:
            where, (first, last) = f'{name}.{s["id"]}', s["weeks"]
            check(rules["first_week"] <= first <= last <= WEEKS and s["dialogue"], f"{where} : semaines ou dialogue")
            check(set(s["when"] or ()) <= {"outcome"} and not any(x["when"] for x in s["dialogue"]), f"{where} : la même scène pour toute la passerelle")
            for outcome in (s["when"] or {}).get("outcome", ()):
                check(outcome in graph.choice_of and closing[graph.choice_of[outcome]] < first, f"{where} : issue inconnue à cette date")
            check((s["at"] in c["titans"]) if c["meet"] == "trace" else s["at"] is None, f"{where} : à qui est la halte ?")
            said = {x["speaker"] for x in s["dialogue"]} - {"narrator"}
            check(said <= (crew[s["at"]] if s["at"] else crew[a] | crew[b]), f"{where} : quelqu'un parle sans être là")
            heard |= said
            text = " ".join(x["text"] for x in s["dialogue"])
            check(first > graph.week(rules["hidden_name"]["quest"]) or rules["hidden_name"]["word"] not in text, f"{where} : nom dit trop tôt")
            quoted = {words([q]) for q in re.findall("«([^»]*)»", text)}
            check(first >= graph.week(rules["word_quest"]) or not quoted & oath, f"{where} : mot du serment dit trop tôt")
        check(heard & crew[a] and heard & crew[b], f"{name} : une des deux villes ne dit jamais rien")


def check_scenes(data, years):
    """Une année de croisements pour chaque histoire de serveur. Rend le nombre de scènes qu'on peut y entendre."""
    crossings, first = data["crossings"], data["titan_rules"]["first_week"]
    fresh = {w: [(name, key(c, s)) for name, c in crossings.items() for s in open_scenes(c, w) if s["weeks"][0] == w.week]
             for w in set().union(*years)}
    counts, told = set(), set()
    for year in years:
        where = sorted(o for _, o in year[-1].outcomes)
        empty = [w.week for w in year if w.week >= first and not fresh[w]]
        check(not empty, f"Croisements : semaines sans scène nouvelle {empty}, {where}")
        last = {name: w.week for w in year for name, _ in fresh[w]}
        short = [name for name in crossings if last.get(name, 0) < LAST_CHAPTER]
        check(not short, f"Croisements : histoires arrêtées trop tôt {short}, {where}")
        counts.add(sum(len(fresh[w]) for w in year))
        told.update(k for w in year for _, k in fresh[w])
    every = {key(c, s) for c in crossings.values() for s in c["scenes"]}
    check(told == every, f"Scènes que personne n'entendra : {sorted(every - told)}")
    check(len(counts) == 1, f"Croisements : plus de scènes sur un serveur que sur un autre, {sorted(counts)}")
    return counts.pop()


def check_round(data, table):
    """Accord avec la Ronde de la carte : mêmes marcheuses, mêmes arrêts, et les traces sur la même piste."""
    lane = {w["id"]: w["lane"] for w in table["walkers"]}
    start = walkers(data["titans"], World(week=1))
    check(sorted(lane) == sorted(start), f"Ronde : la carte fait marcher {sorted(lane)}")
    check(all(w["zone"] == data["titans"][w["id"]]["zone_id"] for w in table["walkers"]), "Ronde : zone différente")
    names = {s["id"]: s["name"] for rows in (table["stations"], *table["halts"].values()) for s in rows}
    terms = data["titan_rules"]["terms"]
    for name, c in data["crossings"].items():
        a, b = c["titans"]
        check(c["meet"] == "mole" or (c["meet"] == "trace") == (lane[a] == lane[b]), f"{name} : la carte les fait marcher autrement")
        check(c["stop"] is None or names.get(c["stop"]) == terms[c["stop"]], f"{name} : arrêt inconnu de la carte")
        check(c["meet"] != "trace" or c["stop"] in {s["id"] for s in table["halts"][lane[a]]}, f"{name} : arrêt sur l'autre piste")


def check_titans(data, graph, closing, histories):
    """`histories` donne toutes les années possibles d'un serveur."""
    check_cards(data, graph)
    years = [[world_at(results, closing, week) for week in range(1, WEEKS + 1)] for results in histories]
    start = check_walks(data, set().union(*years))
    check_crossings(data, graph, closing, start)
    return check_scenes(data, years)
