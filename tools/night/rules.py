"""La nuit d'AELYRA en Python : jumelle de native/night/night.h, qui fait foi dans le jeu.

Tout est une fonction pure de l'heure du serveur, de la graine du monde et de la zone. Les valeurs viennent de
design/data/night.json. Les deux versions rejouent tests/night/traces.json et doivent rendre les mêmes réponses.
"""
from __future__ import annotations

from bisect import bisect_right
import json
from math import floor, isfinite, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "design/data/night.json"
WATCHES = ("day", "dusk", "first", "heart", "last", "dawn")
MOST = 3
MASK = (1 << 64) - 1
HOUR = 60_000                    # une heure du ciel, en millisecondes réelles : native/life/clock.h
DAY = 24 * HOUR
STRIDE = 1.5                      # le sens de la marche se lit sur la corde de ce pas-là, devant et derrière
PLAIN = {"hp": 1, "power": 1, "pause": 1, "senses": 1, "loot": 1}


class NightError(ValueError):
    """La table est absurde : la refuser vaut mieux que jouer une nuit fausse."""


def mix(z: int) -> int:
    z = (z + 0x9E3779B97F4A7C15) & MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return z ^ (z >> 31)


def draw(seed: int, night: int, what: str, who: str) -> int:
    """Un tirage qui ne dépend que de ses paramètres : même question, même réponse, partout."""
    h = 0xCBF29CE484222325
    for byte in what.encode() + b"\0" + who.encode():
        h = ((h ^ byte) * 0x100000001B3) & MASK
    return mix(mix(h ^ mix(seed & MASK)) ^ (night & MASK))


class Loop:
    """Un chemin fermé, lu à n'importe quelle distance."""

    def __init__(self, points):
        self.points = []
        for p in points:
            p = (float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 0.0)
            if not self.points or self._apart(self.points[-1], p) > 1e-6:
                self.points.append(p)
        while len(self.points) > 1 and self._apart(self.points[-1], self.points[0]) <= 1e-6:
            self.points.pop()
        self.reach, total = [], 0.0
        if len(self.points) > 1:
            for i, p in enumerate(self.points):
                total += self._apart(p, self.points[(i + 1) % len(self.points)])
                self.reach.append(total)

    @staticmethod
    def _apart(a, b):
        return sqrt((b[0] - a[0]) * (b[0] - a[0]) + (b[1] - a[1]) * (b[1] - a[1]))

    @property
    def length(self):
        return self.reach[-1] if self.reach else 0.0

    def at(self, metres):
        """(x, y, z, sens de la marche en x, en y)"""
        if not self.reach:
            return (*(self.points[0] if self.points else (0.0, 0.0, 0.0)), 1.0, 0.0)
        metres -= floor(metres / self.length) * self.length
        if not 0 <= metres < self.length:
            metres = 0.0
        i = bisect_right(self.reach, metres)
        a, b = self.points[i], self.points[(i + 1) % len(self.points)]
        start = self.reach[i - 1] if i else 0.0
        side = self.reach[i] - start
        t = (metres - start) / side
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, (b[0] - a[0]) / side, (b[1] - a[1]) / side)


class Night:
    def __init__(self, data: dict | None = None):
        data = json.loads(FILE.read_text("utf-8")) if data is None else data
        check(data)
        self.data, self.seed = data, data["world_seed"]
        self.hours = [w["from_h"] for w in data["watches"]]
        self.moods, self.pack, self.fair = data["moods"], data["pack"], data["fair"]
        self.levels = [{**PLAIN, "packs_pct": 0, "beasts": 0}, *data["levels"]]
        self.zones = {z["zone_id"]: z for z in data["zones"]}
        self.sheltered = tuple(data["sheltered"])

    # -- l'heure

    def _since(self, t, i):
        return (t - self.hours[i] * HOUR) % DAY

    def watch(self, t: int) -> str:
        at = 0
        for i in range(1, len(WATCHES)):
            if self._since(t, 0) >= (self.hours[i] - self.hours[0]) % 24 * HOUR:
                at = i
        return WATCHES[at]

    def next(self, t: int) -> int:
        """L'instant où la veille en cours s'achève."""
        return t + DAY - self._since(t, (WATCHES.index(self.watch(t)) + 1) % len(WATCHES))

    @staticmethod
    def night_of(t: int) -> int:
        """Une nuit porte le numéro du jour où elle tombe, et le garde après minuit."""
        return (t - 12 * HOUR) // DAY

    def nightfall(self, night: int) -> int:
        return night * DAY + self.hours[WATCHES.index("first")] * HOUR

    # -- les zones

    def mood(self, seed: int, zone: str, night: int) -> str:
        row = self.zones.get(zone, {})
        if "always" in row:
            return row["always"]
        pick = draw(seed, night, "mood", zone) % sum(m["weight"] for m in self.moods)
        for m in self.moods:
            if pick < m["weight"]:
                return m["id"]
            pick -= m["weight"]
        raise AssertionError

    def prowling(self, zone: str, t: int, seed: int | None = None) -> int:
        """Ce qui rôde dans cette zone à cet instant : 0 rien, puis une, deux ou trois lunes."""
        seed = self.seed if seed is None else seed
        watch = self.watch(t)
        if zone not in self.zones or watch not in ("first", "heart", "last"):
            return 0
        mood = self.mood(seed, zone, self.night_of(t))
        level = next(m for m in self.moods if m["id"] == mood)["levels"][("first", "heart", "last").index(watch)]
        return min(self.zones[zone].get("most", MOST), level)

    # -- les meutes

    @staticmethod
    def ranks(seed: int, night: int, keys) -> list[int]:
        """Rang de chaque meute d'une zone pour cette nuit : les premières sortent d'abord."""
        order = sorted(range(len(keys)), key=lambda i: (draw(seed, night, "pack", keys[i]), keys[i].encode()))
        out = [0] * len(keys)
        for rank, i in enumerate(order):
            out[i] = rank
        return out

    def out(self, level: int, rank: int, packs: int) -> bool:
        return level > 0 and rank * 100 < packs * self.levels[level]["packs_pct"]

    @staticmethod
    def way(seed: int, night: int, key: str, length: float) -> tuple[float, int]:
        """D'où part une meute sur sa boucle, et dans quel sens : l'un et l'autre changent chaque nuit."""
        h = draw(seed, night, "way", key)
        return (h >> 11) * (1.0 / 9007199254740992.0) * length, 1 if h & 1 else -1

    def along(self, loop: Loop, way: tuple[float, int], seconds: float, ahead: float, aside: float):
        """Un point de la file : chacune lit sa place sur le chemin lui-même, et la file plie dans les virages."""
        start, turn = way
        metres = start + turn * (self.pack["pace_mps"] * seconds + ahead)
        x, y, z, dx, dy = loop.at(metres)
        back, front = loop.at(metres - STRIDE), loop.at(metres + STRIDE)
        cx, cy = front[0] - back[0], front[1] - back[1]
        run = sqrt(cx * cx + cy * cy)
        if run > 1e-6:
            dx, dy = cx / run, cy / run
        dx, dy = dx * turn, dy * turn
        return x - dy * aside, y + dx * aside, z, dx, dy

    def pack_at(self, seed: int, night: int, key: str, loop: Loop, seconds: float):
        return self.along(loop, self.way(seed, night, key, loop.length), seconds, 0, 0)

    def station(self, loop: Loop, way: tuple[float, int], seconds: float, den: int):
        return self.along(loop, way, seconds, *self.pack["formation_m"][den % len(self.pack["formation_m"])])

    def breadth(self) -> float:
        """Ce que la file prend de large de chaque côté du chemin."""
        return max(abs(aside) for _, aside in self.pack["formation_m"])

    # -- la force

    def vigor(self, level: int) -> dict:
        return self.levels[max(0, min(level, MOST))]

    def loot(self, rare: float, level: int) -> float:
        """Le butin d'une variante rare et celui de la nuit se multiplient, sans dépasser celui des plus vieilles bêtes."""
        return max(rare, min(self.fair["loot_max"], rare * self.vigor(level)["loot"]))

    def sight(self, aggro: float, leash: float, level: int) -> float:
        """Elle flaire de plus loin, mais jamais si loin que sa laisse la ferait renoncer aussitôt partie."""
        return max(aggro, min(aggro * self.vigor(level)["senses"], leash - self.pack["leash_keep_m"]))


def check(data: dict) -> None:
    """Mêmes refus que Night::read."""

    def number(row, where, key, lo, hi, whole=False):
        v = row.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) or not lo <= v <= hi or (whole and v != floor(v)):
            raise NightError(f"night : {where} {key} est attendu {'entier ' if whole else ''}entre {lo:g} et {hi:g}")
        return v

    def named(row, where):
        for key in ("id", "name", "line"):
            if not isinstance(row.get(key), str) or not row[key]:
                raise NightError(f"night : {where} {key} manque")

    if data.get("schema_version") != 1:
        raise NightError("night : schema_version inconnu")
    number(data, "monde,", "world_seed", 1, 2_000_000_000, True)
    watches = data.get("watches", [])
    if [w.get("id") for w in watches] != list(WATCHES):
        raise NightError("night : watches se suivent ainsi : " + ", ".join(WATCHES))
    for w in watches:
        named(w, "moment")
        number(w, "moment", "from_h", 0, 23, True)
    turn = [(w["from_h"] - watches[0]["from_h"]) % 24 for w in watches]
    if turn != sorted(set(turn)) or watches[2]["from_h"] <= 12 or watches[5]["from_h"] >= 12:
        raise NightError("night : watches, la nuit tombe après midi et finit avant midi, et les moments se suivent")
    moods = data.get("moods", [])
    for m in moods:
        named(m, "humeur")
        number(m, "humeur " + m["id"], "weight", 0, 10000, True)
        if len(m.get("levels", ())) != 3 or any(isinstance(v, bool) or v not in range(MOST + 1) for v in m["levels"]):
            raise NightError(f"night : humeur {m['id']} donne trois niveaux de 0 à {MOST}")
    if not sum(m["weight"] for m in moods):
        raise NightError("night : moods, aucune humeur ne peut sortir")
    fair, rows = data.get("fair", {}), data.get("levels", [])
    top = number(fair, "équité,", "power_max", 1, 10)
    rich = number(fair, "équité,", "loot_max", 1, 100)
    if len(rows) != MOST:
        raise NightError("night : levels compte trois niveaux")
    before = {**PLAIN, "packs_pct": 0, "beasts": 0}
    for i, row in enumerate(rows, 1):
        where = f"niveau {i},"
        for key, lo, hi, whole in (("hp", 1, 20, False), ("power", 1, top, False), ("pause", .3, 1, False), ("senses", 1, 3, False),
                                   ("loot", 1, rich, False), ("packs_pct", 1, 100, True), ("beasts", 1, 12, True)):
            v = number(row, where, key, lo, hi, whole)
            if v > before[key] if key == "pause" else v < before[key]:
                raise NightError(f"night : {where} {key} est plus doux que le niveau d'avant")
        before = row
    walk = data.get("pack", {})
    for key, lo, hi in (("pace_mps", .1, 10), ("wait_m", 1, 100), ("call_m", 0, 100), ("call_s", 0, 10), ("shy_m", 0, 200), ("leash_keep_m", 0, 50)):
        number(walk, "meute,", key, lo, hi)
    number(walk, "meute,", "seen_m", walk["shy_m"], 400)
    places = walk.get("formation_m", [])
    if any(len(p) != 2 or not all(isinstance(v, (int, float)) and abs(v) <= 30 for v in p) for p in places) or len(places) < rows[-1]["beasts"]:
        raise NightError("night : formation_m donne deux distances par bête, et une place par bête")
    seen = set()
    for z in data.get("zones", []):
        name = z.get("zone_id", "")
        if not name or name in seen:
            raise NightError("night : zones, identifiant vide ou en double")
        seen.add(name)
        most = number(z, name + ",", "most", 1, MOST, True) if "most" in z else MOST
        if "always" in z and z["always"] not in [m["id"] for m in moods]:
            raise NightError(f"night : {name} demande une humeur inconnue : {z['always']}")
        if z.get("pack") and len(z["pack"]) < rows[most - 1]["beasts"]:
            raise NightError(f"night : {name} n'a pas assez de bêtes pour sa meute")
    if not seen:
        raise NightError("night : zones est vide")
    for name in data.get("sheltered", []):
        if name in seen:
            raise NightError(f"night : sheltered range deux fois {name}")
        seen.add(name)
