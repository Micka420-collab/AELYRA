"""Écrit les livrets lisibles à partir des données.

    python -m tools.story.render           met à jour docs/narration
    python -m tools.story.render --check   échoue si un livret n'est plus à jour
"""
import sys

from .check import branches, histories, load
from .data import ROOT, WEEKS
from .dungeons import PHASES
from .explore import closing_weeks, week_of
from .missions import EXAMPLE, KINDS, Board
from .ruins import last_days
from .titans import AFTER_VISIT

FOLDER = ROOT / "docs" / "narration"
SECTIONS = (("main", "Quêtes principales"), ("side", "Quêtes secondaires"), ("exploration", "Exploration"))
LEAN = {"none": "sans camp", "oathkeepers": "proche des Gardiens", "abyss_heirs": "proche des Héritiers",
        "unbound": "proche des Affranchis"}
PLACES = {"city": "en ville", "walking": "sur un Titan en marche", "harbour": "au port", "road": "sur les routes", "wild": "en terre sauvage", "below": "sous terre",
          "deep": "à Halmyre", "furrow": "dans le Sillon", "orea": "à Oréa", "neighbours": "dans une ville qui croise Cindre",
          "deserted": "dans une ville vidée par un vote"}
SHARED = {"voie": "selon ta voie", "lean": "selon ton camp", "outcome": "selon le vote du serveur"}
KNOWN = {"far": "De loin", "gait": "Sa démarche", "people": "Ses habitants", "custom": "Sa coutume", "market": "Son marché", "home": "Y habiter",
         "ferry": "Pour la rejoindre"}
MEETS = {"mole": "s'arrête au bout de la jetée d'Oréa", "hand": "s'arrêtent face à face et ouvrent une passerelle",
         "trace": "suivent la même piste à deux heures d'écart et ne se voient jamais"}
NOTICE = ("Ce livret est produit par `python -m tools.story.render` depuis `design/data`. Corriger les données, puis "
          "relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.")


class Reader:
    """Traduit les identifiants et les conditions en français lisible."""

    def __init__(self, data):
        self.data = data
        self.tokens, self.guides = data["lexicon"]["tokens"], {voie: data["npcs"][row["npc_id"]]["name"] for voie, row in data["voies"].items()}
        self.outcomes = {o["id"]: self.say(o["name"]) for c in data["choices"].values() for o in c["outcomes"]}
        self.votes = {frozenset(o["id"] for o in c["outcomes"]): c["title"] for c in data["choices"].values()}
        self.marks = {}
        for script in data["scripts"].values():
            title = data["quests"][script["id"]]["title"]
            for flag in script["sets"]:
                self.marks[flag] = f"« {title} » terminée"
            for step in script["steps"]:
                for flag in {f for o in step["options"] for f in o["sets"]}:
                    owners = [o for o in step["options"] if flag in o["sets"]]
                    label = owners[0]["label"].strip("« »") if len(owners) == 1 else title
                    self.marks[flag] = f"après « {self.say(label)} »"

    def say(self, text):
        return text.format(**self.tokens)

    def when(self, cond):
        if not cond:
            return ""
        parts = ["avec " + " ou ".join(self.guides[x] for x in cond["voie"])] if "voie" in cond else []
        parts += [" ou ".join(LEAN[x] for x in cond["lean"])] if "lean" in cond else []
        if vote := self.votes.get(frozenset(cond.get("outcome", ()))):
            parts.append(f"une fois le vote « {vote} » tranché")
        elif "outcome" in cond:
            parts.append(" ou ".join(f"si « {self.outcomes[x]} »" for x in cond["outcome"]))
        parts += ["sauf " + " ou ".join(f"si « {self.outcomes[x]} »" for x in cond["not_outcome"])] if "not_outcome" in cond else []
        parts += [f'tant que le vote « {self.data["choices"][x]["title"]} » n’est pas tranché' for x in cond.get("undecided", ())]
        parts += [" ou ".join(self.marks.get(f, f) for f in cond["flag"])] if "flag" in cond else []
        parts += ["sauf " + " ou ".join(self.marks.get(f, f) for f in cond["not_flag"])] if "not_flag" in cond else []
        return ", ".join(parts)

    def line(self, x, indent=""):
        who = "*Récit*" if x["speaker"] == "narrator" else f'**{self.npc(x["speaker"], True)}**'
        cond = f' *({self.when(x["when"])})*' if x["when"] else ""
        return f'{indent}- {who}{cond} : {self.say(x["text"])}'

    def npc(self, npc_id, short=False):
        name = self.data["npcs"][npc_id]["name"]
        return name.split()[0] if short and not name.startswith(("Le ", "La ")) else name

    def items(self, ids):
        rows = self.data["items"]
        return ", ".join(rows[i]["name"] + (f" × {ids.count(i)}" if ids.count(i) > 1 else "") for i in dict.fromkeys(ids))


def quest(reader, qid):
    data, script, row = reader.data, reader.data["scripts"][qid], reader.data["quests"][qid]
    need = ", ".join(data["quests"][r]["title"] for r in row["requires"]) or "aucune"
    out = [f'### {row["title"]}', "", reader.say(script["summary"]), "",
           f'- **Donnée par** : {reader.npc(row["npc_id"])}, {data["zones"][row["zone_id"]]["name"]}, dès la semaine {script["opens_week"]}']
    if script["when"]:
        out.append(f'- **Réservée** : {reader.when(script["when"])}')
    out.append(f'- **Conditions** : niveau {row["min_level"]}, quête précédente : {need}')
    gains = [f'{row["reward_gold"]} or'] if row["reward_gold"] else []
    gains += [reader.items(row["reward_items"])] if row["reward_items"] else []
    if row["special_reward"]:
        gains.append(f'récompense spéciale : {data["story_requests"][row["special_reward"]]["name"]} `{row["special_reward"]}`')
    out.append(f'- **Récompenses** : {", ".join(gains) or "aucune"}')
    out += [f'- **En plus, {reader.when(v["when"])}** : {reader.items(v["items"])}' for v in script["reward_variants"]]
    out += [f'- **Secours** : {script["fallback"]}', f'- **En cas d’échec** : {script["failure"]}']
    for note in script["summary_after"]:
        cond = f' ({reader.when(note["when"])})' if note["when"] else ""
        out.append(f'- **Le journal se réécrit ensuite**{cond} : {reader.say(note["text"])}')
    out.append("")
    for n, step in enumerate(script["steps"], 1):
        extra = [f'× {step["count"]}'] if step["count"] > 1 else []
        extra += [reader.when(step["when"])] if step["when"] else []
        extra += [step["scene_moment"]] if step["scene_moment"] else []
        extra += [f'donjon `{step["dungeon_id"]}`'] if step["dungeon_id"] else []
        extra += ["risque annoncé"] if step["risk_notice"] else []
        extra += ["absent du journal"] if step["journal_hidden"] else []
        out += [f'**{n}. {reader.say(step["objective"])}**' + (f' ({", ".join(extra)})' if extra else ""), ""]
        out += [reader.line(x) for x in step["dialogue"]]
        for o in step["options"]:
            lean = f' *({LEAN[o["lean"]]})*' if o["lean"] else ""
            cond = f' *({reader.when(o["when"])})*' if o["when"] else ""
            out.append(f'- ➤ **{reader.say(o["label"])}**{cond}{lean}')
            out += [reader.line(x, "  ") for x in o["reply"]]
        out.append("")
    return out


def booklet(reader, chapter):
    first, last = chapter["weeks"]
    low, high = chapter["levels"]
    out = [f'# Chapitre {chapter["number"]} : {chapter["title"]}', "", NOTICE, "", reader.say(chapter["summary"]), "",
           f'**Semaines {first} à {last}, niveaux {low} à {high}.** La question du chapitre : {reader.say(chapter["question"])}', ""]
    scripts = [s for s in reader.data["scripts"].values() if s["chapter"] == chapter["id"]]
    for journal, title in SECTIONS:
        chosen = [s["id"] for s in scripts if s["journal"] == journal]
        if chosen:
            out += [f"## {title}", ""]
        for qid in chosen:
            out += quest(reader, qid)
    return "\n".join(out).rstrip() + "\n"


def dungeon(reader, row):
    data = reader.data
    quests = " / ".join(data["quests"][q]["title"] for q in row["story_quests"])
    party = max(data["scripts"][q]["group_target"] for q in row["story_quests"])
    who, story = reader.npc(row["npc_id"], True), data["fights"][row["id"]]["story_mode"]

    def head(part, title):
        cond = f' *({reader.when(part["when"])})*' if part["when"] else ""
        return f'**{title}{cond}**'
    out = [f'## {row["title"]}', "", f'*{reader.say(row["subtitle"])}*', "", reader.say(row["hook"]), "",
           f'- **Lieu** : {data["zones"][row["zone_id"]]["name"]}, dès la semaine {row["opens_week"]}, après « {quests} »',
           f'- **Équipe conseillée par l’histoire** : {party}' + (" (raid)" if party >= 6 else ""),
           f'- **Mode récit** : {reader.npc(story["companion_npc_id"], True) + f", après {story['after_failures']} défaites" if story else "aucun"}',
           f'- **Pourquoi y retourner** : {reader.say(row["replay"])}', f'- **Titre gagné** : {row["honor"]}',
           f'- **Avant d’entrer seul·e**, {who} : {reader.say(row["solo"])}',
           f'- **Avant d’entrer à plusieurs**, {who} : {reader.say(row["group"])}', ""]
    for n, room in enumerate(row["rooms"], 1):
        out += [head(room, f'{n}. {room["name"]}'), "", f'*{reader.say(room["play"])}*', "", *map(reader.line, room["dialogue"]), ""]
    for boss in row["bosses"]:
        out += [head(boss, f'Boss : {boss["name"]}') + f' `{boss["id"]}`', ""]
        if boss["quest_name"]:
            out.append(f'- **Dans la quête** : « {boss["quest_name"]} », en personne. Chaque semaine ensuite, ce qui en est resté.')
        out += [f'- **Qui c’est** : {reader.say(boss["who"])}',
                f'- **Ce qu’il veut** : {reader.say(boss["wants"])}', f'- **Comment cela se voit au combat** : {reader.say(boss["tell"])}', ""]
        for phase, title in zip(PHASES, ("À l’entrée", "À mi-combat", "À la fin")):
            out += [f"{title} :", "", *map(reader.line, boss[phase]), ""]
    out += ["**Un détail différent chaque semaine**", "", *(f"{n}. {reader.say(x)}" for n, x in enumerate(row["echoes"], 1)), "",
            "**Bien caché**", ""]
    rooms = {r["id"]: r["name"] for r in row["rooms"]}
    for secret in row["secrets"]:
        cond = f' *({reader.when(secret["when"])})*' if secret["when"] else ""
        out.append(f'- {rooms[secret["room_id"]]}{cond} : {reader.say(secret["text"])} Le mot : « {secret["word"]} ».')
    return [*out, ""]


def dungeon_booklet(reader):
    rows = sorted(reader.data["dungeons"].values(), key=lambda d: d["opens_week"])
    out = ["# Les douze donjons de l'année un", "", NOTICE, "",
           "Chaque donjon se découvre dans une quête, puis reste ouvert toute l'année. Ses monstres sont les mêmes pour tout le monde : rien ne "
           "s'adoucit pour qui vient sans équipe. Quand un donjon a un mode récit, il s'ouvre après deux défaites : on y entre seul, aux côtés d'un "
           "personnage, et il ne rapporte que la suite de la quête. La difficulté et le butin sont dans `dungeons.json`. "
           "Les salles, les boss et les répliques changent selon les choix du serveur et les tiens, et un détail change chaque semaine.", "",
           "Un boss peut porter deux noms. Dans la quête, on affronte la personne elle-même. Chaque semaine ensuite, on affronte ce qui en est resté, "
           "avec la même fiche de combat.", "",
           "| Semaine | Donjon | Boss de la semaine | Dans la quête, quand le nom change |", "|---|---|---|---|"]
    out += [f'| {d["opens_week"]} | {d["title"]} | {" / ".join(b["name"] for b in d["bosses"])} | {" / ".join(b["quest_name"] for b in d["bosses"] if b["quest_name"])} |'
            for d in rows]
    for row in rows:
        out += ["", *dungeon(reader, row)]
    return "\n".join(out).rstrip() + "\n"


def answers(reader, row):
    out = []
    for a in row["answers"]:
        out += [f'- ➤ **{reader.say(a["label"])}**', *(reader.line(x, "  ") for x in a["reply"])]
        out += [reader.line(x, "  ").replace("- ", "- La fois suivante, ", 1) for x in a["again"]]
    return out


def mission(reader, row):
    data, zone, (first, last) = reader.data, reader.data["zones"][row["zone_id"]], row["weeks"]
    goal = reader.say(row["objective"]) + (f' (× {row["count"]})' if row["count"] > 1 else "")
    out = [f'### {row["title"]}', "", f'- **{KINDS[row["kind"]]}** : {goal}',
           f'- **Confiée par** : {reader.npc(row["npc_id"])}, {zone["name"]}, semaines {first} à {last}, niveau {row["min_level"]}',
           f'- **Récompense** : {data["mission_rules"]["gold"][str(row["party"])]} or, {reader.items(row["reward_items"])}']
    if row["after"]:
        out.append(f'- **Après la quête** : {data["quests"][row["after"]]["title"]}')
    if row["when"]:
        out.append(f'- **Seulement** : {reader.when(row["when"])}')
    if data["risk"][zone["risk"]]["full_loot"]:
        out.append("- **Risque annoncé au tableau** : " + ("combat entre joueurs, avec consentement" if zone["pvp_consent"] else "perte possible en cas de défaite"))
    return [*out, "", *map(reader.line, row["offer"]), "", f'**L’imprévu.** {reader.say(row["twist"])}', "", *answers(reader, row), "",
            "Au retour :", "", *map(reader.line, row["done"]), ""]


def example_year(reader, tables, slots):
    """Une année de tableaux, pour montrer à quoi ressemble le rythme."""
    data = reader.data
    out = ["| Semaine | " + " | ".join(s["name"] for s in slots) + " |", "|---" * (len(slots) + 1) + "|"]
    for week, board in tables.year(histories(data["choices"])[0], closing_weeks(data["choices"], data["events"])).items():
        titles = iter(data["missions"][i]["title"] for i in board)
        out.append(f'| {week} | {" | ".join("; ".join(next(titles) for _ in range(s["count"])) for s in slots)} |')
    return out


def mission_booklet(reader):
    data, rules = reader.data, reader.data["mission_rules"]
    slots, gold, tables = rules["slots"], rules["gold"], Board(data["missions"], data["meetings"], rules, data["choices"], EXAMPLE)
    out = ["# Les missions de l'année un", "", NOTICE, "",
           f'Chaque semaine, dès la semaine {rules["opens_week"]}, un tableau affiche {sum(s["count"] for s in slots)} missions, les mêmes pour '
           f'tout le serveur : {", ".join(f"""{s["count"]} « {s["name"]} »""" for s in slots)}. Une mission affichée se repose ensuite au moins '
           f'{rules["rest_weeks"] - 1} semaines.', "",
           f'Les {rules["paid_per_week"]} premières rendues dans la semaine sont payées : {gold["1"]} or sans équipe, {gold["2"]} à deux, {gold["4"]} '
           "à quatre, et des ressources ordinaires. Les autres se font pour l'histoire ou pour aider. Manquer une semaine ne fait rien perdre de "
           "rare, et aucune mission ne change le sort du monde.", "",
           "La première fois, une mission raconte son propre imprévu. La fois suivante, la personne qui la confie donne des nouvelles de ce "
           "que tu avais répondu, et une rencontre remplace l'imprévu. Si une personne de l'équipe découvre la mission, l'imprévu revient pour "
           "tout le monde. L'équipe donne la réponse la plus choisie ; à égalité, celle de la personne qui a pris la mission.", "",
           "## Une année d'exemple", "", "Tirage de démonstration : sur un vrai serveur, la graine reste secrète et l'ordre change.", "",
           *example_year(reader, tables, slots), ""]
    left = sorted(data["missions"].values(), key=lambda m: (m["weeks"], m["min_level"]))
    for slot in slots:
        rows = [m for m in left if m["party"] == slot["party"] and slot["newcomers"] in (None, tables.welcoming(m))]
        out += [f'## {slot["name"]}', "", f"{len(rows)} missions.", "", *(x for m in rows for x in mission(reader, m))]
    out += ["## Rencontres", "", "Elles remplacent l'imprévu quand toute l'équipe connaît déjà la mission.", ""]
    for row in data["meetings"].values():
        where = ", ".join(PLACES[p] for p in row["places"])
        first, last = row["weeks"]
        where += (f", semaines {first} à {last}" if [first, last] != [1, WEEKS] else "") + (f', {reader.when(row["when"])}' if row["when"] else "")
        out += [f'**{where[0].upper()}{where[1:]}.** {reader.say(row["twist"])}', "", *answers(reader, row), ""]
    return "\n".join(out).rstrip() + "\n"


def ruin_booklet(reader):
    data, rules = reader.data, reader.data["ruin_rules"]
    rows = sorted(data["ruins"].values(), key=lambda r: r["day"] or rules["days"])
    quest = data["quests"][rules["quest"]]["title"]
    out = ["# Les ruines et les quarante jours", "", NOTICE, "",
           f"Ce livret dévoile tout. En jeu, chaque ruine a une stèle à lire et un cœur à trouver, et rien ne dit dans quel ordre les lire. Les stèles "
           f'racontent les {rules["days"]} jours où Oréa a attendu, il y a huit cents ans. Une seule pierre est vide : ses jours reviennent dans la '
           f"quête « {quest} ».", "",
           f'Aucune ruine ne prononce le mot « {rules["unsaid"]} » : les pierres qui le disaient ont été effacées. Chaque stèle est signée d\'un escargot '
           "à demi-coquille. Deux sœurs se partagent la même marque, et la seconde moitié ne se trouve que sur les toits sortis de l'eau. "
           f'{", ".join([*reader.guides.values()][:-1])} et {[*reader.guides.values()][-1]} apprennent chacun à lire quatre détails que les autres ne voient pas.', "",
           f'Titre pour qui remplit tout le carnet : « {rules["honor"]} ».', ""]
    for r in rows:
        zone = data["zones"][r["zone_id"]]
        out += [f'## {"Jour " + str(r["day"]) if r["day"] else "La pierre vide"} : {r["name"]}', "", f'- **Lieu** : {zone["name"]}, niveau {zone["min_level"]} `{r["id"]}`',
                f'- **Stèle** : {reader.say(r["stele"])}', f'- **Au cœur** : {reader.say(r["heart"])}']
        out += [f'- **Ce qu\'en dit {reader.npc(x["speaker"], True)}** : {reader.say(x["text"])}' for x in r["told"]]
        out += [f'- **Seulement {reader.when(x["when"])}** : {reader.say(x["text"])}' for x in r["sense"]] + [""]
    out += [f"## Les jours rendus par « {quest} »", "", *(f"- {reader.say(x)}" for x in last_days(data))]
    return "\n".join(out) + "\n"


def titan(reader, row):
    data, rules = reader.data, reader.data["titan_rules"]

    def after(quest_id):
        return f'Après « {data["quests"][quest_id]["title"]} »'

    def known(keys):
        return [f"  - {KNOWN[k]} : {reader.say(row[k])}" for k in keys if row[k]]
    place = data["zones"][row["zone_id"]]["name"] if row["zone_id"] else "au large, hors de la carte"
    crew = ", ".join(reader.npc(i, True) for i in dict.fromkeys([row["npc_id"], *row["crew"]]))
    out = [f'### {row["order"]}. {row["name"]}', "", f'- **Lieu** : {place} `{row["id"]}`', f'- **Ses voix** : {crew}']
    for w in row["walk"]:
        first, last = w["weeks"]
        cond = ", ".join(x for x in (reader.when(w["when"]), f"semaines {first} à {last}" if [first, last] != [1, WEEKS] else "") if x)
        out.append(f'- **Où elle est**{f" *({cond})*" if cond else ""} : {reader.say(w["text"])}')
        out += [f"  - {label}, alors : {reader.say(w[k])}" for k, label in KNOWN.items() if w.get(k)]
    out += [f'- **{after(row["seen"]) if row["seen"] else "Dès le premier jour"}**', *known(("far", "gait"))]
    out += [f'- **{after(row["visit"])}**', *known(AFTER_VISIT)]
    return [*out, f'- **{after(rules["word_quest"])}**, son mot : « {reader.say(row["word"])} »',
            f'- **{after(row["unveil"])}**, son secret : {reader.say(row["secret"])}', ""]


def titan_booklet(reader):
    data, rules = reader.data, reader.data["titan_rules"]
    titans, crossings = data["titans"], data["crossings"]
    pair = {i: " et ".join(titans[t]["name"] for t in c["titans"]) for i, c in crossings.items()}
    outcomes = [o["name"] for c in data["choices"].values() for o in c["outcomes"]
                if any(w["kind"] != "ring" and o["id"] in (w["when"] or {}).get("outcome", ()) for t in titans.values() if t["ferry"] for w in t["walk"])]
    out = ["# Les Titans, leurs villes et ce qui s'y dit", "", NOTICE, "",
           f'Huit cités, huit Titans, dont {rules["walkers"]} marchent sur la carte, avec sur leur dos une ville sûre, ouverte dès le premier niveau, où '
           f'l\'on commerce et où l\'on achète sa maison. {titans[rules["still"]]["name"]} reste arrêtée : c\'est le début de l\'histoire. Une seule issue '
           f'fait coucher une marcheuse : « {" », « ".join(outcomes)} ». Les horaires, les haltes et les barques sont dans la Ronde, avec la carte.', "",
           "Ce livret dévoile tout. En jeu, la fiche d'un Titan se remplit : ce que l'on voit de loin, puis la ville après une visite, puis le mot et le "
           "secret quand l'histoire les rend. Une fiche dont personne n'a encore parlé ne s'affiche pas.", "",
           "Les mots des habitants : " + ", ".join(f"« {reader.say(x)} »" for x in dict.fromkeys(rules["terms"].values())) + ".", "",
           "## Les huit cités", ""]
    for row in sorted(titans.values(), key=lambda t: t["order"]):
        out += titan(reader, row)
    out += ["## Quand deux villes se rencontrent", "",
            f'{len(crossings)} paires, et au moins une scène nouvelle par semaine dès la semaine {rules["first_week"]}, quelles que soient les décisions du '
            "serveur. Le jeu joue, dans l'ordre, la première scène qu'une personne présente n'a pas encore entendue. Quand il n'en reste pas, on se "
            "tait : un silence vaut mieux qu'une redite. Qui suit une paire jusqu'à sa dernière scène reçoit un titre, même en ayant commencé tard.", "",
            "| Semaine | Une scène nouvelle entre |", "|---|---|"]
    for week in range(rules["first_week"], WEEKS + 1):
        out.append(f'| {week} | {"; ".join(pair[i] for i, c in crossings.items() if any(s["weeks"][0] == week for s in c["scenes"]))} |')
    for i, c in crossings.items():
        stop = f', à l\'arrêt « {rules["terms"][c["stop"]]} »' if c["stop"] else ""
        who = titans[c["titans"][1]]["name"] if c["meet"] == "mole" else pair[i]
        out += ["", f"### {pair[i]}", "", f'- **Rencontre** : {who} {MEETS[c["meet"]]}{stop} `{i}`', f'- **Annonce** : {reader.say(c["call"])}',
                f'- **Titre** : {c["honor"]}', ""]
        for s in c["scenes"]:
            first, last = s["weeks"]
            where = [f'sur le pas de {titans[s["at"]]["name"]}'] if s["at"] else []
            where += [reader.when(s["when"])] if s["when"] else []
            out += [f'**Semaines {first} à {last}**' + (f' *({", ".join(where)})*' if where else ""), "", *map(reader.line, s["dialogue"]), ""]
        out.pop()
    return "\n".join(out).rstrip() + "\n"


def calendar(reader):
    data = reader.data
    exclusive = {q for ids in branches(data["scripts"]).values() for q in ids}
    out = ["# Calendrier de l'année un", "", NOTICE, "",
           "Une quête reste jouable après sa semaine d'ouverture. Quand plusieurs quêtes se partagent une place, une seule s'ouvre et paie : "
           "celle de ta voie, celle de ton camp, ou celle que le vote du serveur a ouverte.", "",
           "| Semaine | Nouvelles quêtes | Événements |", "|---|---|---|"]
    for week in range(1, WEEKS + 1):
        opened = [q for q, s in data["scripts"].items() if s["opens_week"] == week]
        cells = [f'{data["quests"][q]["title"]}' + (" ★" if data["quests"][q]["mandatory"] else "") for q in opened if q not in exclusive]
        for (at, key), ids in branches(data["scripts"]).items():
            if at == week:
                cells.append(f"{SHARED[key]} : " + " / ".join(data["quests"][q]["title"] for q in ids))
        events = [e["name"] for e in data["events"].values() if week_of(e["start_day"]) <= week <= week_of(e["end_day"])]
        votes = [c["title"] for c in data["choices"].values()
                 if week_of(data["events"][c["event_id"]]["end_day"]) == week]
        out.append(f'| {week} | {"; ".join(cells)} | {"; ".join(events + [f"vote du serveur : {v}" for v in votes])} |')
    return "\n".join([*out, "", "★ quête principale"]) + "\n"


def names_booklet(reader):
    data, origins = reader.data, reader.data["origins"]
    rules, rows = origins["rules"], origins["records"]

    def table(kind, who, chosen=None):
        return ["| Nom | Remplace | Qui | Ce qu'on y entend |", "|---|---|---|---|",
                *(f'| **{r["name"]}** | {r["was"]} | {who(r)} | {r["meaning"]} |' for r in rows if r["kind"] == kind and (chosen is None or r["id"] in chosen)), ""]
    guides = {row["npc_id"] for row in data["voies"].values()}
    others = set(data["npcs"]) - guides
    titles = [data["npcs"][i]["name"] for i in rules["titles"]]
    out = ["# Les noms", "", NOTICE, "", f"{rules['decision']} Les identifiants techniques gardent les anciens noms : ils ne s'affichent jamais.", "",
           "Ce livret sert à la traduction, qui doit refaire chaque jeu de mots dans sa langue. Il dévoile tout.", "", "## Les trois que l'on suit", "",
           "On ne les joue pas. La voie du joueur dit lequel des trois tient sa corde ; les clés `Kwang`, `Yin` et `Voyageur` restent dans le code.", "",
           *table("npc", lambda r: data["npcs"][r["id"]]["role"], guides), "## Les habitants", "", *table("npc", lambda r: data["npcs"][r["id"]]["role"], others),
           "## Ceux dont on parle", "", *table("mention", lambda r: r["who"]), "## Les montures de l'histoire", "", *table("mount", lambda r: "monture"),
           "## Les familles de noms", "", "Une finale est réservée à chaque tradition. Le contrôle refuse un nom qui la prend sans en être.", ""]
    for family in rules["families"]:
        out.append(f'- **-{family["ending"]}**, {family["people"]} : {" et ".join(r["name"] for r in rows if r["id"] in family["members"])}.')
    out += ["", "Cartemond, qui n'a jamais quitté son bureau, porte un « monde » sans son « e ». Les noms des huit Titans, lus dans l'ordre, forment une phrase dans la "
            f"langue ancienne : aucun ne change. Restent aussi les noms de fonction ou de ville : {', '.join(titles)}.", "", "## Ce qui a été cherché, et ce qui ne l'a pas été", "",
            f"Chaque nom a été cherché entre guillemets sur le web le {rules['searched_on']}, puis relu deux fois. Ce n'est pas une recherche de marques : les registres de "
            "l'INPI et de l'EUIPO restent à interroger avant une sortie commerciale.", "",
            "Noms écartés parce qu'ils existent ailleurs, à ne pas reproposer :", "", *(f'- {t["name"]} : {t["where"]}' for t in origins["taken"] if t["where"] != "déjà porté ailleurs"),
            f'- {", ".join(t["name"] for t in origins["taken"] if t["where"] == "déjà porté ailleurs")} : déjà portés ailleurs']
    return "\n".join(out) + "\n"


def pages(data):
    reader = Reader(data)
    out = {f'CHAPITRE_{c["number"]:02d}.md': booklet(reader, c) for c in data["chapters"].values()}
    generated = {"CALENDRIER.md": calendar(reader), "DONJONS.md": dungeon_booklet(reader),
                 "MISSIONS.md": mission_booklet(reader), "RUINES.md": ruin_booklet(reader), "TITANS.md": titan_booklet(reader), "NOMS.md": names_booklet(reader)}
    return out | {name: text.replace("'", "’") for name, text in generated.items()}


if __name__ == "__main__":
    stale = []
    for name, text in pages(load()).items():
        target = FOLDER / name
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            stale.append(name)
            if "--check" not in sys.argv[1:]:
                target.write_text(text, encoding="utf-8", newline="\n")
    if stale and "--check" in sys.argv[1:]:
        sys.exit(f'Livrets périmés, lancer python -m tools.story.render : {", ".join(stale)}')
    print(f'OK : livrets à jour{", réécrits : " + ", ".join(stale) if stale else ""}.')
