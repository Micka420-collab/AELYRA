"""Inventaire d'essai : le sac de la partie commune et les chiffres de tools/combat/reference.py."""
from functools import lru_cache

from tools.combat.reference import Reference
from tools.interface import partie

ECRAN = "Inventaire"
WORN = {"chest": "keel_coat", "feet": "woven_boots"}
CLASS = {"Yin": "axe", "Kwang": "blade", "Voyageur": "bow"}


@lru_cache(maxsize=1)
def reference():
    return Reference.load()


def boosts(ref, class_id, level):
    """Ce que chaque pièce portable apporte, par différence avec la même personne sans elle."""
    base, own = ref.combat["base"], ref.classes[class_id]
    weapon, out = ref.classes[class_id]["starter_weapon"], {}
    bare = ref.character(class_id, level=level, gear={"weapon": weapon})
    for row in ref.equipment.values():
        if row["class_id"] not in (None, class_id) or ref.items[row["id"]]["min_level"] > level:
            continue
        if row["slot"] == "weapon":
            now = ref.character(class_id, level=level, gear={"weapon": row["id"]})
            out[row["id"]] = {"hp": 0, "power": now["power"] - base["power"] * own["power_mult"] * base["own_share_power"] * ref.curve(level)}
        else:
            now = ref.character(class_id, level=level, gear={"weapon": weapon, row["slot"]: row["id"]})
            out[row["id"]] = {"hp": now["hp"] - bare["hp"], "power": 0}
    return out


def worn(voie):
    """Tenue de départ : la meilleure arme de la classe jusqu'au niveau 8, et deux pièces d'armure communes."""
    ref = reference()
    known = [r for r in ref.equipment.values() if r["class_id"] == CLASS[voie] and r["slot"] == "weapon" and ref.items[r["id"]]["min_level"] <= 8]
    return {**WORN, "weapon": max(known, key=lambda r: (r["item_level"], r["id"]))["id"]}


def build(places, voie):
    p = partie.shared()
    game, world, ref = p.game, p.game.world, reference()
    class_id, level, common = CLASS[voie], world.levels[partie.ME], partie.purse(p)
    gear = worn(voie)
    figures = ref.character(class_id, voie.lower(), level, gear)
    bag = {k: n - (k in gear.values()) for k, n in common["sac"].items() if n - (k in gear.values())}
    fix = world.rules.economy["repair"]
    fees = world.rules.economy
    return {
        "heros": {"nom": voie, "voie": ref.voies[voie.lower()]["name"], "classe": class_id, "niveau": level},
        "etat": {"or": common["or"], "sac": bag, "tenue": gear, "chiffres": {k: round(figures[k], 6) for k in ("hp", "power", "armor", "speed")},
                 "apports": {k: {s: round(v, 6) for s, v in b.items()} for k, b in boosts(ref, class_id, level).items()},
                 "usure": {"heures": game.hunt.worn.get(partie.ME, 0), "part": round(game.hunt.worn.get(partie.ME, 0) / fix["blocked_after_hours"], 4),
                           "prix": game.hunt.bill(partie.ME), "hors_usage": not game.hunt.fit(partie.ME)},
                 "repas": None},
        "repas": {i: m["minutes"] * 60 for i, m in world.rules.meals.items()},
        "reparation": {"bloque": fix["blocked_after_hours"], "maximum": fix["worn_max_hours"], "minimum": fees["repair_fee_min_gold"], "par_niveau_et_heure": fix["gold_per_level_hour"]},
        "heure": common["heure"],
    }
