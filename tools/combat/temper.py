"""La trempe : jusqu'à cinq améliorations par arme ou armure, une par ville de titan.

Une pièce trempée est un objet à part entière, « phoenix_saber_t2 » : grand
livre, marché, coffres et troc la comptent sans rien apprendre de nouveau. Elle
n'est écrite nulle part dans items.json. Tout se déduit de la pièce d'origine et
de `temper` dans equipment.json : ici pour Python, dans native/combat/temper.h
pour le C++, qui lit les mêmes nombres.
"""
import re

MARK = re.compile(r"(.+)_t([1-9])")


def split(item_id):
    """(pièce d'origine, trempes). Zéro trempe pour tout ce qui n'en porte pas la marque."""
    found = MARK.fullmatch(item_id) if type(item_id) is str else None
    return (found[1], int(found[2])) if found else (item_id, 0)


def name(base_id, tier):
    return "%s_t%d" % (base_id, tier) if tier else base_id


def most(rules, item):
    """Trempes que cette pièce supporte : une question de rareté."""
    return rules["max_tier"].get(item["rarity"], 0)


def fee(rules, item_level, tier):
    """Or demandé pour passer au palier `tier`."""
    return rules["gold_per_level"][tier - 1] * item_level


def gain(rules, tier):
    return 1 + rules["per_tier"] * tier


def records(equipment, items):
    """Toutes les pièces trempées possibles : identifiant -> fiche d'objet.

    La valeur de référence monte de l'or versé aux maîtres, jamais plus : revendre
    une pièce au port rend toujours moins que sa trempe n'a coûté."""
    rules, out = equipment["temper"], {}
    for row in equipment["records"]:
        item = items.get(row["id"])
        paid = 0
        for tier in range(1, most(rules, item) + 1 if item else 0):
            paid += fee(rules, row["item_level"], tier)
            price = item["npc_reference_gold"]
            out[name(item["id"], tier)] = {**item, "id": name(item["id"], tier), "name": "%s, %d trempe%s" % (item["name"], tier, "s" * (tier > 1)),
                                           "npc_reference_gold": price and price + paid, "base": item["id"], "tier": tier, "tempered_gold": paid}
    return out
