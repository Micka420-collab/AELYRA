"""Une année d'élevage jouée par des éleveurs artificiels.

    python -m tools.estate.simulate [éleveurs] [jours]

Ce ne sont pas de vrais joueurs : le résultat sert à repérer un rythme absurde
ou une source d'or trop forte, pas à prouver que c'est amusant.
"""
import sys

from .check import varieties
from .game import Game
from .world import Refused, Rules

HOURS = (0, 1.5, 3)            # trois passages par jour


class Breeder:
    """Un joueur patient qui veut compléter une espèce."""

    def __init__(self, rules, family, seed, ride_h):
        self.g, self.me, self.n, self.family, self.ride_h = Game(rules, seed), "c:sim", 0, family, ride_h
        self.w = self.g.world
        self.w.levels[self.me] = 30
        self.w.grant(self.me, 100000, [("song_lure", 999), ("pen_course", 200), ("pen_shelter", 200), ("lineage_pollen", 999), *((f, 9999) for f in rules.feeds)])
        self.pen = self.do("estate.buy", "plot_orea_heights_pen_01")
        for _ in range(2):
            self.do("estate.upgrade", self.pen)
        self.seen, self.births, self.products, self.first, self.idle = {}, 0, 0, {}, 0
        self.fam = rules.families[family]
        self.rank = {s["id"]: i for i, s in enumerate(self.fam["strains"], 1)}

    def do(self, command, *args):
        self.n += 1
        return self.g.do("%d:k%d" % (self.w.now // 24, self.n), self.me, command, *args)

    def attempt(self, command, *args):
        try:
            return self.do(command, *args)
        except Refused:
            return None

    def note(self):
        for a in self.g.herd.animals.values():
            coat = tuple(sorted(a.coat, key=self.rank.get))
            if coat not in self.seen:
                self.seen[coat] = self.w.now / 24
            for s in coat:
                self.first.setdefault(self.rank[s], self.w.now / 24)

    def value(self, a):
        """Garde les souches rares, les reproducteurs encore fertiles et le sexe qui manque."""
        others = [x for x in self.g.herd.animals.values() if x is not a]
        alone = not any(x.sex == a.sex for x in others)
        blood = sum(self.g.herd.kinship(a.id, x.id) for x in others)
        return max(self.rank[s] for s in a.coat) * 8 + (self.fam["litters_max"] - a.litters) * 4 + alone * 30 - blood * 12

    def day(self):
        herd = self.g.herd
        for gap in HOURS:
            self.w.advance(gap)
            for a in list(herd.animals.values()):
                self.attempt("animal.care", a.id)
                herd_now = herd.animals[a.id]
                while herd_now.gauges["satiety"] < 66 and self.attempt("animal.feed", a.id, self.fam["diet"][0]) is None and herd_now.gauges["satiety"] < 66:
                    pass
                self.products += self.attempt("animal.collect", a.id) or 0
        for a in list(herd.animals.values())[:3]:
            try:
                self.w.apply(herd.rode, self.me, a.id, self.ride_h / 3)
            except Refused:
                pass
        for _ in range(3):
            pen = herd.pens[self.pen]
            if sum(life > 0 for _, life in pen.objects.values()) < 6:
                self.attempt("pen.object", self.pen, "pen_course" if self.n % 2 else "pen_shelter")
        size = self.fam["places"]
        # Fait de la place : les moins utiles repartent dans la nature.
        ranked = sorted((a for a in herd.animals.values() if a.pregnancy is None), key=self.value)
        if self.idle > 6 and ranked:          # tous parents ou du même sexe : du sang neuf
            self.attempt("animal.release", ranked.pop(0).id)
            self.idle = 3
        while sum(size for _ in herd.animals) > 14 - 2 * size and ranked:
            self.attempt("animal.release", ranked.pop(0).id)
        for a in list(herd.animals.values()):
            if a.pregnancy and self.w.now >= a.pregnancy[0]:
                self.births += len(self.attempt("animal.birth", a.id) or ())
            if a.pen is None:
                self.attempt("animal.move", a.id, self.pen)
        self.note()
        if len(herd.animals) * size <= 14 - 3 * size or self.idle > 2:
            got = self.attempt("animal.tame", self.family, "song_lure")
            if got:
                self.attempt("animal.move", got, self.pen)
        mums = [a for a in herd.animals.values() if a.sex == "F"]
        dads = [a for a in herd.animals.values() if a.sex == "M"]

        def interest(pair):
            known = {self.rank[s] for a in pair for s in a.coat}
            awake = sum(set(w["needs"]) <= known and w["strain"] not in self.first for w in herd.m["strains"]["awakenings"])
            new = sum(tuple(sorted((x, y), key=self.rank.get)) not in self.seen for x in pair[0].coat for y in pair[1].coat)
            return awake * 10 + new
        for pair in sorted(((m, d) for m in mums for d in dads), key=interest, reverse=True):
            if interest(pair) and self.attempt("animal.breed", pair[0].id, pair[1].id, True) is not None:
                self.idle = -1
        self.idle += 1
        self.w.advance(24 - sum(HOURS))


def year(rules, family, seed, days, ride_h=1.5):
    b = Breeder(rules, family, seed, ride_h)
    for _ in range(days):
        b.day()
    bad = b.w.audit()
    if bad:
        raise AssertionError(bad)
    return b


def middle(values):
    values = sorted(values, key=lambda v: float("inf") if v is None else v)
    return values[len(values) // 2]


def show(v):
    return "jamais" if v is None else "%d j" % v


def main(argv):
    n, days = (int(argv[0]) if argv else 5), (int(argv[1]) if len(argv) > 1 else 365)
    rules = Rules.load()
    print("%d éleveurs artificiels par espèce, %d jours, un seul grand enclos. Valeurs médianes." % (n, days))
    print("%-18s %9s %10s %10s %10s %12s" % ("espèce", "robes/21", "naissances", "5e souche", "6e souche", "or/jour max"))
    for f in ("fold_hare", "caravan_beast", "sylvarque", "star_lynx"):
        runs = [year(rules, f, 100 + i, days) for i in range(n)]
        price = (rules.items[rules.families[f]["product"]["item_id"]]["npc_reference_gold"] or 0) * rules.economy["supply"]["npc_buyback_max_fraction"]
        print("%-18s %9d %10d %10s %10s %12.1f" % (f, middle([len(b.seen) for b in runs]), middle([b.births for b in runs]), show(middle([b.first.get(5) for b in runs])),
                                                      show(middle([b.first.get(6) for b in runs])), middle([b.products * price / days for b in runs])))
        assert all(set(b.seen) <= set(varieties(rules.families[f])) for b in runs)


if __name__ == "__main__":
    main(sys.argv[1:])
