"""Ce que les écrans savent des objets, des lieux et des personnages, tiré de design/data sans rien inventer.

`facts` contient des lignes toutes prêtes, « Durée » et « 20 min » par exemple : le C++ ne connaît aucune règle d'objet.
"""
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
            "rarities": RARITIES, "categories": CATEGORIES, "classes": {r["id"]: r["name"] for r in read(DATA / "classes.json")["records"]}, "maps": maps or {}}
