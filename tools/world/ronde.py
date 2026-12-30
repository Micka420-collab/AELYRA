"""La Ronde en Python : où sont les quatre Titans, et quand deux villes se croisent.

Écrit à part du moteur C++, à partir de la même table : `--compare` vérifie que les deux disent la même chose.

    python -m tools.world.ronde                       horaire du tour en cours, à l'heure de cette machine
    python -m tools.world.ronde --at 1798650000       horaire à une heure donnée (secondes Unix)
    python -m tools.world.ronde --compare trace.txt   compare avec `aelyra-world TABLES.json --ronde-trace`

Pour un serveur :

    ronde = Ronde.load()
    ronde.next_meeting("city_ostrelle", "city_cindre", time.time())   # Meeting(stop, start, end), en secondes
    ronde.meetings(debut, fin)                                        # tous les croisements d'une période
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
import time

DATA = Path(__file__).resolve().parents[2] / "design/data"
TAU = 2 * math.pi
# Points et poids de Gauss-Legendre : une autre méthode que celle du moteur, pour ne pas partager une erreur.
GAUSS = ((0.0, 128 / 225),
         (0.538469310105683, 0.478628670499366), (-0.538469310105683, 0.478628670499366),
         (0.906179845938664, 0.236926885056189), (-0.906179845938664, 0.236926885056189))


def clamp(x: float, low: float = 0.0, high: float = 1.0) -> float:
    return min(max(x, low), high)


def smooth(low: float, high: float, x: float) -> float:
    t = clamp((x - low) / (high - low))
    return t * t * (3 - 2 * t)


def curve(points: list[float], angle: float) -> tuple[float, float, float]:
    """B-spline cubique fermée : valeur, dérivée et dérivée seconde selon l'angle."""
    n, per = len(points), len(points) / TAU
    u = angle * per
    i = math.floor(u)
    t = u - i
    p = [points[(i + k) % n] for k in (-1, 0, 1, 2)]
    value = ((1 - t) ** 3, 3 * t ** 3 - 6 * t ** 2 + 4, -3 * t ** 3 + 3 * t ** 2 + 3 * t + 1, t ** 3)
    first = (-(1 - t) ** 2, 3 * t ** 2 - 4 * t, -3 * t ** 2 + 2 * t + 1, t ** 2)
    second = (1 - t, 3 * t - 2, 1 - 3 * t, t)
    return (sum(a * b for a, b in zip(value, p)) / 6, sum(a * b for a, b in zip(first, p)) / 2 * per,
            sum(a * b for a, b in zip(second, p)) * per * per)


class Lane:
    """Une piste, décalée le long de la normale de l'anneau ; s compte les mètres dans le sens de la marche."""
    STEPS = 2880

    def __init__(self, ring: dict, side: int, turn: int):
        self.ring, self.side, self.turn = ring, side, turn
        self.step = TAU / self.STEPS
        self.sums = [0.0]
        for i in range(self.STEPS):
            self.sums.append(self.sums[-1] + self._span(i * self.step, (i + 1) * self.step))
        self.length = self.sums[-1]

    def _point(self, angle: float) -> tuple[complex, complex]:
        r, r1, r2 = curve(self.ring["radius_m"], angle)
        g, g1, _ = curve(self.ring["half_gap_m"], angle)
        turn = complex(math.cos(angle), math.sin(angle))
        first = (r1 + 1j * r) * turn
        second = (r2 - r + 2j * r1) * turn
        speed = abs(first)
        tangent = first / speed
        normal = -1j * tangent  # vers l'extérieur
        along = (second * tangent.conjugate()).real
        bend = (second - tangent * along) / speed
        return r * turn + normal * (self.side * g), first + (normal * g1 - 1j * bend * g) * self.side

    def _span(self, a: float, b: float) -> float:
        half, mid = (b - a) / 2, (a + b) / 2
        return half * sum(w * abs(self._point((mid + half * x) * self.turn)[1]) for x, w in GAUSS)

    def angle(self, s: float) -> float:
        s %= self.length
        i = min(bisect_right(self.sums, s) - 1, self.STEPS - 1)
        a = i * self.step
        p = a + (s - self.sums[i]) / (self.sums[i + 1] - self.sums[i]) * self.step
        for _ in range(4):
            p -= (self.sums[i] + self._span(a, p) - s) / abs(self._point(p * self.turn)[1])
        return p * self.turn

    def abscissa(self, angle: float) -> float:
        p = (angle * self.turn) % TAU
        i = min(int(p / self.step), self.STEPS - 1)
        return self.sums[i] + self._span(i * self.step, p)

    def at(self, s: float) -> tuple[complex, float, complex]:
        """Position (x + iy), altitude du sol et direction de la marche."""
        angle = self.angle(s)
        point, rate = self._point(angle)
        return point, curve(self.ring["ground_m"], angle)[0], rate / abs(rate) * self.turn


@dataclass
class Stop:
    id: str
    name: str
    crossing: bool
    angle: float


@dataclass
class Call:
    stop: int
    start: float
    end: float
    s: float


@dataclass
class Walker:
    id: str
    city: str
    zone: str
    lane: Lane
    stride: float
    data: dict
    calls: list[Call] = field(default_factory=list)


@dataclass
class Meeting:
    a: str
    b: str
    stop: str
    start: float
    end: float


@dataclass
class Pose:
    x: float
    y: float
    z: float
    yaw: float
    speed: float
    halted: bool
    stop: int
    left: float


class Ronde:
    @classmethod
    def load(cls, path: Path = DATA / "world/ronde.json") -> "Ronde":
        return cls(json.loads(Path(path).read_text("utf-8")))

    def __init__(self, data: dict):
        self.data, clock = data, data["clock"]
        self.lap, self.offset = clock["lap_min"] * 60, clock["start_offset_min"] * 60
        self.gangway = clock["gangway_s"]
        self.lanes = [Lane(data["ring"], 1, 1), Lane(data["ring"], -1, -1)]
        self.stops = [Stop(s["id"], s["name"], True, TAU * i / 4) for i, s in enumerate(data["stations"])]
        before = clock["halt_at_min"] - clock["crossing_min"]
        after = clock["lap_min"] / 4 - clock["halt_at_min"] - clock["halt_min"]
        for lane, side in zip(self.lanes, ("outer", "inner")):
            ends = [lane.abscissa(lane.turn * TAU * q / 4) for q in range(4)] + [lane.length]
            for q, s in enumerate(data["halts"][side]):
                here = ends[q] + (ends[q + 1] - ends[q]) * before / (before + after)
                self.stops.append(Stop(s["id"], s["name"], False, lane.angle(here)))
        self.walkers = []
        for w in data["walkers"]:
            inner = w["lane"] == "inner"
            lane = self.lanes[inner]
            walker = Walker(w["id"], w["city"], w["zone"], lane, lane.length / round(lane.length / w["stride_m"]), w)
            for i in range(8):
                q = (w["quarter"] + i // 2) % 4
                stop = 4 + 4 * inner + q if i % 2 else ((4 - q) % 4 if inner else q)
                start = i // 2 * self.lap / 4 + (clock["halt_at_min"] * 60 if i % 2 else 0)
                length = clock["halt_min"] if i % 2 else clock["crossing_min"]
                walker.calls.append(Call(stop, start, start + length * 60, lane.abscissa(self.stops[stop].angle)))
            self.walkers.append(walker)

    def find(self, name: str) -> Walker:
        for w in self.walkers:
            if name in (w.id, w.city, w.zone):
                return w
        raise KeyError(name)

    def lap_time(self, now: float) -> float:
        return (now + self.offset) % self.lap

    def going(self, walker: Walker, now: float) -> tuple[float, float, bool, int, float]:
        """Abscisse, vitesse, arrêt en cours ?, arrêt en cours ou prochain, et secondes avant le changement."""
        t = self.lap_time(now)
        index = max(i for i, c in enumerate(walker.calls) if c.start <= t)
        here, there = walker.calls[index], walker.calls[(index + 1) % 8]
        if t < here.end:
            return here.s, 0.0, True, here.stop, here.end - t
        end = there.start if index < 7 else self.lap
        time_, way = end - here.end, (there.s - here.s) % walker.lane.length
        slow = walker.data["meet_ramp_s"] if self.stops[there.stop].crossing else walker.data["ramp_s"]
        fast = walker.data["ramp_s"]
        cruise = way / (time_ - fast / 2 - slow / 2)

        def covered(x: float, ramp: float) -> float:
            if x >= ramp:
                return x - ramp / 2
            k = x / ramp
            return ramp * (k ** 3 - k ** 4 / 2)

        gone, left = t - here.end, end - t
        if left > slow:
            return here.s + cruise * covered(gone, fast), cruise * smooth(0, fast, gone), False, there.stop, left
        return here.s + way - cruise * covered(left, slow), cruise * smooth(0, slow, left), False, there.stop, left

    def pose(self, walker: Walker, now: float) -> Pose:
        """La place du corps, sans le balancement de la marche."""
        s, speed, halted, stop, left = self.going(walker, now)
        base = max(abs(h["strides"]) for h in walker.data["hips"]) * walker.stride
        front, high, _ = walker.lane.at(s + base)
        rear, low, _ = walker.lane.at(s - base)
        on, _, _ = walker.lane.at(s)
        mid = (front + rear) / 4 + on / 2
        ahead = front - rear
        return Pose(mid.real, mid.imag, (high + low) / 2, math.atan2(ahead.imag, ahead.real), speed, halted, stop, left)

    def next_meeting(self, a: str, b: str, now: float) -> Meeting | None:
        """La main tendue entre deux villes : celle qui est ouverte, sinon la prochaine. None si elles ne se croisent jamais."""
        one, two = self.find(a), self.find(b)
        lap_start, found = now - self.lap_time(now), []
        for c in one.calls:
            for d in two.calls:
                if c.stop == d.stop and c.start == d.start and self.stops[c.stop].crossing and one is not two:
                    start, end = lap_start + c.start + self.gangway, lap_start + c.end - self.gangway
                    late = self.lap if end <= now else 0
                    found.append(Meeting(one.city, two.city, self.stops[c.stop].id, start + late, end + late))
        return min(found, key=lambda m: m.start, default=None)

    def meetings(self, start: float, end: float) -> list[Meeting]:
        """Tous les croisements ouverts entre `start` et `end`, dans l'ordre."""
        found = []
        for i, one in enumerate(self.walkers):
            for two in self.walkers[i + 1:]:
                now = start
                while (m := self.next_meeting(one.city, two.city, now)) and m.start < end:
                    found.append(m)
                    now = m.end
        return sorted(found, key=lambda m: (m.start, m.a, m.b))

    def timetable(self, now: float) -> list[tuple[float, float, str, str]]:
        """Les huit arrêts de chaque ville pendant le tour en cours : arrivée, départ, ville, lieu."""
        lap_start = now - self.lap_time(now)
        return sorted((lap_start + c.start, lap_start + c.end, w.city, self.stops[c.stop].name) for w in self.walkers for c in w.calls)


def compare(ronde: Ronde, trace: str) -> tuple[int, float, float, float]:
    """Compare chaque ligne « titan heure x y z cap vitesse arrêt » du moteur. Rend le nombre de lignes et les pires écarts."""
    rows, place, turn, pace = 0, 0.0, 0.0, 0.0
    for line in trace.splitlines():
        if not line.startswith("titan_"):
            continue
        name, now, x, y, yaw, speed, stop, halted = line.split()
        p = ronde.pose(ronde.find(name), float(now))
        place = max(place, math.hypot(p.x - float(x), p.y - float(y)))
        turn = max(turn, abs((p.yaw - float(yaw) + math.pi) % TAU - math.pi))
        pace = max(pace, abs(p.speed - float(speed)))
        if ronde.stops[p.stop].id != stop or p.halted != (halted == "1"):
            raise SystemExit(f"{name} à {now} : arrêt {ronde.stops[p.stop].id} ici, {stop} dans le moteur")
        rows += 1
    return rows, place, turn, pace


def main(argv: list[str]) -> int:
    ronde = Ronde.load()
    if "--compare" in argv:
        rows, place, turn, pace = compare(ronde, Path(argv[argv.index("--compare") + 1]).read_text("utf-8"))
        good = rows > 0 and place < 1e-3 and turn < 1e-6 and pace < 1e-6
        print(f"{'OK' if good else 'ÉCART'} : {rows} poses comparées, au plus {place * 1000:.4f} mm, {turn:.2e} rad et {pace:.2e} m/s d'écart")
        return 0 if good else 1
    now = float(argv[argv.index("--at") + 1]) if "--at" in argv else time.time()
    clock = lambda t: time.strftime("%H:%M", time.localtime(t))
    for start, end, city, stop in ronde.timetable(now):
        print(f"{clock(start)} - {clock(end)}  {city:16} {stop}")
    for m in ronde.meetings(now, now + ronde.lap):
        print(f"{clock(m.start)} - {clock(m.end)}  main tendue : {m.a} et {m.b}, {m.stop}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
