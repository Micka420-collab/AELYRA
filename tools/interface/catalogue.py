"""Ce que les écrans savent des objets, des lieux et des personnages, tiré de design/data sans rien inventer.

`facts` contient des lignes toutes prêtes, « Durée » et « 20 min » par exemple : le C++ ne connaît aucune règle d'objet.
"""
import re

from tools.combat import temper
from tools.story.data import DATA, read, table

RARITIES = {"common": "Commun", "uncommon": "Peu commun", "rare": "Rare", "epic": "Épique", "legendary": "Légendaire", "mythic": "Mythique"}
CATEGORIES = {"weapon": "arme", "armor": "armure", "consumable": "consommable", "resource": "ressource", "material": "matière", "ingredient": "ingrédient", "relic": "relique",
              "tool": "outil", "quest": "objet de quête", "housing": "mobilier", "pen": "enclos", "feed": "fourrage", "mount_gear": "harnachement",
              "mount_evolution": "mue", "mount_skin": "apparence de monture"}
EFFECTS = {"hp": "Vie", "armor": "Armure", "speed": "Vitesse", "power": "Puissance",
           "pace": "Allure", "breath": "Souffle", "burden": "Portage", "calm": "Sang-froid"}
GAUGES = {"satiety": "Appétit", "rest": "Repos", "spark": "Éveil", "trust": "Confiance"}
SLOTS = {"weapon": "arme", "chest": "torse", "feet": "bottes", "offhand": "main gauche", "saddle": "selle", "bags": "sacoches", "charm": "talisman"}

TRIPLE = re.compile(r"([+−]?)([\d,]+) / ([\d,]+) / ([\d,]+)((?:\u00a0(?:%|s|m)(?!\w))?)")       # « −4 / 8 / 12 % » : le signe, une valeur par rang, l'unité


def percent(value):
    return f"+{round(value * 100)}\u202f%"


def hours(value):
    return f"{value // 24}\u00a0jours" if value % 24 == 0 else f"{value}\u00a0h"


def facts():
    """Objet → lignes de sa fiche."""
    out = {}
    food, breeding, mounts = read(DATA / "food.json"), read(DATA / "breeding.json"), read(DATA / "mounts.json")
    for meal in food["meals"]:
        out[meal["id"]] = [["Durée", f"{meal['minutes']}\u00a0min"], *([EFFECTS[k], percent(v)] for k, v in meal["effects"].items())]
        if "shared" in meal:
            out[meal["id"]].append(["Portions", str(meal["shared"]["portions"])])
    for feed in food["feeds"]:
        out[feed["id"]] = [["Appétit", f"+{feed['satiety']}"], ["Confiance", f"+{feed['trust']}"]]
    for thing in breeding["objects"]:
        out[thing["id"]] = [[GAUGES[thing["gauge"]], f"+{str(thing['per_h']).replace('.', ',')} par heure"], ["Tient", hours(thing["life_h"])]]
    for lure in breeding["lures"]:
        if lure["bonus"]:
            out[lure["id"]] = [["Chances d’apprivoiser", percent(lure["bonus"])]]
    for gear in mounts["gear"]:
        out[gear["id"]] = [["Pour", f"la {SLOTS[gear['slot']]}" if gear["slot"] == "saddle" else SLOTS[gear["slot"]]], *([EFFECTS[k], percent(v)] for k, v in gear["effects"].items())]
    return out


# Le signe d'un point dit ce que fait son premier effet. Un maître-point a le sien, du même nom que lui (tools/interface/art/metier.py).
SIGNS = {
    "stat": {"hp": "Coeur", "armor": "Bouclier", "shielding": "Bouclier", "power": "Lame", "crit_chance": "Etoile", "crit_power": "Etoile", "healing": "Feuille", "overflow": "Feuille",
             "endurance_max": "Souffle", "endurance_regen": "Souffle", "speed": "Souffle", "dodge_cost": "Souffle", "dodge_window": "Souffle", "perfect_window": "Oeil", "threat": "Cloche",
             "control_taken": "Maillon", "poise": "Marteau", "accord": "Fuseau", "lasting": "Goutte"},
    "when": {"shielded": "Bouclier", "full": "Fuseau", "echo": "Echo", "other_low": "Faux", "other_far": "Fleche", "other_status": "Marque"},
    "do": {"gauge": "Fuseau", "endurance": "Souffle", "cooldown": "Sablier", "damage": "Lame", "heal": "Feuille", "shield": "Bouclier", "poise": "Marteau", "zone": "Cercle"},
    "status": {"empower": "Lame", "vulnerable": "Marque", "fracture": "Marteau", "regen": "Feuille", "lifesteal": "Croc", "bleed": "Goutte", "rot": "Goutte", "slow": "Maillon", "root": "Maillon",
               "haste": "Sablier", "speed": "Souffle", "weaken": "Bouclier"},
    "path": {"cooldown_s": "Sablier", "cast_s": "Sablier", "power_pct": "Lame", "shape": "Cercle", "summon": "Echo", "detonate": "Echo", "zone": "Cercle", "drain": "Croc"},
}


def sign(node):
    """Le nom du signe gravé sur un point."""
    if node["kind"] == "master":
        return node["id"].rsplit("_", 1)[0]
    first = node["effects"][0]
    kind = first["type"]
    if kind == "stat":
        return SIGNS["stat"][first["stat"]]
    if kind in ("taken", "mended"):
        return "Bouclier" if kind == "taken" else "Feuille"
    if kind == "dealt":
        return SIGNS["when"][first["when"]]
    if kind == "on":
        first = first["do"][0]
        return SIGNS["status"][first["status"]] if first["type"] == "status" else SIGNS["do"][first["type"]]
    if first["op"] == "append":                                # le point ajoute un effet à la technique
        return SIGNS["status"][first["value"]["status"]]
    words = [w for w in first["path"].split(".") if w != "effects"]
    return SIGNS["status"].get(words[0]) or SIGNS["path"][words[0]]


def by_rank(text, ranks):
    """« recharge −4 / 8 / 12 % » donne une ligne par rang : la phrase entière au premier, puis seulement ce qui change. L'écran n'a aucun calcul à faire."""
    if ranks == 1:
        return [text]
    return [TRIPLE.sub(r"\1\2\5", text), *(", ".join(sign + more[k] + unit for sign, _, *more, unit in TRIPLE.findall(text)) for k in range(ranks - 1))]


def talents():
    """Les cinq arbres de la Trame, sans leurs effets : ce que l'écran des compétences montre, et les règles qui ouvrent un point."""
    data, trees = read(DATA / "talents.json"), {}
    for tree in data["records"]:
        branch = {b["id"]: n for n, b in enumerate(tree["branches"])}
        place = {n["id"]: i for i, n in enumerate(tree["nodes"])}
        trees[tree["class_id"]] = {
            "branches": [{k: b[k] for k in ("name", "role", "text")} for b in tree["branches"]],
            "nodes": [{"kind": n["kind"], "name": n["name"], "sign": sign(n), "ranks": by_rank(n["text"], data["rules"]["ranks"][n["kind"]]),
                       **({"between": [branch[b] for b in n["between"]]} if "between" in n else {"branch": branch[n["branch"]], "stratum": n["stratum"]})} for n in tree["nodes"]],
            "patterns": [{"name": p["name"], "text": p["text"], "path": [place[n] for n in p["path"]]} for p in tree["patterns"]]}
    return {"rules": data["rules"], "trees": trees}


def build(maps=None):
    equipment, things = read(DATA / "equipment.json"), table("items")
    gear, law = {r["id"]: r for r in equipment["records"]}, equipment["temper"]
    known, meals = facts(), {r["id"] for r in read(DATA / "food.json")["meals"]}

    def row(r):
        base, tier = temper.split(r["id"])
        g, lines = gear.get(base, {}), known.get(r["id"], [])
        if g and (most := temper.most(law, r)):
            lines = [["Trempe", f"{tier} sur {most}"], *([["Force", percent(temper.gain(law, tier) - 1)]] if tier else []), *lines]
        return {"id": r["id"], "name": r["name"], "category": r["category"], "rarity": r["rarity"], "min_level": r["min_level"], "stack": r["stack_limit"],
                "price": r["npc_reference_gold"], "tradable": r["tradable"], "at_risk": r["risk_policy"] == "carried_at_risk",
                "slot": g.get("slot", ""), "class": g.get("class_id") or "", "item_level": g.get("item_level", 0), "meal": r["id"] in meals, "facts": lines,
                **({"tempered_gold": r["tempered_gold"]} if tier else {})}

    # Les pièces trempées ne sont dans aucune table : elles se déduisent, et suivent toutes les autres.
    return {"items": [row(r) for r in [*things.values(), *temper.records(equipment, things).values()]],
            "zones": {k: v["name"] for k, v in table("zones").items()}, "npcs": {k: v["name"] for k, v in table("npcs").items()},
            "rarities": RARITIES, "categories": CATEGORIES, "classes": {r["id"]: r["name"] for r in read(DATA / "classes.json")["records"]}, "maps": maps or {},
            "talents": talents()}
