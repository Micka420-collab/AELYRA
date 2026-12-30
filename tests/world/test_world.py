"""La carte : ses tables passent toutes les preuves, et une table fausse est refusée tout de suite, en disant laquelle.

    python -m unittest discover -s tests/world -t .
    AELYRA_WORLD=/chemin/aelyra-world python -m unittest …    avec un générateur déjà compilé, par exemple sous contrôle mémoire
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from tools.world import build
from tools.world.ronde import Ronde, compare

LIMIT = float(os.environ.get("AELYRA_WORLD_LIMIT", "20"))   # secondes : au-delà, c'est une boucle sans fin
TABLES = build.tables()
scratch = engine = None


def setUpModule():
    global scratch, engine
    scratch = tempfile.TemporaryDirectory()
    engine = Path(os.environ["AELYRA_WORLD"]) if os.environ.get("AELYRA_WORLD") else Path(scratch.name) / "aelyra-world"
    if not engine.exists():
        build.native(engine)


def tearDownModule():
    scratch.cleanup()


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


def run(tables, *options, name="tables.json"):
    path = Path(scratch.name) / name
    path.write_text(dump(tables), "utf-8")
    try:
        return subprocess.run([engine, path, *options], capture_output=True, text=True, timeout=LIMIT)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"le générateur tourne encore après {LIMIT:g} s") from None
    finally:
        path.unlink()


def changed(path, value):
    """Une copie des tables où un seul champ change. `path` : « cities.cities.0.homes.gap_m »."""
    first, *rest = path.split(".")
    tables = {**TABLES, first: copy.deepcopy(TABLES[first])}
    node, keys = tables, [first, *rest]
    for key in keys[:-1]:
        node = node[int(key)] if isinstance(node, list) else node[key]
    key = int(keys[-1]) if isinstance(node, list) else keys[-1]
    if value is KeyError:
        del node[key]
    else:
        assert isinstance(node, list) or key in node, path
        node[key] = value
    return tables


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


class ShippedTest(unittest.TestCase):
    def test_every_proof_passes(self):
        done = run(TABLES, "--titans")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")
        self.assertEqual({line.split()[0] for line in done.stdout.splitlines()}, {"ok"})

    def test_engine_and_reference_agree(self):
        """La même Ronde écrite deux fois, en C++ et en Python : mêmes places au millimètre près."""
        rows, place, turn, pace = compare(Ronde.load(), run(TABLES, "--ronde-trace", "400").stdout)
        self.assertEqual(rows, 1600)
        self.assertLess(place, 0.001)
        self.assertLess(max(turn, pace), 1e-6)


class RefusalTest(unittest.TestCase):
    def refused(self, tables, *words):
        done = run(tables, "--titans", "--quiet")
        self.assertEqual(done.returncode, 2, done.stderr or "accepté")
        for word in words:
            self.assertIn(word, done.stderr)

    def test_steps_that_would_loop_forever(self):
        for i, city in enumerate(c["id"] for c in TABLES["cities"]["cities"]):
            for field, values in {"lamp_step_m": (0, -5, 1e-9, Raw("1e999"), None, "22"), "homes.gap_m": (-50, -8, Raw("1e999")), "homes.setback_m": (-1000, -30, Raw("-1e999")),
                                  "homes.width_m": ([0, 0], [-9, -6], [11, 8], [8]), "homes.depth_m": ([0, 0], [9, 7]), "homes.floors": ([0, 0], [3, 1], [1, 90])}.items():
                for value in values:
                    with self.subTest(city=city, field=field, value=value):
                        self.refused(changed(f"cities.cities.{i}.{field}", value), city if not isinstance(value, Raw) else "cities", field.split(".")[-1])

    def test_missing_step(self):
        self.refused(changed("cities.cities.0.lamp_step_m", KeyError), TABLES["cities"]["cities"][0]["id"], "lamp_step_m")

    def test_city_listed_twice(self):
        cities = TABLES["cities"]["cities"]
        for i, city in enumerate(cities):
            with self.subTest(city=city["id"]):
                self.refused(changed("cities.cities", [*cities, city]), city["id"], "double")
                self.refused(changed("cities.cities", cities[:i] + cities[i + 1:]), city["id"])
        self.refused(changed("cities.cities.0.id", "city_unknown"), "city_unknown")
        self.refused(changed("cities.cities.0.zone", cities[1]["zone"]), cities[0]["id"])

    def test_plots_belong_to_one_place(self):
        plots = TABLES["cities"]["cities"][0]["plots"]
        self.refused(changed("cities.cities.0.plots", [*plots, plots[0]]), plots[0]["id"])
        self.refused(changed("cities.cities.0.plots", plots[1:]), plots[0]["id"])

    def test_titan_listed_twice(self):
        walkers = TABLES["ronde"]["walkers"]
        self.refused(changed("ronde.walkers", [*walkers, walkers[0]]), "ronde.json")
        # Deux Titans sur la même piste et dans le même quart se marcheraient dessus.
        twin = {**copy.deepcopy(walkers[0]), "id": "titan_twin", "city": "city_twin"}
        self.refused(changed("ronde.walkers", [*walkers, twin]), "titan_twin")

    def test_infinity_is_never_a_number(self):
        for path in ("ronde.clock.lap_min", "cities.cities.0.outline.power", "land.fracture.r_m", "recipe.seed", "recipe.anatomy.spine.0.0", "plots.records.0.width_m"):
            with self.subTest(path=path):
                self.refused(changed(path, Raw("-1e999")), path.split(".")[0])

    def test_no_value_hangs_or_crashes(self):
        """Tirés au sort, toujours les mêmes : des nombres remplacés un par un. Accepté ou refusé, mais jamais bloqué ni planté."""
        dice = random.Random(813)
        spots = [p for table in ("ronde", "cities", "land") for p in numbers(TABLES[table], table)]
        cases = [(dice.choice(spots), dice.choice((0, -1, -1e6, 1e6, 1e-9, 0.5, Raw("1e999"), Raw("-0"), 1e300))) for _ in range(int(os.environ.get("AELYRA_WORLD_CASES", "160")))]

        def attempt(job):
            i, (path, value) = job
            try:
                done = run(changed(path, value), "--titans", "--quiet", name=f"case{i}.json")
            except AssertionError as slow:
                return f"{path} = {value} : {slow}"
            return "" if done.returncode in (0, 1, 2) and (done.returncode == 0) == (not done.stderr) else f"{path} = {value} : code {done.returncode}, {done.stderr[-200:]}"
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            self.assertEqual([line for line in pool.map(attempt, enumerate(cases)) if line], [])


if __name__ == "__main__":
    unittest.main()
