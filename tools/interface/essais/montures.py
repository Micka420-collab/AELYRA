"""Montures d'essai : l'élevage de Yin dans la partie commune, avec les règles brutes de design/data.

`epreuves` contient les réponses du serveur de référence à des centaines de demandes, toutes annulées ensuite. Les essais
natifs y comparent ce que le C++ prévoit : raisons de refus, jauges plus tard, parenté, chances de robes, statistiques.
"""
from copy import copy
from itertools import product

from tools.estate.game import COMMANDS
from tools.estate.world import MAX_AMOUNT, Refused
from tools.interface import partie

ECRAN = "Montures"
ME = partie.ME
ANSWERED = {"pen.object", *(v for v in COMMANDS if v.startswith("animal."))} - {"animal.tame"}                 # apprivoiser se fait dans le monde, pas ici
FIXED = {"fed_max": 95, "stable_rest": .5, "name_low": 2, "name_high": 20, "stud_max": MAX_AMOUNT}      # écrits en dur dans tools/estate


def rules(w):
    raw = w.rules.raw
    return {"mounts": raw["mounts"], "breeding": raw["breeding"], "feeds": raw["food"]["feeds"], "fixed": FIXED,
            "skins": [{"id": r["id"], "families": r["families"]} for r in raw["rarities"]["records"]]}


def row(g, a):
    """Ce que le serveur dit d'un animal. Ses petits à naître restent secrets : seule l'heure est donnée."""
    mine = a.owner == ME
    return {"id": a.id, "name": a.name, "family": a.family, "sex": a.sex, "master": None if mine or a.owner.startswith("g:") else a.owner[2:],
            "guild": a.owner.startswith("g:"), "locked": not (mine or g.guilds.allowed(ME, "promote", a.owner[2:])),
            "coat": list(a.coat), "genes": {k: list(v) for k, v in a.genes.items()}, "marks": dict(a.marks), "gauges": dict(a.gauges), "at": a.at, "growth": a.growth, "xp": a.xp,
            "form": a.form, "ancestral": a.ancestral, "gear": dict(a.gear), "skin": a.skin, "pen": a.pen, "away": a.away, "litters": a.litters, "ready": a.ready,
            "due": a.pregnancy[0] if a.pregnancy else None, "cared": list(a.cared), "product": a.product, "listed": a.listed, "stud": a.stud, "bound": a.bound, "unique": a.unique,
            "parents": list(a.parents), "generation": a.generation, "inbreeding": a.inbreeding}


def yours(g):
    return [a for a in g.herd.animals.values() if a.owner == ME or (a.owner.startswith("g:") and g.guilds.allowed(ME, "pens", a.owner[2:]))]


def places(g):
    h, w = g.herd, g.world
    out = [{"id": None, "name": "Écurie", "kind": "Écurie", "guild": False, "places": h.r["stable_places"], "used": h.r["stable_places"] - h._room(ME), "objects": 0, "at": w.now, "things": []}]
    for e in g.estates.owned.values():
        offer = w.rules.offers[e.offer]
        mine = offer["kind"] == "pen" and g.estates.may(ME, e, "pens")
        if mine or offer["kind"] == "pen" and any(a.owner == ME for a in h.inside(e.id)):       # un rang retiré n'efface pas tes animaux
            pen = h.pens[e.id]
            out.append({"id": e.id, "name": w.rules.zones[w.rules.plots[e.plot]["zone_id"]]["name"], "kind": offer["name"], "guild": e.owner.startswith("g:"), "closed": not mine, "places": offer["places"],
                        "used": offer["places"] - h._pen_room(e.id), "objects": offer["objects_max"], "at": pen.at,
                        "things": [{"id": n, "item": item, "life": life} for n, (item, life) in pen.objects.items()]})
    return out


def kin(g, animals):
    """Ascendance connue de ces animaux, aussi loin que le registre remonte pour la parenté."""
    h, out, wave = g.herd, {}, [a.id for a in animals]
    while wave:
        for aid in wave:
            mother, father, order = h.pedigree[aid]
            a = h.animals.get(aid)
            out[aid] = {"mother": mother, "father": father, "order": order, "known": a is not None,
                        **({"name": a.name, "family": a.family, "sex": a.sex, "coat": list(a.coat)} if a else {})}
        wave = sorted({p for aid in wave for p in h.pedigree[aid][:2] if p and p not in out})
    return out


def studs(g):
    return [a for a in g.herd.animals.values() if a.owner != ME and a.stud is not None and a.listed is None]


# ---------------------------------------------------------------- Épreuves

class Undo(Exception):
    pass


def dry(g, hours, action, *args, then=lambda: None):
    """Joue une demande dans `hours` heures, puis annule tout. Rend la raison du refus, ou ce que rend `then`."""
    w = g.world
    now, out = w.now, []

    def play():
        action(*args)
        out.append(then())
        raise Undo
    w.now += hours
    try:
        w.apply(play)
    except Undo:
        return out[0]
    except Refused as e:
        return str(e)
    finally:
        w.now = now


def later(g, animals, hours):
    def one(a):
        g.world.touch(a)
        g.herd.settle(a)
    return {a.id: dry(g, hours, one, a, then=lambda a=a: [*(a.gauges[k] for k in g.herd.r["gauges"]), a.growth, a.product]) for a in animals}


def coats(g, mother, father, pollen):
    """Loi exacte des robes selon Herd._conceive : on rejoue la méthode avec tous les tirages qui touchent à la souche."""
    h, rules, rank = g.herd, g.herd.m["strains"], {s["id"]: i for i, s in enumerate(g.herd.family(mother)["strains"], 1)}
    known = {rank[s] for s in (*mother.coat, *father.coat)}
    steps = [[(.25, .5), (.75, .5)]] * 2
    chances = [a["chance"] * (rules["pollen_mult"] if pollen else 1) for a in rules["awakenings"] if set(a["needs"]) <= known]
    law = {}
    for sides in product(*steps):
        for wakes in product(*([(None, 1 - c), (.25, c / 2), (.75, c / 2)] for c in chances)):
            draws, weight = [v for v, _ in sides], 1.0
            for _, share in sides:
                weight *= share
            for (side, share), c in zip(wakes, chances):
                draws += [c + (1 - c) / 2] if side is None else [c / 2, side]
                weight *= share
            class Script:
                rest = iter(draws)

                def next(self):
                    return next(self.rest, .99)
            true, g.world.rng = g.world.rng, Script()
            try:
                coat = h._conceive(mother, father, 0.0, pollen)["coat"]
            finally:
                g.world.rng = true
            key = "-".join(map(str, sorted(rank[s] - 1 for s in coat)))
            law[key] = law.get(key, 0) + weight
    return law


def shelter(g, ask):
    """Le relais et l'enclos fermé, que la partie d'essai ne montre pas : Yin a quitté une guilde, et un rang lui a été retiré.

    L'état est composé, puis remis en place ; les raisons, elles, viennent du serveur de référence."""
    h, house = g.herd, [e for e in g.estates.owned.values() if e.id in g.herd.pens and e.owner == ME]
    house.sort(key=lambda e: any(a.pregnancy for a in h.inside(e.id)))               # une mère qui attend un petit part au relais, pas dans l'enclos fermé
    closed = house[0]
    others = sorted((a for a in yours(g) if a.pen != closed.id), key=lambda a: a.pregnancy is None)
    kept = [(a, a.pen, a.away) for a in others[:3]]
    for a, *_ in kept:
        a.pen, a.away = None, True
    closed.owner = "g:ailleurs"
    try:
        animals = yours(g)
        inside = [a for a in animals if a.pen == closed.id]
        rows = [[verb, [a.id, *more]] for a in [x for x, *_ in kept] + inside[:2] for verb, more in (
            ("animal.care", ()), ("animal.feed", (h.family(a)["diet"][0],)), ("animal.collect", ()), ("animal.move", (None,)), ("animal.move", (closed.id,)), ("animal.move", (house[-1].id,)), ("animal.evolve", ("a",)),
            ("animal.revert", ()), ("animal.equip", ("plain_saddle",)), ("animal.dress", ("skin_sunday",)), ("animal.release", ()), ("animal.birth", ()))]
        rows += [["pen.object", [closed.id, i]] for i in g.world.rules.objects]
        rows += [["animal.breed", [m.id, f.id, False, None]] for m in animals for f in animals if f.sex == "M" and f.family == m.family]
        rows += [["animal.breed", [m.id, f.id, False, f.stud]] for m in animals for f in studs(g) if f.family == m.family]
        tell = lambda v: "" if v is None else str(v).lower() if type(v) is bool else str(v)
        return {"betes": [row(g, a) for a in animals], "lieux": places(g), "gestes": [[verb, [tell(v) for v in args], dry(g, 0, ask[verb], ME, *args) or ""] for verb, args in rows]}
    finally:
        closed.owner = ME
        for a, pen, away in kept:
            a.pen, a.away = pen, away


def trials(g):
    h, w = g.herd, g.world
    mine, males = yours(g), studs(g)
    ask = {"animal.care": h.care, "animal.feed": h.feed, "animal.collect": h.collect, "animal.move": h.stable, "animal.evolve": h.evolve, "animal.revert": h.revert, "animal.equip": h.equip,
           "animal.dress": h.dress, "animal.release": h.release, "animal.birth": h.birth, "animal.breed": h.breed, "pen.object": h.place_object}
    skins = [r for r in w.rules.skins if w.count(ME, r)][:2] + ["skin_links"]
    refuge = shelter(g, ask)
    choices = {"animal.care": [()], "animal.feed": [(i,) for i in w.rules.feeds], "animal.collect": [()], "animal.move": [(p,) for p in h.pens if h.pens[p] and g.estates.owned[p].owner == ME],
               "animal.evolve": [("a",), ("b",)], "animal.revert": [()], "animal.equip": [(i,) for i in w.rules.gear], "animal.dress": [(s,) for s in skins], "animal.release": [()], "animal.birth": [()]}
    gestures = []
    for hours in (0, 60):
        gestures += [[hours, verb, [a.id, *more], dry(g, hours, ask[verb], ME, a.id, *more) or ""] for a in mine for verb, rows in choices.items() for more in rows]
        gestures += [[hours, "animal.move", [a.id, ""], dry(g, hours, h.stable, ME, a.id, None) or ""] for a in mine if a.pen]
        gestures += [[hours, "pen.object", [p, i], dry(g, hours, h.place_object, ME, p, i) or ""] for (p,) in choices["animal.move"] for i in (*w.rules.objects, "ore_fragment")]
    couples = []
    for m, f in product(mine, [a for a in mine + males if a.sex == "M"]):
        for pollen in ((False, True) if m.family == f.family else (False,)):
            price = f.stud if f in males else None
            couples.append({"mother": m.id, "father": f.id, "pollen": pollen, "price": price, "kinship": h.kinship(m.id, f.id),
                            "why": [dry(g, hours, h.breed, ME, m.id, f.id, pollen, price) or "" for hours in (0, 60)], "robes": coats(g, m, f, pollen) if m.family == f.family else None})
    rides = []
    for a in mine:
        was = a.form
        for form in (None, *(f["id"] for f in h.family(a)["forms"])):
            a.form = form
            if stats := h.ride_stats(a):
                rides.append([a.id, form or "", stats["speed_mult"], stats["breath_s"], stats["cargo_slots"], stats["calm"]])
        a.form = was
    return {"plus_tard": {str(hours): later(g, mine + males, hours) for hours in (2.5, 60, 900)}, "gestes": gestures, "couples": couples, "voyages": rides, "niveaux": {a.id: h.level(a) for a in mine}, "relais": refuge}


def draws(w, count):
    """Les tirages à venir. Le vrai serveur ne les dit jamais : ils sont là pour que la page d'essai joue son rôle, au nombre près."""
    ahead = copy(w.rng)
    return [ahead.next() for _ in range(count)]


def build(where, voie):
    p = partie.shared()
    g, w = p.game, p.game.world
    common, mine, males = partie.purse(p), yours(g), studs(g)
    unborn = {a.id: [{**y, "coat": list(y["coat"]), "genes": {k: list(v) for k, v in y["genes"].items()}, "parents": list(y["parents"])} for y in a.pregnancy[1]] for a in mine if a.pregnancy}
    return {"regles": rules(w), "etat": {"or": common["or"], "sac": common["sac"], "betes": [row(g, a) for a in mine], "saillies": [row(g, a) for a in males], "lieux": places(g), "lignees": kin(g, mine + males)},
            # Ce que seul le serveur sait : la page d'essai en a besoin pour jouer son rôle, l'écran ne le reçoit jamais.
            "serveur": {"maintenant": w.now, "tirage": w.rng.state, "tirages": draws(w, 3000), "formes": {verb: form for verb, (_, _, form) in COMMANDS.items() if verb in ANSWERED}, "serie": w._serial, "rang": len(g.herd.pedigree), "a_naitre": unborn},
            "epreuves": trials(g), "heure": common["heure"]}
