"""Validation du chapitre : références, textes, puis parcours exhaustif des choix.

Lancer depuis la racine : python -m tools.story.check
"""
import re

from . import engine
from .engine import Story, StoryError, matches, resolve_choice, table

MAX_LINE = 180
KINDS = {"talk", "listen", "observe", "search", "collect", "craft", "interact", "decipher",
         "travel", "escort", "fight", "choice", "return"}
JOURNAL = {"main", "side", "exploration"}
MOMENTS = {None, "Aube", "Jour", "Crépuscule", "Nuit", "Pluie", "Brume"}
TOKEN = re.compile(r"\{(\w*)\}")


def check(ok, message):
    if not ok:
        raise StoryError(message)


def conditions(script):
    for step in script["steps"]:
        yield step["when"]
        for line in step["dialogue"]:
            yield line["when"]
        for option in step["options"]:
            yield option["when"]
            for line in option["reply"]:
                yield line["when"]
    for variant in script["reward_variants"]:
        yield variant["when"]


def all_lines(script):
    for step in script["steps"]:
        for line in step["dialogue"]:
            yield f'{script["id"]}.{step["id"]}.{line["id"]}', line
        for option in step["options"]:
            for line in option["reply"]:
                yield f'{script["id"]}.{step["id"]}.{option["id"]}.{line["id"]}', line


def strings(scripts):
    """Clé stable vers texte, pour la localisation."""
    out = {}

    def put(key, text):
        check(key not in out, f"Clé de texte en double : {key}")
        out[key] = text
    for script in scripts.values():
        put(f'{script["id"]}.summary', script["summary"])
        for step in script["steps"]:
            put(f'{script["id"]}.{step["id"]}.objective', step["objective"])
            for option in step["options"]:
                put(f'{script["id"]}.{step["id"]}.{option["id"]}.label', option["label"])
        for key, line in all_lines(script):
            put(key, line["text"])
    return out


def check_texts(scripts, tokens):
    for key, text in strings(scripts).items():
        check(type(text) is str and text.strip() == text and text, f"{key} : texte vide ou mal bordé")
        check(set(TOKEN.findall(text)) <= set(tokens), f"{key} : jeton inconnu")
        bare = TOKEN.sub("", text)
        check(not set("{}<>\n\t'") & set(bare), f"{key} : caractère interdit")
        if not key.endswith(".summary"):
            shown = TOKEN.sub(lambda m: tokens[m.group(1)], text)
            check(len(shown) <= MAX_LINE, f"{key} : {len(shown)} caractères, maximum {MAX_LINE}")


def check_structure(data):
    quests, scripts, npcs, zones, items = (data[k] for k in ("quests", "scripts", "npcs", "zones", "items"))
    risk = data["risk"]
    flags_set = {f for s in scripts.values() for st in s["steps"] for o in st["options"] for f in o["sets"]}
    for qid, script in scripts.items():
        check(qid in quests, f"{qid} : script sans quête")
        row = quests[qid]
        check(script["journal"] in JOURNAL, f"{qid} : rubrique du journal inconnue")
        check(script["group_target"] >= row["group_min"] and script["spawn_budget"] >= 0, f"{qid} : groupe ou apparitions")
        check(script["fallback"] and script["failure"], f"{qid} : sortie de secours absente")
        check(set(script["world"]) <= set(data["world"]), f"{qid} : variable de monde inconnue")
        ids = [s["id"] for s in script["steps"]]
        check(ids and len(set(ids)) == len(ids), f"{qid} : étapes absentes ou en double")
        check(script["steps"][0]["when"] is None and script["steps"][-1]["when"] is None,
              f"{qid} : la première et la dernière étape concernent tout le monde")
        declared, warned = [], False
        for step in script["steps"]:
            where = f'{qid}.{step["id"]}'
            check(step["kind"] in KINDS and step["scene_moment"] in MOMENTS, f"{where} : type ou moment inconnu")
            check(step["zone_id"] in zones, f"{where} : zone inconnue")
            check(step["npc_id"] is None or step["npc_id"] in npcs, f"{where} : PNJ inconnu")
            check(type(step["count"]) is int and step["count"] >= 1, f"{where} : quantité")
            warned |= step["risk_notice"]
            check(warned or not risk[zones[step["zone_id"]]["risk"]]["full_loot"], f"{where} : risque non annoncé")
            check((step["kind"] == "choice") == bool(step["options"]), f"{where} : choix sans option, ou l'inverse")
            if step["options"]:
                check(step["count"] == 1, f"{where} : un choix ne se répète pas")
                check(sum(o["when"] is None for o in step["options"]) >= 2, f"{where} : il faut deux options toujours ouvertes")
            for option in step["options"]:
                declared.append(option["id"])
                check(option["lean"] in (None, *engine.LEANS), f"{where} : conviction inconnue")
                check(set(option["world"]) <= set(data["world"]), f"{where} : variable de monde inconnue")
                check(option["reply"], f"{where} : option sans réponse")
        check(declared == row["choices"], f"{qid} : choix différents entre quests.json et le script")
        for key, line in all_lines(script):
            check(line["speaker"] == "narrator" or line["speaker"] in npcs, f"{key} : locuteur inconnu")
        for when in conditions(script):
            if when is None:
                continue
            check(when and set(when) <= set(engine.CONDITIONS) and all(when.values()), f"{qid} : condition mal formée")
            check(set(when.get("voie", ())) <= set(engine.VOIES), f"{qid} : voie inconnue")
            check(set(when.get("lean", ())) <= set(engine.LEANS), f"{qid} : conviction inconnue")
            check(set(when.get("flag", ())) | set(when.get("not_flag", ())) <= flags_set, f"{qid} : marqueur jamais posé")
        kinds = set()
        for variant in script["reward_variants"]:
            check(set(variant["items"]) <= set(items), f"{qid} : récompense inconnue")
            kinds.add(tuple((items[i]["category"], items[i]["rarity"], items[i]["tradable"]) for i in variant["items"]))
            check(all(items[i]["category"] not in ("weapon", "armor") for i in variant["items"]), f"{qid} : une variante donne de la puissance")
        check(len(kinds) <= 1, f"{qid} : variantes de valeur différente")
        given = list(row["reward_items"]) + [i for v in script["reward_variants"] for i in v["items"]]
        if any(items[i]["risk_policy"] == "reissuable_quest_token" for i in given):
            check(row["quest_item_reissue"], f"{qid} : objet de quête non réémissible")


def finish(story, state, quest_id, seen):
    """Joue une quête selon toutes les options et rend les états finaux."""
    finals, stack = [], [story.start(state, quest_id)]
    while stack:
        current = stack.pop()
        if quest_id in current.done:
            finals.append(current)
            continue
        step = story.step(current, quest_id)
        seen.add((quest_id, step["id"]))
        for line in story.lines(current, quest_id):
            seen.add((quest_id, step["id"], line["id"]))
        if step["options"]:
            for option in story.options(current, quest_id):
                seen.add((quest_id, step["id"], option["id"], "option"))
                stack.append(story.report(current, quest_id, step["id"], option["id"]))
        else:
            stack.append(story.report(current, quest_id, step["id"]))
    return finals


def explore(story):
    """Parcourt le chapitre avec chaque voie, chaque choix, et chaque quête annexe faite ou non.

    Les états sont regroupés selon ce que les textes lisent vraiment, ce qui garde
    le parcours complet sans explosion combinatoire.
    """
    read = {f for s in story.scripts.values() for w in conditions(s) if w
            for f in (*w.get("flag", ()), *w.get("not_flag", ()))}
    main = {q for q in story.scripts if story.quests[q]["mandatory"]}
    order, pending = [], list(story.scripts)
    while pending:
        ready = [q for q in pending if set(story.quests[q]["requires"]) <= set(order)]
        check(ready, "Quête impossible à atteindre")
        ready.sort(key=lambda q: story.quests[q]["mandatory"])
        order.append(ready[0])
        pending.remove(ready[0])
    seen, played, states = set(), 0, {engine.State(voie=v, level=60) for v in engine.VOIES}
    for position, quest_id in enumerate(order):
        following = set()
        # On ne retient des quêtes finies que celles dont la suite dépend encore.
        needed = {r for q in order[position:] for r in story.quests[q]["requires"]} | main
        for state in states:
            if not story.quests[quest_id]["mandatory"]:
                following.add(state)
                if story.refusal(state, quest_id):
                    continue
            finals = finish(story, state, quest_id, seen)
            check(finals, f"{quest_id} : aucune fin")
            played += len(finals)
            check(len({s.gold for s in finals}) == 1, f"{quest_id} : l'or dépend du choix")
            if story.scripts[quest_id]["reward_variants"]:
                for final in finals:
                    n = sum(matches(v["when"], final) for v in story.scripts[quest_id]["reward_variants"])
                    check(n == 1, f"{quest_id} : {n} variantes de récompense au lieu d'une")
            check(len({len(s.items) for s in finals}) == 1, f"{quest_id} : le nombre d'objets dépend du choix")
            following |= {engine.State(voie=s.voie, level=s.level, lean=s.lean,
                                       flags=s.flags & read, done=s.done & needed) for s in finals}
        states = following
    check(all(main <= s.done for s in states), "Un parcours ne termine pas l'histoire principale")
    for qid, script in story.scripts.items():
        for step in script["steps"]:
            check((qid, step["id"]) in seen, f'{qid}.{step["id"]} : étape inatteignable')
            for line in step["dialogue"]:
                check((qid, step["id"], line["id"]) in seen, f'{qid}.{step["id"]}.{line["id"]} : réplique inatteignable')
            for option in step["options"]:
                check((qid, step["id"], option["id"], "option") in seen, f'{qid}.{step["id"]}.{option["id"]} : option inatteignable')
    return {"fins de quête": played, "situations finales": len(states)}


def check_world(data):
    factions, choices = data["factions"], data["choices"]
    check(set(factions) == set(engine.LEANS) - {"none"}, "Factions différentes des convictions du moteur")
    for f in factions.values():
        check(f["voice_npc_id"] in data["npcs"] and f["banner_item"] in data["items"], f'{f["id"]} : référence inconnue')
        for field in ("belief", "right_about", "wrong_about", "cost", "internal_split"):
            check(f[field], f'{f["id"]} : {field} manquant')
        check(f["storm_option"] in {o["id"] for o in choices["storm_of_oaths"]["options"]}, f'{f["id"]} : option de tempête')
    for c in choices.values():
        check(c["event_id"] in data["events"], f'{c["id"]} : événement inconnu')
        outcomes = {o["id"]: o for o in c["outcomes"]}
        options = [o["id"] for o in c["options"]]
        check(len(outcomes) == len(c["outcomes"]) and len(set(options)) == len(options), f'{c["id"]} : doublon')
        check({o["lean"] for o in c["options"]} == set(factions), f'{c["id"]} : une faction sans option')
        check(all(o["gain"] and o["loss"] and o["repair"] for o in outcomes.values()), f'{c["id"]} : issue sans gain, perte ou réparation')
        used = {o["outcome"] for o in c["options"]} | {c["empty_outcome"], c["unready_outcome"], c["tie_outcome"]}
        check(used == set(outcomes), f'{c["id"]} : issue inconnue ou inatteignable')
        check(1 <= c["target_per_participant"] <= c["contribution_cap"] and 0 < c["readiness_percent"] <= 100, f'{c["id"]} : seuils')
        check(not c["vote_bound_to_faction"], f'{c["id"]} : le vote doit rester libre')
        for n in (0, 1, 20, 100):
            for option in options:
                result = resolve_choice(c, [(i, option, c["contribution_cap"]) for i in range(n)])
                check(result["outcome"] in outcomes, f'{c["id"]} : issue invalide à {n} joueurs')
    for v in data["world"].values():
        check(v["min"] <= v["default"] <= v["max"] and v["once_per_character"], f'{v["id"]} : bornes')
        check(v["persistence"] == "described_not_implemented", f'{v["id"]} : la sauvegarde n\'est pas à faire maintenant')


def load():
    import json
    raw = {name: table(name) for name in ("quests", "npcs", "zones", "items", "events", "factions")}
    raw.update(scripts=table("quest_scripts"), world=table("world_state"), choices=table("server_choices"))
    rules = json.loads((engine.ROOT / "design" / "world_rules.json").read_text(encoding="utf-8"))
    raw["risk"] = {z["id"]: z for z in rules["zones"]}
    raw["lexicon"] = json.loads((engine.DATA / "lexicon.json").read_text(encoding="utf-8"))
    return raw


def run(data):
    lexicon = data["lexicon"]
    check(set(lexicon["tokens"]) == set(lexicon["alternatives"]), "Lexique incomplet")
    for tokens in (lexicon["tokens"], lexicon["alternatives"]):
        check_texts(data["scripts"], tokens)
    check_structure(data)
    check_world(data)
    return explore(Story(data["quests"], data["scripts"]))


if __name__ == "__main__":
    loaded = load()
    stats = run(loaded)
    print(f'OK : {len(loaded["scripts"])} quêtes scénarisées, {len(strings(loaded["scripts"]))} textes, '
          + ", ".join(f"{v} {k}" for k, v in stats.items()) + ".")
