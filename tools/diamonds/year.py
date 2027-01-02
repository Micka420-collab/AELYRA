"""Une année de diamants, jouée par des personnes artificielles et quelques robots.

    python -m tools.diamonds.year [équipes de trois] [jours] [--graine n] [--json fichier]

Chaque parole passe par le vrai jeu : groupe devant la porte, accord de chacun,
combats rendus par un serveur de zone, puis bourse et vitrine. Seules la chance de
réussir (mesurée par `measure.py`), les heures de jeu et les envies sont
supposées : le résultat compare des réglages, il ne prédit pas de vrais joueurs.
"""
import argparse
from collections import Counter, defaultdict
import json
from math import exp, log
from random import Random
from statistics import median

from ..combat.bots import make
from ..estate.game import Game
from ..estate.world import Refused, Rules
from .catalog import Catalog
from .desk import Desk

# part des équipes, adresse, heures par jour, jours de jeu, part des jours où l'on donne sa parole
PEOPLE = {"flâneuse": (.40, .60, .7, .55, .30), "régulière": (.34, .75, 1.5, .80, .55), "passionnée": (.16, .87, 3.2, .97, .85), "experte": (.05, .95, 3.2, .97, .95), "machine": (.05, 1.0, 20, 1.0, 1.0)}
CLASSES = ("blade", "staff", "bow")
MARKS = (30, 91, 182, 365)                 # jours où l'on relève les comptes


def chance(success, skill):
    """Chance de tenir, entre les deux adresses mesurées (.75 et .95) et un peu au-delà, sans jamais être sûre."""
    logit = lambda p: log(min(.99, max(.01, p / 100)) / (1 - min(.99, max(.01, p / 100))))
    expert, usual = map(logit, success)
    return 1 / (1 + exp(-(usual + (expert - usual) * (skill - .75) / .2)))


class Person:
    def __init__(self, i, kind, rng, objects):
        self.id, self.kind, self.cls = "c:%s%03d" % (kind[0], i), kind, CLASSES[i % 3]
        _, self.skill, self.hours, self.play, self.swear = PEOPLE[kind]
        self.played, self.first, self.taste = 0.0, None, rng.sample(objects, len(objects))


class Year:
    def __init__(self, teams=20, seed=3, catalog=None, people=PEOPLE, open_all=True):
        raw = (catalog or Catalog.load()).raw
        if open_all:                               # vitrine ouverte et objets finis, pour cette simulation seulement
            raw = {**raw, "open": True, "status": "open", "objects": [{**x, "state": "approved"} for x in raw["objects"]]}
        self.g, self.rng, self.n = Game(Rules.load(), seed, b"simulation-diamants-secret-public"), Random(seed), 0
        self.w, self.x, self.d = self.g.world, self.g.expeditions, Desk(self.g, Catalog(raw))
        self.c, self.teams, self.days, self.marks = self.d.c, [], 0, {}
        kinds = [k for k, row in people.items() for _ in range(max(1, round(row[0] * teams)))]
        for t, kind in enumerate(kinds):
            self.teams.append([Person(3 * t + i, kind, self.rng, list(self.c.objects)) for i in range(3)])
        self.people = [p for team in self.teams for p in team]
        self.sheets, self.by = {}, {p.id: p for p in self.people}
        self.x.sheet = lambda who: self.sheet(self.by[who])
        self.tried, self.kept = Counter(), Counter()
        for p in self.people:
            self.w.levels[p.id] = 1
        for choice, outcome in {(d["versions"]["choice_id"], d["versions"]["default"]) for d in self.x.ref.dungeons.values() if "versions" in d}:
            self.w.apply(self.x.decide, choice, outcome)

    def sheet(self, p):
        key = p.cls, self.w.levels[p.id]
        if key not in self.sheets:
            self.sheets[key] = make(self.x.ref, *key, "common")
        return self.sheets[key]

    def ask(self, desk, who, command, *args):
        self.n += 1
        return desk.do("%d:k%d" % (self.w.now // 24, self.n), who, command, *args)

    # -- une journée ----------------------------------------------------------------------
    def day(self):
        for p in self.people:
            p.today = self.rng.random() < p.play
            if p.today:
                p.played += p.hours
                self.w.levels[p.id] = min(24, 1 + int(p.played ** .5))
                doors = {d for d, row in self.x.ref.dungeons.items() if row["recommended_level"] <= self.w.levels[p.id]}
                if doors - self.x.cleared.get(p.id, frozenset()):      # la première fois se joue sans rien promettre
                    self.w.note(self.x.cleared, p.id, frozenset(doors))
        ready = [p for p in self.people if p.today and self.rng.random() < p.swear and self.d.vows.reserve(p.id)[0]]
        teams, spare = [], []
        for team in self.teams:
            here = [p for p in team if p in ready]
            if len(here) == 3:
                teams.append(here)
            else:
                spare += here
        self.rng.shuffle(spare)                    # les autres se trouvent devant la porte, sans se connaître
        teams += [spare[i:i + 3] for i in range(0, len(spare) - 2, 3)] + [[p] for p in spare[len(spare) - len(spare) % 3:] if p.skill > .8]
        for team in teams:
            while all(self.d.vows.reserve(p.id)[0] for p in team) and self.swear(team) and self.rng.random() < .5:
                pass
        for p in self.people:
            if p.today:
                self.shop(p)
        self.w.advance(24)
        self.g.hunt.worn.clear()                   # chacun répare en rentrant
        self.d.hourly()
        self.w.forget()
        self.days += 1
        if self.days in MARKS:
            self.marks[self.days] = {p.id: (self.earned(p), sum(a == p.id for a, _ in self.d.showcase.owned)) for p in self.people}

    def choose(self, team):
        """La parole qui rapporte le plus à ce groupe, d'après ce que chacun en sait."""
        best, skill = (0, None, None, 0), sum(p.skill for p in team) / len(team)
        for door in set.intersection(*(set(self.x.cleared.get(p.id, ())) for p in team)):
            d = self.x.ref.dungeons[door]
            for word in self.d.vows.offered(door):
                parts = self.c.words[word]["parts"]
                need = 1 if "alone" in parts else d["group_target"] - ("one_less" in parts)
                gain = sum((p.id, door, word) not in self.d.vows.held for p in team[:need])
                if need > len(team) or 2 * gain < need:
                    continue
                hope = chance(self.c.doors[door]["success"][word], skill)
                if (hope * gain * self.c.pays[door][word], door, word, need) > best:
                    best = (hope * gain * self.c.pays[door][word], door, word, need)
        return best[1:], skill

    def swear(self, team):
        (door, word, n), skill = self.choose(team)
        if door is None:
            return False
        team, d = team[:n], self.x.ref.dungeons[door]
        for p in team:
            self.g.truces.enter(p.id, d["entrance_zone_ids"][0], confirmed=True)
            self.g.truces.set_party(p.id, "p" + team[0].id if n > 1 else None)
        for p in team[1:]:
            self.ask(self.g, p.id, "dungeon.ready", door, word)
        rid = self.ask(self.g, team[0].id, "dungeon.enter", door, False, word)
        run, good = self.x.runs[rid], self.rng.random() < chance(self.c.doors[door]["success"][word], skill)
        self.tried[door, word] += 1
        while run.over is None:
            fight = self.w.apply(self.x.begin, rid, True)["fight"]
            if good:
                self.w.apply(self.x.settle, rid, fight, True, self.d.vows.limit(run) / len(run.rooms) - 1, {}, {p.id: [0, 0] for p in team})
            else:                                  # un seul faux pas suffit ; le groupe rentre et réessaiera un autre jour
                self.w.apply(self.x.settle, rid, fight, False, 90, {}, {p.id: [1, 1] for p in team})
                for p in team:
                    self.ask(self.g, p.id, "dungeon.leave")
        self.kept[door, word] += good
        for p in team:                             # on se quitte en sortant : demain, ce seront peut-être d'autres gens
            self.g.truces.set_party(p.id, None)
        return True

    def shop(self, p):
        """Achète ce dont on rêve, dès qu'on a de quoi. On ne change pas d'avis : cela suffit pour comparer des prix."""
        wish = next((i for i in p.taste if (p.id, i) not in self.d.showcase.owned), None)
        if wish and self.d.purse.balance(p.id)["earned"] >= self.c.objects[wish]["price"]:
            self.g.truces.enter(p.id, self.c.place["zone_id"])
            self.ask(self.d, p.id, "gem.buy", wish, self.c.objects[wish]["price"], 0)
            p.first = p.first or self.days + 1

    def run(self, days):
        for _ in range(days):
            self.day()
        bad = self.d.audit() + self.w.audit()
        if bad:
            raise AssertionError(bad[:3])
        return self

    # -- relevé -------------------------------------------------------------------------------
    def earned(self, p):
        return sum(self.d.purse.lots[lot]["count"] for lot in self.d.purse.of.get(p.id, ()))

    def table(self):
        out = {}
        for kind in PEOPLE:
            people = [p for p in self.people if p.kind == kind]
            if not people:
                continue
            kept = [self.d.vows.record.get(p.id, (0, 0, 0)) for p in people]
            out[kind] = {"people": len(people), "diamonds": {day: median(rows[p.id][0] for p in people) for day, rows in self.marks.items()}, "objects": {day: median(rows[p.id][1] for p in people) for day, rows in self.marks.items()},
                         "first_object_day": median(p.first or 9999 for p in people), "given": median(x[0] for x in kept), "kept": median(x[1] for x in kept), "most": max(self.earned(p) for p in people)}
        return out


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("teams", nargs="?", type=int, default=20)
    a.add_argument("days", nargs="?", type=int, default=365)
    a.add_argument("--graine", type=int, default=3)
    a.add_argument("--json")
    a = a.parse_args()
    y = Year(a.teams, a.graine).run(a.days)
    t = y.table()
    stock = defaultdict(int)
    for row in y.c.pays.values():
        for word, n in row.items():
            stock["weekly" if y.c.words[word]["weekly"] else "always"] += n
    print("En réserve dans le jeu : %d diamants toujours proposés, %d au fil des semaines. Toute la vitrine coûte %d diamants.\n" % (stock["always"], stock["weekly"], sum(x["price"] for x in y.c.objects.values())))
    print("%-12s %5s  %s  %s  %9s %7s %7s %7s" % ("", "pers.", "".join("%6s" % ("j%d" % m) for m in MARKS), "".join("%6s" % ("o%d" % m) for m in MARKS), "1er objet", "données", "tenues", "maximum"))
    for kind, r in t.items():
        print("%-12s %5d  %s  %s  %9s %7d %7d %7d" % (kind, r["people"], "".join("%6d" % r["diamonds"].get(m, 0) for m in MARKS), "".join("%6d" % r["objects"].get(m, 0) for m in MARKS), "jour %d" % r["first_object_day"] if r["first_object_day"] < 9999 else "jamais", r["given"], r["kept"], r["most"]))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=1)
