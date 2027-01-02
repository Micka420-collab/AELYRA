"""Banque d'essai : comptes, envois et coffres de la partie commune, tels que le serveur les lirait à la personne."""
import random
from inspect import signature

from tools.estate.guild import clean_name
from tools.estate.world import MAX_AMOUNT, Refused
from tools.interface import partie

ECRAN = "Banque"


def seconds(hours):
    return round(hours * 3600)


def rules(world):
    """Réglages de design/data/economy.json, et bornes d'un nom de coffre."""
    b, name = world.rules.economy["bank"], signature(clean_name).parameters
    t, box = b["transfer"], b["coffers"]
    return {"envoi": {"niveau": t["min_level"], "frais": t["fee_bps"], "par_niveau": t["daily_per_level_gold"], "jours": t["days_per_week"], "en_route": t["pending_max"],
                      "delai": seconds(t["delay_h"]), "long": seconds(t["long_delay_h"]), "gros": t["long_above_gold"], "motifs": t["motives"]},
            "ouverture": seconds(b["guard"]["release_h"]), "recus": b["watch"]["days"],
            "garde": [[s["above_gold"], s["bps"]] for s in b["custody"]["person"]], "petite_guilde": b["custody"]["guild_small_accounts"], "maximum": MAX_AMOUNT,
            "coffres": {"places": box["stacks"], "tailles": [[g["stacks"], g["price_gold"]] for g in box["growth"]], "moi": box["person_open_gold"], "guilde": box["guild_open_gold"],
                        "personnes": box["shared_with_max"], "sorties": box["takes_per_day"], "nom": [name["low"].default, name["high"].default]},
            "rangs": [{"id": r["id"], "nom": r["name"], "regle": "promote" in r["permissions"], "par_jour": r["withdraw_per_day"]} for r in world.rules.ranks.values()]}


def lock(b, who):
    until = b.guarded.get(who, 0)
    shut = until == float("inf")
    return {"ferme": shut, "ouverture": 0 if shut else seconds(until)}


def coffer(p, c, me):
    b, here = p.game.bank, p.game.cities.of(me) is not None
    right = b.right(me, c)
    kind = "moi" if c.owner == me else "guilde" if c.owner.startswith("g:") else "autre"
    day, piles = c.taken.get(me, (0, 0))
    return {"id": c.id, "nom": c.name, "qui": kind, "de": c.owner[2:] if kind == "autre" else "", "places": c.stacks, "droit": right,
            "verrou": lock(b, c.owner) if kind == "autre" and right == "take" else None,       # seulement à qui le serveur refuserait de prendre
            "partage": dict(c.shared) if right == "own" else {}, "pris": [day, piles],
            "contenu": b.content(me, c.id) if here else None,          # hors d'une ville, le serveur ne lit aucun coffre
            "journal": [{"heure": seconds(r["at"]), "qui": r["who"][2:], "objet": r["item"], "nombre": r["qty"]} for r in b.ledger(me, c.id)] if here else []}


def state(p, me=partie.ME):
    """Tout ce que l'écran montre et qui change. Les essais de parité comparent la même chose des deux côtés."""
    g, w, b = p.game, p.game.world, p.game.bank
    day, gold, week, total = b.sent.get(me, (0, 0, 0, 0))
    team, city = g.guilds.guild_of(me), g.cities.of(me)
    rows = [(s, b.pending[s]) for s in b.routes.get(me, ())]
    small = b._own_guild(me)                                   # une guilde presque vide : son trésor compte avec l'or de qui la dirige
    shared = w.gold[small] + b._way(small) if small else 0
    dear = {(r[0], r[2]) for r in w.log if r[1] == "gold" and r[5] == "market_hold"}       # `arrivals` note aussi ces ventes, avant que leur or n'arrive
    order = {"moi": 0, "guilde": 1, "autre": 2}
    return {
        "moi": me[2:], "or": w.gold[me], "compte": w.gold[b.account(me)], "niveau": w.levels[me], "ville": g.cities.r[city]["name"] if city else None,
        "envoye": {"jour": day, "or": gold, "semaine": week, "total": total},
        "verrou": lock(b, me),
        "garde": {"fortune": b.fortune(me) + shared, "du": b.custody_due(me), "tresor": shared},
        "releve": [{"heure": seconds(r["at"]), "or": r["gold"], "motif": r["why"]} for r in b.statement(me)],
        "route": [{"id": s, "a": x["to"][2:], "or": x["gold"], "frais": x["fee"], "motif": x["motive"], "depart": seconds(x["at"]), "arrivee": seconds(x["due"])}
                  for s, x in rows if x["motive"] != "sale"],
        "ventes": partie.purse(p)["ventes"],                   # une vente très chère : son or arrive au compte le lendemain
        "recus": [{"heure": seconds(at), "de": who[2:], "or": gold} for at, who, gold in reversed(b.arrivals.get(me, ())) if at > w.now - 24 * b.r["watch"]["days"] and (at, who) not in dear],
        "connus": sorted(x[2:] for x in b.known.get(me, ())),
        "guilde": {"nom": team.name, "or": w.gold[team.holder], "rang": team.ranks[me], "batit": g.guilds.allowed(me, "build"), "retire": g.guilds.allowed(me, "withdraw"),
                   "depense": list(team.withdrawn.get(me, (0, 0, 0))), "coffres": len(b.of(team.holder)),
                   "membres": sorted(x[2:] for x in team.ranks if x != me)} if team else None,
        "coffres": sorted((coffer(p, c, me) for c in b.coffers.values() if b.right(me, c)), key=lambda c: order[c["qui"]]),
        "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == me and n},
    }


class Tried(Exception):
    """Lève la main une fois la demande acceptée, pour que tout soit défait."""


def attempt(p, prepare, command, *args, look=lambda result: None):
    """Réponse du serveur à une demande de Nérissane dans un état préparé. `look` lit ce qu'elle a donné, puis tout est défait."""
    def play():
        prepare()
        look(getattr(p.game.bank, command)(partie.ME, *args))
        raise Tried
    try:
        p.game.world.apply(play)
    except Tried:
        return ""
    except Refused as e:
        return str(e)


def witnesses(count=200):
    """Ce que répond la règle de référence dans beaucoup d'états, surtout au bord des limites : l'écran doit annoncer la même chose."""
    p, dice, me = partie.build(), random.Random(11), partie.ME
    g, w, b = p.game, p.game.world, p.game.bank
    team, today, week, hour = g.guilds.guild_of(me), int(w.now // 24), int(w.now // 168), w.now
    t, box, rank = b.r["transfer"], b.r["coffers"], w.rules.ranks[team.ranks[me]]
    mine = next(c for c in b.coffers.values() if c.owner == me)
    near = lambda n: max(0, n + dice.choice((-1, 0, 0, 1, dice.randint(-n, 2 * n))))
    locks = (0, w.now, w.now + 1, float("inf"))
    out = {"tresor": [], "regler": [], "envoi": []}

    for _ in range(count):                                     # ouvrir un coffre de guilde : rang, limite du jour, prix, trésor
        prices, had = box["guild_open_gold"], dice.randint(0, len(box["guild_open_gold"]))
        price = prices[min(had, len(prices) - 1)]
        limit, day = dice.choice((None, None, 0, 300, near(price), 2 * price)), today - dice.choice((0, 0, 0, 1))
        taken = dice.randint(0, near(max(0, (limit or 0) - price)))
        built, gold = near(max(0, (limit or 0) - price - taken)), dice.choice((near(price), near(price), 9000))
        draws, builds = dice.random() < .85, dice.random() < .9
        rights = [x for x in rank["permissions"] if x not in ("withdraw", "build")] + ["withdraw"] * draws + ["build"] * builds

        def ready():
            w.assign(w.rules.ranks, rank["id"], {**rank, "permissions": rights, "withdraw_per_day": limit})
            w.assign(team.withdrawn, me, (day, taken, built))
            w.assign(w.gold, team.holder, gold)
            for c in b.of(team.holder):
                w.assign(b.coffers, c.id, None)
            for k in range(had):
                w.assign(b.coffers, f"x{k}", type(mine)(f"x{k}", team.holder, "Cale", 40))
        out["tresor"].append([limit, int(draws), int(builds), day, taken, built, had, gold, attempt(p, ready, "open", "guild", "Cale haute", price)])

    for _ in range(count):                                     # agrandir, fermer ou partager son coffre : verrou, taille, prix, contenu
        until, size = dice.choice(locks), dice.choice([box["stacks"], *(x["stacks"] for x in box["growth"])])
        price = next((x["price_gold"] for x in box["growth"] if x["stacks"] > size), 0)
        gold, full, verb = near(price), dice.random() < .5, dice.choice(("grow", "close", "share"))
        right = dice.choice((None, "look", "put", "take")) if verb == "share" else None

        def ready():
            w.assign(b.guarded, me, until)
            w.put(mine, "stacks", size)
            w.assign(w.gold, me, gold)
            for item, n in b.content(me, mine.id).items() if not full else ():
                w.move(mine.holder, me, item, n, "essai")
        args = {"grow": (price,), "close": (), "share": ("c:Séléné", right)}[verb]
        shut = until == float("inf")
        out["regler"].append([verb, int(shut), 0 if shut else seconds(until), size, gold, int(full), right or "", price, attempt(p, ready, verb, mine.id, *args)])

    for _ in range(count):                                     # envoyer : niveau, limites du jour et de la semaine, frais, délai, envois en route
        level, known, way = dice.choice((7, 8, 14, 40)), dice.random() < .5, dice.choice((0, 0, 0, 9, 10))
        full, day, k = t["daily_per_level_gold"] * level, today - dice.choice((0, 0, 1)), week - dice.choice((0, 0, 1))
        sent, total = dice.randint(0, full), dice.randint(0, full * t["days_per_week"])
        left = max(0, min(full - sent * (day == today), full * t["days_per_week"] - total * (k == week)))
        gold = max(1, dice.choice((near(left), near(t["long_above_gold"]))))
        fee, seen = b.fee(gold), {"delai": 0}
        account = near(gold + fee) if dice.random() < .5 else 90000

        def ready():
            w.assign(w.levels, me, level)
            w.assign(b.sent, me, (day, sent, k, total))
            w.assign(b.known, me, frozenset(["c:Taro"] if known else []))
            w.assign(b.routes, me, tuple(f"x{i}" for i in range(way)))
            for i in range(way):
                w.assign(b.pending, f"x{i}", {"from": me, "to": "c:Bastorin", "gold": 1, "fee": 1, "motive": "gift", "at": hour, "due": hour + 1})
            w.assign(w.gold, b.account(me), account)
            seen["reste"] = b.left(me)
        said = attempt(p, ready, "send", "c:Taro", gold, fee, "gift", look=lambda sid: seen.update(delai=b.pending[sid]["due"] - hour))
        out["envoi"].append([level, day, sent, k, total, account, int(known), way, gold, fee, seen["reste"], seconds(seen["delai"]), said])
    return out


def build(places, voie):
    p = partie.shared()
    w, b, me = p.game.world, p.game.bank, partie.ME
    team = p.game.guilds.guild_of(me)
    return {"regles": rules(w), "etat": state(p), "heure": seconds(w.now), "villes": {k: c["name"] for k, c in p.game.cities.r.items()},
            # Ce que la page d'essai sait pour jouer le serveur, et que l'écran ne reçoit jamais.
            "serveur": {"personnes": sorted(x[2:] for x in w.levels), "bloques": sorted(x[2:] for x in w.levels if b.blocked(me, x)), "serie": w._serial, "semaine": b.kept.get(me), "tresor": b._own_guild(me) is not None,
                        "ventes_guilde": [{"id": s, "or": b.pending[s]["gold"], "arrivee": seconds(b.pending[s]["due"])} for s in b.routes.get(team.holder, ())] if team else [],
                        "verrous": {who[2:]: seconds(min(until, w.now + 24 * 365)) for who, until in b.guarded.items() if who != me and until > w.now},
                        "achats": [{"id": s, "arrivee": seconds(x["due"])} for s, x in b.pending.items() if x["motive"] == "sale" and x["from"] == me],
                        "attendus": [{"id": s, "de": x["from"][2:], "or": x["gold"], "arrivee": seconds(x["due"])} for s, x in b.pending.items() if x["to"] == me and x["motive"] != "sale"]},
            "temoins": witnesses()}                            # pour l'essai natif seulement
