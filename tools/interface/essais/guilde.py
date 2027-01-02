"""Guilde d'essai : guilde, équipe et voix de la partie commune.

`vue` rend ce que l'écran affiche, tiré du serveur de référence ; `monde` rend l'état brut dont la page d'essai a besoin
pour jouer ce serveur. tests/interface/test_guilde.py vérifie que la page retrouve la même `vue` après chaque demande.
`jugements` : des guildes au hasard et ce que ce serveur y accepte, pour l'essai natif.
"""
import random

from tools.estate.game import COMMANDS, Game
from tools.estate.guild import Guild, clean_name
from tools.estate.world import MAX_AMOUNT, Refused
from tools.interface import partie
from tools.interface.essais.inventaire import CLASS

ECRAN = "Guilde"
ME = partie.ME
VERBS = tuple(v for v in COMMANDS if v.split(".")[0] in ("guild", "truce", "voice"))
JOURNAL = 50                                                   # lignes gardées, comme Bank.statement
TRIALS = 400


def sec(hours):
    return round(hours * 3600)


def rules(w):
    """Ce que l'écran doit savoir des règles : rangs, prix, limites et phrases, tels qu'ils sont dans design/data."""
    e, v, keys = w.rules.estate, w.rules.voice["rules"], w.rules.economy["bank"]["guild_two_keys"]
    low, high = clean_name.__defaults__
    return {
        "fonder": {"prix": e["guild"]["create_gold"], "min": low, "max": high, "places": e["guild"]["members_max_without_hq"]}, "part": e["guild"]["trophy_min_share"],
        "rangs": [{"id": r["id"], "nom": r["name"], "droits": r["permissions"], "par_jour": r["withdraw_per_day"]} for r in e["guild"]["ranks"]],
        "au_dela": keys["above_gold_per_day"], "anciennete": sec(keys["rank_age_h"]), "piles": w.rules.economy["bank"]["coffers"]["takes_per_day"], "treve": {"delai": e["truce"]["enable_delay_s"], "texte": e["truce"]["text"]},
        "voix": {"niveau": v["new_character_level"], "ecoute": v["report_window_s"], "signalements": v["reports_per_day"], "texte": v["text"]},
        "boss": {c["id"]: c["name"] for c in w.rules.creatures.values() if c["disposition"] in ("boss", "raid")},
    }


def journal(w, holder):
    """Mouvements du trésor et du coffre, du plus récent au plus ancien. Une signature rejoint le retrait qu'elle a permis."""
    out, signer = [], ""
    for row in reversed(w.log):
        if len(out) >= JOURNAL:
            break
        if row[1] == "signed" and row[2] == holder:
            signer = row[3]
        elif row[1] in ("gold", "item") and holder in (row[2], row[3]):
            into = row[3] == holder
            out.append({"a": sec(row[0]), "qui": (row[2] if into else row[3]) or "", "objet": row[4] if row[1] == "item" else "",
                        "n": row[-2] * (1 if into else -1), "quoi": row[-1], "avec": signer})
            signer = ""
    return out


def signs(w, own, who):
    """Heure à partir de laquelle ce rang signe et retire une grosse somme ; zéro depuis toujours, rien sans le droit de retrait."""
    since = own.since.get(who)
    return None if since is None else sec(max(0, since + w.rules.economy["bank"]["guild_two_keys"]["rank_age_h"]))


def way(g, own):
    """Or d'une vente conclue, encore en route vers le trésor."""
    return sum(g.bank.pending[s]["gold"] for s in g.bank.routes.get(own.holder, ()))


def guild(g, who):
    w, own = g.world, g.guilds.guild_of(who)
    if own is None:
        return {}
    day, taken, built = own.withdrawn.get(who, (0, 0, 0))
    last, piles = own.taken.get(who, (0, 0))
    shut, account = g.bank.guarded.get(who, 0), g.bank.account_of
    hq = g.estates.owned.get(own.hq)
    offer = hq and w.rules.offers[hq.offer]
    return {
        "id": own.id, "nom": own.name, "or": w.gold[own.holder], "places": g.guilds.capacity(own),
        "membres": [{"id": m, "rang": r, "niveau": w.levels.get(m, 1), "depuis": sec(own.joined[m]), "signe": signs(w, own, m),
                     **({"compte": True} if m != who and account(m) == account(who) else {})} for m, r in own.ranks.items()],      # un autre personnage de cette personne : il ne signe pas pour elle
        "invites": [{"id": m, "fin": sec(t)} for m, t in own.invites.items() if t >= w.now],
        "retire": {"jour": day, "or": taken, "bati": built}, "veille": sec(own.watched), "en_route": way(g, own),
        "verrou": shut > w.now, "ouverture": sec(shut) if w.now < shut < float("inf") else 0, "pris": {"jour": last, "piles": piles},
        "demandes": [{"id": rid, "qui": r["by"], "or": r["gold"], "fin": sec(r["until"])} for rid, r in own.asked.items() if r["until"] >= w.now],
        "coffre": {i: n for (h, i), n in sorted(w.items.items()) if h == own.holder and n},
        "journal": journal(w, own.holder), "garde": g.bank.custody_due(own.holder),
        "quartier": {"nom": offer["name"], "socles": offer["plinths"]} if offer else None,
        "victoires": [{"boss": b, "premiere": sec(v["first"]), "fois": v["count"], "meilleur": v["best_s"], "groupe": list(v["party"])} for b, v in own.victories.items()],
        "exposes": list(own.display),
        "domaines": sum(e.owner == own.holder for e in g.estates.owned.values()), "animaux": len(g.herd.of(own.holder)),
        "coffres": len(g.bank.of(own.holder)),
    }


def team(g, who):
    party = g.truces.party_of.get(who)
    mates = [m for m, p in g.truces.party_of.items() if p == party] if party else []
    return {"membres": [{"id": m, "niveau": g.world.levels.get(m, 1), "blesse": g.truces.may_hurt(who, m)} for m in mates]}


def truce(g, who):
    t, w = g.truces, g.world
    zone = w.rules.zones.get(t.entered[who][0]) if who in t.entered else None
    shield = t.shields.get(who, (0, 0))[1]
    return {**{s: sec(t.open[who, s]) if (who, s) in t.open else 0 for s in t.r["scopes"]}, "combat": sec(t.fighting[who]) + t.r["enable_delay_s"] if who in t.fighting else 0,
            "protege": sec(shield) if shield > w.now + 1e-9 else 0, "zone": zone["name"] if zone else "", "permis": bool(zone) and t.r["zone_rules"][zone["risk"]] == "consent"}


def voice(g, who):
    v, w = g.voice, g.world
    risk, now, window = v._risk(who), dict(v.mix(who)), v.r["report_window_s"] / 3600
    heard = {m: at for m, at in v.heard.get(who, {}).items() if w.now - at <= window}
    limit = w.now - v.r["reports_window_h"]
    return {
        "active": bool(v.on.get(who)), "adversaires": bool(v.foes.get(who)), "parle": v.talking[who][0] if who in v.talking else "",
        "silence": sec(v.silenced[who]) if v.silenced.get(who, 0) > w.now else 0,
        "modes": [{"id": m["id"], "nom": m["name"], "portee": round(m["range_m"] * v.r["zone_mult"][risk], 3), "permis": "cooldown_s" not in m or risk in v.r["shout_zones"]} for m in v.r["modes"]],
        "autour": [{"id": m, "niveau": w.levels.get(m, 1), "force": now.get(m, 0), "mode": v.talking[m][0] if m in now else "", "a": sec(at)} for m, at in heard.items()],
        "coupes": sorted(v.muted.get(who, ())), "bloques": sorted(v.blocked.get(who, ())),
        "signales": sorted(m for m, rows in v.reports.items() if any(r[0] == who and r[2] > limit for r in rows)),
    }


def view(p):
    """Tout ce que l'écran affiche, une clé par `feed`."""
    g, w = p.game, p.game.world
    return {
        "bourse": {"or": w.gold[ME], "sac": {i: n for (h, i), n in sorted(w.items.items()) if h == ME and n}},
        "guilde": guild(g, ME),
        "invitations": {"liste": [{"id": o.id, "nom": o.name, "membres": len(o.ranks), "places": g.guilds.capacity(o), "fin": sec(o.invites[ME])}
                                  for o in g.guilds.guilds.values() if o.invites.get(ME, -1) >= w.now]},
        "equipe": team(g, ME), "treve": truce(g, ME), "voix": voice(g, ME),
    }


def server(p):
    """L'état brut, en secondes, pour que la page joue le serveur. Un porteur garde son identifiant de tools/estate."""
    g, w = p.game, p.game.world
    t, v, offers = g.truces, g.voice, w.rules.offers
    guilds = {}
    for own in g.guilds.guilds.values():
        hq = g.estates.owned.get(own.hq)
        guilds[own.id] = {
            "id": own.id, "nom": own.name, "rangs": dict(own.ranks), "depuis": {m: sec(h) for m, h in own.joined.items()}, "invites": {m: sec(h) for m, h in own.invites.items()},
            "retire": {m: list(r) for m, r in own.withdrawn.items()}, "pris": {m: list(r) for m, r in own.taken.items()}, "signe": {m: signs(w, own, m) for m in own.since}, "veille": sec(own.watched), "en_route": way(g, own), "demandes": {i: {"qui": r["by"], "or": r["gold"], "fin": sec(r["until"])} for i, r in own.asked.items()},
            "quartier": {"nom": offers[hq.offer]["name"], "socles": offers[hq.offer]["plinths"], "places": offers[hq.offer]["members_max"]} if hq else None,
            "exposes": list(own.display), **{k: x for k, x in _counted(g, own).items()},
        }
    return {
        "serie": w._serial, "guildes": guilds, "de": dict(g.guilds.of), "partis": {m: {gid: sec(at) for gid, at in rows.items()} for m, rows in g.guilds.left.items()}, "niveaux": dict(w.levels), "or": {h: n for h, n in sorted(w.gold.items()) if h.startswith("c:") and h != ME},
        "groupe": dict(t.party_of), "ouvert": {}, "combat": {}, "entre": {m: z for m, (z, _) in t.entered.items()},
        "protege": {m: [sec(given), sec(max(0, until))] for m, (given, until) in t.shields.items()}, "verrous": {m: sec(min(until, w.now + 24 * 365)) for m, until in g.bank.guarded.items() if until > w.now},
        "voix": {"active": dict(v.on), "adversaires": dict(v.foes), "coupes": {m: sorted(x) for m, x in v.muted.items()}, "bloques": {m: sorted(x) for m, x in v.blocked.items()},
                 "place": {m: list(x) for m, x in v.place.items()}, "parle": {m: [mode, sec(at)] for m, (mode, at) in v.talking.items()}, "cri": {},
                 "entendu": {m: sec(at) for m, at in v.heard.get(ME, {}).items()}, "signale": {}, "silence": {}},
    }


def _counted(g, own):
    shown = guild(g, next(iter(own.ranks)))
    return {k: shown[k] for k in ("or", "coffre", "journal", "victoires", "domaines", "animaux", "coffres")}


def answer(w, action, *args):
    """Ce que le serveur répondrait, sans rien changer : la raison du refus, ou rien."""
    class Done(Exception):
        pass

    def attempt():
        action(*args)
        raise Done
    try:
        w.apply(attempt)
    except Done:
        return ""
    except Refused as e:
        return str(e)


def most(w, action, high):
    """Le plus grand nombre accepté, de 0 à `high`."""
    low = 0
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if not answer(w, action, middle) else (low, middle - 1)
    return low


def trials(rules, count=TRIALS):
    """Des guildes au hasard (rangs, anciennetés, heures, montants, verrous), et ce que Guilds accepte de moi dans chacune."""
    dice, out, names = random.Random(41), [], ("Ondine", "Taro", "Halcyon", "Mirène", "Bastorin")
    things = [i for i in ("ore_fragment", "jade_shard", "tide_axe") if i in rules.items]
    g = Game(rules, seed=5)
    w, do, age = g.world, g.guilds, rules.economy["bank"]["guild_two_keys"]["rank_age_h"]
    for case in range(count):
        w.now = now = 960 + dice.randrange(4 * 96) / 4                          # des quarts d'heure : exacts des deux côtés
        today, own = int(now // 24), Guild(f"essai{case}", "Essai", ME, 0)
        near, day = lambda: now + dice.choice((-400, -30, -1, -.25, 0, .25, 1, 9.5, 30, 71.75)), lambda: today - (dice.random() < .2)
        others = [f"c:{n}" for n in names[:dice.choice((0, 1, 1, 2, 3, 5))]]
        ranks = dice.choices(("officer", "member", "recruit"), (6, 1, 1), k=1 + len(others))
        ranks[dice.choice((0, 0, -1))] = "founder"
        own.ranks = dict(zip((ME, *others), ranks))
        own.since = {m: float("-inf") if dice.random() < .5 else near() - age for m, r in own.ranks.items() if "withdraw" in rules.ranks[r]["permissions"]}
        if dice.random() < .8:
            own.withdrawn[ME] = (day(), dice.choice((0, 0, 1, 180, 300, 499, 500, 650)), dice.choice((0, 0, 0, 120, 300, 900)))
        if dice.random() < .7:
            own.taken[ME] = (day(), dice.choice((1, 12, 19, 20)))
        own.watched = dice.choice((0.0, 0.0, near()))
        own.asked = {f"ask{k}": {"by": dice.choice((ME, *others * 3, "c:Partie")), "gold": dice.choice((1, 300, 501, 900)), "until": near()} for k in range(dice.randrange(4))}
        for table in (w.gold, w.items, g.bank.guarded, g.bank.routes, g.bank.pending, do.of, do.guilds):
            table.clear()
        do.guilds[own.id], item = own, dice.choice(things)
        do.of.update(dict.fromkeys(own.ranks, own.id))
        gold = w.gold[own.holder] = dice.choice((0, 1, 120, 499, 500, 501, 900, 8000, 8000))
        stock = w.items[own.holder, item] = dice.choice((1, 3 * rules.items[item]["stack_limit"] + 1, 5000))
        if dice.random() < .15:
            g.bank.guarded[ME] = dice.choice((float("inf"), near()))
        if dice.random() < .2:
            g.bank.pending["t1"], g.bank.routes[own.holder] = {"gold": 900, "fee": 0}, {"t1"}
        twin = dice.choice(others) if others and dice.random() < .15 else None    # deux personnages, une seule personne
        g.bank.account_of = lambda who: ME if who == twin else who
        shut, due = g.bank.guarded.get(ME, 0), [(i, r) for i, r in own.asked.items() if r["until"] >= now]
        out.append({
            "heure": sec(now), "membres": [[m, r, signs(w, own, m) or 0, m == twin] for m, r in own.ranks.items()], "or": gold, "retire": own.withdrawn.get(ME, (0, 0, 0)), "pris": own.taken.get(ME, (0, 0)),
            "veille": sec(own.watched), "en_route": way(g, own), "verrou": shut > now, "ouverture": sec(shut) if now < shut < float("inf") else 0, "demandes": [[i, r["by"], r["gold"], sec(r["until"])] for i, r in due], "objet": [item, stock],
            "reponses": {
                "signataires": do.signers(own, ME), "retirer": [most(w, lambda n: do.withdraw(ME, n), gold), answer(w, do.withdraw, ME, 1)], "demander": answer(w, do.ask, ME, 1),
                "signer": [answer(w, do.sign, ME, i, r["gold"]) for i, r in due], "prendre": [most(w, lambda n: do.take(ME, item, n), stock), answer(w, do.take, ME, item, 1)], "dissoudre": answer(w, do.disband, ME)}})
    return out


def build(places, voie):
    p = partie.shared()
    g, w = p.game, p.game.world
    e, v, bank = w.rules.estate, w.rules.voice["rules"], w.rules.economy["bank"]
    return {
        "heros": {"id": ME, "nom": ME[2:], "classe": CLASS[voie], "niveau": w.levels[ME]},
        "regles": rules(w), "vue": view(p), "portee": {"mode": v["modes"][1]["id"]},
        "heure": partie.purse(p)["heure"],
        "monde": server(p), "jugements": trials(w.rules),
        "bareme": {                                            # règles que seul le serveur applique
            "formes": {verb: COMMANDS[verb][2] for verb in VERBS}, "invitation": e["guild"]["invite_expires_h"] * 3600,
            "signature": bank["guild_two_keys"]["expires_h"] * 3600, "anciennete": bank["guild_two_keys"]["rank_age_h"] * 3600, "piles": bank["coffers"]["takes_per_day"], "petite": bank["custody"]["guild_small_accounts"], "maximum": MAX_AMOUNT, "garde": bank["custody"]["guild"], "libre": bank["custody"]["guild_free_per_member_gold"], "treve": e["truce"], "voix": v,
            "zones": {z["id"]: {"nom": z["name"], "risque": z["risk"]} for z in w.rules.zones.values()},
        },
    }
