"""Traces de référence pour le portage en C++.

Chaque trace contient la composition, toutes les intentions envoyées et l'état
attendu à chaque seconde. Un portage est conforme s'il rejoue les intentions et
retrouve ces états, à la tolérance indiquée près.

    python -m tools.combat.traces           # vérifie
    python -m tools.combat.traces --write   # régénère après un changement voulu
    python -m tools.combat.traces --draw 60 --seed 1 --out essai.json
    python -m tools.combat.traces --seek    # après un réglage, cherche des graines où chaque point de la Trame s'éveille encore

La troisième forme tire des combats au hasard, avec des demandes dans le désordre
et des nombres extrêmes. Le portage doit les rejouer comme les traces écrites :
un écart entre les deux langages se voit donc même là où aucune trace ne passe.

À côté des combats, des patrons de la Trame : bons, trafiqués ou illisibles. Le
portage doit accepter les mêmes, refuser les autres avec les mêmes mots, et en
tirer la même fiche.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from random import Random

from .bots import Bot, build
from .engine import Combat
from .reference import Reference, RuleError, apply_mods
from .simulate import ref as shared
from .talents import FIGHT

FILE = Path(__file__).resolve().parents[2] / "tests" / "combat" / "traces.json"
CASES = [
    dict(id="trio_archivist", seed=11, arena=16, seconds=60, skill=.75,
         party=[("blade", 8, "rare"), ("staff", 8, "rare"), ("bow", 8, "rare")], spawn=[("faceless_archivist", 1)]),
    dict(id="duo_watcher", seed=23, arena=16, seconds=60, skill=.9,
         party=[("axe", 12, "legendary"), ("necromancer", 12, "legendary")], spawn=[("forget_watcher", 1)]),
    dict(id="quay_starters", seed=5, arena=None, seconds=20, skill=.5,
         party=[(c, 1, "common") for c in ("blade", "axe", "staff", "necromancer", "bow")], spawn=[("keel_crab", 2), ("suture_mite", 3)]),
    # Dégâts entre coéquipiers activés : chacun pour soi.
    dict(id="allies_duel", seed=31, arena=12, seconds=40, skill=.7, versus="all",
         party=[(c, 10, "epic") for c in ("blade", "axe", "staff", "necromancer", "bow")], spawn=[]),
    # Boss du second palier : repousse, sol brûlant, boss immobile.
    dict(id="knot_heals", seed=21, arena=16, seconds=45, skill=.5,
         party=[(c, 16, "epic") for c in ("blade", "staff", "bow")], spawn=[("rust_knot", 1)]),
    dict(id="furnace_floor", seed=33, arena=17, seconds=45, skill=.75,
         party=[("axe", 18, "legendary"), ("necromancer", 18, "legendary")], spawn=[("furnace_foreman", 1), ("cast_hound", 1)]),
    # Deux boss à trait : l'un rend ce qu'on répète, l'autre ne cède qu'aux réponses.
    dict(id="echo_returns", seed=8, arena=18, seconds=45, skill=.55,
         party=[("staff", 20, "legendary"), ("bow", 20, "legendary")], spawn=[("beacon_echo", 1)]),
    dict(id="door_answers", seed=14, arena=17, seconds=75, skill=.9,
         party=[("blade", 20, "legendary"), ("staff", 20, "legendary"), ("axe", 20, "legendary")], spawn=[("first_knock", 1)]),
    # Une chaîne qui perd ses maillons quand on la coupe ; un chœur qui se reprend, et que le silence arrête.
    dict(id="chain_links", seed=19, arena=16, seconds=50, skill=.8,
         party=[("blade", 11, "epic"), ("staff", 11, "epic"), ("bow", 11, "epic")], spawn=[("chain_warden", 1), ("half_name", 1)]),
    dict(id="choir_hush", seed=27, arena=16, seconds=50, skill=.8,
         party=[("axe", 11, "epic"), ("staff", 11, "epic"), ("necromancer", 11, "epic")], spawn=[("drowned_choir", 1), ("stray_verse", 1)]),
    # Fioles et remèdes choisis : partage, bouclier, élan, puis une personne relevée.
    dict(id="belts_bridge", seed=41, arena=17, seconds=60, skill=.55,
         party=[("blade", 16, "rare"), ("bow", 16, "rare"), ("necromancer", 16, "rare"), ("axe", 16, "rare")], spawn=[("bridge_keeper", 1), ("rust_filer", 2)],
         belts=[{"flask": "twin_draught", "remedy": "suture_powder"}, {"flask": "live_current", "remedy": "thaw_drops"}, {"flask": "sela_dose", "remedy": "mute_water"}, {"flask": "shell_brew", "remedy": "ash_antidote"}]),
    # Coups d'équipe : se rejoindre, encaisser, soigner la plaie, briser le rempart. Avec, puis sans, de quoi y répondre.
    dict(id="team_king", seed=6, arena=18, seconds=90, skill=.85,
         party=[("blade", 20, "legendary"), ("staff", 20, "legendary"), ("bow", 20, "legendary"), ("necromancer", 20, "legendary")], spawn=[("thousand_faces", 1)]),
    dict(id="team_clerk", seed=17, arena=16, seconds=70, skill=.45,
         party=[("axe", 14, "epic"), ("staff", 14, "epic"), ("bow", 14, "epic")], spawn=[("oath_clerk", 1)]),
    # Quatre âges : portée, largeur et préparation des coups suivent la taille.
    dict(id="ages_camp", seed=29, arena=16, seconds=45, skill=.7,
         party=[("blade", 9, "rare"), ("staff", 9, "rare"), ("bow", 9, "rare")], spawn=[("ash_maw/doyen", 1), ("slag_shell/elder", 1), ("cinder_wisp/young", 2)]),
    # Des pièces trempées, chacune jusqu'où sa rareté le permet.
    dict(id="tempered_duo", seed=53, arena=16, seconds=30, skill=.7,
         party=[("blade", 9, "epic+5"), ("staff", 9, "rare+4"), ("bow", 3, "uncommon+3"), ("axe", 2, "common+1")], spawn=[("chain_warden", 1), ("half_name", 2)]),
]
# La Trame au niveau 24 : une branche jusqu'à son maître-point, cinq points dans la suivante et la couture entre les deux.
# Les cinq arbres ont la même charpente, un même patron vaut donc pour chaque classe. `sewn` dit qui porte lequel.
DEEP = ("3312121211211100000000000000001", "00000000003312121211211100000001", "211100000000000000003312121211001")
FIVE = ("blade", "axe", "staff", "necromancer", "bow")
# Ensemble, ces combats réveillent chaque point qui attend un moment, et chaque condition des deux côtés : test_talents.py le vérifie.
CASES += [
    dict(id="sewn_fog", seed=19, arena=14, seconds=25, skill=.2, versus="all", sewn=(2, 0, 1, 2, 0),
         party=[(c, 24, "common") for c in FIVE], spawn=[("hard_fog", 4)]),
    dict(id="sewn_brawl", seed=910, arena=14, seconds=25, skill=.2, versus="all", sewn=(0, 1, 2, 0, 1),
         party=[(c, 24, "epic") for c in FIVE], spawn=[("plate_breaker", 1), ("scab_crawler", 1), ("wrath_mask", 2)]),
    dict(id="sewn_scribes", seed=32, arena=14, seconds=25, skill=.2, versus="all", sewn=(1, 2, 0, 1, 2),
         party=[(c, 24, "common") for c in FIVE], spawn=[("plate_breaker", 1), ("pod_spitter", 1), ("erased_scribe", 4)]),
    dict(id="sewn_door", seed=989, arena=17, seconds=35, skill=.6, sewn=(1, 1, 1),
         party=[(c, 24, "common") for c in ("staff", "necromancer", "axe")], spawn=[("first_knock", 1), ("hard_fog", 1), ("stray_mask", 2)]),
    dict(id="sewn_echo", seed=27, arena=14, seconds=25, skill=.6, sewn=(2, 2, 2),
         party=[(c, 24, "rare") for c in ("axe", "bow", "necromancer")], spawn=[("beacon_echo", 1), ("ash_maw", 3), ("borrowed_voice", 2)]),
]
OPS = ("move", "cast", "dodge", "potion")
PATTERNS = 400


def crew(ref, case):
    """Construction de chaque personne : celle de la trace, ou celle qu'un robot choisit, avec son arbre."""
    rows = case.get("builds") or [build(ref, *p) for p in case["party"]]
    return [{**row, "talents": DEEP[i]} for row, i in zip(rows, case["sewn"])] if "sewn" in case else rows


def setup(ref, case, engine=Combat):
    builds = crew(ref, case)
    fight = engine(ref, case["seed"], arena=case["arena"])
    if case.get("versus") == "all":
        fight.versus = lambda a, b: True
    belts = case.get("belts") or [{}] * len(builds)
    units = [fight.add_player(ref.character(**b), -6, i * 2, **belt) for i, (b, belt) in enumerate(zip(builds, belts))]
    n = 0
    for creature_id, count in case["spawn"]:
        for _ in range(count):
            name, _, age = creature_id.partition("/")          # « keel_crab/doyen » : un âge précis
            fight.add_creature(ref.creature(name, age=age or "adult"), 3, n * 2)
            n += 1
    return fight, units


class Noise:
    """Client désordonné : n'importe quelle technique, sur n'importe qui, n'importe où, vivant ou mort."""

    def __init__(self, fight, unit, rng):
        self.f, self.u, self.rng = fight, unit, rng

    def think(self):
        rng, f, u = self.rng, self.f, self.u
        for _ in range(rng.choice((0, 0, 1, 1, 2, 12))):
            act, big = rng.random(), rng.choice((1, 1, 30, 999999, 2e6))
            if act < .3:
                f.move(u.uid, round(rng.uniform(-1, 1) * big, 3), round(rng.uniform(-1, 1) * big, 3))
            elif act < .38:
                f.dodge(u.uid, round(rng.uniform(-1, 1), 3), round(rng.uniform(-1, 1), 3))
            elif act < .48:
                f.potion(u.uid, rng.choice((None, u.flask, u.remedy, "sela_dose", "rien")), rng.choice((None, rng.randint(0, len(f.units) + 1))))
            else:
                point = (round(u.x + rng.uniform(-30, 30), 3), round(u.y + rng.uniform(-30, 30), 3)) if rng.random() < .3 else None
                f.cast(u.uid, rng.choice(sorted(u.stats["abilities"])), rng.randint(1, len(f.units) + 1) if rng.random() < .8 else None, point)


def scatter(ref, class_id, level, rng):
    """Patron permis, posé point par point au hasard."""
    trame, nodes = ref.trame, ref.trame.tree(class_id)["nodes"]
    ranks = [0] * len(nodes)
    for _ in range(trame.points(level) * 4):
        i = rng.randrange(len(nodes))
        ranks[i] += 1
        try:
            trame.check(class_id, level, trame.decode(class_id, trame.encode(class_id, ranks)))
        except RuleError:
            ranks[i] -= 1
    return trame.encode(class_id, ranks)


def forge(ref, class_id, level, code, rng):
    """Le même patron, trafiqué : un point déplacé, des points en trop, un texte qui n'en est pas un."""
    size = len(ref.trame.tree(class_id)["nodes"])
    way = rng.randrange(10)
    if way > 6:                                 # autant de points, mais l'un d'eux là où rien ne l'ouvre
        ranks = ref.trame.decode(class_id, code)
        held = [i for i, rank in enumerate(ranks) if rank]
        if held:
            ranks[rng.choice(held)] -= 1
            ranks[rng.choice([i for i, rank in enumerate(ranks) if not rank])] = 1
        return ref.trame.encode(class_id, ranks)
    if way == 0:
        at = rng.randrange(size)
        code = code.ljust(size, "0")
        return code[:at] + rng.choice("123456789") + code[at + 1:]
    if way == 1:
        return "".join(rng.choice("0011223") for _ in range(rng.randint(1, size)))
    if way == 2:
        return code + rng.choice(("x", " ", "-1", "é", "\u0663", "\n", "½"))
    if way == 3:
        return code.ljust(size, "0") + "0" * rng.randint(1, 50)
    if way == 4:                                # un maître-point seul, ou les trois
        ranks = [int(n["kind"] == "master" and rng.random() < .6) for n in ref.trame.tree(class_id)["nodes"]]
        return ref.trame.encode(class_id, ranks)
    if way == 5:                                # l'arbre d'une personne bien plus avancée
        return scatter(ref, class_id, min(level + rng.randint(5, 20), 60), rng)
    return scatter(ref, rng.choice(sorted(ref.classes)), level, rng)


WEIGHED = ("range_m", "cast_s", "cooldown_s", "resource_cost", "power_pct", "recover_s", "poise")
WEIGHED_EFFECT = ("value", "duration_s", "pct", "ratio", "hp_ratio", "power_ratio", "radius_m", "distance_m", "tick_s", "damage_pct", "heal_pct", "max")


def weigh(ab):
    """Un seul nombre pour toute une technique : si un point change autre chose qu'en C++, il diffère."""
    rows = [(ab, WEIGHED), (ab["shape"], ("width_m", "radius_m"))] + [(e, WEIGHED_EFFECT) for e in ab["effects"]]
    return sum((i + 1) * row[name] for row, names in rows for i, name in enumerate(names) if name in row)


def patterns(ref, n, seed):
    """Patrons tirés au hasard, la moitié trafiqués, avec la fiche ou le refus attendu."""
    rng, out = Random(seed), []
    for _ in range(n):
        class_id, level = rng.choice(sorted(ref.classes)), rng.randint(1, 30)
        code = scatter(ref, class_id, level, rng)
        row = {"class_id": class_id, "level": level, "talents": forge(ref, class_id, level, code, rng) if rng.random() < .5 else code}
        try:
            sheet = ref.character(**row)
            abilities = [sheet["abilities"][a] for a in ref.classes[class_id]["abilities"] if a in sheet["abilities"]]
            chained = [apply_mods(a, a["combo"]["mods"]) for a in abilities if "combo" in a]
            row["sheet"] = [round(v, 9) for v in [sheet[k] for k in ("hp", "power", "armor", "speed", "endurance_max")] + [weigh(a) for a in abilities + chained]]
        except RuleError as why:
            row["why"] = str(why)
        out.append(row)
    return out


def drawn(ref, n, seed):
    """Combats tirés au hasard : équipe, niveau, rareté, créatures, arène ou plein air, coups entre alliés."""
    rng, out = Random(seed), []
    beasts = sorted(c for c, row in ref.creature_combat.items() if ref.creatures[c]["disposition"] != "summon")
    for i in range(n):
        case = dict(id="drawn_%d_%d" % (seed, i), seed=rng.randint(1, 2 ** 31), arena=rng.choice((None, 9, 16)), seconds=20, skill=.6,
                    party=[(rng.choice(sorted(ref.classes)), *rng.choice(((rng.randint(1, 24), "common"), (rng.randint(5, 24), "rare+%d" % rng.randint(0, 5)), (rng.randint(12, 24), "legendary+%d" % rng.randint(0, 5))))) for _ in range(rng.randint(1, 4))],
                    spawn=[(rng.choice(beasts), rng.randint(1, 2)) for _ in range(rng.randint(1, 3))])
        if rng.random() < .5:
            case["spawn"] = [(c if ref.creature_combat[c]["boss"] else c + "/" + rng.choice(sorted(ref.ages)), n) for c, n in case["spawn"]]
        case["builds"] = [{**build(ref, *p), "talents": scatter(ref, p[0], p[1], rng)} if rng.random() < .8 else build(ref, *p) for p in case["party"]]
        if rng.random() < .3:
            case["versus"] = "all"
        if rng.random() < .7:
            flasks, remedies = ([r["id"] for r in ref.combat["potion"]["belt"] if r["slot"] == s] for s in ("flask", "remedy"))
            case["belts"] = [{"flask": rng.choice(flasks), "remedy": rng.choice(remedies)} for _ in case["party"]]
        out.append(record(ref, case, lambda fight, unit: Noise(fight, unit, rng) if rng.random() < .6 else Bot(fight, unit, .8, rng.randint(1, 999), duel="versus" in case)))
    return out


def record(ref, case, mind=None):
    fight, units = setup(ref, case)
    log = []
    for op in OPS:
        def wrapped(*args, _op=op, _fn=getattr(fight, op)):
            log.append([fight.tick, _op, [list(a) if type(a) is tuple else a for a in args]])
            return _fn(*args)
        setattr(fight, op, wrapped)
    bots = [mind(fight, u) if mind else Bot(fight, u, case["skill"], case["seed"] + i, duel="versus" in case) for i, u in enumerate(units)]
    states = []
    for _ in range(case["seconds"] * 20):
        for b in bots:
            b.think()
        fight.step()
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    return {**case, "party": [list(p) for p in case["party"]], "builds": crew(ref, case), "spawn": [list(s) for s in case["spawn"]], "intents": log, "states": states}


def replay(ref, trace, fight=None):
    fight = fight or setup(ref, trace)[0]
    states, i, log = [], 0, trace["intents"]
    for _ in range(trace["seconds"] * 20):
        while i < len(log) and log[i][0] == fight.tick:
            getattr(fight, log[i][1])(*log[i][2])
            i += 1
        fight.step()
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    return states


class Watched(Combat):
    """Un combat qui retient ce que les arbres y montrent : points éveillés, conditions vraies ou fausses, gains lus."""

    def __init__(self, *args, **more):
        self.shown = set()
        super().__init__(*args, **more)

    def emit(self, kind, **data):
        if kind == "stitch":
            self.shown.add(("point", data["node"]))
        return super().emit(kind, **data)

    def _holds(self, unit, other, row):
        out = super()._holds(unit, other, row)
        self.shown.add(("condition", row["when"], row["status"], out))
        return out

    def _stat(self, unit, name):
        out = super()._stat(unit, name)
        if out:
            self.shown.add(("gain", name))
        return out


def owed(ref):
    """Ce que les combats `sewn` doivent montrer ensemble : sans cela, le C++ pourrait se tromper sans que personne ne le voie."""
    nodes = [n for tree in ref.trame.trees.values() for n in tree["nodes"]]
    effects = [e for n in nodes for e in n["effects"]]
    return ({("point", n["id"]) for n in nodes if any(e["type"] == "on" for e in n["effects"])}
            | {("condition", e["when"], e.get("status"), held) for e in effects if e.get("when") for held in (True, False)}
            | {("gain", e["stat"]) for e in effects if e["type"] == "stat" and e["stat"] in FIGHT})


def shown(ref, trace):
    fight = setup(ref, trace, Watched)[0]
    replay(ref, trace, fight)
    return fight.shown


def _try(case):
    return case["id"], case["seed"], shown(shared(), record(shared(), case))


def seek(ref, tries):
    """Le moins de graines changées pour que les combats `sewn` montrent de nouveau tout ce qu'ils doivent."""
    cases, need = [c for c in CASES if "sewn" in c], owed(ref)
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(_try, [{**c, "seed": s} for c in cases for s in (c["seed"], *range(1, tries + 1))], chunksize=4))
    now = {c["id"]: next(r for r in rows if r[:2] == (c["id"], c["seed"])) for c in cases}

    def seen(chosen):
        return len(need & set().union(*(got for *_, got in chosen.values())))
    while seen(now) < len(need):
        best = max(rows, key=lambda r: seen({**now, r[0]: r}))
        if seen({**now, best[0]: best}) == seen(now):
            break
        now[best[0]] = best
    return {c["id"]: now[c["id"]][1] for c in cases if now[c["id"]][1] != c["seed"]}, need - set().union(*(got for *_, got in now.values()))


def same(a, b, tolerance=.002):
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(same(x, y, tolerance) for x, y in zip(a, b))
    if type(a) is float or type(b) is float:
        return abs(a - b) <= tolerance
    return a == b


def write(path, rows, codes):
    path.write_text(json.dumps({"tolerance": .002, "traces": rows, "patterns": codes}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--draw", type=int, default=0, help="nombre de combats au hasard à écrire dans --out")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out")
    p.add_argument("--seek", type=int, nargs="?", const=100, help="graines à essayer par combat")
    a = p.parse_args()
    ref = Reference.load()
    if a.seek:
        seeds, silent = seek(ref, a.seek)
        print("À recopier dans CASES, puis --write :", seeds or "rien, chaque point s'éveille déjà")
        if silent:
            raise SystemExit("Encore muets, avec %d graines par combat : %s" % (a.seek, sorted(map(str, silent))))
        return
    if a.draw:
        rows, codes = drawn(ref, a.draw, a.seed), patterns(ref, 10 * a.draw, a.seed)
        write(Path(a.out), rows, codes)
        print("OK : %d combats au hasard, graine %d, %d intentions, %d patrons dont %d refusés." % (
            len(rows), a.seed, sum(len(r["intents"]) for r in rows), len(codes), sum("why" in c for c in codes)))
        return
    if a.write:
        write(FILE, [record(ref, c) for c in CASES], patterns(ref, PATTERNS, 1))
        print("Traces écrites :", FILE.name, FILE.stat().st_size, "octets")
        return
    data = json.loads(FILE.read_text(encoding="utf-8"))
    bad = [t["id"] for t in data["traces"] if not same(replay(ref, t), t["states"], data["tolerance"])]
    if data["patterns"] != patterns(ref, PATTERNS, 1):
        bad.append("patrons")
    if bad:
        raise SystemExit("Traces différentes : " + ", ".join(bad))
    print("OK : %d traces rejouées à l'identique, %d patrons." % (len(data["traces"]), len(data["patterns"])))


if __name__ == "__main__":
    main()
