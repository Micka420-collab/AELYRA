"""La nuit sur la carte : chaque meute a un chemin que toutes ses bêtes peuvent suivre, loin de qui ne cherche pas le danger.

Le générateur se prouve lui-même pendant qu'il tient la carte en mémoire. Ici, on ne lit que ce qu'il livre, avec les règles de la
nuit écrites en Python : une faute de l'un ne se cache pas derrière l'autre.

    python -m unittest tests.world.test_night
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.world.engine import LIMIT, TABLES, Raw, changed, groups, numbers, run
from tools.night.rules import DAY, Loop, Night
from tools.world import build

FINGERPRINT = "83d605addfae5530"   # les meutes de la graine 813 ; à changer avec CARTE.md quand leurs chemins changent
NIGHT, LAW = Night(TABLES["night"]), TABLES["night"]["map"]
FOES = {row["id"]: row for row in TABLES["combat"]["records"]}
HALF = 2016


class Near:
    """Des points rangés par carreau, pour ne mesurer que ceux d'à côté."""

    def __init__(self, points, cell=40):
        self.cell, self.cells = cell, defaultdict(list)
        for p in points:
            self.cells[int(p[0] // cell), int(p[1] // cell)].append(p)

    def distance(self, x, y):
        """Jusqu'au plus proche, ou `cell` s'il est plus loin que cela."""
        i, j = int(x // self.cell), int(y // self.cell)
        around = (p for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1) for p in self.cells.get((a, b), ()))
        return min((math.hypot(p[0] - x, p[1] - y) for p in around), default=self.cell)


class DeliveredTest(unittest.TestCase):
    """Ce que le serveur et le moteur de jeu reçoivent pour la graine 813."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        out = Path(cls.folder.name)
        done = run(TABLES, "--quiet", "--out", out, "--step", "64", "--nuit-trace", "60", limit=6 * LIMIT)
        if done.returncode:
            raise AssertionError(done.stderr)
        cls.lines = done.stdout.splitlines()
        cls.world = json.loads((out / "world.json").read_text("utf-8"))
        cls.walk, cls.zone_of = (out / "walk.r8").read_bytes(), (out / "zones.r8").read_bytes()
        cls.packs = cls.world["night"]["packs"]
        cls.loops = {p["id"]: Loop(p["loop"]) for p in cls.packs}
        cls.zones = {z["id"]: z for z in cls.world["zones"]}
        cls.index = {z["id"]: i for i, z in enumerate(cls.world["zones"])}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def senses(self, zone):
        """Jusqu'où la pire bête de cette zone flaire et poursuit, la nuit la plus dure qu'on y connaisse."""
        row = NIGHT.zones[zone]
        foes = [FOES[name] for name in row["pack"]]
        return max(NIGHT.sight(f["aggro_m"], f["leash_m"], row.get("most", 3)) for f in foes), max(f["leash_m"] for f in foes)

    def steps(self, metres):
        """Le chemin de chaque meute, d'un pas régulier."""
        for p in self.packs:
            loop = self.loops[p["id"]]
            for k in range(int(loop.length / metres)):
                yield p, loop.at(k * metres)

    def test_fingerprint_is_written_down(self):
        self.assertEqual(self.world["night"]["fingerprint"], FINGERPRINT)
        self.assertIn(FINGERPRINT, (build.ROOT / "docs/production/CARTE.md").read_text("utf-8"))

    def test_every_wild_zone_has_its_packs(self):
        count = defaultdict(int)
        for p in self.packs:
            count[p["zone"]] += 1
        wild = {z for z, row in NIGHT.zones.items() if row["pack"] and z in self.zones}
        self.assertEqual(set(count), wild)
        for z in wild:
            wished = max(LAW["least"], round(LAW["packs_km2"] * self.zones[z]["walkable_m2"] / 1e6))
            with self.subTest(zone=z):
                self.assertNotEqual(self.zones[z]["risk"], "safe")
                self.assertGreaterEqual(count[z], max(LAW["least"], wished - 1))
                self.assertLessEqual(count[z], wished)

    def test_packs_are_well_formed(self):
        self.assertEqual(len({p["id"] for p in self.packs}), len(self.packs))
        places = {a["id"]: a["zone"] for a in self.world["subareas"]}
        for p in self.packs:
            with self.subTest(meute=p["id"]):
                low, high = self.zones[p["zone"]]["levels"]
                self.assertTrue(low <= p["level"] <= high)
                self.assertEqual(places[p["beside"]], p["zone"])
                self.assertTrue(LAW["loop_m"][0] <= self.loops[p["id"]].length <= LAW["loop_m"][1])
                self.assertAlmostEqual(p["length"], self.loops[p["id"]].length, delta=0.06)
                self.assertTrue(8 <= len(p["loop"]) <= 512)     # 512 : ce qu'un camp du serveur accepte
                self.assertEqual(len(self.loops[p["id"]].points), len(p["loop"]), "deux points confondus")

    def test_engine_and_python_see_the_same_beasts(self):
        """Qui est dehors, et où : le générateur, qui répond à la page, et la version Python tombent sur les mêmes bêtes."""
        said = {}
        for line in self.lines:
            words = line.split()
            if len(words) == 9:
                said[int(words[0]), words[1], int(words[2])] = [int(words[3]), *map(float, words[4:])]
        expected, asked = {}, [(20000 + i) * DAY + 1_230_000 + i * 7919 % 540 * 1000 for i in range(60)]
        for t in asked:
            night = NIGHT.night_of(t)
            for zone in NIGHT.zones:
                moons, keys = NIGHT.prowling(zone, t), [p["id"] for p in self.packs if p["zone"] == zone]
                for key, rank in zip(keys, NIGHT.ranks(813, night, keys)):
                    if NIGHT.out(moons, rank, len(keys)):
                        way = NIGHT.way(813, night, key, self.loops[key].length)
                        for den in range(NIGHT.levels[moons]["beasts"]):
                            expected[t, key, den] = [moons, *NIGHT.station(self.loops[key], way, (t - NIGHT.nightfall(night)) / 1000, den)]
        self.assertGreater(len(expected), 3000)
        self.assertEqual(set(said), set(expected))
        self.assertLess(max(abs(a - b) for key, row in expected.items() for a, b in zip(row, said[key])), 2e-6)

    def test_every_beast_walks_on_solid_ground(self):
        """La file entière, dans les deux sens : chaque bête reste dans sa zone, là où l'on marche."""
        wrong = []
        for p in self.packs:
            loop, dry = self.loops[p["id"]], 3 if self.zones[p["zone"]]["tidal"] else 1   # sec à marée haute, ou estran là où toute la zone en est un
            for turn in (1, -1):
                for k in range(int(loop.length)):
                    for den in range(NIGHT.levels[3]["beasts"]):
                        x, y, *_ = NIGHT.station(loop, (k, turn), 0, den)
                        u, v = (x + HALF) / 4, (y + HALF) / 4
                        i, j = int(u), int(v)
                        # La grille a des cases de quatre mètres : on pèse les quatre nœuds autour de la bête.
                        firm = sum((u - i if a else i + 1 - u) * (v - j if b else j + 1 - v) for a in (0, 1) for b in (0, 1) if self.walk[(j + b) * 1009 + i + a] & dry)
                        home = self.zone_of[round(v / 2) * 505 + round(u / 2)]
                        if firm < 0.5 or home != self.index[p["zone"]]:
                            wrong.append((p["id"], round(x), round(y), round(firm, 2), home))
        self.assertEqual(wrong[:5], [])

    def test_nobody_is_smelled_where_people_wait(self):
        """Sur une grande route, devant un portail, à un seuil ou dans une halte, aucune meute ne sent personne."""
        roads = [(path["pts"][i], path["pts"][i + 1], path["width"] / 2) for path in self.world["paths"] if path["main"] for i in range(0, len(path["pts"]), 3)]
        rests = [(*arch[side][:2], 0) for arch in self.world["arches"] for side in "ab"]
        rests += [(*gate[side][:2], 0) for gate in self.world["gates"] for side in ("outside", "inside")]
        rests += [(*door["p"][:2], 0) for door in self.world["doors"]]
        for what, points in (("route", roads), ("halte", rests)):
            near = Near(points)
            for p, (x, y, *_) in self.steps(2):
                # Deux points d'une route se suivent à quatre mètres : le milieu est au plus à deux mètres de l'un d'eux.
                left = near.distance(x, y) - 2 - NIGHT.breadth() - self.senses(p["zone"])[0] + (2 if what == "halte" else 0)
                self.assertGreater(left, -1.0, (what, p["id"], round(x), round(y)))

    def test_safe_zones_are_out_of_reach(self):
        """Une bête partie derrière quelqu'un renonce au bout de sa laisse : la zone sûre la plus proche est toujours plus loin."""
        calm = {self.index[z["id"]] for z in self.world["zones"] if z["risk"] == "safe"}
        near = Near([(k % 505 * 8 - HALF, k // 505 * 8 - HALF) for k, z in enumerate(self.zone_of) if z in calm], 64)
        for p, (x, y, *_) in self.steps(4):
            self.assertGreater(near.distance(x, y), self.senses(p["zone"])[1], (p["id"], round(x), round(y)))

    def test_packs_leave_the_camps_alone(self):
        """Aucune bête de meute ne passe parmi celles du jour : on sait toujours laquelle des deux on réveille."""
        near = Near([beast[1:3] for camp in self.world["camps"] for beast in camp["beasts"]])
        for p, (x, y, *_) in self.steps(2):
            self.assertGreater(near.distance(x, y), LAW["camp_gap_m"], (p["id"], round(x), round(y)))


class PreviewTest(unittest.TestCase):
    def test_what_the_page_computes_alone(self):
        """L'heure, le flair, les yeux et le point de vue de l'aperçu : des calculs sans image, essayés dans node."""
        if not shutil.which("node"):
            self.assertFalse(os.environ.get("CI"), "node doit être là sur les machines de contrôle")
            self.skipTest("node absent")
        done = subprocess.run(["node", str(build.ROOT / "tests/world/watch.mjs")], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class RefusalTest(unittest.TestCase):
    """Une table de nuit fausse est refusée avant de bâtir l'île, et le refus dit où regarder."""

    def refused(self, cases):
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            for (what, _, words), done in zip(cases, pool.map(lambda case: run(case[1], "--tables", "--quiet"), cases)):
                with self.subTest(faute=what):
                    self.assertEqual((done.returncode, [w for w in words if w not in done.stderr]), (2, []), done.stderr or "accepté")

    def test_absurd_numbers(self):
        spots = list(numbers(LAW, "night.map"))
        self.assertGreater(len(spots), 6)
        self.refused([(f"{path} = {value}", changed(path, value), ("night", "map")) for path in spots for value in (1e300, -1e300, Raw("1e999"), None, "7")])

    def test_misspelt_and_missing_keys(self):
        cases = []
        for path in groups(LAW, "night.map"):
            tables = {**TABLES, "night": copy.deepcopy(TABLES["night"])}
            tables["night"]["map"]["faute_de_frappe"] = 1
            cases.append((path, tables, ("night.json", "faute_de_frappe")))
        for key in LAW:
            if key != "text":
                cases.append((f"sans {key}", changed(f"night.map.{key}", KeyError), ("night.json", key)))
        self.refused(cases)

    def test_what_makes_no_sense(self):
        pack = TABLES["night"]["zones"][0]["pack"]
        calm = [*TABLES["night"]["zones"], {"zone_id": "orea_quay", "pack": pack}]
        self.refused([
            ("la graine d'une autre carte", changed("night.world_seed", 814), ("night.json", "world_seed")),
            ("longueur à l'envers", changed("night.map.loop_m", [560, 220]), ("night.json", "loop_m")),
            ("un seul nombre", changed("night.map.loop_m", [220]), ("night.json", "loop_m")),
            ("espèce inconnue", changed("night.zones.0.pack", ["ash_mawl", *pack[1:]]), ("night.json", TABLES["night"]["zones"][0]["zone_id"], "ash_mawl")),
            ("meute dans une ville", changed("night.zones", calm), ("night.json", "orea_quay", "sûre")),
            ("plus de nuit du tout", {k: v for k, v in TABLES.items() if k != "night"}, ("night",)),
        ])

    def test_an_island_that_cannot_hold_its_packs(self):
        """Une table juste, mais une île trop petite pour elle : la preuve le dit, et la carte est refusée."""
        done = run(changed("night.map.least", 20), "--quiet", limit=6 * LIMIT)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("night_everywhere", done.stderr)


if __name__ == "__main__":
    unittest.main()
