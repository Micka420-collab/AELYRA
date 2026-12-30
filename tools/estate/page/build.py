"""Assemble le Livre des lignées depuis les données : python tools/estate/page/build.py sortie.html"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "design" / "data"


def data():
    read = lambda n: json.loads((DATA / (n + ".json")).read_text("utf-8"))
    mounts, zones = read("mounts"), {z["id"]: z["name"] for z in read("zones")["records"]}
    where = {c["id"]: c["zone_id"] for c in read("creatures")["records"]}
    rules = mounts["rules"]
    return {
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
