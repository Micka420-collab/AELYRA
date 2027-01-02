"""Contrôle les tables d'évolution, d'expérience et de tenues : python -m tools.evolution.check

Ce contrôle relit ce qu'une personne croirait sur parole : que personne ne reste bloqué dans l'histoire,
qu'aucune tenue ne donne de puissance, que chaque récompense peut vraiment se gagner, et que chaque nombre
écrit dans une phrase est bien celui de la table.
"""
from colorsys import rgb_to_hsv
from math import radians, tan
import re
import sys

from ..story import check as story
from ..story import texts
from ..story.data import DATA, ROOT, StoryError, read
from ..story.engine import Story
from ..story.explore import Graph, week_of
from . import rules as R

SHOP = DATA / "paid_shop.json"             # la boutique payante, écrite ailleurs : comparée dès qu'elle est là
WORDS = {2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 8: "huit", 9: "neuf", 10: "dix", 11: "onze", 12: "douze", 13: "treize",
         15: "quinze", 18: "dix-huit", 20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante"}
GAINS = {"main", "side", "dungeon", "raid", "recited", "creature", "mission", "event", "crossing", "ruin", "recipe", "birth", "trail"}
BOUGHT = {"recipe", "work", "boat"}        # ce que l'or accélère ne prouve pas que l'on était là
SOON = 8                                   # semaine où une tenue sans date, que l'on peut commencer dès l'arrivée, s'annonce au plus tard

# Champs obligatoires, puis permis, de chaque sorte de ligne. Une puissance, un prix ou une chance n'y ont pas de place : ils sont refusés.
LINE = "id speaker text", "when"
PLATE = "id level titan_id name text zone place draws traits fits size_cm target_cm2 materials colors triangles rejected noticed", "pattern"
STAGE = "id from_level name text draws parts", ""
RANK = "id feats rarity name text stitch color inlay_percent light noticed", ""
FEAT = "id name hint rarity source unit title_id", ""
AGE = "id knots name text noticed", ""
PATCH = "id titan_id source sign main trim", ""
TITLE = "id name text hint rarity source", "living"
MOMENT = "id when seconds seen_within_m text sound", ""
PIECE = "id name kind place zones covers hides size_cm contact materials wear glow triangles shows use traits inspired_by rejected", ""
OUTFIT = "id name group rarity opens_week source pieces hint text noticed looks", "first_year_only button_place"
LOOK = "id name main trim", "glow sign print home hint when"
GAIN = "id points text", "again per_day per_week once gap"
EARNED, SEWN = ("kind ids count", ""), ("kind quest npc city gold items", "")
CONTACT = {"cloth": ("moves from to cape legs seat arms", ""), "hangs": ("moves swing_deg text", ""), "still": ("moves text", "")}      # une étoffe, ce qui pend, ce qui ne bouge pas

# Longueur maximale de ce qui s'affiche, fixée avec les écrans.
NAME, TITLE_NAME, SHORT, HINT, SAID = 32, 24, 84, 110, texts.MAX_LINE


def load():
    """Tables de l'histoire, et celles que l'évolution lit en plus."""
    raw = lambda name: read(DATA / f"{name}.json")
    data = story.load()
    data.update(evolution=raw("evolution"), experience=raw("experience"), outfits=raw("outfits"),
                recipes={r["id"] for r in raw("recipes")["records"]}, families={f["id"] for f in raw("mounts")["records"]},
                works=[w["id"] for w in raw("economy")["works"]["projects"]], trails={u["id"] for u in raw("rarities")["uniques"]},
                rarities=list(raw("equipment")["rarity_mult"]), heroes={c["id"]: c["name"] for c in raw("classes")["records"]}, cities={c["id"] for c in raw("estate")["cities"]},
                danger=read(ROOT / "design" / "vfx" / "style.json")["danger"]["teinte"], shop=raw("paid_shop") if SHOP.exists() else None)
    data["story"] = Graph(Story(data["quests"], data["scripts"]), data["choices"])
    return data


def mains(data):
    """Quêtes principales et niveau demandé, dans l'ordre de l'année : semaine, puis ordre d'écriture."""
    rows = [(s["opens_week"], n, q) for n, (q, s) in enumerate(data["scripts"].items()) if data["quests"][q]["mandatory"]]
    return [(q, data["quests"][q]["min_level"]) for _, _, q in sorted(rows)]


def lift_table(data):
    return [{"quest_id": q, "points": p} for q, p in R.lift(data["experience"], mains(data)).items()]


def facts(data):
    """Identifiants que peut prendre chaque sorte de fait, ou None pour un compte. Une sorte absente d'ici, le serveur ne la constate jamais."""
    e, dungeons = data["evolution"], set(data["fights"])
    raid = {d for d, row in data["fights"].items() if row["group_min"] > 1}
    return {"quest": set(data["scripts"]), "vote": set(data["choices"]), "ruin": set(data["ruins"]), "crossing": set(data["crossings"]), "mission": set(data["missions"]),
            "event": set(data["events"]), "recipe": data["recipes"], "birth": data["families"], "work": set(data["works"]), "trail": data["trails"], "boat": {"boat"},
            "dungeon": dungeons, "unbroken": dungeons, "first": dungeons, "alone": dungeons - raid, "recited": dungeons - raid, "six": raid,
            "outfit_lost": {o["id"] for o in data["outfits"]["records"]}, "feat": {f["id"] for f in e["feats"]}, "plate": {p["id"] for p in e["plates"]},
            "patch": {p["id"] for p in e["patches"]["records"]}, "knot": None, "holder": None, "champion": None, "fall": None}


# -- forme des lignes -----------------------------------------------------------
def shape(row, fields, where):
    must, may = (set(x.split()) for x in fields)
    if must - set(row) or set(row) - must - may:
        raise StoryError(f"{where} : champs inconnus {sorted(set(row) - must - may)}, manquants {sorted(must - set(row))}")


def shapes(data):
    e, o = data["evolution"], data["outfits"]
    for rows, fields in ((e["plates"], PLATE), (e["stages"], STAGE), (e["ranks"], RANK), (e["feats"], FEAT), (e["ages"], AGE), (e["patches"]["records"], PATCH), (e["titles"], TITLE),
                         (e["moments"], MOMENT), (o["pieces"], PIECE), (o["records"], OUTFIT), (data["experience"]["gains"], GAIN)):
        for row in rows:
            where = row.get("id", "ligne sans identifiant")
            shape(row, fields, where)
            for inner, of in ((row.get("noticed", ()), LINE), (row.get("looks", ()), LOOK)):
                for x in inner:
                    shape(x, of, where)
            if "source" in row:
                shape(row["source"], SEWN if row["source"].get("kind") == "sewn" else EARNED, where)
            if "contact" in row:
                shape(row["contact"], CONTACT.get(row["contact"].get("moves"), ("moves", "")), where)
        if len({row["id"] for row in rows}) != len(rows):
            raise StoryError(f'{rows[0]["id"]} et suivantes : identifiant en double')


# -- niveaux et points ----------------------------------------------------------
def levels(data, ok):
    x, quests = data["experience"], data["quests"]
    r, gains, cap = x["rules"], {g["id"]: g for g in x["gains"]}, x["rules"]["cap_level"]
    ok(r["square"] > 0 and r["never_lost"] is True, "expérience : la courbe monte, et rien ne se perd")
    ok(set(gains) == GAINS, f"expérience : gains inconnus ou manquants {sorted(set(gains) ^ GAINS)}")
    for g in gains.values():
        limits = [k for k in ("per_day", "per_week") if g.get(k)]
        ok(type(g["points"]) is int and g["points"] > 0, f'{g["id"]} : points')
        ok(not g.get("again") or len(limits) == 1 and g["again"] <= g["points"], f'{g["id"]} : ce qui se répète a une limite, et ne rapporte jamais plus que la première fois')
        ok("once" not in g or g["once"] == "week" and "per_week" in g, f'{g["id"]} : une limite par identifiant va avec une limite par semaine')
    ok({g["id"] for g in gains.values() if g.get("gap")} == {"dungeon", "raid", "creature"}, "expérience : trois gains s'éteignent quand on dépasse l'adversaire")
    ok(x["lift"] == lift_table(data), "expérience : la table lift n'est plus à jour, lancer python -m tools.evolution.render")

    # Personne ne reste bloqué : la première quête principale non faite est toujours jouable.
    order, given = mains(data), {row["quest_id"]: row["points"] for row in x["lift"]}
    place = {q: n for n, (q, _) in enumerate(order)}
    points = 0
    for n, (q, level) in enumerate(order):
        ok(all(place.get(need, n) < n for need in quests[q]["requires"]), f"{q} : demande une quête qui vient après, ou qui n'est pas principale")
        ok(level <= R.level_of(x, points), f"{q} : demande le niveau {level}, l'histoire n'a porté qu'au niveau {R.level_of(x, points)}")
        points = max(points, given.get(q, 0))
    skipped = set(r["lift_exceptions"])
    ok(skipped <= set(quests), "expérience : exception inconnue")
    for q, script in data["scripts"].items():
        if quests[q]["mandatory"]:
            continue
        held = R.level_of(x, max(given.get(m, 0) for m, _ in order if data["scripts"][m]["opens_week"] <= script["opens_week"]))
        ok((quests[q]["min_level"] > held) == (q in skipped), f'{q} : demande le niveau {quests[q]["min_level"]}, l\'histoire porte au niveau {held} cette semaine-là')
    ok(max(row["min_level"] for row in quests.values()) <= cap, "Une quête demande plus que le dernier niveau")
    wild = [c["level"] for c in data["creatures"].values() if c["disposition"] in ("hostile", "neutral")]
    for level in range(1, cap + 1):
        ok(sum(not R.too_easy(x, level, against) for against in wild) >= 3, f"niveau {level} : moins de trois créatures sauvages rapportent encore")


# -- ce qui se voit sur le corps ------------------------------------------------
def hue_gap(a, b):
    a, b = (rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[0] * 360 for c in (a, b))
    return min(abs(a - b), 360 - abs(a - b))


def body(data, ok):
    e, x = data["evolution"], data["experience"]["rules"]
    r, plates, titans = e["rules"], e["plates"], data["titans"]
    ok([p["level"] for p in plates] == sorted({p["level"] for p in plates}) and plates[-1]["level"] == x["cap_level"], "plaques : une par niveau, dans l'ordre, la dernière au dernier niveau")
    ok(sorted(p["titan_id"] or "" for p in plates) == ["", *sorted(titans)] and plates[-1]["titan_id"] is None, "plaques : une par Titan, puis la sienne")
    ok([p["id"] for p in plates if p.get("pattern")] == [plates[-1]["id"]] and plates[-1]["pattern"]["bits"] >= 24, "plaques : seule la dernière a un dessin unique, assez long pour que personne n'ait le même")
    for p in plates:
        said = [t["word"] for t in titans.values() for _ in range(p["text"].casefold().count(t["word"]))]
        ok(said == ([titans[p["titan_id"]]["word"]] if p["titan_id"] else []), f'{p["id"]} : sa phrase dit le mot de son Titan, une fois, et aucun autre')
    zones = [p["zone"] for p in plates]
    ok(len(set(zones)) == len(zones), "plaques : deux au même endroit du corps")
    ok(r["model"]["bodies"] == data["outfits"]["rules"]["model"]["bodies"] == list(data["heroes"]), "plaques et tenues : à tailler sur les cinq héros que l'on joue, et sur personne d'autre")
    ok(sum(p["triangles"] for p in plates) <= r["model"]["triangles_max"], "plaques : trop de triangles")
    see = r["readable"]
    per_m = see["screen_px"] * 16 / 9 / (2 * see["at_m"] * tan(radians(see["horizontal_fov"] / 2)))
    for p in plates:
        ok(max(p["target_cm2"].values()) / 1e4 * per_m ** 2 >= see["smallest_px2"], f'{p["id"]} : invisible à {see["at_m"]} m')
    ok(r["growth"][0]["from"] == 0 and r["growth"][-1]["from"] == r["growth"][-1]["scale"] == 1 and [g["from"] for g in r["growth"]] == sorted(g["from"] for g in r["growth"]), "plaques : étapes de la pousse")
    ok(r["combat_power"] == "none" and r["real_money"] == r["luck"] == r["lost_on_death"] == "never" and r["tradable"] is False, "évolution : ni puissance, ni argent, ni hasard, ni perte")
    ok({k for k in ("name", "level", "rank", "tier")} == set(r["always_seen"]) and not set(r["always_seen"]) & set(r["may_hide"]), "évolution : ce qui se voit toujours ne se cache pas")

    rows, seen = e["stages"], e["ranks"]
    ok(rows[0]["from_level"] == 1 and [s["from_level"] for s in rows] == sorted({s["from_level"] for s in rows}) and rows[-1]["from_level"] <= x["cap_level"], "linge : trois âges, dans l'ordre")
    ok(len({frozenset(s["parts"]) for s in rows}) == 1, "linge : les trois âges parlent des mêmes parties du corps")
    ok(seen[0]["feats"] == 0 and [k["feats"] for k in seen] == sorted({k["feats"] for k in seen}) and seen[-1]["feats"] == len(e["feats"]), "fil : du premier au dernier exploit")
    ok([data["rarities"].index(k["rarity"]) for k in seen] == list(range(len(seen))), "fil : un rang par rareté, dans l'ordre de la grille")
    ok(len({k["stitch"] for k in seen}) == len(seen) and [k["inlay_percent"] for k in seen] == sorted({k["inlay_percent"] for k in seen}), "fil : chaque rang a son point, et remplit plus que le précédent")
    for k in seen:
        light = k["light"]
        ok(light is None or hue_gap(k["color"], data["danger"]) >= e["light"]["danger_hue_gap"], f'{k["id"]} : sa lumière ressemble à un danger')
        ok(light is None or light["kind"] == "still" or light["kind"] == "running" and light["lasts_s"] < light["every_s"] / 2, f'{k["id"]} : une lueur passe, elle ne clignote pas')
    ok(e["light"]["ground_shape"] == "never" and e["light"]["in_combat"] == e["light"]["reduced_effects"] == "still", "fil : rien au sol, rien qui bouge en combat")


def seniority(data, ok):
    e = data["evolution"]
    k, c, ages = e["knots"], e["champion"], e["ages"]
    ok(1 <= k["days_needed"] <= k["tide_days"] == c["tide_days"], "nœuds : une marée dure pareil pour le nœud et pour « Pleine mer »")
    ok(ages[0]["knots"] == 0 and [a["knots"] for a in ages] == sorted({a["knots"] for a in ages}), "ancienneté : dans l'ordre")
    ok(365 // k["tide_days"] in {a["knots"] for a in ages}, "ancienneté : une année entière a son nom")
    ok(set(e["rules"]["finished"]) <= set(facts(data)) and not set(e["rules"]["finished"]) & BOUGHT, "nœuds : ce que l'or accélère ne compte pas")
    titles = {t["id"]: t for t in e["titles"]}
    ok(titles.get(c["title_id"], {}).get("source", {}).get("kind") == "holder" and titles.get(c["past_title_id"], {}).get("source", {}).get("kind") == "champion", "« Pleine mer » : ses deux titres")
    ok([t["id"] for t in e["titles"] if t.get("living")] == [c["title_id"]], "titres : un seul passe de main en main")
    ok(c["steps"]["only_in"] == "safe" and c["steps"]["in_combat"] == "off", "« Pleine mer » : hors des villes, une trace dirait où l'on se cache")
    signs, spots = {s["id"] for s in data["outfits"]["signs"]}, {}
    ok(sorted(p["titan_id"] for p in e["patches"]["records"]) == sorted(data["titans"]), "pièces : une par Titan")
    done = {step["zone_id"] for s in data["scripts"].values() for step in s["steps"][-1:]} | {m["zone_id"] for m in data["missions"].values()} | {r["zone_id"] for r in data["ruins"].values()}
    for p in e["patches"]["records"]:
        ok(p["sign"] in signs, f'{p["id"]} : signe inconnu')
        if p["source"]["kind"] == "city":
            ok(set(p["source"]["ids"]) <= set(data["zones"]) and p["source"]["count"] == 1, f'{p["id"]} : quartier inconnu')
            ok(done & set(p["source"]["ids"]), f'{p["id"]} : rien ne se termine dans cette ville')
        for zone in p["source"]["ids"] if p["source"]["kind"] == "city" else ():
            ok(spots.setdefault(zone, p["id"]) == p["id"], f"{zone} : dans deux villes")


# -- tenues ---------------------------------------------------------------------
def outfits(data, ok):
    o, e = data["outfits"], data["evolution"]
    r, pieces, model = o["rules"], {p["id"]: p for p in o["pieces"]}, o["rules"]["model"]
    zones, signs, prints = {p["zone"] for p in e["plates"]}, {s["id"] for s in o["signs"]}, {p["id"]: p.get("outcome") for p in o["prints"]}
    ok(r["combat_power"] == "none" and r["real_money"] == r["luck"] == "never" and r["tradable"] is False and r["shop"] == "separate", "tenues : ni puissance, ni argent, ni hasard, ni échange")
    ok(r["lost"] == "worn_only" and r["mend"]["npc"] in data["npcs"] and r["mend"]["city"] in data["cities"], "tenues : perte et couture")
    ok({k["dungeon_id"] for k in o["keepsakes"]} == set(e["rules"]["groups"]["eleven"]) and len(o["keepsakes"]) == len(e["rules"]["groups"]["eleven"]), "souvenirs : un par donjon qui se fait sans aide")
    ok(sorted(v for v in prints.values() if v) == sorted(data["story"].choice_of), "motifs : un par issue, et une issue par motif")
    for p in pieces.values():
        kind = p["kind"]
        ok(kind in ("rigid", "cloth") and p["triangles"] <= model["triangles"].get(kind, 0), f'{p["id"]} : trop de triangles')
        ok(p["zones"] and set(p["zones"]) <= set(model["zones"]) and set(p["materials"]) <= set(model["materials"]) and p["wear"] in model["wear"], f'{p["id"]} : endroit, matière ou usure inconnus')
        ok(p["size_cm"]["depth"] <= model["depth_max_cm"], f'{p["id"]} : dépasse trop du corps')
        ok(set(p["hides"]) <= zones, f'{p["id"]} : cache une plaque inconnue')
        ok(p["shows"] in (None, "print", "bands", "sign", "keepsakes"), f'{p["id"]} : montre quoi ?')
    used = set()
    for row in o["records"]:
        name, worn, source = row["id"], [pieces.get(p) for p in row["pieces"]], row["source"]
        ok(None not in worn, f"{name} : pièce inconnue")
        worn = [p for p in worn if p]
        used |= {p["id"] for p in worn}
        spots = [z for p in worn for z in p["zones"]]
        ok(1 <= len(worn) <= model["pieces_max"] and sum(p["kind"] == "cloth" for p in worn) <= model["cloth_max"], f"{name} : trop de pièces, ou deux étoffes")
        ok(len(set(spots)) == len(spots), f"{name} : deux pièces au même endroit")
        ok(sum(p["triangles"] for p in worn) <= model["triangles"]["outfit"], f"{name} : trop de triangles")
        ok(len(zones - {z for p in worn for z in p["hides"]}) >= e["rules"]["visible_with_any_outfit"], f"{name} : on ne voit plus assez de plaques")
        ok(row["rarity"] in r["mend"]["gold"] and row["rarity"] in r["mend"]["days"] and row["group"] in r["groups"], f"{name} : rareté sans prix de couture, ou groupe inconnu")
        shows, lit = {p["shows"] for p in worn}, any(p["glow"] for p in worn)
        ok(len({x["id"] for x in row["looks"]}) == len(row["looks"]) >= 1, f"{name} : allures absentes ou en double")
        for look in row["looks"]:
            at = f'{name}.{look["id"]}'
            ok((look.get("glow") is not None) == lit, f"{at} : lumière sans pièce qui éclaire, ou l'inverse")
            ok((look.get("sign") is not None) == ("sign" in shows) and look.get("sign") in signs | {None}, f"{at} : signe")
            ok(look.get("print") is None or look["print"] == "bands" and "bands" in shows or look["print"] in prints and "print" in shows, f"{at} : motif inconnu, ou que rien ne porte")
            ok(look.get("home") in data["cities"] | {None}, f"{at} : ville inconnue")
            if look.get("print") in prints and prints[look["print"]]:
                ok((look.get("when") or {}).get("outcome") == [prints[look["print"]]], f"{at} : le motif raconte une autre issue")
        chosen(data, ok, row)
        if source["kind"] == "sewn":
            ok(source["quest"] in data["scripts"] and source["npc"] in data["npcs"] and source["city"] in data["cities"] and source["gold"] > 0, f"{name} : couture")
            ok(all(i["item_id"] in data["items"] and i["qty"] > 0 for i in source["items"]) and source["items"], f"{name} : matière inconnue")
    ok(used == set(pieces), f"pièces jamais portées : {sorted(set(pieces) - used)}")
    pairs = [(x["main"], x["trim"]) for row in o["records"] for x in row["looks"]]
    ok(len(set(pairs)) == len(pairs), "deux allures ont les mêmes couleurs")
    ok(r["button"]["quest"] in data["scripts"], "bouton : quête inconnue")


def contact(data, ok):
    """Rien ne traverse rien. Ce que des chiffres peuvent promettre avant la modélisation ; le reste se mesure sur le corps qui bouge."""
    o = data["outfits"]
    c, pieces = o["rules"]["contact"], o["pieces"]
    marks, names = {b["id"]: b["cm"] for b in c["body"]}, {b["id"]: b["name"] for b in c["body"]}
    ok(len(marks) == len(c["body"]) and list(marks.values()) == sorted(set(marks.values()), reverse=True) and 0 < min(marks.values()) and max(marks.values()) < c["height_cm"], "contact : repères du corps, de haut en bas")
    ok(c["crossed_max_mm"] == 0 and min(c["gap_mm"].values()) > 0, "contact : ce qui traverse d'un millimètre est déjà un défaut")
    ok(len({m["id"] for m in c["moves"]}) == len(c["moves"]) and {"run", "sit", "ride", "strike"} <= {m["id"] for m in c["moves"]}, "contact : gestes à essayer")
    ok({"corps", "sol", "monture"} <= set(c["touches"]) and c["over"][0] == "corps" and len(set(c["over"])) == len(c["over"]), "contact : ce que touche une étoffe, et qui passe par-dessus qui")
    for p in pieces:
        k = p["contact"]
        ok(k["moves"] in CONTACT and (k["moves"] == "cloth") == (p["kind"] == "cloth"), f'{p["id"]} : une étoffe flotte, une pièce rigide non')
        if k["moves"] == "hangs":
            ok(0 < k["swing_deg"] <= c["swing_max_deg"], f'{p["id"]} : balance trop loin')
        elif k["moves"] == "cloth":
            hem = marks.get(k["from"], 0) - p["size_cm"]["height"]
            ok(abs(hem - marks.get(k["to"], hem + c["height_cm"])) <= c["tolerance_cm"], f'{p["id"]} : sa longueur mène à {hem} cm du sol, pas au repère « {names.get(k["to"], k["to"])} »')
            ok(hem >= c["hem_min_cm"], f'{p["id"]} : traîne par terre')
            ok(k["cape"] in ("replaces", "sewn"), f'{p["id"]} : flotte par-dessus la cape de l\'école')
            ok(k["cape"] == "sewn" or "shoulder_l" in p["zones"] or "back" in p["zones"], f'{p["id"]} : prend la place de la cape sans couvrir ni le dos ni l\'épaule')


def chosen(data, ok, row):
    """Chaque histoire possible ouvre exactement une allure, et quelqu'un a quelque chose à dire de chacune."""
    whens, source, graph = [x.get("when") for x in row["looks"]], row["source"], data["story"]
    said = [n.get("when") for n in row["noticed"]]
    ok(all(None in said or any(set(v) <= set((s or {}).get(k, ())) for s in said for k, v in (w or {}).items()) for w in whens) and said, f'{row["id"]} : une allure dont personne ne parle')
    if whens == [None]:
        return
    if source["kind"] == "vote":
        options = [o["id"] for c in source["ids"] for o in data["choices"][c]["outcomes"]]
        ok(sorted(v for w in whens for v in (w or {}).get("outcome", ())) == sorted(options), f'{row["id"]} : il faut une allure par issue du vote')
        return
    flags = [f for w in whens for f in (w or {}).get("flag", ())]
    ok(len(flags) == len(whens) == len(set(flags)) and all(set(w or ()) == {"flag"} for w in whens), f'{row["id"]} : une allure par choix, et un choix par allure')
    for quest in source["ids"]:
        steps = {graph.axis_of.get(f) for f in flags if graph.axis_of.get(f, ("",))[0] == quest}
        ok(len(steps) == 1, f'{row["id"]} : ses allures ne suivent pas un choix de {quest}')
        for marks in (graph.decisions[step] for step in steps if step):
            ok(all(len(set(flags) & m) == 1 for m in marks), f'{row["id"]} : quelqu\'un finit {quest} sans aucune allure')


# -- ce qui se gagne ------------------------------------------------------------
def sources(data, ok):
    """Chaque source existe, peut être remplie en une année, et ne s'annonce jamais après avoir été gagnée."""
    e, known, groups = data["evolution"], facts(data), data["evolution"]["rules"]["groups"]
    scripts, days = data["scripts"], {k: v["end_day"] - v["start_day"] + 1 for k, v in data["events"].items()}
    ok(set(groups["eleven"]) == {d for d, row in data["fights"].items() if row["group_min"] == 1}, "groupe « eleven » : les donjons où l'on peut entrer seul")
    raid = [row for row in data["fights"].values() if row["group_min"] > 1]
    ok(all(row["group_min"] <= e["rules"]["raid_small_group"] < row["group_max"] for row in raid), "raid : le petit nombre doit rester possible, et petit")
    ok({f["title_id"] for f in e["feats"]} <= {t["id"] for t in e["titles"]}, "exploits : titre inconnu")
    for f in e["feats"]:
        ok(any(t["id"] == f["title_id"] and t["source"] == {"kind": "feat", "ids": [f["id"]], "count": 1} for t in e["titles"]), f'{f["id"]} : son titre se gagne autrement')
        ok(f["source"]["kind"] not in BOUGHT, f'{f["id"]} : un exploit ne s\'achète pas')
    first = {"quest": lambda i: scripts[i]["opens_week"], "vote": lambda i: week_of(data["events"][data["choices"][i]["event_id"]]["start_day"]), "event": lambda i: week_of(data["events"][i]["start_day"])}
    first |= dict.fromkeys(("dungeon", "alone", "unbroken", "six", "recited", "first"), lambda i: data["dungeons"][i]["opens_week"])
    for row in (*e["feats"], *e["titles"], *e["patches"]["records"], *data["outfits"]["records"]):
        name, source, late = row["id"], row["source"], f'{row["id"]} : s\'annonce après avoir pu être gagnée'
        if source["kind"] == "sewn":
            ok(row["opens_week"] <= scripts.get(source["quest"], row)["opens_week"], late)
        if source["kind"] in ("sewn", "city"):
            continue
        ok(source["kind"] in known and type(source["count"]) is int and source["count"] >= 1, f"{name} : le serveur ne constate jamais « {source['kind']} »")
        domain = known.get(source["kind"])
        if domain is None:
            continue
        ids = domain if source["ids"] == "all" else set(groups.get(source["ids"], ()) if type(source["ids"]) is str else source["ids"])
        ok(ids and ids <= domain, f"{name} : source inconnue {sorted(ids - domain)}")
        ids &= domain
        most = sum(days[i] for i in ids) if source["kind"] == "event" else len(ids)
        if source["kind"] == "mission":            # certaines ne s'ouvrent qu'après telle issue : on ne compte que celles de tout le monde
            most = sum(data["missions"][i]["when"] is None for i in ids)
        if source["kind"] == "quest":              # des quêtes exclusives : une seule par personne, et une pour chacune
            whens = [scripts[i]["when"] for i in sorted(ids)]
            alone = whens == [None]
            ok(alone or None not in whens and len({(scripts[i]["opens_week"], *scripts[i]["when"]) for i in ids}) == 1, f"{name} : quêtes que tout le monde ne peut pas faire")
            keys = {k for w in whens if w for k in w}
            shared = {q for q, s in scripts.items() if s["when"] and set(s["when"]) == keys and s["opens_week"] == scripts[sorted(ids)[0]]["opens_week"]} if ids else set()
            ok(alone or ids == shared or row in e["titles"], f"{name} : une voie ou un camp n'y a pas droit")
            most = 1
        ok(source["count"] <= most, f"{name} : demande {source['count']}, l'année n'en offre que {most}")
        if "opens_week" in row and ids:
            weeks = sorted(first[source["kind"]](i) for i in ids) if source["kind"] in first else [SOON]
            ok(row["opens_week"] <= weeks[0 if source["kind"] in ("quest", "event") else min(source["count"], len(weeks)) - 1], late)


# -- textes ---------------------------------------------------------------------
def shown(data):
    """Chaque phrase de ces tables : clé, texte, longueur maximale, personnage qui parle."""
    e, o = data["evolution"], data["outfits"]
    asked = {(f["title_id"], f["hint"]) for f in e["feats"]}       # un exploit et son titre peuvent se demander avec la même phrase
    for rows, limits in ((e["plates"], {"name": TITLE_NAME, "text": SHORT}), (e["stages"], {"name": TITLE_NAME, "text": SHORT}), (e["ranks"], {"name": TITLE_NAME, "text": SHORT}),
                         (e["ages"], {"name": TITLE_NAME, "text": SHORT}), (e["titles"], {"name": TITLE_NAME, "text": SHORT, "hint": HINT}), (e["feats"], {"name": TITLE_NAME, "hint": HINT}),
                         (e["moments"], {"text": SAID, "sound": SAID}), (o["records"], {"name": NAME, "hint": HINT, "text": SAID}), (o["pieces"], {"name": TITLE_NAME, "use": HINT}),
                         (o["keepsakes"], {"name": TITLE_NAME, "draws": SAID}), (o["prints"], {"draws": SAID}), (o["signs"], {"draws": SAID}), (e["signs"], {"says": TITLE_NAME, "draws": SAID})):
        for row in rows:
            key = row.get("id") or row["dungeon_id"]
            for field, limit in limits.items():
                if (key, row[field]) not in asked:
                    yield f"{key}.{field}", row[field], limit, None
            for line in row.get("noticed", ()):
                yield f'{key}.{line["id"]}', line["text"], SAID, line["speaker"]
            for look in row.get("looks", ()):
                yield f'{key}.{look["id"]}.name', look["name"], TITLE_NAME, None
                if look.get("hint"):
                    yield f'{key}.{look["id"]}.hint', look["hint"], HINT, None
    for key, text in (("lost_text", o["rules"]["lost_text"]), ("mend", o["rules"]["mend"]["text"]), ("mark", o["rules"]["mark"]["text"]), ("button.before", o["rules"]["button"]["before"]), ("button.after", o["rules"]["button"]["after"]),
                      ("knots", e["knots"]["text"]), ("knots.first", e["knots"]["first_text"]), ("patches", e["patches"]["text"]), ("champion", e["champion"]["text"]), ("champion.tie", e["champion"]["tie"]),
                      ("champion.empty", e["champion"]["empty"]), ("grow", e["rules"]["grow_text"]), ("words", e["rules"]["words_text"]), ("experience", data["experience"]["rules"]["text"]), ("lift", data["experience"]["rules"]["lift_text"]),
                      ("gap", data["experience"]["rules"]["gap_text"]), ("cap", data["experience"]["rules"]["cap_text"]), *((f'gain.{g["id"]}', g["text"]) for g in data["experience"]["gains"])):
        yield f"rules.{key}", text, SAID, None
    for p in e["plates"]:
        yield f'{p["id"]}.fits', p["fits"], SAID, None
    for where, row in (("rules.contact", o["rules"]["contact"]), *((f'{p["id"]}.contact', p["contact"]) for p in o["pieces"])):
        for key in ("text", "one_cloth", "pinned", "one_per_place", "cord", "tried_on", "legs", "seat", "arms"):
            if key in row:
                yield f"{where}.{key}", row[key], SAID, None


def words(data, ok):
    lexicon, names, colors = data["lexicon"], {}, re.compile(r"#[0-9a-f]{6}")
    for tokens in (lexicon["tokens"], lexicon["alternatives"]):
        heard = {line["text"]: key for script in data["scripts"].values() for key, line in texts.lines(script)}      # une phrase de l'histoire ne se redit pas ici
        for key, text, limit, speaker in shown(data):
            ok(speaker is None or speaker == "narrator" or speaker in data["npcs"], f"{key} : personnage inconnu")
            try:
                texts.check_text(key, text, tokens, limit)
                texts.check_voice(key, text, speaker, heard=heard)
            except StoryError as why:
                ok(False, str(why))
    for key, text, _, _ in shown(data):
        if key.endswith(".name"):
            ok(names.setdefault(text.casefold(), key) == key, f"{key} : même nom que {names[text.casefold()]}, « {text} »")
    sold = {row["name"].casefold() for rows in (data["shop"] or {}).values() if isinstance(rows, list) for row in rows if isinstance(row, dict) and "name" in row}
    ok(not sold & set(names), f"boutique : elle vend un nom qui se gagne, {sorted(sold & set(names))}")

    def paint(value, at):
        for k, v in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
            if k in ("main", "trim", "glow", "color", "cord", "first") and type(v) is str and v.startswith("#") or type(v) is str and v.startswith("#"):
                ok(colors.fullmatch(v), f"{at}.{k} : couleur mal écrite")
            else:
                paint(v, f"{at}.{k}")
    paint(data["evolution"], "evolution")
    paint(data["outfits"], "outfits")


def numbers(data, ok):
    """Un nombre écrit en toutes lettres doit être celui de la table : changer l'un sans l'autre ferait mentir l'écran."""
    e, o, x = data["evolution"], data["outfits"], data["experience"]["rules"]
    k, c = e["knots"], e["champion"]
    gains = {g["id"]: g for g in data["experience"]["gains"]}
    for value, text, at in ((e["rules"]["grow_days"], e["rules"]["grow_text"], "pousse"), (k["days_needed"], k["text"], "nœuds"), (c["tide_days"] // 7, c["text"], "Pleine mer"), (c["dungeons_min"], c["empty"], "Pleine mer"),
                            (c["steps"]["lasts_s"], c["steps"]["draws"], "pas mouillés"), (x["gap_levels"], x["gap_text"], "écart de niveau"), (o["rules"]["mark"]["max"], o["rules"]["mark"]["draws"], "point de travers"),
                            (gains["mission"]["per_week"], gains["mission"]["text"], "missions")):
        ok(re.search(rf"\b{WORDS.get(value, value)}\b", text, re.I), f"{at} : la phrase ne dit pas « {WORDS.get(value, value)} »")
    ok(str(x["cap_level"]) in x["cap_text"] and str(x["square"]) in x["curve_text"], "expérience : la phrase ne dit pas le bon niveau")
    known = facts(data)
    for row in (*e["feats"], *e["titles"], *o["records"]):
        source, said = row["source"], " ".join(row.get(f, "") for f in ("name", "hint", "text"))
        if source["kind"] == "sewn" or source["count"] == 1:
            continue
        whole = source["ids"] == "all" and known.get(source["kind"]) and source["count"] == len(known[source["kind"]]) and re.search(r"\btoutes? les|\btous les", said, re.I)
        ok(whole or re.search(rf"\b{WORDS[source['count']] if source['count'] in WORDS else source['count']}\b", said, re.I), f'{row["id"]} : ses phrases ne disent pas « {WORDS.get(source["count"], source["count"])} »')


PARTS = (levels, body, seniority, outfits, contact, sources, words, numbers)


def problems(data):
    """Tous les défauts d'un coup. Une ligne mal formée arrête tout : la suite ne saurait pas la lire."""
    try:
        shapes(data)
    except StoryError as why:
        return [str(why)]
    bad = []
    for part in PARTS:
        part(data, lambda good, text: good or bad.append(text))
    return list(dict.fromkeys(bad))


def summary(data):
    e, o = data["evolution"], data["outfits"]
    return {"niveaux": data["experience"]["rules"]["cap_level"], "plaques": len(e["plates"]), "exploits": len(e["feats"]), "titres": len(e["titles"]), "pièces de ville": len(e["patches"]["records"]),
            "tenues": len(o["records"]), "allures": sum(len(r["looks"]) for r in o["records"]), "textes": sum(1 for _ in shown(data))}


if __name__ == "__main__":
    tables = load()
    found = problems(tables)
    if found:
        sys.exit("\n".join(["%d défaut(s) :" % len(found), *found]))
    print("OK : " + ", ".join(f"{v} {k}" for k, v in summary(tables).items()) + ".")
