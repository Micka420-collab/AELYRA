"""Atelier d'essai : les recettes, l'ouvrage, les trempes et les procédés de la partie commune, avec les règles brutes de design/data.

`etat` est ce que l'écran reçoit. `serveur` est ce que le serveur garde pour lui : la page d'essai en a besoin pour jouer son rôle.
`temoins` ne sert qu'aux essais du code C++ : des mondes composés exprès, et ce que le serveur de référence y répond. L'écran
annonce un refus, un prix ou un résultat avant la demande ; ces réponses-là disent s'il a raison.
"""
import json
from functools import lru_cache
from random import Random

from tools.combat import temper
from tools.estate.world import Refused
from tools.interface import partie
from tools.interface.essais.montures import draws
from tools.story.data import DATA

ECRAN = "Atelier"
ME = partie.ME


def rules(g):
    raw, npcs = g.world.rules.raw, json.loads((DATA / "npcs.json").read_text("utf-8"))
    return {"tables": {**{n: raw[n] for n in ("recipes", "crafts", "equipment", "estate")}, "npcs": npcs}, "gardees": sorted(g.forge.kept), "premiere": g.evolution.gains["recipe"]["points"]}


def state(g):
    """Ce que le serveur dit de la personne et du lieu. Un refus dû au lieu arrive écrit : l'écran ne connaît ni la carte ni les croisements."""
    w, who, r = g.world, g.careful.account(ME), g.world.rules.crafts
    city, both, trades = g.cities.of(ME), r["temper"]["together"], sorted({x["profession"] for x in w.rules.recipes.values()})
    try:
        place = g.cities.here(ME) and ""
    except Refused as e:
        place = str(e)
    far = lambda c, text: "" if city and g.cities.touching(city, c) else f"{text} à {g.cities.r[c]['name']}"
    deal = lambda t: g.forge.fee_pct(ME, t["city"]) * (both["fee_pct"] if t["tier"] == both["tier"] and g.forge.together(ME, t["city"]) else 100)

    def quest(pid, row):
        first = g.workshop.firsts.get("lost:" + pid)
        return {"refus": far(row["city"], "Ce procédé se cherche"), "connu": (who, pid) in g.lost.known, "lecon": first is not None and w.now >= first[1] + g.lost.r["teach_after_days"] * 24,
                "notes": [[list(order), placed, strayed] for order, placed, strayed in g.lost.notes.get((who, pid), ())]}
    return {
        "or": w.gold[ME], "niveau": w.levels[ME], "sac": {i: n for (a, i), n in sorted(w.items.items()) if a == ME and n},
        "metiers": {t: {"faites": g.workshop.made.get((ME, t), 0), "maitres": g.careful.fame.get((ME, t), 0)} for t in trades}, "faites": sorted(g.evolution.done(ME, "recipe")),
        "gestes": {} if place else {t: g.careful.hold(ME, {"profession": t}) for t in trades}, "ouvrages": g.careful.left(ME), "essais": g.lost.left(ME),
        "ouvrage": {k: v for k, v in work.items() if k != "id"} if (work := g.careful.view(ME)) else None,
        "ici": {"craft.make": "", **{v: place for v in ("work.start", "work.play", "work.finish", "forge.temper", "forge.undo", "lost.try", "lost.learn")}},
        "trempes": [{"bps": deal(t), "refus": far(t["city"], "Cette trempe se fait")} for t in r["temper"]["tiers"]], "procedes": {pid: quest(pid, row) for pid, row in g.lost.rows.items()},
        "premieres": {feat: {"nom": a[2:], "moi": a == ME, "le": round(at * 3600)} for feat, (a, at) in g.workshop.firsts.items()},
    }


def server(g):
    """Le hasard à venir, les réponses que l'on cherche, et les compteurs que l'écran n'a pas à connaître."""
    who, mine = g.careful.account(ME), lambda table: {k: v for (a, k), v in table.items() if a == ME}
    return {"tirages": draws(g.world, 3000), "reponses": {p: g.lost._answer(p) for p in g.lost.rows}, "ami": g.forge.together(ME, next(t["city"] for t in g.forge.r["tiers"] if t["tier"] == g.forge.r["together"]["tier"])), "etablis": [c for c in g.cities.r if g.estates.furnished(ME, c, g.careful.r["bench"])],
            "etat": {"made": mine(g.workshop.made), "fame": mine(g.careful.fame), "open": None, "days": list(g.careful.days.get(who, (None, 0))), "firsts": {f: [a[2:], at] for f, (a, at) in g.workshop.firsts.items()},
                     "known": {p: at for (a, p), at in g.lost.known.items() if a == who}, "tries": list(g.lost.days.get(who, (None, 0))),
                     "notes": {p: [[list(order), *found] for order, *found in rows] for (a, p), rows in g.lost.notes.items() if a == who},
                     "esteem": {c: n for (a, c), n in g.stalls.esteem.items() if a == who}, "people": g.signs.people.get(ME, 0)}}


# ---------------------------------------------------------------- Témoins

class Undo(Exception):
    pass


def asked(g, action, *args):
    """Joue une demande puis l'annule. Rend son résultat, ou la raison du refus."""
    out = []

    def play():
        out.append(action(*args))
        raise Undo
    try:
        g.world.apply(play)
    except Undo:
        return out[0], ""
    except Refused as e:
        return None, str(e)


def requests(g, rng):
    """Des demandes à poser dans ce monde : permises, presque permises, et absurdes."""
    recipes, pieces = list(g.world.rules.recipes), [temper.name(i, t) for i in g.forge.gear if i in g.world.rules.items for t in range(6)]
    for rid in [*rng.sample(recipes, 14), "r_tide_bath", "r_nothing"]:
        for count in (1, rng.choice((2, 3, 9)), rng.choice((0, 10, 11, 50, 51))):
            yield "craft.make", g.workshop.craft, (rid, count)
            yield "work.start", g.careful.start, (rid, count)
    held = [i for (a, i), n in g.world.items.items() if a == ME and n and temper.split(i)[0] in g.forge.gear]
    for piece in [*rng.sample(pieces, 10), *rng.sample(held, min(16, len(held))), "ore_fragment", *sorted(g.forge.kept)[:2]]:
        try:
            fee = g.forge.step(ME, piece)["fee"]
        except Refused:
            fee = 10
        yield "forge.temper", g.forge.temper, (piece, fee)
        yield "forge.temper", g.forge.temper, (piece, fee + 1)
        yield "forge.undo", g.forge.undo, (piece, rng.choice((1, 1, 2, 0, 51)))
    for pid, row in g.lost.rows.items():
        good = rng.sample(row["among"], 4)
        for order in (good, good[:3], [*good[:3], good[0]], [*good[:3], "heal_draught"]):
            yield "lost.try", g.lost.attempt, (pid, order)
        for fee in (row["fee_gold"], row["fee_gold"] - 1):
            yield "lost.learn", g.lost.learn, (pid, fee)
    yield "lost.try", g.lost.attempt, ("lost_nothing", ["clean_water"] * 4)
    for act in ("shape", "polish", "rest", "sign", "dance"):
        yield "work.play", g.careful.play, (act,)
    yield "work.finish", g.careful.finish, ()


def steady(g, work):
    """Un artisan appliqué : de la forme quand la matière s'y prête, du soin dès que l'objet tient, et le geste du métier quand il sert."""
    mood, row = g.careful.moods[work["mood"]], g.careful.r["signatures"][g.world.rules.recipes[work["recipe"]]["profession"]]
    lacks = work["form"] < work["need"]
    if not work["signed"] and (mood["id"] == "sulky" or row["mood"] and mood["form"] + mood["care"] > 4 or row["form"] and work["need"] - work["form"] >= row["form"]):
        return "sign"
    return "shape" if lacks and (mood["form"] >= mood["care"] or work["hold"] * 2 <= work["need"] - work["form"]) else "polish"


def text(arg):
    return json.dumps(arg, ensure_ascii=False, separators=(",", ":")) if type(arg) is list else str(arg)


@lru_cache(maxsize=1)
def witnesses():
    """Le même atelier dans des mondes que la partie ne montre pas : riche, pauvre, loin de tout, à bout de gestes, ou sous un maître qui fait un prix."""
    g = partie.build().game
    w, rng, out, works = g.world, Random(20270102), [], []
    zones = {c["id"]: c["zone_ids"][0] for c in w.rules.estate["cities"]}
    wild = next(z for z in w.rules.zones if z not in g.cities.of_zone)

    def look(name):
        rows = [[verb, [text(a) for a in args], asked(g, action, ME, *args)[1]] for verb, action, args in requests(g, rng)]
        out.append({"nom": name, "etat": state(g), "demandes": rows})

    def set_(**tables):
        def change():
            for trade, n in tables.get("made", {}).items():
                w.assign(g.workshop.made, (ME, trade), n)
            for item, n in tables.get("bag", {}).items():
                have = w.count(ME, item)
                w.move(None, ME, item, n - have, "essai") if n > have else n < have and w.move(ME, None, item, have - n, "essai")
            if "gold" in tables:
                have, n = w.gold[ME], tables["gold"]
                w.pay(None, ME, n - have, "essai") if n > have else n < have and w.pay(ME, None, have - n, "essai")
            for city, n in tables.get("esteem", {}).items():
                w.assign(g.stalls.esteem, (g.stalls.account(ME), city), n)
        w.apply(change)
    needed = sorted({i["item_id"] for r in w.rules.recipes.values() for i in r["inputs"]} | {a for t in g.forge.r["tiers"] for a in (t["component"],)} | {b["item"] for b in g.forge.r["beats"]} | {"loose_thread"} | {i for p in g.lost.rows.values() for i in p["among"]})
    pieces = [temper.name(i, t) for i in g.forge.gear if i in w.rules.items for t in range(5) if temper.name(i, t) in w.rules.items]

    look("la partie commune")
    g.truces.enter(ME, wild, True)
    look("hors des villes")
    w.levels[ME] = 24
    for k, (city, zone) in enumerate(zones.items()):              # une ville après l'autre, avec de quoi tout faire, et un métier plus ou moins sûr
        g.truces.enter(ME, zone, True)
        pid = next(p for p, row in g.lost.rows.items() if row["city"] == city)
        w.apply(lambda: (w.assign(g.workshop.firsts, "lost:" + pid, ("c:Vadim", w.now - 24 * (29, 31)[k % 2])), k % 3 == 0 and w.assign(g.lost.known, (g.lost.account(ME), pid), w.now)))
        set_(made={t: (4, 20, 47, 81, 130)[(k + n) % 5] for n, t in enumerate(("forge", "woodwork", "alchemy", "cooking"))}, bag={**{i: rng.choice((0, 3, 60, 400)) for i in needed}, **{i: rng.choice((1, 2)) for i in rng.sample(pieces, 30)}},
             gold=60000, esteem={city: (0, 40, 400, 4000, 40000)[k]})
        look("à " + g.cities.r[city]["name"])
        for trade in ("forge", "woodwork", "alchemy", "cooking"):  # des ouvrages menés au hasard, et ce que chacun donnerait si on le posait là
            open_ = [r["id"] for r in w.rules.recipes.values() if r["profession"] == trade and not asked(g, g.careful.start, ME, r["id"], 1)[1]]
            for rid in rng.sample(open_, min(3, len(open_))):
                count, skilled = rng.choice((1, 1, 4)), rng.random() < .7
                if asked(g, g.careful.start, ME, rid, count)[1]:
                    count = 1
                if g.careful.left(ME) < 1:
                    w.advance(24)
                w.apply(g.careful.start, ME, rid, count)
                while work := g.careful.view(ME):
                    got = asked(g, g.careful.finish, ME)[0]
                    works.append([{x: v for x, v in work.items() if x != "id"}, {x: got[x] for x in ("grade", "item", "qty", "back")}, sorted(x for (a, x) in g.lost.known if a == g.lost.account(ME))])
                    w.apply(g.careful.play, ME, steady(g, work) if skilled else rng.choice(("shape", "shape", "polish", "polish", "rest") if work["signed"] else ("shape", "polish", "rest", "sign")))
    partner = "c:Taro"                                            # la dernière trempe se fait à deux, pour moitié prix
    g.truces.set_party(ME, "p1")
    g.truces.set_party(partner, "p1")
    g.truces.enter(partner, list(zones.values())[-1], True)
    look("à deux devant le dernier maître")
    w.advance(24)
    w.apply(g.careful.start, ME, next(r["id"] for r in w.rules.recipes.values() if not asked(g, g.careful.start, ME, r["id"], 1)[1]), 1)
    look("un ouvrage sur l'établi")
    w.apply(g.careful.play, ME, "sign")
    look("le geste du métier déjà fait")
    while g.careful.view(ME):
        w.apply(g.careful.play, ME, "shape")
    set_(made={t: 130 for t in ("forge", "woodwork", "alchemy", "cooking")})
    w.apply(lambda: (w.assign(g.careful.days, g.careful.account(ME), (int(w.now // 24), g.careful.r["per_day"] + g.signs.works(ME))), w.assign(g.lost.days, g.lost.account(ME), (int(w.now // 24), g.lost.r["tries_per_day"]))))
    look("les mains fatiguées")
    w.advance(24)
    set_(gold=3)
    look("trois pièces en poche")
    w.levels[ME] = 4
    look("au niveau 4")
    return {"mondes": out, "ouvrages": works}


def build(places, voie):
    g = partie.shared().game
    return {"regles": rules(g), "etat": state(g), "serveur": server(g), "temoins": witnesses(), "heure": round(g.world.now * 3600)}
