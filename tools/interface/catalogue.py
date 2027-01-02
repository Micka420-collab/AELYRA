"""Ce que les écrans savent des objets, des lieux et des personnages, tiré de design/data sans rien inventer.

`facts` contient des lignes toutes prêtes, « Durée » et « 20 min » par exemple : le C++ ne connaît aucune règle d'objet.
`text` dit en une phrase ce que fait l'objet quand des lignes ne suffisent pas, `origin` où l'on trouve une matière, une source par ligne.
`made` nomme la recette qui en fabrique, `serves` ce que l'on fabrique avec lui : de quoi passer de n'importe quel écran à l'atelier.
"""
from collections import defaultdict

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
TRADES = {"forge": "forge", "woodwork": "menuiserie", "alchemy": "alchimie", "cooking": "cuisine"}
ILLS = {"rot": "la putréfaction", "burn": "la brûlure", "bleed": "le saignement", "fracture": "la fracture", "slow": "le ralentissement", "root": "l’entrave",
        "weaken": "l’affaiblissement", "vulnerable": "la vulnérabilité"}
BOONS = {"empower": "Prochaine technique", "haste": "Gestes", "speed": "Course"}
AMONG_PLAYERS = "Sans effet là où l’on se bat entre joueurs."
ORDINALS = ("", "première", "deuxième", "troisième", "quatrième", "cinquième")
# Ce qui se fabrique ou se trouve sans servir encore à rien dans les règles : la fiche le dit. Une ligne part d'ici le jour où l'objet reçoit son usage.
WAITING = {"sap_dagger": "Aucune classe ne la manie encore.", "repair_kit": "Elle n’a pas encore d’usage.", "glider_harness": "Il n’a pas encore d’usage."}


def percent(value):
    return f"+{round(value * 100)}\u202f%"


def share(value):
    return f"{round(value * 100)}\u202f%"


def hours(value):
    return f"{value // 24}\u00a0jours" if value % 24 == 0 else f"{value}\u00a0h"


def of(name):
    return ("d’" if name[0] in "AEIOUYÂÉÈÊÎÔÛ" else "de ") + name


def several(names, most=3, noun=""):
    """« A, B et C » ; au-delà de `most`, les premiers et combien d'autres."""
    names = list(names)
    if len(names) > most:
        names = [*names[:most - 1], f"{len(names) - most + 1} autres{noun}"]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " et " + names[-1]


def metres(value):
    return f"{value:g}".replace(".", ",")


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


def drinks(things):
    """Fioles, remèdes, gardes, objets de route et fusées : objet -> (lignes, phrase)."""
    rules, flares, out = read(DATA / "combat.json")["potion"], read(DATA / "falls.json")["flare"], {}
    for row in rules["belt"]:
        lines, last = [], 0
        for e in row["effects"]:
            kind = e["type"]
            if kind == "heal":
                lines.append(["Rend", f"{share(e['ratio'])} de vie"])
            elif kind == "regen":
                lines.append(["Rend", f"{share(e['ratio'])} de vie en {e['duration_s']}\u00a0s"])
            elif kind == "share":
                lines += [["Rend", f"{share(e['ratio'])} de vie"], [f"Et à un équipier, à {e['radius_m']}\u00a0m", "autant"], ["Sans personne à soigner", f"{share(e['alone'])} de vie"]]
            elif kind == "shield":
                lines.append(["Bouclier", f"{share(e['ratio'])} de ta vie"])
            elif kind == "revive":
                lines += [["Relève un équipier", f"à {share(e['ratio'])} de vie"], ["Portée", f"{e['range_m']}\u00a0m"]]
            elif kind == "cleanse":
                lines += [["Retire", ILLS[i]] for i in e["statuses"]] if "statuses" in e else [["Retire", "tous les maux"]]
            else:
                lines.append([BOONS[e["status"]], percent(e["value"])])
            if kind in ("shield", "status"):
                last = max(last, e["duration_s"])
        if last:
            lines.append(["Pendant", f"{last}\u00a0s"])
        once = rules["once"].get(row["id"], {})
        said = "Un remède par combat." if row["slot"] == "remedy" else "Une fiole par combat."
        if once.get("per") == "run":
            said = "Une seule par donjon, pour tout le groupe."
        elif once:
            said += " Celle-ci n’agit qu’une fois " + ("par jour." if once["every_h"] == 24 else f"toutes les {once['every_h']}\u00a0h.")
        out[row["id"]] = lines, f"{said} " + ("C’est la seule qui agit là où l’on se bat entre joueurs." if row["id"] == rules["item_id"] else AMONG_PLAYERS)
    wards = rules["wards"]
    for item_id in wards["items"]:                                       # « Garde-Sève » protège de la Sève
        out[item_id] = [[f"Dégâts {of(things[item_id]['name'].split('-', 1)[1])}", f"−{share(1 - wards['taken'])}"], ["Pendant", f"{wards['minutes']}\u00a0min"]], f"Une seule garde à la fois. {AMONG_PLAYERS}"
    lamp, ink, sand = (rules["travel"][k] for k in ("lamp_drops", "finder_ink", "way_back"))
    out["lamp_drops"] = [["Éclaire pendant", f"{lamp['minutes']}\u00a0min"]], ""
    out["finder_ink"] = [["Pendant", f"{ink['minutes']}\u00a0min"], ["Directions montrées", str(ink["sectors"])]], ""
    out["way_back"] = [["Sans bouger", f"{sand['channel_s']}\u00a0s"], ["Une fois", "par heure" if sand["every_h"] == 1 else f"toutes les {sand['every_h']}\u00a0h"]], "Te ramène au dernier refuge traversé. Jamais depuis un donjon, ni là où l’on se bat entre joueurs."
    for item_id, tube in flares["tubes"].items():
        out[item_id] = [["Reste au ciel", f"{flares['minutes']}\u00a0min"]], tube["text"]
    return out


def belongings():
    """Repas particuliers, mues, apparences, meubles et pièces légendaires : objet -> (lignes, phrase)."""
    mounts, looks, estate, keepsakes = (read(DATA / f"{n}.json") for n in ("mounts", "rarities", "estate", "keepsakes"))
    rules, families, out = mounts["rules"], {r["id"]: r["name"] for r in mounts["records"]}, {}
    for meal in read(DATA / "food.json")["meals"]:
        for key, said in (("hands", "Se pose à deux."), ("light", "Éclaire autour de toi."), ("again", "Rend le goût du dernier plat partagé.")):
            if meal.get(key):
                out[meal["id"]] = [], said
    for lure in read(DATA / "breeding.json")["lures"]:
        out[lure["id"]] = [], "Sert à apprivoiser un animal sauvage."
    change = rules["evolution"]
    for tier, (pattern, level) in enumerate(zip(change["items"], change["levels"]), 1):
        by = defaultdict(list)
        for family in mounts["records"]:
            for form in family["forms"]:
                if form["tier"] == tier:
                    by[form["element"]].append(family["name"])
        for element, names in by.items():
            out[pattern.format(element=element)] = [["Niveau de l’animal", str(level)], ["Confiance", str(change["trust"])]], f"{('Première', 'Seconde')[tier - 1]} mue de : {several(names, 9)}."
    out[change["revert_item"]] = [], "Ramène un animal à sa forme de naissance, sans lui ôter de niveau."
    strains = rules["strains"]
    out[strains["pollen_item"]] = [["Chances d’une robe nouvelle", f"×{strains['pollen_mult']}"]], "Pendant une saillie, pour les robes qui n’existent pas dans la nature."
    for skin in looks["records"]:
        out[skin["id"]] = [], skin["look"]["text"] + (" Va à toutes les montures." if skin["families"] == "all" else f" Va à : {several([families[f] for f in skin['families']], 9)}.")
    crafts, cities, holds = read(DATA / "crafts.json"), {c["id"]: c["name"] for c in estate["cities"]}, {"large": ("un grand trophée", "grands trophées"), "small": ("un petit trophée", "petits trophées")}
    for thing in estate["furniture"]:
        shelf = keepsakes["supports"].get(thing["id"])
        one, many = holds[shelf["holds"]] if shelf else ("", "")
        said = f"Expose {one if shelf['places'] == 1 else str(shelf['places']) + ' ' + many}." if shelf else "Posé chez toi, il donne un geste de plus aux ouvrages soignés de cette ville." if thing["id"] == crafts["work"]["bench"] else ""
        out[thing["id"]] = [["Au sol", f"{metres(thing['w'])} × {metres(thing['d'])}\u00a0m"]], said
    for piece in read(DATA / "equipment.json")["records"]:
        if "legendary_effect" in piece:
            out[piece["id"]] = [], piece["legendary_effect"]["text"]
    for step in crafts["temper"]["tiers"]:
        out[step["component"]] = [], f"Sert à la trempe « {step['name']} », à {cities[step['city']]}."
    steps, above = crafts["temper"], 0
    first = next(s["tier"] for s in steps["tiers"] if s["beats"])
    for beat in steps["beats"]:                                          # le dernier palier n'a pas de plafond
        span = f"{above + 1} à {beat['item_level']}" if beat is not steps["beats"][-1] else f"{above + 1} et plus"
        out[beat["item"]] = [], f"Se donne à partir de la {ORDINALS[first]} trempe, pour une pièce de niveau {span}."
        above = beat["item_level"]
    return out


def origins(things):
    """Matière -> où l'on en trouve, du plus sûr au plus rare. Les gardiens de donjon ne sont pas nommés : leur rencontre reste une surprise."""
    crafts, economy, tide = (read(DATA / f"{n}.json") for n in ("crafts", "economy", "rarities"))
    creatures, zones, tide, shop = table("creatures"), {k: v["name"] for k, v in table("zones").items()}, tide["tide"], economy["shop"]
    recipes, steps = table("recipes"), crafts["temper"]
    asked = {i["item_id"] for r in recipes.values() for i in r["inputs"]} | {t["component"] for t in steps["tiers"]} | {b["item"] for b in steps["beats"]} | {i for r in crafts["lost"]["records"] for i in r["among"]}
    asked |= {i for i, r in things.items() if r["category"] in ("resource", "material", "ingredient")}
    lairs = {s["creature_id"]: d["name"] for d in read(DATA / "dungeons.json")["records"] for e in d["encounters"] for s in e["spawn"]}
    wild, kept = defaultdict(lambda: defaultdict(float)), defaultdict(dict)      # matière -> créature ou repaire de gardien -> quantité attendue
    for loot in read(DATA / "loot_tables.json")["records"]:
        who = creatures[loot["creature_id"]]
        for roll in loot["rolls"]:
            weight = sum(e["weight"] for e in roll["entries"])
            for e in roll["entries"]:
                n = roll["chance"] * e["weight"] / weight * (e["min_qty"] + e["max_qty"]) / 2
                if who["disposition"] in ("boss", "raid"):
                    kept[e["item_id"]][lairs.get(who["id"], zones[who["zone_id"]])] = n
                else:
                    wild[e["item_id"]][who["id"]] += n
    nodes, herd = {n["id"]: n for n in read(DATA / "world" / "finds.json")["nodes"]}, defaultdict(list)
    for family in read(DATA / "mounts.json")["records"]:
        herd[family["product"]["item_id"]].append(family["name"])
    quests, out = table("quests"), {}
    gifts = {**{i: q["title"] for q in quests.values() for i in q["reward_items"]}, tide["story_item"]: quests[tide["story_quest_id"]]["title"]}
    for item_id in sorted(asked):
        said, item, most = [], things[item_id], max(wild[item_id].values(), default=0)
        # Les plus faciles d'abord, parmi celles qui en portent vraiment.
        prey = sorted(wild[item_id], key=lambda c: (4 * wild[item_id][c] < most, creatures[c]["level"], -wild[item_id][c], c))
        if prey:
            said.append("À chercher sur : " + several([f"{creatures[c]['name']} ({zones[creatures[c]['zone_id']]})" for c in prey], 3, " créatures") + ".")
        if item_id in nodes:
            said.append(f"À cueillir : {nodes[item_id]['name']} ({several([zones[z] for z in nodes[item_id]['zones']], 3, ' lieux')}).")
        if herd[item_id]:
            said.append(("Un animal en donne : " if len(herd[item_id]) == 1 else "Des animaux en donnent : ") + several(herd[item_id], 3) + ".")
        if kept[item_id] and not prey:
            said.append("Seuls des gardiens en portent : " + several(sorted(kept[item_id], key=lambda d: (-kept[item_id][d], d)), 3, " lieux") + ".")
        elif kept[item_id] and max(kept[item_id].values()) > most:
            said.append("Les gardiens de donjon en portent davantage.")
        if item["npc_reference_gold"] and item["rarity"] in shop["rarities"] and item["category"] in shop["categories"]:
            said.append("Se vend au port de chaque ville.")
        if item_id == tide["item_id"]:
            said.append(f"À décrocher aux grandes marées, tous les {tide['every_days']}\u00a0jours : {zones[tide['zone_id']]}.")
        if item_id == "loose_thread":
            said.append("Vient des pièces que l’on défait à l’atelier.")
        made = next((r for r in recipes.values() if r["output_item"] == item_id), None)
        if made:
            said.append(f"Se fabrique : {TRADES[made['profession']]}, niveau\u00a0{made['min_skill']}.")
        if not said and item_id in gifts:
            said.append(f"Se reçoit pendant une quête : {gifts[item_id]}.")
        if said:
            out[item_id] = "\n".join(said)
    return out


def plans(things):
    """Objet -> la recette qui en fabrique ; objet -> ce que l'on fabrique avec lui, du plus facile au plus difficile."""
    made, serves = {}, defaultdict(list)
    for r in sorted(table("recipes").values(), key=lambda r: (r["min_skill"], things[r["output_item"]]["name"], r["id"])):
        made.setdefault(r["output_item"], r["id"])
        for need in r["inputs"]:
            serves[need["item_id"]].append(r["output_item"])
    return made, serves


def build(maps=None):
    equipment, things = read(DATA / "equipment.json"), table("items")
    gear, law = {r["id"]: r for r in equipment["records"]}, equipment["temper"]
    known, meals = facts(), {r["id"] for r in read(DATA / "food.json")["meals"]}
    told, found = {**{i: ([], said) for i, said in WAITING.items()}, **belongings(), **drinks(things)}, origins(things)
    made, serves = plans(things)

    def row(r):
        base, tier = temper.split(r["id"])
        more, text = told.get(base, ([], ""))
        g, lines = gear.get(base, {}), [*known.get(r["id"], []), *more]
        if g and (most := temper.most(law, r)):
            lines = [["Trempe", f"{tier} sur {most}"], *([["Force", percent(temper.gain(law, tier) - 1)]] if tier else []), *lines]
        return {"id": r["id"], "name": r["name"], "category": r["category"], "rarity": r["rarity"], "min_level": r["min_level"], "stack": r["stack_limit"],
                "price": r["npc_reference_gold"], "tradable": r["tradable"], "at_risk": r["risk_policy"] == "carried_at_risk",
                "slot": g.get("slot", ""), "class": g.get("class_id") or "", "item_level": g.get("item_level", 0), "meal": r["id"] in meals, "facts": lines,
                **({"text": text} if text else {}), **({"origin": found[base]} if base in found else {}), **({"tempered_gold": r["tempered_gold"]} if tier else {}),
                **({"made": made[base]} if base in made else {}), **({"serves": serves[r["id"]]} if serves[r["id"]] else {})}

    # Les pièces trempées ne sont dans aucune table : elles se déduisent, et suivent toutes les autres.
    return {"items": [row(r) for r in [*things.values(), *temper.records(equipment, things).values()]],
            "zones": {k: v["name"] for k, v in table("zones").items()}, "npcs": {k: v["name"] for k, v in table("npcs").items()},
            "rarities": RARITIES, "categories": CATEGORIES, "classes": {r["id"]: r["name"] for r in read(DATA / "classes.json")["records"]}, "maps": maps or {}}
