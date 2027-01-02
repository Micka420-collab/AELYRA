"""Construit le lecteur : l'année un à parcourir dans un navigateur, sans serveur ni Unreal.

    python -m tools.story.page [dossier]    par défaut build/lecteur

C'est un outil de relecture, pas le jeu. Il montre les textes et les choix avec les règles du moteur de référence,
portées en JavaScript dans `reader/engine.js` et comparées à ce moteur par `tests/story/test_page.py`.
Rien n'est conservé quand on ferme la page. Elle contient toute l'année : ne la partager qu'avec qui peut lire la fin.
"""
import json
import shutil
import sys
from pathlib import Path

from .check import load
from .data import ROOT, WEEKS
from .engine import STORY_ONLY, Story
from .explore import closing_weeks, week_of
from .missions import EXAMPLE, KINDS
from .render import Reader
from .ruins import last_days
from .titans import KINDS as WALKS

SOURCES = Path(__file__).parent / "reader"


def compact(value):
    """Retire les champs vides, que le lecteur traite comme absents."""
    if isinstance(value, dict):
        rows = {k: compact(v) for k, v in value.items()}
        return {k: v for k, v in rows.items() if v not in (None, False, "", [], {})}
    return [compact(v) for v in value] if isinstance(value, (list, tuple)) else value


def key(when):
    """Clé d'une condition : le même texte que `JSON.stringify` dans la page."""
    return json.dumps(when, ensure_ascii=False, separators=(",", ":"))


def conditions(value):
    if isinstance(value, dict):
        if value.get("when"):
            yield value["when"]
        for v in value.values():
            yield from conditions(v)
    elif isinstance(value, list):
        for v in value:
            yield from conditions(v)


def quest(story, row, script):
    keep = ("id", "kind", "objective", "count", "when", "risk_notice", "scene_moment", "dungeon_id", "dialogue", "options")
    return {"id": row["id"], "title": row["title"], "journal": script["journal"], "chapter": script["chapter"], "week": script["opens_week"],
            "level": row["min_level"], "zone": row["zone_id"], "npc": row["npc_id"], "group": script["group_target"], "requires": row["requires"],
            "requires_choice": script["requires_choice"], "when": script["when"], "summary": script["summary"], "after": script["summary_after"],
            "gold": row["reward_gold"], "items": row["reward_items"], "special": row["special_reward"], "variants": script["reward_variants"],
            "sets": script["sets"], "world": script["world"], "rivals": sorted(story.rivals.get(row["id"], ())), "polls": story.polls[row["id"]],
            "steps": [{k: s[k] for k in keep} | {"zone": s["zone_id"], "npc": s["npc_id"]} for s in script["steps"]]}


def start(data, reader):
    """Le choix du personnage, avec les textes de l'écran du jeu : cinq héros, puis les trois qui peuvent tenir la corde."""
    book = data["founders"]
    return {"heroes": [{"id": r["id"], "name": data["classes"][r["id"]], "at": r["place"], "line": r["line"], "past": r["story"]} for r in book["records"]],
            "guides": [{"id": voie, "name": name, "at": data["voies"][voie]["name"], "line": v["line"], "story": v["story"]}
                       for (voie, name), v in zip(reader.guides.items(), book["voies"], strict=True)],
            "title": book["screen"]["voie"]["title"], "hint": book["screen"]["voie"]["hint"], "enter": book["screen"]["enter"]}


def payload(data):
    """Tout ce que la page affiche, et rien d'autre."""
    reader, closing, rules = Reader(data), closing_weeks(data["choices"], data["events"]), data["ruin_rules"]
    story = Story(data["quests"], data["scripts"])
    def renamed(row, **names): return {new: row[old] for new, old in names.items()}
    out = {
        "weeks": WEEKS, "seed": EXAMPLE, "tokens": [data["lexicon"]["tokens"], data["lexicon"]["alternatives"]],
        "chapters": [renamed(c, id="id", number="number", title="title", weeks="weeks", question="question") for c in data["chapters"].values()],
        "events": [{"week": week_of(e["start_day"]), "name": e["name"]} for e in data["events"].values()],
        "zones": {i: z["name"] for i, z in data["zones"].items()},
        "npcs": {i: [reader.npc(i, True), n["name"]] for i, n in data["npcs"].items()},
        "start": start(data, reader),
        "names": [renamed(n, name="name", flag="flag", by="forgotten_by", quest="quest_id") for n in data["names"].values()],
        "quests": [quest(story, data["quests"][i], s) for i, s in data["scripts"].items()], "unpaid": STORY_ONLY.replace("'", "’"),
        "choices": [{"id": i, "title": c["title"], "question": c["question"], "closes": closing[i], "quest": c["ballot"]["quest_id"], "step": c["ballot"]["step_id"],
                     "votes": {k: next((o["outcome"] for o in c["options"] if o["id"] == v), None) for k, v in c["ballot"]["options"].items()},
                     "unready": c["unready_outcome"], "outcomes": [renamed(o, id="id", name="name", change="world_change", gain="gain", loss="loss", repair="repair") | {"empties": o.get("empties", [])}
                                                               for o in c["outcomes"]]}
                    for i, c in data["choices"].items()],
        "missionRules": data["mission_rules"],
        "missions": [{**m, "kind": KINDS[m["kind"]], "zone": m["zone_id"], "npc": m["npc_id"], "level": m["min_level"], "items": m["reward_items"]}
                     for m in data["missions"].values()],
        "meetings": list(data["meetings"].values()),
        "dungeons": [{**d, "zone": d["zone_id"], "npc": d["npc_id"], "week": d["opens_week"], "quests": d["story_quests"]} for d in data["dungeons"].values()],
        "ruins": [{**r, "zone": r["zone_id"]} for r in data["ruins"].values()],
        "ruinRules": {"days": rules["days"], "quest": rules["quest"], "honor": rules["honor"], "last": last_days(data)},
        "titans": sorted(data["titans"].values(), key=lambda t: t["order"]), "walks": WALKS,
        "crossings": list(data["crossings"].values()), "titanRules": {k: data["titan_rules"][k] for k in ("word_quest", "still", "first_week", "terms")},
    }
    used = {i for part in (out["quests"], out["missions"]) for row in part for i in [*row["items"], *(x for v in row.get("variants", ()) for x in v["items"])]}
    out["items"] = {i: data["items"][i]["name"] for i in sorted(used)}
    out["gifts"] = {i: [r["kind"], r["name"]] for i, r in data["story_requests"].items() if r["kind"] != "creature"}
    out["why"] = {key(w): reader.when(w) for w in conditions([out[k] for k in ("quests", "missions", "meetings", "dungeons", "ruins", "crossings")])}
    for row in out["missions"] + out["dungeons"] + out["ruins"]:
        for old in ("zone_id", "npc_id", "min_level", "reward_items", "opens_week", "story_quests"):
            row.pop(old, None)
    slots, out = out["missionRules"], compact(out)
    return out | {"missionRules": slots}


def build(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for path in SOURCES.iterdir():
        shutil.copyfile(path, folder / path.name)
    text = json.dumps(payload(load()), ensure_ascii=False, separators=(",", ":"))
    (folder / "data.js").write_text(f"window.AELYRA = {text};\n", encoding="utf-8")
    return folder / "index.html"


if __name__ == "__main__":
    print(f"OK : {build(Path(sys.argv[1]) if sys.argv[1:] else ROOT / 'build' / 'lecteur')}")
