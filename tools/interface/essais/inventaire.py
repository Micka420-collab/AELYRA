"""Inventaire d'essai : le sac de la partie commune et les chiffres de tools/combat/reference.py."""
from functools import lru_cache

from tools.combat import temper
from tools.combat.reference import Reference
from tools.interface import partie

ECRAN = "Inventaire"
WORN = {"chest": "keel_coat", "feet": "woven_boots"}
CLASS = {"Yin": "axe", "Kwang": "blade", "Voyageur": "bow"}


@lru_cache(maxsize=1)
def reference():
    return Reference.load()


def body(ref, class_id, voie, level, talents=None):
    """La même personne sans aucune pièce, avec son arbre, et ce que chaque pièce portable lui apporte."""
    base, own = ref.combat["base"], ref.classes[class_id]
    weapon, out = ref.classes[class_id]["starter_weapon"], {}
    bare = ref.character(class_id, voie, level, {"weapon": weapon}, talents=talents)
    power = base["power"] * own["power_mult"] * base["own_share_power"] * ref.curve(level)
    if talents:  # l'arbre multiplie la puissance entière : sa part sur le corps seul se lit sur n'importe quelle arme
        power *= bare["power"] / ref.character(class_id, voie, level, {"weapon": weapon})["power"]
    for row in ref.equipment.values():
        item = ref.items[row["id"]]
        if row["class_id"] not in (None, class_id) or item["min_level"] > level:
            continue
        for tier in range(temper.most(ref.raw["equipment"]["temper"], item) + 1):
            piece = temper.name(row["id"], tier)
            if row["slot"] == "weapon":
                out[piece] = {"hp": 0, "power": round(ref.character(class_id, voie, level, {"weapon": piece}, talents=talents)["power"] - power, 6)}
            else:
                out[piece] = {"hp": round(ref.character(class_id, voie, level, {"weapon": weapon, row["slot"]: piece}, talents=talents)["hp"] - bare["hp"], 6), "power": 0}
    return {"nu": {"hp": round(bare["hp"], 6), "power": round(power, 6), "armor": bare["armor"], "speed": bare["speed"]}, "apports": out}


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
    bodies = {c: body(ref, c, voie.lower(), level) for c in ref.classes}
    bag = {k: n - (k in gear.values()) for k, n in common["sac"].items() if n - (k in gear.values())}
    fix = world.rules.economy["repair"]
    fees = world.rules.economy
    return {
        "heros": {"nom": partie.ME[2:], "voie": ref.voies[voie.lower()]["name"], "classe": class_id, "niveau": level},
        "etat": {"or": common["or"], "sac": bag, "tenue": gear, "chiffres": {k: round(figures[k], 6) for k in ("hp", "power", "armor", "speed")},
                 "apports": bodies[class_id]["apports"],
                 "usure": {"heures": game.hunt.worn.get(partie.ME, 0), "part": round(game.hunt.worn.get(partie.ME, 0) / fix["blocked_after_hours"], 4),
                           "prix": game.hunt.bill(partie.ME), "hors_usage": not game.hunt.fit(partie.ME)},
                 "repas": None},
        "corps": bodies,                                         # par classe : l'arme fait la classe
        "repas": {i: m["minutes"] * 60 for i, m in world.rules.meals.items()},
        "reparation": {"bloque": fix["blocked_after_hours"], "maximum": fix["worn_max_hours"], "minimum": fees["repair_fee_min_gold"], "par_niveau_et_heure": fix["gold_per_level_hour"]},
        "heure": common["heure"],
    }
