"""Mesure la difficulté de chaque parole avec des joueurs artificiels, jamais avec de vraies personnes.

    python -m tools.diamonds.measure --temoins                         # quels donjons ont changé depuis la mesure ? Dix secondes
    python -m tools.diamonds.measure --runs 60 --write --only dg_breach  # refait une porte, puis les données ; environ quatre minutes
    python -m tools.diamonds.measure --runs 60 --write                 # refait toutes les portes ; environ trois quarts d'heure
    python -m tools.diamonds.measure --runs 20 --conseille             # et qui vient d'arriver au niveau de la porte ? Trois minutes, sans rien écrire

D'abord la force du lieu, porte par porte : celle où « D'un seul souffle » réussit six
fois sur dix, à mi-chemin entre très bons joueurs et joueurs ordinaires. Ensuite la
réussite de chaque parole à cette force-là. Ce qu'une parole rapporte s'en déduit.

Chacun se bat comme le veut `vows.tempered`, avec tout ce que l'on sait au niveau 24 :
c'est le cas le plus facile, et celui de presque tout le monde au bout d'un an.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean
import time

from ..combat.balance import LEVELS, RAID, sewn
from ..combat.bots import Bot, make
from ..combat.engine import Combat
from ..combat.simulate import LIMIT_S, ref
from .catalog import DATA, Catalog, dump, reached, strict_json
from .vows import tempered

VETERAN = (24, "legendary")
SKILLS = {"ordinaire": .75, "expert": .95}
GROUPS = {"full": (("blade", "staff", "bow"), ("axe", "staff", "necromancer")), "less": (("blade", "staff"), ("axe", "staff")),
          "one": (("blade",), ("axe",), ("staff",), ("necromancer",), ("bow",))}
RAIDS = {"full": (RAID, ("blade", "blade", "staff", "staff", "necromancer", "bow")), "less": (RAID[:-1], ("blade", "blade", "staff", "staff", "bow"))}
TRIES = 3                                  # défaites permises avant que le donjon rejette le groupe


def expedition(job):
    """Un donjon entier, joué comme `Expeditions` le fait : une défaite ramène au dernier point de passage."""
    door, classes, skill, dry, seed, people, weight = job
    r = ref()
    dungeon_id, _, outcome = door.partition("/")
    d, rooms = r.dungeons[dungeon_id], r.encounters(dungeon_id, outcome or None)
    hp, power = r.group_scaling(dungeon_id, len(classes))
    sheets = [tempered(r, make(r, c, *people, tree), d["recommended_level"], weight) for c, tree in zip(classes, sewn(classes))]
    i = start = defeats = falls = drinks = 0
    seconds = 0.0
    while i < len(rooms) and defeats < TRIES:
        if rooms[i]["checkpoint"]:
            start = i
        mark = seed * 101 + i + defeats * 7001
        f = Combat(r, mark, arena=d["arena_radius_m"])
        bots = [Bot(f, f.add_player(s, -9, (k - (len(sheets) - 1) / 2) * 2, potions=0 if dry else d["potions_per_encounter"]), skill, mark + k, human=1.0, team=True) for k, s in enumerate(sheets)]
        n = 0
        for row in rooms[i]["spawn"]:
            for _ in range(row["count"]):
                n += 1
                f.add_creature(r.creature(row["creature_id"], hp_mult=hp, power_mult=power), 3 + n % 2, (n // 2) * (3 if n % 2 else -3))
        while f.outcome() is None and f.now < LIMIT_S:
            for b in bots:
                b.think()
            f.step()
        seconds += f.now
        falls += sum(b.u.falls for b in bots)
        drinks += sum(b.u.drinks for b in bots)
        if f.outcome() == "victory":
            i += 1
        else:
            defeats, i = defeats + 1, start
    return {"clear": i == len(rooms), "defeats": defeats, "falls": falls, "drinks": drinks, "seconds": round(seconds, 1)}


def play(pool, runs, only=None, people=VETERAN, skills=SKILLS, weight=None, say=print):
    """{porte: {groupe: {adresse: {à sec ou non: [expéditions]}}}} ; pour une personne seule, la classe passe avant."""
    out = {}
    for door in LEVELS:
        if only and door.partition("/")[0] not in only:
            continue
        groups = GROUPS if ref().dungeons[door.partition("/")[0]]["group_min"] == 1 else RAIDS
        began, rows = time.time(), {}
        jobs = [(size, name, dry, comps[s % len(comps)], s) for size, comps in groups.items() for name in skills for dry in (False, True) for s in range(runs)]
        facts = pool.map(expedition, [(door, comp, skills[name], dry, s + 1, people, (weight or {}).get(door, 1.0)) for _, name, dry, comp, s in jobs], chunksize=4)
        for (size, name, dry, comp, _), x in zip(jobs, facts):
            rows.setdefault(size, {}).setdefault(name, {}).setdefault("dry" if dry else "free", []).append({**x, "who": comp[0]})
        out[door] = rows
        say("%-28s %4.0f s  " % (door, time.time() - began) + "  ".join("%s %s %d/%d" % (size, name, *(round(100 * mean(x["clear"] for x in rows[size][name][k])) for k in ("free", "dry"))) for size in groups for name in skills))
    return out


def tune(pool, runs, only=None, aim=60, steps=(.7, .8, .9, 1.0), people=VETERAN, say=print):
    """Force du lieu, porte par porte : celle où un groupe au complet finit « d'un seul souffle » `aim` fois sur cent, entre très bons joueurs et joueurs ordinaires."""
    out = {}
    for door in LEVELS:
        dungeon_id = door.partition("/")[0]
        if only and dungeon_id not in only:
            continue
        comps = (GROUPS if ref().dungeons[dungeon_id]["group_min"] == 1 else RAIDS)["full"]
        jobs = [(door, comps[s % len(comps)], skill, False, s + 1, people, weight) for weight in steps for skill in SKILLS.values() for s in range(runs)]
        kept = [x["clear"] and not x["defeats"] for x in pool.map(expedition, jobs, chunksize=4)]
        at = [100 * mean(kept[i * 2 * runs:(i + 1) * 2 * runs]) for i in range(len(steps))]
        best = steps[-1]
        for (w0, y0), (w1, y1) in zip(zip(steps, at), zip(steps[1:], at[1:])):
            if y0 <= aim <= y1:
                best = w0 + (w1 - w0) * (aim - y0) / (y1 - y0 or 1)
                break
        else:
            best = steps[0] if at[0] > aim else steps[-1]
        out[door] = round(best, 2)
        say("%-28s force %.2f   " % (door, out[door]) + "  ".join("%.1f:%.0f" % x for x in zip(steps, at)))
    return out


def advised(pool, runs, force, only=None, say=print):
    """« D'un seul souffle » par un groupe au niveau et à l'équipement conseillés, sous la même force du lieu : autant de chances que les vétérans ? En pourcentage."""
    out = {}
    for door in (d for d in LEVELS if not only or d.partition("/")[0] in only):
        comps = (GROUPS if ref().dungeons[door.partition("/")[0]]["group_min"] == 1 else RAIDS)["full"]
        kept = [x["clear"] and not x["defeats"] for x in pool.map(expedition, [(door, comps[s % len(comps)], skill, False, s + 1, LEVELS[door][:2], force[door]) for skill in SKILLS.values() for s in range(runs)], chunksize=2)]
        out[door] = {name: round(100 * mean(kept[i * runs:(i + 1) * runs])) for i, name in enumerate(SKILLS)}
        say("%-28s niveau %2d %-9s " % (door, *LEVELS[door][:2]) + "  ".join("%s %3d" % x for x in out[door].items()))
    return out


def rate(rows, skill, parts, limit=None):
    """Pourcentage d'expéditions où toutes ces parties ont tenu. Seul, on vient avec une classe qui s'y prête : les deux meilleures comptent."""
    size = "one" if "alone" in parts else "less" if "one_less" in parts else "full"
    facts = rows.get(size, {}).get(skill, {}).get("dry" if "no_drink" in parts else "free", ())
    if not facts:
        return 0.0

    def kept(x):
        said = {"no_defeat": x["defeats"] == 0, "no_fall": x["falls"] == x["defeats"] == 0, "no_drink": x["drinks"] == 0, "one_less": True, "alone": True, "in_time": limit is not None and x["seconds"] <= limit.get(size, 0)}
        return x["clear"] and all(said[p] for p in parts)
    if size == "one":
        by = {who: mean(kept(x) for x in facts if x["who"] == who) for who in {x["who"] for x in facts}}
        return 100 * mean(sorted(by.values())[-2:])
    return 100 * mean(map(kept, facts))


def limits(rows, share=.4):
    """Temps de combat que tient cette part des expéditions de très bons joueurs, arrondi à dix secondes. À moins nombreux, jamais plus du double."""
    out, most = {}, 3600
    for size in ("full", "less"):
        times = sorted(x["seconds"] if x["clear"] else float("inf") for x in rows[size]["expert"]["free"])
        out[size] = round(min(times[int(share * len(times))], most) / 10) * 10
        most = min(most, 2 * out[size])
    return out


def witness(dungeon_id, strength, play=map):
    """Empreinte de quelques expéditions à graine fixe. Dès qu'un combat de ce donjon change, elle change : ce qui a été mesuré avant ne vaut plus."""
    comp = (GROUPS if ref().dungeons[dungeon_id]["group_min"] == 1 else RAIDS)["full"][0]
    jobs = [(door, comp, skill, False, 7, VETERAN, strength / 100) for door in LEVELS if door.partition("/")[0] == dungeon_id for skill in SKILLS.values()]
    return sha256(repr([sorted(x.items()) for x in play(expedition, jobs)]).encode()).hexdigest()[:12]


def outdated(c, play=map):
    """Donjons dont les combats ne sont plus ceux que l'on a mesurés."""
    return [d for d, row in c.doors.items() if witness(d, row["strength_percent"], play) != row["witness"]]


def doors(found, force, words):
    """Une fiche par porte. Un donjon à plusieurs versions garde la réussite de la plus facile : il vaut mieux payer trop peu que trop."""
    by, out = {}, []
    for door, rows in found.items():
        by.setdefault(door.partition("/")[0], []).append((door, rows))
    for dungeon_id, versions in by.items():
        times = [limits(rows) for _, rows in versions]
        limit = {size: round(mean(t[size] for t in times) / 10) * 10 for size in ("full", "less")}
        best = {}
        for w in words:
            pairs = [[round(rate(rows, skill, w["parts"], limit)) for skill in ("expert", "ordinaire")] for _, rows in versions]
            best[w["id"]] = max(pairs, key=sum)
        strength = round(100 * mean(force[door] for door, _ in versions))
        out.append({"id": dungeon_id, "strength_percent": strength, "in_time_s": limit, "success": best, "witness": witness(dungeon_id, strength)})
    return out


def weeks(pays, words, levels, count=52):
    """Une nouvelle parole par semaine, à une porte que les joueurs atteignent à ce moment de l'année, en variant la parole et la porte."""
    out, door_n, word_n = [], Counter(), Counter()
    weekly = [w["id"] for w in words if w["weekly"]]
    for at in range(count):
        free = [(d, w) for d in pays for w in weekly if pays[d].get(w) and (d, w) not in out and d not in [x for x, _ in out[-2:]]]
        top = max(min(levels[d] for d, _ in free), reached(at))
        pick = min((x for x in free if levels[x[0]] <= top), key=lambda x: (word_n[x[1]], door_n[x[0]], -levels[x[0]], weekly.index(x[1])))
        out.append(pick)
        door_n[pick[0]] += 1
        word_n[pick[1]] += 1
    return [list(x) for x in out]


def write(found, force, runs, path=DATA):
    """Pose les mesures dans les données, et refait le calendrier. Les textes, les règles et les prix ne bougent pas, ni les portes que l'on n'a pas rejouées."""
    raw = strict_json(path.read_text("utf-8"))
    new = {row["id"]: row for row in doors(found, force, raw["words"])}
    old = {row["id"]: row for row in raw["doors"] if row["id"] not in new}
    raw["doors"] = [{**old, **new}[d] for d in dict.fromkeys(door.partition("/")[0] for door in LEVELS) if d in old or d in new]
    if new:
        raw["measured"] = {**raw["measured"], "on": date.today().isoformat(), "runs": min(runs, raw["measured"]["runs"]) if old else runs}
    levels = {d: row["recommended_level"] for d, row in ref().dungeons.items()}
    raw["weeks"] = weeks(Catalog(raw).pays, raw["words"], levels)
    path.write_text(dump(Catalog(raw).raw), "utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", type=int, default=12)
    p.add_argument("--only", nargs="*")
    p.add_argument("--force", help="forces déjà trouvées, ou à garder ici : {porte: force}")
    p.add_argument("--out")
    p.add_argument("--write", action="store_true", help="écrit design/data/diamonds.json ; au moins vingt essais")
    p.add_argument("--temoins", action="store_true", help="dit seulement quels donjons ont changé depuis la mesure ; prévient, sans jamais échouer")
    p.add_argument("--semaines", action="store_true", help="refait seulement le calendrier des semaines, après un changement de paliers")
    p.add_argument("--conseille", action="store_true", help="mesure seulement des groupes au niveau conseillé, avec les forces déjà dans les données")
    a = p.parse_args()
    say = lambda t: print(t, flush=True)
    if a.write and a.runs < 20:
        p.error("--write demande au moins vingt essais")
    if a.semaines:
        write({}, {}, 0)
        p.exit()
    with ProcessPoolExecutor() as pool:
        if a.temoins:
            old, alert = outdated(Catalog.load(), pool.map), "::warning file=design/data/diamonds.json::" if os.environ.get("GITHUB_ACTIONS") else "À REFAIRE : "
            say("%sles combats ont changé depuis la mesure des paroles. Relance : python -m tools.diamonds.measure --runs 60 --write --only %s" % (alert, " ".join(old)) if old else "OK : chaque donjon se joue comme le jour de la mesure.")
            p.exit()
        if a.conseille:
            kept = Catalog.load().doors
            advised(pool, a.runs, {door: kept[door.partition("/")[0]]["strength_percent"] / 100 for door in LEVELS}, a.only, say)
            p.exit()
        if a.force and Path(a.force).exists():
            force = json.loads(Path(a.force).read_text("utf-8"))
        else:
            force = tune(pool, max(8, a.runs // 2), a.only, say=say)
            if a.force:
                Path(a.force).write_text(json.dumps(force), "utf-8")
        found = play(pool, a.runs, a.only, weight=force, say=say)
    if a.out:
        Path(a.out).write_text(json.dumps(found), "utf-8")
    if a.write:
        write(found, force, a.runs)
