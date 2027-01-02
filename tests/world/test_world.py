"""La carte : ses tables passent toutes les preuves, et une table fausse est refusée tout de suite, en disant laquelle.

    python -m unittest discover -s tests/world -t .
    AELYRA_WORLD=/chemin/aelyra-world python -m unittest …    avec un générateur déjà compilé, par exemple sous contrôle mémoire
"""
from concurrent.futures import ThreadPoolExecutor
import copy
import os
import random
import unittest

from tests.world.engine import CASES, TABLES, Raw, changed, family, follow, groups, numbers, run
from tools.world import draw_order, headers
from tools.world.ronde import Ronde, compare

# Les tables que le générateur est seul à écrire le monde avec. Les autres viennent d'un autre fil : il n'en lit que quelques champs.
OWN = ("recipe", "population", "finds", "names", "flora", "biomes", "mannequins", "ronde", "cities", "land", "upper_city")
# Les seuls nombres de ces tables qu'il ne lit pas : ils servent au serveur de zone et à l'éclairage.
NOT_READ = {"ronde.rules.boarding_blocked_after_pvp_s", "land.fracture.mist_m", *(f"{table}.schema_version" for table in OWN if table != "upper_city")}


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
        cases = [(dice.choice(spots), dice.choice((0, -1, -1e6, 1e6, 1e-9, 0.5, Raw("1e999"), Raw("-0"), 1e300))) for _ in range(CASES)]

        def attempt(job):
            path, value = job
            try:
                done = run(changed(path, value), "--titans", "--quiet")
            except AssertionError as slow:
                return f"{path} = {value} : {slow}"
            return "" if done.returncode in (0, 1, 2) and (done.returncode == 0) == (not done.stderr) else f"{path} = {value} : code {done.returncode}, {done.stderr[-200:]}"
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            self.assertEqual([line for line in pool.map(attempt, cases) if line], [])


class StrictTest(unittest.TestCase):
    """Ce que le générateur ne connaît pas, ou ne peut pas croire, est refusé et nommé, dans n'importe quelle table de la carte."""

    def answers(self, cases):
        """Chaque table changée, lue sans rien bâtir."""
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            return dict(zip(cases, pool.map(lambda job: run(job(), "--tables", "--quiet"), cases.values())))

    def test_shipped_tables_are_read(self):
        done = run(TABLES, "--tables")
        self.assertEqual((done.returncode, done.stderr, done.stdout), (0, "", ""))

    def test_absurd_numbers_everywhere(self):
        """Une île à 1e300 mètres disparaissait sans un mot : tout nombre lu a maintenant ses bornes."""
        one = {}
        for table in OWN:
            for path in numbers(TABLES[table], table):
                one.setdefault(family(path), path)
        self.assertGreater(len(one), 250)
        self.assertEqual(NOT_READ - set(one), set())
        for value in (1e300, -1e300):
            done = self.answers({name: (lambda path=path: changed(path, value)) for name, path in one.items()})
            self.assertEqual(sorted({name for name, r in done.items() if r.returncode != 2} ^ NOT_READ), [])
            self.assertEqual([name for name, r in done.items() if r.returncode == 2 and not r.stderr.startswith("recette refusée") and ".json" not in r.stderr], [])

    def test_misspelt_key_at_every_level(self):
        one = {}
        for table in OWN:
            for path in groups(TABLES[table], table):
                one.setdefault(family(path), path)

        def misspelt(path):
            table = path.split(".")[0]
            tables = {**TABLES, table: copy.deepcopy(TABLES[table])}
            node, key = follow({"all": tables}, "all." + path)
            node[key]["faute_de_frappe"] = 1
            return tables
        done = self.answers({name: (lambda path=path: misspelt(path)) for name, path in one.items()})
        self.assertGreater(len(done), 120)
        self.assertEqual([(name, r.returncode, r.stderr) for name, r in done.items() if r.returncode != 2 or "faute_de_frappe" not in r.stderr], [])

    def test_herds_that_cannot_exist(self):
        """Un troupeau « de huit à trois » prenait la valeur basse, un de mille milliards vidait la mémoire."""
        path = next(p for p in numbers(TABLES["population"], "population") if ".herd_size." in p).rsplit(".", 1)[0]
        for size in ([8, 3], [1, 1e12], [0, 2], [-4, 4], [2], [2.5, 4], "deux", None):
            with self.subTest(size=size):
                done = run(changed(path, size), "--tables", "--quiet")
                self.assertEqual(done.returncode, 2, "accepté")
                self.assertIn("herd_size", done.stderr)

    def test_random_faults_in_every_table(self):
        """Les tables des autres fils aussi : accepté ou refusé, jamais bloqué ni planté."""
        dice = random.Random(1813)
        spots = [p for table in TABLES for p in numbers(TABLES[table], table)]
        picks = [(dice.choice(spots), dice.choice((0, -1, -1e6, 1e6, 1e-9, 0.5, Raw("1e999"), Raw("-0"), 1e300, None, "7", [], {}))) for _ in range(CASES * 2)]
        done = self.answers({f"{i} {path} = {value}": (lambda path=path, value=value: changed(path, value)) for i, (path, value) in enumerate(picks)})
        self.assertEqual([(name, r.returncode, r.stderr[-200:]) for name, r in done.items() if r.returncode not in (0, 2) or (r.returncode == 0) != (not r.stderr)], [])


class SourceTest(unittest.TestCase):
    def test_one_draw_per_statement(self):
        self.assertEqual(draw_order.main(), 0)

    def test_standard_headers_are_included(self):
        """Avec le clang++ de la CI, hull.cpp ne se compilait pas : std::sort venait d'ailleurs, par chance."""
        self.assertEqual(headers.check(headers.ROOT / "native" / "world"), [])


if __name__ == "__main__":
    unittest.main()
