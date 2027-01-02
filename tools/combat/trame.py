"""Textes et contrôle de la Trame, les arbres de compétences.

    python -m tools.combat.trame           # contrôle les arbres et leurs textes
    python -m tools.combat.trame --write   # réécrit les textes après un changement

Le texte d'un point est écrit à partir de ses effets : il ne peut pas promettre
autre chose que ce que le combat fait.
"""
import argparse
import json
from functools import lru_cache
from pathlib import Path

from .reference import RuleError, apply_mods
from .talents import CRAFT, DEEDS, MOMENTS, READY_S, SIDES, SPOTS, STATS, WHENS, WIDE, technique

FILE = Path(__file__).resolve().parents[2] / "design" / "data" / "talents.json"

# -- textes ------------------------------------------------------------------
STAT_WORDS = {
    "hp": ("Vitalité", "%"), "power": ("Puissance", "%"), "armor": ("Armure", ""), "speed": ("Vitesse de marche", "%"),
    "healing": ("Soins donnés", "%"), "shielding": ("Boucliers donnés", "%"), "poise": ("Ébranlement", "%"), "lasting": ("Dégâts dans la durée", "%"),
    "endurance_max": ("Endurance", ""), "endurance_regen": ("Retour de l’endurance", "%"), "dodge_cost": ("Coût de l’esquive", ""),
    "dodge_window": ("Temps hors d’atteinte pendant l’esquive", "s"), "crit_chance": ("Chance de coup critique", "%"),
    "crit_power": ("Force des coups critiques", "%"), "perfect_window": ("Temps pour réussir une parade parfaite", "s"),
    "threat": ("Attention des ennemis", "%"), "control_taken": ("Durée des étourdissements et des entraves subis", "-%"), "accord": ("Force des accords", "%"),
}
MOD_WORDS = {
    "power_pct": "dégâts", "cooldown_s": "recharge", "cast_s": "incantation", "resource_cost": "coût", "range_m": "portée", "poise": "ébranlement",
    "recover_s": "retour en garde", "shape.radius_m": "rayon", "shape.width_m": "largeur", "shape.angle_deg": "ouverture",
    "effects.shield.pct": "bouclier", "effects.heal.pct": "soin", "effects.group_heal.pct": "soin de groupe", "effects.drain.ratio": "part des dégâts rendue en vie",
    "effects.zone.damage_pct": "dégâts de la zone", "effects.zone.heal_pct": "soin de la zone", "effects.zone.radius_m": "rayon de la zone",
    "effects.summon.power_ratio": "force des échos", "effects.summon.hp_ratio": "vitalité des échos", "effects.summon.max": "nombre d’échos",
    "effects.detonate.pct": "dégâts", "effects.detonate.radius_m": "rayon", "effects.knockback.distance_m": "repousse",
    "effects.bleed.value": "saignement", "effects.rot.value": "pourriture", "effects.burn.value": "brûlure", "effects.fracture.value": "armure brisée",
    "effects.slow.value": "ralentissement", "effects.vulnerable.value": "dégâts subis par la cible", "effects.weaken.value": "affaiblissement",
}
LASTS = {"bleed": "du saignement", "rot": "de la pourriture", "burn": "de la brûlure", "fracture": "de l’armure brisée", "lifesteal": "du vol de vie", "slow": "du ralentissement",
         "vulnerable": "de la marque", "weaken": "de l’affaiblissement", "shield": "du bouclier", "zone": "de la zone", "summon": "des échos", "regen": "de la régénération"}
WHEN_WORDS = {"shielded": "tant qu’un bouclier te couvre", "full": "quand ta jauge est pleine", "echo": "tant qu’un de tes échos est debout",
              "other_low": "sous %(low)s de vie", "other_far": "à %(far)s ou plus"}
WHEN_STATUS = {"bleed": "qui saigne", "rot": "que la pourriture ronge", "burn": "qui brûle", "fracture": "à l’armure brisée", "slow": "ralentie", "vulnerable": "marquée"}
MOMENT_WORDS = {"dodge": "Quand tu esquives", "evade": "Quand ton esquive évite un coup", "perfect": "À chaque parade parfaite", "chain": "Quand tu réussis un enchaînement",
                "spend": "Quand tu dépenses ta jauge", "interrupt": "Quand tu coupes une attaque", "stagger": "Quand tu ébranles un ennemi", "kill": "Quand un ennemi tombe sous tes coups",
                "crit": "À chaque coup critique", "struck": "Quand un coup te blesse", "low": "Quand un coup te laisse sous %(low)s de vie", "broken": "Quand ton bouclier se brise",
                "loss": "Quand un de tes échos disparaît", "strike": "À chaque technique qui blesse", "mend": "Quand tu soignes un allié"}
OTHER_WORDS = {"evade": "l’attaquant", "perfect": "l’attaquant", "struck": "l’attaquant", "low": "l’attaquant", "broken": "l’attaquant", "mend": "l’allié soigné", "loss": "l’écho"}
ENEMY = ("vulnerable", "weaken", "fracture", "slow", "root", "rot")
NB = "\u00a0"


def number(value):
    text = ("%.2f" % value).rstrip("0").rstrip(".")
    return text.replace(".", ",").replace("-", "−")


def steps(value, ranks, unit):
    """« +2 / 4 / 6 % » : une valeur par rang."""
    scale = 100 if unit == "%" else 1
    values = [abs(value) * r * scale for r in range(1, ranks + 1)]
    return ("−" if value < 0 else "+") + " / ".join(number(v) for v in values) + (NB + unit if unit else "")


def seconds(value):
    return number(value) + NB + "s"


def percent(value):
    return number(value) + NB + "%"


def state(e):
    """Un état donné à soi ou à un allié : ce que c'est, puis pour combien de temps."""
    v, d = e["value"], " pendant " + seconds(e["duration_s"])
    return {
        "regen": ("régénération de %s de ta puissance par seconde" % percent(v), d), "speed": ("vitesse +" + percent(v * 100), d),
        "haste": ("gestes %s plus rapides" % percent(v * 100), d), "lifesteal": ("%s des dégâts rendus en vie" % percent(v * 100), d),
        "empower": ("prochain coup +" + percent(v * 100), ", à placer dans les " + seconds(e["duration_s"])),
    }[e["status"]]


def harm(e, many):
    """Un état posé sur un ennemi, dit avec un verbe."""
    v = e["value"]
    one, all_, rest = {
        "vulnerable": ("subit", "subissent", percent(v * 100) + " de dégâts en plus"), "weaken": ("frappe", "frappent", percent(v * 100) + " moins fort"),
        "fracture": ("perd", "perdent", percent(v * 100) + " d’armure"), "slow": ("avance", "avancent", percent(v * 100) + " moins vite"),
        "root": ("ne peut", "ne peuvent", "plus avancer"), "rot": ("pourrit", "pourrissent", "de %s de ta puissance par seconde" % percent(v)),
    }[e["status"]]
    return "%s %s pendant %s" % (all_ if many else one, rest, seconds(e["duration_s"]))


def deed(e, names, other):
    """Une chose que fait un point : (ce qu'il fait, à qui, pendant combien de temps)."""
    kind = e["type"]
    if kind == "gauge":
        return "+%s de jauge" % number(e["value"]), "", ""
    if kind == "endurance":
        return "+%s d’endurance" % number(e["value"]), "", ""
    if kind == "cooldown":
        if e["seconds"] >= READY_S:
            return "« %s » se recharge aussitôt" % names[e["ability"]], "", ""
        return ("toutes tes recharges −" if e["ability"] is None else "recharge de « %s » −" % names[e["ability"]]) + seconds(e["seconds"]), "", ""
    wide, to = number(e.get("radius_m", 0)) + NB + "m", e["to"]
    if kind == "zone":
        text = "zone de %s à l’endroit de %s pendant %s" % (wide, other if to == "other" else "tes pas", seconds(e["duration_s"]))
        if e["damage_pct"]:
            text += ", %s de ta puissance toutes les %s" % (percent(e["damage_pct"]), seconds(e["tick_s"]))
        return text + (", on y avance %s moins vite" % percent(e["status_value"] * 100) if e.get("status") == "slow" else ""), "", ""
    if kind == "status" and to in ("other", "foes", "around") and e["status"] in ENEMY:
        who = {"other": other, "foes": "les ennemis à " + wide, "around": "les ennemis à %s de %s" % (wide, other)}[to]
        return who + " " + harm(e, to != "other"), "", ""
    core, tail = {"damage": lambda: (percent(e["pct"]) + " de ta puissance en dégâts", ""), "poise": lambda: (number(e["value"]) + " d’ébranlement", ""), "status": lambda: state(e),
                  "heal": lambda: ("soin de %s de ta puissance" % percent(e["pct"]), ""),
                  "shield": lambda: ("bouclier de %s de ta puissance" % percent(e["pct"]), " pendant " + seconds(e["duration_s"]))}[kind]()
    hostile = kind in ("damage", "poise")
    whom = {"self": "", "other": (" à " if hostile else " pour ") + other, "allies": " pour toi et tes alliés à " + wide, "weakest": " pour l’allié le plus blessé à " + wide,
            "foes": " aux ennemis à " + wide, "around": " aux ennemis à %s de %s" % (wide, other)}[to]
    return core, whom, tail


def deeds(rows, names, other):
    """Les choses faites aux mêmes personnes pendant le même temps se disent ensemble."""
    said = []
    for core, whom, tail in (deed(e, names, other) for e in rows):
        if said and whom and said[-1][1:] == (whom, tail):
            said[-1] = (said[-1][0] + " et " + core, whom, tail)
        else:
            said.append((core, whom, tail))
    return " ; ".join(core + whom + tail for core, whom, tail in said) if any("," in core + tail for core, _, tail in said) else ", ".join(core + whom + tail for core, whom, tail in said)


def other_word(e, abilities):
    if e["moments"] == ["use"]:
        return "l’allié visé" if abilities[e["ability"]]["shape"]["type"] in ("ally", "allies_around") else "la cible"
    words = {OTHER_WORDS.get(m, "la cible") for m in e["moments"]}
    return words.pop() if len(words) == 1 else "l’adversaire"


def change(e, ranks):
    """Ce qu'un point change à une technique, sans la nommer."""
    if e["op"] == "append":
        if e["value"]["on"] == "hit":
            return "les ennemis touchés " + harm(e["value"], True)
        core, tail = state(e["value"])
        return core + {"ally": " pour l’allié visé", "self": ""}[e["value"]["on"]] + tail
    path, field = e["path"].split("."), e["path"].split(".")[-1]
    word = "durée " + LASTS[path[1]] if path[0] == "effects" and field == "duration_s" else MOD_WORDS[e["path"]]
    unit = "%" if e["op"] == "pct" or field in ("value", "ratio") else "°" if field == "angle_deg" else {"_s": "s", "_m": "m"}.get(field[-2:], "")
    return word + " " + steps(e["value"], ranks, unit)


def describe(node, rules, abilities):
    """Texte français d'un point, avec sa valeur à chaque rang. Il ne dit que ce que ses effets font."""
    ranks, names = rules["ranks"][node["kind"]], {k: a["name"] for k, a in abilities.items()}
    marks = {"low": percent(rules["low"] * 100), "far": number(rules["far_m"]) + NB + "m"}
    out, last = [], None
    for e in node["effects"]:
        kind = e["type"]
        if kind == "mod":
            if last == e["ability"]:
                out[-1] += ", " + change(e, ranks)
            else:
                out.append("« %s » : %s" % (names[e["ability"]], change(e, ranks)))
        elif kind == "stat" and e["stat"] == "overflow":
            out.append("%s des soins en trop deviennent un bouclier de %s, jusqu’à %s de la vitalité de l’allié" % (
                percent(e["value"] * 100), seconds(rules["overflow"]["duration_s"]), percent(rules["overflow"]["cap"] * 100)))
        elif kind == "stat":
            word, unit = STAT_WORDS[e["stat"]]
            out.append(word + " " + (steps(-e["value"], ranks, "%") if unit == "-%" else steps(e["value"], ranks, unit)))
        elif kind == "mended":
            out.append("Soins %s sur un allié %s" % (steps(e["value"], ranks, "%"), WHEN_WORDS[e["when"]] % marks))
        elif kind in SIDES:
            about = WHEN_WORDS[e["when"]] % marks if e["when"] in WHEN_WORDS else WHEN_STATUS[e["status"]]
            if e["when"].startswith("other_"):
                about = ("contre une cible " if kind == "dealt" else "venant d’une cible ") + about
            out.append("Dégâts %s %s %s" % ("infligés" if kind == "dealt" else "subis", steps(e["value"] if kind == "dealt" else -e["value"], ranks, "%"), about))
        else:
            heads = ["« %s »" % names[e["ability"]] if m == "use" else MOMENT_WORDS[m] % marks for m in e["moments"]]
            start = heads[0] + "".join(" ou " + h[0].lower() + h[1:] for h in heads[1:])
            if e.get("each", 1) > 1:
                start = "Toutes les %d techniques qui blessent" % e["each"]
            if e.get("when"):
                start += " " + WHEN_WORDS[e["when"]] % marks
            out.append("%s : %s" % (start, deeds(e["do"], names, other_word(e, abilities))) +
                       (". Au plus une fois toutes les " + seconds(e["every_s"]) if e["every_s"] > 1 else ""))
        last = e["ability"] if kind == "mod" else None
    return ". ".join(out) + "."


def dump(table):
    """Écriture stable : un point par ligne, pour que chaque réglage se voie dans une relecture."""
    def line(value):
        return json.dumps(value, ensure_ascii=False)
    out = ["{"] + ["  %s: %s," % (line(k), line(table[k])) for k in table if k not in ("rules", "records")]
    out += ['  "rules": {'] + ["    %s: %s%s" % (line(k), line(v), "," if i < len(table["rules"]) - 1 else "") for i, (k, v) in enumerate(table["rules"].items())] + ["  },", '  "records": [']
    for i, tree in enumerate(table["records"]):
        out.append("    {")
        keys = list(tree)
        for j, key in enumerate(keys):
            end = "," if j < len(keys) - 1 else ""
            if type(tree[key]) is list and tree[key] and type(tree[key][0]) is dict:
                rows = tree[key]
                out += ["      %s: [" % line(key)] + ["        %s%s" % (line(r), "," if n < len(rows) - 1 else "") for n, r in enumerate(rows)] + ["      ]" + end]
            else:
                out.append("      %s: %s%s" % (line(key), line(tree[key]), end))
        out.append("    }" + ("," if i < len(table["records"]) - 1 else ""))
    return "\n".join(out + ["  ]", "}"]) + "\n"


# -- contrôle ------------------------------------------------------------------
# Forme d'une branche : étage et genre de chaque point. Un patron compte sur cet ordre, il ne bouge donc plus.
SHAPE = tuple(zip((1, 1, 2, 2, 3, 3, 4, 4, 5, 6), ("stitch", "stitch", "motif", "stitch", "motif", "stitch", "motif", "stitch", "motif", "master")))
ROLES = ("protection", "damage", "healing", "support")
# Le plus qu'un point donne à son dernier rang. Au-delà, les combats auraient été réglés pour rien.
MOST = {"hp": .06, "power": .03, "armor": 9, "speed": .03, "healing": .06, "shielding": .25, "poise": .15, "lasting": .15,
        "endurance_max": 15, "endurance_regen": .12, "dodge_cost": 4.5, "dodge_window": .1, "crit_chance": .045, "crit_power": .3,
        "perfect_window": .1, "threat": .24, "control_taken": .24, "accord": .3, "overflow": .4}
GIFTS = {"gauge": 3, "endurance": 25, "damage": 250, "heal": 100, "shield": 220, "poise": 20}
STATES = {"regen": 45, "rot": 30, "vulnerable": .08, "weaken": .12, "fracture": .3, "slow": .3, "speed": .2, "haste": .15, "empower": .6, "lifesteal": .2, "root": .8}
BESIDE = ("abilities.json", "classes.json")     # techniques, mutations et jauges : leurs noms sont à l'écran avec l'arbre
FIELDS = {"stat": {"stat", "value"}, "mod": {"ability", "path", "op", "value"}, "on": {"moments", "every_s", "do"}}
NOBODY = ("dodge", "spend")                                     # moments sans personne en face, ou pas toujours


@lru_cache
def bare(name):
    """Un nom sans majuscule ni article : à l'écran, « Le Contretemps » se confond avec la technique « Contretemps »."""
    name = name.lower()
    return next((name[len(a):] for a in ("le ", "la ", "les ", "l’") if name.startswith(a)), name)


def words(folder):
    """Les noms déjà pris dans les autres fichiers de design/data ; à part et sans article, ceux qui se lisent à côté de l'arbre."""
    taken, beside = {}, {}

    def walk(value, name):
        if isinstance(value, dict):
            for k, v in value.items():
                if k == "name" and isinstance(v, str):
                    taken.setdefault(v.lower(), name)
                    if name in BESIDE:
                        beside.setdefault(bare(v), name)
                walk(v, name)
        elif isinstance(value, list):
            for v in value:
                walk(v, name)
    for path in sorted(folder.glob("*.json")):
        if path.name != FILE.name:
            walk(json.loads(path.read_text(encoding="utf-8")), path.name)
    return taken, beside


def check_rules(ref, need):
    rules = ref.trame.rules
    ranks, strata = rules["ranks"], rules["strata"]
    need(set(ranks) == {"stitch", "motif", "seam", "master"} and all(type(r) is int and 1 <= r <= 9 for r in ranks.values()), "Trame : rangs")
    need(rules["points_per_level"] == 1 and rules["masters_max"] == 1, "Trame : un point par niveau, un seul maître-point")
    need([s["spent"] for s in strata][:1] == [0] and strata[0]["level"] == 2 and all(a["level"] < b["level"] and a["spent"] < b["spent"] for a, b in zip(strata, strata[1:])), "Trame : étages")
    room = 0
    for n, gate in enumerate(strata, 1):
        need(gate["spent"] <= room and gate["spent"] < ref.trame.points(gate["level"]), "Trame : étage %d hors d'atteinte" % n)
        room += sum(ranks[kind] for stratum, kind in SHAPE if stratum == n)
    need(2 * rules["seam"]["spent"] < ref.trame.points(rules["seam"]["level"]), "Trame : couture hors d'atteinte")
    need(0 < rules["low"] <= .5 and rules["far_m"] > 0 and 0 < rules["versus_share"] <= 1, "Trame : bornes")
    need(set(rules["caps"]) == set(SIDES) and all(0 < v <= .3 for v in rules["caps"].values()), "Trame : plafonds")
    need(0 < rules["overflow"]["cap"] <= .2 and 0 < rules["overflow"]["duration_s"] <= 10, "Trame : soins en trop")


def check_deed(ref, need, label, e, known, moments):
    kind = e.get("type")
    if kind not in DEEDS:
        need(False, label + " : action inconnue " + str(kind))
        return
    extra = {"radius_m"} if e.get("to") in WIDE else set()
    if kind == "damage" and "affinity" in e:
        extra |= {"affinity"}
        need(e["affinity"] in ref.combat["affinities"], label + " : affinité")
    if kind == "zone" and "status" in e:
        extra |= {"status", "status_value", "status_duration_s"}
        need(e["status"] == "slow" and 0 < e["status_value"] <= .3 and 0 < e["status_duration_s"] <= 2, label + " : état de la zone")
    need(set(e) == {"type"} | DEEDS[kind] | extra, label + " : champs de " + kind)
    if "to" in e:
        need(e["to"] in SPOTS and 0 < e.get("radius_m", 1) <= 14, label + " : destinataire")
        need(e["to"] not in ("other", "around") or not set(moments) & set(NOBODY), label + " : personne en face à ce moment")
    if kind == "cooldown":
        need(e["ability"] is None and 0 < e["seconds"] <= 2 or e["ability"] in known and 0 < e["seconds"] <= READY_S, label + " : recharge")
    elif kind == "zone":
        need(e["to"] in ("self", "other") and e["radius_m"] <= 4 and 0 < e["duration_s"] <= 6 and e["tick_s"] >= .25 and 0 <= e["damage_pct"] / e["tick_s"] <= 20 and e["heal_pct"] == 0, label + " : zone hors bornes")
    elif kind == "status":
        need(e["status"] in STATES and e["status"] in ref.combat["statuses"] and 0 < e["value"] <= STATES[e["status"]] and 0 < e["duration_s"] <= (1 if e["status"] == "root" else 9), label + " : état hors bornes")
    else:
        need(0 < e["value" if "value" in DEEDS[kind] else "pct"] <= GIFTS[kind] and 0 < e.get("duration_s", 1) <= 9, label + " : %s hors bornes" % kind)


def check_node(ref, need, node, cls, level):
    """Un point : ses champs, ses bornes, et des techniques que le personnage connaît déjà à ce niveau."""
    label, ranks = node["id"], ref.trame.rules["ranks"][node["kind"]]
    known = [a for a in cls["abilities"] if ref.abilities[a]["min_level"] <= level]
    need(bool(node["effects"]), label + " : aucun effet")
    need(sum(e.get("type") == "on" for e in node["effects"]) <= 1, label + " : un point n'attend qu'un moment, il n'a qu'un délai")
    for e in node["effects"]:
        kind = e.get("type")
        if kind == "stat":
            need(set(e) == {"type", "stat", "value"} and e["stat"] in STATS and 0 < abs(e["value"]) * ranks <= MOST[e["stat"]] + 1e-9, label + " : gain hors bornes")
            need(e["value"] > 0 or e["stat"] in ("dodge_cost", "threat"), label + " : une perte")
        elif kind in SIDES:
            need(set(e) == {"type", "when", "value"} | ({"status"} if e.get("when") == "other_status" else set()), label + " : champs")
            need(e["when"] in WHENS and 0 < e["value"] * ranks <= ref.trame.rules["caps"][kind] and e.get("status", "slow") in ref.combat["statuses"], label + " : condition")
        elif kind == "mod":
            need(set(e) == {"type"} | FIELDS["mod"] and e["op"] in ("pct", "add", "append") and e["ability"] in known, label + " : technique pas encore apprise ou changement inconnu")
            part = e["path"].split(".")
            need(e["path"] == "effects" if e["op"] == "append" else e["path"] in MOD_WORDS or len(part) == 3 and part[0] == "effects" and part[1] in LASTS and part[2] == "duration_s",
                 label + " : aucun mot pour " + e["path"])
        elif kind == "on":
            optional = {k for k in ("ability", "each", "when", "status") if k in e}
            need(set(e) == {"type"} | FIELDS["on"] | optional and bool(e["moments"]) and set(e["moments"]) <= set(MOMENTS), label + " : moment")
            need(e["every_s"] >= 1 and bool(e["do"]), label + " : délai trop court, ou rien à faire")
            need((e["moments"] == ["use"]) == ("ability" in e) and e.get("ability", known[0]) in known, label + " : technique attendue")
            need("each" not in e or e["moments"] == ["strike"] and type(e["each"]) is int and 2 <= e["each"] <= 20, label + " : compte")
            need(e.get("when") is None or e["when"] in WHENS and ("status" in e) == (e["when"] == "other_status"), label + " : condition")
            for d in e["do"]:
                check_deed(ref, need, label, d, known, e["moments"])
        else:
            need(False, label + " : effet inconnu " + str(kind))


def check_tree(ref, out, tree, check_ability):
    need, found = out.need, len(out)
    cid, rules, nodes = tree["class_id"], ref.trame.rules, tree["nodes"]
    cls, branches = ref.classes[cid], [b["id"] for b in tree["branches"]]
    need(tree["id"] == "tr_" + cid and type(tree["version"]) is int and tree["version"] >= 1, cid + " : arbre")
    need(len(set(branches)) == 3 and all(b["role"] in ROLES and b["name"] and b["text"] for b in tree["branches"]), cid + " : branches")
    want = [("%s_%s_%d" % (cid, b, i), b, stratum, kind) for b in branches for i, (stratum, kind) in enumerate(SHAPE, 1)]
    need([(n["id"], n["branch"], n["stratum"], n["kind"]) for n in nodes[:30]] == want, cid + " : ordre des points")
    pairs = [[branches[0], branches[1]], [branches[1], branches[2]], [branches[0], branches[2]]]
    need([(n["id"], n["kind"], n["between"]) for n in nodes[30:]] == [("%s_seam_%d" % (cid, i), "seam", p) for i, p in enumerate(pairs, 1)], cid + " : coutures")
    if len(out) > found:
        return                  # les points ne sont pas à leur place : le reste ne voudrait rien dire
    for node in nodes:
        gate = rules["seam"] if node["kind"] == "seam" else rules["strata"][node["stratum"] - 1]
        # Le premier étage peut parler d'une technique apprise un niveau plus tard ; les autres, jamais.
        check_node(ref, need, node, cls, gate["level"] + (1 if node.get("stratum") == 1 else 0))
        need(("mark" in node) == (node["kind"] == "master") and node.get("mark", "x") != "", node["id"] + " : marque visible")
    if len(out) > found:
        return                  # un point mal écrit ne se raconte pas et ne se tisse pas
    for node in nodes:
        need(node["text"] == describe(node, rules, ref.abilities), node["id"] + " : texte à réécrire avec --write")
    # Chaque point seul, puis tout l'arbre d'un coup, avec chaque mutation et chaque arme légendaire : aucune technique ne doit casser.
    full = [rules["ranks"][n["kind"]] for n in nodes]
    alone = [[r if i == j else 0 for j, r in enumerate(full)] for i in range(len(full))]
    arms = {}
    for row in ref.equipment.values():
        if "legendary_effect" in row:
            arms.setdefault(row["legendary_effect"]["ability_id"], []).append(row["legendary_effect"]["mods"])
    for woven in [ref.trame.weave(cid, ranks) for ranks in [full] + alone]:
        for aid in cls["abilities"] if set(woven["stats"]) & set(CRAFT) else woven["mods"]:
            for mutation in [None] + [m["id"] for m in ref.abilities[aid]["mutations"]]:
                for mods in [()] + arms.get(aid, []):
                    for rank in (1, 5) if mutation is None else (3, 5):
                        try:
                            ab = technique(ref.ability(aid, rank, mutation, mods), woven)
                            check_ability(ref, out, ab, aid + " avec la Trame")
                            if "combo" in ab:
                                check_ability(ref, out, apply_mods(ab, ab["combo"]["mods"]), aid + " enchaîné avec la Trame")
                        except (RuleError, KeyError, TypeError) as exc:
                            need(False, "%s avec la Trame : %s" % (aid, exc))
    ids = [n["id"] for n in nodes]
    need(len({p["id"] for p in tree["patterns"]}) == 6, cid + " : six arbres conseillés")
    for p in tree["patterns"]:
        need(len(p["path"]) == 23 and set(p["path"]) <= set(ids) and p["name"] and p["text"], p["id"] + " : chemin")
        for level in range(2, len(p["path"]) + 2):
            try:
                ref.trame.check(cid, level, ref.trame.decode(cid, ref.trame.follow(cid, p["id"], level)))
            except RuleError as exc:
                need(False, "%s au niveau %d : %s" % (p["id"], level, exc))


def check(ref, out, check_ability):
    """Contrôle les cinq arbres. `out` et `check_ability` viennent de tools/combat/check.py : une technique cousue reste une technique."""
    need, found = out.need, len(out)
    need(set(ref.trame.trees) == set(ref.classes), "un arbre par classe attendu")
    check_rules(ref, need)
    if len(out) > found:
        return
    (taken, beside), seen = words(FILE.parent), {}
    for tree in ref.trame.trees.values():
        check_tree(ref, out, tree, check_ability)
        for row in tree["nodes"] + tree["branches"]:
            name = row["name"].lower()
            where = taken.get(name) or beside.get(bare(name))
            need(not where, "%s : « %s » est déjà un nom dans %s" % (row["id"], row["name"], where))
            need(name not in seen, "%s : « %s » est déjà le nom de %s" % (row["id"], row["name"], seen.get(name)))
            seen[name] = row["id"]
    low = [n["id"].lower() for t in ref.trame.trees.values() for n in t["nodes"] + t["patterns"]]
    need(len(low) == len(set(low)), "Trame : identifiant en double")


def main():
    from .check import Report, check_ability
    from .reference import Reference
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--write", action="store_true", help="réécrit les textes à partir des effets")
    a = p.parse_args()
    ref = Reference.load()
    if a.write:
        table = ref.raw["talents"]
        for tree in table["records"]:
            for node in tree["nodes"]:
                node["text"] = describe(node, table["rules"], ref.abilities)
        FILE.write_text(dump(table), encoding="utf-8")
    out = Report()
    check(ref, out, check_ability)
    for line in out:
        print("ERREUR", line)
    if out:
        raise SystemExit(1)
    trees = ref.trame.trees.values()
    print("OK : %d arbres, %d points, %d arbres conseillés." % (len(trees), sum(len(t["nodes"]) for t in trees), sum(len(t["patterns"]) for t in trees)))


if __name__ == "__main__":
    main()
