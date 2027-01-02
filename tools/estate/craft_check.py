"""Vérifie l'artisanat : aucun tour d'échanges ne crée de matière ni d'or. Appelé par python -m tools.estate.check

La question posée à chaque objet est la même : en s'y prenant au mieux, que coûte-t-il
au moins ? `costs` cherche ce plancher à travers tout le jeu à la fois, marchand,
recettes, comptoirs, démontage et ouvrages de maître compris. Aucun marchand ne doit
racheter plus cher.
"""
from collections import Counter
import json

from ..combat import temper
from .world import DATA

MARGIN = 1.2                                       # un comptoir reçoit au moins un cinquième de plus que ce qu'il donne


def _price(rules, item_id):
    return rules.items[item_id]["npc_reference_gold"] or 0


def _value(rules, goods):
    return sum(_price(rules, i) * n for i, n in goods.items())


def ways(rules):
    """Toutes les façons de changer des objets et de l'or en d'autres objets : (ce que l'on donne, or, objet obtenu, quantité).

    Chaque façon est prise au mieux de ce qu'une personne peut faire : meilleur ouvrage, procédé perdu connu, maître le moins cher, forgeron accompagné."""
    c, shop, gear = rules.crafts, rules.economy["shop"], {e["id"]: e for e in rules.equipment["records"]}
    grades, law = c["work"]["grades"], rules.equipment["temper"]
    pieces = {t["component"] for t in c["temper"]["tiers"]}
    for i, item in rules.items.items():
        if item["npc_reference_gold"] and item["rarity"] in shop["rarities"] and item["category"] in shop["categories"]:
            yield {}, max(1, int(item["npc_reference_gold"] * min(shop["price_mult"], shop["specialty_mult"]) + .5)), i, 1
    for r in rules.recipes.values():
        out, asked = r["output_item"], {x["item_id"]: x["qty"] for x in r["inputs"]}
        made = r["output_qty"] + (c["lost"]["extra"] if out in pieces else 0)
        for g in grades:
            if g is grades[-1] and out in gear:
                yield asked, r["fee_gold"], temper.name(out, 1), made
            else:
                yield {k: n * (1 - g["back_pct"] / 100) for k, n in asked.items()}, r["fee_gold"], out, made
    for city in c["stalls"]["cities"].values():
        for row in (*city["offers"], *city["requests"]):
            for k, n in row["give"].items():
                yield row["ask"], 0, k, n
    least = min(r.get("fee_pct", 100) for r in c["stalls"]["ranks"]) / 100
    for i, e in gear.items():
        item = rules.items.get(i)
        for tier in range(1, temper.most(law, item) + 1 if item else 0):
            t = c["temper"]["tiers"][tier - 1]
            both = c["temper"]["together"]["fee_pct"] / 100 if tier == c["temper"]["together"]["tier"] else 1
            asked = {temper.name(i, tier - 1): 1, t["component"]: 1, "loose_thread": t["threads"]}
            if t["beats"]:
                asked[beat(rules, e["item_level"])] = t["beats"]
            yield asked, temper.fee(law, e["item_level"], tier) * least * both, temper.name(i, tier), 1
    for i in gear:
        if i in rules.items:
            for tier in range(temper.most(law, rules.items[i]) + 1):
                yield {temper.name(i, tier): 1}, 0, "loose_thread", threads(rules, i, tier)


def beat(rules, item_level):
    return next(b["item"] for b in rules.crafts["temper"]["beats"] if item_level <= b["item_level"])


def threads(rules, item_id, tier):
    c = rules.crafts
    return c["undo"]["threads"][rules.items[item_id]["rarity"]] + sum(t["threads"] for t in c["temper"]["tiers"][:tier]) * c["undo"]["tempered_back_pct"] // 100


def costs(rules):
    """Coût plancher de chaque objet, en or. Une matière brute coûte son prix de référence : le temps de la ramasser.

    Une matière que seul le butin donne compte pour rien, le vrai coût est donc toujours plus haut. Une arme que seul le butin donne ne se commande pas : infini."""
    rows, gear = list(ways(rules)), {e["id"] for e in rules.equipment["records"]}
    made = {r["output_item"] for r in rules.recipes.values()}
    best = {i: float("inf") if i in made or temper.split(i)[0] in gear else float(_price(rules, i)) for i in rules.items}
    moved = True
    while moved:                                   # chaque tour ne peut que baisser un coût : on s'arrête quand plus rien ne bouge
        moved = False
        for asked, gold, out, qty in rows:
            now = (sum(best[k] * n for k, n in asked.items()) + gold) / qty
            if now < best[out] - 1e-9:
                best[out], moved = now, True
    return best


def problems(rules):
    bad, c = [], rules.crafts

    def ok(cond, text):
        if not cond:
            bad.append(text)

    npcs = {r["id"]: r for r in json.loads((DATA / "npcs.json").read_text("utf-8"))["records"]}
    cities = {x["id"]: x for x in rules.estate["cities"]}
    recipes = {r["output_item"]: r for r in rules.recipes.values()}
    lives = lambda npc, city: npc in npcs and city in cities and npcs[npc]["zone_id"] in cities[city]["zone_ids"]
    loot_only = {i for i, item in rules.items.items() if not item["npc_reference_gold"] and i not in recipes}
    floor, back = costs(rules), rules.economy["supply"]["npc_buyback_max_fraction"]

    # Aucun marchand ne rachète plus cher que le coût le plus bas. Ce qui demande une matière de butin est borné par le butin.
    for i, item in rules.items.items():
        recipe = recipes.get(temper.split(i)[0])
        bounded = recipe is not None and any(x["item_id"] in loot_only for x in recipe["inputs"])
        ok(bounded or not item["npc_reference_gold"] or not item["tradable"] or item["npc_reference_gold"] * back <= floor[i] + 1e-9, i + " : se revend au port plus cher qu’il ne coûte")

    # La trempe
    t, law = c["temper"], rules.equipment["temper"]
    tiers = t["tiers"]
    ok([x["tier"] for x in tiers] == list(range(1, 1 + max(law["max_tier"].values()))) and len({x["city"] for x in tiers}) == len(tiers) == len({x["seam"] for x in tiers}), "trempe : un palier par ville, dans l’ordre")
    for x in tiers:
        made = recipes.get(x["component"])
        ok(lives(x["npc"], x["city"]), "trempe %d : son maître n’habite pas sa ville" % x["tier"])
        ok(made is not None and made["min_skill"] == x["tier"] and made["output_qty"] > c["lost"]["extra"], "trempe %d : sa pièce se fabrique au niveau de métier du même rang, et par plus d’une" % x["tier"])
    for name in ("threads", "beats"):
        ok([x[name] for x in tiers] == sorted(x[name] for x in tiers), "trempe : on demande toujours davantage (%s)" % name)
    ok(all(a["item_level"] < b["item_level"] for a, b in zip(t["beats"], t["beats"][1:])) and t["beats"][-1]["item_level"] >= max(e["item_level"] for e in rules.equipment["records"]), "battements : un pour chaque arme")
    ok(1 <= t["together"]["tier"] <= len(tiers) and 0 < t["together"]["fee_pct"] <= 100, "trempe à deux")

    # Les battements : un seul par victoire, en tête du butin, et seulement chez des boss.
    beats, seen = [b["item"] for b in t["beats"]], Counter()
    for table in rules.raw["loot_tables"]["records"]:
        for n, roll in enumerate(table["rolls"]):
            for e in roll["entries"]:
                if e["item_id"] in beats:
                    seen[e["item_id"]] += 1
                    ok(n == 0 and roll["chance"] == 1 and roll["entries"] == [e] and rules.creatures[table["creature_id"]]["disposition"] in ("boss", "raid"), table["id"] + " : un battement vient toujours, un seul, et d’un boss")
    ok(all(seen[b] >= 2 for b in beats), "battements : au moins deux boss pour chacun")
    ok(all(rules.items[b]["npc_reference_gold"] is None and b not in recipes for b in beats), "un battement ne s’achète pas au port et ne se fabrique pas")

    # Le démontage
    back_, order = c["undo"], ("common", "uncommon", "rare", "epic", "legendary")
    ok(list(back_["threads"]) == list(order) and list(back_["threads"].values()) == sorted(set(back_["threads"].values())) and 0 <= back_["tempered_back_pct"] < 100, "démontage : plus c’est rare, plus il y a de fil, et jamais tout ce qu’on y a mis")
    ok("loose_thread" not in recipes, "le fil décousu ne vient que d’une pièce défaite")

    # L'ouvrage soigné
    w = c["work"]
    trades = {r["profession"] for r in rules.recipes.values()}
    ok(set(w["signatures"]) == trades and set(w["cities"].values()) == trades | {"together"} and set(w["cities"]) == set(cities), "ouvrage : un geste par métier, une ville par métier")
    ok(len(w["form_by_skill"]) == max(r["min_skill"] for r in rules.recipes.values()) and w["form_by_skill"] == sorted(w["form_by_skill"]), "ouvrage : une forme à atteindre par niveau de recette")
    grades = w["grades"]
    for name in ("care", "back_pct", "practice"):
        ok([g[name] for g in grades] == sorted({g[name] for g in grades}) and grades[0][name] == 0, "ouvrage : chaque rang vaut mieux que le précédent (%s)" % name)
    ok(grades[-1]["back_pct"] <= 25, "ouvrage : rendre plus d’un quart des matières ferait s’effondrer leur prix")
    ok(set(w["restful"]) < {m["id"] for m in w["moods"]} and all(m["weight"] > 0 and min(m["form"], m["care"]) >= w["again"] for m in w["moods"]), "ouvrage : une humeur ne fait jamais reculer")
    ok(all(type(v) is int for m in (*w["moods"], *w["signatures"].values()) for v in (m["form"], m["care"])), "ouvrage : que des nombres entiers")
    ok(w["hold"] < w["hold_max"] and w["hold_at_skill"] == sorted(w["hold_at_skill"]) and w["bench"] in rules.furniture, "ouvrage : tenue et établi")
    ok(rules.rarities["tide"]["item_id"] in w["never_back"] and set(w["never_back"]) <= set(rules.items), "ouvrage : la nacre est comptée pour toute l’année, elle ne se rend pas")
    ok(1 <= w["per_day"] <= 12 and 1 <= w["batch_max"] <= 20, "ouvrage : un plaisir, pas une chaîne")

    # Les comptoirs
    s = c["stalls"]
    ok(set(s["cities"]) == set(cities), "un comptoir par ville")
    rows = [(city, x, kind) for city, v in s["cities"].items() for kind in ("offers", "requests") for x in v[kind]]
    ok(len({x["id"] for _, x, _ in rows}) == len(rows), "comptoir : identifiant en double")
    shop = rules.economy["shop"]
    for city, x, kind in rows:
        ok(all(i in rules.items and rules.items[i]["tradable"] and rules.items[i]["npc_reference_gold"] and type(n) is int and n > 0 for g in ("ask", "give") for i, n in x[g].items()) and not set(x["ask"]) & set(x["give"]), x["id"] + " : objet inconnu, lié ou sans prix")
        ok(_value(rules, x["ask"]) >= MARGIN * _value(rules, x["give"]), x["id"] + " : le comptoir donnerait trop")
        ok(all(floor[i] >= _price(rules, i) - 1e-9 for i in x["give"]), x["id"] + " : rendrait une matière moins chère que son prix")
        if kind == "requests":
            asked = [recipes.get(i) for i in x["ask"]]
            ok(all(asked), x["id"] + " : une ville demande ce qui se fabrique")
            ok(not any(rules.items[i]["rarity"] in shop["rarities"] and rules.items[i]["category"] in shop["categories"] for i in x["ask"]), x["id"] + " : l’estime s’achèterait au marchand")
            put = sum(floor[i] * n for i, n in x["ask"].items()) - sum(floor[i] * n for i, n in x["give"].items())
            ok(1 <= x["esteem"] <= put / 4, x["id"] + " : trop d’estime pour si peu")
    for city, v in s["cities"].items():
        ok(lives(v["npc"], city), city + " : qui tient ce comptoir ?")
        ok(len(v["offers"]) >= 2 * s["offers_per_day"] and len(v["requests"]) >= 2 * s["requests_per_day"], city + " : le lendemain ressemblerait à la veille")
    ok([r["esteem"] for r in s["ranks"]] == sorted({r["esteem"] for r in s["ranks"]}) and all(0 < r.get("fee_pct", 100) <= 100 for r in s["ranks"]), "estime : des rangs dans l’ordre")

    # Les commandes, les enseignes et les procédés perdus
    o, signs = c["orders"], c["signs"]
    ok(1 <= o["open_max"] <= 20 and 1 <= o["days"] <= 30 and 10 <= o["board_rows"] <= 100, "commandes : peu, pas pour toujours, et un tableau qui se lit")
    ok(0 < o["first_look_h"] <= 12 * o["days"], "commandes : la personne choisie a de l’avance, et les autres gardent au moins la moitié du temps")
    ok([r["people"] for r in signs["ranks"]] == sorted({r["people"] for r in signs["ranks"]}) and signs["ranks"][0]["people"] >= 3, "enseignes : des rangs dans l’ordre, et jamais pour deux complices")
    ok(len({r["name"] for r in signs["ranks"]}) == len(signs["ranks"]) and w["per_day"] + sum(r.get("works", 0) for r in signs["ranks"]) <= 12, "enseignes : des noms différents, et des journées qui restent courtes")
    ok(signs["customer_level"] > 1 and signs["min_skill"] > 1 and signs["board_max"] >= 1, "enseignes : un personnage créé à l’instant ne prouve rien, ni comme client ni comme artisan")
    lost = c["lost"]
    ok(sorted(p["tier"] for p in lost["records"]) == [x["tier"] for x in tiers], "un procédé perdu par trempe")
    for p in lost["records"]:
        ok(len(set(p["among"])) == len(p["among"]) >= 2 * lost["slots"] and all(rules.items.get(i, {}).get("npc_reference_gold") and rules.items[i]["tradable"] for i in p["among"]), p["id"] + " : des matières différentes, que l’on peut trouver")
        ok(p["fee_gold"] >= 5 * lost["slots"] * sum(_price(rules, i) for i in p["among"]) / len(p["among"]), p["id"] + " : l’apprendre ne doit pas coûter moins que le chercher")
    return bad
