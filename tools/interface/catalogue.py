"""Ce que les écrans savent des objets, des lieux et des personnages, tiré de design/data sans rien inventer.

`facts` contient des lignes toutes prêtes, « Durée » et « 20 min » par exemple : le C++ ne connaît aucune règle d'objet.
"""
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
    gear = {r["id"]: r for r in read(DATA / "equipment.json")["records"]}
    known, meals = facts(), {r["id"] for r in read(DATA / "food.json")["meals"]}
    items = []
    for r in table("items").values():
        g = gear.get(r["id"], {})
        items.append({"id": r["id"], "name": r["name"], "category": r["category"], "rarity": r["rarity"], "min_level": r["min_level"], "stack": r["stack_limit"],
                      "price": r["npc_reference_gold"], "tradable": r["tradable"], "at_risk": r["risk_policy"] == "carried_at_risk",
                      "slot": g.get("slot", ""), "class": g.get("class_id") or "", "item_level": g.get("item_level", 0), "meal": r["id"] in meals, "facts": known.get(r["id"], [])})
    return {"items": items, "zones": {k: v["name"] for k, v in table("zones").items()}, "npcs": {k: v["name"] for k, v in table("npcs").items()},
            "rarities": RARITIES, "categories": CATEGORIES, "classes": {r["id"]: r["name"] for r in read(DATA / "classes.json")["records"]}, "maps": maps or {}}
