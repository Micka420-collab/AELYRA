"""Marché d'essai : les ventes, le comptoir et l'atelier de la partie commune, avec les règles de tools/estate/market.py et workshop.py.

`regles` ne change jamais, `etat` et `ventes` viennent du serveur à chaque réponse. `serveur` ne sert qu'à la page d'essai, qui
rejoue les mêmes calculs ; tests/interface/test_marche.py les compare à Game.do. `temoins` ne sert qu'aux essais du code C++.
"""
import json
from types import SimpleNamespace as Vide

from tools.estate import market
from tools.estate.bank import Bank
from tools.estate.world import MAX_AMOUNT
from tools.interface import partie
from tools.story.data import DATA

ECRAN = "Marche"


def seconds(hours):
    return round(hours * 3600)


def certificate(game, aid):
    """Ce que Herd.certificate dit à l'acheteur, avec les noms français des règles."""
    c, rules, a = game.herd.certificate(aid), game.world.rules, game.herd.animals[aid]
    return {"id": aid, "famille": c["family"], "espece": rules.families[c["family"]]["name"], "nom": a.name or "", "femelle": c["sex"] == "F", "robe": c["robe"], "niveau": c["level"],
            "adulte": c["adult"], "forme": rules.forms[c["form"]]["name"] if c["form"] else "", "generation": c["generation"], "portees": c["litters_left"],
            "consanguinite": c["inbreeding"], "genes": [[apt["name"], *c["genes"][apt["id"]]] for apt in rules.breeding["rules"]["aptitudes"]],
            "allele_max": rules.breeding["rules"]["allele_max"], "empreintes": [rules.marks[m]["name"] for m in c["marks"]], "unique": bool(c["unique"]),
            "voyage": {"vitesse": c["ride"]["speed_mult"], "souffle": c["ride"]["breath_s"], "bagages": c["ride"]["cargo_slots"], "calme": c["ride"]["calm"]} if c["ride"] else None,
            "places": rules.families[c["family"]]["places"]}


def sale(game, lid):
    row, me = game.market.open[lid], partie.ME
    who = row["owner"]
    guild = who.startswith("g:")
    m = game.market
    # `retenu` : ce que le serveur traitera comme un envoi, or de la vente compris au lendemain. Zéro : une vente ordinaire.
    out = {"id": lid, "retenu": m.held(lid) if who == me else m.held(lid, me), "prix": row["price"], "ville": row["city"], "depuis": seconds(row["since"]), "vendeur": game.guilds.guilds[who[2:]].name if guild else who[2:],
           "a_moi": who == me, "reprise": who == me or (guild and game.guilds.allowed(me, "promote", who[2:]))}
    return {**out, "animal": certificate(game, row["animal"])} if "animal" in row else {**out, "objet": row["item"], "nombre": row["qty"]}


def shelf(game, city):
    """L'étal du port dans cette ville, au prix que demande Market.shop."""
    rules, r = game.world.rules, game.world.rules.economy["shop"]
    special = game.cities.r[city]["specialties"]
    rows = [i for i in rules.items.values() if i["npc_reference_gold"] and i["rarity"] in r["rarities"] and i["category"] in r["categories"]]
    return [{"objet": i["id"], "prix": max(1, int(i["npc_reference_gold"] * (r["specialty_mult"] if i["id"] in special else r["price_mult"]) + .5)), "specialite": i["id"] in special} for i in rows]


def crafts(game):
    """Niveau de chaque métier, et le nombre de recettes qui ouvre le suivant."""
    out = {}
    for job in sorted({r["profession"] for r in game.world.rules.recipes.values()}):
        done, level = game.workshop.made.get((partie.ME, job), 0), game.workshop.skill(partie.ME, job)
        out[job] = {"niveau": level, "faites": done, "palier": 5 * level ** 2}
    return out


def animals(game):
    out = []
    for a in game.herd.animals.values():
        if a.owner == partie.ME and a.listed is None:
            out.append({**certificate(game, a.id), "enclos": a.pen is not None, "relais": a.away, "attend": a.pregnancy is not None, "porte": bool(a.gear) or a.skin is not None, "lie": a.bound})
    return out


def rules(game):
    w, e = game.world, game.world.rules.economy
    zones, cities, hold, send = w.rules.zones, w.rules.estate["cities"], e["market_hold"], e["bank"]["transfer"]
    return {
        "depot": e["market_listing_fee_gold"], "part_bps": e["market_fee_bps"], "fatigue": {"ventes": e["market_fatigue"]["sales_per_week"], "part_bps": e["market_fatigue"]["after_fee_bps"]},
        "coursier": {"objet": e["courier"]["item_gold"], "animal": e["courier"]["animal_gold"]}, "ventes_max": market.LISTINGS_MAX, "achat_max": 999, "fabrique_max": 50, "montant_max": MAX_AMOUNT,
        # Au-delà de la valeur habituelle, ce qui dépasse suit les règles d'un envoi : même niveau, même limite, et l'or arrive le lendemain.
        "habituel": {"fois": hold["reference_mult"], "rarete": hold["rarity_gold"], "animal": hold["animal_gold"], "generation": hold["animal_per_generation_gold"], "animal_max": hold["animal_max_gold"],
                     "delai": seconds(hold["delay_h"]), "libre": hold["pair_free_gold"], "jours": hold["pair_days"]},
        "envoi": {"niveau": send["min_level"], "par_niveau": send["daily_per_level_gold"], "jours": send["days_per_week"], "niveau_max": json.loads((DATA / "combat.json").read_text("utf-8"))["base"]["level_max"]},
        "rachat_part": e["supply"]["npc_buyback_max_fraction"], "voisin_jours": e["neighbour"]["days"],
        "villes": [{"id": c["id"], "nom": c["name"], "texte": c["trade"], "lieux": [zones[z]["name"] for z in c["zone_ids"]], "zones": c["zone_ids"], "specialites": c["specialties"]} for c in cities],
        "recettes": [{"id": r["id"], "metier": r["profession"], "objet": r["output_item"], "nombre": r["output_qty"], "or": r["fee_gold"], "metier_min": r["min_skill"],
                      "matieres": [[i["item_id"], i["qty"]] for i in r["inputs"]]} for r in w.rules.recipes.values()],
    }


def state(game):
    w, me, m = game.world, partie.ME, game.market
    city = game.cities.of(me)
    week, got = m.bought_back.get(me, (0, 0, None, 0))[2:]
    full = m.daily_purse(me)
    return {
        "or": w.gold[me], "niveau": w.levels[me], "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == me and n},
        "ville": city, "croisements": {b if a == city else a: seconds(until) for (a, b), until in game.cities.met.items() if city in (a, b)},
        "conclues": m.sales(me), "bourse": {"reste": m.purse_left(me), "jour": full, "semaine": max(0, full * w.rules.economy["supply"]["npc_buyback_days_per_week"] - (got if week == int(w.now // 168) else 0)), "connu": m.welcome(me) == 1}, "ecurie": game.herd._room(me), "envoi": game.bank.left(me), "relais": game.herd.waiting(me),
        "etal": shelf(game, city) if city else [], "metiers": crafts(game), "animaux": animals(game),
    }


def server(game):
    """De quoi rejouer le serveur dans la page."""
    w, me, e = game.world, partie.ME, game.world.rules.economy
    m, names = game.market, {"g:" + g.id: next(p for p, rank in g.ranks.items() if rank == "founder") for g in game.guilds.guilds.values()}
    return {"echanges": {f"{a}|{b}": [[seconds(at), kind, over] for at, kind, over, _ in m.between((a, b))] for a, b in m.traded if me in (a, b)},      # ce que deux personnes se sont vendu
            "personnes": {lid: names.get(row["owner"], row["owner"]) for lid, row in m.open.items()},
            "serie": w._serial, "bourse": e["supply"], "voisin": e["neighbour"], "ailleurs": [a.id for a in game.herd.animals.values() if a.owner != me and a.listed is None], "boutique": {k: e["shop"][k] for k in ("rarities", "categories", "price_mult", "specialty_mult")},
            "rachete": list(game.market.bought_back.get(me, (None, 0, None, 0))), "conclues": list(game.market.concluded.get(me, (None, 0))), "service": seconds(game.hunt.services[me]) if me in game.hunt.services else None}


def witnesses(game):
    """Ce que répondent Market.usual et Bank.left dans beaucoup de cas : les essais y comparent les calculs de l'écran."""
    m, bank, top = game.market, game.bank, rules(game)["envoi"]["niveau_max"]
    left = lambda n: Bank.left(Vide(r=bank.r, w=Vide(now=0, levels={"a": n}), sent={}), "a")
    reach = lambda gold: next((n for n in range(bank.r["transfer"]["min_level"], top + 1) if left(n) >= gold), 0)      # le premier niveau qui peut l'envoyer, 0 : aucun
    beast = lambda n: market.Market.usual(Vide(r=m.r, w=m.w, herd=Vide(animals={"a": Vide(generation=n)})), {"animal": "a"})
    return {"objets": {i: [[n, m.usual({"item": i, "qty": n})] for n in (1, 3, 64, 999)] for i in game.world.rules.items}, "animaux": [[n, beast(n)] for n in range(1, 41)], "niveaux": [[n, reach(n)] for n in range(1, 3800, 59)]}


def build(places, voie):
    game = partie.shared().game
    return {"regles": rules(game), "etat": state(game), "ventes": [sale(game, lid) for lid in game.market.open], "serveur": server(game), "temoins": witnesses(game), "heure": round(game.world.now * 3600)}
