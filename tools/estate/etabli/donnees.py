"""Ce que lit l'établi jouable, tiré des données du jeu : les règles pour regles.js, les lieux et le butin pour la chasse."""
import json

from ...combat import temper
from ..game import Game
from ..world import DATA, Rules

ITEM = ("name", "category", "rarity", "min_level", "stack_limit", "npc_reference_gold", "tradable")
FIGHTS = 12                                        # combats ordinaires par heure de chasse, dans la page
TRADES = {"forge": "Forge", "woodwork": "Bois", "alchemy": "Alchimie", "cooking": "Cuisine"}


def rules_for_js(rules=None):
    """Ce que regles.js lit : les mêmes nombres que le serveur, sans rien y ajouter."""
    rules = rules or Rules.load()
    e = rules.economy
    return {
        "items": {i: {k: r[k] for k in ITEM} for i, r in rules.items.items() if not r.get("tier")},
        "gear": {r["id"]: {"class_id": r["class_id"], "slot": r["slot"], "item_level": r["item_level"]} for r in rules.equipment["records"] if r["id"] in rules.items},
        "starters": sorted(i for i in Game(rules).falls.kept if temper.split(i)[1] == 0),
        "equipment": {"temper": rules.equipment["temper"]}, "recipes": rules.recipes, "crafts": rules.crafts,
        "cities": {c["id"]: {"name": c["name"]} for c in rules.estate["cities"]},
        "economy": {k: e[k] for k in ("courier", "market_listing_fee_gold", "market_fee_bps", "market_fatigue", "market_hold")},
    }


def world(rules):
    """Ce que monde.js lit en plus : qui habite où, et ce que laissent les créatures."""
    read = lambda n: json.loads((DATA / (n + ".json")).read_text("utf-8"))
    npcs, tables = {r["id"]: r for r in read("npcs")["records"]}, {t["creature_id"]: t for t in rules.raw["loot_tables"]["records"]}
    people = {t["npc"] for t in rules.crafts["temper"]["tiers"]} | {c["npc"] for c in rules.crafts["stalls"]["cities"].values()}
    hunts = {}
    for cid, t in tables.items():
        c = rules.creatures[cid]
        boss = c["disposition"] in ("boss", "raid")
        row = {"id": cid if boss else c["zone_id"], "name": c["name"] if boss else rules.zones[c["zone_id"]]["name"], "boss": boss, "level": c["level"], "place": rules.zones[c["zone_id"]]["name"], "beasts": []}
        hunt = hunts.setdefault(row["id"], row)
        hunt["level"] = max(hunt["level"], c["level"])
        hunt["beasts"].append({"name": c["name"], "gold": [t.get("gold_min", 0), t.get("gold_max", 0)], "rolls": [[r["chance"], [[x["item_id"], x["weight"], x["min_qty"], x["max_qty"]] for x in r["entries"]]] for r in t["rolls"]]})
    t = rules.crafts["temper"]
    return {"shop": {k: rules.economy["shop"][k] for k in ("rarities", "categories", "price_mult")}, "keep": ["loose_thread", *(x["component"] for x in t["tiers"]), *(b["item"] for b in t["beats"])],
            "npcs": {i: {"name": npcs[i]["name"], "role": npcs[i]["role"]} for i in sorted(people)}, "hunts": sorted(hunts.values(), key=lambda h: (h["boss"], h["level"], h["name"])), "fights": FIGHTS, "trades": TRADES,
            "rarities": {"common": "commun", "uncommon": "peu commun", "rare": "rare", "epic": "épique", "legendary": "légendaire", "mythic": "mythique"},
            "classes": {"blade": "Bretteur des Plis", "axe": "Brise-Strate", "staff": "Tisse-Écho", "necromancer": "Nécromancien des Noms", "bow": "Archer des Courants"}}
