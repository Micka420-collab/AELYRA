"""La carte : le monde de design/data, la Ronde de tools/world, et où se trouvent les personnages de la partie commune.

Les places viennent des relevés de l'atelier des cartes (cartes.json) quand il y en a, sinon de design/data/world. Un lieu que ces
données ne situent pas reçoit, sans les images, une place d'essai toujours la même. Les règles de zone, les portails et les horaires
des Titans ne sont jamais écrits ici : ils sont lus.
"""
import json
from functools import lru_cache

from tools.interface import partie
from tools.interface.donnees import ROUTE, WORLD
from tools.interface.essais import journal
from tools.interface.parcours import tokens
from tools.story.data import DATA, read, table
from tools.world.ronde import Ronde

ECRAN = "Carte"
SAMPLE = 20                                                               # secondes entre deux positions de Titan : une quarantaine de mètres
BRIEF = {"safe": "lieu sûr", "frontier_pve": "terres sauvages", "opt_in_pvp": "combat entre joueurs", "arena": "arène entre joueurs"}
NAMES = {"safe": "Lieu sûr", "frontier_pve": "Terres sauvages", "opt_in_pvp": "Combat entre joueurs", "arena": "Arène entre joueurs"}
MOODS = {"hostile": "hostile", "passive": "paisible", "neutral": "méfiante", "boss": "gardien", "raid": "gardien"}
# Sorte de lieu dans cartes.json -> filtre de l'écran, mot affiché, simple lieu-dit.
SORTS = {
    "bourg": ("lieu", "Bourg"), "bivouac": ("lieu", "Bivouac"), "repere": ("lieu", "Curiosité"), "lieu_dit": ("lieu", "Lieu-dit"), "arene": ("lieu", "Arène"),
    "donjon": ("donjon", "Donjon"), "ruine": ("ruine", "Ruine"), "portail": ("portail", "Arche-sœur"), "seuil_pvp": ("lieu", "Seuil de combat"),
    "terrain_maison": ("terrain", "Terrain de maison"), "terrain_guilde": ("terrain", "Terrain de guilde"), "enclos": ("terrain", "Terrain d’enclos"),
    "quai": ("lieu", "Quai"), "titan": ("titan", "Cité arrêtée"), "croisement": ("lieu", "Croisement de la Ronde"), "halte": ("lieu", "Halte de la Ronde"),
    "entree": ("lieu", "Entrée"), "point_de_reprise": ("lieu", "Halte du donjon"), "rencontre": ("lieu", "Rencontre"), "gardien": ("lieu", "Gardien"), "lieu": ("lieu", "Salle"),
    "marche": ("marche", "Marché"), "banque": ("marche", "Banque"), "boutique": ("marche", "Échoppe"), "service": ("marche", "Service"),
}
SERVICES = {"market": "marche", "bank": "banque"}                          # les autres comptoirs des cités sont des services
WORLD_KINDS = {"town": "bourg", "camp": "bivouac", "landmark": "repere", "arena": "arene", "dungeon": "donjon"}


@lru_cache(maxsize=1)
def world():
    return {n: json.loads((DATA / "world" / f"{n}.json").read_text("utf-8")) for n in ("orea", "cities", "ronde", "land")}


def villages():
    """Zone -> son village et sa place sur la Ronde."""
    return {v["zone"]: (v, world()["land"]["lauze"]["p"]) for v in world()["cities"]["villages"] if v["name"] == world()["land"]["lauze"]["name"]}


def plots():
    """Terrain -> sorte de cartes.json."""
    return {p["id"]: {"house": "terrain_maison", "pen": "enclos"}.get(p["type"], "terrain_guilde") for p in table("estate_plots").values()}


def on_the_quay(p):
    """Les objets relevés sur le quai : maisons à vendre, banque, halle, échoppes."""
    offers = {o["quai_key"]: o["id"] for o in read(DATA / "estate.json")["houses"] if o["quai_key"]}
    thing = (p.get("objet") or "").split("_Entree")[0]
    if thing in offers:
        plot = next(r["id"] for r in table("estate_plots").values() if r["zone_id"] == "orea_quay" and r["offer"] == offers[thing])
        return {**p, "id": plot, "type": "terrain_maison"}
    kind = "banque" if thing == "BanqueDesMarees" else "marche" if p["nom"].startswith("Halle") else "boutique" if thing.startswith(("Boutique", "Vigie_Salines")) else "repere"
    return {**p, "type": kind}


def surveyed(places):
    """Lieux relevés par l'atelier des cartes, chacun sur la carte de sa zone et une seule fois."""
    out, seen = [], set()
    for sheet in sorted(places.known, key=lambda z: z == WORLD):
        for p in places.known[sheet]:
            if p.get("zone", sheet) != sheet and sheet != WORLD:
                continue                                                  # peint en bordure : ce lieu appartient à la carte voisine
            p = on_the_quay(p) if not p.get("type") else p
            inner = p["type"] in ("entree", "point_de_reprise", "rencontre", "gardien", "lieu", "repere", "lieu_dit", "quai", "bourg", "bivouac", "donjon")
            name = p["id"] if p["id"] in plots() or not inner or sheet in {z["id"] for z in world()["orea"]["zones"]} | {WORLD} else f"{sheet}:{p['id']}"
            if name in seen or (sheet == ROUTE and p["type"] == "titan"):
                continue
            seen.add(name)
            out.append({**p, "id": name, "feuille": sheet})
    return out


def rough(places):
    """Sans les images : les lieux de design/data, à leur vraie place quand elle est donnée, sinon à une place d'essai."""
    orea, cities, out, used = world()["orea"], world()["cities"], [], {}

    def seat(zone):
        i = used[zone] = used.get(zone, -1) + 1
        m = places.maps[zone]["m"]
        return round((.1 + .13 * (i % 7) - m[2]) / m[0], 2), round((.14 + .11 * (i // 7 % 7) - m[5]) / m[4], 2)

    def add(zone, ident, kind, name, at=None, **more):
        x, y = at or seat(zone)
        out.append({"id": ident, "type": kind, "nom": name, "feuille": zone, "zone": zone, "x": x, "y": y, **more})

    known = {p["id"]: p for p in orea["places"]}
    for p in orea["places"]:
        add(p["zone"], p.get("dungeon", p["id"]), "donjon" if p.get("dungeon") else WORLD_KINDS.get(p["kind"], "repere"), p["name"], (p["x"], p["y"]))
    names = {z: r["name"] for z, r in table("zones").items()}
    for a in orea["arches"]:
        for here, there, end in ((a["a"], a["b"], "a"), (a["b"], a["a"], "b")):
            near = known.get(here["near"]) if isinstance(here["near"], str) else None
            add(here["zone"], f"{a['id']}_{end}", "portail", f"Arche-sœur vers {names[there['zone']]}", (near["x"] + 30.0, near["y"] + 20.0) if near else None, vers=there["zone"])
    for g in orea["gates"]:
        add(g["zone"], g["id"], "seuil_pvp", f"Seuil : {names[g['zone']]}", tuple(g["near"]))
    for r in table("ruins").values():
        add(r["zone_id"], r["id"], "ruine", r["name"])
    for d in table("dungeons").values():
        if d["id"] not in {p["id"] for p in out}:
            add(d["zone_id"], d["id"], "donjon", d["name"])
    for c in cities["cities"]:
        if c.get("door_leads_to"):
            add(c["zone"], f"{c['zone']}:porte", "donjon", names[c["door_leads_to"]], vers=c["door_leads_to"])
        for s in c["spots"]:
            add(c["zone"], f"{c['zone']}:{s['id']}", SERVICES.get(s["id"], "service"), s["name"].replace("'", "’"))
    for p, kind in plots().items():
        add(table("estate_plots")[p]["zone_id"], p, kind, "")
    ronde = Ronde.load()
    for s in ronde.stops:
        x, y = stop_at(ronde, s)
        add(ROUTE, s.id, "croisement" if s.crossing else "halte", s.name, (x, y))
    return out


def stop_at(ronde, stop):
    """Place d'un arrêt sur la piste d'un Titan qui s'y arrête."""
    w = next(w for w in ronde.walkers if any(ronde.stops[c.stop] is stop for c in w.calls))
    at = w.lane.at(next(c.s for c in w.calls if ronde.stops[c.stop] is stop))[0]
    return round(at.real, 1), round(at.imag, 1)


def spots(places):
    real = any("id" in p for known in places.known.values() for p in known)
    found = surveyed(places) if real else rough(places)
    names, dungeons = {z: r["name"] for z, r in table("zones").items()}, table("dungeons")
    offers, items, records = partie.shared().game.world.rules.offers, table("items"), table("estate_plots")
    tales, beasts, words = table("dungeon_stories"), table("creatures"), read(DATA / "lexicon.json")["tokens"]
    arches, towns = world()["orea"]["arch_rules"], read(DATA / "estate.json")["cities"]
    have = {p["id"] for p in found}
    for c in world()["cities"]["cities"]:                                 # les comptoirs et les terrains des cités, dans le repère de la ville
        if c["zone"] not in places.maps or not real:
            continue
        found += [{"id": f"{c['zone']}:{s['id']}", "type": SERVICES.get(s["id"], "service"), "nom": s["name"].replace("'", "’"), "feuille": c["zone"], "x": s["p"][0], "y": s["p"][1]} for s in c["spots"]]
        found += [{"id": s["id"], "type": plots()[s["id"]], "nom": "", "feuille": c["zone"], "x": s["p"][0], "y": s["p"][1]} for s in c["plots"] if s["id"] not in have]
    out = []
    for p in found:
        zone = p.get("zone") or p["feuille"]
        kind, sort = SORTS[p["type"]]
        row = {"id": p["id"], "genre": kind, "sorte": sort, "nom": p["nom"], "feuille": p["feuille"], "zone": zone, "x": p["x"], "y": p["y"]}
        if p["type"] == "lieu_dit":
            row["mineur"] = True
        d = dungeons.get(p["id"].split(":")[-1]) or next((d for d in dungeons.values() if d["zone_id"] == p.get("vers")), None)
        if kind == "donjon":
            if d:
                row |= {"nom": d["name"], "lignes": [["Niveau conseillé", str(d["recommended_level"])], ["Groupe", f"{d['group_min']} à {d['group_max']}, idéal {d['group_target']}"], ["Butin", f"une fois toutes les {d['loot_lock_h']}\u00a0h"]],
                        "texte": tokens(tales[d["id"]]["hook"], words) if d["id"] in tales else "",
                        "trouve": [["UI/ICO_Epee", e["name"], f"niv.\u00a0{max(beasts[s['creature_id']]['level'] for s in e['spawn'])}"] for e in d["encounters"]]}
            inside = p.get("vers") or (d["zone_id"] if d and d["zone_id"] != zone else "")
            if inside:
                row["vers"] = inside
        elif kind == "portail":
            row["nom"] = f"Arche vers {names[p['vers']]}"
            row["jumeau"] = p["id"][:-1] + ("b" if p["id"].endswith("_a") else "a")
            row["texte"] = " ".join(t for t, on in (
                ("On la passe à pied, quand on a trouvé ses deux arches.", arches["needs_both_found"]), ("Le passage est gratuit.", not arches["toll_gold"]), ("Jamais en plein combat.", not arches["in_combat"]),
                (f"Après un combat entre joueurs, attends {arches['lock_after_pvp_s'] // 60}\u00a0min.", arches["lock_after_pvp_s"])) if on)
            row["lignes"] = [["Passage", f"{arches['channel_s']}\u00a0secondes"]]
        elif kind == "terrain":
            offer = offers[records[p["id"]]["offer"]]
            row |= {"nom": offer["name"], "lignes": [["Prix", f"dès {offer['price_gold']}\u00a0or" if offer["price_gold"] else "offert"]]}
        elif kind == "ruine":
            row["texte"] = "Une stèle à lire, un cœur à trouver."
        elif p["type"] == "marche":
            town = next((c for c in towns if zone in c["zone_ids"]), None)
            if town:
                row |= {"texte": town["trade"], "trouve": [[f"Icones/{i}", items[i]["name"], "spécialité"] for i in town["specialties"]]}
        elif p["type"] == "seuil_pvp":
            row["nom"] = f"Seuil : {names[zone]}"
        elif p["type"] in ("halte", "croisement"):
            row["texte"] = next((s["note"] for s in world()["ronde"]["stations"] if s["id"] == p["id"].split(":")[-1] and "note" in s), "")
        elif p.get("vers") in names:
            row["vers"] = p["vers"]
        out.append(row)
    ids = {p["id"] for p in out}
    for p in out:
        if p.get("jumeau") not in ids:
            p.pop("jumeau", None)
    return out


def sheets(places, found):
    """Feuilles emboîtées : la Ronde, Oréa, les lieux. Un lieu sans porte connue n'a pas de feuille mère."""
    towns = {c["name"]: c for c in read(DATA / "estate.json")["cities"]}
    ox, oy = world()["ronde"]["map"]["orea_at_m"]
    walkers = {w["zone"] for w in world()["ronde"]["walkers"]}
    placed = {WORLD, *walkers, *(z["id"] for z in world()["orea"]["zones"])}
    doors = {p["vers"]: p["feuille"] for p in sorted(found, key=lambda p: p["feuille"] in placed) if p.get("vers") and p["genre"] == "donjon"}   # une porte située l'emporte
    out = [{"id": ROUTE, "nom": "La Ronde", "parent": "", "zone": ROUTE}, {"id": WORLD, "nom": "Oréa", "parent": ROUTE, "zone": "", "lien": [1, 0, ox, 0, 1, oy], "texte": towns["Oréa"]["trade"]}]
    inside = {z["id"] for z in world()["orea"]["zones"]}
    for zone, r in table("zones").items():
        if zone == ROUTE:
            continue
        row = {"id": zone, "nom": r["name"], "parent": ROUTE if zone in walkers or zone in villages() else WORLD if zone in inside else doors.get(zone, ""), "zone": zone}
        if zone in walkers:
            row["titan"] = True
        elif zone in inside and places.plans.get(zone, {}).get("repere") == "monde":
            row["lien"] = [1, 0, 0, 0, 1, 0]
        out.append(row)
    for row in out:
        plan = places.plans.get(row["id"], {})
        row |= {"nord": plan.get("nord"), "echelle": plan.get("echelle", False)}
        if row.get("titan"):
            row["nord"] = 0
    return out


def titans():
    ronde = Ronde.load()
    out = []
    for w in ronde.walkers:
        trace = []
        for i in range(int(ronde.lap // SAMPLE)):
            p = ronde.pose(w, i * SAMPLE - ronde.offset)
            trace += [round(p.x, 1), round(p.y, 1), round(p.yaw, 4)]
        calls = []
        for c in w.calls:
            facing = [o.zone for o in ronde.walkers if o is not w and any(k.stop == c.stop and k.start == c.start for k in o.calls)] if ronde.stops[c.stop].crossing else []
            calls.append({"nom": ronde.stops[c.stop].name, "de": c.start, "a": c.end, "croise": facing[0] if facing else ""})
        out.append({"zone": w.zone, "tour": ronde.lap, "decalage": ronde.offset, "pas": SAMPLE, "trace": trace, "appels": calls})
    return out


def risks():
    """Ce qu'on risque, zone par zone : world_rules.json pour les pertes, la trêve d'estate.json pour le combat entre joueurs."""
    truce = read(DATA / "estate.json")["truce"]["zone_rules"]
    rules = {z["id"]: z for z in read(DATA.parent / "world_rules.json")["zones"]}
    return {k: {"nom": NAMES[k], "court": BRIEF[k], "combat": truce[k] != "never", "accord": truce[k] == "consent", "perte": r["full_loot"]} for k, r in rules.items()}


def zones():
    beasts, people = table("creatures").values(), table("npcs").values()
    out = []
    for zone, r in table("zones").items():
        finds = [["UI/ICO_Patte", b["name"], f"{MOODS[b['disposition']]}, niv.\u00a0{b['level']}"] for b in sorted(beasts, key=lambda b: (b["level"], b["name"])) if b["zone_id"] == zone]
        if zone in villages():
            finds += [[("UI/ICO_Balance" if s["id"] in SERVICES else "UI/ICO_Etoile"), s["name"].replace("'", "’"), "au village"] for s in villages()[zone][0]["spots"]]
        finds += [["UI/ICO_Parole", n["name"], "à rencontrer"] for n in people if n["zone_id"] == zone]
        out.append({"id": zone, "risque": r["risk"], "niveaux": [r["min_level"], r["max_level"]], "texte": r["description"], "trouve": finds})
    return out


def build(places, voie):
    found = spots(places)
    plan = sheets(places, found)
    drawn = places.plans.get(WORLD, {}).get("zones", {})
    ox, oy = world()["ronde"]["map"]["orea_at_m"]
    walkers = {w["zone"]: w for w in world()["ronde"]["walkers"]}
    names = {z: r["name"] for z, r in table("zones").items()}
    trade = {z: c["trade"] for c in read(DATA / "estate.json")["cities"] for z in c["zone_ids"]}
    found.append({"id": "orea", "genre": "titan", "sorte": "Cité arrêtée", "nom": "Oréa", "feuille": ROUTE, "zone": "", "x": ox, "y": oy, "vers": WORLD, "texte": trade["orea_quay"]})
    for z in world()["orea"]["zones"]:
        x, y = drawn[z["id"]]["centre"] if z["id"] in drawn else z["anchors"][0][:2]
        found.append({"id": f"zone:{z['id']}", "genre": "zone", "sorte": "Zone", "nom": names[z["id"]], "feuille": WORLD, "zone": z["id"], "x": x, "y": y, "vers": z["id"]})
    for zone in walkers:
        found.append({"id": f"zone:{zone}", "genre": "titan", "sorte": "Cité en marche", "nom": names[zone], "feuille": ROUTE, "zone": zone, "x": 0, "y": 0, "vers": zone, "texte": trade[zone]})
    found.append({"id": f"zone:{ROUTE}", "genre": "zone", "sorte": "Zone", "nom": names[ROUTE], "feuille": ROUTE, "zone": ROUTE, "x": 0, "y": 0})    # toute la feuille
    for zone, (_, (x, y)) in villages().items():
        found.append({"id": f"zone:{zone}", "genre": "zone", "sorte": "Zone", "nom": names[zone], "feuille": ROUTE, "zone": zone, "x": x, "y": y, "vers": zone})
    for s in plan:
        if not s["parent"] and s["id"] != ROUTE:
            found.append({"id": f"zone:{s['id']}", "genre": "zone", "sorte": "Zone", "nom": s["nom"], "feuille": "", "zone": s["id"], "x": 0, "y": 0, "vers": s["id"]})

    p = partie.shared()
    game, me = p.game, partie.ME
    book = journal.build(places, voie)
    quest = next(q for q in book["moments"][book["debut"] - 1]["quetes"] if q["id"] == book["suivie"])
    hero = book["heros"]
    mates = [who for who, party in game.truces.party_of.items() if party == game.truces.party_of[me] and who != me]
    events = [{"zone": e["zone_id"], "nom": e["name"], "du": e["start_day"], "au": e["end_day"]} for e in table("events").values()]
    mine = [e.plot for e in game.estates.owned.values() if game.estates.may(me, e, "build") or e.owner == me]
    return {
        "monde": {"annee": read(DATA.parent / "world_rules.json")["year_days"], "risques": risks(), "zones": zones(), "feuilles": plan, "lieux": found, "titans": titans(), "fetes": events,
                  "contours": [{"feuille": WORLD, "zone": z, "tour": ring} for z, d in drawn.items() for ring in d["tour"]]},
        "moi": {"zone": hero["zone"], "at": [hero["x"], hero["y"]], "yaw": hero["yaw"]},
        "groupe": [{"nom": who[2:], "zone": game.truces.entered[who][0], "at": places.find(game.truces.entered[who][0], who[2:]) or [0, 0]} for who in mates],
        "quete": {"id": quest["id"], "titre": quest["title"], "etape": next(s["text"] for s in quest["steps"] if not s.get("done")), "zone": quest["zone"], "at": quest.get("at")},
        "domaines": mine, "repere": None, "heure": partie.purse(p)["heure"],
    }
