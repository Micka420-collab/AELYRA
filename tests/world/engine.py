"""Le générateur de carte, compilé une fois pour tous les essais, et de quoi lui donner des tables changées.

AELYRA_WORLD         un générateur déjà compilé, par exemple sous contrôle mémoire
AELYRA_WORLD_LIMIT   secondes laissées à une lecture de tables ; une île entière a droit à six fois plus
AELYRA_WORLD_CASES   nombre de tables fausses tirées au sort
"""
import copy
import functools
import itertools
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

from tools.world import build

LIMIT = float(os.environ.get("AELYRA_WORLD_LIMIT", "20"))   # au-delà, c'est une boucle sans fin
CASES = int(os.environ.get("AELYRA_WORLD_CASES", "160"))
MEMORY = 3 << 30   # octets : une table fausse ne doit pas non plus vider la mémoire de la machine
TABLES = build.tables()
scratch = tempfile.TemporaryDirectory()
serial = itertools.count()


@functools.lru_cache(None)
def engine() -> Path:
    if os.environ.get("AELYRA_WORLD"):
        return Path(os.environ["AELYRA_WORLD"])
    target = Path(scratch.name) / "aelyra-world"
    build.native(target)
    return target


class Raw(str):
    """Un nombre écrit tel quel dans le fichier : « 1e999 » est du JSON valide, que Python refuse d'écrire."""


def dump(tables) -> str:
    """Le texte JSON des tables, avec les nombres bruts à leur place."""
    raw = []

    def mark(value):
        if isinstance(value, Raw):
            raw.append(str(value))
            return f"@brut{len(raw) - 1}@"
        if isinstance(value, dict):
            return {k: mark(v) for k, v in value.items()}
        if isinstance(value, list):
            return [mark(v) for v in value]
        return value
    text = json.dumps(mark(tables), ensure_ascii=False)
    for i, value in enumerate(raw):
        text = text.replace(f'"@brut{i}@"', value)
    return text


def run(tables, *options, limit=LIMIT):
    path = Path(scratch.name) / f"tables{next(serial)}.json"
    path.write_text(dump(tables), "utf-8")
    # Le contrôle mémoire réserve des téraoctets d'adresses : la borne ne vaut que pour le générateur ordinaire.
    bound = None if os.environ.get("AELYRA_WORLD") else lambda: resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    try:
        return subprocess.run([engine(), path, *options], capture_output=True, text=True, timeout=limit, preexec_fn=bound)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"le générateur tourne encore après {limit:g} s") from None
    finally:
        path.unlink()


def follow(tables, path):
    """Le conteneur et la clé d'un champ. `path` : « cities.cities.0.homes.gap_m »."""
    *keys, last = path.split(".")
    node = tables
    for key in keys:
        node = node[int(key)] if isinstance(node, list) else node[key]
    return node, int(last) if isinstance(node, list) else last


def changed(path, value):
    """Une copie des tables où un seul champ change. KeyError le retire."""
    first = path.split(".")[0]
    tables = {**TABLES, first: copy.deepcopy(TABLES[first])}
    node, key = follow(tables, path)
    if value is KeyError:
        del node[key]
    else:
        assert isinstance(node, list) or key in node, path
        node[key] = value
    return tables


def family(path):
    """« recipe.zones.3.at.0 » et « recipe.zones.5.at.1 » se lisent de la même façon : « recipe.zones.*.at.* »."""
    return ".".join("*" if key.isdigit() else key for key in path.split("."))


def groups(value, path):
    """Le chemin de chaque objet d'une table, elle comprise."""
    if isinstance(value, dict):
        yield path
        for key, child in value.items():
            yield from groups(child, f"{path}.{key}")
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from groups(child, f"{path}.{i}")


def numbers(value, path):
    """Le chemin de chaque nombre d'une table."""
    if isinstance(value, dict):
        for key, child in value.items():
            yield from numbers(child, f"{path}.{key}")
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from numbers(child, f"{path}.{i}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield path
