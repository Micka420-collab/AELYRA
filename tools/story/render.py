"""Écrit les livrets lisibles à partir des données.

    python -m tools.story.render           met à jour docs/narration
    python -m tools.story.render --check   échoue si un livret n'est plus à jour
"""
import sys

from .check import branches, load
from .data import ROOT, WEEKS
from .explore import week_of

FOLDER = ROOT / "docs" / "narration"
SECTIONS = (("main", "Quêtes principales"), ("side", "Quêtes secondaires"), ("exploration", "Exploration"))
LEAN = {"none": "sans camp", "oathkeepers": "proche des Gardiens", "abyss_heirs": "proche des Héritiers",
        "unbound": "proche des Affranchis"}
NOTICE = ("Ce livret est produit par `python -m tools.story.render` depuis `design/data`. Corriger les données, puis "
          "relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.")


class Reader:
    """Traduit les identifiants et les conditions en français lisible."""

    def __init__(self, data):
        self.data = data
        self.tokens = data["lexicon"]["tokens"]
        self.outcomes = {o["id"]: o["name"] for c in data["choices"].values() for o in c["outcomes"]}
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
        parts = [" ou ".join(cond["voie"])] if "voie" in cond else []
        parts += [" ou ".join(LEAN[x] for x in cond["lean"])] if "lean" in cond else []
        parts += [" ou ".join(f"si « {self.outcomes[x]} »" for x in cond["outcome"])] if "outcome" in cond else []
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
    gains += [f'récompense spéciale `{row["special_reward"]}`'] if row["special_reward"] else []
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


def calendar(reader):
    data = reader.data
    exclusive = {q for ids in branches(data["scripts"]).values() for q in ids}
    out = ["# Calendrier de l'année un", "", NOTICE, "",
           "Une quête reste jouable après sa semaine d'ouverture. « Une au choix » : une seule quête du groupe s'ouvre, selon "
           "la voie, la conviction ou l'issue d'un vote.", "",
           "| Semaine | Nouvelles quêtes | Événements |", "|---|---|---|"]
    for week in range(1, WEEKS + 1):
        opened = [q for q, s in data["scripts"].items() if s["opens_week"] == week]
        cells = [f'{data["quests"][q]["title"]}' + (" ★" if data["quests"][q]["mandatory"] else "") for q in opened if q not in exclusive]
        for (at, _), ids in branches(data["scripts"]).items():
            if at == week:
                cells.append("une au choix : " + " / ".join(data["quests"][q]["title"] for q in ids))
        events = [e["name"] for e in data["events"].values() if week_of(e["start_day"]) <= week <= week_of(e["end_day"])]
        votes = [c["title"] for c in data["choices"].values()
                 if week_of(data["events"][c["event_id"]]["end_day"]) == week]
        out.append(f'| {week} | {"; ".join(cells)} | {"; ".join(events + [f"vote du serveur : {v}" for v in votes])} |')
    return "\n".join([*out, "", "★ quête principale"]) + "\n"


def pages(data):
    reader = Reader(data)
    out = {f'CHAPITRE_{c["number"]:02d}.md': booklet(reader, c) for c in data["chapters"].values()}
    out["CALENDRIER.md"] = calendar(reader)
    return {name: text.replace("'", "’") if name == "CALENDRIER.md" else text for name, text in out.items()}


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
