"""Assemble le Livre des lignées depuis les données : python tools/estate/page/build.py sortie.html"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "design" / "data"


def rare(read, zones, families):
    """Apparences et montures uniques, avec la façon de les obtenir en clair."""
    book, beasts = read("rarities"), {c["id"]: c["name"] for c in read("creatures")["records"]}
    events, drops = {e["id"]: e["name"] for e in read("events")["records"]}, {t["creature_id"]: t for t in read("loot_tables")["records"]}
    names, rows = {u["id"]: u["name"] for u in book["uniques"]}, []
    for s in book["records"]:
        o = s["source"]
        if o["kind"] == "craft":
            how = "Fabriquée avec la nacre de la treizième marée, la première année seulement."
        elif o["kind"] == "boss":
            chance = next(r["chance"] for r in drops[o["creature_id"]]["rolls"] if s["id"] in json.dumps(r))
            how = "Rare sur %s, %s %% de chances par victoire." % (beasts[o["creature_id"]], str(round(chance * 100, 1)).replace(".", ",").removesuffix(",0"))
        elif o["kind"] == "event":
            how = "Trois jours de présence à l’événement « %s »%s." % (events[o["event_id"]], ", la première année seulement" if o["first_year_only"] else "")
        else:
            how = "Pour toute personne qui finit la piste de %s." % names[o["unique_id"]]
        rows.append({"id": s["id"], "name": s["name"], "on": families if s["families"] == "all" else s["families"], "look": s["look"], "how": how, "trade": s["tradable"]})
    uniques = [{"name": u["name"], "family": u["family"], "day": u["open_day"], "look": u["look"], "trail": [zones[z] for z in u["trail_zone_ids"]]} for u in book["uniques"]]
    return rows, uniques


def data():
    read = lambda n: json.loads((DATA / (n + ".json")).read_text("utf-8"))
    mounts, zones = read("mounts"), {z["id"]: z["name"] for z in read("zones")["records"]}
    where = {c["id"]: c["zone_id"] for c in read("creatures")["records"]}
    rules = mounts["rules"]
    skins, uniques = rare(read, zones, [f["id"] for f in mounts["records"] if f["ride"]])
    return {
        "skins": skins, "uniques": uniques,
        "awakenings": rules["strains"]["awakenings"], "pollen": rules["strains"]["pollen_mult"], "levels": rules["evolution"]["levels"],
        "families": [{"id": f["id"], "name": f["name"], "zone": where[f["creature_id"]], "place": zones[where[f["creature_id"]]], "level": f["tame"]["min_level"], "ride": f["ride"],
                      "gestation": f["gestation_h"], "perk": f["perk"], "strains": [{"name": s["name"], "color": s["color"]} for s in f["strains"]],
                      "forms": [{k: x[k] for k in ("name", "tier", "element", "look", "aptitude", "bonus", "perk")} for x in f["forms"]]} for f in mounts["records"]]}


def build():
    page = (HERE / "page.html").read_text("utf-8")
    blob = json.dumps(data(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return page.replace("/*CREATURES*/", (HERE / "creatures.js").read_text("utf-8")).replace("/*DATA*/null", blob)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build(), "utf-8")
