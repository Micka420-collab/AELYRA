"""La scène de l'image : la tête d'Oréa, la ville haute et le Pont coupé. Une faute de frappe y est refusée au lieu d'effacer une
rue, et ce que le générateur livre au moteur de jeu tient debout : une peau fermée, un sol sous elle, une vue dégagée.

    python -m unittest tests.world.test_scene
"""
from array import array
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import math
from pathlib import Path
import random
import re
import tempfile
import unittest

from tests.world.engine import CASES, LIMIT, TABLES, Raw, changed, follow, numbers, run
from tests.world.test_night import FINGERPRINT as NIGHT
from tools.world import build

FULL = 6 * LIMIT          # une île entière, pas seulement ses tables
FINGERPRINT = "baadc1720a60d36d", "50e8c3aabfa3fc93"   # l'île et les terres de la graine 813 ; à changer avec CARTE.md quand la carte change


def renamed(path, key):
    """La même table, avec une clé mal écrite."""
    tables = changed(path, None)
    node, old = follow(tables, path)
    node[key] = follow(TABLES, path)[0][old]
    del node[old]
    return tables


def added(path, value):
    """La même table, avec une ligne de plus au bout d'une liste ou une clé de plus."""
    tables = changed(path, copy.deepcopy(follow(TABLES, path)[0][follow(TABLES, path)[1]]))
    node, key = follow(tables, path)
    node[key].update(value) if isinstance(node[key], dict) else node[key].append(value)
    return tables


def spot(table, key, name):
    """Le rang d'une ligne d'après son nom : les essais restent justes quand une table grandit."""
    return next(i for i, row in enumerate(table) if row[key] == name)


QUARTERS = TABLES["upper_city"]["quarters"]
QUARTER = {q["id"]: f"upper_city.quarters.{i}" for i, q in enumerate(QUARTERS)}
ARCH = f"recipe.arches.{spot(TABLES['recipe']['arches'], 'id', 'arch_bridge')}"
VISTA = "recipe.vistas.0"
STREAM = f"recipe.rim.streams.{spot(TABLES['recipe']['rim']['streams'], 'id', 'fall_hall')}"

# Chaque faute, et ce que le refus doit nommer.
TYPOS = {
    "rue : chemin mal écrit": (lambda: changed(QUARTER["bell_crown"] + ".streets.0.path", "path_crest_walc"), "bell_crown", "path_crest_walc"),
    "rue du port : chemin mal écrit": (lambda: changed(QUARTER["lantern_harbour"] + ".streets.0.path", "path_banner_terrace_lantern_prt"), "lantern_harbour", "lantern_prt"),
    "rue : finit avant de commencer": (lambda: added(QUARTER["lantern_harbour"] + ".streets.1", {"from_m": 150, "to_m": 36}), "lantern_harbour", "to_m"),
    "rue : style inconnu": (lambda: changed(QUARTER["bell_crown"] + ".streets.0.style", "stip"), "bell_crown"),
    "quai : altitude mal écrite": (lambda: changed(QUARTER["lantern_harbour"] + ".lanes.0.0.2", "groud"), "lantern_harbour"),
    "monument : clé mal écrite": (lambda: renamed(QUARTER["bell_crown"] + ".pieces.0.yaw_deg", "yaw"), "bell_crown", "yaw"),
    "monument : module inconnu": (lambda: changed(QUARTER["bell_crown"] + ".pieces.0.part", "belfri"), "bell_crown", "belfri"),
    "quartier : clé mal écrite": (lambda: renamed(QUARTER["north_terraces"] + ".terraces", "terasses"), "north_terraces", "terasses"),
    "quartier : zone inconnue": (lambda: changed(QUARTER["rim_halls"] + ".zone", "orea_hights"), "rim_halls"),
    "arbre : espèce inconnue": (lambda: changed(QUARTER["rim_halls"] + ".trees.0.plant", "tide_mapel"), "rim_halls", "tide_mapel"),
    "rebord : clé mal écrite": (lambda: renamed("recipe.rim.crest", "crests"), "crests"),
    "rebord : surplomb de 100 km": (lambda: changed("recipe.rim.line.5.3", 1e5), "rim"),
    "rebord : un point à 1 000 km": (lambda: changed("recipe.rim.line.5.0", 1e6), "rim"),
    "rebord : altitude de 1 000 km": (lambda: changed("recipe.rim.line.5.2", 1e6), "rim"),
    "rebord : crête à 1 000 km": (lambda: changed("recipe.rim.crest.3.2", 1e6), "rim"),
    "rebord : écaille bombée de 1 km": (lambda: changed("recipe.rim.swell.0.1", 1000), "rim", "swell"),
    "rebord : écaille inconnue": (lambda: changed("recipe.rim.swell.0.0", 400), "rim", "swell"),
    "rebord : écaille sans hauteur": (lambda: changed("recipe.rim.swell.0", [3]), "rim", "swell"),
    "cité : terrasses plus étroites que la carapace": (lambda: changed("ronde.walkers.0.reach_m", [274, 90]), "titan_ostrelle", "reach_m"),
    "cité : plus large que longue": (lambda: changed("ronde.walkers.1.broad_m", 2900), "titan_vesperine", "broad_m"),
    "tête : largeur de 1 000 km": (lambda: changed("recipe.bust.head.5.1", 1e6), "bust"),
    "tête : nez à 1 000 km": (lambda: changed("recipe.bust.nose.2", 1e6), "bust"),
    "tête : clé mal écrite": (lambda: renamed("recipe.bust.yaw_deg", "yaw"), "yaw"),
    "tête : infiniment grande": (lambda: changed("recipe.bust.scale", Raw("1e999")), "recipe"),
    "épaule : rayon de 1 500 m": (lambda: changed("recipe.bust.limbs.0.path.1.3", 1500), "bust"),
    "tête retirée, rebord gardé": (lambda: changed("recipe.bust", KeyError), "vista_cut_bridge", "tête"),
    "ville haute retirée": (lambda: {k: v for k, v in TABLES.items() if k != "upper_city"}, "vista_cut_bridge"),
    "belvédère : promesse inconnue": (lambda: added(VISTA + ".sees", "bell_crowm"), "vista_cut_bridge", "bell_crowm"),
    "belvédère : ne voit rien": (lambda: changed(VISTA + ".sees", []), "vista_cut_bridge"),
    "belvédère : clé mal écrite": (lambda: renamed(VISTA + ".hfov_deg", "hfov"), "vista_cut_bridge", "hfov"),
    "belvédère : regarde ses pieds": (lambda: changed(VISTA + ".look_at", TABLES["recipe"]["vistas"][0]["eye"]), "vista_cut_bridge"),
    "belvédère en double": (lambda: added("recipe.vistas", TABLES["recipe"]["vistas"][0]), "vista_cut_bridge"),
    "arche : cap sans place": (lambda: changed(ARCH + ".b.at", KeyError), "arch_bridge"),
    "arche : place sans altitude": (lambda: changed(ARCH + ".b.z", KeyError), "arch_bridge", "z"),
    "arche : clé mal écrite": (lambda: renamed(ARCH + ".b.yaw_deg", "yaw"), "arch_bridge", "yaw"),
    "arche : hors de la carte": (lambda: changed(ARCH + ".b.at", [1e6, 0]), "arch_bridge", "at"),
}

# Ici chaque ligne est bien écrite : seule l'île construite montre le défaut, et une preuve le nomme.
BROKEN = {
    "quais isolés de la route": (lambda: changed(QUARTER["lantern_harbour"] + ".lanes", []), "upper_city_whole", "lantern_harbour"),
    "tour devant la vue": (lambda: added(QUARTER["broken_span"] + ".pieces", {"part": "belfry", "at": [1286, -1255], "yaw_deg": 0, "size_m": [14, 14, 90], "z": 60}), "vistas_open", "vista_cut_bridge"),
    "ruisseau dans un sillon si haut qu'il tranche le Titan": (lambda: changed(STREAM + ".notch", 5), "streams_run", "creuse une tranchée"),
    "cascade au-dessus d'un creux du Titan": (lambda: changed(STREAM + ".notch", 4), "fall_hall", "tombe dans un creux"),
    "arche en pleine mer": (lambda: added(ARCH + ".b", {"at": [1700, -1500], "z": 2}), "arches"),
}


class TypoTest(unittest.TestCase):
    def test_every_typo_is_named(self):
        def attempt(item):
            what, (tables, *words) = item
            done = run(tables(), "--quiet", limit=FULL)
            return what, done.returncode, [w for w in words if w not in done.stderr], done.stderr[-300:]
        with ThreadPoolExecutor(4) as pool:
            for what, code, unsaid, said in pool.map(attempt, TYPOS.items()):
                with self.subTest(faute=what):
                    self.assertEqual((code, unsaid), (2, []), said)

    def test_what_only_the_island_shows(self):
        def attempt(item):
            what, (tables, *words) = item
            done = run(tables(), "--quiet", limit=FULL)
            return what, done.returncode, [w for w in words if w not in done.stderr], done.stderr[-600:]
        with ThreadPoolExecutor(3) as pool:
            for what, code, unsaid, said in pool.map(attempt, BROKEN.items()):
                with self.subTest(faute=what):
                    self.assertEqual((code, unsaid), (1, []), said)

    def test_no_value_hangs_or_crashes(self):
        """Comme dans test_world : un nombre remplacé à la fois, ici dans la tête, le rebord, les belvédères et la ville haute."""
        dice = random.Random(813)
        recipe = [p for key in ("bust", "rim", "vistas", "arches") for p in numbers(TABLES["recipe"][key], f"recipe.{key}")]
        city = list(numbers(TABLES["upper_city"], "upper_city"))
        cases = [(dice.choice(city if i % 2 else recipe), dice.choice((0, -1, -1e6, 1e6, 1e-9, 0.5, Raw("1e999"), Raw("-0"), 1e300, 3e4, -300))) for i in range(max(8, CASES // 5))]

        def attempt(job):
            path, value = job
            try:
                done = run(changed(path, value), "--quiet", limit=FULL)
            except AssertionError as slow:
                return f"{path} = {value} : {slow}"
            return "" if done.returncode in (0, 1, 2) and (done.returncode == 0) == (not done.stderr) else f"{path} = {value} : code {done.returncode}, {done.stderr[-200:]}"
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([line for line in pool.map(attempt, cases) if line], [])


def near_segment(x, y, a, b):
    """La distance d'un point à un segment, vue du dessus."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def read_glb(path):
    """Les accesseurs d'un GLB : positions, normales, coordonnées, couleurs, facettes."""
    blob = Path(path).read_bytes()
    size = int.from_bytes(blob[12:16], "little")
    head, start = json.loads(blob[20:20 + size]), 28 + size
    out = []
    for a in head["accessors"]:
        view = head["bufferViews"][a["bufferView"]]
        kind = {5126: "f", 5125: "I", 5121: "B"}[a["componentType"]]
        values = array(kind)
        values.frombytes(blob[start + view["byteOffset"]:start + view["byteOffset"] + view["byteLength"]])
        assert len(values) == a["count"] * {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        out.append(values)
    return head, out


class Columns:
    """Les facettes d'une maille (est, haut, sud) rangées par carreau de 8 m, pour savoir ce qu'il y a au-dessus d'un point."""
    CELL = 8

    def __init__(self, pos, idx):
        self.pos, self.cells = pos, defaultdict(list)
        for t in range(0, len(idx), 3):
            corners = [3 * idx[t + k] for k in range(3)]
            xs, ys = [pos[c] for c in corners], [pos[c + 2] for c in corners]
            for i in range(int(min(xs) // self.CELL), int(max(xs) // self.CELL) + 1):
                for j in range(int(min(ys) // self.CELL), int(max(ys) // self.CELL) + 1):
                    self.cells[i, j].append(corners)

    def levels(self, x, y):
        """Les altitudes où la verticale du point traverse la maille."""
        out, p = [], self.pos
        for a, b, c in self.cells.get((int(x // self.CELL), int(y // self.CELL)), ()):
            ux, uy, vx, vy, wx, wy = p[b] - p[a], p[b + 2] - p[a + 2], p[c] - p[a], p[c + 2] - p[a + 2], x - p[a], y - p[a + 2]
            det = ux * vy - uy * vx
            if abs(det) < 1e-9:
                continue
            s, t = (wx * vy - wy * vx) / det, (ux * wy - uy * wx) / det
            if s >= -1e-6 and t >= -1e-6 and s + t <= 1 + 1e-6:
                out.append(p[a + 1] + s * (p[b + 1] - p[a + 1]) + t * (p[c + 1] - p[a + 1]))
        return out


class SceneTest(unittest.TestCase):
    """Ce que la graine 813 livre au moteur de jeu."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.out = Path(cls.folder.name)
        cls.done = run(TABLES, "--quiet", "--out", cls.out, "--step", "4", limit=FULL)
        if cls.done.returncode:
            raise AssertionError(cls.done.stderr)
        cls.world = json.loads((cls.out / "world.json").read_text("utf-8"))
        cls.head, (cls.pos, cls.nrm, _, cls.extra, cls.tint, cls.idx) = read_glb(cls.out / "SM_titan_skin.glb")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_fingerprint_is_written_down(self):
        """La carte de la graine 813 ne change jamais sans qu'on le veuille, et le guide dit laquelle c'est."""
        self.assertEqual(self.done.stdout.split(), ["graine", "813", "empreinte", FINGERPRINT[0], "nuit", "empreinte", NIGHT, "terres", "empreinte", FINGERPRINT[1]])
        guide = (build.ROOT / "docs/production/CARTE.md").read_text("utf-8")
        for mark in FINGERPRINT:
            self.assertIn(mark, guide)

    def test_skin_is_closed(self):
        """Aucune arête à plus de deux facettes, aucun bord libre hors de l'eau, aucune facette plate ni retournée."""
        pos, nrm, idx = self.pos, self.nrm, self.idx
        edges, flat, turned = defaultdict(int), 0, 0
        for t in range(0, len(idx), 3):
            a, b, c = idx[t], idx[t + 1], idx[t + 2]
            for i, j in ((a, b), (b, c), (c, a)):
                edges[(i, j) if i < j else (j, i)] += 1
            ux, uy, uz = (pos[3 * b + k] - pos[3 * a + k] for k in range(3))
            vx, vy, vz = (pos[3 * c + k] - pos[3 * a + k] for k in range(3))
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            flat += math.sqrt(nx * nx + ny * ny + nz * nz) < 2e-4   # un centimètre carré
            turned += sum((nx, ny, nz)[k] * (nrm[3 * a + k] + nrm[3 * b + k] + nrm[3 * c + k]) for k in range(3)) < 0
        self.assertGreater(len(idx) // 3, 150_000)
        self.assertEqual([e for e, n in edges.items() if n > 2], [])
        free = [(round(pos[3 * i]), round(pos[3 * i + 2]), round(pos[3 * i + 1])) for (i, j), n in edges.items() if n == 1 and max(pos[3 * i + 1], pos[3 * j + 1]) > -8]
        self.assertEqual((free, flat, turned), ([], 0, 0))

    def test_ground_lies_under_the_skin(self):
        """La nappe à importer dans le moteur passe sous la tête et le rebord, et nulle part au-dessus du sol où l'on marche."""
        top, low = (array("H", (self.out / name).read_bytes()) for name in ("height.r16", "height_low.r16"))
        hung = (self.out / "hung.r8").read_bytes()
        metre = 32768 / 256 * 100 / json.loads((self.out / "layers.json").read_text("utf-8"))["z_scale"]
        self.assertEqual(len(top), len(low))
        self.assertEqual(len(hung), len(top))
        self.assertGreater(sum(map(bool, hung)), 5000)
        self.assertTrue(all(b <= a + 1 for a, b in zip(top, low)))
        # Elles ne se touchent que là où une terrasse entaille le rebord jusqu'au sol, comme au phare.
        self.assertLess(sum(a - b <= 1.5 * metre for a, b, h in zip(top, low, hung) if h), 100)

    def test_two_grounds_only_where_the_titan_hangs(self):
        """Une seconde nappe n'existe que là où le Titan surplombe : ailleurs, un trou s'ouvrirait dans le relief livré au moteur."""
        skin = {(int(self.pos[i] // 8), int(self.pos[i + 2] // 8)) for i in range(0, len(self.pos), 3)}
        around = {(i + a, j + b) for i, j in skin for a in (-1, 0, 1) for b in (-1, 0, 1)}
        hung = (self.out / "hung.r8").read_bytes()
        alone = [(4 * (k % 1009) - 2016, 4 * (k // 1009) - 2016) for k, on in enumerate(hung) if on and ((4 * (k % 1009) - 2016) // 8, (4 * (k // 1009) - 2016) // 8) not in around]
        self.assertEqual(alone, [])

    def test_no_ground_floats(self):
        """Chaque morceau du sol fin touche le Titan : aucun lambeau de rue ne flotte devant son cou."""
        _, (pos, _, _, _, _, idx) = read_glb(self.out / "SM_titan_ground.glb")
        skin = defaultdict(list)
        for i in range(0, len(self.pos), 3):
            skin[int(self.pos[i] // 8), int(self.pos[i + 1] // 8), int(self.pos[i + 2] // 8)].append(self.pos[i:i + 3])
        root = list(range(len(pos) // 3))

        def whole(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i
        for t in range(0, len(idx), 3):
            for k in (1, 2):
                root[whole(idx[t + k])] = whole(idx[t])
        held, pieces = set(), {whole(i): i for i in idx}
        for i in idx:
            if whole(i) in held:
                continue
            p = pos[3 * i:3 * i + 3]
            c = [int(v // 8) for v in p]
            near = (q for a in (-1, 0, 1) for b in (-1, 0, 1) for d in (-1, 0, 1) for q in skin.get((c[0] + a, c[1] + b, c[2] + d), ()))
            if any(math.dist(p, q) < 6 for q in near):
                held.add(whole(i))
        self.assertGreater(len(pieces), 1)
        self.assertEqual([tuple(round(v) for v in pos[3 * i:3 * i + 3]) for r, i in pieces.items() if r not in held], [])

    def test_streets_on_the_titan_are_shipped_and_clear(self):
        """Là où une rue passe sur le Titan, le sol livré la porte, et la peau du Titan n'y fait pas la moindre bosse."""
        skin = Columns(self.pos, self.idx)
        _, (pos, _, sand, road, land, idx) = read_glb(self.out / "SM_titan_ground.glb")
        ground, hung = Columns(pos, idx), (self.out / "hung.r8").read_bytes()
        # Au bord d'un surplomb, la nappe se rompt : aucune facette de deux mètres de large ne pend comme un rideau.
        drops = [max(heights) - min(heights) for heights in ([pos[3 * idx[t + k] + 1] for k in range(3)] for t in range(0, len(idx), 3))]
        self.assertLess(max(drops), 12)
        weights = [sum(land[4 * i:4 * i + 4]) + round(255 * (sum(sand[2 * i:2 * i + 2]) + sum(road[2 * i:2 * i + 2]))) for i in range(len(pos) // 3)]
        self.assertTrue(all(abs(w - 255) <= 1 for w in weights))
        decks = [(c[:2], c[3:5], c[6]) for c in self.world["crossings"]]
        walked, bare, bumps = 0, [], []
        for path in self.world["paths"]:
            line = [path["pts"][i:i + 3] for i in range(0, len(path["pts"]), 3)]
            for (ax, ay, az), (bx, by, bz) in zip(line, line[1:]):
                length = math.hypot(bx - ax, by - ay) or 1
                for side in (-0.35, 0, 0.35):
                    x, y, z = ax - (by - ay) / length * side * path["width"], ay + (bx - ax) / length * side * path["width"], az
                    if not hung[round((y + 2016) / 4) * 1009 + round((x + 2016) / 4)] or any(near_segment(x, y, a, b) < w / 2 + 3 for a, b, w in decks):
                        continue
                    walked += 1
                    under = [h for h in ground.levels(x, y) if abs(h - z) < 1.2]
                    if not under:
                        bare.append((path["id"], round(x), round(y), round(z)))
                    elif any(max(under) + 0.05 < h < max(under) + 2.2 for h in skin.levels(x, y)):
                        bumps.append((path["id"], round(x), round(y), round(z)))
        self.assertGreater(walked, 300)
        self.assertEqual((bare, bumps), ([], []))

    def test_no_lawn_on_the_skin(self):
        """Autour de la ruine du front d'Oréa, on marche sur la peau et ses plaques de mousse, pas sur une pelouse."""
        _, (pos, _, _, _, land, _) = read_glb(self.out / "SM_titan_ground.glb")
        x, y = next(r["p"] for r in self.world["ruins"] if r["id"] == "ruin_observatory_01")[:2]
        near = [land[4 * i:4 * i + 4] for i in range(len(pos) // 3) if math.hypot(pos[3 * i] - x, pos[3 * i + 2] - y) < 20]
        self.assertGreater(len(near), 100)
        grass, skin = (sum(w[k] for w in near) / 255 / len(near) for k in (0, 3))
        self.assertLess(grass, 0.2)
        self.assertGreater(skin, 0.4)

    def test_water_only_runs_down(self):
        """Relu dans la carte livrée, sans croire la preuve du générateur : l'eau ne remonte jamais, et chaque cascade part de son ruisseau et tombe jusqu'au sol."""
        sheets = [array("H", (self.out / name).read_bytes()) for name in ("height.r16", "height_low.r16")]
        metre, side = 32768 / 256 * 100 / json.loads((self.out / "layers.json").read_text("utf-8"))["z_scale"], round(math.sqrt(len(sheets[0])))

        def ground(sheet, x, y):
            u, v = (x + 2016) / 4032 * (side - 1), (y + 2016) / 4032 * (side - 1)
            i, j = int(u), int(v)
            row = [[(sheet[(j + b) * side + i + a] - 32768) / metre for a in (0, 1)] for b in (0, 1)]
            top, bottom = (r[0] + (r[1] - r[0]) * (u - i) for r in row)
            return top + (bottom - top) * (v - j)
        streams = [[r[i:i + 4] for i in range(0, len(r), 4)] for r in self.world["rivers"]]
        self.assertGreater(len(streams), 15)
        self.assertEqual([s[0][:2] for s in streams if any(b[2] > a[2] + 0.02 for a, b in zip(s, s[1:]))], [])
        self.assertEqual(len(self.world["falls"]), 4)
        for fall in self.world["falls"]:
            with self.subTest(cascade=fall["id"]):
                path = fall["path"]
                self.assertTrue(all(b[2] < a[2] for a, b in zip(path, path[1:])))
                self.assertLess(min(math.dist(path[0], s[-1][:3]) for s in streams), 0.05)
                self.assertGreater(path[0][2] - path[-1][2], 20)
                self.assertLess(min(abs(path[-1][2] - max(ground(sheet, *path[-1][:2]), 0)) for sheet in sheets), 4)  # le sol, ou l'épaule du Titan

    def test_boss_rooms_hold_their_fight(self):
        """Une fois les murs posés, 86 cm de chaque côté, la salle du gardien laisse à l'arène tout son rayon."""
        asked = {row["id"]: row["arena_radius_m"] for table in (TABLES["recipe"]["dungeons"], TABLES["dungeons"]["records"]) for row in table if "arena_radius_m" in row}
        self.assertGreater(len(self.world["dungeons"]), 9)
        small = [(d["id"], d["rooms"][d["boss"]]["at"]) for d in self.world["dungeons"] if min(d["rooms"][d["boss"]]["at"][2:]) * d["cell_m"] / 2 - 0.86 < asked.get(d["id"], 16)]
        self.assertEqual(small, [])

    def test_moss_hangs_from_the_skin(self):
        """Chaque mèche de mousse part de la peau, jamais du vide."""
        near = defaultdict(list)
        for i in range(0, len(self.pos), 3):
            x, z, y = self.pos[i:i + 3]
            near[int(x // 8), int(y // 8), int(z // 8)].append((x, y, z))
        rows = [list(map(float, line.split(",")[1:])) for line in (self.out / "beards.csv").read_text("utf-8").splitlines()[1:]]
        self.assertGreater(len(rows), 2000)
        far = 0
        for x, y, z, _, length, width in rows:
            p = x / 100, y / 100, z / 100
            c = [int(v // 8) for v in p]
            around = [q for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) for q in near.get((c[0] + i, c[1] + j, c[2] + k), ())]
            far += not around or min(math.dist(p, q) for q in around) > 4.5
            self.assertTrue(30 <= length <= 6000 and 5 <= width <= 1000, (length, width))
        self.assertEqual(far, 0)

    def test_engine_gets_the_view_of_the_picture(self):
        row, sent = TABLES["recipe"]["vistas"][0], self.world["vistas"][0]
        self.assertEqual((sent["id"], sent["eye"], sent["look_at"], sent["sees"]), (row["id"], row["eye"], row["look_at"], row["sees"]))
        self.assertAlmostEqual(sent["hfov"], math.radians(row["hfov_deg"]), 3)
        eyes = self.world["titan"]["eyes"]
        self.assertEqual(len(eyes), 2)
        lo, hi = self.head["accessors"][0]["min"], self.head["accessors"][0]["max"]
        for eye in eyes:
            x, y, z = eye["p"]
            self.assertTrue(lo[0] < x < hi[0] and lo[1] < z < hi[1] and lo[2] < y < hi[2], eye)
            self.assertAlmostEqual(math.hypot(*eye["gaze"]), 1, 3)

    def test_arch_opens_on_the_bridge(self):
        """L'arche du Pont coupé est dans l'axe du pont, juste devant son dallage."""
        arch = next(a for a in self.world["arches"] if a["id"] == "arch_bridge")["b"]
        bridge = next(p for p in QUARTERS[spot(QUARTERS, "id", "broken_span")]["pieces"] if p["part"] == "broken_bridge")
        yaw = math.radians(bridge["yaw_deg"])
        dx, dy = bridge["at"][0] - arch[0], bridge["at"][1] - arch[1]
        along, aside = dx * math.cos(yaw) + dy * math.sin(yaw), dy * math.cos(yaw) - dx * math.sin(yaw)
        self.assertAlmostEqual(arch[3], yaw, 2)
        self.assertLess(abs(aside), 1.0)
        self.assertTrue(2 < along - bridge["size_m"][0] / 2 < 8, along)


class DoorTest(unittest.TestCase):
    def test_page_and_engine_name_the_same_functions(self):
        """Une fonction appelée par la page mais absente du moteur ne se verrait qu'à l'écran, une fois la carte ouverte."""
        source = (build.SOURCE / "web_api.cpp").read_text("utf-8")
        written = set(re.findall(r"^[\w* ]*\b(aw_\w+)\(", source[source.index('extern "C"'):], re.M))
        self.assertEqual(written, set(build.EXPORTS))
        pages = [*(build.SOURCE / "preview").glob("*.js"), build.ROOT / "tools/world/wasm_host.mjs"]
        called = {name for page in pages for name in re.findall(r"\baw_\w+", page.read_text("utf-8"))}
        self.assertEqual(called - written, set())
        tried = set(re.findall(r"\baw_\w+", (build.ROOT / "tests/world/api_bounds.cpp").read_text("utf-8")))
        self.assertEqual(written - tried - {"aw_alloc", "aw_free"}, set(), "fonctions sans essai de bornes")


if __name__ == "__main__":
    unittest.main()
