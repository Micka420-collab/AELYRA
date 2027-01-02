"""Validation de l'histoire : références, textes, calendrier, puis parcours des choix.

Lancer depuis la racine : python -m tools.story.check
"""
import sys
from itertools import permutations

from . import texts
from .data import CROSSING, DATA, DUNGEON, LEANS, MEETING, MISSION, ROOT, RUIN, TITAN, VOIES, WEEKS, load_rows, load_scripts, read, table
from .dungeons import check_dungeons
from .engine import CONDITIONS, Story, World, exclusive, matches, resolve_choice
from .explore import Graph, check, closing_weeks, explore_quest, play_year, revisits, structural, week_of
from .guides import check_guides
from .missions import ANYONE, check_missions
from .names import check_origins, everything
from .ruins import check_ruins
from .titans import check_round, check_titans

KINDS = {"talk", "listen", "observe", "search", "collect", "craft", "interact", "decipher", "travel",
         "ride", "escort", "defend", "fight", "dungeon", "choice", "return"}
JOURNAL = {"main", "side", "exploration"}
MOMENTS = {None, "Aube", "Jour", "Crépuscule", "Nuit", "Pluie", "Brume", "Tempête"}
TABLES = ("quests", "npcs", "zones", "items", "creatures", "events", "factions", "chapters", "names", "story_requests")
WRITTEN = ("dungeons", "missions", "meetings", "ruins", "titans", "crossings")
ROUND = DATA / "world" / "ronde.json"  # la Ronde de la carte, écrite ailleurs
# Quand un événement s'ouvre, et ce qui arrive si le serveur ne peut pas l'ouvrir à l'heure.
ACTIVATIONS = {"calendar_always": "close_with_ballots_received", "calendar_or_skip_if_arc_not_ready": "archive_after_arc_activation"}
# Bornes d'une quête ordinaire. Ce ne sont pas des réglages : seul un accident les franchit.
MOST_ITEMS, MOST_ALIKE, MOST_ACTIONS = 3, 2, 13
ORDINARY = {"common", "uncommon", "rare"}
# Semaines où une personne simulée découvre le jeu : après chacun des quatre votes, et pour la toute dernière.
LATE = (13, 24, 35, 50, 52)


def conditions(script):
    yield from structural(script)
    for _, line in texts.lines(script):
        yield line["when"]


def load():
    data, classes = {name: table(name) for name in TABLES}, read(DATA / "classes.json")
    data.update(scripts=load_scripts(), world=table("world_state"), choices=table("server_choices"),
                dungeons=load_rows("dungeon_stories", DUNGEON), fights=table("dungeons"), mounts=read(DATA / "rarities.json")["story_mounts"], missions=load_rows("missions", MISSION),
                meetings=load_rows("meetings", MEETING), mission_rules=read(DATA / "missions.json")["rules"],
                ruins=load_rows("ruins", RUIN), ruin_rules=read(DATA / "ruins.json")["rules"],
                titans=load_rows("titans", TITAN), titan_rules=read(DATA / "titans.json")["rules"],
                crossings=load_rows("crossings", CROSSING), round=read(ROUND),
                risk={z["id"]: z for z in read(ROOT / "design" / "world_rules.json")["zones"]},
                lexicon=read(DATA / "lexicon.json"), origins=read(DATA / "name_origins.json"), shown=everything(),
                voies={v["quai_key"]: {k: v[k] for k in ("id", "npc_id", "hero_name", "name")} for v in classes["voies"]},
                classes={c["id"]: c["name"] for c in classes["records"]}, founders=read(DATA / "founders.json"))
    return data


def check_structure(data):
    quests, npcs, zones, items = (data[k] for k in ("quests", "npcs", "zones", "items"))
    written = {q for q, row in quests.items() if row["status"] == "written_not_implemented"}
    check(set(data["scripts"]) == written, f'Statut et script en désaccord : {sorted(set(data["scripts"]) ^ written)}')
    for qid, script in data["scripts"].items():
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
            check(warned or not data["risk"][zones[step["zone_id"]]["risk"]]["full_loot"], f"{where} : risque non annoncé")
            check((step["kind"] == "choice") == bool(step["options"]), f"{where} : choix sans option, ou l'inverse")
            # Changer de voie ou de camp ramène en arrière : un choix placé là se referait, et ses effets avec. Un vote, lui, ne se rouvre pas.
            check(not step["options"] or set(step["when"] or ()) <= {"undecided"}, f"{where} : un choix réservé pourrait se refaire")
            if step["options"]:
                check(step["count"] == 1, f"{where} : un choix ne se répète pas")
                check(sum(o["when"] is None for o in step["options"]) >= 2, f"{where} : il faut deux options toujours ouvertes")
            for option in step["options"]:
                declared.append(option["id"])
                check(option["lean"] in (None, *LEANS), f"{where} : conviction inconnue")
                check(set(option["world"]) <= set(data["world"]), f"{where} : variable de monde inconnue")
                check(option["reply"], f"{where} : option sans réponse")
        check(declared == row["choices"], f"{qid} : choix différents entre quests.json et le script")
        for key, line in texts.lines(script):
            check(line["speaker"] == "narrator" or line["speaker"] in npcs, f"{key} : locuteur inconnu")
        for when in [*conditions(script), *(n["when"] for n in script["summary_after"])]:
            check(when is None or (when and set(when) <= set(CONDITIONS) and all(when.values())), f"{qid} : condition mal formée")
            check(set((when or {}).get("voie", ())) <= set(VOIES), f"{qid} : voie inconnue")
            check(set((when or {}).get("lean", ())) <= set(LEANS), f"{qid} : conviction inconnue")
        kinds = {tuple(value(items, i) for i in v["items"]) for v in script["reward_variants"]}
        given = list(row["reward_items"]) + [i for v in script["reward_variants"] for i in v["items"]]
        check(set(given) <= set(items), f"{qid} : récompense inconnue")
        check(len(kinds) <= 1, f"{qid} : variantes de valeur différente")
        if any(items[i]["risk_policy"] == "reissuable_quest_token" for i in given):
            check(row["quest_item_reissue"], f"{qid} : objet de quête non réémissible")


def check_rewards(data):
    """Niveaux, or, objets et répétitions : ce qu'une faute de frappe rendrait injuste sans que rien ne casse."""
    quests, items = data["quests"], data["items"]
    for chapter in data["chapters"].values():
        where, (low, high), apart = chapter["id"], chapter["levels"], chapter.get("level_exceptions", {})
        mine = {q: quests[q]["min_level"] for q, s in data["scripts"].items() if s["chapter"] == where}
        check(set(apart) <= set(mine) and all(apart.values()), f"{where} : exception de niveau sans quête ou sans raison")
        for qid, level in mine.items():
            check((low <= level <= high) != (qid in apart), f"{qid} : niveau {level} hors de la fourchette {low} à {high}, ou exception inutile")
        usual = [level for q, level in mine.items() if q not in apart]
        check(not usual or [min(usual), max(usual)] == [low, high], f"{where} : aucune quête n'atteint une borne de la fourchette {low} à {high}")
        for qid in mine:
            row, script = quests[qid], data["scripts"][qid]
            check(0 <= row["reward_gold"] <= chapter["gold_max"], f'{qid} : {row["reward_gold"]} or, le chapitre en donne {chapter["gold_max"]} au plus')
            for extra in script["reward_variants"] or [{"items": []}]:
                given = [*row["reward_items"], *extra["items"]]
                check(len(given) <= MOST_ITEMS and all(given.count(i) <= MOST_ALIKE for i in given), f"{qid} : trop d'objets, ou trop de fois le même")
                for item in (items[i] for i in given):
                    check(item["rarity"] in ORDINARY or row["group_min"] > 1, f'{qid} : {item["id"]} est trop rare pour une quête que l\'on finit sans équipe')
                    check(item["category"] not in ("weapon", "armor") or item["rarity"] == "common", f'{qid} : {item["id"]}, l\'équipement d\'une quête reste ordinaire')
            check(all(s["count"] <= MOST_ACTIONS for s in script["steps"]), f"{qid} : plus de {MOST_ACTIONS} fois la même action")


def value(items, item_id):
    """Ce qui fait la valeur d'un objet. Une variante liée à un choix ne donne jamais de puissance."""
    row = items.get(item_id)
    check(row, f"{item_id} : récompense inconnue")
    check(row["category"] not in ("weapon", "armor"), f"{item_id} : une variante donne de la puissance")
    return row["category"], row["rarity"], row["tradable"]


def branches(scripts):
    """Quêtes dont une seule s'ouvre et paie par joueur, regroupées par semaine et par type de choix."""
    for qid, script in scripts.items():
        check(len(script["when"] or {}) <= 1 and set(script["when"] or ()) <= {"voie", "lean", "outcome"},
              f"{qid} : une quête entière dépend d'une voie, d'une conviction ou d'une issue, rien d'autre")
    return exclusive(scripts)


def caught_up(scripts):
    """Quêtes de plus pour qui change de camp à la dernière occasion : l'accueil du nouveau, et ce qu'il y a déjà fait."""
    last = max(s["opens_week"] for s in scripts.values() if any(o["lean"] for step in s["steps"] for o in step["options"]))
    return sum(key == "lean" and week < last for week, key in branches(scripts))


def check_calendar(data, graph):
    scripts, quests, chapters = data["scripts"], data["quests"], list(data["chapters"].values())
    closing = closing_weeks(data["choices"], data["events"])
    check([c["number"] for c in chapters] == list(range(1, len(chapters) + 1)), "Chapitres dans le désordre")
    last = 0
    for chapter in chapters:
        first, end = chapter["weeks"]
        check(first == last + 1 and first <= end <= WEEKS, f'{chapter["id"]} : semaines non contiguës')
        last = end
    for qid, script in scripts.items():
        check(script["chapter"] in data["chapters"], f"{qid} : chapitre inconnu")
        first, end = data["chapters"][script["chapter"]]["weeks"]
        check(first <= script["opens_week"] <= end, f"{qid} : semaine hors du chapitre")
        for need in quests[qid]["requires"]:
            check(scripts[need]["opens_week"] <= script["opens_week"], f"{qid} : s'ouvre avant son prérequis {need}")
            check(not scripts[need]["when"], f"{qid} : dépend de {need}, que tout le monde ne peut pas faire")
        for choice in script["requires_choice"]:
            check(choice in closing, f"{qid} : choix du serveur inconnu")
            check(closing[choice] < script["opens_week"], f"{qid} : s'ouvre avant la fin de {choice}")
    for (week, key), ids in branches(scripts).items():
        where = f'Semaine {week}, {", ".join(ids)}'
        values = [v for q in ids for v in scripts[q]["when"][key]]
        if key == "outcome":
            check(set(values) <= set(graph.choice_of), f"{where} : issue inconnue")
            decided = {graph.choice_of[v] for v in values}
            check(len(decided) == 1, f"{where} : issues de plusieurs choix")
            domain = [o["id"] for o in data["choices"][decided.pop()]["outcomes"]]
        else:
            domain = VOIES if key == "voie" else LEANS
        check(sorted(values) == sorted(domain), f"{where} : chaque situation doit ouvrir exactement une quête")
        worth = {(quests[q]["reward_gold"], quests[q]["min_level"],
                  tuple(sorted(value(data["items"], i) for i in quests[q]["reward_items"]))) for q in ids}
        check(len(worth) == 1, f"{where} : récompenses inégales")
    opened = {s["opens_week"] for s in scripts.values()}
    check(set(range(1, last + 1)) <= opened, f"Semaines sans nouvelle quête : {sorted(set(range(1, last + 1)) - opened)}")
    return last


def check_journal(graph, closing):
    """Le journal peut se réécrire bien plus tard. Il ne lit que ce qui existe, et chaque réécriture doit pouvoir s'afficher.

    Seule la première qui convient se montre : une réécriture sans condition cache toutes celles qui la suivent.
    """
    for qid, script in graph.story.scripts.items():
        whens = [note["when"] for note in script["summary_after"]]
        check(all(whens[:-1]), f"{qid} : journal, une réécriture sans condition doit rester la dernière")
        shown = {next((n for n, when in enumerate(whens) if matches(when, state, world)), None)
                 for state, world in revisits(graph, closing, f"{qid} : journal", graph.week(qid), graph.before[qid] | {qid}, whens)}
        check(set(range(len(whens))) <= shown, f"{qid} : journal, réécriture que personne ne lira")


def unread(graph):
    """Marqueurs que rien ne relit : des choix sans conséquence."""
    read_back = set()
    for script in graph.story.scripts.values():
        for when in [*conditions(script), *(n["when"] for n in script["summary_after"])]:
            read_back |= set((when or {}).get("flag", ())) | set((when or {}).get("not_flag", ()))
    return sorted(set(graph.axis_of) - read_back)


def check_names(data):
    names = data["names"]
    check([n["number"] for n in names.values()] == list(range(1, len(names) + 1)), "Noms dans le désordre")
    for name in names.values():
        script = data["scripts"].get(name["quest_id"])
        check(script and name["flag"] in script["sets"], f'{name["id"]} : aucune quête ne rend ce nom')
        check(not script["when"], f'{name["id"]} : ce nom dépend d\'un choix, il doit rester accessible à tous')
        check("name_lantern" in data["quests"][name["quest_id"]]["reward_items"], f'{name["id"]} : lanterne absente')
        check(name["npc_id"] in data["npcs"], f'{name["id"]} : PNJ inconnu')
    given = {q for q, row in data["quests"].items() if "name_lantern" in row["reward_items"]}
    check(given == {n["quest_id"] for n in names.values()}, "Une lanterne nommée sans nom, ou l'inverse")


def check_ballot(choice, script):
    """Un bulletin se ferme avec le vote. Qui arrive après entend à sa place ce que la ville a décidé, et son journal le retient."""
    where, steps, ballot = f'{choice["id"]}, {script["id"]}', script["steps"], choice["ballot"]
    outcomes = [o["id"] for o in choice["outcomes"]]
    each = [{"outcome": [o]} for o in outcomes]
    at = next((n for n, s in enumerate(steps) if s["id"] == ballot["step_id"]), None)
    check(at is not None and [o["id"] for o in steps[at]["options"]] == list(ballot["options"]), f"{where} : bulletin différent des options de la quête")
    check(steps[at]["when"] == {"undecided": [choice["id"]]}, f"{where} : le bulletin ne se ferme pas avec le vote")
    check([n for n, s in enumerate(steps) if "outcome" in (s["when"] or {})] == [at + 1] and steps[at + 1]["when"] == {"outcome": outcomes},
          f"{where} : juste après le bulletin, une seule étape raconte la décision à qui arrive trop tard")
    check(all(when in [x["when"] for x in steps[at + 1]["dialogue"]] for when in each), f"{where} : une issue n'est racontée à personne")
    check([n["when"] for n in script["summary_after"]] == [{"undecided": [choice["id"]]}, *each], f"{where} : le journal ne dit pas ce que la ville a décidé")


def check_world(data):
    factions, choices = data["factions"], data["choices"]
    check(set(factions) == set(LEANS) - {"none"}, "Factions différentes des convictions du moteur")
    for f in factions.values():
        check(f["voice_npc_id"] in data["npcs"] and f["banner_item"] in data["items"], f'{f["id"]} : référence inconnue')
        for field in ("belief", "right_about", "wrong_about", "cost", "internal_split"):
            check(f[field], f'{f["id"]} : {field} manquant')
        check(f["storm_option"] in {o["id"] for o in choices["storm_of_oaths"]["options"]}, f'{f["id"]} : option de tempête')
    for e in data["events"].values():
        check(ACTIVATIONS.get(e["activation"]) == e["fallback"], f'{e["id"]} : activation inconnue, ou sans son recours')
        late = [q for q in e["quest_ids"] if q not in data["scripts"] or data["scripts"][q]["opens_week"] > week_of(e["end_day"])]
        check(not late, f'{e["id"]} : cite des quêtes que personne ne peut encore jouer, {late}')
    for c in choices.values():
        check(c["event_id"] in data["events"], f'{c["id"]} : événement inconnu')
        event = data["events"][c["event_id"]]
        check(event["activation"] == "calendar_always", f'{c["id"]} : un vote ne se saute jamais, la fin de l\'année en dépend')
        check(c["ballot"]["quest_id"] in event["quest_ids"], f'{c["id"]} : son événement ne cite pas la quête du vote')
        outcomes = {o["id"]: o for o in c["outcomes"]}
        options = [o["id"] for o in c["options"]]
        check(len(outcomes) == len(c["outcomes"]) and len(set(options)) == len(options), f'{c["id"]} : doublon')
        check({o["lean"] for o in c["options"]} == set(factions), f'{c["id"]} : une faction sans option')
        check(all(o["gain"] and o["loss"] and o["repair"] for o in outcomes.values()), f'{c["id"]} : issue sans gain, perte ou réparation')
        used = {o["outcome"] for o in c["options"]} | {c["empty_outcome"], c["unready_outcome"], c["tie_outcome"]}
        check(used == set(outcomes), f'{c["id"]} : issue inconnue ou inatteignable')
        check(1 <= c["target_per_participant"] <= c["contribution_cap"] and 0 < c["readiness_percent"] <= 100 and 0 < c["turnout_percent"] <= 100,
              f'{c["id"]} : seuils')
        check(not c["vote_bound_to_faction"], f'{c["id"]} : le vote doit rester libre')
        for n in (0, 1, 20, 100):
            for option in options:
                result = resolve_choice(c, [(f"compte_{i}", option, c["contribution_cap"]) for i in range(n)], n)
                check(result["outcome"] in outcomes, f'{c["id"]} : issue invalide à {n} joueurs')
        ballot = c["ballot"]
        script = data["scripts"].get(ballot["quest_id"])
        if script:
            check_ballot(c, script)
            check(week_of(event["start_day"]) <= script["opens_week"] <= week_of(event["end_day"]), f'{c["id"]} : vote hors de l\'événement')
        cast = [o for o in ballot["options"].values() if o is not None]
        check(sorted(cast) == sorted(options), f'{c["id"]} : chaque option du serveur a un seul bulletin')
    for v in data["world"].values():
        check(v["min"] <= v["default"] <= v["max"] and v["once_per_character"], f'{v["id"]} : bornes')
        check(v["persistence"] == "described_not_implemented", f'{v["id"]} : la sauvegarde n\'est pas à faire maintenant')


def check_emptied(data):
    """Un vote peut vider une ville. Ce que l'on y joue ensuite est fermé à cette issue, ou écrit pour elle seule."""
    closing = closing_weeks(data["choices"], data["events"])
    for c in data["choices"].values():
        end, ids = closing[c["id"]], [o["id"] for o in c["outcomes"]]
        for o in c["outcomes"]:
            empty = set(o.get("empties", ()))
            check(empty <= set(data["zones"]), f'{o["id"]} : vide une zone inconnue')

            def blind(*whens):
                open_to = [i for i in ids if all(matches(w, ANYONE, World(outcomes=((c["id"], i),))) for w in whens)]
                return o["id"] in open_to and len(open_to) > 1
            lost = [m["id"] for m in data["missions"].values() if m["zone_id"] in empty and m["weeks"][1] > end and blind(m["when"])]
            lost += [f'{q}.{s["id"]}' for q, script in data["scripts"].items() if script["opens_week"] > end
                     for s in script["steps"] if s["zone_id"] in empty and blind(script["when"], s["when"])]
            lost += [e["id"] for e in data["events"].values() if e["zone_id"] in empty and week_of(e["end_day"]) > end]
            lost += [d["id"] for d in data["dungeons"].values() if d["zone_id"] in empty
                     and not any((x["when"] or {}).get("outcome") == [o["id"]] for r in d["rooms"] for x in r["dialogue"])]
            check(not lost, f'{o["id"]} : se jouent dans une ville vide sans le savoir, {lost}')


def check_requests(data):
    """Créatures, montures et apparences que l'histoire met en scène et que d'autres tables fournissent."""
    asked = data["story_requests"]
    foes = {s["foe_id"] for script in data["scripts"].values() for s in script["steps"] if s["foe_id"]}
    foes |= {b["id"] for d in data["dungeons"].values() for b in d["bosses"]}
    foes |= {r["foe_id"] for d in data["dungeons"].values() for r in d["rooms"] if r["foe_id"]}
    foes |= {m["foe_id"] for m in data["missions"].values() if m["foe_id"]}
    given = {row["special_reward"]: row["id"] for row in data["quests"].values() if row["special_reward"]}
    gifts = set(given)
    check(foes <= {i for i, r in asked.items() if r["kind"] == "creature"} | set(data["creatures"]),
          f'Adversaire sans fiche ni demande : {sorted(foes - set(asked) - set(data["creatures"]))}')
    check(gifts <= {i for i, r in asked.items() if r["kind"] != "creature"}, f"Récompense spéciale sans demande : {sorted(gifts - set(asked))}")
    herd, owed = {m["id"]: m["quest_id"] for m in data["mounts"]}, {i: q for i, q in given.items() if asked[i]["kind"] == "mount"}
    check(herd == owed, f"Monture promise que personne ne remet, ou remise sans quête : {sorted(set(herd.items()) ^ set(owed.items()))}")
    known = {row["id"]: row["name"] for row in (*data["creatures"].values(), *data["mounts"])}
    renamed = [i for i, r in asked.items() if known.get(i, r["name"]) != r["name"]]
    check(not renamed, f"Demande sous un autre nom : {sorted(renamed)}")
    check(set(asked) <= foes | gifts, f"Demande dont l'histoire n'a pas besoin : {sorted(set(asked) - foes - gifts)}")


def picker(lean, shift, change=None):
    """Joueur simulé : suit une conviction quand on la lui propose, varie ses autres choix. `change` : (quête, nouveau camp)."""
    def pick(quest_id, step, options):
        camp = change[1] if change and quest_id == change[0] else lean
        loyal = [o for o in options if o["lean"] == camp]
        return (loyal or options)[(shift + len(quest_id)) % len(loyal or options)]["id"]
    return pick


def histories(choices):
    """Toutes les années possibles d'un serveur."""
    out = [{}]
    for choice_id, row in choices.items():
        out = [{**h, choice_id: o["id"]} for h in out for o in row["outcomes"]]
    return out


def check_years(data, graph, last_week):
    """Joue une année par histoire de serveur, en faisant tourner voies, convictions et choix. Une personne sur deux arrive en retard."""
    everyone = {q for q, s in data["scripts"].items() if not s["when"]}
    sets, purse = len(branches(data["scripts"])), set()
    for n, results in enumerate(histories(data["choices"])):
        voie, lean = VOIES[n % 3], LEANS[n // 3 % 4]
        for arrives in (1, LATE[n % len(LATE)]):
            state, diary = play_year(graph, data["events"], voie, picker(lean, n), results, arrives=arrives)
            who = f"{voie}, {lean}, semaine {arrives}, {sorted(results.values())}"
            check(everyone <= state.done, f"{who} : quêtes jamais finies {sorted(everyone - state.done)[:5]}")
            check(len(state.done) == len(everyone) + sets, f"{who} : quêtes exclusives manquées ou en trop")
            check(all(diary[:last_week]), f"{who} : une semaine sans rien de neuf")
            purse.add((state.gold, len(state.items)))
    check(len(purse) == 1, "Deux joueurs aussi assidus ne gagnent pas autant")
    turn = max((q for q, s in data["scripts"].items() if any(o["lean"] for step in s["steps"] for o in step["options"])), key=graph.week)
    for before, after in permutations(LEANS, 2):
        state, _ = play_year(graph, data["events"], VOIES[0], picker(before, 0, (turn, after)), results)
        check(state.lean == after and len(state.done) == len(everyone) + sets + caught_up(data["scripts"]), f"{before} puis {after} : l'accueil du nouveau camp manque")
        check((state.gold, len(state.items)) in purse, f"{before} puis {after} : changer de camp paie deux fois")
    main = {q for q in data["scripts"] if data["quests"][q]["mandatory"]}
    for voie in VOIES:
        state, _ = play_year(graph, data["events"], voie, picker("none", 0), results, optional=False)
        check(main == state.done, f"{voie} : l'histoire principale dépend d'une quête annexe")
    return n + 1, len(everyone) + sets, purse.pop()[0]


def run(data):
    lexicon = data["lexicon"]
    check(set(lexicon["tokens"]) == set(lexicon["alternatives"]), "Lexique incomplet")
    for tokens in (lexicon["tokens"], lexicon["alternatives"]):
        heard = texts.check_scripts(data["scripts"], tokens)
        extra = sum(texts.check_table(data[name], tokens, heard) for name in WRITTEN) + texts.check_ballots(data["choices"], tokens)
        extra += texts.check_notices(data["quests"], tokens, "title", "objective") + texts.check_notices(data["events"], tokens, "name", "effect")
        extra += texts.check_notices(data["chapters"], tokens, "title", "summary", "question")
    check_structure(data)
    check_rewards(data)
    graph = Graph(Story(data["quests"], data["scripts"]), data["choices"])
    check_world(data)
    check_emptied(data)
    last_week = check_calendar(data, graph)
    if last_week == WEEKS:  # une année incomplète peut annoncer une quête ou un marqueur à venir
        check(set(data["scripts"]) == set(data["quests"]), "Une quête annoncée n'est pas écrite")
        check_journal(graph, closing_weeks(data["choices"], data["events"]))
    check_names(data)
    named = check_origins(data)  # avant les contrôles qui citent quelqu'un : un nom fautif se signale lui-même
    endings = sum(explore_quest(graph, q) for q in data["scripts"])
    if last_week == WEEKS:
        check(not unread(graph), f"Choix que rien ne rappelle jamais : {unread(graph)[:5]}")
    closing = closing_weeks(data["choices"], data["events"])
    check_dungeons(data, graph, closing)
    check_ruins(data)
    boards = check_missions(data, graph, closing)
    check_requests(data)
    followed = check_guides(data, lexicon["tokens"])
    scenes = check_titans(data, graph, closing, histories(data["choices"]))
    check_round(data, data["round"])
    years, played, gold = check_years(data, graph, last_week)
    return {"quêtes": len(data["scripts"]), "donjons": len(data["dungeons"]), "missions": len(data["missions"]),
            "rencontres": len(data["meetings"]), "tableaux affichés": boards, "ruines": len(data["ruins"]),
            "Titans": len(data["titans"]), "scènes de croisement par joueur": scenes, "textes": len(texts.strings(data["scripts"])) + extra,
            "fins explorées": endings, "semaines couvertes": last_week, "noms inventés": named, "textes de voie": followed, "années simulées": years, "quêtes par joueur": played, "or par joueur": gold,
            "marqueurs jamais relus": len(unread(graph))}


if __name__ == "__main__":
    if "--unread" in sys.argv[1:]:
        tables = load()
        print("\n".join(unread(Graph(Story(tables["quests"], tables["scripts"]), tables["choices"]))))
        sys.exit()
    print("OK : " + ", ".join(f"{v} {k}" for k, v in run(load()).items()) + ".")
