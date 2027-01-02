"""Traces de référence pour le portage en C++.

Chaque trace contient la composition, toutes les intentions envoyées avec la
réponse reçue quand elle n'est pas « ok », l'état attendu à chaque seconde, ce que
la salle a annoncé (`told`) et l'empreinte de tous les événements de la seconde
(`heard`). Un portage est conforme s'il rejoue les intentions, donne les mêmes
réponses et retrouve ces états, à la tolérance indiquée près. Le fichier porte aussi la fiche
de chaque créature, sous chaque apparence et à chaque âge : les combats ne
passent que par quelques-unes.

    python -m tools.combat.traces           # vérifie
    python -m tools.combat.traces --write   # régénère après un changement voulu
    python -m tools.combat.traces --draw 60 --seed 1 --out essai.json

La dernière forme tire des combats au hasard, avec des demandes dans le désordre
et des nombres extrêmes. Le portage doit les rejouer comme les traces écrites :
un écart entre les deux langages se voit donc même là où aucune trace ne passe.
"""
import argparse
import json
from pathlib import Path
from random import Random

from .bots import Bot, build
from .engine import Combat
from .reference import Reference, RuleError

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
    # Règles de salle : le silence qui écoute, la lampe qu'on porte, la chaîne qui fauche, et les saluts rendus.
    dict(id="room_hush", seed=9, arena=16, seconds=45, skill=.55, rule="enc_under_stairs",
         party=[("blade", 1, "common"), ("staff", 1, "common")], spawn=[("ash_guard", 5)]),
    dict(id="room_lamp", seed=12, arena=16, seconds=45, skill=.7, rule="enc_under_links",
         party=[("axe", 1, "common"), ("staff", 1, "common"), ("necromancer", 1, "common")], spawn=[("link_crawler", 5), ("ash_guard", 1)]),
    dict(id="room_chain", seed=12, arena=16, seconds=75, skill=.75, rule="enc_under_counter",
         party=[("blade", 4, "uncommon"), ("staff", 4, "uncommon"), ("bow", 4, "uncommon")], spawn=[("red_helm", 1)]),
    # Les dix règles des autres donjons. Adresse moyenne : elles sont tantôt tenues, tantôt manquées.
    dict(id="room_haven", seed=3, arena=16, seconds=40, skill=.6, rule="enc_house_kitchen",
         party=[("blade", 11, "epic"), ("staff", 11, "epic"), ("bow", 11, "epic")], spawn=[("empty_apron", 5), ("borrowed_voice", 3)]),
    dict(id="room_gather", seed=4, arena=15, seconds=40, skill=.6, rule="enc_reg_copies",
         party=[("axe", 13, "epic"), ("staff", 13, "epic"), ("necromancer", 13, "epic")], spawn=[("ink_usher", 4), ("struck_word", 3)]),
    dict(id="room_posts", seed=5, arena=17, seconds=45, skill=.65, rule="enc_furnace_pipes",
         party=[("blade", 16, "rare"), ("staff", 16, "rare"), ("bow", 16, "rare")], spawn=[("bellows_hand", 4), ("cast_hound", 3)]),
    dict(id="room_call", seed=6, arena=16, seconds=40, skill=.6, rule="enc_house_rooms",
         party=[("axe", 11, "epic"), ("staff", 11, "epic"), ("necromancer", 11, "epic")], spawn=[("borrowed_voice", 5), ("empty_apron", 2)]),
    dict(id="room_replay", seed=7, arena=18, seconds=40, skill=.5, rule="enc_beacon_ramp",
         party=[("blade", 18, "epic"), ("staff", 18, "epic"), ("bow", 18, "epic")], spawn=[("unlit_keeper", 7)]),
    dict(id="room_tide", seed=8, arena=14, seconds=40, skill=.5, rule="enc_sluice_throat",
         party=[("axe", 10, "epic"), ("bow", 10, "epic"), ("necromancer", 10, "epic")], spawn=[("sluice_eel", 4), ("half_name", 3)]),
    dict(id="room_shrink", seed=9, arena=16, seconds=40, skill=.5, rule="enc_copyists",
         party=[("blade", 8, "rare"), ("staff", 8, "rare"), ("bow", 8, "rare")], spawn=[("stray_mask", 5), ("erased_scribe", 3)]),
    dict(id="room_tremor", seed=6, arena=16, seconds=40, skill=.35, rule="enc_anchor_scab",
         party=[("blade", 15, "rare"), ("staff", 15, "rare"), ("bow", 15, "rare")], spawn=[("scab_crawler", 7)]),
    dict(id="room_chase", seed=11, arena=17, seconds=40, skill=.5, rule="enc_furnace_moulds",
         party=[("axe", 16, "rare"), ("staff", 16, "rare"), ("bow", 16, "rare")], spawn=[("cast_hound", 8)]),
    dict(id="room_refrain", seed=13, arena=18, seconds=40, skill=.5, rule="enc_beacon_stairs",
         party=[("blade", 18, "epic"), ("staff", 18, "epic"), ("necromancer", 18, "epic")], spawn=[("unlit_keeper", 7)]),
    # La même lampe, presque vide, et une salle réglée pour un grand groupe : elle s'éteint dans la main de qui la porte.
    dict(id="room_lamp_out", seed=12, arena=16, seconds=25, skill=.7, scale=(1.6, 1.25),
         rule={"type": "lamp", "at": [-4, 3], "reach_m": 4, "calm_m": 8, "wake_s": 2.5, "soften": .5, "burn_s": 6},
         party=[("axe", 3, "common"), ("staff", 3, "common"), ("necromancer", 3, "common")], spawn=[("link_crawler", 4), ("ash_guard", 1)]),
    dict(id="room_hush_crowd", seed=15, arena=16, seconds=30, skill=.4, rule="enc_under_stairs", scale=(1.6, 1.25),
         party=[("blade", 2, "common"), ("staff", 2, "common"), ("bow", 2, "common")], spawn=[("ash_guard", 5)]),
    dict(id="room_chain_crowd", seed=16, arena=16, seconds=40, skill=.4, rule="enc_under_counter", scale=(1.6, 1.25),
         party=[("blade", 4, "common"), ("staff", 4, "common"), ("axe", 4, "common")], spawn=[("red_helm", 1), ("ash_guard", 2)]),
    # Des pièces trempées, chacune jusqu'où sa rareté le permet.
    dict(id="tempered_duo", seed=53, arena=16, seconds=30, skill=.7,
         party=[("blade", 9, "epic+5"), ("staff", 9, "rare+4"), ("bow", 3, "uncommon+3"), ("axe", 2, "common+1")], spawn=[("chain_warden", 1), ("half_name", 2)]),
]
OPS = ("move", "cast", "dodge", "potion", "salute", "carry")


def rule_of(ref, name):
    """Règle d'une rencontre, par son identifiant."""
    return next(e["rule"] for e in every_room(ref) if e["id"] == name)


def every_room(ref):
    """Toutes les rencontres, avec celles des donjons qui changent selon un vote de la ville."""
    return [e for d in ref.dungeons.values() for v in ref.versions(d["id"]).values() for e in v["encounters"]]


# Ce que la salle annonce : pour chaque événement, son mot, puis ses deux nombres, rangés comme en C++.
ROOM = {
    "hush": lambda e: ("", e.get("duration", 0), 0), "loud": lambda e: ("", e["duration"], 0), "heard": lambda e: ("", 0, 0),
    "lamp": lambda e: (e["state"], e["left"], 0), "chain": lambda e: ("", e["angle"], e["at"]), "sweep": lambda e: ("", e["angle"], len(e["targets"])),
    "haven": lambda e: ("", len(e["spots"]), e["at"]), "posts": lambda e: ("", len(e["spots"]), e["at"]), "replay": lambda e: ("", len(e["spots"]), e["at"]),
    "gather": lambda e: ("", int(e["mode"] == "near"), e["at"]), "named": lambda e: ("", 0, e["at"]), "struck": lambda e: ("", len(e["targets"]), 0),
    "kept": lambda e: ("", 0, 0), "flow": lambda e: ("", e["duration"], e["angle"]), "slack": lambda e: ("", e["duration"], e["angle"]),
    "wall": lambda e: (e["state"], e["radius"], 0), "breath": lambda e: ("", e["duration"], e["most"]), "calm": lambda e: ("", e["duration"], e["most"]),
    "quake": lambda e: ("", 0, 0), "chase": lambda e: ("", 0, 0), "refrain": lambda e: (e["ability"], 0, 0), "salute": lambda e: (e["answer"], 0, 0),
}
SILENT = ("spawn", "burst")                                    # le C++ n'annonce que l'arrivée des créatures, et rattache l'éclat à son écho


class Ear:
    """Note ce qui se dit pendant un combat : les mots de la salle en entier, et une empreinte de tout le reste."""

    def __init__(self, fight):
        self.fight, self.told, self.heard, self.mark = fight, [], [], FNV

    def listen(self, events):
        for e in events:
            if e["kind"] in ROOM:
                word, a, b = ROOM[e["kind"]](e)
                self.told.append([self.fight.tick, e["kind"], e["uid"], word, a, b])
            if e["kind"] not in SILENT:
                for byte in b"%s:%d;" % (e["kind"].encode(), e["uid"]):
                    self.mark = (self.mark ^ byte) * 16777619 & 0xffffffff
        if self.fight.tick % 20 == 0:
            self.heard.append(self.mark)
            self.mark = FNV


FNV = 2166136261


def said(reply):
    """Réponse du moteur à une demande, en un mot ; un refus commence par « ! »."""
    ok, why = reply
    return why if ok else "!" + why


def setup(ref, case):
    builds = case.get("builds") or [build(ref, *p) for p in case["party"]]
    fight = Combat(ref, case["seed"], arena=case["arena"])
    if case.get("versus") == "all":
        fight.versus = lambda a, b: True
    rule = case.get("rule")
    hp, power = case.get("scale", (1, 1))                     # réglages de groupe de la salle
    fight.set_room(rule_of(ref, rule) if type(rule) is str else rule, hp, power)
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
            if f.room and act < .12:
                if rng.random() < .5:
                    f.salute(u.uid, rng.randint(0, len(f.units) + 1))
                else:
                    f.carry(u.uid, rng.random() < .8)
            elif act < .3:
                f.move(u.uid, round(rng.uniform(-1, 1) * big, 3), round(rng.uniform(-1, 1) * big, 3))
            elif act < .38:
                f.dodge(u.uid, round(rng.uniform(-1, 1), 3), round(rng.uniform(-1, 1), 3))
            elif act < .48:
                f.potion(u.uid, rng.choice((None, u.flask, u.remedy, "sela_dose", "rien")), rng.choice((None, rng.randint(0, len(f.units) + 1))))
            else:
                point = (round(u.x + rng.uniform(-30, 30), 3), round(u.y + rng.uniform(-30, 30), 3)) if rng.random() < .3 else None
                f.cast(u.uid, rng.choice(sorted(u.stats["abilities"])), rng.randint(1, len(f.units) + 1) if rng.random() < .8 else None, point)


def odd(rng, rule, here=()):
    """La même règle, plus serrée : elle doit jouer plusieurs fois en vingt secondes, et la lampe être à portée."""
    out = dict(rule)
    if "first_s" in out:
        out.update(first_s=rng.randint(2, 6), period_s=rng.randint(3, 6), warn_s=rng.choice((.5, 1.25, 2.5)))
        if "width_m" in out:
            out.update(width_m=rng.choice((1, 3, 6)))
        if "radius_m" in out:
            out.update(radius_m=rng.choice((2, 4, 9)))
        if "ago_s" in out:
            out.update(ago_s=rng.choice((1, 3)))
    elif "slack_s" in out:
        out.update(slack_s=rng.randint(1, 3), flow_s=rng.randint(2, 6), angles_deg=[rng.randint(-180, 180), 90], edge_m=rng.choice((1, 4)))
    elif "feeders" in out:
        out.update(feeders=out["feeders"] + list(here), rate_mps=rng.choice((.6, 2)), wake_s=rng.choice((.5, 3)))
    elif "breath_s" in out:
        out.update(calm_s=rng.randint(1, 3), breath_s=rng.randint(2, 5), blows=rng.choice((1, 2)))
    elif "speed_mps" in out:
        out.update(at=[rng.randint(-8, 2), rng.randint(-4, 6)], speed_mps=rng.choice((3, 6)))
    elif "times" in out:
        out.update(times=rng.choice((2, 3)), rest_s=rng.choice((2, 9)))
    elif "loud_s" in out:
        out.update(loud_s=rng.randint(1, 5), quiet_s=rng.randint(2, 4), steps_m=rng.choice((.5, 3)))
    elif "burn_s" in out:
        out.update(at=[rng.randint(-8, 2), rng.randint(-4, 6)], reach_m=rng.choice((2, 6)), burn_s=rng.randint(3, 30), calm_m=rng.choice((3, 8)))
    return out


def drawn(ref, n, seed):
    """Combats tirés au hasard : équipe, niveau, rareté, créatures, arène ou plein air, coups entre alliés."""
    rng, out = Random(seed), []
    rules = {}
    for e in every_room(ref):
        if e.get("rule"):
            rules.setdefault(e["rule"]["type"], []).append(e["rule"])
    beasts = sorted(c for c, row in ref.creature_combat.items() if ref.creatures[c]["disposition"] != "summon")
    for i in range(n):
        case = dict(id="drawn_%d_%d" % (seed, i), seed=rng.randint(1, 2 ** 31), arena=rng.choice((None, 9, 16)), seconds=20, skill=.6,
                    party=[(rng.choice(sorted(ref.classes)), *rng.choice(((rng.randint(1, 24), "common"), (rng.randint(5, 24), "rare+%d" % rng.randint(0, 5)), (rng.randint(12, 24), "legendary+%d" % rng.randint(0, 5))))) for _ in range(rng.randint(1, 4))],
                    spawn=[(rng.choice(beasts), rng.randint(1, 2)) for _ in range(rng.randint(1, 3))])
        if rng.random() < .5:
            case["spawn"] = [(c if ref.creature_combat[c]["boss"] else c + "/" + rng.choice(sorted(ref.ages)), n) for c, n in case["spawn"]]
        if rng.random() < .3:
            case["versus"] = "all"
        if rng.random() < .5:
            case["scale"] = rng.choice(((1, 1), (1.6, 1.25), (.5, .7)))
            case["rule"] = odd(rng, rng.choice(rules[rng.choice(sorted(rules))]), [c.partition("/")[0] for c, _ in case["spawn"]])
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
            row = [fight.tick, _op, [list(a) if type(a) is tuple else a for a in args]]
            log.append(row)
            reply = _fn(*args)
            if said(reply) != "ok":
                row.append(said(reply))
            return reply
        setattr(fight, op, wrapped)
    bots = [mind(fight, u) if mind else Bot(fight, u, case["skill"], case["seed"] + i, duel="versus" in case) for i, u in enumerate(units)]
    states, ear = [], Ear(fight)
    for _ in range(case["seconds"] * 20):
        for b in bots:
            b.think()
        ear.listen(fight.step())
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    if "rule" in case:
        case = {**case, "rule": rule_of(ref, case["rule"]) if type(case["rule"]) is str else case["rule"]}
    return {**case, "party": [list(p) for p in case["party"]], "builds": [build(ref, *p) for p in case["party"]], "spawn": [list(s) for s in case["spawn"]], "intents": log, "states": states, "told": ear.told, "heard": ear.heard}


def replay(ref, trace):
    fight, _ = setup(ref, trace)
    states, i, log, replies, ear = [], 0, trace["intents"], [], Ear(fight)
    for _ in range(trace["seconds"] * 20):
        while i < len(log) and log[i][0] == fight.tick:
            replies.append(said(getattr(fight, log[i][1])(*log[i][2])))
            i += 1
        ear.listen(fight.step())
        if fight.tick % 20 == 0:
            states.append([list(row) if type(row) is tuple else row for row in fight.digest()])
    return [states, ear.told, ear.heard, replies]


def expected(trace):
    return [trace["states"], trace["told"], trace["heard"], [(*row, "ok")[3] for row in trace["intents"]]]


def same(a, b, tolerance=.002):
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(same(x, y, tolerance) for x, y in zip(a, b))
    if type(a) is float or type(b) is float:
        return abs(a - b) <= tolerance
    return a == b


def sheet(ref, *asked):
    """Ce qu'une créature est une fois son apparence, son âge et sa force réunis ; None si la demande est refusée."""
    try:
        c = ref.creature(*asked)
    except RuleError:
        return None
    short = lambda x: float("%.9g" % x)
    attacks = [[a["id"]] + [short(x) for x in (a["range_m"], a["cast_s"], a["cooldown_s"], a["power_pct"], a["shape"].get("width_m", 0), a["shape"].get("radius_m", 0))]
               for a in sorted(c["abilities"].values(), key=lambda a: (-a["priority"], a["id"]))]
    return [c["name"], c["level"], [short(c[k]) for k in SHEET] + [short((c["trait"] or {}).get("ratio", 0))], attacks]


SHEET = ("size", "hp", "power", "speed", "armor", "radius", "poise_max", "aggro", "leash")


def sheets(ref):
    """Chaque créature, sous chaque apparence et à chaque âge, puis avec un niveau et une force imposés ; les demandes refusées en font partie."""
    rows = []
    for cid, fight in ref.creature_combat.items():
        looks = ["base"] + [v["id"] for v in fight["variants"]]
        asked = [(cid, look, 0, 1, 1, age) for look in looks for age in ref.ages]
        asked += [(cid, looks[-1], 9, 1.5, .5, "adult"), (cid, "aucune", 0, 1, 1, "adult"), (cid, "base", 0, 1, 1, "aucun")]
        rows += [[*a, sheet(ref, *a)] for a in asked]
    return rows + [["aucune", "base", 0, 1, 1, "adult", None]]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--draw", type=int, default=0, help="nombre de combats au hasard à écrire dans --out")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out")
    a = p.parse_args()
    ref = Reference.load()
    if a.draw:
        rows = drawn(ref, a.draw, a.seed)
        Path(a.out).write_text(json.dumps({"tolerance": .002, "traces": rows, "sheets": sheets(ref)}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("OK : %d combats au hasard, graine %d, %d intentions." % (len(rows), a.seed, sum(len(r["intents"]) for r in rows)))
        return
    if a.write:
        rows = [record(ref, c) for c in CASES]
        FILE.write_text(json.dumps({"tolerance": .002, "traces": rows, "sheets": sheets(ref)}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("Traces écrites :", FILE.name, FILE.stat().st_size, "octets")
        return
    data = json.loads(FILE.read_text(encoding="utf-8"))
    bad = [t["id"] for t in data["traces"] if not same(replay(ref, t), expected(t), data["tolerance"])]
    if bad:
        raise SystemExit("Traces différentes : " + ", ".join(bad))
    now = json.loads(json.dumps(sheets(ref)))
    bad = ["%s/%s/%s" % (n[0], n[1], n[5]) for n, old in zip(now, data["sheets"]) if n != old]
    if bad or len(now) != len(data["sheets"]):
        raise SystemExit("Fiches de créatures différentes (%d contre %d enregistrées) : %s" % (len(now), len(data["sheets"]), ", ".join(bad[:12])))
    print("OK : %d traces rejouées et %d fiches de créatures à l'identique." % (len(data["traces"]), len(now)))


if __name__ == "__main__":
    main()
