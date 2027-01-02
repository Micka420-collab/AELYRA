"""Banc d'équilibrage : duels entre classes et donjons selon la taille du groupe.

    python -m tools.combat.balance duels --runs 40
    python -m tools.combat.balance donjons --runs 20 --only dg_breach
    python -m tools.combat.balance equipe --runs 40      # boss seulement : ensemble, ou chacun pour soi
    python -m tools.combat.balance ages --runs 10        # chaque créature sauvage, jeune, adulte, de longue date, doyenne
    python -m tools.combat.balance ajuster --runs 40     # propose un réglage par classe
    python -m tools.combat.balance duels --parfaits      # anciens robots, sans hésitation
    python -m tools.combat.balance donjons --trempes 5   # tout le monde a trempé ses pièces à fond

Les réglages mesurés ici se changent dans les données, sans toucher au code :
`combat.json` (versus) pour les duels, `dungeons.json` (scaling) pour les groupes.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from statistics import mean, median

from .bots import Bot, make
from .engine import Combat, Rng
from .simulate import dungeon_run, fight, ref

SPREAD = .15
CLASSES = ("blade", "axe", "staff", "necromancer", "bow")
# Donjon : niveau et équipement conseillés, puis « très fort ».
LEVELS = {"dg_underways": (4, "uncommon", 6, "rare"), "dg_memory_gallery": (8, "rare", 12, "legendary"), "dg_absent_house": (11, "epic", 13, "legendary"),
          **{"dg_low_sluices/district_" + v: (10, "epic", 12, "legendary") for v in ("saved", "moved", "deep_port", "flooded")},
          "dg_oath_registry": (13, "epic", 15, "legendary"), "dg_rusted_anchor": (15, "rare", 17, "legendary"), "dg_mute_furnace": (16, "rare", 18, "legendary"),
          "dg_halmyre_gate": (18, "epic", 20, "legendary"), "dg_cut_bridge": (18, "epic", 20, "legendary"), "dg_dead_beacon": (18, "epic", 20, "legendary"),
          "dg_breach": (20, "epic", 20, "legendary"), "dg_thousand_names": (20, "epic", 22, "legendary")}
RAID = ("blade", "axe", "staff", "staff", "bow", "necromancer")
GROUPS = [("seul", None, .75), ("seul très fort", None, .95), ("duo", ("blade", "staff"), .75), ("trio débutant", ("blade", "staff", "bow"), .5), ("trio", ("blade", "staff", "bow"), .75),
          ("trio expert", ("blade", "staff", "bow"), .95), ("trio sans soigneur", ("axe", "blade", "necromancer"), .75), ("quatuor", ("blade", "staff", "bow", "necromancer"), .75),
          ("quatuor débutant", ("blade", "staff", "bow", "necromancer"), .5)]
RAIDS = [("quatre", ("blade", "staff", "bow", "necromancer"), .75), ("six débutants", RAID, .5), ("six", RAID, .75), ("six experts", RAID, .95), ("huit", RAID + ("bow", "blade"), .75)]

# Même niveau, même équipement, même adresse : seule change la façon de jouer ensemble.
TEAMS = [("ensemble", ("blade", "staff", "bow"), True), ("chacun pour soi", ("blade", "staff", "bow"), False), ("ensemble, hache", ("axe", "staff", "necromancer"), True),
         ("sans tank", ("bow", "staff", "necromancer"), True), ("sans soigneur", ("blade", "axe", "bow"), True), ("duo", ("blade", "staff"), True),
         ("quatuor", ("blade", "staff", "bow", "necromancer"), True), ("quatuor, chacun pour soi", ("blade", "staff", "bow", "necromancer"), False)]
RAID_TEAMS = [("ensemble", RAID, True), ("chacun pour soi", RAID, False), ("sans tank", ("bow", "necromancer", "staff", "staff", "bow", "necromancer"), True),
              ("sans soigneur", ("blade", "axe", "axe", "bow", "bow", "necromancer"), True)]


def boss_run(args):
    dungeon, classes, team, skill, seed, human = args
    dungeon, _, outcome = dungeon.partition("/")
    d, room = ref().dungeons[dungeon], ref().encounters(dungeon, outcome or None)[-1]
    level, rarity = LEVELS[args[0]][:2]
    out = fight([(c, level, rarity, skill) for c in classes], [(s["creature_id"], s["count"]) for s in room["spawn"]], seed, d["arena_radius_m"],
                *ref().group_scaling(dungeon, len(classes)), human=human, team=team, rule=room.get("rule"))
    return out["win"], out["time"]


def teams(pool, runs, human, only=None, groups=None, skill=.75):
    out = {}
    for d in only or LEVELS:
        for name, classes, team in RAID_TEAMS if ref().dungeons[d.partition("/")[0]]["group_min"] > 1 else TEAMS:
            if groups and name not in groups:
                continue
            rows = list(pool.map(boss_run, [(d, classes, team, skill, s + 1, human) for s in range(runs)], chunksize=2))
            won = [t for ok, t in rows if ok]
            out[d, name] = mean(ok for ok, _ in rows), round(median(won) / 60, 1) if won else None
        print("%-24s" % d[3:] + "  ".join("%s %.0f %%" % (n, 100 * v[0]) for (k, n), v in out.items() if k == d), flush=True)
    return out


def duel(args):
    """Rend 1 si `a` gagne, 0 si `b` gagne, un demi si personne ne tombe en trois minutes."""
    a, b, level, rarity, skill, seed, human, classes = args
    r = ref()
    if classes is not None:
        r.combat["versus"]["classes"] = classes
    f = Combat(r, seed, arena=16)
    f.versus = lambda x, y: True
    side = 5 if seed % 2 else -5                       # aucun camp n'est favorisé
    first, second = (a, b) if seed % 2 else (b, a)     # ni l'ordre d'entrée
    units = [f.add_player(make(r, first, level, rarity), -5, 0), f.add_player(make(r, second, level, rarity), 5, 0)]
    # Deux personnes n'ont jamais la même adresse : chacune s'écarte un peu de la valeur demandée.
    draw = Rng(seed * 7919 + 17)
    bots = [Bot(f, u, min(1, max(0, skill + human * SPREAD * (2 * draw.next() - 1))), seed + i * 9, duel=True, human=human) for i, u in enumerate(units)]
    while all(u.alive for u in units) and f.now < 180:
        for z in bots:
            z.think()
        f.step()
    mine, other = units if side == 5 else units[::-1]
    return .5 if mine.alive == other.alive else float(mine.alive), f.now


def duels(pool, runs, human, levels=((10, "rare"), (20, "epic")), skill=.75, classes=None, seed=0):
    out = {}
    for level, rarity in levels:
        table = {}
        for i, a in enumerate(CLASSES):
            for b in CLASSES[i + 1:]:
                rows = list(pool.map(duel, [(a, b, level, rarity, skill, s, human, classes) for s in range(seed, seed + runs)], chunksize=4))
                table[a, b] = mean(r[0] for r in rows), median(r[1] for r in rows), mean(r[0] == .5 for r in rows)
        out[level] = table
    return out


def ages(pool, runs, human, skill=.75, only=None):
    """Chaque créature sauvage, à chaque âge : une personne de son niveau, puis deux. Rend la part de victoires et la durée."""
    r, out = ref(), {}
    wild = [c for c in only or sorted(r.creature_combat) if not r.creature_combat[c]["boss"]]
    for age in r.ages:
        for name, classes in (("seul", None), ("à deux", ("blade", "staff"))):
            jobs = []
            for c in wild:
                lv = r.creatures[c]["level"]
                gear = "common" if lv < 3 else "uncommon" if lv < 8 else "rare" if lv < 14 else "epic"
                jobs += [([(k, lv, gear, skill) for k in classes or (CLASSES[s % 5],)], [(c + "/" + age, 1)], s + 1, 16, 1.0, 1.0, 240, human) for s in range(runs)]
            rows = list(pool.map(spar, jobs, chunksize=4))
            for i, c in enumerate(wild):
                mine = rows[i * runs:(i + 1) * runs]
                out[c, age, name] = mean(x["win"] for x in mine), median(x["time"] for x in mine)
            won, took = [out[c, age, name][0] for c in wild], [out[c, age, name][1] for c in wild]
            print("%-7s %-7s victoires %3.0f %% (pire %3.0f %%, %s)   durée médiane %3.0f s" % (age, name, 100 * mean(won), 100 * min(won), wild[won.index(min(won))], median(took)), flush=True)
    return out


def spar(args):
    return fight(*args[:7], human=args[7])


def average(table, a):
    return mean(table[a, b][0] if (a, b) in table else 1 - table[b, a][0] for b in CLASSES if b != a)


def fit(pool, runs, human, rounds=14, step=.5, dealt=(.6, 1.8), taken=(.8, 1.25)):
    """Cherche des réglages par classe qui rapprochent chaque moyenne de 50 %. Propose, n'écrit rien.

    Les dégâts reçus bougent peu : une classe trop dure à tuer gâcherait les combats de groupe."""
    old = ref().combat["versus"].get("classes", {})
    now = {c: dict(old.get(c, {"dealt": 1, "taken": 1})) for c in CLASSES}
    best = None
    for i in range(rounds):
        out = duels(pool, runs, human, classes=now)
        off = {c: mean(average(t, c) for t in out.values()) - .5 for c in CLASSES}
        worst = max(abs(x) for x in off.values())
        print("essai %d, écart le plus grand %.0f points" % (i + 1, 100 * worst), {c: (round(v["dealt"], 3), round(v["taken"], 3)) for c, v in now.items()}, flush=True)
        if best is None or worst < best[0]:
            best = worst, {c: {k: round(v, 2) for k, v in row.items()} for c, row in now.items()}
        pull = step / (1 + i / 4)
        for c, gap in off.items():
            now[c]["dealt"] = min(dealt[1], max(dealt[0], now[c]["dealt"] * (1 - pull * gap)))
            now[c]["taken"] = min(taken[1], max(taken[0], now[c]["taken"] * (1 + pull * gap / 2)))
    print("\nÀ recopier dans combat.json, versus, classes :\n" + json.dumps(best[1], ensure_ascii=False))


def show_duels(out):
    for level, table in out.items():
        print("\nNiveau %d, victoires de la ligne contre la colonne" % level)
        print(" " * 12 + "".join("%12s" % c for c in CLASSES) + "     moyenne")
        for a in CLASSES:
            row = [None if a == b else table[a, b][0] if (a, b) in table else 1 - table[b, a][0] for b in CLASSES]
            print("%-12s" % a + "".join("%12s" % ("" if x is None else "%.0f %%" % (100 * x)) for x in row) + "%11.0f %%" % (100 * mean(x for x in row if x is not None)))
        print("durée médiane %.0f s, sans vainqueur après trois minutes %.0f %%" % (median(v[1] for v in table.values()), 100 * mean(v[2] for v in table.values())))


def dungeons(pool, runs, human, only=None, groups=None, tries=1, tempers=0):
    out = {}
    for d in only or LEVELS:
        level, rarity, strong, best = LEVELS[d]
        for name, classes, skill in RAIDS if ref().dungeons[d.partition("/")[0]]["group_min"] > 1 else GROUPS:
            if groups and name not in groups:
                continue
            lv, gear = (strong, best) if "fort" in name else (level, rarity)
            gear += "+%d" % tempers
            jobs = [([(c, lv, gear, skill) for c in classes or (CLASSES[s % 5],)], d, s + 1, human, tries) for s in range(runs)]
            rows = list(pool.map(dungeon_run, jobs, chunksize=1))
            won = [r for r in rows if r["clear"]]
            out[d, name] = mean(r["clear"] for r in rows), round(median(r["time"] for r in won) / 60, 1) if won else None
            print("%-30s %-20s %4.0f %%  %s" % (d[3:], name, 100 * out[d, name][0], "" if not won else "%.1f min" % out[d, name][1]), flush=True)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("duels", "donjons", "equipe", "ages", "ajuster"))
    p.add_argument("--runs", type=int, default=20)
    p.add_argument("--only", nargs="*")
    p.add_argument("--groupes", nargs="*")
    p.add_argument("--essais", type=int, default=1, help="essais permis par donjon, avec retour au point de passage")
    p.add_argument("--parfaits", action="store_true", help="robots sans hésitation ni malentendu")
    p.add_argument("--adresse", type=float, default=.75, help="adresse des robots en duel, de 0 à 1")
    p.add_argument("--graine", type=int, default=0, help="première graine des duels")
    p.add_argument("--trempes", type=int, default=0, help="trempes par pièce, dans la limite de sa rareté")
    p.add_argument("--json")
    a = p.parse_args()
    human = 0.0 if a.parfaits else 1.0
    with ProcessPoolExecutor() as pool:
        if a.what == "ajuster":
            return fit(pool, a.runs, human)
        if a.what == "duels":
            levels = tuple((lv, "%s+%d" % (rarity, a.trempes)) for lv, rarity in ((10, "rare"), (20, "epic")))
            out = duels(pool, a.runs, human, levels, skill=a.adresse, seed=a.graine)
            show_duels(out)
            flat = {"%d %s/%s" % (lv, *pair): v for lv, t in out.items() for pair, v in t.items()}
        elif a.what == "ages":
            flat = {"%s %s %s" % k: v for k, v in ages(pool, a.runs, human, a.adresse, a.only).items()}
        elif a.what == "equipe":
            flat = {"%s %s" % k: v for k, v in teams(pool, a.runs, human, a.only, a.groupes, a.adresse).items()}
        else:
            flat = {"%s %s" % k: v for k, v in dungeons(pool, a.runs, human, a.only, a.groupes, a.essais, a.trempes).items()}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as h:
            json.dump(flat, h, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
