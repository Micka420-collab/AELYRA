"""Banque d'essai : comptes, envois et coffres de la partie commune, tels que le serveur les lirait à la personne."""
from inspect import signature

from tools.estate.guild import clean_name
from tools.estate.world import MAX_AMOUNT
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
            "garde": [[s["above_gold"], s["bps"]] for s in b["custody"]["person"]], "maximum": MAX_AMOUNT,
            "coffres": {"places": box["stacks"], "tailles": [[g["stacks"], g["price_gold"]] for g in box["growth"]], "moi": box["person_open_gold"], "guilde": box["guild_open_gold"],
                        "personnes": box["shared_with_max"], "sorties": box["takes_per_day"], "nom": [name["low"].default, name["high"].default]},
            "rangs": [{"id": r["id"], "nom": r["name"], "regle": "promote" in r["permissions"], "par_jour": r["withdraw_per_day"]} for r in world.rules.ranks.values()]}


def coffer(p, c, me):
    b, here = p.game.bank, p.game.cities.of(me) is not None
    right = b.right(me, c)
    kind = "moi" if c.owner == me else "guilde" if c.owner.startswith("g:") else "autre"
    day, piles = c.taken.get(me, (0, 0))
    return {"id": c.id, "nom": c.name, "qui": kind, "de": c.owner[2:] if kind == "autre" else "", "places": c.stacks, "droit": right,
            "partage": dict(c.shared) if right == "own" else {}, "pris": [day, piles],
            "contenu": b.content(me, c.id) if here else None,          # hors d'une ville, le serveur ne lit aucun coffre
            "journal": [{"heure": seconds(r["at"]), "qui": r["who"][2:], "objet": r["item"], "nombre": r["qty"]} for r in b.ledger(me, c.id)] if here else []}


def state(p, me=partie.ME):
    """Tout ce que l'écran montre et qui change. Les essais de parité comparent la même chose des deux côtés."""
    g, w, b = p.game, p.game.world, p.game.bank
    day, gold, week, total = b.sent.get(me, (0, 0, 0, 0))
    until, team, city = b.guarded.get(me, 0), g.guilds.guild_of(me), g.cities.of(me)
    shut = until == float("inf")
    rows = [(s, b.pending[s]) for s in b.routes.get(me, ())]
    small = b._own_guild(me)                                   # une guilde presque vide : son trésor compte avec l'or de qui la dirige
    order = {"moi": 0, "guilde": 1, "autre": 2}
    return {
        "moi": me[2:], "or": w.gold[me], "compte": w.gold[b.account(me)], "niveau": w.levels[me], "ville": g.cities.r[city]["name"] if city else None,
        "envoye": {"jour": day, "or": gold, "semaine": week, "total": total},
        "verrou": {"ferme": shut, "ouverture": 0 if shut else seconds(until)},
        "garde": {"fortune": b.fortune(me) + (w.gold[small] + b._way(small) if small else 0), "du": b.custody_due(me)},
        "releve": [{"heure": seconds(r["at"]), "or": r["gold"], "motif": r["why"]} for r in b.statement(me)],
        "route": [{"id": s, "a": x["to"][2:], "or": x["gold"], "frais": x["fee"], "motif": x["motive"], "depart": seconds(x["at"]), "arrivee": seconds(x["due"])}
                  for s, x in rows if x["motive"] != "sale"],
        "ventes": partie.purse(p)["ventes"],                   # une vente très chère : son or arrive au compte le lendemain
        "recus": [{"heure": seconds(at), "de": who[2:], "or": gold} for at, who, gold in reversed(b.arrivals.get(me, ())) if at > w.now - 24 * b.r["watch"]["days"]],
        "connus": sorted(x[2:] for x in b.known.get(me, ())),
        "guilde": {"nom": team.name, "or": w.gold[team.holder], "rang": team.ranks[me], "batit": g.guilds.allowed(me, "build"), "retire": g.guilds.allowed(me, "withdraw"),
                   "depense": list(team.withdrawn.get(me, (0, 0, 0))), "coffres": len(b.of(team.holder)),
                   "membres": sorted(x[2:] for x in team.ranks if x != me)} if team else None,
        "coffres": sorted((coffer(p, c, me) for c in b.coffers.values() if b.right(me, c)), key=lambda c: order[c["qui"]]),
        "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == me and n},
    }


def build(places, voie):
    p = partie.shared()
    w, b, me = p.game.world, p.game.bank, partie.ME
    return {"regles": rules(w), "etat": state(p), "heure": seconds(w.now), "villes": {k: c["name"] for k, c in p.game.cities.r.items()},
            # Ce que la page d'essai sait pour jouer le serveur, et que l'écran ne reçoit jamais.
            "serveur": {"personnes": sorted(x[2:] for x in w.levels), "bloques": sorted(x[2:] for x in w.levels if b.blocked(me, x)), "serie": w._serial, "semaine": b.kept.get(me), "tresor": len({b.account_of(m) for m in g.ranks}) < b.r["custody"]["guild_small_accounts"] if (g := p.game.guilds.guild_of(me)) else False,
                        "verrous": {who[2:]: seconds(min(until, w.now + 24 * 365)) for who, until in b.guarded.items() if who != me and until > w.now},
                        "achats": [{"id": s, "arrivee": seconds(x["due"])} for s, x in b.pending.items() if x["motive"] == "sale" and x["from"] == me],
                        "attendus": [{"id": s, "de": x["from"][2:], "or": x["gold"], "arrivee": seconds(x["due"])} for s, x in b.pending.items() if x["to"] == me and x["motive"] != "sale"]}}
