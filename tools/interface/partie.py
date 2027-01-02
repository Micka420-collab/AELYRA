"""La partie d'essai commune aux écrans : un petit monde joué par le serveur de référence, tools/estate.

Tout passe par `Game.do`, donc par les vraies règles : un écran ne peut pas montrer un état que le jeu refuserait.
Les personnages sont inventés. La même graine donne toujours le même monde ; `build()` en rend un neuf à chaque appel,
pour que les essais puissent le modifier.
"""
from functools import lru_cache

from tools.estate.game import COMMANDS, Game
from tools.estate.world import MAX_AMOUNT

ME = "c:Yin"
LEVELS = {"Yin": 14, "Ondine": 22, "Taro": 17, "Séléné": 12, "Basile": 9, "Mirène": 19, "Corentin": 11, "Halcyon": 24, "Lulune": 8, "Osmane": 16,
          "Perle-Rousse": 13, "Vadim": 21, "Écume": 10, "Tamaris": 15, "Jorne": 7, "Aliénor des Digues": 18}
GUILD = ("Yin", "Ondine", "Taro", "Séléné", "Basile", "Mirène", "Corentin", "Halcyon", "Lulune", "Osmane", "Perle-Rousse")
PARTY = ("Yin", "Ondine", "Taro", "Séléné")
GIFTS = {"Séléné": 35, "Mirène": 120, "Halcyon": 400, "Osmane": 60}          # or déposé au trésor en arrivant dans la guilde
AROUND = {"Yin": (0, 0), "Ondine": (1.2, 1), "Taro": (-5, 4), "Écume": (-2, -8), "Vadim": (7, -3), "Aliénor des Digues": (6, 5), "Jorne": (7, 8)}   # sur le quai, en mètres
BAG = (("tide_axe", 1), ("ore_fragment", 64), ("living_fiber", 112), ("amber_sap", 37), ("jade_shard", 9), ("echo_shard", 4), ("heal_draught", 14), ("clean_water", 20),
       ("rib_bread", 6), ("quay_stew", 3), ("storm_tea", 2), ("repair_kit", 3), ("ash_antidote", 5), ("calm_lure", 4), ("song_lure", 1), ("amber_mash", 18), ("current_grain", 7),
       ("lichen_bale", 9), ("hearth_feast", 2), ("saddle_keel", 1), ("bags_caravan", 1), ("charm_calm", 1), ("wind_charm", 1), ("thirteenth_tide_pearl", 1), ("keel_plate", 21),
       ("quay_map", 1), ("molt_canteen", 1), ("pen_trough", 1), ("memory_thread", 6), ("cinder_core", 12))


class Partie:
    """Le monde, et de quoi y agir sans répéter les clés de demande."""

    def __init__(self, seed=7):
        self.game = Game(seed=seed, secret=b"partie d'essai, aucun secret ici")
        self.n = 0

    def do(self, who, command, *args):
        self.n += 1
        return self.game.do(f"{int(self.game.world.now // 24)}:essai{self.n}", f"c:{who}", command, *args)

    def give(self, who, gold=0, items=()):
        self.game.world.grant(f"c:{who}", gold, [i for i in items if i[0] in self.game.world.rules.items])


def build(seed=7):
    p = Partie(seed)
    g, w = p.game, p.game.world
    w.advance(24 * 40 + 15)
    w.levels.update({f"c:{n}": lv for n, lv in LEVELS.items()})
    for name, lv in LEVELS.items():
        p.give(name, 400 + 90 * lv)
    furniture = [r["id"] for r in w.rules.estate["furniture"]]
    wearable = [r["id"] for r in w.rules.items.values() if r["category"] in ("weapon", "armor") and r["min_level"] <= 16 and r["tradable"]]
    p.give("Yin", 1310, [*BAG, *((i, 1 + k % 3) for k, i in enumerate(furniture)), *((i, 1) for i in wearable[::4])])
    for k, name in enumerate(LEVELS):
        p.give(name, 0, [(i, 1) for i in wearable[k::7]] + [("ore_fragment", 90), ("jade_shard", 6), ("amber_sap", 40), ("echo_shard", 5), ("heal_draught", 12), (furniture[k % len(furniture)], 2)])
    if w.gold[ME] < 3000:
        p.give("Yin", 3000 - w.gold[ME])
    w.apply(g.bank.keep, ME)                                   # première connexion de la semaine

    guild(p)
    homes(p)
    herd(p)
    bank(p)
    market(p)
    w.apply(g.hunt.wear, ME, 2.5, 1)
    g.truces.enter(ME, "orea_quay")
    counter(p)
    w.advance(5.5)
    w.apply(g.bank.deliver)
    today(p)
    voices(p)
    p.do("Ondine", "guild.ask", 1200)                          # en dernier : aucun autre identifiant ne change
    if bad := w.audit():
        raise RuntimeError("Partie d'essai incohérente : " + ", ".join(bad))
    return p


def guild(p):
    g, w = p.game, p.game.world
    gid = p.do("Ondine", "guild.create", "Les Lanternes du Quai")
    p.give("Ondine", 9000)
    p.do("Ondine", "guild.deposit_gold", 8200)
    bosses = [r["id"] for r in w.rules.creatures.values() if r["disposition"] in ("boss", "raid")][:5]
    for n, name in enumerate(GUILD):
        if name != "Ondine":
            w.advance(7)
            p.do("Ondine", "guild.invite", f"c:{name}")
            p.do(name, "guild.accept", gid)
        if name in GIFTS:
            p.do(name, "guild.deposit_gold", GIFTS[name])
        k = n - 3                                              # une victoire dès que ses quatre personnes sont là
        for again in range(1 + k % 3 if 0 <= k < len(bosses) else 0):
            w.apply(g.guilds.record_victory, f"essai-{bosses[k]}-{again}", bosses[k], [f"c:{m}" for m in GUILD[k:k + 4]], 412.0 - 21 * again + 37 * k)
    p.do("Ondine", "estate.buy", "plot_orea_refuge_guild_hq_01")
    for name, rank in (("Yin", "officer"), ("Halcyon", "officer"), ("Taro", "member"), ("Mirène", "member"), ("Séléné", "member"), ("Osmane", "member"), ("Corentin", "member")):
        p.do("Ondine", "guild.promote", f"c:{name}", rank)
    w.advance(w.rules.economy["bank"]["guild_two_keys"]["rank_age_h"])          # un rang signe après trois jours
    p.do("Yin", "guild.invite", "c:Tamaris")
    p.do("Taro", "guild.deposit_item", "ore_fragment", 40)
    p.do("Mirène", "guild.deposit_item", "jade_shard", 4)
    p.do("Halcyon", "guild.ask", 900)
    p.do("Halcyon", "guild.take", "ore_fragment", 12)
    p.do("Ondine", "guild.exhibit", bosses[:2])
    for name in PARTY:
        g.truces.set_party(f"c:{name}", "p1")


def voices(p):
    """Le soir sur le quai. Trois voix se sont tues, trois autres parlent. Positions et écoute sont tenues par le serveur vocal."""
    g, w = p.game, p.game.world
    for name, (x, y) in AROUND.items():
        g.truces.enter(f"c:{name}", "orea_quay")
        p.do(name, "voice.set", True, False)
        g.voice.place[f"c:{name}"] = ("quai", x, y)
    before = ("Vadim", "Aliénor des Digues", "Jorne")
    for name in before:
        p.do(name, "voice.talk", "speech")
    g.voice.mix(ME)
    w.advance(40 / 3600)
    for name in before:
        p.do(name, "voice.hush")
    for name, mode in (("Ondine", "whisper"), ("Taro", "speech"), ("Écume", "speech")):
        p.do(name, "voice.talk", mode)
    g.voice.mix(ME)
    p.do("Yin", "voice.mute", "c:Vadim", True)


def homes(p):
    w = p.game.world
    p.do("Yin", "estate.buy", "plot_orea_refuge_house_01")
    house = p.do("Yin", "estate.buy", "plot_orea_quay_house_01")
    first = next(iter(p.game.estates.owned[house].rooms))
    room = next(r for r in w.rules.offers["ember"]["rooms"] if r["id"] == first)
    half_w, half_d, layout = room["width_m"] / 2, room["depth_m"] / 2, []
    for piece in w.rules.estate["furniture"]:                  # autant de meubles que la pièce en accepte, rangés le long des murs
        for x, z, yaw in ((-half_w + piece["d"] / 2 + .05, k * .5 - 1, 90) for k in range(5)):
            trial = [*layout, (piece["id"], round(x if len(layout) % 2 else -x, 2), z, yaw)]
            try:
                p.game.estates.check_layout(room, trial)
            except ValueError:
                continue
            layout = trial
            break
        if len(layout) >= min(7, room["furniture_max"]):
            break
    p.do("Yin", "estate.furnish", house, first, [list(row) for row in layout])
    p.do("Yin", "estate.access", house, "friends")
    p.do("Yin", "estate.friend", house, "c:Séléné", True)


def herd(p):
    g, w = p.game, p.game.world
    p.do("Yin", "estate.buy", "plot_flank_pastures_pen_01")
    pen = next(e.id for e in g.estates.owned.values() if e.owner == ME and e.offer == "pen_small")
    names = ("Brindille", "Ressac", "Cannelle", "Vieux-Port", "Orage", "Praline", "Tison", "Mousse")
    kinds = ("caravan_beast", "caravan_beast", "fold_hare", "sylvarque", "sylvarque", "amber_skater")
    known = [f for f in w.rules.families if w.rules.families[f]["ride"]]
    kinds = [k if k in known else known[i % len(known)] for i, k in enumerate(kinds)]
    for k, family in enumerate(kinds):
        def born():
            a = g.herd.wild(family, ME)
            a.sex, a.name, a.xp = "FM"[k % 2], names[k], [900, 5200, 14000, 26000, 400, 2600][k]
            a.gauges.update(satiety=[88, 71, 34, 92, 60, 78][k], rest=[90, 82, 55, 77, 40, 85][k], trust=[95, 84, 61, 90, 33, 72][k], spark=[86, 80, 48, 81, 52, 66][k])
            return a
        a = w.apply(born)
        if k < 2 and g.herd._pen_room(pen) >= g.herd.family(a)["places"]:
            p.do("Yin", "animal.move", a.id, pen)


def bank(p):
    w = p.game.world
    p.do("Yin", "bank.deposit", 1450)
    w.apply(p.game.bank.keep, ME)                              # une semaine a passé pendant la vie de la guilde
    vid = p.do("Yin", "coffer.open", "me", "Réserve du quai")
    p.do("Yin", "coffer.put", vid, "ore_fragment", 40)
    p.do("Yin", "coffer.put", vid, "keel_plate", 12)
    p.do("Yin", "coffer.share", vid, "c:Séléné", "put")
    p.do("Ondine", "coffer.open", "guild", "Coffre commun")
    shared = next(c.id for c in p.game.bank.coffers.values() if c.owner.startswith("g:"))
    p.do("Taro", "coffer.put", shared, "amber_sap", 25)
    for name, gold in (("Taro", 120), ("Ondine", 640)):
        p.do(name, "bank.deposit", 800)
        p.do(name, "bank.send", ME, gold, p.game.bank.fee(gold), "loot_share")
    w.advance(2)
    w.apply(p.game.bank.deliver)
    p.do("Yin", "bank.send", "c:Basile", 75, p.game.bank.fee(75), "gift")


def counter(p):
    """La veille au soir : un envoi vers quelqu'un de nouveau, un autre repris, des coffres prêtés, une personne qui a bloqué Yin."""
    b = p.game.bank
    p.do("Vadim", "voice.block", ME, True)
    p.do("Yin", "bank.send", "c:Mirène", 120, b.fee(120), "craft_order")
    p.do("Yin", "bank.cancel", p.do("Yin", "bank.send", "c:Ondine", 40, b.fee(40), "debt"))
    p.do("Halcyon", "bank.deposit", 700)
    p.do("Halcyon", "bank.send", ME, 300, b.fee(300), "guild_help")
    shared = next(c.id for c in b.coffers.values() if c.owner.startswith("g:"))
    for who, item, qty in (("Osmane", "ore_fragment", 40), ("Halcyon", "heal_draught", 5), ("Ondine", "jade_shard", 3)):
        p.do(who, "coffer.put", shared, item, qty)
    lent = p.do("Taro", "coffer.open", "me", "Cale de Taro")
    for item, qty in (("ore_fragment", 24), ("echo_shard", 2)):
        p.do("Taro", "coffer.put", lent, item, qty)
    p.do("Taro", "coffer.share", lent, ME, "take")
    shown = p.do("Mirène", "coffer.open", "me", "Vitrine de Mirène")
    p.do("Mirène", "coffer.put", shown, "jade_shard", 1)
    p.do("Mirène", "coffer.share", shown, ME, "look")


def today(p):
    """Ce matin : un envoi vers quelqu'un de déjà servi, un retrait, un emprunt au coffre commun."""
    b = p.game.bank
    p.do("Yin", "bank.send", "c:Basile", 60, b.fee(60), "gift")
    p.do("Yin", "bank.withdraw", 150)
    p.do("Yin", "coffer.take", next(c.id for c in b.coffers.values() if c.owner.startswith("g:")), "ore_fragment", 12)


def market(p):
    g, w = p.game, p.game.world
    zones = {c["id"]: c["zone_ids"][0] for c in w.rules.estate["cities"]}
    for k, name in enumerate(LEVELS):
        if name == "Yin":
            continue
        g.truces.enter(f"c:{name}", list(zones.values())[k % len(zones)])
        for j, ((holder, item_id), qty) in enumerate(sorted(w.items.items())):
            item = w.rules.items[item_id]
            if holder != f"c:{name}" or not item["tradable"] or qty < 1 or j % 2:
                continue
            count = max(1, qty // 2)
            p.do(name, "market.sell_item", item_id, count, max(1, round((item["npc_reference_gold"] or 30) * count * (.8 + (k * 7 + j) % 9 / 10))))
            w.advance(.3)
    p.do("Yin", "market.sell_item", "amber_sap", 12, 40)
    p.do("Yin", "market.sell_item", "cinder_core", 6, 66)
    animals_for_sale(p)
    trades(p)


def animals_for_sale(p):
    """Cinq animaux d'éleveurs voisins, dont un qui a mué, un marqué par ses voyages et un compagnon qui ne se monte pas."""
    g, w = p.game, p.game.world
    for name, family, called, xp, price, mark, form in (("Halcyon", "sylvarque", "Roselin", 2100, 940, "storm_crossed", "a"), ("Vadim", "caravan_beast", "Dune", 700, 260, None, None),
                                                        ("Mirène", "fold_hare", None, 40, 310, None, None), ("Écume", "mist_gull", "Goutte", 160, 85, "festival_days", None),
                                                        ("Osmane", "sylvarque", "Vent-d’Est", 3600, 1180, "km_travelled", None)):
        def born():
            a = g.herd.wild(family, f"c:{name}")
            a.name, a.xp = called, xp
            a.gauges["trust"] = 90.0
            return a
        a = w.apply(born)
        if mark:
            rule = next(m for m in w.rules.marks.values() if m["deed"] == mark)
            w.apply(g.herd.lived, a.id, mark, rule["count"])
        if form:
            first = next(f for f in w.rules.families[family]["forms"] if f["branch"] == form and f["tier"] == 1)
            p.give(name, 0, [(w.rules.mounts["rules"]["evolution"]["items"][0].format(element=first["element"]), 1)])
            p.do(name, "animal.evolve", a.id, form)
        p.do(name, "market.sell_animal", a.id, price)
        w.advance(.4)


def trades(p):
    """Trois ventes de Yin trouvent preneur, elle rend service au port et passe un peu de temps à l'établi."""
    g, w = p.game, p.game.world
    w.apply(g.hunt.served, ME)
    for buyer, item, qty, price in (("Taro", "ore_fragment", 14, 36), ("Tamaris", "keel_plate", 3, 42), ("Mirène", "jade_shard", 4, 31)):
        lid = p.do("Yin", "market.sell_item", item, qty, price)
        p.do(buyer, "market.buy", lid, price, g.cities.courier(f"c:{buyer}", g.market.open[lid]))
    for recipe, count in (("r_heal", 6), ("r_ration", 2)):
        p.give("Yin", 0, [(row["item_id"], row["qty"] * count) for row in w.rules.recipes[recipe]["inputs"]])
        p.do("Yin", "craft.make", recipe, count)


@lru_cache(maxsize=1)
def shared():
    """Le même monde pour tous les écrans de la page. À lire seulement."""
    return build()


def purse(p):
    """Ce que tous les écrans savent de la personne : or, compte, niveau, sac. Donné à la page sous le nom « Commun »."""
    w, b, e = p.game.world, p.game.bank, p.game.evolution
    day, gold, week, total = b.sent.get(ME, (0, 0, 0, 0))
    until = b.guarded.get(ME, 0)
    shut = until == float("inf")
    return {"nom": ME[2:], "niveau": w.levels[ME], "or": w.gold[ME], "compte": w.gold[p.game.bank.account(ME)], "ville": p.game.cities.of(ME), "heure": round(w.now * 3600),
            # Limite d'envoi, verrou et ventes conclues dont l'or arrive demain : plusieurs écrans les lisent et les changent.
            "envoye": {"jour": day, "or": gold, "semaine": week, "total": total}, "verrou": {"ferme": shut, "ouverture": 0 if shut else round(until * 3600)},
            "ventes": [{"id": s, "de": x["from"][2:], "or": x["gold"], "arrivee": round(x["due"] * 3600)} for s in b.routes.get(ME, ()) if (x := b.pending[s])["motive"] == "sale"],
            "formes": {verb: form for verb, (_, _, form) in COMMANDS.items()}, "maximum": MAX_AMOUNT,          # pour le serveur de la page
            # Une recette réussie pour la première fois rapporte des points, et le niveau suit : les écrans voient la même montée que le serveur.
            "progression": {"points": e.points_of(ME), "recettes": sorted(e.done(ME, "recipe")), "gain": e.gains["recipe"]["points"], "carre": e.x["rules"]["square"], "dernier": e.x["rules"]["cap_level"]},
            "sac": {i: n for (who, i), n in sorted(w.items.items()) if who == ME and n}}
