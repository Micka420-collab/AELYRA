"""Vérifie les données d'élevage, de nourriture et de domaines : python -m tools.estate.check"""
from collections import Counter
from itertools import combinations_with_replacement
import re
import sys

from . import craft_check
from .housing import corners, overlap, way_in
from .voice import opened
from .world import Refused, Rules

ELEMENTS = ("sap", "stone", "frost", "fire", "storm", "echo")


FIXED_MAX = 16                                                                       # kFixed, dans native/interface/home.cpp


def _fixed(ok, door, where, room):
    """Ce que les murs tiennent reste dans la pièce, loin de la porte, et laisse de quoi entrer."""
    w, d, boxes = room["width_m"] / 2, room["depth_m"] / 2, []
    ok(len(room.get("fixed", ())) <= FIXED_MAX, where + " : trop de volumes fixes, l’écran refuserait toute la demeure")
    for row in room.get("fixed", ()):
        good = len(row) == 5 and type(row[0]) is str and re.match("(le|la|les) |l’", row[0]) and row[3] > 0 and row[4] > 0      # l'écran dit « Table touche la cheminée »
        ok(good, where + " : volume fixe illisible")
        if not good:
            continue
        boxes.append(corners(*row[1:], 0))
        ok(all(abs(x) <= w + .002 and abs(z) <= d + .002 for x, z in boxes[-1]), f"{where} : {row[0]} sort de la pièce")
        ok(not overlap(boxes[-1], corners(0, -d + door["clear_m"] / 2, door["width_m"], door["clear_m"], 0)), f"{where} : {row[0]} bouche la porte")
    ok(way_in(w, d, door, boxes), where + " : on n’y entre pas, même vide")


def varieties(family):
    """Toutes les robes possibles d'une famille : pures et mêlées."""
    return list(combinations_with_replacement([s["id"] for s in family["strains"]], 2))


def obtainable(rules):
    """Tout ce qu'une personne peut vraiment avoir : au port, sur une créature, en récompense, auprès d'un animal, d'une pièce défaite, puis de recette en recette."""
    shop, tide = rules.economy["shop"], rules.rarities["tide"]
    out = {i for i, r in rules.items.items() if r["npc_reference_gold"] and r["rarity"] in shop["rarities"] and r["category"] in shop["categories"]}
    out |= {e["item_id"] for t in rules.raw["loot_tables"]["records"] for roll in t["rolls"] for e in roll["entries"]}
    out |= {i for kind in ("quests", "missions") for r in rules.raw[kind]["records"] for i in r["reward_items"]}
    out |= {f["product"]["item_id"] for f in rules.families.values()} | {tide["item_id"], tide["story_item"]}
    if any(r["id"] in out for r in rules.equipment["records"]):
        out.add("loose_thread")
    left = list(rules.recipes.values())
    while True:
        ready = [r for r in left if all(i["item_id"] in out for i in r["inputs"])]
        if not ready:
            return out, [r["id"] for r in left]
        out |= {r["output_item"] for r in ready}
        left = [r for r in left if r not in ready]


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
    found, stuck = obtainable(rules)
    for recipe in stuck:
        ok(False, "%s : recette impossible, il manque %s" % (recipe, ", ".join(i["item_id"] for i in rules.recipes[recipe]["inputs"] if i["item_id"] not in found)))
    for item_id in (*rules.feeds, *rules.meals, *rules.objects, *rules.lures, *rules.gear, m["evolution"]["revert_item"], m["strains"]["pollen_item"],
                    "loose_thread", *(t["component"] for t in rules.crafts["temper"]["tiers"]), *(b["item"] for b in rules.crafts["temper"]["beats"]),
                    *(t.format(element=x) for t in m["evolution"]["items"] for x in ELEMENTS)):
        ok(item_id in rules.items, item_id + " : objet absent")
        ok(item_id in found, item_id + " : introuvable")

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
                # Un volume fixe de plus tomberait sur des meubles déjà posés.
                ok(n is not None and all(row in r.get("fixed", ()) for row in n.get("fixed", ())), o["id"] + " : agrandir poserait un volume fixe dans " + r["id"])
        for r in o.get("rooms", ()):
            _fixed(ok, e["door"], o["id"] + "/" + r["id"], r)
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
    cities = e["cities"]
    ok(len(cities) >= 5 and len({c["titan_id"] for c in cities}) == len(cities) == len({c["id"] for c in cities}), "il faut Oréa et quatre villes sur les titans en marche")
    zones = [z for c in cities for z in c["zone_ids"]]
    ok(len(set(zones)) == len(zones) and all(rules.zones.get(z, {}).get("risk") == "safe" for z in zones), "une ville est toujours une zone sûre")
    for c in cities:
        kinds = [rules.offers[p["offer"]]["kind"] for p in rules.plots.values() if p["zone_id"] in c["zone_ids"] and p["offer"] != "nook"]
        ok({"house", "guild_house", "guild_hq", "pen"} <= set(kinds), c["id"] + " : on doit pouvoir y loger, seul ou en guilde")
        ok(all(i in rules.items and rules.items[i]["rarity"] in rules.economy["shop"]["rarities"] and rules.items[i]["category"] in rules.economy["shop"]["categories"] for i in c["specialties"]), c["id"] + " : spécialité")
        shop = rules.economy["shop"]
        price = lambda i, mult: int(rules.items[i]["npc_reference_gold"] * mult + .5)
        ok(all(price(i, shop["specialty_mult"]) < price(i, shop["price_mult"]) for i in c["specialties"]), c["id"] + " : une spécialité doit être vraiment moins chère")
    ok(rules.economy["shop"]["specialty_mult"] > rules.economy["supply"]["npc_buyback_max_fraction"], "acheter une spécialité pour la revendre ne doit rien rapporter")
    # Troc, cours et prix du port : rien qui rapporte en tournant en rond, rien qu'une petite bande décide seule.
    b, c, swing, eco = rules.economy["barter"], rules.economy["course"], rules.economy["port_swing"], rules.economy
    ok(b["fee_bps"] >= eco["market_fee_bps"], "le troc ne doit pas coûter moins que le marché")
    ok(1 <= b["lines_max"] <= 20 and 0 < b["invite_min"] <= b["idle_min"] <= 60 and 1 <= b["board_max"] <= 20 and 1 <= b["board_days"] <= 30, "troc : bornes")
    ok(b["gift_days"] >= eco["market_hold"]["pair_days"] and 0 < b["gift_signal"] <= eco["market_hold"]["pair_free_gold"], "troc : un cadeau en objets se voit au moins comme un cadeau en or")
    ok(c["min_pairs"] >= 5 and c["min_sellers"] >= 3 and c["trend_pairs"] >= 3 and c["days"] > c["recent_days"] > 0 and c["keep"] >= 4 * c["min_pairs"], "cours : trop peu de personnes le décident")
    ok(0 < swing["rise_max"] <= .5 and 0 < swing["fall_max"] <= .5 and swing["recover_h"] >= 24 and swing["active_min"] >= 10, "prix du port : bornes")
    one = eco["supply"]["npc_buyback_daily_base_gold"] + 24 * eco["supply"]["npc_buyback_daily_per_level_gold"]
    ok(one / eco["supply"]["npc_buyback_max_fraction"] / (swing["person_worth"] * swing["active_min"]) <= .1, "prix du port : une seule personne le fait bouger")
    ok(e["extra_house_mult"][0] == 1 and e["extra_house_mult"] == sorted(e["extra_house_mult"]) and len(e["extra_house_mult"]) >= e["own_max"]["house"] == len(cities), "prix des maisons suivantes")
    sold = {p["offer"] for p in rules.plots.values()}
    for o in rules.offers.values():
        ok(o["id"] in sold or "upgrade_from" in o, o["id"] + " : vendu nulle part")
    rare_problems(rules, ok)
    keepsake_problems(rules, ok)
    t = e["truce"]
    ok({z["risk"] for z in rules.zones.values()} <= set(t["zone_rules"]), "zone sans règle de combat entre joueurs")
    ok(t["zone_rules"]["safe"] == t["zone_rules"]["frontier_pve"] == "never" and t["default"] is False, "la protection doit être le choix par défaut")
    ok(t["entry_protection_every_s"] >= 10 * t["entry_protection_s"] > 0 and t["entry_protection_calm_s"] > 0, "la protection d’arrivée doit rester rare")
    return bad + craft_check.problems(rules)


def rare_problems(rules, ok):
    """Nacre, apparences, montures uniques et voix."""
    r, tide = rules.rarities, rules.rarities["tide"]
    recipes, animals = {x["output_item"]: x for x in rules.recipes.values()}, set(rules.families)
    dropped = {(t["creature_id"], x["item_id"]) for t in rules.raw["loot_tables"]["records"] for roll in t["rolls"] for x in roll["entries"]}
    ok(len(rules.skins) == len(r["records"]) and len({s["name"] for s in r["records"]}) == len(r["records"]), "apparence en double")
    for s in rules.skins.values():
        src, item, sid = s["source"], rules.items.get(s["id"]), s["id"]
        ok(set(s) == {"id", "name", "families", "source", "look", "tradable"}, sid + " : une apparence ne porte aucune statistique")
        ok(item is not None and item["category"] == "mount_skin" and item["tradable"] is s["tradable"] and item["npc_reference_gold"] is None, sid + " : objet incohérent")
        ok(s["families"] == "all" or (s["families"] and set(s["families"]) <= animals), sid + " : espèce inconnue")
        ok(all(re.fullmatch(r"#[0-9a-f]{6}", s["look"][k]) for k in ("base", "edge", "glow")), sid + " : couleur invalide")
        source = {"craft": lambda: src["recipe"] in rules.recipes and recipes.get(sid, {}).get("id") == src["recipe"], "boss": lambda: (src["creature_id"], sid) in dropped,
                  "event": lambda: src["event_id"] in rules.events and 1 <= src["days"] <= rules.events[src["event_id"]]["end_day"] - rules.events[src["event_id"]]["start_day"] + 1,
                  "trail": lambda: rules.uniques.get(src["unique_id"], {}).get("skin_id") == sid}[src["kind"]]
        ok(source(), sid + " : introuvable en jeu")
        ok(src["kind"] not in ("event", "trail") or not s["tradable"], sid + " : un souvenir de participation ne se vend pas")
    ok(all(x[1] != tide["item_id"] for x in dropped) and tide["item_id"] not in recipes, "la nacre ne vient que des marées")
    ok(rules.items[tide["item_id"]]["npc_reference_gold"] is None, "aucun marchand ne vend de nacre")
    last = tide["first_day"] + tide["every_days"] * (tide["tides"] - 1)
    ok(last <= 365 < last + tide["every_days"], "la dernière marée doit clore l’année")
    ok(rules.zones[tide["zone_id"]]["risk"] == "opt_in_pvp" and 0 < tide["boat_share"] < 1, "il faut un chemin sans combat entre joueurs")
    ok(all(z in rules.zones for z in tide["boat_zone_ids"]) and any(rules.zones[z]["risk"] != "opt_in_pvp" for z in tide["boat_zone_ids"]), "la barque doit partir aussi d’un lieu sans combat entre joueurs")
    ok(not rules.items[tide["story_item"]]["tradable"], "les nacres de l’histoire restent liées")
    for u in rules.uniques.values():
        ok(u["family"] in animals and u["skin_id"] in rules.skins and 1 <= u["open_day"] <= 351, u["id"] + " : piste invalide")
        ok(all(z in rules.zones and rules.zones[z]["risk"] != "opt_in_pvp" for z in u["trail_zone_ids"]), u["id"] + " : une piste n’oblige pas au combat entre joueurs")
    for m in rules.story_mounts.values():
        ok(m["family"] in animals and set(m["coat"]) <= {s["id"] for s in rules.families[m["family"]]["strains"]}, m["id"] + " : monture invalide")
    v = rules.voice["rules"]
    ok(v["default_on"] is False and v["recording"] == "never" and v["opponents"] == "both_opt_in", "la voix demande un accord et ne s’enregistre pas")
    ok(all(0 < m["full_m"] < m["range_m"] <= 40 for m in v["modes"]) and all(0 < x <= 1 for x in v["zone_mult"].values()), "portée de voix invalide")
    ok({z["risk"] for z in rules.zones.values()} <= set(v["zone_mult"]) and "safe" not in v["shout_zones"], "zone sans règle de voix")
    ok(v["channels"] == ["near", "party", "guild"] and 1 <= v["near_min"] < v["speakers_max"] <= 12 and v["hysteresis"] >= 1 and 1 <= v["update_hz"] <= 20
       and 0 < v["wall_mult"] < 1 and v["wall_mult"] ** 4 <= v["faintest"] < v["wall_mult"] ** 2, "réglages du relais vocal")
    young = v["minors"]
    ok(type(young["open_from"]) is int and young["open_from"] >= 15 and (young["below"], young["unknown"]) == ("parent", "closed"),
       "la voix demande l’accord d’un parent avant quinze ans, et un âge inconnu la ferme")
    ok(not opened(v) and not opened(v, young["open_from"] - 1) and opened(v, young["open_from"]) == tuple(v["channels"]), "l’âge n’ouvre pas la voix comme prévu")

    e = rules.economy
    works, wild, shop = e["works"], e["wild"], e["shop"]
    ok([p["month"] for p in works["projects"]] == list(range(1, 13)) and len({p["id"] for p in works["projects"]}) == 12, "il faut un chantier par mois")
    for p in works["projects"]:
        ok(p["zone_id"] in rules.zones, p["id"] + " : lieu inconnu")
        least = works["goal_per_active_gold"] * p.get("goal_mult", 1) * works["active_min"]
        ok(least * works["small_max_share"] >= works["name_from_gold"], p["id"] + " : sur un petit serveur, personne ne pourrait y graver son nom")
    ok(0 < works["max_share"] <= works["small_max_share"] <= .2 and works["goal_per_active_gold"] > 0 and works["active_min"] > 0, "une personne seule ne doit pas payer un chantier")
    ok(wild["after_purse_mult"] == 0 and 0 < wild["after_kills_mult"] < 1, "chasser sans fin ne doit pas payer")
    ok(0 < e["repair"]["kill_s"] <= 600, "chasser doit user l’équipement")
    ok(shop["rarities"] == ["common"] and shop["price_mult"] > e["supply"]["npc_buyback_max_fraction"], "le marchand ne vend que l’ordinaire, plus cher qu’il ne rachète")

    b = e["bank"]
    t, keep, box = b["transfer"], b["custody"], b["coffers"]
    ok(t["fee_bps"] >= e["market_fee_bps"], "un envoi ne doit pas coûter moins qu’une vente")
    ok(0 < t["delay_h"] <= t["long_delay_h"] and t["pending_max"] > 0 and 1 <= t["days_per_week"] <= 7, "réglages des envois")
    for name in ("person", "guild"):
        rows = keep[name]
        ok(rows == sorted(rows, key=lambda r: (r["above_gold"], r["bps"])) and rows[0]["above_gold"] >= 2000 and all(0 < r["bps"] <= 300 for r in rows), "frais de garde %s : doux, et rien pour une réserve ordinaire" % name)
        prices = box[name + "_open_gold"]
        ok(prices[0] == 0 and prices == sorted(prices), "le premier coffre est offert (%s)" % name)
    sizes = [box["stacks"]] + [g["stacks"] for g in box["growth"]]
    ok(sizes == sorted(set(sizes)), "un coffre agrandi doit être plus grand")
    hold = e["market_hold"]
    prices = [hold["rarity_gold"][r] for r in ("common", "uncommon", "rare", "epic", "legendary", "mythic")]
    ok(prices == sorted(prices) and prices[0] > 0 and hold["reference_mult"] >= 2 and hold["delay_h"] >= t["delay_h"], "réglages des ventes très chères")
    ok(t["long_above_gold"] <= hold["pair_free_gold"] <= 2000 and hold["pair_days"] >= 7 and 1 <= hold["pair_first_sales"] <= 3, "réglages des ventes répétées entre deux personnes")
    ok(b["guild_two_keys"]["rank_age_h"] >= 24 and keep["guild_small_accounts"] >= 2, "protections du trésor de guilde")
    ok(b["guard"]["release_h"] >= 24 and b["guild_two_keys"]["above_gold_per_day"] > 0, "délais de protection de la banque")
    # Tomber et appeler à l'aide
    f, sky, risks = rules.falls["fall"], rules.falls["flare"], {z["risk"] for z in rules.zones.values()}
    ok(set(f["zones"]) == risks and f["zones"]["safe"] is None and f["zones"]["arena"] is None, "chute : chaque sorte de zone a sa règle, et l’on ne perd rien en ville ni dans l’arène")
    rows = {k: r for k, r in f["zones"].items() if r}
    ok(all(r["keep_h"] >= 24 and r["from_level"] >= 1 and type(r["others"]) is bool for r in rows.values()) and rows.get("frontier_pve", {}).get("others") is False, "chute : un baluchon attend au moins un jour, et en frontière lui seul le reprend")
    ok(f["untie_s"] >= 3 and f["calm_s"] >= 5 and f["linger_s"] >= 10 and 1 <= f["near_m"] <= 10 and 1 <= f["open_max"] <= 10 and 2 <= f["dungeon_breaths"] <= 10, "chute : durées ou limites invalides")
    ok(f["seal_item"] in rules.items and f["default_refuge"] in rules.zones and rules.zones[f["default_refuge"]]["risk"] == "safe", "chute : sceau ou refuge inconnu")
    ok("mythic" in f["returns_when_lost"], "une chose unique ne peut pas disparaître du monde")
    ok(all(r["risk_policy"] in ("protected", "carried_at_risk", "reissuable_quest_token") for r in rules.items.values()), "objet sans règle de chute connue")
    found = {x["item_id"] for t in rules.raw["loot_tables"]["records"] for r in t["rolls"] for x in r["entries"]}
    for i, row in sky["tubes"].items():
        ok(i in rules.items and i in found and row["seen"] in ("towns", "all") and type(row["carries"]) is bool, i + " : une fusée doit se trouver en jeu")
    ok(0 < sky["minutes"] <= sky["every_min"] and sky["come_every_min"] >= 10 and sky["answers_max"] >= 3 and sky["calm_s"] >= 5, "fusée : durées invalides")
    steps = [t["rescues"] for t in sky["thanks"]]
    ok(steps == sorted(set(steps)) and all(set(t) == {"rescues", "title"} for t in sky["thanks"]), "aider donne un titre, jamais un avantage")


def keepsake_problems(rules, ok):
    """Souvenirs exposés, livre d'or, encoches et façade : toute place cite un meuble ou une maison qui existe."""
    k, offers = rules.raw["keepsakes"], rules.offers
    fixed, count = {f["id"]: f["holds"] for f in k["fixture_kinds"]}, lambda n, low=1, high=50: type(n) is int and low <= n <= high
    unique = lambda rows, *keys: all(len({r[key] for r in rows}) == len(rows) for key in keys)
    ok({r["id"] for r in k["kinds"]} == {"dungeon", "boss", "unique", "trail", "family", "zone"} and unique(k["kinds"], "id", "name"), "souvenirs : une sorte sans source, ou une source sans sorte")
    for r in k["kinds"]:
        ok(set(r) == {"id", "name", "size", "group"}, r["id"] + " : un souvenir ne porte ni prix ni statistique")
        ok(r["size"] in ("small", "large") and r["group"] in ("trophy", "discovery"), r["id"] + " : taille ou famille inconnue")
    ok(unique(k["fixture_kinds"], "id", "name") and sorted(fixed.values()) == ["large", "map", "notches", "small"] and fixed.get("map") == "map", "souvenirs : places fixes")
    ok(k["map_proof"].partition(":")[0] not in {r["id"] for r in k["kinds"]}, "souvenirs : la carte n’est pas une preuve ordinaire")
    for item_id, row in k["supports"].items():
        ok(item_id in rules.furniture and not rules.furniture[item_id]["rug"], item_id + " : ce support n’est pas un meuble")
        ok(row["holds"] in ("small", "large") and count(row["places"], high=8), item_id + " : places invalides")
    homes = {o["id"]: o for o in offers.values() if o.get("rooms")}
    ok(set(k["fixtures"]) == set(homes), "souvenirs : chaque maison, et rien d’autre, a ses places fixes")
    for offer_id, rooms in k["fixtures"].items():
        ok(set(rooms) <= {r["id"] for r in homes.get(offer_id, {"rooms": ()})["rooms"]}, offer_id + " : places dans une pièce inconnue")
        ok(all(f in fixed and count(n) and (n == 1 or fixed[f] not in ("map", "notches")) for row in rooms.values() for f, n in row.items()), offer_id + " : place fixe invalide")
        here = [f for f in rooms.get("main", {}) if fixed.get(f) != "notches"]
        ok(here and "doorframe" in rooms["main"], offer_id + " : il faut de quoi exposer et graver dès la première pièce")
        ok(sum("map" in row for row in rooms.values()) <= 1, offer_id + " : une seule carte par maison")
        before = k["fixtures"].get(offers.get(offer_id, {}).get("upgrade_from"), {})
        ok(all(rooms.get(room, {}).get(f, 0) >= n for room, row in before.items() for f, n in row.items()), offer_id + " : agrandir ferait tomber un souvenir")
    zones = [z for r in k["regions"] for z in r["zone_ids"]]
    ok(sorted(zones) == sorted(rules.zones) and unique(k["regions"], "id", "name"), "souvenirs : chaque zone appartient à une région et une seule")
    book, cuts, grow, page = k["guestbook"], k["notches"], k["growth"], k["journal"]
    ok(len(book["signs"]) == 8 and unique(book["signs"], "id", "name", "text") and all(0 < len(s["name"]) <= 24 for s in book["signs"]), "livre d’or : huit signes distincts au nom court")
    ok(count(book["max"]) and count(cuts["per_home"]) and count(cuts["per_person"], high=cuts["per_home"]) and count(cuts["round_every"]), "livre d’or et encoches : tout doit rester borné")
    ok(len(grow["days"]) == 5 and grow["days"][0] == 0 and all(a < b for a, b in zip(grow["days"], grow["days"][1:])) and count(grow["lively_from"], high=min(book["max"], cuts["per_home"])), "façade : cinq étages, du premier soir au plus tard")
    ok({j["id"] for j in page["kinds"]} == {"settled", "room", "shown", "signed", "notch"}, "journal : sortes de souvenirs")
    ok(count(page["max"]) and page["max"] > 3 + max((sum(r["price_gold"] > 0 for r in o["rooms"]) for o in homes.values()), default=0), "journal : le premier soir et les pièces doivent toujours y tenir")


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
    print("OK : %d montures (%d espèces), %d compagnons (%d espèces), %d évolutions, %d repas, %d meubles, %d terrains, %d apparences, %d montures uniques." % (
        sum(len(varieties(f)) for f in mounts), len(mounts), sum(len(varieties(f)) for f in friends), len(friends), len(rules.forms), len(rules.meals), len(rules.furniture), len(rules.plots), len(rules.skins), len(rules.uniques)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
