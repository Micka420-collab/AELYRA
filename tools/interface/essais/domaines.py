"""Domaines d'essai : le registre de design/data et ce que la partie commune possède déjà."""
from tools.interface import partie
from tools.interface.catalogue import table

ECRAN = "Domaines"


def cheaper(rules, item_id):
    """Vrai si la remise se voit : le comptoir arrondit à l'or entier, et le Pain de Nervure reste à 5 or."""
    full = rules.items[item_id]["npc_reference_gold"]
    return max(1, int(full * rules.economy["shop"]["specialty_mult"] + .5)) < full


def registry(rules):
    """Ce qui ne change jamais : lieux, terrains, offres et limites."""
    e, zones = rules.estate, table("zones")
    wild = [z for z in dict.fromkeys(p["zone_id"] for p in rules.plots.values()) if not any(z in c["zone_ids"] for c in e["cities"])]
    places = [{"id": c["id"], "nom": c["name"], "trait": c["trade"], "specialites": [i for i in c["specialties"] if cheaper(rules, i)], "zones": c["zone_ids"], "libre": False} for c in e["cities"]]
    places += [{"id": z, "nom": zones[z]["name"], "trait": "", "specialites": [], "zones": [z], "libre": True} for z in wild]
    home = {z: p["id"] for p in places for z in p["zones"]}
    offers = [{"id": o["id"], "nom": o["name"], "sorte": o["kind"], "guilde": guild(o), "prix": o["price_gold"], "suite_de": o.get("upgrade_from", ""), "a_vie": o["id"] == "nook",
               "places": o.get("places", 0), "objets": o.get("objects_max", 0), "socles": o.get("plinths", 0), "membres": o.get("members_max", 0),
               "pieces": [{"id": r["id"], "nom": r["name"], "l": r["width_m"], "p": r["depth_m"], "prix": r["price_gold"], "meubles": r["furniture_max"]} for r in o.get("rooms", ())]}
              for o in rules.offers.values()]
    most = {**e["own_max"], "pen": e["pen_max_per_owner"]["character"], "guild_pen": e["pen_max_per_owner"]["guild"]}
    return {
        "villes": places, "offres": offers,
        "terrains": [{"id": p["id"], "ville": home[p["zone_id"]], "zone": p["zone_id"], "offre": p["offer"], "l": p["width_m"], "p": p["depth_m"]} for p in rules.plots.values()],
        "regles": {"maisons": e["extra_house_mult"], "au_plus": most, "remise": e["refund_ratio"], "amis": e["friends_max"], "acces": e["access"],
                   "membres_sans_qg": e["guild"]["members_max_without_hq"], "rabais": round(1 - rules.economy["shop"]["specialty_mult"], 4),
                   "rangs": [{"id": r["id"], "nom": r["name"], "batir": "build" in r["permissions"], "vendre": "promote" in r["permissions"]} for r in e["guild"]["ranks"]]},
    }


def guild(offer):
    return offer["kind"].startswith("guild") or offer.get("owner") == "guild"


def objects_left(game, pid):
    """Objets d'un enclos encore utiles à cette heure. Leur vie n'est mise à jour qu'au prochain geste, et un enclos vide ne les use pas."""
    pen = game.herd.pens[pid]
    hours = game.world.now - pen.at if any(a.pen == pid for a in game.herd.animals.values()) else 0
    return sum(life > hours for _, life in pen.objects.values())


def holding(game, e):
    """Un lieu possédé, tel que le serveur l'enverrait à son propriétaire ou à un membre de la guilde."""
    here = [a for a in game.herd.animals.values() if a.pen == e.id]
    return {"id": e.id, "terrain": e.plot, "offre": e.offer, "guilde": e.owner.startswith("g:"), "paye": e.paid, "acces": e.access,
            "amis": sorted(f[2:] for f in e.friends), "pieces": list(e.rooms), "meubles": sum(len(r["layout"]) for r in e.rooms.values()),
            "animaux": len(here), "places": sum(game.herd.family(a)["places"] for a in here), "objets": objects_left(game, e.id) if e.id in game.herd.pens else 0}


def holdings(game, who):
    """Ses lieux et ceux de sa guilde."""
    g = game.guilds.guild_of(who)
    mine = {who, g.holder if g else who}
    return [holding(game, e) for e in game.estates.owned.values() if e.owner in mine]


def side(game, who):
    """La guilde vue de cette personne, ou rien."""
    g = game.guilds.guild_of(who)
    return g and {"nom": g.name, "rang": g.ranks[who], "or": game.world.gold[g.holder], "membres": len(g.ranks), "exposees": len(g.display)}


def build(places, voie):
    p = partie.shared()
    game, world, me = p.game, p.game.world, partie.ME
    g, common = game.guilds.guild_of(me), partie.purse(p)
    party = [w for w, team in game.truces.party_of.items() if team == game.truces.party_of.get(me)]
    known = sorted({w[2:] for w in [*(g.ranks if g else ()), *party] if w != me})
    furniture = {}
    for e in game.estates.owned.values():
        for r in e.rooms.values():
            for item_id, *_ in r["layout"]:
                bag = furniture.setdefault(e.id, {})
                bag[item_id] = bag.get(item_id, 0) + 1
    return {
        "registre": registry(world.rules),
        "etat": {"nom": common["nom"], "or": common["or"], "ville": common["ville"] or "", "guilde": side(game, me), "domaines": holdings(game, me)},
        "connus": known,
        # Pour le serveur de la page seulement : ce que rend une vente, et le prochain numéro de domaine.
        "mobilier": furniture, "numero": world._serial,
    }
