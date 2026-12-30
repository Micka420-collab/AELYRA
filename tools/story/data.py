"""Lecture et mise en forme des données narratives.

Les scripts de quêtes sont rangés par chapitre dans design/data/quest_scripts.
Les champs vides sont omis des fichiers pour rester lisibles : `load_scripts`
les rétablit et refuse toute clé inconnue, donc une faute de frappe se voit.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "design" / "data"
SCRIPTS = DATA / "quest_scripts"
VOIES = ("Kwang", "Yin", "Voyageur")
LEANS = ("none", "oathkeepers", "abyss_heirs", "unbound")
WEEKS = 52

REQUIRED = object()
SCRIPT = {"id": REQUIRED, "journal": REQUIRED, "chapter": REQUIRED, "opens_week": REQUIRED,
          "summary": REQUIRED, "summary_after": [], "when": None, "requires_choice": [],
          "group_target": 1, "spawn_budget": 0, "fallback": REQUIRED, "failure": REQUIRED,
          "world": {}, "sets": [], "reward_variants": [], "steps": REQUIRED}
STEP = {"id": REQUIRED, "kind": REQUIRED, "zone_id": REQUIRED, "npc_id": None, "objective": REQUIRED,
        "count": 1, "when": None, "journal_hidden": False, "risk_notice": False, "scene_moment": None,
        "foe_id": None, "dungeon_id": None, "dialogue": [], "options": []}
OPTION = {"id": REQUIRED, "label": REQUIRED, "when": None, "sets": [], "lean": None, "world": {}, "reply": REQUIRED}
LINE = {"id": REQUIRED, "speaker": REQUIRED, "text": REQUIRED, "when": None}
VARIANT = {"when": REQUIRED, "items": REQUIRED}
JOURNAL_NOTE = {"text": REQUIRED, "when": None}

DUNGEON = {"id": REQUIRED, "title": REQUIRED, "subtitle": REQUIRED, "zone_id": REQUIRED, "opens_week": REQUIRED, "story_quests": REQUIRED,
           "npc_id": REQUIRED, "hook": REQUIRED, "replay": REQUIRED, "solo": REQUIRED, "group": REQUIRED, "honor": REQUIRED,
           "rooms": REQUIRED, "bosses": REQUIRED, "echoes": REQUIRED, "secrets": REQUIRED}
ROOM = {"id": REQUIRED, "name": REQUIRED, "play": REQUIRED, "foe_id": None, "when": None, "dialogue": REQUIRED}
BOSS = {"id": REQUIRED, "name": REQUIRED, "quest_name": None, "who": REQUIRED, "wants": REQUIRED, "tell": REQUIRED, "when": None,
        "enter": REQUIRED, "half": REQUIRED, "end": REQUIRED}
SECRET = {"room_id": REQUIRED, "word": REQUIRED, "text": REQUIRED, "when": None}

MISSION = {"id": REQUIRED, "title": REQUIRED, "kind": REQUIRED, "zone_id": REQUIRED, "npc_id": REQUIRED, "weeks": REQUIRED,
           "min_level": 1, "party": 1, "count": 1, "after": None, "when": None, "foe_id": None, "objective": REQUIRED,
           "reward_items": REQUIRED, "offer": REQUIRED, "twist": REQUIRED, "answers": REQUIRED, "done": REQUIRED}
MEETING = {"id": REQUIRED, "places": REQUIRED, "weeks": [1, WEEKS], "when": None, "twist": REQUIRED, "answers": REQUIRED}
ANSWER = {"id": REQUIRED, "label": REQUIRED, "reply": REQUIRED, "again": []}
RUIN = {"id": REQUIRED, "zone_id": REQUIRED, "name": REQUIRED, "day": None, "by": REQUIRED, "stele": REQUIRED, "heart": REQUIRED,
        "told": REQUIRED, "sense": []}
TITAN = {"id": REQUIRED, "name": REQUIRED, "order": REQUIRED, "zone_id": None, "npc_id": REQUIRED, "crew": [], "seen": None,
         "visit": REQUIRED, "unveil": REQUIRED, "people": REQUIRED, "word": REQUIRED, "far": REQUIRED, "gait": REQUIRED,
         "custom": REQUIRED, "market": REQUIRED, "home": REQUIRED, "ferry": None, "secret": REQUIRED, "walk": REQUIRED}
# Une marche peut réécrire, tant qu'elle dure, ce que la fiche dit de la ville.
WALK = {"kind": REQUIRED, "text": REQUIRED, "weeks": [1, WEEKS], "when": None} | dict.fromkeys(("far", "gait", "custom", "market", "home", "ferry"))
CROSSING = {"id": REQUIRED, "titans": REQUIRED, "meet": REQUIRED, "stop": None, "call": REQUIRED, "honor": REQUIRED, "scenes": REQUIRED}
SCENE = {"id": REQUIRED, "weeks": REQUIRED, "when": None, "at": None, "dialogue": REQUIRED}

NESTED = {"steps": STEP, "options": OPTION, "dialogue": LINE, "reply": LINE, "reward_variants": VARIANT,
          "summary_after": JOURNAL_NOTE, "rooms": ROOM, "bosses": BOSS, "enter": LINE, "half": LINE, "end": LINE,
          "secrets": SECRET, "offer": LINE, "answers": ANSWER, "again": LINE, "done": LINE,
          "told": LINE, "sense": LINE, "walk": WALK, "scenes": SCENE}


class StoryError(ValueError):
    """Donnée invalide ou commande refusée. L'état du joueur n'a pas changé."""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def records(raw, label):
    rows = raw["records"]
    out = {row["id"]: row for row in rows}
    if raw.get("schema_version") != 1 or len(out) != len(rows):
        raise StoryError(f"{label} : version inconnue ou identifiant en double")
    return out


def table(name):
    return records(read(DATA / f"{name}.json"), name)


def fill(row, shape, where):
    """Rétablit les valeurs par défaut et refuse les clés inconnues ou manquantes, à tous les étages."""
    unknown = set(row) - set(shape)
    if unknown:
        raise StoryError(f"{where} : clé inconnue {sorted(unknown)}")
    out = {}
    for key, default in shape.items():
        if key not in row and default is REQUIRED:
            raise StoryError(f"{where} : {key} manquant")
        value = row[key] if key in row else default.copy() if isinstance(default, (list, dict)) else default
        if key in NESTED:
            value = [fill(x, NESTED[key], f'{where}.{x.get("id", key)}') for x in value]
        out[key] = value
    return out


def strip(row, shape):
    """Inverse de `fill` : retire ce qui vaut la valeur par défaut."""
    kept = {k: row[k] for k, default in shape.items() if k in row and (default is REQUIRED or row[k] != default)}
    return {k: [strip(x, NESTED[k]) for x in v] if k in NESTED else v for k, v in kept.items()}


def fill_script(row):
    return fill(row, SCRIPT, row.get("id", "script sans identifiant"))


def strip_script(script):
    return strip(script, SCRIPT)


def load_rows(name, shape):
    """Table dont les lignes suivent une forme : dungeon_stories, missions, meetings, ruins, titans, crossings."""
    return {i: fill(row, shape, i) for i, row in table(name).items()}


def load_scripts(folder=SCRIPTS):
    out = {}
    for path in sorted(Path(folder).glob("*.json")):
        for quest_id, row in records(read(path), path.name).items():
            if quest_id in out:
                raise StoryError(f"{quest_id} : présent dans deux chapitres")
            if row.get("chapter") != path.stem:
                raise StoryError(f"{quest_id} : chapitre différent du fichier {path.name}")
            out[quest_id] = fill_script(row)
    return out


def dumps(value, width=150):
    """JSON stable : une réplique par ligne, pour relire et comparer facilement."""
    def flat(x):
        return json.dumps(x, ensure_ascii=False, allow_nan=False)

    def simple(x):
        if isinstance(x, dict):
            return all(not isinstance(v, (dict, list)) or simple(v) for v in x.values()) and "steps" not in x
        if isinstance(x, list):
            return all(not isinstance(v, dict) for v in x)
        return True

    def leaf(x):
        return isinstance(x, dict) and "speaker" in x and "text" in x

    def write(x, pad):
        inner = pad + "  "
        if not isinstance(x, (dict, list)) or not x:
            return flat(x)
        if leaf(x) or (simple(x) and len(pad) + len(flat(x)) <= width):
            return flat(x)
        if isinstance(x, dict):
            body = [f"{inner}{flat(k)}: {write(v, inner)}" for k, v in x.items()]
            return "{\n" + ",\n".join(body) + f"\n{pad}}}"
        return "[\n" + ",\n".join(inner + write(v, inner) for v in x) + f"\n{pad}]"
    return write(value, "") + "\n"
