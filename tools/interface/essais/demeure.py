"""Demeures d'essai : celles que Nérissane peut aménager dans la partie commune, et des dispositions jugées par le serveur de référence."""
import random

from tools.estate.housing import LAYOUT_MAX
from tools.estate.world import Refused
from tools.interface import partie

ECRAN = "Demeure"
TRIALS = 400


def rules(estate):
    return {"meubles": [{"id": f["id"], "w": f["w"], "d": f["d"], "tapis": f["rug"]} for f in estate["furniture"]],
            "porte": {"largeur": estate["door"]["width_m"], "degagement": estate["door"]["clear_m"]}, "maximum": LAYOUT_MAX,
            **{name: [{"id": s["id"], "nom": s["name"], "image": f"UI/{image}_{s['id']}", "prix": s["price_gold"]} for s in estate["styles"][part]]
               for name, part, image in (("murs", "walls", "Mur"), ("sols", "floors", "Sol"))}}


def fixed(room):
    return [list(f) for f in room.get("fixed", ())]


def home(p, e, bag=None):
    """Ce que la personne voit d'une demeure où elle peut entrer. `bag` : son sac, s'il est déjà connu."""
    g, w = p.game, p.game.world
    offer, guild = w.rules.offers[e.offer], e.owner.startswith("g:")
    stock = {i: n for (who, i), n in sorted(w.items.items()) if who == e.owner and n} if guild or bag is None else bag
    rooms = []
    for r in offer["rooms"]:
        built = e.rooms.get(r["id"])
        rooms.append({"id": r["id"], "nom": r["name"], "largeur": r["width_m"], "profondeur": r["depth_m"], "maximum": r["furniture_max"], "prix": r["price_gold"], "fixes": fixed(r), "batie": built is not None,
                      "murs": built["walls"] if built else "", "sols": built["floors"] if built else "", "disposition": [list(row) for row in built["layout"]] if built else []})
    treasury = {}
    if guild:                                                   # bâtir prend dans le trésor, sous la limite du jour de cette personne (Guilds.spend)
        team, day = g.guilds.guilds[e.owner[2:]], int(w.now // 24)
        limit, spent = g.guilds.rank(partie.ME)["withdraw_per_day"], team.withdrawn.get(partie.ME)
        treasury = {"retire": g.guilds.allowed(partie.ME, "withdraw", team.id), "par_jour": limit, "depense": spent and list(spent),
                    "reste": None if limit is None else max(0, limit - (sum(spent[1:]) if spent and spent[0] == day else 0))}
    return {"id": e.id, "nom": offer["name"], **treasury, "guilde": guild, "decorer": g.estates.may(partie.ME, e, "decorate"), "batir": g.estates.may(partie.ME, e, "build"),
            "or": w.gold[partie.ME], "caisse": w.gold[e.owner], "sac": stock, "salles": rooms}


def homes(p):
    """La maison meublée d'abord, puis les autres demeures de la personne et de sa guilde."""
    e = p.game.estates
    mine = [x for x in e.owned.values() if e.w.rules.offers[x.offer].get("rooms") and e.may(partie.ME, x, "enter")]
    return sorted(mine, key=lambda x: (-sum(len(r["layout"]) for r in x.rooms.values()), x.id))


def trials(p, count=TRIALS):
    """Dispositions au hasard, bonnes et mauvaises, avec la réponse exacte de Estates.check_layout."""
    dice, estates, rules_ = random.Random(29), p.game.estates, p.game.world.rules
    plans = [(o["id"], r) for o in rules_.offers.values() for r in o.get("rooms", ())]
    kinds, out = sorted(rules_.furniture), []

    def value(limit):
        v = round(dice.uniform(-limit, limit), 6)
        return dice.choice((v, round(v, 3), round(v * 4) / 4, round(v * 16) / 16))

    def row(room, wild):
        kind = dice.choice(kinds)
        piece, yaw = rules_.furniture[kind], dice.choice((0, 90, 180, 270, 45, round(dice.uniform(-400, 400), 5)))
        x, z = value(room["width_m"] / 2 * wild), value(room["depth_m"] / 2 * wild)
        if dice.random() < .25 and yaw in (0, 180):            # au contact d'un mur, à un millimètre ou moins
            z = dice.choice((-1, 1)) * (room["depth_m"] / 2 - piece["d"] / 2 + dice.choice((0, .0004, -.0004, .001, 5e-7)))
        return [kind, x, z, yaw]
    def across(room):
        kind = dice.choice([i for i in kinds if not rules_.furniture[i]["rug"]])
        piece, gap = rules_.furniture[kind], dice.choice((.01, .05, .3, .52, .7))
        n = int(room["width_m"] / (piece["w"] + gap))
        z = -room["depth_m"] / 2 + estates.r["door"]["clear_m"] + piece["d"] / 2 + dice.choice((.01, .3, 1, 2))
        row = [[kind, round((i - (n - 1) / 2) * (piece["w"] + gap), 6), round(z, 6), dice.choice((0, 180))] for i in range(n)]
        if row and dice.random() < .3:
            row.pop(dice.randrange(len(row)))
        return row
    while len(out) < count:
        offer, room = dice.choice(plans if len(out) % 4 else [p for p in plans if p[1].get("fixed")] or plans)
        full = room["furniture_max"] if room["furniture_max"] <= 13 or dice.random() < .08 else 5
        size, layout = dice.choice((0, 1, 2, 3, 4, 6, 8, 10, full, full + 1)), []
        for _ in range(size):                                    # de proche en proche : sinon presque tout se refuse au deuxième meuble
            for _ in range(12):
                trial = [*layout, row(room, .9)]
                try:
                    estates.check_layout({**room, "furniture_max": 100}, trial)
                except Refused:
                    continue
                layout = trial
                break
        fault = dice.random()
        if fault < .2 and layout:                                # serré contre un voisin : tantôt libre, tantôt non
            near, other = row(room, .9), dice.choice(layout)
            near[1], near[2] = round(other[1] + dice.uniform(-.9, .9), 6), round(other[2] + dice.uniform(-.7, .7), 6)
            layout.insert(dice.randint(0, len(layout)), near)
        elif fault < .3:
            layout.insert(dice.randint(0, len(layout)), row(room, 1.1))
        elif fault < .38:
            layout.append([dice.choice(kinds), round(dice.uniform(-1, 1), 6), round(-room["depth_m"] / 2 + dice.uniform(.3, 1.4), 6), dice.choice((0, 30, 90))])
        if dice.random() < .12:                                  # une rangée d'un mur à l'autre, serrée ou avec un passage
            layout = across(room)
        if room.get("fixed") and dice.random() < .5:             # contre ce que les murs tiennent : dedans, au ras, ou juste à côté
            what, x, z, w, d = dice.choice(room["fixed"])
            kind, turn = dice.choice(kinds), dice.choice((0, 90))
            piece, side = rules_.furniture[kind], dice.choice((-1, 1))
            reach = (w + (piece["w"] if turn == 0 else piece["d"])) / 2 + dice.choice((-.3, -.02, 0, 5e-7, .001, .05))
            layout.insert(dice.randint(0, len(layout)), [kind, round(x + side * reach, 7), round(z + dice.uniform(-.3, .3) * d, 6), turn])
        if dice.random() < .06 and layout:
            dice.choice(layout)[dice.randint(0, 3)] = dice.choice((None, True, 1001, "nulle part", -2000.5))
        try:
            answer = {"range": [list(r) for r in estates.check_layout(room, layout)]}
        except Refused as e:
            answer = {"raison": str(e)}
        out.append({"offre": offer, "salle": {"largeur": room["width_m"], "profondeur": room["depth_m"], "maximum": room["furniture_max"], "fixes": fixed(room)}, "lignes": layout, **answer})
    return out


def build(places, voie):
    p = partie.shared()
    bag = partie.purse(p)["sac"]
    return {"regles": rules(p.game.world.rules.estate), "demeures": [home(p, e, bag) for e in homes(p)], "dispositions": trials(p)}
