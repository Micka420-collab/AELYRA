"""Années de joueurs artificiels, jouées sur les vraies règles du serveur : python -m tools.evolution.simulate [essais] [--json fichier]

Les heures, les durées et les chances de gagner sont supposées, et écrites ci-dessous. Les points, les plaques, le fil,
les nœuds et les tenues, eux, viennent du serveur et de l'histoire. Ces personnes n'existent pas : le résultat dit si la
courbe tient et si personne ne reste bloqué. Il ne dit pas si monter de niveau est amusant.
"""
import argparse
from dataclasses import replace
import json
from random import Random
from statistics import median
from types import SimpleNamespace

from ..estate.game import Game
from ..estate.world import Rules
from ..story.engine import State
from ..story.data import LEANS, VOIES
from ..story.explore import closing_weeks, play_quest, world_at
from . import check

MINUTES = {"main": 35, "side": 20, "mission": 12, "dungeon": 25, "raid": 60, "event": 20, "crossing": 8, "ruin": 8, "recipe": 6, "birth": 15}
KILLS_H = 45
# heures par jour, chance de jouer un jour donné, premier jour, ce que la personne fait, chance de tenter un donjon, assez forte pour y aller sans aide
EVERYTHING = frozenset(("main", "side", "event", "mission", "crossing", "ruin", "recipe", "birth", "dungeon", "creature"))
PEOPLE = {
    "flâneuse": (.7, .55, 0, EVERYTHING, .15, 0),
    "régulière": (1.5, .8, 0, EVERYTHING, .4, 0),
    "passionnée": (3.2, .97, 0, EVERYTHING | {"raid"}, .6, 0),
    "passionnée et très forte": (3.2, .97, 0, EVERYTHING | {"raid"}, .6, 1),
    "régulière, arrivée au jour 200": (1.5, .8, 200, EVERYTHING, .4, 0),
    "histoire seulement": (1, .6, 0, frozenset(("main",)), 0, 0),
    "robot de chasse": (20, 1, 0, frozenset(("creature",)), 0, 0),
}
# Chance qu'une personne très forte finisse ce donjon sans aide : mesures du système de combat, avec des joueurs artificiels. Les autres sont supposées.
ALONE = {"dg_underways": 1, "dg_oath_registry": .1, "dg_mute_furnace": .1, "dg_halmyre_gate": .1, "dg_cut_bridge": .17, "dg_dead_beacon": .2}
ALONE_ELSE, SIX = .3, .5
WEEKS_SHOWN = (4, 13, 26, 39, 52)


class Life:
    """Une personne artificielle, du premier au dernier jour de l'année."""

    def __init__(self, data, rules, kind, seed):
        self.data, self.kind, self.me = data, kind, "c:sim"
        self.hours, self.play, self.first, self.does, self.delve, self.strong = PEOPLE[kind]
        self.rng = Random(f"{kind}|{seed}")
        self.g = Game(rules, seed)
        self.w, self.e = self.g.world, self.g.evolution
        self.w.levels[self.me] = 1
        self.w.grant(self.me, 10 ** 6)
        self.state = State(voie=self.rng.choice(VOIES))
        self.lean = self.rng.choice(LEANS)
        choices = data["choices"]
        self.closing, self.results = closing_weeks(choices, data["events"]), {c: self.rng.choice(row["outcomes"])["id"] for c, row in choices.items()}
        self.ballot = {row["ballot"]["quest_id"]: c for c, row in choices.items()}
        self.g.outfits.story = lambda who: (self.state, world_at(self.results, self.closing, min(52, self.week)))
        self.levels, self.quests = [], list(data["scripts"])
        self.locks, self.runs, self.stuck = {}, 0, []

    @property
    def day(self):
        return int(self.w.now // 24) + 1

    @property
    def today(self):
        """Jour de l'année : les fêtes reviennent, les votes non."""
        return (self.day - 1) % 365 + 1

    @property
    def week(self):
        return (self.day - 1) // 7 + 1

    # -- une journée ------------------------------------------------------------
    def year(self, days=364):
        self.w.advance(self.first * 24)
        while self.day <= days:
            self.left = self.hours * 60 * self.rng.uniform(.6, 1.4) if self.rng.random() < self.play else 0
            if self.left:
                for what in ("event", "main", "mission", "dungeon", "side", "crossing", "ruin", "recipe", "birth", "creature"):
                    if what in self.does:
                        getattr(self, what)()
            self.levels.append((self.e.level(self.me), self.e.plates(self.me)[0]))
            self.w.advance(24)
            self.g.hourly()
        return self

    def spend(self, what):
        """Vrai s'il reste du temps pour cela, et le compte."""
        if self.left < MINUTES[what] / 2:
            return False
        self.left -= MINUTES[what]
        return True

    def go(self, zone):
        self.g.truces.enter(self.me, zone, confirmed=True)

    def pick(self, quest_id, step, options):
        loyal = [o for o in options if o["lean"] == self.lean]
        return self.rng.choice(loyal or options)["id"]

    def story(self, mandatory, most):
        """Quêtes ouvertes cette semaine. Une quête principale refusée pour son niveau alors qu'aucune autre n'est jouable : personne ne doit voir cela."""
        world = world_at(self.results, self.closing, min(52, self.week))
        tale, rows = self.data["story"].story, self.data["quests"]
        for _ in range(most):
            state = replace(self.state, level=self.e.level(self.me))
            reasons = {q: tale.refusal(state, q, world) for q in self.quests if bool(rows[q]["mandatory"]) == mandatory}
            ready = [q for q, why in reasons.items() if why is None]
            if not ready:
                if mandatory and "Niveau insuffisant" in reasons.values():
                    self.stuck.append((self.day, sorted(q for q, why in reasons.items() if why == "Niveau insuffisant")))
                return
            if not self.spend("main" if mandatory else "side"):
                return
            quest = ready[0]
            self.state = play_quest(tale, state, quest, world, self.pick)
            self.quests.remove(quest)
            self.go(self.data["scripts"][quest]["steps"][-1]["zone_id"])
            self.e.tell(self.me, "quest", quest)
            choice = self.ballot.get(quest)
            if choice and self.day <= self.data["events"][self.data["choices"][choice]["event_id"]]["end_day"]:
                self.e.tell(self.me, "vote", choice)

    def main(self):
        self.story(True, 3)

    def side(self):
        self.story(False, 2)

    def event(self):
        for row in self.data["events"].values():
            if row["start_day"] <= self.today <= row["end_day"] and self.spend("event"):
                self.w.apply(self.g.wardrobe.attended, self.me, row["id"])

    def mission(self):
        week = min(52, self.week)
        rows = [m for m in self.data["missions"].values() if m["when"] is None and m["weeks"][0] <= week <= m["weeks"][1] and m["min_level"] <= self.e.level(self.me)]
        fresh = [m for m in rows if m["id"] not in self.e.done(self.me, "mission")] or rows
        if fresh and self.rng.random() < .6 and self.spend("mission"):
            row = self.rng.choice(fresh)
            self.go(row["zone_id"])
            self.w.apply(self.g.missions.finish, self.me, row["id"], row["party"])

    def dungeon(self):
        """Un donjon le plus souvent à plusieurs. Une personne très forte retente aussi sans aide ceux qu'elle n'a pas encore finis ainsi."""
        level, opened = self.e.level(self.me), [d for d, row in self.data["dungeons"].items() if row["opens_week"] <= self.week]
        fights = self.data["fights"]
        ready = [d for d in opened if fights[d]["recommended_level"] <= level + 1 and self.locks.get(d, 0) <= self.w.now]
        if not ready or self.rng.random() > self.delve:
            return
        raid = [d for d in ready if fights[d]["group_min"] > 1 and "raid" in self.does]
        if raid and self.spend("raid"):
            return self.finish(raid[0], *((6, self.rng.random() < SIX) if self.strong else (8, True)))
        solo = [d for d in ready if fights[d]["group_min"] == 1 and d not in self.e.done(self.me, "alone") and fights[d]["recommended_level"] <= level - 2]
        if self.strong and solo and self.spend("dungeon"):
            door = self.rng.choice(solo)
            return self.finish(door, 1, self.rng.random() < ALONE.get(door, ALONE_ELSE))
        group = [d for d in ready if fights[d]["group_min"] == 1]
        if group and self.spend("dungeon"):
            fresh = [d for d in group if d not in self.e.done(self.me, "dungeon")]
            self.finish(self.rng.choice(fresh or group), 3, True)

    def finish(self, dungeon, people, won):
        if not won:
            return self.w.apply(self.g.hunt.fell, self.me)
        self.locks[dungeon] = self.w.now + self.data["fights"][dungeon]["loot_lock_h"]
        crew = [self.me] + ["c:ami%d" % i for i in range(1, people)]
        self.runs += 1
        run = SimpleNamespace(id="r%d" % self.runs, dungeon=dungeon, members=crew, present=(self.me,), story=False, at=self.w.now - .4, defeats=0 if self.rng.random() < .3 else 1)
        self.w.apply(self.g.expeditions.firsts.record, run, self.w.now, {self.me: "blade"})      # même ordre que `Expeditions.settle` ; l'arme ne change que le butin
        self.e.run(run)

    def crossing(self):
        if self.rng.random() < .15 and self.spend("crossing"):
            self.e.tell(self.me, "crossing", self.rng.choice(sorted(self.data["crossings"])))

    def ruin(self):
        todo = [r for r in self.data["ruins"] if r not in self.e.done(self.me, "ruin")]
        if todo and self.rng.random() < .3 and self.spend("ruin"):
            stone = self.rng.choice(todo)
            self.go(self.data["ruins"][stone]["zone_id"])
            self.e.tell(self.me, "ruin", stone)

    def recipe(self):
        if self.rng.random() < .25 and self.spend("recipe"):
            self.w.apply(self.e.fact, self.me, "recipe", self.rng.choice(sorted(self.data["recipes"])))

    def birth(self):
        if self.rng.random() < .03 and self.spend("birth"):
            self.w.apply(self.e.fact, self.me, "birth", self.rng.choice(sorted(self.data["families"])))

    def creature(self):
        level = self.e.level(self.me)
        wild = [c["id"] for c in self.data["creatures"].values() if c["disposition"] in ("hostile", "neutral") and level - 4 <= c["level"] <= level + 1]
        for _ in range(min(120, int(max(0, self.left) / 60 * KILLS_H))):       # au-delà de cent, le serveur ne compte plus
            self.e.creature(self.me, self.rng.choice(wild))

    # -- ce qu'il en reste ------------------------------------------------------
    def story_of(self):
        e, me = self.e, self.me
        at = lambda week: self.levels[week * 7 - self.first - 1] if week * 7 > self.first else (None, None)
        return {"niveau": [at(w)[0] for w in WEEKS_SHOWN], "plaques": [at(w)[1] for w in WEEKS_SHOWN], "exploits": len(e.done(me, "feat")), "fil": e.rank(me)["name"], "nœuds": len(e.done(me, "knot")),
                "villes": len(e.done(me, "patch")), "tenues": sum(who == me for who, _ in self.g.outfits.owned), "titres": sum(e.meets(me, t["source"]) for t in e.titles.values()),
                "quêtes": len(self.state.done), "bloquée": len(self.stuck), "niveau 24 au jour": next((self.first + n for n, (level, _) in enumerate(self.levels, 1) if level == 24), None)}


def middle(rows):
    """Valeur médiane de chaque mesure sur plusieurs vies. Le fil n'est pas un nombre : on garde celui de la vie du milieu."""
    out = {}
    for key in rows[0]:
        got = [r[key] for r in rows]
        if key in ("niveau", "plaques"):
            out[key] = [None if None in column else round(median(column)) for column in zip(*got)]
        elif key == "fil":
            out[key] = sorted(rows, key=lambda r: r["exploits"])[len(rows) // 2]["fil"]
        else:
            out[key] = None if None in got else round(median(got))
    return out


def simulate(tries=5, kinds=PEOPLE):
    data, rules = check.load(), Rules.load()
    return {kind: middle([Life(data, rules, kind, seed).year().story_of() for seed in range(tries)]) for kind in kinds}


def lines(result):
    """Tableau : niveau, puis plaques entières, semaine après semaine."""
    yield "| Qui | " + " | ".join("Sem. %d" % w for w in WEEKS_SHOWN) + " | Exploits | Fil | Nœuds | Villes | Tenues | Titres | Quêtes | Niveau 24 |"
    yield "|---|" + "---:|" * (len(WEEKS_SHOWN) + 1) + "---|" + "---:|" * 6
    for kind, r in result.items():
        weeks = ["" if level is None else "%d (%d)" % (level, plates) for level, plates in zip(r["niveau"], r["plaques"])]
        day = r["niveau 24 au jour"]
        yield "| " + " | ".join(map(str, (kind.capitalize(), *weeks, r["exploits"], r["fil"], r["nœuds"], r["villes"], r["tenues"], r["titres"], r["quêtes"], "jour %d" % day if day else ""))) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("essais", nargs="?", type=int, default=5)
    parser.add_argument("--json", metavar="fichier")
    args = parser.parse_args()
    found = simulate(args.essais)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(found, f, ensure_ascii=False, indent=2)
    print("\n".join(lines(found)))
    stuck = [k for k, r in found.items() if r["bloquée"]]
    raise SystemExit("Bloquée dans l'histoire : " + ", ".join(stuck) if stuck else 0)
