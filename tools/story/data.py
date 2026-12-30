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
    """Rétablit les valeurs par défaut et refuse les clés inconnues ou manquantes."""
    unknown = set(row) - set(shape)
    if unknown:
        raise StoryError(f"{where} : clé inconnue {sorted(unknown)}")
    out = {}
    for key, default in shape.items():
        if key in row:
            out[key] = row[key]
        elif default is REQUIRED:
            raise StoryError(f"{where} : {key} manquant")
        else:
            out[key] = default.copy() if isinstance(default, (list, dict)) else default
    return out


def strip(row, shape):
    """Inverse de `fill` : retire ce qui vaut la valeur par défaut."""
    return {k: row[k] for k, d in shape.items() if k in row and (d is REQUIRED or row[k] != d)}


def fill_script(row):
    where = row.get("id", "script sans identifiant")
    script = fill(row, SCRIPT, where)
    script["reward_variants"] = [fill(v, VARIANT, where) for v in script["reward_variants"]]
    script["summary_after"] = [fill(n, JOURNAL_NOTE, where) for n in script["summary_after"]]
    steps = []
    for raw in script["steps"]:
        at = f'{where}.{raw.get("id", "?")}'
        step = fill(raw, STEP, at)
        step["dialogue"] = [fill(x, LINE, at) for x in step["dialogue"]]
        step["options"] = [fill(o, OPTION, at) for o in step["options"]]
        for option in step["options"]:
            option["reply"] = [fill(x, LINE, at) for x in option["reply"]]
        steps.append(step)
    script["steps"] = steps
    return script


def strip_script(script):
    out = strip(script, SCRIPT)
    if script["summary_after"]:
        out["summary_after"] = [strip(n, JOURNAL_NOTE) for n in script["summary_after"]]
    out["steps"] = []
    for step in script["steps"]:
        slim = strip(step, STEP)
        if slim.get("dialogue"):
            slim["dialogue"] = [strip(x, LINE) for x in step["dialogue"]]
        if slim.get("options"):
            slim["options"] = [dict(strip(o, OPTION), reply=[strip(x, LINE) for x in o["reply"]])
                               for o in step["options"]]
        out["steps"].append(slim)
    return out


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
