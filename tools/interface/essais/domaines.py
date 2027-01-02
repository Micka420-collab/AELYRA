"""Domaines d'essai : le registre de design/data et ce que la partie commune possède déjà."""
import random

from tools.estate.herd import Pen
from tools.estate.housing import Estate
from tools.estate.world import Refused
from tools.interface import partie
from tools.interface.catalogue import table

ECRAN = "Domaines"
TRIALS = 320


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
                   "rangs": [{"id": r["id"], "nom": r["name"], "batir": "build" in r["permissions"], "vendre": "promote" in r["permissions"], "retire": "withdraw" in r["permissions"], "par_jour": r["withdraw_per_day"]} for r in e["guild"]["ranks"]]},
    }


def guild(offer):
    return offer["kind"].startswith("guild") or offer.get("owner") == "guild"


def holding(game, e):
    """Un lieu possédé, tel que le serveur l'enverrait à son propriétaire ou à un membre de la guilde."""
    here, pen = game.herd.inside(e.id), e.id in game.herd.pens
    price = {(part, s["id"]): s["price_gold"] for part, rows in game.world.rules.estate["styles"].items() for s in rows}
    return {"id": e.id, "terrain": e.plot, "offre": e.offer, "guilde": e.owner.startswith("g:"), "paye": e.paid, "acces": e.access,
            "amis": sorted(f[2:] for f in e.friends), "pieces": list(e.rooms), "meubles": sum(len(r["layout"]) for r in e.rooms.values()),
            "animaux": len(here), "places": sum(game.herd.family(a)["places"] for a in here), "objets": game.herd.objects_left(e.id) if pen else 0,
            # Ce qu'une vente rend et ce qu'elle perd : les objets d'enclos qui n'ont jamais servi, les murs et les sols payés à part.
            "neufs": len(game.herd.unused(e.id)) if pen else 0, "finitions": sum(price[part, r[part]] > 0 for r in e.rooms.values() for part in ("walls", "floors"))}


def holdings(game, who):
    """Ses lieux et ceux de sa guilde."""
    g = game.guilds.guild_of(who)
    mine = {who, g.holder if g else who}
    return [holding(game, e) for e in game.estates.owned.values() if e.owner in mine]


def side(game, who):
    """La guilde vue de cette personne, ou rien."""
    g = game.guilds.guild_of(who)
    return g and {"nom": g.name, "rang": g.ranks[who], "or": game.world.gold[g.holder], "membres": len(g.ranks), "exposees": len(g.display), "depense": list(g.withdrawn.get(who, (0, 0, 0)))}


def trials(count=TRIALS):
    """Achats et agrandissements au hasard, avec la réponse exacte du serveur : l'écran doit dire avant ce que le serveur dira après.

    Rangs, limites du jour, heure, or et lieux possédés changent à chaque fois. `reste` : ce que ce rang peut encore dépenser après l'achat.
    `ensuite` : la réponse une fois sur place, quand la première est de s'y rendre."""
    p, dice, out = partie.build(), random.Random(41), []
    game, w, me = p.game, p.game.world, partie.ME
    team, rules, pick = game.guilds.guild_of(me), w.rules, dice.choice
    towns = [c["zone_ids"][0] for c in rules.estate["cities"]]
    ours = [x["id"] for x in rules.plots.values() if guild(rules.offers[x["offer"]])]
    mine = [x["id"] for x in rules.plots.values() if x["id"] not in ours]
    larger = {o["upgrade_from"]: o for o in rules.offers.values() if o.get("upgrade_from")}
    for _ in range(count):
        day, second = dice.randrange(60, 64), pick((0, 1, 43200, 86399, dice.randrange(86400)))
        w.now = (day * 86400 + second) / 3600
        rank = rules.ranks[pick(("founder", "officer", "officer", "officer", "member"))]
        kept = dict(rank)
        rights = {"build": dice.random() < .85, "withdraw": dice.random() < .85}
        rank["permissions"] = [x for x in kept["permissions"] if x not in rights] + [x for x, on in rights.items() if on]
        rank["withdraw_per_day"] = pick((None, 0, 300, 700, 899, 900, 1000, 2400, 5000, 9000))
        team.ranks[me], team.hq = rank["id"], None
        team.withdrawn.clear()
        if dice.random() < .8:
            team.withdrawn[me] = (pick((day, day, day, day - 1, day - 30)), pick((0, 0, 1, 100, 200, 600)), pick((0, 0, 100, 700, 1200)))
        w.gold[me], w.gold[team.holder] = pick((0, 120, 134, 135, 900, 9000)), pick((0, 699, 700, 2400, 9000, 9000, 9000))
        game.estates.owned.clear()
        game.herd.pens.clear()
        for n, plot in enumerate(dice.sample(mine, dice.randrange(6)) + dice.sample(ours, dice.randrange(3))):
            offer = rules.plots[plot]["offer"]
            if dice.random() < .3 and offer in larger:
                offer = larger[offer]["id"]
            e = Estate(f"e{n + 900}", plot, offer, team.holder if guild(rules.offers[offer]) else me, 100, w.now)
            game.estates.owned[e.id] = e
            if rules.offers[offer]["kind"] == "pen":
                game.herd.pens[e.id] = Pen(e.id, w.now)
        game.truces.enter(me, pick(("flank_pastures", *towns)))
        owned = [[e.id, e.plot, e.offer, e.owner != me] for e in game.estates.owned.values()]
        growing = [e.id for e in game.estates.owned.values() if e.offer in larger]
        free = [[x for x in rows if x not in {o[1] for o in owned}] for rows in (ours, mine)]      # un terrain à soi ne se rachète pas : l'écran y montre le lieu
        verb, place = ("estate.upgrade", pick(growing)) if growing and dice.random() < .4 else ("estate.buy", pick(free[dice.random() < .4]))
        if verb == "estate.buy" and dice.random() < .8:                                          # le plus souvent, on est déjà sur place
            game.truces.enter(me, rules.plots[place]["zone_id"])
        row = {"heure": round(w.now * 3600), "rang": rank["id"], "batir": rights["build"], "retire": rights["withdraw"], "par_jour": rank["withdraw_per_day"],
               "depense": list(team.withdrawn.get(me, (0, 0, 0))), "or": w.gold[me], "tresor": w.gold[team.holder], "ville": game.cities.of(me) or "", "lieux": owned, "verbe": verb, "lieu": place}
        purses = w.gold[me] + w.gold[team.holder]
        try:
            p.do("Nérissane", verb, place)
            row["raison"], row["prix"] = "", purses - w.gold[me] - w.gold[team.holder]
            limit, (_, taken, built) = rank["withdraw_per_day"], team.withdrawn.get(me, (0, 0, 0))
            row["reste"] = None if limit is None else limit - taken - built
        except Refused as e:
            row["raison"] = str(e)
            if verb == "estate.buy" and game.cities.of(me) != game.cities.of_zone.get(rules.plots[place]["zone_id"]):
                game.truces.enter(me, rules.plots[place]["zone_id"])
                try:
                    p.do("Nérissane", verb, place)
                    row["ensuite"] = ""
                except Refused as e:
                    row["ensuite"] = str(e)
        out.append(row)
        rank.update(kept)
    return out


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
        for item_id in game.herd.unused(e.id) if e.id in game.herd.pens else ():         # un objet d'enclos qui n'a jamais servi
            bag = furniture.setdefault(e.id, {})
            bag[item_id] = bag.get(item_id, 0) + 1
    return {
        "registre": registry(world.rules),
        "etat": {"nom": common["nom"], "or": common["or"], "ville": common["ville"] or "", "guilde": side(game, me), "domaines": holdings(game, me)},
        "connus": known,
        # Pour le serveur de la page seulement : ce que rend une vente, et le prochain numéro de domaine.
        "mobilier": furniture, "numero": world._serial,
        "epreuves": trials(),                                  # pour l'essai natif
    }
