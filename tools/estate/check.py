"""Vérifie les données d'élevage, de nourriture et de domaines : python -m tools.estate.check"""
from collections import Counter
from itertools import combinations_with_replacement
import re
import sys

from .world import Refused, Rules

ELEMENTS = ("sap", "stone", "frost", "fire", "storm", "echo")


def varieties(family):
    """Toutes les robes possibles d'une famille : pures et mêlées."""
    return list(combinations_with_replacement([s["id"] for s in family["strains"]], 2))


def problems(rules):
    bad = []

    def ok(cond, text):
        if not cond:
            bad.append(text)

    b, m, e = rules.breeding["rules"], rules.mounts["rules"], rules.estate
    aptitudes = {a["id"] for a in b["aptitudes"]}
    fams = list(rules.families.values())
    for name, rows in (("familles", rules.mounts["records"]), ("empreintes", rules.breeding["marks"]), ("meubles", e["furniture"]), ("terrains", rules.raw["estate_plots"]["records"])):
        ok(max(Counter(r["id"] for r in rows).values()) == 1, name + " : identifiant en double")

    # Montures
    products = {r["id"] for r in rules.items.values()}
    for f in fams:
        fid = f["id"]
        c = rules.creatures.get(f["creature_id"])
        ok(c is not None and c["disposition"] in ("passive", "neutral"), fid + " : créature absente ou hostile")
        ok(f["role"] in ("mount", "companion") and (f["role"] == "mount") == (f["ride"] is not None), fid + " : rôle incohérent")
        ok(set(f["diet"]) <= set(rules.feeds) and f["diet"], fid + " : nourriture inconnue")
        ok(f["product"]["item_id"] in products and f["product"]["every_h"] > 0 and f["product"]["store_max"] >= 1, fid + " : produit invalide")
        ok(0 < f["tame"]["base"] <= .95 and f["growth_h"] > 0 and f["gestation_h"] > 0 and f["litters_max"] >= 1 and f["places"] >= 1, fid + " : durées ou chances invalides")
        s = f["strains"]
        ok(len(s) == m["strains"]["per_family"] and len({x["id"] for x in s}) == len(s) and len({x["name"] for x in s}) == len(s) and len({x["color"].lower() for x in s}) == len(s), fid + " : souches en double")
        ok(all(re.fullmatch(r"#[0-9a-f]{6}", x["color"]) for x in s), fid + " : couleur invalide")
        rare = {w["strain"] for w in m["strains"]["awakenings"]}
        ok(all((x["wild_weight"] == 0) == (i in rare) for i, x in enumerate(s, 1)), fid + " : une souche est introuvable")
        ok(sorted((x["branch"], x["tier"]) for x in f["forms"]) == [("a", 1), ("a", 2), ("b", 1), ("b", 2)], fid + " : évolutions incomplètes")
        for x in f["forms"]:
            ok(x["element"] in ELEMENTS and x["aptitude"] in aptitudes and x["bonus"] > 0, x["id"] + " : évolution invalide")
            ok(m["evolution"]["items"][x["tier"] - 1].format(element=x["element"]) in rules.items, x["id"] + " : objet d’évolution absent")
        ok(len({x["element"] for x in f["forms"]}) == 2, fid + " : les deux voies doivent différer")
    # Une souche éveillée doit pouvoir s'obtenir à partir de souches déjà accessibles.
    known = {i for i in range(1, m["strains"]["per_family"] + 1)} - {w["strain"] for w in m["strains"]["awakenings"]}
    for w in m["strains"]["awakenings"]:
        ok(set(w["needs"]) <= known and 0 < w["chance"] <= .5, "éveil %d inaccessible" % w["strain"])
        known.add(w["strain"])
    names = [x["name"] for f in fams for x in f["forms"]]
    ok(len(set(names)) == len(names), "nom d’évolution en double")
    for g in rules.gear.values():
        ok(g["id"] in rules.items and g["slot"] in m["gear"]["slots"] and set(g["effects"]) <= aptitudes, g["id"] + " : équipement invalide")
    # Rien ici ne doit rendre plus fort en combat.
    ok(not aptitudes & {"power", "hp", "armor", "damage"}, "une aptitude touche au combat")

    # Tout objet utile doit pouvoir s'obtenir.
    made = {r["output_item"] for r in rules.recipes.values()}
    for item_id in (*rules.feeds, *rules.meals, *rules.objects, *rules.lures, *rules.gear, m["evolution"]["revert_item"], m["strains"]["pollen_item"],
                    *(t.format(element=x) for t in m["evolution"]["items"] for x in ELEMENTS)):
        ok(item_id in rules.items, item_id + " : objet absent")
        ok(item_id in made or rules.items.get(item_id, {}).get("npc_reference_gold"), item_id + " : introuvable")

    # Nourriture
    cap = rules.food["rules"]["bonus_cap"]
    for r in rules.meals.values():
        ok(all(0 < v <= cap for v in r["effects"].values()) and set(r["effects"]) <= {"hp", "armor", "speed", "power"}, r["id"] + " : bonus hors limite")

    # Domaines
    for o in rules.offers.values():
        ok(o["price_gold"] >= 0, o["id"] + " : prix négatif")
        before = rules.offers.get(o.get("upgrade_from"))
        if "upgrade_from" in o:
            ok(before is not None and before["kind"] == o["kind"], o["id"] + " : agrandissement orphelin")
        if before:
            for key in ("places", "objects_max", "plinths", "members_max"):
                ok(o.get(key, 0) >= before.get(key, 0), o["id"] + " : agrandir ferait perdre " + key)
            after = {r["id"]: r for r in o.get("rooms", ())}
            for r in before.get("rooms", ()):
                n = after.get(r["id"])
                ok(n is not None and all(n[k] >= r[k] for k in ("width_m", "depth_m", "furniture_max")), o["id"] + " : agrandir casserait " + r["id"])
    for f in rules.furniture.values():
        ok(f["id"] in rules.items and rules.items[f["id"]]["category"] in ("housing", "quest"), f["id"] + " : meuble sans objet")
        ok(0 < f["w"] <= 5 and 0 < f["d"] <= 5, f["id"] + " : dimensions invalides")
    for p in rules.plots.values():
        o = rules.offers.get(p["offer"])
        ok(set(p) == {"id", "type", "offer", "zone_id", "width_m", "depth_m", "instanced"}, p["id"] + " : champs inattendus")
        ok(o is not None and o["kind"] == p["type"], p["id"] + " : offre inconnue")
        ok(p["zone_id"] in rules.zones and rules.zones[p["zone_id"]]["risk"] == "safe", p["id"] + " : un domaine se place en zone sûre")
        # Le terrain doit contenir la plus grande taille d'une même suite.
        while o:
            ok(all(r["width_m"] <= p["width_m"] and r["depth_m"] <= p["depth_m"] for r in o.get("rooms", ())), p["id"] + " : trop petit pour " + o["id"])
            o = next((x for x in rules.offers.values() if x.get("upgrade_from") == o["id"]), None)
    sold = {p["offer"] for p in rules.plots.values()}
    for o in rules.offers.values():
        ok(o["id"] in sold or "upgrade_from" in o, o["id"] + " : vendu nulle part")
    t = e["truce"]
    ok({z["risk"] for z in rules.zones.values()} <= set(t["zone_rules"]), "zone sans règle de combat entre joueurs")
    ok(t["zone_rules"]["safe"] == t["zone_rules"]["frontier_pve"] == "never" and t["default"] is False, "la protection doit être le choix par défaut")
    return bad


def main():
    try:
        rules = Rules.load()
        bad = problems(rules)
    except (Refused, KeyError, ValueError) as error:
        bad = ["données illisibles : %r" % error]
    if bad:
        print("\n".join("ERREUR : " + x for x in bad))
        return 1
    mounts = [f for f in rules.families.values() if f["role"] == "mount"]
    friends = [f for f in rules.families.values() if f["role"] == "companion"]
    print("OK : %d montures (%d espèces), %d compagnons (%d espèces), %d évolutions, %d repas, %d meubles, %d terrains." % (
        sum(len(varieties(f)) for f in mounts), len(mounts), sum(len(varieties(f)) for f in friends), len(friends), len(rules.forms), len(rules.meals), len(rules.furniture), len(rules.plots)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
